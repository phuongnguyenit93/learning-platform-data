# Consumer ưu tiên và giới hạn bảo đảm công bằng trong RabbitMQ

## 1. Bài toán: consumer chính và consumer dự phòng cùng đọc một queue

Trong một hệ thống RabbitMQ, exchange định tuyến thông điệp vào queue dựa trên binding và routing key. Sau đó, **consumer** đăng ký nhận message để xử lý nghiệp vụ và gửi acknowledgement. Khi nhiều consumer cùng đăng ký **một queue**, RabbitMQ phải quyết định consumer nào nhận delivery tiếp theo.

Giả sử dịch vụ xử lý đơn hàng có hai nhóm worker:

- **Worker chính:** nằm gần cơ sở dữ liệu, tốc độ tốt, chi phí vận hành dự kiến thấp. Ưu tiên dùng nhóm này khi còn khả năng nhận.
- **Worker dự phòng:** chạy ở môi trường khác, vẫn hoạt động nhưng chỉ muốn nhận việc khi worker chính bị nghẽn, mất kết nối hoặc không thể nhận thêm delivery.

Đăng ký cả hai với cùng mức ưu tiên thường khiến broker phân phối message giữa các consumer sẵn sàng theo cơ chế gần **round-robin**. Nếu muốn broker **ưu tiên worker chính hơn**, RabbitMQ hỗ trợ **consumer priority**, truyền bằng argument `x-priority` lúc đăng ký `basic.consume`.

Điều quan trọng: **consumer priority là chính sách chọn consumer sẵn sàng, không phải bộ chia tải công bằng**. Một consumer ưu tiên thấp không được bảo đảm sẽ nhận 10%, 20% hay bất cứ tỉ lệ message cụ thể nào. Consumer ưu tiên cao có thể nhận gần như tất cả message hoặc bị giới hạn bởi prefetch và nhường cho nhóm ưu tiên thấp.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích consumer priority `x-priority` và khác biệt với message priority, queue priority hay mức ưu tiên thread.
2. Mô tả cách RabbitMQ chọn consumer khi có nhiều độ ưu tiên, khi cùng mức ưu tiên và khi consumer bị blocked.
3. Phân tích tác động của `basic.qos`/prefetch, manual acknowledgement và concurrency đối với phân phối message.
4. Cấu hình high-priority/low-priority consumers bằng RabbitMQ Java Client và Spring AMQP.
5. Nêu rõ vì sao consumer priority **không bảo đảm fairness, quota, SLA hoặc thứ tự xử lý tuyệt đối**.
6. Thiết kế giám sát, thí nghiệm và chiến lược thay thế nếu cần công bằng theo tenant, loại công việc hoặc chi phí.

## 2. Cơ chế `x-priority` của consumer

### 2.1. Độ ưu tiên gắn với consumer, không gắn với queue

Khi một client AMQP 0-9-1 đăng ký consumer, nó có thể truyền:

```java
Map<String, Object> arguments = Map.of("x-priority", 10);
channel.basicConsume(
    "orders.work.q",
    false, // manual acknowledgement
    arguments,
    deliverCallback,
    cancelCallback
);
```

Ở đây:

- `x-priority` là **consumer argument** trong lệnh `basic.consume`.
- Giá trị là một **số nguyên**; giá trị càng lớn thì ưu tiên càng cao. RabbitMQ hỗ trợ cả số âm và số dương.
- Nếu không truyền `x-priority`, consumer có **mức ưu tiên mặc định là 0**.
- Mức ưu tiên được thiết lập **khi đăng ký consumer**, không phải field trong từng message.
- Consumer priority áp dụng khi **các consumer đang cạnh tranh nhận từ cùng một queue**.

| Consumer | `x-priority` | Ý nghĩa |
|---|---:|---|
| `worker-primary-A` | 10 | Nhóm được chọn trước khi còn khả năng nhận |
| `worker-primary-B` | 10 | Cùng nhóm ưu tiên cao, chia delivery với primary A khi cả hai sẵn sàng |
| `worker-standby` | 0 (hoặc bỏ qua argument) | Chỉ nhận khi các consumer mức cao hơn không thể nhận |
| `worker-last-resort` | -5 | Dự phòng mức thấp hơn nữa |

Không cần đặt số thật lớn như `999999` để “ép” broker giao nhiều message hơn: quan trọng là **thứ tự tương đối** giữa các mức, khả năng nhận và chính sách xử lý.

### 2.2. Quy tắc phân phối cần ghi nhớ

RabbitMQ áp dụng nguyên tắc:

1. Trong nhóm **consumer đang có thể nhận delivery ngay**, ưu tiên những consumer có `x-priority` lớn nhất.
2. Nếu có **nhiều consumer cùng mức ưu tiên cao nhất đang có thể nhận**, broker phân phối giữa chúng theo cơ chế round-robin thông thường.
3. Nếu toàn bộ consumer mức cao hơn **tạm thời không thể nhận** (ví dụ đã đạt prefetch hoặc mạng đang bị nghẽn), broker có thể giao message cho consumer mức thấp hơn còn khả năng nhận.
4. Broker **không đợi** consumer ưu tiên cao hết blocked nếu đã có consumer ưu tiên thấp sẵn sàng.
5. Khi consumer ưu tiên cao trở lại trạng thái nhận được delivery, các delivery tiếp theo lại được ưu tiên cho nhóm đó.

```mermaid
flowchart TD
    Q[("orders.work.q<br/>có message Ready")] --> H{"Có consumer ưu tiên cao nhất<br/>đang nhận thêm được?"}
    H -->|Có| C["Giao cho consumer ở nhóm ưu tiên cao nhất<br/>round-robin nếu có nhiều consumer ngang mức"]
    H -->|Không| L{"Có consumer mức ưu tiên thấp hơn<br/>nhận thêm được?"}
    L -->|Có| D["Giao cho consumer mức thấp đang sẵn sàng"]
    L -->|Không| W["Giữ message Ready cho tới khi<br/>một consumer có credit / kết nối"]
```

Sơ đồ này mô tả **quyết định giao một delivery**. Không thể từ đó suy ra thứ tự hoàn thành nghiệp vụ, thời gian ack hoặc tỷ lệ phân phối được bảo đảm.

### 2.3. Những điều `x-priority` không làm

Consumer priority **không**:

- Đổi thứ tự các message đang nằm trong queue theo `eventType` hoặc mức khẩn.
- Tạo thêm một bản message cho mỗi nhóm consumer.
- Tự giới hạn số message một tenant được phép gửi.
- Đảm bảo một consumer ưu tiên thấp nhận một tỉ lệ tối thiểu.
- Ngăn message đã được giao cho consumer thấp chuyển thành message “của consumer cao” khi consumer cao trở lại.
- Thay thế ack, retry, dead-letter, prefetch, rate limiting hoặc bảo mật.
- Là cơ chế ưu tiên CPU thread của Java hay bộ lập lịch của hệ điều hành.

Nếu business cần xử lý **message khẩn cấp trước message thường**, đó là một yêu cầu khác: hãy xem **message priority** hoặc **tách queue** phù hợp. Consumer priority chỉ ảnh hưởng **consumer được chọn** cho message tiếp theo.

## 3. “Sẵn sàng” và “bị chặn” phụ thuộc prefetch và mạng

### 3.1. Prefetch là số delivery chưa ack được phép giữ

Với consumer dùng manual ack:

```java
channel.basicQos(1);
```

Trong cách sử dụng RabbitMQ thông thường, `basicQos(1)` đặt giới hạn **một delivery chưa ack** cho mỗi consumer được áp dụng quy tắc này. Khi broker đã giao một message và chưa nhận ack, consumer đó không được cấp delivery mới vượt giới hạn. Đó là một lý do khiến nó tạm thời **blocked** về khả năng nhận message.

