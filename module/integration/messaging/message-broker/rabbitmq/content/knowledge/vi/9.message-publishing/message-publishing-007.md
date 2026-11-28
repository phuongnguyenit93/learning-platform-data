# Theo dõi thông điệp đang chờ xác nhận khi gửi bất đồng bộ

**Chương:** Gửi thông điệp  
**Phạm vi:** RabbitMQ AMQP 0.9.1, Java client và Spring AMQP; liên hệ với exchange, queue, routing, publisher confirm, consumer acknowledgement, retry/dead-letter, quorum queue, kiểm soát tải, bảo mật và vận hành cụm.

Một API tạo đơn hàng ghi thành công giao dịch rồi gửi sự kiện `OrderCreated` tới RabbitMQ. Lệnh `basicPublish(...)` có thể trả về ngay trong khi RabbitMQ vẫn đang định tuyến, lưu trữ và chuẩn bị xác nhận việc publish. Nếu ứng dụng đánh dấu “đã gửi” ngay khi lời gọi trả về, một lần mất kết nối hoặc broker bị quá tải có thể khiến sự kiện **không được xác nhận** mà ứng dụng cũng không còn biết để xử lý lại. Ngược lại, nếu chờ từng message được xác nhận xong rồi mới gửi message tiếp theo, throughput thường giảm mạnh.

**Publisher confirms bất đồng bộ** giải quyết bài toán này: publisher tiếp tục gửi, nhưng duy trì danh sách **outstanding/pending messages** và xử lý từng ACK/NACK khi broker phản hồi. Cơ chế này đòi hỏi tương quan đúng **channel + publish sequence number**, giới hạn số message chưa xác nhận, timeout có kiểm soát và chiến lược phục hồi khi kết quả không chắc chắn.

> **Thông điệp trọng tâm:** “Đã gọi hàm publish”, “broker ACK”, “được route đến queue”, “consumer ACK” và “nghiệp vụ đã hoàn tất” là **các mốc khác nhau**. Một publisher đáng tin cậy cần nắm được từng mốc theo đúng trách nhiệm của nó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa của publisher confirms và vì sao confirm là bất đồng bộ dù `basicPublish` có thể trả về trước.
2. Bật `confirmSelect()` và theo dõi `getNextPublishSeqNo()` trên **đúng channel**.
3. Quản lý ánh xạ `publish sequence → eventId/metadata/trạng thái` bằng cấu trúc dữ liệu an toàn với confirm callback.
4. Xử lý chính xác ACK/NACK với `multiple=false` và `multiple=true`, kể cả confirm đến không đúng thứ tự.
5. Phân biệt ACK confirm với `basic.return`, lỗi exchange không tồn tại và ACK từ consumer.
6. Giới hạn số message outstanding để tránh tràn bộ nhớ và giữ được backpressure ở phía publisher.
7. Xử lý timeout, mất connection/channel và automatic recovery mà không khẳng định sai rằng message chưa tới broker.
8. Viết ví dụ Java AMQP 0.9.1 và Spring `RabbitTemplate`/`CorrelationData`.
9. Thiết kế outbox, retry an toàn, idempotency, metric và bài lab xác minh số outstanding tăng/giảm.

## 2. Vì sao cần theo dõi outstanding?

Xét một luồng publish 10.000 sự kiện trong 1 giây, trong khi broker mất 50–200 ms để xác nhận từng đợt ghi dữ liệu. Nếu publisher phải chờ confirm sau **mỗi** `basicPublish`, nó tạm dừng ngay cả khi còn nhiều băng thông và khả năng xử lý ở broker.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue

    P->>B: publish(seq=1, event=A)
    P->>B: publish(seq=2, event=B)
    P->>B: publish(seq=3, event=C)
    Note over P: outstanding = {1:A, 2:B, 3:C}
    B->>Q: Route/ghi message
    B-->>P: basic.ack(tag=2, multiple=true)
    Note over P: Remove 1,2; outstanding={3:C}
    B-->>P: basic.ack(tag=3, multiple=false)
    Note over P: outstanding={}
```

Từ thời điểm publisher đăng ký sự kiện để gửi cho tới khi nhận ACK/NACK (hoặc xử lý kết quả khác theo policy), sự kiện nằm ở trạng thái **chưa có kết quả xác nhận cuối cùng** từ broker.

Một hệ thống cần quản lý được:

- **Identity:** đang chờ xác nhận message nào (`eventId`, outbox ID)?
- **Transport correlation:** nó đi trên channel nào, publish sequence là bao nhiêu?
- **Time:** bắt đầu chờ khi nào, đã vượt thời gian kỳ vọng chưa?
- **Outcome:** ACK, NACK, RETURNED nhưng confirm ACK, timeout, hoặc channel/connection đã mất?
- **Recovery:** khi cần retry, lấy lại payload từ đâu và chống xử lý trùng như thế nào?

### 2.1. Ba cách đợi xác nhận

| Phương pháp | Cách làm | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Đồng bộ từng message** | Publish A → `waitForConfirmsOrDie` → publish B | Dễ hiểu, dễ kiểm thử | Chờ mạng/ghi đĩa sau mỗi message, throughput thấp |
| **Theo lô (batch)** | Publish N messages → chờ xác nhận cả lô | Đơn giản và thường nhanh hơn đồng bộ từng message | Khó xác định từng message lỗi nếu lô có NACK/timeout |
| **Bất đồng bộ (streaming confirms)** | Publish liên tục trong giới hạn; callback giải quyết từng sequence | Có thể đạt throughput tốt, quan sát outcome từng message | Cần pending map, quản lý concurrency, timeout và recovery |

Bài này tập trung **cách thứ ba**. Đây là hướng RabbitMQ khuyến nghị xem xét khi cần hiệu năng và theo dõi từng message. Tham khảo [Tutorial #7 — Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java).

## 3. Publisher confirm thực chất xác nhận điều gì?

Trên AMQP 0.9.1, publisher bật chế độ confirm cho từng channel:

```java
Channel channel = connection.createChannel();
channel.confirmSelect();
```

Sau đó, broker gửi `basic.ack` hoặc `basic.nack` cho publish trên channel đó khi đạt điều kiện xác nhận tương ứng với routing/queue type/delivery mode.

| Tín hiệu | Người phát | Ý nghĩa |
|---|---|---|
| `basicPublish(...)` trả về | Java client | Lời gọi gửi đã được thực hiện phía client, **chưa phải confirm** |
| **Publisher `basic.ack`** | Broker → publisher | Broker đã xử lý publish theo publisher-confirm semantics |
| **Publisher `basic.nack`** | Broker → publisher | Broker không thể xác nhận publish thành công; cần xử lý kết quả âm |
| `basic.return` | Broker → publisher | Message bật `mandatory` nhưng cuối cùng không định tuyến tới queue nào |
| Consumer `basic.ack` | Consumer → broker | Consumer xác nhận một delivery sau xử lý; **khác miền** với publisher confirm |
| Business receipt/event | Dịch vụ nghiệp vụ → dịch vụ khác | Có thể báo nghiệp vụ hoàn tất; phải được thiết kế riêng |

Với persistent messages và durable queues, thời điểm ACK thường phụ thuộc việc broker đảm bảo mức ghi/replication theo loại queue. Với quorum queue, confirm gắn với cơ chế chấp nhận trên nhóm replica theo quy tắc quorum. **ACK confirm không chứng minh consumer đã xử lý** hay transaction nghiệp vụ đã commit. Xem [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

### 3.1. Không có confirm không tự động có nghĩa publish thất bại

Nếu network đứt sau khi broker đã xử lý nhưng trước khi ACK đến publisher, ứng dụng chỉ biết **chưa nhận ACK**, không biết message đã ở queue hay chưa.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Durable queue

    P->>B: publish(eventId=E-101)
    B->>Q: Lưu message
    B--xP: ACK bị mất do connection fail
    Note over P: Trạng thái UNKNOWN
    P->>B: Sau reconnect: retry E-101
    B->>Q: Có thể tạo thêm bản E-101
```

