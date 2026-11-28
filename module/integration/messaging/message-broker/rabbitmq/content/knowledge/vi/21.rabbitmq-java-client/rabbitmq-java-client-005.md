# Xác nhận thủ công trên đúng channel trong mã Java

## 1. Mục tiêu bài học và bối cảnh

Sau bài này, bạn có thể:

- Giải thích vì sao `deliveryTag` chỉ có hiệu lực **trên channel nhận message** và không thể chuyển sang channel khác để xác nhận.
- Dùng RabbitMQ Java Client (AMQP 0-9-1) để tiêu thụ message với `autoAck = false` và gọi `basicAck` đúng lúc.
- Xử lý lỗi bằng `basicNack` hoặc `basicReject`; phân biệt `multiple` với `requeue` và với publisher confirms.
- Chẩn đoán lỗi `PRECONDITION_FAILED - unknown delivery tag`, message bị treo ở trạng thái unacknowledged và vòng lặp redelivery.
- Thiết kế consumer có nhiều luồng xử lý, chia sẻ connection hợp lý, khôi phục sau mất kết nối và chống xử lý trùng.
- Áp dụng cùng nguyên tắc cho `@RabbitListener` với Spring AMQP khi cần xác nhận thủ công.

Bài thuộc chương **RabbitMQ Java Client** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding và routing; thực hành Java/Spring AMQP, publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

**Tình huống xuyên suốt:** Consumer đọc `orders.work`, lưu kết quả vào cơ sở dữ liệu, rồi xác nhận message. Một lỗi tưởng nhỏ — tạo channel mới để gọi `basicAck` — có thể khiến channel bị RabbitMQ đóng và message được giao lại. Để an toàn, ứng dụng cần giữ chính xác cặp **channel đã nhận + delivery tag của lần giao đó**.

> **Phạm vi:** Ví dụ trong bài dùng `com.rabbitmq.client.Channel` của Java Client theo giao thức **AMQP 0-9-1**. API consumer offset tracking của **RabbitMQ Stream Java Client** là mô hình khác và không sử dụng `Channel.basicAck(deliveryTag, ...)`.

## 2. Channel và delivery tag: cặp định danh không thể tách rời

### 2.1. Connection khác channel thế nào?

- **Connection:** kết nối TCP/AMQP giữa ứng dụng và broker; có thể chứa nhiều channel.
- **Channel:** kênh logic bên trong một connection, nơi ứng dụng đăng ký consumer, nhận deliveries và gửi acknowledgements.
- **Consumer:** đăng ký bằng `basicConsume(...)` trên một channel; RabbitMQ gửi message cho consumer đó qua chính channel ấy.
- **Delivery tag:** số tăng theo thứ tự giao nhận **trong phạm vi channel**, do broker gắn vào `Envelope` của từng lần giao message.

Ví dụ một connection chứa hai channel:

```text
Connection C
│
├── Channel A
│   ├── deliveryTag = 1  -> OrderCreated(O-101)
│   ├── deliveryTag = 2  -> OrderPaid(O-101)
│   └── basicAck(2, false)  ✅ hợp lệ, ack delivery #2 của A
│
└── Channel B
    ├── deliveryTag = 1  -> OrderCreated(O-202)
    └── basicAck(2, false)  ❌ tag 2 của A không thuộc B
```

Trong ví dụ, nếu channel B chưa từng nhận delivery số 2 thì `basicAck(2, false)` gửi qua B gây lỗi `PRECONDITION_FAILED - unknown delivery tag 2` và **channel B bị đóng**. Nếu B cũng có một delivery tag 2 đang chờ, số 2 lại đại diện cho **delivery khác của B**, tuyệt đối không thể hiểu đó là xác nhận delivery của A.

**Nguyên tắc:** Xác nhận message bằng **đúng đối tượng `Channel` đã nhận lần giao đó** và **`delivery.getEnvelope().getDeliveryTag()` của chính callback**.

| Không phải | Thực chất |
| --- | --- |
| `deliveryTag` là ID message toàn hệ thống | Nó là ID **lần giao trên một channel** |
| Có thể lấy tag của channel A, ack trên B | Chỉ ack/nack/reject trên **channel A** |
| Tag là số thứ tự của queue | Tag tăng theo **delivery của channel**, có thể nhận từ nhiều consumer trên channel |
| Sau reconnect, tag cũ vẫn dùng được | Tag cũ có thể hết hiệu lực sau khôi phục kết nối |
| Ack message theo `messageId` | `basicAck` dùng **delivery tag**, còn `messageId` để chống trùng nghiệp vụ |

