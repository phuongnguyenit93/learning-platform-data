# Bật confirm mode và theo dõi số thứ tự publish

Một publisher Java gửi liên tục 10.000 sự kiện lên RabbitMQ. Lệnh `basicPublish(...)` không ném exception, nhưng đúng lúc broker chịu tải cao, connection bị ngắt. **Sự kiện nào đã được RabbitMQ tiếp nhận, sự kiện nào phải gửi lại, và làm thế nào ghép một ACK/NACK với lần publish tương ứng?** Đáp án là **publisher confirms** và **publish sequence number** — nhưng chúng chỉ đáng tin khi được dùng đúng phạm vi **channel**, xử lý được **`multiple`**, mất kết nối và kết quả không chắc chắn.

Bài thuộc chương **Xác nhận xuất bản** trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Sau khi hiểu publisher gửi vào exchange, exchange route qua binding tới queue, và consumer nhận/ack, chúng ta đi sâu vào cách **bật confirm mode, đọc số thứ tự publish, theo dõi outstanding publishes và xử lý kết quả** với RabbitMQ Java Client và Spring AMQP. Bài cũng kết nối với `mandatory`/returns, durable/quorum queues, retry, dead-letter, idempotency, bảo mật và giám sát broker.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `basicPublish()` trả về **không** phải xác nhận broker đã nhận.
2. Bật confirm mode bằng `Channel.confirmSelect()` **trước khi publish**.
3. Sử dụng `getNextPublishSeqNo()` để liên kết **sequence number → eventId / publish attempt**.
4. Giải thích `deliveryTag` và `multiple` trong **publisher confirm ACK/NACK**.
5. Theo dõi `outstanding` bằng map thread-safe và xử lý confirm **đơn** hoặc **gộp**.
6. Phân biệt confirm ACK, NACK, timeout, mất channel, publisher return và consumer acknowledgement.
7. Chọn chiến lược confirm **từng message**, **theo batch** hay **bất đồng bộ**.
8. Viết producer Java/Spring AMQP có cấu trúc để quan sát và xử lý lỗi, không làm mất khả năng retry an toàn.

## 2. Bốn mốc của một lần publish

Một sự kiện có thể đi qua nhiều giai đoạn khác nhau:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    P->>B: basic.publish(exchange, routingKey, properties, body)
    Note over P: basicPublish() có thể trả về<br/>mà chưa có confirm
    B->>Q: Exchange route và broker xử lý publish
    B-->>P: Publisher confirm basic.ack (nếu đã bật)
    Q->>C: basic.deliver
    C->>C: Xử lý nghiệp vụ
    C->>B: Consumer basic.ack
~~~

| Giai đoạn | Ai quan sát? | Bằng chứng phù hợp | Chưa chứng minh điều gì? |
| --- | --- | --- | --- |
| `basicPublish` trả về | Java/Spring client | Lệnh client không lỗi đồng bộ | Broker đã nhận và xác nhận |
| Broker **publisher confirm ACK** | Publisher | Confirm listener, wait method hoặc Spring `CorrelationData` | Consumer xử lý; queue nghiệp vụ mong muốn đã nhận |
| Message route vào một queue | Broker/queue | Binding/topology, publisher returns, queue metrics, thử nghiệm | Consumer commit DB |
| Consumer xử lý và ACK | Consumer/broker | Transaction nghiệp vụ, consumer acknowledgement | Không bao giờ có duplicate nếu thiếu idempotency |

**Publisher confirm không phải consumer ACK.** Confirm là tín hiệu **broker → publisher** về một lần publish; consumer acknowledgement là **consumer → broker** về một delivery.

Trong thực tế, delivery, ACK của consumer và confirm của publisher không cần xuất hiện theo thứ tự trong sơ đồ trên. Sơ đồ chỉ minh họa các giai đoạn logic.

## 3. Confirm mode được bật ở đâu?

RabbitMQ Java Client cung cấp:

~~~java
channel.confirmSelect();
~~~

Lệnh này bật **publisher confirm mode trên một AMQP channel**. Nó không bật toàn cục cho mọi connection hoặc vhost. Nếu publisher mở **hai channel**, mỗi channel muốn sử dụng confirms phải thiết lập mode phù hợp.

~~~mermaid
flowchart TB
    P["Publisher process"] --> CONN["AMQP Connection"]
    CONN --> A["Channel A<br/>confirmSelect()"]
    CONN --> B["Channel B<br/>chưa bật confirms"]
    A --> PA["Publish seq: 1, 2, 3, ...<br/>Nhận publisher ACK/NACK"]
    B --> PB["Không có publisher confirms<br/>cho các publish thông thường"]
~~~

### Thứ tự thiết lập đúng

1. Mở connection và tạo publishing channel.
2. **Bật `channel.confirmSelect()`**.
3. Nếu dùng bất đồng bộ, **đăng ký confirm listener trước khi gửi message**.
4. Ngay trước mỗi `basicPublish`, lấy `channel.getNextPublishSeqNo()`.
5. Ghi quan hệ `sequence → publish attempt` vào cấu trúc theo dõi.
6. Publish, sau đó theo dõi ACK/NACK/timeout theo chiến lược đã chọn.

**Đừng bật confirm mode sau khi đã gửi một loạt message** rồi hy vọng broker sẽ báo kết quả quá khứ. Hãy chuẩn bị confirm mode trước lần publish đầu tiên cần theo dõi.

### Không trộn với AMQP transactions

AMQP channel có chế độ transaction `txSelect` và chế độ publisher confirms, nhưng hai cơ chế phục vụ cách vận hành khác nhau và **không nên kết hợp trên cùng channel**. Nếu cần bảo đảm nhất quán giữa database nghiệp vụ và RabbitMQ, `transactional outbox` thường là hướng thiết kế đáng cân nhắc hơn kỳ vọng một transaction RabbitMQ tự bao phủ database bên ngoài.

## 4. Publish sequence number là gì?

Khi channel đang ở confirm mode, mỗi lần publish có một **số thứ tự tăng theo publishing channel**. Java Client cho phép đọc **số sẽ được dùng cho lần publish tiếp theo**:

~~~java
long sequence = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, properties, body);
~~~

