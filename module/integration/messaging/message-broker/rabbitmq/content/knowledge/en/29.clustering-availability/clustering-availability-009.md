# Dừng một node, mất leader và hành vi quan sát từ client trong RabbitMQ

## Mục tiêu bài học

Một cluster RabbitMQ gồm nhiều node có thể tiếp tục phục vụ khi một node bị dừng, nhưng **không phải mọi thành phần đều chuyển đổi tức thì và không phải mọi queue đều có bản sao dữ liệu**. Trong lúc failover, ứng dụng Java hoặc Spring AMQP có thể thấy kết nối TCP bị mất, publisher confirm đến chậm, consumer tạm ngừng nhận message hoặc cùng một message được giao lại.

Bài học thuộc chương **Cụm và tính sẵn sàng** của module RabbitMQ về hệ thống nhắn tin bất đồng bộ. Kiến thức liên quan trực tiếp đến exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter và quorum queue.

Sau bài này, bạn có thể:

1. Phân biệt **node nhận kết nối client**, **node chứa queue leader**, **replica follower** và **đa số (quorum)**.
2. Dự đoán điều gì xảy ra khi dừng một node follower, dừng node leader, hoặc mất số node khiến queue không còn quorum.
3. Giải thích hành vi client: kết nối bị đóng, tự kết nối lại, publish chậm/nack/timeout, consumer tạm ngừng nhận, redelivery và delivery tag.
4. Thực hiện bài kiểm thử planned maintenance trong môi trường staging bằng các bước có kiểm soát và lệnh kiểm tra chính xác.
5. Xây dựng publisher/consumer Java hoặc Spring AMQP chịu được failover mà vẫn bảo đảm dữ liệu nghiệp vụ không bị xử lý sai.

> **Phạm vi:** Ví dụ minh họa cluster RabbitMQ 4.x gồm ba node. Các hành vi cụ thể còn phụ thuộc phiên bản, loại queue/stream, quorum replica placement, cách tạo kết nối và thời điểm node bị dừng. “Tự phục hồi” không đồng nghĩa “exactly-once processing” hoặc “không có gián đoạn”.

## 1. Ba vai trò khác nhau trong một luồng AMQP

Giả sử ứng dụng đơn hàng dùng vhost `orders-prod`, direct exchange `orders.events` và quorum queue `orders.created.q` với ba replica trên node A, B, C:

```text
                       Client Java/Spring AMQP
                 publisher             consumer
                     |                     |
             TCP/AMQP tới B        TCP/AMQP tới C
                     |                     |
    +----------------+---------------------+-------------------+
    |                  RabbitMQ cluster                       |
    |                                                           |
    |   Node A                 Node B                 Node C      |
    |   [leader của Q] <-----> [follower của Q] <-----> [follower] |
    |       ^                         ^                    ^      |
    |       +----- Erlang distribution + replication -----+      |
    |                                                           |
    +-----------------------------------------------------------+
         Q = orders.created.q, loại quorum, replicas A/B/C
```

**Điểm dễ nhầm:** publisher kết nối vào **B** nhưng queue leader của `orders.created.q` lại nằm trên **A**. Consumer kết nối vào **C** nhưng delivery của quorum queue vẫn được leader điều phối. Client thông thường không phải chủ động kết nối trực tiếp tới đúng node chứa leader: RabbitMQ định tuyến các thao tác qua các node trong cluster.

| Khái niệm | Chức năng | Khi node bị dừng |
| --- | --- | --- |
| **Node nhận kết nối (connection node)** | Giữ socket TCP, connection và channel AMQP của ứng dụng | Nếu node này ngừng chạy hoặc listener bị đóng, client phải **kết nối lại** node khác |
| **Quorum queue leader** | Dẫn dắt các thao tác enqueue, delivery và đồng thuận của queue | Các follower có thể **bầu leader mới** nếu còn đa số replica liên lạc |
| **Quorum queue follower** | Giữ bản sao trạng thái/log và tham gia bỏ phiếu | Mất một follower có thể ít ảnh hưởng đến client nếu queue vẫn còn leader và quorum |
| **Cluster metadata** | Exchange, binding, vhost, users, queue definitions... | Việc một node vẫn reachable không bảo đảm mọi queue đang sẵn sàng phục vụ |
| **Client library** | Phát hiện lỗi TCP/heartbeat, khôi phục connection/channel/consumer tùy cấu hình | Có thể tự phục hồi hạ tầng kết nối, **không tự giải quyết message chưa có publisher confirm** |

Trong RabbitMQ, **mỗi quorum queue là một nhóm replica riêng**. Không được lấy số node còn sống trong *toàn cluster* thay cho số replica còn sống của *queue cụ thể*.

## 2. Leader election và điều kiện đa số của quorum queue

Quorum queue dùng cơ chế đồng thuận dựa trên **Raft**. Với nhóm có `N` replica, số replica phải đồng ý tối thiểu là:

