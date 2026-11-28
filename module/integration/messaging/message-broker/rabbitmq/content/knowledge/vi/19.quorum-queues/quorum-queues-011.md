# Giới hạn tính năng, chi phí tài nguyên và bài toán không phù hợp với RabbitMQ quorum queue

## 1. Một câu hỏi trước khi chọn quorum queue

Bạn thiết kế RabbitMQ cho một hệ thống thương mại điện tử. Có ba loại thông điệp:

- `OrderPaid`: nếu mất, đơn hàng và thanh toán có thể sai lệch; cần lưu bền, replicate và xử lý lại an toàn.
- `typing-indicator`: mỗi giây có hàng nghìn tín hiệu “người dùng đang gõ”, giá trị của tín hiệu biến mất sau vài giây.
- `RPC reply`: mỗi HTTP request muốn một reply queue tạm, xóa khi request/connection kết thúc.

Cả ba đều dùng exchange, routing key, queue, publisher và consumer. Nhưng **không nên mặc định chọn quorum queue cho cả ba**. Quorum queue là replicated, durable Raft queue: một thông điệp được chấp nhận an toàn sau quá trình ghi/đồng thuận giữa các members, đổi lại có chi phí I/O, network, bộ nhớ metadata, vận hành và các giới hạn về kiểu queue.

~~~mermaid
flowchart TD
    M["Một loại message mới"] --> CRIT{"Mất message ảnh hưởng<br/>tính đúng nghiệp vụ?"}
    CRIT -->|"Có"| REP{"Cần replicate và<br/>queue xử lý công việc?"}
    REP -->|"Có"| QQ["Quorum queue<br/>+ confirms + manual ACK"]
    REP -->|"Cần replay/fan-out"| ST["Stream / super stream"]
    CRIT -->|"Không"| TEMP{"Queue sống rất ngắn<br/>hoặc exclusive?"}
    TEMP -->|"Có"| CQ["Classic queue tạm"]
    TEMP -->|"Không"| PERF["Đo classic/quorum/stream<br/>theo SLA thực tế"]
~~~

**Không có queue type tốt nhất cho mọi bài toán.** Quorum queue phù hợp với **long-lived, critical work queues**; classic queue và RabbitMQ Streams tồn tại vì các semantics và chi phí khác nhau. Kết luận cần xuất phát từ mục tiêu tin cậy, latency/throughput, backlog, replay và topology, không phải từ mong muốn “bật HA cho tất cả”.

Bài thuộc chương **Quorum queue** của module xây dựng messaging bất đồng bộ với RabbitMQ qua Java/Spring AMQP. Nó liên hệ với exchange, binding, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, flow control, bảo mật và vận hành cluster.

## 2. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Chỉ ra **quorum queue được tạo để làm gì** và những workload không phù hợp.
2. Phân biệt **tính năng không hỗ trợ**, **tính năng hỗ trợ có giới hạn** và **tính năng mới thêm theo phiên bản**.
3. Giải thích durable, exclusive, server-named queues, consumer exclusivity và global QoS.
4. Đọc đúng bảng tính năng message priority của RabbitMQ 3.13, 4.0–4.2 và 4.3+.
5. Phân biệt queue TTL, message TTL, length limit, overflow và dead-letter strategies.
6. Hiểu vai trò Raft leader/followers và yêu cầu majority trong publisher confirms.
7. Ước lượng **replicated payload storage, metadata memory, WAL, network, disk I/O**.
8. Biết tại sao nhiều queues, nhiều members, long backlog và large messages làm tăng chi phí.
9. Chọn **classic queue, quorum queue, stream/super stream** theo use case.
10. Tạo ví dụ Java Client và Spring AMQP có confirms, manual ACK và per-consumer prefetch.
11. Thiết kế benchmark đo tail latency, throughput, failover, backlog và chi phí.
12. Nhận diện tín hiệu bottleneck và chuẩn bị runbook/migration an toàn.
13. Giải thích vì sao quorum replication không tự cung cấp end-to-end exactly-once nghiệp vụ.

> **Nguyên tắc:** Dùng quorum khi **data safety và HA cho queue tồn tại lâu** có giá trị lớn hơn replication cost; dùng công cụ khác khi semantics yêu cầu queue tạm, cực thấp latency, fan-out/replay lớn hoặc long backlog.

## 3. Bản chất: quorum queue là replicated Raft queue, không phải classic queue gắn thêm ba ổ đĩa

Một quorum queue có **leader** và các **followers**. Mọi member giữ trạng thái Raft; để tiếp tục ghi với bảo đảm consensus phải có **majority**.

~~~mermaid
flowchart LR
    P["Publisher"] --> E["Exchange"]
    E --> L["Queue leader<br/>Node A"]
    L <-->|"Raft log"| F1["Follower<br/>Node B"]
    L <-->|"Raft log"| F2["Follower<br/>Node C"]
    L -->|"Publisher confirm<br/>khi majority safe"| P
    L --> C["Consumer"]
    C -->|"Manual ACK"| L
~~~

| Thao tác | Classic queue đơn | Quorum queue |
| --- | --- | --- |
| Enqueue | Xử lý tại queue node, cơ chế storage của classic | Leader ghi và replicate Raft log để commit |
| Durable storage | Có thể durable + persistent | Queue luôn durable; messages được lưu disk theo cơ chế quorum |
| Node failure | Không có replica queue built-in ở classic hiện đại | Còn majority thì có thể elect leader/recover |
| Mất majority | Không áp dụng tương tự | Các thao tác cần consensus không thể tiếp tục bình thường |
| Disk/network I/O | Một queue node | N members, replicated log qua network |
| Temporary/exclusive | Hỗ trợ | Không phù hợp/không hỗ trợ |
| Strict message priority | Classic hỗ trợ bằng `x-max-priority` | Version-aware, 32 mức ở 4.3+ |

**Một leader + hai followers là ba members**, không phải “ba followers và thêm một leader”. Cluster có năm RabbitMQ nodes không có nghĩa mỗi quorum queue có năm members; mặc định quorum group size là ba nếu cluster đáp ứng.

### 3.1. Majority chỉ theo members của queue

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| N members | Majority Q | Có thể mất tối đa |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Nếu mất hai members của N=3, broker không nên “bỏ Raft” để nhận ghi cho queue còn một member. Data safety tradeoff nghĩa **không còn quorum thì availability của queue bị hạn chế**. Không hứa “HA tuyệt đối”; cần thiết kế placement across failure domains và disaster recovery.

### 3.2. Queue có replicate không thay thế bảo vệ nghiệp vụ

Producer vẫn cần publisher confirms; consumer vẫn cần manual ACK sau durable business processing; retries cần stable event ID và inbox/idempotency. Broker có thể giao lại khi ACK thất lạc hoặc publisher retry sau confirm UNKNOWN. Quorum queue **không tự làm một transaction chung** với PostgreSQL/HTTP hoặc payment API.

## 4. Bộ ba lựa chọn: classic, quorum và stream

| Tiêu chí | Classic queue | Quorum queue | Stream / super stream |
| --- | --- | --- | --- |
| Mục tiêu | Queue chung, có thể tạm | Durable replicated **work queue** | Log append-only để replay/fan-out |
| Replica dữ liệu built-in (RabbitMQ 4.x) | **Không**; classic mirroring đã bỏ | **Có** qua Raft | **Có** theo stream replication |
| Consume xong có xóa message? | Có theo ACK/dequeue semantics | Có theo ACK/compaction | **Không**, giữ theo retention |
| Re-read từ offset quá khứ | Không | Không | **Có** |
| Temporary exclusive reply queue | Phù hợp | **Không** | Không |
| Large fan-out nhiều readers | Queue riêng cho mỗi nhóm; tăng copies | Tương tự, mỗi group có replicated queue | **Phù hợp** với nhiều independent consumers |
| Millions of retained events lâu dài | Cân nhắc workload | **Không tối ưu** cho backlog cực sâu | **Thường phù hợp hơn** |
| Poison handling built-in | Không giống quorum | Delivery limit, DLX | Thiết kế retention/consumer offset riêng |
| Publisher confirms | Có | Có, quorum-safe | Theo stream protocol/producer confirms |
| Cost mỗi queue | Nhẹ hơn khi không replicate | Member/Raft/process/metadata cost | Log/replica/consumer offset management |

**Lưu ý:** “Classic rẻ hơn” là nhận định tương đối cho một số workloads, không phải benchmark toàn cục. Quorum 4.1+ được tối ưu mạnh, có thể **throughput tốt hơn classic trong một số cấu hình và kích thước messages**. Phải benchmark đúng phiên bản và SLA.

### 4.1. Không dùng classic mirroring từ RabbitMQ 4.0

RabbitMQ 4.0 đã loại bỏ **classic mirrored queues**. Classic queue 4.x không phải đường tắt để có HA replicated queue. Nếu bắt buộc replicate và giữ queue consume-destructive semantics, cân nhắc quorum. Nếu cần replay và fan-out lớn, cân nhắc stream.

### 4.2. Một RabbitMQ cluster có thể dùng cả ba

Trong cùng hệ thống:

~~~text
orders.paid          -> quorum queue (critical long-lived work)
rpc.reply.<client>   -> classic exclusive/auto-delete queue
notifications.audit  -> stream (retention + replay)
typing.temporary     -> classic/ephemeral design
~~~

Không phải buộc toàn module dùng một queue type. Mỗi queue có **contract** và operational SLO riêng.

## 5. Feature matrix theo RabbitMQ 4.4

| Tính năng | Classic | Quorum | Ghi chú quan trọng |
| --- | --- | --- | --- |
| Non-durable queue | Có | **Không** | Quorum luôn durable |
| Exclusive queue | Có | **Không** | Quorum không gắn lifecycle một connection |
| Server-generated queue name | Có | **Không** | Không dùng `queueDeclare("",...)` cho quorum |
| Exclusive consumer | Có | **Không** | Quorum dùng Single Active Consumer |
| Single Active Consumer | Có | Có | `x-single-active-consumer=true` tại declaration |
| Consumer priorities | Có | Có | Khác với message priorities |
| Message priorities | Có | Có | Quorum strict 0–31 từ RabbitMQ 4.3 |
| Global QoS prefetch | Có | **Không** | Dùng per-consumer prefetch |
| Message TTL | Có | Có | Quorum TTL tăng metadata memory |
| Queue TTL (`expires`) | Có | **Có giới hạn** | Redeclare không gia hạn lease như classic |
| Queue length / bytes | Có | Có | `reject-publish-dlx` không hỗ trợ |
| DLX | Có | Có | Quorum có at-least-once strategy tùy cấu hình |
| Poison-message handling | Không built-in như quorum | Có | `delivery-limit`, version-aware |
| Delayed retry native | Không theo cơ chế quorum | Có từ 4.3 | Backoff tuyến tính theo count |
| Consumer timeout riêng của quorum | Không theo cơ chế quorum | Có từ 4.3 | Không nhầm timeout của client |
| Replicated membership | Không | Có | Cần quorum và vận hành members |

Bảng là tình trạng **RabbitMQ 4.4**; không áp dụng nguyên bảng cho 3.13, 4.0–4.2. Đặc biệt **message priority của quorum** có thay đổi lớn theo phiên bản, xem mục 12.

## 6. Giới hạn cứng: durable, exclusive, auto-delete và server-named queues

Quorum queue được xây dựng cho **queue tồn tại lâu**, nên những hành vi gắn queue vào lifecycle ngắn của client không phù hợp.

### 6.1. Quorum phải durable

~~~java
Map<String, Object> args = Map.of("x-queue-type", "quorum");

channel.queueDeclare(
    "orders.critical",
    true,  // durable=true
    false, // exclusive=false
    false, // autoDelete=false
    args
);
~~~

Đặt `durable=false` cho quorum là không hợp lệ: Raft log/persistence không được thiết kế để queue biến mất chỉ do broker restart. Nếu muốn ephemeral queue, chọn classic và quản lý lifecycle.

### 6.2. Exclusive queue không được hỗ trợ

Một classic exclusive queue có thể gắn với một connection. Quorum queue replicated không có ý nghĩa khi một connection mất mà cả một Raft group cần bị xóa. Không dùng pattern:

~~~java
Map<String, Object> args = Map.of("x-queue-type", "quorum");
// CHỦ Ý SAI trong lab: exclusive=true
channel.queueDeclare("lab.bad.exclusive",
    true, true, false, args);
~~~

Đây là **anti-example**, không được chạy trên broker production.

### 6.3. Server-generated queue name không phù hợp

~~~java
// Classic queue cho RPC reply, server sinh tên:
String replyTo = channel.queueDeclare().getQueue();

// Không chuyển máy móc pattern này thành:
// x-queue-type=quorum + queue name rỗng.
~~~

Quorum queue không hỗ trợ server-generated names như classic. Không tạo hàng nghìn quorum reply queues mỗi phút.

### 6.4. Auto-delete và transient lifecycle

Quorum queues không dành cho auto-delete/transient topology; khai báo queue với `autoDelete=true` để gắn vào số consumers không phải cách thiết kế chính xác. Với reply/connection-scoped queues, dùng classic `exclusive/autoDelete`. Nếu cần giữ nhiều results lâu dài thì dùng **một durable service queue** hoặc stream tùy contract, không “quorum hóa” hàng triệu phiên tạm.

## 7. Consumer exclusivity khác Single Active Consumer

**Exclusive consumer** trên classic queue là một AMQP subscription duy nhất được phép hoạt động. Quorum queue **không hỗ trợ exclusive consumer theo cùng cách**; từ RabbitMQ docs, cờ exclusive của `basic.consume` với quorum bị bỏ qua.

