# Nhiều consumer và khả năng hoàn tất khác thứ tự nhận trong RabbitMQ

## 1. Vấn đề: message A đến trước nhưng nghiệp vụ B hoàn tất trước

Một hệ thống quản lý đơn hàng sử dụng RabbitMQ:

```text
Publisher → exchange orders.events → queue orders.work.q
                                               ├── Consumer A
                                               └── Consumer B
```

Publisher gửi hai sự kiện theo thứ tự:

```text
M1: OrderCreated(orderId=ORD-501)
M2: OrderPaid(orderId=ORD-501)
```

Giả sử RabbitMQ **giao M1 cho consumer A trước**, sau đó **giao M2 cho consumer B**. Consumer A cần 3 giây để kiểm tra dữ liệu và ghi transaction; B chỉ cần 100 ms. Khi đó, **B có thể commit `OrderPaid` trước khi A commit `OrderCreated`**. Nếu database giả định sự kiện luôn được xử lý theo thứ tự được gửi, kết quả có thể là lỗi foreign key, ghi đè trạng thái, hoặc đơn hàng chuyển sai trạng thái.

RabbitMQ không nhất thiết làm sai thứ tự queue trong trường hợp này. **Thứ tự broker giao delivery khác với thứ tự ứng dụng hoàn tất xử lý**. Đây là điểm cốt lõi của bài thuộc chương **Thứ tự và ưu tiên** trong mô-đun RabbitMQ, nơi chúng ta đã biết exchange, queue, binding, routing, Java Client/Spring AMQP, publisher confirms, consumer ACK, retry, dead-letter, quorum queue và điều tiết tải.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt thứ tự **publish**, **enqueue**, **deliver**, **bắt đầu xử lý**, **commit nghiệp vụ** và **ACK**.
2. Giải thích vì sao nhiều competing consumers, prefetch và async processing có thể làm việc hoàn tất lệch thứ tự.
3. Phân tích tác động của redelivery, nack/requeue, retry/DLQ, priority và consumer failover đối với thứ tự.
4. Chạy ví dụ Java Client tái hiện **M1 giao trước, M2 commit/ACK trước** và cấu hình Spring AMQP tương ứng.
5. Thiết kế chiến lược **per-orderId ordering** bằng một luồng xử lý tuần tự, sharding, versioning, idempotency và optimistic concurrency.
6. Biết lúc nào cần thứ tự toàn cục, lúc nào chỉ cần thứ tự trong một aggregate, và cách kiểm thử/giám sát những yêu cầu đó.

## 2. Sáu loại thứ tự không nên coi là một

| Mốc | Được tạo ra ở đâu? | Điều quan sát | Có thể khác mốc khác không? |
|---|---|---|---|
| **Business creation order** | Transaction nghiệp vụ/publisher outbox | Event nào được tạo trước trong mô hình nghiệp vụ | Có; nhiều service/transactions chạy song song |
| **Publish order** | Publisher/channel AMQP | Lần gọi `basic.publish` nào được gửi trước | Có; nhiều channels/connections/publishers không có một thứ tự toàn cục mặc định |
| **Enqueue order** | Queue sau exchange routing | Message nào được đưa vào queue trước | Có; network, multiple publishers, priorities và queue semantics |
| **Delivery order** | Broker → các consumers | Delivery nào được broker gửi trước | Có thể có thứ tự nhưng không đồng nghĩa một consumer hoàn tất trước |
| **Commit/completion order** | Worker, DB, API ngoài | Side effect nghiệp vụ nào kết thúc trước | **Có thể đảo ngược** so với delivery order |
| **ACK order** | Consumers → broker | ACK cho delivery nào được gửi/nhận trước | Có thể khác commit order giữa nhiều consumers/channels |

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant Q as Queue
    participant A as Consumer A (chậm)
    participant B as Consumer B (nhanh)
    participant DB as Business DB
    P->>Q: Publish M1
    P->>Q: Publish M2
    Q->>A: Deliver M1 trước
    Q->>B: Deliver M2 sau
    A->>DB: Bắt đầu transaction M1
    B->>DB: Transaction M2
    DB-->>B: COMMIT M2
    B-->>Q: ACK M2
    Note over A,B: M2 đã hoàn tất dù được giao sau
    DB-->>A: COMMIT M1
    A-->>Q: ACK M1
```

**Hình trên là một execution hợp lệ khi có ít nhất hai consumer cùng nhận từ queue.** Message thứ nhất có thể đã được giao trước, nhưng broker không chờ ACK của A rồi mới giao cho B nếu B còn credit.

### 2.1. Thứ tự giao không phải thứ tự thời gian thực của business

Ví dụ một event `PaymentAuthorized` được tạo trước `OrderCreated` do các hệ thống upstream khác nhau có clock lệch hoặc gửi qua channels khác nhau. RabbitMQ không thể tự suy ra quan hệ “business event A phải xảy ra trước B” từ timestamps trong JSON. Muốn bảo đảm causal order, publisher phải có **business sequence/version** đáng tin cậy và consumer phải kiểm tra.

### 2.2. Message ID, delivery tag và version là ba thứ khác nhau

```json
{
  "eventId": "evt-ORD-501-v2",
  "orderId": "ORD-501",
  "aggregateVersion": 2,
  "eventType": "OrderPaid"
}
```

- `eventId`: định danh ổn định của **sự kiện nghiệp vụ**, dùng cho inbox/idempotency qua redelivery và publisher retry.
- `aggregateVersion`: số phiên bản đơn hàng để nhận biết sự kiện **cũ, mới hoặc đang bị thiếu một bước**.
- `deliveryTag`: số thứ tự delivery **trong một AMQP channel**, dùng để ACK/NACK trên chính channel đó; không mang thứ tự business trên nhiều consumers.
- `publisherConfirmSeqNo`: số thứ tự publish trên channel gửi, dùng ghép publisher confirms; không phải version đơn hàng.

Không dùng `deliveryTag` để sắp thứ tự các event của cùng đơn hàng: A và B có thể ở hai channels với tag trùng nhau, và message được giao lại sẽ mang tag mới.

## 3. Khi nào một RabbitMQ queue giữ được trật tự?

### 3.1. FIFO là một thuộc tính có điều kiện

RabbitMQ queue thường giao message theo trật tự xếp hàng trong điều kiện phù hợp. Ví dụ **một publisher tuần tự trên một channel**, một queue không có message priorities, không requeue, một consumer xử lý tuần tự, thì thứ tự có thể được bảo toàn từ queue tới handler.

Tuy nhiên, không nên phát biểu “RabbitMQ bảo đảm mọi event luôn được **xử lý xong** đúng thứ tự” mà thiếu điều kiện. Thứ tự từ **đưa vào queue** tới **giao message** không tương đương thứ tự **commit tại DB**.

Những tình huống có thể phá suy luận FIFO đơn giản:

- **Nhiều competing consumers** nhận các delivery khác nhau song song.
- Một consumer được giao nhiều message nhờ **prefetch**, sau đó đưa việc cho các thread xử lý song song.
- `basic.nack(..., requeue=true)`, mất channel/connection rồi **redelivery**.
- Message có priority, TTL, delayed retry hoặc dead-letter/replay.
- Nhiều publishers chạy trên nhiều connections/channels, không có total order theo business.
- Một số cơ chế **single active consumer**, failover, stream offset/replay hoặc queue type có semantics riêng theo phiên bản.

Khi làm hệ thống có yêu cầu order chặt, cần xác định **phạm vi và điều kiện ordering**, không trông chờ một nhãn “FIFO queue” bảo đảm tất cả.

### 3.2. Hai consumers cạnh tranh từ một queue

Trong mô hình competing consumers, mỗi message thông thường được giao cho **một consumer** tại một thời điểm; đây không phải cơ chế publish-subscribe để mỗi consumer nhận một bản riêng. Nếu A và B subscribe cùng `orders.work.q`, chúng chia lượng công việc:

```mermaid
flowchart TD
    X["Direct/topic exchange"] -->|"binding và routing key"| Q[("orders.work.q")]
    Q -->|"Delivery 1"| A["Consumer A<br/>xử lý 3 giây"]
    Q -->|"Delivery 2"| B["Consumer B<br/>xử lý 100 ms"]
    A --> DB[("Business DB")]
    B --> DB
    B -.->|"Có thể COMMIT trước"| A
