# Đặt thời gian chờ và xử lý kết quả gửi chưa xác định

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, một lần gọi `basic.publish` **không đồng nghĩa** message chắc chắn đã được broker nhận, lưu bền vững, định tuyến tới queue hay được consumer xử lý. Mạng có thể đứt đúng lúc publisher chờ **publisher confirm**, broker có thể áp dụng **flow control** vì thiếu tài nguyên, hoặc ứng dụng có thể hết thời hạn xử lý request trước khi nhận được kết quả. Khi đó, **không nhận được xác nhận không có nghĩa message chắc chắn chưa được gửi**.

Bài học thuộc chương **Gửi thông điệp**, trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Nội dung tập trung vào cách **đặt timeout hợp lý** và xử lý **kết quả publish chưa xác định (unknown/ambiguous outcome)** khi xây dựng hệ thống sử dụng exchange, queue, binding, routing, RabbitMQ Java Client hoặc Spring AMQP. Các cơ chế publisher confirms, mandatory returns, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cluster được liên hệ để người học hiểu chính xác điểm mà mỗi cơ chế có thể bảo đảm.

Sau bài học, bạn có thể:

- Phân biệt **connection timeout, handshake timeout, heartbeat, publish-confirm timeout, blocked connection và deadline nghiệp vụ**.
- Giải thích vì sao **timeout khi chờ confirm** không đồng nghĩa với **publisher NACK** hoặc **message chưa đến broker**.
- Tách kết quả **confirmed**, **returned/unroutable**, **nacked**, **unknown** và **consumer-processed**.
- Viết publisher Java/Spring AMQP có timeout, xử lý ngoại lệ, publisher confirm và mandatory return.
- Thiết kế **transactional outbox, retry có giới hạn, event ID ổn định và consumer idempotent** để xử lý trạng thái chưa chắc chắn.
- Quan sát tình trạng broker, quorum queue, resource alarms và lập runbook khi kết quả gửi không rõ ràng.

## 1. Vấn đề khó nhất: publisher không thể luôn biết broker đã làm gì

Giả sử Order Service tạo đơn hàng `O-1001` trong database và muốn phát event `orders.created` qua topic exchange `orders.events`. Sau khi gọi `basic.publish`, có một khoảng thời gian mà message đang đi trên mạng, được broker định tuyến và có thể được ghi vào queue. **Publisher confirm** là tín hiệu broker gửi về sau đó khi publisher đã bật confirm mode.

```mermaid
sequenceDiagram
    participant P as Order Service / Publisher
    participant N as TCP/TLS
    participant R as RabbitMQ
    participant Q as billing.orders
    P->>N: basic.publish + properties + body
    N->>R: Truyền các frame AMQP
    R->>Q: Định tuyến và xử lý lưu message
    R-->>N: basic.ack (publisher confirm)
    Note over N,P: Có thể mất kết nối hoặc hết timeout
    N--xP: Confirm không đến được ứng dụng
    P->>P: Kết quả gửi = UNKNOWN
    Note over P,Q: Queue có thể đã nhận message
```

Nhìn từ publisher, cả hai tình huống sau đều có thể biểu hiện là **timeout**:

1. Message **chưa đến broker** vì lỗi mạng, tắc kết nối hoặc socket bị đóng.
2. Message **đã đến broker, đã route vào queue**, nhưng confirm bị trễ/mất trước khi client quan sát được.

Nếu ứng dụng mặc định coi timeout là “chưa gửi” rồi publish lại ngay, cùng một event có thể vào queue **hai lần**. Nếu mặc định coi timeout là “đã gửi”, event có thể **bị bỏ sót** trong trường hợp broker thực sự chưa nhận. Vì vậy, **unknown** là một trạng thái cần được thiết kế riêng, không phải một ngoại lệ nhỏ có thể bỏ qua.

### Không đánh đồng bốn cấp độ thành công

| Cấp độ | Tín hiệu có thể quan sát | Kết luận hợp lý | Chưa kết luận được |
| --- | --- | --- | --- |
| **Gọi API publish xong** | `basicPublish(...)` hoặc `RabbitTemplate.send(...)` trả về bình thường | Lời gọi gửi đã hoàn tất ở phía client theo API | Broker đã nhận/route/lưu message |
| **Broker xác nhận publish** | Publisher confirm ACK | Broker xác nhận xử lý publish theo semantics RabbitMQ | Mọi consumer đã xử lý nghiệp vụ |
| **Có queue đích** | Không nhận `basic.return` trong cơ chế `mandatory` và return hoạt động đúng | Publish đã được route theo điều kiện mandatory, khi kết hợp tín hiệu confirm phù hợp | Queue cụ thể/consumer cụ thể đã commit |
| **Consumer xử lý xong** | Ứng dụng nghiệp vụ báo hoàn tất và consumer gửi ACK đúng thời điểm | Công việc đã đi tới mức hoàn tất do ứng dụng định nghĩa | Các nhóm consumer ở queue khác cũng xong |

**Lưu ý:** publisher confirm ACK **có thể đi cùng `basic.return`** khi message không được route vào queue nào. Vì vậy, không dùng riêng confirm để kết luận “đã đến queue”, đặc biệt khi yêu cầu `mandatory=true`.

## 2. Những loại timeout thường bị nhầm với nhau

Không có một “RabbitMQ timeout” duy nhất giải quyết mọi tình huống. Mỗi tầng chặn một kiểu chờ, có cách khôi phục và tác động riêng.

| Lớp timeout / giới hạn | Chờ điều gì? | Ví dụ cấu hình / cơ chế | Khi vượt giới hạn |
| --- | --- | --- | --- |
| **TCP connection timeout** | Thiết lập socket tới broker hoặc địa chỉ cân bằng tải | `ConnectionFactory.setConnectionTimeout(...)` trong Java Client | Có thể chưa có AMQP connection; kiểm tra mạng/DNS/port |
| **TLS/AMQP handshake timeout** | Bắt tay TLS, AMQP protocol, xác thực và mở connection | Tùy cấu hình Java Client, broker và TLS stack | Connection chưa sẵn sàng để publish |
| **Heartbeat** | Phát hiện connection lâu không còn giao tiếp theo cơ chế heartbeat | `requestedHeartbeat`, giá trị thương lượng với broker | Có thể phát hiện connection mất; **không xác định kết quả từng publish** |
| **Channel RPC timeout** | Chờ phản hồi cho một số lời gọi RPC của channel như declare | `setChannelRpcTimeout(...)` khi client hỗ trợ | Không phải publisher confirm timeout |
| **Publisher confirm timeout** | Chờ `basic.ack`/`basic.nack` ở chế độ confirms | `waitForConfirmsOrDie(timeout)` hoặc future/callback của Spring | Publish còn thiếu confirm trở thành **chưa rõ kết quả** |
| **Application deadline** | Ngân sách thời gian cho HTTP request/job nghiệp vụ | Timeout do ứng dụng quy định | Request hết hạn dù publisher có thể vẫn đang gửi hoặc nhận confirm trễ |
| **Broker resource flow control** | Broker chặn/giảm tốc độ nhận publish do alarm | `connection.blocked`, memory/disk alarm | Không mặc nhiên là connection đã đóng; publish có thể bị treo/chậm |
| **Consumer ACK timeout** | Broker chờ consumer xác nhận một delivery | Cấu hình timeout acknowledgement phía broker | Có thể đóng **consumer channel**; không phải timeout publisher |

