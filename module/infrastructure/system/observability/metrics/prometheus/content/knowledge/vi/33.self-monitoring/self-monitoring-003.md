# Theo dõi Head series, tốc độ ghi mẫu và tài nguyên TSDB

## Mục tiêu bài học

Một Prometheus vốn ổn định ở khoảng 700.000 series trong Head đột ngột tăng lên 1,8 triệu; bộ nhớ RSS tăng, số mẫu ghi mỗi giây cũng tăng, WAL phình nhanh và các truy vấn Grafana chậm đi. Nhưng ở một hệ thống khác, Head series lại **không tăng đáng kể**, trong khi tốc độ append samples/s tăng gấp ba vì scrape interval được rút ngắn. Hệ thống thứ ba có số series và samples/s gần như không đổi nhưng ổ đĩa sắp hết vì retention, WAL/chunks_head và quá trình compaction.

Ba tình huống trên đòi hỏi **ba nhóm quan sát và cách xử lý khác nhau**. Không thể xem một đường `prometheus_tsdb_head_series` hay chỉ số `up` rồi kết luận sức khỏe TSDB.

Bài học thuộc chương **Giám sát nội bộ** của module **OBSERVABILITY_METRICS_PROMETHEUS**: vận hành Prometheus xuyên suốt vòng đời từ scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana cho đến hiệu năng và cardinality. Trọng tâm bài này là **tự giám sát Prometheus để xác định sớm áp lực ingest, số series trong Head, tốc độ churn và khả năng còn đủ RAM/CPU/disk để vận hành TSDB**.

Sau bài học, bạn có thể:

1. Mô tả đúng pipeline **target scrape → relabeling → TSDB Head → WAL/chunks_head → persistent blocks → retention/compaction**.
2. Giải thích Head series là gì và vì sao số này **không đồng nghĩa** active application series, số metric names, số target hay tất cả historical series.
3. Đọc các metric `prometheus_tsdb_head_series`, `prometheus_tsdb_head_chunks`, `prometheus_tsdb_head_series_created_total` và `prometheus_tsdb_head_series_removed_total` để thấy cardinality, churn, GC/compaction.
4. Tính tốc độ ingest `samples/s` bằng `rate(prometheus_tsdb_head_samples_appended_total[5m])`, xử lý label `type` trong Prometheus mới và hiểu giới hạn của phép đo.
5. Phân biệt lượng samples **exposed**, **scraped**, **sau metric relabeling**, **được append thành công**, **được remote write gửi** và **được query**.
6. Dùng `/api/v1/status/tsdb`, `promtool tsdb analyze` (trong môi trường được phép) và PromQL để xác định metric families, label names, label pairs gây cardinality.
7. Theo dõi Head chunks, WAL, blocks, compaction và chính sách retention mà không nhầm blocks-only size với toàn bộ disk footprint.
8. Phân tích RSS/Go heap, CPU cores, filesystem/PVC available bytes, disk I/O và query/rule contention cùng Head metrics.
9. Ước lượng dung lượng đĩa từ ingestion rate × retention × bytes/sample, biết giới hạn công thức và headroom cho WAL/compaction.
10. Thiết kế Grafana dashboard, recording rules và alerting rules **không báo động giả** khi Prometheus restart, target biến mất hoặc retention cleanup theo chu kỳ.
11. Thực hiện runbook khi Head series tăng bất thường, sample throughput đột biến, WAL replay kéo dài, compaction fail hoặc PVC gần đầy.
12. Hoàn thành lab, bảng kiểm production và các bài tập có lời giải.

> **Phạm vi, phiên bản và an toàn:** Metric names trong bài phản ánh Prometheus server TSDB thông dụng, có thể đổi/thêm nhãn hoặc vắng mặt tùy phiên bản, cấu hình và **Prometheus Agent mode**. Prometheus mới còn hỗ trợ cấu hình retention trong `storage.tsdb.retention` của file YAML; các CLI flags tương đương đã được đánh dấu deprecated trong tài liệu mới. Trước khi áp dụng, xem `prometheus --version`, `/metrics`, `/api/v1/status/flags`, `/api/v1/status/config` và tài liệu đúng phiên bản. Không xóa WAL/blocks, đổi retention hoặc bật admin APIs trên production chỉ để hoàn thành bài thực hành.

## 1. Tư duy ba chiều: series, samples/s và tài nguyên

### 1.1. Ba trục không thể thay thế nhau

| Trục | Câu hỏi | Chỉ số đầu tiên |
|---|---|---|
| **Head cardinality** | Có bao nhiêu series thuộc TSDB Head hiện tại? | `prometheus_tsdb_head_series` |
| **Ingestion throughput** | TSDB đang append bao nhiêu sample mỗi giây? | `sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))` |
| **Resource pressure** | RAM, CPU, disk, WAL/chunks và compaction có chịu nổi tải? | `process_resident_memory_bytes`, filesystem/PVC metrics, `prometheus_tsdb_storage_blocks_bytes` và failure metrics |

Head series lớn làm tăng chi phí metadata/index/chunks; samples/s lớn gây CPU, WAL/SSD I/O và dung lượng retention; retention/disk capacity có thể cạn dù hai trục trên không tăng.

### 1.2. Hai mô hình đối lập

**Mô hình A — tăng series, không tăng nhiều samples/s:**

```text
Scrape mỗi 60s:
  100.000 series → 500.000 series
  samples/s ≈ 1.667 → 8.333, nếu tất cả active.

Nhưng nếu nhiều series mới rất ngắn sống:
  Head series vẫn có thể tăng nhanh,
  trong khi samples/s không tăng tương xứng.
```

**Mô hình B — giữ series, tăng samples/s:**

```text
100.000 active series:
  scrape interval 30s → 10s
  samples/s ≈ 3.333 → 10.000.

Head series ≈ không đổi, nhưng WAL, CPU và tốc độ tạo dữ liệu tăng.
```

Hai phép tính đều **ước lượng lý tưởng** với cùng series xuất hiện ở mỗi scrape, không có scrape errors, metric relabeling, recording rules, stale markers hoặc nguồn ingest khác.

### 1.3. Sơ đồ các điểm đo

```mermaid
flowchart LR
  T["Applications / exporters"] --> S["Scrape HTTP"]
  S --> R["Target + metric relabeling"]
  R --> A["TSDB Appender"]
  A --> H["Head: series + chunks"]
  A --> W["WAL / WBL (nếu áp dụng)"]
  H --> C["Block compaction"]
  W --> C
  C --> B[("Persistent TSDB blocks")]
  B --> Q["PromQL / Grafana"]
  H --> Q
  A --> X["Remote write pipeline (nếu bật)"]
  M["Recording rules + OTLP/remote ingest"] --> A
```

Đây là sơ đồ khái niệm, không phải timeline đồng bộ đơn giản: TSDB ghi WAL để phục hồi, Head lưu data mới và có chunks được memory-map; compaction tạo blocks rồi cleanup theo điều kiện. Remote write dùng đường WAL/queue riêng và không đại diện cho mọi mẫu bị reject trước append.

### 1.4. “Một metric” không phải “một series”

```text
http_requests_total{job="api",instance="a",method="GET",status="200"}
http_requests_total{job="api",instance="a",method="GET",status="500"}
http_requests_total{job="api",instance="b",method="GET",status="200"}
```

Cùng **một metric name**, có **ba series** do bộ nhãn khác nhau. Histogram classic còn có `_bucket{le="..."}`, `_sum` và `_count`, tạo nhiều series mỗi dimension combination. Người học phải phân biệt:

- Số **metric names** (families).
- Số **label names/label values**.
- Số **unique series** (metric name + toàn bộ label set).
- Số **samples** trên mỗi series theo thời gian.
- Số **chunks** dùng để lưu samples.

### 1.5. Không được suy “Head series tăng” = “CPU luôn tăng tương ứng”

Chi phí thực còn phụ thuộc:

- Tần suất ghi và kiểu sample (float vs native histogram).
- Số bytes metadata/label set, index/postings và chunk encodings.
- Churn: tạo series mới rồi ngừng cập nhật.
- WAL compression, fsync và disk throughput.
- Head compaction, mmap và garbage collection.
- Query fan-out, regex matchers, recording/alerting rules.
- Go GC, allocator, cache và kernel page cache.

Nên xem **series + samples/s + churn + RAM + CPU + disk** cùng nhau trước khi đưa ra thay đổi.

## 2. TSDB Head, WAL và blocks: vì sao cùng một số series có nhiều chi phí?

### 2.1. Head là phần data đang được ghi

Prometheus local TSDB thường ghi samples mới vào **Head** trước khi chúng trở thành các persistent blocks. Head bao gồm metadata/index của series và dữ liệu chunks có thể ở memory hoặc được mmap trong `chunks_head`. WAL giúp khôi phục dữ liệu chưa được block persist sau restart/crash.

Điều này giải thích vì sao:

- Head series liên quan chặt tới RAM/metadata, nhưng **không** là số bytes RAM.
- `chunks_head` tốn **disk**, dù tên chứa “head”.
- WAL có thể phình theo tốc độ ingest trước khi checkpoint/truncate.
- Các TSDB blocks cũ vẫn nằm trên disk dù series không còn trong Head.

### 2.2. Một bố cục dữ liệu điển hình

```text
/prometheus/
├── wal/
│   ├── 000000123
│   ├── 000000124
│   └── checkpoint.00000012/
├── chunks_head/
│   ├── 000001
│   └── 000002
├── 01H.../                 # block ULID
│   ├── meta.json
│   ├── index
│   ├── chunks/
│   │   └── 000001
│   └── tombstones
└── 01J.../                 # block khác
```

Không phải mọi Prometheus phiên bản/mode luôn có chính xác các thư mục hoặc số files như trên. Có thể có `wbl` cho out-of-order block, snapshot/tmp và metadata khác. **Không tự xóa/đổi tên** nội dung TSDB khi tiến trình đang chạy.

### 2.3. Block và compaction không chạy theo từng sample

Theo tài liệu Prometheus Storage, dữ liệu mới thường được tạo thành **block khoảng hai giờ**; background compaction kết hợp blocks thành khoảng dài hơn. Khi compact, **block cũ và block mới có thể cùng tồn tại** trong lúc chuyển đổi, khiến dung lượng disk sử dụng tạm tăng.

Retention không phải thao tác xóa từng sample ngay khi hết thời gian:

- Với time retention, **block phải đủ cũ** mới bị xóa.
- Với size retention, Prometheus loại **oldest blocks** theo ngưỡng.
- WAL/chunks_head và compaction peak có thể vượt ngưỡng retention blocks-only.
- Cleanup là background operation, có độ trễ và những thời điểm chiếm chỗ cao.

### 2.4. WAL giữ vai trò gì?

Write-Ahead Log lưu record cần để phục hồi Head data khi crash/restart. Tài liệu Storage mô tả segment WAL khoảng **128 MiB theo mặc định**, tối thiểu vài segments được giữ và checkpoint/truncation theo vòng đời Head. WAL dùng nhiều disk hơn các compressed blocks trong nhiều trường hợp do format và retention window khác.

Các hệ quả:

- WAL phình **không đồng nghĩa** retention đã sai.
- WAL replay dài có thể làm Prometheus startup chậm sau outage.
- WAL corruption có thể gây mất một phần dữ liệu, cần điều tra và backup theo runbook.
- Không xóa `wal` để “giảm disk tức thì” khi Prometheus đang chạy: có nguy cơ data loss/corruption.

### 2.5. Các tài nguyên liên quan

| Thành phần | Tài nguyên chính | Giám sát |
|---|---|---|
| Head series metadata | RAM/Go heap, GC, CPU | Head series + RSS/heap |
| Head chunks | Memory-map + disk `chunks_head` | `prometheus_tsdb_head_chunks`, `prometheus_tsdb_head_chunks_storage_size_bytes` |
| WAL/checkpoint | Disk space, write/fsync I/O, restart replay | Disk/PVC usage, WAL errors/replay duration |
| Compressed blocks | Disk, index IO | `prometheus_tsdb_storage_blocks_bytes`, loaded blocks |
| Compaction | CPU, disk temp space, read/write IO | `prometheus_tsdb_compactions_failed_total`, duration |
| Query/recording | CPU, RAM/heap, temp buffers, disk reads | Query/rule self metrics |

### 2.6. Agent mode khác server TSDB

Prometheus **Agent mode** tối ưu scrape/remote-write và sử dụng storage/WAL behavior khác local queryable TSDB server. Một số metrics `prometheus_tsdb_head_*` hoặc TSDB block metrics có thể **không có**. Không cảnh báo “Head series missing” trên Agent nếu bản thiết kế đó không có Head truy vấn tương đương. Dùng Agent storage/remote-write/queue metrics tương ứng phiên bản, tách dashboard theo mode.

## 3. Thiết lập tự scrape Prometheus đúng và an toàn

### 3.1. Self-scrape local một instance

Một Prometheus server được phép scrape chính HTTP `/metrics` của nó:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets:
          - '127.0.0.1:9090'
        labels:
          component: prometheus
```

Đây là cấu hình **minh họa chạy cùng network namespace với Prometheus process**. Nếu Prometheus nằm trong Kubernetes, Docker hoặc một pod khác, `127.0.0.1:9090` có thể trỏ nhầm container/process; chọn target dựa trên mô hình thực. Mỗi Prometheus HA replica nên có target identity riêng, không dùng một Service load-balanced để “self-scrape” ngẫu nhiên cả cluster.

### 3.2. Vì sao self-scrape quan trọng?

Nếu không scrape chính Prometheus, ta không có nguồn thời gian cho `prometheus_tsdb_head_series`, `prometheus_tsdb_head_samples_appended_total` hoặc `prometheus_tsdb_compactions_failed_total` trong local TSDB/remote backend. Khi sự cố xảy ra, dashboard có thể trắng đúng lúc cần.

**Nhưng self-scrape không miễn nhiễm mọi sự cố**: khi chính Prometheus không chạy hoặc TSDB read-only/full, nó có thể không ingest được self metrics. Đối với production, phải có **external observer** hoặc Prometheus/HA replica khác giám sát `/ready`/`/healthy`, query freshness, volume và logs.

### 3.3. Tránh nhầm `up=1` với sức khỏe TSDB

```promql
up{job="prometheus-self"}
```

chứng minh lần scrape HTTP gần nhất của endpoint thành công; **không** bảo đảm:

- TSDB append còn nhận mọi samples từ jobs khác.
- Compaction không bị lỗi.
- Disk còn đủ không gian cho WAL.
- Query latency đạt mục tiêu.
- Remote write tiếp tục thành công.

Một Prometheus có thể trả `/metrics` 200 nhưng vẫn trải qua disk pressure, queue backlog hoặc ingest errors.

### 3.4. Không trộn self scrape của hai HA replicas

Ví dụ cặp HA:

```text
prometheus-a:9090 → metrics của tiến trình A
prometheus-b:9090 → metrics của tiến trình B
```

Nếu dùng `prometheus-metrics.service:9090` load balance tới A/B, một time series `prometheus_tsdb_head_series{instance="prometheus-metrics.service:9090"}` có thể luân phiên lấy số từ hai processes, gây số liệu nhảy giả. Nên scrape **đúng từng instance**, kèm nhãn `cluster`/`replica`/`pod` thích hợp và cùng một tập labels có chủ ý.

### 3.5. Bảo mật endpoint self metrics

`/metrics` của Prometheus có thể bộc lộ cấu hình, hostnames, queue/backends, tenant/labels và hoạt động nội bộ. Không mở `--web.listen-address=0.0.0.0:9090` ra Internet không auth chỉ để Grafana truy cập. Dùng NetworkPolicy/firewall, reverse proxy/TLS, auth và quyền query phù hợp. Không đưa token vào labels.

### 3.6. Kiểm tra self-scrape sau cấu hình

```bash
prometheus --version
promtool check config /etc/prometheus/prometheus.yml

