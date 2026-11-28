# Quản lý dung lượng đĩa và xử lý tồn đọng trước khi đầy

## Mục tiêu học tập

Trong hệ thống nhắn tin bất đồng bộ, **RabbitMQ là một điểm đệm quan trọng chứ không phải kho lưu trữ không giới hạn**. Một consumer thanh toán chậm, API downstream lỗi liên tục, retry không có backoff hoặc một queue không còn consumer có thể làm backlog tăng hàng giờ. Khi volume gần hết, RabbitMQ phát **disk alarm** và chặn các kết nối publisher để bảo vệ node. Nếu không xử lý từ trước, lỗi của một queue có thể trở thành sự cố của cả cụm.

Bài thuộc chương **Vận hành và nâng cấp**, trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: xây dựng messaging bất đồng bộ với exchange, queue, binding, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cluster.

Sau bài, bạn sẽ:

1. Giải thích RabbitMQ sử dụng ổ đĩa ở đâu: message bodies, metadata, classic queue, quorum queue Raft/WAL, segments, logs và DLQ.
2. Hiểu chính xác `disk_free_limit`, cách kiểm tra disk alarm, tác động **cluster-wide** đến publisher và sự khác biệt với memory alarm.
3. Theo dõi **disk free, threshold, usage, tốc độ tiêu thụ, bytes/message và dự báo time-to-alarm**, thay vì chỉ nhìn % volume đã dùng.
4. Phân biệt Ready, Unacknowledged và Total; tránh kết luận ACK message sẽ lập tức giảm dung lượng file trên disk.
5. Ước lượng headroom từ ingress/ACK rates, message size distribution, replication và độ trễ reclaim.
6. Ưu tiên can thiệp an toàn: **giảm đầu vào, sửa consumer, hạn chế retry nóng, tăng storage có kiểm soát**, và khôi phục backlog mà không purge bừa.
7. Đặt policy `max-length-bytes`, `overflow`, `message-ttl` và DLX theo thỏa thuận mất dữ liệu; biết những giới hạn không được bảo đảm.
8. Tích hợp Java Client/Spring Boot producer backpressure, publisher confirms, durable outbox, consumer idempotency và observability.
9. Thực hành tình huống gần đầy đĩa, consumer downtime, DLQ tăng, node disk alarm và quorum compaction trong lab.
10. Thiết kế dashboard, alert, runbook/rollback và kế hoạch mở rộng dung lượng cho production.

> **An toàn:** không hạ `disk_free_limit` xuống cực thấp, không xóa files trong RabbitMQ data directory, không purge/delete queue hoặc PVC production để “giải phóng nhanh”. Các lệnh thay đổi hạn mức và tạo tải trong bài chỉ dùng trên **broker/cluster lab riêng** hoặc theo change approval đã được kiểm chứng. Các số liệu minh họa phải đo lại theo bản RabbitMQ, loại queue, storage backend và traffic thực tế.

## 1. RabbitMQ dùng dung lượng đĩa ở những đâu?

```mermaid
flowchart LR
    PUB["Publisher<br/>Java / Spring"] --> X{{"Exchange / Routing"}}
    X --> Q1[("orders.billing.q<br/>Quorum")]
    X --> Q2[("orders.audit.q<br/>Classic")]
    Q1 --> C1["Billing consumer<br/>ACK sau commit"]
    Q2 --> C2["Audit consumer"]
    Q1 -->|"NACK / TTL / delivery limit"| DLX{{"Dead-letter exchange"}}
    DLX --> DLQ[("orders.dead.q")]
    Q1 -.-> R1["Leader + follower replicas<br/>Raft WAL / segment files"]
    Q2 -.-> S1["Message store / queue metadata"]
    DLQ -.-> S2["Thêm lưu trữ cho DLQ"]
```

Tài nguyên không chỉ gồm **bytes body của message đang Ready**. RabbitMQ dùng disk cho:

| Thành phần | Lý do tăng dung lượng | Có tự giảm ngay khi ACK không? |
| --- | --- | --- |
| Classic queue | Messages persisted/paged, queue state, indexes | Không nhất thiết: store/segments/GC có vòng đời riêng |
| Quorum queue | Raft write-ahead log (WAL), replicated segment files, snapshots và bookkeeping | Không: ACK tạo thay đổi state nhưng **compaction/reclaim diễn ra sau** |
| Dead-letter queues | Message lỗi/expired/over-limit chuyển sang queue khác | Queue nguồn giảm nhưng tổng footprint cluster có thể **chưa giảm** |
| Delayed retries | Messages giữ trong nguồn/delay queue hoặc cơ chế delayed delivery | Có thể giữ bytes nhiều phút/giờ trước lần xử lý tiếp |
| RabbitMQ metadata | Definitions, users, vhosts, policies, queue membership | Dung lượng không tỷ lệ 1:1 với message body |
| RabbitMQ logs, crash dumps, plugins | Log rotation chưa thiết lập, debug/trace quá nhiều | Xóa message không giải quyết log growth |
| Other processes trên cùng filesystem | Backup snapshot, temp files, sidecar/container, container logs | Không thuộc RabbitMQ queue metrics nhưng ảnh hưởng `df` |

**Hai phép đo khác nhau:**

- `message_bytes_ready` hay `message_bytes` mô tả **message body bytes** được thống kê theo queue; không bao gồm đầy đủ replication/log/metadata/filesystem overhead.
- `disk_space_available`/`df` phản ánh **free bytes của filesystem chứa RabbitMQ data directory**; đây là nguồn quyết định disk alarm, không phải tổng `message_bytes` của các queue.

Nếu một exchange fanout route **một event vào ba queues**, ba queue có thể lưu ba bản queue-specific; với quorum queue nhiều members, còn có **replication theo các node**. Do đó đếm unique business eventIds rồi nhân mỗi payload một lần sẽ **đánh giá thấp** storage.

### Dữ liệu persistent và transient

Durable queue/persistent message có thể cần disk để đảm bảo độ bền. Tuy nhiên **transient messages không bảo đảm luôn chỉ nằm ở RAM**: broker có thể page chúng ra disk khi memory pressure. Vì vậy “mọi message đều transient” **không** có nghĩa RabbitMQ không thể hết disk.

### Một node bị đầy có thể tác động toàn cluster

RabbitMQ cluster có nhiều queue leader, follower và một số node có volume nhỏ/chậm hơn. Khi **một node** chạm disk alarm, publisher connections trên các node trong cluster có thể bị chặn, không chỉ publisher đang gửi vào queue do node đó làm leader. Vì thế capacity planning phải làm **theo từng node và theo failure domain**, không lấy free bytes trung bình của ba nodes để kết luận an toàn.

## 2. Disk alarm: cơ chế bảo vệ và giới hạn thực sự

RabbitMQ theo dõi dung lượng trống ở filesystem chứa **database/data directory**. Khi free bytes **thấp hơn** ngưỡng `disk_free_limit`, broker kích hoạt disk alarm nhằm tránh hết chỗ ghi, rồi tạm **block các publishing connections**. Ở cluster, resource alarms được truyền để publishers trên toàn cluster chịu backpressure.

```mermaid
sequenceDiagram
    autonumber
    participant OS as Disk / PVC
    participant R as RabbitMQ node A
    participant CL as Cluster nodes B,C
    participant P as Publisher
    participant C as Consumer
    OS-->>R: Free bytes < disk_free_limit
    R->>CL: Cluster-wide disk alarm
    CL-->>P: connection.blocked / TCP backpressure
    Note over P: Không gửi vô hạn vào RAM<br/>UNKNOWN nếu confirm timeout
    R-->>C: Consumer delivery vẫn tiếp tục
    C->>R: ACK sau business commit
    Note over R: Reclaim disk có thể trễ
    OS-->>R: Free bytes vượt ngưỡng an toàn
    R->>CL: Alarm được clear
    CL-->>P: connection.unblocked
```

### 2.1. Ngưỡng mặc định không phù hợp để dùng nguyên cho production

RabbitMQ có mặc định **50 MB** free disk cho `disk_free_limit.absolute`. Đây chỉ là giá trị mặc định lịch sử; trên hệ thống quorum queue, payload lớn và storage ghi nhanh, 50 MB không đủ thời gian phản ứng. Kiểm tra sizing theo **dung lượng RAM và tốc độ đốt disk**, khả năng reclaim, replication, storage latency và khối lượng công việc.

Ví dụ cấu hình `rabbitmq.conf`:

```ini
# Ví dụ lab/thiết kế, KHÔNG phải ngưỡng chuẩn cho mọi workload.
disk_free_limit.absolute = 5GB

# Bật disk monitor mặc định; kiểm tra giá trị tại runtime.
```

**Ngưỡng tuyệt đối** (`disk_free_limit.absolute`) dễ hiểu hơn **ngưỡng tương đối** (`disk_free_limit.relative`). Nếu cả hai vô tình được cấu hình, giá trị `absolute` được ưu tiên. Giá trị `relative` được tính theo **RAM**, không phải “phần trăm dung lượng disk” — đừng đặt `0.1` rồi hiểu là báo khi còn 10% disk.

Trên một node riêng, có thể đổi ngưỡng động:

```bash
# Chỉ dùng với thay đổi đã được đánh giá; tác dụng đến node hiện tại.
rabbitmqctl set_disk_free_limit 5GB
```

Thay đổi CLI runtime **không tự tồn tại sau restart**; để bền vững phải thay `rabbitmq.conf`/Helm values/`RabbitmqCluster` CR tương ứng ở nguồn quản lý cấu hình. Không “sửa sự cố” bằng cách hạ ngưỡng xuống dưới mức free thực tế để broker tiếp tục publish vào ổ sắp đầy.

### 2.2. Khi có alarm, publisher và consumer phản ứng khác nhau

| Loại connection/operation | Khi disk alarm kích hoạt |
| --- | --- |
| Connection có publish | Có thể ở trạng thái `blocked`/`blocking`; RabbitMQ ngừng đọc dữ liệu publish, khiến client treo, timeout hoặc lỗi |
| Connection chỉ consume | Thường tiếp tục nhận delivery/ACK, giúp backlog được xử lý |
| Producer confirm | Outstanding confirms có thể đến muộn hoặc UNKNOWN do network/block; không tự hiểu timeout là message chưa được lưu |
| Retry loop | Có thể càng tạo áp lực khi reconnect/retry nóng, làm đầy outbox/client queue |
| Quorum queue | Có thể còn chi phí append/compaction/replication, không thể đảm bảo freed bytes ngay sau ACK |
| Monitoring | RabbitMQ có thể vẫn phục vụ metrics/API nhưng khả năng publish đã bị giới hạn |

**Khuyến nghị tách producer-only và consumer-only connections** khi có thể: logic chặn dựa trên connection có publish, nên dùng chung connection cho cả publish+consume có thể gây hiệu ứng lan sang client consumer.

### 2.3. Disk alarm khác memory alarm và flow control

| Hiện tượng | Trigger | Hệ quả | Xử lý ưu tiên |
| --- | --- | --- | --- |
| **Disk alarm** | Free disk dưới `disk_free_limit` | Chặn publishers để giữ disk | Kiểm tra filesystem, burn rate, storage/backlog |
| **Memory alarm** | Broker memory vượt watermark | Chặn publishers để tránh OOM | Kiểm tra memory pressure, in-flight/prefetch, queues |
| **Transient flow control** | Producer gửi nhanh hơn broker xử lý | Publisher bị throttle tạm thời | Điều chỉnh producer rate, network/storage throughput |
| **Queue max-length/overflow** | Một queue đạt giới hạn count/bytes | Drop/head hoặc reject publishes theo policy | Thiết kế overflow để tránh mất nghiệp vụ |

Một node có thể gặp **nhiều dạng áp lực cùng lúc**. Nếu publisher dừng, luôn kiểm tra **disk và memory alarms, broker flow/blocked state, quorum health**, thay vì chỉ thay prefetch.

### 2.4. Disk alarm không bảo đảm tránh 100% sự cố đầy ổ

Disk được RabbitMQ kiểm tra định kỳ (thông thường khoảng 10 giây khi còn nhiều free; tần suất tăng khi tiến gần ngưỡng). Nếu message/page-out hoặc một process khác ghi rất nhanh, filesystem vẫn có thể đầy **giữa hai lần kiểm tra**. Hơn nữa disk alarm không thể biến một volume thiếu IOPS thành nhanh hơn.

Vì vậy đặt **alert sớm hơn disk alarm**, có free-space safety reserve, đồng thời đo **time-to-threshold** và storage latency.

## 3. Đọc đúng số liệu: queue backlog không phải disk usage

### 3.1. Ready, Unacked, Total