RabbitMQ có cách áp dụng prefetch theo consumer khác chi tiết AMQP 0-9-1 truyền thống: khi dùng `basicQos(count)` dạng thông thường (không `global`), hạn mức được áp dụng riêng cho mỗi consumer mới trên channel. Nếu cấu hình phạm vi global hoặc nhiều consumers/channels đặc biệt, phải kiểm tra semantics và giới hạn thực tế.

| Prefetch | Khi đã nhận message chưa ack | Hệ quả có thể gặp |
|---:|---|---|
| 1 | Consumer nhận tối đa một delivery chưa ack | Dễ quan sát việc high consumer bị blocked; hạn chế memory nhưng có thể giảm throughput |
| 10 | Có thể giữ tối đa 10 delivery chưa ack | High consumer còn credit lâu hơn, có thể lấy nhiều message trước low |
| 100 | Có thể giữ nhiều delivery chưa ack | Tăng pipeline nhưng cũng tăng memory, số message đã giao và độ trễ phát hiện sự cố |
| 0 | Không giới hạn theo prefetch count | Rủi ro một consumer nhận trước rất nhiều message; không thích hợp để chứng minh fairness |

**Manual ack** khác với `autoAck=true`: khi bật auto ack, broker không chờ ứng dụng xác nhận sau khi xử lý, nên prefetch không mang cùng ý nghĩa bảo vệ số công việc đang xử lý. Nếu ứng dụng cần xử lý đáng tin cậy, hãy ack sau khi nghiệp vụ thành công và dùng prefetch phù hợp.

### 3.2. Ví dụ: high bị blocked, low được giao việc

Giả sử:

```text
Queue: orders.work.q
Consumer HIGH: x-priority=10, prefetch=1, xử lý 2 giây/message
Consumer LOW:  x-priority=0,  prefetch=1, xử lý 0,2 giây/message
```

Một kịch bản giao message **có thể xảy ra**:

| Thời điểm | Consumer HIGH | Consumer LOW | Quyết định broker |
|---|---|---|---|
| t0 | Có credit, chưa nhận | Có credit | Message #1 có thể được giao HIGH |
| t1 | Giữ #1, chưa ack, hết credit | Có credit | Message #2 được giao LOW |
| t2 | Vẫn đang xử lý #1 | Đã ack #2, lại có credit | LOW có thể nhận thêm message |
| t3 | Ack #1, có credit trở lại | Có thể đang giữ message khác | Các delivery tiếp theo ưu tiên HIGH khi HIGH có khả năng nhận |

**Không suy ra** HIGH luôn nhận nhiều message hơn LOW. Với HIGH rất chậm và prefetch thấp, LOW có thể hoàn thành phần lớn workload trong khi HIGH bị blocked phần lớn thời gian. Đây là kết quả hợp lệ của chính sách ưu tiên **consumer sẵn sàng**, không phải broker đã đảo ưu tiên.

### 3.3. “Blocked” ở đây không hoàn toàn giống `connection.blocked`

Cần phân biệt:

- **Consumer bị blocked trong bộ lập lịch giao message:** không thể nhận thêm delivery vì đạt prefetch hoặc điều kiện vận chuyển; đây là điều kiện được cơ chế consumer priority xét đến.
- **Connection bị broker blocked do memory/disk resource alarm:** cơ chế flow control/backpressure đặc biệt ảnh hưởng chủ yếu hoạt động publish.
- **Consumer business logic chậm:** có thể làm delivery chưa ack giữ lâu và gián tiếp khiến consumer đạt prefetch.

Không dựa trên một flag `active` đơn lẻ của Management UI để kết luận consumer hiện đang đủ credit hoặc bị blocked theo logic ưu tiên. Trạng thái `active` được hiển thị còn phụ thuộc queue type và Single Active Consumer; nó **không phải** phép đo trực tiếp khả năng nhận theo prefetch tại mọi thời điểm.

## 4. Consumer priority không bảo đảm công bằng

### 4.1. Starvation ở nhóm ưu tiên thấp

Nếu HIGH luôn có credit, broker có thể liên tục chọn HIGH. LOW có thể chờ rất lâu mà không nhận được message nào, dù nó kết nối khỏe, đã subscribe đúng queue và có tài nguyên xử lý trống.

Đây là **starvation** hợp lệ của mô hình ưu tiên, không phải lỗi RabbitMQ. Consumer priority không có cơ chế bảo đảm “mỗi 10 message dành một message cho LOW”, không có aging mặc định cho consumer thấp và không tính tỉ lệ phân bổ CPU theo SLA.

```mermaid
sequenceDiagram
    autonumber
    participant Q as Queue
    participant H as Consumer HIGH (10)
    participant L as Consumer LOW (0)
    Q->>H: Deliver A
    H-->>Q: Ack A
    Q->>H: Deliver B
    H-->>Q: Ack B
    Q->>H: Deliver C
    Note over L: LOW vẫn subscribe nhưng có thể chưa nhận
    H-->>Q: Ack C
    Q->>H: Deliver D
```

Sơ đồ trên **có thể xảy ra** khi HIGH luôn nhận tiếp được. Nếu HIGH đạt prefetch hoặc bị nghẽn, LOW có thể bắt đầu nhận việc ngay.

### 4.2. Round-robin cùng ưu tiên cũng không phải SLA công bằng

Khi HIGH-A và HIGH-B đều có `x-priority=10`, RabbitMQ phân phối delivery giữa các consumer mức cao đang sẵn sàng theo round-robin. Tuy nhiên, **tổng số message xử lý thành công** có thể khác nhau vì:

- Khác biệt tốc độ xử lý khiến mỗi consumer đạt/giải phóng prefetch ở thời điểm khác nhau.
- Consumer có thể mất kết nối, bị cancel, bị nghẽn I/O hoặc bắt đầu không cùng thời điểm.
- Message bị nack/requeue, retry hoặc consumer bị crash có thể được giao lại.
- Thời gian hoàn thành của nghiệp vụ không giống thời gian broker giao delivery.
- Việc scale thêm consumer hoặc listener concurrency thay đổi tập consumer đang sẵn sàng.

Vì vậy, **round-robin khi đủ điều kiện** không đồng nghĩa “mỗi consumer nhận chính xác 50% message theo mọi cửa sổ thời gian” hay “mỗi tenant được hưởng cùng độ trễ”.

### 4.3. Fairness theo tenant cần cơ chế khác

Ví dụ `orders.shared.q` chứa message của `tenant=acme` và `tenant=nova`. Nếu một nhóm consumer đặt `x-priority=10` và nhóm khác đặt 0, RabbitMQ **không quan sát tenant ID để cấp tỷ lệ xử lý cho từng tenant**.

| Yêu cầu | Consumer priority có đáp ứng trực tiếp không? | Thiết kế nên xem xét |
|---|---|---|
| Ưu tiên worker chính, worker khác chỉ nhận khi primary blocked | **Có**, phù hợp | `x-priority` + manual ack/prefetch + giám sát |
| Mỗi tenant ít nhất 10% năng lực xử lý | **Không** | Fair scheduler và quota/rate limit ở ứng dụng, hoặc queue/shard riêng |
| Worker đắt tiền chỉ nhận khi nhóm thường quá tải | **Có thể**, nhưng không đo chi phí trực tiếp | Ưu tiên thấp, kết hợp giới hạn công suất và autoscaling |
| Message khẩn phải vượt message thường trong cùng backlog | **Không** | Message priority khi queue type hỗ trợ hoặc queue riêng |
| Đảm bảo thứ tự xử lý theo `orderId` | **Không** | Partition/key serialization, consumer concurrency phù hợp |
| Một consumer độc quyền xử lý, có failover dự phòng | **Không tương đương** | Single Active Consumer, kiểm tra khác biệt theo queue type/version |

