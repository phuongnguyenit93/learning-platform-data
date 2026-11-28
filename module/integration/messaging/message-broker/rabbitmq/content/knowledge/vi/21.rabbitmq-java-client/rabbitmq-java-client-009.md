# Tự động phục hồi connection và topology hoạt động ra sao

Trong hệ thống nhắn tin bất đồng bộ, một kết nối TCP giữa Java application và RabbitMQ có thể đứt do broker khởi động lại, mất mạng, node lỗi hoặc heartbeat timeout. Nếu ứng dụng phải tự mở lại connection, khai báo exchange, queue, binding và đăng ký mọi consumer mỗi lần xảy ra sự cố, mã nguồn sẽ phức tạp và rất dễ xuất hiện lỗi khôi phục trùng lặp.

**RabbitMQ Java Client** (`com.rabbitmq:amqp-client`, giao thức AMQP 0-9-1) cung cấp hai khả năng phối hợp:

- **Automatic connection recovery**: phát hiện sự cố phù hợp, kết nối lại, mở lại channel và phục hồi cấu hình của channel.
- **Automatic topology recovery**: sau khi kết nối được tái lập, khôi phục những exchange, queue, binding và consumer mà client đang theo dõi.

Hai khả năng này đặc biệt hữu ích trong module RabbitMQ khi ứng dụng Java gửi và nhận liên tục, sử dụng publisher confirm, consumer acknowledgement, retry và dead-letter queue. Tuy nhiên, **khôi phục kết nối không đồng nghĩa với bảo đảm không mất hoặc không xử lý trùng thông điệp**. Bài học sẽ làm rõ phạm vi, cơ chế, code mẫu và giới hạn vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa connection recovery, channel recovery và topology recovery.
2. Mô tả chính xác thứ tự tái kết nối, phục hồi channel, exchange, queue, binding và consumer.
3. Cấu hình `ConnectionFactory` với `setAutomaticRecoveryEnabled`, `setTopologyRecoveryEnabled` và `setNetworkRecoveryInterval`.
4. Sử dụng `Recoverable` và `RecoveryListener` để quan sát các sự kiện recovery.
5. Phân biệt các lỗi có thể tự phục hồi với lỗi kết nối ban đầu, `channel.close()` và lỗi protocol.
6. Thiết kế publisher confirm, manual ACK, idempotent consumer và theo dõi offset/trạng thái phù hợp khi gặp sự cố.
7. Thực hành restart RabbitMQ để quan sát consumer tự đăng ký lại và chẩn đoán những tình huống recovery không thành công.

## 2. Ba lớp cần phân biệt

Trong AMQP 0-9-1, **connection** thường là một kết nối TCP lâu dài; mỗi connection chứa các **channel** để publish, consume và khai báo tài nguyên. **Topology** gồm các thực thể trên broker giúp định tuyến thông điệp.

| Khả năng | Phục hồi cái gì? | Giới hạn |
|---|---|---|
| Connection recovery | Kết nối mạng/AMQP giữa client và RabbitMQ | Không tự xử lý lỗi của lần `newConnection()` đầu tiên |
| Channel recovery | Mở lại channel còn đủ điều kiện; phục hồi listener, `basic.qos`, publisher confirm và transaction mode | Channel đã đóng trước đó hoặc đóng bởi lỗi channel không được tự khôi phục |
| Topology recovery | Exchange, queue, binding, consumer đã được theo dõi qua connection | Dựa vào cache phía client; không thể suy đoán mọi thay đổi ngoài connection |

```mermaid
flowchart TD
    A["Ứng dụng đang hoạt động"] --> B{"Mất kết nối đột ngột?"}
    B -->|Không| A
    B -->|Có| C["Phát hiện I/O lỗi, socket timeout hoặc heartbeat"]
    C --> D["Đợi recovery interval"]
    D --> E{"Kết nối tới broker thành công?"}
    E -->|Không| D
    E -->|Có| F["Khôi phục channel, listener, QoS, confirms, transactions"]
    F --> G["Khai báo exchange, queue"]
    G --> H["Khôi phục binding"]
    H --> I["Đăng ký lại consumer"]
    I --> J["Ứng dụng hoạt động trở lại"]
```

Hình trên mô tả luồng điển hình. Trong thực tế, nếu một bước khôi phục topology bị lỗi, cần quan sát log, exception handler và trạng thái từng consumer; việc TCP kết nối trở lại **chưa đủ** để kết luận mọi thao tác nghiệp vụ đã sẵn sàng.

