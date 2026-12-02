# Lựa chọn cơ chế xác nhận theo yêu cầu an toàn và hiệu năng trong RabbitMQ

## 1. Vì sao phải lựa chọn cơ chế xác nhận?

Trong một hệ thống bất đồng bộ, việc gọi `basicPublish(...)` không ném exception **không đủ để kết luận** RabbitMQ đã nhận và lưu thông điệp theo yêu cầu. Dữ liệu có thể đang nằm trong socket buffer, broker chưa ghi xuống đĩa, queue không nhận được do sai routing, hoặc connection mất trước khi publisher biết kết quả.

RabbitMQ cung cấp **publisher confirms** để ứng dụng gửi biết broker đã xử lý một lần publish đến đâu. Nhưng có ba cách dùng với những đánh đổi khác nhau:

1. **Chờ confirm sau mỗi message:** đơn giản, dễ xử lý; thông lượng thường thấp.
2. **Gửi theo lô rồi chờ confirms:** thông lượng tốt hơn, song khi lô lỗi khó biết từng message nào thành công nếu chỉ dùng API chờ tổng hợp.
3. **Xử lý confirms bất đồng bộ, có correlation:** thông lượng tốt và kiểm soát thất bại theo từng message; yêu cầu quản lý state, timeout, backpressure và recovery phức tạp hơn.

Vấn đề của bài là **chọn đúng giải pháp theo độ an toàn và hiệu năng cần đạt**, chứ không chỉ học cách gọi từng API.

Bài nằm trong chương **Xác nhận xuất bản**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Nội dung đặt publisher confirms vào toàn bộ đường đi **publisher → exchange → binding → queue → consumer**, với ví dụ Java client và Spring AMQP, đồng thời xét consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

### Kết quả mong đợi

Sau bài học, bạn có thể:

- Mô tả chính xác **publisher confirm ACK/NACK, timeout, basic.return** và trạng thái chưa biết.
- Chọn mô hình confirm theo **tần suất gửi, throughput, p95/p99 latency, dữ liệu nghiệp vụ, khả năng duplicate và chi phí vận hành**.
- Phân biệt **nhận trách nhiệm ở broker**, **định tuyến vào queue** và **xử lý thành công ở consumer**.
- Tính gần đúng số publish đang chờ ACK và đặt giới hạn in-flight phù hợp.
- Viết Java client cho cách chờ từng message và async confirms; cấu hình Spring `RabbitTemplate`/`CorrelationData`.
- Xác định cách phục hồi sau NACK, return, timeout và channel loss mà không nhầm “không biết” với “chưa gửi”.
- Xây dựng checklist để kiểm thử/benchmark trước production.

> **Phạm vi:** Bài giải thích RabbitMQ với AMQP 0-9-1. Publisher confirms là một cơ chế xác nhận của RabbitMQ; không mặc định áp dụng các lệnh tương tự cho Stream Protocol hoặc AMQP 1.0.

## 2. Publisher confirm bảo vệ được điều gì?

Một AMQP channel bình thường có thể publish không đồng bộ; broker không gửi phản hồi thành công cho từng `basic.publish` theo mặc định. Để nhận publisher confirms, bật confirm mode **một lần cho mỗi channel**:

```java
Channel channel = connection.createChannel();
channel.confirmSelect();
```

Sau đó RabbitMQ gửi `basic.ack` (publisher confirm ACK), hoặc trong một số tình huống lỗi gửi `basic.nack`, trên chính channel đó.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange
    participant Q as Queue
    participant C as Consumer
    P->>X: basic.publish(exchange, routingKey, body)
    X->>Q: Route theo binding
    Q-->>X: Đã chấp nhận theo ngữ nghĩa queue
    X-->>P: Publisher confirm ACK
    Q-->>C: Delivery
    C->>C: Xử lý + commit DB
    C->>Q: Consumer basic.ack
```

Phân biệt ba câu hỏi:

| Câu hỏi | Cơ chế giúp trả lời | Không suy ra được |
| --- | --- | --- |
| Broker đã xử lý lần publish thành công chưa? | **Publisher confirm ACK/NACK** | Consumer đã hoàn thành nghiệp vụ |
| Message có không bị rơi vì **không có binding** không? | **`mandatory=true` + publisher returns**, hoặc giám sát alternate exchange | Từng consumer đã commit DB |
| Consumer có xử lý và xác nhận delivery chưa? | **Consumer ACK** và trạng thái ứng dụng | Transaction từ publisher tới consumer là exactly-once |

### 2.1. ACK publisher và ACK consumer là hai luồng khác nhau

Cả hai dùng tên khung giao thức `basic.ack`, nhưng hướng gửi và ý nghĩa hoàn toàn khác:

- **Broker → publisher:** Xác nhận một hoặc nhiều lần publish.
- **Consumer → broker:** Xác nhận một hoặc nhiều delivery đã được consumer xử lý.

**Không dùng publisher confirms thay consumer acknowledgements.** Khi publisher nhận ACK, consumer vẫn có thể lỗi, requeue hoặc dead-letter.

### 2.2. Broker ACK cho từng loại queue

RabbitMQ xác nhận một message được route khi các queue đích đã chấp nhận nó theo quy tắc queue:

- Với **persistent message** gửi tới **durable queue**, ACK liên quan đến việc ghi bền vững theo cơ chế lưu trữ broker.
- Với **quorum queue**, leader cần các replica đa số (quorum) chấp nhận/xác nhận theo cơ chế replication.
- Khi message được route tới **nhiều queue**, confirm phản ánh việc chấp nhận bởi các đích liên quan, không chỉ một queue do publisher chọn.
- Nếu **không queue nào nhận** vì sai binding, broker vẫn có thể **ACK publish đã xử lý**, không tự báo NACK chỉ vì `NO_ROUTE`.

Những ý trên diễn giải ngữ nghĩa ACK, **không hứa tuyệt đối dữ liệu không thể mất** nếu toàn bộ storage/cluster bị phá hủy hoặc topology bị xóa. Cần kết hợp durability, backups và vận hành phù hợp.

## 3. Trước khi chọn API: làm rõ yêu cầu an toàn

Hãy đi từ **mức hậu quả khi mất/trùng message**, thay vì bắt đầu từ tính năng thư viện.

| Loại luồng | Hậu quả khi thiếu message | Hậu quả khi trùng | Hướng bảo vệ |
| --- | --- | --- | --- |
| Log/telemetry có thể tái tạo | Thấp hoặc chấp nhận một phần | Thường thấp | Confirm tùy ngân sách; quan sát sampling/loss |
| Email/notification | Có thể mất thông báo | Gửi trùng gây phiền | Confirms + lưu trạng thái, idempotent send |
| `orders.created` gửi tới Billing | Có thể thiếu hóa đơn | Có thể tạo hai hóa đơn | Outbox + confirms + returns + consumer dedupe |
| Payment capture command | Rất cao | Rất cao | State machine, idempotency key, confirms, đối soát |
| Audit/compliance event | Cao | Trùng có thể xử lý được nếu có ID | Nguồn dữ liệu bền, confirms, retention, replay |
| Bulk cache invalidation | Thường có thể tái tạo | Thường chấp nhận | Batch confirms/async theo yêu cầu latency |

**Một số luồng có thể chấp nhận mất một ít event; nhiều luồng nghiệp vụ thì không.** Tuy nhiên, bật confirm đơn thuần không bảo đảm xử lý exactly-once: client có thể mất ACK sau khi broker đã nhận và gửi lại event; consumer phải xử lý duplicate bằng event ID ổn định.

### 3.1. Ba mức bảo đảm nên viết trong thiết kế

1. **Best effort:** cố gửi, log lỗi, có thể bỏ message khi kết nối hỏng. Hợp lý chỉ khi mất dữ liệu được chấp nhận.
2. **Broker-confirmed at-least-once publishing:** giữ nguồn dữ liệu để retry tới khi có ACK/điều kiện routing cần thiết; chấp nhận khả năng duplicate.
3. **Business-level reliable processing:** bổ sung outbox, consumer manual ACK sau commit, idempotency, DLQ/retry, xác nhận nghiệp vụ hoặc đối soát.

Chọn **mức 2 hoặc 3** cho dữ liệu quan trọng; câu hỏi “chờ từng message hay async” chỉ là **cách thực hiện mức bảo vệ publisher**.

## 4. Ba cách dùng confirms: bảng quyết định cốt lõi

| Tiêu chí | Chờ từng message | Chờ theo lô | Confirm bất đồng bộ |
| --- | --- | --- | --- |
| API Java điển hình | `basicPublish` rồi `waitForConfirmsOrDie` | Publish N message rồi `waitForConfirms` | `addConfirmListener` + `getNextPublishSeqNo` |
| Cách chờ | Block sau mỗi publish | Block mỗi batch | Callback, không block từng publish |
| Mức phức tạp | **Thấp** | **Trung bình** | **Cao hơn** |
| Throughput tiềm năng | Thấp nhất khi RTT lớn | Tốt hơn | Thường cao nhất khi triển khai tốt |
| Độ trễ publish của message đầu batch | Chờ ACK ngay | Có thể chờ đủ batch + ACK | Không cần chờ flush batch cố định |
| Nhận biết event nào NACK | Thường dễ cô lập khi một message outstanding | **Không đủ** nếu chỉ nhìn kết quả chờ batch | Có theo sequence |
| Giải quyết timeout | Vẫn cần retry idempotent | Nhiều event có thể UNKNOWN | Phân loại từng event theo deadline |
| Trạng thái in-flight | Ít | Giữ batch trong RAM | Map outstanding có giới hạn |
| Tài nguyên cần tune | Confirm timeout | Batch count/bytes/age + timeout | Max in-flight + callback + timeout |
| Phù hợp nhất | Ít publish, triển khai đơn giản | Batch nhỏ/vừa, đồng bộ, ít lỗi | Production traffic lớn, outbox publisher |
| Nhược điểm chính | Nhiều lượt chờ mạng | Partial failure/timeout khó đối soát | Race condition, recovery, memory/backpressure |

**Kết luận ngắn:** An toàn không tăng theo công thức “async hơn = kém an toàn” hoặc “sync hơn = chắc chắn hơn”. An toàn chủ yếu đến từ **trạng thái gửi bền vững, correlation, cách xử lý UNKNOWN và idempotency**. Ba mô hình đều có thể đáng tin cậy nếu được thiết kế đúng; khác biệt lớn nhất là **giá đổi lấy thông lượng/độ phức tạp**.

## 5. Lựa chọn A — Chờ confirm sau mỗi message

### 5.1. Dòng thực thi

```mermaid
sequenceDiagram
    participant P as Java publisher
    participant R as RabbitMQ
    P->>R: publish A
    R-->>P: confirm ACK A
    P->>R: publish B
    R-->>P: confirm ACK B
    P->>R: publish C
    R-->>P: confirm ACK C
    Note over P: Không pipeline B trước khi A được ACK