# Chỉ chạy tại nơi có quyền HTTP đọc Prometheus.
curl -fsS 'http://127.0.0.1:9090/metrics'
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_head_series'
```

`promtool check config` chỉ kiểm tra cấu hình; nó không chứng minh TSDB Head metric đã được self-scrape thành một series có dữ liệu. Hãy kiểm tra Prometheus Targets, error text và metric sample thời điểm hiện tại.

### 3.7. Các nguồn quan sát bổ sung

| Nguồn | Quan sát thêm điều gì? |
|---|---|
| `/metrics` của Prometheus | TSDB, scrape, query, rule và runtime |
| `/api/v1/status/tsdb` | Cardinality/head series và label breakdown |
| `/api/v1/targets` | Per-target last scrape duration/errors/scrape URL |
| `/api/v1/status/config`/`flags` | Effective config, retention, feature flags |
| Node exporter | Filesystem free bytes, disk IO/latency, CPU |
| Kubernetes kubelet volume metrics | PVC available/used/capacity nếu được export |
| Container/kube-state-metrics | Memory limit/restarts/PVC inventory |
| Process/Go metrics | RSS/heap/CPU, GC pressure |
| Logs | WAL replay, compaction, out-of-order/corruption, disk failures |

Không để chỉ một self-scrape của một Prometheus làm **điểm quan sát duy nhất** cho sự cố khiến chính nó biến mất.

## 4. `prometheus_tsdb_head_series`: điều nó đo và điều nó không đo

### 4.1. Định nghĩa chính xác

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

Đây là **Gauge**: số series đang tồn tại trong **TSDB Head** của một Prometheus process tại thời điểm đo. Nó không phải Counter và không cần `rate`. Head có vòng đời riêng gắn với ingest/GC/compaction; một series mới được tạo khi lần đầu có label set mới trong Head và có thể tồn tại một thời gian dù exporter đã ngừng phát mẫu.

### 4.2. Đừng hiểu “Head series” thành “active tại giây hiện tại”

Ví dụ:

```text
10:00 exporter tạo series {pod="api-a",request_id="req-001"}
10:00 exporter không bao giờ tạo thêm sample cho series đó
10:01 query instant về application metric có thể không còn chọn được series này
10:20 series có thể vẫn còn trong TSDB Head đến khi GC/compaction
```

Vì vậy:

- Head series có thể **cao hơn** số series thực sự cập nhật trong một cửa sổ nhỏ.
- Việc một target `DOWN` không làm mọi series của nó biến mất khỏi Head ngay lập tức.
- `prometheus_tsdb_head_series` có thể giảm theo chu kỳ Head compaction/GC, không có nghĩa đã sửa high-cardinality nguyên nhân gốc.
- Dùng query time range và ingest/churn context trước khi kết luận.

### 4.3. Head series khác lịch sử retention

```text
TSDB Head:    series IDs thuộc data window đang nhận/được quản lý
TSDB blocks:  series lịch sử được lưu trong nhiều ULID blocks
```

Một series không còn trong Head có thể **vẫn có historical samples** trên disk trong thời hạn retention. Do đó đừng dùng `prometheus_tsdb_head_series` để suy “tổng số series đã được lưu trong 30 ngày” hay “số series không còn query được”.

### 4.4. Head series khác số targets

Một target Node Exporter có thể xuất hàng trăm đến hàng nghìn series; một target kube-state-metrics có thể xuất rất nhiều series tùy số tài nguyên và labels. Số targets chỉ là số HTTP scrape endpoints, **không đại diện trực tiếp cardinality**.

```promql
count(up{job=~".+"})
```

Lệnh này đếm số series `up` khớp, thường gần với số targets được discovered đang có mẫu, **không phải** số Head series. Nó cũng chịu staleness/lookback nếu một target biến mất.

### 4.5. Head series theo từng replica

```promql
prometheus_tsdb_head_series{job="prometheus-self",instance="prometheus-a:9090"}
```

Trong một cặp HA Prometheus, A/B có thể Head series khác nhau do scrape timing, target discovery và GC; không bắt buộc bằng nhau từng giây. Dù vậy nếu A có 1,2 triệu và B có 0,3 triệu trong nhiều giờ với cùng cấu hình/targets, đó là lý do phải điều tra drift.

Đừng tính:

```promql
sum(prometheus_tsdb_head_series)
```

rồi gọi đó là **unique series toàn hệ thống**, vì hai HA replicas có thể thu cùng logical data; tổng là **series slots giữa các Prometheus processes**, không phải global distinct series sau dedup.

### 4.6. Head series normal fluctuations

Thông thường Head series có thể tăng dần khi ghi thêm nhiều label sets, sau đó giảm theo compaction/GC. Nếu dashboard hiển thị “răng cưa” đều theo chu kỳ block, cần phân biệt với **tăng không kiểm soát**:

- **Răng cưa lặp lại, baseline ổn định:** có thể là Head lifecycle bình thường.
- **Baseline/trung vị tăng mỗi ngày:** có thể là target/series growth.
- **Bùng tăng nhanh kèm series_created/s và memory:** nghi labels cardinality/churn.
- **Series giảm mạnh trùng target discovery failure:** không xem là cải thiện vì có thể mất dữ liệu.

### 4.7. Query cơ bản

```promql
# Series trong Head hiện tại:
prometheus_tsdb_head_series

# Giá trị lớn nhất của mỗi replica trong 24 giờ:
max_over_time(prometheus_tsdb_head_series[24h])

# Trung bình trong 1 giờ để bớt nhiễu từ Head lifecycle:
avg_over_time(prometheus_tsdb_head_series[1h])

# Biến động tuyệt đối trong 1 giờ (đo trên các samples trong window):
max_over_time(prometheus_tsdb_head_series[1h])
-
min_over_time(prometheus_tsdb_head_series[1h])

# Tăng trưởng tương đối của Gauge so với 1h trước, cần xử lý zero:
prometheus_tsdb_head_series
/
clamp_min(prometheus_tsdb_head_series offset 1h, 1)
```

Lệnh cuối trả **ratio** dựa trên nhãn khớp từng replica, không tự là phần trăm; nhân 100 nếu muốn %. Nếu Prometheus đã restart và self metric label set đổi, vector matching có thể trả empty. Giá trị offset có thể không tồn tại khi instance mới.

### 4.8. Không dùng `rate` trực tiếp trên Head series

```promql
# KHÔNG nên dùng để đo series created/s:
rate(prometheus_tsdb_head_series[5m])
```

`rate` thiết kế cho Counter, có reset correction; Head series là Gauge có thể giảm hợp lệ khi GC. Muốn đo tốc độ **series creation** phải dùng Counter `prometheus_tsdb_head_series_created_total`.

### 4.9. Native histograms làm thay đổi cost model

Các Prometheus phiên bản mới có thể xuất:

```promql
prometheus_tsdb_head_native_histogram_series
prometheus_tsdb_head_native_histogram_buckets
```

Hai gauges bổ sung, nếu version hỗ trợ, giúp phân tích nguồn áp lực native histogram. Một native histogram sample có thể chứa nhiều bucket entries, nên **cùng số series** chưa chắc cùng số bytes/CPU với float series. Không dùng mỗi `Head series` để so hai workloads có metric types khác nhau.

### 4.10. Metric bị vắng thì làm gì?

Nếu `prometheus_tsdb_head_series` không có trên Prometheus dự kiến:

1. Kiểm tra server vs Agent mode.
2. Kiểm tra `/metrics` trực tiếp có metric không.
3. Kiểm tra self-scrape URL, target `up` và metric relabeling.
4. Kiểm tra Prometheus version và tên metric.
5. Kiểm tra datasource Grafana có trỏ đúng self-scraping server/tenant.

Không viết recording rule tạo Head series giả từ `count(up)` rồi xem là tương đương.

## 5. Tốc độ tạo/xóa series và vấn đề churn

### 5.1. Hai Counter thiết yếu

```promql
prometheus_tsdb_head_series_created_total
prometheus_tsdb_head_series_removed_total
```

- `created_total`: tổng lượt **series được tạo trong Head**.
- `removed_total`: tổng lượt **series được loại khỏi Head**.

Đây là **Counters từ lúc process chạy**, reset khi restart. Chúng khác `prometheus_tsdb_head_series` là gauge số series đang có.

### 5.2. Tốc độ tạo series mới mỗi giây

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

Nếu ra `250`, nghĩa là trong cửa sổ 5m có tốc độ tạo series Head mới trung bình khoảng **250 series/s** (với extrapolation và reset handling của PromQL). Đây là dấu hiệu cardinality churn, chưa cho biết source job nào gây ra.

### 5.3. Tốc độ loại series

```promql
rate(prometheus_tsdb_head_series_removed_total[15m])
```

`removed_total` có thể tăng thành đợt trong Head GC/compaction. Đừng diễn giải rằng mỗi series vừa bị ứng dụng xóa khi Counter này nhảy.

### 5.4. Tại sao `created-rate – removed-rate` không luôn khớp biến thiên Head?

Trong điều kiện lý tưởng, số series hiện tại chịu ảnh hưởng bởi tạo/trừ series. Nhưng khi xem PromQL:

- Counters reset lúc restart.
- `rate` có extrapolation theo window và scrape timing.
- GC removals có thể dồn vào cuối window.
- Series/chunks được tái tạo khi Head lifecycle diễn ra.
- Sample tại đầu/cuối query có thể ở khác mốc thực.

Do đó không nên yêu cầu:

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
-
rate(prometheus_tsdb_head_series_removed_total[5m])
```

phải bằng **exact derivative** của `prometheus_tsdb_head_series` trên dashboard. Dùng nó làm **triệu chứng/ước lượng net churn**, không làm đẳng thức xác minh từng sample.

### 5.5. Phát hiện series tạo nhanh rồi biến mất

Ví dụ ứng dụng gắn nhãn `request_id`:

```text
GET /api?request_id=a → new label set
GET /api?request_id=b → new label set
GET /api?request_id=c → new label set
...
```

Head series_created_total tăng nhanh, ngay cả khi requests/s không thay đổi đáng kể. Những series ngắn sống làm tốn metadata, WAL và chi phí GC. `prometheus_tsdb_head_series` có thể tăng theo bậc/chu kỳ trong khi cùng một `http_requests_total` metric family có rất nhiều label-value combinations.

### 5.6. Câu hỏi cardinality vs churn

| Triệu chứng | Khả năng ưu tiên |
|---|---|
| Head series cao ổn định; created-rate thấp | Cardinality nền lớn nhưng ít churn |
| Head series tăng dần; created-rate tăng | Mở rộng target/metric dimension hoặc churn |
| Head series răng cưa; created-rate cao, removed-rate cao theo đợt | Series ngắn sống, Head GC |
| Head series ổn; sample append-rate tăng | Tăng scrape frequency/samples per series |
| Head series tăng, sample append-rate giảm | Nhiều series stale/short-lived hoặc ingest slowdown |

### 5.7. Chỉ số churn tương đối

Ví dụ:

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
/
clamp_min(prometheus_tsdb_head_series, 1)
```

Đơn vị là **series được tạo mỗi giây trên mỗi Head series hiện có** (1/s). Đây là **chỉ số thực hành tự định nghĩa**, không phải tỷ lệ churn chuẩn do Prometheus công bố. Dùng để so xu hướng của **cùng instance** qua thời gian; không so trực tiếp giữa hệ thống có đặc tính GC/scrape khác nhau mà chưa chuẩn hóa.

### 5.8. Theo dõi churn dài hơn một chu kỳ Head

```promql
increase(prometheus_tsdb_head_series_created_total[6h])

increase(prometheus_tsdb_head_series_removed_total[6h])
```

Tạo/xóa series trong 6h dễ thấy hơn series burst 5m; nhưng Counter resets có thể khiến `increase` suy ra giá trị không exact, và queries không có đủ historical samples sẽ không đáng tin. Trong production, xem cả **5m, 1h, 24h**.

### 5.9. Vì sao high churn có thể xấu dù Head series trung bình thấp?

Định danh label set mới cần ghi series metadata/index/WAL; old series chưa biến mất ngay; nếu nhiều nhãn có giá trị dài/không bounded, memory overhead/GC và remote backend index churn vẫn lớn. Khi app trả về `request_id` ở mỗi scrape, tăng `retention.size` không giải quyết nguyên nhân.

### 5.10. Đi tìm nguồn series creation ở đâu?

Head-created Counter chỉ có góc nhìn **toàn TSDB instance**; nó không tự có `source_job` label vì một Head chứa nhiều sources. Muốn biết nguồn:

1. Xem điểm bắt đầu thay đổi và danh sách deployments/scrape jobs mới.
2. Dùng `/api/v1/status/tsdb` để xem top metric names/label pairs.
3. Xem `scrape_samples_post_metric_relabeling` theo job/instance.
4. Kiểm tra exporter/raw `/metrics`, labels, metric relabeling.
5. Với quyền phù hợp, chạy `promtool tsdb analyze` trên dữ liệu/snapshot hợp lệ.
6. Đối chiếu job mới, recording rules và các nguồn OTLP/remote-write ingest khác.

Không gán mọi series growth cho một exporter chỉ vì nó có nhiều targets; phải tìm **metric families, labels và timeline** cụ thể.

## 6. Tốc độ ghi samples vào TSDB: metric quan trọng nhất

### 6.1. Counter `prometheus_tsdb_head_samples_appended_total`

```promql
prometheus_tsdb_head_samples_appended_total
```

Metric này ghi **số sample appends vào Head**. Trong nhiều phiên bản mới, nó là **Counter vector có label `type`** để phân biệt float/histogram sample types. Do đó không được viết giả định chỉ có một time series duy nhất.

### 6.2. Tổng tốc độ ghi mẫu trên mỗi Prometheus

```promql
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

Nếu self metric được scrape với labels `job/instance/cluster/replica` đúng, `sum without(type)` giữ labels khác và cộng mọi sample types trên từng process. Khi cùng một Prometheus metric được scrape nhiều lần bởi các jobs khác nhau, phải chọn **đúng self-scrape source** trước:

```promql
sum without (type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
  )
)
```

Chú ý `sum without(type)` còn giữ bất kỳ labels nào khác ngoài `type`; **nếu label `replica` có ý nghĩa HA, không bỏ nó** khi muốn thấy tải từng process. Một hệ thống exporter/Prometheus phiên bản cũ có thể không có `type`; biểu thức vẫn hợp lệ và tùy label set thực.

### 6.3. Xem theo sample type

```promql
sum by (instance, type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
  )
)
```

Nếu metric có `type="float"` và `type="histogram"` hoặc các giá trị khác tùy phiên bản, biểu đồ cho thấy traffic loại sample nào tăng. **Một native histogram sample** có thể chứa nhiều buckets và nặng hơn float sample; tổng **samples/s** không tương đương tổng **bytes/s**.

### 6.4. Vì sao không dùng `rate(prometheus_tsdb_head_series[5m])`?

Series là **entity identity**, sample là **measurement record**. Một series có thể nhận 1 sample mỗi 60 giây hoặc 1 sample mỗi 1 giây. Vì vậy:

```text
100.000 series × 1 sample / 15s ≈ 6.667 samples/s
100.000 series × 1 sample / 60s ≈ 1.667 samples/s
```

Hai hệ thống có cùng Head series mà throughput khác bốn lần. Chỉ số append là Counter đo hành động ghi, không phải gauge series size.

### 6.5. Appended samples/s không tự là bytes/s

Nếu đo được `10.000 samples/s`:

- TSDB blocks compressed có thể trung bình ~1–2 B/sample trong những workload theo storage docs, nhưng đây **không phải** kích thước WAL hoặc toàn hệ thống.
- Histogram/native histogram và series metadata có cost khác.
- WAL segment, checkpoints, label index, m-mapped Head chunks và transient compaction yêu cầu thêm nhiều dung lượng.
- Ingest pressure còn phụ thuộc CPU serialization/compression và fsync.

Không nhân `samples/s × 1.5 B` rồi xem là **tổng lượng ghi I/O thực** lên ổ đĩa.

### 6.6. Rate vs irate

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])

irate(prometheus_tsdb_head_samples_appended_total[5m])
```

- `rate` dùng toàn cửa sổ, phù hợp dashboard và alerting ổn định.
- `irate` dùng hai samples cuối, nhạy với spikes và jitter, phù hợp khám phá chứ ít thích hợp cảnh báo nhiều phút.
- Đối với Counters từ process, cả hai cần **ít nhất hai samples** và xử lý counter resets.

### 6.7. Nhìn ingestion theo nhiều timescales

```promql
# Tốc độ trung bình 5 phút:
sum without(type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)

# Tốc độ trung bình 1 giờ:
sum without(type) (
  rate(prometheus_tsdb_head_samples_appended_total[1h])
)

# Tổng sample appends trong 24 giờ, xấp xỉ:
sum without(type) (
  increase(prometheus_tsdb_head_samples_appended_total[24h])
)
```

`increase` có extrapolation; tính tổng dài hạn có thể chịu restart/data gaps. Hãy nhìn tốc độ theo process và số lượng target/scrape interval để giải thích biến động.

### 6.8. Khi `samples_appended_total` reset

Prometheus restart làm Counter reset về 0. Nếu dashboard dùng:

```promql
delta(prometheus_tsdb_head_samples_appended_total[5m])
```

thay vì `rate`, nó có thể báo mức âm/lớn sai vì `delta` dành cho Gauge. Dùng `rate`/`increase` và xem dấu hiệu restart (`process_start_time_seconds`) khi có discontinuity.

### 6.9. Append rate có bao gồm recording rules không?

Recording rules tạo các series mới được append vào TSDB, nên có thể đóng góp vào `samples_appended_total`. Tương tự OTLP receiver hoặc remote-write receiver khi được bật có thể có thêm ingest. Do đó:

```text
TSDB append throughput
  ≠ chỉ có samples scrape từ exporters
  ≠ chỉ có remote_write samples gửi đi
  ≠ số kết quả mà PromQL query trả về
```

Để phân tích, cần nhận diện **mọi sources** đang viết vào TSDB của process.

### 6.10. “Append thành công” khác “ingestion attempts”

Khi receiver gặp duplicate timestamps, out-of-order hoặc quá cũ, một số samples có thể bị reject/drop, và Counters liên quan tăng. Vì vậy `samples_appended_total` phản ánh những samples được ghi theo logic metric hiện hành, **không đếm đầy đủ mọi attempts** từ exporter/receiver.

Hãy đối chiếu với:

```promql
rate(prometheus_tsdb_duplicate_samples_total[5m])
rate(prometheus_tsdb_out_of_order_samples_total[5m])
rate(prometheus_tsdb_too_old_samples_total[5m])
```

Các metrics này có thể có label `type` hoặc thay đổi availability theo version. Không giả định một lỗi ingest bị mất là vì target không scrape.

## 7. Từ `scrape_samples_*` đến tốc độ append thực: tìm nguồn tải

### 7.1. Mỗi lớp có một số mẫu khác nhau

```text
Exporter exposed samples
        │
        ▼
HTTP scrape + sample limits / timestamp validation
        │
        ├─ scrape_samples_scraped                 (Gauge/scrape)
        ▼
metric_relabel_configs
        │
        ├─ scrape_samples_post_metric_relabeling (Gauge/scrape)
        ▼