### Mặc định của Java Client

Từ **RabbitMQ Java Client 4.0.0**, automatic connection recovery được **bật mặc định**, và topology recovery cũng được bật khi automatic recovery bật. Trong nhánh 5.x vẫn nên cấu hình tường minh để người đọc code thấy chủ đích. Khi recovery thất bại vì node chưa sẵn sàng, client mặc định thử lại theo khoảng cách **5 giây**, có thể cấu hình bằng millisecond.

Các giá trị này thuộc **AMQP 0-9-1 Java Client**, không nên mặc định áp dụng cho RabbitMQ Stream Java Client hoặc cơ chế quản lý kết nối riêng của Spring AMQP.

## 3. Khi nào tự động khôi phục được kích hoạt?

Connection recovery sẽ bắt đầu khi connection đang hoạt động gặp một số sự cố bất ngờ:

- Ngoại lệ I/O trong vòng lặp đọc/ghi của connection.
- Socket read timeout.
- Không nhận được heartbeat trong khoảng thời gian phát hiện lỗi.
- Ngoại lệ bất ngờ khác ở I/O loop.

Sau khi phát hiện lỗi, client đợi một khoảng rồi thử mở connection mới. Nếu không kết nối được, nó tiếp tục thử lại theo recovery interval. Với danh sách địa chỉ, client có thể lần lượt thử các endpoint RabbitMQ khả dụng.

**Không phải lỗi nào cũng tự phục hồi:**

| Tình huống | Automatic recovery? | Cách xử lý |
|---|---|---|
| Mạng đứt sau khi `newConnection()` đã thành công | Có, trong phạm vi các lỗi được hỗ trợ | Theo dõi recovery và trạng thái ứng dụng |
| RabbitMQ restart làm mất kết nối đang hoạt động | Thông thường có, khi client phát hiện lỗi kết nối | Đợi broker trở lại; kiểm tra topology/consumer |
| Lần đầu gọi `factory.newConnection()` bị `ConnectException` | **Không** | Ứng dụng phải tự retry có backoff khi khởi động |
| Ứng dụng chủ động `connection.close()` | **Không** | Đây là kết thúc có chủ đích |
| Ứng dụng chủ động `channel.close()` | **Không** cho channel đó | Tạo channel khác nếu muốn dùng tiếp |
| `PRECONDITION_FAILED` khi queue đã tồn tại với arguments khác | **Không** | Sửa khai báo/protocol; channel bị đóng |
| Consumer bị broker hủy do queue bị xóa | Không nên coi là lỗi kết nối có thể tự sửa | Dùng `CancelCallback` và khôi phục theo nguyên nhân |

**Ví dụ lỗi semantics:** Nếu `queueDeclare` yêu cầu queue cùng tên với một queue đã tồn tại nhưng khác loại/durable/arguments, RabbitMQ trả lỗi ở mức channel. Kết nối TCP vẫn có thể khỏe; recovery connection sẽ không tự kích hoạt để sửa cấu hình sai.

## 4. Trình tự thực tế: connection trước, topology sau

RabbitMQ Java Client lưu đối tượng `Connection` và `Channel` dạng proxy phục hồi được khi bật automatic recovery. Sau một lần đứt mạng, ứng dụng thường tiếp tục sử dụng **cùng tham chiếu Java** dù connection và channel vật lý đã được tạo lại phía sau.

Quy trình thực hiện điển hình:

1. **Reconnect:** thiết lập lại TCP/AMQP với broker khả dụng.
2. **Khôi phục connection listeners:** các listener liên quan connection được gắn lại.
3. **Reopen channel:** mở lại những channel còn hợp lệ để phục hồi.
4. **Khôi phục channel listeners và settings:** như `basic.qos`, publisher confirm mode (`confirmSelect`) và transaction mode nếu đã bật.
5. **Re-declare exchange:** tạo lại các exchange ứng dụng đã khai báo và đang được theo dõi (không khai báo lại exchange mặc định/predefined).
6. **Re-declare queue:** khôi phục những queue được theo dõi.
7. **Recover bindings:** khôi phục liên kết queue–exchange và exchange–exchange.
8. **Recover consumers:** đăng ký lại các subscription đã được theo dõi để nhận message.

**Điểm quan trọng:** topology recovery dựa trên **cache riêng cho từng connection** về những khai báo/đăng ký quan sát được qua connection đó. Nó không tự khám phá toàn bộ vhost rồi tạo lại mọi tài nguyên.