**Single Active Consumer (SAC)** có nghĩa nhiều consumers có thể đăng ký, nhưng broker chỉ cấp messages cho **một active consumer** tại một thời điểm, chuyển sang standby khi active mất.

~~~mermaid
flowchart LR
    QQ["Quorum queue<br/>x-single-active-consumer=true"] --> A["Consumer A<br/>ACTIVE"]
    QQ -.-> B["Consumer B<br/>STANDBY"]
    QQ -.-> C["Consumer C<br/>STANDBY"]
    A -.->|"Disconnected"| B
~~~

Khai báo:

~~~java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-queue-type", "quorum");
arguments.put("x-single-active-consumer", true);
channel.queueDeclare(
    "orders.serial", true, false, false, arguments);
~~~

SAC **không** đồng nghĩa “exactly-once” hoặc strict business order nếu producer publishes từ nhiều channels và consumer có retries. Cần idempotency, version checks và `prefetch` phù hợp.

## 8. Global QoS không được hỗ trợ; per-consumer QoS vẫn hoạt động

Quorum queue không hỗ trợ AMQP 0-9-1 **global prefetch** khi một channel đặt tổng hạn mức cho tất cả consumers trên channel.

~~~java
// ĐÚNG: per-consumer prefetch
channel.basicQos(32, false);

// SAI nếu consume quorum queue trên channel bật global QoS:
channel.basicQos(32, true);
~~~

Trường hợp sai có thể làm channel bị RabbitMQ đóng/báo lỗi. Không nên copy client helper cũ dùng `global=true` từ hệ thống classic queues sang quorum mà không kiểm tra.

### 8.1. Prefetch không phải replica count

- `prefetch=32`: consumer có thể giữ một số deliveries chưa ACK.
- `group-size=3`: queue có ba Raft members.
- `concurrency=8`: application có tám consumers/threads theo configuration.

Ba biến độc lập. Prefetch quá cao làm tăng in-flight bytes và số messages có thể redeliver khi worker crash; prefetch quá thấp có thể làm throughput giảm do RTT/handler latency.

### 8.2. Không coi “prefetch=1 luôn an toàn nhất” là tối ưu

Prefetch=1 hữu ích cho một số workloads cần serial processing hoặc lab, nhưng ở quorum queue có high throughput, batching và nhiều network round trips, prefetch vừa phải thường hiệu quả hơn. Benchmark cùng downstream capacity; không bật `autoAck=true` chỉ để tăng benchmark numbers.

## 9. Queue type cố định khi khai báo: không nâng classic thành quorum bằng policy

`x-queue-type=quorum` xác định **loại queue lúc declaration**. RabbitMQ policy không biến queue classic đã tồn tại thành quorum.

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);
channel.queueDeclare("orders.critical",
    true, false, false, args);
~~~

Nếu queue `orders.critical` đã tồn tại dưới dạng classic, việc redeclare với `x-queue-type=quorum` thường gây **`PRECONDITION_FAILED`**/property inequivalence hoặc không đổi type trong các chế độ relaxed checks. Tuyệt đối không diễn giải một redeclare “không báo lỗi” thành migration dữ liệu đã hoàn tất.

Cần kế hoạch **blue-green queue migration**: tạo quorum queue mới có tên khác, tạo bindings, dual-publish/handoff có kiểm chứng, drain queue cũ, consumer idempotency, switch traffic và rollback plan. Không xóa một classic queue còn backlog để sửa lỗi type ngay tại production.

## 10. TTL của quorum queue: có hỗ trợ nhưng không hoàn toàn giống classic

Quorum queues hỗ trợ **message TTL**, **per-message TTL** và **queue TTL**, nhưng phải phân biệt chúng:

| Tính năng | Ý nghĩa | Với quorum cần nhớ |
| --- | --- | --- |
| `x-message-ttl` | Thời gian sống của từng message trong queue | Hỗ trợ; expired messages có thể DLX |
| `expiration` trên publish | TTL theo message properties | Hỗ trợ |
| `x-expires` / policy `expires` | Xóa queue khi unused đủ lâu | Có hỗ trợ **một phần**; lease không được renew bởi redeclare |
| `max-length` | Số messages được phép tồn | Không phải TTL |
| `dead-letter-exchange` | Điểm đến khi rejected/expired/overflow | Phải có exchange/binding phù hợp |

### 10.1. Tránh đánh đồng message TTL và queue TTL

~~~text
Message TTL = 10 giây:
  Event E hết hạn -> E bị loại/DLX;
  queue vẫn tồn tại.

Queue TTL = 10 phút unused:
  Queue có thể bị xóa theo chính sách.
  Không có nghĩa mọi event trong queue “ngủ 10 phút rồi retry”.
~~~

`x-expires` không phải phương pháp delayed retry. Quorum queue **không phù hợp** để sinh vô số queues chỉ để chờ TTL rồi auto-delete.

### 10.2. Caveat queue TTL khi redeclare

Trong feature matrix RabbitMQ 4.4: queue TTL được hỗ trợ **partially**, vì **queue re-declaration không gia hạn queue lease** như classic. Nếu ứng dụng dựa vào thao tác redeclare định kỳ để giữ một queue tạm tồn tại, chuyển sang quorum có thể phá behavior.

### 10.3. TTL cũng có chi phí memory

Theo RabbitMQ quorum queue docs, việc dùng **bất kỳ dạng message TTL** có thể làm tăng metadata overhead khoảng **16 bytes/message**, bên cạnh index metadata. Nhân với số pending messages và number of replicated members để lên kế hoạch sizing; đừng chỉ nhìn payload bytes.

## 11. Length limits và overflow: có nhưng không phải strict admission control tuyệt đối

Quorum queues hỗ trợ `max-length`, `max-length-bytes` và hai chiến lược overflow:

- `drop-head`: loại messages cũ theo policy để nhường chỗ.
- `reject-publish`: cố từ chối publications mới khi đạt ngưỡng.

**Không hỗ trợ** `reject-publish-dlx` như classic queue.

### 11.1. `reject-publish` có thể overshoot ngưỡng

RabbitMQ báo trạng thái đầy cho publisher channels, nhưng messages đang in-flight có thể vẫn được nhận. Vì vậy khi đặt:

~~~json
{
  "max-length": 10000,
  "overflow": "reject-publish"
}
~~~

**Không** hứa “sẽ không bao giờ vượt đúng 10.000 messages”. Limit là một guardrail, không phải transaction-wide hard capacity constraint. Với hard business quota phải có admission control ở application/database.

### 11.2. Mẫu policy cho nguồn quorum quan trọng

~~~bash
rabbitmqctl set_policy qq-orders-capacity \
  '^orders[.]critical[.]' \
  '{"max-length-bytes":1073741824,"overflow":"reject-publish"}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

Policy này là ví dụ, cần đặt đúng vhost và regex chỉ match các queues mục tiêu. Không áp dụng cứng 1 GiB cho production mà chưa tính payload, replication overhead, retention và expected bursts.

### 11.3. Drop-head có thể làm mất message đang chờ xử lý

Nếu queue có `drop-head`, những messages lâu nhất có thể bị loại do pressure/limits ngay cả khi business chưa hoàn thành. Điều này mâu thuẫn với mục tiêu **không được mất order/payment events**. Chọn `reject-publish`, publisher confirms, outbox/backpressure hoặc terminal handling tùy SLA. Thay một policy có thể đổi semantics và ảnh hưởng data.

### 11.4. Không dùng queue length như giới hạn bytes chính xác

Message count không bằng disk bytes, vì body size/headers/WAL/compaction khác nhau. `max-length-bytes` không bao gồm mọi replicated/log/storage overhead; phải theo dõi disk thực tế, không chỉ bytes ở policy.

## 12. Message priority: không được gọi “quorum không hỗ trợ priority” cho mọi phiên bản

Đây là thay đổi quan trọng theo RabbitMQ releases.

| RabbitMQ version | Quorum message priorities | Điều cần biết |
| --- | --- | --- |
| **3.13.x và cũ hơn** | **Không hỗ trợ** message priority | Dùng classic hoặc tách work streams |
| **4.0–4.2** | **Hai mức nội bộ** | Normal `priority 0–4`, high `priority >4`; pha khoảng **2 high : 1 normal** |
| **4.3+** | **32 mức strict (0–31)** | Giá trị ngoài dải được clamp, default priority của quorum là **4** |
| **4.4** | Giữ mô hình strict của 4.3 | Không cần `x-max-priority` |

### 12.1. Hai mức 4.0–4.2 không phải strict priority

~~~text
Messages:
  critical: priority=8
  normal:   priority=2

Quorum 4.2:
  high bucket / normal bucket
  approximate 2 high deliveries : 1 normal delivery
  fairness, không phải strict 0..31.
~~~

Một queue classic `x-max-priority=10` không thể được chuyển máy móc sang quorum 4.2 rồi kỳ vọng 10 mức scheduling.

### 12.2. RabbitMQ 4.3+: strict 0–31

~~~java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .priority(20)
        .deliveryMode(2)
        .build();

channel.basicPublish(
    "orders.events",
    "order.critical",
    true,
    props,
    body);
~~~

- Quorum queue ở 4.3+ **mặc định có toàn bộ dải 0–31**.
- `x-max-priority` là argument của classic queues, bị quorum bỏ qua.
- Không có priority field ⇒ **priority 4** ở quorum 4.3+ (khác default 0 ở classic).
- Message priority cao được dispatch trước thấp theo queue semantics, **nhưng** messages đã prefetch/unacked ở consumer không bị thu hồi.
- Returned messages (`reject`/`nack`/`modify`) đi vào returns queue theo thứ tự được return, không giữ original priority khi redeliver.
- Dùng nhiều priority classes có thể gây unfairness/bias; không lấy priority làm business version ordering.

### 12.3. Priority không thay isolation và capacity

Nếu “tác vụ khẩn” không được phép chờ sau millions of normal messages, cân nhắc **queue riêng có dedicated consumer capacity** thay vì ưu tiên trong một queue duy nhất. Quorum strict priority 4.3 vẫn không bảo đảm deadline nếu downstream xử lý chậm hoặc consumer prefetch quá lớn.

## 13. Consumer priorities, SAC và message priority là ba thứ khác nhau

| Cơ chế | Đối tượng được ưu tiên | Ví dụ |
| --- | --- | --- |
| Message priority | Thứ tự dispatch giữa messages | `PaymentFailed(priority=20)` trước batch normal |
| Consumer priority | Consumer nào nhận trước khi nhiều consumers available | Primary workers trước standby workers |
| Single Active Consumer | Chỉ một consumer active tại một thời điểm | Serial inventory handler, standby failover |

Quorum queue hỗ trợ consumer priority và SAC. **SAC không phải exclusive consumer**. Cấu hình SAC lúc declare bằng `x-single-active-consumer=true`, không chỉ qua user policy động.

Khi workload yêu cầu absolute ordering theo aggregate, vẫn cần **version gate hoặc key partitioning** và chịu được retry/redelivery. Không gộp message priority, consumer priority và Raft leader election thành một cơ chế chung.

## 14. Poison message handling: cứu broker nhưng không giải quyết mọi lỗi nghiệp vụ

Quorum queue theo dõi failed delivery attempts và có `delivery-limit`. Từ RabbitMQ **4.0**, giá trị mặc định là **20** nếu không override.

Khi vượt giới hạn, broker:

- Dead-letter theo DLX nếu được cấu hình; hoặc
- **Drop message** nếu không có DLX phù hợp.

~~~mermaid
flowchart LR
    Q["Quorum source"] --> C["Consumer"]
    C -->|"Failed return/requeue"| Q
    Q --> LIMIT{"Vượt delivery-limit?"}
    LIMIT -->|"Không"| C
    LIMIT -->|"Có"| DLX{"Có DLX?"}
    DLX -->|"Có"| PK["Parking / DLQ"]
    DLX -->|"Không"| DROP["Drop"]
~~~

### 14.1. Từ 4.3: `basic.nack` không tăng failed delivery count

Một consumer dùng `basicNack(tag,false,true)` vô hạn có thể **không chạm limit**, vì ở 4.3+ NACK return **không tăng `x-delivery-count`**. Ngược lại `basicReject(tag,true)` tăng failed counter.

| Hành động ở 4.3+ | Failed count | Hệ quả |
| --- | --- | --- |
| `basicReject(tag,true)` | Tăng | Có thể chạm limit |
| `basicNack(tag,false,true)` | Không tăng do NACK | Có thể hot loop mãi |
| Connection crash với unacked | Tăng | Có thể nhiều messages cùng tăng |
| `basicReject(tag,false)` | Dead-letter ngay | `x-death.reason=rejected` thường |
| Broker vượt delivery limit | Terminal DLX/drop | `x-death.reason=delivery_limit` nếu DLX |

**Không lấy `delivery-limit` làm business retry budget qua mọi publications**: publisher có thể gửi lại cùng `eventId` thành một broker message mới, counter mới. Consumer vẫn cần inbox/idempotency.

### 14.2. Prefetch lớn và crash batch

Nếu một consumer prefetch 100 messages, process crash trước ACK, nhiều unacked deliveries có thể cùng bị coi failed. Lặp lại có thể đưa **cả messages không có payload lỗi** tiến sát limit. Tune prefetch theo handler time/capacity, không chỉ throughput benchmark.

## 15. Dead-lettering: nguồn quorum không tự có guarantee at-least-once

Quorum queue hỗ trợ DLX. Mặc định source dùng `at-most-once` dead-letter strategy; broker republish nội bộ có failure windows nếu target unavailable hoặc routing sai.

Muốn **at-least-once DLX**:

- Source là quorum queue.
- `dead-letter-strategy=at-least-once`.
- `overflow=reject-publish`.
- Có `dead-letter-exchange` tồn tại, bindings/routing tới target.
- Feature flag yêu cầu của broker/version được bật (`stream_queue` nếu version cần).
- Có disk/memory/headroom và monitoring cho pending dead letters.