### 2.2. Xác nhận thủ công vận hành ra sao?

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant CH as Consumer Channel A
    participant S as Xử lý nghiệp vụ / Database
    Q->>CH: basic.deliver (deliveryTag=31)
    CH->>S: Validate, cập nhật trạng thái
    alt Thành công
        S-->>CH: Commit thành công
        CH->>Q: basic.ack(31, multiple=false)
    else Lỗi tạm thời
        S-->>CH: Không xử lý được
        CH->>Q: basic.nack(31, multiple=false, requeue=true)
    else Lỗi không thể xử lý
        S-->>CH: Payload sai vĩnh viễn
        CH->>Q: basic.reject(31, requeue=false)
        Note over Q: DLX nếu có cấu hình, ngược lại loại bỏ
    end
```

Khi gọi `basicConsume(queue, false, ...)`, tham số `false` là **`autoAck = false`**. RabbitMQ giữ delivery trong trạng thái **unacknowledged** đến khi nhận một trong các thông điệp `ack`/`nack`/`reject` hợp lệ, hoặc khi channel/connection đóng thì các delivery chưa được xác nhận có thể được đưa trở lại queue.

Không nên đặt `autoAck = true` khi công việc phải thành công trước khi RabbitMQ coi message đã xử lý. Ở chế độ đó, việc callback ném exception không thể yêu cầu broker phục hồi message chỉ dựa vào `basicAck` về sau.

### 2.3. Ack là xác nhận tiêu thụ, không phải publisher confirm

| Cơ chế | Ai gửi? | Xác nhận điều gì? | API |
| --- | --- | --- | --- |
| **Consumer acknowledgement** | Consumer gửi về RabbitMQ | Delivery này đã được consumer xử lý/tiếp nhận theo chính sách của ứng dụng | `Channel.basicAck(deliveryTag, false)` |
| **Publisher confirm** | RabbitMQ gửi về publisher | Broker xác nhận xử lý lệnh publish theo ngữ nghĩa confirm | `Channel.confirmSelect()`, confirm listener/`waitForConfirms` |
| **DB transaction commit** | Cơ sở dữ liệu | Thay đổi nghiệp vụ đã commit vào DB | API transaction của DB |

Ba việc độc lập. Ack consumer không cam kết DB đã commit nếu code gọi quá sớm; publisher confirm không nói consumer đã xử lý xong.

## 3. Các API quan trọng khi xác nhận thủ công

| API | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `basicConsume(queue, false, callback, cancelCallback)` | Đăng ký consumer **manual ack** | Cần xác nhận sau khi xử lý nghiệp vụ |
| `basicAck(tag, false)` | Xác nhận **chính một delivery** | Xử lý thành công |
| `basicAck(tag, true)` | Xác nhận **mọi delivery chưa ack có tag ≤ tag** trên cùng channel | Batch ack có kiểm soát, bảo đảm tất cả trước đó đã xong |
| `basicNack(tag, false, true)` | Không nhận thành công và yêu cầu **requeue** một delivery | Thử lại khi lỗi tạm thời, có giới hạn |
| `basicNack(tag, false, false)` | Không nhận thành công; **không requeue** | Route tới DLX nếu có, hoặc bị loại bỏ |
| `basicReject(tag, false)` | Từ chối **một delivery**, không requeue | Payload lỗi vĩnh viễn |
| `basicQos(10)` | Giới hạn số delivery chưa ack (prefetch) phù hợp phạm vi cấu hình | Ngăn consumer nhận quá nhiều việc chưa hoàn tất |

Tên tham số dễ nhầm:
- `basicAck(long deliveryTag, boolean multiple)`: tham số thứ hai là **multiple**, **không** phải `requeue`.
- `basicNack(long deliveryTag, boolean multiple, boolean requeue)`: tham số thứ hai là **multiple**, thứ ba mới là **requeue**.
- `basicReject(long deliveryTag, boolean requeue)`: chỉ áp dụng một delivery, không có `multiple`.

Với `requeue = false`, RabbitMQ chuyển message tới **dead-letter exchange (DLX)** nếu queue có cấu hình tương ứng và message có đường định tuyến hợp lệ; nếu không, message có thể bị loại bỏ. Không xem `basicReject(..., false)` là lưu trữ lỗi an toàn khi chưa thiết kế DLX/DLQ.

## 4. Ví dụ Java hoàn chỉnh: nhận và ack trên cùng channel

Ví dụ sử dụng thư viện Maven `com.rabbitmq:amqp-client` (khác dependency `com.rabbitmq:stream-client`). Cần RabbitMQ chạy ở `localhost:5672`, queue `orders.work` có thể tạo bằng ứng dụng với các thuộc tính bên dưới. Code sử dụng Java 11+.

```java
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class ManualAckSameChannel {

    private static final String QUEUE = "orders.work";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel consumerChannel = connection.createChannel()) {

            // Nếu queue đã tồn tại, khai báo phải khớp thuộc tính cũ.
            consumerChannel.queueDeclare(QUEUE, true, false, false, null);
            consumerChannel.basicQos(10);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long deliveryTag = delivery.getEnvelope().getDeliveryTag();

                // Chỉ bọc phần xử lý nghiệp vụ trong try/catch.
                // Nếu basicAck bị IOException, không được tự động nack cùng tag.
                try {
                    processOrder(delivery);
                } catch (InvalidPayloadException invalid) {
                    System.err.println("Invalid order, reject: " + invalid);
                    consumerChannel.basicReject(deliveryTag, false);
                    return;
                } catch (TransientProcessingException transientError) {
                    System.err.println("Temporary error: " + transientError);
                    // Ví dụ tối giản: requeue trực tiếp.
                    // Production: giới hạn retry và dùng delayed retry/DLQ.
                    consumerChannel.basicNack(deliveryTag, false, true);
                    return;
                } catch (RuntimeException unexpected) {
                    System.err.println("Unhandled business error: " + unexpected);
                    // Cần DLX/DLQ trước khi chạy production, nếu không sẽ mất dữ liệu.
                    consumerChannel.basicNack(deliveryTag, false, false);
                    return;
                }

                // Cùng channel đã đăng ký basicConsume; mỗi tag ack đúng một lần.
                consumerChannel.basicAck(deliveryTag, false);
                System.out.println("ACK tag=" + deliveryTag);
            };

            CancelCallback onCancel = consumerTag ->
                    System.err.println("Consumer cancelled: " + consumerTag);

            // false = manual acknowledgement
            consumerChannel.basicConsume(QUEUE, false, onDelivery, onCancel);

            System.out.println("Waiting for orders...");
            new CountDownLatch(1).await(); // giữ ví dụ hoạt động
        }
    }

    private static void processOrder(Delivery delivery) {
        String payload = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

        if (payload.isBlank()) {
            throw new InvalidPayloadException("Body is blank");
        }

        // Thay bằng kiểm tra payload và transaction nghiệp vụ idempotent:
        // orderService.applyOnce(eventId, payload);
        // Có thể ném TransientProcessingException khi gặp lỗi tạm thời.
        System.out.println("Processed: " + payload);
    }

    private static final class InvalidPayloadException
            extends RuntimeException {
        InvalidPayloadException(String message) { super(message); }
    }

    private static final class TransientProcessingException
            extends RuntimeException {
        TransientProcessingException(String message) { super(message); }
    }
}
```

Trong code:

1. `connection.createChannel()` tạo **consumerChannel**. Toàn bộ `basicConsume`, `basicAck`, `basicReject` và `basicNack` dùng **chính biến này**.
2. `delivery.getEnvelope().getDeliveryTag()` lấy tag của **delivery hiện tại**. Không lấy tag từ lần xử lý trước hoặc từ metadata nghiệp vụ.
3. `autoAck = false` đảm bảo callback tự quyết định khi nào broker coi delivery là hoàn tất.
4. `processOrder` chỉ thực hiện nghiệp vụ; ack sau khi phương thức hoàn tất **thành công**. Nếu ghi DB, phải đợi DB commit thành công.
5. Các nhánh lỗi trả về ngay sau `nack/reject` để tránh rơi xuống `basicAck` ở cuối callback.
6. `basicQos(10)` đặt giới hạn prefetch cho consumer, giúp tránh số delivery chờ ack tăng không kiểm soát.
7. Nếu chính lệnh `basicAck` báo lỗi I/O, ví dụ **không gửi thêm** `basicNack` cho tag đó. Kết quả ack có thể đã đến broker hoặc channel đã không còn hợp lệ; cần giám sát shutdown và chấp nhận redelivery theo cơ chế kết nối.

**Lưu ý về ví dụ:** `TransientProcessingException` mô tả loại lỗi do lớp service thực tế phát ra, còn `processOrder` mẫu chỉ kiểm tra body trống. Việc `basicNack(..., true)` có thể khiến message lỗi được giao lại ngay và tạo **requeue loop**. Trong production nên có chiến lược retry giới hạn số lần, độ trễ, DLX/DLQ và quan sát lỗi.

### 4.1. Mẫu rút gọn dễ nhớ

```java
// channel: chính channel dùng để basicConsume
channel.basicConsume("orders.work", false, (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();

    processAndCommit(delivery.getBody());  // mã nghiệp vụ của bạn
    channel.basicAck(tag, false);          // chỉ sau khi thành công
}, consumerTag -> {});
```

Mẫu này chỉ mô tả **happy path**; khi `processAndCommit` lỗi phải bổ sung chính sách nack/reject/retry. Tránh để exception nghiệp vụ bị handler mặc định ghi log rồi delivery mãi ở trạng thái unacknowledged.

## 5. Phản ví dụ: dùng sai channel để ack

Đây là **code cố tình sai**, chỉ dùng để hiểu lỗi:

```java
Channel channelA = connection.createChannel();
Channel channelB = connection.createChannel();