**Quan trọng:** `getNextPublishSeqNo()` trả về số dự kiến cho **lệnh publish kế tiếp trên channel đó**, không phải ID nghiệp vụ của message và không phải một receipt trả về từ broker. Muốn dùng đúng, phải lấy số và publish **theo cùng luồng có thứ tự**, không để thread khác chen một lệnh publish vào giữa trên channel đó.

### Ví dụ

~~~text
Channel A đã confirmSelect()

getNextPublishSeqNo() -> 1
basicPublish(eventId=E-100)

getNextPublishSeqNo() -> 2
basicPublish(eventId=E-101)

getNextPublishSeqNo() -> 3
basicPublish(eventId=E-102)

outstanding:
  1 -> E-100
  2 -> E-101
  3 -> E-102
~~~

| Trường | Phạm vi | Ai tạo? | Dùng để làm gì? |
| --- | --- | --- | --- |
| **Publish sequence number** | **Publishing channel** đang bật confirms | Cơ chế confirm của client/channel | Ghép confirm từ broker với lần publish |
| **Confirm `deliveryTag`** | **Publishing channel** | Broker trả qua `basic.ack/basic.nack` | Tham chiếu publish sequence number |
| **Consumer `deliveryTag`** | **Consuming channel** | Broker gán khi giao delivery | Consumer `basicAck/basicNack` |
| **AMQP `messageId`** | Message properties | Ứng dụng publisher (nếu có) | Truy vết message |
| **`eventId`** | Hợp đồng nghiệp vụ | Ứng dụng nghiệp vụ | Giữ cùng ID qua retry, chống duplicate |
| **Spring `CorrelationData.id`** | Lần publish qua Spring | Ứng dụng/Spring client | Ghép kết quả confirm/return của `RabbitTemplate` |

### Những giới hạn không được bỏ qua

- **Mỗi channel có bộ số riêng**; Channel A có sequence 1 và Channel B cũng có sequence 1 là bình thường.
- Khi tạo channel mới sau reconnect/recovery, **không coi số mới là phần tiếp theo của channel cũ**.
- **Không** dùng sequence number làm idempotency key trong database hoặc eventId ổn định.
- Không tự tăng bộ đếm để “đoán” số mà RabbitMQ Client sẽ dùng; dùng `getNextPublishSeqNo()` trên channel cần gửi.
- Một confirm có thể tham chiếu **nhiều** publish qua `multiple=true`; không phải mỗi message chắc chắn có một callback riêng.

## 5. ACK/NACK và tham số `multiple` của publisher confirms

Khi broker trả publisher confirm, callback Java Client nhận hai trường cốt lõi:

~~~java
// Publisher confirm callback:
(long deliveryTag, boolean multiple) -> {
    // deliveryTag biểu diễn publish sequence number (hoặc mốc)
}
~~~

**Ở đây `deliveryTag` là số của phía publisher confirm**, không phải delivery tag mà consumer dùng để ack queue.

- Nếu **`multiple=false`**, ACK/NACK áp dụng cho publish có **sequence number đúng bằng `deliveryTag`**.
- Nếu **`multiple=true`**, ACK/NACK áp dụng cho **mọi publish chưa được xác nhận có sequence number nhỏ hơn hoặc bằng `deliveryTag`** trên channel đó.

### Ma trận giả định

Tại thời điểm bắt đầu, map outstanding chứa `1→E1, 2→E2, 3→E3, 4→E4, 5→E5`. Các trường hợp dưới đây **độc lập**:

| Confirm broker gửi | Các sequence đã được xác nhận | Outstanding còn lại |
| --- | --- | --- |
| ACK `deliveryTag=3, multiple=false` | 3 | 1, 2, 4, 5 |
| ACK `deliveryTag=3, multiple=true` | **1, 2, 3** | 4, 5 |
| NACK `deliveryTag=4, multiple=false` | 4 bị NACK | 1, 2, 3, 5 |
| NACK `deliveryTag=4, multiple=true` | **1, 2, 3, 4** bị NACK | 5 |
| ACK `deliveryTag=5, multiple=true` | **1, 2, 3, 4, 5** | Không còn |

~~~mermaid
flowchart LR
    M1["1 → E1"] --> ACK["Confirm ACK tag=3<br/>multiple=true"]
    M2["2 → E2"] --> ACK
    M3["3 → E3"] --> ACK
    M4["4 → E4"] --> WAIT["Vẫn chờ confirm"]
    M5["5 → E5"] --> WAIT
~~~

**Lỗi phổ biến:** chỉ gọi `outstanding.remove(deliveryTag)` cho mọi callback. Nếu `multiple=true`, cách đó để sót các sequence thấp hơn, khiến map tăng vô hạn và các sự kiện bị đánh dấu `PENDING` dù broker đã xác nhận.

### Thứ tự ACK không được dùng làm thứ tự xử lý nghiệp vụ

Publisher confirms có thể đến dưới dạng các ACK riêng hoặc ACK gộp; thứ tự confirm cũng có thể khác thứ tự publish khi độ trễ xử lý queue khác nhau. Không suy diễn `ACK seq=5` với `multiple=false` là `seq=1..4` đều đã ACK.

## 6. Ba cách chờ confirms: từng message, theo batch, bất đồng bộ

| Cách dùng | Ý tưởng | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Chờ từng message** | Publish một message rồi `waitForConfirmsOrDie(timeout)` | Dễ hiểu, dễ demo | Chờ round-trip thường làm giảm throughput |
| **Chờ theo batch** | Publish một nhóm rồi đợi xác nhận cả nhóm | Ít lần chờ, cân bằng đơn giản | Khó xác định chính xác message nào thất bại nếu chỉ nhận kết quả tổng hợp |
| **Asynchronous confirms** | Gửi liên tục và xử lý ACK/NACK bằng callback, ghép với sequence map | Throughput tốt hơn, quản lý từng publish | Cần outstanding map, timeout, shutdown, outbox và concurrency đúng |

### Khi nào chọn cách nào?