### 4.4. Không coi consumer priority là giới hạn tỷ lệ lưu lượng

RabbitMQ không cung cấp **minimum guaranteed share** hay **weighted fair queueing** chỉ bằng `x-priority`. Nếu doanh nghiệp cam kết 95% sự kiện của tenant VIP xử lý dưới 500 ms, cần đo queue wait/processing latency của tenant VIP và dành đủ năng lực, chứ không chỉ đặt `x-priority=100` cho một consumer.

Khi phải chia tải có trách nhiệm, có thể sử dụng:

1. **Queue riêng theo nhóm/SLA** để cô lập backlog, retry và consumer pools.
2. **Shard queues** cố định để giới hạn số queue nhưng giảm phạm vi noisy neighbor.
3. **Rate limiting / bounded fair scheduler** ở producer và consumer.
4. **Per-tenant in-flight quota** và theo dõi latency từng tenant.
5. **Autoscaling** dựa trên backlog, consumer capacity, CPU và downstream latency.

## 5. Phân biệt consumer priority với các cơ chế khác

| Cơ chế | Được đặt ở đâu? | Tác động chính | Giới hạn |
|---|---|---|---|
| **Consumer priority** | `basic.consume` argument `x-priority` | Chọn consumer có ưu tiên cao hơn khi có credit | Không bảo đảm fairness hoặc sắp xếp message theo mức khẩn |
| **Message priority** | `BasicProperties.priority` và khả năng ưu tiên của queue | Xếp/chọn message ưu tiên trước khi giao | Tùy loại queue/version; message đã giao không được thu hồi |
| **Prefetch** | `basic.qos` / listener container | Giới hạn delivery chưa ack, tạo backpressure | Không chia công bằng workload theo tenant |
| **Manual acknowledgement** | Consumer channel | Xác nhận hoàn thành delivery | Không chống trùng nghiệp vụ nếu ack mất |
| **Single Active Consumer (SAC)** | Queue argument `x-single-active-consumer` | Chỉ một consumer active tại một thời điểm | Không dùng để chia message cho nhiều consumer cùng lúc |
| **Exclusive consumer** | Cờ lúc `basic.consume`, classic queue | Yêu cầu một consumer duy nhất | Không phù hợp cho các mô hình multi-consumer phổ biến |
| **Publisher confirms** | Publisher channel | Broker xác nhận trách nhiệm với publish | Không chứng minh consumer đã hoàn thành |

**Message priority và consumer priority là hai lớp độc lập.** Ví dụ classic priority queue có thể khai báo `x-max-priority`; publisher gửi `BasicProperties.priority` cho từng message. Nhưng muốn broker giao message cho **consumer cụ thể** khi có nhiều consumer thì phải dùng `x-priority` ở lúc `basic.consume`.

Với quorum queue, hỗ trợ message priority và các mức ưu tiên đã thay đổi theo phiên bản RabbitMQ; vì vậy không áp dụng cứng mọi ví dụ `x-max-priority` của classic cho quorum. Đối với **consumer priority**, vẫn cần đối chiếu với kiểu tiêu thụ và chế độ SAC của phiên bản đang dùng.

**SAC là trường hợp đặc biệt:** khi bật `x-single-active-consumer=true`, cơ chế chọn consumer active khác với dispatch ưu tiên thông thường. Trên quorum queue ở các phiên bản hỗ trợ preemption theo priority (RabbitMQ 4.0 trở lên), consumer có độ ưu tiên cao hơn có thể được chọn thay thế sau khi các delivery cũ được ack. Trên classic queue, không nên suy rằng consumer priority sẽ có cùng hành vi chuyển active như quorum SAC. Không dùng hai khái niệm thay thế cho nhau.

## 6. Java Client: hai consumer ưu tiên khác nhau trên cùng queue

Ví dụ sử dụng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client` 5.x) và Java 17+. Mục tiêu là **quan sát**, không phải chứng minh tỷ lệ giao chính xác. Chạy trên broker/vhost lab có quyền `configure`, `write`, `read`, và đặt `RABBITMQ_URI` qua biến môi trường.

### 6.1. Topology của bài lab

```text
Exchange: lab.consumer-priority.x       (direct, durable)
Queue:    lab.consumer-priority.q       (classic, durable)
Binding:  "work.created" -> lab.consumer-priority.q

Consumer HIGH: x-priority=10, prefetch=1, xử lý giả lập 1400 ms
Consumer LOW:  x-priority=0,  prefetch=1, xử lý giả lập 100 ms
Publisher:     24 message nhỏ, deliveryMode=2, publisher confirms
```

Hai consumer mở **connection và channel riêng**, để quan sát rõ luồng và không chia sẻ một channel Java từ nhiều thread. Cả hai đều dùng `autoAck=false` và chỉ gửi `basicAck` sau khi công việc giả lập hoàn tất.

```mermaid
flowchart LR
    PUB["Publisher"] -->|"work.created"| X{"Direct exchange<br/>lab.consumer-priority.x"}
    X --> Q[("lab.consumer-priority.q")]
    Q -->|"Nếu HIGH còn credit"| H["HIGH consumer<br/>x-priority=10<br/>prefetch=1"]
    Q -->|"Khi HIGH blocked"| L["LOW consumer<br/>x-priority=0<br/>prefetch=1"]
    H -.->|"basic.ack"| Q
    L -.->|"basic.ack"| Q
```

### 6.2. Mã Java chạy được trên lab

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ConsumerPriorityLab {
    private static final String EXCHANGE = "lab.consumer-priority.x";
    private static final String QUEUE = "lab.consumer-priority.q";
    private static final String ROUTING_KEY = "work.created";
    private static final int TOTAL = 24;

    // Một callback chỉ ack trên channel đã nhận delivery.
    private static DeliverCallback handler(
        String label,
        Channel channel,
        long delayMillis,
        AtomicInteger processed,
        CountDownLatch finished
    ) {
        return (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            try {
                // Mô phỏng tốc độ xử lý, KHÔNG sleep trong production.
                Thread.sleep(delayMillis);
                String payload = new String(
                    delivery.getBody(), StandardCharsets.UTF_8
                );
                System.out.println(label + " processed " + payload);

                // Demo: thay bằng validate, idempotency và commit.
                channel.basicAck(tag, false);
                processed.incrementAndGet();
                finished.countDown();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                // Nếu dừng trong lúc xử lý: trả lại message cho queue.
                // Production phải xử lý retry/redelivery có giới hạn.
                channel.basicNack(tag, false, true);
            }
        };
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);

        CountDownLatch finished = new CountDownLatch(TOTAL);
        AtomicInteger highCount = new AtomicInteger();
        AtomicInteger lowCount = new AtomicInteger();
        AtomicInteger returned = new AtomicInteger();

        try (Connection publisherConnection =
                 factory.newConnection("lab-priority-publisher");
             Connection highConnection =
                 factory.newConnection("lab-priority-high");
             Connection lowConnection =
                 factory.newConnection("lab-priority-low");
             Channel publisher = publisherConnection.createChannel();
             Channel high = highConnection.createChannel();
             Channel low = lowConnection.createChannel()) {

            publisher.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            publisher.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-queue-type", "classic")
            );
            publisher.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            // Prefetch trên channel tương ứng, trước basic.consume.
            high.basicQos(1);
            low.basicQos(1);

            high.basicConsume(
                QUEUE,
                false,
                Map.of("x-priority", 10),
                handler("HIGH", high, 1400, highCount, finished),
                consumerTag -> { }
            );
            low.basicConsume(
                QUEUE,
                false,
                Map.of("x-priority", 0),
                handler("LOW", low, 100, lowCount, finished),
                consumerTag -> { }
            );

            publisher.confirmSelect();
            publisher.addReturnListener(message ->
                returned.incrementAndGet()
            );

            for (int i = 1; i <= TOTAL; i++) {
                String eventId = "evt-lab-" + i;
                String body = "{\"eventId\":\"" + eventId + "\"}";
                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();

                publisher.basicPublish(
                    EXCHANGE, ROUTING_KEY, true, props,
                    body.getBytes(StandardCharsets.UTF_8)
                );
            }
            publisher.waitForConfirmsOrDie(10_000);
            if (returned.get() != 0) {
                throw new IllegalStateException(
                    "Có message không định tuyến được"
                );
            }

            if (!finished.await(60, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Consumer xử lý chưa xong trong thời gian lab"
                );
            }
            System.out.println(
                "HIGH=" + highCount.get() +
                ", LOW=" + lowCount.get()
            );
        }
    }
}
```