```text
majority(N) = floor(N / 2) + 1

N = 1 -> cần 1, chịu được 0 replica mất
N = 3 -> cần 2, chịu được 1 replica mất
N = 5 -> cần 3, chịu được 2 replica mất
```

Một cluster ba node có **quorum queue ba replica A/B/C** thường chịu được **một node hỏng** mà queue vẫn tiếp tục hoạt động sau khi leader mới được bầu nếu cần. Nhưng nếu queue chỉ có **một replica**, việc cluster có ba node sẽ không tự tạo thêm khả năng chịu lỗi cho queue đó.

### 2.1. Dừng follower, leader vẫn sống

Ví dụ: leader ở A, follower B và C, client kết nối A hoặc C. Khi **B ngừng chạy**:

- Queue có thể tiếp tục nhận publish và phục vụ consumer vì A và C còn đa số (`2/3`).
- **Không cần leader election** nếu A vẫn là leader và mạng giữa A/C bình thường.
- Client có TCP connection đến B bị ngắt; client khác kết nối A/C có thể không thấy mất socket.
- Các message được xác nhận bởi publisher confirm khi đã đạt điều kiện an toàn của quorum queue sẽ tiếp tục được bảo vệ theo bảo đảm của cơ chế quorum.
- Khi B trở lại, replica có thể đồng bộ phần log còn thiếu. Không có gì bảo đảm client thấy hiệu năng hoàn toàn không đổi trong lúc chỉ còn hai replica.

### 2.2. Dừng leader, còn đa số: có thể bầu leader mới

Ví dụ: leader A ngừng chạy; B và C vẫn kết nối được. Raft phát hiện leader mất và tiến hành election. Trong khoảng chưa có leader:

- **Publish/ghi mới có thể bị trì hoãn, tạm từ chối hoặc nhận `basic.nack`** tùy thời điểm và đường đi của message.
- **Quorum queue tạm ngừng giao message mới cho consumer** cho đến khi leader mới sẵn sàng.
- Một số consumer acknowledgements và publish operations có thể được giữ lại rồi chuyển tiếp khi leader mới xuất hiện; không nên suy ra cứ mất leader là mọi thao tác đều lỗi lập tức.
- Nếu client socket kết nối tới **B hoặc C** còn sống, nó có thể **giữ nguyên TCP connection và channel**, nhưng các thao tác qua leader cũ vẫn bị ảnh hưởng.
- Nếu client socket kết nối trực tiếp tới **A** (node đã dừng), socket sẽ ngắt; client cần phục hồi connection trên B/C và đăng ký lại các consumer nếu thư viện hỗ trợ.
- Sau khi bầu leader mới, hệ thống phục vụ trở lại; thường mất vài giây trong điều kiện thuận lợi nhưng **không có SLA cố định**, phụ thuộc tải, mạng, disk và cấu hình.

```mermaid
sequenceDiagram
    participant P as Publisher (TCP tới B)
    participant B as Node B (follower)
    participant A as Node A (leader)
    participant C as Node C (follower)
    participant U as Consumer (TCP tới C)
    P->>B: basic.publish (message M)
    B->>A: Chuyển yêu cầu cho leader
    Note over A: Node A ngừng hoạt động
    Note over B,C: Phát hiện leader mất, bầu leader mới nếu đủ quorum
    Note over U,C: Consumer quorum queue tạm không nhận delivery mới
    C-->>B: B/C xác lập leader mới
    B-->>P: confirm trễ / nack / timeout (tùy trạng thái M)
    Note over P: Nếu M chưa có confirm: kết quả có thể không rõ
    C-->>U: Tiếp tục delivery; message chưa ack có thể được giao lại
```

**Không đồng nhất sự kiện mất leader với sự kiện mất kết nối AMQP.** Connection đang mở trên B có thể không ngắt khi leader A mất; trái lại, connection trên A bắt buộc phải được mở lại ở node khác, dù queue leader đã chuyển đi trước đó.

### 2.3. Mất quorum: không thể tự “bầu leader bằng mọi giá”

Nếu chỉ còn **một trong ba replica A/B/C** online, nhóm không có đa số (`1/3 < 2/3`). Quorum queue không thể tiếp tục các thao tác cần đồng thuận. Dù ứng dụng kết nối thành công tới một RabbitMQ node còn sống, thao tác publish/consume trên queue đó vẫn có thể bị chặn hoặc thất bại.

Đây là cơ chế **ưu tiên nhất quán và an toàn dữ liệu**, không phải lỗi cần sửa bằng cách cho phía thiểu số ghi tiếp. Khôi phục replica/quorum hoặc thực hiện quy trình phục hồi đã được chuẩn bị; không xóa/reset node tùy tiện.

### 2.4. Khi node cũ trở lại

