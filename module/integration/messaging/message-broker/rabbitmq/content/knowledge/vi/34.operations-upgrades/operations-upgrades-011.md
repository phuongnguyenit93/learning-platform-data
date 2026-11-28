# Thay đổi queue type hoặc topology bằng tài nguyên mới và chuyển luồng trong RabbitMQ

## Mục tiêu bài học

Trong một hệ thống bất đồng bộ dùng RabbitMQ, publisher Java/Spring AMQP gửi sự kiện vào exchange, RabbitMQ định tuyến theo binding và routing key đến queue, rồi consumer xử lý và gửi acknowledgement. Theo thời gian, hệ thống có thể cần đổi **classic queue sang quorum queue**, tách một queue quá tải thành nhiều queue, chuyển một exchange từ direct sang topic, thay vhost hoặc chuyển một phần xử lý sang RabbitMQ Stream.

Những thay đổi này **không đơn thuần là sửa một khóa YAML rồi khởi động lại**. Một số thuộc tính của queue, đặc biệt `x-queue-type`, là bất biến sau khi tạo. Thay đổi topology trong lúc publisher đang gửi và consumer đang xử lý còn có thể gây message trùng, lạc routing, mất thứ tự, hoặc khiến message không được gửi tới queue nào.

Bài thuộc chương **Vận hành và nâng cấp** của module RabbitMQ. Mục tiêu là triển khai tư duy **versioned resources / blue-green topology**, chuyển luồng có kiểm soát, xác minh và rollback được thay vì cố sửa tài nguyên đang phục vụ trực tiếp.

Sau bài học, bạn có thể:

1. Phân biệt thuộc tính queue **bất biến**, thuộc tính thay được qua **policy**, và thay đổi routing/binding thông thường.
2. Thiết kế tài nguyên mới `*.v2` với queue type, exchange, binding, dead-letter, retry và permissions phù hợp trước khi nhận traffic.
3. Chọn một trong hai phương án: **quiesce → drain/move → cutover** hoặc **overlap/dual-publish → deduplicate → retire**.
4. Dùng publisher confirms, consumer manual ACK, event ID/idempotency và outbox để giữ tính nhất quán khi cutover.
5. Chuyển backlog bằng **Shovel với `ack-mode=on-confirm`** hoặc bằng bridge có confirm+ACK; hiểu rõ giới hạn at-least-once.
6. Đổi cấu hình Java/Spring AMQP mà không bị `RabbitAdmin` hoặc auto topology recovery khai báo lại topology cũ.
7. Xây dựng checklist preflight, kế hoạch rollback, metric quan sát và bài test staging trước khi thực hiện trên production.

> **Phạm vi phiên bản:** Nguyên tắc queue declaration, queue type và Shovel được đối chiếu với tài liệu RabbitMQ 4.x hiện hành; một số cú pháp CLI và tham số có thể khác theo broker/client version. Các tên vhost, exchange, queue, user trong bài chỉ là ví dụ. Lệnh thay đổi topology hoặc di chuyển message chỉ dùng trong môi trường được phê duyệt sau khi kiểm thử; không chạy trực tiếp trên production từ bài học này.

## 1. Tại sao queue type và một số thuộc tính không thể đổi tại chỗ?

RabbitMQ hỗ trợ nhiều loại queue với semantics và mô hình lưu trữ khác nhau:

| Queue type | Đặc trưng | Phù hợp | Cần chú ý khi chuyển đổi |
| --- | --- | --- | --- |
| **Classic** | Queue truyền thống, một node sở hữu queue; dữ liệu bền tùy declare/message persistence | Queue tạm, workload không yêu cầu replication kiểu Raft | Classic queues trên RabbitMQ 4.x **không còn classic mirroring** |
| **Quorum** | Replicated queue sử dụng Raft majority, persistent storage, data safety ưu tiên | Business tasks/events cần chịu lỗi một node với đủ replicas | Không phải queue tạm/exclusive, có overhead disk/replica, delivery-limit và DLX semantics riêng |
| **Stream** | Append-only log, consumer theo offset và retention; hỗ trợ replay | Event log, replay, throughput lớn và consumer độc lập | ACK không làm message bị xóa như work queue; cần offset/retention/stream client semantics |

Ví dụ queue cũ:

```bash
# Đây là bước đã xảy ra trước migration; chỉ để đối chiếu.
rabbitmqctl -p orders-prod list_queues \
  name type durable auto_delete exclusive messages_ready messages_unacknowledged
```

Giả sử kết quả cho thấy `orders.created.q` là `classic`. Việc đổi Java code từ `x-queue-type=classic` sang `x-queue-type=quorum` rồi gọi `queueDeclare("orders.created.q", ...)` **không chuyển dữ liệu hoặc metadata cũ sang Raft**. RabbitMQ sẽ kiểm tra tính tương đương của declaration; cấu hình không tương đương có thể trả **`406 PRECONDITION_FAILED`**, đóng channel.

```text
Queue "orders.created.q" đã tồn tại:
  type: classic
  durable: true

Ứng dụng mới queueDeclare cùng tên:
  x-queue-type: quorum

             |
             v
  Không có in-place type conversion
  Có thể gặp 406 PRECONDITION_FAILED
  Channel bị đóng, publish/consume trên channel đó lỗi
```

### 1.1. Thuộc tính nào cần tạo resource mới?

| Nhu cầu | Có thể sửa tại chỗ? | Cách phù hợp |
| --- | --- | --- |
| `x-queue-type: classic → quorum` | **Không** | Khai báo queue mới, chuyển traffic và backlog |
| `x-queue-type: quorum → stream` | **Không** | Thiết kế stream mới và cơ chế offset/retention mới |
| Đổi queue từ non-durable sang durable | **Không redeclare để đổi trực tiếp** | Tạo queue mới và migration phù hợp |
| Đổi `exclusive` hoặc `auto_delete` | **Không redeclare để đổi trực tiếp** | Queue mới với lifecycle mong muốn |
| Đổi `x-max-priority` / priority support | Thuộc tính khai báo bất biến | Tạo queue mới, đánh giá ordering |
| Đổi exchange type `direct → topic` cùng tên | Không redeclare exchange với type khác | Tạo exchange `*.v2`, sửa producer và bindings |
| TTL, DLX, queue length policy áp dụng được | **Có thể** đổi bằng policy | Ưu tiên policy, kiểm tra hiệu lực và rủi ro backlog |
| Thêm/bỏ binding | **Có**, bằng bind/unbind | Cần cutover protocol để tránh mất/nhân đôi routing |
| Đổi consumer concurrency, prefetch | Thường bằng app configuration | Benchmark và kiểm soát unacked |
| Đổi default queue type (DQT) của vhost | Chỉ ảnh hưởng các queue tạo **sau đó** | Không biến queue hiện có thành type mới |

RabbitMQ có thể cho phép nới lỏng một số **type equivalence checks** hoặc dùng **default queue type**, nhưng đó là quy tắc kiểm tra declaration — **không** có tác dụng chuyển queue đã tồn tại sang type khác.

### 1.2. Không nhầm thay đổi chính sách với thay đổi bản chất queue

Các thuộc tính có thể thay đổi qua policy (ví dụ TTL, DLX, max-length ở những loại queue hỗ trợ) cần được thử riêng, vì:

- Client-provided `x-arguments` có thể ưu tiên hơn user policy tùy khóa.
- Operator policy có thể giới hạn giá trị vận hành.
- Chính sách mới áp dụng cho nhiều queues theo regex, không nhất thiết chỉ một queue.
- Bản thân đổi DLX/TTL/overflow có thể khiến message hiện có bị expire, dead-letter hoặc reject.

