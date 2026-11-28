# ShutdownListener, ReturnListener và theo dõi vòng đời client

## Mục tiêu học tập

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, producer và consumer Java cần biết không chỉ cách gửi/nhận bản tin, mà còn **khi nào connection hoặc channel ngừng hoạt động**, **vì sao một bản tin không đến queue**, và **điều gì xảy ra sau khi kết nối được khôi phục**. Bài này dùng **RabbitMQ Java Client qua AMQP 0-9-1** để giải thích hai callback quan trọng:

- `ShutdownListener`: nhận thông báo khi `Connection` hoặc `Channel` đã đóng, từ đó ghi nhận lý do và quyết định cách phục hồi.
- `ReturnListener`: nhận bản tin bị **trả lại do không định tuyến được** khi publisher gửi với cờ `mandatory=true`.

Sau bài học, bạn có thể:

1. Phân biệt vòng đời connection, channel và sự kiện đóng do ứng dụng, broker, lỗi mạng hoặc lỗi giao thức.
2. Đăng ký `ShutdownListener`, đọc `ShutdownSignalException` và ghi log chẩn đoán hữu ích.
3. Đăng ký `ReturnListener`, dùng `mandatory=true` và xử lý `basic.return` đúng mục đích.
4. Phân biệt `basic.return`, publisher confirm `basic.ack/basic.nack`, consumer acknowledgement và các trường hợp channel bị đóng.
5. Theo dõi automatic recovery bằng `RecoveryListener` và xây dựng chiến lược phát lại bản tin chưa chắc chắn mà không tạo lỗi nghiệp vụ.

> Phạm vi: API `com.rabbitmq.client.Connection`, `Channel` và các listener của **RabbitMQ Java Client**. RabbitMQ Stream Java Client có mô hình producer/consumer và giao thức riêng; không áp dụng trực tiếp các callback AMQP 0-9-1 này cho stream native producer.

## 1. Tại sao phải quan sát vòng đời client?

Giả sử dịch vụ `checkout-service` publish sự kiện `OrderCreated` qua exchange `orders.events` với routing key `orders.created`. Trong thực tế có thể xảy ra ba tình huống rất khác nhau:

- **Queue không nhận message** vì routing key không khớp binding. Connection và channel vẫn hoạt động; đây là bài toán **routing**.
- **Channel bị broker đóng** vì ứng dụng khai báo một queue với tham số xung đột hoặc dùng exchange không tồn tại. Connection có thể vẫn sống; đây thường là lỗi **giao thức hoặc cấu hình ứng dụng**.
- **Connection bị đứt** do mạng hoặc broker mất kết nối. Các channel phụ thuộc connection đó cũng bị ảnh hưởng; client có thể bắt đầu **automatic recovery**.

Không được xử lý cả ba trường hợp bằng một vòng lặp retry chung. Một sự kiện đóng connection có thể được phục hồi tự động, nhưng routing key sai cần sửa topology hoặc dữ liệu định tuyến; một channel bị đóng do `PRECONDITION_FAILED` cần sửa cấu hình thay vì liên tục gửi lại.

### Các đối tượng và tín hiệu

| Đối tượng / callback | Phát sinh ở đâu? | Trả lời câu hỏi nào? |
| --- | --- | --- |
| `Connection` | Kết nối AMQP/TCP đến RabbitMQ | Ứng dụng còn đường trao đổi dữ liệu với broker không? |
| `Channel` | Phiên AMQP logic nằm trong connection | Các thao tác publish/consume trên phiên này có dùng được không? |
| `ShutdownListener` | Có thể đăng ký ở connection **và** channel | Tài nguyên vừa đóng; ai khởi tạo việc đóng và nguyên nhân gì? |
| `ReturnListener` | Đăng ký trên channel dùng để publish | Message gửi với `mandatory` có bị broker trả lại vì không định tuyến được không? |
| Publisher confirms | Đăng ký/chờ trên channel đã `confirmSelect()` | Broker đã đưa ra kết quả ACK/NACK cho lần publish chưa? |
| `RecoveryListener` | Đăng ký trên đối tượng `Recoverable` | Automatic recovery bắt đầu/kết thúc khi nào? |
| Consumer acknowledgements | Consumer gửi `basicAck`, `basicNack`, `basicReject` | Consumer đã xử lý delivery như thế nào? |

