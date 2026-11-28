# Phân biệt broker xác nhận lưu nhận với consumer xử lý thành công

Trong RabbitMQ, publisher gửi message tới **exchange**; broker định tuyến message theo **binding/routing key** tới một hoặc nhiều **queue**; consumer đọc delivery từ queue rồi thực hiện nghiệp vụ. Ở giữa luồng này tồn tại **hai loại xác nhận độc lập** thường bị nhầm lẫn:

- **Publisher confirm:** RabbitMQ broker phản hồi cho publisher rằng **lần publish** đã được broker xử lý theo mức bảo đảm của exchange và các queue đích thực tế. Đây là xác nhận **cấp broker**, không phải kết quả chạy code nghiệp vụ.
- **Consumer acknowledgement:** Consumer gửi `basic.ack` cho broker sau khi nhận delivery, theo chính sách ACK của ứng dụng. ACK này xử lý trạng thái **delivery tại queue**, **không được chuyển trực tiếp thành publisher confirm** và không tự chứng minh mọi side effect nghiệp vụ đã đúng.

Ví dụ: dịch vụ Đơn hàng publish `order.paid`, broker gửi **publisher confirm ACK**; trong khi đó consumer Hóa đơn có thể đang tắt, backlog vẫn ở queue hoặc đang xử lý lỗi. Publisher không thể kết luận “hóa đơn đã tạo thành công” từ confirm ACK. Ngược lại, một consumer có thể **đã commit dữ liệu** nhưng mất channel trước ACK, khiến message được giao lại. Đây là cơ sở để thiết kế **outbox, idempotency, retry, dead-letter và theo dõi trạng thái nghiệp vụ**.

Bài thuộc chương **Xác nhận xuất bản** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng nhắn tin bất đồng bộ với exchange/queue/binding, Java client và Spring AMQP; làm rõ publisher confirms, consumer ACK, durability của classic/quorum queue, giới hạn tải và vận hành cluster. Các ví dụ chủ yếu dùng AMQP 0-9-1.

> **Thông điệp chính:** **Publisher confirm ACK ≠ consumer ACK ≠ nghiệp vụ hoàn tất.** Mỗi xác nhận trả lời một câu hỏi khác nhau, ở một điểm khác nhau trong luồng dữ liệu. Khi yêu cầu người dùng biết “đơn đã xử lý xong”, phải có **bằng chứng nghiệp vụ riêng**, không chỉ có ACK từ RabbitMQ.

## 1. Một message đi qua những mốc nào?

```mermaid
sequenceDiagram
    participant P as Publisher / Orders API
    participant X as RabbitMQ exchange
    participant Q as Queue billing.jobs
    participant C as Billing consumer
    participant DB as Billing database
    P->>X: basic.publish(exchange, routingKey, eventId)
    X->>Q: Route message theo binding
    Note over X,Q: Broker chấp nhận publish theo độ bền queue
    X-->>P: Publisher confirm ACK
    Note over P: Chỉ biết broker xác nhận lần publish
    Q->>C: basic.deliver(message, deliveryTag)
    C->>DB: Validate / transaction / ghi kết quả
    DB-->>C: Commit thành công
    C->>Q: Consumer basic.ack(deliveryTag)
    Note over C,DB: Xử lý nghiệp vụ hoàn tất theo hợp đồng
```

Sơ đồ dùng một queue để đơn giản hóa. Trên thực tế, cùng message có thể được route đến **nhiều queue độc lập**: Billing, Audit, Analytics. Khi đó mỗi queue có backlog, delivery và ACK riêng, không phải một consumer ACK thay mặt cho tất cả.

### Năm câu hỏi khác nhau

| Câu hỏi | Ai có khả năng trả lời? | Bằng chứng phù hợp | Không thể suy ra |
| --- | --- | --- | --- |
| Ứng dụng có tạo ý định phát sự kiện chưa? | Ứng dụng/DB | Transaction DB + outbox record | RabbitMQ đã nhận |
| Broker đã xác nhận **lần publish** chưa? | RabbitMQ broker → publisher | Publisher confirm ACK/NACK | Consumer xử lý thành công |
| Message đã được route tới **đúng tập queue yêu cầu** chưa? | Topology + broker + kiểm thử/giám sát | Bindings, mandatory return, queue-level kiểm chứng | Tất cả consumer đã hoàn tất |
| Một delivery đã được consumer ACK chưa? | Consumer → RabbitMQ | `basic.ack` trên consuming channel; metrics | Side effect ngoài broker luôn đúng |
| Hóa đơn/đơn hàng đã xử lý nghiệp vụ xong chưa? | Dịch vụ sở hữu nghiệp vụ | Transaction/record trạng thái, completion event, API tra cứu | Có thể thay bằng publisher confirm |

**Một xác nhận thành công có thể đến trước hoặc sau các sự kiện khác** tùy thời gian giao message, khả năng xử lý và đường mạng. Không xem sơ đồ là cam kết về thứ tự thời gian tuyệt đối giữa confirm tới publisher và consumer thực thi: một consumer nhanh có thể xử lý trước khi publisher quan sát confirm.

## 2. Publisher confirm thực sự xác nhận điều gì?

Để nhận publisher confirms qua RabbitMQ Java client, publisher bật **confirm mode trên channel** bằng `channel.confirmSelect()`. Mỗi lần publish trên channel được gắn **publish sequence number**. RabbitMQ gửi về **`basic.ack` hoặc `basic.nack`** cho các lần publish tương ứng; callback có thể chứa cờ `multiple` để xác nhận nhiều sequence.

### Các lớp cần phân biệt

1. **Gọi `basicPublish()` thành công:** không có lỗi tức thì khi client viết frame; **không phải** bằng chứng broker đã nhận an toàn.
2. **Nhận publisher confirm ACK:** broker xác nhận việc xử lý publish theo ngữ nghĩa tương ứng với nơi message được route và loại queue. Đây là **mốc publisher biết broker chịu trách nhiệm ở lớp message broker**, không phải một lời xác nhận từ business consumer.
3. **Nhận publisher confirm NACK:** broker không thể xác nhận publish thành công trong một tình huống bất thường. Không tự suy ra mọi queue/consumer đã rollback toàn bộ hiệu ứng.
4. **Timeout/mất connection trước confirm:** publisher **không biết chắc** broker đã nhận hay chưa. Retry có thể dẫn đến message trùng.

### Độ bền của message không chỉ đến từ confirm

Ý nghĩa đảm bảo của ACK phụ thuộc vào **queue đích và cấu hình**:

| Trường hợp | Điều cần hiểu |
| --- | --- |
| Message tới queue classic durable, message persistent | Confirm gắn với việc broker đã đáp ứng bảo đảm về tiếp nhận/lưu trữ tương ứng; thường phải được lưu bền vững theo semantics của RabbitMQ |
| Message tới **quorum queue** | Confirm liên quan việc message được chấp nhận theo cơ chế sao chép/đồng thuận của quorum queue; sức chịu lỗi phụ thuộc có đủ members và quorum |
| Message **non-persistent** hoặc queue transient | Confirm không biến chúng thành dữ liệu bền vững qua broker restart |
| Message route tới **nhiều queue** | Broker phải xử lý publish theo các queue đích thực tế; confirm không phản ánh tiến độ business consumer của từng queue |
| Message **không route tới queue nào** | Confirm ACK vẫn có thể xảy ra; phải xét `mandatory`/returns và alternate exchange |

Không phát biểu chung rằng “ACK của broker nghĩa là message **chắc chắn nằm trên disk vĩnh viễn**”. Broker vẫn chịu ảnh hưởng của loại queue, retention, TTL, queue deletion, vận hành cluster, lỗi hạ tầng cực đoan và chính sách replication. Publisher confirm cũng không giống một bản backup hoặc một kho lưu trữ event có thể replay mọi lúc.

### Publisher sequence number không phải delivery tag

| Thuộc tính | Publisher confirm sequence | Consumer delivery tag |
| --- | --- | --- |
| Cấp/ghi nhận tại | Publishing channel | Consuming channel |
| Dùng với | Broker phản hồi confirm ACK/NACK | Consumer gọi `basicAck/basicNack/basicReject` |
| Phạm vi | **Một publishing channel** | **Một consuming channel** |
| Qua reconnect | Thế hệ channel mới, sequence mới | Thế hệ channel mới, tag mới |
| Định danh event xuyên phiên | **Không** | **Không** |

Không dùng một trong hai loại số này làm khóa idempotency hay giao tiếp với database nghiệp vụ. Sử dụng **`eventId` ổn định** do ứng dụng cấp và giữ qua retry.

## 3. Consumer acknowledgement xác nhận điều gì?

Consumer nhận message từ queue trên một channel. Trong chế độ **manual acknowledgement** (`autoAck=false` với RabbitMQ Java client, hoặc `AcknowledgeMode.MANUAL` nếu Spring listener tự quyết định), ứng dụng gọi:

```java
channel.basicAck(deliveryTag, false);
```

Broker xem delivery đó đã được xác nhận để có thể loại khỏi tập **unacknowledged** của queue, theo semantics loại queue đang sử dụng.

### ACK của consumer có thật sự bảo đảm “đã xử lý” không?