Nếu nhu cầu chỉ là đổi TTL hoặc retry policy, **không nhất thiết tạo queue mới**. Nếu nhu cầu là đổi type, durability hoặc semantics replay, cần **new resource**.

## 2. Tư duy versioned topology: tách đường cũ và đường mới

Một cách rõ ràng là tạo `v2` song song với `v1`. Dùng tên khác giúp kiểm tra/rollback topology mà không sửa tài nguyên cũ khi đang có traffic.

```mermaid
flowchart LR
    P["Producer / Outbox"] --> SW{"Version route"}
    SW -->|"v1"| E1["orders.events.v1<br/>topic"]
    SW -->|"v2"| E2["orders.events.v2<br/>topic"]
    E1 -->|"orders.created"| Q1["orders.created.q.v1<br/>classic"]
    E2 -->|"orders.created"| Q2["orders.created.q.v2<br/>quorum"]
    Q1 --> C1["Consumer v1"]
    Q2 --> C2["Consumer v2"]
    Q1 -.->|"Chuyển backlog sau khi freeze"| Q2
```

Đường nét đứt là **di chuyển message có xác nhận**, không phải binding tự động giữa hai queues.

Sơ đồ này có bốn lợi ích:

1. Queue mới nhận đúng type/arguments ngay từ lần declare đầu.
2. Producer có thể chuyển exchange target bằng **feature flag/config**, không phải xóa queue trong hot path.
3. Consumer v2 được kiểm thử độc lập trước khi gánh traffic.
4. Queue cũ tồn tại cho đối soát; không bị delete trước khi nguồn dữ liệu và traffic an toàn.

### 2.1. Nên đặt tên như thế nào?

| Resource | V1 | V2 |
| --- | --- | --- |
| Exchange | `orders.events.v1` | `orders.events.v2` |
| Routing key | `orders.created` | `orders.created` nếu schema giữ nguyên |
| Main queue | `orders.created.q.v1` | `orders.created.q.v2` |
| Retry queue | `orders.created.retry.v1` | `orders.created.retry.v2` |
| DLX | `orders.failed.v1` | `orders.failed.v2` |
| DLQ | `orders.created.dlq.v1` | `orders.created.dlq.v2` |
| Consumer deployment | `orders-worker-v1` | `orders-worker-v2` |

Không bắt buộc đổi tên **mọi** exchange nếu chỉ thay queue và có thể bảo đảm cutover bằng routing/binding. Tuy nhiên, **versioned exchange** giúp tách đường gửi rõ ràng và tránh việc cùng một publish bị route đồng thời sang cả v1/v2 do thay binding lúc đang chạy.

### 2.2. Quyết định trước những điều sẽ giữ và đổi

- Event schema, version, `eventId`, content type, routing key, headers.
- Message durability: queue durable/quorum và delivery mode persistent.
- Publisher confirms và return xử lý unroutable (mandatory).
- Consumer manual ACK, retry, DLX và poison-message policy.
- TTL, max-length/overflow, single-active-consumer, priority và ordering.
- Queue replica members, disk headroom, node placement và failover.
- Authorization `configure/write/read`, vhost, TLS và user ownership.
- Dashboard/SLO/tracing bao phủ **cả v1 lẫn v2** trong giai đoạn chuyển.

**Không coi một queue type mới là thay thế tương đương mọi tính năng.** Ví dụ: quorum queue không hỗ trợ exclusive/auto-delete như classic temporary queues; stream là log có offset và retention chứ không phải một work queue có destructive ACK.

## 3. Chọn chiến lược: downtime ngắn hay overlap không dừng publisher?

| Chiến lược | Quy trình chính | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **A. Quiesce → move → cutover** | Chặn phát mới vào RabbitMQ, giữ events ở outbox; dừng consumer cũ; chuyển backlog sang v2; bật v2 rồi phát lại | Ranh giới rõ, dễ đối soát, hạn chế duplicate do dual-route | Cần cửa sổ tạm dừng publish/processing; outbox đủ sức chứa |
| **B. Route switch + drain old** | Tạo v2; đổi producer sang v2; old consumers tiếp tục xử lý backlog, new consumers xử lý events mới | Giảm ngắt publisher, không cần copy mọi message | Hai luồng xử lý có thể giao nhau, mất thứ tự giữa v1/v2 |
| **C. Dual publish / shadow** | Trong thời gian thử nghiệm gửi có kiểm soát tới v1 và v2 | Dễ so sánh schema, volume và performance | Message trùng; phải phân biệt shadow không gây side effect, dedup và chi phí gấp đôi |
| **D. Bridge/Shovel** | Consume v1 → publish v2 → ACK v1 sau confirm đích | Chuyển backlog sang queue khác, có thể giữ event metadata | At-least-once, có thể duplicate; thứ tự/TTL/headers cần kiểm tra |
| **E. Blue-green cluster** | Dựng cluster mới, import definitions, di chuyển message, cutover clients | Phù hợp cả nâng cấp broker/OS/storage | Nhiều tài nguyên, mạng và runbook hơn |

**Khuyến nghị cho bài tập:** dùng **A** với outbox có khả năng tạm giữ event; nó làm thời điểm cutover dễ xác minh. B có thể phù hợp workload chấp nhận xử lý song song/không yêu cầu thứ tự giữa event cũ và mới. C và D là công cụ trong thiết kế, không tự bảo đảm exactly-once.

### 3.1. Tránh lỗi "đã bind v2 nên chắc chắn chỉ v2 nhận message"

Nếu một exchange `orders.events` đang có binding `orders.created` tới cả `q.v1` và `q.v2`:

```text
Một basic.publish(orders.events, orders.created)
                |
              exchange
              /      \
            q.v1     q.v2
            copy 1   copy 2
```

RabbitMQ không xem hai queue là hai ứng viên cạnh tranh cho **cùng một** message; exchange có thể route một bản đến **mỗi queue**. Nếu cả hai consumer có side effect, nghiệp vụ có thể được áp dụng hai lần.

Trong phương án không downtime, hoặc **tách exchange v1/v2** hoặc dùng **cơ chế chọn một đích duy nhất per event** ở producer. Nếu cố thay binding trên một exchange lúc publisher đang chạy, bind/unbind là các thao tác riêng, **không có transaction atomic cutover áp dụng cho tất cả messages đang được publish**; có thể xuất hiện khoảng duplicate hoặc unroutable.

## 4. Các điều kiện bất biến của migration

Một migration chỉ có thể được coi là an toàn nếu chỉ rõ các invariants.

| Invariant | Cách kiểm chứng | Nếu vi phạm |
| --- | --- | --- |
| **Không mất event đã nhận trách nhiệm** | Publisher confirm, outbox pending, Shovel dest confirm, queue inventory | Dừng cutover, điều tra pending/return/nack |
| **Không làm business side effect trùng** | `eventId` dedup ở DB cùng transaction business | Giảm concurrency, rollback app behavior, reconcile |
| **Không xóa backlog chưa xử lý** | V1 ready=0, unacked=0, DLQ/retry đã xử lý riêng | Không delete/purge v1 |
| **Không tạo lỗ routing** | Send test mandatory + returns, queue bindings, per-version publish rate | Freeze producer và phục hồi route |
| **Không phá quorum** | Quorum queue v2 status, members online, cluster alarms | Dừng migration, phục hồi replicas |
| **Không vi phạm ordering contract** | Sequence number theo business key, consumer lag per version | Dùng per-key barrier/serialize, không chạy v1/v2 song song |
| **Rollback có nguồn sự thật** | Outbox, event log, backups/replay source; runbook định danh v1/v2 | Không "đảo flag" đơn giản nếu v2 đã commit business |

### 4.1. Bốn loại acknowledgement phải phân biệt

