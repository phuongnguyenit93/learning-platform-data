# Kết hợp durable queue, thông điệp persistent và publisher confirms trong RabbitMQ

## 1. Bối cảnh: “đã gửi” khác “được lưu an toàn”

Một Order Service tạo đơn hàng, lưu dữ liệu vào database và phát sự kiện `order.created` tới RabbitMQ. Sau khi gửi, RabbitMQ có thể gặp sự cố hoặc service bị mất kết nối. Nếu sự kiện không còn trong queue khi hệ thống khôi phục, Inventory Service không biết cần giữ hàng, dù publisher từng gọi `basicPublish(...)` thành công.

Ba cấu hình thường xuất hiện trong câu trả lời là:

1. **Durable queue**: queue vẫn tồn tại sau lần khởi động lại broker.
2. **Persistent message**: publisher yêu cầu message được lưu theo chế độ bền vững thay vì transient.
3. **Publisher confirms**: publisher nhận phản hồi broker đã xử lý publication theo semantics của queue, từ đó biết khi nào có thể chuyển event sang trạng thái đã xuất bản.

**Cần cả ba khi mục tiêu là giảm mất message do broker restart trên đường publish**, nhưng chúng giải quyết ba vấn đề riêng. Không thể chỉ bật một thuộc tính rồi kết luận hệ thống đạt exactly-once.

Bài thuộc chương **Bảo đảm giao nhận** của module RabbitMQ — từ exchange, queue, binding và routing tới Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và cluster operations.

### Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Phân biệt độ bền của **queue metadata**, **message contents** và **việc broker đã xác nhận publish**.
- Giải thích vì sao durable queue chứa transient message vẫn có thể mất message khi restart.
- Khai báo durable exchange/queue và publish `deliveryMode=2` bằng Java Client hoặc Spring AMQP.
- Bật publisher confirms, xử lý ACK/NACK/timeout và `basic.return` khi route sai.
- Xây dựng consumer với manual ACK và idempotency để đạt hành vi at-least-once ở tầng ứng dụng.
- Đánh giá khác biệt độ an toàn giữa classic queue đơn node và quorum queue có replica.
- Thực hành restart broker, đọc queue sau restart và quan sát confirm trước khi quyết định thành công.
- Thiết kế outbox/inbox, capacity limits, DLX và monitoring để triển khai trong production.

> **Lưu ý bảo đảm:** Durable + persistent + confirms **không phải** một giao dịch nguyên tử giữa database của producer, broker, database của consumer và API ngoài. Mục tiêu thực tế thường là **at-least-once delivery + idempotent business processing**.

## 2. Ba thành phần bảo vệ ba điểm thất bại khác nhau

~~~mermaid
flowchart LR
    P["Publisher<br/>message persistent"] -->|"basic.publish"| EX["Durable exchange"]
    EX -->|"durable binding"| Q["Durable queue"]
    Q -->|"basic.deliver"| C["Consumer<br/>manual ACK"]
    Q -.->|"publisher confirm"| P
    C --> DB["Business DB<br/>idempotency"]
    C -.->|"consumer ACK sau commit"| Q
~~~

Sơ đồ mô tả đường gửi nhận lý tưởng, **không** có nghĩa RabbitMQ tự bảo đảm database đã commit.

| Thành phần | Cấu hình AMQP | Bảo vệ điều gì? | Không bảo vệ điều gì? |
| --- | --- | --- | --- |
| Queue durable | `queueDeclare(..., durable=true, ...)` | **Queue metadata** được khôi phục sau broker restart | Tự biến transient messages thành persistent |
| Message persistent | `BasicProperties.deliveryMode=2` | Message được yêu cầu lưu bền theo semantics queue | Queue non-durable sống qua restart |
| Publisher confirm | `confirmSelect()` và nhận `basic.ack/nack` | Publisher biết broker đã nhận trách nhiệm với publication | Consumer đã thực hiện nghiệp vụ |
| Durable exchange | `exchangeDeclare(..., durable=true)` | Exchange có thể tồn tại sau restart | Tự tạo binding/queue phù hợp nếu topology sai |
| Consumer manual ACK | `basicConsume(autoAck=false)` | Chỉ xóa delivery khi consumer xác nhận | Ngăn duplicate khi ACK thất lạc |
| Business idempotency | Unique inbox/business operation key | Chặn thực hiện side effect trùng | Tự đưa một event chưa publish vào queue |

### 2.1. Một mô hình ghi nhớ

~~~text
DURABLE QUEUE:
  Có còn "hộp thư" sau khi broker restart?

PERSISTENT MESSAGE:
  Nội dung trong "hộp thư" có được đánh dấu lưu bền?

PUBLISHER CONFIRM:
  Broker đã xác nhận nhận trách nhiệm với lần gửi chưa?

CONSUMER ACK:
  Consumer đã quyết định xong việc xử lý delivery chưa?

IDEMPOTENCY:
  Nếu cùng sự kiện đến lần nữa, nghiệp vụ có bị thực hiện lại không?
~~~

Không có một cờ duy nhất trả lời đủ năm câu hỏi.

## 3. Durable queue là độ bền của tài nguyên queue

Trong RabbitMQ Java Client:

~~~java
channel.queueDeclare(
    "orders.created",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    null    // arguments
);
~~~

`durable=true` yêu cầu broker lưu metadata của queue để khôi phục khi broker restart. Nó không nói rằng mọi message trong queue đã được xác nhận ghi bền.

### 3.1. So sánh các thuộc tính queue

| Thuộc tính | Giá trị cho work queue quan trọng | Ý nghĩa |
| --- | --- | --- |
| `durable` | `true` | Khôi phục queue sau restart |
| `exclusive` | `false` | Queue không gắn vòng đời với connection khai báo |
| `autoDelete` | `false` | Không xóa queue khi consumer cuối rời đi |
| `x-queue-type` | `classic` hoặc `quorum` theo thiết kế | Xác định lưu trữ, replication, vận hành |
| TTL/max-length/DLX | Cấu hình có chủ đích | Ảnh hưởng trực tiếp đến thời gian giữ message |

**Durable không có nghĩa tồn tại mãi:** người vận hành vẫn có thể xóa queue; TTL/policy có thể làm message hết hạn; queue auto-delete có thể bị xóa nếu thỏa điều kiện; storage/volume bị mất vẫn có thể làm mất dữ liệu.

### 3.2. Vì sao exclusive/auto-delete không phù hợp?

Queue `exclusive=true` thường thuộc một connection và bị xóa khi connection sở hữu đóng. Dù code cố bật `durable=true`, kỳ vọng giữ queue qua process/broker restart mâu thuẫn với exclusive lifecycle.

Queue `autoDelete=true` có thể biến mất khi consumer cuối cùng bị hủy sau khi queue đã từng có consumer. Điều này nguy hiểm nếu publisher vẫn đang phát command vào queue đó.

Với queue dùng cho session/RPC reply tạm thời, exclusive/auto-delete có thể hợp lý. Với `payments.commands`, `billing.events` hoặc công việc phải giữ backlog khi consumer offline, thường chọn **durable + non-exclusive + non-auto-delete**.

### 3.3. Ghi chú phiên bản RabbitMQ 4.3

