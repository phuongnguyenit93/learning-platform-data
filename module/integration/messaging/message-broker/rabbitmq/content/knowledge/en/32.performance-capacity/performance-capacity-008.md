# Gửi theo lô, xác nhận theo lô và giới hạn độ trễ

## Mục tiêu học tập

Trong hệ thống nhắn tin bất đồng bộ dùng RabbitMQ, một producer có thể phải phát hàng nghìn sự kiện `OrderCreated`, `PaymentConfirmed` hoặc job xử lý ảnh mỗi giây. Gửi từng message rồi **chờ publisher confirm** trước khi gửi tiếp thì dễ kiểm soát nhưng dễ bị độ trễ mạng và I/O disk kéo throughput xuống. Ngược lại, gom quá nhiều message để gửi/xác nhận cùng lúc có thể tăng throughput nhưng làm **message đầu tiên trong lô phải chờ**, tăng độ trễ p95/p99 và khuếch đại hậu quả khi connection mất.

Bài thuộc chương **Hiệu năng và dung lượng** của module RabbitMQ, kết nối kiến thức exchange, queue, binding, routing, Java Client/Spring AMQP, publisher confirms, consumer ACK, retry, DLX, quorum queues, backpressure và observability. Sau bài bạn có thể:

1. Phân biệt **gửi nhiều AMQP messages liên tiếp**, **đợi publisher confirms theo lô**, và **gộp nhiều payload thành một AMQP message**.
2. Tính ảnh hưởng của `batchSize`, `maxBytes`, `maxWait` và số message **in-flight** đến throughput và latency.
3. Triển khai `Channel.confirmSelect()`, `waitForConfirmsOrDie()`, `addConfirmListener()` và xử lý `multiple=true` an toàn.
4. Dùng `RabbitTemplate.invoke()`/`waitForConfirmsOrDie`, `CorrelationData`, và hiểu giới hạn của `BatchingRabbitTemplate`.
5. Hiểu vì sao publisher confirm ACK khác consumer ACK, và vì sao timeout có thể là **trạng thái chưa xác định**.
6. Áp dụng bounded in-flight, memory/backpressure, durable outbox, idempotency và phân loại lỗi để tránh mất/trùng sự kiện.
7. Đặt ngân sách độ trễ p95/p99, quan sát confirm latency và xây dựng benchmark/lab trên classic/quorum queue.
8. Chọn chiến lược phù hợp với workload cần **thông lượng cao**, **latency thấp** hoặc **độ bền dữ liệu cao**.

> **Phạm vi:** AMQP 0-9-1 qua RabbitMQ Java Client và Spring AMQP. Các ngưỡng, tỷ lệ tăng throughput và độ trễ trong bảng ví dụ chỉ là **kịch bản tính toán minh họa**, không phải kết quả benchmark của hệ thống người học. Đo lại trên broker, disk, network, loại queue, payload và phiên bản thực tế trước khi chốt production.

## 1. Ba khái niệm đều được gọi là “batching” nhưng khác nhau

Đây là điểm quan trọng nhất của bài.

| Cách làm | AMQP messages được broker thấy | Publisher xác nhận thế nào? | Ảnh hưởng đến consumer |
| --- | --- | --- | --- |
| **A — Publish pipelined:** gọi `basicPublish` nhiều lần không chờ mỗi lần | Vẫn là **N message độc lập** | Nhận confirms bất đồng bộ theo từng sequence/tag | Consumer nhận N delivery độc lập |
| **B — Synchronous confirm batches:** gửi N messages rồi gọi `waitForConfirmsOrDie` một lần | Vẫn là **N message độc lập** | Chờ mọi confirm của batch (nếu thành công) | Consumer nhận N delivery độc lập |
| **C — Payload batching:** gộp N payload thành **một message vật lý** | **1 AMQP message** chứa N records | Confirm cho message vật lý tổng hợp | Consumer phải biết cách tách records |

**Ví dụ quy mô:**

```text
A. Pipelined publishing:
   publish(E1), publish(E2), publish(E3)
   -> broker nhận 3 AMQP messages
   <- confirm tag1 / tag2 / tag3 (có thể grouped)

B. Confirm theo nhóm:
   publish(E1), publish(E2), publish(E3)
   waitForConfirmsOrDie(timeout)
   -> broker vẫn nhận 3 AMQP messages
   -> producer chờ cả nhóm được xác nhận

C. Payload batching:
   encodeBatch([E1,E2,E3]) -> publish(BATCH)
   -> broker nhận 1 AMQP message
   -> 1 confirm cho BATCH
   -> consumer phải de-batch để xử lý E1/E2/E3
```

**Không nhầm** “RabbitMQ có thể gộp publisher confirms bằng cờ `multiple=true`” với “RabbitMQ tự gộp payload của nhiều message thành một bản tin”. Publisher confirms nhóm làm giảm số sự kiện xác nhận/giao thức, **không** thay đổi số message được route vào queue.

### Một ví dụ nghiệp vụ

Nếu ba sự kiện `order.created` dành cho ba order độc lập, chiến lược A/B giúp mỗi order có routing, TTL, dead-letter và idempotency riêng. Chiến lược C buộc consumer diễn giải một **envelope chung**, dẫn đến câu hỏi: một record lỗi thì ACK/NACK cả batch hay xử lý riêng từng record? Vì vậy không chọn payload batching chỉ vì thấy throughput cao hơn.

## 2. Throughput, latency và ngân sách độ trễ

### 2.1. Các số đo không thể thay thế nhau

| Chỉ số | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| Producer throughput | messages/second | Số message producer phát đi mỗi giây |
| Confirmed throughput | confirmed messages/second | Số publish được broker xác nhận mỗi giây |
| End-to-end throughput | business events completed/second | Số event hoàn tất nghiệp vụ; thường khác confirmed throughput |
| Publish→confirm latency | milliseconds | Thời gian từ lúc publish đến lúc producer biết ACK/NACK |
| Enqueue/batch wait | milliseconds | Thời gian payload nằm chờ trong buffer trước khi publish |
| Consumer processing latency | milliseconds | Thời gian từ delivery đến DB/business commit |
| End-to-end latency | milliseconds | Từ lúc event phát sinh đến khi business downstream hoàn tất |
| p50, p95, p99 | milliseconds | Các phân vị; p99 là mức mà khoảng 99% quan sát không vượt qua |
| In-flight messages | count, bytes | Publish đã gửi nhưng chưa có confirm; quyết định memory/risk window |

**p99 quan trọng:** tăng throughput trung bình không đủ nếu 1% yêu cầu chậm nhất đã vượt deadline. Đánh giá **cả p50/p95/p99**, không chỉ mean hoặc số messages/second.

### 2.2. Độ trễ end-to-end có nhiều thành phần

\[
L_{\mathrm{e2e}} =
L_{\mathrm{buffer}}+
L_{\mathrm{send}}+
L_{\mathrm{broker/queue}}+
L_{\mathrm{queue\ wait}}+
L_{\mathrm{consumer}}+
L_{\mathrm{downstream}}
\]

Đây là sơ đồ ngân sách gần đúng, không phải mọi thành phần luôn hoàn toàn nối tiếp: publish và consumer có thể chạy song song, có retry, hoặc bắt đầu xử lý trước khi publisher thấy confirm. Tuy vậy nó giúp nhận ra **batch wait không phải độ trễ duy nhất**.

Ví dụ SLO: event cần được hoàn thành trong 500 ms ở p95. Nếu dành 50 ms để gom lô, 100 ms confirm/broker, 50 ms queue wait và 200 ms consumer, còn **100 ms** cho network jitter, DB variance và các bước khác. Nếu batch wait tăng từ 50 lên 400 ms, SLO khó đạt dù throughput producer tăng.

```mermaid
flowchart LR
    A["Event được tạo"] --> B["Buffer tối đa maxWait"]
    B --> C["basic.publish"]
    C --> D["Broker accept / replicate"]
    D --> E["Publisher confirm"]
    D --> Q[("Queue Ready")]
    Q --> F["Consumer xử lý + ACK"]
    E -. "Không đồng nghĩa consumer hoàn tất" .-> F
```

### 2.3. Throughput và latency tạo đánh đổi

Giả sử RTT từ ứng dụng đến broker là 20 ms. Nếu producer **đợi confirm từng message** và chỉ có một publish outstanding, throughput lý tưởng từ riêng bước chờ có thể bị giới hạn xấp xỉ:

\[
T_{\text{one-at-a-time}}\ \lesssim\
\frac{1}{0.020\ \mathrm{s}}=50\ \mathrm{messages/s}
\]

Đây là ví dụ **mô hình hóa giới hạn do chờ**, chưa tính encode, network transfer, disk, Raft và scheduler. Nếu cho phép 100 publish outstanding và broker đủ năng lực, ta có thể tận dụng chờ đợi để tăng throughput đáng kể, **không phải** cam kết throughput sẽ là 5.000 messages/s.

Định luật Little cho hệ thống ổn định giúp kiểm tra quy mô in-flight:

