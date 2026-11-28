# Lỗi `unknown delivery tag`, xác nhận hai lần và dùng sai channel

Khi xử lý message bất đồng bộ với RabbitMQ, consumer thường cần thông báo cho broker biết **delivery nào đã được xử lý xong**. Với chế độ xác nhận thủ công (*manual acknowledgements*), ứng dụng gọi `basicAck`, `basicNack` hoặc `basicReject` bằng một **delivery tag** do RabbitMQ cấp. Những thao tác này trông đơn giản, nhưng một lỗi thường gặp là:

```text
PRECONDITION_FAILED - unknown delivery tag 7
```

Lỗi có thể xuất hiện khi ứng dụng **ACK cùng một delivery hai lần**, sử dụng tag của **channel khác**, ACK sau khi channel cũ đã mất và được tạo lại, hoặc trộn sai cơ chế ACK tự động/thủ công. RabbitMQ thường phản hồi bằng **`406 PRECONDITION_FAILED` và đóng AMQP channel liên quan**. Điều nguy hiểm hơn là sử dụng tag trên channel sai **không phải lúc nào cũng phát sinh lỗi**: nếu trên channel sai đang tồn tại một delivery chưa ACK có cùng số tag, ứng dụng có thể xác nhận nhầm **message khác**.

Bài thuộc chương **Xác nhận xử lý** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, trong phạm vi xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, Java client và Spring AMQP. Nội dung giải thích cơ chế xác nhận, nhận diện lỗi, ví dụ Java/Spring, xử lý concurrent consumer, retry/dead-letter, idempotency, quan sát và kiểm thử.

> **Quy tắc cốt lõi:** Một delivery phải được xác nhận **đúng một lần, trên channel đã nhận delivery, khi channel ấy vẫn hợp lệ**, theo một chính sách ACK/NACK nhất quán. **Delivery tag không phải message ID, không phải khóa nghiệp vụ và không có ý nghĩa toàn cục trong broker.**

## 1. Delivery tag xuất hiện ở đâu?

Publisher gửi message đến **exchange**, RabbitMQ định tuyến theo **binding/routing key** tới một hoặc nhiều **queue**, rồi phân phối từng delivery tới consumer đã đăng ký. Mỗi delivery trên một AMQP channel được gắn với một số nguyên dương gọi là **delivery tag**.

```mermaid
flowchart LR
    P[Publisher] -->|basic.publish| EX[Exchange]
    EX -->|binding| Q[Queue: orders.jobs]
    Q -->|basic.deliver| C["Consumer trên Channel A<br/>deliveryTag=17"]
    C -->|basic.ack 17 trên Channel A| Q
```

Với RabbitMQ AMQP 0-9-1:

- Broker cấp delivery tag **tăng dần theo từng channel** trong suốt vòng đời channel đó.
- **Mỗi channel có dãy tag riêng**. Channel A có tag `1`, `2`, `3` và channel B cũng có thể có tag `1`, `2`, `3`.
- `basicAck`, `basicNack` và `basicReject` áp dụng tới **delivery outstanding trên channel hiện tại**, không mang theo một channel ID để broker tự tìm kiếm ở nơi khác.
- Tag không dùng để nhận diện một sự kiện xuyên **requeue/redelivery**, qua **restart** hoặc giữa các queue.
- Khi channel mới được tạo, dãy tag mới có vòng đời riêng; số tag có thể bắt đầu lại từ các giá trị nhỏ.

### Phân biệt bốn định danh dễ nhầm

| Định danh | Ai cấp / nơi lưu | Phạm vi | Có dùng để ACK không? |
| --- | --- | --- | --- |
| `deliveryTag` | RabbitMQ trên mỗi delivery | **Một AMQP channel** | **Có**, trên chính channel nhận delivery |
| `consumerTag` | Broker/client khi `basic.consume` | Đăng ký consumer trong channel | **Không**; dùng quản lý `basic.cancel` |
| `messageId` | Publisher đặt trong message properties | Hợp đồng ứng dụng, tùy độ tin cậy của nguồn | Không; có thể dùng đối soát |
| `eventId`/`orderId` | Ứng dụng nghiệp vụ | Xuyên publish, retry và redelivery khi được giữ ổn định | Không; dùng idempotency/tracing |

Ví dụ publisher gửi `eventId=evt-42`. Lần đầu consumer thấy `deliveryTag=9` trên Channel A; sau khi Channel A đóng, cùng message có thể được giao lại với `deliveryTag=1` trên Channel B. Việc có tag khác **không có nghĩa message nghiệp vụ khác**; ngược lại, hai delivery có tag bằng `1` trên hai channel **không có nghĩa cùng message**.

### ACK khác publisher confirm

| Tín hiệu | Đối tượng xác nhận | Hướng giao thức | Dùng tag nào? |
| --- | --- | --- | --- |
| **Publisher confirm** | Broker đã xử lý một lần publish theo đảm bảo tương ứng | Broker → publisher | Publish sequence number trên **publishing channel** |
| **Consumer acknowledgement** | Consumer xác nhận delivery đã được xử lý theo chính sách của ứng dụng | Consumer → broker | **Delivery tag trên consuming channel** |

Không lấy sequence number của publisher confirm để gọi `basicAck` cho consumer. Cũng không suy ra publisher confirm ACK nghĩa là consumer đã xử lý xong. Hai chặng hoạt động độc lập.

## 2. Khi nào RabbitMQ báo `unknown delivery tag`?

Nếu RabbitMQ nhận một ACK/NACK/reject với tag không hợp lệ trong **tập delivery chưa được giải quyết trên channel gửi lệnh**, broker không thể xác định delivery cần xử lý. Một phản hồi điển hình:

```text
channel error; protocol method: #method<channel.close>
(reply-code=406, reply-text=PRECONDITION_FAILED -
unknown delivery tag 7, class-id=60, method-id=80)
```

Định dạng log, `class-id` và `method-id` có thể khác theo API đã gọi và phiên bản broker; không nên dựa vào một chuỗi log chính xác từng ký tự để xử lý. Điểm quan trọng là **channel-level protocol exception**:

1. Broker gửi `channel.close` với lỗi `406 PRECONDITION_FAILED`.
2. **Channel đó bị đóng**, không còn dùng để ACK, consume hoặc publish tiếp.
3. Connection TCP/AMQP có thể vẫn mở và **các channel khác vẫn hoạt động**.
4. Các delivery chưa ACK trên channel bị đóng **có thể được requeue/redeliver nếu queue còn tồn tại và cơ chế cho phép**.
5. Ứng dụng phải sửa **nguyên nhân ACK sai**, không chỉ mở channel mới rồi lặp lại lỗi.

### Ba điều **không** nên suy ra từ lỗi

- **Không phải queue tự động bị xóa.** `406` ở channel không đồng nghĩa exchange, queue hay binding biến mất.
- **Không phải publisher confirm NACK.** Đây là lỗi xác nhận **delivery của consumer**, không phải tín hiệu kết quả publish.
- **Không phải bằng chứng duy nhất rằng message đã bị mất.** Nếu queue bền vững vẫn còn và delivery chưa ACK được requeue, message có thể được giao lại; nhưng hiệu ứng nghiệp vụ đã thực hiện trước lỗi có thể bị lặp.

## 3. Các tình huống tạo ra ACK sai