RabbitMQ 4.3 đánh dấu **non-durable, non-exclusive classic queues** là cơ chế deprecated và mặc định không cho khai báo kiểu này. Khi cần queue tạm, ưu tiên exclusive server-named queue; khi cần queue lâu dài, chọn durable queue thay vì dựa vào non-durable non-exclusive queue.

## 4. Durable exchange và binding cũng phải nhất quán

Message đi qua **exchange và binding** trước khi tới queue. Một queue durable vẫn có thể không nhận được publish **sau restart** nếu publisher gửi qua exchange bị xóa do exchange non-durable hoặc binding/topology không còn.

~~~java
channel.exchangeDeclare(
    "orders.events",
    BuiltinExchangeType.TOPIC,
    true  // durable exchange
);

channel.queueDeclare(
    "billing.order-created",
    true, false, false, null
);

channel.queueBind(
    "billing.order-created",
    "orders.events",
    "order.created"
);
~~~

Những điểm cần kiểm tra:

1. Exchange đích tồn tại và có type phù hợp.
2. Exchange có `durable=true` nếu phải tồn tại sau restart.
3. Queue đích durable và còn tồn tại.
4. Binding key khớp routing key (direct/topic/headers/fanout semantics).
5. Topology nằm trong **đúng virtual host**.
6. Publisher được cấp quyền `write` exchange; component provisioning có quyền `configure` theo chính sách.

**Không có routing đúng thì persistent + confirms cũng có thể xác nhận một publish không vào queue nào.** Dùng `mandatory=true` và xử lý `basic.return` nếu sự kiện nhất thiết phải tới ít nhất một queue.

### 4.1. Khai báo lại queue không tương thích

Nếu queue tên `billing.order-created` đã tồn tại là **non-durable**, gọi `queueDeclare` với `durable=true` cùng tên thường gây `PRECONDITION_FAILED` và đóng channel.

Không thay type/durability của queue quan trọng bằng cách xóa rồi tạo lại tùy tiện; cần **migration sang queue mới**, giữ backlog, di chuyển routing và đối soát trước cleanup.

## 5. Message persistent: thuộc tính của từng publication

Trong AMQP 0-9-1, `delivery_mode` trong `BasicProperties` thường có hai giá trị:

| Delivery mode | Java | Ý nghĩa |
| --- | --- | --- |
| `1` | `deliveryMode(1)` | Transient |
| `2` | `deliveryMode(2)` | Persistent |

Ví dụ:

~~~java
AMQP.BasicProperties properties =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .contentType("application/json")
        .messageId("evt-123")
        .build();

channel.basicPublish(
    "orders.events",
    "order.created",
    properties,
    "{\"eventId\":\"evt-123\"}".getBytes(StandardCharsets.UTF_8)
);
~~~

Có thể dùng các constants Java Client:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created",
    MessageProperties.PERSISTENT_TEXT_PLAIN,
    body
);
~~~

Nhưng nếu body là JSON, hãy đặt `contentType=application/json` trong properties tương ứng, không dùng `PERSISTENT_TEXT_PLAIN` rồi lầm tưởng content-type là JSON.

### 5.1. Persistent không có nghĩa phải nằm trong RAM hay đĩa mọi lúc

RabbitMQ 4.x lưu message bằng các cấu trúc disk-backed; ngay cả transient messages cũng có thể được đưa xuống disk trong quá trình vận hành. Điểm khác biệt quan trọng là **ngữ nghĩa khôi phục sau restart và thời điểm publisher được xác nhận**, không phải một quy tắc đơn giản “transient chỉ ở RAM”.

Theo hướng dẫn RabbitMQ Queues, một **transient message ở durable queue có thể bị loại trong recovery**, ngay cả khi trước đó nó từng được lưu trên disk. Do đó:

> **Bắt buộc phải đặt `deliveryMode=2` cho mỗi publication mà nghiệp vụ kỳ vọng sống qua restart.**

### 5.2. Quorum queue có khác không?

Quorum queues lưu dữ liệu trên disk và dựa vào replication/consensus; nó không dùng delivery mode y như classic queue cho quá trình lưu dữ liệu gốc. **Tuy nhiên publisher vẫn nên đặt persistent mode cho event quan trọng**, nhất là khi message có thể được **dead-letter** sang queue khác: đường dead-letter giữ delivery mode ban đầu và queue đích classic cần persistent để khôi phục message.

Không coi việc quorum queue luôn lưu dữ liệu là lý do bỏ cấu hình publisher đúng hợp đồng.

## 6. Publisher confirms: khi nào broker nhận trách nhiệm?

Bật confirms:

~~~java
channel.confirmSelect();
~~~

Sau đó, broker gửi publisher `basic.ack` hoặc `basic.nack` **trên cùng publisher channel** cho các publication.

| Publisher thấy gì? | Ý nghĩa |
| --- | --- |
| `basic.ack` | Broker đã xử lý publication theo semantics của đích |
| `basic.nack` | Broker không thể xác nhận publication; cần phân loại/retry |
| Không có confirm trước timeout | **UNKNOWN**, không tự suy ra broker chưa nhận |
| `basic.return` rồi `basic.ack` | Không route được theo mandatory, nhưng broker đã xử lý publish |

### 6.1. Vì sao chỉ dùng persistent vẫn có thể mất message?

Dòng thời gian:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant D as Disk
    P->>B: basic.publish(deliveryMode=2)
    B->>B: Nhận publication, đang chờ ghi bền
    Note over B,D: Broker crash trước điểm xác nhận bền
    Note over P: Không có confirm<br/>kết quả phải coi UNKNOWN
~~~

Nếu không dùng confirms, publisher có thể xem lời gọi `basicPublish` không exception là hoàn tất, rồi xóa event gốc trong ứng dụng **trước khi broker thực sự nhận trách nhiệm**. Broker crash trong cửa sổ này dẫn tới mất event.

Khi dùng confirms, publisher **chỉ đánh dấu đã publish thành công sau ACK phù hợp và kiểm tra routing**. Nếu không nhận ACK, giữ event gốc và retry/reconcile bằng ID ổn định.

### 6.2. Lưu ý độ bền của classic queue sau mất điện

Tài liệu RabbitMQ về publisher confirms mô tả ACK cho persistent messages tại durable queue sau khi chúng được broker lưu theo cơ chế persistence của queue. Nhưng bài phân tích kỹ thuật của RabbitMQ về lưu trữ (2025) làm rõ rằng **classic queues không nhất thiết `fsync` trước mọi publisher confirm**. Vì vậy một **sự cố máy chủ/nguồn điện đột ngột** vẫn có thể làm mất một lượng dữ liệu đã được confirm trong một số điều kiện.

Cần phân biệt:

- **Broker/application restart bình thường**: durable queue + persistent messages là cơ chế phục hồi cơ bản.
- **Node process crash/OS crash/power loss**: mức an toàn phụ thuộc queue type, disk/cache và thời điểm dữ liệu được sync.
- **Quorum queue có số replica phù hợp**: confirmed message có bảo đảm mạnh hơn trước lỗi node/partition khi số thành viên còn sống đáp ứng điều kiện majority.

Không hứa “classic queue + ACK = không bao giờ mất bất kỳ message nào trong mọi thảm họa”.

### 6.3. Publisher confirm ACK vẫn không phải consumer ACK

Consumer có thể chưa chạy, đang lỗi hoặc ACK quá sớm. Broker confirmation chỉ trả lời tình trạng **publish**; business commit của consumer cần được quản lý riêng.

