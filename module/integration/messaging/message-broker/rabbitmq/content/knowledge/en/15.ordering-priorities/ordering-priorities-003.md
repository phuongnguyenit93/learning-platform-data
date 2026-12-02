# Nhiều producer, nhiều channel và việc xen kẽ thông điệp

**Chương:** Thứ tự và ưu tiên  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange, queue, binding, routing, Java/Spring AMQP; liên hệ đến publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, điều tiết tải, bảo mật và vận hành cụm.

Giả sử hệ thống thương mại điện tử có hai producer gửi sự kiện đến cùng queue `orders.events`:

- **Producer A** gửi lần lượt `A1, A2, A3`.
- **Producer B** gửi lần lượt `B1, B2, B3`.

Khi hai producer dùng **hai AMQP channel riêng**, RabbitMQ có thể ghi nhận chuỗi như:

```text
A1, B1, B2, A2, A3, B3
```

Hoặc:

```text
B1, A1, B2, A2, B3, A3
```

Hai kết quả trên đều hợp lý nếu **thứ tự riêng của A** vẫn là `A1 < A2 < A3` và **thứ tự riêng của B** vẫn là `B1 < B2 < B3`. Broker không có nghĩa vụ xếp toàn bộ message theo thời điểm hai application thread gọi `basicPublish` trên các channel khác nhau.

Đây là nguyên nhân khiến những lập luận như “A publish trước B 2 ms nên A chắc chắn nằm trước B trong queue” hoặc “RabbitMQ queue FIFO nên mọi producer đều được sắp theo timestamp” thường dẫn đến lỗi thiết kế.

> **Quy tắc chính:** Trong điều kiện queue thông thường, message gửi **tuần tự trên cùng một channel** được enqueue theo thứ tự publish ở mỗi queue đích. Các chuỗi gửi từ **nhiều connection/channel** có thể được broker route **đồng thời và xen kẽ**. FIFO của queue là FIFO theo **thứ tự enqueue**, không phải thứ tự toàn cục do đồng hồ của các producer tự tạo.

Bài học này tập trung vào **xen kẽ giữa producer/channel**, đồng thời phân biệt thứ tự enqueue, delivery, xử lý nghiệp vụ, consumer ACK và publisher confirms. Sau đó ta xây dựng cách kiểm chứng và giải pháp khi yêu cầu nghiệp vụ thực sự cần thứ tự.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích bảo đảm thứ tự khi publish tuần tự trên **một AMQP channel**.
2. Phân biệt producer process, Java thread, TCP connection, AMQP channel và logical event stream.
3. Dự đoán các kiểu **interleaving hợp lệ** khi hai producer/channel cùng gửi tới một queue.
4. Giải thích vì sao không thể dựa vào timestamp, thứ tự log, `basicPublish` return hoặc publisher confirm để tạo global order.
5. Phân biệt thứ tự **publish, enqueue, delivery, business commit, ACK và confirm**.
6. Tránh dùng chung Java client `Channel` cho nhiều thread publish đồng thời gây **frame interleaving** ở mức giao thức.
7. Viết bài lab Java dùng **hai publisher channels** và một reader để kiểm chứng thứ tự theo từng producer.
8. Hiểu tác động của `RabbitTemplate` channel caching và nhiều thread trong Spring AMQP.
9. Thiết kế thứ tự **theo aggregate key** bằng business sequence/version, outbox, routing partition và một luồng xử lý mỗi shard.
10. Phân biệt xen kẽ multi-producer với reorder do **priority, nhiều consumer, requeue/redelivery hoặc retry publish**.
11. Viết test oracle chấp nhận interleaving ngẫu nhiên nhưng bắt được vi phạm thứ tự trong một chuỗi.
12. Lựa chọn giữa queue với Single Active Consumer, sharding và stream khi cần thứ tự hoặc khả năng phát lại.

## 2. Mô hình nền: có nhiều khái niệm “thứ tự”

Một thông điệp có thể xuất hiện qua những mốc khác nhau:

```mermaid
flowchart LR
    APP["Business event<br/>version/sequence"] --> CALL["Producer gọi<br/>basicPublish"]
    CALL --> WIRE["Frames trên<br/>một AMQP channel"]
    WIRE --> EX{"Exchange routing"}
    EX --> Q[("Queue enqueue order")]
    Q --> DEL["Consumer delivery"]
    DEL --> BIZ["Business commit"]
    BIZ --> ACK["Consumer ACK"]
    EX -.->|"Publisher confirms<br/>đường phản hồi khác"| CONF["Publisher ACK/NACK"]
```

Các thứ tự có ý nghĩa khác nhau:

| Loại thứ tự | Định nghĩa | Có nên dùng làm business order? |
|---|---|---|
| **Business sequence** | Version tăng dần của cùng order/account/aggregate | **Có**, nếu được cấp phát nguyên tử và kiểm chứng |
| **Thread invocation** | Thời điểm một Java thread gọi `basicPublish` | Không đủ cho nhiều threads |
| **Channel publish order** | Thứ tự publish mà broker nhận trong cùng channel | Có bảo đảm theo channel, không thành global order |
| **Queue enqueue order** | Thứ tự message được ghi vào queue cụ thể | Queue thông thường phục vụ FIFO theo thứ tự này |
| **Delivery order** | Thứ tự broker phát delivery đến consumer(s) | Có thể bị ảnh hưởng bởi priority, redelivery, nhiều consumer |
| **Processing/commit order** | Thứ tự nghiệp vụ cập nhật DB/API hoàn tất | Phụ thuộc concurrency và retry |
| **Consumer ACK order** | Thứ tự ACK đến broker | Không nhất thiết là commit order khi nhiều threads |
| **Publisher confirm order** | Thứ tự broker ACK/NACK publish | **Có thể khác** thứ tự publish; không dùng để suy global order |

Một hệ thống “đúng thứ tự” phải trả lời **đúng loại thứ tự nào** và **trong phạm vi nào**: từng channel, từng queue, từng orderId hay toàn bộ hệ thống.

### 2.1. Đặt bài toán bằng một quan hệ thứ tự

Giả sử producer A phát:

```text
A1 ≺ A2 ≺ A3
```

Producer B phát:

```text
B1 ≺ B2 ≺ B3
```

Nếu hai producer độc lập trên hai channel, broker phải giữ thứ tự **trong từng chuỗi** ở phạm vi bảo đảm enqueue, nhưng không có ràng buộc tự nhiên giữa `Ai` với `Bj`. Một chuỗi hợp lệ là:

```text
A1, B1, A2, B2, B3, A3
```

Một chuỗi **không phù hợp** với giả định “A gửi A1,A2,A3 tuần tự trên cùng channel và không có retry/priority” là:

```text
A2, A1, B1, A3, B2, B3
```

Đây không phải quy tắc “A luôn phải trước B”; chỉ là bảo vệ **thứ tự tương đối trong từng luồng**.

## 3. RabbitMQ bảo đảm gì với một channel?

