# Dừng publisher an toàn và chờ các lần gửi đang dở hoàn tất

Một publisher RabbitMQ thường chạy trong API server, worker, scheduled job hoặc dịch vụ phát sự kiện sau khi ghi dữ liệu. Khi ứng dụng được triển khai phiên bản mới, bị yêu cầu dừng, nhận tín hiệu `SIGTERM` hoặc gặp sự cố phải đóng kết nối, câu hỏi không chỉ là **“đã gọi `basicPublish()` chưa?”** mà còn là **“những message đã được nhận, đang chờ gửi và đang chờ broker xác nhận sẽ được xử lý ra sao?”**.

Nếu đóng AMQP connection quá sớm, ứng dụng có thể mất message còn trong bộ đệm nội bộ hoặc không biết những message đang chờ **publisher confirm** đã được broker chấp nhận chưa. Ngược lại, chờ vô hạn khiến shutdown vượt thời hạn orchestration, hệ điều hành buộc kết thúc tiến trình và trạng thái gửi càng khó kiểm soát.

Bài thuộc chương **Gửi thông điệp** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, trong bối cảnh xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, publisher confirms, consumer acknowledgements, retry/dead-letter, giới hạn tải, bảo mật và cluster RabbitMQ. Trọng tâm là **graceful shutdown của publisher**: dừng nhận việc mới, gửi hết phần việc đã được chấp nhận, chờ kết quả của những publish đang dở, xử lý quá hạn và đóng tài nguyên theo thứ tự.

> **Nguyên tắc cốt lõi:** graceful shutdown chỉ đạt mục tiêu khi ứng dụng có **ranh giới nhận việc**, **theo dõi message chưa có kết quả**, **thời hạn drain** và **cách khôi phục trường hợp chưa rõ trạng thái**. Publisher confirms cải thiện độ tin cậy nhưng **không tự tạo exactly-once** và không thay thế một nguồn lưu công việc bền vững nếu nghiệp vụ không được phép mất message.

## 1. Vì sao `basicPublish()` trả về chưa đủ để đóng connection?

Với AMQP 0-9-1, publisher gửi message tới **exchange** kèm **routing key**, sau đó RabbitMQ tìm các queue đích thông qua binding. `Channel.basicPublish(...)` trong Java client chủ yếu thực hiện việc gửi frame qua client/channel; việc method hoàn tất **không đồng nghĩa** broker đã nhận, định tuyến và lưu message theo yêu cầu độ bền.

Các mốc cần phân biệt:

| Mốc | Điều đã biết | Điều **chưa** thể kết luận |
| --- | --- | --- |
| API nhận yêu cầu và ghi nhận vào bộ đệm ứng dụng | Công việc đang nằm ở publisher | Message đã được gửi tới broker |
| `basicPublish()` trả về bình thường | Client đã thực hiện thao tác gửi mà không báo lỗi tức thời | Broker chắc chắn chấp nhận message |
| Nhận **publisher confirm ACK** | Broker xác nhận publish theo cơ chế confirm và queue đích liên quan | Consumer đã xử lý nghiệp vụ |
| Nhận **publisher confirm NACK** | Broker không thể xác nhận publish thành công | Mọi hiệu ứng khác đều được rollback ở tất cả hệ thống |
| Nhận **`basic.return`** với `mandatory=true` | Message không được route tới queue theo ngữ nghĩa return/alternate exchange | Tự động có queue lưu dự phòng |
| Consumer gửi **`basic.ack`** | Một delivery đã được consumer xác nhận theo chính sách ứng dụng | Publisher có thể dùng nó thay publisher confirm |

Đặc biệt, publisher confirm có thể ACK **một message không được route tới queue nào**: khi `mandatory=false`, message unroutable có thể bị loại; với `mandatory=true`, broker có thể gửi `basic.return` **trước** confirm ACK. Vì vậy, yêu cầu “gửi thành công tới queue mong muốn” phải xét **cả routing và confirm**, không chỉ ACK.

### Tình huống ngừng ứng dụng giữa chừng

```mermaid
sequenceDiagram
    participant API as HTTP API / Job Scheduler
    participant Pub as Publisher Java/Spring
    participant MQ as RabbitMQ
    participant Q as Queue
    API->>Pub: Tạo message A
    Pub->>MQ: basic.publish(A)
    API->>Pub: Tạo message B
    Note over Pub: B đang ở bộ đệm chưa gửi
    MQ->>Q: Route A
    Note over Pub: Nhận SIGTERM
    Pub-->>API: Ngừng nhận việc mới
    Pub->>MQ: basic.publish(B)
    MQ-->>Pub: Publisher confirm A
    MQ-->>Pub: Publisher confirm B
    Pub->>MQ: Đóng channel, connection
    Note over Pub: Kết thúc tiến trình
```

Thứ tự đúng là **ngừng đầu vào → hoàn tất gửi → đợi xác nhận → đóng connection**. Nếu đóng connection ngay khi nhận `SIGTERM`, B có thể chưa được gửi, còn kết quả của A có thể không rõ nếu confirm chưa tới publisher.

## 2. Định nghĩa “đang dở” và trạng thái phải theo dõi

Một publisher hiện đại thường có nhiều tầng bất đồng bộ: request thread, event/outbox relay, bộ đệm trong RAM, luồng thực hiện publish, TCP buffer và queue ở broker. Khi shutdown, không thể chỉ gọi `Thread.sleep(...)` hoặc chờ `queue.isEmpty()` rồi tuyên bố đã hoàn tất.

Gợi ý state machine cho **một đơn vị công việc**:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED: Đã nhận yêu cầu
    ACCEPTED --> QUEUED: Lưu vào bộ đệm/outbox
    QUEUED --> SENDING: Chọn gửi lên RabbitMQ
    SENDING --> PENDING_CONFIRM: Đã gọi basicPublish
    PENDING_CONFIRM --> CONFIRMED: Publisher ACK, routing đạt hợp đồng
    PENDING_CONFIRM --> REJECTED: Publisher NACK / returned / lỗi biết chắc
    PENDING_CONFIRM --> UNKNOWN: Timeout / connection mất / tiến trình dừng
    REJECTED --> RETRY_SCHEDULED: Chính sách retry
    UNKNOWN --> RECONCILE: Đối soát, retry idempotent
    CONFIRMED --> [*]
```

Sơ đồ diễn giải trạng thái ứng dụng, **không phải** các trạng thái AMQP RabbitMQ tự lưu. Riêng `PENDING_CONFIRM` có thể tồn tại trước khi frame thực sự rời khỏi client; nếu connection bị cắt, việc message đã đến broker hay chưa đôi khi **không thể biết chỉ từ phía publisher**.

Để dừng an toàn, cần trả lời:

1. **Admission:** còn request mới nào được phép trở thành một công việc cần gửi không?
2. **Pending nội bộ:** còn bao nhiêu message đã chấp nhận nhưng chưa gọi publish?
3. **In-flight:** còn bao nhiêu publish đã gửi mà chưa có confirm/return hoặc kết quả cuối cùng?
4. **Failure/unknown:** các item gặp lỗi hoặc quá hạn đã được ghi vào nơi nào để retry/đối soát?
5. **Deadline:** bao lâu nữa orchestrator có thể buộc giết process?

**Queue rỗng không đồng nghĩa đã nhận đủ confirms**. Tương tự, **không còn pending confirm không đồng nghĩa bộ đệm ứng dụng đã được gửi hết**. Phải kiểm tra đồng thời các lớp liên quan.

## 3. Quy trình graceful shutdown theo thứ tự

```mermaid
flowchart TD
    A[Nhận yêu cầu dừng / SIGTERM] --> B[Đổi trạng thái publisher sang DRAINING]
    B --> C[Ngừng chấp nhận publish mới]
    C --> D[Ngừng tạo thêm job, bảo toàn yêu cầu đã nhận]
    D --> E[Drain bộ đệm outbound có giới hạn]
    E --> F[Chờ tất cả publisher confirms liên quan]
    F --> G{Có NACK, return hoặc timeout?}
    G -->|Có| H[Lưu lỗi/chưa rõ kết quả để retry hoặc đối soát]
    G -->|Không| I[Đánh dấu hoàn tất phần gửi của phiên]
    H --> J[Đóng channel và connection có kiểm soát]
    I --> J
    J --> K[Đóng nguồn lực, kết thúc tiến trình]