```text
Producer tạo event
    | commit event + outbox (trong DB)
    v
RabbitMQ basic.publish
    | Publisher confirm ACK / NACK / unknown
    v
Queue v1 hoặc v2 nhận event
    | basic.deliver
    v
Consumer xử lý DB transaction
    | commit business state + processed_event_id
    v
Consumer basic.ack
```

- **Outbox commit** chứng minh event được lưu ở nguồn ứng dụng, chưa phải broker đã nhận.
- **Publisher confirm** xác nhận broker đã xử lý publication theo semantics queue/exchange, **không** chứng minh consumer đã xử lý.
- **Consumer ACK** xác nhận delivery đã được broker xử lý ack, **không** thay thế DB business commit.
- **Shovel on-confirm** chứng minh **destination broker** confirm trước khi source message được ACK; **không** loại bỏ khả năng gửi hai lần khi mạng lỗi giữa hai bước.

Một ACK thất lạc hoặc publisher confirm chưa rõ kết quả khiến retry có thể lặp event. **Đích thực tế là at-least-once transfer + idempotent business**, không hứa exactly-once end-to-end.

## 5. Chuẩn bị: preflight trước khi tạo hoặc chuyển một resource

Giả sử đang có:

```text
Cluster:          rmq-prod (3 nodes)
Virtual host:     orders-prod
Exchange v1:      orders.events.v1 (topic)
Main queue v1:    orders.created.q.v1 (classic, durable)
New main queue:   orders.created.q.v2 (quorum, durable)
Publisher:        orders-api, có transactional outbox
Consumer:         orders-worker, manual ACK + eventId idempotency
Routing key:      orders.created
```

Trước mọi hành động có tác động, thu thập:

```bash
# Chỉ đọc: tình trạng cluster, vhost và resource alarms
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status

# Kiểm kê queue type, tồn đọng, consumers, policy, binding
rabbitmqctl -p orders-prod list_queues \
  name type durable auto_delete consumers \
  messages_ready messages_unacknowledged

rabbitmqctl -p orders-prod list_exchanges name type durable
rabbitmqctl -p orders-prod list_bindings
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_permissions
```

Nếu CLI bản đang dùng không hỗ trợ một trường, xem `rabbitmqctl help list_queues`, dùng Management API tương ứng và **đánh dấu thiếu dữ liệu** thay vì suy ra 0.

### 5.1. Chụp và bảo vệ bản hiện trạng

- Export **definitions** cho vhost qua Management API hoặc rabbitmqadmin; lưu dưới quyền truy cập hạn chế vì có thể chứa thông tin nhạy cảm.
- Ghi số lượng messages ready/unacked, DLQ/retry, publishers, consumer lag, phiên bản broker/client và các policies có hiệu lực.
- Ghi cả config **client auto-declarations** ở Java/Spring, deployment tags và owner — nếu không sửa code, queue v1 có thể tự xuất hiện lại khi service reconnect.
- Có nguồn replay đáng tin cho messages (outbox/business event log) nếu cần; **definitions export không chứa message bodies**.
- Xác nhận rollback window, traffic freeze, leader/quorum health, disk/CPU/RAM/FD headroom và người có quyền dừng migration.

### 5.2. Tính dung lượng của hai topology cùng tồn tại

Trong giai đoạn v1+v2, disk footprint có thể tăng tạm vì:

- Cùng event được dual-publish tới hai queues.
- v2 là quorum queue có nhiều replicas và Raft/WAL overhead.
- Shovel chuyển backlog có thời gian chồng lấn dữ liệu source/destination.
- TTL/DLX/retry queues phát sinh message riêng và message retention khác.
- Quorum replica catch-up/compaction có thể cần thêm disk tạm.

Ví dụ chỉ để sizing:

```text
V1 backlog: 1.000.000 messages × 2 KiB body ≈ 1,91 GiB payload
V2 quorum queue: 3 replicas
V2 payload replicated tối thiểu ≈ 3 × 1,91 GiB ≈ 5,72 GiB
Tổng footprint thực > con số payload do metadata, WAL, retry và compaction

Không bắt đầu migration nếu PVC của một node đang sát disk_free_limit.
```

Không dùng `message count × body size` thay cho đo disk per node. Queue v2 có thể giữ rất nhiều dữ liệu đồng thời với queue v1 cho tới khi cutover hoàn tất.

## 6. Tạo topology v2 trước khi đưa traffic vào

Ví dụ Java Client khai báo một exchange và một **quorum queue mới**, giữ tài nguyên v1 nguyên trạng:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class OrdersTopologyV2 {
    public static void provision(ConnectionFactory factory)
            throws Exception {
        // Chỉ gọi ở bước provision/startup, KHÔNG trong mỗi publish.
        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "orders.events.v2", BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(
                "orders.created.q.v2",
                true,   // durable
                false,  // exclusive: false
                false,  // autoDelete: false
                Map.of("x-queue-type", "quorum")
            );

            channel.queueBind(
                "orders.created.q.v2",
                "orders.events.v2",
                "orders.created");
        }
    }
}
```

**Không phải lệnh đổi type cho queue v1.** Queue v2 có **tên khác**, nên RabbitMQ tạo ra tài nguyên mới và kiểm tra thuộc tính của chính nó. Đoạn mã chỉ phù hợp nếu factory đã được cấu hình vhost/credentials/TLS đúng.

Sau khi tạo:

```bash
rabbitmqctl -p orders-prod list_queues name type durable
rabbitmqctl -p orders-prod list_bindings

# Kiểm tra membership/leader của quorum queue mới
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q.v2

# Chẩn đoán cluster và alarm trước khi chuyển traffic
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
```

Nếu `quorum_status` chưa khỏe hoặc thiếu member dự kiến, **không chuyển publisher**. Quorum queue mới mặc định cần thiết kế số replicas theo cluster; khi broker có policies hoặc defaults khác, kiểm tra thực tế thay vì tin vào tên `q.v2`.

### 6.1. Không chuyển các đặc tính không tương thích bằng cách copy mù

Danh sách kiểm tra từng thuộc tính:

| Thuộc tính v1 | Khi sang quorum v2 cần làm gì? |
| --- | --- |
| Classic `exclusive=true` hoặc `auto_delete=true` | Thiết kế lại lifecycle; không áp kiểu queue tạm này vào quorum |
| Message priorities/`x-max-priority` | Quorum có hạn chế so với classic priority queues; thay đổi thuật toán phân loại traffic |
| `x-message-ttl` / `message-ttl` | Đối chiếu policy thực tế; message chuyển bằng republish có thể chịu semantics TTL khác |
| `x-dead-letter-exchange`, `x-dead-letter-routing-key` | Cấp DLX/DLQ mới hoặc giữ có chủ đích; kiểm tra đường retry |
| Quorum delivery limit và `x-delivery-count` | Thiết kế poison-message policy; không kỳ vọng hoàn toàn giống classic |
| Queue length, overflow | Kiểm tra type support và effect; tránh vô tình drop/reject khi chuyển backlog |
| `single-active-consumer` | Cân nhắc order/availability và model xử lý đang dùng |
| Durability, persistence, confirms | Kiểm tra queue durable, message persistent và ACK/NACK end-to-end |
| Permissions | Provision quyền read/write/configure cho v2 resources trước cutover |

Các thuộc tính vận hành hỗ trợ policy nên đặt qua **policy theo tên v2**, tránh hardcode hết vào `x-arguments` và tránh regex bắt cả v1/v2 ngoài ý muốn. Cần kiểm tra queue thực nhận policy nào trước khi chạy Shovel.

## 7. Phương án A: tạm dừng ingress, chuyển backlog, bật v2

Đây là phương án dễ giải thích và kiểm thử nhất cho một hệ thống cần hạn chế duplicate side effects và giữ thứ tự ở cấp toàn queue, **nếu có khả năng tạm lưu event ở ngoài broker**.

### 7.1. Các trạng thái vận hành

```mermaid
flowchart TD
    A["PREPARE: v1 đang hoạt động"] --> B["CREATE: v2 được khai báo và kiểm tra"]
    B --> C["QUIESCE: chặn publish mới vào broker, giữ outbox"]
    C --> D["SETTLE: xử lý pending confirms + in-flight ACK"]
    D --> E["MOVE: Shovel/bridge chuyển backlog v1 → v2"]
    E --> F{"Đối soát + quorum + queue status đạt?"}
    F -- "Không" --> X["STOP: giữ v1/v2, điều tra, không xóa"]
    F -- "Có" --> G["CUTOVER: bật consumer v2, đổi publisher target v2"]
    G --> H["VERIFY: backlog, confirms, DLQ, business side effects"]
    H --> I["RETIRE: gỡ v1 sau retention window + approval"]