Theo [RabbitMQ — Queues, Message Ordering](https://www.rabbitmq.com/docs/queues):

> Các message được publish trên **một channel** được enqueue theo **thứ tự publish** trong mọi queue mà chúng được định tuyến tới.

Diễn giải:

```mermaid
flowchart LR
    P["Publisher A"] --> C["Channel C1"]
    C -->|"publish A1 → A2 → A3"| X{"Exchange"}
    X --> Q1[("Queue Q1<br/>A1,A2,A3")]
    X --> Q2[("Queue Q2<br/>A1,A2,A3")]
```

Nếu A publish tuần tự `A1, A2, A3` trên C1 và cả ba cùng route đến Q1, RabbitMQ bảo đảm thứ tự enqueue tương ứng tại Q1. Nếu chúng cũng route đến Q2, thứ tự tương đối của các publish trên C1 được giữ tại Q2.

**Nhưng không đồng nghĩa:**

- `A1` luôn **được xử lý xong** trước `A2` nếu có nhiều consumers/threads.
- Cùng thứ tự toàn cục ở **nhiều queues** khi có thêm các channel khác cùng publish.
- Message bị requeue sẽ được **quan sát bởi mọi consumer** đúng thứ tự ban đầu.
- Publisher confirms phải xuất hiện theo cùng thứ tự publish.
- Một business transaction ở DB và lần publish trên channel nằm chung một giao dịch nguyên tử.

### 3.1. “Một channel” không phải “một producer process”

Một JVM có thể dùng:

```text
Connection X
 ├─ Channel C1 → Publisher Thread A
 ├─ Channel C2 → Publisher Thread B
 └─ Channel C3 → Publisher Thread C
```

Cả ba channel cùng dùng **một TCP connection** nhưng vẫn là **ba luồng AMQP logic độc lập**, nên message có thể xen kẽ khi được broker route vào cùng queue.

Ngược lại, một publisher process có thể tạo nhiều connections hoặc Spring `RabbitTemplate` mượn các channels khác nhau từ cache. Nhãn “cùng một ứng dụng” **không** tạo bảo đảm publish order.

### 3.2. Khi nào thứ tự riêng từng producer cũng không tồn tại?

Nếu producer A **gửi song song** A1 và A2 trên hai channel, quy tắc “một channel tuần tự” không còn áp dụng cho A1/A2:

```text
Producer A
  Thread 1 → Channel C1 → A1
  Thread 2 → Channel C2 → A2

Có thể queue nhận A2 trước A1,
dù application coi A1 là event sớm hơn.
```

Muốn suy được thứ tự riêng của A, phải chứng minh A thực sự có **một chuỗi publish tuần tự trên cùng channel** hoặc có cơ chế sequence/reorder ở tầng nghiệp vụ.

## 4. Xen kẽ giữa nhiều channel và nhiều connection

### 4.1. Hai channel trên cùng một connection

```mermaid
flowchart LR
    A["Producer A"] --> C1["Channel 1<br/>A1,A2,A3"]
    B["Producer B"] --> C2["Channel 2<br/>B1,B2,B3"]
    C1 --> X{"orders.events"}
    C2 --> X
    X --> Q[("orders.work<br/>A1,B1,B2,A2,A3,B3<br/>(một khả năng)")]
```

RabbitMQ xử lý các chuỗi trên những channel khác nhau **đồng thời**. Queue có một thứ tự enqueue thực tế, nhưng ứng dụng **không thể dự đoán duy nhất** cách hai chuỗi xen kẽ dựa vào thứ tự gọi hàm ở các threads.

### 4.2. Hai connections hoặc hai pods

```text
Pod A, connection 1, channel 1: A1 → A2 → A3
Pod B, connection 2, channel 1: B1 → B2 → B3

Queue có thể chứa:
  B1, A1, A2, B2, B3, A3
```

Các yếu tố ảnh hưởng thời điểm nhận/route: độ trễ mạng, scheduler, TCP buffers, phân phối kết nối qua node/proxy, tốc độ serialization, flow control, broker CPU và hoạt động disk/quorum.

**Không có đồng hồ chung** của producer nào được RabbitMQ dùng mặc định để sắp xếp lại thông điệp của nhiều channel theo thời gian nghiệp vụ.

### 4.3. Fanout vào nhiều queues

Nếu một channel phát A1 rồi A2 và cả hai cùng vào Q1/Q2, thứ tự **A1 trước A2** được giữ trên mỗi queue theo điều kiện queue thông thường.

Khi thêm channel B cùng phát B1/B2:

```text
Q1: A1, B1, A2, B2
Q2: B1, A1, B2, A2
```

Đây là **minh họa không nên loại trừ về mặt hợp đồng ứng dụng**: không nên yêu cầu hai queue có đúng một “global interleaving” chung giữa các channel nếu giao thức không cấp thứ tự toàn cục đó. Điều có thể kiểm là thứ tự tương đối của **A1 trước A2** và **B1 trước B2** trong mỗi queue khi không có policy reorder.

Ngay cả khi topology thật thường cho kết quả cùng thứ tự ở các queue, không coi đó là hợp đồng đúng cho mọi race, node và phiên bản.

### 4.4. Nhiều bindings không tự nhân số message cùng queue

Nếu một publish khớp nhiều bindings dẫn đến cùng một queue, RabbitMQ không tạo nhiều bản sao trong **cùng queue** chỉ vì nhiều đường routing. Mỗi queue đích nhận một queued copy cho mỗi publish thích hợp.

Nếu quan sát hai message có cùng `eventId` ở cùng queue, hãy kiểm tra **hai lần publish, retry hoặc replay** trước khi kết luận do các bindings “đã nhân đôi”.

## 5. Vì sao timestamp, log order và sequence của broker không đủ?

### 5.1. Timestamp của producer không phải broker enqueue order

Hai pods có thể có clock skew hoặc độ trễ khác nhau:

```text
Producer A logs:
  10:00:00.001 publish A1

Producer B logs:
  10:00:00.003 publish B1

Broker enqueue order có thể:
  B1 trước A1
```

Timestamps không điều khiển thứ tự broker route; nhất là khi network jitter, GC pause hoặc retry xảy ra.

Ngay cả khi đồng hồ NTP đồng bộ tương đối tốt, điều đó không tạo ra **linearizable global publish ordering** giữa nhiều channels.

### 5.2. basicPublish trả về không là đồng hồ broker

`channel.basicPublish(...)` là API gửi theo giao thức. Nó không chờ broker route/persist thành công theo mặc định.

```java
channelA.basicPublish(..., bodyA);
channelB.basicPublish(..., bodyB);
```

Hai lời gọi trên khác channels; việc một lời gọi **return trước** lời gọi kia không chứng minh broker đã enqueue message tương ứng theo thứ tự return.

### 5.3. Publisher confirms có sequence number theo channel

`confirmSelect()` bật publisher confirms trên **channel riêng**. `getNextPublishSeqNo()` cho số sequence tiếp theo trên channel đó.

```java
channelA.confirmSelect();
long seqA = channelA.getNextPublishSeqNo();

channelB.confirmSelect();
long seqB = channelB.getNextPublishSeqNo();

// seqA=1 và seqB=1 hoàn toàn có thể cùng tồn tại;
// không phải cùng một global message.
```

**Hai channel có thể cùng xuất hiện sequence=1.** Publish sequence không xác định thứ tự xuyên channel.

Hơn nữa, RabbitMQ có thể gửi confirms bất đồng bộ, gộp ACK với `multiple=true`, hoặc gửi theo thứ tự khác thứ tự publish vì các message có điều kiện ghi bền/route khác nhau. Đừng coi callback confirm xuất hiện trước là “message được enqueue trước”.

### 5.4. Consumer delivery tag cũng theo channel

Consumer nhận delivery tag 7 trên channel C có thể khác hoàn toàn tag 7 trên channel D. Delivery tag định danh **lần giao** để ACK/NACK, không phải global ordering key hay business sequence.

**Tổng kết:** muốn biểu diễn thứ tự nghiệp vụ, cần **business version/sequence** do nguồn tin cậy cấp phát, không dùng RabbitMQ publish sequence, delivery tag hoặc local timestamp thay thế.

## 6. Một bài toán kinh điển: tạo và hủy đơn hàng

Giả sử database cập nhật một orderId theo đúng thứ tự:

```text
Version 1: OrderCreated
Version 2: OrderPaid
Version 3: OrderCancelled
```

Nhưng các ứng dụng publish trên ba channels:

```mermaid
flowchart LR
    API["Order API<br/>v1 Created"] --> C1["Channel 1"]
    PAY["Payment service<br/>v2 Paid"] --> C2["Channel 2"]
    CANCEL["Cancellation worker<br/>v3 Cancelled"] --> C3["Channel 3"]
    C1 --> Q[("orders.events")]
    C2 --> Q
    C3 --> Q
```

Một enqueue order có thể là:

```text
OrderCancelled(v3), OrderCreated(v1), OrderPaid(v2)
```

Không nhất thiết RabbitMQ “sắp xếp sai”; **thứ tự nghiệp vụ** đã được phát ra qua các channel độc lập nên không có quan hệ thứ tự ở tầng transport.

Nếu consumer áp `OrderCancelled` trước khi thấy `OrderCreated`, kết quả có thể sai nếu handler không kiểm tra phiên bản/state.

### 6.1. Việc cần làm ở nguồn

Đừng coi “tạo version” là gắn một con số từ đồng hồ hoặc biến đếm local mỗi pod. Cần cấp phát version theo một nguồn kiểm soát tranh chấp:

- Update aggregate trong **DB transaction** có locking/optimistic concurrency.
- Tăng `aggregateVersion` nguyên tử trong transaction đó.
- Ghi event vào **transactional outbox** cùng order state trong DB transaction.
- Có unique constraint theo `(aggregateId, aggregateVersion)` hoặc contract tương đương.
- Relay đảm bảo không vi phạm thứ tự theo khóa khi phát event, hoặc consumer tự buffer/kiểm tra version.

Nếu hai producer cùng chỉnh một aggregate mà không có coordination, không thể “sửa” race chỉ bằng việc dùng một queue FIFO.

### 6.2. “Dùng một channel” cũng cần một người sở hữu thứ tự

Nếu hai thread cùng cố mượn một channel có lock:

```text
Thread A có event v1
Thread B có event v2

B lấy lock trước → publish v2
A lấy lock sau   → publish v1
```

Lock **ngăn hai lời gọi publish chạy đồng thời trên channel**, nhưng **không** tự đảm bảo v1 được gọi trước v2. Thứ tự **đưa vào bộ điều phối** phải khớp business version trước khi serialize.

## 7. Java client: không chia sẻ Channel để publish đồng thời

Tài liệu [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) khuyến nghị không chia sẻ `Channel` giữa nhiều threads publish. AMQP `basic.publish` có thể gồm method frame, content header và body frames; nếu nhiều threads chèn frames của nhiều message vào chung channel không an toàn, broker có thể phát hiện sai khung giao thức và đóng **connection**.

### 7.1. Anti-pattern nguy hiểm

```java
// KHÔNG ĐÚNG: channel dùng chung cho hai threads publish.
// Ví dụ chỉ minh họa lỗi thiết kế.
Channel shared = connection.createChannel();

executor.submit(() -> shared.basicPublish(
        "", "orders.work", null, bytesA));
executor.submit(() -> shared.basicPublish(
        "", "orders.work", null, bytesB));
```

Không chỉ thứ tự không chắc chắn; **frame interleaving trên wire** còn có thể gây protocol exception.

### 7.2. Cách 1: mỗi publisher thread có channel riêng

```java
Channel channelA = connection.createChannel();
Channel channelB = connection.createChannel();

// Thread A sở hữu channelA, Thread B sở hữu channelB.
// Cả hai channel có confirm tracking riêng.
```

Cách này an toàn hơn về concurrency của Java client nhưng **không tạo global ordering** giữa A/B. Nó đúng khi messages giữa producer độc lập hoặc consumer có logic xử lý version.

### 7.3. Cách 2: một publisher dispatcher có channel riêng

```mermaid
flowchart LR
    A["Producer A"] --> IN["Bounded ordered event queue"]
    B["Producer B"] --> IN
    IN --> OWNER["Một publisher dispatcher<br/>quản lý domain sequence"]
    OWNER --> CH["Một AMQP channel"]
    CH --> EX{"Exchange"}
    EX --> Q[("Queue")]
```

Cách này giúp có một **thứ tự publish được xác định tại dispatcher**. Để nó bằng business order, dispatcher phải nhận event theo domain version đã xác thực; `BlockingQueue` FIFO chỉ theo thứ tự **các thread enqueue vào queue nội bộ**, chưa chắc là business order.

### 7.4. Cách 3: channel pool

Channel pool (ví dụ qua Spring `CachingConnectionFactory`) cho phép tái sử dụng channel với **exclusive checkout** mỗi lần. Điều này giải quyết chi phí mở channel và tránh cùng một channel được dùng đồng thời **nếu cấu hình đúng**.

Nhưng nếu hai threads mượn hai channels khác nhau, messages vẫn có thể xen kẽ. Cache một channel và serialize checkout có thể tạo thứ tự theo **lượt mượn channel**, vẫn không tự định nghĩa thứ tự nghiệp vụ khi các threads chạy không xác định.

## 8. Bài lab Java: hai producer, hai channel, một queue

Bài lab sẽ **không assert một interleaving cố định**. Thay vào đó nó xác minh **hai chuỗi producer riêng vẫn tăng dần** khi queue nhận message theo thứ tự đã enqueue.

### 8.1. Môi trường

Cần RabbitMQ AMQP 0.9.1 trên `localhost:5672`, JDK 17+ và Java client. Có thể dùng broker lab riêng:

```bash
docker run -d --name rabbitmq-ordering-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

**Chỉ tạo nếu cổng trống và là môi trường lab cô lập**. Nếu đã có broker cho bài học khác, đổi host ports, dùng queue riêng và không purge/delete dữ liệu của người khác. Username/password trong ví dụ chỉ dành cho local lab.

Dependency Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Dòng dependency là ví dụ tương thích với Java client 5.x; tại dự án thật phải kiểm tra phiên bản broker/client và chính sách quản lý dependency.

### 8.2. Ý tưởng kiểm thử

- Tạo **một queue durable mới**, không priority/TTL/overflow/consumer khác.
- Mỗi producer được cấp **một channel riêng** trên cùng một connection.
- Gọi `confirmSelect` trên cả hai channels trước publish.
- Hai Java tasks được khởi động gần đồng thời bằng `CountDownLatch`.
- A publish `A|1 … A|20` **tuần tự** trên channel A.
- B publish `B|1 … B|20` **tuần tự** trên channel B.
- Đợi confirmations của cả hai chuỗi.
- **Chỉ sau khi publishers hoàn tất**, reader channel khác lấy lần lượt 40 messages bằng `basicGet(autoAck=false)`, ghi lại thứ tự và ACK từng delivery.
- Với mỗi producer, assert `seq` trong chuỗi quan sát **tăng dần**; không assert A phải nhận trước B hoặc số lần chuyển A↔B.

### 8.3. Chương trình Java độc lập

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class MultiplePublishersInterleavingLab {
    private static final int PER_PRODUCER = 20;
    private static final long CONFIRM_TIMEOUT_MS = 10_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queue = "lab.ordering."
                + UUID.randomUUID().toString().substring(0, 8);

        try (Connection connection =
                     factory.newConnection("ordering-interleaving-lab");
             Channel admin = connection.createChannel();
             Channel producerA = connection.createChannel();
             Channel producerB = connection.createChannel();
             Channel reader = connection.createChannel()) {

            // Khai báo rõ classic queue, không bật x-max-priority;
            // tránh phụ thuộc default queue type của broker lab.
            Map<String, Object> queueArgs =
                    Map.of("x-queue-type", "classic");
            admin.queueDeclare(queue, true, false, false, queueArgs);

            // Confirm mode RIÊNG trên mỗi channel.
            producerA.confirmSelect();
            producerB.confirmSelect();

            CountDownLatch ready = new CountDownLatch(2);
            CountDownLatch start = new CountDownLatch(1);
            ExecutorService pool = Executors.newFixedThreadPool(2);

            try {
                Future<?> a = pool.submit(() -> {
                    try {
                        publishSeries(
                                producerA, queue, "A", ready, start);
                    } catch (Exception error) {
                        throw new IllegalStateException(
                                "Producer A failed", error);
                    }
                });

                Future<?> b = pool.submit(() -> {
                    try {
                        publishSeries(
                                producerB, queue, "B", ready, start);
                    } catch (Exception error) {
                        throw new IllegalStateException(
                                "Producer B failed", error);
                    }
                });

                if (!ready.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Publishers did not become ready");
                }
                start.countDown();

                // Chờ cả hai publishers hoàn tất VÀ đã được confirm.
                a.get(30, TimeUnit.SECONDS);
                b.get(30, TimeUnit.SECONDS);

            } finally {
                start.countDown(); // Không để task treo khi setup lỗi.
                pool.shutdownNow();
            }

            int total = PER_PRODUCER * 2;
            int queued = admin.queueDeclarePassive(queue)
                    .getMessageCount();

            if (queued != total) {
                throw new IllegalStateException(
                        "Expected " + total
                                + " Ready messages, got " + queued);
            }

            List<String> observedOrder = new ArrayList<>();
            Map<String, Integer> lastSequence = new HashMap<>();
            Map<String, Integer> perProducerCount = new HashMap<>();
            Set<String> idsSeen = new HashSet<>();

            for (int i = 0; i < total; i++) {
                GetResponse response = reader.basicGet(queue, false);

                if (response == null) {
                    throw new IllegalStateException(
                            "Queue unexpectedly empty at index " + i);
                }

                String body = new String(
                        response.getBody(), StandardCharsets.UTF_8);
                String[] parts = body.split("\\|", -1);

                if (parts.length != 2) {
                    throw new IllegalStateException(
                            "Invalid body: " + body);
                }

                String producer = parts[0];
                int sequence = Integer.parseInt(parts[1]);

                if (!producer.equals("A") && !producer.equals("B")) {
                    throw new IllegalStateException(
                            "Unknown producer: " + producer);
                }

                if (sequence < 1 || sequence > PER_PRODUCER) {
                    throw new IllegalStateException(
                            "Out-of-range sequence: " + body);
                }

                if (!body.equals(response.getProps().getMessageId())) {
                    throw new IllegalStateException(
                            "MessageId mismatch: " + body);
                }

                if (!idsSeen.add(body)) {
                    throw new IllegalStateException(
                            "Unexpected duplicate: " + body);
                }

                int previous = lastSequence.getOrDefault(producer, 0);
                if (sequence != previous + 1) {
                    throw new IllegalStateException(
                            "Broken per-producer sequence: "
                                    + producer + " previous=" + previous
                                    + " current=" + sequence);
                }

                lastSequence.put(producer, sequence);
                perProducerCount.merge(producer, 1, Integer::sum);
                observedOrder.add(body);

                // Single reader channel, manual ACK từng message.
                reader.basicAck(
                        response.getEnvelope().getDeliveryTag(), false);
            }

            if (perProducerCount.getOrDefault("A", 0) != PER_PRODUCER
                    || perProducerCount.getOrDefault("B", 0)
                            != PER_PRODUCER) {
                throw new IllegalStateException(
                        "Missing messages for A or B");
            }

            // RPC phía reader đảm bảo broker đã nhận ACK frames trước.
            int finalReady = reader.queueDeclarePassive(queue)
                    .getMessageCount();
            if (finalReady != 0) {
                throw new IllegalStateException(
                        "Expected empty Ready queue after reading");
            }

            System.out.println("Queue: " + queue);
            System.out.println("Observed order: " + observedOrder);
            System.out.println(
                    "PASS: A1..A20 and B1..B20 each stay ordered.");
            System.out.println(
                    "No assertion about a global A/B interleaving.");

            // Queue durable tồn tại sau chương trình.
            // Chỉ xóa queue có đúng tên vừa in ra sau khi ghi kết quả.
        }
    }

    private static void publishSeries(
            Channel channel,
            String queue,
            String producer,
            CountDownLatch ready,
            CountDownLatch start) throws Exception {

        ready.countDown();
        if (!start.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Start signal timed out: " + producer);
        }

        for (int seq = 1; seq <= PER_PRODUCER; seq++) {
            String id = producer + "|" + seq;

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(id)
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .build();

            channel.basicPublish(
                    "", queue, properties,
                    id.getBytes(StandardCharsets.UTF_8));

            // Tạo khoảng dừng nhỏ để tăng cơ hội interleaving
            // trên lab. KHÔNG bảo đảm có interleaving.
            if (seq % 4 == 0) {
                Thread.sleep(1);
            }
        }

        channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
        // Không có consumer trước khi cả hai publishers xong.
    }
}
```

### 8.4. Vì sao code không dùng một channel chung?

Mỗi task publisher sở hữu một `Channel`:

```text
Thread A → channel producerA
Thread B → channel producerB
Main     → admin channel, reader channel
```

Không có hai publisher threads cùng gọi `basicPublish` trên một channel. Nhờ vậy lab kiểm chứng **cross-channel interleaving đúng nghĩa**, không tạo một race nguy hiểm trong AMQP frame encoding.

### 8.5. Kết quả minh họa

```text
Observed order: [
  A|1, B|1, A|2, B|2, B|3,
  A|3, A|4, B|4, A|5, ...,
  B|20, A|20
]
PASS: A1..A20 and B1..B20 each stay ordered.
No assertion about a global A/B interleaving.
```

Đây là **một chuỗi minh họa**, không phải output đã chạy hay chuỗi bắt buộc. Kết quả thật có thể là toàn bộ A trước B, toàn bộ B trước A hoặc xen kẽ nhiều lần.

**Điều cần quan sát:** lọc output cho các giá trị bắt đầu bằng `A|` → luôn `1..20`; lọc cho `B|` → luôn `1..20` trong điều kiện của bài lab.

### 8.6. Đọc đúng phạm vi của test

Lab **chỉ** kiểm chứng:

- Queue mới, không có priority, TTL, requeue hoặc consumer cạnh tranh.
- Mỗi publisher gửi tuần tự trên channel riêng.
- Mọi publish được broker ACK trước khi reader bắt đầu.
- Reader gọi `basicGet` tuần tự từ một channel để lấy **snapshot thứ tự enqueue**.

Lab **không** chứng minh thứ tự hoàn tất khi có nhiều consumers, không chứng minh failover cluster, cũng không bảo đảm chính xác một loại interleaving.

RabbitMQ docs về strict ordering khuyên ưu tiên **push consumer** thay vì dựa vào `basic.get` trong kiến trúc ordering production. Ở đây `basicGet` chỉ là **dụng cụ quan sát một queue đứng yên** sau khi publishers kết thúc, không phải mô hình consumer production.

### 8.7. Các điều cần kiểm tra nếu bài lab FAIL

- Có consumer khác đọc queue trong lúc test không?
- Có policy message priority, TTL, overflow hoặc dead-letter/requeue tác động không?
- Queue có đúng kiểu không, queue name có mới hoàn toàn không?
- Một producer có vô ý gửi `A|3` trước `A|2` trên **chính channel đó** không?
- Code có retry một seq bằng một publish mới khiến duplicate xuất hiện không?
- Có người mở Management UI **Get messages** với ACK/requeue và làm thay đổi queue không?
- Một publisher bị lỗi mà vẫn đi tiếp tới bước đọc không?
- Có đếm đúng **messageId** và body cùng một schema không?

Không vội kết luận “RabbitMQ làm sai FIFO” khi chưa loại trừ cách test thay đổi hàng đợi.

## 9. Thí nghiệm mở rộng: ba producer và nhiều queue

Thay `PER_PRODUCER` thành 10, thêm producer C trên channel thứ ba và dùng cùng một fanout exchange vào Q1, Q2 (đặt queue riêng cho mỗi run).

Oracle:

```text
Per queue:
  count(A)=10, observed A-sequence=[1..10]
  count(B)=10, observed B-sequence=[1..10]
  count(C)=10, observed C-sequence=[1..10]

Không assert:
  Q1 interleaving == Q2 interleaving
  A1 phải trước B1
  timestamp(A2) < timestamp(C1) => A2 enqueue trước C1
```

Ở đây cần tách hai khái niệm:

1. **Fanout** tạo một queued copy của một publish cho mỗi queue đích.
2. **Nhiều producers** tạo nhiều publish attempts độc lập có thể xen kẽ.

Không nhầm nhiều bản copy theo subscription với duplicate logical event do publisher retry.

## 10. Spring AMQP: vì sao RabbitTemplate không tự giữ global order?

`RabbitTemplate` có thể dùng chung trong ứng dụng đa luồng, nhưng nó thường lấy AMQP channels từ `CachingConnectionFactory`. Những thread gọi `convertAndSend` gần nhau có thể được cấp **những channels khác nhau**.

Tài liệu [Spring AMQP — AmqpTemplate, Strict Message Ordering in a Multi-Threaded Environment](https://docs.spring.io/spring-amqp/reference/amqp/template.html) chỉ rõ: khi thread 1 và thread 2 cùng publish, không thể giả định cùng channel được dùng, vì thế không được coi thứ tự messages đến queue luôn khớp một thứ tự nghiệp vụ mong muốn.

### 10.1. Một template, nhiều threads

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class TwoThreadPublisherExample {
    private final RabbitTemplate template;

    public TwoThreadPublisherExample(RabbitTemplate template) {
        this.template = template;
    }

    public void sendConcurrently() {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            pool.submit(() ->
                    template.convertAndSend(
                            "orders.events", "order.created", "A1"));
            pool.submit(() ->
                    template.convertAndSend(
                            "orders.events", "order.created", "B1"));
        } finally {
            pool.shutdown();
        }

        // Ví dụ giải thích cơ chế; không chờ futures và không
        // chứng minh thứ tự/success trong method này.
    }
}
```

Không vì `A1` nằm trước `B1` trong source code mà kết luận broker enqueue A1 trước B1; hai tasks được executor schedule độc lập.

### 10.2. Scoped operations không tự serialize nhiều callers

`RabbitTemplate.invoke(...)` tạo scope sử dụng cùng dedicated channel cho các thao tác bên trong **một thread gọi**:

```java
template.invoke(ops -> {
    ops.convertAndSend("", "orders.work", "A1");
    ops.convertAndSend("", "orders.work", "A2");
    return null;
});
```

Hai publish trong **một scope/thread** có thứ tự theo channel. Nhưng nếu hai threads **mỗi thread có một `invoke` riêng**, không suy chúng dùng cùng channel hoặc có global order.

### 10.3. Bounded channel cache size 1 và checkout timeout

Spring docs đề cập cấu hình một **bounded channel cache có kích thước 1**, kèm `channelCheckoutTimeout`, để serialize các publish qua một publishing channel khi cần. Tuy nhiên:

- Điều này điều phối **checkout/channel usage**, không tự cấp domain version.
- Hai callers vẫn có thể lấy channel theo thứ tự schedule khác thứ tự nghiệp vụ.
- Nếu còn consumers hoặc workflow khác dùng cùng connection factory, nên dùng **publisher connection factory riêng** để tránh tranh chấp.
- Một channel đơn có thể làm giảm throughput hoặc tạo bottleneck; phải đo thực tế.
- Không thiết kế hệ thống strict aggregate order chỉ bằng một cache setting mà bỏ qua source-of-truth order.

### 10.4. Tách outbox relay và channel ownership

Một pattern phù hợp hơn khi thật sự cần thứ tự theo orderId:

```mermaid
flowchart LR
    API["Order services"] --> DB[("Business DB + Outbox<br/>aggregateVersion")]
    DB --> S["Ordered relay / sharder"]
    S --> SH1["Shard 1<br/>single publisher owner"]
    S --> SH2["Shard 2<br/>single publisher owner"]
    SH1 --> C1["Channel C1"]
    SH2 --> C2["Channel C2"]
    C1 --> Q1[("Queue shard.1")]
    C2 --> Q2[("Queue shard.2")]
    Q1 --> W1["Single Active Consumer"]
    Q2 --> W2["Single Active Consumer"]
```

Nếu cùng `orderId` luôn vào một shard và relay phát version **theo thứ tự** của aggregate, mỗi shard có thể xử lý tuần tự còn các shard khác xử lý song song.

**Cần lưu ý:** một outbox table có nhiều relay instances và `SELECT ... FOR UPDATE SKIP LOCKED` nếu không kiểm soát theo aggregate có thể lấy **v2 trước v1** (ví dụ v1 đang bị lock bởi worker khác). “Outbox đảm bảo không mất” **không tự đảm bảo thứ tự**. Phải thiết kế cách claim/partition theo khóa, gap handling và retry.

## 11. Cách tạo thứ tự nghiệp vụ đáng tin

Thứ tự nghiệp vụ nên được định nghĩa bằng **aggregateId + aggregateVersion**.

Ví dụ payload:

```json
{
  "eventId": "01J-EXAMPLE-E102",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 2,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-28T08:30:00Z",
  "producerId": "payment-service",
  "schemaVersion": 1
}
```

`occurredAt` hữu ích cho audit/tracing, nhưng **không** thay thế `aggregateVersion` để quyết định thứ tự. `eventId` dùng idempotency; `aggregateVersion` dùng logic ordering.

### 11.1. Cấp phát version trong DB transaction

Khái niệm:

```sql
BEGIN;

UPDATE orders
SET version = version + 1,
    state = 'PAID'
WHERE order_id = 'O-1001'
  AND version = 1;

-- Kiểm tra số hàng update = 1.
-- Phiên bản mới của aggregate là 2.
-- Ghi outbox event cùng transaction.

INSERT INTO outbox_events (
    event_id, aggregate_id, aggregate_version,
    event_type, payload, status
) VALUES (
    'E-102', 'O-1001', 2,
    'OrderPaid', '{"orderId":"O-1001"}', 'NEW'
);

COMMIT;
```

Trong production cần đảm bảo unique constraint `(aggregate_id, aggregate_version)` và kiểm tra update row count. Nếu không update được do version mismatch, xử lý optimistic concurrency; **không tự publish event v2** khi DB update thực tế không commit.

### 11.2. Consumer kiểm tra version

Consumer có thể áp state machine:

```text
Current committed version of Order O-1001 = 1

Incoming v2:
  v2 == current + 1 → xử lý, commit version=2, ACK

Incoming v1:
  v1 <= current → duplicate/stale, ACK sau kiểm tra

Incoming v4:
  v4 > current + 1 → GAP
  KHÔNG áp ngay v4; cần chờ/retry/quarantine/resync có giới hạn
```

GAP không tự hết nếu v2/v3 **chưa từng được publish** hoặc nằm ở một shard khác. Cần gap timeout, alert, bounded retention và quy trình điều tra/replay; không để một poison event chặn mọi event trong queue mãi mãi.

### 11.3. Idempotency vẫn cần song song với version

Một event đã xử lý có thể được giao lại khi ACK mất. Version check giúp bỏ qua event cũ nhưng không phải luôn đủ cho **các side effect bên ngoài** (email, payment API).

Dùng khóa `(consumerName,eventId)` và transaction DB theo phạm vi subscription; với API bên ngoài, truyền idempotency key hoặc dùng outbox cho lệnh tiếp theo.

### 11.4. Không áp global ordering khi chỉ cần ordering theo key

Giữ một global sequence cho toàn hệ thống thường tạo bottleneck và coupling lớn. Nhiều nghiệp vụ chỉ cần:

- Tất cả event của cùng `orderId` theo version.
- Tất cả transaction của cùng `accountId` theo sequence.
- Event của các orders khác nhau có thể xen kẽ và xử lý song song.

Thiết kế **partition-by-key** cho phép vừa giữ thứ tự cục bộ vừa tăng throughput.

## 12. Partition-by-key: bảo toàn thứ tự mà vẫn mở rộng

### 12.1. Routing ổn định theo khóa

Có thể chọn:

```text
shardIndex = stableHash(aggregateId) mod N

orderId=O-1001 → shard.2
orderId=O-1002 → shard.0
orderId=O-1003 → shard.2
```

Sau đó bind direct exchange:

```text
orders.sharded exchange (direct)
  routingKey=shard.0 → orders.shard.0
  routingKey=shard.1 → orders.shard.1
  routingKey=shard.2 → orders.shard.2
```

Publisher chọn đúng routing key theo cùng một thuật toán ổn định. Bên trong mỗi shard, sử dụng một publisher/ordered relay và consumer processing tuần tự hoặc SAC theo requirement.

Trong RabbitMQ 4.4, **`x-modulus-hash` là exchange type tích hợp sẵn**: broker hash routing key và chọn một trong các queue đã bind, với mapping ổn định khi topology bindings không thay đổi. Nó **khác** với *Consistent Hash Exchange* cần bật plugin riêng. `x-modulus-hash` sẽ phân bố lại nhiều khóa khi số shard thay đổi; vì vậy migration vẫn cần kiểm soát. Nếu tự hash ở application, phải dùng thuật toán/mapping ổn định và kiểm thử cùng-key routing. Xem [RabbitMQ — Modulus Hash Exchange](https://www.rabbitmq.com/docs/modulus-hash-exchange).

### 12.2. Đổi số shards là một migration

Nếu đổi `N=3` sang `N=5`, cùng aggregateId có thể được hash sang shard khác. Message cũ còn ở shard 2 có thể được xử lý **sau** message mới ở shard 4, làm phá thứ tự cục bộ.

Cần kế hoạch:

- Freeze/drain hoặc đánh dấu phiên bản routing theo aggregate.
- Không publish message mới tới shard mới trước khi bảo đảm old shard hoàn tất phần trước.
- Duy trì version checks tại consumer.
- Quan sát pending/gap theo aggregate.
- Rollback có kiểm soát, tránh một aggregate được xử lý ở hai nơi đồng thời.

### 12.3. Single Active Consumer giúp gì?

Queue có argument `x-single-active-consumer=true` cho phép nhiều consumer đăng ký nhưng chỉ một consumer active tại một thời điểm. Khi active consumer mất, broker chọn standby phù hợp để tiếp tục.

```java
Map<String, Object> args = new HashMap<>();
args.put("x-single-active-consumer", true);

channel.queueDeclare(
        "orders.shard.0", true, false, false, args);
```

**SAC chỉ điều khiển active consumer, không sắp lại publish của nhiều channel**. Nếu broker enqueue v3 trước v2 thì SAC vẫn không thể biết v2 là event nghiệp vụ cần đi trước nếu không có version logic.

Để giảm các nguồn reorder khác:

- Handler của active consumer xử lý tuần tự; không fan-out tasks bất đồng bộ tùy tiện.
- Cân nhắc `prefetch=1` khi cần đơn giản hóa thứ tự hoàn tất.
- Kiểm soát requeue, dead-letter, retry và gap.
- Khi failover, delivery Unacked có thể được giao lại; idempotency vẫn bắt buộc.

## 13. Thứ tự enqueue, delivery và commit là ba lớp riêng

### 13.1. Enqueue FIFO không có nghĩa hai consumer hoàn tất FIFO

```mermaid
sequenceDiagram
    participant Q as Queue FIFO
    participant A as Consumer A
    participant B as Consumer B
    participant DB as DB

    Q->>A: Deliver M1
    Q->>B: Deliver M2
    B->>DB: Commit M2 (50 ms)
    DB-->>B: OK
    B-->>Q: ACK M2
    A->>DB: Commit M1 (2 s)
    DB-->>A: OK
    A-->>Q: ACK M1
```

Broker có thể dequeue M1 trước M2, nhưng DB commit M2 trước M1. Nếu cần global sequential business effect, nhiều competing consumers trên cùng queue thường **không** phù hợp.

### 13.2. Prefetch và internal buffering

`prefetch=10` nghĩa là broker có thể giao trước mười delivery chưa ACK cho consumer. Nó **không** tạo mười business worker threads; cũng không đảm bảo M1 commit trước M2 nếu handler đẩy chúng sang executor song song.

Đừng nhầm:

```text
Queue Ready order   = M1, M2, M3...
Consumer Unacked    = [M1,M2,M3]
Executor completion = M3, M1, M2
```

### 13.3. Requeue/redelivery có thể làm đổi thứ tự quan sát

Khi consumer `basicNack(..., requeue=true)`, `basicReject(..., requeue=true)` hoặc channel đóng với các deliveries Unacked, RabbitMQ có thể redeliver. Thứ tự mà **một consumer cụ thể quan sát** có thể khác thứ tự publish ban đầu.

RabbitMQ cố duy trì thứ tự trong queue ở phạm vi semantics của mình, nhưng với nhiều consumer, timing ACK/requeue và các lần giao lại làm thứ tự xử lý quan sát được không còn là strict FIFO.

**Không cố giải thích reorder bằng cách cho rằng requeue luôn đưa message về cuối queue hoặc đầu queue**. Vị trí có thể phụ thuộc queue type, version, tình huống và các delivery xen kẽ; tham khảo đúng [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues).

### 13.4. Retry publish tạo lần gửi mới

Nếu publish v1 không nhận confirm, producer retry v1 sau khi đã publish v2 trên một channel khác:

```text
Attempt 1: publish v1 → broker lưu nhưng ACK mất
Attempt 2: publish v2 → broker ACK
Attempt 3: retry v1 → broker ACK

Queue có thể chứa v1, v2, v1 (duplicate logical event)
```

Một RabbitMQ queue FIFO không tự deduplicate theo `eventId`. Consumer phải xử lý idempotency/version.

## 14. Priority là một nguyên nhân reorder khác

Chương có tên **Thứ tự và ưu tiên**, nên cần tách “interleaving do multi-channel” khỏi “reordering có chủ ý do ưu tiên”.

### 14.1. Message priority queue

Classic queue có thể được khai báo với `x-max-priority`, và message có property `priority`. Khi có message chờ trong priority queue, message priority cao có thể được delivery trước message priority thấp, phá FIFO tuyệt đối.

Ví dụ khái niệm:

```text
Publish order:
  Low(A1, priority=1)
  Low(A2, priority=1)
  High(B1, priority=9)

Nếu chúng đang chờ trong queue priority:
  Delivery có thể ưu tiên High(B1) trước Low(A1), Low(A2).
```

**Không dùng priority queue để yêu cầu strict publish-order processing.** Ngoài ra priority queue có overhead và support theo queue type/version; kiểm tra chính xác RabbitMQ version và loại queue trước khi cấu hình.

### 14.2. Consumer priority

Consumer priority qua argument `x-priority` ảnh hưởng **consumer nào được broker ưu tiên giao** khi có credit, chứ không sắp toàn bộ message theo timestamp. Nó cũng có thể khiến các consumers nhìn thấy tỷ lệ delivery khác nhau, và các handlers kết thúc khác thứ tự.

### 14.3. Quorum queues và priority

**Từ RabbitMQ 4.3**, quorum queues hỗ trợ **32 mức message priority (0–31)** theo cơ chế strict priority, không cần khai báo `x-max-priority` (tham số đó dành cho classic queues và bị bỏ qua ở quorum queue). Message không có thuộc tính priority được tính là mức **4** trên quorum queue, khác mặc định **0** của classic queue; các phiên bản quorum cũ hơn có mô hình phân phối mức ưu tiên khác. Khi bài học tập trung cross-channel interleaving, hãy dùng **classic queue không khai báo `x-max-priority`** và không đặt priority cho messages để tránh trộn các nguồn reorder. Xem [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority).

### 14.4. Bảng nguồn thay đổi thứ tự

| Nguồn thay đổi | Tầng tác động | Có phải broker “sai FIFO” không? |
|---|---|---|
| Nhiều producer channels | Enqueue interleaving | **Không**, chỉ có bảo đảm per-channel |
| Producer thread scheduling | Thứ tự gửi thực tế | Không, ứng dụng chưa định nghĩa global order |
| Message priority | Thứ tự delivery có ưu tiên | Không, là chính sách có chủ đích |
| Nhiều competing consumers | Thứ tự xử lý hoàn tất | Không, consumers chạy song song |
| Requeue/redelivery | Thứ tự quan sát delivery | Không, có attempt mới/timing khác |
| Publisher retry | Thêm queued copy của logical event | Không, producer gửi thêm lần |
| Async handler executor | Business commit order | Không, ứng dụng xử lý song song |
| Shard mapping thay đổi | Thứ tự theo aggregate | **Lỗi thiết kế migration** nếu không kiểm soát |
| Outbox relay nhiều workers | Order publish giữa versions | **Lỗi phối hợp** nếu claim ngược sequence |

## 15. Publisher confirms: tin cậy gửi không đồng nghĩa giữ thứ tự nghiệp vụ

Publisher confirms giải quyết câu hỏi: **broker đã nhận trách nhiệm xử lý lần publish chưa?**

```java
channel.confirmSelect();

long seq1 = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, properties1, body1);