| Tình huống | Dòng lệnh sai | Hậu quả điển hình | Cách sửa |
| --- | --- | --- | --- |
| **ACK hai lần** | `basicAck(tag, false)` rồi `basicAck(tag, false)` | Lần thứ hai báo unknown tag, đóng channel | Một nơi duy nhất quyết định ACK/NACK |
| ACK rồi NACK lại | `basicAck(tag, false)` rồi `basicNack(tag, false, true)` | Tag đã được giải quyết; lệnh sau không hợp lệ | Loại bỏ logic xử lý lỗi chồng lấn |
| NACK/reject rồi ACK | `basicReject(tag, false)` rồi `basicAck(tag, false)` | Tag không còn outstanding | Trả về ngay sau một quyết định terminal |
| **ACK trên channel khác** | Nhận trên A, gọi `B.basicAck(tag, false)` | `406` **hoặc xác nhận nhầm delivery trên B** | Giữ đúng cặp `(channel, deliveryTag)` |
| ACK sau reconnect | Dùng tag của channel cũ lên channel mới | `406` hoặc ACK nhầm delivery có cùng số tag | Không mang delivery tag qua channel generation |
| **Trộn auto ACK và manual ACK** | Consume `autoAck=true` nhưng vẫn gọi `basicAck` | Broker đã coi delivery được xác nhận ngay khi gửi | Chọn đúng một ACK mode |
| Spring `AUTO` nhưng listener tự `basicAck` | Spring container đã tự ACK khi method thành công | Double ACK hoặc race, có thể `406` | Dùng `MANUAL` nếu ứng dụng tự ACK |
| `multiple=true` không có chiến lược | ACK hàng loạt các tag thấp hơn, rồi handler khác ACK lại | ACK trùng hoặc ACK trước khi xử lý | `multiple=false` mặc định; đồng bộ khi bulk ACK |
| ACK một số không phải delivery tag | Sử dụng message ID, index hoặc counter tự tạo | Tag không tồn tại trên channel | Lấy từ `getEnvelope().getDeliveryTag()` |
| Cùng channel cho tác vụ bất đồng bộ nhưng không quản lý vòng đời | Handler callback đến sau channel close/recovery | Unknown tag/AlreadyClosedException hoặc xử lý lại | Giữ channel ownership và generation guard |

### 3.1. ACK hai lần: một lỗi code rất nhỏ

```java
long tag = delivery.getEnvelope().getDeliveryTag();

channel.basicAck(tag, false); // ACK thứ nhất: hợp lệ
channel.basicAck(tag, false); // ACK thứ hai: lỗi
```

Sau ACK đầu tiên thành công, tag không còn trong tập unacknowledged của channel. Lệnh thứ hai không mang lại “an toàn hơn”; nó tạo **lỗi giao thức và đóng channel**.

Lỗi thường không nằm sát nhau như ví dụ trên, mà xảy ra vì hai nơi cùng có quyền ACK:

```java
try {
    processMessage(message);
    channel.basicAck(tag, false);      // Nhánh thành công
} finally {
    channel.basicAck(tag, false);      // ❌ ACK lại ngay cả khi đã thành công
}
```

Không đặt ACK trong `finally` khi logic đã có ACK/NACK ở các nhánh khác. `finally` phù hợp để **đóng tài nguyên ứng dụng**, không phù hợp để “xác nhận chắc chắn” một delivery khi kết quả nghiệp vụ chưa được phân loại.

### 3.2. ACK rồi vẫn chạy nhánh lỗi

Một lỗi tinh vi xuất hiện khi try-block bao gồm **cả xử lý nghiệp vụ và lệnh ACK**:

```java
try {
    processMessage(message);       // Có thể đã commit DB
    channel.basicAck(tag, false);   // Có thể lỗi do network/channel
} catch (Exception exception) {
    channel.basicNack(tag, false, true); // ❌ Không biết ACK đã được broker nhận chưa
}
```

Nếu `basicAck` đã đến broker nhưng client gặp lỗi sau đó, `basicNack` tiếp theo có thể là lệnh thứ hai cho cùng tag. Nếu channel đã đóng, NACK cũng không thể thực hiện. Cách an toàn hơn là **tách try/catch của nghiệp vụ với ACK** và xem lỗi ACK là kết quả **chưa chắc chắn**, để redelivery/idempotency xử lý.

### 3.3. Sai channel: đôi khi nguy hiểm hơn một lỗi 406

```text
Channel A: deliveryTag=1 -> eventId=evt-order-100  (chưa ACK)
Channel B: deliveryTag=1 -> eventId=evt-order-200  (chưa ACK)

Handler A: B.basicAck(1, false)   <-- SAI CHANNEL
```

Broker thấy trên **Channel B** có một delivery outstanding mang tag `1`, nên thao tác có thể xác nhận **`evt-order-200`**, dù handler chỉ xử lý `evt-order-100`. Không có `unknown delivery tag` để cảnh báo lúc này. Delivery trên A vẫn chưa ACK, còn B đã ACK **sớm hoặc sai đối tượng**.

Nếu Channel B không có delivery outstanding với tag `1`, RabbitMQ thường báo `406 unknown delivery tag`. Vì vậy **không thể dùng “không thấy lỗi 406” làm bằng chứng ACK đúng channel**.

### 3.4. Channel bị tạo lại sau sự cố

```text
T0: Channel A nhận deliveryTag=8, eventId=evt-42.
T1: Handler bất đồng bộ đang xử lý evt-42.
T2: Channel A bị đóng, connection recover, tạo Channel B.
T3: Callback cũ gọi Channel B.basicAck(8, false).
```

Tag `8` thuộc Channel A, **không được dùng trên B**. Nếu B chưa có tag `8`, lỗi `406`; nếu B đã có tag `8`, có thể ACK nhầm một delivery khác. Handler phải giữ **đúng channel nguồn**, kiểm tra thế hệ channel còn hiệu lực và chấp nhận khả năng work đã làm nhưng ACK không đến broker; consumer mới cần **idempotency** khi event được giao lại.

## 4. `basicAck`, `basicNack`, `basicReject` và tham số `multiple`

| Phương thức | Ý nghĩa | Có hỗ trợ `multiple`? | Đặc điểm |
| --- | --- | --- | --- |
| `basicAck(tag, false)` | ACK **một** delivery outstanding | Có (`true` để ACK nhiều) | Mẫu thông dụng và an toàn khi xử lý độc lập |
| `basicAck(tag, true)` | ACK các delivery outstanding **tới và bao gồm tag** trên channel | Có | Không dùng nếu những delivery trước đó chưa xử lý xong |
| `basicNack(tag, false, requeue)` | NACK **một** delivery | Có | `requeue=true` đề nghị đưa lại; `false` có thể dead-letter hoặc loại |
| `basicNack(tag, true, requeue)` | NACK nhiều delivery thuộc phạm vi tới tag | Có | Có thể ảnh hưởng những item đang xử lý khác |
| `basicReject(tag, requeue)` | Reject **một** delivery | Không | Không có chế độ bulk |

**`multiple=true` không có nghĩa “đã ACK hết những delivery hoàn tất”**. Nó áp dụng tới một **phạm vi delivery tags** theo channel. Nếu message có tag `10` được xử lý xong trước các tag `8`, `9` đang chạy, gọi `basicAck(10, true)` có thể ACK **cả delivery 8 và 9 dù nghiệp vụ của chúng chưa hoàn thành**.

Với `basicNack(..., requeue=false)`, message có thể được chuyển vào **dead-letter exchange (DLX)** nếu có cấu hình phù hợp; nếu không, có thể bị loại. DLX không phải bộ nhớ dự phòng tự động khi lập trình ACK sai.

### Vì sao bulk ACK dễ lỗi khi xử lý song song?

```text
Channel A nhận: tag=21, 22, 23, 24

Worker 1 xử lý tag=21: hoàn thành, basicAck(21, false)
Worker 2 xử lý tag=22: còn đang chạy
Worker 3 xử lý tag=23: hoàn thành, basicAck(23, true)   ❌

Kết quả nguy hiểm:
- Tag 22 có thể được ACK trước khi Worker 2 làm xong.
- Tag 23 được ACK, dù mục tiêu chỉ là xác nhận 23.
- Nếu Worker 2 sau đó ACK 22: tag đã được xử lý, có thể 406.
```

Đây là **lỗi logic concurrency**, không phải RabbitMQ “giao message trùng”. Với nhiều worker xử lý song song, lựa chọn mặc định là **`multiple=false`**, ACK độc lập từng delivery qua một cơ chế phối hợp channel an toàn.

### `multiple=true` khi nào hợp lý?

Khi một luồng trên channel xử lý **theo thứ tự** và chứng minh được tất cả các delivery trong một prefix đã hoàn tất, có thể ACK gộp để giảm số frame. Ví dụ consumer một luồng xử lý tuần tự tag 1 đến 100 và chỉ ACK sau mỗi nhóm 10 delivery.

