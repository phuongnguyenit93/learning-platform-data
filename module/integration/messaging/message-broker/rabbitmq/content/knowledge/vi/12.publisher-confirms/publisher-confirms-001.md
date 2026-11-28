# Publisher confirms và ranh giới xác nhận từ broker

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **publisher confirms** trong RabbitMQ (AMQP 0-9-1), phân biệt tín hiệu ACK/NACK từ broker với **consumer acknowledgement**.
- Xác định **ranh giới bảo đảm** của một publish được broker ACK: exchange, queue/stream, tính bền vững của message; những gì **không** được bảo đảm như consumer đã xử lý hoặc một nhóm dịch vụ nhất định đã nhận.
- Bật **confirm mode** bằng `confirm.select` / `channel.confirmSelect()` và đọc **publish sequence number**, `multiple`, ACK/NACK trên **publisher channel**.
- Dùng `mandatory=true` và `basic.return` để phát hiện **unroutable message**, đồng thời hiểu vì sao một message bị return vẫn có thể được broker ACK.
- Thực hành Java Client với **xác nhận đồng bộ**, **batch** và **callback bất đồng bộ**; áp dụng Spring AMQP với `RabbitTemplate`, `CorrelationData`, confirms và returns.
- Thiết kế cách xử lý **timeout/connection loss**, trạng thái publish chưa xác định, retry an toàn, idempotency, lưu outbox, giới hạn tải và quan sát.

## 1. Vấn đề: gọi `basic.publish` không có nghĩa broker đã nhận an toàn

Giả sử Order Service ghi thành công đơn hàng `ord-9001` và muốn phát sự kiện:

```json
{
  "eventId": "evt-1001",
  "eventType": "commerce.order.created.v1",
  "orderId": "ord-9001",
  "schemaVersion": 1
}
```

Một producer Java có thể gọi:

```java
channel.basicPublish(
        "lab.confirm.events",
        "commerce.order.created.v1",
        properties,
        payload);
```

Lời gọi Java có thể trả về sau khi client gửi frame lên socket, nhưng **không chứng minh** broker đã xử lý thành công message. Giữa client và RabbitMQ có thể xảy ra:

- Mất kết nối trước khi broker nhận đầy đủ message.
- Broker nhận message nhưng node/queue gặp sự cố trước khi ghi nhận an toàn.
- Exchange tồn tại nhưng **không có binding phù hợp**, nên message không tới queue nào.
- Broker đã chấp nhận message và gửi xác nhận, nhưng gói tin xác nhận **không đến publisher**.

Nếu ứng dụng đánh dấu `PUBLISHED` ngay sau lời gọi `basicPublish` mà không chờ tín hiệu broker, nó có thể bỏ sót message. Nếu ứng dụng retry mù quáng sau timeout, message có thể được publish **hai lần**.

**Publisher confirms** là cơ chế RabbitMQ đưa ra tín hiệu từ phía broker giúp publisher biết những lần publish nào đã được **chấp nhận theo điều kiện của broker**, hoặc bị NACK. Nó là nền tảng để xây dựng xuất bản tin cậy, nhưng **không phải bảo đảm exactly-once từ đầu đến cuối**.

## 2. Bốn ranh giới của luồng thông điệp

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"1. basic.publish"| E{"RabbitMQ<br/>Exchange"}
    E -->|"2. binding/routing"| Q[("Queue / Stream")]
    Q -->|"3. basic.deliver"| C["Billing Consumer"]
    C -->|"4. commit"| DB[("Billing DB")]
    E -.->|"Publisher confirm<br/>ACK/NACK"| P
    C -.->|"Consumer ACK"| Q
```

| Ranh giới | Cơ chế quan sát | Nó xác nhận điều gì? | Không chứng minh điều gì? |
|---|---|---|---|
| **Publisher → broker** | Publisher confirm `basic.ack`/`basic.nack` trên publisher channel | Broker đã xử lý publish theo semantics confirm hoặc không thể nhận trách nhiệm | Consumer đã chạy xong |
| **Exchange → queue** | Binding, `mandatory`, `basic.return`, quản lý topology | Message có hay không có **đích định tuyến hợp lệ** theo cơ chế áp dụng | Từng dịch vụ mong đợi đều có queue nhận |
| **Queue → consumer** | Delivery, `messages_unacknowledged`, consumer acknowledgement | Delivery đã được consumer xác nhận trên queue tương ứng | DB transaction ở hệ thống khác đã commit đúng |
| **Consumer → nghiệp vụ** | Transaction, unique constraint, idempotency, tracing | Tác dụng phụ nghiệp vụ đã hoàn tất theo hợp đồng ứng dụng | Publisher chưa từng gửi bản sao trùng |

**Hai loại ACK không biết về nhau**:

- **Publisher confirm ACK**: **broker gửi về publisher** để xác nhận một hoặc nhiều lần publish trên channel phía publisher.
- **Consumer ACK**: **consumer gửi về broker** để xác nhận một hoặc nhiều delivery đã được xử lý trên channel phía consumer.

AMQP dùng tên `basic.ack` ở cả hai tình huống, nhưng **chiều tín hiệu và phạm vi số thứ tự khác nhau**. Không gọi ACK publisher là “consumer acknowledgement” và không suy từ producer nhận ACK rằng Billing đã tạo hóa đơn.

### 2.1. Dòng thời gian lý tưởng

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant E as RabbitMQ Exchange
    participant Q as Durable Queue
    participant C as Billing Consumer
    participant DB as Billing DB
    P->>E: basic.publish(seqNo=1, eventId=evt-1001)
    E->>Q: Route theo binding
    Note over Q: Queue chấp nhận theo loại queue / độ bền
    E-->>P: Publisher basic.ack(seqNo=1)
    Q-->>C: basic.deliver(deliveryTag=8)
    C->>DB: Transaction + idempotency
    DB-->>C: Commit
    C->>Q: Consumer basic.ack(deliveryTag=8)
```

Timeline là minh họa cho các tín hiệu độc lập, **không phải yêu cầu broker chỉ giao message sau khi publisher đã nhận confirm**. Consumer có thể nhận và ACK rất nhanh trong khi publisher confirm còn đang trên đường về.

## 3. Bật confirm mode bằng `confirm.select`

Trong AMQP 0-9-1, publisher confirms là một cơ chế mở rộng của RabbitMQ. Ứng dụng cần bật **theo channel**:

```java
Channel publishChannel = connection.createChannel();
publishChannel.confirmSelect();
```

Về giao thức, client gửi `confirm.select`; broker có thể phản hồi `confirm.select-ok` theo cách sử dụng `no-wait`. Từ lúc đó channel ở **confirm mode**, những message được publish tiếp theo sẽ được broker xác nhận bất đồng bộ bằng `basic.ack` hoặc `basic.nack`.

**Quy tắc sử dụng:**

1. Gọi `confirmSelect()` trên **mỗi channel publisher cần confirms**, trước khi gửi message cần theo dõi.
2. Không cần bật lại cho từng message; một channel ở confirm mode duy trì chế độ trong vòng đời tương ứng.
3. Confirm sequence numbers bắt đầu từ **1** khi channel vào confirm mode và tăng theo các lần publish trên channel.
4. **Publisher sequence number chỉ có ý nghĩa trên publisher channel**; hai channel có thể cùng có seqNo 1, 2, 3.
5. Một channel dùng AMQP transactions (`tx.select`) **không thể đồng thời vào confirm mode**. Chọn cơ chế phù hợp; confirms thường thích hợp hơn để duy trì throughput.

### 3.1. Một ACK/NACK từ broker trông như thế nào?

Ví dụ publisher đã gửi 4 message theo thứ tự:

```text
Channel P
  Publish event A → seqNo 1
  Publish event B → seqNo 2
  Publish event C → seqNo 3
  Publish event D → seqNo 4
```

Broker có thể phản hồi:

| Tín hiệu | Ý nghĩa |
|---|---|
| `basic.ack(deliveryTag=2, multiple=false)` | Chỉ **publish seqNo 2** được ACK |
| `basic.ack(deliveryTag=3, multiple=true)` | Những publish outstanding có seqNo ≤ 3 được ACK |
| `basic.nack(deliveryTag=4, multiple=false)` | Broker không thể nhận trách nhiệm cho publish seqNo 4 |

