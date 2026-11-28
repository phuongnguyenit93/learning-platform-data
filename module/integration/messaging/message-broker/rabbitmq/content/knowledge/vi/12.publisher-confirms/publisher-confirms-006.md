# `basic.ack`, `basic.nack` và cờ `multiple` trong publisher confirms

Một publisher gửi message vào RabbitMQ bằng `basic.publish`, nhưng việc hàm Java trả về không có ngoại lệ **không tự chứng minh broker đã xử lý lần publish đó**. Publisher confirmations (*publisher confirms*) là cơ chế để broker báo lại kết quả của những message được publish trên một AMQP channel. Hai tín hiệu quan trọng là **`basic.ack`** và **`basic.nack`**; cả hai có **delivery tag** và **cờ `multiple`**. Hiểu sai `multiple` có thể khiến ứng dụng đánh dấu nhầm hàng loạt message là đã gửi thành công, retry thiếu event hoặc gây duplicate khó kiểm soát.

Bài học thuộc chương **Xác nhận xuất bản** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Nội dung nối cơ chế publisher confirms với định tuyến exchange–queue–binding, ứng dụng Java/Spring AMQP, consumer acknowledgements, retry/dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành RabbitMQ cluster.

Sau bài này, bạn có thể:

- Phân biệt **publisher `basic.ack/basic.nack`** với **consumer `basic.ack/basic.nack`**, dù tên method giống nhau.
- Giải thích **publisher sequence number**, phạm vi **channel**, ý nghĩa của `deliveryTag` và `multiple=false/true`.
- Tính chính xác những message nào được xác nhận khi các ACK/NACK đơn lẻ và dạng gộp đến xen kẽ.
- Viết Java Client dùng **asynchronous publisher confirms** và cấu trúc `ConcurrentSkipListMap` để quản lý publish chưa xác nhận.
- Hiểu cách Spring AMQP ánh xạ confirms vào `CorrelationData` thay vì buộc code nghiệp vụ tự xử lý `multiple`.
- Phân biệt **confirm ACK**, **mandatory return**, **publish chưa rõ kết quả**, **consumer ACK** và kết quả nghiệp vụ.
- Thiết kế retry/outbox/idempotency, giám sát confirm latency và xử lý connection/channel failure mà không mất event.

## 1. Publisher confirm nằm ở đâu trong đường gửi message?

Một publisher gửi `basic.publish(exchange, routingKey, ...)`. Exchange định tuyến theo loại exchange và binding; một message có thể tới một queue, nhiều queue hoặc không tới queue nào. Khi **confirm mode** được bật trên channel, broker dùng `basic.ack` hoặc `basic.nack` để báo kết quả xử lý **publish** cho client.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    P->>R: confirm.select
    R-->>P: confirm.select-ok
    P->>R: basic.publish(seq=1)
    R->>Q: Exchange route message
    R-->>P: basic.ack(tag=1, multiple=false)
    Q->>C: basic.deliver(message)
    C-->>R: basic.ack(delivery tag consumer)
```

**Hai mũi tên `basic.ack` trong sơ đồ không cùng nghĩa**:

- **Broker → publisher:** `basic.ack` trong confirm mode cho biết broker đã xác nhận một hoặc nhiều publish trên **publisher channel**.
- **Consumer → broker:** `basic.ack` trong manual acknowledgement mode xác nhận delivery mà consumer đã xử lý trên **consumer channel**.

Tín hiệu xác nhận publish **không phải thông báo consumer đã đọc, commit DB hoặc ACK message**. Hai luồng xác nhận độc lập; không nên suy rằng publisher sequence number bằng consumer delivery tag.

### Ba tầng kết quả cần tách riêng

| Tầng | Cơ chế | Cho biết điều gì? | Không chứng minh |
| --- | --- | --- | --- |
| **Định tuyến** | Exchange, binding, `mandatory` và `basic.return` | Message có/không có đường đến queue theo quy tắc của broker | Consumer đã xử lý |
| **Xác nhận publish** | Publisher confirm `basic.ack/basic.nack` | Broker báo kết quả xử lý lần publish trên channel | Message luôn route được, hoặc transaction nghiệp vụ thành công |
| **Xác nhận delivery** | Consumer `basic.ack/basic.nack/basic.reject` | Delivery trên một queue được consumer xác nhận/từ chối | Các queue/consumer khác đã hoàn tất |

Một publish **không route tới queue nào** vẫn có thể nhận **publisher confirm ACK** nếu broker đã xử lý publish theo quy tắc của nó. Nếu cần phát hiện điều này, phải bật `mandatory=true` và theo dõi `basic.return` hoặc cơ chế routing thay thế như alternate exchange, không chỉ kiểm tra ACK.

## 2. Bật confirm mode với `confirm.select`

Publisher confirms là khả năng mở rộng của RabbitMQ trên giao thức AMQP 0-9-1. Client bật cho **từng channel** bằng `confirm.select`; RabbitMQ phản hồi `confirm.select-ok`. Trong Java Client:

```java
try (Channel channel = connection.createChannel()) {
    channel.confirmSelect();
    channel.basicPublish(
            "orders.events", "orders.created",
            true, properties, body);
    // Tiếp theo phải chờ confirm hoặc dùng callback.
}
```

**Phải bật `confirmSelect()` trước khi publish những message cần theo dõi.** Mỗi channel bật confirm có **chuỗi số thứ tự publish**, bắt đầu từ 1 và tăng khi publish trên channel đó. Client có thể lấy **sequence number của publish kế tiếp** trước khi gọi `basicPublish`:

```java
long seq = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, mandatory, props, body);
```

`seq` không được truyền vào body/properties; đó là số thứ tự do client và broker sử dụng **trong confirm mode trên channel**. Nó không phải event ID toàn cục, không được lưu như business key, và không ổn định sau khi publisher mở một channel khác.

### Channel là ranh giới quan trọng

Giả sử:

```text
Channel A (confirm mode):
    publish sequence: 1, 2, 3, 4 ...

Channel B (confirm mode):
    publish sequence: 1, 2, 3, 4 ...