\[
N_{\mathrm{inflight}}\approx
\lambda_{\mathrm{confirmed}}\times W_{\mathrm{confirm}}
\]

Trong đó `lambda` là confirmed throughput (messages/s), `W` là **thời gian chờ confirm trung bình** (seconds). Ví dụ 2.000 messages/s và confirm latency trung bình 0,04 s cho khoảng **80 messages outstanding** tại trạng thái ổn định. Đây là ước lượng, không dùng p99 thay mean rồi coi đó là đẳng thức.

## 3. Publisher confirm là gì và xác nhận “đủ” đến đâu?

Trong RabbitMQ AMQP 0-9-1, publisher confirms bật **theo channel**:

```java
Channel channel = connection.createChannel();
channel.confirmSelect();
// Sau đó publish và chờ/nhận các basic.ack/basic.nack của broker.
```

Với một publish được route tới durable queue, confirm phụ thuộc message/queue durability và thao tác ghi cần thiết; với **quorum queue**, confirm phản ánh message đã được chấp nhận bởi majority replicas theo semantics của queue. Broker có thể gửi confirms **bất đồng bộ**, không bảo đảm delay cố định hoặc luôn theo thứ tự publish. Cụ thể message persistent/durable có thể chịu độ trễ do disk flushing hoặc Raft replication.

**Publisher confirm ACK không phải:**

- Consumer đã nhận delivery hoặc ACK.
- Consumer đã ghi database/hoàn tất API.
- Giao dịch database + RabbitMQ là atomic.
- Message chắc chắn được route tới queue **mong muốn** nếu không kiểm tra mandatory returns.
- Bảo đảm dữ liệu sẽ sống qua **mọi sự cố tưởng tượng được**, như mất vĩnh viễn toàn bộ majority.

### Mandatory returns phải đi kèm

Một publish có exchange tồn tại nhưng routing key **không match queue** có thể được broker `basic.ack` (publish đã được xử lý, nhưng không có queue đích). Để phát hiện tình huống này, producer bật `mandatory=true` và xử lý `basic.return`, thường đến trước confirm ACK.

```text
publish(E42, mandatory=true)
    | có queue đích?        -> broker accept -> confirm ACK/NACK
    | không có queue đích?  -> basic.return(NO_ROUTE) -> confirm ACK

ACK + basic.return => UNROUTABLE, KHÔNG phải delivered tới queue nghiệp vụ.
```

Với exchange **không tồn tại**, broker có thể đóng channel bằng lỗi giao thức; đó không phải `basic.return` thông thường. Ứng dụng phải phân biệt config/routing errors với network/temporary errors.

## 4. Cơ chế group confirm: sequence number và multiple

Khi một channel vào confirm mode, client theo dõi publisher sequence number; mỗi publish có một sequence trong channel đó. Broker gửi:

- `basic.ack(deliveryTag, multiple=false)`: chỉ xác nhận publish mang sequence `deliveryTag`.
- `basic.ack(deliveryTag, multiple=true)`: xác nhận **tất cả publish chưa được settle có sequence ≤ deliveryTag**.
- `basic.nack(deliveryTag, multiple=...)`: cùng quy tắc chọn đối tượng, nhưng broker từ chối nhóm tương ứng.

Ví dụ:

```text
Published: #1 #2 #3 #4 #5 #6
Pending:   {1,2,3,4,5,6}

Broker: basic.ack(tag=4, multiple=true)
=> Mark ACK: 1,2,3,4
=> Pending: {5,6}

Broker: basic.nack(tag=6, multiple=false)
=> Mark NACK: 6
=> Pending: {5}

Broker: basic.ack(tag=5, multiple=false)
=> Pending: {}
```

**Không** giả định một confirm callback luôn đại diện cho đúng một message. Cũng đừng nhầm publisher confirm sequence trên channel **publisher** với consumer delivery tag trên channel **consumer**: hai namespace độc lập, reset/đổi khi tạo channel mới.

## 5. Chiến lược 1 — xác nhận từng message: dễ hiểu nhưng tốn chờ

Ví dụ Java Client minh họa:

```java
package com.example.rabbitmq.performance;

import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

public final class OneByOnePublisher {
    public static void send(
            Channel channel, String exchange,
            String routingKey, Iterable<String> payloads)
            throws Exception {

        channel.confirmSelect(); // Gọi một lần cho channel mới.

        for (String payload : payloads) {
            channel.basicPublish(
                    exchange, routingKey, true, null,
                    payload.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
```

Đây là mẫu **chỉ mô tả cơ chế**, chưa có callback xử lý `basic.return`, chưa có outbox và property persistence. Trong production, phải cấu hình `contentType=application/json`, delivery mode persistent khi cần và xử lý trả lại message.

**Điểm mạnh:** dễ suy luận message nào đang đợi, số in-flight tối đa gần 1. **Điểm yếu:** với broker ở xa, mỗi message buộc đợi ít nhất một vòng confirm trước khi gửi tiếp, khiến channel không tận dụng đầy đủ băng thông và khả năng ghi/replication theo batch của broker.

## 6. Chiến lược 2 — gửi N messages rồi đợi confirm chung

Với batch confirm, message vẫn là các AMQP deliveries riêng biệt; producer chỉ **đợi xác nhận một lần cho cả đợt**. RabbitMQ Java Client cung cấp `Channel.waitForConfirmsOrDie(timeout)`.

### 6.1. Java Client batch confirm đồng bộ

```java
package com.example.rabbitmq.performance;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class FixedBatchConfirmPublisher {
    private static final int BATCH_SIZE = 100;
    private static final long CONFIRM_TIMEOUT_MS = 5_000;

    public record Event(String eventId, String jsonBody) {}

    public void publish(
            Channel channel,
            String exchange,
            String routingKey,
            List<Event> events) throws Exception {

        // Ví dụ: dùng một channel mới do caller quản lý.
        channel.confirmSelect();

        int pendingCount = 0;
        for (Event event : events) {
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(event.eventId())
                            .contentType("application/json")
                            .deliveryMode(2)
                            .build();

            channel.basicPublish(
                    exchange, routingKey, true, props,
                    event.jsonBody().getBytes(StandardCharsets.UTF_8));

            pendingCount++;
            if (pendingCount == BATCH_SIZE) {
                channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
                pendingCount = 0;
            }
        }

        // Bắt buộc flush batch cuối nếu số message không chia hết.
        if (pendingCount > 0) {
            channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
        }
    }
}
```

**Cách hoạt động:** publisher gọi `basicPublish` 100 lần liên tiếp, rồi chờ các confirms của 100 messages. Nếu toàn bộ được ACK trong timeout, chuyển sang đợt tiếp theo. Nếu NACK hoặc timeout, method ném exception — producer **không biết chính xác** các messages nào đã được broker nhận nếu chỉ dùng phương thức này.

> **Giới hạn của ví dụ:** code chưa có `ReturnListener`; `mandatory=true` chỉ khiến broker phát return nếu unroutable, **không** làm `waitForConfirmsOrDie` thất bại mặc định cho return. Code mẫu cũng chưa tự retry: production cần durable outbox lưu `eventId`, theo dõi từng attempt và không đánh dấu đã route thành công nếu nhận `basic.return`.

### 6.2. Vì sao timeout một batch không đồng nghĩa N messages bị mất?

Giả sử batch gồm `E1..E100`, và connection mất khi 95 publish đã được broker confirm, 3 message đã commit nhưng confirm chưa đến, 2 message chưa tới broker. Nếu producer không thu thập confirms theo từng sequence, nó chỉ biết **batch incomplete/UNKNOWN**.

**Sai:** “Cả 100 message chắc chắn chưa publish, phát lại toàn bộ không gây trùng.”

**Đúng:** “Không xác định được từng message; giữ nguồn sự kiện bền vững và retry có kiểm soát. Một số event có thể tạo **duplicate physical deliveries**, nên consumer cần idempotency.”

### 6.3. Batch count và byte limit phải kết hợp

Batch cố định 100 message có thể rất khác nhau về kích thước:

| Payload mỗi message | 100 messages | Ý nghĩa |
| ---: | ---: | --- |
| 0,5 KiB | ~50 KiB body | Phù hợp thử nghiệm nhỏ |
| 10 KiB | ~1 MiB body | Tăng bandwidth và buffer đáng kể |
| 1 MiB | ~100 MiB body | Quá lớn cho nhiều pipeline, có nguy cơ quá tải |

Không chỉ dùng `BATCH_SIZE`. Nếu producer có buffer gom lô, nên có **ba giới hạn**: số records, tổng bytes và thời gian chờ. Ngoài ra, có giới hạn toàn bộ messages/bytes **chưa có confirm**. Một message đơn lẻ vượt maxBytes phải được **reject theo contract**, không âm thầm tạo một batch quá lớn.

## 7. Chiến lược 3 — Publisher confirms bất đồng bộ, cửa sổ in-flight có giới hạn

Publisher không cần đợi từng `basic.ack` để tiếp tục gửi message tiếp theo. Java Client hỗ trợ callback:

```java
channel.confirmSelect();
channel.addConfirmListener(
        (sequenceNumber, multiple) -> onAck(sequenceNumber, multiple),
        (sequenceNumber, multiple) -> onNack(sequenceNumber, multiple));
```

Trong mô hình **pipelined publishing**, producer gửi liên tục trong **cửa sổ tối đa** cho phép, giữ map `publishSeqNo → eventId/attemptId`. Khi callback ACK/NACK đến:

1. Giải phóng những sequence đã settle theo `multiple`.
2. Ghi kết quả vào một **completion queue** hoặc hệ thống state machine nhanh.
3. Nhả slot để publisher có thể gửi event tiếp theo.
4. Phần persistence/retry được thực hiện ngoài I/O callback thread.

```mermaid
sequenceDiagram
    autonumber
    participant O as Durable Outbox
    participant P as Publisher Thread
    participant B as RabbitMQ
    participant K as Confirm Callback
    participant S as Settlement Worker
    P->>O: Đọc eventId E1..E4 chưa xác nhận
    P->>B: basic.publish(E1..E4), không chờ từng ACK
    Note over P: Bounded in-flight = 4
    B-->>K: basic.ack(tag=3, multiple=true)
    K->>S: ACK E1,E2,E3
    K-->>P: Nhả 3 slots
    S->>O: Đánh dấu confirmed khi routing hợp lệ
    B-->>K: basic.nack(tag=4, multiple=false)
    K->>S: NACK E4
    S->>O: Giữ E4, retry có backoff
```

**Điểm mấu chốt:** confirm listener có thể chạy trong thread riêng của thư viện; không gọi `basicPublish` hoặc thao tác RabbitMQ blocking trực tiếp từ Java Client I/O callback. Không thực hiện JDBC transaction lâu trong callback; chuyển kết quả cho worker khác.

### 7.1. Java Client — cửa sổ bounded và map confirm

Ví dụ dưới minh họa **một publishing thread** sở hữu channel. `OutboxWorker` ở tầng ứng dụng phải lấy và ghi nhận các settlements; code không cố tạo một project production hoàn chỉnh.

```java
package com.example.rabbitmq.performance;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;

public final class BoundedAsyncConfirmPublisher {
    private static final int MAX_IN_FLIGHT = 500;

    public enum Status { ACK, NACK, UNKNOWN }
    public record Settlement(String eventId, Status status) {}

    private final Semaphore slots = new Semaphore(MAX_IN_FLIGHT);
    private final ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();
    private final ConcurrentLinkedQueue<Settlement> completed =
            new ConcurrentLinkedQueue<>();

    public void enableOnNewChannel(Channel channel) throws Exception {
        channel.confirmSelect();

        channel.addConfirmListener(
                (tag, multiple) -> settle(tag, multiple, Status.ACK),
                (tag, multiple) -> settle(tag, multiple, Status.NACK));
    }

    // Chỉ một thread gọi method này trên cùng channel.
    public void publish(
            Channel channel, String exchange,
            String routingKey, String eventId, String json)
            throws Exception {

        // Backpressure khi chưa nhận đủ confirms của các publish trước.
        slots.acquire();
        long seq = channel.getNextPublishSeqNo();
        pending.put(seq, eventId);

        var properties = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        try {
            channel.basicPublish(
                    exchange, routingKey, true, properties,
                    json.getBytes(StandardCharsets.UTF_8));
        }
        catch (Exception ex) {
            // Publish có thể đã gửi một phần: trạng thái không chắc chắn.
            if (pending.remove(seq) != null) {
                completed.add(new Settlement(eventId, Status.UNKNOWN));
                slots.release();
            }
            throw ex;
        }
    }

    private void settle(long tag, boolean multiple, Status status) {
        if (multiple) {
            var snapshot = new ArrayList<>(
                    pending.headMap(tag, true).entrySet());
            for (Map.Entry<Long, String> item : snapshot) {
                if (pending.remove(item.getKey(), item.getValue())) {
                    completed.add(
                            new Settlement(item.getValue(), status));
                    slots.release();
                }
            }
        }
        else {
            String eventId = pending.remove(tag);
            if (eventId != null) {
                completed.add(new Settlement(eventId, status));
                slots.release();
            }
        }
    }

    // Gọi liên tục từ worker KHÁC, không phải confirm callback thread.
    public Settlement pollCompleted() {
        return completed.poll();
    }
}
```

**Những giới hạn cần bổ sung trước production:**

- Code là một **mechanism demo**: khi connection/channel đóng, phải settle toàn bộ `pending` thành `UNKNOWN`, giải phóng slots, tái tạo channel và xác lập sequence mapping mới. Không dùng sequence cũ cho channel mới.
- `ConcurrentLinkedQueue` có thể tăng bộ nhớ nếu settlement worker ngừng chạy; production cần **completion queue bounded** hoặc khả năng durable reconcile khi queue kết quả đầy. Không được âm thầm làm mất kết quả rồi xóa event trong outbox.
- Nếu một callback NACK và một ACK callback xuất hiện gần nhau, `pending.remove` có điều kiện giúp tránh release permit hai lần cho cùng sequence. Trên một channel thực tế broker chỉ settle một publish bằng ACK hoặc NACK.
- Map eventId chỉ có thể đối soát nếu business source đã có **durable outbox**; sau crash, map trong RAM mất nhưng event vẫn nằm ở outbox.
- `mandatory=true` yêu cầu **ReturnListener** riêng. `ACK` chỉ được kết luận **CONFIRMED/ROUTED** khi **không** có return tương ứng. Correlate return bằng `messageId`/attempt metadata hoặc cơ chế cao cấp đáng tin; không chỉ nhìn sequence callback.
- Callback không nên sleep, giữ lock lâu, gọi `basicPublish` hay write database blocking. Đưa retry sang sender worker.
- Đây là mẫu **một publisher thread/channel**; chia sẻ `Channel` cho nhiều concurrent publishers là thiết kế không an toàn về wire framing nếu không có đồng bộ phù hợp.

### 7.2. Bounded in-flight khác batch size

`BATCH_SIZE=100` là kích thước nhóm chờ hoặc nhóm payload; `MAX_IN_FLIGHT=500` là số message **đã gửi nhưng chưa settle** trên channel/worker. Chúng có thể độc lập:

```text
Batch flush: tối đa 100 records hoặc 20ms hoặc 256KiB
Confirm window: tối đa 500 AMQP messages
Outstanding: 480

Nếu publisher muốn gửi thêm 100 messages:
  chỉ còn 20 slots -> phải chờ confirm hoặc
  áp backpressure, không bơm 100 vô hạn vào RAM.
```

Trong production, giới hạn cả **outstanding bytes**, vì 500 messages 1 KiB khác xa 500 messages 1 MiB. Khi payload có kích thước lớn biến thiên, nên có cả semaphore/count limit lẫn byte budget.

## 8. Thiết kế lô bằng số lượng, byte size và thời gian chờ

Một batcher nên có ít nhất ba điều kiện flush:

\[
\operatorname{flush}\iff
(count\geq N_{\max})
\lor(bytes\geq B_{\max})
\lor(elapsed\geq W_{\max})
\]

Ví dụ để **khảo sát, không phải cấu hình mặc định production**:

```yaml
publisher:
  batch:
    max-messages: 100
    max-bytes: 262144      # 256 KiB payload
    max-wait-ms: 20
  confirms:
    timeout-ms: 5000
    max-in-flight-messages: 500
    max-in-flight-bytes: 8388608  # 8 MiB
```

### 8.1. Batch size càng lớn có luôn tốt?

Không. Khi volume thấp, producer phải **đợi đủ N message** nếu không có maxWait. Nếu arrival rate gần đều là `lambda` events/s, khoảng đợi tích lũy một batch count N lý tưởng là:

\[
W_{\mathrm{fill}}\approx\frac{N-1}{\lambda}
\]

Nếu event đến 20/s, `N=100`, thời gian chờ đạt đủ 100 event có thể gần **4,95 giây**. Đó là không chấp nhận được nếu API/event deadline là 200 ms. `maxWait=20ms` giúp flush partial batch, nhưng ở volume thấp throughput cải thiện nhờ batching có thể không đáng kể.

Nếu một batch đủ N với thời điểm arrival đều, average buffer wait của các event trong batch khoảng:

\[
E[W_{\mathrm{buffer}}]\approx\frac{N-1}{2\lambda}
\]

Hai công thức là mô hình **đều đặn** và chưa tính timer scheduler jitter; traffic burst/Poisson, heavy-tail và backpressure làm kết quả thực khác đi. Đo p95/p99 mới xác định được cấu hình.

### 8.2. Giới hạn số byte quan trọng hơn số phần tử khi size khác nhau

Không nên tạo batch 100 messages nếu một record lớn bất thường đã chiếm 10 MiB. Batcher có thể:

1. Validate `body.length <= perMessageLimit` trước khi chấp nhận.
2. Nếu thêm message làm vượt `maxBytes`, flush batch hiện tại trước.
3. Nếu bản thân message đã vượt limit, reject/quarantine theo contract; không chèn vào batch lớn hơn.
4. Nếu `maxWait` tới hạn dù mới có 1–2 messages, flush partial batch.
5. Trước khi publish, kiểm tra **in-flight count + bytes budgets**; không chỉ aggregate tại app rồi gửi vượt tốc độ broker.

### 8.3. Timer maxWait không phải deadline confirm

Phân biệt:

| Đồng hồ | Bắt đầu | Kết thúc / timeout |
| --- | --- | --- |
| `maxWait` | Event vào batch buffer | Batch được flush ra transport |
| `confirmTimeout` | Publish attempt gửi lên broker | Confirm ACK/NACK đến hoặc quá hạn |
| `businessDeadline` | Event hoặc yêu cầu nghiệp vụ được tạo | Consumer side effect hoàn tất |
| `retryBackoff` | Attempt bị NACK/UNKNOWN | Attempt tiếp theo được phát, có jitter |

Nếu SLO end-to-end=300ms mà `confirmTimeout=5s`, ứng dụng vẫn phải xử lý business deadline trước; confirm timeout không tự tạo latency SLO. **Timeout không có nghĩa broker chưa lưu message**, nên không thể tự động “gửi lại với event ID mới”.

### 8.4. Tail latency và hiện tượng head-of-line blocking

Với batch confirm đồng bộ, 99 messages đã có ACK nhưng message thứ 100 chưa settle có thể giữ cả producer thread ở `waitForConfirmsOrDie`. Đây là **head-of-line blocking** tại boundary batch. Batch lớn thường làm throughput tốt nhưng có thể làm p99 tệ hơn nếu có một số messages chậm do disk/route/quorum.

Async confirms xử lý từng sequence giúp một event đã được ACK tiến trạng thái mà không phải chờ “message chậm nhất trong lô”. Đổi lại, logic correlation/retry và bounded window phức tạp hơn.

## 9. Spring AMQP: hai kiểu batching và confirms không được trộn

Trong Spring, cần phân biệt hai APIs:

1. **`RabbitTemplate.invoke()` + `waitForConfirmsOrDie()`**: gửi nhiều AMQP messages **độc lập** trên cùng scoped channel rồi đợi confirm cả nhóm.
2. **`BatchingRabbitTemplate` + `SimpleBatchingStrategy`**: gộp **nhiều payload ứng dụng thành một AMQP message vật lý** có định dạng batch, receiver phải de-batch.

Hai cơ chế có tác động khác nhau đến retry, DLQ và broker queue depth. **Không** dùng `BatchingRabbitTemplate` chỉ vì muốn đợi publisher confirms theo lô.

### 9.1. Dependency

Với Spring Boot 3.x/4.0–4.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Với Spring Boot 4.2+ và AMQP 0-9-1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Trong một project chỉ dùng starter phù hợp với nhánh Spring Boot, để BOM quản lý phiên bản Spring AMQP/Java Client. Ví dụ tiếp theo minh họa API; khi chạy thực tế, cần có `orders.events` exchange, `orders.created` routing key và queue/binding đúng.

### 9.2. Spring RabbitTemplate.invoke — confirm batch

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: simple
    publisher-returns: true
    template:
      mandatory: true
```

`publisher-confirm-type=simple` phù hợp ví dụ dùng scoped operations/wait; nếu cần đối soát **từng message** theo `CorrelationData`, dùng `correlated` ở ví dụ sau và không trộn hai chiến lược trên cùng một attempt.

```java
package com.example.orders.publisher;

import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringConfirmBatchSender {
    private final RabbitTemplate rabbit;

    public record Event(String eventId, String json) {}

    public SpringConfirmBatchSender(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publishBatch(List<Event> events) {
        rabbit.invoke(template -> {
            for (Event event : events) {
                var p = new MessageProperties();
                p.setMessageId(event.eventId());
                p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

                template.send(
                        "orders.events", "orders.created",
                        new Message(event.json().getBytes(
                                StandardCharsets.UTF_8), p));
            }

            // Chờ tất cả outstanding publisher confirms trên channel
            // scoped của lần invoke này; không gọi ngoài invoke.
            template.waitForConfirmsOrDie(5_000);
            return null;
        });
    }
}
```

`RabbitTemplate.waitForConfirmsOrDie` chỉ hợp lệ **trong scope `invoke()`**, vì channel được Spring cache/quản lý và phương thức cần dedicated channel trong scope đó. Code vẫn phải quản lý lỗi returned/unroutable và ngoại lệ/timeout bằng outbox. Không dùng `@Transactional` với channel transactions để “tăng an toàn” cho confirms: transaction mode và confirm mode trên **cùng channel** không thể được dùng đồng thời, và AMQP transaction không biến DB + RabbitMQ thành XA.

### 9.3. Spring RabbitTemplate.correlated — confirm theo eventId

Nếu cần giảm wait thời gian thực trên publisher thread, cấu hình:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Code gửi một attempt và xử lý future:

```java
package com.example.orders.publisher;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class CorrelatedPublisher {
    private final RabbitTemplate rabbit;
    private final PublishSettlementSink sink;

    public CorrelatedPublisher(
            RabbitTemplate rabbit, PublishSettlementSink sink) {
        this.rabbit = rabbit;
        this.sink = sink;
    }

    public void sendAttempt(
            String eventId, String json) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        var correlation = new CorrelationData(attemptId);

        rabbit.convertAndSend(
                "orders.events", "orders.created",
                json, correlation);

        correlation.getFuture().orTimeout(
                5, TimeUnit.SECONDS).whenComplete((confirm, error) -> {

            if (error != null) {
                sink.enqueueUnknown(eventId, attemptId);
                return;
            }
            if (!confirm.isAck()) {
                sink.enqueueNack(eventId, attemptId);
                return;
            }
            if (correlation.getReturn() != null) {
                sink.enqueueUnroutable(eventId, attemptId);
                return;
            }
            sink.enqueueConfirmed(eventId, attemptId);
        });
    }
}
```

`PublishSettlementSink` là một interface do ứng dụng triển khai với các phương thức `enqueueUnknown`, `enqueueNack`, `enqueueUnroutable`, `enqueueConfirmed`. **Không** tự coi completion callback là database transaction an toàn: callback cần giao kết quả cho worker/outbox đã có chính sách durability. `orTimeout` làm future hoàn thành exceptionally khi hết thời gian; nếu confirm thực sự tới trễ, outbox reconciliation phải xử lý sự không chắc chắn này. Người học cần dùng **business eventId không đổi**, nhưng `attemptId` mới cho mỗi lần publish.

**Chú ý:** `RabbitTemplate.convertAndSend(String json, ...)` có thể đặt content type theo converter mặc định, không mặc định chắc chắn là `application/json`. Muốn interoperability chuẩn JSON, cấu hình converter JSON/MessagePostProcessor phù hợp và đặt `messageId`/`contentType` rõ ràng; không dựa vào tên biến `json`.

### 9.4. Spring BatchingRabbitTemplate: một AMQP envelope vật lý

Spring AMQP có:

- `BatchingRabbitTemplate`.
- `SimpleBatchingStrategy(batchSize, bufferLimit, timeout)`.
- `TaskScheduler` để flush batch khi hết timeout.

Ví dụ wiring cho ứng dụng **đã chủ ý thiết kế wire format batch**:

```java
package com.example.orders.config;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration(proxyBeanMethods = false)
public class PhysicalBatchConfiguration {

    @Bean
    ThreadPoolTaskScheduler publisherBatchScheduler() {
        var scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("rabbit-batch-");
        return scheduler;
    }