Ở đây tên trường giao thức là `delivery-tag`, nhưng **nó dùng làm số thứ tự publish trong confirm mode**. Đừng nhầm với `deliveryTag` của delivery được consumer lấy từ queue trên một channel khác.

RabbitMQ có thể gửi ACK/NACK theo **thứ tự không hoàn toàn trùng với thứ tự publish**, và có thể gộp bằng `multiple=true`. Ứng dụng không nên dựa vào giả định “ACK số 4 luôn đến sau ACK số 3”; cần **tương quan theo sequence number**.

### 3.2. NACK là gì?

Ở phía publisher, `basic.nack` là tín hiệu từ broker rằng **message không được xử lý thành công theo cơ chế confirm**, thường trong các tình huống lỗi nội bộ hiếm gặp. Khi NACK, publisher có thể cân nhắc **republish có kiểm soát**; trường `requeue` của `basic.nack` **không mang nghĩa consumer requeue** trong bối cảnh confirms.

**Không nhầm NACK với basic.return**:

- NACK báo broker không nhận trách nhiệm đối với lần publish.
- Return báo message **không được route vào queue nào** theo cơ chế áp dụng khi bật `mandatory`.
- Một lần publish bị return vẫn có thể được **ACK** vì broker đã xử lý quyết định “không có đích” thành công.

## 4. Ranh giới thực tế của publisher confirm ACK

**ACK từ broker không có nghĩa “hệ thống đã hoàn thành mọi điều tôi mong muốn”.** Nó phụ thuộc việc message được route tới đâu và queue type được sử dụng.

### 4.1. Message có route tới queue

Với message được định tuyến, RabbitMQ gửi confirm ACK khi message đã được **các queue đích chấp nhận** theo điều kiện của chúng. Với những trường hợp thường gặp:

- **Persistent message + durable queue:** xác nhận sau khi lưu phù hợp với cơ chế persistence của queue (ví dụ ghi bền vững xuống đĩa theo semantics tương ứng).
- **Quorum queue:** xác nhận khi **quorum replica** đã chấp nhận/xác nhận message với leader theo cơ chế replication.
- **Transient message hoặc queue không durable:** mức bảo đảm sau ACK khác, **không thể tự suy luận dữ liệu vẫn còn sau broker restart**.

Nếu một message được route tới **nhiều queue**, ACK ở phía publisher phản ánh việc tất cả queue đích đã chấp nhận theo semantics tương ứng của broker, **không phải tất cả consumer đã ACK**.

### 4.2. Message không route được vẫn có thể nhận ACK

Nếu exchange tồn tại nhưng không có binding khớp, broker có thể xác nhận **quyết định định tuyến rỗng**. Ngay cả khi publisher không sử dụng `mandatory`, confirm ACK vẫn có thể xuất hiện sau khi message bị drop hoặc đi qua alternate exchange nếu được cấu hình.

Nếu producer chỉ kiểm tra:

```text
Publisher confirm ACK = true
⇒ "Billing nhận message"  // KẾT LUẬN SAI
```

thì có thể báo thành công giả khi không có queue nào nhận.

### 4.3. Message đã route tới ít nhất một queue nhưng thiếu queue mong đợi

Giả sử exchange gửi event đến Notification và Analytics, nhưng **binding của Billing đã bị xóa**. Message vẫn có queue đích hợp lệ; publisher có thể nhận ACK và **không có basic.return**.

Khi đó, không thể từ confirm/return suy ra *“Billing, Notification và Analytics đều đã nhận một bản sao”*. Phải có **kiểm thử topology, quản lý binding, giám sát queue riêng** và hợp đồng consumer group.

### 4.4. Confirm không thay thế consumer acknowledgement

Queue đã chấp nhận message nhưng consumer có thể:

- Chưa chạy hoặc bị mất kết nối.
- Đang backlog do DB/API chậm, prefetch hoặc giới hạn tài nguyên.
- Nhận delivery nhưng crash trước khi commit.
- Nhận và xử lý trùng do redelivery.
- Reject message vì schema version không hỗ trợ rồi dead-letter.

Vì vậy publisher confirm kết thúc **trách nhiệm ở ranh giới broker**, còn consumer ACK và giao dịch nghiệp vụ là những vòng đời khác.

## 5. Đặt publisher confirms cùng `mandatory` và `basic.return`

Khi publisher muốn biết message có tới **ít nhất một queue** hay không, nó có thể gửi với `mandatory=true`:

```java
channel.basicPublish(
        "lab.confirm.events",
        "commerce.order.created.v1",
        true, // mandatory
        properties,
        payload);
```

Nếu không có queue được định tuyến phù hợp và message không được xử lý theo đường thay thế, broker gửi **`basic.return`** (thường với mã `312 NO_ROUTE`) đến publisher, bao gồm exchange, routing key, reply code/text và message gốc. Trong trường hợp message vừa **mandatory vừa unroutable**, broker gửi **return trước publisher confirm ACK/NACK** trên channel.

### 5.1. Ma trận diễn giải tín hiệu

| Tình huống | `basic.return` với mandatory | Publisher confirm | Diễn giải đúng |
|---|---|---|---|
| Exchange có binding khớp, queue chấp nhận | Thường không | **ACK** | Broker đã chấp nhận theo cơ chế confirm |
| Exchange có thật, **không queue nào nhận** | **Có** (nếu không có đường thay thế phù hợp) | Có thể **ACK** | Broker xử lý publish nhưng **không có queue đích** |
| Exchange có thật, message bị mất route, `mandatory=false` | Không có return tương ứng | Có thể **ACK** | Chưa có bằng chứng message đã vào queue |
| Có queue Notification, thiếu binding Billing | Không return chỉ vì thiếu Billing | Có thể **ACK** | Không bảo đảm Billing nhận |
| Broker gặp lỗi không thể nhận trách nhiệm | Có thể phụ thuộc routing | **NACK** hoặc connection lỗi | Cần ghi nhận thất bại/chưa rõ và xử lý retry |
| Publisher không nhận confirm trước timeout | Không nhất thiết | **Unknown** | Không được kết luận chắc message đã mất |
| Publish tới exchange **không tồn tại** | Không phải trường hợp `NO_ROUTE` của exchange hợp lệ | Channel có thể đóng với **`404 NOT_FOUND`** | Cần sửa topology, không chỉ chờ return |

### 5.2. Vì sao cần hai luồng xử lý?

Publisher cần kết hợp:

1. **Returns:** ghi nhận message **không có route**, có thể tạo cảnh báo/parking/outbox và sửa routing.
2. **Confirms:** ghi nhận broker **ACK/NACK** cho lần publish và cập nhật trạng thái delivery-to-broker.
3. **Timeout/connection shutdown:** đánh dấu trạng thái **chưa xác định** để kiểm tra/retry an toàn.

Một message **returned rồi được ACK** không được chuyển thẳng sang trạng thái `DELIVERED_TO_BILLING`. Tương tự, message đã ACK mà thiếu queue nghiệp vụ cụ thể vẫn cần báo lỗi topology nếu hợp đồng bắt buộc.

### 5.3. Alternate exchange là một trường hợp riêng

RabbitMQ có thể cấu hình **alternate exchange** để xử lý message không được exchange gốc định tuyến. Khi alternate exchange nhận và đưa message tới một queue, việc `basic.return`/`mandatory` phụ thuộc đường định tuyến thực tế.

Không giả định “không có binding ở exchange gốc thì chắc chắn có basic.return” nếu topology có alternate exchange. Cần quan sát **các đích cuối cùng** và chính sách xử lý message rơi vào alternate exchange.

## 6. Ba chiến lược chờ publisher confirms

Confirm được broker phát **bất đồng bộ**. Java Client có thể cung cấp API chờ đồng bộ để đơn giản hóa code, hoặc ứng dụng có thể xử lý confirm bằng callback.

