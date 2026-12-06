# Lập kế hoạch CPU, RAM, IOPS, mạng và ngưỡng cần chia tải

## 1. Bài toán vận hành: thêm bao nhiêu tài nguyên, và khi nào phải chia tải?

Một cụm Prometheus thu thập metrics từ hàng trăm ứng dụng. Đội hạ tầng dự định tăng số target lên gấp đôi, giữ dữ liệu 30 ngày thay vì 15 ngày, bổ sung alerting rules và mở dashboard Grafana cho nhiều nhóm. Trước khi mở rộng, họ cần trả lời những câu hỏi cụ thể:

- Máy hiện tại còn đủ **CPU** để đồng thời scrape, ingest, compact, đánh giá rules và chạy PromQL không?
- **RAM** sẽ tăng bao nhiêu khi số time series hoặc series churn tăng?
- **Ổ đĩa** có đủ băng thông ghi, IOPS, độ trễ và không gian trống cho WAL, chunks, compaction và retention?
- **Mạng** có chịu được payload `/metrics`, remote write và đáp ứng query của Grafana?
- Mốc nào cho thấy cần **tối ưu trong một Prometheus**, mốc nào cho thấy nên **tách scrape shards**, **tách query workload** hoặc dùng **remote/long-term storage**?
- Làm sao tăng công suất nhưng vẫn giữ độ đầy đủ của SLI, tính đúng của alerting và khả năng phục hồi?

**Không có một con số CPU, RAM hay active series tối đa áp dụng cho mọi Prometheus.** Một triệu series với vài Gauge ổn định, ít truy vấn có profile khác một triệu series từ classic histogram nhiều buckets, liên tục đổi labels, được quét bởi hàng trăm panel mỗi phút. Capacity planning là quá trình **đo, mô hình hóa, thử tải, dành headroom và kiểm chứng lại sau thay đổi**, không phải chọn máy chỉ theo target count.

Bài thuộc chương **Hiệu năng**, trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Phạm vi liên kết từ scrape/discovery/relabeling, time-series labels, PromQL, recording/alerting rules, TSDB đến Grafana, cardinality và vận hành ổn định.

**Sau bài, người học có thể:**

1. Thiết kế bảng đo đầu vào cho các loại tải: scrape, ingestion, rule evaluation, query và remote write.
2. Lập dự báo **samples/s**, **active series**, **series churn**, mạng vào/ra và lưu trữ theo retention.
3. Đọc và diễn giải CPU core-seconds/s, RSS, heap, disk throughput, IOPS, độ trễ I/O và network traffic.
4. Phân biệt giới hạn công suất thật với ngưỡng cảnh báo nội bộ và các heuristic dùng để khởi động thảo luận.
5. Xây kịch bản baseline, growth, peak, failure/failover và đợt compaction.
6. Chọn tối ưu labels/cadence/queries/rules trước khi tăng máy hoặc chia workload.
7. Nhận biết lúc cần shard theo targets, isolate query workload, remote storage hoặc HA.
8. Thực hiện lab quy mô hữu hạn với Docker Compose để thu được số đo và lập bảng quyết định.
9. Viết runbook và checklist trước khi thay đổi capacity production.

## 2. Bản đồ tài nguyên: một Prometheus phục vụ nhiều workload cùng lúc

~~~mermaid
flowchart LR
    SD["Discovery / targets"] --> SCR["Scrape HTTP & parse"]
    EXP["Exporters /metrics"] -->|"Ingress network"| SCR
    SCR --> ING["Appender / ingestion"]
    ING --> HEAD["Head series + chunks"]
    ING --> WAL["WAL writes"]
    HEAD --> BLK["Block compaction + retention"]
    WAL --> DISK[("Local disk / IOPS / throughput")]
    BLK --> DISK
    HEAD --> QUERY["PromQL engine"]
    BLK --> QUERY
    QUERY --> RULE["Recording & alerting rules"]
    QUERY --> API["Query API"]
    RULE -->|"Recorded samples"| ING
    RULE -->|"Firing alerts"| AM["Alertmanager"]
    API -->|"Query response / egress"| GF["Grafana / clients"]
    ING --> REM["Remote-write queue / network"]
    REM --> BACK["Remote backend"]
~~~

Sơ đồ là mô hình khái niệm; không mô tả thứ tự syscall, flush/fsync hay cách remote write sử dụng log trong từng phiên bản Prometheus. Các thành phần chia sẻ CPU, RAM, I/O và network; một workload nặng có thể làm workload khác trễ.

| Workload | CPU | RAM | Đĩa / IOPS | Mạng |
| --- | --- | --- | --- | --- |
| **Scrape + parse** | Parse exposition, label processing, relabel | Buffer tạm, target state | Ít trực tiếp; samples đưa sang ingest | HTTP ingress, TLS/connection overhead |
| **TSDB ingestion** | Series lookup, encoding, WAL/chunks | Head index, active chunks, mmap working set | WAL writes, chunks, metadata | Có thể có remote write phía sau |
| **Compaction / retention** | Nén/merge/index blocks | Working set tạm | Đọc+ghi block, peak I/O, disk headroom | Thường thấp khi local TSDB |
| **Recording/alert rules** | PromQL evaluation | Query working set, state, output | Đọc chunks; recording lại ghi samples | Alert traffic tới Alertmanager |
| **Interactive queries** | PromQL scans, aggregation, joins | Vector/matrix working set | Đọc chunks/index, page cache | JSON/protobuf responses ra API/Grafana |
| **Remote write** | Serialize/compress/send | Queue/shards/buffers | Có thể liên quan WAL/queue persistence | Egress tới backend và retry |

### 2.1. Vì sao phải xét đồng thời các tải?

Giả sử query một tháng sử dụng CPU lớn đúng lúc compaction tạo block, trong khi rules chạy mỗi 15 giây. Mỗi công việc riêng lẻ có thể hoàn thành trong điều kiện nhàn rỗi; cùng lúc chúng có thể khiến:

- Query kéo dài hoặc chạm timeout.
- Rule group duration vượt evaluation interval, tạo missed iterations.
- CPU throttling hoặc memory pressure làm scrape duration tăng.
- Disk read/write latency tăng, ảnh hưởng ingestion/compaction.
- Remote-write queue tăng vì network/backend chậm.

Do đó capacity planning phải xét **giờ cao điểm và tình huống chồng tải**, không chỉ lấy trung bình cả ngày.

### 2.2. Phân biệt bốn dạng “ngưỡng”

| Dạng ngưỡng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Giới hạn hệ thống** | Cấu hình/hard limit thực sự có hiệu lực | Container memory limit, `--query.max-samples`, filesystem size |
| **Điểm bão hòa đo được** | Tải khiến SLO/scrape/rules bắt đầu suy giảm | Query p95 vượt mục tiêu khi active series tăng đến mức đã benchmark |
| **Ngưỡng cảnh báo nội bộ** | Mốc cảnh báo trước khi bão hòa | CPU tăng kéo dài và headroom còn thấp |
| **Ngưỡng quyết định chia tải** | Điểm mà scale-up/tuning không còn đáp ứng growth/failure headroom | Dự báo vượt capacity đã kiểm chứng trong một quý, dù sau tối ưu |

Không dùng một heuristic như “trên 1 triệu series thì bắt buộc shard” làm định luật. Phải đo **loại series, churn, tải query, rules, disk và SLO** của môi trường cụ thể.

## 3. Thu thập dữ liệu đầu vào trước khi chọn máy

### 3.1. Bảng baseline cần có

Trong ít nhất một chu kỳ có đủ **ngày thường, giờ cao điểm và các đợt release/compaction** (ví dụ 7–14 ngày nếu mô hình tải có tuần), thu thập:

| Nhóm | Chỉ số nên đo | Tại sao |
| --- | --- | --- |
| Targets | Tổng targets dự kiến, `up`, target churn | Discovery có thể bỏ sót targets dù `up` trung bình còn tốt |
| Scrape | `scrape_interval`, timeout, duration, bytes/scrape | Nhu cầu HTTP/parse và network ingress |
| Sample rate | Samples/s thực append vào Head | Nhu cầu ghi dữ liệu/WAL/chunks |
| Cardinality | Active Head series, series created/removed | RAM/index và tốc độ replay |
| Histogram | Buckets và label combinations | Classic histograms nhân số series |
| Rule workload | Số groups, intervals, durations, errors/misses | CPU/latency của workload nền |
| Query workload | QPS, active queries, time range, step, p95/p99 duration | CPU/RAM/I/O đỉnh và SLA dashboard |
| CPU | Core-seconds/s, quota, throttling | Dự phòng xử lý các workload cùng lúc |
| Memory | RSS, Go heap, cgroup/container memory, OOM events | Working set và đỉnh RAM |
| Storage | Block bytes, WAL/head chunks, free space, IOPS/latency | Retention, compaction và khôi phục |
| Network | Inbound scrape, outbound remote write, query responses | Băng thông, retransmission, backlog |
| Availability | Restart/replay time, disk full, remote lag, scrape gaps | Năng lực hồi phục, không chỉ hiệu năng bình thường |

Không coi số liệu từ một thời điểm idle là baseline. Ghi cả **p50/p95/p99 hoặc đỉnh có ngữ cảnh**, xu hướng và thay đổi sau release; tránh suy diễn chỉ từ max đơn lẻ bị lỗi đo.

### 3.2. Bốn kịch bản tối thiểu

1. **Baseline:** số targets, interval, dashboards, rules và lưu lượng bình thường.
2. **Growth:** số targets/series tăng theo kế hoạch (ví dụ +30% trong sáu tháng).
3. **Peak/incident:** nhiều người cùng mở dashboard dài hạn, alerting tăng, exporter/route metrics nhiều hơn trong đợt sự cố.
4. **Failure/failover:** một shard/backend/network path lỗi; những thành phần còn lại có phải gánh thêm tải, remote write phải retry, restore/replay có đạt RTO không?

Nếu không có growth headroom, một cấu hình “đủ dùng hôm nay” có thể thất bại ngay trong lần triển khai đầu tiên tăng metric cardinality.

### 3.3. Tách nhu cầu nghiệp vụ với cách đo

Một mục tiêu “dashboard 30 ngày phải tải dưới 3 giây” khác với mục tiêu “scrape mọi 15 giây, không mất alert”. Đừng đổi tất cả sang scrape mỗi 1 phút chỉ để giúp query 30 ngày nhanh hơn, nếu điều đó phá cảnh báo cần samples chi tiết.

Ghi rõ:

- **Critical signals:** error ratio, availability, latency, saturation, burn-rate, database/storage health.
- **Cửa sổ giám sát:** 1m/5m/1h/7d/30d tùy SLO và loại phép đo.
- **Độ trễ tối đa:** từ phát sinh sự cố đến scrape, rule evaluation và notification.
- **Data retention:** điều tra ngắn hạn và báo cáo dài hạn có thể khác tầng lưu trữ.
- **Người dùng query:** Grafana dashboard refresh, API clients, automation và rule evaluators.

Capacity plan đúng là plan đáp ứng **chất lượng quan sát** với chi phí phù hợp; “tiết kiệm 30% CPU” không có ý nghĩa nếu mất 50% samples của hệ thống quan trọng.

## 4. Mô hình ingestion: samples/s, active series và churn

### 4.1. Ước lượng samples/giây theo job

Gọi:

- \(N_j\): số targets thực sự scrape của job \(j\).
- \(M_j\): số samples trung bình còn được ingest từ một target sau filter, mỗi lần scrape.
- \(S_j\): scrape interval của job \(j\), tính bằng giây.
- \(R_\mathrm{rule}\): recorded samples/giây từ recording rules.

Khi scrape thành công đều và target count ổn định:

\[
R_\mathrm{ingest}\approx\sum_j\frac{N_jM_j}{S_j}+R_\mathrm{rule}+R_\mathrm{internal}.
\]

`R_internal` biểu thị các samples từ self-scrape và metrics nội bộ khác chưa tính vào jobs. Công thức là **ước lượng**; dữ liệu thực còn phụ thuộc failed scrapes, staleness, scrape limits, target churn, timestamps và samples bị từ chối.

Ví dụ:

| Job | Targets | Samples/target/scrape | Interval | Samples/s dự kiến |
| --- | ---: | ---: | ---: | ---: |
| `api` | 200 | 2.000 | 15s | 26.667 |
| `node` | 100 | 800 | 30s | 2.667 |
| `database` | 40 | 4.000 | 30s | 5.333 |
| **Tổng ba jobs** | **340** | — | — | **~34.667** |

Các số tính làm tròn từ \(200\times2000/15+100\times800/30+40\times4000/30=34.666{,}7\) samples/s. Đây là **lượng dự kiến**, không phải kết quả benchmark.

### 4.2. Active series không đồng nghĩa sample rate

Hai tình huống:

~~~text
Workload A:  50.000 series × mỗi 5s  ≈ 10.000 samples/s
Workload B: 300.000 series × mỗi 30s ≈ 10.000 samples/s
~~~

Cùng sample rate nhưng B có số series identity gấp sáu, tác động đến Head index, labels/postings, memory, WAL metadata và startup replay. Không sizing RAM chỉ dựa samples/s.

### 4.3. Churn tạo chi phí ngoài mẫu đang có

~~~text
http_requests_total{request_id="a10..."} 1
http_requests_total{request_id="b20..."} 1
http_requests_total{request_id="c30..."} 1
~~~

Nếu `request_id` đổi ở mọi request, hệ thống tạo series liên tục dù traffic/s có thể không đổi. Series mới cần labels/index và WAL records; những series vừa biến mất khỏi scrape không được xóa ngay khỏi Head.