Tuy nhiên, phải bảo đảm không có nhánh khác đã ACK/NACK/reject một tag trong phạm vi theo cách gây xung đột, và không có callback nào còn xử lý chưa xong. Việc gộp ACK là một **tối ưu hóa có điều kiện**, không phải cách sửa lỗi `unknown delivery tag`.

## 5. Mỗi delivery phải đi qua đúng một quyết định kết thúc

Để giảm lỗi, hãy thiết kế một **acknowledgement state machine** cho từng delivery:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: basic.deliver(channel, tag)
    RECEIVED --> PROCESSING: Bắt đầu handler
    PROCESSING --> BUSINESS_SUCCESS: Commit nghiệp vụ thành công
    PROCESSING --> BUSINESS_FAILED: Handler thất bại
    BUSINESS_SUCCESS --> ACK_REQUESTED: Gửi basic.ack(tag, false)
    BUSINESS_FAILED --> NACK_REQUESTED: Reject/Nack theo chính sách
    ACK_REQUESTED --> DONE: ACK được xử lý
    NACK_REQUESTED --> DONE: NACK/Reject được xử lý
    ACK_REQUESTED --> UNKNOWN: Channel/connection lỗi
    NACK_REQUESTED --> UNKNOWN: Channel/connection lỗi
    PROCESSING --> UNKNOWN: Channel đóng giữa lúc xử lý
```

`DONE` ở đây chỉ mô tả **trạng thái xử lý một delivery theo phía consumer khi có bằng chứng hợp lệ**. AMQP consumer acknowledgements không có một thông điệp “ack của ack” riêng để ứng dụng luôn biết broker đã nhận ACK. Nếu TCP/channel lỗi ngay sau khi gửi ACK, kết quả có thể không rõ và message có thể được giao lại.

**Điều kiện thiết kế:** chỉ có một thành phần quyết định một kết quả cuối cùng (`ACK`, `NACK` hoặc `REJECT`) cho mỗi cặp `(channel generation, deliveryTag)`. Sau khi yêu cầu terminal action đã được gửi, **không tự thử hành động khác trên cùng tag** chỉ vì I/O báo lỗi chưa rõ.

### Mã giả dễ kiểm toán

```text
onDelivery(channel, delivery):
  tag = delivery.deliveryTag
  try:
      processIdempotently(delivery.eventId, delivery.payload)
  catch permanentInvalidPayload:
      requestRejectOnce(channel, tag, requeue=false)
      return
  catch retryableBusinessError:
      scheduleRetryOrDeadLetterOnce(channel, tag)
      return

  requestAckOnce(channel, tag, multiple=false)

onAckTransportError:
  recordUnknownOutcome(eventId, channelGeneration, tag)
  do not nack same tag "just in case"
  let redelivery + idempotency handle uncertainty
```

Nếu `processIdempotently` commit DB rồi sau đó ACK bị mất, **cùng message có thể quay lại**. `eventId` và trạng thái bền vững tại hệ thống nghiệp vụ mới giúp phân biệt “đã xử lý thành công trước đây” với “đang cần xử lý lần đầu”.

## 6. Ví dụ RabbitMQ Java client: ACK một lần trên đúng channel

Mẫu Java client dưới đây giữ **một consuming channel**, bật manual acknowledgement (`autoAck=false`) và dùng **delivery tag từ chính callback của channel đó**. Handler xử lý tuần tự trong callback để tập trung vào an toàn ACK; hệ thống throughput cao có thể mở rộng bằng cách dùng nhiều channel/consumer riêng, hoặc một cơ chế ACK serialization cho xử lý bất đồng bộ.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class SafeManualAckConsumer {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbitmq.internal");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("orders-worker/manual-ack");
             Channel channel = connection.createChannel()) {

            channel.basicQos(16); // Giới hạn unacked deliveries.
            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String messageId = delivery.getProperties().getMessageId();

                try {
                    String payload = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);

                    // Thay bằng nghiệp vụ có transaction/idempotency.
                    processOnce(messageId, payload);
                } catch (InvalidPayloadException badPayload) {
                    // Chỉ reject không requeue khi đã thiết kế DLX/quarantine.
                    channel.basicReject(tag, false);
                    return;
                } catch (Exception processingFailure) {
                    // Cần DLX + retry có backoff; nếu không có DLX
                    // thì requeue=false có thể khiến message bị loại.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // ACK đặt NGOÀI catch xử lý nghiệp vụ:
                // lỗi ACK không được đổi thành NACK cùng tag.
                channel.basicAck(tag, false);
            };

            channel.basicConsume(
                    "orders.jobs", false, onDelivery,
                    consumerTag -> System.err.println(
                            "Consumer cancelled by broker: " + consumerTag));

            // Ở service thật, lifecycle manager sẽ điều phối shutdown.
            new CountDownLatch(1).await();
        }
    }

    private static void processOnce(String messageId, String payload)
            throws InvalidPayloadException {
        if (payload.isBlank()) {
            throw new InvalidPayloadException("Empty message");
        }
        System.out.println("Process " + messageId);
    }

    private static class InvalidPayloadException extends Exception {
        InvalidPayloadException(String message) { super(message); }
    }
}
```

**Để hiểu đúng đoạn mã:**

1. `basicConsume("orders.jobs", false, ...)` dùng **manual ACK**, không phải `autoAck=true`.
2. `tag` được lấy từ **envelope của delivery trên channel đang consume**. Mọi nhánh ACK/NACK đều gọi chính biến `channel` đó.
3. Thành công nghiệp vụ thì `basicAck(tag, false)` **một lần**. Handler lỗi thì một nhánh reject/nack rồi **`return`**, không rơi tiếp xuống ACK.
4. Exception từ `basicAck` nằm **ngoài** `try/catch` xử lý nghiệp vụ, nên không vô tình NACK sau một ACK có thể đã tới broker.
5. `basicQos(16)` hạn chế số delivery chưa ACK đang outstanding theo phạm vi QoS của consumer/channel. Nó không bảo đảm mỗi message được xử lý duy nhất.

Ví dụ minh họa cần bổ sung **shutdown hữu hạn, credential/TLS, retry policy/DLX, error handler, database transaction và health check** trước khi dùng thực tế. Hàm `processOnce` chỉ là placeholder, **chưa có idempotency bền vững**. `basicNack(..., requeue=false)` trong ví dụ **sẽ làm mất message khỏi queue chính** nếu không có cấu hình DLX/đường retry phù hợp; không sao chép hành vi này vào production mà chưa thiết kế xử lý lỗi.

### Không ACK ngay khi mới nhận

Mã sau thường tạo cảm giác throughput tốt nhưng không có bảo đảm xử lý:

```java
DeliverCallback wrong = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    channel.basicAck(tag, false); // ❌ ACK trước khi thực hiện nghiệp vụ.
    processOrder(delivery.getBody()); // Nếu crash, broker không redeliver.
};
```

Khi đã ACK, RabbitMQ có thể loại delivery khỏi tập chưa được xác nhận. Nếu handler tiếp tục thất bại, broker không thể dựa vào ACK để tự phục hồi công việc. Chỉ ACK sau khi **hiệu ứng nghiệp vụ mong muốn** đã được commit hoặc đã có cơ chế lưu ý định xử lý bền vững.

## 7. Làm việc bất đồng bộ: đừng tách tag khỏi channel

Consumer thường muốn nhận message nhanh rồi đưa nghiệp vụ vào một `ExecutorService`. Vấn đề là task có thể hoàn thành **khác thứ tự** và channel có thể đã được đóng/tạo lại trước khi callback trả về.

### Mẫu nguy hiểm: dùng biến channel toàn cục

```java
// Được gán lại khi reconnect.
volatile Channel currentChannel;

DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    executor.submit(() -> {
        processOrder(delivery.getBody());
        currentChannel.basicAck(tag, false); // ❌ Có thể là channel MỚI.
    });
};
```

Sau reconnect, `currentChannel` có thể trỏ sang channel khác. Task cũ lại ACK một tag thuộc channel cũ trên channel mới: **lỗi unknown delivery tag hoặc ACK nhầm một message khác**.

### Nguyên tắc phối hợp an toàn

Một triển khai bất đồng bộ nên:

1. Lưu **reference channel thực sự nhận delivery**, cùng một **generation ID** riêng cho mỗi lần tạo channel.
2. Cập nhật generation khi channel shutdown/recovery; callback cũ không được phát ACK lên channel mới.
3. Sử dụng một **điểm điều phối ACK/NACK** theo channel, để tránh các luồng đồng thời gọi thao tác không được phối hợp.
4. Mặc định ACK với `multiple=false`. Chỉ bulk ACK nếu có thuật toán xác định **prefix đã hoàn thành** và không double-ACK.
5. Giới hạn số task concurrent và số delivery unacked bằng prefetch/backpressure; tránh nhận vô hạn rồi giữ tag trong RAM.
6. Khi channel đã đóng, coi kết quả delivery là **chưa rõ theo broker**; dựa vào redelivery và idempotency, không chuyển tag cũ sang channel mới.

Mã giả của một bộ điều phối theo **channel generation**:

```text
generation = newGeneration()
channel = openConsumerChannel()
ackCoordinator = createSerializedCoordinator(channel, generation)

onDelivery(delivery):
  tag = delivery.deliveryTag
  capturedGeneration = generation
  submitBusinessWork(
      onSuccess: ackCoordinator.enqueue(ACK, tag, capturedGeneration),
      onFailure: ackCoordinator.enqueue(NACK, tag, capturedGeneration))

ackCoordinator.process(action):
  if action.generation != generation or not channel.isOpen():
      recordUncertainOutcome(action)
      return
  if action already terminal for this delivery:
      reject duplicate locally and log programming defect
      return
  if action.type == ACK:  channel.basicAck(action.tag, false)
  if action.type == NACK: channel.basicNack(action.tag, false, false)
```

Đây là **pseudocode thiết kế**, không phải mã Java client chạy độc lập. Bộ điều phối cần xử lý transaction, lỗi callback, shutdown giữa lúc task chạy và cập nhật trạng thái theo event ID. Chốt generation chỉ giảm nguy cơ gửi nhầm: race với broker đóng channel vẫn có thể xảy ra, nên **không được coi một `isOpen()` check là bảo đảm ACK chắc chắn tới broker**.

### Chia sẻ channel giữa nhiều consumer

Một AMQP channel có thể quản lý nhiều consumer registration, nhưng **delivery tags vẫn thuộc toàn channel**, không thuộc riêng từng consumer tag. Nếu consumer A và B dùng chung channel:

```text
Channel C:
  Consumer A nhận tag=31
  Consumer B nhận tag=32
  Consumer A nhận tag=33
```

Nếu A gọi `basicAck(33, true)` khi B chưa xử lý xong tag `32`, RabbitMQ có thể ACK luôn delivery của **B**. Vì vậy, `multiple=true` đặc biệt nguy hiểm khi nhiều consumer/worker chia chung channel; dùng `multiple=false` hoặc quản lý prefix toàn channel một cách chặt chẽ.

## 8. Spring AMQP: `AUTO`, `MANUAL` và `NONE` không giống nhau

Trong Spring AMQP, listener container (ví dụ `SimpleMessageListenerContainer` hoặc `DirectMessageListenerContainer`) điều phối việc nhận delivery và xác nhận. Thuộc tính `AcknowledgeMode` là **quy tắc của Spring**, cần phân biệt với đối số `autoAck` của RabbitMQ Java client.

| Spring `AcknowledgeMode` | Ai ACK delivery? | Ứng dụng có nên gọi `channel.basicAck`? |
| --- | --- | --- |
| `AUTO` | Listener container ACK sau khi listener hoàn tất thành công; xử lý lỗi theo cấu hình | **Không**. Dễ double ACK nếu tự gọi |
| `MANUAL` | **Code của ứng dụng** quyết định ACK/NACK/REJECT | **Có**, phải đúng channel/tag và xử lý đầy đủ các nhánh |
| `NONE` | Sử dụng chế độ AMQP auto acknowledgement (*noAck*) | **Không**. Broker coi delivery đã được xác nhận theo chế độ này |

**Điểm gây nhầm phổ biến:** `AcknowledgeMode.AUTO` của Spring **không đồng nghĩa AMQP `autoAck=true`**. Với Spring `AUTO`, container thường sử dụng cơ chế xác nhận sau khi listener thành công; còn `NONE` mới tương ứng cơ chế broker không đợi ACK thủ công.

### 8.1. Sai: `@RabbitListener` ở AUTO nhưng tự ACK

```java
// Cấu hình listener container ở AcknowledgeMode.AUTO.
@RabbitListener(queues = "orders.jobs")
public void onOrder(Message message, Channel channel) throws IOException {
    processOrder(message.getBody());
    channel.basicAck(
            message.getMessageProperties().getDeliveryTag(), false); // ❌
}
```

Khi phương thức trả về, container ở `AUTO` có thể **ACK thêm một lần**. Đó là **double acknowledgement**. Một biến thể khác: ứng dụng chủ động NACK rồi trả về bình thường, sau đó container lại gửi ACK; vẫn là hai quyết định trên cùng delivery.

**Cách sửa:** chọn một trong hai:

- Để container `AUTO` quản lý ACK: **bỏ hoàn toàn các lệnh `basicAck/basicNack` thủ công** và sử dụng cơ chế exception/error handler/retry theo framework.
- Chuyển container sang `MANUAL`: code listener **chịu trách nhiệm duy nhất** cho tất cả ACK/NACK, kể cả nhánh lỗi và xử lý bất đồng bộ.

### 8.2. Cấu hình MANUAL có chủ đích

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualAckConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory manualAckListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

`ConcurrentConsumers` và `prefetch` chỉ là **giá trị minh họa**; hãy chọn theo độ trễ downstream, RAM, số connection/channel và yêu cầu ordering. Với Spring Boot, cấu hình bean này phải thực sự được listener chỉ định qua `containerFactory`, không chỉ khai báo rồi mặc định mọi listener sẽ dùng nó.

### 8.3. Listener dùng đúng channel do container cung cấp

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderListener {
    private final OrderProcessingService service;

    public ManualOrderListener(OrderProcessingService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.jobs",
            containerFactory = "manualAckListenerContainerFactory")
    public void onOrder(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            service.processOnce(eventId, message.getBody());
        } catch (IllegalArgumentException invalidPayload) {
            // Cần DLQ/quarantine để tránh loại bỏ dữ liệu mà không theo dõi.
            channel.basicReject(tag, false);
            return;
        } catch (Exception processingFailure) {
            // Đưa vào DLX/retry có giới hạn nếu topology đã cấu hình.
            channel.basicNack(tag, false, false);
            return;
        }

        // Không nằm trong catch xử lý nghiệp vụ.
        channel.basicAck(tag, false);
    }
}
```

`OrderProcessingService` là thành phần nghiệp vụ **cần tự cài đặt**. `processOnce` phải giải quyết idempotency và ranh giới transaction; ném `IllegalArgumentException` chỉ minh họa lỗi payload rõ ràng, không phải chính sách phân loại lỗi production.

Lưu ý:

1. Listener nhận **`Channel` hiện tại** từ container, không tìm một bean/biến `Channel` toàn cục rồi ACK trên channel không liên quan.
2. Lấy **delivery tag từ chính `Message`** của lần gọi listener, không dùng counter riêng.
3. Các nhánh lỗi có `return`, nhánh thành công ACK một lần. **Không đặt ACK trong `finally`.**
4. Khi `basicAck` ném `IOException`, kết quả có thể chưa rõ; không NACK tag đó trong một catch chung. Idempotency phải chịu được redelivery.
5. `requeue=false` chỉ phù hợp nếu DLX/retry/quarantine đã được thiết kế. Nếu không có đường đó, message có thể bị loại; còn `requeue=true` tức thì có nguy cơ gây vòng lặp nóng.
6. Nếu listener chạy theo mô hình async và trả về trước khi nghiệp vụ kết thúc, phải sử dụng cơ chế ACK/lifecycle phù hợp. Không chuyển sang `@Async void` mà giữ `AUTO` rồi tưởng container sẽ chờ phần việc nền hoàn tất.

### 8.4. Tác động của retry interceptor, error handler và transaction

Một listener có thể bị ảnh hưởng bởi nhiều lớp:

```text
RabbitMQ delivery
    |
    v