| Chiến lược | Cách hoạt động | Ưu điểm | Đánh đổi |
|---|---|---|---|
| **Từng message, chờ ACK** | Publish một message rồi `waitForConfirmsOrDie` | Đơn giản, dễ truy vết lỗi | Throughput thấp vì mỗi publish đợi một round-trip/xác nhận |
| **Batch, chờ cả lô** | Publish N message rồi chờ outstanding confirms | Throughput tốt hơn, dễ triển khai | Khi lô timeout/NACK, khó xác định đúng message nào nếu không theo dõi riêng |
| **Async callbacks** | Publish liên tục, lưu seqNo → message; xử lý ACK/NACK | Hiệu quả cho tải lớn, xác định từng lần gửi | Phải quản lý in-flight, correlation, concurrency, timeout và recovery |

### 6.1. Chờ mỗi lần gửi

```java
channel.confirmSelect();

channel.basicPublish(exchange, routingKey,
        true, properties, body);
channel.waitForConfirmsOrDie(5_000);
```

`waitForConfirmsOrDie(5_000)` chờ các confirms outstanding trên channel; nếu có NACK hoặc không có xác nhận trong thời gian chờ, phương thức có thể ném exception. **Timeout chỉ có nghĩa publisher chưa nhận được tín hiệu đúng hạn**, không kết luận chắc message đã mất.

### 6.2. Chờ theo batch

```java
channel.confirmSelect();
int batchSize = 100;
int pendingCount = 0;

for (byte[] body : messagesToSend) {
    channel.basicPublish(
            exchange, routingKey, true, properties, body);
    pendingCount++;

    if (pendingCount == batchSize) {
        channel.waitForConfirmsOrDie(10_000);
        pendingCount = 0;
    }
}
if (pendingCount > 0) {
    channel.waitForConfirmsOrDie(10_000);
}
```

Biến `messagesToSend` là collection `byte[]` của ứng dụng. Ví dụ này giả định exchange, queue và callback return đã được cấu hình; trong production không chỉ dùng `waitForConfirmsOrDie` để bỏ qua lỗi không có route.

**Hạn chế của batch:** nếu một confirm NACK hoặc timeout, lô có thể chứa nhiều publish đã được broker ACK. Retry toàn bộ lô có thể tạo **duplicates**, nên cần `eventId` ổn định và consumer idempotent. Muốn biết trạng thái từng publish, dùng async confirmations hoặc lưu correlation theo sequence number.

### 6.3. Async callbacks: correlation theo sequence number

Trong confirm mode, Java Client hỗ trợ:

```java
channel.confirmSelect();
channel.addConfirmListener(
        (sequenceNumber, multiple) -> {
            // Broker ACK một hoặc nhiều lần publish.
        },
        (sequenceNumber, multiple) -> {
            // Broker NACK một hoặc nhiều lần publish.
        });
```

Publisher lấy seqNo **trước khi gửi**:

```java
long seqNo = channel.getNextPublishSeqNo();
outstanding.put(seqNo, eventId);
channel.basicPublish(exchange, routingKey,
        true, properties, body);
```

Với `multiple=true`, callback xác nhận **tất cả seqNo còn outstanding ≤ sequenceNumber** trên cùng channel. Không chỉ xóa đúng một entry của seqNo được callback truyền đến, cũng không xóa thông tin của publish thuộc channel khác.

**Lưu ý threading:** RabbitMQ Java Client có thể dispatch confirm callback trên thread I/O. Tránh publish lại trực tiếp từ confirm callback, tránh xử lý DB/HTTP dài hoặc blocking RPC tại đó. Thay vào đó, **đưa thông tin thất bại sang một hàng đợi nội bộ/retry worker**; publishing thread phù hợp sẽ quyết định gửi lại. Một `ConcurrentNavigableMap` phù hợp để chia sẻ trạng thái seqNo giữa publishing thread và callback.

## 7. Java Client — một publish có xác nhận và kiểm tra route

Ví dụ dùng Java 17+ với dependency `com.rabbitmq:amqp-client` và một RabbitMQ broker lab:

- Host `localhost`, cổng AMQP 0-9-1 `5672`, vhost `rabbitmq_lab`.
- User `lab_student` có quyền declare và publish vào exchange/queue tiền tố `lab.`.
- Mật khẩu đi qua biến môi trường `RABBITMQ_PASSWORD`.
- Exchange `lab.confirm.events` loại **topic**, queue `lab.confirm.billing` và binding `commerce.order.created.v1`.

Code gửi **lần lượt hai lần** để callback return có thể theo dõi bằng một flag đơn giản: lần đầu routing đúng; lần thứ hai routing không khớp. Không dùng biến flag này cho nhiều publish đồng thời.

### 7.1. Ví dụ chạy độc lập

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public class PublisherConfirmLab {
    private static final String EXCHANGE = "lab.confirm.events";
    private static final String QUEUE = "lab.confirm.billing";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // Chuẩn bị topology trước khi publish.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(
                    QUEUE, EXCHANGE, "commerce.order.created.v1");

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        returned.set(true);
                        System.err.printf(
                                "basic.return code=%d reason=%s"
                                + " exchange=%s key=%s%n",
                                replyCode, replyText, exchange, routingKey);
                    });

            // Bật confirm mode TRƯỚC khi publish.
            channel.confirmSelect();

            publishAndCheck(channel, returned,
                    "commerce.order.created.v1", "evt-1001");
            publishAndCheck(channel, returned,
                    "warehouse.stock.low.v1", "evt-1002");
        }
    }

    private static void publishAndCheck(
            Channel channel, AtomicBoolean returned,
            String routingKey, String eventId) throws Exception {

        // Chạy tuần tự: reset flag sau lần chờ confirm trước.
        returned.set(false);

        String json = """
                {"eventId":"%s","schemaVersion":1,"orderId":"ord-9001"}
                """.formatted(eventId);
        byte[] body = json.getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .messageId(eventId)
                        .deliveryMode(2) // Persistent
                        .build();

        long seqNo = channel.getNextPublishSeqNo();
        channel.basicPublish(
                EXCHANGE, routingKey,
                true, properties, body); // mandatory=true

        // Broker ACK/NACK các publish outstanding; timeout => unknown.
        channel.waitForConfirmsOrDie(5_000);

        if (returned.get()) {
            System.out.printf(
                    "seqNo=%d eventId=%s BROKER_ACK_BUT_UNROUTABLE%n",
                    seqNo, eventId);
        } else {
            System.out.printf(
                    "seqNo=%d eventId=%s BROKER_ACK_ROUTE_OK%n",
                    seqNo, eventId);
        }
    }
}
```

### 7.2. Dự đoán kết quả

Khi queue và binding đúng như ví dụ, chưa có alternate exchange và callback hoạt động bình thường:

| Lần publish | Routing key | Có queue khớp? | Return? | Confirm? |
|---|---|:---:|:---:|:---:|
| `evt-1001` | `commerce.order.created.v1` | Có, `lab.confirm.billing` | Không | Thông thường ACK |
| `evt-1002` | `warehouse.stock.low.v1` | Không | Có (`NO_ROUTE`) | **Vẫn có thể ACK** |

Nếu trước đó queue có message cũ hoặc consumer đang chạy, số `messages_ready` không nhất thiết bằng đúng 1; đó không làm thay đổi quy tắc routing.

**Đọc kết quả chính xác:** `BROKER_ACK_ROUTE_OK` nghĩa broker đã ACK và chương trình không thấy return cho publish này; đây **không phải log “Billing đã lập hóa đơn”**. Ngoài ra, bài lab có một binding đơn giản; trong production, khi exchange có nhiều queue, không có return cũng không chứng minh mọi queue quan trọng đều nhận.

Nếu chờ confirm ném exception (timeout/NACK/connection failure), chương trình không được in thành công; trạng thái gửi có thể **chưa xác định** và cần cơ chế retry/đối soát. Không nên chỉ thêm catch rồi lặp publish ngay liên tục mà không có idempotency.

### 7.3. Kiểm tra bằng RabbitMQ CLI

Nếu broker lab chạy trong container tên `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type messages_ready messages_unacknowledged
```

Quan sát exchange `lab.confirm.events` có type `topic`, queue `lab.confirm.billing` và binding chính xác. Phân biệt:

- **Queue depth** phản ánh trạng thái hiện tại (có thể giảm nhanh khi consumer ACK).
- **Confirm ACK** là sự kiện ở phía publisher, không có nghĩa số message trong queue sẽ còn nguyên khi bạn mở giao diện quản trị.
- **Return** cho thấy không có route của lần gửi có `mandatory`, không phải queue đã tiêu thụ message.

### 7.4. Những giới hạn của demo

Ví dụ dùng một publisher channel và chờ xác nhận **từng lần**, nên dễ kiểm chứng nhưng throughput thấp. Nó chưa lưu thông tin publish để phục hồi khi process chết, chưa có retry scheduler/outbox, và chưa triển khai consumer. Trong production, cần thiết kế các lớp đó cùng **quorum queue, backpressure, phân quyền và giám sát** theo yêu cầu.

## 8. Java Client — theo dõi confirms bất đồng bộ bằng sequence number

Khi publisher có hàng trăm hoặc hàng nghìn message cần gửi, đợi confirm sau từng message thường không đủ throughput. Ta có thể **publish nhiều message trên một channel**, lưu trạng thái từng lần gửi, rồi nhận callback từ broker.

### 8.1. Quy tắc tương quan

```text
Publisher Channel P, confirm mode