Nếu publisher retry để tránh mất dữ liệu, consumer có thể nhận message trùng. Vì vậy publisher confirms thường đi cùng **transactional outbox** và **consumer idempotency**. RabbitMQ **không mặc định deduplicate** theo `messageId` hoặc payload.

### 3.2. Publisher ACK có thể đi cùng returned message

Một message gửi với `mandatory=true` vào exchange có thật nhưng không tìm được queue đích có thể được broker **trả lại** qua `basic.return`, rồi **vẫn nhận publisher confirm ACK**. ACK nghĩa là publish được broker xử lý theo giao thức; **không phải đã route thành công**.

Nếu có alternate exchange và AE route thành công sang parking queue, message thường **không bị return**, dù không đến queue nghiệp vụ mong muốn.

Ứng dụng cần kết hợp **returns + confirms + nghiệp vụ** để phân loại outcome chính xác.

## 4. Hai loại sequence/tag không được nhầm

Publisher confirm có sequence number tăng trên **publisher channel**. Consumer acknowledgement lại dùng delivery tag thuộc **consumer channel** nhận message.

```text
Publisher channel P:
  publish E1 → seq 1
  publish E2 → seq 2
  publish E3 → seq 3
  broker ACK(seq 3, multiple=true)

Consumer channel C:
  deliver E2 → deliveryTag 7
  consumer ACK(tag 7, multiple=false)
```

Các con số trong hai miền **không có quan hệ nhận dạng** với nhau. `seq=2` của publisher không trở thành `deliveryTag=2` ở consumer.

### 4.1. getNextPublishSeqNo dùng đúng thời điểm

Trên Java client:

```java
channel.confirmSelect();

long seqNo = channel.getNextPublishSeqNo();
outstanding.put(seqNo, new Pending(eventId, System.nanoTime()));
channel.basicPublish(exchange, routingKey, properties, body);
```

Thứ tự quan trọng:

1. Bật confirm mode **một lần trên channel** trước khi publish.
2. Ngay **trước lần publish cụ thể**, lấy `getNextPublishSeqNo()`.
3. Đăng ký pending **trước** `basicPublish(...)`, để ACK đến rất nhanh cũng tìm thấy bản ghi.
4. Publish **trên chính channel vừa lấy sequence**.

Nếu gọi `getNextPublishSeqNo()` *sau* publish, nó thường là sequence dành cho **publish kế tiếp**, khiến ACK bị gắn sai message. Nếu dùng hai channel nhưng chỉ một map key bằng số sequence, `seq=1` ở channel A và B có thể trùng nhau.

**Khóa đúng trong ứng dụng đa channel:** `(channel-generation, sequence-number)` hoặc dùng **map riêng theo từng channel**. Khi channel bị đóng và mở lại, sequence number có thể bắt đầu lại; `channel-generation` cần thay đổi tương ứng.

### 4.2. Thread safety

Java client cho phép nhiều thread dùng chung `Connection`, nhưng **không nên publish đồng thời lên cùng một `Channel`**. Điều này có thể làm frame bị interleave và làm ánh xạ sequence/message mất chính xác.

Một mô hình dễ kiểm soát:

- Một connection dài hạn.
- Mỗi publisher worker sở hữu một channel lâu dài (hoặc một channel tại một thời điểm trong pool).
- Mỗi channel có `ConcurrentNavigableMap<Long, Pending>` riêng.
- Thread callback có thể đọc/sửa map; thread publisher ghi map.
- Không thực hiện RPC hoặc publish lại trực tiếp bên trong confirm callback của Java client.

Theo [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide), confirm callback có thể chạy trên **thread I/O do client sở hữu**; callback phải ngắn và không chặn vòng xử lý network.

## 5. Xử lý ACK/NACK với multiple=true

Confirm callback nhận hai thông tin quan trọng:

```java
channel.addConfirmListener(
    (sequenceNumber, multiple) -> onAck(sequenceNumber, multiple),
    (sequenceNumber, multiple) -> onNack(sequenceNumber, multiple)
);
```

- `multiple=false`: chỉ xử lý **một publish** có sequence bằng `sequenceNumber`.
- `multiple=true`: xử lý **tất cả publish outstanding** trên channel có sequence **nhỏ hơn hoặc bằng** `sequenceNumber`.

Ví dụ map đang có:

```text
Outstanding = {
  11: E-11,
  12: E-12,
  13: E-13,
  14: E-14,
  15: E-15
}
```

Nếu nhận `ACK(tag=13, multiple=true)` thì xóa 11, 12, 13 khỏi outstanding; map còn 14 và 15.

```text
Sau ACK(tag=13, multiple=true):
  ACKED       = {11, 12, 13}
  OUTSTANDING = {14, 15}
```

Nếu kế tiếp `NACK(tag=15, multiple=true)`, phải xử lý 14 và 15 là **không được broker xác nhận thành công**, rồi xóa chúng khỏi pending. Không chỉ xử lý seq 15.

### 5.1. Vì sao không dùng ConcurrentHashMap duy nhất?

`ConcurrentHashMap<Long, Pending>` có thể tương quan từng sequence, nhưng tìm **mọi khóa ≤ tag** cho `multiple=true` sẽ phải quét hoặc tự duy trì thứ tự. `ConcurrentSkipListMap` cài đặt `ConcurrentNavigableMap`, hỗ trợ `headMap(tag, true)` để truy cập đúng đoạn cần xử lý.

Ví dụ ý tưởng:

```java
ConcurrentNavigableMap<Long, Pending> outstanding =
        new ConcurrentSkipListMap<>();

// multiple ACK:
outstanding.headMap(sequenceNumber, true).clear();

// single ACK:
outstanding.remove(sequenceNumber);
```

Ví dụ trên chỉ minh họa **xóa map**. Khi cần metric, retry state hoặc release permit, phải lấy từng `Pending` và hoàn tất đúng một lần, không `clear()` trước khi ghi nhận thông tin cần thiết.

### 5.2. Không giả định ACK luôn đến đúng thứ tự publish

Thông thường broker confirm cùng channel theo thứ tự gửi, nhưng RabbitMQ nói rõ xác nhận có thể đến **khác thứ tự** vì message persistent/transient và đặc tính queue khác nhau. Ứng dụng nên tương quan bằng tag, **không tự coi “ACK mới nhất” là đã xác nhận mọi publish trước đó** khi `multiple=false`.

```text
Pending ban đầu: [1,2,3,4,5]

ACK(tag=4, multiple=false)
  → chỉ xóa 4
  → pending còn [1,2,3,5]

ACK(tag=3, multiple=true)
  → xóa 1,2,3
  → pending còn [5]

ACK(tag=5, multiple=false)
  → pending rỗng
```

Nếu gỡ luôn 1–4 khi nhận ACK 4 với `multiple=false`, ứng dụng có thể đánh dấu những message chưa được broker xác nhận là đã gửi thành công.

### 5.3. Confirm NACK ít gặp không có nghĩa không cần xử lý

NACK publish khác với consumer `basicNack`. Broker NACK có thể liên quan lỗi nội bộ, queue không nhận được message trong một số điều kiện hoặc overflow `reject-publish`. Khi NACK:

- Ghi nhận chính xác eventId/sequence tương ứng.
- Không đánh dấu outbox event là `SENT`.
- Lên lịch retry/backoff hoặc chuyển trạng thái cần điều tra theo policy.
- Nếu publish tới nhiều queue, một queue có thể đã nhận message dù một queue khác từ chối; **không giả định NACK đồng nghĩa mọi đích đều không nhận**.
- Giữ idempotency key ổn định khi retry.

## 6. Thiết kế bản ghi outstanding

