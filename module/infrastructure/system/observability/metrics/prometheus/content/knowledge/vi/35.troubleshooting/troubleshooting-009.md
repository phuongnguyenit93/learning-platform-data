# Bộ nhớ tăng mạnh do nhiều chuỗi hoặc tập nhãn thay đổi liên tục

## 1. Tình huống trực ca: bộ nhớ Prometheus tăng dù lưu lượng request không tăng

Một Prometheus server vốn sử dụng khoảng vài GiB RAM bỗng tăng RSS đều đặn sau khi triển khai một phiên bản ứng dụng. Các targets vẫn `up=1`; scrape duration chưa vượt timeout; các dashboard SLI còn hiển thị. Nhưng sau một giờ, hệ thống bắt đầu có GC pressure, queries chậm, container bị OOMKilled và Prometheus mất dữ liệu trong khi restart.

Ứng dụng vừa thêm metric:

```text
http_requests_total{
  service="checkout",
  route="/orders/123456",
  request_id="request-2026-12-06-0001",
  user_email="student@example.invalid",
  status="200"
} 1
```

Mỗi request có `request_id` hoặc `route` gắn ID thật, nghĩa là mỗi request có thể tạo **một danh tính chuỗi thời gian mới**. Prometheus không chỉ nhận thêm samples; nó phải quản lý thêm series, labels, symbols, chunks, postings/index và WAL records. Những series “biến mất” khỏi exporter sau một scrape cũng không nhất thiết được giải phóng ngay khỏi TSDB Head.

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**—vận hành scrape, discovery, relabeling, PromQL, thiết kế nhãn, recording/alerting rules, TSDB, Grafana và cardinality—đây là một sự cố điển hình cần xử lý theo quy trình có bằng chứng: **giới hạn tác động → đo số series/churn → khoanh vùng job/metric/label → sửa nguồn phát → xác minh memory và observability vẫn lành**.

### Mục tiêu của bài

Sau bài học này, bạn có thể:

1. Phân biệt **cardinality đang tồn tại**, **series churn**, tăng sample ingestion rate và các nguồn bộ nhớ khác.
2. Đọc `prometheus_tsdb_head_series`, `prometheus_tsdb_head_series_created_total`, `prometheus_tsdb_head_series_removed_total`, `prometheus_tsdb_head_chunks` và `scrape_series_added`.
3. Phân tích `process_resident_memory_bytes`, các metrics Go heap, container memory/cgroup và GC để tránh kết luận sai.
4. Dùng `/api/v1/status/tsdb` tìm metric families, label names, label-value pairs nổi bật mà không dump PII.
5. Ước lượng bậc độ lớn series và chi phí classic histogram/labels.
6. Nhận diện nhãn `request_id`, `session_id`, `user_id`, raw URL, Pod UID, build SHA hoặc dynamic resource attributes gây churn.
7. Phân biệt target relabeling, metric relabeling, write relabeling và giới hạn `sample_limit`.
8. Dựng lab Docker Compose có **Prometheus đối chứng RAW** và **Prometheus đã lọc PROTECTED**, cùng exporter phát dữ liệu hoàn toàn giả lập.
9. Thiết kế dashboard, recording/alert rules, capacity budgets, kiểm thử hồi quy và runbook cho on-call.
10. Biết khi nào cần tăng RAM/tách shards và khi nào phải sửa instrumentation thay vì chỉ nâng tài nguyên.

**Giới hạn phạm vi:** bài tập trung vào **bộ nhớ tăng do series count/churn**, nhưng luôn kiểm tra các nguyên nhân thay thế (query memory, heap retention, TSDB replay, dashboards, native histograms, remote write queues). Không xem mọi trường hợp RSS tăng là do labels.

## 2. Series identity: vì sao một nhãn biến thiên tạo ra series mới?

Trong Prometheus, **tên metric và bộ giá trị nhãn** là danh tính của time series. Ví dụ:

```text
checkout_requests_total{service="checkout",route="/orders/{id}",code="2xx"} 120
checkout_requests_total{service="checkout",route="/orders/123",code="2xx"} 1
checkout_requests_total{service="checkout",route="/orders/124",code="2xx"} 1
```

Chuỗi thứ nhất có **route template ổn định**. Hai chuỗi tiếp theo biểu diễn các route strings khác nhau, dù một nhóm engineer có thể coi chúng cùng logical endpoint. Nếu route chứa GUID hoặc customer ID mới mỗi request thì số labelsets tăng theo hoạt động nghiệp vụ, không theo số endpoints vận hành.

### Công thức ước lượng series upper bound

Với metric có các nhãn độc lập:

\[
N_{\text{series}}\leq \prod_{i=1}^{k}|\text{values}(label_i)|.
\]

Giả sử có 100 instances × 30 route templates × 5 codes × 4 HTTP methods:

\[
100\times30\times5\times4=60{,}000\ \text{series}
\]

cho **một family** trong trường hợp mọi combinations thực sự tồn tại. Thêm label `user_id` có 10.000 giá trị có thể đẩy upper bound lên **600 triệu** series. Đây là **upper bound theo tích Descartes**, không phải khẳng định mọi tổ hợp sẽ xảy ra; kiểm chứng actual series bằng TSDB status.

### Vì sao cardinality không đồng nghĩa request throughput?

- Một Counter `http_requests_total{service="checkout"}` có thể được cập nhật **1 triệu lần/s** nhưng vẫn chỉ là một time series.
- Ngược lại 100 metric samples/s, mỗi sample có `request_id` mới, có thể tạo **100 series/s**.
- Raw request throughput ảnh hưởng giá trị Counter; **label-space growth** ảnh hưởng cấu trúc dữ liệu của TSDB.
- Với Histogram, mỗi tổ hợp labels thường có nhiều bucket series, làm nhân chi phí.

## 3. Phân biệt cardinality cao và churn cao

**High cardinality**: có rất nhiều series khác nhau tồn tại trong TSDB Head hoặc được query; ví dụ 500.000 combinations giữa `pod,route,method,status`.

**High churn**: nhiều series mới liên tục được tạo, trong khi series cũ ngừng xuất hiện hoặc bị xóa khi head cleanup. Ví dụ mỗi 10 giây exporter phát 100 `request_id` mới, các ID cũ không xuất lại.

| Mô hình | Head series | `rate(series_created_total)` | Lỗi thường gặp |
| --- | --- | --- | --- |
| 100.000 series cố định, scrape đều | Cao nhưng có thể ổn định | Thấp sau warm-up | Capacity của hệ phân phối lớn |
| 100 series mỗi phút đổi request ID | Có thể tăng tới một mức rồi plateau | Cao liên tục | Churn, memory/index/WAL overhead |
| Deployment tạo ngẫu nhiên Pod labels liên tục | Tăng khi overlap rồi giảm | Tăng theo rollouts | Dynamic service discovery/Pod churn |
| Một service tăng traffic, labels không đổi | Có thể gần như không đổi | Thấp | CPU/sample ingestion, không nhất thiết series growth |
| 100 dashboard queries rất tốn RAM | Head series có thể ổn định | Thấp | Query execution allocations/cache |
| Remote write bị down, queue phình | Head series có thể ổn định | Thấp | Queue/WAL backlog/retry pressure |

**Series churn có thể nguy hiểm ngay cả khi Head series plateau.** Series cũ còn trong head trong một khoảng thời gian, các series mới tiếp tục được tạo; khi cleanup bắt đầu xóa series cũ, `created_total` và `removed_total` đều có tốc độ lớn, trong khi tổng head series dao động quanh một mức gần ổn định.

### Mô hình tạo/xóa series

```mermaid
flowchart LR
  SRC["Ứng dụng / exporter\nlabels thay đổi"] --> SCRAPE["Scrape payload"]
  SCRAPE --> RELABEL["Metric relabel"]
  RELABEL --> HEAD["TSDB Head\nseries + chunks + indexes"]
  HEAD --> WAL["WAL / checkpoint"]
  HEAD --> BLOCK["TSDB blocks / compaction"]
  RELABEL --> CREATED["head_series_created_total ↑"]
  HEAD --> REMOVED["head_series_removed_total ↑\nkhi series được dọn"]
  HEAD --> MEM["RAM / RSS / mmap"]
```

Nhìn sơ đồ để nhớ: series được tạo khi ingest nhận một labelset mới; việc exporter **không còn xuất** labelset đó ở scrape kế tiếp **không đồng nghĩa Prometheus đã giải phóng mọi cấu trúc ngay lập tức**.

## 4. Dấu hiệu nhận biết sự cố từ Linux/container

Một số biểu hiện thường đi cùng nhau:

- `process_resident_memory_bytes` tăng nhanh, container `working_set`/cgroup memory tiến gần limit.
- `prometheus_tsdb_head_series` tăng, hoặc dao động rất cao.
- `rate(prometheus_tsdb_head_series_created_total[5m])` cao bền vững.
- `scrape_series_added` tăng ở một số jobs/instances.
- WAL/Head chunks, GC CPU và startup replay có thể tăng.
- Query duration có xu hướng xấu đi; remote write backlog có thể tăng nếu throughput không đủ.
- Log có OOMKilled/GC pressure, ingestion limits exceeded, head compaction slow hoặc failed scrapes.
- TSDB Status report cho thấy một metric family có số series lớn hoặc label name có quá nhiều distinct values.

### Phân biệt dấu hiệu với bằng chứng

**RSS tăng không đủ để kết luận cardinality tăng.** Go runtime có thể giữ heap reserved cho sử dụng lại; memory-mapped chunks và page cache cũng ảnh hưởng số đo. Ngược lại memory cgroup tăng có thể xuất phát từ page cache/filesystem hoặc sidecars, không phải toàn bộ là Prometheus heap live objects.

Để kết luận causal, cần **thời gian tương quan** (deployment/scrape/creation rate/RSS/heap), **nguồn tăng cụ thể** (TSDB status/labelset), và **thử giảm churn có kiểm soát** (canary/filter/sửa exporter) rồi quan sát.

## 5. Bảng metrics cốt lõi cần nhìn ngay

| Metric | Loại/đơn vị | Ý nghĩa và giới hạn |
| --- | --- | --- |
| `prometheus_tsdb_head_series` | Gauge, series | Số series trong Head, không phải số **đang xuất hiện trong scrape cuối** |
| `prometheus_tsdb_head_series_created_total` | Counter, series | Tổng số series được tạo trong Head kể từ start; lấy `rate`/`increase` |
| `prometheus_tsdb_head_series_removed_total` | Counter, series | Tổng số series được xóa khỏi Head; **không phải số series biến mất ngay từ exporter** |
| `prometheus_tsdb_head_chunks` | Gauge, chunks | Chunks thuộc TSDB Head, liên quan bộ nhớ và mmap/chunk lifecycle |
| `scrape_series_added` | Gauge per target, series per scrape (xấp xỉ) | Ước lượng số series mới mỗi scrape; không phải cumulative Counter |
| `scrape_samples_scraped` | Gauge per target, samples | Số samples exporter gửi trong một scrape |
| `scrape_samples_post_metric_relabeling` | Gauge per target, samples | Số samples còn lại sau metric relabel |
| `process_resident_memory_bytes` | Gauge, bytes | RSS process, cần đối chiếu cgroup/heap |
| `go_memstats_heap_alloc_bytes` | Gauge, bytes (nếu exporter Go/runtime version còn expose) | Heap allocated/live objects; metrics Go thay đổi theo release |
| `go_memstats_heap_inuse_bytes` | Gauge, bytes (nếu có) | Heap spans in use, không đồng nhất RSS |
| `up` | Gauge 0/1 | 1: scrape thành công; 0: failed; vắng mặt: target bị bỏ hoặc no data |

**Không có một “bytes/series” cố định đúng cho mọi môi trường.** Một series có labels dài, nhiều chunks và postings khác với một series ngắn; phiên bản Prometheus/Go, native histograms, exemplars và retention window cũng ảnh hưởng bộ nhớ.

## 6. Nhóm truy vấn chẩn đoán nhanh bằng PromQL

### A. Số series trong Head

```promql
prometheus_tsdb_head_series
```

### B. Tốc độ tạo series mới

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

Đơn vị **series/s**, có thể nhân 60 để lấy series/min:

```promql
60 * rate(prometheus_tsdb_head_series_created_total[5m])
```

### C. Series removed rate

```promql
rate(prometheus_tsdb_head_series_removed_total[5m])
```

### D. Tốc độ tạo/xóa tương đối

```promql
rate(prometheus_tsdb_head_series_created_total[15m])
-
rate(prometheus_tsdb_head_series_removed_total[15m])
```

Kết quả chỉ là **tốc độ thuần gần đúng** khi nhìn counters trong một cửa sổ, không cần trùng chính xác với derivative Head gauge vì lifecycle/truncation/GC khác cadence.

### E. Targets tạo series mới

```promql
topk(
  10,
  scrape_series_added{job!=""}
)
```

`scrape_series_added` là gauge ước lượng số series mới tại **mỗi scrape**, không nên `rate(scrape_series_added[5m])` như Counter. Khi cần nhìn mức độ bền vững trong 15 phút:

```promql
topk(
  10,
  avg_over_time(scrape_series_added[15m])
)
```

### F. Raw vs post-metric-relabel sample count

```promql
scrape_samples_scraped
-
scrape_samples_post_metric_relabeling
```

Hai gauges có cùng `job/instance` thường align theo labels. Chênh lệch giúp kiểm tra filter đã loại bao nhiêu samples, **không chứng minh** mọi dữ liệu còn lại có cardinality thấp.

## 7. TSDB status API: tìm đúng family/label gây nổ

Prometheus có endpoint:

```text
GET /api/v1/status/tsdb?limit=20
```