Thiết kế:

~~~text
http_requests_total{route="/api/orders/{id}",method="GET",status_class="2xx"} 420980
~~~

với labels hữu hạn và metric name/units rõ. Dùng tracing/logging để truy vấn request ID; không đưa user ID, email, access token, raw URL, session ID hoặc order ID vào labels.

### 4.4. Histogram là multiplier của series count

Một classic histogram có \(B\) finite bucket boundaries tùy chọn, thêm bucket `+Inf`, `_sum` và `_count`, tức **xấp xỉ \(B+3\) float series cho mỗi bộ labels**. Với 12 finite buckets, 500 bộ labels còn hoạt động:

\[
500\times(12+3)=7.500\ \text{series}.
\]

Khi thêm `route` 20 giá trị và `status` 5 giá trị vào cùng tập labels, số tổ hợp có thể tăng rất nhanh. Native histogram có encoding/cardinality trade-offs khác, không dùng phép nhân classic bucket này cho mọi kiểu sample.

**Không bỏ bucket quyết định SLO** chỉ để giảm cardinality mà chưa xem yêu cầu về tỷ lệ latency ≤300ms, ≤500ms hoặc phân vị p95/p99.

### 4.5. Đối chiếu với self-metrics thực

~~~promql
# Head series (series trong vùng dữ liệu gần đây của local TSDB).
prometheus_tsdb_head_series

# Tốc độ append samples thực, nếu metric có ở phiên bản này.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Tốc độ tạo series mới.
rate(prometheus_tsdb_head_series_created_total[5m])

# Samples của lần scrape gần nhất (không phải samples/giây).
scrape_samples_scraped

# Samples của lần scrape gần nhất sau metric relabeling.
scrape_samples_post_metric_relabeling
~~~

Trên một số phiên bản, tên self-metrics/labels có thể khác; kiểm tra `/metrics` của Prometheus đang chạy trước khi đưa PromQL vào alerts. **Không tự thay vector rỗng bằng zero** rồi kết luận ingestion tốt.

`sum(scrape_samples_post_metric_relabeling)` là tổng samples của những **lần scrape gần nhất**, không phải ingest rate trực tiếp khi jobs có cadence khác nhau. Dùng `head_samples_appended_total` khi cần quan sát tốc độ ghi thực và đối chiếu với ước tính job-level.

## 5. CPU planning: đo cores đã dùng, dư địa và burst concurrency

### 5.1. Core-seconds/s là gì?

Prometheus thường xuất `process_cpu_seconds_total` dạng Counter. Tốc độ tăng của nó cho biết CPU core-seconds đã dùng trong một giây thực:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])
~~~

Nếu một Prometheus instance trả `3.5`, process đang dùng trung bình tương đương **3,5 cores CPU** trong khoảng đó, không phải 3,5% CPU của máy. Để so với quota 8 cores:

\[
\text{tỷ lệ trên quota}=\frac{3{,}5}{8}=43{,}75\%.
\]

Quotas, cpuset, scheduling, các workloads khác và CPU throttling khiến “8 vCPU được cấp” không luôn giống 8 physical cores chuyên dụng. Đừng chỉ xem tổng CPU của host khi Prometheus chạy trong container có CPU limit riêng.

### 5.2. Đo per-instance, không trộn replicas

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])

# Khi có nhiều replica, giữ nhãn instance hoặc replica để so.
sum by (instance) (
  rate(process_cpu_seconds_total{job="prometheus"}[5m])
)
~~~

`sum by(instance)` hữu ích khi mỗi instance label là duy nhất. Nếu nhiều clusters trùng tên instance, bổ sung `cluster`/`prometheus` theo label contract thực; không gộp CPU của hai server rồi coi là mức CPU của một server.

### 5.3. Một mô hình dự báo CPU có cơ sở đo

Gọi:

- \(C_0\): CPU cores đo được ở baseline với profile tải cụ thể.
- \(R_0\): ingestion samples/s baseline.
- \(R_1\): ingestion samples/s dự kiến.
- \(C_\mathrm{ingest}\): phần CPU có thể quy về ingestion (nếu đã benchmark cô lập).
- \(C_\mathrm{query}\), \(C_\mathrm{rules}\), \(C_\mathrm{compact}\): nhu cầu của các workload khác.

Một mô hình thô:

\[
C_\mathrm{planned}\approx
C_\mathrm{ingest}(R_1)+
C_\mathrm{query,peak}+
C_\mathrm{rules,peak}+
C_\mathrm{compact,peak}+
C_\mathrm{overhead}.
\]

**Không nhân thẳng \(C_0\times R_1/R_0\)** khi baseline còn có queries, compaction hoặc series churn khác nhau. Chỉ dùng ngoại suy gần tuyến tính cho **phần chi phí đã được cô lập bằng phép đo** và trong khoảng tải còn phù hợp; khi chạm saturation, latency có thể tăng phi tuyến.

Ví dụ sau benchmark đại diện:

~~~text
Ingestion + scrape ở planned peak:   3.0 cores
Rules trong giờ cao điểm:            1.0 cores
Query workload thường thấy:          1.5 cores
Compaction/overhead cùng lúc:        1.0 cores
------------------------------------------------
Ước tính nhu cầu đồng thời:          6.5 cores
~~~

Đây là **các giá trị giả định**. Với quota 8 cores, khoảng trống tức thời theo phép cộng chỉ 1,5 cores; vẫn phải thử trường hợp burst/hỏng một phần và kiểm tra throttling. Máy 8 cores có thể là lựa chọn **rủi ro** dù trung bình ngày chỉ 3 cores.

### 5.4. Đề xuất ngưỡng vận hành CPU

Tùy mục tiêu SLO và kinh nghiệm benchmark, một chính sách nội bộ có thể bắt đầu bằng:

- **Observe:** CPU ≥60% quota kéo dài qua các đợt peak; mở phân tích nguồn tải.
- **Plan:** CPU ≥70–75% quota ở p95 của giờ cao điểm hoặc xu hướng sắp vượt headroom; lập kế hoạch tối ưu/nâng công suất.
- **Escalate:** CPU throttling, rule missed iterations, scrape timeouts hoặc query SLO xấu dù CPU trung bình chưa đạt ngưỡng; xử lý ngay.

**Đây là mốc minh họa để thiết kế chính sách, không phải chuẩn cứng của Prometheus.** CPU 40% vẫn có thể bị disk bottleneck; CPU 85% có thể chạy ổn trong một bài thử cô lập nếu SLO và failure headroom thực sự đáp ứng.

### 5.5. Query có thể ăn hết CPU còn dư

Một dashboard có 30 panels, 10 người mở đồng thời, refresh mỗi 10 giây:

\[
\text{QPS danh nghĩa}\approx\frac{30\times10}{10}=30\ \text{queries/s}
\]

nếu mỗi panel phát một query và không có caching/batching. Với query_range dài, mỗi query có thể chiếm nhiều CPU, quét hàng nghìn series và giữ bộ nhớ lớn. Đừng kết luận “target count ổn định thì CPU không thể tăng” khi số clients/dashboard đang thay đổi.

Prometheus có các tham số hạn chế query concurrency, timeout và max samples; thiết lập theo phiên bản thực tế và kết quả benchmark. **Tăng `--query.max-concurrency` tùy tiện không tạo thêm CPU**; nó có thể làm query và rules cùng cạnh tranh tài nguyên mạnh hơn.

## 6. RAM planning: Head series, working set, Go heap và OOM

### 6.1. Các thành phần bộ nhớ chính

Một Prometheus server có thể giữ:

- **Head series metadata:** tên metric, labels, postings/index, references và trạng thái hoạt động.
- **Active chunks:** những samples mới, codec và cấu trúc xử lý trong Head.
- **Mapped chunks / page cache:** phần dữ liệu trên disk được hệ điều hành ánh xạ/đọc vào bộ nhớ; cách tính RSS/cgroup khác Go heap.
- **Query engine working set:** vectors, range samples, aggregation, joins, histograms và kết quả response.
- **Rule evaluation working set** và series đầu ra.
- **Scrape buffers** và các buffers từ remote-write queue, compression/network.
- **Go runtime/GC overhead**.

Vì vậy không thể lấy “số samples × 8 bytes” để dự đoán total RAM. Time series cần metadata/index; histogram samples và high-cardinality labels có chi phí riêng.

### 6.2. Head series và RAM: cần đo hệ số thực tế

Ở một phiên bản/khối lượng thử nghiệm, có thể quan sát khi tăng \(100.000\) active series mà các workload khác giữ tương đối ổn định, process RSS tăng \(250\) MiB. Một hệ số *thực nghiệm cục bộ*:

\[
b_\mathrm{effective}\approx
\frac{250\times1024^2}{100.000}
\approx2.621\ \text{bytes/series}.
\]

**Đây không phải hằng số của Prometheus.** Hệ số quan sát được còn bao gồm chunk activity, Go heap, labels length, query caches, GC, mmap và ảnh hưởng đo. Không lấy 2.621 B/series nhân mọi production environment mà chưa có safety margin và benchmark.

### 6.3. Go heap khác RSS và cgroup memory

~~~promql
# RSS của Prometheus process (bytes).
process_resident_memory_bytes{job="prometheus"}

# Go heap allocation, trên các phiên bản xuất self-metric tương ứng.
go_memstats_heap_alloc_bytes{job="prometheus"}

# Số series Head.
prometheus_tsdb_head_series
~~~

`RSS` không nhất thiết bằng `Go heap`. Container memory usage có thể còn bao gồm page cache hoặc những phần hạch toán khác tùy cgroup/OS, và OOM có thể xảy ra theo memory limit của container ngay khi host còn RAM.

Đọc đồng thời: process RSS, container usage/working set/limit, OOM/restarts và Head series. Nếu RSS tăng khi `head_series` ổn định, kiểm tra query traffic, mmap/page cache, scrape size, Go GC và compaction thay vì quy mọi thay đổi cho cardinality.

### 6.4. Query đỉnh có thể làm RAM tăng phi tuyến

Một query_range:

~~~promql
sum by (service, route, status) (
  rate(http_requests_total{environment="prod"}[1h])
)
~~~

trên nhiều triệu series và nhiều mốc đánh giá có thể giữ nhiều dữ liệu/vectors cùng lúc. Nếu nhiều người chạy query tương tự đồng thời, đỉnh RAM có thể vượt mức ước tính chỉ cho Head.

Điều chỉnh `step`, time range, selector scope, recording preaggregation hoặc query limits có thể giúp giảm tải. **Không chỉ tăng RAM rồi để dashboard liên tục mở rộng số điểm/series vô hạn.**

### 6.5. Dự trù memory headroom theo failure mode

Một kế hoạch thực tế có thể dành RAM cho:

- Head cardinality dự kiến tăng theo growth.
- Trong một đợt deploy, có thể đồng thời tồn tại **old labels series + new labels series** trước khi các series cũ được dọn khỏi Head.
- Queries đỉnh từ Grafana và rule evaluations.
- Go GC/mmap/page cache và buffer đột biến.
- Replay WAL lúc khởi động có thể có profile bộ nhớ khác runtime ổn định.

**Ví dụ chính sách nội bộ**, cần tùy biến qua benchmark:

| Mức | Tín hiệu | Hành động |
| --- | --- | --- |
| Theo dõi | RSS/working set tiến gần 60% memory limit và Head series tăng | So labels/churn, query concurrency |
| Lập kế hoạch | P95 peak memory >70–75% limit hoặc forecast vượt giới hạn trong kỳ tới | Benchmark scale-up/shard, tối ưu label schema |
| Khẩn cấp | OOMKilled, GC pauses/latency bất thường, rules/scrape mất tín hiệu | Hạn chế workload nặng, khôi phục và điều tra |

Không dựa một mình vào tỷ lệ RSS vì workload có thể bị OOM đột biến hoặc cgroup memory chứa nhiều thành phần khác.

## 7. IOPS và disk throughput: WAL, chunks, compaction khác nhau thế nào?

### 7.1. Phân biệt bytes/giây, IOPS và độ trễ

Ba đại lượng:

- **Throughput:** số bytes đọc/ghi trên giây, ví dụ 80 MiB/s.
- **IOPS:** số thao tác read/write trên giây; 10.000 IOPS không nói kích thước mỗi I/O.
- **Latency:** một thao tác I/O mất bao lâu, ví dụ mean 2ms hoặc p99 20ms.

Ví dụ 5.000 random writes mỗi giây, kích thước 4 KiB:

\[
5.000\times4\mathrm{\ KiB/s}
=20.000\mathrm{\ KiB/s}
\approx19{,}5\mathrm{\ MiB/s}.
\]

Một luồng tuần tự 150 MiB/s với các writes lớn có thể có **IOPS thấp hơn** nhưng throughput cao hơn. Ổ đĩa quảng cáo “100.000 IOPS” không bảo đảm compaction 150 MiB/s ổn định nếu có giới hạn throughput, latency tail, burst credits hoặc contention từ các tiến trình khác.

### 7.2. Các kiểu I/O chính của Prometheus

| Hoạt động | Đặc điểm | Tại sao quan trọng |
| --- | --- | --- |
| **WAL append** | Ghi gần tuần tự các records, flush/fsync theo cơ chế TSDB | Latency ghi/log bền vững; áp lực khi sample rate cao |
| **Head chunks** | Ghi/mmap các chunks gần đây | Footprint disk/page cache, read faults |
| **Block creation** | Đọc Head chunks, tạo chunks/index/meta mới | Burst writes và read/write throughput |
| **Block compaction** | Đọc nhiều blocks, tạo block lớn hơn | Cần disk headroom và năng lực I/O theo đợt |
| **Queries** | Đọc index/chunks theo labels/time range | Random reads/page cache, tail latency |
| **Retention** | Xóa blocks cũ theo chính sách | Giảm dung lượng theo block lifecycle, không phải từng sample |