Một `Pending` tối thiểu có thể gồm:

```text
PendingPublish {
  eventId              // logical event/outbox ID, ổn định qua retry
  channelGeneration    // nhận diện channel instance hiện hành
  publishSequence      // từ getNextPublishSeqNo()
  exchange
  routingKey
  publishedAtMonotonic // đo latency trong process
  deadline
  attemptNo
  payloadRef           // tham chiếu outbox/object, không nhất thiết giữ body
  outcome              // PENDING, CONFIRMED, NACK, RETURNED, UNKNOWN...
}
```

Không nên giữ toàn bộ payload lớn trong memory map vô hạn; với outbox, map chỉ cần tham chiếu đến bản ghi bền. Nếu không dùng outbox thì phải chấp nhận rằng pending chỉ nằm trong RAM sẽ mất khi process crash.

### 6.1. Mô hình trạng thái

```mermaid
flowchart TB
    N["Outbox NEW"] --> REG["Đăng ký seq + pending"]
    REG --> SENT["Đã gọi basicPublish<br/>PENDING_CONFIRM"]
    SENT -->|"ACK"| ACK["CONFIRMED_BY_BROKER"]
    SENT -->|"NACK"| NACK["REJECTED / RETRY_POLICY"]
    SENT -->|"Mất kênh, quá hạn"| UK["UNKNOWN_OUTCOME"]
    SENT -->|"basic.return (mandatory)"| RET["RETURNED / NO_ROUTE"]
    RET -->|"Broker ACK sau return"| RR["UNROUTABLE_CONFIRMED"]
    RET -->|"Broker NACK hoặc disconnect"| RU["RETURNED + xử lý theo policy"]
    NACK --> RETRY["Retry có backoff<br/>cùng eventId"]
    UK --> RETRY
    RETRY --> REG
    ACK --> DONE["Đánh dấu outbox published<br/>khi đáp ứng routing policy"]
```

Sơ đồ mô tả **logical status** của ứng dụng, không phải trạng thái broker tự lưu. `basic.return` và confirm là **hai tín hiệu** nên `RETURNED` có thể xuất hiện trước confirm ACK; không nên vội kết luận “published successfully” từ ACK nếu một return đã được ghi nhận.

### 6.2. Trạng thái nào được coi là hoàn tất?

Một bảng quyết định thực dụng:

| Tín hiệu | Kết luận publisher có thể đưa ra | Hành động |
|---|---|---|
| ACK, không return, routing hợp lệ theo contract | Broker xác nhận publish; có queue nhận theo đường routing (không chứng minh consumer xử lý) | Đánh dấu `PUBLISHED` theo policy nếu phù hợp |
| ACK và đã `basic.return` | Broker xử lý publish nhưng không có queue đích cuối cùng | Giữ/đổi trạng thái `UNROUTABLE`, kiểm tra topology, không coi là thành công nghiệp vụ |
| NACK | Broker không xác nhận publish thành công | Retry/backoff hoặc điều tra, giữ outbox |
| Quá deadline chưa có confirm | **UNKNOWN**, không chắc message chưa đến | Cảnh báo, phục hồi và retry với idempotency |
| Channel/connection đóng trước confirm | **UNKNOWN** cho các outstanding chưa giải quyết | Đánh dấu generation cũ, không trộn với seq của channel mới |
| Lời gọi publish ném exception | Kết quả có thể chưa biết tùy thời điểm lỗi | Xử lý theo loại exception; không mặc định mark “không gửi” |
| Confirm ACK nhưng consumer chưa ACK | Đường publish đã được xác nhận, consumer chưa hoàn tất | Theo dõi consumer/queue riêng |

**Không tự đặt TTL cho pending map rồi xem những message quá hạn là “failed chắc chắn”**: timeout là **không có kết quả xác nhận**, không phải bằng chứng broker đã từ chối.

## 7. Ví dụ Java AMQP 0.9.1: theo dõi pending và callback bất đồng bộ

Đây là chương trình lab tự chứa sử dụng:

- **Một connection và một publisher channel**, không chia sẻ channel đồng thời.
- Một queue durable mới cho mỗi lần chạy, không bật consumer khi thử.
- `confirmSelect()` và hai confirm callbacks.
- `ConcurrentSkipListMap<Long, Pending>` để tương quan seq → eventId.
- `CountDownLatch` để **chờ kết thúc lab**, không chặn **sau từng publish**.
- `mandatory=true` và return callback.
- Chín message hợp lệ tới queue và **một message dùng routing key không tồn tại**, để minh họa **ACK + RETURN**.

### 7.1. Yêu cầu môi trường

Dùng JDK 17+ tương thích với Java client và RabbitMQ AMQP 0.9.1 đang chạy trên `localhost:5672`. Ví dụ nếu cần RabbitMQ Docker cô lập:

```bash
docker run -d --name rabbitmq-publish-confirm-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Nếu đã có RabbitMQ trên cổng đó, không tạo container trùng/cướp cổng; đổi host port và cấu hình ứng dụng. Tài khoản `labuser/labpass` chỉ dùng cho lab local, không dùng trên môi trường chia sẻ/production.

Dependency Maven cho Java client AMQP 0.9.1:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Phiên bản được chọn để bài học có một mốc tái hiện cụ thể; cần đối chiếu release hỗ trợ và dependency management của dự án khi triển khai.

### 7.2. Chương trình

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class AsyncPublisherConfirmsLab {
    private static final int MESSAGE_COUNT = 10;

    record Pending(String eventId, long startNanos) { }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queue = "lab.confirms."
                + UUID.randomUUID().toString().substring(0, 8);

        ConcurrentNavigableMap<Long, Pending> outstanding =
                new ConcurrentSkipListMap<>();
        Set<String> returnedIds = ConcurrentHashMap.newKeySet();
        CountDownLatch allConfirmed = new CountDownLatch(MESSAGE_COUNT);
        AtomicInteger acked = new AtomicInteger();
        AtomicInteger nacked = new AtomicInteger();

        try (Connection connection =
                     factory.newConnection("lab-publisher-confirms");
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(queue, true, false, false, null);
            channel.confirmSelect();

            // Callback trả lại message không có route cuối cùng.
            channel.addReturnListener(returned -> {
                String id = returned.getProperties().getMessageId();
                returnedIds.add(id);
                System.out.println("RETURN eventId=" + id
                        + " reason=" + returned.getReplyText());
            });

            // Confirm callback có thể chạy trên thread I/O của client.
            channel.addConfirmListener(
                (tag, multiple) -> complete(
                        outstanding, tag, multiple, true,
                        allConfirmed, acked, nacked),
                (tag, multiple) -> complete(
                        outstanding, tag, multiple, false,
                        allConfirmed, acked, nacked)
            );

            for (int i = 1; i <= MESSAGE_COUNT; i++) {
                String eventId = UUID.randomUUID().toString();
                String routingKey = (i == MESSAGE_COUNT)
                        ? queue + ".missing" : queue;

                String body = "event-" + i;
                AMQP.BasicProperties properties =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("text/plain")
                                .contentEncoding("UTF-8")
                                .deliveryMode(2)
                                .build();

                // Lấy seq và put PENDING TRƯỚC basicPublish.
                long seq = channel.getNextPublishSeqNo();
                outstanding.put(
                        seq, new Pending(eventId, System.nanoTime()));

                channel.basicPublish(
                        "", routingKey, true, properties,
                        body.getBytes(StandardCharsets.UTF_8));

                System.out.printf(
                        "SEND seq=%d id=%s key=%s pending=%d%n",
                        seq, eventId, routingKey, outstanding.size());
            }

            // Chờ khi đã gửi xong cả lô, KHÔNG chờ từng publish.
            boolean finished =
                    allConfirmed.await(15, TimeUnit.SECONDS);

            if (!finished || !outstanding.isEmpty()) {
                System.err.println(
                        "UNKNOWN: outstanding=" + outstanding.size());
                for (Map.Entry<Long, Pending> entry :
                        outstanding.entrySet()) {
                    System.err.println(
                            "  seq=" + entry.getKey()
                            + " id=" + entry.getValue().eventId());
                }
                throw new IllegalStateException(
                        "Có message chưa nhận publisher confirm");
            }

            System.out.printf(
                    "CONFIRMS: ACK=%d NACK=%d RETURN=%d%n",
                    acked.get(), nacked.get(), returnedIds.size());

            // Không consumer: chín message đã route còn Ready
            // nếu không có thao tác/TTL/overflow khác.
            int ready = channel.queueDeclarePassive(queue)
                    .getMessageCount();
            System.out.println("READY in " + queue + " = " + ready);

            if (nacked.get() != 0
                    || acked.get() != MESSAGE_COUNT
                    || returnedIds.size() != 1
                    || ready != MESSAGE_COUNT - 1) {
                throw new IllegalStateException(
                        "Kết quả khác kỳ vọng; kiểm tra broker/topology");
            }

            System.out.println("PASS: All confirms tracked");
            System.out.println(
                    "Queue lab còn lại: " + queue);
        }
    }

    private static void complete(
            ConcurrentNavigableMap<Long, Pending> outstanding,
            long deliveryTag,
            boolean multiple,
            boolean ack,
            CountDownLatch done,
            AtomicInteger acked,
            AtomicInteger nacked) {

        if (multiple) {
            // Snapshot chỉ để đi qua các key cần giải quyết.
            List<Map.Entry<Long, Pending>> entries =
                    new ArrayList<>(
                            outstanding.headMap(
                                    deliveryTag, true).entrySet());

            for (Map.Entry<Long, Pending> entry : entries) {
                if (outstanding.remove(
                        entry.getKey(), entry.getValue())) {
                    settled(entry.getKey(), entry.getValue(),
                            ack, done, acked, nacked);
                }
            }
        } else {
            Pending pending = outstanding.remove(deliveryTag);
            if (pending != null) {
                settled(deliveryTag, pending,
                        ack, done, acked, nacked);
            }
        }
    }

    private static void settled(
            long seq,
            Pending pending,
            boolean ack,
            CountDownLatch done,
            AtomicInteger acked,
            AtomicInteger nacked) {

        if (ack) {
            acked.incrementAndGet();
        } else {
            nacked.incrementAndGet();
        }

        long durationNanos = System.nanoTime()
                - pending.startNanos();

        System.out.printf(
                "%s seq=%d id=%s latencyMs=%.2f%n",
                ack ? "ACK" : "NACK",
                seq,
                pending.eventId(),
                durationNanos / 1_000_000.0);

        done.countDown();
    }
}
```