Ví dụ:

```text
Connection A:
  channel A1: exchangeDeclare("orders.events")
  channel A1: queueDeclare("orders.created")
  channel A1: queueBind("orders.created", "orders.events", "created")
  channel A1: basicConsume("orders.created", ...)

Khi A bị đứt mạng:
  A reconnect -> channel A1 mở lại
  -> exchange/queue/binding được recover
  -> consumer được recover

Connection B:
  queueDelete("orders.created")

Thay đổi do B thực hiện không nhất thiết được cache recovery của A
quan sát chính xác.
```

Topology có thể được khai báo từ một thành phần khác như Terraform hoặc RabbitMQ definitions, rồi ứng dụng chỉ consume. Khi đó ứng dụng cần biết phần nào do chính nó quản lý và kiểm tra sự tồn tại của tài nguyên cần thiết; **không nên phụ thuộc vào cache để tái tạo những thứ chưa từng được khai báo trên connection của nó**.

### Vì sao nên giữ channel dùng để khai báo topology?

Theo tài liệu Java Client, những **channel đã đóng** sẽ không được khôi phục. Nếu ứng dụng tạo một channel, khai báo queue/exchange/binding rồi đóng ngay, không nên trông đợi client sẽ dùng channel đã đóng đó để phục hồi những khai báo về sau. Với topology recovery tự động, nên giữ channel chịu trách nhiệm khai báo trong vòng đời connection của ứng dụng hoặc quản lý topology bằng một quy trình riêng nhất quán.

Không nhất thiết mọi thao tác publish và consume phải chạy cùng một channel. Thông thường nên tách channel producer và consumer, nhưng tránh đóng channel quản lý topology trước khi các subscription và cấu hình cần thiết được theo dõi.

## 5. Ví dụ cấu hình Java Client và theo dõi recovery

Ví dụ bên dưới dùng Java 17+, RabbitMQ Java Client 5.x. Để luyện tập, thêm dependency Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.27.0</version>
</dependency>
```

Khi tạo `ConnectionFactory`, cấu hình recovery **trước** khi gọi `newConnection()`:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setPort(5672);
factory.setUsername("guest");
factory.setPassword("guest");

factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000); // milliseconds
factory.setRequestedHeartbeat(30);         // seconds
```

`setRequestedHeartbeat(30)` yêu cầu client và broker đàm phán heartbeat 30 giây; giá trị thực tế là kết quả thương lượng khi kết nối. Heartbeat là một trong các cách **phát hiện** connection hỏng, trong khi `setNetworkRecoveryInterval(5_000)` là khoảng đợi giữa các lần **thử khôi phục**. Đây là hai cấu hình khác nhau.

### Chương trình consumer có topology recovery

Tạo file `RecoveryConsumerDemo.java`. Chương trình chủ động khai báo một direct exchange, queue làm việc và binding, sau đó đăng ký consumer bằng manual ACK. Nó cũng gắn listener để quan sát khi connection và channel phục hồi.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;

import java.nio.charset.StandardCharsets;

public class RecoveryConsumerDemo {
    private static final String EXCHANGE = "demo.recovery.events";
    private static final String QUEUE = "demo.recovery.orders";
    private static final String ROUTING_KEY = "orders.created";

    private static RecoveryListener logRecovery(String component) {
        return new RecoveryListener() {
            @Override
            public void handleRecoveryStarted(Recoverable recoverable) {
                System.err.println(component + ": recovery started");
            }

            @Override
            public void handleRecovery(Recoverable recoverable) {
                System.out.println(component + ": recovery completed");
            }
        };
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);
        factory.setRequestedHeartbeat(30);

        try (Connection connection = factory.newConnection("recovery-consumer");
             Channel channel = connection.createChannel()) {

            ((Recoverable) connection)
                    .addRecoveryListener(logRecovery("connection"));
            ((Recoverable) channel)
                    .addRecoveryListener(logRecovery("channel"));

            connection.addShutdownListener(signal ->
                    System.err.println("connection shutdown: "
                            + signal.getMessage()));

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
            channel.basicQos(10);

            DeliverCallback onMessage = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                System.out.printf(
                        "consumer=%s tag=%d redelivered=%s message=%s%n",
                        consumerTag, tag,
                        delivery.getEnvelope().isRedeliver(), body);

                // Trong production: xác thực và ghi nghiệp vụ theo cách idempotent.
                // ACK sau khi xử lý hoàn tất.
                channel.basicAck(tag, false);
            };