Các giá trị trong bảng thuộc **những tầng khác nhau**. Ví dụ, `setConnectionTimeout(10000)` không có nghĩa mọi lần publish sẽ trả kết quả trong 10 giây. Kết nối đã mở vẫn có thể gặp resource alarm, routing chậm, confirm bị trễ hoặc node failover.

### Chọn timeout theo yêu cầu nghiệp vụ, không lấy số ngẫu nhiên

Một kế hoạch timeout nên trả lời:

1. **Request budget:** tổng thời gian tối đa endpoint/job có thể chờ là bao nhiêu?
2. **Connection budget:** thời gian thiết lập connection và thời gian thử node khác là bao nhiêu?
3. **Publish confirmation budget:** mức trễ confirm bình thường và các đuôi độ trễ (p95/p99) của workload đang chạy?
4. **Retry budget:** còn bao nhiêu thời gian và bao nhiêu lần thử trước khi chuyển sang tiến trình xử lý nền?
5. **Backpressure budget:** khi broker chặn publisher, ứng dụng được phép giữ bao nhiêu event đang chờ trong bộ nhớ?
6. **Business SLA:** sau bao lâu không có confirm thì cần cảnh báo, chứ không chỉ tiếp tục retry?

Ví dụ minh họa cho một service không yêu cầu phản hồi ngay lập tức:

```text
HTTP request:
  - Commit đơn hàng + outbox trong transaction DB.
  - Trả response khi commit thành công.

Outbox worker:
  - Kết nối với broker theo timeout cấu hình riêng.
  - Publish với eventId ổn định.
  - Chờ confirm trong ngân sách 5 giây của lần thử.
  - Nếu timeout: lưu trạng thái UNKNOWN và retry có backoff.
  - Nếu liên tục thất bại: cảnh báo và xử lý vận hành.
```

**Năm giây chỉ là giá trị ví dụ, không phải cấu hình khuyến nghị cố định cho mọi RabbitMQ cluster.** Trên mạng xa, quorum queue có replica đang hồi phục, disk chịu tải hoặc publisher batch lớn, cần đo thực tế trước khi đặt timeout. Timeout quá thấp gây retry không cần thiết và có thể làm quá tải broker thêm; timeout quá cao làm giữ connection/thread/event lâu và trì hoãn phát hiện sự cố.

### Heartbeat không phải đồng hồ xác nhận message

Heartbeat giúp phát hiện connection không còn phản hồi. Nó **không cho biết event M đã được lưu hay chưa**. Một publisher có thể nhận heartbeat bình thường nhưng message bị unroutable; ngược lại, mất heartbeat có thể xảy ra sau khi message đã được queue ghi nhận. Đừng coi `setRequestedHeartbeat(30)` là “publisher sẽ biết kết quả sau 30 giây”.

## 3. Bốn kết quả publish cần quản lý khác nhau

| Kết quả ứng dụng quan sát | Tín hiệu điển hình | Đánh giá | Hành động nên làm |
| --- | --- | --- | --- |
| **CONFIRMED** | Publisher confirm ACK, kiểm tra return/routing đầy đủ | Broker xác nhận xử lý lần publish; không đồng nghĩa consumer xong | Ghi trạng thái broker-confirmed; chờ nghiệp vụ downstream nếu cần |
| **RETURNED / UNROUTABLE** | `basic.return` khi `mandatory=true` | Không đến queue đích theo điều kiện mandatory | Sửa topology, routing key/vhost/permission; giữ event để gửi lại sau khi sửa |
| **NACKED** | Publisher confirm NACK | Broker báo không xử lý thành công lần publish theo cơ chế confirm | Ghi lỗi, chẩn đoán broker, retry có kiểm soát; không suy diễn exactly-once |
| **UNKNOWN** | Hết hạn chờ confirm, mất connection, process crash khi đang gửi, lỗi I/O không xác minh được kết quả | **Không biết chắc** broker đã nhận/lưu hay chưa | Giữ event trong outbox, đối soát late confirm nếu có, retry với cùng event ID và consumer idempotent |

Khi publish đang chờ confirm, một lần `channel.close` do lỗi `404` (exchange không tồn tại) có thể giải thích nguyên nhân rõ ràng hơn timeout mạng. Tuy vậy, nếu có các publish trước đó cùng channel chưa confirm, cần đánh giá từng message theo tín hiệu thực tế; **không suy tất cả đều chưa được broker nhận**.

### `basic.return`, publisher NACK và timeout là ba sự kiện khác nhau

- `basic.return` mô tả **vấn đề routing tới queue** trong cơ chế `mandatory`. Broker thường gửi return **trước publisher confirm ACK** cho publish tương ứng.
- Publisher `basic.nack` mô tả **kết quả âm** của broker trong confirm mode; nó **không có cùng ý nghĩa** với consumer gọi `basic.nack` để từ chối một delivery.
- **Timeout** chỉ nói rằng **client không thấy kết quả trong thời hạn chờ**. Nó không phải bằng chứng broker đã gửi NACK, cũng không có nghĩa broker sẽ hủy message.

Với exchange có **alternate exchange (AE)**, message không khớp binding có thể được route qua AE. Việc có return hay không cần hiểu theo **kết quả route cuối cùng** và cấu hình thực tế; không giả định mọi message không khớp binding đầu tiên đều bị return.

## 4. Timeout không tự hủy lần publish