**Không dùng WAL như log text để dọn file.** Xóa `wal/` hoặc `chunks_head/` khi Prometheus đang hoạt động có thể gây mất dữ liệu, hỏng khả năng recovery hoặc khởi động thất bại.

### 7.3. Đo IOPS và throughput trên thiết bị thật

Với **node exporter** trên host có chứa ổ TSDB, các metric thường gặp:

~~~promql
# Số lần đọc mỗi giây, theo block device thực.
rate(node_disk_reads_completed_total{device="nvme0n1"}[5m])

# Số lần ghi mỗi giây.
rate(node_disk_writes_completed_total{device="nvme0n1"}[5m])

# Tổng IOPS gần đúng của các thao tác hoàn tất.
rate(node_disk_reads_completed_total{device="nvme0n1"}[5m])
+
rate(node_disk_writes_completed_total{device="nvme0n1"}[5m])

# Bytes được ghi mỗi giây.
rate(node_disk_written_bytes_total{device="nvme0n1"}[5m])

# Bytes được đọc mỗi giây.
rate(node_disk_read_bytes_total{device="nvme0n1"}[5m])
~~~

`nvme0n1` là tên **ví dụ**, không đảm bảo volume của Prometheus thực sự nằm trên device đó. Volume Docker/Kubernetes có thể được cung cấp qua filesystem/network storage nhiều tầng. Phải xác định mount path → device/provider metrics tương ứng; nếu host còn workload khác, node-disk metrics là **của cả thiết bị**, không riêng Prometheus.

### 7.4. Độ trễ I/O trung bình khác p99

Nếu node exporter cung cấp tổng thời gian hoàn thành writes:

~~~promql
rate(node_disk_write_time_seconds_total{device="nvme0n1"}[5m])
/
rate(node_disk_writes_completed_total{device="nvme0n1"}[5m])
~~~

Kết quả gần đúng là **giây/write trung bình**, miễn là counters và mẫu đo phù hợp. Đổi sang mili giây:

~~~promql
1000 *
rate(node_disk_write_time_seconds_total{device="nvme0n1"}[5m])
/
rate(node_disk_writes_completed_total{device="nvme0n1"}[5m])
~~~

**Không gọi đây là p99 write latency.** Counters tổng thời gian/lượt chỉ cho average; muốn p95/p99 I/O latency cần histogram/instrumentation từ storage backend hoặc công cụ quan sát phù hợp. Khi số writes rất nhỏ, mẫu số bằng 0 dẫn tới NaN/Inf hoặc absent.

### 7.5. Disk busy không phản ánh mọi nút nghẽn

~~~promql
rate(node_disk_io_time_seconds_total{device="nvme0n1"}[5m])
~~~

Đây là tỷ phần thời gian thiết bị báo có I/O hoạt động theo semantics kernel/exporter, **không phải CPU%**, cũng không luôn là tỷ lệ “sức chứa IOPS tối đa” trên SSD/NVMe đa hàng đợi. Có thể gặp latency tail rất xấu trong khi biểu đồ busy không đạt 100%, nhất là remote/network storage hoặc throttling theo quota.

### 7.6. Disk headroom cho compaction và phục hồi

Khi compaction tạo block mới, một phần dữ liệu có thể tồn tại **song song** với blocks cũ trong khoảng chuyển đổi. WAL, mmap Head chunks, checkpoints và index files cũng cần không gian. Do đó nếu tổng disk 500 GiB, đặt `retention.size=499GB` là **rủi ro** dù blocks đang đúng giới hạn.

**Ví dụ chính sách khởi điểm:** dành khoảng 15–30% volume cho biến động WAL/Head/compaction và tăng trưởng ngắn hạn, rồi điều chỉnh theo **đỉnh disk thực, block sizes, tốc độ ghi và RTO**. Đây là **đệm dự phòng gợi ý**, không phải tỷ lệ được Prometheus bảo đảm. Hệ thống write-heavy/churn cao có thể cần nhiều hơn.

### 7.7. IOPS “đủ” khi nào?

Không xác định bằng số 3.000 IOPS hay 30.000 IOPS mặc định. Trạng thái đủ tốt khi ở **planned peak**:

- WAL append không phát sinh lỗi/độ trễ bất thường.
- Scrape/TSDB không mất mẫu vì I/O.
- Compaction hoàn tất đủ để duy trì block lifecycle, không liên tục backlog.
- Query p95/p99 và rule evaluation đạt SLO.
- Disk free/headroom đủ cho các chu kỳ compaction tiếp theo.
- Restart/replay và restore đạt mục tiêu thời gian khôi phục.

Nếu IOPS tăng mà không có suy giảm chất lượng hay forecast bão hòa, có thể chưa cần shard; nếu p99 query/read latency xấu trên một storage volume dù CPU thấp, **tăng CPU đơn thuần không giải quyết được**.

## 8. Network planning: scrape ingress, query egress và remote write

### 8.1. Ước tính băng thông vào từ scrape

Gọi `B_j` là bytes trung bình của payload mỗi scrape từ một target job j:

\[
R_\mathrm{scrape\_net}\approx
\sum_j\frac{N_jB_j}{S_j}\quad\text{bytes/s}.
\]

Ví dụ 600 targets, mỗi response khoảng 160 KiB, scrape mỗi 15 giây:

\[
\frac{600\times160\mathrm{\ KiB}}{15}
=6.400\mathrm{\ KiB/s}
\approx6{,}25\mathrm{\ MiB/s}.
\]

Quy đổi sang đường truyền:

\[
6{,}25\mathrm{\ MiB/s}\times8
\approx52{,}4\mathrm{\ Mbit/s}.
\]

Đây là **payload dự kiến**, chưa tính HTTP/TCP/TLS framing, retransmissions, connection overhead và concurrent scrapes. Nếu exporter/compression/network representation khác, bytes thực trên dây cũng khác. Dùng metrics/network captures phù hợp để đo.

### 8.2. Không lấy samples/s nhân 8 bytes để tính mạng

Exposition text chứa metric name, labels và values, thường lặp lại labels trên từng dòng; một sample trên đường truyền có thể tốn **nhiều hơn** 8 bytes rất nhiều. OpenMetrics/protobuf/HTTP compression có biểu diễn khác nhau.

**Chuỗi thời gian sau khi nén trong TSDB không có cùng kích thước với payload `/metrics`.** Vì thế không dùng “2 bytes/sample trên đĩa” làm phép tính băng thông scrape.

Nếu Prometheus có `scrape_body_size_bytes` hoặc metric tương đương, hãy kiểm tra version/semantics và dùng để tham khảo. Không kết luận từ việc metrics ấy absent rằng không có network traffic; đo thêm ở host/interface/ingress proxy.

### 8.3. Remote write làm tăng egress và buffer pressure

Nếu bật remote write, phải tính:

- Samples được gửi đi, số receiver backends và số replicas/shards.
- Chi phí serialize/compress, HTTP/TLS, request batches và retry.
- Giới hạn network egress, cross-zone/cross-region bandwidth/chi phí.
- Remote receiver có chịu ingest peak không, có rate limit hoặc lỗi tạm thời không?
- Queue pending, buffer/RAM và khả năng bắt kịp sau network outage.

Không có một tỷ lệ nén cố định đảm bảo “mỗi sample remote write chỉ tốn X bytes”. Hãy đo bytes/s thực, queue metrics và băng thông khi failover/recovery.

### 8.4. Query responses cũng dùng egress

Một query_range 24h trả 1.000 series × 1.000 điểm/series = **1 triệu điểm output**. Dù kết quả có thể được nén khi truyền, vẫn có chi phí JSON/serialization, network egress và memory ở Grafana/browser. Nhiều users cùng mở dashboard có thể làm network/query CPU tăng mạnh dù sample ingest rate giữ nguyên.

Chọn `step`/Max data points phù hợp; không yêu cầu 1 giây output resolution khi scrape mỗi 30 giây và dashboard rộng vài trăm pixels. Tuy nhiên bước quá thưa có thể bỏ lỡ các sự cố ngắn, vì vậy dùng dashboard zoom/runbook có chủ đích.

### 8.5. Cách đọc network metrics

Với node exporter:

~~~promql
# Bytes nhận mỗi giây ở interface cụ thể của host.
rate(node_network_receive_bytes_total{device="eth0"}[5m])

# Bytes truyền mỗi giây.
rate(node_network_transmit_bytes_total{device="eth0"}[5m])

# Ví dụ lỗi nhận/giây, cần phân loại thiết bị và driver.
rate(node_network_receive_errs_total{device="eth0"}[5m])
~~~

`eth0` chỉ là tên ví dụ; nếu Prometheus nằm trong container, traffic có thể đi qua veth/bridge/cni và host interface có nhiều workloads khác. **Node traffic không bằng Prometheus traffic** khi dùng chung host. Trong Kubernetes, đo thêm cAdvisor/CNI/service mesh/proxy metrics hoặc cloud flow metrics nếu có.

### 8.6. Kế hoạch khi mất mạng/receiver chậm

Nếu remote backend ngừng nhận samples 15 phút, Prometheus có thể tiếp tục scrape và query local, nhưng remote queue/backlog và độ trễ shipping sẽ tăng. Khi backend trở lại, **lưu lượng replay/backlog có thể cao hơn mức bình thường**, và queue retention/buffer/capacity quyết định có mất dữ liệu ở đích không.

Không “khắc phục” remote write lag bằng xóa WAL. Xác minh network, receiver health, queue/shard settings, phiên bản và mức backlog; đặt thời hạn khôi phục và giới hạn công suất cho cả hai bên.

## 9. Capacity disk theo retention: đừng trộn block bytes với tổng disk usage

### 9.1. Công thức dung lượng samples nén

Gọi:

- \(R\): samples/giây thực ingested trung bình trong thời gian dài.
- \(D\): số ngày cần retention local.
- \(b\): bytes/sample trung bình **đo được** cho compressed block samples.

Ước lượng riêng phần dữ liệu samples:

\[
B_\mathrm{samples}\approx R\times86.400\times D\times b.
\]

Ví dụ \(R=60.000\) samples/s, \(D=15\) ngày:

\[
\text{tổng samples}\approx
60.000\times86.400\times15
=77{,}76\text{ tỷ}.
\]

Nếu dùng hệ số nén **minh họa, chưa đo** \(b=1{,}5\)–\(3\) bytes/sample:

\[
B_\mathrm{samples}\approx116{,}64\text{–}233{,}28\ \mathrm{GB}
\quad(\text{đơn vị decimal}).
\]

**Đây chưa phải nhu cầu volume.** Còn labels/index/symbols, tombstones, WAL/head chunks, các blocks trong quá trình compaction, filesystem overhead, recorded outputs và biến động theo workload.

### 9.2. Công thức planning tổng thể

Một mô hình thực dụng:

\[
B_\mathrm{volume}\gtrsim
B_\mathrm{blocks,\ measured/forecast}
+B_\mathrm{WAL/head,\ peak}
+B_\mathrm{compaction,\ peak}
+B_\mathrm{operational\ buffer}.
\]

**Không** áp dụng “x% overhead” như quy luật chung. Đo `du`/provider volume metrics của **các thư mục thực** trên môi trường đại diện, cả trong chu kỳ compaction và sau restart.

### 9.3. Flags retention và ý nghĩa

~~~text
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=300GB
~~~

Các flags chỉ là **ví dụ**, không phải khuyến nghị cho mọi server. `retention.time` quản lý lịch sử theo thời gian; `retention.size` là chính sách giới hạn không gian theo phạm vi/cách tính của TSDB phiên bản tương ứng, **không phải hard disk quota tuyệt đối cho WAL, Head và compaction**.

Đặt retention size bằng sát dung lượng volume có thể khiến filesystem đầy trước khi retention có cơ hội tạo đủ chỗ. Thay đổi retention nhỏ đi còn có thể làm **mất blocks lịch sử** cần cho SLO/report. Cần backup và thông báo cho consumers trước khi giảm.

### 9.4. Tính thời gian còn lại trước khi disk đầy

Nếu volume có 80 GiB trống và lượng bytes sử dụng tăng ròng khoảng 8 GiB/ngày:

\[
\text{runway}\approx80/8=10\ \text{ngày}.
\]

Nhưng TSDB có compaction và retention làm đường dùng dung lượng **răng cưa**, nên tốc độ trung bình ngắn hạn có thể gây suy đoán sai. Dùng cả xu hướng dài hơn một chu kỳ compaction, đỉnh short-term WAL growth và capacity cần cho failover/recovery.

Nếu runway chỉ 3 ngày trong khi mở rộng volume cần 7 ngày theo quy trình, dù disk hiện chưa đầy thì kế hoạch đã **không an toàn**.

### 9.5. Những phép thử storage bắt buộc trước production

1. Scrape và ingest planned peak, đo WAL bytes/s và Head chunks growth.
2. Kiểm tra ít nhất một chu kỳ compaction có tải thực/đại diện, không chỉ đo vài phút.
3. Đọc query_range trên dữ liệu đủ dài để đánh giá random reads và page cache.
4. Thử restart/replay WAL trên bản sao hoặc môi trường đại diện, ghi thời gian RTO.
5. Thử storage pressure có kiểm soát trong **lab**, không cố làm đầy volume production.
6. Kiểm tra backup/restore và retention behavior theo version.