**Cách đọc mã:**

1. Mỗi consumer có một `Channel` riêng; `basicQos(1)` tạo một credit cho mỗi consumer. Ack dùng **delivery tag của chính channel nhận message**.
2. `Map.of("x-priority", 10)` và `Map.of("x-priority", 0)` được gửi ở **lời gọi basic.consume**, không nằm trong `queueDeclare` hay `BasicProperties`.
3. Khi HIGH đã nhận một message và đang ngủ 1400 ms, nó hết credit; LOW có thể được giao message và xử lý nhiều lượt nhanh hơn.
4. Khi HIGH ack và có credit trở lại, RabbitMQ lại có thể ưu tiên HIGH cho delivery mới. Không có quy tắc HIGH chắc chắn xử lý quá nửa tổng message.
5. Publisher dùng confirms, `mandatory=true` và return listener để không đồng nhất “publish method không ném lỗi” với “đã đến queue”. Phần này **độc lập** với consumer priority.
6. Chương trình chờ tối đa 60 giây rồi dừng; lỗi mạng, redelivery hoặc workload quá chậm có thể làm timeout. Đây là demo, chưa có retry policy/DLQ/idempotency production hoàn chỉnh.

### 6.3. Thay đổi từng tham số để hiểu tác động

| Thay đổi trong lab | Điều cần quan sát |
|---|---|
| Đặt HIGH và LOW cùng `x-priority=0` | Broker không còn ưu tiên HIGH theo cấp; quan sát cơ chế phân phối giữa hai consumer sẵn sàng |
| Để HIGH = 10, LOW = 0, cả hai xử lý 100 ms | HIGH có thể nhận phần lớn khi luôn đủ credit; LOW có thể ít nhận |
| HIGH xử lý 1400 ms, LOW 100 ms, prefetch = 1 | LOW có thể xử lý nhiều lượt trong thời gian HIGH bị blocked |
| HIGH prefetch = 20, LOW prefetch = 1 | HIGH có thể được giao nhiều message chưa ack hơn; chưa chắc hoàn tất nhanh hơn |
| Tắt LOW, chỉ còn HIGH | HIGH xử lý theo tốc độ của mình, queue tích tụ nếu publisher nhanh hơn |
| Tắt HIGH, chỉ còn LOW | LOW xử lý mọi message mà nó đủ khả năng nhận |
| Cho HIGH reconnect | Consumer mới đăng ký lại với argument priority; các message đã giao LOW không tự bị thu hồi |

Kết quả mỗi lần chạy có thể khác nhau do thời điểm đăng ký consumer, scheduling, xác nhận và tình trạng queue. **Đừng viết kiểm thử yêu cầu HIGH nhận đúng 12/24 message**. Thay vào đó kiểm tra tính chất: khi HIGH đủ credit broker ưu tiên HIGH; khi HIGH blocked, LOW có thể nhận và tiếp tục công việc.

### 6.4. Thận trọng với xử lý lỗi trong callback

`Thread.sleep` ở đây **chỉ để tạo điều kiện quan sát**. Trong production, business handler cần thực hiện transaction thật, ack sau khi commit và dùng error path rõ ràng:

- Lỗi tạm thời: retry có giới hạn/backoff, tránh `basicNack(..., requeue=true)` liên tục tạo vòng lặp nóng.
- Lỗi vĩnh viễn: reject/nack không requeue để dead-letter nếu DLX/DLQ đã được cấu hình đầy đủ; nếu thiếu DLX, message có thể bị loại.
- Consumer crash trước ack: broker có thể redeliver; dùng `eventId` và idempotency.
- Không dùng delivery tag để làm business ID; tag chỉ có ý nghĩa trên channel hiện tại.
- Nếu thay đổi priority của một consumer đang chạy, cần cancel/re-register consumer hoặc tái cấu hình listener container phù hợp; không sửa priority bằng cách thay message header.

## 7. Spring AMQP: đặt consumer argument ở listener container

Trong Spring AMQP, cách rõ ràng để đặt `x-priority` là cấu hình **`SimpleMessageListenerContainer`** bằng `setConsumerArguments`. Cách này được Spring AMQP hỗ trợ; đừng nhầm nó với priority của message hay với `concurrency` của `@RabbitListener`.

### 7.1. Khai báo hai container với priority khác nhau

