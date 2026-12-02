# Xử lý xác nhận bất đồng bộ và cập nhật danh sách đang chờ trong RabbitMQ

## 1. Bối cảnh và mục tiêu

Order Service liên tục phát các sự kiện `OrderCreated`, `OrderPaid` tới RabbitMQ. Nếu cứ gọi `basicPublish` rồi đợi `waitForConfirmsOrDie` cho **từng message**, publisher chịu độ trễ mạng và thời gian broker ghi đĩa/quorum cho mỗi lần gửi, làm throughput giảm mạnh.

Một giải pháp hiệu quả là **publisher confirms bất đồng bộ**:

1. Bật confirm mode trên publisher channel.
2. Đăng ký callback ACK/NACK trước khi gửi.
3. Ghi mỗi publication vào **pending map** cùng sequence number và ID nghiệp vụ.
4. Gửi liên tiếp các publication mà không đợi từng confirm.
5. Khi broker gửi ACK/NACK, callback tìm và cập nhật **đúng các pending entries**.
6. Khi NACK/timeout/channel loss, giao việc cho retry coordinator và outbox, **không retry ngay bên trong callback**.

Bài thuộc chương **Xác nhận xuất bản** trong module RabbitMQ, có liên hệ với exchange, queue, binding, routing và Java Client/Spring AMQP. Nội dung tập trung vào thuật toán xử lý xác nhận bất đồng bộ, đồng thời chỉ rõ quan hệ của nó với consumer acknowledgements, publisher returns, retry/dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài, bạn có thể:

- Phân biệt publisher confirm ACK/NACK, mandatory `basic.return` và consumer ACK.
- Dùng `confirmSelect()`, `getNextPublishSeqNo()`, `addConfirmListener(...)`.
- Xử lý chính xác `multiple=false` và `multiple=true` bằng một ordered concurrent map.
- Ghép confirmation với logical event và publication attempt.
- Tránh race giữa publish, callback, timeout và connection recovery.
- Giới hạn pending count/bytes để tránh OOM khi broker chậm.
- Dùng Spring `RabbitTemplate` và `CorrelationData` với `CompletableFuture`.
- Thiết kế outbox, retry idempotent, observability và bài lab kiểm chứng.

> Publisher confirm cho biết **broker đã xử lý publication theo semantics của nó**. Nó không chứng minh consumer đã thực hiện xong nghiệp vụ.

## 2. Đặt publisher confirm vào luồng AMQP

~~~mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| X["Exchange"]
    X -->|"binding"| Q["Queue classic / quorum"]
    Q --> C["Consumer"]
    Q -.->|"publisher confirm ACK/NACK"| P
    C -.->|"consumer ACK/NACK"| Q
~~~

| Tín hiệu | Hướng đi | Ý nghĩa | Không bảo đảm |
| --- | --- | --- | --- |
| Publisher confirm `basic.ack` | Broker → publisher | Broker nhận trách nhiệm với publication theo queue/route | Consumer xử lý thành công |
| Publisher confirm `basic.nack` | Broker → publisher | Broker không thể nhận trách nhiệm với publication | Mọi queue đích chắc chắn đều chưa từng nhận |
| `basic.return` | Broker → publisher | Mandatory publication không định tuyến vào queue theo điều kiện áp dụng | Confirm phải là NACK |
| Consumer `basic.ack` | Consumer → broker | Delivery đã được consumer xác nhận | DB/external API chắc chắn đúng nếu handler ACK sai |
| Consumer `basic.nack` | Consumer → broker | Consumer từ chối một delivery | Publisher sẽ nhận confirm NACK tương ứng |

### 2.1. Khi nào publisher ACK?

RabbitMQ có thể ACK một publish không route được sau khi hoàn tất kiểm tra routing; nếu `mandatory=true`, broker có thể gửi `basic.return` **trước** publisher confirm ACK.

Với message persistent vào durable classic queue, confirm chịu ảnh hưởng của việc message được ghi bền theo cơ chế queue. Với quorum queue, confirm còn liên quan đến việc quorum replica đã nhận publication. Khi một exchange route vào nhiều queue, trách nhiệm xác nhận liên quan đến các queue đích, không chỉ queue nhanh nhất.

Đó là lý do confirm latency không cố định và việc pipeline nhiều message giúp tăng thông lượng.

## 3. Bật confirm mode đúng phạm vi

Trong RabbitMQ Java Client:

~~~java
Channel channel = connection.createChannel();
channel.confirmSelect();

channel.addConfirmListener(
    (sequenceNumber, multiple) -> handleAck(sequenceNumber, multiple),
    (sequenceNumber, multiple) -> handleNack(sequenceNumber, multiple)
);
~~~

Ở đây `handleAck` và `handleNack` là các hàm do ứng dụng cài đặt. Callback nhận hai tham số: `long sequenceNumber` và `boolean multiple`.

Điểm quan trọng:

- Confirm mode thuộc **channel**, không phải mặc định toàn connection.
- Gọi `confirmSelect()` một lần khi khởi tạo channel, không gọi lại mỗi publish.
- Sequence number có phạm vi **channel**; hai channel có thể đều xuất hiện số `1`.
- Channel dùng confirm mode không thể đồng thời ở transaction mode `tx.select`.
- Confirm có thể đến sau nhiều lần publish, theo nhóm và không được giả định luôn theo thứ tự.
- Khi tạo channel mới sau recovery, phải quản lý pending map và sequence của **generation mới**.
- Dùng channel theo ownership rõ ràng; không tùy tiện gọi `basicPublish` đồng thời từ nhiều threads trên cùng channel.

## 4. Vì sao phải có danh sách đang chờ?

Giả sử publisher gửi năm message, chưa có confirm:

~~~text
publisher channel A
  seq=101 -> evt-A, attempt-a1
  seq=102 -> evt-B, attempt-b1
  seq=103 -> evt-C, attempt-c1
  seq=104 -> evt-D, attempt-d1
  seq=105 -> evt-E, attempt-e1
~~~

Nếu callback chỉ nhận `ACK(sequence=103, multiple=true)`, publisher cần biết `101`, `102`, `103` thuộc những events nào để cập nhật kết quả từng event. Nếu không có pending map, không thể biết chính xác sự kiện nào được broker xác nhận.

Một entry nên lưu:

| Thuộc tính | Vai trò |
| --- | --- |
| `channelGeneration` | Không lẫn confirm của channel cũ và mới |
| `publishSeqNo` | Khóa ACK/NACK trong channel |
| `eventId` | ID của **logical business event** |
| `attemptId` | ID duy nhất cho **lần publish cụ thể** |
| `exchange` và `routingKey` | Truy vết topology và mandatory return |
| `publishedAtNanos` | Tính confirm latency, timeout |
| `outboxId`/payload reference | Tìm dữ liệu bền vững nếu cần retry |
| `brokerOutcome` | `PENDING`, `ACK`, `NACK`, `UNKNOWN` |
| `routingOutcome` | `RETURNED` hoặc không có return được ghi nhận |

**Pending map là bộ nhớ runtime**, không thay thế transactional outbox khi một event bắt buộc phải sống qua publisher crash.

## 5. Cờ `multiple`: một hay một dải publication?

### 5.1. `multiple=false`

~~~text
Pending trước: {11:A, 12:B, 13:C, 14:D}
ACK(sequence=13, multiple=false)
Pending sau:  {11:A, 12:B, 14:D}
~~~

