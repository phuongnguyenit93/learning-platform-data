# Hoàn thiện tài liệu về giả thiết, giới hạn và cách vận hành

## 1. Mục tiêu dự án

Một dataflow pipeline có thể chạy đúng trong môi trường phát triển nhưng vẫn khó vận hành nếu nhóm chưa thống nhất dữ liệu đầu vào có nghĩa gì, nhánh nào bắt buộc, queue được phép tăng tới đâu, lỗi nào được retry, khi nào phải cách ly record và ai chịu trách nhiệm khi pipeline mất khả năng bắt kịp dữ liệu.

Trong dự án này, bạn hoàn thiện một **bộ tài liệu vận hành** cho một pipeline dataflow. Bộ tài liệu phải giúp một kỹ sư mới trả lời được:

- Pipeline nhận dữ liệu gì và tạo ra kết quả nào?
- Những giả thiết nào đang được dùng để thiết kế graph?
- Giới hạn tài nguyên, concurrency, state và throughput là bao nhiêu?
- Khi dependency chậm, checkpoint lỗi hoặc backlog tăng thì phải làm gì?
- Làm sao biết pipeline đang khỏe, sắp quá tải hoặc đã vi phạm SLO?
- Có thể deploy, rollback và restore state theo quy trình nào?
- Thông tin nào đã được đo, thông tin nào vẫn là giả thiết cần xác minh?

Sản phẩm cuối là một tài liệu có cấu trúc, sơ đồ graph, bảng giới hạn, SLO, runbook, ví dụ cấu hình và checklist bàn giao. Các giá trị số trong ví dụ là **giá trị minh họa để thực hành**; khi áp dụng cho hệ thống thật, phải thay bằng số đo, quota và quyết định đã được phê duyệt.

## 2. Bối cảnh pipeline mẫu

Dùng một pipeline xử lý đơn hàng để làm ví dụ xuyên suốt:

```mermaid
flowchart TD
    S["Order source"] --> D["Decode and schema check"]
    D --> V["Validate order"]
    V -->|valid| F{"Fan-out"}
    V -->|invalid| Q["Quarantine / DLQ"]
    F --> I["Inventory lookup"]
    F --> P["Pricing lookup"]
    I --> J["Join by eventId"]
    P --> J
    J --> C["Calculate order total"]
    C --> K["Idempotent sink"]
    K --> A["Commit / acknowledgement"]
```

Pipeline nhận order event, kiểm tra schema và dữ liệu bắt buộc, sau đó gọi hai nhánh độc lập:

- **Inventory:** kiểm tra thông tin tồn kho theo các sản phẩm trong đơn.
- **Pricing:** lấy giá và chính sách áp dụng cho đơn hàng.

Join chỉ tạo kết quả khi có đủ hai kết quả hợp lệ cho cùng event. Node tính tổng tiền sau đó ghi kết quả vào sink. Record sai schema hoặc vi phạm contract được chuyển sang quarantine/DLQ để điều tra.

Đây là graph minh họa để hoàn thiện tài liệu. Không giả định hệ thống thật đang dùng Kafka, PostgreSQL, một cloud provider hay một framework cụ thể. Trong tài liệu của hệ thống thật, thay tên source, sink, runtime và dependency bằng thành phần đã xác minh.

## 3. Kết quả cần bàn giao

| Thành phần | Câu hỏi cần trả lời | Bằng chứng cần có |
|---|---|---|
| System overview | Graph làm gì, ranh giới ở đâu? | Sơ đồ, owner, dependency |
| Assumptions | Thiết kế dựa trên điều kiện nào? | Danh sách giả thiết và cách xác minh |
| Data contract | Event hợp lệ có cấu trúc gì? | Schema, invariant, version policy |
| Execution semantics | Join, ordering, retry, failure hoạt động ra sao? | Quy tắc được mô tả rõ |
| Limits | Hệ thống giới hạn tải và tài nguyên thế nào? | Config, quota, benchmark |
| Observability | Làm sao nhận biết tình trạng? | Metrics, traces, logs, dashboard |
| SLO and alerts | Khi nào được xem là đạt hoặc vi phạm? | SLO, ngưỡng, thời gian duy trì |
| Runbooks | Khi có sự cố cần làm gì? | Các bước chẩn đoán và phục hồi |
| Deployment | Deploy, rollback và restore thế nào? | Quy trình, điều kiện dừng |
| Ownership | Ai vận hành và escalation tới đâu? | Team/role/contact được xác nhận |
| Review | Khi nào tài liệu cần cập nhật? | Version, ngày review, change trigger |

Không ghi “đã xác minh” nếu chỉ mới suy luận từ thiết kế. Mỗi thông tin nên được đánh dấu là `MEASURED`, `CONFIGURED`, `ASSUMED`, `TARGET` hoặc `UNKNOWN`.

## 4. Phân biệt giả thiết, cấu hình, mục tiêu và số đo

Đây là quy tắc quan trọng nhất của bộ tài liệu. Một con số có thể là giới hạn đã cấu hình, mục tiêu thiết kế hoặc kết quả benchmark; ba loại này không thể thay thế cho nhau.