Ví dụ dùng Spring Boot/Spring AMQP (bean `ConnectionFactory` đã cấu hình broker/vhost phù hợp). Trong môi trường lab, hai container cùng đọc queue được khai báo sẵn bằng `RabbitAdmin` hoặc quy trình provisioning.

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageListener;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerPriorityContainers {
    private static final String QUEUE = "lab.consumer-priority.q";

    private SimpleMessageListenerContainer create(
        ConnectionFactory connectionFactory,
        String label,
        int priority
    ) {
        SimpleMessageListenerContainer container =
            new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames(QUEUE);
        container.setConcurrentConsumers(1);
        container.setMaxConcurrentConsumers(1);
        container.setPrefetchCount(1);
        container.setAcknowledgeMode(AcknowledgeMode.AUTO);
        container.setConsumerArguments(
            Map.of("x-priority", priority)
        );
        container.setMessageListener((MessageListener) message -> {
            handleSafely(label, message);
        });
        return container;
    }

    private void handleSafely(String label, Message message) {
        String json = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        // DEMO: thay bằng validate, xử lý idempotent,
        // transaction nghiệp vụ và commit trước khi method return.
        System.out.println(label + " processed " + json);
    }

    @Bean("highPriorityContainer")
    public SimpleMessageListenerContainer highContainer(
        ConnectionFactory connectionFactory
    ) {
        return create(connectionFactory, "HIGH", 10);
    }

    @Bean("lowPriorityContainer")
    public SimpleMessageListenerContainer lowContainer(
        ConnectionFactory connectionFactory
    ) {
        return create(connectionFactory, "LOW", 0);
    }
}
```

Trong code:

- Mỗi container có **một consumer** và **prefetch=1** để dễ nhìn ra điều kiện blocked/unblocked. Có thể chạy hai container trong cùng ứng dụng lab hoặc tách thành hai service/pod riêng, với cấu hình chỉ tạo container đúng vai trò ở từng process.
- `setConsumerArguments(Map.of("x-priority", priority))` áp dụng argument khi **consumer được đăng ký với broker**.
- `AcknowledgeMode.AUTO` của Spring có nghĩa container thường ack **sau khi listener xử lý thành công**; nó **không tương đương** AMQP `autoAck=true`.
- Method `handleSafely` chỉ in payload để minh họa; trong ứng dụng thật cần validate schema, transaction, idempotency và timeout. Khi method ném exception, reject/requeue/retry phụ thuộc cấu hình container/error handler.
- Spring Boot phải có connection factory, queue và binding đúng; ví dụ không tự khai báo exchange/queue trong đoạn code này. Nếu đã có `@RabbitListener` khác cùng queue, nó tạo **consumer cạnh tranh bổ sung** với độ ưu tiên riêng, làm kết quả khác dự kiến.

### 7.2. Có nên dùng nhiều `@RabbitListener` để tạo ưu tiên?

Bạn có thể tổ chức listener theo application profile hoặc listener container factory riêng, nhưng phải đảm bảo **consumer argument `x-priority` thật sự được truyền khi `basic.consume`**. Chỉ gán tên bean “highPriority” hoặc đặt `@Order` trên method không điều khiển thứ tự giao message của broker.

Nếu một listener container tự động tăng concurrency, nó có thể tạo **nhiều consumer với cùng priority**. Vì vậy khi mở rộng:

```text
HIGH container: concurrency = 4, x-priority = 10
LOW container:  concurrency = 2, x-priority = 0
```

điều đó nghĩa là **bốn high-priority consumers và hai low-priority consumers**, không phải một “hàng đợi ưu tiên 4:2”. Khi cả bốn HIGH còn credit, LOW có thể không được giao message. Khi cả bốn HIGH blocked, LOW có thể nhận thêm.

### 7.3. Prefetch mặc định của framework không nên đoán

Spring AMQP đã thay đổi giá trị prefetch mặc định ở một số thế hệ phiên bản; các phiên bản hiện đại thường sử dụng giá trị mặc định đủ lớn để giữ consumer bận. Trong bài lab về ưu tiên, hãy **đặt tường minh `setPrefetchCount(1)`** thay vì dựa vào mặc định.

Trong production, chọn prefetch theo kích thước message, thời gian xử lý, memory, concurrency và độ trễ mạng. Prefetch thấp giúp broker thấy consumer đạt giới hạn sớm hơn nhưng có thể làm throughput thấp; prefetch cao tăng pipeline và memory nhưng có thể khiến high-priority consumers lấy trước nhiều delivery.

## 8. Thiết kế ưu tiên mà không phá fairness và SLA

### 8.1. Hãy xác định mục tiêu trước khi chọn priority

Một số nhu cầu trông giống nhau nhưng thực tế khác nhau:

| Yêu cầu nghiệp vụ | Consumer priority có phù hợp? | Lý do |
|---|---|---|
| Dùng worker ở vùng chính, chỉ dùng vùng dự phòng nếu vùng chính không thể nhận thêm | **Phù hợp có điều kiện** | Có thể đặt primary priority cao, standby thấp; cần biết fallback có thể xảy ra do prefetch |
| Dùng máy rẻ trước, máy đắt khi máy rẻ quá tải | **Có thể phù hợp** | Standby có thể nhận khi high bị blocked; chi phí thực tế không được broker tự đo |
| Đảm bảo mỗi nhóm worker nhận ít nhất 30% message | **Không** | Không có minimum-share guarantee trong `x-priority` |
| Dành năng lực xử lý riêng cho tenant VIP | **Không đủ** | Cần queue/consumer pool, quota và định tuyến tenant đúng |
| Message SLA khẩn cần được xử lý trước message thường | **Không trực tiếp** | Cần phân loại message, queue priority hoặc queue/worker tách biệt |
| Một consumer xử lý, consumer khác chờ failover nhưng không chạy song song | **Không tương đương SAC** | Consumer priority vẫn có thể cho LOW nhận khi HIGH bị prefetch-blocked |
| Cần chia công việc gần đều giữa các worker ngang vai | **Không nên đặt priority khác nhau** | Có thể giữ cùng `x-priority=0`, điều chỉnh prefetch và concurrency |

### 8.2. Chính sách ưu tiên “mềm” và ưu tiên “cứng”

**Ưu tiên mềm** là “HIGH được chọn khi có thể”; LOW vẫn có thể nhận việc khi HIGH bị blocked. Consumer priority phù hợp với kiểu ưu tiên mềm này.

**Ưu tiên cứng** như “LOW không bao giờ nhận việc trong lúc HIGH còn sống” hoặc “message loại A luôn vượt loại B” đòi hỏi cơ chế khác. Nếu HIGH có prefetch=1 và đang xử lý message rất lâu, RabbitMQ có thể giao việc cho LOW dù connection HIGH còn sống. Đây là hành vi **đúng** của consumer priority.

Nếu yêu cầu **chính xác một consumer active**, hãy nghiên cứu Single Active Consumer cùng cách failover trên queue type phù hợp. Nếu yêu cầu **chính xác một loại message xử lý trước loại khác**, tách high/low work queues hoặc sử dụng message priority đúng tính năng của broker. Không dùng consumer priority để thay cho những hợp đồng mạnh này.

### 8.3. Thứ tự message và xử lý song song

Giả sử broker giao event `A` cho HIGH và `B` cho LOW ngay sau đó:

```text
HIGH receives A   → takes 5 seconds → commits A
LOW receives B    → takes 100 ms    → commits B
```

Thứ tự **giao** có thể là A rồi B, nhưng thứ tự **commit nghiệp vụ** lại là B rồi A. Consumer priority không thu hồi B khi HIGH có credit trở lại, không tự bảo đảm FIFO xử lý và không bảo vệ tính đúng của các thao tác phụ thuộc thứ tự như `OrderCreated` rồi `OrderCancelled`.

Nếu thứ tự theo `orderId` là bắt buộc, cần chọn thiết kế tương thích, ví dụ phân partition/queue theo khóa, xử lý tuần tự trong partition hoặc sử dụng consumer concurrency có kiểm soát. Với nhiều consumer cạnh tranh trên cùng queue, cần tính tới redelivery, nack và race nghiệp vụ.

### 8.4. Tenant fairness trong cùng queue

Một shared queue có thể chứa:

```text
tenant=acme:  8.000 message đang chờ
tenant=nova:    200 message đang chờ
```

Consumer priority chỉ quyết định **worker nào** có thể nhận delivery tiếp theo, chứ không quyết định **tenant nào** phải được phục vụ. Nếu broker đang giao liên tiếp message của `acme` từ đầu queue, đặt priority cao cho worker “nova” **không** khiến broker đọc trường `tenantId` và chỉ cấp message nova cho worker đó.

Cách giải quyết tùy yêu cầu:

- Tách queue theo tenant/SLA nếu cần cô lập backlog rõ ràng; tránh tạo quá nhiều queue nếu số tenant rất lớn.
- Dùng một số shard queues và thiết kế mapping/worker pool có kiểm soát, kết hợp rate limit theo tenant.
- Nếu dùng shared queue, xử lý fair scheduling ở ứng dụng/đầu vào trước khi publish thay vì hy vọng broker phân tích tenant ID.
- Theo dõi queue wait, processing latency và in-flight work **theo tenant**, không chỉ theo tổng queue.

Vhost riêng giúp quản lý namespace/permissions nhưng không biến các tenant thành cụm RabbitMQ vật lý riêng. Các giải pháp fairness cũng không thay thế **authorization**: consumer phải validate tenant context trước khi truy cập dữ liệu của tenant.

## 9. Priority khi có lỗi, retry, quorum và Single Active Consumer

### 9.1. Khi consumer ưu tiên cao bị lỗi

| Sự kiện | Tác động thường thấy | Cần xử lý |
|---|---|---|
| HIGH giữ đủ số delivery chưa ack bằng prefetch | LOW có thể bắt đầu nhận message mới | Giám sát thời gian xử lý, prefetch và unacked |
| HIGH ngừng ack do database chậm | HIGH có thể blocked khi hết credit; LOW tiếp tục lấy việc nếu còn credit | Kiểm tra downstream; đừng coi lỗi database chỉ là vấn đề priority |
| HIGH mất connection | Broker có thể giao lại delivery chưa ack; LOW có thể nhận | Idempotency, reconnect, timeout và kiểm tra duplicate |
| HIGH hủy đăng ký `basic.cancel` | HIGH không còn tranh nhận từ queue | Kiểm tra listener lifecycle và đăng ký lại khi khỏe |
| HIGH phục hồi và đăng ký lại priority cao | Message mới có thể ưu tiên HIGH | Không thu hồi delivery LOW đã nhận |
| LOW xử lý thất bại và requeue liên tục | Có thể tạo vòng lặp redelivery, tăng tải | Retry có backoff/giới hạn, DLX/DLQ |

**Không xem LOW như cơ chế failover nghiệp vụ đầy đủ.** Hai nhóm phải cùng có khả năng đọc schema, truy cập đúng database và xử lý idempotent. Nếu HIGH và LOW chạy ở các vùng có quyền khác nhau, cần thiết kế replication, secret, TLS và downstream connectivity trước khi dùng làm dự phòng.

### 9.2. Quorum queue và consumer priority

Quorum queue là queue được nhân bản theo Raft, phục vụ workload quan trọng cần chịu lỗi node khi còn đủ majority. Consumer priority vẫn là khái niệm **chọn consumer nhận delivery**, không phải priority của replica/leader và không điều khiển việc ghi message vào quorum.

- Một quorum queue dùng nhiều consumer bình thường có thể phân phối theo consumer priority; **không suy ra ưu tiên giúp tăng replication capacity**.
- Quorum queue có thể phát sinh redelivery hoặc giới hạn số lần giao message theo chính sách. Khi message trở thành poison message, cần DLX và quan sát delivery-limit.
- Nếu queue bật **Single Active Consumer**, RabbitMQ có semantics riêng: ở các phiên bản quorum hỗ trợ, consumer priority có thể ảnh hưởng lựa chọn consumer active khi một consumer mới ưu tiên cao hơn xuất hiện; chuyển đổi diễn ra sau khi giải quyết delivery cũ theo cơ chế SAC.
- Queue trong lab của bài này **không bật SAC**; do đó HIGH/LOW là hai consumer cạnh tranh bình thường, LOW vẫn có thể nhận khi HIGH bị blocked.

Không bật `x-single-active-consumer=true` chỉ để “thử ưu tiên mạnh hơn” mà chưa hiểu nó thay đổi tính song song và cách failover. Đây là **thuộc tính khai báo queue** cần thiết kế từ trước, không phải chỉ đổi một trường trong `basic.consume`.

### 9.3. Retry/Dead-letter phải tách khỏi priority

`x-priority` không xác định việc message bị nack sẽ đi đâu. Khi một consumer xử lý thất bại:

```mermaid
flowchart TD
    C["HIGH hoặc LOW consumer"] --> OK{"Business xử lý thành công?"}
    OK -->|Có| ACK["basic.ack sau commit"]
    OK -->|Không| E{"Lỗi tạm thời?<br/>Còn số lần thử?"}
    E -->|Có| RETRY["Retry giới hạn + backoff<br/>có lưu trạng thái"]
    E -->|Không| DLX["Reject/nack không requeue<br/>→ DLX/DLQ nếu cấu hình"]
    RETRY --> Q[("Queue xử lý khi đến hạn")]