TSDB Appender
        │
        ├─ prometheus_tsdb_head_samples_appended_total (Counter)
        └─ rejected/dropped sample counters
```

Các metric `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` thường được Prometheus gắn cho từng target; chúng biểu diễn **số samples của lần scrape gần nhất** (Gauge), **không phải Counter tích lũy**. Ngược lại `prometheus_tsdb_head_samples_appended_total` là Counter toàn TSDB process.

### 7.2. Những query đúng và sai

```promql
# ĐÚNG: số samples ở lần scrape mới nhất của target cụ thể:
scrape_samples_scraped{job="node"}

# ĐÚNG: samples còn lại sau metric relabeling:
scrape_samples_post_metric_relabeling{job="node"}

# KHÔNG ĐÚNG nếu muốn đo samples/s:
rate(scrape_samples_scraped{job="node"}[5m])

# ĐÚNG: TSDB append samples/second:
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

`rate` phải dùng trên Counter, không dùng Gauge samples-per-scrape. Muốn **ước lượng** samples/s từ scrape gauges, cần biết interval, tỷ lệ scrape thành công, relabeling và số targets — không đơn giản lấy `rate` của gauge.

### 7.3. Ví dụ estimate từ scrape gauge

Giả sử có 200 targets `job="node"`, mỗi target xuất 1.500 samples sau relabeling mỗi 30 giây:

```text
200 × 1.500 / 30s = 10.000 samples/s
```

Một biểu thức **ước lượng với interval đồng nhất 30s**:

```promql
sum(
  scrape_samples_post_metric_relabeling{job="node"}
)
/ 30
```

Nó **không phải tốc độ thực tuyệt đối** khi targets timeout, per-target intervals khác nhau hoặc data cũ/stale. Nếu Prometheus có nhiều nguồn ingest khác, nó cũng **không thể** bằng `TSDB append/s`.

### 7.4. Target scrape lỗi ảnh hưởng ước lượng

Một target `up=0` có thể có `scrape_samples_scraped=0` ở lần scrape lỗi hoặc scrape metadata khác tùy version. Một target bị loại khỏi discovery có thể **biến mất hẳn**, làm số lượng targets giảm và sum gauges giảm theo.

Do đó:

```promql
sum by (job) (up)

count by (job) (up)
```

giúp thấy số targets đang UP và số series `up` còn tồn tại. Nhưng `count(up)` không tự biết số targets **lẽ ra phải có** nếu discovery bị lỗi. Kết hợp expected inventory/kube-state-metrics hoặc external blackbox.

### 7.5. Tác động của metric relabeling

Exporter phát 6.000 samples mỗi scrape; `metric_relabel_configs` drop 50% không dùng:

```text
scrape_samples_scraped                 ≈ 6.000
scrape_samples_post_metric_relabeling ≈ 3.000
TSDB sample append                    ≈ 3.000 mỗi scrape hợp lệ
```

Nhưng không kết luận ghi Head giảm 50% nếu:

- Recording rules tạo thêm samples.
- Source OTLP/remote receiver còn ghi.
- Self-scrape hoặc internal scrape metadata có contributions.
- Native histograms có sample semantics khác.
- Rejected/duplicate/out-of-order samples thay đổi.

### 7.6. Query tìm job có nhiều samples mỗi lần scrape

```promql
topk(
  10,
  sum by (job) (
    scrape_samples_post_metric_relabeling
  )
)
```

Kết quả là **số samples ở lần scrape gần nhất cộng trên targets trong mỗi job**, không phải total samples/s. Một job interval 15s và một job interval 60s có cùng số samples-per-scrape nhưng load dài hạn khác bốn lần.

### 7.7. Query tìm target “nặng”

```promql
topk(
  20,
  scrape_samples_post_metric_relabeling
)
```

Hãy xem `job`, `instance`, `namespace`, `pod` và `scrape_duration_seconds` của các targets đứng đầu. Một target trả nhiều samples chưa chắc high-cardinality có hại; ưu tiên so theo expected cardinality/volume và SLO tài nguyên.

### 7.8. Phân tích “samples/s tăng nhưng targets không tăng”

Đi qua một checklist:

1. `prometheus_tsdb_head_samples_appended_total` tăng theo `type` nào?
2. `count(up)` có đổi không? `sum(up)` có đổi không?
3. `scrape_samples_post_metric_relabeling` per target có tăng không?
4. Có giảm `scrape_interval` từ 30s xuống 10s?
5. Recording rules vừa được thêm/chạy thường xuyên hơn?
6. OTLP/remote-write receiver vừa bật hoặc workload mới gửi push?
7. Có remote write queue/backpressure nhưng local append vẫn bình thường?

Lỗi thường gặp là chỉ nhìn `Head series` và bỏ sót **frequency** thay đổi.

### 7.9. Native histogram và quy đổi số lượng samples

Một native histogram được lưu như một histogram sample có nội dung nhiều buckets, khác classic histogram gồm hàng chục/hàng trăm `_bucket` float series. Vì vậy:

- Samples/s sau chuyển sang native có thể **giảm**.
- Data bytes/CPU không nhất thiết giảm cùng tỷ lệ.
- Head native histogram bucket entries vẫn có chi phí.
- Phải phân tích `type`, Head native hist gauges và disk metrics.

Không xây capacity model chỉ dựa trên số events/histogram observations hoặc `_bucket` count.

### 7.10. Remote write không phải nguồn đo local append duy nhất

Remote write gửi samples ra backend; tùy architecture, Prometheus có thể đang bị queue backlog dù local TSDB append đều. Trong nhiều hệ thống, `prometheus_remote_storage_*` metrics đo các khía cạnh shards, pending/failed samples và gửi đi; tên/labels thay đổi theo version/config.

Điều cần nhớ:

```text
Local TSDB append/s = workload nhập local Head.
Remote write send/s = lưu lượng từ local WAL/queue tới remote.
Receiver ingest/s    = lưu lượng receiver đã nhận/lưu thành công.
```

Ba số khác nhau khi có retries, backpressure, drop, HA dedup hoặc backend rejection. Không coi một dashboard remote-write thành self-monitoring TSDB hoàn chỉnh.

## 8. Phân tích cardinality bằng `/api/v1/status/tsdb`

### 8.1. Tại sao cần TSDB status API?

Head series Counter chỉ nói **bao nhiêu**; API TSDB status giúp tìm **series thuộc metric nào, label nào có nhiều values, label pair nào chiếm nhiều series**.

Prometheus có endpoint:

```text
GET /api/v1/status/tsdb
```

Trên server được phép đọc:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20'
```

`limit` là số items tối đa mỗi nhóm thống kê (các version hỗ trợ), không phải giới hạn số series được scan. Không mở API này công khai khi labels có tenant/hostname hoặc thông tin nội bộ.

### 8.2. Kết cấu trả về

Ví dụ giản lược (giá trị giả định):

```json
{
  "status": "success",
  "data": {
    "headStats": {
      "numSeries": 1200000,
      "chunkCount": 2400000,
      "minTime": 1796000000000,
      "maxTime": 1796007200000
    },
    "seriesCountByMetricName": [
      {"name": "http_requests_total", "value": 420000},
      {"name": "container_cpu_usage_seconds_total", "value": 110000}
    ],
    "labelValueCountByLabelName": [
      {"name": "request_id", "value": 350000},
      {"name": "pod", "value": 1500}
    ],
    "memoryInBytesByLabelName": [
      {"name": "request_id", "value": 12000000}
    ],
    "seriesCountByLabelValuePair": [
      {"name": "job=api", "value": 490000}
    ]
  }
}
```

Đây là **schema minh họa**; numbers không phải output thực. `minTime`/`maxTime` là **milliseconds Unix epoch** trong API TSDB headStats. Data fields được xác minh trong docs, nhưng version khác có thể bổ sung hoặc thay fields.

### 8.3. `headStats.numSeries` và self metric

`headStats.numSeries` cùng ý niệm với `prometheus_tsdb_head_series`: số series trong Head. Hai phép đo có thể khác nhẹ vì được lấy ở **hai thời điểm khác nhau**, không phải do Prometheus tự ghi sai.

Nếu lệch lớn:

- API gọi vào Prometheus replica A còn PromQL query dùng replica B?
- Query datasource có dedup/sum across replicas?
- Có series churn mạnh giữa hai thời điểm?
- API có bị proxy/tenant mapping sang server khác?

### 8.4. Top metric names

`seriesCountByMetricName` cho biết metric names có nhiều series trong Head. Nếu `http_requests_total` chiếm 420.000 series, cần phân tích dimensions:

```text
job × instance × method × status × route × customer_id × ...
```

Một metric name xuất nhiều series không tự là lỗi; vấn đề là expected bounded dimensions hay cardinality nổ bởi labels không giới hạn.

### 8.5. Nhiều label values chưa tự là nhiều series

`labelValueCountByLabelName` thống kê **distinct label values** theo tên label. Ví dụ `pod` có 1.500 values nhưng không phải mọi combinations được hiện thực; số series thực có thể lớn hơn/nhỏ hơn phép nhân tất cả cardinalities.

Một label `request_id` có 350.000 values là **tín hiệu đỏ** khi metrics được scrape lặp lại. Nhưng label `instance` của hệ thống có 10.000 targets có thể là đặc điểm hạ tầng, không nên xóa mù quáng.

### 8.6. `memoryInBytesByLabelName` không phải heap attribution

API này tính xấp xỉ bytes của giá trị label theo định nghĩa endpoint, **không tương đương tổng Go heap bytes chiếm bởi label đó**. Nó không bao gồm mọi allocations/index/chunks/GC structures. Đừng cộng các cột này rồi xem bằng `process_resident_memory_bytes`.

### 8.7. Top label-value pairs có thể chỉ ra job

`seriesCountByLabelValuePair` giúp thấy các pairs phổ biến:

```text
job=kube-state-metrics → 350.000 series
job=api                → 490.000 series
namespace=prod         → 700.000 series
```

Khi một pair xuất nhiều series, **nó không chứng minh** rằng pair đó là nguyên nhân cao cardinality — nó có thể là nhãn grouping của nhiều metric families. Phải nhìn sâu top metric names và dimensions của những metrics đó.

### 8.8. Điều tra có thứ tự

1. Chụp `headStats.numSeries` và thời gian quan sát.
2. Xem `seriesCountByMetricName` top N.
3. Xem `labelValueCountByLabelName` và `seriesCountByLabelValuePair`.
4. Tìm metric family tăng theo thời gian bằng PromQL/recording rules có sẵn, hoặc so snapshots trước/sau rollout.
5. Kiểm tra một sample labels bằng `/api/v1/series` **giới hạn matcher/time range**.
6. Đối chiếu exporter instrumentation & metric relabeling.
7. Xác định nên loại/mẫu hóa dimension ở **nguồn**, hay drop thật sự không cần ở ingest.

Không query `{__name__=~".+"}` trên toàn TSDB nhiều ngày để “xem mọi series” khi server đang quá tải; một truy vấn không bounded có thể làm sự cố nặng hơn.

### 8.9. Một API khác: `/api/v1/status/tsdb/blocks`

Prometheus docs mới (từ v3.6.0) giới thiệu endpoint **experimental**:

```text
GET /api/v1/status/tsdb/blocks
```

Trả các loaded blocks với ULID, min/max timestamps, số series/samples/chunks và compaction metadata. Nó hữu ích khi điều tra blocks/retention nhưng **không có ở mọi version** và schema có thể thay đổi; kiểm tra tài liệu version, đừng dựa vào nó làm API ổn định cho automation chưa kiểm thử.

### 8.10. Phạm vi truy cập API TSDB

Cardinality API có thể tiết lộ label values chứa tenant/hostname. Bảo vệ endpoint bằng network/auth/tenant boundaries, giới hạn log/dump API trong incident. Không copy toàn bộ label sets vào ticket bên ngoài nếu có thông tin nhạy cảm.

## 9. `promtool tsdb analyze`: truy dấu high-cardinality từ dữ liệu

### 9.1. Công cụ làm gì?

`promtool tsdb analyze` phân tích dữ liệu TSDB blocks và đưa ra thống kê series/label cardinality, ví dụ top metric names/labels/churn theo những tùy chọn version. Đây là công cụ **điều tra**, không phải exporter thời gian thực.

Một cú pháp tham khảo:

```bash
promtool tsdb analyze /path/to/prometheus/data
```

Chạy `promtool --help`/`promtool tsdb analyze --help` để đối chiếu flags và cú pháp của binary đang sử dụng.

### 9.2. Không thao tác bừa trên TSDB production

Ưu tiên chạy trên **snapshot/copy/read-only dataset** hợp lệ hoặc theo runbook có giới hạn resources, tránh tác động I/O khi Prometheus đang gặp pressure. Không di chuyển, xóa, chmod hay sửa blocks của server đang ghi chỉ để analyzer chạy.

### 9.3. Head và blocks nhìn khác nhau

`/api/v1/status/tsdb` tập trung statistics của **Head**. `promtool tsdb analyze` thường phân tích **persisted blocks** được chọn, nên:

- Một series mới phát 10 phút có thể xuất hiện trong Head nhưng chưa có ở block phân tích.
- Series cũ có thể có trong persisted block dù đã bị Head GC.
- Series churn đo trên các blocks khác thời gian có thể không trùng instant Head churn.

Đừng ép hai công cụ cho ra đúng cùng danh sách khi time scope khác nhau.

### 9.4. Lưu lại bằng chứng trước khi sửa

Ví dụ bảng incident:

| Thời điểm | Head series | Samples/s | Top metric family | Cardinality label | Deployed change |
|---|---:|---:|---|---|---|
| T-30m | 700.000 | 80.000 | api_http_requests_total | route=120 values | baseline |
| T+0 | 720.000 | 82.000 | api_http_requests_total | route=125 values | rollout new API |
| T+20m | 1.600.000 | 86.000 | api_http_requests_total | route=280.000 values | suspect raw URL label |

Nếu labels `route` biến thành full raw path như `/order/12345` thay vì route template `/order/{id}`, Head cardinality có thể bùng dù request throughput không đổi nhiều.

### 9.5. Ưu tiên sửa instrumentation và giới hạn labels

Các cách đúng tùy nghiệp vụ:

- Dùng **route template** thay raw URL paths.
- Tránh user/session/request IDs làm metric labels.
- Giảm uncontrolled attributes trong instrumentation.
- Chỉ giữ cần thiết ở `metric_relabel_configs` khi không sửa source ngay; review thiệt hại data quality.
- Với histogram classic, xem số label dimensions và bucket boundaries.
- Dùng native histograms nếu tương thích và giảm series/khả năng query tốt hơn — vẫn cần đo bucket/cost.

Không giải quyết high cardinality bằng xóa WAL hoặc tăng memory limit vô hạn.

## 10. Head chunks và memory-mapped chunks

### 10.1. `prometheus_tsdb_head_chunks`

```promql
prometheus_tsdb_head_chunks
```

Đây là Gauge số chunks trong Head tại thời điểm quan sát. Nó không bằng Head series: một series có thể có nhiều chunks, chunks cũ có thể được memory-map từ `chunks_head` và các loại sample có encoding khác nhau. Các chu kỳ creation/removal/compaction khiến số chunks biến động.

### 10.2. Dung lượng `chunks_head`

```promql
prometheus_tsdb_head_chunks_storage_size_bytes
```

Gauge này theo implementation Prometheus TSDB phản ánh **kích thước thư mục `chunks_head` trên disk**, không phải số bytes của Go heap. Ví dụ một server:

```text
Head series:               1.200.000
Head chunks:               3.100.000
chunks_head disk size:     5.6 GiB
process RSS:              12.4 GiB
```

Không suy `RSS - chunks_head disk size = Go heap`: mmap pages có thể được tính vào RSS, Go heap/index/cache và kernel page cache có mô hình tài nguyên riêng.

### 10.3. Tốc độ tạo/xóa chunks

```promql
rate(prometheus_tsdb_head_chunks_created_total[5m])
rate(prometheus_tsdb_head_chunks_removed_total[15m])
```

Những Counter này mô tả chunk lifecycle. Một đợt chunk removal có thể trùng Head GC/compaction, **không** chứng minh ứng dụng vừa giảm traffic. Cần so samples/s, Head series, resource pressure cùng lúc.

### 10.4. Khi Head series đứng yên nhưng chunks tăng

Với 100.000 series và scrape interval đổi từ 60s sang 10s:

- Số Head series có thể gần như giữ nguyên.
- Samples/s lý tưởng tăng 6 lần.
- Chunks được tạo nhiều hơn trong cùng thời gian.
- WAL/SSD I/O, blocks growth có thể tăng.

Đó là lý do **Head series không đại diện cho throughput**.

### 10.5. Trung bình thời gian Head GC

`prometheus_tsdb_head_gc_duration_seconds` thường là Summary ở những versions xuất metric này. Ví dụ tính average duration trong 1h nếu có events:

```promql
rate(prometheus_tsdb_head_gc_duration_seconds_sum[1h])
/
rate(prometheus_tsdb_head_gc_duration_seconds_count[1h])
```

Nếu không có GC observations, mẫu số có thể bằng 0 hoặc vắng; không hiển thị ratio như số đo khỏe thực. Nên yêu cầu `increase(prometheus_tsdb_head_gc_duration_seconds_count[1h]) > 0` khi diễn giải.

### 10.6. Native histograms có chi phí riêng

```promql
prometheus_tsdb_head_native_histogram_series
prometheus_tsdb_head_native_histogram_buckets
```

Trong các versions hỗ trợ, số native histogram series và bucket entries giúp hiểu sự tăng tải **ngay cả khi số Head series không tăng nhiều**. Một histogram sample chứa nhiều bucket entries có thể nặng hơn một float sample; không dùng samples/s đơn thuần làm bytes/s.

### 10.7. Tỷ lệ chunks trên series

```promql
prometheus_tsdb_head_chunks
/
clamp_min(prometheus_tsdb_head_series, 1)
```

Đây là tỷ lệ tự xây để so **cùng một Prometheus** theo baseline. Không dùng một ngưỡng cố định cho mọi cụm: thay đổi theo series lifetime, scrape interval, sample encoding và Head lifecycle.

### 10.8. Kiểm tra filesystem chỉ khi được phép

Trên bản copy/snapshot hoặc host lab:

```bash
du -sh /var/lib/prometheus/chunks_head
du -sh /var/lib/prometheus/wal
```

Không quét `du` liên tục trên TSDB production khi IO đang căng. Ưu tiên metrics quan sát và phép kiểm tra có giới hạn.

### 10.9. Mmap khác Go heap leak

Đối chiếu:

```promql
process_resident_memory_bytes
go_memstats_heap_alloc_bytes
prometheus_tsdb_head_series
prometheus_tsdb_head_chunks_storage_size_bytes
```

Metrics Go có thể thay đổi khi Go/Prometheus nâng cấp. Nếu thiếu `go_memstats_heap_alloc_bytes`, tìm các runtime metrics mới trên `/metrics`. Không gán mọi tăng RSS cho Head metadata leak.

## 11. WAL, checkpoints, replay và lỗi ghi mẫu

### 11.1. Vì sao WAL tăng khi ingestion tăng?

WAL chứa records phục hồi Head trong trường hợp crash. Khi samples/s tăng, WAL writes và checkpoints có thể tăng, thời gian replay startup có thể kéo dài. WAL không nhất thiết giảm ngay khi application ngừng phát một nhãn mới.

```text
Ingestion ↑
  → WAL writes/segments ↑
  → checkpoint/truncation work ↑
  → disk I/O và startup replay pressure ↑
