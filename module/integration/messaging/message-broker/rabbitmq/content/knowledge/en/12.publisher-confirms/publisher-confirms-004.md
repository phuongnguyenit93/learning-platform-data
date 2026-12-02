# Chờ xác nhận theo lô và xử lý khi một phần lô thất bại trong RabbitMQ

## 1. Mục tiêu bài học và vấn đề thực tế

Trong chương **Xác nhận xuất bản** của RabbitMQ, chúng ta xét một tình huống rất thường gặp: **Order Service** cần phát 1.000 sự kiện `orders.created` từ database sang RabbitMQ. Nếu gọi `basic.publish` từng lần rồi chờ broker xác nhận từng message, throughput có thể thấp do số lượt chờ mạng. Để tăng hiệu quả, ứng dụng gửi một **lô** message trước và chỉ **chờ publisher confirms một lần cho cả lô**.

Cách này tiết kiệm thời gian chờ, nhưng làm xuất hiện câu hỏi quan trọng:

> Khi một batch gồm 100 message nhận kết quả không thành công hoặc hết thời gian chờ, có chắc cả 100 message đều thất bại và có thể gửi lại tất cả không?

**Không.** RabbitMQ publisher confirms hoạt động theo **từng publish**, có thể xác nhận đồng thời bằng cờ `multiple`. Một batch do ứng dụng tự gom **không phải transaction nguyên tử**. Một số message có thể đã được chấp nhận, một số bị NACK, một số chưa có confirm do đứt kết nối hoặc timeout. Gửi lại toàn bộ lô sẽ có nguy cơ tạo **message trùng**.

Bài này thuộc module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, phục vụ xây dựng hệ thống nhắn tin bất đồng bộ qua exchange, queue và binding, dùng Java hoặc Spring AMQP, kết hợp publisher confirms, consumer acknowledgements, retry/dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

1. Giải thích **publisher confirm ACK/NACK**, sequence number và cờ `multiple` trên từng AMQP channel.
2. So sánh **chờ từng message**, **chờ theo batch** và **xử lý confirm bất đồng bộ**.
3. Sử dụng `confirmSelect`, `waitForConfirms` và `waitForConfirmsOrDie` đúng ngữ nghĩa.
4. Phân biệt **NACK đã biết**, **timeout**, **mất channel/connection** và **unroutable message**.
5. Xác định **đã xác nhận / bị từ chối / chưa rõ kết quả** ở cấp từng event.
6. Viết Java client theo dõi publish sequence và xử lý `multiple=true` đúng cách.
7. Dùng Spring AMQP `CorrelationData`, publisher confirms/returns để lấy kết quả theo từng event.
8. Kết hợp **outbox, idempotency và retry có giới hạn** để phục hồi khi một phần batch thất bại.
9. Tuning batch size, thời gian chờ và số lượng message inflight dựa trên benchmark thay vì phỏng đoán.

> **Phạm vi:** Các lệnh `basic.publish`, `confirm.select`, `basic.ack`, `basic.nack` và `basic.return` được giải thích theo **RabbitMQ AMQP 0-9-1**. Không đồng nhất các API này với AMQP 1.0 hoặc RabbitMQ Stream Protocol.

## 2. Publisher confirm thực sự xác nhận điều gì?

Một publisher gửi message tới **exchange**. Exchange dựa trên routing key và binding để route tới một hoặc nhiều queue. Khi publisher bật **confirm mode** trên channel, broker trả kết quả bất đồng bộ cho các publish trên channel đó:

- **ACK của publisher confirm:** Broker đã hoàn thành trách nhiệm xử lý publish theo ngữ nghĩa xác nhận của RabbitMQ và các queue đích liên quan.
- **NACK của publisher confirm:** Broker không thể xử lý xác nhận publish thành công trong một tình huống lỗi, thường hiếm hơn ACK trong vận hành bình thường.
- **Chưa nhận confirm:** Có thể broker đang xử lý, connection mất, client timeout hoặc kết quả đã được broker xử lý nhưng không đến được publisher.

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant X as RabbitMQ Exchange
    participant Q as Billing Queue
    participant C as Billing Consumer
    P->>X: basic.publish #1
    X->>Q: Route và enqueue
    Q-->>X: Queue xác nhận theo ngữ nghĩa lưu trữ
    X-->>P: Publisher confirm ACK #1
    Q-->>C: basic.deliver
    C->>C: Validate và commit DB
    C->>Q: Consumer basic.ack
```

**Confirm ACK không đồng nghĩa consumer đã xử lý message.** ACK trong confirm mode là **broker → publisher**, còn consumer acknowledgement là **consumer → broker** và xảy ra độc lập.

### 2.1. Confirm và độ bền

Tính bền vững của message còn phụ thuộc queue type, queue durability, message delivery mode, chính sách lưu trữ và cluster:

| Thành phần | Vai trò | Không thay thế cho |
| --- | --- | --- |
| Exchange/binding | Định tuyến đến queue | Queue tồn tại và có đường route hợp lệ |
| Durable queue | Khôi phục định nghĩa queue qua restart; queue type có ngữ nghĩa lưu trữ riêng | Persistent message, publisher confirm |
| Persistent message | Yêu cầu lưu message theo ngữ nghĩa persistence | ACK consumer hoặc xử lý nghiệp vụ |
| Publisher confirm | Cho publisher biết broker đã xử lý lần publish đến đâu | Consumer ACK hoặc xác nhận business |
| Consumer ACK | Consumer xác nhận một delivery đã xử lý | Publisher confirm hoặc idempotency |
| Quorum queue | Nhân bản message theo quorum khi được cấu hình và vận hành đúng | Backup, retry, business transaction |

Không nên viết “cứ có publisher confirm ACK là tuyệt đối không bao giờ mất dữ liệu”. Sự cố mất toàn bộ lưu trữ, sai topology, route sang queue không như mong đợi hoặc xóa tài nguyên vẫn là những rủi ro riêng.

### 2.2. Confirm ACK không chứng minh route thành công

Một message gửi vào **exchange tồn tại nhưng không có binding phù hợp** có thể **vẫn nhận publisher confirm ACK**, ngay cả khi không queue nào nhận và message bị drop.

Để phát hiện **unroutable**, dùng `mandatory=true` và đăng ký `basic.return`, hoặc một alternate exchange/đường quan sát có chủ đích. RabbitMQ gửi `basic.return` trước publisher confirm cho mandatory publish không định tuyến được; ứng dụng phải ghép cả hai tín hiệu trước khi kết luận event đã tới đúng đích.

**NACK confirm khác NO_ROUTE return**:

- NACK confirm: broker không thể xác nhận lần publish thành công.
- Basic.return: broker xử lý một publish mandatory nhưng **không tìm được tuyến** (theo điều kiện alternate exchange).
- Consumer NACK: consumer từ chối **delivery đã vào queue**, không phải kết quả lần publish.

## 3. Batch confirms là gì — và không phải là gì?

Một **batch** là nhóm publish do **ứng dụng** định nghĩa, chẳng hạn các event có ID từ `evt-1001` đến `evt-1100`.

```text
Bước 1: confirmSelect()
Bước 2: publish event 1
Bước 3: publish event 2
...
Bước 101: publish event 100
Bước 102: waitForConfirms(timeout)
Bước 103: xử lý kết quả batch
```

**Gửi theo lô** giúp giảm số lần thread publisher phải chờ broker trước khi gửi message tiếp theo. Nó **không** biến 100 lệnh `basic.publish` thành một thao tác “tất cả hoặc không gì cả”.

| Phát biểu | Đúng/sai | Giải thích |
| --- | --- | --- |
| “100 publish được gom thành một transaction AMQP” | **Sai** | Publisher confirm không phải AMQP transaction |
| “Một ACK cho `multiple=true` có thể xác nhận nhiều publish” | **Đúng** | Các sequence chưa xác nhận đến mốc tag được ACK |
| “Batch wait thành công cho biết mọi publish thuộc batch đã được ACK” | **Đúng, trong phạm vi publishes đang chờ trên channel đó** | Không chứng minh consumer đã hoàn thành |
| “Batch wait thất bại nghĩa là cả batch bị từ chối” | **Sai** | Có thể ACK một phần, NACK một phần, hoặc chưa rõ |
| “Timeout có nghĩa broker chắc chắn chưa nhận event” | **Sai** | Confirm có thể bị trễ/mất sau khi broker đã xử lý |
| “Có thể tự động retry cả batch và chắc chắn không trùng” | **Sai** | Batch cũ có thể đã được xử lý một phần |
| “Unroutable mandatory return được thay bằng confirm NACK” | **Sai** | Return và confirm là hai loại tín hiệu |
| “Một batch có thể chứa nhiều routing key/queue đích” | **Đúng** | Confirm gắn với publish, không gắn với một queue duy nhất |

### 3.1. Không dùng AMQP transactions như một phép thay thế trực tiếp

RabbitMQ hỗ trợ giao thức AMQP transactions (`tx.select`/`tx.commit`), nhưng transaction mode và publisher confirm mode là hai cách tiếp cận khác nhau, không bật đồng thời trên một channel. Transaction cũng không tương đương transaction phân tán giữa RabbitMQ và database nghiệp vụ.

Để nâng throughput với tính minh bạch về trạng thái từng event, **publisher confirms** thường là lựa chọn phù hợp hơn. Nếu cần một nguồn sự thật phát sự kiện cùng giao dịch DB, kết hợp **transactional outbox**, chứ không giả định batch confirms tạo ra exactly-once.

## 4. Ba chiến lược chờ publisher confirms

RabbitMQ Java client có ba cách triển khai phổ biến:

### 4.1. Chiến lược A — Chờ riêng từng message

```java
channel.confirmSelect();