**Vì sao ví dụ này đúng với asynchronous confirms?**

1. Publisher tạo **một lô 10 message** rồi mới chờ latch; không có `waitForConfirmsOrDie` sau từng message.
2. Seq được lấy và map được cập nhật **trước khi** gọi `basicPublish`.
3. Callback **không gọi RabbitMQ RPC, không publish lại, không ngủ**; chỉ cập nhật cấu trúc dữ liệu, đếm và log mức lab.
4. `ConcurrentSkipListMap` an toàn khi publisher thread thêm entry và callback thread xóa entry.
5. Với `multiple=true`, code giải quyết **tất cả entry ≤ deliveryTag**, dùng `remove(key, value)` để tránh giải quyết hai lần khi có callback đan xen.
6. Một message cuối không có routing key phù hợp ở **default exchange**; broker có thể trả `basic.return` rồi vẫn confirm ACK. Vì vậy kết quả kỳ vọng là **ACK=10, RETURN=1, READY=9**.
7. Không có consumer nên số Ready dễ quan sát. Nếu có consumer khác hoặc policy TTL/overflow, Ready có thể khác.

**Giới hạn của code lab:** map và latch nằm trong RAM; khi process crash chúng mất. Nếu `basicPublish` ném exception giữa vòng lặp, một số entry có thể ở trạng thái **UNKNOWN**; bài lab dừng bằng exception, không âm thầm đánh dấu thành công. Với production cần kết nối pending với outbox bền, xử lý channel shutdown, timeout và retry. Ví dụ cũng không giả lập NACK cưỡng bức; NACK thực tế phụ thuộc lỗi/tình trạng broker.

### 7.3. Kết quả mẫu

```text
SEND seq=1 id=<uuid-1> key=lab.confirms.xxxxxxxx pending=1
SEND seq=2 id=<uuid-2> key=lab.confirms.xxxxxxxx pending=2
...
RETURN eventId=<uuid-10> reason=NO_ROUTE
ACK seq=1 id=<uuid-1> latencyMs=...
...
CONFIRMS: ACK=10 NACK=0 RETURN=1
READY in lab.confirms.xxxxxxxx = 9
PASS: All confirms tracked
```

Thứ tự in `SEND` và `ACK` có thể đan xen; số pending trên từng dòng có thể tăng hoặc giảm theo tốc độ callback. Đây chính là đặc trưng bất đồng bộ, **không phải lỗi**.

**Lưu ý:** chương trình tạo queue durable mới mỗi lần chạy để tránh dữ liệu cũ. Sau khi quan sát xong, chỉ xóa queue mang tên lab của chính bạn qua Management UI; không purge queue khác hoặc xóa Docker volume trên broker dùng chung.

### 7.4. Nếu muốn kiểm tra NACK?

Bạn có thể tạo **classic queue riêng** với `max-length` nhỏ và `overflow=reject-publish`, không chạy consumer, rồi publish nhiều message hơn giới hạn. Khi queue từ chối nhận thêm message, broker có thể phát publisher confirm **NACK** tương ứng. Cần cấu hình policy và quan sát hiệu lực trước khi thử; với message fanout đến nhiều queue, NACK không đảm bảo mọi queue đều chưa nhận. Không cố gây NACK bằng cách ngắt broker production.

## 8. Bounded outstanding: đừng để pending map tăng vô hạn

Nếu publisher gửi 20.000 message/giây, nhưng confirm latency tăng đến vài giây, số outstanding có thể rất lớn.

Theo ước lượng ổn định:

\[
\text{Outstanding trung bình} \approx
\text{Publish rate} \times \text{Confirm latency}
\]

Ví dụ `4.000 msg/s × 0,25 s = 1.000 message` đang pending trung bình. Nếu latency tăng lên 3 giây, backlog pending có thể lên khoảng **12.000 message**; với 5 KiB payload được giữ trong RAM mỗi entry, riêng body đã ~58,6 MiB, chưa tính object/metadata.

**Đây là ước lượng planning**, không phải bảo đảm queueing chính xác trong mọi điều kiện. Để an toàn, publisher phải có **max outstanding window** và có cách dừng/giảm tốc nhận thêm việc.

### 8.1. Semaphore hoặc bounded queue

Một ý tưởng áp dụng trong **publisher worker riêng**:

```java
Semaphore permits = new Semaphore(1000);

// Trong publishing thread, trước khi cấp sequence:
boolean acquired = permits.tryAcquire(2, TimeUnit.SECONDS);
if (!acquired) {
    // Giữ event trong outbox, báo "đang quá tải", hoặc
    // điều tiết upstream; không bỏ event im lặng.
    throw new IllegalStateException(
            "Publisher outstanding window exhausted");
}

// Chỉ sau khi acquire thành công:
// seq = channel.getNextPublishSeqNo()
// outstanding.put(seq, event)
// channel.basicPublish(...)

// Trong callback khi entry được ACK/NACK xử lý CHÍNH XÁC MỘT LẦN:
// permits.release();
```

Đây là **phác thảo cơ chế**, chưa phải class hoàn chỉnh. Phần code hoàn chỉnh cần:

- Giải quyết mọi entry **đúng một lần**; tránh release permit trùng nếu callback xảy ra nhiều lần hoặc timeout race.
- Không làm mất/đánh dấu thành công event khi publish method ném exception và chưa rõ broker đã nhận hay chưa.
- Khi channel/connection mất, đóng/gỡ pending generation cũ theo chính sách `UNKNOWN` và giải phóng năng lực của worker mới mà vẫn giữ outbox event.
- Không `acquire()` hoặc chờ I/O trên callback thread; chặn chỉ ở thread nhận/gửi tác vụ phù hợp.
- Đặt thêm giới hạn **byte outstanding**, không chỉ số entry; message 1 KiB và 1 MiB có chi phí rất khác nhau.

### 8.2. Chọn cửa sổ gửi dựa trên số liệu

Cần đo:

- Publish rate và độ trễ confirm `p50/p95/p99`.
- Số pending hiện tại và pending lâu nhất.
- Số thread/channel và kích thước body.
- Memory headroom, disk alarms, flow control ở broker.
- SLA/API ingress và khả năng outbox giữ backlog trong DB.

Không lấy giá trị `1000` từ ví dụ làm chuẩn cho mọi workload. Tăng window có thể cải thiện throughput khi RTT lớn, nhưng tăng quá cao khiến RAM và số event chưa biết kết quả phình lên khi mất connection.

### 8.3. Điều tiết upstream khi window đầy

Một vài lựa chọn:

| Nguồn việc | Cách xử lý khi window đầy |
|---|---|
| Outbox relay từ DB | Tạm ngừng lấy bản ghi mới, chờ pending giảm; không đánh dấu outbox `SENT` |
| HTTP API có SLO rõ | Lưu yêu cầu vào DB/outbox trước khi trả accepted; nếu không nhận thêm được, phản hồi lỗi/quá tải có kiểm soát |
| Batch import | Pause batch; retry sau với checkpoint |
| Telemetry best-effort | Cho phép sampling/drop có đo lường nếu hợp đồng sản phẩm cho phép |
| Sự kiện thanh toán/đơn hàng | Không drop âm thầm; giữ nguồn bền và cảnh báo tải |

Publisher confirm giúp xác minh việc gửi, **không phải thuật toán rate limit tự động**.

## 9. Timeout, connection loss và automatic recovery

### 9.1. Hai loại timeout khác nhau

- **Publish application timeout:** không có ACK/NACK cho một event trước deadline do ứng dụng chọn.
- **Kết nối/network/heartbeat timeout:** channel/connection bị đóng hoặc client phát hiện đường truyền mất.

Một timeout của publisher **không phải bằng chứng broker chắc chắn chưa lưu message**. Cần đánh dấu event chưa quyết định, giữ outbox, rồi retry khi đã có điều kiện phục hồi phù hợp.

### 9.2. Sử dụng thời gian monotonic

Đo latency trong process bằng `System.nanoTime()`, không dùng đồng hồ wall clock để tính elapsed time vì đồng hồ có thể bị điều chỉnh. Nếu cần lưu deadline bền vào DB, có thể dùng `Instant`/timestamp cùng quy tắc vận hành, nhưng không tái sử dụng `nanoTime` qua restart.

Ví dụ logic sweep **do worker giám sát** thực hiện:

```text
Mỗi chu kỳ:
  for each pending:
    if nowMonotonic - pending.startedAt > confirmationDeadline:
      state = UNKNOWN_OUTCOME
      log + metric + chuyển điều tra/retry
      không đánh dấu SENT
      không giả định message chưa được broker nhận

  nếu outstanding quá hạn tăng:
    giảm tốc publish / kiểm tra connection / broker alarms
```

Cần giải quyết race giữa timeout và confirm đến muộn bằng **state transition atomically** (CAS, version trong DB hoặc compare-and-remove), để một event không vừa được đánh dấu ACK vừa retry vô hạn. Nếu vẫn nhận confirm cho generation cũ, xử lý theo luật trạng thái đã thiết kế, không gắn vào sequence của channel mới.

### 9.3. Connection/channel recovery

RabbitMQ Java client có **automatic connection/topology recovery** trong nhiều tình huống; nó có thể khôi phục connection, channel, listener và topology. Nhưng **không tự bảo đảm publish chưa được confirm sẽ được gửi lại đúng một lần**.

```mermaid
sequenceDiagram
    participant APP as Publisher App
    participant OLD as Channel generation 1
    participant B as Broker
    participant NEW as Channel generation 2

    APP->>OLD: publish(seq=51, E51)
    APP->>OLD: publish(seq=52, E52)
    OLD->>B: Frames đang gửi
    B--xOLD: Connection fail
    Note over APP: E51/E52 UNKNOWN nếu chưa confirm
    APP->>NEW: Reconnect + confirmSelect
    Note over NEW: Sequence được theo dõi theo generation mới
    APP->>NEW: Retry E51 bằng cùng eventId (nếu policy yêu cầu)
    NEW->>B: publish(seq mới, E51)
```

**Không chuyển nguyên map `seq=51` từ old channel sang new channel** rồi chờ new channel ACK seq 51. Sequence có phạm vi channel; mỗi generation cần map riêng và điểm bắt đầu mới.

Nếu không có outbox hoặc nguồn dữ liệu bền, một lần crash process sẽ làm mất cả pending map. Đừng mô tả automatic recovery như một giải pháp exactly-once.

### 9.4. Ngừng ứng dụng có kiểm soát

Để shutdown an toàn hơn:

1. Ngừng nhận công việc publish mới.
2. Chờ outstanding nhận confirm trong giới hạn thời gian vận hành.
3. Ghi lại tất cả event còn `PENDING/UNKNOWN` trong kho bền để xử lý khi restart.
4. Đảm bảo worker retry không nhận thêm việc trước khi đóng connection.
5. Đóng channel/connection sau khi đã xử lý trạng thái pending theo chính sách.
6. Sau restart, phục hồi outbox và retry những sự kiện chưa có kết quả, chấp nhận khả năng duplicate và dựa vào consumer idempotency.

Không làm `pending.clear()` rồi coi mọi message đã thành công chỉ vì ứng dụng sắp dừng.

## 10. Spring AMQP: CorrelationData thay cho tự quản lý sequence

Trong Spring AMQP, `RabbitTemplate` và `CachingConnectionFactory` quản lý connection/channel. Ứng dụng thường không cần tự gọi `getNextPublishSeqNo()`; thay vào đó sử dụng **`CorrelationData`** để kết quả confirm tương quan với event.

### 10.1. Cấu hình

Ví dụ `application.yml` cho Spring Boot với RabbitMQ AMQP 0.9.1:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Cấu hình password qua SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    cache:
      channel:
        size: 25