seqNo=1  -> eventId=evt-201   -> inFlight[1]
seqNo=2  -> eventId=evt-202   -> inFlight[2]
seqNo=3  -> eventId=evt-203   -> inFlight[3]

Broker basic.ack(deliveryTag=2,multiple=true)
  => Xóa inFlight[1] và inFlight[2] nếu còn outstanding

Broker basic.nack(deliveryTag=3,multiple=false)
  => Đánh dấu inFlight[3] để xử lý thất bại/retry
```

**Ràng buộc quan trọng:** chụp `channel.getNextPublishSeqNo()` **trước khi `basicPublish`**, lưu quan hệ `seqNo → eventId/body/routingKey` vào map rồi mới gửi. Không để nhiều thread gọi publish trên cùng channel một cách thiếu đồng bộ vì có thể làm sai quan hệ giữa seqNo và message; chia channel cho mỗi publishing worker hoặc điều phối publish tuần tự.

### 8.2. Code minh họa callback ACK/NACK và return

Ví dụ dưới đây giả định exchange/queue/binding `lab.confirm.events` đã được khai báo như phần 7. Nó dùng **một publishing thread** gửi ba message, xử lý confirm trên callback, và dùng collection riêng để ghi nhận message bị return:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AsyncPublisherConfirmLab {
    record Pending(String eventId, String routingKey, byte[] body) {}

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        ConcurrentNavigableMap<Long, Pending> outstanding =
                new ConcurrentSkipListMap<>();
        ConcurrentLinkedQueue<Pending> nacked =
                new ConcurrentLinkedQueue<>();
        Set<String> returnedEventIds =
                ConcurrentHashMap.newKeySet();
        CountDownLatch resolved = new CountDownLatch(3);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            // ACK/NACK callbacks có thể chạy trên thread I/O:
            // chỉ cập nhật trạng thái nhẹ, KHÔNG publish lại tại đây.
            channel.addConfirmListener(
                    (seqNo, multiple) ->
                            settle(outstanding, nacked, resolved,
                                    seqNo, multiple, true),
                    (seqNo, multiple) ->
                            settle(outstanding, nacked, resolved,
                                    seqNo, multiple, false)
            );

            channel.addReturnListener(
                    (code, reason, exchange, routingKey, props, body) -> {
                        if (props.getMessageId() != null) {
                            returnedEventIds.add(props.getMessageId());
                        }
                        System.err.println(
                                "RETURN " + reason + " key=" + routingKey);
                    }
            );

            for (int i = 1; i <= 3; i++) {
                String eventId = "evt-20" + i;
                String routingKey = i < 3
                        ? "commerce.order.created.v1"
                        : "warehouse.stock.low.v1"; // Không khớp binding

                byte[] body = (
                        "{\"eventId\":\"" + eventId
                        + "\",\"schemaVersion\":1}"
                ).getBytes(StandardCharsets.UTF_8);
                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .contentEncoding("utf-8")
                                .deliveryMode(2)
                                .build();

                long seqNo = channel.getNextPublishSeqNo();
                outstanding.put(
                        seqNo, new Pending(eventId, routingKey, body));
                channel.basicPublish(
                        "lab.confirm.events", routingKey,
                        true, props, body);
            }

            boolean allResolved = resolved.await(10, TimeUnit.SECONDS);
            System.out.println("All confirms resolved: " + allResolved);
            System.out.println("Still outstanding: " + outstanding.keySet());
            System.out.println("NACK count: " + nacked.size());
            System.out.println("Returned event IDs: " + returnedEventIds);
        }
    }

    private static void settle(
            ConcurrentNavigableMap<Long, Pending> outstanding,
            ConcurrentLinkedQueue<Pending> nacked,
            CountDownLatch resolved,
            long seqNo, boolean multiple, boolean ack) {

        List<Long> affected = multiple
                ? new ArrayList<>(
                        outstanding.headMap(seqNo, true).keySet())
                : List.of(seqNo);

        for (Long id : affected) {
            Pending pending = outstanding.remove(id);
            if (pending != null) {
                if (!ack) {
                    nacked.add(pending);
                }
                System.out.printf(
                        "confirm=%s seqNo=%d eventId=%s%n",
                        ack ? "ACK" : "NACK",
                        id, pending.eventId());
                resolved.countDown();
            }
        }
    }
}
```

**Giải thích tính đúng đắn:**

- `ConcurrentSkipListMap` giữ **những seqNo chưa được confirm**. Khi ACK/NACK có `multiple=true`, lấy các key **≤ seqNo**, không mặc định xóa seqNo của một channel khác.
- `returnedEventIds` là tín hiệu độc lập: `evt-203` có thể **vừa bị return vừa nhận confirm ACK**.
- `nacked` chỉ lưu để publisher worker **xử lý tiếp**, không republish trong callback I/O. Nếu muốn tự động retry, phải có retry scheduler riêng và giới hạn số lần.
- Nếu `resolved.await` hết hạn và map còn key, chúng là **publish chưa rõ kết quả**. Không được tự gọi chúng là “mất chắc chắn” hoặc “đã được broker lưu”.
- Nếu `basicPublish` ném lỗi, publish chưa rõ đã tới broker hay chưa; ví dụ sẽ thoát thay vì tự xác nhận. Production phải đưa các bản ghi chưa xác định vào outbox/recovery, đồng thời chống gửi trùng.
- Mã demo giữ trạng thái **trong RAM**, nên mất map khi process chết. Đây là điểm chưa đủ để vận hành giao dịch quan trọng.

### 8.3. Bounded in-flight là yêu cầu production

Khi producer gửi nhanh hơn tốc độ broker ACK, map outstanding sẽ tăng. Cần đặt **giới hạn số publish in-flight**, ví dụ dùng semaphore, bounded queue hoặc giới hạn theo byte:

```text
MAX_IN_FLIGHT = 1000

publisher:
  trước publish → lấy 1 permit
  lưu seqNo → publish

confirm callback:
  ACK/NACK → gỡ trạng thái đúng seqNo
  trả permit và bàn giao retry nếu cần

timeout/shutdown:
  đưa outstanding vào trạng thái UNKNOWN
  giải phóng tài nguyên sau khi đã ghi nhận an toàn
```

Giới hạn này cần **đi cùng** memory budget, disk alarms/flow control của RabbitMQ và yêu cầu downstream. Đừng tăng outstanding vô hạn chỉ vì async confirms đạt throughput cao trong một bài benchmark nhỏ.

## 9. Spring AMQP — `RabbitTemplate`, `CorrelationData` và returns

Với Spring Boot có dependency `spring-boot-starter-amqp`, framework cung cấp `RabbitTemplate` để publish và `CorrelationData` để **ghép kết quả confirm/return với một message cụ thể**.

### 9.1. Cấu hình Spring Boot

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}

    publisher-confirm-type: correlated
    publisher-returns: true

    template:
      mandatory: true