for (OrderEvent event : events) {
    channel.basicPublish(
        "orders.events",
        "orders.created",
        true,
        properties(event),
        encode(event));
    channel.waitForConfirmsOrDie(5_000);
}
```

**Ưu điểm:** Dễ hiểu, khi chờ thất bại phạm vi điều tra thường là publish vừa gửi; không cần tracker phức tạp.

**Nhược điểm:** Thread đợi một round trip/confirm cho từng message. Với hàng nghìn message, throughput có thể thấp dù broker vẫn còn nhiều năng lực nhận.

### 4.2. Chiến lược B — Gửi `N` message rồi chờ cả batch

```java
channel.confirmSelect();

for (OrderEvent event : batch) {
    channel.basicPublish(
        "orders.events",
        "orders.created",
        true,
        properties(event),
        encode(event));
}

channel.waitForConfirmsOrDie(10_000);
```

**Ưu điểm:** Tận dụng việc pipeline các publish; chi phí chờ ít hơn so với từng message, khá dễ bổ sung vào code hiện có.

**Nhược điểm lớn:** Kết quả chờ thành công nói tất cả được confirm, nhưng khi có NACK/timeout, API đồng bộ **không cung cấp danh sách đầy đủ các event ACK và event NACK**. Nếu yêu cầu retry đúng từng event, cần theo dõi sequence qua listener hoặc dùng hướng bất đồng bộ.

### 4.3. Chiến lược C — Confirm bất đồng bộ và theo dõi từng message

Đăng ký hai confirm callbacks trên channel:

```java
channel.confirmSelect();

channel.addConfirmListener(
    (sequenceNumber, multiple) -> onAck(sequenceNumber, multiple),
    (sequenceNumber, multiple) -> onNack(sequenceNumber, multiple)
);
```

Ứng dụng duy trì bản đồ `sequenceNumber → eventId` hoặc đối tượng trạng thái. Nó có thể tiếp tục publish trong khi broker gửi ACK/NACK; đồng thời cần giới hạn **số message inflight** để tránh memory growth và quá tải.

### So sánh

| Chiến lược | Độ phức tạp | Throughput tương đối | Biết event nào thất bại? | Phù hợp |
| --- | --- | --- | --- | --- |
| Mỗi message chờ một confirm | Thấp | Thường thấp | Phạm vi nhỏ, nhưng timeout vẫn không chắc chắn | Demo, publish hiếm |
| Gửi theo batch rồi đồng bộ chờ | Trung bình | Tốt hơn | **Không trực tiếp** từ kết quả batch fail | Batch job vừa/nhỏ chấp nhận đối soát |
| Async confirm + outstanding map | Cao hơn | Có thể cao | **Có** đối với ACK/NACK đã nhận; timeout vẫn UNKNOWN | Outbox, high-throughput publisher |
| Spring correlated confirms | Trung bình–cao | Có thể pipeline nhiều publish | Có theo `CorrelationData`; cần xử lý returns và timeout | Spring Boot production |

**Lựa chọn theo nhu cầu**, không lấy batch size hoặc mô hình callback từ một service khác làm con số mặc định.

## 5. Chờ đồng bộ: `waitForConfirms` và `waitForConfirmsOrDie`

Trước khi publish bằng confirm mode, **phải gọi `confirmSelect()` trên đúng channel**.

### 5.1. `waitForConfirms(timeout)`

```java
channel.confirmSelect();

// Publish một hoặc nhiều message...

boolean allAcked = channel.waitForConfirms(10_000);

if (allAcked) {
    System.out.println("Mọi publish đang chờ đã được ACK");
} else {
    System.err.println("Có ít nhất một publish bị NACK");
}
```

Ý nghĩa:

- `true`: các publish đang outstanding thuộc lượt chờ đã được broker ACK.
- `false`: có **ít nhất một** publisher confirm NACK trong nhóm đang chờ.
- Exception/timeout/channel shutdown: không thể xác nhận toàn bộ bằng lời gọi đó; cần phân loại các trạng thái **chưa biết**.

**Quan trọng:** `false` **không cho biết event nào NACK**. Nó không hứa “cả batch thất bại”.

### 5.2. `waitForConfirmsOrDie(timeout)`

```java
try {
    channel.waitForConfirmsOrDie(10_000);
    System.out.println("All outstanding publishes confirmed");
} catch (Exception failedOrUnknown) {
    // Không thể kết luận mọi event đều không tới broker.
    // Lưu batch/event IDs để đối soát và retry an toàn.
    recordUnknownOrFailedBatch(failedOrUnknown);
}
```

`waitForConfirmsOrDie` giúp dễ biểu diễn “thành công hoặc ném lỗi” thay vì boolean, nhưng **không biến batch thành transaction** và không cung cấp bảng kết quả per message khi lỗi. Hãy kiểm tra channel còn sống không trước khi dùng lại; một số tình huống lỗi/nack có thể làm channel bị đóng theo API client.

Nếu ứng dụng cần phân loại chuẩn từng event, đừng chỉ dựa vào `catch(Exception) { retryEntireBatch(); }`.

### 5.3. Một điều dễ bỏ sót: wait theo **channel**, không theo danh sách Java

Phương thức wait theo các publish chưa được xác nhận trên **channel đó**. Nó không nhận danh sách `eventId` mà ứng dụng gọi là batch.

Nếu nhiều thread cùng publish trên một channel trong lúc thread khác `waitForConfirms`, ranh giới “batch A” và “batch B” có thể bị trộn. RabbitMQ Java client khuyến nghị không dùng chung một channel để publish đồng thời một cách không kiểm soát; các frame có thể interleave và confirm correlation khó chính xác.

**Thiết kế hợp lý:** Một publish owner/thread sử dụng một channel tại một thời điểm, hoặc cấp mỗi publisher worker một channel riêng; mỗi channel có sequence numbers và outstanding map **của riêng nó**.

## 6. Khi một phần batch thất bại: trạng thái nào thực sự biết được?

Giả sử batch có 8 event với các sequence numbers 201–208. Tình huống minh họa:

```text
Sequence        201  202  203  204  205  206  207  208
Event            A    B    C    D    E    F    G    H
Broker confirm  ACK  ACK  NACK ACK  ACK  ---  ---  ---
```

`---` nghĩa là publisher **chưa nhận confirm**, chứ **không chứng minh broker chưa xử lý**.

Một bộ phân loại đúng:

| Event | Tín hiệu đã nhận | Trạng thái publish | Quyết định gợi ý |
| --- | --- | --- | --- |
| A, B, D, E | Confirm ACK | `BROKER_ACKED` | Không retry chỉ vì batch có lỗi; kiểm tra returns nếu mandatory |
| C | Confirm NACK | `BROKER_NACKED` | Retry có kiểm soát từ nguồn dữ liệu bền |
| F, G, H | Hết hạn chờ/chưa có confirm | `UNKNOWN` | Đối soát/retry theo ID ổn định và consumer idempotency |
| Event đã `basic.return` nhưng confirm ACK | Return + ACK | `UNROUTABLE` | Sửa topology; không coi là gửi thành công |

**Ba loại không được trộn:**

- **NACK:** broker đã gửi tín hiệu xác nhận âm.
- **UNKNOWN:** chưa có bằng chứng đáng tin cậy về kết quả. Có thể đã được broker chấp nhận.
- **UNROUTABLE:** đã biết không có queue phù hợp dù confirm có thể ACK.

### 6.1. Vì sao `waitForConfirms` trả false vẫn có message thành công?

Broker gửi ACK/NACK theo publish sequence. Một `waitForConfirms` đồng bộ tổng hợp kết quả thành **một boolean**, nên mất thông tin per message. Nó không rollback các publish đã được ACK khi một publish khác bị NACK.

**Không có “batch-level rollback”**: RabbitMQ không tự lấy message đã route vào Billing queue trở ra chỉ vì event thứ 3 trong batch bị NACK.

### 6.2. Vì sao timeout không thể dùng làm bằng chứng thất bại?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant Q as Billing queue
    P->>R: publish event G
    R->>Q: Enqueue event G
    R--xP: Confirm ACK bị mất cùng connection
    Note over P: Timeout: trạng thái UNKNOWN
    P->>R: Retry event G sau reconnect
    R->>Q: Enqueue event G lần nữa
    Note over Q: Có thể có hai bản cùng eventId
```

Nếu client retry sau timeout, có thể có message trùng. Đây không phải lỗi của RabbitMQ: **publisher không thể phân biệt “broker chưa xử lý” với “broker đã xử lý nhưng ACK bị mất” chỉ từ timeout**.

Để đảm bảo nghiệp vụ:

1. Duy trì **eventId** không thay đổi giữa các lần gửi.
2. Lưu trạng thái phát trong **outbox/database** trước khi publish.
3. Retry với backoff, giới hạn và quan sát.
4. Consumer ghi nhận `eventId` đã xử lý và **idempotent**.
5. Không tạo `eventId` mới cho bản retry của cùng một sự kiện nếu mục đích là dedupe.

## 7. Publisher sequence number và cờ `multiple`

Khi gọi `confirmSelect()`, publisher confirms dùng các **sequence numbers** trên **mỗi AMQP channel**. Trước khi gửi publish, RabbitMQ Java client cung cấp:

```java
long nextSequence = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, true, properties, body);
```

`getNextPublishSeqNo()` cho biết sequence number của **publish kế tiếp trên channel trong confirm mode**. Thông thường dùng nó để lưu liên hệ:

```text
channel ID / generation + publishSeqNo → eventId
```

Không dùng một biến sequence toàn JVM cho nhiều channel. Sau khi channel được tạo lại khi reconnect, **sequence space bắt đầu mới** và phải khởi tạo tracker mới/đánh dấu những publish cũ chưa confirm là UNKNOWN.

### 7.1. ACK/NACK một publish

RabbitMQ có thể gửi:

```text
basic.ack(deliveryTag=205, multiple=false)
```

Ở đây `deliveryTag` trên **publisher confirm channel** là publish sequence number, **không phải delivery tag của consumer**. Khi `multiple=false`, chỉ event có sequence 205 được xác nhận.

### 7.2. ACK/NACK nhiều publish

RabbitMQ có thể gửi:

```text
basic.ack(deliveryTag=205, multiple=true)
```

Nghĩa là **xác nhận tất cả các publish còn outstanding có sequence ≤ 205 trên channel đó**. Không phải “ACK riêng message 205 năm lần”.

Ví dụ outstanding map:

```text
{201:A, 202:B, 203:C, 204:D, 205:E, 206:F}

ACK tag=205, multiple=true
→ lấy ra {201:A, 202:B, 203:C, 204:D, 205:E}
→ outstanding còn {206:F}
```

Ngược lại, NACK với `multiple=true` có thể đánh dấu một **dải** outstanding là NACK.

**Chỉ tác động các entry còn outstanding**: nếu 202 trước đó đã ACK riêng thì không xử lý/dedupe nó lần hai. Vì thế dùng một cấu trúc map có xóa atomically, không chỉ tính `lastAckedSeq + 1` trong mọi trường hợp.

### 7.3. Thứ tự confirm không nhất thiết trùng thứ tự publish

Broker có thể gửi confirm **không theo thứ tự gửi** khi các publish được xử lý khác nhau bởi queue/replication/storage. Mô hình callback phải hỗ trợ tag đơn lẻ và `multiple`, không giả định “nhận ACK 205 tức là tất cả trước đó ACK” khi `multiple=false`.

**Không kết luận dựa vào các số tag thiếu**: broker có thể dùng multiple ACK, và handler cần xử lý dải tương ứng.

## 8. Java client — ví dụ đồng bộ chờ theo batch

Ví dụ đầu tiên tạo topology lab riêng và gửi 30 message theo ba batch, mỗi batch 10 message. Nó cho thấy ưu điểm của một lần chờ cho nhiều publish và các nhánh **ALL_ACKED / NACK_IN_BATCH / UNKNOWN**.

Để cô lập lab, dùng exchange tên ngẫu nhiên và một **exclusive, non-durable queue do server đặt tên**. Các thông điệp lab chỉ dùng cho thử nghiệm, không phải cấu hình giữ dữ liệu nghiệp vụ thật.

### 8.1. Maven

Ví dụ dependency trong dự án Java 17+:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Sử dụng phiên bản ổn định, tương thích và đã được kiểm tra theo chính sách dự án. Chương trình giả định RabbitMQ đang lắng nghe ở `localhost:5672`; nếu dùng credentials/vhost khác, cấu hình `ConnectionFactory` tương ứng.

### 8.2. Code Java có ranh giới batch rõ ràng

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public class SynchronousBatchConfirmDemo {

    record Event(String id, byte[] body) {}

    static List<Event> newBatch(int batchNumber, int size) {
        List<Event> events = new ArrayList<>();
        for (int i = 0; i < size; i++) {
            String id = "batch-" + batchNumber + "-event-" + i;
            events.add(new Event(
                    id,
                    ("{\"eventId\":\"" + id + "\"}")
                            .getBytes(StandardCharsets.UTF_8)));
        }
        return events;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection("batch-confirm-lab");
             Channel channel = connection.createChannel()) {

            String exchange = "lab.confirm."
                    + UUID.randomUUID().toString().replace("-", "");
            String queue = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, false);
            channel.queueBind(queue, exchange, "orders.created");

            // Bật confirm mode TRƯỚC khi publish.
            channel.confirmSelect();

            try {
                for (int batchNo = 1; batchNo <= 3; batchNo++) {
                    List<Event> batch = newBatch(batchNo, 10);

                    for (Event event : batch) {
                        com.rabbitmq.client.AMQP.BasicProperties props =
                                new com.rabbitmq.client.AMQP.BasicProperties
                                        .Builder()
                                        .messageId(event.id())
                                        .contentType("application/json")
                                        .build();

                        channel.basicPublish(
                                exchange,
                                "orders.created",
                                true, // mandatory
                                props,
                                event.body());
                    }

                    // Chỉ chờ MỘT LẦN cho 10 publish đã gửi.
                    try {
                        boolean allAcked = channel.waitForConfirms(10_000);

                        if (allAcked) {
                            System.out.println(
                                    "Batch " + batchNo + ": ALL_ACKED");
                        } else {
                            // Không biết event nào NACK chỉ từ boolean này.
                            System.err.println(
                                    "Batch " + batchNo + ": NACK_IN_BATCH");
                            // Production: giữ từng event để đối soát.
                            break;
                        }
                    } catch (Exception unknown) {
                        System.err.println(
                                "Batch " + batchNo + ": UNKNOWN, cause="
                                + unknown);
                        // Không retry toàn batch mù quáng.
                        break;
                    }
                }
            } finally {
                // Chỉ xóa đúng exchange lab do chương trình tạo.
                if (channel.isOpen()) {
                    channel.exchangeDelete(exchange);
                }
            }
        }
    }
}
```

**Trong trường hợp bình thường**, ba batch đều `ALL_ACKED`. Không thể gây NACK confirm một cách đáng tin cậy chỉ bằng cách gửi routing key sai: một publish **unroutable vẫn có thể nhận ACK**. Phần xử lý NACK và UNKNOWN được viết để minh họa, nhưng cần fault injection/điều kiện lỗi broker để thấy chúng.

**Hạn chế có chủ ý của ví dụ:**

- Queue lab là non-durable. `ALL_ACKED` không có nghĩa queue/message sống qua restart.
- Code dùng `mandatory=true` nhưng **chưa đăng ký return listener**, vì routing key đã được bind sẵn. Trong production phải xử lý returns nếu cần bảo đảm có queue nhận.
- Khi code in `NACK_IN_BATCH`, **không đủ thông tin per event** để retry chọn lọc; phần sau trình bày tracker chi tiết.
- Không dùng `System.out.println` làm kho lưu trạng thái gửi của event nghiệp vụ.
- Không chạy lab trên production; queue/exchange ở vhost riêng giảm tác động đến dữ liệu thật.

### 8.3. Nếu dùng `waitForConfirmsOrDie`

Thay đoạn gọi `waitForConfirms` bằng:

```java
try {
    channel.waitForConfirmsOrDie(10_000);
    // Chỉ kết luận: mọi publish outstanding đã được ACK.
} catch (Exception failedOrUnknown) {
    // Một phần có thể đã ACK; không mặc định retry tất cả.
    // Ghi event IDs và chuyển sang đối soát/retry có idempotency.
}
```

`OrDie` tiện cho code tuyến tính, nhưng thông tin per-event lúc lỗi **không phong phú hơn** boolean của `waitForConfirms`. Trong hệ thống yêu cầu phân loại thất bại chính xác, dùng confirm callbacks/`CorrelationData` là hướng phù hợp.

## 9. Java client — tracker per-message cho batch không nguyên tử

Muốn phân biệt chính xác những publish **đã nhận ACK/NACK**, cần theo dõi từ trước khi gửi.

Một tracker điển hình có:

- `ConcurrentNavigableMap<Long, Pending> outstanding`: sequence number → event đang chờ confirm.
- `Map<String, Pending> byEventId`: event ID → trạng thái tổng hợp, kể cả return.
- `ConfirmCallback` cho ACK và NACK.
- `ReturnListener` để đánh dấu **unroutable** khi `mandatory=true`.
- `CountDownLatch`/`CompletableFuture` hoặc cơ chế khác để chờ đến hạn xử lý batch.
- Timeout và recovery: chỉ những event còn `PENDING` được gắn `UNKNOWN`, **không đánh đồng với NACK**.

### 9.1. Cấu trúc trạng thái

```text
PENDING
   ├── broker confirm ACK ──► ACKED
   ├── broker confirm NACK ─► NACKED
   └── timeout/disconnect ──► UNKNOWN

Flag độc lập:
  returned = true nếu nhận basic.return

