# Publisher chậm do confirms, cảnh báo đĩa hoặc bộ nhớ

Một service Java gửi events vào RabbitMQ bình thường đạt 3.000 messages/s. Sau khi tăng lượng đơn hàng, tốc độ còn 80 messages/s và hàng đợi outbox ngày càng dài. Log của publisher xuất hiện `waitForConfirmsOrDie timeout`. Đội vận hành nghi **publisher confirms quá chậm**, trong khi RabbitMQ Management UI lại có một số connections mang trạng thái `blocked`. Nên tắt confirms để tăng tốc? Tăng `disk_free_limit`, tăng memory watermark hay tăng số publisher threads? Tất cả đều có thể làm sự cố dữ liệu nghiêm trọng hơn nếu chưa biết nguyên nhân.

Bài thuộc chương **Chẩn đoán sự cố** của module RabbitMQ. Ta sẽ phân biệt ba nhóm nguyên nhân trực tiếp liên quan chủ đề: **(1) cách publisher đợi confirms làm giảm throughput**, **(2) disk resource alarm chặn publishing**, **(3) memory resource alarm chặn publishing**. Ngoài ra, ta phải loại trừ những hiện tượng có triệu chứng tương tự: queue leader/replication hoặc fsync chậm, flow control tạm thời, network/TLS, connection/channel churn, unroutable events, code dùng shared channel không an toàn và giới hạn phía ứng dụng. Nội dung có Java Client, Spring AMQP, exchange/binding, quorum queue, publisher returns/confirms, consumer ACK, retry/DLQ, monitoring và runbook khôi phục an toàn.

> **Quy tắc đầu tiên:** Đừng tắt publisher confirms, hạ `disk_free_limit` hay nâng `vm_memory_high_watermark` để “làm publisher chạy tiếp” trước khi biết broker có đang bảo vệ dữ liệu hay không. Publisher confirm là **tín hiệu broker nhận trách nhiệm**, resource alarm là **cơ chế backpressure**, còn kết quả publish timeout thường là **UNKNOWN**, không đồng nghĩa broker chưa nhận message.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả chính xác `basic.publish → routing → queue acceptance → publisher confirm` và phân biệt confirm với consumer ACK.
2. Phân biệt **send call latency**, **time-to-confirm**, **successful confirmed throughput**, **mandatory return/NACK** và **outbox lag**.
3. Nhận diện anti-pattern **publish một message rồi synchronously wait confirm**; lựa chọn batch hoặc asynchronous confirms có giới hạn in-flight.
4. Giải thích `confirm.select`, `basic.ack`/`basic.nack` phía publisher, delivery sequence number, `multiple=true` và confirm ordering.
5. Hiểu khi persistent message vào durable classic queue hoặc quorum queue thì thời điểm broker confirm liên quan disk fsync hoặc majority acceptance.
6. Chẩn đoán memory alarm, disk alarm, connection state `blocked`/`blocking` và transient flow control.
7. Dùng `rabbitmq-diagnostics alarms/status/memory_breakdown`, `rabbitmqctl list_connections/list_channels`, Management UI/HTTP API và Prometheus để tìm điểm nghẽn.
8. Đọc đúng memory high watermark và disk free limit; chọn cấu hình RAM/disk phù hợp, đặc biệt khi chạy Kubernetes.
9. Xây dựng phép đo publisher latency, confirm window, ACK/NACK/return, blocking callbacks trong Java Client và Spring AMQP.
10. Thực hiện lab an toàn với dữ liệu giả, mô phỏng resource alarm chỉ trên broker disposable, khôi phục cấu hình và đối soát message IDs.
11. Lập incident runbook có điều kiện GO/HOLD/ROLLBACK, giữ data safety, outbox và idempotency.

## 2. Phân biệt “publisher chậm” là chậm chặng nào

```mermaid
flowchart LR
  APP["Ứng dụng Java / Spring\nDB outbox → publisher"] --> PUB["basic.publish\nclient/channel/socket"]
  PUB --> CON["TCP / TLS / connection\nblocked? network?"]
  CON --> EX["Exchange và bindings\nroute → queue(s)"]
  EX --> QUE["Queue leader\nmemory + disk / Raft replication"]
  QUE --> CONF["Publisher basic.ack / basic.nack\ntrên publishing channel"]
  CONF --> APP
  EX -.-> RET["basic.return nếu mandatory và NO_ROUTE"]
  RET -.-> APP
```

| Chỉ số | Ý nghĩa | Dễ nhầm với |
|---|---|---|
| **publish attempted/s** | Số lần ứng dụng gọi publish | Broker accepted/s |
| **publish-call duration** | Thời gian hàm gửi quay về | Thời gian broker confirm |
| **confirm latency** | Từ publish đến publisher ACK/NACK | Consumer processing latency |
| **outstanding/unconfirmed** | Số publishes vẫn chưa có confirm | Queue messages Unacked |
| **confirm ACK/s** | Broker xác nhận publish(s) | Unique business success/s |
| **NACK/s** | Broker không thể nhận trách nhiệm cho publish(s) | Unroutable return |
| **mandatory return/s** | Broker không tìm được queue đích cho message | Publish NACK |
| **blocked duration** | Broker thông báo/connection bị backpressure | JVM thread BLOCKED state |
| **outbox oldest age** | Business events chưa được broker xác nhận/routable | Ready trong broker queue |

**Hai khái niệm Unacked khác nhau:** `rabbitmq_detailed_channel_messages_unconfirmed` đo **publishes chưa có broker confirm**; còn `rabbitmq_detailed_queue_messages_unacked` đo **deliveries tới consumer chưa được consumer ACK**. Trên dashboard có thể cả hai cùng cao, nhưng cách điều tra khác nhau.

### Một ví dụ timeline

```text
10:00:00.000  DB transaction COMMIT order + outbox(eventId=E-42)
10:00:00.005  Publisher send E-42 (mandatory=true, persistent)
10:00:00.007  Socket write returned; KHÔNG chứng minh broker accepted
10:00:00.120  Broker accepts E-42 on quorum majority
10:00:00.125  Publisher receives basic.ack (sequence 42)
10:00:00.130  App marks outbox E-42 accepted+routable
10:00:00.200  Consumer receives E-42
10:00:00.250  Consumer COMMIT business transaction, then basic.ack delivery
```

**Publisher ACK và consumer ACK độc lập.** Việc consumer xử lý xong không phải điều kiện để broker gửi publisher confirm. Ngược lại, một publisher confirm ACK không bảo đảm message đã được consumer xử lý.

## 3. Cây quyết định: confirm slow hay broker đang chặn?

```mermaid
flowchart TD
  START["Publisher throughput giảm / timeout"] --> AL{"rabbitmq-diagnostics alarms\ncó memory/disk alarm?"}
  AL -->|Có| RES["NHÁNH 2/3: resource alarm\nKiểm tra node phát alarm, RAM/disk và blocked connections"]
  AL -->|Không| ST{"list_connections state\nblocked / blocking?"}
  ST -->|Có| FLOW["Kiểm tra alarms theo thời gian,\ntransient flow/TCP, connection usage"]
  ST -->|Không| CONF{"Confirm latency/unconfirmed tăng?\nQuorum/disk p99 cao?"}
  CONF -->|Có| WAIT{"Publisher dùng wait-per-message?"}
  WAIT -->|Có| BATCH["NHÁNH 1: stop-and-wait\nBatch/async confirms với bounded window"]
  WAIT -->|Không| HOT["Queue leader/replication/fsync/network\nvà publisher throughput budget"]
  CONF -->|Không| OTHER["Đo application DB outbox / thread pool / TLS /\nchannel churn / wrong exchange / mandatory returns"]
  RES --> VERIFY["Bảo vệ data; monitor, fix root cause,\nkhông bỏ confirms"]
  BATCH --> VERIFY
  HOT --> VERIFY
  FLOW --> VERIFY
  OTHER --> VERIFY
```

**Cần một chuỗi thời gian**, không dựa vào một ảnh chụp: alarm có thể chớp tắt giữa hai lần chạy CLI; publishers có thể bị blocked rồi unblocked trước khi bạn nhìn vào. Tương quan **alarm onset → connection.blocked event → confirm backlog → outbox lag** là bằng chứng mạnh hơn riêng từng counter.

### Bảng tín hiệu ban đầu

| Quan sát | Nghi ngờ ưu tiên | Cần xác minh |
|---|---|---|
| Không có alarms, mỗi message chờ confirm, throughput ≈ 1/RTT | **Confirm stop-and-wait** | Client code, publish→confirm histogram |
| Disk alarm active, publisher connections blocked | **Disk free < disk_free_limit** | Per-node disk free, PV mount, disk usage |
| Memory alarm active, publishers blocked | **RabbitMQ mem > watermark** | Memory breakdown, cgroup/RSS, queue state |
| Không alarms, unconfirmed cao, confirms tăng chậm | **Disk fsync/quorum/queue bottleneck** | Queue leader/members, IO p99, CPU/network |
| publish call nhanh nhưng confirmed/s thấp | Async publishes buffered/chưa ACK | In-flight count, channel/NACK/returns, no-route |
| Confirm ACK nhanh nhưng business event không đến queue | **Unroutable** hoặc wrong exchange/queue | mandatory return + route check |
| Nhiều TCP reconnect/channels churn | Client instability/TLS/auth/channel errors | Broker/app logs, list_connections |
| Connection `flow` không `blocked`, alarms none | Transient broker flow control | Flow metrics, resource utilization, rates |

## 4. Publisher confirms: cơ chế đảm bảo nào?

Trong AMQP 0-9-1, client gọi `confirm.select` trên channel rồi publish. RabbitMQ gửi `basic.ack`/`basic.nack` tới **publisher** với **publish sequence number**. ACK có thể xác nhận **một** hoặc **nhiều** sequences (`multiple=true`), và thứ tự confirm **không nhất thiết** trùng tuyệt đối với publish order vì các queues có yêu cầu durability khác nhau.

```mermaid
sequenceDiagram
    participant P as Java Publisher
    participant X as Exchange
    participant Q as Quorum Queue
    P->>X: confirm.select / basic.publish seq=101
    X->>Q: Route persistent message
    Q->>Q: Raft replication → majority acceptance
    Q-->>P: basic.ack seq=101 (publisher confirm)
    Note over P,Q: Không đợi consumer ACK
```

Các thời điểm điển hình theo queue type:

- **Persistent message + durable classic queue:** broker confirm sau khi message được lưu bền vững, có thể theo **disk batching**; trong tải ổn định, ACK latency có thể đạt hàng trăm milliseconds mà không có resource alarm.
- **Persistent message + quorum queue:** broker confirm sau khi **quorum replicas** đã chấp nhận message và xác nhận tới leader; liên quan Raft replication, leader/disk/network.
- **Unroutable:** nếu message không vào queue nào, broker vẫn có thể gửi publisher ACK; với `mandatory=true`, **basic.return đến trước publisher ACK**. Do đó ***confirm ACK không chứng minh đã route tới một queue***.
- **Consumer ACK:** chỉ báo consumer delivery đã được xử lý/settled; không thuộc publisher confirmation flow.

Không suy ra rằng mỗi publisher ACK = một fsync riêng. RabbitMQ batch disk writes/confirm responses; đây là lý do chờ một ACK sau **từng publish** có thể tạo throughput thấp dù broker khỏe.

### ACK, NACK, RETURN và UNKNOWN

| Kết quả | Broker/correlation nói gì? | Hành động publisher |
|---|---|---|
| **Confirm ACK**, không Return | Broker đã chấp nhận publish và route nếu routing thực sự tới queue | Mark outbox accepted; không đồng nghĩa consumer success |
| **Confirm ACK + mandatory Return** | Message **không route tới queue** | Không mark successful routing; kiểm tra binding/routing |
| **Confirm NACK** | Broker không thể chịu trách nhiệm xử lý publish | Retry có giới hạn, cùng eventId/idempotency |
| **Channel closed / connection lost / confirm timeout** | Outcome **UNKNOWN**; message có thể đã persist | Giữ outbox pending, reconcile/retry an toàn |
| **Protocol exception** (nonexistent exchange) | Channel có thể bị đóng, không phải NO_ROUTE kiểu return | Fix exchange/permissions/topology rồi retry |

**Không retry ngay trong callback I/O thread của RabbitMQ Java Client** khi nhận confirm NACK: hãy chuyển eventId vào bounded work queue/outbox relay để xử lý từ publisher thread. Việc publish trực tiếp trong confirm callback có thể gây concurrency/thread-safety, backpressure và deadlock.

## 5. Vì sao chờ xác nhận từng message làm publisher chậm?

Với thuật toán đơn giản:

```java
channel.confirmSelect();
for (byte[] payload : messages) {
    channel.basicPublish("orders.events", "order.created",
            true, properties, payload);
    channel.waitForConfirmsOrDie(10_000);
}
```

