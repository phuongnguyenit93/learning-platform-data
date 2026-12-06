# Lựa chọn chu kỳ scrape theo độ cần thiết và ngân sách tài nguyên

Một hệ thống có 800 API pods, mỗi pod xuất 1.500 time series. Có người đề xuất giảm <code>scrape_interval</code> từ 30 giây xuống 5 giây để dashboard Grafana “thời gian thực” hơn và alert phát hiện lỗi nhanh hơn. Thoạt nghe hợp lý: lấy metrics dày hơn thì đường biểu diễn có nhiều điểm hơn. Nhưng với cùng 1,2 triệu time series, thay đổi này làm số samples cần ingest từ khoảng **40.000 lên 240.000 samples/giây** — tăng sáu lần, chưa kể số HTTP requests, network traffic, chi phí exporter, WAL/TSDB, remote write và truy vấn trên dữ liệu dày hơn. Nếu exporter phản hồi mất 8 giây, <code>scrape_interval: 5s</code> còn không đủ khoảng thời gian để chờ scrape hoàn tất.

Mặt khác, đặt mọi job thành 5 phút để “tiết kiệm tài nguyên” có thể khiến một lỗi chỉ kéo dài 45 giây không bao giờ xuất hiện trong snapshot Gauge, làm <code>rate(...[1m])</code> không có đủ samples và khiến cảnh báo phát hiện sự cố quá muộn. Vì vậy, **scrape interval là quyết định về độ cần thiết của phép quan sát và ngân sách hệ thống, không chỉ là một con số tối ưu CPU**.

Trong chương **Hiệu năng** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài học này trình bày cách chọn chu kỳ scrape cho các nhóm workloads, tính chi phí, đo trạng thái thật, phối hợp với service discovery, labels, recording/alerting rules, PromQL, Grafana và TSDB. Mọi con số cấu hình chỉ mang tính ví dụ; cần benchmark theo hệ thống thực.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích <code>scrape_interval</code>, <code>scrape_timeout</code>, <code>evaluation_interval</code>, range selector và HTTP query_range <code>step</code> mà không nhầm chức năng.
2. Mô hình hóa chi phí theo **targets × series/target ÷ interval**, phân biệt samples/giây, HTTP requests/giây, network bytes và disk.
3. Đánh giá ảnh hưởng lên **Counter, Gauge, classic/native histogram**, sự cố ngắn, reset và độ phân giải dữ liệu.
4. Chọn interval theo mục tiêu **time-to-detect**, độ biến thiên metric và tần suất cần điều tra, không chọn một giá trị cho mọi nhóm job.
5. Viết Prometheus YAML có global default và override per-job với timeout hợp lệ.
6. Hiểu tại sao scrape nhanh hơn không đồng nghĩa alert hay dashboard nhanh tương ứng.
7. Chọn PromQL rate window có đủ samples, tránh dùng <code>rate(...[1m])</code> cho job chỉ scrape mỗi 2 phút.
8. Cấu hình và giải thích <code>$__rate_interval</code> của Grafana khi một datasource có nhiều scrape intervals.
9. Quan sát <code>up</code>, <code>scrape_duration_seconds</code>, <code>scrape_samples_scraped</code>, <code>scrape_samples_post_metric_relabeling</code> và self-metrics Prometheus.
10. Phân biệt lỗi scrape timeout, mất target, thiếu series, nhãn thay đổi, No data và scrape thưa.
11. Đưa ra quy trình thay đổi interval có baseline, capacity sizing, validation, canary, rollback và kiểm chứng sau rollout.
12. Biết khi nào nên **giảm cardinality hoặc số targets** thay vì chỉ kéo dài scrape interval.

## 2. Scrape interval là gì?

Prometheus dùng mô hình **pull**: theo lịch, nó gửi HTTP request đến metrics endpoint của target (thường là <code>/metrics</code>), parse exposition format và ghi samples vào TSDB. <code>scrape_interval</code> quy định **khoảng cách lịch dự kiến giữa các lần scrape của mỗi target**.

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
~~~

Với cấu hình trên, Prometheus sẽ lên lịch scrape mỗi target theo nhịp khoảng 30 giây. Các targets không nhất thiết cùng được scrape ở một giây duy nhất; scheduler có thể phân tán pha để tránh tạo thundering herd. Network delay, exporter latency, timeout, lịch hệ thống và tải server có thể khiến các samples không cách nhau **chính xác** 30,000 giây.

| Khái niệm | Vai trò |
|---|---|
| <code>scrape_interval</code> | Khoảng thời gian dự kiến giữa hai lần Prometheus thu metrics của **một target** |
| <code>scrape_timeout</code> | Thời gian tối đa cho một lần scrape; **không được lớn hơn** interval |
| <code>evaluation_interval</code> | Nhịp mặc định đánh giá recording/alerting rule groups |
| <code>metric[5m]</code> | Cửa sổ raw samples phía sau **mỗi lần evaluation** của range-vector selector |
| <code>query_range step=1m</code> | Khoảng cách những mốc PromQL được evaluate khi client hỏi dữ liệu lịch sử |
| Grafana refresh <code>30s</code> | Tần suất panel gửi query lại; **không** khiến target scrape dày hơn |

Theo tài liệu cấu hình Prometheus hiện hành, mặc định khi không đặt là **<code>scrape_interval: 1m</code>** và **<code>scrape_timeout: 10s</code>**. Một số charts/operator deployment đổi mặc định nên phải kiểm tra **giá trị hiệu lực** trên chính server. Đừng suy rằng Grafana dùng mặc định 15 giây thì Prometheus chắc chắn đang scrape 15 giây.

## 3. Chuỗi tác động của một thay đổi interval

~~~mermaid
flowchart LR
    C["Chọn scrape_interval"] --> E["HTTP requests / exporter load"]
    C --> N["Network bytes / parsing"]
    C --> S["Samples/giây vào TSDB"]
    S --> W["WAL / head / blocks / disk"]
    S --> R["Remote write nếu cấu hình"]
    C --> F["Độ phân giải raw samples"]
    F --> Q["PromQL rate/window / Grafana"]
    F --> A["Alert time-to-detect"]
    E --> T["Scrape duration / timeout / up"]
    T --> A
~~~

Một interval **ngắn hơn** có thể tạo nhiều mẫu và phản ánh các biến động Gauge tốt hơn, nhưng cũng tăng số requests, parsing, bytes và áp lực lưu trữ. Một interval **dài hơn** giảm tải ingestion nhưng khiến dữ liệu thưa, mô tả kém các biến động ngắn và có thể làm chậm phát hiện sự cố.

Không có kết luận “interval càng ngắn càng tốt”. Cần nhìn **hai mục tiêu cạnh tranh**:

- **Giá trị quan sát:** độ phân giải đủ để nhận diện những sự cố cần xử lý, đáp ứng yêu cầu SLO và điều tra.
- **Ngân sách tài nguyên:** exporter có thể trả lời kịp; Prometheus có CPU/RAM/network/TSDB; remote storage và Grafana chịu được tổng tải.

## 4. Mô hình chi phí tối thiểu: targets và series

Cho một nhóm job có:

~~~text
N = số targets đang được scrape
S = số time series được ghi trung bình từ mỗi target tại mỗi scrape
I = scrape interval, tính bằng giây
B = số bytes HTTP response của mỗi target tại một scrape (trung bình)
~~~

Ước lượng ở trạng thái ổn định:

~~~text
Scrape requests/giây ≈ N / I
Samples được ingest/giây ≈ N × S / I
Network response bytes/giây ≈ N × B / I
~~~

Trong nhiều jobs:

~~~text
Total requests/giây ≈ Σ (N_job / I_job)
Total samples/giây ≈ Σ (N_job × S_job / I_job)
Total response bytes/giây ≈ Σ (N_job × B_job / I_job)
~~~

Các công thức **giả định** số targets/series và kích thước response ổn định, scrape thành công, mọi series có sample tại mỗi scrape. Thực tế còn có metrics tự sinh, dropped samples, staleness, recording rules, remote write receiver, native histograms, retries/network overhead và churn. Dùng công thức để **đặt giả thuyết và sizing**, sau đó kiểm chứng bằng đo thực tế.

### Ví dụ 800 pods, mỗi pod 1.500 series

~~~text
Active raw series = 800 × 1.500 = 1.200.000 series
~~~

| Scrape interval | HTTP requests/s | Samples/s ước lượng | So với 30s |
|---|---:|---:|---:|
| 5s | 160 | 240.000 | 6× |
| 10s | 80 | 120.000 | 3× |
| 15s | 53,3 | 80.000 | 2× |
| 30s | 26,7 | 40.000 | 1× |
| 60s | 13,3 | 20.000 | 0,5× |
| 120s | 6,7 | 10.000 | 0,25× |

Nếu đổi từ 30s thành 5s, **số samples tăng sáu lần nhưng số active series không giảm**. Head series cardinality vẫn khoảng 1,2 triệu ở thời điểm ổn định, và workload tạo/đánh chỉ mục theo series có thể tiếp tục rất nặng dù bạn thay interval.

## 5. Dung lượng TSDB: mẫu dày làm tăng dung lượng như thế nào?

Theo mô hình sizing TSDB:

~~~text
sample_bytes_nén ≈ samples/giây × retention_seconds × bytes/sample
~~~

Giả sử 40.000 samples/giây, retention 15 ngày và 1,5 bytes/sample (giá trị **giả định** phục vụ phép tính):

~~~text
15 × 86.400 = 1.296.000 giây
40.000 × 1.296.000 = 51.840.000.000 samples
51,84 tỷ × 1,5 = 77,76 tỷ bytes ≈ 72,4 GiB sample bytes
~~~

Nếu giảm interval từ 30s xuống 5s, ước lượng phần sample bytes có thể tăng từ **~72,4 GiB lên ~434,5 GiB** trong cùng 15 ngày, **chưa tính** index, head, WAL, compaction buffer, series churn, snapshots và filesystem overhead. Đây không phải dự báo tổng PVC hoặc lời hứa compression rate cố định; cần đo thật.

Tài liệu Prometheus nhấn mạnh: **giảm số series thường hiệu quả hơn kéo dài interval** đối với lưu trữ vì chi phí quản lý series và index có thể lớn; hơn nữa những nhãn cardinality cao còn làm tăng RAM/query CPU.

## 6. Những chi phí ngoài TSDB không được bỏ quên