channelA.basicConsume("orders.work", false, (consumerTag, delivery) -> {
    long tagReceivedOnA = delivery.getEnvelope().getDeliveryTag();

    // SAI: message nhận trên channelA, lại xác nhận bằng channelB!
    channelB.basicAck(tagReceivedOnA, false);
}, consumerTag -> {});
```

Vì `deliveryTag` chỉ có hiệu lực trên channel A, thao tác trên B **không xác nhận delivery của A**. Broker có thể trả lỗi `PRECONDITION_FAILED - unknown delivery tag ...` và đóng channel B. Nếu một tag trùng số đang tồn tại trên B, lệnh này còn có nguy cơ xác nhận **delivery khác** trên B.

Sửa bằng một thay đổi mang tính nguyên tắc:

```java
channelA.basicConsume("orders.work", false, (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    processAndCommit(delivery.getBody());
    channelA.basicAck(tag, false); // ĐÚNG: cùng channel A
}, consumerTag -> {});
```

Lỗi thường gặp trong dự án:

- Consumer nhận message trên `consumerChannel` nhưng helper `ack(long tag)` lại tự gọi `connection.createChannel()`.
- Cấu hình một `Channel` toàn cục trong singleton; consumer khác vô tình dùng lại để ack.
- Mang `deliveryTag` sang service khác qua HTTP/Kafka/DB rồi ack bằng connection/channel mới.
- Spring listener đang có `Channel` tham số nhưng code gọi `connectionFactory.createConnection().createChannel()` để ack.
- Sau reconnect/recovery, giữ tag từ callback cũ và đem ack khi bối cảnh channel đã thay đổi.

Để phòng lỗi, hãy truyền **thao tác ack gắn với delivery** hoặc giữ cặp `(channel, deliveryTag)` trong phạm vi tác vụ xử lý phù hợp. **Không persist tag** vào DB như ID sự kiện bền vững.

## 6. Vì sao ack hai lần và `multiple = true` cũng gây lỗi?

### 6.1. Double ack

```java
long tag = delivery.getEnvelope().getDeliveryTag();