Mỗi message phải đợi một **network + broker processing + confirmation round trip** trước khi gửi message tiếp theo. Nếu confirm p50 ≈ 20ms, throughput lý tưởng một channel có thể chỉ ~50 messages/s dù broker xử lý được nhiều nghìn/s.

\[
\mu_{\text{stop-and-wait}} \lesssim \frac{1}{L_{\text{confirm}}}
\]

Ví dụ 100ms/confirm → lý tưởng khoảng **10 messages/s/channel**, trước khi trừ CPU/serialization/socket overhead.

### So sánh ba phương án

| Phương án | Độ phức tạp | Throughput tiềm năng | Rủi ro và biện pháp |
|---|---|---|---|
| **A. Sync từng message** | Thấp | Thấp do stop-and-wait | Dễ viết, không phù hợp sustained high-throughput |
| **B. Publish batch rồi sync wait** | Vừa | Cao hơn; amortize RTT/fsync | Giữ batch IDs, retry các UNKNOWN nếu timeout |
| **C. Async confirm + bounded in-flight** | Cao hơn | Tốt khi điều khiển window đúng | Map seq→eventId, NACK/return, memory cap, recovery |

Ví dụ batch:

```java
channel.confirmSelect();
int batchSize = 100;
int sentInBatch = 0;
for (byte[] payload : messages) {
    channel.basicPublish("orders.events", "order.created",
            true, properties, payload);
    sentInBatch++;
    if (sentInBatch == batchSize) {
        channel.waitForConfirmsOrDie(10_000);
        sentInBatch = 0;
    }
}
if (sentInBatch > 0) {
    channel.waitForConfirmsOrDie(10_000);
}
```

**Không dùng batch timeout để coi toàn bộ batch “thất bại chắc chắn”.** Timeout nghĩa là chưa xác định được một số kết quả confirm; một phần messages đã accepted. Muốn xử lý đúng cần persist eventIds trong outbox, theo dõi từng publish/confirm (hoặc xử lý batch UNKNOWN với dedup), và không gửi một batch vô hạn khiến heap tăng.

### Pipeline window để tránh quá tải

Async publisher tốt cần một **giới hạn số unconfirmed events** (ví dụ 100–1.000, chỉ là điểm bắt đầu lab). Nếu broker có alarm, confirm về chậm, window sẽ đầy; publisher **ngừng lấy thêm outbox records** và backpressure dồn về nguồn dữ liệu bền vững thay vì giữ hàng triệu payload trong JVM heap.

```text
pendingOutboxRows = DB durable
inFlightWindow = 200

while (hasPending && !shutdown) {
  waitUntil(inFlightCount < 200);
  publish(nextEventId, payload);
  track(sequenceNumber -> eventId);
}

onConfirm(ACK):
  if (noReturnFor(eventId)) markOutboxAccepted();
  releaseWindowSlot();

onConfirm(NACK/timeout/connectionLost):
  keepOutboxPendingOrUnknown();
  releaseWindowSlot only after reconciling channel generation;
  retry via bounded scheduler, preserve eventId;
```

Đây là **pseudocode**, không có giải pháp tự động cho connection recovery/ordering. Trong production cần thiết kế channel generation, per-message correlation, futures/timeouts, retry with jitter và không mark accepted trước khi return/confirm semantics được quyết định.

## 6. Nhánh disk: khi RabbitMQ thiếu dung lượng ghi

RabbitMQ có **free disk space alarm**: nếu lượng dung lượng trống trên filesystem lưu database/message data xuống thấp hơn `disk_free_limit`, broker tạm **chặn các connections đang publish**. Lý do: cả transient messages cũng có thể phải page xuống disk khi thiếu RAM; tiếp tục nhận vô hạn message có thể khiến disk đầy và broker mất khả năng vận hành.

```mermaid
flowchart LR
  P["Publishers"] --> B["RabbitMQ publishers blocked"]
  D["Node X: free disk space\n< disk_free_limit"] --> B
  B --> T["App socket backpressure;\nconfirm wait / timeout"]
  Q["Existing queues"] --> C["Consumers continue to drain\nnếu queue còn available"]
  C --> FREE["Giảm backlog / giải phóng disk\nnếu retention và queue type cho phép"]
  FREE -.-> D
```

### Ngưỡng cảnh báo disk

RabbitMQ tài liệu hiện hành nêu default `disk_free_limit` là **50 MB** — một giá trị tiện để tutorial/dev boot trên ổ nhỏ, **không phải mức an toàn cho production**. Tài liệu production khuyến nghị đặt disk free alarm watermark tối thiểu xấp xỉ **memory high watermark** của broker, tùy peak write/retention/IO và kế hoạch recovery.

Ví dụ `rabbitmq.conf`:

```ini
# Ví dụ production-sized watermark, cần hiệu chỉnh theo workload.
disk_free_limit.absolute = 4Gi
```

Lệnh thay đổi runtime (mang tính vận hành, **không** chạy tùy tiện khi incident đang diễn ra):

```bash
# Runtime only: cần update rabbitmq.conf để persist sau restart.
rabbitmqctl set_disk_free_limit 4Gi
```

**Cảnh báo:** Giảm `disk_free_limit` từ 4Gi xuống 50MiB để tắt alarm có thể cho publisher gửi tiếp vào filesystem sắp đầy; khi cạn disk, broker có thể crash hoặc lỗi ghi nghiêm trọng. Cần **tăng dung lượng thật / giảm ingress / drain backlog / kiểm tra retention** trước. Thay đổi threshold chỉ sau đánh giá headroom, không phải “fix” cho disk saturation.

### Disk alarm khác disk I/O bottleneck

| Hiện tượng | Có disk alarm? | Publisher gặp gì? | Cần đo thêm |
|---|---|---|---|
| Disk gần đầy dưới watermark | Có | Blocked connections, publish timeouts | Free bytes, PV usage, node phát alarm |
| Disk còn trống nhưng fsync p99 cao | Thường không | Confirm latency cao dù state running/flow | Disk latency/IOPS, write throughput |
| Quorum queue leader replication chậm | Không nhất thiết | Confirms đến chậm do followers/network/disk | Majority/leader, network, Raft metrics |
| Persistent message store đang batch fsync | Không | Confirm ACK có thể có độ trễ hàng trăm ms | Confirm histogram; batch vs sync-per-message |
| Filesystem read-only/CSI IO error | Có thể | Queue errors/connection close, confirm UNKNOWN | Pod/OS logs, mount, data safety |

**Disk free nhiều không đồng nghĩa disk nhanh.** Một PV được cấp 200Gi nhưng có IOPS/throughput thấp vẫn có thể làm persistent confirms chậm. Với Kubernetes, kiểm tra **PVC/PV, storage class, disk throttling/CSI, node fsync p95/p99**, không chỉ `df -h`.

### Node/queue placement và dung lượng

Nếu quorum queue có leader trên node A và followers trên B/C, kiểm tra cả **A, B và C**: majority acceptance phụ thuộc các members; một follower disk rất chậm có thể ảnh hưởng replication theo tình huống. Ngoài ra, **alarm từ một RabbitMQ node có thể ảnh hưởng publishers trên toàn cluster**, nên nhìn local disk của node mà Java đang kết nối thôi chưa đủ.

## 7. Nhánh memory: khi Erlang VM vượt watermark

RabbitMQ có `vm_memory_high_watermark`, mặc định khoảng **0.6 (60%) lượng RAM mà broker nhận biết**. Khi memory footprint của node vượt ngưỡng, nó bật **memory alarm** và các publishers trong cluster bị backpressure. Ngưỡng này là **điểm bắt đầu hạn chế publishers**, **không phải hard memory cap**: RabbitMQ vẫn có thể dùng nhiều RAM hơn watermark, và OS/Kubernetes vẫn có thể OOMKill process.

```ini
# Minh họa: với container limit 4Gi, chọn ngưỡng có headroom.
vm_memory_high_watermark.absolute = 2Gi
```

Tài liệu RabbitMQ khuyến nghị **absolute memory watermark trên Kubernetes/container**, vì broker có thể không xác định cgroup memory limit đúng trong mọi môi trường. Không đặt watermark sát cgroup limit rồi mong alarm ngăn được OOM: cần phần trống cho runtime buffers, Erlang VM, kernel và peak workload.

### Memory breakdown dùng để xác định nguồn

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics memory_breakdown --unit megabytes
rabbitmq-diagnostics alarms
```

| Thành phần memory | Ví dụ nguyên nhân | Hướng tiếp cận |
|---|---|---|
| Queue processes/message metadata | Nhiều queues/bindings, backlog lớn | Phân tích queue counts, TTL/retention, drain |
| Binary messages, message buffers | Large payloads, messages in memory | Giới hạn payload, rate control, queue types |
| Connections/channels | Quá nhiều connections/channels, churn | Connection pooling, channel reuse, publisher caps |
| Erlang processes/ETS | Queue replicas/plugins/metadata | Kiểm tra node/process/memory breakdown |
| Plugin/management metrics state | Rất nhiều queue/connection metrics/cardinality | Tuning management scrape, review plugin footprint |
| JVM app memory (không nằm ở broker) | Pending futures/outbox payloads không giới hạn | App heap metrics và bounded confirm window |

**Đừng nhầm Java publisher heap OOM với RabbitMQ broker memory alarm.** Trong một hệ thống, JVM có thể giữ 2 triệu pending futures vì callbacks không tới, dù broker không báo alarm. Ngược lại, RabbitMQ có thể đang alarm trong khi app heap còn ổn. Theo dõi cả hai đầu.

### Tăng memory watermark có giải quyết không?

Chỉ cân nhắc nếu đo được broker dùng RAM hiệu quả, container/host còn **headroom thật**, latency và GC phù hợp, owner phê duyệt. Tăng tương đối từ 0.6 lên 0.9 trên Pod limit 4Gi có thể khiến RabbitMQ OOMKilled trước khi alarm giảm tải kịp. **Mặc định ưu tiên giảm producer ingress, thu hẹp buffer/in-flight, tiêu thụ bền vững, thêm RAM hoặc phân phối queue load**.

Lệnh runtime có ảnh hưởng ngay (chỉ ghi để nhận diện, **không sử dụng như cách né alarms**):

```bash
# Đọc lại ngưỡng trong rabbitmq-diagnostics status.
# Chỉ thay khi sizing/rollback plan đã được phê duyệt:
rabbitmqctl set_vm_memory_high_watermark absolute 2Gi
```

Runtime setting có thể không tồn tại sau restart nếu không thay `rabbitmq.conf` tương ứng. Ưu tiên cấu hình declarative có review/audit.

## 8. Trạng thái `running`, `flow`, `blocking` và `blocked`

RabbitMQ Management UI/CLI hiển thị trạng thái connection. **`flow` và `blocked` không giống nhau**:

| State | Bản chất | Diễn giải phù hợp |
|---|---|---|
| `running` | Connection hoạt động bình thường | Không chứng minh confirms/queue ổn tuyệt đối |
| `flow` | **Transient flow control**: broker liên tục hạn tốc publishers để queues/replication bắt kịp | Chậm do broker throughput bottleneck, thường không có disk/memory alarm |
| `blocking` | Đang có resource alarm, connection **chưa** bị chặn bởi hoạt động publish liên quan | Không coi là đã blocked |
| `blocked` | Có resource alarm và connection đang publish bị broker **tạm dừng đọc** | Publisher send/confirm có thể kẹt hoặc timeout |
| `closing`/`closed` | Connection kết thúc hoặc bị đóng | Xem reason, TLS/heartbeat/churn |

Theo RabbitMQ, khi node memory/disk alarm xuất hiện, các connections **chỉ dùng tiêu thụ** không bị chặn bởi alarm và vẫn có thể drain messages. Vì một TCP connection có thể vừa publish vừa consume, nếu muốn giảm ảnh hưởng lẫn nhau nên **tách publisher connections và consumer connections** theo kiến trúc app.

### Kết nối bị blocked có nghĩa gì trên client?

Broker tạm ngừng **đọc frames** từ publisher connection, gây **TCP backpressure**; tùy client buffers, `basicPublish` có thể trả về sớm, chậm rồi bị chặn, hoặc ném timeout/I/O exception. Những confirms còn pending có thể chưa đến. Không được viết:

```java
// SAI: call trả về != broker accepted.
channel.basicPublish(exchange, key, props, payload);
outbox.markPublished(eventId);
```

Mà phải duy trì **outbox pending** tới khi biết confirm ACK (và không có mandatory Return), hoặc trạng thái UNKNOWN nếu connection bị mất.

### Transient flow control không tự động có `connection.blocked` callback

RabbitMQ Java Client blocked listener phản ánh **resource alarm**, không phải mọi transient `flow` throttling event. Do đó app chỉ đếm callbacks `handleBlocked` mà bằng 0 **không chứng minh broker không áp flow control**. Xem `rabbitmqctl list_connections name state` và publisher rates/queue metrics.

### Mô hình vòng phản hồi

```mermaid
flowchart TB
  LOAD["Publisher gửi quá nhanh"] --> HOT["Queue/replication/disk không theo kịp"]
  HOT --> FLOW["Broker transient flow hoặc alarm"]
  FLOW --> LAT["Pending confirms và app outbox age tăng"]
  LAT --> RETRY{"App retry ngay, không giới hạn?"}
  RETRY -->|Có| STORM["Retry storm / double publishes / heap bão hòa"]
  STORM --> LOAD
  RETRY -->|Không| BOUND["Bounded in-flight + backoff\nDuy trì idempotency"]
  BOUND --> REC["Điều chỉnh arrival theo capacity thật"]