- **Lab hoặc cấu hình một vài message:** chờ từng message là đủ.
- **Bulk import nhỏ, tốc độ vừa:** xác nhận theo batch có thể hợp lý.
- **Service phát nhiều sự kiện liên tục:** async confirms thường thực tế hơn, nhưng phải quản lý tài nguyên outstanding và giới hạn số publish đang chờ ACK.

Không đồng nhất việc “gửi nhanh” với “được bảo đảm hơn”. Cả ba phương án đều cần phân biệt ACK, NACK và **không nhận confirm do lỗi kết nối/timeout**.

## 7. Java Client: ví dụ đầy đủ bật confirm mode và lấy sequence

Ví dụ sau dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) với Java 11+. Giả sử broker chạy ở `localhost:5672`, vhost `confirm-lab` đã tồn tại và người dùng có quyền declare/publish vào tài nguyên thử nghiệm.

Chương trình khai báo **direct exchange** và **durable queue**, tạo binding để message có queue đích, rồi gửi 3 message persistent và chờ confirms **theo batch**:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class BatchConfirmDemo {
    private static final String EXCHANGE = "lab.orders.events";
    private static final String QUEUE = "lab.orders.created.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("confirm-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Phải bật confirm mode TRƯỚC khi gửi.
            channel.confirmSelect();

            for (int i = 1; i <= 3; i++) {
                String eventId = "evt-confirm-" + i;
                long sequence = channel.getNextPublishSeqNo();

                String json = "{\"eventId\":\"" + eventId
                    + "\",\"eventType\":\"order.created\"}";
                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();

                System.out.printf(
                    "CLIENT publish seq=%d eventId=%s%n",
                    sequence, eventId);

                channel.basicPublish(
                    EXCHANGE, "order.created", true, props,
                    json.getBytes(StandardCharsets.UTF_8));
            }

            // Đợi broker xác nhận các publish còn pending trong batch.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("BROKER confirmed all 3 publish attempts");
        }
    }
}
~~~

### Diễn giải kết quả

- Các `seq` in ra là **số thứ tự publish sắp dùng trên publishing channel**.
- `basicPublish` trả về **trước** khi có bằng chứng confirm cho lần publish.
- `waitForConfirmsOrDie(5_000)` chỉ thành công khi các confirm cần chờ được xử lý mà không có NACK. Nếu timeout, không kết luận message chắc chắn mất.
- Publisher confirm **không** xác nhận consumer đã đọc/ack.
- `mandatory=true` yêu cầu cơ chế trả lại message không route được; ví dụ này có binding hợp lệ. Một publisher production còn phải **xử lý returns** chứ không chỉ đợi confirm.

Nếu publisher dùng `deliveryMode=2` và queue `durable=true`, mức lưu bền vẫn phụ thuộc loại queue, broker storage/replication và việc broker đã confirm. Không xem confirm là bảo hiểm trước việc xóa volume hoặc mọi sự cố cluster.

## 8. Java Client: async confirms với outstanding map

Đây là nội dung quan trọng nhất của bài. Khi gửi nhiều message **mà không chặn để đợi từng ACK**, ứng dụng cần nhớ:

~~~text
publish sequence number  ->  publish attempt / eventId
1                        ->  evt-confirm-101
2                        ->  evt-confirm-102
3                        ->  evt-confirm-103
...
~~~

Broker phản hồi theo **deliveryTag + multiple**, publisher truy ra những eventId được xác nhận để chuyển trạng thái tương ứng.

### Cấu trúc dữ liệu

Java cung cấp `ConcurrentSkipListMap<Long, String>`: vừa **thread-safe** cho callback và publishing thread, vừa có thể lấy **một khoảng key ≤ deliveryTag** bằng `headMap(tag, true)`.

~~~java
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

ConcurrentNavigableMap<Long, String> outstanding =
    new ConcurrentSkipListMap<>();
~~~

**Không dùng `HashMap` thuần** khi publishing thread và confirm callbacks có thể truy cập cùng lúc, trừ khi bạn có cơ chế đồng bộ đúng.

### Ví dụ runnable với callbacks

Chương trình dưới đây gửi ba message bằng **một publishing thread** trên **một channel**, lắng nghe ACK/NACK và publisher returns. Một message cố tình không khớp binding để chứng minh **return khác confirm ACK**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class AsyncConfirmDemo {
    private static final String EXCHANGE = "lab.orders.events";
    private static final String QUEUE = "lab.orders.created.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("confirm-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Lưu các publish còn chờ confirm trên CHÍNH channel này.
            ConcurrentNavigableMap<Long, String> outstanding =
                new ConcurrentSkipListMap<>();
            CountDownLatch confirmations = new CountDownLatch(3);

            channel.confirmSelect();
            channel.addConfirmListener(
                (deliveryTag, multiple) ->
                    settle(outstanding, confirmations,
                           deliveryTag, multiple, true),
                (deliveryTag, multiple) ->
                    settle(outstanding, confirmations,
                           deliveryTag, multiple, false)
            );

            // Publisher return khi mandatory message không thể route.
            channel.addReturnListener(returned -> {
                System.err.printf(
                    "RETURN messageId=%s key=%s reason=%s%n",
                    returned.getProperties().getMessageId(),
                    returned.getRoutingKey(),
                    returned.getReplyText()
                );
            });

            publish(channel, outstanding, "evt-101", "order.created");
            publish(channel, outstanding, "evt-102", "order.unknown");
            publish(channel, outstanding, "evt-103", "order.created");

            if (!confirmations.await(10, TimeUnit.SECONDS)) {
                System.err.println(
                    "CONFIRM TIMEOUT; remaining=" + outstanding);
                // Production: những publish thiếu confirm là UNKNOWN,
                // phải giữ dữ liệu nguồn để reconciliation/retry.
            } else {
                System.out.println("All 3 publishes got ACK or NACK");
            }
        }
    }

    private static void publish(
            Channel channel,
            ConcurrentNavigableMap<Long, String> outstanding,
            String eventId,
            String routingKey) throws Exception {
        // Chỉ một publishing thread dùng channel này.
        long sequence = channel.getNextPublishSeqNo();
        outstanding.put(sequence, eventId);

        String json = "{\"eventId\":\"" + eventId + "\"}";
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(eventId)
            .contentType("application/json")
            .deliveryMode(2)
            .headers(Map.of("eventId", eventId))
            .build();

        // Nếu lệnh ném lỗi, trạng thái publish có thể là UNKNOWN.
        // Không tùy tiện xóa event khỏi outbox của production.
        channel.basicPublish(
            EXCHANGE, routingKey, true, props,
            json.getBytes(StandardCharsets.UTF_8));
        System.out.printf("SENT seq=%d eventId=%s%n", sequence, eventId);
    }

    private static void settle(
            ConcurrentNavigableMap<Long, String> outstanding,
            CountDownLatch confirmations,
            long tag,
            boolean multiple,
            boolean ack) {
        if (multiple) {
            // Snapshot để tránh biến đổi view khi xóa entry.
            var entries = new ArrayList<>(
                outstanding.headMap(tag, true).entrySet());
            for (var entry : entries) {
                if (outstanding.remove(entry.getKey(), entry.getValue())) {
                    report(entry.getKey(), entry.getValue(), ack);
                    confirmations.countDown();
                }
            }
        } else {
            String eventId = outstanding.remove(tag);
            if (eventId != null) {
                report(tag, eventId, ack);
                confirmations.countDown();
            }
        }
    }

    private static void report(long seq, String eventId, boolean ack) {
        System.out.printf(
            "CONFIRM %s seq=%d eventId=%s%n",
            ack ? "ACK" : "NACK", seq, eventId);
        // Production: ghi trạng thái bền, không chỉ println.
    }
}
~~~