Một sai lầm phổ biến là: “`waitForConfirmsOrDie(5000)` ném `TimeoutException`, vậy broker chắc chắn đã bỏ message”. Sai. Timeout là hạn chờ **ở client**; broker có thể tiếp tục xử lý message và gửi confirm trễ. Client có thể đã đóng connection nên không nhận confirm đó, hoặc callback có thể xuất hiện sau khi logic request đã đánh dấu timeout.

```mermaid
flowchart TD
    START["Outbox event READY"] --> SENDING["Publish attempt IN_FLIGHT"]
    SENDING -->|"basic.return"| RETURNED["ROUTING_FAILED"]
    SENDING -->|"confirm NACK"| NACK["NACKED"]
    SENDING -->|"confirm ACK + không return"| CONFIRM["BROKER_CONFIRMED"]
    SENDING -->|"timeout / mất tín hiệu"| UNKNOWN["UNKNOWN"]
    RETURNED --> FIX["Kiểm tra topology, retry khi đã sửa"]
    NACK --> BACKOFF["Retry có backoff"]
    UNKNOWN --> BACKOFF
    BACKOFF --> SENDING
    CONFIRM --> DOWNSTREAM["Theo dõi consumer/business riêng"]
```

Sơ đồ minh họa **các trạng thái quan sát**; không phải một finite-state machine có thể áp dụng y nguyên mà bỏ qua cạnh tranh callback. Một publish có thể **được return rồi vẫn được confirm ACK**. Nếu ACK tới trễ sau khi logic đã gán UNKNOWN, hệ thống nên có cơ chế đối soát theo **attempt ID**, không cập nhật mù quáng trạng thái của lần thử mới.

**Đặc biệt:**

- **Đóng channel sau timeout** có thể là quyết định để giải phóng tài nguyên; nó **không thu hồi** bản message đã đến broker.
- **Gửi lại message** là một publish mới, có sequence confirm mới; broker có thể nhận **cả hai lần**.
- **Quá hạn request HTTP** không nhất thiết đồng nghĩa tiến trình background publisher dừng hoặc message bị hủy.
- **Tăng timeout** có thể giảm false alarm khi độ trễ lớn, nhưng không loại bỏ khoảng thời gian kết quả chưa xác định khi lỗi mạng/process xảy ra đúng thời điểm.

## 5. Ví dụ RabbitMQ Java Client: timeout chờ confirm

Ví dụ này sử dụng AMQP 0-9-1, khai báo topology demo rồi publish JSON UTF-8 với `mandatory=true`. Mã minh họa ba nguồn thông tin: **return**, **publisher confirm** và **timeout**. Chạy trên broker thử nghiệm, không dùng nguyên tên queue/demo vào môi trường production.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class ConfirmTimeoutExample {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setConnectionTimeout(10_000);    // Kết nối TCP.
        factory.setRequestedHeartbeat(30);       // Heartbeat, không phải confirm timeout.
        // Cấu hình vhost, credentials và TLS thực tế ở môi trường triển khai.

        final String eventId = "event-O-1001-created"; // Giữ ổn định qua retry.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "orders.events.demo", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "billing.orders.demo", true, false, false, null);
            channel.queueBind(
                    "billing.orders.demo", "orders.events.demo", "orders.created");

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener((code, reason, exchange, key, props, body) -> {
                returned.set(true);
                // Không in body có thể chứa dữ liệu nhạy cảm.
                System.err.println("RETURN " + code + " " + reason
                        + " exchange=" + exchange + " key=" + key);
            });

            channel.confirmSelect();

            byte[] body = """
                    {"eventId":"event-O-1001-created",
                     "eventType":"orders.created",
                     "data":{"orderId":"O-1001"}}
                    """.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId(eventId)
                    .headers(Map.of("schema-version", 1))
                    .build();

            // Một publish duy nhất để dễ minh họa quan hệ return/confirm.
            channel.basicPublish(
                    "orders.events.demo", "orders.created", true, props, body);

            try {
                channel.waitForConfirmsOrDie(5_000L);

                if (returned.get()) {
                    System.out.println("ROUTING_FAILED: broker returned the message");
                } else {
                    System.out.println("BROKER_CONFIRMED: consumer vẫn chưa chắc đã xử lý");
                }
            } catch (TimeoutException timeout) {
                System.err.println("UNKNOWN: chưa nhận confirm trong 5 giây");
                // Production: ghi trạng thái event vào outbox, retry có backoff.
                // KHÔNG tự khẳng định message chưa vào queue.
            } catch (IOException io) {
                System.err.println("PUBLISH_FAILED_OR_UNKNOWN: " + io.getClass());
                // Cần phân loại shutdown/NACK/I/O bằng nguyên nhân cụ thể.
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                System.err.println("UNKNOWN: luồng chờ bị gián đoạn");
            }
        }
    }
}
```

Đoạn code dùng **Java text block (Java 15+)** và overload `waitForConfirmsOrDie(long timeout)` của RabbitMQ Java Client. Chữ ký ngoại lệ/callback cần đối chiếu với phiên bản thư viện của dự án. Phần demo chọn **một publish trên một channel**; trong ứng dụng publish nhiều message đồng thời, `waitForConfirmsOrDie` thường chờ **các publish chưa xác nhận trên channel**, không tự cho biết event nào nhận confirm nào nếu không có cơ chế theo dõi tương ứng.

**Giới hạn có chủ đích của ví dụ:**

1. Không tạo **transactional outbox** thật; các dòng log chỉ minh họa, chưa bền vững qua process crash.
2. AtomicBoolean đủ minh họa **một message** nhưng không đủ làm hệ thống tương quan returns/confirms cho nhiều lần publish, đặc biệt khi có callback đến trễ.
3. `mandatory=true` cần return listener và quan hệ xử lý return-before-confirm đúng theo thư viện. Hệ thống thật phải theo dõi từng publish/attempt và kết quả callback, không chỉ kiểm tra một cờ toàn cục.
4. Catch `IOException` không thể tự động kết luận một nguyên nhân duy nhất: có thể channel shutdown, NACK dẫn tới API báo lỗi hoặc lỗi I/O. Phải đọc shutdown signal/log và **giữ UNKNOWN nếu chưa chứng minh chắc kết quả**.
5. Kể cả message đã nhận broker confirm, Billing consumer vẫn có thể gặp lỗi database, redelivery hoặc DLQ; đó là vòng đời xử lý **sau publish**.

### Theo dõi bất đồng bộ khi throughput cao

Không nên chặn một thread theo từng message bằng `waitForConfirmsOrDie` khi thông lượng lớn. RabbitMQ Java Client có **asynchronous publisher confirms**. Với mỗi channel ở confirm mode:

- Trước khi publish, lấy **sequence number** dành cho publish tiếp theo, ví dụ `channel.getNextPublishSeqNo()`, và gắn mapping tới **attempt ID** cùng event ID.
- Đăng ký `ConfirmListener` cho ACK/NACK. Khi callback có `multiple=true`, delivery tag xác nhận **một dải sequence number đến tag đó**, không chỉ một message.
- Dùng cấu trúc dữ liệu đồng bộ thích hợp để giải phóng những mục `pending` đã được xác nhận; đặt **timeout theo từng attempt** hoặc batch.
- Theo dõi `basic.return` riêng, bằng cơ chế correlation phù hợp với client và kiến trúc; **confirm ACK không ghi đè trạng thái unroutable**.
- Khi channel/connection shutdown, các entry `pending` chưa có kết quả phải đi vào luồng **đối soát/UNKNOWN**, thay vì xóa như đã thành công.

Một mô hình lưu trạng thái:

```text
eventId = evt-123         // ID nghiệp vụ: ổn định qua retry.
attemptId = evt-123:4     // Lần gửi thứ tư: khác các lần trước.
channelSeqNo = 37         // Chỉ có ý nghĩa trong channel cụ thể.