```

Một thread sẽ **đợi** xác nhận A rồi mới gửi B. Nếu RTT hoặc thời gian ghi/replication đáng kể, thời gian chờ cộng dồn tạo điểm nghẽn.

### 5.2. Java client — ví dụ có thể chạy

Ví dụ Java 17+ dùng dependency `com.rabbitmq:amqp-client` và RabbitMQ ở `localhost:5672`. Queue và exchange trong lab được tạo riêng bằng tên ngẫu nhiên, không chạm vào topology production.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class IndividualConfirmDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                     factory.newConnection("individual-confirm-lab");
             Channel channel = connection.createChannel()) {

            String exchange = "lab.individual."
                    + UUID.randomUUID().toString().replace("-", "");
            String queue = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, false);
            channel.queueBind(queue, exchange, "orders.created");

            channel.confirmSelect();

            for (int i = 0; i < 10; i++) {
                String eventId = "evt-individual-" + i;
                byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);

                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .build();

                channel.basicPublish(
                        exchange, "orders.created", true,
                        properties, body);

                // Mỗi lần chỉ có một publish outstanding trong ví dụ.
                channel.waitForConfirmsOrDie(5_000);

                System.out.println("Broker confirmed: " + eventId);
            }

            channel.exchangeDelete(exchange);
        }
    }
}
```

**Hành vi:** Mỗi lần `basicPublish` được theo sau bởi một lần chờ. Khi `waitForConfirmsOrDie` trả bình thường, publish outstanding của channel được broker ACK. Khi chờ ném exception, **không được tự suy ra message chắc chắn không đến broker**: timeout hoặc connection loss có thể khiến trạng thái không rõ.

**Giới hạn của lab:**

- Queue tạm và non-durable; confirm không tự làm message bền qua broker restart.
- `mandatory=true` nhưng ví dụ không có return listener vì routing lab cố định. Production cần returns khi yêu cầu có đích.
- Không có outbox; ví dụ nhằm minh họa cơ chế chờ, không phải toàn bộ pipeline an toàn.

### 5.3. Khi nào nên chọn?

Chờ từng message hợp lý khi:

- Chỉ phát vài message theo yêu cầu người dùng hoặc công việc quản trị.
- Đơn giản, dễ hiểu và khả năng cô lập sự cố quan trọng hơn throughput.
- Lần gửi tiếp theo **thực sự phụ thuộc** kết quả của lần gửi trước.
- Không đủ điều kiện vận hành tracker async có giám sát và retry.
- Latency/throughput đã đo vẫn đáp ứng SLO.

**Không phù hợp** khi phải publish hàng chục nghìn event/phút trên mạng có RTT đáng kể: thời gian chờ tuần tự có thể lấn át thời gian chuẩn bị payload.

## 6. Lựa chọn B — Gửi theo lô rồi chờ cùng một lần

### 6.1. Dòng thực thi

```mermaid
sequenceDiagram
    participant P as Java publisher
    participant R as RabbitMQ
    P->>R: publish A
    P->>R: publish B
    P->>R: publish C
    R-->>P: ACK A / ACK B
    R-->>P: ACK C
    Note over P: waitForConfirms sau khi publish cả batch
```

Gửi trước nhiều message giúp amortize chờ mạng/ghi đĩa. RabbitMQ có thể gửi confirm đơn lẻ hoặc xác nhận dải, và thời gian ACK không nhất thiết theo đúng thứ tự publish.

### 6.2. Java client — batch barrier

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;

import java.nio.charset.StandardCharsets;
import java.util.List;