Những trường hữu ích:

| Trường | Nội dung |
| --- | --- |
| `headStats.numSeries` | Số series trong head block |
| `headStats.chunkCount` | Số chunks trong head |
| `seriesCountByMetricName` | Top metric names có nhiều series |
| `labelValueCountByLabelName` | Top label names theo số distinct values |
| `memoryInBytesByLabelName` | Tổng **độ dài label values** theo label name, không phải tổng RSS thuộc label đó |
| `seriesCountByLabelValuePair` | Top label=value pairs theo số series mang chúng |

Ví dụ chỉ với dữ liệu giả:

```bash
curl -fsS 'http://127.0.0.1:9091/api/v1/status/tsdb?limit=20'
```

API này chỉ trả **tối đa N kết quả trong mỗi nhóm** (mặc định 10, tối đa thường 10.000 theo tài liệu), không liệt kê tất cả label values. Nó có thể tốn tài nguyên trên TSDB lớn; chỉ dùng với giới hạn phù hợp và quyền truy cập được phép. API có thể tiết lộ metric/label names và topology nên không công khai bản JSON cho bên không được quyền.

### Cách đọc kết quả đúng

`seriesCountByMetricName` lớn cho `demo_request_by_id_total` chứng minh **một metric family** tạo nhiều series.

`labelValueCountByLabelName` lớn cho `request_id` gợi ý nhiều giá trị distinct; nhưng số distinct values **không trực tiếp bằng series count**, vì cùng ID có thể xuất hiện trên nhiều metrics/jobs hoặc mỗi series có thêm dimensions.

`memoryInBytesByLabelName` không phải phân rã cấu trúc Go heap/TSDB theo label. Nó đo độ dài values, bỏ qua phần lớn chi phí index/struct/chunk; không lấy nó cộng lại rồi so chính xác với `process_resident_memory_bytes`.

`seriesCountByLabelValuePair` chỉ cho biết một cặp cố định xuất hiện trên bao nhiêu series, không phải một **cardinality report hoàn chỉnh** về mọi biến thể của một label. Với nhãn `request_id` mà mỗi giá trị xuất hiện một lần, top label-value pairs có thể bị các labels `job/service` chiếm, trong khi labelValueCountByLabelName vẫn chỉ rõ `request_id` có vô số distinct values.

Nguồn chính thức: https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats

## 8. Đọc đúng sự khác biệt giữa RAM process và memory cgroup

Trong incident, không so một số RSS tại một thời điểm với một số `head_series` rồi kết luận “mỗi series tốn X bytes”. Bộ nhớ Prometheus có nhiều thành phần:

```mermaid
flowchart TB
  APP["Prometheus process"] --> HEAP["Go heap\nSeries / indexes / query objects"]
  APP --> MM["Mmap chunks, index files\naddress space / resident pages"]
  APP --> OTHER["Stacks, runtime, buffers\nWAL / networking"]
  CG["Container cgroup memory"] --> APP
  CG --> CACHE["Page cache / kernel accounted memory"]
  QUERY["PromQL queries / Grafana"] --> HEAP
  CHURN["Series creation / labels"] --> HEAP
  SCRAPE["Scrape + WAL chunks"] --> OTHER
```

### A. RSS và working set

`process_resident_memory_bytes` đo resident pages của Prometheus process. Docker/Kubernetes/cAdvisor metrics thường đo một **vùng memory cgroup** rộng hơn; các metrics container memory có thể bao gồm page cache, và `working_set` không đồng nghĩa chính xác với Go heap. Đối chiếu cùng container/PID và cgroup limit trước khi nói “Prometheus đã dùng hết RAM”.

### B. Go heap allocated và heap reserved

`go_memstats_heap_alloc_bytes` (nếu Prometheus build và collector còn expose) cho biết heap allocations theo semantics của Go runtime; `go_memstats_heap_sys_bytes` có thể lớn hơn allocated. Garbage Collector có thể thu hồi objects mà Go runtime **chưa trả ngay toàn bộ trang về OS**. Vì vậy sau khi chặn churn, heap có thể giảm trước RSS, hoặc RSS không về đúng baseline ngay.

### C. Memory-mapped chunks và query pressure

Prometheus TSDB lưu một phần dữ liệu trong mmap files, nên RSS/page-cache behavior khác heap live objects. Các query rộng hoặc `histogram_quantile` trên hàng triệu series có thể tạo transient allocations lớn, dù `prometheus_tsdb_head_series` gần như không đổi.

### D. Garbage collection

Go GC có thể tăng CPU khi có nhiều short-lived allocations. Không tăng `GOGC`/`GOMEMLIMIT` mù quáng như cách “chữa” instrumentation tạo hàng triệu series: tuning GC **không xóa cardinality gốc**. Nếu container OOM, cần xác định memory limit thực tế và work performed trước khi xem GC tuning.

### Một mẫu điều tra

| Dấu hiệu | Có thể là gì? | Kiểm chứng |
| --- | --- | --- |
| Head series ↑, created rate ↑, RSS ↑ | Cardinality/churn | TSDB top metrics, per-target added |
| Head series ổn định, query spikes, heap/RSS ↑ ngắn hạn | Query allocations | Active queries, query logs, request stats |
| Head series ổn định, queue ↑, RSS ↑ | Remote write buffers | Queue metrics và receiver availability |
| Sau restart RSS thấp rồi tăng lại nhanh | Head replay + ingestion/churn | WAL replay logs, created rate, Head series |
| Heap allocated giảm, RSS vẫn cao | Go heap/mmap/page cache | GC and cgroup metrics, wait/trends |
| Container memory ↑, process RSS không ↑ tương ứng | Page cache/other container processes | Cgroup breakdown/container list |

## 9. Công thức năng lực: số samples khác số series

Giả sử mỗi target scrape `10.000 series` mỗi 15s. Tốc độ samples xấp xỉ:

\[
10{,}000/15 \approx 667\ \text{samples/s}.
\]

Nếu 100 targets giống vậy, số *đang hoạt động* có thể gần `1.000.000 series` và ingest `≈66.667 samples/s`. Nhưng nếu mỗi scrape có 10.000 **labelsets mới** thay thế 10.000 cũ, **ingest rate bằng nhau** mà churn tăng ~667 series/s/target, buộc TSDB tạo nhiều metadata mới và giữ lịch sử cho tới khi cleanup.

### Một ước lượng dung lượng bộ nhớ phải có phạm vi

\[
\text{RAM overhead}\approx
\text{series live/head structures}
+\text{chunks/indexes}
+\text{query/remote buffers}
+\text{runtime/filesystem effects}.
\]

Không lấy một hệ số phổ quát như “2 KiB/series” để cam kết capacity. Có thể benchmark bằng synthetic data gần với label lengths, histograms, scrape intervals, retention, query workload và Prometheus version thật; ghi **RSS/head_series** trước/sau ở steady state như **observed ratio riêng của hệ đó**, không chuyển thành universal constant.

### Classic histogram nhân series thế nào?

Nếu một histogram có 12 finite bucket boundaries, cộng `+Inf`, `_sum` và `_count` thì khoảng **15 series trên mỗi labelset** (không tính những metadata phụ từ exporter).

Ví dụ 100 pods × 20 routes × 4 status classes × 15:

\[
100\times20\times4\times15=120{,}000\ \text{series}.
\]

Nếu labels gồm `user_id` với 1.000 IDs đã quan sát trong mỗi combination, upper bound có thể tăng tới 120 triệu. Đây là **bậc độ lớn**, không phải kế hoạch hợp lý để Prometheus chứa user-level metrics.

## 10. Vì sao label churn dễ lọt qua review của ứng dụng?

Các ví dụ instrumentation thường bị lỗi:

```python
# KHÔNG NÊN — tạo một nhãn mới cho mỗi request.
counter.labels(
    path=request.path,
    request_id=request.headers.get("X-Request-ID"),
    user_id=request.user.id,
).inc()
```

Vấn đề nằm ở **độ biến thiên của nhãn** chứ không phải tên nhãn. `route` nghe có vẻ ổn định, nhưng nếu nội dung là `"/orders/927487"` thay vì `"/orders/{order_id}"` thì vẫn phát sinh vô số values.

### Các nguồn biến thiên điển hình

| Nhãn/nguồn | Giá trị nguy hiểm | Cách thiết kế |
| --- | --- | --- |
| `path` | `/users/123/orders/456` | Router template `/users/{id}/orders/{id}` |
| `request_id`/`trace_id` | Mỗi request một UUID | Tracing/exemplars có kiểm soát, **không làm series label** |
| `session_id`/`user_id` | Định danh cá nhân ổn định hoặc biến thiên | Metrics aggregate theo route/status/service |
| `error` | Full exception message có IDs | `error_type`/`reason_category` enum |
| `sql` | Raw SQL với literals | Operation class/query template ID đã kiểm soát |
| `pod_uid`/`container_id` | Đổi mỗi rollout/restart | Chỉ dùng khi thật sự cần; query/relabel có scope |
| `git_sha`/`build_id` | Thêm một giá trị mỗi deploy lên mọi series | Một build-info metric có cardinality thấp |
| `url_query` | Token, search term, page ID | Không đưa vào metrics, có thể gây lộ dữ liệu |
| OTel `resource attributes` | Dynamic device/user/session info được promote | Chọn allowlist metadata vận hành |
| Kubernetes `labelmap` | Copy mọi Pod labels/annotations | Explicit allowlist `namespace,app`, review |

**Privacy và performance cùng chỉ về một giải pháp:** dữ liệu per-user/per-request thuộc logs/traces/business analytics đã phân quyền và có retention, không phải Prometheus label index.

## 11. Phân biệt churn do exporter với churn do discovery

Hai đường có thể tạo series mới:

**A. Exporter labels thay đổi:** cùng target `instance="checkout:8080"` nhưng mỗi scrape phát `request_id` hoặc raw path mới. `scrape_series_added` cao trong khi target identity `job/instance` ổn định.

**B. Target labels thay đổi:** Kubernetes Pod names/UID, port, node hoặc `service discovery` labels biến thiên; cùng business metric từ exporter được gắn target label mới, tạo series khác. Có thể có nhiều targets overlap khi rolling deployment, instance labels đổi, target hiện/bỏ liên tục.

### Kiểm tra một target có thật sự mới không?

```promql
count by (job) (up)
```

Cho số targets đang tồn tại trong instant vector; không thể biết **targets đã bị xóa khỏi discovery** nếu thiếu expected inventory. Thêm việc xem:

```text
GET /api/v1/targets
GET /api/v1/targets/metadata
GET /api/v1/status/config
```

Và trong UI `Status → Service Discovery`, đối chiếu relabeling/cấu hình. Một `labelmap` sao chép quá rộng metadata Pod có thể nhân cardinality của *tất cả metrics* từ target, không chỉ một metric family.

### Tại sao không mặc định drop `pod`/`instance`?

Prometheus cần identity để tách các Counter độc lập. Drop `instance` từ nhiều targets có cùng `service`/`route`/`status` có thể tạo **duplicate series collisions** tại ingest; Counter resets cũng bị trộn. Nếu muốn metrics service-level, có thể **tính metric aggregate ngay ở producer có semantics phù hợp**, hoặc giữ raw safe series và dùng **PromQL recording rules** để aggregate sau `rate`; nhưng raw series vẫn tốn memory nếu đã ingest.

## 12. Ba nơi giảm cardinality và phạm vi tác dụng

| Vị trí thay đổi | Ngăn local TSDB tạo unsafe series mới? | Trade-off |
| --- | --- | --- |
| **Ứng dụng/exporter**: sửa route template, bỏ request_id | **Có, tối ưu** | Cần sửa code/release, đúng business semantics |
| **Target relabel** `relabel_configs` | Ngăn metadata target không cần thiết và có thể drop targets | Không sửa nhãn nằm trong payload exporter |
| **Metric relabel** `metric_relabel_configs` | **Có**: drop metric family/labels trước local ingest | Tốn parse/scrape trước khi drop; cần tránh collision |
| **Remote write relabel** `write_relabel_configs` | **Không**: local TSDB đã ingest | Chỉ giảm outbound remote copy |
| **Recording rules** sau ingest | **Không**: raw vẫn tồn tại | Tạo aggregate series mới, thuận tiện query |
| **Grafana transforms** | **Không** | Chỉ thay hình ảnh trả về; index/labels raw không đổi |
| **Giảm retention** | **Không chặn series mới** | Có thể giảm disk/historical scope; không chữa ingress churn |

### Ví dụ filter an toàn khi chưa kịp sửa exporter

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_request_by_id_total'
        action: drop
```

Filter này **loại toàn bộ metric family** có ID biến thiên trước TSDB ingest. Trong lab ta sẽ chạy một Prometheus **RAW** không filter và một **PROTECTED** có filter để đối chiếu. Nếu business còn cần tổng request count, producer phải phát một Counter tổng hợp **khác** không có request ID.

### `labeldrop` không phải phép cộng

Giả sử exporter phát:

```text
requests_total{service="checkout",request_id="a"} 1
requests_total{service="checkout",request_id="b"} 1
```

Nếu dùng `labeldrop request_id`, cả hai có cùng labelset `requests_total{service="checkout"}` trong một scrape. Prometheus **không tự cộng thành 2**: có thể xuất hiện duplicate samples/ingest errors. Đây là lý do khi không sửa được exporter ngay, **drop cả unsafe metric family** là lựa chọn phòng vệ rõ semantics hơn.

## 13. `sample_limit` và label limits: hàng rào, không phải bộ lọc thông minh

Prometheus có các giới hạn theo scrape job, ví dụ:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    sample_limit: 20000
    label_limit: 20
    label_name_length_limit: 120
    label_value_length_limit: 200
    body_size_limit: 10MB
    static_configs:
      - targets: ["checkout-exporter:8000"]
```