```

Theo tài liệu Storage, WAL segments mặc định khoảng 128 MiB, tối thiểu một vài segments được giữ và có thêm checkpoints. Không suy WAL disk bytes bằng compressed TSDB blocks bytes.

### 11.2. WAL corruption

```promql
prometheus_tsdb_wal_corruptions_total
```

Counter này tăng cần điều tra nghiêm túc:

- Disk/filesystem, volume errors và pod/node restarts.
- WAL segment/checkpoint integrity, startup logs.
- Có backup/snapshot/HA replica/remote backend phục vụ recovery không?
- Khoảng thời gian dữ liệu có nguy cơ bị mất.

Không chạy lệnh xóa `wal` để “chữa” một alert; dữ liệu chưa compact có thể bị mất.

### 11.3. WAL truncation duration

`prometheus_tsdb_wal_truncate_duration_seconds` thường là Summary. Với `_sum` và `_count`, có thể tính trung bình trong cửa sổ khi có truncation:

```promql
rate(prometheus_tsdb_wal_truncate_duration_seconds_sum[1h])
/
rate(prometheus_tsdb_wal_truncate_duration_seconds_count[1h])
```

Nếu không có events trong 1h, kết quả có thể rỗng/vô nghĩa; không biến thành alarm kiểu “thiếu truncate là hỏng” khi chưa xem Head lifecycle.

### 11.4. Checkpoint và Head truncate failures

```promql
prometheus_tsdb_checkpoint_creations_failed_total
prometheus_tsdb_checkpoint_deletions_failed_total
prometheus_tsdb_head_truncations_failed_total
```

Đây là các Counters lỗi theo những TSDB versions có hỗ trợ. Nếu tăng, xem logs/permissions/filesystem available space và data integrity. Không coi `up=1` là đủ để bỏ qua failures.

### 11.5. Memory-mapped chunk corruption

```promql
prometheus_tsdb_mmap_chunk_corruptions_total
```

Khi có corruption, kiểm tra backing disk, kernel logs, snapshots và TSDB version; không sửa bằng thay scrape interval.

### 11.6. Startup data replay duration

```promql
prometheus_tsdb_data_replay_duration_seconds
```

Đây là Gauge về replay lúc startup ở implementation hiện hành, **không** phải thời lượng scrape hoặc query hiện tại. Nếu server lâu `ready` khi restart và replay duration tăng theo deployment:

- Xem WAL/checkpoint bytes.
- Xem IOPS/disk latency và filesystem saturation.
- Xem Head series/churn trước restart.
- Xem native histogram sample/bucket growth.
- Xem RAM/CPU trong giai đoạn replay.

### 11.7. Disk bytes đầy đủ phải đo ngoài Head

Không giả định tồn tại một self metric ổn định trên mọi versions đo **toàn bộ WAL + chunks_head + blocks + tmp**. Kết hợp:

```text
actual filesystem/PVC used & available
prometheus_tsdb_storage_blocks_bytes
prometheus_tsdb_head_chunks_storage_size_bytes
WAL/checkpoints từ filesystem/đo lường chuyên biệt nếu có
```

`storage_blocks_bytes + chunks_head_bytes` **không** bằng total disk used.

### 11.8. Self-monitoring có giới hạn trong outage

Khi Prometheus chưa startup xong và đang replay WAL, self-scrape có thể **không chạy**. Muốn đo downtime/replay cần một external observer (blackbox/HA Prometheus khác), logs, PVC/host metrics. “Không có self metric” lúc server tắt không đồng nghĩa “metric đã trở về 0”.

### 11.9. Quy trình recovery an toàn

1. Xác nhận ảnh hưởng ingest/query và HA data availability.
2. Giữ evidence: logs, WAL error counters, disk metrics, thời điểm last ready.
3. Xác nhận chính xác TSDB path và volume health.
4. Theo tài liệu Prometheus Storage, tạo backup/snapshot hợp lệ **trước mọi hành động destructive**.
5. Không xóa `wal` hay blocks trên TSDB process đang ghi; nếu khôi phục bắt buộc, thực hiện qua runbook được phê duyệt.
6. Ghi rõ **khoảng lịch sử bị mất** nếu phải bỏ WAL/block hỏng.

## 12. Persistent blocks, compaction và retention

### 12.1. `prometheus_tsdb_storage_blocks_bytes`

```promql
prometheus_tsdb_storage_blocks_bytes
```

Đây là Gauge số **bytes của persistent TSDB blocks** theo implementation hiện hành, không đo toàn bộ WAL, checkpoints, `chunks_head` và temp files. Vì vậy khi filesystem gần đầy nhưng `storage_blocks_bytes` thấp, không kết luận “Prometheus không dùng disk”.

### 12.2. Loaded blocks và symbol table

```promql
prometheus_tsdb_blocks_loaded
prometheus_tsdb_symbol_table_size_bytes
```

`blocks_loaded` là số block đang được TSDB load; `symbol_table_size_bytes` đo kích thước symbol table của loaded blocks theo implementation. Nó **không** là total Go heap và không bao gồm mọi series labels/Head overhead.

### 12.3. Compaction failures

```promql
prometheus_tsdb_compactions_failed_total
```

Là Counter về các compactions bị lỗi. Một query:

```promql
increase(prometheus_tsdb_compactions_failed_total[1h]) > 0
```

thích hợp làm tín hiệu điều tra, nhưng nếu process down và series vắng thì nó **không fire**; kết hợp external health và disk alert.

### 12.4. Compaction không có một nhịp “1 lần/giây”

Blocks ban đầu thường chứa khoảng 2h data; background compaction có thể tạo blocks dài hơn, đồng thời một thời gian giữ cả source/destination blocks trên disk. Vì vậy:

- Dung lượng `storage_blocks_bytes` có thể dao động.
- Disk used có thể tăng tạm trong khi compact.
- Nếu disk headroom thấp, compaction có thể thất bại dù retention đã cấu hình.
- Không chọn alarm với threshold rất sát dung lượng retention mà không có `for` và headroom.

### 12.5. Retention theo thời gian và kích thước

Trong các Prometheus releases mới, tài liệu Configuration hỗ trợ:

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 80GB
```

**Đối chiếu version** trước khi dùng YAML này. Cách cấu hình CLI trong các phiên bản trước:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.retention.time=15d \
  --storage.tsdb.retention.size=80GB
```

Tài liệu CLI mới đánh dấu hai flags retention là **deprecated**, vì các field trong `storage.tsdb.retention` có thể thay thế; khi cùng cấu hình, phải biết **ưu tiên thực tế** của binary. Nếu cùng có time và size retention, điều kiện đến trước thúc đẩy cleanup blocks cũ.

### 12.6. Size retention **không** đặt hạn mức cứng cho toàn disk

Theo Storage docs:

- Retention xóa **persisted blocks**, không bảo đảm xóa được WAL/chunks_head đang cần.
- Blocks cũ có thể cùng tồn tại với block mới trong compaction.
- WAL/checkpoint có thể chiếm chỗ lớn khi samples/s cao.
- Dung lượng disk dùng thực tế có thể **vượt retention.size** trong thời gian ngắn.

Không đặt retention size bằng **100% PVC**. Cần buffer cho compaction và Head/WAL.

### 12.7. Headroom 15–20% là điểm bắt đầu, không phải SLA

Storage docs khuyến nghị size retention tối đa khoảng **80–85% dung lượng ổ cấp phát**; giữ **15–20% buffer** cho compaction peaks. Với PVC 200GiB, 80% ≈160GiB, buffer ≈40GiB trước overhead khác. Workload có WAL/chunks_head đặc biệt lớn có thể cần buffer **cao hơn**.

### 12.8. Retention cleanup có độ trễ

Expired blocks được xóa theo nền, không từng sample tại mốc hết hạn. Cleanup có thể trì hoãn tới khoảng vài giờ, và block cần **hoàn toàn hết hạn** theo time retention. Đổi 30d →15d không bảo đảm disk used giảm 50% ngay lập tức.

### 12.9. Retention limit self metrics

Một số TSDB versions xuất:

```promql
prometheus_tsdb_retention_limit_bytes
prometheus_tsdb_retention_limit_seconds
prometheus_tsdb_retention_limit_percentage
```

`0` ở size/percentage có thể nghĩa là **limit đó disabled**, không phải “disk available=0”. Cần đọc effective config/flags; metrics availability phụ thuộc release.

### 12.10. Retention deletion counters

```promql
increase(prometheus_tsdb_time_retentions_total[24h])
increase(prometheus_tsdb_size_retentions_total[24h])
```

Các Counters phản ánh lần xóa blocks theo retention reason. Không có events trong 24h **chưa đủ** để kết luận retention không chạy: block có thể chưa đủ tuổi hoặc size chưa chạm ngưỡng.

### 12.11. API blocks (experimental)

Prometheus API docs từ v3.6.0 có `/api/v1/status/tsdb/blocks` với ULIDs, min/max time, numSeries/numSamples/numChunks và metadata compaction. Chỉ dùng khi server hỗ trợ, không tự viết automation phụ thuộc schema experimental không kiểm thử.

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
```

Không sửa trực tiếp `meta.json` hoặc dữ liệu blocks đang hoạt động.

### 12.12. Giảm retention không sửa Head cardinality

Đổi retention có thể giảm dung lượng **blocks cũ**, nhưng exporter tạo 1 triệu labels `request_id` trong 30 phút vẫn làm Head/WAL/GC chịu pressure. Phải sửa instrumentation, chặn high-cardinality labels và chọn dimension policy phù hợp; retention là **một** công cụ quản lý disk, không phải phép lọc cardinality thời gian thực.

## 13. CPU, RSS/Go heap và filesystem/PVC — bức tranh tài nguyên

### 13.1. Process RSS

```promql
process_resident_memory_bytes{job="prometheus-self"}
```

RSS là **resident memory của tiến trình** (gồm nhiều loại pages). Nó có thể tăng khi Head series/chunks/index/query buffers tăng nhưng **không đồng nghĩa Go heap**.

### 13.2. Go heap

```promql
go_memstats_heap_alloc_bytes{job="prometheus-self"}
```

Metric heap tùy runtime instrumentation/version. Xem `go_memory_classes_*` nếu dùng Go runtime metrics mới; đừng cộng RSS+heap như hai khoản độc lập, vì heap đã là một phần memory của process.

### 13.3. Memory utilization theo Kubernetes container

Trong Kubernetes, nếu có container metrics:

```promql
container_memory_working_set_bytes{
  namespace="monitoring",
  container="prometheus"
}
```

`working_set` là thống kê cgroup/container, không nhất thiết bằng process RSS hay Go heap. Nếu Pod có sidecars, tổng Pod memory có thể khác process metric. Cần biết cgroup v1/v2, exporter và limit thực tế.

### 13.4. CPU cores tiêu thụ bởi Prometheus process

```promql
rate(process_cpu_seconds_total{job="prometheus-self"}[5m])
```

Đơn vị là **CPU seconds per second**, gần với CPU cores đang dùng (ví dụ 1,7 nghĩa là ~1,7 logical CPU cores trung bình). Không gọi 1,7 là 170% toàn node khi node có nhiều cores; chỉ là ~170% **một core** theo convention.

### 13.5. CPU pressure không nhất thiết do ingestion

CPU có thể tăng do:

- Nhiều samples/s cần encode/append/WAL.
- Series creation/churn và Go GC.
- Recording/alerting rules chạy heavy PromQL.
- Grafana dashboards quét lượng series lớn.
- Compaction hoặc WAL replay.
- Native histogram bucket processing.
- Target discovery/scrape TLS/protocol overhead.

Do đó so CPU với append/s và Head series chưa đủ; thêm query/rule duration, disk IO và logs.

### 13.6. Disk available qua node exporter

Trên node/VM có node exporter:

```promql
node_filesystem_avail_bytes{
  instance="node-a:9100",
  mountpoint="/var/lib/prometheus"
}

node_filesystem_size_bytes{
  instance="node-a:9100",
  mountpoint="/var/lib/prometheus"
}
```

Labels là **ví dụ**; phải xác định **mountpoint thật chứa `storage.tsdb.path`**. Nếu TSDB nằm trong subdirectory của root filesystem, matcher `mountpoint="/var/lib/prometheus"` có thể rỗng vì mountpoint thực là `/` hoặc `/data`.

### 13.7. Tính available percentage

```promql
100 *
node_filesystem_avail_bytes{mountpoint="/data"}
/
node_filesystem_size_bytes{mountpoint="/data"}
```

Đơn vị là **% disk khả dụng**, không phải % used. `avail_bytes` mô tả không gian quy trình ứng dụng có thể dùng theo filesystem semantics; với reserved blocks, `free` và `available` khác nhau.

### 13.8. Kubernetes PVC

Nếu kubelet volume metrics được expose:

```promql
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}

kubelet_volume_stats_capacity_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
```

Labels/resource names chỉ là minh họa. Tùy CSI/kubelet exporter, metrics có thể vắng hoặc chậm; nếu không được scrape, dùng nguồn storage telemetry đáng tin khác. **Không** thay missing gauge thành 0 rồi báo hết disk.

### 13.9. Disk used vs retained blocks

Ví dụ:

```text
PVC used:                        90GiB
prometheus_tsdb_storage_blocks: 67GiB
chunks_head:                      6GiB
WAL/checkpoints/other files:    ~17GiB
```

Giá trị giả định; nếu dashboard chỉ hiện 67GiB thì đang bỏ sót 23GiB. Không dùng `storage_blocks_bytes` như tổng volume usage.

### 13.10. Disk throughput và latency

Trên node exporter:

```promql
rate(node_disk_written_bytes_total{instance="node-a:9100"}[5m])

rate(node_disk_read_bytes_total{instance="node-a:9100"}[5m])
```

Đây là **device-level throughput**, không riêng Prometheus nếu dùng chung disk. Dùng đúng device/mount mapping; với cloud/CSI volume, node exporter có thể không cho thấy storage latency thật, cần telemetry của storage provider.

### 13.11. Memory pressure và OOM

Nếu Head series tăng kèm RSS gần memory limit, Prometheus có nguy cơ OOMKilled. Nhưng nếu RSS tăng trong khi Head series/samples/s ổn định, hãy xem query/rule evaluation burst, mmap pages, Go GC, histogram representation và sidecars.

Không tăng memory limit là biện pháp duy nhất nếu nguồn là unbounded labels.

### 13.12. Missing metric là một trạng thái cần giám sát

Self metrics có thể vắng do Agent mode, Prometheus version, metric relabeling, hoặc self-scrape failure. Dashboard production nên có trạng thái “telemetry present” và đúng instance identity; áp `or vector(0)` rộng cho metric vắng có thể **che outage**.

## 14. Query engine, recording rules và áp lực cạnh tranh tài nguyên

### 14.1. Ingestion và query cùng sử dụng tiến trình

Prometheus server vừa append samples vừa chạy PromQL cho Grafana, evaluate recording/alerting rules và compact TSDB. Với một instance CPU/RAM/disk gần saturation, query chậm có thể làm ingest và compaction bị ảnh hưởng, dù lượng scrape không đổi.

Không kết luận mọi CPU spike do Head cardinality; cần tách **write path**, **read path** và **maintenance path**.

### 14.2. Nhìn query engine

Prometheus server thường xuất các metrics:

```promql
prometheus_engine_queries
prometheus_engine_query_duration_seconds
```

`prometheus_engine_queries` phản ánh số truy vấn đang chạy theo metric/version; `prometheus_engine_query_duration_seconds` có thể là Summary với label `slice` cho các giai đoạn query. Cần xem `/metrics` thực và **đọc tên labels** trước khi xây percentile hoặc average:

```promql
rate(prometheus_engine_query_duration_seconds_sum[5m])
/
rate(prometheus_engine_query_duration_seconds_count[5m])
```