| Tài nguyên | Vì sao interval ngắn hơn làm tăng tải? | Cách đo |
|---|---|---|
| Exporter CPU | Phải thu thập/serialize metrics thường xuyên hơn | Application/exporter CPU + scrape duration |
| HTTP network | Gửi request/response thường xuyên hơn | Bytes/s, request rates, response sizes |
| TLS/network overhead | Kết nối, handshake/headers, request scheduling | Network telemetry, connection metrics |
| Parsing/labels | Prometheus parse và kiểm soát labels/samples nhiều lần | Prometheus CPU, append rate |
| TSDB WAL | Nhiều samples ghi ra WAL/chunks theo thời gian | Disk I/O, WAL/head metrics |
| Local disk | Nhiều samples cho cùng retention | Bytes/disk free theo thời gian |
| Remote write | Hàng đợi thêm samples và outbound bytes | Remote write queue/backlog/retries |
| Query CPU | Query một khoảng lịch sử có nhiều raw samples hơn | Query duration, active queries |
| Service discovery | Số targets động ảnh hưởng việc cần lên lịch scrape | Active/dropped targets và target churn |
| Observability của chính Prometheus | Scrape backlog/timeout, OOM nếu tổng tải vượt khả năng | Prometheus self-metrics, logs |

Đổi interval chỉ xử lý **tần suất**. Nó không xử lý một exporter có metric <code>http_requests_total{user_id="..."}</code> sinh hàng triệu labelsets; trong trường hợp này, cần sửa instrumentation/cardinality trước.

## 7. Chọn độ phân giải theo loại metric

Scrape định kỳ không có tính chất giống event tracing. Nó là việc đọc **một snapshot hoặc giá trị tích lũy** tại những timestamps có sẵn.

| Metric type | Scrape thưa có thể mất gì? | Ghi chú |
|---|---|---|
| **Gauge**: CPU %, memory, queue depth | Có thể bỏ lỡ spike ngắn xuất hiện rồi biến mất giữa hai lần scrape | Nếu cần phản ứng 10 giây, scrape 60 giây thường không đủ |
| **Counter**: requests_total, errors_total | Số events đã tăng tích lũy thường vẫn phản ánh qua hai samples, nhưng **không biết chính xác** event xảy ra lúc nào; nhiều resets giữa scrapes có thể làm mất increments | Với <code>rate()</code>, cần ít nhất hai raw samples trong cửa sổ |
| **Classic histogram** | Bucket counters tích lũy không bỏ event được instrument đúng, nhưng **độ phân giải thời gian** của thay đổi phân phối bị giảm | Buckets có nhiều time series; cardinality cần đo |
| **Native histogram** | Histogram samples có phân phối tích lũy, nhưng thời điểm scrape vẫn giới hạn mức chi tiết thời gian | Chi phí/khả năng tương thích tùy version và schema |
| **Summary quantiles** | Quantiles từ cửa sổ nội bộ của exporter có thể thay đổi/mất giữa scrapes; khó aggregate qua instances | Không dùng như thay thế trực tiếp histogram khi cần p95 toàn service |
| **Timestamps/age gauges** | Giá trị timestamp được xuất ra có thể giúp tính tuổi sự kiện giữa những lần scrape | Vẫn cần sample có mặt và lookback hợp lệ |

**Ví dụ:** Gauge <code>queue_depth</code> đạt 1.000 trong 20 giây giữa hai lần scrape mỗi phút, rồi trở về 0. Prometheus có thể **không có sample nào mang giá trị 1.000**. Nhưng Counter <code>queue_processed_total</code> tăng 1.000 trong 20 giây ấy vẫn có thể thể hiện tổng mức tăng ở lần scrape sau, miễn là nó không reset và vẫn được scrape thành công. Dẫu vậy, từ hai Counter samples cách nhau một phút **không biết** toàn bộ 1.000 events xảy ra trong 20 giây nào.

## 8. Scrape interval không quyết định chính xác “thời gian thực”

Một target scrape mỗi 15 giây **không** đồng nghĩa panel Grafana sẽ cập nhật 15 giây, hoặc người trực chắc chắn biết lỗi trong tối đa 15 giây:

~~~text
Tín hiệu thay đổi trong ứng dụng
   ↓ cập nhật metric phía exporter
Đợi đến lần scrape theo lịch
   ↓ HTTP request/response; timeout/retries tùy tình huống
Raw sample xuất hiện trong Prometheus TSDB
   ↓ Grafana refresh / rule group evaluation
PromQL query có điều kiện vi phạm
   ↓ alert for (nếu có)
Alert Firing và được chuyển tới Alertmanager
   ↓ group_wait/routing/network
Notification tới người trực
~~~

Các độ trễ này **không trùng nhau**. Tăng tần suất scrape chỉ tác động một phần trong pipeline, có thể không cải thiện alert nếu <code>for: 15m</code> và cửa sổ <code>rate(...[10m])</code> mới là nguồn trì hoãn chính.

## 9. Nhu cầu phát hiện sự cố quyết định interval

Trước khi chọn số giây, hãy trả lời:

1. Sự cố ngắn nhất **cần** được phát hiện là bao lâu?
2. Tín hiệu là Gauge hay Counter/histogram tích lũy?
3. Alert thật sự hành động ở cấp pod, service, cluster hay hệ thống batch?
4. SLO và error budget cần bao nhiêu mẫu để phân biệt lỗi thật với nhiễu?
5. Độ trễ từ scrape đến rule evaluation và Alertmanager là bao nhiêu?
6. Có cần graph drill-down tới 15 giây, hay 1 phút là đủ?
7. Exporter mất bao lâu để trả response ở p95/p99?
8. Số targets/series, nhãn, histogram buckets và retention đã được sizing?

Một sự cố **20 giây** trên Gauge có thể bị bỏ lỡ với interval **60 giây**, nhưng không có nghĩa mọi job đều cần **5 giây**. Một job kiểm tra health của thanh toán có thể cần độ phân giải cao; một node inventory Gauge thay đổi chậm có thể dùng interval dài hơn.

### Bảng phân tầng gợi ý để bắt đầu benchmark

| Nhóm mục đích | Interval thử nghiệm ban đầu | Cần đánh giá thêm |
|---|---|---|
| Critical API SLI, nhiều requests | 10–15s hoặc 30s | SLO, tải exporter, alerting, histogram và capacity |
| API thông thường | 15–30s | Nhu cầu phản ứng, scrape duration, sample volume |
| Node/system metrics | 30–60s | CPU/Gauge spikes, autoscaling và hạ tầng |
| Batch jobs / metrics thay đổi chậm | 1–5m | Job hoàn tất giữa lần scrape, Pushgateway/Push vs pull phù hợp |
| Metadata ít thay đổi | 2–5m hoặc thiết kế thu thập khác | Tránh scrape quá nhiều series gần như tĩnh |
| Blackbox probe phát hiện outage | 15–30s nếu SLO yêu cầu | Probe timeout, số destinations, network load |

**Đây không phải mặc định bắt buộc của Prometheus hay khuyến nghị SLO chuẩn ngành.** Đầu tiên cần chọn **độ phân giải đáp ứng yêu cầu vận hành**, sau đó kiểm chứng budget. Nếu một alert phải phát hiện lỗi sau 30 giây, cấu hình đo và rule/notification cần thiết kế toàn chuỗi; không chỉ đặt <code>scrape_interval: 15s</code>.

## 10. Không chọn một interval cho tất cả jobs

Prometheus cho phép cấu hình global default và **override ở cấp <code>scrape_config</code>** cho từng job. Nếu có nhiều nhóm target với nhu cầu khác nhau, chia jobs để mỗi nhóm được scrape theo lịch phù hợp.

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  # API quan trọng cần độ phân giải cao.
  - job_name: "checkout-api"
    scrape_interval: 15s
    scrape_timeout: 5s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["checkout-a:8080", "checkout-b:8080"]

  # Node metrics thay đổi với tốc độ vừa phải.
  - job_name: "node"
    scrape_interval: 30s
    scrape_timeout: 8s
    static_configs:
      - targets: ["node-a:9100", "node-b:9100"]

  # Collector đắt, chỉ cần trend dài hạn.
  - job_name: "inventory-exporter"
    scrape_interval: 2m
    scrape_timeout: 20s
    static_configs:
      - targets: ["inventory-exporter:9200"]
~~~

**Lưu ý:** mỗi job/target có thể có overrides qua service discovery/Operator tùy phiên bản và kiến trúc. Trong ví dụ YAML cơ bản, <code>scrape_interval</code> là trường của job; không có cách chuẩn để đặt <code>scrape_interval: 5s</code> cho riêng **một tên metric** ngay bên trong cùng <code>scrape_config</code>.

Nếu một endpoint <code>/metrics</code> xuất 1.000 metrics, scrape interval của job ảnh hưởng **toàn bộ endpoint**. Muốn lấy một số metrics rất nhanh nhưng số khác rất chậm, cân nhắc tách instrumentation endpoints/collectors hoặc jobs hợp lý và kiểm tra chi phí, không assume Prometheus tự chia tần suất theo metric name.

## 11. Scrape timeout: ràng buộc cứng và trade-off

Theo cấu hình Prometheus, <code>scrape_timeout</code> **không được lớn hơn <code>scrape_interval</code>**. Mặc định timeout 10s, interval 1m; khi giảm interval xuống 5s bạn **phải điều chỉnh timeout** nếu nó vẫn 10s.

~~~yaml
# Ví dụ sai: timeout lớn hơn interval.
scrape_configs:
  - job_name: "bad-job"
    scrape_interval: 5s
    scrape_timeout: 10s
    static_configs:
      - targets: ["host:9090"]
~~~

~~~yaml
# Ví dụ đúng về quan hệ interval/timeout, chưa bảo đảm đủ hiệu năng thực tế.
scrape_configs:
  - job_name: "fast-job"
    scrape_interval: 5s
    scrape_timeout: 3s
    static_configs:
      - targets: ["host:9090"]
~~~

Nếu exporter thường mất 4 giây để trả response, timeout 3 giây sẽ làm nhiều scrapes **thất bại**, khiến <code>up=0</code> và tạo gaps. Cách đúng có thể là tối ưu collector, caching tại exporter, tách metric nặng sang một job thưa, hoặc **không dùng 5s** cho target ấy.

**Không cần đặt timeout bằng đúng interval**. Một khoảng dự phòng giữa thời gian scrape p95/p99 và interval giúp scheduler/target có thời gian phục hồi và giảm nguy cơ các request kéo dài sát chu kỳ. Nhưng đây là trade-off, không có tỷ lệ timeout/interval chung luôn đúng.