Chỉ một entry `13` đã được ACK.

### 5.2. `multiple=true`

~~~text
Pending trước: {11:A, 12:B, 14:D, 15:E}
ACK(sequence=14, multiple=true)
Pending sau:  {15:E}
~~~

Mọi publication **còn pending** với sequence `≤14` đã được xác nhận, kể cả các sequence không liên tục. `13` từng được confirm riêng trước đó không còn trong map, nên không được đếm lại.

### 5.3. Bảng kiểm tra các dạng callback

| Pending trước | Callback | Pending sau | Outcome cần ghi |
| --- | --- | --- | --- |
| `{1,2,3,4}` | ACK `(2,false)` | `{1,3,4}` | ACK 2 |
| `{1,3,4,5}` | ACK `(3,true)` | `{4,5}` | ACK 1,3 |
| `{4,5,6}` | NACK `(5,false)` | `{4,6}` | NACK 5 |
| `{4,6,7,8}` | NACK `(7,true)` | `{8}` | NACK 4,6,7 |
| `{8}` | ACK `(8,false)` | `{}` | ACK 8 |

**Phổ biến nhất là lỗi chỉ remove sequence hiện tại khi `multiple=true`.** Các entries đã được broker ACK vẫn nằm trong map, gây leak, timeout giả và retry sai.

## 6. Cấu trúc dữ liệu phù hợp: `ConcurrentSkipListMap`

RabbitMQ Java tutorial đề xuất một ordered concurrent map:

~~~java
ConcurrentNavigableMap<Long, Pending> outstanding =
    new ConcurrentSkipListMap<>();
~~~

Lợi ích:

- Các khóa sequence được **sắp xếp tăng dần**.
- `headMap(seq, true)` lấy đúng tập có sequence **≤seq**, bao gồm chính seq.
- Dùng được giữa publisher thread và confirm callback thread.
- Có thể xóa từng entry với `remove(key, value)` để chống double completion.
- Có thể quét entries cũ phục vụ timeout, nếu có state machine bảo vệ race.

`ConcurrentHashMap` cũng thread-safe nhưng không tự hỗ trợ truy vấn dải theo thứ tự. `HashMap` thông thường không an toàn nếu publisher và callback truy cập đồng thời.

### 6.1. Cú pháp dải inclusive

~~~java
ConcurrentNavigableMap<Long, Pending> prefix =
    outstanding.headMap(sequenceNumber, true);
~~~

Tham số `true` là **inclusive**. Nếu dùng `false` thì chính entry có khóa bằng `sequenceNumber` bị bỏ lại. Nếu `multiple=false`, không dùng `headMap`: chỉ gọi `remove(sequenceNumber)`.

## 7. Đăng ký entry trước khi publish

Thứ tự an toàn khi cùng một thread sở hữu publisher channel:

~~~java
long sequence = channel.getNextPublishSeqNo();
outstanding.put(sequence, pending);
channel.basicPublish(exchange, routingKey, properties, body);
~~~

Đăng ký trước vì broker có thể confirm nhanh. Nếu làm ngược lại, callback có thể chạy lúc map **chưa có entry**:

~~~text
SAI:
  basicPublish(event A)
  broker ACK event A
  callback remove(seq A) -> null
  pending.put(seq A, event A)
  => entry bị kẹt vĩnh viễn

ĐÚNG:
  seq = getNextPublishSeqNo()
  pending.put(seq, event A)
  basicPublish(event A)
  broker ACK event A
  callback remove(seq A) -> success
~~~

~~~mermaid
sequenceDiagram
    participant T as Publisher thread
    participant M as Pending map
    participant B as RabbitMQ
    participant C as Confirm callback
    T->>T: seq=getNextPublishSeqNo()
    T->>M: put(seq, attempt)
    T->>B: basic.publish
    B-->>C: basic.ack(seq, multiple)
    C->>M: remove matching entries
    C->>T: enqueue outcome cho coordinator
~~~

### 7.1. Một channel chỉ có một thứ tự publish được điều phối

Hai thread gọi `getNextPublishSeqNo()` và `basicPublish` cùng một channel mà không serialize có thể **ghép nhầm sequence với event** hoặc gây lỗi do channel không hỗ trợ publish đồng thời theo cách đó.

Giải pháp:

- Một publisher worker sở hữu channel, nhận publish requests qua bounded queue; hoặc
- Pool channels với ownership độc quyền trong thời gian sử dụng.

**Map concurrent không làm đối tượng `Channel` trở thành thread-safe.**

### 7.2. Nếu publish ném lỗi?

Nếu `basicPublish` ném exception hoặc socket mất sau khi lệnh bắt đầu, có thể không biết message đã tới broker chưa. **Đánh dấu UNKNOWN**, không mặc định broker đã từ chối. Với event quan trọng, giữ outbox row và retry idempotently.

## 8. Thuật toán xử lý ACK/NACK đúng

~~~java
void onConfirm(long sequence, boolean multiple, boolean ack) {
    if (multiple) {
        for (Map.Entry<Long, Pending> entry
                : new ArrayList<>(
                    outstanding.headMap(sequence, true).entrySet())) {
            if (outstanding.remove(
                    entry.getKey(), entry.getValue())) {
                recordOutcome(entry.getValue(), ack);
            }
        }
    } else {
        Pending one = outstanding.remove(sequence);
        if (one != null) {
            recordOutcome(one, ack);
        }
    }
}
~~~

Đây là đoạn minh họa thuật toán; `outstanding`, `Pending` và `recordOutcome` thuộc lớp quản lý publisher của ứng dụng.

### 8.1. Vì sao `remove(key,value)`?

Timeout scanner, shutdown coordinator và confirm callback có thể cùng quan tâm một entry. Conditional remove ngăn một callback hoàn tất entry nếu entry đã được đường khác giải quyết, nhưng **chưa đủ** để bảo đảm trạng thái bền vững/late ACK đúng: cần một state machine hoặc DB transaction nếu có retry đối nghịch đang diễn ra.

### 8.2. Xử lý từng entry trước khi quên nó

Với NACK `(tag=500,multiple=true)`, đừng chỉ ghi log “NACK 500” rồi `headMap(500,true).clear()`. Mỗi event trong dải đều phải được đánh dấu:

- Attempt đã NACK và không còn là pending.
- Event ID/outbox row tương ứng.
- Lý do broker/framework nếu có.
- Retry/backoff theo policy.
- Hoàn trả đúng một pending slot.
- Latency và metrics từng message.

**Xóa khỏi pending map không có nghĩa xóa event khỏi durable outbox.** Nếu NACK, logical event vẫn chưa được hoàn tất publish.

## 9. Confirm callback không phải nơi retry trực tiếp

Sai:

~~~java
channel.addConfirmListener(
    (seq, multiple) -> cleanAck(seq, multiple),
    (seq, multiple) -> {
        channel.basicPublish(exchange, key, props, body);
    }
);
~~~

Callback Java Client được dispatch trên thread của thư viện; theo tài liệu RabbitMQ, không nên thực hiện channel operations ngay trong confirm callback, vì có thể block/deadlock hoặc làm chậm xử lý confirmations.

Đúng hơn:

~~~mermaid
flowchart LR
    P["Publisher owns Channel"] -->|"basic.publish"| B["RabbitMQ"]
    B -->|"confirm ACK/NACK"| C["Callback: update pending"]
    C -->|"enqueue lightweight outcome"| F["Bounded feedback queue"]
    F --> W["Retry / outbox worker"]
    W -->|"schedule bounded retry"| P