```

**Ranh giới "QUIESCE" cần kiểm chứng ở nguồn:** ngừng publisher gửi vào RabbitMQ không có nghĩa hệ thống ngừng **tạo** events. Sự kiện mới phải được lưu ở transactional outbox hoặc upstream buffer đủ an toàn. Nếu ứng dụng không có outbox, cần maintenance window dừng intake với thông báo rõ tác động; không tự tin rằng pause publisher sẽ không mất dữ liệu.

### 7.2. Runbook chi tiết

**P0 — PREPARE**

1. Tạo v2 exchange/queue/binding/DLX/retry/DLQ cần thiết nhưng chưa đưa business traffic đến.
2. Verify queue type thực, replica health, policy, disk headroom, accounts/permissions.
3. Build consumer v2 có schema tương thích, idempotency; deploy có thể chạy health checks nhưng **chưa consume business**.
4. Xác định SLO/allowed pause duration; lưu snapshot topology/queue metrics, pending outbox.

**P1 — QUIESCE**

1. Bật feature flag ngăn publisher gửi thêm vào v1; events mới chỉ được lưu an toàn ở outbox.
2. Đợi các publisher pending confirms settle; **confirm chưa rõ kết quả không được coi là thất bại chắc chắn**.
3. Dừng consumer v1 **có kiểm soát**, đợi in-flight business transaction commit rồi ACK; nếu consumer connection bị đóng, unacked có thể requeue.
4. Kiểm tra ready/unacked v1 ổn định và không còn ingress. Nếu vẫn có publisher cũ/cron chưa nhận flag, **hoãn migration**.

**P2 — MOVE**

1. Chuyển backlog v1 sang v2 bằng Shovel `ack-mode=on-confirm` hoặc bridge có destination confirm trước source ACK.
2. Trong lúc chuyển, consumer v2 **chưa** thực hiện business side effect để dễ đối soát.
3. Theo dõi source ready/unacked, destination ready, Shovel status/error/rate và resource alarms.
4. Không cho producer v2 chạy sớm nếu yêu cầu bảo toàn FIFO xuyên cutover. Nếu chấp nhận xử lý song song, lập chính sách ordering riêng.

**P3 — CUTOVER**

1. Khi source ready=0 và unacked=0 ổn định, bridge không còn in-flight, kết quả đối soát event IDs/bytes đạt yêu cầu, **dừng Shovel**.
2. Chuyển consumer deployment sang queue `orders.created.q.v2`.
3. Chuyển producer target sang exchange `orders.events.v2`, bật replay outbox có **rate limit**.
4. Kiểm tra first-live event có confirm và vào đúng queue v2; không còn publish mới vào v1.

**P4 — VERIFY & RETIRE**

1. Đợi consumer v2 xử lý tồn và đạt successful ACK/commit rate.
2. Quan sát DLQ/retry, redelivery và p95/p99 end-to-end lag; không chỉ nhìn ready count.
3. Giữ v1 trong thời gian rollback đã thỏa thuận. Sau approval mới gỡ v1 bindings/exchange/queue và các policy/parameters không dùng.
4. **Không purge/delete queue v1** trước khi dữ liệu và đường replay/rollback được xác nhận đầy đủ.

### 7.3. Một race dễ bỏ sót

```text
Producer P1 gửi event E và mất TCP connection trước khi nhận confirm
Migration bắt đầu, source queue nhìn có message E hoặc không rõ
P1 retry E sau khi feature flag chuyển sang exchange v2
=> Có thể cùng event E đã vào v1 và lại vào v2
```

Phải định danh event bằng `eventId` cố định **qua các lần retry**, có outbox giữ trạng thái và dedup tại consumer/DB. Không thể giải quyết bằng cách chỉ đợi `messages_ready = 0` ở v1.

## 8. Chuyển backlog bằng Shovel: on-confirm và giới hạn

RabbitMQ Shovel là plugin **consume từ nguồn rồi republish sang đích**. Shovel không biến đổi in-place type của queue; nó giúp chuyển **message data** sau khi queue v2 đã được tạo. Với cùng cluster, nguồn và đích có thể nằm cùng vhost hoặc khác vhost, tùy cấu hình được hỗ trợ.

### 8.1. Vì sao phải dùng `ack-mode=on-confirm`?

| `ack-mode` | Shovel ACK source vào lúc nào? | Đánh giá cho backlog migration |
| --- | --- | --- |
| **`on-confirm`** | Sau khi destination xác nhận publish | **Ưu tiên** vì source chưa ACK khi dest chưa confirm |
| `on-publish` | Sau khi publish vào destination nhưng chưa confirm | Có rủi ro mất message khi destination/broker lỗi |
| `no-ack` | Source delivery được auto-ack | Không phù hợp với migration cần bảo toàn data |

`on-confirm` mang semantics **at-least-once**, **không phải exactly-once**. Nếu destination đã confirm nhưng ACK về source thất lạc, source message có thể được giao lại và republish thêm lần nữa; handler phải idempotent.

### 8.2. Ví dụ dynamic Shovel trong staging

Các lệnh sau **có tác động đến topology và message**, chỉ chạy ở staging sau khi publisher/consumer v1 đã quiesce, queue v2 đã có, và đã kiểm tra permissions, vhost, secrets.

```bash
# Bật plugin trên các node phù hợp; management plugin chỉ cần nếu dùng UI/API.
rabbitmq-plugins enable rabbitmq_shovel rabbitmq_shovel_management

# Chỉ trong staging: chuyển trực tiếp old queue -> new queue CÙNG vhost.
# Cấu hình này là runtime parameter "shovel" của vhost orders-prod.
# URI amqp:///orders-prod minh họa broker-local URI; kiểm tra cơ chế
# credentials/vhost mapping của version triển khai trước khi dùng.
rabbitmqctl -p orders-prod set_parameter shovel migrate-orders-v1-to-v2 \
  '{
    "src-protocol": "amqp091",
    "src-uri": "amqp:///orders-prod",
    "src-queue": "orders.created.q.v1",
    "dest-protocol": "amqp091",
    "dest-uri": "amqp:///orders-prod",
    "dest-queue": "orders.created.q.v2",
    "ack-mode": "on-confirm",
    "src-prefetch-count": 100,
    "reconnect-delay": 5
  }'