Replica A có thể gia nhập lại nhóm và bắt kịp log của leader mới. **Leader không nhất thiết tự chuyển về A** chỉ vì A là leader trước khi hỏng. Khi triển khai rolling upgrade hoặc chuyển tải, leader có thể lệch phân bố; operator có thể đánh giá cần rebalance sau khi cluster đã ổn định.

## 3. So sánh hành vi theo loại queue/stream

| Tài nguyên | Nếu node chứa queue leader hoặc dữ liệu ngừng | Điều client có thể thấy | Ý nghĩa dữ liệu |
| --- | --- | --- | --- |
| **Classic queue (RabbitMQ 4.x)** | Classic queue **không có replica nội dung** theo mặc định; queue phụ thuộc vào node giữ dữ liệu | Queue có thể không phục vụ cho đến khi node trở lại, dù AMQP connection sang node khác vẫn thông | Cluster không tự nhân bản message classic queue; `durable` chỉ liên quan lưu bền trên node lưu dữ liệu |
| **Quorum queue, còn đa số** | Raft bầu leader mới nếu leader mất; nếu follower mất thì có thể không cần election | Pause delivery, confirm trễ/nack, rồi phục hồi; socket có thể giữ nguyên hoặc bị ngắt tùy node client kết nối | Message **đã được confirm** được bảo vệ theo điều kiện quorum; message chưa confirm có trạng thái bất định |
| **Quorum queue, mất đa số** | Không thể bầu leader/commit an toàn | Publisher/consumer không tiếp tục thao tác cần quorum, dù một số broker node vẫn mở port AMQP | Không ép phía thiểu số ghi; phải khôi phục quorum |
| **Stream, còn đa số** | Leader stream được bầu lại; producer writes tạm gián đoạn | Producer có thể trễ/thất bại tạm thời; consumer có khả năng đọc dữ liệu đã được replicate từ replica còn truy cập được | Semantics offset/retention khác queue; kiểm tra stream client riêng |
| **Temporary/exclusive/auto-delete queue** | Gắn với connection/owner hoặc quy tắc xóa riêng | Có thể bị xóa và cần tạo lại sau mất connection | Không thiết kế lưu message bền qua failover bằng queue tạm |

**Không dùng mô hình HA classic mirrored queues từ tài liệu cũ để áp dụng nguyên xi cho RabbitMQ 4.x:** cơ chế classic queue mirroring cũ đã bị loại bỏ ở RabbitMQ 4.0. Nếu ưu tiên an toàn dữ liệu khi mất node, chọn quorum queue hoặc stream phù hợp và kiểm tra member placement thực tế.

## 4. Hành vi quan sát được từ publisher

### 4.1. Publisher confirm là ranh giới tin cậy

Trong AMQP 0-9-1, `basic.publish` **không đồng nghĩa** broker đã lưu message an toàn. Publisher cần bật **publisher confirms** và theo dõi từng message (hoặc batch) cho đến khi nhận kết quả.

Với **quorum queue**, RabbitMQ chỉ phát publisher confirm khi message đã được chấp nhận theo cơ chế replication/commit của đa số replica. Khi node leader chết đúng lúc publish, có ba nhóm kết quả:

| Kết quả nhìn thấy ở publisher | Có thể kết luận gì? | Hành động hợp lý |
| --- | --- | --- |
| Nhận **`basic.ack` publisher confirm** cho M | Broker đã nhận trách nhiệm xử lý M theo semantics của queue đích (với quorum: đạt quorum) | Đánh dấu M đã được broker chấp nhận |
| Nhận **`basic.nack`** cho M | Broker không thể xử lý M thành công và từ chối trách nhiệm | Giữ M để retry theo chính sách với backoff và idempotency |
| **Timeout, connection đóng, mất confirm** | **Không biết chắc** M chưa đến, đã đến, hay confirm đến nhưng thất lạc | Giữ M ở trạng thái chưa xác nhận; retry an toàn có thể tạo bản sao, nên cần message ID + consumer idempotent |

Đặc biệt, **một message có thể được commit trong queue nhưng publisher không nhận được confirm** do socket đứt ngay sau khi broker phát confirm. Nếu gửi lại nguyên message, hệ thống có thể giao **hai bản sao**. Đó là lý do thiết kế at-least-once thường cần xử lý trùng lặp ở business layer.

Nếu publisher dùng `mandatory = true`, `basic.return` cho biết message không định tuyến được tới queue; **publisher confirm có thể vẫn là ack đối với message unroutable**. Cần theo dõi cả return và confirm nếu nghiệp vụ yêu cầu message đến đúng queue.

### 4.2. Ví dụ Java publisher dùng confirm

Ví dụ sau minh họa một publisher dùng **RabbitMQ Java Client** và topology đã khai báo sẵn; giả sử `orders.created.q` là quorum queue, được binding từ exchange `orders.events` bằng routing key `orders.created`.

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

ConnectionFactory factory = new ConnectionFactory();
factory.setUsername("orders_app");
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setVirtualHost("orders-prod");
factory.setRequestedHeartbeat(20);
factory.setConnectionTimeout(10_000);