long seq2 = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, properties2, body2);
```

Trên channel đó, `seq1 < seq2` nếu hai publish được thực hiện tuần tự. Nhưng:

- Confirm callbacks có thể được gửi bất đồng bộ và **không nên dựa vào thứ tự arrival**.
- Broker có thể ACK nhiều sequence cùng lúc bằng `multiple=true`.
- Sequence chỉ có phạm vi channel; số từ channel khác không dùng để so sánh.
- Confirm ACK không chứng minh consumer đã xử lý.
- Với `mandatory=true`, một message unroutable có thể được `basic.return` rồi vẫn nhận confirm ACK.
- Một confirm timeout có outcome UNKNOWN; retry có thể tạo duplicate và thay đổi chuỗi quan sát.

### 15.1. Muốn recover mà giữ business ordering?

Nếu relay phát `v1` rồi mất confirm, **không vội gửi v2** cho cùng aggregate khi chính sách yêu cầu giữ thứ tự publish nghiêm ngặt. Có thể:

1. Giữ `v1` ở trạng thái PENDING/UNKNOWN.
2. Retry có kiểm soát với **cùng eventId**.
3. Đánh dấu v1 theo kết quả confirm và routing policy phù hợp.
4. Sau đó phát v2.
5. Consumer vẫn kiểm tra version/idempotency vì v1 có thể đã được broker ghi trước lần retry.

**Trade-off:** một event v1 chậm/hỏng có thể chặn các version sau của cùng aggregate. Vì vậy cần backoff, timeout, triage và khả năng phục hồi theo key; không để một key lỗi chặn **toàn bộ hệ thống** nếu có thể partition.

## 16. Test oracle: điều gì phải assert và điều gì không?

### 16.1. Ma trận kiểm chứng thứ tự

| ID | Tình huống | Assert phù hợp | Không assert |
|---|---|---|---|
| **O-01** | Một producer, một channel, không retry/priority | Observed A sequence tăng dần | Timestamp broker bằng timestamp client |
| **O-02** | Hai producer, mỗi producer một channel | A tăng dần và B tăng dần | Global A/B interleaving cố định |
| **O-03** | Một producer dùng hai channels | EventId có đủ, route đúng; consumer kiểm version | A1 phải trước A2 nếu không coordination |
| **O-04** | Hai connections/pods | Per-channel subsequence giữ thứ tự | Pod gửi trước theo log thì enqueue trước |
| **O-05** | Fanout nhiều queues | Mỗi queue giữ thứ tự trong từng channel | Các queue có cùng global interleaving |
| **O-06** | Hai competing consumers | EventId không mất; side effect idempotent | Business commit FIFO toàn cục |
| **O-07** | NACK/requeue/redelivery | Số attempts, eventual processing, idempotency | Delivery order không đổi |
| **O-08** | Message priority | Priority policy hoạt động | FIFO tuyệt đối không phụ thuộc priority |
| **O-09** | Confirm ACK/NACK callbacks | Match publish sequence theo channel và `multiple` | Confirm callbacks luôn đến đúng publish order |
| **O-10** | Cùng aggregateId, version v1..vn | Business effect theo version và không skip/gap | Producer clock là thứ tự |
| **O-11** | Shard remapping/migration | Một aggregate không bị xử lý đồng thời ngược version | Hash mới mặc định tương thích hash cũ |
| **O-12** | Publisher reconnect + retry | EventId ổn định và idempotency | Không có duplicate queued copies |

### 16.2. Oracle tự động cho lab Java

```text
Input:
  A emits 1..20 on channel A
  B emits 1..20 on channel B