| Metric RabbitMQ | Định nghĩa | Liên quan dung lượng |
| --- | --- | --- |
| `messages_ready` | Message đang chờ giao cho consumer | Backlog đợi xử lý, thường làm storage tăng nếu ingress vượt drain |
| `messages_unacknowledged` | Message đã giao nhưng consumer chưa ACK | Vẫn có thể được broker giữ và đếm vào Total |
| `messages` | **Ready + Unacknowledged** | Gauge số message còn thuộc queue, không phải cumulative publish count |
| `message_bytes_ready` | Tổng **body bytes** của ready messages | Ước lượng size backlog, **không phải disk consumed** |
| `message_bytes_unacknowledged` | Body bytes của unacked deliveries | Có thể góp phần giữ dữ liệu on-disk |
| `message_bytes` | Body bytes tổng của queue | Không gồm mọi metadata/overhead/replikas |
| `consumers` | Consumer subscriptions hiện tại | Phân biệt queue không consumer và consumer chậm |

**Ví dụ:** queue A có Ready=0, Unacked=10.000, Total=10.000. Nếu prefetch cao nhưng handler chờ DB, bạn vẫn có 10.000 delivery chưa ACK dù dashboard Ready trông “rất đẹp”. Với quorum queue, disk segments có thể còn giữ nhiều bytes cho tới khi quá trình reclaim hoàn tất.

### 3.2. Bộ lệnh chỉ đọc, chạy trên node có quyền phù hợp

```bash
# Xem alarms hiện tại; khi cluster gặp sự cố,
# chạy trên các node liên quan.
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status

# Danh sách queue theo vhost /, gồm số message và body bytes.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged messages \
  message_bytes_ready message_bytes_unacknowledged message_bytes \
  consumers

# Có cluster nhiều vhosts: xác định đúng vhost trước khi query.
rabbitmqctl list_vhosts

# Các publishing connections có thể vào state blocked/flow.
rabbitmqctl list_connections name state
```

Các lệnh này dùng **RabbitMQ CLI** với Erlang cookie/OS permissions thích hợp, không mặc định chạy được từ một remote machine. Không đọc/ghi dữ liệu của các vhosts khác khi chưa có quyền. `list_queues` trả **snapshot**, không phải transaction đồng bộ với `df`.

### 3.3. Filesystem: kiểm tra đúng mount

Trên host Linux hoặc bên trong container RabbitMQ **chỉ với lệnh đọc**:

```bash
# Kiểm tra đường dẫn data directory của node tại runtime.
rabbitmq-diagnostics status

# Chỉ khi xác nhận /var/lib/rabbitmq thực sự nằm trên volume data:
df -h /var/lib/rabbitmq
df -i /var/lib/rabbitmq
```

`df -h` cho dung lượng trống theo filesystem; `df -i` giúp phát hiện **thiếu inode** dù còn byte free. Không mặc định mọi RabbitMQ đều lưu data dưới `/var/lib/rabbitmq`: Docker/Kubernetes tùy image có mount/data directory khác, cần đối chiếu cấu hình. Nếu log riêng filesystem, hãy monitor cả log volume.

**Cảnh báo:** `du -sh /var/lib/rabbitmq` hoặc scan recursive trên volume rất lớn có thể tạo thêm I/O khi hệ thống đang nghẽn; chỉ thực hiện có kiểm soát, ưu tiên exporter/OS disk metrics hiện có. Tuyệt đối không `rm -rf` thư mục/quorum segment để “dọn” vì có thể phá Raft/metadata.

### 3.4. Trong Kubernetes và RabbitMQ Operator

```bash
# Thay <ns>/<pod> bằng namespace và RabbitMQ Pod lab thực tế.
kubectl -n messaging get pods,pvc -o wide
kubectl -n messaging describe pvc orders-rmq-server-0

# Nếu PVC name khác, lấy tên thực bằng get pvc.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms

kubectl -n messaging exec orders-rmq-server-0 -- \
  df -h /var/lib/rabbitmq
```

**Lưu ý:** `orders-rmq-server-0` và PVC name ở đây là **ví dụ**, PVC thực tế có thể có prefix theo volumeClaimTemplate. Không suy từ `PVC 100Gi Bound` rằng filesystem trong Pod đã được resize, hoặc volume còn 100Gi free. Cần xem `df` **trong đúng node Pod** và CSI/storage backend.

## 4. Dự toán tăng backlog và thời gian còn trước disk alarm

Quản lý dung lượng hiệu quả là dự báo **trước** khi alarm bắn. Hãy tách ước lượng **message body backlog** và quan sát **filesystem burn rate** thực.

### 4.1. Mô hình queue backlog

Trong khoảng không có TTL/drop/requeue bất thường:

\[
r_{\text{net, msg/s}} \approx
r_{\text{enqueue}}-r_{\text{removed}}
\]

\[
\Delta B_{\text{body/s}}\approx
r_{\text{net, msg/s}}\times
\overline{\text{payload bytes}}
\]

Nếu queue nhận 120 messages/s, hoàn tất và ACK 90 messages/s:

\[
r_{\text{net}}=120-90=30\ \text{messages/s}
\]

Với body trung bình **32 KiB**:

\[
30\times32768=983\,040\ \text{B/s}
\approx 0.94\ \text{MiB/s}
\approx 3.30\ \text{GiB/giờ}
\]

Đây là **tốc độ tăng body bytes backlog ở queue nguồn**, **không phải** tốc độ giảm disk free của mỗi node: độ bền, Raft replication, log files, compaction, acknowledgements và các queue khác làm kết quả khác. Nếu queue có ba quorum members nằm trên ba nodes, mỗi member thường giữ dữ liệu replication của queue; **không** lấy tổng khả dụng của ba nodes rồi giả định một queue có thể sử dụng toàn bộ mà không có member nào đầy trước.

### 4.2. Disk headroom thay vì % full

Gọi:

- \(F\): filesystem free bytes **hiện tại** trên một node.
- \(L\): `disk_free_limit` của node.
- \(R\): extra reserve cho biến động, delayed reclaim, resize/runbook và workload khác.
- \(g\): **tốc độ giảm free disk** (bytes/s) quan sát thực, \(g>0\) nếu disk đang bị tiêu thụ.

Ước lượng bảo thủ:

\[
H_{\text{safe}}=\max(0,\;F-L-R)
\]

\[
T_{\text{to-safety}} \approx
\frac{H_{\text{safe}}}{g}
\quad(g>0)
\]

Ví dụ **minh họa**:

```text
Node 2:
  Filesystem free (F)           = 12 GiB
  RabbitMQ disk_free_limit (L)  =  4 GiB
  Ops reserve (R)               =  2 GiB
  Safe headroom                 =  6 GiB
  Observed net disk burn (g)    =  1 GiB/hour
  Estimated time to safety edge =  6 hours
```

**Giải thích:** “6 giờ” là thời gian chạm **mức dự phòng an toàn**, không phải thời gian sẽ crash. Nếu \(g\le0\), không chia cho 0 để kết luận “vô hạn an toàn”; còn backlog, retention, disk write bursts và traffic mới. Nếu disk có thể đầy đột ngột do dump hoặc queue leader relocation, cần alert bổ sung.

### 4.3. Vì sao phải tính theo từng node?

Giả sử 3 nodes có free lần lượt 45 GiB, 12 GiB, 30 GiB, ngưỡng L=5 GiB mỗi node. Lấy trung bình 29 GiB bỏ qua node còn 12 GiB. Nếu node 2 chứa phần lớn quorum queue members và disk giảm 2 GiB/h, nó có thể chạm limit sớm hơn cả cluster nhiều giờ.

**Kết luận vận hành:** cảnh báo theo **node có safety headroom nhỏ nhất**, theo AZ/PVC; dùng cluster totals cho overview nhưng không thay thế per-node budget.

### 4.4. Không dùng average message size làm chuẩn duy nhất

Body 1 KiB và 20 MiB không thể coi như nhau. Dùng cả:

- Body size distribution **p50/p95/p99**, maximum per message.
- Ingress rate peak theo cửa sổ 1m/5m/1h, không chỉ trung bình ngày.
- Số queue copies và quorum member distribution.
- Phần trăm persistent messages, DLQ/TTL/retention.
- Disk reclaim delay và IOPS utilization.
- Seasonal burst, backfill, consumer downtime giả định và recovery window.

Đặt **headroom đủ cho ca xấu hợp lý**, thay vì chỉ đủ cho traffic đang đo trong 5 phút yên ắng.

## 5. Prometheus/Grafana: phát hiện trước khi hết chỗ ghi

RabbitMQ Management UI hữu ích để điều tra nhanh nhưng không nên là nguồn lưu time series dài hạn. Plugin `rabbitmq_prometheus` cung cấp endpoint cho Prometheus; Grafana dựng biểu đồ và alert theo từng node/queue.

### 5.1. Thu thập đúng metric families

```bash
# Trên từng RabbitMQ node cần giám sát:
rabbitmq-plugins enable rabbitmq_prometheus

# Mặc định endpoint HTTP thường ở port 15692.
curl 'http://localhost:15692/metrics/detailed?family=node_coarse_metrics&family=node_metrics'

# Queue-level metrics: chỉ lấy family cần.
curl 'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics'
```

**Metric names trên endpoint detailed RabbitMQ 4.x:**

| Metric | Family | Dùng để |
| --- | --- | --- |
| `rabbitmq_detailed_disk_space_available_bytes` | `node_coarse_metrics` | Free disk của node theo RabbitMQ |
| `rabbitmq_detailed_disk_space_available_limit_bytes` | `node_metrics` | Ngưỡng RabbitMQ disk alarm của node |
| `rabbitmq_detailed_queue_messages_ready` | `queue_coarse_metrics` | Backlog đợi delivery |
| `rabbitmq_detailed_queue_messages_unacked` | `queue_coarse_metrics` | Delivery in-flight chưa ACK |
| `rabbitmq_detailed_queue_messages` | `queue_coarse_metrics` | Ready + Unacked |
| `rabbitmq_detailed_queue_messages_acked_total` | `queue_delivery_metrics` | Counter acknowledgements |
| `rabbitmq_detailed_queue_messages_redelivered_total` | `queue_delivery_metrics` | Counter redeliveries |

**Lưu ý:** không nhầm `messages_unacknowledged` của CLI/API với `messages_unacked` của Prometheus detailed exporter. Không suy disk free từ `queue_messages` vì đó là số **message**, không phải bytes.

### 5.2. Scrape từng broker node, không scrape qua load balancer ngẫu nhiên

Ví dụ Prometheus `scrape_configs` cho lab cluster ba node:

```yaml
scrape_configs:
  - job_name: rabbitmq-node-details
    scrape_interval: 15s
    metrics_path: /metrics/detailed
    params:
      family:
        - node_coarse_metrics
        - node_metrics
    static_configs:
      - targets:
          - rabbit1:15692
          - rabbit2:15692
          - rabbit3:15692
        labels:
          environment: lab

  - job_name: rabbitmq-critical-queues
    scrape_interval: 15s
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_delivery_metrics
      vhost: ["/orders"]
    static_configs:
      - targets:
          - rabbit1:15692
          - rabbit2:15692
          - rabbit3:15692
        labels:
          environment: lab
```

Các targets là **DNS ví dụ** trong mạng monitoring, không phải địa chỉ broker thật. Node details phải scrape từng node để phát hiện node yếu nhất; một load balancer có thể chỉ trả metric của node ngẫu nhiên. Với queue metrics, kiểm chứng nhãn `instance`/`node` và queue leader placement để tránh **đếm trùng logical queue** khi tổng hợp nhiều nodes. Nếu dùng Kubernetes, dịch vụ discovery phải đảm bảo mọi RabbitMQ Pods là targets riêng biệt.

**Cardinality:** đừng bật `/metrics/per-object` toàn hệ thống chỉ để theo dõi vài queues. Dùng `/metrics/detailed` với family và `vhost/queue` filters theo nhu cầu, và đánh giá scrape duration.

### 5.3. PromQL đo free disk và safety headroom

Query free bytes của từng node:

```promql
rabbitmq_detailed_disk_space_available_bytes{
  job="rabbitmq-node-details"
}
```

Ngưỡng disk alarm:

```promql
rabbitmq_detailed_disk_space_available_limit_bytes{
  job="rabbitmq-node-details"
}
```

**Khoảng cách tới ngưỡng** (free bytes trừ limit) theo node:

```promql
rabbitmq_detailed_disk_space_available_bytes{
  job="rabbitmq-node-details"
}
- on(instance)
rabbitmq_detailed_disk_space_available_limit_bytes{
  job="rabbitmq-node-details"
}
```

Đoạn trên giả định mỗi `instance` có một series cho mỗi metric. Nếu exporter thêm nhãn làm xuất hiện nhiều series per instance, kiểm tra cardinality/vector matching trước khi dùng; không `sum` các replicas khi điều kiện cần bảo vệ là **per-node free disk**.

### 5.4. Alert trước khi chạm disk alarm

Ví dụ alert về headroom chỉ còn ít hơn **4 GiB trên ngưỡng alarm**. Giá trị phải thay bằng số dự trữ từ `g`, RTO và storage resize time thực tế.