```

Khi broker gửi `basic.ack(deliveryTag=3, multiple=true)` **trên channel A**, nó **chỉ** xác nhận publish trong phạm vi channel A. Nó không chạm tới các publish có seq 1–3 của channel B, dù số thứ tự trùng nhau.

Vì vậy, trong hệ thống đa channel, khóa ánh xạ pending publish phải là **(channel identity, sequence number)** hoặc mỗi channel có pending map riêng. Không lưu mọi seq vào một map chung chỉ dùng số `long` nếu có nhiều channel.

### `waitForConfirms` không thay đổi ý nghĩa ACK/NACK

Java Client có API đồng bộ `waitForConfirms(...)` và `waitForConfirmsOrDie(...)` để chờ những publish chưa được xác nhận trên channel. Những API này **tổng hợp kết quả** để việc gọi đơn giản hơn; ở cấp giao thức, broker vẫn dùng `basic.ack` hoặc `basic.nack` cùng delivery tag và `multiple`.

Với throughput cao, không nên chờ confirm **sau từng publish** nếu không có lý do cụ thể: một request/round-trip chờ xác nhận cho mỗi message có thể làm throughput thấp hơn nhiều so với **batch** hoặc **asynchronous callbacks**.

## 3. `basic.ack` của publisher nghĩa là gì?

Khi broker phát `basic.ack` trong confirm mode, nó xác nhận publish hoặc một tập publish mà `deliveryTag` và `multiple` chỉ ra. Broker đã hoàn tất công việc cần thiết để **chấp nhận publish** theo ngữ nghĩa exchange/queue và đặc điểm bền vững liên quan.

Đối với message được route tới queue durable, confirm liên hệ với cơ chế ghi/replication của loại queue. Với quorum queue, việc xác nhận chịu ảnh hưởng của quorum/consensus. **Không suy ra mọi confirm ACK đều có cùng độ trễ hoặc độ bền bất kể queue type**, và không suy ra ACK có nghĩa consumer xử lý xong.

Ví dụ:

```text
basic.ack(deliveryTag=7, multiple=false)
=> Xác nhận publish có sequence number 7 trên channel đó.

basic.ack(deliveryTag=7, multiple=true)
=> Xác nhận mọi publish CHƯA ĐƯỢC XÁC NHẬN
   có sequence number <= 7 trên channel đó.
```

Với `multiple=true`, phạm vi là **prefix của các publish chưa được giải quyết**, không phải mọi số trong mọi channel hay những message ở consumer. Các sequence đã xử lý bằng confirm trước đó **không được “xác nhận lần hai” ở cấp ứng dụng**.

### `basic.ack` không xác nhận route thành công

Giả sử topic exchange `orders.events` chỉ có binding `orders.created`. Publisher gửi `orders.cancelled` vào exchange tồn tại:

- `mandatory=false`: broker có thể loại bỏ message không route được và **vẫn gửi confirm ACK**.
- `mandatory=true`: broker có thể gửi `basic.return(312 NO_ROUTE)` rồi **confirm ACK** cho publish đó.
- Nếu có alternate exchange route được tới queue khác, hành vi return phụ thuộc kết quả routing cuối.

Muốn đánh dấu event “đã tới ít nhất một queue”, phải xử lý **cả return và confirm**, không chỉ ACK.

## 4. `basic.nack` của publisher nghĩa là gì?

Trong confirm mode, `basic.nack` là tín hiệu **broker không thể xác nhận xử lý publish thành công**. Nó tương đối hiếm trong đường vận hành bình thường, nhưng có thể xuất hiện khi broker gặp vấn đề nội bộ ở tầng xử lý message. Publisher nên coi NACK là **kết quả âm của publish attempt**, ghi nhận nguyên nhân/metrics và xử lý lại có kiểm soát.

```text
basic.nack(deliveryTag=12, multiple=false)
=> Publish seq 12 bị NACK.

basic.nack(deliveryTag=12, multiple=true)
=> Mọi publish còn PENDING có seq <= 12 trên channel bị NACK.
```

**Không nhầm với consumer NACK:**

| Khía cạnh | Publisher confirm NACK | Consumer NACK |
| --- | --- | --- |
| Chiều tín hiệu | **Broker → publisher** | **Consumer → broker** |
| Đối tượng | Publish attempt trên publisher channel | Delivery trên consumer channel |
| `deliveryTag` | Publish sequence number | Delivery tag của message được giao |
| `multiple=true` | Áp dụng cho những publish pending có seq nhỏ hơn hoặc bằng tag | Áp dụng cho các delivery chưa ACK trên channel trong phạm vi tag |
| `requeue` | **Không có trường requeue trong publisher NACK** | Có thể truyền `requeue=true/false` |
| Hệ quả | Publisher phải phân loại/retry/đối soát | Broker requeue hoặc dead-letter/drop delivery tùy cấu hình |

Không viết logic “publisher NACK thì broker tự đưa message vào DLQ”, bởi dead-letter thường phát sinh **từ queue** sau một sự kiện/điều kiện dead-letter. Nếu publisher NACK mà event cần gửi lại, trách nhiệm giữ và retry **ý định publish** thuộc về producer/outbox.

## 5. `multiple=false` và `multiple=true`: đọc một cách máy móc

Trong cả publisher `basic.ack` và publisher `basic.nack`, cờ `multiple` cho biết phạm vi số thứ tự được áp dụng.

| `multiple` | Ý nghĩa | Ví dụ khi `deliveryTag=5` |
| --- | --- | --- |
| `false` | Chỉ kết quả của **publish seq 5** | Đánh dấu `pending[5]` thành ACK hoặc NACK |
| `true` | Kết quả cho **mọi publish còn pending có seq ≤ 5** trên channel | Giải quyết `pending[1..5]`, bỏ qua những seq đã được confirm trước |

**Cẩn thận với từ “mọi”:** đây là **mọi publish chưa được xác nhận trong phạm vi channel**, không phải tất cả message được gửi trong ứng dụng, không phải tất cả queue, và không phải mọi lần publish ở channel khác.

### Ví dụ 1 — ACK gộp đơn giản

Client lần lượt gửi 5 publish trên một channel:

```text
Ban đầu:
  seq:       1   2   3   4   5
  pending:   Y   Y   Y   Y   Y

Broker: basic.ack(tag=3, multiple=true)

Sau callback:
  seq:       1   2   3   4   5
  pending:   N   N   N   Y   Y
  result:   ACK ACK ACK  -   -
```

Client không nên chỉ xóa `pending[3]`: seq 1 và 2 cũng đã được ACK. Nếu quên xóa chúng, một bộ đếm pending có thể tăng giả và làm ứng dụng timeout/retry những event đã được broker xác nhận.

### Ví dụ 2 — ACK riêng lẻ, rồi ACK gộp

```text
Pending ban đầu: {1, 2, 3, 4, 5, 6}

1) basic.ack(tag=4, multiple=false)
   => ACK riêng seq 4
   Pending: {1, 2, 3, 5, 6}

2) basic.ack(tag=5, multiple=true)
   => ACK mọi seq còn pending <= 5
   => ACK seq 1, 2, 3, 5 (không ACK lại seq 4)
   Pending: {6}

3) basic.ack(tag=6, multiple=false)
   => ACK seq 6
   Pending: {}