```

**Ý nghĩa:** cấu hình Shovel tiêu thụ messages từ `v1`, publish trực tiếp vào `v2`, chỉ ack nguồn sau khi đích confirm. Chỉ dẫn trên **không tự định tuyến publisher mới** sang `v2` và không đổi bản chất queue cũ.

Nếu RabbitMQ 4.2+ hỗ trợ **local Shovel** và bạn chọn nó, phải dùng đúng định dạng `src-protocol`/`dest-protocol` và tham số tương ứng theo phiên bản, không lấy nguyên JSON AMQP 0-9-1 phía trên đổi một chữ. Đặc biệt, message properties/headers, TTL và ordering cần thử nghiệm thực.

### 8.3. Quan sát Shovel và điểm dừng

```bash
# Kiểm tra runtime parameter đã được tạo
rabbitmqctl -p orders-prod list_parameters

# Xem cả source và destination queues
rabbitmqctl -p orders-prod list_queues \
  name type messages_ready messages_unacknowledged consumers

# Kiểm tra resource alarms và quorum v2
rabbitmq-diagnostics alarms
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q.v2
```

Xem Shovel status/errors bằng **Management UI → Admin → Shovel Status** hoặc HTTP API của plugin khi được bật. Không chỉ nhìn queue depth một lần rồi kết luận đã xong; cần bảo đảm source messages **ready + unacked** đã hết và Shovel không còn pending.

Khi đã đối soát xong, dừng/xóa runtime parameter của Shovel theo change được duyệt:

```bash
# TÁC ĐỘNG: chỉ sau khi xác nhận source drained và dest accepted,
# KHÔNG thực hiện khi shovel vẫn còn message cần di chuyển.
rabbitmqctl -p orders-prod clear_parameter \
  shovel migrate-orders-v1-to-v2
```

Đừng dùng `src-delete-after=queue-length` như một cách thay thế hoàn toàn cho cutover gate. Nó dựa trên queue length tại thời điểm Shovel bắt đầu, và có thể không bao phủ messages đến muộn nếu nguồn không được đóng băng. Không dùng `no-ack` chỉ để tăng transfer throughput.

### 8.4. Các thứ Shovel không tự bảo đảm

- Không tự chuyển `x-queue-type`, policies, DLX, users/permissions hoặc bindings cũ sang v2.
- Không bảo đảm **business exactly-once**; source redelivery có thể tạo duplicate ở v2.
- Không bảo đảm thứ tự end-to-end khi có nhiều producers, retries, multiple Shovels hoặc consumer concurrent.
- Không tự bảo toàn mọi semantics TTL/delivery count/retry như message ở queue gốc. Cần kiểm thử message properties và application headers thực.
- Không thay thế backup; message ACK ở nguồn sau dest confirm đã được dịch chuyển, nên rollback đòi nguồn sự thật hoặc reverse transfer.
- Không nên chạy song song với old consumer đang xử lý nghiệp vụ trên cùng queue mà không có thiết kế phân chia; Shovel và consumer sẽ **compete** lấy messages.

## 9. Phương án B: chuyển luồng không tạm dừng toàn bộ producer

Có thể cần rolling migration để không ngưng HTTP API hoặc event ingestion. Điều này làm **tính nhất quán khó hơn**, không phải chỉ bật cả hai consumers.

### 9.1. Version routing ở publisher

Mỗi event cần **một quyết định route nhất quán**:

```text
eventId=E-101, schema=v1, migrationEpoch=BLUE
    -> orders.events.v1 / orders.created

eventId=E-102, schema=v2, migrationEpoch=GREEN
    -> orders.events.v2 / orders.created
```

Nếu đường publish có retry, route/version nên được lưu cùng outbox record để **một event không tự động nhảy từ v1 sang v2 sau timeout**. Nếu muốn re-route pending v1 events, phải có quy trình reconciliation/dedup chủ động.

**Một chiến lược khả thi:** dựa trên outbox row có `targetExchange` cố định, publisher phát theo đích đã lưu. Khi đổi config cho event **mới**, event cũ giữ đích v1 và được xử lý hết ở queue cũ. Sau đó mới dừng old consumer.

### 9.2. Hai consumers xử lý song song có gì nguy hiểm?

Nếu v1 và v2 đều được consume cùng lúc:

- Event trước cutover chưa chắc được DB commit trước event sau cutover.
- Nếu hai queue cùng chứa cùng `eventId` do dual routing, side effects có thể trùng.
- Một event retry ở v1 có thể xuất hiện rất muộn sau khi đã xử lý event v2.
- Một số nghiệp vụ cần **per-key order** (ví dụ thay đổi trạng thái đơn hàng theo sequence).

Các lựa chọn:

1. **Chấp nhận out-of-order** nếu event handler là commutative/idempotent và schema cho phép.
2. Dùng **per-key sequencing/barrier** và một owner process cho mỗi business key, không chỉ queue ordering.
3. Chỉ bật consumer v2 sau khi old queue/drain per-key hoặc toàn queue đạt checkpoint.
4. Dùng versioned routing nhưng có **dedup và reconciliation** ở DB; không dựa vào thời gian publish để kết luận thứ tự commit.

### 9.3. Dual-publish để kiểm thử v2: shadow phải không gây side effect

Trong thời gian canary, có thể publish bản thử vào v2 để so sánh throughput/serialization. Khi đó consumer shadow:

- Parse/validate schema.
- Ghi metrics/traces mà không mutate business DB.
- Không gửi email, charge payment, update inventory hoặc tạo event nghiệp vụ tiếp.
- Có quota/sampling để không làm disk gấp đôi quá dự toán.

Nếu cần xử lý thật từ hai đường, phải có **business idempotency** với unique constraint theo `eventId` và kiểm soát ordering. Cấu hình two bindings từ một exchange không phải migration zero-duplicate.

## 10. Java Client: publish theo đích có phiên bản và xử lý confirm

Trong đường publish, publisher chỉ cần đổi **exchange** và giữ routing key phù hợp. Không gọi `queueDeclare` hoặc `queueBind` ở mỗi request.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

final class VersionedPublisher {
    static void publish(Channel channel,
                        String exchange,
                        String eventId,
                        String json)
            throws IOException {

        // Exchange đã được provision, route theo config/outbox record.
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2) // persistent message
                .build();

        channel.basicPublish(
            exchange,
            "orders.created",
            true, // mandatory: unroutable -> basic.return nếu xử lý return listener
            props,
            json.getBytes(StandardCharsets.UTF_8));
    }
}
```

Đây là **đoạn minh họa publish**, không phải implementation production đầy đủ. Trước khi dùng:

- Khởi tạo connection/channel dài hạn và `channel.confirmSelect()` ở lifecycle publisher.
- Đăng ký confirm listener để theo dõi `ack/nack` theo publish sequence, và return listener cho `mandatory=true`.
- Khi confirm chưa rõ, lưu event ở outbox, retry có backoff và dedup; đừng kết luận message chưa vào broker.
- Không chia sẻ một `Channel` đồng thời giữa các threads; dùng channel per worker/cache đúng ownership.
- Đảm bảo `exchange` được lấy từ **outbox target của event** hoặc migration-aware routing map, không dùng một biến toàn cục thay đổi giữa các retry mà không xét event đã xác nhận.

### 10.1. Pseudocode outbox giữ nguyên đích

```text
BEGIN DB TRANSACTION
  update business state
  insert outbox(
    event_id = "E-102",
    payload = {...},
    target_exchange = migration_route_for_new_event(),
    state = "PENDING"
  )
COMMIT

ASYNC PUBLISHER:
  for each PENDING row:
    publish to row.target_exchange with messageId=row.event_id
    wait for correlated publisher confirm
    if confirmed and not returned:
        mark row CONFIRMED
    if nack/timeout/connection loss:
        keep row PENDING/UNKNOWN, retry with SAME event_id + target
```

Không có transaction phân tán tự động giữa database và RabbitMQ. Outbox có thể phát lại một event sau confirm bị thất lạc; business consumer vẫn phải idempotent.