**Bản thân frame `basic.ack` không thể chứng minh nghiệp vụ đã xử lý đúng.** Nó chỉ chứng minh consumer **đã gửi yêu cầu xác nhận**. Việc ACK phản ánh xử lý thành công hay không phụ thuộc vào **thời điểm ứng dụng gửi ACK**:

| Thứ tự trong consumer | Rủi ro |
| --- | --- |
| `basicAck` **trước** khi commit DB | Consumer crash sau ACK nhưng trước commit → broker có thể không redeliver, nghiệp vụ chưa hoàn tất |
| Commit DB **trước**, rồi `basicAck` | Nếu mất connection trước ACK, message có thể redeliver → cần idempotency |
| Gửi ACK sau khi **đưa tác vụ vào RAM queue** | RAM queue mất khi process chết; ACK có thể khiến message không được khôi phục |
| Commit DB/outbox cùng transaction rồi ACK | Cho phép phục hồi ý định công việc từ DB; vẫn cần idempotency cho redelivery |
| Dùng `autoAck=true` | Broker không đợi consumer xác nhận xử lý; phù hợp luồng cho phép mất delivery, không phù hợp mặc định cho nghiệp vụ bắt buộc |

**Cách làm thường được ưu tiên cho nghiệp vụ có side effect:** thực hiện transaction bền vững/idempotent trước, rồi ACK trên đúng **channel và deliveryTag** đã nhận. Nếu ACK bị mất, xử lý lại cùng `eventId` phải không nhân đôi hiệu ứng.

### Consumer ACK không gửi ngược tới publisher

RabbitMQ **không tự ghép** một consumer `basic.ack(deliveryTag)` với một publisher confirm và báo “consumer của message này đã xử lý xong”. Consumer và publisher thường có **connection/channel khác nhau**, và có thể thuộc hai dịch vụ độc lập, thậm chí chạy ở thời điểm khác nhau.

Nếu một tác vụ yêu cầu phản hồi nghiệp vụ cho publisher, ứng dụng phải thiết kế **completion event**, **request–reply có correlation ID**, **trạng thái trong DB** hoặc **API tra cứu trạng thái**. Đây là một hợp đồng ứng dụng, không phải tính năng được suy ra từ publisher confirm.

## 4. Bốn kịch bản: broker ACK nhưng kết quả nghiệp vụ rất khác nhau

### 4.1. ACK publish, consumer offline

```text
T0  Orders API publishes evt-100 -> exchange
T1  RabbitMQ routes evt-100 -> billing.jobs (durable)
T2  RabbitMQ -> publisher confirm ACK
T3  Billing consumer đang offline; message nằm ở queue, messages_ready > 0
T4  Consumer khởi động lại, bắt đầu xử lý
T5  Consumer commit DB và ACK delivery
```

Ở **T2**, publisher chỉ có cơ sở báo **“đã giao cho broker”**, không có cơ sở báo **“đã tạo hóa đơn”**.

### 4.2. ACK publish, consumer chạy nhưng thất bại

```text
Publisher confirm ACK
    |
    v
Consumer nhận event -> gọi API downstream -> timeout
    |
    +-- NACK / retry với backoff
    +-- Vượt số lần thử -> Dead-letter queue / alert
```

Publisher confirm ACK ban đầu vẫn không sai: broker đã chấp nhận message, còn **bước xử lý nghiệp vụ** thất bại về sau. Retry/DLQ không tự đổi confirm ACK thành NACK cho publisher.

### 4.3. ACK publish, consumer ACK quá sớm

```text
T0 Publisher confirm ACK
T1 Consumer basic.ack ngay khi nhận message
T2 Consumer bắt đầu gọi payment gateway
T3 Consumer crash trước khi giao dịch hoàn tất
```

Broker có thể xem delivery đã xong vì consumer **ACK sớm**; về sau không còn message trong queue để tự phát lại. Đây là lỗi đặt sai thời điểm consumer ACK, không phải lỗi của publisher confirm.

### 4.4. ACK publish, consumer commit thành công nhưng ACK delivery bị mất

```text
T0 Publisher confirm ACK
T1 Consumer xử lý event evt-200, commit DB
T2 Channel/connection đóng trước khi broker nhận consumer ACK
T3 RabbitMQ redeliver evt-200 khi queue còn và sẵn sàng
T4 Consumer mới thấy evt-200 đã xử lý, không làm lại side effect
T5 Consumer mới ACK delivery của lần nhận mới
```

Lúc này cả publisher và nghiệp vụ có thể đã thành công, nhưng message vẫn **redeliver** do ACK ở chặng consumer không rõ trạng thái. Sử dụng **idempotency key** và ràng buộc DB để bảo vệ nghiệp vụ.

## 5. Routing: publisher confirm ACK còn chưa đủ chứng minh queue đích đúng

Publisher gửi message đến **exchange**, không trực tiếp phát danh sách queue. Nếu không có binding khớp và không có alternate exchange phù hợp, message có thể **unroutable**.

| Kịch bản định tuyến | Publisher confirm | `mandatory=true` và `basic.return` | Kết luận |
| --- | --- | --- | --- |
| Route đúng tới `billing.jobs` | Có thể ACK | Không return | Broker chấp nhận publish; consumer chưa chắc đã xử lý |
| Không queue nào khớp routing key | Vẫn **có thể ACK** | Broker có thể trả message trước confirm | Không có queue nhận; confirm ACK không cứu được |
| Billing khớp, Audit binding bị thiếu | Có thể ACK | **Không return chỉ vì thiếu Audit** | Cần kiểm định tập queue bắt buộc bằng topology test |
| Exchange không tồn tại | Channel-level error khi publish | Không phải unroutable thông thường | Không coi là confirm ACK bình thường |
| Route qua alternate exchange tới queue dự phòng | Theo kết quả publish tại tuyến thực tế | Không nhất thiết có return | Phải kiểm tra đường đi qua AE |

RabbitMQ gửi **`basic.return`** cho publisher của message `mandatory` khi message không thể route tới queue theo ngữ nghĩa áp dụng. Với một message bắt buộc route nhưng không có tuyến, returned message được chuyển **trước publisher confirm tương ứng**. Vì vậy callback cần phân biệt:

- **Confirm ACK + không return:** broker chấp nhận publish và không thấy returned message cho lần gửi đó; vẫn cần kiểm tra **queue bắt buộc** và nghiệp vụ.
- **Confirm ACK + có return:** lần publish đã được broker xử lý, nhưng message **không đến queue đích theo kỳ vọng**.
- **Confirm NACK hoặc timeout:** broker không xác nhận publish thành công hoặc trạng thái không rõ; không suy luận đã xử lý nghiệp vụ.

`mandatory=true` chỉ giúp phát hiện **hoàn toàn không định tuyến được** trong ngữ nghĩa tương ứng; nó **không phát hiện thiếu một trong nhiều queue đích** nếu message vẫn đến được ít nhất một queue khác.

### Ví dụ nghiệp vụ: hai queue độc lập

```mermaid
flowchart LR
    P[Orders publisher] -->|order.paid| X["Topic exchange<br/>orders.events"]
    X -->|order.paid| B[Queue billing.jobs]
    X -->|order.#| A[Queue audit.jobs]
    B --> BC[Billing consumer]
    A --> AC[Audit consumer]
```

Một lần publish có thể được **broker confirm** sau khi broker xử lý các tuyến đích. Tuy nhiên **Billing** có thể đã tạo hóa đơn trong lúc **Audit** còn backlog; publisher confirm **không diễn đạt trạng thái hoàn tất riêng của hai nhóm**. Nếu doanh nghiệp yêu cầu “cả Billing lẫn Audit đã hoàn tất”, cần một **workflow/aggregation status** dựa trên kết quả từng nhóm.

## 6. Thực hành Java client: publisher confirm đến trước khi xử lý nghiệp vụ

Ví dụ Java dưới đây minh họa **hai channel** trên cùng connection: channel publisher bật confirm mode; channel consumer chỉ lấy message **sau** khi publisher đã nhận confirm ACK. Như vậy, có thể quan sát một sự kiện **broker đã xác nhận nhưng chưa có bất kỳ consumer nào xử lý**.