```

**Retry phải giảm tải**, không tạo thêm vòng áp lực. Có thể giảm rate publisher, batch nhỏ hơn, exponential backoff with jitter, và dùng circuit breaker/cooldown; giữ outbox bền vững, không xóa messages.

## 9. Đo confirm latency đúng cách

Xây histogram:

```text
eventId=E-1001
publish timestamp       = 12:00:00.000
local send returned     = 12:00:00.004
broker confirm ACK time = 12:00:00.105
confirm latency         = 105 ms
publish call duration   = 4 ms
```

Nếu đo `RabbitTemplate.convertAndSend()` hoặc Java `Channel.basicPublish()` duration và gọi đó là confirm latency, sai ở API asynchronous. Đo **thời gian giữa publish và confirm callback/future completion**. Cần ghi thêm:

- p50/p95/p99 confirm latency.
- Outstanding/unconfirmed count và age của oldest outstanding.
- Attempted/s, confirmed/s, returned/s, NACK/s.
- Time spent `connection.blocked` và times in `flow` (nếu quan sát được).
- Queue ingress, queue type, leader/followers, persistent vs transient bytes.
- Producer thread pool/backpressure, outbox pending count/oldest age.

### Little's Law cho confirm window

Trong hệ ở trạng thái gần **steady-state**, nếu publisher accepted rate là \(\lambda\) events/s, mean confirm latency \(W\) giây thì số publishes đang chờ confirm xấp xỉ:

\[
L = \lambda \times W
\]

Ví dụ cần 2.000 confirmed messages/s, mean confirm latency 50ms:

\[
L \approx 2000 \times 0.05 = 100 \text{ unconfirmed events}
\]

Đó là **baseline lý tưởng** cho window, chưa tính p99/burst/redelivery, payload size hay memory constraints. Với 1.000 events in-flight và 1MiB payload, app có thể giữ **~1GiB raw payload** trước overhead. Điều khiển window theo **số messages + tổng bytes + oldest age**, không tăng vô hạn chỉ để đạt benchmark.

**Khi alarm đang kéo dài và confirmations dừng**, hệ không ổn định; Little's Law không cho một W hữu hạn đáng tin. Không lấy một phép nhân để chứng minh có thể chịu backlog vô hạn.

## 10. Thu evidence bằng RabbitMQ CLI (read-only)

Trước tiên xác định đúng **cluster, broker node, vhost, exchange, queue và publisher connection name**.

```bash
# Health và tài nguyên từ RabbitMQ node đang chạy.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics memory_breakdown --unit megabytes
rabbitmqctl cluster_status

# Theo connection: state=running/flow/blocking/blocked.
rabbitmqctl list_connections \
  name user vhost state channels send_pend

# Publisher confirm mode và số publish chưa được confirm.
rabbitmqctl list_channels \
  name vhost confirm messages_unconfirmed

# Queue đích / queue type / Ready / Unacked / consumer count.
rabbitmqctl list_queues -p / \
  name type state messages_ready messages_unacknowledged consumers

# Nếu queue là quorum:
rabbitmq-queues quorum_status -p / orders.created.q
```

**Một vài lưu ý:**

1. `list_channels messages_unconfirmed` **không phải** consumer `messages_unacknowledged`.
2. `confirm=true` cho biết channel đang confirm mode, không đảm bảo app đã implement callback đúng.
3. Không thấy alarms ở node này **chưa đủ**: kiểm tra những nodes khác và time series khi incident đã xảy ra.
4. `list_queues` nên lọc vhost hoặc queue khi cluster có rất nhiều queues; CLI snapshot không phù hợp scrape liên tục mỗi giây.
5. `send_pend` cao là số dữ liệu chờ gửi tới client ở connection; kết hợp network/socket, không tự suy rằng nguyên nhân là disk.

### Kubernetes-specific evidence

```bash
# Chỉ đọc, chọn namespace/cluster đúng.
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get pods,pvc -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp

# Chạy CLI trong một Pod RabbitMQ đang Ready.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics memory_breakdown --unit megabytes
```

Khi PV gần đầy, kiểm tra PVC/storage class/CSI/node filesystem thực tế; đừng xóa PVC hoặc queue khi chưa có recovery plan. Cgroup memory limit/Pod OOMKilled phải so với RabbitMQ memory watermark (đây là hai cơ chế khác nhau).

## 11. Management UI/API: xác định connection nào bị blocked

Trong Management UI, quan sát theo trình tự:

1. **Overview/Nodes:** memory, memory watermark, free disk, disk limit, node alarms, total publish/confirm rates.
2. **Connections:** names, client identity, state `running/flow/blocked/blocking`, channels, send pending.
3. **Channels:** confirm mode, messages unconfirmed, publish/confirm/return rates.
4. **Exchanges:** publish in, publish out, unroutable drops/returns.
5. **Queues:** queue type, Ready/Unacked, queue leader/quorum members, queue ingress, ACK rates.
6. **App dashboard:** outbox oldest age, confirm histogram, blocked callback durations, thread pool/heap.

### HTTP API examples

```bash
# Local disposable management endpoint; use HTTPS in production.
# Password lấy từ secret manager và không bật shell tracing.
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/nodes"

# Filter connections, tùy version/fields response.
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/connections" |
  jq '.[] | {name, user, vhost, state, channels, send_pend}'

# Queue names are URL-encoded; default vhost "/" -> "%2F".
curl --fail --silent \
  --user "${RABBITMQ_USERNAME}:${RABBITMQ_PASSWORD}" \
  "http://127.0.0.1:15673/api/queues/%2F/orders.created.q" |
  jq '{name, type, state, messages, messages_ready,
       messages_unacknowledged, consumers}'
```

**Không log full JSON production vô điều kiện**: API có thể mang client properties, username, routing metadata hoặc thông tin nội bộ nhạy cảm. Lọc đúng fields; quản lý quyền Management API riêng, không đưa management admin credentials vào publisher runtime.

### Metrics nào không được đánh đồng?

- Exchange `publish in/s` khác queue `enqueue/s` khi fanout hoặc mandatory returns.
- `Messages confirmed/s` là broker publish acceptance, **không phải** consumer ACK/s.
- `messages_unconfirmed` cao có thể phản ánh fsync/quorum chậm hoặc broker alarm, cần kết hợp logs/connection state.
- Management API field có thể thiếu/null khi sample window không có data: **missing ≠ 0**.

## 12. Prometheus: xác định confirm backlog, flow và tài nguyên

RabbitMQ Prometheus plugin thường dùng port `15692`. Endpoint `/metrics` mặc định ưu tiên số liệu **aggregated**, còn `/metrics/detailed` có các families theo exchange, connection và channel. Các số liệu per-object đắt hơn; hãy chỉ thu khi thực sự phục vụ điều tra publisher.

```bash
# Node metrics (aggregated).
curl --fail 'http://127.0.0.1:15693/metrics'

# Exchange publish/confirmed/unroutable counts.
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=exchange_metrics'

# Channel outstanding publishes; có chi phí cardinality cao.
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=channel_metrics'

# TCP pending packets, channel counts...
curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=connection_metrics'
```

**Lưu ý:** `/metrics/detailed` phải có đúng `family=...`; không gọi endpoint thiếu family rồi kết luận “broker không có metrics”. Với cluster hàng chục nghìn connections/channels, scrape channel metrics có thể tốn tài nguyên; chỉ dùng time-limited scrape hoặc sampling phù hợp, đừng nhân metrics cardinality lên mức gây thêm incident.

### PromQL theo Exchange (counter)

```promql
# Publish attempts mà broker đã quan sát ở exchange.
rate(
  rabbitmq_detailed_exchange_messages_published_total{
    job="rabbitmq-exchanges"
  }[5m]
)

# Broker publisher confirmations trên exchange.
rate(
  rabbitmq_detailed_exchange_messages_confirmed_total{
    job="rabbitmq-exchanges"
  }[5m]
)

# Messages mandatory=true bị return do NO_ROUTE.
rate(
  rabbitmq_detailed_exchange_messages_unroutable_returned_total{
    job="rabbitmq-exchanges"
  }[5m]
)

# Unroutable messages bị drop vì không mandatory.
rate(
  rabbitmq_detailed_exchange_messages_unroutable_dropped_total{
    job="rabbitmq-exchanges"
  }[5m]
)
```

### PromQL theo Channel/Connection (gauge)

```promql
# Pub messages còn pending confirm trong từng channel.
rabbitmq_detailed_channel_messages_unconfirmed{
  job="rabbitmq-publisher-channels"
}

# Packets còn chờ được gửi qua network connection.
rabbitmq_detailed_connection_pending_packets{
  job="rabbitmq-connections"
}
```

**Không dùng `rate(channel_messages_unconfirmed[5m])` làm confirms/s**: đó là gauge, không phải counter. Và không lấy hiệu hai giá trị aggregate publisher attempted/s - confirmed/s ở những thời điểm/các nodes khác nhau làm “messages bị mất”, bởi xác nhận có độ trễ, fanout, returns và counters có thể reset khi restart.

### Một số đồ thị nên chuẩn hóa

| Biểu đồ | Nguồn | Dấu hiệu quan trọng |
|---|---|---|
| Confirm latency p50/p95/p99 | **App** Micrometer/OTel Timer | Disk/quorum/algorithm slow |
| Attempted vs confirmed vs returned vs NACK | App + exchange metrics | Routing/errors/acceptance |
| Unconfirmed per publisher channel | Channel detailed metric | Confirm window saturated |
| Connection states `flow/blocked` | Management UI/API/CLI | Phân biệt flow vs alarm |
| Broker memory used / threshold | Node metrics + diagnostics | Memory alarm |
| Disk free bytes / disk limit | Node metrics + CSI/node | Disk alarm / storage shortage |
| Queue Ready/Unacked & consumer ACK | Queue detailed metrics | Downstream drain làm giảm disk/memory không |
| Quorum leader/members, Raft health | Queue CLI/Prometheus | Replication bottleneck |
| JVM pending futures/heap | Application | Async producer memory leak |
| Outbox oldest age | Application DB | Business publish backlog có thực sự hồi phục |

Một **broker node metric** có thể được xuất trên nhiều targets hoặc cluster-wide chỉ một lần; luôn phân biệt **node-local** và **cluster-global**, tránh cộng một counter cluster-wide từ ba node thành ba lần. Đối với publisher confirm histogram, tốt nhất là instrument ở app vì chỉ app biết tương quan `publish_time → confirm_time` theo eventId.

## 13. Java Client: ghi nhận `connection.blocked` và `connection.unblocked`

RabbitMQ Java Client hỗ trợ `BlockedListener`. Trong AMQP 0-9-1, đây là **connection-level notification** cho resource alarm: lý do có thể liên quan memory/disk. Nó giúp đo tổng thời gian publish bị chặn, nhưng **không bắt được tất cả transient `flow` states**.

```java
package example.rabbitpublisher;

import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