### Những điểm phải hiểu trước khi dùng

1. **`confirmSelect()` được gọi trước khi đăng ký/gửi** để channel có sequence cho publish.
2. `getNextPublishSeqNo()`, `outstanding.put(...)` và `basicPublish(...)` đều được gọi bởi **một publishing thread**, tránh thread khác chen vào làm sai mapping.
3. Callback xử lý `multiple=true` bằng các sequence **≤ deliveryTag**, không chỉ một tag.
4. `remove(key,value)` chỉ xóa khi entry hiện vẫn đúng, giúp hạn chế xử lý một entry bị thay đổi. Với một channel và sequence hợp lệ, mỗi publish chỉ nên settle một lần.
5. `CountDownLatch` chỉ dùng cho **lab có đúng ba publish**. Với service chạy liên tục, dùng outbox, timeout tracker, metric và cơ chế backpressure phù hợp.
6. `evt-102` không có binding `order.unknown` nên có thể nhận **publisher return** nhưng vẫn nhận **confirm ACK**. Handler return cần ghi trạng thái **unroutable** độc lập với ACK.
7. Nếu callback ACK/NACK không tới trước timeout hoặc connection đóng, map outstanding còn entry; trạng thái phải coi là **UNKNOWN**.
8. Chương trình chỉ ghi log. Để bảo đảm độ tin cậy production, phải **lưu kết quả confirm/return bền vững** và phục hồi được sau crash.

### Vì sao không gửi lại ngay trong confirm callback?

Confirm callback được Java Client thực thi trên đường xử lý callback. Republish trực tiếp từ callback — đặc biệt trên **cùng channel** — có thể gây phức tạp thread-safety và thứ tự. Khi NACK/timeout, nên **đánh dấu yêu cầu retry** rồi để một publish worker riêng (hoặc outbox relay) thực hiện với giới hạn, backoff và định danh nghiệp vụ ổn định.

## 9. Confirm riêng, confirm gộp và cách xử lý map chính xác

Giả sử ta có:

~~~text
Outstanding:
  10 → evt-A
  11 → evt-B
  12 → evt-C
  13 → evt-D
~~~

Broker gửi lần lượt:

~~~text
ACK(deliveryTag=11, multiple=true)
NACK(deliveryTag=13, multiple=false)
ACK(deliveryTag=12, multiple=false)
~~~

Diễn giải:

| Confirm | Xử lý | Outstanding sau |
| --- | --- | --- |
| `ACK(11,true)` | Chuyển `evt-A`, `evt-B` sang ACK | 12, 13 |
| `NACK(13,false)` | Chuyển `evt-D` sang NACK | 12 |
| `ACK(12,false)` | Chuyển `evt-C` sang ACK | Trống |

**Không tự xem NACK là lý do “xóa bỏ event khỏi nguồn dữ liệu”.** NACK là kết quả lần publish; nghiệp vụ có thể cần retry sau backoff hoặc chuyển sang xử lý vận hành, tùy mức nghiêm trọng và trạng thái không chắc chắn.

### Xử lý concurrent map có đủ chưa?

Chưa. Map thread-safe chỉ bảo vệ cấu trúc dữ liệu; **nó không làm `Channel` an toàn nếu nhiều thread cùng publish**. Chức năng publish, map sequence và lifecycle channel cần được quản lý nhất quán. Nếu cần nhiều luồng phát:

- Dùng một **publish owner/lane** cho từng channel, hoặc
- Thiết kế pool channel sao cho mỗi channel được một publisher sử dụng có trật tự, mỗi channel có **outstanding map riêng**.

Không dùng một map toàn cục chỉ keyed theo `long sequence` nếu nhiều channel cùng có `sequence=1`; cần tách theo **channel identity/epoch** hoặc sở hữu map riêng trên từng channel.

## 10. `mandatory` và publisher returns: confirm ACK chưa đủ cho routing

Một publisher gửi tới exchange hợp lệ nhưng routing key không khớp binding nào. Nếu `mandatory=false` và không có alternate exchange phù hợp, message có thể bị loại bỏ. Trong trường hợp ấy broker vẫn có thể gửi **publisher confirm ACK**.

~~~mermaid
flowchart TD
    P["Publisher: order.unknown"] --> E{"orders.events<br/>Direct exchange"}
    E -->|"Không có binding phù hợp"| U["Unroutable"]
    U --> M{"mandatory=true?"}
    M -->|"Có, không có AE route được"| R["basic.return về publisher"]
    M -->|"Không"| D["Có thể bị loại bỏ"]
    E -.->|"Publish vẫn có thể confirm ACK"| P
~~~

### Ma trận kết quả

