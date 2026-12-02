# Thiết kế cảnh báo có ngưỡng, thời gian duy trì và hướng xử lý

> **Chương:** Quan sát hệ thống  
> **Phạm vi:** RabbitMQ trên một hoặc nhiều node, classic/quorum queues, Java/Spring AMQP, Prometheus/Grafana/Alertmanager, RabbitMQ Management và metrics ứng dụng. Trọng tâm là thiết kế **cảnh báo có thể hành động**: tín hiệu đúng, ngưỡng có căn cứ, thời gian duy trì, mức độ, người chịu trách nhiệm, runbook và kiểm thử. Ví dụ dùng các giá trị minh họa; không có ngưỡng chung đúng cho mọi hệ thống.

## 1. Tình huống: dashboard đỏ cả đêm nhưng đơn hàng vẫn bình thường

Một hệ thống tiếp nhận đơn hàng dùng Spring Boot publisher → RabbitMQ quorum queue → Spring AMQP consumer. Đội vận hành đặt ba cảnh báo:

- `messages_ready > 100`: gửi trang on-call ngay.
- `consumer_capacity < 100%`: gửi email mỗi phút.
- `node_is_quorum_critical = true`: khởi động lại node.

Khi có khuyến mãi, messages vào nhanh hơn trong vài giây rồi consumer xử lý kịp. Queue depth vượt 100, pager reo liên tục dù SLA vẫn đạt. Consumer capacity giảm vì worker đang bận, không nhất thiết là sự cố. Nguy hiểm nhất, check **quorum-critical** có nghĩa *không nên tắt node này vì có thể làm mất quorum*, nhưng automation lại restart đúng node quan trọng.

Một hệ thống giám sát **có nhiều alerts không đồng nghĩa được vận hành tốt**. Alert tốt giúp người trực biết **tác động, nguyên nhân có khả năng, mức ưu tiên, bước xác minh và hành động an toàn tiếp theo**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt metric, dashboard, event, SLI/SLO, alert condition, incident và runbook.
2. Chọn ngưỡng và `for` theo traffic, độ trễ, retention, recovery time và business SLO.
3. Kết hợp node/cluster/quorum/queue metrics với publisher confirm, consumer ACK và business commit.
4. Viết quy tắc Prometheus có label scope và Alertmanager routing/inhibition phù hợp.
5. Phân biệt **hệ thống không có dữ liệu đo** với **hệ thống có lỗi thật**.
6. Phân loại warning/page, gắn owner, runbook và điều kiện đóng cảnh báo.
7. Tránh false positive do traffic burst, thay leader, missing series, counter reset và metrics trùng node.
8. Kiểm thử alerts trong môi trường lab, định nghĩa phương án xử lý không gây mất quorum hoặc mất message.

## 2. Cảnh báo có thể hành động là gì?

Một cảnh báo được coi là có thể hành động khi trả lời được các câu hỏi:

- **Cái gì bị ảnh hưởng?** Cluster, virtual host, queue, service hoặc workflow nào?
- **Người dùng bị ảnh hưởng chưa?** Ví dụ đơn hàng quá 5 phút chưa hoàn tất.
- **Khi nào cần phản ứng?** Giờ làm việc, on-call tức thì hay có thể chờ batch?
- **Bằng chứng nào dẫn đến trạng thái firing?** Metric, cửa sổ quan sát, ngưỡng, thời gian duy trì.
- **Ai chịu trách nhiệm?** Team ứng dụng, team nền tảng RabbitMQ hay hạ tầng?
- **Bắt đầu kiểm tra từ đâu?** Link dashboard/runbook, câu lệnh read-only, logs và event ledger.
- **Hành động nào an toàn?** Giảm tải, khôi phục consumer, sửa binding; **không restart node chỉ vì một gauge đỏ**.
- **Khi nào kết thúc?** SLO phục hồi, backlog giảm, xác nhận event IDs và không còn alarm.

Một alert ghi “RabbitMQ is bad” không đáp ứng được các yêu cầu này.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Metric** | Dữ liệu đo | `messages_ready=18000` |
| **SLI** | Chỉ số chất lượng phục vụ | 99,5% event đơn hàng hoàn tất trong 5 phút |
| **SLO** | Mục tiêu phục vụ | ≥99,5%/30 ngày |
| **Alert rule** | Điều kiện cần chú ý | Tuổi job cũ nhất >300 s liên tục 10 phút |
| **Severity** | Thứ tự phản ứng | `warning` hoặc `critical` |
| **Label** | Phân loại, routing, grouping | `cluster`, `vhost`, `queue`, `team` |
| **Annotation** | Nội dung cho con người | Tình trạng, runbook, dashboard |
| **Runbook** | Bước xác minh và khôi phục | Kiểm tra consumer, DB pool, retry/DLQ |
| **Silence/inhibition** | Kiểm soát noise | Không gửi hàng loạt alerts queue khi cluster mất telemetry |

**Thiết kế cảnh báo bắt đầu từ câu hỏi vận hành, không bắt đầu từ danh sách metric.**

## 3. Phân tầng tín hiệu: từ node đến kết quả kinh doanh

```mermaid
flowchart TD
    P[Java/Spring AMQP Publisher] --> R[(RabbitMQ cluster)]
    R --> C[Consumer service]
    C --> DB[(Business database)]
    R --> NODE[Node/cluster alarms]
    R --> QUEUE[Queue / quorum state]
    P --> PUB[Confirm / return / in-doubt]
    C --> ACK[Delivery / ACK / retry / DLQ]
    DB --> BIZ[Business commit / latency SLO]
    NODE --> MON[Prometheus + Alertmanager]
    QUEUE --> MON
    PUB --> MON
    ACK --> MON
    BIZ --> MON
```

| Tầng | Dấu hiệu | Khi nào đáng báo? |
| --- | --- | --- |
| **Collector** | Prometheus `up`, scrape error, series stale | Mất khả năng quan sát, phải kiểm tra riêng |
| **Node** | Memory/disk alarm, connection churn, file descriptor pressure | Kéo dài hoặc đe dọa khả năng nhận publish |
| **Cluster** | Node mất liên lạc, network partition, leader changes | Ảnh hưởng quorum/mức dự phòng hoặc SLO |
| **Queue** | Ready/unacked, consumers, consumer capacity, ACK rate | Backlog tăng, xử lý chậm, không có consumer |
| **Publisher** | Confirms/NACKs, mandatory returns, timeout/in-doubt | Producer không thể giao event đáng tin cậy |
| **Consumer** | Business failures, retries/redelivery, DLQ, process latency | Message không được xử lý đúng hoặc không đúng hạn |
| **Business** | Tuổi event chưa hoàn tất, tỷ lệ hoàn thành đúng SLA | Tác động trực tiếp tới người dùng |

**Không nên dùng một cảnh báo “RabbitMQ down” cho mọi tầng.** Một queue không có consumer là sự cố ứng dụng, không nhất thiết node broker bị lỗi. Một monitoring exporter không phản hồi chưa chứng minh producer/consumer ngừng trao đổi.

## 4. Bốn phần của điều kiện cảnh báo

Một rule Prometheus thường có dạng:

```yaml
- alert: RabbitMQOrdersBacklogHigh
  expr: app_orders_oldest_pending_age_seconds{service="orders-consumer"} > 300
  for: 10m
  labels:
    severity: warning
    team: orders
  annotations:
    summary: "Order processing backlog exceeds age objective"
    description: "Pending event age exceeds 300 seconds for 10 minutes."
    runbook_url: "https://runbooks.example.net/rabbitmq/orders-backlog"
```

**Bốn yếu tố cần phân tích riêng:**

1. **`expr`:** sự kiện số học/logic, ví dụ tuổi công việc >5 phút.
2. **Ngưỡng:** 300 giây phải dựa vào SLO/retention, không phải chọn ngẫu nhiên.
3. **`for`:** biểu thức phải giữ trạng thái đúng trong **10 phút liên tục** trước khi firing.
4. **Severity + runbook:** ngưỡng phản ứng, owner và hành động phù hợp.

`app_orders_oldest_pending_age_seconds` là **metric minh họa do ứng dụng tự instrument** từ ledger, không phải RabbitMQ metric mặc định. URL `runbooks.example.net` là placeholder; khi đưa vào hệ thống thật cần thay bằng liên kết runbook có thật.

### Hai loại cửa sổ thời gian hay bị nhầm

```promql
rate(app_rabbitmq_publisher_attempts_total[5m]) > 10
```

ở đây `[5m]` là **cửa sổ tính tốc độ của metric counter**. Nếu thêm:

```yaml
for: 10m
```

thì Prometheus yêu cầu biểu thức đã tính từ cửa sổ 5 phút **liên tục vượt ngưỡng trong 10 phút** mới chuyển từ pending sang firing.

**`rate[5m]` không giống `for:5m`.** Cả hai có thể kết hợp; không được thay một cái cho cái kia một cách máy móc.

## 5. Trạng thái alert: inactive → pending → firing → resolved

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: Expression true
    Pending --> Firing: Continues for configured "for"
    Pending --> Inactive: Expression false before deadline
    Firing --> Inactive: Condition clears
    Inactive --> [*]