| Nhãn | Ý nghĩa | Ví dụ |
|---|---|---|
| `ASSUMED` | Giả thiết dùng để thiết kế, chưa có bằng chứng đầy đủ | Source có thể replay event theo offset |
| `CONFIGURED` | Giá trị hiện đang được cấu hình | Queue capacity = 10.000 record |
| `TARGET` | Mục tiêu cần đạt | p99 dưới 2 giây |
| `MEASURED` | Kết quả đo trong điều kiện ghi rõ | p99 = 1,4 giây ở 2.000 event/s |
| `UNKNOWN` | Chưa có dữ liệu đáng tin cậy | Restore time khi mất toàn bộ worker |

Mỗi mục quan trọng nên có nguồn, người xác nhận và ngày kiểm tra. Nếu một `ASSUMED` ảnh hưởng tới durability, ordering hoặc correctness, cần tạo công việc xác minh trước khi production rollout.

Ví dụ bảng theo dõi:

| ID | Nội dung | Nhãn | Cách xác minh | Trạng thái |
|---|---|---|---|---|
| A-01 | Source hỗ trợ replay theo offset | ASSUMED | Thử restart consumer từ checkpoint | Chưa xác minh |
| A-02 | Sink hỗ trợ idempotency key | ASSUMED | Kiểm thử ghi lặp cùng eventId | Chưa xác minh |
| C-01 | Max in-flight = 4.096 | CONFIGURED | Đọc config runtime | Cần đối chiếu deployment |
| T-01 | p99 dưới 2 giây | TARGET | Load test theo workload chuẩn | Chưa đo |
| M-01 | p99 = 1,4 giây ở 2.000 event/s | MEASURED | Benchmark run ID và dashboard | Ví dụ minh họa |

## 5. System overview và ranh giới trách nhiệm

Tài liệu phải mô tả rõ hệ thống bắt đầu và kết thúc ở đâu.

### 5.1. Ranh giới đầu vào

Ghi source system và protocol; topic/stream/endpoint hoặc logical source name; schema registry hoặc nguồn định nghĩa schema; cách phân partition và consumer group; source offset/ack semantics; retention và khả năng replay; team chịu trách nhiệm khi source không khả dụng.

### 5.2. Ranh giới đầu ra

Ghi sink system và protocol; điều kiện được xem là ghi thành công; commit/ack semantics; idempotency key hoặc deduplication policy; nơi lưu record lỗi và cách replay; owner khi sink từ chối hoặc ghi chậm.

### 5.3. Dependency bên ngoài

Với inventory, pricing hoặc service khác, ghi endpoint/service identity, timeout, quota, authentication owner, health signal và hành vi khi dependency lỗi. Không đưa secret, token hoặc credential vào tài liệu.

### 5.4. Ownership

Phân biệt owner của pipeline, source, sink và dependency. Một sự cố có thể bắt đầu ở service khác nhưng tác động xuất hiện trong dataflow graph. Runbook cần cho biết team nào điều tra từng ranh giới.

## 6. Ghi lại giả thiết về dữ liệu và delivery

Ví dụ baseline cho pipeline đơn hàng:

| Giả thiết | Lựa chọn trong ví dụ | Tác động nếu sai |
|---|---|---|
| Event có định danh ổn định | Mỗi event có `eventId` duy nhất | Không deduplicate/reconcile chính xác |
| Order có khóa nghiệp vụ | Dùng `orderId` | Không bảo đảm thứ tự theo đơn |
| Delivery | At-least-once | Có thể nhận duplicate |
| Replay | Source giữ event đủ lâu để replay | Không phục hồi được backlog cũ |
| Event time | Timestamp UTC | Window/late event xử lý sai |
| Schema | Có `schemaVersion` | Consumer mới có thể đọc sai payload cũ |
| Dependency | Inventory và pricing có timeout hữu hạn | Join có thể giữ state vô hạn |
| Sink | Có idempotency theo `eventId` | Retry có thể tạo side effect trùng |

Đây là giả thiết của bài thực hành, không phải cam kết của mọi runtime. Khi triển khai thật, xác minh từng mục bằng tài liệu source/sink, contract test và recovery drill.

### 6.1. Delivery semantics

Baseline chọn **at-least-once delivery kết hợp idempotent sink**. Event có thể được xử lý lại sau retry hoặc restore. Sink phải nhận diện cùng `eventId` và tránh tạo side effect trùng.

Không tuyên bố exactly-once chỉ vì runtime có checkpoint. Exactly-once end-to-end còn phụ thuộc source offset, operator state, sink transaction/commit protocol và external side effect.

### 6.2. Ordering

Trong ví dụ, ordering chỉ được yêu cầu trong cùng `orderId` nếu source partitioner và các operator bảo toàn thứ tự đó. Không giả định global ordering giữa mọi order. Nếu join hoặc asynchronous branch có thể hoàn tất khác thứ tự, phải ghép theo key/event ID thay vì vị trí đến.

### 6.3. Late và duplicate event

Định nghĩa duplicate được nhận diện bằng `eventId` hoặc business key/version; event đến muộn được xử lý, cách ly hay bỏ qua theo event-time policy; event thiếu timestamp được quarantine; replay giữ nguyên event ID và schema version để sink idempotency hoạt động.

Không tự chọn late-event window hoặc retention khi chưa biết yêu cầu nghiệp vụ.

## 7. Data contract và invariant

Ví dụ event:

```json
{
  "eventId": "evt-2026-000042",
  "schemaVersion": 2,
  "orderId": "ord-1042",
  "eventTime": "2026-12-06T10:15:30Z",
  "currency": "VND",
  "items": [
    {"productId": "sku-17", "quantity": 2},
    {"productId": "sku-29", "quantity": 1}
  ]
}
```

Contract cần mô tả:

| Field | Bắt buộc | Quy tắc |
|---|---|---|
| `eventId` | Có | Không rỗng, ổn định khi retry/replay |
| `schemaVersion` | Có | Version được consumer hỗ trợ |
| `orderId` | Có | Khóa nghiệp vụ, dùng để partition nếu cần ordering |
| `eventTime` | Có | ISO-8601 UTC, policy cho timestamp không hợp lệ |
| `currency` | Có | Mã tiền tệ nằm trong danh sách được hỗ trợ |
| `items` | Có | Có ít nhất một item |
| `productId` | Có | ID hợp lệ theo product catalog |
| `quantity` | Có | Số nguyên dương trong giới hạn nghiệp vụ |

### 7.1. Invariant

- Với cùng một cohort event và tại cùng thời điểm chốt số liệu, mỗi event phải nằm trong đúng một trạng thái: committed, rejected/quarantined, duplicate hoặc pending.
- Một `eventId` chỉ tạo tối đa một kết quả nghiệp vụ đã commit.
- Giá trị tiền phải dùng quy tắc precision/rounding được nghiệp vụ phê duyệt.
- Join chỉ ghép các kết quả thuộc cùng `eventId`.
- Kết quả ghi sink phải có schema version và trace/correlation context cần thiết.

Một conservation equation hữu ích cho cùng cohort, với các trạng thái loại trừ lẫn nhau:

\[
Received=Committed+Rejected+Duplicate+Pending
\]

Retry attempt không được tính thành event đầu vào mới. Điều chỉnh phương trình nếu hệ thống có drop có chủ đích hoặc partition replay; mọi hạng mục phải có metric và định nghĩa rõ ràng.

### 7.2. Schema evolution

Ghi compatibility policy: consumer mới có đọc schema cũ không, field mới có default không, field bị xóa cần migration nào, và khi nào phải tạo topic/version mới. Test schema cũ/mới trước rollout; không dựa vào việc JSON parser bỏ qua field lạ để kết luận tương thích.

### 7.3. Data classification

Đánh dấu field công khai, nội bộ, nhạy cảm hoặc định danh cá nhân theo chính sách tổ chức. Log chỉ ghi event ID, version và summary đã được phép; redact payload nhạy cảm và không log credential.

## 8. Execution semantics của graph

Tài liệu vận hành phải giải thích điều gì xảy ra khi các nhánh chạy khác tốc độ.

### 8.1. Fan-out

Một event tạo công việc cho inventory và pricing. Ghi rõ mỗi nhánh có concurrency limit, timeout, retry budget và metric riêng. Một nhánh chậm không được phép giữ tài nguyên vô hạn.

### 8.2. Join

Baseline yêu cầu cả inventory và pricing thành công cho cùng `eventId` trước khi tính tổng. Nếu một nhánh lỗi sau retry budget, event được đánh dấu failed/quarantined theo policy và không ghi kết quả thành công.

Join state cần TTL lớn hơn tổng thời gian tối đa của branch timeout, retry/backoff và độ lệch đến cho phép, cộng thêm safety margin. TTL quá ngắn có thể làm mất kết quả đến muộn; TTL quá dài làm state và checkpoint phình to.

### 8.3. Timeout và retry

Mỗi dependency cần timeout cho một attempt; số attempt tối đa; exponential backoff và jitter; danh sách lỗi transient được retry; lỗi permanent không retry; retry budget theo event và theo service; nơi ghi nhận exhausted event.

Không retry mọi exception. Validation error, schema incompatibility hoặc business rejection thường cần quarantine thay vì retry.

### 8.4. Cancellation

Nếu một branch lỗi, runtime có thể dừng chờ kết quả của event đó, nhưng cancellation không nhất thiết hủy được request đã gửi tới external service. Tài liệu phải phân biệt cancel future, cancel network request và rollback side effect.

### 8.5. Ordering và state

Nếu operator giữ state theo `orderId`, mọi thay đổi partitioning, parallelism hoặc key serializer có thể ảnh hưởng state assignment và ordering. Nêu rõ điều kiện migration và kiểm thử restore/rebalance.

## 9. Giới hạn tài nguyên và năng lực

Mỗi giới hạn phải có giá trị cấu hình, đơn vị, phạm vi áp dụng, lý do và cách xác minh. Bảng dưới dùng giá trị **minh họa**, không phải mặc định nên sao chép vào production.

| Hạng mục | Giá trị minh họa | Cách xác minh |
|---|---:|---|
| Payload tối đa | 256 KiB/event | Contract validation |
| Input target | 2.000 event/s sustained | Load test |
| Burst target | 5.000 event/s trong 60 giây | Spike test |
| Max in-flight | 4.096 event | Runtime gauge/config |
| Edge queue capacity | 10.000 record | Runtime config |
| Inventory concurrency | 64 request | Connection/pool metrics |
| Pricing concurrency | 64 request | Connection/pool metrics |
| Branch timeout | 500 ms/attempt | Config + trace |
| Retry attempts | 3 | Retry counter |
| Join state TTL | 10 phút | State backend/config |
| Checkpoint interval | 30 giây | Checkpoint metrics |
| Checkpoint timeout | 120 giây | Runtime config |
| Worker memory | 8 GiB/container | Container limit |