~~~

Callback chỉ nên xử lý nhanh: lấy metadata, cập nhật map, đếm metric và đưa outcome vào handoff có kiểm soát. **Không gọi DB/API chậm, không log nguyên body lớn và không lặp publish vô hạn trong callback**.

Handoff queue trong RAM cũng có thể mất khi process crash. Một durable outbox/journal phải là nguồn dữ liệu gốc cho event quan trọng. Nếu queue feedback đầy, không được âm thầm bỏ NACK; cần cảnh báo và reconciliation.

## 10. Java Client: lab publisher confirm bất đồng bộ

Lab dùng Java 11+, artifact `com.rabbitmq:amqp-client`, broker `localhost:5672`. Đặt `RABBITMQ_USER`, `RABBITMQ_PASSWORD` trên môi trường lab.

Tạo direct exchange `lab.async.confirms`, queue `lab.async.confirms.orders` bind bằng `order.created`. Trong 8 messages:

- Key `order.created` được route.
- Key `order.unknown` không match binding; với `mandatory=true` có thể nhận `basic.return`.
- Mỗi publication có `attemptId` duy nhất trong `messageId`.
- Bảng `pending` được khóa bằng publisher sequence trên cùng một channel.
- Callback xử lý ACK/NACK, cả trường hợp `multiple=true`.
- Thread chính đợi một lần ở cuối để xác minh **demo**, không chờ sau mỗi publish.

### 10.1. Chương trình Java đầy đủ

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.Queue;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class AsyncPublisherConfirmLab {
    private static final String EX = "lab.async.confirms";
    private static final String Q = "lab.async.confirms.orders";
    private static final int COUNT = 8;

    private static final class Pending {
        final String eventId;
        final String attemptId;
        final long sentNanos;

        Pending(String eventId, String attemptId, long sentNanos) {
            this.eventId = eventId;
            this.attemptId = attemptId;
            this.sentNanos = sentNanos;
        }
    }

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        ConcurrentNavigableMap<Long, Pending> pending =
            new ConcurrentSkipListMap<>();
        Set<String> returned = ConcurrentHashMap.newKeySet();
        Queue<String> outcomes = new ConcurrentLinkedQueue<>();
        CountDownLatch done = new CountDownLatch(COUNT);

        try (Connection conn =
                 factory.newConnection("async-confirm-lab");
             Channel channel = conn.createChannel()) {

            channel.exchangeDeclare(
                EX, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(Q, true, false, false, null);
            channel.queueBind(Q, EX, "order.created");

            channel.confirmSelect();

            channel.addReturnListener(message -> {
                String id =
                    message.getProperties().getMessageId();
                if (id != null) {
                    returned.add(id);
                }
            });

            channel.addConfirmListener(
                (seq, multiple) -> settle(
                    seq, multiple, true,
                    pending, returned, outcomes, done),
                (seq, multiple) -> settle(
                    seq, multiple, false,
                    pending, returned, outcomes, done)
            );

            // Một thread sở hữu channel và publish tuần tự.
            for (int i = 0; i < COUNT; i++) {
                String eventId = "evt-" + i;
                String attemptId = UUID.randomUUID().toString();
                String key = (i % 3 == 0)
                    ? "order.unknown" : "order.created";

                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(attemptId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();

                byte[] body =
                    ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);

                // Đăng ký trước, không tạo race.
                long seq = channel.getNextPublishSeqNo();
                pending.put(
                    seq,
                    new Pending(
                        eventId, attemptId, System.nanoTime())
                );
                channel.basicPublish(EX, key, true, props, body);
            }

            // Chỉ cuối batch lab mới đợi; callbacks làm thật.
            boolean complete = done.await(10, TimeUnit.SECONDS);

            for (String result : outcomes) {
                System.out.println(result);
            }

            if (!complete || !pending.isEmpty()) {
                for (Map.Entry<Long, Pending> entry
                        : pending.entrySet()) {
                    System.err.println(
                        "UNKNOWN seq=" + entry.getKey()
                        + " eventId=" + entry.getValue().eventId);
                }
                throw new IllegalStateException(
                    "Some publications remain unresolved");
            }
        }
    }

    private static void settle(
            long seq, boolean multiple, boolean ack,
            ConcurrentNavigableMap<Long, Pending> pending,
            Set<String> returned,
            Queue<String> outcomes,
            CountDownLatch done) {

        if (multiple) {
            // Inclusive: tất cả pending seq <= tag.
            for (Map.Entry<Long, Pending> entry
                    : new ArrayList<>(
                        pending.headMap(seq, true).entrySet())) {
                if (pending.remove(
                        entry.getKey(), entry.getValue())) {
                    record(
                        entry.getKey(), entry.getValue(), ack,
                        returned, outcomes, done);
                }
            }
        } else {
            Pending one = pending.remove(seq);
            if (one != null) {
                record(seq, one, ack, returned, outcomes, done);
            }
        }
    }

    private static void record(
            long seq, Pending p, boolean ack,
            Set<String> returned, Queue<String> outcomes,
            CountDownLatch done) {

        boolean wasReturned = returned.remove(p.attemptId);
        long latencyMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - p.sentNanos);

        outcomes.add(
            "seq=" + seq
            + " eventId=" + p.eventId
            + " confirm=" + (ack ? "ACK" : "NACK")
            + " returned=" + wasReturned
            + " latencyMs=" + latencyMs);

        done.countDown();
    }
}
~~~

### 10.2. Kết quả kỳ vọng trong vhost lab sạch

~~~text
seq=1 eventId=evt-0 confirm=ACK returned=true ...
seq=2 eventId=evt-1 confirm=ACK returned=false ...
seq=3 eventId=evt-2 confirm=ACK returned=false ...
seq=4 eventId=evt-3 confirm=ACK returned=true ...
...
~~~

- ACK vẫn có thể xuất hiện cho publication `returned=true`: broker đã xử lý publish, nhưng routing không có queue phù hợp.
- `done` được count down **một lần trên mỗi entry được remove thành công**.
- Khi tất cả confirmations đã được xử lý, `pending` rỗng.
- Callback có thể dùng `multiple=false` hoặc `multiple=true`; **không đảm bảo broker chọn multiple=true trong một lần chạy lab**. Kiểm thử logic này bằng test mô phỏng ở mục 11.

### 10.3. Giới hạn quan trọng của demo

- Không có durable outbox: `pending`, `returned` và `outcomes` chỉ ở RAM.
- `messageId=attemptId` dành cho correlation **publication cụ thể**, không phải business event ID; `eventId` nằm trong body.
- Chương trình không tự retry NACK hoặc UNKNOWN.
- Nếu `basicPublish` ném IOException/mất connection, attempt không được coi là chắc chắn chưa tới broker.
- `returned=false` chỉ nghĩa callback return chưa ghi nhận; không chứng minh đã tới **đúng business queue**, nhất là khi có alternate exchange.
- Không dùng channel từ nhiều thread cùng lúc; callback không gọi publish lại.
- Mỗi lần chạy thêm message vào queue durable lab; không chạy trên queue production và không tự purge.

## 11. Unit test callback `multiple` bằng dữ liệu mô phỏng

Broker không bảo đảm sẽ gửi ACK theo dải cho chính batch lab của bạn. Do đó nên test xử lý map độc lập với broker:

~~~text
pending = {10:A, 11:B, 12:C, 13:D, 14:E}