Ba nhóm sự kiện `ShutdownListener`, `ReturnListener` và publisher confirm cùng hỗ trợ quan sát nhưng có **ngữ nghĩa khác nhau**. Một publish được broker confirm ACK vẫn có thể đã bị return vì không có queue nhận.

## 2. Vòng đời Connection và Channel

RabbitMQ Java Client mô tả các trạng thái tổng quát của connection/channel:

```mermaid
flowchart LR
    A["OPEN<br/>Sẵn sàng xử lý"] -->|"Ứng dụng gọi close()"| B["CLOSING<br/>Đang đóng có kiểm soát"]
    B --> C["CLOSED<br/>Đã đóng"]
    A -->|"Broker đóng, lỗi giao thức,<br/>lỗi mạng hoặc I/O"| C
    C -.->|"Auto recovery phù hợp:<br/>khôi phục kết nối logic"| A
```

Sơ đồ nét đứt mô tả **quá trình recovery đối với đối tượng client được hỗ trợ**, không có nghĩa mọi channel đã đóng đều tự mở lại. Java Client có thể giữ đối tượng connection/channel dưới dạng proxy rồi khôi phục kết nối thực bên trong; những channel đã đóng trước đó do lỗi giao thức hoặc đóng tường minh **không được tự phục hồi**.

**Đóng tường minh:** gọi `channel.close()` hoặc `connection.close()` khi ứng dụng kết thúc đúng cách. `ShutdownListener` vẫn được gọi; đây là kết quả bình thường. Đóng connection cũng làm các channel phụ thuộc ngừng hoạt động.

**Đóng bởi broker:** sai tham số khi declare queue, truy cập tài nguyên không có quyền, publish đến exchange không tồn tại hoặc lỗi AMQP khác. Tùy loại lỗi, broker có thể đóng **channel** hoặc toàn **connection**. Phân tích reason thay vì chỉ nhìn thông báo “connection closed”.

**Mạng lỗi hoặc broker mất kết nối:** channel và connection mất khả năng trao đổi. Java Client 5.x mặc định bật automatic connection recovery và topology recovery; ứng dụng vẫn phải xử lý kết quả publish chưa xác định trong thời gian mất kết nối.

**Kiểm tra `isOpen()`:** chỉ phản ánh trạng thái tại đúng thời điểm gọi. Mẫu `if (channel.isOpen()) channel.basicPublish(...)` có race condition vì channel có thể đóng ngay sau khi check. Hãy thực hiện thao tác, xử lý exception và theo dõi sự kiện vòng đời.

## 3. ShutdownListener: biết tài nguyên nào vừa đóng

API chính:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ShutdownListener;
import com.rabbitmq.client.ShutdownSignalException;

// connection và channel đã được tạo trước đó.
ShutdownListener connectionListener = cause ->
    System.err.println("Connection closed: " + cause.getMessage());

ShutdownListener channelListener = cause ->
    System.err.println("Channel closed: " + cause.getMessage());

connection.addShutdownListener(connectionListener);
channel.addShutdownListener(channelListener);

// Khi không cần theo dõi nữa:
// connection.removeShutdownListener(connectionListener);
// channel.removeShutdownListener(channelListener);
```

`shutdownCompleted(ShutdownSignalException cause)` là phương thức của `ShutdownListener`. Callback xảy ra khi đối tượng chuyển sang trạng thái đã đóng. Nếu đăng ký listener **sau khi đối tượng đã đóng**, callback có thể được gọi ngay, vì vậy cần tránh logic dựa vào giả định listener chỉ gọi trong tương lai.

### Giải mã ShutdownSignalException

`ShutdownSignalException` cho biết đặc điểm của lần đóng:

| Phương thức | Cách hiểu |
| --- | --- |
| `isInitiatedByApplication()` | `true` nếu ứng dụng chủ động bắt đầu shutdown; thường gặp khi gọi `close()`. Dùng để phân biệt đóng có kế hoạch với sự cố. |
| `isHardError()` | `true`: lỗi/cơ chế đóng ở cấp **connection**; `false`: cấp **channel**. “Hard” ở đây là phân loại phạm vi AMQP, không phải độ nghiêm trọng tuyệt đối. |
| `getReason()` | Phương thức AMQP gây đóng, thường là `AMQP.Channel.Close` hoặc `AMQP.Connection.Close`; **có thể `null`** với lỗi I/O/mạng. |
| `getCause()` | Nguyên nhân Java gốc, hữu ích khi lỗi socket/I/O khiến `getReason()` không có giá trị. |
| `getReference()` | Đối tượng connection/channel liên quan; giúp xác định nơi sự kiện phát sinh. |
| `getMessage()` | Mô tả tổng hợp dành cho chẩn đoán; không nên parse chuỗi này để quyết định luồng xử lý nghiệp vụ. |

Ví dụ hàm logging dùng chung:

```java
import com.rabbitmq.client.ShutdownSignalException;