## 12. Thời gian scrape p95/p99 phải quyết định tính khả thi

Một ngưỡng thực dụng: nếu mỗi lần scrape thường mất gần bằng interval thì một sự cố mạng/exporter có thể khiến việc scrape không kịp và hệ thống quan sát chịu áp lực.

~~~text
Job A: scrape interval = 15s, scrape timeout = 5s
       scrape duration p99 = 0,9s  → còn headroom tốt

Job B: scrape interval = 10s, scrape timeout = 8s
       scrape duration p99 = 7,5s  → sát timeout và interval

Job C: scrape interval = 5s, scrape timeout = 3s
       scrape duration p99 = 4s    → nhiều scrapes sẽ timeout
~~~

Các số p99 là **giả định**. Đo bằng target self-metrics, kiểm tra endpoint runtime và tail latency (không chỉ trung bình). Nếu cần 5s scrape nhưng exporter cần 10s để thu thập một số telemetry, nên sửa collector hoặc tách scrape endpoint, **không cố giảm timeout để làm config hợp lệ** rồi chấp nhận mất samples.

## 13. Cửa sổ <code>rate()</code> phải đủ dài so với interval

<code>rate(counter[W])</code> dùng các Counter samples nằm trong cửa sổ thời gian <code>W</code> trước evaluation timestamp. Nó cần **ít nhất hai samples** để tính tốc độ; tuy nhiên **chỉ có hai** là mức tối thiểu cú pháp, không phải tiêu chí tốt về độ ổn định hoặc kháng missing scrapes.

Ước lượng số samples mỗi cửa sổ nếu scrape thành công, ổn định:

~~~text
samples_per_window ≈ W / scrape_interval
~~~

| Job interval | Window <code>[1m]</code> | <code>[5m]</code> | <code>[15m]</code> |
|---|---:|---:|---:|
| 5s | ~12 | ~60 | ~180 |
| 15s | ~4 | ~20 | ~60 |
| 30s | ~2 | ~10 | ~30 |
| 60s | ~1 | ~5 | ~15 |
| 120s | ~0–1 | ~2–3 | ~7–8 |

Đây là số **xấp xỉ**: cửa sổ PromQL sử dụng các biên thời gian và các scrape không hoàn hảo; số samples thực thay đổi theo phase, missed scrape và staleness. Nếu scrape interval 60s mà dùng <code>rate(...[1m])</code>, thường sẽ không có đủ hai raw samples trong đúng cửa sổ đó.

### Nguyên tắc thiết kế cửa sổ ban đầu

Một heuristic hữu ích cho dashboard/alerts là chọn cửa sổ rate đủ chỗ cho **khoảng bốn nhịp scrape trở lên**, và tăng nếu nguồn thường mất một scrape, traffic thấp hoặc Counter thay đổi chậm. Đây không phải yêu cầu bắt buộc của <code>rate</code>; nó là cách tăng độ bền với lệch pha/missing.

~~~promql
# Hợp lý để thử trên job scrape 15s.
rate(http_requests_total{job="checkout-api"}[1m])

# Bền hơn trước nhiễu ngắn, vẫn có ~20 samples nếu scrape 15s.
rate(http_requests_total{job="checkout-api"}[5m])

# Job scrape 2m: [1m] thường không đủ samples.
rate(inventory_operations_total{job="inventory-exporter"}[1m])

# Job scrape 2m: thử 10m để có nhiều điểm hơn.
rate(inventory_operations_total{job="inventory-exporter"}[10m])
~~~

Không hiểu <code>[5m]</code> là “Prometheus scrape mỗi 5 phút”. Nó chỉ là **cửa sổ tính toán** ở mỗi evaluation timestamp; raw samples vẫn được thu theo job interval.

## 14. <code>rate</code>, <code>increase</code> và <code>irate</code>: đánh đổi độ nhiễu

Với Counter <code>http_requests_total</code>:

~~~promql
# Tốc độ requests/giây trung bình trong 5 phút.
sum by (service) (
  rate(http_requests_total{job="checkout-api"}[5m])
)

# Số requests tăng ước lượng trong 5 phút.
sum by (service) (
  increase(http_requests_total{job="checkout-api"}[5m])
)

# Tốc độ theo hai samples cuối, phù hợp quan sát dao động nhanh.
sum by (service) (
  irate(http_requests_total{job="checkout-api"}[5m])
)
~~~

<code>rate()</code> và <code>increase()</code> xử lý Counter reset và extrapolate tới biên cửa sổ nên có thể cho số khác một phép chia đơn giản giữa hai lần scrape. <code>irate()</code> dùng **hai samples cuối** trong cửa sổ; nó có thể phản ánh biến động ngắn tốt hơn trên graph nhưng cũng nhiễu hơn nhiều.

**Với alerting**, tài liệu Prometheus thường khuyên dùng <code>rate()</code> thay vì <code>irate()</code>, vì spike rất ngắn từ <code>irate</code> có thể làm điều kiện chập chờn, reset <code>for</code>. Tăng scrape frequency quá mức rồi alert bằng <code>irate[1m]</code> không phải cách mặc định để nâng độ tin cậy.

**Với Counter ở nhiều instances**, luôn dùng <code>rate</code> **trước** <code>sum</code> để phát hiện reset từng instance:

~~~promql
# Đúng hướng:
sum by (service) (rate(http_requests_total[5m]))
~~~

Không cộng raw Counter qua pods rồi lấy rate của một tổng đã mất thông tin reset.

## 15. Khi scrape thưa, các spike ngắn sẽ ra sao?

Giả sử một Gauge về CPU có diễn biến:

~~~text
12:00:00   25%
12:00:10   25%
12:00:20   95%    ← bắt đầu saturation
12:00:35   95%
12:00:40   25%    ← hồi phục
12:01:00   25%
~~~

| Chu kỳ | Timestamps scrape ví dụ | Có thể quan sát 95%? |
|---|---|---|
| 60s | 12:00:00, 12:01:00 | **Không**, nếu pha scrape như bảng |
| 30s | 12:00:00, 12:00:30, 12:01:00 | **Có**, lấy được một sample 95% |
| 15s | 12:00:00, :15, :30, :45, 12:01:00 | Có thể có một hoặc vài samples trong spike |
| 5s | Nhiều mốc trong 20 giây saturation | Có nhiều cơ hội quan sát diễn biến |

Đây không phải phép bảo đảm theo kiểu “15s luôn thấy mọi spike dài 15s”; scrape scheduler, exporter refresh cadence, failed scrapes và thời gian spike lệch pha đều ảnh hưởng. Nếu cần **không bỏ lỡ bất kỳ sự kiện ngắn nào**, một Gauge được lấy mẫu theo chu kỳ không bảo đảm điều đó; cần bổ sung **event Counter**, log, tracing hoặc event-processing phù hợp.

### Tránh nhầm với Counter histogram

Histogram buckets và Counter cộng dồn có thể ghi nhận **bao nhiêu** HTTP requests/latency observations đã xảy ra giữa hai scrapes, miễn instrument đúng và không mất resets. Tuy vậy, từ hai snapshots cách nhau 60 giây không thể biết một latency spike xảy ra đúng giây nào trong phút đó. SLI theo 1 phút có thể đủ cho một số mục tiêu; SLI theo 10 giây thì không.

## 16. <code>evaluation_interval</code> và <code>for</code> của alert là quyết định riêng

Ví dụ:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
~~~

~~~yaml
groups:
  - name: api-reliability
    interval: 30s
    rules:
      - alert: Api5xxRatioHigh
        expr: |
          (
            sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
            /
            sum by (service) (rate(http_requests_total[5m]))
          ) > 0.05
        for: 5m
        labels:
          severity: warning
~~~

Có **bốn lịch**:

| Lịch | Giá trị | Điều khiển |
|---|---|---|
| Scrape | 15s | Thu raw Counter samples |
| Rule group | 30s | Mỗi 30s kiểm tra biểu thức alert |
| PromQL window | 5m | Mỗi lần query nhìn lại Counter samples 5 phút |
| <code>for</code> | 5m | Cùng alert instance phải có điều kiện đúng đủ thời gian trước Firing |

Nếu đổi scrape từ 15s xuống 5s mà vẫn giữ <code>for: 5m</code>, alert vẫn cần thời gian Pending tương ứng trước Firing. Ngược lại, đổi evaluation interval từ 30s xuống 5s không làm exporter tạo thêm samples khi scrape vẫn 60s; nhiều evaluations sẽ đọc cùng một raw sample gần nhất.

Alert severity critical có thể cần logic/phạm vi khác warning. Tối ưu tổng **time-to-detect** qua toàn pipeline, không cố đáp ứng yêu cầu bằng một tham số.

## 17. <code>up</code>, staleness và mất target

Prometheus tạo <code>up{job,instance}</code> để phản ánh trạng thái scrape:

- **<code>up=1</code>**: lần scrape target thành công.
- **<code>up=0</code>**: lần scrape target thất bại (timeout, network, invalid response và các lỗi tương tự).
- **Không còn series <code>up</code>**: target có thể đã biến mất khỏi discovery, metric stale, selector sai hoặc Prometheus không còn dữ liệu. Đây **không tương đương** với <code>up=0</code>.

Ví dụ alerts:

~~~promql
# Target còn được giám sát nhưng scrape thất bại.
up{job="checkout-api"} == 0

# Chỉ cảnh báo toàn job không có series up ở evaluation timestamp.
absent(up{job="checkout-api"})
~~~

Khi tăng interval lên 5 phút, một target chết ngay sau lần scrape thành công có thể tới gần **5 phút** mới phát hiện <code>up=0</code> ở scrape tiếp theo, rồi còn chờ rule evaluation/<code>for</code>/Alertmanager. Vì vậy **availability probes quan trọng có thể cần interval riêng ngắn hơn** các metrics inventory.

### Lookback 5 phút không phải lý do chọn scrape 5 phút

Prometheus instant selector thường có **lookback mặc định 5 phút**, nhưng staleness markers có thể làm series biến mất sớm hơn. Điều đó không bảo đảm scrape 5 phút sẽ cho kết quả ổn định: lệch pha, chậm vài giây, missed scrapes và lookback boundary khiến instant query thiếu data.

Không tự kéo <code>--query.lookback-delta</code> thành 1 giờ chỉ để che lỗi scrape. Nó có thể khiến query đọc những mẫu cũ và làm dashboard trông khỏe dù không có samples mới. Cần giải quyết nguồn scrape/discovery và chọn interval phù hợp.

