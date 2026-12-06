# Phân biệt tải thu thập, ghi dữ liệu, đánh giá quy tắc và truy vấn

## 1. Cùng một Prometheus, bốn loại tải khác nhau

Nhóm vận hành phát hiện CPU của Prometheus tăng từ 1 lên 6 core sau khi một dashboard Grafana được mở. Một người đề xuất tăng `scrape_interval` từ 15 giây lên 60 giây; người khác muốn giảm thời gian lưu TSDB xuống ba ngày; người thứ ba cho rằng do Alertmanager. Nếu nguyên nhân thực sự là dashboard chạy hàng chục truy vấn PromQL trên 30 ngày với `step=5s`, cả ba đề xuất đều có thể **không xử lý đúng điểm nghẽn**.

Prometheus thường cùng lúc làm bốn nhóm việc:

1. **Thu thập (scrape):** tìm target, mở kết nối HTTP, tải và parse `/metrics`, áp dụng giới hạn và metric relabeling.
2. **Ghi dữ liệu (ingestion/TSDB):** tạo hoặc tìm time series, append samples vào Head, quản lý WAL/chunks, compaction và retention.
3. **Đánh giá quy tắc (rule evaluation):** chạy các biểu thức PromQL theo lịch cho recording rules và alerting rules; recording rules còn tạo samples mới.
4. **Truy vấn tương tác (query):** đáp ứng API `/api/v1/query` và `/api/v1/query_range` từ Grafana, người vận hành, scripts và các hệ thống khác.

Đây là **bốn nguồn tải có quan hệ nhưng không đồng nhất**. Scrape ít đi có thể giảm network/parse/ingest, song không nhất thiết sửa truy vấn quá nặng. Query chậm không nhất thiết có nghĩa WAL hỏng. Rule group chạy lâu có thể là do biểu thức phức tạp, ngay cả khi HTTP scrape nhanh.

Bài thuộc chương **Hiệu năng** trong module `OBSERVABILITY_METRICS_PROMETHEUS`, nơi Prometheus được học từ mô hình time series, scrape, discovery/relabeling, PromQL, recording/alerting rules, TSDB đến tích hợp Grafana, thiết kế labels và xử lý cardinality.

**Sau bài học, người học có thể:**

- Vẽ đường đi của một sample và chỉ đúng loại chi phí phát sinh tại từng bước.
- Đo tải scrape bằng `up`, `scrape_duration_seconds`, `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling`.
- Phân biệt **samples/s**, **active Head series**, **series churn**, WAL/chunk/compaction I/O.
- Giám sát rule group evaluation duration, missed iterations và failures.
- Phân tích tải query_range bằng thời gian, `step`, số series, số điểm và cửa sổ range selector.
- Lập giả thuyết có thể kiểm chứng thay vì chỉnh mọi tham số cùng lúc.
- Thực hiện lab với hai targets cùng lượng series nhưng khác scrape interval; đối chiếu recorded metrics với raw Counters.
- Viết runbook và kế hoạch tối ưu cân bằng giữa tài nguyên và chất lượng quan sát.

## 2. Bản đồ luồng dữ liệu và vị trí phát sinh tải

~~~mermaid
flowchart LR
    SD["Discovery / Relabel targets"] --> SC["Scrape HTTP + Parse"]
    EX["Exporter /metrics"] --> SC
    SC --> MR["Metric relabel / limits"]
    MR --> IN["TSDB appender"]
    IN --> HEAD["Head / Index / Chunks"]
    IN --> WAL["WAL"]
    HEAD --> BLK["Blocks / Compaction / Retention"]
    HEAD --> ENGINE["PromQL Engine"]
    BLK --> ENGINE
    ENGINE --> RULE["Rule groups theo evaluation interval"]
    RULE -->|"Recording samples"| IN
    RULE -->|"Firing alerts"| AM["Alertmanager"]
    ENGINE --> API["Query API / query_range"]
    API --> GF["Grafana / clients"]
~~~

**Chú ý vòng lặp recording rule → TSDB:** một rule vừa **đọc** nhiều series bằng PromQL vừa có thể **ghi** recorded samples mới. Alerting rule cũng tốn chi phí đánh giá, nhưng không ghi một sample đầu ra mới cho mỗi kết quả vào TSDB như recording rule; trạng thái alert và thông tin liên quan có cơ chế riêng.

| Nguồn tải | Tác nhân khởi phát | Phụ thuộc chính | Dấu hiệu thường thấy |
| --- | --- | --- | --- |
| **Scrape** | Scrape scheduler theo target/interval | Số targets, kích thước exposition, network, parse/relabel | Scrape duration tăng, sample count/scrape cao, target timeout |
| **Ingestion/TSDB** | Samples được chấp nhận sau scrape | Samples/giây, số series, churn, WAL/chunks, disk | Head series, append rate, RAM và WAL/I/O tăng |
| **Rule evaluation** | Evaluation scheduler của groups | Số rules/groups, chi phí PromQL, interval, labels | Rule duration sát interval, missed iterations/failures |
| **Query** | API/Graph/Grafana/users | Số queries, time range, step, series matched, range window | Query latency, CPU/RAM spike khi mở dashboard |

Một Prometheus có thể bottleneck ở nhiều hàng cùng lúc. Nếu query nặng gây CPU contention, nó có thể **làm rule evaluation chậm**, dù lúc đầu nguồn tải chỉ đến từ Grafana. Kết luận nguyên nhân cần quan sát theo **thời gian, phạm vi và thay đổi mới triển khai**, không chỉ nhìn một biểu đồ CPU.

## 3. Tải thu thập: target, scrape cadence và kích thước exposition

### 3.1. Công việc thực sự của một scrape

Với cấu hình:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: app-http
    static_configs:
      - targets:
          - api-a:8000
          - api-b:8000
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

Prometheus phải:

1. Biết target nào đang được quản lý qua discovery và target relabeling.
2. Thiết lập kết nối, gửi HTTP request và nhận response `/metrics`.
3. Đọc/giải mã exposition và kiểm tra metrics, labels, timestamps, giới hạn.
4. Áp dụng metric relabeling trước khi chấp nhận samples vào TSDB.
5. Tạo các metrics nội bộ của lượt scrape như `up` và thống kê số samples.

**Tải thu thập** phụ thuộc số targets, tốc độ scrape, khối lượng metrics một lần, payload size, chi phí network/parse và độ chậm của exporter. Nếu target cần 9,5 giây để trả lời với `scrape_timeout=10s`, việc query Grafana chưa chắc là thủ phạm.

### 3.2. Ước tính số lần scrape/giây

Nếu có `N` targets với interval `S` giây, tốc độ yêu cầu scrape gần đúng:

\[
\text{scrapes/s}\approx\frac{N}{S}.
\]

Giả sử 900 targets, mỗi target scrape 15 giây:

\[
\frac{900}{15}=60\ \text{scrapes/giây}.
\]

Đổi thành 30 giây, trong điều kiện số target không đổi:

\[
\frac{900}{30}=30\ \text{scrapes/giây}.
\]

Đây là **trung bình**, không phải số HTTP requests đang chạy đồng thời. Số scrapes concurrent phụ thuộc scheduler, độ dài mỗi scrape, số targets và thời điểm chạy. Nếu có 60 scrapes/giây, mỗi lượt trung bình mất 0,4 giây, mức concurrency lý thuyết xấp xỉ 24, nhưng thực tế có variance, timeouts và những đợt dồn.

### 3.3. Ước tính samples/giây từ scrape

Nếu mỗi target trả trung bình `M` samples và không bị drop:

\[
\text{samples/s}\approx\frac{N\times M}{S}.
\]

Ví dụ 900 targets × 2.000 samples/target mỗi 15 giây:

\[
\frac{900\times2000}{15}=120.000\ \text{samples/giây}.
\]

Nếu mỗi target trả 10.000 samples, tải dự kiến thành 600.000 samples/giây dù target count/interval không đổi. **Target count riêng lẻ không đủ để đo tải.**

Tải TSDB còn phụ thuộc samples có thực sự được ingest, series mới có phát sinh không và các mẫu bị từ chối. Các con số trên là **dự báo sơ bộ**, không thay số liệu thực `append rate`.

### 3.4. Bốn metrics kiểm tra scrape

~~~promql
# Target còn được quản lý và lần scrape gần nhất có thành công?
up{job="app-http"}

# Thời gian của lần scrape gần nhất, đơn vị giây.
scrape_duration_seconds{job="app-http"}

# Số samples exporter trả trong một lần scrape.
scrape_samples_scraped{job="app-http"}

# Số samples còn lại sau metric relabeling của lần scrape.
scrape_samples_post_metric_relabeling{job="app-http"}
~~~

| Metric | Loại ngữ nghĩa | Điều cần nhớ |
| --- | --- | --- |
| `up` | 0 hoặc 1 theo lượt scrape | `up=1` không chứng minh API business hoạt động |
| `scrape_duration_seconds` | Gauge phản ánh thời lượng scrape gần nhất | Không phải query latency |
| `scrape_samples_scraped` | Gauge về số sample trong lần scrape gần nhất | Không phải Counter tích lũy requests |
| `scrape_samples_post_metric_relabeling` | Gauge về samples sau filter | Không đồng nghĩa tổng số samples đã commit thành công |

Các metrics kể trên thường được Prometheus tạo gắn với target và có thể hiện diện trong TSDB nếu cấu hình phù hợp. Cần xác minh tên/labels ở phiên bản đang chạy.

### 3.5. Phát hiện targets có lượt scrape chậm

~~~promql
topk(
  10,
  scrape_duration_seconds{job="app-http"}
)
~~~

Nếu scrape duration gần bằng timeout, xem thêm timeout config và tốc độ/size của endpoint exporter. Một phép kiểm tra tỷ lệ, ở môi trường có `scrape_timeout_seconds`:

~~~promql
scrape_duration_seconds{job="app-http"}
/
scrape_timeout_seconds{job="app-http"}
~~~

Đây là **mức gần timeout của scrape**, không phải CPU%. Một target 95% timeout cần được xem xét dù tổng TSDB samples/s chưa cao.

### 3.6. Drop targets khác với drop metrics

**Target relabeling (`relabel_configs`)** có thể loại hẳn target trước scrape. Điều này giảm HTTP requests, network payload, parse và ingestion cho target ấy:

~~~yaml
scrape_configs:
  - job_name: nodes
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
~~~

**Metric relabeling (`metric_relabel_configs`)** diễn ra sau khi response đã được tải/parse. Drop metric tại đây giúp giảm số samples chuyển vào TSDB và cardinality lưu trữ, nhưng **không loại bỏ chi phí exporter sinh metric, mạng tải payload và phần parse trước relabel**.