```

Nếu dùng `basicNack(tag, false, true)` liên tục, message lỗi có thể được giao đi giao lại, chiếm credit và gây thêm tải. Giới hạn retry, phân loại lỗi và quy trình điều tra DLQ là yêu cầu riêng, bất kể consumer nào được ưu tiên.

### 9.4. Publisher confirm không liên quan đến lựa chọn consumer

Một publisher có thể đã nhận confirm `ack` từ broker, trong khi message vẫn ở trạng thái `Ready`, hoặc đang được HIGH/LOW xử lý. Publisher confirm báo broker đã chấp nhận message theo semantics queue; nó **không thông báo consumer nào sẽ nhận** hay consumer đã commit hay chưa.

Nếu publish confirm bị mất, publisher retry có thể tạo bản trùng; nếu consumer commit xong rồi mất ack, broker có thể redeliver. Vì vậy hai nhóm HIGH/LOW phải cùng áp dụng idempotency qua `eventId`, đồng thời ack sau khi xử lý an toàn.

## 10. Giám sát phân phối và giới hạn fairness

### 10.1. Metrics nên có

| Chỉ số | Tầng quan sát | Tác dụng |
|---|---|---|
| `messages_ready` | Queue | Có message chờ giao vì thiếu consumer capacity không? |
| `messages_unacknowledged` | Queue | Bao nhiêu delivery đang giữ chưa ack? |
| Deliver rate / ack rate | Queue/consumer application | Broker đang giao và worker đang hoàn thành với tốc độ nào? |
| `consumer.received.count{role=HIGH/LOW}` | Ứng dụng | Vai trò nào nhận bao nhiêu delivery? |
| `consumer.ack.count{role=HIGH/LOW}` | Ứng dụng | Vai trò nào xử lý thành công? |
| `consumer.processing.latency` p50/p95/p99 | Ứng dụng | Có nhóm xử lý chậm dẫn đến hết prefetch không? |
| `consumer.inflight` / credit estimate | Ứng dụng | Worker nào đang giữ nhiều message chưa ack? |
| Consumer count / reconnect / cancellation | Broker và ứng dụng | Consumer ưu tiên cao có thực sự subscribe và khỏe không? |
| Redelivery / nack / DLQ rate | Broker và ứng dụng | Có retry loop hoặc poison message không? |
| CPU, RAM, DB pool, network | Ứng dụng và hạ tầng | Nút nghẽn có nằm ngoài RabbitMQ không? |

Các metric có tên `consumer.received.count` và tương tự là **tên gợi ý cho telemetry của ứng dụng**, không phải khẳng định RabbitMQ xuất sẵn chính xác các tên đó. Dùng tag `role`, `queue`, `service` hợp lý và giới hạn cardinality; không tạo một time series riêng cho mọi `eventId`.

### 10.2. Không suy từ một biểu đồ rằng broker chia tải “sai”

Ví dụ HIGH nhận 5 message, LOW nhận 95 message trong một phút. Trước khi kết luận RabbitMQ bỏ qua priority, hãy hỏi:

1. HIGH có đúng `x-priority=10` khi đăng ký, hay chỉ được đặt trong cấu hình mà container không áp dụng?
2. HIGH có `basicQos(1)`, xử lý rất chậm hoặc giữ nhiều delivery chưa ack không?
3. HIGH đã đăng ký trước khi message đến hay sau khi backlog đã được LOW nhận?
4. Có bao nhiêu consumer HIGH/LOW thực sự đang hoạt động trên queue?
5. Có consumer khác (ví dụ `@RabbitListener` mặc định priority 0) ngoài dự tính không?
6. Có network congestion, timeout downstream, nack/requeue hoặc consumer reconnect không?
7. Con số đang đo là **delivery**, **ack thành công** hay **lần xử lý nghiệp vụ**, vì chúng có thể khác nhau?

Consumer có thể chuyển giữa khả năng nhận và blocked nhiều lần mỗi giây; Management UI không cung cấp một tín hiệu trực tiếp, ổn định cho từng lần lựa chọn ưu tiên đó. Hãy đối chiếu **độ ưu tiên đã đăng ký**, prefetch, unacked và tốc độ xử lý trong cùng khoảng thời gian.

### 10.3. Theo dõi fairness bằng cách phù hợp với SLA

Nếu yêu cầu mỗi nhóm/tenant nhận một phần capacity tối thiểu, hãy đo một chỉ số phù hợp, ví dụ:

```text
accepted_share(group, 1 minute)
    = group_successfully_processed_messages
      / total_successfully_processed_messages