## 10. Một ví dụ tính công suất từ đầu đến cuối

Giả sử đội hạ tầng đã đo/ước lượng:

| Thông số | Baseline | Planned peak sau tăng trưởng |
| --- | ---: | ---: |
| Targets | 400 | 600 |
| Samples/target/scrape | 1.500 | 1.500 |
| Scrape interval | 15s | 15s |
| Active series danh nghĩa | 600.000 | 900.000 |
| Sample ingestion sơ bộ | 40.000/s | 60.000/s |
| Raw scrape payload/target | 160 KiB | 160 KiB |
| Query activity | 10 QPS | 25 QPS |
| Rules | 100 | 150 |
| Local retention | 15 ngày | 15 ngày |

**Giả định:** các targets có metric label sets khác nhau, một sample cho mỗi series/scrape, không có metric filter đáng kể, traffic đều và không có series churn bất thường. Quy mô thật phải đo bằng `head_series` và `samples_appended`.

### 10.1. Ingestion và số samples lưu lâu

~~~text
Baseline samples/s = 400 × 1500 / 15 = 40,000
Peak samples/s     = 600 × 1500 / 15 = 60,000
Peak samples/day   = 60,000 × 86,400 = 5,184,000,000
15-day samples     = 5.184 billion × 15 = 77.76 billion
~~~

Các giá trị này **chưa cộng recorded samples và self-metrics**. Nếu rule outputs sinh 10.000 samples mỗi 30s, cộng thêm khoảng \(10.000/30\approx333\) samples/s.

### 10.2. Inbound network

~~~text
Baseline: 400 × 160 KiB / 15s = 4,266.7 KiB/s ≈ 4.17 MiB/s
Peak:     600 × 160 KiB / 15s = 6,400 KiB/s ≈ 6.25 MiB/s
Peak raw payload bandwidth ≈ 52.4 Mbit/s
~~~

Phải đo network bytes thực sau HTTP encoding và thêm margin cho TLS/retries/remote write/API. Một link 100 Mbit/s về lý thuyết có thể chịu được raw scrape payload này ở điều kiện lý tưởng, nhưng chưa có đủ headroom cho nhiều luồng khác hoặc burst. Không chọn NIC/network chỉ từ con số lý thuyết 52,4 Mbit/s.

### 10.3. Dung lượng dữ liệu mẫu nén

Nếu ước lượng 1,5–3 bytes/sample chỉ để khảo sát ban đầu, phần sample chunks của 15 ngày khoảng 116,64–233,28 GB như mục 9.1. Trong thiết kế thật phải đo **block bytes/series index**, WAL/head chunks peak và compaction disk headroom trước khi chọn một volume cụ thể.

Chẳng hạn một khảo sát thử nghiệm đo:

~~~text
Compressed blocks + index 15 ngày: 260 GB
WAL/chunks_head peak:               35 GB
Compaction overlap peak:           45 GB
Operations + forecast buffer:      100 GB
----------------------------------------
Volume need theo đo đạc:           440 GB
~~~

Đây là **bộ số giả định để minh họa phép cộng**, không phải benchmark của Prometheus; không suy ra “mọi 60.000 samples/s cần 440 GB”.

### 10.4. CPU và RAM chưa thể chọn chỉ từ công thức samples

Mặc dù đã tính 60.000 samples/s và 900.000 active series, chưa thể khẳng định **8 vCPU + 16 GiB RAM** hay **16 vCPU + 64 GiB** là đáp án đúng. Cần:

- Benchmark ingest với metric schema, labels, churn và histogram giống thực tế.
- Đo CPU peak khi rules/query/compaction cùng xảy ra.
- Đo RSS/cgroup memory khi query range có kích thước lớn.
- Đo WAL/disk latency và resource limits của container/VM.
- Đo restart/replay RTO và query p95 khi failover.

**Câu trả lời đạt chuẩn:** “Cần thử hai cấu hình ứng viên trên dữ liệu đại diện; chọn cấu hình đáp ứng SLO ở planned peak với headroom đo được”, thay vì bịa thông số máy từ samples/s.

### 10.5. Bảng quyết định sơ bộ

| Thử nghiệm | Yêu cầu đạt | Nếu không đạt |
| --- | --- | --- |
| Planned ingestion + peak query | `up`/coverage ổn định, query p95 đạt mục tiêu | Cắt query waste hoặc tách query khỏi scrape path |
| Peak series/churn | RSS dưới limit, không OOM/GC thrash | Sửa labels, tăng RAM hoặc shard targets |
| Compaction trong giờ query | I/O latency và free space còn headroom | SSD/volume tốt hơn, tách tải hoặc thay retention |
| Rule evaluation under peak | Không missed iterations vượt SLO, duration còn margin | Tối ưu rules, isolate query/shard |
| Remote backend outage/recovery | Backlog hồi phục trong RTO, không mất dữ liệu theo cam kết | Tối ưu receiver/queue/network và dự phòng |
| Restart/replay at full size | Hoàn tất trong RTO đã đặt | Giảm Head/churn, nâng storage/CPU hoặc shard |

Không có “PASS” chỉ vì máy không crash trong một phút benchmark; phải đánh giá **độ trễ, completeness, recovery và xu hướng**.

## 11. Ngưỡng cần hành động: cảnh báo sớm trước khi phải chia tải

### 11.1. Ngưỡng là chính sách vận hành, không phải trần chính thức

Một bảng ngưỡng khởi đầu có thể thiết kế như sau, sau đó hiệu chỉnh bằng tải thật:

| Tín hiệu | Mức cần điều tra (ví dụ) | Mức cần lập kế hoạch/can thiệp | Tình huống phải xử lý ngay |
| --- | --- | --- | --- |
| **CPU** | ≥60% quota trong peak kéo dài | ≥70–75% quota ở p95 peak hoặc tăng trưởng forecast vượt headroom | Throttling kèm mất scrape/rule/query SLO |
| **RAM** | RSS/working set tăng trên 60% limit và còn xu hướng tăng | ≥70–75% memory limit ở p95 peak | OOMKilled, restart liên tục hoặc memory pressure phá query/rules |
| **Head series/churn** | Vượt baseline có giải thích | Forecast vượt mức benchmark memory/replay trước kỳ mở rộng | Cardinality explosion và nguy cơ OOM |
| **Disk free** | Dưới mức buffer được định nghĩa, ví dụ 30% | Runway ngắn hơn thời gian mở rộng storage cộng safety margin | Disk full/read-only, TSDB append/compaction lỗi |
| **I/O** | Latency/queue depth bắt đầu tăng trong compaction | P95/p99 theo storage SLO vượt ngưỡng, backlog compaction tăng | Ghi WAL/TSDB lỗi, query/rules mất dữ liệu |
| **Network** | Sustained egress/ingress cao trong peak | Dự báo bão hòa link/quota hoặc remote-write backlog không kịp hồi | Mất scrape/remote write hoặc retry storm |
| **Rules** | Duration của group thường xuyên >70% interval | Missed iterations hoặc failures xuất hiện | Critical alerting không còn đánh giá đúng lịch |
| **Queries** | Query p95 vượt ngân sách cảnh báo | Query SLO vi phạm kéo dài khi growth/peak | Query limit/timeout làm mất năng lực điều tra trong incident |
| **Replay/restore** | RTO thực tăng theo Head/WAL | RTO forecast vượt cam kết | Không thể phục hồi khả dụng trong thời hạn |

Các tỷ lệ 60/70/75/30% là **ngưỡng ví dụ để thiết kế guardrail nội bộ**, không phải giới hạn Prometheus được bảo đảm. Một workload có thể cần chia tải trước khi CPU vượt 50% nếu storage tail latency gây missed alerts; một workload khác có thể chấp nhận CPU peak cao hơn với isolation/headroom đủ tốt.

### 11.2. Ngưỡng theo runway thay vì chỉ “đang dùng bao nhiêu %”

Ví dụ:

~~~text
Current CPU peak:                6 cores
Available quota:                 10 cores
Growth CPU peak mỗi quý:         +1.5 cores
Lead time nâng cấp/chia tải:     2 quý
Nhu cầu sau lead time:           9 cores (chưa cộng buffer)
~~~

Hiện tại CPU chỉ 60% quota, nhưng sau hai quý có thể gần 90%, không còn dư địa cho compaction, incident queries hoặc một đợt failover. **Bắt đầu lập kế hoạch lúc này hợp lý hơn chờ CPU chạm 95%.**

Tương tự với disk: 20% trống có thể ổn khi tốc độ tăng gần 0, nhưng nguy hiểm khi mỗi ngày tăng 10% dung lượng và quy trình cấp mới volume kéo dài một tuần.

### 11.3. Thời gian duy trì và độ trễ cảnh báo

Không nên tạo notification vì CPU đạt 71% trong một scrape 15s. Có thể dùng:

- **Short burn:** phát hiện bão hòa khẩn cấp, errors/restarts/timeout thực sự.
- **Sustained pressure:** ví dụ 15–30 phút vượt threshold và xu hướng Head series/rule duration xấu.
- **Long forecast:** ngày/tuần/quý cho capacity review, có thể không cần page trực.

Ngưỡng cảnh báo cho **vận hành nền tảng giám sát** phải được lựa chọn theo hậu quả: missed critical rules cần phản ứng nhanh hơn CPU growth dự báo ba tháng.

### 11.4. Một số PromQL cảnh báo để tham khảo

Các biểu thức dưới đây **phải điều chỉnh theo label/schema và phiên bản thực**:

~~~promql
# Quy tắc cảnh báo nếu một group gần dùng hết interval.
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
> 0.7

# Phát hiện missed iterations trong 10 phút.
increase(prometheus_rule_group_iterations_missed_total[10m]) > 0

# Nhóm scrape có các targets vẫn được discovery quản lý nhưng DOWN.
sum by (job) (up == bool 0) > 0

# Head series vượt threshold ví dụ của capacity plan cho một instance.
prometheus_tsdb_head_series > 800000
~~~

`800000` trong ví dụ là **mốc giả định đã được định ra từ benchmark/plan**, không phải “trần Prometheus 800 nghìn series”. Khi muốn giám sát CPU/RAM/disk so với quota, phải có thêm dữ liệu quota/cgroup/node phù hợp; `process_cpu_seconds_total` và `process_resident_memory_bytes` tự chúng không biết memory/CPU limits của môi trường.

### 11.5. Khi nào nên đưa cảnh báo vào Alertmanager?

Prometheus alerting rules xác định điều kiện và `for`; Alertmanager route/silence/group/dedup **notification**. Một cảnh báo “disk có thể hết sau 14 ngày” nên mở ticket/capacity review; một cảnh báo “TSDB WAL write failed và critical alerts bị missed” cần kênh incident cao hơn.

Không đặt mọi metric capacity vào cùng một receiver paging để tránh noise. Nhưng **silence quá rộng** có thể che mất tín hiệu “observability đang hỏng”; phải có dead-man's switch hoặc monitoring độc lập khi Prometheus không còn đánh giá được chính mình.

## 12. Quyết định scale up, shard targets, tách query hay remote storage

### 12.1. Thứ tự ưu tiên trước khi chia tải

1. **Đo đúng nguồn:** CPU do scrape hay query? RAM do active series hay query working set? Disk do retention hay WAL/compaction? Network do scrape hay remote?
2. **Loại dữ liệu thừa tại nguồn:** metrics không có consumer, labels ID/cardinality cao, classic histogram buckets không còn cần.
3. **Tối ưu cadence có chọn lọc:** tăng scrape interval ở những jobs thật sự ít nhạy thời gian, kiểm tra rate windows và alert delays.
4. **Tối ưu PromQL/recording:** filter scope, tránh regex rộng, preaggregate đúng ngữ nghĩa, giảm refresh/query_range step quá mịn.
5. **Nâng công suất có kiểm chứng:** CPU/RAM/SSD/volume/network tùy bottleneck còn lại, có test recovery.
6. **Chia workload có chủ đích:** khi scale-up không đáp ứng growth/failure headroom, isolation/SLO hoặc chi phí vận hành.

Không phải lúc nào cũng cần thử đủ sáu bước tuần tự; nếu máy đang OOM, ưu tiên khôi phục an toàn trước. Nhưng quyết định kiến trúc dài hạn nên có số liệu từ các bước trên.

### 12.2. Khi nên scale up một Prometheus

Hợp lý khi:

- Active series và samples/s ổn định, nguồn tải có giới hạn rõ.
- CPU/RAM/disk được đo là nút nghẽn chính, máy lớn hơn có thể giải quyết với chi phí hợp lý.
- Query/rule SLO vẫn có headroom khi đồng thời với ingestion peak.
- Restart/replay duration và failure blast radius vẫn đáp ứng yêu cầu.

Scale up thường dễ thực hiện hơn sharding ở giai đoạn đầu, nhưng không giải quyết được **thời gian recovery quá dài của một TSDB quá lớn** hoặc rủi ro mọi targets phụ thuộc một process.

### 12.3. Khi nên shard theo targets

Sharding chia các targets khác nhau cho nhiều Prometheus instances, mỗi instance có **TSDB, WAL, Head và disk riêng**:

~~~mermaid
flowchart TB
    SD["Service discovery targets"] --> H["Partitioning theo target identity / load"]
    H --> SH0["Shard 0: targets nhóm A / TSDB riêng"]
    H --> SH1["Shard 1: targets nhóm B / TSDB riêng"]
    H --> SH2["Shard 2: targets nhóm C / TSDB riêng"]
    SH0 --> Q["Federation / query layer / remote backend"]
    SH1 --> Q
    SH2 --> Q
    Q --> GF["Grafana / SLO / aggregate queries"]