~~~yaml
scrape_configs:
  - job_name: app-http
    static_configs:
      - targets: ["api-a:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'experimental_.*'
        action: drop
~~~

Vì vậy nếu bottleneck là CPU của exporter hoặc network payload quá lớn, hãy sửa **instrumentation** hoặc giảm/bỏ targets từ đầu; không kỳ vọng metric relabeling giải quyết toàn bộ tải scrape.

### 3.7. Tăng scrape interval có đánh đổi

Tăng `scrape_interval` từ 15s lên 60s có thể giảm trung bình số scrapes/s và samples/s khoảng bốn lần **nếu các điều kiện khác giữ nguyên**. Nhưng:

- Mất độ phân giải của biến động ngắn hơn một phút.
- `rate(counter[1m])` có thể không đủ samples, tạo No data hoặc ước lượng kém.
- Alerting rules dùng `rate[5m]` phản ứng khác trước với ít mẫu hơn.
- Counter reset/scrape gaps ngắn có thể khó phát hiện hơn.
- SLI, latency histograms và runbooks nhạy thời gian cần được đánh giá lại.

Không tăng scrape interval một cách đồng loạt chỉ vì CPU cao; trước tiên xác định CPU đang dành cho scrape, rule evaluation, query hay TSDB.

## 4. Tải ghi dữ liệu: samples/s, Head series, churn và WAL

### 4.1. Ingestion bắt đầu sau khi dữ liệu được chọn giữ lại

Khi scrape response đã được xử lý, những samples hợp lệ được đưa vào TSDB appender. Phần lưu trữ:

- Tra cứu hoặc tạo **series identity** từ metric name + labels.
- Append samples vào **Head** và chunks.
- Duy trì dữ liệu phục hồi trong **WAL**/các cấu trúc liên quan.
- Quản lý Head chunks, nén và compaction thành persistent blocks.
- Loại bỏ dữ liệu cũ theo retention và quản lý index/disk.

**Head không chỉ là RAM:** series index và active chunks tiêu thụ bộ nhớ, còn các chunks Head cũ có thể được mmap từ `chunks_head/`. WAL phục vụ phục hồi sau restart, không phải nguồn chính để query lịch sử.

### 4.2. Samples/s và series count không phải cùng một số

| Workload | Số series | Scrape interval | Tốc độ mẫu gần đúng |
| --- | ---: | ---: | ---: |
| A | 1.000 | 1s | 1.000 samples/s |
| B | 10.000 | 15s | 667 samples/s |
| C | 100.000 | 60s | 1.667 samples/s |

Workload B có samples/s **thấp hơn A**, nhưng phải quản lý **10 lần số identity**. Workload C có số series rất lớn dù mỗi series ít samples. Head memory, WAL metadata, index và startup replay chịu ảnh hưởng mạnh của series count/churn, không thể đo chỉ bằng samples/s.

### 4.3. Series churn: cùng số samples/s nhưng đắt hơn

Khi instrumentation dùng nhãn:

~~~text
http_requests_total{request_id="2e9f...",status="200"} 1
http_requests_total{request_id="4ca1...",status="200"} 1
http_requests_total{request_id="d103...",status="200"} 1
~~~

mỗi request tạo **một series mới**. Dù throughput không đổi, hệ thống liên tục tạo series labels/index/WAL references; Head có thể tăng memory và startup replay chậm hơn.

Thay bằng labels hữu hạn:

~~~text
http_requests_total{route="/api/orders/{id}",method="GET",status_class="2xx"} 420980
~~~

**Không** dùng raw URL, user ID, email, order ID, token, session ID, request ID hoặc exception message làm label để truy vết request riêng. Trace/log là kênh phù hợp hơn cho chi tiết từng request.

### 4.4. Metrics tiêu biểu của ingestion/Head

~~~promql
# Số series Head đang quản lý.
prometheus_tsdb_head_series

# Số chunks thuộc Head.
prometheus_tsdb_head_chunks

# Samples thực sự được append vào TSDB mỗi giây (nếu version có metric).
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Tốc độ tạo series mới, khi metric có ở version tương ứng.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Đọc kết hợp:

- `append rate` tăng, `head_series` gần ổn định: tải chủ yếu từ **mỗi series được scrape thường xuyên hơn** hoặc nhiều samples/series.
- `head_series` tăng và `created rate` cao: có thể do **cardinality/churn** mới; kiểm tra labels.
- `head_chunks` tăng: số chunks liên quan Head tăng; xem compaction, sample rate và ingestion.
- RAM tăng khi query traffic không đổi nhưng Head series tăng: ingestion/cardinality là giả thuyết mạnh hơn.

Tên và cách xuất một số self-metrics có thể thay đổi theo phiên bản; nếu query rỗng, xác minh `/metrics` của chính Prometheus, **không tự điền zero**.

### 4.5. WAL, disk và compaction là chi phí của ingestion

Tăng samples/s làm phát sinh ghi WAL, chunks và công việc lưu trữ. Series churn còn tăng chi phí ghi metadata và index. Các persistent blocks được tạo/compact theo lịch và chính sách TSDB, có thể gây những **đợt tăng CPU/I/O** không trùng hoàn toàn với scrape spikes.

Các chi phí cần xem:

| Thành phần | Khi nào dễ tăng | Kiểm tra |
| --- | --- | --- |
| Head index/RAM | Tạo nhiều series và labels | `head_series`, process RSS, series churn |
| WAL I/O | Tốc độ append/metadata cao | TSDB logs, disk I/O, WAL metrics theo version |
| Head chunks / mmap | Nhiều samples trong cửa sổ Head | `head_chunks`, disk `chunks_head/` đọc an toàn |
| Compaction CPU/I/O | Đến chu kỳ đóng/gộp blocks, dataset lớn | Compaction metrics/logs, disk headroom |
| Retention | Dữ liệu cũ tới hạn xóa | Storage path, block metadata, free space |

**Không xóa `wal/`, `chunks_head/` hoặc blocks của TSDB đang chạy để “tăng hiệu năng”.** Xóa tay có thể làm mất dữ liệu hoặc phá khả năng khôi phục. Nếu disk hết chỗ, cần một runbook lưu trữ chuyên biệt có backup và owner thay đổi.

### 4.6. Metric relabeling tác động ingestion nhưng không làm miễn phí

Nếu exporter trả 10.000 samples/scrape mà metric relabeling loại 8.000, có thể quan sát:

~~~text
scrape_samples_scraped                   ≈ 10000
scrape_samples_post_metric_relabeling    ≈  2000
~~~

Chênh lệch phản ánh tác dụng filter, không phải chứng minh network/công việc parse giảm 80%. Nếu giảm dữ liệu cần ghi là mục tiêu, metric relabeling có ích; nếu giảm CPU exporter hoặc băng thông là mục tiêu, nên sửa metric source hoặc target scheduling.

## 5. Tải đánh giá quy tắc: PromQL chạy theo lịch

### 5.1. Rule evaluator là một workload riêng

Một recording rule:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="app-http"}[5m])
          )
~~~

Mỗi 30 giây, Prometheus chạy một truy vấn PromQL để tính RPS, rồi ghi **recorded samples mới**. Nếu biểu thức phải quét hàng triệu raw samples hoặc output giữ hàng chục nghìn labels, rule vừa làm tăng CPU truy vấn, vừa tạo ingestion bổ sung.

Một alerting rule:

~~~yaml
groups:
  - name: checkout-errors
    interval: 30s
    rules:
      - alert: Checkout5xxRatioHigh
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{job="app-http",status=~"5.."}[5m])
            )
            /
            sum by (service) (
              rate(http_requests_total{job="app-http"}[5m])
            )
          ) > 0.03
        for: 5m
        labels:
          severity: warning
          team: payments
~~~

Alerting rule dùng engine để tính và giữ trạng thái pending/firing. Alertmanager chỉ xử lý **routing/grouping/silence/inhibition/notification**, không thay Prometheus chạy điều kiện này. Rule chậm không thể sửa bằng cách tăng `group_wait` của Alertmanager.

### 5.2. Rule group interval và chi phí

Với 120 rules, đánh giá mỗi 15 giây:

\[
\frac{120}{15}=8\ \text{rule evaluations/giây}
\]

về trung bình. Chuyển toàn bộ sang 5 giây:

\[
\frac{120}{5}=24\ \text{rule evaluations/giây}.
\]

Chi phí thực còn phụ thuộc số series và khoảng `[W]` của từng expression; một rule query rất đắt có thể lớn hơn hàng chục rules đơn giản. Tăng tần suất evaluation làm tăng công việc **ngay cả khi scrape interval không đổi**.

### 5.3. Duration, missed iterations và failures

Các tên self-metrics phổ biến, cần xác minh trên bản Prometheus đang chạy:

~~~promql
# Thời gian một lần group evaluation gần nhất, giây.
prometheus_rule_group_last_duration_seconds

# Interval cấu hình của group, nếu metric có.
prometheus_rule_group_interval_seconds

# Số lần group không kịp chạy, xem tốc độ trong 5 phút.
rate(prometheus_rule_group_iterations_missed_total[5m])

# Các lần evaluate rules bị lỗi.
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

Nếu group duration thường xuyên sát hoặc vượt group interval, có nguy cơ **missed iterations** và khoảng trống recorded samples; alert firing có thể bị chậm hoặc thiếu liên tục. Có thể xem thêm `/rules`, `/api/v1/rules` và logs để xác định group/rule thật.

### 5.4. Tỷ lệ thời gian đánh giá / interval

~~~promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
~~~

Ví dụ duration 9 giây, interval 10 giây → tỷ lệ 0,9 (90% interval). Đây là **mức chiếm thời lượng của một lần đánh giá**, không phải CPU utilization theo phần trăm và không chứng minh một core đang bận 90%. Hệ thống có nhiều groups, query concurrency và scheduler khác nhau.

Vì metric names/labels có thể thay đổi, điều kiện tiên quyết là cả hai series match và cùng group instance; kiểm tra raw labels trước khi dùng biểu thức vào alert.

### 5.5. Tối ưu rule đúng cách

- **Chia nhỏ vấn đề:** một rule thật sự chậm hay tất cả groups đều trễ do CPU/TSDB contention?
- **Giữ scope chặt:** `job/environment/service` trước aggregation, tránh regex quét mọi series nếu không cần.
- **Rate trước rồi sum:** Counters phải được `rate` theo từng series trước aggregation để xử lý resets.
- **Lưu kết quả có giá trị:** recording rule giúp giảm chi phí những query lặp lại, nhưng chính nó cũng tốn compute/storage.
- **Không dùng interval quá ngắn:** cân đối scrape cadence, độ mới dữ liệu cần có và chi phí.
- **Giữ output labels có kiểm soát:** `sum by(service,environment)` có thể ít series hơn `sum by(service,instance,route,method,status)`.
- **Kiểm tra consumers:** dashboard hoặc alert phụ thuộc recording series mới có thể thiếu lịch sử trước ngày rule được thêm; không tự backfill.

## 6. Tải truy vấn: query_range, thời gian, step và series cardinality

### 6.1. Cùng biểu thức, hai mức tải khác nhau

Một query:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

có thể được gọi dưới dạng instant query tại thời điểm hiện tại hoặc range query đánh giá hàng nghìn thời điểm. Query API:

~~~text
GET /api/v1/query?query=...

GET /api/v1/query_range?query=...&start=...&end=...&step=...
~~~

**Instant query** đánh giá tại một mốc. **Range query** đánh giá cùng biểu thức tại nhiều mốc trong khoảng đã chọn. Một query_range với nhiều điểm có thể tốn tài nguyên đáng kể dù PromQL giống hệt.

### 6.2. Bước query (step) và số mốc đánh giá

Với time range 24h và step 15s:

\[
\frac{86.400}{15}=5.760\ \text{khoảng},
\]

tương đương khoảng 5.761 mốc đánh giá nếu bao gồm cả start/end đã căn đúng. Nếu step 2 phút:

\[
\frac{86.400}{120}=720\ \text{khoảng},
\]

tương đương khoảng 721 mốc. Số lượng điểm có thể giảm khoảng tám lần, nhưng **không đổi tốc độ scrape hay samples đã lưu**.

Nếu đầu ra có 500 series, số điểm trả về xấp xỉ:

\[
500\times5761\approx2{,}88\ \text{triệu điểm}
\]

ở step 15s, so với khoảng 360.500 điểm ở step 2m. Đây mới là kích thước **kết quả**; PromQL còn phải đọc/rà raw series theo cửa sổ tính toán.

### 6.3. Cửa sổ rate và step là hai tham số riêng

~~~promql
rate(http_requests_total[5m])
~~~

`[5m]` là cửa sổ đọc samples cho **mỗi lần đánh giá**, còn `step` là độ cách nhau giữa những lần đánh giá trong query_range. Giảm step từ 60s xuống 5s không khiến Prometheus scrape thêm samples nhưng có thể làm PromQL cần tính nhiều mốc hơn. Tăng `[5m]` thành `[1h]` sẽ làm mỗi mốc nhìn nhiều samples hơn và làm mượt traffic, ngay cả khi step giữ nguyên.

Trong Grafana:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

`$__rate_interval` là biến **do Grafana nội suy**, nhằm chọn cửa sổ phù hợp với step/scrape interval mà Grafana biết. **Không dùng `$__rate_interval` trong file recording/alerting rules của Prometheus** vì server rule evaluator không hiểu biến Grafana.

### 6.4. Một dashboard có thể tạo rất nhiều query traffic

Ví dụ:

~~~text
30 panels mỗi dashboard
10 người mở đồng thời
refresh mỗi 5s
trung bình 1 PromQL request cho mỗi panel/lượt
~~~

Số query requests trung bình lý thuyết:

\[
\frac{30\times10}{5}=60\ \text{requests/giây}.
\]

Thực tế còn caching, collapsed panels, query batching và retry; một panel cũng có thể sinh **nhiều queries**. Không dùng số 60 làm benchmark chắc chắn. Nhưng ví dụ cho thấy: **không thêm exporter mới, không thêm recording rule**, chỉ một dashboard refresh quá thường xuyên cũng có thể tăng query CPU mạnh.

### 6.5. Metrics query engine và HTTP

Những metrics thường hữu ích trên các phiên bản hỗ trợ:

~~~promql
# Số queries đang được engine xử lý.
prometheus_engine_queries

# Phân bố thời gian xử lý từng pha query, theo labels của phiên bản.
prometheus_engine_query_duration_seconds

# Tốc độ HTTP API requests theo handler; xem label thực tế.
rate(prometheus_http_requests_total[5m])

# Thời gian HTTP handler nhận request, nếu metric có.
prometheus_http_request_duration_seconds
~~~

Các tên/labels trên **phụ thuộc phiên bản**. Một số là Summary hoặc Histogram; **không lấy avg() của các quantile summaries giữa nhiều Prometheus instances** rồi coi đó là p95 toàn hệ thống. Nếu cần theo dõi endpoint query_range cụ thể, tìm đúng `handler` label thực tế bằng raw query trước khi lọc.

Ngoài Prometheus self-metrics, xem **Grafana Query Inspector**: biểu thức đã được nội suy, time range, step, số series/points, query duration, lỗi/warnings. Khi query latency tăng cùng số users mở dashboard mà scrape sample count vẫn ổn định, vấn đề ở **query workload** có cơ sở hơn.

### 6.6. Tham số bảo vệ query engine

Một số flags quan trọng (đọc tài liệu phiên bản trước khi dùng):

~~~text
--query.max-concurrency=20
--query.max-samples=50000000
--query.timeout=2m
--query.lookback-delta=5m
~~~

Đây là **ví dụ giá trị** để hiểu tham số, không phải lời khuyên đặt đồng loạt và không khẳng định đúng defaults của mọi phiên bản:

- `max-concurrency` hạn chế số query thực thi đồng thời; tăng quá cao có thể làm CPU/RAM cạnh tranh với scrape và rules.
- `max-samples` giới hạn số samples mà một query có thể tải/xử lý; tăng tùy tiện có thể đẩy tới OOM.
- `timeout` giới hạn thời gian query; tăng timeout không tự giảm CPU.
- `lookback-delta` ảnh hưởng cách instant selectors lấy sample gần nhất, **không** là nút tối ưu tốc độ chung.

Khi một query bị từ chối vì sample limit hoặc timeout, ưu tiên **giảm scope/cardinality/time range/step hoặc pre-aggregate đúng ngữ nghĩa** trước khi nới giới hạn.

### 6.7. Query nặng làm rule evaluation chậm

Prometheus dùng chung nhiều nguồn lực của process và TSDB. Một spike query_range có thể làm:

1. CPU tăng mạnh và memory working set mở rộng.
2. Disk/mmap reads tăng nếu query quét các blocks lớn.
3. Rule evaluator chậm, thậm chí missed iterations nếu resource contention nghiêm trọng.
4. Query alerting trễ và recorded samples mất mốc; Grafana có thể đồng thời timeout.

Như vậy, việc quan sát **rule duration tăng** không đủ để kết luận rule mới được thêm là nguyên nhân. Cần nhìn correlation với `engine queries`, Grafana refresh, scrape và TSDB I/O tại cùng thời điểm.

## 7. Bốn nguồn tải khi đặt lên cùng timeline

### 7.1. Lập bảng giả thuyết trước khi tối ưu

| Quan sát ban đầu | Nguồn tải đáng nghi | Chỉ số cần đối chiếu | Không nên vội làm |
| --- | --- | --- | --- |
| `scrape_duration_seconds` tăng ở một job | **Scrape**: exporter chậm, network, body lớn | `up`, duration, samples/scrape, logs exporter | Tăng `query.timeout` |
| Sample count/scrape tăng sau release | **Scrape + ingest** | Sample count trước/sau relabeling, Head append rate | Chỉ tăng máy Prometheus mà bỏ qua metric schema |
| Head series tăng liên tục, CPU/RAM/replay tăng | **Ingestion/cardinality** | `head_series`, created-series rate, labels mới | Giảm dashboard refresh mà không kiểm tra labels |
| Disk writes/compaction dồn vào từng đợt | **TSDB/WAL/compaction** | Disk I/O, free space, blocks, logs | Xóa thủ công `wal/` hoặc blocks |
| Rules trễ dù scrape healthy | **Rule evaluation** hoặc query contention | Group duration/interval, missed iterations, engine queries | Chỉnh Alertmanager silence/group_wait |
| CPU chỉ tăng khi Grafana mở | **Query** | Queries active, HTTP API duration, step, selected series | Tăng scrape interval cho toàn hệ thống |
| Query 30 ngày timeout nhưng 5 phút nhanh | **Query volume / retention** | start/end/step, raw series matched, storage/query limits | Nới `max-samples` vô hạn |
| 5xx SLI bỗng đẹp sau khi mất exporter | **Mất coverage** chứ không phải tối ưu thành công | `up`, expected targets, denominator | Điền no-data thành 0 lỗi |
| Alert không gửi khi server quá tải | **Rule pipeline/query contention/network** | Rule errors/missed iterations, Alertmanager delivery | Tăng ngưỡng alert mà không đo nguyên nhân |

Một triệu samples/s được ingest là lượng công việc khác với một triệu samples được query đọc lại nhiều lần. Các counters/summaries/gauges chỉ có ý nghĩa nếu biết **đang đo tầng nào** và **trên khoảng thời gian nào**.

### 7.2. Timeline mẫu của một đợt CPU spike

~~~text
09:00  Scrape sample count ổn định; Head series ≈100k
09:15  Rule evaluation duration ổn định ở 0.3s/group
09:30  15 người mở Grafana dashboard 30 ngày, refresh mỗi 10s
09:31  prometheus_engine_queries và query duration tăng
09:31  CPU tăng; rule group duration tăng theo
09:32  Một số rules missed iterations; scrape duration bắt đầu có tail xấu
09:40  Giảm truy vấn quá rộng/đổi step hợp lý; query load giảm
09:42  Rule duration và CPU hồi phục, không đổi exporter nào
~~~

Đây là **kịch bản giả định**, không phải dữ liệu lấy từ production. Từ timeline này, có thể đặt giả thuyết query workload là **nguồn khởi phát**, còn rule lateness/scrape slowness là **hệ quả contention**. Phải so sánh với log deploy, thay đổi traffic và telemetry thực trước khi khẳng định.

### 7.3. Khi nhiều thay đổi cùng xảy ra

Nếu đúng 09:30 vừa rollout exporter, thêm 50 recording rules và bật dashboard mới, hãy **tách thay đổi thành phép thử có kiểm soát**:

1. So sample count/target và series count trước–sau rollout.
2. So rule groups mới với group durations/missed iterations.
3. So active queries/API request rate và Grafana Query Inspector.
4. So disk/WAL/I/O và memory trước–sau.
5. Tắt/canary **một thay đổi trong lab hoặc môi trường an toàn**, không sửa ba biến đồng thời ở production.

Mục tiêu là xác định nguyên nhân và đánh đổi; “CPU giảm sau khi xóa dashboard” không chứng minh exporter có cardinality an toàn.

## 8. Một bảng PromQL quan sát bốn loại tải

Một **performance dashboard** của Prometheus nên đặt cạnh nhau các nhóm tín hiệu, thay vì chỉ có một biểu đồ CPU/RAM. Ví dụ dưới đây giả định Prometheus **tự scrape chính nó** với job `prometheus`:

~~~yaml
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

### 8.1. Nhóm scrape

~~~promql
# Chỉ số target đang UP, phân nhóm job.
sum by (job) (up)

# Số target scrape thất bại nhưng vẫn được discovery quản lý.
# Phép so sánh == bool tạo 1 cho DOWN, 0 cho UP.
sum by (job) (up == bool 0)

# 10 scrape durations dài nhất.
topk(10, scrape_duration_seconds)

# Tổng samples từ các target sau relabeling ở lần scrape gần nhất.
sum by (job) (scrape_samples_post_metric_relabeling)

# Chênh lệch samples trước và sau metric relabeling.
sum by (job) (
  scrape_samples_scraped - scrape_samples_post_metric_relabeling
)
~~~

Giá trị `sum(scrape_samples_post_metric_relabeling)` là **số samples trên các lần scrape gần nhất**, không phải “ingest samples/second” chính xác nếu các jobs có interval khác nhau. Một job scrape 5s cần trọng số thời gian khác job 60s; để đo **toàn bộ TSDB append rate thực** hãy dùng self-metric của Head.

### 8.2. Nhóm ingestion

~~~promql
prometheus_tsdb_head_series

prometheus_tsdb_head_chunks

rate(prometheus_tsdb_head_samples_appended_total[5m])

rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Nên vẽ **tốc độ samples/s** và **Head series count** trên hai panel/đơn vị khác nhau. Nếu một giá trị tăng mà giá trị kia không tăng, đó là tín hiệu giúp phân biệt nhiều samples/series với series churn.

### 8.3. Nhóm rule evaluation

~~~promql
prometheus_rule_group_last_duration_seconds

prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds

rate(prometheus_rule_group_iterations_missed_total[5m])

rate(prometheus_rule_evaluation_failures_total[5m])
~~~

Đặt group name/file labels thực tế lên legend; dashboard chỉ vẽ tổng failures có thể che một group lỗi nặng trong nhiều groups. Một ratio duration/interval lớn không phải 90% CPU, mà là **cảnh báo khả năng không hoàn thành evaluation đúng lịch**.

### 8.4. Nhóm query

~~~promql
prometheus_engine_queries

prometheus_engine_query_duration_seconds

rate(prometheus_http_requests_total[5m])
~~~

Với `prometheus_engine_query_duration_seconds`, nhiều bản có các labels **phase/slice** và dạng Summary; hãy kiểm tra raw metrics và cách tổng hợp đúng trước khi dùng các quantile đã được server xuất. Với API HTTP, xác định `handler` cho `query` và `query_range` ở phiên bản cụ thể để phân tích nguồn tải; đừng viết một filter handler đoán mò rồi hiểu kết quả rỗng là không có queries.

### 8.5. CPU, RAM, filesystem và logs là tín hiệu ngang

~~~promql
# CPU process theo đơn vị core-seconds/second, thường diễn giải là cores dùng.
rate(process_cpu_seconds_total{job="prometheus"}[5m])

# Resident memory của process, bytes.
process_resident_memory_bytes{job="prometheus"}

# Thời gian kể từ lúc process khởi động (giây).
time() - process_start_time_seconds{job="prometheus"}
~~~

Với host/volume:

- Dùng node exporter hoặc hệ thống hạ tầng để đo disk free, disk write latency, read-only errors.
- Đọc logs về scrape timeouts, WAL replay, TSDB compaction, rule evaluation failures và query errors.
- Xem dashboards trước/sau deploy cùng một time range.
- Đọc Grafana Query Inspector để lấy **PromQL sau khi variables được nội suy**.
- Theo dõi **độ đầy đủ của chính telemetry**; nếu Prometheus chết hẳn, nó không tiếp tục đánh giá alerts của mình.

### 8.6. Đơn vị và các sai lầm thống kê