### 6.1. Tạo topology test và nhận confirm

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class ConfirmIsNotProcessingDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/rabbitmq-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("confirm-separation-lab");
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Chỉ dùng tài nguyên này trong vhost lab có quyền cấu hình.
            publisher.exchangeDeclare(
                    "lab.orders", BuiltinExchangeType.DIRECT, true);
            publisher.queueDeclare(
                    "lab.billing", true, false, false, null);
            publisher.queueBind(
                    "lab.billing", "lab.orders", "order.paid");

            publisher.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            publisher.addReturnListener(
                    (replyCode, replyText, exchange, routingKey, props, body) -> {
                        returned.set(true);
                        System.err.println("Unroutable: " + replyText);
                    });

            String eventId = UUID.randomUUID().toString();
            byte[] payload = ("order-paid:" + eventId)
                    .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2) // persistent
                            .contentType("text/plain")
                            .build();

            publisher.basicPublish(
                    "lab.orders", "order.paid", true, properties, payload);

            // Chờ publisher confirms cho publish đã phát trên channel này.
            publisher.waitForConfirmsOrDie(10_000);
            System.out.println("Broker confirmed publish " + eventId);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Routing failed, despite publisher confirm");
            }

            // CHỈ BÂY GIỜ consumer thử lấy message.
            // Tức là lúc confirm đến: chưa có xử lý nghiệp vụ nào.
            GetResponse response = consumer.basicGet("lab.billing", false);
            if (response == null) {
                throw new IllegalStateException(
                        "Message not available in lab queue");
            }

            String receivedId = response.getProps().getMessageId();
            long deliveryTag = response.getEnvelope().getDeliveryTag();
            if (!eventId.equals(receivedId)) {
                // Môi trường lab phải sạch; không ACK message không phải của test.
                throw new IllegalStateException("Unexpected event in lab queue");
            }

            // Thay bằng business transaction + idempotency thực tế.
            System.out.println("Business processing " + receivedId);
            consumer.basicAck(deliveryTag, false);
            System.out.println("Consumer ACK after processing " + receivedId);
        }
    }
}
```

**Cách chạy:** tạo vhost `/rabbitmq-lab` và user có quyền trước khi chạy; dùng RabbitMQ Java client 5.x tương ứng, đặt `RABBITMQ_USER`/`RABBITMQ_PASSWORD`, chạy trên **môi trường test cách ly**. Queue `lab.billing` trong ví dụ là durable và không tự xóa; sau thí nghiệm, dọn tài nguyên **chỉ khi chắc chắn không thuộc hệ thống khác**.

**Điểm cần quan sát:** dòng `Broker confirmed publish` được in ra **trước** khi code lấy message bằng `basicGet`. Vì publisher và consumer được lập trình tuần tự trong thí nghiệm, có thể chứng minh **một publisher confirm có thể xảy ra khi business handler chưa hề chạy**.

**Giới hạn:** đây là bài lab, chưa phải ứng dụng sản xuất. `basicGet` dùng để quan sát một message trong **queue test không có consumer cạnh tranh**; không dùng nó để đọc/ACK trực tiếp queue production. Dòng `System.out.println("Business processing")` **không phải** transaction nghiệp vụ. Mã chưa triển khai retry, outbox, idempotency, xử lý đầy đủ publisher NACK/return và bảo vệ trường hợp confirm timeout.

### 6.2. Vì sao cần channel publisher và consumer khác nhau?

Mỗi channel có bộ sequence riêng. Với publisher confirm, `getNextPublishSeqNo()` thuộc **publishing channel**; với consumer, `response.getEnvelope().getDeliveryTag()` thuộc **consuming channel**.

```java
// Publishing channel:
long publishSeq = publisher.getNextPublishSeqNo();
publisher.basicPublish("lab.orders", "order.paid", true, properties, payload);

// Consuming channel:
GetResponse result = consumer.basicGet("lab.billing", false);
long deliveryTag = result.getEnvelope().getDeliveryTag();
consumer.basicAck(deliveryTag, false);
```

Ví dụ minh họa hai trường hợp **độc lập**; không chèn thêm đoạn này vào chương trình phần trước nếu không chủ đích gửi thêm message. **Không gọi `consumer.basicAck(publishSeq, false)`**: đó là sử dụng sai loại tag và có thể gây `406 PRECONDITION_FAILED - unknown delivery tag` hoặc ACK nhầm delivery nếu trùng số trên channel.

### 6.3. Có thể chờ ACK từ consumer qua `waitForConfirmsOrDie` không?

**Không.** `publisher.waitForConfirmsOrDie(...)` chỉ chờ **publisher confirms cho các publish trên channel publisher**. Nó không lắng nghe consumer ACK trên channel khác và không có semantics chờ handler hoàn tất.

Nếu nghiệp vụ đòi hỏi kết quả xử lý, hãy dùng **completion event/API trạng thái** được thiết kế riêng như phần 10. Không tự tạo vòng `waitForConfirmsOrDie()` vô hạn để mong consumer ACK sau vài giây.

## 7. Theo dõi confirm bất đồng bộ và những lần publish chưa rõ kết quả

Trong production, publisher thường có nhiều message in-flight. RabbitMQ cung cấp **confirm listener** để ứng dụng nhận ACK/NACK bất đồng bộ, theo sequence number của publishing channel.

### 7.1. Mẫu theo dõi theo sequence

```java
import com.rabbitmq.client.Channel;
import java.util.NavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

// Được tạo riêng cho MỘT publishing channel.
NavigableMap<Long, String> pending = new ConcurrentSkipListMap<>();
channel.confirmSelect();

channel.addConfirmListener(
        (deliveryTag, multiple) -> {
            if (multiple) {
                // Xác nhận mọi publish outstanding có sequence <= tag.
                pending.headMap(deliveryTag, true).clear();
            } else {
                pending.remove(deliveryTag);
            }
        },
        (deliveryTag, multiple) -> {
            if (multiple) {
                // Trước khi xóa phải đưa những eventId bị NACK
                // vào một hàng xử lý lỗi/reconciliation bền vững.
                var failedIds = new java.util.ArrayList<>(
                        pending.headMap(deliveryTag, true).values());
                recordFailures(failedIds); // Hàm do ứng dụng tự triển khai.
                pending.headMap(deliveryTag, true).clear();
            } else {
                String failedId = pending.remove(deliveryTag);
                recordFailure(failedId); // Hàm do ứng dụng tự triển khai.
            }
        });

// Chỉ một luồng sở hữu channel thực hiện ba bước liên tiếp:
long sequence = channel.getNextPublishSeqNo();
pending.put(sequence, eventId);
channel.basicPublish(exchangeName, routingKey, true, properties, payload);
```

Đây là **khung minh họa API**, không phải một lớp Java độc lập có đầy đủ biến, imports và phương thức `recordFailures/recordFailure`. Cần xử lý callback, channel recovery, race condition, correlation với returned message và nguồn trạng thái **bền vững** trước khi đưa vào production.

### 7.2. Các điểm dễ làm sai

- **Callback ACK/NACK không đồng nghĩa callback từ consumer.** Chúng chỉ đến từ broker trên **publishing channel**.
- Khi `multiple=true`, cần xử lý toàn bộ sequence outstanding **không lớn hơn tag** trên channel đó. Không lấy số sequence làm `eventId` bền vững.
- **Không thực hiện DB I/O lâu trong callback network của Java client.** Đẩy kết quả sang executor/queue được quản lý và phải có cơ chế bù đắp nếu bước ghi DB thất bại.
- **Backpressure:** giới hạn số outstanding confirms; nếu không, `pending` map và bộ đệm có thể tăng không giới hạn khi broker chậm hoặc có resource alarm.
- **Channel generation:** sau reconnect, các sequence thuộc channel cũ không được gán vào channel mới. Những publish chưa có confirm phải được xử lý như **chưa rõ kết quả**, không tự coi đã mất ở broker.
- **Return và confirm phải liên kết theo đúng message.** Với nhiều publish in-flight, không dùng một boolean global `returned` để quyết định kết quả của mọi event; cần ID tương quan.
- **Không xóa pending trước khi trạng thái được ghi an toàn.** Nếu callback đã xóa map nhưng process chết trước khi commit outbox, không còn căn cứ phục hồi trừ khi đã có nguồn dữ liệu bền vững khác.

### 7.3. Timeout không phải NACK

```mermaid
flowchart TD
    A[Publisher gửi evt-42] --> B{Kết quả nhận từ broker?}
    B -->|Confirm ACK| C[Broker đã xác nhận publish]
    B -->|Confirm NACK| D[Ghi nhận broker không xác nhận thành công]
    B -->|Timeout / connection mất| E[UNKNOWN: có thể đã nhận hoặc chưa]
    C --> F{Có basic.return?}
    F -->|Có| G[Không route được theo hợp đồng]
    F -->|Không| H[Publish được xác nhận, vẫn chờ nghiệp vụ]
    D --> I[Retry/reconciliation theo eventId]
    E --> I
```

Với `evt-42`, có thể broker đã ghi message rồi gửi confirm, nhưng kết nối mất **trước khi confirm đến publisher**. Publisher nhìn thấy timeout giống trường hợp broker chưa nhận. Nếu thử gửi lại, consumer có thể nhận **hai message mang cùng `eventId`**. Do đó, dùng **idempotent consumer** là yêu cầu thực tế ngay cả khi publisher đã bật confirms.

## 8. Spring AMQP: `CorrelationData` xác nhận publish, `@RabbitListener` xác nhận delivery

Spring AMQP cung cấp API dễ tích hợp nhưng vẫn giữ ranh giới cơ bản: `RabbitTemplate` dùng để publish và theo dõi confirms/returns; `@RabbitListener` được quản lý bởi listener container để xử lý message và acknowledgements.

### 8.1. Bật correlated confirms và returns

Ví dụ cấu hình Spring Boot hỗ trợ các thuộc tính này:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Cấu hình phải được đối chiếu với phiên bản Spring Boot/Spring AMQP và cách tạo `ConnectionFactory` của dự án. Nếu tạo `CachingConnectionFactory` riêng, cần bảo đảm mọi setting thực sự áp dụng cho instance đang dùng. `mandatory=true` giúp nhận returned message khi không route được, nhưng **không thay publisher confirms**.

### 8.2. Publisher chỉ đánh dấu “broker đã xác nhận”

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final PublishOutcomeStore outcomes;

    public OrderEventPublisher(
            RabbitTemplate rabbitTemplate, PublishOutcomeStore outcomes) {
        this.rabbitTemplate = rabbitTemplate;
        this.outcomes = outcomes;
    }

    public void publishPaid(String eventId, String orderId) {
        CorrelationData correlation = new CorrelationData(eventId);
        // eventId phải được lưu bền vững trước khi hứa với caller.
        outcomes.markPending(eventId);

        try {
            rabbitTemplate.convertAndSend(
                    "orders.events",
                    "order.paid",
                    new OrderPaidEvent(eventId, orderId),
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    correlation);
        } catch (RuntimeException failure) {
            outcomes.markUnknown(eventId, failure);
            throw failure;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                outcomes.markUnknown(eventId, error);
            } else if (!confirm.isAck()) {
                outcomes.markPublishNack(eventId, confirm.getReason());
            } else if (correlation.getReturned() != null) {
                outcomes.markUnroutable(eventId);
            } else {
                outcomes.markBrokerConfirmed(eventId);
            }
            // Cấm đánh dấu BUSINESS_COMPLETED trong callback này!
        });
    }
}
```