```

Ví dụ `for: 10m` với scrape mỗi 30 giây:

| Thời điểm | Ngưỡng đúng? | State |
| --- | --- | --- |
| 12:00 | Vừa vượt | Pending |
| 12:05 | Vẫn vượt | Pending |
| 12:07 | Hết vượt | Inactive; reset thời gian chờ |
| 12:10 | Vượt lại | Pending mới |
| 12:20 | Vẫn vượt liên tục từ 12:10 | Firing |

Thời điểm firing thực tế có thể lệch ít nhất một chu kỳ evaluation. **`for` không làm metric chính xác hơn**, nó chỉ lọc các sự kiện ngắn. Nếu sự cố nghiêm trọng đến mức chỉ cần vài giây cũng làm mất nhiều giao dịch, `for:10m` có thể báo quá chậm.

### Khi một time series biến mất

Nếu mất scrape, alert dùng biểu thức so sánh trực tiếp có thể **không có series**, khiến alert pending bị reset hoặc trông như đã hết lỗi. Vì vậy cần:

- Alert riêng cho `up == 0`.
- Kiểm tra thiếu series bằng `absent`/`absent_over_time` trong phạm vi biết chắc metric phải tồn tại.
- Gắn `cluster`, `job`, `instance` và labels chính xác.
- Không coi “metric vắng” là `0` hoặc “khỏe” trừ khi contract nói như vậy.

Một vhost/queue bị xóa có thể làm metric của nó biến mất; so `consumer_count==0` không tự phát hiện queue đã bị xóa. Cần rule **missing resource** hoặc kiểm tra topology như code.

## 6. Đặt ngưỡng dựa trên SLO, không dựa vào một giá trị đẹp

### Ngưỡng tuyệt đối

Thích hợp khi tồn tại giới hạn cứng: disk free dưới dung lượng cần thiết, job age vượt SLA, số worker bằng 0 khi có backlog, queue length vượt retention/capacity budget.

```text
Ví dụ nghiệp vụ:
  SLA: 99.5% order events hoàn tất trong 5 phút.
  Warning: oldest pending event age > 180 s kéo dài 5 phút.
  Critical: oldest pending event age > 300 s kéo dài 2 phút.

Các số chỉ là lựa chọn minh họa phải kiểm thử theo workload.
```

### Ngưỡng theo rate/trend

Một queue có 10.000 messages chưa chắc quá tải; nếu hệ thống xử lý 50.000/s, backlog được dọn rất nhanh. Ngược lại, queue chỉ 1.000 messages với throughput 5/s có thể là rủi ro SLA.

```text
arrival_rate = logical events enqueued per second
useful_completion_rate = unique business commits per second
net_backlog_growth ≈ arrival_rate - useful_completion_rate

Nếu growth > 0 trong nhiều phút:
  backlog tăng và latency kỳ vọng cũng tăng.
```

### Ngưỡng theo baseline/seasonality

Các hệ thống batch ban đêm có thể thường xuyên tăng backlog từ 00:00 đến 01:00. Nếu business SLO cho phép 2 giờ, không nhất thiết cần pager mỗi đêm. Có thể dùng thresholds riêng theo service/tier hoặc dự báo demand và **alert theo risk vi phạm SLA**.

### Ngưỡng kết hợp

Đây thường là lựa chọn tốt cho RabbitMQ:

```text
Alert "insufficient consumers" khi:
  critical queue có backlog > 0
  AND registered consumers = 0
  AND kéo dài 5 phút
  AND không đang maintenance có phê duyệt.
```

Nếu việc xử lý message là gần realtime với deadline 30 giây, `for:5m` có thể quá muộn. Phải điều chỉnh theo error budget.

## 7. Ngưỡng, thời gian duy trì và độ nghiêm trọng phải phối hợp

| Alert mẫu | Điều kiện gợi ý | `for` minh họa | Mức | Hành động |
| --- | --- | --- | --- | --- |
| Critical queue thiếu quorum | Không đạt majority cho queue trọng yếu | 1–2 phút, tùy SLO | Critical | Bảo vệ remaining replicas, khôi phục network/member |
| Không có consumer khi có backlog | `consumers=0` và `ready>0` | 3–5 phút | Warning/Critical | Kiểm tra app deployment, quyền và listener |
| Oldest pending quá hạn | `age>business SLA` | 1–5 phút | Critical | Tìm bottleneck, ưu tiên xử lý backlog |
| Backlog tăng bất thường | Growth liên tục và dự báo vi phạm SLA | 10–15 phút | Warning | Đo consumer capacity và throughput |
| Publisher confirm timeout | Tỷ lệ `IN_DOUBT` tăng | 2–5 phút | Critical nếu ảnh hưởng user | Kiểm tra quorum, disk alarm, connections |
| Mandatory returns | Message không route vào queue | 1–5 phút | Critical nếu event quan trọng | Xác minh exchange/binding/routing |
| DLQ tăng | Số failed IDs hoặc DLQ depth tăng | 5–10 phút | Warning/Critical | Phân loại poison/transient, dừng retry loop |
| Memory/disk alarm | Alarm xuất hiện và kéo dài | 1–3 phút | Critical tùy mức | Điều tra capacity/flow control; không restart mù |
| Prometheus target down | `up=0` | 2 phút | Warning | Phân biệt exporter, mạng và node |
| Một node mất khỏi cluster | Expected vs observed membership mismatch | 2–5 phút | Warning/Critical | Kiểm tra partition, quorum và queue placement |

Các giá trị là **khởi điểm để hiệu chỉnh**, không phải RabbitMQ defaults hoặc chuẩn bắt buộc. Với dữ liệu thanh toán, deadline của critical alert có thể ngắn hơn rất nhiều so với email marketing.

## 8. Đặt cảnh báo từ error budget và burn rate

Khi SLO là **tỷ lệ event hoàn tất đúng deadline**, có thể đo “bad events” thay vì dựa vào raw queue size.

Giả sử SLO 99,9% events hoàn tất dưới 5 phút trong 30 ngày:

```text
SLO target = 99.9%
Error budget fraction = 1 - 0.999 = 0.001 = 0.1%

Bad event: logical event chưa hoàn tất dưới 5 phút,
           hoặc hoàn tất thất bại theo contract.

Burn rate =
  observed_bad_event_ratio / allowed_bad_event_ratio

Nếu bad_ratio = 1%:
  burn rate = 0.01 / 0.001 = 10x.
```

**Lưu ý định nghĩa SLI:** không thể chỉ lấy `rabbitmq_messages_unacknowledged` chia `rabbitmq_messages_ready` để tính bad event ratio. Cần event ledger hoặc metrics ứng dụng cho biết **mỗi logical event** hoàn thành đúng hạn hay không.

### Multi-window alert

Cảnh báo theo burn rate thường kết hợp một **cửa sổ ngắn** phát hiện sự cố mới và **cửa sổ dài** xác nhận vấn đề đủ nghiêm trọng; ví dụ 5 phút + 1 giờ. Chúng có thể đi kèm một rule dài hạn ít khẩn hơn.

```promql
(
  app_orders:bad_event_ratio_5m > 0.0144
)
and on (service, cluster)
(
  app_orders:bad_event_ratio_1h > 0.0144
)
```

Đây là **biểu thức minh họa** cho SLO có error-budget fraction 0,001 và ngưỡng burn rate 14,4 lần (`14.4 × 0.001 = 0.0144`). `app_orders:bad_event_ratio_5m` và `app_orders:bad_event_ratio_1h` là **recording rules tự thiết kế** từ business event counters, không phải metrics RabbitMQ tự có. Cần định nghĩa mẫu số, xử lý traffic thấp và bảo đảm labels tương thích trước khi sử dụng.

**Burn rate** thích hợp cho các dịch vụ có SLO rõ; đối với một queue batch không có deadline tính theo phút, cảnh báo đơn giản về backlog age/capacity có thể dễ quản lý hơn.

## 9. Cấu hình thu thập metrics trước khi viết alert

RabbitMQ có plugin `rabbitmq_prometheus`, thường xuất metrics ở cổng `15692`. Để giảm chi phí quan sát khi có nhiều queues, có thể sử dụng:

| Endpoint | Tính chất | Hướng dùng |
| --- | --- | --- |
| `/metrics` | Metrics mặc định dạng tổng hợp | Baseline node/cluster |
| `/metrics/per-object` | Nhiều metrics theo từng object | Cẩn trọng cardinality và overhead |
| `/metrics/detailed` | Chọn metric families, lọc vhost/queue | Cảnh báo cho queues trọng yếu |

```bash
# Chỉ thao tác trên RabbitMQ lab hoặc node được quản trị.
rabbitmq-plugins enable rabbitmq_prometheus

# Mẫu kiểm tra endpoint (được giới hạn trong mạng nội bộ):
curl --fail --silent --show-error \
  http://rmq1.internal:15692/metrics
```

Khi có nhiều node, scrape từng node hoặc theo cấu hình Kubernetes ServiceMonitor/PodMonitor thích hợp. Không giả định metrics ở node đầu tiên bao phủ **toàn bộ** queue-level data của cluster.

Ví dụ Prometheus:

```yaml
scrape_configs:
  - job_name: rabbitmq-node
    scrape_interval: 30s
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
        labels:
          cluster: orders-prod

  - job_name: rabbitmq-critical-queues
    scrape_interval: 30s
    metrics_path: /metrics/detailed
    params:
      vhost: [orders]
      queue: ["^orders[.]created[.]q$"]
      family: [queue_coarse_metrics, queue_consumer_count, queue_metrics, queue_delivery_metrics]
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
        labels:
          cluster: orders-prod