| Biểu thức | Đơn vị đúng | Lỗi dễ gặp |
| --- | --- | --- |
| `scrape_duration_seconds` | Giây/lượt scrape | Gọi là latency của request business |
| `scrape_samples_scraped` | Samples/lượt scrape gần nhất | Gọi là samples/giây |
| `rate(tsdb_appended_total[5m])` | Samples/giây | Gọi là số time series |
| `prometheus_tsdb_head_series` | Series | Gọi là số targets |
| `rule_group_last_duration_seconds` | Giây/lần đánh giá | Gọi là CPU% |
| `prometheus_engine_queries` | Số queries đang active | Gọi là query requests/s |
| `rate(process_cpu_seconds_total[5m])` | CPU cores tương đương | Nhân 100 rồi gọi số phần trăm của cả máy nhiều core mà không ghi rõ |
| `process_resident_memory_bytes` | Bytes RAM cư trú | Gọi là kích thước toàn TSDB trên disk |

## 9. Các nút tối ưu và tác động thật

### 9.1. Tối ưu scrape

| Hành động | Giảm được | Có thể đánh đổi |
| --- | --- | --- |
| Bỏ target không cần bằng discovery/target relabel | Network, parse, ingest | Mất coverage nếu chọn sai |
| Tăng scrape interval có chọn lọc | Scrapes/s, samples/s, disk | Mất độ phân giải, `rate` cần W dài hơn |
| Giảm metric family từ exporter | Payload, parse, TSDB | Mất dimension phục vụ debug nếu loại nhầm |
| Metric relabel drop series ít dùng | Phần ingestion/storage sau filter | Không xóa chi phí exporter/network/parse ban đầu |
| Giảm histogram buckets hợp lý | Số series và payload | Độ chính xác phân vị/SLI tại threshold |
| Giữ `scrape_timeout` hợp lý | Phát hiện target quá chậm, giới hạn lượt scrape | Timeout quá thấp làm scrape false negative |

Nếu mục tiêu là **request-based latency SLO ≤300ms**, không loại bucket `le="0.3"` chỉ vì tiết kiệm vài series; nó là dữ liệu thiết yếu cho SLI. Đừng đổi khả năng đo SLO lấy một bảng CPU xanh.

### 9.2. Tối ưu ingestion/TSDB

| Hành động | Giảm được | Điều cần kiểm tra |
| --- | --- | --- |
| Chuẩn hóa labels hữu hạn | Head cardinality/churn/index/WAL | Vẫn đủ service,route template,method,status class |
| Loại user ID/request ID/raw URL từ labels | Series explosion và rủi ro PII | Dùng traces/logs để tìm từng request |
| Loại metrics không có consumer | Ingestion, retention, remote write | Inventory dashboard/alerts/rules trước khi drop |
| Điều chỉnh retention có kế hoạch | Số blocks/disk dài hạn | Cửa sổ SLO, lịch sử forensic, backup |
| Tối ưu WAL/disk bằng hạ tầng đúng | I/O latency và recovery | Không xóa trực tiếp WAL/blocks |
| Chia workload hợp lý qua nhiều Prometheus/shards | Mỗi instance ingest/Head nhỏ hơn | Tổng vận hành, rules, query federation/dedup |

Retention ngắn giúp giảm **lịch sử lưu lâu**, nhưng **không tự sửa Head series count của các series mới có cardinality rất cao**. Nếu nguồn tạo 1 triệu series trong vài phút, vấn đề Head/WAL xảy ra trước khi retention ngày/tuần kịp giải quyết.

### 9.3. Tối ưu rule evaluation

- Đo duration/interval của **từng group** trước khi thay đổi.
- Tách rules thực sự nặng; lọc scope/job/service chính xác trước aggregation.
- Sử dụng recording rules **có chủ đích** cho biểu thức nhiều consumers dùng lại.
- Giảm output labels không cần (thường dùng `sum by(service,environment)`).
- Tăng evaluation interval cho rules không cần phản ứng nhanh, nhưng đánh giá độ trễ cảnh báo/recorded cadence.
- Không tạo nhiều bản sao cùng một expensive expression nếu có thể tái sử dụng recording series nhất quán.
- Khi sửa/chuyển tên recording rule, kế hoạch migration phải xử lý việc metric mới **không tự có lịch sử trước đó**.

### 9.4. Tối ưu query/API/Grafana

- Thu hẹp `job/environment/service` và labels selector.
- Giới hạn time range theo nhu cầu điều tra, không mặc định 30 ngày cho mọi panel.
- Điều chỉnh `step`/Max data points để tránh hàng triệu điểm kết quả không cần thiết.
- Dùng `$__rate_interval` trong **Grafana visualization**, kiểm tra scrape interval giả định.
- Tránh refresh quá nhanh với nhiều panels/người dùng; xem caching/recording/backend phù hợp.
- Chọn recording rules cho truy vấn lặp lại nặng, nhưng bảo toàn ngữ nghĩa và history requirements.
- Nếu cần SLO 30 ngày, tổng hợp **tử số và mẫu số** của request-based ratio, không đơn giản bình quân các ratios 5 phút.

### 9.5. Tối ưu query bằng recording rule có đánh đổi

Một dashboard lặp lại:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

có thể được chuyển thành recording rule:

~~~yaml
groups:
  - name: dashboard-traffic
    interval: 30s
    rules:
      - record: service_env:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{environment="prod"}[5m])
          )
~~~

Dashboard mới chỉ query:

~~~promql
service_env:http_requests:rate5m
~~~

Ưu điểm: query dashboard nhẹ hơn nếu output ít series và nhiều consumers tái sử dụng. Đánh đổi: cứ mỗi 30s vẫn chạy expression ở rule evaluator, thêm recorded samples, và **không tự có dữ liệu quá khứ** trước khi bật. Nếu dashboard chỉ mở một lần mỗi tháng, recording có thể **tốn tài nguyên thường xuyên hơn** so với query trực tiếp khi cần.

## 10. Bài toán định lượng tổng hợp: targets, series, rules, dashboards

Giả sử một cụm thử nghiệm:

~~~text
120 targets
3.000 series/target
scrape interval = 20s
60 recording/alert rules, đánh giá mỗi 30s
8 Grafana dashboards; mỗi dashboard 20 panels
5 người dùng mở một dashboard mỗi người, refresh 10s
~~~

### 10.1. Thu thập và ghi

~~~text
scrapes/s ≈ 120 / 20 = 6
samples/s trước filter ≈ 120 × 3.000 / 20 = 18.000
Tổng series danh nghĩa ≈ 120 × 3.000 = 360.000
~~~

Đây chỉ là ước tính **nếu mỗi target có 3.000 series khác identity**. Nếu relabeling drop 50% samples, lượng ingest dự kiến giảm, nhưng network/parse scrape vẫn còn. Nếu nhiều series liên tục đổi nhãn, created-series rate có thể tăng cao dù tổng sample count tương đương.

### 10.2. Rule evaluation

~~~text
60 rules / 30s ≈ 2 rule evaluations/s
~~~

Số hai **không đủ để dự đoán CPU**: một rule truy vấn 30 ngày trên nhiều triệu series có thể đắt hơn 60 rules đơn giản. Cần đo group duration và query complexity, không chỉ đếm số YAML rules.

### 10.3. Query traffic

Giả sử 5 người, mỗi người mở một dashboard 20 panels, mỗi panel một query, refresh 10s:

~~~text
queries/s ≈ 5 × 20 / 10 = 10
~~~

Nếu mỗi query_range đánh giá 2.000 timestamps trên 100 series, tổng số **output samples lý thuyết trên một lượt refresh** có thể rất lớn. Nhưng output count không phản ánh toàn bộ query CPU; các phép toán join, regex, histogram buckets và raw scan còn tạo chi phí bên trong.

### 10.4. Quyết định thay đổi dựa trên kết quả đo

| Nếu đang thấy... | Phương án thử trước | Kiểm chứng sau thay đổi |
| --- | --- | --- |
| Sample count cao và ingest disk pressure | Cắt metrics không cần, giảm label cardinality hoặc tăng S cho jobs không nhạy | Samples/s, Head series, `up`, query fidelity |
| Head series tạo mới bùng nổ sau deploy | Sửa nhãn động tại instrumentation | Created rate, Head RAM, churn, queries cần nhãn |
| Group evaluation duration sát interval | Tối ưu rule expression/aggregation hoặc cadence | Missed iterations, rule duration và alert timing |
| CPU tăng chỉ khi dashboard 30d mở | Giảm query range, nâng step và lọc scope | Query duration, active queries, CPU và kết quả panel |
| Block compaction thất bại do đầy disk | Storage capacity/recovery plan | Free disk, compaction logs, retention và backups |

**Không giảm mức scrape của các SLO-critical metrics mà không kiểm tra hậu quả lên histogram buckets, `rate()`, latency và độ chính xác theo thời gian.**

## 11. Lab: tách tải scrape, ingestion, rule evaluation và query

### 11.1. Thiết kế thí nghiệm

Lab Docker Compose tạo:

- **`demo-fast`:** Python exporter công bố 250 Gauge series cùng một Counter; Prometheus scrape mỗi **5 giây**.
- **`demo-slow`:** Python exporter công bố **cùng số lượng Gauge series**, nhưng Prometheus scrape mỗi **30 giây**.
- **Prometheus:** scrape hai exporters và chính mình; ghi dữ liệu vào named volume; chạy hai rule groups.
- **Rule group nhanh:** đánh giá mỗi **15 giây**, lưu job-level RPS 2 phút.
- **Rule group chậm:** đánh giá mỗi **60 giây**, lưu tổng `demo_queue_depth` theo job.
- **Query workload:** thực hiện một vài truy vấn PromQL/HTTP API theo những `step` khác nhau để so query-side cost mà **không tạo flood load**.

Mục tiêu không phải benchmark tuyệt đối CPU/disk của mọi máy. Lab dùng số series có giới hạn, không yêu cầu tạo một triệu nhãn và không phát request traffic ra Internet trừ việc lấy image/package lúc khởi động.

### 11.2. Số liệu synthetic kỳ vọng

Exporter **fast** thêm 25 request events/tick 5 giây; exporter **slow** thêm 50 events/tick 5 giây:

| Profile | Status 200/tick | Status 500/tick | Tổng/tick | RPS kỳ vọng |
| --- | ---: | ---: | ---: | ---: |
| fast | 24 | 1 | 25 | **5 RPS** |
| slow | 48 | 2 | 50 | **10 RPS** |
| **Tổng** | 72 | 3 | 75 | **15 RPS** |

Tổng error ratio theo requests:

\[
\frac{3}{75}=0{,}04=4\%.
\]

Quan trọng: **cả hai exporters cập nhật Counters mỗi 5 giây**, nhưng Prometheus **scrape với cadence khác nhau**. Vì vậy dù samples/scrape từ hai targets xấp xỉ nhau, fast target tạo nhiều **scraped samples trên một phút** hơn.

Nếu mỗi exporter có 250 `demo_queue_depth` series ổn định:

\[
\text{fast Gauge samples/min}\approx250\times\frac{60}{5}=3.000,
\]

\[
\text{slow Gauge samples/min}\approx250\times\frac{60}{30}=500.
\]

Chênh lệch xấp xỉ **6 lần**, chưa tính Counters, Python/process runtime metrics, Prometheus self-scrape và các recorded samples. Cùng một metric family có thể tạo **nhiều tải ingest hơn chỉ vì scrape interval ngắn hơn**.

### 11.3. File `app.py`: exporter có cardinality hữu hạn

~~~python
import os
import time
from prometheus_client import Counter, Gauge, start_http_server

PROFILE = os.getenv("PROFILE", "fast")
SERIES_COUNT = int(os.getenv("SERIES_COUNT", "250"))

if PROFILE not in ("fast", "slow"):
    raise ValueError("PROFILE must be fast or slow")
if not 1 <= SERIES_COUNT <= 2000:
    raise ValueError("For this lab, SERIES_COUNT must be in [1, 2000]")

EVENTS_PER_TICK = {
    "fast": {"200": 24, "500": 1},
    "slow": {"200": 48, "500": 2},
}

requests = Counter(
    "demo_requests",
    "Synthetic request events; not real business requests.",
    ["status"],
)
queue_depth = Gauge(
    "demo_queue_depth",
    "Synthetic gauge with bounded shard label cardinality.",
    ["shard"],
)
tick_number = Gauge(
    "demo_tick_number",
    "Synthetic tick index since exporter process start.",
)