```

| Thuộc tính | Mục đích |
|---|---|
| `publisher-confirm-type: correlated` | Bật confirm có thể tương quan từng lần gửi với `CorrelationData` |
| `publisher-returns: true` | Cho phép xử lý returned messages |
| `template.mandatory: true` | Yêu cầu broker return nếu message không được định tuyến theo cơ chế áp dụng |

Đây là điều kiện cấu hình, **không có nghĩa ứng dụng tự xử lý mọi lỗi**. Code vẫn phải kiểm tra kết quả confirm/returned message và trạng thái timeout. Cấu hình tên thuộc tính có thể khác nếu không dùng auto-configuration của Spring Boot hoặc đang sử dụng framework phiên bản đặc biệt; kiểm tra connection factory `ConfirmType.CORRELATED` và `publisherReturns` thực tế.

### 9.2. Spring khai báo exchange, queue và binding

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ConfirmPublishTopology {
    @Bean
    Declarables confirmTopology() {
        TopicExchange exchange =
                new TopicExchange("lab.confirm.events", true, false);
        Queue billing =
                QueueBuilder.durable("lab.confirm.billing").build();

        return new Declarables(
                exchange, billing,
                BindingBuilder.bind(billing).to(exchange)
                        .with("commerce.order.created.v1"));
    }
}
```

RabbitMQ có thể trả `PRECONDITION_FAILED` nếu exchange/queue cùng tên đã tồn tại nhưng thuộc tính không tương đương. Trong production, cần thống nhất bên sở hữu topology; không xóa queue có dữ liệu để “chữa” lỗi khai báo.

### 9.3. Publisher chờ kết quả từng message

Ví dụ dùng `CorrelationData` có ID bằng `eventId` và trả kết quả phân biệt `ACK_ROUTED`, `ACK_RETURNED`, `NACK`. Code chỉ minh họa lớp publish; JSON nên được tạo bằng serializer từ DTO tại tầng gọi.

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class ConfirmedOrderPublisher {
    private final RabbitTemplate template;

    ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    enum Outcome { ACK_ROUTED, ACK_RETURNED, NACK }

    record PublishResult(Outcome outcome, String detail) {}

    PublishResult publish(
            String eventId, String routingKey, String json)
            throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), props);

        // ID correlation phải duy nhất cho từng publish cần theo dõi.
        CorrelationData correlation = new CorrelationData(eventId);

        template.send(
                "lab.confirm.events", routingKey,
                message, correlation);

        // Chặn thread chỉ để demo; timeout/connection lỗi => UNKNOWN.
        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            return new PublishResult(
                    Outcome.NACK, confirm.getReason());
        }

        // CorrelationData.getReturned() có metadata của basic.return.
        // Với confirms + returns được cấu hình đúng, Spring cung cấp
        // return trước khi future được hoàn tất.
        ReturnedMessage returned = correlation.getReturned();
        if (returned != null) {
            return new PublishResult(
                    Outcome.ACK_RETURNED,
                    returned.getReplyText());
        }
        return new PublishResult(
                Outcome.ACK_ROUTED,
                "Broker ack; không có return");
    }
}
```

**Diễn giải đúng các kết quả:**

- `ACK_ROUTED`: broker ACK và framework không ghi nhận return cho publish này; **không chứng minh Billing đã commit DB**.
- `ACK_RETURNED`: broker ACK nhưng message đã bị return theo `mandatory`; không được đánh dấu “đã đến queue nghiệp vụ”.
- `NACK`: broker/framework báo kết quả âm; cần phân loại nguyên nhân và retry/điều tra có kiểm soát.
- **Exception hoặc timeout:** chưa có kết quả xác định, **không trả thành công**; đưa vào trạng thái `UNKNOWN` và xử lý theo kế hoạch recovery.

Một `RabbitTemplate` có thể đăng ký `setConfirmCallback(...)` và `setReturnsCallback(...)` để theo dõi bất đồng bộ ở cấp ứng dụng. **Chỉ nên có một nơi sở hữu callback trên template dùng chung**, không để nhiều bean ghi đè callback nhau. Khi cần tương quan từng message mà không chặn thread, có thể dùng `correlation.getFuture().whenComplete(...)` và xử lý kết quả nhẹ ở callback/worker phù hợp.

### 9.4. Spring `AUTO` listener không liên quan đến publisher confirms

`@RabbitListener` mặc định thường do container điều phối ACK theo chế độ Spring `AUTO`, khác với **publisher confirms của `RabbitTemplate`**. Một ứng dụng vừa publish vừa consume có thể cần hai cơ chế đồng thời, nhưng chúng hoạt động trên **các channel/phạm vi khác nhau**.

Không bật `spring.rabbitmq.publisher-confirm-type=correlated` rồi suy luận consumer đã ACK message; muốn xác định kết quả nghiệp vụ phải theo dõi listener, database và event processing state.

## 10. Timeout, mất connection và trạng thái publish chưa xác định

Trong môi trường phân tán, tình huống khó nhất thường **không phải nhận NACK rõ ràng**, mà là không biết điều gì đã xảy ra:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant Q as Queue
    P->>R: basic.publish(eventId=evt-1001)
    R->>Q: Queue chấp nhận / lưu message
    R--xP: basic.ack(seqNo=41) bị mất do mạng
    Note over P: Timeout: CHƯA BIẾT kết quả
    P->>R: Retry cùng eventId=evt-1001
    R->>Q: Có thể nhận message lần hai
    Note over Q: Consumer cần idempotency
```

Nếu application chỉ có hai trạng thái `SENT`/`FAILED`, timeout dễ bị phân loại sai. Thiết kế tốt nên có **ít nhất ba trạng thái logic**:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| **CONFIRMED** | Broker ACK và routing đạt điều kiện tối thiểu được kiểm chứng | Cập nhật trạng thái publish trong outbox |
| **FAILED/RETURNED** | NACK hoặc return có nguyên nhân rõ | Sửa lỗi topology/payload hoặc retry theo policy |
| **UNKNOWN** | Timeout, mất connection/channel trước khi biết kết quả | Giữ event ID, retry/đối soát có kiểm soát, chấp nhận khả năng trùng |

Đây là **trạng thái ứng dụng**, không phải các trạng thái broker tự ghi vào một bảng của producer.

### 10.1. Timeout không chứng minh broker bỏ message

`waitForConfirmsOrDie(5_000)` hết hạn chỉ chứng minh ứng dụng không có confirm trong giới hạn đã chờ. Message có thể:

- Chưa đến broker.
- Đã đến exchange nhưng chưa được queue chấp nhận/persist theo điều kiện confirm.
- Đã được queue chấp nhận và confirm đang trễ.
- Đã được ACK nhưng gói ACK mất trên đường về.

**Không xóa dữ liệu gốc trong database chỉ vì timeout**, cũng không đổi event ID mới mỗi lần thử lại cùng một sự kiện nghiệp vụ. Tối thiểu cần ghi log correlation, kiểm soát retry và dedupe.

### 10.2. Sau khi reconnect, seqNo cũ có còn dùng được không?

Publish sequence number thuộc **channel phiên confirm mode**. Khi mở channel mới sau connection failure, ứng dụng có thể bắt đầu một chuỗi số khác. Không dùng cặp `(seqNo=41)` từ channel cũ để khẳng định kết quả publish `(seqNo=41)` ở channel mới.

Những entry outstanding thuộc channel cũ cần chuyển sang trạng thái **UNKNOWN/đang phục hồi**, lưu đủ `eventId` và dữ liệu để republish nếu policy yêu cầu. Nếu client tự phục hồi topology/channel, cũng không được coi automatic recovery là bằng chứng rằng những message in-flight đã được broker xử lý chính xác một lần.

### 10.3. Trường hợp không tồn tại exchange

Publish đến một named exchange không tồn tại thường gây **channel-level exception `404 NOT_FOUND`**. Đây không đơn thuần là một lần `basic.return(NO_ROUTE)`, vì `basic.return` áp dụng cho trường hợp exchange tồn tại nhưng không có queue nhận.

Khi channel bị đóng, các publish outstanding có thể chưa rõ kết quả; Spring AMQP cũng có thể phản ánh nguyên nhân channel close qua cơ chế callback/framework. Cần **sửa tên exchange/topology**, tránh retry liên tục cùng tên sai và tạo channel mới vô hạn.