Theo tài liệu cấu hình hiện hành, `sample_limit` đo số samples **sau metric relabeling**; nếu vượt giới hạn, **toàn bộ scrape bị coi thất bại**, không đơn giản “chỉ nhận 20.000 samples đầu”. `label_limit` và các giới hạn length cũng có thể khiến scrape fail. `body_size_limit` đặt mức dung lượng HTTP response giải nén trước khi parse/ingest (có tính năng/behavior thay đổi theo version).

### Hậu quả nếu cấu hình quá thấp

- Target chuyển `up=0`; dashboards và alerts có thể mất toàn bộ metrics từ source đó.
- `sample_limit` không hạn chế được **series churn giữa nhiều scrapes** nếu mỗi scrape chỉ có một ít series nhưng đều là labelsets mới.
- Metric relabel có thể giảm số samples đến dưới `sample_limit`, nhưng exporter vẫn tốn CPU/network trước khi filter.
- Các limits phải có **alert rõ ràng**, runbook và budget phù hợp; không dùng chúng thay instrumentation review.

### `target_limit` và `keep_dropped_targets`

Nếu số targets từ service discovery phình ra do quá nhiều pods/nodes, `target_limit` có thể giới hạn accepted targets; `keep_dropped_targets` liên quan số dropped targets được giữ trong memory cho việc inspect. Chúng không trực tiếp làm sạch `request_id` từ payload exporter. Dùng đúng công cụ cho đúng nguồn.

## 14. Tại sao giảm retention không giải quyết RAM growth ngay?

Prometheus lưu dữ liệu gần đây trong TSDB **Head**, được ghi WAL/chunks và dần compact thành blocks. Retention time/size chủ yếu điều khiển dữ liệu blocks lưu trữ dài hạn; nó **không phải một bộ lọc labelsets** trước ingestion.

Khi label churn diễn ra liên tục:

1. Mỗi giá trị mới tạo một time series trong Head.
2. Dữ liệu cũ có thể còn trong Head/blocks theo lifecycle.
3. Exporter ngừng xuất labelset cũ, nhưng Head không hủy mọi cấu trúc tức thời.
4. Prometheus dọn dữ liệu khi Head compaction/truncation/GC thích hợp; memory metrics có thể giảm **sau một khoảng trễ**.
5. Nếu cứ tạo series mới, bộ nhớ/WAL/index lại phình tiếp.

**Đừng điều chỉnh `--storage.tsdb.retention.time` từ 15d xuống 1h để mong RSS giảm trong 1 phút.** Làm thế có thể gây mất dữ liệu vận hành nhưng không chặn nguồn churn. Retention thấp còn làm mất history cần so trước/sau incident.

### Không xóa WAL/TSDB để giải quyết vấn đề đang ingest

Nếu bạn xóa volume TSDB rồi restart, số series/heap có thể **tạm thấp hơn**, nhưng exporter vẫn phát IDs mới và bộ nhớ sẽ lại tăng. Đồng thời bạn phá hủy bằng chứng và dữ liệu incident. Chỉ thực hiện destructive TSDB operations theo quy trình backup/approval độc lập, **không** coi là giải pháp chữa cardinality.

Nguồn: https://prometheus.io/docs/prometheus/latest/storage/

## 15. Recording rules và aggregation giúp query, nhưng không chữa ingestion root cause

Một recording rule đúng:

```yaml
groups:
  - name: checkout-traffic
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, route, status_class) (
            rate(http_requests_total[5m])
          )
```

Nó giúp dashboards truy vấn nhanh, có thể giảm CPU query nhiều lần. Nhưng **raw http_requests_total với mọi request ID/route value** đã ingest và vẫn tồn tại trong TSDB; output recording rule chỉ tạo **thêm** derived series.

### Không aggregate Counter trước `rate`

Không làm:

```promql
rate(
  sum by (service) (
    http_requests_total
  )[5m:]
)
```

Query sử dụng subquery có thể chạy nhưng **sum trước rate** che Counter reset độc lập từ các instances. Đúng hơn:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Tuy nhiên, nếu raw family gắn mỗi request một ID mới, các Counters đó có rất ít samples/series và `rate` cũng **không có ý nghĩa**; phải sửa instrumentation ở nguồn.

## 16. Tư duy xử lý incident: contain nhưng không phá observability

Khi Prometheus đã gần memory limit, việc đầu tiên không nhất thiết là restart. Cần đánh giá **khả năng tiếp tục thu thập critical metrics** và mức độ sắp OOM.

### Thứ tự ưu tiên

1. **Ổn định hệ thống:** xác định server/Pod nào, memory limit, remaining headroom, scrape/query availability và alerting coverage.
2. **Xác định nguồn:** TSDB head series/created rate, top metric families, label values, per-target `scrape_series_added`.
3. **Chặn churn mới:** fix exporter trước; nếu không kịp, dùng metric relabel **drop cả family** ở job gây hại.
4. **Giữ SLI/SLO:** bảo đảm các metric an toàn cần thiết (traffic, errors, latency, `up`) vẫn đến.
5. **Quan sát phục hồi:** created rate về thấp, head series ngừng tăng; RSS/heap có thể giảm trễ theo Head truncation/GC.
6. **Phân tích lâu dài:** label contracts, budgets, CI tests, canary rollout, limits và owner.

### Khi cần tăng RAM?

Nếu bộ nhớ chỉ còn vài phần trăm và OOM sắp xảy ra, **tăng limit/tách shard** có thể là biện pháp giảm thiểu tạm thời, sau khi đánh giá capacity và quyền thao tác. Nhưng nếu label churn tiếp tục nhân theo số request IDs, không có mức RAM hợp lý nào là giải pháp cuối cùng. Nâng RAM không thay đổi lượng series tạo ra/giây.

### Khi cần giảm query pressure?

Nếu head series ổn định, memory spike chỉ xảy ra khi Grafana load toàn bộ metric với `{__name__=~".+"}` hoặc PromQL join quá rộng, nên chặn query tốn tài nguyên, áp `--query.max-samples`/timeouts/concurrency limits theo version và tối ưu dashboard/rules, không tùy tiện drop metrics của ứng dụng. Đây là một nhánh điều tra khác.

## 17. Lab có thể thực hành: hai Prometheus scrape cùng một exporter “churn”

Lab tạo **cùng một exporter Python**, nhưng hai Prometheus instances độc lập:

- **RAW** (host `127.0.0.1:9091`): ingest tất cả series, kể cả metric cố tình chứa `request_id` giả và đổi liên tục.
- **PROTECTED** (host `127.0.0.1:9090`): dùng `metric_relabel_configs` để drop **toàn bộ metric family unsafe** trước local TSDB, vẫn giữ metrics vận hành hữu ích.

```mermaid
flowchart LR
  E["Python synthetic exporter\n100 fake request IDs / 10s"] -->|"scrape"| R["Prometheus RAW\n:9091"]
  E -->|"scrape"| P["Prometheus PROTECTED\n:9090"]
  R --> RM[("TSDB RAW\nseries_created ↑\nhead_series ↑")]
  P --> F["metric_relabel\nDROP request_by_id"]
  F --> PM[("TSDB PROTECTED\nseries near stable")]
  RM --> Q["TSDB Status + PromQL\nCompare"]
  PM --> Q
```

### Câu hỏi lab cần chứng minh

1. Raw exporter chỉ gửi khoảng **100 request-ID labelsets mỗi scrape** (chưa tính vài metrics an toàn), nhưng **100 nhãn mới mỗi 10s**, tạo bậc độ lớn **600 series mới/phút** ở RAW.
2. Head series RAW tăng dần vì series cũ vẫn còn ở Head trong một khoảng thời gian, dù exporter đã ngừng phát các ID cũ.
3. PROTECTED vẫn scrape target thành công và giữ `demo_http_requests_total`, `demo_queue_depth`, nhưng không ingest `demo_request_by_id_total`.
4. PROTECTED có `scrape_samples_scraped` vẫn gần 100+ series/exposition, nhưng `scrape_samples_post_metric_relabeling` giảm; filter **không làm exporter gửi ít bytes hơn**.
5. Khác biệt trên TSDB status rõ hơn RSS trong một lab ngắn: vài nghìn series có thể **chưa đủ** làm RSS chênh nhiều MiB ổn định do runtime/GC/mmap.

### Phạm vi an toàn

- Dữ liệu giả `LAB-000123-0042`, **không** đọc UUIDs thật, email, account IDs, môi trường hay logs production.
- Prometheus host ports chỉ bind loopback; không publish exporter host port.
- Không remote write, không Alertmanager gửi email, không gắn volumes thật.
- Không bật admin delete/lifecycle APIs; test chỉ dùng Read APIs.
- **Không** tăng số series/epoch lên hàng triệu để “test OOM”; lab giới hạn nguồn nhằm minh họa mà không phá máy người học.

## 18. Cấu trúc thư mục và các phiên bản lab

Trên máy có Docker Compose V2:

```bash
mkdir -p prometheus-cardinality-triage-lab/exporter
mkdir -p prometheus-cardinality-triage-lab/config
cd prometheus-cardinality-triage-lab
```

Sơ đồ:

```text
prometheus-cardinality-triage-lab/
├── compose.yaml
├── exporter/
│   └── exporter.py
└── config/
    ├── raw.yml
    ├── protected.yml
    └── alerts.yml
```

| Thành phần | Image | Vai trò |
| --- | --- | --- |
| Exporter | `python:3.12-alpine` | Sử dụng Python standard library, tạo labels synthetic |
| Prometheus RAW | `prom/prometheus:v3.5.0` | Quan sát TSDB tăng series |
| Prometheus PROTECTED | `prom/prometheus:v3.5.0` | So sánh filtering trước ingest |

Đây là **tags minh họa**, không tuyên bố mới nhất hoặc đã được kiểm tra security; nếu chạy trên production cần pin digest và review version. Các file được trình bày ở đây là **ví dụ người học tự tạo**; worker chỉ chỉnh sửa chính file bài học và metadata được giao.

## 19. Exporter Python tạo chuỗi động với tải có giới hạn

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()
EPOCH_SECONDS = 10
SERIES_PER_EPOCH = 100


def exposition():
    elapsed = max(0, int(monotonic() - START))
    epoch = elapsed // EPOCH_SECONDS
    lines = [
        "# HELP demo_http_requests_total Stable aggregate request counter.",
        "# TYPE demo_http_requests_total counter",
        'demo_http_requests_total{service="checkout",route="/orders/{id}",status_class="2xx"} '
        + str(10 * elapsed),
        "# HELP demo_queue_depth Stable queue gauge.",
        "# TYPE demo_queue_depth gauge",
        'demo_queue_depth{service="checkout",queue_role="processing"} 3',
        "# HELP demo_request_by_id_total Synthetic high-churn anti-pattern.",
        "# TYPE demo_request_by_id_total counter",
    ]

    for i in range(SERIES_PER_EPOCH):
        # Chỉ là ID giả, riêng cho mỗi epoch, không liên quan request thật.
        synthetic_id = f"LAB-{epoch:08d}-{i:04d}"
        lines.append(
            'demo_request_by_id_total{service="checkout",'
            f'request_id="{synthetic_id}"'
            "} 1"
        )

    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        payload = exposition()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Kiểm tra semantics của exporter

- `demo_http_requests_total` có **một series ổn định**, tăng xấp xỉ 10/s.
- `demo_queue_depth` là **Gauge ổn định** bằng 3, không lấy `rate` để biết queue hiện tại.
- `demo_request_by_id_total` có **100 series tại một thời điểm**. Sau mỗi 10s, 100 IDs đổi thành 100 labelsets khác. Mỗi Counter series unsafe có giá trị 1; vì hầu hết chỉ được scrape 1–2 lần rồi biến mất, `rate` trên các Counter đó không phải cách đo business traffic.
- Có thể xuất hiện khoảng 600 **unique** request-ID series mỗi phút trong steady state, cộng/trừ do thời điểm scrape và start. Đây là **churn**, không phải exporter luôn gửi hàng nghìn samples trong một scrape.
- Không lấy chúng làm dữ liệu khách hàng: prefix `LAB-` và thứ tự tăng chỉ là lab fixture.

### Vì sao không sinh hàng nghìn IDs mỗi HTTP request?

Mục tiêu là chứng minh **series identity**. Nếu mỗi scrape phát hàng triệu nhãn, lab có thể gây OOM, disk fill và mất ổn định máy; không cần như vậy để thấy created rate/TSDB status thay đổi.

### Phân biệt client/request count với synthetic metric

Counter ổn định `demo_http_requests_total` tăng theo uptime của exporter Python, **không** phải số HTTP requests thật từ người dùng. Khi exporter restart, giá trị reset. Counter per-ID unsafe = 1 biểu diễn cố tình tạo labelsets mới, không có ý nghĩa `rate`; dữ liệu này chỉ dùng để kiểm tra cardinality.

## 20. Hai cấu hình Prometheus: RAW vs PROTECTED

### A. Tạo `config/raw.yml`

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["prom-raw:9090"]

  - job_name: demo-churn
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
```

RAW không có filter: đây là **đối chứng có chủ ý với labels giả**. Không áp dụng nguyên mẫu này cho exporter sản xuất có PII, secrets hoặc request IDs thật.

### B. Tạo `config/protected.yml`

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["prom-safe:9090"]

  - job_name: demo-churn
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_request_by_id_total'
        action: drop
```

Một metric family bị drop, nhưng các metrics an toàn **vẫn còn**. `metric_relabel_configs` không áp dụng cho `up` Prometheus tự tạo, nên cả RAW và PROTECTED có thể `up{job="demo-churn"}=1`.