## 11. Spring AMQP: versioned topology và cấu hình deploy

### 11.1. Khai báo resource v2 ở startup

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersV2Topology {
    @Bean
    TopicExchange ordersEventsV2() {
        return new TopicExchange("orders.events.v2", true, false);
    }

    @Bean
    Queue ordersCreatedV2() {
        return QueueBuilder.durable("orders.created.q.v2")
            .quorum()
            .build();
    }

    @Bean
    Binding ordersCreatedV2Binding(
            Queue ordersCreatedV2, TopicExchange ordersEventsV2) {
        return BindingBuilder.bind(ordersCreatedV2)
            .to(ordersEventsV2)
            .with("orders.created");
    }
}
```

Đây là bean cho v2, được Spring `RabbitAdmin` khai báo khi connection phù hợp được tạo hoặc phục hồi. **Không tạo bean queue cùng tên v1 nhưng đổi `.quorum()`**, vì có nguy cơ `406 PRECONDITION_FAILED`. Trong giai đoạn chuyển, những app có bean v1 cần được quản lý có chủ đích; nếu xóa v1 queue khỏi RabbitMQ khi app cũ vẫn có bean v1, nó có thể **redeclare** khi reconnect.

### 11.2. Config chuyển bằng deployment/feature flag

```yaml
messaging:
  orders:
    publish-exchange: orders.events.v2
    consume-queue: orders.created.q.v2

spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 50
```

Các giá trị `messaging.orders.*` là **application properties tự định nghĩa**, phải được Java config bind. Ở production nên dùng TLS/AMQPS, CA/hostname validation và quản lý secrets. `publish-exchange` không đủ để tự đảm bảo mọi publish đã được confirm hoặc unroute sẽ bị phát hiện; cần callback/return tracking.

### 11.3. Listener chuyển bằng property

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public final class OrdersConsumer {
    private final OrderService orderService;

    public OrdersConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "${messaging.orders.consume-queue}")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // Hàm nghiệp vụ giả định:
        // parse eventId từ body, dùng unique key/processed_event_id,
        // commit business state + dedup marker trong MỘT transaction.
        orderService.processOnceFromJson(message.getBody());

        // Chỉ ACK sau khi business transaction thành công.
        channel.basicAck(tag, false);
    }
}
```

**Không chạy đồng thời consumer v1 và v2 nếu hợp đồng yêu cầu FIFO tổng thể** mà chưa có barrier/ordering protocol. Khi handler lỗi, cần listener error handling cùng retry/DLX rõ ràng, không tự ACK hoặc drop message. Delivery tag chỉ thuộc channel gốc và không thể ACK bù trên channel mới sau reconnect.

### 11.4. Cảnh báo về Spring auto-declare và ownership

- `RabbitAdmin` có thể tự tạo lại bean exchange/queue/binding khi connection reconnect.
- Không cho nhiều service versions cùng sở hữu **một queue name** với arguments mâu thuẫn.
- Khi v1 retire, cập nhật code/config/Helm/IaC tạo v1 **trước hoặc cùng với** xóa trên broker.
- Không dùng migration để thay đổi queue type bằng cách đổi một `Queue` bean nhưng giữ nguyên name.
- Chốt một **source of truth** cho topology; không để Kubernetes Operator, Java startup và script manual cố khai báo những cấu hình khác nhau.

## 12. Thay exchange type, routing key hoặc phân mảnh queue

### 12.1. Direct → topic exchange

Nếu exchange cũ `orders.routing.v1` là direct, không redeclare cùng tên với type topic. Tạo exchange mới:

```java
channel.exchangeDeclare(
    "orders.routing.v2",
    com.rabbitmq.client.BuiltinExchangeType.TOPIC,
    true
);

channel.queueBind(
    "orders.created.q.v2",
    "orders.routing.v2",
    "orders.*");
```

**Kiểm tra semantics wildcard**: direct exchange match routing key **chính xác**, topic dùng `*` cho đúng một word và `#` cho 0 hoặc nhiều words (phân cấp dấu chấm). Thay binding thành `orders.*` có thể nhận cả `orders.deleted`, không chỉ `orders.created`. Cần test route matrix, không copy topic pattern mà thiếu business filtering.

### 12.2. Tách một queue thành nhiều queue

```text
Trước:
orders.events -> orders.work.q (1 queue hot)

Sau:
orders.events.v2 -> orders.work.region-1.q
                  -> orders.work.region-2.q
                  -> orders.work.region-3.q
```

Để event **chỉ** vào một partition, dùng routing key xác định, hash key mapping hoặc exchange plugin phù hợp; **không** tạo ba binding chung một key rồi kỳ vọng load balancing. Một exchange có thể route cùng publish sang cả ba queues.

Đặt mục tiêu:

- Per-key order theo `orderId`/`customerId`.
- Partition function ổn định hoặc có plan tái phân bố key.
- Consumer group capacity, queue leader load và số quorum replicas.
- DLX/retry routing theo partition và traceId/eventId xuyên suốt.
- Cutover marker cho từng partition nếu cần bảo đảm thứ tự.

### 12.3. Queue → Stream không chỉ là đổi lưu trữ

Stream được khai báo `x-queue-type=stream` và hỗ trợ consumption theo offset/retention. Vì vậy:

- ACK không có nghĩa message bị xóa khỏi log.
- Consumers có thể đọc lại từ offset/first/last/timestamp; phải chọn start offset có chủ đích.
- Retention quyết định thời gian/bytes dữ liệu được giữ.
- AMQP 0-9-1 client có thể tương tác với stream trong giới hạn hỗ trợ, nhưng RabbitMQ Stream Protocol/client thường phù hợp workload replay/throughput.
- Một consumer dựa trên `messages_ready` và queue destructive-dequeue có thể cần đổi hẳn cách quan sát progress.

Không tự bật toàn bộ consumer v2 lên stream ở offset mặc định mà không test: với AMQP stream, không truyền `x-stream-offset` có thể bắt đầu ở **offset mới tiếp theo**, khiến chương trình không đọc backlog đã có.

## 13. Kiểm thử migration trong staging: những bài bắt buộc

| Case | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| Queue type immutable | Declare v1 classic, thử redeclare cùng tên với quorum | Nhận `406 PRECONDITION_FAILED` hoặc equivalence theo cấu hình đặc biệt, **không có in-place conversion** |
| Create v2 | Declare `orders.created.q.v2` quorum | Queue tồn tại type quorum, members/quorum khỏe |
| Route v1/v2 | Publish đúng exchange version với `mandatory=true` | Chỉ queue dự kiến nhận; routing sai được phát hiện qua returns |
| Freeze publish | Tạm dừng publisher vào broker nhưng tiếp tục lưu outbox | Queue v1 không còn ingress mới; outbox pending tăng có kiểm soát |
| In-flight consumer ACK | Có unacked khi đóng consumer v1 | Unacked có thể requeue; không tính duplicate như event mới |
| Shovel transfer | Tạo Shovel `on-confirm` với 100–1000 events | Source giảm, dest tăng; đối soát event IDs, không mất dữ liệu |
| Shovel disconnect | Ngắt kết nối destination trong transfer | Source không ACK những message chưa confirm; có thể duplicate sau retry |
| Consumer dedup | Gửi cùng `eventId` hai lần qua v1/v2 | Chỉ một business transaction được áp dụng |
| DLX/retry | Gửi poison message và message hết hạn | V2 áp đúng policy; không xóa nhầm DLQ hoặc mất dữ liệu |
| Rollback | Đổi feature flag trong staging khi đã có event v2 | Reconciliation/plan đảo luồng được kiểm chứng, không đơn giản đảo config |
| Failover quorum | Dừng một node staging an toàn | Queue v2 vẫn có majority; confirm/ack không vi phạm contract |
| Stream offset | Nếu v2 là stream, đọc first/next/offset | Hiểu event history được replay và retention |