```

### Bước 1 — Chặn công việc gửi mới

Đổi publisher thành trạng thái `DRAINING`. Từ thời điểm đó, mọi đường gọi publish phải:

- **Từ chối yêu cầu mới** với thông báo thích hợp, ví dụ HTTP `503` hoặc ngừng lấy thêm job từ scheduler; hoặc
- **Ghi yêu cầu vào nơi lưu bền vững** (outbox/DB) để phiên khác tiếp tục gửi, rồi chỉ xác nhận API theo hợp đồng sau khi ghi thành công.

Không chỉ đặt biến `stopping=true` bên ngoài và hy vọng mọi luồng cùng nhìn thấy ngay. Nếu một luồng kiểm tra biến rồi **đưa message vào buffer sau khi luồng shutdown đã đếm xong**, công việc có thể bị bỏ sót. Admission và thao tác enqueue cần một **ranh giới đồng bộ rõ ràng** (lock, closed queue contract, coordinator hoặc transaction/outbox).

### Bước 2 — Drain bộ đệm outbound

Worker publish tiếp tục lấy những message đã được chấp nhận từ bộ đệm **có dung lượng giới hạn** và gửi lên RabbitMQ. Nên dùng một hoặc một số channel được quản lý đúng vòng đời; RabbitMQ Java client `Channel` **không nên chia sẻ tùy tiện giữa các luồng** vì có thể làm sai thứ tự frame/confirm.

Nếu buffer là RAM, việc drain không thành công trước deadline có thể khiến dữ liệu mất. Khi công việc quan trọng, nguồn sự thật nên là **bảng outbox, job store hoặc cơ chế lưu bền vững khác**, thay vì chỉ một `BlockingQueue` trong heap.

### Bước 3 — Chờ publisher confirms

Sau khi không còn message được đưa thêm vào channel, đợi ACK/NACK cho tất cả publish **đã đăng ký cần theo dõi**. Dùng deadline **hữu hạn**, có metric số outstanding và biết chính xác item nào chưa được xác nhận.

- ACK: đánh dấu publish được xác nhận **theo bảo đảm của broker**.
- NACK hoặc return: xử lý theo hợp đồng routing/độ tin cậy.
- Timeout, channel/connection mất: ghi nhận **kết quả chưa xác định**, không tự đánh dấu “chắc chắn thất bại”.

Khi còn message mới đang tiếp tục publish trên cùng channel, một lời gọi chờ confirms tại thời điểm bất kỳ có thể **không đại diện cho toàn bộ lượng công việc đã nhận sau đó**. Đóng cửa admission và điều phối worker phải hoàn tất trước khi coi kết quả chờ là một rào chắn cuối phiên.

### Bước 4 — Đóng theo thứ tự và đúng deadline

Chỉ sau khi đã quyết định kết quả cho các item liên quan mới đóng **publisher channel → physical connection → ứng dụng** (hoặc để framework quản lý đúng vòng đời). Nếu deadline vượt quá, cần có phương án **ngừng có kiểm soát và khôi phục từ nguồn bền vững**, không chờ vô hạn.

Đừng đóng connection khi luồng publish vẫn đang sử dụng channel; cũng không nên dùng `connection.abort()` như bước đầu tiên của graceful shutdown. Abort/cắt socket là hành động **bất đắc dĩ** khi đã hết khả năng drain hoặc cần khôi phục nhanh, với hậu quả có thể có publish kết quả chưa rõ.

## 4. Publisher confirms: “đợi hết” nghĩa là gì?

Ở AMQP 0-9-1, publisher bật confirm mode trên **channel** bằng `confirmSelect()`. Mỗi lần publish trên channel có **sequence number** do client theo dõi; broker có thể gửi ACK/NACK cho một sequence hoặc **nhiều sequence** với cờ `multiple`.

### 4.1. Ba phương án theo dõi confirms

| Phương án | Cách hoạt động | Ưu điểm | Nhược điểm |
| --- | --- | --- | --- |
| `waitForConfirmsOrDie(timeout)` | Chờ confirm của các publish đã được phát trên channel theo phạm vi lệnh chờ | Đơn giản với publisher **một luồng**, batch hữu hạn | Chặn luồng; không tự cung cấp trạng thái bền vững cho từng event |
| Confirm listener + map sequence | Lưu `sequenceNo → eventId`, xóa theo ACK/NACK (xét cả `multiple`) | Hiệu quả với nhiều message in-flight | Cần giới hạn map, xử lý race, timeout, callback và reconnect |
| Spring AMQP `CorrelationData` future/callback | Theo dõi kết quả theo ID message ở `RabbitTemplate` | Phù hợp với framework và luồng bất đồng bộ | Phải quản lý tập future còn mở và quan hệ với returns/đóng context |

### 4.2. Chờ confirm không thay thế kiểm tra routing

Ví dụ:

```text
Publisher gửi order.paid
      |
      +-- Exchange tồn tại, nhưng không có binding phù hợp
      |      |
      |      +-- mandatory=false: có thể bị loại bỏ và vẫn ACK
      |      +-- mandatory=true: broker có thể basic.return trước ACK
      |
      +-- Exchange route tới queue phù hợp
             |
             +-- Publisher confirm ACK khi broker chấp nhận theo semantics
             +-- Consumer ACK là một sự kiện khác, xảy ra sau đó