```

Trong môi trường thật cần bảo vệ metrics bằng network ACL/TLS/proxy theo chính sách. **Không expose `15692` và Management API ra Internet công khai.** Chỉ bật metric families cần thiết; `queue_metrics` và per-object metrics có thể tốn tài nguyên ở hệ thống lớn.

### Kiểm tra labels trước khi viết query

Một số metric dùng các labels `vhost`, `queue`, `instance`. Cùng tên queue có thể xuất hiện ở nhiều cluster; vì vậy mọi query nên có `cluster` và môi trường/region nếu cần. Nếu scrape từ nhiều node và có metric cùng queue trên nhiều target, phải xác định **nơi metric được xuất/owner của queue**. Không `sum` bừa gauges từ các node, vì có thể bị đếm trùng.

## 10. Các metric RabbitMQ và ứng dụng nên dùng

| Dữ liệu | Nguồn | Diễn giải |
| --- | --- | --- |
| `up{job="rabbitmq-node"}` | Prometheus | Scrape thành công, **không phải broker data plane chắc chắn khỏe** |
| `rabbitmq_detailed_queue_messages_ready` | RabbitMQ detailed metrics | Message chờ delivery |
| `rabbitmq_detailed_queue_messages_unacked` | RabbitMQ detailed metrics | Message đang chờ ACK |
| `rabbitmq_detailed_queue_consumers` | RabbitMQ detailed metrics | Số consumer registrations |
| `rabbitmq_detailed_queue_consumer_capacity` | RabbitMQ detailed metrics khi được hỗ trợ | Queue có khả năng giao message ngay theo thời gian, không phải CPU |
| `rabbitmq_detailed_queue_messages_acked_total` | RabbitMQ detailed metrics | ACK deliveries, không phải business commits |
| `app_rabbitmq_publisher_attempts_total` | **Metric tự tạo** | Publish outcomes `confirmed`/`returned`/`nacked`/`in_doubt` |
| `app_orders_oldest_pending_age_seconds` | **Metric tự tạo** | Tuổi logical event chưa hoàn tất lâu nhất |
| `app_orders_committed_total` | **Metric tự tạo** | Logical business events commit thành công |
| `app_orders_dlq_pending` | **Metric tự tạo** hoặc đo queue DLQ | Events cần xử lý lỗi |
| `app_rabbitmq_quorum_missing_majority` | **Metric tự tạo** từ quorum checker | Queue trọng yếu thiếu majority |
| `app_orders_synthetic_probe_success` | **Metric tự tạo** | Kết quả end-to-end synthetic test |

Tên các `rabbitmq_detailed_*` phụ thuộc RabbitMQ version/metric family và khả năng hỗ trợ của queue type; hãy kiểm tra trực tiếp endpoint trước khi áp dụng rule. Các tên bắt đầu `app_*` ở bảng **chỉ là hợp đồng instrumentation minh họa**, không phải metric chính thức có sẵn.

### Dữ liệu gì tuyệt đối không suy diễn chỉ từ broker?

- **Exactly-once business effect:** ACK và publisher confirm không thay idempotent transaction.
- **Event đã mất:** timeout confirm có trạng thái **IN_DOUBT**, không tự chứng minh broker chưa nhận.
- **Consumer thành công:** ACK có thể xảy ra sai thời điểm nếu listener nuốt exception hoặc return khi async work chưa hoàn thành.
- **Mọi message ở một vhost đã xử lý hết:** `ready=0` không bao gồm unacked, retry/DLQ và trạng thái nghiệp vụ.

## 11. Rule 1 — Queue có backlog nhưng không có consumer

Điều kiện có chủ đích: **`messages_ready > 0`** và **`consumers = 0`**, kéo dài 5 phút.

```yaml
groups:
  - name: rabbitmq-critical-queues
    interval: 30s
    rules:
      - alert: RabbitMQOrdersNoConsumersWithBacklog
        expr: |
          (
            max by (cluster, vhost, queue) (
              rabbitmq_detailed_queue_messages_ready{
                cluster="orders-prod",
                vhost="orders",
                queue="orders.created.q"
              }
            ) > 0
          )
          and on (cluster, vhost, queue)
          (
            max by (cluster, vhost, queue) (
              rabbitmq_detailed_queue_consumers{
                cluster="orders-prod",
                vhost="orders",
                queue="orders.created.q"
              }
            ) == 0
          )
        for: 5m
        labels:
          severity: warning
          team: orders
          service: orders-consumer
        annotations:
          summary: "Orders queue has backlog and no consumers"
          description: "Check consumer deployment, permissions, queue declarations and recovery."
          runbook_url: "https://runbooks.example.net/rabbitmq/no-consumers"
```

**Vì sao thêm `ready>0`?** Một queue chủ đích chỉ hoạt động lúc batch có thể không cần consumer khi không có message. Điều kiện backlog giảm false alarms. Nếu SLA yêu cầu consumer luôn sẵn, có thể thêm rule riêng `consumer_count=0` ngay cả khi queue rỗng.

**Vì sao không tính `unacked>0` trong điều kiện này?** Khi không còn consumer đăng ký, unacked thường sẽ được requeue sau connection cleanup, nhưng những ảnh chụp tức thời có thể có trạng thái chuyển tiếp. Với sự cố listener ngắt đột ngột, hãy quan sát cả ready/unacked và lỗi connection recovery.

**Lưu ý:** Nếu metric queue bị mất hoàn toàn vì queue đã bị xóa hoặc scrape thất bại, rule này có thể im lặng. Phải có rule `up==0`, topology missing và missing-series tách biệt.

## 12. Rule 2 — Backlog tăng bền vững, không chỉ một burst

Ngưỡng minh họa:

- Ready lớn hơn 2.000.
- Ready tăng trong cửa sổ 10 phút.
- Cả điều kiện giữ đúng thêm 10 phút.

```yaml
- alert: RabbitMQOrdersBacklogGrowing
  expr: |
    (
      max by (cluster, vhost, queue) (
        rabbitmq_detailed_queue_messages_ready{
          cluster="orders-prod",vhost="orders",queue="orders.created.q"
        }
      ) > 2000
    )
    and on (cluster, vhost, queue)
    (
      max by (cluster, vhost, queue) (
        delta(rabbitmq_detailed_queue_messages_ready{
          cluster="orders-prod",vhost="orders",queue="orders.created.q"
        }[10m])
      ) > 0
    )
  for: 10m
  labels:
    severity: warning
    team: orders
  annotations:
    summary: "Orders backlog grows persistently"
    description: "Queue ready exceeds 2000 and trends upward."
    runbook_url: "https://runbooks.example.net/rabbitmq/backlog"
```

Đây là **mảnh một alert rule** nằm bên trong `groups[].rules`, không phải một YAML file rule độc lập. `delta` ước lượng độ thay đổi của **gauge**, không phải số message đã publish. Khi leader chuyển node và metrics đổi ownership, series có thể bị reset/missing; detector production cần normalize target/ownership và freshness trước.

Với workload có burst hợp lệ, tăng `for` hoặc dùng backlog age/SLO thay vì chỉ ready. Không dùng ngưỡng 2.000 từ ví dụ cho queue có traffic 100.000 msg/s mà không đo thực.

### Dự báo thời gian vượt SLO

Giả sử:

```text
Incoming events = 300/s
Useful business completions = 240/s
Net backlog growth = 60/s

Sau 10 phút:
  backlog tăng xấp xỉ 36.000 logical events