### 13.1. Cân đối message count với event IDs

Giả sử có 50.000 events trong v1. Sau Shovel:

```text
source ready=0, unacked=0
dest ready=50.005

Có thể có 5 duplicate do failure/retry, hoặc dest đã nhận thêm
message từ nguồn khác; chỉ đếm tổng là CHƯA ĐỦ.
```

Nên đối soát bằng:

- `eventId` duy nhất và expected event count theo nguồn sự thật (outbox/event log).
- Samples hoặc hashes của payload/correlation metadata.
- Số event business đã commit duy nhất, số event bị duplicate, expired, dead-lettered.
- Queue message counts **và** publish/ack/return/nack/error rates.
- Timestamps của migration epoch và các event bị xử lý lệch thứ tự.

**Không thể kết luận mất dữ liệu chỉ vì source + destination count lệch** khi có in-flight messages, duplicates, expired/TTL và multiple bindings; phải phân tích nguồn sự thật và luồng chuyển.

## 14. Go/no-go gates, monitoring và cảnh báo

### 14.1. Gate trước khi cutover

- [ ] Tài nguyên v2 đúng queue/exchange type, durable/arguments, policies, permissions và DLX/retry.
- [ ] Cluster khỏe, quorum queue v2 đủ replicas; không memory/disk alarms.
- [ ] Dung lượng disk/RAM/FD chịu được v1+v2, transfer/replay và failover.
- [ ] Publisher feature flag/outbox quyết định route đúng, có khả năng freeze/retry.
- [ ] Consumer v2 support schema/idempotency, manual ACK và retry/DLQ.
- [ ] Nguồn v1 không còn publish mới trong phương án A; pending confirm/outbox được đối soát.
- [ ] Shovel/bridge `on-confirm`, không có nguồn chuyển vòng lại queue cũ.
- [ ] V1 ready=0 và unacked=0 ổn định **nếu kế hoạch yêu cầu drain toàn bộ**.
- [ ] Test mandatory returns, unknown confirm, consumer redelivery và duplicate event đã PASS.
- [ ] Owner/data steward/chuyên trách vận hành phê duyệt mốc chuyển và rollback.

### 14.2. Dashboard phải có cả v1 lẫn v2

| Nhóm | Metrics và ý nghĩa |
| --- | --- |
| Routing | Publish rate theo exchange version, unroutable returns, mandatory failures |
| Publisher | Confirm ACK/NACK/timeout, reconnects, pending outbox theo target version |
| Queue | Messages ready/unacked/bytes, publish/ack/redeliver, consumers theo v1/v2 |
| Shovel | Running/errors, transferred rate, retries, source/dest in-flight |
| Quorum | Leader/members online, availability, replica sync/catch-up |
| Business | Unique processed event IDs, duplicate attempts, DB commits, p95 lag |
| Reliability | DLQ/retry counts, TTL expiration, poison-message backlog |
| Resources | Disk free/headroom mỗi node, RAM watermark, CPU, FD, network/IO |
| Topology | Active bindings, user/permissions, policy resolution và auto-declare conflicts |

RabbitMQ CLI đọc nhanh:

```bash
rabbitmqctl -p orders-prod list_queues \
  name type state consumers messages_ready messages_unacknowledged

rabbitmqctl -p orders-prod list_exchanges name type durable
rabbitmqctl -p orders-prod list_bindings
rabbitmq-diagnostics alarms
rabbitmqctl cluster_status
```

Với Prometheus `rabbitmq_prometheus`, scrape **từng node** và dùng queue/connection metrics theo version exporter. Không dùng tổng message count cả cluster làm nguồn duy nhất: một node v2 thiếu disk/quorum có thể nguy hiểm dù trung bình nhìn vẫn đẹp.

### 14.3. Cờ rollback phải dễ hiểu

```text
PREPARE   -> có thể hủy, không có live traffic v2.
QUIESCE   -> có thể mở lại v1 sau khi xác minh pending outbox/confirm.
MOVE      -> source đã ACK một phần: KHÔNG quay lại v1 đơn giản.
CUTOVER   -> v2 đã xử lý event: rollback yêu cầu reconciliation.
RETIRE    -> v1 bị xóa: chỉ có thể restore từ nguồn dữ liệu/backup thực.
```

Bắt buộc ghi **mốc không thể rollback đơn giản** trong change ticket.

## 15. Rollback và xử lý sự cố khi chuyển đổi thất bại

| Triệu chứng | Nguyên nhân khả dĩ | Hành động an toàn |
| --- | --- | --- |
| `PRECONDITION_FAILED` khi app mới chạy | App redeclare queue tên cũ với type/arguments khác | Dừng app phiên bản mới, dùng v2 name; không xóa v1 để "chữa lỗi" |
| Producer confirm timeout | Node/network/quorum/resource alarm hoặc kết quả publish chưa rõ | Giữ outbox, retry idempotent, phân biệt UNKNOWN với NACK |
| Message v2 không đến | Sai exchange/routing/binding/vhost/permission | Kiểm tra returns, route matrix; freeze publish nếu có nguy cơ mất |
| V1 và v2 cùng nhận một event | Dual binding hoặc dual publish | Dừng thêm nguồn trùng, kiểm tra dedup; không purge bừa |
| V2 backlog tăng, consumer không bắt kịp | Quorum IO/replication/DB capacity thấp hơn kế hoạch | Giảm replay, tăng resources hợp lý, giữ v1 chưa xóa |
| Shovel source không giảm | Source có consumer cạnh tranh, chưa auth hoặc destination lỗi | Dừng nguồn cạnh tranh theo plan; xem Shovel status/logs |
| Source đã giảm nhưng v2 có duplicate | on-confirm ACK source thất lạc/retry | Dedup theo event ID, đối soát commits; không coi là mất dữ liệu |
| V2 quorum không khỏe | Replica offline, disk pressure, cluster partition | Dừng cutover, phục hồi quorum, không force-delete member |
| DLQ/retry chạy sai | Chưa provision policy/DLX v2, message rejected | Chặn release, sửa topology và replay có kiểm soát |
| Old queue tự xuất hiện lại | Java/Spring RabbitAdmin/IaC khai báo lại v1 | Sửa source of truth, không xóa loop |
| Event thứ tự sai | V1/v2 đồng thời có consumers hoặc retried event | Áp per-key barrier/sequence check, tạm dừng consumer khi cần |

### 15.1. Rollback khi chưa có message v2

Nếu v2 mới được khai báo nhưng chưa nhận live data:

1. Không cho producer bật target v2.
2. Dừng/rollback consumer v2.
3. Giữ v1 hoạt động như trước.
4. Chỉnh đúng topology code/config nếu lỗi; không cần xóa v2 ngay.
5. Sau điều tra, có thể thử lại trong cửa sổ khác.

### 15.2. Rollback khi đã chuyển một phần backlog

**Không chỉ đổi publisher từ v2 về v1**: Shovel có thể đã ACK nhiều events trong v1, những messages đó **không còn nằm ở source**.

Tùy state:

- **Đã move nhưng chưa business commit v2:** cân nhắc bridge ngược v2 → v1 hoặc chuyển trực tiếp old consumer sang v2, theo kế hoạch có confirm/dedup; không chạy Shovel hai chiều gây loop.
- **Đã business commit v2:** trước tiên đối soát DB business state và event IDs; đảo flow không được phép thực hiện side effect lần nữa.
- **Đã xóa v1:** chỉ có thể dựng lại topology từ definitions/IaC; phục hồi messages cần nguồn event log/outbox hoặc bản sao dữ liệu độc lập, không phải chỉ import definitions.