### Không “giấu” unsafe data trong metric relabel result

Exporter vẫn phát raw `/metrics` có fake request IDs; PROTECTED chỉ **không ingest** chúng. Khi fix production, phải sửa instrumentation và bảo vệ exporter endpoint. Metric relabel là **biện pháp tạm thời hoặc policy chặn có kiểm soát**, không phải lý do để code tiếp tục phát user IDs.

### Nếu muốn giữ tổng request count?

Trong bài, `demo_http_requests_total` là Counter an toàn có sẵn nên không mất tổng traffic. Nếu exporter chỉ phát family per-ID và không có aggregate equivalent, **không thể drop request_id label rồi coi như có Counter tổng**; cần thay exporter hoặc một processing layer thực hiện aggregate đúng từ các events được kiểm soát.

## 21. Alerts cho churn và rủi ro OOM trong lab

Tạo `config/alerts.yml`, dùng chung cho hai Prometheus instances:

```yaml
groups:
  - name: synthetic-cardinality
    interval: 15s
    rules:
      - alert: PrometheusHeadSeriesChurnHighLab
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{
              job="prometheus-self"
            }[1m]
          ) > 5
        for: 2m
        labels:
          severity: warning
          scenario: synthetic-churn
        annotations:
          summary: "Prometheus đang tạo nhiều series mới"
          description: "Kiểm tra /api/v1/status/tsdb và scrape_series_added"

      - alert: PrometheusHeadSeriesAboveLabBudget
        expr: |
          prometheus_tsdb_head_series{
            job="prometheus-self"
          } > 2000
        for: 1m
        labels:
          severity: warning
          scenario: synthetic-cardinality
        annotations:
          summary: "Số series Head vượt ngân sách demo"
```

### Tại sao hai rules đo hai điều khác nhau?

- Alert **ChurnHighLab** chỉ kiểm tra tốc độ tạo series >5/s; với exporter tạo bậc ~10 series/s, RAW có thể firing sau warm-up. PROTECTED không ingest family unsafe nên created rate từ job exporter gần như không tăng.
- Alert **HeadSeriesAboveLabBudget** xem tổng Head series >2.000. Nó không phân biệt một tập series ổn định với 2.001 series hay churn liên tục; cần dùng **cả hai** để chọn giải pháp.
- Các ngưỡng `5/s` và `2.000` **chỉ áp dụng cho lab**; không lấy làm SLO hoặc budget production.
- Nếu Grafana/dashboard tạo recording rules khác, Head series cũng tăng theo số derived series; trong lab không có source đó.

**Không cấu hình Alertmanager receiver**, nên alerts có thể hiển thị trong `/api/v1/alerts` nhưng không gửi notification ngoài container. Khi lab ngắn hơn `for`, alert có thể ở Pending thay vì Firing; kiểm tra expression trước.

### Production không chỉ đo RSS

Một alert hữu ích cần phối hợp:

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
prometheus_tsdb_head_series
```

```promql
process_resident_memory_bytes
```

và **container memory / limit** từ cAdvisor/Kubernetes cùng `up` của external monitoring. Alert “head series tăng” mà process đã chết cũng sẽ biến mất nếu hệ chỉ tự monitor.

## 22. Docker Compose với hai TSDB độc lập

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prom-raw:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9091:9090"
    volumes:
      - ./config/raw.yml:/etc/prometheus/prometheus.yml:ro
      - ./config/alerts.yml:/etc/prometheus/alerts.yml:ro
      - tsdb-raw:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --storage.tsdb.retention.time=24h
    depends_on:
      - demo-exporter

  prom-safe:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/protected.yml:/etc/prometheus/prometheus.yml:ro
      - ./config/alerts.yml:/etc/prometheus/alerts.yml:ro
      - tsdb-safe:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --storage.tsdb.retention.time=24h
    depends_on:
      - demo-exporter

volumes:
  tsdb-raw:
  tsdb-safe:
```

### Vì sao hai volumes riêng?

RAW và PROTECTED phải lưu dữ liệu trong **hai TSDB độc lập**; không để hai Prometheus processes cùng ghi một directory. Nếu chia sẻ volume, ngoài nguy cơ hỏng dữ liệu, kết quả “filter thành công” cũng không còn tách bạch. `tsdb-raw` và `tsdb-safe` được Docker Compose tạo theo project scope.

### Những gì lab không bảo đảm

- Chỉ một exporter và hai Prometheus test instances, **không** phải Prometheus HA replicas thực để production.
- Lab không đo chính xác MiB/series của các versions; RSS có overhead và noise.
- Lab không giới hạn container RAM quá thấp để chủ động gây OOM; không nên test destructive OOM trên máy đang làm việc.
- `depends_on` không đợi exporter thật sự sẵn sàng; một vài scrape đầu có thể `up=0`.
- Không public receiver/exporter/Prometheus trong mạng rộng; Docker local loopback không thay thế TLS/auth của production.

## 23. Kiểm tra config/rules trước khi khởi động

Tại thư mục `prometheus-cardinality-triage-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-raw \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-safe \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-raw \
  check rules /etc/prometheus/alerts.yml
```

Nếu một lệnh trả nonzero exit code, sửa config/rules trước khi start. `promtool check config` kiểm tra syntax/schema, **không** chứng minh exporter đang phát dữ liệu hợp lệ hoặc RAM không tăng.

### Khởi động

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=60 demo-exporter
docker compose logs --tail=80 prom-raw
docker compose logs --tail=80 prom-safe
```

### Health/readiness

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
```

Endpoint `/-/ready` thành công không chứng minh cardinality budget ổn. Phải kiểm tra **Head series trends** và **TSDB top labels**.

### Kiểm tra raw exposition ở container

```bash
docker compose exec demo-exporter python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode()[:2500])'
```

Output chỉ in **2.500 ký tự đầu** của dữ liệu tổng hợp. Nó sẽ cho thấy metric `demo_request_by_id_total` có `request_id="LAB-..."`. Trong production không dump raw labels có PII/secrets vào console hoặc ticket công khai.

## 24. Bước đo số 1: so head series và tốc độ tạo

Mở hai Prometheus Query UIs:

- RAW: `http://127.0.0.1:9091`.
- PROTECTED: `http://127.0.0.1:9090`.

Chạy **cùng PromQL** trên từng hệ sau khi self-scrape đủ samples:

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

```promql
rate(
  prometheus_tsdb_head_series_created_total{
    job="prometheus-self"
  }[1m]
)
```

```promql
rate(
  prometheus_tsdb_head_series_removed_total{
    job="prometheus-self"
  }[5m]
)
```

```promql
prometheus_tsdb_head_chunks{job="prometheus-self"}
```

### Kết quả dự kiến theo bậc độ lớn

| Chỉ số | RAW | PROTECTED |
| --- | --- | --- |
| Head series | Tăng khi mỗi epoch có ID mới | Chủ yếu self metrics + stable demo metrics |
| Created rate | Khoảng **10 unique series/s** từ unsafe family, cộng transient khác | Thấp sau warm-up |
| Removed rate | Có thể **0 ban đầu** vì Head chưa cleanup | Thường thấp |
| Head chunks | Có thể tăng do tạo series/chunk mới | Tương đối ổn định |
| RSS | Có thể cao hơn, nhưng nhiễu/GC/mmap ảnh hưởng | Có thể gần RAW trong lab ngắn |

Đây là **kỳ vọng lý thuyết**, không phải số đo đã thực thi. Nếu RAW Head series không tăng, kiểm tra exporter đang đổi ID theo thời gian chưa, target `up`, `metric_relabel_configs` có bị copy nhầm và interval đang quan sát.

### Cảnh giác với timestamp

`rate(...[1m])` cần **ít nhất hai samples**. Ngay sau start, expression có thể rỗng; khi self-scrape và exporter hoạt động trong vài phút, mới so steady-state. Prometheus tự tạo các series metrics mới trong startup, nên created rate PROTECTED có thể cao ban đầu rồi giảm.

## 25. Bước đo số 2: khoanh vùng job bằng `scrape_series_added`

Trên RAW:

```promql
scrape_series_added{job="demo-churn"}
```

Với exporter cố ý tạo 100 IDs mỗi 10s, khi scrape 5s có thể thấy số liệu khoảng **100 trên scrape rơi vào epoch mới**, và gần 0 trên scrape còn lại (xấp xỉ, phụ thuộc thời điểm). Trên PROTECTED metric unsafe bị drop trước ingest nên `scrape_series_added` từ job demo thường gần 0 sau warm-up.

Để làm mượt dao động scrape:

```promql
avg_over_time(
  scrape_series_added{job="demo-churn"}[2m]
)
```

Không gọi `rate(scrape_series_added[2m])` vì `scrape_series_added` là **gauge không phải Counter**. Trong production:

```promql
topk(
  20,
  avg_over_time(scrape_series_added[15m])
)
```

cho biết những targets có xu hướng phát thêm nhiều series. Nếu targets tồn tại ngắn rồi bị xóa khỏi discovery, cần thêm release/SD metadata và expected target inventory.

### Cẩn thận khi đo head created rate

`prometheus_tsdb_head_series_created_total` được đo ở cấp **Prometheus TSDB Head**, gồm series do tất cả scrape jobs, recording rules và ingestion paths tạo ra; nó **không có label job của ứng dụng gây nguồn churn**. Label `job="prometheus-self"` trên series metric này chỉ nói **job thu thập metric giám sát**, không phải nguồn tạo series. Muốn tìm job nguồn, dùng `scrape_series_added`, TSDB top families và điều tra config/target mapping.

## 26. Bước đo số 3: TSDB status top metrics và labels

Thử ngay trên RAW và PROTECTED:

```bash
curl -fsS 'http://127.0.0.1:9091/api/v1/status/tsdb?limit=10'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=10'
```

### RAW: kỳ vọng một family nổi bật

Sau nhiều epoch:

```json
{
  "status": "success",
  "data": {
    "headStats": {
      "numSeries": 2650,
      "chunkCount": 3200,
      "minTime": 1760000000000,
      "maxTime": 1760000600000
    },
    "seriesCountByMetricName": [
      {"name": "demo_request_by_id_total", "value": 2400}
    ],
    "labelValueCountByLabelName": [
      {"name": "request_id", "value": 2400}
    ]
  }
}
```

**Số liệu chỉ minh họa cấu trúc** sau một vài phút; timestamps và counts thực khác tùy scrape, startup/self metrics và API top-limit. Response thật còn có các trường như `memoryInBytesByLabelName` và `seriesCountByLabelValuePair`. Không copy một output mẫu rồi ghi “đã đo”.

### PROTECTED: kỳ vọng không có family unsafe

`seriesCountByMetricName` trên PROTECTED sẽ **không có** `demo_request_by_id_total` nếu TSDB đó được tạo mới từ config có filter trước ingest. `labelValueCountByLabelName` cũng không có `request_id` trong lab. Nhưng nếu một PROTECTED TSDB từng ingest data unsafe **trước khi bật filter**, series cũ có thể vẫn nằm trong Head/blocks; đừng dùng một query tức thời rỗng làm bằng chứng xóa history.

### Tránh lấy dữ liệu nhạy cảm khi debug production

Thay vì gọi `/api/v1/label/user_email/values` và dán toàn bộ emails vào Slack, hãy ưu tiên **số lượng và tên nhãn** trên TSDB status, logs đã redacted và review instrumentation ở nguồn. Dữ liệu lab `LAB-...` hoàn toàn giả nên có thể xem để học, còn production phải tuân thủ privacy/security policies.

## 27. Bước đo số 4: filter có giảm samples sau relabeling không?

Trong từng Prometheus:

```promql
scrape_samples_scraped{job="demo-churn"}
```

```promql
scrape_samples_post_metric_relabeling{job="demo-churn"}
```

```promql
scrape_samples_scraped{job="demo-churn"}
-
scrape_samples_post_metric_relabeling{job="demo-churn"}
```

Kỳ vọng **RAW** post ≈ raw (khoảng 102 samples: 100 unsafe + 2 stable, không tính self-generated scrape metrics), **PROTECTED** pre ≈102 và post ≈2 stable samples. Đơn vị là **samples per scrape**, không phải bytes hay cumulative series count.

### Vì sao không giảm source traffic?

PROTECTED vẫn phải tải và parse HTTP `/metrics`, vì metric relabel chạy **sau scrape/parsing**. Network/exposition payload chứa 100 fake request-ID samples vẫn phải truyền trong Compose network. Để giảm thật sự CPU/network ở exporter và ngăn lộ PII, phải **thay instrumentation** không xuất family unsafe ngay từ nguồn.

### Một phát hiện bất thường

Nếu `scrape_samples_post_metric_relabeling` bằng 0 trên PROTECTED trong khi `demo_http_requests_total` nên có, có thể regex drop quá rộng hoặc scrape failed. Kiểm tra `up`, config `metric_relabel_configs` và raw exposition; đừng coi “filter càng nhiều càng tốt”.

## 28. Bước đo số 5: metrics nghiệp vụ vẫn đúng không?

Trên RAW và PROTECTED:

```promql
demo_queue_depth{job="demo-churn"}
```

Kỳ vọng Gauge = **3**.

```promql
sum by (service) (
  rate(demo_http_requests_total{job="demo-churn"}[1m])
)
```

Kỳ vọng khoảng **10 requests/s** theo script synthetic sau khi đủ samples; khác chút do số giây được làm tròn và scrape timing. Đây là **Counter ổn định** để giữ quan sát cơ bản sau khi drop per-ID family.

### Đảm bảo không lấy Counter per-request làm rate