Kết luận cuối:
  ACKED + returned=false → broker confirmed, có route theo tín hiệu return
  ACKED + returned=true  → UNROUTABLE, cần sửa route
  NACKED                 → retry có kiểm soát
  UNKNOWN                → retry/đối soát an toàn, có thể trùng
```

Nên lưu **event ID ổn định** ở database/outbox. Trạng thái RAM của tracker chỉ phục vụ một phiên publish. Khi JVM chết, phải dựng lại các event cần xử lý từ nguồn dữ liệu bền.

### 9.2. Ví dụ Java async confirm phân loại từng event

Ví dụ dưới dùng **một publish thread** và một channel. Callbacks của Java client có thể chạy trên dispatcher thread khác, nên cấu trúc dữ liệu phải thread-safe và callback không được làm I/O/transaction nặng.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public class AsynchronousBatchConfirmDemo {

    enum Status { PENDING, ACKED, NACKED, UNKNOWN }

    static final class Pending {
        final long sequence;
        final String eventId;
        final AtomicReference<Status> status =
                new AtomicReference<>(Status.PENDING);
        final AtomicBoolean returned = new AtomicBoolean(false);

        Pending(long sequence, String eventId) {
            this.sequence = sequence;
            this.eventId = eventId;
        }
    }

    private static void complete(
            ConcurrentNavigableMap<Long, Pending> outstanding,
            long sequence, boolean multiple, boolean ack,
            CountDownLatch latch) {

        // Với multiple=true, ACK/NACK tất cả entry CHƯA xác nhận
        // có sequence <= mốc broker gửi trên channel.
        if (multiple) {
            for (Map.Entry<Long, Pending> entry
                    : outstanding.headMap(sequence, true).entrySet()) {

                if (outstanding.remove(
                        entry.getKey(), entry.getValue())) {
                    entry.getValue().status.compareAndSet(
                            Status.PENDING,
                            ack ? Status.ACKED : Status.NACKED);
                    latch.countDown();
                }
            }
        } else {
            Pending pending = outstanding.remove(sequence);

            if (pending != null) {
                pending.status.compareAndSet(
                        Status.PENDING,
                        ack ? Status.ACKED : Status.NACKED);
                latch.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> eventIds = new ArrayList<>();
        for (int i = 0; i < 20; i++) {
            eventIds.add("evt-" + i);
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        // Giả định exchange orders.events đã được provision,
        // queue/binding cho orders.created cũng đã sẵn sàng.
        try (Connection connection = factory.newConnection("async-confirm");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            ConcurrentNavigableMap<Long, Pending> outstanding =
                    new ConcurrentSkipListMap<>();
            Map<String, Pending> byEventId =
                    new ConcurrentHashMap<>();

            CountDownLatch latch = new CountDownLatch(eventIds.size());

            channel.addConfirmListener(
                    (sequence, multiple) -> complete(
                            outstanding, sequence, multiple, true, latch),
                    (sequence, multiple) -> complete(
                            outstanding, sequence, multiple, false, latch)
            );

            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {

                        String id = properties.getMessageId();
                        Pending p = byEventId.get(id);

                        if (p != null) {
                            p.returned.set(true);
                        }

                        System.err.println("BASIC.RETURN id=" + id
                                + " code=" + replyCode
                                + " reason=" + replyText);
                    });

            // Chỉ có MỘT thread thực hiện getNextPublishSeqNo
            // và basicPublish trên channel này.
            for (String eventId : eventIds) {
                long seq = channel.getNextPublishSeqNo();
                Pending p = new Pending(seq, eventId);

                outstanding.put(seq, p);
                byEventId.put(eventId, p);

                AMQP.BasicProperties properties =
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
                            true,
                            properties,
                            body);
                } catch (Exception sendError) {
                    // Publish may have reached broker or not.
                    // Không tiếp tục gửi trên channel không chắc chắn.
                    p.status.compareAndSet(
                            Status.PENDING, Status.UNKNOWN);
                    outstanding.remove(seq, p);
                    latch.countDown();
                    System.err.println(
                            "Publish uncertain id=" + eventId
                            + ": " + sendError);
                    break;
                }
            }

            // Một lượt chờ cho cả batch.
            boolean allReported =
                    latch.await(10, TimeUnit.SECONDS);

            if (!allReported) {
                System.err.println("Batch confirm timeout");
            }

            // Những publish chưa nhận confirm:
            // UNKNOWN, không mặc định NACK.
            for (Pending p : byEventId.values()) {
                p.status.compareAndSet(
                        Status.PENDING, Status.UNKNOWN);
            }

            for (String eventId : eventIds) {
                Pending p = byEventId.get(eventId);

                if (p == null) {
                    // Chưa từng bắt đầu publish do lỗi sớm.
                    System.out.println(eventId + " NOT_ATTEMPTED");
                    continue;
                }

                System.out.println(
                        eventId
                        + " seq=" + p.sequence
                        + " status=" + p.status.get()
                        + " returned=" + p.returned.get());
            }

            // Production: ghi kết quả vào outbox bằng worker riêng;
            // không coi log RAM là trạng thái bền vững.
        }
    }
}
```

### 9.3. Giải thích tính đúng đắn của tracker

**Trước publish:** Lấy `getNextPublishSeqNo()` và đặt entry outstanding **trước** khi gửi, để không có confirm đến khi map chưa sẵn sàng.

**Khi ACK/NACK đơn lẻ:** Xóa đúng entry theo sequence, chuyển trạng thái `PENDING → ACKED/NACKED`, giảm latch.

**Khi `multiple=true`:** Duyệt `headMap(sequence,true)` và xóa những entry còn outstanding. Không giả định tag liên tiếp không có lỗ hổng; có publish đã xác nhận riêng trước đó.

**Khi return:** Dùng `messageId` gắn với message để đánh dấu `returned`. Broker gửi return trước confirm trên cùng kênh giao thức, nhưng ứng dụng vẫn nên lưu trạng thái return và confirm riêng để phục vụ đối soát.

**Khi timeout:** Các entry chưa có confirm thành `UNKNOWN`. Có thể đã tới broker; không được ghi chúng là `NACKED`.

**Giới hạn của code:** Đây là một **minh họa về thuật toán phân loại**. Nếu publish lỗi sớm, các event phía sau chưa được gửi sẽ là `NOT_ATTEMPTED`; `CountDownLatch` sẽ không về 0 vì số phần tử ban đầu lớn hơn số được thử, và phải chờ tới timeout. Production nên quản lý `attemptedCount`/batch lifecycle tách biệt và **không chờ các event chưa từng publish**. Ví dụ cũng chưa có state store, shutdown drain, retry budget, confirm timeout watchdog hoặc bảo đảm eventId duy nhất trong toàn nguồn dữ liệu.

### 9.4. Đừng làm việc nặng trong callback confirm

Callback được Java client dispatch; nếu bạn gọi DB chậm, REST API hoặc ghi từng event theo transaction đồng bộ trong callback, có thể làm nghẽn xử lý confirm, khiến timeout giả tạo và độ trễ lớn.

Mẫu production:

```text
Confirm callback
   → cập nhật in-memory state rất nhanh
   → đưa completion event vào bounded queue
   → worker độc lập cập nhật outbox DB
   → xử lý retry/lỗi theo backoff
```

**Bounded queue** quan trọng: nếu producer gửi quá nhanh và background state worker không theo kịp, chỉ chuyển backlog từ RabbitMQ sang heap JVM là không giải quyết được áp lực tài nguyên.

### 9.5. Vấn đề channel recovery

Khi channel mất:

- Các publish **chưa confirm** trên channel cũ phải được xem là **UNKNOWN**.
- Tạo lại channel và gọi `confirmSelect`, đăng ký callback mới.
- Sequence number có phạm vi channel mới; **không ghép một confirm của channel mới với outstanding map cũ**.
- Kể cả khi Java client tự động recovery topology/channel, ứng dụng vẫn phải **tự republish** các event chưa nhận confirm theo chính sách; automatic recovery **không tự đảm bảo gửi lại** mọi publish chưa xác nhận.

## 10. Ví dụ phân tích một phần batch thất bại

Giả sử Order Service gửi batch 1.000 message:

```text
Batch ID: orders-2026-11-28-001
Messages: evt-0001 ... evt-1000
Exchange: orders.events
Routing key: orders.created
Mandatory: true
Persistent: true
Queue đích: billing.order-created.q (quorum)
```

Trước khi gửi, 1.000 record đã tồn tại trong transactional outbox.

### 10.1. Tình huống A — 995 ACK, 3 NACK, 2 UNKNOWN

Ứng dụng nhận đủ kết quả per-message cho 998 publish rồi mất connection. Bộ phân loại:

| Nhóm | Số event | Hành động |
| --- | ---: | --- |
| ACK, không returned | 995 | Đánh dấu `BROKER_CONFIRMED` theo hợp đồng phát; không retry vì batch fail |
| NACK | 3 | Đưa về trạng thái retry có giới hạn |
| UNKNOWN | 2 | Retry an toàn với cùng `eventId`; chấp nhận có thể đã gửi thành công |
| RETURNED | 0 giả định | Không có event đã biết bị NO_ROUTE |