onAck(11, multiple=false)
=> ACK B
=> pending {10:A, 12:C, 13:D, 14:E}

onNack(13, multiple=true)
=> NACK A,C,D
=> pending {14:E}

onAck(14, multiple=false)
=> ACK E
=> pending {}
~~~

Các assertions:

- Mỗi entry được xử lý đúng **một lần**.
- `multiple=true` xóa các entries có seq `≤ tag`, inclusive.
- NACK theo dải tạo đầy đủ NACK outcomes của các entry bị ảnh hưởng.
- Callback trùng/đến sau khi entry đã remove không release slot hoặc count down thêm.
- Giữ correlation theo channel.
- Timeout cạnh tranh với confirm không tạo hai terminal state thiếu điều phối.
- Return + confirm ACK biểu diễn được **hai sự kiện khác nhau**.

## 12. Quản lý trạng thái outcome đúng ngữ nghĩa

Không nên chỉ có `published=true/false`.

| Trạng thái broker | Điều kiện | Xử lý |
| --- | --- | --- |
| `PENDING` | Đã gửi, chưa có confirm | Giữ pending và timeout budget |
| `ACK` | Broker xác nhận publication | Xét routing outcome rồi hoàn tất outbox theo policy |
| `NACK` | Broker không nhận trách nhiệm với publication | Retry/reconciliation theo hợp đồng |
| `UNKNOWN` | Timeout, channel lost, crash sau gửi | Không giả định message chưa tới broker; retry idempotently |
| `RETURNED+ACK` | Mandatory unroutable nhưng broker ACK | Sửa topology, không mark business destination thành công |

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PENDING: put pending rồi publish
    PENDING --> ACKED: Confirm ACK
    PENDING --> NACKED: Confirm NACK
    PENDING --> UNKNOWN: Timeout / channel loss
    ACKED --> COMPLETE: Routing policy đạt
    ACKED --> NEEDS_FIX: Return / sai route
    NACKED --> RETRY: Retry coordinator
    UNKNOWN --> RECONCILE: Outbox / event ID
    NEEDS_FIX --> RETRY: Sau khi topology đã sửa
    RETRY --> PENDING: Attempt mới
    COMPLETE --> [*]
~~~

**Một publication có thể vừa nhận return, vừa nhận ACK**. Đừng biến return thành NACK; nó nói về routing, còn confirm nói về việc broker xử lý publish.

## 13. Timeout và ACK muộn: race cần state machine

Giả sử scanner thấy `seq=52` đã chờ quá lâu và đánh dấu UNKNOWN, ngay sau đó broker gửi ACK seq=52.

~~~text
T0: Timeout scanner nhìn thấy pending seq=52.
T1: Confirm callback nhận ACK seq=52.
T2: Cả hai bên đều muốn quyết định event cần retry không.
~~~

Nếu không có điều phối, scanner có thể lên lịch retry **ngay cả khi confirm ACK đã tới**, hoặc callback đánh dấu event hoàn tất trong khi một attempt retry đã được tạo.

Giải pháp:

1. Dùng atomic state transition hoặc DB conditional update để một actor chịu trách nhiệm xử lý attempt.
2. Nếu timeout đã được ghi nhận, ACK đến muộn vẫn có thể là thông tin cần reconcile; không ghi đè một cách mù quáng.
3. Không dùng `pending.remove` đơn thuần như một durable transaction.
4. Với event quan trọng, outbox phải lưu cả event ID và trạng thái attempts.
5. Retry có backoff/jitter và giới hạn số attempts.
6. Chọn timeout theo p95/p99 confirm latency thực tế, không theo thời gian của demo localhost.

**Timeout không phải publisher NACK.** Nó là một kết quả chưa chắc chắn; broker có thể đang ghi đĩa, đợi quorum hoặc confirm đang trên đường truyền.
## 14. Channel recovery: không dùng lại sequence của phiên cũ

Một channel A có pending entries:

~~~text
channel A, generation=old
  seq=101 -> evt-X
  seq=102 -> evt-Y
~~~

Connection mất. Ứng dụng tạo channel B:

~~~text
channel B, generation=new
  seq=1 -> retry evt-X
  seq=2 -> retry evt-Y
~~~

Sequence number chỉ thuộc **channel publisher**, nên một map toàn process keyed đơn thuần bằng `long seq` có thể ghép nhầm ACK của B với entry của A.

### 14.1. Khóa tương quan đầy đủ

Ở tầng ứng dụng, nhận diện attempt bằng:

~~~text
publisherInstance + channelGeneration + publishSequence
~~~

Giữ riêng:

~~~text
eventId=evt-X
attemptId=attempt-001
(channel=A, seq=101)

eventId=evt-X
attemptId=attempt-002
(channel=B, seq=1)
~~~

Cả hai attempts mang **cùng event ID** để consumer dedupe, nhưng là hai lần publish riêng.

### 14.2. Recovery workflow

1. Xác nhận channel cũ không còn khả dụng.
2. Đánh dấu các pending của channel đó thành `UNKNOWN`; không mặc định failed.
3. Đảm bảo outbox còn đủ dữ liệu để gửi lại.
4. Tạo channel mới hoặc để recovery mechanism của client tự quản lý, **không làm cả hai một cách không phối hợp**.
5. Bật confirm mode và listener cho channel mới.
6. Khởi tạo pending map/generation mới, đăng ký trước mỗi publish.
7. Retry từ outbox với event ID cũ và attempt ID mới.
8. Consumer phải xử lý lặp an toàn vì publication đầu **có thể đã được broker nhận**.

### 14.3. Không chờ confirmation mãi mãi

Nếu channel A đã đóng, các entries đang pending của A có thể **không bao giờ có callback**. Không có lifecycle cleanup, ứng dụng sẽ giữ pending map mãi và treo những request đợi xác nhận.

Cần xử lý:

- Channel shutdown callbacks.
- Connection recovery started/completed.
- Timer quá hạn phù hợp với SLO.
- Publisher service shutdown với deadline.
- Reconciliation durable outbox.

Đừng tái sử dụng sequence của channel cũ sau reconnect. Với Spring `RabbitTemplate`, dùng `CorrelationData` thay vì cố tự ghép raw channel sequence trên cached channels.

## 15. Backpressure: không để pending map tăng vô hạn

Nếu publisher gửi 8.000 message/giây, broker chỉ xác nhận được 5.000 message/giây trong một thời gian, pending map có thể tăng khoảng **3.000 entries/giây**; sau một phút, chỉ riêng phần chênh lệch đã tương đương 180.000 entries.

Một pending entry còn có thể giữ:

- Event metadata.
- Serialized body nếu ứng dụng thiết kế sai.
- Callback/future.
- Timeout task.
- Context của tracing.
- Reference tới nhiều object trong heap.

**Asynchronous không có nghĩa miễn phí bộ nhớ.** Cần giới hạn cả **số message đang đợi** và **dung lượng payload/reference được giữ trong RAM**.

### 15.1. Credit-based publisher

Một thiết kế đơn giản:

~~~java
Semaphore permits = new Semaphore(1_000);

// Chỉ chạy trên publisher owner thread:
permits.acquire();
long seq = channel.getNextPublishSeqNo();
pending.put(seq, publication);
channel.basicPublish(exchange, key, props, body);

// Khi callback thực sự remove được một entry:
if (pending.remove(seq, publication)) {
    permits.release();
    outcomeQueue.offer(publication);
}
~~~