Spring listener container (ACK mode)
    |
    +--> Advice / retry interceptor
    |
    +--> @RabbitListener handler
    |
    +--> Error handler / recoverer
    |
    v
Container quyết định ACK/NACK nếu đang AUTO
```

Nếu code **MANUAL** ACK một lần, rồi một advice/recoverer hoặc callback khác lại cố ACK/NACK trên cùng tag, lỗi vẫn xảy ra. Hãy đặt **ownership của ACK** rõ ràng:

- Với `AUTO`, để **container/retry/error handler** điều khiển kết quả delivery; handler chỉ biểu đạt thành công/thất bại bằng return/exception theo hợp đồng.
- Với `MANUAL`, application kiểm soát các điểm terminal; xác minh retry interceptor và error handler không tự tạo thêm hành động ACK/NACK mâu thuẫn.
- Nếu container sử dụng channel transaction, kiểm tra tương tác giữa `tx.commit`, rollback, ACK và database transaction. Không mặc định AMQP transaction là transaction phân tán chung với database.

Khi đổi `AcknowledgeMode` trong production, cần kiểm thử tất cả trường hợp success, retryable failure, poison message và shutdown để tránh một nhánh quên ACK khiến `messages_unacknowledged` tăng vô hạn.

## 9. Channel và delivery tag sau recovery, cancel và shutdown

Lỗi `unknown delivery tag` hay xuất hiện ngay sau **rolling deployment**, reconnect hoặc thay đổi concurrency. Nguyên nhân thường là luồng xử lý bất đồng bộ giữ tham chiếu/tag từ một **channel generation cũ**.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant A as Channel A / consumer cũ
    participant W as Business worker
    participant C as Channel B / consumer mới
    B->>A: basic.deliver(evt-42, tag=12)
    A->>W: Xử lý evt-42
    Note over A: Kết nối bị lỗi, Channel A đóng
    B->>C: basic.deliver(evt-42, tag=1) (redelivery)
    C->>W: Xử lý lại, kiểm eventId
    W-->>A: ACK tag 12 trên A (channel đã đóng)
    W-->>C: ACK tag 1 trên C sau khi xử lý/idempotency
```

Một **Channel A đã đóng** không thể dùng tiếp; nếu code cố gọi phương thức trên nó, Java client có thể ném `AlreadyClosedException` hoặc ngoại lệ tương đương. Nếu code âm thầm **thay A bằng B** nhưng vẫn dùng tag cũ `12`, đây là lỗi sai channel, có thể gây `406` hoặc ACK nhầm.

### Broker hủy consumer có làm mọi delivery tag lập tức không hợp lệ?

**Không nhất thiết.** Khi một đăng ký bị broker chủ động hủy (`basic.cancel`) nhưng channel vẫn mở, các delivery đã phát trước đó có thể vẫn cần ACK/NACK và có thể được xử lý theo vòng đời của channel/queue. Không suy luận “consumer bị cancel thì ACK mọi tag cũ đều chắc chắn sai”. Hãy phân biệt:

- **Consumer registration bị hủy:** không còn nhận delivery mới qua registration ấy; kiểm tra các delivery outstanding và channel còn mở.
- **Channel bị đóng:** không thể ACK bằng channel đó; chưa ACK có thể được requeue khi queue còn tồn tại.
- **Queue bị xóa:** delivery/message trong queue cũ có thể không còn; việc tạo queue mới không khôi phục message cũ.

Với Spring listener container, để framework phối hợp shutdown/recovery thay vì tự đăng ký lại consumer và chuyển tag cũ sang channel mới. Với Java client, nếu dùng automatic recovery, vẫn cần tránh callback nghiệp vụ cũ thao tác trên channel đã thay thế.

### `redelivered` không phải khóa idempotency

Cờ `redelivered` trên delivery có thể gợi ý message đã từng được giao, nhưng **không thay thế một `eventId` bền vững**. Ví dụ publisher gửi lại event vì mất confirm sẽ tạo một message mới, có thể có `redelivered=false` dù nghiệp vụ đã thực hiện trước đó. Idempotency phải được quyết định theo business key/event ID và trạng thái được lưu bền vững.

## 10. Đọc log và khoanh vùng lỗi `unknown delivery tag`

Một bản log đủ tốt cần nối được **lỗi channel** với **delivery đã được xử lý bởi code**. Không chỉ nhìn số tag vì giá trị ấy lặp lại giữa các channel/connection.

### 10.1. Thông tin cần có

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Application instance / pod | `orders-worker-07` | Xác định phiên đang gặp lỗi |
| Client-provided connection name | `orders-worker-07/consumer` | Tìm connection trên RabbitMQ Management |
| Vhost / queue / consumer tag | `/orders`, `orders.jobs`, `ctag-19` | Khoanh đúng consumer/queue |
| Channel identity / generation | `channelNumber=3`, `generation=12` | Chứng minh tag thuộc thế hệ nào |
| Delivery tag / event ID | `tag=42`, `evt-1008` | Liên kết delivery với nghiệp vụ |
| ACK mode | `MANUAL`, `autoAck=false` | Tìm trộn chế độ ACK |
| Quyết định terminal đã yêu cầu | `ACK`, `NACK`, `REJECT` | Tìm ACK/NACK trùng hoặc sai thứ tự |
| Thread / callback origin | `listener-2`, `async-worker-7` | Xác định race do xử lý song song |
| Reply code, reason | `406`, `unknown delivery tag 42` | Xác nhận channel-level protocol exception |
| Ngày giờ và deployment revision | timestamp, build version | Liên hệ với rolling deploy/recovery |

Ví dụ log ứng dụng **tối giản, không chứa payload nhạy cảm**:

```text
INFO delivery-received queue=orders.jobs channelGen=12 channelNo=3
     tag=42 eventId=evt-1008 thread=listener-2
INFO business-commit eventId=evt-1008 result=SUCCESS
INFO delivery-terminal-request channelGen=12 tag=42 action=ACK
WARN duplicate-terminal-request channelGen=12 tag=42 action=ACK
ERROR rabbitmq-channel-closed replyCode=406
     reason="PRECONDITION_FAILED - unknown delivery tag 42"
```

Đây là log **minh họa để minh chứng**, không phải RabbitMQ luôn tự in các dòng `duplicate-terminal-request`. Ứng dụng nên tự instrument một **local acknowledgement decision registry** ở môi trường debug nếu cần tìm lỗi khó tái hiện. Không log raw message body, password, secret hoặc thông tin cá nhân chỉ để tìm ACK tag.

### 10.2. Bắt sự kiện channel đóng trong Java

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ShutdownSignalException;

channel.addShutdownListener((ShutdownSignalException signal) -> {
    Object reason = signal.getReason();
    if (reason instanceof AMQP.Channel.Close close) {
        System.err.printf(
                "AMQP channel closed replyCode=%d replyText=%s%n",
                close.getReplyCode(), close.getReplyText());
    } else {
        System.err.println("Channel shutdown: " + signal);
    }
});
```

**Cách sử dụng:** đính listener khi channel được tạo, gắn kèm generation/connection name từ component sở hữu nó. Nếu `replyCode=406` và reason chứa `unknown delivery tag`, tập trung kiểm tra ACK/NACK code paths thay vì lập tức xóa queue hoặc reset cluster. `ShutdownListener` được gọi trên luồng callback của thư viện, nên chỉ ghi metric/đẩy sự kiện sang coordinator; không chạy tác vụ chẩn đoán dài trực tiếp trong callback.

### 10.3. Kiểm tra RabbitMQ CLI

Trong môi trường có quyền truy cập, ví dụ vhost `/orders`:

```bash
# Backlog và delivery chưa ACK theo queue.
rabbitmqctl list_queues -p /orders \
  name consumers messages_ready messages_unacknowledged

# Số consumer và unacked theo channel.
rabbitmqctl list_channels connection number consumer_count \
  messages_unacknowledged