### 9.1. Giới hạn phải có đơn vị

Không ghi “queue tối đa 10.000” mà thiếu đơn vị. Đó là record, byte, request hay batch? Tương tự, concurrency là mỗi worker, mỗi process hay toàn cluster?

### 9.2. Capacity không bằng cấu hình

`CONFIGURED maxInFlight=4096` không chứng minh hệ thống xử lý ổn định 4.096 event. Capacity cần được đo ở tải đại diện, có state/checkpoint/dependency tương ứng và đạt SLO.

### 9.3. Ước lượng worker

Với service time trung bình S giây cho mỗi event trên một worker và arrival rate λ event/s, tải công việc gần đúng:

\[
Workers \geq \frac{\lambda \times S}{TargetUtilization}
\]

Ví dụ λ = 2.000 event/s, S = 0,02 s và utilization mục tiêu 0,7:

\[
Workers \geq \frac{2.000 \times 0,02}{0,7}\approx58
\]

Đây là ước lượng đơn giản. Phải điều chỉnh theo batch, I/O overlap, partition count, CPU quota, skew, executor overhead và số worker thực sự chạy song song.

### 9.4. Memory budget

Ước lượng sơ bộ:

\[
Memory \approx State+InFlightPayloads+Queues+RuntimeOverhead
\]

In-flight payloads gần `maxInFlight × averagePayloadSize`, nhưng object graph, decoded representation, retry buffer, network buffer và state backend có thể làm memory thực tế lớn hơn nhiều. Benchmark dưới peak payload và state size.

### 9.5. Queue và overload policy

Queue phải bounded. Khi đầy, runtime phải có hành vi được ghi rõ: pause source, reject admission, spill-to-disk hoặc route sang durable backlog. Không để queue tăng không giới hạn tới khi hết memory.

## 10. Cấu hình mẫu và cách ghi chú cấu hình

Ví dụ cấu hình minh họa:

```yaml
pipeline:
  name: order-enrichment
  delivery: at-least-once
  partition-key: orderId
  max-in-flight: 4096
  edge-queue-capacity: 10000

source:
  replay-enabled: true
  acknowledgement: checkpoint
  max-event-bytes: 262144

branches:
  inventory:
    timeout-ms: 500
    max-concurrency: 64
    max-attempts: 3
  pricing:
    timeout-ms: 500
    max-concurrency: 64
    max-attempts: 3

join:
  key: eventId
  require-all-branches: true
  state-ttl: 10m

checkpoint:
  interval: 30s
  timeout: 120s
  storage: durable-checkpoint-store

sink:
  idempotency-key: eventId
  commit-required: true
```

Đây là schema ví dụ để mô tả ý nghĩa, không phải file cấu hình có thể áp dụng trực tiếp cho mọi framework. Mỗi field trong tài liệu triển khai thật cần chỉ rõ tên property thực tế và default; nguồn cấu hình; giá trị hiện hành theo environment; range hợp lệ và đơn vị; có cần restart/rolling deploy không; thay đổi có ảnh hưởng state compatibility không; owner phê duyệt và cách rollback.

Không ghi secret hoặc giá trị credential trong config example.

## 11. Observability: metrics, traces và logs

### 11.1. Metrics cần có

| Metric gợi ý | Loại | Label giới hạn |
|---|---|---|
| `dataflow_records_in_total` | Counter | pipeline, source |
| `dataflow_records_accepted_total` | Counter | pipeline, stage |
| `dataflow_records_completed_total` | Counter | pipeline, sink |
| `dataflow_records_rejected_total` | Counter | pipeline, reason |
| `dataflow_queue_depth` | Gauge | pipeline, edge |
| `dataflow_queue_capacity` | Gauge | pipeline, edge |
| `dataflow_consumer_lag` | Gauge | pipeline, partition |
| `dataflow_branch_duration_seconds` | Histogram | pipeline, branch |
| `dataflow_join_wait_seconds` | Histogram | pipeline |
| `dataflow_errors_total` | Counter | pipeline, stage, error_class |
| `dataflow_retries_total` | Counter | pipeline, dependency |
| `dataflow_checkpoint_duration_seconds` | Histogram | pipeline |
| `dataflow_checkpoint_last_completed_timestamp_seconds` | Gauge | pipeline |
| `dataflow_state_bytes` | Gauge | pipeline, operator |
| `dataflow_sink_commit_seconds` | Histogram | pipeline, sink |

Tên metric là ví dụ. Dùng naming convention của hệ thống đang triển khai. Không dùng `eventId`, `orderId`, raw key, request ID hoặc checkpoint ID tăng liên tục làm metric label.

### 11.2. Tracing

Một trace của event nên có span cho decode/validate, inventory, pricing, join, calculation và sink commit. Giữ trace context qua asynchronous boundary và worker transfer. Ghi event ID đã được bảo vệ hoặc correlation token theo policy.

### 11.3. Structured logging

Log nên có timestamp, severity, pipeline, graph version, stage, partition, worker, event correlation ID, attempt, outcome và error class. Không log toàn bộ payload nếu có dữ liệu nhạy cảm.