public final class BlockedConnectionExample {
    public static Connection connect() throws Exception {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost(System.getenv().getOrDefault(
                "RABBITMQ_HOST", "127.0.0.1"));
        f.setPort(Integer.parseInt(System.getenv().getOrDefault(
                "RABBITMQ_PORT", "5673")));
        f.setUsername(System.getenv("RABBITMQ_USERNAME"));
        f.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        f.setAutomaticRecoveryEnabled(true);

        Connection connection =
                f.newConnection("publisher-with-blocked-listener");
        AtomicLong blockedAtNs = new AtomicLong(-1L);
        connection.addBlockedListener(new BlockedListener() {
            @Override
            public void handleBlocked(String reason) throws IOException {
                blockedAtNs.compareAndSet(-1L, System.nanoTime());
                System.err.println(
                        "RabbitMQ resource BLOCKED: " + reason
                        + " at " + Instant.now());
            }

            @Override
            public void handleUnblocked() throws IOException {
                long firstNs = blockedAtNs.getAndSet(-1L);
                if (firstNs >= 0) {
                    double seconds =
                        (System.nanoTime() - firstNs) / 1_000_000_000.0;
                    System.err.printf(
                            "RabbitMQ UNBLOCKED after %.2fs%n", seconds);
                }
            }
        });
        return connection;
    }
}
```

**Giới hạn:** Nếu connection mất/được recover trong khi đang blocked, listener có thể không nhìn thấy một chu kỳ blocked→unblocked hoàn chỉnh như bình thường. App phải đặt giới hạn cho outstanding confirms, quan sát socket/reconnect và reset timeout/metrics theo connection generation. Đừng lưu một `blockedAtNs` vĩnh viễn rồi dùng nó làm bằng chứng broker vẫn blocked sau failover.

**Bảo mật:** Không log URL AMQP kèm password hay raw message body. `reason` có thể chứa thông tin hạ tầng; trong production chỉ đưa vào hệ thống logging có quyền truy cập phù hợp.

## 14. Java Client: benchmark confirms từng message và theo batch

Đo hai chế độ **trên cùng workload** để cô lập lỗi do stop-and-wait. Code dưới tạo exchange/queue durable cho **lab một node**, gửi persistent messages có messageId, `mandatory=true` và đợi confirms:

```java
package example.rabbitpublisher;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConfirmModesLab {
    static final String EXCHANGE = "lab.publisher.events";
    static final String ROUTING = "orders.demo";
    static final String QUEUE = "lab.publisher.q";

    static ConnectionFactory factory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("127.0.0.1");
        f.setPort(5673);
        f.setVirtualHost("/");
        f.setUsername(System.getenv("RABBITMQ_USERNAME"));
        f.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        return f;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
            !(args[0].equals("single") || args[0].equals("batch"))) {
            throw new IllegalArgumentException(
                    "Usage: ConfirmModesLab single|batch");
        }
        final String mode = args[0];
        final int count = 200;  // bounded lab workload
        final int batchSize = mode.equals("single") ? 1 : 50;
        AtomicInteger returned = new AtomicInteger();

        try (Connection connection =
                    factory().newConnection("confirm-modes-lab");
             Channel ch = connection.createChannel()) {
            connection.addBlockedListener(new BlockedListener() {
                @Override
                public void handleBlocked(String reason) {
                    System.err.println("RESOURCE BLOCKED: " + reason);
                }
                @Override
                public void handleUnblocked() {
                    System.err.println("RESOURCE UNBLOCKED");
                }
            });
            ch.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            ch.queueDeclare(QUEUE, true, false, false, null);
            ch.queueBind(QUEUE, EXCHANGE, ROUTING);
            ch.confirmSelect();
            ch.addReturnListener(ret -> returned.incrementAndGet());
            long started = System.nanoTime();
            int outstandingThisBatch = 0;

            try {
                for (int i = 0; i < count; i++) {
                    String id = "BENCH-" + mode + "-" + i;
                    byte[] payload = (
                            id + ";synthetic-order-event")
                            .getBytes(StandardCharsets.UTF_8);
                    AMQP.BasicProperties props =
                            new AMQP.BasicProperties.Builder()
                                    .messageId(id)
                                    .contentType("text/plain")
                                    .deliveryMode(2)
                                    .build();
                    ch.basicPublish(
                            EXCHANGE, ROUTING, true, props, payload);
                    outstandingThisBatch++;
                    if (outstandingThisBatch >= batchSize) {
                        ch.waitForConfirmsOrDie(15_000);
                        outstandingThisBatch = 0;
                    }
                }
                if (outstandingThisBatch > 0) {
                    ch.waitForConfirmsOrDie(15_000);
                }
            } catch (Exception failure) {
                System.err.println(
                        "Publish/confirm outcome UNKNOWN for some messages: "
                        + failure.getClass().getSimpleName());
                throw failure;
            }

            double seconds =
                    (System.nanoTime() - started) / 1_000_000_000.0;
            System.out.printf(
                    "mode=%s total=%d returned=%d elapsed=%.3fs"
                    + " batchSize=%d rate=%.1f/s%n",
                    mode, count, returned.get(), seconds,
                    batchSize, count / seconds);
            if (returned.get() != 0) {
                throw new IllegalStateException(
                        "Unroutable publish(s) detected!");
            }
        }
    }
}
```

### Tính đúng của benchmark Java

- `single`: sau **mỗi message** chờ publisher confirm, dễ thấy stop-and-wait.
- `batch`: gửi 50 messages rồi đợi confirms; với remote broker thường tăng thông lượng đáng kể. **Không hard-code “nhanh hơn 20 lần”** vì network/queue/disk/quorum khác nhau.
- `deliveryMode(2)` và durable queue giúp so giống persistent workload; **single-node classic queue không chứng minh HA**.
- `mandatory=true` + `ReturnListener` kiểm tra NO_ROUTE, nhưng console success chỉ báo **broker publisher acceptance** trong phạm vi lab, không báo consumer business completion.
- Nếu `waitForConfirmsOrDie` timeout, một số publishes đã được broker nhận và một số chưa; code lab không có outbox để retry/reconcile. **Không dùng class này làm production publisher**.
- Vì code đang xử lý callback return với một `AtomicInteger`, ứng dụng thực cần correlate **messageId/eventId** để biết message nào bị return; không chỉ báo tổng.
- Không dùng chung `Channel` này đồng thời từ nhiều publisher threads. Java Client channels không phải context publishing đa luồng an toàn nếu không có cơ chế đảm bảo serialisation.

### Vì sao không dùng `tx.select/tx.commit` thay confirms?

AMQP transactions có chi phí rất lớn so với publisher confirms; RabbitMQ chính thức hướng dẫn dùng confirms cho reliable publishing. Không bật transaction chỉ để làm "confirm synchronous", đặc biệt trong hot path. Nếu ứng dụng có DB transaction, dùng **transactional outbox** để nối DB và broker một cách đáng tin, không coi AMQP transaction là giao dịch phân tán cùng database.

## 15. Spring Boot/Spring AMQP: correlated confirms và returns

Spring AMQP `RabbitTemplate` có correlated confirms, future và callbacks. Cấu hình minh họa:

```yaml
spring:
  application:
    name: order-outbox-relay
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

Khi cấu hình `publisher-confirm-type: correlated`, Spring `CachingConnectionFactory` và `RabbitTemplate` hỗ trợ `CorrelationData.getFuture()` cho từng publish. Bật `publisher-returns` **và** `mandatory` để nhận thông báo NO_ROUTE. Khi dùng `CorrelationData`, Spring bảo đảm `return` (nếu có) được thiết lập trước khi future confirm completion được xử lý, theo tài liệu reference.

### Mẫu gửi không chặn thread gọi bằng future

```java
package example.rabbitpublisher;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public final class CorrelatedEventPublisher {
    private final RabbitTemplate rabbit;
    private final OutboxService outbox;

    public CorrelatedEventPublisher(
            RabbitTemplate rabbit, OutboxService outbox) {
        this.rabbit = rabbit;
        this.outbox = outbox;
    }

    public void sendOne(String eventId, String payload) {
        // Outbox row PHẢI đã được commit trước khi gọi.
        CorrelationData cd = new CorrelationData(eventId);
        rabbit.convertAndSend(
                "orders.events", "orders.created", payload,
                msg -> {
                    msg.getMessageProperties().setMessageId(eventId);
                    msg.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return msg;
                },
                cd);

        cd.getFuture()
          .orTimeout(10, TimeUnit.SECONDS)
          .whenComplete((confirm, error) -> {
              // Callback CHỈ ghi nhận durable state async,
              // không publish/retry ngay trong callback.
              if (error != null || confirm == null) {
                  outbox.markOutcomeUnknown(eventId);
                  return;
              }
              if (!confirm.isAck()) {
                  outbox.markPendingRetry(eventId, confirm.getReason());
                  return;
              }
              if (cd.getReturn() != null) {
                  outbox.markUnroutable(eventId);
                  return;
              }
              outbox.markBrokerAccepted(eventId);
          });
    }
}
```

Ở đây `OutboxService` là **interface nghiệp vụ cần tự triển khai** với DB persistence, optimistic locking/idempotent updates và retry policy. Mẫu trình bày **luồng tương quan**, chưa phải production-ready transaction/lease design: ứng dụng phải giới hạn futures/in-flight, xử lý lỗi synchronous `convertAndSend` (ví dụ I/O exception), thực hiện retry từ một worker riêng và bảo đảm callback DB access có thread pool riêng phù hợp.

**Một lưu ý quan trọng:** `CompletableFuture.orTimeout(...)` có thể hoàn thành future bằng exception **trước khi broker confirm ACK đến**, làm kết quả thành UNKNOWN. Không mark `FAILED PERMANENT` hay xóa outbox record chỉ do timeout. Nếu callback muộn và DB state đã là UNKNOWN, outbox reconciliation vẫn có thể cần retry dùng **cùng eventId**.

### Lựa chọn khác: RabbitTemplate ConfirmCallback/ReturnsCallback

```java
rabbitTemplate.setConfirmCallback((correlationData, ack, cause) -> {
    // Ack/Nack publisher, không phải consumer ACK.
    // Đừng log raw payload/PII.
});

rabbitTemplate.setReturnsCallback(returned -> {
    // NO_ROUTE: kiểm tra exchange, routing key, bindings, vhost.
});
```

Chỉ cấu hình **một callback kiểu ConfirmCallback và một ReturnsCallback trên mỗi RabbitTemplate** theo API; hoặc dùng futures cho từng CorrelationData khi muốn correlation dễ hơn. Nếu logic callback thực hiện blocking DB operations, bố trí executor và đo callback latency; không để callback trở thành điểm nghẽn của cơ chế confirms.

### Channel cache và publisher connection separation

Spring `CachingConnectionFactory` quản lý channels. Nếu channel cache rất nhỏ và app tạo/đóng channels liên tục, bạn có thể thấy **channel churn**, CPU/handshake overhead và thời gian confirms tăng. Đo số channels open/close, confirm pending và callback throughput trước khi tăng cache. Với ứng dụng vừa publish vừa consume, cân nhắc publisher connection riêng để resource alarm/flow control không làm ảnh hưởng consumer ACK path.

## 16. Lab Docker: tách ba nguồn làm publisher chậm

Lab dùng **một broker RabbitMQ disposable**, queue dữ liệu giả và một máy có Docker. Trên môi trường này ta được phép cố tình kích hoạt **memory/disk resource alarms bằng thay threshold runtime**, nhưng **không tạo disk pressure thật, không can thiệp PV production và không xóa messages thật**.

### Kiến trúc lab

```mermaid
flowchart LR
  JAVA["Java ConfirmModesLab\nsingle / batch"] --> CON["AMQP 127.0.0.1:5673\nblocked/unblocked listener"]
  CON --> X["lab.publisher.events\nDIRECT"]
  X --> Q["lab.publisher.q\nclassic durable demo"]
  CLI["rabbitmqctl\nlab-only watermark changes"] --> BROKER["RabbitMQ 4.x disposable\nmanagement + Prometheus"]
  BROKER --> CON
  BROKER --> X
```

**Không suy số performance của classic một-node ra quorum cluster ba node**. Lab này giúp đọc *hành vi* xác nhận/blocking, không định lượng HA/consensus hoặc kiểm thử recovery production.

### 16.1. Chạy RabbitMQ local

Trên POSIX shell (Linux/macOS hoặc WSL/Git Bash); trên Windows PowerShell thay dòng nối `\\` bằng backtick PowerShell hoặc chạy một dòng:

```bash
docker run --rm -d \
  --name rabbitmq-publisher-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -p 127.0.0.1:15693:15692 \
  -e RABBITMQ_DEFAULT_USER=publisher_lab \
  -e RABBITMQ_DEFAULT_PASS=local_demo_only \
  rabbitmq:4-management

docker exec rabbitmq-publisher-lab \
  rabbitmq-plugins enable rabbitmq_prometheus

docker exec rabbitmq-publisher-lab rabbitmq-diagnostics status
docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
```

Các ports bind ở **loopback**. Username/password chỉ dùng cho broker **lab**; không dùng trong shared network, không commit vào Git. Image tag được dùng cho tiện học; production cần exact tested RabbitMQ patch/digest, TLS, KMS/Secrets, PV và backup. Container có `--rm` và **không** mount volume: dữ liệu sẽ mất khi dừng.

### 16.2. Java dependency và môi trường

Dự án Java 17+ có thể dùng Maven dependency:

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <!-- Dùng version theo BOM của build, không copy một bản tùy tiện. -->
</dependency>
```

Đặt code `ConfirmModesLab.java` ở mục 14 trong package tương ứng, cấu hình environment:

```bash
export RABBITMQ_USERNAME=publisher_lab
export RABBITMQ_PASSWORD=local_demo_only
```

Chạy class từ IDE với program argument `single` hoặc `batch`. Nếu chạy bằng Maven exec plugin hay Gradle, command phụ thuộc project build; người học cần bảo đảm classpath chứa `amqp-client`. Bài không tạo một dự án Maven hoàn chỉnh hoặc thay module build hiện tại.

### 16.3. Kiểm tra topology

Code `ConfirmModesLab` khai báo exchange direct durable và queue classic durable rồi bind `orders.demo`. Sau khi chạy ít nhất một mode, kiểm tra:

```bash
docker exec rabbitmq-publisher-lab rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