Nếu có label `slice`, biểu thức trên trả **một kết quả cho mỗi slice** (theo matching label set), không tự là query tổng thể. Hãy chọn slice biểu thị total/eval phù hợp version hoặc dùng API/query log/tracing để kiểm tra query latency thực.

### 14.3. Recording rules tạo samples thật

Ví dụ:

```yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (rate(http_requests_total[5m]))
```

Mỗi evaluation tạo các datapoints recorded, append vào TSDB (khi biểu thức ra vector). Nếu bạn thêm rất nhiều recording rules xuất high-cardinality label sets hoặc giảm evaluation interval, sample append-rate có thể tăng **ngay cả khi scrape input ổn định**.

### 14.4. Rule evaluation duration

Các metrics tùy version thường gồm:

```promql
prometheus_rule_group_last_duration_seconds
prometheus_rule_group_interval_seconds
prometheus_rule_group_iterations_missed_total
```

So thời gian đánh giá group với interval:

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Khi ratio gần/vượt 1 trong nhiều lần và missed iterations tăng, rule group có thể không hoàn thành trước lần chạy tiếp. **Không** coi đây là bằng chứng disk retention thấp; kiểm tra query cost/series fan-out và CPU.

### 14.5. Metric alerting rule không giống recording rule

Alerting rule evaluate PromQL và giữ alert state/metadata, còn recording rule tạo series theo tên `record` để append vào TSDB. Hai loại cùng tốn query CPU nhưng **không đóng góp samples/s theo cùng cơ chế**. Vì vậy khi samples-appended tăng sau rule deploy, hãy kiểm tra **recording outputs** trước.

### 14.6. Tối ưu rules trước khi scale server

- Dùng label selectors cụ thể thay regex quét toàn Head.
- Không đặt `sum by(user_id)` trên labels unbounded nếu chỉ cần service-level view.
- Tính `rate` trước `sum` với Counters.
- Chọn recording rules cho expensive queries được lặp lại nhiều lần, nhưng đo cost ingest extra.
- Không đưa hàng nghìn rules với interval vài giây chỉ để giảm độ trễ panel.
- Kiểm tra query time range, step, resolution và `max_samples`/query concurrency limits.

### 14.7. Phân tích sự cố có symptoms khác nhau

| Triệu chứng | Khả năng |
|---|---|
| Samples/s ↑, rule changes cùng lúc | Recording outputs hoặc scrape config thay đổi |
| CPU ↑, samples/s ổn, query duration ↑ | Grafana/query fan-out |
| CPU ↑, compaction duration ↑, disk busy | Compaction/storage IO |
| RSS ↑, Head series ↑ | Cardinality/churn gây memory pressure |
| RSS ↑, Head series ổn, engine queries ↑ | Query buffers/parallel queries |
| Rule missed iterations ↑, Prometheus còn UP | Query/rule overload |

### 14.8. Rủi ro của dashboard tự giám sát

Một Grafana dashboard có 50 panels query `{__name__=~".+"}` hoặc `topk(10000, ...)` trên toàn Head có thể tự làm Prometheus chậm. Nên:

- Ưu tiên những **self metrics đã tổng hợp**.
- Dùng dashboard refresh hợp lý, không ép 1s khi scrape 15s.
- Dùng recording rules cho biểu thức expensive khi có lợi.
- Tránh API cardinality dump nặng liên tục trong Grafana.

### 14.9. Query performance gắn với series distribution

Head series tổng bằng 1 triệu nhưng phân bố khác:

```text
Case A: 1.000 metric names, mỗi tên ~1.000 series.
Case B: 1 metric name, ~1.000.000 series.
```

Một query chọn đúng metric name duy nhất có thể quét **toàn bộ 1 triệu series** ở case B; query trên metric nhỏ khác không. Để tối ưu phải biết selectors và postings/index characteristics, không chỉ tổng Head series.

### 14.10. Storage vs query bottleneck

Nếu `prometheus_tsdb_compactions_failed_total` tăng và disk available thấp, ưu tiên storage health; nếu compaction khỏe nhưng query duration tăng, xem query load. Hai sự cố có thể xảy ra đồng thời, nhưng runbook điều tra cần chứng cứ phân lớp.

## 15. Tính toán capacity: Head, samples/s, RAM và disk

### 15.1. Công thức samples/s lý tưởng

Với `N` active series đều được scrape mỗi `I` giây, samples/s lý tưởng:

\[
\text{ingestion samples/s} \approx \frac{N}{I}.
\]

Nếu có nhiều jobs với intervals khác nhau:

\[
\text{scrape samples/s} \approx \sum_j \frac{S_j}{I_j},
\]

trong đó `S_j` là số samples **sau metric relabeling** trung bình trên mỗi vòng scrape của job `j`. Đây là ước lượng, chưa tính missing scrapes, recording rules, OTLP/remote write receiver, stale markers và rejects.

### 15.2. Ví dụ một instance

```text
Head series:               1.200.000
Giả sử mỗi series active ở interval 15s
Expected scrape throughput 1.200.000 / 15 ≈ 80.000 samples/s
Observed append rate:      81.500 samples/s
```

Chênh lệch có thể do self-scrape, recording rules, actual targets/series không đồng nhất, OTLP ingest hoặc rejected samples. Đừng ép hai số bằng nhau rồi báo bug nếu chưa phân tích nguồn.

### 15.3. Công thức disk blocks theo tài liệu Prometheus

Prometheus Storage docs dùng ước lượng:

\[
\text{disk}_{blocks} \approx
\text{retention seconds}\times\text{samples/s}\times\text{bytes/sample}.
\]

Docs nêu mức **khoảng 1–2 bytes/sample** trung bình cho compressed storage trong một số workload. Đây chỉ là **ước lượng**, không bao gồm toàn bộ Head/WAL/chunks_head/index overhead/compaction peaks.

### 15.4. Ví dụ 80.000 samples/s trong 15 ngày

```text
80.000 samples/s × (15 × 86.400 s) × 1,5 bytes/sample
= 155.520.000.000 bytes
≈ 155,52 GB (decimal)
≈ 144,84 GiB (binary)
```

Đây là **ước lượng bytes của compressed sample data trong blocks**, không phải disk allocation cuối. Thực tế còn metadata/index/WAL/chunks_head/compaction reserve, native histogram sample size, filesystem overhead.

### 15.5. Nếu scrape interval giảm còn 5 giây

Giữ số active series là 1,2 triệu:

```text
At 15s: 1.200.000 / 15 = 80.000 samples/s
At 5s:  1.200.000 / 5 = 240.000 samples/s
```

Throughput lý tưởng **gấp ba**, disk block sample component gần gấp ba với cùng retention/compression. RAM metadata không nhất thiết gấp ba ngay; chunk/WAL/CPU có thể thay đổi đáng kể.

### 15.6. Nếu số series tăng gấp đôi

Giữ scrape interval 15s:

```text
Old N: 1,2M series → 80k samples/s
New N: 2,4M series → 160k samples/s
```

Nếu high-cardinality series là **short-lived chỉ nhận một sample**, mẫu tính đều đặn này có thể **sai đáng kể**; phải dùng `prometheus_tsdb_head_samples_appended_total` thực tế và series_created churn để tính.

### 15.7. Bytes per series memory không là hằng số

Không có công thức phổ quát:

```text
1 Head series = 1 KiB RAM cố định
```

Memory phụ thuộc độ dài labels, index/postings, chunks, native histograms, query caches, Go runtime, version, mmap và các biến khác. Với một production baseline, có thể **ước lượng thực nghiệm** bằng biến thiên RSS/Head series khi tải tương đương, nhưng không biến slope thành capacity guarantee cho mọi cluster.

### 15.8. Chọn memory headroom

Một ví dụ thiết kế:

```text
Current RSS p95:                12 GiB
Container memory limit:         20 GiB
Observed peak during compaction:17 GiB
Risk: chỉ còn ~3 GiB tại peak; cần canary đo thêm growth/queries.
```

Không lấy Current RSS 12GiB và kết luận “dư 8GiB” nếu compaction/query spikes lên 17GiB. Dùng historical p95/p99/peak (nhưng nhớ metric scrape resolution) và target growth plan.

### 15.9. Sizing tổng volume

Một bài capacity plan gồm:

```text
Projected compressed blocks sample bytes
+ index/metadata measured overhead
+ WAL/checkpoint peak
+ chunks_head peak
+ compaction temporary peak
+ filesystem/volume safety buffer
= required provisioned volume
```

Retention size ở mức 80–85% disk theo docs là một heuristic. Nếu WAL/chunks_head có thể vượt buffer khi ingest bursts, phải tăng disk hoặc giảm tải. Chỉ số quan trọng cho alert là **available bytes thật và thời gian đến khi hết dung lượng**, không chỉ blocks-size limit.

### 15.10. Ước lượng time-to-full thô

Nếu available disk là 40GiB, tốc độ tăng used bình quân **thực** 2GiB/ngày:

```text
time-to-full ≈ 40GiB / 2GiB/ngày = 20 ngày
```

Nhưng growth không tuyến tính vì block compaction/retention có bước nhảy. Dùng `predict_linear` trên available bytes với cửa sổ dài phù hợp chỉ như **early warning**, và yêu cầu sẵn historical data/volume stable; tránh tin vào dự báo vài giờ ngay sau một compaction.

### 15.11. Giảm load theo đúng nguyên nhân

| Nguyên nhân | Giải pháp chính |
|---|---|
| Unbounded label values | Sửa instrumentation/metric relabeling có kiểm soát |
| Quá nhiều stable series | Giảm dimensions cần thiết, phân shard targets, review exporters |
| Samples/s cao do interval quá ngắn | Tăng scrape interval phù hợp SLO, tối ưu metrics |
| Recording rules tốn nhiều samples | Giảm label dimensions/điều chỉnh evaluation interval |
| WAL/chunks_head áp lực | Giảm ingestion pressure, tăng IOPS/space, xem compaction health |
| Retention blocks quá dài | Điều chỉnh retention theo yêu cầu dữ liệu và headroom |
| Query chậm | Cụ thể hóa selectors, recording rules, tăng query resources/capacity |

### 15.12. Không chỉ mở rộng một Prometheus vô hạn

Khi một server tiến gần giới hạn, cân nhắc sharding targets, HA replicas, remote storage phù hợp hoặc thay đổi kiến trúc; tuy nhiên sharding thực sự phân targets, **không chỉ gắn label `shard`**. Mỗi shard có Head series/samples/s/TSDB riêng, nên phải monitor **per-shard**, không lấy tổng replicas làm single local TSDB capacity.

## 16. Dashboard Grafana cho sức khỏe TSDB và Head

### 16.1. Một dashboard cần phân lớp

Đề xuất dashboard với các nhóm panel:

| Nhóm | Panel | PromQL/source | Mục tiêu |
|---|---|---|---|
| Availability | Self target UP/last sample | `up{job="prometheus-self"}` | Không nhầm No Data với 0 |
| Head | Series trong Head | `prometheus_tsdb_head_series` | Cardinality hiện tại |
| Churn | Created/s, removed/s | `rate(...created_total[5m])`, `rate(...removed_total[5m])` | Phát hiện labels thay đổi liên tục |
| Ingestion | Appended samples/s theo `type` | `rate(...samples_appended_total[5m])` | Throughput |
| Scrape | Samples post relabeling/target | `scrape_samples_post_metric_relabeling` | Tìm job/target nặng |
| Head chunks | Chunk count, chunk storage bytes | `prometheus_tsdb_head_chunks`, `...chunks_storage_size_bytes` | Head data overhead |
| Storage | Blocks bytes, retention limits | `prometheus_tsdb_storage_blocks_bytes` | Block growth |
| Volume | PVC/node avail bytes, % | Kubelet/node exporter | Thời gian còn dung lượng |
| Process | RSS/heap/CPU | `process_*`, `go_*` | Resource saturation |
| Health | WAL/compaction failures | `increase(...failed_total[1h])` | TSDB integrity |
| Query/rule | Engine queries/rule duration | `prometheus_engine_*`, `prometheus_rule_group_*` | Read path contention |
| Annotations | Deploy/restarts/retention changes | Deployment events/process_start_time | Giải thích điểm gãy |

### 16.2. Chọn datasource và nhãn replica rõ

Với HA Prometheus:

```text
cluster=prod-eu,replica=a
cluster=prod-eu,replica=b
```

Self metrics của **hai tiến trình** phải được vẽ **hai đường**, không để global query HA dedup làm mất một series khi labels của process giống nhau. Nếu backend query có dedup theo `replica` và bạn đang quan sát **từng process**, chọn raw/replica-preserving datasource hoặc thiết kế labels đặc biệt cho process metrics phù hợp backend.

Không sum Head series của A/B rồi gọi “unique series prod-eu” vì chúng thu cùng targets.

### 16.3. Panel Head series

```promql
prometheus_tsdb_head_series{job="prometheus-self"}
```

Legend nên gồm `cluster`, `replica` hoặc `instance`; unit **series**, không bytes. Vẽ khoảng 24h–7d để thấy chu kỳ Head/GC và growth trend; xác định baseline trước khi đặt threshold.

### 16.4. Panel created/s và removed/s

```promql
rate(
  prometheus_tsdb_head_series_created_total{job="prometheus-self"}[5m]
)

rate(
  prometheus_tsdb_head_series_removed_total{job="prometheus-self"}[5m]
)
```

Unit **series/s**. Nếu removed có một spike lớn, xem Head compaction/GC và không báo “ứng dụng dừng phát 500k series” chỉ vì removed tăng.

### 16.5. Panel appended samples/s

```promql
sum without (type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
  )
)
```

Unit **samples/s**, không bytes/s. Thêm panel break down theo type nếu metric có type label:

```promql
sum by (instance, type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{job="prometheus-self"}[5m]
  )
)
```

### 16.6. Panel “Job nào đang trả nhiều samples?”

```promql
topk(
  15,
  sum by (job) (
    scrape_samples_post_metric_relabeling
  )
)
```

Caption dashboard phải viết **“samples per latest scrape (across targets)”**, không “samples/s”. Khi jobs có intervals khác nhau, đây chỉ là gợi ý nguồn lớn, không là bảng xếp hạng ingest bytes chính xác.

### 16.7. Panel RSS/heap/CPU

```promql
process_resident_memory_bytes{job="prometheus-self"}

go_memstats_heap_alloc_bytes{job="prometheus-self"}

rate(process_cpu_seconds_total{job="prometheus-self"}[5m])
```

Tách memory bytes và CPU cores sang **panels/axes khác nhau**; đừng vẽ Head series và RSS với một trục Y chung gây hiểu nhầm.

### 16.8. Panel storage bytes

```promql
prometheus_tsdb_storage_blocks_bytes

prometheus_tsdb_head_chunks_storage_size_bytes
```

Hai gauges chỉ đo **một phần disk usage**; panel volume/PVC thực vẫn bắt buộc. Đừng “cộng thành Total TSDB Bytes” và bỏ WAL.

### 16.9. Panel disk headroom

```promql
100 *
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
/
kubelet_volume_stats_capacity_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
```

Unit %. Chỉ dùng matcher đúng PVC; nếu volume metrics vắng thì panel nên hiển thị **No Data** và có cảnh báo telemetry missing, không ép thành 100%/0%.

### 16.10. Panel status overlays

Dashboard cần đánh dấu thời điểm:

- Prometheus/container restart.
- Thay retention policy hoặc resize PVC.
- Thêm/giảm scrape targets và thay interval.
- Deploy instrumentation mới/label changes.
- Thêm recording rules hoặc remote ingest.
- Compaction/Head GC và TSDB WAL replay.

Nếu không có timeline này, người xem sẽ dễ nhầm một spike theo deploy với leak kinh niên.

### 16.11. Chọn khoảng quan sát

| Thời gian | Câu hỏi tốt |
|---|---|
| 5–15 phút | Spikes ingest, CPU/IO, new series burst |
| 1–6 giờ | Head lifecycle, compaction/GC, WAL |
| 1–7 ngày | Drift/churn theo deploy, retention growth |
| 15–30 ngày | Sizing, capacity, retention policy |

Không khẳng định `rate(...[5m])` trên datasource scrape 5m có đủ hai samples để tính ổn định; chọn window tương ứng scrape interval, missing samples và query resolution.

### 16.12. Phân biệt scope panel

Grafana variables nên có:

```text
cluster
environment
prometheus instance/replica
shard
scrape job
namespace/pod (nếu hợp lý)
```

Không mặc định tất cả metrics có `cluster` label; external_labels có thể chỉ xuất ở remote backend. Kiểm tra actual labels và không dùng “All” cho metrics có giá trị lớn khiến dashboard query quét mọi tenants.

## 17. Recording rules và cảnh báo khi Head/TSDB quá tải

### 17.1. Vì sao cần recording rules?

Những phép `rate`/aggregation thường được dùng trên nhiều panels/alerts có thể được ghi trước theo interval kiểm soát. Nhưng recording rules cũng **tạo samples mới**, vì vậy hãy chọn một bộ ít nhưng hữu ích thay vì lưu mọi combination labels.

### 17.2. Recording rules minh họa

```yaml
groups:
  - name: prometheus-tsdb-self
    interval: 30s
    rules:
      - record: prometheus:head_series:count
        expr: |
          prometheus_tsdb_head_series{job="prometheus-self"}

      - record: prometheus:head_series_created:rate5m
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{
              job="prometheus-self"
            }[5m]
          )

      - record: prometheus:head_samples_appended:rate5m
        expr: |
          sum without (type) (
            rate(
              prometheus_tsdb_head_samples_appended_total{
                job="prometheus-self"
              }[5m]
            )
          )
```