~~~

Sharding có ích nếu **scrape + ingestion + active series** là bottleneck và scale-up không còn đủ headroom. Nó làm giảm số targets/series/WAL cần quản lý trên **mỗi instance**, nhưng không giảm tổng samples toàn hệ thống; còn tăng chi phí vận hành, rules, service discovery và query aggregation.

**Điều kiện tiên quyết:** phải biết target nào được shard nào sở hữu, tránh **bỏ sót** và **scrape trùng ngoài HA plan**; dung lượng chia theo **samples/s/series/churn**, không chỉ theo số target. Một database exporter có 200.000 series có thể nặng hơn hàng trăm exporter nhỏ.

### 12.4. Mẫu cấu hình hashmod phân chia targets

Ví dụ **hai Prometheus độc lập** nhận cùng danh sách discovered targets; mỗi instance chọn một nửa theo hash của `__address__`. Trong **shard 0**:

~~~yaml
scrape_configs:
  - job_name: app-http
    static_configs:
      - targets: ["api-a:8000", "api-b:8000", "api-c:8000", "api-d:8000"]
    relabel_configs:
      - source_labels: [__address__]
        modulus: 2
        target_label: __tmp_hash
        action: hashmod
      - source_labels: [__tmp_hash]
        regex: "0"
        action: keep
~~~

**Shard 1** dùng cùng discovery/hashmod nhưng thay `regex: "1"` ở bước keep. `__tmp_hash` là label tạm thời dành cho relabeling, không cần lưu như metric label.

**Cảnh báo:** đây là ví dụ cơ chế phân vùng, không phải cấu hình triển khai HA/sharding hoàn chỉnh. Tên `__address__` có thể thay đổi khi Pod/IP đổi; nếu muốn ownership ổn định có thể cần hash trên một bộ nhãn ID phù hợp. Hashmod không đảm bảo **load cân bằng** khi target sizes khác nhau hoặc số targets nhỏ. Kiểm tra phân bố thực bằng `scrape_samples_scraped` và Head series trên từng shard.

### 12.5. Shard khác HA replication

| Mô hình | Scrape dataset | Mục tiêu |
| --- | --- | --- |
| **Shard 0, 1, 2** | Mỗi shard nhận **tập targets khác nhau** | Chia tải scrape/Head/TSDB |
| **HA replica A, B của một shard** | Cùng tập targets (scrape hai lần ở hai TSDB riêng) | Tăng availability và chống mất instance |
| **Remote storage / query layer** | Nhận dữ liệu từ nhiều shards/replicas | Lưu dài hạn/truy vấn tổng hợp, có thể dedup |

Thêm HA replica không làm giảm ingestion/Head load **trên mỗi replica**: nó thường nhân đôi công việc scrape và lưu trữ của shard được bảo vệ. Ngược lại, shard 0 chết có thể làm mất dữ liệu của tập targets đó nếu **không** có HA replica riêng.

### 12.6. Quy tắc toàn cụm khi đã shard

Nếu một recording/alerting rule trước đó tính:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

trên một Prometheus đơn, sau khi shard nó có thể chỉ thấy **một phần targets**. Kết quả local không còn là tổng toàn cluster.

Cần chọn:

- **Rules cục bộ:** tính per-target/per-shard, không cần toàn bộ dữ liệu.
- **Rules toàn hệ thống:** chạy ở query/aggregation tier có thể thấy đủ các shards, hoặc thiết kế preaggregated numerator/denominator được gộp đúng.
- **Alert ownership:** tránh một alert service-wide bị đánh giá thiếu population trên một shard hoặc bị HA replicas page trùng.

Với SLI tỷ lệ lỗi, gộp **numerator và denominator** ở scope tổng, không lấy trung bình đơn giản các error ratios của shards có traffic khác nhau.

### 12.7. Khi cần tách query workload

Nếu ingestion ổn định, Head/RAM đang trong giới hạn nhưng dashboard/query_range 30 ngày gây CPU/RAM/I/O contention, sharding targets **không nhất thiết là lựa chọn đầu tiên**. Có thể:

- Giới hạn refresh, time range, step và query concurrency.
- Dùng recording rules/preaggregation cho queries lặp lại.
- Đưa dashboard lịch sử sang query backend/tier hỗ trợ scale riêng, cache hoặc downsampling có kiểm soát.
- Tách write path và read/query path theo sản phẩm/storage backend được tổ chức lựa chọn.

Không mặc định Prometheus local server có chức năng query frontend/cache đầy đủ như mọi remote backend; kiến trúc tách query phụ thuộc nền tảng hỗ trợ.

### 12.8. Khi cần remote/long-term storage

Cân nhắc nếu:

- Local retention cần rất ngắn để đảm bảo disk/headroom, nhưng báo cáo cần 90 ngày–1 năm.
- Cần query tổng hợp nhiều shards/clusters.
- Cần tách query lịch sử lớn khỏi Prometheus scrape/alerting path.
- Cần một nền tảng storage/quota có khả năng scale retention độc lập.

Remote write **không tự giảm sample creation/Head load ở Prometheus sender**. Nó còn bổ sung queue/network CPU/RAM và phải có phương án xử lý backpressure. Local retention chỉ có thể giảm nếu dữ liệu đã được giữ ở backend tin cậy và các consumers chuyển phù hợp.

### 12.9. Bảng chọn giải pháp theo bottleneck

| Bottleneck quan sát | Hướng ưu tiên | Không nên mặc định |
| --- | --- | --- |
| CPU scrape/parse cao | Giảm metrics tại exporter, đổi cadence có chọn lọc, scale CPU/shards | Chỉ giảm retention |
| Head RAM do cardinality/churn | Sửa label schema; scale RAM hoặc shard targets sau benchmark | Chỉ nâng query timeout |
| WAL/compaction disk throughput | SSD/IOPS/volume headroom, giảm ingest dư thừa, shard TSDB | Xóa WAL live |
| Query 30d làm rules trễ | Tối ưu query/recordings, query tier isolation | Thêm scrape replica |
| Remote write lag do backend | Kiểm tra receiver, network, queue tuning, backpressure | Xóa WAL hoặc tăng CPU bừa |
| Local disk không đủ cho retention | Dung lượng/budget, giảm retention có kế hoạch, remote storage | Tắt monitoring SLO-critical |
| Single-instance downtime không chấp nhận | HA replica với dedup, recovery/runbook | Shard không HA rồi coi là sẵn sàng |
| Growth vượt scale-up cost/RTO | Target sharding + query aggregation + HA phù hợp | Một số cố định “max series/instance” cho mọi môi trường |

## 13. Benchmarks và tiêu chí để phê duyệt chia tải

### 13.1. Một ma trận benchmark tối thiểu

Để quyết định tiếp tục chạy một instance hay chuyển thành hai shards, chạy các tình huống **môi trường đại diện, không phải ép tải production**:

| Kịch bản | Input | Tiêu chí quan sát |
| --- | --- | --- |
| Baseline 1× | Target/series/queries hiện tại | CPU, RAM, WAL, query/rule SLO |
| Growth 1,3× | Tăng targets hoặc series như kế hoạch | Năng lực hấp thụ growth |
| Peak 1,5× | Ingest tăng và nhiều dashboards mở | Query tail latency, rule misses, disk backlog |
| Churn burst | Rollout labels/instances đổi có kiểm soát | Head series/created rate, replay/RSS |
| Compaction overlap | Tải ghi/đọc trong kỳ compact | Disk free/IOPS/throughput và query SLO |
| Remote outage | Backend nhận chậm trong lab/canary | Queue growth, recovery lag, network |
| Restart at peak size | Replay WAL trên data copy đại diện | Startup time, RSS, recovery RTO |
| HA/failover | Một replica bị dừng theo bài test | Scrape/alerting continuity, dedup |

Không phải mọi tổ chức đều cần benchmark load cao 1,5×; chọn hệ số dựa trên forecast và safety policy. Bài chỉ cung cấp **khung thiết kế**, không khẳng định đã thực hiện các phép thử.

### 13.2. Tiêu chí “giữ một instance”

Một instance vẫn hợp lý nếu:

- Ở planned peak, query/scrape/rules đều đạt SLO và không có sustained pressure không kiểm soát.
- CPU/RAM có headroom cho compaction và incident queries.
- Disk IOPS/throughput/latency và dung lượng còn margin cho backup/restore, growth.
- WAL replay và RTO trong giới hạn; monitoring platform có HA/backup tương ứng.
- Chi phí tăng công suất dọc và failure blast radius còn chấp nhận được.

Không cần shard chỉ vì đã vượt một “mốc series phổ biến trên blog” nhưng production benchmark vẫn đạt.

### 13.3. Tiêu chí “bắt đầu shard”

Sau khi đã tối ưu labels, queries và cadence, cân nhắc shard khi **một hoặc nhiều** điều kiện:

1. Active series/samples/s dự báo làm CPU/RAM vượt khả năng nâng dọc đã được kiểm chứng.
2. WAL replay/RTO của một instance đã vượt cam kết, dù máy đủ RAM lúc chạy.
3. Ingestion và query/rule workloads cần cách ly để bảo vệ critical alerting.
4. Disk I/O/retention/compaction trên một volume khó đáp ứng peak và budget.
5. Mức độ ảnh hưởng khi một Prometheus process lỗi quá rộng đối với tổ chức.
6. Mục tiêu chi phí/tăng trưởng dài hạn tốt hơn với các partitions/tiers.

**Lưu ý:** điểm 3 có thể dẫn tới **query isolation** chứ không nhất thiết target sharding; điểm 5 thường đòi **HA** chứ sharding đơn thuần không đủ. Chọn giải pháp theo vấn đề, không gọi mọi hình thức “thêm máy” là shard.

### 13.4. Tiêu chí “đã chia tải thành công”

Đo sau migration:

- Tổng expected targets không bị mất; phát hiện trường hợp targets biến mất khỏi discovery.
- Mỗi shard/replica sở hữu đúng tập targets và có sample coverage.
- Cross-shard PromQL trả tổng numerator/denominator đúng, không double-count HA replicas.
- Rule evaluations và Alertmanager notifications không bị trùng hoặc thiếu.
- Head series, samples/s, RAM/CPU/IOPS phân bố phù hợp với capacity plan.
- Query p95/p99 đạt mục tiêu trên cả dữ liệu mới và lịch sử.
- Recovery/failover đã thử theo runbook; credentials/network và storage bảo vệ đúng.

Một migration chỉ “thành công” nếu **độ tin cậy của dữ liệu và cảnh báo được giữ nguyên hoặc tốt hơn**.

## 14. Lab Docker Compose: đo từng tài nguyên mà không tạo tải nguy hiểm

### 14.1. Mục đích và giới hạn

Lab mô phỏng một workload nhỏ, **không phải benchmark production**:

- Hai Python exporters có cùng số Gauge series, nhưng Prometheus scrape chúng ở **hai cadence khác nhau**.
- Prometheus tự scrape để lấy CPU/RAM/Head/rule evaluation metrics.
- Hai recording rule groups với intervals khác nhau minh họa chi phí và lịch đánh giá.
- Docker stats cung cấp ước tính CPU%, memory, network I/O và block I/O **ở cấp container**.
- Một container inspector chỉ **mount TSDB volume read-only** để quan sát WAL/blocks.
- Chỉ thay đổi `SERIES_COUNT` trong phạm vi **≤1.000 mỗi exporter**, không thực hiện flood requests hay cố làm đầy ổ.

Mục tiêu học thuật là thấy **đại lượng nào thay đổi khi chỉnh scrape cadence, cardinality, rule frequency và query step**. Lab không tạo hàng trăm nghìn series, không đo IOPS/latency của SSD ở mức bão hòa và không chứng minh một cấu hình VM đủ cho production.

Tạo **bốn file** `app.py`, `prometheus.yml`, `rules.yml` và `compose.yaml` trong một **thư mục lab tách biệt**. Worker chỉ ghi bài Markdown này; những lệnh dưới đây là hướng dẫn thực hành cho người học.

### 14.2. Synthetic metrics và giá trị mong đợi

Mỗi 5 giây:

| Exporter | HTTP 200 events | HTTP 500 events | Tổng events/tick | RPS lý thuyết |
| --- | ---: | ---: | ---: | ---: |
| fast | 35 | 1 | 36 | 7,2 |
| slow | 50 | 2 | 52 | 10,4 |
| **Tổng** | **85** | **3** | **88** | **17,6** |

Error fraction kỳ vọng:

\[
\frac{3}{88}\approx3{,}409\%.
\]

Mỗi exporter công bố mặc định **120 Gauge series**:

- Fast job scrape 10s: khoảng \(120\times60/10=720\) Gauge samples/phút.
- Slow job scrape 30s: khoảng \(120\times60/30=240\) Gauge samples/phút.
- Fast tạo xấp xỉ **3 lần** số scraped Gauge samples/phút, dù **cả hai exporters cập nhật Gauge mỗi 5s**.

Đây là ước lượng từ lịch; actual scrape timestamps, start-up và retries có thể tạo sai khác. Self-metrics của Python và Prometheus, Counters và recording rules sẽ làm total TSDB append rate lớn hơn tổng riêng 120 Gauge series.

### 14.3. File `app.py` — exporter có cardinality giới hạn

~~~python
import os
import time
from prometheus_client import Counter, Gauge, start_http_server

PROFILE = os.getenv("PROFILE", "fast")
SERIES_COUNT = int(os.getenv("SERIES_COUNT", "120"))