```

**Lưu ý:** `mandatory=true` phát hiện message không được route tới **bất kỳ queue nào** khi áp dụng ngữ nghĩa tương ứng. Nó **không chứng minh rằng tất cả queue mong đợi** đã được bind. Cần kiểm định topology và luồng tiêu thụ riêng.

### 4.3. Chờ lâu và kết quả chưa xác định

Publisher gửi message `evt-42`, connection đứt trước khi confirm đến. Hai lịch sử đều có thể tạo cùng triệu chứng:

- Broker **chưa nhận** message: không có bản sao nào trong queue.
- Broker **đã nhận và lưu** message, nhưng confirm chưa tới client: queue đã có message.

Do đó, **confirm timeout ≠ message chưa được gửi**. Retry sau timeout có thể sinh message trùng. Với nghiệp vụ quan trọng, dùng `eventId` ổn định, **idempotent consumer**, transactional outbox và đối soát trạng thái để đạt độ tin cậy thực tế.

## 5. Ví dụ Java client: publisher một luồng với bộ đệm có giới hạn

Ví dụ dưới đây cho thấy cách kết hợp **admission gate**, buffer có giới hạn, một luồng dùng channel, publisher confirms và lệnh dừng có deadline. Để mã tập trung vào lifecycle, nó **không** triển khai outbox hoặc persistence cho bộ đệm RAM; ở hệ thống quan trọng, cần thêm nguồn dữ liệu bền vững để khôi phục message không rõ trạng thái.

### 5.1. Phương pháp thiết kế

Một đối tượng `DrainingPublisher` giữ:

- `ArrayBlockingQueue`: chỉ nhận một số lượng công việc nhất định.
- `gate`: khóa bảo vệ **cùng lúc** thao tác kiểm tra `accepting` và `queue.offer(...)`.
- `Thread sender`: **luồng duy nhất** gọi `basicPublish` trên channel.
- `channel.confirmSelect()`: bật publisher confirms trước khi publish.
- `waitForConfirmsOrDie(...)`: đợi toàn bộ batch đã gửi trước khi kết thúc luồng.
- `stopGracefully(deadline)`: dừng intake, chờ sender, sau đó đóng tài nguyên hoặc xử lý timeout.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

public final class DrainingPublisher {
    public record Event(String eventId, byte[] payload) {}
    public enum StopStatus { CONFIRMED, NEEDS_RECONCILIATION, TIMED_OUT }

    private final Object gate = new Object();
    private final BlockingQueue<Event> buffer = new ArrayBlockingQueue<>(500);
    private final Set<String> returnedIds = ConcurrentHashMap.newKeySet();
    private final Connection connection;
    private final Channel channel;
    private final Thread sender;

    private volatile boolean accepting = true;
    private volatile Throwable sendFailure;

    public DrainingPublisher(ConnectionFactory factory) throws Exception {
        connection = factory.newConnection("orders-api/publisher");
        channel = connection.createChannel();
        channel.confirmSelect();

        // Message hoàn toàn unroutable có thể được trả về trước confirm ACK.
        channel.addReturnListener(
                (code, reason, exchange, routingKey, properties, body) -> {
                    returnedIds.add(properties.getMessageId());
                });

        sender = new Thread(this::sendLoop, "rabbit-publisher-sender");
        sender.start();
    }

    // false: hệ thống đang dừng hoặc buffer đã đầy.
    public boolean tryPublish(Event event) {
        synchronized (gate) {
            return accepting && buffer.offer(event);
        }
    }

    private void sendLoop() {
        try {
            while (true) {
                Event event = buffer.poll(100, TimeUnit.MILLISECONDS);
                if (event != null) {
                    AMQP.BasicProperties properties =
                            new AMQP.BasicProperties.Builder()
                                    .messageId(event.eventId())
                                    .deliveryMode(2) // persistent
                                    .build();
                    channel.basicPublish(
                            "orders.events",
                            "order.created",
                            true, // mandatory
                            properties,
                            event.payload());
                } else if (!accepting && buffer.isEmpty()) {
                    break;
                }
            }
            // Không có luồng khác publish vào channel này.
            channel.waitForConfirmsOrDie(15_000);
        } catch (Exception failure) {
            sendFailure = failure;
        }
    }

    public StopStatus stopGracefully(Duration deadline)
            throws InterruptedException {
        if (deadline.isNegative() || deadline.isZero()) {
            throw new IllegalArgumentException("Deadline must be positive");
        }
        // Khóa này ngăn race giữa enqueue và quyết định dừng intake.
        synchronized (gate) {
            accepting = false;
        }

        try {
            // join(0) của Java nghĩa là đợi vô hạn, nên phải tránh!
            sender.join(Math.max(1, deadline.toMillis()));
        } catch (InterruptedException interrupted) {
            connection.abort();
            sender.interrupt();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
        if (sender.isAlive()) {
            // Deadline đã hết: không còn bảo đảm trạng thái các publish.
            connection.abort();
            sender.interrupt();
            return StopStatus.TIMED_OUT;
        }

        StopStatus status = sendFailure == null && returnedIds.isEmpty()
                ? StopStatus.CONFIRMED
                : StopStatus.NEEDS_RECONCILIATION;
        // Chỉ đóng sau khi sender đã ngừng dùng channel.
        try {
            channel.close();
        } catch (Exception closingFailure) {
            // Dù confirms đã nhận, vẫn ghi log/metric việc đóng bị lỗi.
            System.err.println("RabbitMQ channel close: " + closingFailure);
        }
        try {
            connection.close();
        } catch (Exception closingFailure) {
            System.err.println("RabbitMQ connection close: " + closingFailure);
            connection.abort();
        }
        return status;
    }
}
```