# Khởi tạo một tập nhãn shard hữu hạn; KHÔNG tạo nhãn theo request ID.
shards = [
    queue_depth.labels(shard=f"s{i:04d}")
    for i in range(SERIES_COUNT)
]
ok = requests.labels(status="200")
errors = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")

tick = 0
while True:
    tick += 1
    ok.inc(EVENTS_PER_TICK[PROFILE]["200"])
    errors.inc(EVENTS_PER_TICK[PROFILE]["500"])
    for i, shard in enumerate(shards):
        shard.set((tick + i) % 17)
    tick_number.set(tick)
    time.sleep(5)
~~~

Giải thích:

- `demo_requests_total{status="200|500"}` là Counter, reset nếu Python process restart.
- `demo_queue_depth{shard="s0000" ...}` là 250 Gauge series mỗi exporter, được cập nhật mỗi 5s.
- `demo_tick_number` giúp xem exporter có đang tiến hành vòng lặp không.
- `shard` là tập giá trị **giới hạn** và ổn định. Không thay thành `request_id` ngẫu nhiên, vì lab không cần mô phỏng một sự cố cardinality nguy hiểm.
- `SERIES_COUNT` bị giới hạn ở 2.000 trong code để tránh chạy nhầm với hàng triệu series.

### 11.4. File `rules.yml`: hai rule groups khác cadence

~~~yaml
groups:
  - name: demo-fast-rule-group
    interval: 15s
    rules:
      - record: job:demo_requests:rate2m
        expr: |
          sum by (job) (
            rate(demo_requests_total{
              job=~"demo-fast|demo-slow"
            }[2m])
          )

  - name: demo-slow-rule-group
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

Hai groups vừa có query costs khác nhau (rate Counter so với tổng 250 Gauge series/job), vừa có cadence khác nhau. Mục tiêu là thấy **thời điểm recorded samples xuất hiện** và group duration; không khẳng định nhóm 15s luôn nặng CPU hơn nhóm 1m nếu expressions của chúng khác độ phức tạp.

Rule `rate(...[2m])` được chọn vì job `demo-slow` chỉ scrape mỗi 30s; cửa sổ quá ngắn `[30s]` có thể không đủ hai samples.

### 11.5. File `prometheus.yml`: hai scrape intervals trên cùng server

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
    scrape_interval: 5s
    scrape_timeout: 4s
    static_configs:
      - targets: ["api-fast:8000"]
        labels:
          service: demo
          environment: lab

  - job_name: demo-slow
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["api-slow:8000"]
        labels:
          service: demo
          environment: lab
~~~

`scrape_timeout` nhỏ hơn `scrape_interval` ở mỗi job. Prometheus scrape chính nó ở cadence mặc định 15s, hai exporters ở cadence 5s và 30s. Không suy đoán rằng cấu hình `global.evaluation_interval=30s` làm hai rule groups cùng đánh giá 30s: hai groups **đã override `interval`** thành 15s và 1m.

### 11.6. File `compose.yaml`

~~~yaml
services:
  api-fast:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: fast
      SERIES_COUNT: "250"
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-slow:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: slow
      SERIES_COUNT: "250"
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
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-fast
      - api-slow

volumes:
  prometheus-data:
~~~

**An toàn lab:** cổng Prometheus chỉ bind `127.0.0.1` trên host, exporters không được publish trực tiếp. Lab dùng `latest`, cài package lúc khởi động và retention 6h để ngắn gọn; trong production phải pin images/dependencies, bảo vệ HTTP API bằng network/TLS/auth, dự phòng disk và cân đối retention theo nhu cầu điều tra/SLO.

### 11.7. Khởi động và kiểm tra cú pháp

Trong **thư mục lab riêng** chứa bốn file trên:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 api-fast
docker compose logs --tail=40 api-slow
docker compose logs --tail=40 prometheus

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml

docker compose exec prometheus \
  promtool check rules /etc/prometheus/rules.yml
~~~

Mở:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/rules
http://127.0.0.1:9090/graph
~~~

Xác minh cả `demo-fast` và `demo-slow` có `UP`, cùng Prometheus self-target. Lần đầu exporters còn có thể đang cài package, nên `up=0` tạm thời; xem logs để phân biệt startup với một lỗi scrape lâu dài.

### 11.8. Bước A — Tải thu thập

Trong Prometheus Table:

~~~promql
up{job=~"demo-fast|demo-slow"}

scrape_duration_seconds{job=~"demo-fast|demo-slow"}

scrape_samples_scraped{job=~"demo-fast|demo-slow"}

scrape_samples_post_metric_relabeling{
  job=~"demo-fast|demo-slow"
}
~~~

Kỳ vọng chính:

- `scrape_samples_scraped` của hai exporters **gần như bằng nhau**, vì cùng `SERIES_COUNT=250` và cùng Python client instrumentation (khác Counter values).
- `scrape_duration_seconds` có thể khác nhẹ do scheduler, nhưng không nhất thiết gấp 6 lần.
- **Số lần scrape theo phút** khác nhau rõ: fast khoảng 12 lần/phút, slow khoảng 2 lần/phút.
- Một phép tự ước tính `Gauge samples/min` riêng phần `demo_queue_depth` là 3.000 vs 500 đã tính ở mục 11.2.

Không lấy `sum(scrape_samples_scraped)` của hai targets rồi gọi đó là samples/s; jobs có cadence khác nhau nên phải nhân với tần suất scrape mỗi job nếu muốn **ước lượng throughput theo target**.

### 11.9. Bước B — Tải ingestion

~~~promql
# Số series trong Head, bao gồm cả self metrics và recorded output.
prometheus_tsdb_head_series

# Samples thực sự được append/giây trên TSDB.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Số series mới tạo/giây.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Tổng append rate sẽ bao gồm `demo_queue_depth` của hai exporters, Counters, Python/process metrics, Prometheus self metrics và recorded samples; **không kỳ vọng nó bằng đúng (3000+500)/60 ≈58,33 samples/s**.

Chỉ riêng 500 Gauge series (250 × 2) cũng làm số Head series cao hơn 500, vì còn các metric families khác. Đầu bài yêu cầu phân biệt **Head series** với **sample append rate**, không đo CPU tuyệt đối trên mọi máy.

### 11.10. Bước C — Rule evaluation và recorded cadence

~~~promql
# Kiểm tra output rule nhanh.
job:demo_requests:rate2m

# Kiểm tra output rule chậm.
job:demo_queue_depth:sum

# Kiểm tra group timing.
prometheus_rule_group_last_duration_seconds

# Nếu có, so với evaluation interval.
prometheus_rule_group_interval_seconds

# Kiểm tra missed iterations/failures.
rate(prometheus_rule_group_iterations_missed_total[5m])
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

RPS kỳ vọng từ ứng dụng, dùng raw Counter query:

~~~promql
sum by (job) (
  rate(demo_requests_total{
    job=~"demo-fast|demo-slow"
  }[2m])
)
~~~

Kết quả trung bình gần:

~~~text
{job="demo-fast"}  ≈ 5 requests/s
{job="demo-slow"}  ≈ 10 requests/s
~~~

So với recorded `job:demo_requests:rate2m`; các giá trị có thể lệch nhỏ do timescale, tick/scrape jitter và thứ tự evaluation, nhưng contract giống nhau. Rule group nhanh ghi metric mỗi 15s, group chậm mỗi 60s **khi expr có kết quả**; không vì thế mà exporter `demo-slow` đột nhiên được scrape mỗi 60s.

Để kiểm tra mật độ recorded samples trong vòng 5 phút:

~~~promql
count_over_time(job:demo_requests:rate2m[5m])

count_over_time(job:demo_queue_depth:sum[5m])
~~~

Trong trạng thái ổn định và đủ lịch sử, nhóm 15s có khoảng 20 samples/5 phút/series, nhóm 60s khoảng 5; số thực tế tùy biên và những lần evaluation. `count_over_time` đếm **samples**, không đếm requests.

### 11.11. Bước D — Query engine: step nhỏ và step lớn

Trong Prometheus Graph, thử query:

~~~promql
sum by (job) (
  rate(demo_requests_total{
    job=~"demo-fast|demo-slow"
  }[2m])
)
~~~

Trong Grafana (nếu người học có Grafana nối vào Prometheus của lab) hoặc với HTTP API, so sánh hai range queries **cùng start/end/expr** nhưng `step` khác nhau. Ví dụ dưới đây chạy trong môi trường **Bash trên Linux/macOS/WSL**, không phải PowerShell:

~~~bash
END="$(date -u +%s)"
START="$((END - 900))"