docker exec rabbitmq-publisher-lab rabbitmqctl list_channels \
  name confirm messages_unconfirmed

curl --fail \
  'http://127.0.0.1:15693/metrics/detailed?family=exchange_metrics'
```

Nếu không có consumer, Ready tăng và **không giảm**. Đây là hệ quả dự kiến của lab vì không có consumer nghiệp vụ. Publisher confirm ACK vẫn có thể thành công: **consumer absence không phải lý do broker không thể confirm một publish đã được durable queue chấp nhận**.

## 17. Lab A — So tốc độ confirm từng message và batch

**Mục đích:** Loại trừ giả thuyết “publisher chậm vì broker disk alarm” khi thực tế client đang đợi confirm đồng bộ cho **từng message**.

1. Xác nhận `rabbitmq-diagnostics alarms` không có alarm.
2. Chạy `ConfirmModesLab single` (200 synthetic messages).
3. Ghi thời gian và messages/s; đo confirm waits trong ứng dụng.
4. Chạy `ConfirmModesLab batch` (cùng 200 synthetic messages, batch size 50).
5. Đọc `list_channels messages_unconfirmed` trong lúc chương trình chạy, và per-exchange confirmed rates.
6. So sánh những lần chạy sau warm-up với cùng disk/CPU/network, lặp ít nhất vài lần.

| Quan sát minh họa | `single` | `batch` |
|---|---|---|
| Số publishes | 200 | 200 |
| Số lần wait-for-confirms tối đa | 200 | 4 |
| Persistent messages | Có | Có |
| Confirms enabled | Có | Có |
| Giả thuyết | Mỗi message chờ RTT/fsync riêng | Batching giảm waiting overhead |

**Bảng trên mô tả thuật toán, không đưa ra con số performance giả thành kết quả thật.** Trên mạng local, hai cách có thể không chênh quá lớn nếu broker rất nhanh; trên mạng RTT cao, sự khác biệt có thể rõ hơn. Nếu batch vẫn chậm, phải đọc **disk I/O, quorum, flow/alarms, connection/channel và app bottleneck**.

**Kiểm tra tính đúng:** Queue Ready lúc kết thúc có thể đạt khoảng 400 messages nếu chạy hai modes và không có consumers; đó là kết quả dự kiến. Không dùng `purge` để "sửa" backlog production; lab sẽ xóa toàn bộ broker disposable khi dừng container.

## 18. Lab B — Kích hoạt memory alarm không làm đầy RAM thật

RabbitMQ docs mô tả cách đặt memory high watermark = `0` để **chặn publishers ngay**. Chỉ dùng với **broker lab disposable** đã xác nhận bằng tên container, **không** làm trên production hoặc broker chia sẻ người dùng khác.

### 18.1. Trigger

```bash
# CHỈ trên rabbitmq-publisher-lab.
docker exec rabbitmq-publisher-lab \
  rabbitmqctl set_vm_memory_high_watermark 0

# Xem alarm xuất hiện:
docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
docker exec rabbitmq-publisher-lab rabbitmqctl list_connections \
  name state channels send_pend
```

### 18.2. Observe

- Chạy `ConfirmModesLab batch` trong **một terminal khác**. Nó có thể chậm, ghi `RESOURCE BLOCKED: ...` từ `BlockedListener` hoặc dừng với wait-for-confirm timeout.
- Management UI Connections có thể chuyển sang `blocked` hoặc `blocking`, tùy connection đã thực sự publish chưa.
- Xem `rabbitmq-diagnostics alarms` để biết đây là **memory alarm**, thay vì chỉ suy từ `confirm timeout`.
- Không kỳ vọng publisher confirm ACK mới trong thời gian broker đang chặn publish; các publishes trước đó có thể đã accepted.

### 18.3. Restore bắt buộc

```bash
# Khôi phục ngưỡng tương đối mặc định trên lab.
docker exec rabbitmq-publisher-lab \
  rabbitmqctl set_vm_memory_high_watermark 0.6

docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
docker exec rabbitmq-publisher-lab rabbitmqctl list_connections \
  name state channels
```

Nếu ngưỡng thật của container đã được cấu hình khác 0.6, phải **khôi phục đúng giá trị trước khi test** thay vì copy 0.6. Lab này có image mặc định. Sau khi alarm clear, các connections mới có thể publish; vẫn phải reconnect/retry **UNKNOWN** có kiểm soát với eventId/outbox. Chạy lại `batch` để thấy broker có khả năng xác nhận trở lại.

**Điểm học:** Confirm timeout có thể là *hậu quả của alarm*, không phải vấn đề thuật toán batching. **Tắt publisher confirms không xử lý được broker memory pressure**.

## 19. Lab C — Kích hoạt disk alarm bằng watermark nhân tạo

Không cần làm đầy disk thật (rủi ro cho Docker host). Thay vào đó, trong **broker lab disposable**, đặt `disk_free_limit` cao hơn lượng disk trống để broker báo alarm.

### 19.1. Trigger

```bash
# CHỈ trên broker disposable. Không thực hiện ở prod.
# Ngưỡng 100TB cao hơn disk trống của phần lớn lab hosts.
docker exec rabbitmq-publisher-lab \
  rabbitmqctl set_disk_free_limit 100TB

docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
docker exec rabbitmq-publisher-lab rabbitmqctl list_connections \
  name state channels
```

Nếu host lab có hơn 100TB free (hiếm), chọn ngưỡng cao hơn **chỉ sau khi xác minh lượng free**; không làm đầy disk để trigger. Quan sát cách publishers bị blocked khi ***free space < configured limit***, không phải vì filesystem đã thực sự cạn.

### 19.2. Observe

- Chạy `ConfirmModesLab batch`, quan sát blocked callback/timeout giống memory alarm.
- Compare `rabbitmq-diagnostics alarms`: **disk alarm** khác memory alarm, dù triệu chứng ở publisher khá giống.
- Kiểm tra Management UI node disk free và configured disk limit; log thời điểm alarm starts/clears.
- Không suy broker data corruption từ việc alarm được kích hoạt bởi threshold giả trong lab.

### 19.3. Restore bắt buộc

```bash
# Default cho image demo/dev RabbitMQ là 50MB.
# Trong môi trường thật phải restore đúng ngưỡng cấu hình trước incident.
docker exec rabbitmq-publisher-lab \
  rabbitmqctl set_disk_free_limit 50MB

docker exec rabbitmq-publisher-lab rabbitmq-diagnostics alarms
```

**Tuyệt đối không dùng “giảm disk watermark xuống 50MB” như production remediation**. Đây chỉ là khôi phục trạng thái **lab dev image**; production watermark phải có đủ headroom và thường tối thiểu xấp xỉ memory high watermark theo RabbitMQ production checklist.

### 19.4. Dọn môi trường lab

```bash
# Chỉ dừng container disposable do bài tạo, không chạm Docker khác.
docker stop rabbitmq-publisher-lab
```

Vì chạy `--rm` và không gắn volume nên queue/messages **giả** của lab bị xóa. Trước khi chạy bất kỳ lệnh nào có khả năng thay đổi alarm thresholds, xác nhận **Docker context** và đúng container name; không sao chép lệnh `set_vm_memory_high_watermark 0` hoặc `set_disk_free_limit 100TB` vào môi trường dùng chung.

## 20. Khi không có alarm nhưng publisher confirms vẫn chậm

Đây là nhánh rất quan trọng: **alarm=none không chứng minh broker khỏe hoặc confirms phải đến nhanh**.

| Nút thắt | Tín hiệu | Kiểm tra/giải pháp |
|---|---|---|
| **Stop-and-wait publisher** | Confirm latency bình thường nhưng confirmed/s thấp | Thử batch/async bounded window |
| **Disk fsync latency** | No alarm, disk p99 cao, persistent confirm p99 cao | Storage IOPS/throughput, disk utilization, PV/CSI latency |
| **Quorum replication** | One queue leader/follower slow, Raft leader changes | `quorum_status`, network RTT, member placement |
| **Hot single queue** | Adding more publisher channels không tăng throughput | Test workload sharding/nhiều queues phù hợp |
| **Fanout tới nhiều queues** | Một publish cần các queues đích cùng accept | Audit exchange bindings/queue types, giảm fanout không cần |
| **Network latency/loss** | RTT/retransmission/TLS handshake tăng | NIC, proxy/LB, client↔broker region locality |
| **Channel churn/shared channel** | Channel close/Open liên tục, protocol exceptions | Sửa concurrency/channel cache, không publish đồng thời trên một channel |
| **Application DB outbox bottleneck** | confirmed/s broker cao nhưng outbox drain thấp | DB select/lock/transaction, scheduler thread |
| **CPU cgroup throttling** | Publisher/consumer app JVM CPU throttled | App CPU metrics, worker thread stack |
| **Unroutable routing** | `basic.return NO_ROUTE` tăng dù publisher ACK | Sửa exchange/binding/routing/vhost, mandatory returns |
| **Connections in `flow`** | Broker đang điều tốc, không memory/disk alarm | Rate control, queue capacity/disk/network |

### Fanout có thể làm một confirm chậm nhất theo queue đích

Một event được exchange fanout tới **ba** queues thì RabbitMQ cần chấp nhận publish tại **những queues được route**. Nếu một queue có leader/quorum/disk rất chậm, publisher có thể nhận confirm trễ, dù hai queue kia xử lý nhanh. Kiểm tra **exchange bindings và từng queue type/leader/member**, không chỉ queue lớn nhất.

### Queue classic vs quorum vs stream

So sánh broker confirm latency phải giữ cùng guarantees. Một benchmark `nonpersistent + auto-delete classic queue` thường nhanh hơn `persistent quorum queue 3 members + publisher confirms`, nhưng **đó không phải cùng độ bền**. RabbitMQ Streams/Super Streams dùng retention/offset/append-only semantics khác, có thể phù hợp high-throughput log, nhưng không phải thay thế trực tiếp từng work queue nếu ứng dụng cần consumer ACK/retry/DLQ kiểu AMQP.

### Disk saturation và capacity

Một broker có thể còn 100Gi free disk nhưng fsync p99=200ms do IOPS đã bão hòa. Tăng disk watermark không giúp gì; cần tối ưu storage/per-queue workload, giảm write amplification, phân tán quorum leaders hoặc nâng disk class. Nếu quorum queue member count thay đổi, điều đó ảnh hưởng HA/Raft; **không giảm replication tùy tiện để “sửa” confirm latency**.

## 21. Timeout/connection loss = UNKNOWN; transactional outbox mới là điểm tựa

Khi broker đang `blocked` hoặc publisher nhận `waitForConfirmsOrDie timeout`, client **không biết chắc** message đã tới queue hay chưa. Một cách retry sai có thể khiến hệ thống mất dữ liệu hoặc xử lý đơn hàng hai lần:

```mermaid
sequenceDiagram
  participant DB as Outbox DB
  participant P as Publisher
  participant R as RabbitMQ
  participant C as Consumer
  DB->>P: E-42 PENDING
  P->>R: basic.publish E-42
  R->>R: Persist / quorum accepts E-42
  Note over P,R: Network lost before confirm ACK reaches publisher
  P->>DB: E-42 remains UNKNOWN/PENDING
  P->>R: Retry SAME eventId E-42 after recovery
  R->>C: Deliver E-42 (possibly twice)
  C->>C: UNIQUE(eventId) inbox + transaction
  C-->>R: ACK after successful or duplicate-safe commit
```

### Định nghĩa outbox/inbox ngắn gọn

- **Transactional outbox:** Lưu business change và pending event cùng một DB transaction trong service tạo event. Publisher relay chỉ đánh dấu hoàn thành sau khi có **broker confirm ACK** và bảo đảm route thành công.
- **Consumer inbox:** Ghi `eventId` đã xử lý bằng unique constraint **trong cùng transaction** với business side effect. Khi redelivery do retry/outcome UNKNOWN, bỏ qua side effect trùng nhưng ACK đúng message.
- **Idempotent external API:** Nếu consumer gọi payment provider, cần payment idempotency key/fencing/transaction strategy tương ứng; inbox DB đơn lẻ không tự đảo ngược một HTTP call đã gửi trước commit.

### SQL lược đồ tham khảo

```sql
-- PostgreSQL, minh họa ý tưởng; tùy schema và transaction model.
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    payload JSONB NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('PENDING', 'IN_FLIGHT', 'UNKNOWN', 'ACCEPTED')
    ),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_attempt_at TIMESTAMPTZ,
    broker_accepted_at TIMESTAMPTZ
);