### 10.4. Đừng trộn NACK với timeout trong cùng một nhánh không kiểm soát

- **NACK:** đã nhận tín hiệu kết quả âm; broker không nhận trách nhiệm cho publish đó theo cơ chế confirm.
- **Return + ACK:** broker xác nhận đã xử lý nhưng không route vào queue theo `mandatory`; cần giải quyết routing, không chỉ retry ngẫu nhiên.
- **Timeout:** kết quả **chưa rõ**; nếu gửi lại phải chấp nhận khả năng message cũ đã vào queue.

Mỗi tình huống cần metric riêng, không gộp vào một counter `publishFailed` rồi làm mất thông tin gốc.

## 11. Transactional outbox: giữ dữ liệu publish qua lỗi process

Trong Order Service, một giao dịch thường bao gồm:

1. Ghi đơn hàng vào database.
2. Phát event `order.created` qua RabbitMQ.

Nếu làm tuần tự không có cơ chế bổ sung, có thể gặp lỗi ở giữa hai bước:

```text
COMMIT order DB thành công
           |
           X  process chết trước publish
           |
RabbitMQ chưa hề nhận event
```

**Publisher confirms chỉ bảo vệ/quan sát giai đoạn publish sau khi ứng dụng thực sự gửi.** Nó không tự sửa khoảng hở giữa việc commit đơn hàng và bước bắt đầu publish.

### 11.1. Mô hình outbox

```mermaid
flowchart LR
    O["Order Service"] --> TX["DB transaction:<br/>ghi order + outbox event"]
    TX --> DB[("Order DB / Outbox")]
    DB --> W["Outbox publisher<br/>đọc PENDING"]
    W -->|"basic.publish"| R{"RabbitMQ"}
    R -.->|"confirm ACK/NACK<br/>return"| W
    W -->|"đánh dấu SENT nếu xác nhận phù hợp"| DB
    R --> Q[("Billing queue")]
    Q --> C["Billing consumer<br/>idempotent"]
```

Ví dụ bảng outbox:

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(120) PRIMARY KEY,
    event_type VARCHAR(160) NOT NULL,
    exchange_name VARCHAR(180) NOT NULL,
    routing_key VARCHAR(180) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Trong **cùng một DB transaction**:

```sql
BEGIN;

INSERT INTO orders (order_id, status)
VALUES ('ord-9001', 'CREATED');

INSERT INTO outbox_events (
    event_id, event_type, exchange_name, routing_key, payload_json)
VALUES (
    'evt-1001',
    'commerce.order.created.v1',
    'lab.confirm.events',
    'commerce.order.created.v1',
    '{"eventId":"evt-1001","orderId":"ord-9001","schemaVersion":1}'
);

COMMIT;
```

**Giả định:** bảng `orders` tồn tại với các cột minh họa; đây là ví dụ SQL cho giao dịch, không phải migration đầy đủ của ứng dụng. Một outbox worker khác đọc record `PENDING`, publish và cập nhật trạng thái sau khi kiểm tra **confirm + returned-message** phù hợp.

### 11.2. Vẫn có thể phát trùng, nhưng không bỏ sót im lặng

```text
Outbox PENDING
    → publish eventId=evt-1001
    → broker nhận + ACK
    → worker chết trước khi update outbox SENT
    → worker mới đọc PENDING và publish lại evt-1001
```

Vì vậy outbox có thể chuyển bài toán từ **mất event không kiểm soát** sang **at-least-once publication có khả năng trùng**. Consumer phải idempotent theo `eventId` hoặc khóa nghiệp vụ:

```sql
CREATE TABLE processed_events (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    PRIMARY KEY (consumer_group, event_id)
);
```

Billing ghi dấu `(billing, evt-1001)` và tác dụng phụ lập hóa đơn trong **cùng DB transaction** khi khả thi. Khi nhận lại cùng event, Billing bỏ qua tác dụng phụ trùng và ACK delivery.

**Không dùng một dấu processed-event chung cho mọi consumer group** nếu điều đó khiến Billing xử lý xong thì Notification bị coi là đã xử lý. Mỗi nhóm có trách nhiệm nghiệp vụ độc lập.

### 11.3. State machine cho outbox publisher

| Trạng thái | Ý nghĩa | Bước tiếp |
|---|---|---|
| `PENDING` | Đã commit với nghiệp vụ, chưa được publish xác nhận | Worker lấy để gửi |
| `IN_FLIGHT` | Đã có lần publish/seqNo, đang chờ kết quả | Đợi confirm có timeout |
| `CONFIRMED` hoặc `SENT` | Broker ACK và không có return trái hợp đồng | Lưu thời điểm, trạng thái hoàn tất giai đoạn broker |
| `UNROUTABLE` | Message bị return | Cảnh báo và sửa topology, có thể park |
| `RETRY_SCHEDULED` | NACK hoặc UNKNOWN cần thử lại | Backoff, số lần thử và event ID ổn định |
| `DEAD_LETTERED/FAILED` | Quá ngưỡng, lỗi vĩnh viễn | Người vận hành điều tra, manual replay có kiểm soát |

**Không cập nhật `SENT` trước khi confirm phù hợp.** Với message bị `basic.return` nhưng broker vẫn ACK, không được ghi `SENT_TO_BILLING` khi queue Billing chưa hề nhận. Cần ghi trạng thái dựa trên điều kiện nghiệp vụ cụ thể về route.

### 11.4. Đồng thời nhiều outbox worker

Khi có nhiều outbox publisher instance, cần cơ chế claim/lease (ví dụ `SELECT ... FOR UPDATE SKIP LOCKED` ở PostgreSQL với transaction phù hợp) để tránh nhiều instance cùng publish một event quá thường xuyên. Tuy nhiên, lease hết hạn hoặc worker crash **vẫn có thể dẫn tới republish**; idempotency không được bỏ.

Lưu đầy đủ **routing key, exchange, payload/schema version, event ID và số lần thử** để có thể debug/replay khi một release thay đổi topology.

## 12. Độ bền, hiệu năng và giới hạn tải

### 12.1. Confirm ACK có thể đến trễ vì persistence

Với persistent message route tới durable queue, thời điểm confirm phụ thuộc cơ chế lưu trữ. Broker có thể **ghi theo batch** để tối ưu I/O, nên confirm latency có thể tăng đến hàng trăm mili giây dưới tải hoặc khi disk chậm. Với quorum queue, chi phí replication/quorum cũng ảnh hưởng.

Đừng đặt timeout quá thấp rồi coi mọi timeout là lỗi broker. Cần đo latency thực tế ở tải và topology production, đồng thời giới hạn lượng publish outstanding.

### 12.2. Classic, quorum và stream khác nhau ở bảo đảm dữ liệu

| Loại queue/đích | Liên hệ publisher confirms | Cần lưu ý |
|---|---|---|
| **Classic queue** | ACK phản ánh message được queue chấp nhận theo đặc tính/persistence được cấu hình | Một classic queue không tự có replication chịu lỗi node như quorum |
| **Quorum queue** | ACK theo quorum chấp nhận/xác nhận với leader | Cần số replica và cluster khỏe; không tạo exactly-once consumer |
| **RabbitMQ stream** | Có cơ chế lưu trữ/offset/replication của stream, confirm theo protocol/client áp dụng | Không đánh đồng với classic work queue; kiểm tra client/protocol và retention |
| **Transient/không durable** | Broker có thể ACK khi dữ liệu chưa có bảo đảm tồn tại sau restart | Không dùng ACK để suy ra đã lưu lâu dài |

**Quorum queue một node** không chứng minh chịu lỗi node; cần số node/replica phù hợp. Không bật quorum chỉ để chữa vấn đề publish sai exchange/routing key.

### 12.3. Confirm throughput và cửa sổ in-flight

Ví dụ nếu mỗi publisher chờ riêng một message mất trung bình 25 ms, throughput lý thuyết của **một luồng chờ tuần tự** sẽ bị giới hạn mạnh (không tính các biến số khác). Với batch hoặc async, có thể có nhiều publish in-flight và sử dụng đường mạng hiệu quả hơn.