### 11.4. Dashboard

Dashboard tối thiểu gồm:

- **Overview:** input/completed rate, p95/p99, error ratio, backlog, checkpoint age.
- **Graph:** branch latency, join wait, queue, backpressure và trạng thái stage.
- **Partition:** lag, load skew, state size, worker assignment.
- **Dependencies:** latency, timeout, error, quota và in-flight request.
- **Resources:** CPU, memory, GC, disk, network, thread/connection pool.

## 12. SLO và alert

SLO phải nói rõ cửa sổ đo, workload, ranh giới latency và loại event được tính.

Ví dụ SLO minh họa:

| Chỉ số | Mục tiêu minh họa | Ranh giới |
|---|---|---|
| Completion latency | p99 ≤ 2 giây | Source accepted tới sink commit |
| Successful completion | ≥ 99,9% | Event hợp lệ, duy nhất đã được accept trong cửa sổ 30 ngày; duplicate delivery loại khỏi mẫu số, event không commit vẫn tính là chưa thành công |
| Sustained throughput | 2.000 event/s | Load profile đã thống nhất |
| Checkpoint freshness | Completed checkpoint age ≤ 60 giây | Runtime completed timestamp |
| Backlog recovery | Drain trong ≤ 10 phút | Sau khi tải trở về mức bình thường |

Không đưa event invalid hoặc bị quarantine vào mẫu số success nếu SLO định nghĩa chỉ đo event hợp lệ; phải công bố cách phân loại rõ ràng.

### 12.1. Alert ví dụ

- p99 completion latency vượt SLO liên tục 5 phút.
- Consumer lag tăng liên tục và oldest event age vượt ngưỡng.
- Queue sử dụng trên 80% capacity kéo dài 3 phút.
- Checkpoint age vượt 2 lần interval mục tiêu.
- Error/retry ratio tăng vượt budget.
- Một partition có load/lag lệch mạnh so với median.
- Sink commit timeout hoặc dependency error tăng.

### 12.2. Alert phải có hành động

Mỗi alert cần severity, owner, dashboard link, runbook link, thời gian duy trì và điều kiện resolve. Alert chỉ báo “CPU cao” mà không có hướng chẩn đoán sẽ tạo noise.

### 12.3. PromQL minh họa

Completed throughput:

```promql
sum by (pipeline) (
  rate(dataflow_records_completed_total[5m])
)
```

p99 branch latency:

```promql
histogram_quantile(
  0.99,
  sum by (le, pipeline, branch) (
    rate(dataflow_branch_duration_seconds_bucket[5m])
  )
)
```

Queue utilization nếu runtime xuất cả depth và capacity:

```promql
max by (pipeline, edge) (dataflow_queue_depth)
/
clamp_min(max by (pipeline, edge) (dataflow_queue_capacity), 1)
```

Tuổi checkpoint hoàn tất gần nhất:

```promql
time() - dataflow_checkpoint_last_completed_timestamp_seconds
```

Metric và label trong query cần khớp instrumentation thực tế.

## 13. Runbook vận hành thường ngày

### 13.1. Trước khi start

1. Xác nhận image/artifact và graph version đúng release.
2. Validate config và schema compatibility.
3. Kiểm tra source/sink/dependency health và quota.
4. Kiểm tra checkpoint location, retention và quyền truy cập.
5. Kiểm tra queue, worker capacity và memory budget.
6. Xác nhận dashboard, alert và log pipeline hoạt động.
7. Kiểm tra idempotency key và sink commit behavior.

### 13.2. Readiness

Chỉ báo ready khi source kết nối được, operator đã khởi tạo, dependency bắt buộc đáp ứng health policy, sink sẵn sàng và runtime có thể nhận việc trong giới hạn capacity. Liveness chỉ xác nhận process còn sống; không dùng liveness để thay readiness.

### 13.3. Graceful shutdown

1. Ngừng nhận thêm input hoặc pause source.
2. Chờ in-flight event hoàn tất trong drain deadline.
3. Flush/commit sink theo contract.
4. Tạo checkpoint cuối nếu runtime hỗ trợ và policy yêu cầu.
5. Xác nhận source position và checkpoint completed.
6. Đóng executor, connection và telemetry exporter.
7. Ghi nhận event chưa hoàn tất để replay.

Nếu drain deadline hết, dùng recovery procedure đã kiểm thử; không giả định process kill tương đương graceful stop.

### 13.4. Routine checks

Theo dõi completed rate, p99, lag, queue age, checkpoint age, retry, DLQ rate, dependency quota và state growth. Kiểm tra trend theo ngày/tuần để nhận ra capacity drift.

## 14. Runbook: backlog và backpressure tăng

**Triệu chứng:** completed rate thấp hơn input rate, queue/lag tăng, p99 tăng hoặc source bị pause.

**Chẩn đoán:**

1. So offered, accepted và completed rate.
2. Xác định branch/operator có queue age cao.
3. Drill down theo partition để tìm skew/hot key.
4. Kiểm tra CPU, GC, executor queue, network, disk và dependency latency.
5. Kiểm tra retry amplification và sink commit rate.

**Hành động:**