public class BatchConfirmExample {
    // Fragment: channel đã mở, exchange đã tồn tại,
    // các event có eventId bền vững trong outbox.
    public static boolean publishBatch(
            Channel channel, List<String> eventIds) throws Exception {

        // Caller đã gọi channel.confirmSelect() MỘT LẦN
        // trước batch đầu tiên trên channel này.

        for (String eventId : eventIds) {
            byte[] body = eventId.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .build();

            channel.basicPublish(
                    "orders.events", "orders.created",
                    true, properties, body);
        }

        // Chờ confirms của các publish outstanding trên channel.
        return channel.waitForConfirms(10_000);
    }
}
```

Khi trả `true`, các publish đang outstanding đã được confirm ACK. Khi trả `false`, **có ít nhất một publish bị NACK**, không phải toàn bộ bị NACK. Khi timeout/connection failure, trạng thái của **một phần batch có thể UNKNOWN**.

**Điều kiện quan trọng:** Đoạn code không đăng ký return listener; kết quả `true` vẫn không đủ nếu hợp đồng yêu cầu một queue cụ thể nhận thông điệp. Ngoài ra, chỉ gọi `confirmSelect` một lần trên channel đang ở confirm mode, không cần gọi lại cho mọi batch.

### 6.3. Một lô không phải transaction nguyên tử

Giả sử batch có:

```text
Publish sequence   1   2   3   4   5
Event ID           A   B   C   D   E
Confirm            A   A   N   ?   ?
```

Trong đó `A` = ACK, `N` = NACK, `?` = chưa rõ (timeout/mất kết nối).

Không được viết:

```java
// ANTI-PATTERN: Không biết message nào đã ACK, dễ phát trùng.
if (!channel.waitForConfirms(10_000)) {
    retryAllEvents(batch);
}
```

Nếu retry toàn batch, các event A/B đã vào queue có thể xuất hiện lần hai. Muốn retry chính xác theo từng event, cần **confirm callback + sequence map**, hoặc ít nhất **outbox + idempotent consumer** để chịu duplicate.

### 6.4. Khi nào nên chọn?

Batch barrier phù hợp khi:

- Một batch job phát một số lượng hữu hạn thông điệp.
- Chấp nhận chặn thread ở ranh giới batch.
- Thông lượng cao hơn chờ từng message nhưng chưa cần streaming async cực lớn.
- Có nguồn dữ liệu bền vững để đối soát khi batch lỗi.
- Có retry an toàn dù có duplicate.

**Không nên quá tăng batch size**. Một batch rất lớn tạo nhiều event outstanding và nhiều trạng thái UNKNOWN khi channel mất, trong khi event đầu batch có thể phải chờ lâu trước khi flush.

## 7. Lựa chọn C — Publisher confirms bất đồng bộ

### 7.1. Cốt lõi: publish sequence + outstanding map

Một channel ở confirm mode có publish sequence number tăng từ 1. Trước mỗi publish, Java client cho phép lấy:

```java
long seq = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, true, properties, body);
```

Lưu quan hệ:

```text
(channel generation, publishSeqNo) → eventId / attemptId
```

Khi RabbitMQ phản hồi:

- `basic.ack(tag=12,multiple=false)` → xác nhận publish số 12.
- `basic.ack(tag=12,multiple=true)` → xác nhận **mọi publish còn outstanding có sequence ≤ 12** trên channel đó.
- `basic.nack(tag=12,multiple=false/true)` → xác nhận âm cho một hoặc nhiều publish outstanding.
- Timeout/channel loss → các publish chưa nhận confirm là **UNKNOWN**.

**Publish sequence không phải consumer delivery tag**, không phải event ID toàn hệ thống và không có ý nghĩa giữa hai channel khác nhau.

### 7.2. Mô hình async có giới hạn tải

```mermaid
flowchart LR
    DB["Outbox / nguồn sự kiện bền"] --> P["Publisher thread"]
    P --> SEM["Max in-flight credit"]
    SEM --> R["RabbitMQ"]
    R -->|"ack/nack + multiple"| CB["Confirm callback"]
    CB --> M["Outstanding map<br/>seq → eventId"]
    M --> STORE["Completion worker<br/>cập nhật outbox"]
    STORE -->|"retry có backoff"| DB
```

Callback confirm phải **ngắn và không blocking**; DB writes và retry được chuyển sang worker riêng có hàng đợi giới hạn. Khi outstanding đạt ngưỡng, publisher **ngừng nhận thêm công việc** hoặc chờ credit, không tiếp tục đưa message vô hạn vào RAM.

### 7.3. Java client — ví dụ async có tracking và bounded in-flight

Ví dụ sau giữ một channel do một publisher thread sử dụng, giới hạn 16 message đang chờ confirm. Nó phân biệt `ACKED`, `NACKED` và `UNKNOWN`, đồng thời đánh dấu `returned` nếu broker gửi `basic.return`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public class BoundedAsyncConfirmDemo {
    enum Outcome { PENDING, ACKED, NACKED, UNKNOWN }

    static final class Pending {
        final String eventId;
        final long sequence;
        final AtomicReference<Outcome> outcome =
                new AtomicReference<>(Outcome.PENDING);
        final AtomicBoolean returned = new AtomicBoolean(false);
        final CompletableFuture<Outcome> completion =
                new CompletableFuture<>();

        Pending(String eventId, long sequence) {
            this.eventId = eventId;
            this.sequence = sequence;
        }
    }

    static void handleConfirm(
            ConcurrentNavigableMap<Long, Pending> outstanding,
            Semaphore credit, long tag, boolean multiple, boolean ack) {

        // Xóa đúng các publish còn outstanding trước khi trả credit.
        if (multiple) {
            for (Map.Entry<Long, Pending> entry
                    : outstanding.headMap(tag, true).entrySet()) {
                Pending p = entry.getValue();
                if (outstanding.remove(entry.getKey(), p)) {
                    Outcome result = ack ? Outcome.ACKED : Outcome.NACKED;
                    p.outcome.compareAndSet(Outcome.PENDING, result);
                    p.completion.complete(result);
                    credit.release();
                }
            }
        } else {
            Pending p = outstanding.remove(tag);
            if (p != null) {
                Outcome result = ack ? Outcome.ACKED : Outcome.NACKED;
                p.outcome.compareAndSet(Outcome.PENDING, result);
                p.completion.complete(result);
                credit.release();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        // Exchange và queue/binding phải được provision trước.
        List<String> eventIds = List.of(
                "evt-1001", "evt-1002", "evt-1003",
                "evt-1004", "evt-1005");

        try (Connection connection =
                     factory.newConnection("bounded-async-confirm");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            final Semaphore credit = new Semaphore(16);
            final ConcurrentNavigableMap<Long, Pending> outstanding =
                    new ConcurrentSkipListMap<>();
            final Map<String, Pending> byEventId =
                    new ConcurrentHashMap<>();
            final List<Pending> attempted = new ArrayList<>();

            channel.addConfirmListener(
                    (tag, multiple) -> handleConfirm(
                            outstanding, credit, tag, multiple, true),
                    (tag, multiple) -> handleConfirm(
                            outstanding, credit, tag, multiple, false));

            channel.addReturnListener(
                    (code, reason, exchange, routingKey, props, body) -> {
                        Pending pending =
                                byEventId.get(props.getMessageId());
                        if (pending != null) {
                            pending.returned.set(true);
                        }
                        // Callback chỉ cập nhật state; không I/O chậm.
                    });

            // MỘT thread sở hữu getNextPublishSeqNo + basicPublish.
            for (String eventId : eventIds) {
                if (!credit.tryAcquire(10, TimeUnit.SECONDS)) {
                    System.err.println("Backpressure timeout");
                    break;
                }

                long seq = channel.getNextPublishSeqNo();
                Pending pending = new Pending(eventId, seq);

                // Đăng ký trước publish để không bỏ sót callback nhanh.
                outstanding.put(seq, pending);
                byEventId.put(eventId, pending);
                attempted.add(pending);

                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .deliveryMode(2)
                                .build();
                byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);

                try {
                    channel.basicPublish(
                            "orders.events",
                            "orders.created",
                            true, // mandatory: nhận basic.return nếu unroutable
                            props, body);
                } catch (Exception sendError) {
                    // Không thể biết broker có nhận publish hay chưa.
                    if (outstanding.remove(seq, pending)) {
                        pending.outcome.compareAndSet(
                                Outcome.PENDING, Outcome.UNKNOWN);
                        pending.completion.complete(Outcome.UNKNOWN);
                        credit.release();
                    }
                    System.err.println("Publish uncertain: " + eventId);
                    break;
                }
            }

            CompletableFuture<?>[] confirmations = attempted.stream()
                    .map(p -> p.completion)
                    .toArray(CompletableFuture[]::new);

            try {
                CompletableFuture.allOf(confirmations)
                        .get(15, TimeUnit.SECONDS);
            } catch (java.util.concurrent.TimeoutException timeout) {
                System.err.println("Some confirms still unknown");
            }

            // Sau deadline, đóng cửa phiên publish: đánh dấu UNKNOWN.
            // Production phải đồng bộ lifecycle với callbacks/reconnect.
            for (Pending p : attempted) {
                if (outstanding.remove(p.sequence, p)) {
                    p.outcome.compareAndSet(
                            Outcome.PENDING, Outcome.UNKNOWN);
                    p.completion.complete(Outcome.UNKNOWN);
                    credit.release();
                }
            }

            for (Pending p : attempted) {
                Outcome result = p.outcome.get();
                boolean unroutable = p.returned.get();

                System.out.println(p.eventId + " seq=" + p.sequence
                        + " confirm=" + result
                        + " returned=" + unroutable);

                // Production:
                // ACKED && !returned → confirmed theo hợp đồng routing
                // ACKED && returned  → ROUTING_FAILED
                // NACKED             → retry có kiểm soát
                // UNKNOWN            → retry/đối soát, có thể trùng
            }
        }
    }
}
```