# Query 15 phút, step 5s.
curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(demo_requests_total{job=~"demo-fast|demo-slow"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=5s'

# Cùng query/range, step 60s.
curl --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (rate(demo_requests_total{job=~"demo-fast|demo-slow"}[2m]))' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=60s'
~~~

Nếu range 15 phút đủ dữ liệu:

~~~text
step=5s:  900 / 5 + 1 = 181 timestamps cho mỗi series
step=60s: 900 / 60 + 1 = 16 timestamps cho mỗi series
~~~

Hai queries có thể trả các giá trị RPS gần giống nhau vì Counter synthetic chạy ổn định, nhưng lượng điểm khác nhau **hơn 11 lần**. Không suy từ số điểm rằng query CPU nhất thiết khác đúng 11 lần: TSDB engine có caching/chunk reuse và chi phí cố định.

**Không chạy vòng lặp stress đồng thời hàng nghìn queries.** Lab nhằm so một vài requests có kiểm soát, không gây DoS cho Prometheus hoặc máy dùng chung.

### 11.12. Bước E — Thử cửa sổ rate quá ngắn

~~~promql
# Với demo-slow scrape 30s, cửa sổ 10s thường không đủ hai mẫu.
rate(demo_requests_total{job="demo-slow"}[10s])

# Cửa sổ 2 phút có nhiều cơ hội đủ mẫu hơn.
rate(demo_requests_total{job="demo-slow"}[2m])
~~~

Đừng kết luận exporter slow có 0 RPS khi query `[10s]` trả rỗng. Counter của nó vẫn tăng theo tick; vấn đề là **Prometheus chưa lấy đủ samples trong cửa sổ hàm**.

Đây là đánh đổi của việc giảm tải thu thập bằng scrape cadence dài: **độ phân giải và khả năng tính rate ngắn thay đổi**.

### 11.13. Bước F — Thử tăng cardinality có giới hạn

Trong **lab riêng**, có thể thay `SERIES_COUNT` của **api-fast** từ `250` thành `500` trong `compose.yaml` rồi áp dụng lại riêng service:

~~~bash
docker compose up -d --force-recreate api-fast
~~~

Quan sát:

~~~promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

scrape_samples_scraped{job="demo-fast"}

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Khi tạo 250 series mới cho fast target, sample count/scrape của fast tăng thêm khoảng 250; sample append/s cũng tăng xấp xỉ 250/5=50 samples/s (chưa tính các metrics khác). **Head series count có thể giữ lại series cũ/metadata một thời gian**, nên không kỳ vọng sau một lần restart nó biến đổi chính xác bằng 250 tức thời.

Đây là thí nghiệm **bounded cardinality**, không yêu cầu tạo labels vô hạn. Phục hồi `SERIES_COUNT=250` và recreate lại khi xong; trong production, thay instrumentation/label schema cần có review tác động queries, alerting và TSDB.

### 11.14. Kết thúc lab an toàn

~~~bash
docker compose down
~~~

`docker compose down` theo mặc định **không xóa** named volume `prometheus-data`. Những lần chạy tiếp theo có thể còn samples từ thí nghiệm cũ trong retention 6h. Không xóa volume nếu chưa chắc đó là dữ liệu lab có thể bỏ; tuyệt đối không áp dụng thao tác hủy dữ liệu này lên TSDB production.

## 12. Diễn giải kết quả lab: chẩn đoán đúng từng loại chi phí

| Thí nghiệm | Đại lượng thay đổi | Đại lượng dự kiến không đổi về cơ chế | Kết luận |
| --- | --- | --- | --- |
| Fast scrape 5s, slow scrape 30s | Scrapes/min và samples append/min | Counter tăng mỗi tick 5s ở exporter | Scrape cadence khác app event cadence |
| Tăng `SERIES_COUNT` fast | Sample count/scrape, Head series/ingest | `scrape_interval` vẫn 5s | Cardinality tăng làm ingestion nặng hơn |
| Rule group 15s so với 60s | Evaluation frequency/recorded cadence | Scrape schedule của hai jobs | Rules có đồng hồ độc lập |
| Query_range step 5s so với 60s | Số query evaluation points/response size | Raw samples đã scrape trong TSDB | Query tải riêng, không tạo raw samples |
| `rate(slow[10s])` rỗng, `rate(slow[2m])` có | Dữ liệu có đủ trong W hay không | Counter source vẫn chạy | No data không phải RPS=0 |

### 12.1. Khi nào một phép thử không cho kết quả kỳ vọng?

- **Targets DOWN:** xem container logs, network và `/targets` trước; chưa nên diễn giải rule/query performance.
- **Chưa đủ thời gian quan sát:** `rate[2m]` có thể cho kết quả với ít hơn hai phút dữ liệu nếu có ít nhất hai samples, nhưng để so ổn định nên để window có đủ samples từ các lượt scrape.
- **Recorded metric chưa có prehistory:** rule mới chỉ bắt đầu ghi từ lúc được bật, không backfill lịch sử.
- **Timing không đúng tuyệt đối:** `scrape_interval` và tick exporter không được đồng bộ phase, `rate()` sử dụng nội suy/extrapolation.
- **Khác phiên bản self-metrics:** nếu metric Head/rules/engine nào không có, kiểm tra `/metrics` thay vì cố gán zero.
- **Máy quá ít tài nguyên:** Docker, package installation hoặc hệ điều hành có thể gây biến động làm méo benchmark; bài chỉ kiểm thử hành vi chức năng và quan hệ giữa bốn workload.

### 12.2. Kết quả nào không chứng minh điều gì?

Một số phép suy luận sai:

- `up=1` **không** chứng minh query engine nhanh hoặc API business khỏe.
- `scrape_samples_scraped=250` **không** chứng minh TSDB chỉ có 250 series.
- `head_series` giảm **không** chứng minh mọi request business đã được đo đầy đủ.
- Recorded metric hiển thị một giá trị **không** chứng minh rule group luôn đánh giá đúng giờ.
- Dashboard refresh nhanh nhưng trả số liệu **không** chứng minh CPU/IO còn dư headroom.
- Query_range với step lớn trả ít điểm **không** chứng minh những spikes ngắn chưa từng xảy ra.
- Alert đang firing ở Prometheus **không** chứng minh Alertmanager/receiver đã gửi thông báo tới người trực.

## 13. Recording và alerting khi Prometheus chịu tải: ranh giới chất lượng

### 13.1. Khi recording rule được dùng để giảm query load

Một recording rule có thể thay một dashboard chạy truy vấn phức tạp hàng chục lần mỗi phút. Nhưng quyết định cần dựa trên phép so sánh:

\[
\text{chi phí query lặp từ consumers}
\quad\text{so với}\quad
\text{chi phí rule evaluation định kỳ + ghi output}.
\]

Ví dụ một expensive expression được 20 panels hỏi mỗi 10s sẽ có **khoảng 120 requests/phút** nếu mỗi panel gửi một query độc lập. Nếu recording rule được đánh giá mỗi 30s thì có khoảng **2 evaluations/phút**, còn consumers đọc giá trị đã ghi. Tuy nhiên đây là **so sánh số lần**, không tự chứng minh giảm chi phí CPU theo đúng tỷ lệ 60 lần, vì query cache, output size, tính toán nội bộ và chi phí đọc recording series khác nhau.

Không tạo recording rule chỉ vì một biểu thức xuất hiện một lần trong tài liệu. Với biểu thức ít dùng, recording định kỳ có thể tăng tổng tải thay vì giảm.

### 13.2. Recording output cũng tốn ingestion

Nếu recording rule tạo 20.000 series mỗi 30 giây:

\[
\frac{20.000}{30}\approx667\ \text{samples/giây}
\]

recorded samples mới, ngoài ingest từ exporters. Nếu rule group có nhiều expressions lớn, chúng có thể gây áp lực lên WAL/chunks/head. Một rule giữ `instance,route,method,status,cluster` trong output có thể tốn hàng nghìn series, trong khi một rule aggregate `by(service,environment)` chỉ sinh vài trăm series.

**Nhưng** quá mức aggregation cũng làm mất khả năng drill-down. Thiết kế recording output dựa trên người dùng thực của dữ liệu, không chỉ theo số lượng series nhỏ nhất.

### 13.3. Alerting rules cần ưu tiên sự ổn định

Một alert:

~~~yaml
groups:
  - name: query-performance-alerts
    interval: 30s
    rules:
      - alert: PrometheusRuleGroupMissedIterations
        expr: |
          increase(
            prometheus_rule_group_iterations_missed_total[10m]
          ) > 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Prometheus rule group bỏ lỡ lần đánh giá"
          description: "Xem group duration, query load, CPU và TSDB disk"
~~~

là ví dụ nhằm **phát hiện tiến độ rule evaluator xấu**, không đo request-based availability của checkout. Giá trị threshold và `for` cần được review theo SLO giám sát nội bộ, volume thực và mức false positives. Nếu self-metric này không tồn tại ở phiên bản đang chạy, alert sẽ rỗng thay vì tự báo lỗi; cần xác minh schema trước khi deploy.

### 13.4. Scrape timeout gần mức giới hạn

~~~yaml
groups:
  - name: scrape-performance-alerts
    rules:
      - alert: PrometheusScrapeCloseToTimeout
        expr: |
          (
            scrape_duration_seconds{job="app-http"}
            /
            scrape_timeout_seconds{job="app-http"}
          ) > 0.8
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Một target scrape chậm hơn 80% timeout"
~~~

Điều kiện dùng được khi cả `scrape_duration_seconds` và `scrape_timeout_seconds` có sample, bộ labels match nhau và không có timeout bằng 0. **Không** giải thích kết quả 0,8 là CPU 80%; nó là tỷ lệ thời lượng scrape trên timeout.

### 13.5. Không dựa vào self-alerting để thay monitoring bên ngoài

Nếu chính Prometheus bị OOM, hết disk hoặc mất mạng, alerting rules của nó có thể ngừng đánh giá. Cần một nguồn độc lập (HA Prometheus khác, heartbeat/dead-man's switch hoặc hệ thống giám sát ngoài) để phát hiện **mất khả năng quan sát**. Alertmanager routing/grouping/silences không sửa được một PromQL expression mà Prometheus không thể chạy.

## 14. Tình huống hiệu năng thực tế và cách phân loại

### 14.1. Một exporter nhiều metrics, nhưng Head không tăng tương ứng

Sau release, `scrape_samples_scraped` tăng từ 2.000 lên 10.000; `scrape_samples_post_metric_relabeling` vẫn 2.000. CPU scraper/network có thể tăng do vẫn đọc/parse payload 10.000 samples, trong khi samples được ghi sau filter gần như không đổi.

**Giả thuyết:** quá nhiều metrics được tạo ở exporter nhưng bị drop sau scrape.

**Hành động:** kiểm tra raw exposition; nếu metrics không phục vụ consumer nào, loại chúng **tại instrumentation/exporter** để giảm network/parse. Sau đó kiểm tra không vô tình xóa metrics SLO hoặc alert.

### 14.2. Số samples/s giữ nguyên, RAM tăng sau deployment

`rate(tsdb_head_samples_appended_total)` ổn định, nhưng `head_series` và `head_series_created_total` tăng. Có thể ứng dụng đã thêm label `customer_id` với giá trị liên tục đổi.

**Giả thuyết:** cardinality/churn, không chỉ là samples throughput.

**Hành động:** so label schemas trước/sau deploy, xác định bộ metric labels sinh series mới, sửa metric names/route templates tại nguồn. Giám sát sự phục hồi RAM và created-series rate; không đòi Head series lập tức giảm về giá trị cũ ngay khi sửa nhãn.

### 14.3. Rule group quá chậm dù có ít rules

Chỉ có ba recording rules nhưng mỗi rule chạy:

~~~promql
topk(
  100,
  sum by (service, instance, route, method, status) (
    rate(http_requests_total{environment=~".*"}[1h])
  )
)
~~~

trên hàng triệu series. Biểu thức có thể tốn kém dù chỉ có một `topk(100)` trong kết quả, vì **engine phải tính toán phần lớn series trước khi chọn top 100**.

**Hành động:** giới hạn environment/service, chuẩn hóa labels, giảm cửa sổ nếu đúng mục tiêu, cân nhắc preaggregation hợp lý; đo rule duration/missed iterations sau thay đổi. `topk` không làm TSDB tránh đọc mọi series phù hợp chỉ vì output có 100 phần tử.

### 14.4. Dashboard p95 có hàng nghìn series và quá chậm

Biểu thức:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, instance, route, method, status, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

có thể tạo kết quả ở cấp instance/route/method/status rất lớn. Nếu mục tiêu dashboard là **p95 ở cấp service**, biểu thức phù hợp hơn có thể là:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Với classic histogram, cần **giữ `le`** khi aggregate trước `histogram_quantile`. Không tính trung bình `p95_by_instance` vì quantile không cộng tuyến tính. Ngoài ra phải giữ metric buckets ở schema thống nhất giữa instances.

### 14.5. Recording metric tiết kiệm query nhưng không đủ lịch sử

Một rule mới `service:http_requests:rate5m` vừa được bật hôm nay. Grafana query “Last 30 days” chỉ hiện dữ liệu từ hôm nay. Đây thường là **đúng hành vi recording**, không phải TSDB mất raw samples: rule chỉ ghi từ ngày được đánh giá, không tự backfill.

**Hành động:** dùng raw query cho lịch sử trước thời điểm cutover (nếu còn retention), chạy v1/v2 song song và lên kế hoạch migration consumers; tránh gộp hai metrics khác nghĩa chỉ để đường đồ thị liền mạch.

### 14.6. TSDB compaction tạo CPU spike theo đợt

Nếu CPU/disk tăng theo từng chu kỳ trong lúc query traffic và samples/s gần ổn định, nghi ngờ compaction. Kiểm tra logs, TSDB self-metrics tương ứng, disk free và I/O. Compaction cần tài nguyên tạm và có thể bị ảnh hưởng bởi số series/blocks.

**Hành động:** capacity planning, phân vùng workload, disk throughput và xử lý cardinality từ nguồn; **không xóa live WAL hoặc block directories bằng tay** để chữa spike.

## 15. Kiến trúc khi một Prometheus không còn đủ headroom

### 15.1. Scale up là một lựa chọn, không phải mọi giải pháp

Tăng CPU/RAM và disk nhanh hơn có thể hữu ích nếu workloads đã được đo và còn nhu cầu chính đáng. Nhưng:

- CPU mạnh hơn không sửa nhãn user ID tạo series vô hạn.
- RAM lớn hơn không khôi phục samples đã bị scrape chậm/missing.
- Disk lớn hơn không sửa PromQL query_range quá rộng.
- Tăng `query.max-concurrency` có thể tạo áp lực RAM/CPU nặng hơn.
- Tăng retention một cách vô hạn có thể tăng query/storage cost không phù hợp.

Ưu tiên sửa **lãng phí từ metric schema, scopes và cadence** trước, rồi sizing theo benchmark thực.

### 15.2. Federation, sharding và remote storage

Một kiến trúc lớn có thể tách:

- **Nhiều Prometheus scrape shards:** mỗi instance quản lý tập targets riêng, TSDB riêng; giảm per-process Head/WAL pressure.
- **Federation/aggregation:** tập hợp metric ở một cấp tổng hợp, chú ý labels và semantics của ratios.
- **Remote write và long-term store:** đưa samples đến backend khác cho retention/query dài hạn; theo dõi queues, lag, failures, cardinality.
- **Query layer:** phục vụ dashboard rộng/historical data mà không dồn mọi query vào Prometheus ingesters cục bộ.
- **HA Prometheus:** hai replicas độc lập scrape cùng targets để tăng khả năng sẵn sàng, với cơ chế dedup ở tầng query phù hợp; **không** để hai processes cùng ghi một local TSDB directory.

Đây là **các hướng kiến trúc**, không phải lời khuyên “bật federation là hết query load”. Federation có chính query/ingest cost; remote storage có network/queue/retention semantics; sharding tăng công việc quản trị và yêu cầu rõ target ownership/alert dedup.

### 15.3. Khi nào cần thực hiện thay đổi kiến trúc?

Sau khi đã tối ưu instrumentation và query:

1. Đo samples/s, Head series, churn, CPU/RAM, WAL/disk và query latency ở giờ cao điểm.
2. Đo rule evaluation health và alerting timeliness.
3. Mô phỏng tăng target count/retention/query load trong môi trường đại diện.
4. Xác định tải nào cần tách: ingest isolation hay query isolation?
5. Đặt SLO cho chính nền tảng giám sát (scrape coverage, query latency, rule evaluation completeness).
6. Chọn chiến lược mở rộng có rollback và giám sát long-term backend/HA.

Một hệ thống giám sát mà query dashboards làm missed alert evaluations là dấu hiệu cần **cách ly công việc** hoặc giới hạn query workload, không chỉ giảm tần suất scrape một cách vô điều kiện.

## 16. Runbook điều tra quá tải Prometheus

### 16.1. Bảng phân loại

| Triệu chứng | Lớp điều tra đầu tiên | Truy vấn/thao tác kiểm chứng |
| --- | --- | --- |
| `up=0` nhiều targets | Scrape/network/exporter | Targets UI, `scrape_duration_seconds`, logs |
| Scrape duration sát timeout | Scrape/endpoint size | Body size, sample count, exporter CPU, network |
| `scrape_samples_scraped` tăng sau deploy | Scrape source | So metric families/labels, post-relabel count |
| Post-relabel thấp hơn scraped mạnh | Ingest filter đang hoạt động | Xem metric_relabel rules, kỳ vọng coverage |
| TSDB append rate tăng nhưng Head series ổn | Sample throughput/cadence | Scrape intervals, exporter sample counts |
| Head series và created-series rate tăng | Cardinality/churn | Label schema, raw URL, IDs, pod churn |
| WAL/disk I/O tăng đột biến | Ingest/TSDB | Append, compaction logs, disk free |
| Restart Prometheus rất chậm | Head/WAL replay, disk | Startup logs, series churn, storage throughput |
| Rules missed iterations | Rule/query contention | Group duration/interval, engine queries, CPU |
| Alert firing trễ | Rule evaluator hoặc scrape | Evaluation cadence, `for`, freshness, missed |
| Grafana 30d query timeout | Query range/step/cardinality | Inspector, query duration, max-samples |
| CPU tăng khi nhiều người mở dashboard | Query traffic | Engine queries, API rate, refresh, step |
| Query p95 nặng | Histograms và labels quá chi tiết | `_bucket` count, group-by, query scope |
| Recorded metric bắt đầu từ hôm nay | Rule mới không có prehistory | `/rules`, thời điểm deploy, raw history |
| Server disk full, retention đã giới hạn | TSDB overhead và headroom | Filesystem, WAL/head chunks, compaction |
| Bị OOM dù sample rate nhỏ | High cardinality hoặc query working set | Head series/churn, active queries, pprof nếu được phép |
| Grafana No data nhưng `up=1` | W quá ngắn, selector sai, staleness | Raw metric, `count_over_time`, Inspector |
| Query HTTP lỗi nhưng scrape vẫn UP | Query engine/API riêng | API error, timeout, concurrency, logs |

### 16.2. Quy trình điều tra có thứ tự

1. **Xác định thời điểm và tác động:** CPU, RAM, disk, scrape failures, query timeouts, alert delays; có phát sinh ở một shard hay toàn hệ thống?
2. **Xác nhận thay đổi gần nhất:** rollout exporters, target discovery, rules, dashboards, retention, Grafana refresh.
3. **Kiểm tra scrape:** target count/`up`, duration và sample count theo job, timeout/limits, metric relabeling.
4. **Kiểm tra ingestion:** Head series/chunks, samples appended/s, series created/s; xem high-cardinality labels.
5. **Kiểm tra TSDB:** WAL/compaction logs, disk usage/free, I/O latency; không sửa dữ liệu đang chạy.
6. **Kiểm tra rules:** `/rules`, group duration/interval, missed iterations/failures, expression scopes.
7. **Kiểm tra query:** active queries, Query Inspector, API query_range start/end/step, response size và client refresh.
8. **Tách hệ quả:** query surge có thể làm rule trễ; network/storage lỗi có thể khiến scrape chậm; giữ timeline để không đảo nguyên nhân.
9. **Thử một thay đổi có kiểm soát:** giảm tần suất refresh một dashboard canary hoặc sửa một metric family/recording rule, không làm ba việc đồng thời.
10. **Đo trước/sau cùng kỳ:** CPU cores, RAM, Head series, samples/s, rule duration và query latency; bảo đảm SLI/scrape coverage không giảm âm thầm.
11. **Lập phương án rollback:** khi metric SLO biến mất, query semantics đổi hoặc alerts missed, khôi phục cấu hình đúng contract.
12. **Ghi postmortem:** nguồn tải chính, tác động thứ cấp, bằng chứng telemetry, biện pháp ngăn tái diễn và owner.

### 16.3. Không biến một sự cố performance thành sự cố mất dữ liệu

Những thao tác nên **tránh** khi chưa có quy trình phê duyệt:

- Xóa `wal/` hoặc `chunks_head/` để giải phóng disk.
- Tắt mọi alerting rules nhằm giảm CPU mà không có giám sát thay thế.
- Drop các labels cần cho SLO/Alertmanager routing chỉ vì muốn giảm series.
- Tăng `query.max-samples` vô hạn khi Prometheus đang gần OOM.
- Kéo scrape interval từ 15s lên 5m cho mọi jobs, rồi dùng `rate[1m]` như cũ.
- Nối recorded series cũ/mới khác nghĩa rồi báo cáo chung SLO lịch sử.

Mục tiêu phục hồi là **giảm đúng nguồn tải và vẫn giữ độ tin cậy quan sát**, không chỉ hạ CPU trên một dashboard.

## 17. Thiết kế đo chất lượng của chính Prometheus

### 17.1. Bốn nhóm mục tiêu nội bộ

Một hạ tầng metrics chỉ hữu ích nếu **dữ liệu được thu thập và truy vấn đúng lúc**. Do đó ngoài CPU/RAM, có thể thiết kế các mục tiêu vận hành:

| Nhóm | Chỉ báo gợi ý | Điều cần định nghĩa rõ |
| --- | --- | --- |
| **Scrape coverage** | Tỷ lệ expected targets có scrape thành công | Inventory độc lập, xử lý target biến mất khỏi discovery |
| **Ingestion health** | Samples appended, series churn, disk headroom, WAL/compaction errors | Các targets quan trọng có dữ liệu không, chứ không chỉ tổng sample rate |
| **Rule timeliness** | Tỷ lệ evaluations hoàn thành đúng lịch hoặc missed iterations | Group cần ưu tiên, interval, cửa sổ đánh giá |
| **Query responsiveness** | Tỷ lệ API queries hoàn thành dưới ngưỡng latency và không timeout | Phân nhóm query/query_range, clients và thời gian yêu cầu |

Đừng lấy `up=1` của **Prometheus tự scrape chính nó** làm bằng chứng bốn nhóm đều đạt. Prometheus có thể scrape self-metrics tốt mà query_range 30 ngày vẫn timeout hoặc một rule group bị missed iterations.

### 17.2. Inventory là điều kiện để tính coverage đúng

Ví dụ có 10 targets kỳ vọng nhưng hai targets **biến mất khỏi discovery**. Khi tính:

~~~promql
avg(up{job="checkout"})
~~~

có thể vẫn trả 1 nếu tám targets còn lại đều `up=1`. Trung bình này đo **những series `up` đang được query thấy**, không biết hai targets bị mất. Để đo scrape coverage của expected targets, cần **inventory/expected count độc lập** hoặc nguồn xác định các instances bắt buộc có mặt.

Đây là khác biệt giữa một phép đo hiệu năng và một phép đo **độ đầy đủ**: tổng samples/s có thể giảm do bỏ lỡ một target quan trọng nhưng CPU nhìn “tốt hơn”.

### 17.3. Query SLO và error budget

Giả sử nền tảng đặt mục tiêu **99% PromQL API requests** hoàn thành thành công trong dưới 2 giây. Điều này yêu cầu telemetry đo:

- **Valid API requests** theo loại endpoint/tenant, loại bỏ probes hoặc workloads không thuộc cam kết nếu đã có chính sách.
- **Good responses** có status thành công **và** duration ≤2s.
- **Time window** như 30 ngày và nguồn đo (ở Prometheus server, gateway hoặc client).
- **Sự đầy đủ của telemetry**, tránh mất truy vấn nặng ngay lúc process OOM.

Không dùng một summary quantile `p95<2s` rồi kết luận “99% queries nhanh hơn 2 giây”. Với request-based latency SLI, một histogram bucket tại ngưỡng 2s hoặc một bộ đếm good/bad có **định nghĩa và population trùng nhau** sẽ phù hợp hơn. Cần kiểm tra metric types và endpoint labels của phiên bản Prometheus/Gateway đang chạy.

### 17.4. Phản ứng theo mức độ ưu tiên

Khi query SLO xấu nhưng scrape và rules vẫn tốt, có thể tối ưu Grafana clients/limits trước. Khi rule timeliness hoặc scrape coverage xấu, mức độ ảnh hưởng có thể nghiêm trọng hơn vì mất dữ liệu hoặc **mất cảnh báo**. Nếu ingestion bị disk-full, ưu tiên bảo toàn TSDB, xử lý capacity và cân nhắc nguồn monitoring thay thế.

Quy trình incident cần nêu ai chịu trách nhiệm **Prometheus server**, ai quản lý **Grafana dashboards**, ai sở hữu **exporters/metric schemas** và ai được sửa **Alertmanager routes**. Một đội không nên âm thầm giảm metrics của đội khác mà không thông báo về SLO/alerts phụ thuộc.

## 18. Câu hỏi và bài tập tự kiểm tra

1. Kể bốn nguồn tải chính trong bài và một thành phần khởi phát của mỗi nguồn.
2. Tại sao một dashboard Grafana mới có thể làm CPU Prometheus tăng mà không thay đổi số targets?
3. Vẽ sơ đồ đường đi của một sample từ exporter đến Head/WAL và persistent block.
4. Một recording rule vừa đọc dữ liệu vừa tạo loại tải nào khác?
5. Một alerting rule được đánh giá ở Prometheus hay Alertmanager?
6. `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` khác nhau thế nào?
7. Vì sao metric relabeling không tự giảm toàn bộ HTTP/network/parse cost của exporter?
8. Muốn bỏ một target khỏi thu thập, dùng target relabeling hay metric relabeling?
9. 900 targets, mỗi target scrape 15 giây: có bao nhiêu scrape requests/giây xấp xỉ?
10. Nếu mỗi target ở câu 9 công bố 2.000 samples, samples/s trước filter xấp xỉ bao nhiêu?
11. Nếu tăng scrape interval từ 15s lên 60s, samples/s có thể thay đổi theo tỷ lệ nào khi điều kiện khác không đổi?
12. Vì sao `rate(counter[1m])` có thể rỗng sau khi chuyển scrape interval thành 60s?
13. Tải Head với 10.000 series mỗi 15s và 1.000 series mỗi 1s khác nhau như thế nào?
14. Series churn nghĩa là gì? Vì sao nhãn `request_id` gây churn?
15. `prometheus_tsdb_head_series` có đơn vị gì, khác `rate(prometheus_tsdb_head_samples_appended_total[5m])` thế nào?
16. `scrape_samples_scraped` có được lấy trực tiếp làm samples/second nếu có nhiều jobs với intervals khác nhau không?
17. WAL có vai trò gì? Vì sao không xóa thủ công WAL để giảm I/O/disk?
18. Vì sao giảm retention từ 15 ngày xuống 3 ngày không tự chữa active Head series explosion?
19. `prometheus_rule_group_last_duration_seconds` có phải CPU% không?
20. Một group 8s duration với interval 10s có dấu hiệu rủi ro gì?
21. Nêu ý nghĩa của `prometheus_rule_group_iterations_missed_total`.
22. Vì sao 100 rules đơn giản có thể nhẹ hơn một rule quét nhiều triệu series?
23. Prometheus nhận `query_range` với time range 1h, step 10s: có bao nhiêu mốc evaluation theo lý thuyết khi căn biên?
24. Vì sao giảm query step không thay đổi raw scrape samples?
25. Phân biệt `rate(counter[5m])` với query range `step=5m`.
26. Với 30 panels ×10 người/refresh 5s, số query requests/giây lý thuyết là bao nhiêu nếu mỗi panel một request?
27. Khi query-range 30 ngày bị sample limit, nên làm gì trước khi tăng `--query.max-samples`?
28. Tại sao `topk(100, expensive_expression)` có thể vẫn rất nặng dù output tối đa 100 series?
29. Khi tính p95 classic histogram cấp service, vì sao cần giữ `le` trong aggregation?
30. Vì sao không được lấy `avg(p95_by_instance)` để tính p95 toàn service?
31. Một dashboard `up=1` có chứng minh không mất targets khỏi discovery không?
32. Trường hợp nào dùng recording rules có thể **tốn nhiều tài nguyên hơn** dùng raw query theo yêu cầu?
33. Việc thêm recording rule có tạo dữ liệu lịch sử trước ngày bật không?
34. Tại sao Grafana `$__rate_interval` không được dùng trong Prometheus alerting rules?
35. Trong lab, tại sao 250 `demo_queue_depth` series ở fast được scrape nhiều lần hơn cùng 250 series ở slow?
36. Trong lab, Gauge samples/min dự kiến từ fast và slow là bao nhiêu, chưa tính metrics khác?
37. Trong lab, exporter fast và slow lần lượt có RPS nào? Tổng error ratio là bao nhiêu?
38. Nếu `rate(demo_requests_total{job="demo-slow"}[10s])` rỗng, cần kiểm tra gì?
39. Hai rule groups có interval 15s và 60s tác động tới những samples nào?
40. Cùng query_range 15 phút, step 5s và step 60s cho bao nhiêu evaluation timestamps?
41. Khi tăng `SERIES_COUNT` của fast từ 250 lên 500, samples/s thay đổi xấp xỉ bao nhiêu chỉ từ 250 Gauge series mới?
42. Vì sao `head_series` không nhất thiết giảm ngay sau khi sửa nhãn động?
43. Nêu ba chỉ số giúp phân biệt query surge với ingestion surge.
44. Tại sao một alert tự giám sát Prometheus không thể đảm bảo báo khi chính process đã chết?
45. Khi disk đầy và WAL corruption xuất hiện, những thao tác nào tuyệt đối không nên làm tùy tiện?
46. Đưa ra một kế hoạch điều tra CPU tăng sau khi vừa thêm dashboard và một nhóm recording rules.

**Đáp án định hướng:**

- (1) Scrape scheduler, TSDB appender, rule evaluator và query/API client. (2) query_range/refresh tăng CPU dù ingest không đổi. (3) Discovery → scrape/parse → relabel → TSDB Head/WAL/chunks → compaction blocks.
- (4) CPU evaluate và ingestion recorded samples. (5) Prometheus; Alertmanager phân phối notifications. (6) Số mẫu trước/sau metric relabeling.
- (7) Payload vẫn được sinh/tải/parse. (8) Target relabeling. (9) `900/15=60` scrapes/s. (10) `900×2000/15=120.000` samples/s.
- (11) Khoảng một phần tư. (12) W có thể không có đủ hai samples do biên/jitter. (13) Tốc độ mẫu tương đương 667 vs 1000/s, nhưng 10.000 series cần quản lý nhiều identities hơn.
- (14) Series identities mới sinh thường xuyên; request_id không hữu hạn. (15) Series count vs samples/s. (16) Không, cần xét cadence từng job.
- (17) Log phục hồi Head; xóa có thể mất dữ liệu/corrupt. (18) Retention ảnh hưởng block history, không bỏ các series mới xuất hiện trong Head ngay lập tức.
- (19) Không, là duration lần group evaluation. (20) Sát interval, dễ missed iterations khi có jitter/contention. (21) Số lần group không chạy kịp lịch.
- (22) Độ phức tạp PromQL/series quan trọng hơn số rules. (23) `3600/10+1=361` khi inclusive. (24) Nó chỉ đổi mốc đánh giá kết quả.
- (25) `[5m]` là cửa sổ raw samples cho từng lần rate, `step` là khoảng giữa query evaluation. (26) `30×10/5=60` queries/s.
- (27) Thu scope, range, step, series cardinality hoặc preaggregation đúng. (28) Phải đánh giá input rồi mới chọn top. (29) Classic histogram cần `le` để phân biệt bucket bounds.
- (30) Quantile không tuyến tính. (31) Không, `up` chỉ biết targets đang có series. (32) Khi expression ít được query mà rule chạy liên tục.
- (33) Không. (34) Grafana nội suy client-side; Prometheus rules cần W cố định. (35) S=5s vs S=30s.
- (36) Fast ≈3.000, slow ≈500 samples/phút. (37) Fast≈5, slow≈10, tổng≈15 RPS; error ratio=3/75=4%.
- (38) Scrape interval 30s, `up`, sample counts, cửa sổ W≥đủ hai samples. (39) Tạo recorded samples theo evaluation cadence; không thay đổi raw scrape cadence.
- (40) Step 5s≈181, step 60s≈16 mốc khi inclusive. (41) Khoảng `250/5=50` samples/s. (42) Head còn giữ metadata/chunks của series cũ tới lifecycle phù hợp.
- (43) Head append rate, Head series, active query count/query duration; so scrape sample count. (44) Process ngừng thì rules ngừng, cần HA/heartbeat bên ngoài.
- (45) Không tự xóa WAL/chunks_head/blocks hoặc sửa live TSDB. (46) Tạo timeline; kiểm tra engine query activity, rule duration, Head append/series, scrape metrics; canary từng thay đổi và so kết quả.

## 19. Checklist vận hành hiệu năng Prometheus

### 19.1. Trước khi thay scrape

- [ ] Biết expected targets, `up`, scrape duration, scrape_timeout và sample count theo job.
- [ ] Đo cả `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling`.
- [ ] Hiểu metric relabel drop không loại network/parse cost trước đó.
- [ ] Đã xác định metric nào thực sự cần cho SLO, recording/alerting rules và Grafana.
- [ ] Chỉ tăng scrape interval ở jobs có thể chấp nhận mất resolution; điều chỉnh rate windows phù hợp.
- [ ] Giữ route templates, label domains hữu hạn và không đưa PII/secrets vào labels.

### 19.2. Trước khi sửa TSDB/ingestion

- [ ] Có baseline samples appended/s, Head series, created-series rate và Head chunks.
- [ ] Đã phân biệt throughput với series cardinality và churn.
- [ ] Biết bộ metric families/labels nào tạo series explosion.
- [ ] Theo dõi WAL, compaction, filesystem free và disk I/O; có headroom lưu trữ.
- [ ] Không xóa/sửa thủ công các tệp WAL, `chunks_head` hoặc blocks đang được quản lý.
- [ ] Retention được thiết kế theo SLO/history requirements, không giảm tùy tiện để chữa Head RAM.
- [ ] Có backup/snapshot và restore procedure phù hợp phiên bản nếu cần thao tác dữ liệu.

### 19.3. Trước khi đổi recording/alerting rules

- [ ] Đã đọc rule group durations/intervals, missed iterations và evaluation failures.
- [ ] Mỗi biểu thức PromQL có filter scope và output labels theo contract.
- [ ] Counter `rate()` trước `sum()`; classic histogram giữ `le` khi tính quantile.
- [ ] Evaluation interval phù hợp scrape cadence và độ nhạy cảnh báo.
- [ ] Recording metrics thêm ingestion/storage cost đã được ước tính.
- [ ] Có kế hoạch dual-run/consumer migration nếu đổi tên/schema/semantics; không kỳ vọng backfill tự động.
- [ ] Cảnh báo không bị bỏ lỡ khi Prometheus tải nặng; có monitoring bên ngoài/HA thích hợp.

### 19.4. Trước khi tối ưu Grafana/query

- [ ] Xác minh có query surge bằng active queries/API duration, không chỉ nhìn CPU.
- [ ] Xem Query Inspector: query sau interpolation, start/end, step và response size.
- [ ] Phân biệt query `step` với `rate[W]`, không giảm step để “tăng scrape”.
- [ ] Query scope có `service/environment/job` phù hợp và tránh regex rộng.
- [ ] Max data points, refresh interval và dashboard time range không vượt nhu cầu.
- [ ] Không tăng query concurrency/max-samples/timeout như cách tối ưu đầu tiên.
- [ ] Dùng recording/preaggregation cho workload nhiều consumers nếu đo được lợi ích.
- [ ] Dashboard RPS, p95 và SLI có đơn vị, labels, histogram schema và data coverage đúng.
- [ ] No data, NaN, stale metrics không bị thay bằng số 0 làm mất tín hiệu sự cố.

### 19.5. Sau mỗi thay đổi

- [ ] Có baseline **trước/sau cùng khoảng thời gian và traffic profile**.
- [ ] Đã so CPU/RAM, scrape success/duration, append rate, Head series, rule duration và query latency.
- [ ] Không làm mất các SLO-critical metrics hoặc phá Alertmanager routing labels.
- [ ] Không khiến recorded metrics/alerts phụ thuộc thiếu dữ liệu lịch sử cần thiết.
- [ ] Có owner, change record, rollback và phương án khi quan sát platform itself bị hỏng.
- [ ] Điều chỉnh capacity bằng số đo thực; không suy luận từ một metric duy nhất.

## 20. Nguồn tham khảo chính thức và kết luận

Cú pháp, metric names và giới hạn engine có thể khác theo **phiên bản Prometheus/Grafana hiện có**. Đối chiếu những nguồn chính thức sau trước khi dùng cấu hình/alerts trong production:

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_interval`, `scrape_timeout`, discovery, relabeling và limits.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/) — thiết kế metric và tránh nhãn không hữu hạn.
- [Prometheus — Naming and labels](https://prometheus.io/docs/practices/naming/) — quy tắc đặt tên, đơn vị và độ ổn định label schema.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, range selectors, step và staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, histogram queries và over-time functions.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — aggregation, `topk` và vector matching.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `query`, `query_range`, limits và warnings.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — chu kỳ group evaluation, output samples và các giới hạn.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for`, labels, notifications input.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — Head, WAL, chunks, compaction và retention.
- [Prometheus — Storage operational guidance](https://prometheus.io/docs/prometheus/latest/storage/#operational-aspects) — dự báo lưu trữ, retention và hiệu quả TSDB.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) — `query.max-samples`, `query.max-concurrency`, `query.timeout` và các flags theo version.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — data source và query editor.
- [Grafana — Query Inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/inspect-query/) — PromQL, time range, step, response và hiệu năng dashboard.

**Kết luận:** Hiệu năng Prometheus phải được phân tích theo **bốn tải độc lập nhưng cạnh tranh tài nguyên**. **Scrape** tiêu tốn network/HTTP/parse theo targets, metric volume và cadence; **ingestion** tiêu tốn Head/WAL/chunks/disk theo samples/s, active series và churn; **rule evaluation** tiêu tốn PromQL CPU theo interval và complexity, đồng thời recording rules thêm samples; **query** tiêu tốn CPU/RAM/I/O theo số request, scope, window, time range và step. Hãy đo từng tầng, đọc timeline, làm phép thử có kiểm soát và giữ đầy đủ SLO-critical telemetry. **Một CPU graph tăng cao không chỉ ra giải pháp**; giải pháp đúng phụ thuộc chính xác vào bước đang tạo tải và khả năng quan sát mà bạn cần bảo vệ.