- Nếu dependency chậm: áp dụng concurrency/rate limit đã định, giảm retry storm và liên hệ owner dependency.
- Nếu partition skew: xác định hot key và đánh giá repartition theo ordering/state contract.
- Nếu sink chậm: bảo vệ sink bằng bounded in-flight và kiểm tra commit/quota.
- Nếu source tiếp tục nhận vượt capacity: pause/throttle theo policy, giữ backlog ở durable source.

**Không làm:** tăng queue vô hạn hoặc tăng concurrency không giới hạn. Chỉ tăng capacity khi biết resource bottleneck và downstream còn khả năng nhận tải.

**Điều kiện đóng incident:** backlog giảm theo tốc độ dự kiến, p99 trở lại SLO, queue dưới ngưỡng, error/retry ổn định và không có event bị mất.

## 15. Runbook: branch timeout hoặc dependency lỗi

**Triệu chứng:** inventory/pricing timeout, retry tăng, join wait tăng và output completion giảm.

**Chẩn đoán:**

1. Xác định branch và dependency bị ảnh hưởng.
2. Kiểm tra timeout, p95/p99, connection pool và quota.
3. Phân biệt lỗi transient, permanent và business rejection.
4. Kiểm tra retry budget, backoff và số event đang chờ join.
5. Kiểm tra state TTL và oldest pending event.

**Hành động:**

- Giảm concurrency hoặc mở circuit breaker theo policy đã phê duyệt.
- Chỉ retry lỗi transient trong budget.
- Chuyển event hết retry budget sang quarantine/DLQ với reason và correlation ID.
- Không thay kết quả lỗi bằng giá/tồn kho mặc định nếu nghiệp vụ chưa cho phép.
- Khi dependency phục hồi, replay có kiểm soát và theo dõi idempotency.

**Điều kiện đóng incident:** dependency ổn định, join backlog giảm, DLQ có phân loại, event replay không tạo duplicate side effect.

## 16. Runbook: checkpoint lỗi và recovery

**Triệu chứng:** checkpoint abort/timeout, checkpoint age tăng hoặc restore thất bại.

**Chẩn đoán:**

1. Kiểm tra checkpoint completed gần nhất, không chỉ trigger count.
2. So sánh synchronous, alignment và asynchronous duration.
3. Kiểm tra snapshot size, state growth, storage latency và quota.
4. Kiểm tra task/partition fail, rebalance, GC và network.
5. Xác minh source position, state backend và sink commit protocol.

**Hành động:**

- Không xóa checkpoint hoặc file state thủ công khi chưa biết snapshot reference/retention semantics.
- Nếu storage lỗi, khôi phục storage access và kiểm tra quyền.
- Nếu alignment cao, tìm upstream skew/backpressure; chỉ đổi aligned/unaligned sau benchmark.
- Nếu state tăng bất thường, kiểm tra TTL, timer và key cardinality.
- Thực hiện restore từ checkpoint completed đã xác minh trong môi trường recovery.

**Điều kiện đóng incident:** checkpoint complete ổn định, checkpoint age trong SLO, restore test đạt và source/sink state nhất quán.

## 17. Runbook: schema lỗi, poison event và DLQ

**Triệu chứng:** decode/validation error tăng, cùng event retry lặp lại hoặc DLQ tăng đột biến.

**Chẩn đoán:**

1. Nhóm lỗi theo schema version, error class và source.
2. Lấy sample đã redact và correlation ID.
3. Kiểm tra deployment/schema change gần nhất.
4. Xác định lỗi permanent hay dependency transient.

**Hành động:**

- Cách ly poison event với reason, schema version và payload reference an toàn.
- Không retry vô hạn record chắc chắn không hợp lệ.
- Rollback consumer nếu schema mới không tương thích và rollback được state.
- Sửa producer/contract rồi replay DLQ theo batch có giới hạn.

**Điều kiện đóng incident:** validation error trở lại baseline, DLQ có owner, replay được kiểm tra duplicate và business invariant.

## 18. Deployment, rollback và thay đổi schema

### 18.1. Trước deploy

- xác nhận graph/config version;
- đọc changelog và migration note;
- kiểm tra schema backward/forward compatibility;
- xác định state serializer và restore compatibility;
- chạy unit, contract, integration, load và recovery test phù hợp;
- xác nhận capacity/rollback artifact;
- ghi rõ người phê duyệt và cửa sổ deploy.

### 18.2. Canary/rolling rollout

Triển khai một phần worker hoặc một consumer group theo khả năng runtime. So sánh error, lag, p99, checkpoint, state restore và output correctness giữa canary với baseline. Mở rộng rollout khi các guardrail đạt.

### 18.3. Rollback

Rollback code không luôn đồng nghĩa rollback state. Nếu phiên bản mới ghi state theo format không tương thích, cần restore checkpoint tương thích hoặc chạy migration ngược đã kiểm thử. Không xóa state mới trước khi xác định recovery point.

### 18.4. Thay đổi partitioning

Thay key/partition count có thể làm thay đổi ordering, keyed state assignment và rebalance. Cần migration plan, savepoint/checkpoint compatibility và test replay trước khi production.

## 19. Security và quyền vận hành

Tài liệu phải nêu service identity và quyền tối thiểu với source, sink, checkpoint storage; secret lấy từ secret manager hoặc environment được bảo vệ; quy trình rotate credential; quyền truy cập dashboard, trace, DLQ và replay tool; data retention và redaction policy; audit log cho thao tác pause, replay, rollback và thay config; quy trình phê duyệt thao tác có side effect.