Trong ví dụ, `OrderPaidEvent` và `PublishOutcomeStore` là **các loại/hợp đồng nghiệp vụ cần tự định nghĩa**. `markPending`, `markUnknown`, `markPublishNack`, `markUnroutable`, `markBrokerConfirmed` phải có triển khai lưu trạng thái bền vững; nếu callback ghi DB lỗi phải có cơ chế phát hiện và phục hồi. `correlation.getReturned()` cần được quản lý theo phiên bản Spring AMQP dùng correlated returns/confirm.

**Điểm quan trọng:** `markBrokerConfirmed(eventId)` chỉ nên chuyển sang trạng thái kiểu **`BROKER_CONFIRMED`**, **không** được cập nhật order thành `INVOICED` hoặc `SETTLED` nếu các hiệu ứng ấy thuộc consumer downstream.

### 8.3. Consumer xử lý nghiệp vụ bằng listener container

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService billingService;

    public BillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.jobs")
    public void onOrderPaid(OrderPaidEvent event) {
        // Transaction + eventId deduplication thuộc BillingService.
        billingService.generateInvoiceOnce(
                event.eventId(), event.orderId());
        // Spring AUTO ACK sau khi listener return thành công
        // nếu container được cấu hình ở AcknowledgeMode.AUTO.
    }
}
```

Ví dụ giả định message converter có thể deserialize `OrderPaidEvent`, queue tồn tại, listener container dùng **`AcknowledgeMode.AUTO`** và error/retry policy đã được cấu hình. `BillingService` phải bảo đảm transaction/idempotency. Nếu service ném exception, container sẽ áp dụng chính sách lỗi tương ứng; không có nghĩa broker đã hoàn tất nghiệp vụ chỉ vì publisher callback nhận confirm.

**Lưu ý về Spring `AUTO`:** container thường ACK delivery **sau khi listener hoàn tất bình thường**; nó **không phải** AMQP `autoAck=true`. Với `MANUAL`, ứng dụng tự gọi `channel.basicAck` trên đúng delivery tag/channel. Không trộn hai cơ chế làm double ACK.

### 8.4. Hai callback không liên quan tới nhau

```text
OrderEventPublisher:
  CorrelationData future -> broker ACK/NACK/return
                            -> PublishOutcomeStore.BROKER_CONFIRMED

BillingListener:
  RabbitMQ delivery -> BillingService.generateInvoiceOnce(...)
                      -> commit DB -> consumer ACK
                      -> BillingService.INVOICE_CREATED
```

Không có dòng framework mặc định nào tự chuyển `CorrelationData` sang `INVOICE_CREATED`. Nếu cần, **Billing** phải phát một completion event hoặc cập nhật một kho trạng thái nghiệp vụ có thể truy vấn.

## 9. Thiết kế trạng thái end-to-end: từ yêu cầu đến kết quả nghiệp vụ

Thay vì một biến boolean `sent=true`, hệ thống nên lưu các **mốc trạng thái riêng** cho việc tiếp nhận, publish và hoàn tất nghiệp vụ:

```mermaid
stateDiagram-v2
    [*] --> REQUEST_ACCEPTED: API nhận lệnh và lưu bền vững
    REQUEST_ACCEPTED --> PUBLISH_PENDING: Outbox record sẵn sàng gửi
    PUBLISH_PENDING --> PUBLISH_IN_FLIGHT: Relay basic.publish
    PUBLISH_IN_FLIGHT --> BROKER_CONFIRMED: Confirm ACK + routing hợp lệ
    PUBLISH_IN_FLIGHT --> PUBLISH_UNKNOWN: Timeout / mất connection
    PUBLISH_IN_FLIGHT --> ROUTING_FAILED: Returned / topology sai
    PUBLISH_UNKNOWN --> PUBLISH_PENDING: Retry/reconcile cùng eventId
    ROUTING_FAILED --> PUBLISH_PENDING: Sửa topology rồi retry
    BROKER_CONFIRMED --> BUSINESS_PROCESSING: Consumer nhận delivery
    BUSINESS_PROCESSING --> BUSINESS_COMPLETED: Commit nghiệp vụ thành công
    BUSINESS_PROCESSING --> BUSINESS_RETRY: Xử lý lỗi tạm thời
    BUSINESS_RETRY --> BUSINESS_PROCESSING: Retry có backoff
    BUSINESS_RETRY --> BUSINESS_FAILED: Vượt retry / xử lý thủ công
    BUSINESS_COMPLETED --> [*]
```

Sơ đồ là **state machine của ứng dụng**, không phải các trạng thái RabbitMQ tự quản lý. Các chuyển trạng thái như `BROKER_CONFIRMED → BUSINESS_PROCESSING` chỉ được ghi nếu **có bằng chứng từ bên tiêu thụ**. Broker không tự phát business processing status cho publisher. Nếu consumer đã xử lý rất nhanh, completion event có thể đến trước khi publisher nhận confirm; hệ thống phải chịu được **event đến khác thứ tự** và không được cập nhật lùi trạng thái.

### Không nên dùng một cột `success`

| Trạng thái ví dụ | Ai ghi nhận? | Ý nghĩa cho người dùng |
| --- | --- | --- |
| `ACCEPTED` | API và DB | Yêu cầu đã được tiếp nhận/lưu bền vững |
| `PUBLISH_PENDING` | Outbox relay | Chưa biết broker đã nhận message |
| `BROKER_CONFIRMED` | Publisher confirm callback | Đã được RabbitMQ xác nhận ở chặng gửi |
| `PUBLISH_UNKNOWN` | Timeout/recovery | Không rõ broker đã nhận, cần đối soát |
| `ROUTING_FAILED` | Publisher returned message + hợp đồng routing | Chưa đến queue theo mong đợi |
| `BUSINESS_PROCESSING` | Consumer hoặc workflow store | Nghiệp vụ đang thực thi |
| `BUSINESS_COMPLETED` | Service sở hữu nghiệp vụ | Kết quả nghiệp vụ đã được commit |
| `BUSINESS_FAILED` | Service/workflow | Không hoàn tất; cần retry hoặc hỗ trợ |

Khi triển khai thực, các trạng thái có thể được tách thành **hai trục**: `deliveryStatus` và `businessStatus`, thay vì dùng một dãy tuyến tính. Ví dụ message được broker xác nhận nhưng consumer đã commit trước khi bản ghi confirm cập nhật trong DB; hai trục tránh việc “confirm đến muộn” ghi đè `BUSINESS_COMPLETED`.

### Ví dụ API trả trạng thái phù hợp

Một API không đợi hóa đơn tạo xong có thể trả:

```http
POST /orders/123/invoice-requests
Content-Type: application/json

{"requestId":"req-123","orderId":"123"}
```

Sau khi commit ý định xử lý vào DB/outbox:

```http
HTTP/1.1 202 Accepted
Location: /invoice-requests/req-123
Content-Type: application/json

{"requestId":"req-123","status":"ACCEPTED"}
```

Client có thể tra cứu:

```http
GET /invoice-requests/req-123

HTTP/1.1 200 OK
Content-Type: application/json

{"requestId":"req-123","publishStatus":"BROKER_CONFIRMED",
 "businessStatus":"PROCESSING"}