    @Bean
    BatchingRabbitTemplate physicalBatchTemplate(
            ConnectionFactory connectionFactory,
            TaskScheduler publisherBatchScheduler) {

        var strategy = new SimpleBatchingStrategy(
                100, 256 * 1024, 20);

        return new BatchingRabbitTemplate(
                connectionFactory, strategy, publisherBatchScheduler);
    }
}
```

Batcher gửi physical message khi đủ count/byte hoặc hết timeout; `SimpleBatchingStrategy` chèn **4 byte length prefix** trước từng sub-message và đặt metadata `springBatchFormat=lengthHeader4`. Listener containers Spring AMQP thường **de-batch theo mặc định**. Đây là định dạng có contract rõ ràng, **không phải** broker tự hiểu JSON array.

**Lưu ý về giới hạn độ trễ:** `timeout` của `SimpleBatchingStrategy` được tài liệu Spring mô tả là khoảng thời gian để phát partial batch **khi không có hoạt động thêm message**; không nên mặc định hiểu là giới hạn cứng cho thời gian event **đầu tiên** nằm trong buffer dưới mọi mẫu traffic. Nếu SLO đòi `oldest-buffered-age <= maxWait` nghiêm ngặt, hãy có timer theo tuổi event đầu tiên hoặc chiến lược batching riêng, rồi kiểm thử thực tế. `bufferLimit` của chiến lược này cũng **không tự giới hạn một message đơn lẻ**, nên ứng dụng phải kiểm tra size trước khi gửi.

**Hệ quả cần quyết định trước khi bật**:

1. N sub-messages được gửi chung thành **một AMQP message** → một broker delivery tag cho envelope batch, không thể dùng broker ACK để xác nhận riêng từng sub-message.
2. Khi một record bị reject/de-batch thất bại, **cả physical batch có thể bị reject**. Phải thiết kế poison handling, DLQ và idempotency phù hợp.
3. Batcher giữ payload **trong RAM trước khi gửi**; crash trước flush có thể làm mất các events chưa được persist ở source. Cần outbox hoặc nguồn có thể tái tạo.
4. Routing key/exchange của `SimpleBatchingStrategy` phải tương thích trong một batch; không trộn các event cần các route khác nhau.
   Thuộc tính envelope của physical batch được lấy từ message đầu tiên; không dùng batch cho records có content type/TTL/headers cần giữ khác nhau nếu receiver phụ thuộc chúng.
5. Những API `send(..., CorrelationData)` của `BatchingRabbitTemplate` có thể **không tham gia batching** (xem Java API của version chạy). Không mặc định mỗi sub-event đều có một correlated confirm riêng.
6. Không phù hợp nếu mỗi event cần TTL, DLX, retry, priority hoặc xử lý lỗi độc lập ở **tầng broker**.
7. Phải kiểm tra `batchSize`, `bufferLimit` và `timeout` **theo byte và p99**, không chỉ đếm event.

**Khuyến nghị:** nếu mục tiêu chỉ là tăng publish throughput nhưng vẫn giữ message độc lập, ưu tiên **publisher confirm batching** hoặc **async pipelined confirms** trước khi chuyển wire format sang `BatchingRabbitTemplate`.

## 10. RabbitMQ broker có thể trở thành giới hạn dù producer batching tốt

Thông lượng không được quyết định chỉ bởi kích thước batch. Broker phải định tuyến, lưu queue, có thể fsync disk hoặc replicate qua Raft; các consumers cũng phải theo kịp.

| Yếu tố | Ảnh hưởng thường gặp | Cần quan sát |
| --- | --- | --- |
| Queue type: classic vs quorum | Quorum queue cần replica majority, chi phí replication; classic có semantics khác | Publisher confirm latency, queue type, Raft members |
| Persistent messages + durable queue | Có yêu cầu lưu trữ lâu bền; disk I/O ảnh hưởng confirms | Disk latency/throughput, alarms, confirm p99 |
| Số queue đích của exchange | Fanout/multi-binding có thể tạo nhiều bản sao queue | Route fanout, queue ingress và broker CPU |
| Message body size | Băng thông RAM, socket, serialization, disk | message bytes/s và body-size histogram |
| Network RTT/loss/jitter | Tăng confirm latency, retry, unknown outcomes | RTT/p99, connections, packet retransmits |
| Memory alarm / disk alarm | Có thể block publisher connections | blocked connections, disk free, memory watermark |
| Broker flow control | Publisher bị throttle khi queues/broker không theo kịp | Connection state `flow`, publish rate |
| Queue backlog | Tăng memory/disk và end-to-end latency | Ready/Unacked/Total, oldest age |
| Consumer ACK/prefetch | Consumer thiếu năng lực làm backlog tích lũy | ack rate, unacked, prefetch, processing p95 |
| Channel churn / connection churn | Tăng CPU/handshake/GC; mất confirms in-flight | Channels created/sec, client reconnects |

RabbitMQ có **connection flow control** và **memory/disk alarms** nhằm hạn chế producer gây quá tải. Nếu node chạm alarm, publisher connections có thể bị blocked, làm send/confirm latency tăng và timeout. Tăng batch size hoặc `maxInFlight` khi broker đã bị flow control thường chỉ **dồn thêm dữ liệu phía client**, không giúp broker xử lý nhanh hơn.

### 10.1. Confirms đối với durable/quorum queues

Publisher confirm là phản hồi về **mức xử lý của broker**, không phải consumer ACK. Thời điểm confirm phụ thuộc queue type, persistence và tình trạng replication:

- Với persistent messages được route vào durable queue, broker xác nhận sau khi đạt điều kiện lưu bền của queue; disk flushing theo đợt có thể làm một số confirms mất **hàng chục/hàng trăm milliseconds** dưới tải.
- Với quorum queue, message phải được nhóm quorum của queue chấp nhận theo Raft; một follower chậm, network partition hoặc disk bão hòa có thể làm confirm tail latency tăng.
- Với publish route vào nhiều queue, broker phải xét các destinations tương ứng trước khi confirm; không suy từ queue nhanh nhất.
- Message unroutable có thể vẫn được confirm ACK; `mandatory=true` và returns là cơ chế kiểm tra routing riêng.

Không cố sửa confirm p99 bằng `autoAck=true` ở consumer: consumer acknowledgement và publisher confirm là **hai cơ chế độc lập**.

### 10.2. Transactions không phải phiên bản “batch confirms” tốt hơn

AMQP `tx.select/tx.commit/tx.rollback` tạo một kiểu transaction trên channel. Nó làm tăng round trips và chi phí, không nên dùng như tối ưu throughput. **Publisher confirms và channel transactions không sử dụng đồng thời trên cùng channel**. Khi cần reliable high-volume publishing, dùng confirms + durable outbox thay vì gọi `txCommit()` chỉ để “gom message an toàn”.

## 11. Gặp lỗi giữa batch: quản lý UNKNOWN, NACK và UNROUTABLE

Với async publishing, sau mỗi attempt, một event nên có trạng thái rõ:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Outbox insert + DB commit
    PENDING --> INFLIGHT: basic.publish attempt
    INFLIGHT --> CONFIRMED: ACK, không return
    INFLIGHT --> UNROUTABLE: basic.return
    INFLIGHT --> NACKED: Publisher NACK
    INFLIGHT --> UNKNOWN: Timeout / connection closed
    UNKNOWN --> INFLIGHT: Retry cùng eventId, attemptId mới
    NACKED --> INFLIGHT: Retry có backoff
    UNROUTABLE --> PENDING: Fix route/topology trước retry
    CONFIRMED --> [*]: Đánh dấu outbox complete
```

**Không coi UNKNOWN là FAILED chắc chắn.** Confirm response có thể bị mất sau khi broker đã nhận message. Nếu retry lại bằng **event ID mới**, consumer không thể phát hiện trùng theo event ID. Sử dụng:

- `eventId` bất biến: nhận diện **business event**.
- `attemptId` riêng cho mỗi lần publish.
- `CorrelationData` hoặc sequence number: nhận diện một attempt/channel.
- `outbox_status`: PENDING, IN_FLIGHT, CONFIRMED, NACKED, UNKNOWN, UNROUTABLE.
- `inbox(eventId)` hoặc unique business constraint ở consumer để đảm bảo **side effect idempotent**.

### Ma trận lỗi của publisher batching

| Tình huống | Producer biết được gì? | Hướng xử lý |
| --- | --- | --- |
| Cả batch 100 messages được ACK | Broker đã accept từng publish theo confirms | Đánh dấu events confirmed nếu route hợp lệ |
| Một publish nhận NACK | Sequence nào bị từ chối nếu có async listener | Retry riêng event đó, backoff/idempotency |
| `waitForConfirmsOrDie` ném exception cho batch | Một hoặc nhiều publish không chắc chắn hoặc đã bị NACK | Đừng kết luận toàn bộ batch mất; giữ outbox, đối soát |
| Timeout trước confirm | Có thể message đã được commit | Đánh dấu UNKNOWN, retry cùng eventId |
| Connection đóng đột ngột | Pending confirm mapping trong RAM mất | Reconnect, reconcile outbox, retry an toàn |
| `basic.return(NO_ROUTE)` rồi ACK | Message đã được broker xử lý nhưng không route | Đánh dấu UNROUTABLE, điều tra binding/key |
| Exchange không tồn tại | Channel exception | Sửa topology/config, không retry nóng |
| Broker memory/disk alarm | Publisher bị blocked, confirm latency tăng | Backpressure, health alert, xử lý capacity |
| Producer crash trước flush in-memory payload batch | Batch chưa rời RAM | Khôi phục từ durable outbox |
| Consumer ACK lost sau DB commit | Delivery có thể redeliver | Inbox/idempotency, ACK sau commit |
| DLX/TTL/overflow loại message | Broker queue nguồn giảm nhưng business chưa xử lý | DLQ/return/expiry observability, data reconciliation |

### Retry nhiều lần không có nghĩa exactly-once

**At-least-once delivery** thường đạt được bằng publisher confirms/outbox và consumer acknowledgements. Khi confirm/ACK mất, hệ thống có thể giao lại message. Để đạt hiệu ứng *exactly-once* tại **database side effect**, phải triển khai idempotent transaction/unique constraint. Không viết tài liệu rằng `batching + publisher confirm` tự đem lại exactly-once across DB and broker.