```

Nếu retention là 1 giờ nhưng SLA xử lý chỉ 5 phút, có thể cần alert trước khi message chạm TTL. Một rule theo business age thường gần mục tiêu hơn rule theo queue depth.

## 13. Rule 3 — Consumer capacity thấp **và** đang có backlog

Consumer capacity mô tả tỷ lệ thời gian queue có thể **giao ngay message cho consumer**, không phải CPU utilisation. Khi queue không có message nhưng đã có consumer, capacity có thể 100%; khi prefetch đầy/consumer quá chậm, nó có thể thấp.

```promql
(
  max by (cluster, vhost, queue) (
    rabbitmq_detailed_queue_consumer_capacity{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }
  ) < 0.65
)
and on (cluster, vhost, queue)
(
  max by (cluster, vhost, queue) (
    rabbitmq_detailed_queue_messages_ready{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }
  ) > 2000
)
```

Ví dụ kết hợp `for:10m`. Để ít nhiễu hơn, có thể thêm điều kiện backlog growth, oldest pending age hoặc **business completion rate thấp hơn arrival rate**.

**Không tự động scale consumer mỗi khi capacity <65%**. Phải kiểm tra:

- Số registered/active consumers và Single Active Consumer (SAC).
- `messages_unacknowledged` có gần tổng `consumers × prefetch` không?
- Database connection pool/HTTP downstream có bão hòa không?
- Có queue leader hoặc resource alarm gây nghẽn delivery không?
- Retry/redelivery có đang làm tăng tải vô ích không?

Nếu bottleneck là DB, tăng số consumer có thể làm tình trạng xấu hơn.

## 14. Rule 4 — Unacked cao nhưng ACK rate thấp

Một tình huống thường gặp: consumer nhận nhiều message vào buffer nhưng bị kẹt khi gọi database.

```text
registered_consumers = 12
prefetch = 20 per consumer
messages_unacked ≈ 240
ACK rate ≈ 0..5/s
processing p99 = 15 s (baseline 0.2 s)
```

Điều kiện định tính tốt:

```text
UNACKED_HIGH
AND ACK_RATE_LOW
AND DURATION > 5m
AND business pending age is rising
```

PromQL phác thảo:

```promql
(
  max by (cluster,vhost,queue) (
    rabbitmq_detailed_queue_messages_unacked{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }
  ) > 200
)
and on (cluster,vhost,queue)
(
  sum by (cluster,vhost,queue) (
    rate(rabbitmq_detailed_queue_messages_acked_total{
      cluster="orders-prod",vhost="orders",queue="orders.created.q"
    }[5m])
  ) < 5
)
```

**Điều kiện quan trọng:** `sum` của ACK counter chỉ đúng khi metric được xuất **một lần cho mỗi queue ở thời điểm đó**. Nếu scrape từ nhiều nodes và cùng counter được báo lặp, phải có rule deduplicate/owner-aware trước khi cộng. Khi đổi leader, counter reset và series churn có thể làm `rate` nhiễu. Các ngưỡng 200 và 5/s chỉ để luyện tập.

**Không dùng lệnh purge hoặc restart broker khi thấy unacked cao.** Trước tiên xem thread dump, database pool, lock wait, listener exception, prefetch và ACK timing. Với Spring `AUTO`, ACK xảy ra sau khi listener đồng bộ hoàn tất; nếu listener gọi async executor rồi return sớm, ACK có thể tới trước business commit.

## 15. Rule 5 — Cảnh báo publisher confirms, returns và IN_DOUBT

Một producer Spring AMQP cần quan sát nhiều outcome:

| Outcome | Ý nghĩa | Alert liên quan |
| --- | --- | --- |
| `CONFIRMED_ROUTED` | Broker đã ACK và không có mandatory return | Tỷ lệ success |
| `NACKED` | Broker gửi publisher NACK | Cảnh báo nếu khác baseline |
| `RETURNED` | Message mandatory không route được | Cảnh báo ngay với event trọng yếu |
| `IN_DOUBT` | Timeout/connection error, chưa biết broker đã nhận hay chưa | Ghi ledger, retry cùng business ID |

Để quan sát, ứng dụng instrument counter ví dụ:

```text
app_rabbitmq_publisher_attempts_total{
  service="order-producer",
  cluster="orders-prod",
  outcome="confirmed_routed|nacked|returned|in_doubt"
}
```

PromQL cảnh báo tỷ lệ attempts in-doubt trong 5 phút:

```promql
(
  sum by (cluster,service) (
    rate(app_rabbitmq_publisher_attempts_total{
      outcome="in_doubt",service="order-producer"
    }[5m])
  )
  /
  clamp_min(
    sum by (cluster,service) (
      rate(app_rabbitmq_publisher_attempts_total{
        service="order-producer"
      }[5m])
    ), 0.001
  )
) > 0.02
```

**Metric này do ứng dụng tự tạo**, không phải RabbitMQ có sẵn. Nếu traffic gần 0, tỷ lệ có thể nhiễu; thêm **minimum request volume** hoặc so cả số lượng tuyệt đối. `for:2m` có thể giúp lọc spikes, nhưng với luồng tiền tệ critical cần rút ngắn thời gian và kết hợp business failures.

### Why `IN_DOUBT` không phải “lost”

Publisher có thể gửi message và broker đã commit, nhưng confirm ACK bị mất khi network đứt. Nếu producer retry với **event ID mới**, consumer có thể tạo double business effect. Vì vậy runbook không phải “gửi lại mọi timeout bằng UUID khác”, mà là **kiểm tra outbox/ledger, retry cùng logical ID và consumer idempotent**.

## 16. Rule 6 — Retry/DLQ tăng và message poison

Queue chính có thể có ready gần 0 nhưng một DLQ đang tăng nhanh. Có thể cảnh báo theo:

- `DLQ depth > 0` kéo dài trong một khoảng thích hợp nếu event quan trọng.
- **Tốc độ tăng** DLQ và tuổi event lỗi cũ nhất.
- Number of newly failed logical IDs trong 5–10 phút.
- Số attempts/requeue/redelivery bất thường.
- Tỷ lệ xử lý thành công sau retry.

Ví dụ riêng cho DLQ `orders.created.dlq`:

```promql
max by (cluster,vhost,queue) (
  rabbitmq_detailed_queue_messages_ready{
    cluster="orders-prod",
    vhost="orders",
    queue="orders.created.dlq"
  }
) > 100
```

Đây là **số message chờ trong DLQ**, không nhất thiết là số logical events lỗi duy nhất. Nếu policy dùng TTL hoặc DLQ auto-drain, hãy đo **DLQ arrival/failure rate** từ app hoặc ledger. Alert có thể chuyển từ warning sang critical khi số failed IDs tăng nhanh hoặc quá hạn xử lý.

### Không tạo retry storm khi xử lý cảnh báo

Khi DLQ tăng do lỗi schema không tương thích, tự động requeue vô hạn có thể làm:

- CPU/GC và traffic RabbitMQ tăng.
- Consumer capacity giảm, legitimate messages bị chậm.
- Logs/metrics bùng nổ, làm mờ incident gốc.
- Poison message liên tục chiếm prefetch slots.

Runbook cần bước **phân loại lỗi, khoanh vùng, sửa code/schema, bounded replay theo batch và dùng idempotency**. Không purge DLQ để làm dashboard xanh.

## 17. Node resource alarm: cảnh báo khác chỉ số backlog

RabbitMQ có cơ chế memory/disk resource alarms và flow control. Khi alarm kích hoạt, broker có thể block hoặc làm chậm publishing theo chính sách, dù TCP port vẫn mở.

Điều cần theo dõi:

1. Memory alarm on/off và thời gian kéo dài.
2. Disk free so với watermark, tốc độ tiêu thụ.
3. Connections blocked, channel churn.
4. Publisher confirm latency và in-doubt attempts.
5. Số online queue members/quorum availability.
6. Container memory limit, CPU, volume capacity và I/O latency.
7. DLQ/backlog growth do consumer hoặc retention policies.

CLI chẩn đoán:

```bash
rabbitmq-diagnostics -q check_local_alarms
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q status
rabbitmqctl cluster_status
```

Trường metrics resource alarms tùy RabbitMQ version và exporter endpoint; **xác minh tên metric, labels, 0/1 semantics trên `/metrics` trước khi viết rule production**. Không lấy tên metric không tồn tại từ bài học rồi deploy. Có thể dùng check-script có authentication tối thiểu để xuất một custom gauge `app_rabbitmq_resource_alarm_active{node,kind}`, nhưng phải mô tả rõ đó là **metric do hệ thống monitoring tự tạo**.

### Hành động sai thường gặp

- Restart nhiều broker nodes đồng thời vì disk alarm.
- Xóa queue có backlog quan trọng để lấy disk.
- Tắt confirms hoặc chuyển delivery sang auto-ack để “giảm chậm”.
- Tăng memory watermark vượt resource limits mà chưa capacity planning.
- Xóa PVC/quorum member để làm alarm hết.

Các hành động trên có thể gây mất message hoặc mất majority. Đầu tiên phải đánh giá **data safety, capacity, retention và quorum**.

## 18. Cluster/quorum alert cần queue-specific evidence

Giả sử RabbitMQ có ba nodes và một quorum queue có ba replicas. Khi mất một replica, queue có thể còn majority 2/3; khi mất thêm một replica, chỉ còn 1/3 và queue không thể commit bình thường.

```mermaid
flowchart TD
    S[3 queue members] --> ONE{Online members}
    ONE -->|3 of 3| OK[Available with full redundancy]
    ONE -->|2 of 3| DEG[Has majority but reduced redundancy]
    ONE -->|1 of 3| DOWN[No quorum for normal commits]
    DEG --> WARN[Warning: do not stop another member]
    DOWN --> CRIT[Critical: restore majority]
```

**Không suy ra số queue replicas từ số cluster nodes.** Một cluster năm node không có nghĩa mọi quorum queue có năm members. Phải xác minh queue type, membership/leader và online members của **đúng queue**:

```bash
rabbitmqctl cluster_status
rabbitmq-queues quorum_status -p orders orders.created.q
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

`check_if_node_is_quorum_critical` là công cụ hỗ trợ **quyết định bảo trì**, có thể báo node không an toàn để tắt dù node đang hoạt động bình thường. Không dùng kết quả “quorum critical” như Kubernetes liveness rồi restart node.

### Đo quorum cho hệ thống alert

Nếu chưa có metric native ổn định theo phiên bản/queue type, hệ thống quan sát có thể chạy collector **read-only** ở tần suất thích hợp, xuất metrics riêng:

```text
app_rabbitmq_quorum_members{cluster="orders-prod",queue="orders.created.q"} 3
app_rabbitmq_quorum_online_members{cluster="orders-prod",queue="orders.created.q"} 2
app_rabbitmq_quorum_missing_majority{cluster="orders-prod",queue="orders.created.q"} 0
```

Đây là **metrics do collector của tổ chức tự định nghĩa**, không phải RabbitMQ exporter mặc định. Quy tắc thiếu majority dùng actual queue membership theo công thức `floor(N/2)+1`; không tự đặt `N=3` cho mọi queue.

### Ngưỡng đề xuất