# Connection còn mở sau khi channel lỗi hay không?
rabbitmqctl list_connections name user vhost state
```

Các dòng có `\` được viết theo shell POSIX; khi dùng PowerShell, đặt mỗi lệnh trên một dòng. Tên field phải đối chiếu bản RabbitMQ được triển khai. **Channel đã đóng có thể không còn trong danh sách `list_channels`**; muốn chẩn đoán tag sai, cần log phía ứng dụng và broker quanh thời điểm lỗi, không chỉ một ảnh chụp CLI sau sự cố.

### 10.4. Dùng RabbitMQ Management

Trong **RabbitMQ Management UI**, chọn vhost/queue/connection đúng để đọc:

- Channel và connection có còn tồn tại không?
- Consumer count có giảm bất thường ngay sau channel exception không?
- `messages_unacknowledged` có giảm vì channel bị đóng, đồng thời `messages_ready` tăng vì redelivery không?
- Có xuất hiện redelivery rate tăng hoặc nhiều consumer mới kết nối lại liên tục không?
- Queue là classic/quorum, có đang gặp vấn đề leader/quorum không?

Không suy ra **mọi** thay đổi `ready`/`unacked` đều do tag sai; số liệu còn bị ảnh hưởng bởi các consumer khác, TTL, policies và tốc độ message vào/ra. Dùng timestamp và event ID để đối chiếu.

## 11. Runbook khắc phục theo từng nguyên nhân

Khi phát hiện `PRECONDITION_FAILED - unknown delivery tag`, thao tác ưu tiên là **ngăn tái tạo cùng lỗi** và bảo toàn dữ liệu nghiệp vụ.

```mermaid
flowchart TD
    A["406 unknown delivery tag"] --> B[Thu log channel, tag, eventId, thread, ACK mode]
    B --> C{Consumer bị quản lý bởi Spring?}
    C -->|Có| D{ACK mode?}
    D -->|AUTO/NONE| E[Gỡ ACK/NACK thủ công hoặc chọn MANUAL]
    D -->|MANUAL| F[Kiểm tra handler, retry advice và ACK paths]
    C -->|Không| G[Kiểm tra Java client autoAck và channel reference]
    E --> H[Kiểm tra double decision, async race, reconnect]
    F --> H
    G --> H
    H --> I[Sửa logic, mở channel mới qua lifecycle hợp lệ]
    I --> J[Kiểm tra redelivery và idempotency]
    J --> K[Giám sát unacked, 406, consumer stability]
```

### Trình tự xử lý sự cố

1. **Nhận diện phạm vi:** lỗi channel của service nào, queue nào, build nào; connection còn sống không; có nhiều consumer trên channel bị đóng không.
2. **Ngừng vòng lỗi:** nếu service cứ mở channel → ACK sai → đóng channel, hạn chế restart/recovery loop; có thể tạm giảm concurrency hoặc rollback build gây lỗi.
3. **Xác nhận ACK mode:** Java `autoAck` true/false; Spring `AUTO`/`MANUAL`/`NONE`; kiểm tra cấu hình container thực tế chứ không chỉ annotation.
4. **Đối chiếu các đường gửi ACK:** thành công, catch, finally, retry interceptor, `CompletableFuture`, timeout callback và shutdown handler. Tìm trường hợp cùng `(channel generation, tag)` có hơn một terminal action.
5. **Tìm sai channel:** object `Channel` được lấy từ đâu? Có `volatile currentChannel` thay đổi sau reconnect? Có chia sẻ giữa nhiều handler/threads? Tag có được gắn với đúng channel nguồn?
6. **Kiểm tra bulk ACK:** nơi nào dùng `multiple=true`? Có worker xử lý out-of-order hoặc consumer chung channel chưa hoàn tất?
7. **Sửa code và kiểm thử tái hiện** trên vhost test, đặc biệt tình huống hai channel có tag số giống nhau (không có lỗi 406 nhưng vẫn ACK sai).
8. **Phục hồi channel/consumer** thông qua lifecycle đáng tin cậy, không tái sử dụng channel đã đóng. Quan sát consumer count và backlog.
9. **Đối soát hiệu ứng nghiệp vụ** từ source of truth; message chưa ACK có thể được giao lại, nên cần idempotency.
10. **Theo dõi sau deploy:** tỷ lệ channel exceptions, redelivery, ACK/NACK và backlog; tạo regression test cho lỗi đã sửa.

### Điều không nên làm

Không `queuePurge`, `queueDelete` hoặc xóa/redeclare exchange để “sửa” unknown tag: lỗi nằm trong **giao thức ACK của consumer**, xóa dữ liệu chỉ làm sự cố nặng hơn. Không bật AMQP autoAck ngay lập tức chỉ để hết lỗi `406` nếu nghiệp vụ cần khả năng xử lý lại sau crash.

## 12. Chính sách retry, DLX và idempotency sau channel exception

Một ACK sai có thể gây hiệu ứng dây chuyền:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Channel A / consumer
    participant DB as Database
    participant N as Channel B / consumer mới
    Q->>C: Deliver evt-42, tag=9
    C->>DB: Commit xử lý evt-42
    C->>Q: basic.ack(9)
    C->>Q: basic.ack(9) lần hai
    Q-->>C: 406 unknown delivery tag, đóng channel
    Note over Q: Các delivery khác chưa ACK có thể được redeliver
    Q->>N: Deliver evt-43, new tag=1
    N->>DB: Kiểm tra evt-43 đã xử lý hay chưa
    N->>Q: basic.ack(1) sau xử lý/idempotency
```

Vì RabbitMQ hỗ trợ cơ chế **at-least-once trong các điều kiện triển khai phù hợp**, consumer phải chấp nhận khả năng một message được xử lý lại khi ACK không được xác nhận chắc chắn. Để tránh nhân đôi hiệu ứng nghiệp vụ, dùng transactional idempotency:

```sql
-- Ví dụ PostgreSQL, minh họa ý tưởng; cần transaction nghiệp vụ.
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('billing', 'evt-42')
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Chỉ thực hiện cập nhật số dư/trạng thái nghiệp vụ
-- nếu INSERT thực sự thêm một hàng mới.
-- Cập nhật phải nằm trong cùng transaction với dấu đã xử lý.

COMMIT;
-- Sau commit thành công mới ACK delivery trên channel nguồn.
```

Phải có **unique constraint `(consumer_group, event_id)`** và kiểm tra row count/`RETURNING` để xác định event mới. Đoạn SQL là minh họa; không thực hiện nghiệp vụ bên ngoài transaction rồi chỉ lưu dấu trùng sau, vì sẽ có cửa sổ crash tạo hiệu ứng lặp. Với side effect qua dịch vụ ngoài (gửi tiền/email), cần idempotency key hoặc outbox/đối soát ở đích.

### ACK sai khác với lỗi xử lý cần dead-letter

- **Lỗi payload/handler:** có thể dùng `basicReject`/`basicNack` theo policy để đưa vào retry hoặc DLQ.
- **Lỗi `unknown delivery tag`:** broker đóng channel do lệnh xác nhận sai; không phải một lý do dead-letter thông thường và **không bảo đảm** mọi delivery đang unacked được chuyển vào DLQ.
- **Message đã được ACK nhầm trên channel khác:** nó có thể không được redeliver; RabbitMQ tin rằng consumer đã xác nhận delivery. Cần đo lường và đối soát nghiệp vụ để phát hiện lỗ hổng xử lý.
- **Channel mất trước ACK:** delivery chưa ACK có thể được requeue nếu queue còn tồn tại; ứng dụng phải idempotent.

Với quorum queue, delivery limit và dead-letter policies có thể ảnh hưởng quá trình requeue/redelivery của message lỗi nhiều lần. Điều này không thay đổi quy tắc **deliveryTag chỉ hợp lệ trên channel nguồn**. Một xử lý ACK sai không được sửa bằng cách tăng giới hạn retry hoặc kéo dài TTL.

## 13. Bộ bài thực hành tái hiện lỗi một cách có kiểm soát

Các bài tập sau **cố ý tạo lỗi giao thức**, chỉ thực hiện trên RabbitMQ **development/test**, vhost riêng và queue không chứa message của người dùng thật. Chuẩn bị Java client, RabbitMQ Management UI và quyền tạo exchange/queue/binding trong vhost thử nghiệm. Mỗi bài nên tạo connection/channel mới hoặc một phiên có trạng thái sạch; không dùng channel đã bị `406` để chạy bài tiếp.