## 18. Grafana <code>$__rate_interval</code> khi dùng nhiều tần suất scrape

Grafana có các biến thời gian:

- <code>$__interval</code>: khoảng cách tính từ time range/panel resolution.
- <code>$__rate_interval</code>: cửa sổ dành cho <code>rate()</code>/<code>increase()</code>, có tính tới scrape interval.
- <code>$__range</code>: khoảng thời gian dashboard đang xem.

Theo Grafana, biến <code>$__rate_interval</code> được tính đại ý:

~~~text
max($__interval + scrape_interval, 4 × scrape_interval)
~~~

Ở đây <code>scrape_interval</code> là giá trị Grafana biết từ cấu hình datasource hoặc Min step theo query; **không bảo đảm tự đọc đúng mọi job interval ở Prometheus**.

Ví dụ:

~~~promql
# Dùng trong Prometheus datasource của Grafana:
sum by (service) (
  rate(http_requests_total{job="checkout-api"}[$__rate_interval])
)
~~~

Nếu job thực scrape 60s nhưng Grafana datasource vẫn nghĩ 15s, Grafana có thể tạo rate window quá ngắn (ví dụ 1 phút), làm <code>rate()</code> rỗng/không ổn định. **Đặt datasource Scrape interval khớp thực tế**, và khi nhiều jobs có intervals khác nhau, cân nhắc Min step per query hoặc datasource phù hợp.

### Query_range step khác scrape interval

Grafana có thể gửi <code>/api/v1/query_range?step=10s</code> cho series chỉ có một sample mỗi 60 giây. Những evaluation timestamps 10s **không tạo raw samples mới**; instant selector dùng giá trị gần nhất còn hợp lệ theo lookback. Vì thế có thể thấy những đoạn giữ nguyên giá trị hoặc đường gãy khúc, không phải đo “thời gian thực 10s”.

**Không đặt <code>$__rate_interval</code> trực tiếp trong file recording/alerting rules của Prometheus**: đó là biến do Grafana thay thế ở query editor, không phải cú pháp PromQL chuẩn khi rule engine chạy. Với rules, chọn cửa sổ cố định đã tính theo job interval.

## 19. <code>scrape_duration_seconds</code>: đo thời gian của một lần scrape

Prometheus cung cấp <code>scrape_duration_seconds{job,instance}</code>, đại diện thời gian của lần scrape gần nhất theo mỗi target. Đây là **Gauge**, không phải Counter; không dùng <code>rate(scrape_duration_seconds[5m])</code> để lấy “scrape time”.

~~~promql
# Thời gian scrape hiện tại, đơn vị giây.
scrape_duration_seconds{job="checkout-api"}

# Thời gian scrape lớn nhất quan sát trong 30 phút, theo target.
max_over_time(scrape_duration_seconds{job="checkout-api"}[30m])

# Ước lượng p99 theo các samples thời gian của từng target trong 1 giờ.
quantile_over_time(0.99, scrape_duration_seconds{job="checkout-api"}[1h])
~~~

<code>quantile_over_time</code> đo **phân vị theo samples scrape duration qua thời gian của một target**, không phải p99 network latency của từng HTTP request nghiệp vụ, cũng không phải p99 đã tổng hợp toàn nhóm targets. Để đánh giá một job, xem phân phối cả theo thời gian và theo từng target; những target chậm nhất có thể quyết định nguy cơ timeout.

### So với timeout (khi có metric)

Các phiên bản Prometheus hỗ trợ <code>extra_scrape_metrics</code> có thể xuất <code>scrape_timeout_seconds</code> và <code>scrape_body_size_bytes</code>. Chỉ khi đã **bật tùy chọn này** và phiên bản hỗ trợ:

~~~promql
# Tỷ lệ scrape duration so với timeout, không so với interval.
scrape_duration_seconds{job="checkout-api"}
/
scrape_timeout_seconds{job="checkout-api"}
~~~

Tỷ số gần 1 là dấu hiệu ít headroom trước timeout. Nếu <code>scrape_timeout_seconds</code> không tồn tại, xác minh cấu hình/flags thay vì mặc định coi timeout bằng 0.

## 20. <code>scrape_samples_scraped</code> và <code>scrape_samples_post_metric_relabeling</code>

Prometheus tự sinh hai nhóm Gauge:

~~~promql
# Số samples exporter đã trả trước metric relabeling ở lần scrape gần nhất.
scrape_samples_scraped{job="checkout-api"}

# Số samples còn lại sau metric relabeling ở lần scrape gần nhất.
scrape_samples_post_metric_relabeling{job="checkout-api"}

# Các series được thêm mới trong scrape gần nhất (xấp xỉ).
scrape_series_added{job="checkout-api"}
~~~

Nếu <code>scrape_samples_scraped</code> tăng từ 1.500 lên 40.000 do triển khai mới, cùng interval sẽ làm sample ingestion/network/exporter lớn hơn nhiều. Nếu <code>scrape_samples_post_metric_relabeling</code> nhỏ hơn nhiều, bạn đang loại samples sau khi Prometheus **đã tải và parse endpoint**; chi phí network/exporter không tự biến mất.

**Không lấy tổng <code>scrape_samples_scraped</code> rồi chia một interval cố định cho hệ thống có nhiều jobs với intervals khác nhau.** Hãy nhóm theo effective interval/target rồi tính tỷ lệ; đối chiếu với self-metric append rate để thấy ingestion thực tế.

### Series thêm mới phản ánh churn

Một lần scrape có <code>scrape_series_added</code> cao có thể là target vừa xuất hiện, rollout tạo nhãn mới, hoặc instrumentation sinh label values động. Nếu liên tục lớn mà requests nghiệp vụ không tăng, cần xem cardinality. **Tăng scrape interval không sửa được một nguồn nhãn có vô hạn giá trị**.

## 21. Self-metrics của Prometheus: đo kết quả từ phía server

PromQL tham khảo:

~~~promql
# Samples thực sự append vào TSDB head mỗi giây.
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Số series đang có trong head.
prometheus_tsdb_head_series

# Tốc độ tạo series mới trong head.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Tên và labels của self-metrics có thể thay đổi theo phiên bản; kiểm tra raw <code>/metrics</code> hoặc Prometheus UI trước khi gắn alert. Ví dụ một số bản có nhãn phân loại cho <code>prometheus_tsdb_head_samples_appended_total</code>, nên <code>sum()</code> hữu ích để tính tổng.

Để đo tác động của rollout:

| Chỉ tiêu | Trước thay đổi | Sau thay đổi | Kết luận cần kiểm tra |
|---|---|---|---|
| Samples append/s | Baseline | Sau canary | Có giảm/tăng gần dự đoán không? |
| Head series | Baseline | Sau canary | Giữ hay đổi do target/cardinality churn? |
| CPU/RAM Prometheus | Baseline | Sau canary | Có OOM/CPU saturation? |
| Disk growth và WAL I/O | Baseline | Sau canary | Retention/capacity còn đáp ứng? |
| Remote write backlog | Baseline | Sau canary | Downstream chịu được lượng samples? |
| Query latency | Baseline | Sau canary | Range queries đọc dữ liệu dày hơn thế nào? |
| Target <code>up</code> | Baseline | Sau canary | Tỷ lệ scrape thất bại có tăng? |
| Alert detection delay | Baseline | Sau canary | Có cải thiện theo mục tiêu không? |

**Nên đo trong một cửa sổ đủ đại diện** cả giờ cao điểm và giờ thấp điểm, không chỉ vài phút ngay sau deploy. Tăng <code>scrape_interval</code> có thể làm storage samples giảm nhưng làm sự cố ngắn không còn được đo; cần hai nhóm chỉ tiêu performance và observability quality.

## 22. Đếm các lần scrape thất bại theo target

~~~promql
# Target down tại lần scrape cuối.
up{job="checkout-api"} == 0
~~~

Nếu muốn đếm các **samples thất bại thực sự đã được ghi** trong 15 phút, có thể tính trực tiếp từ chuỗi up (0 khi fail, 1 khi success):

~~~promql
# up=1 cho scrape thành công, 0 khi fail (nếu series còn được ghi).
count_over_time(up{job="checkout-api"}[15m])
-
sum_over_time(up{job="checkout-api"}[15m])
~~~

Phép tính này đếm số lần scrape có **up=0 trong các samples hiện diện**, **không** đếm các scheduled scrapes bị thiếu hoàn toàn khi target biến mất khỏi discovery hay Prometheus không hoạt động. Nó cũng **không** cho một tỷ lệ lỗi có cùng mẫu số nếu các targets khác nhau có intervals khác nhau.

Khi so hai jobs 15s và 60s, dùng tỷ lệ thành công trên những samples đã quan sát:

~~~promql
avg_over_time(up{job="checkout-api"}[15m])
~~~

Đó là tỷ lệ các **up samples được ghi** có giá trị 1, không phải phần trăm mọi cơ hội scrape theo lịch nếu dữ liệu bị mất hẳn. Bổ sung expected targets/inventory monitoring để phân biệt mất target với scrape failure.

## 23. API chỉ đọc: xác minh interval hiệu lực của từng target

Prometheus HTTP API có thể trả:

~~~bash
# READ-ONLY: trạng thái các targets đang khám phá/scrape.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'

# READ-ONLY: YAML config đang được load.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# READ-ONLY: server version trước khi chọn cú pháp.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
~~~

Trong phản hồi <code>/api/v1/targets</code>, các trường như <code>scrapeInterval</code>, <code>scrapeTimeout</code>, <code>lastScrape</code>, <code>lastScrapeDuration</code>, <code>lastError</code>, <code>health</code> và <code>scrapePool</code> giúp xác minh **giá trị đang áp dụng** cho target. Nếu có service discovery với relabeling, nhãn discovered và final target labels cũng có thể khác.

API này chỉ đọc, không yêu cầu <code>--web.enable-admin-api</code>. Nếu triển khai có Prometheus Operator/ServiceMonitor, <code>/api/v1/status/config</code> là nơi xác minh **cấu hình đã render/load trên server**, thay vì chỉ suy từ một manifest ở Git.

### Truy vấn interval bằng <code>/api/v1/targets/metadata</code>?

Endpoint target metadata mô tả HELP/TYPE/UNIT của metrics, **không phải nguồn chính để lấy lịch scrape**. Hãy dùng <code>/api/v1/targets</code> và runtime config để kiểm tra interval/timeout, rồi đối chiếu với các lần scrape và time series thật.

## 24. Service discovery, target relabeling và số targets