// Explicit để ví dụ rõ nghĩa; Java Client hiện đại bật recovery mặc định.
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);

Address[] nodes = {
    new Address("rmq-a.internal", 5672),
    new Address("rmq-b.internal", 5672),
    new Address("rmq-c.internal", 5672)
};

byte[] body = "{\"orderId\":\"order-1001\"}"
        .getBytes(StandardCharsets.UTF_8);

// Minh họa một lần gửi trên một channel; không chia sẻ channel
// để publish đồng thời giữa nhiều thread.
try (Connection connection = factory.newConnection(nodes);
     Channel channel = connection.createChannel()) {

    channel.confirmSelect();
    channel.basicPublish(
        "orders.events",
        "orders.created",
        MessageProperties.PERSISTENT_BASIC,
        body
    );

    // Chỉ xác nhận thành công khi RabbitMQ gửi confirm.
    // Nếu timeout, nack hoặc connection mất: chưa rõ trạng thái message.
    channel.waitForConfirmsOrDie(10_000);
}
```

**Giới hạn của ví dụ:** message ID/payload được viết trực tiếp để tập trung vào confirm. Production cần lưu trạng thái sự kiện vào **transactional outbox/durable store**, đặt `messageId` ổn định, theo dõi confirm theo publish sequence number, giới hạn số message in flight, xử lý retry có backoff và điều kiện routing/return. Đừng dựa vào exception của `waitForConfirmsOrDie` để khẳng định message chưa được broker lưu. Ví dụ dùng cổng 5672 cho lab nội bộ; production nên dùng TLS 5671 và xác minh danh tính broker theo chính sách bảo mật.

### 4.3. Automatic recovery không phải message spool

RabbitMQ Java Client có **automatic connection recovery và topology recovery** trên các phiên bản hiện đại. Nó có thể mở lại connection/channel, khôi phục thiết lập như confirm mode và đăng ký lại consumer. Nhưng:

- Không tự lưu các message đã publish trong lúc socket hỏng để gửi lại sau khi recovery.
- Không bảo toàn trạng thái nghiệp vụ của các publisher confirms còn pending.
- Không đảm bảo mọi connection mới sẽ tới node khỏe nếu ứng dụng chỉ cấu hình **một địa chỉ** của node đã chết.
- Không tự sửa lỗi xác thực, quyền, queue bị xóa, topology không tương thích hoặc quorum bị mất.
- **Lỗi ở lần kết nối đầu tiên** không được cơ chế automatic recovery xử lý như một connection đã từng được thiết lập thành công; ứng dụng phải có bootstrap retry có giới hạn.

Cung cấp nhiều broker address hoặc load balancer có health check phù hợp. Nếu dùng `Address[]`, client có thể thử lần lượt các node; cần kiểm tra thứ tự lựa chọn và phương thức connection recovery của phiên bản thư viện thật.

## 5. Hành vi quan sát được từ consumer và acknowledgement

### 5.1. Chuyện gì xảy ra với message đang xử lý?

Giả sử consumer đọc `order-1001`, gọi hệ thống thanh toán và chưa gửi `basic.ack` khi node leader A bị dừng:

- Nếu **connection hoặc channel của consumer cũng bị mất**, những delivery **chưa được broker ghi nhận ack** sẽ được đưa trở lại queue và có thể giao cho consumer khác khi queue hoạt động.
- Nếu consumer vẫn giữ **connection tới C** nhưng quorum queue đang bầu leader, việc giao message mới tạm ngừng. Một số acknowledgment operation có thể được giữ lại/chuyển tiếp tới leader mới; không phải cứ mất leader là consumer lập tức phải kết nối lại.
- Một delivery đã xử lý business thành công nhưng ack thất lạc có thể xuất hiện lại; consumer phải **idempotent** để không tạo hai lần thanh toán, ghi đơn hoặc gửi email trùng.
- Cờ `redeliver` của AMQP là tín hiệu hỗ trợ nhận biết redelivery, **không thay thế khóa idempotency**.

Nếu consumer dùng `autoAck = true` (tự động xác nhận ngay khi gửi), message có thể được coi là xử lý xong trước khi logic nghiệp vụ hoàn tất. Với tác vụ quan trọng nên dùng **manual acknowledgements**, ack sau khi transaction nghiệp vụ commit thành công.

### 5.2. Delivery tag chỉ có hiệu lực trên channel tương ứng

AMQP delivery tag tăng theo từng channel và **chỉ hợp lệ trên chính channel đó**. Khi connection mất rồi recovery, một channel mới có thể được tạo; ứng dụng không được giữ delivery tag của channel cũ rồi ack trên channel mới. Làm vậy có thể gây `PRECONDITION_FAILED - unknown delivery tag` và đóng channel.

Quy tắc xử lý:

1. Mỗi callback xử lý delivery sử dụng đúng channel và delivery tag của lần giao đó.
2. Hoàn tất transaction nghiệp vụ theo khóa idempotency ổn định trước khi gửi ack.
3. Nếu channel/connection đã chết, **không cố “ack bù” bằng channel mới**; chờ redelivery.
4. Nếu lỗi có thể retry, cân nhắc chính sách retry/delay/DLQ và số lần giao lại; tránh vòng `nack(requeue=true)` liên tục làm quá tải broker.

### 5.3. Minh họa idempotent consumer

Một phương án thiết kế đơn hàng là lưu bảng `processed_messages` hoặc dùng unique constraint theo `eventId`. Business transaction và dấu đã xử lý cần được commit **cùng nhau** trong cùng kho dữ liệu nghiệp vụ.

```text
onDelivery(event):
    eventId = event.messageId

    beginDatabaseTransaction()
        if processed_messages contains eventId:
            # Sự kiện được giao lại; nghiệp vụ đã hoàn tất trước đây
            commit()
            basicAck(deliveryTag)  # trên channel nhận message này
            return

        updateOrderState(event)       # ví dụ chuyển trạng thái đơn
        insert processed_messages(eventId)
    commit()

    basicAck(deliveryTag)