## 7. Bảng phối hợp: thiếu một lớp sẽ ra sao?

Giả sử exchange, binding và queue đều hợp lệ; không có TTL, overflow, DLX hoặc thao tác xóa dữ liệu bất ngờ.

| Queue | Message mode | Confirms | Broker restart | Nhận xét |
| --- | --- | --- | --- | --- |
| **Non-durable** | Persistent `2` | Có | Queue bị xóa khi restart | Persistent không cứu queue non-durable |
| **Durable** | Transient `1` | Có | Queue tồn tại, transient message bị loại trong recovery | Confirm không biến message transient thành persistent |
| **Durable** | Persistent `2` | **Không** | Message có thể còn, nhưng publisher không biết khi nào lưu bền | Có cửa sổ mất dữ liệu trước persistence |
| **Durable** | Persistent `2` | **Có** | Cấu hình phù hợp cho bảo vệ publish qua broker restart | Cần xem classic/quorum và giới hạn crash/power loss |
| **Quorum durable** | Persistent `2` | Có | Confirm gắn với quorum replicated acceptance | Bảo đảm mạnh hơn khi majority còn an toàn |
| **Durable** | Persistent `2` | Có nhưng **không binding** | Không có queue đích | Return/AE cần được xử lý, ACK không đủ |
| **Durable** | Persistent `2` | Có nhưng consumer `autoAck=true` | Broker lưu được, consumer vẫn có thể làm mất nghiệp vụ | Consumer ACK/idempotency là lớp riêng |

Bảng mô tả **semantics** chứ không phải phép thử storage thực tế cho mọi phiên bản. Đừng coi một lần restart sạch sẽ là bằng chứng hệ thống chịu được mọi sự cố.

## 8. Khi nào nên dùng classic, khi nào nên dùng quorum?

| Tiêu chí | Classic queue | Quorum queue |
| --- | --- | --- |
| Durability của queue | Hỗ trợ `durable=true` | Durable theo thiết kế |
| Lưu trữ | Disk-backed với semantics classic | Replicated log/consensus |
| Khả năng sống qua node chết | Một classic queue thông thường không tự nhân bản để HA | Thiết kế chịu lỗi khi đủ quorum replicas |
| Confirm | Chịu ảnh hưởng disk persistence và queue state | Sau khi quorum replicas chấp nhận publication |
| Latency/tài nguyên | Có thể nhẹ hơn theo workload | Thường tốn disk/network và confirm latency hơn |
| Message priority và một số queue features | Khác theo phiên bản | Có giới hạn/đặc điểm riêng |
| Tạm thời/exclusive | Phù hợp hơn cho queue session | Không phù hợp |
| Delivery limit, poison messages | Phụ thuộc policy/cơ chế | Có delivery-count/limit và DLX semantics riêng |

### 8.1. Ví dụ tạo quorum queue

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");

channel.queueDeclare(
    "orders.created.quorum",
    true,   // durable
    false,  // non-exclusive
    false,  // non-autoDelete
    args
);
~~~

Cần import `java.util.Map` và `java.util.HashMap`. Quorum queue type là một phần hợp đồng khai báo; không thể đổi tại chỗ queue classic đã tồn tại bằng cách redeclare cùng tên với arguments khác.

### 8.2. Số replica và majority

Trong cluster quorum queue 3 thành viên, một message được publisher confirm sau khi được quorum chấp nhận theo cơ chế queue. Nếu **đa số thành viên** bảo toàn dữ liệu, RabbitMQ thiết kế quorum queue để không làm mất những message đã confirmed.

Tuy nhiên:

- Không có bảo đảm tương tự cho **unconfirmed** messages.
- Chỉ chạy một RabbitMQ node không tạo node-failure tolerance chỉ vì queue type là quorum.
- Nếu cluster không có đủ quorum, tính sẵn sàng publish/consume có thể suy giảm.
- Replica và disk tốt không thay thế backup, DR plan và chống xóa dữ liệu do con người.

## 9. Các mốc an toàn của một publication

~~~mermaid
sequenceDiagram
    participant APP as Order Service
    participant DB as Business DB / outbox
    participant BR as RabbitMQ
    participant Q as Durable queue
    participant C as Consumer

    APP->>DB: Commit order + outbox(evt-101)
    APP->>BR: basic.publish persistent, mandatory
    BR->>Q: Route và lưu theo queue type
    Q-->>BR: Queue accepted
    BR-->>APP: Publisher confirm ACK
    APP->>DB: Mark outbox SENT theo policy
    Q-->>C: basic.deliver
    C->>DB: Inbox transaction + business update
    C->>BR: Consumer ACK sau commit
~~~

Trong tình huống bình thường:

1. **DB commit + outbox** giúp không mất event trước khi gửi.
2. **Durable exchange/queue và persistent message** xác định cơ chế lưu tại broker.
3. **Publisher confirm** cho biết broker nhận trách nhiệm với publish.
4. **Mandatory return** kiểm tra trường hợp thiếu route (nếu bắt buộc).
5. **Consumer manual ACK** tránh xóa delivery trước khi nghiệp vụ xử lý.
6. **Inbox/idempotency** giảm rủi ro xử lý lặp khi publisher retry hoặc consumer redelivery.

Không có một transaction AMQP duy nhất bao trùm tất cả sáu điểm.

## 10. Java Client: publisher durable + persistent + confirms

Ví dụ **tự chứa** dưới đây dùng Java 11+ với artifact Maven `com.rabbitmq:amqp-client`. RabbitMQ lab ở `localhost:5672`, user/password được cấp qua biến môi trường.

Chương trình:

- Khai báo durable direct exchange và durable work queue.
- Bind `order.created`.
- Bật confirm mode và mandatory return callback.
- Đặt `deliveryMode=2`.
- Publish một event có ID ổn định.
- Đợi broker confirm trong deadline.
- Không xóa sự kiện gốc khi không có confirm.

### 10.1. Mã Java

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class DurablePublisherLab {

    private static final String EXCHANGE = "lab.orders.events";
    private static final String QUEUE = "lab.orders.created";
    private static final String ROUTING_KEY = "order.created";

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");

        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("durable-publisher-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                QUEUE, true, false, false, null);
            channel.queueBind(
                QUEUE, EXCHANGE, ROUTING_KEY);

            // Tách việc phát hiện unroutable khỏi confirm.
            channel.addReturnListener(returned -> {
                System.err.println(
                    "RETURN code=" + returned.getReplyCode()
                    + " key=" + returned.getRoutingKey()
                    + " messageId=" +
                    returned.getProperties().getMessageId());
            });

            channel.confirmSelect();

            // Với real outbox, ID sinh khi tạo logical event,
            // và phải được giữ NGUYÊN khi retry cùng event.
            String eventId = "evt-" + UUID.randomUUID();

            byte[] body =
                ("{\"eventId\":\"" + eventId + "\"," +
                 "\"orderId\":\"O-1001\"}")
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)  // PERSISTENT
                    .build();

            channel.basicPublish(
                EXCHANGE,
                ROUTING_KEY,
                true,       // mandatory
                properties,
                body
            );

            // Lab sync confirm để minh họa: production
            // throughput cao nên dùng async confirms/batch.
            channel.waitForConfirmsOrDie(10_000);

            System.out.println(
                "BROKER_CONFIRMED eventId=" + eventId);
        }
    }
}
~~~