pending[(channelIdentity, 37)] = attemptId
attempt[attemptId] = IN_FLIGHT

confirm ACK seq=37  -> attempt ACKED theo tín hiệu broker
return của attempt  -> attempt UNROUTABLE, không coi là routed thành công
timeout seq=37      -> attempt UNKNOWN, event tiếp tục thuộc outbox
```

**Lưu ý:** `deliveryTag` trong callback publisher confirms là sequence number của publish trên **channel publisher**; nó không phải `deliveryTag` của consumer dùng cho `basicAck`. Đừng ghép hai loại tag này hay dùng tag cũ sau khi mở channel mới.

## 6. Spring AMQP: giới hạn thời gian chờ của CorrelationData

Spring AMQP hỗ trợ `RabbitTemplate`, correlated publisher confirms và publisher returns. Khi bật chế độ tương ứng, `CorrelationData` có thể chứa **future xác nhận** và **thông tin returned message** để ứng dụng phân loại kết quả một attempt.

Ví dụ cấu hình Spring Boot:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Chú ý:** đây là khung minh họa, không phải cấu hình TLS production đầy đủ. Cần kiểm tra CA/truststore, xác minh hostname/certificate, vhost, credentials, secret management và phiên bản Spring Boot/Spring AMQP thực tế. `publisher-returns=true` và `mandatory=true` phục vụ phát hiện unroutable; **confirm mode** phục vụ kết quả broker xử lý publish.

### Ví dụ attempt có deadline rõ ràng

Đoạn code sau sử dụng API `CorrelationData.getFuture()` của các phiên bản Spring AMQP có correlated confirms. Nó **trả trạng thái attempt**, không xóa event khỏi outbox ngay khi chờ bị timeout.

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmAwarePublisher {
    private final RabbitTemplate rabbitTemplate;

    public ConfirmAwarePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public enum AttemptResult {
        BROKER_CONFIRMED, ROUTING_FAILED, NACKED, UNKNOWN
    }

    public AttemptResult sendAttempt(String eventId, int attemptNumber,
                                     String validatedJson) {
        byte[] body = validatedJson.getBytes(StandardCharsets.UTF_8);
        Message message = MessageBuilder.withBody(body)
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setMessageId(eventId) // Cùng eventId cho mọi lần retry.
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .build();

        // Mỗi lần gửi có correlation riêng dù messageId giữ nguyên.
        CorrelationData cd =
                new CorrelationData(eventId + ":attempt:" + attemptNumber);

        try {
            rabbitTemplate.send(
                    "orders.events", "orders.created", message, cd);

            CorrelationData.Confirm confirm =
                    cd.getFuture().get(5, TimeUnit.SECONDS);

            // Khi configured returns + mandatory, returned message được
            // liên kết với CorrelationData trước khi confirm hoàn tất.
            if (cd.getReturned() != null) {
                return AttemptResult.ROUTING_FAILED;
            }
            return confirm.isAck()
                    ? AttemptResult.BROKER_CONFIRMED
                    : AttemptResult.NACKED;

        } catch (TimeoutException timeout) {
            return AttemptResult.UNKNOWN;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return AttemptResult.UNKNOWN;
        } catch (ExecutionException | AmqpException failure) {
            // Có thể mất connection, channel hoặc có lỗi thư viện.
            // Không đoán chắc message đã/ chưa được broker lưu.
            return AttemptResult.UNKNOWN;
        }
    }
}
```

**Điều kiện để hiểu ví dụ cho đúng:**

- `validatedJson` phải đến từ serializer/validator phù hợp; ví dụ không triển khai schema validation, size limit hay encryption.
- `getFuture().get(5, TimeUnit.SECONDS)` giới hạn **thời gian chờ của thread đang gọi**, **không hủy publish đang được xử lý ở broker**.
- `cd.getReturned()` chỉ đáng tin khi `mandatory`, publisher returns và cơ chế correlation của thư viện đã được cấu hình đúng. Cần kiểm thử tình huống **không có binding** trên đúng phiên bản đang dùng.
- `BROKER_CONFIRMED` nghĩa là broker đã xác nhận publish theo cơ chế xác nhận và ứng dụng không quan sát return; **không phải Billing consumer đã hoàn tất**.
- Phương thức trên **chưa lưu trạng thái bền vững**. Service production phải ghi attempt/event vào outbox trước khi gửi, rồi cập nhật trạng thái bằng transaction/cơ chế đồng bộ phù hợp. Nếu process crash sau khi publish nhưng trước khi cập nhật DB, lần retry vẫn có thể tạo trùng.
- `ExecutionException` hoặc `AmqpException` có nhiều nguyên nhân; không phải tất cả đều có cùng tính chất. Phân tích nguyên nhân cụ thể trong log để phân loại, còn khi chưa chứng minh được thì giữ UNKNOWN.

### Xử lý confirm/return bất đồng bộ để không chặn request

Đối với throughput lớn, có thể dùng `CorrelationData.getFuture().whenComplete(...)` hoặc `RabbitTemplate.ConfirmCallback` theo kiến trúc đang dùng và lưu kết quả sang outbox. Với các phiên bản Spring AMQP khác nhau, cần kiểm tra **thứ tự callback/future và cách returned message gắn với CorrelationData**; không nên tự dựng một biến toàn cục cho mọi publish.