## 12. Giới hạn độ trễ: chọn batch/window theo business SLO

Tuning bắt đầu từ mục tiêu latency và loại traffic, không phải `batchSize=1000` đặt tùy tiện.

| Workload | Ưu tiên | Chiến lược nên thử | Cần tránh |
| --- | --- | --- | --- |
| Thanh toán/đơn hàng trọng yếu | Data safety, p99 thấp, event ID rõ | Pipelined async confirms + bounded window; batch confirm nhỏ nếu đơn giản | Giữ event trong RAM nhiều giây đợi đầy batch |
| Clickstream/telemetry lớn | Throughput/CPU/network efficiency | Batch/window cao hơn, byte limit, maxWait phù hợp, replay từ source | Không đo bytes hoặc broker alarms |
| Công việc xử lý ảnh | Throughput và cách ly task lỗi | N AMQP messages độc lập, batch confirms, consumer idempotent | Physical batch khiến một job lỗi kéo cả lô |
| Backfill lịch sử | Total duration, bounded throughput | Chunking + confirm per chunk, outbox/checkpoint | Burst không giới hạn làm broker blocked |
| API đồng bộ cần response rất nhanh | End-to-end tail latency | Ít wait buffer, async workflow, clear acknowledgement contract | Hứa publish-confirm p99 là business completion p99 |
| Events rất nhỏ/lưu lượng thấp | Latency | Flush theo timeout ngắn, có thể không batching | Chờ đủ 100/1000 messages |

### 12.1. Một bảng cấu hình khảo sát

| Tình huống | Batch count để thử | `maxWait` để thử | In-flight window để thử | Chỉ số phải quyết định |
| --- | ---: | ---: | ---: | --- |
| Event quan trọng, có SLO p99 chặt | 1–20 | 0–5 ms | 50–200 | Confirm p99, E2E p99, outbox age |
| Transactional events thông thường | 20–100 | 5–20 ms | 100–500 | Confirm p95/p99, redelivery rate |
| Ingest throughput cao | 100–500 | 10–50 ms | 500–2000 | Broker CPU/disk, bytes/s, memory |
| Offline backfill | 100–1000 | Theo chunk scheduler | Bounded theo RAM/capacity | Thời gian hoàn tất, flow/alarms |

**Các con số trên chỉ là điểm bắt đầu để đo trong lab.** Một queue quorum với payload 100 KiB có thể cần cấu hình hoàn toàn khác classic queue với payload 100 B. Đặt per-message size limit và in-flight **byte budget** trước khi tăng hàng nghìn messages.

### 12.2. Deadline budget mẫu

Giả sử yêu cầu xử lý end-to-end ở p99 không quá **250ms**:

| Thành phần | Ngân sách mục tiêu minh họa |
| --- | ---: |
| Batch wait | ≤ 10 ms |
| Publish/network/confirm | ≤ 65 ms |
| Queue wait | ≤ 25 ms |
| Consumer transaction | ≤ 100 ms |
| Dự phòng biến thiên/thao tác khác | ≤ 50 ms |
| **Tổng ngân sách** | **250 ms** |

Đây là **budget thiết kế**, không cộng p99 độc lập của từng thành phần rồi coi kết quả là p99 end-to-end chính xác (các phân phối latency có tương quan/phức tạp). Nên đo **end-to-end p99 trực tiếp** bằng timestamp/event ID, đồng thời đo các bước để chẩn đoán.

### 12.3. Adaptive batching cần tiêu chí rõ ràng

Một thuật toán tự điều chỉnh hợp lý:

1. Khởi đầu `maxWait` nhỏ và `batchCount` vừa phải.
2. Nếu confirm p99 thấp, broker không flow/blocked, outbox lag thấp và SLO còn biên: thử tăng window/batch.
3. Nếu confirm p95/p99 tăng, memory/queue backlog lớn hoặc broker flow: giảm tốc publish/in-flight; **không tự động tăng batch** để che flow control.
4. Khi traffic thấp: flush bằng timeout, ưu tiên latency.
5. Khi traffic burst: giới hạn maxCount/maxBytes và giới hạn số đợt outstanding.
6. Khi overload: backpressure tại producer, fail fast/throttle theo policy, giữ events ở durable outbox thay vì RAM vô hạn.

Nên thay đổi **một tham số mỗi lần** và có kế hoạch rollback. Adaptive controller thiếu giới hạn có thể tự dao động, làm throughput và latency tệ hơn.

## 13. Observability: phải đo pipeline ở từng ranh giới

Một dashboard chỉ có `publish_rate` không thể cho biết batching đem lại lợi ích thực sự. Cần tối thiểu các nhóm metrics:

### 13.1. Producer metrics

| Metric | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `app_publish_attempts_total` | counter | Số lần ứng dụng thử phát event |
| `app_publish_confirmed_total` | counter | Số attempt nhận ACK và không bị return |
| `app_publish_nacked_total` | counter | Số attempt NACK |
| `app_publish_unroutable_total` | counter | Số attempt bị mandatory return |
| `app_publish_unknown_total` | counter | Timeout/disconnect trước khi phân định |
| `app_publish_confirm_latency_seconds` | histogram | Đo từ publish đến confirm ACK/NACK |
| `app_batch_wait_seconds` | histogram | Thời gian event chờ trong batch buffer |
| `app_batch_size_messages` | histogram | Số event mỗi lần flush |
| `app_batch_payload_bytes` | histogram | Số bytes mỗi lần flush |
| `app_publish_inflight_messages` | gauge | Số pending confirms hiện tại |
| `app_publish_inflight_bytes` | gauge | Byte budget đã dùng |
| `app_outbox_oldest_pending_age_seconds` | gauge | SLO backlog nguồn |

Tên `app_*` là **đề xuất application metrics**, không phải tên metric built-in RabbitMQ. Các labels nên là `service`, `exchange`, `result` với cardinality hữu hạn; **không dùng `eventId`/`attemptId`/`orderId` làm label**.

### 13.2. Broker metrics

Giám sát:

- RabbitMQ `messages_ready`, `messages_unacknowledged`, `messages` theo queue.
- Publish/deliver/ack/redelivery rates và publisher return/unroutable metrics.
- Connections ở trạng thái `flow` hoặc `blocked`, channel churn và TCP errors.
- Memory, disk free, disk alarms, CPU, network saturation, queue leaders và Raft quorum.
- Consumer processing p95/p99, prefetch, concurrency, DLQ size và retry.

Với RabbitMQ Prometheus Plugin, bắt đầu từ `/metrics` aggregated và `/metrics/detailed` chọn lọc family; tránh bật per-object cho toàn bộ hàng chục nghìn queue nếu không cần thiết.

### 13.3. Correlation ID và log/traces

Mỗi event có `eventId` bất biến và mỗi publish attempt có `attemptId` riêng. Structured logs có thể ghi:

```json
{
  "service": "orders-publisher",
  "eventId": "evt-1001",
  "attemptId": "evt-1001:attempt-3",
  "exchange": "orders.events",
  "routingKey": "orders.created",
  "batchSize": 100,
  "confirmOutcome": "UNKNOWN",
  "confirmElapsedMs": 5020
}
```

Đây là ví dụ log đã loại thông tin nhạy cảm. Không log payload thô/PII; cẩn trọng cardinality khi đưa IDs vào **metrics**. Trace theo event ID khi cần, nhưng xác minh việc context propagation qua AMQP và sampling phù hợp.

## 14. Benchmark có kiểm soát: đo trước khi tối ưu

### 14.1. Chuẩn bị một môi trường đại diện

1. Dùng RabbitMQ **đúng nhánh version** và queue type (classic/quorum) dự kiến.
2. Provision exchange/queue/binding, durability, TTL/DLX/policies giống production test.
3. Đặt **payload size distribution** đại diện: P50/P95/P99, không chỉ gửi chuỗi `hello`.
4. Có producer/consumer ở **network path thực tế**; tránh benchmark localhost rồi suy ra WAN.
5. Ghi CPU/RAM/disk/IOPS/RTT ở broker, app và storage.
6. Dùng event ID để kiểm tra không mất record hoặc side effect trùng ngoài dự kiến.
7. Khởi động đủ lâu để warm up JVM/cache; đo steady-state và cả burst/recovery.
8. Không thay đồng thời message type, queue replicas, consumer count và batch size nếu muốn xác định nguyên nhân.

### 14.2. Các kịch bản cần so sánh

| Test ID | Chiến lược | Batch size | MaxWait | In-flight | Mục tiêu |
| --- | --- | ---: | ---: | ---: | --- |
| A | Confirm từng publish | 1 | 0 | 1 | Baseline đơn giản |
| B | Sync batch confirms | 10 | Theo số records | 10 | Giảm round-trip wait |
| C | Sync batch confirms | 100 | Có deadline ngoài/flush tail | 100 | Throughput vs latency |
| D | Async confirms | Không payload batching | 0 | 100 | Pipelining, per-message result |
| E | Async confirms | Không payload batching | 0 | 500 | Kiểm tra bounded window |
| F | Physical payload batching | 100 | 20 ms | Bounded | Chỉ khi contract cho phép de-batch |
| G | Async under flow-control | Như D/E | 0 | Bounded | Phản ứng overload an toàn |
| H | Connection failure giữa batch | B/C/D | Theo test | Bounded | UNKNOWN/retry/idempotency |