Các yếu tố phải đo thay vì đoán:

- Tốc độ publish đầu vào và tốc độ confirm.
- **Confirm latency** p50/p95/p99, timeout, số NACK và số return.
- Số publish **outstanding**, tổng byte pending và tỷ lệ retry.
- Queue depth, consumer ack rate, quorum health, disk/memory alarms.
- Connection/channel churn, broker flow control và network RTT.
- Disk saturation và tác động của replication.

**Nguyên tắc:** giới hạn số message/byte in-flight, giảm tốc khi broker có flow control/alarms, không tạo retry storm khi broker đang bị quá tải.

### 12.4. Timeout và backoff

Một chính sách retry tối thiểu cần:

1. Giới hạn số lần thử và khoảng thời gian tổng cộng.
2. Exponential backoff có jitter để nhiều publisher không retry cùng thời điểm.
3. Giữ nguyên `eventId` cho cùng sự kiện nghiệp vụ.
4. Phân biệt **NACK**, **RETURN**, **UNKNOWN** và **topology error**.
5. Có hàng đợi/DB bền vững lưu những publish chưa giải quyết.
6. Cảnh báo và manual intervention khi quá ngưỡng.

Không republish trực tiếp từ Java Client confirm callback I/O; dành việc đó cho publishing worker đã được điều tiết.

## 13. Bảo mật và quan sát publisher confirms

### 13.1. Quyền tối thiểu và vhost

Một publisher ứng dụng thường cần:

- Quyền **write** trên named exchange mà nó được phép publish.
- Quyền tương ứng khi thực sự phải **declare exchange/queue/binding** (không cấp `configure` rộng nếu hạ tầng sở hữu topology).
- Virtual host đúng với queue/binding; exchange trùng tên ở vhost khác là tài nguyên khác.
- TLS khi đi qua mạng không tin cậy, credential/secrets quản lý riêng.

Không hardcode mật khẩu trong Java hoặc `application.yml` commit lên Git. Không đặt token, mật khẩu hoặc dữ liệu nhạy cảm vào routing key/headers dùng cho tracing.

### 13.2. Log correlation, không chỉ log câu “send OK”

Một log có ý nghĩa:

```json
{
  "service": "order-service",
  "eventId": "evt-1001",
  "exchange": "lab.confirm.events",
  "routingKey": "commerce.order.created.v1",
  "publisherChannel": "publisher-1",
  "publishSeqNo": 41,
  "confirm": "ACK",
  "returned": false,
  "outcome": "BROKER_CONFIRMED",
  "confirmLatencyMs": 37
}
```

**Không dùng `publishSeqNo` làm ID sự kiện toàn cục**: số này chỉ có phạm vi publisher channel, có thể bắt đầu lại trên channel mới. `eventId` hoặc correlation ID theo hợp đồng dùng để liên kết retry/consumer.

### 13.3. Bảng tín hiệu và hành động

| Tín hiệu tăng cao | Giả thuyết | Điều tra |
|---|---|---|
| Confirm timeout | Broker chậm, network, disk, quorum/recovery | Confirm latency, channel/connection, node health |
| Broker NACK | Lỗi nội bộ xử lý publish | Broker logs, tình trạng queue/cluster |
| `NO_ROUTE` / returns | Binding sai, queue chưa tạo, routing key đổi version | Exchange, queue, binding, alternate exchange |
| Lỗi `NOT_FOUND` channel | Publisher dùng exchange không tồn tại | Kiểm tra topology deploy và tên/vhost |
| Outstanding map tăng | Publisher nhanh hơn broker/queue | In-flight limit, backpressure, publish rate |
| Retry rate tăng | Timeout/returned/NACK, mạng chập chờn | Tách nguyên nhân và chống retry storm |
| Duplicate ở consumer | Retry publish hoặc redelivery trước consumer ACK | Event ID, processed-events table, DB transaction |
| Broker ACK nhưng Billing không thấy event | Thiếu binding Billing trong khi queue khác nhận | Kiểm tra tất cả subscription mong đợi |

**Không tạo ra metric từ nội dung nhạy cảm** trong body. Cần kiểm soát quyền đọc logs và DLQ vì các bản tin lỗi có thể chứa dữ liệu khách hàng.

## 14. Ma trận kiểm thử ranh giới xác nhận

| ID | Điều kiện | Kết quả cần kiểm chứng |
|---|---|---|
| T1 | Gửi persistent message vào durable queue có route | Broker ACK sau khi queue chấp nhận theo semantics phù hợp; không suy ra consumer đã xử lý |
| T2 | Named exchange tồn tại, routing key không khớp, `mandatory=true` | `basic.return` trước confirm; broker **vẫn có thể ACK** |
| T3 | Cũng không có route nhưng `mandatory=false` | Không có return; broker vẫn có thể ACK, message có thể bị bỏ |
| T4 | Exchange tồn tại, một trong ba queue được bind | Không return chỉ vì hai queue khác thiếu; phải kiểm tra topology |
| T5 | Publish vào exchange sai tên | Lỗi channel `NOT_FOUND`, không phải `NO_ROUTE` thông thường |
| T6 | Broker NACK một seqNo | Publisher đánh dấu NACK và bàn giao retry/điều tra riêng |
| T7 | Broker ACK `seqNo=9, multiple=true` | Mọi in-flight seqNo ≤ 9 trên channel đó được xác nhận |
| T8 | Broker ACK `seqNo=9, multiple=false` | Chỉ publish seqNo=9 được xác nhận |
| T9 | Hai publisher channel cùng có seqNo=1 | Tương quan mỗi publish với channel tương ứng |
| T10 | Confirm về khác thứ tự publish | Map seqNo xử lý đúng, không dựa vào thứ tự callback |
| T11 | Connection mất sau khi broker chấp nhận nhưng trước confirm | Publisher coi trạng thái UNKNOWN, retry có thể trùng |
| T12 | Outbox worker chết sau confirm, trước cập nhật trạng thái | Worker sau có thể gửi lại; consumer idempotent |
| T13 | Consumer ACK rồi Billing DB lỗi do thiết kế sai | Publisher confirm không phát hiện lỗi nghiệp vụ |
| T14 | Quorum queue mất node nhưng quorum còn hoạt động | Kiểm tra confirms và trạng thái cluster theo cấu hình replica |
| T15 | Quorum mất khả năng đạt điều kiện xác nhận | Đo timeout/NACK/flow control, không giả định broker ACK đúng hạn |
| T16 | Publisher gửi cùng `eventId` hai lần có confirms | RabbitMQ không tự deduplicate mọi publish theo `messageId` |
| T17 | `return` và confirm được Spring correlation đúng ID | `CorrelationData.getReturned()` có dữ liệu trước future ACK trong điều kiện cấu hình phù hợp |
| T18 | Publisher gửi quá nhanh làm outstanding tăng | In-flight cap/backpressure ngăn tăng memory không kiểm soát |

**Cách tổ chức lab:** chỉ dùng vhost/queue thử nghiệm; không chủ động ngắt broker production, xóa queue có dữ liệu hay làm mất quorum cluster đang phục vụ ứng dụng thật. Những trường hợp gây lỗi node/connection nên kiểm thử trong **cluster lab cô lập** hoặc dùng mô phỏng có kiểm soát.

### 14.1. Quan sát với RabbitMQ CLI

Với container `rabbitmq-lab` và vhost `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type messages_ready messages_unacknowledged consumers
docker exec rabbitmq-lab rabbitmqctl list_channels connection number confirm consumer_count
```

`list_channels` có thể giúp kiểm tra channel đã bật confirm mode, tùy trường thông tin/phiên bản RabbitMQ. Kết quả `messages_ready` có thể bằng 0 nếu consumer đã nhận/ACK nhanh; không dùng snapshot queue depth làm bằng chứng duy nhất rằng publisher không gửi.

## 15. Bài tập thực hành

### Bài 1 — Phân biệt broker ACK và consumer ACK

Vẽ hai mũi tên tín hiệu:

1. Broker ACK publish `evt-1001` về Order Service.
2. Billing Service ACK delivery `evt-1001` về RabbitMQ.