channel.basicAck(tag, false); // Lần đầu: hợp lệ
channel.basicAck(tag, false); // Sai: delivery đã ack rồi
```

Lần ack thứ hai có thể khiến broker đóng channel với `PRECONDITION_FAILED - unknown delivery tag ...`. Một biến thể kín đáo hơn:

```java
try {
    processBusiness(message);
    channel.basicAck(tag, false);
} catch (Exception e) {
    // NGUY HIỂM: nếu basicAck ở trên thất bại vì lỗi I/O/timeout,
    // cố basicNack tiếp cùng tag có thể tạo lỗi trùng hoặc ack/nack mơ hồ.
    channel.basicNack(tag, false, true);
}
```

Hãy tách **exception xử lý nghiệp vụ** ra khỏi **exception gửi ack/nack**. Mỗi delivery chỉ đi qua **một quyết định terminal** theo chính sách của ứng dụng: ack, nack hoặc reject. Lỗi kết nối sau đó được xử lý ở tầng connection/consumer lifecycle.

### 6.2. `multiple = true`: xác nhận dồn theo channel

Giả sử channel A đang có các delivery chưa xác nhận:

| Delivery tag | Trạng thái xử lý | Có thể ack? |
| ---: | --- | --- |
| 41 | Hoàn tất | Có |
| 42 | Đang ghi DB | Chưa |
| 43 | Hoàn tất | Có |

Gọi `channelA.basicAck(43, true)` **không chỉ** ack 43; nó ack mọi tag **chưa xác nhận ≤ 43** trên A, bao gồm cả **42 đang xử lý**. Nếu ứng dụng crash trước khi DB xử lý xong 42, message 42 có thể không được giao lại và công việc bị mất.

Dùng `basicAck(43, false)` nếu chỉ chắc chắn message 43 đã hoàn thành. Chỉ dùng `multiple = true` khi bảo đảm **tất cả delivery còn outstanding trong khoảng đó đều đã xử lý xong** và không có callback/worker khác cũng ack cùng dải.

### 6.3. Nhiều consumer trên cùng channel

Trên một channel, tag thuộc về **channel**, không thuộc riêng consumer. Nếu consumer A nhận tag 10 và consumer B nhận tag 11 trên **cùng channel**, `basicAck(11, true)` có thể xác nhận cả tag 10 dù consumer A chưa xử lý xong. Việc phân biệt `consumerTag` không làm `multiple=true` an toàn hơn.

Thực hành phổ biến: **một channel cho một consumer xử lý công việc riêng**, dùng `basicAck(tag, false)` để dễ giữ đúng quyền sở hữu delivery.

## 7. Nhiều thread, nhiều channel và xử lý bất đồng bộ

### 7.1. Cách tổ chức tài nguyên

```text
                      TCP Connection (dùng chung)
                               |
                   +-----------+-----------+
                   |                       |
               Channel A               Channel B
                   |                       |
            Consumer worker-A       Consumer worker-B
                   |                       |
              process(A)              process(B)
                   |                       |
           A.basicAck(tagA)        B.basicAck(tagB)