```promql
rate(demo_request_by_id_total[1m])
```

không có ý nghĩa làm tổng throughput: mỗi request-ID series xuất hiện rất ít scrape, với giá trị thường giữ 1, còn sau PROTECTED thì family hoàn toàn không tồn tại. Tổng throughput phải đến **metric aggregate có semantics đúng** từ exporter.

### Bằng chứng lọc được chấp nhận

1. `up{job="demo-churn"}=1`.
2. `demo_queue_depth` và `demo_http_requests_total` vẫn có ở PROTECTED.
3. `demo_request_by_id_total` **không xuất hiện** trong PROTECTED TSDB mới.
4. `scrape_series_added` và `head_series_created_total` không còn tăng cao do family đó.
5. `scrape_samples_post_metric_relabeling` giảm đúng số samples unsafe.
6. **Raw exporter vẫn unsafe** trong demo, nên production source fix vẫn cần.

## 29. Thực nghiệm phụ: vì sao RSS không giảm ngay khi ngừng churn?

Để quan sát việc Head giữ cấu trúc cũ, người học có thể **dừng exporter trong lab** sau vài phút:

```bash
docker compose stop demo-exporter
```

Ở RAW, `up{job="demo-churn"}` chuyển thành `0` khi target vẫn được cấu hình và HTTP scrape fail. `prometheus_tsdb_head_series_created_total` có thể ngừng tăng mạnh do không còn samples mới, nhưng `prometheus_tsdb_head_series` **không nhất thiết giảm ngay**: những labelsets cũ còn thuộc Head block.

### Điều gì diễn ra khi exporter dừng?

- Prometheus không nhận thêm series từ exporter đó, nhưng TSDB có thể vẫn giữ chunks/index trong Head cho đến lifecycle cleanup/truncation.
- `process_resident_memory_bytes` có thể **không giảm tương ứng** do heap runtime, mmap và page cache.
- `prometheus_tsdb_head_series_removed_total` có thể chưa tăng ngay.
- Dashboard PromQL với lookback/range có thể còn thấy dữ liệu cũ trong một thời gian.
- Các source metrics `up` và scrape failures giúp phân biệt “churn dừng vì đã sửa” với “churn dừng vì exporter chết”.

### Khi nào một kết luận là hợp lệ?

**Không** tuyên bố “sửa xong” chỉ vì created rate về 0 sau khi dừng exporter; đó là **mất nguồn dữ liệu**. Kết luận thành công khi một nguồn phát **vẫn UP và vẫn cung cấp metrics hợp lệ**, nhưng series creation không tăng do nhãn dynamic.

Khôi phục exporter:

```bash
docker compose start demo-exporter
```

Vì script dùng process uptime, các epoch IDs có thể bắt đầu lại từ đầu sau restart. Một vài labels có thể trùng với dữ liệu cũ trong demo; **không** dùng giai đoạn sau restart để suy chính xác số series unique lifetime. Trong production, timestamps và source identity cũng cần được review khi restart.

## 30. Thử giới hạn `sample_limit` trong lab để tránh hiểu nhầm

**Chỉ trong Compose lab**, sửa scrape job `demo-churn` của RAW để thêm:

```yaml
sample_limit: 50
```

Exporter vẫn phát khoảng **102 samples** mỗi scrape, nên vì count sau metric relabel >50, **toàn bộ scrape bị đánh dấu fail**. Target `up` có thể chuyển thành `0` sau reload/restart có kiểm soát.

### Tại sao không nên dùng giới hạn đó làm “chữa” cardinality?

1. Nó có thể làm **mất cả các metrics an toàn** từ cùng exporter.
2. Nó **không** chặn dynamic ID labels có chỉ vài series mỗi scrape nhưng thay đổi liên tục.
3. Nó có thể dẫn đến monitoring blind spot thay vì giảm tải từ nguồn.
4. Nó cần alert cho scrape failures, không phải silently thả mất samples.
5. Nó không tự giảm payload exporter hoặc thay đổi high-cardinality label contract.

Nếu muốn thử đúng, trước hết cần **restore config RAW hợp lệ** và kiểm tra `promtool` trước khi start. Bài này không bật `--web.enable-lifecycle`, nên sửa file một mình **không** đồng nghĩa server tự reload; trong lab có thể restart container có kiểm soát sau khi validate. Không áp dụng cách cố tình làm scrape fail lên production.

### So `sample_limit` với `metric_relabel_configs`

PROTECTED loại unsafe metric **trước khi đếm sample_limit sau relabeling**, nên với `sample_limit: 50` phù hợp và chỉ còn 2 metrics an toàn, job có thể vẫn scrape thành công. Nhưng đây là hậu quả **cấu hình có chủ đích**, không được áp dụng blanket regex vào mọi job mà thiếu kiểm thử.

## 31. Hình thức sửa instrumentation đúng và migration plan

### A. Từ mỗi request một nhãn thành Counter aggregate

**Không nên:**

```python
request_counter.labels(
    request_id=request.headers.get("X-Request-ID"),
    path=request.url.path,
    user_id=request.user.id,
).inc()
```

**Nên:**

```python
request_counter.labels(
    service="checkout",
    route="/orders/{order_id}",
    method="GET",
    status_class="2xx",
).inc()
```

Đây là **pseudo-instrumentation** để mô tả contract; Python client thật cần khởi tạo Counter với danh sách nhãn trước khi gọi `labels`. Route template phải đến từ router framework hoặc mapping được kiểm soát, không phải raw path được “regex tẩy số” mà bỏ lọt IDs dưới định dạng khác.

### B. Không làm mất ability debug

Khi cần tìm chính request gặp lỗi, dùng **trace/log** có quyền truy cập theo tenant/security policy và retention phù hợp. Ở metrics:

- Tổng requests theo route/status class.
- Histogram duration theo route template và status class.
- Count error by finite reason/category.
- Queue depth theo queue role/service.
- Deployment build info một metric có cardinality thấp.

Trong trace/log, IDs cũng có thể là sensitive; phải có redaction/auth/retention, không mặc định log/traces là nơi an toàn tuyệt đối.

### C. Canary với metric name mới

Nếu sửa old family gây thay đổi semantics, có thể tạm xuất **metric aggregate an toàn tên mới** song song với old unsafe trong một canary được bảo vệ, rồi:

1. Chặn old unsafe family trước ingest ở backend viewer.
2. So volume/behavior của new aggregate metric với business counters trong test/staging.
3. Migrate dashboards/rules/alerts sang new metric.
4. Ngừng xuất old unsafe family tại exporter.
5. Theo dõi created rate và raw exposition sau release.
6. Xử lý historical copies/PII theo retention/incident owner nếu old metric có dữ liệu nhạy cảm.

**Đừng** để cả old và new families cùng gộp vào một `sum` rồi tính traffic double.

## 32. Kubernetes: Pod churn và labelmap có thể nhân toàn bộ TSDB

Một Prometheus dùng Kubernetes service discovery có thể thấy metadata như:

```text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_uid
__meta_kubernetes_pod_label_app_kubernetes_io_name
__meta_kubernetes_pod_label_team
__meta_kubernetes_pod_annotation_build_sha
```

Những `__meta_*` là nhãn tạm thời cho discovery/relabeling. Cấu hình sau dễ đẩy metadata thay đổi vào mỗi series:

```yaml
# KHÔNG NÊN, nếu Pod labels có dữ liệu tùy ý:
relabel_configs:
  - action: labelmap
    regex: __meta_kubernetes_pod_label_(.+)
```

### Thay bằng allowlist

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace

  - source_labels: [__meta_kubernetes_pod_label_app_kubernetes_io_name]
    target_label: app
```

Chỉ giữ metadata **cần để phân biệt/định tuyến series**. Nếu instance labels bị xóa quá tay, Counter của hai Pods có thể collision; cần đối chiếu exact target labels trong `/api/v1/targets` và các relabel rules.

### Pod name cũng có churn

Khi Deployment thay Pods theo mỗi rollout, `pod`/`instance` đổi; một mức series churn trong rolling deployments là **bình thường**. Cần so created rate với rollout events và thời gian, không đặt threshold “bất kỳ series mới nào cũng là lỗi”.

### Hạn chế lưu dropped targets

`keep_dropped_targets` có thể giữ lại metadata của các target bị drop để debug trong memory theo giới hạn, và SD metadata có thể tự lớn. Nếu target churn/dropped targets nhiều, đây là **một nguồn bộ nhớ khác** cần kiểm tra bên cạnh TSDB Head series, tùy Prometheus version/config.

## 33. OpenTelemetry, remote write và histogram: ba nguồn nhân cardinality

### A. OTel resource attribute promotion

Nếu Collector hoặc Prometheus OTLP receiver promote toàn bộ resource attributes thành labels, một `k8s.pod.uid`, `service.instance.id`, `container.id`, `request.id` hoặc custom customer metadata có thể làm nở time-series identity.

**Giải pháp:** giữ allowlist hữu hạn như `service.name`, `service.namespace`, `deployment.environment.name`, `k8s.cluster.name` sau review; tránh `promote_all_resource_attributes` khi nguồn metadata không có policy. Nhớ rằng resource metadata còn có thể tồn tại ở `target_info`; chặn ở SDK/Collector đúng context khi cần.

### B. Remote Write không làm nhẹ Head đã ingest

`write_relabel_configs` chỉ lọc series **trước khi gửi remote**. Local Prometheus vẫn chịu chi phí Head/WAL/index của unsafe family nếu `metric_relabel_configs` chưa drop. Nếu remote write bị down, queue có thể tăng memory và WAL backlog làm tình trạng trầm trọng hơn.

### C. Histogram buckets nhân labelsets

Một classic histogram có 10 finite buckets cộng `+Inf`/`_sum`/`_count` → **13 series trên mỗi labelset**. Nếu có 1.000 session IDs × 20 routes × 10 instances:

\[
1000\times20\times10\times13=2{,}600{,}000\ \text{series}
\]

cho **một histogram family** nếu tất cả combinations tồn tại. Native histograms gom buckets trong một sample type khác, có thể giảm số float bucket series, nhưng **không làm dynamic user/session labels biến mất**, và vẫn có chi phí native bucket entries/memory/remote write.

### Kết luận kiến trúc

Không coi việc chuyển classic→native, tắt remote write hay thêm Grafana recording rules là phương án sửa gốc khi labelsets tiếp tục thay đổi theo từng request. Cần **fix identity contract** trước.

## 34. Dashboard và alert về series growth/churn

Một dashboard trực ca nên hiển thị cùng thời trục:

| Panel | PromQL / nguồn | Mục đích |
| --- | --- | --- |
| Head series hiện tại | `prometheus_tsdb_head_series` | Tổng cardinality ở Head |
| Series created/s | `rate(prometheus_tsdb_head_series_created_total[5m])` | Churn đầu vào |
| Series removed/s | `rate(prometheus_tsdb_head_series_removed_total[5m])` | Cleanup Head |
| Head chunks | `prometheus_tsdb_head_chunks` | Chunks và lifecycle |
| RSS | `process_resident_memory_bytes` | Bộ nhớ resident |
| Go heap | `go_memstats_heap_alloc_bytes` nếu có | Live allocations/GC |
| Target series added | `topk(10,avg_over_time(scrape_series_added[15m]))` | Sources phát series mới |
| Raw/post-relabel samples | `scrape_samples_scraped` / `...post_metric_relabeling` | Tác động filter |
| Target scrape health | `up`, `scrape_duration_seconds` | Có mất observability không |
| TSDB top families/labels | `/api/v1/status/tsdb` | Điều tra nguyên nhân |
| Pod/cgroup memory | Container memory/limit và OOM events | Rủi ro restart |
| Deployment events | CD/Helm/K8s audit | Tương quan thời điểm tạo churn |

### Alert theo budget thực tế

Ví dụ PromQL (không phải rule production hoàn chỉnh):

```promql
rate(prometheus_tsdb_head_series_created_total[10m]) > 100
```

```promql
prometheus_tsdb_head_series > 1000000
```

Giới hạn `100 series/s` và `1.000.000 head series` **chỉ minh họa**, phải hiệu chuẩn theo footprint/replica/shard và burst deployments. Một cụm lớn có nhiều series bền vững có thể chấp nhận được, một cụm nhỏ có 100 series/s đổi request ID có thể nguy hiểm.

### Không dùng `or vector(0)` để “điền chỗ trống” mù quáng

Khi Prometheus process down, self-scrape metrics sẽ absent. Nếu dashboard tự biến absent thành zero churn và zero head series, on-call có thể tưởng hệ đã phục hồi. Cần external monitoring cho `up` và expected endpoint coverage.

### Query log và pprof là bước sau, không phải bước đầu

Nếu RSS tăng mà Head không đổi, có thể dùng **Prometheus query logs**, pprof/heap profiles theo đúng phiên bản và bảo vệ endpoints để tìm expensive queries/allocations. Những công cụ này có thể chứa labels/URLs/topology nhạy cảm; không bật debug endpoints công khai và không gửi heap/profile raw tới nơi chưa được duyệt.

## 35. Runbook 10 bước: xử lý bộ nhớ tăng do cardinality hoặc churn

### Bảng phân luồng nhanh

| Quan sát | Nhánh chẩn đoán ưu tiên | Sai lầm cần tránh |
| --- | --- | --- |
| Head series tăng + created/s tăng + RSS tăng | High cardinality/churn | Chỉ tăng RAM rồi bỏ qua nguồn phát |
| Head series gần ổn định + created/s cao + removed/s cao | High churn với Head cleanup | Kết luận “đã ổn” vì head plateau |
| Head series tăng + created/s thấp | Nhiều series bền vững, kiểm tra baseline/retention | Xóa WAL để giảm series |
| Head series ổn định + RSS tăng theo Grafana queries | Query allocations | Drop metrics sản xuất không cần thiết |
| Head series ổn định + remote queue tăng | Remote write backlog/memory | Tăng queue vô hạn |
| Sau release created/s nhảy cao | Instrumentation/labels/SD regression | Bỏ qua deploy diff |
| Sau rolling rollout vừa có old/new Pod series | Short-term expected deployment churn | Gắn nhãn incident ngay mà không xem rollout window |
| `scrape_series_added` cao tại một job | Source churn từ job đó | Tưởng mọi Head series do self scrape |
| `scrape_samples_scraped` cao nhưng series_added thấp | High sample count, labels ổn định | Gọi nhầm là churn |
| `up=0` sau thêm `sample_limit` | Toàn scrape vượt limits | Coi limit đã “lọc” được metrics |
| Labeldrop làm ingest errors | Collision do xóa distinguishing label | Đếm output sau drop như aggregate |
| Query API trả empty nhưng TSDB head lớn | Series stale/history/index | Kết luận data đã bị xóa |

### Bước 1 — Xác định mức độ khẩn cấp

Lấy tình trạng memory limit, số lần OOMKilled, độ trễ queries, scrape health, alerting coverage và external monitoring. Nếu Prometheus sắp chết, chuẩn bị biện pháp giảm tải có kiểm soát (chặn metric family unsafe, giới hạn query concurrency, tạm tăng memory budget hoặc shard có kế hoạch).

**Không** thao tác restart/xóa TSDB/retention một cách máy móc khi dữ liệu vận hành và bằng chứng incident còn cần giữ.

### Bước 2 — Xác định đúng process và khoảng thời gian

Ghi `cluster,environment,job,instance,pod`, Prometheus binary version, memory limit, thời điểm symptom bắt đầu, deployment events và lần thay scrape config gần nhất. Với HA Prometheus, pin endpoint của đúng replica; một load-balanced API có thể trả series từ instance khác.

### Bước 3 — Thu bằng chứng TSDB và memory

Đọc:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
rate(prometheus_tsdb_head_series_removed_total[5m])
```