```yaml
groups:
  - name: rabbitmq-disk-capacity
    interval: 30s
    rules:
      - alert: RabbitMQDiskSafetyMarginLow
        expr: |
          (
            rabbitmq_detailed_disk_space_available_bytes{
              job="rabbitmq-node-details"
            }
            - on(instance)
            rabbitmq_detailed_disk_space_available_limit_bytes{
              job="rabbitmq-node-details"
            }
          ) < 4 * 1024 * 1024 * 1024
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "RabbitMQ disk headroom trước alarm thấp"
          description: "Node {{ $labels.instance }}: kiểm tra burn rate, PVC và queue backlog"

      - alert: RabbitMQDiskAtOrBelowAlarmLimit
        expr: |
          rabbitmq_detailed_disk_space_available_bytes{
            job="rabbitmq-node-details"
          }
          - on(instance)
          rabbitmq_detailed_disk_space_available_limit_bytes{
            job="rabbitmq-node-details"
          } <= 0
        for: 1m
        labels:
          severity: critical
          team: platform
        annotations:
          summary: "RabbitMQ free disk đã tới ngưỡng bảo vệ"
          description: "Node {{ $labels.instance }}: ứng dụng publisher có thể bị blocked"
```

**Quan trọng:** snippet là nội dung cho **Prometheus rule file**, không phải cấu hình RabbitMQ. Prometheus cần tham chiếu `rule_files`, rule syntax và việc series thực sự tồn tại được kiểm tra trước rollout. Giá trị 4 GiB chỉ để học; production phải dự phòng đủ **thời gian phản ứng**, không chỉ % volume.

### 5.5. Dự báo time-to-alarm với PromQL

Phương pháp đơn giản với gauge disk free:

```promql
# Tốc độ disk free thay đổi (bytes/second):
deriv(
  rabbitmq_detailed_disk_space_available_bytes{
    job="rabbitmq-node-details"
  }[30m]
)
```

Giá trị âm nghĩa free bytes đang giảm. Có thể dùng `predict_linear` trên gauge để phát cảnh báo nếu trong **một giờ tới** free bytes có khả năng xuống dưới một ngưỡng cụ thể (ví dụ 8 GiB):

```promql
predict_linear(
  rabbitmq_detailed_disk_space_available_bytes{
    job="rabbitmq-node-details"
  }[30m],
  3600
) < 8 * 1024 * 1024 * 1024
```

**Giới hạn:** `predict_linear` là ngoại suy tuyến tính từ một cửa sổ quan sát, có thể sai khi burst/backfill/compaction tạo các bước nhảy. Hãy xem song song disk free thực, worst-node headroom, queue growth và producer/consumer trends. Nếu bản thiết kế có nhiều ngưỡng `disk_free_limit` khác nhau theo node, so sánh prediction với ngưỡng **của node đó + reserve**, không dùng 8 GiB chung.

### 5.6. Dashboard tối thiểu

```text
RabbitMQ / Disk & Backlog

Node health:     free bytes | disk_free_limit | safety headroom
                 burn rate | filesystem % | disk IO latency | up
Queue backlog:   Ready | Unacked | Total | message bytes | oldest pending age
Throughput:      enqueue rate | ACK rate | redelivery rate
Safety:          disk/memory alarms | connection blocked | DLQ | quorum health
Business:        outbox oldest age | event processing p95/p99 | failed events
```

**Không gắn eventId/messageId vào Prometheus labels**; cardinality sẽ tăng theo từng event. Dùng structured logs/tracing để đối soát sự kiện riêng lẻ, Prometheus để theo dõi health/rates.

## 6. Phân loại backlog trước khi chọn cách xử lý

Một queue có Total=10.000 chưa cho biết cần “scale consumer” hay “sửa routing”. Đọc kết hợp nhiều tín hiệu:

| Ready | Unacked | Consumers | ACK rate | Giả thuyết |
| --- | --- | --- | --- | --- |
| Cao, tăng | 0 | 0 | 0 | Consumer chưa chạy/sai queue-vhost/ACL |
| Cao, tăng | Gần `prefetch × active consumers` | >0 | Thấp | Consumer kẹt DB/API, saturate hoặc prefetch buffer nhiều |
| Thấp | Cao | >0 | Thấp | Consumer giữ deliveries nhưng chậm/quên ACK |
| Cao | Cao | >0 | Cao nhưng thấp hơn ingress | Capacity thiếu, backlog tăng bền vững |
| Tăng rồi giảm | Giảm rồi tăng | Dao động | Rất bất ổn | Consumer reconnect/requeue/poison loops |
| Gần 0 | Gần 0 | >0 | Gần 0 | Có thể khỏe, hoặc producer không route/publish được |
| Total giảm | Bất kỳ | Bất kỳ | 0 | Có thể TTL, overflow, dead-letter, purge — **không chứng minh xử lý thành công** |

### 6.1. Đối chiếu enqueue và ACK rates

Nếu queue nhận 500 msg/s, consumer chỉ ACK 400 msg/s, mức tồn đọng sẽ tăng khoảng 100 msg/s nếu không có cơ chế drop/TTL/requeue làm sai lệch. Tuy nhiên:

- Exchange publish rate **không** phải queue enqueue rate nếu một message route vào nhiều queues.
- Consumer ACK rate có thể tính các **delivery trùng**, không đồng nghĩa business events unique đã thành công.
- `Ready` có thể giảm do chuyển sang `Unacked` khi tăng prefetch mà **Total không giảm**.
- DLQ có thể chuyển lưu trữ sang một queue khác, không giảm tổng disk sử dụng của cluster.

Ưu tiên đo business `eventId` ở source outbox và downstream inbox để xác minh xử lý đủ, không chỉ queue depth.

### 6.2. Nguồn tồn đọng phổ biến

1. **Downstream DB chậm:** connection pool exhausted, lock contention, query p99 tăng.
2. **Consumer offline hoặc lỗi topology:** queue không có subscription, sai vhost/ACL.
3. **Prefetch/concurrency sai:** consumer lấy quá nhiều delivery chưa ACK, hoặc quá ít parallelism.
4. **Poison message/retry nóng:** requeue vòng lặp liên tục, ghi nhiều hơn xử lý.
5. **Dead-letter không được theo dõi:** DLQ giữ message nhiều ngày, người trực không biết.
6. **Traffic burst/backfill không throttle:** producer phát nhiều hơn capacity của queue/consumer.
7. **Producer không có backpressure:** nạp vô hạn vào buffer dù RabbitMQ đã báo blocked.
8. **Disk IOPS thấp:** RabbitMQ confirm/compaction chậm, queues chưa kịp reclaim.
9. **Quorum replica lag hoặc failover:** Raft append/commit/segments kéo dài.
10. **Quá nhiều queue copies:** fanout không cần thiết, events copy qua nhiều queues/DLQ.

Mỗi nguyên nhân có cách xử lý khác nhau. Trước khi đổi policy hoặc tăng storage, phải tìm **top contributors** theo queue message bytes, tốc độ tăng và node membership, rồi xác minh lại ở filesystem.

## 7. Ngăn backlog phình thêm: producer throttling và backpressure

Khi disk đang giảm nhanh, phản ứng đầu tiên là **giảm tốc đầu vào**, không phải xóa message. Hãy chọn một hoặc nhiều cách:

1. Tạm dừng **backfill/bulk import** không quan trọng; giữ traffic online ưu tiên cao.
2. Rate-limit producer hoặc dùng token bucket theo queue/service và downstream capacity thực.
3. Giới hạn **outstanding publisher confirms** theo cả số messages lẫn bytes.
4. Dùng **durable outbox** để giữ sự kiện chưa publish/UNKNOWN, không tích lũy vô hạn trong RAM.
5. Khi broker gửi `connection.blocked`, producer báo unhealthy/degraded, pause dispatch và giảm rate; khi `unblocked`, ramp-up dần thay vì gửi toàn bộ spike.
6. Phân loại retry: NACK, UNROUTABLE, CONFIRM TIMEOUT/UNKNOWN và errors không retry được.
7. Nếu nghiệp vụ yêu cầu, thiết lập API-level backpressure (`429`/`503` có `Retry-After`) thay vì nhận thêm công việc vượt khả năng.

### Tại sao publisher confirms và outbox vẫn cần thiết?

Khi connection blocked hoặc mất trong lúc `basic.publish`, producer không thể luôn biết broker đã nhận message hay chưa. Một timeout trước confirm thường là **UNKNOWN**, không phải chắc chắn failed. Giữ business `eventId` bất biến, có `attemptId` riêng cho lần gửi, và consumer idempotent để retry an toàn.

```mermaid
flowchart LR
    API["Business API"] --> DB[("DB transaction + Outbox")]
    DB --> D["Outbox dispatcher<br/>bounded in-flight"]
    D -->|"basic.publish"| MQ["RabbitMQ"]
    MQ -. "confirm ACK/NACK/return" .-> D
    MQ -. "connection.blocked" .-> D
    D -->|"blocked: pause + metrics"| DB
    D -->|"ACK & routed"| DONE["Mark outbox confirmed"]
    D -->|"UNKNOWN/NACK"| RETRY["Backoff / reconcile<br/>same eventId"]
```

**Không** để cùng một outbox dispatcher vừa giữ một transaction DB lâu vừa chờ broker unblocked không giới hạn; tách commit nghiệp vụ khỏi network dispatch, dùng bounded batch/window và circuit breaker có trạng thái.

## 8. Tăng tốc drain backlog: chỉ khi downstream còn khả năng

Sau khi giảm ingress, bạn cần làm **tốc độ message rời queue an toàn** lớn hơn tốc độ đến:

\[
r_{\text{drain}}=
r_{\text{business committed}}-r_{\text{new arrivals}}
\]

Nếu \(r_{\text{drain}}\le0\), backlog không thể về 0 chỉ nhờ chờ thêm. Nhưng tăng consumer vô hạn có thể làm database sập và kéo theo thêm retries/DLQ.

### 8.1. Thứ tự tối ưu consumer

1. Kiểm tra consumer count, listener startup, network/ACL, queue leader.
2. Đo handler p95/p99, DB pool, slow queries, external API timeouts và CPU.
3. Sửa lỗi/poison message, giảm retry hot loops, đưa lỗi vào **retry có giới hạn và DLQ**.
4. ACK **sau business transaction commit**; dùng inbox/eventId unique constraint.
5. Tăng consumers/concurrency dần **nếu downstream có headroom**, đo ACK throughput và DB latency sau mỗi bước.
6. Tuning prefetch dựa trên throughput/memory, không chỉ làm biểu đồ Ready giảm.
7. Nếu phải bổ sung capacity, phân biệt **scale consumer replicas** với scale RabbitMQ nodes/IOPS/PVC.

### 8.2. Cẩn trọng với auto-ack và thao tác “Get messages”

AMQP `autoAck=true` có thể làm queue depth giảm ngay khi message được delivery, **trước khi business commit**, dẫn đến mất xử lý nếu consumer crash. Trong Spring AMQP, `acknowledge-mode: auto` **khác** AMQP `autoAck=true`: container thường ACK sau khi listener return thành công. Nếu catch exception rồi return thành công, container có thể ACK sai.

Không dùng RabbitMQ Management UI “Get messages” với ACK/requeue không rõ để thử drain production; đây là hành động tiêu thụ thực tế có thể thay đổi delivery/ACK và lộ payload. Không dùng `rabbitmqctl purge_queue` để tạo đồ thị Ready về 0.

### 8.3. Tại sao ACK nhiều không chắc disk giảm ngay?

Ngay cả khi Ready giảm từ 100.000 xuống 0 và Total cũng giảm, quorum queue có **Raft WAL/segments và compaction** ở nền. Disk free có thể:

- Giảm chậm hơn trước nhưng chưa tăng ngay.
- Tăng theo từng đợt khi các segment được compaction/unlinked.
- Tạm giảm thêm trong lúc compaction copy/merge sparse segments.
- Chưa tăng nếu DLX còn giữ message, queue copies khác còn backlog hoặc process khác đang ghi.

Do đó **drain queue** và **reclaim disk** là hai đường cong khác nhau; phải theo dõi cả hai và giữ reserve cho compaction.

## 9. Queue limits, overflow, TTL và DLX: chính sách có đánh đổi

RabbitMQ hỗ trợ policy để giới hạn số lượng/bytes Ready và thời gian giữ messages, nhưng **mỗi cơ chế có semantics mất dữ liệu khác nhau**. Đừng áp một policy chỉ vì muốn “không để queue đầy” mà không có thỏa thuận business/RPO/RTO.

### 9.1. max-length và max-length-bytes

| Policy key | Mục tiêu | Điều không được hiểu sai |
| --- | --- | --- |
| `max-length` | Giới hạn số lượng message trong phạm vi được queue type tính | Không phải tổng số broker đã từng publish |
| `max-length-bytes` | Giới hạn tổng **body bytes** được queue type tính | Không bằng giới hạn chính xác lượng filesystem bytes |
| `overflow` | Quy định làm gì khi chạm limit | Có thể **drop** hoặc **reject publish** |
| `message-ttl` | Message expired khi quá thời gian | Có thể làm mất message nếu không có DLX phù hợp |
| `dead-letter-exchange` | Route dead-lettered messages | Chỉ chuyển messages sang nơi khác, không tự xóa tổng disk |