```

- **Connection** có thể được chia sẻ cho nhiều channel; tạo connection mới cho mỗi message là tốn kém.
- **Channel** là đối tượng có trạng thái. Java Client khuyến cáo tránh chia sẻ channel tùy tiện giữa các thread; một channel lâu dài cho mỗi consumer/worker là mô hình dễ bảo trì.
- Một callback consumer có thể chạy trong **dispatcher thread của Java Client**, khác thread đã tạo channel. Điều này là bình thường; callback ack qua **đúng channel của consumer**.
- Các delivery trên cùng channel được dispatch theo thứ tự, nhưng các channel khác nhau có thể được xử lý song song. Không suy ra thứ tự toàn cục giữa các channel.

### 7.2. Khi callback đẩy việc sang thread pool

Ví dụ chống chỉ định:

```java
// KHÔNG AN TOÀN nếu xử lý nền chưa xong mà callback ack ngay.
channel.basicConsume(queue, false, (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    workerPool.submit(() -> updateDatabase(delivery.getBody()));
    channel.basicAck(tag, false); // SAI: DB có thể vẫn đang chạy!
}, consumerTag -> {});
```

Nếu cần thread pool, phải **đợi tác vụ hoàn tất** rồi mới ack, bảo đảm giao dịch nghiệp vụ thành công. Việc ack từ thread khác có thể chấp nhận được trong một số thiết kế của Java Client **nếu vẫn dùng đúng channel và `multiple = false`**, đồng thời đồng bộ an toàn các thao tác trên channel. Ack dồn `multiple=true` từ nhiều worker xử lý bất đồng bộ có nguy cơ **double ack / commit vượt tiến độ**.

Một thiết kế an toàn hơn về mặt sở hữu channel:

1. Consumer giữ một channel riêng, prefetch giới hạn số message đang xử lý.
2. Callback chuyển payload và tag vào hàng đợi công việc có giới hạn; **không ack lúc submit**.
3. Worker hoàn thành DB transaction, ghi kết quả `SUCCESS` / `RETRYABLE` / `INVALID` cho một bộ phận điều phối ack.
4. Một luồng gửi ack/nack được kiểm soát riêng cho **channel đó**; gửi `basicAck(tag, false)` khi success, `basicNack`/`basicReject` theo chính sách lỗi.
5. Khi channel shutdown/recover, làm vô hiệu kết quả của delivery cũ nếu nó không còn thuộc lần giao hiện tại; dựa trên redelivery và idempotency để phục hồi.

Cơ chế này giúp tránh hai worker cùng ack tag và không ack trước khi nghiệp vụ kết thúc. Tuy nhiên cần xử lý race giữa shutdown và completion; không có thiết kế thread pool nào biến delivery tag thành ID ổn định qua kết nối.

### 7.3. Vì sao không tự tạo channel mới chỉ để ack từ worker?

```java
workerPool.submit(() -> {
    try (Channel newChannel = connection.createChannel()) {
        updateDatabase(body);
        newChannel.basicAck(tagFromOldChannel, false); // SAI
    }
});
```

Thread pool có thể dùng thread khác, **nhưng channel nhận delivery vẫn phải được giữ đúng**. Mỗi channel mới có bộ đếm delivery tag riêng; ack trên đó không liên quan đến message nhận trên channel cũ.

## 8. Mất kết nối, tự phục hồi và redelivery

### 8.1. Nếu DB commit xong nhưng ack chưa đến broker

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Consumer Java
    participant DB as Database
    R->>C: Giao message M, deliveryTag=73
    C->>DB: Cập nhật đơn hàng
    DB-->>C: COMMIT OK
    Note over C,R: Kết nối mất trước khi RabbitMQ nhận ack
    R-->>R: Requeue delivery chưa ack
    R->>C: Giao lại M sau reconnect
    C->>DB: Kiểm tra eventId (đã xử lý)
    DB-->>C: Đã có -> bỏ qua thay đổi trùng
    C->>R: Ack delivery tag MỚI
```