private static void logShutdown(
        String resourceName, ShutdownSignalException cause) {

    String initiator = cause.isInitiatedByApplication()
            ? "application"
            : "broker-or-network";

    String scope = cause.isHardError()
            ? "connection"
            : "channel";

    Object amqpReason = cause.getReason();
    Throwable underlyingCause = cause.getCause();

    System.err.printf(
            "Shutdown resource=%s scope=%s initiator=%s "
            + "amqpReason=%s underlyingCause=%s%n",
            resourceName,
            scope,
            initiator,
            amqpReason == null ? "none" : amqpReason,
            underlyingCause == null ? "none" : underlyingCause);
}
```

Khi phân tích lỗi, ưu tiên ghi nhận **tên client instance**, connection name, số channel, thời điểm, loại lỗi, reply code và reply text của AMQP nếu có. Tránh ghi toàn bộ payload hay thông tin xác thực vào log. Với hệ thống nhiều instance, gắn correlation ID cho các lần publish để tra cứu liên quan.

### Channel đóng và connection đóng khác gì nhau?

Giả sử một channel gọi `queueDeclare("orders.q", true, ...)` trong khi `orders.q` đã tồn tại với tham số `durable=false`. Broker có thể trả lỗi `PRECONDITION_FAILED` và đóng **channel** đó. Connection vẫn có thể mở; `ShutdownListener` của channel nhận tín hiệu và channel ấy không còn được dùng để publish. Ứng dụng cần sửa định nghĩa topology hoặc cơ chế triển khai cấu hình, sau đó mới tạo channel mới nếu phù hợp.

Ngược lại, nếu broker ngừng hoạt động hoặc socket bị ngắt, connection cùng các channel liên quan bị ảnh hưởng. Lúc này ứng dụng cần theo dõi recovery và xác minh những publish chưa được confirm. Bắt mọi `ShutdownSignalException` rồi gọi `createChannel()` ngay không giải quyết được lỗi quyền, topology hoặc network.

## 4. ReturnListener: nhận message không định tuyến được

Trong AMQP 0-9-1, message đi qua exchange rồi mới đến queue phù hợp theo binding. Khi publisher đặt cờ `mandatory=true` mà message không thể định tuyến đến queue nào, broker trả lại message bằng `basic.return` và Java Client gọi `ReturnListener` tương ứng.

Ví dụ:

```text
Exchange direct: orders.events
Binding: orders.created -> orders.created.q

Publish(routingKey = "orders.created", mandatory = true)
  -> Được định tuyến vào orders.created.q.

Publish(routingKey = "orders.cancelled", mandatory = true)
  -> Không có binding phù hợp.
  -> Broker gửi basic.return (ví dụ 312 NO_ROUTE).
  -> ReturnListener được gọi.
```

**Các điều kiện cần nhớ:**

1. `ReturnListener` được đăng ký **trên channel publish**, không phải listener cho toàn ứng dụng.
2. Nếu publish với `mandatory=false` (bao gồm overload `basicPublish(exchange, key, props, body)`), bản tin không định tuyến được có thể bị broker bỏ mà **không phát `basic.return`**.
3. Nếu exchange có **alternate exchange** và message được định tuyến vào queue qua nhánh đó, message có thể không bị return.
4. `basic.return` khác lỗi publish đến **exchange không tồn tại**: trường hợp exchange không tồn tại thường dẫn đến lỗi giao thức và channel bị đóng.
5. `basic.return` không dùng để báo consumer ném exception, hết TTL, dead-letter hay queue từ chối xử lý nghiệp vụ. Những vấn đề đó có cơ chế theo dõi khác.

### Đăng ký ReturnListener bằng Java

`ReturnListener` có callback `handleReturn(replyCode, replyText, exchange, routingKey, properties, body)`:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.ReturnListener;

channel.addReturnListener(new ReturnListener() {
    @Override
    public void handleReturn(
            int replyCode,
            String replyText,
            String exchange,
            String routingKey,
            AMQP.BasicProperties properties,
            byte[] body) {

        String messageId = properties == null
                ? "unknown"
                : properties.getMessageId();

        System.err.printf(
                "Unroutable messageId=%s code=%d text=%s "
                + "exchange=%s routingKey=%s bytes=%d%n",
                messageId, replyCode, replyText,
                exchange, routingKey, body.length);
        // Production: chuyển sự kiện lỗi sang hàng đợi xử lý
        // nội bộ hoặc storage bền vững; không xử lý nặng tại callback.
    }
});

// Đây là overload bật mandatory:
channel.basicPublish("orders.events", "orders.cancelled",
        true, properties, payload);
```