Khi callback confirm đến **sau deadline**, chỉ cập nhật đúng **attempt ID** còn hợp lệ. Ví dụ, attempt 4 đã TIMEOUT và attempt 5 đã bắt đầu, thì ACK muộn của attempt 4 không được ghi đè trạng thái attempt 5 mà không có quy tắc đối soát. Nếu attempt 4 đã được broker xác nhận, ứng dụng có thể ghi thêm bằng chứng này; vẫn phải tính khả năng attempt 5 cũng đã vào queue.

## 7. Transactional outbox: giữ event khi kết quả chưa rõ

**Transactional outbox** giải quyết vấn đề “đã commit đơn hàng trong DB nhưng chưa chắc publish thành công”. Thay vì cập nhật order rồi gọi broker và hy vọng hai thao tác cùng thành công, hãy ghi **order + outbox event trong cùng transaction database**:

```mermaid
flowchart LR
    API["HTTP: tạo đơn hàng"] --> TX["DB transaction"]
    TX --> ORDER["orders table"]
    TX --> OUTBOX["outbox_events: READY"]
    OUTBOX --> WORKER["Outbox publisher worker"]
    WORKER -->|"basic.publish"| BROKER["RabbitMQ exchange"]
    BROKER --> QUEUE["billing.orders"]
    QUEUE --> CONS["Billing consumer idempotent"]
    BROKER -.->|"confirm / return"| WORKER
    WORKER -.->|"cập nhật attempt/result"| OUTBOX
```

Nếu transaction DB không thành công, không nên có event outbox cần gửi. Nếu DB commit thành công, **event vẫn còn trong outbox** dù ứng dụng chết hoặc broker tạm không truy cập được. Worker nền đọc và publish cho tới khi xác nhận theo chính sách, tránh buộc request HTTP phải chờ broker bằng mọi giá.

### Gợi ý schema dữ liệu (minh họa)

```sql
CREATE TABLE outbox_events (
    event_id          VARCHAR(80) PRIMARY KEY,
    event_type        VARCHAR(120) NOT NULL,
    routing_key       VARCHAR(200) NOT NULL,
    payload_json      TEXT NOT NULL,
    status            VARCHAR(32) NOT NULL,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMP,
    last_error_code   VARCHAR(80),
    created_at        TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL
);

CREATE TABLE publish_attempts (
    attempt_id        VARCHAR(120) PRIMARY KEY,
    event_id          VARCHAR(80) NOT NULL,
    attempt_no        INTEGER NOT NULL,
    result            VARCHAR(32) NOT NULL,
    started_at        TIMESTAMP NOT NULL,
    finished_at       TIMESTAMP,
    UNIQUE (event_id, attempt_no)
);
```

Cấu trúc trên chỉ minh họa các cột; cần bổ sung chỉ mục, khóa ngoại, lock/lease, concurrency control, chính sách retention và cơ chế mã hóa/dữ liệu nhạy cảm. Cú pháp có thể cần điều chỉnh theo hệ quản trị DB và kiểu timestamp dùng thực tế. **Không lưu access token hoặc secret trong payload outbox** nếu không thực sự cần.

Các trạng thái hữu ích:

| Event status | Ý nghĩa | Cách ứng xử |
| --- | --- | --- |
| `READY` | DB đã commit event, chưa thử publish | Worker chọn để gửi |
| `IN_FLIGHT` | Một attempt đang gửi/chờ kết quả | Có lease/deadline để khôi phục sau crash |
| `CONFIRMED` | Quan sát confirm phù hợp và không có return chưa xử lý | Đánh dấu đã được broker xác nhận; không đồng nghĩa downstream xong |
| `ROUTING_FAILED` | Broker return unroutable | Giữ event, báo lỗi topology, chỉ retry khi hợp đồng/routing đã được sửa |
| `UNKNOWN` | Timeout/crash/mất kết nối, không xác định chắc kết quả | Retry có backoff, cùng event ID; consumer phải idempotent |
| `RETRY_WAIT` | Lỗi tạm thời đã phân loại, chờ lần thử tiếp theo | Dùng backoff/jitter và giới hạn retry |
| `ACTION_REQUIRED` | Hết retry budget hoặc lỗi cố định | Cảnh báo, kiểm tra và replay có kiểm soát |

**Không coi bảng trạng thái như lời hứa exactly-once.** Một attempt có thể publish thành công rồi process crash trước khi ghi `CONFIRMED`. Worker sẽ gửi lại, dẫn đến delivery trùng. Outbox giải quyết **không làm mất ý định publish đã commit**, còn consumer idempotent xử lý rủi ro **trùng nghiệp vụ**.

### Thuật toán worker nền (pseudocode)

```text
for each eligible outbox event claimed with lease:
    attempt = persist_new_attempt(eventId, attemptNo)

    try:
        publish(exchange, routingKey, body, messageId=eventId)
        observe confirmation, return, or timeout

        if RETURNED:
            mark_attempt_routing_failed(attempt)
            mark_event_action_required_after_classification(event)
        else if CONFIRM_ACK and no_return:
            mark_attempt_confirmed(attempt)
            mark_event_confirmed(event)
        else:
            mark_attempt_unknown_or_nacked(attempt)
            schedule_retry_with_backoff(event, same_eventId)

    on process crash:
        recovery worker finds expired lease
        mark unconfirmed attempt UNKNOWN
        retry safely with same eventId

    stop repeating endlessly:
        alert when attempts, age, or backlog exceed limits
```

Khi có **nhiều worker cùng đọc outbox**, dùng locking hoặc claim-lease có chống tranh chấp để hai worker không lấy cùng một event một cách không kiểm soát. Dù làm tốt, vẫn có những race window hợp lệ; nên dựa vào **idempotency ở consumer**, không dựa vào việc “publisher chắc chỉ gửi một lần”.

## 8. Consumer idempotent: bảo vệ side effect khi retry trùng

Giả sử Billing Service nhận event `orders.created` và tạo hóa đơn. Nếu publisher retry sau UNKNOWN, cùng event có thể vào `billing.orders` hai lần. Hoặc Billing đã ghi DB thành công nhưng mất connection **trước khi ACK**, broker có thể redeliver. Cả hai đều là đường tạo duplicate hợp lệ trong mô hình giao nhận *at-least-once*.

Một cách xử lý phổ biến là lập bảng **processed event ID theo từng subscriber**, dùng ràng buộc unique và transaction cùng tác vụ nghiệp vụ.

