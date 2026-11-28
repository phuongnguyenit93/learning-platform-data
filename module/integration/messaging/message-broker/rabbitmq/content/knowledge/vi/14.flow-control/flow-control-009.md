# Điều tiết tốc độ gửi theo số lượng confirms đang chờ

Trong RabbitMQ, một publisher có thể gọi `basic.publish` nhanh hơn nhiều so với khả năng broker định tuyến, ghi message xuống đĩa hoặc nhân bản tới các thành viên quorum queue. Nếu cứ gửi liên tục mà không giới hạn, số message **đã publish nhưng chưa nhận publisher confirm** sẽ tăng, bộ nhớ của ứng dụng bị chiếm dụng, thời gian chờ kéo dài và khi xảy ra sự cố producer có thể phải đối soát một lượng lớn kết quả **chưa xác định**.

Một kỹ thuật backpressure rất thực dụng là đặt **cửa sổ publish chưa xác nhận** (*outstanding publisher-confirm window*, hay *in-flight window*): publisher chỉ được giữ tối đa `W` lần gửi đang chờ kết quả trên một nhóm channel được quản lý. Mỗi lần gửi chiếm một suất; khi broker trả `basic.ack` hoặc `basic.nack`, suất tương ứng được giải phóng. Nếu hết suất, publisher **ngừng đọc thêm từ nguồn sự kiện hoặc chờ**, thay vì chất thêm vô hạn vào RAM.

Bài thuộc chương **Điều tiết tải**, trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing và Java/Spring AMQP; thực hành publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Nội dung tập trung vào việc dùng **số confirms đang chờ** để điều khiển tốc độ gửi, không nhầm lẫn cơ chế do ứng dụng tự đặt với flow control/resource alarms do RabbitMQ thực thi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa chính xác **publish outstanding**, ACK/NACK, `multiple=true` và phạm vi sequence number theo channel.
2. Giải thích cách một **cửa sổ hữu hạn** tạo backpressure ở producer và vì sao đây không phải `basic.qos/prefetch` của consumer.
3. Ước lượng window từ throughput, độ trễ confirm và ngân sách bộ nhớ; dùng Little's Law như công cụ xấp xỉ, không như bảo đảm cứng.
4. Cài đặt publisher Java Client có **Semaphore**, `ConcurrentSkipListMap`, asynchronous confirm callbacks và chính sách kết quả UNKNOWN.
5. Cài đặt ý tưởng tương tự với Spring AMQP `RabbitTemplate` và `CorrelationData`, chú ý số request đang chờ và phản hồi return.
6. Tách **broker internal flow state**, **`connection.blocked` do disk/memory alarm** và **application window đã đầy**.
7. Thiết kế timeout, retry/outbox, bảo vệ message lớn, công bằng giữa nhóm publisher và cách điều chỉnh window có kiểm soát.
8. Xây dựng metrics, runbook và các bài kiểm thử nhằm xác nhận **không vượt giới hạn**, không giải phóng quota hai lần và không mất event đã commit.

## 2. Định nghĩa: “confirms đang chờ” là những gì?

Khi publisher bật confirm mode trên một AMQP 0-9-1 channel bằng `confirm.select`, những publish tiếp theo được đánh số thứ tự tăng dần **trên channel đó**. Client có thể lấy số của publish kế tiếp qua `channel.getNextPublishSeqNo()` trước khi gọi `basicPublish(...)`.

Broker phát **publisher `basic.ack`** hoặc **publisher `basic.nack`** để giải quyết những publish tương ứng. Đây là tín hiệu **broker → publisher**, khác với consumer `basic.ack` là tín hiệu **consumer → broker** sau khi xử lý delivery.

Gọi `P_c(t)` là tập sequence number của các publish attempt đã gửi trên channel `c` nhưng ứng dụng chưa quan sát được ACK/NACK ở thời điểm `t`:

\[
I_c(t) = |P_c(t)|
\]

Nếu publisher quản lý nhiều channel:

\[
I_{\mathrm{total}}(t) = \sum_{c\in C} I_c(t)
\]

Một **hard window** toàn producer đặt ràng buộc:

\[
0 \le I_{\mathrm{total}}(t) \le W
\]

**Cửa sổ phải giới hạn trước khi publish**, không phải sau khi bộ nhớ đã chứa một triệu event. Tốt nhất là event nằm trong **transactional outbox/durable job store** và publisher worker chỉ claim/lấy thêm khi còn ngân sách.

### Sơ đồ cửa sổ đang mở và hết suất

```mermaid
flowchart LR
    DB[("Outbox / nguồn bền vững")] --> GATE{"Còn confirm permit?"}
    GATE -->|"Có"| RESERVE["Giữ 1 permit + lưu pending seq"]
    RESERVE --> SEND["basic.publish"]
    SEND --> BROKER["RabbitMQ"]
    BROKER -->|"basic.ack / basic.nack"| SETTLE["Resolve pending; trả permit"]
    SETTLE --> GATE
    GATE -->|"Không"| WAIT["Tạm dừng gửi / backpressure"]
    WAIT -->|"Permit được trả"| GATE
    BROKER -.->|"connection blocked / flow"| PAUSE["Broker hạn chế tốc độ"]
```

Có **hai điều khiển độc lập** trong hình: gate của ứng dụng bảo vệ giới hạn outstanding, còn broker có cơ chế tự giảm tốc độ khi các thành phần nội bộ không theo kịp. Chúng bổ sung cho nhau, không thay thế nhau.

### Ví dụ tập pending

```text
W = 5
Channel A đã gửi seq 101, 102, 103, 104, 105.

Pending = {101,102,103,104,105}
I = 5 -> Không cấp thêm permit để gửi seq 106.

Broker: basic.ack(tag=103, multiple=true)
  => seq 101, 102, 103 được ACK
  => pending = {104,105}
  => trả chính xác 3 permits; I = 2

Producer có thể gửi seq 106,107,108 rồi đầy cửa sổ lần nữa.
```

Window `W=5` ở đây là **giới hạn số publish chưa có kết quả**, không phải **5 message/giây**. Nếu broker confirm rất nhanh thì cùng một permit có thể được tái sử dụng nhiều lần trong một giây; nếu confirm chậm, throughput tự giảm.

## 3. Phân biệt ba cơ chế thường cùng được gọi là flow control

| Cơ chế | Chủ thể kiểm soát | Điều kiện kích hoạt | Tín hiệu quan sát | Việc ứng dụng nên làm |
| --- | --- | --- | --- | --- |
| **Confirm in-flight window** | Publisher do chúng ta viết | Số publish chưa confirm đạt `W` | `pending.size()`, số permits còn lại | Dừng lấy/gửi thêm event, giữ trong outbox |
| **RabbitMQ internal flow control** | Broker | Publish nhanh hơn queue/storage/replication có thể hấp thụ | Connection/channel state `flow` | Giảm tốc producer, xem queue ingress và tài nguyên |
| **Resource alarm / connection.blocked** | Broker | Memory vượt watermark hoặc disk free dưới watermark | `connection.blocked` / `unblocked`; connection state `blocked` | Tạm dừng publish, chẩn đoán alarm, không retry nóng |
| **Consumer prefetch** | Broker phối hợp consumer | Delivery chưa ACK đạt giới hạn `basic.qos` | `messages_unacknowledged`, consumer credit | Giới hạn lượng việc đã giao cho consumer |
| **Rate limiter/token bucket** | Ứng dụng hoặc gateway | Số publish mỗi giây vượt ngân sách | Token/rate counters | Chặn burst và bảo vệ quota downstream |