Đây là config mẫu, cần bảo đảm rule labels/series names không trùng recording rules khác, và kiểm tra file với `promtool check rules` trước khi deploy. Một số field/labels metric thay đổi theo version, các expressions có thể trả empty. Đừng coi empty vector là success.

### 17.3. Cảnh báo Head cardinality vượt budget

```yaml
      - alert: PrometheusHeadSeriesHigh
        expr: |
          prometheus_tsdb_head_series{
            job="prometheus-self"
          } > 1500000
        for: 20m
        labels:
          severity: warning
        annotations:
          summary: 'Prometheus Head series vượt budget'
          description: 'Head series đang vượt 1.500.000 trong ít nhất 20 phút; kiểm tra cardinality, churn và RSS.'
```

**1.500.000 chỉ là số giả định của một lab/capacity budget**, không phải ngưỡng an toàn chung. Hệ thống 50.000 series có thể đã thiếu RAM; hệ thống nhiều triệu series vẫn chạy tốt khi đủ resources.

### 17.4. Cảnh báo Head tăng nhanh so baseline

```promql
prometheus_tsdb_head_series
/
clamp_min(prometheus_tsdb_head_series offset 1h, 1)
> 1.5
```

Expression đánh dấu hiện tại >150% so với một giờ trước (nếu labels khớp). Ưu điểm là bắt growth theo baseline; nhược điểm:

- Restart/GC có thể làm ratio thay đổi.
- Nếu self metric thiếu một giờ trước, series có thể không match và alert không fire.
- 50% tăng của 100 series ít nghiêm trọng hơn 50% tăng của 1 triệu series.
- HA replicas có thể khác timing.

Kết hợp **mức Head tuyệt đối** và created-rate. Dùng `for` để chống transient, baseline được hiệu chỉnh theo environment.

### 17.5. Cảnh báo series churn

```yaml
      - alert: PrometheusHeadSeriesChurnHigh
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total{
              job="prometheus-self"
            }[15m]
          ) > 300
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: 'Head tạo hơn 300 series/s kéo dài'
```

300 series/s chỉ minh họa; phải đặt threshold theo baseline của instance và phối hợp rollout schedule/GC. Churn cao nhưng Head không tăng nhiều vẫn là dấu hiệu TSDB/WAL/index pressure.

### 17.6. Cảnh báo sample append-rate

```yaml
      - alert: PrometheusHeadIngestRateHigh
        expr: |
          sum without (type) (
            rate(
              prometheus_tsdb_head_samples_appended_total{
                job="prometheus-self"
              }[5m]
            )
          ) > 120000
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: 'TSDB sample append-rate vượt năng lực dự kiến'
```

Đây là cảnh báo theo **capacity budget**; 120.000 samples/s không là universal limit. Cũng có thể cần cảnh báo **append-rate giảm bất thường** nếu discovery/ingestion failure làm mất dữ liệu, nhưng phải có expected workload/traffic model — không biến mọi đợt ít requests thành outage.

### 17.7. Cảnh báo compaction/WAL faults

```yaml
      - alert: PrometheusTSDBCompactionFailed
        expr: |
          increase(
            prometheus_tsdb_compactions_failed_total{
              job="prometheus-self"
            }[1h]
          ) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: 'TSDB compaction đã ghi nhận lỗi'

      - alert: PrometheusTSDBWALCorruption
        expr: |
          increase(
            prometheus_tsdb_wal_corruptions_total{
              job="prometheus-self"
            }[1h]
          ) > 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: 'Prometheus ghi nhận WAL corruption'
```

Điều quan trọng: nếu Prometheus **down** và tự scrape không còn dữ liệu, các expressions trên có thể **vắng**. Cần external health/PVC monitoring, không chỉ alert dựa trên TSDB đang lỗi.

### 17.8. Cảnh báo disk capacity từ node/PVC

```promql
100 *
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
/
kubelet_volume_stats_capacity_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data"
}
< 15
```

Một threshold 15% và `for: 15m` là ví dụ khởi đầu, phải hiệu chỉnh theo **WAL/chunks_head/compaction peaks** và khả năng mở rộng PVC. Nếu TSDB ở node filesystem thay vì PVC, dùng exporter tương ứng.

### 17.9. Dự báo time-to-full có kiểm soát

```promql
predict_linear(
  kubelet_volume_stats_available_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }[6h],
  24 * 3600
) < 0
```

Nó dự đoán available bytes âm trong 24 giờ từ dữ liệu 6h. Đây **chỉ là cảnh báo hỗ trợ**, vì retention/compaction khiến đường used có các bước nhảy. Không dựa một mình vào nó để auto-resize hoặc xóa data.

### 17.10. Cảnh báo mất self-telemetry

```promql
absent_over_time(
  prometheus_tsdb_head_series{
    job="prometheus-self"
  }[15m]
)
```

Biểu thức này phát hiện **không có bất kỳ self Head series khớp selector trong 15m**, **không** đảm bảo bắt thiếu một HA replica khi replica kia còn phát. Muốn per-replica detection cần expected inventory/blackbox hoặc external Prometheus với labels rõ.

### 17.11. Kiểm tra các rule trước khi deploy

```bash
promtool check rules /etc/prometheus/rules/tsdb-self.yml
```

`promtool check rules` kiểm tra cú pháp/biểu thức, không tự chứng minh metrics có thật hoặc threshold đã đúng budget. Dùng lab/alerts simulation và kiểm tra rule evaluation metrics sau rollout.

### 17.12. Không để self-alerts phá cluster bằng alert storm

Một label value mới trên mỗi series gây churn; nếu alert tạo một instance theo từng series, Alertmanager có thể bị bão. Với Head/TSDB capacity, thường cảnh báo **per Prometheus process/cluster/shard** và đưa link dashboard/runbook, không phân 1 alert cho từng metric name/label pair chưa được hạn chế.

## 18. Runbook xử lý sự cố theo triệu chứng

### 18.1. Quy trình phân lớp chung

```mermaid
flowchart TD
  A["Alert TSDB / dashboard bất thường"] --> B{"Self metrics còn mới?"}
  B -->|Không| C["Kiểm tra external health / ready / logs / disk / process"]
  B -->|Có| D{"Head series tăng?"}
  D -->|Có| E["Created/s + TSDB status API + labels/metrics"]
  D -->|Không| F{"Samples/s tăng?"}
  F -->|Có| G["Scrape interval / samples per target / recording / OTLP"]
  F -->|Không| H{"Storage / RSS / query vẫn áp lực?"}
  H -->|Disk| I["WAL, chunks_head, blocks, retention, compaction"]
  H -->|CPU/RAM| J["Heap/RSS/mmap, query/rules, compaction, GC"]
  E --> K["Chọn mitigation dựa trên source, không xóa WAL"]
  G --> K
  I --> K
  J --> K
```

Trước khi hành động: xác minh đúng **instance/shard/tenant**, giai đoạn xảy ra và data freshness. Cùng một Grafana datasource có thể hiển thị kết quả dedup của hai HA replicas; cần raw self-metrics để không nhầm tải từng tiến trình.

### 18.2. Sự cố A — Head series tăng 700k → 1,8M

**Dấu hiệu:**

```text
head_series ↑ nhanh
series_created_total/s ↑
RSS ↑
sample append/s có thể chỉ tăng nhẹ
```

**Điều tra:**

1. Xác định mốc tăng cùng deploy/target discovery/metrics change.
2. Xem `/api/v1/status/tsdb?limit=20` trên **đúng Prometheus process**.
3. Ghi top metric names, label value counts, top label pairs.
4. Tìm raw URL paths, request IDs, user/session IDs, Pod UIDs quá nhiều hoặc histogram buckets/labels tăng.
5. So samples-per-scrape theo target/job và `series_created_total`.
6. Chọn sửa instrumentation/metric relabeling có kiểm thử; theo dõi created/s giảm **trước** khi Head gauge giảm theo GC.

**Không làm:** xóa WAL/blocks, tăng `retention.size` hoặc cho rằng Head giảm là bằng chứng app đã sửa labels.

### 18.3. Sự cố B — Samples/s gấp ba, Head series đứng yên

**Dấu hiệu:**

```text
head_series ≈ ổn
head_samples_appended_total/s ↑3x
head_chunks_created_total/s ↑
WAL/disk IO ↑
```

**Điều tra:**

1. Có giảm scrape interval 30s→10s, thêm exporters hoặc chuyển Gauge sang native histogram không?
2. `scrape_samples_post_metric_relabeling` per target/job tăng?
3. Recording rules có tăng evaluation cadence/series output?
4. Có bật OTLP/remote-write receiver và nguồn push mới?
5. Có duplicate scrape jobs hoặc exporter multiplex metrics không?
6. Đo compaction pressure, CPU, WAL/volume growth.

Mitigation có thể là khôi phục interval, sửa duplicate scraping, giảm unused samples hoặc scale/shard, nhưng phải cân đối độ trễ alert/SLO.

### 18.4. Sự cố C — Head series thấp nhưng RSS tiếp tục tăng

**Dấu hiệu:**

```text
head_series ≈ ổn
RSS ↑
Go heap có thể ↑ hoặc ổn
query/rule duration có thể ↑
```

**Điều tra:**

- Go heap vs RSS; mmap chunks và file-backed pages.
- Prometheus query engine concurrency/expensive queries.
- Recording rule evaluation duration/missed iterations.
- Head chunks/native histogram buckets.
- Recent version upgrade, Go runtime behavior.
- Container memory limit, OOM events và application/sidecar boundaries.

**Không kết luận memory leak** chỉ từ RSS tăng trong vài phút; cần correlation và, nếu cần, profiling được phép với overhead kiểm soát.

### 18.5. Sự cố D — PVC gần đầy, `storage_blocks_bytes` còn thấp

**Điều tra:**

1. Kiểm tra filesystem/PVC **available bytes**, mountpoint thật.
2. Xem `chunks_head_storage_size_bytes`.
3. Đo WAL/checkpoints và temp directories qua nguồn được phép.
4. Xem compaction fail/IO errors và retention policy hiệu lực.
5. Xem samples/s gần đây, nhất là bursts.
6. Xác định nếu volume có files khác ngoài Prometheus.

**Không làm:** xóa `wal` đang mở, dùng `storage_blocks_bytes` như total used, hoặc đặt retention size bằng 100% PVC.

### 18.6. Sự cố E — `prometheus_tsdb_compactions_failed_total` tăng

Thứ tự:

1. Kiểm tra TSDB/server logs để biết lỗi cụ thể.
2. Kiểm tra disk available, write permissions, PVC/node IO errors.
3. Kiểm tra có version mismatch/corrupt blocks không.
4. Xem compaction memory/CPU pressure.
5. Xác định data integrity và khả năng hoạt động của HA replica.
6. Có backup/snapshot trước thao tác storage recovery; không tự xóa block directories.

### 18.7. Sự cố F — Startup kéo dài do WAL replay

```text
restart → /ready không thành công nhiều phút
prometheus_tsdb_data_replay_duration_seconds lần startup mới ↑
WAL/checkpoints size lớn
```

Kiểm tra logs/replay stage, disk IOPS, Head series/churn trước restart, corruption errors. Nếu Prometheus còn chưa phục vụ self metrics, dùng external observer. Tránh lặp restart nhiều lần khiến outage kéo dài và che nguyên nhân.

### 18.8. Sự cố G — Head series giảm đột ngột

Không mặc định tốt:

- Target discovery mất một namespace?
- Scrape auth/TLS lỗi hàng loạt?
- Prometheus restart rồi chưa nạp đủ data?
- Head GC/compaction theo chu kỳ?
- Ingestion receiver/remote write bị gián đoạn?

So `count(up)`, `sum(up)`, `scrape_samples_*`, append/s, Head-created/s, logs và external target inventory. Một lần Head GC giảm series **không** nghĩa metrics hoạt động bị mất.

### 18.9. Sự cố H — query Grafana chậm trong khi TSDB ingest bình thường

1. `process_cpu_seconds_total` có tăng không?
2. `prometheus_engine_queries` và query duration có tăng không?
3. Rule group durations/missed iterations?
4. Dashboard query có regex không bounded, resolution quá cao hoặc range quá dài?
5. Disk I/O/query blocks under pressure?
6. Native histogram selectors/query cardinality thay đổi?

Sửa query selectors và workload/caching/recording rules trước khi quy lỗi sang retention.

### 18.10. Sự cố I — ingest rejects

Nếu tăng các Counters:

```promql
prometheus_tsdb_duplicate_samples_total
prometheus_tsdb_out_of_order_samples_total
prometheus_tsdb_too_old_samples_total
```

thì:

- So source timestamps và one-writer identity.
- Xem có hai collectors/HA replicas ghi cùng label set.
- Xem batch/retry queue, time skew và remote backend protocol.
- Kiểm tra feature/config out-of-order acceptance window.
- Xác định rejected samples có tạo **lỗ dữ liệu** cần báo người dùng.

Không sửa bằng tăng `--storage.tsdb.retention.time`; retention không điều chỉnh trùng timestamp.

### 18.11. Sự cố J — retention size không giữ volume dưới ngưỡng

Đây có thể là **behavior đúng** của Prometheus: retention xóa blocks cũ, còn WAL/chunks_head và compaction peak tồn tại. Xem effective config/version, blocks stats, volume usage và headroom; tăng volume/giảm ingestion/điều chỉnh size retention theo policy, không ép cleanup bằng xóa thủ công file đang mở.

### 18.12. Một mẫu biên bản incident

```text
INCIDENT_ID: prometheus-tsdb-incident-001
START_TIME_UTC: ...
PROMETHEUS_INSTANCE: cluster/shard/replica/job/instance
MODE/VERSION: server/agent, release
SELF_METRICS_FRESHNESS: ...
HEAD_SERIES_BASELINE / PEAK: ...
SERIES_CREATED_RATE / REMOVED_RATE: ...
HEAD_SAMPLES_APPENDED_RATE_BY_TYPE: ...
TOP_METRIC_NAMES_AND_LABELS: ...
PROCESS_RSS / CPU / HEAP: ...
BLOCK_BYTES / CHUNKS_HEAD_BYTES: ...
PVC_AVAILABLE / WAL_SIZE / IO: ...
COMPACTION/WAL_ERRORS: ...
CHANGES_IN_SCRAPE/RULES/OTLP: ...
MITIGATION: ...
DATA_QUALITY_GAPS: ...
FOLLOW_UP: instrumentation/cardinality/size/HA
```

Một báo cáo “đã restart Prometheus, dashboard xanh trở lại” **không hoàn chỉnh** nếu không ghi data quality impact, khoảng thiếu samples và thay đổi nguyên nhân.

## 19. Lab có kiểm soát: từ Head series đến bảng capacity

> **An toàn:** Chỉ làm trên **lab riêng hoặc instance được quyền thao tác**. Không bật admin endpoints, xóa WAL/blocks, làm corrupt TSDB, mở cổng công khai, tự thay production retention hoặc tạo hàng triệu series để thử. Nếu không có Prometheus lab, dùng **bảng dữ liệu giả lập** và làm phần tính/PromQL phân tích trên giấy; ghi rõ KHÔNG KIỂM THỬ RUNTIME.

### 19.1. Mục tiêu

Chứng minh trên một instance:

1. `prometheus_tsdb_head_series` là Gauge đo Head cardinality.
2. `prometheus_tsdb_head_samples_appended_total` là Counter có thể có label `type`; `rate` cho samples/s.
3. `scrape_samples_scraped`/`scrape_samples_post_metric_relabeling` là số samples **mỗi scrape**, không phải Counters.
4. `series_created_total`/`series_removed_total` giúp nhận diện churn.
5. `/api/v1/status/tsdb` cho biết metric names/label names gây cardinality.
6. `storage_blocks_bytes` khác tổng filesystem usage; disk cần buffer cho WAL/Head/compaction.
7. Grafana/PromQL và cảnh báo phải phân biệt **No Data** với 0.

### 19.2. Sơ đồ lab

```mermaid
flowchart LR
  E["Exporter lab cố định labels"] --> P["Prometheus lab :9090"]
  P --> S["Self scrape /metrics"]
  S --> P
  P --> H["Head/WAL/chunks_head/blocks"]
  H --> API["/api/v1/status/tsdb"]
  H --> PR["PromQL API"]
  API --> R["Biên bản lab"]
  PR --> R
  N["Node/PVC telemetry (tùy chọn)"] --> R
```

Một exporter lab có thể là ứng dụng sẵn có với labels bounded. Không cần viết generator gây cardinality vô hạn.

### 19.3. Bước 0 — kiểm tra môi trường

```bash
prometheus --version
promtool --version

promtool check config /tmp/prometheus-self-lab.yml
```

Nếu không có binary Prometheus, dùng môi trường lab được tổ chức cho phép hoặc làm phép phân tích giả lập; **không yêu cầu cài đặt/khởi động phần mềm production để viết nội dung**.

### 19.4. Cấu hình Prometheus lab

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-self
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: bounded-exporter
    scrape_interval: 30s
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Điều kiện:

- Prometheus và exporter test cùng network namespace để `127.0.0.1` đúng.
- Exporter thật đang listen `:9100` và trả Prometheus exposition.
- Exporter không dùng raw user/request IDs hoặc labels unbounded.
- TSDB path của lab riêng, không đụng production.

### 19.5. Bước 1 — kiểm tra target health

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus-self"}'

curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="bounded-exporter"}'
```

Self target và exporter lab phải `up=1` nếu mạng/config đúng. Nếu không, chưa có nền để thử Head analysis. `up=1` vẫn không chứng minh disk healthy; đây là **bước kiểm tra transport**.

### 19.6. Bước 2 — chụp Head series

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_head_series'
```