            CancelCallback onCancel = consumerTag ->
                    System.err.println(
                            "Broker cancelled consumer: " + consumerTag);

            String consumerTag = channel.basicConsume(
                    QUEUE, false, onMessage, onCancel);
            System.out.println("Subscribed: " + consumerTag);
            System.out.println("Restart RabbitMQ to observe recovery.");
            System.out.println("Press Enter to exit.");
            System.in.read();
        }
    }
}
```

**Ý nghĩa của ví dụ:**

- `((Recoverable) connection).addRecoveryListener(...)` quan sát quá trình phục hồi ở connection; `Recoverable` cũng có trên channel trong chế độ recovery.
- `RecoveryListener.handleRecoveryStarted(...)` phát tín hiệu bắt đầu; `handleRecovery(...)` phát tín hiệu hoàn thành recovery của đối tượng tương ứng.
- `ShutdownListener` giúp nhìn thấy sự kiện connection mất, nhưng bản thân listener **không mở lại connection**.
- `exchangeDeclare`, `queueDeclare`, `queueBind` và `basicConsume` đều được theo dõi để topology recovery có thể tạo lại chúng khi cần.
- `basicQos(10)`, consumer và confirm mode nếu được bật trên channel thích hợp sẽ được khôi phục theo cơ chế của thư viện.
- Ứng dụng không cần gọi lại `basicConsume` ở trong `handleRecovery(...)` khi automatic topology recovery đang bật.

**Giới hạn:** Ví dụ dùng `System.in.read()` để giữ chương trình sống khi chạy bằng terminal tương tác. Nếu chạy trong môi trường không có stdin (service, container chạy nền), nên thay bằng cơ chế lifecycle của ứng dụng. Khi connection vừa hỏng, `basicAck` có thể thất bại; callback exception cần được giám sát và các message chưa được broker xác nhận ACK có thể được giao lại. Hãy dùng idempotency trong xử lý thực tế.

## 6. Producer dùng publisher confirm: recovery chưa bảo vệ message

Để gửi thử message đến consumer trên, dùng một chương trình producer độc lập:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class RecoveryPublishDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            String body = "order-101-created";
            channel.basicPublish(
                    "demo.recovery.events",
                    "orders.created",
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed: " + body);
        }
    }
}
```

Chạy sender sau khi consumer đã tạo topology. Đây là demo đơn giản để thấy publisher confirm; production còn cần xử lý `mandatory return`/unroutable message, broker NACK và thông điệp chưa được confirm khi đứt mạng.

Khi kết nối đứt, có ba trường hợp:

| Thời điểm publish | Trạng thái có thể gặp | Ứng dụng cần làm |
|---|---|---|
| Trước khi client phát hiện mất mạng | Lệnh publish có thể đã ghi vào socket nhưng broker có thể chưa nhận | Theo dõi publisher confirm; chưa confirm thì kết quả **không chắc chắn** |
| Trong lúc recovery | Thao tác publish có thể ném exception | Đưa message vào hàng đợi/outbox do ứng dụng quản lý, gửi lại khi sẵn sàng |
| Sau khi recovery hoàn tất | Có thể publish tiếp trên channel đã được phục hồi | Xác minh confirm mode còn hiệu lực; tiếp tục quản lý unconfirmed publishes |

**Java Client không giữ một bộ đệm đáng tin cậy để tự phát lại tất cả message đã publish thất bại.** Nếu broker đã nhận message nhưng confirm bị mất, một lần retry có thể tạo **trùng bản tin**. Đối với luồng dữ liệu quan trọng, kết hợp:

1. **Publisher confirms** để biết broker có xác nhận publish hay không.
2. **Message ID/idempotency key** cố định xuyên suốt các lần retry.
3. **Outbox hoặc hàng đợi gửi bền vững** ở phía ứng dụng nếu không thể mất message.
4. **Consumer idempotent** để xử lý an toàn khi một message được gửi hoặc giao nhiều lần.

Không nhầm publisher confirms (broker nhận publish) với consumer acknowledgements (consumer đã xử lý delivery).

## 7. Manual ACK và delivery tag sau reconnect

Giả sử consumer nhận message M với `deliveryTag=42`, ghi database xong nhưng mất mạng trước khi broker nhận `basicAck(42, false)`. Khi connection được phục hồi, broker có thể **redeliver** M cho một consumer, vì broker chưa ghi nhận việc xử lý hoàn tất.