| Tình huống | Confirm | Return khi `mandatory=true` | Kết luận |
| --- | --- | --- | --- |
| Key khớp queue đích | Thường ACK nếu broker xử lý thành công | Không return do unroutable | Broker xác nhận publish có route |
| Key không khớp, **không có AE** | Vẫn có thể ACK | Có `basic.return` khi không có queue đích | Không vào queue mong muốn |
| Key không khớp ở exchange chính nhưng **AE route được** sang fallback queue | Có thể ACK | Không return do unroutable | Vào queue dự phòng, không chắc queue nghiệp vụ |
| Publish vào exchange **không tồn tại** | Có thể bị lỗi channel `NOT_FOUND` | Không phải ca return bình thường | Lỗi topology hoặc vhost |

**Publisher return và confirm là hai tín hiệu riêng.** Với một message mandatory unroutable, RabbitMQ phát `basic.return` trước publisher confirm tương ứng. Tuy nhiên callback application có thể chạy bất đồng bộ. Cần theo dõi **cả hai**, đặc biệt khi ứng dụng quyết định kết quả API hay cập nhật outbox.

### Không có return không tự chứng minh đúng queue

Nếu một alternate exchange đã đưa message đến fallback queue, broker **đã route tới một queue** nên thường không return, nhưng consumer nghiệp vụ đích có thể chưa biết gì. Muốn chứng minh từng queue nghiệp vụ nhận đúng sự kiện, cần **topology test, queue metrics và xử lý của consumer**.

## 11. Timeout hoặc connection lost: trạng thái UNKNOWN

Một trong những lỗi khó nhất là **broker đã nhận message nhưng publisher không nhận được confirm**.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    participant Q as Durable Queue
    P->>B: Publish eventId=E1, seq=20
    B->>Q: Chấp nhận E1
    B--xP: Confirm ACK bị mất vì đứt connection
    Note over P: seq=20 chưa có confirm<br/>Trạng thái UNKNOWN
    P->>B: Retry E1 trên channel mới
    B->>Q: Có thể có thêm một bản E1
~~~

**Không nhận confirm trước timeout không chứng minh broker chưa tiếp nhận.** Và `basicPublish` ném lỗi sau khi một phần network operation xảy ra cũng không tự chứng minh broker không nhận. Đánh dấu **UNKNOWN**, giữ nguồn sự kiện và điều phối retry có kiểm soát.

### Sau reconnect, số thứ tự có còn liên tục?

Không dùng sequence number từ channel cũ để ghép confirm của channel mới. Chúng thuộc **hai phạm vi khác nhau**:

~~~text
Channel A:
  seq=18 → eventId=E1
  seq=19 → eventId=E2
  connection lost -> E1/E2 vẫn UNKNOWN nếu chưa có confirm

Channel B (mới):
  seq=1 → retry eventId=E1
  seq=2 → retry eventId=E2
~~~

Sequence mới có thể bắt đầu lại từ đầu. Một ứng dụng production cần thêm **channel generation/epoch**, hoặc đơn giản là tạo tracker mới **theo mỗi channel** và liên hệ mọi lần publish bằng **eventId bất biến**.

### Automatic recovery không phải publish recovery

Client có thể tự phục hồi connection/channel/topology theo hỗ trợ của RabbitMQ Java Client, nhưng **không tự đảm bảo phát lại an toàn tất cả các message publish dang dở**. Ứng dụng phải tự quản lý sự kiện chưa được xác nhận, backoff, retry và idempotency.

## 12. Outbox và idempotency: gắn sự kiện với nhiều publish attempts

Một sự kiện nghiệp vụ có thể có nhiều **lần thử publish**, nhưng phải giữ một **eventId nhất quán**:

~~~text
eventId=E1
  attempt=1, channel=A, sequence=20 -> UNKNOWN
  attempt=2, channel=B, sequence=1  -> CONFIRMED_ACK

Không kết luận attempt=1 chắc chắn thất bại.
Consumer có thể nhận hai bản E1; phải idempotent.
~~~

Mẫu **transactional outbox**:

1. Ghi thay đổi nghiệp vụ và **outbox record** cùng một transaction database.
2. Outbox worker đọc record `PENDING`, publish với `eventId` và `messageId` có quy ước.
3. Theo dõi publish sequence number **của attempt hiện tại**.
4. Nhận ACK, NACK, return hoặc timeout và lưu kết quả **bền vững**.
5. Chỉ đánh dấu trạng thái publish thành công theo hợp đồng sau khi hiểu cả **confirm và routing**; không đánh dấu vì `basicPublish` trả về.
6. Với NACK/UNKNOWN, retry có giới hạn, backoff và kiểm soát trùng lặp.
7. Consumer kiểm tra `eventId` trong transaction nghiệp vụ để tránh double side effect.

Ví dụ metadata:

~~~json
{
  "eventId": "evt-order-1001",
  "publishAttemptId": "attempt-2",
  "publishingChannelGeneration": "conn-3/ch-1",
  "publishSequence": 1,
  "exchange": "orders.events",
  "routingKey": "order.created",
  "result": "BROKER_CONFIRMED",
  "returnState": "NOT_RETURNED"
}
~~~

Đây là **schema minh họa của ứng dụng**, không phải cấu trúc RabbitMQ tự ghi cho publisher. `returnState=NOT_RETURNED` không tự chứng minh mọi consumer đã nhận hoặc xử lý.

## 13. Spring AMQP: `CorrelationData` thay cho tự quản sequence number

Trong Spring Boot, `RabbitTemplate` cùng Spring AMQP cung cấp cơ chế liên hệ publish với confirm bằng **`CorrelationData`**. Ứng dụng thường **không cần tự gọi `Channel.getNextPublishSeqNo()`** khi dùng publisher confirms qua template: Spring quản lý cơ chế bên dưới.

### Cấu hình tối thiểu

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: confirm-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Sử dụng biến môi trường hoặc secret manager; không hardcode thông tin xác thực trong repository.

| Cấu hình | Ý nghĩa |
| --- | --- |
| `publisher-confirm-type: correlated` | Bật publisher confirms có tương quan theo message/publish attempt trong Spring |
| `publisher-returns: true` | Cho phép ứng dụng xử lý publisher returns |
| `template.mandatory: true` | Yêu cầu broker trả message không route được đến queue |