Ghi giá trị, thời điểm, instance labels và version. Giữ lại ít nhất vài phút samples để nhìn Head gauge thay đổi.

### 19.7. Bước 3 — đo tốc độ append samples/s

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum without(type) (rate(prometheus_tsdb_head_samples_appended_total[5m]))'
```

Khi chưa có ít nhất hai self-scrapes hoặc server mới chạy ít phút, query có thể rỗng/tạm không ổn định; không báo ingestion rate=0 từ một empty vector. Chờ có samples hoặc dùng cửa sổ phù hợp.

### 19.8. Bước 4 — đo series creation và removal

```promql
rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_series_removed_total[15m])
```

Ghi cả Head series, không chỉ created/removed rates. Head removal có thể chưa xảy ra trong lab ngắn do GC lifecycle; điều đó **không** là lỗi.

### 19.9. Bước 5 — đối chiếu các scrape Gauges

```promql
scrape_samples_scraped{job="bounded-exporter"}

scrape_samples_post_metric_relabeling{job="bounded-exporter"}

scrape_duration_seconds{job="bounded-exporter"}
```

Tự trả lời: một target 500 samples mỗi 30s có expected contribution bao nhiêu? Khoảng `500/30≈16,7 samples/s` nếu mọi scrapes thành công; đó là estimate, không buộc bằng TSDB total append vì có self-scrape và sources khác.

### 19.10. Bước 6 — chụp cardinality API

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/status/tsdb?limit=10'
```

Ghi:

```text
headStats.numSeries
headStats.chunkCount
seriesCountByMetricName top 10
labelValueCountByLabelName top 10
memoryInBytesByLabelName top 10
seriesCountByLabelValuePair top 10
```

Kiểm tra `headStats.numSeries` gần `prometheus_tsdb_head_series` tại cùng thời điểm, cho phép khác nhỏ do ingest/GC đang diễn ra.

### 19.11. Bước 7 — thử label count tăng **nhỏ và bounded**

Nếu được quyền sửa **exporter lab**: tăng số values của một nhãn test từ 2 lên **10 values cố định** (không tạo UUID mỗi scrape). Ví dụ:

```text
demo_work_items{team="lab",zone="a"} 10
demo_work_items{team="lab",zone="b"} 20
...
demo_work_items{team="lab",zone="j"} 100
```

Kỳ vọng:

- Số distinct series của metric đó tăng từ 2 lên 10.
- `series_created_total` có thể tăng khi new label sets được ingest.
- `head_series` có thể tăng hơn 8 trong giai đoạn do series cũ/overheads khác; không cần chính xác tại giây đo.
- `samples/s` có thể tăng nhẹ theo interval, nhưng không cần tăng 1000 lần.

Khôi phục baseline nếu cần. Không mô phỏng 1 triệu request IDs để “chứng minh” cardinality.

### 19.12. Bước 8 — thử tăng frequency **không đổi labels**

Trong lab, chỉ thay scrape interval của `bounded-exporter` từ 30s xuống 15s, giữ labels ổn định; kiểm tra:

```text
Head series: xấp xỉ không đổi
Samples/s từ job: xấp xỉ gấp đôi (nếu exporters giữ số samples/scrape)
Head chunks/WAL disk: có thể tăng nhanh hơn theo thời gian
```

Sau thử nghiệm khôi phục 30s. Không đổi interval production chỉ để tạo biểu đồ.

### 19.13. Bước 9 — xem chunks và blocks

```promql
prometheus_tsdb_head_chunks

prometheus_tsdb_head_chunks_storage_size_bytes

prometheus_tsdb_storage_blocks_bytes
```

Nếu lab mới chạy chưa đủ block duration, `storage_blocks_bytes` có thể nhỏ/không nhiều; đó là đúng lifecycle. Không bắt chờ chính xác hai giờ làm điều kiện pass nếu test khác đã đủ; phần block growth có thể đánh dấu **NOT_YET_OBSERVABLE**.

### 19.14. Bước 10 — giả lập capacity trên giấy

Giả sử:

```text
Observed append: 20.000 samples/s
Retention:       7 ngày
Estimate:        1,5 bytes/sample compressed
```

Tính:

```text
20.000 × (7×86.400) × 1,5
= 18.144.000.000 bytes
≈ 16,9 GiB compressed sample component.
```

Nhận xét thêm: còn Head, WAL, index, compaction và volume buffer. Không khuyên cấp PVC đúng 16,9GiB theo công thức.

### 19.15. Bước 11 — kiểm tra process memory/CPU

```promql
process_resident_memory_bytes
go_memstats_heap_alloc_bytes
rate(process_cpu_seconds_total[5m])
```

Đối chiếu cùng timeline với Head series/chunks/sample rate; không gọi một thay đổi duy nhất trong vài phút là memory leak.

### 19.16. Bước 12 — nếu có node/PVC telemetry

```promql
node_filesystem_avail_bytes{mountpoint="/data"}

kubelet_volume_stats_available_bytes{namespace="monitoring"}
```

Chọn **nguồn thật có dữ liệu** và matcher đúng; nếu lab không có node exporter/kubelet metrics, ghi NOT_AVAILABLE. Không điền 0 giả.

### 19.17. Bước 13 — kiểm tra WAL/compaction failure counters

```promql
increase(prometheus_tsdb_wal_corruptions_total[1h])

increase(prometheus_tsdb_compactions_failed_total[1h])

increase(prometheus_tsdb_head_truncations_failed_total[1h])
```

Kỳ vọng trong lab bình thường là không có sự kiện lỗi (0 hoặc no event series theo version); **không chủ động tạo WAL corruption** để test. Nếu Counters có giá trị >0, điều tra với người quản trị.

### 19.18. Bước 14 — thử recording rule nhỏ

Nếu có quyền quản trị lab, thêm một recording rule đơn giản ghi `prometheus:head_series:count` từ self metric và kiểm tra:

- `promtool check rules` PASS.
- Series mới hiện trong query sau evaluation interval.
- Append-rate có thể tăng **rất ít** tương ứng một recorded series mỗi interval.

Không thêm hàng trăm rules trên production.

### 19.19. Bước 15 — tạo dashboard

Tối thiểu bảy panels:

1. Head series.
2. Created/removed series per second.
3. Appended samples per second (theo type nếu có).
4. RSS/Go heap/CPU.
5. `chunks_head` và blocks bytes.
6. Disk/PVC available percentage.
7. WAL/compaction failures và self-target health.

Chọn legend nhận diện **Prometheus instance**; tránh dùng “All replicas” nếu mục tiêu là đo tải của một TSDB cụ thể.

### 19.20. Bước 16 — ghi biên bản và rollback lab

| Phép đo | Baseline | Sau tăng 2→10 values | Sau interval 30→15s | Ghi chú |
|---|---:|---:|---:|---|
| Head series | (Đo) | (Đo) | (Đo) | Có độ trễ GC |
| Created series/s | | | | Counter |
| Removed series/s | | | | Có thể không đổi ngay |
| Samples appended/s | | | | Tăng theo frequency |
| Samples per scrape | | | | Không phải Counter |
| Head chunks bytes | | | | Disk |
| Blocks bytes | | | | Có thể chưa có block |
| RSS/CPU | | | | Correlation, không phải nhân quả |
| PVC available | | | | Nếu telemetry có |

Khôi phục exporter labels/interval và lưu so sánh, không tự xóa TSDB đang chạy. Khi lab không có khả năng chạy runtime, tính số liệu giả lập và đánh dấu **SIMULATED**, không gán PASS runtime.

### 19.21. Tiêu chí đạt lab

Người học phải nói đúng:

- Head series không bằng targets/historical total/series active đúng giây.
- Series created/s và removed/s không thay bằng `rate(head_series)`.
- Samples/s đo bằng Counter `head_samples_appended_total`, khác scrape Gauges.
- `status/tsdb` giúp tìm top metric names/labels, không đo process RSS.
- `storage_blocks_bytes` không tính toàn WAL/chunks_head.
- Retention không phải hard cap volume; phải có headroom.
- Alert phải quan sát riêng từng Prometheus process và thêm external monitor khi self metrics biến mất.

## 20. Hai mươi bài tập có lời giải

**Quy ước:** các metrics nêu trong bài là của Prometheus TSDB **server mode** và đã được self-scrape với nhãn instance rõ ràng, trừ khi đề bài nói khác. Các con số là giả định để luyện phân tích; không có dữ liệu production hoặc kết quả lệnh được thực thi trong bài này.

### 20.1. Bài 1 — Head series có phải số series đang “active” ngay lúc này?

`prometheus_tsdb_head_series=500000` tại 10:00. Một exporter mới dừng phát 100.000 series nhưng Head gauge chưa giảm. Có chắc exporter vẫn gửi không?

**Lời giải:** không. Series có thể còn trong **Head metadata** một thời gian sau lần ingest cuối, cho tới khi GC/compaction. Kiểm tra `up`/scrape samples, raw series timestamps và Head creation/removal trends. Head series cũng không phải số historical series nằm trong mọi blocks.

### 20.2. Bài 2 — một metric name có bao nhiêu series?

Metric `http_requests_total` có label combinations:

```text
instance = 5 values
method   = 3 values
status   = 4 values
route    = 10 values
```

Giả sử **mọi tổ hợp thực sự xuất hiện**, tính số series của metric này.

**Lời giải:** `5×3×4×10=600 series`. Nếu không phải mọi combination được hiện thực, số thực **nhỏ hơn** product. Một metric name không đồng nghĩa một series.

### 20.3. Bài 3 — thêm `request_id` làm gì?

Trước deploy có 600 series `http_requests_total`. App thêm `request_id` với 100.000 giá trị khác nhau trong 10 phút. Vì sao đây là rủi ro?

**Lời giải:** mỗi giá trị mới có thể tạo label set/series mới, làm `series_created_total`, Head metadata/WAL/index tăng mạnh; nhiều series chỉ nhận một sample. Bỏ `request_id` khỏi metric labels, dùng tracing/logs để lưu request-level identity. Tăng retention không xử lý nguyên nhân.

### 20.4. Bài 4 — nhận diện Gauge và Counter

Có:

```promql
prometheus_tsdb_head_series
prometheus_tsdb_head_series_created_total
prometheus_tsdb_head_samples_appended_total
```

Hãy chọn metric nên dùng `rate` để đo số series mới/s và samples/s.

**Lời giải:** dùng `rate(prometheus_tsdb_head_series_created_total[5m])` và `rate(prometheus_tsdb_head_samples_appended_total[5m])` (cộng `type` nếu muốn tổng). `head_series` là Gauge; `rate` trên đó không phải metric created/s và có reset correction không phù hợp.

### 20.5. Bài 5 — tính throughput từ series và interval

Giả sử có 120.000 active series, mỗi series tạo đúng một sample mỗi 15 giây, không có rejects. Tính samples/s lý tưởng.

**Lời giải:** `120.000 / 15 = 8.000 samples/s`. Đây là ước lượng từ lịch scrape, không phải giá trị đo thực. Nếu có recording rules/OTLP hoặc targets thay đổi, `head_samples_appended_total` có thể khác.

### 20.6. Bài 6 — giảm interval nhưng Head không đổi

Một job có 90.000 series, scrape interval đổi từ 30s xuống 10s, không đổi labels/samples per scrape. Samples/s dự kiến tăng bao nhiêu?

**Lời giải:**

```text
Trước: 90.000 / 30 = 3.000 samples/s
Sau:   90.000 / 10 = 9.000 samples/s
Tăng:  3 lần
```

Head series có thể ổn định, nhưng WAL/CPU/disk throughput tăng.

### 20.7. Bài 7 — có được gọi `rate(scrape_samples_scraped[5m])` là ingestion/s không?

Một dashboard dùng:

```promql
sum(rate(scrape_samples_scraped[5m]))
```

đặt tên “samples ingested per second”. Đúng không?

**Lời giải:** **không**. `scrape_samples_scraped` là Gauge samples của lần scrape gần nhất, không phải Counter tích lũy. Dùng `head_samples_appended_total` Counter đo append/s; nếu muốn estimate scrape input theo job, cần samples-per-scrape và interval thực, kèm health/relabeling context.

### 20.8. Bài 8 — sample `type` khác nhau

`prometheus_tsdb_head_samples_appended_total` có `type="float"` và `type="histogram"`. Làm sao tính tổng samples/s trên từng Prometheus process mà không gộp hai HA replicas?

**Lời giải:**

```promql
sum without (type) (
  rate(
    prometheus_tsdb_head_samples_appended_total{
      job="prometheus-self"
    }[5m]
  )
)
```

Biểu thức bỏ nhãn `type` nhưng **giữ** các labels `instance`/`replica` khác, miễn chúng tồn tại trên self metrics. Không dùng `sum(...)` không grouping rồi coi tổng HA là throughput của một TSDB.

### 20.9. Bài 9 — Head removed/s tăng đột biến

`prometheus_tsdb_head_series_removed_total` nhảy thêm 500.000 trong vài phút, Head series giảm. Có thể khẳng định target discovery đã mất 500.000 series không?

**Lời giải:** **không**. Head GC/compaction có thể loại series stale thành đợt. Cần so `count(up)`, expected target inventory, append/s, created/s và logs. Đợt removal không đồng nghĩa chính thời điểm đó ứng dụng ngừng phát.

### 20.10. Bài 10 — high churn nhưng Head trung bình ổn định

Head series khoảng 200.000 trong ngày, nhưng `rate(series_created_total[5m])` dao động 400–600 series/s. Có thể xem hệ thống khỏe chỉ vì Head không tăng không?

**Lời giải:** không. Có thể ứng dụng tạo nhiều short-lived series rồi chúng bị GC, khiến Head median ổn nhưng WAL/GC/index/remote storage chịu churn. Xem TSDB API top labels, deploy timeline và created/removed rates; giới hạn unbounded dimensions tại source.

### 20.11. Bài 11 — TSDB status API tìm gì?

`/api/v1/status/tsdb` trả:

```json
{
  "seriesCountByMetricName": [
    {"name": "api_requests_total", "value": 500000}
  ],
  "labelValueCountByLabelName": [
    {"name": "request_id", "value": 420000}
  ]
}
```

Giả sử hai trường này đến từ một bản rút gọn response. Kết luận đầu tiên?

**Lời giải:** đây là tín hiệu rất mạnh cần **audit `request_id` trên metrics**, nhưng chưa chứng minh nó là nguyên nhân duy nhất của 500.000 series `api_requests_total`; cần inspect actual label sets và time scope. `status/tsdb` giúp tìm top metric names/labels, không định lượng toàn Go heap.

### 20.12. Bài 12 — tính compressed sample bytes

Prometheus ingest **25.000 samples/s** liên tục trong **7 ngày**. Ước lượng với **1,5 B/sample**. Tính bytes và GiB (xấp xỉ).

**Lời giải:**

```text
25.000 × 7 × 86.400 × 1,5
= 22.680.000.000 bytes
≈ 21,12 GiB
```

Đây là **ước lượng compressed samples**, không phải toàn TSDB disk: cần metadata/index, WAL/chunks_head, compaction peak và buffer.

### 20.13. Bài 13 — retention và dung lượng PVC

PVC 300GiB, muốn dùng khuyến nghị retention size tối đa 80% volume theo Storage docs. Nên chọn giá trị xấp xỉ nào và buffer danh nghĩa bao nhiêu?

**Lời giải:** `300GiB × 80% = 240GiB` cho size retention blocks và `60GiB` buffer danh nghĩa. Đây chỉ là heuristic; nếu WAL/chunks_head/compaction peak vượt buffer thì vẫn có rủi ro full. Không coi `retention.size=240GiB` là total disk max 240GiB.

### 20.14. Bài 14 — vì sao `storage_blocks_bytes` không bằng disk used?

Trên PVC:

```text
Total used:           90GiB
storage_blocks_bytes:67GiB
chunks_head_bytes:    6GiB
```

Hỏi 17GiB còn lại có thể thuộc đâu?

**Lời giải:** có thể là WAL/checkpoints, temp compaction files hoặc những files khác của volume/filesystem. Không tự khẳng định 17GiB **chỉ** là WAL; phải đo thư mục/volume thực. `storage_blocks_bytes` chỉ đo persisted blocks.

### 20.15. Bài 15 — CPU gauge hay rate?

`process_cpu_seconds_total` tăng 150 CPU-seconds trong 60 giây và không reset. CPU trung bình là bao nhiêu cores?

**Lời giải:** `150 / 60 = 2,5 cores` trung bình. Dùng `rate(process_cpu_seconds_total[5m])` cho quan sát; không đọc raw Counter 150 như “150% CPU”.

### 20.16. Bài 16 — chỉ RSS cao đã chứng minh Head leak?

RSS tăng 8GiB→12GiB, Head series giữ 200.000, append/s ổn. Grafana mới triển khai một dashboard query 1000 series regex vào 50 panels. Hướng điều tra nào hợp lý?

**Lời giải:** xem query engine concurrency/duration, Go heap vs mmap/file-backed RSS, GC và resource limits. Dashboard queries có thể dùng buffers/CPU; Head series ổn khiến kết luận “cardinality leak” chưa có căn cứ. Giảm query fan-out/refresh, kiểm tra profiling có phép nếu cần.

### 20.17. Bài 17 — `up=1` nhưng WAL corruption tăng

`up{job="prometheus-self"}=1`, còn:

```promql
increase(prometheus_tsdb_wal_corruptions_total[1h]) > 0
```

đúng. Nên làm gì?