Đây là skeleton, **chưa phải mã xử lý hoàn chỉnh**: cần áp dụng cùng logic cho `multiple=true`, ACK/NACK, send exception, timeout và channel lost. Quan trọng nhất: **mỗi entry chỉ release permit một lần**, không vừa callback ACK vừa timeout scanner release cùng một permit.

Không dùng `Semaphore.acquire()` ngay trong confirm callback. Publisher thread chờ capacity, callback được quyền xử lý nhanh và giải phóng capacity.

### 15.2. Pending bytes khác pending count

Giả sử ứng dụng giữ body trong map:

~~~text
100 pending messages × 1 MiB body
≈ 100 MiB chỉ tính payload
~~~

Chưa kể header, byte arrays copy, object graphs, futures hoặc GC overhead. Nên:

- Giữ `eventId/outboxId` thay vì giữ toàn bộ body nếu có thể đọc lại từ persistent storage.
- Có budget `pendingBytes` để không bị OOM từ message lớn.
- Giới hạn kích thước message tại publisher/consumer.
- Tối ưu serialization và tránh base64 bừa bãi.
- Theo dõi heap, GC pauses, RabbitMQ disk/memory alarms.

### 15.3. Ước lượng số in-flight bằng Little's Law

Với tốc độ gửi trung bình `λ` message/giây và thời gian confirm trung bình `W` giây, có thể ước lượng số message pending trung bình:

\[
L \approx \lambda \times W
\]

Ví dụ `λ = 2.000` msg/s và `W = 0,2` giây thì `L ≈ 400` pending. Tuy nhiên hãy chừa headroom cho p95/p99, network jitter, batching, quorum delays và các đợt tải tăng đột biến.

Chọn inflight limit theo **đo đạc thực**, không copy số `1.000` trong skeleton vào mọi production environment.

## 16. `basic.return` và publisher confirm là hai chiều khác nhau

Nếu một publication có `mandatory=true` nhưng exchange không tìm được queue đích phù hợp, broker có thể gửi `basic.return`. Theo RabbitMQ, return được gửi **trước** publisher confirm với mandatory unroutable publication.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    P->>B: basic.publish(mandatory=true, key=missing)
    B-->>P: basic.return(NO_ROUTE, properties, body)
    B-->>P: basic.ack(publisher confirm seq=8)
    Note over P: brokerOutcome=ACK<br/>routingOutcome=RETURNED
~~~

Không được viết:

~~~java
if (publisherConfirmedAck) {
    markBusinessDestinationDelivered();
}
~~~

nếu chưa xét returned message/alternate route và điều kiện cụ thể của nghiệp vụ.

### 16.1. `basic.return` không có publisher sequence trong field chung

Một return chứa `replyCode`, `replyText`, `exchange`, `routingKey`, properties và body. Nó **không tự gắn raw confirm sequence number** vào một field chung do broker cung cấp.

Nếu có 100 publication cùng exchange/routing key, không thể ghép return theo key hoặc “return thứ ba tương ứng pending thứ ba” một cách đáng tin cậy. Hãy dùng:

- `attemptId` duy nhất cho từng publish attempt.
- `messageId=attemptId` hoặc custom header phù hợp để tìm publication record.
- Map `attemptId → record` cho return.
- Map `sequence → record` cho confirm.
- Kết hợp cả hai trong một outcome record.

**Không dùng `eventId` làm attemptId** khi nhiều attempts của cùng logical event có thể đồng thời đang đợi kết quả.

### 16.2. Alternate exchange làm thay đổi ý nghĩa “không return”

Một exchange không có binding phù hợp nhưng có **alternate exchange (AE)** có thể route message sang queue dự phòng. Trong trường hợp đó, publisher có thể không nhận return mà message cũng **không tới queue nghiệp vụ**.

Vì vậy `RETURNED` là một tín hiệu cụ thể, còn `NO_RETURN_OBSERVED` **không chứng minh** giao dịch đã được xử lý đúng ở subscriber. Khi có AE, phải giám sát alternate queue và định nghĩa rõ routing policy.

### 16.3. Return callback không nên block

Callback return cũng là nơi không nên gọi DB transaction kéo dài, network API hoặc retry vô hạn. Khi dùng Java Client, giữ nhanh việc đánh dấu returned attempt ID. Với Spring, `CorrelationData.getReturn()` cho phép đọc returned message sau khi future confirm hoàn tất theo cơ chế framework đã mô tả.

## 17. Spring AMQP: correlated confirms thay raw sequence map

Spring Boot với `spring-boot-starter-amqp` có `RabbitTemplate` sử dụng channel caching. Ứng dụng thông thường không nên tự đọc `getNextPublishSeqNo()` từ những cached channels mà Spring quản lý.

Spring AMQP hỗ trợ **correlated publisher confirms** bằng `CorrelationData`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Đây là cấu hình **lab**; dùng secret manager hoặc biến môi trường khi triển khai thật.

| Thành phần | Vai trò |
| --- | --- |
| `publisher-confirm-type: correlated` | Bật confirm correlation ở Spring connection factory |
| `publisher-returns: true` | Hỗ trợ nhận publisher returns |
| `template.mandatory: true` | Bật mandatory trên các publication của template |
| `CorrelationData` | Nhận diện một publish attempt |
| `CorrelationData.getFuture()` | CompletableFuture ACK/NACK |
| `CorrelationData.getReturn()` | Returned message nếu có |
| `RabbitTemplate.ConfirmCallback` | API callback confirmation thay thế/bổ sung cho future |
| `RabbitTemplate.ReturnsCallback` | API nhận các mandatory returned messages |

Trong các phiên bản Spring AMQP hiện hành, `getFuture()` là `CompletableFuture<CorrelationData.Confirm>`. Ở bản cũ hơn, API future có thể khác; cần đối chiếu version thực tế.

### 17.1. Nguyên tắc một attempt một correlation

~~~java
CorrelationData correlation =
    new CorrelationData("attempt-001");

rabbitTemplate.convertAndSend(
    "lab.async.confirms",
    "order.created",
    payload,
    correlation
);

correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        // UNKNOWN hoặc lỗi framework.
    } else if (confirm.isAck()) {
        // Xem cả correlation.getReturn().
    } else {
        // Broker/framework NACK.
    }
});
~~~

Để tránh callback chạy trước khi đăng ký pending của **ứng dụng**, hãy tạo pending record và đăng ký `whenComplete` **trước** khi gọi `convertAndSend`/`send`.

## 18. Spring AMQP: quản lý pending attempts qua `CompletableFuture`

Ví dụ dùng:

- `eventId` ổn định theo logical event.
- `attemptId` duy nhất với mỗi lần publish.
- `ConcurrentMap<String, PendingAttempt>` trong RAM cho correlation.
- `CorrelationData.getFuture().whenComplete(...)` làm callback bất đồng bộ.
- `CorrelationData.getReturn()` phân biệt return với broker ACK.
- Chỉ ghi outcome vào queue demo; production cần durable outbox.

### 18.1. Ví dụ Spring publisher service

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Queue;

@Service
public class AsyncSpringPublisher {
    private static final String EXCHANGE = "lab.async.confirms";

    private final RabbitTemplate rabbit;
    private final ConcurrentMap<String, PendingAttempt> pending =
        new ConcurrentHashMap<>();
    private final Queue<String> outcomes =
        new ConcurrentLinkedQueue<>();