Ví dụ cách dùng (giả định topology đã được tạo và có quyền publish):

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setUsername(System.getenv("RABBITMQ_USER"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

DrainingPublisher publisher = new DrainingPublisher(factory);
boolean accepted = publisher.tryPublish(
        new DrainingPublisher.Event(
                "evt-100",
                "{\"eventId\":\"evt-100\"}".getBytes(
                        java.nio.charset.StandardCharsets.UTF_8)));

if (!accepted) {
    // Không trả "đã nhận việc" nếu chưa lưu bền vững ở nơi khác.
    throw new IllegalStateException("Publisher draining or buffer full");
}

// Ví dụ: được gọi từ bước điều phối dừng ứng dụng, không phải mỗi request.
DrainingPublisher.StopStatus status =
        publisher.stopGracefully(Duration.ofSeconds(20));
System.out.println("Publisher shutdown result: " + status);
```

### 5.2. Đọc đúng các giới hạn của ví dụ

**Mẫu trên chứng minh thứ tự shutdown, không phải một publisher production hoàn chỉnh.**

1. **Buffer RAM không bền vững:** JVM crash hoặc `SIGKILL` làm mất những item chưa được persist; trả về `tryPublish() == true` chưa đủ để cam kết “công việc đã được giữ chắc chắn”. Nếu hợp đồng API cần cam kết ấy, lưu outbox/job vào DB trước khi trả success.
2. **Batch confirm, chưa đối soát từng event:** `waitForConfirmsOrDie` báo thành công hoặc lỗi cho batch trên channel; khi lỗi/timeout, cần biết từng `eventId` còn pending từ một nguồn bền vững. Một `Set` return trong heap không đủ để khôi phục sau restart.
3. **Return không đồng nghĩa NACK:** `mandatory=true` và callback trả về là tình huống routing không phù hợp; ACK có thể vẫn xuất hiện. Ví dụ đánh dấu toàn bộ phiên `NEEDS_RECONCILIATION` nếu có return, thay vì khẳng định từng item đều thành công.
4. **Deadline phải bao trùm nhiều giai đoạn:** `join` trong ví dụ giới hạn luồng sender; đóng channel/connection sau đó có thể còn tốn thời gian. Hệ thống thật nên dành ngân sách thời gian cho từng bước và theo dõi deadline tổng.
5. **Channel thuộc một luồng:** chỉ `sender` gọi publish và wait-for-confirms, tránh hai request thread publish đồng thời lên cùng channel. Listener phản hồi chạy trong cơ chế callback của client, chỉ cập nhật tập ID an toàn luồng.
6. **Khi force-abort:** `connection.abort()` ở nhánh timeout không phải graceful close. Những message chưa confirm có thể đã được broker tiếp nhận; ứng dụng phải đối soát và retry idempotent.
7. **Khả năng kết nối:** cần xử lý lỗi khởi tạo connection, reconnect/automatic recovery, telemetry, timeout mạng và tình huống API callback không đến. Các lỗi này không được suy ra chỉ từ trạng thái buffer.

Nếu dùng **nhiều publishing channel**, cần theo dõi outstanding confirms và rào chắn drain **trên từng channel**; một lệnh `waitForConfirmsOrDie()` trên channel A không chứng minh channel B đã xong.

## 6. Theo dõi từng publish bất đồng bộ bằng sequence number

Trong publisher throughput cao, chờ đồng bộ một batch có thể kém hiệu quả. Một mô hình phổ biến là giữ map `sequenceNo → eventId` cho tất cả publish chưa xác nhận, rồi xử lý callback khi broker gửi ACK/NACK.

Ví dụ khung ý tưởng với RabbitMQ Java client:

```java
import com.rabbitmq.client.Channel;
import java.util.NavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

NavigableMap<Long, String> outstanding =
        new ConcurrentSkipListMap<>();
channel.confirmSelect();

channel.addConfirmListener(
        (deliveryTag, multiple) -> {
            if (multiple) {
                // ACK toàn bộ sequence <= deliveryTag đã outstanding.
                outstanding.headMap(deliveryTag, true).clear();
            } else {
                outstanding.remove(deliveryTag);
            }
        },
        (deliveryTag, multiple) -> {
            // Trước khi xóa, đưa các event bị NACK vào hệ thống retry/alert.
            if (multiple) {
                var failed = new java.util.ArrayList<>(
                        outstanding.headMap(deliveryTag, true).values());
                recordPublishFailures(failed);
                outstanding.headMap(deliveryTag, true).clear();
            } else {
                String eventId = outstanding.remove(deliveryTag);
                recordPublishFailure(eventId);
            }
        });

// Phải chạy đoạn lấy seq + ghi map + publish trên luồng độc quyền channel:
long sequence = channel.getNextPublishSeqNo();
outstanding.put(sequence, eventId);
channel.basicPublish(exchange, routingKey, true, properties, body);
```

`recordPublishFailure(...)` và `recordPublishFailures(...)` trong đoạn khung là **các hàm nghiệp vụ cần tự cài đặt**; đây không phải chương trình chạy độc lập. Khi xây dựng sản phẩm thật:

- Không làm I/O nặng hay gọi DB đồng bộ trong callback confirm: enqueue công việc hoàn tất/đối soát vào executor được quản lý.
- **Không tự giả định `headMap().clear()` là transaction giữa memory map và DB.** Khi crash ở giữa callback và cập nhật outbox, hệ thống vẫn cần reconcile/retry.
- Phải kiểm soát race giữa luồng publish, callback và thời điểm đóng map; xác định đúng sequence thuộc **một channel/session**.
- Cần giới hạn số message **in-flight**, chặn admission hoặc backpressure khi map chạm ngưỡng.
- Khi connection/channel reconnect, sequence numbers và thế hệ channel thay đổi; không đem sequence của channel cũ gán cho một message trên channel mới. Dùng `eventId` bền vững để đối soát qua các phiên.
- Nếu `basicPublish` ném lỗi hoặc timeout, **không đơn giản xóa event khỏi nguồn lưu bền vững và coi là chưa gửi**; có thể đã tồn tại trạng thái không rõ.

Một bước graceful shutdown cho mô hình này: **dừng người phát mới → để publish loop hoàn tất → đợi map outstanding trở về rỗng hoặc deadline → persist mọi item chưa quyết định → đóng channel/connection**. Không dùng `outstanding.isEmpty()` đơn lẻ nếu vẫn có luồng khác có thể publish thêm.

## 7. Spring AMQP: `RabbitTemplate`, confirms và lifecycle

Trong Spring Boot, `RabbitTemplate` thường publish qua `CachingConnectionFactory`. Channel có thể được cache và tái sử dụng. Vì vậy, đóng `ApplicationContext` hay gọi `CachingConnectionFactory.destroy()` **trước** khi chờ các confirms liên quan có thể khiến ứng dụng không còn cơ hội nhận kết quả đã gửi.

### 7.1. Bật publisher confirms và returns

Với Spring Boot/Spring AMQP hỗ trợ cấu hình này, ví dụ:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5672,rabbit-b.internal:5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Các tham số trên cần được xác nhận với **phiên bản thư viện và cách tạo ConnectionFactory** của dự án. Nếu ứng dụng tự tạo nhiều `CachingConnectionFactory`, không nên mặc định rằng mọi thuộc tính auto-configuration sẽ được tự áp dụng lên từng factory. `mandatory` và returns phát hiện unroutable; confirms xác nhận publish; chúng giải quyết hai yêu cầu khác nhau.

### 7.2. Lưu `CorrelationData` khi publish

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;

@Service
public class ConfirmTrackingPublisher {
    private final RabbitTemplate template;
    private final ConcurrentHashMap<String,
            CompletableFuture<CorrelationData.Confirm>> inFlight =
            new ConcurrentHashMap<>();

    public ConfirmTrackingPublisher(RabbitTemplate template) {
        this.template = template;
    }

    // Chỉ gọi sau khi lớp admission đã xác nhận hệ thống còn nhận việc.
    public void send(String eventId, Object event) {
        CorrelationData correlation = new CorrelationData(eventId);
        inFlight.put(eventId, correlation.getFuture());

        try {
            template.convertAndSend(
                    "orders.events",
                    "order.created",
                    event,
                    correlation);
        } catch (RuntimeException error) {
            // Ghi outcome chưa rõ vào outbox/job store trước khi xử lý tiếp.
            inFlight.remove(eventId);
            throw error;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            try {
                if (error != null || confirm == null || !confirm.isAck()
                        || correlation.getReturned() != null) {
                    recordForReconciliation(eventId, error);
                } else {
                    markConfirmed(eventId);
                }
            } finally {
                inFlight.remove(eventId, correlation.getFuture());
            }
        });
    }

    private void markConfirmed(String eventId) {
        // Cần cài đặt cập nhật outbox/job store bền vững.
    }

    private void recordForReconciliation(String eventId, Throwable error) {
        // Cần cài đặt retry/alert và xử lý kết quả chưa xác định.
    }
}
```

Mã minh họa phần **tracking** bằng `CorrelationData` theo Spring AMQP hỗ trợ `getFuture()` và `getReturned()`. Để trở thành publisher production, phải bổ sung:

- **Admission gate** dùng chung với coordinator shutdown, tránh enqueue sau khi chụp tập future đang chờ.
- **Bảo đảm không trùng `eventId`** đang in-flight; nếu put đè cùng ID sẽ làm mất handle của publish trước đó.
- **Persist trạng thái trước khi trả thành công**, tránh callback ghi DB thất bại mà hệ thống vẫn coi message hoàn tất.
- **Timeout cho từng future**, xử lý future lỗi và lưu kết quả chưa rõ.
- **Giới hạn in-flight** và tài nguyên callback; không tạo map hoặc executor vô hạn.
- **Message converter và schema** được quản lý: một object Java không tự đồng nghĩa có JSON contract đúng nếu chưa cấu hình converter.

**Đặc biệt:** `inFlight.remove()` nghĩa là không còn theo dõi trong RAM, **không phải** chứng cứ outbox đã được đánh dấu confirmed thành công. Nếu callback thất bại khi ghi DB, phải còn cơ chế khôi phục từ bản ghi bền vững. Mẫu trên để trống các hàm nghiệp vụ một cách có chủ đích.

### 7.3. Chờ các future trước khi Spring đóng tài nguyên

Một coordinator có thể thực hiện, sau khi **đóng admission gate và đợi các luồng publish đang hoạt động rút hết**:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

void awaitPendingConfirms(
        List<CompletableFuture<?>> snapshot,
        Duration deadline) throws Exception {
    CompletableFuture<?> combined = CompletableFuture.allOf(
            snapshot.toArray(new CompletableFuture[0]));
    combined.get(deadline.toMillis(), TimeUnit.MILLISECONDS);
}
```

Đây là **hàm phụ nhận snapshot đã được coordinator tạo đúng thời điểm**. Chỉ gọi `allOf` trên một snapshot khi request threads vẫn có thể thêm future **không** bảo đảm drain đầy đủ. Sau khi chờ, cần kiểm tra từng `Confirm.isAck()`, returned message và trạng thái lưu bền vững; `CompletableFuture` hoàn tất **không đồng nghĩa confirm ACK**.

Trình tự tích hợp Spring nên là:

1. Đổi readiness/admission để không nhận việc publish mới.
2. Chờ các request/producer đang xử lý hoặc persist chúng vào outbox.
3. Ngừng scheduled publish relay sau khi phần việc đang chạy được kết thúc có kiểm soát.
4. Chờ confirm futures và xử lý kết quả ACK/NACK/return/timeout.
5. **Sau đó** để Spring hủy `RabbitTemplate`, `CachingConnectionFactory` và ApplicationContext theo lifecycle.

`@PreDestroy` có thể dùng như lớp phòng thủ cuối, nhưng một callback đơn lẻ **không bảo đảm** web server, scheduler và những bean còn lại đã dừng nhận công việc đúng thứ tự. Với hệ thống phức tạp, dùng coordinator/lifecycle explicit (ví dụ `SmartLifecycle` có phase và quan hệ phụ thuộc được kiểm thử) để đóng cửa admission trước khi RabbitMQ connection bị hủy.

## 8. Tại sao outbox là nền tảng để shutdown thực sự đáng tin cậy?

Giả sử HTTP API nhận yêu cầu cập nhật đơn hàng, commit dữ liệu DB rồi gọi publisher để phát `order.paid`. Nếu message chỉ được lưu trong RAM của publisher, tiến trình có thể bị tắt ngay sau commit DB nhưng trước khi message tới RabbitMQ. Kể cả thiết kế graceful shutdown tốt, sự cố điện, OOM, `SIGKILL` hoặc node bị hủy vẫn có thể bỏ qua các hook dừng bình thường.

**Transactional outbox** xử lý khoảng trống này: ứng dụng ghi **dữ liệu nghiệp vụ và ý định phát sự kiện** vào cùng transaction DB, rồi một relay riêng đọc các bản ghi chưa gửi để publish tới RabbitMQ.

```mermaid
sequenceDiagram
    participant Req as HTTP request
    participant DB as Database
    participant Relay as Outbox relay
    participant MQ as RabbitMQ
    participant C as Consumer
    Req->>DB: Transaction: update order + insert outbox(evt-42)
    DB-->>Req: Commit thành công
    Req-->>Req: Trả kết quả nhận/ghi bền vững
    Relay->>DB: Lấy outbox PENDING
    Relay->>MQ: basic.publish(evt-42)
    MQ-->>Relay: publisher confirm ACK
    Relay->>DB: Đánh dấu evt-42 đã được xác nhận
    MQ->>C: Delivery evt-42
    C->>C: Xử lý idempotent
    C->>MQ: consumer basic.ack
```

Nếu relay bị dừng:

- Các outbox record chưa gửi **vẫn còn trong DB** để relay phiên sau tiếp tục.
- Các event đã publish nhưng chưa kịp đánh dấu confirmed có thể được gửi lại, vì relay không biết lần gửi trước đã thành công hay chưa.
- Consumer cần dựa trên `eventId`/business key và ràng buộc bền vững để **chống hiệu ứng trùng**, thay vì trông chờ RabbitMQ loại mọi lần gửi lặp.

### State outbox đề xuất

| State | Ý nghĩa | Khi shutdown |
| --- | --- | --- |
| `PENDING` | Có record chưa bắt đầu publish | Để nguyên cho relay phiên sau |
| `SENDING` / leased | Đã được worker nhận để publish | Đợi confirm trong thời hạn; lease phải hết hạn/được thu hồi nếu worker chết |
| `CONFIRMED` | Publisher confirm ACK và routing đạt điều kiện cần thiết | Không cần gửi lại theo chính sách |
| `RETRYABLE` | Đã biết cần thử lại, có backoff | Đợi lịch retry |
| `UNKNOWN` | Timeout/mất kết nối, không rõ broker nhận hay chưa | Đối soát hoặc thử lại idempotent |
| `FAILED_FINAL` | Không thể gửi do lỗi hợp đồng/routing/validation | Cảnh báo và xử lý thủ công, không retry nóng |

Trạng thái là **thiết kế ứng dụng**, không phải field RabbitMQ tự tạo. Nếu dùng lease để nhiều replica cùng chạy relay, phải bảo đảm **mỗi record chỉ được một worker claim tại thời điểm hợp lệ**, lease có expiry, và worker cũ không được tùy tiện cập nhật lại sau khi đã mất quyền xử lý.

### Phân biệt “ack RabbitMQ” với “commit DB”

Outbox không biến RabbitMQ và database thành một transaction phân tán nguyên tử:

1. Broker có thể ACK.
2. Relay crash trước khi cập nhật outbox thành `CONFIRMED`.
3. Relay mới thấy record còn pending và publish lại.

Đây là lý do **at-least-once + idempotency** thường là mục tiêu triển khai thực tế. Trong bài toán thanh toán, yêu cầu “không trừ tiền hai lần” phải được bảo vệ bởi **idempotency key và ràng buộc dữ liệu nghiệp vụ**, không chỉ bởi việc graceful shutdown publisher.

## 9. Deadline, SIGTERM và Kubernetes

Orchestrator không chờ vô hạn. Trong Kubernetes, khi Pod cần chấm dứt, quá trình termination có **grace period**; hook `preStop` (nếu có) và các bước kết thúc container tiêu tốn **cùng ngân sách thời gian**. Sau khi hết ngân sách, tiến trình có thể bị buộc kết thúc, khiến callback Java không thể chạy tiếp.

Một kế hoạch điển hình:

```text
Pod termination requested
    |
    +-- Rút Pod khỏi đường nhận traffic / readiness fail
    |
    +-- Ngừng nhận công việc publish mới
    |
    +-- Đợi những request đã nhận và outbox relay đang chạy
    |
    +-- Đợi publisher confirms tới deadline nội bộ
    |
    +-- Đóng channel/connection, ghi metric, thoát
    |
    +-- Hết grace period? Runtime có thể cưỡng bức dừng
```

### 9.1. Phân bổ thời gian, không dùng toàn bộ grace period cho confirms

Giả sử Pod có `terminationGracePeriodSeconds: 45`. Đó là **ngân sách tổng cho shutdown**, không phải lời hứa Java publisher có đúng 45 giây chỉ để chờ confirm. Phải trừ thời gian:

| Giai đoạn | Ngân sách minh họa |
| --- | ---: |
| Đóng admission/readiness, dừng nhận traffic mới | 5 giây |
| Cho HTTP request, job executor và outbox relay đang chạy kết thúc | 15 giây |
| Đợi các confirms còn outstanding | 15 giây |
| Close connection, xuất telemetry và buffer an toàn | 5 giây |
| Khoảng dự phòng | 5 giây |
| **Tổng** | **45 giây** |

Các con số chỉ để minh họa. Đo latency thực, thời gian publish/confirm của quorum queue, tải cao và các tình huống network chậm trước khi chọn deadline.

### 9.2. Cấu hình triển khai liên quan

```yaml
# Trích đoạn PodSpec/Deployment, không phải manifest Kubernetes đầy đủ.
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders-api
          image: example/orders-api:stable
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

Khi ứng dụng chuyển sang `DRAINING`, endpoint `/ready` nên trả trạng thái **không sẵn sàng nhận request mới** theo thiết kế ingress/service. Nhưng readiness thay đổi **không đồng nghĩa mọi kết nối/request cũ đã rời Pod ngay lập tức**; phải phối hợp với HTTP server shutdown, load balancer, ingress và admission gate trong ứng dụng.

Nếu có `preStop` hook, đừng dùng sleep tùy tiện quá dài: thời gian hook **cũng tiêu tốn grace period**, khiến Java còn ít thời gian xử lý. Với scheduled job hoặc consumer đồng thời publish, cần ngừng nhận delivery/job mới theo thứ tự phù hợp với publisher đang drain.

### 9.3. Cẩn thận khi ứng dụng có cả consumer và publisher

Một consumer có thể xử lý message đầu vào rồi **publish event tiếp theo**:

```text
RabbitMQ input queue --> Consumer handler --> Database --> Publisher --> RabbitMQ output exchange
```

Nếu publisher đóng admission **trước** khi ngừng nhận message đầu vào và chờ handler đang chạy, một handler có thể xử lý xong DB nhưng thất bại khi phát sự kiện đầu ra. Đây là lỗi thứ tự lifecycle.

Quy trình an toàn hơn cho chuỗi này:

1. Ngừng nhận **delivery/job mới** ở consumer hoặc scheduler.
2. Cho các handler đang xử lý hoàn tất hoặc đảm bảo giao dịch nghiệp vụ + outbox đã được commit; ACK input delivery đúng hợp đồng.
3. Ngừng outbox relay nhận thêm batch mới.
4. Drain các publish output đang dở và chờ confirms.
5. Cuối cùng mới đóng RabbitMQ publisher connection và các bean liên quan.

Nếu dùng chung **một physical connection** cho consume và publish, hãy kiểm thử kỹ thứ tự close. Trong hệ thống tải cao, tách connection publish/consume có thể giúp tránh việc publisher bị block do resource alarm làm consumer khó ACK và shutdown khó kiểm soát.

## 10. Khi nào nên chờ tiếp, retry hay kết thúc với trạng thái chưa rõ?

Shutdown có thể bị chặn bởi network partition, node RabbitMQ không sẵn sàng, quorum queue thiếu đa số replica hoặc resource alarm khiến publisher blocked. Một cơ chế dừng tốt phải **có deadline và chính sách xử lý thay thế**.

| Sự kiện khi đang drain | Có thể kết luận gì? | Hành động phù hợp |
| --- | --- | --- |
| Tất cả message đã gửi, confirm ACK và không có return ngoài ý muốn | Phần publish của batch được broker xác nhận theo hợp đồng | Đánh dấu confirmed bền vững và đóng kết nối |
| Có publisher confirm NACK | Broker từ chối xác nhận publish liên quan | Ghi retry/failure theo eventId, không coi thành công |
| Có `basic.return` với `mandatory=true` | Message không được route theo ngữ nghĩa return | Kiểm tra exchange/bindings/AE; không chỉ đợi thêm |
| Confirm future hoàn tất lỗi | Không có xác nhận thành công | Ghi kết quả chưa rõ hoặc retry theo loại lỗi |
| Confirm timeout | Broker **có thể** đã nhận message | Ghi `UNKNOWN`, retry idempotent hoặc đối soát |
| Channel/connection đóng giữa batch | Có message chưa xác nhận và có thể còn buffer | Khôi phục từ outbox; không coi toàn bộ batch là chắc chắn thất bại |
| `connection.blocked` vì memory/disk alarm | Broker đang điều tiết publishers | Giảm inflow, không reconnect dồn dập; giới hạn thời gian chờ |
| Quorum queue không đạt quorum | Không thể xác nhận publish như bình thường | Kiểm tra member/leader/quorum và outbox |
| Hết thời hạn Pod shutdown | Hook có thể bị cưỡng bức kết thúc | Bảo toàn job/outbox, ghi metric chưa hoàn tất, thoát có kiểm soát |

### Tình trạng `connection.blocked` khác disconnect

RabbitMQ có thể tạm chặn publishing connection khi node/cluster gặp **memory hoặc disk alarm**. Khi đó socket có thể vẫn còn nhưng publish/confirm chậm hoặc không tiến triển. Phản ứng nên là **giảm lượng gửi, chờ resource alarm được giải tỏa, bảo toàn outbox**; mở liên tục các connection mới vào node khác **không tự giải quyết** alarm lan trong cluster.

Nếu việc chờ blocked có thể vượt deadline, kết thúc phiên với các event chưa confirmed ở trạng thái `UNKNOWN`/`RETRYABLE` trong nguồn bền vững. Đừng biến shutdown thành vòng lặp retry nóng khiến broker đang thiếu tài nguyên càng chịu tải.

## 11. Backpressure và giới hạn in-flight để shutdown dự đoán được

Một publisher có 200.000 message đang chờ confirms sẽ khó dừng trong một khoảng ngắn. Thiết kế giới hạn tải ngay trong trạng thái **RUNNING** giúp shutdown có thời hạn dự đoán được hơn.

Các giới hạn cần cân nhắc:

- **Bounded inbound queue:** giới hạn số công việc đã được chấp nhận vào RAM nhưng chưa publish.
- **Maximum in-flight confirms:** không gửi thêm khi outstanding đạt ngưỡng.
- **Batch size:** điều chỉnh số message publish trước khi đợi confirms, phù hợp throughput và latency.
- **Publisher concurrency:** dùng channel đúng cách; không tăng thread/connection vô hạn.
- **Max message size:** với tệp lớn, cân nhắc gửi **tham chiếu object storage** thay vì payload quá lớn.
- **Timeout đa tầng:** request admission, publish, confirm, cleanup và deadline tổng.
- **SLO:** tuổi tối đa của một outbox record, thời gian drain trung bình/p95/p99, số item chưa xác nhận khi Pod dừng.

Một ước lượng minh họa:

- Bộ đệm còn **300 message**.
- Publisher có khả năng đưa vào broker ổn định **100 message/giây**.
- Sau đó broker cần thêm thời gian để confirm các message đang in-flight.

Riêng việc gửi hết buffer có thể cần khoảng **3 giây** khi tốc độ ổn định, **chưa** tính network, confirms, resource alarms, cluster failover hoặc retry. Nếu chỉ có 2 giây grace period, kế hoạch dừng không thực tế. Nếu giảm buffer và duy trì outbox bền vững, publisher có thể ngừng sớm hơn mà không phải mất công việc chưa hoàn tất.

Không lấy throughput khi hệ thống bình thường làm lời hứa cứng cho shutdown: thời điểm deploy thường trùng burst tải, connection recovery hoặc rolling upgrade của node broker.

## 12. Giám sát: làm sao biết publisher đã dừng sạch?

Một thông báo log `RabbitMQ connection closed` không cho biết các message đã được xác nhận hết. Cần quan sát **đầu vào đã nhận, đầu ra đã gửi, các kết quả chưa quyết định và độ trễ drain**.

| Nhóm tín hiệu | Metric/log nên có | Ý nghĩa khi dừng |
| --- | --- | --- |
| Admission | `publisher_accepting`, số request bị từ chối khi `DRAINING` | Xác minh không tiếp nhận thêm công việc sau thời điểm dừng |
| Buffer | `publisher_buffer_depth`, oldest message age | Còn message đã nhận nhưng chưa gửi hay không |
| In-flight | `publisher_unconfirmed_count`, oldest unconfirmed age | Còn publish đang chờ confirm không |
| Confirms | ACK/NACK count, confirm latency p95/p99 | Broker có phản hồi ổn định không |
| Routing | `basic.return` count, exchange/routingKey | Có message đi sai hoặc không có binding không |
| Outbox | `pending`, `sending`, `confirmed`, `unknown`, relay lag | Sau shutdown còn gì cần phục hồi |
| Connection | blocked/unblocked, disconnect/reconnect | Phân biệt broker backpressure với lỗi mạng |
| Shutdown | `drain_started_at`, `drain_duration`, outcome, deadline exceeded | Đánh giá có đủ grace period không |
| Nghiệp vụ | Event chưa giao, job chưa hoàn tất, DLQ depth | Thấy tác động end-to-end thay vì chỉ trạng thái TCP |

Ví dụ log **không chứa payload nhạy cảm**:

```text
INFO publisher-shutdown-start service=orders-api instance=orders-7df
     phase=DRAINING buffer=144 unconfirmed=26 deadlineMs=20000
INFO publisher-drain-progress buffer=0 unconfirmed=4 confirmP95Ms=190
WARN publisher-shutdown-outcome status=UNKNOWN pendingOutbox=4
     returned=0 elapsedMs=20000 reason=confirm-timeout
INFO publisher-connection-closed service=orders-api instance=orders-7df
```

Các số liệu trên là minh họa. Trạng thái `UNKNOWN pendingOutbox=4` cần được giữ ở **DB/outbox** chứ không chỉ trong log. Tránh đưa password, token, dữ liệu cá nhân, payload đầy đủ hoặc presigned URL vào log; giới hạn độ phân mảnh/cardinality của metric theo `eventId`.

### Tín hiệu thành công của một phiên dừng

Một kết quả **confirmed-drain thành công** nên có các điều kiện:

1. Không còn thread/job nào có thể tiếp nhận thêm work vào phiên publisher đó.
2. Buffer nội bộ đã xử lý hết hoặc còn work đã được giữ bền vững cho phiên sau.
3. Mỗi publish cần gửi đã có confirm/routing outcome phù hợp, hoặc được lưu là chưa rõ để khôi phục.
4. Không còn hoạt động publish qua channel chuẩn bị đóng.
5. Connection được đóng sau khi các bước trước hoàn tất.

**Số `publisher_unconfirmed_count=0` là cần thiết nhưng chưa đủ**: nó có thể bằng 0 vì channel bị đóng và ứng dụng xóa map pending, trong khi các event chưa hề được đối soát. Cần xem **số liệu trạng thái cuối cùng trong nguồn bền vững**.

## 13. Runbook khi triển khai và khi shutdown không sạch

### 13.1. Chuẩn bị trước rollout

Kiểm tra:

- Các publisher đã bật **publisher confirms**, và `mandatory`/returns nếu hợp đồng routing cần.
- Có cơ chế xác định message **đã được ứng dụng chấp nhận nhưng chưa confirmed**.
- Có một admission gate áp dụng cho mọi đường gửi: HTTP handlers, scheduled jobs, background tasks và relay.
- Buffer/in-flight được giới hạn; không có producer âm thầm publish qua channel khác ngoài coordinator.
- Orchestrator có grace period đủ dài, endpoint readiness phản ánh trạng thái `DRAINING` và đã kiểm thử thời gian dừng trong tình huống tải cao.
- Các lần gửi chưa rõ trạng thái có thể **replay an toàn**, nhờ outbox/event ID/idempotent consumer.
- Các queue/cluster, quyền truy cập vhost và trạng thái broker phù hợp; không deploy đúng lúc có resource alarm mà không có kế hoạch.

### 13.2. Khi nhận yêu cầu dừng

```text
T0    Ghi shutdown started + deadline cuối
T1    Đổi readiness / chặn mọi publish admission mới
T2    Dừng nhận delivery/job mới; bảo đảm handler đang chạy có hướng kết thúc
T3    Cho sender/relay gửi hết batch đã nhận hoặc để lại outbox PENDING
T4    Chờ confirms/returns trong thời gian còn lại
T5    Ghi ACK, NACK, RETURN, UNKNOWN theo eventId vào store bền vững
T6    Ngừng sender, đóng channel rồi connection
T7    Xuất metrics/exit status và kết thúc tiến trình
```

Các bước T3–T5 có thể được triển khai bằng callbacks và chạy song song khi thiết kế; timeline thể hiện **điều kiện phải được đáp ứng trước khi tuyên bố dừng sạch**, không đòi hỏi mọi thao tác diễn ra hoàn toàn tuần tự.

### 13.3. Nếu deadline hết mà vẫn còn outstanding

Thực hiện tối thiểu:

1. Ghi nhận số pending và các ID/outbox record cần khôi phục.
2. **Không đánh dấu chúng `CONFIRMED`** khi chưa có kết quả xác thực.
3. Đảm bảo một phiên/replica khác sẽ claim được chúng sau khi lease hết hạn hoặc qua cơ chế reconciliation.
4. Đóng/abort kết nối theo deadline còn lại, chuẩn bị cho orchestrator kết thúc process.
5. Sau khởi động lại, replay có backoff và idempotency; kiểm tra message trùng và trạng thái nghiệp vụ.
6. Phân tích nguyên nhân: thiếu quorum, memory/disk alarm, network partition, publisher batch quá lớn, confirm latency hay logic drain bị kẹt.

**Không được bịa ra một ACK để làm đẹp dashboard.** “Kết thúc an toàn” có thể có nghĩa là **dừng phiên publisher với một tập outbox cần phục hồi đã được ghi nhận bền vững**, không bắt buộc mọi message phải được xác nhận trước khi JVM thoát.

## 14. Kiểm thử graceful shutdown trong môi trường thử nghiệm

Một bộ kiểm thử nên dùng RabbitMQ **development/test**, vhost riêng, không tác động tới message nghiệp vụ. Phân biệt **kết quả drain có xác nhận** và **độ tin cậy sau crash**.

### Trường hợp A — Dừng khi còn buffer

1. Tạo publisher có buffer bounded và gửi một batch nhiều message với `eventId` duy nhất.
2. Phát yêu cầu shutdown khi buffer vẫn có message.
3. Ngay sau khi gate đóng, thử submit message mới: kết quả phải là **từ chối**, không xuất hiện thêm event được chấp nhận âm thầm.
4. Chờ drain theo deadline; kiểm tra các ID đã nhận được publish/confirm hoặc còn trong outbox.
5. Kiểm tra không có event được đánh dấu confirmed khi thực tế chưa nhận ACK.

**Kỳ vọng:** worker không bỏ công việc đã nhận giữa chừng chỉ vì app chuyển `DRAINING`; queue RAM phải rỗng hoặc có outbox bảo toàn dữ liệu chưa được gửi.

### Trường hợp B — Publisher confirm chậm

1. Trong lab, tạo tải kiểm soát hoặc dùng cơ chế giả lập để confirm xuất hiện muộn.
2. Quan sát số `unconfirmed` trong lúc shutdown.
3. Xác nhận publisher **không đóng connection ngay khi buffer rỗng**.
4. Khi confirm đến trong deadline, trạng thái chuyển thành confirmed.
5. Nếu quá deadline, những item chưa có kết quả được ghi `UNKNOWN` để xử lý sau, không bị coi là chắc chắn đã thất bại.

**Kỳ vọng:** luôn có **timeout hữu hạn** và outcome phù hợp cả trường hợp ACK, NACK lẫn UNKNOWN.

### Trường hợp C — Exchange không có tuyến phù hợp

1. Tạo một exchange test nhưng không có binding cho routing key thử.
2. Publish với `mandatory=true` và bật confirms.
3. Quan sát `basic.return` và kết quả confirm.
4. Xác nhận publisher không coi “confirm ACK” là chứng cứ message đã đến queue nghiệp vụ.

**Kỳ vọng:** returned message được ghi nhận và xử lý bằng cấu hình routing/retry hợp lý.

### Trường hợp D — Mất connection khi message chưa confirm

1. Trên môi trường thử cô lập, tạo message outbox và bắt đầu publish.
2. Mô phỏng connection bị cắt ở thời điểm kết quả chưa rõ (không làm trên cluster sản xuất).
3. Kiểm tra record outbox không bị đánh dấu confirmed tùy tiện.
4. Khởi động lại relay, cho phép gửi lại với **cùng `eventId`**.
5. Xác minh consumer idempotent không thực hiện hiệu ứng nghiệp vụ hai lần.

**Kỳ vọng:** không mất sự kiện đã được lưu bền vững và không tạo hiệu ứng lặp không kiểm soát.

### Trường hợp E — Rolling deployment có cả consumer và publisher

1. Consumer xử lý một delivery và phát sự kiện đầu ra.
2. Dừng Pod khi handler vẫn đang chạy.
3. Kiểm tra thứ tự stop: **ngừng nhận thêm delivery → handler hoàn thành/ghi outbox → drain publisher**.
4. Xác nhận không xảy ra “handler đã ACK input nhưng mất event output”.

**Kỳ vọng:** consumer ACK phải tuân theo hợp đồng nghiệp vụ; nếu dùng DB+outbox, có thể commit tác vụ/output intent trước khi ACK input để phục hồi sau restart.

### Trường hợp F — Hết `terminationGracePeriodSeconds`

1. Đặt một deadline test có chủ ý **ngắn hơn** thời gian drain dự kiến.
2. Xác minh ứng dụng trả outcome `TIMED_OUT`/`UNKNOWN` thay vì chờ vô hạn.
3. Mô phỏng cưỡng bức kết thúc trong môi trường cô lập.
4. Sau restart, kiểm tra outbox được replay và không thất lạc công việc đã nhận bền vững.

**Kỳ vọng:** graceful shutdown được tối ưu để giảm công việc dở, **không phải** bảo đảm process luôn có cơ hội chạy toàn bộ hook.

### Trường hợp G — Cluster có resource alarm

Khi dùng broker test, mô phỏng memory/disk alarm **có kiểm soát** và với hạn mức an toàn, hoặc dùng mock/cấu hình gây slow confirm; không lấp đầy volume chung. Kiểm tra publisher giảm inflow, không mở kết nối liên tục, giữ outbox và dừng đúng deadline.

**Kỳ vọng:** không biến sự cố broker thành vòng lặp retry/reconnect gây tải bổ sung.

## 15. Những lỗi triển khai thường gặp

| Cách làm sai | Vấn đề | Cách thay thế |
| --- | --- | --- |
| Gọi `connection.close()` ngay khi nhận SIGTERM | Mất cơ hội gửi buffer/nhận confirms | Đóng intake, drain rồi close |
| Chỉ đợi `buffer.isEmpty()` | Message đã gửi có thể còn chờ confirm | Theo dõi **cả buffer lẫn in-flight** |
| Chỉ đợi `unconfirmed == 0` | Item còn trong queue nội bộ chưa publish; hoặc map đã bị xóa do lỗi | Kiểm tra toàn bộ pipeline và kết quả bền vững |
| `Thread.sleep(5000)` rồi shutdown | Không phụ thuộc tình trạng thực tế, có thể vừa thừa vừa thiếu | Dùng signal, future, latch, deadline và metrics |
| Chờ confirms vô hạn | Pod bị kill khi hết grace period | Timeout hữu hạn, outbox/reconcile |
| Mỗi request tạo một connection mới rồi close | Handshake/IO cao, confirm không được quản lý đúng | Tái sử dụng connection/channel có vòng đời |
| Retry ngay mọi timeout | Có thể publish trùng, đặc biệt khi broker đã nhận message | Giữ `eventId`, backoff, consumer idempotent |
| Coi `basic.return` là một confirm NACK | Nhầm routing với khả năng broker chấp nhận publish | Theo dõi returns và confirms riêng |
| Quên ngừng scheduler hoặc HTTP intake | Message mới vẫn vào sau khi chụp snapshot pending | Một admission gate phối hợp mọi nguồn |
| Dừng publisher trước consumer đang xử lý và publish tiếp | Mất event đầu ra của handler | Ngừng lấy input, drain handler/outbox, rồi publisher |
| Dựa vào `@PreDestroy` mà không kiểm thứ tự bean | ConnectionFactory có thể bị đóng trước hoặc khi còn request | Lifecycle coordinator và integration tests |
| Map pending chỉ nằm trong RAM nhưng trả API success | JVM chết có thể mất job chưa được broker nhận | DB outbox hoặc durable job store |
| Không giám sát return/NACK/UNKNOWN | Báo cáo 100% “thành công” giả | Gắn outcome theo event ID và alerts |
| Shutdown cưỡng bức ngay khi thấy connection blocked | Không xử lý tài nguyên gốc hoặc dữ liệu chưa rõ | Backpressure, timeout và bảo toàn outbox |

### “Chờ xong” còn phụ thuộc hợp đồng API

Giả sử endpoint `POST /orders` trả HTTP `200` ngay sau khi gọi `tryPublish`, trong khi buffer chỉ ở RAM. Nếu process bị kill trước khi sender đưa message tới broker, client đã được báo thành công nhưng message mất. Có hai mô hình hợp đồng cần chọn rõ:

- **Đã tiếp nhận công việc bền vững:** API chỉ trả thành công sau khi commit DB/outbox hoặc một durable job store; publisher có thể phát event sau.
- **Đã phát event với confirm:** API có thể đợi RabbitMQ confirm trước khi trả kết quả, với timeout; nếu timeout cần trả outcome chính xác hoặc dùng trạng thái `PENDING` cho client tra cứu.

Mỗi mô hình có đánh đổi latency và độ tin cậy. Không sửa vấn đề chỉ bằng cách kéo dài `terminationGracePeriodSeconds` trong khi API đang hứa nhiều hơn những gì bộ đệm RAM đảm bảo.

## 16. Bài tập và câu hỏi ôn tập

### Bài 1 — Phân biệt ba trạng thái

Một publisher đã chấp nhận 100 sự kiện: 20 trong buffer, 15 đã gọi `basicPublish` nhưng chưa confirm, 65 đã nhận confirm ACK. Nếu nhận `SIGTERM`, có thể đóng connection ngay không? Hãy đề xuất thứ tự dừng và điều kiện để biết 35 event còn lại đã có kết quả.

### Bài 2 — Confirm timeout

Sự kiện `evt-42` có record outbox. Publisher gửi event và mất connection trước khi nhận confirm. Hãy giải thích vì sao **không thể kết luận broker chưa nhận**, và thiết kế `eventId`/consumer idempotency để retry không tạo hiệu ứng lặp.

### Bài 3 — Callback ACK nhiều sequence

Một channel có outstanding sequence `{101, 102, 103, 104}`. Broker gửi ACK với `deliveryTag=103, multiple=true`. Map còn những sequence nào? Nếu tiếp theo NACK `104, multiple=false`, application cần lưu và retry event nào?

### Bài 4 — Mandatory return

Publisher gửi `order.shipped` tới exchange có tồn tại nhưng không queue nào bind key đó. Publisher nhận `basic.return` rồi confirm ACK. Chuyến gửi có đáp ứng yêu cầu “event phải tới queue Shipping” không? Vì sao không?

### Bài 5 — Spring lifecycle

Một `@Scheduled` method vẫn gọi `RabbitTemplate.convertAndSend`, trong khi `@PreDestroy` của một bean khác đã bắt đầu chờ `CorrelationData` futures. Hãy chỉ ra race condition và cách dùng admission gate cùng cơ chế dừng scheduler để giải quyết.

### Bài 6 — Kubernetes grace period

Một Pod có `terminationGracePeriodSeconds=30`; endpoint cần 6 giây để drain HTTP requests, relay cần 15 giây để publish buffer và confirms có thể mất 12 giây. Vì sao deadline tổng **không đủ** trong trường hợp xấu? Đề xuất cải tiến kiến trúc, không chỉ tăng grace period.

### Bài 7 — Consumer đồng thời publish

Một handler đã cập nhật DB và ACK message input nhưng publisher bị đóng nên không thể phát event output. Thiết kế nào giúp khôi phục tình huống này khi process bị kill? Hãy trình bày thứ tự commit outbox, ACK input và drain output.

### Bài 8 — Kiểm tra thực nghiệm

Xây dựng test trên một RabbitMQ broker cô lập: gửi 500 event có ID riêng qua buffer giới hạn, ra lệnh stop giữa lúc gửi, đo số accepted/rejected/confirmed/unknown và kiểm tra các event được nhận bền vững không bị bỏ quên. Thử lại với confirms chậm và deadline ngắn.

**Gợi ý trọng tâm:** (1) drain buffer và 15 in-flight; (2) unknown + idempotent retry; (3) còn 104 rồi xử lý NACK của 104; (4) return nghĩa không route được; (5) đóng cửa admission trước khi snapshot future; (6) tổng 33 giây, cần giảm outstanding và dùng outbox; (7) commit DB+outbox trước ACK input; (8) không tuyên bố PASS nếu chỉ thấy số buffer bằng 0.

## 17. Checklist trước khi đưa publisher vào production

| Câu hỏi | Tiêu chí tối thiểu |
| --- | --- |
| Có trạng thái `RUNNING/DRAINING/STOPPED` và gate chặn publish mới? | Có, mọi entry point dùng chung |
| Đã định nghĩa request được coi là accepted khi nào? | Sau điểm lưu bền vững hoặc cam kết rõ ràng |
| Có bounded buffer/in-flight và backpressure? | Có, phù hợp bộ nhớ và throughput |
| Publisher confirms đã bật trên channel thực? | Có, kiểm ACK/NACK và timeout |
| Có dùng `mandatory`/returns khi cần kiểm routing? | Có, phân biệt return với confirm |
| Có theo dõi IDs của item đang chờ? | Có, từ nguồn bền vững nếu dữ liệu quan trọng |
| Có kế hoạch khi confirm timeout/connection mất? | Có, đánh dấu UNKNOWN, retry idempotent |
| Có thứ tự ngừng HTTP, scheduler, consumer và relay rõ ràng? | Có, được kiểm thử race |
| Có giới hạn thời gian shutdown và grace period đủ? | Có, gồm thời gian close/telemetry và dự phòng |
| Có phương án khi force-kill/`SIGKILL`? | Có outbox/job store, lease expiry/recovery |
| Có giám sát queue, quorum, resource alarms, confirm latency? | Có cảnh báo và runbook |
| Có kiểm thử dừng giữa batch và rolling deployment? | Có trên môi trường cô lập |
| Có xử lý sự kiện trùng xuyên restart/retry? | Có idempotent consumer theo nghiệp vụ |

## 18. Tổng kết

**Dừng publisher an toàn không phải chỉ là đóng AMQP connection.** Một phiên dừng đúng thứ tự cần **ngừng nhận công việc mới, drain các item đã được chấp nhận, chờ publisher confirms/returns trong deadline hữu hạn, xử lý NACK/timeout/UNKNOWN và chỉ sau đó đóng channel/connection**. Với Java client có thể dùng `waitForConfirmsOrDie` cho batch hữu hạn hoặc confirm listeners để theo dõi từng sequence; với Spring AMQP có thể dùng `CorrelationData` futures/callbacks và một lifecycle coordinator.

Ngay cả graceful shutdown hoàn chỉnh **không chống được mọi crash**. Nếu event không được phép mất, hãy giữ ý định publish trong transactional outbox/job store, replay với cùng `eventId` và bảo vệ consumer bằng idempotency. Đặt giới hạn tải và thiết kế deadline ngay từ lúc hệ thống hoạt động bình thường; khi Pod kết thúc hoặc RabbitMQ bị blocked/mất quorum, những event chưa rõ kết quả vẫn phải có đường khôi phục an toàn.

### Tài liệu tham khảo

- [RabbitMQ – Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm ACK/NACK, delivery tags và consumer acknowledgement.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): publish, unroutable messages và publisher behavior.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): các tình huống lỗi kết nối và khôi phục.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): publishing connections bị block khi có resource alarm.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel, confirm listeners, publish và recovery.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): tham khảo publisher confirms/returns, `CorrelationData` và cấu hình template theo phiên bản Spring AMQP đang sử dụng.
- [Kubernetes – Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod termination và grace period.