### 10.2. Phân tích từng dòng quan trọng

| Code | Vai trò |
| --- | --- |
| `exchangeDeclare(..., true)` | Exchange durable, cần cho routing sau restart |
| `queueDeclare(..., true, false, false, null)` | Queue durable, không exclusive/auto-delete |
| `queueBind(...)` | Đường route cho key `order.created` |
| `deliveryMode(2)` | Message persistent |
| `confirmSelect()` | Bật confirms trên channel |
| `basicPublish(..., true, ...)` | Mandatory phát hiện thiếu queue đích qua return |
| `waitForConfirmsOrDie(10_000)` | Chờ ACK hoặc ném lỗi/timeout khi không được xác nhận như kỳ vọng |
| `messageId(eventId)` | Business event ID cho trace/idempotency |

**Giới hạn:** Chương trình dùng một publication và một queue; nếu topology bị thay đổi hoặc exchange có alternate route, việc chỉ nhìn dòng `BROKER_CONFIRMED` không đủ chứng minh queue nghiệp vụ đã nhận. Callback return được in log **chỉ cho mục đích demo**, production phải tương quan return/confirm theo publication ID và quyết định outbox status một cách tin cậy.

### 10.3. Vì sao không nên chờ confirm từng message trong production?

Nếu mỗi publish chờ một vòng mạng/disk, publisher không thể pipeline. RabbitMQ khuyến nghị async confirms hoặc batch confirms, đặc biệt với persistent messages mà broker flush disk theo lô.

Cần phân biệt:

- **Độ an toàn:** đợi broker confirm trước khi đánh dấu thành công.
- **Thông lượng:** có thể gửi nhiều publication in-flight, ghi pending map và xử lý callback bất đồng bộ.
- **Độ bền qua process crash của publisher:** cần durable outbox, không chỉ pending map trong RAM.

## 11. Java Client: consumer manual ACK để hoàn thiện luồng

Một message đã confirmed ở publisher **chưa có nghĩa** Inventory Service đã xử lý. Consumer cần ACK sau khi transaction nghiệp vụ hoàn tất.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class ManualAckConsumerLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("manual-ack-lab");
             Channel channel = connection.createChannel()) {

            channel.basicQos(5);
            channel.basicConsume(
                "lab.orders.created",
                false, // AMQP manual acknowledgement
                (consumerTag, delivery) -> {
                    long tag =
                        delivery.getEnvelope().getDeliveryTag();

                    try {
                        String json = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8);
                        // TODO: validate, process idempotently,
                        // commit business state trước ACK.
                        System.out.println("Received: " + json);

                        channel.basicAck(tag, false);
                    } catch (RuntimeException businessError) {
                        // Không lặp mãi trong queue:
                        // DLX phải được cấu hình nếu muốn giữ lỗi.
                        channel.basicNack(tag, false, false);
                    }
                },
                consumerTag -> System.err.println(
                    "Broker cancelled: " + consumerTag)
            );

            // Giữ process demo sống. Production dùng
            // lifecycle manager; không chờ vô hạn kiểu này.
            Thread.sleep(20_000L);
        }
    }
}
~~~

Mẫu trên minh họa consumer đơn giản, **chưa triển khai transaction/idempotency và DLX**. Trong thực tế:

- Không dùng AMQP `autoAck=true` cho nhiệm vụ cần bảo đảm.
- ACK **sau** commit nghiệp vụ hoặc sau khi lưu bền yêu cầu xử lý.
- Nếu connection chết sau commit nhưng trước khi broker nhận ACK, message có thể **redeliver**.
- Dùng `eventId` + unique inbox record hoặc operation idempotency, không dựa vào `deliveryTag`.
- Không NACK một delivery nếu `basicAck` đã được gửi nhưng gặp exception mà không rõ broker đã nhận chưa.

## 12. Async publisher confirms cho thông lượng cao

Java Client hỗ trợ:

~~~java
channel.confirmSelect();

channel.addConfirmListener(
    (seq, multiple) -> handleConfirm(seq, multiple, true),
    (seq, multiple) -> handleConfirm(seq, multiple, false)
);
~~~

Khi gửi, lấy publisher sequence number trước:

~~~java
long seq = channel.getNextPublishSeqNo();
pending.put(seq, eventId);
channel.basicPublish(exchange, key, props, body);
~~~

Nếu `multiple=false`, confirm chỉ áp dụng cho một sequence. Nếu `multiple=true`, nó áp dụng cho **mọi entry còn pending có sequence ≤ seq**, bao gồm seq hiện tại.

### 12.1. Vì sao cần pending map?

~~~text
Pending:
  seq=100 -> evt-A
  seq=101 -> evt-B
  seq=102 -> evt-C
  seq=103 -> evt-D

Broker confirm: ACK(seq=102, multiple=true)

Đã ACK:
  evt-A, evt-B, evt-C

Còn pending:
  seq=103 -> evt-D
~~~

Dùng `ConcurrentSkipListMap<Long, Pending>` và `headMap(seq,true)` để xử lý dải inclusive. **Không coi một ACK callback theo dải là chỉ một publication được xác nhận.**

### 12.2. ACK/NACK callback không phải nơi retry

Callback nên:

1. Tìm đúng publication(s) trong pending map.
2. Ghi nhận ACK/NACK, duration, attempt ID.
3. Xóa pending entry và giải phóng một in-flight slot cho mỗi publication.
4. Gửi outcome cho retry/outbox coordinator bằng handoff giới hạn.
5. Trả về nhanh; không gọi DB/network blocking hay `basicPublish` trực tiếp trong callback.

Nếu channel mất kết nối với pending entries chưa confirm, kết quả là **UNKNOWN**; có thể broker đã nhận message nhưng confirm thất lạc. Retry phải giữ logical event ID và consumer phải idempotent.

### 12.3. Không dùng sequence toàn cục

Publisher sequence number có phạm vi **channel**, nên hai channels có thể cùng có `seq=1`. Pending map phải gắn với channel identity/generation. Với Spring RabbitTemplate, dùng `CorrelationData` để không tự quản lý cached channel sequences.

## 13. Spring Boot: cấu hình persistence và correlated confirms

Với `spring-boot-starter-amqp`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 5
~~~

Các ý nghĩa:

- `publisher-confirm-type=correlated`: bật publisher confirms gắn với `CorrelationData`.
- `publisher-returns=true`: hỗ trợ callback nhận returned messages.
- `template.mandatory=true`: yêu cầu return khi không có queue route phù hợp (trong trường hợp áp dụng).
- `acknowledge-mode=auto` của Spring listener container: ACK **sau khi handler thành công** theo policy; **khác** AMQP `autoAck=true`.
- `prefetch=5`: giới hạn số delivery chờ ACK theo consumer và broker semantics.

**Không commit mật khẩu thật vào Git.** Cấu hình lab dùng credentials mẫu; production cần secrets, TLS và quyền tối thiểu theo virtual host.

## 14. Spring AMQP: khai báo durable topology

Ví dụ durable exchange và queue bằng Spring configuration:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DurableOrderTopology {

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange(
            "lab.orders.events", true, false);
    }

    @Bean
    Queue orderQueue() {
        return new Queue(
            "lab.orders.created", true, false, false);
    }

    @Bean
    Binding orderCreatedBinding(
            DirectExchange orderExchange, Queue orderQueue) {
        return BindingBuilder.bind(orderQueue)
            .to(orderExchange)
            .with("order.created");
    }
}
~~~