```

- `publisher-confirm-type: correlated`: Spring theo dõi từng publish với correlation ID.
- `publisher-returns: true` và `mandatory: true`: cho phép phát hiện message không có queue đích cuối cùng.
- `channel cache`: giảm churn; không coi `size` là hard cap số channel nếu chưa có cơ chế checkout timeout phù hợp.
- Tham số môi trường và starter phải tương ứng Spring Boot version; không tự dùng chung AMQP 1.0 starter với API Spring Rabbit AMQP 0.9.1.

### 10.2. Theo dõi future theo eventId

Đoạn service sau minh họa **lưu pending trước khi gửi** và xử lý kết quả bất đồng bộ. `CorrelationData.getFuture()` chứa `Confirm`; `getReturn()` chứa returned message nếu có và được framework gắn trước khi future báo ACK trong điều kiện callbacks hoạt động đúng.

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    // Chỉ dùng làm chỉ số quan sát trong LAB;
    // production cần nguồn bền/outbox.
    private final Map<String, String> pending =
            new ConcurrentHashMap<>();

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String payload) {
        CorrelationData correlation = new CorrelationData(eventId);

        // Đăng ký completion trước khi convertAndSend.
        pending.put(eventId, "PENDING_CONFIRM");

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                pending.put(eventId, "UNKNOWN");
                System.err.println("UNKNOWN id=" + eventId);
                return;
            }

            if (!confirm.isAck()) {
                pending.put(eventId, "NACK");
                System.err.println("NACK id=" + eventId
                        + " reason=" + confirm.getReason());
                return;
            }

            if (correlation.getReturn() != null) {
                pending.put(eventId, "UNROUTABLE");
                System.err.println("RETURNED id=" + eventId
                        + " reason="
                        + correlation.getReturn().getReplyText());
                return;
            }

            pending.put(eventId, "ACKED");
            System.out.println("ACK id=" + eventId);
        });

        try {
            rabbitTemplate.convertAndSend(
                    "", "lab.orders.events", payload,
                    message -> {
                        message.getMessageProperties()
                                .setMessageId(eventId);
                        return message;
                    },
                    correlation);
        } catch (RuntimeException sendFailure) {
            // Không thể suy luôn "chưa gửi":
            // lưu UNKNOWN, chuyển đội xử lý/outbox quyết định retry.
            pending.put(eventId, "UNKNOWN");
            throw sendFailure;
        }
    }
}
```

**Chú ý quan trọng về race trong ví dụ:** callback future có thể hoàn tất rất nhanh, còn `convertAndSend` có thể ném exception ở một giai đoạn không chắc chắn. Mã minh họa chỉ ghi trạng thái bằng map RAM, **chưa có state machine atomic** để giải quyết race giữa lỗi gửi, confirm và timeout. Trong production, trạng thái phải được lưu bằng outbox/version/CAS và xác định độ ưu tiên của bằng chứng khi các tín hiệu đến cùng lúc.

Nếu muốn giảm phụ thuộc callback template toàn cục, `CorrelationData.getFuture()` là cách thuận tiện để theo dõi từng event. Spring cũng hỗ trợ `RabbitTemplate.ConfirmCallback` và `ReturnsCallback`:

```java
template.setConfirmCallback((data, ack, cause) -> {
    // Xử lý ACK/NACK, data.getId() là correlation ID.
});

template.setReturnsCallback(returned -> {
    // Xử lý no-route: returned.getReplyText(), routing key...
});
```

Một `RabbitTemplate` hỗ trợ **một callback mỗi loại**, nên phải đăng ký tập trung để tránh service này ghi đè callback của service khác. Không tạo template/connection mới cho mỗi message để “có callback riêng”.

### 10.3. Spring có thể dùng returned message trước confirm

Theo [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html), khi bật cả returns và confirms, returned message được gắn vào `CorrelationData` **trước khi future hoàn tất với ACK**, theo giới hạn/điều kiện callback của framework. Nhờ đó nhánh `confirm.isAck()` có thể kiểm tra thêm `correlation.getReturn()` để không đánh dấu sự kiện không route là thành công nghiệp vụ.

**Không kết luận `ACKED` là “đã tới đúng queue nghiệp vụ” khi ứng dụng có alternate exchange**: AE có thể route message sang queue parking; từ góc độ `mandatory`, message đã có queue nhận nên không bị return.

### 10.4. Bounded pending ở Spring

Spring trừu tượng hóa channel/sequence nhưng **không tự áp tất cả chính sách giới hạn outstanding của nghiệp vụ**. Một API có thể tạo ra quá nhiều `CorrelationData`/futures hoặc outbox jobs trong lúc broker chậm.

Nên đặt quota ở **tầng producer job executor/outbox relay**, theo dõi `pending.count` và `pending.bytes`, và áp dụng backoff khi vượt ngưỡng. Callback chỉ cập nhật trạng thái/đưa sự kiện kết quả vào một hàng đợi xử lý; đừng giữ thread callback để thực hiện DB transaction nặng hoặc network RPC dài.

## 11. Transactional outbox và phân loại retry

Với nghiệp vụ quan trọng, pending map chỉ là **bộ chỉ mục tạm**; bản ghi outbox mới là **nguồn sự thật bền vững**.

Ví dụ bảng logic:

```text
outbox_events
  event_id         PRIMARY KEY
  aggregate_id
  event_type
  payload
  publish_status   NEW / IN_FLIGHT / CONFIRMED / UNKNOWN / FAILED
  attempt_count
  next_attempt_at
  last_failure
  created_at
  updated_at
```

Quy trình:

```mermaid
flowchart LR
    API["Order API"] --> DB["DB transaction:<br/>order + outbox NEW"]
    DB --> RELAY["Outbox relay"]
    RELAY -->|"Publish bounded batch"| B{"RabbitMQ"}
    B -->|"ACK, route hợp lệ"| YES["Outbox CONFIRMED"]
    B -->|"NACK / timeout / lost channel"| WAIT["UNKNOWN/RETRY"]
    WAIT -->|"Backoff + same eventId"| RELAY
    B --> Q[("Queue")]
    Q --> C["Idempotent consumer"]
```

Với mỗi event:

1. Relay lấy bản ghi `NEW/RETRY` bằng cơ chế lease/locking phù hợp.
2. Kiểm tra outstanding window trước khi publish.
3. Gửi với eventId ổn định và correlation ID theo hệ thống.
4. Confirm ACK cùng routing policy hợp lệ → đánh dấu `CONFIRMED`.
5. NACK/UNKNOWN → giữ bản ghi, đặt `next_attempt_at` với backoff/jitter.
6. Nếu retry tới broker lần nữa, consumer dựa vào **`(subscriber, eventId)`** hoặc khóa idempotency nghiệp vụ để tránh side effect trùng.

**Không gỡ outbox record khi `basicPublish` vừa trả về.** Cũng không tự tạo `eventId` mới mỗi lần retry cùng một logical event.

### 11.1. Chọn retry policy

| Loại tình huống | Hướng xử lý |
|---|---|
| Broker tạm thời unavailable | Backoff + jitter, circuit breaker, không spam reconnect |
| Confirm NACK do queue overflow `reject-publish` | Giảm tốc, giữ outbox, quan sát backlog và nguồn tải |
| Returned `NO_ROUTE` | Kiểm tra binding/routing, không retry nóng với cùng cấu hình sai |
| Exchange không tồn tại/permission denied | Lỗi topology/quyền; dừng retry vô hạn, cảnh báo sửa cấu hình |
| Confirm timeout | Unknown; giữ outbox và retry an toàn theo deadline |
| Ack confirm rồi consumer lỗi | Theo dõi ở phía consumer/retry/DLQ; không suy publisher phải gửi lại |
| Một publish fanout tới nhiều queue, một queue NACK | Có thể partial success; cần idempotency mỗi subscription |

### 11.2. Đừng retry trực tiếp trong Java confirm callback

RabbitMQ tutorial cảnh báo không nên publish lại ngay trong confirm callback của Java client vì callback thường chạy trên thread I/O; thao tác RPC/publish ở đó có thể tạo deadlock/độ trễ.

Một pattern an toàn hơn:

```text
Confirm callback
    ↓
Ghi nhận NACK, enqueue eventId (không chứa secret/payload lớn)
    ↓
Retry coordinator / outbox worker
    ↓
Đọc payload bền, kiểm tra lịch retry, backoff
    ↓
Publishing worker/channel riêng
```

Nếu queue kết quả cho retry cũng có giới hạn, phải có chính sách khi nó đầy, hoặc dựa vào outbox DB có lịch quét; đừng để sự kiện lỗi biến mất vì một `offer()` trả `false` không được kiểm tra.

## 12. Những bẫy phổ biến khi xử lý pending

### 12.1. Đăng ký map sau basicPublish

```java
channel.basicPublish(...);
outstanding.put(channel.getNextPublishSeqNo(), event);
```