- **Reduced redundancy:** còn majority nhưng ít online members hơn desired; warning để hoãn maintenance và phục hồi node.
- **Missing majority:** queue critical không thể commit; critical/page theo SLO.
- **Leader flapping:** leader changes lặp nhiều lần; warning về instability, không nhất thiết data loss.
- **Node missing:** cần xem cluster và queue impact; một node mất chưa chắc mọi queue down.

**Không khởi động lại node còn giữ majority** chỉ vì exporter/liveness trả lỗi.

## 19. Missing metrics: quan sát mất không đồng nghĩa broker mất

Có ba trường hợp khác nhau:

| Hiện tượng | Diễn giải | Phản ứng |
| --- | --- | --- |
| `up{job="rabbitmq-node"}=0` | Prometheus không scrape được exporter target | Kiểm tra endpoint/plugin/TLS/network/node |
| Queue metrics không còn series | Queue có thể bị xóa, đổi leader, đổi scope filter hoặc không scrape | Kiểm tra topology và metric ownership |
| Client publish/consume thất bại | Data plane có lỗi từ góc nhìn ứng dụng | Điều tra auth/routing/quorum/downstream |

Rule telemetry đơn giản:

```yaml
- alert: RabbitMQMetricsTargetDown
  expr: up{job="rabbitmq-node",cluster="orders-prod"} == 0
  for: 2m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "Prometheus cannot scrape a RabbitMQ node exporter"
    description: "Inspect exporter, network, node process and TLS."
    runbook_url: "https://runbooks.example.net/rabbitmq/metrics-target-down"
```

Lưu ý `up` chỉ xuất hiện khi Prometheus vẫn có **target được cấu hình**. Nếu service discovery xóa target khỏi danh sách, series biến mất; cần giám sát **số expected targets** hoặc dùng một heartbeat/config inventory metric.

### Missing series cho queue bắt buộc

Nếu queue critical phải tồn tại và detailed metric luôn được scrape, có thể dùng:

```promql
absent_over_time(
  rabbitmq_detailed_queue_messages_ready{
    cluster="orders-prod",
    vhost="orders",
    queue="orders.created.q"
  }[10m]
)
```

Điều này báo **không có sample trong 10 phút**, nhưng chưa phân biệt queue bị xóa, exporter bị lỗi hoặc filter sai. Vì vậy severity ban đầu nên phản ánh *khả năng quan sát/topology unknown*, kết hợp thông tin mục tiêu scrape trước khi nâng lên incident RabbitMQ.

## 20. Alertmanager: routing, grouping, inhibition và silence

Prometheus quyết định **khi nào một điều kiện firing**; Alertmanager quyết định **gửi cho ai, gộp alerts thế nào và hạn chế báo lặp**.

```mermaid
flowchart LR
    PM[Prometheus rules] --> AM[Alertmanager]
    AM --> ROUTE{Match labels}
    ROUTE -->|team=platform| PLAT[Platform on-call]
    ROUTE -->|team=orders| ORD[Orders on-call]
    AM --> INHIB[Grouping / inhibition / silence]
    INHIB --> NOTIF[Meaningful notifications]
```

Ví dụ Alertmanager config **minh họa**:

```yaml
route:
  receiver: platform-default
  group_by: [cluster, alertname, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="orders"
        - severity="critical"
      receiver: orders-pager
    - matchers:
        - team="orders"
      receiver: orders-notifications

inhibit_rules:
  - source_matchers:
      - alertname="RabbitMQClusterUnavailable"
      - severity="critical"
    target_matchers:
      - severity="warning"
    equal: [cluster]

receivers:
  - name: platform-default
  - name: orders-pager
  - name: orders-notifications
```

Các receivers trong mẫu **chưa có email/webhook/PagerDuty configuration**, vì địa chỉ/secret phải do môi trường cấp. `RabbitMQClusterUnavailable` cũng là **alert name minh họa cần có rule tương ứng**; không giả định RabbitMQ tự sinh nó.

### `for` khác `group_wait`

- `for:10m` trong **Prometheus**: alert phải liên tục đúng 10 phút trước khi firing.
- `group_wait:30s` trong **Alertmanager**: chờ gom các alerts firing thành notification nhóm.
- `group_interval:5m`: khoảng chờ trước khi gửi thông báo về nhóm đã có thay đổi.
- `repeat_interval:4h`: nhắc lại tình trạng firing chưa được giải quyết theo routing policy.

Không đặt `for:30m` để “bớt SMS” nếu SLO yêu cầu phát hiện trong 2 phút; có thể xử lý nhịp notification ở Alertmanager.

### Silence và inhibition khác nhau

- **Silence:** chủ động tạm ngăn thông báo match labels trong maintenance window, có owner và expiry.
- **Inhibition:** một alert gốc đang firing tạm ẩn alerts thứ cấp có cùng scope.
- **Grouping:** gộp nhiều alerts tương tự thành một notification.

Không dùng silence dài ngày để làm dashboard sạch. Sau maintenance, cần xác minh alerts khôi phục và có audit người tạo silence.

## 21. Xử lý nhiều alerts cùng một nguyên nhân gốc

Ví dụ một quorum queue thiếu majority làm:

- Publisher confirm timeout tăng.
- Ready/backlog tăng.
- Consumer ACK rate giảm.
- Queue SLO bị vi phạm.
- Cluster node-missing alert xuất hiện.

Nếu gửi năm pages riêng cho các team, quá trình xử lý dễ bị phân tán. Cần **root-cause-oriented grouping**:

```text
Primary:
  RabbitMQ critical quorum queue unavailable

Secondary context:
  publisher confirm timeouts
  consumer ACK slowdown
  queue backlog age increasing
  SLO impacted

Page owner:
  platform on-call + orders on-call theo escalation policy
```

Tuy nhiên **không inhibit toàn bộ alert business SLO** một cách mù quáng. Business SLO cảnh báo tác động thực và có thể cần đội ứng dụng xử lý idempotency/replay sau khi broker phục hồi. Inhibition nên giảm thông báo trùng, không xóa khả năng thấy tác động.

### Chọn nhãn grouping

Chỉ group những alerts thực sự thuộc cùng scope:

- `cluster`.
- `service` hoặc `team`.
- `alertname`.
- `severity`.

Không mặc định group theo mọi `queue` khi cluster có hàng nghìn queues sẽ tạo notification storm. Ngược lại, group tất cả clusters vào một alert cũng làm mất ngữ cảnh ưu tiên.

## 22. Runbook bắt buộc có những mục nào?

Một runbook hữu ích nên là văn bản **thực thi được**, không chỉ “check logs”.

| Mục | Nội dung tối thiểu |
| --- | --- |
| **Tên cảnh báo** | Alert name, label scope, severity |
| **Tác động** | Loại message/workflow nào chậm hoặc có rủi ro mất |
| **Detection** | Metric, expr, ngưỡng, `for`, expected signal |
| **Dashboard/logs** | Link thực tới queue, cluster, app traces |
| **Xác minh** | Lệnh read-only và điều kiện trước khi hành động |
| **Chẩn đoán** | Các giả thuyết theo tín hiệu quan sát |
| **Khắc phục an toàn** | Các bước có thể đảo ngược, rõ quyền sở hữu |
| **Hành động phải tránh** | Purge queue, reset node, restart đồng thời, requeue vô hạn |
| **Escalation** | Khi nào gọi platform, DBA, security hoặc product owner |
| **Recovery criteria** | SLO, quorum, ACK/confirm, backlog age, đối soát dữ liệu |
| **Post-incident** | Timeline, evidence, vấn đề gốc, follow-up |

Dưới đây là mẫu runbook cho queue đơn hàng.

## 23. Runbook A — No consumers with backlog

**Alert:** `RabbitMQOrdersNoConsumersWithBacklog`.

**Ý nghĩa:** Queue `orders.created.q` đang có message chờ nhưng không có registered consumers trong nhiều phút. Nếu có SLA gần realtime, khách hàng có thể chờ lâu.

### Bước 1: Xác minh số liệu

```bash
# Chỉ dùng trên vhost, node và account được phép.
rabbitmqctl list_queues -p orders \
  name consumers messages_ready messages_unacknowledged messages

rabbitmqctl list_consumers -p orders \
  queue_name consumer_tag ack_required prefetch_count active
```

So với dashboard và timestamp mới nhất. Nếu Management exporter down, cần xác minh qua API/CLI; **không coi stale metric là số liệu hiện tại**.

### Bước 2: Kiểm tra ứng dụng

- Kubernetes `replicas/ready pods`, deployments, crash loops.
- Spring `@RabbitListener` bean có tạo không, listener container đã start chưa?
- Vhost/queue name, TLS certificate, credential, `ACCESS_REFUSED`.
- Channel `PRECONDITION_FAILED` do queue declaration arguments khác broker.
- Consumer cancellation hoặc reconnect loop.
- Database/downstream làm app không qua startup/readiness.

### Bước 3: Phục hồi an toàn

Nếu lỗi thuộc application, khôi phục deployment/listener hoặc permissions đúng scope. Không restart RabbitMQ chỉ vì **không có consumer**. Không auto-create queue khác type để listener “chạy được”.

### Bước 4: Đóng cảnh báo

`consumers>0` chưa đủ. Kiểm tra ACK rate, business commit rate và oldest pending event age; xác minh backlog đang giảm theo dự báo, không chỉ chuyển từ ready sang unacked.

## 24. Runbook B — Queue backlog và processing SLO bị vi phạm

**Alert:** `OrdersOldestPendingAgeExceeded` hoặc `RabbitMQOrdersBacklogGrowing`.