```

Đây là lý do một `ConcurrentSkipListMap` hoặc cấu trúc ordered map phù hợp giúp xử lý nhanh các khoảng đầu của pending sequence.

### Ví dụ 3 — ACK và NACK xen kẽ

```text
Pending ban đầu: {1, 2, 3, 4, 5, 6, 7}

basic.ack(tag=3, multiple=true)
=> confirmed: {1, 2, 3}
=> pending:   {4, 5, 6, 7}

basic.ack(tag=5, multiple=false)
=> confirmed thêm: {5}
=> pending:       {4, 6, 7}

basic.nack(tag=7, multiple=true)
=> nacked:  {4, 6, 7}
=> pending: {}

Tổng:
  ACKED = {1, 2, 3, 5}
  NACKED = {4, 6, 7}
```

Ứng dụng phải dựa vào **những entry còn pending** tại thời điểm callback. Nếu xử lý NACK(tag 7, multiple=true) bằng cách đánh dấu cả seq 1–7 thành NACK, hệ thống sẽ tự tạo mâu thuẫn và gửi lại cả các event đã ACK.

### Các confirm có thể xuất hiện không theo thứ tự bạn chờ

Khi broker route tới nhiều queue hoặc có các đường ghi/replication với độ trễ khác nhau, confirm cho những publish riêng lẻ **không nhất thiết đến theo đúng thứ tự publish**. Ví dụ seq 5 có thể được ACK riêng trước khi seq 4 được xác nhận. Cờ `multiple=true` cho phép broker gộp xác nhận cho một dải đã đủ điều kiện.

**Đừng triển khai một hàng chờ FIFO mà chỉ pop phần tử đầu khi nhận bất kỳ confirm nào.** Phải đọc `deliveryTag` và `multiple` rồi xác định chính xác tập pending được giải quyết.

## 6. Minh họa bằng sơ đồ trạng thái của pending map

```mermaid
flowchart TD
    PUB["Publisher gọi basic.publish"] --> SEQ["Lấy seq và lưu pending[seq]"]
    SEQ --> WAIT["Chờ confirm callback hoặc timeout"]
    WAIT --> ACK{"basic.ack?"}
    ACK -->|"Có"| MULTI_A{"multiple?"}
    MULTI_A -->|"false"| ONEA["ACK đúng pending[tag]"]
    MULTI_A -->|"true"| RANGEA["ACK mọi pending seq ≤ tag"]
    ACK -->|"Không: basic.nack"| MULTI_N{"multiple?"}
    MULTI_N -->|"false"| ONEN["NACK đúng pending[tag]"]
    MULTI_N -->|"true"| RANGEN["NACK mọi pending seq ≤ tag"]
    WAIT -->|"Mất connection / deadline"| UNKNOWN["UNKNOWN cho các entry chưa có kết quả"]
    ONEA --> DONE["Cập nhật outbox / metrics"]
    RANGEA --> DONE
    ONEN --> RETRY["Retry có giới hạn"]
    RANGEN --> RETRY
    UNKNOWN --> RETRY
```

Sơ đồ cố ý tách **kết quả của một publish attempt** khỏi **trạng thái business event**. Một event có thể phải gửi lại nếu kết quả UNKNOWN, nhưng event ID **không đổi** để consumer nhận ra duplicate.

## 7. Java Client: ví dụ đồng bộ để bắt đầu

Nếu throughput thấp và muốn hiểu confirm mode trước, có thể gửi **một message** và đợi xác nhận đồng bộ:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class OneConfirmedPublish {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Demo dùng default exchange và một queue đã khai báo.
            channel.queueDeclare("publisher.confirm.demo", true, false, false, null);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId("evt-1001")
                    .build();

            channel.confirmSelect();

            byte[] body = "{\"eventId\":\"evt-1001\"}"
                    .getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                    "", "publisher.confirm.demo", false, props, body);

            // Chờ tất cả outstanding publishes trên channel, không chỉ
            // một phương thức publish ở mức giao thức.
            channel.waitForConfirmsOrDie(5_000L);
            System.out.println("Broker has confirmed the publish attempt");
        }
    }
}
```

Đây là demo tối giản: cần broker thử nghiệm có vhost/credentials phù hợp. Queue `publisher.confirm.demo` được khai báo trước nên đường route qua default exchange đã rõ, nhưng code dùng `mandatory=false` và không minh họa returns. Khi triển khai hệ thống thực, dùng `mandatory=true` và return callback hoặc cơ chế tương đương để phát hiện unroutable. Kết quả confirm **không chứng minh consumer đã commit**.

### Hạn chế của chờ đồng bộ từng message

Nếu mỗi lần publish đều chờ confirm riêng, số lần publish/giây có thể bị giới hạn mạnh bởi round-trip và thời gian broker xử lý. Một lựa chọn trung gian là **publish một batch** rồi chờ `waitForConfirmsOrDie(timeout)`:

```java
channel.confirmSelect();
for (JobEvent event : eventsInBatch) {
    channel.basicPublish(
            "orders.events", event.routingKey(), true,
            event.properties(), event.body());
}
channel.waitForConfirmsOrDie(5_000L);
```

`JobEvent` là kiểu dữ liệu giả định do ứng dụng định nghĩa. Với batch wait, nếu có NACK hoặc timeout, **không dễ xác định event nào thành công chỉ từ lời gọi tổng hợp**; cần thiết kế quản lý pending/attempt để retry an toàn. Không mặc định retry nguyên batch là “không có duplicate”.

## 8. Java Client: asynchronous confirms và xử lý `multiple` đúng

Ở ứng dụng throughput cao, nên theo dõi mỗi publish bằng **sequence number**, đăng ký callback ACK/NACK và lưu các publish chưa giải quyết vào map theo thứ tự. Một lựa chọn là `ConcurrentSkipListMap<Long, PendingPublish>` vì có thể duyệt `headMap(tag, true)` cho trường hợp `multiple=true`.