Với API `waitForConfirms` đồng bộ đơn giản, bạn có thể chỉ biết “batch thất bại” mà không có bảng trên. Với confirm callbacks/outstanding map, kết quả chi tiết được giữ trong trí nhớ **nếu process còn sống**, và cần được lưu ra DB để tồn tại qua crash.

### 10.2. Tình huống B — 1.000 ACK, 2 RETURN

Một batch có thể nhận toàn bộ 1.000 publisher confirm ACK **và vẫn có hai event bị `basic.return`** vì exchange có routing key không khớp binding.

Phân loại đúng:

```text
BROKER_ACKED + returned=false  → 998
BROKER_ACKED + returned=true   → 2 (ROUTING_FAILED)
```

**Không được đánh dấu 1.000 event là phát thành công theo hợp đồng “Billing phải nhận được”** chỉ dựa trên confirms. Cần xử lý returns và có thể cần giám sát queue đích hoặc cơ chế xác nhận application-level nếu nghiệp vụ yêu cầu.

### 10.3. Tình huống C — Timeout toàn batch, không có confirm callback

Không có callback **không phải** “0 event đã được broker nhận”. Có thể broker đã xử lý tất cả rồi connection mất ngay trước khi confirm đến publisher.

Quyết định an toàn:

- Đánh dấu các event đã attempt là `UNKNOWN`.
- Không xóa bản outbox.
- Chờ reconnect/kiểm tra topology và retry theo event ID ổn định.
- Dùng idempotent consumer để biến duplicate delivery thành no-op nghiệp vụ.
- Có cảnh báo về tỷ lệ confirm timeout và thời gian event nằm ở trạng thái UNKNOWN.

### 10.4. Tình huống D — Một message không publish được do channel error

Nếu chương trình đang gửi batch mà channel bị broker đóng, **không tiếp tục gửi batch trên channel đó**. Các publish trước lỗi có thể đã được broker nhận hoặc không; các event phía sau chưa từng được attempt.

Cần phân biệt:

- `NOT_ATTEMPTED`: code chưa gọi publish cho event.
- `ATTEMPTED_UNKNOWN`: đã gọi publish nhưng không biết broker nhận hay chưa.
- `BROKER_NACKED`: đã nhận NACK rõ ràng.
- `BROKER_CONFIRMED`: đã nhận ACK, và kiểm tra returns nếu cần.

Cách phân loại này tránh “retry mọi event trong danh sách” không cần thiết.

## 11. Spring AMQP: correlated confirms theo từng event trong batch

Trong Spring Boot với `spring-boot-starter-amqp`, có thể dùng `RabbitTemplate` và `CorrelationData` để biết kết quả xác nhận theo từng publish thay vì chỉ một boolean chung.

### 11.1. Cấu hình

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

- `publisher-confirm-type: correlated` bật publisher confirms với liên kết `CorrelationData`.
- `publisher-returns: true` cho phép ứng dụng nhận thông tin returned message.
- `template.mandatory: true` yêu cầu broker trả về message không tìm được route.

**Không nhầm** `CorrelationData` với `messageId` hay `eventId` nghiệp vụ. Bạn nên tạo correlation ID từ event ID/attempt ID theo quy ước rõ ràng, nhất là khi một event được retry nhiều lần.

### 11.2. Gửi toàn batch rồi đợi tương lai confirm

Đoạn code dưới đây minh họa **chờ một deadline chung cho toàn batch** thay vì chờ tuần tự mười giây cho từng message. Nó giả định `orders.events` và queue/binding đã được provision.

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@Service
public class SpringBatchPublisher {

    record Attempt(String eventId, CorrelationData correlation) {}

    private final RabbitTemplate rabbitTemplate;

    public SpringBatchPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishBatch(List<String> eventJsons)
            throws InterruptedException {

        List<Attempt> attempts = new ArrayList<>();

        for (int i = 0; i < eventJsons.size(); i++) {
            String eventId = "evt-" + i;
            CorrelationData correlation = new CorrelationData(eventId);

            attempts.add(new Attempt(eventId, correlation));

            // Mỗi event có CorrelationData riêng.
            rabbitTemplate.convertAndSend(
                    "orders.events",
                    "orders.created",
                    eventJsons.get(i),
                    correlation);
        }

        CompletableFuture<?>[] futures = attempts.stream()
                .map(a -> a.correlation().getFuture())
                .toArray(CompletableFuture[]::new);

        try {
            CompletableFuture.allOf(futures).get(
                    10, TimeUnit.SECONDS);
        } catch (TimeoutException timeout) {
            System.err.println("Some publishes still UNKNOWN");
        } catch (java.util.concurrent.ExecutionException error) {
            System.err.println(
                    "Some confirm futures failed: " + error);
        }

        for (Attempt attempt : attempts) {
            CompletableFuture<CorrelationData.Confirm> future =
                    attempt.correlation().getFuture();

            String status;

            if (!future.isDone()) {
                status = "UNKNOWN";
            } else {
                try {
                    CorrelationData.Confirm confirm = future.join();

                    if (!confirm.isAck()) {
                        status = "BROKER_NACKED";
                    } else if (attempt.correlation().getReturned() != null) {
                        status = "UNROUTABLE";
                    } else {
                        status = "BROKER_ACKED";
                    }
                } catch (CompletionException failed) {
                    status = "UNKNOWN";
                }
            }

            System.out.println(
                    attempt.eventId() + " -> " + status);
            // Production: lưu trạng thái vào outbox DB.
        }
    }
}
```

**Giới hạn của ví dụ:**

- `eventId = "evt-" + i` chỉ dành cho minh họa. Production phải lấy event ID ổn định từ bản ghi outbox, không tạo lại theo vị trí batch mỗi lần retry.
- `convertAndSend` có thể ném exception **ngay khi gửi**. Production phải bắt exception theo event, phân loại event chưa attempt và event attempted unknown, và vẫn xử lý các future đã tạo trước đó.
- Một deadline chung hạn chế thời gian chờ của batch; các future chưa hoàn tất phải được coi là UNKNOWN, không phải NACK.
- Nếu payload là JSON dạng `String`, cần cấu hình converter/`contentType` theo contract; không coi mọi String là JSON tự động.
- `CorrelationData.getReturned()` chỉ hữu ích khi bật publisher returns và mandatory phù hợp. Một ACK không có return không chứng minh consumer đã commit DB.
- Nếu dùng một `RabbitTemplate` chung, tránh nhiều component ghi đè callback của nó không có owner rõ. Spring có thể quản lý returns trong correlation data của từng publish.

### 11.3. Spring callbacks khi cần streaming kết quả

Ngoài futures, `RabbitTemplate` hỗ trợ:

```java
rabbitTemplate.setConfirmCallback(
        (correlation, ack, cause) -> {
            if (ack) {
                System.out.println(
                        "Confirmed " +
                        (correlation == null
                            ? "unknown"
                            : correlation.getId()));
            } else {
                System.err.println("NACK: " + cause);
            }
        });

rabbitTemplate.setReturnsCallback(returned -> {
    System.err.println("RETURN: "
            + returned.getReplyText()
            + " exchange=" + returned.getExchange()
            + " key=" + returned.getRoutingKey());
});
```

**Callbacks phải được cấu hình ở một nơi quản lý template**, không cài lặp ở nhiều service beans. Khi sử dụng cả future và callbacks, hãy chọn một nơi chịu trách nhiệm cập nhật trạng thái outbox để không xử lý trùng cùng tín hiệu.

## 12. Outbox và retry an toàn khi batch chỉ thành công một phần

Publisher confirms giúp biết broker đã xử lý publish; nó không cung cấp **transaction nguyên tử** giữa RabbitMQ và database của Order Service. Một pattern hữu ích là **transactional outbox**:

```mermaid
flowchart TD
    API["Tạo đơn hàng"] --> DB["Database transaction:<br/>orders + outbox events"]
    DB --> W["Outbox publisher worker"]
    W --> B["Gửi batch đến RabbitMQ<br/>confirmSelect/CorrelationData"]
    B --> ACK{"Kết quả từng event"}
    ACK -->|"ACK và không return"| SENT["Mark BROKER_CONFIRMED"]
    ACK -->|"NACK"| RETRY["Retry có backoff"]
    ACK -->|"RETURN"| FIX["ROUTING_FAILED<br/>Sửa topology rồi replay"]
    ACK -->|"Timeout / connection lost"| UNKNOWN["UNKNOWN<br/>Retry an toàn theo eventId"]
    RETRY --> W
    FIX --> W
    UNKNOWN --> W