Assert:
  totalCount = 40
  distinctIds = 40
  observed.filter(producer == A).sequence == [1..20]
  observed.filter(producer == B).sequence == [1..20]

Do NOT assert:
  observed[0] == A|1
  observed == [A|1,B|1,A|2,B|2,...]
  A/B switching count is a fixed number
```

Số lần xen kẽ là đặc tính **không quyết định** của lịch thực thi và broker. Một lần chạy không có xen kẽ cũng **không chứng minh** RabbitMQ không hỗ trợ concurrent routing.

### 16.3. Để test thứ tự business, dùng snapshot DB

```text
eventId        aggregateId  version  finalAction
E1             O-1001       1        CREATED
E2             O-1001       2        PAID
E3             O-1001       3        CANCELLED

Expected state transition trace:
  0 → 1 → 2 → 3

Invalid transition:
  0 → 3 → 1 → 2

Duplicate version/eventId:
  no second business effect
```

Test này phải kiểm tra **state transition records**, không chỉ “message queue nhận theo thứ tự”. Nếu handler dùng batch/async, business commit order mới là điều quan trọng.

## 17. Observability khi message đến sai thứ tự mong đợi

Một dashboard đáng tin nên phân tách:

| Thông tin | Ví dụ | Ý nghĩa |
|---|---|---|
| `eventId` | E-102 | Logical event, chống trùng |
| `aggregateId` | O-1001 | Domain key để giữ ordering |
| `aggregateVersion` | 2 | Thứ tự nghiệp vụ |
| `producerId` | payment-service-2 | Nguồn publish |
| `producerLocalSeq` | 1024 | Thứ tự trong một producer instance, không global |
| `channelIdentity/generation` | app-A/ch-3/g5 | Phạm vi publisher confirms/trace |
| `publishAttemptId` | P-998 | Phân biệt retry |
| `publishConfirmOutcome` | ACK/NACK/UNKNOWN | Sự kiện đã được broker xác nhận? |
| `routingKey` | shard.2 | Kiểm chứng partition mapping |
| `queueName` | orders.shard.2 | Destination thực |
| `deliveryRedelivered` | true/false | Đây có phải delivery lại? |
| `consumerName` | order-projector | Subscription xử lý |
| `appliedVersion` | 2 | DB đã commit phiên bản nào |
| `sequenceGapCount` | 1 | Đang thiếu phiên bản trước? |

### 17.1. Metrics đề xuất

- `messages_published_total` theo producer (không theo eventId).
- `publisher_confirms_ack_total`, `publisher_confirms_nack_total`.
- `publisher_confirm_latency_seconds`.
- `publisher_returns_total` cho no-route.
- `consumer_redeliveries_total`.
- `business_sequence_gap_total`.
- `business_stale_event_ignored_total`.
- `idempotency_duplicate_suppressed_total`.
- `outbox_oldest_pending_age_seconds` theo shard/consumer.
- `queue_messages_ready` và `queue_messages_unacknowledged`.
- `consumer_processing_latency_seconds`.
- `shard_rebalance_events_total` khi có migration.

Đây là **tên metric gợi ý** để tự instrument; không khẳng định RabbitMQ exporter có sẵn đúng các tên đó.

**Không dùng eventId/orderId làm Prometheus labels** vì cardinality cao. Dùng logs/traces có correlation IDs, sampling và phân quyền phù hợp, tránh ghi payload nhạy cảm.

### 17.2. Khi nghi ngờ reorder, kiểm tra theo thứ tự

1. Event đã có business version rõ ràng chưa?
2. Có hai producers/channels gửi cùng aggregate không?
3. Có retry publish/confirm timeout tạo duplicate không?
4. Có message priority hoặc consumer priority không?
5. Có nhiều competing consumers hoặc async executor commit khác thứ tự không?
6. Có NACK/requeue, crash hay auto recovery không?
7. Có nhiều shards và vừa đổi hash mapping không?
8. Outbox relay có xử lý version thấp trước version cao không?
9. Có đọc đúng queue/vhost và consumer subscription không?
10. Oracle đang so sánh **enqueue order** hay **DB commit order**?

Việc “RabbitMQ reorder” chỉ nên được kết luận sau khi đã xác định **phạm vi bảo đảm thực sự** bị vi phạm.

## 18. Bài tập thực hành

### Bài A — Liệt kê interleaving hợp lệ

Producer A gửi A1,A2 và B gửi B1,B2 trên hai channel riêng. Trong các chuỗi sau, chuỗi nào phù hợp?

1. `A1,B1,A2,B2`.
2. `B1,B2,A1,A2`.
3. `A2,A1,B1,B2`.
4. `B1,A1,B2,A2`.
5. `B2,B1,A1,A2`.

**Đáp án:** (1), (2), (4) phù hợp với bảo đảm per-channel trong điều kiện lab. (3) đảo A2/A1 và (5) đảo B2/B1 nên không phù hợp nếu A/B publish tuần tự trên từng channel và không có retry/priority.

### Bài B — Cùng connection có chắc có một thứ tự?

Một JVM có một RabbitMQ connection nhưng ba producer threads sử dụng ba channels. Tại sao không được khẳng định chúng có một global publishing order theo thread start time?

**Gợi ý:** AMQP multiplex channels qua một TCP connection; mỗi channel có sequence riêng và các streams được interleave. Thứ tự gọi giữa threads không tạo một single-channel publishing order.

### Bài C — Tạo oracle cho Java lab

Chạy lab ở Mục 8 ba lần. Với mỗi lần:

1. Ghi 40 message IDs theo thứ tự reader quan sát.
2. Lọc A và B, xác minh từng subsequence là 1..20.
3. Đếm số lần chuyển A→B hoặc B→A.
4. Ghi thời gian chạy và machine/broker version.
5. Giải thích vì sao dù số lần xen kẽ thay đổi, tất cả các lần vẫn có thể PASS.

### Bài D — Test lỗi dùng chung channel

Một ứng dụng đưa một `Channel` cho 20 producer threads và publish đồng thời. Kể hai nhóm rủi ro:

1. RabbitMQ Java client framing/protocol.
2. Thứ tự message và publisher confirms correlation.

Đề xuất hai cách sửa: một channel mỗi thread hoặc một dispatcher sở hữu channel; giải thích vì sao cả hai cách chưa tự bảo đảm **business order** nếu không cấp domain version.

### Bài E — Publish confirm không phải timestamp

Hai channels có publish sequence 1 và cùng nhận publisher confirm ACK. Có thể kết luận message nào vào queue trước không? Vì sao callback confirm ACK ở channel B đến trước A không chứng minh B enqueue trước A?

### Bài F — Outbox sai thứ tự

Đơn hàng `O-42` có v1 và v2 ở outbox. Worker R1 claim v1 nhưng xử lý chậm, worker R2 claim v2 và publish sớm.

1. RabbitMQ có thể enqueue v2 trước v1 không?
2. Dùng một RabbitMQ queue FIFO có sửa lỗi này không?
3. Cần thiết kế claim/order theo aggregate thế nào?
4. Consumer xử lý gap v2 khi currentVersion=0 ra sao?
5. Nếu v1 không thể publish, hệ thống cần alert/triage gì?

### Bài G — Sharding và migration

Ban đầu hash route `orderId` vào ba queues, mỗi queue có một active consumer. Hệ thống tăng lên năm queues. Nêu failure mode khi v1 còn ở old shard mà v2 đã vào new shard. Đề xuất kế hoạch migration và version check.

### Bài H — Nhiều consumers và prefetch

Queue enqueue M1,M2,M3. Hai consumers A/B cùng queue, mỗi consumer prefetch=1; A xử lý M1 mất 3 giây, B xử lý M2 mất 50 ms.

1. Enqueue order có bị thay đổi không?
2. Commit order có thể là M2 trước M1 không?
3. Prefetch=1 có tạo global commit FIFO khi có hai consumers không?
4. Nếu yêu cầu strict sequential, có thể dùng SAC với handler tuần tự và những điều kiện bổ sung nào?

### Bài I — Message priority

Một queue có priority support nhận L1,L2,H1. Nếu H1 có priority cao hơn, delivery order có thể khác publish order ra sao? Điều này thuộc cơ chế **chủ đích** nào, khác gì với xen kẽ giữa nhiều producer channels?

### Bài J — Chọn kiến trúc

| Yêu cầu | Lựa chọn và điều kiện |
|---|---|
| Log/telemetry độc lập, không quan trọng thứ tự | Nhiều producer/channels, consumer idempotent nếu có retry |
| Cập nhật trạng thái cùng `orderId` phải tuần tự | Business version + outbox ordering + shard/SAC hoặc consumer version gate |
| Một topic cần nhiều services cùng nhận mọi event | Nhiều queues/bindings; mỗi subscription có ordering scope riêng |
| Cần replay và offset bất biến | Xem RabbitMQ Streams với offsets/partition strategy |
| Muốn ưu tiên message khẩn | Queue/consumer priority với hiểu biết về reorder |
| Muốn throughput lớn nhưng thứ tự cục bộ | Partition-by-key, ordered relay mỗi shard và consumers tuần tự theo shard |

## 19. Các câu hỏi thường gặp

### 19.1. Queue FIFO có nghĩa mọi producer vào đúng thứ tự thời gian không?

Không. FIFO là theo thứ tự queue đã enqueue message. Nhiều producer/channels có thể xen kẽ theo lúc broker route và enqueue.

### 19.2. Nếu hai producers cùng dùng một connection thì sao?

Chúng có thể dùng hai channels; khi đó không có global order. Connection chung không biến hai channels thành một chuỗi publish duy nhất.

### 19.3. Nếu cả hai threads dùng một channel có lock thì sao?

Lock tránh concurrent publish trên một channel nhưng thứ tự **giành lock** có thể không trùng business sequence. Cần một bộ điều phối bảo đảm order theo nguồn sự kiện.

### 19.4. Publisher confirm ACK đến trước nghĩa message enqueue trước?

Không nên suy như vậy. ACK/NACK được emit bất đồng bộ, có thể gộp hoặc đến khác thứ tự publish. Publish sequence còn **theo channel**.

### 19.5. Một consumer duy nhất có giải quyết multi-producer ordering không?

Nó giúp giảm reorder **sau khi dequeue**, nhưng **không sắp lại** các message đã được enqueue ngược business version từ nhiều channels.

### 19.6. SAC có đồng nghĩa exactly-once không?

Không. Khi active consumer chết, delivery Unacked có thể redeliver. SAC không bỏ yêu cầu idempotency, retry policy và version checks.

### 19.7. Đặt prefetch=1 có bảo đảm thứ tự toàn cục không?

Không nếu có nhiều consumers/channels hoặc nhiều producers. Nó chỉ giới hạn một delivery Unacked trên **mỗi consumer**, trong phạm vi cài đặt thích hợp.

### 19.8. Nếu dùng priority queue thì FIFO còn không?

Message priority có thể thay đổi thứ tự delivery. Không áp strict FIFO cho priority queue mà không xét chính sách ưu tiên.

### 19.9. Làm sao biết message bị reorder thật hay publisher retry?

Ghi riêng `eventId` (logical event), `publishAttemptId`, `aggregateVersion`, channel identity/generation, redelivered flag và DB applied version. Retry có thể tạo **thêm queued copy**, không chỉ đổi chỗ một message sẵn có.

### 19.10. Có nên chỉ dựa vào occurredAt để sắp xếp?

Không cho correctness cần exact order. Timestamps có skew, granularity và asynchronous delay; dùng version/sequence được cấp phát có kiểm soát.

### 19.11. Có nên tạo channel mới cho mỗi message để “tăng bảo đảm”?

Không. Mở channel tốn round trip và tài nguyên; mỗi channel mới lại có publish-sequence scope riêng. Giữ channel tương đối lâu dài, một owner/thread hoặc pool có serialization đúng.

### 19.12. Khi cần đọc lại theo offset thì RabbitMQ queue có phù hợp không?

Queue truyền thống tối ưu giao nhận công việc và ACK; RabbitMQ Streams là dạng append-only log có offsets phù hợp với replay và thứ tự log. Vẫn phải thiết kế partition/producer ordering nếu nhiều nguồn phát trên cùng business key; stream offset là **thứ tự append**, không tự bảo đảm business causal order.

## 20. Checklist triển khai

- [ ] Đã xác định cần thứ tự **enqueued, delivered hay business committed**.
- [ ] Có phạm vi ordering rõ: per channel, per queue, per aggregate hay toàn cục.
- [ ] Không suy global order khi có nhiều producer channels/connections.
- [ ] Không dùng timestamp/log order/basicPublish return làm ordering oracle.
- [ ] Một Java publisher channel có owner rõ, không chia sẻ publish đồng thời không kiểm soát.
- [ ] Nếu dùng shared channel với lock, vẫn có domain sequence coordinator.
- [ ] Publisher confirms được xử lý per-channel sequence và `multiple` đúng, không coi confirm order là publish order.
- [ ] `mandatory=true`/returns và topology được kiểm soát cho đúng queue đích.
- [ ] Message có `eventId` ổn định qua retry, `aggregateId` và `aggregateVersion` phù hợp.
- [ ] Version được cấp phát atomically với business transaction, không tự tạo local timestamp sequence.
- [ ] Outbox relay phát version đúng theo aggregate hoặc consumer có gap/version gate.
- [ ] Khi sharding, cùng aggregate luôn map vào shard ổn định trong một routing version.
- [ ] Thay số shards có migration, không làm old/new shards cùng xử lý một aggregate ngược version.
- [ ] Khi cần strict queue processing order, đã đánh giá SAC/one consumer với handler tuần tự.
- [ ] Không giả định SAC có thể sửa thứ tự business publish từ nhiều channels.
- [ ] Prefetch, concurrency, async processing và requeue được tính vào ordering guarantees.
- [ ] Message priority/consumer priority được kiểm tra riêng khi phân tích reorder.
- [ ] Consumer idempotent, xử lý stale/gap events và không ACK business commit chưa thành công.
- [ ] Có bounded retry, DLQ/triage; không hot requeue poison event mãi mãi.
- [ ] Metrics phân biệt publisher attempts, queue copies, deliveries và DB state transitions.
- [ ] Test interleaving chỉ assert **per-producer subsequences**, không cố định một global shuffle.
- [ ] Java lab có queue riêng, không consumer khác, không TTL/priority/overflow.
- [ ] Không làm thay đổi queue/volume production để thử thứ tự.
- [ ] Đã ghi rõ các failure models chưa được kiểm chứng: cluster failover, retry, sharding migration, external side effects.

## 21. Tổng kết và tài liệu tham khảo

**Sáu kết luận trọng tâm:**

1. **RabbitMQ bảo toàn thứ tự publish theo từng AMQP channel** khi enqueue vào queue đích trong điều kiện phù hợp. **Nhiều channel/connection có thể xen kẽ**; không có một thứ tự publish toàn cục tự động.
2. **Connection, channel, Java thread và logical producer không phải cùng một khái niệm.** Một JVM có thể có nhiều channels; một channel dùng chung để publish đồng thời là anti-pattern vì nguy cơ frame interleaving và publisher confirm hazards.
3. **Thứ tự enqueue khác delivery, business commit và publisher confirm order.** Multiple consumers, prefetch, priority, requeue/redelivery và retry publish có thể khiến kết quả quan sát khác thứ tự ban đầu.
4. **Business ordering cần được mô hình hóa rõ** bằng `aggregateId + aggregateVersion` hoặc tương đương, cấp phát trong transaction, relay theo key và version checks tại consumer.
5. **Sharding/SAC có thể giúp mở rộng mà giữ thứ tự cục bộ**, nhưng chúng không chữa được business events đã publish ngược thứ tự. Cần cân nhắc routing migration và idempotency.
6. **Test đúng phải chấp nhận nhiều interleavings hợp lệ**, nhưng kiểm tra chặt thứ tự riêng của từng luồng và business invariant. Không assert một shuffle cố định rồi coi RabbitMQ lỗi khi scheduling khác.

Tài liệu chính thức để tra cứu theo phiên bản:

1. [RabbitMQ — Queues, Message Ordering](https://www.rabbitmq.com/docs/queues): bảo đảm per-channel enqueue ordering, interleaving multi-channel, priority/requeue và cách bảo toàn order.
2. [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): AMQP 0.9.1 message ordering guarantees và những trường hợp redelivery.
3. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel thread safety, concurrent publish frame interleaving, consumer dispatch order và confirm correlation.
4. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): đồng thời nhiều publisher contexts, flow control và returns.
5. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm sequence/multiple, confirm ordering và consumer ACK.
6. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, prefetch, redelivery và Single Active Consumer.
7. [RabbitMQ — Priority Queues](https://www.rabbitmq.com/docs/priority): message priority và tác động đến FIFO.
8. [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only log, offset, replay và trade-offs.
9. [RabbitMQ — Modulus Hash Exchange](https://www.rabbitmq.com/docs/modulus-hash-exchange): exchange type `x-modulus-hash` tích hợp sẵn, stable routing theo key và thay đổi mapping khi số shards đổi; khác với Consistent Hash Exchange plugin.
10. [RabbitMQ Tutorial #7 — Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): xác nhận publish theo message/batch/async.
11. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): channel caching, `RabbitTemplate.invoke` và Strict Message Ordering in a Multi-Threaded Environment.
12. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): channel cache, publisher connection factory và resource management.

Khi phân biệt **thứ tự trong từng channel** với **xen kẽ giữa nhiều producers**, bạn có thể tận dụng RabbitMQ để mở rộng throughput mà không gán cho broker một bảo đảm toàn cục chưa từng tồn tại. Với các luồng có ràng buộc nghiệp vụ, hãy định nghĩa version ở nguồn, giữ thứ tự theo aggregate và để consumer kiểm chứng state — thay vì dựa vào timestamp, thứ tự callback hoặc niềm tin rằng một queue FIFO sẽ sắp xếp mọi producer giúp bạn.