Nếu connection/channel mất sau DB commit nhưng trước basicAck:
    -> RabbitMQ có thể redeliver event
    -> unique constraint/processed_messages ngăn xử lý lại nghiệp vụ
    -> consumer mới basicAck event đã hoàn tất
```

Đây là **pseudocode** mô tả thứ tự transaction; `basicAck` không thuộc database transaction. Chính khoảng trống giữa DB commit và ack làm cho idempotency quan trọng. Với payment hoặc tác dụng phụ bên ngoài DB, cần thêm idempotency key/outbox và thiết kế transaction phù hợp.

## 6. Planned maintenance: dừng một node có kiểm soát

Khi bảo trì một node, mục tiêu là làm giảm ảnh hưởng đến client và giữ quorum cho mọi queue/stream đang phục vụ. RabbitMQ cung cấp **maintenance mode** qua `rabbitmq-upgrade drain` để chủ động đóng listener, chuyển vai trò leader quorum queue nếu có thể và cho client reconnect trước khi node thực sự dừng.

### 6.1. Trước khi dừng: kiểm tra quorum và trạng thái cluster

Giả sử ba node:

- `rabbit@rmq-a` (dự kiến bảo trì)
- `rabbit@rmq-b`
- `rabbit@rmq-c`

Đọc-only checks:

```bash
# Chạy ở môi trường có quyền CLI; phải định danh đúng node
rabbitmqctl -n rabbit@rmq-a cluster_status

# Quorum-queue member list, leader và trạng thái replica
rabbitmq-queues -n rabbit@rmq-a \
  quorum_status --vhost orders-prod orders.created.q

# Cảnh báo nếu dừng A sẽ làm mất online quorum
rabbitmq-diagnostics -n rabbit@rmq-a \
  check_if_node_is_quorum_critical

# Quan sát hoạt động queue và consumer trước khi bảo trì
rabbitmqctl -n rabbit@rmq-a -p orders-prod \
  list_queues name type state messages_ready messages_unacknowledged consumers

# Trạng thái kết nối, alarms và listener node
rabbitmq-diagnostics -n rabbit@rmq-a alarms
rabbitmq-diagnostics -n rabbit@rmq-a listeners
```

**Điều kiện dừng:** nếu `check_if_node_is_quorum_critical` trả mã lỗi, cần xác định queue/stream hoặc thành phần nội bộ sẽ mất đa số. **Không tiếp tục dừng node** cho đến khi đã phục hồi replica đủ điều kiện và có phương án vận hành an toàn.

Kiểm tra thêm rằng hai node còn lại đủ CPU/RAM/disk/connection capacity để gánh workload, health check của LB có thể loại node bảo trì, publisher/consumer có reconnect và producer đã bật publisher confirms.

### 6.2. Drain: chuyển trách nhiệm trước khi stop

Trên môi trường staging hoặc theo runbook production đã được duyệt:

```bash
# Bước có tác động: đưa node A vào maintenance mode
rabbitmq-upgrade -n rabbit@rmq-a drain

# Quan sát việc loại node A khỏi phục vụ client và chuyển queue leader
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-queues -n rabbit@rmq-b \
  quorum_status --vhost orders-prod orders.created.q