```promql
process_resident_memory_bytes
```

và `prometheus_tsdb_head_chunks`, Go heap/cgroup metrics nếu có. Ghi **đồ thị trước và sau deploy** chứ không chỉ một sample.

### Bước 4 — Khoanh vùng offending metrics/labels

Truy cập `GET /api/v1/status/tsdb?limit=20` qua endpoint đã bảo vệ và xem `seriesCountByMetricName`, `labelValueCountByLabelName`, `memoryInBytesByLabelName`. Không dump mọi label values chứa PII. Kết hợp:

```promql
topk(20,avg_over_time(scrape_series_added[15m]))
```

Nếu nhiều scrape targets mới, kiểm tra `/api/v1/targets`, service discovery và relabel rules thay vì chỉ nhìn một exporter.

### Bước 5 — Chẩn đoán nguồn cardinality

Phân loại:

- **Per-request/PII labels:** request_id, user_id, raw URL, session ID.
- **Deployment identity churn:** Pod UID, build SHA, container ID, node/target labels.
- **Exporter buckets/cardinality:** histogram buckets × routes/status/instances.
- **OpenTelemetry resource promotion:** unbounded attributes đến metric labels.
- **Query/remote buffers:** Head không đổi nhưng memory do queries/queues.

Xác định nơi sửa gần nguồn nhất: instrumentation, Collector, target relabel, metric relabel, global rules hay Query API.

### Bước 6 — Contain an toàn

Với metric family rõ là unsafe/high churn và không có critical SLO duy nhất phụ thuộc nó, tạm `metric_relabel_configs` **drop cả metric family** trước ingest. Nếu cần giữ KPI, ưu tiên exporter phát aggregate family có semantics đúng. Validate bằng đúng version `promtool`; reload bằng cơ chế đã ủy quyền; **không** apply blanket labeldrop lên Counters khi có collision risk.

### Bước 7 — Xác minh không làm mất các metrics quan trọng

So `up`, `scrape_samples_scraped`/`scrape_samples_post_metric_relabeling`, `rate(requests_total)`, error/latency SLIs và alert state. Nếu filter làm KPI no-data, rollback có kiểm soát hoặc sửa metric contract; không tuyên bố success khi tất cả sources bị drop.

### Bước 8 — Theo dõi phục hồi theo thời gian

Expected sau khi ngăn churn mới:

1. `scrape_series_added` giảm ở offending targets.
2. `rate(head_series_created_total)` giảm sau latency của scrape/monitor.
3. `head_series` ngừng tăng; có thể giảm theo Head compaction/truncation sau một khoảng trễ.
4. `process_resident_memory_bytes`/Go heap có thể giảm không đồng bộ; quan sát cgroup/GC và query pressure.
5. `up` và critical SLIs vẫn ổn.

**Không đặt SLA “RSS phải giảm ngay sau 2 phút”** khi Head/Go runtime chưa dọn lịch sử. Nhưng nếu created rate tiếp tục cao, filter có thể chưa có hiệu lực hoặc còn nguồn churn khác.

### Bước 9 — Remediate lịch sử, scale và tính an toàn

Nếu issue liên quan PII/secrets trong metrics, dùng incident/security process đánh giá local TSDB/WAL/backups/remote copies và rotate secrets nếu cần. Nếu memory budget vẫn không đáp ứng **series ổn định đã được duyệt**, đánh giá giảm scrape scope, remote/write architectures, functional sharding và capacity planning. Không dùng destructive admin APIs để “quét sạch” sự cố đang tiếp diễn.

### Bước 10 — Postmortem và chống tái phát

Ghi timeline, offending family/label, created-rate trước/sau, Head/RSS, ảnh hưởng SLO, nguyên nhân code/relabel/discovery, kiểm thử regressions, owner, rollout/rollback và alert budgets. Đưa metric schema/label allowlist và cardinality tests vào CI/staging; không lặp lại incident mỗi release.

## 36. Những kịch bản khó và cách phân biệt

### Kịch bản A — Head cao nhưng `scrape_series_added` gần 0

Có thể hệ đang có **hàng trăm nghìn series bền vững**; created rate thấp vì đã tạo xong. Hoặc nguồn remote write/OTLP/recording rules tạo series không xuất hiện trong `scrape_series_added` của scrape targets. Kiểm tra TSDB top metric families, remote ingestion paths và historical/Head lifecycle. Không suy “churn không có, nên cardinality không đáng lo”.

### Kịch bản B — `created_total` tăng bền nhưng Head plateau

Có churn tiếp diễn và Head cleanup dần dọn series cũ. Khi created/s ≈removed/s, head count gần ổn nhưng CPU/index/WAL overhead vẫn đáng kể. Tạo đường baseline **per job** qua `scrape_series_added` và source identity.

### Kịch bản C — `scrape_samples_scraped` tăng đột biến sau SDK upgrade

Một SDK/Java Spring Boot exporter bắt đầu expose thêm metrics, classic Histogram có nhiều bucket boundaries hoặc thêm labels. Nếu labelsets **ổn định**, đây có thể là tăng sample count và series count một lần, không phải churn liên tục. Review metric families, new job targets và histogram bucket counts; thiết kế budget thích hợp thay vì giảm retention.

### Kịch bản D — Query memory spike vào giờ dashboard

`prometheus_tsdb_head_series` không đổi, created rate thấp nhưng RSS tăng mỗi lần người dùng chạy regex selector rộng, `group_left`/`group_right` join hoặc `histogram_quantile` trên hàng triệu series. Dùng query log/profiling có quyền thích hợp, giới hạn query max samples/timeout/concurrency theo version và tối ưu PromQL. Đừng đổ lỗi cho instrumentation khi churn không có bằng chứng.

### Kịch bản E — Remote write queue đầy khi WAN đứt

Remote write backlog/retries có thể tăng memory/disk theo config của sender, trong khi local Head series ổn định. Đọc các `prometheus_remote_storage_*` metrics được exporter thực sự cung cấp; names/labels khác theo release. Chọn retry/queue/WAL/durability theo topology, tránh tăng buffer vô hạn.

### Kịch bản F — Kubernetes deploy tạo burst series ngắn

Rolling update giữ old/new Pods cùng lúc; `pod` và `instance` đổi, created/s tăng rồi giảm khi rollout xong. Đây có thể là bình thường. Nếu created/s vẫn cao hàng giờ dù không có deployment, xem restart loops, Pod churn do autoscaler, labelmap hoặc exporter dynamic labels.

### Kịch bản G — Histogram p95 và memory tăng cùng lúc

Thêm bucket boundaries làm series tăng theo số labels, nhưng **không tự tạo churn** nếu bucket layout ổn định. Nếu SDK mỗi request lại đổi `route`/`request_id`, số buckets **nhân mức độ nguy hiểm**. Kiểm tra top metric families `_bucket` và labelValueCountByLabelName; chọn bucket layout quanh SLO mà không kéo raw URLs vào labels.

### Kịch bản H — Không thấy offending label trong `/status/tsdb` top 10

`limit=10` chỉ trả top entries; một label có 15.000 distinct values có thể xếp ngoài top 10 trong hệ lớn. Đặt `limit=50` hay 100 theo quyền/chi phí, đối chiếu exporter metadata và schema review. Không gọi `/api/v1/label/request_id/values` trên production rồi phát tán hàng nghìn IDs vào ticket.

### Kịch bản I — Apply metric relabel rồi Head vẫn cao

Nếu filter chỉ chặn **samples mới**, raw series cũ vẫn tồn tại trong Head/TSDB theo lifecycle. Kiểm tra created rate giảm, scrape post-relabel count giảm, API active config đúng trước khi chờ Head cleanup. Một Head cao ngay sau filter **không** chứng minh filter thất bại.

### Kịch bản J — Source stopped làm memory ổn định

Khi exporter chết, created rate bằng 0 và RSS có thể ngừng tăng. Nhưng `up=0` và critical SLI mất data. Đây không phải remediation thành công; yêu cầu nguồn **vẫn sống nhưng metrics labels an toàn**.

## 37. Quy trình regression test khi sửa label contract

### A. Test bộ nhãn được phép

Với mỗi metric family, khai báo schema:

| Family | Allowed labels | Forbidden/unbounded labels |
| --- | --- | --- |
| `http_requests_total` | `service,method,route,status_class` | `request_id,user_id,raw_path` |
| `http_request_duration_seconds` | `service,method,route,status_class,le` cho classic | `session_id,trace_id,full_url` |
| `process_queue_depth` | `service,queue_role,region` | `order_id,task_payload` |
| `build_info` | `service,version` có budget | `commit_per_request`, raw config |
| `exporter_errors_total` | `service,error_category` | `exception_message,customer_email` |

Chỉ check tên label chưa đủ: label `route` cũng có thể chứa GUID; test **giá trị phù hợp route template**, count distinct values và growth bound.

### B. Tests trên synthetic fixtures

1. Instrument 1.000 synthetic HTTP requests với 1.000 IDs khác nhau.
2. Khẳng định số series của `http_requests_total` không tăng tuyến tính theo số request IDs.
3. Khẳng định tên metric, types và labelsets ổn định giữa lần scrape 1/2/3.
4. Verify Counter tổng tăng đúng 1.000 và histogram count tăng tương ứng.
5. Add fake routes với Unicode/GUID/email/query params để bảo đảm instrumentation đưa về route template hoặc `unmatched`.
6. Chạy source exporter và Prometheus config canary; đo `scrape_series_added`/Head created rate sau warm-up.
7. Test release/upgrades, Kubernetes metadata, OTel transformations và rollback.
8. Không đẩy raw IDs/PII thực vào logs, traces hay CI artifacts.

### C. Prometheus preflight và runtime

```bash
promtool check config prometheus.yml
promtool check rules alerts.yml
```

`promtool` giúp validate YAML/PromQL nhưng **không** đo memory của exporter hay bảo đảm series cardinality; test schema/labels và load fixture phải là một tầng độc lập. Với test alerts, dùng `promtool test rules` và synthetic input series để xác minh thresholds không tạo false negatives.

### D. Acceptance criteria có thể đo

Ví dụ cho một service nhỏ sau canary:

```text
Desired metric contract:        /orders/{order_id}, not /orders/<id>
Known stable series families:   42
Unexpected dynamic labels:      0
Added series per scrape:        near 0 after warm-up
Head series growth from app:    bounded by known rollout churn
Stable Counter rate:            remains correct
Alerting:                       still has traffic/error/latency SLIs
Verdict:                        PASS only with evidence
```

Các con số là **đầu vào giả định** cho tiêu chí chấp nhận; phải dựa trên baseline thực của service/cluster. Không dùng raw cardinality quota quá thấp khiến alerts critical mất số liệu.

## 38. Bài tập thực hành với đáp án

Các ví dụ đều dùng **metric/label data giả lập**. Bài tập không yêu cầu truy cập Prometheus production hoặc xuất raw label values của khách hàng vào logs.

### Bài 1 — Xác định series identity

Hai samples cùng tên `requests_total` nhưng khác `request_id` có thuộc cùng một time series không?

**Đáp án:** **không**. Metric name + toàn bộ labelset quyết định danh tính; đổi một label value tạo series mới.

### Bài 2 — Counter tăng nhanh có phải high cardinality?

Một Counter duy nhất tăng từ 0 lên 10 triệu trong 1 phút, labels không đổi. Có 10 triệu series không?

**Đáp án:** **không**. Nó vẫn là một series được cập nhật nhiều lần; cardinality là số **labelsets distinct**, không phải giá trị Counter hoặc số requests.

### Bài 3 — Tính bậc độ lớn