```

### 12.1. Bảng trạng thái gợi ý

| Trạng thái outbox | Cơ sở đặt trạng thái | Hành động |
| --- | --- | --- |
| `NEW` | DB transaction đã commit event | Chờ publisher chọn batch |
| `IN_FLIGHT` | Đã attempt publish, lưu attempt ID/deadline | Chờ confirm/return |
| `BROKER_CONFIRMED` | Confirm ACK và không có return theo hợp đồng routing | Có thể hoàn tất nghĩa vụ publish |
| `BROKER_NACKED` | Nhận confirm NACK | Retry với backoff, có giới hạn |
| `ROUTING_FAILED` | Nhận `basic.return` / phát hiện không có tuyến | Sửa binding/topology; giữ event |
| `UNKNOWN` | Timeout, channel/connection mất, callback chưa rõ | Retry với event ID giữ nguyên và dedupe |
| `NOT_ATTEMPTED` | Đang trong batch nhưng chưa được gọi publish | Có thể attempt lần đầu, không đánh đồng timeout |
| `FAILED_PERMANENT` | Không thể phát vì vi phạm schema/quyền cần can thiệp | Cảnh báo và xử lý thủ công |

**Trạng thái publish không đồng nghĩa trạng thái xử lý nghiệp vụ.** Nếu Billing nhận message nhưng DB gặp lỗi, trạng thái của Order có thể là `BROKER_CONFIRMED`, trong khi Billing còn retry/đẩy vào DLQ. End-to-end SLA cần theo dõi thêm ở phía consumer.

### 12.2. Lấy batch từ outbox mà không hai worker cùng sở hữu

Nếu nhiều instance publisher đọc outbox song song, cần cơ chế **claim/lease** trên DB để một bản ghi không bị hai worker publish đồng thời trong điều kiện bình thường. Ví dụ chiến lược:

1. Transaction chọn tối đa `N` row sẵn sàng, dùng locking/lease phù hợp loại database.
2. Gắn `leaseOwner`, `leaseUntil` và `attemptId`.
3. Publish các event trong batch, theo dõi confirm sequence.
4. Lưu kết quả per event vào outbox bằng compare-and-set hoặc điều kiện version/attempt ID.
5. Khi lease hết hạn và row còn `IN_FLIGHT`, worker khác đưa về `UNKNOWN` rồi retry theo policy.

**Không có bảo đảm exactly-once chỉ từ lease.** Worker có thể crash sau khi RabbitMQ nhận event nhưng trước khi ghi kết quả DB; một worker khác sẽ retry. Consumer phải idempotent.

### 12.3. Dedupe phía consumer

Đối với sự kiện đơn hàng:

```sql
-- Ví dụ PostgreSQL, chọn tên bảng và kiểu khóa phù hợp dự án.
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Trong **cùng transaction** với nghiệp vụ Billing:

1. Thử insert `(billing-service, eventId)`.
2. Nếu đã tồn tại, bỏ qua side effect vì event này đã được xử lý.
3. Nếu insert thành công, tạo hóa đơn/cập nhật dữ liệu và commit.
4. Consumer ACK delivery **sau khi** transaction DB thành công.

Nếu commit DB thành công mà ACK của consumer mất trên mạng, message redeliver nhưng unique constraint giúp tránh tạo hóa đơn thứ hai.

### 12.4. Retry như thế nào với NACK và UNKNOWN?

- **NACK đã biết:** có cơ sở để retry publish, nhưng vẫn giữ event ID và thống kê số lần thử.
- **UNKNOWN:** retry có thể sinh duplicate; chỉ chấp nhận nếu consumer idempotent hoặc có cơ chế dedupe/đối soát tương đương.
- **UNROUTABLE:** retry ngay cùng exchange/routing key khi binding vẫn sai thường chỉ tạo thêm lỗi; **sửa topology trước**.
- **BROKER_CONFIRMED:** không retry chỉ vì cùng batch có NACK của event khác.
- **NOT_ATTEMPTED:** gửi lần đầu; không cộng nó vào thống kê message broker NACK.

Giới hạn số lần retry, backoff có jitter, cảnh báo thời gian outbox tồn đọng và kiểm soát số inflight là các phần quan trọng của vận hành.

## 13. Chọn kích thước batch và timeout

Không có một giá trị batch size tối ưu cho mọi hệ thống. Giả sử một worker gom `N` message, gửi rồi chờ một confirm barrier:

- Batch nhỏ: dễ cô lập lỗi, ít message UNKNOWN khi mất connection nhưng nhiều lượt chờ và overhead.
- Batch lớn: tận dụng pipelining tốt hơn nhưng tăng số outstanding, độ trễ của message đầu batch, memory và **phạm vi không chắc chắn** khi lỗi.
- Async confirms: pipeline liên tục, thường thông lượng tốt, nhưng phải có bounded inflight, timeout watchdog và quản lý trạng thái.

### 13.1. Một mô hình minh họa, không phải benchmark thực tế

Giả sử mạng/client có thời gian chờ confirm trung bình khoảng `20 ms` cho một lượt barrier, bỏ qua chi phí gửi và xử lý:

```text
Chờ từng message:
  100 × 20 ms ≈ 2.000 ms riêng thời gian chờ

Chờ theo batch 100 message:
  1 × 20 ms ≈ 20 ms riêng barrier,
  cộng thời gian gửi, broker processing, storage/replication và overhead khác
```

Đây là mô hình **minh họa để hiểu vì sao batching giảm số lượt chờ**, không phải cam kết throughput gấp 100 lần. Trong thực tế confirm latency phụ thuộc queue type, disk, quorum replication, số queue đích và hạ tầng.

### 13.2. Quy tắc chọn batch ban đầu

Một điểm bắt đầu để benchmark có thể là `N=100`, `N=500` hoặc một giới hạn **bytes per batch** như vài MiB, tùy message size và SLA. Đừng xem các con số này là quy tắc RabbitMQ.

Hãy kiểm soát đồng thời:

- **Max count per batch:** tránh lô vô hạn khi message nhỏ.
- **Max bytes per batch:** tránh 100 message kích thước vài MiB làm heap pressure.
- **Max waiting age:** không giữ event quá lâu chỉ để đủ batch.
- **Max inflight confirms:** giới hạn tổng outstanding trên mỗi channel/JVM.
- **Confirm timeout/deadline:** dựa trên p95/p99 thực tế và outage policy.
- **Retry rate:** tránh bão retry khi broker/cluster chậm.

### 13.3. Batch size và latency của message đầu tiên

Nếu chờ đủ 500 event mới publish, một sự kiện xuất hiện khi hệ thống ít traffic có thể nằm trong outbox lâu dù broker rảnh. Dùng hai điều kiện flush:

```text
Flush batch khi:
  số event >= MAX_BATCH_SIZE
  HOẶC thời gian chờ từ event đầu >= MAX_BATCH_WAIT
  HOẶC tổng bytes >= MAX_BATCH_BYTES
```

Đối với publisher confirm throughput cao, **publish song song với việc nhận confirms** và dùng backpressure thường hiệu quả hơn việc tạo các lô cực lớn rồi block thread quá lâu.

## 14. Giới hạn tải và an toàn thread/channel

### 14.1. Outstanding map cũng là tài nguyên phải giới hạn

Nếu publisher gửi 100.000 message/giây nhưng broker chỉ confirm 20.000 message/giây, `outstanding` sẽ tăng rất nhanh. Một map không giới hạn sẽ ăn heap và lưu nhiều body/event state, làm ứng dụng chậm rồi có thể OOM.

Áp dụng:

- Semaphore/credit giới hạn số pending confirms.
- Bounded queues cho callback completion events.
- Metrics số inflight hiện tại và tuổi publish lâu nhất.
- Pause intake/giảm rate khi broker flow control, disk/memory alarms hoặc timeout tăng.
- Không làm DB I/O chậm trong confirm callback.

### 14.2. Một channel nên do một publish owner điều khiển

Thực hành an toàn:

```text
Publisher worker 1:
  channel 1
  confirmSelect()
  sequence map 1
  callback map 1

Publisher worker 2:
  channel 2
  confirmSelect()
  sequence map 2
  callback map 2
```

Tránh cho nhiều thread cùng gọi `getNextPublishSeqNo` và `basicPublish` trên một channel mà không có cơ chế đồng bộ nghiêm ngặt. Nếu seq bị ghép nhầm payload, ACK/NACK per-event sẽ bị ghi sai, nguy hiểm hơn việc batch thất bại.

### 14.3. Không nhầm memory pressure với quorum durability

Quorum queue sử dụng replication và đa số thành viên để đạt các đặc tính độ tin cậy. Publisher confirms tới quorum queue có thể chậm hơn dưới tải/sự cố node/disk. **Tăng batch size không sửa sự cố quorum unavailable**; nó có thể làm thêm outstanding/UNKNOWN.

Theo dõi broker resource alarms, disk usage, queue leader health, network RTT và cluster availability. Với message quan trọng, dùng publisher confirm và lưu outbox để phục hồi khi cụm không sẵn sàng.

## 15. Mối liên hệ với returns, consumer ACK, retry/DLQ và bảo mật

### 15.1. `mandatory` returns không được bỏ qua

Batch chỉ phân loại theo publisher ACK/NACK có thể ghi nhầm **unroutable messages** là thành công. Với exchange/binding thay đổi trong deploy:

```text
Event E:
  basic.publish(exchange=orders.events, key=orders.missing, mandatory=true)
  basic.return(NO_ROUTE, eventId=E)
  publisher confirm ACK
```

Kết luận đúng: **ROUTING_FAILED**, không phải “đã vào Billing queue”. Nếu alternate exchange route được message vào queue dự phòng, có thể không có return; cần đo **backup queue** và xác định hợp đồng routing mong muốn.

### 15.2. Consumer ACK hoàn toàn độc lập

Sau khi publish được confirm, Billing consumer vẫn có thể:

- Xử lý thành công rồi `basic.ack`.
- NACK với `requeue=true` và bị redeliver.
- NACK với `requeue=false` và chuyển DLX/DLQ.
- Crash sau DB commit trước ACK, dẫn tới redelivery.