### 14.3. Bảng kết quả trống để điền khi đo

| Test | Confirmed msg/s | Confirm p95 | Confirm p99 | E2E p99 | CPU broker | Outbox pending |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Điền sau test | ... | ... | ... | ... | ... |
| B | Điền sau test | ... | ... | ... | ... | ... |
| C | Điền sau test | ... | ... | ... | ... | ... |
| D | Điền sau test | ... | ... | ... | ... | ... |
| E | Điền sau test | ... | ... | ... | ... | ... |
| F | Điền sau test | ... | ... | ... | ... | ... |

**Chọn kết quả không vi phạm SLO/data safety**, không đơn giản chọn dòng có msg/s cao nhất.

### 14.4. Công cụ benchmark

RabbitMQ có **PerfTest** là công cụ chính thức để chạy producer/consumer benchmark và quan sát throughput/latency. Xem tham số của **đúng version PerfTest** bằng `--help`; không copy một dòng flags từ tài liệu cũ mà mặc định còn tồn tại. Bản phát hành dạng uber JAR có thể chạy như dưới đây. Để kiểm thử callback logic, có thể dùng JUnit/Testcontainers và một broker test thật; để kiểm thử performance nghiêm túc, dùng cluster và phần cứng/đường mạng phù hợp.

```bash
# Được dùng trên môi trường lab đã tải perf-test.jar:
java -jar perf-test.jar --help
```

PerfTest đo broker-level behavior, nhưng **không thay thế** workload business latency: consumer còn JSON parse, database, HTTP calls và transaction.

## 15. Kiểm thử quy tắc flush và xác nhận batch cuối

Việc flush theo count/bytes/timeout là **logic ứng dụng** nên cần unit tests độc lập với RabbitMQ. Điều này giảm nguy cơ batch nhỏ bị giữ trong RAM vô thời hạn khi traffic giảm đột ngột.

### 15.1. Class mô tả ba ngưỡng

```java
package com.example.rabbitmq.performance;

public record FlushPolicy(
        int maxMessages,
        long maxBytes,
        long maxWaitNanos) {

    public FlushPolicy {
        if (maxMessages <= 0 || maxBytes <= 0 || maxWaitNanos <= 0) {
            throw new IllegalArgumentException(
                    "All flush limits must be positive");
        }
    }

    // count/bytes/elapsed phản ánh batch hiện tại SAU khi thêm
    // phần tử mới. Bộ điều phối phải không nhận message quá cỡ.
    public boolean shouldFlush(
            int count, long bytes, long elapsedNanos) {
        if (count <= 0) return false;
        return count >= maxMessages
                || bytes >= maxBytes
                || elapsedNanos >= maxWaitNanos;
    }
}
```

Đây là **quy tắc quyết định**. Một batcher thực tế phải đặt timer và thực hiện flush thread-safe; khi shutdown phải flush phần còn lại; và khi crash vẫn phải tái tạo events từ outbox. Với message làm tổng bytes vượt ngưỡng **trước khi append**, nên flush batch cũ trước rồi xử lý message mới, tránh tạo batch vượt maxBytes.

### 15.2. JUnit 5 test

```java
package com.example.rabbitmq.performance;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class FlushPolicyTest {
    private final FlushPolicy policy = new FlushPolicy(
            100, 256 * 1024,
            TimeUnit.MILLISECONDS.toNanos(20));

    @Test
    void flushesOnCount() {
        assertFalse(policy.shouldFlush(99, 20_000, 1_000));
        assertTrue(policy.shouldFlush(100, 20_000, 1_000));
    }

    @Test
    void flushesOnBytesBeforeCountLimit() {
        assertTrue(policy.shouldFlush(
                10, 256L * 1024L, 1_000));
    }

    @Test
    void flushesOnMaxWaitEvenAtLowTraffic() {
        assertTrue(policy.shouldFlush(
                1, 120, TimeUnit.MILLISECONDS.toNanos(20)));
    }

    @Test
    void emptyBatchMustNotBePublished() {
        assertFalse(policy.shouldFlush(
                0, 0, TimeUnit.SECONDS.toNanos(5)));
    }
}
```

**Test còn thiếu trong ví dụ:** nếu có 99 messages rồi process nhận SIGTERM, phải flush tail nhưng **không** xóa outbox trước confirms; nếu app crash giữa flush, không được mất events. Việc test này cần thêm integration test với một outbox implementation thật, không thể chứng minh chỉ bằng `FlushPolicyTest`.

## 16. Thực hành theo từng cấp độ

### Bài 1 — So sánh ba loại batching

Vẽ sơ đồ publish 10 events bằng (A) 10 AMQP messages + async confirms, (B) 10 AMQP messages + wait chung, (C) 1 batch envelope. Nêu số `basic.publish` và số broker message được route, cách consumer ACK và cách poison message bị reject.

### Bài 2 — Baseline confirm từng message

Dùng Java Client trên broker lab, gửi 1.000 messages vào durable queue với confirms từng message. Đo confirmed throughput, p95/p99 confirm latency và số connection/channel. Không đưa các con số từ RabbitMQ tutorial thành benchmark mặc định.

### Bài 3 — Gửi theo nhóm 10/50/100

Sửa `BATCH_SIZE` từ 10 → 50 → 100 trong `FixedBatchConfirmPublisher`, giữ payload, queue type và topology. Đo throughput cùng confirm latency và tổng thời gian hoàn thành. Giải thích vì sao một batch lớn có thể làm latency của event đầu tiên cao hơn.

### Bài 4 — Flush phần dư

Gửi 247 events với batch count 100. Xác nhận ba đợt 100, 100, 47 messages đều được publish và chờ confirms. Nếu bỏ đoạn cuối `if (pendingCount > 0)`, chương trình sẽ để lại một đợt chưa được chờ confirm — lỗi lifecycle cần tránh.

### Bài 5 — Một NACK và trạng thái batch mơ hồ

Trên test riêng, mô phỏng lỗi hoặc viết wrapper điều khiển result để một trong các publishes bị NACK. Xác định khác biệt giữa synchronous batch wait (không biết message lỗi nếu không giữ callback mapping) và async confirms (có sequence-to-event mapping).

### Bài 6 — Xử lý cờ multiple

Cho pending map chứa sequences 1..6. Gửi synthetic callback `basic.ack(tag=4,multiple=true)`, sau đó `nack(tag=6,multiple=false)` và `ack(tag=5,multiple=false)`. Xác minh pending lần lượt là `{5,6}`, `{5}` và `{}`; semaphore permit chỉ release **một lần/sequence**.

### Bài 7 — Không retry trên callback thread

Kết nối mô phỏng callback và completion queue; trong callback chỉ enqueue settlement/nhả slot. Worker khác thực hiện outbox state update và retry. Chứng minh callback có thể xử lý nhiều ACK nhanh dù database cố tình trả lời chậm.

### Bài 8 — Giới hạn maxWait khi traffic thấp

Gửi 5 events/second, `maxMessages=100`, `maxWait=20ms`. Quan sát các partial batches được flush do timer, không chờ đủ 100. Đo buffer wait p99 và event end-to-end latency.

### Bài 9 — Batch theo bytes

Trộn messages 200 B, 10 KiB và 200 KiB với `maxBytes=256 KiB`, `maxMessages=100`. Giải thích vì sao count-only batching có thể tạo 100 MiB buffer khi payload lớn. Thêm một event > maxBytes: reject/quarantine đúng contract thay vì âm thầm gửi batch vượt ngưỡng.

### Bài 10 — So sánh classic và quorum queues

Tạo hai queue test với route, payload, producer tương đồng; một classic/durable, một quorum/3-member (nếu lab là cluster 3 node). Đo confirm latency/throughput, network/disk và leader health. Không kết luận quorum queue luôn nhanh/chậm hơn ở mọi workload chỉ từ một run.

### Bài 11 — Mandatory return

Gửi `mandatory=true` vào một exchange có routing key không match binding. Quan sát `basic.return(NO_ROUTE)` và publisher confirm ACK. Giải thích tại sao ACK không được tự động ánh xạ thành “event đã vào queue”.

### Bài 12 — Confirm timeout và outbox

Cố tình ngắt mạng producer ↔ broker ngay sau một số publish trong **lab**. Đánh dấu những attempt chưa có confirm là `UNKNOWN`, retry cùng `eventId` sau reconnect và kiểm tra consumer inbox không tạo side effect trùng.

### Bài 13 — Flow control và backpressure

Trong broker lab có giới hạn tài nguyên/cấu hình được phê duyệt, tạo tải đủ để thấy flow/throttle; đừng hạ memory watermark của production chỉ để thử. Đo publisher send rate, pending confirms, outbox lag và broker memory/disk. Xác minh bounded window chặn ứng dụng tích lũy RAM vô hạn.