Ví dụ sau đầy đủ trọng tâm **confirm ACK/NACK**, chạy với RabbitMQ Java Client phiên bản hỗ trợ `ConfirmCallback`. Nó không đưa nghiệp vụ retry vào network callback; callback chỉ thu thập kết quả. Mục tiêu là giải thích đúng `multiple`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConfirmCallback;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AsyncPublisherConfirmsDemo {
    private static final class PendingPublish {
        final String eventId;
        PendingPublish(String eventId) { this.eventId = eventId; }
    }

    private static void complete(
            long tag,
            boolean multiple,
            String result,
            ConcurrentNavigableMap<Long, PendingPublish> pending,
            CountDownLatch resolved) {

        if (multiple) {
            // Chỉ xử lý những entry CÒN PENDING có seq <= tag.
            ConcurrentNavigableMap<Long, PendingPublish> prefix =
                    pending.headMap(tag, true);

            for (Map.Entry<Long, PendingPublish> e : prefix.entrySet()) {
                // remove(key,value) tránh resolve trùng một entry
                // nếu hệ thống có callbacks/race cạnh tranh.
                if (pending.remove(e.getKey(), e.getValue())) {
                    System.out.printf("%s seq=%d eventId=%s%n",
                            result, e.getKey(), e.getValue().eventId);
                    resolved.countDown();
                }
            }
        } else {
            PendingPublish item = pending.remove(tag);
            if (item != null) {
                System.out.printf("%s seq=%d eventId=%s%n",
                        result, tag, item.eventId);
                resolved.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare("async.confirms.demo", true, false, false, null);
            channel.confirmSelect();

            ConcurrentNavigableMap<Long, PendingPublish> pending =
                    new ConcurrentSkipListMap<>();

            List<String> eventIds = new ArrayList<>();
            for (int i = 1; i <= 10; i++) {
                eventIds.add("evt-demo-" + i);
            }
            CountDownLatch resolved = new CountDownLatch(eventIds.size());

            ConfirmCallback onAck = (tag, multiple) ->
                    complete(tag, multiple, "ACK", pending, resolved);
            ConfirmCallback onNack = (tag, multiple) ->
                    complete(tag, multiple, "NACK", pending, resolved);

            channel.addConfirmListener(onAck, onNack);

            // Demo: CHỈ MỘT thread publish trên channel này.
            for (String eventId : eventIds) {
                long seq = channel.getNextPublishSeqNo();
                pending.put(seq, new PendingPublish(eventId));

                byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);
                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .deliveryMode(2)
                                .build();

                channel.basicPublish(
                        "", "async.confirms.demo", false, properties, body);
            }

            boolean allResolved = resolved.await(10, TimeUnit.SECONDS);
            if (!allResolved) {
                System.err.println("UNKNOWN: chưa có kết quả cho "
                        + pending.size() + " publish(s)");
                // Production: giữ các event chưa có bằng chứng trong outbox.
                // Không khẳng định những event pending chưa đến broker.
            }
        }
    }
}
```

### Đọc kỹ các chi tiết quan trọng trong ví dụ

1. `channel.confirmSelect()` được gọi **trước publish**.
2. `getNextPublishSeqNo()` được gọi **ngay trước** `basicPublish` và lưu mapping `seq → eventId`.
3. `ConfirmCallback` nhận `deliveryTag` và `multiple`. Nếu `multiple=false`, code chỉ xóa `pending[tag]`; nếu `true`, code duyệt mọi `pending.seq ≤ tag`.
4. `remove(key, value)` giúp một entry chỉ được xử lý một lần trong callback, kể cả khi có thao tác đồng thời. Không dùng `pending.clear()` khi chỉ có ACK cho một prefix.
5. `CountDownLatch` chỉ phục vụ **lab**; kết quả `NACK` vẫn được xem là “callback đã trả lời”, **không phải publish thành công**. Code thực tế phải lưu ACK/NACK/UNKNOWN theo từng attempt.
6. Code sử dụng **default exchange + queue khai báo trước**, nên minh họa đơn giản tập trung vào confirms. Không nên suy `mandatory=false` và thiếu return callback là đủ cho luồng production.
7. Nếu `basicPublish` ném exception hoặc channel chết giữa vòng gửi, mapping chưa có confirm có thể là **UNKNOWN**. Demo không ghi outbox bền vững; cần bổ sung nếu không chấp nhận mất event.
8. Callback confirm không nên thực hiện DB transaction chậm, gọi network blocking hoặc **publish lại ngay trên chính channel trong callback**. Hãy chuyển trạng thái sang queue xử lý nội bộ/outbox worker để không chặn I/O dispatch và tránh deadlock.

### Về thread safety của `Channel`

RabbitMQ Java Client `Channel` không nên được dùng đồng thời bởi nhiều publishing thread mà không có cơ chế điều phối phù hợp. Điều này có thể làm sequence number và frame publish đan xen, khiến việc mapping seq → event trở nên sai hoặc phát sinh lỗi protocol. Ví dụ trên cố ý sử dụng **một thread publish một channel**, còn callback chỉ cập nhật map concurrent.

Nếu ứng dụng cần nhiều publisher thread, hãy thiết kế **channel riêng theo worker**, pool channel đúng cách hoặc một hàng đợi gửi do một publisher thread quản lý. Mỗi channel có **pending map và sequence riêng**.

## 9. Khi callback đến không theo thứ tự, xử lý thế nào?

Một lập trình viên có thể nhầm rằng cứ mỗi publish sẽ có **một ACK riêng**, đến tuần tự theo số 1, 2, 3,... Không nhất thiết vậy. Ví dụ:

```text
Publisher sends:
  seq 1 -> event A
  seq 2 -> event B
  seq 3 -> event C
  seq 4 -> event D
  seq 5 -> event E

Broker callbacks:
  ACK(tag=3, multiple=false)     -> chỉ C
  ACK(tag=2, multiple=true)      -> A, B
  NACK(tag=5, multiple=false)    -> chỉ E
  ACK(tag=4, multiple=false)     -> chỉ D
```

Kết quả: A, B, C, D được ACK; E được NACK. Không được dùng một biến `lastAckedSeq=4` rồi suy rằng tất cả seq ≤ 4 được ACK nếu trước đó broker chỉ gửi ACK đơn lẻ cho seq 3 và chưa gửi ACK cho 1,2. Chỉ khi **`multiple=true`** mới được giải quyết cả prefix pending.

Tương tự, khi nhận `NACK(tag=10, multiple=true)`, client chỉ được đánh dấu **những publish còn pending seq ≤ 10** là NACK. Những seq trước đó đã được ACK không thay đổi kết quả.

### Phân biệt bộ đếm metrics với dữ liệu nghiệp vụ

Nếu callback `basic.ack(tag=100, multiple=true)`, đó **không có nghĩa có đúng 100 message vừa được ACK**. Có thể trước callback đã có 97 publish được xử lý riêng, chỉ còn ba pending sequence ≤ 100. Số publish newly acknowledged là **số entry được remove thành công khỏi pending map**, không phải giá trị của `deliveryTag`.

## 10. `basic.return` và `mandatory`: ACK nhưng message không đến queue

Đây là nguồn sai sót khác thường gặp khi đánh dấu publish thành công.

Giả sử:

```text
Exchange: orders.events (topic)
Queue:    billing.orders
Binding:  orders.created

Publisher:
  routingKey = orders.cancelled
  mandatory  = true
