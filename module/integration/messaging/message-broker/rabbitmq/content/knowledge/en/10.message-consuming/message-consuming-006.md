# Nhiều consumer cạnh tranh và phân phối công việc

**Chương:** Nhận thông điệp  
**Module:** RabbitMQ — hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing và Java/Spring AMQP; liên hệ với publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, kiểm soát tải, bảo mật và vận hành cụm.

Một dịch vụ xử lý đơn hàng có queue `orders.work`, nhưng một instance consumer chỉ xử lý được 50 đơn/giây. Trong giờ cao điểm, queue nhận 200 đơn/giây. Một cách mở rộng là chạy thêm các consumer **cùng tiêu thụ một queue** để chia công việc. Mô hình này thường được gọi là **competing consumers** hoặc **work queue**.

Ý tưởng nghe đơn giản: có ba consumer thì mỗi người nhận một phần message. Tuy nhiên, người học cần trả lời được nhiều câu hỏi: Message có bị **nhân ba** không? RabbitMQ có luôn chia đúng một phần ba cho mỗi consumer không? Consumer chậm có thể giữ quá nhiều message không ACK không? Nếu consumer chết giữa chừng, tác vụ được xử lý lại ra sao? Làm sao giữ thứ tự xử lý theo đơn hàng và tránh trừ tiền/gửi email hai lần?

Bài này đi từ sơ đồ phân phối, cơ chế `basic.consume`, `prefetch` và `manual acknowledgement` tới Java client/Spring AMQP, kiểm chứng throughput, redelivery, idempotency và cách vận hành nhiều consumer an toàn.

> **Nguyên tắc cốt lõi:** **Một queue có nhiều consumer là chia việc**, không phải phát một bản sao cho mỗi consumer. **Nhiều queue riêng** mới là cơ sở phổ biến cho các subscription cần xử lý độc lập cùng một sự kiện.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **competing consumers** trên một queue với **publish-subscribe** sử dụng nhiều queue.
2. Giải thích cách broker phân phối delivery cho các consumer đang có khả năng nhận, và vì sao không hứa hẹn chia đều chính xác hoặc hoàn tất đúng thứ tự.
3. Phân biệt `Ready`, `Unacked`, `ACK`, `NACK` và `redelivered`.
4. Sử dụng `basicQos(prefetch)` và manual acknowledgement để cân bằng throughput, độ trễ và số tác vụ đang xử lý.
5. Tổ chức **mỗi consumer với channel riêng** khi chạy đồng thời trong Java.
6. Sử dụng `@RabbitListener`, `concurrency`, `max-concurrency`, `prefetch` và acknowledge mode của Spring AMQP.
7. Xử lý consumer chết trước ACK, bounded retry, DLQ và idempotency ở business database.
8. Phân tích quan hệ giữa consumer concurrency, throughput thực tế, năng lực database/API phía sau và giới hạn tài nguyên.
9. Thiết kế bài lab có thể kiểm chứng **mỗi message được xử lý một lần khi không có sự cố**, sau đó cố ý gây redelivery để hiểu tại sao ứng dụng phải chống trùng.
10. Biết khi nào cần **single active consumer**, phân vùng theo khóa nghiệp vụ hoặc nhiều queue thay vì thêm consumer.

## 2. Hai kiểu phân phối thường bị nhầm

### 2.1. Competing consumers — nhiều worker cùng lấy việc từ **một queue**

```mermaid
flowchart LR
    P["Publisher"] --> X{"Exchange"}
    X --> Q[("orders.work<br/>Một queue")]
    Q --> C1["Worker A"]
    Q --> C2["Worker B"]
    Q --> C3["Worker C"]
    C1 --> DB[("Business database")]
    C2 --> DB
    C3 --> DB
```

Exchange định tuyến **một copy** của mỗi lần publish vào `orders.work`. Khi có nhiều consumer đăng ký cùng queue, RabbitMQ chọn consumer đủ điều kiện để giao mỗi message. **Một message không được broadcast đến cả A, B và C chỉ vì có ba consumer.**

Các consumer là **những người cùng thực hiện một loại công việc**. Chẳng hạn cả ba đều xử lý lệnh giữ hàng, cùng dùng một hợp đồng message và dùng idempotency để tránh lặp tác động.

### 2.2. Publish-subscribe — mỗi dịch vụ có queue độc lập

```mermaid
flowchart LR
    P["Publisher OrderCreated"] --> X{"orders.events"}
    X --> Q1[("inventory.events")]
    X --> Q2[("email.events")]
    X --> Q3[("audit.events")]
    Q1 --> A["Inventory consumer"]
    Q2 --> B["Email consumer"]
    Q3 --> C["Audit consumer"]
```

Ở mô hình này, một publish có thể tạo **một queued copy trong mỗi queue đích phân biệt**. Inventory, email và audit đều cần xử lý cùng event theo **ngữ nghĩa nghiệp vụ riêng**. Ba consumer trên cùng một queue **không** đạt được yêu cầu “cả ba dịch vụ đều thấy mọi event”.

| Đặc điểm | Một queue, nhiều consumer | Nhiều queue, mỗi queue có consumer |
|---|---|---|
| Mục tiêu | Phân chia cùng loại công việc | Nhiều subscription độc lập |
| Số queued copies cho một publish | Thường **1** trong queue chung | Mỗi queue đích một copy |
| Worker nào nhận message? | Một consumer đang đủ điều kiện; có thể redelivery nếu lỗi | Mỗi queue tự phân phối cho consumer của mình |
| Thứ tự xử lý | Khó giữ thứ tự hoàn tất với nhiều worker | Mỗi queue có thứ tự và tiến độ riêng, vẫn tùy concurrency |
| Mở rộng | Tăng số consumer/workers | Thêm subscription/queue hoặc tăng consumer trong từng queue |
| Ví dụ | 5 worker gửi hàng | Inventory, email và audit đều nhận `OrderCreated` |

**Câu hỏi chẩn đoán:** “Tôi muốn thêm worker để xử lý nhanh hơn, hay muốn thêm **loại xử lý** mới cũng nhìn thấy mọi event?” Hai ý định dẫn đến topology khác nhau.

## 3. RabbitMQ phân phối công việc ra sao?