Một batch publisher thành công không xóa nghĩa vụ của consumer về idempotency và error handling.

### 15.3. Retry publish không phải retry consumer

**Publisher retry**: gửi lại event do NACK/UNKNOWN/route failed. Nó có thể tạo bản mới trong queue nếu broker đã nhận bản cũ.

**Consumer retry**: xử lý lại delivery đã vào queue, theo NACK/requeue hoặc retry topology.

Hai kiểu cần cùng dùng event ID ổn định và tracing nhưng **đếm attempt riêng**: `publishAttempt` không bằng `consumerDeliveryCount`.

### 15.4. Bảo mật

- Runtime publisher thường chỉ cần `write` trên exchange, không cần quyền tự tạo/xóa queue của consumer.
- Dùng vhost riêng và tài khoản có quyền tối thiểu; quản lý TLS, secrets.
- Không log toàn bộ body/correlation chứa thông tin nhạy cảm chỉ để debug confirms.
- Nếu dùng outbox, dữ liệu event có thể chứa PII; áp dụng retention và bảo mật database.
- Từ chối bảo mật hoặc publish vào exchange không tồn tại thường gây **channel-level protocol error**, không xử lý chỉ bằng retry confirm NACK.

## 16. Cách kiểm thử batch lỗi mà không đánh tráo tín hiệu

### 16.1. Các thí nghiệm có thể tái hiện ổn định

| Thử nghiệm | Điều cần quan sát | Có phải cách tạo confirm NACK? |
| --- | --- | --- |
| Gửi 100 publish hợp lệ, binding đúng | Confirm ACK và queue nhận | **Không** |
| Gửi key không khớp, `mandatory=false` | Broker có thể ACK nhưng message bị drop | **Không** |
| Gửi key không khớp, `mandatory=true` | `basic.return(NO_ROUTE)` + confirm ACK | **Không** |
| Tắt/gián đoạn network giữa batch | Có message UNKNOWN, connection recovery | **Không đảm bảo** có NACK |
| Bật nhiều channel, mỗi channel một tracker | Seq độc lập theo channel | **Không** |
| Dùng fake confirm callback trong unit test | Giả lập ACK/NACK/multiple chính xác | **Có thể kiểm thử thuật toán**, không phải NACK thật từ broker |
| Broker/quorum storage fault trong môi trường riêng | Có thể dẫn tới NACK, timeout hoặc channel loss | **Không bảo đảm** outcome duy nhất |

Một lỗi học thuật phổ biến là hướng dẫn “gửi vào routing key không tồn tại để tạo publisher confirm NACK”. Thực tế, **unroutable publish thường vẫn có confirm ACK**. Muốn kiểm tra xử lý NACK per-message một cách xác định, nên dùng **unit test của tracker** phát sinh callback giả định, thay vì giả định RabbitMQ sẽ NACK message chỉ vì không có binding.

### 16.2. Unit test giả lập batch partial failure

Cho outstanding map ban đầu:

```text
{1:A, 2:B, 3:C, 4:D, 5:E, 6:F}
```

Kích hoạt handler theo thứ tự:

```text
ACK(sequence=2, multiple=true)   → A, B ACKED
NACK(sequence=4, multiple=false) → D NACKED
ACK(sequence=5, multiple=false)  → E ACKED
Timeout                          → C, F UNKNOWN
```

**Kết quả đúng:**

| Event | Trạng thái |
| --- | --- |
| A, B, E | `ACKED` |
| D | `NACKED` |
| C, F | `UNKNOWN` |

Phải kiểm tra:

- Không có event nào được đánh dấu kết quả hai lần.
- `multiple=true` chỉ xử lý **outstanding ≤ tag**.
- Event đã ACK không bị NACK thêm.
- Timeout không chuyển toàn batch thành NACK.
- Mỗi event giữ đúng `eventId` để retry.

### 16.3. Kiểm thử restart và mất connection

Trong môi trường test, có thể mô phỏng:

1. Publisher ghi 100 outbox rows.
2. Gửi một phần, đột ngột mất connection trước khi nhận đầy đủ confirms.
3. Restart publisher, load lại row chưa hoàn tất từ DB.
4. Retry với cùng event ID.
5. Consumer xử lý idempotent.
6. Kiểm tra **không có business side effects trùng** dù có thể có message trùng.
7. Đối chiếu mọi row cuối cùng có trạng thái xử lý rõ ràng hoặc alert cần can thiệp.

Không chạy kill broker/network fault trên cluster production để thử thuật toán. Với kiểm thử thật cần broker test được cô lập.

## 17. Monitoring và runbook khi batch confirm gặp sự cố

### 17.1. Metrics tối thiểu

| Metric | Ý nghĩa |
| --- | --- |
| `publisher_confirm_ack_rate` | Rate ACK per message |
| `publisher_confirm_nack_rate` | Rate NACK; cần alert khi tăng |
| `publisher_confirm_timeout_rate` | Số publish/batch timeout; phản ánh UNKNOWN |
| `publisher_confirm_latency_p95/p99` | Độ trễ broker xác nhận |
| `publisher_outstanding_count` | Số publish chưa được xác nhận |
| `publisher_oldest_pending_age` | Tuổi của message inflight lâu nhất |
| `publisher_return_no_route_rate` | Publish mandatory không route được |
| `outbox_pending/unknown_age` | Sự kiện chưa hoàn tất gửi |
| `outbox_retry_rate` | Tốc độ retry; rủi ro retry storm |
| `consumer_redelivery_rate` | Đo duplicate/redelivery phía consumer |
| `messages_ready/unacknowledged` | Quan sát queue nhận và tiến độ tiêu thụ |
| `broker_memory/disk_alarms` | Broker đang thiếu tài nguyên |
| `quorum_queue_health` | Quorum/leader/storage availability |

Tên metric là **gợi ý đặt tên cho ứng dụng và dashboard**, không phải cam kết RabbitMQ xuất mọi field này dưới đúng tên. Hãy đối chiếu Management/Prometheus exporter theo phiên bản và tự instrument publisher.

### 17.2. Quy trình điều tra batch thất bại

1. **Xác định batch ID** và danh sách `eventId`, channel ID/generation, thời gian publish.
2. **Tách trạng thái** ACKED/NACKED/RETURNED/UNKNOWN/NOT_ATTEMPTED. Không dựa vào một cờ batch failed.
3. Kiểm tra **exchange, vhost, routing keys, bindings, queues**, mandatory returns.
4. Kiểm tra **connection/channel shutdown**, publisher callback errors và timeout.
5. Xem broker **disk/memory alarms, cluster/quorum health** và queue rates.
6. Chọn retry theo event ID với **backoff và giới hạn**, không gửi lại cả batch không phân loại.
7. Theo dõi consumer **idempotency/deduplication** để đảm bảo không tạo hai tác động nghiệp vụ.
8. Nếu đường route đã sai, **sửa topology trước khi replay**.
9. Nếu outbox backlog tăng nhanh, giảm tốc độ phát, tăng năng lực an toàn hoặc tạm dừng intake theo SLA.
10. Sau sự cố, đối soát số event phát, số broker confirmed/returned, số event consumer đã xử lý và các event cần can thiệp.

### 17.3. Log có cấu trúc

```text
batchId=orders-2026-11-28-001
eventId=evt-1001
attemptId=evt-1001-attempt-3
channelGeneration=17
publishSeqNo=205
confirm=ACK
returned=false
publishOutcome=BROKER_CONFIRMED
latencyMs=34
exchange=orders.events
routingKey=orders.created
```

`attemptId` khác `eventId` để phân biệt các lần retry; **eventId giữ nguyên** để consumer dedupe. Không dùng publish sequence làm event ID toàn hệ thống vì sequence chỉ có ý nghĩa trên channel.

## 18. Những lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm? | Giải pháp |
| --- | --- | --- |
| Batch `waitForConfirms` trả false → retry toàn bộ | Một phần đã ACK, duplicate delivery | Tracker per-message hoặc retry với ID ổn định + idempotency |
| Timeout = NACK | Broker có thể đã enqueue | Đánh dấu UNKNOWN, retry an toàn |
| ACK confirm = consumer thành công | Hai loại xác nhận độc lập | Theo dõi consumer ACK và business state riêng |
| ACK confirm = có queue nhận | Publish unroutable có thể ACK | Mandatory returns/alternate exchange monitoring |
| Dùng routing key sai để “test NACK” | NO_ROUTE không phải confirm NACK | Unit test tracker, fault injection hợp lệ |
| Bỏ qua cờ `multiple` | Có thể sót nhiều publish đã ACK/NACK | Xóa `headMap(tag,true)` cho outstanding |
| Dùng sequence toàn JVM | Seq thuộc mỗi channel | Map theo channel/generation |
| Gọi `getNextPublishSeqNo` từ nhiều thread dùng chung channel | Seq có thể ghép nhầm payload | Một publish owner mỗi channel |
| Không giới hạn outstanding | Map/heap tăng khi broker chậm | Credit/semaphore + bounded queues |
| Ghi DB nặng ngay trong confirm callback | Callback nghẽn, timeout lan truyền | Chuyển completion sang worker riêng |
| Xóa outbox khi `basicPublish` không ném lỗi | Publish thành công về API không xác nhận broker đã xử lý | Chỉ hoàn tất theo confirm + returns |
| Tạo eventId mới khi retry | Consumer không dedupe được | Giữ event ID, có attempt ID riêng |
| Dùng `waitForConfirmsOrDie` như commit transaction | Không rollback các publish trước | Outbox + per-event status |
| Không phân biệt NOT_ATTEMPTED và UNKNOWN | Retry/metrics sai, không biết broker đã nhận chưa | Ghi mỗi lần attempt trước/sau publish |
| Chọn batch cực lớn | Blast radius UNKNOWN, latency và RAM tăng | Batch count/bytes/age/inflight limits |
| Bật confirms nhưng không xử lý NACK/timeout | Chỉ “tick cấu hình”, không có recovery | Theo dõi kết quả, retry và alert |
| Spring listener ném exception thì publisher confirm bị NACK | Consumer failure đến sau publish | Dùng retry/DLX/consumer ACK riêng |
| Reconnect xong giữ outstanding map của channel cũ | Seq bị tái sử dụng, ghép nhầm confirm | Epoch/channel generation và mark UNKNOWN |