```

Không có queue nào khớp `orders.cancelled` theo topology minh họa. Broker có thể gửi:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(mandatory=true, seq=8)
    R->>R: Không có queue đích
    R-->>P: basic.return(312 NO_ROUTE)
    R-->>P: basic.ack(tag=8, multiple=false)
    Note over P: ACK cho xử lý publish, nhưng message đã bị return
```

Vì vậy:

- **ACK không thay thế return.** Một publish được broker xác nhận xử lý nhưng có thể không route đến queue.
- **Return không đồng nghĩa publisher NACK.** Broker có thể return trước rồi vẫn ACK.
- **Mandatory không tự tạo queue, binding hoặc exchange**.
- Publish đến **exchange không tồn tại** thường gây channel-level `404 NOT_FOUND`, không phải cùng một tình huống với `312 NO_ROUTE`.

### Đối soát return với từng publish

Với **một publish** trên một channel, có thể dùng một cờ trả về riêng trong demo. Với **nhiều publish outstanding**, phải thiết kế **tương quan return và publish attempt** đủ tin cậy, không gắn mọi `basic.return` vào “seq mới nhất” một cách mù quáng. Message ID/correlation, thứ tự callback theo channel và hỗ trợ của framework có thể tham gia; Spring AMQP có `CorrelationData`/returned message để giải quyết dễ hơn.

Đối với business yêu cầu event tới **một queue cụ thể**, mandatory chỉ giúp phát hiện trường hợp **không có queue đích nào**. Nếu message được route tới queue khác ngoài queue kỳ vọng, broker vẫn có thể coi publish là routable. Vì vậy cần kiểm thử topology và định nghĩa hợp đồng routing chứ không dựa vào confirm/return để chứng minh đúng queue nghiệp vụ.

## 11. Spring AMQP: confirms được tương quan bằng `CorrelationData`

Spring AMQP thường che giấu `deliveryTag` và `multiple` của RabbitMQ Java Client dưới mức callback có **`CorrelationData`**. Framework theo dõi mapping giữa các publisher sequence và các lần gửi tương ứng. Nhờ đó, code nghiệp vụ thường nhận kết quả confirm cho **một logical publish** thay vì phải tự xử lý range `multiple=true`.

Cấu hình Spring Boot minh họa:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Cần cấu hình TLS, vhost, credentials, secret management và phiên bản Spring Boot/Spring AMQP thích hợp. `publisher-confirm-type=correlated` bật cơ chế correlated confirms; `publisher-returns=true` và `mandatory=true` giúp phát hiện message unroutable khi callback được đăng ký/quan sát đúng.

### Ví dụ cấu hình callback

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfirmTemplateConfiguration {
    @Bean
    RabbitTemplate publisherRabbitTemplate(ConnectionFactory factory) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setMandatory(true);

        template.setConfirmCallback((correlationData, ack, cause) -> {
            String attemptId = correlationData == null
                    ? "unknown"
                    : correlationData.getId();
            if (ack) {
                // Broker ACK: chưa kết luận consumer xử lý xong.
                recordBrokerAck(attemptId);
            } else {
                recordBrokerNack(attemptId, cause);
            }
        });

        template.setReturnsCallback(returned -> {
            // Route thất bại: phải theo dõi riêng bên cạnh confirm.
            // Không log body nếu có dữ liệu nhạy cảm.
            recordUnroutable(
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    returned.getReplyCode());
        });
        return template;
    }

    // Hai phương thức sau chỉ là điểm tích hợp nghiệp vụ minh họa:
    private static void recordBrokerAck(String attemptId) {}
    private static void recordBrokerNack(String attemptId, String cause) {}
    private static void recordUnroutable(
            String exchange, String routingKey, int replyCode) {}
}
```

Các phương thức `record...` trong ví dụ là placeholder cho hệ thống trạng thái/outbox thực tế; chúng **không phải implementation bền vững**. Production nên đưa callback qua một luồng xử lý nhanh và ghi kết quả với **idempotent update** để tránh block callback thread. Không coi callback ACK đồng nghĩa “thành công đã route” nếu một returned message liên quan đã đến.

### Ví dụ gửi cùng event ID, khác attempt ID

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendOneAttempt(
            String eventId, int attemptNo, String validatedJson) throws Exception {

        Message message = MessageBuilder
                .withBody(validatedJson.getBytes(StandardCharsets.UTF_8))
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId) // GIỮ NGUYÊN qua các lần retry.
                .build();

        CorrelationData cd =
                new CorrelationData(eventId + ":attempt:" + attemptNo);

        rabbitTemplate.send("orders.events", "orders.created", message, cd);

        // Ví dụ synchronous wait dành cho minh họa.
        // Hết hạn chờ KHÔNG làm publish biến mất ở broker.
        CorrelationData.Confirm confirm =
                cd.getFuture().get(5, TimeUnit.SECONDS);

        if (cd.getReturned() != null) {
            throw new IllegalStateException("Message was unroutable");
        }
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Broker did not confirm publish: " + confirm.getReason());
        }
    }
}
```

Ví dụ dùng API correlated confirm phổ biến của Spring AMQP. Nếu `getFuture().get(...)` **timeout** hoặc connection chết, **kết quả có thể UNKNOWN**: không thể kết luận broker chưa nhận message. Cần giữ event trong outbox, retry với **cùng event ID**, nhưng **attempt ID mới**, và consumer idempotent. `CorrelationData.getReturned()` chỉ có ý nghĩa đầy đủ khi return/mandatory/correlation được cấu hình đúng; hãy kiểm thử trên phiên bản Spring sử dụng.

### Spring có cần tự xử lý cờ `multiple` không?

Thông thường **không** ở tầng `RabbitTemplate.ConfirmCallback`: Spring quản lý những confirm sequence được broker ACK/NACK, rồi chuyển thành callback/future theo `CorrelationData`. Nếu viết code sử dụng **RabbitMQ Java Client trực tiếp** hoặc tùy chỉnh channel cấp thấp, bạn vẫn phải xử lý `multiple` đúng như phần trước.

Đừng suy rằng Spring xác nhận consumer ACK hộ publisher. Spring RabbitTemplate callback chỉ phản ánh **đường publisher**, còn `@RabbitListener` và container listener chịu trách nhiệm vòng đời consumer ACK/NACK riêng.

## 12. Timeout, mất connection và kết quả publish chưa xác định

Khi publisher đợi ACK/NACK mà **không nhận được tín hiệu**, kết quả là **UNKNOWN**, không tự động là NACK.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant N as Network
    participant R as RabbitMQ
    participant Q as Quorum queue
    P->>N: basic.publish(seq=21)
    N->>R: Publish frames đến broker
    R->>Q: Route / commit theo cơ chế queue
    R-->>N: basic.ack(tag=21)
    Note over N,P: Mất kết nối trước khi confirm tới P
    N--xP: Confirm không quan sát được
    P->>P: seq=21 => UNKNOWN
    Note over P,Q: Message có thể đã vào queue
