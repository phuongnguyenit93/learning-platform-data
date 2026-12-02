# Đường định tuyến trùng lặp và kiểm chứng số bản sao nhận được

**Chương:** Topology và định tuyến  
**Phạm vi:** RabbitMQ AMQP 0.9.1; exchange, queue, binding và exchange-to-exchange binding; thực hành bằng Java client hoặc Spring AMQP, kết hợp publisher confirm, consumer acknowledgement, retry, dead-letter, giới hạn tải và kiểm soát lỗi trùng lặp.

Một sự kiện `OrderCreated` đi qua RabbitMQ có thể khớp **hai binding trên cùng một queue**, đồng thời đi theo **hai nhánh exchange-to-exchange (E2E)** rồi hội tụ vào queue đó. Một câu hỏi rất thực tế là: *RabbitMQ sẽ đặt một hay nhiều bản sao của message vào queue?* Câu hỏi thứ hai, khó hơn: *nếu consumer in ra cùng một `eventId` hai lần, chắc chắn do hai binding trùng nhau không?*

Trong RabbitMQ AMQP 0.9.1, **một lần publish được định tuyến đến mỗi queue đích tối đa một lần**, ngay cả khi có nhiều binding hoặc đường E2E cùng khớp. Tuy nhiên, **mỗi queue đích khác nhau nhận một bản sao riêng** và **những lần publish khác nhau**—kể cả gửi lại cùng event—vẫn là những lần gửi riêng. Ngoài ra, consumer có thể nhận lại một delivery sau lỗi kết nối hoặc chưa ACK. Phân biệt được ba khái niệm này giúp tránh chẩn đoán nhầm khi hệ thống ghi nhận đơn hàng, gửi email hoặc cập nhật tồn kho nhiều lần.

> **Nguyên tắc xuyên suốt:** đếm theo **lần publish**, **queue đích**, **delivery** và **tác động nghiệp vụ** riêng biệt. “Một bản sao cho mỗi queue trong một lần định tuyến” không phải bảo đảm exactly-once ở tầng nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **một publisher publish nhiều lần**, **một publish đi đến nhiều queue**, **một queue có nhiều binding khớp** và **một delivery được giao lại**.
- Xác định tập queue đích thực tế của direct, topic, fanout exchange và đường exchange-to-exchange.
- Giải thích tại sao nhiều binding khớp **cùng một queue** không tạo nhiều bản sao từ một lần publish.
- Phân tích sơ đồ E2E dạng “hình thoi” (diamond) và trường hợp đường đi tạo chu trình.
- Kiểm chứng số bản sao bằng **messageId/eventId**, trạng thái Ready/Unacked, kiểm tra binding và consumer có kiểm soát.
- Triển khai bài lab Java AMQP 0.9.1 và topology tương đương trong Spring AMQP.
- Nhận diện xử lý lặp do **publisher retry**, **consumer redelivery**, **retry/DLX/replay** hoặc do **nhiều ứng dụng subscription khác nhau**.
- Thiết kế idempotency, publisher confirms, acknowledgements và quan sát đủ để phân biệt lỗi định tuyến với lỗi ứng dụng.

## 2. Định nghĩa: bản sao, đường đi và lần nhận là ba thứ khác nhau

Giả sử publisher phát sự kiện có `eventId=E-101` vào topic exchange. Hai queue nhận sự kiện đó: `inventory.work` và `audit.events`.

```mermaid
flowchart LR
    P["Publisher<br/>1 basic.publish<br/>eventId=E-101"] --> X{"Topic exchange"}
    X -->|"order.created"| A[("inventory.work<br/>1 bản sao")]
    X -->|"order.*"| B[("audit.events<br/>1 bản sao")]
    A --> C1["Inventory consumer"]
    B --> C2["Audit consumer"]
```

Tại thời điểm định tuyến thành công, **hai queue khác nhau** có thể mỗi queue nhận **một bản sao logic** của sự kiện. Tổng số queue copies là **2**, nhưng publisher chỉ gọi `basic.publish` **một lần**.

Ngược lại, nếu một queue có hai binding cùng khớp:

```text
Exchange: orders.events (topic)
Queue: audit.events

Binding 1: order.*
Binding 2: order.created

Publish với routing key: order.created
```

Cả hai binding khớp, nhưng `audit.events` **chỉ có một bản sao cho lần publish này**. RabbitMQ không đặt hai message vào cùng queue chỉ vì có hai binding phù hợp.

### 2.1. Từ vựng để đếm chính xác

| Khái niệm | Đơn vị đếm | Ví dụ | Có luôn bằng nhau không? |
|---|---|---|---|
| **Logical event** | `eventId` / nghiệp vụ | Một đơn hàng được tạo | Không. Một event có thể được publish lại |
| **Publish attempt** | Một lệnh `basic.publish` | Gửi `E-101` đến exchange | Không. Cùng event có thể có nhiều attempt |
| **Matched binding** | Một quy tắc routing khớp | `order.*` và `order.created` | Không. Nhiều binding có thể cùng trỏ một queue |
| **Distinct destination queue** | Tên queue cụ thể | `inventory.work`, `audit.events` | Đếm queue đích, không đếm đường đi |
| **Queued copy** | Một message của một lần publish được đặt vào queue | Một bản ở `audit.events` | Không nhất thiết bằng số matched bindings |
| **Delivery** | Một lần broker giao cho consumer | `basic.deliver` / `basic.get-ok` | Một queued copy có thể được giao lại |
| **Business side effect** | Lần ghi DB/gửi email/trừ tiền | Một dòng xử lý đơn hàng | Ứng dụng phải chống trùng để đúng một lần theo yêu cầu |

**Bản chất:** nhiều đường đến cùng một queue không nhân số bản sao của **một lần publish**; nhưng gửi cùng event hai lần có thể tạo hai message riêng, và redelivery có thể khiến **một message** được consumer nhìn thấy nhiều lần.

### 2.2. Quy tắc định tuyến RabbitMQ

Với một lần publish thành công, RabbitMQ xác định **tập queue đích phân biệt** theo topology và routing key. Một queue có thể được tìm thấy qua nhiều đường, nhưng trong một lần định tuyến sẽ chỉ nhận một copy.