Sai vì seq lúc này có thể đã tăng và confirm có thể đến trước khi map được ghi.

**Đúng:** lấy seq và `put` **trước** publish trên cùng channel.

### 12.2. ACK multiple=true chỉ xóa một message

```java
outstanding.remove(ackTag);
```

Đúng khi `multiple=false`, **sai khi `multiple=true`**. Trong trường hợp multiple, phải giải quyết tất cả sequence outstanding ≤ ackTag.

### 12.3. ACK multiple=false nhưng tự xóa mọi seq nhỏ hơn

Đây là lỗi ngược lại. Nếu ACK 10 với `multiple=false`, message 5 và 6 vẫn có thể pending; chỉ xử lý seq 10.

### 12.4. Dùng seq làm định danh toàn hệ thống

Hai channel khác nhau có thể có seq giống nhau; channel recovery tạo generation mới. Dùng map riêng từng channel/generation và eventId làm business identity.

### 12.5. Không giới hạn outstanding

Khi broker bị flow control hoặc disk alarm, pending map có thể tăng không kiểm soát. Dùng bounded window, theo dõi tuổi pending và giới hạn cả số message **lẫn bytes**.

### 12.6. Confirm ACK rồi xóa bằng chứng no-route

Một message returned có thể được confirm ACK. Cần kiểm tra return status trước khi đánh dấu publish đáp ứng điều kiện nghiệp vụ.

### 12.7. Giả định callback chạy trên publishing thread

Callback và publisher thread có thể chạy đồng thời. Dùng dữ liệu concurrent, tránh thao tác dài trong callback, và không truyền `Channel` cho nhiều publisher thread.

### 12.8. Timeout → retry vô hạn trên cùng connection lỗi

Một confirm chậm do queue disk/quorum không nên kích hoạt retry storm. Kiểm tra network, connection state, broker alarms, hàng đợi và outbox scheduling trước khi tăng concurrency.

### 12.9. Chỉ đo số ACK, không đo message đang chờ lâu nhất

ACK rate cao vẫn có thể tồn tại vài sự kiện pending lâu bất thường. Cần histogram latency, oldest pending age, timeout rate và phân nhóm theo publisher channel/workload.

### 12.10. Xóa map khi connection đóng rồi coi tất cả là FAILED chắc chắn

Khi connection mất, một số message đã được broker lưu nhưng ACK không tới. Chúng là **UNKNOWN**; giữ outbox, retry an toàn và chống trùng downstream.

## 13. Quan sát và cảnh báo

Một dashboard cho publisher bất đồng bộ nên có:

| Metric | Ý nghĩa và cách dùng |
|---|---|
| `publisher_messages_attempted_total` | Tổng lần gọi publish, không phải số logical event |
| `publisher_confirms_ack_total` | Số publish được broker ACK |
| `publisher_confirms_nack_total` | Số publish NACK |
| `publisher_returns_total` | Message không có đích cuối cùng khi mandatory |
| `publisher_outstanding_count` | Số pending chưa có confirm hiện tại |
| `publisher_outstanding_bytes` | Kích thước dữ liệu/tham chiếu đang chờ |
| `publisher_confirm_latency_seconds` | Histogram thời gian từ send đến confirm |
| `publisher_oldest_outstanding_seconds` | Tuổi pending lâu nhất |
| `publisher_confirm_timeouts_total` | Số pending vượt deadline |
| `publisher_channel_recoveries_total` | Tần suất reconnect/channel recovery |
| `publisher_window_saturation_ratio` | Outstanding / max allowed |
| `outbox_events_pending_total` | Khối lượng công việc bền chưa xác nhận publish |
| `outbox_retry_total` | Retry events theo nhóm nguyên nhân ổn định |

**Lưu ý nhãn metric:** không dùng `eventId`, `messageId` hoặc sequence làm label vì cardinality cao. Các ID này nên nằm ở log/trace được bảo vệ, không phải metric labels. Không log toàn bộ payload chứa thông tin cá nhân.

### 13.1. Theo dõi broker cùng lúc

Trên RabbitMQ cần quan sát:

- Connection/channel count, connection flow/blocked, heartbeat, shutdown.
- Queue Ready/Unacked, publish rates, confirm rates, memory/disk alarm.
- Queue type, durability, quorum leader/replica health nếu có.
- Unroutable/returned rate và topology exchanges/bindings.
- Thời gian lưu message, số lượng pending dead-letter/retry và khả năng consumer drain.

Đôi khi pending confirm tăng không phải vì publisher lỗi mà vì broker đang ghi bền, disk I/O chậm hoặc quorum queue không đạt điều kiện xác nhận.

### 13.2. Công thức capacity đơn giản

Với cửa sổ tối đa `W` outstanding và confirm latency trung bình `L` giây, throughput bị giới hạn xấp xỉ bởi:

\[
\text{Throughput window-bound} \lesssim W / L
\]

Ví dụ W=500, L=0,2 s → giới hạn theo window khoảng **2.500 message/s** nếu các yếu tố khác không nghẽn. Nếu p99 latency tăng mạnh, throughput thực tế và khả năng đạt SLA có thể kém; window không phải tham số thay thế tối ưu broker và consumer.

### 13.3. Ví dụ cảnh báo

Các ngưỡng **minh họa** (phải đo workload thực):

- Warning: outstanding đạt 70% window liên tục vài phút.
- Critical: ≥95% window, confirm timeouts tăng hoặc oldest pending vượt SLA.
- Incident: connection recovery liên tiếp, disk alarm hoặc NACK/returns tăng đột biến.
- Recovery: outstanding giảm bền vững, old pending được xử lý, outbox backlog đi xuống.

Không lấy queue Ready=0 làm bằng chứng mọi message đã được confirm; queue có thể được consumer drain rất nhanh.

## 14. Thực hành kiểm chứng bất đồng bộ

**Bối cảnh:** một ứng dụng gửi sự kiện với batch size 10, rồi tăng tải. Mục tiêu là chứng minh cơ chế outstanding map và phân biệt các outcome, không benchmark throughput tuyệt đối.

### Bài A — Quan sát pending tăng rồi giảm

1. Khởi động RabbitMQ lab và chạy Java chương trình ở Mục 7.
2. Quan sát `SEND seq=... pending=...` xen kẽ các dòng `ACK`.
3. Ghi số lượng pending lớn nhất tại thời điểm chạy.
4. Xác nhận số entry sau khi tất cả confirm đến bằng 0.
5. Dùng Management UI kiểm tra queue có chín message Ready, vì một message cố ý dùng routing key không tồn tại.

**Kết quả kỳ vọng:** 10 publishes; 10 ACK confirm; một return; 9 Ready. Nếu đang có consumer/TTL/overflow, cần điều chỉnh điều kiện lab trước khi kết luận.

### Bài B — Kiểm thử thuần thuật toán multiple

Giả sử map:

```text
{1:E1, 2:E2, 3:E3, 4:E4, 5:E5, 6:E6}
```

Hãy tự tính trạng thái sau chuỗi callback:

```text
1. ACK(tag=3, multiple=false)
2. ACK(tag=4, multiple=true)
3. NACK(tag=6, multiple=true)
```

**Đáp án giải thích:**

- Bước 1: chỉ E3 được xác nhận, pending còn 1,2,4,5,6.
- Bước 2: E1,E2,E4 được xác nhận vì tất cả seq ≤4 còn pending; E3 đã được xử lý trước đó nên không làm lại.
- Bước 3: E5,E6 bị NACK; map rỗng.
- Tổng ACK=4, NACK=2. Không đếm E3 hai lần.

Nếu bạn viết code test cho `complete(...)`, nên dựng map giả và gọi hàm tương ứng, rồi assert trạng thái và số lần callback được giải quyết.

### Bài C — Kiểm thử timeout