### Bài 14 — Spring invoke vs physical batching

Với `RabbitTemplate.invoke()` gửi 10 AMQP messages, xác nhận consumer có 10 deliveries độc lập. Với `BatchingRabbitTemplate` gửi 10 records trên cùng route, xem **một physical envelope** và việc Spring listener de-batch; thử một subrecord invalid để thấy batch-level reject semantics.

### Bài 15 — Đặt SLO p99 và đo thực tế

Đặt SLO end-to-end p99 ≤ 250 ms; đánh giá các cấu hình `maxWait=0/5/20/100 ms` và confirm windows 50/100/500. Chọn cấu hình vừa đạt throughput mong muốn vừa không vượt p99, kể cả khi traffic giảm hay broker có disk jitter.

### Ma trận kết quả mong đợi

| Tác động | Hiệu ứng dự kiến | Chỉ số cần chứng minh |
| --- | --- | --- |
| Đổi wait per-message sang wait batch | Giảm số lần producer bị chặn | Confirmed msg/s, wall time |
| Tăng batch count | Có thể tăng throughput, tăng độ chờ | Buffer p95/p99, confirm p99 |
| Tăng async window | Pipelining nhiều hơn | In-flight, memory, confirms/s |
| Broker flow control | Sender bị throttle | Connection state, outbox age |
| Consumer chậm | Ready/Unacked tăng | Queue gauges, ACK rate, processing p99 |
| Confirm bị mất | Attempt UNKNOWN | Outbox, retries, duplicate events |
| NACK/mandatory return | Cần xử lý per attempt/routing | NACK/return counters, event IDs |
| Physical batch có bad subrecord | Cả envelope có thể bị reject | DLQ/de-batch errors, idempotency |
| Traffic thấp với batch count lớn | Partial batches theo maxWait | Buffer wait, final batch flush |

## 17. Troubleshooting và lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Throughput thấp dù broker CPU còn rảnh | Producer chờ confirm từng message | Thử confirm batching/async pipelining |
| Đổi batch size tăng nhưng p99 xấu | MaxWait, head-of-line wait hoặc disk jitter | Giảm batch/maxWait, đo phân vị |
| Batch cuối không được gửi | Chỉ flush khi đủ count, thiếu shutdown flush | Flush timer/tail, durable outbox |
| RAM ứng dụng tăng liên tục | Không giới hạn in-flight count/bytes, completion queue tồn lâu | Backpressure và bounded queues |
| Nhiều timeout nhưng queue vẫn có message | Confirm response mất, producer retry | UNKNOWN, stable eventId, inbox idempotency |
| App ghi confirmed dù message không đến queue | ACK nhưng `basic.return` do unroutable | Mandatory returns + binding validation |
| Channel bị đóng do publish lỗi | Exchange không tồn tại, permissions hoặc protocol error | Sửa topology/ACL, tạo channel mới |
| Callback xử lý chậm, connection lỗi | JDBC/publish/sleep trong confirm I/O callback | Dời việc sang settlement worker |
| Đồng thời publish trên cùng channel | Shared channel không thread-safe cho concurrent publishing | Một owner thread/channel hoặc đúng synchronization strategy |
| `multiple=true` nhưng chỉ remove một map entry | Xử lý cờ multiple sai | Clear pending ≤ tag, release chính xác |
| NACK toàn batch khiến retry trùng | Sync wait không biết sequence nào fail | Giữ outbox, per-sequence async confirms |
| `BatchingRabbitTemplate` không batch như mong đợi | Dùng overload `send(...,CorrelationData)` hoặc batch route khác nhau | Kiểm tra API, contract/route, measurements |
| Poison record làm DLQ cả batch | Physical envelope chứa nhiều records | Cách ly lỗi/de-batch, cân nhắc gửi message riêng |
| Quorum confirms chậm | Raft replica/disk/network latency | Quorum status, disk IOPS, RTT |
| Broker connection `blocked` | Memory/disk alarms | Giảm tốc đầu vào, khắc phục resource pressure |
| Message count=0 nhưng business thiếu event | Unroutable, TTL/overflow, auto-ack crash | Returns, DLQ, source outbox/inbox audit |

## 18. Checklist triển khai production

- [ ] Phân biệt confirm theo lô với **payload batching** và consumer batch ACK.
- [ ] Chọn batch/window theo throughput **và** p95/p99 latency SLO.
- [ ] Có `maxCount`, `maxBytes`, `maxWait` và **max in-flight count/bytes**.
- [ ] Có flush partial batch khi timer hết hạn, khi shutdown và khi traffic thấp.
- [ ] Không chỉ giữ event chưa gửi trong RAM; có durable outbox/source replay.
- [ ] Bật publisher confirms trên đúng channel/connection factory.
- [ ] Xử lý `basic.ack`/`basic.nack` theo cờ `multiple` và sequence đúng channel.
- [ ] Dùng `mandatory=true`, xử lý publisher returns để phát hiện routing mismatch.
- [ ] Timeout/disconnect trước confirm là **UNKNOWN**, không phải chắc chắn mất.
- [ ] Retry giữ business eventId, tạo attemptId mới, backoff/jitter và có idempotent consumers.
- [ ] Không gọi Rabbit publish hoặc database blocking trực tiếp trong I/O confirm callback.
- [ ] Không dùng một `Channel` đồng thời trên nhiều thread nếu không có ownership/synchronization được kiểm soát.
- [ ] Không trộn AMQP transactions và publisher confirms trên cùng channel.
- [ ] Không mặc định physical batching an toàn cho mỗi-event TTL, DLX hoặc poison handling.
- [ ] Kiểm soát queue type (classic/quorum), persistence, publisher confirms và broker flow control.
- [ ] Theo dõi broker memory/disk alarms, connection `flow/blocked`, queue Ready/Unacked/Total.
- [ ] Đo cả sender throughput, confirmed throughput, consumer business throughput, confirm p95/p99 và E2E p99.
- [ ] Có benchmark representative payload sizes, WAN RTT, steady-state/burst và failure injections trên lab.
- [ ] Có quy trình reconcile outbox/inbox, DLQ và data loss/duplicates sau lỗi mạng.
- [ ] Thử các kịch bản batch tail, partial failure, no-route, timeout và consumer redelivery trước khi rollout.

## Câu hỏi tự kiểm tra

1. Gửi 100 AMQP messages rồi gọi một lần `waitForConfirmsOrDie` khác gì gộp 100 payload thành một AMQP message?
2. Vì sao chờ publisher confirm **từng message** trên network RTT=20ms giới hạn throughput của một channel đồng bộ?
3. `Publisher confirm ACK` khác consumer `basicAck` ở đâu?
4. `basic.ack(tag=10,multiple=true)` có nghĩa gì với outstanding publish sequences?
5. Tại sao client phải gọi `getNextPublishSeqNo()` trước khi `basicPublish()` nếu tự quản lý confirm correlation?
6. `waitForConfirmsOrDie` ném exception sau batch 100 message có đồng nghĩa cả 100 đều thất bại không?
7. Vì sao `maxWait` và `confirmTimeout` là hai đồng hồ khác nhau?
8. Với `lambda=20 messages/s` và `batchSize=100`, nếu không có timer thì thời gian chờ lấp đầy batch lý tưởng gần bao nhiêu?
9. Thêm `maxBytes` giải quyết vấn đề gì mà `maxCount` không xử lý được?
10. Vì sao batching tăng throughput có thể làm p99 latency xấu hơn?
11. Tại sao phải giới hạn **byte in-flight** bên cạnh số lượng message outstanding?
12. Vì sao callback publisher confirm không nên gọi blocking JDBC hoặc `basicPublish` trực tiếp?
13. Một publish nhận ACK nhưng có `basic.return(NO_ROUTE)` nên được đánh dấu trạng thái nào?
14. Khi connection mất trước confirm, tại sao phải giữ `eventId` cũ nếu retry?
15. `RabbitTemplate.invoke()` có tác dụng gì đối với scoped publisher confirms?
16. `BatchingRabbitTemplate` có thay đổi số AMQP messages broker nhận không?
17. Một physical batch chứa một poison sub-message có thể ảnh hưởng những record khác thế nào?
18. Nếu broker có memory/disk alarms, việc tăng batch/window có tự giúp broker nhanh hơn không?
19. Khi nào dùng async pipelined confirms tốt hơn sync batch confirms?
20. Một bản đo confirmed msg/s cao hơn có đủ để tuyên bố cải thiện end-to-end SLO không?

## Tài liệu tham khảo

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ Tutorial 7 (Java) — Reliable Publishing with Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Publishers, Streaming Confirms and Batch Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — PerfTest: Installation, Confirm Windows and Load Testing](https://perftest.rabbitmq.com/)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Message TTL and Queue Length Limits](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Sending Messages: BatchingRabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — RabbitTemplate and Scoped Confirm Operations](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Message Listener Batch Processing](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