`new Queue(name, true, false, false)` lần lượt là `durable`, `exclusive`, `autoDelete`. Không tự khai báo queue cùng tên với type/arguments khác bản hiện hành; RabbitMQ có thể trả `PRECONDITION_FAILED`.

Trong Spring Boot, RabbitAdmin có thể tự khai báo các bean topology khi ứng dụng có connection và quyền tương ứng. Trên production, nên thống nhất **một chủ sở hữu topology** (IaC hoặc RabbitAdmin được quản trị), tránh mỗi service cấu hình lệch nhau.

## 15. Spring AMQP: persistent message và kết quả confirm

Một `RabbitTemplate` có thể gửi message persistent và kèm `CorrelationData` cho từng publication.

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

@Service
public class ReliableOrderEventPublisher {

    private final RabbitTemplate rabbit;

    public ReliableOrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public String publish(String eventId, String json) {
        String attemptId = UUID.randomUUID().toString();

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader("attempt-id", attemptId);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), props);

        CorrelationData correlation =
            new CorrelationData(attemptId);

        // Đăng ký callback trước send.
        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.println(
                    "UNKNOWN event=" + eventId
                    + " attempt=" + attemptId);
                return;
            }

            if (!confirm.isAck()) {
                System.err.println(
                    "NACK event=" + eventId
                    + " reason=" + confirm.getReason());
                return;
            }

            if (correlation.getReturn() != null) {
                System.err.println(
                    "RETURNED+ACK event=" + eventId
                    + " code=" +
                    correlation.getReturn().getReplyCode());
            } else {
                System.out.println(
                    "ACK_NO_RETURN event=" + eventId);
            }
        });

        rabbit.send(
            "lab.orders.events",
            "order.created",
            message,
            correlation
        );

        return attemptId;
    }
}
~~~

### 15.1. Điều code chứng minh — và không chứng minh

- Message có `deliveryMode=PERSISTENT`.
- Có một `CorrelationData` cho publish attempt và CompletableFuture nhận ACK/NACK.
- Nếu mandatory return được framework tương quan, `getReturn()` có thể chứa returned message.
- `eventId` là logical event ID; `attemptId` phân biệt các lần gửi cùng event.
- Method `publish(...)` **không đợi confirm đồng bộ**; dòng return attempt ID chỉ nói đã gọi send, **không** nói broker đã ACK.
- Callback chỉ in log, chưa cập nhật durable outbox. Production phải giữ event gốc và quản lý outcome/retry bền vững.
- `getReturn()==null` không chứng minh đúng queue nghiệp vụ đã nhận, đặc biệt nếu có alternate exchange.
- Nếu `rabbit.send(...)` ném lỗi, broker receipt có thể chưa chắc chắn; cần UNKNOWN/reconciliation khi không thể chứng minh chưa gửi.

### 15.2. Spring listener ACK là cơ chế riêng

~~~java
@RabbitListener(queues = "lab.orders.created")
public void handle(String json) {
    orderService.applyIdempotently(json);
    // Spring AUTO ACK khi handler thành công theo policy.
}
~~~

Đây là skeleton, cần component/service hợp lệ. Nếu listener offload sang thread pool rồi trả về ngay, Spring có thể ACK **trước khi công việc async hoàn tất** nếu không dùng đúng async listener semantics của framework. Hãy xử lý đồng bộ với transaction hoặc cấu hình manual/async acknowledgement thích hợp.

## 16. Mandatory returns: confirmed không có nghĩa đã vào queue

Dù đã cấu hình durable queue, persistent message và confirms, một publication vẫn có thể **không đến queue nào** khi exchange/routing key/binding không khớp.

~~~text
Exchange: orders.events (direct)
Binding:  order.created -> lab.orders.created

Publisher gửi key: order.created.v2
=> Không có binding khớp.
=> Broker có thể publisher-confirm ACK vì đã xử lý publish.
=> Nhưng không có message trong queue nghiệp vụ.
~~~

Khi việc định tuyến là bắt buộc, sử dụng `mandatory=true`:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created.v2",
    true, // mandatory
    persistentProperties,
    body
);
~~~

Đăng ký return callback để nhận `basic.return`, thường có `replyCode=312, replyText=NO_ROUTE`. Với unroutable mandatory publish, RabbitMQ gửi return **trước** publisher confirm. Một publication có thể đồng thời có **RETURNED + confirm ACK**; hai tín hiệu không mâu thuẫn.

### 16.1. Alternate exchange là trường hợp đặc biệt

Nếu exchange chính có **alternate exchange**, message không match binding chính có thể được route tới queue dự phòng mà không phát return. Điều đó **không chứng minh message đã vào queue nghiệp vụ**. Hãy theo dõi alternate queue, thống nhất hợp đồng routing và có quy trình replay.

### 16.2. Phân biệt “có queue” và “có consumer”

Một queue durable tồn tại, binding match nhưng **chưa có consumer** vẫn là đích routing hợp lệ. Publisher confirm và mandatory return không quan tâm consumer hiện có đang online hay không. Message có thể nằm Ready trong queue cho tới khi consumer khởi động.

## 17. TTL, max-length và policies có thể loại message đã confirmed

Durability không đồng nghĩa message tồn tại mãi. Broker có nhiều quy tắc điều tiết:

| Cơ chế | Điều gì có thể xảy ra? | Cần làm |
| --- | --- | --- |
| Message TTL | Message hết hạn trước khi consumer nhận | Chọn retention theo nghiệp vụ |
| Queue TTL | Queue không còn được sử dụng bị xóa | Kiểm tra policy của durable queue |
| Max-length / max-length-bytes | Message bị loại hoặc publish bị từ chối | Monitor queue depth/bytes |
| Overflow `drop-head` | Message cũ bị loại dù trước đó đã confirmed | Đánh giá nguy cơ mất event |
| Overflow `reject-publish` | Broker có thể gửi publisher NACK | Xử lý NACK, backpressure |
| Consumer ACK | Delivery bị xóa sau ACK | ACK chỉ sau business commit |
| DLX | Message lỗi/hết TTL được chuyển qua exchange khác | Đảm bảo topology đích và retention |
| Admin purge/delete | Xóa message hoặc queue | Phân quyền, audit, backup |

**Confirm ACK cho biết broker đã nhận trách nhiệm ở thời điểm xác nhận; không hủy bỏ TTL, overflow policy, quyền xóa của quản trị viên hay hành vi ACK của consumer.**

RabbitMQ policies/operator policies có thể được áp dụng bên ngoài arguments trong code. Khi production gặp mất message, hãy kiểm tra **effective policy** ở vhost/queue, không chỉ `queueDeclare` trong source.

## 18. Retry và dead-letter cũng cần bảo vệ độ bền

~~~mermaid
flowchart LR
    P["Publisher persistent + confirm"] --> E["Durable exchange"]
    E --> Q["Durable work queue"]
    Q --> C["Manual-ACK consumer"]
    C -->|"NACK requeue=false"| DX["Dead-letter exchange"]
    DX --> DQ["Durable DLQ"]
~~~

Khi consumer reject, message hết TTL hoặc vượt giới hạn tương ứng, RabbitMQ có thể chuyển message qua dead-letter exchange nếu queue được cấu hình DLX.