100 instances × 30 routes × 5 status codes × 4 methods. Upper bound số series cho một Counter family?

**Đáp án:** `100×30×5×4=60.000 series` nếu mọi combinations tồn tại; thực tế có thể thấp hơn.

### Bài 4 — Thêm user ID

Nếu thêm label `user_id` có 10.000 distinct values vào mọi combination của bài 3, upper bound tăng thành bao nhiêu?

**Đáp án:** `60.000×10.000=600.000.000 series`. Đó là upper bound toán học, không nên coi là mục tiêu triển khai.

### Bài 5 — Phân biệt churn và ổn định

Hai server đều có 300.000 head series. A `created_rate≈0/s`, B `created_rate≈500/s` và `removed_rate≈500/s`. Server nào có churn?

**Đáp án:** **B**; head total có thể plateau vì create và remove gần cân bằng. A có series bền vững, vẫn cần capacity nhưng không có bằng chứng churn cao.

### Bài 6 — Metric Head series

Metric nào biểu diễn số series hiện đang thuộc TSDB Head?

**Đáp án:** `prometheus_tsdb_head_series`. Không đồng nghĩa số series trong **scrape gần nhất** hay toàn bộ blocks lịch sử.

### Bài 7 — Tốc độ tạo series

Viết PromQL để đo series tạo ra mỗi phút trên một Prometheus.

**Đáp án:**

```promql
60 * rate(prometheus_tsdb_head_series_created_total[5m])
```

Counter này là ở **cấp TSDB**, không trực tiếp mang job label của application tạo series.

### Bài 8 — Chênh lệch create và remove

`created_rate=80/s` và `removed_rate=50/s`. Có thể suy head series tăng chính xác 30/s trong mọi thời điểm không?

**Đáp án:** **không chính xác tuyệt đối**. Khoảng `30/s` là net series event rate ước lượng trên cùng range; Head gauge có lifecycle/truncation/scrape timing khác, nên đo trực tiếp head_series để xác minh.

### Bài 9 — Top target churn

Metric nào ước tính số series mới tại mỗi lần scrape theo target? Có nên `rate` metric đó không?

**Đáp án:** `scrape_series_added`, một **gauge per scrape**. Không `rate` như Counter; dùng `avg_over_time`/`topk` để tìm sources thường xuyên phát new series.

### Bài 10 — Tại sao scrape samples nhiều chưa chắc churn cao?

Một exporter phát đều 100.000 series cố định mỗi scrape, `scrape_series_added` gần 0 sau startup. Diễn giải?

**Đáp án:** Có **sample volume và standing cardinality lớn**, nhưng không có bằng chứng ongoing churn; tối ưu capacity/scrape interval nếu cần, không gán lỗi dynamic IDs chỉ từ sample count.

### Bài 11 — Chẩn đoán với TSDB status

Trong `/api/v1/status/tsdb`, trường nào chỉ top metric names theo series count? Trường nào chỉ số distinct values theo label name?

**Đáp án:** `seriesCountByMetricName` và `labelValueCountByLabelName`. Dùng thêm `headStats.numSeries`, `seriesCountByLabelValuePair` để hiểu phân phối.

### Bài 12 — `memoryInBytesByLabelName` có bằng RSS không?

TSDB status trả `memoryInBytesByLabelName: 1000000` cho một label name. Có thể suy RSS tăng đúng 1 MB do label đó không?

**Đáp án:** **không**. Giá trị này gắn với tổng độ dài label values theo thuật toán API; không bao gồm mọi Go structs, postings, chunks, mmap/page cache và overhead. Không cộng như bộ nhớ resident.

### Bài 13 — Target relabel chặn nhãn nằm trong exporter?

`relabel_configs` chỉ xử lý `__meta_kubernetes_pod_label_*`. Exporter tự phát `metric{request_id="LAB-A"}`. Rule đó có chắc xóa `request_id` không?

**Đáp án:** **không**. Target relabel xử lý target labels trước scrape, không tự xóa exporter payload labels. Cần sửa producer hoặc `metric_relabel_configs` sau scrape/trước TSDB.

### Bài 14 — Metric relabel có ngăn local ingestion?

`metric_relabel_configs` drop toàn family `demo_request_by_id_total`. Series mới của family đó có được tạo trong Head không?

**Đáp án:** **không** nếu config áp dụng đúng và không còn ingestion path khác. Raw exporter vẫn gửi payload và series cũ đã lưu có thể còn đến khi Head/retention cleanup.

### Bài 15 — Remote write filter

Chỉ thêm `write_relabel_configs` drop family unsafe. Bộ nhớ TSDB Head local có giảm vì không ingest unsafe family nữa không?

**Đáp án:** **không**. Local ingestion đã xảy ra trước remote-write relabeling; chỉ bản sao gửi remote được lọc.

### Bài 16 — Labeldrop collision

Hai samples `counter{request_id="a"} 1` và `counter{request_id="b"} 1`. Sau `labeldrop request_id`, có thể tuyên bố Counter tổng bằng 2 không?

**Đáp án:** **không**. Cả hai có cùng metric name + labelset, gây duplicate/collision; labeldrop không aggregate. Dùng Counter tổng hợp từ nguồn hoặc drop unsafe family.

### Bài 17 — `sample_limit` fail hay cắt?

Exporter phát 102 samples sau metric relabel, `sample_limit: 50`. Prometheus ingest 50 samples đầu hay xử lý thế nào?

**Đáp án:** **toàn bộ scrape bị coi thất bại** theo tài liệu cấu hình, không phải giữ 50 đầu. `up` có thể bằng 0. Cần giới hạn có cảnh báo và bảo đảm metrics critical không mất.

### Bài 18 — Lab unique series rate

Exporter tạo 100 request-ID labelsets mới mỗi 10s. Tốc độ new series kỳ vọng ở RAW, khi ít bị miss bởi scrapes?

**Đáp án:** `100/10=10 series/s` ≈`600 series/min`. Đây là tốc độ **unique labelsets** của unsafe family, không phải total samples/s.

### Bài 19 — Sample count trên RAW và PROTECTED

Exporter phát 100 unsafe ID series, một Counter aggregate và một Gauge mỗi scrape. PROTECTED drop unsafe family. Samples post-metric-relabeling dự kiến?

**Đáp án:** RAW ≈`102`, PROTECTED ≈`2`, với 100 unsafe series và hai stable metrics, chưa tính tự-generated scrape metrics. `scrape_samples_scraped` ở cả hai vẫn khoảng 102.

### Bài 20 — Nếu chỉ xem RSS trong lab 2 phút?

RAW Head series tăng thêm gần 1.200 nhưng RSS khác PROTECTED rất ít. Có nghĩa series không tốn RAM?

**Đáp án:** **không**. Series overhead có thể nhỏ tương đối với base RSS/heap/mmap/cache và noise trong một lab ngắn; Head series/created rate là bằng chứng cardinality trực tiếp hơn. Benchmark footprint cần nhiều trạng thái/timepoints và cùng version/workload.

### Bài 21 — Dừng exporter có phải sửa lỗi?

Khi `docker compose stop demo-exporter`, created rate dần về 0. Có thể kết luận triển khai đã sửa churn?

**Đáp án:** **không**. Exporter down khiến không có dữ liệu mới; `up=0` và các SLI có thể thiếu. Cần exporter **vẫn chạy, Counter/Gauge an toàn còn hoạt động** nhưng không tạo dynamic ID series.

### Bài 22 — Vì sao Head chưa giảm ngay?

Đã drop unsafe family tại metric relabel 2 phút trước, new series không tạo nữa; `prometheus_tsdb_head_series` vẫn cao. Có phải filter không chạy?

**Đáp án:** **chưa đủ cơ sở**. Old Head series/chunks còn theo lifecycle; kiểm tra `scrape_series_added`, `rate(head_series_created_total)` và post-relabel sample count sau rollout. RSS/Head có thể giảm trễ.

### Bài 23 — Đổi retention có chữa churn?

Một đội giảm `--storage.tsdb.retention.time` từ 15d xuống 1d vì head series tăng mỗi scrape. Lợi ích?

**Đáp án:** Chủ yếu ảnh hưởng **retention của blocks lịch sử**, không chặn new series trong Head. Có thể làm mất dữ liệu vận hành trong khi churn vẫn tiếp diễn.

### Bài 24 — Query làm tăng RSS

Head series và created rate ổn định, nhưng RSS tăng mạnh mỗi lần Grafana load query khổng lồ. Có thể đổ lỗi ngay cho dynamic labels không?

**Đáp án:** **không**. Cần kiểm tra allocations/query concurrency, query log/pprof có quyền, `--query.max-samples`/timeout, selectors và vector matching, cùng cgroup metrics.

### Bài 25 — Remote write queue làm tăng memory

Receiver remote write down, local Head series ổn định nhưng sender memory tăng. Nhánh cần điều tra?

**Đáp án:** Remote-write queue/backlog/retries/WAL và data delivery capacity; không suy ingestion churn chỉ từ RAM. Verify metrics `prometheus_remote_storage_*` phù hợp version.

### Bài 26 — Kubernetes labelmap

`action: labelmap` với regex `__meta_kubernetes_pod_label_(.+)` có rủi ro gì?

**Đáp án:** Promote toàn bộ Pod labels thành time-series labels, gồm build SHA, deployment annotations hoặc IDs thay đổi. Nó có thể nhân cardinality của mọi series tại target. Thay bằng explicit allowlist metadata cần thiết và review source Kubernetes manifests.

### Bài 27 — Classic Histogram nhân chi phí

Một classic histogram có 10 finite bucket boundaries. Mỗi labelset tạo bao nhiêu series thường gặp? Nếu có 1.000 labelsets thì sao?

**Đáp án:** `10 + 1(+Inf) + 1(sum) + 1(count)=13 series/labelset`, tổng **13.000 series** chưa tính metadata phụ. Thêm raw request ID còn nguy hiểm hơn vì nhân lên theo từng observation.

### Bài 28 — Missing target bị ẩn trong dashboard

Target B biến mất khỏi discovery; `sum(up)` giảm từ 10 xuống 9. Có đủ để biết **cái nào** mất không?

**Đáp án:** Nếu target đã bị xóa khỏi discovery, không nhất thiết có `up=0` cho target đó; cần expected-target inventory và so labels/metadata theo deployment/SD. Bản thân `up` chỉ phản ánh targets hiện còn trong monitoring scope.

### Bài 29 — Tiêu chí kết luận filter thành công

Nêu ít nhất bốn dấu hiệu cần kiểm tra sau khi drop unsafe metric family.

**Đáp án:** `scrape_series_added` giảm, `head_series_created_total` rate giảm, unsafe family không còn ingest **series mới**, `scrape_samples_post_metric_relabeling` giảm đúng, `up=1` và traffic/error/latency SLIs an toàn vẫn hiện diện. Head/RSS có thể giảm theo độ trễ lifecycle.

### Bài 30 — Kế hoạch xử lý incident

Một Prometheus bắt đầu OOM sau rollout ứng dụng; `created_rate` tăng cao, TSDB status top family có `request_id`. Hãy nêu quy trình an toàn.

**Đáp án:** (1) Xác định instance, memory/cgroup limit và availability; (2) quan sát Head/RSS/created/removed metrics theo timeline; (3) TSDB status + `scrape_series_added` khoanh vùng offending family/target; (4) rà instrumentation/deploy diff và dynamic labels; (5) contain bằng source fix hoặc temporary metric_relabel drop family, tránh labeldrop collisions; (6) validate config/reload; (7) xác minh `up` và critical SLIs vẫn đúng; (8) theo dõi created-rate giảm rồi Head/RSS sau cleanup; (9) đánh giá remote copies/PII/capacity và rollback/incident obligations; (10) thêm label contracts/CI negative tests, alerts và postmortem.

## 39. Checklist production: chẩn đoán và ngăn bộ nhớ tăng do churn

### A. Cơ sở vận hành và nguồn số liệu

- [ ] Xác định đúng Prometheus instance/pod/shard, environment, cluster và version.
- [ ] Có baseline RSS, container memory limit, Go heap, TSDB Head series/chunks.
- [ ] Phân biệt process RSS, container cgroup memory, Go heap allocations và page cache/mmap.
- [ ] `prometheus_tsdb_head_series` đã được scrape và có dashboard theo thời gian.
- [ ] `prometheus_tsdb_head_series_created_total` và `removed_total` được giám sát bằng `rate`/`increase`.
- [ ] Không chỉ quan sát Head count hiện tại mà bỏ qua **creation/removal rate**.
- [ ] Có `scrape_series_added` theo job/instance để xác định scrape targets tạo series mới.
- [ ] `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` được so để hiểu sample filter.
- [ ] Có expected targets/replica inventory, không chỉ đếm những `up` series còn hiện diện.
- [ ] Có capacity baseline theo Prometheus version, TSDB schema, query workload và retention.

### B. Xác định nguồn gây cardinality hoặc churn

- [ ] Đã xem `GET /api/v1/status/tsdb` với `limit` phù hợp.
- [ ] Đã xem `headStats.numSeries`, `seriesCountByMetricName`, `labelValueCountByLabelName`.
- [ ] Hiểu `memoryInBytesByLabelName` **không** phải số bytes RSS của label.
- [ ] Có xác minh offending metric family và nhãn dynamic **ngay tại exporter**.
- [ ] Có review raw path/URL query, request_id, trace_id, session_id, user/account IDs.
- [ ] Có kiểm tra Pod UID/container ID/build SHA churn do Kubernetes deploy.
- [ ] Có kiểm tra `labelmap` rules và target-label promotion quá rộng.
- [ ] Có review OTel Collector resource attributes và `target_info` semantics.
- [ ] Có review classic histogram `bucket × labels` và native histogram schema.
- [ ] Có phân biệt tăng **standing cardinality** với tăng **series per second**.
- [ ] Có so timeline release, rollout, scraping config và traffic/query load.
- [ ] Không dump các label values chứa PII/secrets vào ticket/logs/debug reports.