**Điểm chính của ví dụ:**

1. `Semaphore(16)` giới hạn số publish đang outstanding, **không phải consumer prefetch**.
2. Lấy publish sequence và thêm entry outstanding **trước** `basicPublish`.
3. `multiple=true` chỉ xóa entries có seq ≤ tag **còn outstanding**.
4. Confirm callbacks được gọi trên dispatcher thread; dùng collections thread-safe và chỉ cập nhật state.
5. Khi có `basic.return`, đánh dấu `returned` theo `messageId`. Một confirm ACK cùng return **không phải routing success**.
6. Khi kết nối mất trước confirm, kết quả chưa được xác nhận là **UNKNOWN**, không phải NACK chắc chắn.
7. Sau reconnect, channel mới có sequence namespace mới; không ghép callback của channel mới với map cũ.

**Phạm vi demo:** Chưa có outbox database, retry worker, watchdog phân biệt từng deadline và graceful shutdown hoàn chỉnh. Phần cuối chỉ in log; production phải lưu kết quả bền vững. Đoạn code cũng giả định eventId là duy nhất cho lần phát đang theo dõi và exchange/binding đã tồn tại. Không dùng code lab này để phát sự kiện thanh toán thực tế khi chưa triển khai các bảo vệ đó.

### 7.4. Khi nào nên chọn async?

Ưu tiên async khi:

- Số lượng message lớn, publish thường xuyên, cần hạn chế blocking.
- Cần quan sát ACK/NACK/return/timeout **từng event**.
- Có đội vận hành được correlation state, outbox, retry và alert.
- Có thể đặt giới hạn in-flight, giới hạn heap/worker và kiểm thử reconnect.
- End-to-end SLA cần throughput cao nhưng vẫn giữ event IDs để chống trùng.

**Không chọn async chỉ vì “nhanh nhất”** nếu service gửi 10 event/ngày mà nhóm chưa có quy trình xử lý UNKNOWN, callback và idempotency.

## 8. Một cây quyết định có thể sử dụng ngay

```mermaid
flowchart TD
    A["Luồng cần gửi message?"] --> B{"Mất message có<br/>được chấp nhận không?"}
    B -->|"Không"| O["Thiết kế outbox, returns,<br/>confirm, idempotency"]
    B -->|"Có giới hạn"| C{"Throughput/latency<br/>yêu cầu cao không?"}
    O --> C
    C -->|"Thấp"| S["Chờ từng publish<br/>đơn giản, dễ kiểm tra"]
    C -->|"Vừa, theo batch"| T["Gửi theo lô<br/>chờ confirm barrier"]
    C -->|"Cao, liên tục"| U["Async confirms<br/>bounded in-flight + correlation"]
    S --> V["Đo p95/p99, lỗi, retries"]
    T --> V
    U --> V
    V --> W{"Đạt SLA và<br/>recovery test?"}
    W -->|"Chưa"| A
    W -->|"Rồi"| Z["Áp dụng có giám sát"]
```

**Thứ tự quyết định:** Nguồn dữ liệu/độ tin cậy trước; cơ chế chờ confirm sau; benchmark và kiểm thử lỗi cuối. Cơ chế confirm không thay thế thiết kế message delivery end-to-end.

### 8.1. Chọn theo một số tình huống cụ thể

| Tình huống | Phương án khởi đầu | Tại sao? |
| --- | --- | --- |
| Script admin gửi 5 cấu hình mỗi ngày | Chờ từng message | Đơn giản, mức tải thấp |
| REST API phát một command sau thao tác quan trọng | Outbox + worker; worker có thể chờ từng event ban đầu | Không block transaction chính, giữ nguồn retry |
| Batch ETL 2.000 event mỗi giờ | Batch confirms có outbox/ID | Hiệu năng đủ, dễ vận hành nếu chấp nhận chi phí đối soát |
| Order Service 20.000 event/phút | Async confirms + bounded credit + outbox | Giảm blocking, theo dõi từng event |
| Audit phải lưu chắc mọi sự kiện | Chọn kiểu confirm theo tải, **bắt buộc** nguồn bền + returns/route + dedupe | An toàn không đến từ sync/async |
| Nhiều message rất lớn | Batch theo **bytes** hoặc async credit nhỏ | Giới hạn heap và số bytes in-flight |
| Quorum queue thường ACK chậm dưới tải | Async/batch với in-flight vừa đủ + quan sát cluster | Không tăng batch vô hạn để che sự cố |

## 9. An toàn: confirm ACK không đồng nghĩa “đã đến queue đúng”

### 9.1. `mandatory=true` và `basic.return`

Publish:

```java
channel.basicPublish(
        "orders.events", "orders.missing",
        true, // mandatory
        properties, body);
```

Nếu exchange tồn tại nhưng không queue nào khớp và không có alternate exchange route thành công:

- Broker gửi `basic.return` với lý do như `NO_ROUTE` tới publisher.
- Sau đó broker vẫn có thể gửi **publisher confirm ACK**.
- **Return = routing failure**, không phải confirm NACK.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: basic.publish(mandatory=true, wrong key)
    R-->>P: basic.return(NO_ROUTE, payload)
    R-->>P: publisher confirm ACK
    Note over P: Không coi ACK này là<br/>đã vào queue nghiệp vụ
```

**Công thức đánh giá gửi thành công theo hợp đồng yêu cầu có queue nhận:**

```text
broker confirm ACK
AND không bị return vì unroutable
AND topology/alternate-exchange được thiết kế đúng
→ xác nhận mức broker/routing theo hợp đồng.

KHÔNG suy ra: consumer đã hoàn tất nghiệp vụ.
```

Lưu ý: Nếu **alternate exchange** đã route vào queue dự phòng, có thể không có return; phải giám sát queue dự phòng để biết event **không vào tuyến chính**.

### 9.2. Những gì publisher confirm không giải quyết

| Sự cố | Confirm có đủ không? | Cơ chế bổ sung |
| --- | --- | --- |
| Exchange không tồn tại | **Không** | Channel shutdown/error handling, provisioning |
| Routing key không khớp binding | **Không** | `mandatory` returns/alternate exchange |
| Consumer không chạy | **Không** | Queue Ready/Unacked metrics, alert |
| Consumer crash giữa commit và ACK | **Không** | Consumer idempotency + redelivery |
| Schema không hợp lệ tại consumer | **Không** | Validation, nack/DLX/DLQ |
| Producer DB commit nhưng chưa publish | **Không** | Transactional outbox |
| Broker đã nhận nhưng confirm bị mất | **Không** | UNKNOWN → retry với eventId ổn định |
| Quorum thiếu majority/storage alarm | Confirm có thể timeout/chậm | Cluster health, capacity, retry policy |
| Xóa nhầm queue sau khi được confirm | **Không** | Quyền hạn, IaC, backup, runbook |

## 10. Cơ chế lưu dữ liệu: persistent, durable, classic và quorum

Khi event quan trọng, chọn mô hình confirm cần đi cùng **storage model**:

### 10.1. Durable queue và persistent message

```java
// Queue bền vững được provision từ trước.
channel.queueDeclare(
        "billing.orders.q", true, false, false, null);