### Bước 1: Khoanh vùng

- `ready` tăng hay `unacked` tăng?
- Consumer count và active count có thay đổi?
- Consumer capacity thấp hay vẫn cao?
- Arrival rate so với **unique business commit rate** thế nào?
- DLQ/retry tăng, có poison event không?
- Quorum queue có leader/majority và broker có alarms không?

### Bước 2: Chẩn đoán root cause

| Dấu hiệu | Giả thuyết ưu tiên |
| --- | --- |
| Consumers=0, ready cao | Listener không đăng ký, app down, quyền sai |
| Consumers>0, unacked gần prefetch, ACK thấp | Processing/DB/API chậm, thread pool nghẽn |
| Consumer capacity thấp, DB pool 100% | Downstream bottleneck, tăng consumer có thể làm tệ |
| Publisher confirms chậm, broker alarm | Resource pressure/quorum/network |
| Redelivery cao, business success thấp | Retry loop, poison message |
| Queue ready=0, business age cao | Sai routing, message ở unacked/DLQ, publisher không gửi |
| SAC bật, nhiều consumers chờ | Chỉ một consumer active; tăng pods chưa cải thiện throughput |

### Bước 3: Can thiệp có kiểm soát

1. Khôi phục consumer nếu không có registered consumers.
2. Tối ưu database/API khi downstream là giới hạn.
3. Tăng concurrency/pods **theo từng nấc** nếu còn headroom.
4. Điều chỉnh prefetch theo measured ACK latency, tránh unlimited buffer.
5. Dùng bounded retry/DLQ, không tạo vòng lặp requeue.
6. Nếu single queue leader là bottleneck, xem xét sharding/multi-queue architecture.
7. Quan sát 15–30 phút hoặc theo SLO, rollback nếu latency/DB locks tăng.

### Bước 4: Đóng incident

Báo cáo tốc độ drain, dự báo thời gian hết backlog, business p95/p99 và event IDs đã xử lý. Không đóng chỉ vì queue depth tạm giảm do consumer đã nhận rất nhiều messages nhưng chưa ACK.

## 25. Runbook C — Quorum unavailable hoặc node maintenance nguy hiểm

**Tình huống:** ba replica quorum queue, còn 1/3 online hoặc có network partition.

### Bước 1: Xác minh topology

```bash
rabbitmqctl cluster_status
rabbitmq-queues quorum_status -p orders orders.created.q
rabbitmq-diagnostics -q alarms

# Đánh giá an toàn trước maintenance, KHÔNG coi là liveness:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Lấy góc nhìn từ các nodes còn sống, quan sát leader/member và network partitions. Cluster có ba nodes **không mặc định** mọi queue có ba replicas.

### Bước 2: Hành động ưu tiên

- Ngừng rolling restarts/evictions có thể làm giảm online members.
- Phục hồi network và node/volume cũ trước, giữ nguyên data.
- Nếu thiếu disk/memory, điều tra capacity mà không purge/xóa dữ liệu tùy tiện.
- Tham khảo runbook recovery đúng RabbitMQ version và queue type.
- Theo dõi publisher confirms và các attempts `IN_DOUBT` để đối soát.

### Bước 3: Tuyệt đối tránh

**Không** dùng `rabbitmqctl reset`, `forget_cluster_node`, xóa PVC hoặc force recovery chỉ vì cần trả dashboard về xanh. Đây là thay đổi membership/storage có rủi ro dữ liệu, đòi hỏi quy trình DR được review.

### Bước 4: Recovery criteria

Queue có leader và majority online; publisher confirms hoạt động; consumers ACK/business commit; backlog bắt đầu giảm; ledger được đối soát. Quorum recovery không đồng nghĩa mọi in-doubt attempts là “chưa gửi”.

## 26. Runbook D — Publisher failures và DLQ growth

### Publisher confirm/return tăng

1. Xem lỗi kết nối, TLS, vhost permissions và AMQP channel close.
2. Kiểm tra quorum queue destination, cluster alarms và disk pressure.
3. Xác minh exchange, binding, routing key và mandatory returns.
4. Phân loại `RETURNED` vs `NACKED` vs `IN_DOUBT`.
5. Nếu cần replay, dùng outbox và **giữ nguyên logical event ID**; consumer phải idempotent.
6. Kiểm tra event nào đã được broker confirm nhưng business chưa commit.

### DLQ tăng

1. Kiểm tra message schema/content type và lỗi consumer; không log secrets/PII.
2. Phân biệt transient downstream outage với validation/permanent errors.
3. Xác minh retry count, delivery limit, dead-letter policy và DLX binding.
4. Dừng replay tự động nếu đang tạo poison loop.
5. Sửa nguyên nhân, replay theo batch với rate limit và dedup.
6. Đối soát mỗi logical event với business ledger sau replay.

**Không dùng queue purge để “resolve alert” khi chưa đánh giá dữ liệu**. Thay đổi TTL/overflow/DLX trong incident cũng cần change record vì có thể làm message bị loại ngoài ý muốn.

## 27. Kubernetes liveness/readiness không phải Alertmanager rule

Kubernetes probes quyết định việc điều phối process/traffic; Prometheus alerts quyết định người trực cần can thiệp. **Không biến cảnh báo queue thiếu quorum thành liveness restart node**.

RabbitMQ Cluster Operator có thể dùng TCP readiness probe trên cổng AMQP và không cấu hình liveness probe, nhằm tránh restart storm và startup deadlock. Điều này **không chứng minh cluster khỏe**, vì cluster/queue health phải được đo riêng.

Ví dụ readiness nhẹ:

```yaml
readinessProbe:
  tcpSocket:
    port: 5672
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Đây là fragment của container, không phải StatefulSet/Operator manifest hoàn chỉnh. Nếu dùng operator, ưu tiên cấu hình probe mặc định/phù hợp phiên bản; không tự thay đổi chỉ vì muốn “health sâu hơn”.

### Vì sao không đưa resource alarm vào liveness?

Memory/disk alarm có thể do spike tải hoặc một failure domain khác. Nếu liveness fail và Kubernetes restart hàng loạt RabbitMQ pods, bạn có thể làm mất quorum rồi kéo dài sự cố. Thay vì restart, cần **alert + runbook capacity/quorum**.

Một ứng dụng Spring Boot cũng không nên đưa RabbitMQ dependency vào **liveness** một cách mù quáng: một broker outage có thể khiến toàn bộ application pods restart liên tục, không giúp khôi phục broker.

## 28. Spring AMQP: instrument outcome có ý nghĩa cho alerts

Các broker metrics chỉ cho biết trạng thái RabbitMQ. Ứng dụng Java/Spring AMQP cần instrument kết quả logic.