CREATE TABLE inbox_event (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Trong publisher relay, `IN_FLIGHT` không phải “đã gửi thành công”; ứng dụng phải có lease/timeout để đưa records có state kẹt về `UNKNOWN` sau crash, tránh outbox pending vĩnh viễn. Chỉ `ACCEPTED` khi match confirm ACK đúng event/channel generation, không có mandatory return. Khi NACK/Return, đưa về state retry/quarantine theo nguyên nhân; khi timeout, **giữ khả năng replay có dedup**.

### Vì sao broker confirm ACK không bằng exactly-once?

Broker có thể ACK publish, rồi consumer xử lý side effect; publisher bị mất ACK nên retry một event đã có. Quorum queue bảo vệ queue data theo majority, **không tự xử lý trùng business operation**. Exactly-once end-to-end cần ranh giới idempotency/transaction ở business layer; đừng quảng cáo “enable publisher confirms là không có duplicates”.

### Không retry một batch vô hạn sau alarm

Một retry loop:

```text
while (confirmTimeout) {
  resendEveryPendingMessageImmediately();
}
```

không có delay sẽ nhân lần publish, làm pending memory tăng và khiến alarm kéo dài. Thay thế:

1. Giảm concurrency/outbox batch size tạm thời.
2. Exponential backoff có jitter và max retry rate.
3. Kiểm tra `connection.blocked`/resource alarms; khi broker chưa phục hồi, giữ durable outbox rows.
4. Reconnect theo controlled policy, không mở 10.000 connections sau unblock.
5. Retry với **cùng stable eventId/idempotency key**.
6. Theo dõi pending age và đối soát những events đã accepted trước đó.

## 22. Chọn đúng “biện pháp cứu” khi disk alarm

Disk alarm là một **guardrail chống disk full**, không phải một cấu hình gây lỗi ngẫu nhiên. Quy trình ưu tiên:

| Thứ tự | Hành động | Điều kiện/kiểm chứng |
|---|---|---|
| 1 | Kiểm tra alarm thực sự ở **node nào** | `rabbitmq-diagnostics alarms` từng node, logs/metrics |
| 2 | Xác định filesystem chứa RabbitMQ data | PV/volume, `rabbitmq-diagnostics status` database dir |
| 3 | Đo disk free bytes, IOPS, latency, queue bytes | OS/CSI/cloud metrics; đừng nhìn inode/space một phía |
| 4 | Giảm/đóng băng producer ingress có kiểm soát | Outbox giữ dữ liệu, không tắt confirm |
| 5 | Đảm bảo consumers đang drain và queues có majority | Ready/Unacked, ACK success/s, quorum |
| 6 | Tăng **dung lượng thật** nếu cần | CSI expansion/storage plan, filesystem support |
| 7 | Điều chỉnh retention/TTL theo chính sách | Chỉ khi business đã phê duyệt discard/expire |
| 8 | Giải phóng **log/core dump/temp** an toàn nếu xác minh có thể xóa | Không đụng RabbitMQ database/message files |
| 9 | Kiểm tra alarm cleared + publisher ACK resumes | Time series, blocked→unblocked, outbox age |
| 10 | Capacity plan và change record | Mức disk watermark/sizing cho peak+DR |

**Đừng xóa thủ công** `/var/lib/rabbitmq/mnesia`, quorum Raft logs, stream segment files hoặc PV/PVC để giải phóng disk. RabbitMQ quản lý file format/replicas; xóa nhầm có thể khiến queue data không thể phục hồi hoặc cluster mất majority.

### Khi disk alarm kéo dài dù queue đã có consumers

Có thể vì:

- Consumer không ACK, backlog thật chưa giảm.
- Messages đang được dead-letter/replicated, việc reclaim disk cần thời gian hoặc bị giữ bởi retention/segments.
- Một queue DLQ/stream có retention lớn vẫn giữ data.
- Quorum members/leader đang unavailable, không drain bình thường.
- Logs/other process chiếm filesystem ngoài RabbitMQ.
- PV đang sử dụng disk class có burst capacity thấp, fsync trễ.

Giảm publisher ingress chỉ ngừng tốc độ tăng; **không tự giải phóng disk đã bị chiếm**. Cần xác định **data retention/consumer success/reclaim** theo queue type.

## 23. Chọn đúng “biện pháp cứu” khi memory alarm

| Tín hiệu | Ý nghĩa có thể | Hành động |
|---|---|---|
| Queue bytes/Ready tăng đột ngột | Burst ingest vượt drain | Rate limit producers, kiểm tra consumers |
| Connections/channels tăng nhanh | Connection leak/pool cấu hình sai | Close idle connections có kế hoạch, reuse channels |
| RabbitMQ memory_breakdown binary cao | Nhiều large payloads trong buffers | Giảm payload sizes, bounded send rate |
| Erlang processes/ETS lớn | Nhiều queue/stream replica/plugin state | Sizing, topology review, plugin metrics |
| Memory alarm dù Pod RSS thấp bất thường | Memory accounting/cgroup/capacity mismatch | Kiểm tra actual memory watermark, cgroup, diagnostics |
| Pod OOMKilled nhưng không có alarm | Hard cgroup limit vượt trước/khác watermark | Điều chỉnh memory limit/watermark có headroom |
| App heap OOM, broker alarms none | Unbounded pending confirms/futures | Bounded in-flight, DB outbox, GC profiling |

### Lưu ý đối với Kubernetes

Giả sử Pod memory limit 4Gi và RabbitMQ watermark đặt 3.9Gi. Broker có thể bị **OOMKilled** trước khi backpressure ổn định vì usage ngoài con số accounting hoặc biến động ngắn. Chọn `vm_memory_high_watermark.absolute` có khoảng trống có kiểm chứng; đo Erlang memory, Pod RSS/cgroup memory, host headroom và CPU GC.

**Không tăng watermark để vượt cgroup limit.** Dùng memory node/Pod sizing và workload admission control hợp lý. Với một node cluster ba-node bị OOM liên tục, queue leaders có thể chuyển qua lại; nếu mất hai members, quorum unavailable. Phải khôi phục cluster majority trước khi tune publisher concurrency.

### Publishers và consumers chung một connection

Nếu app RabbitMQ worker vừa consume vừa publish replies/derived events trên **cùng TCP connection**, resource alarm có thể gây delay các hoạt động không liên quan đến publish do backpressure/network. Nên dùng **tách connection factories/physical connections** trong phạm vi kiến trúc cho phép, và không tạo quá nhiều connections/channels làm tăng broker memory. Với Spring, hãy kiểm tra chính sách caching/publisher connection factory và actual connection metrics thay vì tự tin rằng hai RabbitTemplate mặc nhiên là hai TCP connections riêng biệt.

## 24. Cấu hình threshold: bảo vệ data, không chạy theo “alarm bằng 0”

Một cấu hình minh họa cho RabbitMQ node production:

```ini
# Ví dụ cần sizing theo cgroup, payload, quorum replica cost, retention.
vm_memory_high_watermark.absolute = 2Gi
disk_free_limit.absolute = 4Gi
```

Nếu Pod/container limit chỉ có 2Gi, config `2Gi high watermark` rõ ràng **không có headroom**. Nếu disk của host chỉ có 3Gi trống, `disk_free_limit=4Gi` sẽ gây alarm ngay cho tới khi tăng storage/điều chỉnh ngưỡng theo capacity đúng. Đây là lý do **không copy default/số ví dụ** vào cluster mà không khảo sát.

### Phân biệt runtime và persistent config

| Cách thay | Ảnh hưởng | Vận hành |
|---|---|---|
| `rabbitmqctl set_vm_memory_high_watermark ...` | Thay runtime memory threshold | Có thể mất khi node restart, cần change record |
| `rabbitmqctl set_disk_free_limit ...` | Thay runtime disk threshold | Cần cập nhật `rabbitmq.conf` nếu giữ lâu dài |
| `rabbitmq.conf` trong VM/container | Cấu hình startup | Cần rollout/restart theo runbook, tránh override drift |
| `RabbitmqCluster.spec.rabbitmq.additionalConfig` | Operator-managed broker config | Verify CRD/operator version/rolling safety |

**Nếu đổi threshold lúc cluster đang alarm, chỉ nên tăng/giảm sau khi biết rõ điều đó có làm tăng nguy cơ disk full hoặc OOM không.** Một threshold bảo thủ có thể block publish dù disk vẫn còn không ít; đó là **có chủ đích** để chừa ngân sách phục hồi, không phải lý do tự ý vô hiệu hóa.

### Tính ngân sách disk và memory sơ bộ

Giả sử 3 quorum members, 5 triệu messages, body 1KiB, write/metadata overhead factor 1.6:

\[
D_{\mathrm{aggregate}} \approx
5{,}000{,}000 \times 1024 \times 1.6 \times 3
\approx 22.9\,\text{GiB}
\]

Đây là ước lượng **dữ liệu aggregate toàn cluster cho một workload**, không phải số PVC nên cấu hình; cần cộng message store metadata/WAL/retention, per-node skew, rebalance/headroom, disk free watermark, OS/filesystem overhead, log/backup và peak burst. Quorum replication và Khepri/stream storage có những chi phí khác nhau; **benchmark với cùng queue type/replica count như production**.

Một broker chịu bursts 10MiB/s trong 15 phút có thể phát sinh thêm ~9GiB raw ingress nếu consumers không drain, chưa tính replication/overhead. Dù disk alarm chưa xuất hiện ở phút đầu, producer rate limit và backlog alerts phải được kích hoạt trước khi cạn headroom.

## 25. SLO, alerts và tiêu chí biết publisher đã phục hồi

Một dashboard chỉ có `publish/s` không phân biệt hai hệ thống:

- Hệ thống A: attempted=10.000/s nhưng only 1.000/s confirmed, 9.000/s đang nằm trong JVM pending futures.
- Hệ thống B: attempted=1.000/s, confirmed=1.000/s, p99=100ms, outbox age giảm ổn định.

Hệ thống B có thể **đáng tin hơn** dù số attempted thấp. Nên xây publisher reliability scorecard:

| SLI/SLO | Định nghĩa gợi ý | Cách đo |
|---|---|---|
| Publisher successful accepted rate | Events có ACK **và không mandatory return** /s | App confirm/returns + outbox |
| Confirm latency p95/p99 | Publish→ACK/NACK trên cùng correlation | Timer/histogram ở client |
| Oldest unconfirmed age | Thời gian oldest event chưa settle | Publisher pending map + outbox |
| Outstanding count/bytes | In-flight window hiện tại | App gauge + RabbitMQ channel metric |
| Blocked connection duration | Tổng thời gian blocked bởi resource alarm | BlockedListener/App metrics |
| No-route/return rate | Mandatory returns per exchange/event | RabbitTemplate Returns / RabbitMQ detailed exchange |
| NACK/UNKNOWN rate | Broker negative outcomes + timeouts | Publisher callbacks/futures |
| Outbox oldest pending age | Business event chưa được broker xác nhận đúng | DB query + application metric |
| Broker free disk/headroom | Free bytes - configured limit | Node/CSI disk telemetry |
| Broker memory headroom | Watermark - accounted memory | Diagnostics/Prometheus |
| Consumer unique successes | Business commits/s sau dedup | Inbox/transaction audit |

### Alert patterns

1. **Resource alarm firing**: ưu tiên cao, vì publishers có thể bị blocked trên cả cluster.
2. **Blocked > ngưỡng thời gian** và outbox age tăng: xác nhận impact nghiệp vụ.
3. **Confirmed/s < attempted/s kéo dài** nhưng `unconfirmed` tăng: publish window bão hòa hoặc broker chậm.
4. **Confirm p99 > SLO** trong khi alarms none: điều tra fsync/queue leader/network và client algorithm.
5. **NACK/Return tăng**: kiểm tra resource/routing/permissions/topology, không chỉ capacity.
6. **Disk free approaching watermark**: cảnh báo **trước** khi alarm xảy ra, đủ thời gian tăng capacity.
7. **App pending futures/bytes tăng**: producer memory leak nếu broker confirmations chậm.
8. **Consumer ACK/s giảm và Ready tăng**: backlog có thể làm tăng memory/disk pressure, publisher alarm chỉ là tác động cuối.

**Một số metric names cho alarms/bytes khác nhau theo exporter/RabbitMQ release**. Trước khi viết PromQL cụ thể, kiểm tra series thật từ `/metrics` và docs đúng version. Nếu một time series biến mất do scrape fail thì **missing ≠ alarm cleared**; tạo alert riêng cho `up=0`/no-data.

### Bộ evidence cần ghi trước/sau incident

```text
UTC timestamp / cluster / node / vhost / exchange / queue
RabbitMQ + Erlang versions, queue type and quorum member count
App release + Java Client/Spring AMQP version
Publisher attempts / ACKs / NACKs / returns / UNKNOWN per 5m
Confirm p50/p95/p99 and oldest outstanding age
Outstanding count and bytes (per app and per channel)
Connection states running/flow/blocking/blocked
Node alarms + free disk/watermark + used memory/watermark
IOPS / disk fsync p99 / network RTT / CPU/GC
Queue ingress/Ready/Unacked; consumer successful ACK rate
Outbox pending oldest age; business accepted/processed eventIds
Action taken, approver, rollback condition, verification result
```

Không ghi password, private key, Erlang cookie hoặc raw customer payload vào incident log. Nếu phải lưu message IDs, dùng controlled trace/log storage và retention policy.

## 26. Incident runbook: publisher chậm, confirms timeout

### Giai đoạn 0–5 phút: tránh làm mất dữ liệu

1. Xác định đúng publisher service, broker cluster, vhost, exchange và queue type. Ghi **time of onset**.
2. Kiểm tra `rabbitmq-diagnostics alarms` **trên tất cả nodes liên quan**, list_connections state và blocked listener logs.
3. Kiểm tra app **confirm ACK/NACK/return/UNKNOWN**, oldest pending outbox age và queue ingress/consumer ACK.
4. Tạm **giới hạn tốc độ publish** nếu broker/app đang quá tải; **giữ durable outbox**.
5. Không tắt confirms, không bật `tx.select` thay confirms, không purge queue, không xóa PVC, không nâng memory watermark vô hạn hoặc giảm disk limit nhằm làm alert biến mất.

### Giai đoạn 5–15 phút: phân loại một nhánh chính

| Tình huống | Bằng chứng đủ mạnh | Ưu tiên |
|---|---|---|
| **Confirm stop-and-wait** | Alarms none, queue healthy, app wait từng publish | Bounded batch/async, đo confirm p95/p99 |
| **Disk alarm** | Disk alarm active, free < disk limit, blocked publishers | Giảm ingress, capacity/disk/data retention plan |
| **Memory alarm** | Memory alarm active, mem > watermark | Memory breakdown, giảm burst/buffer, tăng RAM có kiểm soát |
| **Transient flow** | Connection state `flow`, không memory/disk alarms | Tìm queue/disk/network bottleneck, rate shaping |
| **Quorum/disk fsync slow** | Confirm latency cao, leader/IO p99 cao, alarms none | Kiểm tra replica members, storage, leader placement |
| **Routing/channel error** | Mandatory Return hoặc channel exception | Sửa bindings/permissions/exchange/routing |
| **Application bottleneck** | Broker confirmed/s ổn, outbox relay/DB/thread thấp | Fix app DB/thread/channel cache |

### Giai đoạn 15–30 phút: thay đổi ít nhất có thể

- Nếu **alarm**: giữ publishers chậm có kiểm soát, tăng capacity hoặc cho consumers drain; không chữa bằng đổi confirm API.
- Nếu **stop-and-wait**: canary batch 50–200 trên workload giả/nhóm publisher nhỏ, giữ durability + mandatory returns + same business event ID.
- Nếu **disk fsync**: giảm write rate, kiểm tra storage bottleneck; cân nhắc nâng IOPS/volume theo kế hoạch.
- Nếu **quorum members** đang thiếu: khôi phục majority trước khi tiếp tục tăng traffic; không giảm Raft replicas cho nhanh.
- Nếu **unconfirmed window** đã đầy: ngừng lấy thêm outbox records, không tạo thêm hàng triệu futures.
- Nếu **routing errors**: sửa topology và permissions, không coi publisher ACK là successful delivery.

Sau mỗi thay đổi, so **ACKed-but-routable/s**, p99, inflight, memory/disk headroom, consumer success/s và outbox age trong cùng traffic window. Rollback nếu xác suất UNKNOWN/Return tăng hoặc business SLO xấu đi.

### Giai đoạn phục hồi: xác minh không có thất thoát/nhân đôi

```text
[ ] No active resource alarms, blocked duration về 0
[ ] Publish connections trở lại running/healthy
[ ] Confirm ACK/s và confirmed+routable throughput theo SLO
[ ] NACK/Return/UNKNOWN không tăng bất thường
[ ] Outstanding window không rò rỉ, JVM heap ổn định
[ ] Disk free + memory headroom đủ cho burst kế tiếp
[ ] Quorum members/queue leader healthy
[ ] Outbox oldest age giảm; pending row count không tăng vô hạn
[ ] Consumer unique successful events and DLQ/retry audited
[ ] Producer retry không tạo duplicate business side effects
[ ] Change record và postmortem có phương án prevention
```

**Không kết luận “đã sửa” chỉ khi `connection.blocked` biến mất.** Nếu broker đã unblock nhưng publisher vẫn chờ confirm từng message, throughput có thể còn thấp. Ngược lại, nếu tăng batch giúp publish nhanh nhưng app outbox bị lỗi mark accepted khi NO_ROUTE, hệ thống vẫn không đạt reliability.

## 27. Sáu tình huống chẩn đoán thực tế

### Case A — Publisher chậm nhưng broker không báo alarm

Một publisher Java ở vùng mạng khác broker, RTT 40ms. Code gửi một persistent event rồi `waitForConfirmsOrDie(5000)`, lặp 10.000 events. Confirm p50 ≈ 50ms; publisher tối đa xấp xỉ 20 events/s trên một channel.

**Chẩn đoán:** Stop-and-wait. **Hành động:** chuyển sang batch hoặc async bounded window; giữ confirms/mandatory returns. Sau rollout, ghi nhận confirmed+routable/s, p99 và outbox age. Không cần tăng disk watermark nếu free/headroom tốt.

### Case B — Disk alarm sau import dữ liệu lớn

Một queue durable đang có backlog lớn; node B còn 2Gi disk free nhưng production `disk_free_limit=4Gi`. RabbitMQ báo disk alarm; nhiều publisher connections state `blocked`, app confirm futures timeout.

**Chẩn đoán:** Broker bảo vệ disk, không phải Java Client “bị lỗi confirms”. **Hành động:** rate limit producer, khôi phục consumers/drain, đánh giá disk expansion và storage retention; giữ watermark phù hợp capacity. Không hạ xuống 50MB để mở đường cho publishers tiếp tục lấp đầy disk.

### Case C — Memory alarm do tăng message size

Payload tăng từ 2KiB lên 1MiB, một app bật async confirm nhưng không giới hạn in-flight. Broker queue/binary/connection memory tăng, Pod gần memory limit 4Gi, RabbitMQ watermark=2Gi nên broker blocked producers.

**Chẩn đoán:** Burst + size/queue buffering, chứ không phải ACK callback bug duy nhất. **Hành động:** giảm payload/inflight bytes, dùng object storage và chỉ gửi reference nếu kiến trúc/bảo mật cho phép, producer rate control, tăng RAM nếu benchmark xác nhận cần.

### Case D — Không alarm nhưng persistent confirms p99 xấu

Quorum queue ba members, IOPS của volume đang đạt mức tối đa, fsync p99 tăng. Node memory/disk free vẫn nhiều; publisher modes single và batch đều chậm hơn baseline.

**Chẩn đoán:** Storage/replication throughput bottleneck. **Hành động:** kiểm tra queue leader/replica disk latency, network, quorum status, nâng storage class/capacity thực; không thay `disk_free_limit`. Cân nhắc sharding nếu single hot queue giới hạn throughput và semantics cho phép.

### Case E — Publisher ACK nhưng queue không có message

Service publish vào exchange tồn tại với `routingKey=orders.cretaed` (typo), không có matching binding. Code dùng `mandatory=false`; broker có thể ACK publish nhưng message bị drop vì unroutable.

**Chẩn đoán:** Routing failure, không phải thiếu consumer. **Hành động:** bật `mandatory=true` và returns, kiểm tra exchange/bindings/routing/vhost, không mark outbox accepted nếu có Return. Replay eventIds với dedup sau fix.

### Case F — Alarm cleared nhưng connection churn vẫn cao

Disk được mở rộng và alarms cleared. Nhưng publisher container liên tục tạo `ConnectionFactory.newConnection()` + channel **mỗi event**, TLS handshake/channels churn và GC cao. Confirm latency vẫn cao, broker connections tăng giảm liên tục.

**Chẩn đoán:** Client lifecycle bottleneck. **Hành động:** tái sử dụng connections/channels theo thread-safe model, Spring channel cache phù hợp, bounded publisher tasks, kiểm tra reconnect/heartbeat. Không “chữa” bằng bật thread pool 1.000 để mở 1.000 connections.

## 28. Những anti-pattern cần tránh

| Anti-pattern | Tác hại | Thay thế |
|---|---|---|
| Tắt publisher confirms khi timeout | Mất bằng chứng broker accepted durable publish | Giữ confirms, sửa alarms/capacity/wait algorithm |
| Đánh đồng `basicPublish()` return với confirm ACK | Mark published trước broker acceptance | Confirm callback/future với eventId |
| ACK publish = consumer đã xử lý | Sai ranh giới reliability | Consumer ACK/idempotent DB audit riêng |
| Confirm ACK mà không bật mandatory returns | Unroutable message vẫn được confirm ACK | Mandatory=true + ReturnsCallback |
| Chờ confirm sau từng event ở WAN | 1 RTT/event, throughput thấp | Batch/async bounded in-flight |
| Batch 100.000 messages không giới hạn payload bytes | Heap/OOM và retry blast radius | Count + bytes + age budgets |
| Retry ngay từ Java IO callback | Channel concurrency/deadlock/rate storm | Outbox worker + bounded retry |
| Mất connection thì coi tất cả pending là FAILED | Có thể duplicate khi retry, sai outcome | UNKNOWN + stable eventId + inbox |
| Bỏ idempotency vì dùng quorum queue | Publisher ACK loss vẫn tạo duplicates | Unique eventId và transactional inbox |
| `connection.blocked` và `flow` là một | Nhầm alarm với transient throttling | List state + diagnostics alarms |
| Memory alarm → tăng watermark tới sát container limit | OOMKilled/sập queue members | Memory headroom + rate limit |
| Disk alarm → hạ disk limit 50MB trên prod | Disk full/corruption/restart failure | Storage expansion + drain |
| Disk free lớn → chắc IO tốt | IOPS/fsync có thể nghẽn | Disk p95/p99 IO metrics |
| Chỉ kiểm tra disk của node publisher kết nối | Alarms là cluster-wide | Kiểm tra toàn bộ nodes |
| Purge queue để unblock broker | Xóa business data | Recovery/retention đã duyệt |
| Xóa `/var/lib/rabbitmq` để giải phóng disk | Mất dữ liệu/node identity/quorum | CSI/queue lifecycle runbook |
| Giảm quorum members vì confirms chậm | Mất HA/Raft safety | Storage/queue sharding, capacity plan |
| Benchmark classic nonpersistent thay quorum durable | So hai guarantees khác nhau | Giữ queue type/persistence/replica count |
| Spring `convertAndSend` call duration = confirm latency | Phép đo sai | `CorrelationData.getFuture()` Timer |
| Không đo mandatory Return | No-route bị coi accepted | EventId correlation + return handler |
| Dùng broker metric unacked queue để đo unconfirmed | Consumer vs publisher khác nghĩa | Channel messages_unconfirmed |
| `/metrics/detailed` trả rỗng → broker không có data | Thiếu family/filter | Scrape đúng family/version |
| App metrics gắn `eventId` làm label | Prometheus cardinality nổ | ID trong controlled logs/traces |
| Restart cả ba RabbitMQ nodes để clear alarm | Mất quorum/duplicate recovery | Xử lý resource, restart an toàn nếu cần |
| Bỏ guardrail vì alert tắt sau khi đổi threshold | Che gốc rễ và tăng risk | Review disk/memory budgets, SLO |

## 29. Bài tập thực hành và diễn tập quan sát

Các bài tập sau chỉ được chạy trên **lab Docker disposable**. Với staging/quorum cluster ba nodes, cần change approval và fault-injection harness được cô lập; không sử dụng ngưỡng giả để làm blocked publishers trên production.

### Bài tập A — Phân loại không có alarm

Giả định:

```text
Publisher Java:
  basicPublish() call duration p95 = 2ms
  confirm latency p95 = 80ms
  waitForConfirmsOrDie() after each publish
  attempted/s = 12, confirmed/s = 12

Broker:
  disk alarm = false
  memory alarm = false
  connection state = running
  queue quorum healthy
```

Câu hỏi: Vì sao publisher chậm hơn kỳ vọng 2.000/s? Tăng `disk_free_limit` có tác dụng không? Hãy thay **duy nhất** xác nhận sync-per-message thành batch và đo xác nhận cùng payload/durability.

**Kỳ vọng:** Confirm per-message tạo stop-and-wait; không có bằng chứng resource alarm. Batch/async bounded window có thể tăng throughput, nhưng vẫn đo ACK+Return/UNKNOWN và heap.

### Bài tập B — Disk alarm đang chặn toàn cụm

Giả định cluster có ba RabbitMQ nodes, một node ở `disk_free_limit.absolute=4Gi` nhưng disk free thực tế còn 1.5Gi:

```text
Node rabbit@a: free 10Gi; no local shortage
Node rabbit@b: free 1.5Gi; disk alarm
Node rabbit@c: free 8Gi; no local shortage

Publisher connected rabbit@a:
  connection state = blocked
  confirm timeout, outstanding ages increasing
```

Câu hỏi: Tại sao publisher ở node A vẫn bị block? Hãy liệt kê **ba việc read-only** cần làm trước khi thay ngưỡng và mô tả cách duy trì outbox.

**Kỳ vọng:** Resource alarms được truyền **cluster-wide**. Kiểm tra node B alarm/filesystem, queue backlog/drain và app outbox; giảm ingress/tăng disk capacity thật, không hạ ngưỡng để producer lấp đầy disk.

### Bài tập C — Memory alarm và JVM OOM là hai sự cố khác

Giả định app publisher dùng `CompletableFuture` cho mỗi event, 500.000 futures đang pending; broker không báo memory alarm nhưng Pod publisher đang `OOMKilled`.

Câu hỏi: Vì sao tăng RabbitMQ memory watermark không giúp gì? Bạn sẽ đặt giới hạn nào và giữ dữ liệu chưa confirm ở đâu?

**Kỳ vọng:** Java heap bị bão hòa, không phải RabbitMQ memory footprint; dùng bounded in-flight count/bytes/age, duy trì durable transactional outbox và async completion có giới hạn.

### Bài tập D — Đọc `basic.return` cùng `basic.ack`

Event `eventId=E-101` được gửi với `mandatory=true` đến exchange tồn tại nhưng routing key không có binding. Broker gửi `basic.return NO_ROUTE` rồi publisher confirm `basic.ack`.

Câu hỏi: Outbox row có được chuyển sang `ACCEPTED` không? Vì sao?

**Kỳ vọng:** **Không**. Publisher confirm ACK có thể xác nhận unroutable publish; Return xác nhận không có queue đích. Kiểm tra bindings/routing, sửa rồi retry với idempotency.

### Bài tập E — Cùng một timeout nhưng hai kết quả khác

1. Publisher gửi E-202, broker nhận bền vững, kết nối mất trước confirm.
2. Publisher gửi E-203, connection bị blocked **trước** khi broker nhận publish, confirm không đến.

Cả hai đều timeout phía ứng dụng. Bạn có thể phân biệt chỉ bằng exception class không?

**Kỳ vọng:** Không. Nếu không có confirm, cả hai đều **UNKNOWN** trong góc nhìn publisher. Giữ pending outbox/retry cùng eventId, consumer inbox dedup. Dùng broker/app logs để điều tra thêm nhưng đừng cho exception quyết định business truth.

### Bài tập F — Phép đo có lỗi

Một dashboard báo:

```text
messages_ready = 0
messages_unacked = 20.000
channel_messages_unconfirmed = 15.000
publisher confirmed/s = 1.000
consumer ACK/s = 20
```

Câu hỏi: Có thể kết luận publisher đã xử lý hết messages không? Đây có thể là hai bottlenecks nào?

**Kỳ vọng:** Không. Unconfirmed publishers và consumer deliveries Unacked là hai queues/in-flight windows **khác ngữ nghĩa**; phía publisher còn 15.000 publishes chưa settle, phía consumer còn 20.000 deliveries chưa ACK. Cần điều tra broker publish acceptance/alarm và downstream consumer handler/ACK song song.

### Checklist làm bài thực hành

1. Không dùng customer data, không mở broker ra public IP.
2. Xác nhận đúng Docker context/container/ports trước khi gọi CLI thay đổi thresholds.
3. Ghi baseline không có alarm: confirmed/s, latency, Ready/Unacked, app heap.
4. Thay **một biến** ở mỗi thử nghiệm: single→batch hoặc memory/disk threshold giả.
5. Ghi sự kiện `blocked/unblocked` và metrics trong cùng time window.
6. Khôi phục threshold về đúng giá trị ban đầu sau lab.
7. Chỉ dừng container **lab** đã tạo, không xóa volumes/brokers khác.
8. Giải thích vì sao dùng same messageId/outbox và consumer dedup khi retry.

## 30. Câu hỏi tự kiểm tra

1. Publisher confirm và consumer acknowledgement khác nhau ở đâu?
2. `Channel.basicPublish()` trả về có chứng minh broker đã chấp nhận message không?
3. Vì sao `waitForConfirmsOrDie()` sau từng message có thể khiến throughput gần `1 / confirm latency`?
4. Ba phương án xử lý publisher confirms là gì và đánh đổi chính của mỗi phương án?
5. Khi batch confirm timeout, có thể coi toàn bộ batch chưa vào broker không?
6. Async confirms cần giới hạn những gì ngoài số events?
7. Publisher confirm ACK có bảo đảm message đã route tới ít nhất một queue không?
8. `mandatory=true` tạo thêm tín hiệu nào và thứ tự Return/ACK như thế nào?
9. Publisher NACK khác mandatory Return như thế nào?
10. Khi connection mất trước confirm, nên ghi outcome gì vào outbox?
11. Vì sao stable eventId và transactional inbox cần thiết khi publisher retry?
12. Khi RabbitMQ ghi persistent messages vào durable classic queue, confirm thường liên quan bước nào?
13. Với quorum queue, confirm cần điều kiện gì từ majority?
14. Vì sao disk fsync batching có thể gây confirm latency hàng trăm milliseconds mà không có alarm?
15. Memory high watermark mặc định theo docs hiện hành khoảng bao nhiêu?
16. RabbitMQ high watermark có phải hard memory limit không?
17. Vì sao nên dùng absolute memory threshold trong container?
18. Disk free limit mặc định 50MB có phải giá trị production an toàn không?
19. RabbitMQ production checklist khuyến nghị disk free limit có quan hệ ra sao với memory watermark?
20. Khi disk alarm active, publisher connections có thể có state gì?
21. `running`, `flow`, `blocking` và `blocked` khác nhau thế nào?
22. Resource alarms có truyền ảnh hưởng tới publishers trên các node khác của cluster không?
23. Vì sao một connection chỉ dùng consumers có thể vẫn hoạt động trong khi publishers bị blocked?
24. Java `BlockedListener` có nhận được mọi transient `flow` event không?
25. Nếu `rabbitmq-diagnostics alarms` không có alarm, những nguyên nhân nào vẫn làm confirms chậm?
26. Làm sao phân biệt disk free shortage với disk IOPS/fsync bottleneck?
27. RabbitMQ CLI nào liệt kê số `messages_unconfirmed` theo channel?
28. `messages_unconfirmed` và `messages_unacknowledged` khác nhau ở cấp nào?
29. RabbitMQ Prometheus metric nào biểu diễn per-channel unconfirmed publishes?
30. Metric nào là counter publisher confirms theo exchange?
31. Vì sao không dùng `rate(channel_messages_unconfirmed)` làm confirmed/s?
32. Spring AMQP dùng những cấu hình nào để bật correlated confirms và mandatory returns?
33. `CorrelationData.getFuture()` giúp đo được thời gian gì?
34. Vì sao Java Client không nên publish retry ngay trong confirm callback I/O thread?
35. Tại sao nên phân biệt tính năng broker resource alarm và JVM publisher heap OOM?
36. Khi broker disk alarm, có được xóa `/var/lib/rabbitmq` để tăng disk free không?
37. Đổi `disk_free_limit.absolute` có giải quyết disk fsync p99 cao khi disk còn trống không?
38. Nếu publisher đã unblock nhưng outbox age chưa giảm, cần điều tra gì?
39. Vì sao một exchange fanout tới nhiều quorum queues có thể có confirm p99 cao?
40. Điều kiện nào mới cho phép đóng incident publisher chậm một cách an toàn?

**Đáp án gợi ý:** (1) broker xác nhận publisher vs consumer xác nhận delivery; (2) không; (3) stop-and-wait một round trip/confirm; (4) sync-per-message thấp throughput, batch vừa, async bounded tốt nhưng phức tạp; (5) không; (6) bytes, age, CPU/heap, retry; (7) không; (8) basic.return đến trước basic.ack khi unroutable mandatory; (9) broker unable to accept vs no matching route; (10) UNKNOWN; (11) retry có thể trùng; (12) persistent disk acceptance; (13) quorum replicas accept/confirm; (14) batched fsync; (15) 0.6 RAM nhận biết; (16) không; (17) tránh cgroup detection sai; (18) không; (19) tối thiểu gần memory high watermark tùy production; (20) blocked/blocking; (21) normal/transient flow/alarm chưa publish/alarm đã chặn publish; (22) có; (23) alarms chủ yếu block publish directions; (24) không; (25) stop-and-wait, flow, disk IO, quorum, network, client channel churn; (26) disk free threshold vs storage IO latency/IOPS; (27) `rabbitmqctl list_channels ... messages_unconfirmed`; (28) publisher in-flight vs consumer unacked; (29) `rabbitmq_detailed_channel_messages_unconfirmed`; (30) `rabbitmq_detailed_exchange_messages_confirmed_total`; (31) gauge không phải counter; (32) `publisher-confirm-type: correlated`, `publisher-returns: true`, `template.mandatory: true`; (33) publish-to-confirm latency; (34) thread safety/deadlock/backpressure; (35) tài nguyên ở hai process khác nhau; (36) không, gây mất dữ liệu; (37) không; (38) app confirm logic, pending futures, outbox DB, routing, queue/consumer throughput; (39) publish acceptance phụ thuộc các routed queues; (40) no alarm, confirmed+routable SLO, headroom, outbox/inbox reconciliation, no duplicate side effects.

## 31. Ghi nhớ

- **Publisher chậm không đồng nghĩa RabbitMQ báo disk/memory alarm**. Đo từng lớp: publish call, confirm latency, unconfirmed window, blocked duration, disk free, memory usage, queue leader và downstream.
- **Publisher confirms là safety mechanism**. Không bỏ confirms chỉ để tăng attempted/s; thay đồng bộ mỗi message bằng batch hoặc async **có bounded in-flight** nếu stop-and-wait là nguyên nhân.
- **Publisher confirm ACK không chứng minh consumer success hay route thành công.** Với mandatory publishes, cần bắt basic.return/ReturnsCallback để không mark NO_ROUTE thành accepted.
- **Disk alarm** xuất hiện khi free disk xuống thấp hơn disk watermark; default 50MB phục vụ dev, production cần headroom lớn hơn và capacity plan. Disk **IO chậm** có thể gây confirm p99 cao dù không có disk alarm.
- **Memory alarm** xuất hiện khi RabbitMQ memory vượt watermark (default khoảng 60% RAM nhận biết); đây là điểm **backpressure**, không phải hard memory cap. Trên containers nên dùng absolute watermark có headroom so với cgroup limit.
- **`flow` khác `blocked`**: transient broker throttling khác resource alarm; `blocking` là trạng thái connection chưa chạm publish block. Resource alarms có thể block publishers trên **toàn cluster**, consumers-only vẫn có thể drain.
- **Đừng tăng watermark/hạ disk limit để né alarm** trước khi xác định nguyên nhân. Giảm producer ingress, giải phóng capacity đúng cách, cho consumers drain và kiểm soát retry.
- **Confirm timeout, socket loss là UNKNOWN**, không có nghĩa event chắc chắn thất bại. Dùng transactional outbox, stable eventId, bounded retry và consumer inbox/idempotency.
- RabbitMQ CLI/Management/Prometheus cho biết node alarms, connection state, channel unconfirmed, exchange confirm/return; **application** phải đo confirm latency p95/p99 và outbox oldest age.
- Chỉ đóng incident khi broker healthy, confirms+routing đúng, outbox backlog giảm, unique business events được xử lý và không có duplicate side effects.

## Tài liệu tham khảo

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): cơ chế publisher ACK/NACK, disk/quorum acceptance, confirm latency và ordering.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): flow control, unroutable messages, publisher channel concurrency, resource alarm.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarms, connections blocked/blocking, cluster-wide effects.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): 50MB dev default, disk_free_limit và runtime configuration.
- [RabbitMQ — Memory Threshold](https://www.rabbitmq.com/docs/memory): 0.6 default, absolute watermark, containers/cgroup guidance.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): disk free headroom, memory/disk sizing và operational safeguards.
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control): transient `flow` vs persistent resource alarms.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifecycle, flow/backpressure, publisher/consumer connections.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): publisher channel reuse/concurrency, flow, channel churn.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue, channel, connection, node resource indicators.
- [RabbitMQ — Prometheus/Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed`, channel unconfirmed, exchange confirmed/returned metrics.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): list_connections, list_channels, set_vm_memory_high_watermark/set_disk_free_limit.
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): alarms, status, memory_breakdown.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): majority acceptance, queue leaders/replication.
- [RabbitMQ — Backups and Data Safety](https://www.rabbitmq.com/docs/backup): dữ liệu queue, definitions, restoration.
- [RabbitMQ — Tutorial #7 Java Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java): sync-per-message, batch và async confirm patterns.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java confirms/returns, blocked listeners, connection recovery.
- [Spring AMQP — RabbitTemplate Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): CorrelationData future, mandatory returns và callbacks.
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer Timer, Prometheus và application-level SLI.