Quy tắc quan trọng:

- **Classic queues:** queue length limits chủ yếu tính messages ở trạng thái **Ready**, không tính Unacked.
- **Quorum queues:** còn tính delayed messages (bao gồm delayed retries) và messages đang chờ **at-least-once dead-letter transfer**.
- **Unacknowledged deliveries** không tính vào queue length limit theo cơ chế trên; một queue có Total lớn hơn max-length nếu nhiều deliveries đang in-flight.
- Giới hạn `max-length-bytes` tính **message bodies**, không đủ bao quát Raft logs, file overhead và các bản sao.
- Khi vừa thiết lập policy lên queue **đang có dữ liệu**, chính sách có thể lập tức làm đổi hành vi drop/reject; phải thử nghiệm với queue thực có dung lượng và quan sát trước rollout.

### 9.2. Phân biệt overflow behaviours

| `overflow` | Hành vi khi đạt limit | Ưu/nhược |
| --- | --- | --- |
| `drop-head` (thường mặc định khi có max-length) | Loại messages cũ nhất khỏi queue nguồn; nếu có DLX phù hợp có thể dead-letter | Có nguy cơ mất events cũ nếu không có DLX; không phù hợp công việc thanh toán bắt buộc |
| `reject-publish` | Reject các incoming publishes vượt limit, publisher confirm có thể nhận NACK | Bảo vệ dữ liệu cũ, chuyển pressure sang producer/outbox; phải xử lý NACK |
| `reject-publish-dlx` | Reject incoming và dead-letter rejected publish | Có phiên bản/queue type support khác nhau; **quorum queues không hỗ trợ** cấu hình này |

**Quorum queue với `reject-publish` không phải giới hạn tuyệt đối byte-by-byte**: broker có thể chấp nhận vượt nhẹ do in-flight publishes trước khi các publishing channels nhận được tín hiệu limit. Vì vậy policy không thay cho disk alarm/headroom.

### 9.3. Ví dụ policy lab với reject-publish

Đối với queue có thể từ chối producer mới để giữ message cũ, ví dụ `orders.billing.q` ở vhost `/orders`:

```bash
# Đọc policies hiện tại trước, vì cùng một queue có thể chịu
# policy DLX/TTL quan trọng; không ghi đè bừa trong production.
rabbitmqctl list_policies -p /orders

# LAB: cap 256 MiB body bytes của queue, chọn reject-publish.
rabbitmqctl set_policy -p /orders backlog-guard \
  '^orders\.billing\.q$' \
  '{"max-length-bytes":268435456,"overflow":"reject-publish"}' \
  --apply-to queues

# Xác minh policy và queue bị ảnh hưởng.
rabbitmqctl list_policies -p /orders
rabbitmqctl list_queues -p /orders \
  name type messages_ready message_bytes_ready policy
```

**Không áp nguyên policy này cho production**:

1. 256 MiB chỉ để diễn tập, không phải capacity rule chung.
2. Nếu có policy khác áp lên cùng queue theo priority, phải xem **policy resolution** và operator policies. Không tự gỡ DLX/retry policy quan trọng.
3. `reject-publish` có thể trả `basic.nack` cho publish vào queue đã đầy; producer phải có publisher confirms và **durable outbox**.
4. Với publish route vào **nhiều queues**, một queue reject có thể làm publisher nhận NACK dù các queues khác đã nhận message. Retry cần idempotency tại từng consumer để tránh duplicate side effects.
5. Không đánh đồng mức body bytes capped với storage trên PVC — có thể vẫn đầy do WAL/metadata.

### 9.4. Khi nào dùng TTL?

`message-ttl` hữu ích nếu business event có **deadline cứng** và việc xử lý muộn không còn giá trị; ví dụ session hints/notifications có thể cho phép expire. Với đơn hàng/thanh toán cần xử lý chắc chắn, TTL không thay cho remediation và auditing.

```bash
# LAB: thông báo hết giá trị sau 1 giờ, có DLX đã tồn tại.
# Cần xác minh DLX exchange/bindings và retention DLQ trước.
rabbitmqctl set_policy -p /orders notifications-expiry \
  '^orders\.notifications\.q$' \
  '{"message-ttl":3600000,"dead-letter-exchange":"orders.dlx"}' \
  --apply-to queues
```

Thời gian TTL theo milliseconds. Sau expiry, message có thể **dead-letter** nếu DLX hoạt động, hoặc **bị loại** nếu không có đường đích. Queue-level TTL (`expires`) lại là thời gian **xóa cả queue khi không dùng**, không phải TTL cho từng message; đừng trộn hai khái niệm.

**Lưu ý:** TTL/expiry chưa đảm bảo filesystem free bytes nhảy lên ngay: message có thể phải đi qua queue khác, Raft log/segment còn chờ compaction hoặc message chưa đến lúc được loại theo semantics queue type/version.

### 9.5. DLQ là cơ chế cách ly lỗi, không phải bộ phận nén disk

Một dead-letter exchange thường gửi messages sang một hoặc nhiều DLQs. Khi nguồn `orders.billing.q` giảm 20 GiB message body rồi DLQ tăng tương ứng trên **cùng cluster**, tổng disk footprint có thể **không cải thiện**; thậm chí có thêm copy/metadata/replication.

Thiết kế DLQ cần:

- Owner/triage runbook; không tạo “kho rác” không ai xử lý.
- Retention rõ, có approval nếu xóa message thất bại lâu ngày.
- Alert trên DLQ Ready/bytes và **tuổi message lỗi lâu nhất**.
- Tool replay có hạn mức, giữ `eventId`, backoff, quarantine bad schema.
- Tách disk/cluster cho archive/quarantine có thể phù hợp nếu business và compliance cho phép; cần thiết kế transfer/confirm/retry rõ ràng.
- Không replay toàn bộ DLQ vào queue đang có backlog khi broker gần disk alarm.

### 9.6. Quorum queue at-least-once dead-lettering giữ dữ liệu nguồn lâu hơn

Với quorum queue, RabbitMQ có lựa chọn **at-least-once DLX transfer** để tăng độ an toàn khi gửi sang queue đích. Cơ chế này giữ message ở queue nguồn cho tới khi chuyển tiếp được xác nhận. Khi DLX destination không khả dụng hoặc đang đầy, message có thể **tiếp tục chiếm dung lượng ở nguồn**.

Để dùng semantics này cần tổ hợp policy hỗ trợ, bao gồm `dead-letter-strategy=at-least-once`, `overflow=reject-publish` và `dead-letter-exchange`; kiểm tra tài liệu phiên bản và các điều kiện khác. Chuyển tùy tiện `overflow` về `drop-head` có thể **thay đổi bảo đảm dead-letter delivery**, làm mất dữ liệu trong giai đoạn xấu. Không điều chỉnh DLX strategy chỉ để giải phóng vài GiB.

## 10. Quorum queues: WAL, segment files, compaction và replica placement

Quorum queues ghi nhận các operation (enqueue, ACK, delivery state...) vào **Raft write-ahead log** và segment files. Với queue ba members ở ba nodes, mỗi member có storage riêng. Độ trễ xác nhận/thu hồi dữ liệu chịu ảnh hưởng Raft replication, disk IOPS và trạng thái followers.

```mermaid
flowchart LR
    IN["Publish E1..E100"] --> L["Leader: Raft WAL"]
    L --> F1["Follower 1 WAL"]
    L --> F2["Follower 2 WAL"]
    L --> C["Raft commit / publisher confirm"]
    C --> ACK["Consumer delivery + ACK"]
    ACK --> M["Log entries obsolete"]
    M --> S["Snapshot/compaction"]
    S --> FREE["Filesystem space reclaimed<br/>không tức thì"]
```

### 10.1. WAL và segments chiếm disk khác queue body bytes

Quorum queue trên cùng RabbitMQ node dùng shared WAL cho operations; WAL được ghi disk và chuyển thành per-queue-member segment files theo cơ chế nội bộ. Khi ACK, log entries có thể trở thành **obsolete** nhưng file segment không lập tức biến mất. WAL write, snapshot, compaction và fragmentation khiến disk free và `message_bytes` biến động khác nhau.

Đừng xóa `raft` log/segment files bằng tay; có thể mất quorum và corruption. Đừng đổi `raft.wal_max_size_bytes` chỉ vì thấy WAL lớn khi chưa hiểu RAM requirement, flush frequency và impact lên disk I/O.

### 10.2. Chú ý cải tiến từ RabbitMQ 4.3

Theo tài liệu RabbitMQ hiện hành, từ **RabbitMQ 4.3**, quorum queues cải thiện log compaction (Ra v3) để thu hồi disk hiệu quả hơn khi:

- ACK không đúng thứ tự.
- Có một số messages bị giữ lâu hoặc delayed retry.
- Các consumers ACK với tốc độ khác nhau.

Trước cơ chế cải tiến, một số unacked messages nằm rải rác có thể giữ segments lâu hơn và khiến disk tăng nhiều. Từ 4.3, minor compaction xóa segments không còn live entries; major compaction gom các segments còn thưa live entries theo lịch nền. **Cải thiện không đồng nghĩa luôn thu hồi ngay sau ACK**.

Nếu cụm chạy RabbitMQ 4.1/4.2, không mặc định có hành vi 4.3. Khi lên kế hoạch upgrade nhằm cải thiện compaction, làm đúng supported upgrade path, backup/replay plan và kiểm tra feature compatibility.

### 10.3. Khi disk chưa giảm sau khi queue đã drain

Đừng vội báo “RabbitMQ memory leak trên disk”. Kiểm tra:

1. Queue đã giảm cả **Ready lẫn Unacked** hay mới chỉ Ready?
2. Retry/DLQ còn giữ copies không, kể cả at-least-once DLX pending?
3. Có queue quorum members khác trên cùng node vẫn tăng không?
4. Các segment còn chờ compaction/snapshot, Raft follower lag không?
5. Có process khác (logs, crash dumps, other queues, backups) chiếm filesystem không?
6. Độ trễ disk/compaction đang bị IOPS bão hòa không?
7. Có series version-specific metrics đáng tin cho Raft/WAL không?

**Can thiệp an toàn:** dừng/rate-limit ingress mới, giảm traffic bulk, tăng node storage/IOPS theo kế hoạch, theo dõi compaction và sự phục hồi queue. Không restart hàng loạt RabbitMQ nodes, không xóa WAL files và không kill queue processes để “ép giải phóng”.

### 10.4. Quorum majority quan trọng khi tăng/giảm capacity

Nếu chỉ một node mất disk, RabbitMQ cluster có thể vẫn có hai node khỏe; nhưng disk alarm vẫn có thể block publishers cluster-wide. Xóa node có disk đầy ra khỏi cluster **không phải** biện pháp mặc định: một số quorum queues có thể mất majority nếu node đó là thành viên thiết yếu. Kiểm tra queue membership/leader, `rabbitmq-queues quorum_status` và network/storage trước mọi scale/drain.

## 11. Mở rộng storage và capacity một cách an toàn

Tăng dung lượng thường là biện pháp tạm thời cần thiết để mua thời gian, nhưng không thay thế khắc phục nguyên nhân backlog. Hai dạng capacity phải tách:

1. **Space capacity:** thêm bytes để tránh disk alarm.
2. **Performance capacity:** nâng IOPS/throughput/latency của volume để ACK/compaction theo kịp.

Một volume 1 TiB với IOPS quá thấp vẫn có thể làm publisher confirm p99 tăng và queue backlog lớn; ngược lại volume 100 GiB tốc độ cao vẫn có thể đầy sau một đợt backfill.

### 11.1. Bare metal / VM

Checklist trước khi tăng disk:

- Xác định **filesystem thật** chứa RabbitMQ data directory; xem `rabbitmq-diagnostics status` và mount configuration.
- Xác nhận storage backend có thể tăng volume online hay cần maintenance/restart.
- Kiểm tra filesystem có hỗ trợ online resize và inode limits không.
- Không đổi disk mount path hay copy `Mnesia/Raft` data sang chỗ khác khi broker đang chạy mà chưa có quy trình được xác minh.
- Đảm bảo mỗi RabbitMQ node có **data directory riêng**; không chia sẻ một writable directory giữa hai nodes.
- Sau resize, kiểm tra `df`, disk latency và trạng thái alarm từ mỗi node.

### 11.2. Kubernetes StatefulSet / RabbitMQ Cluster Operator

Với RabbitMQ Pods có PVC, cần:

1. Xác định **PVC nào thuộc node nào** và StorageClass/CSI có `allowVolumeExpansion` hay không.
2. Xem PVC size, filesystem size trong Pod và cloud volume capacity; ba giá trị có thể cập nhật **khác thời điểm**.
3. Thực hiện thay đổi theo cơ chế Operator/StorageClass được hỗ trợ; một số trường PVC template hoặc StorageClass **không sửa trực tiếp in-place** được.
4. Trong quá trình volume/filesystem resize, giữ node/quorum availability và PDB; một số CSI driver yêu cầu remount/restart Pod.
5. Không xóa PVC để buộc claim mới nhận size lớn hơn; có thể làm **mất dữ liệu**.
6. Sau resize, xác nhận `df -h` trong từng Pod và RabbitMQ disk alarm cleared, không chỉ `kubectl get pvc` báo size mới.

```bash
# Chỉ kiểm tra trong namespace lab, không tự thay PVC production.
kubectl -n messaging get pvc -o wide
kubectl -n messaging get statefulsets,pods -o wide
kubectl -n messaging exec orders-rmq-server-0 -- \
  df -h /var/lib/rabbitmq
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
```

### 11.3. Một storage node nhiều dữ liệu có thể thành điểm nghẽn

Ngay cả khi thêm một RabbitMQ node với PVC mới, **các quorum queues đang có có thể chưa tự chuyển hoặc thêm members** tới node mới. Capacity growth cần xem queue leadership/member placement và semantics auto-rebalance/quorum membership theo version; không suy rằng thêm node là disk load được chia đều lập tức.

**Không scale down node có disk đầy rồi bỏ PVC** khi queue members chưa được di chuyển an toàn. Điều này có thể làm mất majority/leader và biến disk incident thành outage dữ liệu.

### 11.4. Đặt ngưỡng disk_free_limit sau khi resize

Sau khi storage được mở rộng, vẫn cần ngưỡng disk alarm hợp lý cho **new peak write rate** và **recovery window**. Không đặt cố định `disk_free_limit=1GB` trên volume lớn chỉ vì “còn nhiều chỗ”. Nên ghi ngưỡng vào source-of-truth (GitOps, config, Helm/Operator) và giữ alarm thresholds sớm hơn ngưỡng broker.

## 12. Runbook bốn mức: cảnh báo sớm, sát alarm, đang alarm, đầy disk

Runbook phải ưu tiên **không mất dữ liệu và khôi phục nhận message**. Ngưỡng theo thời gian dưới đây là **ví dụ**; mỗi hệ thống cần điều chỉnh theo RTO, khả năng resize storage, workload và độ trễ xác nhận của RabbitMQ.

| Trạng thái | Tín hiệu minh họa | Mục tiêu |
| --- | --- | --- |
| **Mức 0 — Healthy** | Headroom đủ vượt peak demand, queues drain đúng SLO | Theo dõi trend, capacity forecast |
| **Mức 1 — Warning** | Dự báo chạm safety reserve trong 6 giờ, Ready tăng | Ngăn nguồn tăng tồn, điều tra root cause |
| **Mức 2 — Critical/pre-alarm** | Dự báo chạm `disk_free_limit` trong 1–2 giờ hoặc còn rất ít safety headroom | Rate-limit/stop bulk ingress, tăng drain, chuẩn bị resize |
| **Mức 3 — Disk alarm active** | `rabbitmq-diagnostics alarms` báo disk alarm; publishers blocked | Giữ consumer-only traffic, phục hồi disk headroom an toàn |
| **Mức 4 — Filesystem full** | `df` gần/đúng 100%, node I/O lỗi, broker có thể crash | Incident commander, storage-level recovery, data safety |

### 12.1. Mức 1: nhận cảnh báo khi còn đủ thời gian

1. **Xác minh** node, đúng filesystem và ngưỡng `disk_free_limit`.
2. Đo free bytes theo 5m/30m/24h, tính burn rate và time-to-safety.
3. Đọc top queues theo `message_bytes_ready`/`messages_ready`, kiểm tra DLQ và quorum members nằm trên node đó.
4. Kiểm tra consumer count/ACK rate, handler p95/p99, DB/API health và retry redelivery.
5. Tạm dừng backfill không quan trọng, giảm producer ingest nếu tốc độ ACK thấp hơn enqueue.
6. Đặt owner/escalation và yêu cầu storage resize nếu headroom không đủ cho recovery time.
7. Theo dõi queue bytes **và** actual disk free để phân biệt backlog tăng với file/log khác tăng.

### 12.2. Mức 2: áp lực cao, sắp chạm alarm

1. **Giữ outbox/source replay** và hạ tốc producer bằng rate limit/circuit breaker.
2. Không tiếp tục import dữ liệu không cấp thiết; tách publish bulk khỏi realtime nếu có kiến trúc cho phép.
3. Bảo đảm consumers còn chạy ở connections riêng và downstream capacity ổn định.
4. Kiểm tra DLQ/poison retry loops để chặn lưu lượng vòng lặp đang ghi disk.
5. Kiểm tra queue quorum status/leader/replicas trước khi đụng cluster pods/nodes.
6. Chuẩn bị mở rộng volume/IOPS theo runbook; tránh rolling restart đồng thời.
7. Theo dõi free disk mỗi phút và gửi tiến độ cùng dự báo trong incident channel.

### 12.3. Mức 3: disk alarm đã kích hoạt

Khi disk alarm active, publisher có thể timeout vì blocked TCP/connection. **Không** làm những việc sau: hạ `disk_free_limit` để unblock, tăng batch/in-flight buffer đến vô hạn, cắt publishers bằng shutdown không lưu outbox, hoặc xóa message/PVC.

Hướng phục hồi an toàn:

1. **Xác nhận alarm và nguồn áp lực:**

   ```bash
   rabbitmq-diagnostics alarms
   rabbitmqctl list_connections name state
   rabbitmqctl list_queues -p / \
     name type messages_ready messages_unacknowledged \
     message_bytes_ready message_bytes_unacknowledged
   ```

2. Pause upstream/backfill không cấp thiết, giữ event ở outbox/ingestion source. Nếu producers bị block, không tăng số threads/retries chỉ để vượt timeout.
3. Cho **consumer-only connections** tiếp tục drain đúng nghiệp vụ; kiểm tra DB và DLQ. Đừng dùng auto-ack “xả” nếu message phải được xử lý.
4. Nếu là storage thật sự thiếu, tăng volume theo cơ chế an toàn; nếu là disk ngoài RabbitMQ (logs) chiếm chỗ, dùng **log rotation/truncation đã được phê duyệt** cho files ngoài RabbitMQ data store. Không xóa Raft segments.
5. Chờ broker nhận thấy free bytes **vượt ngưỡng**, xác minh alarm cleared và connection.unblocked. Broker có thể cần thời gian cập nhật free disk/compaction.
6. Khi publisher trở lại, **ramp up chậm**, reconcile confirms/UNKNOWN attempts trong outbox. Không replay hàng triệu events cùng lúc.
7. Xác minh Ready/Unacked/Total, DLQ, ACK rate, disk burn rate, quorum and business SLO.

**Quan trọng:** log rotation cần xác định file nào là application logs và có thể rotate theo cơ chế hệ thống; trên volume gần full, copy+truncate hoặc compression có thể cần thêm space/IOPS, phải theo quy trình phù hợp. Không chạy tùy tiện `rm -rf` trên `/var/lib/rabbitmq`.

### 12.4. Mức 4: filesystem thực sự full

Nếu free bytes đã bằng 0:

- RabbitMQ có thể không ghi được metadata/log, restart thất bại hoặc gặp lỗi I/O.
- Kế hoạch phải ưu tiên tạo **dung lượng trống thực** qua storage expansion hoặc xử lý file ngoài RabbitMQ đã xác minh.
- Không reset database/`force_reset` hoặc xóa quorum segments để khởi động nhanh.
- Không khởi động lại mọi cluster nodes; nếu quorum queue mất majority, phải xử lý theo runbook recovery chuyên biệt.
- Thu thập logs/metrics/status **có giới hạn** để không tạo thêm nhiều ghi disk; incident commander quyết định thông tin tối thiểu.
- Sau khi ổn định, đối soát publisher confirms, consumer idempotency và các queue/metadata bị ảnh hưởng.

### 12.5. Kết thúc sự cố chỉ khi đạt đủ ba điều kiện

Một incident disk đầy chỉ được đóng khi:

1. **Khả dụng:** disk alarm cleared, queue leader/quorum healthy, clients có publish confirms và consumers hoạt động.
2. **Dung lượng:** disk free/headroom tăng hoặc tốc độ tiêu thụ đã ổn định, có capacity plan tránh tái phát.
3. **Toàn vẹn nghiệp vụ:** outbox/inbox event IDs đối soát được; DLQ/errors được xử lý; không có event thiếu, hoặc đã có báo cáo mất dữ liệu/chấp nhận rủi ro rõ ràng.

## 13. Java Client: phản ứng connection.blocked mà không mất messages

RabbitMQ AMQP extension có `connection.blocked` và `connection.unblocked` để thông báo các resource alarms. Java Client hỗ trợ `BlockedListener` gắn vào `Connection`. Code bên dưới minh họa **tín hiệu điều khiển publisher dispatch**, không tự giải quyết toàn bộ durable outbox.

### 13.1. Listener trạng thái blocked

```java
package com.example.rabbitmq.capacity;

import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class PublisherBlockState {
    private final AtomicBoolean blocked = new AtomicBoolean(false);

    public void register(Connection connection) {
        connection.addBlockedListener(new BlockedListener() {
            @Override
            public void handleBlocked(String reason)
                    throws IOException {
                blocked.set(true);
                // Tăng metric/log CHỈ để quan sát,
                // không ghi DB blocking trong callback.
                System.err.println(
                        "RabbitMQ publishing blocked: " + reason);
            }

            @Override
            public void handleUnblocked() throws IOException {
                blocked.set(false);
                System.out.println(
                        "RabbitMQ publishing unblocked");
            }
        });
    }

    public boolean canDispatch() {
        return !blocked.get();
    }
}
```

### 13.2. Outbox dispatcher với giới hạn số publisher confirms đang chờ

```java
package com.example.rabbitmq.capacity;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;

public final class BoundedConfirmSender {
    private final PublisherBlockState blockState;
    private final Semaphore inFlight = new Semaphore(200);
    private final ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();
    private final ConcurrentLinkedQueue<Settlement> completions =
            new ConcurrentLinkedQueue<>();

    public enum Result { ACK, NACK, UNKNOWN }
    public record Settlement(String eventId, Result result) {}

    public BoundedConfirmSender(PublisherBlockState blockState) {
        this.blockState = blockState;
    }

    public void configureNewChannel(Channel channel) throws Exception {
        channel.confirmSelect();
        channel.addConfirmListener(
                (tag, multiple) -> settle(tag, multiple, Result.ACK),
                (tag, multiple) -> settle(tag, multiple, Result.NACK));
    }

    // Chỉ MỘT publishing thread gọi tryPublish trên channel này.
    public boolean tryPublish(
            Channel channel,
            String exchange,
            String key,
            String eventId,
            String json) throws Exception {

        // Phải có outbox bền vững; false = chưa thử gửi.
        if (!blockState.canDispatch()) {
            return false;
        }
        if (!inFlight.tryAcquire()) {
            return false;
        }

        long seq = channel.getNextPublishSeqNo();
        pending.put(seq, eventId);
        try {
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .contentType("application/json")
                            .deliveryMode(2)
                            .build();
            channel.basicPublish(
                    exchange, key, true, props,
                    json.getBytes(StandardCharsets.UTF_8));
            // true: ĐÃ THỬ publish; không phải confirmed/processed.
            return true;
        }
        catch (Exception ex) {
            // Có thể broker đã nhận publish nhưng client chưa thấy:
            // UNKNOWN, giữ event trong outbox để retry cùng eventId.
            if (pending.remove(seq) != null) {
                completions.add(new Settlement(eventId, Result.UNKNOWN));
                inFlight.release();
            }
            throw ex;
        }
    }

    private void settle(long tag, boolean multiple, Result result) {
        if (multiple) {
            var snapshot = new ArrayList<>(
                    pending.headMap(tag, true).entrySet());
            for (Map.Entry<Long, String> item : snapshot) {
                if (pending.remove(item.getKey(), item.getValue())) {
                    completions.add(
                            new Settlement(item.getValue(), result));
                    inFlight.release();
                }
            }
        }
        else {
            String eventId = pending.remove(tag);
            if (eventId != null) {
                completions.add(new Settlement(eventId, result));
                inFlight.release();
            }
        }
    }

    // Gọi khi channel mất (qua shutdown listener bên ngoài).
    public void channelClosed() {
        settle(Long.MAX_VALUE, true, Result.UNKNOWN);
        // Channel MỚI phải dùng sender/mapping mới.
    }

    // Outbox settlement worker gọi method này ngoài I/O callback.
    public Settlement poll() {
        return completions.poll();
    }
}
```