```

Tác động của maintenance mode (theo tài liệu RabbitMQ):

- Tạm dừng các client connection listener trên node cần bảo trì.
- **Đóng các client connection đang tồn tại trên node đó**; các ứng dụng phải khôi phục connection tới node khác.
- Chuyển primary/leader replicas của quorum queues đang ở node đó khi có thể thực hiện an toàn và tránh để node bảo trì tham gia các election kế tiếp.
- Đánh dấu node đang trong maintenance mode; đây là giai đoạn ngắn trước khi stop/restart, không phải cấu hình để chạy lâu dài.

**Drain không làm connection client “di chuyển” trong cùng một TCP socket.** Một connection đã bị đóng phải được ứng dụng tạo mới qua cơ chế reconnect/recovery. Dù leader được chuyển có kế hoạch, các message đang gửi/nhận vẫn phải được xử lý theo publisher confirm và consumer acknowledgement.

### 6.3. Dừng và khởi động lại từng node

Sau khi drain, đã kiểm tra quorum và client phục hồi trên các peer, dừng node bằng **cơ chế quản lý dịch vụ của môi trường đó**. Ví dụ trên Linux có systemd:

```bash
# Thực hiện tại host của node A, sau khi đã xác nhận các bước trước
sudo systemctl stop rabbitmq-server

# Sau khi hoàn tất công việc bảo trì và hệ thống sẵn sàng
sudo systemctl start rabbitmq-server
```

Các hệ thống container/Kubernetes nên dùng quy trình rolling restart, PodDisruptionBudget và preStop/Operator tích hợp phù hợp. Không thay các thao tác bảo trì bằng việc xóa pod/volume hay reset node.

Sau khi node A trở lại:

```bash
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-queues -n rabbit@rmq-b \
  quorum_status --vhost orders-prod orders.created.q
rabbitmq-diagnostics -n rabbit@rmq-b alarms
```

Đợi replica bắt kịp, quorum/availability được xác nhận và ứng dụng publish/consume ổn định **trước khi bảo trì node tiếp theo**. Một node vừa restart sẽ tự thoát maintenance mode; nếu cần **hủy kế hoạch drain mà không restart**, có thể sử dụng `rabbitmq-upgrade revive` theo runbook.

Sau rolling maintenance, leader có thể phân bố không đều; `rabbitmq-queues rebalance all` là thao tác điều chỉnh có tác động, chỉ dùng khi có căn cứ và trong cửa sổ vận hành thích hợp. Không chạy vì tưởng leader bắt buộc phải trở lại node ban đầu.

## 7. Thí nghiệm failover an toàn trong staging

Không thực hiện mô phỏng lỗi trên cluster production đang phục vụ giao dịch thật. Thực hành nên dùng **cluster staging độc lập** có dữ liệu test, ba node, quorum queue ba replica và hệ thống quan sát được các tín hiệu ở cả broker/client.

### 7.1. Chuẩn bị bài test

1. Khai báo exchange `orders.events`, quorum queue `orders.created.q` với ba replica và binding routing key `orders.created`.
2. Producer gắn `messageId`/`eventId`, bật publisher confirm và lưu trạng thái pending.
3. Consumer sử dụng manual ack và idempotent handler; cố ý thêm một bước xử lý mất vài giây để tạo delivery đang in flight.
4. Mỗi client ghi nhận `connection_name`/remote node, reconnect count, confirm latency/nack/timeout, messageId, redelivery và độ trễ xử lý.
5. Ghi trạng thái leader/member bằng `rabbitmq-queues quorum_status`; xác nhận health check `check_if_node_is_quorum_critical` thành công trước khi tiếp tục.

### 7.2. Ba kịch bản bắt buộc

| Kịch bản | Thao tác trong staging | Điều cần quan sát |
| --- | --- | --- |
| **A. Dừng follower** | Dừng node không giữ leader của queue (sau khi kiểm tra quorum) | Leader không cần đổi; producer/consumer trên node khác có thể tiếp tục; client socket trên node bị dừng phải reconnect |
| **B. Dừng leader** | Dừng node đang giữ leader, đảm bảo hai replica khác online | Leader chuyển sang B/C; confirm có thể trễ/nack/timeout; delivery tạm dừng rồi phục hồi; socket có thể vẫn mở nếu client kết nối node khác |
| **C. Mất đa số** | Chỉ trong lab cách ly, cho hai trong ba replica không hoạt động hoặc dùng mô phỏng partition an toàn | Quorum queue không phục vụ thao tác cần quorum; client không được coi chỉ số TCP/AMQP “connected” là thành công nghiệp vụ |

Kịch bản C cần môi trường hoàn toàn có thể tái tạo. Không thực hiện bằng cách xóa dữ liệu quorum, xóa PVC, `forget_cluster_node` hoặc reset cluster đang chứa dữ liệu thật.

### 7.3. Kết quả cần thu thập

| Chỉ báo | Trước | Trong failover | Sau |
| --- | --- | --- | --- |
| Running nodes và partitions | Ba node khỏe | Một node down hoặc partition | Các node đã phục hồi, không có partition bất thường |
| Quorum queue leader | A | A mất; chưa có leader rồi B/C | Leader mới rõ ràng, có đủ member online |
| Publisher confirm | Đến đều | Có thể chậm/nack/timeout | Khôi phục; pending có kết luận hoặc được retry an toàn |
| Consumer deliveries | Liên tục | Tạm ngừng khi không có leader | Tiếp tục; kiểm soát redelivery/duplicate |
| Connection recoveries | Ổn định | Tăng đối với client trên node bị dừng | Kết nối được tạo lại tới node khỏe |
| Business duplicate count | 0 tác dụng phụ trùng | Có thể tăng **số lần giao**, không tăng **xử lý thành công trùng** | Không phát sinh tác dụng phụ trùng do idempotency |

Không khẳng định trước một con số “failover đúng 1 giây” hoặc “không mất một confirm nào”. Thời gian thực là chỉ số đo tại môi trường đang vận hành, bị ảnh hưởng bởi tải, phân bố replica, mạng, storage và cấu hình client.

## 8. Ví dụ Spring Boot / Spring AMQP

Với Spring AMQP, client được quản lý qua `CachingConnectionFactory`, `RabbitTemplate` và listener container. Ứng dụng cần cấu hình địa chỉ broker có khả năng failover và publisher confirms/returns khi phù hợp.

Ví dụ `application.yml` (minh họa môi trường lab, production cần TLS/secrets):

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 20s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
```