**Lời giải:** coi là dấu hiệu nghiêm trọng về integrity, kiểm tra logs/storage volume, snapshot/backup/HA và phạm vi data loss. `up=1` chỉ nói self-scrape HTTP vừa thành công, không chứng minh WAL hoàn toàn khỏe. Không tự xóa WAL để “reset Counter”.

### 20.18. Bài 18 — `predict_linear` cảnh báo sớm

PVC available giảm từ 50GiB xuống 44GiB trong 6 giờ, người vận hành tính tuyến tính 1GiB/h, báo time-to-full 44 giờ. Tin tuyệt đối không?

**Lời giải:** **không**. Retention/compaction khiến disk usage có các bước nhảy và có thể giảm mạnh khi blocks được xóa. Dự báo tuyến tính hữu ích như cảnh báo phụ, phải kết hợp **available bytes thật, ingest rate, WAL/chunks_head peak và retention policy**.

### 20.19. Bài 19 — hai HA replicas

Prometheus A và B đều scrape cùng 100.000 series; mỗi máy có `prometheus_tsdb_head_series≈100000`. Dashboard:

```promql
sum(prometheus_tsdb_head_series)
```

ra 200.000. Có nghĩa 200.000 unique application series toàn cụm?

**Lời giải:** không. Đây là tổng **Head series counts trên hai TSDB processes**, cùng logical source đã được thu **hai bản** để HA. Nếu muốn capacity mỗi TSDB, giữ `replica`/`instance` riêng; nếu muốn unique application series qua global dedup, cần query/data model đúng, không dùng sum self Head gauges.

### 20.20. Bài 20 — mất self metric và alert

Prometheus process hoàn toàn down, không còn self metric trong 20 phút. Alert:

```promql
prometheus_tsdb_head_series > 1500000
```

không fire. Có nghĩa process đang khỏe?

**Lời giải:** **không**. Khi data vắng, biểu thức có thể trả **empty vector**, không trả 0 và cũng không fire. Cần external observer `up`/`/ready`/PVC/logs hoặc rule `absent_over_time` có đúng selector, expected inventory từng instance và nơi đánh giá alerts **không phụ thuộc server bị down**.

### 20.21. Bài tổng hợp — hai shards, hai replicas, tăng Head và disk

Một cụm có hai shards, mỗi shard hai HA replicas:

```text
Shard 0:
  A: Head 700k → 1.4M, samples/s 80k → 83k, RSS 9→15GiB
  B: Head 710k → 1.42M, samples/s 81k → 84k, RSS 9→15GiB

Shard 1:
  A: Head ~600k, samples/s ~75k, RSS ~8GiB
  B: Head ~605k, samples/s ~76k, RSS ~8GiB

PVC shard0 replicas: available giảm 25GiB → 15GiB
TSDB API shard0: top metric api_requests_total;
                 labelValueCount request_path 500k
Deployment trước đó: app đổi route template thành raw URL.
```

**Câu hỏi:**

1. Chẩn đoán nguyên nhân gần nhất?
2. Đây là traffic thực tăng gấp đôi không?
3. Có nên xóa WAL hoặc giảm retention để chữa?
4. Có nên sum Head series cả bốn processes để báo unique cardinality?
5. Mitigation và xác minh sau mitigation?

**Lời giải mẫu:**

1. Rất có thể instrumentation mới tạo **high-cardinality `request_path`** theo raw URLs, khiến series-created/s và Head tăng trên cả hai replicas của shard0. Hai replicas cùng bị ảnh hưởng là dấu hiệu nguồn data chung, không chứng minh HA dedup sai.
2. Samples/s chỉ tăng khoảng 3–4%, nên **không** thể kết luận request traffic tăng gấp đôi; Head tăng do nhiều short-lived/new labels.
3. Không. Xóa WAL gây data loss, giảm retention chỉ ảnh hưởng blocks cũ, không loại những labels đang tạo ra trong Head. Cần sửa instrumentation thành route template hoặc dùng metric relabeling có review.
4. Không. Summing Head counts across HA processes đếm cả bản sao và không đại diện unique application series.
5. Triển khai canary fix, so `rate(series_created_total[5m])` giảm, Head series giảm sau GC/compaction theo thời gian, RSS/CPU/chunks/WAL growth ổn định, PVC headroom hồi phục hoặc được tăng hợp lý. Kiểm tra `/api/v1/status/tsdb` để thấy label-value explosion dừng, và không làm mất các labels cần thiết cho alert/SLO.

**Tiêu chí pass:** nêu được sự khác biệt giữa **cardinality tăng** và **sample throughput tăng**, xác định đúng nguồn qua API labels, sửa source chứ không phá storage, và đo riêng mỗi shard/replica.

## 21. Checklist production, tổng kết và tài liệu tham khảo

### 21.1. Checklist self-scrape và data freshness

- [ ] Prometheus server có job tự scrape `/metrics` đúng instance/process hoặc monitor equivalent.
- [ ] Self target `up`/lastScrape/lastError được kiểm tra; không coi `up=1` là toàn bộ TSDB khỏe.
- [ ] Mỗi Prometheus shard/HA replica có nhãn phân biệt; không scrape Service load-balanced rồi trộn self metrics A/B.
- [ ] Có external observer hoặc một Prometheus khác giám sát `/ready`, restarts, disk và missing telemetry.
- [ ] Dashboard phân biệt **No Data**, **target DOWN** và **value=0**.
- [ ] Nhãn `cluster`/`replica`/`instance` được bảo toàn ở datasource raw khi cần thấy per-TSDB state.
- [ ] Biết metric availability theo server vs Agent mode và phiên bản.
- [ ] `promtool check config` chạy trên cấu hình hiệu lực, không thay thế đọc Targets và API.
- [ ] Self-monitoring endpoint được bảo vệ khỏi truy cập không được ủy quyền.

### 21.2. Checklist Head series và cardinality

- [ ] `prometheus_tsdb_head_series` được hiểu là **Head series gauge**, không phải số unique historical/active-now.
- [ ] Không dùng `rate(head_series)` để đo series created/s.
- [ ] Dùng `rate(prometheus_tsdb_head_series_created_total[5m])` để phát hiện churn.
- [ ] Dùng `series_removed_total` với kiến thức về Head GC/compaction; không suy target failure từ removal spike.
- [ ] Kiểm tra Head trend ở cả cửa sổ ngắn và dài; không báo alert từ chu kỳ bình thường.
- [ ] Khi Head tăng, có đường điều tra `/api/v1/status/tsdb` top metric names/label names/label pairs.
- [ ] Những label values không bounded như `request_id`/`user_id`/raw URL đã được kiểm soát.
- [ ] Chỉ đặt labels có ý nghĩa phân tích/SLO; không xóa `job`/`instance` hoặc source identity tùy tiện.
- [ ] Có công cụ `promtool tsdb analyze`/snapshot theo runbook được phép cho sự cố sâu.
- [ ] Không chạy cardinality API dump không bounded lặp lại trên production đang quá tải.
- [ ] Head native histogram series/bucket entries được theo dõi nếu đang dùng native histograms.

### 21.3. Checklist samples/s và nguồn ingest

- [ ] Dùng `rate(prometheus_tsdb_head_samples_appended_total[5m])` đo append throughput.
- [ ] Xác nhận label `type`/sample types trên version đang chạy; cộng có chủ đích khi cần total.
- [ ] Không dùng `rate(scrape_samples_scraped[5m])` hoặc `rate(scrape_samples_post_metric_relabeling[5m])` làm samples/s.
- [ ] Biết samples **scraped**, **sau metric relabeling**, **append vào Head** và **remote write** không nhất thiết bằng nhau.
- [ ] Kiểm tra changes về scrape interval và target inventory khi samples/s thay đổi.
- [ ] Kiểm tra recording rules, OTLP/remote-write receiver và duplicate scrape jobs.
- [ ] Theo dõi ingest rejects: duplicate/out-of-order/too-old counters khi phiên bản hỗ trợ.
- [ ] Không lấy số TSDB samples làm số application events.
- [ ] Với native histogram, biết một sample không có size như float sample.
- [ ] Đã có baseline ngắn/dài cho samples/s và alerting budget theo đúng năng lực instance.

### 21.4. Checklist chunks, WAL và blocks

- [ ] `prometheus_tsdb_head_chunks`/`...chunks_storage_size_bytes` được theo dõi riêng.
- [ ] Hiểu `chunks_head_storage_size_bytes` đo **disk chunks_head**, không phải Go heap.
- [ ] Không dùng `Head chunks × fixed bytes` làm tổng disk model.
- [ ] WAL/corruption/checkpoint/head truncation failure metrics có trong dashboards/alerts khi server hỗ trợ.
- [ ] Startup `prometheus_tsdb_data_replay_duration_seconds` được đối chiếu với external readiness/disk IO.
- [ ] Không xóa WAL/checkpoints/blocks để “giảm disk” hoặc reset Counters.
- [ ] `prometheus_tsdb_storage_blocks_bytes` được hiểu là **persistent blocks bytes**, không phải tổng PVC used.
- [ ] `prometheus_tsdb_blocks_loaded`/`symbol_table_size_bytes` có đúng semantics và version.
- [ ] Compaction failures được alert; log và disk/permissions/storage checks có runbook.
- [ ] Time/size retention được lấy từ effective config/flags theo version.
- [ ] Có buffer cho WAL/chunks_head và compaction peak; không đặt retention size bằng full PVC.
- [ ] Đã đọc cảnh báo Prometheus Storage về non-POSIX/NFS và backup/snapshot consistency.
- [ ] Nếu dùng `/api/v1/status/tsdb/blocks`, biết đây là API experimental theo docs hiện hành.

### 21.5. Checklist RAM, CPU, disk và sizing

- [ ] Theo dõi RSS, Go heap/runtime metrics và container memory limit **không cộng trùng**.
- [ ] Hiểu memory-mapped pages có thể ảnh hưởng RSS nhưng không tương đương heap.
- [ ] CPU đo bằng `rate(process_cpu_seconds_total[5m])`, unit cores.
- [ ] Theo dõi query engine/rule group duration để phân biệt read-path contention và ingest pressure.
- [ ] Dùng actual filesystem/PVC `available_bytes` theo đúng mountpoint/claim chứa TSDB.
- [ ] Có disk IO/latency telemetry nếu volume có nguy cơ saturation.
- [ ] Capacity model từ `samples/s × retention seconds × estimated B/sample` chỉ là **ước lượng**.
- [ ] Model còn có index/labels, WAL/checkpoint, `chunks_head`, peak compaction và filesystem buffer.
- [ ] Size retention 80–85% allocated disk theo Storage docs chỉ là điểm khởi đầu, điều chỉnh theo peak thực tế.
- [ ] Tăng cardinality, tăng scrape frequency và tăng query concurrency được đánh giá **riêng**.
- [ ] Khi scale shards, target partitions thật sự được chia, không chỉ đổi external `shard` label.
- [ ] Có growth projection và alert time-to-full dựa trên metrics đủ thời gian, không chỉ một phép `predict_linear`.

### 21.6. Checklist alerts, dashboard và readiness

- [ ] Grafana vẽ Head, churn, append/s, chunks, blocks, RSS/CPU, disk headroom và TSDB failures.
- [ ] Dashboard có legend/source labels phân biệt mỗi Prometheus process.
- [ ] Không dùng `sum(head_series)` trên HA replicas làm unique application series.
- [ ] Alert threshold lấy từ memory/disk/ingest budget thực, không copy 1.500.000 series phổ quát.
- [ ] Có `for` phù hợp để giảm alert noise từ transient compaction/GC, không che corruption critical.
- [ ] Alert không dùng `or vector(0)` để biến mất self telemetry thành zero khỏe mạnh.
- [ ] Có external checks để báo Prometheus down khi self-evaluated alerts không thể chạy.
- [ ] Prometheus rule evaluation duration và missed iterations được kiểm soát.
- [ ] Recording rules không vô tình tạo lượng series mới quá lớn.
- [ ] Có deployment/retention/restart annotations trên dashboard để giải thích biến động.
- [ ] Sự cố storage có quy trình backup/recovery được phê duyệt trước hành động destructive.
- [ ] Sau remediation, so trend của **created/s**, Head series, samples/s, RSS, disk available và data quality.

### 21.7. Tóm tắt trong một bảng

| Bạn cần biết | Metric/API đầu tiên | Lỗi diễn giải cần tránh |
|---|---|---|
| Head series hiện tại | `prometheus_tsdb_head_series` | Không bằng unique historical/active-now |
| Series được tạo mỗi giây | `rate(prometheus_tsdb_head_series_created_total[5m])` | Không thay bằng `rate(head_series)` |
| Series removal | `rate(...series_removed_total[15m])` | Không gán hoàn toàn cho target biến mất |
| TSDB append samples/s | `sum without(type)(rate(...samples_appended_total[5m]))` | Không bằng scrape count hay network bytes |
| Per-target scrape samples | `scrape_samples_post_metric_relabeling` | Gauge **per scrape**, không Counter |
| Top metric/label cardinality | `/api/v1/status/tsdb` | Không là attribution Go heap |
| Head chunk bytes | `prometheus_tsdb_head_chunks_storage_size_bytes` | Disk `chunks_head`, không Go heap |
| Persistent block bytes | `prometheus_tsdb_storage_blocks_bytes` | Không chứa toàn WAL/checkpoint |
| WAL corruption | `prometheus_tsdb_wal_corruptions_total` | `up=1` không chứng minh integrity |
| Compaction failures | `prometheus_tsdb_compactions_failed_total` | Khi process down alert có thể mất data |
| Memory pressure | `process_resident_memory_bytes` + heap | RSS không đồng nghĩa heap leak |
| CPU pressure | `rate(process_cpu_seconds_total[5m])` | Đơn vị cores |
| Disk headroom | Node/PVC `available_bytes` | Không dùng blocks bytes thay disk used |
| Retention policy | Effective config + retention metrics | Không là hard cap toàn volume |

### 21.8. Sáu nguyên tắc không được nhầm

**1. Head series là cardinality trong Head, không phải tốc độ ghi.** Một series có thể phát hàng trăm samples hoặc chỉ một sample rồi stale. Phải đo `Head series` và `Head samples appended/s` song song.

**2. Series churn khác số series đứng yên.** Head created/removed Counters có thể cao trong khi Gauge Head không tăng mạnh, do nhiều series ngắn sống. Đây vẫn là chi phí thực.

**3. Scrape samples là per-scrape Gauge, TSDB append là Counter.** Dùng `rate` cho Counter, không dùng cho `scrape_samples_scraped`. Phải kể tới recording rules và những sources push nếu có.

**4. Blocks bytes không phải total disk usage.** WAL, checkpoints, chunks_head và compaction peaks cần disk buffer; retention size không bảo đảm ổ không đầy.

**5. RAM và CPU pressure có nhiều nguồn.** Head metadata/chunks, Go heap, mmap pages, compaction, rules và queries đều tác động. Không quy mọi RSS spike là leak hay mọi CPU spike là samples/s tăng.

**6. Self-monitoring cần observer bên ngoài.** Khi Prometheus sập, self metrics và self-evaluated alerts có thể biến mất. Production cần external health và disk/PVC telemetry ngoài chính TSDB đang bị sự cố.

### 21.9. Tài liệu Prometheus chính thức

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): bố cục TSDB blocks/WAL/chunks_head, 2h blocks, WAL segments, compaction, disk capacity approximation, size/time retention, headroom 80–85%, backup và filesystem limitations.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `metric_relabel_configs`, `storage.tsdb.retention` và settings theo version.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): TSDB path, WAL compression, retention flag deprecations và runtime flags.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/tsdb`, `limit`, `headStats`, `seriesCountByMetricName`, `labelValueCountByLabelName`, `/api/v1/targets`, `/api/v1/status/config` và experimental blocks status.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `avg_over_time`, `predict_linear`, `resets`, `absent_over_time`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, evaluation timestamps và staleness.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precompute PromQL và recorded series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels/annotations và alert evaluation.
- [Prometheus — Naming metrics and labels](https://prometheus.io/docs/practices/naming/): thiết kế cardinality bounded và đơn vị metric.
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): metric dimensions, instrumentation ổn định.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `tsdb analyze` và các công cụ kiểm tra TSDB.

### 21.10. Tài liệu bổ sung về TSDB và hạ tầng

- [Prometheus TSDB source — Head metric definitions](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): định nghĩa tên, type, Help của `prometheus_tsdb_head_series`, `...series_created_total`, `...samples_appended_total` và chunks/native histogram/WAL Counters; **đối chiếu Git tag với binary version**.
- [Prometheus TSDB source — DB metrics](https://github.com/prometheus/prometheus/blob/main/tsdb/db.go): `prometheus_tsdb_storage_blocks_bytes`, loaded blocks, compaction failures và retention metrics; source code là chi tiết triển khai, có thể đổi.
- [Prometheus TSDB format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/README.md): cấu trúc persisted block/chunks/index/meta/WAL.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV lifecycle và volume capacity.
- [Kubernetes — Resource management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): container memory/CPU limits và OOM behavior.

**Kết luận:** Để theo dõi tài nguyên TSDB một cách đáng tin, luôn nhìn **ba trục cùng nhau**: *Head series và churn* cho kích thước/biến động identity, *samples appended mỗi giây* cho tải ghi thực, và *RAM/CPU/WAL/chunks_head/blocks/PVC* cho sức chịu đựng. Mọi cảnh báo và kế hoạch tăng capacity phải dựa trên **dữ liệu từng Prometheus process**, ngưỡng thực nghiệm và bằng chứng end-to-end — không dựa trên một số đếm duy nhất.