Ví dụ giữ semaphore permit **tới khi** ACK/NACK/UNKNOWN settled; điều đó khác với release ngay sau `basicPublish`, vốn không giúp giới hạn outstanding confirms. Tuy nhiên đây vẫn chỉ là **core mechanism demo**:

1. Kiểm tra `canDispatch` trước publish không đảm bảo broker vẫn unblocked khi frame được gửi; `basicPublish` vẫn có thể block trên network/socket.
2. `ConcurrentLinkedQueue` của demo không bounded; production cần **bounded completion queue** hoặc durable result handoff và xử lý full queue mà không làm mất settlement.
3. Với `mandatory=true` phải xử lý **`basic.return`** và correlate theo event/attempt: confirm ACK của một returned publish vẫn **không phải routed successfully**.
4. Khi channel/connection đóng, gọi `channelClosed` và tạo **sender mapping/channel mới**. Nếu callback đến đua với shutdown, chỉ settle mỗi sequence một lần; code mẫu dùng conditional remove.
5. Khi timeout confirm nhưng channel vẫn mở, phải có watchdog deadline/attempt tracking để settle các sequence stuck thành UNKNOWN. `channelClosed` chỉ xử lý một kiểu lỗi.
6. Khi channel sequence thay đổi, không trộn các pending maps giữa channel cũ và mới. Một publishing thread sở hữu một channel.
7. Bổ sung **byte in-flight budget** ngoài semaphore count vì một publish 1 MiB và 1 KiB có chi phí khác nhau.
8. Dispatcher/settlement worker chịu trách nhiệm ghi trạng thái durable outbox, backoff, metrics; không làm blocking JDBC hoặc retry publish trực tiếp trong Java Client confirm callback.

Chỉ đánh dấu outbox CONFIRMED khi **ACK và không bị mandatory return**; nếu kết quả chưa xác định thì giữ UNKNOWN/retry theo `eventId`. `BlockedListener` không tự mang lại at-least-once reliable publishing.

### 13.3. Tránh block callback thread

`handleBlocked`/`handleUnblocked` nên chỉ cập nhật `AtomicBoolean`, counter hoặc nonblocking event queue. Không nên gọi JDBC, chờ locks, sleep dài hoặc publish AMQP trong callback. Khi blocked lâu, ứng dụng phải xử lý **đầu vào ở tầng business** (như API trả 429 hoặc lưu vào outbox) thay vì chờ vô hạn gây cạn servlet threads.

### 13.4. Vì sao client retry cần `eventId` bất biến?

```text
Event evt-901: outbox PENDING
  attempt-1 -> RabbitMQ nhận, confirm lost -> UNKNOWN
  attempt-2 -> RabbitMQ nhận, confirm ACK

Consumer có thể nhận hai physical deliveries cùng evt-901.
Chỉ unique key evt-901 trong inbox/transaction đảm bảo
side effect nghiệp vụ không bị chạy hai lần.
```

Đừng dùng delivery tag hay publisher seqNo thay thế eventId. Chúng có phạm vi channel/attempt và thay đổi sau reconnect.

## 14. Spring Boot / Spring AMQP: giữ consumer tiến triển và publisher có backpressure

### 14.1. Cấu hình producer/consumer có kiểm soát

Với Spring Boot tích hợp RabbitMQ AMQP 0-9-1:

```yaml
spring:
  rabbitmq:
    addresses: localhost:5672
    username: ${RABBITMQ_APP_USERNAME}
    password: ${RABBITMQ_APP_PASSWORD}
    virtual-host: /orders
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
```

**Cấu hình này chỉ mang tính minh họa** cho lab có user/vhost/queue tồn tại. Khi bật TLS, phải cấu hình SSL/certificate verification theo bản Spring Boot đang dùng. `publisher-confirm-type: correlated` và `publisher-returns: true` cần callback/future handling ở ứng dụng, không tự lưu durable outbox.

Ngưỡng prefetch/concurrency ở trên là **điểm bắt đầu để đo**, không phải mặc định production. Prefetch quá lớn làm Unacked tăng trong khi Ready giảm mà business throughput không cải thiện.

### 14.2. Gửi một publish attempt với CorrelationData

```java
package com.example.orders;

import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderOutboxPublisher {
    private final RabbitTemplate rabbit;

    public OrderOutboxPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public CorrelationData dispatchAttempt(
            String eventId, String json) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        var correlation = new CorrelationData(attemptId);

        rabbit.convertAndSend(
                "orders.events", "order.created.v1",
                json, correlation);
        // ĐÃ thử gửi: không xóa outbox record ở đây.
        return correlation;
    }
}
```

Ở tầng ứng dụng cần thêm `ConfirmCallback` hoặc `CorrelationData.getFuture()` và `ReturnsCallback`; kết quả gồm **ACK, NACK, returned, UNKNOWN**. Không đánh dấu `CONFIRMED` nếu RabbitMQ báo basic.return (unroutable). Đừng xử lý DB blocking trong callback; đưa kết quả sang settlement worker durable.

Khi disk alarm, Spring AMQP có thể báo blocked connection qua client/connection lifecycle, nhưng **publisher still needs backpressure**: hạn chế dispatch/concurrency, theo dõi pending confirms, giữ events ở outbox. Một callback/future timeout **không** chứng minh broker chưa nhận message.

### 14.3. Consumer manual ACK sau business commit

```java
package com.example.billing;

import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingQueueListener {
    private final BillingService service;

    public BillingQueueListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.billing.q", ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            // processOnce: commit DB transaction/inbox theo eventId
            // trước khi trả về; xử lý trùng phải idempotent.
            service.processOnce(eventId, message.getBody());
        }
        catch (NonRetryableEventException invalid) {
            // Chỉ an toàn nếu queue đã có DLX/quarantine.
            channel.basicReject(tag, false);
            return;
        }
        catch (Exception transientError) {
            // Không hot requeue trực tiếp.
            // NACK false -> DLX đã cấu hình sang retry/DLQ.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK nằm ngoài try xử lý nghiệp vụ: nếu IO lỗi trong ACK,
        // đừng bắt rồi gửi NACK lần hai cho cùng delivery tag.
        channel.basicAck(tag, false);
    }
}
```

Ví dụ cần hai thành phần do ứng dụng triển khai: `BillingService.processOnce(String eventId, byte[] body)` và `NonRetryableEventException`. Đây là skeleton lifecycle ACK, **không phải** bản production đầy đủ. Để tránh xử lý trùng, `processOnce` phải:

1. Kiểm tra `eventId` hợp lệ và schema/version body.
2. Ghi **inbox/unique constraint** và side effect trong cùng transaction nếu có thể.
3. Commit thành công rồi mới trả về; khi retry lại event ID cũ phải không tạo side effect thứ hai.
4. Phân loại non-retryable và transient failures; dùng DLX/TTL retry topology có **giới hạn số attempts**, không requeue nóng.
5. Có DLQ/owner/runbook. Nếu thiếu DLX, `basicReject` hoặc `basicNack(..., false, false)` có thể **làm mất message**, không phải retry an toàn.

**Đặc biệt:** khi handler DB chậm, đừng tăng concurrency lên 100 chỉ để “xả queue”; có thể bão hòa DB pool, làm thất bại nhiều message hơn và chiếm thêm disk cho retries.

Nếu `basicAck` thất bại do channel/connection lỗi sau DB commit, trạng thái delivery có thể **UNKNOWN**, broker có thể giao lại sau reconnect. Unique key/inbox theo `eventId` là điều kiện bắt buộc; không cố gửi thêm `basicNack` trên channel đang lỗi vì dễ xử lý sai delivery tag.

### 14.4. Application metrics bổ sung cho RabbitMQ disk metrics

| App metric gợi ý | Ý nghĩa | Nhận xét |
| --- | --- | --- |
| `app_outbox_pending_total` | Event chưa được confirm/route | Gauge, không phải RabbitMQ builtin |
| `app_outbox_oldest_pending_age_seconds` | Tuổi event còn trong source outbox | Dùng để đo lag trước producer |
| `app_publisher_blocked` | Boolean 0/1 theo connection publish | Kết hợp broker disk/memory alarms |
| `app_publisher_confirm_latency_seconds` | Histogram confirm p95/p99 | Phân biệt network/Raft/flow |
| `app_consumer_processing_seconds` | Histogram handler p95/p99 | Tìm DB/API bottleneck |
| `app_business_events_committed_total` | Counter nghiệp vụ commit thành công | Không bằng broker ACK total nếu có duplicate |
| `app_retry_attempts_total` | Retry events theo reason | Label reason giới hạn, tránh cardinality |

Các tên `app_*` là **đề xuất**, không tự có trong Spring Boot. Dùng Micrometer/Actuator `/actuator/prometheus` hoặc hệ thống metric tương đương; **không dùng eventId/orderId làm Prometheus labels**. Đo oldest pending age qua DB/outbox thay vì coi age của queue head là age business event trong mọi queue type.

## 15. Bài toán sizing đầy đủ: từ message backlog tới quyết định tăng storage

### Bối cảnh

Đơn hàng có hai queues, một `orders.billing.q` (quorum 3 members) và một `orders.audit.q`, cùng consume event nguồn. Hệ thống nhận một đợt traffic tăng đột ngột:

```text
orders.billing.q:
  ingress   = 120 msg/s
  committed =  90 msg/s
  avg body  =  32 KiB
  backlog growth  = 30 msg/s ≈ 3.30 GiB body/hour

RabbitMQ node có free disk = 12 GiB
  disk_free_limit        = 4 GiB
  extra ops reserve     = 2 GiB
  safe headroom         = 6 GiB
```

**Kết luận từ queue-side:** nếu tốc độ như vậy kéo dài 3 giờ, riêng body bytes còn chờ có thể tăng thêm gần **9,9 GiB ở mỗi queue member** (nếu membership/placement tương ứng). Nhưng bạn vẫn chưa có tốc độ giảm `df` thực vì WAL/compaction và các queues khác.

### Hai phương án so sánh

| Hành động | Thông lượng / Headroom | Rủi ro |
| --- | --- | --- |
| A: chỉ tăng publisher batch size | Có thể gửi nhanh hơn trong lúc consumer vẫn chỉ xử lý 90/s | Backlog tăng nhanh hơn, alarm sớm hơn |
| B: pause backfill 60 msg/s và sửa DB bottleneck để consumer đạt 110/s | Ingress còn 60/s, consumer có thể drain ~50/s | Cần xác minh DB headroom/transaction quality |
| C: tăng PVC từ 100Gi lên 200Gi | Có thêm thời gian ứng phó nếu resize đúng | Không sửa consumer bottleneck, storage cost |
| D: đặt `max-length-bytes` `drop-head` | Ready có thể giảm nhanh | Mất nghiệp vụ nếu không có DLX/approval |
| E: `reject-publish` + durable outbox | Queue cap giúp giảm pressure, upstream chịu backlog | Outbox disk/DB cũng cần capacity monitoring |
| F: chuyển message từ billing queue sang DLQ cùng cluster | Source Ready giảm | Tổng storage có thể chưa giảm, thậm chí tốn thêm replication |

**Quyết định tốt** thường kết hợp B + C khi cần, cùng E nếu nghiệp vụ cho phép reject/throttle. Không dùng D hoặc F như “phương pháp dọn ổ” khi chưa có kế hoạch bảo toàn message.

### Tính thời gian drain sau khi đã sửa nguyên nhân

Giả sử sau khắc phục consumer xử lý 160 msg/s, incoming ổn định 100 msg/s và Ready=36.000:

\[
T_{\text{drain}} \approx
\frac{36\,000}{160-100}=
600\text{ s}=10\text{ phút}
\]

Con số là ước tính message-count, không phải bảo đảm disk free sẽ tăng hoàn toàn sau 10 phút. Requeue, duplicates, DLX, quorum log compaction và lưu lượng thực tế có thể làm sai khác; **đo lại** sau mỗi mốc.

### Lập kế hoạch theo failure scenarios

Ngoài steady-state, phải tính:

- Một consumer group ngừng **60 phút** vào ngày peak.
- Một AZ/node mất khiến quorum leaders đổi và disk pressure tập trung khác.
- Một phiên backfill lớn chạy đồng thời with online traffic.
- DLQ bùng lên do external API outage, messages không xử lý được.
- Quorum compaction chậm hơn lịch do volume IOPS bão hòa.
- PVC resize cần maintenance hoặc trễ do CSI/cloud quota.

Không lấy một lần đo 15 phút yên ắng rồi suy toàn bộ năm.

## 16. Kiểm thử tính toán time-to-safety bằng Java/JUnit

Phần tính capacity forecast có thể kiểm thử **độc lập với RabbitMQ**. Khi triển khai thật, input `free`/`limit` lấy từ broker metrics, `reserve` từ capacity policy và `burn rate` từ Prometheus. Tránh code chia cho 0 hoặc hiển thị âm như một thời gian hợp lệ.

### 16.1. Hàm tính đơn giản