Ví dụ publisher với correlated confirms:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5671,rmq2.internal:5671,rmq3.internal:5671
    virtual-host: orders
    username: orders_producer
    password: ${RABBITMQ_PRODUCER_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Đây là **configuration minh họa**. Cần kết nối TLS/trust CA đúng, secrets injection, topology, ledger/outbox và proper Spring AMQP version.

### Publisher classification sample

```java
package com.example.orders.messaging;

import io.micrometer.core.instrument.MeterRegistry;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class InstrumentedOrderPublisher {

    private final RabbitTemplate template;
    private final MeterRegistry metrics;

    public InstrumentedOrderPublisher(RabbitTemplate template,
                                      MeterRegistry metrics) {
        this.template = template;
        this.metrics = metrics;
    }

    public enum Outcome {
        CONFIRMED_ROUTED, RETURNED, NACKED, IN_DOUBT
    }

    public Outcome publish(String eventId, String payload)
            throws InterruptedException {
        CorrelationData attempt = new CorrelationData(
                eventId + ":" + UUID.randomUUID());

        Outcome outcome;
        try {
            template.convertAndSend(
                    "orders.events", "orders.created", payload,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    attempt);

            CorrelationData.Confirm confirm =
                    attempt.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                outcome = Outcome.NACKED;
            } else if (attempt.getReturned() != null) {
                outcome = Outcome.RETURNED;
            } else {
                outcome = Outcome.CONFIRMED_ROUTED;
            }
        } catch (TimeoutException
                 | java.util.concurrent.ExecutionException
                 | org.springframework.amqp.AmqpException failure) {
            // Broker có thể đã commit nhưng confirm chưa đến.
            outcome = Outcome.IN_DOUBT;
        }

        metrics.counter(
                "app.rabbitmq.publisher.attempts",
                "service", "order-producer",
                "outcome", outcome.name().toLowerCase()
        ).increment();

        return outcome;
    }
}
```

**Giới hạn:** Ví dụ chờ confirm đồng bộ để người học thấy mốc; production tải cao nên dùng async confirms, giới hạn in-flight và outbox. Nếu `InterruptedException` xảy ra, caller cần giữ trạng thái **IN_DOUBT** trong ledger, khôi phục interrupt hoặc xử lý đúng lifecycle. Code không log secret, và không sử dụng `eventId` làm label metric.

Khi vào Prometheus, Micrometer có thể chuyển tên metric dạng dấu chấm thành tên phù hợp, nhưng **phải kiểm tra tên thực sự sau export**, không suy ra chắc chắn từ Java builder.

### Consumer business outcomes

```java
package com.example.orders.messaging;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InstrumentedOrderListener {

    private final OrderService service;
    private final MeterRegistry meters;

    public InstrumentedOrderListener(OrderService service,
                                     MeterRegistry meters) {
        this.service = service;
        this.meters = meters;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(OrderCreatedEvent event) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "failure";

        try {
            // processOnce phải commit/idempotent trước khi method returns.
            service.processOnce(event);
            outcome = "success";
        } finally {
            sample.stop(Timer.builder("app.orders.processing.duration")
                    .tag("outcome", outcome)
                    .register(meters));
            meters.counter("app.orders.processing.attempts",
                    "outcome", outcome).increment();
        }
        // Spring AUTO ACK khi listener synchronous return thành công.
    }
}
```

`OrderCreatedEvent`, `OrderService` và transaction là thành phần ứng dụng định nghĩa; snippet **không phải project compile độc lập**. Nếu `processOnce` xác định duplicate ID và bỏ qua side effect, nên instrument `outcome=duplicate` riêng, tránh đếm như một business success mới. Listener không được nuốt exception rồi return khi transaction chưa thành công.

### Luồng metric

```mermaid
sequenceDiagram
    participant P as Java Producer
    participant R as RabbitMQ
    participant C as Spring Consumer
    participant D as Business DB
    participant M as Metrics/Prometheus
    P->>R: Publish eventId
    R-->>P: Publisher confirm
    P->>M: attempt outcome
    R->>C: Deliver
    C->>D: Commit business transaction
    D-->>C: COMMIT
    C-->>R: ACK
    C->>M: processing outcome and duration
    R->>M: queue ready/unacked/consumer metrics
```

## 29. Thiết kế alert chống cardinality explosion và rò rỉ dữ liệu

Trong Prometheus, labels tạo các time series mới. **Không** gắn:

- `messageId`, order ID, customer ID.
- JWT access token, password hoặc private endpoint credentials.
- Dynamic error message/stack trace.
- Từng routing key động với số lượng rất lớn.
- Correlation ID hoặc trace ID lên mọi counter.

Thay bằng labels có số giá trị có thể kiểm soát: `cluster`, `vhost`, `queue` thuộc danh mục đã duyệt, `service`, `team`, `outcome`, `severity`.

Với RabbitMQ cluster rất nhiều temporary queues, filter queues trong `/metrics/detailed` để chỉ lấy critical resources, hoặc theo dõi aggregated metrics ở tần suất phù hợp. Không scrape `/metrics/per-object` mỗi giây trên hàng chục nghìn queues chỉ để hiển thị mọi object.

### Label hygiene

| Label | Nên dùng? | Lý do |
| --- | --- | --- |
| `cluster` | Có | Tách các RabbitMQ clusters |
| `vhost` | Có, nếu scope phù hợp | Tách tenant/ứng dụng |
| `queue` | Có với critical queues | Hành động trực tiếp |
| `service` | Có | Ownership |
| `team` | Có | Alert routing |
| `outcome` | Có với tập giá trị nhỏ | Phân loại confirmed/returned/nacked |
| `eventId` | **Không** | Cardinality và privacy |
| `user_email` | **Không** | PII |
| `error_message` | **Không** | High cardinality; có thể lộ secrets |

## 30. Kiểm thử alert có hệ thống trước khi trực production

Một alert **chưa được test** có thể im lặng đúng lúc sự cố hoặc báo quá nhiều lần trong traffic bình thường.

### Kiểm thử cú pháp

```bash
# Ví dụ trên máy CI có cài promtool, không phải lệnh phải chạy trong bài.
promtool check rules rabbitmq-alerts.yml

# Kiểm tra cấu hình Alertmanager nếu có amtool:
amtool check-config alertmanager.yml
```

Đây là lệnh tham khảo cho pipeline. Worker STEP 4 chỉ viết Markdown, không chạy shell/CI trong nhiệm vụ này.

### Kiểm thử biểu thức

Prometheus hỗ trợ `promtool test rules` với unit test file. Một ví dụ giản lược để kiểm tra alert telemetry:

```yaml
rule_files:
  - rabbitmq-alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="rabbitmq-node",cluster="orders-prod",instance="rmq1"}'
        values: '1 0 0 0 0'
    alert_rule_test:
      - eval_time: 1m
        alertname: RabbitMQMetricsTargetDown
        exp_alerts: []
      - eval_time: 4m
        alertname: RabbitMQMetricsTargetDown
        exp_alerts:
          - exp_labels:
              job: rabbitmq-node
              cluster: orders-prod
              instance: rmq1
              severity: warning
              team: platform
            exp_annotations:
              summary: "Prometheus cannot scrape a RabbitMQ node exporter"
              description: "Inspect exporter, network, node process and TLS."
              runbook_url: "https://runbooks.example.net/rabbitmq/metrics-target-down"
```

Đây là **test mẫu gắn với alert `RabbitMQMetricsTargetDown` ở mục 19**. Khi dùng thật, cần đồng bộ đầy đủ labels/annotations, version promtool và thời điểm evaluation; có thể thêm nhiều tests cho mốc đúng trước/sau `for`.

### Kiểm thử tình huống thực tế trong lab

| Fault injection | Alert mong đợi | Alert không nên xảy ra |
| --- | --- | --- |
| Dừng consumer, có backlog | NoConsumersWithBacklog sau `for` | Broker quorum unavailable nếu queue vẫn khỏe |
| Burst 30 giây rồi hết | Dashboard thể hiện spike | Critical page khi rule yêu cầu duy trì 10 phút |
| DB pool bị nghẽn | Unacked/age tăng, consumer slowdown | Auto-restart RabbitMQ node |
| Xóa binding của test | Publisher mandatory returns | “No consumers” nếu consumers vẫn đăng ký |
| Dừng một quorum follower | Reduced redundancy | “All queues lost” nếu majority còn |
| Dừng thêm member làm mất quorum | Critical quorum unavailable | Auto-purge/force-recovery |
| Mất Prometheus scrape | MetricsTargetDown | ConsumerCapacity=0 nếu không có sample thật |
| Requeue poison message | Redelivery/processing failure/DLQ tăng | Business success rate ảo |
| Test DLQ đúng contract | DLQ growth warning | Tự replay vô hạn |
| Consumer crash sau DB commit | Duplicate delivery nhưng idempotent | Double business effect |
| Silence có hạn trong maintenance | Không gửi notification đã duyệt | Không tắt luôn rule/data collection |

Không inject fault trên production hoặc cluster dùng chung khi chưa được phê duyệt. Lab nên có queue/vhost/credentials riêng và kế hoạch cleanup/recovery.

## 31. Quy trình đánh giá chất lượng alert

Một đợt review alert hàng tháng có thể dùng các chỉ số:

- Bao nhiêu alerts firing? Bao nhiêu lần đánh thức on-call?
- Tỷ lệ **actionable** so với noise (không có hành động cần thiết)?
- Mean time to detect (MTTD) và mean time to mitigate (MTTM).
- Bao nhiêu incidents bị bỏ lỡ do metric missing, threshold sai hoặc `for` quá dài?
- Sau rollout mới, alerts nào lặp lại do cùng root cause?
- Tỷ lệ alerts có owner, runbook URL thực và dashboard link còn hoạt động?
- Runbook nào chứa lệnh rủi ro như purge/reset không có điều kiện bảo vệ?
- Có periodic test và unit tests cho các rule quan trọng không?
- Có SLO/error budget giúp điều chỉnh severity không?
- Có correlation giữa alerts RabbitMQ và business outcomes không?

### Cải tiến theo vòng lặp

```mermaid
flowchart LR
    I[Incident or drill] --> E[Evidence: metrics and timeline]
    E --> R[Review threshold / for / scope]
    R --> T[Unit test + lab fault test]
    T --> D[Deploy rule + runbook]
    D --> O[Observe noise and missed incidents]
    O --> I
```

Không chỉnh alert chỉ theo mục tiêu “giảm số trang” mà bỏ qua missed incidents. Mục tiêu là **phát hiện vấn đề kịp thời với ít cảnh báo gây nhiễu**, bảo đảm người trực biết cách giải quyết.

## 32. Bài thực hành tổng hợp: cảnh báo cho hệ thống đơn hàng

**Bối cảnh:** Hệ thống có cluster RabbitMQ ba nodes; queue `orders.created.q` là quorum, có Spring Boot consumers. SLO: 99,5% logical order events hoàn tất trong 5 phút; mất một node được phép gây gián đoạn ngắn nhưng không được mất confirmed events trong fault model đã định.

### Phần A — Xây dựng tiêu chí vận hành

1. Liệt kê critical queues, vhosts, consumers, publisher và owners.
2. Phân biệt **node readiness**, **quorum health**, **business processing SLO**.
3. Chọn 5–7 alerts có giá trị thay vì bật mọi ngưỡng mặc định.
4. Viết bảng điều kiện cho từng alert: source, expr, threshold, `for`, severity, owner, runbook.
5. Ghi rõ metric nào do RabbitMQ exporter cung cấp và metric nào app phải instrument.

### Phần B — Triển khai telemetry

1. Bật RabbitMQ Prometheus plugin trong cluster lab.
2. Scrape mọi node; dùng detailed endpoint có lọc critical queue.
3. Kiểm tra labels `cluster/vhost/queue` và metric family đã được export.
4. Spring Boot đo publisher outcomes, consumer processing duration, business commits, oldest pending age.
5. Tạo dashboard ready/unacked, consumers, consumer capacity, confirm/ACK, retry/DLQ và SLO.

### Phần C — Viết rules và Alertmanager

1. Viết `NoConsumersWithBacklog` có `ready>0` và `consumers=0`, `for:5m`.
2. Viết alert backlog growth có điều kiện age hoặc trend.
3. Viết alert publisher in-doubt/returns có minimum traffic.
4. Viết warning reduced redundancy và critical missing quorum cho critical queue.
5. Viết telemetry target down tách riêng.
6. Cấu hình Alertmanager route theo team, grouping và inhibition có scope; không suppress business SLO.
7. Thêm runbook URLs thực trong môi trường bài thực hành.

### Phần D — Kiểm thử

1. Dùng `promtool check rules` và unit test qua `promtool test rules`.
2. Dừng consumer trong lab: rule no consumer phải pending trước khi firing đúng `for`.
3. Tạo spike ngắn: critical alert không firing.
4. Tạo DB slowdown: unacked/backlog age tăng, runbook chỉ đúng downstream bottleneck.
5. Giả lập queue mất majority: alert critical nhưng không restart node còn giữ quorum.
6. Làm mất scrape: alert telemetry target down, không kết luận broker data plane chắc chắn down.
7. Khôi phục: alerts tự resolve, đo backlog drain, business SLO và data reconciliation.

### Phần E — Báo cáo

Báo cáo cần:

| Trường | Yêu cầu |
| --- | --- |
| SLO | Chỉ tiêu và định nghĩa good/bad events |
| Alert rule | Expr, ngưỡng, `for`, label scope, severity |
| Verification | PromQL/CLI, timestamps, target freshness |
| Runbook | Link thực, owner, safe actions |
| Positive test | Fault thật khiến rule firing đúng |
| Negative test | Spike/idle không gây false page |
| Recovery | Khi nào state resolved, backlog/SLO phục hồi |
| Data correctness | Confirmed logical IDs, retries, DLQ, idempotency |
| Improvement | Tuning cần làm, trade-off và kế hoạch review |

### Tiêu chí đạt

Bài thực hành hoàn thành khi mỗi alert có **ý nghĩa rõ, dữ liệu nguồn đúng, ngưỡng có lý do, thời gian duy trì phù hợp với SLO, người chịu trách nhiệm và runbook an toàn**, đồng thời đã kiểm thử rằng hệ thống **không báo quá mức** khi queue idle, traffic burst ngắn hoặc metrics tạm thiếu.

## 33. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Alert `ready>0` ngay lập tức | Pager mỗi burst hợp lệ | Kết hợp tuổi backlog, trend và `for` |
| Consumer capacity thấp = CPU cao | Chẩn đoán sai | Xem delivery slots, prefetch, downstream |
| `consumers=0` luôn là sự cố | Queue batch idle cũng alert | Kết hợp backlog/SLO hoặc contract cần luôn sẵn |
| Dùng `up==0` để tuyên bố mọi queue mất | Exporter có thể lỗi riêng | Alert telemetry tách data plane |
| Metric missing bị coi là giá trị 0 | Mất cảnh báo thật | `absent_over_time` và expected inventory |
| Dùng `for:30m` cho sự cố cần phản ứng trong 2 phút | Báo quá trễ | Đặt deadline theo SLO và impact |
| Nhầm `rate[5m]` với `for:5m` | Rule sai semantics | Phân biệt measurement window và persistence |
| Dùng raw counter như rate | Threshold thay đổi theo uptime | `rate`/`increase` có cửa sổ |
| Cộng queue gauge từ nhiều nodes | Đếm đôi | Xác định owner và dedup |
| Không tính leader change/counter reset | Fake spikes/zero | Freshness, ownership-aware recording rules |
| Không scrape mọi nodes | Mất alarm/resource metrics | Scrape từng node |
| Scrape `per-object` mọi giây ở cluster lớn | Overhead/cardinality | Detailed filtered metrics |
| Alertmanager group quá rộng | Một queue critical bị chìm trong nhiều alerts | Group labels theo scope và impact |
| Inhibit business SLO khi cluster alert firing | Giấu tác động tới người dùng | Giữ SLO visible, chỉ giảm duplicate pages |
| Silence vô thời hạn | Bỏ lỡ sự cố mới | Owner, expiry và audit |
| Chỉ gắn text “check logs” | Không hành động được | Runbook có quy trình xác minh/khôi phục |
| Auto-restart node quorum-critical | Có thể làm mất majority | Dùng quorum-critical check cho maintenance |
| Purge queue/DLQ để làm dashboard xanh | Mất dữ liệu/đối soát | Replay có kiểm soát, idempotency |
| Retry message in-doubt bằng ID mới | Double business effect | Outbox, event ID ổn định |
| Coi publisher confirm là consumer đã xử lý | Sai SLO | Đo commit và ACK độc lập |
| Coi ACK cao là business success cao | Consumer có thể ACK sớm/duplicate | Unique committed IDs |
| Dùng eventId làm metric label | Bùng nổ series và rò rỉ dữ liệu | Low-cardinality tags |
| Deploy rules không unit test | False positives/missing incidents | `promtool test rules` + fault drill |
| Một threshold cho mọi queue | Noise và bỏ sót SLA | SLO/traffic/priority theo service |

## 34. Câu hỏi tự kiểm tra

1. Một alert “actionable” cần những trường gì ngoài metric và threshold?
2. Sự khác nhau giữa `rate(metric[5m])` và `for:5m` là gì?
3. `for` có thể làm mất cảnh báo sự cố ngắn nhưng nghiêm trọng không?
4. Tại sao `messages_ready>100` không đủ để kết luận hệ thống thiếu năng lực xử lý?
5. Phân biệt warning và critical dựa trên những yếu tố nào?
6. Consumer capacity 100% khi queue rỗng có chứng minh xử lý đúng SLO không?
7. Vì sao alert “no consumers” nên kết hợp backlog hoặc yêu cầu dịch vụ luôn sẵn?
8. Vì sao queue có `ready=0` vẫn có thể chưa xử lý xong nghiệp vụ?
9. Counter cần dùng `rate` khi cảnh báo tốc độ vì sao?
10. Mất scrape Prometheus có chứng minh RabbitMQ data plane hỏng không?
11. Nếu queue bị xóa và metric biến mất, quy tắc `consumers==0` có thể bỏ sót không?
12. Tại sao không cộng mọi queue gauges được scrape từ nhiều nodes?
13. Quorum-critical là lỗi node hay cảnh báo không nên shutdown node?
14. Mất 2/3 quorum queue replicas có thể gây điều gì?
15. Publisher confirm timeout có nghĩa chắc chắn message đã mất không?
16. Vì sao `RETURNED` cần alert riêng?
17. Làm thế nào để không nhầm DLQ depth với số logical failed events?
18. Cảnh báo consumer xử lý chậm cần kết hợp những metric nào?
19. Khi database pool bão hòa, tăng consumers có thể gây hậu quả gì?
20. `group_wait` khác `for` ở đâu?
21. Inhibition và silence khác nhau thế nào?
22. Vì sao không inhibit toàn bộ business SLO alerts khi cluster gặp lỗi?
23. Một runbook phải ghi rõ những hành động rủi ro nào cần tránh?
24. Khi nào cần đo burn rate thay vì static backlog threshold?
25. Vì sao error budget cần business ledger chứ không chỉ `ready/unacked`?
26. Nếu `app_orders_oldest_pending_age_seconds` không tồn tại, nên hành động ra sao?
27. Các metric labels nào có nguy cơ tăng cardinality hoặc lộ PII?
28. Tại sao test alert phải có cả positive và negative cases?
29. Một cảnh báo có thể được xem là đã phục hồi chỉ vì `TCP:5672` mở không?
30. Trước khi đóng incident, phải kiểm tra những bằng chứng dữ liệu/nghiệp vụ nào?

## 35. Ghi nhớ

**Cảnh báo RabbitMQ có giá trị khi dẫn tới hành động đúng.** Mỗi alert cần một câu hỏi vận hành cụ thể, nguồn metric đáng tin, threshold có lý do từ SLO/capacity, `for` đủ để lọc dao động nhưng không làm báo trễ, severity rõ, owner và runbook có bước xác minh/khôi phục. **`for` là thời gian điều kiện duy trì; `rate[5m]` là cửa sổ đo; `group_wait` là thời gian gom notification.**

RabbitMQ cần được quan sát theo nhiều tầng: **node/cluster/quorum, queue ready/unacked/consumers/ACK, publisher confirms/returns/in-doubt, consumer processing và business SLO**. Một port TCP mở, một exporter `up`, một queue rỗng hoặc consumer capacity 100% không chứng minh workflow đã hoàn tất. Mất metric không đồng nghĩa metric bằng 0; không dùng liveness restart node để “chữa” quorum-critical hay resource alarm.

Với Java/Spring AMQP, đo outcomes bằng Micrometer, giữ event ID ổn định, dùng publisher confirms và consumer ACK sau business COMMIT, retry/DLQ và idempotency. Định kỳ kiểm thử alerts bằng rule tests/fault drills, review noise và missed incidents, liên kết với runbook, và **đối soát kết quả nghiệp vụ** trước khi khẳng định hệ thống đã phục hồi.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management and HTTP API](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — Consumer Capacity and Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Memory Alarms](https://www.rabbitmq.com/docs/memory)
- [RabbitMQ — Disk Alarms](https://www.rabbitmq.com/docs/disk-alarms)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Unit Testing for Rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Query Functions (rate, delta, absent)](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