1. Trong một **lab cô lập**, đặt confirmation deadline ứng dụng rất thấp, ví dụ 1 ms.
2. Gửi một lô message và quan sát các message bị đánh dấu `UNKNOWN` do deadline không thực tế.
3. Vẫn kiểm tra broker/queue vì một message timed out **có thể đã được chấp nhận**.
4. Giải thích vì sao auto-retry không có idempotency có thể tạo duplicate.
5. Tăng deadline phù hợp dữ liệu latency thực tế và so sánh số timeout.

**Không** cố tạo mất kết nối trên broker production chỉ để kiểm thử.

### Bài D — Kiểm thử NACK ở queue đầy

1. Tạo classic queue riêng với `x-max-length=3` hoặc policy tương đương, `overflow=reject-publish`.
2. Không chạy consumer, gửi năm message có publisher confirms.
3. Quan sát các ACK ban đầu và NACK khi queue bắt đầu từ chối.
4. Đo pending map còn bao nhiêu sau khi nhận đầy đủ confirms.
5. Giải thích một publisher retry cần lưu sự kiện ở đâu khi NACK.

Kết quả cụ thể còn phụ thuộc topology và concurrency; không ép code retry ngay trong confirm callback.

### Bài E — Phân biệt confirm ACK và basic.return

1. Đăng ký cả confirm listener và return listener, bật `mandatory=true`.
2. Gửi vào queue có thật qua default exchange.
3. Gửi vào routing key không có queue.
4. Ghi return + confirm của từng eventId.
5. Kết luận: return xảy ra đối với no-route, nhưng broker có thể ACK cả hai publishes.

### Bài F — Kiểm thử recovery

1. Trong môi trường thử chuyên biệt, gửi batch lớn và tạo một sự cố mạng/ngắt broker khi vẫn còn pending.
2. Đối chiếu outstanding trước sự cố với publisher logs và outbox.
3. Xác nhận không trộn seq của channel cũ với channel mới.
4. Retry eventId cũ theo policy, rồi kiểm tra consumer idempotency khi message trùng.
5. Ghi lại kịch bản mà ACK có thể bị mất nhưng broker đã giữ message.

**Không** diễn tập ngắt connection/volume trên broker chia sẻ hoặc cluster production nếu chưa có kế hoạch bảo đảm dịch vụ.

## 15. Câu hỏi tự kiểm tra

1. Vì sao `basicPublish` trả về không chứng minh broker đã chấp nhận message?
2. Khi nào cần gọi `confirmSelect()`, và nó có phạm vi connection hay channel?
3. Vì sao phải gọi `getNextPublishSeqNo()` và đăng ký pending trước `basicPublish`?
4. Nếu ACK(tag=20, multiple=false), có được xóa mọi pending có seq ≤20 không?
5. Nếu NACK(tag=20, multiple=true), cần xử lý bao nhiêu pending?
6. Confirm callback Java chạy trên thread nào và vì sao không nên publish lại trực tiếp bên trong?
7. Một message `mandatory=true` nhận `basic.return` rồi confirm ACK. Publisher có nên đánh dấu nghiệp vụ “đã vào queue đích” không?
8. Khi mất kết nối và chưa nhận ACK, có thể nói chắc message đã mất không?
9. Vì sao mỗi publisher channel phải có pending map riêng hoặc channel-generation key?
10. Bounded outstanding window bảo vệ tài nguyên nào? Điều gì xảy ra khi không có limit?
11. Có thể dùng seq publisher để ACK consumer delivery không?
12. `CorrelationData.getFuture()` ở Spring giúp giải quyết điều gì mà không phải tự quản lý seq?
13. Vì sao `getReturn()` cần được kiểm tra khi tương quan với confirm?
14. NACK do một queue đầy trong fanout có chứng minh mọi queue khác chưa nhận message không?
15. Khi nào nên giữ outbox event ở trạng thái `UNKNOWN` thay vì `FAILED`?
16. Vì sao consumer idempotency vẫn cần ngay cả khi publisher confirms đã bật?

## 16. Checklist cho hệ thống thật

- [ ] Bật confirms trên **đúng publisher channel**, không bật mỗi message.
- [ ] Tương quan `channel-generation + sequence → eventId` hoặc dùng `CorrelationData` ở Spring.
- [ ] Đăng ký pending trước khi publish để không bỏ lỡ ACK nhanh.
- [ ] ACK/NACK được xử lý đúng cả `multiple=false` lẫn `multiple=true`.
- [ ] Không giả định confirmations luôn đúng thứ tự publish.
- [ ] Confirm callback không làm blocking RPC, không publish lại trên chính callback thread.
- [ ] Có giới hạn outstanding count và bytes, cùng chính sách khi window đầy.
- [ ] Theo dõi latency p50/p95/p99, pending hiện tại, pending lâu nhất và timeout.
- [ ] NACK, returns, timeout, channel close và reconnect được phân loại khác nhau.
- [ ] Không đánh đồng publisher ACK với consumer ACK hoặc business completion.
- [ ] Khi bật mandatory, đã kiểm thử no-route và xử lý returns.
- [ ] Khi dùng alternate exchange, đã kiểm tra queue parking và không coi “không return” là đúng queue nghiệp vụ.
- [ ] Message quan trọng có outbox/source bền; pending RAM chỉ là cache.
- [ ] Retry giữ eventId ổn định, có backoff/jitter và idempotency downstream.
- [ ] Channel recovery có generation mới; outstanding cũ được đánh dấu UNKNOWN hợp lý.
- [ ] Có cảnh báo broker flow control, disk/memory alarms và quorum/queue health.
- [ ] Không log payload nhạy cảm hay đưa eventId vào high-cardinality metric labels.
- [ ] Có quy trình graceful shutdown và replay kiểm soát, không xóa pending âm thầm.

## 17. Tổng kết và tài liệu tham khảo

**Bốn điểm cần nhớ:**

1. **Outstanding publisher confirms là danh sách những lần publish chưa có ACK/NACK**, không phải danh sách message “chắc chắn chưa đến broker”. Để tin cậy, cần giữ tương quan eventId, channel và sequence.
2. **`multiple=true` xác nhận/từ chối toàn bộ những sequence outstanding ≤ tag** trên cùng channel; `multiple=false` chỉ tác động một sequence. Phải tránh double-complete và mất entry.
3. **Async confirms mang lại hiệu quả khi đi cùng bounded window, timeout/recovery và outbox**. Nếu bỏ qua những phần này, ứng dụng có thể mất dữ liệu hoặc tràn bộ nhớ dù đã bật confirms.
4. **Confirm ACK, basic.return và consumer ACK phản ánh các mốc khác nhau**. Chỉ một xác nhận ở broker không tự chứng minh message đã được xử lý nghiệp vụ đúng một lần.

Tài liệu kỹ thuật chính thức:

1. [RabbitMQ Tutorial #7 — Reliable Publishing with Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): `getNextPublishSeqNo`, outstanding map, single/multiple callbacks, async confirm strategies.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): sequence/tag semantics, ordering, publisher-confirm ACK/NACK và giới hạn bảo đảm.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): streaming confirms, channel recovery, mandatory returns, publisher flow control.
4. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel thread safety, callbacks, automatic recovery.
5. [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): kết nối mất, độ bền và cách ứng dụng phải xử lý retry/idempotency.
6. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): xác nhận publish, queue replication và data safety.
7. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow `reject-publish` và publisher NACK.
8. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, returns và `CorrelationData.getFuture()`.
9. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): channel cache và vòng đời connection.

Một publisher đáng tin cậy **không chỉ gửi message**, mà còn **biết message nào vẫn đang chờ xác nhận, xử lý đúng outcome và bảo toàn nguồn công việc khi kết quả không chắc chắn**. Nền tảng này giúp thiết kế các hệ RabbitMQ có thể chịu lỗi mạng, broker restart, queue đầy và tải lớn mà không dựa vào giả định sai về việc publish đã thành công.