~~~bash
rabbitmqctl set_policy qq-safe-dlx \
  '^orders[.]critical[.]' \
  '{"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"orders.dead"}' \
  --priority 10 \
  --apply-to quorum_queues
~~~

Đây là policy **minh họa**. Nếu queue source dùng default `drop-head`, at-least-once strategy không đạt yêu cầu. Nếu target không confirm, source có thể giữ dead letters làm queue đầy và chặn producer. Khi internal worker retry, target **có thể nhận duplicates**.

### 15.1. Cái giá của at-least-once DLX

Quorum queue leader chạy internal dead-letter consumer; theo docs worker mặc định prefetch **32 messages**, có thể giữ message bodies trong memory và chờ target confirms. Mỗi source queue bật strategy này tạo thêm work/CPU/memory. Với nhiều queues và DLQ outage, backlog/pending dead letters có thể là bottleneck lớn.

### 15.2. Đổi strategy có nguy cơ làm mất dữ liệu đang chờ

Đổi từ at-least-once sang at-most-once, hoặc đổi overflow về drop-head, có thể khiến các unconfirmed dead letters ở source bị loại. Không sửa policy nóng để “xả disk” nếu chưa có data recovery/approval và operator xác nhận queues affected.

### 15.3. Persistent bit vẫn nên đặt khi publish

Quorum queue lưu message lên disk **bất kể delivery_mode của message**. Nhưng khi source dead-letter, original delivery mode được giữ lại. Nếu target classic durable cần survive restart, hãy publish source message với `deliveryMode=PERSISTENT` ngay từ đầu. Không hiểu persistence ở source là phép màu làm target transient message bền theo tất cả queue types.

## 16. Native delayed retry của quorum từ RabbitMQ 4.3

Từ 4.3, quorum queue hỗ trợ delayed retry cho returned deliveries, giảm immediate requeue hot loop và có linear backoff. Một policy ví dụ:

~~~bash
rabbitmqctl set_policy qq-delay \
  '^orders[.]critical[.]' \
  '{"delayed-retry-type":"failed","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --priority 20 \
  --apply-to quorum_queues
~~~

Tùy version, có các lựa chọn `disabled`, `all`, `failed` và `returned`. Delay dựa trên `delivery-count` với min/max; **`basic.nack` ở 4.3+ không tăng failed count**, nên không mặc định mỗi NACK làm delay dài thêm.

### 16.1. Đây không phải business scheduler chung

Native delayed retry thiết kế cho **delivery đã bị return**, không tự thay thế workflow scheduler cần thực thi vào thời điểm chính xác nhiều ngày sau, per-user time zone, cancel/reschedule và exactly-once business deadline. Khi yêu cầu scheduling phức tạp, dùng durable scheduler/DB jobs hoặc hệ thống chuyên trách.

### 16.2. Mẫu retry 5s/30s/120s

Nếu muốn **ba delay tiers tùy lỗi**, đó là bài toán ứng dụng hoặc TTL/DLX stages, không phải linear backoff native quorum tự động cung cấp đúng 5s→30s→120s. Với một work queue và retry buckets, cần durable attempt state/outbox dispatcher và terminal parking.

## 17. Consumer timeout: từ 4.3 không đồng nghĩa xử lý xong

RabbitMQ 4.3+ có timeout dành cho quorum queue consumers. Khi consumer giữ unacknowledged delivery quá hạn, broker có thể return message cho việc xử lý lại và cancel/close consumer/channel theo AMQP protocol semantics.

Điểm quan trọng:

- Consumer callback đã chạy nhưng DB transaction còn xử lý có thể bị timeout.
- Redelivery có thể chạy song song với business operation cũ nếu application chưa dừng đúng cách.
- **Idempotency và compensation** vẫn cần cho external effects.
- Không đặt timeout quá thấp so với handler p99/GC pauses và downstream SLA.
- Không gọi timeout mechanism là “tự ACK an toàn”.
- Những keys `consumer-timeout`, `consumer-disconnected-timeout` cần kiểm tra version và effective policy.

## 18. Các tính năng hỗ trợ nhưng không nên dùng để “biến quorum thành classic”

Quorum vẫn hỗ trợ exchange bindings, manual acknowledgements, message TTL, queue length, queue purge/delete, consumer priorities, Single Active Consumer và nhiều policies.

Tuy nhiên:

- **Durable** không đồng nghĩa cần phục vụ vô số temporary clients.
- **Priority** không đồng nghĩa SLO high-priority messages chắc chắn.
- **Queue TTL** không tạo timer chính xác cho delayed retry.
- **DLX** không tự bảo đảm at-least-once.
- **SAC** không thay transaction ordering/consumer idempotency.
- **Queue length** không phải strict business quota.
- **Raft membership** không tự phân bố đúng AZ trên versions không có AZ-aware placement.
- **Publisher confirms** không tự bảo đảm downstream đã hoàn tất.

Quorum queue là một kiểu queue có **ngữ nghĩa và chi phí cụ thể**, không phải một tùy chọn `ha=true` có thể thêm vào mọi topology mà không thay đổi cách vận hành.

## 19. Chi phí thứ nhất: Raft replication ở đường publish và ACK

Một quorum queue ghi message vào replicated log trên các members. Với N=3, leader thường phối hợp một hoặc hai followers để đạt majority; những followers còn lại cũng phải bắt kịp log theo thời gian.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Queue leader (node A)
    participant F1 as Follower (node B)
    participant F2 as Follower (node C)
    participant C as Consumer
    P->>L: basic.publish(event)
    L->>F1: Replicate Raft entry
    L->>F2: Replicate Raft entry
    F1-->>L: Ack persisted/replicated
    L-->>P: Publisher confirm after majority safe
    L-->>C: Deliver event
    C->>L: basicAck after business commit
    Note over L,F2: ACK/state changes also affect log/storage
~~~

### 19.1. Replication không chỉ gửi payload một lần

So với classic queue một node, quorum queue thường chịu thêm:

- Leader-side Raft state machine work.
- Follower replication network and writes.
- Raft log/WAL/segment files trên nhiều members.
- Consensus coordination, commit index, snapshots/compaction.
- Failover/catch-up traffic và membership operations.
- Queue metadata/index memory trên các nodes hosting members.

**Không** cộng các yếu tố này thành một hằng số “quorum luôn chậm hơn classic 3 lần”. RabbitMQ đã tối ưu mạnh, performance phụ thuộc publish batch, message size, acks, prefetch, disk/RTT, số queues và broker version.

### 19.2. Publisher confirms phải gắn với business event ID

Quorum publisher confirm ACK chỉ được gửi khi message đạt consensus safety theo broker semantics; nếu connection mất trước confirm, publisher có **outcome UNKNOWN**. Retry có thể sinh duplicate, nên phải giữ stable event ID và transactional inbox. Không xem Raft replication là giải pháp dedupe của application.

## 20. Chi phí thứ hai: metadata memory cho mỗi queued message

Theo tài liệu RabbitMQ 4.4, **mỗi quorum queue member process** duy trì index in-memory cho các messages còn ở queue, cần tối thiểu khoảng **32 bytes metadata mỗi message**; nhiều hơn khi returned hoặc có TTL.

### 20.1. Công thức sizing thô

Gọi:

- `K` = số quorum queues tương tự nhau.
- `N` = số members mỗi queue.
- `M` = số messages outstanding/tracked mỗi queue.
- `b` = metadata bytes tối thiểu mỗi message/member (lấy **32 B** theo docs).
- `t` = overhead per-message do TTL (khoảng **16 B** nếu áp dụng theo docs).

Ước tính **chỉ riêng metadata index** trên toàn cluster:

\[
RAM_{\text{index, lower-bound}} \approx K \times N \times M \times b
\]

Với TTL:

\[
RAM_{\text{index+TTL}} \gtrsim K \times N \times M \times (b+t)
\]

Kết quả **không bao gồm** Erlang process heaps, WAL memory, buffers, connections, queue member overhead, messages returned, consumers, OS page cache và replication state. Dấu `\gtrsim` là vì đây là **lower-bound estimate**, không phải quy luật memory cố định từng phiên bản.

### 20.2. Ví dụ số cụ thể

Giả sử:

~~~text
K = 1,000 quorum queues
N = 3 members/queue
M = 30,000 queued messages/queue

Index minimum:
  1,000 x 3 x 30,000 x 32 B
  = 2,880,000,000 B ~= 2.68 GiB toàn cluster.

Nếu mỗi message có TTL:
  + 1,000 x 3 x 30,000 x 16 B
  = 1,440,000,000 B ~= 1.34 GiB bổ sung.

Tổng index+TTL ước lượng >= 4.02 GiB
chưa tính WAL, per-queue processes, runtime, buffers.
~~~

Trong thực tế phân bố memory theo nodes chứa queue members, **không** chia tổng đều cho số nodes cluster nếu placement skew.

### 20.3. Vì sao message size nhỏ không cứu memory metadata?

Quorum index cần ghi vị trí/trạng thái message, dù body chỉ 100 bytes. **30.000 pending tiny messages** vẫn có ~1 MiB index ở mỗi member theo tài liệu. Vì vậy workload có millions of tiny items hoặc rất nhiều queues vẫn có memory pressure dù payload bytes trông nhỏ.

## 21. Chi phí thứ ba: WAL trên mỗi node và Raft segment files

Theo RabbitMQ quorum docs, **các quorum queues trên cùng một node dùng chung WAL** cho Raft operations. WAL được viết disk và có representation trong RAM; khi WAL đạt ngưỡng, broker chuyển entries sang segment files per queue member, rồi giải phóng memory theo thời gian.

~~~mermaid
flowchart LR
    IN["Enqueue / ACK / returns"] --> LEAD["Raft log operation"]
    LEAD --> WAL["Shared WAL per node"]
    WAL --> SEG["Segment files<br/>per queue member"]
    SEG --> COMP["Snapshots + compaction"]
    COMP --> REC["Reclaim obsolete data"]
~~~

### 21.1. Đừng tính WAL 512 MiB * mỗi queue

Tài liệu nêu `raft.wal_max_size_bytes` **mặc định 512 MiB** cho WAL file trên **node**, không phải 512 MiB cấp riêng cho mỗi quorum queue. Nhân 512 MiB với 5.000 queues để sizing là sai.

Một ví dụ cấu hình node-level:

~~~ini
# rabbitmq.conf, minh họa, cần benchmark trước rollout
raft.wal_max_size_bytes = 64000000
~~~

Đổi WAL limit là performance tuning có tác động đến flush cadence/disk I/O/memory. Không giảm tùy ý chỉ để làm số memory “đẹp” mà không có load test.

### 21.2. Memory headroom theo WAL size

Docs khuyến nghị RabbitMQ node có **ít nhất khoảng ba lần effective WAL size limit** về RAM và **bốn lần là điểm bắt đầu tốt** cho high-throughput workloads, rồi còn cần RAM cho per-message metadata/processes/OS.

Ví dụ với WAL effective limit 512 MiB:

~~~text
3 x 512 MiB = 1536 MiB (chỉ baseline liên quan WAL)
4 x 512 MiB = 2048 MiB (starting point high throughput)

KHÔNG phải kết luận broker chỉ cần 1.5-2 GiB RAM tổng.
Còn queue indexes, Erlang VM, sockets, management, runtime...
~~~

Không nên dùng những con số trên như “system memory limit” cứng cho cluster production.

## 22. Log compaction: ACK không đồng nghĩa disk file biến mất ngay

Quorum queue ghi log của cả enqueue, acknowledgements và state changes. Sau khi consumer ACK, dữ liệu có thể **không cần cho live queue state** nữa, nhưng segment files chỉ được reclaim theo log compaction/snapshot schedule.

### 22.1. RabbitMQ 4.3 cải thiện compaction

RabbitMQ 4.3 Ra v3 bổ sung khả năng reclaim disk ngay cả khi:

- ACKs đến **out of order**.
- Có một số messages unacked lâu.
- Các messages delayed retry giữ lại.
- Consumers có tốc độ ACK khác nhau.

Docs mô tả minor compaction xóa các segments không còn live entries và periodic major compaction copy live entries trong sparse segments rồi giải phóng old segments.

### 22.2. Trước 4.3: một unacked lâu có thể gây disk growth lớn

Ở các versions cũ, một message unacked giữ log cũ, khiến truncation bị cản trở và disk tăng bất thường. Nói “quorum luôn phải ACK theo thứ tự, nếu không disk tăng vô hạn” **không còn chính xác** cho 4.3+; nhưng slow ACKs, huge bodies và heavy compaction vẫn tạo write amplification và disk headroom needs.

### 22.3. Vì sao phải có disk headroom dù broker đang cleanup?

Trong major compaction, broker có thể cần đọc/copy live entries trước khi xóa old segments. Disk không shrink ngay sau ACK; disk full có thể kích hoạt resource alarms và chặn publishers. Không điều chỉnh retention/kill consumers bằng thao tác nguy hiểm giữa lúc compaction đang chạy.

## 23. Disk sizing: đừng chỉ nhân body size × replica count

Một phép tính **logical payload copies**:

\[
D_{\text{payload copies}} = K \times M \times S \times N
\]

Với:

- `K=200 queues`,
- `M=50.000 messages/queue`,
- `S=2 KiB/message`,
- `N=3 replicas`,

thì:

~~~text
200 x 50,000 x 2 KiB x 3
= 60,000,000 KiB
~= 57.2 GiB logical payload copies
~~~

Ngoài ra còn:

- WAL và replicated log metadata/segments.
- Raft snapshots, compaction temporary space.
- Queue metadata/index, message headers, TTL/death history.
- Publisher in-flight data và pending confirmations.
- DLQ/dead-letter pending messages.
- Disk reserved cho follower catch-up/rolling upgrades.
- Filesystem/OS overhead, backup/retention.

**Không** xem 57.2 GiB là disk requirement cuối cùng. Đây chỉ là phần **body copies** với mô hình số đơn giản; disk thực tế phụ thuộc storage format, message churn và compaction.

### 23.1. Đừng gom disk lên một node vì leader đang ở đó

Mỗi member trong N=3 chiếm disk trên node hosting member. Placement skew có thể làm một broker node hết disk sớm hơn nhiều nodes khác. Monitor per-node disk, per-member counts, queue hotness và Raft logs.

### 23.2. Queue length limits không thay đổi nguyên lý lưu replicated bytes

`max-length-bytes` giới hạn logical backlog theo policy, không phải giới hạn disk đã nhân Raft copies/WAL/snapshots/compaction. Đặt một cap 10 GiB trên queue không có nghĩa node chỉ dùng 10 GiB disk cho mọi replicated states của queue đó.

## 24. Network replication và chi phí giữa AZs

Một message được gửi tới leader và replicated tới followers. Với N=3, leader có hai followers; nếu các members nằm ở ba AZ, có network egress qua AZ boundaries.

### 24.1. Ước lượng data traffic logic

Với `500 messages/s`, body `128 KiB`, queue N=3:

~~~text
Ingress payload tới queue leader:
  500 x 128 KiB/s ~= 62.5 MiB/s.

Replicate tới 2 followers:
  ~= 125 MiB/s payload traffic outbound từ leader,
  chưa kể Raft metadata, acks, retransmits, framing.

Disk payload copy write tương ứng 3 members:
  >= 187.5 MiB/s logical payload writes toàn group
  (không phải IOPS/disk thực tế).
~~~

Một cloud provider có thể tính **cross-AZ egress cost**; cần tính thêm client ingress, follower catch-up, snapshots và retry traffic. Với large payloads, dùng **object storage + pointer message** thường kinh tế hơn so với replicate nhiều MiB body cho từng event.

### 24.2. Tradeoff: giảm RTT bằng dồn replicas cùng AZ là sai SLA

Dồn followers vào AZ gần leader có thể giảm latency nhưng làm mất AZ fault tolerance. Nếu SLAs đòi chịu một AZ outage, bố trí member theo failure domains phù hợp và đo publish-confirm p95/p99 sau failover.

### 24.3. WAN khác cross-AZ trong cùng region

Quorum Raft cần liên lạc liên tục và majority. Trải một RabbitMQ cluster qua regions WAN có RTT/packet loss lớn có thể gây latency cao và elections/partitions. Với multi-region DR, cân nhắc **clusters riêng + Federation/Shovel/outbox/reconciliation**, không mặc định kéo một Raft group xuyên các continents.

## 25. CPU, Erlang processes, file descriptors và chi phí “mỗi queue”

Mỗi quorum queue có processes/metadata/replication state trên mỗi member. Khi số queues tăng:

- Tăng số Raft member processes và scheduling overhead.
- Tăng memory indexes và queue metadata.
- Tăng housekeeping, timers, snapshots/compaction activity.
- Tăng management/metrics cardinality và operations cost.
- Tăng số queues bị ảnh hưởng khi một node host quá nhiều leaders/members.
- Có thể tăng số open files và network flows tùy implementation/OS.
- Tăng thời gian cluster rolling upgrades/leader rebalance/membership reconciliation.

### 25.1. RabbitMQ docs nói gì về số lượng quorum queues?

Không có **hard limit 5.000 queues**. Tuy nhiên nếu workload cần **hơn khoảng 5.000 quorum queues**, RabbitMQ khuyến nghị **xem lại topology** và cân nhắc dùng classic queues hoặc streams cho một phần use cases. Con số này là **design review trigger**, không phải error mà broker luôn trả ở queue #5001.

### 25.2. Queue per user/tenant là câu hỏi kiến trúc

Một mobile chat có 100.000 users, mỗi user tạo một quorum queue để nhận typing indicators. Quorum group size=3 tạo **300.000 member instances logic**. Đây là mô hình khó vận hành, không phải một cách “mua HA rẻ”.

Thay thế có thể là:

- Một vài classic queues tạm cho session-scoped replies.
- Shared queues phân vùng theo tenant/service, consume/route theo routing key.
- Streams/super streams nếu nhiều subscribers và replay là yêu cầu.
- Connection/channel management hợp lý thay vì queue per request.
- Application-level rate limiting/dedup/coalescing cho transient events.

Không phải luôn gộp mọi tenant vào một queue: vẫn phải cân nhắc isolation, noisy neighbors, ordering và retry budgets.

## 26. Backlog lớn: 5 triệu messages là ngưỡng cần xem lại thiết kế, không phải hard cap

RabbitMQ docs nêu **very long queue backlogs (~5M+ messages)** là tình huống quorum queues thường không phù hợp, streams có thể tốt hơn.

### 26.1. Tại sao long backlog làm tăng chi phí?

- Index metadata tối thiểu theo số messages/member.
- Disk replicated payload/log tăng.
- Compaction/snapshots và message retention tăng I/O.
- Consumer catch-up dài và queue latency/tail risk.
- Dead-letter, TTL và retries phát sinh thêm metadata.
- Follower catch-up khi node lỗi có thể cần network/disk rất lớn.

Một queue giữ 5 triệu tiny messages có payload tổng nhỏ hơn một queue chứa vài trăm nghìn 1MiB messages, nhưng **cả hai đều có thể gây vấn đề** do metadata hoặc disk riêng. Không dùng message count làm chỉ số capacity duy nhất.

### 26.2. Khi nào stream hợp lý hơn?

Nếu yêu cầu là giữ hàng chục triệu sự kiện trong vài ngày, đọc lại theo offset, có nhiều consumer groups đọc độc lập và retention theo age/size, **RabbitMQ Stream** được thiết kế cho append-only replay tốt hơn. Nó vẫn cần disk/replicas/network và có semantics khác normal work queues.

### 26.3. Nếu nghiệp vụ bắt buộc một quorum work queue và outage dài?

Hãy giới hạn ingress, dùng outbox/producer backpressure, max-length policies có ý nghĩa, tăng consumer capacity theo downstream constraints và đặt DLQ/parking. **Không chuyển events đã quá hạn sang streaming mù quáng** nếu workflows vẫn cần ACK/destructive consumption và DLX.

## 27. Large messages: chi phí nhân lên qua replicated writes

Một message body 4 MiB được replicate tới ba members có **ít nhất ba logical payload copies** cùng các Raft log/compaction overhead, network cross-AZ và consumers payload allocations.

### 27.1. Không coi “quorum lưu disk nên message lớn không ảnh hưởng RAM”

Dù body không được giữ chủ yếu ở RAM như ordinary in-memory queue, publisher/client buffers, WAL, replication chunks, consumer prefetch buffers và DLX workers vẫn có thể giữ/copy bytes. Message body lớn làm tăng latency p99 và gây resource alarms.

### 27.2. Pattern pointer message

~~~json
{
  "eventId": "evt-839",
  "eventType": "DocumentUploaded",
  "schemaVersion": 2,
  "blobKey": "documents/2026/11/file-839",
  "checksumSha256": "sha256-hex",
  "sizeBytes": 4194304
}
~~~

Thay vì đưa file 4 MiB vào RabbitMQ, upload blob vào storage bền trước, publish **reference + checksum + event ID**. Consumer đọc blob có access controls, retry/retention; **đừng xóa blob trước khi tất cả subscribers cần nó đã hoàn tất**.

### 27.3. Pointer chỉ chuyển chi phí, không xóa bài toán nhất quán

Một pointer event được publish nhưng object chưa commit có thể gây ghost reference; object tồn tại nhưng event chưa publish có thể gây orphan blob. Dùng transactional outbox hoặc reconciliation theo workflow, không tin rằng chỉ thay payload bằng URL đã giải quyết dual write.

## 28. Cost model tổng hợp cho một workload

Một mô hình rough order-of-magnitude:

\[
Cost \approx C_{\text{disk}}(K,M,S,N,\text{retention})
+ C_{\text{RAM}}(K,M,N,\text{TTL, WAL})
+ C_{\text{network}}(\lambda,S,N,\text{zones})
+ C_{\text{CPU}}(\lambda,\text{ACKs, retries, queues})
+ C_{\text{operations}}
\]

Trong đó:

- `K`: số queues.
- `M`: số pending messages bình quân/đỉnh.
- `S`: body bytes trung bình/p99.
- `N`: members per queue.
- `\lambda`: arrival rate (messages/s).
- Zones: placement/RTT/network billing.
- Retention: DLQ/snapshots/compaction/catch-up needs.

### 28.1. Bảng yêu cầu capacity tối thiểu

| Câu hỏi | Số liệu cần thu thập | Nếu bỏ qua |
| --- | --- | --- |
| Peak publish TPS? | p95/p99 per queue và aggregate | Leader/CPU I/O overload |
| Body size? | Median/p95/p99/max bytes | Disk/network surprises |
| Queue count? | Per-vhost/team/tenant | Erlang process/member scale |
| Replication factor? | 1,3,5 members | Data safety vs overhead |
| Peak backlog age/count? | Outage/backpressure scenario | Memory/disk alarms |
| Consumer ACK pattern? | Prefetch, handler p99, batch | Redelivery/compaction cost |
| DLX strategy? | At-most/at-least once | Pending dead-letter resources |
| Retry patterns? | Reject/nack/retry rate | Hot loops and poison |
| Failure model? | One node, one AZ, two nodes | Wrong replica placement |
| Network? | Cross-AZ p99 RTT, loss, billing | Confirms and cost |
| WAL/compaction? | Effective WAL size, disk reclaim lag | RAM/disk headroom |
| Tenant isolation? | Number of groups/queues | Queue explosion |
| Replay need? | Offset/retention requirements | Wrong queue type |

### 28.2. Không có tỷ lệ chi phí cố định “quorum/classic=3”

N=3 chỉ cho thấy **ba members** chứ không quyết định mọi chi phí chính xác gấp ba. Disk/CPU/network phụ thuộc version, Raft log/storage, batching, segment files, data size và follower behavior. Quorum 4.1+ có cải thiện hiệu suất đáng kể; benchmark cùng workload mới có kết luận về price/performance.

## 29. Không phù hợp: RPC reply queues tạo/xóa theo request

Một RPC client thường muốn một địa chỉ để nhận reply theo `correlationId`:

~~~java
// Classic queue, server tạo tên và tied to connection:
String replyQueue = channel.queueDeclare().getQueue();

AMQP.BasicProperties requestProps =
    new AMQP.BasicProperties.Builder()
        .replyTo(replyQueue)
        .correlationId("req-123")
        .build();
~~~

Quorum queue không phù hợp: không hỗ trợ server-generated names/exclusive queue và tạo Raft group cho một reply sống vài giây là overhead không cần thiết.

### 29.1. Thay thế: classic reply queue dùng lại

Một client giữ một classic reply queue cho nhiều requests, phân biệt bằng correlation ID. Tránh tạo một queue **mỗi** request khi có thể reuse.

### 29.2. Thay thế: Direct Reply-To

RabbitMQ pseudo-queue `amq.rabbitmq.reply-to` cho phép trả response mà **không tạo queue thực**:

~~~text
Request:
  reply-to = amq.rabbitmq.reply-to
  correlation-id = req-123

Responder:
  publish tới opaque reply-to address do broker chuyển đổi.

Requester:
  nhận reply trên cùng connection/channel.
~~~

**Đánh đổi:** Direct Reply-To là **at-most-once**, không buffer bền. Reply có thể bị drop nếu requester disconnect; caller phải có timeout/retry command và business idempotency. Nếu không được phép mất reply, dùng durable reply queue/long-lived workflow.

### 29.3. Request side vẫn có thể là quorum

~~~text
RPC request -> quorum orders.command (critical work)
RPC reply   -> classic/Direct Reply-To (transient)
~~~

Không phải cả hai phía của RPC phải cùng queue type.

## 30. Không phù hợp: typing indicators, online presence và state updates dễ thay thế

`user-typing`, `presence-online` hoặc transient telemetry:

- Hết giá trị sau vài giây.
- Có tần suất cao, body nhỏ.
- Có thể drop/coalesce state cũ.
- Chỉ cần trạng thái mới nhất, không cần lịch sử từng update.
- Tính freshness/latency quan trọng hơn replicated durability.

Một quorum Raft write cho từng typing event thường không đem lại giá trị tương xứng. Đánh giá classic ephemeral queues, pub/sub, streaming hoặc caching tùy consumer contract.

**Phân biệt domain:** stock-price ticker cho UI khác với trade execution/settlement event bắt buộc audit. Hai loại dữ liệu cùng chữ “finance” nhưng durability/retention hoàn toàn khác.

## 31. Không phù hợp: large fan-out tới hàng nghìn consumer groups

Khi một exchange route cùng event tới nhiều queues, mỗi queue có riêng backlog:

~~~text
Exchange "events"
  -> billing.queue
  -> inventory.queue
  -> analytics.queue
  -> audit.queue
  -> ... 1,000 subscriber queues
~~~

Với N=3 members cho mỗi quorum queue, một event fan-out tới 1.000 queues có thể cần **3.000 logical copies** ở replicated queue states. Đây là fan-out amplification.

### 31.1. Stream cho nhiều independent readers

~~~mermaid
flowchart LR
    P["Publisher"] --> S["Stream: append-only<br/>replicated log"]
    S --> A["Audit<br/>offset 100"]
    S --> B["Analytics<br/>offset 20"]
    S --> C["Search indexer<br/>offset 300"]
    S --> D["Replay tool<br/>offset 0"]