Với một queue có nhiều consumer, RabbitMQ thường **phân phối luân phiên (round-robin)** giữa các consumer **đang đủ điều kiện nhận delivery**. Đây là mô tả trực quan phổ biến trong [RabbitMQ Work Queues Tutorial](https://www.rabbitmq.com/tutorials/tutorial-two-java).

Tuy nhiên, **không nên hiểu thành cam kết mỗi consumer nhận chính xác 1/N số message**. Quyết định thực tế chịu ảnh hưởng của:

- Consumer nào **đã đăng ký** và còn hoạt động tại thời điểm message có thể được giao.
- `prefetch` và số message **đang Unacked** của từng consumer.
- Tốc độ xử lý/ACK, kết nối mạng, sự cố và việc hủy đăng ký.
- Consumer priorities hoặc **single active consumer** nếu được cấu hình.
- Khối lượng message, độ dài callback, topology queue type và trình tự arrival.
- Message có bị requeue/redeliver sau lỗi không.

### 3.1. Ví dụ 12 message, 3 worker

Giả sử ba worker A, B, C đã sẵn sàng, mỗi worker nhận/ACK rất nhanh, không có priority và prefetch không trở thành giới hạn.

Một cách phân phối dễ hình dung:

| Message | Consumer có thể được giao |
|---|---|
| M1 | A |
| M2 | B |
| M3 | C |
| M4 | A |
| M5 | B |
| M6 | C |
| M7 | A |
| M8 | B |
| M9 | C |
| M10 | A |
| M11 | B |
| M12 | C |

Bảng trên là **minh họa**, không phải thứ tự bắt buộc phải xuất hiện khi chạy lab. Nếu A xử lý lâu và bị chặn do prefetch, B hoặc C có thể nhận nhiều message hơn.

### 3.2. Consumer chậm và hiện tượng phân phối không đều

Giả sử A xử lý một message mất 2 giây, còn B và C mất 50 ms:

```mermaid
flowchart TB
    Q[("Queue orders.work")]
    Q --> A["A: chậm<br/>2 s/message"]
    Q --> B["B: nhanh<br/>50 ms/message"]
    Q --> C["C: nhanh<br/>50 ms/message"]
    A --> U["Có thể giữ Unacked<br/>đến hạn mức prefetch"]
    B --> ACK["ACK nhanh<br/>sớm có chỗ nhận tiếp"]
    C --> ACK
```

Nếu `prefetch=1`, mỗi worker có tối đa một delivery chưa ACK theo scope consumer: A giữ một message trong 2 giây, còn B/C liên tục ACK và đủ điều kiện nhận tiếp. Tổng số message A xử lý có thể ít hơn nhiều so với B/C.

Nếu `prefetch=20` và A đã nhận 20 message, chúng có thể **nằm Unacked ở A**, dù B/C đã hoàn thành công việc và có thêm năng lực nhận. Đây là lý do không mặc định “prefetch càng lớn càng tốt”.

### 3.3. Không tự suy từ số consumer ra tốc độ

Có 8 consumer **không đồng nghĩa throughput tăng gấp tám**. Khi tất cả cùng ghi một bảng database, truy cập một API giới hạn 100 requests/giây hoặc tranh chấp một khóa, bottleneck có thể nằm **sau queue**.

Cần đo cả **message/s**, **thời gian xử lý**, **ACK/s**, **thời gian chờ queue** và **năng lực downstream**.

## 4. Vòng đời của một delivery với manual acknowledgement

Một message đi qua các trạng thái quan sát được:

```mermaid
flowchart LR
    P["Publisher"] --> Q[("Queue Ready")]
    Q --> D["Broker giao cho consumer"]
    D --> U["Unacked"]
    U -->|"Business commit + basicAck"| DONE["Hoàn tất delivery"]
    U -->|"basicNack requeue=true<br/>hoặc connection mất"| Q
    U -->|"basicReject/Nack requeue=false"| DL["DLX / bị loại<br/>tùy cấu hình"]
```

**Ready:** message còn chờ trong queue.

**Unacked:** broker đã giao message nhưng chưa nhận xác nhận hoàn tất từ consumer.

**ACK:** consumer báo broker có thể đánh dấu delivery đã được xử lý. Thông thường ACK sau khi nghiệp vụ đã lưu/commit thành công.

**NACK/reject:** consumer từ chối một delivery. Với `requeue=true`, message có thể được đưa lại vào queue để giao; với `requeue=false`, broker có thể dead-letter message nếu queue có DLX phù hợp.

**Consumer crash:** message Unacked trên channel/connection bị đóng sẽ được broker đưa trở lại hàng đợi để giao lại khi thích hợp; vì vậy hệ thống cần chịu được việc xử lý **ít nhất một lần (at-least-once)**.

### 4.1. Broker auto-ack khác manual ack

| Chế độ | Khi nào RabbitMQ coi delivery được xác nhận? | Rủi ro |
|---|---|---|
| Broker auto-ack (`autoAck=true` khi `basicConsume`) | Khi delivery được gửi đi theo semantics của chế độ tự xác nhận | Consumer có thể crash trước khi xử lý xong, mất khả năng giao lại |
| Manual ack (`autoAck=false`) | Khi broker nhận `basicAck` hoặc quyết định reject/nack phù hợp | Phải đảm bảo code ACK đúng lúc/đúng channel; Unacked có thể tích lũy |

**Khuyến nghị với công việc có side effect:** dùng manual ack hoặc cơ chế ACK do listener container thực hiện **sau khi listener thành công**, chứ không bật broker auto-ack chỉ để giảm số dòng code.

### 4.2. Spring `acknowledge-mode: auto` không phải broker auto-ack

Spring AMQP có acknowledge mode `AUTO`. Trong chế độ này, **listener container quản lý ACK sau khi handler hoàn tất thành công** và áp chính sách reject/requeue khi lỗi. Đây **không đồng nghĩa** với `basicConsume(autoAck=true)`.

Trong RabbitMQ Java client thuần, bạn tự gọi `basicAck` trên receiving channel. Trong Spring, chọn một trong hai đường: container `AUTO` hoặc `MANUAL` có xử lý đầy đủ. Đừng để cả code ứng dụng lẫn framework ACK cùng một delivery.

## 5. Prefetch: số message được giao nhưng chưa ACK

Trong RabbitMQ AMQP 0.9.1, consumer dùng `basic.qos` để yêu cầu giới hạn số delivery chưa xác nhận:

```java
Channel channel = connection.createChannel();
channel.basicQos(5);
channel.basicConsume("orders.work", false, callback, cancelCallback);
```

Theo [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch), RabbitMQ có cách áp dụng prefetch **theo consumer** khi dùng `basicQos(n)`, thay vì chia một giới hạn channel duy nhất cho mọi consumer như cách diễn giải chặt của một số tài liệu AMQP 0.9.1. Khi gọi `basicQos(5)` trước khi khai báo từng consumer, mỗi consumer thường có ngưỡng năm delivery Unacked.

**Đây không phải số thread hoặc số tác vụ CPU xử lý đồng thời.** Prefetch là giới hạn **in-flight delivery tại broker/consumer**, còn mức xử lý song song phụ thuộc số consumer, thread pool và business code.

### 5.1. Ví dụ giới hạn Unacked

Giả sử:

- Một queue `orders.work`.
- Ba consumer.
- Mỗi consumer prefetch `5`.
- ACK sau khi ghi nghiệp vụ.

Khi cả ba đều đầy quota, tối đa khoảng **15 delivery Unacked** theo cấu hình thông thường (chưa xét giới hạn kết hợp khác hoặc thay đổi trạng thái trong lúc đo).

```text
Consumer A: 5 Unacked
Consumer B: 5 Unacked
Consumer C: 5 Unacked
-----------------------
Tổng:     15 Unacked

Message đến thêm vẫn ở Ready cho đến khi có chỗ giao tiếp.
```

Nếu worker A chết khi đang giữ năm message, chúng có thể được requeue, rồi giao cho B/C hoặc consumer phục hồi. Mỗi message có thể đã thực hiện **một phần side effect** trước khi crash.

### 5.2. Prefetch=1: công bằng theo mức hoàn thành hơn, không phải tuyệt đối

`prefetch=1` thường dễ hiểu:

- Một consumer chưa ACK không nhận thêm delivery thứ hai.
- Worker chậm khó chiếm quá nhiều message đang chờ.
- Worker nhanh thường có cơ hội nhận thêm việc sớm.

Đổi lại, prefetch quá thấp có thể làm throughput thấp nếu network RTT hoặc thời gian broker gửi tiếp message đáng kể. Chọn dựa trên benchmark có latency thực tế.

### 5.3. Prefetch lớn: tăng pipeline nhưng có đánh đổi

`prefetch=100` có thể giữ nhiều message ở phía consumer, giảm vòng trao đổi nhận message khi worker xử lý nhanh. Nhưng đổi lại:

- Một worker chậm có thể giữ nhiều message **Unacked**, không thể ngay lập tức phân phối sang worker nhanh.
- Khi worker crash, nhiều message phải redeliver và có thể bị xử lý lặp.
- Bộ nhớ client/độ trễ tail có thể tăng.
- Khi downstream chỉ cho phép vài kết nối DB, một lượng Unacked lớn không đem lại throughput tương ứng.

Quyết định cần cân bằng **throughput, fairness, latency và số message phải phục hồi sau sự cố**.

### 5.4. Prefetch của quorum queue

Quorum queue có giới hạn prefetch tối đa được RabbitMQ áp dụng để tránh quá tải các cấu trúc nội bộ. Trong RabbitMQ 4.x, tài liệu quorum queue nêu giới hạn đến **2.000** unacknowledged deliveries theo prefetch, và thường khuyến khích giá trị thấp hơn nhiều khi thực hành.

Không đặt prefetch cực cao với kỳ vọng vượt giới hạn broker. Kiểm tra đúng version và loại queue trước khi thiết kế.

### 5.5. Global prefetch và nhiều consumer trên một channel

RabbitMQ có các quy tắc riêng về phạm vi `basic.qos`:

- `basicQos(n)` (global=false) thường đặt giới hạn cho **mỗi consumer** được đăng ký sau lời gọi trong RabbitMQ.
- Có thể đặt giới hạn phối hợp cấp channel bằng biến thể global=true, nhưng broker cần điều phối nhiều consumer và throughput có thể bị ảnh hưởng.
- Với thiết kế worker rõ ràng, dễ nhất là **một channel cho một consumer** và đặt prefetch trên channel đó.

Đừng dùng một channel toàn cục rồi để nhiều thread bất kỳ ACK song song: delivery tag có phạm vi channel, còn Java client channel không được thiết kế để nhiều thread tùy ý dùng đồng thời.

## 6. Manual ACK, NACK và delivery tag

Java AMQP 0.9.1 cung cấp:

```java
channel.basicAck(deliveryTag, false);
channel.basicNack(deliveryTag, false, true);
channel.basicNack(deliveryTag, false, false);
channel.basicReject(deliveryTag, false);
```

Ý nghĩa:

| Lệnh | Ý nghĩa |
|---|---|
| `basicAck(tag, false)` | ACK đúng delivery mang tag trên **channel nhận** |
| `basicAck(tag, true)` | ACK tất cả delivery chưa xác nhận có tag ≤ tag trên cùng channel |
| `basicNack(tag, false, true)` | NACK một delivery, yêu cầu requeue |
| `basicNack(tag, false, false)` | NACK một delivery, không requeue; DLX nếu có |
| `basicReject(tag, false)` | Reject một delivery, không requeue; DLX nếu có |

### 6.1. Delivery tag chỉ có phạm vi một channel

Một consumer trên channel A nhận delivery tag `42`, consumer khác trên channel B cũng có thể nhận tag `42`. Hai tag này **không đại diện cùng message**. Gửi `basicAck(42,false)` qua **B** để xác nhận delivery của A có thể dẫn đến `PRECONDITION_FAILED - unknown delivery tag` và broker đóng channel B.

### 6.2. Vì sao tránh `multiple=true` khi xử lý song song?

Nếu một channel giao nhiều delivery rồi các task được xử lý trên nhiều worker thread, thread hoàn tất sau có thể ACK với `multiple=true` và vô tình xác nhận những delivery **chưa hoàn tất**.

Mẫu an toàn, dễ hiểu:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
processIdempotently(delivery.getBody());
channel.basicAck(tag, false);
```

**Lưu ý:** đây là minh họa luồng success; production cần bao lỗi, phân loại transient/fatal, commit transaction và xử lý khi chính lệnh ACK thất bại. Với parallelism, ưu tiên **mỗi consumer/channel riêng** do container/worker quản lý.

### 6.3. ACK sau commit vẫn có cửa sổ redelivery

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B

    Q->>A: Deliver event E-101
    A->>DB: Ghi tác động nghiệp vụ
    DB-->>A: COMMIT thành công
    A--xQ: basicAck bị mất do connection fail
    Note over Q: Broker chưa nhận ACK
    Q->>B: Redeliver E-101
    B->>DB: Kiểm tra eventId đã xử lý?
    DB-->>B: Đã xử lý → không ghi lặp
    B->>Q: basicAck trên channel của B
```

Manual ack bảo vệ chống mất việc khi worker chết trước khi hoàn thành, nhưng **không một mình bảo đảm nghiệp vụ exactly-once**. Consumer cần idempotency.

## 7. Thực hành Java: ba consumer cạnh tranh trên một queue

Chương trình sau:

- Dùng **một TCP connection** và **ba channel consumer riêng**.
- Khai báo queue durable có hậu tố ngẫu nhiên cho từng lần chạy.
- Đặt `prefetch=2` và `autoAck=false` trên mỗi consumer.
- Mô phỏng A chậm hơn B/C để quan sát phân phối không nhất thiết bằng nhau.
- Gửi 24 message trên channel publisher riêng, bật publisher confirm.
- Mỗi callback ghi log **consumer nào xử lý**, ACK rồi mới giảm latch.
- Kiểm tra tổng xử lý thành công bằng **24**, nhưng **không assert mỗi worker xử lý đúng tám message**.

### 7.1. Chuẩn bị môi trường lab

Cần RabbitMQ AMQP 0.9.1 tại `localhost:5672`, Java 17+ và Java client tương thích. Nếu chưa có broker riêng:

```bash
docker run -d --name rabbitmq-competing-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Nếu cổng đã được dùng, đổi host port và cấu hình client; không can thiệp container/broker đang phục vụ bài khác. `labuser/labpass` chỉ phù hợp môi trường lab cô lập.

Dependency Maven Java client AMQP 0.9.1 (một phiên bản minh họa dòng 5.x):

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

### 7.2. Mã Java hoàn chỉnh

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicIntegerArray;

public final class CompetingConsumersLab {
    private static final int WORKERS = 3;
    private static final int MESSAGE_COUNT = 24;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queue = "lab.competing."
                + UUID.randomUUID().toString().substring(0, 8);

        CountDownLatch processed = new CountDownLatch(MESSAGE_COUNT);
        AtomicIntegerArray counts = new AtomicIntegerArray(WORKERS);

        try (Connection connection =
                     factory.newConnection("lab-competing-consumers")) {

            List<Channel> consumerChannels = new ArrayList<>();

            try (Channel publisherChannel = connection.createChannel()) {
                publisherChannel.queueDeclare(
                        queue, true, false, false, null);

                for (int i = 0; i < WORKERS; i++) {
                    int workerIndex = i;
                    Channel consumerChannel = connection.createChannel();
                    consumerChannels.add(consumerChannel);

                    // RabbitMQ áp prefetch=2 theo từng consumer
                    // trong kiểu sử dụng basicQos thông thường.
                    consumerChannel.basicQos(2);

                    DeliverCallback callback = (consumerTag, delivery) -> {
                        long tag =
                                delivery.getEnvelope().getDeliveryTag();
                        String eventId =
                                delivery.getProperties().getMessageId();

                        try {
                            // Chỉ mô phỏng tác vụ: worker 1 chậm hơn.
                            long delayMs = workerIndex == 0 ? 120 : 40;
                            Thread.sleep(delayMs);

                            // Production: chỉ ACK khi xử lý nghiệp vụ
                            // và transaction cần thiết đã commit.
                            System.out.printf(
                                    "worker=%d event=%s redelivered=%s%n",
                                    workerIndex + 1,
                                    eventId,
                                    delivery.getEnvelope().isRedeliver());

                            consumerChannel.basicAck(tag, false);
                            counts.incrementAndGet(workerIndex);
                            processed.countDown();

                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            // Lab: trả message để worker khác nhận.
                            consumerChannel.basicNack(tag, false, true);
                        }
                    };

                    // autoAck=false: manual acknowledgement.
                    consumerChannel.basicConsume(
                            queue, false, callback, consumerTag -> { });
                }

                publisherChannel.confirmSelect();

                for (int number = 1;
                     number <= MESSAGE_COUNT;
                     number++) {

                    String eventId = UUID.randomUUID().toString();
                    String payload = "task-" + number;

                    AMQP.BasicProperties properties =
                            new AMQP.BasicProperties.Builder()
                                    .contentType("text/plain")
                                    .contentEncoding("UTF-8")
                                    .deliveryMode(2)
                                    .messageId(eventId)
                                    .build();

                    publisherChannel.basicPublish(
                            "", queue, properties,
                            payload.getBytes(StandardCharsets.UTF_8));
                }

                publisherChannel.waitForConfirmsOrDie(10000);

                if (!processed.await(30, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Consumer chưa ACK đủ 24 message");
                }

                int total = 0;
                for (int i = 0; i < WORKERS; i++) {
                    int count = counts.get(i);
                    total += count;
                    System.out.printf(
                            "Worker %d processed %d messages%n",
                            i + 1, count);
                }

                if (total != MESSAGE_COUNT) {
                    throw new IllegalStateException(
                            "Tổng ACK thành công khác 24");
                }

                System.out.println("PASS: total processed = " + total);
                System.out.println(
                        "Lab queue, xóa đúng tên này khi xong: " + queue);

            } finally {
                // Đóng channel consumer trước khi đóng connection.
                for (Channel channel : consumerChannels) {
                    try {
                        if (channel.isOpen()) {
                            channel.close();
                        }
                    } catch (Exception closeError) {
                        System.err.println(
                                "Cannot close a consumer channel: "
                                        + closeError.getMessage());
                    }
                }
            }
        }
    }
}
```

**Lưu ý về API:** ví dụ dùng `new AMQP.BasicProperties.Builder()` để khai báo rõ content type, content encoding, delivery mode và `messageId`. Nếu project dùng client phiên bản khác, hãy đối chiếu Java API tương ứng. Không coi message persistent và queue durable là thay thế cho publisher confirm hay consumer acknowledgement.

**Vì sao đây là competing consumers?**

1. Chỉ có **một tên queue** `lab.competing.<suffix>`.
2. Ba `basicConsume(queue, false, ...)` được đăng ký trên ba channel; các consumer **không** có queue riêng.
3. Publisher tạo **24 lần publish** vào default exchange với routing key đúng tên queue, không phát thành ba bản cho ba worker.
4. Mỗi consumer ACK trên **chính channel nhận delivery**, với `multiple=false`.
5. Latch chỉ đếm các lần đã gọi ACK thành công phía client trong lab. Nó không chứng minh độ bền sau sự cố mạng hoặc business commit.
6. Worker A bị mô phỏng chậm hơn; số lượng message từng worker nhận **có thể lệch**.
7. Queue durable và messages persistent phục vụ demo; RabbitMQ có thể xác nhận publish trước khi consumer xử lý. Điều này không thay thế khả năng replay/idempotency production.

**Giới hạn của lab:** `Thread.sleep` chỉ để thể hiện chênh lệch tốc độ, **không phải cách xử lý thực tế**. Không có database, retry/DLQ hoặc transaction. Nếu một callback ném lỗi I/O, latch có thể timeout; đó là dấu hiệu cần điều tra, không nên dùng vòng lặp tự động bỏ qua lỗi và ACK.

### 7.3. Kết quả mẫu

```text
worker=2 event=<uuid-A> redelivered=false
worker=3 event=<uuid-B> redelivered=false
worker=1 event=<uuid-C> redelivered=false
...
Worker 1 processed 5 messages
Worker 2 processed 10 messages
Worker 3 processed 9 messages
PASS: total processed = 24
Lab queue, xóa đúng tên này khi xong: lab.competing.xxxxxxxx
```

Các con số `5/10/9` chỉ minh họa. Kết quả thật có thể khác, kể cả chia gần đều. Điều phải kiểm tra là **tổng 24** trong điều kiện lab ổn định và message IDs không bị xử lý lặp khi không cố ý gây lỗi.

### 7.4. Những điều cần quan sát trong Management UI

Trong RabbitMQ Management UI, mở queue `lab.competing.<suffix>` khi chương trình còn chạy:

- **Consumers:** dự kiến có ba consumer khi đã đăng ký.
- **Ready:** số message chờ; có thể tăng trong lúc publish và giảm khi worker nhận.
- **Unacked:** tổng số delivery đã giao chưa ACK, chịu ảnh hưởng prefetch.
- **Deliver / Ack rates:** tốc độ phân phối và hoàn tất.
- **Consumer tag / channel:** để thấy ba consumer không dùng cùng một channel.

Vì bài lab có thời lượng ngắn, UI có thể không kịp hiển thị tất cả trạng thái. Để quan sát rõ, tăng MESSAGE_COUNT có kiểm soát trên **lab riêng**, tăng delay một chút và dùng metrics theo thời gian; không dùng thử nghiệm này trên queue của hệ thống thật.

CLI chỉ-đọc:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
rabbitmqctl list_channels connection number consumer_count \
  messages_unacknowledged
```

Trong Docker, có thể dùng `docker exec rabbitmq-competing-lab rabbitmqctl ...` (điều chỉnh container name). Trên PowerShell nên đặt toàn bộ command trên một dòng thay vì sao chép cách tiếp dòng Bash.

## 8. Spring AMQP: tăng concurrency đúng cách

Với Spring Boot, nhiều consumer thường được quản lý bởi **listener container**, không cần tự tạo thread/channel trong từng service.

### 8.1. Queue và listener đơn giản

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersWorkQueueConfig {
    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable("orders.work").build();
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrdersWorker {
    private final OrderService service;

    OrdersWorker(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void handle(String orderCommand) {
        // Hoàn tất nghiệp vụ trong transaction/idempotency.
        service.processOnce(orderCommand);

        // Container ở chế độ AUTO sẽ ACK sau khi method
        // hoàn tất thành công; không cần basicAck thủ công.
    }
}
```

`OrderService` là thành phần nghiệp vụ tự cài đặt; code trên minh họa phần listener. Khi cần JSON contract, dùng converter phù hợp và kiểm tra version, required fields, error handler.

### 8.2. Cấu hình SimpleRabbitListenerContainerFactory

Ví dụ `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password lấy từ SPRING_RABBITMQ_PASSWORD
    listener:
      simple:
        concurrency: 2
        max-concurrency: 5
        prefetch: 10
        acknowledge-mode: auto
```

Các thuộc tính dành cho `SimpleRabbitListenerContainerFactory` mặc định trong cấu hình tương ứng:

- `concurrency=2`: container khởi động với **hai consumer** cho listener.
- `max-concurrency=5`: container **có thể mở rộng** đến năm consumer theo thuật toán điều chỉnh concurrency của nó; **không mặc định luôn có năm**.
- `prefetch=10`: giới hạn delivery chưa ACK theo phạm vi áp dụng.
- `acknowledge-mode=auto`: Spring container ACK khi listener thành công; khi listener ném lỗi, nó áp dụng error handler và requeue/reject policy.

**Không mặc định đặt `default-requeue-rejected=false` cho mọi nghiệp vụ** nếu chưa có DLX và retry plan: message gặp lỗi database tạm thời có thể bị loại hoặc dead-letter ngay, trong khi business muốn retry có backoff. Hãy phân loại lỗi dữ liệu fatal, lỗi nghiệp vụ và lỗi hạ tầng.

### 8.3. Concurrency thực tế phụ thuộc container

Spring AMQP cung cấp nhiều loại listener container:

| Container | Đặc điểm concurrency |
|---|---|
| **SimpleMessageListenerContainer (SMLC)** | Có `concurrentConsumers` và `maxConcurrentConsumers`; có thể tăng/giảm dựa trên hoạt động theo cấu hình |
| **DirectMessageListenerContainer (DMLC)** | Có `consumersPerQueue` và cơ chế thread/client dispatch khác; không coi mọi property `simple.*` là áp dụng cho DMLC |
| **@RabbitListener** | Dùng listener container factory được cấu hình, có thể chỉ định concurrency tùy loại container |

Khi dự án chọn `spring.rabbitmq.listener.type=direct` hoặc custom factory, cần xem **đúng property namespace**. Không suy rằng `simple.max-concurrency` vẫn điều khiển listener direct.

### 8.4. Mở rộng nhiều instance

Nếu ứng dụng chạy ba pod, mỗi pod có `concurrency=2`, RabbitMQ có thể thấy khoảng **sáu consumer** cùng queue. Đây là tổng consumer ở **mọi instance**, không chỉ trong một JVM.

```text
orders.work
  Pod A: consumer A1, A2
  Pod B: consumer B1, B2
  Pod C: consumer C1, C2

Tổng consumer trên queue: 6
```

Nếu HPA tăng pod từ 3 lên 10, số consumer có thể tăng từ 6 lên 20. Đừng chỉ dựa vào HPA để tăng throughput mà quên giới hạn connection/channel, CPU và database connection pool.

### 8.5. Hai listener khác nhau trên cùng queue

Nếu hai method `@RabbitListener(queues="orders.work")` cùng đăng ký, chúng **cạnh tranh nhận message**. RabbitMQ không gửi mỗi message cho **cả hai method**.

Nếu muốn mỗi method chạy một kiểu nghiệp vụ khác nhau, mỗi cái thường cần **queue riêng** và routing/binding phù hợp. Việc khai báo hai listener cùng queue chỉ đúng khi chúng **có thể thay nhau xử lý mọi message** theo một contract chung.

## 9. Consumer ưu tiên, exclusive và single active consumer

Thêm consumer chưa chắc là cách đúng nếu công việc yêu cầu một người xử lý chính.

### 9.1. Consumer priority

RabbitMQ hỗ trợ **consumer priority** bằng argument `x-priority` khi đăng ký consumer. Khi nhiều consumer cùng queue, broker ưu tiên consumer có priority cao hơn nếu chúng còn khả năng nhận; khi chúng bị chặn bởi prefetch hoặc không sẵn sàng, consumer thấp hơn có thể nhận.

Ví dụ argument:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> arguments = new HashMap<>();
arguments.put("x-priority", 10);

channel.basicConsume(
        "orders.work",
        false,
        "preferred-worker",
        false,
        false,
        arguments,
        deliverCallback,
        cancelCallback);
```

Chú ý overload Java client `basicConsume` có tham số bổ sung; đoạn mã đặt trong ngữ cảnh đã có `channel`, `deliverCallback` và `cancelCallback` được ứng dụng tạo từ trước, chỉ minh họa **ý nghĩa của x-priority**. Trong bài lab chính, không bật priority để quan sát competing consumers thông thường.

**Không coi priority như routing có bảo đảm chia phần trăm tải**: nó thiên về **ưu tiên consumer còn khả năng nhận**, không phải weight balancing 70/30.

### 9.2. Exclusive consumer

AMQP 0.9.1 cho phép đăng ký **exclusive consumer** cho một queue trong những tình huống/loại queue được hỗ trợ. Khi exclusive consumer đang hoạt động, consumer khác không thể đồng thời consume theo chế độ thông thường.

Quorum queue **không hỗ trợ exclusive consumer theo mô hình classic**; nếu cần một consumer hoạt động với khả năng chuyển vai trò sau lỗi, hãy xem **single active consumer**.

### 9.3. Single active consumer (SAC)

RabbitMQ có tính năng `x-single-active-consumer` cho queue: có thể có nhiều consumer đăng ký nhưng **chỉ một consumer active** tại một thời điểm; những consumer khác chờ làm ứng viên thay thế. Khi active consumer mất, một consumer standby được chọn để tiếp tục.

```mermaid
flowchart LR
    Q[("orders.sequential")]
    Q --> A["Active consumer<br/>đang nhận message"]
    Q -.-> B["Standby consumer B"]
    Q -.-> C["Standby consumer C"]
    A -.->|"Mất kết nối"| B
```

Ví dụ khai báo queue mới bằng Java:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-single-active-consumer", true);

channel.queueDeclare(
        "orders.sequential", true, false, false, args);
```

Ở Spring:

```java
@Bean
Queue sequentialOrdersQueue() {
    return QueueBuilder.durable("orders.sequential")
            .singleActiveConsumer()
            .build();
}
```

**Lưu ý cấu hình:** SAC là thuộc tính thường phải thiết lập **khi khai báo queue** qua argument, không thể giả định bật/tắt bằng policy tùy ý trên queue đã tồn tại. Queue đang có cấu hình khác có thể báo `PRECONDITION_FAILED`; cần migration topology có kiểm soát, không xóa queue production để thử.

**SAC khác competing consumers:**

- Competing consumers: nhiều consumer active chia load.
- SAC: một consumer active, các consumer khác dự phòng.
- SAC **không đảm bảo exactly-once nghiệp vụ**, vì failover có thể redeliver những message chưa ACK.
- SAC giúp giảm song song giữa consumer, nhưng nếu handler tự đưa task sang thread pool hoặc prefetch quá lớn thì **thứ tự side effect** vẫn cần thiết kế.

### 9.4. Khi nào chọn giải pháp nào?

| Yêu cầu | Lựa chọn thường phù hợp |
|---|---|
| Tăng throughput, message độc lập, thứ tự hoàn tất không quan trọng | Competing consumers, prefetch và concurrency theo đo đạc |
| Mỗi dịch vụ khác nhau phải nhận mọi event | Queue riêng theo subscription, rồi cạnh tranh consumer bên trong từng queue |
| Cần một consumer active với dự phòng | SAC trên queue hỗ trợ |
| Cần thứ tự cho từng `orderId` nhưng vẫn xử lý song song giữa các đơn | Phân vùng/shard theo khóa nghiệp vụ hoặc thiết kế tuần tự theo aggregate |
| Bắt buộc một consumer và không muốn standby | Exclusive consumer khi loại queue hỗ trợ, cân nhắc availability |
| Consumer yếu và message rất nặng | Giảm prefetch, giới hạn concurrent side effects và chia queue nếu phù hợp |

## 10. Thứ tự phân phối và thứ tự hoàn tất

Một queue thường có tính FIFO ở cấp enqueue/delivery theo điều kiện nhất định. Nhưng **nhiều consumer không đảm bảo hoàn tất nghiệp vụ theo thứ tự ban đầu**.

Ví dụ:

```text
Queue: M1, M2

Consumer A nhận M1, cần 2 giây để xử lý
Consumer B nhận M2, chỉ cần 50 ms

Thứ tự broker giao:   M1 → M2
Thứ tự commit DB:      M2 → M1
```

Nếu M1 là “tạo đơn” và M2 là “hủy đơn”, thực thi ngược thứ tự có thể gây kết quả sai nếu nghiệp vụ không kiểm soát version/state.

### 10.1. Những nguồn làm thay đổi thứ tự quan sát

- Nhiều consumer hoàn tất với thời gian khác nhau.
- Một consumer có prefetch lớn và xử lý task nội bộ bất đồng bộ.
- NACK/requeue và redelivery.
- Nhiều publisher channel gửi đồng thời.
- Consumer priorities, SAC failover và message priority (nếu có).
- Retry queue, DLX và replay sau thời gian chờ.

**Không hứa rằng `prefetch=1` + nhiều consumer = global processing order.** Nó chỉ giới hạn số delivery chưa ACK trên từng consumer.

### 10.2. Cần thứ tự theo khóa nghiệp vụ?

Nếu thứ tự quan trọng **trong phạm vi một đơn hàng**, có thể:

1. Gắn `orderId`/aggregate key cho message.
2. Dùng hash/consistent routing để đưa cùng key tới cùng shard queue/worker.
3. Mỗi shard xử lý theo thứ tự đã định nghĩa, có version/sequence validation.
4. Cho phép các shard của những khóa khác nhau xử lý song song.
5. Cẩn trọng khi thay số shard vì mapping key có thể đổi và message cũ còn chờ.

Một queue với SAC có thể phù hợp khi cần **tuần tự hóa toàn bộ**, nhưng throughput bị giới hạn bởi một active consumer và mọi việc phải chịu cùng bottleneck.

## 11. Redelivery, retry và dead-letter trong mô hình nhiều consumer

Một worker đang xử lý message có thể thất bại vì:

- Lỗi hạ tầng tạm thời (database timeout, API 503).
- Lỗi dữ liệu không thể tự sửa (schema sai, thiếu trường).
- Lỗi nghiệp vụ dự kiến (không đủ hàng, đơn đã hủy).
- Bug trong code hoặc race ở database.
- Pod crash, channel đóng, connection timeout.

Không áp dụng cùng một chính sách cho mọi lỗi.

| Lỗi | Hướng xử lý | Vì sao |
|---|---|---|
| DB/API tạm thời unavailable | Retry **có backoff và giới hạn**, có thể qua retry queue/scheduler | Có thể tự phục hồi, tránh hot loop |
| JSON/schema sai | Reject không requeue, DLQ/quarantine | Gửi lại nguyên payload vẫn sai |
| Không đủ hàng (kết quả nghiệp vụ bình thường) | Ghi trạng thái/kết quả nghiệp vụ, rồi ACK | Không coi là lỗi hạ tầng |
| Consumer chết trước ACK | Broker có thể requeue/redeliver | Cần idempotency tránh lặp sau commit mơ hồ |
| Lỗi lập trình lặp lại | Cảnh báo, circuit breaker, DLQ/triage có kiểm soát | Requeue vô hạn làm nghẽn queue |
| Duplicate eventId đã xử lý | Bỏ qua side effect, ACK | Đạt hiệu ứng idempotent |
| Quorum queue vượt delivery limit | Có thể dead-letter/discard theo cấu hình | Tránh poison message quay vòng mãi |

### 11.1. Vì sao immediate requeue có thể gây nghẽn?

Giả sử `M1` luôn bị lỗi parse. Consumer A nhận M1 → `basicNack(requeue=true)` → RabbitMQ đưa M1 về hàng đợi → consumer B nhận M1 → tiếp tục NACK → consumer C lại nhận M1.

```mermaid
flowchart LR
    Q[("orders.work")] --> A["Worker A"]
    A -->|"NACK requeue=true"| Q
    Q --> B["Worker B"]
    B -->|"NACK requeue=true"| Q
    Q --> C["Worker C"]
    C -->|"NACK requeue=true"| Q
```

Vòng lặp có thể làm tăng CPU, network, log, độ trễ message hợp lệ và số delivery. **Nhiều consumer không sửa được payload sai.**

Thiết kế tốt hơn: phân loại lỗi; với lỗi vĩnh viễn, chuyển DLQ; với lỗi tạm thời, dùng backoff, giới hạn attempt và cảnh báo khi vượt ngưỡng.

### 11.2. DLX không đồng nghĩa backup

Khi consumer dùng `basicNack(tag,false,false)` hoặc `basicReject(tag,false)`, message **có thể được dead-letter** nếu queue có cấu hình DLX và routing key/binding hợp lệ. Nếu không có đích đến, message có thể bị loại.

Với quorum queue, có thêm cơ chế at-least-once dead-lettering khi cấu hình đúng và đáp ứng điều kiện; không đồng nhất mọi loại queue/strategy.

### 11.3. Quorum queue và poison messages

Quorum queue có thể theo dõi số lần giao bị thất bại thông qua metadata liên quan đến delivery count và cấu hình `delivery-limit`. Khi vượt giới hạn, message có thể bị dead-letter hoặc loại tùy queue config. Điều này giúp tránh một message lỗi quay vòng vĩnh viễn, nhưng **không thay thế việc phân loại lỗi và thiết kế retry/backoff có chủ đích**.

### 11.4. Một queue đầy không tự mở rộng nhờ thêm consumer

Nếu consumer bị nghẽn do database, thêm worker có thể tăng số connection DB chờ hoặc số message Unacked nhưng không làm số ACK tăng đáng kể. Cần quan sát `ready`, `unacked` và tốc độ xử lý thực tế trước khi mở rộng.

## 12. Idempotency: vì sao nhiều consumer vẫn có thể xử lý trùng?

Một logical event có thể xuất hiện nhiều lần do:

- Publisher retry vì confirm không đến.
- Consumer mất ACK sau khi DB commit.
- Consumer NACK/requeue.
- Retry interceptor/listener container thực hiện gọi lại.
- DLQ replay hoặc phát lại event từ log.
- Hai producer cùng phát nhầm một sự kiện.

**Một queue có nhiều consumer không tự phát thành nhiều bản sao trên mọi worker**, nhưng điều đó **không đồng nghĩa side effect chỉ chạy đúng một lần**.

### 12.1. Khóa idempotency

Với subscription `inventory-reserver`, chọn khóa:

```text
(consumer_name, eventId)
("inventory-reserver", "E-101")
```

Nếu inventory và email có queue riêng, **mỗi subscription** cần quyền xử lý E-101 một lần theo nghiệp vụ. Không dùng một cờ “event E-101 đã được mọi dịch vụ xử lý” để chặn cả subscription khác.

### 12.2. Unique constraint + business transaction

Ví dụ cơ sở dữ liệu:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Quy trình:

1. Nhận message, validate schema và lấy `eventId`.
2. Bắt đầu transaction DB.
3. Insert dấu `(consumer_name, eventId)` bằng unique constraint.
4. Nếu đã tồn tại: event đã được xử lý theo policy → bỏ qua tác động lặp, ACK delivery.
5. Nếu insert mới thành công: thực hiện thay đổi nghiệp vụ **trong cùng transaction**.
6. Commit thành công rồi ACK broker.
7. Nếu crash sau commit nhưng trước ACK, lần redelivery tiếp theo thấy unique key và không cập nhật nghiệp vụ lần nữa.

Nếu side effect là gọi API bên ngoài hoặc gửi email, giao dịch DB cục bộ không thể tự rollback email đã gửi; cần idempotency key của đích, outbox, state machine hoặc workflow riêng.

### 12.3. ACK không có nghĩa business transaction

Publisher confirm, consumer ACK và DB commit là những mốc độc lập:

| Mốc | Chứng minh điều gì? | Chưa chứng minh điều gì? |
|---|---|---|
| Publisher confirm ACK | Broker đã xử lý publish theo semantics của queue | Consumer đã hoàn tất nghiệp vụ |
| Consumer `basicAck` | Broker đã nhận/đang xử lý xác nhận delivery | Code chắc chắn không có bug/side effect trùng |
| DB commit | Thay đổi trong DB transaction đã thành công | Broker đã nhận ACK |
| Business result event | Theo hợp đồng kết quả riêng của hệ thống | Không tự tạo exactly-once giữa nhiều hệ |

Consumer idempotency đóng vai trò nối khoảng trống giữa commit và ACK.

## 13. Kích thước concurrency, prefetch và throughput

### 13.1. Ước lượng công suất

Nếu mỗi worker có thể xử lý bền vững khoảng `20 message/giây`, năm worker lý tưởng có thể cung cấp tối đa khoảng `100 message/giây` nếu **không có bottleneck chung**.

```text
Công suất lý thuyết = workers × throughput mỗi worker
                    = 5 × 20 = 100 msg/s
```

Khi tốc độ publish là 150 msg/s, backlog tăng khoảng 50 msg/s nếu điều kiện giữ ổn định và không có drop/retry. Khi tăng lên 10 worker, công suất lý thuyết 200 msg/s **không bảo đảm** đạt được nếu database chỉ xử lý 120 giao dịch/s.

### 13.2. Little's law để hiểu in-flight

Một ước lượng hữu ích:

\[
L \approx \lambda W
\]

Trong đó `L` là số công việc trung bình đang có trong giai đoạn quan sát, `λ` là throughput ổn định và `W` là thời gian trung bình đi qua giai đoạn đó.

Ví dụ tiêu thụ 100 message/s với thời gian xử lý trung bình 0,1 s, số task thật sự đang xử lý đồng thời có thể ở mức khoảng 10. Nếu prefetch tổng 100, phần còn lại có thể chỉ chờ phía client chứ không làm CPU/DB xử lý nhanh hơn.

**Đừng nhầm:** `messages_unacknowledged` có thể gồm cả message đang chờ trong buffer của consumer, không phải toàn bộ đều đang sử dụng CPU.

### 13.3. Công thức lập kế hoạch backlog

```text
Arrival rate = 300 msg/s
Effective ACK rate = 220 msg/s

Backlog tăng ròng ≈ 80 msg/s
Sau 5 phút ≈ 24.000 message bổ sung,
nếu các tốc độ ổn định và không có TTL/drop/retry.
```

Công thức dùng để lập kế hoạch, không thay cho metrics vì arrival rate, processing latency và số worker luôn thay đổi. Mục tiêu là có **safety margin** để xử lý burst và lỗi downstream.

### 13.4. Khi nào tăng consumer, khi nào giảm prefetch?

| Dấu hiệu | Cách suy nghĩ |
|---|---|
| Ready tăng, Unacked thấp, CPU consumer còn rảnh | Có thể thêm consumer hoặc kiểm tra không có consumer sẵn sàng |
| Ready tăng, Unacked chạm tổng prefetch, CPU consumer bận và downstream khỏe | Có thể tăng xử lý song song/worker theo phép đo |
| Ready tăng, DB connection pool full, latency DB tăng | Thêm consumer có thể làm nặng hơn; tối ưu/giới hạn downstream |
| Ready không lớn nhưng Unacked rất cao | Prefetch quá cao hoặc handler kẹt; kiểm tra timeout, worker thread, API ngoài |
| Ít Ready, throughput thấp, mỗi consumer chờ mạng | Có thể tăng prefetch vừa phải và concurrency |
| Thứ tự xử lý bị đảo | Giảm concurrency hoặc phân vùng theo khóa; chỉ tăng prefetch không giải quyết |
| Nhiều redelivery, restart, poison messages | Kiểm tra ACK, crash, retry, DLX/delivery-limit và idempotency |
| Node broker bị disk/memory alarm | Kiểm soát ingress/backpressure, không mở worker vô hạn |

### 13.5. Chi phí tạo nhiều consumer

Mỗi consumer/channel chiếm tài nguyên broker và client. Nhiều instance tạo thêm TCP connections, heartbeats, CPU, GC, database pools và mạng. Với quorum queue, phân phối message còn phụ thuộc khả năng xử lý của leader/replicas và dữ liệu ghi bền. **Scale-out phải dựa trên bottleneck được đo**, không dựa vào niềm tin “càng nhiều consumer càng nhanh”.

## 14. Consumer resilience và vận hành cụm

### 14.1. Consumer cancel và queue biến mất

Nếu queue bị xóa hoặc broker cancel consumer, Java client có thể nhận **consumer cancel notification**. Ứng dụng phải log nguyên nhân, dừng xử lý trên channel không hợp lệ và đăng ký lại khi topology phục hồi, thay vì âm thầm đứng yên chờ.

Spring listener container thường có cơ chế khôi phục consumer, nhưng nếu queue **không tồn tại lâu dài**, ứng dụng vẫn có thể thất bại hoặc liên tục retry startup. Cần quản lý topology bằng quy trình triển khai có kiểm soát.

### 14.2. Reconnect và redelivery

Mất TCP connection dẫn đến đóng các channel và consumer liên quan. Message Unacked có thể được broker đưa lại queue, rồi giao cho worker khác. RabbitMQ Java client có automatic recovery trong những tình huống phù hợp nhưng **không làm business transaction trở nên exactly-once**.

Ứng dụng nên có:

- Health/readiness check phản ánh kết nối và trạng thái listener.
- Giới hạn số lần retry và exponential backoff/jitter.
- Cảnh báo khi consumer count giảm về 0 hoặc khi Ready tăng đột ngột.
- Idempotency khi message được giao lại.
- Graceful shutdown cho các worker đang xử lý.

### 14.3. Graceful shutdown

Quy trình đề xuất:

```mermaid
flowchart TD
    A["Nhận tín hiệu shutdown"] --> B["Ngừng nhận message mới<br/>/ cancel consumer theo API"]
    B --> C["Đợi tác vụ đang xử lý hoàn tất<br/>trong hạn shutdown"]
    C --> D{"Đã commit thành công?"}
    D -->|"Có"| E["ACK trên receiving channel"]
    D -->|"Không"| F["NACK/requeue hoặc để broker redeliver<br/>theo policy"]
    E --> G["Đóng channel/connection"]
    F --> G
```

Trong Spring, để container quản lý lifecycle và graceful shutdown theo phiên bản đang dùng. Không tự đóng connection khi worker vẫn đang ghi DB và gửi ACK, trừ khi chấp nhận redelivery và đã có idempotency.

### 14.4. Thời gian ACK và consumer timeout

RabbitMQ có cơ chế **consumer acknowledgement timeout** để bảo vệ tài nguyên khi consumer giữ delivery Unacked quá lâu. Với handler chạy hàng chục phút, cần thiết kế công việc phù hợp: chia tác vụ, chuyển sang trạng thái job lâu dài ở DB hoặc điều chỉnh timeout có kiểm soát theo yêu cầu. Không tăng timeout vô hạn chỉ để che giấu worker treo.

### 14.5. Bảo mật nhiều consumer

- Mỗi application chỉ cần quyền `read` trên queue được consume, cộng các quyền khác thực sự cần thiết.
- Không cấp quyền `configure`/`write` rộng cho mọi consumer nếu không có nhu cầu.
- Sử dụng TLS và credential riêng khi kết nối qua mạng không tin cậy.
- Không log full payload chứa thông tin nhạy cảm.
- Không để một consumer lỗi vô hạn tạo ra log/metric cardinality lớn từ `eventId`.
- Phân tách vhost hoặc queue khi tenant/security boundary yêu cầu; không dùng một queue toàn hệ thống nếu các bên không được phép thấy công việc của nhau.

## 15. Bài thực hành tổng hợp

### Thí nghiệm A — Ba consumer với prefetch=2

1. Khởi động broker lab, mở Management UI.
2. Chạy Java chương trình ở Mục 7.
3. Ghi số message mỗi worker xử lý; kiểm tra **tổng là 24**.
4. Quan sát Ready, Unacked và consumer count trong lúc chạy.
5. Lặp lại vài lần với queue mới, không giả định cùng một phân phối ở mọi lần.

**Câu hỏi:** nếu worker A chậm hơn nhưng vẫn có lúc nhận nhiều message, có phải RabbitMQ bị lỗi round-robin không? Không: thực tế dispatch còn tùy timing, prefetch và khả năng consumer.

### Thí nghiệm B — So sánh prefetch=1 và prefetch=10

Trong lab:

1. Giữ ba consumer và 60 message, cố định tốc độ xử lý giả lập.
2. Chạy với `prefetch=1`.
3. Chạy lại với queue mới và `prefetch=10`.
4. Đo throughput, thời gian xử lý toàn lô, số message mỗi worker, peak Unacked.
5. Ghi chi tiết version RabbitMQ/Java client, machine và thời gian xử lý.

**Không kết luận dựa trên một lần chạy.** Với callback chỉ sleep, prefetch cao có thể không cải thiện nhiều, nhưng có thể tăng số message nằm Unacked ở worker chậm.

### Thí nghiệm C — Tắt một consumer trước ACK

Để quan sát redelivery:

1. Tạo queue **riêng** với một message có `eventId` rõ ràng.
2. Consumer A nhận ở chế độ manual ACK nhưng cố ý **không ACK**.
3. Trong lab riêng, đóng connection/channel A.
4. Consumer B đăng ký cùng queue và nhận lại message.
5. In `redelivered` và eventId; so sánh với lần giao đầu.
6. Xử lý idempotent rồi ACK trên channel B.

**Kết quả:** một lần publish có thể dẫn đến hai lần delivery ở hai worker. Đây **không phải** exchange gửi hai bản sao vào queue.

### Thí nghiệm D — Thử immediate requeue và bounded retry

1. Tạo message sai JSON schema vào queue lab với DLX.
2. Cho một consumer thực hiện NACK với `requeue=true`, quan sát message có thể được giao đi giao lại.
3. Dừng thí nghiệm kịp thời; không chạy vòng lặp vô hạn quá lâu.
4. Đổi handler sang `requeue=false` cho lỗi cố định và kiểm tra DLQ.
5. Với lỗi DB giả lập, thiết kế retry có delay/backoff và giới hạn số lần.

**Không dùng queue production để kích hoạt poison-message loop.**

### Thí nghiệm E — So sánh competing và pub/sub

1. Tạo **một** queue, đăng ký ba consumer. Publish năm message; đếm tổng các lần xử lý thành công.
2. Tạo **ba queue riêng** cùng bind một fanout exchange. Publish năm message; đếm theo từng queue.
3. Giải thích vì sao thí nghiệm 1 có khoảng năm delivery ban đầu trên toàn nhóm, còn thí nghiệm 2 có khoảng **15 queued copies** trên ba queue, trước khi consumer nhận.
4. Thêm idempotency theo subscription nếu cần replay hoặc thử publisher retry.

### Thí nghiệm F — Khi cần giữ thứ tự

1. Publish M1="CREATE" rồi M2="CANCEL" cho cùng `orderId`.
2. Cho hai worker xử lý với thời gian giả lập khác nhau.
3. Quan sát khả năng M2 commit trước M1.
4. Chuyển sang SAC hoặc một luồng xử lý tuần tự, thử lại.
5. Thảo luận cần những bảo đảm bổ sung nào khi có retry, redelivery và version/state trong DB.

### Bảng báo cáo gợi ý

| Cấu hình | Workers | Prefetch | Total ACK | Peak Unacked | Throughput đo được | Nhận xét |
|---|---:|---:|---:|---:|---:|---|
| A | 3 | 2 | ... | ... | ... | ... |
| B1 | 3 | 1 | ... | ... | ... | ... |
| B2 | 3 | 10 | ... | ... | ... | ... |
| E1: 1 queue | 3 | ... | ... | ... | ... | Competing |
| E2: 3 queues | ... | ... | ... | ... | ... | Pub/sub |

Số liệu phải được lấy từ lần chạy thật; không điền số dự đoán như thể đã đo.

## 16. Câu hỏi tự kiểm tra

1. Một queue có ba consumer. Một lần publish có tạo ba queued copies không?
2. Vì sao nên dùng nhiều queue khi inventory và email đều cần xử lý cùng event?
3. RabbitMQ có bảo đảm 30 message sẽ chia 10/10/10 cho ba consumer không?
4. Khi một consumer bị chặn bởi prefetch, consumer khác còn đủ quota có thể nhận message tiếp theo không?
5. Với bốn consumer, `prefetch=5`, tổng Unacked có thể ở mức bao nhiêu khi tất cả đều đầy quota?
6. Broker `autoAck=true` khác Spring container `acknowledge-mode=auto` ở điểm nào?
7. Vì sao delivery tag 42 từ channel A không được ACK bằng channel B?
8. Vì sao ACK trước khi commit DB có nguy cơ mất công việc?
9. Vì sao ACK sau commit DB vẫn không đủ cho exactly-once?
10. Một worker nhận message rồi crash, RabbitMQ có thể làm gì với delivery chưa ACK?
11. Trong trường hợp JSON sai kiểu, `basicNack(requeue=true)` liên tục có thể gây hậu quả gì?
12. Tăng số consumer có chắc làm throughput tăng nếu DB pool đã đầy không?
13. Vì sao `prefetch=1` không bảo đảm thứ tự hoàn tất trên nhiều consumer?
14. Single active consumer khác exclusive consumer và competing consumers ở đâu?
15. Có hai method Spring `@RabbitListener` cùng queue: mỗi method có nhận mọi message không?
16. Khi queue Ready thấp nhưng Unacked rất cao, bạn sẽ kiểm tra những gì?
17. Một consumer ưu tiên cao còn quota có làm phân phối công việc lệch không?
18. Trong quorum queue có delivery limit, message lỗi lặp lại có thể được xử lý ra sao?
19. Vì sao cần dùng `eventId` ổn định và idempotency scope theo subscription?
20. Khi scale số pod từ 3 lên 6, mỗi pod có hai consumer, cần kiểm tra những tài nguyên nào ngoài số consumer?

## 17. Checklist thiết kế và vận hành

- [ ] Đã xác định cần **chia việc trên một queue** hay **nhiều subscription độc lập**.
- [ ] Mọi consumer cùng queue dùng chung hợp đồng xử lý phù hợp.
- [ ] Có manual ack hoặc Spring container AUTO ack sau khi xử lý thành công.
- [ ] Không ACK trước commit business side effect.
- [ ] ACK/NACK dùng **đúng receiving channel** và delivery tag.
- [ ] Không tùy tiện dùng `multiple=true` nếu delivery được xử lý song song.
- [ ] Có `prefetch` theo khả năng worker; không chọn cực lớn chỉ vì muốn throughput cao.
- [ ] Consumer concurrency và số pod được tính tổng, không chỉ theo một instance.
- [ ] Đã đo Ready, Unacked, ACK rate, processing latency, redelivery rate và downstream saturation.
- [ ] Lỗi transient có bounded retry/backoff; lỗi dữ liệu có DLQ/quarantine nếu cần.
- [ ] Không requeue vô hạn poison message.
- [ ] Consumer có idempotency dựa trên eventId và subscription.
- [ ] Khi cần thứ tự, đã đánh giá SAC/sharding/aggregate version thay vì tin round-robin.
- [ ] Có health check, graceful shutdown, connection recovery và consumer cancel handling.
- [ ] Với quorum queue, đã kiểm tra behavior của prefetch, delivery limit và dead-lettering.
- [ ] Đã tính tác động đến database pool và API downstream trước khi tăng workers.
- [ ] Queue/lab được cô lập; không xóa/purge message trên môi trường chung.
- [ ] Quyền read/consume, credential, TLS và log dữ liệu nhạy cảm được quản lý phù hợp.

## 18. Tổng kết và tài liệu tham khảo

**Những điều cần ghi nhớ:**

1. **Competing consumers là nhiều worker chia công việc của cùng một queue.** Một message chỉ được giao cho một consumer tại một thời điểm trong luồng xử lý thông thường, nhưng có thể **redeliver** nếu ACK chưa đến broker.
2. **Round-robin là cách hình dung, không phải cam kết chia đều tuyệt đối.** Prefetch, tốc độ ACK, worker chậm, consumer priorities và trạng thái kết nối quyết định phân phối quan sát được.
3. **Manual ACK + idempotency là nền tảng tin cậy.** ACK sau business commit; chấp nhận khả năng redelivery sau crash/mất ACK và ngăn tác động nghiệp vụ lặp.
4. **Tăng consumer cần đi cùng giới hạn tải và đo downstream.** Queue Ready giảm chỉ có giá trị khi số ACK/s, thời gian chờ và business success thực sự cải thiện.
5. **SAC và phân vùng theo khóa** phù hợp khi cần giảm song song hoặc giữ thứ tự; **nhiều queue riêng** phù hợp khi mỗi dịch vụ cần bản event độc lập.

Tài liệu chính thức nên đối chiếu theo phiên bản đang dùng:

1. [RabbitMQ Tutorial #2 — Work Queues (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java): competing consumers, round-robin, acknowledgement, prefetch và fair dispatch.
2. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, priorities, single active consumer và acknowledgement timeout.
3. [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): cách RabbitMQ áp dụng prefetch per-consumer và giới hạn.
4. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, delivery tags, requeue và publish confirms.
5. [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle, Ready/Unacked và các giới hạn.
6. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum delivery-limit, poison message handling, dead-lettering và các giới hạn.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel thread safety, consumer callbacks và automatic recovery.
8. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject/nack, retry và dead-letter routing.
9. [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers` và `consumersPerQueue`.
10. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, acknowledge modes, message converters và error handlers.

Khi hiểu chính xác **một queue phân phối việc cho nhiều consumer như thế nào**, bạn có thể mở rộng xử lý bất đồng bộ bằng RabbitMQ mà vẫn kiểm soát ACK, prefetch, retry, dead-letter, thứ tự và tác động nghiệp vụ — thay vì chỉ tăng số worker rồi giả định hệ thống sẽ tự chia đều và tự an toàn.