Nếu DLQ dùng để điều tra hoặc replay các lỗi quan trọng:

- DLX và DLQ phải tồn tại, có binding đúng và lifecycle ổn định.
- DLQ nên durable; retry/DLQ phải có retention phù hợp.
- Message phải mang delivery mode phù hợp nếu cần tồn tại sau restart ở queue đích.
- Giữ event ID, schema version, retry metadata và nguồn phát.
- Giám sát queue lỗi; không mặc định DLQ tự có consumer.
- Quy tắc retry phải giới hạn attempts và có backoff.

### 18.1. Requeue nóng không phải retry an toàn

~~~java
channel.basicNack(deliveryTag, false, true);
~~~

`requeue=true` có thể đưa message trở lại queue rất nhanh, gây vòng lặp khi consumer liên tục lỗi. Không dùng infinite requeue cho poison messages; dùng retry queue/DLX/delayed retry với giới hạn và DLQ.

### 18.2. Quorum dead-lettering và delivery mode

Quorum queues có khả năng at-least-once dead-lettering trong điều kiện cấu hình phù hợp, nhưng vẫn có thể tạo **duplicate tại queue DLX đích** khi lặp publish/confirm. RabbitMQ cũng giữ delivery mode của message khi dead-letter; nếu queue classic đích phải khôi phục message sau restart, publisher ban đầu nên đặt `deliveryMode=2`.

## 19. Consumer manual ACK và idempotency: lớp bảo vệ sau broker

Publisher confirm không chứng minh business transaction của consumer đã hoàn tất.

~~~text
T0 Publisher nhận confirm ACK.
T1 Consumer nhận delivery.
T2 Consumer ghi DB, COMMIT thành công.
T3 Consumer gửi ACK nhưng connection mất.
T4 Broker không thấy ACK và redeliver message.
T5 Consumer mới phải tránh làm lại side effect.
~~~

Do đó:

1. Dùng `autoAck=false` trong Java Client hoặc Spring ACK mode phù hợp.
2. Thực hiện nghiệp vụ và commit trước consumer ACK.
3. Nếu ACK bị mất, chấp nhận broker redeliver.
4. Dedupe theo **business event ID** hoặc operation ID, không theo delivery tag.
5. Phân loại lỗi tạm thời và lỗi dữ liệu; dùng retry/DLQ đúng chính sách.

### 19.1. `redelivered` cũng không đủ

Message do publisher gửi lần hai có thể được broker giao **lần đầu**, với `redelivered=false`, dù cùng logical event đã được xử lý trước đó. Cờ này chỉ nói về lịch sử delivery của broker message; nó không thay thế inbox table hoặc idempotent business operation.

## 20. Transactional outbox: bảo vệ từ database của producer đến RabbitMQ

Ba thành phần ở broker không giải quyết lỗi **DB đã commit nhưng producer chết trước khi publish**.

~~~text
Order API:
  BEGIN TRANSACTION
    INSERT order
    INSERT outbox(eventId=evt-42, status=NEW)
  COMMIT

Outbox dispatcher:
  đọc event NEW/RETRYABLE
  publish persistent vào durable topology
  theo dõi publisher confirm và basic.return
  nếu ACK + routing policy đạt -> mark SENT
  nếu NACK -> retry có backoff
  nếu timeout/connection lost -> UNKNOWN và reconcile
~~~

Ví dụ schema:

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

### 20.1. Vì sao outbox vẫn có thể publish duplicate?

Nếu broker nhận event và gửi publisher ACK nhưng process chết **trước khi mark outbox row SENT**, dispatcher khác có thể publish lại cùng event sau restart. Điều này bình thường trong mô hình at-least-once.

**Giữ nguyên `eventId` cho cùng logical event qua retry**, nhưng có thể tạo `attemptId` mới cho lần gửi riêng. Consumer phải dedupe bằng event ID ổn định, không dùng attempt ID hoặc redelivered flag.

## 21. Transactional inbox: chống trùng ở consumer

Cơ chế đơn giản với relational database:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Trong **cùng một DB transaction**:

1. Thử insert `(consumer_name, event_id)` có unique constraint.
2. Nếu đã tồn tại, bỏ qua side effect nghiệp vụ.
3. Nếu mới, cập nhật business state.
4. COMMIT transaction.
5. ACK delivery RabbitMQ **sau** commit.

Không dùng `SELECT exists` rồi làm side effect trước insert mà không có transaction/unique constraint; hai consumer có thể cùng chạy. ConsumerName/tenant scope phải đúng: Billing và Audit có thể cùng xử lý một event ở các queue riêng, đó không phải lỗi.

Nếu side effect là gọi **payment gateway/email API** ngoài DB, transaction inbox không tự bao trùm API. Cần idempotency key do API hỗ trợ, operation state và reconciliation.

## 22. Bảng sự cố thực tế khi kết hợp ba thành phần

| Sự cố | Kết quả có thể xảy ra | Biện pháp |
| --- | --- | --- |
| Broker restart bình thường | Durable queue và persistent message chưa ACK được khôi phục theo semantics queue | Durable + persistent |
| Queue non-durable + persistent message | Queue biến mất khi restart | Chọn durable queue |
| Durable queue + transient message | Queue còn, message bị loại trong recovery | Đặt `deliveryMode=2` |
| Publisher gọi publish nhưng chưa có confirm | Không biết broker đã nhận hay chưa | Confirms + outbox |
| Confirm ACK thất lạc | Broker có thể đã nhận event | UNKNOWN + idempotent retry |
| Broker ACK publication không route được | Message không tới business queue | Mandatory returns/AE monitoring |
| Consumer crash trước ACK | Message có thể redeliver | Manual ACK + idempotency |
| Consumer commit xong, ACK bị mất | Side effect có thể bị lặp | Inbox/operation ID |
| Queue TTL/overflow | Message được loại theo chính sách | Retention, DLX, backpressure |
| Classic host power loss | Một số confirmed messages có thể mất tùy sync/storage | Quorum, DR/replay |
| Quorum mất majority | Publisher confirm có thể chậm hoặc không tới | Majority health, retry/unknown |
| Docker volume bị xóa | Dữ liệu broker mất | Persistent volume, backup |
| Admin purge/delete | Message/queue bị xóa | RBAC, audit, recovery |
| Publisher retry cùng event | Hai publications có thể đều vào queue | Event ID ổn định + inbox |

Bảo đảm luôn gắn với **failure model cụ thể**, không phải một khẩu hiệu “bật durable là không mất”.

## 23. Lab với RabbitMQ Docker Compose có volume

Ví dụ `compose.yaml` cho môi trường **cục bộ**:

~~~yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: lab-password-change
    volumes:
      - rabbitmq-data:/var/lib/rabbitmq

volumes:
  rabbitmq-data:
~~~

Dùng image/tag đã được xác minh trong môi trường thực; credentials này chỉ là ví dụ lab, không dùng production. Volume `rabbitmq-data` giúp dữ liệu broker không biến mất chỉ vì container được tạo lại và volume vẫn tồn tại.

Khởi động:

~~~bash
docker compose up -d rabbitmq
docker compose ps
~~~

Đặt biến môi trường cho chương trình Java:

~~~bash
export RABBITMQ_USER=labuser
export RABBITMQ_PASSWORD=lab-password-change
~~~

Trên Windows PowerShell dùng cú pháp khai báo biến môi trường tương ứng. Đừng nhập mật khẩu thật vào code hay log.