### C. Containment và chính sách scrape

- [ ] Ưu tiên sửa instrumentation tạo aggregate labels hữu hạn ở nguồn.
- [ ] Route label dùng template định tuyến thay request URL thật.
- [ ] Error label là enum/category, không phải raw exception/user input.
- [ ] Build/deploy revision chỉ nằm trong metrics inventory có cardinality thấp nếu cần.
- [ ] `metric_relabel_configs` có thể drop full unsafe family trước ingest.
- [ ] Hiểu metric relabel **không giảm payload exporter trước HTTP scrape**.
- [ ] Không dùng `labeldrop` gây duplicate series/collision và không gọi đó là aggregation.
- [ ] Không coi `write_relabel_configs` là chữa local TSDB memory.
- [ ] Không dùng recording rules/Grafana transforms để “xóa” raw series đã ingest.
- [ ] `sample_limit`/`label_limit`/`body_size_limit` được hiệu chuẩn, không tùy tiện làm scrape fail.
- [ ] `target_limit`/`keep_dropped_targets` được xem xét riêng khi SD targets nhiều.
- [ ] Config được validate với đúng `promtool` version trước reload/rollout.
- [ ] `up`, critical SLI/SLO và alerts được verify sau filter.
- [ ] Có rollback và change ticket tương ứng.

### D. Memory, TSDB lifecycle và những nguyên nhân thay thế

- [ ] Sau chặn source, created rate và `scrape_series_added` giảm rõ trong thời gian quan sát.
- [ ] Head series không còn tăng không kiểm soát; hiểu cleanup có độ trễ.
- [ ] `removed_total` được hiểu là Head removal, **không** phải exporter ngay lập tức ngừng xuất.
- [ ] Không bắt buộc RSS giảm tức thời sau filter trong khi Go runtime/Head còn metadata.
- [ ] Có kiểm tra query pressure/`--query.max-samples`/concurrency khi Head series ổn định.
- [ ] Có kiểm tra remote-write queue/backlog khi WAN/backend fail.
- [ ] Có kiểm tra WAL replay/startup/compaction và process restarts khi memory spike.
- [ ] Không giảm TSDB retention hoặc xóa WAL/volumes làm cách chữa churn trực tiếp.
- [ ] Không coi process restart đã khắc phục khi offending exporter vẫn phát dynamic labels.
- [ ] Tăng RAM/sharding chỉ là capacity mitigation có đánh giá, không thay source fix.
- [ ] Có external monitor khi Prometheus tự giám sát bị OOM và không thể tự alert.

### E. Instrumentation contract và CI/CD

- [ ] Mỗi metric family có owner, label allowlist và cardinality budget.
- [ ] Metric schema tests xác minh số series không tăng tuyến tính theo số request IDs.
- [ ] Có fixtures fake GUIDs, fake URLs, fake email/query params, không dùng dữ liệu thật.
- [ ] CI scanner log label keys/counts và verdict, **redact offending values**.
- [ ] Có regression test khi nâng SDK/exporter/Collector và thay bucket layout.
- [ ] Có kiểm thử source restart, Pod rolling update, autoscaling và mixed versions.
- [ ] Có review OTel attribute transform theo đúng pipeline và context.
- [ ] Khi histogram resolution tăng, đã tính series budget và WAL/remote-write overhead.
- [ ] Migrate dashboards/recording/alerting rules sang aggregate family an toàn.
- [ ] Không double count old/new families trong thời gian migration.
- [ ] Các changes và before/after evidence được lưu theo quy trình access-controlled.

### F. Checklist lab RAW vs PROTECTED

- [ ] `docker compose config` và hai `promtool check config`, một `check rules` PASS.
- [ ] Python exporter chạy và `/metrics` có hai stable metrics + 100 fake ID series.
- [ ] RAW ở `127.0.0.1:9091` và PROTECTED ở `127.0.0.1:9090` tách TSDB volumes.
- [ ] Cả hai `up{job="demo-churn"}=1` sau startup.
- [ ] `demo_http_requests_total` vẫn có Counter rate gần 10/s trên PROTECTED.
- [ ] `demo_queue_depth` vẫn bằng 3 trên PROTECTED.
- [ ] RAW ghi nhận `demo_request_by_id_total`, PROTECTED không ingest family này.
- [ ] RAW có created rate xấp xỉ 10 series/s từ ID churn sau warm-up.
- [ ] PROTECTED created rate thấp sau warm-up và `scrape_series_added` giảm.
- [ ] RAW post-relabel samples≈102, PROTECTED≈2 nhưng both pre≈102.
- [ ] TSDB status top metric/label có `request_id` ở RAW; không có ở PROTECTED TSDB mới.
- [ ] `prometheus_tsdb_head_series` RAW tăng, PROTECTED gần ổn định hơn.
- [ ] Không đánh dấu memory “đã giảm” chỉ từ RSS sau vài phút, có xét heap/GC/Head.
- [ ] Dừng exporter được phân loại đúng là **source lost**, không gọi đó là remediation.
- [ ] Mọi ID đều có tiền tố `LAB-`, không có PII hoặc credentials thật.
- [ ] không mở port exporter ra ngoài Compose network và không chạy stress test gây OOM.
- [ ] Không dùng `docker compose down --volumes` trước khi xác minh project ownership và nhu cầu dữ liệu.

### G. Bằng chứng để đóng incident

- [ ] Có ảnh chụp số liệu trước/sau về Head series, created/removed rate, RSS/cgroup.
- [ ] Chỉ rõ offending metric family, label name và lý do nhãn tăng.
- [ ] Có timeline deployment/SD events và hành động containment.
- [ ] Có config/source fix đã được review và validation runtime sau rollout.
- [ ] Critical job targets, traffic/error/latency metrics và alert routing vẫn hoạt động.
- [ ] Các bản sao remote/backups hoặc PII/secrets được xử lý nếu có yếu tố security.
- [ ] Đã phân biệt lingering Head/index memory với ongoing new series generation.
- [ ] Có cardinality regression tests và budget alerts để phát hiện tái diễn.

## 40. Tài liệu tham khảo chính thức, dừng lab và tổng kết

### Tài liệu Prometheus

- **Prometheus data model — metric name + labels xác định series:** https://prometheus.io/docs/concepts/data_model/
- **Metric and label naming — tránh unbounded user IDs/email/labels:** https://prometheus.io/docs/practices/naming/
- **Instrumentation best practices — counter, gauge, histogram và tránh over-labeling:** https://prometheus.io/docs/practices/instrumentation/
- **Configuration — `metric_relabel_configs`, `sample_limit`, `label_limit`, `body_size_limit`, `target_limit` và `keep_dropped_targets`:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **HTTP API — `/api/v1/status/tsdb` và top cardinality stats:** https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats
- **HTTP API — `/api/v1/targets`, `/api/v1/series`, label values:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Storage — TSDB Head, WAL, block compaction và retention semantics:** https://prometheus.io/docs/prometheus/latest/storage/
- **Query functions — `rate`, `increase`, `resets`, `avg_over_time` và `topk`:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Query basics — series selector, lookback/staleness/range:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Histograms and summaries — bucket cost và quantile aggregation:** https://prometheus.io/docs/practices/histograms/
- **Remote write tuning — queues, WAL và sender memory:** https://prometheus.io/docs/practices/remote_write/
- **Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus security model — bảo vệ query/status/admin APIs:** https://prometheus.io/docs/operating/security/

### Sources về exporters, Go runtime và resource attributes

- **Prometheus Jobs and Instances — `up`, scrape sample gauges và `scrape_series_added`:** https://prometheus.io/docs/concepts/jobs_instances/
- **Prometheus Go runtime/process collectors:** https://github.com/prometheus/client_golang/tree/main/prometheus/collectors
- **OpenTelemetry Collector configuration:** https://opentelemetry.io/docs/collector/configuration/
- **Prometheus as OpenTelemetry backend — resource attrs và `target_info`:** https://prometheus.io/docs/guides/opentelemetry/
- **Kubernetes service discovery configuration:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config
- **Kubernetes ConfigMap và projected volumes:** https://kubernetes.io/docs/concepts/configuration/configmap/
- **Grafana Prometheus data source:** https://grafana.com/docs/grafana/latest/datasources/prometheus/

### Lưu ý về versions

Các metrics và chức năng có thể khác theo Prometheus/Go runtime/exporter version:

1. Dùng `prometheus_build_info` và `/api/v1/status/buildinfo` để xác định running version.
2. `prometheus_tsdb_head_series_created_total`/`removed_total` đã có trong nhiều releases, nhưng chi tiết Head metrics, native histogram metrics, GC metrics thay đổi theo version; kiểm tra `/metrics` thực.
3. `go_memstats_heap_alloc_bytes`/heap-inuse có thể khác hoặc được thay bằng runtime metrics ở một số Go versions; không assume mọi process cùng exposed set.
4. `scrape_series_added` là một **approximate gauge** theo target, không phải exact event counter.
5. `/api/v1/status/tsdb` có output giới hạn theo `limit` và không phải một API rẻ để scan liên tục mỗi vài giây ở TSDB lớn.
6. Các flags `query.max-samples`, remote-write queue settings, sample/body limits và native histogram hỗ trợ có thể khác; validate bằng đúng `promtool` version.
7. Đừng tự so Go heap của Prometheus 2.x với Prometheus 3.x rồi kết luận regression nếu SDK/runtime/TSDB format và memory limit cũng thay đổi.

### Kết thúc lab

Trong thư mục `prometheus-cardinality-triage-lab`:

```bash
docker compose down
```

Lệnh này dừng containers/network nhưng theo mặc định **giữ hai named volumes** `tsdb-raw` và `tsdb-safe`. Khi cần một thí nghiệm sạch, hãy tạo Compose project mới hoặc cleanup **chỉ những volumes thuộc chính lab đã xác minh ownership**. Tuyệt đối không áp dụng thao tác xóa volume/WAL/TSDB trên production/shared project. Không cần gây OOM hoặc xóa dữ liệu để học về cardinality.

### Bảng ghi nhớ cuối

| Câu hỏi | Câu trả lời cốt lõi |
| --- | --- |
| Head hiện có bao nhiêu series? | `prometheus_tsdb_head_series` |
| Tốc độ tạo series mới? | `rate(prometheus_tsdb_head_series_created_total[5m])` |
| Tốc độ Head xóa series? | `rate(prometheus_tsdb_head_series_removed_total[5m])` |
| Target nào tạo series mới? | `scrape_series_added`, kết hợp `avg_over_time`/`topk` |
| Metric family nào nhiều series nhất? | `/api/v1/status/tsdb` → `seriesCountByMetricName` |
| Label name nào có nhiều distinct values? | `labelValueCountByLabelName` |
| Metric relabel có giảm local TSDB ingestion? | **Có**, nếu drop family/samples trước ingest |
| Write relabel có giảm local Head RAM? | **Không**, chỉ lọc trước remote gửi |
| `labeldrop` có tự cộng Counters? | **Không**, có thể gây collision |
| `sample_limit` có nhận N mẫu đầu và bỏ phần còn lại? | **Không**, vượt limit có thể fail toàn scrape |
| Giảm TSDB retention có chữa dynamic request_id labels? | **Không** |
| Chặn churn có làm RSS giảm ngay? | **Không bảo đảm**, Head/GC/mmap có lifecycle riêng |
| Series count ổn nhưng RSS tăng? | Kiểm tra query allocations, queues, heap/page cache |
| Churn giảm vì exporter chết có phải đã sửa? | **Không**, phải giữ observability |
| Cách xử lý tốt nhất? | **Sửa instrumentation, giới hạn nhãn tại nguồn và xác minh runtime** |

### Kết luận

**Bộ nhớ tăng mạnh do nhiều chuỗi hoặc tập nhãn thay đổi liên tục** không đơn thuần là câu chuyện “thiếu RAM”. Prometheus lưu **danh tính mỗi time series** theo metric name và labels, nên một request ID, session, raw URL, Pod UID hoặc attribute biến thiên có thể tạo lượng lớn series mới ngay khi số lượng samples trên từng scrape không cao. Điều tra đúng đòi hỏi kết hợp **Head series, series created/removed rate, per-target `scrape_series_added`, TSDB top cardinality stats, RSS/heap/cgroup** và lịch sử thay đổi instrumentation/SD.

Phương pháp xử lý bền vững là **chặn nhãn không giới hạn tại nguồn**, dùng route templates/categories và Counter aggregate có ngữ nghĩa đúng; khi cần containment, **metric relabel drop cả family unsafe trước ingest** thay vì xóa bừa nhãn khiến time-series collision. `sample_limit` có thể làm cả scrape thất bại, `write_relabel_configs` không sửa local Head, recording rules và Grafana transforms không xóa raw series, còn giảm retention/restart/xóa WAL không ngăn churn quay lại. Lab RAW/PROTECTED giúp xác minh trực tiếp: với exporter tạo **100 labelsets mới mỗi 10 giây**, RAW phát sinh khoảng **600 series/phút**, còn PROTECTED có thể giữ KPI an toàn mà không ingest metric chứa `request_id` giả. Cuối cùng, hãy đánh giá **tốc độ tạo series đã giảm, targets/SLIs vẫn khỏe và bộ nhớ ổn định theo lifecycle**, rồi đưa label contracts và negative tests vào CI để sự cố không lặp lại trong mỗi lần deploy.