### Publisher ví dụ: chờ confirm và kiểm tra return

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringConfirmPublisher {
    private final RabbitTemplate rabbitTemplate;

    public SpringConfirmPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendAndCheck(String eventId, String json)
            throws Exception {
        // CorrelationData.id: ID riêng của LẦN PUBLISH,
        // không phải publish sequence number hay consumer deliveryTag.
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
            "lab.orders.events",
            "order.created",
            json,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(eventId);
                p.setContentType("application/json");
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setHeader("eventId", eventId);
                return message;
            },
            attempt
        );

        // Minh họa đồng bộ; throughput cao nên xử lý bất đồng bộ.
        CorrelationData.Confirm confirm =
            attempt.getFuture().get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason());
        }

        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: " +
                attempt.getReturned().getReplyText());
        }

        System.out.println(
            "Broker confirmed publish attempt, no return observed");
        // Consumer xử lý nghiệp vụ là giai đoạn khác.
    }
}
~~~

`CorrelationData.getFuture()` và `getReturned()` có trong các phiên bản Spring AMQP hỗ trợ API tương ứng. Khi tích hợp với dự án đang dùng, cần đối chiếu phiên bản Spring Boot/Spring AMQP và chính sách callback của `RabbitTemplate`.

### Đặt ID theo đúng mục đích

- **`eventId`**: ổn định qua các retry của cùng sự kiện nghiệp vụ; dùng cho consumer idempotency.
- **`CorrelationData.id`**: nên duy nhất cho **mỗi publish attempt** để ghép confirm; có thể đổi khi retry.
- **Java Client `getNextPublishSeqNo()`**: số do channel quản lý, ứng dụng dùng khi trực tiếp làm việc với `Channel`.
- **Consumer delivery tag**: xuất hiện khi broker giao message cho consumer; không dùng ở publisher.

**Đừng tự khẳng định “Spring CorrelationData = publish sequence number”**. Spring dùng cơ chế confirm tương ứng phía dưới nhưng API `CorrelationData` là lớp trừu tượng để ứng dụng liên hệ kết quả.

### Xử lý callback tập trung

Với publisher hoạt động liên tục, có thể cấu hình `RabbitTemplate.ConfirmCallback` và `ReturnsCallback` tập trung, hoặc gắn continuation lên future của từng `CorrelationData`. Không để nhiều service tùy tiện gọi `setConfirmCallback` trên **cùng template** rồi ghi đè callback của nhau. Trong callback, tránh các thao tác blocking kéo dài và nên chuyển lưu trạng thái/retry sang workflow riêng.

## 14. Lab 1: in sequence number và xác nhận theo batch

**Môi trường:** RabbitMQ lab với vhost `confirm-lab` đã được tạo, user có quyền khai báo exchange/queue/binding; chạy **`BatchConfirmDemo`** ở mục 7.

### Bước 1 — Kiểm tra topology

Phải có:

| Tài nguyên | Thuộc tính |
| --- | --- |
| Exchange `lab.orders.events` | Direct, durable |
| Queue `lab.orders.created.q` | Durable |
| Binding | Key `order.created` từ exchange đến queue |

### Bước 2 — Chạy Java demo

Kỳ vọng console tương tự:

~~~text
CLIENT publish seq=1 eventId=evt-confirm-1
CLIENT publish seq=2 eventId=evt-confirm-2
CLIENT publish seq=3 eventId=evt-confirm-3
BROKER confirmed all 3 publish attempts
~~~

**Số sequence minh họa** nếu channel mới và chưa có lệnh publish nào khác trên channel đó. Không viết assertion cứng rằng sequence sẽ **luôn bắt đầu bằng 1 trong mọi đời channel**.

### Bước 3 — Quan sát queue

Nếu trước lab queue trống và chưa có consumer khác, có thể thấy ba message ready trong `lab.orders.created.q`. Nếu consumer đã chạy, ready có thể bằng 0 vì message được xử lý nhanh; hãy kiểm tra log consumer và delivered/acked metrics.

### Bước 4 — Lặp lại và phân biệt ID

Chạy demo thêm một lần:

- Mỗi lần tạo channel mới sẽ có phạm vi sequence mới.
- Các string `evt-confirm-1` v.v. trong demo được **sử dụng lại** nếu chạy lại; production phải đảm bảo `eventId` đúng theo nghiệp vụ.
- Queue có thể chứa thêm message mới: việc confirm ACK không tự deduplicate cùng eventId.

## 15. Lab 2: callback ACK/NACK, `multiple` và return

Chạy `AsyncConfirmDemo` ở mục 8. Một lần gửi gồm:

| Event | Routing key | Queue đích dự kiến | Return khi mandatory |
| --- | --- | --- | --- |
| `evt-101` | `order.created` | `lab.orders.created.q` | Không |
| `evt-102` | `order.unknown` | Không có queue theo topology này | **Có thể có `basic.return`** |
| `evt-103` | `order.created` | `lab.orders.created.q` | Không |

Ví dụ output (thứ tự callback không được giả định):

~~~text
SENT seq=1 eventId=evt-101
SENT seq=2 eventId=evt-102
SENT seq=3 eventId=evt-103
RETURN messageId=evt-102 key=order.unknown reason=NO_ROUTE
CONFIRM ACK seq=1 eventId=evt-101
CONFIRM ACK seq=2 eventId=evt-102
CONFIRM ACK seq=3 eventId=evt-103
All 3 publishes got ACK or NACK
~~~

Callback có thể gộp `multiple=true`, dẫn đến hàm `settle` báo nhiều eventId trong một lần. Nếu có NACK, cũng phải đọc trạng thái tương ứng chứ không mặc định toàn batch thành công. **Return của evt-102 không mâu thuẫn với confirm ACK**, vì chúng trả lời hai câu hỏi khác nhau.

### Quan sát với CLI

Trên môi trường quản trị broker, có thể sử dụng:

~~~bash
rabbitmqctl list_exchanges -p confirm-lab name type durable
rabbitmqctl list_bindings -p confirm-lab
rabbitmqctl list_queues -p confirm-lab name messages_ready messages_unacknowledged consumers
~~~