    public AsyncSpringPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    private static final class PendingAttempt {
        final String eventId;
        final String attemptId;

        PendingAttempt(String eventId, String attemptId) {
            this.eventId = eventId;
            this.attemptId = attemptId;
        }
    }

    public String publish(String eventId, String json) {
        String attemptId = UUID.randomUUID().toString();

        MessageProperties props = new MessageProperties();
        props.setMessageId(attemptId);
        props.setHeader("event-id", eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation =
            new CorrelationData(attemptId);

        PendingAttempt attempt =
            new PendingAttempt(eventId, attemptId);

        // Đặt pending và callback trước khi send.
        pending.put(attemptId, attempt);

        correlation.getFuture().whenComplete((confirm, error) -> {
            PendingAttempt current = pending.remove(attemptId);
            if (current == null) {
                // Một owner khác đã chuyển attempt sang
                // trạng thái cần reconcile; không double-complete.
                return;
            }

            if (error != null) {
                outcomes.add(
                    "UNKNOWN event=" + current.eventId
                    + " attempt=" + current.attemptId);
                return;
            }

            if (!confirm.isAck()) {
                outcomes.add(
                    "NACK event=" + current.eventId
                    + " cause=" + confirm.getReason());
                return;
            }

            if (correlation.getReturn() != null) {
                outcomes.add(
                    "RETURNED+ACK event=" + current.eventId
                    + " code=" +
                    correlation.getReturn().getReplyCode());
            } else {
                outcomes.add(
                    "ACK_NO_RETURN_OBSERVED event="
                    + current.eventId);
            }
        });

        try {
            rabbit.send(
                EXCHANGE,
                "order.created",
                message,
                correlation
            );
        } catch (RuntimeException sendError) {
            // Kết quả có thể UNKNOWN.
            // Chỉ một actor được xử lý attempt trong RAM.
            if (pending.remove(attemptId, attempt)) {
                outcomes.add(
                    "UNKNOWN_SEND_EXCEPTION event=" + eventId);
            }
            throw sendError;
        }

        return attemptId;
    }

    public int pendingCount() {
        return pending.size();
    }
}
~~~

### 18.2. Giới hạn của ví dụ

- `pending` và `outcomes` là dữ liệu **trong RAM**, không an toàn qua crash. Production cần outbox hoặc journal bền vững, và feedback processing theo batch.
- `CorrelationData.getFuture()` được đăng ký trước send để không bỏ lỡ completion nhanh.
- `eventId` phải được giữ nguyên khi retry cùng business event; `attemptId` thay đổi theo lần publish.
- Spring quản lý cached channels, nên không dùng raw sequence global để correlation thủ công.
- Callback chỉ enqueue outcome trong RAM; không DB transaction hoặc retry vô hạn trong callback.
- `pending.remove` tránh double completion trong RAM, nhưng timeout scanner/recovery cần state machine bền vững nếu tác vụ quan trọng.
- `getReturn()==null` không chứng minh subscriber đã xử lý; alternate exchange có thể nhận message.
- Khi có nhiều publisher instances, map của mỗi process chỉ phản ánh attempts của instance đó.

### 18.3. Callback truyền thống của `RabbitTemplate`

~~~java
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    String attemptId =
        correlation == null ? "unknown" : correlation.getId();
    System.out.println(
        "confirm attempt=" + attemptId + " ack=" + ack
        + " cause=" + cause);
});

rabbitTemplate.setReturnsCallback(returned -> {
    System.err.println(
        "return key=" + returned.getRoutingKey()
        + " code=" + returned.getReplyCode());
});
~~~

Một `RabbitTemplate` chỉ hỗ trợ **một callback confirm** và **một callback returns** trực tiếp; nhiều component tự gọi setter có thể ghi đè nhau. Đăng ký ở giai đoạn bean initialization, không mỗi HTTP request.

Spring tài liệu mô tả `CorrelationData.getReturn()` được ghi trước khi future confirm hoàn tất khi returns/confirms được bật và callback tuân thủ các ràng buộc timing framework. Không cần cả future và callback cho **cùng một xử lý logic** nếu chúng sẽ dẫn đến double bookkeeping.

## 19. State bền vững: transactional outbox thay vì tin vào pending RAM

Nếu nghiệp vụ yêu cầu event không mất dù publisher process crash, cần một bảng outbox có event ID và payload đã commit với dữ liệu nghiệp vụ.

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as DB + outbox
    participant D as Outbox dispatcher
    participant B as RabbitMQ
    participant C as Consumer

    API->>DB: BEGIN / UPDATE order + INSERT outbox(evt-42)
    DB-->>API: COMMIT
    D->>DB: Đọc outbox NEW/RETRYABLE
    D->>B: basic.publish(evt-42, attempt-1)
    B-->>D: confirm ACK/NACK hoặc timeout
    D->>DB: Đổi trạng thái outbox theo kết quả
    B-->>C: basic.deliver(evt-42)
    C->>DB: Inbox unique eventId + business update
    C->>B: consumer ACK
~~~

### 19.1. Outbox state model

| State | Ý nghĩa | Quyết định |
| --- | --- | --- |
| `NEW` | Event đã commit, chưa publish | Dispatcher gửi lần đầu |
| `IN_FLIGHT` | Attempt đang đợi confirm | Tránh tạo quá nhiều attempt cùng event |
| `CONFIRMED` | Broker ACK và routing policy đạt | Mark hoàn tất ở tầng publisher |
| `NEEDS_ROUTE_FIX` | Mandatory return hoặc AE cho biết sai đường | Cảnh báo, sửa topology |
| `RETRYABLE` | NACK/tạm lỗi theo chính sách | Retry backoff/jitter |
| `UNKNOWN` | Timeout/connection loss | Đối soát hoặc idempotent retry |
| `DEAD` | Vượt giới hạn hoặc lỗi không phục hồi | Can thiệp thủ công/reconciliation |

Nếu publisher nhận ACK nhưng **crash trước khi mark SENT**, dispatcher có thể publish lại logical event. Consumer cần inbox idempotency; không thể chỉ dựa vào flag `redelivered` vì publication mới có thể được giao lần đầu với `false`.

### 19.2. Consumer inbox ngăn side effect lặp

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Trong một DB transaction, consumer insert unique inbox record và thực hiện business update. Nếu record đã tồn tại, bỏ qua side effect và ACK delivery hiện tại. Nếu chưa có, commit nghiệp vụ **trước khi ACK**.

Với external API như payment gateway, cần idempotency key của API và operation state/reconciliation; DB transaction một mình không bao trùm tác động bên ngoài.

## 20. Queue classic/quorum, publish fanout và confirm latency

| Đường publish | Điều kiện ảnh hưởng ACK | Lưu ý |
| --- | --- | --- |
| Unroutable exchange | Broker hoàn tất routing, có thể return trước ACK | ACK không có nghĩa có queue đích |
| Durable classic queue + persistent message | Ghi bền theo cơ chế queue | Disk flush/batching ảnh hưởng latency |
| Quorum queue | Quorum replica chấp nhận message | Phụ thuộc leader/replication/cluster health |
| Một exchange → nhiều queue | Broker hoàn tất trách nhiệm với tất cả queue đích | Queue chậm/overflow có thể ảnh hưởng ACK/NACK |

### 20.1. NACK không nhất thiết nghĩa mọi queue đều trống