Đây là quy tắc được xác nhận trong [RabbitMQ — Exchange-to-Exchange Bindings](https://www.rabbitmq.com/docs/e2e) và [AMQP 0.9.1 Compatibility and Conformance](https://www.rabbitmq.com/docs/specification).

**Không suy ngược:** quy tắc trên **không nói** rằng RabbitMQ tự deduplicate theo `messageId` hoặc body. RabbitMQ không mặc định coi hai lần publish có cùng `messageId` là một sự kiện duy nhất.

## 3. Trường hợp 1 — Nhiều binding khớp trên cùng một queue

Sử dụng topic exchange `lab.routing.events` và queue `lab.routing.audit`.

```mermaid
flowchart LR
    P["Publish 1 message<br/>order.created"] --> X{"Topic exchange<br/>lab.routing.events"}
    X -->|"binding: order.*"| Q[("lab.routing.audit")]
    X -->|"binding: order.created"| Q
```

Topic exchange hỗ trợ wildcard:

- `*` khớp **đúng một** phân đoạn routing key.
- `#` khớp **không hoặc nhiều** phân đoạn.
- Các phân đoạn được phân tách bằng dấu chấm `.`.

Với routing key `order.created`:

| Binding đến cùng queue audit | Có khớp? | Số copy bổ sung |
|---|---|---:|
| `order.*` | Có | Queue audit nhận **tổng cộng 1**, không cộng riêng 1 |
| `order.created` | Có | Không thêm copy thứ hai |
| `order.#` (nếu khai báo thêm) | Có | Vẫn không thêm copy thứ ba |

Kết quả: **1 message trong `lab.routing.audit`** cho một lần publish `order.created`, khi queue rỗng trước đó, không có consumer và không có publish khác.

Điểm quan trọng là RabbitMQ thực hiện routing theo **đích queue**, không thực hiện “mỗi binding khớp = enqueue một lần”.

### 3.1. Bind lại đúng cùng binding có gây trùng không?

Nếu một chương trình khai báo lại cùng binding với cùng exchange, queue, routing key và arguments, RabbitMQ không coi đó là một yêu cầu gửi thêm message hay một “subscription lần hai” để queue nhận hai copy. Bind operation tạo/đảm bảo quan hệ định tuyến; **không tự publish message**.

Tuy nhiên, một ứng dụng có thể khởi động **hai consumer riêng** sau khi khai báo topology. Hai consumer không biến một queued copy thành hai copy; họ thường là **competing consumers** trên cùng một queue.

### 3.2. Khi một binding mới làm tăng số copy toàn hệ thống

Giả sử lúc đầu exchange chỉ có queue audit. Bạn thêm queue `lab.routing.email` và bind key `order.created`.

```mermaid
flowchart LR
    P["1 lần publish<br/>order.created"] --> X{"Topic exchange"}
    X -->|"order.* và order.created"| A[("audit<br/>1 copy")]
    X -->|"order.created"| B[("email<br/>1 copy")]
```

Bây giờ tổng số copy trên các queue **tăng từ 1 lên 2**, vì số **queue đích phân biệt tăng**. Điều này đúng với pattern publish-subscribe, khi mỗi dịch vụ cần bản riêng của một event.

Không nhầm “hai binding vào cùng queue” với “hai queue có binding cùng key”.

## 4. Trường hợp 2 — Nhiều queue cùng nhận một message

Với một direct exchange `orders.direct`, hai queue có thể bind cùng key `order.created`:

```text
orders.direct ── order.created ──> orders.inventory
             └─ order.created ──> orders.notification

Publish một lần, routingKey=order.created
  → orders.inventory:    1 copy
  → orders.notification: 1 copy
```

Đây là **broadcast có chọn lọc theo binding key**, không phải duplication bug. Các queue độc lập có thể có consumer, tuổi backlog, TTL, retry và DLQ khác nhau.

**Ví dụ nghiệp vụ:** sau khi đơn hàng được tạo, kho cần giữ hàng và dịch vụ thông báo cần gửi email. Cả hai nhận cùng event. Nếu mỗi consumer ACK thành công, điều đó biểu thị mỗi **subscription** đã xử lý message thuộc queue của mình; không phải một ứng dụng tự động “xử lý event hai lần”.

### 4.1. Fanout không có nghĩa một queue nhận nhiều copy

Fanout exchange bỏ qua routing key và định tuyến message tới các queue được bind. Nếu queue `audit` và queue `notification` cùng bind fanout, mỗi queue nhận một copy. Nếu topology có nhiều đường fanout/E2E về chính queue audit, RabbitMQ vẫn loại các đường trùng về queue đích cho **cùng lần publish**.

### 4.2. Hai consumer trên một queue không phải hai subscription độc lập

```mermaid
flowchart LR
    X{"orders.events"} --> Q[("orders.work<br/>1 copy")]
    Q --> C1["Consumer A"]
    Q --> C2["Consumer B"]
```

Thông thường một delivery được gửi đến **một consumer tại một thời điểm**; các consumer trên cùng queue cạnh tranh nhận công việc, nhằm tăng throughput. Nếu A bị ngắt trước ACK, message có thể được **redeliver** cho B. Điều đó không có nghĩa exchange tạo hai bản sao ban đầu.

Muốn **inventory và notification đều nhận event**, cần **hai queue riêng**. Muốn chia đều tác vụ của một workload, nhiều consumer trên **một queue** là phù hợp.

## 5. Trường hợp 3 — Các đường exchange-to-exchange hội tụ

RabbitMQ hỗ trợ binding **exchange → exchange** (E2E) trong AMQP 0.9.1. Đây là phần mở rộng routing của RabbitMQ, không phải publisher phát thêm message mới.

Xét topology:

- Exchange nguồn `lab.routing.primary` kiểu **topic**.
- Exchange nhánh `lab.routing.branch` kiểu **fanout**.
- Queue `lab.routing.audit` bind trực tiếp với primary **hai lần** và bind thêm với branch.
- Queue `lab.routing.fulfillment` bind trực tiếp primary.
- Queue `lab.routing.metrics` bind với branch.
- Primary bind tới branch theo key `order.created`.

```mermaid
flowchart LR
    P["Publisher<br/>1 lần publish<br/>order.created"] --> E{"Topic<br/>primary"}
    E -->|"order.*"| A[("audit")]
    E -->|"order.created"| A
    E -->|"order.created"| F[("fulfillment")]
    E -->|"E2E: order.created"| B{"Fanout<br/>branch"}
    B -->|"fanout"| A
    B -->|"fanout"| M[("metrics")]
```

**Cùng một queue `audit` được tìm thấy qua ba đường**: direct binding pattern `order.*`, direct binding `order.created` và một đường qua fanout branch. Trong lần publish duy nhất, queue audit **chỉ được thêm một message**.

Bảng kết quả:

| Routing key | Queue audit | Queue fulfillment | Queue metrics | Tổng copy vào các queue |
|---|---:|---:|---:|---:|
| `order.created` | 1 | 1 | 1 | **3** |
| `order.cancelled` | 1 (qua `order.*`) | 0 | 0 | **1** |
| `order.created.v2` | 0 | 0 | 0 | **0** |
| `other.created` | 0 | 0 | 0 | **0** |

Bảng giả định ba queue ban đầu rỗng, không có consumer, không có alternate exchange hoặc binding khác, và mỗi dòng tương ứng **một lần publish riêng**.

### 5.1. E2E là định tuyến, không phải publish lại

Một E2E binding cho phép message đi từ source exchange sang destination exchange. RabbitMQ xử lý chúng như phần của **một quá trình định tuyến tổng thể**. Theo [tài liệu RabbitMQ E2E](https://www.rabbitmq.com/docs/e2e), broker loại đường trùng và phát hiện chu trình khi định tuyến; mỗi queue đích nhận tối đa một copy của publish đó.

**Hệ quả vận hành:** metric *incoming publish* của exchange đích trong đường E2E có thể không tăng như khi có publisher publish trực tiếp vào exchange đích. Hãy kiểm tra **destination queue publish/deliver metrics** và binding graph, thay vì chỉ dùng ingress count của exchange trung gian để kết luận đã có/không có message.

### 5.2. Có thể tạo chu trình E2E không?

Về mặt topology, có thể có các đường nối exchange tạo vòng. RabbitMQ phát hiện và loại chu trình trong routing để tránh chuyển cùng message vô hạn. Tuy nhiên, **không nên cố ý xây chu trình**:

- Gây khó đọc và khó sửa topology.
- Làm tăng độ phức tạp đánh giá đường định tuyến.
- Che giấu các binding ngoài ý muốn khi triển khai.
- Dễ khiến người vận hành kết luận sai về nguồn message.

Bài lab này dùng **diamond có hội tụ**, không cần tạo chu trình để chứng minh deduplication theo queue.

## 6. Công thức đếm đúng: dựa trên tập queue đích

Với một lần publish `p`, ký hiệu:

- `B(p)`: các binding và E2E path khớp với message.
- `Q(p)`: **tập các queue đích phân biệt** đạt được qua các path đó.

Trong điều kiện mọi destination queue chấp nhận publish, không có thay đổi topology trong lúc thử và không có logic overflow/TTL can thiệp:

\[
\text{Số bản sao queue của publish }p = |Q(p)|
\]

**Không phải:**

\[
\text{Số bản sao queue} = \text{Số binding khớp}
\]

Ví dụ một message có năm đường đi khớp nhưng tất cả hội tụ vào hai queue khác nhau thì **số copy được đưa vào queue là 2**, không phải 5.

Đây là cách đếm **theo một publish**, không áp dụng trực tiếp để đếm số delivery hoặc số lần xử lý business khi có retry.

### 6.1. Không lấy tổng Ready làm bằng chứng duy nhất

Số `messages_ready` trong Management UI thay đổi khi:

- Consumer nhận message → Ready giảm, Unacked có thể tăng.
- Consumer ACK → Unacked giảm.
- Message hết TTL, bị purge, overflow hoặc dead-letter.
- Publisher gửi nhiều message liên tiếp.
- Message Unacked được requeue sau mất kết nối.
- Cùng queue đã có message từ lần thử trước.

Vì vậy, nếu muốn **chứng minh 1 publish → 1 copy/queue**, hãy:

1. Dùng queue **mới, tên riêng cho lần thử** hoặc xác minh queue rỗng.
2. **Không chạy consumer** trong giai đoạn đếm Ready.
3. Dùng **một channel publisher** gửi **một message có `messageId` duy nhất**.
4. Chờ publisher confirm và kiểm tra mandatory return nếu cần.
5. Đọc Ready từng queue, rồi **đọc nội dung và `messageId`** để kiểm chứng.
6. Ghi rõ topology và số binding thực tế, không đoán theo sơ đồ đã định thiết kế.

## 7. Bài lab Java: tạo diamond topology và kiểm chứng đúng số copy

Bài thực hành này dùng **RabbitMQ Java client AMQP 0.9.1**. Chương trình tạo exchange/queue với suffix ngẫu nhiên cho **mỗi lần chạy**, không đụng dữ liệu queue cũ. Nó publish hai event và xác minh:

- `order.created` xuất hiện **1 lần trong từng queue audit, fulfillment, metrics** dù audit có ba đường routing.
- `order.cancelled` xuất hiện **1 lần trong audit** và không đi vào hai queue kia.
- Cả hai event có `messageId` do publisher gắn, cho phép đối chiếu.
- Không dùng consumer bất đồng bộ trong giai đoạn định tuyến, tránh số Ready thay đổi.

### 7.1. Môi trường thử

Sử dụng RabbitMQ đang chạy ở `localhost:5672` và Java client tương thích. Một broker Docker lab độc lập (chỉ khi cổng còn trống):

```bash
docker run -d --name rabbitmq-routing-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Tài khoản `labuser/labpass` chỉ dành cho máy lab cô lập. Nếu đang có broker khác dùng các cổng này, đổi host port và cập nhật client; không tạo container trùng tên hoặc can thiệp broker dùng chung.

Dependency Maven cho Java thuần:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Trong dự án thật, kiểm tra phiên bản client mới và chính sách hỗ trợ tương ứng; không suy rằng RabbitMQ Server 4.x phải ghép với `amqp-client` 4.x.

### 7.2. Chương trình đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class DuplicateRoutesLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().replace("-", "").substring(0, 10);

        String base = "lab.routing." + runId;
        String primary = base + ".primary";
        String branch = base + ".branch";
        String audit = base + ".audit";
        String fulfillment = base + ".fulfillment";
        String metrics = base + ".metrics";

        String createdId = UUID.randomUUID().toString();
        String cancelledId = UUID.randomUUID().toString();

        try (Connection connection = factory.newConnection(
                     "duplicate-routes-lab-" + runId);
             Channel channel = connection.createChannel()) {

            // Hai exchange đều durable. E2E là routing, không republish.
            channel.exchangeDeclare(primary, "topic", true);
            channel.exchangeDeclare(branch, "fanout", true);

            channel.queueDeclare(audit, true, false, false, null);
            channel.queueDeclare(fulfillment, true, false, false, null);
            channel.queueDeclare(metrics, true, false, false, null);

            // Hai binding overlap từ primary vào CÙNG queue audit.
            channel.queueBind(audit, primary, "order.*");
            channel.queueBind(audit, primary, "order.created");

            // Queue fulfillment nhận đúng một routing key.
            channel.queueBind(
                    fulfillment, primary, "order.created");

            // Nhánh fanout cũng dẫn đến audit và metrics.
            channel.queueBind(audit, branch, "");
            channel.queueBind(metrics, branch, "");

            // exchangeBind(destination, source, routingKey).
            // Với topic source, key order.created khớp đúng message.
            channel.exchangeBind(
                    branch, primary, "order.created");

            AtomicInteger returnCount = new AtomicInteger();
            channel.addReturnListener(returned -> {
                returnCount.incrementAndGet();
                System.err.println("UNROUTABLE: "
                        + returned.getRoutingKey());
            });

            channel.confirmSelect();

            publish(channel, primary, "order.created", createdId);
            publish(channel, primary, "order.cancelled", cancelledId);

            // Publisher confirm ACK không phải consumer ACK.
            // Vì mỗi publish đã chờ confirm, kết quả trước khi kiểm tra
            // queue có cơ sở hơn chỉ gọi basicPublish rồi ngủ.
            if (returnCount.get() != 0) {
                throw new IllegalStateException(
                        "Có message không được định tuyến");
            }

            // Không có consumer => mỗi message vẫn ở Ready.
            expectReady(channel, audit, 2);
            expectReady(channel, fulfillment, 1);
            expectReady(channel, metrics, 1);

            // Đọc/ACK thử đúng các message để kiểm tra ID,
            // không chỉ dựa vào queue depth.
            List<String> auditIds = drain(channel, audit, 2);
            List<String> fulfillmentIds =
                    drain(channel, fulfillment, 1);
            List<String> metricsIds = drain(channel, metrics, 1);

            requireCopies(auditIds, createdId, 1);
            requireCopies(auditIds, cancelledId, 1);
            requireCopies(fulfillmentIds, createdId, 1);
            requireCopies(metricsIds, createdId, 1);

            expectReady(channel, audit, 0);
            expectReady(channel, fulfillment, 0);
            expectReady(channel, metrics, 0);

            System.out.println("PASS: audit=2, fulfillment=1, metrics=1");
            System.out.println("Lab topology prefix: " + base);
            System.out.println(
                    "Chỉ xóa tài nguyên mang prefix này sau khi học xong.");
        }
    }

    private static void publish(
            Channel channel, String exchange, String routingKey,
            String eventId) throws Exception {

        String eventType = "order.created".equals(routingKey)
                ? "OrderCreated" : "OrderCancelled";
        String body = "{\"eventId\":\"" + eventId
                + "\",\"eventType\":\"" + eventType + "\"}";

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        channel.basicPublish(
                exchange,
                routingKey,
                true,  // mandatory: phát hiện không queue nào nhận
                properties,
                body.getBytes(StandardCharsets.UTF_8));

        channel.waitForConfirmsOrDie(5000);
        System.out.println("PUBLISHED: " + routingKey
                + " id=" + eventId);
    }

    private static void expectReady(
            Channel channel, String queue, int expected)
            throws Exception {

        AMQP.Queue.DeclareOk result =
                channel.queueDeclarePassive(queue);
        int actual = result.getMessageCount();

        if (actual != expected) {
            throw new IllegalStateException(
                    queue + ": Ready=" + actual
                    + ", expected=" + expected);
        }
    }

    private static List<String> drain(
            Channel channel, String queue, int count)
            throws Exception {

        List<String> messageIds = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            GetResponse delivery = channel.basicGet(queue, false);
            if (delivery == null) {
                throw new IllegalStateException(
                        "Queue thiếu message: " + queue);
            }

            String messageId =
                    delivery.getProps().getMessageId();
            messageIds.add(messageId);

            System.out.println("CONSUMED: " + queue
                    + " id=" + messageId
                    + " redelivered="
                    + delivery.getEnvelope().isRedeliver());

            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
        }

        return messageIds;
    }

    private static void requireCopies(
            List<String> ids, String eventId, int expected) {

        int actual = Collections.frequency(ids, eventId);
        if (actual != expected) {
            throw new IllegalStateException(
                    "eventId=" + eventId
                    + " có " + actual
                    + " copy, expected=" + expected);
        }
    }
}
```

**Chi tiết đáng chú ý:**

1. `exchangeBind(branch, primary, "order.created")` có thứ tự tham số **destination, source, routing key**. Viết ngược sẽ đảo chiều đường routing.
2. `audit` có **hai binding trực tiếp** và **một đường gián tiếp** qua branch. Dù vậy `order.created` chỉ hiện diện **một lần** ở audit.
3. `queueDeclarePassive(...).getMessageCount()` đọc số message đang Ready tại thời điểm gọi. Bài lab dùng queue mới và không consumer để có kết quả dễ dự đoán.
4. `basicGet(queue, false)` nhận delivery không auto-ACK; `basicAck` được gọi trên **cùng channel** sau khi đọc. Trong ứng dụng thật, phải ACK sau khi side effect đã commit.
5. `Collections.frequency` đếm **lần xuất hiện của messageId**, nên không làm mất thông tin trùng như khi chuyển sớm sang `Set`.
6. `eventId`/`messageId` được gắn bởi publisher; RabbitMQ không tự tạo chúng như khóa chống trùng.
7. Chương trình chỉ xác minh queue delivery của một lab ổn định, **không chứng minh** tính bền vững sau crash, tính exactly-once nghiệp vụ hay hiệu năng tải lớn.

**Giới hạn có chủ ý:** message body là JSON mô phỏng để học routing, không phải contract `OrderCreated` đầy đủ. Khi tích hợp nghiệp vụ, hãy đảm bảo `eventType`, schema version, validation và idempotency theo hợp đồng sự kiện thực tế.

### 7.3. Kết quả mong đợi

Log các lần publish/consume có thể có thứ tự khác tùy cách bạn mở rộng bài lab, nhưng hai hàng cuối cần là:

```text
PUBLISHED: order.created id=<created-event-id>
PUBLISHED: order.cancelled id=<cancelled-event-id>
CONSUMED: <prefix>.audit id=<created-event-id> redelivered=false
CONSUMED: <prefix>.audit id=<cancelled-event-id> redelivered=false
CONSUMED: <prefix>.fulfillment id=<created-event-id> redelivered=false
CONSUMED: <prefix>.metrics id=<created-event-id> redelivered=false
PASS: audit=2, fulfillment=1, metrics=1
Lab topology prefix: lab.routing.<run-id>
```

Cùng một `created-event-id` xuất hiện ở **ba queue khác nhau** là kết quả **đúng** của routing. Trong `audit`, ID này chỉ xuất hiện **một lần**, dù có ba đường khớp.

### 7.4. Vì sao dùng prefix ngẫu nhiên?

Queue đã có dữ liệu từ lần thử trước có thể khiến `Ready` tăng và làm kiểm thử sai. Chương trình tạo tên có suffix cho từng run để cô lập.

Sau khi học xong, những durable exchange/queue tạo ra **vẫn có thể còn trên broker**; hãy chọn đúng prefix được in ra rồi xóa **chỉ các tài nguyên lab này** qua Management UI/CLI. Không dùng `docker compose down -v` trên broker dùng chung vì thao tác đó có thể xóa dữ liệu của các bài khác.

Nếu muốn giảm tài nguyên trong lab dài ngày, có thể chuyển topology riêng thành non-durable và thiết kế lifecycle phù hợp, nhưng phải hiểu thay đổi đó ảnh hưởng việc kiểm chứng sau restart.

## 8. Kiểm chứng độc lập trong RabbitMQ Management UI và CLI

Trước khi chạy consumer hoặc dùng `basicGet` để drain message, bạn có thể mở RabbitMQ Management UI:

- **Exchanges:** kiểm tra source topic, branch fanout, direct bindings và E2E binding.
- **Queues and Streams:** xem Ready, Unacked, consumer count của audit/fulfillment/metrics.
- **Bindings:** kiểm tra **source** và **destination** của E2E, không chỉ tên exchange.
- **Get messages:** đọc payload/messageId nếu cần; nhớ đây là thao tác consume và có thể ACK/requeue theo tùy chọn UI.

Các lệnh **chỉ đọc** trên broker lab:

```bash
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p / \
  source_name source_kind destination_name destination_kind routing_key
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

Nếu broker chạy trong container, thêm `docker exec rabbitmq-routing-lab` trước `rabbitmqctl`. Dấu xuống dòng `\` trong ví dụ dành cho Bash; trên PowerShell viết các lệnh thành một dòng hoặc dùng ký hiệu tiếp dòng phù hợp.

### 8.1. Kiểm tra lại graph thay vì đếm binding

Với topology chuẩn ở Mục 7, danh sách binding ứng với `created` về audit có:

- Source `primary` → destination queue `audit`, key `order.*`.
- Source `primary` → destination queue `audit`, key `order.created`.
- Source `primary` → destination exchange `branch`, key `order.created`.
- Source `branch` → destination queue `audit`, routing key bị fanout bỏ qua.
- Source `primary` → destination queue `fulfillment`, key `order.created`.
- Source `branch` → destination queue `metrics`.

**Nhiều dòng binding liên quan đến audit không có nghĩa nhiều message sẽ được đặt vào audit**. Hãy tính tập queue đích phân biệt, rồi kiểm chứng messageId.

### 8.2. Tách giai đoạn “đếm Ready” và “đọc thử message”

Một quy trình đo đáng tin cậy:

```text
(1) Không consumer, queue mới
(2) Đọc Ready trước publish: 0 / 0 / 0
(3) Publish một lần: order.created, id=E1
(4) Chờ publisher confirm
(5) Đọc Ready: audit=1, fulfillment=1, metrics=1
(6) Publish một lần: order.cancelled, id=E2
(7) Đọc Ready: audit=2, fulfillment=1, metrics=1
(8) Consume từng queue, ghi eventId và redelivered
(9) Ack, đọc lại Ready/Unacked
```

Nếu ở bước 5 Ready không đúng, **đừng vội kết luận do RabbitMQ vi phạm quy tắc dedup**. Kiểm tra có người đang tiêu thụ message, tên vhost, binding thực tế, route pattern và lỗi publish. Queue depth là một snapshot, không phải bảng lịch sử mọi lần publish.

## 9. Spring AMQP: khai báo topology có đường hội tụ

Với Spring Rabbit AMQP 0.9.1, có thể mô tả cùng topology qua `@Bean`. Mẫu dưới tách rõ **các binding trùng đường** và **ba queue đích phân biệt**.

### 9.1. Bean exchange và queue

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DuplicateRoutingTopology {

    @Bean
    TopicExchange primaryExchange() {
        return new TopicExchange(
                "lab.routing.primary", true, false);
    }

    @Bean
    FanoutExchange branchExchange() {
        return new FanoutExchange(
                "lab.routing.branch", true, false);
    }

    @Bean
    Queue auditQueue() {
        return QueueBuilder.durable(
                "lab.routing.audit").build();
    }

    @Bean
    Queue fulfillmentQueue() {
        return QueueBuilder.durable(
                "lab.routing.fulfillment").build();
    }

    @Bean
    Queue metricsQueue() {
        return QueueBuilder.durable(
                "lab.routing.metrics").build();
    }

    @Bean
    Binding auditWildcard(
            @Qualifier("auditQueue") Queue queue,
            TopicExchange primaryExchange) {

        return BindingBuilder.bind(queue)
                .to(primaryExchange).with("order.*");
    }

    @Bean
    Binding auditExact(
            @Qualifier("auditQueue") Queue queue,
            TopicExchange primaryExchange) {

        return BindingBuilder.bind(queue)
                .to(primaryExchange).with("order.created");
    }

    @Bean
    Binding fulfillmentExact(
            @Qualifier("fulfillmentQueue") Queue queue,
            TopicExchange primaryExchange) {

        return BindingBuilder.bind(queue)
                .to(primaryExchange).with("order.created");
    }

    @Bean
    Binding auditFromBranch(
            @Qualifier("auditQueue") Queue queue,
            FanoutExchange branchExchange) {

        return BindingBuilder.bind(queue).to(branchExchange);
    }

    @Bean
    Binding metricsFromBranch(
            @Qualifier("metricsQueue") Queue queue,
            FanoutExchange branchExchange) {

        return BindingBuilder.bind(queue).to(branchExchange);
    }

    @Bean
    Binding primaryToBranch() {
        // Trong Spring: destination, destinationType,
        // source, routingKey, arguments.
        return new Binding(
                "lab.routing.branch",
                Binding.DestinationType.EXCHANGE,
                "lab.routing.primary",
                "order.created",
                null);
    }
}
```

`RabbitAdmin` của Spring AMQP có thể khai báo các bean trên broker khi application kết nối và có quyền phù hợp. RabbitMQ cho phép E2E binding qua AMQP 0.9.1 extension; phải sử dụng broker và client hỗ trợ tính năng này.

**Lưu ý để lab không chồng lên bài Java:** Spring mẫu dùng **tên cố định**, còn code Java ở Mục 7 dùng suffix ngẫu nhiên. Chúng là **hai phép thử riêng**; không mong Spring tự bind vào những tên có suffix mà Java sinh ra. Trước khi kiểm chứng Spring, hãy chạy trong vhost riêng hoặc làm sạch **chỉ** topology Spring của lab theo quy trình cho phép.

### 9.2. Publisher Spring

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class RoutingPublisher {
    private final RabbitTemplate template;

    public RoutingPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData sendCreated() {
        String eventId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(eventId);

        template.convertAndSend(
                "lab.routing.primary",
                "order.created",
                eventId,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    return message;
                },
                correlation);

        return correlation;
    }
}
```

Cấu hình Spring Boot phù hợp AMQP 0.9.1:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Nạp password qua SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Đoạn publisher minh họa gửi **một** message với một `eventId`. Để thực sự khẳng định publish đã được broker xử lý, application cần chờ/nhận kết quả correlated confirm và xử lý return nếu không route. `convertAndSend` không đồng nghĩa consumer đã ACK hoặc nghiệp vụ đã commit.

Tùy phiên bản Spring Boot, tên starter khác nhau: một số dòng Boot 3.x dùng `spring-boot-starter-amqp`, còn Boot 4.2 dành AMQP 0.9.1 dùng `spring-boot-starter-rabbitmq`. Cần tra tài liệu của đúng phiên bản dự án. Không thay starter AMQP 0.9.1 bằng starter AMQP 1.0 rồi giữ nguyên API `RabbitTemplate`.

### 9.3. Ba consumer nhận ba subscription độc lập

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RoutingObservers {

    @RabbitListener(queues = "lab.routing.audit")
    public void onAudit(String eventId) {
        System.out.println("audit: " + eventId);
    }

    @RabbitListener(queues = "lab.routing.fulfillment")
    public void onFulfillment(String eventId) {
        System.out.println("fulfillment: " + eventId);
    }

    @RabbitListener(queues = "lab.routing.metrics")
    public void onMetrics(String eventId) {
        System.out.println("metrics: " + eventId);
    }
}
```

Một lần publish `order.created` có thể tạo ba dòng log với **cùng eventId**, **mỗi dòng từ một queue khác nhau**. Đây là ba ứng dụng/luồng subscription độc lập, không phải ba lần message được enqueue trong cùng audit queue.

Nếu cần đo **Ready**, hãy tạm dừng các listener trước khi publish; nếu chúng đang chạy, message có thể được consume/ACK nhanh đến mức các queue luôn hiển thị Ready=0.

**Trong production:** không coi việc in log là hoàn thành nghiệp vụ. Các listener cần xử lý lỗi, idempotency và ACK sau khi commit tác động đúng theo semantics của container.

## 10. Nguồn trùng thực sự: cùng logical event được publish nhiều lần

Giả sử publisher sử dụng outbox để phát `E-101` và có kết nối không ổn định:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue audit
    P->>B: publish(E-101) lần 1
    B->>Q: Route E-101, 1 copy
    B--xP: Confirm ACK bị mất trên mạng
    Note over P: Không rõ broker đã nhận chưa
    P->>B: publish(E-101) lần 2 (retry)
    B->>Q: Route E-101, 1 copy MỚI
    B-->>P: Confirm ACK
    Note over Q: Audit có 2 message mang E-101
```

Đây là **hai lần publish**, nên có thể có **hai bản message riêng trong audit queue**, dù mỗi lần publish chỉ có một copy theo mỗi queue.

**RabbitMQ không mặc định deduplicate** hai lần publish theo `messageId`, `correlationId` hoặc nội dung JSON. Muốn chống xử lý trùng, cần idempotency ở phía consumer và chiến lược theo dõi publish.

### 10.1. Publisher confirm chưa tạo exactly-once

Publisher confirm giải đáp broker đã xử lý publish theo cơ chế xác nhận tương ứng, nhưng trong failure mode, publisher có thể không nhận confirm. Để tránh mất sự kiện, publisher retry; để tránh tác động lặp, consumer phải có idempotency.

Một thiết kế thường gặp:

1. Ghi nghiệp vụ và **outbox event** trong cùng giao dịch database.
2. Relay publish message kèm `eventId` ổn định.
3. Theo dõi publisher confirm/return; chỉ đánh dấu outbox đã gửi khi có bằng chứng phù hợp.
4. Nếu confirm không rõ, có thể gửi lại **cùng eventId**.
5. Consumer ghi dấu đã xử lý `eventId` trong cùng giao dịch với business side effect.

### 10.2. Hai producer khác nhau cùng phát cùng một event

Nếu hai service cùng phát `OrderCreated` cho cùng order mà không có quy ước ownership, queue có thể nhận hai message có nội dung gần giống nhau. Đây là lỗi **hợp đồng event và kiến trúc**, không liên quan đến binding overlap. Để phân tích, cần tra `producer service`, `eventId`, `orderId` và outbox records.

## 11. Nguồn trùng thực sự: consumer redelivery sau khi chưa ACK

Một message đã vào queue có thể được giao lại nếu consumer không ACK trước khi channel/connection mất hoặc chủ động NACK với requeue.

```mermaid
sequenceDiagram
    participant Q as Queue
    participant C1 as Consumer A
    participant DB as Database
    participant C2 as Consumer B

    Q->>C1: Deliver E-101, redelivered=false
    C1->>DB: Ghi tác động nghiệp vụ
    DB-->>C1: Commit thành công
    C1--xQ: ACK không tới broker / connection mất
    Note over Q: Broker có thể requeue delivery chưa ACK
    Q->>C2: Deliver E-101, redelivered=true
    C2->>DB: Kiểm tra idempotency trước khi ghi
    DB-->>C2: Event đã xử lý
    C2-->>Q: ACK (không lặp side effect)
```

**Phân biệt:** trong ví dụ này không cần có hai lần publish hoặc hai queued copies đồng thời. Một queued message được giao **hai lần tại hai thời điểm**.

Các tín hiệu hữu ích:

| Tín hiệu | Có giúp phân biệt không? | Giới hạn |
|---|---|---|
| `eventId` giống nhau | Nhận diện cùng logical event | Có thể xuất hiện ở nhiều queue/attempt |
| `messageId` giống nhau | Đối chiếu ID do publisher đặt | RabbitMQ không ép uniqueness |
| `redelivered=true` | Broker đánh dấu delivery từng được giao và requeue | Không phân biệt mọi tình huống lỗi nghiệp vụ hay publish retry |
| `deliveryTag` | Định danh delivery **trong một channel** | Không phải ID message toàn hệ thống |
| `consumerTag` | Consumer nhận delivery | Không cho biết publisher có retry hay không |
| `exchange`/`routingKey` | Giúp truy topology | Không chứng minh một message đã đi qua những exchange trung gian nào |
| `x-death` | Hữu ích cho một số luồng dead-letter | Không phải lịch sử mọi lần publish/requeue |

**Không dùng `deliveryTag` để deduplicate business event**. Tag chỉ có phạm vi channel và có thể thay đổi khi message được giao lại.

### 11.1. RabbitMQ bật redelivered theo tình huống nào?

Broker đặt cờ `redelivered` khi một message được giao lại do đã từng được giao và requeue. Đây là tín hiệu hữu ích nhưng **không thay thế idempotency**:

- Publisher retry tạo message mới có thể có `redelivered=false` dù `eventId` đã xuất hiện trong message trước.
- Hai queue nhận cùng event độc lập và mỗi queue có initial delivery `redelivered=false`.
- Không nên xây logic “chỉ kiểm tra trùng khi redelivered=true”; hệ thống vẫn phải xử lý trường hợp publish lại.

### 11.2. Multiple consumers không làm queue nhân bản message

Một queue với ba consumer có thể phân phối các message khác nhau cho ba consumer. Nếu một consumer ngắt giữa chừng, delivery chưa ACK có thể được chuyển lại cho consumer còn hoạt động.

Vì vậy, biểu đồ log:

```text
consumer-A received E-101
consumer-B received E-101
```

không đủ chứng minh exchange đã enqueue hai copy. Phải kiểm tra các mốc ACK, connection reset, `redelivered`, `eventId` và số lần publish.

## 12. Xử lý trùng ở tầng nghiệp vụ: idempotency theo subscription

Một event hợp lệ có thể cần được xử lý bởi **nhiều dịch vụ**: inventory, notification, audit. Nếu dùng cùng `eventId` để khử trùng **toàn hệ thống**, dịch vụ notification có thể bị đánh dấu “đã xử lý” chỉ vì inventory xử lý trước.

**Đơn vị dedup cần chọn theo consumer/subscription và logical event**, ví dụ:

```text
Unique key = (consumer_name, event_id)

(inventory-reserver, E-101)      → 1 lần side effect giữ hàng
(notification-emailer, E-101)     → 1 lần side effect gửi email
(audit-recorder, E-101)          → 1 lần ghi log nghiệp vụ
```

Ở hệ thống có tenant hoặc nhiều phiên bản workflow, khóa có thể cần thêm `tenantId` hoặc bước xử lý; không tự thêm mọi field vào khóa mà chưa xác định semantics.

### 12.1. Ví dụ database với unique constraint

Minh họa một bảng lưu event đã xử lý:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Quy trình xử lý:

1. Bắt đầu transaction.
2. Thử insert `(consumer_name, event_id)` vào `processed_events`.
3. Nếu khóa đã tồn tại: event đã được xử lý theo policy, không lặp side effect; commit/ACK delivery.
4. Nếu insert thành công: thực hiện business update **trong cùng transaction**.
5. Commit transaction; sau đó ACK cho broker.
6. Nếu transaction thất bại, **không ACK thành công**; để retry theo chính sách.

Cần thiết kế database transaction và xử lý tranh chấp khóa phù hợp hệ CSDL. Với side effect bên ngoài transaction (ví dụ gửi email/API thanh toán), còn cần mô hình outbox, idempotency key ở dịch vụ đích hoặc workflow bảo đảm trạng thái.

### 12.2. Mẫu pseudo-code dễ đọc

```java
void handle(OrderCreated event) {
    transactionTemplate.executeWithoutResult(tx -> {
        boolean firstTime = processedEventRepository
                .insertIfAbsent("inventory-reserver", event.eventId());

        if (firstTime) {
            inventoryRepository.reserveStock(event.orderId(),
                    event.items());
        }
    });

    // Sau khi transaction commit và tác động đã an toàn:
    // ACK delivery trên đúng channel đã nhận.
}
```

`insertIfAbsent` là API nghiệp vụ minh họa, không phải method chuẩn của một repository framework cụ thể. Cần cài đặt bằng unique constraint và điều khiển transaction thực sự.

**Không ACK trước commit**: crash giữa ACK và commit có thể làm mất công việc. **Không đánh dấu processed rồi commit riêng trước side effect**: crash sau khi đánh dấu nhưng trước khi xử lý sẽ làm event bị bỏ qua sai.

### 12.3. Idempotency không đồng nghĩa “không có retry”

Khi publisher/consumer hoạt động trên mạng, retry là chuyện bình thường. Mục tiêu idempotency không phải cấm retry mà là **cho phép retry an toàn**: cùng event được nhận nhiều lần nhưng side effect nghiệp vụ được kiểm soát.

## 13. Các cơ chế RabbitMQ có thể khiến log trông như có thêm copy

### 13.1. Dead-letter exchange và retry queue

Message đã vào queue nguồn, sau đó bị reject không requeue, hết TTL hoặc gặp điều kiện dead-letter. Broker route message qua DLX tới queue lỗi hoặc queue retry.

Khi đội vận hành replay message từ DLQ về exchange gốc, một **lần publish mới** có thể diễn ra. Điều này khác với một binding overlap trong lần publish ban đầu.

```mermaid
flowchart LR
    P["Publisher"] --> E{"orders.events"}
    E --> WORK[("orders.work")]
    WORK --> C["Consumer"]
    C -->|"reject/retry policy"| DLX{"orders.dlx"}
    DLX --> ERR[("orders.dlq")]
    ERR -->|"Replay có chủ ý"| E
```

Nếu replay trước khi kiểm tra event đã xử lý hay chưa, hệ thống có thể tạo business side effect trùng. Một số cấu hình quorum queue at-least-once dead-lettering cũng có thể dẫn tới duplicate ở đích trong failure mode, vì broker retry chuyển message khi chưa xác nhận chắc chắn đích đã nhận.

### 13.2. Alternate exchange

Alternate exchange (AE) được dùng khi exchange chính **không route được message đến queue nào**. Nếu primary đã route vào queue audit qua một binding, AE của primary không phải cơ chế “gửi thêm copy vì muốn dự phòng”.

Nếu message đến queue parking qua AE, đó là **queue đích phù hợp cuối cùng**, không phải bằng chứng có hai bản sao ở cùng audit queue.

### 13.3. Consumer tự publish một message mới

Một consumer có thể nhận `OrderCreated`, sau đó phát `InventoryReserved`. Nếu hai event dùng cùng `orderId`, việc log chung ID đơn không có nghĩa RabbitMQ đã nhân đôi `OrderCreated`. Hãy theo dõi **event type** và `eventId` riêng.

### 13.4. Retry interceptor trong Spring

Spring AMQP có thể retry listener trong ứng dụng trước khi container quyết định ACK/NACK. Cùng một delivery có thể khiến **phương thức xử lý nghiệp vụ được gọi nhiều lần**. Đây là **retry cấp framework**, không phải RabbitMQ enqueue thêm message cho mỗi binding.

Cần đo retry attempt, xử lý lỗi và giao dịch thay vì chỉ đếm queue Ready.

## 14. Phân biệt duplicate do routing với duplicate do publish và delivery

| Quan sát | Khả năng giải thích | Phép kiểm chứng có giá trị |
|---|---|---|
| Một publish, hai binding vào cùng queue, Ready tăng 1 | Hành vi định tuyến **đúng** | Binding graph, queue Ready, messageId |
| Một publish, ba queue Ready cùng tăng 1 | Ba subscription nhận một copy mỗi queue | Kiểm tra ba queue đích và eventId |
| Cùng queue có 2 message cùng eventId, cả hai `redelivered=false` | Hai publish attempts hoặc replay/publisher duplicate | Outbox, publisher logs, sequence/confirm |
| Một queued message được consumer A rồi B nhìn thấy, B có `redelivered=true` | Redelivery sau ACK mất, requeue hoặc connection failure | Consumer logs, delivery tags, connection events |
| `basic.return` do mandatory | Không queue nào nhận sau routing | Kiểm tra exchange/binding/AE và returns |
| Publisher confirm ACK nhưng queue đích không tăng Ready | Có consumer đang ACK, message được route nơi khác, hoặc đã bị TTL/overflow | Snapshot trước/sau, routing graph, consumer/dlq metrics |
| Fanout event được hai consumer của hai queue khác nhau xử lý | Pub/sub **đúng thiết kế** | Queue name + consumer name + eventId |
| Listener code chạy lại nhưng không thấy thêm publish | Spring retry interceptor hoặc redelivery | Retry logs, application context, redelivery flag |
| E2E trung gian ingress metric không tăng | E2E là routing extension, không republish | Queue metrics, source exchange, bindings |

**Ưu tiên chẩn đoán:** tìm số **publish attempts**, tập **destination queues**, các **delivery attempts** và số **side effects**. Đừng dùng một số “messages received” gộp tất cả consumer để kết luận broker gửi trùng.

## 15. Các trường hợp cần đặc biệt chú ý khi đếm

### 15.1. Routing key nhiều phân đoạn

Với topic source:

| Routing key | `order.*` | `order.#` | `order.created` |
|---|---|---|---|
| `order.created` | Khớp | Khớp | Khớp |
| `order.cancelled` | Khớp | Khớp | Không |
| `order.created.v2` | Không | Khớp | Không |
| `order` | Không | Khớp | Không |
| `customer.created` | Không | Không | Không |

Nếu ba binding đều trỏ tới **cùng queue**, một publish `order.created` vẫn tạo **một queued copy** ở đó.

### 15.2. Fanout bỏ qua routing key

Nếu branch là fanout, binding key trên quan hệ branch → queue không chọn lọc theo routing key. Trong ví dụ, **chính E2E binding từ topic primary đến branch** là nơi `order.created` được chọn.

Nếu đổi primary thành fanout nhưng giữ ý định lọc, routing result sẽ khác. Cần kiểm tra **type của từng exchange trên đường đi**, không chỉ nhìn key trong binding.

### 15.3. Multiple queues có trùng tên ở vhost khác nhau?

RabbitMQ phân tách namespace theo **vhost**. Queue `orders.work` ở `/app-a` là tài nguyên khác `orders.work` ở `/app-b`. Một publisher connection nằm trong một vhost nhất định và không mặc định route qua vhost khác. Luôn ghi vhost khi đối chiếu topology.

### 15.4. Message TTL, queue max-length và overflow

Nếu queue có TTL/length limit, một message có thể bị loại hoặc dead-letter trước khi người học đọc Ready. Để kiểm chứng duplicate routing, bắt đầu với **queue lab mới không TTL/overflow**, sau đó mới đưa các policy vào bài nâng cao.

### 15.5. Thứ tự message giữa các queue

Một lần publish được route vào nhiều queue không đồng nghĩa consumer ở các queue sẽ **xử lý cùng thời điểm** hoặc theo cùng tiến độ. Nếu nhiều publisher channel gửi đồng thời, thứ tự arrival có thể đan xen; redelivery cũng có thể ảnh hưởng thứ tự quan sát.

Không dùng “dòng log audit đến trước fulfillment” làm bằng chứng sự kiện đã được phát nhiều lần.

### 15.6. Nội dung body giống nhau không đủ để đếm event

Hai đơn hàng có thể tạo message JSON giống một số trường, hoặc một producer có bug tạo lại payload cũ. Dùng `eventId` ổn định, `messageId`/`correlationId` và dấu vết publish để phân biệt; **không deduplicate dựa trên hash body** khi business semantics chưa cho phép.

## 16. Bài thực hành tổng hợp theo bước

**Bối cảnh:** sự kiện `order.created` đi qua topic exchange, queue audit có nhiều binding, thêm E2E branch về chính audit. Nhóm cần biết số copy thật, nguyên nhân xử lý lặp và cách giữ một side effect duy nhất trên mỗi subscription.

### Nhiệm vụ A — Dự đoán trước khi chạy

Dựa vào sơ đồ Mục 5, điền bảng:

| Publish attempt | Routing key | Queue audit | Queue fulfillment | Queue metrics |
|---|---|---|---|---|
| P1 | `order.created` | ? | ? | ? |
| P2 | `order.cancelled` | ? | ? | ? |
| P3 | `order.created.v2` | ? | ? | ? |

**Đáp án:** P1 = 1/1/1, P2 = 1/0/0, P3 = 0/0/0 nếu không có binding khác. Vì P3 không route đến queue nào, publisher với `mandatory=true` có thể nhận `basic.return`.

### Nhiệm vụ B — Chạy kiểm chứng không consumer

1. Chạy Java lab trong Mục 7.
2. Ghi lại tên prefix và `messageId` của từng publish.
3. Kiểm tra ba queue Ready trước khi chương trình drain (có thể tạm ngắt phần `drain` để xem UI).
4. Chạy phần consume và in `messageId` từng queue.
5. Kết luận tổng queued copies của hai publish.

**Kỳ vọng:** tổng là **4 queued copies**: audit=2, fulfillment=1, metrics=1, dù có hơn bốn binding line. Đây là tổng của hai **publish attempts khác nhau**.

### Nhiệm vụ C — Thử nhiều binding trên cùng queue

1. Dùng queue audit mới, bind thêm `order.#` bên cạnh `order.*` và `order.created`.
2. Publish `order.created` **một lần** với messageId mới.
3. Kiểm tra Ready và messageId.
4. Trình bày tại sao số binding khớp tăng nhưng Ready chỉ tăng 1.

### Nhiệm vụ D — Thử nhiều publisher attempts

1. Dùng queue mới và publisher một channel.
2. Publish **hai lần** cùng body và **cùng eventId**, nhưng gọi `basicPublish` hai lần.
3. Kiểm tra Ready/IDs ở queue audit.
4. Ghi nhận không có cơ chế dedup messageId mặc định.
5. Đưa logic xử lý idempotent vào consumer và kiểm tra business side effect chỉ xảy ra một lần theo khóa subscription + eventId.

**Điều kiện đạt:** hai lần publish có thể tạo hai message trong một queue; consumer application phải nhận diện cùng logical event để không lặp side effect.

### Nhiệm vụ E — Thử redelivery thay vì publish lại

1. Tạo queue riêng với một message và một consumer manual acknowledgement.
2. Consumer A nhận message, ghi log `messageId` và `redelivered` nhưng **chưa ACK**.
3. Ngắt connection A trong lab để broker requeue delivery.
4. Consumer B nhận lại message, ghi cờ `redelivered`.
5. Đối chiếu với hai lần publish ở nhiệm vụ D.

**Điều kiện đạt:** redelivery xuất hiện dù chỉ publish **một lần**; không quy nhầm hiện tượng này cho nhiều binding.

### Nhiệm vụ F — Kiểm chứng publisher confirm và mandatory return

1. Publish routing key có queue đích, chờ confirm.
2. Publish routing key không khớp binding với `mandatory=true` và đăng ký return callback.
3. So sánh confirm ACK và basic.return.
4. Giải thích vì sao confirm ACK không chứng minh message đi vào queue mong muốn, và vì sao basic.return không cho biết consumer đã xử lý.

### Nhiệm vụ G — Dọn topology lab

Khi đã chụp lại binding graph và kiểm tra message IDs, xóa **chỉ các queue/exchange mang prefix lab của lần chạy**. Không purge toàn vhost hoặc xóa Docker volume nếu đang có môi trường học chung. Đọc lại danh sách binding/queue sau cleanup.

## 17. Câu hỏi tự kiểm tra

1. Một topic queue có ba binding đều khớp `order.created`. Một lần publish tạo bao nhiêu copy trong queue đó?
2. Một event được route tới bốn queue khác nhau. Tổng queued copies tối đa trong tình huống chúng đều chấp nhận message là bao nhiêu?
3. E2E binding có tạo ra một lệnh `basicPublish` mới từ phía ứng dụng không?
4. Nếu topology diamond hội tụ vào cùng queue, RabbitMQ có nhân copy theo số đường đi không?
5. Hai consumer cùng đọc một queue có nhận mỗi người một copy độc lập của mọi message không?
6. Vì sao `redelivered=true` có thể xảy ra khi publisher chỉ gửi một lần?
7. Nếu publisher retry sau khi confirm bị mất, RabbitMQ có mặc định deduplicate theo `messageId` không?
8. Tại sao nên dùng `Collections.frequency` hoặc đếm ID thay vì chuyển mọi messageId thành Set ngay khi kiểm chứng số bản sao?
9. Vì sao cần đếm `publish attempts`, `queue copies`, `delivery attempts` và `business side effects` thành bốn metric khác nhau?
10. Tại sao idempotency nên có scope `(consumer_name, eventId)` trong một hệ thống nhiều subscription?
11. Khi cùng eventId xuất hiện trong ba queue, đó là lỗi hay là kết quả có chủ đích? Cần xem điều gì?
12. Nếu RabbitMQ Management UI cho thấy Ready=0, có thể khẳng định message không từng vào queue đó không? Vì sao?
13. Khi queue có TTL hoặc `drop-head`, phép kiểm chứng copy từ queue depth có thể sai như thế nào?
14. Vì sao thứ tự log ở các consumer không phải bằng chứng trực tiếp của số path routing?

## 18. Checklist vận hành và kiểm thử

- [ ] Đã phân biệt một publish attempt với một logical event.
- [ ] Có sơ đồ exchange/queue/binding **thực tế**, gồm E2E và vhost.
- [ ] Đã tính queue đích **phân biệt** thay vì chỉ đếm số binding khớp.
- [ ] Đã kiểm chứng **một queued copy/queue/publish** trong điều kiện lab ổn định.
- [ ] Khi cần đếm Ready, đã tắt consumer và dùng queue mới.
- [ ] Message có `eventId`/`messageId` được producer quản lý, không suy RabbitMQ tự sinh khóa.
- [ ] Publisher bật confirms và theo dõi returns nếu cần bảo đảm route.
- [ ] Consumer manual ACK đúng receiving channel và sau khi commit nghiệp vụ.
- [ ] Xử lý lỗi mạng có retry và chống trùng bằng idempotency.
- [ ] Đã phân biệt message mới do republish với redelivery của message cũ.
- [ ] Khi sử dụng fanout hoặc nhiều queue, mỗi subscription có phạm vi idempotency riêng.
- [ ] Queue TTL, max-length, DLX và retry policy không làm sai phương pháp kiểm chứng.
- [ ] Logs/metrics ghi queue name, consumer identity, eventId, publish attempt và redelivery flag một cách an toàn.
- [ ] Không log payload nhạy cảm và không dùng data-dependent ID làm metric labels có cardinality cao.
- [ ] Khi quan sát E2E, kiểm tra queue metrics thay vì chỉ dựa vào ingress metric của destination exchange.
- [ ] Đã có phương án replay an toàn và giới hạn tải nếu DLQ tích lũy.
- [ ] Đã dọn đúng tài nguyên lab, không động vào queue/volume dùng chung.

## 19. Tổng kết và tài liệu chính thức

**Bốn kết luận quan trọng:**

1. **Một lần publish → tối đa một queued copy trong mỗi queue đích**, bất kể số binding khớp hay số đường E2E hội tụ tới queue đó. RabbitMQ loại trùng trong **quá trình định tuyến của chính lần publish**.
2. **Một lần publish → có thể có nhiều queued copies trên nhiều queue đích**. Đó là cách phân phối event cho các subscription độc lập, không phải lỗi nhân bản message.
3. **Một logical event → có thể được publish lại hoặc redeliver** sau lỗi mạng, mất confirm, mất ACK, retry/DLQ và replay. Quy tắc routing không bảo đảm business exactly-once.
4. **Kiểm chứng phải có số liệu:** ghi queue đích, binding graph, messageId/eventId, Ready/Unacked, publish confirm, delivery redelivered và side effect trong database. Idempotency theo subscription là hàng rào cuối cùng chống xử lý lặp.

Tài liệu chính thức của RabbitMQ và Spring AMQP:

1. [RabbitMQ — Exchange-to-Exchange Bindings](https://www.rabbitmq.com/docs/e2e): nhiều đường routing, loại chu trình và mỗi queue nhận đúng một copy từ một lần publish.
2. [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout, binding, default exchange và E2E.
3. [RabbitMQ — AMQP 0.9.1 Compatibility and Conformance](https://www.rabbitmq.com/docs/specification): không giao cùng message nhiều lần vào một queue chỉ vì nhiều binding khớp.
4. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher retry, confirm mơ hồ, redelivery và idempotency.
5. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, delivery metadata và redelivered flag.
6. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, publisher confirms và các tình huống redelivery.
7. [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): Ready/Unacked, FIFO, thứ tự và giới hạn queue.
8. [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_bindings`, `list_queues` và kiểm tra topology.
9. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): publisher, consumer, E2E binding và channel lifecycle.
10. [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): khai báo exchange/queue/binding bằng bean.
11. [Spring AMQP — Listener/Template Reference](https://docs.spring.io/spring-amqp/reference/): consumer, RabbitTemplate và publisher confirms.

Hiểu được **phân biệt đường định tuyến trùng lặp với các lần publish/delivery thực sự trùng lặp** giúp bạn thiết kế topology RabbitMQ chính xác, giải thích đúng những gì hệ thống quan sát và xây dựng consumer an toàn khi cần retry, dead-letter hoặc xử lý hàng triệu sự kiện bất đồng bộ.