// Persistent message.
AMQP.BasicProperties props =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(2)
                .contentType("application/json")
                .messageId("evt-1001")
                .build();
```

- `durable=true` giúp định nghĩa queue tồn tại qua broker restart theo ngữ nghĩa RabbitMQ.
- `deliveryMode=2` đánh dấu message là persistent.
- Publisher confirm giúp publisher biết broker đã **chấp nhận/ghi nhận** theo đặc tính queue, thay vì chỉ biết client đã viết lên socket.

Tuy vậy, sự cố vật lý nghiêm trọng, xóa queue, policy TTL/max-length, lỗi vận hành và các giới hạn khác vẫn cần được quản lý.

### 10.2. Quorum queue

Với quorum queue, broker yêu cầu quorum replicas chấp nhận message theo ngữ nghĩa RabbitMQ trước khi confirm. Điều này hỗ trợ độ bền/khả năng chịu lỗi node, nhưng làm confirm latency phụ thuộc replication và cluster health.

**Điều không đúng:** “Dùng quorum rồi khỏi cần confirms.” Nếu publisher không biết event nào được broker chấp nhận, nó vẫn không có trạng thái gửi chính xác sau network failure.

**Điều cũng không đúng:** “Tăng batch lên 10.000 sẽ chữa quorum mất majority.” Khi quorum không sẵn sàng, publish có thể block/timeout; tăng outstanding chỉ khuếch đại lượng message chưa rõ kết quả và mức tiêu thụ tài nguyên.

### 10.3. Cách lựa chọn qua requirements

- Message ngắn, ít rủi ro, có thể tái tạo → classic queue hoặc topology phù hợp, confirm tùy ngân sách.
- Event nghiệp vụ quan trọng → durable topology, persistent messages, confirmations, queue type theo yêu cầu availability/durability.
- Quorum khi cần replicated durable queue và chấp nhận chi phí đa số/leader; cân nhắc disk, network, node topology.
- Không cố “giải quyết toàn bộ độ bền” chỉ bằng một cờ queue hoặc một phương thức chờ.

## 11. Ước lượng throughput và số publish đang chờ

### 11.1. Cách chờ quyết định số message có thể pipeline

Giả sử một confirm barrier mất khoảng **20 ms** (chỉ là con số ví dụ để hiểu cơ chế):

- Chờ từng message trong một thread: 1 message / 20 ms ≈ **50 message/giây**, chưa tính processing.
- Chờ một batch 100 message: có thể amortize thời gian chờ cho 100 message, nhưng vẫn tốn thời gian publish, broker storage và networking.
- Async: gửi tiếp khi còn credit; ACK/NACK được nhận độc lập với thread gửi.

**Không lấy phép tính này làm benchmark production.** RabbitMQ có thể batch fsync/replication, confirm latency có phân phối và phụ thuộc queue type, RTTS, CPU và message size. Kết quả thật phải đo tại hạ tầng của bạn.

### 11.2. Little's Law để ước tính in-flight

Một ước lượng hữu ích khi hệ thống tương đối ổn định:

```text
Outstanding ≈ PublishRate × AverageConfirmLatency
```

Ví dụ:

```text
PublishRate            = 500 message/s
AverageConfirmLatency  = 0.08 s

Outstanding ≈ 500 × 0.08 = 40 message
```

Điều này cho thấy để giữ throughput 500 message/s khi confirm mất trung bình 80 ms, publisher cần có **đủ khả năng giữ khoảng 40 publish pending**. Có thể bổ sung headroom dựa trên p95/p99, nhưng không nên tăng vô hạn.

### 11.3. Giới hạn theo bytes, không chỉ số lượng message

```text
MAX_INFLIGHT_MESSAGES = 500
MAX_INFLIGHT_BYTES    = 16 MiB
MAX_BATCH_WAIT        = 50 ms
MAX_CONFIRM_WAIT      = deadline phù hợp p99 + outage policy
```

Các giá trị trên là **ví dụ khởi điểm để thử tải**, không phải ngưỡng chung của RabbitMQ. Nếu payload trung bình 1 MiB, 500 message pending có thể cần rất nhiều RAM dù số lượng message chưa có vẻ lớn.

Các giới hạn cần cân nhắc:

| Giới hạn | Bảo vệ điều gì? |
| --- | --- |
| Message count in-flight | Số event chưa rõ kết quả |
| Bytes in-flight | Heap/network pressure do payload lớn |
| Batch max size | Blast radius khi timeout/failure |
| Max batch age | Latency của event đầu batch |
| Confirm timeout | Thời gian treo lâu bất thường |
| Retry rate/budget | Tránh retry storm khi broker lỗi |
| Outbox backlog/age | SLA end-to-end khi publish chậm |

## 12. Spring AMQP: correlated confirms và returns

Với Spring Boot sử dụng `spring-boot-starter-amqp`, có thể bật publisher confirms và returns:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Điều kiện:** Phải dùng `CachingConnectionFactory` được cấu hình correlated confirms/returns phù hợp. `RabbitTemplate` không tự biến một lệnh `convertAndSend` thông thường thành blocking ACK nếu không chờ future/callback.

### 12.1. `CorrelationData` cho từng lần publish

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

public class SpringConfirmOnce {
    private final RabbitTemplate template;

    public SpringConfirmOnce(RabbitTemplate template) {
        this.template = template;
    }

    public boolean sendAndWait(String eventId, String json)
            throws Exception {

        // Correlation ID chỉ phải duy nhất cho publish attempt.
        CorrelationData cd =
                new CorrelationData(eventId + "-" + UUID.randomUUID());

        template.convertAndSend(
                "orders.events", "orders.created",
                json, cd);

        CorrelationData.Confirm confirm =
                cd.getFuture().get(5, TimeUnit.SECONDS);

        // Broker ACK != chắc chắn đã vào queue nếu thiếu returns.
        return confirm.isAck();
    }
}
```

Hàm `sendAndWait` minh họa cách chờ confirm trong Spring. **Không dùng boolean này một mình làm kết quả cuối** cho event quan trọng vì còn phải xét routing return, timeout và outbox.

### 12.2. Cấu hình callback xác định unroutable

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import jakarta.annotation.PostConstruct;

@Component
public class SpringPublishCallbacks {
    private final RabbitTemplate template;

    public SpringPublishCallbacks(RabbitTemplate template) {
        this.template = template;
    }

    @PostConstruct
    void setup() {
        template.setReturnsCallback(returned -> {
            System.err.println(
                    "UNROUTABLE exchange=" + returned.getExchange()
                    + ", key=" + returned.getRoutingKey()
                    + ", reason=" + returned.getReplyText());

            // Production: ghi eventId/trạng thái ROUTING_FAILED,
            // không chỉ in log.
        });

        template.setConfirmCallback((correlation, ack, cause) -> {
            if (!ack) {
                System.err.println("PUBLISH NACK: " + cause);
            }
            // Callback ngắn; trạng thái cuối cập nhật qua worker riêng.
        });
    }
}
```

**Chú ý:** Mỗi `RabbitTemplate` chỉ hỗ trợ một bộ callbacks returns/confirm theo cấu hình; không để nhiều component ghi đè nhau. Nếu cần mapping chính xác return → event, gắn `messageId` vào message properties hoặc dùng `CorrelationData`/returned property của framework theo phiên bản đang dùng.

Khi cả confirms và returns được bật, Spring liên kết returned-message với `CorrelationData` và bảo đảm returned property được gán trước khi future ACK hoàn thành theo cơ chế framework. Nếu API tên `getReturn()`/`getReturned()` thay đổi theo phiên bản, tham chiếu đúng Javadocs của phiên bản đang sử dụng; không tự viết một phép kiểm tra return dựa vào một tên phương thức không chắc chắn.

### 12.3. Chờ tương lai từng event hoặc đợi toàn batch

```java
List<CorrelationData> correlations = new ArrayList<>();