**Không chạy `docker compose down -v` khi muốn giữ dữ liệu**, vì lệnh này xóa named volumes của Compose project. Thử nghiệm fault injection chỉ thực hiện trên vhost/broker disposable.

## 24. Lab A: xác minh durable + persistent + confirms sau restart

### 24.1. Bước thực hành

1. Khởi chạy broker bằng Compose.
2. Chạy `DurablePublisherLab` ở mục 10 để tạo durable exchange, queue, binding và publish persistent message.
3. Xác nhận publisher đã nhận confirm ACK.
4. **Chưa khởi chạy consumer** để message nằm Ready.
5. Ghi `messageId` cùng số Ready trước restart.
6. Restart broker.
7. Kiểm tra queue vẫn có mặt và message chưa ACK còn tồn tại.
8. Khởi chạy `ManualAckConsumerLab`, xử lý và ACK message.

Các lệnh tham khảo:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged
docker compose restart rabbitmq
docker compose exec rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged
~~~

Kiểm tra đúng virtual host. Nếu có message cũ từ lần chạy trước, hãy đối soát theo message ID, không giả định Ready count phải bằng 1.

### 24.2. Kỳ vọng và giới hạn

- Queue durable được khôi phục sau broker restart.
- Message persistent đã được broker xác nhận và chưa ACK được kỳ vọng tồn tại sau restart bình thường theo semantics queue.
- Khi consumer chạy, message được giao và có thể ACK.

Một lần `docker compose restart` **không chứng minh** an toàn trước power loss, OS crash, mất disk, xóa volume hoặc mất majority quorum. Đừng đưa kết luận về thảm họa chỉ dựa trên lab restart sạch.

## 25. Lab B: chứng minh transient message không được bảo vệ bởi durable queue

Tạo một **durable queue lab riêng**, không có consumer. Publish hai message:

~~~java
AMQP.BasicProperties transientProps =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(1)
        .messageId("evt-transient")
        .build();

AMQP.BasicProperties persistentProps =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .messageId("evt-persistent")
        .build();
~~~

Cả hai dùng cùng exchange/binding hợp lệ, publisher confirm enabled. Thực hiện:

1. Publish transient event và chờ confirm.
2. Publish persistent event và chờ confirm.
3. Ghi queue Ready count và message IDs.
4. Restart broker khi không có consumer.
5. Đọc những message còn tồn tại trong queue.

Theo RabbitMQ queue recovery semantics, **message transient sẽ bị loại trong recovery**, còn message persistent đã confirmed có thể được khôi phục nếu dữ liệu/queue storage đáp ứng điều kiện. Việc transient message đôi khi cũng được lưu xuống đĩa trước restart **không** biến nó thành persistent.

Nếu kết quả khác, kiểm tra policy TTL/overflow, queue type, DLX, vhost, volume và thời điểm consumer ACK; không tự suy ra broker có bug chỉ từ một lần test.

## 26. Lab C: mất confirm và publish lại với event ID ổn định

Để minh họa cửa sổ bất định:

1. Dùng một durable queue với persistent messages và confirms.
2. Publish event `evt-unknown`, rồi mô phỏng kết nối mất trước khi callback confirm đến.
3. Outbox giữ event ở trạng thái `UNKNOWN`, **không kết luận broker chắc chắn chưa nhận**.
4. Khởi tạo connection/channel mới và retry cùng `eventId` theo policy.
5. Consumer test có inbox unique event ID để chặn side effect lặp.
6. Đối chiếu publisher attempts, consumer delivery và inbox conflict logs.

Việc mất confirm trên mạng là bất định theo timing; unit test của outbox state machine có thể mô phỏng tình huống này xác định hơn so với cố cắt kết nối đúng một mili giây.

### 26.1. Lab D: sai binding và mandatory return

1. Direct exchange bind `order.created`.
2. Publisher gửi `order.created.v2` với `mandatory=true`.
3. Quan sát `basic.return` và publisher confirm ACK có thể cùng xuất hiện.
4. Kiểm tra message không vào queue nghiệp vụ.
5. Tạo binding hợp lệ rồi publish lại với cùng logical event ID.
6. Nếu có AE, kiểm tra alternate queue trước khi khẳng định không có đích nhận.

## 27. Hiệu năng: async confirms và giới hạn pending

Publisher confirms không bắt buộc phải chờ đồng bộ sau **từng message**. Với throughput cao, broker có thể gom nhiều disk operations; asynchronous confirms giúp publisher gửi nhiều publication đang in-flight.

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| `waitForConfirmsOrDie` sau mỗi publish | Dễ hiểu, dễ lab | Throughput thấp vì nhiều lần chờ |
| Publish batch rồi chờ confirms | Ít round-trip hơn | Cần quản lý batch và lỗi từng event |
| Async confirm listeners | Throughput tốt | Pending map/correlation và concurrency |
| Spring `CorrelationData` future | Framework quản lý cached channels | Cần quản lý outcome/outbox |
| Outbox + async confirms | Có nguồn event bền vững qua publisher crash | Phức tạp hơn nhưng đáng tin cậy hơn |

Ví dụ publisher gửi 8.000 message/giây mà broker chỉ confirm 5.000 message/giây trong một phút: pending có thể tăng khoảng **180.000 entries** nếu không giới hạn.

Cần đặt:

- Giới hạn `maxInflightMessages`.
- Giới hạn bytes payload/reference trong RAM.
- Timeout/UNKNOWN handling và backoff.
- Callback nhẹ, không truy vấn DB hoặc retry ngay.
- Metrics confirm p95/p99, pending count, blocked connection, memory/disk alarms.
- Kiểm tra quorum replica/leader và disk I/O nếu confirm latency tăng.

**Không cố tăng pending limit vô hạn** để che việc broker/consumer chậm; cần backpressure và capacity planning.

## 28. Bảo mật và vận hành cụm

### 28.1. Permissions và tài khoản

- Publisher có quyền `write` trên exchange cần thiết, không dùng tài khoản administrator mặc định.
- Consumer có quyền `read` queue cần thiết.
- Provisioner/topology owner có quyền `configure` theo phạm vi cụ thể.
- Phân tách virtual hosts khi cần isolation.
- Sử dụng TLS ngoài môi trường tin cậy.
- Đừng log đầy đủ message bodies, token, PII hoặc secrets vào callback return/NACK.
- Audit thao tác purge, delete queue/exchange, đổi binding/policy/DLX.

### 28.2. Cluster nhiều node không tự replicates mọi classic queue

Một RabbitMQ cluster có nhiều nodes **không tự khiến classic queue thông thường được nhân bản lên mọi node**. Muốn chịu lỗi node, phải chọn queue type/topology replication phù hợp, thường là quorum queue với số replica và majority đúng thiết kế.

### 28.3. Disk, backup và RPO

Durable/persistent/confirms không thay thế:

- Disk/volume bền vững và thông số storage được kiểm chứng.
- Theo dõi disk alarm, free space, I/O latency, blocked connections.
- Backup/recovery và replay từ outbox/source of truth.
- Thử nghiệm failover, network partitions, node loss theo queue type.
- Phân tích RPO/RTO của nghiệp vụ.

Nếu yêu cầu chịu **mất điện đột ngột** hoặc lỗi đồng thời nhiều nodes, cần thiết kế mạnh hơn một classic queue đơn node với confirms.