Khi broker chạy trong Docker/Kubernetes, thực hiện qua công cụ quản trị instance/container/pod được cấp quyền. Không cần xóa queue để kiểm chứng; dùng queue riêng nếu muốn số đếm không lẫn dữ liệu cũ.

## 16. Lab 3: timeout và channel recovery

**Mục tiêu:** nhận ra trạng thái `UNKNOWN` của outstanding publish, không phải cố tình làm mất dữ liệu production.

1. Trong vhost lab, bắt đầu publish nhiều message với publisher confirms.
2. Mô phỏng lỗi kết nối có kiểm soát hoặc dừng publisher trước khi nhận đủ confirmations; không có cách đảm bảo chính xác frame nào đã tới broker nếu chỉ dựa vào timing.
3. Kiểm tra outstanding map/outbox record: những sequence chưa nhận ACK/NACK **không được tự đánh dấu FAILED chắc chắn**.
4. Tạo channel mới: ghi nhận **channel generation mới** và sequence mới. Không ghép ACK của channel mới với sequence của channel cũ.
5. Retry có giới hạn những eventId còn UNKNOWN bằng workflow riêng.
6. Cho consumer kiểm tra idempotency để nhận diện bản publish trùng nếu broker đã tiếp nhận cả hai attempts.

### Các kết quả khả dĩ

| Hiện tượng publisher quan sát | Cách hiểu |
| --- | --- |
| Confirm ACK đã nhận | Broker xác nhận publish theo semantics của queue/topology |
| Confirm NACK đã nhận | Publish attempt không được broker xác nhận thành công; cần xử lý |
| Timeout chưa có confirm | **UNKNOWN**: có thể broker đã tiếp nhận nhưng ACK bị mất |
| Channel bị đóng vì exchange không tồn tại | Lỗi declare/topology; cần sửa cấu hình chứ không retry nóng |
| Receive `basic.return` | Message mandatory không có queue cuối theo routing hiện tại |
| Confirm ACK nhưng fallback queue tăng | Có thể AE đã route sang fallback; không chứng minh queue nghiệp vụ nhận |

**Không thử fault injection trên broker production**. Với lỗi mạng hoặc restart, các con số cụ thể sẽ phụ thuộc thời điểm, queue type, storage, phiên bản và tải hệ thống.

## 17. Những sai lầm thường gặp với sequence tracking

| Anti-pattern | Rủi ro | Phương án đúng |
| --- | --- | --- |
| Gọi `getNextPublishSeqNo()` trước `confirmSelect()` | Tracking không được thiết lập đúng cho publish cần confirm | Bật confirm mode trước khi phát |
| Hai thread cùng lấy `getNextPublishSeqNo()` và publish chung channel | Mapping sequence → eventId có thể sai | Một publish owner/lane trên mỗi channel |
| Dùng một `Map<Long,...>` chung cho nhiều channel | Trùng sequence giữa channels | Map riêng theo channel/epoch |
| Chỉ remove đúng `deliveryTag` dù `multiple=true` | Outstanding cũ không được xóa, backlog tracking tăng | Remove mọi key outstanding ≤ tag |
| Xem ACK(tag,false) là ACK mọi seq nhỏ hơn | Đánh dấu thành công sai | Khi `multiple=false`, chỉ settle đúng tag |
| Lấy consumer delivery tag để truy confirm publisher | Hai không gian tag khác nhau | Dùng publish sequence number |
| Đánh dấu message thành công chỉ vì `basicPublish` trả về | Có thể chưa tới broker | Chờ/nhận publisher confirms |
| Không nhận confirm thì khẳng định message chắc chắn mất | Có thể ACK bị mất sau broker commit | Dùng `UNKNOWN`, retry + idempotency |
| Nhận ACK rồi khẳng định consumer đã hoàn tất | Confirm không phải consumer acknowledgement | Theo dõi kết quả consumer/nghiệp vụ |
| Có confirm ACK nên bỏ qua publisher return | Có thể publish unroutable | Kết hợp `mandatory`/returns hoặc AE |
| Republish ngay trong confirm callback | Thread/channel safety và retry loop phức tạp | Queue/outbox riêng cho retry worker |
| Không giới hạn outstanding map | Bộ nhớ có thể tăng không giới hạn khi broker chậm | Backpressure, timeout, cảnh báo |
| Không xử lý shutdown khi còn outstanding | Publish đang chờ mất khỏi bộ nhớ | Ghi trạng thái bền, drain/shutdown theo deadline |

## 18. Hiệu năng, backpressure và giám sát

Confirm mode làm publisher có thể **biết kết quả publish**, nhưng không tự giới hạn số lần publish đang chờ broker. Với throughput cao:

- **Giới hạn in-flight publish** theo số lượng hoặc dung lượng chưa được confirm.
- Theo dõi `outstanding.size()` và **confirm latency** (thời gian từ publish attempt đến ACK/NACK).
- Ghi nhận **ACK, NACK, returned, timeout, channel closed**, khác với số lần `basicPublish` được gọi.
- Duy trì **publish owner** để không làm sai sequence mapping khi nhiều thread cùng làm việc.
- Không tăng số channel/connections vô hạn; kiểm tra CPU, RAM, flow control và memory/disk alarms.
- Với **durable/quorum queue**, confirm latency có thể phản ánh chi phí ghi bền/replication; đánh giá theo mục tiêu SLA và mức chịu lỗi.
- Dùng backoff khi broker quá tải, tránh retry storm làm tình hình xấu hơn.

### Ví dụ schema log

~~~json
{
  "service": "order-service",
  "eventId": "evt-order-1001",
  "publishAttemptId": "attempt-3",
  "channelGeneration": "connection-8/channel-2",
  "publishSequence": 42,
  "exchange": "orders.events",
  "routingKey": "order.created",
  "confirmResult": "ACK",
  "returnResult": "NOT_RETURNED",
  "confirmLatencyMs": 18,
  "consumerResult": "NOT_OBSERVED"
}
~~~