Các lựa chọn trên mang ý nghĩa:

- `addresses` giúp connection factory biết nhiều node thay thế nếu node đang được chọn ngừng hoạt động.
- `publisher-confirm-type: correlated` cho phép gắn confirm callback với một lần gửi; nghiệp vụ vẫn cần lưu và quản lý các message chưa được confirm qua disconnect.
- `publisher-returns` + `mandatory` hỗ trợ phát hiện message không thể route tới queue dù exchange chấp nhận publish.
- `acknowledge-mode: manual` yêu cầu ứng dụng ack sau khi xử lý business thành công.
- `prefetch` kiểm soát số message chưa ack trên mỗi consumer, tránh giữ quá nhiều work in flight khi node gặp lỗi.

**Lưu ý phiên bản:** thuộc tính và cơ chế khôi phục cụ thể phụ thuộc Spring Boot/Spring AMQP đang dùng; cần kiểm tra version và tránh **hai tầng recovery cùng khai báo consumer trùng**. Nếu dùng Spring-managed listener container, thông thường để Spring quản lý kết nối và listener lifecycle; không tự thêm một vòng reconnect mở các consumer trùng lên cùng queue.

Ví dụ logic ở một `@RabbitListener` dùng manual ack:

```java
@RabbitListener(queues = "orders.created.q")
public void receive(
        Message message,
        Channel channel) throws IOException {

    long tag = message.getMessageProperties().getDeliveryTag();
    String eventId = message.getMessageProperties().getMessageId();

    // Hàm nghiệp vụ được giả định có transactional idempotency:
    // chỉ thay đổi đơn hàng một lần cho mỗi eventId.
    orderService.processOnce(eventId, message.getBody());

    // Ack trên channel nhận delivery sau khi commit nghiệp vụ.
    channel.basicAck(tag, false);
}
```

Đoạn mã giả định đã import đúng lớp `Message`, `Channel`, `@RabbitListener` và `IOException`, đã có bean `orderService` với idempotency thật. Lỗi từ `processOnce` cần được phân loại để retry/DLQ theo chính sách ứng dụng; ví dụ không trình bày toàn bộ error handler. **Không giữ delivery tag để ack trên connection/channel mới sau khi node failover.**

Nếu production dùng TLS, cấu hình AMQPS/SSL trust store và kiểm tra hostname cho mọi địa chỉ broker, thay vì chỉ đổi port 5672 thành 5671 rồi bỏ qua kiểm tra certificate.

## 9. Tình huống chẩn đoán thực tế

### 9.1. Client báo mất connection nhưng quorum queue vẫn available

**Dấu hiệu:** Java publisher mất socket đến A; `quorum_status` cho thấy leader của queue vẫn ở B và B/C còn đủ quorum.

**Giải thích:** node nhận **client connection** hỏng, nhưng queue không nhất thiết hỏng. Sửa địa chỉ failover/recovery của client, kiểm tra heartbeat/reconnect và xử lý message pending confirm. Không reset quorum queue.

### 9.2. Client vẫn `connected` nhưng confirm timeout và consumer không nhận message

**Dấu hiệu:** client đang kết nối B, leader queue ở A vừa mất, B/C đang election hoặc queue không đủ quorum.

**Giải thích:** TCP/AMQP connection còn mở không bảo đảm queue đã có leader. Kiểm tra `quorum_status`, member online và log election; phân biệt leader đang chuyển tạm thời với mất quorum kéo dài.

### 9.3. Consumer xử lý một đơn hàng hai lần sau node restart

**Dấu hiệu:** thanh toán đã ghi nhận, nhưng message lại được giao sau khi connection bị ngắt trước `basic.ack`.

**Giải thích:** RabbitMQ chưa nhận/commit ack cuối cùng. Redelivery là hành vi mong đợi với manual acknowledgements. Tạo idempotency key, unique constraint và transaction/outbox cho side effects thay vì tắt manual ack.