```

Khi Billing commit hoàn tất, API mới báo `businessStatus=COMPLETED` dựa trên bằng chứng nghiệp vụ. Đây là **minh họa hợp đồng ứng dụng**, không phải endpoint RabbitMQ cung cấp sẵn. Nếu hệ thống dùng push notification/webhook hoặc event trả kết quả, cần cùng một `requestId/eventId` để correlation và xác thực bên nhận.

## 10. Nhận bằng chứng “consumer xử lý xong” đúng cách

Có nhiều lựa chọn, nhưng tất cả đều cần **consumer sở hữu nghiệp vụ tạo ra chứng cứ**; không có một publisher confirm nào làm thay việc đó.

### 10.1. Consumer cập nhật kho trạng thái nghiệp vụ

Ví dụ Billing xử lý `OrderPaidEvent`:

1. Đọc event và kiểm tra `eventId` chưa xử lý hoặc đã xử lý theo idempotency.
2. Thực hiện transaction tạo hóa đơn/cập nhật trạng thái.
3. Ghi `invoiceStatus=CREATED` hoặc một business result record trong cùng transaction DB.
4. Commit thành công.
5. Consumer gửi **ACK cho delivery** trên đúng channel.
6. API đọc trạng thái từ **kho dữ liệu nghiệp vụ**, không cần đọc metrics của broker để suy luận.

Nếu việc cập nhật trạng thái và hiệu ứng nghiệp vụ ở **hai database khác nhau**, cần thiết kế cơ chế reconciliation hoặc outbox/completion event; không giả định hai thao tác commit ở hai dịch vụ là một giao dịch nguyên tử.

### 10.2. Completion event

```mermaid
sequenceDiagram
    participant Orders as Orders service
    participant MQ as RabbitMQ
    participant Billing as Billing service
    participant DB as Billing DB
    Orders->>MQ: publish order.paid(eventId=evt-42)
    MQ-->>Orders: publisher confirm ACK
    MQ->>Billing: deliver order.paid(evt-42)
    Billing->>DB: Commit invoice + completion outbox
    DB-->>Billing: Commit OK
    Billing->>MQ: consumer basic.ack
    Billing->>MQ: publish invoice.created(causationId=evt-42)
    MQ-->>Billing: publisher confirm ACK cho invoice.created
    MQ->>Orders: deliver invoice.created(evt-42)
    Orders->>Orders: Cập nhật businessStatus=COMPLETED
```

Sơ đồ này **đơn giản hóa** thứ tự chuyển completion event: nếu Billing dùng **transactional outbox**, event `invoice.created` có thể được một relay gửi **sau** khi handler đã commit và ACK input. Đừng xem nó là bảo đảm relay publish hoàn tất trước ACK input; mục tiêu là **intent tạo completion event đã được lưu bền vững cùng hóa đơn**, có thể gửi lại sau crash.

Completion event cần có:

- `eventId` riêng cho event kết quả, và **`causationId`** trỏ đến event/lệnh đầu vào.
- `requestId`/`orderId` hoặc business key để ghép đúng workflow.
- Kết quả nghiệp vụ `SUCCESS`/`FAILED` và version schema.
- Quyền publish/consume phù hợp, dữ liệu tối thiểu, không nhúng secret.
- Consumer nhận completion event phải **idempotent**, vì có thể nhận trùng sau retry.

### 10.3. Request–reply có correlation ID

RabbitMQ hỗ trợ mô hình request–reply ở cấp ứng dụng: requestor gửi message với `replyTo`/`correlationId`, responder xử lý rồi **publish một reply message**. Đây có thể phù hợp tác vụ ngắn cần phản hồi và có deadline:

```text
Requester publish command(correlationId=cmd-42, replyTo=reply.queue)
          |
          +--> Publisher confirm ACK: broker đã nhận command
          |
          +--> Responder xử lý/commit
          |
          +--> Responder publish reply(correlationId=cmd-42, result=OK)
          |
          +--> Requester nhận reply: biết kết quả do responder báo
```

**Reply là một message nghiệp vụ mới**, không phải consumer ACK. Cần timeout, xử lý duplicate/lost replies, tính sẵn sàng của reply queue hoặc **direct reply-to** tùy mục tiêu, và quy định rõ điều gì xảy ra nếu responder xử lý xong nhưng reply không đến requester.

Đừng biến mọi luồng bất đồng bộ thành RPC đồng bộ chỉ để biết kết quả ngay: có thể làm service coupling chặt, tăng latency và bỏ lợi ích queue khi downstream offline. Với tác vụ dài, dùng `202 Accepted` + trạng thái workflow thường dễ vận hành hơn.

### 10.4. Nhiều consumer group cùng cần thành công

Nếu `order.paid` đến cả Billing, Audit và Fulfillment, không có **một** consumer ACK nào đại diện cho kết quả của ba nhóm. Một workflow có thể lưu:

```text
eventId=evt-42
  brokerPublishStatus=BROKER_CONFIRMED
  billingStatus=COMPLETED
  auditStatus=COMPLETED
  fulfillmentStatus=PENDING

overallStatus=PENDING
```

Chỉ khi **tất cả nhóm bắt buộc** đã ghi kết quả đúng hợp đồng mới chuyển `overallStatus=COMPLETED`. Nếu một nhóm chưa sẵn sàng, theo dõi retry, message age và SLA của riêng nhóm đó, không suy luận từ publisher confirm.

## 11. Transactional outbox và inbox/idempotency: nối hai mốc tin cậy

**Publisher confirms** rất quan trọng nhưng **không tự đóng khoảng trống giữa database và RabbitMQ**. Ví dụ API đã commit đơn hàng trong DB rồi crash trước khi `basicPublish`; broker chưa nhận event dù transaction nghiệp vụ đã thành công.

**Transactional outbox** giải quyết khoảng trống bằng cách ghi **thay đổi nghiệp vụ + ý định phát event** trong **cùng DB transaction**:

```mermaid
sequenceDiagram
    participant API as Orders API
    participant DB as Orders DB
    participant R as Outbox relay
    participant MQ as RabbitMQ
    participant C as Consumer
    API->>DB: Transaction: update order + insert outbox(evt-42)
    DB-->>API: Commit OK
    API-->>API: Trả 202 / trạng thái ACCEPTED
    R->>DB: Lấy outbox PENDING
    R->>MQ: basic.publish(evt-42)
    MQ-->>R: Publisher confirm ACK
    R->>DB: Mark BROKER_CONFIRMED
    MQ->>C: basic.deliver(evt-42)
    C->>C: Process idempotently
    C->>MQ: Consumer basic.ack
```

### Hai cửa sổ lỗi phải chịu được

**Cửa sổ A — crash trước publish:** outbox record còn `PENDING`; relay sau restart tiếp tục gửi. Không mất ý định phát sự kiện đã commit.

**Cửa sổ B — crash sau broker ACK nhưng trước ghi confirmed vào DB:** broker **đã có message**, nhưng DB vẫn thấy record cần gửi. Relay có thể phát lại cùng `eventId` → consumer có thể nhận trùng. Outbox thường mang ngữ nghĩa **at-least-once**, nên **idempotent consumer** là một phần bắt buộc nếu nghiệp vụ không được lặp hiệu ứng.

### Ví dụ lưu dấu đã xử lý trong consumer

```sql
-- Minh họa PostgreSQL; các bảng/constraints là thiết kế ứng dụng.
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('billing', 'evt-42')
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Chỉ thực hiện nghiệp vụ nếu INSERT thật sự thêm một hàng.
-- Việc tạo hóa đơn và dấu đã xử lý phải cùng transaction.
-- Có unique constraint trên (consumer_group, event_id).

COMMIT;

-- Sau commit, consumer gửi basic.ack trên channel đang giữ delivery.
```

**Không chỉ lưu `eventId` trong RAM** để chống trùng: restart hoặc scale nhiều replica sẽ làm mất trạng thái. Dấu đã xử lý phải liên kết với **hiệu ứng nghiệp vụ thực sự**; nếu một transaction chỉ lưu dấu rồi crash trước khi tạo hóa đơn, event có thể bị coi nhầm là đã hoàn tất. Với side effect ra ngoài DB, cần idempotency key phía đích hoặc cơ chế điều phối/đối soát.

### Một số trạng thái outbox hữu ích

| Outbox state | Ý nghĩa | Hành động của relay |
| --- | --- | --- |
| `PENDING` | Ý định phát được commit, chưa xác nhận broker | Publish với eventId ổn định |
| `IN_FLIGHT` | Đã thử publish, đang chờ confirm | Chờ trong deadline có giới hạn |
| `BROKER_CONFIRMED` | Có publisher confirm ACK và routing outcome đạt hợp đồng | Không tự biến thành business completed |
| `ROUTING_FAILED` | Message bị return/không có tuyến mong đợi | Cảnh báo/sửa topology rồi phát lại có kiểm soát |
| `UNKNOWN` | Mất confirm, network timeout | Retry/đối soát idempotent |
| `FAILED_FINAL` | Lỗi dữ liệu hoặc hợp đồng không thể tự retry | Đưa vào quy trình xử lý lỗi có người chịu trách nhiệm |

Trong mô hình nhiều relay replicas, cần **lease/claim có thời hạn** để tránh hai worker đồng thời phát cùng record ngoài chủ đích. Nhưng ngay cả khi lease được triển khai đúng, vẫn không loại bỏ được cửa sổ ACK broker đến trước commit outbox; **deduplication ở consumer vẫn quan trọng**.

## 12. Failure matrix: đừng dùng một tín hiệu cho mọi kiểu lỗi

| Sự kiện | Publisher confirm | Consumer ACK | Kết quả nghiệp vụ | Phản ứng đúng |
| --- | --- | --- | --- | --- |
| Publish OK, consumer offline | ACK | Chưa có | Chưa xử lý | Chờ/backlog; theo dõi độ tuổi message |
| Publish OK, consumer xử lý thành công | ACK | ACK | Đã commit | Cập nhật business status bằng bằng chứng từ consumer |
| Publish OK, consumer xử lý lỗi tạm | ACK | NACK/requeue hoặc chưa ACK | Chưa hoàn tất | Retry có backoff và giới hạn |
| Publish OK, consumer lỗi vĩnh viễn | ACK | Reject/NACK không requeue theo policy | Thất bại | DLQ/quarantine + business failure status |
| Publish unroutable với mandatory | Có thể ACK | Không có | Không xử lý | Ghi return, sửa binding/AE và retry |
| Publisher nhận NACK | NACK | Có thể không có; trạng thái cần kiểm chứng | Không xác định từ NACK | Xử lý publish failure/retry theo event ID |
| Publisher timeout trước confirm | Unknown | Có thể đã ACK hoặc chưa nhận | Không rõ | Outbox replay + idempotency/đối soát |
| Consumer commit nhưng mất ACK | ACK | Unknown | **Đã commit** | Redelivery có thể tới, xử lý idempotent |
| Consumer ACK trước commit rồi crash | ACK | ACK | **Chưa commit** | Khó phục hồi chỉ bằng broker; sửa ACK placement |
| Queue bị xóa sau confirm | ACK trước đó | Có thể chưa ACK | Chưa xử lý | Điều tra queue deletion, khôi phục từ source of truth |

Khi gặp `PUBLISH_UNKNOWN`, **không tự hiển thị `BUSINESS_FAILED`**: có thể consumer đã thực thi rồi. Khi gặp `BROKER_CONFIRMED`, **không tự hiển thị `BUSINESS_COMPLETED`**: có thể không có consumer nào đang chạy.

## 13. Độ tin cậy còn phụ thuộc loại queue, replication và vòng đời message

Publisher confirms chỉ xác nhận việc publish theo những **đảm bảo mà queue/exchange thực tế cung cấp**. Vì vậy, khi đánh giá một quy trình quan trọng, cần xem cả topology:

### 13.1. Durable classic queue với persistent message

Ví dụ:

```java
channel.exchangeDeclare(
        "payments.events",
        com.rabbitmq.client.BuiltinExchangeType.DIRECT,
        true);