### Bài A — Tái hiện ACK hai lần

1. Tạo queue test `lab.ack.double`, publish một message có `eventId=lab-double-01`.
2. Đăng ký consumer với `autoAck=false`.
3. Khi nhận delivery, lưu `tag = delivery.getEnvelope().getDeliveryTag()` và gọi `basicAck(tag, false)`.
4. Cố ý gọi **lần thứ hai** `basicAck(tag, false)` trên cùng channel.
5. Quan sát shutdown signal/log channel: dự kiến nhận **`406 PRECONDITION_FAILED - unknown delivery tag ...`**.
6. Xác minh connection có thể còn mở, nhưng channel lỗi không tiếp tục dùng; sửa mã để ACK đúng một lần.

**Điều cần giải thích:** hai lần ACK không tạo ra “exactly-once”. Lệnh thứ hai tham chiếu một tag không còn outstanding.

### Bài B — ACK rồi NACK trong một đường xử lý lỗi sai

1. Tạo một handler test thực hiện nghiệp vụ giả rồi ACK.
2. Cho mã phát sinh exception **sau** khi ACK, khiến catch chung gọi thêm `basicNack(tag, false, true)`.
3. Quan sát channel exception và kiểm tra message nào đã ACK hoặc redeliver.
4. Refactor: catch **chỉ bao quanh xử lý nghiệp vụ**, trả về sau NACK/REJECT; ACK nằm ngoài catch.
5. Lặp lại để xác minh không còn terminal action thứ hai cho một tag.

**Điều cần giải thích:** catch của thao tác ACK không thể mù quáng biến mọi lỗi thành NACK cùng tag.

### Bài C — Dùng sai channel mà không báo `406`

Thí nghiệm này quan trọng vì nó phơi bày trường hợp **silent wrong acknowledgement**:

1. Mở Channel A và Channel B trên cùng một connection thử nghiệm.
2. Cho A nhận một delivery chưa ACK mang tag `1`, và B nhận một delivery **khác** chưa ACK cũng mang tag `1`.
3. Trong handler của A, **cố ý gọi** `B.basicAck(1, false)` thay vì `A.basicAck(1, false)`.
4. Quan sát B có thể mất delivery outstanding vì tag `1` trên B hợp lệ; A vẫn có delivery chưa ACK.
5. Ghi lại `eventId` của cả hai delivery, kiểm tra trạng thái nghiệp vụ để thấy B đã được xác nhận **mà chưa xử lý**.
6. Sửa code để giữ `(Channel A, tag=1)` và `(Channel B, tag=1)` thành **hai cặp độc lập**; không dùng một biến channel toàn cục.

**Điều cần giải thích:** kiểm thử chỉ mong đợi `406` là chưa đủ. Sai channel đôi khi làm hệ thống mất việc nghiệp vụ **mà không có lỗi giao thức**.

### Bài D — `multiple=true` trong xử lý song song

1. Trên một channel nhận ba delivery tag `1`, `2`, `3`; giữ task của tag `2` chưa xử lý xong.
2. Hoàn tất tag `1` và tag `3` trước.
3. Cố ý gọi `basicAck(3, true)` khi tag `2` vẫn đang chạy.
4. Quan sát tag `2` có thể được xác nhận sớm vì nằm trong phạm vi `multiple=true`.
5. Khi task tag `2` hoàn tất và cố ACK thêm, có thể xuất hiện lỗi `406`.
6. Đổi sang `basicAck(tag, false)` cho mỗi delivery và một ACK coordinator theo channel; lặp lại để xác minh không còn ACK sớm.

**Điều cần giải thích:** bulk ACK theo **thứ tự tag**, không theo **thứ tự task hoàn thành**.

### Bài E — Spring `AUTO` cộng manual ACK

1. Trên Spring Boot test, tạo `@RabbitListener` với container `AcknowledgeMode.AUTO`.
2. Trong handler, cố ý gọi `channel.basicAck(tag, false)` trước khi method return.
3. Quan sát container có thể gửi ACK thứ hai và dẫn đến `406`; đo số channel exceptions.
4. Cách sửa thứ nhất: bỏ ACK thủ công, giữ Spring `AUTO`.
5. Cách sửa thứ hai: chuyển container sang `MANUAL` và viết nhánh ACK/NACK rõ ràng.
6. Thử cả success, handler exception và returned message để tránh một nhánh thiếu ACK.

**Điều cần giải thích:** `AUTO` của Spring là container quản lý ACK; ứng dụng không được chia quyền ACK với container nếu không có hợp đồng đặc biệt.

### Bài F — Channel cũ và channel mới sau reconnect

1. Channel A nhận message, đưa xử lý sang executor; lưu tag từ A.
2. Trước khi worker hoàn tất, đóng Channel A để mô phỏng lỗi.
3. Tạo Channel B và đăng ký consumer lại, để RabbitMQ có cơ hội redeliver message chưa ACK.
4. Cố ý sử dụng tag của A trên B trong môi trường test; quan sát nguy cơ unknown tag hoặc ACK nhầm nếu B đã có tag số giống nhau.
5. Đặt generation ID và guard; worker cũ **không được ACK trên B**.
6. Xác minh consumer mới xử lý idempotent theo `eventId`.

**Điều cần giải thích:** delivery tags chỉ hợp lệ với **vòng đời channel gốc**, không thể chuyển giao qua reconnect.

### Bài G — ACK đúng nhưng nghiệp vụ chưa an toàn

1. Consumer nhận `evt-42` và commit một thay đổi vào DB thử.
2. Đóng connection trước khi chắc chắn ACK đến broker.
3. Quan sát redelivery khi queue còn và recovery hợp lệ.
4. Cài unique constraint theo `(consumerGroup, eventId)` và ghi dấu xử lý trong cùng transaction.
5. Nhận lại `evt-42`, xác minh không ghi side effect lần hai nhưng vẫn ACK delivery mới trên **channel mới/tag mới**.

**Điều cần giải thích:** sửa lỗi 406 không tự mang lại exactly-once processing. Cần idempotency ở tầng nghiệp vụ.

### Bài H — Quan sát và khoanh lỗi từ log

Tạo các trường hợp double ACK, wrong channel và channel closed; ghi `eventId`, `deliveryTag`, `channelGeneration`, `consumerTag`, `ackMode` vào log thử. Hãy xây một bảng đối chiếu log với số `messages_unacknowledged`, `messages_ready`, shutdown reason và redelivery. Chỉ đánh dấu nguyên nhân khi có bằng chứng; không suy đoán từ tag `1` đơn lẻ.

**Điều cần giải thích:** diagnostics chính xác cần **ngữ cảnh channel**, không chỉ có con số delivery tag.

## 14. Case study: rolling deployment tạo lỗi 406 và xử lý lặp

Một hệ thống đơn hàng dùng queue durable `orders.jobs` với ba replica Spring Boot. Consumer dùng `MANUAL`, mỗi replica xử lý 10 delivery song song. Đội phát triển tối ưu throughput bằng cách cache một `Channel currentChannel` và cho nhiều worker gọi `basicAck(tag, true)`.

### Diễn biến

```text
10:00  Hệ thống hoạt động, mỗi channel có nhiều delivery chưa ACK.
10:05  Rolling deployment bắt đầu; một channel cũ đóng.
10:05  Callback cũ vẫn xử lý eventId=evt-301, tag=12.
10:05  currentChannel được cập nhật thành channel mới.
10:05  Worker cũ gọi currentChannel.basicAck(12, true).
10:05  Broker báo 406 unknown delivery tag hoặc ACK nhầm tag hợp lệ.
10:06  Consumer trên channel lỗi ngừng; backlog tăng, có redeliveries.
10:07  Một số event đã commit DB nhưng tiếp tục được xử lý lại.
```

### Chẩn đoán

Vấn đề **không nằm ở exchange/binding**, cũng không được sửa bằng tăng quorum size. Gốc lỗi gồm:

1. **Tham chiếu channel thay đổi** sau reconnect, trong khi deliveryTag thuộc channel cũ.
2. **Bulk ACK `multiple=true`** với xử lý song song và completion không theo thứ tự.
3. **Thiếu idempotency bền vững** khiến cùng event có thể tạo hiệu ứng nghiệp vụ nhiều lần sau redelivery.
4. Health check chỉ theo connection, không giám sát channel exceptions và actual ACK rate.

### Giải pháp triển khai

- Trở về `basicAck(tag, false)` cho từng delivery; quản lý ACK theo **channel nguồn**.
- Gắn generation ID và từ chối mọi ACK request có generation cũ; không dùng `currentChannel` trên callback đã được tạo từ channel khác.
- Nếu dùng Spring AMQP, ưu tiên **listener container quản lý channel** và không tự mở/cached channel cho ACK.
- Ghi `eventId` trong cùng transaction với hiệu ứng nghiệp vụ; đảm bảo consumer sau redelivery không nhân đôi kết quả.
- Giới hạn prefetch/concurrency vừa với downstream và thời gian shutdown; đợi task in-flight hoặc cho phép redelivery idempotent.
- Bổ sung regression tests cho double ACK, wrong channel và callback đến muộn sau reconnect.

**Bài học:** chữa một exception `406` bằng cách chỉ reconnect có thể khiến lỗi lặp vô hạn. Với wrong channel có tag trùng hợp lệ, **không có exception vẫn có thể sai**; vì thế phải đo cả **tính đúng của hiệu ứng nghiệp vụ**.

## 15. Câu hỏi ôn tập

1. **Delivery tag do ai cấp và có phạm vi nào?** Hai channel khác nhau đều có tag `1` thì có phải cùng message không?
2. **Lỗi `PRECONDITION_FAILED - unknown delivery tag` thường đóng đối tượng nào?** Connection và các queue có bắt buộc biến mất không?
3. Một handler gọi `basicAck(tag, false)` trong `try`, rồi gọi tiếp trong `finally`. Đây là lỗi gì và cách sửa?
4. Consumer nhận trên Channel A nhưng gọi `B.basicAck(tag, false)`. Vì sao có thể **không xuất hiện lỗi 406** mà vẫn mất dữ liệu?
5. So sánh `basicAck(tag, false)` và `basicAck(tag, true)` trong một channel đang xử lý nhiều delivery song song.
6. Trong Spring AMQP, `AcknowledgeMode.AUTO` và `AcknowledgeMode.NONE` khác nhau thế nào? Khi nào được phép ACK thủ công?
7. Vì sao không nên gọi `basicNack` ngay trong `catch` bao gồm cả `basicAck`?
8. Khi Channel A đã đóng, code có thể dùng deliveryTag của A trên Channel B sau reconnect không?
9. Một delivery đã commit DB nhưng ACK mất vì lỗi kết nối. Cơ chế nào giúp tránh trừ tiền/tạo hóa đơn lần hai?
10. `messages_unacknowledged` giảm sau khi channel bị đóng có chắc chắn là mọi message đã xử lý thành công không?
11. Lỗi unknown tag có phải lý do dead-letter tương đương `basicReject(requeue=false)` không?
12. Khi nhiều consumer dùng chung channel, một consumer có thể ACK gộp tag cao hơn mà không ảnh hưởng consumer khác không?

**Gợi ý trả lời:**

- (1) Broker cấp theo channel; tag bằng nhau trên hai channel là độc lập.
- (2) Lỗi channel-level `406`; connection và queue có thể vẫn tồn tại.
- (3) Double ACK; một terminal action và không ACK trong finally.
- (4) B có thể có outstanding delivery cùng tag và bị ACK nhầm.
- (5) `false` chỉ một delivery; `true` ACK prefix outstanding, nguy hiểm nếu xử lý lệch thứ tự.
- (6) Spring `AUTO` do container ACK; `NONE` sử dụng auto acknowledgement; chỉ tự ACK ở `MANUAL`.
- (7) ACK có thể đã đến broker; NACK lại tạo quyết định chồng lấn.
- (8) Không, tag thuộc channel cũ.
- (9) Unique event ID và idempotent transaction/đối soát.
- (10) Không; có thể do requeue khi channel đóng.
- (11) Không; đó là lỗi giao thức xác nhận.
- (12) Không, delivery tags thuộc cả channel, không chia riêng theo consumer.

## 16. Checklist triển khai production

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đã chọn chính xác ACK mode của Java/Spring? | `autoAck=false` hoặc `MANUAL` khi cần ACK thủ công |
| Có **một nơi duy nhất** chịu trách nhiệm terminal ACK/NACK? | Không có ACK trong `finally`, advice/callback trùng |
| Mỗi ACK dùng deliveryTag từ đúng envelope/message? | Có, không dùng message ID hoặc counter riêng |
| Có gắn channel/generation với delivery khi async? | Có, không dùng global `currentChannel` thay đổi |
| Có nguy cơ các channel có tag trùng nhưng ACK nhầm? | Đã được kiểm thử trường hợp này |
| Có tránh `multiple=true` khi xử lý song song? | Mặc định `false` hoặc có thuật toán prefix hoàn tất an toàn |
| ACK có được gửi **sau commit nghiệp vụ**? | Có, trừ hợp đồng xử lý khác được thiết kế rõ |
| ACK lỗi có bị chuyển ngay thành NACK cùng tag không? | Không; xử lý trạng thái chưa rõ và redelivery |
| Có idempotency theo event ID/business key? | Có, được lưu bền vững theo transaction |
| Retry/DLX/quarantine đã được cấu hình đúng? | Có; `requeue=false` không vô tình bỏ dữ liệu |
| Có theo dõi channel-level `406` và redelivery? | Có metrics/logs đủ channel/generation |
| Có chính sách prefetch, concurrency và shutdown? | Có, không giữ vô hạn unacked deliveries |
| Có kiểm thử Spring AUTO/MANUAL và reconnect? | Có, gồm callback bất đồng bộ đến muộn |
| Có runbook điều tra wrong-channel silent ACK? | Có, dựa trên cả log ACK và đối soát nghiệp vụ |

## 17. Tổng kết

Lỗi **`PRECONDITION_FAILED - unknown delivery tag`** thường xuất hiện khi consumer dùng một **delivery tag không còn hợp lệ trên channel gửi ACK/NACK**: đã ACK hai lần, ACK sau reject, dùng tag của channel khác, giữ tag cũ sau reconnect hoặc cấu hình sai chế độ tự động/thủ công. RabbitMQ thường **đóng channel lỗi bằng mã `406`**, nhưng connection và các queue khác có thể vẫn hoạt động.

Nguyên tắc an toàn là **một delivery → một quyết định terminal → trên đúng channel nguồn**. Với Java client, lấy tag từ `delivery.getEnvelope()`, ACK sau khi xử lý thành công và mặc định `multiple=false`; với Spring AMQP, **không trộn container `AUTO` với ACK thủ công**, dùng `MANUAL` khi chính ứng dụng quản lý xác nhận. Với xử lý song song/reconnect, phải giữ channel ownership, generation guard và giới hạn in-flight.

Đừng chỉ sửa exception. **ACK sai channel có thể lặng lẽ xác nhận nhầm message**, và ACK không đến broker có thể tạo redelivery sau khi nghiệp vụ đã commit. Vì vậy, kết hợp monitoring channel exceptions, đối soát `eventId`, idempotent database transaction, retry/dead-letter và kiểm thử lỗi chủ động để đảm bảo hệ thống nhắn tin bất đồng bộ vận hành tin cậy.

### Tài liệu tham khảo

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK/REJECT, `multiple` và publisher confirms.
- [RabbitMQ – Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, consumer tags, prefetch và cancellation.
- [RabbitMQ – Channels](https://www.rabbitmq.com/docs/channels): channel exceptions, lỗi giao thức và vòng đời channel.
- [RabbitMQ – Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, requeue và bulk negative acknowledgement.
- [RabbitMQ – Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): manual ACK, channel thread safety và recovery.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers và acknowledgement modes.
- [Spring AMQP – Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): cấu hình container, prefetch và listener lifecycle.