```

Và theo dõi `queue_wait_age` cùng processing latency theo nhóm. Tuy nhiên **chỉ số phân chia 50/50 không phải hợp đồng của RabbitMQ consumer priority**. Nếu SLA đòi tỉ lệ tối thiểu, hãy áp dụng quota/fair scheduling trực tiếp, rồi dùng metrics kiểm chứng.

## 11. Thực hành kiểm chứng trên RabbitMQ Management UI

### 11.1. Chuẩn bị môi trường

Chỉ sử dụng RabbitMQ **lab riêng**, không thao tác trên queue chứa dữ liệu thật. Broker cần bật Management UI, tài khoản có quyền phù hợp trong vhost, và Java project có thư viện `com.rabbitmq:amqp-client`. Với môi trường local thường gặp, UI ở `http://localhost:15672`, còn Java AMQP client dùng `5672` (hoặc listener TLS khác do hệ thống cấu hình).

Trong toàn bộ lab, dùng **cùng vhost** và topology:

```text
Exchange: lab.consumer-priority.x   type=direct, durable=true
Queue:    lab.consumer-priority.q   type=classic, durable=true
Binding:  routing key "work.created"
Consumer HIGH: x-priority=10
Consumer LOW:  x-priority=0
```

Tạo exchange, queue và binding trong UI hoặc chạy chương trình `ConsumerPriorityLab` ở phần 6. Đừng vô tình đặt `x-max-priority` rồi cho rằng đã cấu hình ưu tiên consumer: `x-max-priority` là thuộc tính cho **message priority** ở classic queue, còn consumer priority phải truyền trong `basic.consume`.

Đặt `RABBITMQ_URI` qua biến môi trường có username/password được bảo vệ. Ví dụ hình thức:

```text
amqp://<user>:<encoded-password>@localhost:5672/%2F
```

`%2F` là vhost mặc định `/`. Trong production nên dùng TLS, secret manager, không ghi URI chứa password vào log. Những thông số trong lab không phải thông số khuyến nghị để dùng nguyên trạng ở production.

### 11.2. Thí nghiệm A — Cùng ưu tiên

1. Đặt HIGH và LOW cùng priority `0`, prefetch `1`, thời gian giả lập xử lý ngang nhau.
2. Đảm bảo queue ban đầu trống, không có consumer thứ ba.
3. Publish vài chục message có `eventId` khác nhau.
4. Ghi số delivery/ack của mỗi consumer. Có thể phân phối tương đối đều khi cả hai luôn đủ credit, nhưng không bắt buộc đúng 50/50.
5. Trong UI, quan sát `Ready`, `Unacked`, consumer count; theo dõi log ứng dụng để phân biệt HIGH/LOW.

**Bài học:** round-robin trong nhóm có cùng mức ưu tiên là cơ chế phân phối cơ bản, không bảo đảm thời gian hoàn thành hay SLA tương đương.

### 11.3. Thí nghiệm B — HIGH ưu tiên cao và luôn sẵn sàng

1. Đặt HIGH `x-priority=10`, LOW `x-priority=0`.
2. Cho HIGH có thời gian xử lý ngắn và prefetch thích hợp để nó thường còn credit.
3. Publish loạt message sau khi **cả hai consumer đã đăng ký**.
4. Quan sát HIGH có thể nhận gần như mọi message, còn LOW ít hoặc không nhận.

**Bài học:** consumer ưu tiên thấp có thể bị starvation khi nhóm ưu tiên cao luôn nhận được. Đó **không phải** vi phạm cơ chế ưu tiên.

### 11.4. Thí nghiệm C — HIGH chậm và đạt prefetch

1. Giữ HIGH priority `10`, LOW `0`, cả hai prefetch `1`.
2. Dùng thời gian xử lý giả lập: HIGH `1400 ms`, LOW `100 ms`.
3. Publish 24 message như mã Java.
4. Ghi số HIGH/LOW xử lý và `Unacked`. HIGH giữ một delivery chưa ack và bị blocked về credit; LOW có thể tiếp tục nhận khi còn khả năng.
5. Thay prefetch của HIGH thành `10`, giữ các tham số khác rồi chạy một lần thí nghiệm mới với queue sạch. So sánh phân phối và bộ nhớ.

**Bài học:** thay đổi prefetch có thể làm thay đổi mức độ ưu tiên được quan sát trong thực tế, nhưng không biến `x-priority` thành hợp đồng tỉ lệ giao việc.

### 11.5. Thí nghiệm D — HIGH mất kết nối

Trong **lab cô lập**, để HIGH đang giữ delivery chưa ack rồi dừng connection/process của HIGH một cách có kiểm soát. Quan sát:

- Message chưa ack có thể được giao lại cho một consumer còn hoạt động.
- LOW có thể tiếp tục nhận việc nếu đủ credit.
- Khi HIGH kết nối lại và đăng ký `x-priority=10`, các delivery mới được xét theo mức ưu tiên mới; message đang xử lý ở LOW không tự bị chuyển về HIGH.
- Nếu một side effect đã commit trước khi mất ack, redelivery có thể gây xử lý trùng nếu không có idempotency.

**Không** dùng thao tác này trên RabbitMQ cluster production, và không ép memory/disk alarm trên broker chia sẻ để “thử fairness”.

### 11.6. Bảng ghi nhận kết quả

| Phép thử | HIGH priority | LOW priority | HIGH prefetch | Kết luận cần kiểm chứng |
|---|---:|---:|---:|---|
| A: ngang mức | 0 | 0 | 1 | Chia giữa consumers đang sẵn sàng, không cần tỉ lệ chính xác |
| B: HIGH khỏe | 10 | 0 | 1 hoặc cao hơn | HIGH được ưu tiên khi còn credit |
| C: HIGH chậm | 10 | 0 | 1 | LOW có thể nhận khi HIGH blocked |
| C2: HIGH chậm, prefetch lớn | 10 | 0 | 10 | HIGH có thể nhận nhiều delivery chưa ack hơn |
| D: HIGH disconnect | Đang offline | 0 | Không áp dụng | LOW tiếp tục nhận, có thể xảy ra redelivery |

Với các thử nghiệm dùng cùng queue, cần **làm sạch dữ liệu lab có kiểm soát** hoặc tạo queue mới cho từng đợt, tránh message tồn đọng và redelivery từ phép thử trước làm kết quả khó đọc. Chỉ purge queue của chính lab khi chắc chắn không có dữ liệu cần giữ.

## 12. Chẩn đoán vấn đề thường gặp

| Triệu chứng | Giả thuyết sai phổ biến | Điều cần kiểm tra và cách xử lý |
|---|---|---|
| LOW nhận nhiều hơn HIGH | “RabbitMQ không hiểu priority.” | HIGH có thể bị blocked do prefetch, chậm downstream hoặc đăng ký sau; đo unacked/latency và arguments thực tế |
| LOW không nhận message nào | “LOW đã hỏng.” | HIGH có thể luôn đủ credit; starvation hợp lệ; xem consumer count, log và connection |
| Cùng priority nhưng hai worker nhận không đều | “Round-robin bị lỗi.” | Thời điểm active, prefetch, tốc độ ack, reconnect, nacks và concurrency |
| Sửa `x-priority` trong code nhưng phân phối không đổi | “Phải restart broker.” | Consumer đã đăng ký cần được cancel/re-register, listener container phải áp dụng consumer arguments mới |
| Đổi `BasicProperties.priority` nhưng worker HIGH/LOW vẫn như cũ | “Đặt priority chưa đủ lớn.” | `BasicProperties.priority` là **message priority**, khác `x-priority` trong `basic.consume` |
| Tăng prefetch khiến LOW ít việc hơn | “Broker ưu tiên HIGH quá mức.” | HIGH giữ nhiều delivery chưa ack hơn, nên ít khi bị blocked |
| Hai worker xử lý cùng eventId | “Consumer priority phát bản trùng.” | Điều tra redelivery, retry publish, confirm/ack bị mất; thiết kế idempotency |
| Queue `Ready` tăng khi HIGH đang hoạt động | “HIGH có priority nên queue không thể tồn.” | Capacity của consumers/downstream có thể thấp hơn tốc độ publish |
| UI báo consumer `active=true` nhưng LOW vẫn nhận message | “Dữ liệu UI mâu thuẫn priority.” | `active` không đại diện trực tiếp cho trạng thái credit/blocked của bộ lập lịch ưu tiên |
| HIGH bị lỗi liên tục, message requeue nóng | “Chỉ cần nâng priority của LOW.” | Cần xử lý poison message/retry có giới hạn, DLX/DLQ và lỗi downstream |
| Bật Single Active Consumer rồi LOW không nhận dù HIGH hết prefetch | “Priority bị hỏng.” | SAC thay đổi semantics tiêu thụ; kiểm tra queue type, phiên bản và cách chuyển consumer active |