```java
package com.example.rabbitmq.capacity;

import java.util.OptionalDouble;

public final class DiskForecast {
    private DiskForecast() {}

    /**
     * @return estimated seconds until free reaches limit+reserve.
     *         Empty if burnRate <= 0, because a time-to-threshold
     *         cannot be forecast using a non-decreasing-free trend.
     */
    public static OptionalDouble secondsUntilSafety(
            long freeBytes,
            long limitBytes,
            long reserveBytes,
            double burnBytesPerSecond) {

        if (freeBytes < 0 || limitBytes < 0 || reserveBytes < 0
                || Double.isNaN(burnBytesPerSecond)
                || Double.isInfinite(burnBytesPerSecond)) {
            throw new IllegalArgumentException("Invalid disk metrics");
        }

        long safeHeadroom = Math.max(
                0L, freeBytes - limitBytes - reserveBytes);
        if (safeHeadroom == 0L) {
            return OptionalDouble.of(0.0);
        }
        if (burnBytesPerSecond <= 0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(
                safeHeadroom / burnBytesPerSecond);
    }
}
```

Input ở đây là **bytes/SI or binary units as long values**, không phải strings `12GB`. Với số lượng trong phạm vi long/volume thực tế, phép tính đủ để minh họa; nếu cần quy mô rất lớn hãy tránh overflow/sai đơn vị.

### 16.2. JUnit 5 tests

```java
package com.example.rabbitmq.capacity;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.OptionalDouble;
import org.junit.jupiter.api.Test;

class DiskForecastTest {
    private static final long GIB = 1024L * 1024 * 1024;

    @Test
    void calculatesSixHoursToSafetyReserve() {
        OptionalDouble result = DiskForecast.secondsUntilSafety(
                12 * GIB, 4 * GIB, 2 * GIB, GIB / 3600.0);
        assertEquals(21_600.0, result.orElseThrow(), 0.0001);
    }

    @Test
    void alreadyBelowReserveReturnsZeroSeconds() {
        OptionalDouble result = DiskForecast.secondsUntilSafety(
                5 * GIB, 4 * GIB, 2 * GIB, GIB / 3600.0);
        assertEquals(0.0, result.orElseThrow());
    }

    @Test
    void noConsumptionTrendMeansNoFiniteForecast() {
        OptionalDouble result = DiskForecast.secondsUntilSafety(
                12 * GIB, 4 * GIB, 2 * GIB, -100.0);
        assertTrue(result.isEmpty());
    }
}
```

**Không coi JUnit PASS là bằng chứng capacity plan đã đúng.** Phần khó là ước lượng `burnBytesPerSecond` theo burst/retention/reclaim và xác minh filesystem của **đúng node**. Khi disk free tăng/giảm bậc thang vì compaction, time-to-safety dự báo tuyến tính chỉ để kích hoạt điều tra, không thay cho SLO và incident response.

## 17. Bài thực hành: disk capacity và xử lý backlog an toàn

**Phạm vi phòng lab:** dùng RabbitMQ/VM/containers/Kubernetes namespace riêng với storage có thể khôi phục, dữ liệu giả, không có producers thật. Những bài làm phát alarm cần quyền thay đổi broker node **lab**, có monitoring, cấu hình gốc được ghi lại và rollback trước khi kết thúc. Không stress disk hệ thống dùng chung hoặc cluster production.

### Bài 1 — Đọc đủ bốn loại dung lượng

Chạy `rabbitmq-diagnostics status`, `rabbitmq-diagnostics alarms`, `df -h` và `rabbitmqctl list_queues` trên RabbitMQ lab. Ghi lại:

- Tổng/free filesystem bytes và inode usage.
- `disk_free_limit` hiện tại và trạng thái disk alarm.
- Queue Ready/Unacked/Total.
- `message_bytes_ready` và `message_bytes_unacknowledged`.

**PASS:** giải thích vì sao tổng `message_bytes` các queue không nhất thiết bằng `df` disk used.

### Bài 2 — Giả lập backlog do consumer downtime

Tạo queue test durable, publish 500 events có stable eventId và publisher confirms, chưa start consumer. Quan sát Ready/Total, bytes và disk free; start consumer manual ACK rồi đo throughput và lag.

**PASS:** Ready tăng khi không consumer, giảm khi ACK; không kết luận disk free đã tăng ngay sau ACK.

### Bài 3 — Nhận biết Unacked bị kẹt

Dùng consumer `prefetch=50`, nhận 50 messages nhưng giữ chưa ACK; quan sát Unacked≈50, Ready giảm, Total gần như không đổi. Sau đó ACK lần lượt; kiểm tra ACK counter và body bytes.

**PASS:** không nhầm Ready=0 với queue đã xử lý xong khi Unacked>0.

### Bài 4 — Dự báo time-to-safety từ samples

Thu free disk 6 lần cách nhau 5 phút trên lab (không cần đẩy full disk). Tính `g` theo xu hướng, `H_safe` và thời gian tới safety reserve. Thay đổi ingress/consumer, đo lại và so sánh dự báo.

**PASS:** nêu được đơn vị bytes/s vs MiB/s, giới hạn ngoại suy tuyến tính và dữ liệu cần bổ sung.

### Bài 5 — Cấu hình disk alarm bằng ngưỡng cao trên lab cô lập

Không viết đầy volume. Thay vào đó:

1. **Ghi lại chính xác `disk_free_limit` ban đầu** của node lab.
2. Đo filesystem free thực, ví dụ dưới 100 GiB.
3. Chỉ trên RabbitMQ **lab cô lập**, nâng ngưỡng lên **lớn hơn free hiện tại** để kích hoạt alarm:

   ```bash
   # LAB ONLY. Dùng khi free disk lab thật sự < 100GB.
   rabbitmqctl set_disk_free_limit 100GB
   rabbitmq-diagnostics alarms
   rabbitmqctl list_connections name state
   ```

4. Quan sát publisher `connection.blocked`, consumer-only connection tiếp tục nhận/ACK.
5. **Khôi phục đúng giá trị ban đầu** (không cứng hóa `1GB` nếu ngưỡng gốc khác) bằng `rabbitmqctl set_disk_free_limit <original-value>`.
6. Xác nhận alarm clear và `connection.unblocked`; kiểm tra không còn event UNKNOWN trong outbox.

**PASS:** làm broker bảo vệ disk mà không thực sự đầy volume; phân biệt runtime override với persistent config.

### Bài 6 — Disk alarm trên cluster ba nodes

Trong **cluster lab ba node**, chỉ tăng disk threshold tại **một node** để kích hoạt cluster-wide resource alarm. Quan sát publishing connections tới nodes khác cũng có thể blocked. Sau đó reset ngưỡng chính xác, xác nhận mọi node cùng hết alarm.

**PASS:** giải thích vì sao disk capacity planning phải theo node yếu nhất, không dùng average free space cluster. Không chạy trên cluster dùng chung.

### Bài 7 — Producer Java nhận blocked/unblocked

Gắn `PublisherBlockState` ở mục 13 vào producer lab. Dùng disk alarm giả lập ở bài 5. Kiểm tra metric blocked, dispatcher pause, outbox pending giữ bền, rồi ramp-up chậm sau unblocked.

**PASS:** publisher không retry nóng/cấp phát bộ nhớ vô hạn, không đánh dấu sent trước confirm.

### Bài 8 — Publisher confirms UNKNOWN

Trong broker lab, publish với confirms và gián đoạn connection ngay sau một attempt. Đánh dấu attempt chưa settle là UNKNOWN, retry cùng business eventId từ outbox và kiểm tra consumer inbox unique constraint.

**PASS:** có thể có duplicate deliveries nhưng **không có duplicate business side effect**.

### Bài 9 — So sánh overflow drop-head và reject-publish

Tạo hai queues test độc lập với `max-length=10`; một queue dùng `drop-head`, queue còn lại dùng `reject-publish`. Publish quá hạn mức, đo Ready/returns/NACK/possible DLQ.

**PASS:** phân biệt được mất message cũ với từ chối message mới; giải thích vì sao policy không đủ bảo vệ disk khi nhiều Unacked hoặc quorum logs.

### Bài 10 — TTL và DLX có làm giảm disk toàn cluster?

Trên lab, cấu hình queue test message TTL và DLX/queue đích, để messages expire khi không có consumer. Đo body bytes và actual filesystem free trước/sau.

**PASS:** thấy queue nguồn giảm nhưng queue đích tăng; không kết luận tổng storage giảm, lưu lại `x-death` reason và retention policy.

### Bài 11 — Quorum queue compaction delay

Tạo quorum queue 3 members trong **cluster lab thực sự ba node**. Publish nhiều messages vừa đủ để có segments; ACK một phần, giữ một số messages unacked, sau đó ACK hết. Đo queue Total và `df` từng node theo thời gian.

**PASS:** hiểu disk reclaim có thể xảy ra trễ hoặc theo đợt, và phiên bản RabbitMQ 4.3+ có cải tiến compaction khác 4.1/4.2.

### Bài 12 — DLQ tăng khi poison events

Tạo Retry → DLQ topology lab có giới hạn attempts và backoff. Gửi một event invalid schema, để message chuyển tới DLQ. Đo DLQ bytes và oldest error age.

**PASS:** consumer không requeue nóng, poison event được cách ly, nhưng team vẫn phải xử lý DLQ và capacity.

### Bài 13 — Scale consumer dưới giới hạn DB

Publish một backlog có kiểm soát, chạy một rồi hai rồi bốn consumers với prefetch cố định. Đo ACK rate, DB p95/p99 và disk free. Không tiếp tục scale nếu DB error rate tăng.

**PASS:** chọn cấu hình giúp **business success throughput** tăng mà downstream không quá tải, không chỉ nhìn Ready thấp.

### Bài 14 — StorageClass/PVC expansion

Trên Kubernetes cluster lab, tạo PVC có StorageClass hỗ trợ expansion; xác minh `allowVolumeExpansion` trước. Resize volume theo quy trình chính thức, so sánh requested size, PVC capacity, `df` trong Pod và RabbitMQ alarm.

**PASS:** không xóa PVC, xác minh filesystem thực sự nhận size mới, ghi chép CSI constraints.

### Bài 15 — Alert free bytes và limit

Bật `rabbitmq_prometheus`, scrape `node_coarse_metrics` và `node_metrics`; thêm alert `RabbitMQDiskSafetyMarginLow`. Dùng ngưỡng **phù hợp lab** để alert mà không làm disk thật đầy.

**PASS:** alert có nhãn node cụ thể và dừng khi headroom hồi phục, không cộng free disk của ba nodes.

### Bài 16 — Ước lượng time-to-alarm sai vì compaction

Tạo synthetic time series free disk giảm đều 30 phút rồi tăng bậc thang do compaction. Dùng `deriv()`/`predict_linear()`, so với actual metrics.

**PASS:** giải thích vì sao cần burn-rate smoothing, reserve và thận trọng với dự báo tuyến tính.

### Bài 17 — Chẩn đoán disk tăng do log thay vì queue

Trên **container lab riêng**, tạo log file thử nghiệm ngoài RabbitMQ data directory hoặc mô phỏng log volume growth, rồi so `df` với queue message bytes. Thực hành log rotation cho file test, **không** đụng Raft files.

**PASS:** phân loại được storage growth không phải do RabbitMQ messages.

### Bài 18 — Runbook sát alarm nhưng không mất dữ liệu

Cho tình huống:

```text
RabbitMQ node A:
  Free disk      = 15 GiB
  Disk limit     =  5 GiB
  Extra reserve  =  3 GiB
  Burn rate      =  2 GiB/hour
  Queue Ready    = 300,000 messages
  Consumers      = 2
  ACK rate       = 100/s
  Ingress        = 160/s
```

**Yêu cầu:** tính safety headroom = 7 GiB và time-to-safety ≈ 3,5 giờ. Đề xuất thứ tự 5 hành động, chỉ rõ có cho phép reject publishes hay không, cách giữ events ở outbox và cần đo gì để xác minh backlog drain.

**PASS:** đưa ra phương án không purge/delete, ghi rõ điều kiện phát sinh data loss khi dùng TTL/drop-head.

### Bài 19 — Recovery node bị mất majority

Trong RabbitMQ cluster lab dùng quorum queues, mô phỏng một node gặp alarm, sau đó kiểm tra `quorum_status` và queued publisher confirms. Không tắt hai node cùng lúc, không force-reset. Khôi phục storage headroom và quan sát leader/member catch-up.

**PASS:** nhận diện resource alarm cluster-wide **khác** mất Raft majority; chọn recovery đúng nguyên nhân.

### Bài 20 — Post-incident reconciliation

Sau một đợt backlog/blocked giả lập, đối soát source outbox eventIds, publisher confirmations, downstream inbox/DB và DLQ. Tổng kết:

- Có bao nhiêu unique business events nguồn?
- Bao nhiêu events confirmed và routed?
- Bao nhiêu events UNKNOWN/retried?
- Có duplicate physical deliveries không?
- Bao nhiêu events đã commit đúng một lần ở downstream?
- Disk free/time-to-safety có trở lại mức mong muốn không?