```

Broker có thể giao message tới nhiều consumers đang có khả năng nhận. `prefetch` xác định số delivery mỗi consumer được phép giữ chưa ACK; **prefetch=1 không tạo khóa toàn queue** khi vẫn có nhiều consumers. Với hai consumers, prefetch=1 thường cho phép **hai delivery chưa ACK**, mỗi người một delivery.

### 3.3. Một consumer nhưng xử lý bất đồng bộ vẫn có thể đảo thứ tự

Ví dụ **chỉ một** consumer subscribe queue, nhưng callback chuyển việc sang thread pool:

```java
// CHỈ MINH HỌA ANTI-PATTERN với event cần xử lý theo thứ tự.
executor.submit(() -> process(message1)); // mất 3 giây
executor.submit(() -> process(message2)); // mất 0,1 giây
```

Message2 có thể commit trước message1, dù callback nhận message1 trước. Nếu handler ACK ngay sau `submit`, còn có thêm rủi ro **mất công việc** khi process crash. Cần đợi transaction/side effect thực sự hoàn tất trước ACK, và xử lý tuần tự theo khóa nếu yêu cầu order.

### 3.4. ACK độc lập trên mỗi channel

RabbitMQ Java Client dùng `basicAck(deliveryTag, false)` trên **channel đã nhận delivery**. Consumer A không thể lấy tag của B rồi ACK trên channel A. Thứ tự ACK của hai channels không tạo ra một business transaction order toàn cục:

```text
Channel A: deliveryTag=1 (M1) → ACK sau 3 giây
Channel B: deliveryTag=1 (M2) → ACK sau 0,1 giây
```

Hai delivery đều có tag 1 là hợp lệ vì tag có phạm vi channel. `multiple=true` ACK mọi delivery chưa ACK có tag ≤ chỉ định **trên cùng channel**; không dùng khi những task trước đó còn chưa hoàn tất.

## 4. Prefetch ảnh hưởng thứ tự quan sát như thế nào?

### 4.1. Prefetch là số delivery chưa ACK, không phải worker count

```java
channel.basicQos(1);
channel.basicConsume("orders.work.q", false, handler, cancelHandler);
```

Với RabbitMQ AMQP 0-9-1 ở cấu hình thông thường (`global=false`), `basicQos(1)` đặt giới hạn **một delivery chưa ACK cho mỗi consumer**. Khi một consumer giữ M1 chưa ACK, RabbitMQ không gửi thêm tới consumer đó, **nhưng vẫn có thể giao M2 cho consumer khác** đang có credit.

| Thiết lập | Số delivery Unacked tiềm năng | Rủi ro đối với completion order |
|---|---:|---|
| Một consumer, prefetch=1, xử lý đồng bộ | Khoảng 1 | Thấp đối với ordering trong một queue, nếu không có requeue/replay và upstream order rõ |
| Hai consumers, mỗi người prefetch=1 | Khoảng 2 | **Có**, một message trên mỗi consumer có thể hoàn tất ngược nhau |
| Bốn consumers, mỗi người prefetch=10 | Khoảng 40 | **Có**, nhiều deliveries được giữ/song song trên nhiều consumers |
| Một consumer, prefetch=50, handler tuần tự | Có thể tới 50 chưa ACK | Completion có thể vẫn tuần tự **nếu handler thực sự tuần tự và ACK sau commit** |
| Một consumer, prefetch=50, handler async song song | Có thể tới 50 chưa ACK | **Có**, vì các tác vụ chạy/commit độc lập |
| Prefetch=0 (count không giới hạn) | Không giới hạn theo count | Dễ giữ nhiều delivery; không là công cụ ordering |

Khi Spring listener container tăng `concurrency`, nó có thể tạo **nhiều RabbitMQ consumers**. Tổng số consumers đang chạy là **số pods × concurrency thực tế**, không phải một chỉ vì code có một `@RabbitListener`.

### 4.2. Prefetch=1 giúp gì, không giúp gì?

**Có ích:** một consumer tuần tự sẽ không được giao delivery tiếp theo khi delivery trước chưa ACK, hạn chế việc xử lý trước mặt nhau **trong chính consumer đó**.

**Không đủ:** hai consumers prefetch=1 vẫn có thể nhận M1 và M2 cùng lúc; consumer B nhanh hơn A vẫn hoàn tất M2 trước. Đặt prefetch=1 **không tạo single active consumer** và không phải khóa phân tán theo `orderId`.

### 4.3. Tăng prefetch không tự làm tăng concurrency hay giữ thứ tự

Nếu một handler mất 500 ms và xử lý tuần tự, tăng prefetch từ 1 lên 100 có thể làm tăng `messages_unacknowledged` và memory, nhưng không tạo 100 threads xử lý thực. Ngược lại, nếu chuyển tác vụ vào executor, việc tăng pending window có thể khiến nhiều event của cùng đơn chạy đồng thời và kết thúc ngược nhau.

**Chọn prefetch theo latency, memory, concurrency và yêu cầu thứ tự**, không chỉ theo throughput đỉnh.

## 5. Redelivery, nack, retry và dead-letter có thể làm thứ tự thay đổi

### 5.1. Một lần giao thất bại không giữ nguyên chuỗi commit

Giả sử A nhận M1 và gặp lỗi database, còn B nhận M2 và commit thành công:

```mermaid
sequenceDiagram
    autonumber
    participant Q as Queue
    participant A as Consumer A
    participant B as Consumer B
    Q->>A: Deliver M1
    Q->>B: Deliver M2
    A-->>Q: basic.nack(M1, requeue=true)
    B->>B: COMMIT M2
    B-->>Q: ACK M2
    Q->>B: Redeliver M1
    B->>B: COMMIT M1 (nếu đủ điều kiện)
    B-->>Q: ACK M1
```

RabbitMQ cố gắng đưa message bị requeue về vị trí phù hợp với trạng thái queue; khi có đồng thời deliveries khác, ACK/NACK và consumers cạnh tranh, **không bảo đảm thứ tự xử lý cuối cùng sẽ trở lại như ban đầu**. `redelivered=true` chỉ cho biết có khả năng message đã được giao trước đó; nó không nói transaction cũ đã commit hay chưa.

### 5.2. Retry có delay dễ cho sự kiện mới vượt sự kiện cũ

Một pattern thực tế:

```text
M1 (orderId=ORD-501, version=1)
    → lỗi DB → chuyển tới retry queue chờ 30 giây

M2 (orderId=ORD-501, version=2)
    → vẫn ở main queue → consumer khác xử lý ngay

30 giây sau M1 trở lại main queue
```

Nếu M2 bắt buộc phụ thuộc trạng thái do M1 tạo ra, việc tách retry sang queue khác mà **không có cơ chế per-key ordering/version guard** làm hỏng giả định thứ tự. Dead-letter exchange và TTL-based retry chỉ di chuyển/hoãn message; không tự duy trì tính thứ tự của toàn bộ chuỗi sự kiện.

### 5.3. Quorum queue có delivery limit, không phải bảo đảm completion order

Quorum queue giúp tăng độ bền và khả năng chịu lỗi node khi còn majority. Tuy nhiên:

- Vẫn có competing consumers, ACK/NACK và delivery chưa ACK.
- Failover/connection loss có thể dẫn đến redelivery.
- Delivery limit/poison-message policy theo phiên bản có thể dead-letter hoặc loại message đã thất bại nhiều lần.
- Quorum replication **không tạo transaction với business database** và không bắt hai consumers commit theo thứ tự enqueue.

Một event bị đưa sang DLQ sau nhiều lần thất bại có thể là **lỗ hổng sequence**. Nếu cứ tiếp tục áp dụng các event mới hơn mà không kiểm tra version, hệ thống có thể tạo trạng thái nghiệp vụ không nhất quán.

### 5.4. Publisher retry cũng gây chồng chéo

Publisher nhận confirm timeout rồi gửi lại **cùng `eventId`**; broker có thể đã nhận cả hai bản. Hai bản publish có thể nằm ở những vị trí khác nhau trong queue. Message ID ổn định, transactional inbox và business version giúp consumer phân biệt **lặp** với **event tiếp theo**, chứ không nên dựa vào `redelivered` hoặc delivery tag.

**Kết luận:** cần tách **thứ tự** và **idempotency**. Xử lý đúng thứ tự nhưng lặp side effect vẫn sai; khử trùng đúng nhưng cho version 2 ghi trước version 1 cũng có thể sai.

## 6. Priority và Single Active Consumer: ba vấn đề thường bị trộn lẫn

### 6.1. Message priority không bảo đảm completion order

Ở classic queue hỗ trợ priority, có thể khai báo:

```java
channel.queueDeclare(
    "lab.priority.q", true, false, false,
    java.util.Map.of("x-max-priority", 5)
);
```

Khi publish, đặt `BasicProperties.priority` theo giới hạn cấu hình:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .priority(5)
    .deliveryMode(2)
    .build();
```

Message priority ảnh hưởng việc broker **chọn message nào còn đang chờ giao**; nó không thu hồi một delivery đã giao cho consumer, không ưu tiên một transaction database và không ép worker commit theo mức priority. Nếu business yêu cầu event theo version cho cùng `orderId`, việc đặt `OrderPaid` priority cao hơn `OrderCreated` thậm chí có thể tạo ra thứ tự nhận **không đúng phụ thuộc nghiệp vụ**.

Khả năng và cách xử lý message priority của **quorum queue** có khác biệt theo phiên bản RabbitMQ; không lấy ví dụ `x-max-priority` của classic áp dụng nguyên trạng cho mọi quorum queue. Kiểm tra docs đúng phiên bản và test queue type trước khi sử dụng.

### 6.2. Consumer priority không phải message priority

`x-priority` trong `basic.consume` ưu tiên **consumer** còn khả năng nhận delivery:

```java
channel.basicConsume(
    "orders.work.q",
    false,
    java.util.Map.of("x-priority", 10),
    deliverCallback,
    cancelCallback
);
```

Khi consumer ưu tiên cao bị blocked do đạt prefetch, broker vẫn có thể giao message mới cho consumer ưu tiên thấp. Consumer priority không kiểm tra `orderId`/version và không giới hạn việc consumer nhanh **commit trước** một consumer chậm.

### 6.3. Single Active Consumer giúp tuần tự hóa **đường nhận** nhưng vẫn có giới hạn

RabbitMQ hỗ trợ **Single Active Consumer (SAC)**: một queue chỉ có **một consumer active** tại một thời điểm, consumer khác đợi để failover. Ví dụ queue declaration:

```java
channel.queueDeclare(
    "lab.sac.orders.q",
    true, false, false,
    java.util.Map.of("x-single-active-consumer", true)
);
```

So sánh:

| Mô hình | Số consumer cùng nhận delivery | Có thể commit lệch thứ tự? |
|---|---|---|
| Competing consumers, prefetch=1 mỗi consumer | Nhiều | **Có**, mỗi consumer một delivery |
| Một consumer, prefetch=20, xử lý **song song** qua executor | Một | **Có**, tác vụ hoàn tất không theo thứ tự nhận |
| SAC, active consumer prefetch=20, xử lý song song | Một active | **Có**, nếu handler cho phép chạy song song |
| SAC, active consumer prefetch=1, xử lý/commit/ACK **tuần tự** | Một active | Giảm mạnh khả năng đảo thứ tự trong queue, **vẫn cần tính lỗi/replay/upstream** |

SAC không được bật bằng một flag `basicConsume` thông thường mà là cấu hình queue, và hành vi failover có thể khác giữa classic/quorum, phiên bản, trạng thái delivery outstanding. Với quorum SAC ở một số phiên bản, consumer priority còn có thể ảnh hưởng lựa chọn active consumer. Không suy từ SAC rằng đã có **exactly-once nghiệp vụ** hoặc thứ tự nhân quả giữa nhiều producers.

### 6.4. Exclusive consumer khác với SAC

AMQP `exclusive` khi subscribe không đồng nghĩa SAC: exclusive consumer ngăn consumer khác cùng đăng ký theo semantics của queue type; SAC cho phép các standby subscriptions để failover có kiểm soát. Đặc biệt khi dùng quorum queue, đừng giả định mọi hình thức exclusive consumption đều được hỗ trợ và có hành vi giống classic queue.

### 6.5. Stream offsets là mô hình khác

RabbitMQ streams dùng mô hình append-only log, retention và consumer offset/replay. Có thể đọc các records theo offset, nhưng **hoàn tất side effect ngoài stream** vẫn có thể lệch thứ tự nếu reader giao việc song song. Ghi/checkpoint offset không tạo transaction nguyên tử với DB, vì vậy cần idempotency, kiểm tra version và điều phối per-key tương tự.

## 7. Bài lab Java: chứng minh M1 được giao trước nhưng M2 hoàn tất trước

Lab dưới đây **cố ý tạo thứ tự giao xác định** thay vì trông chờ vào round-robin và thread timing:

1. Đăng ký **chỉ consumer SLOW** với prefetch=1.
2. Publish **M1**. SLOW nhận được và **đợi** consumer FAST hoàn tất M2.
3. Chỉ sau khi SLOW xác nhận đã nhận M1, mới đăng ký FAST.
4. Publish **M2**. Vì SLOW đang giữ một delivery chưa ACK, FAST còn credit và có thể nhận M2.
5. FAST “commit giả lập” M2, ACK rồi báo SLOW; SLOW mới “commit giả lập” M1 và ACK.

**Kết quả cần quan sát:** log hoàn tất là `FAST:M2` trước `SLOW:M1`, dù thứ tự gửi/giao là M1 trước M2. Không có thao tác mất dữ liệu sản xuất và không cần gây lỗi network.

### 7.1. Sơ đồ thời gian lab

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant Q as RabbitMQ queue
    participant A as SLOW (prefetch=1)
    participant B as FAST (prefetch=1)
    P->>Q: Publish M1
    Q->>A: Deliver M1
    Note over A: Giữ M1 Unacked và chờ latch
    Note over B: FAST được đăng ký sau khi A đã nhận M1
    P->>Q: Publish M2
    Q->>B: Deliver M2
    B->>B: Commit giả lập M2
    B-->>Q: ACK M2
    B-->>A: Signal hoàn tất M2
    A->>A: Commit giả lập M1
    A-->>Q: ACK M1
```

### 7.2. Code Java Client

Yêu cầu: Java 17+, `com.rabbitmq:amqp-client` 5.x và `RABBITMQ_URI` trỏ tới RabbitMQ lab. Program tạo **exchange/queue tạm có tên ngẫu nhiên**, không đụng vào queue production. Mỗi consumer có **connection/channel riêng**; ACK trên đúng channel nhận.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class OutOfOrderCompletionLab {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        f.setRequestedHeartbeat(30);

        String suffix = UUID.randomUUID().toString().substring(0, 8);
        String exchange = "lab.ordering.x." + suffix;
        String queue = "lab.ordering.q." + suffix;
        String key = "orders.test";

        CountDownLatch slowReceived = new CountDownLatch(1);
        CountDownLatch fastCompleted = new CountDownLatch(1);
        CountDownLatch bothCompleted = new CountDownLatch(2);
        ConcurrentLinkedQueue<String> completionOrder =
            new ConcurrentLinkedQueue<>();
        AtomicInteger returned = new AtomicInteger();

        try (Connection pubConn = f.newConnection("lab-order-pub");
             Connection slowConn = f.newConnection("lab-order-slow");
             Connection fastConn = f.newConnection("lab-order-fast");
             Channel publisher = pubConn.createChannel();
             Channel slow = slowConn.createChannel();
             Channel fast = fastConn.createChannel()) {

            // Không bền, auto-delete: dành riêng cho lab này.
            publisher.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT,
                false, true, null
            );
            publisher.queueDeclare(queue, false, false, true, null);
            publisher.queueBind(queue, exchange, key);

            slow.basicQos(1);
            fast.basicQos(1);
            publisher.confirmSelect();
            publisher.addReturnListener(r -> returned.incrementAndGet());

            // Bước 1: lúc này chỉ SLOW subscribe.
            slow.basicConsume(
                queue, false,
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8
                    );
                    slowReceived.countDown();
                    try {
                        // Giữ M1 chưa ACK để quan sát FAST xử lý M2.
                        if (!fastCompleted.await(15, TimeUnit.SECONDS)) {
                            slow.basicNack(tag, false, true);
                            return;
                        }
                        completionOrder.add("SLOW:" + body);
                        slow.basicAck(tag, false);
                        bothCompleted.countDown();
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        if (slow.isOpen()) {
                            slow.basicNack(tag, false, true);
                        }
                    }
                },
                consumerTag -> { }
            );

            // Bước 2: publish M1, xác minh SLOW đã nhận.
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .contentType("text/plain")
                    .build();
            publisher.basicPublish(
                exchange, key, true, props,
                "M1".getBytes(StandardCharsets.UTF_8)
            );
            publisher.waitForConfirmsOrDie(5_000);
            if (!slowReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("SLOW chưa nhận M1");
            }

            // Bước 3: FAST được đăng ký khi SLOW đã hết credit.
            fast.basicConsume(
                queue, false,
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8
                    );
                    completionOrder.add("FAST:" + body);
                    fast.basicAck(tag, false);
                    fastCompleted.countDown();
                    bothCompleted.countDown();
                },
                consumerTag -> { }
            );

            // Bước 4: publish M2, đợi cả hai consumer hoàn tất.
            publisher.basicPublish(
                exchange, key, true, props,
                "M2".getBytes(StandardCharsets.UTF_8)
            );
            publisher.waitForConfirmsOrDie(5_000);
            if (!bothCompleted.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Lab xử lý timeout");
            }
            if (returned.get() > 0) {
                throw new IllegalStateException("Có publish unroutable");
            }

            List<String> result = new ArrayList<>(completionOrder);
            System.out.println("Commit order (simulated): " + result);
            if (!result.equals(List.of("FAST:M2", "SLOW:M1"))) {
                throw new IllegalStateException(
                    "Không quan sát được thứ tự như thiết kế lab"
                );
            }
        }
    }
}
```

### 7.3. Vì sao ví dụ cho kết quả dự đoán được?

- **M1 không thể vào FAST**: khi M1 được publish, FAST chưa đăng ký consumer.
- **M1 chắc chắn đang được SLOW giữ trước khi M2 được publish**: main thread đợi `slowReceived`.
- **SLOW không nhận thêm M2**: `basicQos(1)` và manual ack khiến nó hết credit khi vẫn giữ M1.
- **FAST nhận M2**: lúc M2 đến chỉ FAST có thể nhận thêm delivery trong lab; queue/exchange/key được khai báo trước.
- **M2 ghi nhận hoàn tất trước M1**: `fastCompleted.countDown()` chỉ sau khi FAST xử lý giả lập và gọi `basicAck`; SLOW đợi tín hiệu đó.

Hàng đợi/exchange dùng `autoDelete`/non-durable chỉ để tự dọn topology lab khi consumers và bindings không còn. **Không dùng kiểu topology tạm này cho event business cần lưu bền.**

Khi xem log `Commit order (simulated)`, hiểu rõ đây là **ghi vào danh sách memory**, không phải transaction DB. Mô hình production cần thay `completionOrder.add(...)` bằng thao tác nghiệp vụ có transaction, idempotency và ACK sau commit.

### 7.4. Vì sao publisher confirm không áp đặt completion order?

Code gọi `publisher.waitForConfirmsOrDie()` sau từng publish, nghĩa là broker đã confirm M1 trước khi publisher gửi M2. Nhưng FAST vẫn hoàn tất M2 trước SLOW. **Publisher confirm chỉ quan tâm broker đã xử lý publish**, không đợi consumers ACK hoặc database commit.

Đây là bằng chứng thực hành rõ ràng rằng **publisher confirms + một queue + prefetch=1 ở mỗi consumer** không tạo ra “exactly-ordered business processing”.

## 8. Spring AMQP: listener concurrency và completion order

Spring AMQP quản lý connections, channels, consumers và acknowledgement trong listener container. Tuy nhiên, framework không biến hai consumers chạy song song thành một processor tuần tự theo business key.