```

Khi channel/connection đóng:

1. Những entry còn pending trên channel đó phải được lưu/đánh dấu **UNKNOWN** nếu chưa có kết quả chắc chắn.
2. **Sequence numbers của channel cũ không chuyển sang channel mới.** Channel mới có không gian sequence riêng.
3. Nếu retry, hãy giữ `eventId` ổn định và tạo `attemptId` riêng; consumer phải chống duplicate.
4. **Đừng mở channel mới rồi dùng deliveryTag cũ để chờ ACK**: tag cũ chỉ có ý nghĩa với channel cũ.
5. Nếu broker có lỗi `404 NOT_FOUND` hoặc `406 PRECONDITION_FAILED`, sửa tên exchange/vhost/topology trước khi lặp lại lệnh sai.

Một timeout chỉ nói **client chưa thấy confirm trong hạn chờ**. Broker có thể đã xử lý message và gửi confirm nhưng đường phản hồi bị đứt, hoặc chưa xử lý tới nơi. Càng không nên coi timeout là tín hiệu “cancel publish đã gửi”.

### Publisher confirm NACK và UNKNOWN cần chính sách khác nhau

NACK là **tín hiệu âm được broker thực sự gửi** cho phạm vi publish tương ứng. UNKNOWN là **không thấy bằng chứng**; có thể do network, broker tải cao, shutdown hoặc ứng dụng crash. Cả hai có thể được đưa vào luồng retry, nhưng khi đối soát cần lưu rõ **nguồn gốc trạng thái**, nguyên nhân, thời điểm và attempt ID.

Không tạo “retry nóng” ngay lập tức cho hàng nghìn event khi broker memory/disk alarm. Backoff, jitter, số lần thử tối đa và giới hạn outstanding publishes giúp tránh tự khuếch đại sự cố.

## 13. Transactional outbox và xử lý duplicate khi retry

Đối với nghiệp vụ không được mất event, publisher nên có **kho trạng thái gửi bền vững** thay vì chỉ giữ pending map trong RAM.

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction"]
    TX --> ORDER["orders"]
    TX --> OUTBOX["outbox_events: READY"]
    OUTBOX --> WORKER["Publisher worker"]
    WORKER -->|"basic.publish"| R["RabbitMQ"]
    R --> Q["billing.orders"]
    R -.->|"ACK / NACK / RETURN"| WORKER
    WORKER -.->|"attempt result"| OUTBOX
    Q --> CONS["Idempotent consumer"]
```

Một thuật toán tổng quát:

```text
Trong transaction tạo đơn hàng:
    insert order
    insert outbox event(eventId, payload, exchange, routingKey)
    commit

Publisher worker:
    claim event (lease/lock)
    tạo attemptId riêng
    lưu attempt IN_FLIGHT
    publish với messageId = eventId
    theo dõi confirm / return / timeout

    nếu RETURNED:
        mark ROUTING_FAILED; sửa topology trước retry
    nếu broker ACK và không có return:
        mark BROKER_CONFIRMED
    nếu broker NACK:
        mark NACKED; retry theo chính sách
    nếu timeout/channel mất:
        mark UNKNOWN; retry theo chính sách

Consumer:
    validate event
    kiểm tra processed_events(eventId, subscriber)
    commit side effect và dấu đã xử lý cùng transaction
    basic.ack delivery sau commit
```

Nếu publisher crash **sau broker ACK nhưng trước khi lưu trạng thái outbox**, worker phục hồi có thể gửi lại. Đây là khoảng trống thường gặp giữa RabbitMQ và database. **Idempotent consumer** giúp đảm bảo cùng event không tạo side effect trùng dù có nhiều delivery/publish attempts.

### Phân biệt ba loại ID

| ID | Phạm vi | Cần thay đổi khi retry không? |
| --- | --- | --- |
| `eventId` / `messageId` theo hợp đồng | Sự kiện nghiệp vụ | **Không**; nên ổn định |
| `attemptId` / Spring `CorrelationData.id` | Một lần thử publish | **Có**; khác từng attempt |
| `publisher sequence number` / confirm `deliveryTag` | Một lần publish **trên channel cụ thể** | Do channel cung cấp, **không tái sử dụng như event ID** |

Khi broker gửi confirm ACK có `multiple=true`, outbox worker cần gắn đúng trạng thái **theo từng attempt ID** trong khoảng được xác nhận. Không tự ghi “mọi event tạo trong phút này đã được xử lý”.

## 14. Bảo đảm về độ bền, quorum queue và cluster

Publisher confirms là cơ chế phía producer. Độ bền của message còn phụ thuộc **queue type**, thuộc tính message/queue, khả năng lưu trữ và trạng thái cluster.

| Tình huống | Điều cần nhớ |
| --- | --- |
| Publish vào exchange không có queue đích | Broker có thể confirm ACK dù message bị discard/return |
| Queue durable + message persistent | Giúp broker lưu phù hợp với semantics queue; không bảo đảm consumer đã commit |
| Classic queue | Availability/durability phụ thuộc dữ liệu/placement/đặc điểm queue; cluster có nhiều node không tự tạo replica ở mọi node |
| Quorum queue | Replication/consensus giữa các thành viên; tiến triển phụ thuộc **đa số thành viên** khả dụng |
| Broker resource alarm | Publisher có thể bị blocked/flow-controlled, confirm latency tăng; không nhất thiết NACK ngay |
| Publisher connection mất trong failover | Những publish chưa có confirm quan sát được có thể **UNKNOWN**, kể cả broker đã chấp nhận |
| Consumer ACK bị mất | Message có thể được giao lại; publisher confirm trước đó không ngăn duplicate nghiệp vụ |

**Quorum queue không có nghĩa “publisher ACK = tất cả consumer đã ACK”.** Quorum giúp bảo vệ dữ liệu queue theo consensus và availability tương ứng, còn consumer acknowledgement là vòng đời xử lý khác.

### Khi một publish được route tới nhiều queue

Một publish có thể được route từ topic exchange `orders.events` tới `billing.orders` và `audit.orders`. Một confirm là xác nhận **lần publish** theo đường xử lý ở broker và các queue liên quan, không phải hai xác nhận ứng dụng riêng từ Billing/Audit. Muốn biết cả hai nhóm đã commit cần theo dõi **business completion** từng subscriber.

## 15. Hiệu năng và giới hạn pending confirms

Publisher confirms thường nhanh, nhưng không nên để số message đang chờ confirm tăng không giới hạn. Khi publisher gửi nhanh hơn broker có thể xử lý:

- Pending map tăng và giữ payload/metadata trong bộ nhớ.
- Timeout giả tăng khi confirm latency có đuôi dài.
- Retry nóng sau timeout lại gây thêm lưu lượng, tiếp tục làm broker quá tải.
- Một lần `multiple=true` có thể giải phóng rất nhiều pending entry; code callback kém tối ưu có thể trở thành nút nghẽn.

### Chọn chiến lược gửi

| Chiến lược | Cách hoạt động | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Không dùng confirm | Publish và tiếp tục | Đơn giản | Không có bằng chứng broker đã xử lý publish |
| Đồng bộ sau từng publish | `basicPublish` rồi `waitForConfirmsOrDie` | Dễ hiểu, dễ debug | Throughput thấp, giữ thread chờ |
| Đồng bộ theo batch | Publish N message, chờ N confirm | Giảm chi phí chờ | Khi lỗi cần phân loại từng message/attempt |
| Asynchronous confirms | Callback ACK/NACK, pending map | Throughput cao, theo dõi từng seq/multiple | Cần concurrency control, timeout, outbox, correlation |
| Spring correlated confirms | `CorrelationData` callback/future | Giảm code quản lý sequence/multiple | Vẫn cần xử lý return/UNKNOWN/outbox/idempotency |

Một mô hình production thường giới hạn:

- **Số publish đang chờ confirm**, ví dụ theo window có giới hạn và metrics.
- **Tổng byte payload** đang giữ tại client.
- **Thời gian chờ p95/p99**; không chỉ đặt timeout một giá trị tùy ý.
- **Retry rate/backoff/jitter** khi broker gặp sự cố.
- **Số channel/connection** theo khuyến nghị client, không dùng channel chung tùy tiện giữa thread.

Không suy `multiple=true` có thể giúp publisher tăng throughput “miễn phí”. Nó chỉ là **cơ chế nén số thông điệp xác nhận**, không thay thế việc đo CPU/disk/network, queue ingress hay consumer backlog.

## 16. Quan sát và chẩn đoán publisher confirms

### Metrics cần quan tâm

| Tín hiệu | Giúp trả lời |
| --- | --- |
| Số publish attempts/giây | Producer đang phát bao nhiêu sự kiện |
| Confirm ACK count/latency | Bao nhiêu publish được broker xác nhận, độ trễ ra sao |
| Confirm NACK count | Broker báo âm cho bao nhiêu publish attempts |
| Return/unroutable count | Có message gửi vào exchange nhưng không tới queue theo mandatory không |
| Pending confirms và oldest pending age | Publisher đang chờ bao nhiêu message, có bị stuck không |
| Timeout/UNKNOWN count | Bao nhiêu attempt chưa biết kết quả vì mất confirm |
| Outbox retry attempts và age | Luồng phát event có chậm/lệch SLA không |
| Queue `messages_ready`/`messages_unacknowledged` | Sau publish, các nhóm consumer có đang xử lý không |
| Broker memory/disk alarm, `connection.blocked` | Confirm chậm do flow control hoặc thiếu tài nguyên không |
| Quorum health/leader changes | Confirm latency có liên quan mất quorum/failover không |

**Lưu ý khi đếm:** một callback ACK `multiple=true` có thể giải quyết 50 publish cùng lúc. Metrics phải tăng theo **số entry được hoàn tất**, không phải chỉ tăng một lần callback; đồng thời không tự tăng theo trị số delivery tag.

### Lệnh quan sát RabbitMQ

Các lệnh sau dùng khi có quyền vận hành broker:

```bash
# Kiểm tra exchange, loại exchange và binding trong vhost.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Xem queue ingress/backlog và consumer.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Kiểm tra connection/channel khi publish bị timeout hoặc blocked.
rabbitmqctl list_connections name state channels

# Sức khỏe node/cluster.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tùy RabbitMQ release, tên cột hoặc khả năng quan sát confirms có thể khác. Có thể dùng RabbitMQ Management hoặc Prometheus exporter nếu được bật, kết hợp metrics của **ứng dụng publisher** để thấy được pending sequence/attempt và kết quả business. Không đọc/dump payload nhạy cảm chỉ để chẩn đoán cờ multiple.

### Runbook: ACK/NACK và pending map bất thường

1. **Xác nhận confirm mode đã bật** trên channel trước publish, và ứng dụng đang dùng đúng publisher channel.
2. **Đọc callback**: `deliveryTag`, `multiple`, ACK hay NACK, channel identity, thời điểm và số entry pending được xử lý.
3. **Kiểm tra code xử lý `multiple=true`**: phải resolve mọi pending `seq ≤ tag`, không chỉ entry bằng tag; không resolve lại những entry đã hoàn tất.
4. **Kiểm tra nhiều channel**: pending map có được phân tách theo channel không? Có tái sử dụng seq sau reconnect mà vẫn ghép với event của channel cũ không?
5. **Kiểm tra routing**: nếu có ACK nhưng consumer không nhận, tìm `basic.return`, `mandatory`, exchange type, vhost, binding và queue.
6. **Kiểm tra timeout**: những attempt còn pending có thành UNKNOWN sau connection loss không, có được giữ trong outbox không?
7. **Kiểm tra áp lực tài nguyên**: `connection.blocked`, disk/memory alarms, queue backlog, quorum majority và network.
8. **Kiểm tra retry/deduplication**: event ID có ổn định không, consumer có chống trùng không, return/NACK có retry quá nhanh không?
9. **Đo lại sau sửa**: confirm latency, pending age, return count, outbox lag và số event được xử lý nghiệp vụ.

## 17. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Pending map không bao giờ về 0 dù broker confirm ổn | Callback `multiple=true` chỉ xóa `pending[tag]` | Xử lý `headMap(tag, true)` của các entry chưa được giải quyết |
| ACK(seq=5) làm seq 1–4 bị đánh dấu thành ACK dù `multiple=false` | Hiểu sai cờ multiple | Chỉ xóa entry seq 5 khi multiple=false |
| NACK(tag=10,multiple=true) ghi đè cả những entry đã ACK | Không lọc theo pending map | Chỉ NACK seq ≤ 10 **đang pending** |
| Sequence number trùng giữa hai channel gây gắn nhầm event | Dùng một map toàn cục chỉ theo số seq | Dùng map theo channel hoặc key gồm channel identity |
| Producer retry hàng loạt sau timeout | Coi UNKNOWN là chắc chắn thất bại | Outbox + backoff + cùng event ID + consumer idempotent |
| Publish confirm ACK nhưng queue không có message | Message unroutable/discarded, hoặc consumer ACK rất nhanh | Kiểm tra mandatory returns, bindings và queue metrics |
| Spring ACK callback báo thành công nhưng event bị return | Chỉ xem confirm, bỏ qua returned message | Dùng correlated returns và phân loại ROUTING_FAILED |
| NACK callback thực hiện publish lại trên cùng channel rồi bị kẹt | Block/reentrancy trong client callback | Chuyển retry sang worker/outbox riêng |
| Broker failover làm pending lớn | Connection/confirm trễ hoặc không có quorum | Quan sát cluster, giữ UNKNOWN và reconnect đúng cách |
| Metrics đếm một `multiple=true` ACK thành một message | Đếm callback thay vì số entry | Đếm số publish được resolve thực tế |

## 18. Thực hành: tính kết quả confirm bằng tay

### Bài tập A — Prefix ACK

Pending trên channel A là `{1,2,3,4,5,6,7,8}`. Broker gửi:

```text
basic.ack(deliveryTag=4, multiple=true)
basic.ack(deliveryTag=7, multiple=false)
basic.nack(deliveryTag=8, multiple=true)
```

Hãy liệt kê tập ACKED/NACKED cuối cùng và giải thích vì sao seq 7 không bị NACK sau tín hiệu cuối.

### Bài tập B — Hai channel cùng sequence

Channel A và B đều đang có pending `{1,2,3,4}`. Broker gửi `basic.ack(tag=3,multiple=true)` trên channel B. Những publish nào của channel A được xác nhận? Nếu chương trình chỉ dùng `Map<Long,Event>` chung cho cả hai channel, sai sót nào có thể xảy ra?

### Bài tập C — Confirm ACK và return

Publisher gửi `orders.cancelled` vào topic exchange chỉ có binding `orders.created`, với `mandatory=true`. Broker gửi `basic.return(312)` rồi `basic.ack(tag=11,multiple=false)`. Hệ thống nên ghi trạng thái nào cho lần thử publish này? Có được đánh dấu “event đã tới Billing” không?

### Bài tập D — Timeout trước confirm

Publisher gửi seq 21, broker lưu message vào quorum queue, nhưng connection đứt trước confirm tới client. Trạng thái từ góc nhìn publisher là gì? Nếu retry, vì sao phải giữ event ID và thêm idempotency ở consumer?

### Bài tập E — Dùng `ConcurrentSkipListMap`

Viết một hàm nhận `(deliveryTag, multiple, ack)` và map pending. Với `multiple=true`, dùng `headMap(tag, true)` chỉ đánh dấu những entry còn pending. Kiểm tra bằng unit test các chuỗi ACK/NACK xen kẽ ở phần 5.

### Bài tập F — Spring AMQP

Viết publisher Spring dùng `CorrelationData(eventId + ":" + attemptNo)`. Bật confirms, mandatory returns và thử publish hai message: một key có binding, một key không có binding. Phân biệt callback ACK, returned message và consumer ACK. Xác nhận rằng ứng dụng **không cần tự nhận cờ `multiple` ở cấp RabbitTemplate callback**.

### Bài tập G — Benchmark ba chiến lược

Trên vhost lab, so sánh thông lượng/confirm latency của: (1) wait từng publish, (2) publish batch rồi wait, (3) asynchronous confirms. Cố định payload size, queue type, số consumer và mức tải. Đếm số event **đã được xác nhận**, không chỉ số lần gọi `basicPublish`.

### Bài tập H — Mất confirm trong failover

Mô phỏng publisher mất connection trong lab khi còn pending. Kiểm tra những event nào có confirm rõ, những event nào UNKNOWN, và cách outbox replay với cùng event ID nhưng attempt ID khác. Không chủ động gây failover trên production.

## 19. Câu hỏi tự kiểm tra

1. Trong publisher confirms, `basic.ack` đi từ broker sang client hay từ client sang broker?
2. `deliveryTag` trong publisher confirm có giống consumer delivery tag và message ID không?
3. `multiple=false`, `deliveryTag=9` xác nhận những publish nào?
4. `multiple=true`, `deliveryTag=9` xác nhận hoặc từ chối những publish nào?
5. Vì sao một callback có `multiple=true` không có nghĩa đúng `deliveryTag` message vừa được giải quyết?
6. Nếu seq 5 đã ACK riêng trước đó, một ACK(tag=7,multiple=true) có “ACK lại” seq 5 không?
7. Khi nhận publisher NACK, RabbitMQ có tự động requeue vào DLQ như consumer NACK không?
8. Tại sao publisher confirm ACK vẫn có thể đi cùng `basic.return`?
9. Hai channel có cùng publish sequence number 3. Confirm trên channel A có ảnh hưởng channel B không?
10. Vì sao không nên chia sẻ một `Channel` không kiểm soát giữa nhiều publisher threads?
11. Trong Java Client, cấu trúc dữ liệu nào hỗ trợ resolve prefix pending cho `multiple=true`?
12. Khi nhận ACK/NACK callback bất đồng bộ, có nên gọi blocking publish/retry ngay trên callback thread không?
13. Spring AMQP sử dụng `CorrelationData` để giải quyết bài toán nào?
14. Khi timeout chờ confirm, có được coi mọi pending message chắc chắn chưa tới broker không?
15. Vì sao cần phân biệt event ID, attempt ID và publisher sequence number?
16. Publisher ACK có chứng minh Billing consumer đã commit database chưa?
17. Quorum queue giúp bảo vệ lớp nào mà publisher `basic.ack` không trực tiếp thay thế?
18. Metrics confirm phải đếm số callback hay số publish thực sự được giải quyết?

## 20. Ghi nhớ

**Trong publisher confirms, `basic.ack` và `basic.nack` là tín hiệu broker gửi về cho publisher channel. `deliveryTag` là publish sequence number; `multiple=false` chỉ xử lý sequence đúng bằng tag, còn `multiple=true` xử lý mọi sequence đang pending nhỏ hơn hoặc bằng tag trên cùng channel.** Vì vậy, cần quản lý pending map đúng phạm vi channel và luôn loại những sequence đã được giải quyết trước đó khỏi việc xử lý tiếp.

Confirm ACK **không thay thế** kiểm tra routing bằng `mandatory/basic.return`, không chứng minh consumer ACK và không xóa khả năng duplicate khi publisher retry sau timeout. Khi hệ thống dùng Java Client trực tiếp, hãy dùng sequence mapping và callback ACK/NACK xử lý `multiple` chính xác; với Spring AMQP, dùng correlated confirms/returns để gắn kết quả vào từng publish attempt. Kết hợp outbox, event ID ổn định, consumer idempotent, giới hạn outstanding confirms và giám sát quorum/cluster để triển khai luồng gửi RabbitMQ có thể phục hồi an toàn khi lỗi mạng hoặc broker xảy ra.