Trên các phiên bản Java Client 5.x hiện đại còn có overload `addReturnListener(ReturnCallback)` để dùng lambda một tham số bao thông tin return. Nếu dùng lambda trực tiếp mà trình biên dịch báo overload mơ hồ, hãy khai báo kiểu `ReturnCallback` hoặc dùng `ReturnListener` như ví dụ.

### ReturnListener không thay thế publisher confirm

Đây là điểm dễ hiểu sai nhất:

```mermaid
sequenceDiagram
    autonumber
    participant P as Java publisher
    participant E as Exchange
    P->>E: basic.publish(mandatory=true, key không match)
    E-->>P: basic.return (NO_ROUTE)
    Note over P: ReturnListener: routing thất bại
    E-->>P: basic.ack (publisher confirm)
    Note over P: Confirm ACK không nói rằng queue đã nhận
```

Broker phát `basic.return` **trước** publisher confirm ACK/NACK tương ứng theo giao thức. Confirm ACK báo broker đã xử lý publish theo ngữ nghĩa confirm, không bảo đảm có queue nhận. Vì vậy một lần publish có thể có **return + confirm ACK** mà vẫn là **thất bại theo yêu cầu nghiệp vụ “phải có queue đích”**.

Với nhiều message gửi đồng thời, hãy có chiến lược ghép `messageId`, business event ID, các return và publisher confirms vào **trạng thái gửi của ứng dụng**. Phần mềm cần lưu kết quả routing và confirm để quyết định thành công cuối cùng; không coi một dòng log trong callback là đủ cho workflow cần độ tin cậy cao.

## 5. Ví dụ đầy đủ: publisher có listener theo dõi vòng đời

Ví dụ dưới đây sử dụng RabbitMQ Java Client 5.x với broker ở `localhost:5672`. Tài khoản mặc định của client chỉ phù hợp cho demo trên loopback nếu broker cho phép; triển khai thật cần lấy credential, vhost và TLS từ cấu hình an toàn. Đặt mã sau vào `ClientLifecycleDemo.java` trong project đã khai báo dependency `com.rabbitmq:amqp-client`.

Chương trình tạo exchange/queue/binding, gắn cả hai listener, bật recovery và publisher confirms, gửi một message JSON UTF-8, rồi giữ tiến trình tới khi bấm Enter để bạn quan sát sự kiện đóng hoặc phục hồi. Có thể truyền routing key qua đối số dòng lệnh:

- Không truyền đối số: `orders.created`, có queue đích.
- Truyền `orders.missing`: cố ý tạo message không định tuyến được để kích hoạt `ReturnListener`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;
import com.rabbitmq.client.ReturnListener;
import com.rabbitmq.client.ShutdownSignalException;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class ClientLifecycleDemo {
    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.created.q";
    private static final String ROUTING_KEY = "orders.created";

    public static void main(String[] args) throws Exception {
        String routingKey =
                args.length == 0 ? ROUTING_KEY : args[0];

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        try (Connection connection =
                     factory.newConnection("orders-lifecycle-demo");
             Channel channel = connection.createChannel()) {

            // 1. Theo dõi việc đóng connection và channel.
            connection.addShutdownListener(
                    cause -> logShutdown("connection", cause));
            channel.addShutdownListener(
                    cause -> logShutdown("channel", cause));

            // 2. Theo dõi automatic recovery.
            if (connection instanceof Recoverable) {
                ((Recoverable) connection).addRecoveryListener(
                        new RecoveryListener() {
                            @Override
                            public void handleRecoveryStarted(
                                    Recoverable recoverable) {
                                System.err.println(
                                        "Connection recovery started");
                            }

                            @Override
                            public void handleRecovery(
                                    Recoverable recoverable) {
                                System.out.println(
                                        "Connection recovery completed");
                            }
                        });
            }

            // 3. Topology: direct exchange -> queue.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            // 4. Nhận các message bị trả lại khi mandatory=true.
            channel.addReturnListener(new ReturnListener() {
                @Override
                public void handleReturn(
                        int replyCode,
                        String replyText,
                        String returnedExchange,
                        String returnedRoutingKey,
                        AMQP.BasicProperties properties,
                        byte[] body) {

                    String id = properties == null
                            ? "unknown" : properties.getMessageId();

                    System.err.printf(
                            "RETURN id=%s code=%d text=%s "
                            + "exchange=%s key=%s bytes=%d%n",
                            id, replyCode, replyText,
                            returnedExchange, returnedRoutingKey,
                            body.length);
                }
            });

            // 5. Confirm cho producer.
            channel.confirmSelect();

            String eventId = UUID.randomUUID().toString();
            String json = "{\"eventType\":\"OrderCreated\","
                    + "\"description\":\"Đơn hàng đã tạo\","
                    + "\"eventId\":\"" + eventId + "\"}";

            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .deliveryMode(2)
                            .messageId(eventId)
                            .build();

            // 6. mandatory=true để broker trả lại bản tin
            // khi không có queue nào nhận.
            channel.basicPublish(
                    EXCHANGE, routingKey, true, props, body);

            // 7. Chờ confirm; ACK không đồng nghĩa đã được route.
            channel.waitForConfirmsOrDie(5_000);

            System.out.println("Publisher confirm completed. id="
                    + eventId + ", routingKey=" + routingKey);
            System.out.println(
                    "Nhấn Enter để kết thúc và đóng tài nguyên.");

            // Giữ demo sống đủ lâu để quan sát đóng / recovery.
            System.in.read();
        }
    }

    private static void logShutdown(
            String resource, ShutdownSignalException cause) {
        System.err.printf(
                "SHUTDOWN resource=%s appInitiated=%s "
                + "connectionLevel=%s reason=%s cause=%s%n",
                resource,
                cause.isInitiatedByApplication(),
                cause.isHardError(),
                cause.getReason(),
                cause.getCause());
    }
}
```

Khi dùng `orders.missing`, cần kỳ vọng **RETURN** xuất hiện vì binding mẫu chỉ khai báo `orders.created`. Chương trình có thể vẫn in `Publisher confirm completed`: đây là kết quả confirm và **không chứng minh routing thành công**. Vì callback có thể chạy ở luồng khác, thứ tự các dòng `println` không nhất thiết phản ánh chính xác thứ tự các frame AMQP; hãy phân biệt **thứ tự sự kiện giao thức** với **thứ tự hiển thị log**.

Chương trình kết thúc khi bấm Enter; `try-with-resources` gọi close cho channel rồi connection. Shutdown callback có `appInitiated=true` trong trường hợp đóng chủ động, đó là hành vi dự kiến. Lưu ý nếu channel/connection bị lỗi trước khi thực thi `System.in.read()`, chương trình có thể ném exception và kết thúc sớm; đây là demo chẩn đoán, không phải service có vòng xử lý vô hạn.

## 6. Automatic recovery: theo dõi và hiểu giới hạn

Java Client 5.x mặc định hỗ trợ **automatic connection recovery** và **topology recovery**. Khi gặp các lỗi kết nối ngoài dự kiến như socket lỗi, heartbeat timeout hoặc I/O failure, client có thể kết nối lại rồi phục hồi channel, listener, publisher-confirm mode, queue/exchange/binding/consumer mà client quản lý được. Các sự kiện này có thể theo dõi qua `RecoveryListener`:

```java
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;