```mermaid
sequenceDiagram
    participant C as Java Consumer
    participant B as RabbitMQ
    participant D as Database
    B->>C: Delivery M (tag 42)
    C->>D: Ghi trạng thái đơn hàng
    D-->>C: Thành công
    Note over C,B: Mất kết nối trước ACK
    C--xB: basicAck(42) không tới broker
    Note over C,B: Connection + topology recovery
    B->>C: Redelivery M (tag mới)
    C->>D: Kiểm tra idempotency key
    D-->>C: Đã xử lý, bỏ qua side effect
    C->>B: basicAck(tag mới)
```

**Delivery tag được đánh số theo channel** và broker reset số đếm khi channel mới được mở sau reconnect. Java Client có cơ chế ánh xạ lại delivery tag để giá trị ứng dụng nhìn thấy vẫn tăng theo thời gian giữa các lần recovery. Khi application dùng `basicAck`, `basicNack` hoặc `basicReject`, thư viện dịch tag về giá trị phù hợp ở channel mới.

Với **delivery tag cũ** trước recovery, client không gửi ACK không hợp lệ đến broker. Điều này bảo vệ channel khỏi lỗi giao thức, nhưng **không** có nghĩa delivery cũ đã được xác nhận xử lý thành công. Thiết kế phải chấp nhận khả năng message được giao lại.

Ví dụ một cách chống trùng ở tầng nghiệp vụ:

```text
BEGIN TRANSACTION
  IF event_id chưa có trong bảng processed_event:
      UPDATE order_state theo event_id
      INSERT event_id vào processed_event (có UNIQUE constraint)
  ELSE:
      Không lặp lại side effect
COMMIT
basicAck(deliveryTag, false)
```

Nếu commit thành công nhưng ACK thất bại, lần giao lại gặp event ID đã được lưu và có thể ACK mà không thực hiện nghiệp vụ lần hai. Lựa chọn database transaction, outbox và phân tách side effect phụ thuộc yêu cầu hệ thống; recovery không thay thế thiết kế này.

## 8. Lỗi kết nối lần đầu cần tự retry

Automatic recovery chỉ bảo vệ connection **sau khi đã được tạo thành công**. Nếu RabbitMQ chưa chạy lúc ứng dụng khởi động và `newConnection()` thất bại, Java Client **không** tạo ra một background recovery loop cho connection chưa tồn tại.

Bạn có thể dùng retry lúc khởi động:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import java.util.concurrent.TimeoutException;