Consumer acknowledgement là cơ chế **at-least-once** trong những tình huống lỗi phổ biến: một message có thể được giao lại sau khi công việc đã commit mà ack bị mất. Vì thế:

- Gắn **eventId** hoặc khóa nghiệp vụ duy nhất trong payload; lưu vào bảng chống trùng cùng transaction xử lý.
- Khi gặp lại event đã xử lý, **ack delivery mới** sau khi xác định idempotent, không cập nhật DB thêm lần nữa.
- `Envelope.isRedeliver()` là dấu hiệu hữu ích, nhưng **không** phải cơ chế chống trùng đáng tin tuyệt đối; dùng ID nghiệp vụ bền vững.
- Không lưu delivery tag làm khóa idempotency vì tag có thể tái sử dụng ở channel khác và thay đổi sau reconnect.

### 8.2. Automatic recovery không cho phép dùng lại tag cũ

RabbitMQ Java Client hiện đại hỗ trợ tự khôi phục connection, channel, topology và consumer khi bị lỗi kết nối (mặc định bật từ client 4.0). Sau recovery, broker đặt lại bộ đếm delivery tag. Java Client có cơ chế **dịch delivery tag** và **không gửi acknowledgement mang stale tag** qua channel đã hồi phục.

Điều đó **không có nghĩa** ack cũ đã thành công. Message chưa ack có thể được broker giao lại. Khi xử lý kéo dài, hãy gắn kết quả bất đồng bộ với lần giao/consumer lifecycle; nếu channel đã mất và được khôi phục, không xem một lệnh ack muộn là đã hoàn thành công việc.

Quan trọng: **lỗi protocol đóng channel** như `PRECONDITION_FAILED - unknown delivery tag` **không tự kích hoạt automatic connection recovery** như một sự cố mạng. Sửa bug double ack/sai channel và có chiến lược tái tạo consumer/channel khi chúng đã bị đóng.

### 8.3. Cần cấu hình retry có giới hạn

`basicNack(tag, false, true)` là một **requeue ngay**; message có thể quay lại consumer đang lỗi và gây vòng lặp CPU/network. Một chiến lược vận hành tốt hơn:

- Phân biệt lỗi **tạm thời** (DB timeout, upstream unavailable) và lỗi **vĩnh viễn** (schema sai, thiếu field bắt buộc).
- Giới hạn số lần retry bằng chính sách retry rõ ràng. Có thể dùng retry queue với TTL/DLX để trì hoãn, hoặc cơ chế tương đương tùy topology.
- Chuyển message hết lượt retry vào DLQ/quarantine để phân tích; xác nhận hoàn tất luồng retry chỉ khi có cơ chế bền vững.
- Với **quorum queue**, xem xét delivery limit và dead-lettering của quorum queue; không coi requeue vô hạn là hành vi an toàn.

## 9. Spring AMQP: ack bằng Channel mà listener đang dùng

Với Spring AMQP, `@RabbitListener` có thể nhận `com.rabbitmq.client.Channel` làm tham số. Khi cấu hình `AcknowledgeMode.MANUAL`, phải ack/nack trên **đúng channel được framework truyền vào**.