Với một fanout/topic exchange route vào nhiều queue, queue áp dụng overflow policy `reject-publish` có thể từ chối một publication, trong khi queue khác có thể đã nhận. Publisher nhận NACK không chứng minh **không queue nào nhận message**.

Khi retry, cần giữ event ID và idempotency cho từng consumer/subscriber, tránh việc gửi lại làm một service xử lý business effect lần hai.

### 20.2. Quorum chậm gây pending phình to

Khi quorum mất leader, replica chậm, thiếu disk hoặc broker gặp memory/disk alarms:

- Confirm latency tăng.
- Outstanding map giữ entries lâu hơn.
- Publisher hit giới hạn inflight.
- Throughput hiệu dụng có thể giảm.
- Timeout tạo nhiều UNKNOWN attempts.

Giải pháp cần xét capacity, cluster health, resource alarms và backpressure, **không** chỉ tăng pending limit.

## 21. Nhiều channel và nhiều instance: correlation scope

~~~text
Publisher instance A:
  Channel A1: seq=1,2,3,...
  Channel A2: seq=1,2,3,...

Publisher instance B:
  Channel B1: seq=1,2,3,...
~~~

Sequence `2` ở ba channel có thể đại diện cho ba publications khác nhau.

Các quy tắc:

1. Pending map riêng trên từng channel owner hoặc composite key `generation + seq`.
2. Confirm listener gắn với channel mà nó nhận ACK/NACK.
3. Không chuyển channel giữa nhiều publisher threads trong lúc có pending.
4. Retry attempt có ID mới nhưng giữ event ID.
5. Spring dùng `CorrelationData` của từng attempt thay vì raw sequence toàn ứng dụng.
6. Khi channel đóng, cô lập pending cũ và chuyển UNKNOWN để durable outbox đối soát.

## 22. Quan sát và metrics vận hành

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| `publisher_pending_count` | Số publication đang chờ |
| `publisher_pending_bytes` | Bộ nhớ/bytes ước lượng cho pending |
| `publisher_confirm_ack_total` | Số publication ACK, không chỉ số callback |
| `publisher_confirm_nack_total` | Số publication NACK |
| `publisher_confirm_latency_seconds` | Histogram latency; dùng p95/p99 |
| `publisher_return_total` | Số mandatory returned messages |
| `publisher_unknown_total` | Timeout/connection loss |
| `publisher_inflight_slots_used` | Mức chiếm credit |
| `publisher_retry_attempts_total` | Retry được lập lịch |
| `outbox_oldest_age_seconds` | Event cũ nhất chưa hoàn tất |
| `queue_ready` / `queue_unacked` | Backlog và delivery consumer |
| `broker_blocked_connections` | Broker bị memory/disk alarm hoặc flow |

Các tên này là **gợi ý đo đạc ứng dụng**, không khẳng định chúng đều do RabbitMQ export mặc định. Không đưa event ID hay attempt ID trực tiếp vào metric labels vì cardinality cao; dùng structured logs/tracing.

### 22.1. Log có correlation

~~~text
eventId=evt-42
attemptId=attempt-a1
publisherInstance=order-3
channelGeneration=A1
publishSequence=310
exchange=orders.events
routingKey=order.created
brokerOutcome=ACK
routingOutcome=NO_RETURN_OBSERVED
confirmLatencyMs=84
~~~

Không log payload, token hay PII vào ACK/NACK callbacks. Log ít nhưng đủ giúp đối chiếu với outbox rows và subscriber inbox.

### 22.2. Management UI và CLI

Nếu Management Plugin ở `http://localhost:15672`:

1. Kiểm tra **Connections/Channels** và tình trạng blocked/flow.
2. Kiểm tra **Exchanges** và bindings khi có returned messages.
3. Kiểm tra **Queues and Streams**: queue type, Ready/Unacked, consumer count.
4. Kiểm tra quorum queue leader/replicas, disk/memory alarms.
5. Đối chiếu pending count/confirm p99 với broker metrics.