Tổng HTTP requests/s tỷ lệ với số **active scrape targets** chứ không chỉ số entries trong file YAML. Kubernetes service discovery có thể trả hàng nghìn endpoints; relabeling quyết định cái nào được scrape và labels nào gắn vào series.

~~~yaml
scrape_configs:
  - job_name: "api-prod"
    scrape_interval: 30s
    scrape_timeout: 10s
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
~~~

Đây là **minh họa một phần cấu hình Kubernetes**, chưa đủ để chỉ định container port, path, namespace, RBAC, TLS hoặc endpoint thực. Nó thể hiện ý tưởng **lọc targets trước scrape** qua <code>relabel_configs</code>.

Phân biệt:

- **<code>relabel_configs</code>** (target relabel): có thể drop target **trước HTTP request**, giảm cả số scrape requests và samples.
- **<code>metric_relabel_configs</code>**: drop/đổi samples **sau khi scrape**. Giảm ingest TSDB nhưng **không tránh được HTTP response và exporter collection**.
- **<code>sample_limit</code>**: hạn mức số samples sau metric relabel; **vượt limit khiến toàn scrape bị xem là thất bại**, không phải tự giữ những samples đầu và drop phần còn lại.
- **<code>target_limit</code>** (ở bản hỗ trợ): hạn mức targets sau relabel; không phải tính năng chia lịch scrape hay tránh phải kiểm soát discovery cardinality.

Khi tải tăng, hỏi “có đang scrape những pods đã bị terminate hoặc targets không cần thiết không?” trước khi kéo dài interval của tất cả jobs.

## 25. Budget theo bytes của exporter response

Samples/s chỉ là một phần chi phí. Một endpoint trả metrics text response lớn, nhiều nhãn dài, có thể gây network/parser load ngay cả khi số series không quá cao.

Ví dụ 1.000 targets, mỗi response HTTP payload trung bình 250 KiB:

~~~text
Response bytes / chu kỳ = 1.000 × 250 KiB ≈ 244 MiB

interval = 15s:
  244 MiB / 15s ≈ 16,3 MiB/s ở phía response (chưa tính overhead)

interval = 60s:
  244 MiB / 60s ≈ 4,1 MiB/s
~~~

Payload có thể được nén trên đường truyền; <code>scrape_body_size_bytes</code> (khi bật <code>extra_scrape_metrics</code>) là **uncompressed response body size**, nên không phải số bytes thực qua mạng khi có compression/TLS. Muốn sizing chính xác, đo bytes thực ở network interface/proxy cùng overhead.

Nếu exporter nặng chủ yếu vì query JMX/DB trước khi serialize response, giảm interval từ 60s xuống 10s có thể **tăng số phép lấy mẫu DB/JMX** khoảng sáu lần, gây ảnh hưởng ứng dụng mà dashboard nhanh hơn không đáng kể. Dùng exporter caching/tách collector hoặc scrape thưa cho nhóm metrics đắt.

## 26. Bài toán phân bổ ngân sách theo tiers

Giả sử một cụm có bốn nhóm targets:

| Tier | Targets | Series/target | Interval đề xuất | Requests/s | Samples/s |
|---|---:|---:|---:|---:|---:|
| API thanh toán quan trọng | 100 | 1.500 | 15s | 6,67 | 10.000 |
| API thông thường | 500 | 1.200 | 30s | 16,67 | 20.000 |
| Node metrics | 200 | 800 | 60s | 3,33 | 2.667 |
| Collector JMX/DB đắt | 25 | 5.000 | 120s | 0,21 | 1.042 |
| **Tổng** | **825** | — | Nhiều tầng | **~26,88** | **~33.709** |

Nếu mọi nhóm đều scrape **15s**:

~~~text
API critical: 100 × 1500 / 15 = 10.000 samples/s
API normal:   500 × 1200 / 15 = 40.000 samples/s
Node:         200 ×  800 / 15 ≈ 10.667 samples/s
JMX/DB:        25 × 5000 / 15 ≈  8.333 samples/s
Tổng:                            ≈ 69.000 samples/s
~~~

So với phân tầng, **~33.709 thay vì 69.000 samples/s** nghĩa là giảm khoảng **51% sample ingestion** trong mô hình; HTTP scrape requests/s cũng giảm từ <code>825/15=55</code> xuống khoảng 26,88. Tuy nhiên, **~1.035.000 active series vẫn tồn tại** nếu cùng tập targets/series được thu đều ở mỗi nhóm: head series và index không tự giảm 51%.

Phương án phân tầng chỉ đúng khi API quan trọng thật sự cần dữ liệu 15s, node/collector thưa không cần bắt spike ngắn, PromQL rate windows và Grafana được chỉnh đúng, exporter chịu được timeout, và remote storage chịu được tổng tải.

## 27. Tách jobs theo tier tốt hơn tăng interval toàn cục khi nào?

Nếu đổi <code>global.scrape_interval</code> từ 30s sang 2m, **mọi job không override** đều thay đổi. API cần time-to-detect 1 phút có thể bị trễ, trong khi exporter đắt mới là nơi nên giảm tần suất. Phân tầng giúp:

1. Đổi một nhóm có owner/SLO rõ, tránh ảnh hưởng ngoài ý muốn.
2. Giới hạn blast radius của timeout, No data và missing samples.
3. So sánh before/after theo job.
4. Chọn timeout, sample_limit, relabeling phù hợp từng nguồn.
5. Giữ interval nhanh cho tín hiệu quan trọng và thưa cho telemetry ít biến động.

Nhược điểm cần quản trị: nhiều cấu hình/ServiceMonitors hơn; nguy cơ cùng target được scrape bởi hai jobs với labels khác nhau làm **ingest trùng** metrics; các scrape intervals không đồng nhất khiến dashboard tổng hợp và cửa sổ <code>rate()</code> khó thiết kế hơn.

Cần inventory **target URL + job + labels + interval** và kiểm tra số series thực thay vì chỉ đếm các targets trong manifest.

## 28. Prometheus Operator và Kubernetes: không chỉ sửa YAML tay

Trong nhiều hệ thống Prometheus Operator, ServiceMonitor/PodMonitor định nghĩa nhịp scrape qua các fields <code>interval</code> và <code>scrapeTimeout</code> (phụ thuộc phiên bản CRD/chart).

~~~yaml
# Minh họa: cần kiểm chứng CRD, namespace, port và quyền trong cluster.
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-metrics
  namespace: observability
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: checkout
  endpoints:
    - port: metrics
      path: /metrics
      interval: 15s
      scrapeTimeout: 5s
~~~

Đây là mẫu **cấu hình ý tưởng**, không đủ để chạy nếu Service chưa có port tên <code>metrics</code>, controller thiếu RBAC hoặc labels không khớp. Sau rollout, dùng Prometheus <code>/api/v1/targets</code> kiểm tra <code>scrapeInterval</code> và <code>scrapeTimeout</code> của **những active targets đúng nhóm**.

Ở phiên bản hỗ trợ, Prometheus còn có nhãn nội bộ <code>__scrape_interval__</code> và <code>__scrape_timeout__</code> để override trong quá trình target relabeling. Chúng **không phải nhãn nghiệp vụ** cần lưu trong TSDB. Ưu tiên thiết kế cấu hình được review rõ theo job/CRD hơn là override động khó truy vết.


## 29. Vì sao kéo dài interval không chữa cardinality?

Giả sử một service xuất:

~~~text
http_requests_total{service="checkout",user_id="u-001"}
http_requests_total{service="checkout",user_id="u-002"}
...
http_requests_total{service="checkout",user_id="u-100000"}
~~~

Kéo dài scrape từ 15s thành 60s giảm số **samples theo thời gian**, nhưng vẫn tồn tại hàng trăm nghìn **series labelsets** và chi phí head memory, index, WAL/churn, aggregation PromQL, remote backend và nguy cơ xuất thông tin định danh.

Nên thay các nhãn động bằng nhóm hữu hạn có chủ đích như <code>service</code>, <code>environment</code>, <code>route_template</code>, <code>status_class</code> hoặc <code>user_group</code> được chuẩn hóa. Tránh <code>user_id</code>, <code>request_id</code>, raw URL path có ID. Prometheus không thay thế event log có cardinality vô hạn.

### Metric relabeling hữu ích nhưng không miễn phí