**PASS:** chứng minh data completeness theo eventId, không chỉ “queue Total = 0”.

## 18. Troubleshooting theo triệu chứng thực tế

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên | Không nên làm |
| --- | --- | --- | --- |
| Producer timeout trên mọi nodes | Một node có disk/memory alarm, cluster-wide block | `rabbitmq-diagnostics alarms` từng node | Tăng retry/concurrency vô hạn |
| Disk free giảm nhanh, queue Ready không tăng | Logs, Raft write amplification, DLQ, process khác | `df` đúng mount, queue body bytes, logs | Purge queue không liên quan |
| Ready cao, Unacked≈0 | Không có consumer hoặc sai vhost/ACL | `list_queues consumers`, app logs | Tăng disk mãi không sửa listener |
| Ready thấp, Unacked rất cao | Prefetch lớn, handler stuck, quên ACK | ACK rate, app thread/DB latency | Kết luận hết backlog từ Ready=0 |
| Total về 0 mà disk vẫn cao | Quorum segments chờ compaction, files ngoài queue | Raft/IO metrics, `df`, DLQ bytes | Xóa WAL/segment thủ công |
| DLQ tăng trong khi source giảm | Lỗi schema/TTL/NACK/overflow | DLQ routing, `x-death`, error owner | Replay toàn DLQ ngay |
| Disk alarm không clear sau ACK | Reclaim delayed, new messages/logs, limit quá cao, filesystem khác | Actual free vs limit, node status | Hạ limit để ép unblock |
| Queue max-length nhưng Total > limit | Unacked không tính, delayed/DLX semantics khác | Ready, Unacked, queue type | Coi queue length là disk hard cap |
| Quorum queue vượt nhẹ reject-publish cap | Các publishes in-flight trước khi channel nhận limit | Confirms, channel/window count | Dựa vào cap như hard byte budget |
| Pod/PVC báo đã resize nhưng free không tăng | Filesystem resize chưa xong, mount/path khác | `df` trong pod, CSI conditions | Xóa PVC để tạo lại |
| Storage rảnh nhưng confirms chậm | Disk IOPS throttling, Raft lag, network | Disk latency, quorum status, RTT | Chỉ tăng volume size |
| Một node gặp disk alarm, publishers mọi nodes blocked | Cluster-wide alarm propagation | Disk free & alarms theo node | Chuyển publisher sang node khác để “né” |
| Consumer tắc nghẽn sau scale | Downstream DB/API quá tải | DB pool/p95, error rate | Tiếp tục scale vô hạn |
| Monitoring `No data` | Exporter down, sai family/labels, node absent | Prometheus Targets, endpoint, CLI | Hiểu series thiếu là free=0/healthy |
| DB side effects trùng sau reconnect | Confirm/consumer ACK lost, no idempotency | Outbox/inbox eventIds | Dùng delivery tag làm ID nghiệp vụ |

## 19. Checklist production: luôn có đủ dung lượng cho sự cố hợp lý

### Capacity và thiết kế lưu trữ

- [ ] Mỗi RabbitMQ node có disk/PVC riêng, filesystem có latency/IOPS đáp ứng workload; không chia sẻ writable data directory giữa nodes.
- [ ] Có sizing theo **per-node**, queue member placement, quorum replicas và peak body size distribution.
- [ ] Tính cả WAL/segments/snapshots, DLQ, retry queues, metadata, backup/logs và fragmentation, không chỉ queue body bytes.
- [ ] Có disk free safety headroom đủ cho RTO, thời gian resize storage và background reclaim.
- [ ] `disk_free_limit.absolute` được chọn bằng capacity analysis, không mặc nhiên dùng 50 MB.
- [ ] Khi đổi dynamic limit, persistent config/GitOps được đồng bộ; biết runtime change mất sau restart.
- [ ] Có kế hoạch volume/PVC expansion, CSI support, AZ constraints và kiểm tra filesystem resize.
- [ ] Có disk free và inode alert, IOPS latency và PVC health theo từng RabbitMQ node.
- [ ] Không dùng quorum replication thay thế backup/definitions/source replay.

### Metrics và cảnh báo

- [ ] Prometheus scrape tất cả RabbitMQ nodes, không scrape qua random load balancer.
- [ ] Có `disk_space_available_bytes` và `disk_space_available_limit_bytes` trên cùng node.
- [ ] Có alert sớm hơn disk alarm theo safety reserve/time-to-safety, không chỉ % disk used.
- [ ] Có alert disk alarm active / blocked publishers, tương quan với memory alarm và flow control.
- [ ] Theo dõi queue Ready, Unacked, Total, bytes và consumers cùng ACK/redelivery rates.
- [ ] Có business oldest pending age, outbox backlog, consumer processing p95/p99 và DLQ bytes.
- [ ] Không gộp logical queue replicas làm một số sai, không dùng eventId làm Prometheus labels.
- [ ] Khi series biến mất, phân biệt exporter down với queue bằng 0; có target inventory alert.
- [ ] SLO/capacity thresholds được hiệu chỉnh từ workload thực, traffic burst và failure drill.

### Producer, consumer và giới hạn tải

- [ ] Producer bật publisher confirms/mandatory returns, phân biệt CONFIRMED, NACK, RETURNED và UNKNOWN.
- [ ] Có durable outbox/source replay; không dồn messages vào RAM không giới hạn khi publisher blocked.
- [ ] Có bounded in-flight count/bytes, rate limit theo business priority và backpressure.
- [ ] Producer-only và consumer-only connections được tách khi có thể.
- [ ] Callback `connection.blocked/unblocked` dùng để báo trạng thái, không thực hiện blocking database calls.
- [ ] Retry từ UNKNOWN dùng eventId cũ và attemptId mới; consumer idempotent.
- [ ] Consumer ACK sau DB commit, có timeout/metrics, không dùng AMQP auto-ack cho công việc quan trọng.
- [ ] Consumer scaling phải xét DB/API headroom; prefetch không chỉ dùng để chuyển Ready sang Unacked.
- [ ] Retry có backoff/attempt limit/DLQ và không tạo poison hot loop.
- [ ] Có kế hoạch stop backfill/low-priority traffic trước khi alarm.

### Queue policies và data safety

- [ ] `max-length`/`max-length-bytes` được giải thích đúng: **không phải hard cap tổng PVC**.
- [ ] Đã xác định rõ hiệu ứng `drop-head` so với `reject-publish`; nghiệp vụ có approval nếu drop.
- [ ] Đã kiểm tra queue type classic/quorum và các semantics delayed/DLX/Unacked khi áp limit.
- [ ] DLX/DLQ có owner, storage budget, retention, reprocess tooling và alert.
- [ ] Không coi dead-letter tới queue khác cùng cluster là giải phóng storage thật.
- [ ] Quorum at-least-once DLX được giám sát cả source pending và destination availability.
- [ ] TTL chỉ áp cho messages có deadline nghiệp vụ hợp lệ, không dùng để âm thầm loại events bắt buộc.
- [ ] Không purge/delete/reset queue, xóa WAL/segment hay xóa PVC để “chữa disk”.
- [ ] Đã diễn tập node failure/quorum status trước khi scale/drain/rolling upgrade.

### Runbook và hậu kiểm

- [ ] On-call biết cách kiểm tra `df` đúng mount, RabbitMQ alarms, queue bytes và producer states.
- [ ] Có thứ tự giảm ingress → sửa consumers → mở rộng storage/IOPS → đo phục hồi.
- [ ] Có riêng quy trình khi disk alarm và khi filesystem 100% full.
- [ ] Có rollback plan cho policy/volume changes; không tự giảm `disk_free_limit` chỉ để unblock.
- [ ] Có cơ chế lưu trữ/đối soát outbox/inbox event IDs sau timeout, redelivery, failover.
- [ ] Kết thúc incident bằng xác minh **quorum, confirmed publishing, ACK throughput, headroom và business data completeness**.
- [ ] Postmortem cập nhật burn-rate forecast, capacity plan, alert thresholds và runbooks.

## 20. Câu hỏi tự kiểm tra

1. RabbitMQ queue body bytes khác actual filesystem used bytes ở những điểm nào?
2. Vì sao transient messages không đảm bảo RabbitMQ không bao giờ cần disk?
3. Mặc định `disk_free_limit` của RabbitMQ là bao nhiêu? Vì sao không nên dùng nguyên cho workload production?
4. Disk alarm trên một RabbitMQ node có thể ảnh hưởng publisher connections trên các node khác không?
5. Vì sao connection chỉ consume thường tiếp tục nhận delivery khi có resource alarm?
6. `connection.blocked` và `connection.unblocked` thông báo điều gì? Có tự đảm bảo publish exactly-once không?
7. `disk_free_limit.relative` dựa trên RAM hay % dung lượng filesystem?
8. Lệnh CLI nào dùng để xem alarms và trạng thái disk free/limit?
9. Vì sao phải đo `df` trên đúng filesystem chứa RabbitMQ data directory?
10. `messages_ready`, `messages_unacknowledged`, `messages` khác nhau thế nào?
11. `message_bytes_ready` có được dùng làm con số disk size tuyệt đối của quorum queue không?
12. Một queue Ready=0, Unacked=5.000 có thể vẫn chiếm dung lượng không? Tại sao?
13. Nếu ingress=120 msg/s và removed=90 msg/s, backlog tăng bao nhiêu message mỗi giây?
14. Với backlog growth 30 msg/s, body trung bình 32 KiB, body bytes tăng bao nhiêu GiB/giờ?
15. Nếu F=12 GiB, L=4 GiB, R=2 GiB và g=1 GiB/giờ, còn bao lâu tới safety edge?
16. Khi free disk đang tăng, có được tính time-to-alarm bằng chia cho tốc độ 0 hoặc âm rồi coi “vô hạn an toàn” không?
17. Vì sao phải dự báo theo node có headroom nhỏ nhất thay vì free bytes trung bình cluster?
18. Những dấu hiệu nào phân biệt “consumer offline” và “consumer chậm/ACK bị kẹt”?
19. Tăng prefetch có thể khiến Ready giảm nhưng Total không đổi vì sao?
20. Vì sao tăng số consumer không phải giải pháp nếu DB pool đã bão hòa?
21. `max-length-bytes` tính phần body bytes nào? Có tính Unacked trong classic/quorum queue không?
22. `drop-head` và `reject-publish` khác nhau ra sao khi queue đạt giới hạn?
23. Với quorum queue, `reject-publish` có chặn chính xác từng byte vượt limit không?
24. Một publish fanout tới hai queues, một queue reject. Producer có thể nhận NACK dù queue kia đã nhận event không?
25. TTL và dead-lettering có thể làm queue nguồn giảm nhưng tổng disk không giảm như thế nào?
26. Tại sao at-least-once dead-lettering của quorum queue có thể khiến source queue giữ messages lâu?
27. Vì sao ACK trên quorum queue không đồng nghĩa free disk tăng ngay lập tức?
28. RabbitMQ 4.3 cải thiện compaction trong tình huống unacked/out-of-order ACK như thế nào?
29. Nếu Pod/PVC báo size mới nhưng disk alarm không clear, cần kiểm tra gì?
30. Khi disk alarm đã active, hành động nào cần ưu tiên và hành động nào tuyệt đối tránh?
31. Vì sao publisher confirm timeout là UNKNOWN, không phải chắc chắn chưa publish?
32. Đâu là khác biệt giữa producer blocked và broker đã lost quorum?
33. Tại sao một connection duy nhất cho cả publish và consume có thể làm khó cô lập resource alarms?
34. Khi thử nghiệm disk alarm trên lab, có thể tăng **tạm** disk_free_limit thay vì viết đầy ổ không?
35. Trong postmortem, vì sao không thể chỉ dựa vào Total=0 mà khẳng định hoàn tất mọi business events?

## 21. Tài liệu tham khảo

Nguồn dưới đây là tài liệu chính thức về **disk, backlog, queue limits, alarms, metrics, publisher/consumer reliability và vận hành**. Đối chiếu **version RabbitMQ thực tế** vì quorum log compaction và một số queue policies đã thay đổi theo phiên bản.

- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Publisher Connection Blocked Notifications](https://www.rabbitmq.com/docs/connection-blocked)
- [RabbitMQ — Configuration: disk_free_limit and Storage](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Production Deployment Guidelines (Storage)](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Monitoring: Node/Queue Metrics](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — rabbitmqctl Manual (Queue Stats, Disk Limit)](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — rabbitmq-diagnostics Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Queue Length Limits, Overflow Behaviour](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues: WAL, Log Compaction, DLX](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Quorum and Data Safety](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Memory Use](https://www.rabbitmq.com/docs/memory-use)
- [RabbitMQ — Kubernetes Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ Java Client — Connection.addBlockedListener API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Connection.html)
- [Spring AMQP — RabbitTemplate and Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — AMQP Messaging Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Kubernetes — Persistent Volumes and Expansion](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Prometheus — PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