~~~

Một RabbitMQ Stream cho phép nhiều consumers tự đọc cùng log tại offsets khác nhau, thay vì queue riêng có Raft group cho mỗi consumer group. Phải quản lý offset/retention, consumer APIs và business deduplication.

### 31.2. Fan-out nhỏ vẫn có thể dùng quorum

Nếu chỉ có Billing, Inventory và Email, mỗi service cần xử lý công việc quan trọng với ACK, một topic exchange + ba quorum queues là hợp lý. Stream không tự tốt hơn cho mọi pub/sub.

## 32. Không phù hợp: replay theo offset hoặc timestamp

Quorum queue là **destructive consumption**: message ACK thành công sẽ được loại khỏi live queue state theo storage lifecycle. Không thể yêu cầu quorum queue “đọc lại từ offset=1000 của ba ngày trước” như stream.

Nhu cầu:

- Xây lại search index từ event history.
- Audit replay một khoảng thời gian.
- Nhiều consumer groups chạy độc lập.
- Retention theo ngày hoặc bytes.
- Dữ liệu đã được consume xong vẫn có thể đọc lại.

thì **RabbitMQ Stream/super stream** được thiết kế phù hợp hơn.

**DLQ không phải event archive:** DLQ ghi messages lỗi/rejected/expired, không phải bản sao tất cả events thành công.

### 32.1. Kiến trúc hybrid

~~~text
Event stream có retention/replay
  +-> work adapter -> quorum work queue
  +-> analytics consumer
  +-> audit consumer
~~~

Adapter phải có contract offset/publisher confirms/retry/idempotency; chuyển stream→queue **không atomic tự động**.

## 33. Không phù hợp: cần độ trễ nhỏ nhất bằng mọi giá

Raft quorum ghi disk và replicate tới majority, nên đường **single-message** có thêm work/RTT so với một in-memory nonreplicated path. Quorum 4.1+ có throughput tốt trong nhiều trường hợp, nhưng nếu workload cho phép mất transient updates và mục tiêu là **lowest possible latency**, nên benchmark classic/ephemeral approach.

| Metric | Câu hỏi thực tế |
| --- | --- |
| Publisher confirm p50/p95/p99 | Khi N=3 across AZ, ACK mất bao lâu? |
| Queueing delay | Enqueue tới delivery bao lâu? |
| Business latency | Request tới DB COMMIT bao lâu? |
| Failover time | Leader mất, client hồi phục bao lâu? |
| Sustained throughput | Messages/s và MiB/s liên tục bao lâu? |
| Tail under stress | p99 lúc disk compaction/catch-up/partition? |

Không benchmark `basicPublish` mà không đợi publisher confirm rồi kết luận quorum có latency tương đương durable acceptance. Nếu data safety bắt buộc, phải so cả hai với confirms/manual ACK.

## 34. Không phù hợp: queue churn cao, queue-per-request hoặc per WebSocket

Nếu 10.000 clients liên tục tạo/xóa mỗi client một quorum queue thì hệ thống phát sinh Raft memberships, metadata churn, disk/WAL activities và monitoring cardinality lớn. RabbitMQ docs đặc biệt khuyên tránh quorum cho **temporary/high-churn queues**.

Giải pháp:

- `Direct Reply-To` hoặc reused classic queue cho replies.
- Classic server-named exclusive queue cho session buffering khi thực sự cần.
- Shared queues partition theo tenant/service với routing keys.
- Streams cho broadcast/replay.
- State cache/pubsub cho transient presence.

**Queue-per-tenant không luôn sai**: 20 tenants có SLA isolation, mỗi tenant một long-lived business-critical quorum queue là trường hợp khác 100.000 ephemeral users.

## 35. Không phù hợp: backlog vô hạn như kho lưu trữ

Queue có 10 triệu messages chưa ACK qua nhiều ngày có thể phản ánh:

- Downstream quá chậm, thiếu backpressure.
- Queue đang bị dùng như event archive.
- Messages đã hết deadline nghiệp vụ.
- Poison/retry storms khiến backlog tăng.
- Disk/metadata resource planning không hợp lý.

Quorum queue được tối ưu cho durable work queue, không phải append-only historical log. Stream có retention/offsets tốt hơn trong các tình huống replay/long backlog, nhưng vẫn cần kiểm soát consumers lag và xóa retention.

## 36. Không phù hợp: lịch nhắc việc kéo dài nhiều ngày theo giờ tùy chỉnh

Ví dụ “nhắc mỗi user lúc 09:00 tại múi giờ của họ sau 14 ngày, có thể cancel hoặc đổi thời gian”. Quorum native delayed retry từ 4.3 là cơ chế trì hoãn **returned deliveries** theo counter, **không** là lịch/calendar DB với dynamic rescheduling.

Một thiết kế phù hợp:

~~~text
Durable schedule table (eventId, dueAt, timezone, status)
  -> scheduler claim due rows
  -> transactional outbox
  -> quorum work queue cho bước xử lý cần data safety
~~~

Không tạo mỗi reminder một quorum queue với `x-expires` hay TTL tùy ý.

## 37. Strict per-aggregate ordering vẫn cần business version guard

Một quorum Raft log không tự bảo đảm DB side effects commit theo aggregate version khi có concurrent consumers, redelivery, retry tiers hoặc message priorities.

~~~text
OrderCreated(orderId=O1, version=1)
OrderCancelled(orderId=O1, version=2)

Version 1 retry chậm, version 2 tới consumer khác.
Nếu không version gate: state có thể sai.
~~~

Cần aggregateVersion check, key partitioning, per-key serial processing hoặc durable deferred state. SAC/prefetch=1 hỗ trợ một số ordering scenarios nhưng không thay DB version guard và idempotency.

## 38. Cross-region disaster recovery không nên chỉ dựa vào một stretched Raft group

Một quorum queue cần majority, tương tác liên tục qua network. Nếu kéo members across WAN có RTT/jitter/partitions, minority side sẽ không thể tiếp tục queue operations như bình thường. Không mặc định RPO=0/RTO=0 toàn region chỉ từ group size.

- Multi-AZ cùng region: quorum/stream replication + failure-domain placement.
- Multi-region: cân nhắc clusters độc lập, Federation/Shovel, durable outbox, reconciliation.
- Business DR: biết source of truth, replay, duplicate handling, RPO/RTO.

Federation/Shovel asynchronous forwarding không cùng semantics với một Raft consensus group.

## 39. Ma trận chọn queue type theo tình huống

| Nhu cầu | Lựa chọn nên đánh giá trước | Lý do |
| --- | --- | --- |
| OrderPaid không được mất | **Quorum** | Critical long-lived work |
| Payment command | **Quorum + outbox/inbox** | Safety, external idempotency |
| Inventory work đáng tin | **Quorum** | Ack/retry/DLQ |
| RPC reply ngắn, retry được | **Direct Reply-To** | Không tạo queue, at-most-once phù hợp |
| RPC reply cần sống qua disconnect | **Durable reply queue** | Direct Reply-To không đủ guarantee |
| Exclusive temporary queue | **Classic** | Quorum không hỗ trợ |
| User typing state | **Classic/ephemeral pubsub** | Freshness quan trọng |
| Telemetry cần replay | **Stream** | Retention/offsets |
| Audit event 7 ngày | **Stream/event store** | Re-read lịch sử |
| Fan-out tới nhiều independent groups | **Stream** | Shared log |
| Fan-out tới ba critical services | **Topic + quorum queues** | Ít queues, ACK work |
| 10M messages historical backlog | **Stream** | Quorum long backlog không tối ưu |
| High-frequency UI ticker | **Stream/cache/pubsub** | SLA về freshness |
| Trade execution | **Quorum/stream theo contract** | Data safety và history riêng |
| 100K per-user transient queues | **Shared queues/Direct Reply-To** | Queue explosion |
| 10 MiB binary body | **Blob store + reference** | Giảm replication I/O |
| Reminders nhiều ngày | **DB scheduler + outbox** | DueAt/cancel/reschedule |
| Priority 0–31 | **Quorum 4.3+ hoặc classic** | Version và prefetch |
| Cross-region DR | **Multi-cluster strategy** | Raft WAN không mặc định phù hợp |
| Exactly-once business effect | **Idempotency/inbox/outbox** | Không queue type nào tự bảo đảm |

### 39.1. Có thể dùng nhiều queue types trong một hệ thống

~~~text
orders.critical -> quorum
rpc.reply       -> classic hoặc Direct Reply-To
notifications   -> stream
typing          -> ephemeral pubsub
~~~

Đây là phân chia **theo dữ liệu và SLA**, không phải lỗi kiến trúc khi cùng RabbitMQ dùng các loại queue khác nhau.

## 40. Cây quyết định lựa chọn

~~~mermaid
flowchart TD
    A["Thông điệp có cần broker queue?"] --> B{"Cần replay/history<br/>sau khi đọc?"}
    B -->|"Có"| S["Stream / Super Stream"]
    B -->|"Không"| C{"Temporary/exclusive<br/>hoặc high queue churn?"}
    C -->|"Có"| CL["Classic/Direct Reply-To"]
    C -->|"Không"| D{"Mất message gây sai dữ liệu,<br/>cần replicated HA?"}
    D -->|"Có"| Q["Quorum Queue"]
    D -->|"Không"| E["Classic/ephemeral design"]
    Q --> F{"Nhiều queues/long backlog<br/>fan-out lớn?"}
    F -->|"Có"| R["Review topology/stream/<br/>partition/backpressure"]
    F -->|"Không"| P["Benchmark end-to-end<br/>workload và failover"]
~~~

### 40.1. Sáu câu hỏi trước khi chọn quorum

1. Event có thực sự cần durable replicated acceptance không?
2. Queue tồn tại lâu hay bị tạo/xóa liên tục?
3. Consumption là ACK work hay replay theo offsets?
4. Peak **queues × members × backlog** là bao nhiêu?
5. Body p99, cross-AZ RTT, publisher confirm p99 và disk budget thế nào?
6. Publisher confirms, manual ACK, DLQ, outbox/inbox có được vận hành đúng không?

Nếu chưa trả lời, việc thêm `x-queue-type=quorum` chưa hoàn thiện reliability design.

## 41. Thiết kế benchmark đúng: so sánh kết quả nghiệp vụ, không chỉ tốc độ gọi API

Một benchmark sai thường chỉ chạy vòng lặp `basicPublish` không chờ confirm hoặc consumer dùng autoAck, rồi báo quorum nhanh/chậm hơn classic. Benchmark đó **không đo cùng mức độ tin cậy**.

### 41.1. Tối thiểu phải định nghĩa

| Nhóm | Cấu hình/metric |
| --- | --- |
| Broker version | RabbitMQ 4.2 / 4.3 / 4.4; Erlang/OS/storage |
| Cluster | Number of nodes, AZ layout, N=3/5 members |
| Queue types | Classic durable, quorum N=3 và stream khi phù hợp |
| Payload | Size distribution p50/p95/p99, JSON/binary, headers |
| Producer | Số connections/channels, confirms enabled, batching/in-flight |
| Consumer | Manual ACK, prefetch, concurrency, handler latency |
| Workload | Publisher TPS, peak burst, steady state, queued backlog |
| Disk | Type SSD/HDD, IOPS, throughput, p99 fsync, free capacity |
| Network | Client-to-node RTT, inter-AZ p99 RTT, packet loss |
| Retry/DLX | Delivery limit, dead-letter strategy, presence of returned deliveries |
| Test duration | Warm-up, steady state, stress, cool-down/compaction |
| Failure injection | Leader crash, follower loss, broker blocked, consumer restart |

**Không cùng reliability semantics thì không kết luận “quorum đắt hơn để làm cùng một việc”.** Nếu classic test không replicate, còn quorum test chịu một node failure, hai phương án khác **failure model**.

### 41.2. Đo ở các mức tải khác nhau

1. **Idle/light load:** publisher-confirm latency khi không có backlog.
2. **Steady throughput:** 50%, 70%, 90% capacity ước tính.
3. **Burst:** short spikes, prefetch/in-flight confirmations bounded.
4. **Consumer pause:** backlog tăng có giới hạn, quan sát RAM/disk/WAL.
5. **Recovery:** resume consumers, đo drain time và segment compaction lag.
6. **One-member failure:** N=3 còn 2/3, leader election và client reconnect.
7. **DLX target unavailable:** nếu dùng at-least-once, đo pending dead letters.
8. **Mixed priority:** nếu 4.3+, kiểm tra latency từng priority và starvation risk.

### 41.3. Những metric quan trọng hơn trung bình