CLI khi Docker Compose service là `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Chọn đúng virtual host; cột/lệnh phụ thuộc phiên bản và quyền. Đừng cố xóa queue để “reset” pending map — pending map là trách nhiệm của publisher.

## 23. Bài lab A: xác nhận bất đồng bộ

1. Khởi chạy RabbitMQ lab cục bộ, có Java Client dependency.
2. Khai báo direct exchange `lab.async.confirms` và queue `lab.async.confirms.orders`.
3. Tạo binding `order.created`.
4. Chạy `AsyncPublisherConfirmLab` ở mục 10.
5. Kiểm tra callback ACK/NACK tương ứng sequence và pending map cuối cùng rỗng.
6. Publish key `order.unknown` với `mandatory=true` và xác nhận có return khi không có binding/AE khác.
7. Xem message `order.created` vào queue; lab không tự consume hay purge.
8. Ghi lại số lượng callback so với số lượng publication được ACK; một callback `multiple=true` có thể xác nhận **nhiều publication**.

### 23.1. Lab B: kiểm thử `multiple=true` xác định

Không lệ thuộc broker có phát confirm theo dải trong lượt chạy thực:

~~~text
pending {10:A, 11:B, 12:C, 13:D, 14:E}

ACK (11,false) => pending {10,12,13,14}
NACK(13,true)  => pending {14}
ACK (14,false) => pending {}

Outcomes: ACK B, NACK A/C/D, ACK E
~~~

Xác minh từng entry được giải quyết đúng một lần, không còn pending leak và mỗi NACK có event ID để retry coordinator sử dụng.

### 23.2. Lab C: timeout và ACK muộn

1. Tạo pending entry với clock có thể giả lập.
2. Timeout scanner và confirm callback cùng chạy trên entry đó.
3. Kiểm tra atomic transition ngăn double release slot.
4. ACK muộn được log/reconciled, không làm mất business event.
5. Retry phải dựa vào event ID/outbox, không dựa vào “chưa thấy ACK” như bằng chứng tuyệt đối broker chưa nhận.

### 23.3. Lab D: mất connection

1. Trên queue/vhost lab, publish một batch rồi ngắt connection khi còn pending.
2. Ghi nhận những attempts ở trạng thái UNKNOWN.
3. Khởi tạo channel mới, bật confirm mode, đăng ký listener.
4. Xác nhận map/generation mới **không dùng sequence cũ**.
5. Retry những event cần thiết từ source data bền vững.
6. Consumer kiểm tra inbox unique event ID khi nhận bản lặp.

### 23.4. Lab E: Spring `CorrelationData`

1. Bật `publisher-confirm-type=correlated`, `publisher-returns=true` và `mandatory=true`.
2. Gửi một publication có `CorrelationData(attemptId)`.
3. Theo dõi `getFuture().whenComplete(...)`.
4. Với key đúng, xem ACK và `getReturn()==null` trong lab bình thường.
5. Với key không có binding, xem ACK có thể đi kèm returned message.
6. Đối soát pending attempts với outcomes; không dùng `pendingCount()==0` làm bằng chứng consumer xử lý xong.

### 23.5. Bảng ghi kết quả

| Tình huống | Publish count | ACK/NACK | Return | Pending cuối | Hành động |
| --- | ---: | --- | --- | ---: | --- |
| Routed publish | … | … | … | … | … |
| Unroutable mandatory | … | … | … | … | … |
| NACK multiple giả lập | 5 | … | — | 0 | Retry NACKs |
| Timeout/mất connection | … | UNKNOWN | Không chắc | … | Reconcile |
| Spring future | … | … | … | … | … |

## 24. Lỗi thường gặp và hướng sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Publish trước rồi mới put pending | Confirm đến sớm, map thiếu entry | Put **trước** publish |
| `multiple=true` nhưng chỉ remove tag hiện tại | Pending leak và timeout giả | `headMap(seq,true)` |
| `headMap(seq,false)` | Bỏ entry đúng sequence | Dùng inclusive=true |
| NACK theo dải nhưng chỉ ghi một event | Mất cơ hội retry các event khác | Xử lý từng pending entry |
| Dùng `HashMap` giữa publisher/callback threads | Race, dữ liệu hỏng | Concurrent ordered map |
| Dùng một map keyed seq cho nhiều channels | ACK ghép nhầm event | Channel-local map hoặc generation |
| Retry ngay trong callback Java Client | Block I/O, deadlock/retry loop | Feedback handoff + coordinator |
| Callback clear map mà không ghi outcomes | Mất event correlation | Record outcomes từng entry |
| Không giới hạn pending | Heap phình/OOM | Semaphore/byte budget |
| Giữ toàn bộ message body lớn trong map | GC/memory pressure | Lưu outbox reference |
| ACK confirm được coi consumer ACK | Đánh dấu nghiệp vụ hoàn thành quá sớm | Consumer ACK/inbox riêng |
| Return+ACK bị coi routed | Message không vào queue nghiệp vụ | Theo dõi returns/AE |
| Timeout bị coi NACK chắc chắn | Retry tạo duplicate | UNKNOWN + idempotency |
| Mất channel không giải quyết pending cũ | Chờ mãi, leak | Recovery lifecycle |
| Spring không truyền CorrelationData | Khó đối soát per-attempt | CorrelationData cho mỗi lần publish |
| Cùng RabbitTemplate có nhiều callbacks setters | Ghi đè callback | Một callback owner |
| Retry sau confirm loss nhưng không dùng event ID | Side effect lặp | Transactional outbox + inbox |

## 25. Câu hỏi ôn tập

1. Vì sao chờ `waitForConfirmsOrDie` từng message thường làm giảm thông lượng?
2. `confirmSelect()` tác động lên connection hay channel?
3. `getNextPublishSeqNo()` có ý nghĩa gì?
4. Vì sao phải đăng ký pending trước `basicPublish`?
5. `multiple=true` khác `multiple=false` ở điểm nào?
6. Pending `{10,11,12,13}` và ACK `(12,true)` còn entry nào?
7. Pending `{10,13,15}` và NACK `(13,true)` phải xử lý NACK của ai?
8. Tại sao `ConcurrentSkipListMap` phù hợp hơn HashMap?
9. Khi callback NACK, vì sao không publish lại ngay trên callback?
10. Vì sao một NACK không luôn chứng minh mọi queue đều chưa từng nhận?
11. ACK của publisher khác ACK của consumer thế nào?
12. Khi mandatory return đi cùng confirm ACK, outcome đầy đủ là gì?
13. Vì sao `basic.return` không thể ghép trực tiếp bằng raw sequence?
14. `eventId` và `attemptId` phải được sinh như thế nào khi retry?
15. Mất connection làm trạng thái pending thành NACK hay UNKNOWN?
16. Timeout scanner và confirm callback cạnh tranh cần atomic transition gì?
17. Vì sao sequence number phải có channel generation?
18. Spring `CorrelationData` giải quyết bài toán gì?
19. `getFuture()` và `getReturn()` trả lời hai câu hỏi khác nhau nào?
20. Tại sao outbox đã được triển khai vẫn cần inbox idempotency?
21. Prefetch của consumer có thay thế giới hạn publisher pending không?
22. Khi quorum queue chậm, bạn cần xem metric nào?
23. Pending map RAM rỗng có chứng minh toàn bộ event đã được consumer xử lý không?
24. Khi có ACK `multiple=true` cho 10 entries, phải release bao nhiêu slots?
25. Trước shutdown publisher, cần xử lý những outstanding attempts nào?

## 26. Checklist production

- [ ] Bật confirm mode trên từng Java publisher channel hoặc Spring correlated confirms.
- [ ] Confirm listeners được đăng ký trước publish.
- [ ] Lấy sequence rồi put pending **trước** khi gọi `basicPublish`.
- [ ] Dùng map thread-safe, ordered khi cần xử lý `multiple=true`.
- [ ] Dùng inclusive bound `≤sequence` và xử lý từng entry trong dải.
- [ ] ACK/NACK/timeout không hoàn tất cùng entry hai lần trong RAM.
- [ ] Correlation có channel generation, seq, eventId và attemptId.
- [ ] Callback không retry trực tiếp/không I/O blocking kéo dài.
- [ ] Có bounded handoff và durable outbox cho event quan trọng.
- [ ] Có giới hạn inflight count và pending bytes.
- [ ] Có timeout, backoff, reconciliation và UNKNOWN state.
- [ ] Có recovery policy khi channel/connection mất.
- [ ] Có mandatory returns/AE monitoring nếu route vào queue là bắt buộc.
- [ ] Không đánh đồng publisher ACK với consumer processing.
- [ ] Consumer có idempotent event ID và ACK sau xử lý.
- [ ] Đánh giá fanout/multi-queue/overflow/quorum confirm semantics.
- [ ] Có metrics pending count, bytes, latency, NACK, return, UNKNOWN và outbox age.
- [ ] Đã unit-test ACK/NACK `multiple=true` và race timeout.
- [ ] Đã thử restart publisher và mất confirm trong vhost/queue lab.
- [ ] Không log payload lớn, PII hoặc secrets; quản lý RabbitMQ permissions/TLS.
- [ ] Đã kiểm tra phiên bản RabbitMQ Java Client/Spring AMQP khi dùng API cụ thể.

## 27. Tổng kết

Xử lý publisher confirms bất đồng bộ giúp publisher gửi nhiều message mà vẫn theo dõi kết quả broker. Cốt lõi là **danh sách pending chính xác theo từng channel**:

1. Bật `confirmSelect()` và listener.
2. Lấy `getNextPublishSeqNo()`, ghi pending **trước** `basicPublish()`.
3. ACK/NACK `multiple=false` xử lý một entry.
4. ACK/NACK `multiple=true` xử lý mọi entry **≤sequence**, dùng `headMap(seq,true)`.
5. Xóa pending sau khi ghi outcome, giải phóng slot đúng một lần.
6. Không retry trực tiếp trong callbacks; dùng coordinator và outbox có backoff.
7. Phân biệt **ACK**, **NACK**, **RETURNED+ACK** và **UNKNOWN**.
8. Cô lập sequence theo channel/generation, không dùng map long seq toàn hệ thống.
9. Spring AMQP dùng `CorrelationData.getFuture()` và `getReturn()` cho per-attempt feedback.
10. Consumer idempotency vẫn bắt buộc vì publisher retry có thể tạo duplicate logical events.

Làm tốt những bước này giúp tránh **pending leak, xác nhận sai event, retry loop, tăng RAM vô hạn và đánh dấu thành công nhầm**. Kết hợp với quorum capacity planning, dead-letter/retry, monitoring, phân quyền và graceful shutdown để vận hành RabbitMQ đáng tin cậy.

### Tài liệu tham khảo

- [RabbitMQ — Reliable Publishing with Publisher Confirms (Java Tutorial 7)](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [Spring AMQP — AmqpTemplate and Correlated Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Connection and Publisher Confirm Settings](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)