Ví dụ pseudocode sử dụng cú pháp SQL theo phong cách PostgreSQL:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(80) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

-- Một transaction xử lý event:
BEGIN;

INSERT INTO processed_events (consumer_name, event_id, processed_at)
VALUES ('billing', 'evt-123', CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Nếu INSERT thật sự thêm một dòng:
--   Tạo/cập nhật hóa đơn trong cùng transaction.
-- Nếu xung đột vì event đã xử lý:
--   Không lặp side effect.

COMMIT;

-- ACK tới RabbitMQ sau khi transaction DB hoàn tất.
```

Đây là mô tả logic, **không phải một script SQL có thể tự kiểm tra số dòng insert rồi gọi ACK**. Code ứng dụng phải đọc kết quả insert/unique conflict, áp dụng transaction và quy tắc lỗi đúng. Nếu transaction rollback, dấu đã xử lý cũng phải rollback cùng business side effect. Khi downstream là dịch vụ ngoài DB transaction, cần API idempotency key, trạng thái saga hoặc cơ chế tương đương.

### ACK, NACK, DLX không thay thế idempotency

- Consumer `basic.ack` cho biết một delivery đã được xác nhận trên channel của nó; publisher confirm là **tín hiệu khác** trên channel publisher.
- `basic.nack(requeue=true)` hoặc consumer mất channel có thể tạo redelivery.
- `basic.nack(requeue=false)` có thể đưa message tới dead-letter exchange nếu queue có cấu hình phù hợp; nếu không, message có thể bị loại bỏ.
- **Quorum queue** giúp lưu và chịu lỗi dữ liệu theo cấu hình/đa số thành viên, nhưng không ngăn consumer tạo hóa đơn hai lần nếu nghiệp vụ thiếu deduplication.

Với nhiều queue nhận cùng event, ví dụ `billing.orders` và `audit.orders`, mỗi subscriber nên có **namespace/idempotency key riêng**. Billing đã xử lý event không có nghĩa Audit cũng đã hoàn tất và phải bỏ qua event.

## 9. Retry thế nào để không biến timeout thành bão message?

Khi broker hoặc mạng chậm, quá nhiều publisher retry cùng lúc có thể làm resource alarm nặng hơn. Retry nên được **phân loại** và **giới hạn**.

| Nguyên nhân | Có nên retry ngay? | Hướng xử lý |
| --- | --- | --- |
| Chưa thấy confirm trong deadline | Không lặp vô hạn lập tức | UNKNOWN → outbox/backoff, cùng event ID |
| Connection tạm mất/TCP reset | Retry có kiểm soát sau reconnect | Kiểm tra broker/network và các publish pending |
| Broker `connection.blocked` do disk/memory alarm | Không tăng tốc retry | Backpressure, chờ tài nguyên phục hồi, giới hạn hàng chờ |
| `basic.return` do routing key sai/binding thiếu | Không retry mù cùng topology lỗi | Cảnh báo và sửa routing trước khi thử lại |
| `404 NOT_FOUND` do exchange không tồn tại | Không lặp publish trên channel đã đóng | Provision exchange, sửa tên/vhost, tạo channel mới |
| `406 PRECONDITION_FAILED` do queue/exchange khai báo không tương đương | Không retry vô hạn | Sửa contract topology/migration |
| Confirm NACK | Có thể retry sau khi phân loại | Log nguyên nhân, backoff, vẫn chống trùng |
| Consumer trả lỗi schema/poison message | Không liên quan trực tiếp timeout publisher | Reject/quarantine/DLQ, sửa producer/consumer |

Ví dụ backoff có jitter, chỉ để minh họa cách lập lịch:

```text
maxAttempts = 8
baseDelay = 1 second
capDelay = 5 minutes

for attemptNo from 1..maxAttempts:
    maxDelay = min(capDelay, baseDelay * 2^(attemptNo - 1))
    delay = random_between(0, maxDelay)  // full jitter
    schedule next attempt after delay

if exhausted:
    mark ACTION_REQUIRED
    alert operator; do not silently drop committed event
```

Giá trị cần điều chỉnh theo SLA, số lượng publisher và độ nhạy của hệ thống. Nếu outbox có hàng triệu event, còn phải giới hạn **tổng số lần gửi mỗi giây, số attempt đồng thời và số publish chưa confirm** để tránh self-amplifying overload.

### Không dùng RabbitMQ TTL như một cách “hủy publish chưa xác định”

TTL ở queue hoặc `expiration` property điều khiển tuổi message trong queue theo semantics của RabbitMQ. Chúng **không** giải quyết câu hỏi “broker đã nhận publish trước khi producer timeout chưa?”. TTL cũng không thu hồi side effect đã xảy ra ở consumer.

Nếu nghiệp vụ đòi hỏi request quá hạn không còn được xử lý, cần gửi **deadline/expiry nghiệp vụ** trong contract và để consumer xác minh trước khi thực hiện side effect. Tuy nhiên, một consumer đã commit trước khi deadline kết thúc không thể bị “undo” chỉ bằng cách đặt `expiration`.

## 10. Timeout và giới hạn tải của broker

### Flow control có thể khiến publisher chờ lâu

Khi RabbitMQ chạm ngưỡng **memory/disk alarm**, broker có thể phát `connection.blocked` theo cơ chế của RabbitMQ cho AMQP 0-9-1; publisher bị chặn hoặc giảm khả năng gửi. Đây **không phải** lời khẳng định mọi connection đã đóng, và cũng không đồng nghĩa mọi publish bị NACK.

Một publisher nên:

- Theo dõi blocked/unblocked notifications khi thư viện hỗ trợ.
- Giới hạn số event đang `IN_FLIGHT` và số byte pending trong bộ nhớ.
- Ngừng đẩy thêm message khi không thể gửi an toàn; giữ event trong outbox hoặc queue nội bộ có dung lượng được quản trị.
- Phân biệt **đang blocked** với **đã nhận NACK** hoặc **đã timeout**; mỗi trạng thái cần xử lý khác nhau.
- Kiểm tra queue backlog, consumer lag, disk free, memory watermark và alarm tại broker.

### Quorum queue và publisher confirm

Đối với quorum queue, độ tin cậy dựa trên **replication/đồng thuận**, nên việc xác nhận publish chịu ảnh hưởng bởi số thành viên khả dụng, network giữa các node, fsync và tải. Nếu quorum không có đa số thành viên cần thiết, một số thao tác có thể không tiến triển; vì vậy confirm có thể trễ hoặc publisher gặp lỗi tùy tình trạng thực tế.

**Không thể kết luận “mất confirm = quorum chắc chắn mất message”.** Broker có thể đã commit vào quorum trước khi trả confirm nhưng tín hiệu không đến publisher. Ngược lại, một client reconnect thành công tới node khác không bảo đảm queue quorum đích đã hoạt động bình thường.

Với **classic queue**, thông lượng/độ bền còn phụ thuộc thiết kế queue, lưu trữ và trạng thái node sở hữu queue. Có nhiều node RabbitMQ **không tự nhân bản mọi classic queue**. Chọn loại queue và deadline theo yêu cầu mất mát/chịu lỗi thay vì chỉ dựa vào latency.

## 11. Quan sát kết quả gửi và lập runbook xử lý sự cố

Đo đúng các chỉ số quan trọng:

| Chỉ số | Mục đích |
| --- | --- |
| Tốc độ publish, confirm ACK/NACK và latency p50/p95/p99 | Biết broker đang xác nhận nhanh hay chậm và phát hiện phần đuôi độ trễ |
| Số attempt `IN_FLIGHT`, `UNKNOWN`, `RETRY_WAIT` trong outbox | Biết mức nợ gửi chưa xác nhận chắc chắn |
| `basic.return` / unroutable rate | Phát hiện exchange/binding/routing key sai |
| Số connection blocked và memory/disk alarms | Phát hiện broker tự giới hạn gửi vì tài nguyên |
| Queue `messages_ready`, `messages_unacknowledged`, consumer count | Phân biệt publish chậm với consumer chậm |
| Redelivery, retry, dead-letter counts | Phát hiện message trùng, lỗi xử lý và poison message |
| Quorum leader/majority availability và cluster health | Liên hệ confirm latency với sự cố node/replication |
| Age of oldest outbox event và số lần retry vượt ngưỡng | Đo SLA phát event, không chỉ số lỗi trong log |

Các lệnh CLI sau hỗ trợ điều tra mà không cần xem payload:

```bash
# Kiểm tra node, plugin và alarm bằng công cụ thích hợp.
rabbitmq-diagnostics status

# Theo dõi connection có thể bị blocked hoặc đã đóng.
rabbitmqctl list_connections name state channels

# Kiểm tra exchange và binding thực tế trong vhost mặc định.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Kiểm tra backlog và số consumer mỗi queue.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Cluster health; cần bổ sung kiểm tra quorum queue theo release.
rabbitmqctl cluster_status
```

Tên cột và tùy chọn CLI có thể thay đổi theo RabbitMQ release; đọc `--help` của phiên bản đang dùng nếu cần. Nếu bật RabbitMQ Management/Prometheus, dùng metrics publish/confirm/return, alarms và queue throughput để bổ sung. **Không đọc toàn bộ body production** hoặc đưa token/PII vào ticket chỉ để chẩn đoán thời gian chờ.

### Runbook: publisher timeout khi chờ confirm

1. **Ghi nhận attempt:** event ID, attempt ID, exchange, routing key, vhost, thời gian bắt đầu, timeout, kết quả return/confirm đã quan sát, node đang kết nối. Không log toàn bộ body.
2. **Phân loại có tín hiệu rõ không:** có `basic.return`, confirm NACK, `channel.close` hay chỉ timeout? Với timeout thuần, giữ trạng thái UNKNOWN.
3. **Kiểm tra kết nối:** DNS/TCP/TLS, heartbeat, socket errors, blocked connection, log broker và trạng thái node/cluster.
4. **Kiểm tra đích:** exchange tồn tại, binding đúng, queue có sẵn, permissions, alternate exchange và vhost có khớp không.
5. **Kiểm tra broker:** disk/memory alarms, số publish chưa confirm, queue ingress, quorum majority và consumer backlog.
6. **Giữ dữ liệu gửi:** đảm bảo event còn trong outbox, có lease/attempt tracking và retry có backoff; không cho nhiều worker gửi trùng không kiểm soát.
7. **Đối soát:** nếu có late confirm, ghép đúng attempt. Nếu vẫn UNKNOWN, chấp nhận retry với **cùng event ID** và consumer idempotent.
8. **Xác minh đầu cuối:** theo dõi queue và kết quả Billing nghiệp vụ; không chỉ nhìn ACK của publisher.
9. **Đánh giá lại timeout:** đối chiếu histogram confirm latency với số timeout và SLA; tránh tăng timeout vô hạn thay vì sửa nút nghẽn.

## 12. Các tình huống thực tế dễ đưa ra kết luận sai

### Tình huống A — Confirm mất sau khi message đã vào queue

Publisher gửi `evt-123`, broker ghi message vào `billing.orders` và gửi confirm nhưng network đứt. Publisher timeout rồi retry. Consumer có thể nhận **hai delivery của cùng event**. Đáp án an toàn là **không xóa outbox trước khi có bằng chứng**, retry khi cần với **event ID không đổi**, và dùng idempotency ở Billing.

### Tình huống B — Return rồi confirm ACK

Publisher gửi vào topic exchange `orders.events` với routing key `orders.deleted.eu` nhưng không có binding nào đến queue. `mandatory=true` khiến broker gửi `basic.return(312 NO_ROUTE)`; broker sau đó có thể gửi publisher confirm ACK cho lần publish. Chỉ kiểm tra `ack=true` sẽ khiến publisher **báo nhầm thành công đã route**.

### Tình huống C — Timeout quá thấp khi quorum queue đang hồi phục

Sau một node failover, confirm latency tăng đáng kể trong thời gian ngắn. Publisher đặt timeout 100 ms và retry liên tục, khiến lượng publish tăng thêm. Cần đo latency trong điều kiện failover, đặt timeout và backoff phù hợp, giới hạn outstanding messages và kiểm tra quorum health; không suy ngay broker làm mất dữ liệu.

### Tình huống D — Request HTTP trả 504 nhưng outbox vẫn gửi

API tạo đơn hàng commit transaction xong nhưng request client bị gateway timeout. Outbox worker sau đó publish thành công. Client gọi lại HTTP request tạo đơn hàng có thể gây trùng **ngay ở tầng API**, trước khi xét RabbitMQ. Cần idempotency key cho thao tác tạo đơn, cùng với event ID ổn định trong outbox và consumer idempotent.

### Tình huống E — Broker blocked, ứng dụng giữ quá nhiều pending

Memory/disk alarm khiến publish bị chặn. Ứng dụng tiếp tục chất message vào bộ nhớ và tạo thêm hàng nghìn thread chờ confirm, cuối cùng bị OOM. Cần giới hạn pending attempts, áp dụng backpressure, giữ event bền vững trong outbox và quan sát connection blocked/alarms; chỉ tăng timeout là không đủ.

### Tình huống F — ACK ở consumer bị mất

Billing đã lưu hóa đơn nhưng mất connection trước khi broker ghi nhận consumer ACK. Message được redeliver và Billing có nguy cơ tạo hóa đơn thứ hai. Việc publisher đã có confirm từ lâu **không ngăn được** tình huống này. Cần transaction/deduplication tại consumer.

### Tình huống G — Retry đổi `messageId`

Một service mỗi lần timeout lại tạo UUID mới rồi gửi cùng payload. Consumer dùng `messageId` để chống trùng sẽ xem mỗi lần là event mới. Cần phân biệt **event ID ổn định** và **attempt ID riêng cho mỗi lần gửi**; message metadata dùng event ID ổn định, còn correlation của confirm có thể chứa attempt ID.

### Tình huống H — Không có binding nhưng tăng consumer

Publisher gửi `orders.created.eu`, queue Billing chỉ bind `orders.created`. Dù tăng từ 2 lên 20 consumer, message vẫn không route vào Billing. Cần xem exchange type, binding, routing key, mandatory returns; **timeout/retry không tự sửa topology sai**.

## 13. Bài tập thực hành

**Lab 1 — Phân biệt return và confirm:**

1. Trên vhost lab, tạo topic exchange `orders.events.demo` và queue `billing.orders.demo`, bind `orders.created`.
2. Bật publisher confirms và `mandatory=true`, đăng ký return callback.
3. Publish `orders.created` với JSON hợp lệ và quan sát confirm.
4. Publish `orders.unknown`, quan sát return (nếu không có queue/AE nào route) và confirm riêng.
5. Ghi bảng kết quả theo `returned`, `confirmAck`, `confirmNack`, `unknown`.

**Lab 2 — Thử timeout một cách an toàn:**

1. Viết publisher có outbox giả lập trong môi trường thử nghiệm, giữ event ID cố định.
2. Đặt một deadline chờ confirm rất ngắn **chỉ trong lab**, khiến trạng thái UNKNOWN xuất hiện.
3. Cho worker retry có backoff và attempt ID mới, nhưng giữ event ID trong message.
4. Dùng consumer idempotent; đối soát số lần publish, delivery và side effect nghiệp vụ.
5. Không dùng timeout cực ngắn trên production như một cách tăng thông lượng.

**Lab 3 — Nối với sự cố consumer:**

1. Tạo một consumer xử lý đơn hàng, commit DB rồi cố tình ngắt connection trước ACK trong lab.
2. Quan sát redelivery và xác minh thao tác nghiệp vụ không bị nhân đôi nhờ processed-event ID.
3. So sánh vai trò publisher confirm với consumer ACK khi báo cáo kết quả.

**Lab 4 — Kiểm tra broker blocked:**

Trên môi trường riêng, tìm hiểu `connection.blocked` và metrics memory/disk alarm theo khả năng kiểm thử an toàn. Không chủ động làm đầy disk production. Mô tả cách publisher giới hạn số publish đang chờ confirm và giữ outbox khi broker không nhận thêm tải.

## 14. Câu hỏi tự kiểm tra

1. `basicPublish(...)` trả về không ném exception có chứng minh broker đã lưu message không? Tại sao?
2. Nếu `waitForConfirmsOrDie(5000)` timeout, có được kết luận broker chưa nhận message không?
3. Connection timeout, heartbeat timeout và confirm timeout khác nhau thế nào? Vì sao cùng một giá trị cấu hình không áp dụng cho cả ba?
4. `basic.return` khác publisher `basic.nack` và consumer `basic.nack` như thế nào?
5. Trong trường hợp `mandatory=true`, vì sao broker có thể return message rồi vẫn gửi publisher confirm ACK?
6. Tại sao tăng timeout chờ confirm không loại bỏ hoàn toàn kết quả UNKNOWN?
7. Outbox giải quyết phần nào của bài toán “đã commit DB nhưng publish chưa chắc thành công”? Vì sao vẫn cần consumer idempotent?
8. Khi retry, trường nào phải giữ ổn định: event ID, attempt ID hay publish sequence number?
9. Làm thế nào xử lý late confirm của attempt 3 khi attempt 4 đang gửi mà không ghi đè trạng thái sai?
10. Một quorum queue mất đa số thành viên có thể tác động thế nào tới confirm latency và khả năng tiến triển?
11. Broker phát `connection.blocked` có đồng nghĩa mọi publish bị NACK không? Nên đo những metrics nào?
12. Consumer đã commit nghiệp vụ nhưng ACK bị mất. Liệu publisher confirm trước đó có giúp ngăn duplicate không?
13. Khi message không được route do thiếu binding, retry y nguyên với timeout lớn hơn có ích không?
14. Vì sao cần tách “broker xác nhận publish” và “mọi subscriber đã xử lý thành công” thành hai trạng thái nghiệp vụ?

## 15. Ghi nhớ

**Timeout khi chờ publisher confirm chỉ có nghĩa client chưa quan sát được kết quả trong thời hạn chờ; nó không có nghĩa RabbitMQ chắc chắn chưa nhận message.** Với AMQP 0-9-1, cần phân biệt **publish đã được broker confirm**, **message không route được và bị return**, **publisher NACK**, **kết quả UNKNOWN** và **consumer xử lý/ACK**. Mỗi tín hiệu thuộc một giai đoạn khác nhau.

Khi gửi dữ liệu bằng RabbitMQ Java Client hoặc Spring AMQP, hãy đặt các timeout theo từng tầng và theo SLA, theo dõi publisher confirms cùng mandatory returns, tránh retry nóng khi broker bị flow control, và ghi nhận **attempt ID** riêng nhưng giữ **event ID ổn định**. **Transactional outbox** giữ lại ý định publish đã commit; **retry có backoff** giúp vượt sự cố tạm thời; **consumer idempotent** ngăn side effect trùng khi producer hoặc broker giao lại message. Đây là cách xây dựng đường gửi thông điệp bất đồng bộ đáng tin cậy mà không giả định một timeout có thể cho ta biết chính xác mọi điều đã xảy ra trong mạng và broker.