if PROFILE not in ("fast", "slow"):
    raise ValueError("PROFILE must be fast or slow")
if not 1 <= SERIES_COUNT <= 1000:
    raise ValueError("Lab SERIES_COUNT must be 1..1000")

EVENTS = {
    "fast": {"200": 35, "500": 1},
    "slow": {"200": 50, "500": 2},
}

requests = Counter(
    "demo_requests",
    "Synthetic request count, not real HTTP traffic.",
    ["status"],
)
depth = Gauge(
    "demo_queue_depth",
    "Bounded queue gauge per synthetic shard.",
    ["shard"],
)
ticks = Gauge("demo_tick_number", "Synthetic exporter ticks.")

# Khởi tạo một tập series hữu hạn, không dùng request_id.
shards = [
    depth.labels(shard=f"s{i:04d}")
    for i in range(SERIES_COUNT)
]
good = requests.labels(status="200")
bad = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")
count = 0
while True:
    count += 1
    good.inc(EVENTS[PROFILE]["200"])
    bad.inc(EVENTS[PROFILE]["500"])
    for index, gauge in enumerate(shards):
        gauge.set((index + count) % 19)
    ticks.set(count)
    time.sleep(5)
~~~

Python client xuất Counter `demo_requests` dưới metric `demo_requests_total` và Gauge `demo_queue_depth` dưới cùng tên đã khai báo. Nếu client version thay đổi naming behavior, xác minh trực tiếp `/metrics`. Tất cả labels `shard` ổn định, chỉ nhận các giá trị s0000…; không sử dụng ID khách hàng hoặc session.

### 14.4. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-fast
    scrape_interval: 10s
    scrape_timeout: 8s
    static_configs:
      - targets: ["exporter-fast:8000"]
        labels:
          service: capacity-lab
          environment: lab

  - job_name: demo-slow
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["exporter-slow:8000"]
        labels:
          service: capacity-lab
          environment: lab
~~~

Hai jobs có tốc độ scrape khác nhau, cùng service/environment labels. Mỗi target có `instance` khác nhau theo hostname; do đó các samples của hai exporters không bị trộn thành cùng time series.

### 14.5. File `rules.yml` — hai recording rule groups

~~~yaml
groups:
  - name: traffic-15s
    interval: 15s
    rules:
      - record: job:demo_requests:rate2m
        expr: |
          sum by (job) (
            rate(demo_requests_total{
              job=~"demo-fast|demo-slow"
            }[2m])
          )

  - name: queue-60s
    interval: 1m
    rules:
      - record: job:demo_queue_depth:sum
        expr: |
          sum by (job) (
            demo_queue_depth{
              job=~"demo-fast|demo-slow"
            }
          )
~~~

Rule group `traffic-15s` đánh giá 4 lần/phút; `queue-60s` đánh giá 1 lần/phút. **Không so CPU tuyệt đối của hai group chỉ từ số lần đánh giá**, vì expressions khác độ phức tạp. Điều cần nhận ra là rule cadence độc lập với scrape cadence, và recording rule vừa query vừa tạo recorded samples.

### 14.6. File `compose.yaml`

~~~yaml
services:
  exporter-fast:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: fast
      SERIES_COUNT: "120"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  exporter-slow:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: slow
      SERIES_COUNT: "120"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=2d
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - exporter-fast
      - exporter-slow

  inspector:
    image: busybox:1.36
    command: ["true"]
    volumes:
      - prometheus-data:/data:ro

volumes:
  prometheus-data:
~~~

**Chỉ áp dụng trong lab local:** cổng Prometheus bind `127.0.0.1`, exporters không publish cổng. `inspector` mount volume **read-only** để tránh ghi/sửa WAL hoặc chunks. Image tags `latest` và tải `prometheus-client` lúc boot là để ví dụ ngắn; production cần pin image/package versions, authentication/network policy và capacity riêng.

### 14.7. Bắt đầu lab và kiểm tra cấu hình

Trong thư mục chứa bốn file:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 exporter-fast
docker compose logs --tail=40 exporter-slow
docker compose logs --tail=40 prometheus

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml

docker compose exec prometheus \
  promtool check rules /etc/prometheus/rules.yml
~~~

Mở:

~~~text
Prometheus: http://127.0.0.1:9090/
Targets:    http://127.0.0.1:9090/targets
Rules:      http://127.0.0.1:9090/rules
~~~

Hai exporters cần `UP`. Trong lúc `pip install` ở lần đầu, một target có thể tạm `DOWN`; xác minh logs và `/targets` trước khi so số liệu. Không nhầm data missing ngay sau startup với tài nguyên thiếu.

### 14.8. Bước A — Đo số series/samples và scrape duration

~~~promql
up{job=~"demo-fast|demo-slow"}

scrape_duration_seconds{job=~"demo-fast|demo-slow"}

scrape_samples_scraped{job=~"demo-fast|demo-slow"}

scrape_samples_post_metric_relabeling{
  job=~"demo-fast|demo-slow"
}

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Kỳ vọng:

- Fast và slow có **sample count/scrape gần nhau** vì cùng 120 Gauges và Python runtime metrics.
- Fast được scrape nhiều lần/phút hơn slow; vì vậy tạo **nhiều samples/phút hơn**.
- Tổng `head_series` **cao hơn 240** vì còn Python/process, Prometheus self-scrape và recorded series.
- Samples appended/s bao gồm mọi nguồn, **không bằng đúng** \(720/60+240/60=16\) Gauge samples/s.

### 14.9. Bước B — Đo CPU/RAM của Prometheus container

Dùng lệnh Docker:

~~~bash
docker stats --no-stream
~~~

Tìm hàng của container `prometheus` trong bảng. Các cột thường gồm CPU%, MEM USAGE/LIMIT, NET I/O, BLOCK I/O. **Đây là snapshot/counters theo semantics Docker**, không phải benchmark định lượng chính xác chỉ sau một lần đọc.

Đồng thời ở Prometheus:

~~~promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])

process_resident_memory_bytes{job="prometheus"}

go_memstats_heap_alloc_bytes{job="prometheus"}

prometheus_tsdb_head_series
~~~

So snapshot trước/sau thử nghiệm; lưu ý tiến trình Go có GC và mmap, khiến RSS biến động không tuyến tính với 120 series.

### 14.10. Bước C — Xem WAL/Head volume ở chế độ read-only

~~~bash
docker compose run --rm inspector sh -c \
  'ls -la /data; ls -la /data/wal; if [ -d /data/chunks_head ]; then ls -la /data/chunks_head; fi'

docker compose run --rm inspector sh -c \
  'du -sh /data; du -sh /data/wal; if [ -d /data/chunks_head ]; then du -sh /data/chunks_head; fi'
~~~

Lệnh chỉ xem **tên file và kích thước**. Tại thời điểm lab chạy ngắn, có thể chưa xuất hiện persistent block ULID; đó là điều bình thường. WAL có thể có segment được cấp dung lượng theo cơ chế engine nên `du` không suy ra tốc độ ingest thực chỉ từ hai snapshots liên tiếp.

**Không sửa/xóa `/data/wal`, `/data/chunks_head`, block files hay lock.** Ở production không cho người quan sát mount được quyền ghi TSDB.

### 14.11. Bước D — Kiểm tra recording groups

~~~promql
job:demo_requests:rate2m

job:demo_queue_depth:sum

prometheus_rule_group_last_duration_seconds

prometheus_rule_group_interval_seconds

rate(prometheus_rule_group_iterations_missed_total[5m])
~~~

RPS kỳ vọng:

~~~text
demo-fast ≈ 7.2 requests/s
demo-slow ≈ 10.4 requests/s
~~~

Sau đủ samples, giá trị `rate()` có thể lệch nhẹ do tick/scrape jitter/extrapolation. `queue-60s` không có recorded samples giữa hai evaluations cách nhau 1 phút; giảm dashboard step xuống 1s **không tạo recorded data giữa các mốc ấy**.

### 14.12. Bước E — Giảm/tăng query step an toàn

Trong Prometheus Graph, truy vấn:

~~~promql
sum by (job) (
  rate(demo_requests_total{
    job=~"demo-fast|demo-slow"
  }[2m])
)
~~~

Nếu có Grafana, mở **Query Inspector** để xem `start`, `end` và `step`, cùng số điểm trả về. Cũng có thể dùng Prometheus HTTP API với **một vài request** để kiểm tra:

~~~bash
# Bash trên Linux/macOS/WSL: hai lần query, không lặp stress.
END="$(date -u +%s)"
START="$((END - 600))"

curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(demo_requests_total{job=~"demo-fast|demo-slow"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=5s'

curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(demo_requests_total{job=~"demo-fast|demo-slow"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=60s'
~~~

Nếu dữ liệu đã có trọn 10 phút, mỗi series:

~~~text
600s / 5s + 1   = 121 mốc query evaluation
600s / 60s + 1  = 11 mốc query evaluation
~~~

Số points có thể ít hơn nếu một mốc evaluation không có series phù hợp. Thay step ảnh hưởng **query workload và response resolution**, không đổi scrape cadence 10s/30s hay samples đã ghi. Không suy CPU giảm chính xác 11 lần: query engine có overhead và caching/chunk reuse.

### 14.13. Bước F — Tăng series có giới hạn

Trong file `compose.yaml` **của lab**, đổi `SERIES_COUNT: "120"` thành `"480"` cho **exporter-fast**, giữ exporter-slow ở 120. Sau đó:

~~~bash
docker compose up -d --force-recreate exporter-fast
~~~

Kiểm tra:

~~~promql
scrape_samples_scraped{job="demo-fast"}

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Fast có thêm **360 Gauge series** được scrape mỗi 10s, do đó phần tăng sample throughput xấp xỉ:

\[
360/10=36\ \text{samples/s}.
\]

Con số này chỉ tính 360 Gauges mới; còn Counter/process/self metrics và biến động restart. **Head series không nhất thiết giảm ngay** sau khi bạn hạ `SERIES_COUNT` về 120, do series cũ còn trong Head/TSDB lifecycle.

Để khôi phục baseline, đổi `SERIES_COUNT` của fast về `120` và recreate container. Không dùng label vô hạn để “benchmark” vì có thể làm OOM máy học.

### 14.14. Bước G — Ước lượng network từ Docker stats

Chạy `docker stats --no-stream` ở hai thời điểm cách nhau một khoảng đủ dài, ghi **NET I/O** của containers và tính chênh lệch bytes / số giây. Nếu exporter-fast và exporter-slow có cùng body size, fast tạo nhiều inbound traffic đến Prometheus do scrape thường hơn.

Tuy nhiên:

- NET I/O là counters tổng cho container theo cách Docker thống kê, **không phải tốc độ tức thời chính xác của riêng một job**.
- Kết quả còn có overhead Ethernet/TCP/HTTP, self-scrape và metadata; không cần khớp đơn vị bytes/sample.
- Để đo network bottleneck production, cần metrics của interface, proxy, CNI hoặc cloud network quota.
- Lab không bật remote write; **không được suy ra** egress/capacity của remote backend từ kết quả này.

### 14.15. Bước H — Quan sát compaction và free space

Lab chỉ có vài trăm series và có thể chạy ngắn hơn chu kỳ hình thành block đầu tiên, nên không bắt buộc thấy compaction. Có thể xem logs và các metrics TSDB mà phiên bản Prometheus xuất:

~~~promql
prometheus_tsdb_head_chunks

prometheus_tsdb_head_series

prometheus_tsdb_compactions_failed_total
~~~

`prometheus_tsdb_compactions_failed_total` chỉ có khi phiên bản expose metric này; không phải mọi cài đặt đều có. Để đo **IOPS và p99 disk latency** cần node exporter/storage backend trên một volume phù hợp; không dùng `docker stats BLOCK I/O` (thường là counters tích lũy) làm kết luận về p99 latency.

### 14.16. Dọn lab

~~~bash
docker compose down
~~~

Theo mặc định, named volume `prometheus-data` **không bị xóa**; dữ liệu có thể còn tới retention hoặc lần lab sau. Nếu cần dọn dữ liệu, phải xác nhận đây là **volume lab riêng không có dữ liệu quan trọng**, không áp dụng thao tác xóa volume vào TSDB production.

## 15. Ghi kết quả lab và sử dụng chúng cho capacity plan

### 15.1. Bảng quan sát để người học tự điền

| Lần thử | Fast interval | Slow interval | Fast series | Samples appended/s | Head series | CPU cores | RSS MiB | Query points | WAL size |
| --- | --- | --- | ---: | --- | --- | --- | --- | ---: | --- |
| Baseline | 10s | 30s | 120 | Đo | Đo | Đo | Đo | 121/11 tùy step | Đo |
| Sau tăng fast cardinality | 10s | 30s | 480 | Đo | Đo | Đo | Đo | Giữ step | Đo |
| Sau khôi phục | 10s | 30s | 120 | Đo | Đo | Đo | Đo | Giữ step | Đo |

Chỉ có **query points 121/11** và các chỉ số workload lý thuyết được biết trước. CPU/RAM/WAL thực không điền sẵn vì phụ thuộc host, versions, Go GC, startup time và duration lab.

### 15.2. Những kết luận hợp lệ

- Cùng số series, **scrape cadence ngắn hơn tạo samples/giây cao hơn** nếu targets trả dữ liệu tương tự.
- Tăng số series có thể tăng **append throughput, Head metadata và disk/network workload**, nhưng quan hệ RAM/CPU không đơn giản tuyến tính.
- Rule evaluation interval ảnh hưởng **tần suất tính/ghi recorded metrics**, không thay lịch scrape.
- Query_range step ảnh hưởng **số lần đánh giá và kích thước response**, không tự tạo thêm raw TSDB samples.
- WAL/head chunks/blocks phục vụ ingestion và recovery; phải nhìn workload trong thời gian dài hơn vài phút để đánh giá compaction/retention.

### 15.3. Những kết luận không hợp lệ

- “Prometheus trên laptop dùng 150 MiB nên 1 triệu series cũng chỉ cần 150 MiB.”
- “IOPS bằng BLOCK I/O / số giây đọc từ một lần Docker stats” mà không biết units, time window và device.
- “CPU thấp nên disk chắc chắn đủ.”
- “Head series dưới 1 triệu nghĩa là không cần chia tải.”
- “Remote write bật thì Prometheus không còn cần RAM và local disk.”
- “Bật 2 replicas làm mỗi replica chỉ phải scrape một nửa.”
- “Grafana step 5s sẽ tăng tần suất thu thập raw metrics lên 5s.”

Kết quả lab chỉ dạy **quan hệ nhân quả và kỹ thuật đo**. Capacity production phải benchmark trên môi trường, schema, load, retention, rules và queries **đại diện**.

## 16. Runbook: CPU/RAM/IOPS/mạng bão hòa thì điều tra ra sao?

### 16.1. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Nút nghẽn có thể | Bằng chứng cần xác minh | Cách xử lý ưu tiên |
| --- | --- | --- | --- |
| CPU tăng khi mở dashboard 30d | Query engine / query_range | Active queries, Inspector step/range, duration | Thu hẹp scope, tăng step có kiểm soát, giảm refresh |
| CPU tăng sau thêm metrics | Scrape/parse/ingestion | Samples/scrape, append rate, Head series | Giảm metric families/labels dư tại nguồn |
| CPU tăng định kỳ mỗi vài giờ | Compaction | TSDB logs, disk reads/writes, Head/block state | Capacity I/O/CPU và series; không xóa WAL |
| CPU throttled dù host còn rảnh | Container CPU quota | Cgroup throttling, process CPU/limit | Kiểm tra quota, phân bổ đúng limits |
| RSS tăng không có nhiều samples mới | Churn, query working set, GC/mmap | Head series created, active queries, Go heap | Tách nguồn memory, sửa labels hoặc query limits |
| OOM khi query một ngày | Query result/working set quá lớn | Query limits, logs, series matched, RAM | Giảm query cardinality/range/concurrency |
| Restart Prometheus chậm | WAL replay/Head metadata, disk latency | Startup logs, active series/churn, I/O | Sửa cardinality, disk throughput, shard nếu cần |
| Disk đầy dù retention đã đặt | WAL/head/compaction overhead | Disk tree read-only, filesystem free, logs | Mở rộng disk/khôi phục có kiểm soát |
| WAL viết chậm nhưng CPU thấp | Disk latency/throughput | I/O latency, volume throttling, storage quota | Nâng storage tier, giảm ingest thừa |
| IOPS cao, throughput thấp | Nhiều I/O nhỏ/random | Reads/writes completed/s, average latency | Xem query/chunk cache, storage đặc tính phù hợp |
| Throughput cao nhưng IOPS thấp | Sequential block compaction | Bytes/s, compaction logs, timings | Dự phòng bandwidth và disk space |
| Remote-write pending tăng | Network/receiver/queue | Receiver errors, queue metrics, egress | Khôi phục backend/network, kiểm tra retry |
| Mạng full khi Grafana mở | Query egress | Query points/response size, network egress | Giảm response series/step, query tier |
| `up=0` nhiều targets sau scale | Scrape/network/timeout | Targets UI, scrape duration, network, target discovery | Khôi phục coverage, không chỉ tăng CPU |
| Rule missed iterations | Rule cost hoặc CPU/query/I/O contention | Duration/interval, missed counters, active queries | Tối ưu heavy queries/rules và isolate tải |
| Một shard quá nóng | Target weights lệch | Samples/s, Head series, query load theo shard | Rebalance theo sample/series, không chỉ target count |
| Query toàn cluster thấp hơn trước chia tải | Thiếu shard hoặc missing targets | Expected inventory, query aggregation, remote lag | Sửa fan-out/ownership, SLI numerator/denominator |
| 2 HA replicas gửi cảnh báo trùng | Labels/dedup/Alertmanager topology | External labels, alert identity, routes | Kiểm tra dedup/alert relabeling theo thiết kế |
| Chi phí network tăng sau HA | Hai scrapers gửi remote write cùng dữ liệu | Scrape/remote egress của mỗi replica | Budget replication, dedup downstream phù hợp |

### 16.2. Runbook mười hai bước có thứ tự

1. **Xác nhận ảnh hưởng:** mất metrics, cảnh báo trễ, query timeout, disk full, remote lag, hay chỉ có CPU cao? Ghi timestamp và instance.
2. **Kiểm tra coverage:** expected targets, `up`, scrape duration, target discovery, samples trước/sau metric relabeling.
3. **Đo ingestion:** Head series, samples appended/s, created-series rate, histogram/label growth.
4. **Đo CPU:** `rate(process_cpu_seconds_total)` theo instance, cgroup quota/throttling, node/host CPU contention.
5. **Đo memory:** RSS, Go heap, memory limit, OOM/restarts, query activity và Head series/churn.
6. **Đo disk:** free space/runway, IOPS/read-write throughput, latency, WAL/chunks_head/compaction logs; đọc tệp chỉ ở chế độ an toàn.
7. **Đo network:** scrape ingress, query responses, remote-write queues/retries, network errors và receiver capacity.
8. **Đo rules:** `/rules`, group durations/intervals, missed iterations/failures và recording output coverage.
9. **Đo queries:** `/api/v1/query_range`, active queries, Grafana Inspector, panel refresh, step, scope và output series.
10. **Lập timeline nguyên nhân:** ví dụ query surge xảy ra **trước** rule misses hay disk latency xảy ra trước scrape timeouts?
11. **Thử một thay đổi có kiểm soát:** giảm một dashboard refresh hoặc sửa một metric family/target shard trong canary, so các chỉ số trước/sau.
12. **Khôi phục và học lại:** rollback nếu SLI/alerts mất, cập nhật threshold, runbook, forecast và owner.

Nếu thấy WAL corruption, đừng tự xóa WAL/blocks. Bảo toàn dữ liệu có thể, đọc logs/version và chuyển sang quy trình phục hồi TSDB chính thức. Một thao tác dọn “cho nhanh” có thể biến sự cố performance thành sự cố mất dữ liệu dài hạn.

### 16.3. Một phép thử giả thuyết có tính kiểm chứng

**Giả thuyết:** Grafana dashboard 30 ngày là nguồn chính làm rule misses tăng.

Thử ở môi trường/canary phù hợp:

1. Chốt window quan sát baseline 15–30 phút, ghi query QPS, rule group duration, CPU, Head append rate.
2. Giảm refresh hoặc giới hạn time range/step trên **một dashboard được xác định**.
3. So những chỉ số ấy trên khoảng tương tự, cùng traffic profile.
4. Nếu query QPS/CPU giảm và rule misses cũng giảm trong khi ingestion không đổi, giả thuyết được hỗ trợ.
5. Nếu rule misses vẫn tăng theo compaction/WAL I/O, xem disk contention hoặc heavy rules riêng.

Không chỉnh scrape interval và memory limit đồng thời trong cùng phép thử rồi kết luận điều gì đã giúp.

### 16.4. Giai đoạn khẩn cấp và thay đổi lâu dài là hai việc

Khi đang có incident vì Prometheus không thể ingest:

- **Khẩn cấp:** bảo vệ critical alerts, ổn định volume/network, hạn chế expensive ad-hoc queries có kiểm soát, dùng monitoring thay thế.
- **Sau ổn định:** phân tích vì sao growth vượt forecast, sửa label schemas, quy hoạch storage/shards và cập nhật SLO.

Không dùng biện pháp khẩn cấp (ví dụ tạm giảm dashboard query traffic) làm thay thế cho capacity plan nếu Head series vẫn tăng không kiểm soát.

## 17. Đánh đổi về độ tin cậy, bảo mật và chi phí

### 17.1. RTO/RPO là ràng buộc capacity

**RTO** (Recovery Time Objective) là thời gian khôi phục dịch vụ giám sát được chấp nhận; **RPO** (Recovery Point Objective) là mức mất dữ liệu có thể chấp nhận, tùy hệ thống/backup.

Một TSDB đủ nhanh khi đang chạy nhưng **mất 40 phút replay WAL** có thể vi phạm RTO 10 phút. Việc tăng RAM chưa chắc giúp nếu nút nghẽn là disk throughput hoặc hàng triệu series labels cần replay. Có thể cần giảm cardinality, nâng SSD/CPU, backup/restore strategy, HA replicas hoặc sharding phù hợp.

HA và remote storage **không tự đảm bảo zero data loss**. Phải thử failover, queue backlog, remote receiver và query dedup theo kiến trúc cụ thể.

### 17.2. Security của endpoints và dữ liệu ảnh hưởng sizing

- Scrape mTLS/auth và network isolation có thêm CPU/latency nhưng cần thiết nếu hạ tầng yêu cầu.
- Không để Prometheus admin APIs, Alertmanager silence endpoints hay Grafana credentials công khai.
- Không đưa PII/secrets vào metric labels: chúng có thể được lưu nhiều ngày trong TSDB, WAL, remote storage và query results.
- Remote write credentials cần secret manager, rotation và hạn chế network egress đúng scope.
- Query API nên có authentication, rate limits hoặc reverse proxy phù hợp nếu có nhiều tenants; không để một client chạy queries tùy ý gây OOM toàn platform.
- Nếu đo CPU/IO bằng profiler, endpoint profiling là nhạy cảm; chỉ bật/truy cập theo quy trình quản trị.

### 17.3. Bảng chi phí theo cấu trúc

| Hạng mục | Chi phí trực tiếp | Chi phí khó nhìn hơn |
| --- | --- | --- |
| CPU | vCPU/core quota | Thời gian query/rule, throttling và công trực incident |
| RAM | GB memory | OOM, replay kéo dài, chi phí query working set |
| SSD/IOPS | Dung lượng + hiệu năng volume | Compaction overlap, snapshot, IOPS burst throttling |
| Network | Ingress/egress bandwidth | Cross-zone remote write, retry, TLS/proxy |
| HA | Nhân đôi scrape/TSDB trên replicas | Dedup, routing, kiểm thử failover |
| Sharding | Thêm Prometheus nodes/volumes | Target ownership, alerting/query aggregation và on-call |
| Long-term storage | Backend ingest + object storage + query | Retention, downsampling, cross-cluster query, billing |
| Recording rules | Samples ghi thêm theo interval | Rule maintenance, history gaps, khó hiểu nhãn/đơn vị |

**Đơn giá cloud/vm/volume thay đổi theo provider/khu vực**, nên bài không đưa giá ước lượng có vẻ chính xác nhưng không có dữ liệu đầu vào. Khi lập budget thật, đưa rates từ hợp đồng/cloud bill cùng forecasts đã benchmark vào bảng tính và chạy sensitivity analysis theo +30/+50% traffic.

### 17.4. Không giảm chi phí bằng cách làm mất chỉ báo thiết yếu

Ví dụ một classic histogram có bucket `le="0.3"` để tính request-based latency SLI ≤300ms. Bỏ bucket đó có thể làm không còn khả năng tính chính xác tỷ lệ requests ≤300ms. Nếu cần giảm cardinality, ưu tiên bớt labels không cần hoặc metric families không có consumer, **giữ SLO threshold buckets**.

Tương tự, nếu chia shards và tính error ratio, phải gộp **tổng số lỗi** và **tổng requests** theo cùng population. Trung bình error ratio của hai shards với lưu lượng khác nhau sẽ sai.

## 18. Câu hỏi và bài tập tự kiểm tra

1. Vì sao không có một ngưỡng số series duy nhất buộc mọi Prometheus phải shard?
2. Kể ít nhất năm workloads/tác nhân cùng dùng CPU/RAM/I/O của Prometheus.
3. Phân biệt ngưỡng cảnh báo nội bộ với giới hạn cứng của container hoặc TSDB.
4. Vì sao capacity planning phải đo peak, compaction và incident query đồng thời?
5. Kể bốn kịch bản load cần có trong một capacity review.
6. Với 900 targets scrape 15s, có bao nhiêu scrapes/giây trên trung bình?
7. Với 200 targets × 2.000 samples/target/15s, ước tính samples/giây.
8. Tại sao `scrape_samples_scraped` không tự là “samples/giây”?
9. Nếu metric relabeling bỏ 80% series, tác động lên network/parse có bằng giảm 80% không?
10. Vì sao active series và samples/giây phải đo riêng?
11. Hai workloads có cùng 10.000 samples/s nhưng 50.000 vs 300.000 series, điều gì khác về memory?
12. Series churn tác động tới WAL/replay/Head như thế nào?
13. Classic histogram có 12 finite buckets và 500 label combinations tạo khoảng bao nhiêu series?
14. Vì sao bỏ bucket cần cho SLO là biện pháp tối ưu rủi ro?
15. `rate(process_cpu_seconds_total[5m])=3.5` có nghĩa gì?
16. Nếu container quota 8 cores và process dùng 3,5 cores, tỷ lệ trên quota là bao nhiêu?
17. Vì sao không nhân toàn bộ baseline CPU với tỷ lệ tăng samples/s để sizing?
18. CPU trung bình 40% có đủ chứng minh không cần chia tải không?
19. Phân biệt RSS và Go heap; vì sao page cache/mmap quan trọng?
20. Giải thích tại sao RAM của Prometheus không bằng số samples × 8 bytes.
21. Nếu Head series tăng cùng số series được tạo mỗi giây nhưng sample rate ổn, nghi vấn gì?
22. Tại sao query_range lớn có thể làm OOM ngay khi Head series không đổi?
23. So IOPS, throughput và latency; có thể có IOPS thấp nhưng throughput cao không?
24. 5.000 writes/s × 4 KiB/write tương đương bao nhiêu MiB/s?
25. WAL, chunks và compaction tạo các kiểu I/O khác nhau ra sao?
26. Vì sao `rate(node_disk_write_time_seconds_total)/rate(node_disk_writes_completed_total)` không phải p99 latency?
27. Vì sao một lần đo disk busy 50% không bảo đảm I/O tail latency tốt?
28. Tại sao compaction cần không gian trống ngay cả khi retention.size đã đặt?
29. Với 600 targets × 160 KiB/scrape /15s, băng thông ingress raw payload là bao nhiêu MiB/s?
30. Vì sao samples/s ×8 bytes không thể dùng để ước lượng băng thông scrape chính xác?
31. Remote write có tự giảm Head series/samples creation của sender không?
32. Điều gì xảy ra với network/queue khi remote backend hồi phục sau một outage?
33. Query_range trả 1.000 series ×1.000 points, có thể ảnh hưởng tài nguyên nào?
34. Với 60.000 samples/s và retention 15 ngày, số samples lịch sử là bao nhiêu?
35. Nếu compressed data giả định 1,5–3 bytes/sample, dung lượng sample chunks 15 ngày ở câu 34 là bao nhiêu GB decimal?
36. Vì sao kết quả câu 35 không phải dung lượng volume cần mua?
37. Disk còn 80 GiB và tăng ròng 8 GiB/ngày, runway thô bao lâu?
38. Tại sao runway tính từ một ngày có compaction không thể tin tuyệt đối?
39. Khi CPU peak 6/10 cores và tăng 1,5 cores mỗi quý, sau hai quý còn bao nhiêu headroom trước buffer?
40. Nêu ba tín hiệu cho thấy phải xử lý ngay dù CPU trung bình dưới 60%.
41. Khi nào tăng CPU/RAM cho một Prometheus đơn là hợp lý?
42. Khi nào nên shard theo targets, và tại sao phân bố theo số targets đơn thuần dễ lệch tải?
43. `hashmod` ở target relabeling giải quyết điều gì?
44. Một shard và một HA replica khác nhau thế nào?
45. Vì sao thêm HA replica không chia đôi ingestion load của replica ban đầu?
46. Một alert SLI toàn cluster cần làm gì sau khi chia dữ liệu qua ba shards?
47. Khi ingestion ổn nhưng dashboard 30 ngày làm rules chậm, nên ưu tiên target shard hay query isolation?
48. Remote/long-term storage giải quyết vấn đề retention gì, và thêm chi phí nào?
49. Trong lab, fast và slow có 120 Gauge series, cadence 10s/30s: mẫu/phút từ Gauges lần lượt bao nhiêu?
50. Trong lab, tổng RPS và error ratio lý thuyết là bao nhiêu?
51. Khi tăng fast `SERIES_COUNT` từ 120 lên 480, lượng Gauge samples/s mới tăng xấp xỉ bao nhiêu?
52. Query 10 phút với step 5s và 60s cho lần lượt bao nhiêu mốc inclusive?
53. Vì sao không thể kết luận cấu hình máy production từ Docker stats trên lab vài trăm series?
54. Kể ba thao tác nguy hiểm cần tránh trong sự cố disk full/WAL corruption.
55. Lập checklist trước khi phê duyệt chuyển một Prometheus đơn thành hai shards có HA.

**Đáp án định hướng:**

- (1) Khác label schema, churn, query, rules, storage và SLO. (2) Scrape/parse, Head ingest, WAL/chunks, compaction, rule evaluation, query API, remote write. (3) Chính sách cảnh báo vs quota/hard limit.
- (4) Chúng tranh CPU/RAM/I/O cùng lúc. (5) Baseline, growth, peak/incident và failure/failover. (6) `900/15=60` scrapes/s.
- (7) `200×2000/15≈26.667` samples/s. (8) Nó là Gauge về lần scrape gần nhất. (9) Không, payload vẫn được sinh/tải/parse.
- (10) Memory/index phụ thuộc series, throughput phụ thuộc samples. (11) Workload 300k series có nhiều Head/index metadata hơn dù throughput bằng nhau.
- (12) Series identities liên tục tạo mới, tăng WAL metadata, Head pressure và replay. (13) `500×(12+3)=7.500` series.
- (14) Mất khả năng tính SLI tại threshold. (15) Process dùng ≈3,5 cores CPU trung bình. (16) `3,5/8=43,75%`.
- (17) CPU còn query/rules/compaction, quan hệ có thể phi tuyến. (18) Không, disk/RAM/query/peak/failover vẫn có thể bão hòa.
- (19) RSS là resident process memory, heap chỉ là phần do Go quản lý; mmap/cache/cgroup khác. (20) Series metadata/index/chunks/working set/GC lớn hơn kích thước float.
- (21) Cardinality/churn do label mới. (22) Query tải nhiều vectors/matrices trong RAM. (23) Có: ghi/đọc I/O lớn tuần tự.
- (24) `5000×4/1024≈19,53 MiB/s`. (25) WAL append, chunk read/write, compaction read+write blocks. (26) Là average latency.
- (27) NVMe/network storage có queues/quotas và tail latency khác busy. (28) Block mới tạm tồn tại song song với block cũ, Head/WAL cũng cần chỗ.
- (29) `600×160/15/1024=6,25 MiB/s`. (30) Wire format lặp metric names/labels, framing/compression. (31) Không.
- (32) Backlog/retries và egress có thể cao hơn bình thường lúc catch-up. (33) CPU serialize, RAM, network, browser, query I/O.
- (34) `60.000×86.400×15=77,76 tỷ samples`. (35) `116,64–233,28 GB` (decimal). (36) Chưa tính index, WAL, Head mmap chunks, compaction, free buffer.
- (37) `80/8=10 ngày`. (38) Disk dùng dạng răng cưa và retention/compaction tạo sai khác. (39) Nhu cầu≈9 cores, còn 1 core trước buffer.
- (40) OOM, WAL write failure/disk full, missed critical alert evaluations/scrape outages. (41) Workload có giới hạn, benchmark xác nhận máy lớn còn đủ RTO/headroom.
- (42) Khi Head/ingest quá lớn; mỗi target có sample count/series khác nhau. (43) Chia deterministic targets theo hash/modulus.
- (44) Shard scrape các tập khác nhau; HA replicas scrape cùng tập với TSDB riêng. (45) Replication nhân đôi, không phân chia.
- (46) Gộp raw numerator/denominator đủ phạm vi và dedup replicas. (47) Query isolation/tuning trước, không mặc định target shard.
- (48) Giữ/truy vấn lịch sử dài hơn và tổng hợp nhiều shards, thêm queue/network/backend cost. (49) Fast 720, slow 240 Gauge samples/phút.
- (50) Tổng `(36+52)/5=17,6 RPS`, error ratio `3/88≈3,409%`. (51) `(480−120)/10=36` samples/s.
- (52) `600/5+1=121` và `600/60+1=11` mốc. (53) Khác series/churn/IOPS/query/rules/compaction/peak.
- (54) Không xóa/sửa WAL, chunks_head, blocks/lock của live TSDB. (55) Expected target inventory, load distribution, rules ownership, cross-shard SLI, HA dedup, query tier, recovery, budget và rollback.

## 19. Checklist capacity planning và quyết định chia tải

### 19.1. Trước khi lập sizing

- [ ] Ghi rõ SLO: scrape coverage, alert timeliness, query latency, retention và RTO/RPO.
- [ ] Có inventory targets và metric family consumers; không chỉ dựa vào `up` đang hiện.
- [ ] Đo baseline/peak/growth/failover với cùng định nghĩa time range và units.
- [ ] Tách samples/s, active Head series, series created/s và churn.
- [ ] Kiểm tra classic histogram buckets và labels có tăng cardinality bất ngờ không.
- [ ] Xác định query/API clients, Grafana refresh, step, Max data points và recording rules.
- [ ] Ghi bản Prometheus, feature flags và cấu hình scrape/TSDB/query limits thực tế.

### 19.2. CPU và memory

- [ ] CPU được đo bằng cores sử dụng và đối chiếu **quota/limit thực**, không gọi `rate(process_cpu_seconds_total)` là CPU%.
- [ ] Có baseline CPU khi chỉ ingest và peak CPU khi query/rules/compaction chồng nhau.
- [ ] Theo dõi CPU throttling, query timeouts và missed rule iterations.
- [ ] Đo process RSS, Go heap, container/cgroup usage, OOM/restarts.
- [ ] Tính headroom khi labels cũ/mới cùng tồn tại sau deployment, và khi WAL replay.
- [ ] Hệ số memory/series là **số đo cục bộ**, không phải hằng số áp cho mọi workload.

### 19.3. IOPS, disk và network

- [ ] Xác định đúng volume → host/device/backend, tránh đọc metrics nhầm ổ.
- [ ] Đo IOPS, bytes/s và I/O latency; không suy p99 từ average.
- [ ] Có disk headroom cho WAL, Head chunks, compaction overlap và short-term growth.
- [ ] Retention/time/size và nhu cầu SLO dài hạn đã được review.
- [ ] Đo raw scrape bytes/s, network interface errors và egress query responses.
- [ ] Nếu remote write, đo pending queue, retries, receiver rate limit và catch-up.
- [ ] Có backup/snapshot/restore đúng quy trình; không xóa live WAL/blocks để giảm disk.

### 19.4. Quyết định scale up hay chia tải

- [ ] Có phép thử baseline/growth/peak/replay trên dataset và rules đại diện.
- [ ] Đã tối ưu nhãn động, metric families dư, query scope và dashboard refresh.
- [ ] Scale-up đã được benchmark; ghi giới hạn về chi phí, RTO và blast radius.
- [ ] Nếu shard, có thuật toán ownership ổn định và đã kiểm tra phân bố theo **samples/s và active series**.
- [ ] Có query aggregation cho metrics toàn cụm; không tính sai request-based SLI/ratio.
- [ ] HA và shard được thiết kế riêng, không coi một thứ thay thế thứ kia.
- [ ] Alert labels/routing/dedup được kiểm chứng trong topology mới.
- [ ] Remote backend/retention được kiểm chứng end-to-end, không giả định sender hết local burden.
- [ ] Có migration canary và rollback cho targets, rules, dashboards, remote write, Alertmanager.

### 19.5. Sau migration hoặc nâng tài nguyên

- [ ] Đo lại Head series, append rate, CPU/RAM, IOPS, disk free và network theo từng shard.
- [ ] Xác minh đủ expected targets, không có scrape gap/double-count ngoài HA plan.
- [ ] Query p95/p99 và rule evaluations đạt SLO ở giờ cao điểm.
- [ ] Một shard/replica bị dừng theo bài test không phá availability cam kết.
- [ ] WAL replay/restore đủ nhanh và được kiểm tra trên bản sao an toàn.
- [ ] Báo cáo capacity có owner, ngưỡng alert và thời điểm review tiếp theo.

## 20. Tài liệu tham khảo chính thức và kết luận

Các metrics tự giám sát, giới hạn query, storage và cơ chế remote write có thể thay đổi theo **phiên bản Prometheus, node exporter, cAdvisor và backend triển khai**. Cần xác minh trên hệ thống thật trước khi dùng công thức/alerts như một quy chuẩn:

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB, WAL, block compaction, retention và snapshot.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape intervals, target/metric relabeling, limits.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — thiết kế labels hữu hạn và đơn vị metric.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/) — loại metric, thiết kế nhãn và giới hạn cardinality.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — query vectors, range selectors, evaluation step.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase` và histogram functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — aggregation, label matching và `topk`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `query`, `query_range`, query limits/error/warnings.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — group intervals, recorded samples và evaluation health.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — alert evaluation, `for`, labels và annotations.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — queue capacity, shards, memory/network và backlog.
- [Prometheus — Server flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) — query concurrency, sample limits, retention flags.
- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — patterns aggregation/federation đa Prometheus.
- [Prometheus — node_exporter](https://github.com/prometheus/node_exporter) — disk, filesystem, network và host-level metrics.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — cấu hình datasource và query editor.
- [Grafana — Query Inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/inspect-query/) — query nội suy, step, duration và response.

**Kết luận:** Quy hoạch hiệu năng Prometheus không phải bài toán “bao nhiêu targets thì cần bao nhiêu RAM”. Hãy đo **samples/s + active series + series churn**, quan sát **CPU cores, RSS/cgroup memory, disk IOPS/throughput/latency, network ingress/egress** và đánh giá chúng cùng **rule/query/compaction peaks**. Dùng retention và growth forecasts để tính disk runway, benchmark RTO/replay, rồi đặt ngưỡng nội bộ dựa trên **SLO và headroom đã đo**. Khi không còn đủ headroom sau tối ưu, **shard theo targets để chia ingestion**, **tách query workload khi truy vấn là nút nghẽn**, **dùng remote/long-term storage cho lịch sử** và **bổ sung HA riêng cho availability**. Bất kỳ thay đổi nào cũng phải giữ đúng dữ liệu, alerting và khả năng phục hồi — không đánh đổi độ tin cậy giám sát chỉ để CPU graph đẹp hơn.