### 8.1. Hai consumers, prefetch=1

Ví dụ Spring Boot/Spring AMQP có `ConnectionFactory` và queue `lab.spring.ordering.q` đã được tạo trong vhost lab. Container factory tạo **hai consumers** và mỗi consumer giữ tối đa một delivery chưa ACK theo semantics RabbitMQ thông thường:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ParallelOrderingConfig {
    @Bean("twoConsumerFactory")
    public SimpleRabbitListenerContainerFactory twoConsumerFactory(
        ConnectionFactory connectionFactory
    ) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

### 8.2. Handler có độ trễ khác nhau

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ParallelOrderingListener {
    @RabbitListener(
        queues = "lab.spring.ordering.q",
        containerFactory = "twoConsumerFactory"
    )
    public void receive(Message message) throws InterruptedException {
        String id = new String(
            message.getBody(), StandardCharsets.UTF_8
        );

        System.out.println("START " + id +
            " on " + Thread.currentThread().getName());

        // CHỈ DÙNG TRONG LAB: mô phỏng M1 chậm hơn M2.
        if ("M1".equals(id)) {
            Thread.sleep(2_000);
        } else {
            Thread.sleep(100);
        }

        // Với nghiệp vụ thật: gọi transactional service, commit
        // và kiểm tra idempotency/version trước khi return.
        System.out.println("FINISH " + id);
    }
}
```

Với hai consumers đã khởi tạo, M1 có thể vào consumer thứ nhất còn M2 vào consumer thứ hai khi consumer thứ nhất đang xử lý; `FINISH M2` có thể xuất hiện trước `FINISH M1`. **Đây là thí nghiệm phụ thuộc thời điểm**; muốn tái hiện chắc chắn, dùng bài Java có latch ở phần 7.

Các điểm cần tránh:

- `AcknowledgeMode.AUTO` của Spring **thường ACK sau khi listener trả về thành công**, khác với AMQP `autoAck=true` vốn không đợi business xử lý.
- Nếu listener chỉ đưa task vào executor RAM rồi return, Spring AUTO có thể ACK trước khi task thật sự hoàn tất: **không an toàn** cho dữ liệu quan trọng.
- `setPrefetchCount(1)` được áp dụng cho **mỗi consumer**, không làm hai consumers trở thành một.
- Trong Spring Boot, một `@RabbitListener` với concurrency=2 thực sự tạo hai consumer đang cạnh tranh; nếu có 3 pods thì có thể có tổng cộng 6 consumers.
- Khi listener lỗi, requeue/retry phụ thuộc container/error handler; phải thiết kế delayed retry, DLX/DLQ, không để exception tạo vòng lặp nóng.

### 8.3. Cấu hình qua application.yml

Nếu dự án dùng **simple listener container** do Spring Boot tự cấu hình, có thể đặt:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 2
        max-concurrency: 2
        prefetch: 1
        acknowledge-mode: auto
```

Những giá trị này chỉ có tác dụng với listener/container chịu ảnh hưởng từ auto-configuration tương ứng; **custom container factory** có thể dùng cấu hình riêng. Tránh nghĩ mọi listener đều đồng thời bị giới hạn bởi một cấu hình global mà không kiểm tra runtime.

### 8.4. Khi bắt buộc xử lý tuần tự

Đối với một queue và một instance duy nhất, có thể khởi đầu bằng:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
```

Nhưng nếu **hai pods** cùng subscribe queue, tổng cộng vẫn có **hai consumers**. Muốn một active consumer trên toàn queue, cần điều phối deployment hoặc sử dụng **Single Active Consumer** trên queue được hỗ trợ; listener vẫn phải xử lý/ACK tuần tự và kiểm tra các tình huống failover/redelivery.

**Đừng nhầm** Spring `@Order` trên beans hoặc thứ tự chạy method trong JVM với thứ tự RabbitMQ phân phối delivery cho nhiều consumers.

## 9. Thiết kế theo phạm vi: global ordering hay ordering theo aggregate?

Không phải mọi sự kiện cần thứ tự toàn hệ thống. Nếu order `ORD-1` và `ORD-2` không phụ thuộc nhau, chúng có thể xử lý song song mà vẫn đúng. Thường yêu cầu thật là:

> Với **cùng một `orderId`**, các thay đổi trạng thái phải được áp dụng theo `aggregateVersion` hợp lệ; các order IDs khác nhau được phép xử lý song song.

### 9.1. Ba cấp bảo đảm

| Phạm vi | Ví dụ | Thiết kế có thể dùng | Đánh đổi |
|---|---|---|---|
| Không cần thứ tự | Ghi metric độc lập, notification không phụ thuộc nhau | Competing consumers, prefetch/concurrency phù hợp, idempotency | Throughput tốt nhất |
| **Per-key/per-aggregate order** | `OrderCreated` → `OrderPaid` cùng `orderId` | Shard ổn định theo key, single active per shard, version guard | Tăng complexity routing và balancing |
| Một thứ tự **toàn cục** | Một chuỗi nghiệp vụ duy nhất có phụ thuộc tuyến tính | Single ordered writer/queue/active serial consumer và failure handling | Dễ bottleneck, failover khó, throughput hạn chế |

Một strict total order từ **nhiều publishers độc lập** cần upstream phát ra **thứ tự được thống nhất**; chỉ thay đổi số consumers không tự tạo total order cho các giao dịch xuất phát song song.

### 9.2. Một hàng đợi một consumer: dễ nhưng khó scale

Thiết kế đơn giản:

```text
Publisher (một nguồn có thứ tự)
  → one queue
  → one active consumer
  → prefetch=1
  → xử lý đồng bộ + DB commit + ACK
```

Ưu điểm: giảm mạnh việc M2 hoàn thành trước M1 **khi hai message được enqueue đúng thứ tự**. Hạn chế:

- Một consumer là điểm nghẽn; các order IDs độc lập phải xếp hàng.
- Message gây lỗi/timeout lâu có thể gây **head-of-line blocking**.
- Retry/requeue, publisher duplication, channel recovery, TTL/priority và failover vẫn cần xử lý.
- Nếu DB state trước đó đã không đúng version, serial consumer không tự sửa dữ liệu.

### 9.3. Một queue cho mỗi orderId thường không thực tế

Tạo hàng trăm nghìn hoặc hàng triệu queues cho từng `orderId` làm tăng chi phí metadata, connections, policies, monitoring và vận hành của RabbitMQ. Khi số key lớn, nên dùng **một số shard queues hữu hạn** và hash business key, thay vì cấp một queue cho mỗi đơn hàng.

## 10. Sharding: nhiều queue song song nhưng mỗi orderId đi đúng một shard

Giả sử bạn có 16 shard queues:

```text
orders.shard.00.q
orders.shard.01.q
...
orders.shard.15.q
```

Publisher tính **routing key xác định** từ `orderId`:

```java
static String shardKey(String orderId, int shardCount) {
    int shard = Math.floorMod(orderId.hashCode(), shardCount);
    return "orders.shard." + shard;
}
```

Với direct exchange:

```text
Exchange: orders.shards.x (direct)
Routing key: orders.shard.0 → orders.shard.00.q
Routing key: orders.shard.1 → orders.shard.01.q
...
Routing key: orders.shard.15 → orders.shard.15.q
```

Lưu ý **tên queue** và **routing key** không bắt buộc giống nhau; binding phải nối đúng cặp. Trong ví dụ, key chứa số nguyên `0..15`, còn queue name có thể zero-pad `00..15`.

```mermaid
flowchart TD
    P["Publisher / outbox dispatcher"] --> H["Hash(orderId) mod 16"]
    H --> X{"Direct exchange<br/>orders.shards.x"}
    X -->|"orders.shard.0"| Q0[("shard 00")]
    X -->|"orders.shard.1"| Q1[("shard 01")]
    X -->|"..."| QN[("shard 02..15")]
    Q0 --> C0["Một active serial<br/>consumer của shard 00"]
    Q1 --> C1["Một active serial<br/>consumer của shard 01"]
    QN --> CN["Một active serial<br/>consumer mỗi shard"]
```

### 10.1. Điều kiện quan trọng để sharding thực sự bảo vệ ordering

1. Cùng một `orderId` luôn hash vào **cùng shard** trong giai đoạn dữ liệu đang hoạt động.
2. Trong mỗi shard, không để các events của cùng key commit song song một cách mất kiểm soát: dùng một active serial consumer hoặc một per-key scheduler có hợp đồng rõ ràng.
3. **Publisher phải phát event theo thứ tự của aggregate**, không chỉ gán cùng routing key. Hai dispatcher workers song song vẫn có thể gửi version 2 trước version 1 vào cùng shard.
4. Consumer phải kiểm tra `aggregateVersion` và idempotency; đây là lớp an toàn khi mất ACK, retry hoặc redrive.
5. Khi **thay đổi số shard**, hash modulo thay đổi mapping của nhiều orders. Phải có kế hoạch draining/migration/versioned routing; không đổi `16` thành `32` rồi hy vọng các event cũ/mới vẫn theo một queue.

**Hash collisions giữa hai order IDs không làm hai order sai đích**, nhưng có thể làm chúng chia sẻ một serial worker, ảnh hưởng throughput. Nếu một order quá nóng, shard đó có thể thành bottleneck dù các shard khác rảnh.

### 10.2. Sharding không tự giải quyết retry gaps

Một event version 1 bị đưa sang delayed retry queue; version 2 vẫn vào shard chính. Nếu consumer xử lý version 2 ngay, cùng shard cũng không ngăn đảo thứ tự. Cần business version guard và **cơ chế chờ/reconcile có giới hạn** cho những key đang thiếu phiên bản.

Các phương án gồm:

- Tạm **giữ riêng per-key** những event chưa thể apply, lưu bền và báo gap.
- Chặn/không tiếp tục một key gặp lỗi trong cùng serial scheduler, nhưng cho keys khác tiếp tục nếu kiến trúc cho phép.
- Đưa key vào reconciliation workflow, truy vấn state nguồn và replay theo thứ tự được xác minh.
- Dùng transactional state machine không yêu cầu mọi event đến theo thứ tự, nếu bài toán cho phép.

Không dùng `basicNack(requeue=true)` vô hạn với event version 2 đang thiếu version 1: nó có thể tạo hot retry loop, chiếm CPU và làm phiên bản còn thiếu không được xử lý kịp.

## 11. Kiểm soát đúng thứ tự bằng transaction và aggregate version

**Thứ tự đúng** thường phải là một ràng buộc **của database và nghiệp vụ**, không chỉ là một giả định về lịch giao message. Nếu cùng `orderId` có event versions 1, 2, 3, consumer chỉ được áp dụng version **`current + 1`** khi đó là loại state projection yêu cầu từng bước liên tiếp.

### 11.1. Một state machine theo version

Giả sử database đã có trạng thái ban đầu:

```text
Order ORD-501: last_version=0, status=NEW

Event v1: status=CREATED
Event v2: status=PAID
Event v3: status=SHIPPED
```

Khi consumer nhận event:

| `incomingVersion` | `lastVersion` trong DB | Kết quả cần xét |
|---:|---:|---|
| 1 | 0 | Đúng phiên bản kế tiếp → apply v1 |
| 2 | 1 | Đúng phiên bản kế tiếp → apply v2 |
| 3 | 1 | Thiếu v2 → **gap**, không áp dụng v3 ngay |
| 1 | 2 | Event cũ/stale → phân loại theo hợp đồng nghiệp vụ, không ghi đè version 2 |
| 2 | 2 | Duplicate hoặc xung đột phiên bản → kiểm tra event ID/payload |

**Không phải mọi business domain đều cần mọi version liên tiếp.** Chẳng hạn một phép ghi giá trị snapshot mới nhất có thể cho phép bỏ qua version cũ, nhưng một chuỗi lệnh trừ tiền, trừ tồn kho hoặc gửi thông báo phụ thuộc từng bước thường **không thể** bỏ qua event chỉ vì version thấp hơn. Cần định nghĩa rõ invariant.

### 11.2. Schema PostgreSQL cho projection và inbox

```sql
CREATE TABLE IF NOT EXISTS order_projection (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    last_version BIGINT NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'NEW',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE IF NOT EXISTS processed_order_events (
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    event_version BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_name, event_id)
);

-- LAB: state ban đầu của một aggregate đã được bootstrap.
INSERT INTO order_projection(tenant_id, order_id)
VALUES ('tenant-demo', 'ORD-501')
ON CONFLICT DO NOTHING;
```

Kết hợp **hai loại bảo vệ**:

1. **Inbox unique key** ngăn một `eventId` tạo side effect lặp do publisher retry/consumer redelivery.
2. **Version guard** ngăn một event `v3` ghi đè `v1` khi `v2` còn thiếu, kể cả event IDs đều khác nhau.

Nếu một event ID bị tái sử dụng với payload khác, phải coi là lỗi hợp đồng dữ liệu, không tự động bỏ qua. Với hệ thống nhiều tenant, key cần bao gồm `tenant_id` ở các phạm vi ID không duy nhất toàn cục.

### 11.3. Spring service áp dụng event một cách có điều kiện

Ví dụ Spring JDBC dưới đây minh họa cách thực thi trên **cùng PostgreSQL database**, có Spring transaction manager tương ứng. Một listener có thể gọi service này **đồng bộ** rồi chỉ ACK khi service đã commit.

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class VersionedOrderProjector {
    private final JdbcTemplate jdbc;

    public record Event(
        String tenantId,
        String eventId,
        String orderId,
        long version,
        String newStatus
    ) { }

    public enum Outcome { APPLIED, DUPLICATE }

    public static final class VersionConflict
        extends RuntimeException {
        public VersionConflict(String message) {
            super(message);
        }
    }

    public VersionedOrderProjector(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Outcome apply(Event e) {
        if (e.version() < 1) {
            throw new IllegalArgumentException("Version không hợp lệ");
        }

        int inserted = jdbc.update(
            "INSERT INTO processed_order_events " +
            "(tenant_id,consumer_name,event_id,order_id,event_version) " +
            "VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING",
            e.tenantId(), "order-projection",
            e.eventId(), e.orderId(), e.version()
        );
        if (inserted == 0) {
            // Production: so khớp event ID trùng với order/version/
            // payload hash đã lưu để phát hiện ID bị tái sử dụng.
            return Outcome.DUPLICATE;
        }

        int updated = jdbc.update(
            "UPDATE order_projection SET status=?, " +
            "last_version=?, updated_at=now() " +
            "WHERE tenant_id=? AND order_id=? AND last_version=?",
            e.newStatus(), e.version(), e.tenantId(),
            e.orderId(), e.version() - 1
        );
        if (updated != 1) {
            // RuntimeException làm rollback cả inbox INSERT.
            // Không ACK nhầm một event chưa được áp dụng.
            throw new VersionConflict(
                "Missing/stale/conflicting version for " +
                e.orderId() + " incoming=" + e.version()
            );
        }
        // Transaction commit khi Spring proxy method return.
        return Outcome.APPLIED;
    }
}
```

Ví dụ giả định record `order_projection` ban đầu đã tồn tại ở version 0; nếu event đầu tiên có nhiệm vụ **tạo** projection, cần thêm bước bootstrap/insert có điều kiện cùng transaction. Không bỏ qua yêu cầu xử lý initial state và quyền tenant chỉ vì demo đã seed trước.

**Tại sao đủ an toàn với hai consumers đồng thời?** Lệnh `UPDATE ... WHERE last_version=version-1` chỉ thành công nếu trạng thái DB phù hợp khi transaction xử lý; những transaction xung đột trên cùng row phải chờ và được DB kiểm tra lại điều kiện. Unique constraint của inbox bảo vệ event ID. Khi `UPDATE=0`, toàn bộ transaction (kể cả dấu inbox mới) rollback, không lừa hệ thống rằng sự kiện đã được áp dụng.

Tuy nhiên, câu lệnh **không tự bảo đảm recovery khi version bị thiếu**. Workflow phải phân biệt stale event với gap; nếu M2 đến trước M1, M2 phải được lưu/hoãn để thử lại sau khi M1 hoàn tất (hoặc reconcile từ nguồn). Không để Spring mặc định requeue M2 **vô hạn, tức thời**.

### 11.4. Vì sao `SELECT ... FOR UPDATE` chưa đủ?

Row lock có thể đảm bảo hai transactions không cập nhật cùng row **đồng thời**, nhưng **không xác định transaction nào lấy lock trước**. Consumer B có thể vào database trước dù message B được giao sau. Nếu handler chỉ “ghi trạng thái mới” sau khi lock, B vẫn có thể tạo thứ tự sai.

Row locking nên kết hợp với **version expectation, invariants và idempotency**. Khi cần serial xử lý từ upstream, cũng phải kiểm tra ordering của dispatcher/publisher, không chỉ locking tại DB.

### 11.5. Side effect bên ngoài DB cần thêm cơ chế

Nếu mỗi version dẫn tới gửi email hoặc gọi payment provider, việc bỏ qua bản đã xử lý trong inbox giúp ngăn duplicate **chỉ đối với phần side effect được kiểm soát nguyên tử trong DB**. HTTP API ngoài không tự rollback cùng transaction:

- Sử dụng business operation ID ổn định làm idempotency key tại provider khi được hỗ trợ.
- Ghi command/outbox trong transaction, dispatch có giới hạn tải, đối soát outcome chưa rõ.
- Không dùng version guard như lý do để bỏ qua mọi email/charge của version cũ nếu chúng thực sự là thao tác phải chạy.

## 12. Giữ thứ tự từ nguồn phát: publisher và transactional outbox

### 12.1. Cùng queue không giúp nếu publisher gửi v2 trước v1

Giả sử ứng dụng tạo events theo order:

```text
DB transaction tạo v1 → outbox row v1
DB transaction tạo v2 → outbox row v2
```

Nếu **hai outbox dispatchers** chạy song song, dispatcher B có thể publish v2 trước khi dispatcher A publish v1. Broker có thể **enqueue đúng thứ tự nhận v2 rồi v1**, nhưng business đã cần v1 trước.

```mermaid
sequenceDiagram
    autonumber
    participant DB as Outbox DB
    participant D1 as Dispatcher A
    participant D2 as Dispatcher B
    participant Q as RabbitMQ queue
    DB->>D1: Claim v1 (chậm)
    DB->>D2: Claim v2 (nhanh)
    D2->>Q: Publish v2 trước
    D1->>Q: Publish v1 sau
    Note over Q: Broker không tự sửa business sequence
```

Để giữ thứ tự theo aggregate khi phát:

1. Tạo **aggregate version** trong transaction DB quản lý trạng thái nguồn, ví dụ increment version có khóa/optimistic concurrency.
2. Ghi **outbox row cùng transaction** với version được cấp.
3. Đảm bảo dispatcher xử lý các outbox records **cùng `orderId` tuần tự theo version**, dù cho phép các order IDs khác dispatch song song.
4. Publish đúng shard key và giữ `eventId` qua retry.
5. Consumer tiếp tục kiểm tra inbox + version, vì failures/replay vẫn có thể làm message đến bất ngờ.

### 12.2. Cẩn thận khi dùng `SKIP LOCKED`

Một câu truy vấn kiểu `SELECT ... FOR UPDATE SKIP LOCKED` giúp nhiều dispatchers claim các rows **không tranh nhau**, nhưng **tự nó không bảo đảm per-aggregate ordering**. Nếu row v1 đang bị dispatcher A lock, dispatcher B có thể skip v1 rồi claim v2 và gửi trước.

Khi ordering là bắt buộc, hãy dùng claim theo **aggregate/key**, ordering-aware scheduler hoặc một worker/partition nhất quán cho cùng key; đừng chỉ dựa vào `ORDER BY created_at` trên nhiều workers. Thời gian tạo row và thứ tự commit của transactions từ nhiều producers cũng cần được định nghĩa đúng.

### 12.3. Trạng thái outbox khi publisher confirm timeout

Nếu RabbitMQ đã nhận v1 nhưng publisher mất confirm, dispatcher có thể retry v1, tạo bản duplicate. Sau đó v2 có thể đang ở queue. **Đừng tạo event ID mới** cho v1 chỉ để phân biệt lần thử gửi:

```text
eventId=evt-ORD-501-v1      (ổn định)
publishAttemptId=attempt-A (lượt 1)
publishAttemptId=attempt-B (retry)
```

Consumer khử trùng theo `eventId` và xử lý theo `aggregateVersion`. Publisher confirm ACK chỉ cho biết broker đã nhận trách nhiệm với publish theo semantics queue, không xác nhận consumer đã commit v1 hay v2.

### 12.4. Tách business sequence khỏi timestamp

Không sử dụng `createdAt` từ các máy khác nhau như một total order được bảo đảm nếu đồng hồ có độ lệch, transactions commit khác thời điểm hoặc event đi qua nhiều pipelines. Một **sequence tăng đơn điệu theo aggregate và được cấp ở nguồn sự thật** thường đáng tin cậy hơn cho ràng buộc `version = current + 1`.

## 13. Chọn kiến trúc theo loại nghiệp vụ

### 13.1. Khi nào không cần strict ordering?

Một số phép cập nhật có thể thiết kế để **không phụ thuộc thứ tự message**:

- Ghi mỗi `eventId` thành một dòng lịch sử độc lập, có unique key.
- Cộng gộp dữ liệu bằng các phép toán có tính kết hợp/giao hoán và xử lý duplicate đúng cách.
- Cập nhật read model bằng **snapshot chứa full state + version**: chỉ nhận snapshot mới nhất, không đòi đủ từng event trung gian, **nếu hợp đồng domain cho phép**.
- Gửi các notification độc lập không có causal dependency; vẫn cần idempotency và rate limiting.

Ví dụ với **full snapshot** của order:

```sql
UPDATE order_read_model
SET status = :full_snapshot_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version < :incoming_version;
```

Trong mô hình này, v3 có thể thay v1 mà không cần v2 **chỉ khi v3 chứa trạng thái đầy đủ cần thiết và không bỏ qua side effect bắt buộc**. Câu SQL là fragment minh họa với các named parameters do framework bind; không phải cú pháp psql chạy độc lập.

Ngược lại, với event dạng `InventoryReserved(quantity=2)` rồi `InventoryReleased(quantity=2)` hoặc các lệnh ghi sổ kế toán, bỏ qua phiên bản trung gian có thể làm sai sổ. **Không dùng last-write-wins chỉ để che giấu lỗi ordering** nếu nghiệp vụ không chấp nhận.

### 13.2. So sánh các lựa chọn

| Yêu cầu | Thiết kế thường phù hợp | Rủi ro phải quản lý |
|---|---|---|
| Các công việc không phụ thuộc nhau | Nhiều competing consumers; prefetch/concurrency theo capacity | Duplicate, retry loop, downstream overload |
| Cần thứ tự trong **một orderId** | Shard cố định theo key, một active serial consumer mỗi shard, version guard | Hot key, shard rebalance, delayed retry gaps |
| Cần một thứ tự toàn queue trong lab/dịch vụ nhỏ | Một active consumer, prefetch=1, commit + ACK tuần tự | Bottleneck, failover/requeue, order nguồn phát |
| Cần throughput cao nhưng có causal dependency | Schedulers theo key, bounded per-key queues, DB version checks | Deadlocks/head-of-line blocking, state store/rebalance |
| Chỉ cần **state cuối đúng**, không cần mọi event side effect | Versioned full snapshot / idempotent state updates | Mất dữ liệu nếu event trung gian có ý nghĩa |
| Cần xử lý transaction tài chính theo thứ tự | Business operation IDs, ledger/state machine, ordered partition, reconciliation | External APIs, compensation, auditing |

### 13.3. Giới hạn số luồng không đồng nghĩa bảo đảm nghiệp vụ

Ví dụ `concurrency=1` trên **mỗi pod** vẫn có thể có hai consumers nếu deployment chạy hai pods. Ví dụ `prefetch=1` trên consumer có thể chỉ bảo đảm một message outstanding **ở consumer đó**, không ngăn event cùng `orderId` đang xử lý tại một queue/shard/worker khác.

Ngay cả với SAC, một event cũ được publisher replay hoặc consumer crash giữa commit và ACK cũng có thể được giao lại. **Exactly-once effect** cần idempotency và transaction, còn **ordered effect** cần version/state machine; hai yêu cầu độc lập và đều cần thiết khi domain có phụ thuộc.

### 13.4. Giới hạn tải để không đánh đổi correctness lấy throughput

Nếu shard 3 đang nóng, không nên bỏ ràng buộc tuần tự bằng cách tăng số consumers cạnh tranh trên shard đó mà không thay đổi invariant. Có thể:

1. Giảm input hoặc dùng bounded outbox dispatcher/backpressure.
2. Tách các operations thực sự **không phụ thuộc** sang các keys/pipelines khác.
3. Thêm shards nếu có migration plan an toàn cho active keys.
4. Tối ưu transaction, dùng batching có giữ thứ tự hoặc full snapshots nếu business cho phép.
5. Giám sát `oldest_message_age`/lag theo shard và latency của hot key.

Resource alarms, broker flow control và queue limits không giải quyết business ordering: chúng điều tiết tải và bảo vệ bộ nhớ/đĩa; thứ tự commit vẫn do concurrency và thiết kế consumer/DB quyết định.

## 14. Thực hành mở rộng: kiểm thử giả định về thứ tự

### 14.1. Chuẩn bị lab an toàn

Chỉ chạy trên RabbitMQ **lab/vhost riêng**, không purge hoặc đổi arguments của queue production. Management UI thường có tại `http://localhost:15672` nếu được bật; AMQP Java Client thường dùng listener `5672` hoặc TLS listener do môi trường định nghĩa.

Đặt `RABBITMQ_URI` bằng biến môi trường/secret, không ghi mật khẩu trong mã:

```text
amqp://<user>:<encoded-password>@localhost:5672/%2F
```

`%2F` biểu diễn vhost mặc định `/`. Dùng đúng broker/vhost/credentials của lab, có quyền khai báo exchange/queue/binding và publish/consume. **Bài Java phần 7 tạo topology ngẫu nhiên** để không ảnh hưởng tài nguyên khác.

### 14.2. Phép thử A — Hai consumers, completion order đảo ngược

1. Chạy `OutOfOrderCompletionLab`.
2. Quan sát M1 được publish và xác nhận SLOW đã nhận **trước** khi FAST subscribe.
3. Sau đó M2 được publish và FAST nhận.
4. Kiểm tra dòng:

```text
Commit order (simulated): [FAST:M2, SLOW:M1]
```

5. Ghi lại vì sao `prefetch=1` ở **mỗi consumer** vẫn cho phép hai messages Unacked trên toàn queue trong thời gian ngắn.

**Giải thích:** broker có thể giao theo thứ tự M1 rồi M2, nhưng hai consumers độc lập nên FAST hoàn tất M2 trước SLOW hoàn tất M1. Đây là thí nghiệm **đảo completion order**, không phải bằng chứng RabbitMQ enqueue sai thứ tự.

### 14.3. Phép thử B — Một consumer tuần tự

Trong vhost lab, dùng một queue độc lập đã cấu hình đúng, **chỉ một consumer**, prefetch=1, handler xử lý và ACK đồng bộ. Publish M1 rồi M2 từ một channel tuần tự, bảo đảm không có consumer thứ hai, không requeue hay message priority.

Quan sát M2 thường chỉ được giao sau khi M1 đã ACK, vì một consumer đang giữ M1 không còn prefetch credit. So sánh với thử nghiệm A.

**Giới hạn:** điều này chứng minh thứ tự trong **điều kiện lab**, không phải bảo đảm toàn cục nếu nhiều publishers, redelivery, priority hoặc operator replay xuất hiện về sau.

### 14.4. Phép thử C — Một consumer, xử lý async

Giữ một consumer nhưng cho nó nhận nhiều deliveries (`prefetch=10`) và dispatch hai business tasks sang executor độc lập. M1 sleep 2 giây, M2 sleep 100 ms; ACK chỉ sau task thực sự hoàn thành và theo đúng channel/ACK strategy.

**Kỳ vọng:** M2 có thể hoàn tất trước M1 dù chỉ có một AMQP consumer. Nếu code ACK ngay sau submit executor, bạn đã tạo thêm **rủi ro mất công việc** ngoài rủi ro đảo thứ tự.

Với Java Client, không tùy tiện gọi `basicAck(tag,true)` khi các tasks trên cùng channel chạy song song: ACK `multiple=true` còn có thể ACK cả delivery trước đó **chưa commit**. Dùng pattern ACK/channels được framework/client hỗ trợ và giữ concurrency/thread safety rõ ràng.

### 14.5. Phép thử D — Retry làm xuất hiện version gap

Trên queue/DB lab:

1. Gửi event `ORD-501,v1`; giả lập lỗi tạm và cho nó vào delayed retry workflow.
2. Gửi event `ORD-501,v2` tới main queue.
3. Quan sát v2 đến worker trước khi v1 quay lại.
4. Chạy version guard ở phần 11: `UPDATE ... last_version=1` của v2 không thành công nếu DB vẫn ở version 0.
5. Đưa v2 vào nơi chờ/reconciliation **bền vững và có giới hạn**, không requeue nóng; sau khi v1 được áp dụng, xử lý v2.

**Kỳ vọng:** version guard chặn business commit lệch thứ tự. Nếu code chỉ log sự kiện rồi ACK v2, bạn có thể đã bỏ mất một transition cần thiết.

### 14.6. Phép thử E — Hai publishers cùng aggregate

Hai publishers/dispatchers cùng phát event của `ORD-501` qua **hai channels**. Thay đổi thời gian gửi để v2 có thể tới broker trước v1. Quan sát queue nhận theo thứ tự **broker thực sự nhận**, không theo business version tự suy đoán.

**Kỳ vọng:** queue không làm nhiệm vụ “sort by aggregateVersion” nếu không có cơ chế đặc biệt. Muốn thứ tự từ upstream, cần ordered outbox dispatcher hoặc kiến trúc partition per key và version guard ở consumer.

### 14.7. Phép thử F — Single Active Consumer và failover

Tạo **queue lab mới** với `x-single-active-consumer=true`, hai subscribers và `prefetch=1). Quan sát chỉ một consumer active nhận message tại mỗi thời điểm. Cho active consumer dừng khi đang giữ delivery chưa ACK **trên lab riêng** và xem standby tiếp quản.

**Kỳ vọng:** SAC có thể bảo vệ trước việc hai consumers song song nhận từ queue, nhưng channel/connection loss vẫn có thể redeliver. Nếu commit đã xảy ra trước ACK bị mất, vẫn cần inbox/idempotency; không tuyên bố SAC bảo đảm exactly-once.

### 14.8. Mẫu bảng ghi nhận

| Phép thử | Consumer thực tế | Điều cần so sánh | Kết luận |
|---|---:|---|---|
| A | 2, prefetch=1 | Delivery M1→M2, completion M2→M1 | Multiple consumers không bảo đảm completion order |
| B | 1, prefetch=1 | M1 hoàn tất rồi M2 | Tuần tự trong điều kiện được kiểm soát |
| C | 1, prefetch=10, async worker tasks | Thứ tự nhận vs thread completion | Một consumer vẫn có thể re-order bằng async |
| D | Consumer có retry/delay | Version gap và DB guard | Retry có thể cho event mới vượt event cũ |
| E | 2 publishers/channels | Publish/queue order vs business version | Broker không suy ra causal order từ payload |
| F | SAC + standby | Active/failover/redelivery | SAC giới hạn active receivers, không loại bỏ duplicates |

**Không dùng một tỷ lệ phân phối chính xác** như 50/50 hoặc một lịch commit cố định làm assertion cho những phép thử chạy không có latch/điều phối. Lịch thread, network và listener startup có thể khác mỗi lần; kiểm tra invariant và business version đáng tin cậy hơn.

## 15. Giám sát và xử lý sự cố thứ tự

### 15.1. Broker metrics không đủ nói về thứ tự nghiệp vụ

| Metric/tín hiệu | Quan sát ở đâu | Hiểu được gì? | Không chứng minh |
|---|---|---|---|
| `messages_ready` | Queue | Message còn chờ delivery | Thứ tự commit nghiệp vụ |
| `messages_unacknowledged` | Queue | Delivery broker đã giao nhưng chưa ACK | Event nào đã commit DB |
| `consumer_count` | Queue | Bao nhiêu consumers đang subscribe | Có bao nhiêu active serial business processors |
| Deliver/ACK rates | RabbitMQ/ứng dụng | Tốc độ giao và xác nhận | ACK theo business version tăng dần |
| Redelivery/nack rate | RabbitMQ/ứng dụng | Giao lại/retry nhiều hay ít | Redelivery đã gây side effect trùng hay không |
| `prefetch_count` | Consumer/channel | Hạn mức delivery chưa ACK | Thread concurrency hoặc thứ tự xử lý |
| DLQ depth/retry age | DLQ và app | Có version nào đang chờ retry/reconcile | Các version mới có thể commit an toàn |
| Publisher confirm latency | Publisher | Broker chấp nhận publish chậm/nhanh | Consumer đã xử lý hoặc order đúng |
| Queue age/shard lag | Broker/app | Shard nào backlog hoặc hot key | Tất cả aggregate có progress đồng đều |

RabbitMQ Management UI có thể cập nhật theo chu kỳ, và `Ready=0` chỉ nói tại thời điểm quan sát không còn message Ready; consumer có thể đang giữ Unacked hoặc đã ACK mà business chưa được ghi đúng nếu ứng dụng sai thứ tự.

### 15.2. Metrics ứng dụng nên tự xuất

Đề xuất:

```text
order_event_received_total{service, shard}
order_event_applied_total{service, shard}
order_event_duplicate_total{service, shard}
order_event_version_gap_total{service, shard}
order_event_stale_total{service, shard}
order_event_commit_latency_seconds{service, shard}
order_event_gap_age_seconds{service, shard}
outbox_oldest_pending_age_seconds{publisher, shard}
outbox_unknown_confirm_total{publisher, shard}
```

Các tên trên là **tên minh họa do ứng dụng instrument**, không khẳng định RabbitMQ hoặc Spring AMQP tự xuất đúng các metric này.

**Không gắn `eventId`/`orderId` vào label của mọi time series**: cardinality có thể bùng nổ. Đưa event ID, aggregate ID, incomingVersion, currentVersion, shard, correlation/trace ID và tình trạng xử lý vào structured logs/traces theo chính sách quyền và retention. Với dữ liệu nhiều tenant, che/mã hóa các trường nhạy cảm.

### 15.3. Chẩn đoán theo triệu chứng

| Hiện tượng | Điều cần nghi ngờ | Hành động |
|---|---|---|
| M2 commit trước M1 | Có nhiều consumers/async tasks, version guard thiếu | Kiểm tra concurrency, prefetch và DB versions |
| `prefetch=1` nhưng vẫn đảo completion | Có nhiều consumers cùng queue | Đếm tổng pods/consumers, không chỉ mỗi instance |
| Chạy một consumer nhưng log `FINISH M2` trước M1 | Handler dispatch async | Kiểm tra executor queue/tasks và ACK timing |
| Event version 3 đến khi DB đang version 1 | Version 2 bị delay/retry/DLQ hoặc upstream publish sai | Tìm v2, khoanh vùng gap, không cập nhật v3 mù |
| Cùng event ghi DB hai lần | Thiếu inbox unique key/transaction | Thêm idempotency và kiểm tra retry/publisher duplicates |
| SAC active chuyển nhưng thấy redelivery | Consumer cũ mất connection trước ACK | Dùng inbox, graceful shutdown và kiểm tra failover |
| Thay số shards rồi orderId đổi queue | Hash modulo thay đổi | Rollout versioned routing/drain với migration plan |
| Queue Ready thấp nhưng SLA ordering lỗi | Consumer vẫn ACK đều, DB overwrite stale data | Quan sát business version/gap, không chỉ queue metrics |
| Message priority cao được xử lý trước event cũ | Message priority đang đổi lựa chọn delivery | Xem queue type, policy và business requirements |
| `multiple=true` làm message mất | ACK tag sau đã xác nhận cả delivery trước chưa commit | Dùng single ACK đúng channel và test concurrency |

### 15.4. Quy trình điều tra một order sai trạng thái

1. Xác định **business key** `tenantId + orderId` và trạng thái/version hiện tại trong DB.
2. Liệt kê các `eventId`, `aggregateVersion`, `eventType` được phát bởi nguồn có thẩm quyền; đối chiếu outbox rows.
3. Kiểm tra **publish attempts**, confirm/return/UNKNOWN, cùng shard routing key và queue đích.
4. Trích timeline `DELIVERED`, `HANDLER_STARTED`, `DB_COMMITTED`, `ACKED` theo event ID, chú ý clocks của các nodes có thể lệch; ưu tiên version và DB transaction order.
5. Kiểm tra số consumer thực tế, prefetch, async executors, retry queues, DLQ, SAC/failover.
6. Xác định liệu lỗi do **thiếu event**, **event lặp**, **event cũ ghi đè**, hay **side effect ngoài DB** được gọi sai thứ tự.
7. Khoanh vùng các keys bị ảnh hưởng, reconcile/replay có kiểm soát, không purge queue hoặc ép ACK hàng loạt để “hết backlog”.

### 15.5. Bảo mật và multi-tenant correctness

Routing key có thể chứa shard nhưng **không phải cơ chế authorization**. Nếu producer nhận `tenantId` trực tiếp từ request body không tin cậy rồi gửi event qua topic/direct exchange, consumer có thể cập nhật sai dữ liệu tenant dù ordering “đúng”.

- Lấy tenant identity từ auth context đã kiểm chứng.
- Dùng permissions/vhost và TLS/secret manager, áp dụng quyền tối thiểu.
- Đảm bảo inbox/version key chứa tenant nếu định danh chỉ duy nhất trong tenant.
- Khi phân shard, tránh dùng routing key hoặc log chứa PII không cần thiết; hash không tự ẩn được các ID nhạy cảm nếu log kèm raw key.
- Kiểm soát quyền DLQ replay; operator có thể phát event cũ bất ngờ, gây version conflicts.

## 16. Tự đánh giá và checklist thiết kế

### 16.1. Câu hỏi tình huống

**Câu 1.** Một queue có consumer A và B, mỗi consumer prefetch=1. Broker giao M1 cho A, rồi M2 cho B. A xử lý 2 giây, B xử lý 100 ms. Có thể M2 commit trước M1 không?

**Đáp án:** **Có.** Prefetch=1 áp dụng cho mỗi consumer; nó không ngăn hai consumers xử lý song song. Delivery order khác completion order.

**Câu 2.** Chỉ còn một AMQP consumer nhận từ queue với prefetch=20, nhưng callback đưa message vào thread pool 10 threads. Có chắc commit theo thứ tự nhận?

**Đáp án:** **Không.** Async tasks có thể hoàn tất ngược thứ tự. Muốn tuần tự, phải điều phối xử lý theo key và ACK sau khi task đã commit an toàn.

**Câu 3.** Publisher xác nhận M1 bằng publisher confirm ACK trước khi gửi M2. Có bắt được M1 commit xong trước M2 không?

**Đáp án:** **Không.** Publisher confirm chỉ báo broker chấp nhận publish theo semantics của queue, không đợi consumer hoặc DB commit.

**Câu 4.** Consumer B có `x-priority=10`, consumer A có `x-priority=0`. Đặt mức ưu tiên cao hơn có làm M1 chắc chắn hoàn tất trước M2?

**Đáp án:** **Không.** Consumer priority ưu tiên consumer nào còn khả năng nhận, không điều khiển business ordering hay completion timing.

**Câu 5.** Một classic priority queue có message v1 priority 0 và v2 priority 5. Nếu cả hai đang Ready, broker có thể giao v2 trước v1 không?

**Đáp án:** **Có thể**, theo cơ chế message priority của queue hỗ trợ. Điều đó có thể trái yêu cầu version order; không dùng message priority cho chuỗi event phụ thuộc nhau nếu chưa có guard.

**Câu 6.** Một queue bật Single Active Consumer nhưng active handler dispatch nhiều tasks song song. SAC có bảo đảm thứ tự commit?

**Đáp án:** **Không.** SAC giới hạn số consumer active nhận delivery, không tự tuần tự hóa các background tasks trong ứng dụng.

**Câu 7.** v2 bị đưa vào delayed retry 30 giây, v3 vẫn xử lý main queue. Tại sao cùng shard không bảo đảm correctness?

**Đáp án:** Retry tách v2 khỏi luồng chính; v3 có thể đến trước khi v2 được áp dụng. Cần version guard, lưu gap bền vững và reconciliation.

**Câu 8.** Hai dispatchers outbox dùng `ORDER BY created_at FOR UPDATE SKIP LOCKED`. Điều đó có chắc v1 publish trước v2 của cùng order không?

**Đáp án:** **Không.** Dispatcher B có thể skip row v1 đã bị lock rồi publish v2. Cần per-key ordered dispatch và version guard.

**Câu 9.** Một event version 4 đến khi DB đang ở version 2. Consumer làm gì?

**Đáp án:** Nếu domain yêu cầu mọi version, không commit v4; kiểm tra version 3 đang ở đâu, trì hoãn và reconcile có giới hạn. Không requeue nóng vô hạn và không bỏ qua v3 nếu nó có side effect bắt buộc.

**Câu 10.** v2 được giao lại sau khi DB đã commit v2 nhưng ACK trước đó thất lạc. Chỉ version guard có đủ để phân biệt duplicate an toàn?

**Đáp án:** **Chưa chắc.** Cần `eventId`/inbox idempotency để chứng minh đúng bản sự kiện đã được xử lý; cùng version nhưng payload khác phải được kiểm tra như xung đột dữ liệu.

**Câu 11.** Đổi shard count từ 8 sang 16 ngay trong khi backlog cũ chưa drain, có rủi ro gì?

**Đáp án:** Cùng `orderId` có thể được route sang queue khác trong khi event cũ còn xử lý, gây song song và đảo thứ tự. Cần migration/versioned routing/drain plan.

**Câu 12.** Khi M1 bị mất ACK, broker redeliver sau khi M2 đã commit, liệu đúng enqueue order có giúp chống double effect không?

**Đáp án:** Không. Redelivery có thể đến lại bất kể business đã commit; cần inbox và invariant nghiệp vụ, không dùng FIFO như cơ chế khử trùng.

### 16.2. Bài tập thiết kế

Thiết kế hệ thống xử lý `InventoryReserved`, `InventoryReleased` theo `sku + warehouseId` cho 20.000 SKU và 3 kho. Yêu cầu mỗi kho phải có số dư đúng nhưng nhiều SKU có thể xử lý song song.

1. Chọn khóa ordering và mô hình sharding (không tạo một queue trên mỗi SKU).
2. Chọn trường event ID, aggregate version và business operation ID.
3. Mô tả nguồn cấp version trong cùng transaction tạo sự kiện/outbox.
4. Thiết kế consumer SQL với unique inbox + version guard, xử lý duplicate và gap.
5. Nêu cách retry một event lỗi mà không để event mới của **cùng key** âm thầm vượt lên.
6. Thiết kế giám sát hot shard, version gap, DLQ, oldest message age và quyền tenant.

**Gợi ý:** dùng `warehouseId + sku` làm aggregate key, hash vào một số shards hữu hạn, single serial handler theo key, inbox unique ID và version check. Với phép cập nhật tồn kho cần kiểm tra invariant (số lượng không âm, đúng reservation ID), không chỉ cập nhật `lastVersion`. Nếu retry một version, park/reconcile các events sau của **cùng key**, trong khi các keys độc lập có thể tiếp tục chạy nếu scheduler hỗ trợ.

### 16.3. Checklist trước production

- [ ] Đã định nghĩa ordering theo **toàn hệ thống, từng queue, từng `orderId` hay một loại side effect**.
- [ ] Không đồng nhất publish/enqueue/delivery order với business commit/ACK order.
- [ ] Đã đo đúng **số consumers thực tế** qua pods, listener concurrency và prefetch.
- [ ] Không nhầm consumer priority, message priority và Single Active Consumer.
- [ ] Nếu cần serial processing, handler **không** đưa việc vào executor song song thiếu kiểm soát.
- [ ] `aggregateVersion` được cấp từ nguồn có thẩm quyền và được ghi với outbox trong transaction.
- [ ] Outbox dispatcher không cho v2 vượt v1 của cùng aggregate do claim/parallel publish.
- [ ] Có transactional inbox hoặc unique business operation key chống publisher duplicate và consumer redelivery.
- [ ] Có DB version guard/conditional update phù hợp với domain, xử lý version gap và stale event.
- [ ] Retry/DLX/DLQ có backoff, giới hạn, retention và quy trình replay có kiểm soát; không tạo hot requeue loop.
- [ ] Shard routing ổn định với cùng key; thay đổi số shard có migration/drain plan.
- [ ] ACK sau khi transaction/side effect hoàn tất hoặc bàn giao bền vững; không dùng `multiple=true` thiếu kiểm soát.
- [ ] Có metrics về version gap, out-of-order, duplicate, shard lag và business commit latency.
- [ ] Đã thử hai consumers, một consumer async, retry delay, multi-publisher và failover trên **lab cô lập**.
- [ ] Đã xác minh tenant authorization, dữ liệu nhạy cảm, credentials và quyền replay DLQ.

## 17. Tài liệu tham khảo và tổng kết

Đối chiếu semantics theo **RabbitMQ/Spring AMQP version đang triển khai**:

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): ordering, consumers, queue properties và các lưu ý về redelivery.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, Single Active Consumer và consumer lifecycle.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery chưa ACK theo consumer.
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority): `x-priority` và cách broker ưu tiên consumer còn credit.
- [RabbitMQ — Priority Queues](https://www.rabbitmq.com/docs/priority): message priority, loại queue và giới hạn theo phiên bản.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): các cơ chế ACK khác nhau, NACK/requeue/redelivery và publishes.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, SAC, delivery limit và failover.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener concurrency, prefetch và acknowledgement modes.

**Tổng kết:** RabbitMQ có thể giao M1 trước M2 mà **consumer B vẫn hoàn tất M2 trước consumer A hoàn tất M1**. `prefetch=1` ở từng consumer không bảo đảm thứ tự trên toàn queue; consumer priority, publisher confirms, quorum replication hoặc một Single Active Consumer với handler bất đồng bộ cũng không tự bảo đảm business commit order.

Để đạt kết quả đúng khi dùng nhiều Java/Spring AMQP consumers, hãy xác định **phạm vi ordering nghiệp vụ**, cấp **version tại nguồn**, duy trì **ordered publishing theo key**, chọn **serial processing/sharding** khi cần, và luôn kiểm tra **idempotency + version invariant trong transaction**. Retry, dead-letter, redelivery và failover phải được xem là các tình huống bình thường để thiết kế hệ thống **không mất event và không áp dụng sai thứ tự**, chứ không chỉ là những lỗi hiếm gặp.