### 9.4. Publisher nhận confirm cho message nhưng consumer chưa nhận

**Dấu hiệu:** producer có `basic.ack` confirm, nhưng queue đang bầu leader hoặc chưa có consumer khỏe.

**Giải thích:** publisher confirm chứng minh **broker đã nhận trách nhiệm đối với message theo queue semantics**, **không** có nghĩa consumer đã nhận hoặc business transaction thành công. Cần tiếp tục đo backlog, delivery và consumer ack.

### 9.5. Cluster có ba node chạy nhưng quorum queue vẫn thiếu quorum

**Dấu hiệu:** `cluster_status` thấy A/B/C, nhưng `quorum_status` của queue chỉ có một replica online hoặc queue được tạo với group size/membership khác kỳ vọng.

**Giải thích:** quorum được tính theo **replica set của queue**, không chỉ số node cluster. Kiểm tra member placement và trạng thái replica; thay đổi membership chỉ theo quy trình an toàn khi còn quorum.

### 9.6. Dừng node A xong, leader vẫn ở B khi A quay lại

**Dấu hiệu:** mọi node khỏe nhưng leader queue không tự quay về A.

**Giải thích:** đó thường là hành vi bình thường. Leader cũ không có ưu tiên “đòi lại” vị trí. Chỉ cân nhắc rebalance nếu có vấn đề phân bố tải thực tế.

## 10. Kiểm tra kiến thức

**Câu 1.** Cluster có ba node A/B/C, quorum queue có ba replica và leader ở A. Nếu A ngừng, B/C còn kết nối được, queue có phục hồi không?

> Có thể. Hai trong ba replica đủ đa số để bầu leader mới; có gián đoạn ngắn, confirm/delivery có thể bị ảnh hưởng.

**Câu 2.** Publisher kết nối B và leader queue ở A. A mất thì TCP connection đến B có nhất thiết bị đóng không?

> Không. Connection tại B có thể còn mở; chỉ những thao tác cần leader A bị gián đoạn cho đến khi leader mới sẵn sàng.

**Câu 3.** `basic.publish` trả về bình thường, chưa nhận publisher confirm; rồi connection mất. Có được xóa sự kiện trong outbox không?

> Không. Kết quả chưa xác định. Cần retry có kiểm soát theo message ID ổn định và bảo đảm consumer idempotent.

**Câu 4.** Business transaction của consumer đã commit nhưng `basic.ack` bị mất. RabbitMQ có thể giao lại message không?

> Có. Consumer khác hoặc chính consumer sau recovery có thể nhận lại. Idempotency ngăn hiệu ứng nghiệp vụ trùng.

**Câu 5.** Quorum queue ba replica chỉ còn A hoạt động, client vẫn mở được AMQP connection tới A. Có thể tiếp tục enqueue như bình thường không?

> Không. A không đủ đa số để commit theo Raft; mở được socket không đồng nghĩa queue available.

**Câu 6.** Dùng `rabbitmq-upgrade drain` có bảo đảm mọi client giữ nguyên kết nối TCP không?

> Không. Maintenance mode chủ động đóng connection trên node để client reconnect sang node khác; mục tiêu là giảm tác động lên queue leaders và chuẩn bị bảo trì.

**Câu 7.** Classic queue durable trong cluster ba node có tự chuyển dữ liệu sang node khác khi node chứa queue hỏng không?

> Không. Classic queue trong RabbitMQ 4.x không có replica dữ liệu; `durable` không đồng nghĩa HA đa node.

**Câu 8.** Sau một lần failover leader, producer đã nhận publisher confirm thì consumer đã xử lý message xong chưa?

> Chưa chắc. Publisher confirm và consumer acknowledgement xác nhận hai giai đoạn **khác nhau**.

## Tài liệu tham khảo

- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): mất Raft leader, election, giao message và publisher confirm trong failover.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replica, quorum, leader và bảo đảm dữ liệu.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failure, publisher/consumer recovery và redelivery.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish khi connection bị gián đoạn, confirm và retry.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): semantics của ack, nack và confirm.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): automatic connection/topology recovery và giới hạn.
- [RabbitMQ — Upgrade Guide / Maintenance Mode](https://www.rabbitmq.com/docs/upgrade): `drain`, `revive`, kiểm tra quorum critical và rolling maintenance.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): phạm vi lưu dữ liệu của classic queues RabbitMQ 4.x.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status` và quản lý queue.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): leader failover của stream và sự khác nhau so với queue.

**Ghi nhớ:** để đánh giá tác động dừng một node, hãy trả lời theo thứ tự: **client đang kết nối node nào; leader của queue nào đang ở đâu; quorum replica nào còn online; message nào đã có confirm/ack**. Bảo đảm HA của RabbitMQ cần được kết hợp với publisher confirms, consumer acknowledgements, idempotency và runbook bảo trì có kiểm tra quorum.