**Đừng nhầm `connection state=flow` với một notification `connection.blocked`.** Flow control nội bộ thường làm kết nối publish luân phiên bị hạn chế rồi tiếp tục, nhìn từ client có thể giống network chậm. `connection.blocked` là notification riêng cho tình trạng broker thiếu memory/disk; `connection.unblocked` được gửi khi các alarm đã giải tỏa. Xem [RabbitMQ Flow Control](https://www.rabbitmq.com/docs/flow-control) và [Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked).

**Cũng đừng dùng `channel.basicQos(10)` để giới hạn publisher confirms.** Prefetch được thiết kế cho **consumer deliveries chưa ACK**, không đặt giới hạn số publisher confirms đang chờ. Nếu muốn window publisher, phải tự áp đặt nó trong chương trình hoặc dùng cơ chế giới hạn tương đương của framework. Xem [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

### Broker flow control không phải NACK

Khi connection bị hạn chế do flow control hoặc resource alarm, lần publish có thể **bị chậm/chặn**; không mặc nhiên nhận NACK ngay. Ngược lại, application window đầy **không có nghĩa RabbitMQ đang thiếu tài nguyên**: có thể do network RTT cao, timeout quá chặt hoặc publisher không xử lý ACK/NACK callback đúng.

## 4. Vì sao không gửi vô hạn rồi đợi confirm?

Giả sử publisher tạo 8.000 event/giây, broker chỉ có thể xác nhận trung bình 2.000 event/giây trong giai đoạn chịu tải. Nếu ứng dụng không giới hạn pending, số event chưa có kết quả tăng nhanh:

\[
\Delta I \approx (\lambda_{\mathrm{send}}-\lambda_{\mathrm{confirm}})\times T
\]

Trong 60 giây ở ví dụ, số outstanding có thể tăng thêm xấp xỉ:

\[
(8.000-2.000)\times 60 = 360.000\ \text{attempts}
\]

Nếu mỗi pending entry giữ **body 4 KiB** cộng metadata, riêng payload có thể chiếm khoảng **1,4 GiB**, chưa tính object overhead, map, log hay byte buffers của client. Đây là rủi ro OOM trước khi một broker có thể phản hồi lỗi.

Với window `W=500`, publisher **ngừng gọi thêm `basicPublish`** khi có 500 outstanding, giảm áp lực từ producer tới broker. Sự kiện còn lại được giữ **bền vững** ở nguồn, hoặc hệ thống upstream nhận thông báo cần thử lại theo chính sách. Không để một hàng chờ RAM vô hạn phía trước window; như vậy chỉ di chuyển chỗ OOM.

### Kiểm soát theo số lượng vẫn có một điểm mù: message size

`W=500` không chứng minh memory bị giới hạn ở mức nhỏ nếu mỗi payload có kích thước 5 MiB. Cần thêm giới hạn:

```text
maxOutstandingMessages = 500
maxOutstandingBytes    = 64 MiB
maxSingleMessageBytes  = 1 MiB
maxQueuedInMemory      = 1000 events (hoặc 0 nếu chỉ đọc outbox)
```

Các số là **minh họa thiết kế**, không phải thông số mặc định RabbitMQ. Nếu dùng cả giới hạn count và bytes, mỗi publish phải giữ **cả hai loại quota trước khi gửi** và giải phóng cả hai khi attempt được giải quyết/được thu hồi đúng quy trình.

## 5. Ước lượng window với Little's Law

Trong trạng thái ổn định, nếu publisher giải quyết trung bình `\lambda` publish mỗi giây và mỗi publish tồn tại trong trạng thái outstanding trung bình `L` giây, số outstanding trung bình xấp xỉ:

\[
\bar I \approx \lambda \times L
\]

Ví dụ publisher muốn đạt **2.000 publish/giây**, confirm latency trung bình khoảng **0,12 giây**:

\[
\bar I \approx 2.000 \times 0,12 = 240
\]

Một cửa sổ `W=256` có thể gần mức tối thiểu để duy trì thông lượng đó trong điều kiện ổn định. Tuy nhiên, nếu latency có đuôi p99 0,6 giây, chỉ cần vài lần spike là window đầy và producer phải chờ. Có thể thử `W=384`, `512` hoặc giá trị khác rồi **đo thực tế**, không lấy công thức làm một cam kết throughput chắc chắn.

| Throughput mong muốn | Confirm latency trung bình | Outstanding trung bình gần đúng | Window dùng trong thử nghiệm |
| --- | --- | --- | --- |
| 200 msg/s | 50 ms | 10 | 16–32 |
| 1.000 msg/s | 100 ms | 100 | 128–256 |
| 2.000 msg/s | 120 ms | 240 | 256–512 |
| 5.000 msg/s | 250 ms | 1.250 | 1.500–2.000 |

Những window trong cột cuối chỉ là **dải điểm bắt đầu benchmark**, không phải khuyến nghị cố định. Kết quả còn phụ thuộc queue type (classic/quorum), durability, message size, topology (một publish route đến nhiều queue), cluster RTT, disk, replication và độ lớn batch.

### Giới hạn ý nghĩa công thức

- Little's Law dùng cho **hệ thống ổn định** và số trung bình, không trực tiếp tính giới hạn p99 hay số message tối đa.
- Độ trễ confirm có thể thay đổi mạnh khi disk batching, quorum leader failover hoặc resource alarm.
- ACK/NACK có thể được broker gộp; một callback `multiple=true` giải quyết **nhiều publish**, nên **không dùng số callback/giây** thay cho publish/giây.
- Nếu publish bị return do unroutable, confirm vẫn có thể ACK; phải tính attempt được giải quyết nhưng **phân loại lỗi routing riêng**.
- Khi hết quota, việc **chờ** cũng tiêu thụ tổng thời gian hoàn thành event; end-to-end SLO có thể vi phạm dù broker không lỗi.

## 6. Thiết kế fixed window trước khi nghĩ đến thuật toán thích nghi

Một publisher có thể có các thành phần:

```mermaid
flowchart TD
    API["Order API / producer transaction"] --> O[("Outbox bền vững")]
    O --> POLL["Outbox worker: chọn event READY"]
    POLL --> CAP{"Còn global permits và byte budget?"}
    CAP -->|"Không"| DEFER["Dừng claim thêm / lập lịch sau"]
    CAP -->|"Có"| STORE["Lưu attemptId + seq => pending"]
    STORE --> SEND["basic.publish trên publisher channel"]
    SEND --> RMQ["RabbitMQ / exchange -> queue"]
    RMQ -->|"confirm ACK/NACK"| CALLBACK["Confirm callback"]
    CALLBACK --> SETTLE["Resolve đúng pending + trả permits"]
    SETTLE --> RESULT["Worker ghi kết quả attempt vào outbox"]
    RESULT --> POLL
    SEND -->|"Channel chết / không có confirm"| UNKNOWN["Dừng lane, UNKNOWN, reconnect rồi retry"]
    UNKNOWN --> O
```

**Trình tự đúng:** giữ quota trước → lưu mapping attempt/sequence → publish → đợi broker confirm/return hoặc xử lý mất kết nối → giải phóng quota **đúng một lần** khi attempt đã được kết thúc trong phiên channel hiện tại.

### Chọn nơi chặn publish

| Vị trí chặn | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Ngay trước đọc outbox | Không chất event vào bộ nhớ, áp lực lan về DB/durable source | Cần poller tôn trọng capacity |
| Sau khi đọc outbox nhưng trước publish | Dễ làm với Semaphore | Giữ event đã claim và có thể hết lease; cần giới hạn batch đọc |
| Trong HTTP request thread | Cho backpressure trực tiếp tới client | Request timeout/threads bị giữ, dễ tạo áp lực lên API |
| Trong publish callback | **Không phù hợp để đợi permit** | Callback bị block, confirm không được xử lý, có thể deadlock |

Thiết kế thường tốt hơn cho nghiệp vụ quan trọng là **commit outbox trước**, sau đó worker nền chỉ lấy thêm event khi còn permits. API không phải chờ một broker đang bị chặn vì disk alarm.

### Không tự động “thả permit khi callback timeout”

Đây là điểm rất dễ sai. Nếu một confirm chưa về sau 5 giây, điều đó **không chứng minh broker chưa nhận message**. Nếu ứng dụng thả permit rồi tiếp tục publish trên **cùng channel còn mở**, số message thật sự chưa được broker giải quyết có thể **vượt hard window**, và confirm trễ có thể dẫn tới **giải phóng quota hai lần**.

Chính sách an toàn hơn cho hard window:

1. **Timeout chờ permit:** ngừng lấy/gửi thêm, giữ outbox event ở trạng thái có thể thử lại; chưa publish nên chưa tạo thêm outstanding.
2. **Timeout chờ publisher confirm:** đánh dấu attempt **nghi UNKNOWN**, dừng publishing lane và điều tra; không lập tức tái dùng quota cho lane đang bị kẹt.
3. Nếu cần reset, **đóng hoặc thay channel/connection theo quy trình**, chốt các pending attempt còn chưa có tín hiệu thành UNKNOWN, dùng cơ chế resolve **đúng một lần** và khởi tạo lane/window mới.
4. **Late confirm** từ lane cũ, nếu quan sát được, phải được tương quan theo attempt ID/channel identity; không tự ghi đè kết quả của attempt mới.
5. Retry với **event ID ổn định** và consumer idempotent vì publish bị UNKNOWN **có thể đã tới queue**.

Window bảo vệ bộ nhớ và áp lực tức thời, **không thay thế outbox, publisher confirms hoặc deduplication**.

## 7. ACK/NACK và `multiple` quyết định khi nào trả permit

Trong RabbitMQ confirm mode, mỗi publish có sequence number trong **channel publisher**. Khi nhận callback:

- `basic.ack(tag, multiple=false)`: chỉ seq bằng `tag` được ACK.
- `basic.ack(tag, multiple=true)`: mọi seq **đang pending và ≤ tag** trong channel được ACK.
- `basic.nack`: ý nghĩa phạm vi `deliveryTag/multiple` tương tự, nhưng là kết quả âm, không phải consumer NACK.
- `basic.return` với `mandatory=true` báo unroutable; **không** tự giải phóng confirm permit nếu policy là chờ broker ACK/NACK cho publish đó.

| Callback | Pending trước | Pending sau | Số permits được trả |
| --- | --- | --- | ---: |
| ACK(tag=4, multiple=false) | {1,2,3,4,5,6} | {1,2,3,5,6} | 1 |
| ACK(tag=3, multiple=true) | {1,2,3,5,6} | {5,6} | 3 |
| NACK(tag=6, multiple=true) | {5,6} | {} | 2 |

Trong ví dụ, tổng 6 permits được trả cho **6 entry thực sự bị loại khỏi pending**. Không trả `tag=6` permits cho callback cuối, cũng không trả lại seq 4 hai lần vì nó đã ACK riêng.

### Pseudocode cho việc settle đúng một lần

```text
onConfirm(tag, multiple, outcome):
    if multiple:
        entries = snapshot(pending entries with seq <= tag)
    else:
        entries = [pending[tag]] if still present

    for each entry:
        if atomicRemove(pending, entry.seq, entry.value) succeeds:
            remove attempt correlation
            record ACK/NACK (hoặc ACK + RETURNED)
            release exactly one permit
        else:
            // Entry đã được settle, không trả permit lần nữa.
```

Với nhiều channel, cần phân tách pending theo **(channel identity, sequence)**; sequence 12 của channel A không phải sequence 12 của channel B. Nếu có **global window**, tất cả channel chia sẻ một nguồn permits toàn cục, nhưng mỗi channel vẫn giữ mapping sequence riêng.

## 8. Java Client: ví dụ publisher có cửa sổ 128 confirms

Ví dụ này dành cho **vhost lab** và một publisher thread trên một channel, tập trung vào cách **lấy permit trước publish, trả permit theo ACK/NACK, xử lý multiple=true, và không coi timeout là NACK**. Nó dùng default exchange route vào một queue demo đã khai báo, đồng thời bật `mandatory=true` để theo dõi trường hợp không có queue đích.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ConfirmCallback;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class WindowedConfirmPublisher {

    static final class Pending {
        final String eventId;       // Ổn định qua các lần retry.
        final String attemptId;     // Khác nhau cho từng publish attempt.
        final long startedNanos = System.nanoTime();
        final AtomicBoolean returned = new AtomicBoolean(false);

        Pending(String eventId, String attemptId) {
            this.eventId = eventId;
            this.attemptId = attemptId;
        }
    }

    static void finishOne(
            long sequence, Pending attempt, boolean ack,
            ConcurrentNavigableMap<Long, Pending> pending,
            ConcurrentMap<String, Pending> byAttempt,
            Semaphore slots) {

        // Compare-and-remove: chỉ thread resolve đầu tiên được trả permit.
        if (!pending.remove(sequence, attempt)) {
            return;
        }
        byAttempt.remove(attempt.attemptId, attempt);
        slots.release();

        String result = !ack ? "NACKED"
                : attempt.returned.get() ? "UNROUTABLE"
                : "BROKER_CONFIRMED";
        long latencyMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - attempt.startedNanos);

        // Chỉ in kết quả synthetic trong lab.
        // Production: phát signal nhanh, worker riêng ghi outbox/metrics.
        System.out.printf("%s event=%s attempt=%s seq=%d latency=%dms%n",
                result, attempt.eventId, attempt.attemptId,
                sequence, latencyMs);
    }

    static void settle(
            long tag, boolean multiple, boolean ack,
            ConcurrentNavigableMap<Long, Pending> pending,
            ConcurrentMap<String, Pending> byAttempt,
            Semaphore slots) {

        if (multiple) {
            // Snapshot các entry pending <= delivery tag.
            for (Map.Entry<Long, Pending> e :
                    new ArrayList<>(pending.headMap(tag, true).entrySet())) {
                finishOne(e.getKey(), e.getValue(),
                        ack, pending, byAttempt, slots);
            }
        } else {
            Pending value = pending.get(tag);
            if (value != null) {
                finishOne(tag, value, ack, pending, byAttempt, slots);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        final int window = 128;
        Semaphore slots = new Semaphore(window);
        ConcurrentNavigableMap<Long, Pending> pending =
                new ConcurrentSkipListMap<>();
        ConcurrentMap<String, Pending> byAttempt =
                new ConcurrentHashMap<>();

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Production: xác thực/vhost/TLS và connection recovery đúng cách.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare("confirm.window.lab", true, false, false, null);
            channel.confirmSelect();

            ConfirmCallback onAck = (tag, multiple) ->
                    settle(tag, multiple, true, pending, byAttempt, slots);
            ConfirmCallback onNack = (tag, multiple) ->
                    settle(tag, multiple, false, pending, byAttempt, slots);
            channel.addConfirmListener(onAck, onNack);

            channel.addReturnListener((code, reason, exchange, key,
                                       properties, body) -> {
                String attemptId = properties.getCorrelationId();
                if (attemptId != null) {
                    Pending item = byAttempt.get(attemptId);
                    if (item != null) {
                        item.returned.set(true);
                    }
                }
                // Return không tự trả confirm permit.
            });

            for (int i = 1; i <= 500; i++) {
                // Nếu window đầy quá lâu: dừng nhận thêm event từ nguồn.
                if (!slots.tryAcquire(5, TimeUnit.SECONDS)) {
                    System.err.println("WINDOW_FULL: stop publishing");
                    break;
                }

                String eventId = "evt-window-" + i;
                String attemptId = eventId + ":attempt:1";
                Pending item = new Pending(eventId, attemptId);

                // Một thread duy nhất sử dụng channel để publish.
                long seq = channel.getNextPublishSeqNo();
                pending.put(seq, item); // Trước basicPublish để tránh race.
                byAttempt.put(attemptId, item);

                AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .correlationId(attemptId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();
                byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                        .getBytes(StandardCharsets.UTF_8);

                try {
                    channel.basicPublish(
                            "", "confirm.window.lab", true, props, body);
                } catch (Exception publishError) {
                    // Chưa chứng minh broker nhận hay chưa nhận publish.
                    // Không tự thả quota rồi tiếp tục trên channel lỗi.
                    System.err.println("PUBLISH_UNCERTAIN: stop this lane");
                    break;
                }
            }

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(20);
            while (!pending.isEmpty() && System.nanoTime() < deadline) {
                Thread.sleep(25);
            }
            if (!pending.isEmpty()) {
                System.err.printf("UNKNOWN outstanding=%d%n", pending.size());
                // Không tiếp tục publish trên lane này.
            }
        }

        // Tới đây channel/connection lab đã đóng; những pending chưa có
        // confirm quan sát được là UNKNOWN, không phải chắc chắn thất bại.
        for (Map.Entry<Long, Pending> e : new ArrayList<>(pending.entrySet())) {
            if (pending.remove(e.getKey(), e.getValue())) {
                byAttempt.remove(e.getValue().attemptId, e.getValue());
                slots.release();
                System.err.println("UNKNOWN event=" + e.getValue().eventId);
            }
        }
    }
}
```

### Giải thích vì sao ví dụ không giải phóng quota hai lần

Với mỗi `Pending`, chỉ một lệnh `pending.remove(sequence, sameObject)` trả về thành công. **Chỉ nhánh đó mới gọi `slots.release()`.** Nếu callback ACK đến sau NACK/cleanup khác đã giải quyết entry, lệnh remove thất bại và không trả permit thêm lần nữa. Trường hợp `multiple=true`, code duyệt mọi entry `seq ≤ tag` còn pending, thay vì chỉ loại entry bằng tag.

Điểm bổ sung quan trọng:

- `mandatory=true` và return listener cho biết message không route được. Return có thể đến **trước publisher confirm ACK**; callback không trả permit khi chỉ mới thấy return.
- `messageId=eventId` ổn định qua retry; `correlationId=attemptId` giúp tìm đúng attempt khi broker return.
- Java Client callbacks có thể chạy ngoài publishing thread; các map dùng cấu trúc concurrent. **Không publish lại ngay trong confirm callback** vì có thể gây deadlock hoặc làm nghẽn I/O dispatch. Xem [RabbitMQ Java Tutorial 7](https://www.rabbitmq.com/tutorials/tutorial-seven-java).
- Chỉ một thread gọi `getNextPublishSeqNo` và `basicPublish` trên channel; chia sẻ một `Channel` không được đồng bộ giữa nhiều publisher thread là nguy hiểm. Xem [Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide).
- `Thread.sleep` ở vòng chờ chỉ minh họa lab, **không phải scheduler production**.
- Khi có send exception hoặc confirm timeout, lane dừng; chỉ sau khi channel được đóng mới xử lý các entry còn pending thành UNKNOWN. Việc trả permits khi lane đã đóng là **dọn trạng thái phiên**, không phải bằng chứng message chưa tới broker.

**Giới hạn cố ý:** code demo không triển khai outbox transaction, auto reconnect, lease, backoff, byte budget, giám sát metrics production hay phân loại mọi exception chuyên biệt. Trong hệ thống thật, **những event UNKNOWN vẫn phải còn trong outbox để được retry**, còn ACK/NACK/return callback cần chuyển kết quả sang worker ghi DB nhanh, không thực hiện giao dịch nặng trên callback.

## 9. Vì sao không dùng wait-for-confirm trên từng message?

Có ba chiến lược thông dụng:

| Chiến lược | Cách gửi | Tốc độ/chi phí | Khả năng kiểm soát pending |
| --- | --- | --- | --- |
| **Sync từng message** | `basicPublish` rồi `waitForConfirmsOrDie` | Đơn giản nhưng nhiều lần chờ/round-trip | Gần như window 1 |
| **Sync theo batch** | Gửi `N` message, chờ cả batch | Tốt hơn, nhưng chặn ở ranh giới batch | Window theo batch, cần giữ event để retry |
| **Async confirms + bounded window** | Gửi khi có permit, xử lý callback ACK/NACK | Có thể đạt throughput cao khi thiết kế đúng | Kiểm soát số pending chính xác, cần concurrency logic |

RabbitMQ khuyến nghị sử dụng batch hoặc asynchronous publisher confirms khi cần hiệu năng, thay vì đợi xác nhận riêng sau từng publish. Xem [Publishers](https://www.rabbitmq.com/docs/publishers) và [Java Tutorial 7](https://www.rabbitmq.com/tutorials/tutorial-seven-java).

Một lợi ích của **cửa sổ trượt (sliding window)** so với batch:

```text
Batch N=5:
  Gửi 1,2,3,4,5
  Chờ tất cả xác nhận, dù 1,2,3 đã ACK nhanh.
  Sau khi đủ 5 confirm mới gửi batch kế tiếp.

Sliding window W=5:
  Gửi 1,2,3,4,5
  ACK 1,2,3 => lập tức có 3 slots.
  Gửi 6,7,8 trong khi 4,5 vẫn chờ.
```

Sliding window tận dụng tốt đường truyền nhưng đòi hỏi quản lý **sequence number + callback + concurrency** chính xác, nhất là khi confirm đến không theo thứ tự publish.

## 10. Spring AMQP: giới hạn outstanding bằng `CorrelationData`

Trong Spring AMQP, `RabbitTemplate` thường che giấu publisher sequence number bên dưới `CorrelationData` và các cơ chế correlated confirms. Ứng dụng có thể dùng một **Semaphore toàn producer** để giới hạn số publish đã gửi nhưng chưa có future confirm:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Đây là khung cấu hình Spring Boot. Cần bổ sung TLS/vhost/credentials, secret management và đánh giá connection factory phù hợp. `publisher-confirm-type=correlated` và `CorrelationData.getFuture()` dùng để nhận kết quả của từng lần gửi; `publisher-returns=true` cùng `mandatory=true` dùng để phát hiện unroutable. Xem [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html).

### Mẫu logic bounded futures

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class BoundedSpringPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final Semaphore permits = new Semaphore(256);
    private final AtomicBoolean accepting = new AtomicBoolean(true);

    public BoundedSpringPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public boolean trySend(String eventId, String attemptId, Message message)
            throws InterruptedException {

        if (!accepting.get() || !permits.tryAcquire(1, TimeUnit.SECONDS)) {
            // Không gọi RabbitTemplate.send: event vẫn nằm trong outbox.
            return false;
        }

        CorrelationData cd = new CorrelationData(attemptId);
        AtomicBoolean settled = new AtomicBoolean(false);

        cd.getFuture().whenComplete((confirm, failure) -> {
            if (!settled.compareAndSet(false, true)) {
                return; // Không release lần hai.
            }
            permits.release();
            if (failure != null) {
                System.err.println("UNKNOWN attempt=" + attemptId);
            } else if (cd.getReturned() != null) {
                System.err.println("UNROUTABLE attempt=" + attemptId);
            } else if (confirm != null && confirm.isAck()) {
                System.out.println("BROKER_CONFIRMED event=" + eventId);
            } else {
                System.err.println("NACKED attempt=" + attemptId);
            }
            // Production: phát kết quả vào luồng outbox updater.
            // Không chạy DB call blocking ngay ở callback.
        });

        try {
            rabbitTemplate.send(
                    "orders.events", "orders.created", message, cd);
            return true;
        } catch (AmqpException error) {
            // Kết quả có thể chưa rõ. Dừng lane cho đến khi phục hồi.
            accepting.set(false);
            if (settled.compareAndSet(false, true)) {
                permits.release();
                System.err.println("UNKNOWN attempt=" + attemptId);
            }
            return false;
        }
    }
}
```

**Đọc đúng giới hạn của ví dụ:**

1. `eventId` phải được đặt ổn định trong `messageId` ở phần code tạo `Message` bên ngoài ví dụ; `attemptId` khác qua mỗi lần gửi.
2. `getFuture().whenComplete(...)` chỉ hoàn tất khi Spring nhận/tạo kết quả confirm. **Future có thể chờ rất lâu nếu không có kết quả**, nên production cần watchdog.
3. `AtomicBoolean settled` chống nhánh callback và nhánh exception **trả cùng permit hai lần**.
4. Trong nhánh send exception, `accepting=false` để **không tiếp tục gửi trên lane đang lỗi**. Quản trị production cần reset/recover publisher connection/channel, đối soát outstanding và chỉ mở lại gate sau khi hoàn tất khôi phục; ví dụ không triển khai việc này.
5. Nếu chỉ timeout chờ trong một thread khác, **không tự gọi `permits.release()` khi future còn pending trên channel đang được sử dụng**. Như vậy sẽ phá giới hạn outstanding thực.
6. `CorrelationData.getReturned()` chỉ có ý nghĩa khi returns/mandatory/correlation được cấu hình, và message bị return có thể vẫn nhận publisher ACK. Thư viện/framework cần được kiểm thử theo phiên bản. Xem [CorrelationData API](https://docs.spring.io/spring-amqp/docs/3.2.0-M2/api/org/springframework/amqp/rabbit/connection/CorrelationData.html).
7. `System.out` chỉ dành cho lab. Cập nhật DB trực tiếp trong callback có thể làm nghẽn callback executor; production cần lưu trạng thái bền vững qua outbox worker/lease. Nếu kết quả callback chưa kịp lưu trước process crash, outbox retry vẫn cần **idempotency**.

### Không nhầm giới hạn channel pool với giới hạn confirms

Spring `CachingConnectionFactory` quản lý connection/channel reuse; giới hạn số channel ở pool **không đồng nghĩa** giới hạn tổng số published messages chưa confirm. Nếu cần hạn chế publishers, cần quota riêng hoặc một cơ chế kiểm soát submission tương đương. Với ứng dụng vừa publish vừa consume, Spring cũng đề cập việc tách publisher connection khi broker có resource blocking để giảm nguy cơ ảnh hưởng đường consumer. Xem [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html).

## 11. Window cố định hay điều chỉnh thích nghi?

**Fixed window** là điểm khởi đầu dễ hiểu và có tính xác định. Ví dụ `W=256` nghĩa là tại mọi thời điểm, tổng số publish chưa được giải quyết của producer không vượt 256. Khi workload ổn định, có thể dùng confirm latency và tỷ lệ window đầy để cân nhắc tăng hoặc giảm dần.

Một bộ điều khiển thích nghi (*adaptive window*) có thể dùng ý tưởng **AIMD — additive increase, multiplicative decrease**:

```text
W_min = 32
W_max = 2048
W_initial = 256
evaluation_period = 30 seconds

Mỗi kỳ đánh giá:
    nếu đang bị connection.blocked,
       hoặc broker có memory/disk alarm,
       hoặc confirm p95 tăng mạnh, timeout bất thường:
        W = max(W_min, floor(W * 0.7))
    ngược lại nếu latency ổn định,
       retry rate thấp,
       window thường xuyên đầy,
       và downstream còn đủ năng lực:
        W = min(W_max, W + 32)
    ngược lại:
        giữ W như cũ
```

Các hệ số và ngưỡng là **minh họa thuật toán**, không phải cấu hình RabbitMQ có sẵn hoặc giá trị nên sao chép vào production. Phải benchmark theo loại queue, workload, thông lượng broker và thời gian phản hồi nghiệp vụ.

### Vì sao phải giảm nhanh, tăng chậm?

- **Tăng chậm** tránh để hàng trăm publisher cùng mở rộng window sau khi một alarm vừa giải tỏa.
- **Giảm nhanh** tạo khoảng thở cho broker khi confirm latency tăng, đặc biệt ở queue cần ghi disk/replication.
- **Hysteresis** tránh window thay đổi liên tục khi latency dao động quanh ngưỡng.
- **Trần tuyệt đối** theo số publish và byte budget ngăn một lần tính toán sai gây OOM.
- **Chờ một chu kỳ quan sát** sau thay đổi để xem hiệu ứng trước khi tiếp tục tăng.

Nếu window đang có 600 pending mà controller giảm mục tiêu từ 600 xuống 300, **không thu hồi 300 permits của các message đã gửi**. Chỉ dừng cấp mới cho đến khi pending giảm xuống dưới 300. Dùng một cấu trúc **in-flight counter + dynamic limit** hoặc semaphore được quản lý cẩn thận, không giả định có thể thay max permits tùy ý mà không xuất hiện race condition.

### Không tối ưu theo latency trung bình đơn độc

Một queue quorum có thể có p50 confirm latency thấp nhưng p99 rất cao trong giai đoạn leader failover. Nếu chỉ nhìn average, controller có thể tăng window đúng lúc broker đang chịu áp lực. Nên kết hợp **p95/p99, số timeouts, pending age, blocked duration, queue backlog, downstream success rate** thay vì một biến đơn lẻ.

## 12. Window theo số lượng và rate limiter theo thời gian có thể dùng cùng nhau

Cửa sổ confirm kiểm soát **số việc chưa được giải quyết**. Nó không bảo đảm giới hạn tốc độ nếu broker ACK rất nhanh. Ví dụ:

```text
W = 100
Confirm latency bình quân = 10 ms
=> Về lý thuyết, cùng 100 suất có thể quay vòng rất nhanh,
   và rate có thể lớn hơn nhiều so với 100 msg/s.
```

Nếu downstream chỉ cho phép nhận 2.000 event/giây, hoặc tenant có quota, có thể bổ sung **token bucket**:

\[
\text{allowSend}
=\text{hasConfirmPermit}
\land \text{hasByteBudget}
\land \text{hasRateToken}
\]

| Bộ giới hạn | Đơn vị | Bảo vệ |
| --- | --- | --- |
| Confirm window | Outstanding attempts | Broker/network latency, pending state, bộ nhớ |
| Byte budget | Outstanding bytes | Payload lớn, RAM/buffers |
| Token bucket | Messages hoặc bytes mỗi giây | Rate quota, burst, downstream capacity |
| Outbox claim limit | Event được worker lấy từ DB | DB contention, số lease/in-flight |
| Consumer prefetch | Delivery chưa ACK | Consumer memory/concurrency |

Không nên giữ một event trong RAM chờ token bucket rất lâu nếu outbox đã có thể giữ nó bền vững. Khi quota hết, ngừng claim event mới hoặc đặt `next_attempt_at` cho lần thử phù hợp.

## 13. Công bằng giữa nhiều loại event và nhiều publisher

Giả sử producer phát cả:

- `orders.created`: business-critical, message nhỏ.
- `audit.raw`: nhiều event, ưu tiên thấp.
- `reports.generated`: payload lớn, confirm có thể chậm hơn.

Nếu dùng một global window và poll outbox theo FIFO thuần, một đợt audit có thể chiếm hết permits, khiến đơn hàng quan trọng không được gửi đúng hạn. Nhưng nếu mỗi nhóm có một window riêng mà không giới hạn tổng, số pending toàn cluster vẫn có thể quá lớn.

Một cấu hình tham khảo:

```text
global_max_outstanding = 500
global_max_bytes       = 128 MiB

per_class:
  critical_orders: max 250, reserved minimum capacity 100
  audit:           max 150
  reporting:       max 100

Scheduling:
  Weighted round-robin hoặc deficit round-robin
  Không giữ reserved capacity quá nhiều khi nhóm critical rỗng
```

Đây là **một bài toán scheduling của ứng dụng**, không phải thuộc tính sẵn có của `confirm.select`. Với nhiều instance publisher, nếu mỗi instance có window `W=500` và chạy 10 instance, giới hạn tổng **có thể lên tới 5.000 outstanding**. Cần tính ngân sách theo:

\[
W_{\mathrm{fleet}}\approx
\sum_{\mathrm{instances}}W_{\mathrm{instance}}
\]

Nếu cần hard cap toàn fleet, dùng coordinator/rate limiter phân tán hoặc phân bổ quota khi scale, thay vì tin vào một `Semaphore` local ở từng pod.

### Có nên có nhiều channel/connection?

Có thể dùng nhiều publisher channels để tăng tính song song hoặc cô lập các luồng công việc. Tuy nhiên:

- Mỗi channel có **publish sequence numbers riêng** và pending map riêng.
- Phải chia sẻ **global message/byte permits** nếu giới hạn ở cấp producer.
- Không mở một channel mới cho mỗi message; việc tạo channel cũng tốn tài nguyên.
- Không để nhiều publishing threads ghi đồng thời vào **cùng một Channel** nếu không có synchronization phù hợp.
- Với Spring, hiểu rõ pooling/caching và correlated confirms trước khi tinh chỉnh số connection.

Mở thêm channel không sửa được tình trạng disk đầy, queue quorum không có đa số thành viên hoặc binding sai. Nút nghẽn cần được đo tại nguồn.

## 14. Khi broker báo `connection.blocked` hoặc nội bộ `flow`

RabbitMQ có cơ chế giảm tốc những kết nối publish quá nhanh, và cơ chế chặn publishing connections khi memory/disk alarms xảy ra. Trong cluster, resource alarms có thể ảnh hưởng hoạt động publish của nhiều node theo cách RabbitMQ quy định. Với client hiện đại, một số trạng thái được gửi qua thông báo `connection.blocked` và `connection.unblocked`. Xem [Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms).

### Java Client: theo dõi blocked/unblocked

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean brokerBlocked = new AtomicBoolean(false);

connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) throws IOException {
        brokerBlocked.set(true);
        // Ghi metrics/cảnh báo; không log secret.
        System.err.println("Publisher connection blocked: " + reason);
    }

    @Override
    public void handleUnblocked() throws IOException {
        brokerBlocked.set(false);
        System.out.println("Publisher connection unblocked");
    }
});

// Trước khi xin permit và publish:
if (brokerBlocked.get()) {
    // Không claim thêm từ outbox; tránh gửi thêm ngay khi broker thiếu tài nguyên.
}
```

Đây là **đoạn tích hợp** dành cho một biến `Connection connection` đã được tạo, không phải chương trình chạy độc lập. Blocked callbacks là thông tin **bổ sung**; một lần callback chưa đến không chứng minh broker khỏe. Kể cả `brokerBlocked=false`, vẫn phải giới hạn outstanding và xử lý trường hợp `basicPublish` bị treo/lỗi I/O.

### Khi nào giữ publisher connection riêng?

Trong ứng dụng vừa publish vừa consume:

- Nếu broker chặn publishing connection, những thao tác khác trên **cùng connection** có thể bị ảnh hưởng.
- Consumer cần tiếp tục ACK và giải phóng backlog, trong khi publisher nên tạm dừng.
- Có thể cân nhắc **publisher và consumer connections riêng**, và tách publisher channel khỏi những channel quản trị quan trọng.

Spring AMQP có hướng dẫn về separate publisher connection factory để giảm nguy cơ deadlock khi producer và consumer chia một connection trong tình huống blocked. Việc tách connection **không** giải quyết mọi alarm nhưng giúp cô lập các loại lưu lượng. Xem [Spring Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html).

### Vì sao không đợi một connection bị blocked mãi?

Nếu broker thiếu disk, việc “tăng confirm timeout từ 5 giây lên 2 giờ” chỉ khiến publisher giữ nhiều request/threads lâu hơn; nó không tạo thêm đĩa. Chính sách phù hợp là:

1. Nhận biết resource alarm/blocked event.
2. Tạm dừng publisher lane và ngừng claim outbox event.
3. Giải phóng tài nguyên/chẩn đoán backlog, consumer lag hoặc disk.
4. Khi unblocked, mở lại từ từ với window thấp rồi tăng có kiểm soát.
5. Tiếp tục theo dõi ACK/NACK/return/UNKNOWN; không reset toàn bộ pending thành thành công.

Không chủ động làm đầy đĩa hay kích hoạt memory alarm trên broker production để kiểm thử chính sách này.

## 15. Confirm timeout, NACK, return và trạng thái UNKNOWN

Window không thay đổi **ý nghĩa** các kết quả publisher:

| Tín hiệu | State của publish attempt | Có trả permit không? | Xử lý event nguồn |
| --- | --- | --- | --- |
| Confirm ACK, không có return | `BROKER_CONFIRMED` | Có, đúng một lần | Có thể cập nhật outbox đã được broker xác nhận |
| Confirm ACK + `basic.return` | `UNROUTABLE` | Có, khi confirm đã giải quyết attempt | Sửa topology; không coi event đã vào queue |
| Confirm NACK | `NACKED` | Có, đúng một lần | Retry có backoff theo nguyên nhân |
| Hết thời gian **chờ permit** trước publish | `NOT_SENT` / `DEFERRED` | Không có permit để trả | Event vẫn READY trong outbox |
| Hết thời gian **chờ confirm** nhưng channel còn mở | `SUSPECTED_UNKNOWN` | **Không tự trả để tiếp tục lane** | Dừng lane, đối soát/reset có kiểm soát |
| Channel/connection bị đóng trước confirm | `UNKNOWN` | Có thể trả khi đóng và retire lane cũ | Retry với event ID cũ trên lane mới |
| Client crash trước khi ghi attempt bền vững | Có thể không biết đã gửi hay chưa | Window RAM mất theo process | Outbox còn event để retry |

**Đặc biệt:** `basic.return` không có nghĩa publisher NACK và không giải phóng quota nếu thiết kế lấy confirm ACK/NACK làm điều kiện hoàn tất. RabbitMQ có thể return một message unroutable rồi vẫn confirm ACK. Với message route tới một queue **khác** với queue mà nghiệp vụ kỳ vọng, mandatory có thể không return; vẫn cần kiểm thử binding/topology contract.

### State machine của publisher attempt

```mermaid
flowchart TD
    READY["Outbox READY"] --> LIMIT{"Confirm permit available?"}
    LIMIT -->|"No"| DEFER["DEFERRED: chưa gửi"]
    DEFER --> READY
    LIMIT -->|"Yes"| INFLIGHT["IN_FLIGHT: permit reserved"]
    INFLIGHT --> ACK["Confirm ACK"]
    INFLIGHT --> NACK["Confirm NACK"]
    INFLIGHT --> RET["basic.return"]
    RET --> ACK
    INFLIGHT --> LOST["Channel failed / confirm timeout"]
    LOST --> UNKNOWN["UNKNOWN: retire lane + retry policy"]
    ACK --> CHECK{"Had basic.return?"}
    CHECK -->|"No"| CONFIRM["BROKER_CONFIRMED"]
    CHECK -->|"Yes"| ROUTE["UNROUTABLE"]
    NACK --> RETRY["RETRY_WAIT"]
    UNKNOWN --> RETRY
    ROUTE --> FIX["Topology fix / action required"]
    RETRY --> READY
```

Sơ đồ thể hiện **hành vi thiết kế**, không phải AMQP tự sinh các state này. Khi callback tới trễ hoặc một attempt đã được replay, dùng **attempt ID/epoch của publisher lane** để ghi bằng chứng đúng hàng. Không dùng sequence number của channel đã đóng để cập nhật một attempt mới trên channel vừa mở.

## 16. Transactional outbox là nơi an toàn để đẩy backpressure về phía nguồn

Nếu upstream service tiếp tục tạo dữ liệu nhanh hơn publisher xử lý, những event không thể gửi ngay nên **nằm trong kho bền vững**, thay vì một queue trong RAM không giới hạn.

```text
Order API:
  BEGIN DB transaction
    save(order)
    save(outbox_event(eventId, payload, status=READY))
  COMMIT

Publisher worker:
  chọn một số event vừa với confirm permits và byte budget
  claim lease / lập attempt ID mới
  publish theo exchange + routingKey
  chờ ACK/NACK/RETURN/UNKNOWN qua callbacks
  cập nhật attempt/state trong outbox

Khi permits hết:
  ngừng claim READY events
  không xóa hoặc bỏ qua event nguồn

Khi process crash:
  lease hết hạn; recovery worker đối soát attempts chưa confirmed
  retry an toàn với cùng eventId
```

Một số lưu ý:

- **Số lease đang IN_FLIGHT nên được giới hạn phù hợp window.** Nếu poller claim 10.000 event nhưng chỉ có 128 permits, 9.872 event có thể hết lease khi chờ RAM mà chưa được gửi.
- **Retry storm** có thể lặp lại ngay khi window mở; dùng exponential backoff/jitter và tổng rate cap.
- **Không đánh dấu event đã gửi thành công chỉ vì permit được trả**: permit có thể được trả sau confirm NACK hoặc do lane đóng và attempt UNKNOWN.
- **Outbox write throughput** cũng là một giới hạn, nên đo `oldest event age` và pending rows. Không để retention xóa event đang cần replay.
- **Consumer idempotent** là bắt buộc vì retry sau UNKNOWN có thể tạo duplicate.

### Mối liên hệ với consumer acknowledgement

Producer chỉ biết broker đã xác nhận publish. Consumer có thể không ACK, được redeliver hoặc chuyển message qua DLX. Confirm window không thể thay thế consumer `basic.qos`, manual ACK, dead-letter policy và kiểm soát business transaction. Nếu hệ thống cần biết Billing xử lý xong, phải theo dõi **business completion riêng**.

## 17. Đo hiệu quả điều tiết bằng metrics

**Chỉ nhìn số confirms/giây không đủ để đánh giá backpressure.** Cần đo cả số đang chờ, thời gian chờ slot, tuổi event nguồn và tác động đến business SLA.

| Metric/SLI | Định nghĩa | Khi tăng cao cần kiểm tra |
| --- | --- | --- |
| `publisher_confirm_outstanding` | Số publish chưa có ACK/NACK theo scope window | Broker chậm, client callback kẹt, cấu hình window |
| `publisher_confirm_window_utilization` | Outstanding / W, từ 0 đến 1 | Window thường xuyên đầy có thể giới hạn throughput |
| `publisher_confirm_latency_seconds` p50/p95/p99 | Thời gian publish attempt → broker confirm | Disk batching, queue replication, network, failover |
| `publisher_confirm_window_wait_seconds` | Thời gian đợi permit trước publish | Source ingress vượt broker capacity |
| `publisher_confirm_nack_total` | Số publish attempts nhận NACK | Broker internal errors, điều kiện bất thường |
| `publisher_return_unroutable_total` | Số publish bị mandatory return | Routing key/binding/vhost |
| `publisher_unknown_attempts_total` | Attempt không có confirm chắc chắn trước lane close | Connection loss, timeout, recovery |
| `publisher_blocked_seconds_total` | Thời gian connection bị blocked | Disk/memory alarm |
| `publisher_pending_bytes` | Tổng byte của body/metadata pending | Kích thước message, nguy cơ OOM |
| `outbox_oldest_event_age_seconds` | Tuổi event READY/UNKNOWN/RETRY_WAIT lâu nhất | SLO nghiệp vụ bị vi phạm |
| `outbox_ready_events` | Event nguồn đã commit nhưng chưa được claim/sent | Publisher không đủ capacity |
| `consumer_processing_latency_seconds` | Thời gian xử lý delivery phía consumer | Downstream DB/API là nút nghẽn |

Ví dụ tên metrics chỉ là **quy ước ứng dụng minh họa**, không phải tất cả đều là metrics có sẵn của RabbitMQ. Broker có thể cung cấp trạng thái connection `flow`, `blocked`, tốc độ publish/confirm, queue depth và alarms qua Management/Prometheus. Xem [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring).

### Tránh đo sai khi `multiple=true`

Giả sử một callback:

```text
basic.ack(tag=900, multiple=true)
pending trước callback = {896, 897, 900, 901, 902}
pending sau callback = {901, 902}
```

Metrics phải tính **3 publish newly confirmed**, không phải **1 callback**, cũng không phải **900 publish**. Cách chính xác nhất là đếm **số entry được remove thành công** trong confirm resolver.

### Prometheus labels có cardinality an toàn

```text
Tốt:
  publisher_confirm_outstanding{service="orders",event_type="created"}
  publisher_confirm_latency_seconds{queue_class="quorum"}

Không tốt:
  publisher_confirm_outstanding{event_id="evt-7be918..."}
  publisher_confirm_latency_seconds{attempt_id="evt-7be918...:7"}
```

Mỗi event ID/attempt ID là một giá trị có độ biến thiên lớn, có thể gây cardinality bùng nổ và làm lộ dữ liệu nhạy cảm. Dùng **tracing/log/DB đối soát** có retention và phân quyền để tra từng event; metrics dùng tập label hữu hạn.

### Ba tình trạng có thể trông giống nhau

| Hiện tượng | Pending outstanding | Broker blocked/flow | Queue backlog | Chẩn đoán ưu tiên |
| --- | --- | --- | --- | --- |
| Window quá nhỏ, broker khỏe | Thường xuyên đạt W | Không | Có thể thấp hoặc tăng nhẹ | Tăng W có kiểm soát và đo p95/p99 |
| Broker disk/memory alarm | Tăng tới W rồi đứng | `blocked` hoặc alarms | Có thể tăng | Khắc phục tài nguyên; đừng tăng W |
| Consumer chậm, queue tích lũy | Publisher vẫn có thể nhận confirms | Có thể `flow` nếu queue/storage căng | Tăng | Điều tra consumer prefetch/ACK/DB |

**Publisher confirms chỉ phản ánh phần broker xử lý publish**, nên queue vẫn có thể tiếp tục tích lũy message khi consumer không theo kịp ngay cả lúc publisher ACK latency còn tốt.

## 18. Runbook khi window đầy hoặc confirms dừng tiến triển

1. **Xác minh actual outstanding:** pending map có giải quyết `multiple=true` đúng không? Có entry nào được ACK/NACK nhưng không được remove?
2. **Kiểm tra số publisher channels và window scope:** giới hạn chỉ trên một channel, một instance hay toàn fleet?
3. **Kiểm tra callback execution:** có I/O blocking, DB query, log đồng bộ hoặc publish lại ngay trong callback không?
4. **Kiểm tra network:** connection reset, TLS/heartbeat, channel shutdown và các publish chưa confirm có trạng thái UNKNOWN không?
5. **Kiểm tra broker:** connection state `flow`, `blocked`, memory/disk alarms, queue ingress, disk usage, quorum majority/leader.
6. **Kiểm tra topology và routing:** `basic.return`, `mandatory`, exchange/binding/vhost có đúng không? Route sai có thể làm giả số “success”.
7. **Kiểm tra source/outbox:** event có được giữ bền vững không; oldest pending age có tăng; có quá nhiều claim leases chờ slot?
8. **Điều chỉnh window dựa vào số liệu:** nếu broker khỏe, thử tăng W có giới hạn; nếu đang alarm, **giảm tốc/khắc phục bottleneck** chứ không tăng W.
9. **Xử lý timeout không phá invariant:** ngừng lane, đóng/reset channel theo chính sách, ghi pending UNKNOWN; không thả hàng trăm permit trên một channel vẫn tiếp tục publish.
10. **Khôi phục và đối soát:** retry cùng event ID, consumer idempotent, xác minh số event nguồn đã được broker xác nhận và business effect hoàn tất.

### Lệnh quan sát RabbitMQ

```bash
# Node/cluster và resource alarms:
rabbitmq-diagnostics status
rabbitmqctl cluster_status

# Kết nối publish đang flow/blocked hay bình thường:
rabbitmqctl list_connections name state channels

# Tình trạng queue và consumer (ví dụ vhost mặc định):
rabbitmqctl list_queues -p / name type messages_ready messages_unacknowledged consumers

# Kiểm tra exchange và bindings khi có return:
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key
```

Tên cột và lệnh khả dụng phụ thuộc RabbitMQ release và quyền vận hành. Có thể dùng Management UI, HTTP API hoặc `rabbitmq_prometheus` để kiểm tra các metrics broker, nhưng để biết **publisher window/outbox** có đầy không cần metrics của chính ứng dụng.

## 19. Ma trận lỗi: quota phải an toàn cả khi callback không đến

| Tình huống | Rủi ro | Hành động đúng |
| --- | --- | --- |
| `W=128`, publish thứ 129 chưa có permit | Vượt cap nếu vẫn gửi | Chờ hoặc defer event; chưa tăng pending |
| ACK(tag=100, multiple=true) | Trả thiếu hoặc thừa permits | Resolve đúng mọi seq còn pending ≤100 |
| NACK(tag=100, multiple=true) | Chỉ giải phóng entry tag=100, các entry trước bị kẹt | Resolve toàn bộ pending prefix, lưu NACK để retry |
| Return unroutable trước confirm | Trả permit sớm rồi ACK lại trả lần hai | Đánh dấu returned; chỉ settle khi confirm/lane close |
| Publisher channel closed trong lúc có 80 pending | Gắn nhầm seq sau reconnect, mất trạng thái | Retire lane, đánh UNKNOWN, reset mapping/window |
| Callback ACK đến trễ sau timeout | Release cùng permit lần hai | Compare-and-remove/atomic once, attempt ID/lane epoch |
| Worker đọc 10.000 outbox events khi W=128 | Lease hết hạn, RAM tăng, DB contention | Giới hạn claim batch và prefetch từ DB theo quota |
| Broker blocked do disk alarm | Timeout/retry nóng làm quá tải thêm | Dừng publisher, chẩn đoán disk, backoff |
| Spring `RabbitTemplate` gửi qua nhiều channels | Nhầm giới hạn channel với giới hạn publish | Shared semaphore per producer + correlated confirms |
| Producer gửi payload lớn | W nhỏ vẫn OOM | Byte budget + max message size |
| Nhiều pods mỗi pod có W=500 | Tổng fleet vượt ngân sách dự định | Phân chia quota/cap theo scale hoặc coordinator |
| Broker confirm nhanh nhưng consumer chậm | Producer tiếp tục làm queue tăng mãi | Giám sát backlog và có rate limiter/consumer capacity control |
| Publisher confirm ACK nhưng mandatory return | Coi event đã tới đúng queue | Phân loại unroutable và sửa binding |
| Process crash sau confirm nhưng trước outbox update | Event có thể được publish lại | Event ID ổn định + consumer idempotency |

Không thể dùng `Window permits` làm một hệ thống transaction phân tán. Nó chỉ là **cơ chế giới hạn số publish attempts đang chờ**. Tính toàn vẹn dữ liệu cần outbox và đối soát kết quả.

## 20. Bài thực hành có kiểm soát

### Lab A — Thử window cố định

1. Trên vhost lab, tạo `confirm.window.lab` và chạy `WindowedConfirmPublisher`.
2. Đặt `W=1`, `W=16`, `W=128` cho những lần chạy độc lập.
3. Đo publish/s, confirm latency, max pending, thời gian chờ permit.
4. Chứng minh tại mọi thời điểm `pending.size() ≤ W`.
5. Lặp lại với payload lớn hơn và so sánh memory, không chỉ throughput.

### Lab B — Unit test `multiple`

Thay callback thật bằng các chuỗi giả định:

```text
Window=6; pending initially {1,2,3,4,5,6}
ACK(4, false)  -> release 1
ACK(3, true)   -> release 3
NACK(6, true)  -> release 2
Expected: pending={} ; permits available=6

Then trigger ACK(6,true) again:
Expected: release 0; permits available remains 6
```

Với code sử dụng `Semaphore`, test phải xác minh **không có nhánh race nào trả permit vượt quá `W`**. Dùng concurrent unit tests/property-based tests để mô phỏng callback chéo, ACK/NACK đến riêng lẻ hoặc gộp, và lỗi shutdown.

### Lab C — Broker flow control với consumer chậm

1. Dùng queue durable trong môi trường cô lập; chạy một consumer xử lý chậm, manual ACK và prefetch nhỏ.
2. Tăng publish rate dần trong phạm vi an toàn, không ép node hết disk.
3. Quan sát queue backlog, broker connection `flow` nếu xuất hiện và publisher confirm latency.
4. So sánh ứng dụng có window với ứng dụng không giới hạn, giữ cùng payload/workload.
5. Giải thích tại sao window không bảo đảm queue không tích lũy nếu consumer không theo kịp.

### Lab D — Mất connection khi còn pending

1. Publish nhiều event synthetic với W=128.
2. Trên môi trường thử nghiệm, mô phỏng mất connection khi còn pending.
3. Dừng lane cũ và ghi những attempt chưa có confirm thành UNKNOWN.
4. Khôi phục connection/channel mới, retry qua outbox với **event ID không đổi, attempt ID mới**.
5. Consumer ghi unique event ID trong DB và kiểm tra chỉ một business effect cho mỗi event.

### Lab E — Spring AMQP correlated confirms

1. Bật `publisher-confirm-type=correlated`, `publisher-returns=true`, `mandatory=true`.
2. Tạo publisher có `Semaphore(16)` và `CorrelationData` với attempt ID riêng.
3. Gửi một routing key hợp lệ và một routing key không có binding.
4. Phân biệt BROKER_CONFIRMED, UNROUTABLE và kết quả thiếu confirm.
5. Thử làm chậm broker trong lab; xác minh publisher ngừng gửi khi đủ 16 pending, **không release quota chỉ vì một thread wait hết hạn**.

### Lab F — Đo Little's Law

Trong cùng một benchmark, đo:

```text
confirmed_rate_per_second = 1.500
average_confirm_latency  = 0.080 s
expected_average_pending = 1.500 * 0.080 = 120
```

So với `avg(publisher_confirm_outstanding)` thực tế. Giải thích sai số do burst, routing tới nhiều queue, disk batching, network, thời gian đo và các publish chưa hoàn tất trong cửa sổ quan sát.

### Lab G — Payload size và byte budget

Giữ `W=64`, gửi 64 message 1 KiB rồi 64 message 1 MiB trên môi trường riêng. Đo memory/buffers và confirm latency. Đề xuất thêm `maxOutstandingBytes`, và chứng minh window theo số lượng **không** tự giới hạn tổng byte pending.

### Lab H — Nhiều publisher instances

Chạy ba publisher instances, mỗi instance W=100. Đo max outstanding toàn fleet và đối chiếu với mục tiêu tổng 150. Thiết kế lại per-instance cap hoặc distributed budget, kiểm tra việc scale lên bốn instance vẫn giữ giới hạn tổng.

## 21. Câu hỏi tự kiểm tra

1. “Outstanding publisher confirms” được đếm từ thời điểm nào đến thời điểm nào?
2. Vì sao `basicPublish` trả về bình thường chưa đủ để giải phóng permit?
3. Publisher confirm ACK khác consumer ACK ra sao?
4. `W=100` có đồng nghĩa publisher chỉ gửi được 100 message mỗi giây không?
5. Khi broker ACK(tag=10, multiple=true), phải giải phóng bao nhiêu permit?
6. ACK(tag=10, multiple=false) có giải phóng các seq 1–9 không?
7. Nếu một seq đã ACK trước đó, NACK multiple tới tag lớn hơn có được đổi trạng thái seq đó không?
8. Vì sao return của message mandatory không được tự coi là confirm ACK?
9. Little's Law dùng throughput và latency trung bình để ước lượng điều gì? Nó có bảo đảm p99 không?
10. Tại sao cần byte budget bên cạnh window theo số lượng message?
11. `channel.basicQos(10)` có đặt cap số publisher confirms đang chờ không?
12. `state=flow` khác `connection.blocked` do memory/disk alarm thế nào?
13. Khi confirm timeout trên channel còn mở, vì sao thả permit rồi gửi tiếp có thể phá hard window?
14. Khi channel chết, tại sao pending phải thành UNKNOWN chứ không tự đánh dấu NACKED?
15. Vì sao callback publisher confirm không nên thực hiện giao dịch DB blocking hoặc publish lại trên chính channel?
16. Spring `CorrelationData` giúp liên kết ACK/NACK với attempt nào?
17. Có năm publisher pods, mỗi pod có W=200. Giới hạn toàn fleet có phải 200 không?
18. Nếu broker nhanh nhưng consumer chậm, window confirm có tự giải quyết backlog không?
19. Outbox đóng vai trò gì khi window đầy nhưng Order API vẫn phải commit đơn hàng?
20. Tại sao retry sau UNKNOWN cần event ID ổn định và consumer idempotent?

## 22. Tài liệu tham khảo chính thức

- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): trạng thái `flow` và cách broker làm chậm publishing connections.
- [RabbitMQ — Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked): `connection.blocked`/`unblocked` khi resource alarms.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): ngưỡng tài nguyên, chặn producers và tác động trong cluster.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): `confirm.select`, ACK/NACK, `multiple`, return, bền vững và latency.
- [RabbitMQ — Java Tutorial 7: Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java): async callbacks, `ConcurrentSkipListMap` và tránh publish trong callback.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): stream confirms, batch confirms, routing, recovery và các rủi ro.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel concurrency, blocked publishers, connection recovery.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, returns, `CorrelationData`.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): channel caching và separate publishing connections.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): Prometheus/Management và quan sát broker.

## 23. Ghi nhớ

**Điều tiết tốc độ gửi theo số confirms đang chờ là một cơ chế backpressure do publisher chủ động triển khai.** Mỗi publish attempt chiếm một permit trước khi `basic.publish`; permit chỉ được trả **một lần** sau khi nhận và xử lý đúng kết quả confirm, hoặc khi lane/channel đã được retire và các attempt chưa rõ kết quả được đánh dấu UNKNOWN. Cờ `multiple=true` yêu cầu giải quyết **mọi sequence còn pending nhỏ hơn hoặc bằng delivery tag trên cùng channel**, không phải chỉ một callback hay một message.

Window `W` giúp giới hạn số publish đang chờ và khiến producer tự giảm tốc khi broker chậm, nhưng **không** thay thế RabbitMQ internal flow control, `connection.blocked` do resource alarms, consumer prefetch, byte budget hoặc rate limit. Chọn W bằng phép đo confirm latency và throughput, kiểm tra tải thực tế trên classic/quorum queues, giới hạn payload và tránh blocking trong callback. Với công việc quan trọng, giữ event ở **transactional outbox**, retry có backoff cùng event ID ổn định và dùng **consumer idempotent** để hệ thống phục hồi được khi confirm bị mất, channel đóng hoặc broker failover — mà không cần đánh đổi tính toàn vẹn dữ liệu lấy tốc độ gửi.