### 12.1. Checklist xác minh cấu hình trước khi tìm bug

- Consumer HIGH và LOW có subscribe **cùng queue trong cùng vhost** không?
- `x-priority` có nằm trong **consumer arguments** của `basic.consume` không?
- Hai consumer có `autoAck=false`/ack mode tương ứng và prefetch đã đặt như dự kiến không?
- Queue có bật `x-single-active-consumer` hoặc exclusive consumer ngoài dự tính không?
- Có bao nhiêu consumer từ các instance Spring hoặc deployment khác cũng đang đọc queue?
- Producer có đang publish đúng exchange/routing key/binding không, có message `Ready` không?
- Consumer có ack sau commit, có timeout downstream, GC pause hay network congestion không?
- Có retry/requeue loop hoặc policy dead-letter gây thay đổi số message quan sát không?
- Metrics đang phản ánh **delivered** hay **successfully processed**?

## 13. Bài tập ứng dụng và tự đánh giá

### Tình huống 1 — Primary và backup

Một queue có hai consumer:

```text
PRIMARY: x-priority = 20, prefetch = 5
BACKUP:  x-priority = 0,  prefetch = 5
```

PRIMARY còn credit và xử lý rất nhanh. BACKUP có được bảo đảm nhận ít nhất 1 trên mỗi 10 message không?

**Đáp án:** Không. PRIMARY có thể được chọn cho gần như mọi delivery khi đang sẵn sàng. Consumer priority không có quota tối thiểu cho BACKUP.

### Tình huống 2 — Tốc độ xử lý đảo ngược kỳ vọng

HIGH `x-priority=10`, prefetch=1, xử lý 3 giây/message; LOW `x-priority=0`, prefetch=1, xử lý 100 ms/message. Một đợt 50 message được publish. LOW có thể xử lý nhiều hơn HIGH không?

**Đáp án:** Có. HIGH bị blocked khi giữ delivery chưa ack; LOW có thể tiếp tục nhận trong thời gian đó. Priority ưu tiên **lần giao tiếp theo khi consumer còn credit**, không phân chia tổng số message theo cấp ưu tiên.

### Tình huống 3 — Mức ưu tiên của message

Publisher đặt `BasicProperties.priority=9` nhưng tất cả consumer đều dùng `x-priority=0`. Consumer nào được ưu tiên?

**Đáp án:** Giá trị `priority` của message không thay đổi độ ưu tiên **consumer**. Việc một message được xếp/chọn trước tùy loại queue và cấu hình hỗ trợ message priority. Sau khi message được chọn để giao, các consumer cùng `x-priority=0` cạnh tranh theo trạng thái sẵn sàng.

### Tình huống 4 — Cùng mức ưu tiên

Ba consumer cùng priority 10, mỗi consumer có prefetch 1, nhưng một consumer xử lý chậm hơn nhiều. Broker có buộc mỗi consumer hoàn tất đúng một phần ba message không?

**Đáp án:** Không. Phân phối round-robin chỉ xét các consumer có thể nhận delivery; tốc độ ack, network và trạng thái blocked thay đổi liên tục. Số message **hoàn thành** không được bảo đảm bằng nhau.

### Tình huống 5 — Ưu tiên theo tenant

Một queue chứa message từ ba tenant. Có hai consumer với ưu tiên 10 và 0. Doanh nghiệp muốn tenant VIP nhận tối thiểu 40% năng lực xử lý. Chỉ nâng `x-priority` có đủ không?

**Đáp án:** Không. Broker không cấp phần trăm theo tenant ID dựa trên consumer priority. Cần phân loại/định tuyến theo tenant hoặc fair scheduler, rate limit, quota và giám sát SLA thực tế.

### Tình huống 6 — Consumer crash và xử lý trùng

HIGH đã commit nghiệp vụ nhưng connection đứt trước `basic.ack`. LOW nhận redelivery của cùng message. Consumer priority có ngăn xử lý trùng không?

**Đáp án:** Không. LOW có thể nhận lại delivery vì broker chưa nhận ack. Cần `eventId` và transaction idempotent/inbox hoặc unique constraint để side effect không bị thực hiện lặp.

### Tình huống 7 — Single Active Consumer

Một quorum queue bật `x-single-active-consumer=true`. Consumer priority có ý nghĩa y hệt hai consumer thường trên queue không bật SAC không?

**Đáp án:** Không. SAC giữ **một consumer active** tại một thời điểm, có cơ chế chuyển consumer active riêng. Trên quorum queue phiên bản hỗ trợ, higher-priority consumer có thể được chọn thay sau khi delivery cũ được ack. Không sử dụng kết quả lab không bật SAC để suy ra behavior của SAC.

### Checklist vận hành

- [ ] Đã xác định mục tiêu là **ưu tiên consumer sẵn sàng**, không phải công bằng bắt buộc hay ưu tiên từng message.
- [ ] `x-priority` được truyền đúng qua `basic.consume` hoặc Spring listener container; consumer mặc định có priority 0.
- [ ] Prefetch/concurrency được đặt rõ, có ước lượng bộ nhớ và số delivery chưa ack.
- [ ] Ack sau khi xử lý thành công; đã có idempotency cho redelivery và retry.
- [ ] Có retry giới hạn, backoff, DLX/DLQ và cách xử lý poison message.
- [ ] Không nhầm consumer priority với Single Active Consumer hoặc message priority.
- [ ] Đã kiểm tra primary khỏe, primary bị blocked, mất kết nối và phục hồi trên broker lab.
- [ ] Đang đo số delivery/ack, processing latency, Ready/Unacked, reconnect và trạng thái downstream.
- [ ] Nếu có SLA fairness theo tenant/workload, đã triển khai quota, scheduler hoặc queue/shard riêng chứ không trông chờ `x-priority`.
- [ ] Broker, vhost, TLS, credentials và quyền `read`/write được thiết kế đúng cho consumer/producer.

## 14. Tài liệu tham khảo và kết luận

Đối chiếu thêm với tài liệu chính thức để kiểm tra semantics theo phiên bản:

- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority): khái niệm active/blocked, `x-priority`, ưu tiên giữa các consumer và round-robin khi cùng mức.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): ý nghĩa của `basic.qos`, phạm vi prefetch theo consumer trong RabbitMQ.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): acknowledgement, Single Active Consumer, consumer activity và concurrency.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): cấu hình `SimpleMessageListenerContainer.setConsumerArguments` và consumer priority.

**Ghi nhớ:** `x-priority` ưu tiên **consumer đang có khả năng nhận message**, không áp đặt tỉ lệ phân phối hay công bằng. Nếu HIGH còn credit, LOW có thể không nhận được việc; nếu HIGH bị giới hạn bởi prefetch hoặc mạng, LOW có thể nhận và hoàn tất nhiều việc hơn. Muốn hệ thống vừa tin cậy vừa công bằng, phải thiết kế thêm prefetch, manual acknowledgements, idempotency, retry/dead-letter, fair scheduling/rate limit và giám sát theo SLA — không chỉ đặt một số priority lớn.