## 19. Bài tập và đáp án

**Câu 1.** Một batch có 10 event, `waitForConfirms(10_000)` trả `false`. Có chắc cả 10 bị broker từ chối không?

**Đáp án:** Không. Chỉ biết có ít nhất một publish bị NACK; các event còn lại có thể ACK. Cần confirm callbacks theo sequence nếu muốn phân loại.

**Câu 2.** Một batch timeout sau 5 giây. Publisher có nên đánh dấu toàn bộ `BROKER_NACKED` không?

**Đáp án:** Không. Timeout là **UNKNOWN**, bởi broker có thể đã enqueue rồi confirm thất lạc hoặc đang chờ lưu trữ/replication.

**Câu 3.** Một message không khớp binding với `mandatory=false`. Broker có thể ACK publisher confirm không?

**Đáp án:** Có. Một publish unroutable có thể được xác nhận đã xử lý và bị drop. Confirm không thay mandatory returns.

**Câu 4.** Publisher nhận `basic.return(NO_ROUTE)` rồi confirm ACK cho cùng event. Có được xóa outbox theo hợp đồng “Billing phải nhận” không?

**Đáp án:** Không. Event không route được; cần sửa topology và replay. Return có ý nghĩa khác confirm.

**Câu 5.** Outstanding = `{101:A,102:B,103:C,104:D}`. Broker gửi ACK tag=103, `multiple=true`. Những event nào ACK?

**Đáp án:** A, B, C nếu cả ba còn outstanding. D vẫn PENDING.

**Câu 6.** Outstanding = `{101:A,102:B,103:C}`. Broker gửi NACK tag=102, `multiple=false`. A và C có NACK không?

**Đáp án:** Không. Chỉ B NACK. A/C phải chờ confirm riêng.

**Câu 7.** Một batch 100 event: 98 ACK, 1 NACK, 1 UNKNOWN. Nên retry những gì?

**Đáp án:** NACK và UNKNOWN theo chiến lược an toàn; ACK thì không retry chỉ vì batch fail. UNKNOWN có thể tạo duplicate nên giữ eventId và consumer idempotency.

**Câu 8.** Cùng một channel được hai publish threads dùng `getNextPublishSeqNo()` và `basicPublish()` xen kẽ không khóa. Nguy cơ?

**Đáp án:** Map seq → event sai; ACK/NACK được gắn nhầm business event. Nên dùng một publish owner mỗi channel hoặc cơ chế đồng bộ đúng.

**Câu 9.** Tăng batch size từ 100 lên 10.000, broker đang chậm và connection mất. Điều gì tăng?

**Đáp án:** Số event outstanding/UNKNOWN, memory, độ trễ chờ và blast radius cần đối soát. Chưa chắc throughput/SLA tốt hơn.

**Câu 10.** Spring Boot bật `publisher-confirm-type=correlated` nhưng không truyền `CorrelationData` riêng cho mỗi message. Có dễ biết event nào ACK/NACK không?

**Đáp án:** Không đủ correlation nghiệp vụ nếu thiếu ID. Nên truyền `CorrelationData` có ID duy nhất cho mỗi attempt và giữ event ID ổn định.

**Câu 11.** Spring `getFuture()` chưa hoàn tất khi deadline batch đến. Có thể xem là NACK không?

**Đáp án:** Không. Đó là trạng thái UNKNOWN; cần retry/đối soát theo thiết kế.

**Câu 12.** Tại sao phải có consumer idempotent dù publisher dùng confirms?

**Đáp án:** Vì ACK có thể bị mất sau khi broker xử lý, publisher sẽ retry event, tạo duplicate. Consumer còn có redelivery riêng do crash trước consumer ACK.

**Câu 13.** Publish tới quorum queue nhưng không nhận confirm vì majority không sẵn sàng. Tăng batch lên 50.000 có sửa được không?

**Đáp án:** Không. Cần xử lý cluster/quorum availability, disk/network và giảm inflight; batch lớn còn làm tăng UNKNOWN.

**Câu 14.** `waitForConfirms` gọi trên channel A có chờ publish outstanding của channel B không?

**Đáp án:** Không. Confirm và sequence numbers gắn với **từng channel**, không phải toàn connection hay JVM.

**Câu 15.** Đã nhận confirm ACK cho event A nhưng Billing sau đó `basicNack(requeue=false)` và đưa A vào DLQ. Publisher confirm có sai không?

**Đáp án:** Không. Broker đã xác nhận publish; consumer processing/DLQ là một giai đoạn khác. Phải quan sát end-to-end riêng.

**Câu 16.** Nếu NACK một event trong batch nhưng một event khác còn chưa confirm, `waitForConfirmsOrDie` có biến tất cả publish thành rollback không?

**Đáp án:** Không. API chờ không cấp transaction atomically; từng publish đã xử lý vẫn có thể tồn tại trên queue.

## 20. Checklist trước khi đưa batch publisher vào production

- **Có `confirmSelect()`** trên đúng channel và hiểu rõ channel lifetime?
- **Đã chọn chiến lược** per-message wait, batch wait hay async correlated confirms theo SLA?
- **Đã xác định batch boundary**: size, bytes, age và inflight limit?
- **Có event ID ổn định**, tách biệt attempt ID và channel publish sequence?
- **Có map outstanding** xử lý tag riêng và `multiple=true` đúng?
- **Có xử lý timeout/connection loss thành UNKNOWN**, không coi tất cả NACK?
- **Có phân biệt NOT_ATTEMPTED, NACKED, UNKNOWN, ACKED, RETURNED?**
- **Đã bật mandatory/returns** khi hợp đồng yêu cầu message phải route tới queue?
- **Có alternate exchange/backup queue monitoring** nếu topology dùng AE?
- **Có outbox bền vững** hoặc nguồn phát lại dữ liệu đáng tin cậy?
- **Consumer có idempotency** để chịu duplicate do retry publisher và redelivery consumer?
- **Không dùng chung channel không an toàn** giữa nhiều publish threads?
- **Confirm callbacks ngắn**, không làm DB/API blocking lâu?
- **Có backpressure** khi broker chậm, memory/disk alarms hoặc quorum unavailable?
- **Có logging/metrics** confirm latency, ACK/NACK, return, UNKNOWN, outbox age?
- **Đã thử partial failure trong unit test** bằng giả lập ACK/NACK/multiple/timeout?
- **Đã thử recovery** sau network failure, JVM restart và replay có thể trùng?
- **Có runbook** xử lý routing sai, mất broker, quorum failure và backlog outbox?

## 21. Tổng kết

**Chờ publisher confirms theo batch là tối ưu hiệu năng nhờ gửi nhiều publish trước khi chờ, không phải giao dịch nguyên tử.** Khi batch thành công, các publish outstanding được xác nhận đã xử lý. Khi batch có NACK hoặc timeout, **không kết luận toàn bộ lô thất bại**: từng event có thể đã ACK, NACK, bị return hoặc chưa rõ trạng thái.

Các điểm cần ghi nhớ:

1. **`confirmSelect` trước publish; chờ theo channel.**
2. **`waitForConfirms`/`waitForConfirmsOrDie` đơn giản nhưng không chỉ ra từng event thất bại.**
3. **Sequence number + `multiple` + outstanding map** giúp phân loại ACK/NACK theo từng publish.
4. **Timeout và mất kết nối = UNKNOWN**, không phải NACK chắc chắn.
5. **Publisher confirm ACK không thay mandatory returns hoặc consumer ACK.**
6. **Outbox, retry theo event ID ổn định và consumer idempotency** giúp phục hồi khi publish một phần thành công.
7. **Batch size, timeout và inflight limit** cần đo thực tế với queue type, kích thước message và sức khỏe cụm RabbitMQ.

Đây là bước nền tảng để xây dựng luồng **publisher → exchange → binding → queue → consumer** đáng tin cậy, phối hợp publisher confirms, consumer acknowledgements, retry/DLX, quorum queue, backpressure, bảo mật và vận hành cluster.

### Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Publisher Confirms: Tutorial Seven (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Publishers: Unroutable Messages, Returns and Reliability](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide: Publishing and Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