channel.queueDeclare("payments.audit", true, false, false, null);
channel.queueBind("payments.audit", "payments.events", "payment.captured");

channel.confirmSelect();
channel.basicPublish(
        "payments.events",
        "payment.captured",
        true,
        com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
        eventBody);
channel.waitForConfirmsOrDie(10_000);
```

Mã giả định `eventBody` đã được tạo và cấu hình broker/user hợp lệ. Durable exchange/queue và persistent message là những thành phần quan trọng nếu cần message sống qua restart, nhưng **không phải** một transaction end-to-end với service Audit. Broker confirm không bảo đảm queue sẽ không bao giờ bị xóa bởi operator, chính sách TTL hoặc lỗi ngoài mô hình chịu lỗi.

### 13.2. Quorum queue

Quorum queue sử dụng replication và một cơ chế đồng thuận; một publish được xác nhận theo bảo đảm của quorum queue khi đủ điều kiện về các member/quorum liên quan. Khi leader failover hoặc cluster thiếu quorum, confirm latency có thể tăng, publish có thể bị từ chối/không được xác nhận, và publisher phải xử lý timeout/unknown thay vì vội xem là nghiệp vụ thất bại.

```text
Publisher
   |
   | publish evt-42
   v
RabbitMQ cluster
   +-- Quorum queue leader
   +-- Follower member 1
   +-- Follower member 2
   |
   +-- publisher confirm theo semantics quorum
```

**Bản sao replicated không phải ba lần xử lý nghiệp vụ.** Quorum replication bảo vệ **dữ liệu queue** trước một số lỗi node; Billing consumer vẫn phải đọc delivery, thực hiện transaction và ACK. Nếu yêu cầu **quorum majority** không có, không thể giả định cùng mức bảo đảm như lúc cluster khỏe.

### 13.3. Message TTL, queue limit và dead-letter

Một message đã được broker confirm vẫn có thể:

- **Hết TTL** trước khi consumer lấy message.
- Bị loại hoặc dead-letter khi queue đạt giới hạn tải, tùy cấu hình.
- Bị consumer reject/nack và chuyển qua DLX, hoặc bị loại nếu không có đường dead-letter phù hợp.
- Bị xóa cùng queue khi queue bị xóa hoặc hết vòng đời.
- Nằm trong backlog lâu hơn SLA nghiệp vụ dù được publisher confirm ACK từ rất sớm.

Vì thế, nếu API cần bảo đảm “được xử lý trong 30 giây”, **publisher confirm không đủ**. Cần đo **time-to-processing**, latency đến business completion, retry rates, DLQ depth và tuổi message; đặt cảnh báo cho những tác vụ chưa hoàn tất dù publisher confirm đã nhận.

### 13.4. Publisher confirm và connection blocked

Khi RabbitMQ gặp **memory/disk alarm**, broker có thể block các publishing connections, khiến publish/confirm chậm hoặc ngừng tiến triển. Publisher cần:

1. Có timeout/giới hạn outstanding confirms.
2. Áp dụng backpressure, tránh tạo connection/channel vô hạn.
3. Giữ các event chưa xác nhận trong outbox/job store.
4. Không coi `connection.blocked` là consumer ACK hoặc business failure.
5. Theo dõi resource alarm và khôi phục sau khi broker sẵn sàng.

Tăng `waitForConfirmsOrDie` timeout rất lớn **không giải quyết được** vấn đề tải hoặc lưu lượng bất thường. Thiết kế sức chịu tải phải đi cùng thiết kế lỗi và shutdown.

## 14. Observability: hai dashboard và một trạng thái tổng

Hệ thống RabbitMQ production nên có **tín hiệu publisher**, **tín hiệu consumer** và **tín hiệu nghiệp vụ**, không gộp tất cả thành “message success”.

| Tầng | Metric/log | Trả lời câu hỏi |
| --- | --- | --- |
| Publisher | Publish attempts/s, confirm ACK/NACK, confirm latency p95/p99 | Broker có xử lý lần gửi không? |
| Publisher routing | `basic.return` count, unroutable routing keys, alternate route stats | Message có tuyến đi hợp lệ không? |
| Publisher reliability | Unconfirmed count, oldest outstanding age, `UNKNOWN`, outbox pending age | Message nào chưa biết kết quả gửi? |
| Broker/queue | Ready/unacked count, publish/deliver rates, queue type/leader/quorum | Message đang ở queue hay cluster bị sự cố? |
| Consumer | Consumer count, ACK/NACK/reject rates, handler errors, redelivery | Có delivery/ACK và lỗi xử lý không? |
| Retry/DLQ | Retry attempts, DLQ depth, oldest DLQ age | Có công việc bị kẹt/thất bại chưa xử lý? |
| Nghiệp vụ | Invoice created, payment settled, order fulfilled, failure rate | Hiệu ứng thực tế đã hoàn tất chưa? |
| Workflow | Time from accepted → broker confirmed → business completed | SLA end-to-end có đạt không? |

### Ví dụ log correlation

```text
INFO order-command-accepted requestId=req-42 eventId=evt-42 orderId=123
INFO publish-attempt eventId=evt-42 exchange=orders.events key=order.paid
INFO publish-confirm eventId=evt-42 result=ACK latencyMs=18
INFO consumer-delivery eventId=evt-42 queue=billing.jobs deliveryTag=11
INFO billing-transaction-committed eventId=evt-42 invoiceId=inv-123
INFO consumer-ack-requested eventId=evt-42 deliveryTag=11
INFO business-completed requestId=req-42 eventId=evt-42 invoiceId=inv-123
```

Các log là **minh họa**; trong thực tế, ACK frame của consumer không nhận thêm ACK-of-ACK từ broker để biến `consumer-ack-requested` thành một lời cam kết tuyệt đối. Nên chọn fields để correlation nhưng **không ghi payload nhạy cảm, thẻ thanh toán, token hoặc mật khẩu**. `deliveryTag` chỉ hữu ích khi có thêm channel/generation, vì số tag lặp qua các channel.

### Những dashboard dễ gây hiểu lầm

**“Confirm ACK đạt 100%”** không nói rằng business completion cũng là 100%. Nếu có 10.000 publish confirmed nhưng Billing chỉ hoàn tất 9.800, cần điều tra 200 tác vụ còn chờ/retry/thất bại ở chặng consumer.

**“Queue depth bằng 0”** không nói rằng tất cả nghiệp vụ đã thành công: message có thể đang `unacked`, đã hết TTL, được dead-letter, bị ACK quá sớm hoặc đã được consume mà handler không tạo side effect đúng.

**“Consumer ACK rate cao”** cũng không nói rằng nghiệp vụ đúng nếu code ACK trước transaction hoặc đánh dấu thành công không có validation. Kết quả cuối phải dựa trên **nguồn sự thật của domain**.

## 15. Runbook khi publisher đã confirm nhưng nghiệp vụ vẫn chưa hoàn tất

### Bước 1 — Xác nhận bằng chứng publish

Lấy `eventId`, exchange/routing key, thời điểm publish, sequence/CorrelationData, trạng thái **ACK/NACK/RETURN/UNKNOWN**, broker/vhost và deployment revision. Nếu message có `mandatory` return, kiểm tra routing trước khi tìm consumer.

### Bước 2 — Kiểm topology

Trong RabbitMQ Management UI hoặc CLI, kiểm tra **exchange type, queue đích, binding key, vhost và alternate exchange**. Đừng mặc định một confirm ACK chứng minh tất cả queue bắt buộc đều tồn tại.

Ví dụ CLI đọc-only với vhost `/orders`:

```bash
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_bindings -p /orders \
  source_name destination_name destination_kind routing_key arguments