Không đưa secret, token, private key hoặc dữ liệu khách hàng thật vào ví dụ, log hay tài liệu.

## 20. Kiểm thử năng lực và recovery

Một tài liệu vận hành phải chỉ rõ bằng chứng cho giới hạn và SLO.

### 20.1. Test matrix

| Kịch bản | Tải/điều kiện | Đo lường |
|---|---|---|
| Baseline | Tải bình thường | Throughput, p99, resource |
| Ramp | Tăng rate theo nấc | Capacity knee, queue |
| Burst | Spike trong thời gian giới hạn | Backpressure, recovery |
| Hot key | Một key nhận phần lớn event | Partition skew, lag |
| Slow inventory | Tăng latency dependency | Join wait, retry, timeout |
| Sink degradation | Giảm commit rate | Queue, in-flight, source pause |
| Checkpoint under load | Checkpoint khi có traffic | Duration, size, p99 |
| Worker failure | Mất một worker | Restore, replay, duplicate |
| Long soak | Giữ tải dài | State growth, memory, compaction |

### 20.2. Tiêu chí đạt

- throughput đạt target trong workload đã định;
- p95/p99 nằm trong SLO;
- queue/lag không tăng vô hạn ở steady state;
- error, retry và DLQ nằm trong budget;
- checkpoint completed và restore đạt;
- không mất/nhân đôi side effect ngoài delivery contract;
- backlog drain trong thời gian recovery mục tiêu.

### 20.3. Tính thời gian drain

Nếu backlog là B record, capacity hoàn tất là C record/s và live input là λ record/s, thời gian drain gần đúng:

\[
T_{drain}\approx\frac{B}{C-\lambda}
\]

Điều kiện là C lớn hơn λ và các rate được đo cùng ranh giới. Nếu C không vượt λ, backlog không thể giảm khi live input tiếp tục đến.

## 21. Mẫu trang tài liệu cho một service thực tế

Khi áp dụng dự án cho pipeline thật, dùng mẫu sau làm khung bàn giao. Thay mọi placeholder bằng dữ liệu đã xác minh:

```markdown
# <Pipeline name> — Operations Guide

## Document control
- Owner:
- Version / graph version:
- Last verified:
- Review due:
- Related dashboards / runbooks:

## Purpose and boundaries
- Business purpose:
- Source:
- Sink:
- External dependencies:
- Data flow diagram:

## Assumptions and contracts
- Delivery semantics:
- Event identity:
- Ordering / partition key:
- Schema compatibility:
- Late / duplicate event policy:
- Sink idempotency:
- Checkpoint / recovery assumptions:

## Limits and SLO
- Sustained / burst throughput:
- Payload / state / queue limits:
- Worker / concurrency limits:
- Latency and success SLO:
- RPO / RTO:
- Evidence and benchmark run:

## Failure and recovery
- Retryable / permanent errors:
- DLQ and replay:
- Checkpoint restore:
- Dependency outage:
- Sink outage:

## Operations
- Startup / readiness:
- Graceful shutdown:
- Dashboard / alerts:
- Runbooks / escalation:
- Deploy / rollback:

## Open questions
- Assumption:
- Risk if false:
- Owner:
- Validation method:
- Due date:
```

### 21.1. Không để placeholder tồn tại trong tài liệu production

Mỗi placeholder cần owner và due date. Nếu chưa biết một giá trị, ghi `UNKNOWN` và mô tả cách đo. Không thay `UNKNOWN` bằng một con số có vẻ hợp lý nhưng không có bằng chứng.

## 22. Quy trình duy trì tài liệu

Tài liệu vận hành là một phần của thay đổi hệ thống:

- cập nhật graph khi thêm/xóa branch hoặc operator;
- cập nhật contract khi đổi schema, event identity hoặc ordering;
- cập nhật limits khi đổi worker, quota, queue hoặc state backend;
- cập nhật runbook sau incident hoặc recovery drill;
- cập nhật SLO/alert khi thay đổi business objective;
- review định kỳ và sau thay đổi có ảnh hưởng durability/correctness.

Mỗi release nên gắn tài liệu với graph version/config version. Nếu graph thay đổi mà tài liệu không đổi, người trực có thể thao tác sai trên topology cũ.

### 22.1. Review checklist

- [ ] Mọi giả thiết có owner và cách xác minh.
- [ ] Mọi limit có đơn vị và nguồn dữ liệu.
- [ ] Mọi SLO có ranh giới đo và cửa sổ thời gian.
- [ ] Mọi alert có runbook và owner.
- [ ] Mọi thao tác recovery đã được diễn tập.
- [ ] Schema và state compatibility được mô tả.
- [ ] Ví dụ không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Graph version/config version khớp deployment.

## 23. Bài tập thực hành và tiêu chí nghiệm thu

**Bài 1 — Giả thiết delivery.** Source giao at-least-once nhưng tài liệu đang ghi exactly-once. Hãy nêu những thành phần cần xác minh trước khi sửa contract.

**Bài 2 — Giới hạn concurrency.** Inventory latency tăng từ 100 ms lên 1 giây, in-flight request tăng nhanh. Bạn cần kiểm tra những limit và metric nào?