~~~yaml
scrape_configs:
  - job_name: "api"
    scrape_interval: 30s
    static_configs:
      - targets: ["api:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_experimental_.*"
        action: drop
~~~

Rule này bỏ các debug metrics **sau khi scrape endpoint**. Nó có thể giảm samples đi vào TSDB nhưng exporter có thể vẫn mất 5s để tính/serialize toàn bộ metrics; network bytes vẫn được gửi. Nếu được phép, ngừng xuất metrics không cần thiết tại nguồn hoặc tách collector.

## 30. Sample limit và body size limit không tự làm scrape rẻ

~~~yaml
scrape_configs:
  - job_name: "api-guarded"
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    body_size_limit: 20MB
    static_configs:
      - targets: ["api:8080"]
~~~

Theo Prometheus:

- <code>sample_limit</code> tính samples **sau metric relabeling**; nếu vượt, **cả lần scrape được xem là thất bại**, không chỉ bỏ các samples “thừa”.
- <code>body_size_limit</code> giới hạn uncompressed response body; vượt ngưỡng khiến scrape thất bại. Một số bản đánh dấu tính năng này experimental.
- <code>label_limit</code> và giới hạn độ dài tên/giá trị nhãn kiểm soát đầu vào nhưng cũng có thể khiến toàn scrape fail.

Các giới hạn này là **guardrails phát hiện sự cố**, không phải cách giảm cardinality âm thầm. Đo <code>scrape_samples_scraped</code>, post-relabel samples, head series và body size trước khi chọn threshold, đặc biệt khi deploy có thể làm samples tăng đột ngột.

## 31. Đừng đồng nhất sáu loại thời gian

Một job giả định:

~~~text
scrape_interval = 30s
scrape_timeout = 10s
rule_interval = 1m
rate_window = 5m
alert_for = 3m
Grafana refresh = 15s
Grafana query_range step = 20s
~~~

| Giá trị | Điều khiển | Tạo raw sample mới? |
|---|---|---|
| Scrape 30s | Thu data target theo lịch | **Có**, nếu scrape thành công |
| Timeout 10s | Hạn chót HTTP scrape | Không |
| Rule 1m | Eval recording/alerting expression | Có thể tạo **recorded series**, không thay raw scrape |
| Rate <code>[5m]</code> | Query nhìn lại 5m samples | Không |
| Alert <code>for: 3m</code> | Giữ Pending khi điều kiện liên tục đúng | Không |
| Grafana refresh 15s | Tần suất panel gửi query | Không |
| API <code>step=20s</code> | Mốc đánh giá của query_range | Không |

Nếu dashboard refresh mỗi 5s mà raw scrape 60s, việc gửi query liên tục **không có thêm thông tin raw mới**. Nó còn tăng query CPU. Thiết kế Grafana refresh/step theo nhu cầu và cadence dữ liệu thật.

## 32. Quy trình chọn interval từ yêu cầu tới phép thử

~~~mermaid
flowchart TD
    A["SLO / sự cố cần phát hiện"] --> B["Loại metric + thời gian biến động"]
    B --> C["Đề xuất interval theo tier"]
    C --> D["Đo targets, series, response bytes, duration p99"]
    D --> E{"Timeout <= interval và còn tài nguyên?"}
    E -->|Không| F["Giảm cardinality, tách collector, tăng capacity<br/>hoặc chọn interval dài hơn"]
    F --> C
    E -->|Có| G["Chỉnh rate windows, rules, Grafana"]
    G --> H["Canary sandbox/staging, so trước/sau"]
    H --> I{"SLO, data quality và budget đều PASS?"}
    I -->|Không| J["Rollback hoặc chỉnh tier/window"]
    J --> C
    I -->|Có| K["Rollout + monitoring"]
~~~

Đây là **quy trình có điều kiện dừng**: nếu chưa có đo đạc exporter p95/p99 hoặc chưa biết số series, đừng cam kết “5s scrape trên production” chỉ để sửa cảm giác dashboard chậm.

## 33. Mẫu báo cáo ngân sách theo job

~~~text
JOB / OWNER:           checkout-api / checkout-team
TÍN HIỆU QUAN TRỌNG:   error rate, latency histogram, up
SỰ CỐ CẦN PHÁT HIỆN:   lỗi kéo dài khoảng >= 1 phút
SCRAPE INTERVAL:       đề xuất 15s
SCRAPE TIMEOUT:        5s, dựa trên p99 exporter đã đo
TARGETS:               100
SERIES/TARGET:         1500
SAMPLES/S ƯỚC LƯỢNG:   100*1500/15=10000
RESPONSE BYTES/S:      đo từ payload/telemetry thực
RATE WINDOW:           [1m] hoặc [5m] theo mục đích
RULE EVALUATION:       30s (minh họa)
ALERT FOR:             theo severity/SLO
TSDB/RETENTION:        đủ WAL/disk buffer/remote write?
BASELINE/CANARY:       so trước/sau ở giờ cao điểm
ROLLBACK:              interval/timeout cũ và người phụ trách
~~~

Nếu không thể đáp ứng **SLO phát hiện** lẫn **resource budget**, không nên chọn đại một con số trung gian. Cần làm rõ ưu tiên, giảm chi phí series hoặc tăng năng lực Prometheus/remote backend có kiểm soát.


## 34. Checklist thay đổi interval trên production

| Giai đoạn | Hành động | Điều kiện PASS |
|---|---|---|
| Khảo sát | Xem effective config và active targets | Không nhầm job/cluster/namespace |
| Baseline | Đo scrape duration p95/p99, timeout, up, samples/s, CPU/RAM/network/disk | Có dữ liệu ở giờ cao điểm |
| Phân tier | Xác định SLO critical, thường, chậm | Có owner và tiêu chí độ phân giải |
| Config | Đặt interval và timeout thích hợp | <code>timeout ≤ interval</code>; endpoints đúng |
| PromQL | Rà <code>rate/increase</code> windows, staleness, histograms | Có đủ raw samples |
| Alerting | Kiểm <code>for</code>, rule eval, No data và delay | Không bỏ lỡ sự cố cần phát hiện |
| Grafana | Scrape interval/Min step và <code>$__rate_interval</code> | Không sinh rate window quá ngắn |
| Labels | Kiểm cardinality, duplicated scrape, sample limits | Không tạo series nổ ngoài ý muốn |
| Validation | <code>promtool check config</code> phiên bản tương thích | YAML được chấp nhận |
| Canary | Đổi một job/tập target trong staging | Data quality và performance PASS |
| Rollout | GitOps/Operator/deployment đúng quy trình | Runtime config được xác minh |
| Monitoring | Theo dõi up, duration, samples/s, TSDB, remote queue | Không timeout hoặc cạn disk |
| Rollback | Khôi phục interval/timeout cũ nếu vượt budget | Không sửa/xóa TSDB |
| Đóng change | Ghi lý do, độ phân giải và các bên phụ thuộc | Owner/SLO xác nhận |

**Lưu ý về tài nguyên:** không chỉ theo dõi CPU Prometheus. Một exporter gọi DB/JMX để thu số liệu có thể làm **ứng dụng bị quá tải** trước khi CPU Prometheus tăng rõ rệt; cần theo dõi cả target/exporter.

## 35. Lab A — Điều tra scrape interval không sửa cấu hình

**Mục tiêu:** xác minh effective interval, timeout và chi phí từ những API/metrics chỉ đọc trên Prometheus mà bạn có quyền xem.

### Bước 1 — Server đang chạy phiên bản gì?

~~~bash
# READ-ONLY: không bật admin API, không mutate TSDB.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

Tìm <code>global.scrape_interval</code>, <code>scrape_timeout</code> và overrides theo job. Nếu môi trường có proxy hoặc TLS/auth, dùng URL/quyền hợp lệ theo runbook; không tắt xác minh TLS cho tiện.

### Bước 2 — Xem các targets thực sự đang scrape

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Ghi lại một bảng cho ba targets hoặc jobs:

| Target | Job | scrapeInterval | scrapeTimeout | lastScrapeDuration | health |
|---|---|---|---|---|---|
| Target A (điền thực tế) | ... | ... | ... | ... | ... |
| Target B | ... | ... | ... | ... | ... |
| Target C | ... | ... | ... | ... | ... |

Dùng response từ server thật, không tự điền <code>15s</code> vì thấy Grafana datasource ghi như vậy. Kiểm tra <code>lastError</code> nếu <code>health</code> là down.

### Bước 3 — Query metrics tự sinh theo job

~~~promql
up

scrape_duration_seconds

scrape_samples_scraped

scrape_samples_post_metric_relabeling

scrape_series_added
~~~

Nếu cần xem sự khác biệt theo target:

~~~promql
max_over_time(scrape_duration_seconds[30m])

quantile_over_time(0.99, scrape_duration_seconds[1h])
~~~

Dùng <code>max_over_time</code>/<code>quantile_over_time</code> trên Gauge của từng target, không lấy <code>rate(scrape_duration_seconds)</code> như với Counter.

### Bước 4 — Đo Prometheus TSDB

~~~promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])
~~~

So với công thức <code>Σ(targets × series/target ÷ interval)</code>. Chênh lệch có thể do failed scrapes, recording rules, metric relabeling, native histograms, staleness hoặc các nguồn append khác; ghi giả thuyết rồi kiểm chứng.

### Bước 5 — Kết luận lab

**PASS** khi bạn phân biệt được: interval cấu hình, interval thực tế của active target, scrape duration, số samples trước/sau relabel, append rate vào TSDB và rủi ro mất mẫu. Lab này **không** thay đổi config, không gọi Admin API và không cần quyền xóa data.

## 36. Lab B — Canary ba chu kỳ scrape trên sandbox

**Chỉ thực hiện trên Prometheus sandbox/staging có quyền thay đổi**, không dùng exporter ảnh hưởng dịch vụ production. Dùng ba mục tiêu có workload tương tự, hoặc thử tuần tự cùng một nhóm trong khoảng đủ đại diện, tránh đo khác biệt do lượng traffic thay đổi.

### Bước 1 — Baseline

Đo trong một khung giờ có hoạt động:

- Active targets/series, scrape duration p50/p95/p99, scrape failure counts.
- Prometheus CPU/memory, TSDB samples/s, disk I/O và remote write nếu có.
- Dashboard biểu diễn Counter rate và Gauge spikes.
- Detection delay cho một **sự cố synthetic được kiểm soát**.

### Bước 2 — Ba cấu hình thử độc lập

~~~yaml
# Phương án A (lab): nhanh.
scrape_configs:
  - job_name: "lab-fast"
    scrape_interval: 10s
    scrape_timeout: 5s
    static_configs:
      - targets: ["lab-exporter:9100"]
~~~

~~~yaml
# Phương án B (lab): trung bình.
scrape_configs:
  - job_name: "lab-medium"
    scrape_interval: 30s
    scrape_timeout: 8s
    static_configs:
      - targets: ["lab-exporter:9100"]
~~~

~~~yaml
# Phương án C (lab): thưa.
scrape_configs:
  - job_name: "lab-slow"
    scrape_interval: 60s
    scrape_timeout: 10s
    static_configs:
      - targets: ["lab-exporter:9100"]
~~~

**Đây là ba phương án thay thế**, không mặc định để cả ba jobs scrape **cùng endpoint đồng thời**: làm thế sẽ tăng tải và khiến không thể cô lập chi phí của từng interval. Thử tuần tự hoặc dùng các exporter fixtures độc lập tương đương. Nếu nhiều jobs cùng scrape một target để so dữ liệu, phải báo rõ duplicate load và nhãn khác nhau.

### Bước 3 — Validate và áp dụng theo đúng quy trình lab

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Nếu sandbox bật <code>--web.enable-lifecycle</code> và endpoint đã được bảo vệ, có thể reload theo cơ chế quản trị của sandbox. Trong môi trường Operator, thay ở manifest/chart có kiểm soát; không ép mọi môi trường dùng <code>curl /-/reload</code>.

### Bước 4 — So dữ liệu

| Điều cần so | 10s | 30s | 60s |
|---|---|---|---|
| Samples/s | Dự kiến cao nhất | Trung bình | Dự kiến thấp nhất |
| HTTP scrape requests/s | Nhiều nhất | Ít hơn | Ít nhất |
| Khả năng thấy Gauge spike 20s | Khá hơn | Có thể bỏ lỡ | Dễ bỏ lỡ |
| <code>rate(counter[1m])</code> | ~6 samples | ~2 samples | ~1 sample, thường rỗng |
| Exporter CPU/response time | Có thể tăng | Mốc đối chiếu | Có thể giảm |
| Detection delay của <code>up==0</code> | Có thể nhanh hơn | Trung bình | Có thể chậm hơn |