**Câu hỏi:** Có bắt buộc hai số tag bằng nhau không? Vì sao Order Service nhận confirm không chứng minh hóa đơn đã được ghi?

**Đáp án gợi ý:** Không. Publish sequence number thuộc publisher channel, delivery tag thuộc consumer channel, hai tín hiệu độc lập. Broker không kiểm tra database Billing.

### Bài 2 — Tính trạng thái bản ghi in-flight

Publisher channel gửi các seqNo `1, 2, 3, 4, 5`. Broker phản hồi lần lượt:

```text
basic.ack(2, multiple=false)
basic.ack(4, multiple=true)
basic.nack(5, multiple=false)
```

**Đáp án:** sau ACK thứ nhất, còn `{1,3,4,5}`; sau ACK `multiple=true` đến 4, còn `{5}`; sau NACK seqNo 5 không còn in-flight nhưng phải đưa message tương ứng sang luồng xử lý lỗi/retry.

### Bài 3 — Publish không có route nhưng vẫn ACK

Tạo một topic exchange với binding `commerce.order.created.v1`. Publish `warehouse.stock.low.v1` với `mandatory=true`, bật callback return và confirms.

**Quan sát mong đợi:** broker có thể gửi `basic.return(NO_ROUTE)` trước confirm ACK. **Không** in “message đã đến Billing” chỉ vì ACK.

### Bài 4 — Thử timeout ở publisher

Trong lab cô lập, giả lập publisher mất kết nối sau khi gửi message nhưng trước khi nhận confirm. Khi khởi động lại, outbox worker gửi lại cùng `eventId`. Consumer lưu `(consumer_group,eventId)` với unique key.

**Kết quả mong đợi:** message có thể bị publish/consume hai lần, nhưng **hóa đơn chỉ được tạo một lần**. Ghi rõ thời điểm nào publisher không thể biết kết quả chính xác.

### Bài 5 — So sánh ba chiến lược confirm

Publish N message có `eventId` khác nhau:

- Chờ confirm sau **từng** message.
- Gửi theo **batch** 50 hoặc 100 message, rồi chờ.
- Dùng **async callback** cùng in-flight giới hạn.

Đo total publish time, ACK latency, outstanding count và số lỗi. **Không coi một benchmark nhỏ là số liệu hiệu năng production** vì còn phụ thuộc disk, mạng, queue type và cấu hình broker.

### Bài 6 — Spring `CorrelationData`

Với `publisher-confirm-type=correlated`, `publisher-returns=true` và `template.mandatory=true`, gửi hai event ID riêng:

1. Event có binding đúng.
2. Event không có binding khớp.

**Đáp án gợi ý:** lần một có confirm ACK, `getReturned()==null`; lần hai có thể ACK nhưng `getReturned()!=null`. Đảm bảo từng `CorrelationData` có ID duy nhất để nhận kết quả đúng lần gửi.

### Bài 7 — Mất riêng subscription của Billing

Một named topic exchange route tới queue Notification và Analytics; binding Billing bị gỡ.

**Câu hỏi:** chỉ dùng confirms + mandatory returns đã đủ phát hiện Billing thiếu message chưa?

**Đáp án:** Chưa. Vì vẫn có queue khác nhận, broker có thể ACK và không return. Cần kiểm thử topology, giám sát binding/queue và hợp đồng consumer group.

## 16. Câu hỏi ôn tập nhanh

**Câu 1.** Gọi `basicPublish` xong mà không có exception có chứng minh broker đã ghi bền vững message không?

**Đáp án:** Không. Phải xử lý publisher confirms và bảo đảm queue/message được cấu hình bền vững phù hợp.

**Câu 2.** Publisher confirms bật ở cấp connection hay channel?

**Đáp án:** **Channel**. Gọi `confirmSelect()` trên mỗi channel publisher cần theo dõi.

**Câu 3.** Broker gửi `basic.ack` về publisher có nghĩa Billing đã ACK delivery chưa?

**Đáp án:** Không. Hai cơ chế xác nhận độc lập.

**Câu 4.** `multiple=true` trong publisher confirm có nghĩa gì?

**Đáp án:** ACK/NACK mọi publish outstanding có seqNo không vượt quá mốc trên **cùng publisher channel**.

**Câu 5.** Message không route được với `mandatory=true` có thể vẫn nhận confirm ACK không?

**Đáp án:** Có. Broker đã xử lý quyết định không có queue đích; `basic.return` mới giúp báo trạng thái không route.

**Câu 6.** `basic.return` có chứng minh message không tới **bất kỳ** queue nào không?

**Đáp án:** Nó là tín hiệu không định tuyến được theo `mandatory` và đường xử lý áp dụng. Nếu có alternate exchange/route khác, cần đánh giá topology thực tế.

**Câu 7.** Publish timeout có đồng nghĩa broker chưa nhận message?

**Đáp án:** Không. Kết quả có thể UNKNOWN; retry phải chấp nhận khả năng trùng.

**Câu 8.** Publisher seqNo có dùng làm `eventId` qua reconnect được không?

**Đáp án:** Không. SeqNo chỉ gắn với publisher channel; event ID phải do hợp đồng ứng dụng tạo ổn định.

**Câu 9.** Confirm có bảo đảm mọi consumer group đều có message không?

**Đáp án:** Không. Nếu chỉ một số queue được route, confirm/return không chỉ ra nhóm nào còn thiếu.

**Câu 10.** Vì sao outbox vẫn cần idempotent consumer?

**Đáp án:** Worker có thể gửi và nhận ACK từ broker nhưng chết trước khi ghi `SENT`, sau đó gửi lại.

**Câu 11.** Có nên publish lại trực tiếp trong callback confirm của Java Client không?

**Đáp án:** Không nên. Callback có thể chạy trên thread I/O; đưa việc retry sang publishing worker có kiểm soát.

**Câu 12.** Khi nào nên dùng async confirms thay vì chờ từng message?

**Đáp án:** Khi cần throughput lớn hoặc nhiều in-flight; đổi lại phải quản lý sequence correlation, pending, timeout và backpressure.

## 17. Tài liệu tham khảo

Cần đối chiếu phiên bản RabbitMQ và thư viện đang sử dụng, đặc biệt khi dùng quorum queues, Spring AMQP và cơ chế callback:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): giới hạn ACK/NACK, thứ tự confirm, `mandatory`/return, persistence và quorum.
- [RabbitMQ — Reliable Publishing with Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): `confirmSelect`, từng message, batch, asynchronous confirms, sequence number.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): channel errors, mandatory returns và behavior khi exchange không tồn tại.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): message safety, retry/retransmit và deduplication.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, xác nhận và tính sẵn sàng khi lỗi node.
- [Spring AMQP — RabbitTemplate và Correlated Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, confirm callbacks, returns và scoped operations.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory` và publisher confirms/returns.

## 18. Tổng kết

**Publisher confirms** xác nhận **ranh giới từ publisher tới RabbitMQ**, không xác nhận consumer đã xử lý nghiệp vụ. Khi publisher bật `confirm.select` trên channel, broker dùng `basic.ack` hoặc `basic.nack` kèm publish sequence number và cờ `multiple` để phản hồi những lần gửi. Với persistent message ở durable queue hoặc quorum queue, thời điểm ACK phụ thuộc việc queue chấp nhận và bảo đảm lưu trữ/replication tương ứng; còn message không route được **vẫn có thể nhận ACK**.

Để phát message đáng tin cậy, hãy phối hợp **publisher confirms với `mandatory`/`basic.return`, cấu hình exchange–queue–binding đúng, xử lý trạng thái UNKNOWN, retry/backoff, transactional outbox và consumer idempotency**. Với Java Client hoặc Spring AMQP, chọn xác nhận đồng bộ/batch/async theo throughput và khả năng vận hành; giám sát confirm latency, returns, NACK, in-flight, queue backlog, quorum health, phân quyền và giới hạn tài nguyên. Mục tiêu là biết chính xác **điều gì đã được broker xác nhận** và không nhầm tín hiệu đó với việc **cả hệ thống đã hoàn thành nghiệp vụ**.