**Bài 3 — Join state.** Pricing branch thường chậm hơn inventory. Nếu join TTL nhỏ hơn timeout + retry budget của pricing, rủi ro là gì?

**Bài 4 — Backlog.** Backlog là 120.000 event, completed capacity là 3.000 event/s và live input là 2.000 event/s. Ước lượng thời gian drain khi rates ổn định.

**Bài 5 — Checkpoint.** Checkpoint trigger đều mỗi 30 giây nhưng completed checkpoint age tăng lên 4 phút. Vì sao trigger interval không chứng minh recovery point còn mới?

**Bài 6 — Schema change.** Producer thêm field bắt buộc và consumer cũ không biết field đó. Tài liệu cần quy định rollout theo thứ tự nào?

**Bài 7 — SLO.** p99 được đo từ lúc HTTP request được nhận nhưng sink commit xảy ra sau đó. Vì sao SLO này chưa phản ánh end-to-end completion?

**Bài 8 — Runbook.** Một dependency timeout và retry tăng gấp 10. Nêu thứ tự chẩn đoán và hành động để bảo vệ pipeline.

**Bài 9 — Rollback.** Code phiên bản trước không đọc được state format của phiên bản mới. Cần kiểm tra gì trước rollback?

**Bài 10 — Document review.** Chọn một giả thiết có ảnh hưởng correctness, xác định risk nếu sai, owner và test có thể xác minh nó.

### Gợi ý đáp án

- **Bài 1:** Xác minh source offset/ack, checkpoint consistent cut, operator state, sink transaction/commit và external side effect. At-least-once cần idempotency/dedup; chỉ tuyên bố exactly-once khi toàn bộ protocol bảo đảm.
- **Bài 2:** Kiểm tra per-branch max concurrency, connection pool, queue/in-flight bound, dependency quota, timeout, p95/p99, retry amplification và queue age. Không tăng concurrency trước khi xác nhận downstream còn capacity.
- **Bài 3:** Join có thể xóa state trước khi pricing hoàn tất; kết quả đến muộn không ghép được và event có thể bị quarantine/mất kết quả. TTL phải bao phủ timeout, retry/backoff, lateness và margin.
- **Bài 4:** Tốc độ drain ròng = 3.000 - 2.000 = 1.000 event/s. Thời gian ≈ 120.000/1.000 = 120 giây, giả sử capacity và input ổn định.
- **Bài 5:** Trigger có thể bị abort/decline hoặc snapshot chưa complete. Phải đo timestamp của checkpoint complete gần nhất và failure/abort count.
- **Bài 6:** Thiết kế schema backward/forward compatibility, deploy consumer hỗ trợ field trước hoặc dùng optional/default, sau đó deploy producer; kiểm thử rollback và dữ liệu cũ.
- **Bài 7:** Nó dừng ở request acceptance/enqueue; chưa tính queue, branch, join và sink commit. Đo từ source accepted tới sink commit/ack theo cùng event ID.
- **Bài 8:** Khoanh vùng dependency, xem latency/quota/connection pool, phân loại transient/permanent, áp retry budget/backoff, giới hạn concurrency/circuit breaker, cách ly event hết retry và theo dõi backlog.
- **Bài 9:** Kiểm tra checkpoint/savepoint tương thích, serializer/schema version, migration path, source offset, sink side effect và recovery point. Có thể cần restore snapshot tương thích thay vì chỉ đổi binary.
- **Bài 10:** Ghi giả thiết, risk, owner, validation method và expected evidence; ví dụ giả thiết sink idempotent được xác minh bằng replay cùng eventId và assert chỉ có một side effect.

### Tiêu chí nghiệm thu

- [ ] Có sơ đồ graph và mô tả ranh giới source/sink/dependency.
- [ ] Giả thiết được phân loại và có phương pháp xác minh.
- [ ] Data contract, ordering, delivery và idempotency rõ ràng.
- [ ] Limits có đơn vị, scope và evidence.
- [ ] SLO/alert có ranh giới đo, owner và runbook.
- [ ] Có quy trình start, readiness, shutdown, deploy và rollback.
- [ ] Có runbook cho backlog, dependency failure, checkpoint failure và poison event.
- [ ] Có recovery drill, capacity test và điều kiện đóng incident.
- [ ] Có ownership, version và lịch review.
- [ ] Không có placeholder không owner trong bản production.

## 24. Tổng kết

Một dataflow pipeline có thể chạy đúng nhưng khó vận hành nếu giả thiết, delivery semantics, giới hạn tài nguyên và quy trình xử lý sự cố không được ghi thành tài liệu có thể kiểm chứng. Dự án này tạo bộ hướng dẫn vận hành cho graph mẫu từ source qua validation, fan-out inventory/pricing, join và idempotent sink.

Trong **DATAFLOW_PROGRAMMING**, hãy coi tài liệu assumptions, limits và operations là một phần của thiết kế graph. Ghi rõ điều đã đo, điều đã cấu hình, mục tiêu và điều còn chưa biết; mô tả contract và failure semantics; giới hạn queue/concurrency; gắn metrics với SLO và runbook; kiểm thử deploy, rollback và restore. Mọi con số minh họa phải được thay bằng evidence của môi trường thực tế trước khi dùng làm cam kết production.