Mọi reverse transfer phải dùng **một chiều, nguồn/đích rõ, idempotency, permissions, và checkpoint**, không chạy vội khi đang có live publishers/consumers ở hai phía.

### 15.3. Khi nào dừng hẳn migration?

Dừng và phát cảnh báo nếu:

- V2 không có quorum hoặc node disk gần `disk_free_limit`.
- Source/target message counts không giải thích được và thiếu event-ID reconciliation.
- Publisher confirm/mandatory returns bất thường, outbox không giữ được event pending.
- DLQ/retry tăng bất ngờ hoặc consumer side effects duplicate.
- Không còn cách xác minh user/permission/policy đúng.
- Người trực không có quyền/khả năng rollback an toàn.

**Dừng migration không đồng nghĩa xóa v2 hoặc xóa source v1.** Để nguyên trạng thái có bằng chứng, ổn định workload, rồi đánh giá next step.

## 16. Câu hỏi tự kiểm tra và bài tập

### Câu 1 — Có đổi type bằng `queueDeclare` được không?

> **Không.** Queue type là thuộc tính bất biến. Nếu redeclare cùng tên với arguments không tương đương, broker có thể trả `406 PRECONDITION_FAILED`. Tạo `q.v2` đúng type ngay từ đầu.

### Câu 2 — Vì sao phải lưu exchange target trong outbox record?

> Để event chưa confirm **không tự nhảy sang version khác** khi feature flag được đổi giữa retry, tránh double routing và giúp reconciliation.

### Câu 3 — Shovel `on-confirm` có bảo đảm exactly-once business không?

> **Không.** Source chỉ ACK sau dest confirm, giúp giảm nguy cơ mất message nhưng destination có thể nhận duplicate nếu ACK source thất lạc. Consumer vẫn cần idempotency.

### Câu 4 — Một exchange có hai bindings cùng routing key tới v1/v2 có phải load balancing?

> **Không.** Message có thể được route tới **cả hai queues**, mỗi bên nhận một bản. Load balancing chỉ xảy ra giữa consumers cùng một queue, không phải giữa queue khác nhau cùng match.

### Câu 5 — V1 `messages_ready=0` là đủ để xóa chưa?

> **Chưa.** Kiểm tra `messages_unacknowledged`, publishers còn gửi, retry/DLQ, Shovel pending và owner approval. ACK chưa rõ kết quả có thể gây redelivery/duplicate.

### Câu 6 — Không cho producer dừng thì chọn chiến lược nào?

> Dùng versioned routing theo event/outbox, cho v1 drain riêng và v2 xử lý events mới nếu chấp nhận ordering tradeoff; hoặc dual-publish shadow **không side effect**. Phải giải thích duplicate/order contract trước.

### Câu 7 — Đã xóa queue v1 nhưng cần rollback, definitions export có khôi phục message không?

> **Không.** Definitions chỉ khôi phục topology, không chứa messages. Cần nguồn sự thật như outbox/event log, bản sao dữ liệu hoặc backup/restore được kiểm chứng.

### Câu 8 — Tại sao không bật consumer v2 khi Shovel đang chuyển backlog nếu cần FIFO?

> Vì events sau cutover có thể được xử lý trước events cũ, Shovel/consumer có thể cạnh tranh và retries phá thứ tự. Cần barrier/sequence hoặc đợi transfer hoàn tất rồi bật consumer.

### Câu 9 — Queue v1 classic có `exclusive=true`, muốn chuyển thành quorum durable cần làm gì?

> Đánh giá lại lifecycle và consumer ownership; **không** copy cấu hình exclusive/auto-delete lên quorum. Tạo queue v2 bền với semantics phù hợp rồi chuyển traffic bằng quy trình riêng.

### Câu 10 — Thay queue bằng stream thì chỉ thay `x-queue-type` là đủ?

> **Không.** Stream có retention và offsets, message không bị xóa bởi consumer ACK như work queue. App cần quyết định offset và kiểm thử replay/lag.

### Bài tập tính dung lượng

Một queue v1 có **500.000 messages**, payload trung bình **2 KiB**. Cần chuyển sang quorum queue v2 ba replicas; thêm safety factor **1,5** trên payload replicated, chưa tính WAL/metadata của nguồn.

```text
Logical payload = 500.000 × 2.048
                = 1.024.000.000 bytes ≈ 0,954 GiB

Three replicas  = 3.072.000.000 bytes ≈ 2,86 GiB

Planning reserve giả định ×1,5:
                = 4.608.000.000 bytes ≈ 4,29 GiB
```

**Đáp án:** v2 cần ngân sách tăng thêm tối thiểu theo giả định **4,29 GiB tổng trên ba replicas** trước khi cộng v1, WAL/index, compaction, DLQ, outbox và `disk_free_limit`. Phải phân bổ theo từng node thực, không lấy tổng cluster làm kích thước một PVC.

### Bài tập thiết kế

Hãy chọn chiến lược cho ba yêu cầu:

| Yêu cầu | Gợi ý |
| --- | --- |
| Hệ thống có outbox, cho phép tạm dừng publish 5 phút, yêu cầu thứ tự toàn queue | **A:** freeze → move → cutover, gate theo ACK/IDs |
| Webhook notifications chấp nhận out-of-order, traffic liên tục | **B:** versioned routing, drain v1, consume v2 song song, idempotent |
| Kiểm tra schema mới nhưng không được phát email hai lần | **C:** dual-publish v2 vào **shadow validation** không có side effect |

Không có chiến lược phổ quát cho mọi workload. Kết quả của bài tập phải thể hiện **event ownership, duplicate handling, ordering, replay, resource headroom và rollback**.

## Tài liệu tham khảo

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declarations, `x-arguments`, immutable attributes, equivalence và `406 PRECONDITION_FAILED`.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): default queue type (DQT), metadata và giới hạn đổi type trên queue đang tồn tại.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft members, durability, delivery-limit, DLX và resource trade-offs.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream declaration, retention, `x-stream-offset` và consumption semantics.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, routing, binding và thay đổi topology.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): consume/republish, source ACK, destination confirms và use cases.
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic): `ack-mode=on-confirm`, source/destination URI, runtime parameters và lifecycle.
- [RabbitMQ — Blue-Green Upgrade](https://www.rabbitmq.com/docs/blue-green-upgrade): dựng tài nguyên/cluster mới và chuyển traffic.
- [RabbitMQ — Migrating from Classic Mirrored Queues to Quorum Queues (2025)](https://www.rabbitmq.com/blog/2025/07/29/latest-benefits-of-rmq-and-migrating-to-qq-along-the-way): giới hạn chuyển in-place và phương án blue-green.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): giới hạn của confirms, manual ack và xử lý duplicate.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue metrics, backlog, alarm và thông tin giám sát cần trong cutover.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declarable beans, RabbitAdmin và topology auto-redeclaration.
- [Spring AMQP — Connection Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recovery, auto declaration và message processing reliability.

**Ghi nhớ:** khi muốn đổi `x-queue-type` hoặc exchange topology có rủi ro, **đừng biến resource cũ tại chỗ**. Hãy tạo một **topology có phiên bản mới**, đảm bảo routing/permissions/queue type, **đưa message vào đúng một đường** hoặc kiểm soát duplicate bằng event ID, di chuyển backlog với destination confirm và source ACK, rồi chỉ retire v1 sau khi đã đối soát. Một migration thành công phải **giữ được dữ liệu và hợp đồng nghiệp vụ**, chứ không chỉ làm queue cũ biến mất khỏi Management UI.