- Publisher confirm p50/p95/**p99**, NACK/UNKNOWN.
- Queueing age p95/p99 và oldest message.
- Business handler commit latency.
- Sustained messages/s **và** payload MiB/s.
- Memory per node/queue member, effective WAL size, GC pressure.
- Disk write throughput/IOPS, free space, segment growth.
- Cross-AZ egress and RTT.
- Raft leader elections and follower lag.
- DLQ pending/dead-letter transfer latency.
- Recovery time và number of unexpected duplicates.

### 41.4. Benchmark không có failure testing là chưa đủ

Một quorum queue có p99 10 ms ở steady state nhưng sau một follower failure liên tục timeout 30 giây không thể được đánh giá bằng p50 happy path. Test HA đúng mô hình cần ghi p95/p99 **trước/during/after failover** và outcome UNKNOWN.

## 42. Java Client lab: so sánh classic durable và quorum với cùng confirm/ACK contract

Chương trình dưới đây là **smoke lab có giới hạn**, không phải benchmark throughput production. Nó dùng hai queues có UUID riêng, một classic durable, một quorum durable với initial group size 3; cho mỗi case publish **20 persistent messages**, chờ publisher confirm từng message và consume bằng manual ACK.

Yêu cầu: Java 11+, `com.rabbitmq:amqp-client`, RabbitMQ cluster lab có **ít nhất 3 nodes khỏe** cho quorum group size 3. Không chạy trên broker chung đang phục vụ production. Credentials qua environment.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QueueTypeSafetySmokeLab {

    private static final int COUNT = 20;

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");

        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv()
            .getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);
        factory.setVirtualHost(System.getenv()
            .getOrDefault("RABBITMQ_VHOST", "/"));

        try (Connection connection =
                 factory.newConnection("type-safety-smoke-lab")) {
            runCase(connection, "classic");
            runCase(connection, "quorum");
        }
    }

    private static void runCase(
            Connection connection, String type) throws Exception {

        String name = "lab.queue-cost." + type + "."
            + UUID.randomUUID().toString().replace("-", "");

        try (Channel channel = connection.createChannel()) {
            Map<String, Object> args = null;

            if ("quorum".equals(type)) {
                args = new HashMap<>();
                args.put("x-queue-type", "quorum");
                args.put("x-quorum-initial-group-size", 3);
            }

            channel.queueDeclare(
                name, true, false, false, args);
            channel.confirmSelect();

            // basicGet là pull; prefetch không có ý nghĩa ở đây.
            // Khi dùng basicConsume push, đặt per-consumer QoS.

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println("Unexpected return for " + name);
            });

            List<Long> latenciesNs = new ArrayList<>();

            for (int i = 0; i < COUNT; i++) {
                String eventId = UUID.randomUUID().toString();
                byte[] body = ("event:" + eventId)
                    .getBytes(StandardCharsets.UTF_8);

                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2)
                        .contentType("text/plain")
                        .build();

                long started = System.nanoTime();
                channel.basicPublish(
                    "", name, true, props, body);

                // Confirm means broker accepted; not business ACK.
                channel.waitForConfirmsOrDie(10_000L);

                latenciesNs.add(
                    System.nanoTime() - started);
            }

            if (returned.get()) {
                throw new IllegalStateException(
                    "Publication unexpectedly returned");
            }

            int consumed = 0;
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(15);

            while (consumed < COUNT
                    && System.nanoTime() < deadline) {
                GetResponse msg = channel.basicGet(name, false);

                if (msg == null) {
                    Thread.sleep(20);
                    continue;
                }

                if (msg.getBody().length == 0
                        || msg.getProps().getMessageId() == null) {
                    throw new IllegalStateException(
                        "Invalid delivered message");
                }

                // Demo: business handler kiểm tra message.
                // Production ACK sau DB commit/idempotency.
                channel.basicAck(
                    msg.getEnvelope().getDeliveryTag(), false);
                consumed++;
            }

            if (consumed != COUNT) {
                throw new IllegalStateException(
                    type + ": only consumed " + consumed);
            }

            Collections.sort(latenciesNs);
            long p50 = latenciesNs.get(COUNT / 2);
            long p95 = latenciesNs.get(
                (int) Math.ceil(COUNT * 0.95) - 1);

            System.out.println(
                type + " count=" + COUNT
                + " confirm p50 ms=" + p50 / 1_000_000.0
                + " p95 ms=" + p95 / 1_000_000.0);

            // Chỉ xóa queue duy nhất do lab tạo,
            // sau khi toàn bộ COUNT messages đã ACK.
            channel.queueDelete(name);
        }
    }
}
~~~

### 42.1. Lab này chứng minh gì?

- Hai queue types đều được khai báo hợp lệ theo semantics.
- Publisher persistent message + confirm, consumer manual ACK.
- 20 deliveries được consume và settled.
- Có **mẫu** confirm latency cho môi trường lab cụ thể.

### 42.2. Lab không chứng minh gì?

- Không có p95/p99 thống kê đáng tin với 20 samples.
- Không đo sustained throughput vì **chờ confirm sau mỗi message** làm pipeline tuần tự.
- Không chứng minh quorum members nằm trên ba AZ; cần `quorum_status`.
- Không chứng minh failure recovery; cần stop follower/leader trên cluster disposable.
- Không chứng minh mọi publisher confirmations đều đồng nghĩa mọi subscribers nhận (default exchange ở lab route đúng queue đã tạo).
- Không có business DB commit/inbox; message validation trong demo chỉ minh họa ACK.

### 42.3. Khi chuyển thành benchmark thực

Dùng workload generator có bounded asynchronous confirms, warm-up vài phút, steady state nhiều phút, p99 latency histograms, disk/network telemetry và failure injection có giới hạn. Không tăng `COUNT` thành hàng triệu trên laptop/production rồi coi đó là benchmark có kiểm soát.

## 43. Lab negative cases: kiểm tra feature limitations an toàn

Một số giới hạn có thể được xác minh bằng **một queue với UUID và vhost disposable**, không cần tạo hàng nghìn queues:

| Thử nghiệm | Thao tác | Kỳ vọng |
| --- | --- | --- |
| Durable=false | Declare `x-queue-type=quorum` với durable=false | Broker từ chối declaration |
| Exclusive=true | Declare quorum với exclusive=true | Broker từ chối |
| Global QoS | Đặt `basicQos(5,true)` rồi consume quorum | Channel exception/error |
| Per-consumer QoS | `basicQos(5,false)` | Có thể consume theo limit |
| Server-named | Quorum declare name `""` | Không hỗ trợ như classic |
| `reject-publish-dlx` | Thử trên queue disposable | Không được hỗ trợ |
| `x-max-priority` | Set trên quorum 4.3+ | Không dùng làm giới hạn 0–31 |
| Priority 4.2 | Publish normal và high | Hai buckets 2:1, không 32 mức |
| Priority 4.3+ | Publish các priority 1,10,20 | Strict priority dispatch subject to prefetch |
| Queue TTL | Declare `x-expires` và redeclare | Lease caveat khác classic |
| Consumer exclusive | `basicConsume(...exclusive=true...)` | Không tạo độc quyền như classic |
| SAC | Declare `x-single-active-consumer=true` | Một consumer active; standby failover |

**Không reuse cùng channel sau `PRECONDITION_FAILED`.** Broker có thể đóng channel; tạo **channel mới** cho từng negative test. Không dùng queue names của người khác; mọi resource cleanup phải là exact lab UUID.

## 44. Spring AMQP: long-lived quorum queue cấu hình đúng

Spring Boot với `spring-boot-starter-amqp`, Java 17+:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DurableOrdersTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(
            "lab.orders.events", true, false);
    }

    @Bean
    Queue ordersWorkQuorum() {
        return QueueBuilder
            .durable("lab.orders.critical.qq")
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            .deliveryLimit(20)
            .deadLetterExchange("lab.orders.dlx")
            .deadLetterRoutingKey("failed")
            .build();
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange(
            "lab.orders.dlx", true, false);
    }

    @Bean
    Queue ordersParking() {
        return QueueBuilder
            .durable("lab.orders.parking")
            .build();
    }

    @Bean
    Binding ordersBinding(
            Queue ordersWorkQuorum,
            DirectExchange ordersExchange) {
        return BindingBuilder
            .bind(ordersWorkQuorum)
            .to(ordersExchange)
            .with("order.created");
    }

    @Bean
    Binding parkingBinding(
            Queue ordersParking,
            DirectExchange ordersDlx) {
        return BindingBuilder
            .bind(ordersParking)
            .to(ordersDlx)
            .with("failed");
    }
}
~~~

### 44.1. Vì sao không dùng queue ephemeral trong Spring?

`QueueBuilder.durable().quorum()` tạo queue có tên cố định và durable, thích hợp cho long-lived work. Không tạo một bean `QueueBuilder.quorum()` mới mỗi WebSocket connection/request. Với dynamic reply queues, dùng Spring `RabbitTemplate` Direct Reply-To hoặc classic queue theo required delivery semantics.

### 44.2. Lưu ý về policy precedence

`deliveryLimit(20)` đặt queue argument `x-delivery-limit` trong demo. Khi production cần thay policy runtime, nên để operations quản lý `delivery-limit` qua policy, không hardcode giá trị x-argument khác, tránh effective configuration không như mong đợi. Queue type và các attributes không tương thích cần migration thay vì redeclare.

### 44.3. Bảo đảm DLX không tự “at-least-once”

Mẫu Spring trên chỉ khai báo DLX/parking. **Chưa bật at-least-once DLX** cho source; muốn có phải cấu hình broker policy `dead-letter-strategy=at-least-once` và `overflow=reject-publish` đúng điều kiện. Không gán bảo đảm đó cho `deadLetterExchange()`.

## 45. Spring AMQP consumer: manual ACK sau business commit

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrdersQuorumListener {

    private final OrdersHandler handler;

    public OrdersQuorumListener(OrdersHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
        queues = "lab.orders.critical.qq",
        ackMode = "MANUAL",
        concurrency = "2"
    )
    public void onMessage(Message msg, Channel channel)
            throws IOException {

        long tag = msg.getMessageProperties()
            .getDeliveryTag();
        String eventId = msg.getMessageProperties()
            .getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Reject non-requeue: cần DLX hợp lệ nếu
            // không muốn message bị drop.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Phải dùng transaction/inbox, return sau COMMIT.
            handler.processOnce(eventId, msg.getBody());
        } catch (TransientDownstreamException transientError) {
            // RabbitMQ 4.3+: reject(true) tăng failed count;
            // kết hợp native delayed retry/backoff policy.
            channel.basicReject(tag, true);
            return;
        } catch (PermanentBusinessException permanentError) {
            channel.basicReject(tag, false);
            return;
        }

        channel.basicAck(tag, false);
    }

    public interface OrdersHandler {
        void processOnce(String eventId, byte[] payload);
    }

    public static final class TransientDownstreamException
            extends RuntimeException {}

    public static final class PermanentBusinessException
            extends RuntimeException {}
}
~~~

### 45.1. Thiết kế chính xác hơn ở production

- `handler.processOnce` phải có business transaction + inbox unique event ID.
- Spring listener factory cần per-consumer prefetch, ví dụ `prefetch=32`, không global.
- Mọi exception chưa được bắt cần xử lý theo policy (nếu thoát ra, không được giả vờ delivery đã settle).
- Không ACK trước async task/DB commit.
- Nếu external API/side effect ngoài DB, dùng idempotency key và reconciliation.
- Quorum delivery limit/DLX phải có terminal parking và monitoring.
- Khi 4.3+ xử lý lỗi bằng `basic.nack`, failed count không tự tăng; phải kiểm tra framework/client settlement behavior.
- Mẫu là **integration sketch**, cần bean implementation, DB, broker và configuration thực tế.

### 45.2. Quorum không bảo đảm mọi retry an toàn

~~~text
Consumer DB COMMIT
    -> process chết trước basicAck
    -> RabbitMQ redeliver
    -> inbox thấy eventId đã xử lý
    -> ACK duplicate, không chạy side effect lại
~~~

Đây là **at-least-once delivery + idempotent business**, không phải exactly-once queue delivery.

## 46. Tối ưu ứng dụng trước khi tối ưu các tham số Raft

Một số quyết định có tác động lớn hơn điều chỉnh `raft.wal_max_size_bytes`:

1. **Giảm queue count:** không tạo queue per request/user khi không cần.
2. **Giảm body size:** blob pointers, compact JSON/binary format nếu phù hợp.
3. **Giảm backlog:** scale consumers theo downstream, retry/backpressure.
4. **Hạn chế oversized prefetch:** giảm in-flight bytes và crash redeliveries.
5. **Publisher confirms hiệu quả:** bounded asynchronous confirms thay vì one-confirm-per-message ở throughput cao.
6. **Storage nhanh:** SSD/IOPS ổn định, disk headroom, compaction monitor.
7. **AZ placement hợp lý:** đúng fault model, RTT thấp trong phạm vi có thể.
8. **DLX an toàn:** chỉ bật at-least-once khi SLA đòi và target có capacity.
9. **Không lạm dụng quorum group size 5:** N=3 đủ khi chỉ cần chịu một member loss.
10. **Cân bằng leaders và members:** hotspot trên một node có thể không nhìn thấy từ tổng cluster metrics.

Tuning Raft flags không giải quyết payload 10 MiB, queue churn 1000/s hoặc consumer DB API chậm 30s. Trước khi tune hãy đo bottleneck thật.

## 47. Chọn replication factor: 3 hay 5 members?

| Yếu tố | N=3 | N=5 |
| --- | --- | --- |
| Majority | 2 | 3 |
| Chịu member failures | 1 | 2 |
| Replicated logical payload copies | 3 | 5 |
| Follower traffic (leader) | 2 followers | 4 followers |
| Disk/CPU/metadata | Thấp hơn tương đối | Cao hơn tương đối |
| Leader failover | Có khi còn quorum | Có khi còn quorum |
| AZ-aware placement | Cần 1/1/1 trên 3 AZ | Có thể 2/2/1 trên 3 AZ |
| Workload phù hợp | Most HA critical queues | Thực sự cần thêm fault tolerance |

**Không chọn N=4** để cố chịu hai node faults: majority 3/4 chỉ chịu một member loss. Cần kiểm tra actual membership/availability zone distribution của từng queue bằng `rabbitmq-queues quorum_status`. Thêm member sau declaration có chi phí replication/catch-up; không đổi group size đơn giản bằng redeclare Java.

## 48. Monitoring: biết bottleneck là disk, Raft, backlog hay consumer

Một queue sâu không tự kết luận quorum implementation “chậm”. Cần nhìn publishers, broker/replicas, consumers và downstream.

| Tín hiệu/metric gợi ý | Ý nghĩa | Khi cần điều tra |
| --- | --- | --- |
| `queue_messages_ready` | Messages chờ delivery | Consumer không theo kịp |
| `queue_messages_unacked` | In-flight deliveries | Prefetch/handler chậm |
| `queue_consumers` | Subscriptions | Service down/cancelled |
| `publish_confirm_latency_seconds` | Producer acceptance p99 | Disk/RTT/leader pressure |
| `publish_confirm_unknown_total` | Timeouts/disconnects | Duplicate publication risk |
| `quorum_members_online` | Majority health | Nguy cơ mất quorum |
| `quorum_members_by_node` | Replica distribution | Storage skew |
| `quorum_leaders_by_node` | Leader concentration | CPU/network hotspot |
| `raft_replication_lag` | Followers catch-up | Recovery risk |
| `broker_disk_free_bytes` | Capacity headroom | Disk alarm |
| `broker_memory_used_bytes` | RAM pressure | WAL/index/queues |
| `raft_wal_bytes` | WAL consumption | Flush/memory effects |
| `raft_segment_bytes` | Disk and compaction | ACK xong nhưng chưa reclaim |
| `queue_oldest_message_age` | Business backlog age | SLA breach |
| `dlx_pending_unconfirmed` | At-least-once transfer pending | Target missing/unavailable |
| `consumer_redelivery_total` | Requeue/crash | Hot loop |
| `consumer_business_success_total` | Processing đã commit | Không nhầm ACK với business |
| `cross_az_rtt_p99_ms` | Consensus network RTT | Tail latency |
| `outbox_pending_events` | Producer intent chưa publish | Backpressure |

Đây là **tên metric gợi ý**, không khẳng định RabbitMQ exporter cung cấp sẵn tất cả dưới đúng tên. Một số phải tổng hợp từ RabbitMQ Management/Prometheus, `quorum_status`, infrastructure telemetry và application. Không đưa event ID vào Prometheus labels.

### 48.1. Theo dõi body size và từng node

Cần quan sát body size p50/p95/p99, Ready, Unacked, group size, leader/member distribution, disk free và follower lag theo **node**, không chỉ số tổng cluster. Cluster còn disk 50% không loại trừ một node chứa nhiều members đang sắp đầy.

### 48.2. Ready=0 không chứng minh mọi thứ thành công

Queue Ready giảm có thể do deliveries chuyển sang Unacked, expired/DLX, drop do overflow, consumer ACK hay queue không còn online quorum. Phải đối chiếu publisher confirms, business outcome, DLQ và outbox/inbox.

## 49. CLI/UI audit: kiểm tra queue type, members và effective policies

~~~bash
rabbitmq-diagnostics version
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics -q alarms

rabbitmqctl list_queues -p "/" \
  name type arguments messages_ready messages_unacknowledged consumers

rabbitmqctl list_policies -p "/"
rabbitmq-queues quorum_status --vhost "/" "lab.orders.critical.qq"
~~~

Kiểm tra:

1. `type=quorum`, không suy từ suffix `.qq`.
2. `x-quorum-initial-group-size` và membership thực tế.
3. `delivery-limit`, `overflow`, DLX, delayed retry, queue/message TTL.
4. Queue Ready/Unacked, consumer count, leader location.
5. Pending DLX, disk/memory alarms, follower catch-up.
6. Broker version trước khi đánh giá message priority/consumer timeout/compaction.

CLI flags/fields có thể khác phiên bản; xem `--help` trước khi tự động hóa parser. Management UI không thay thế OS disk metrics; WAL/segments có thể còn sau ACK đến khi compaction.

## 50. Runbook: quorum queue làm RAM/disk tăng nhanh

### Bước 1 — Khoanh vùng

Một queue hay hàng nghìn queues cùng tăng? Messages tiny hay body lớn? Broker bị disk alarm, connection blocked, publisher confirms chậm, DLX target unavailable hay consumers stuck? Ghi version và effective config.

### Bước 2 — Bảo vệ dữ liệu

Không xóa/purge queue, chuyển at-least-once DLX sang at-most-once hoặc đổi `overflow=drop-head` chỉ để “giải phóng disk”. Các thao tác đó có thể gây data loss.

### Bước 3 — Giảm ingress

Rate-limit publishers/outbox dispatcher; bounded pending confirms. Nếu downstream lỗi, dùng circuit breaker, retry backoff và parking thay vì immediate requeue.

### Bước 4 — Phân biệt các loại pressure

| Quan sát | Hướng điều tra |
| --- | --- |
| Ready tăng, ACK rate thấp | Consumer/downstream capacity |
| Unacked lớn | Prefetch, stuck handlers, long DB calls |
| Body p99 tăng | Schema/payload regression |
| Disk tăng sau ACK | WAL/compaction/retained log |
| DLX pending tăng | At-least-once target unavailable |
| RAM tăng với tiny messages | Metadata indexes, TTL, queue count |
| Confirm p99 tăng | Disk I/O, cross-AZ RTT, leader hotspot |
| Cluster healthy nhưng queue unavailable | Per-queue majority |

### Bước 5 — Khắc phục đúng lớp

Sửa downstream, throttle/outbox, giảm message body, sửa DLX bindings/target, kiểm tra follower sync. Nếu version trước 4.3 gặp log compaction bottleneck, lên kế hoạch upgrade **sau khi kiểm chứng**. Không tune WAL/random Raft params trước khi có metrics.

### Bước 6 — Phục hồi

Resume traffic từng phần, quan sát queue age, confirm latency, disk headroom, DLQ và business reconciliation. Khi leader/connection mất, publisher confirms UNKNOWN có thể làm phát trùng; consumer vẫn phải idempotent.

## 51. Lab A — Classic durable so với quorum với cùng guarantee

Yêu cầu cluster disposable có ba RabbitMQ nodes online. Dùng Java lab `QueueTypeSafetySmokeLab` ở mục 42.

1. Ghi broker version, hardware, disk, network.
2. Tạo một classic durable và một quorum queue với UUID.
3. Publish cùng 20 persistent messages, đợi confirms.
4. Consume manual ACK toàn bộ.
5. Ghi p50/p95 confirm cho lab, **không** suy sustained throughput.
6. Ghi group size và quorum members (3), classic không replicate theo Raft.
7. Quan sát disk/CPU/network mỗi node trước/sau.
8. Cleanup đúng hai queue lab đã ACK.

| Observation | Classic | Quorum |
| --- | --- | --- |
| Persistent publish | Có | Có |
| Confirms | Bật | Bật |
| Manual ACK | Có | Có |
| Raft members | Không | 3 |
| Confirm p50 | … | … |
| Confirm p95 | … | … |
| Disk/network impact | … | … |
| Tolerate node loss | Không có replicated queue | Còn majority 2/3 |

## 52. Lab B — Negative feature tests trên vhost riêng

Thử **từng phép**, tạo channel mới sau mỗi error:

| Thử nghiệm | Kỳ vọng |
| --- | --- |
| Quorum declare `durable=false` | Broker từ chối |
| Quorum `exclusive=true` | Broker từ chối |
| Quorum server-named name rỗng | Không hỗ trợ |
| `basicQos(5,true)` rồi consume quorum | Channel error |
| `basicQos(5,false)` rồi consume quorum | Thành công |
| `x-single-active-consumer=true` với hai consumers | Một active |
| `x-max-priority` trên quorum 4.3+ | Không dùng để giới hạn 32 levels |
| `reject-publish-dlx` trên quorum | Không hỗ trợ |

Không reuse channel đã bị `PRECONDITION_FAILED`. Không cần publish thousands messages để kiểm chứng những hạn chế của declaration.

## 53. Lab C — Message priority 4.2 khác 4.3+

Dùng RabbitMQ test 4.2 và 4.3+ nếu có, hoặc so sánh theo docs và giải thích hạn chế nếu chỉ có một version.

1. Tạo queue disposable và publish nhỏ batch priority 1, 3, 8, 20 trước khi start consumer.
2. Chạy consumer với prefetch thấp, log delivery order.
3. Với 4.2: chỉ **normal (0–4)** và **high (>4)**, pha khoảng 2:1 khi có đủ messages.
4. Với 4.3+: strict 0–31 với returned-message exception.
5. Thử setup `x-max-priority=4` và xác nhận nó không giới hạn quorum priority range.
6. Đối chiếu không có priority ⇒ priority 4 trên 4.3+.
7. Không lấy thứ tự một batch làm SLO/throughput benchmark.

## 54. Lab D — Sizing backlog bằng toán học, không gây disk-full

Thử với:

~~~text
K = 100 queues
N = 3 members/queue
M = 50,000 pending messages/queue
Metadata >= 32 B/message/member
TTL overhead 16 B/message/member

Index >= 100*3*50,000*32 = 480,000,000 B
TTL add = 100*3*50,000*16 = 240,000,000 B

Index+TTL >= 720,000,000 B ~= 687 MiB toàn cluster,
CHƯA có WAL, payload, per-member overhead, Erlang runtime.
~~~

Bài tập:

1. Thay N=5 và M=100.000, tính metadata.
2. Tính logical payload copies khi body size=4 KiB.
3. Tính peak outbound leader replication nếu ingress 200 messages/s với N=3.
4. Đề xuất disk headroom cho follower catch-up/compaction.
5. Nêu khi nào stream phù hợp hơn queue.
6. Nếu kiểm chứng thực tế, dùng **vài trăm messages** với hard cap ở cluster riêng; không cố làm đầy disk production.
7. Với at-least-once DLX, mô phỏng target outage chỉ trong topology lab, không sửa policy cluster dùng chung.

Kết quả phải phân biệt **ước lượng lý thuyết**, **đo đạc broker** và **capacity requirement thực tế**.

## 55. Khi nào và bằng cách nào nên chuyển classic sang quorum?

Nếu đang dùng classic queue lâu dài nhưng yêu cầu **replicated data safety**, cần một migration plan. Không sửa queue type tại chỗ bằng policy, redeclare hay đổi `x-queue-type` của queue còn dữ liệu.

### 55.1. Đánh giá trước migration

1. Queue hiện tại có dùng exclusive/auto-delete/server-named queue không?
2. Có `global QoS`, exclusive consumer, `x-max-priority` hoặc `reject-publish-dlx` không?
3. Priority semantics của broker đích là 4.2 hay 4.3+?
4. Có TTL/queue lease assumptions bị ảnh hưởng không?
5. Replication factor, AZ placement và disk headroom đã được xác định chưa?
6. Publisher có confirms/returns? Consumer có manual ACK/inbox?
7. Backlog count/bytes/p99 đã phù hợp quorum chưa, hay nên dùng stream?
8. DLX source strategy có cần at-least-once và target capacity không?
9. Nếu queue có millions messages, drain/copy/migrate bằng cách nào?
10. Có thể thực hiện blue-green canary theo một tenant/traffic slice không?

### 55.2. Blue-green migration mẫu

~~~mermaid
flowchart LR
    P["Publisher"] --> OLD["Classic queue cũ"]
    P -.->|"Dual publish có kiểm chứng"| NEW["Quorum queue mới"]
    OLD --> C1["Consumer cũ"]
    NEW --> C2["Canary consumer mới"]
    C1 --> DB["Business inbox / DB"]
    C2 --> DB
    DB --> VERIFY["Reconciliation + validation"]
    VERIFY --> CUT["Cut over -> drain old"]
~~~

Quy trình tham khảo:

1. Provision quorum queue **tên mới**, durable, group N=3, DLX/parking theo SLO.
2. Dùng RabbitMQ `quorum_status` xác nhận members/majority/placement.
3. Canary publish một event nhỏ và confirm, consumer ACK sau idempotent commit.
4. Chọn mô hình chuyển tiếp phù hợp: dual-publish, shovel/migration tool, hoặc cutover theo partition/version.
5. Nếu dual-publish, **consumer inbox phải chống duplicate**.
6. Nếu copy backlog, theo dõi ordering, metadata, attempts, TTL và DLX.
7. Đối soát số committed business events, published confirmations, inbox rows, DLQ và backlog.
8. Chuyển producers/consumers theo từng bước, giám sát p99/disk.
9. Chờ queue cũ drain theo quy trình; chỉ delete khi owner xác nhận không còn responsibility.
10. Giữ rollback window và runbook khi nguồn/đích có divergence.

### 55.3. Không lấy queue message count làm toàn bộ bằng chứng migration

Hai queues có số messages giống nhau chưa chứng minh cùng business event set. Có thể có duplicates, expired events, lost mandatory routes hoặc consumers đã ACK. Dùng stable event IDs, outbox/inbox và business reconciliation thay vì chỉ `messages_ready`.

### 55.4. RabbitMQ 3.13 mirrored classic là case riêng

Classic queue mirroring bị loại từ 4.0. Nếu đang có mirrored classic queues từ 3.13, cần đọc **blue-green migration/upgrade** của RabbitMQ theo version, không giả định rolling upgrade lên 4.x sẽ tự biến mirrors thành quorum queue.

## 56. Troubleshooting và anti-patterns tổng hợp

| Triệu chứng/quan niệm sai | Vì sao | Hành động |
| --- | --- | --- |
| Quorum declare `durable=false` fail | Quorum luôn durable | Chọn classic cho transient |
| Quorum exclusive fail | Exclusive không hỗ trợ | Classic / reusable reply |
| Server-generated name không chạy | Không hỗ trợ ở quorum | Classic server-named / Direct Reply-To |
| Global QoS gây channel error | Quorum không có global prefetch | `basicQos(n,false)` |
| Exclusive consumer không độc quyền | Quorum không hỗ trợ flag này | Single Active Consumer |
| Queue TTL thay message TTL | Queue lease ≠ event expiration | `x-message-ttl` cho messages |
| Redeclare không kéo dài TTL queue | Quorum queue TTL partial | Kiểm tra `expires` lease semantics |
| `reject-publish-dlx` không hoạt động | Không hỗ trợ | `reject-publish` + retry/outbox |
| Queue vượt `max-length` vài messages | In-flight window | Không xem limit là hard quota |
| `x-max-priority` không giới hạn priority | Quorum 4.3+ luôn 0–31 | Version-aware priority design |
| High priority 4.2 không strict | Hai buckets 2:1 | Dùng 4.3+ / separate queues |
| Message priority bị “mất” sau return | Returned messages có xử lý riêng | Không dựa toàn bộ ordering vào priority |
| `basic.nack` trên 4.3 không chạm delivery limit | Không tăng failed count | Reject/error policy + budget |
| Không có DLX khi poison vượt limit | Drop | Durable parking DLX |
| Có DLX mà vẫn mất một số messages | Default at-most-once transfer | Đánh giá at-least-once strategy |
| Bật at-least-once nhưng DLQ target down | Source giữ pending, disk tăng | Sửa target, capacity, throttle |
| Đổi overflow về drop-head rồi mất pending | Strategy có thể fallback at-most-once | Không đổi khi pending |
| ACK xong nhưng disk không giảm | WAL/segment compaction asynchronous | Theo dõi disk/compaction |
| RAM tăng dù body rất nhỏ | ≥32B/message/member metadata + TTL | Giới hạn backlog/queue count |
| Disk usage không bằng payload×3 | WAL/metadata/log/snapshots | Dùng observed metrics |
| Cluster có 5 nodes, queue mất quorum | Queue group N=3 subset members | `quorum_status`, AZ placement |
| Tạo hàng nghìn per-user queues | High churn/member overhead | Shared queues/stream/classic |
| Cần replay sau ACK | Quorum destructive consumption | Streams |
| Một event tới rất nhiều subscribers đắt | Replicated queue copy mỗi subscriber group | Streams |
| Publisher confirm được nhưng Billing chưa xử lý | Confirm là producer acceptance | Consumer results/outbox/inbox |
| Confirm timeout, publish trùng | Outcome UNKNOWN | Stable eventId + inbox |
| Đặt N=5 rồi thấy throughput giảm | Thêm Raft members và I/O | Đo fault model, N=3 nếu đủ |
| Tưởng quorum luôn chậm hơn classic | Hiệu suất phụ thuộc version/workload | Benchmark confirms + manual ACK |
| Mất majority, cố delete queue để chạy lại | Có nguy cơ data loss | Restore members/DR approvals |

### 56.1. Cách chẩn đoán có hệ thống

1. Xác nhận **RabbitMQ version** và queue type thực.
2. Kiểm tra feature config/effective policy.
3. Kiểm tra message count, body size, oldest age, Unacked.
4. Kiểm tra disk/memory/WAL/segment per node.
5. Xem member health, AZ placement và leader location.
6. Kiểm tra publisher confirms/returns/unknown timeouts.
7. Kiểm tra consumer ACK/idempotency/exception classification.
8. Xem DLX target health và pending dead letters.
9. Nếu workload không phù hợp, đề xuất stream/classic/architecture change thay vì tune vô hạn.
10. Reconcile business data trước destructive operations.

## 57. Câu hỏi tự kiểm tra

1. Quorum queue tối ưu cho kiểu workload nào?
2. Vì sao replicated queue không phải lựa chọn tốt cho RPC replies tạm?
3. Classic queue RabbitMQ 4.x có mirrored replication built-in không?
4. Quorum queue có thể non-durable không?
5. Quorum hỗ trợ exclusive queue và server-named name không?
6. Exclusive consumer khác Single Active Consumer thế nào?
7. Global QoS khác per-consumer QoS thế nào?
8. Queue TTL và message TTL là hai semantics gì?
9. Tại sao queue redeclare không nên được dùng để giữ lease quorum queue TTL?
10. `reject-publish-dlx` có được quorum hỗ trợ không?
11. Vì sao `reject-publish` có thể overshoot max-length?
12. Khi nào drop-head gây data loss trái SLA?
13. Message priority có tồn tại trên quorum 3.13 không?
14. Quorum priority 4.0–4.2 chia thành mấy buckets?
15. Từ 4.3 quorum có bao nhiêu strict priority levels?
16. `x-max-priority` có giới hạn priority ở quorum 4.3+ không?
17. Default priority nếu không có priority field trên quorum 4.3+ là bao nhiêu?
18. Vì sao prefetch và returned messages làm strict priority khó quan sát?
19. Default delivery-limit của quorum từ RabbitMQ 4.0 là bao nhiêu?
20. RabbitMQ 4.3+ `basic.nack` có tăng failed delivery count không?
21. Không có DLX thì message vượt limit ra sao?
22. Quorum at-least-once DLX đòi hỏi overflow strategy gì?
23. Khi target không xác nhận, source dead-letter pending có gây resource pressure không?
24. Quorum source lưu persistent data bất kể delivery mode; vậy tại sao vẫn cần publish persistent nếu DLX đến classic queue?
25. Native delayed retry 4.3 khác durable calendar scheduler thế nào?
26. N=3 quorum queue cần bao nhiêu online members?
27. Tại sao N=4 không chịu thêm một node fault so với N=3?
28. Một quorum member process dùng tối thiểu bao nhiêu metadata bytes mỗi message?
29. Dùng message TTL làm thay đổi overhead metadata như thế nào?
30. WAL size mặc định 512 MiB trong docs là per queue hay per node?
31. Tại sao ACK xong không làm disk giảm ngay?
32. RabbitMQ 4.3 cải thiện compaction như thế nào?
33. Vì sao body size lớn làm tăng write amplification/network?
34. Con số khoảng 5.000 quorum queues là hard cap hay review trigger?
35. Backlog 5 triệu messages là hard limit hay cảnh báo suitability?
36. Vì sao stream phù hợp replay và fan-out lớn?
37. Direct Reply-To có bảo đảm durable reply không?
38. Vì sao một queue per WebSocket client có thể làm broker quá tải?
39. Tại sao RabbitMQ quorum không thay database transactional outbox?
40. Cần đo metric nào để kết luận quorum có đáp ứng SLA không?
41. Khi nào nên chọn 5 members thay vì 3?
42. Làm sao xác minh quorum queue chịu được một AZ failure?
43. Khi migrate classic sang quorum, tại sao cần consumer idempotency?
44. Vì sao không dùng queue Ready=0 làm bằng chứng end-to-end success?
45. Kết hợp classic, quorum và stream trong cùng một RabbitMQ cluster có hợp lý không?

## 58. Checklist trước production

### 58.1. Chọn đúng semantics

- [ ] Nhu cầu thật sự là long-lived durable replicated work queue.
- [ ] Không dùng quorum cho ephemeral/exclusive/server-named queues.
- [ ] Có kế hoạch riêng cho RPC reply/Direct Reply-To nếu cần.
- [ ] Đã phân biệt work queue với replayable event log.
- [ ] Đã cân nhắc stream cho large fan-out và long backlog.
- [ ] Đã rà số queues và queue churn theo tenant/client.
- [ ] Nếu >~5000 quorum queues, có topology review và benchmark.
- [ ] Nếu backlog ~5M+ messages, có suitability review và phương án capacity/stream.
- [ ] Không dùng quorum native delayed retry thay durable calendar scheduler.

### 58.2. Feature/version compatibility

- [ ] Ghi RabbitMQ version trong architecture decision.
- [ ] Xác minh quorum luôn durable, non-exclusive.
- [ ] Không dùng global QoS, exclusive consumer hoặc server-named queue với quorum.
- [ ] Dùng per-consumer prefetch và SAC khi cần.
- [ ] Phân biệt message TTL/queue TTL, biết queue lease caveat.
- [ ] Không dùng `reject-publish-dlx` trên quorum.
- [ ] Xác minh `reject-publish` không phải hard quota chính xác.
- [ ] Biết message priority 3.13/4.0–4.2/4.3+ có semantics khác.
- [ ] Không dùng `x-max-priority` để hạn chế quorum 4.3+.
- [ ] Hiểu `basic.nack` 4.3+ không làm failed count tăng.
- [ ] Không thay queue type bằng policy/redeclare.

### 58.3. Resource capacity và HA

- [ ] Đã chọn N=3 hoặc N=5 dựa trên failure model.
- [ ] Members/leader phân bố đúng nodes/availability zones.
- [ ] Có disk headroom cho Raft WAL/segments/snapshots/compaction.
- [ ] Có RAM cho metadata index ≥32B/message/member và TTL overhead.
- [ ] Đã sizing WAL **per node**, không per queue.
- [ ] Có benchmark peak payload size p99 và publish/ACK rates.
- [ ] Có cross-AZ network RTT/egress sizing.
- [ ] Có follower catch-up capacity sau node failure.
- [ ] Theo dõi disk/memory alarms, leader elections và member health.
- [ ] Có giới hạn backlog/ingress và backpressure policy.
- [ ] Không chỉnh Raft tuning flags ngoài benchmark/migration có rollback.

### 58.4. Message reliability

- [ ] Publisher confirms, returns và UNKNOWN handling đầy đủ.
- [ ] Messages persistent khi DLX destination yêu cầu durability.
- [ ] Consumer manual ACK sau business DB commit.
- [ ] Có inbox/idempotency và stable event ID.
- [ ] Producer vừa commit DB vừa publish có transactional outbox.
- [ ] Có DLX/parking cho poison messages, không drop im lặng.
- [ ] At-least-once DLX được bật đúng điều kiện nếu cần.
- [ ] Target DLX có disk/replication/availability phù hợp.
- [ ] Có retry budget, backoff và terminal owner.
- [ ] Có business deadline/reconciliation cho stale events.
- [ ] Không coi Raft replicas là exactly-once business.

### 58.5. Kiểm thử và vận hành

- [ ] Benchmark compares confirms + manual ACK ở cùng payload/workload.
- [ ] Đo p50/p95/p99, sustained throughput và failover time.
- [ ] Đã chạy Java smoke lab có giới hạn số messages.
- [ ] Đã kiểm tra feature restrictions trong vhost disposable.
- [ ] Đã đối chiếu message priority theo version dùng thật.
- [ ] Đã làm sizing metadata/disk/network bằng tham số peak.
- [ ] Có alert oldest age, backlog, DLX pending, memory/disk alarms.
- [ ] Có runbook khi mất quorum, publisher blocked hoặc DLX target hỏng.
- [ ] Có migration blue-green và rollback nếu đổi classic sang quorum.
- [ ] Không chạy disk-full/high-churn/destructive tests trên production.
- [ ] Không log PII/secrets trong DLQ/metrics/diagnostics.
- [ ] Có owner của capacity, queue topology, retention và recovery.

## 59. Kết luận và tài liệu tham khảo

Quorum queue là lựa chọn mạnh cho **lưu bền công việc quan trọng, replicated HA và consumer ACK/retry**; nhưng nó có **giới hạn feature** và **chi phí Raft** không nên đẩy lên mọi use case chỉ vì muốn “cho an toàn”.

Những điểm cần giữ lại:

1. **Quorum không phải classic queue có thêm cờ HA.** Nó là replicated Raft data structure, đòi hỏi majority và disk/network.
2. **Không dùng cho queues tạm/exclusive/server-named hoặc global QoS.** Với RPC replies, classic/Direct Reply-To thường phù hợp hơn.
3. **Feature matrix phụ thuộc phiên bản.** Quorum priorities không có ở 3.13, hai mức ở 4.0–4.2 và strict 32 mức từ 4.3; delayed retry/consumer timeout cũng có version gate.
4. **TTL/length/DLX đều có caveats.** Queue TTL lease khác classic, `reject-publish-dlx` không hỗ trợ, at-least-once DLX cần `reject-publish` và có pending resource cost.
5. **Chi phí bao gồm metadata RAM, WAL chung trên node, segments/compaction, replicated disk/network, queue count và member operations.** Không chỉ lấy body × N.
6. **Khoảng 5.000 queues hoặc 5 triệu backlog** là những ngưỡng khuyến nghị **đánh giá lại kiến trúc**, không phải giới hạn cứng.
7. **Quorum thường không tối ưu cho extremely low latency, huge fan-out, replay hoặc historical backlogs.** Stream và classic có vị trí riêng.
8. **Raft HA không thay publisher confirms, consumer manual ACK, outbox/inbox/idempotency hoặc reconciliation.**
9. **Chọn bằng workload measurement và failure model**: disk/RTT/p99/compaction, AZ placement, max queue age, DLX và business completion.

**Câu hỏi thiết kế quan trọng không phải “quorum có nhiều tính năng hơn classic không?”, mà là “mỗi loại message cần mức an toàn và kiểu truy cập nào, và chi phí vận hành để đạt mức đó có hợp lý không?”.**

### Tài liệu chính thức

- [RabbitMQ — Quorum Queues: Use Cases, Feature Matrix, Resource Use](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Quorum Queues 3.13 (so sánh tính năng trước 4.0)](https://www.rabbitmq.com/docs/3.13/quorum-queues)
- [RabbitMQ — Quorum Queues 4.2 (hai mức priority)](https://www.rabbitmq.com/docs/4.2/quorum-queues)
- [RabbitMQ — Quorum Queues 4.3 (strict priority, delayed retry, compaction)](https://www.rabbitmq.com/docs/4.3/quorum-queues)
- [RabbitMQ — RabbitMQ 4.3 Release Highlights (2026-04-23)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Queue Priority](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Consumers: Exclusive and Single Active Consumer](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Queue Length and Overflow](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Clustering and Quorum-Critical Checks](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Blue-Green Migration of Mirrored Classic Queues](https://www.rabbitmq.com/docs/blue-green-upgrade)
- [Spring AMQP — Broker Configuration and QueueBuilder](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — RabbitTemplate and Publisher Confirms/Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)