if (connection instanceof Recoverable) {
    ((Recoverable) connection).addRecoveryListener(
        new RecoveryListener() {
            @Override
            public void handleRecoveryStarted(
                    Recoverable recoverable) {
                System.out.println("Recovery started");
            }

            @Override
            public void handleRecovery(
                    Recoverable recoverable) {
                System.out.println("Recovery finished");
            }
        });
}
```

**Recovery không bao phủ mọi lỗi:**

| Tình huống | Kỳ vọng phù hợp |
| --- | --- |
| Kết nối đã thành công, sau đó mạng đứt | Automatic recovery có thể được kích hoạt và thử kết nối lại. |
| Lần đầu gọi `factory.newConnection()` thất bại | **Không có automatic recovery cho bước tạo kết nối ban đầu**; ứng dụng cần retry có giới hạn/backoff ở tầng bootstrap. |
| Ứng dụng chủ động `connection.close()` | Không tự khởi chạy automatic recovery. |
| Channel bị broker đóng do lỗi `PRECONDITION_FAILED` hoặc tài nguyên không tồn tại | Không tự khôi phục channel đã đóng do lỗi này; cần sửa nguyên nhân, sau đó tạo channel mới nếu thích hợp. |
| Client đang ở trạng thái recovery nhưng publisher gọi `basicPublish` | Có thể bị từ chối bằng exception; client **không lưu một hàng đợi nội bộ để phát lại tự động**. |
| Kết nối đứt sau `basicPublish` nhưng trước confirm | **Không biết chắc** broker đã lưu bản tin hay chưa; ứng dụng phải xử lý xác nhận và khả năng phát lại an toàn. |

Trong production, hãy dùng publisher confirms cùng một **nguồn message có thể phát lại** (outbox hoặc store bền vững). Nếu chưa nhận confirm do lỗi mạng, giữ lại event ID khi retry để consumer có thể xử lý idempotent. Không gửi lại payload ngay trong `ShutdownListener` hay `RecoveryListener`; chuyển tín hiệu thành công việc cho bộ điều phối publisher và chỉ publish khi điều kiện vận hành phù hợp.

### Không để callback cản trở luồng I/O

Callback có thể được Java Client gọi trên các luồng dành cho giao tiếp hoặc dispatch sự kiện. Vì vậy:

- Ghi log/metric ngắn gọn, an toàn luồng; không `sleep`, không đợi confirm đồng bộ và không thực hiện retry hàng loạt bên trong listener.
- Khi phải lưu một returned message, cân nhắc đẩy dữ liệu cần thiết sang hàng đợi nội bộ có giới hạn hoặc persistence riêng; thiết kế rõ việc gì xảy ra nếu hệ thống nội bộ đã đầy.
- Bảo đảm logic callback không làm hỏng đường truyền vì exception chưa xử lý; cấu hình `ExceptionHandler` khi cần quan sát exception phát sinh trong callback/consumer.
- Quản lý listener gắn với **tài nguyên thực sự sử dụng**; tránh đăng ký lặp một callback khi logic ứng dụng tự tạo lại channel.

## 7. Thiết kế trạng thái phát hành tin cậy

Đối với publisher có yêu cầu đáng tin cậy, nên quản lý trạng thái theo **business event ID** và theo dõi hai khía cạnh độc lập: có được broker xác nhận hay chưa, và có được định tuyến đến queue đích hay không.

| Sự kiện quan sát | Điều chắc chắn có thể kết luận | Hướng xử lý hợp lý |
| --- | --- | --- |
| `basic.return` với `NO_ROUTE` | Bản tin bị trả vì không có queue đích theo cờ `mandatory`. | Kiểm tra exchange/binding/routing key; giữ bản tin và báo routing failure. |
| Publisher `basic.ack`, **không có return** trong điều kiện theo dõi đầy đủ | Broker đã xác nhận lần publish; việc bảo đảm lưu trữ tùy queue/đích và chế độ message. | Chỉ đánh dấu publish thành công sau khi đã xét cả kết quả routing và confirm. |
| Publisher `basic.nack` | Broker không thể nhận trách nhiệm về lần publish. | Theo dõi bản tin còn tồn, retry có giới hạn/backoff và giữ business ID. |
| Mất connection hoặc timeout trước confirm | Kết quả publish **không xác định**; broker có thể đã nhận/lưu. | Giữ event chưa hoàn tất; khi hệ thống ổn định, retry an toàn với idempotency. |
| `ShutdownListener` báo đóng channel do lỗi cấu hình | Channel đã vô hiệu; gửi tiếp trên channel đó không có tác dụng. | Chẩn đoán, sửa lỗi topology/quyền, tạo channel mới khi thích hợp. |
| `RecoveryListener` báo hoàn thành | Kết nối/channel được hỗ trợ đã qua quá trình phục hồi. | Mở lại luồng publish theo state của ứng dụng và xử lý các in-flight message chưa chắc chắn. |

**Chú ý khi xác định “không có return”:** Sự vắng mặt của log return **không đủ** để khẳng định routing thành công nếu listener đăng ký muộn, process crash, callback chưa kịp xử lý, hoặc theo dõi không đầy đủ. Với thông lượng cao, phải thiết kế tương quan trả về với xác nhận trên channel và quản lý các sự kiện chưa hoàn tất có kiểm soát.

### Theo dõi bằng metric và log

Một số phép đo hữu ích cho vận hành:

- Số lần connection/channel shutdown theo `initiator` và loại lỗi, kèm tỉ lệ `unexpected shutdown`.
- Số lần `basic.return` theo exchange, nhóm routing key và reply code; tránh gắn event ID trực tiếp làm nhãn metric vì cardinality rất cao.
- Số lần recovery bắt đầu/kết thúc, thời gian recovery và thời gian connection không sẵn sàng.
- Số message đang chờ confirm, độ trễ confirm, `nack`, retry và tồn kho outbox chưa phát hành.
- Số message trả về không có phương án xử lý, cùng trạng thái nguồn dữ liệu lưu lại để phát hành sau.

RabbitMQ Management UI và Prometheus/Grafana có thể hỗ trợ quan sát kết nối, channel, message rates và các thống kê broker. Tuy nhiên, chỉ **ứng dụng publisher** mới có đầy đủ ngữ cảnh về event ID, lỗi routing, quyết định retry và trạng thái nghiệp vụ.

## 8. Bài thực hành kiểm chứng

Sử dụng broker thử nghiệm, queue `orders.created.q` và ví dụ `ClientLifecycleDemo` ở mục 5. Mỗi bài cần ghi lại log, kết quả và giải thích:

**Bài 1 — Đóng có chủ đích.** Chạy chương trình với routing key mặc định; sau khi nhận confirm, bấm Enter. Kiểm tra `ShutdownListener` được gọi trên channel/connection và `isInitiatedByApplication()` phản ánh việc đóng do ứng dụng.

**Bài 2 — Return vì routing key sai.** Chạy chương trình với đối số `orders.missing`. Quan sát `RETURN`, reply code (thường `312 / NO_ROUTE`), rồi quan sát confirm. Giải thích vì sao confirm ACK có thể xuất hiện cùng return.

**Bài 3 — Bỏ mandatory.** Đổi đối số `true` trong `basicPublish` thành `false` ở môi trường thực hành, gửi routing key sai một lần nữa. Giải thích vì sao không thấy callback return và hậu quả nếu chỉ dùng confirm để phát hiện routing failure.

**Bài 4 — Channel error.** Trong một bản sao code thử nghiệm, tạo một thao tác declare queue không tương thích với queue đã tồn tại hoặc publish đến exchange không tồn tại. Quan sát channel shutdown và giá trị `getReason()`; chỉ sử dụng topology dành riêng cho lab để tránh ảnh hưởng dữ liệu thật.

**Bài 5 — Mất connection và recovery.** Giữ chương trình đang chạy, tạm ngắt kết nối tới broker bằng môi trường lab hoặc khởi động lại broker lab. Kiểm tra các callback shutdown/recovery và sự thay đổi về khả năng publish. Ghi nhận các lần phát hành chưa được confirm nếu có.

**Bài 6 — Retry an toàn.** Thiết kế một outbox nhỏ (có thể là bảng database hoặc file trong lab) chứa event ID và payload. Mô phỏng trường hợp publish đã thực hiện nhưng confirm chưa tới. Sau recovery, phát lại event với **cùng business ID** và chứng minh consumer cần có cơ chế idempotency riêng để tránh ghi lặp nghiệp vụ.

### Bảng ghi kết quả mẫu

| Thử nghiệm | Có `ReturnListener`? | Có `ShutdownListener`? | Có publisher ACK? | Kết luận |
| --- | --- | --- | --- | --- |
| Gửi đúng key, không lỗi | Không mong đợi | Khi đóng app | Có thể có ACK khi bật confirm | Message đã được broker xác nhận; kiểm tra consumer để xác nhận đích nghiệp vụ. |
| Sai key, `mandatory=true` | Có, nếu không có alternate route | Khi đóng app | Có thể ACK | Message bị return vì không định tuyến được. |
| Sai key, `mandatory=false` | Không | Khi đóng app | Có thể ACK | Không có thông báo return, rủi ro mất message do routing. |
| Lỗi protocol cấp channel | Không nhất thiết | Có ở channel | Không nhất thiết | Cần sửa nguyên nhân làm channel đóng. |
| Ngắt kết nối | Không nhất thiết | Có thể ở connection/channel | Có thể chưa nhận | Trạng thái publish chưa xác định; theo dõi recovery. |

> Trong môi trường lab, callback có thể không xuất hiện đúng thứ tự dòng console khi có nhiều luồng. Dùng thời gian, tên connection/channel, event ID và log phía broker để đối chiếu. Không dùng restart hoặc phá hủy tài nguyên production cho bài thực hành.

## 9. Những lỗi triển khai thường gặp

**Dùng ReturnListener khi không bật mandatory.** Listener vẫn được đăng ký nhưng broker thường không trả message không định tuyến được. Cần dùng overload `basicPublish(exchange, routingKey, true, props, body)` khi muốn phát hiện lỗi routing này.

**Xem callback shutdown là lỗi nghiêm trọng trong mọi trường hợp.** `close()` của ứng dụng cũng tạo shutdown signal. Luôn kiểm tra `isInitiatedByApplication()` và nguyên nhân trước khi phát cảnh báo.

**Nhầm confirm ACK với queue delivery.** Với mandatory unroutable, broker có thể return rồi ACK. Chỉ xem confirm mà không xem return dẫn đến đánh dấu thành công giả.

**Giả định auto recovery tự lưu và phát lại message.** Client không tự buffer các publish trong lúc kết nối gián đoạn; các publish chưa xác nhận cần được ứng dụng bảo vệ bằng outbox, confirms và retry có idempotency.

**Cố phục hồi channel đóng do lỗi giao thức như lỗi mạng.** Một channel bị đóng vì `PRECONDITION_FAILED` sẽ không được client tự phục hồi. Cần sửa sai khác cấu hình trước.

**Lấy `isOpen()` làm kiểm tra duy nhất.** Trạng thái có thể đổi ngay sau lệnh kiểm tra; vẫn phải xử lý exception và kết quả từ callback.

**Gửi lại trong callback.** Callback có thể chạy trong ngữ cảnh cần phản hồi nhanh; thao tác mạng, I/O nặng, khóa chờ hoặc gọi lại publish trên cùng channel dễ gây nghẽn và lỗi cạnh tranh.

**Đăng ký listener nhiều lần qua mỗi lần khôi phục.** Khi client tự phục hồi listener đã đăng ký, việc ứng dụng cũng chủ động đăng ký lặp lại có thể gây ghi log/cảnh báo trùng. Quản lý listener theo vòng đời channel/connection rõ ràng.

## 10. Câu hỏi tự kiểm tra

1. Sự khác nhau giữa `ShutdownListener` của connection và channel là gì? Trường hợp nào chỉ channel bị đóng?
2. `isHardError()` và `isInitiatedByApplication()` lần lượt cho biết điều gì?
3. Tại sao `getReason()` có thể `null` khi connection mất?
4. Vì sao sử dụng `channel.isOpen()` trước `basicPublish(...)` vẫn có thể gặp lỗi?
5. Khi nào RabbitMQ gửi `basic.return`? Điều kiện `mandatory` ảnh hưởng thế nào?
6. Làm sao một message vừa bị return do `NO_ROUTE` vừa nhận publisher confirm ACK?
7. Automatic recovery có áp dụng cho lần đầu gọi `newConnection()` thất bại và channel đóng do `PRECONDITION_FAILED` không?
8. Nếu kết nối đứt giữa `basicPublish` và publisher confirm, vì sao ứng dụng cần lưu lại event ID và có idempotent consumer?
9. Những dữ liệu nào nên đưa vào log/metric mà không làm lộ payload hoặc gây cardinality cao?

## Tài liệu tham khảo

- [RabbitMQ — Java Client API Guide: Handling Unroutable Messages, Shutdown Protocol, Automatic Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ Java Client Javadoc — Channel](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html)
- [RabbitMQ Java Client Javadoc — ShutdownSignalException](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ShutdownSignalException.html)
- [RabbitMQ Java Client Javadoc — ReturnListener](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ReturnListener.html)