for (OutboxEvent event : batch) {
    CorrelationData cd = new CorrelationData(event.attemptId());
    correlations.add(cd);
    template.convertAndSend(
            "orders.events", event.routingKey(),
            event.payload(), cd);
}

CompletableFuture<?>[] futures = correlations.stream()
        .map(CorrelationData::getFuture)
        .toArray(CompletableFuture[]::new);

try {
    CompletableFuture.allOf(futures).get(10, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    // Chỉ các futures chưa hoàn tất là UNKNOWN.
}

// Đọc kết quả per correlation; xét ACK/NACK, returned và error.
// Không coi toàn batch là một giao dịch nguyên tử.
```

Đây là **mảnh code** giả định `template`, `batch`, `OutboxEvent` và imports đã có. Để dùng production, xử lý `convertAndSend` exception từng event, giữ eventId/attemptId bền vững và cấu hình converter/content-type phù hợp với payload.

## 13. Phân loại kết quả: điều gì được phép retry?

Đây là bảng quan trọng cho mọi cơ chế confirm:

| Tín hiệu publisher | Trạng thái gợi ý | Hành động |
| --- | --- | --- |
| Confirm ACK, không returned theo hợp đồng | `BROKER_CONFIRMED` | Mark sent ở mức broker; theo dõi consumer riêng |
| Confirm NACK | `BROKER_NACKED` | Retry có giới hạn từ nguồn dữ liệu bền |
| `basic.return(NO_ROUTE)`, sau đó confirm ACK | `ROUTING_FAILED` | Sửa topology/routing key rồi replay |
| Timeout trước confirm | `UNKNOWN` | Retry an toàn với cùng event ID; duplicate có thể xảy ra |
| Connection/channel mất khi đang publish | `UNKNOWN` cho event attempted chưa xác nhận | Reconnect, lập tracker mới, replay từ outbox |
| Event chưa từng gọi publish | `NOT_ATTEMPTED` | Gửi lần đầu, không coi là NACK |
| Publish vào exchange không tồn tại | Channel error/`NOT_FOUND` | Sửa provisioning/tên; đừng retry nóng |
| Lỗi quyền `ACCESS_REFUSED` | Lỗi cấu hình/bảo mật | Sửa quyền theo nguyên tắc tối thiểu |
| Confirm ACK nhưng consumer đưa vào DLQ | Publisher đã hoàn thành ở mức broker | Xử lý DLQ/consumer riêng |

### 13.1. Timeout là trạng thái không chắc chắn

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant Q as Billing queue
    P->>R: Publish(eventId=evt-1001)
    R->>Q: Queue nhận event
    R--xP: ACK bị mất do network
    Note over P: Timeout → UNKNOWN
    P->>R: Retry cùng evt-1001
    R->>Q: Có thể nhận bản thứ hai
    Note over Q: Consumer phải dedupe theo eventId
```

Nếu bạn coi timeout là “broker chắc chắn không nhận” và sinh **event ID mới**, consumer có thể xử lý hai side effects. Vì vậy retry **giữ eventId**, có thể tăng `attemptId` để quan sát lần thử mới.

### 13.2. Không retry nóng mọi lỗi

- Broker đang thiếu disk/quorum → retry có backoff và giám sát cụm, không dồn hàng triệu in-flight.
- Sai binding hoặc sai exchange → sửa topology trước; retry ngay không tạo queue mới.
- Không có quyền `write` → sửa ACL; retry không thay quyền.
- Outbox row đã confirmed → không retry chỉ vì batch khác NACK.
- UNKNOWN → chấp nhận khả năng duplicate, dựa vào consumer idempotency.

## 14. Transactional outbox và consumer idempotency

Với event nghiệp vụ như `orders.created`, khuyến nghị thiết kế:

```mermaid
flowchart TD
    API["Tạo Order"] --> DB["Một DB transaction:<br/>Order + outbox event"]
    DB --> W["Outbox publisher worker"]
    W --> R["RabbitMQ publish<br/>confirm + mandatory"]
    R --> CHECK{"Kết quả"}
    CHECK -->|"ACK và route đúng"| SENT["Mark BROKER_CONFIRMED"]
    CHECK -->|"NACK"| RETRY["Retry có backoff"]
    CHECK -->|"NO_ROUTE"| FIX["Sửa topology,<br/>replay sau"]
    CHECK -->|"Timeout"| UN["UNKNOWN, retry an toàn"]
    RETRY --> W
    FIX --> W
    UN --> W
    R --> C["Billing consumer"]
    C --> DEDUPE["Idempotent DB transaction"]
    DEDUPE --> ACK["Consumer ACK"]
```

### 14.1. Vì sao cần outbox?

Nếu API commit Order ở database rồi chương trình crash trước khi publish, publisher confirms **không giúp gì**, vì chưa có lần publish nào để xác nhận. Transactional outbox giải quyết khoảng trống này: lưu **đơn hàng và event cần phát trong cùng một DB transaction**.

Một outbox row có thể chứa:

```text
eventId         = evt-1001
aggregateId     = ORD-1001
eventType       = order.created.v1
payload         = { ... }
status          = PENDING / IN_FLIGHT / ACKED / UNKNOWN / FAILED
attemptId       = evt-1001-attempt-3
createdAt       = ...
lastAttemptAt   = ...
nextRetryAt     = ...
```

Worker chọn một lô theo lease/claim, publish và ghi kết quả. Nếu worker crash sau khi broker nhận event nhưng trước khi outbox ghi ACK, row được replay; **consumer idempotency** bảo đảm side effect không lặp.

### 14.2. Consumer chống trùng

Ví dụ Billing lưu `processed_events(consumer_name,event_id)` với unique key, trong **cùng DB transaction** với việc tạo hóa đơn.

- Nếu event ID mới: ghi hóa đơn và processed event, commit, rồi consumer ACK.
- Nếu event ID đã tồn tại: bỏ qua side effect, consumer ACK delivery mới.
- Nếu DB thất bại: không ACK sớm; xử lý retry/DLX theo chính sách.

Đây là **at-least-once delivery + effectively-once business effect dưới điều kiện idempotency**, không phải tuyên bố RabbitMQ tự bảo đảm exactly-once end-to-end.

### 14.3. NACK và rollback của một batch

Một batch 100 message có 99 ACK, 1 NACK **không thể rollback 99 message đã vào queue** chỉ nhờ lỗi tổng hợp của batch. Outbox cần lưu trạng thái per event hoặc chấp nhận replay duplicate có kiểm soát.

## 15. Tối ưu không có nghĩa bỏ giới hạn

### 15.1. Điều khiển publisher rate

Một publisher async không đặt giới hạn outstanding có thể bị:

- Heap tăng do map giữ event/body.
- Timeout hàng loạt vì callback/executor bị nghẽn.
- Nhiều publish UNKNOWN sau một connection loss.
- Lỗi downstream/retry storm nếu phát quá nhanh.
- Broker disk/memory alarms, giảm khả năng nhận publish.

Đặt `Semaphore` hoặc credit window cho **số message outstanding**, và giới hạn **bytes**, không chỉ số message.

### 15.2. Thread-safety của channel

RabbitMQ Java client khuyến nghị tránh dùng chung `Channel` để publish **đồng thời** từ nhiều thread không có đồng bộ phù hợp. Với confirms:

- `getNextPublishSeqNo()` phải gắn với đúng `basicPublish`.
- Chỉ một publish owner/thread cho mỗi channel giúp correlation dễ hiểu.
- Nhiều worker có thể dùng **nhiều channel** trên cùng connection, mỗi channel tracker riêng.
- Confirm callback chạy trên thread do client quản lý; đừng block nó bằng DB I/O.
- Không gọi publish lại trực tiếp ngay trong callback confirm; chuyển retry sang publisher worker.

### 15.3. Client recovery không tự republish

Khi connection mất:

1. Đánh dấu publish chưa xác nhận của channel cũ là `UNKNOWN`.
2. Cho phép client/framework khôi phục connection/channel/topology theo cấu hình.
3. Khởi tạo mới sequence mapping của channel mới.
4. Dựa vào outbox để **tự republish** event chưa hoàn tất theo chính sách.
5. Theo dõi duplicate và consumer idempotency.

**Automatic connection recovery không tự động tái phát mọi publish chưa confirm.**

## 16. Thiết kế benchmark để quyết định dựa trên số liệu

Không nên so ba cơ chế chỉ bằng một lần chạy localhost với vài chục message. Hãy đo với queue type, kích thước payload và mạng đại diện cho production.

### 16.1. Ma trận thử nghiệm

| Biến | Giá trị thử gợi ý |
| --- | --- |
| Cơ chế confirm | Per-message, batch, async |
| Batch size | 1, 20, 100, 500 |
| Max in-flight async | 20, 100, 500 (tùy bytes/heap) |
| Payload | 1 KiB, 10 KiB, 256 KiB |
| Queue type | Classic/quorum theo môi trường thực |
| Queue durability + message mode | Durable/persistent cho bài đo an toàn |
| Network | Localhost, LAN/latency thực tế |
| Consumer behavior | Có consumer nhanh, consumer chậm, không consumer |
| Tình trạng broker | Bình thường, có backlog, disk/cluster hạn chế |
| Failure injection | Mất network, restart client, sai binding, mất quorum trong lab |

### 16.2. Metrics đo bắt buộc

- `publish_throughput_messages_per_second`.
- `publisher_confirm_latency_p50_p95_p99`.
- `publisher_outstanding_count` và tuổi oldest pending.
- `publisher_confirm_nack_count`.
- `publisher_confirm_timeout_count`.
- `publisher_return_no_route_count`.
- `outbox_backlog_size` và age của event cũ nhất.
- CPU, heap, GC, thread count của publisher.
- Broker disk/memory alarms, queue Ready/Unacked, storage/quorum health.
- Tỷ lệ retry/duplicate và **business completion latency** ở consumer.

Các tên trên là **gợi ý instrument ứng dụng**, không phải tên metric có sẵn giống nhau trên mọi RabbitMQ exporter.

### 16.3. Quy trình thử tải

1. Đảm bảo exchange, queue, binding và quyền chính xác trước traffic.
2. Chạy baseline chờ từng message, đo thông lượng và p99 confirm latency.
3. Chạy batch cùng message count/payload/queue, đo batch throughput và mức chờ.
4. Chạy async có giới hạn in-flight, xác minh map không tăng vô hạn.
5. Tăng một biến mỗi lần, ví dụ batch size hoặc max outstanding.
6. Thử outage: kill client giữa publish, mất connection, broker failover trong môi trường lab.
7. Đối soát event ID: số record nguồn, số broker-confirmed, số returned/UNKNOWN và số side effect tại consumer.
8. Chọn cấu hình **đơn giản nhất đạt SLA, có biên an toàn**; lưu benchmark cùng phiên bản RabbitMQ/client, queue type và cấu hình cluster.

Không nên thực hiện fault injection gây gián đoạn trên cluster production để chứng minh một API confirm.

## 17. Quy trình chọn thực tế cho ba loại hệ thống

### 17.1. Hệ thống nhỏ, ít sự kiện

**Ví dụ:** Inventory admin phát 20 cập nhật/ngày.

- Cơ chế: **chờ từng message** hoặc Spring `CorrelationData.getFuture().get`.
- An toàn: nếu sự kiện quan trọng vẫn lưu outbox, bật mandatory/returns.
- Vận hành: log per event, timeout hợp lý, retry có giới hạn.
- Tối ưu: không cần tracker async phức tạp nếu SLO đã đạt.

### 17.2. Batch ETL định kỳ

**Ví dụ:** Một job tổng hợp 10.000 audit events mỗi đêm.

- Cơ chế: **batch confirms** với batch count/bytes/age.
- An toàn: lưu source IDs và checkpoint/lease; không xóa nguồn khi batch timeout.
- Xử lý lỗi: có thể phải replay với idempotent consumer nếu không tracking per event.
- Vận hành: quan sát thời gian hoàn tất job, số UNKNOWN và backlog.

Nếu ETL phát qua nhiều channel để tăng thông lượng, mỗi channel có sequence/tracker riêng; **không xem một `waitForConfirms` là barrier cho toàn JVM**.

### 17.3. Event-driven commerce có tải lớn

**Ví dụ:** Order Service phát liên tục các sự kiện phục vụ Billing, Shipping và Audit.

- Cơ chế: **async correlated publisher confirms**.
- An toàn: transactional outbox, event ID bền, mandatory/returns, consumer idempotency.
- Kiểm soát: max in-flight, max bytes, bounded completion queue, retry budget.
- Broker: durable exchanges/queues theo hợp đồng, persistent messages và quorum queue khi cần replication.
- Vận hành: metrics per event/batch, báo động confirm latency, returns, outbox age và DLQ.

**Điểm không đổi giữa ba trường hợp:** Nếu dữ liệu quan trọng, **nguồn phát lại và xử lý duplicate** quan trọng hơn việc chờ đồng bộ hay bất đồng bộ.

## 18. Lỗi chọn cơ chế thường gặp

| Thiết kế sai | Hậu quả | Thay thế |
| --- | --- | --- |
| “Async confirm không an toàn vì không block” | Bỏ lỡ cơ chế throughput tốt | Dùng async + correlation + outbox + bounded in-flight |
| “Sync wait bảo đảm không có duplicate” | Timeout vẫn có thể tạo retry duplicate | Event ID ổn định + idempotent consumer |
| “Bật confirms là chắc đã tới Billing” | Unroutable vẫn có thể ACK | Mandatory returns/AE monitoring |
| “Queue durable thì khỏi cần confirms” | Publisher không biết broker đã ghi chưa | Persistent + confirms |
| “Quorum queue loại bỏ mọi timeout” | Cluster/network vẫn có lỗi | Recovery + outbox, quan sát majority |
| “Batch ACK thất bại nghĩa cả lô rollback” | Retry trùng event đã ACK | Per-message results hoặc idempotency |
| “Timeout nghĩa broker từ chối” | Dễ phát trùng | UNKNOWN, retry an toàn |
| “Prefetch giới hạn publish đang chờ” | Đặt sai cơ chế flow control | Max publisher in-flight riêng |
| “Một channel dùng chung mọi publish thread” | Ghép sai sequence/event ID | Channel owner rõ, mỗi tracker riêng |
| “Callbacks có thể làm DB transaction chậm” | Chặn dispatch/timeout | Completion worker riêng |
| “Tăng batch size càng lớn càng tốt” | Blast radius và memory tăng | Thử count/bytes/age |
| “Retry lập tức mọi exception” | Lỗi ACL/topology không được sửa | Phân loại lỗi, backoff/circuit breaker |
| “RabbitMQ tự republish sau reconnect” | Event chưa confirm bị bỏ qua | Outbox replay |
| “Ack publisher tức là consumer đã commit DB” | Che khuất DLQ/consumer failure | Theo dõi xử lý nghiệp vụ riêng |
| “Dùng deliveryTag consumer làm eventId publisher” | Sai phạm vi tag | Stable eventId và channel publish sequence |

## 19. Bài tập tình huống có đáp án

**Câu 1.** Một service chỉ publish 10 message/ngày và có SLO latency rộng. Nên dùng async tracker phức tạp ngay không?

**Đáp án:** Không nhất thiết. Chờ từng message dễ triển khai, đủ hiệu năng; nếu message quan trọng vẫn cần outbox/returns/idempotency.

**Câu 2.** Publisher chờ từng message, confirm timeout, sau đó retry cùng event. Có thể xuất hiện hai bản trong queue không?

**Đáp án:** Có. Broker có thể đã nhận publish trước khi confirm bị mất. Giữ event ID và consumer dedupe.

**Câu 3.** Batch 100 event có một NACK và 99 ACK. Chỉ dùng `waitForConfirms` trả `false`, có thể khẳng định event nào NACK không?

**Đáp án:** Không. API chờ batch tổng hợp không cung cấp danh sách chính xác; dùng sequence/callback hoặc chấp nhận retry an toàn theo idempotency.

**Câu 4.** Async publisher gửi 50.000 message nhưng không giới hạn outstanding. Broker chậm. Rủi ro chính?

**Đáp án:** Heap, pending map, số event UNKNOWN, callback backlog và retry storm tăng. Đặt credit/message+byte limits.

**Câu 5.** Publisher nhận confirm ACK nhưng message không khớp binding. Điều này có thể xảy ra không?

**Đáp án:** Có. Confirm ACK không phải routing success; bật mandatory và xử lý basic.return, hoặc AE/backup queue monitoring.

**Câu 6.** Publisher gửi message persistent vào quorum queue nhưng không bật confirms. Nó biết chính xác broker đã chấp nhận chưa?

**Đáp án:** Không. Durability của queue không cho publisher kết quả khi mất connection; cần confirms.

**Câu 7.** Một đợt benchmark ghi `λ=400 msg/s`, confirm latency trung bình `W=0,1s`. Outstanding trung bình ước tính?

**Đáp án:** Khoảng **40 message** (`L ≈ λ×W`), chưa tính p99/headroom.

**Câu 8.** Chọn timeout 100 ms chỉ vì queue bình thường ACK trong 20 ms trung bình. Có an toàn không?

**Đáp án:** Cần đo p95/p99 và trạng thái tải/quorum; timeout quá thấp tạo UNKNOWN giả và retry không cần thiết.

**Câu 9.** Có 3 publisher threads dùng cùng channel và cùng gọi `getNextPublishSeqNo` rồi `basicPublish` mà không đồng bộ. Rủi ro?

**Đáp án:** Sequence có thể ghép nhầm event; dùng một owner/channel hoặc đồng bộ đúng cách.

**Câu 10.** Mất channel sau khi publish 10 event, 7 nhận ACK, 3 chưa có confirm. Xử lý thế nào?

**Đáp án:** Giữ 7 ACK theo kết quả đã biết, 3 UNKNOWN. Tạo channel mới/tracker mới và retry 3 theo outbox/idempotency.

**Câu 11.** Spring `publisher-confirm-type=correlated` và `publisher-returns=true`, nhưng `template.mandatory=false`. Có nhận return NO_ROUTE đúng yêu cầu không?

**Đáp án:** Không theo cơ chế mandatory returns; cần bật mandatory cho publish yêu cầu phát hiện unroutable.

**Câu 12.** Một event có `basic.return(NO_ROUTE)` rồi publisher confirm ACK. Mark outbox `BROKER_CONFIRMED` được không?

**Đáp án:** Không theo hợp đồng “phải tới queue nghiệp vụ”. Mark `ROUTING_FAILED`, sửa binding/topology và replay.

**Câu 13.** Tại sao 1.000 ACK publisher không chứng minh 1.000 hóa đơn đã tạo?

**Đáp án:** ACK xác nhận publish ở broker. Consumer processing/DB commit và ACK delivery là giai đoạn khác.

**Câu 14.** Nếu một event có payload 5 MiB, tăng max outstanding từ 100 lên 10.000 có thể gây gì?

**Đáp án:** Memory/byte pressure cực lớn, latency/GC tăng, số UNKNOWN khi mất kết nối lớn. Giới hạn theo bytes và message count.

**Câu 15.** Khi nào chờ batch là một điểm trung gian hợp lý?

**Đáp án:** Khi workload gửi nhiều message theo lô, cần throughput hơn per-message wait nhưng có thể chấp nhận blocking mỗi lô và có cơ chế phục hồi/đối soát.

**Câu 16.** RabbitMQ có thể gửi ACK sequence 10 trước ACK sequence 9 không?

**Đáp án:** Có thể có thứ tự confirm không trùng thứ tự publish trong một số tình huống. Không giả định “ACK 10 ⇒ ACK 9” trừ khi ACK 10 có `multiple=true` và các sequence liên quan còn outstanding.

**Câu 17.** Một publisher có outbox nhưng consumer không idempotent. Đã đủ an toàn chưa?

**Đáp án:** Chưa. Khi confirm bị mất, outbox retry có thể đưa cùng event vào queue hai lần; consumer cần dedupe.

**Câu 18.** Quorum queue thiếu majority; nên tăng batch lên 100.000 để bù throughput không?

**Đáp án:** Không. Khắc phục cluster availability trước, giữ giới hạn in-flight, theo dõi timeout và backlog outbox.

## 20. Checklist trước production

- **Đã nêu yêu cầu an toàn:** mất/trùng message ảnh hưởng thế nào, có outbox/nguồn replay chưa?
- **Đã chọn cơ chế confirm bằng số đo**, không vì cảm giác sync an toàn hơn hoặc async nhanh hơn?
- **Bật `confirmSelect()`** trên đúng Java channel, hoặc Spring correlated confirms?
- **Có `mandatory=true`/returns** với contract yêu cầu queue nhận và xử lý alternate exchange nếu dùng?
- **Có eventId bền**, phân biệt eventId/attemptId/publish sequence?
- **Có phân loại** ACKED/NACKED/RETURNED/UNKNOWN/NOT_ATTEMPTED?
- **Timeout không bị coi là NACK**, giữ source để retry an toàn?
- **Có consumer idempotency**, ACK sau xử lý/commit và retry/DLQ có giới hạn?
- **Đã chọn durability phù hợp**: queue type, durable, persistent, quorum khi cần?
- **Đã giới hạn in-flight count và bytes**; callback không chạy DB/API blocking?
- **Không chia sẻ channel concurrent publish không an toàn**; tracker theo từng channel/generation?
- **Đã thử broker chậm, mất connection, restart và channel shutdown** trong lab?
- **Đã đo throughput và p95/p99 confirm latency** với message size/network/queue type thực tế?
- **Có metrics returns, confirms, UNKNOWN, outbox age, retry, CPU/heap, disk/memory/quorum?**
- **Có runbook** sửa topology sai, tắc nghẽn broker, backlog outbox, cảnh báo DLQ?
- **Có quyền tối thiểu, TLS và secrets management**, không log PII trong payload?

## 21. Tổng kết

**Lựa chọn publisher confirm theo yêu cầu an toàn và hiệu năng không phải chọn giữa “an toàn” và “nhanh”.** Cơ chế nào cũng cần được đặt trong thiết kế bảo vệ message đầy đủ.

- **Chờ từng message:** dễ triển khai, dễ suy luận, phù hợp tần suất thấp; throughput có thể bị giới hạn bởi việc chờ tuần tự.
- **Chờ theo lô:** cân bằng giữa đơn giản và hiệu năng; nhưng batch không nguyên tử, partial failure/timeout phải được xử lý cẩn thận.
- **Async correlated confirms:** hiệu quả với tải cao và phân loại per-message; cần sequence tracking, bounded in-flight, timeout recovery, thread-safety và giám sát.

**Không có kiểu chờ confirm nào tự thay thế** mandatory returns, durable topology, persistent message, transactional outbox, consumer acknowledgement, retry/DLX, quorum health hoặc idempotency.

Với hệ thống nghiệp vụ quan trọng, hãy thiết kế **nguồn phát bền + publisher confirm + returns + xử lý UNKNOWN + consumer idempotency**, sau đó chọn chiến lược đồng bộ/batch/bất đồng bộ **đơn giản nhất đáp ứng SLO đã đo**.

### Tài liệu tham khảo

- [RabbitMQ — Publisher Confirms, NACK, Ordering and Durability](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Tutorial 7: Reliable Publishing with Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Publishers and Unroutable Messages](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Queues and Durability](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