Các kết quả phụ thuộc scrape alignment, tính chất source và thời gian test; **dự kiến** không phải kết quả đã đo. Kết luận theo cả **resource budget** và **độ đầy đủ phát hiện sự cố**, không chỉ CPU thấp nhất.


## 37. Lab C — Tính ngân sách trước khi bật scrape 5s

Nhóm vận hành nhận yêu cầu “toàn bộ 800 pods phải scrape 5s”. Cho dữ liệu:

~~~text
Targets:                     800
Series trung bình/target:   1.500
Interval hiện tại:          30s
Interval đề xuất:            5s
Retention local:            15 ngày
Sample bytes giả định:       1,5 bytes/sample nén
Scrape duration p99:         3,5s (giả định theo đo thực)
~~~

### Bước 1 — So samples/giây

~~~text
Hiện tại: 800 × 1.500 / 30 = 40.000 samples/s
Đề xuất: 800 × 1.500 / 5  = 240.000 samples/s
Hệ số tăng = 240.000 / 40.000 = 6 lần
~~~

### Bước 2 — So yêu cầu HTTP/exporter

~~~text
Scrape requests/s hiện tại = 800/30 ≈ 26,67
Scrape requests/s đề xuất  = 800/5  = 160
~~~

Ngay cả khi scrape response nhỏ, exporter và network chịu số requests cao hơn sáu lần. p99 scrape duration 3,5s trong mô hình chỉ còn ít headroom nếu muốn timeout tối đa 5s; timeout chọn nhỏ hơn p99 sẽ gây thất bại, trong khi timeout sát interval cần đo chi tiết các trường hợp chậm.

### Bước 3 — Ước lượng sample bytes nén trong 15 ngày

~~~text
15 ngày = 1.296.000 giây

Hiện tại:
  40.000 × 1.296.000 × 1,5
  = 77.760.000.000 bytes ≈ 72,4 GiB

Đề xuất:
  240.000 × 1.296.000 × 1,5
  = 466.560.000.000 bytes ≈ 434,5 GiB
~~~

**Đây không phải tổng dung lượng cần cấp**: chưa bao gồm TSDB index, WAL, head, compaction, snapshots, remote-write overhead và ingestion khác. Nếu node chỉ còn 150 GiB trống, không nên chỉ sửa một giá trị YAML rồi trông đợi retention làm kỳ tích.

### Bước 4 — Đề xuất thay thế

Giữ scrape 15s cho **critical 100 pods** nhưng 30–60s cho nhóm ít nhạy thời gian; tối ưu instrumentation/cardinality và đo liệu p99 scrape duration có giảm. Sau đó tính lại tổng mẫu, thử canary và điều chỉnh cửa sổ PromQL/alert. Nếu cần phát hiện mọi sự kiện kéo dài 5 giây, xem thêm event-based telemetry vì một Gauged scrape 5 giây vẫn có thể bỏ lỡ sự kiện lệch pha hoặc mất scrape.

**PASS** khi người học đưa ra quyết định có số liệu về time-to-detect và tài nguyên, không chỉ chọn interval nhỏ nhất hoặc lớn nhất.

## 38. Sự cố thực tế: scrape timeout sau khi “tối ưu” thành 5s

Một exporter JMX trước đó scrape mỗi 30s với timeout 10s; scrape duration p99 khoảng 6s. Nhóm trực đổi sang:

~~~yaml
scrape_interval: 5s
scrape_timeout: 3s
~~~

Sau rollout, metric <code>up</code> của target xuất hiện nhiều điểm 0; <code>scrape_samples_scraped</code> bị thiếu dữ liệu và dashboard không ổn định. **Nguyên nhân chính** không phải Prometheus “không thích 5s” mà exporter **không thể trả response thường xuyên trong vòng 3s**.

Cách chẩn đoán:

1. Dùng API <code>/api/v1/targets</code> xem <code>scrapeInterval</code>, <code>scrapeTimeout</code>, <code>lastScrapeDuration</code> và <code>lastError</code>.
2. So scrape duration p95/p99 trước và sau thay đổi; kiểm tra DB/JMX collectors quá đắt.
3. Kiểm tra CPU/GC/thread và network của exporter hoặc ứng dụng.
4. Đo <code>up</code> và missing samples; không tự chuyển missing thành 0 rồi coi ứng dụng không traffic.
5. **Rollback interval/timeout** nếu độ tin cậy quan sát suy giảm, rồi tối ưu collector.
6. Chia metrics thiết yếu và metrics nặng ra collectors/jobs nếu kiến trúc hỗ trợ.
7. Chỉ thử 5s lại khi exporter đáp ứng được với headroom đầy đủ và ngân sách Prometheus còn đủ.

**Không tăng timeout lên 10s trong khi giữ interval 5s**; đây là cấu hình không hợp lệ theo ràng buộc Prometheus hiện hành.

## 39. Bảng troubleshooting ngắn gọn

| Triệu chứng | Nguyên nhân khả dĩ | Hành động |
|---|---|---|
| <code>rate(...[1m])</code> rỗng với job 1m | Thiếu ít nhất hai raw samples trong cửa sổ | Chọn cửa sổ dài hơn; xác minh số scrape thực |
| Dashboard gửi query 10s nhưng data nhìn như 60s | Query step không tạo raw samples | Kiểm tra target scrapeInterval, Grafana Min step |
| Grafana <code>$__rate_interval</code> quá ngắn | Datasource nghĩ scrape 15s, job thực 60s | Chỉnh datasource Scrape interval/Min step |
| Target <code>up=0</code> nhiều sau đổi 5s | Timeout nhỏ hơn exporter p95/p99 hoặc tăng tải | Xem lastError, duration, rollback/tối ưu |
| Target biến mất, không có <code>up=0</code> | Discovery xóa target hoặc series stale | Kiểm inventory và <code>absent()</code>/expected count |
| Disk tăng sau giảm interval | Samples/s/WAL/remote write tăng | Đo append rate, capacity và retention |
| Head series vẫn cao sau tăng interval | Cardinality labelsets không đổi | Sửa labels/targets, không chỉ tăng interval |
| Network không giảm nhiều sau metric relabeling | HTTP response vẫn chứa metrics bị drop | Tối ưu exporter hoặc lọc target trước scrape |
| Sample limit mới gây down targets | Vượt limit làm cả scrape fail | Sửa nhãn/collector hoặc chọn giới hạn hợp lý |
| p95 scrape duration cao nhưng mean thấp | Một số scrapes đột biến/collector chậm | Xem p95/p99/max và logs |
| CPU app tăng khi Prometheus scrape nhanh hơn | Exporter collection đắt | Tách cache/collector, giảm cadence |
| Alert Firing rất muộn dù scrape nhanh | Rate window, evaluation/for/Alertmanager delay | Phân tích pipeline detection |
| Alert rung khi dùng <code>irate</code> | Hai samples cuối quá nhiễu | Dùng <code>rate</code> và <code>for</code> hợp lý |
| Historgram quantile rỗng | Thiếu bucket samples hoặc labels/le sai | Kiểm classic buckets/nhãn/rate window |
| Hai jobs cùng scrape một target | Cấu hình trùng/ServiceMonitor overlap | Inventory target URLs, labels và owner |
| Thay manifest mà interval không đổi | Operator không reconcile/selector không match | Readback runtime <code>/api/v1/targets</code> |
| Remote write backlog tăng | Tốc độ samples vượt downstream budget | Theo dõi queue, network, giới hạn ingestion |
| Query dữ liệu quá khứ nặng hơn sau 5s scrape | Nhiều samples trong cùng time range | Recording rules, query step, cân đối scrape |
| Thấy ít samples dù <code>up=1</code> | Metric thay đổi nhãn/xuất thưa hoặc relabel | So <code>scrape_samples_scraped</code> và post-relabel |
| Nhu cầu giữ SLO 30 ngày không đủ disk | Mức samples/s và retention vượt ngân sách | Giảm cardinality/điều chỉnh retention/long-term store |


## 40. Bài tập tự đánh giá có đáp án

**1. <code>scrape_interval</code> mặc định của Prometheus hiện hành là bao nhiêu nếu không được override?**

**Đáp án:** theo tài liệu cấu hình, mặc định **1 phút**; deployment/chart có thể override. Kiểm tra runtime config.

**2. <code>scrape_timeout</code> mặc định là bao nhiêu? Có được vượt interval?**

**Đáp án:** mặc định **10 giây**, và **không được lớn hơn** scrape interval.

**3. Một job có 200 targets, mỗi target 1.000 series và interval 20s. Ingest lý thuyết bao nhiêu samples/s?**

**Đáp án:** <code>200 × 1000 / 20 = 10.000 samples/s</code> nếu scrape thành công và series ổn định.

**4. Đổi job trên sang interval 10s làm samples/s thay đổi thế nào?**

**Đáp án:** tăng lên **20.000 samples/s**, gấp đôi trong mô hình; số active series không nhất thiết đổi.

**5. Tại sao kéo dài interval từ 15s thành 60s không sửa cardinality cao?**

**Đáp án:** vẫn còn các labelsets/series với overhead head/index; chỉ giảm số samples theo thời gian.

**6. Một Gauge có spike 15 giây nằm giữa hai lần scrape 60s. Prometheus có chắc thấy không?**

**Đáp án:** không; Gauge có thể tăng rồi giảm giữa hai lần snapshot và không có raw sample tại đỉnh.

**7. Counter tổng request tăng 200 trong 20 giây giữa hai scrape 60s. Có nhất thiết mất 200 requests không?**

**Đáp án:** không, Counter tích lũy vẫn phản ánh mức tăng nếu instrument đúng và không reset/mất series; nhưng không biết chính xác khi nào events xảy ra. Reset nhiều lần giữa scrapes có thể làm mất increments.

**8. <code>rate(counter[1m])</code> trên job scrape 2m có đáng tin cậy không?**

**Đáp án:** thường **không trả kết quả**, vì cửa sổ không chứa đủ hai samples. Dùng cửa sổ dài hơn và kiểm tra raw data.

**9. <code>rate</code> tối thiểu cần bao nhiêu raw samples?**

**Đáp án:** **hai** samples cùng series, nhưng để chịu missing/jitter thường cần nhiều hơn; một heuristic cho dashboards là khoảng bốn nhịp scrape trở lên.

**10. Tại sao Prometheus khuyến nghị <code>rate()</code> thay <code>irate()</code> cho alerting?**

**Đáp án:** <code>irate</code> dựa trên hai samples cuối rất nhiễu, khiến điều kiện ngắn ngủi có thể reset <code>for</code> và gây flapping.