public class StartupConnectionRetry {
    private static Connection connectWithRetry(ConnectionFactory factory)
            throws IOException, TimeoutException, InterruptedException {
        for (int attempt = 1; attempt <= 8; attempt++) {
            try {
                return factory.newConnection("orders-service");
            } catch (IOException | TimeoutException error) {
                if (attempt == 8) {
                    throw error;
                }

                long backoffMs = Math.min(1_000L * attempt, 5_000L);
                System.err.printf(
                        "Connection attempt %d failed; retry in %d ms: %s%n",
                        attempt, backoffMs, error.getMessage());
                Thread.sleep(backoffMs);
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        try (Connection connection = connectWithRetry(factory)) {
            System.out.println("First connection established");
            // Sau đây application mới tạo channel và consumer.
        }
    }
}
```

Vòng retry trên có giới hạn 8 lần để tránh startup treo vô hạn trong demo. Trong production, số lần retry, backoff, jitter và hành vi readiness/liveness cần phù hợp nền tảng triển khai. Không nên retry vô hạn lỗi xác thực hoặc quyền truy cập nếu không có cơ chế sửa cấu hình.

**Điểm khác biệt rõ ràng:** sau khi `connectWithRetry()` trả về một `Connection` hợp lệ, chính automatic recovery của Java Client sẽ phụ trách các lần đứt mạng hỗ trợ sau đó.

## 9. Nhiều node RabbitMQ, topology cache và giới hạn của thư viện

### Sử dụng nhiều endpoint

Khi có cụm RabbitMQ, bạn có thể chỉ định danh sách broker:

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);

Address[] nodes = {
        new Address("rmq-1.internal", 5672),
        new Address("rmq-2.internal", 5672),
        new Address("rmq-3.internal", 5672)
};
Connection connection = factory.newConnection(nodes);
```

Các hostname trong ví dụ chỉ là placeholder; phải thay bằng DNS thật. Client có thể thử nhiều endpoint và thay node khi recovery. Tuy nhiên, **thay node không đồng nghĩa bảo đảm queue còn dữ liệu**: độ bền và tính sẵn sàng phụ thuộc loại queue, chính sách lưu trữ và tình trạng replication (ví dụ quorum queue). Hãy tách bài toán connection failover khỏi bài toán broker data durability.

### Cache có thể lệch khỏi topology thực tế

| Tình huống | Hệ quả |
|---|---|
| Một ứng dụng khác xóa queue ở connection khác | Cache của connection hiện tại có thể không biết thao tác xóa |
| Queue có `x-expires` tự hết hạn khi không sử dụng | Broker xóa nhưng cache không nhất thiết nhận được đầy đủ sự kiện |
| Exchange/queue có `auto-delete` hoặc `exclusive` | Thời điểm broker dọn tài nguyên có thể va chạm với lúc recover |
| Connection không từng khai báo exchange/queue | Topology recovery của connection đó không nhất thiết biết để tạo lại |
| Ứng dụng cố đăng ký lại consumer khi auto topology recovery đang xử lý | Có thể tạo đăng ký trùng và lỗi consumer tag |
| Mở channel chỉ để khai báo topology rồi chủ động đóng channel | Channel đóng không được recover; topology gắn với channel đó không nên được giả định sẽ phục hồi |

Đặc biệt với những queue có vòng đời động, cần quản lý chính xác lệnh `queueDelete`, `exchangeDelete`, `queueUnbind` và `exchangeUnbind` để cache không giữ mô tả lỗi thời. Các thay đổi thực hiện ở connection khác có thể không phản ánh trong cache của connection hiện tại.

### Tránh tự phục hồi consumer hai lần

Khi topology recovery được bật, client **tự đăng ký lại consumer** đã theo dõi. Không thêm mã tự gọi `basicConsume()` bên trong `RecoveryListener.handleRecovery(...)` nếu chưa có lý do và kiểm soát trùng đăng ký. Đăng ký trùng consumer tag trên connection có thể gây protocol error, làm connection đóng và rơi vào vòng recovery lặp.

Nếu ứng dụng muốn **tự quản lý topology** bằng cơ chế riêng, có thể cấu hình:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(false);
```

Trong trường hợp này, sau khi connection và channel được phục hồi, **ứng dụng chịu trách nhiệm** kiểm tra/khôi phục exchange, queue, binding và đăng ký consumer theo kế hoạch riêng. Chỉ tắt topology recovery khi đã thiết kế và kiểm thử đầy đủ luồng tự quản lý này.

### Spring AMQP và vòng đời listener

Spring AMQP/Spring Boot thường có connection factory, listener container và cơ chế tự khôi phục consumer riêng. Khi sử dụng `@RabbitListener`, ứng dụng nên theo hướng dẫn lifecycle của Spring AMQP; không tự gắn một vòng recovery Java Client độc lập rồi gọi lại listener thủ công. Nội dung bài này tập trung vào **Java Client trực tiếp**, nơi bạn quản lý `ConnectionFactory`, `Connection` và `Channel`.

## 10. Thực hành: restart broker và quan sát khôi phục

Thí nghiệm dùng RabbitMQ cục bộ trong Docker; cần cài Java/Maven và quyền chạy container.

**Bước 1 — Khởi động broker** (không dùng `--rm` để có thể dừng rồi chạy lại cùng container):

```bash
docker run -d --name rabbitmq-recovery-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

**Bước 2 — Chạy Java consumer** `RecoveryConsumerDemo` từ mục 5. Quan sát dòng `Subscribed: ...`. Mở Management tại `http://localhost:15672` để thấy exchange `demo.recovery.events`, queue `demo.recovery.orders`, binding `orders.created` và consumer đã đăng ký.

**Bước 3 — Publish message đầu tiên** bằng `RecoveryPublishDemo` từ mục 6. Consumer sẽ in message và ACK; chưa cần khởi động lại chính ứng dụng.

**Bước 4 — Giả lập broker gián đoạn:**

```bash
docker stop rabbitmq-recovery-lab
```

Quan sát `ShutdownListener` và `RecoveryListener.handleRecoveryStarted` trong log. Sau khi client phát hiện connection hỏng, nó sẽ bắt đầu thử reconnect. Thời điểm thấy log tùy heartbeat, socket timeout và timing mạng; không nhất thiết chính xác 5 giây từ lúc ra lệnh stop.

**Bước 5 — Khởi động lại đúng container:**

```bash
docker start rabbitmq-recovery-lab
```

Khi broker hoạt động trở lại, client sẽ tái kết nối và phục hồi channel cùng consumer. Trong Management, kiểm tra consumer tồn tại và queue được khai báo đúng; chạy `RecoveryPublishDemo` lần nữa để xác nhận Java consumer vẫn nhận message **mà không khởi động lại JVM**.

**Bước 6 — Thử lỗi không được tự sửa:** trong môi trường thử nghiệm riêng, khai báo lại một queue đã tồn tại với thuộc tính không tương thích. Quan sát `PRECONDITION_FAILED` và việc channel bị đóng. Lỗi khai báo này khác hoàn toàn với mất TCP; automatic connection recovery không tự sửa nó.

**Bước 7 — Kiểm tra xử lý lặp:** tạo một handler ghi message ID vào database hoặc tập dữ liệu thử nghiệm. Cho handler chậm trước ACK, tắt broker trong khi xử lý, rồi khôi phục. Quan sát redelivery và xác nhận handler tránh thực hiện side effect lặp. Hãy dùng môi trường thử nghiệm, không thao tác với queue nghiệp vụ thật.

> Nếu đang sử dụng container RabbitMQ khác trên cổng 5672 hoặc 15672, hãy dùng broker đó hoặc đổi port mapping và điều chỉnh cấu hình client tương ứng. Với các bước cần restart node, chỉ thao tác trên môi trường demo.

## 11. Quan sát và vận hành

Khả năng tự phục hồi chỉ hữu ích khi có chỉ báo cho biết ứng dụng đã thực sự sẵn sàng xử lý. Nên theo dõi:

- **Connection state:** số connection mở, thời điểm mất và khôi phục, tổng số lần recovery, thời gian hồi phục.
- **Channel state:** channel đóng bởi lỗi protocol, prefetch/confirm mode được khôi phục, exception handler.
- **Consumer state:** số consumer kỳ vọng trên queue, tốc độ delivery/ACK, số `Ready`, `Unacked`, số message redelivered.
- **Publisher state:** số message đã publish, confirm/NACK, số unconfirmed tại thời điểm mất mạng, số message chờ gửi lại trong outbox.
- **Broker state:** memory/disk alarm, connection blocked, tình trạng quorum queue, node up/down và mạng giữa các node.
- **Business state:** tỷ lệ xử lý trùng, tuổi message lớn nhất, SLA xử lý, số đơn hàng chưa hoàn tất.

Có thể dùng `RecoveryListener` để ghi metric và sự kiện lifecycle. Tránh dùng chỉ một biến `connection.isOpen()` để quyết định readiness: một connection đang mở không chắc consumer đã được tái đăng ký thành công hoặc queue cần thiết đã có.

Nếu tùy chỉnh exception handler bằng `ConnectionFactory#setExceptionHandler(...)`, bảo đảm exception trong callback/recovery được đưa tới log và metric. Exception handler giúp quan sát; tự nó không làm các lỗi nghiệp vụ trở nên an toàn.

## 12. Các lỗi thường gặp và nguyên nhân

| Hiện tượng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Khởi động ứng dụng khi broker tắt làm chương trình lỗi ngay | `newConnection()` ban đầu thất bại; recovery chưa có đối tượng để phục hồi | Viết startup retry có backoff và giới hạn |
| Đã bật recovery nhưng consumer không hoạt động lại | Topology recovery bị tắt, consumer không được cache, hoặc khôi phục topology thất bại | Kiểm tra `setTopologyRecoveryEnabled`, log recovery, consumer count |
| Channel đóng vì `PRECONDITION_FAILED` và không hồi phục | Lỗi khai báo/protocol ở mức channel | Sửa loại queue, durable, arguments, quyền vhost; tạo channel mới |
| Log liên tục cho thấy kết nối rồi đóng lại | App tự đăng ký thêm consumer trùng; token/quyền hoặc topology không tương thích | Bỏ tự subscribe trong recovery listener; kiểm tra consumer tag và broker log |
| Producer làm mất message trong thời gian mất mạng | Không có outbox/buffer và publisher confirm | Dùng publisher confirm + outbox + retry có kiểm soát |
| Sau restart, một số message được xử lý hai lần | ACK chưa tới broker; message redelivered | Thiết kế idempotent consumer và lưu trạng thái nghiệp vụ |
| Queue được khai báo lại ngoài mong muốn | Topology cache lỗi thời do TTL/auto-delete hoặc thao tác trên connection khác | Quản lý lifecycle/các lệnh delete, hoặc tự quản lý topology |
| Connection quay lại nhưng queue dữ liệu không có | Recovery kết nối thành công nhưng broker data/topology khác so với trước | Kiểm tra durable queue, replica, node và vhost |
| Recovery thử quá dồn dập | `setNetworkRecoveryInterval` đặt quá thấp hoặc nhiều instance cùng reconnect | Dùng interval/backoff hợp lý, giám sát reconnect storm |
| Không có log recovery khi ứng dụng gọi `connection.close()` | Đóng chủ động không kích hoạt recovery | Đây là hành vi đúng; tạo connection mới khi cần |
| Channel khai báo topology đã được đóng trước sự cố | Closed channel không được phục hồi | Giữ channel quản lý topology còn hoạt động hoặc dùng quản lý topology tập trung |

## 13. Câu hỏi tự kiểm tra

1. Khi `ConnectionFactory#setAutomaticRecoveryEnabled(true)` và `setTopologyRecoveryEnabled(true)`, thứ tự khôi phục connection, channel, exchange, queue, binding và consumer là gì?
2. Vì sao `newConnection()` lần đầu bị lỗi không được automatic recovery xử lý?
3. Việc đổi `setNetworkRecoveryInterval(5_000)` thành `10_000` ảnh hưởng đến bước nào? Nó có làm heartbeat tăng tương ứng không?
4. Tại sao consumer có thể xử lý lại một message dù connection đã phục hồi thành công?
5. Vì sao không nên gọi lại `basicConsume()` trong `handleRecovery()` khi topology recovery đang bật?
6. Vì sao `PRECONDITION_FAILED` thường không kích hoạt connection recovery?
7. Trong hai connection khác nhau, A khai báo queue còn B xóa queue. Topology cache phía A có chắc biết việc xóa này không?
8. Nếu producer gửi thành công đến socket nhưng mất connection trước publisher confirm, ứng dụng có thể khẳng định broker đã nhận message không?

**Gợi ý đáp án:** (1) reconnect → phục hồi channel/settings → exchange → queue → binding → consumer; (2) chưa có connection hợp lệ để recover; (3) đổi khoảng thử kết nối lại, không trực tiếp đổi heartbeat; (4) ACK chưa được broker nhận; (5) dễ đăng ký trùng và tạo protocol error; (6) đây là lỗi semantics ở channel; (7) không; (8) không thể biết chắc nếu không có xác nhận hoặc cơ chế đối soát phù hợp.

## 14. Kết luận

Automatic recovery của RabbitMQ Java Client phục hồi phần kết nối mạng, channel và — khi bật topology recovery — các khai báo/consumer mà client theo dõi. Đây là cơ chế giúp ứng dụng Java chịu đựng những gián đoạn kết nối thông thường mà không cần khởi tạo lại toàn bộ vòng đời thủ công.

Để vận hành đáng tin cậy cần ghi nhớ bốn giới hạn: **lỗi kết nối ban đầu phải tự retry; channel đóng bởi lỗi protocol không được tự sửa; publisher có thể mất thông điệp chưa confirm; consumer có thể nhận lại message chưa ACK.** Kết hợp topology recovery với publisher confirms, idempotency, quản lý vòng đời tài nguyên, quan sát recovery và kiểm thử broker restart là cách triển khai an toàn.

## Tài liệu tham khảo

- [RabbitMQ — Java Client API Guide, Automatic Recovery From Network Failures](https://www.rabbitmq.com/client-libraries/java-api-guide#automatic-recovery-from-network-failures): trình tự khôi phục, trigger, listener và giới hạn.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): các tình huống connection failure, acknowledgements và publisher confirms.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): xác nhận publish, failure và cách thiết kế producer.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, redelivery và publisher confirmation semantics.
- [RabbitMQ Java Client API — Recoverable](https://javadoc.io/doc/com.rabbitmq/amqp-client/5.27.0/com/rabbitmq/client/Recoverable.html): giao diện `addRecoveryListener`.
- [RabbitMQ Java Client API — RecoveryListener](https://javadoc.io/doc/com.rabbitmq/amqp-client/5.27.0/com/rabbitmq/client/RecoveryListener.html): `handleRecoveryStarted` và `handleRecovery`.