## 29. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Queue mất sau restart | Không durable, exclusive/auto-delete, volume mất | Queue flags, container volume |
| Queue còn nhưng message mất | Transient mode, TTL, overflow, ACK, purge | Delivery mode, policies, consumer logs |
| Publisher ACK nhưng không có message trong business queue | Unroutable/AE, consumer đã ACK, TTL | Routing, returns, queue metrics |
| Publisher không nhận ACK | Broker chậm, connection loss, quorum unavailable | Confirms latency, cluster/disk logs |
| Publish bị `PRECONDITION_FAILED` | Topology redeclare không tương thích | Queue type/durable/arguments |
| `312 NO_ROUTE` | Binding không khớp | Exchange/routing key/vhost |
| Consumer xử lý trùng | Lost consumer ACK hoặc publisher retry | Event IDs, inbox, outbox |
| Quorum queue không confirm | Mất majority hoặc leader issues | Replica status, partitions |
| DLQ không giữ message | DLX route sai, TTL, transient delivery mode | DLX/queue config |
| Classic confirmed message mất sau host crash | Fsync/storage guarantee khác quorum | Queue type, disk, recovery plan |
| Disk đầy, publisher bị block | Resource alarms | Free space, memory, flows |
| Event ở outbox nhưng chưa publish | Dispatcher/retry/outbox state bị kẹt | Outbox oldest age, worker logs |

### 29.1. Runbook điều tra

1. Tìm business event ID tại nguồn/outbox.
2. Xem publisher exchange, routing key, delivery mode và attempt IDs.
3. Kiểm tra confirm ACK/NACK/UNKNOWN và mandatory returns.
4. Kiểm tra đúng vhost, binding, alternate exchange.
5. Kiểm tra queue durable/type, Ready/Unacked, TTL/max-length/DLX.
6. Kiểm tra consumer manual ACK, redelivery, inbox record.
7. Kiểm tra cluster replicas, disk/memory alarms, recent restart.
8. Chỉ replay từ nguồn bền vững sau khi kiểm tra idempotency và hậu quả duplicate.

## 30. Câu hỏi ôn tập

1. Durable queue giữ metadata nào qua broker restart?
2. Vì sao persistent message ở queue non-durable không đủ?
3. Vì sao durable queue có message transient vẫn có nguy cơ mất message sau restart?
4. Cờ `deliveryMode=2` nằm ở queue arguments hay BasicProperties?
5. Vì sao phải khai báo exchange durable?
6. Publisher confirm ACK là xác nhận của broker hay consumer?
7. Khi nào broker có thể ACK một publication không route được?
8. Cần thêm cờ/callback nào để phát hiện unroutable?
9. Alternate exchange ảnh hưởng gì đến việc không thấy basic.return?
10. Vì sao RabbitMQ 4.x có thể ghi transient message xuống đĩa mà vẫn loại nó khi recovery?
11. Vì sao confirmed classic message chưa phải cam kết chống mất điện hoàn toàn?
12. Quorum queue với ba replica cần majority như thế nào?
13. Nếu publisher mất connection trước ACK, nên ghi outcome gì?
14. Retry sau UNKNOWN có thể tạo duplicate như thế nào?
15. Khi consumer commit DB nhưng mất ACK, chuyện gì xảy ra?
16. Tại sao `redelivered=false` vẫn có thể là event trùng nghiệp vụ?
17. TTL/overflow tác động thế nào tới message đã confirmed?
18. Tại sao DLQ durable còn cần quan tâm delivery mode?
19. Transactional outbox giải quyết failure window nào?
20. Tại sao transactional inbox cần unique constraint?
21. Vì sao Spring `publisher-confirm-type=correlated` đi với `CorrelationData`?
22. Khi nào nên batch/async confirms thay sync từng message?
23. Cluster nhiều node có tự replicates classic queue không?
24. Vì sao lab restart sạch không chứng minh chịu power loss?
25. Với incident “event mất”, cần đối chiếu những nguồn dữ liệu nào?

## 31. Checklist production

- [ ] Exchange và queue quan trọng được khai báo durable.
- [ ] Queue không exclusive/auto-delete ngoài ý muốn.
- [ ] Mỗi event quan trọng có deliveryMode=PERSISTENT.
- [ ] Publisher confirms enabled; kết quả ACK/NACK/UNKNOWN được xử lý.
- [ ] Unroutable mandatory returns/alternate queue được giám sát nếu cần route.
- [ ] Không đánh dấu outbox SENT chỉ vì basicPublish không ném exception.
- [ ] Không đánh dấu outbox SENT khi return cho biết không tới queue hợp đồng.
- [ ] Business event ID ổn định qua retry; attempt ID riêng cho từng lần gửi.
- [ ] Có transactional outbox hoặc nguồn event bền vững tương đương.
- [ ] Consumer ACK chỉ sau commit; có idempotency/inbox.
- [ ] Có retry/backoff/DLQ và giới hạn poison messages.
- [ ] TTL, max-length, overflow và retention được đánh giá rõ.
- [ ] Có limits cho in-flight confirms count/bytes.
- [ ] Có giám sát pending, confirm latency, NACK, return, outbox age.
- [ ] Broker data nằm trên persistent volume; có backup/recovery plan.
- [ ] Quorum replica count và cluster majority đáp ứng failure model.
- [ ] Quyền configure/write/read theo nguyên tắc tối thiểu; dùng TLS/secrets.
- [ ] Đã thực hành persistent vs transient, restart, lost confirm, duplicate.
- [ ] Đã kiểm tra docs/API RabbitMQ và Spring AMQP đúng phiên bản.
- [ ] Có diễn giải giới hạn cam kết với power loss và operator mistakes.

## 32. Tổng kết

**Durable queue + persistent message + publisher confirms** là bộ ba nền tảng giúp giảm rủi ro mất message khi RabbitMQ cần restart:

1. **Durable queue**: cấu hình để queue tồn tại sau broker restart.
2. **Persistent message**: đánh dấu message cần khôi phục theo semantics queue; phải đặt `deliveryMode=2` cho publication.
3. **Publisher confirms**: broker cho publisher biết khi nào nó đã nhận trách nhiệm; thiếu confirm là tình huống **UNKNOWN**, không tự mặc định thất bại.
4. **Durable exchange, binding và mandatory returns**: cần đường định tuyến đúng, không chỉ storage đúng.
5. **Consumer manual ACK và idempotency**: bảo vệ nghiệp vụ khi consumer redelivery hoặc publisher retry.
6. **Outbox/inbox, DLX, quorum queue, backpressure, monitoring và disaster recovery**: đưa cơ chế AMQP thành hệ thống bền vững end-to-end.

Không thể khẳng định “bật cả ba thì không bao giờ mất message”. Cần nêu điều kiện về broker version, queue type, storage/fsync, routing, TTL/overflow, cluster majority, dữ liệu source và thời điểm consumer ACK. Một thiết kế đáng tin cậy luôn biết **failure window nào còn mở và cách phục hồi nó**.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Queues và Durability](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Time-To-Live](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — How Are The Messages Stored? Not in Memory! (2025)](https://www.rabbitmq.com/blog/2025/01/17/how-are-the-messages-stored)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliable Publishing with Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [Spring AMQP — RabbitTemplate Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Connection and Publisher Confirm Settings](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)