**11. Rule có <code>for: 5m</code>. Giảm scrape từ 30s còn 5s có khiến Firing ngay không?**

**Đáp án:** không. Alert vẫn phải giữ biểu thức vi phạm đủ <code>for</code> và phụ thuộc rule evaluation, scrape, window.

**12. Grafana refresh 5s nhưng scrape 60s. Có raw samples mới mỗi 5s không?**

**Đáp án:** không; Grafana chỉ hỏi dữ liệu thường xuyên hơn.

**13. API <code>/api/v1/query_range</code> với <code>step=10s</code> có đổi lịch scrape không?**

**Đáp án:** không; step chỉ đặt những timestamps evaluation của truy vấn.

**14. Vì sao <code>$__rate_interval</code> có thể tạo No data khi datasource nghĩ scrape 15s, job thực scrape 60s?**

**Đáp án:** Grafana tính range window theo cadence sai, đôi khi không đủ hai samples cho <code>rate</code>. Cần cấu hình scrape interval/Min step đúng.

**15. Có đặt <code>$__rate_interval</code> trực tiếp trong recording rule YAML được không?**

**Đáp án:** không; đây là biến Grafana, không phải cú pháp PromQL chuẩn của rule engine. Dùng cửa sổ cố định đã xác minh.

**16. <code>scrape_duration_seconds</code> là Gauge hay Counter?**

**Đáp án:** Gauge thời gian scrape gần nhất. Có thể dùng <code>max_over_time</code>, <code>quantile_over_time</code>; không dùng <code>rate</code> để lấy thời gian scrape.

**17. Target có <code>up=0</code> và target biến mất khỏi discovery giống nhau không?**

**Đáp án:** không. <code>up=0</code> là scrape thất bại của target được theo dõi; biến mất có thể khiến series stale/vắng mặt. Cần cảnh báo absence/expected inventory riêng.

**18. <code>scrape_samples_scraped</code> khác <code>scrape_samples_post_metric_relabeling</code> thế nào?**

**Đáp án:** trước và sau metric relabeling. Metric relabeling không tránh chi phí HTTP/exporter trả response.

**19. Muốn giảm HTTP requests thật sự, nên xem target relabel hay metric relabel?**

**Đáp án:** **target relabeling** có thể drop target trước scrape; metric relabeling xử lý sau khi đã scrape.

**20. Vượt <code>sample_limit</code> có khiến Prometheus chỉ giữ 20.000 samples đầu không?**

**Đáp án:** không. Vượt giới hạn sau metric relabeling làm **toàn scrape fail**.

**21. Khi p99 exporter scrape duration 8s, đặt interval 5s timeout 4s có phù hợp không?**

**Đáp án:** không, nhiều scrapes sẽ timeout. Phải tối ưu exporter/tách collector hoặc chọn interval khác.

**22. Trong 800 pods × 1.500 series, interval 30s, ingested samples/s lý thuyết?**

**Đáp án:** **40.000 samples/s**.

**23. Đổi cấu hình trên từ 30s sang 5s, samples/s và HTTP requests/s tăng bao nhiêu lần?**

**Đáp án:** **6 lần** nếu workloads ổn định.

**24. Chia thành tiers scrape có mặt trái nào?**

**Đáp án:** nhiều nguồn cấu hình, khả năng duplicate scrape, cửa sổ PromQL/Grafana không đồng nhất và khó so sánh alert latency giữa jobs.

**25. Nếu muốn xem scrape interval thực đang áp dụng cho từng target, dùng API nào?**

**Đáp án:** <code>GET /api/v1/targets</code>; xem <code>scrapeInterval</code>, <code>scrapeTimeout</code>, <code>lastScrapeDuration</code>, <code>health</code>.

**26. Có thể suy số samples/s toàn cụm bằng cách lấy tổng samples mỗi scrape chia 15s không?**

**Đáp án:** không nếu các jobs có interval khác nhau. Dùng tổng theo từng job/target và đối chiếu append-rate metrics.

**27. Tăng scrape frequency giúp sửa metric có nhãn <code>request_id</code> vô hạn không?**

**Đáp án:** không. Nó còn làm dữ liệu tăng nhanh hơn; giải pháp là sửa nhãn/metric cardinality tại nguồn.

**28. Khi một change scrape interval làm mất dữ liệu Grafana và tăng <code>up=0</code>, ưu tiên gì?**

**Đáp án:** kiểm tra runtime config/timeout/exporter response và **rollback** nếu quan sát xuống cấp; không tăng timeout vượt interval.

**29. Có phải tăng interval đồng nghĩa retention giữ được chính xác gấp đôi số ngày?**

**Đáp án:** không. Mặc dù sample bytes có thể giảm, index, WAL/head, blocks/compaction và cardinality vẫn ảnh hưởng. Retention time/size chính sách riêng quyết định thời gian giữ.

**30. Ba dấu hiệu phải đo sau canary scrape là gì?**

**Đáp án:** tối thiểu **scrape success/timeout, samples/s/series count, và độ đầy đủ của dashboard/alerts theo SLO**; thêm CPU/RAM/network/disk/remote backlog khi triển khai.

## 41. Checklist nghiệm thu cuối cho một scrape tier

| Nhóm | Câu hỏi PASS cần trả lời |
|---|---|
| **Nhu cầu** | Loại sự cố ngắn nhất cần phát hiện và SLO time-to-detect là gì? |
| **Metric semantics** | Gauge/Counter/histogram thay đổi ra sao giữa hai lần scrape? |
| **Targets** | Số targets thực/labels có bao nhiêu, có duplicates không? |
| **Cardinality** | Series/target, churn và nhãn vô hạn đã được xử lý? |
| **Endpoint** | Exporter có thể trả response trong timeout ở p95/p99 không? |
| **Interval/timeout** | Interval có đủ nhanh cho mục tiêu và timeout không vượt interval? |
| **Samples/s** | Phương án mới tăng/giảm bao nhiêu % so baseline? |
| **Network bytes** | Payload và overhead chịu được không, có collector nặng? |
| **TSDB** | Retention, WAL, head, compaction, disk và remote write còn headroom? |
| **PromQL** | Rate windows đủ raw samples, Counter xử lý resets đúng? |
| **Alerting** | Rule interval, for, No data và Alertmanager delay đã được kiểm? |
| **Grafana** | Scrape interval/Min step, rate_interval, refresh và step khớp? |
| **API readback** | /targets và runtime config phản ánh đúng job/target? |
| **Canary** | Tốc độ ingest, exporter load, samples completeness đều PASS? |
| **Rollback** | Có owner, bản config cũ, trigger dừng và phê duyệt rollout? |


## 42. Tài liệu chính thức cần đối chiếu khi triển khai

Khi cấu hình thực tế, đọc tài liệu **đúng phiên bản Prometheus, Grafana, Prometheus Operator** đang chạy. Các nguồn chính:

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): global/job <code>scrape_interval</code>, <code>scrape_timeout</code>, rules evaluation, sample/target limits, target/metric relabeling, nhãn nội bộ.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): <code>up</code>, <code>scrape_duration_seconds</code>, <code>scrape_samples_scraped</code>, <code>scrape_samples_post_metric_relabeling</code>, <code>scrape_series_added</code>.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): trạng thái <code>/api/v1/targets</code>, <code>scrapeInterval</code>, <code>scrapeTimeout</code>, status/buildinfo/config và query_range.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): samples/giây, bytes/sample, TSDB WAL/head/blocks, cardinality, sizing và retention.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>irate</code>, <code>max_over_time</code>, <code>quantile_over_time</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range/instant selectors, timestamps, lookback, staleness và query step.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): Counter/Gauge/histogram semantics, nhãn hữu hạn, overhead và ứng dụng exporter.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): label contract, tránh cardinality vô hạn.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule group interval và ghi kết quả tính trước.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, <code>keep_firing_for</code> và vòng đời alert.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): trạng thái tính năng <code>extra_scrape_metrics</code> và chuyển sang config option tương ứng.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validate cấu hình trước khi thay đổi.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): <code>$__interval</code>, <code>$__rate_interval</code> và công thức liên quan scrape interval.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): thiết lập Scrape interval của datasource/Min step, query timeout.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): scrape interval mismatch, No data, rate-window issues.
- [Prometheus Operator — API documentation](https://prometheus-operator.dev/docs/api-reference/api/): kiểm tra <code>ServiceMonitor</code>/<code>PodMonitor</code> schema của phiên bản đang dùng.

Lưu ý các ví dụ HTTP URL <code>127.0.0.1:9090</code>, <code>checkout-a:8080</code>, metric names, số targets và tốc độ samples trong bài **chỉ để học**, không phải dữ liệu đã được truy xuất từ production. Worker không chạy Prometheus thực và không sửa bất kỳ tệp cấu hình deployment nào.

## 43. Kết luận

Chọn <code>scrape_interval</code> là bài toán **đổi chi phí lấy độ phân giải quan sát**. Interval ngắn hơn tạo nhiều samples, tăng HTTP requests/exporter load, network, TSDB và remote write; nó cũng làm Gauge có thêm cơ hội được ghi nhận các biến động ngắn. Interval dài hơn tiết kiệm sample ingestion nhưng không giải quyết cardinality, có thể mất spike Gauge, khiến Counter rate windows thiếu samples và làm chậm thời điểm phát hiện target down.

Một quyết định tốt bắt đầu từ **sự cố nào cần phát hiện, bằng metric type nào, trong bao lâu**. Sau đó tính <code>Σ(targets × series/target ÷ interval)</code>, đo scrape duration p95/p99, timeout headroom, network/TSDB capacity và chia các jobs theo tiers. Cửa sổ <code>rate()</code>, lịch rule evaluation, alert <code>for</code>, Grafana <code>$__rate_interval</code> và dashboard refresh phải tương thích cadence mới. **Không dùng <code>step</code> hoặc refresh nhanh để giả lập raw samples không có.**

Khi có nhiều time series, **giảm nhãn không cần thiết và loại target/collector thừa** thường hiệu quả hơn việc chỉ kéo dài interval. Trước rollout, hãy đo baseline, kiểm tra <code>timeout ≤ interval</code>, validate bằng <code>promtool</code>, canary, readback <code>/api/v1/targets</code> và theo dõi cả hai mặt: **sức khỏe hệ thống Prometheus** và **khả năng quan sát đúng SLO**. Nếu một phương án tiết kiệm CPU nhưng làm báo động mất tín hiệu, nó chưa phải tối ưu hiệu năng thành công.