Đây là **log ứng dụng minh họa**, không phải dữ liệu RabbitMQ tự phát cho mỗi event. Không đặt `eventId`, `messageId` hoặc `publishSequence` làm nhãn Prometheus cho từng event (high cardinality); giữ chúng trong log/traces, còn metrics nên tổng hợp theo service, exchange, vhost và loại kết quả.

### Vận hành cluster và security

Publisher vẫn cần được xác thực trên **đúng vhost**, có quyền `write` tới exchange. Tài khoản bootstrap topology có thể cần `configure`, nhưng tài khoản runtime không nhất thiết phải có quyền đó khi exchange/queue đã được tạo. Dùng TLS qua mạng cần mã hóa, quản lý secret ngoài code và hạn chế ghi payload nhạy cảm vào log.

**Quorum queue** giúp chịu lỗi node bằng replication theo quorum, nhưng không giúp biết consumer đã hoàn thành nghiệp vụ và không ngăn duplicate do publisher retry sau timeout. Cần kết hợp publisher confirms, durability, outbox, consumer acknowledgements và idempotency.

## 19. Checklist triển khai publisher confirms

- [ ] `confirmSelect()` chạy trước những publish cần theo dõi trên mỗi channel Java Client.
- [ ] `getNextPublishSeqNo()` được đọc **ngay trước publish** và chỉ một publish owner dùng channel.
- [ ] Có map **sequence → eventId/publish attempt** cho từng channel, không dùng tag làm ID nghiệp vụ.
- [ ] Confirm callback xử lý đúng `multiple=false` và `multiple=true` cho ACK **và** NACK.
- [ ] Không xóa hoặc đánh dấu hoàn tất outbox khi chỉ có `basicPublish` trả về.
- [ ] Có xử lý publisher return/`mandatory` hoặc AE phù hợp để phát hiện routing sai.
- [ ] Có timeout deadline và trạng thái `UNKNOWN`, không kết luận timeout = thất bại chắc chắn.
- [ ] Khi reconnect, tạo tracker theo channel generation mới; không ghép sequence cũ vào channel mới.
- [ ] Có eventId bền, retry giới hạn/backoff và consumer idempotent.
- [ ] Sử dụng durable queue, message persistence, quorum/replication theo mức chịu lỗi cần thiết.
- [ ] Có giới hạn outstanding/in-flight, confirm latency metrics, cảnh báo NACK/returns/timeouts.
- [ ] Với Spring AMQP, cấu hình `publisher-confirm-type=correlated` và quản lý `CorrelationData` theo attempt.
- [ ] Phân biệt publisher confirm, routing, consumer acknowledgement và kết quả nghiệp vụ.
- [ ] Kiểm chứng lỗi kết nối/timeout trên lab, không thử sự cố có rủi ro trên production.
- [ ] Đặt ACL theo vhost, TLS phù hợp và bảo vệ credential/metadata nhạy cảm.

## 20. Câu hỏi tự đánh giá

1. Vì sao `basicPublish()` trả về bình thường chưa chứng minh RabbitMQ đã tiếp nhận message?
2. `channel.confirmSelect()` có bật confirms cho mọi channel cùng connection không?
3. `getNextPublishSeqNo()` trả về số của lần publish nào và tại sao cần lấy nó gần `basicPublish()`?
4. Channel A và B cùng có sequence 1. Vì sao không được dùng chung `Map<Long,eventId>` chỉ keyed theo số?
5. Outstanding chứa sequence 1, 2, 3, 4. `ACK(deliveryTag=3,multiple=true)` xác nhận gì? `ACK(3,false)` thì sao?
6. Vì sao một confirm ACK có `multiple=true` cần xử lý **mọi** entry chưa settle tới mốc tag?
7. Một callback nhận `NACK(5,true)`. Có nên đánh dấu các eventId ≤ 5 là **ACK** không?
8. Tại sao publisher confirm `deliveryTag` không thể dùng để `consumer.basicAck`?
9. Một message không có binding nhưng publisher nhận confirm ACK. Khi nào `basic.return` xuất hiện?
10. Nếu mất connection trước khi nhận confirm của seq 20, tại sao retry có thể sinh duplicate?
11. Sau reconnect, có được dùng sequence 20 của channel cũ để ghép ACK cho publish mới không?
12. So sánh việc chờ từng confirm, batch confirms và asynchronous confirms về throughput và độ phức tạp.
13. Trong Spring, `CorrelationData` liên hệ publish thế nào? Nó có phải publish sequence number hoặc `eventId` không?
14. Hãy thiết kế worker outbox giữ `eventId` qua hai attempts, phân biệt `ACK`, `NACK`, `RETURNED` và `UNKNOWN`.
15. Vì sao confirm ACK chưa bảo đảm consumer đã cập nhật database? Cần quan sát thêm gì?

## 21. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, confirm mode, `deliveryTag`, `multiple` và ACK/NACK.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): cách publish, mandatory, publisher returns và các tình huống không route được.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): lỗi connection, redelivery và các kết quả không chắc chắn.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange, binding, routing keys và unroutable message.
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): đường dự phòng khi exchange không tìm thấy queue.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): lưu bền và replication theo quorum.
- [RabbitMQ — Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.confirmSelect`, `getNextPublishSeqNo`, `addConfirmListener` và `waitForConfirmsOrDie`.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `CorrelationData` và cấu hình publisher confirms/returns.

### Ghi nhớ

**Publisher confirm mode được bật trên từng channel bằng `confirmSelect()`.** Khi dùng Java Client, `getNextPublishSeqNo()` giúp gắn **số thứ tự của lần publish kế tiếp trên channel** với `eventId`/publish attempt. Broker phản hồi ACK/NACK theo **`deliveryTag`** và **`multiple`**: nếu `multiple=true`, phải xử lý **mọi sequence outstanding ≤ tag**, không chỉ tag cuối. Confirm ACK **không phải** consumer acknowledgement và **không tự bảo đảm routing tới queue mong muốn**. Khi confirm không tới do timeout/mất kết nối, kết quả là **UNKNOWN**, cần outbox/retry có giới hạn và consumer idempotent. Với hệ thống tải cao, async confirms kết hợp map theo từng channel, backpressure, publisher returns và quan sát broker là nền tảng cho một producer tin cậy.