Ví dụ Spring AMQP với một container factory chuyên dụng:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitConsumerConfiguration {
    @Bean
    SimpleRabbitListenerContainerFactory manualAckContainerFactory(
            ConnectionFactory springConnectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(springConnectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

Listener:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderManualAckListener {

    @RabbitListener(
        queues = "orders.work",
        containerFactory = "manualAckContainerFactory"
    )
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            processOrder(message.getBody()); // hoàn tất transaction nghiệp vụ
        } catch (InvalidPayloadException e) {
            channel.basicReject(tag, false); // DLX nếu được cấu hình
            return;
        } catch (TransientProcessingException e) {
            channel.basicNack(tag, false, true); // cần retry có giới hạn
            return;
        } catch (RuntimeException e) {
            channel.basicNack(tag, false, false); // DLX nếu được cấu hình
            return;
        }

        channel.basicAck(tag, false);
    }

    private void processOrder(byte[] payload) {
        // Thay bằng xử lý idempotent, ném exception nghiệp vụ khi lỗi.
    }

    static class InvalidPayloadException extends RuntimeException {}
    static class TransientProcessingException extends RuntimeException {}
}
```

Điểm cần nhớ:

- `org.springframework.amqp.rabbit.connection.ConnectionFactory` dùng để cấu hình container; `com.rabbitmq.client.Channel` dùng để ack trong callback. Đừng lẫn loại `ConnectionFactory` của Spring với `com.rabbitmq.client.ConnectionFactory` của native client.
- `message.getMessageProperties().getDeliveryTag()` thuộc **channel đang giao message đó**. Spring cung cấp channel đúng trong tham số `consume(..., Channel channel)`.
- Listener **không tự mở channel khác** chỉ để gọi `basicAck`.
- Nếu xử lý async hoặc sử dụng retry interceptor, cần thiết kế tương thích manual ack và hành vi exception của container để không ack hai lần; kiểm tra cấu hình listener đang sử dụng.
- Trong ví dụ, `requeue=true` chỉ là minh họa API; production cần giới hạn retry để tránh lặp nóng. Mọi exception không được xử lý phải có chính sách rõ ràng về trạng thái unacknowledged và container lifecycle.

## 10. Quan sát hệ thống và chẩn đoán lỗi

### 10.1. Triệu chứng và nguyên nhân

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `PRECONDITION_FAILED - unknown delivery tag N` | Ack trên channel khác, double ack, ack dồn sai hoặc tag cũ | Log `channelNumber` + tag + consumerTag; lần theo chỗ đăng ký `basicConsume` và chỗ ack |
| Channel bỗng đóng sau `basicAck` | Broker phát hiện protocol exception | Xem shutdown reason, fix bug rồi khởi tạo lại consumer/channel phù hợp |
| `messages_unacknowledged` tăng mãi | Thiếu nhánh ack/nack khi exception; handler chậm; callback chỉ submit async | Thêm xử lý terminal rõ ràng, theo dõi DB latency, điều chỉnh prefetch |
| Một message lặp liên tục | `basicNack(tag, false, true)` không có backoff/giới hạn | Retry delay, DLQ, alert và phân biệt lỗi vĩnh viễn |
| Một event được xử lý hai lần | DB commit trước ack, kết nối mất hoặc consumer crash | Upsert/idempotency theo `eventId`; ack delivery mới khi redelivery |
| Ack một message vô tình làm mất nhiều message | `basicAck(tag, true)` trên channel còn xử lý dở các tag thấp hơn | Dùng `multiple=false` khi không kiểm soát được toàn bộ dải |
| Worker ack thì báo lỗi sau reconnect | Kết quả worker cũ chạy sau recovery | Chặn completion cũ; không persist delivery tag; xử lý redelivery |
| Prefetch lớn nhưng throughput không tăng | DB nghẽn, CPU chậm, callback đồng bộ lâu | Đo latency, tối ưu xử lý, cấu hình prefetch theo tải thực |

### 10.2. Logging hữu ích

Tại thời điểm nhận và xác nhận, log theo cùng một context:

```text
RECEIVED eventId=evt-203 orderId=O-203 consumer=orders-worker-1
         channel=4 deliveryTag=121 redelivered=false
COMMITTED eventId=evt-203 transaction=tx-982
ACK_SENT eventId=evt-203 channel=4 deliveryTag=121 multiple=false
```

Ở Java Client, có thể lấy `channel.getChannelNumber()` để log **chỉ số channel**. Chỉ số này nhằm giúp chẩn đoán trong connection hiện hành; nó **không** thay thế identity của connection/channel khi điều tra qua reconnect. Nên bổ sung application instance, connection name, consumerTag và correlation ID để truy vết đầy đủ. Không nên log payload chứa thông tin nhạy cảm.

Đừng hiểu `ACK_SENT` là RabbitMQ đã trả về một phản hồi xác nhận riêng cho chính lệnh `basicAck`: AMQP consumer ack là lệnh không có phản hồi thành công đồng bộ riêng. Khi mất kết nối ở ranh giới gửi ack, ứng dụng có thể không chắc broker đã nhận hay chưa. Idempotency xử lý phần bất định đó.

### 10.3. Kiểm tra trên Management UI

Trong màn hình **Queues and Streams** của RabbitMQ Management:

1. Chọn `orders.work` và quan sát `Ready`, `Unacked`, số consumer và tốc độ deliver/ack.
2. Publish một message hợp lệ; sau khi DB commit và `basicAck`, số unacked quay về mức bình thường.
3. Gây một lỗi nghiệp vụ trong môi trường test; xác nhận nhánh `nack/reject` xảy ra như chính sách đã định và message đến DLQ nếu có.
4. Cố tình dùng sai channel trong một bài test cô lập; xem log `unknown delivery tag` và trạng thái channel bị đóng. Không thực hiện test phá channel trên production.
5. Mất kết nối trước ack, khôi phục và kiểm tra rằng duplicate event không làm DB thay đổi hai lần.

## 11. Bài thực hành: kiểm tra đúng channel và đúng thời điểm ack

**Chuẩn bị:** RabbitMQ hoạt động, Java Client dependency `com.rabbitmq:amqp-client`, queue `orders.work` và (nếu cần lưu lỗi) DLX/DLQ được tạo nhất quán.

| Bài test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| T1 — Thành công | Publish payload hợp lệ; xử lý DB thành công | Ack trên channel nhận, không còn unacked |
| T2 — Sai channel | Nhận bằng A, cố ack bằng B trong môi trường test | Không xác nhận được A; có thể `unknown delivery tag` / B bị đóng |
| T3 — Double ack | Ack cùng tag hai lần trong môi trường test | Phát hiện protocol error; sửa để chỉ một quyết định terminal |
| T4 — Lỗi tạm thời | Giả lập DB timeout, dùng chính sách retry giới hạn | Message được retry theo topology, không lặp vô hạn |
| T5 — Lỗi vĩnh viễn | Payload không hợp lệ, reject không requeue | Message tới DLQ nếu được cấu hình, hoặc bị loại bỏ theo chính sách |
| T6 — Crash sau commit | DB commit, tắt consumer trước ack | Message có thể được giao lại; idempotency ngăn cập nhật trùng |
| T7 — Hai consumer | Hai channel trên cùng connection, mỗi cái nhận message | Mỗi tag được ack bởi đúng channel của consumer tương ứng |
| T8 — Async worker | Giả lập task lâu, đảm bảo callback chưa ack trước khi hoàn tất | Ack sau khi commit; `multiple=false` tránh ack nhầm delivery chưa xong |

**Tiêu chí đạt:** Một người học giải thích được từ log **delivery thuộc channel nào**, **xử lý nghiệp vụ đã thành công chưa**, **đã gửi đúng một ack/nack/reject hay chưa**, và **nếu bị giao lại thì hệ thống có chống xử lý trùng hay không**.

## 12. Câu hỏi tự kiểm tra

1. **Channel A nhận delivery tag 15. Có thể gọi `channelB.basicAck(15, false)` không?** Không. Tag thuộc phạm vi A; số 15 trên B không đại diện cho delivery ở A.
2. **`basicAck(tag, false)` có nghĩa `requeue=false` không?** Không. Tham số `false` của `basicAck` là `multiple=false`.
3. **Vì sao phải chờ DB commit trước khi ack?** Ack trước commit có thể khiến broker coi message đã xử lý dù DB chưa lưu.
4. **Nếu ack sau commit, vì sao vẫn cần idempotency?** Kết nối có thể mất giữa commit và broker nhận ack, dẫn đến redelivery.
5. **Một callback submit task vào pool rồi ack ngay có đúng không?** Không nếu task chưa hoàn tất; kết quả DB có thể thất bại sau khi ack.
6. **`basicAck(50, true)` có tác dụng gì?** Ack mọi delivery chưa xác nhận có tag ≤ 50 trên **chính channel đó**.
7. **Callback chạy trên dispatcher thread khác thread tạo channel có phải luôn sai không?** Không. Điều bắt buộc là đúng channel, quản lý an toàn tương tranh và không double ack.
8. **Có thể dùng delivery tag để chống xử lý trùng sau reconnect không?** Không. Dùng khóa nghiệp vụ bền vững như `eventId`.

## 13. Ghi nhớ để áp dụng trong production

- Bật manual ack với **`autoAck=false`** và xác nhận **sau khi xử lý thành công**.
- Lấy tag từ **`delivery.getEnvelope().getDeliveryTag()` của callback hiện tại**.
- Luôn ack/nack/reject trên **đúng channel nhận delivery**, không mở channel khác để xác nhận.
- Ưu tiên **`basicAck(tag, false)`** khi xử lý độc lập hoặc bất đồng bộ; chỉ ack dồn khi mọi delivery trước đó đã hoàn thành.
- Thiết kế retry, DLQ, prefetch, recovery và **idempotency** cùng nhau; chuẩn bị cho redelivery và double processing ở tầng nghiệp vụ.
- Phân biệt consumer ack với publisher confirms và database transaction: mỗi cơ chế bảo vệ một chặng khác nhau.

## Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phạm vi delivery tag, ack/nack/reject, multiple, requeue, redelivery và prefetch.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): tạo channel, dùng DeliverCallback, thread safety, manual ack và automatic recovery.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): vòng đời consumer, connection recovery và giám sát.
- [RabbitMQ — Work Queues (Java tutorial #2)](https://www.rabbitmq.com/tutorials/tutorial-two-java): ví dụ consumer thủ công, acknowledgement và phân phối tải.