rabbitmqctl list_queues -p /orders \
  name type consumers messages_ready messages_unacknowledged
```

Dấu `\` nối dòng theo shell POSIX; trong Windows PowerShell, đặt tham số từng lệnh trên một dòng. Tên trường phụ thuộc phiên bản RabbitMQ. Chỉ đọc metadata; **không purge/delete queue production** để kiểm thử.

### Bước 3 — Kiểm queue/consumer

- Queue có tồn tại không, queue type đúng không, có leader/quorum không?
- Consumer count có lớn hơn 0 không? Có **single active consumer** hoặc prefetch chạm giới hạn không?
- `messages_ready` đang tăng, `messages_unacknowledged` đang kẹt hay `deliver/ack` rates giảm?
- Có consumer cancel/channel shutdown, retry vô hạn hoặc listener container không khởi động không?
- DLQ có message liên quan `eventId` không? Có retention/TTL/length limit ảnh hưởng không?

Không gọi `basicGet()` trên queue đang chạy để “kiểm message xem có trong đó không”: thao tác đọc có thể lấy message thật khỏi queue và làm thay đổi luồng xử lý. Hãy dùng logs, metrics và công cụ quan sát được cấp quyền; nếu cần probe, phải có **queue/vhost test cô lập**.

### Bước 4 — Kiểm business transaction

Đối chiếu record theo `eventId` hoặc business key ở **database của consumer**: đã commit, đang retry, bị reject hay đã nằm ở DLQ? Nếu side effect ra hệ thống ngoài, kiểm tra idempotency key và trạng thái đích thay vì chỉ tìm RabbitMQ ACK.

### Bước 5 — Recovery có kiểm soát

| Nguyên nhân | Hướng xử lý |
| --- | --- |
| Thiếu binding/queue đích | Sửa topology theo owner, replay từ outbox/source of truth nếu message đã bị mất |
| Consumer offline | Khôi phục consumer/container, theo dõi backlog giảm |
| Downstream lỗi tạm | Retry với backoff và giới hạn, không requeue nóng |
| Poison message | Quarantine/DLQ + phân tích schema, không đổi confirm ACK cũ |
| Quorum/leader mất sẵn sàng | Phục hồi cluster; giữ publish unknown trong outbox, tránh xóa queue |
| ACK quá sớm trong consumer | Sửa thứ tự commit → ACK, khôi phục từ source of truth nếu cần |
| Confirm timeout rồi event trùng | Retry idempotent theo `eventId`, đối soát effects |
| Business completion event mất | Kiểm tra completion outbox/replay và trạng thái ở consumer |

### Bước 6 — Xác nhận kết quả sửa lỗi

Sự cố chỉ nên được coi hoàn tất khi **bằng chứng nghiệp vụ** đạt kỳ vọng: invoice thật tồn tại, giao dịch được ghi nhận, tồn kho cập nhật hoặc workflow chuyển `COMPLETED`. Một publisher confirm mới sau khi retry **vẫn chỉ là bằng chứng cấp broker**, không phải tiêu chí đóng incident nghiệp vụ.

## 16. Những sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| `basicPublish()` trả về nên trả API “hoàn tất nghiệp vụ” | Chỉ biết lệnh gửi không báo lỗi tức thời | Dùng `ACCEPTED`, confirm và business status riêng |
| Publisher confirm ACK nghĩa consumer đã ACK | Hai ACK khác channel, khác hướng và ý nghĩa | Ghi rõ tên `publisherConfirm` vs `consumerAck` |
| Confirm ACK nghĩa message nằm trên disk mãi mãi | Phụ thuộc loại queue/persistence/TTL/delete | Cấu hình durability/replication và retention theo SLO |
| Không có return nên mọi queue bắt buộc đều nhận | Một queue khớp cũng đủ tránh unroutable | Kiểm định topology/queue đích độc lập |
| Consumer ACK nghĩa nghiệp vụ chắc chắn đúng | Code có thể ACK sớm hoặc xử lý sai | ACK sau transaction; theo dõi business result |
| Dùng publish sequence làm delivery tag | Không chung channel hay semantics | Đúng API cho từng chặng |
| Timeout confirm là chắc chắn publish thất bại | Broker có thể nhận nhưng confirm bị mất | `UNKNOWN` + idempotent retry/reconcile |
| Nhận confirm NACK thì xoá outbox và báo đơn thất bại | NACK không đủ chứng cứ trạng thái domain | Lưu outcome, retry/cảnh báo hợp lý |
| Consumer commit xong nhưng mất ACK nên không sao | Redelivery có thể làm side effect lặp | Unique `eventId`, idempotent consumer |
| Dùng `autoAck=true` để khỏi gặp lỗi unknown tag | Có thể mất delivery khi handler crash | Manual ACK/ Spring AUTO đúng nghĩa nếu cần độ tin cậy |
| Retry từ Audit DLQ vào exchange gốc mà không xét Billing | Billing có thể nhận lại event đã xử lý | Retry tuyến riêng và idempotency |
| Chỉ đo queue depth hoặc confirm ACK | Không thấy pending effects/poison messages | Theo dõi end-to-end và business SLO |
| Trong Spring callback confirm cập nhật order thành PAID | Confirm chỉ thuộc broker | Consumer/business service cập nhật PAID khi commit |

## 17. Bài thực hành: tách broker confirm khỏi kết quả consumer

Thực hiện trong RabbitMQ **development/test**, vhost riêng và queue test không chứa dữ liệu nghiệp vụ. Không xóa queue production, không tắt node/quorum thật và không giả lập lỗi bằng cách làm đầy disk dùng chung. Khi quan sát message bằng `basicGet` hoặc Management UI, hiểu rằng độ sâu queue có thể thay đổi nhanh; dùng **`eventId` riêng cho mỗi lần thử**.

### Bài 1 — Broker ACK khi chưa có consumer

1. Tạo direct exchange `lab.orders` durable và queue `lab.billing` durable, bind `order.paid`.
2. Đảm bảo không có consumer nào đang chạy trên `lab.billing`.
3. Bật `confirmSelect()`, publish **một persistent message** với `eventId=lab-001`.
4. Chờ `waitForConfirmsOrDie` hoặc xác nhận callback ACK.
5. Quan sát `messages_ready` trong queue; ghi rõ **không có consumer ACK** hay business transaction ở thời điểm này.
6. Khởi chạy consumer sau đó, xử lý rồi manual ACK delivery trên consuming channel.

**Kết quả cần giải thích:** publisher confirm ACK có thể thành công **trước khi bất kỳ consumer nào chạy**. Đó là bằng chứng xác nhận cấp broker, không phải hoàn thành hóa đơn.

### Bài 2 — Consumer chạy lỗi sau khi publish đã confirm

1. Giữ topology test ở bài 1.
2. Publish một event mới và chờ publisher confirm ACK.
3. Trong consumer, cố ý mô phỏng lỗi downstream **trước khi commit nghiệp vụ**.
4. Áp dụng retry/backoff hoặc dead-letter policy dành riêng cho queue test.
5. Ghi nhận publisher confirm không biến thành NACK khi consumer xử lý lỗi.
6. Sau khi sửa handler, cho consumer xử lý thành công và ACK; cập nhật business status.

**Kết quả cần giải thích:** consumer failure là sự kiện ở **chặng sau**; publisher confirm không phải hợp đồng end-to-end business success.

### Bài 3 — ACK publish dù message unroutable

1. Tạo exchange `lab.unroutable` kiểu direct nhưng không có binding khớp `missing.key`.
2. Publish với `mandatory=true` và bật publisher confirms.
3. Ghi nhận **`basic.return`** nếu message không route được, và confirm theo trường hợp broker xử lý.
4. So sánh với `mandatory=false` ở cùng topology.
5. Tạo binding mới và publish lại trên môi trường test để xác nhận queue đích nhận được.

**Kết quả cần giải thích:** confirm ACK không tự đảm bảo có queue đích; returns giải quyết câu hỏi routing nhưng vẫn không thể chứng minh consumer processing.

### Bài 4 — Thiếu một trong hai queue bắt buộc

1. Tạo `lab.billing` và `lab.audit`, cùng bind `order.paid` với exchange test.
2. Gỡ binding tới Audit **trong vhost test**.
3. Publish `order.paid` với mandatory returns + confirms.
4. Kiểm tra Billing vẫn nhận event, nhưng Audit không nhận.
5. Quan sát vì message vẫn có queue đích nên **không nhất thiết có return**.
6. Bổ sung một ca kiểm định topology: expected queues `{billing, audit}`, actual `{billing}` → **FAIL**.

**Kết quả cần giải thích:** publisher confirm và mandatory returns không thay thế routing matrix khi nhiều nhóm nghiệp vụ phải nhận cùng event.

### Bài 5 — Commit DB rồi mất consumer ACK

1. Tạo event `evt-42` với một bản ghi xử lý trong DB test.
2. Consumer nhận message, commit một nghiệp vụ có idempotency.
3. Trước khi gửi ACK, đóng consuming channel để mô phỏng mất kết nối.
4. Consumer mới nhận redelivery nếu queue còn và broker đưa message trở lại.
5. Dựa vào `(consumerGroup, eventId)` để nhận ra nghiệp vụ đã commit, không làm lại side effect; ACK delivery **trên channel mới với tag mới**.
6. Quan sát publisher confirm của lần publish ban đầu **vẫn là ACK**, không có thay đổi.

**Kết quả cần giải thích:** xử lý trùng ở consumer xuất phát từ ACK delivery không chắc chắn, độc lập với publisher confirms.

### Bài 6 — Mất publisher confirm rồi retry

1. Lưu một event trong outbox test với `eventId` ổn định.
2. Bắt đầu publish, mô phỏng mất connection khi chưa nhận confirm (trên broker test cô lập).
3. Đánh dấu outbox record `UNKNOWN` thay vì khẳng định `FAILED`.
4. Replay cùng `eventId` sau reconnect.
5. Kiểm tra consumer idempotency để không tạo hai hiệu ứng nghiệp vụ nếu broker đã nhận lần gửi đầu.
6. Đối chiếu log publish attempts, queue deliveries và business result.

**Kết quả cần giải thích:** mất confirm có thể gây **publish trùng** khi retry; confirms giúp phát hiện trạng thái, nhưng không tạo exactly-once xuyên DB/RabbitMQ.

### Bài 7 — Spring AMQP: so hai callback

1. Tạo Spring Boot test app với `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`.
2. Publish một `OrderPaidEvent` với `CorrelationData(eventId)`.
3. Trong `whenComplete`, chỉ ghi `BROKER_CONFIRMED`; **không tạo hóa đơn** tại callback này.
4. Tạm dừng `@RabbitListener`; xác minh publisher vẫn có thể nhận confirm khi queue sẵn sàng.
5. Bật listener, cho `BillingService.generateInvoiceOnce` commit rồi để container ở `AUTO` ACK.
6. Kiểm tra trạng thái hóa đơn được ghi riêng và không có thao tác double ACK.

**Kết quả cần giải thích:** `CorrelationData` thuộc publisher; `@RabbitListener` và database của Billing thuộc chặng xử lý nghiệp vụ.

### Bài 8 — Hai consumer group hoàn thành khác thời điểm

1. Bind cùng một event vào hai queue Billing và Audit.
2. Cho Billing xử lý ngay, Audit xử lý trễ có kiểm soát.
3. Nhận publisher confirm ACK.
4. Khi Billing đã commit và ACK, ghi `billingStatus=COMPLETED`, `auditStatus=PENDING`.
5. Chỉ cập nhật `overallStatus=COMPLETED` sau khi Audit hoàn tất và cung cấp bằng chứng.

**Kết quả cần giải thích:** broker đã xác nhận publish tới topology không có nghĩa hai nhóm consumer đã xong; workflow cần định nghĩa **điều kiện hoàn tất riêng**.

## 18. Câu hỏi ôn tập và tư duy hệ thống

1. **Publisher confirm ACK khác consumer `basic.ack` ở đâu?** Ai gửi chúng, trên channel nào và chúng xác nhận điều gì?
2. `basicPublish()` trả về thành công có tương đương với publisher confirm ACK không? Vì sao?
3. Một persistent message được route vào durable queue và nhận publisher confirm ACK. **Consumer đang offline**. API có nên báo `INVOICE_CREATED` không?
4. Vì sao message được publisher confirm ACK vẫn có thể hết TTL hoặc bị chuyển vào DLQ sau đó?
5. Publisher bật `mandatory=true`, nhận **confirm ACK nhưng có `basic.return`**. Đã đáp ứng yêu cầu “message phải tới Billing” chưa?
6. Một event phải tới cả Billing và Audit nhưng chỉ Billing được bind. Vì sao `mandatory=true` không đảm bảo phát hiện thiếu Audit?
7. Consumer dùng Spring `AcknowledgeMode.AUTO`; có nên gọi `channel.basicAck` thủ công trong listener không?
8. Consumer đã commit invoice DB nhưng mất channel trước ACK. Điều gì có thể xảy ra khi consumer mới khởi động?
9. Publisher mất connection trước khi nhận confirm. Có thể kết luận broker chưa nhận message không? Cách retry nào hạn chế tác hại?
10. `CorrelationData.getFuture()` hoàn tất với confirm ACK có cho phép cập nhật trạng thái thanh toán đã hoàn thành không?
11. Completion event khác publisher confirm như thế nào? Completion event cần thông tin correlation gì?
12. Khi một event có ba consumer group, cần điều kiện gì để workflow báo `COMPLETED`?
13. Transactional outbox giải quyết cửa sổ lỗi nào và vì sao vẫn cần idempotent consumer?
14. Vì sao `messages_ready=0` không phải bằng chứng chắc chắn rằng mọi message đã được xử lý đúng nghiệp vụ?
15. Nếu một quorum queue thiếu quorum, publisher confirm timeout có đồng nghĩa business consumer thất bại không?

**Gợi ý trả lời:** (1) confirm do broker gửi tới publisher, ACK delivery do consumer gửi tới broker; (2) không; (3) không; (4) confirm không thay thế retention/processing; (5) chưa; (6) vẫn có ít nhất một queue route; (7) không nếu container AUTO; (8) redelivery và cần idempotency; (9) không, dùng `UNKNOWN`/outbox; (10) không; (11) result event do consumer sở hữu và có causation/correlation ID; (12) kết quả của mọi nhóm bắt buộc; (13) DB + ý định publish, vẫn có cửa sổ broker ACK trước outbox commit; (14) consumer nhanh, unacked, TTL, DLQ hoặc ACK sớm; (15) không, phải phân biệt confirm và kết quả nghiệp vụ.

## 19. Checklist trước khi sử dụng publisher confirms để đưa ra cam kết nghiệp vụ

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đã phân biệt `ACCEPTED`, `BROKER_CONFIRMED` và `BUSINESS_COMPLETED`? | Có trạng thái/hợp đồng API riêng |
| Publisher thực sự bật confirms trên channel dùng gửi? | Có, theo dõi ACK/NACK và timeout |
| Có `mandatory`/returned-message handling khi cần routing? | Có, không coi ACK là bằng chứng mọi queue bắt buộc |
| Exchange, bindings, vhost và queue đích được kiểm tra? | Có routing contract test và owner |
| Queue type/durability/replication phù hợp yêu cầu? | Có, không tin rằng confirms tự tạo persistence |
| Có giới hạn số in-flight và khả năng backpressure? | Có, giám sát confirm latency, blocked state |
| Có phân loại `NACK`, `RETURN`, `UNKNOWN` riêng? | Có, không gộp thành lỗi nghiệp vụ |
| Có outbox/job store cho event không được phép mất? | Có commit bền vững và replay |
| Consumer ACK đúng **sau** xử lý/commit? | Có, hoặc cơ chế durable handoff đã được thiết kế |
| Consumer idempotent xuyên redelivery và publish retry? | Có, dựa trên event ID/business key |
| Có retry/DLQ và xử lý lỗi vĩnh viễn? | Có, không requeue nóng vô hạn |
| Có bằng chứng business completion? | DB trạng thái, completion event hoặc reply có correlation |
| Nhiều consumer group có tiêu chí hoàn tất riêng? | Có, không dùng một publisher confirm đại diện tất cả |
| Có dashboard publisher + consumer + business metrics? | Có, quan sát SLO end-to-end |
| Đã thử timeout confirm, consumer offline, mất ACK, thiếu binding? | Có trên broker/vhost test cô lập |
| API/webhook không báo hoàn tất quá sớm? | Có, trả `202 Accepted`/pending khi mới nhận việc |

## 20. Tổng kết

**Publisher confirm ACK** cho biết RabbitMQ **đã xác nhận việc xử lý một lần publish theo bảo đảm của broker và các queue đích thực tế**. Nó không xác nhận consumer đã nhận, không xác nhận nghiệp vụ đã commit và không tự bảo đảm mọi queue nghiệp vụ kỳ vọng đều được định tuyến. **Consumer acknowledgement** là tín hiệu khác do consumer gửi cho broker để giải quyết một delivery; ACK delivery chỉ có ý nghĩa nghiệp vụ nếu ứng dụng đặt nó **sau khi xử lý bền vững, đúng hợp đồng**.

Vì vậy, khi thiết kế RabbitMQ bằng Java client hoặc Spring AMQP, hãy giữ **ba mốc riêng**: **(1) accepted vào nguồn bền vững/outbox, (2) broker-confirmed và routing phù hợp, (3) business-completed theo bằng chứng của consumer**. Kết hợp publisher confirms/returns, durable hoặc quorum queue phù hợp, manual ACK/Spring listener ACK, retry/dead-letter, idempotency và completion event/trạng thái workflow. Đây là cách tránh báo “thành công” quá sớm, xử lý message bị trùng và đưa ra cam kết end-to-end thực sự có thể kiểm chứng.

### Tài liệu tham khảo

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): định nghĩa hai loại ACK, confirm sequence, các trường hợp lưu bền vững.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, unroutable messages, publisher confirms và chặng publish.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): lỗi kết nối, delivery/retry và cơ chế tin cậy.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): cơ chế replication, quorum và message durability.
- [RabbitMQ – Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message/queue TTL sau khi message được broker nhận.
- [RabbitMQ – Publisher Confirms Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): cách bật và theo dõi confirms trong Java client.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, returns, callback và publishing template.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container và ACK modes.
