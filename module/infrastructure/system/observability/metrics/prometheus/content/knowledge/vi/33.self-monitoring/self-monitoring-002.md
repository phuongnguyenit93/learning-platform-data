# Theo dõi thành công scrape, thời lượng và số mẫu thu thập

Một dashboard Grafana báo các hệ thống đều khỏe. Khi sự cố xảy ra, đội vận hành mới phát hiện Prometheus đã ngừng scrape một nhóm exporter từ 20 phút trước. Trường hợp khác, **up=1** nhưng metrics nghiệp vụ biến mất sau khi triển khai metric relabeling; ở một cluster lớn, **scrape_duration_seconds** tăng sát timeout do exporter bắt đầu expose quá nhiều samples.

Bài thuộc chương **Giám sát nội bộ** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Trong hành trình vận hành Prometheus từ scrape, discovery, relabeling và PromQL tới recording/alerting rules, TSDB, Grafana và kiểm soát cardinality, phải giám sát **chính quá trình thu thập** trước khi tin vào dashboard và cảnh báo nghiệp vụ.

**Mục tiêu học tập**

1. Hiểu đúng năm metric tự sinh: **up**, **scrape_duration_seconds**, **scrape_samples_scraped**, **scrape_samples_post_metric_relabeling**, **scrape_series_added**.
2. Phân biệt **up=0** với target biến mất khỏi discovery và tình huống Prometheus tự ngừng chạy.
3. Tính scrape-success ratio theo target/job, headroom timeout, sample filtering ratio, sample count bất thường; tránh nhầm gauge và Counter.
4. Sử dụng extra metrics **scrape_timeout_seconds**, **scrape_sample_limit**, **scrape_body_size_bytes** khi cấu hình cho phép.
5. Định vị lỗi theo các tầng discovery → target relabel → HTTP scrape → parse/limits → metric relabel → TSDB → query.
6. Thiết kế Grafana dashboard, alert rules, expected inventory và một đường giám sát độc lập phù hợp.
7. Thực hành sizing, lab và runbook để chứng minh scrape thực sự khỏe, có đủ dữ liệu và chi phí nằm trong ngân sách.

## 1. Mô hình tự giám sát scrape

### 1.1. Mỗi tầng có một dạng lỗi khác nhau

~~~mermaid
flowchart LR
  D["Discovery<br>tìm targets"] --> T["Target relabel<br>keep/drop"]
  T --> S["HTTP scrape<br>timeout/TLS/response"]
  S --> P["Parse / limits<br>sample và labels"]
  P --> M["Metric relabel<br>drop/rename"]
  M --> I["TSDB ingest"]
  I --> Q["PromQL / Alerts / Grafana"]
~~~

- **Discovery:** một target không được phát hiện thì không có HTTP scrape. Khi target biến mất, series up cũ có thể trở thành stale thay vì về 0.
- **Target relabeling:** candidate bị drop thì không còn target được scrape; đừng tìm HTTP error của một target đã bị loại chủ đích.
- **HTTP scrape:** lỗi DNS, connection, TLS, auth, endpoint, timeout hoặc body size khiến lần scrape thất bại.
- **Parse/limits:** HTTP 200 vẫn có thể thất bại nếu response không hợp lệ hoặc vượt sample/label limits.
- **Metric relabeling:** HTTP scrape thành công nhưng business metrics có thể bị lọc hết.
- **Ingest/TSDB:** output còn sau relabel chưa là cam kết lưu trữ bền vững tới remote backend.
- **Query:** người dùng có thể nhìn sai job/instance/tenant, query time, staleness hoặc datasource.

### 1.2. Định nghĩa một scrape thành công

Một Prometheus target có scrape job, endpoint URL, khoảng thu thập và timeout. Ở mỗi lần scrape, Prometheus ghi trạng thái và một số measurements tự sinh. **Scrape thành công** phản ánh hoạt động lấy/đọc/phân tích chấp nhận dữ liệu theo Prometheus, không đồng nghĩa HTTP API của ứng dụng đang đáp ứng người dùng tốt.

~~~text
Target checkout-a
HTTP GET /metrics
→ parse success / within limits
→ up{job="checkout",instance="checkout-a:9100"} = 1
→ scrape_duration_seconds = 0.240
→ scrape_samples_scraped = 1200
→ scrape_samples_post_metric_relabeling = 900
~~~

Dữ liệu minh họa; tên job/instance, số mẫu và thời gian cần xác minh ở môi trường thực.

### 1.3. Metric nào Prometheus tự tạo?

Theo tài liệu **Jobs and instances**, mỗi lần scrape cho một target có các time series:

| Metric | Kiểu đo / đơn vị | Diễn giải ngắn |
|---|---|---|
| **up** | 0 hoặc 1 | 1 khi scrape thành công; 0 khi thất bại |
| **scrape_duration_seconds** | gauge, giây | Thời lượng của lần scrape |
| **scrape_samples_scraped** | gauge, samples/scrape | Số samples target expose |
| **scrape_samples_post_metric_relabeling** | gauge, samples/scrape | Samples còn lại sau metric relabel |
| **scrape_series_added** | gauge, số series gần đúng/scrape | Số series mới gần đúng được thêm trong lần scrape |

Những metric này **do Prometheus sinh** trong scrape loop; exporter không cần tự expose chúng. Nhóm được gắn target labels như **job, instance**, và có thể có cluster/environment do relabeling.

### 1.4. Bốn kết luận không thể đánh đồng

| Tín hiệu | Nó nói gì | Nó không nói gì |
|---|---|---|
| Target hiện trong Targets UI | Prometheus biết một target được chọn | Kết nối tới endpoint thành công |
| up=1 | Một lần scrape thành công | Dịch vụ nghiệp vụ khỏe/SLO đạt |
| scrape_samples_scraped lớn | Target expose nhiều samples | Dữ liệu đã lưu bền vững hay đủ metrics bắt buộc |
| scrape_samples_post_metric_relabeling nhỏ | Có ít samples sau metric relabel | Tất cả sample giảm là lỗi |
| Query HTTP latency rỗng | Không có series khớp query lúc này | Chắc chắn exporter down |

### 1.5. Scrape metrics là gauge, không phải Counter

Giả sử một target trả 1000 samples lúc 12:00, 800 lúc 12:01, 1250 lúc 12:02. Các con số là **số mẫu từng lần scrape**, được phép tăng/giảm; chúng không phải Counter cộng dồn.

**Không dùng** biểu thức sau để gọi là ingestion throughput:

~~~promql
rate(scrape_samples_scraped[5m])
~~~

Rate dùng cho Counter và có logic reset. Muốn quan sát kích thước response bằng số mẫu, dùng **scrape_samples_scraped** trực tiếp, **avg_over_time**, **max_over_time** hoặc đo tốc độ ingest qua Prometheus self-metrics chuyên dụng với semantics phù hợp.

### 1.6. Quan hệ giữa thời gian scrape và dữ liệu thu thập

Một scrape interval 15s với duration 10s vẫn có thể trả up=1 nhưng rất ít headroom. Một exporter expose 50.000 samples sau relabel trong khi sample_limit=40.000 có thể làm **toàn bộ scrape thất bại**, không chỉ bỏ 10.000 mẫu vượt giới hạn.

Do đó một dashboard cần quan sát đồng thời **success, duration, số mẫu và limits**. Từng metric riêng lẻ có thể che mất nguyên nhân.

## 2. Đọc đúng năm metric scrape nền tảng

### 2.1. up — trạng thái của một lần scrape

~~~text
up{job="checkout",instance="checkout-a:9100"} 1
up{job="checkout",instance="checkout-b:9100"} 0
~~~

**1**: lần scrape gần nhất được đánh giá thành công. **0**: lần scrape thất bại. **Không có series**: target có thể không tồn tại trong discovery, bị relabel drop, series stale, query sai labels/datasource hoặc server không ghi dữ liệu.

Một HTTP 200 có thể đi kèm up=0 nếu parsing/validation hoặc limits thất bại; không dùng HTTP status riêng để thay cho up.

### 2.2. scrape_duration_seconds — độ dài scrape, đơn vị giây

~~~text
scrape_duration_seconds{job="checkout",instance="checkout-a:9100"} 0.230
~~~

Metric đo **thời gian scrape**, không phải latency của request ứng dụng. Giá trị 0.230 nghĩa 230ms. Nếu tăng tới 8.8s với timeout 10s, target có nguy cơ fail khi tải tăng. Khi scrape thất bại, duration và các scrape metrics có thể phản ánh nỗ lực scrape và điều kiện lỗi; phải xem **Targets last error** để xác định nguyên nhân.

### 2.3. scrape_samples_scraped — số mẫu target expose

~~~text
scrape_samples_scraped{job="checkout",instance="checkout-a:9100"} 1200
~~~

Đây là số samples được expose theo Prometheus scrape semantics, **trước metric relabeling**, không phải số unique series trong TSDB, không phải bytes response, không phải requests/s của dịch vụ. Classic histogram có thể sinh nhiều bucket series; native histogram mang bucket data trong sample khác representation, vì vậy khi thay schema cần đánh giá lại baseline.

### 2.4. scrape_samples_post_metric_relabeling — samples còn lại

~~~text
scrape_samples_post_metric_relabeling{job="checkout",instance="checkout-a:9100"} 300
~~~

Nếu trước relabel là 1200 và sau là 300, chênh lệch là 900 samples/scrape trên cùng target. Điều đó có thể là chủ ý (loại high-cardinality metrics) hoặc lỗi filter (loại toàn bộ business metrics). **300 không phải cam kết 300 samples đều được ghi bền vững hoặc đã đến remote backend.**

### 2.5. scrape_series_added — gần đúng số series mới

~~~text
scrape_series_added{job="checkout",instance="checkout-a:9100"} 15
~~~

Đây là **số series mới ước lượng trong lần scrape**, không phải tổng head series. Sau rollout, Pod hash/instance ID đổi liên tục có thể tạo nhiều series mới. Một spike cần kiểm tra metadata churn, nhưng không tự coi 15 là 15 errors.

### 2.6. So sánh cùng labelset

~~~promql
scrape_samples_scraped{job="checkout"}
-
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Phép trừ chỉ có nghĩa khi hai phía được vector matching đúng theo các target labelsets. Nếu đã sum một metric theo job còn metric kia có instance, expression có thể rỗng vì nhãn không khớp. Cẩn thận với nhãn cluster, replica, shard, tenant và changes do scrape target relabel.

### 2.7. Metric relabel không loại bỏ auto-generated up

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: "http_.*"
    action: keep
~~~

Rule trên có thể giữ metrics bắt đầu bằng http_ và bỏ các exporter metrics khác, nhưng Prometheus **không áp dụng metric_relabel_configs cho series tự sinh như up**. Vì vậy up vẫn có thể bằng 1 ngay cả khi tất cả metrics nghiệp vụ của exporter bị bỏ.

### 2.8. Bảng đối chiếu một lần scrape

| Target | up | Duration | Samples scraped | Post relabel | Series added |
|---|---:|---:|---:|---:|---:|
| checkout-a | 1 | 0.23s | 1200 | 300 | 15 |
| checkout-b | 1 | 8.80s | 1300 | 1270 | 40 |
| checkout-c | 0 | 10.00s | 0 | 0 | 0 |

Đây là **bảng mô phỏng**, không phải cam kết mọi lỗi scrape sẽ ghi đúng số 0 hay duration bằng timeout. A đang lọc dữ liệu mạnh; B nguy cơ timeout; C thất bại cần tra error. Không kết luận ứng dụng A xử lý ít requests hơn B từ sample counts.

## 3. up=0, target biến mất và độ tin cậy của giám sát

### 3.1. Trạng thái hiện tại theo target

~~~promql
up{job="checkout",instance="checkout-a:9100"}
~~~

Ở evaluation time T, PromQL chọn sample phù hợp theo lookback/staleness semantics. Query "now" không tự khởi tạo HTTP scrape đúng lúc người dùng bấm nút.

### 3.2. Các target đang scrape fail

~~~promql
up{job="checkout"} == 0
~~~

So sánh không dùng modifier bool **lọc** chỉ những phần tử có giá trị bằng 0. Nó phù hợp làm alert expression nhưng không phát hiện target đã hoàn toàn biến mất.

### 3.3. Đếm số target đã được Prometheus ghi nhận

~~~promql
count(up{job="checkout"})
~~~

Số series up hiện có là **observed target count**, không phải số Pod Kubernetes, replicas mong muốn hoặc tổng discovered candidates. Nếu một target bị target relabel drop, thường không có up series cho nó.

### 3.4. Đếm targets healthy

~~~promql
sum(up{job="checkout"})
~~~

Vì up chỉ là 0 hoặc 1, tổng bằng số target có up=1. Nếu mọi up hiện diện bằng 0 thì tổng bằng 0. Nhưng khi **không còn bất kỳ series up nào**, một phép tổng hợp có thể không sinh ra kết quả mong muốn; cần xử lý absence riêng.

### 3.5. Tỷ lệ success của các targets đang hiện diện

~~~promql
100 *
sum(up{job="checkout"})
/
count(up{job="checkout"})
~~~

Nếu 3 targets hiện diện, 2 thành công:

~~~text
Successful = 2
Observed = 3
Current scrape success ratio = 2/3 ≈ 66.67%
~~~

**Cảnh báo:** nếu thực tế có **4 targets kỳ vọng** mà một target đã rơi khỏi discovery, mẫu số ở phép tính này chỉ còn 3. Dashboard có thể báo 66.67% nhưng ratio theo inventory thật là 2/4=50%. Không lấy observed population thay cho expected inventory.

### 3.6. Tỷ lệ scrape thành công theo 30 phút

~~~promql
avg_over_time(
  up{job="checkout",instance="checkout-a:9100"}[30m]
)
~~~

Nếu có 18 success samples và 2 failed samples được quan sát, kết quả là 0.9. Đó là **tỷ lệ success của các up samples hiện có**, không tự phạt những khoảng target đã biến mất hoặc Prometheus chết và không phát samples. Không gọi đây là độ sẵn sàng tuyệt đối của ứng dụng.

### 3.7. Một target thất bại liên tục

~~~promql
max_over_time(
  up{job="checkout"}[5m]
) == 0
~~~

Trong những series có up samples ở cửa sổ, biểu thức trả target không có lần nào up=1. Nếu suốt 5 phút không có sample, range có thể không còn element, do đó không phát hiện absence.

Alert rule vận hành thường dùng:

~~~promql
up{job="checkout"} == 0
~~~

kết hợp **for: 5m** để giảm nhiễu một lần scrape thất bại. Cần thêm kiểm tra **mất mục tiêu**.

### 3.8. Phát hiện toàn job không còn up

~~~promql
absent(up{job="checkout"})
~~~

Trả một phần tử giá trị 1 khi **không có bất kỳ series up nào khớp**, ngược lại trả empty vector. Nó không phát hiện một instance mất khi job còn các instances khác.

### 3.9. Phát hiện một target ổn định bị mất

~~~promql
absent(
  up{job="checkout",instance="checkout-a:9100"}
)
~~~

Phù hợp khi địa chỉ target tĩnh và được quản lý ổn định. Với Kubernetes Pods thay IP khi rollout, alert theo Pod IP cố định có thể false positive; cần stable service identity hoặc expected workload inventory từ nguồn khác.

### 3.10. Thiếu hoàn toàn samples trong một khoảng

~~~promql
absent_over_time(
  up{job="checkout",instance="checkout-a:9100"}[10m]
)
~~~

Đây là phép kiểm tra **không có up sample** trong 10 phút, khác với up=0 (có sample nhưng scrape fail). Khi truy vấn 10 phút sau lúc target biến mất, kết quả có thể rõ hơn instant absent.

### 3.11. Cảnh báo target count giảm so với danh sách cố định

Ví dụ job tĩnh phải có đúng **3 targets**:

~~~promql
(count(up{job="checkout"}) or vector(0)) < 3
~~~

Dùng or vector(0) để bổ sung số 0 khi job hoàn toàn không có up series. Nhưng expected=3 là policy **hardcoded**. Với Kubernetes Horizontal Pod Autoscaler, expected target count phải đến từ một nguồn inventory như desired replicas, Service/EndpointSlice hoặc control-plane metrics, và phải hiểu khác biệt giữa Pod/Service/Endpoints target roles.

### 3.12. Target mất và Prometheus chết là hai bài toán khác nhau

~~~text
Prometheus A có scrape job "self" tới /metrics của chính A.
A chạy -> up{job="self"}=1.
A chết hoàn toàn -> A không còn gửi/ghi bất kỳ up sample mới nào.
~~~

Không thể tự cảnh báo chắc chắn về cái chết hoàn toàn của A bằng **chính A**. Nên có **Prometheus B độc lập**, blackbox checker, external synthetic monitoring hoặc cơ chế HA/Alertmanager để giám sát A. Đồng thời kiểm tra alert delivery path, không chỉ độ khỏe của web endpoint.

### 3.13. Đừng dùng metrics availability làm SLA ứng dụng

Exporter up=1 nhưng ứng dụng trả lỗi 500 cho người dùng vẫn xảy ra. Exporter sidecar có thể còn chạy khi app process không xử lý requests. Kết hợp scrape health với RED/SLO metrics, probes, logs và tracing theo yêu cầu; **scrape up** là chất lượng telemetry, không thay cho customer availability.

## 4. Thời lượng scrape và khoảng an toàn trước timeout

### 4.1. Đọc metric theo giây

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

Metric là gauge đo duration theo từng scrape. Nếu value 0.23, nghĩa là 230ms. Đừng nhầm với latency của API route hoặc duration của PromQL query.

### 4.2. Các nguyên nhân scrape dài

- Endpoint phản hồi chậm vì app/exporter CPU, mutex, GC, collectors riêng.
- Response có quá nhiều metrics hoặc histograms nhiều buckets.
- Network latency, TLS handshake, proxy, service mesh hoặc slow HTTP response.
- Parse/validation processing nhiều samples/labels.
- Remote exporter probe (blackbox, SQL exporter) timeout gần giới hạn.
- CPU/memory pressure ở chính Prometheus hoặc concurrent scrapes quá lớn.

Một scrape_duration tăng không cho biết tự động đâu là bottleneck. Cần so với scrape samples, payload, source CPU, network và Targets last error.

### 4.3. Bật extra scrape metrics theo cấu hình hiện hành

Trong Prometheus mới, có thể bật:

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  extra_scrape_metrics: true

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - "checkout-a:9100"
          - "checkout-b:9100"
~~~

Với phiên bản hỗ trợ **extra_scrape_metrics**, mỗi target có thêm:

~~~text
scrape_timeout_seconds
scrape_sample_limit
scrape_body_size_bytes
~~~

**Default hiện hành là false**. Cờ CLI cũ **--enable-feature=extra-scrape-metrics** đã được đánh dấu deprecated; khi có cấu hình YAML mới, ưu tiên xác minh và dùng option đó. Nếu không thấy ba metrics trên, kiểm tra server version, actual loaded config và job overrides trước khi tạo alerts dựa trên chúng.

### 4.4. Tỷ lệ dùng gần hết timeout

~~~promql
scrape_duration_seconds{job="checkout"}
/
scrape_timeout_seconds{job="checkout"}
~~~

Nếu scrape duration 8.5s, timeout 10s, ratio=0.85. Càng gần 1 càng ít thời gian dự phòng. Có thể biểu thị phần trăm:

~~~promql
100 *
scrape_duration_seconds{job="checkout"}
/
scrape_timeout_seconds{job="checkout"}
~~~

Với extra metrics chưa bật, vế mẫu không tồn tại và query rỗng; không viết alert rồi mặc định production đã có metric này.

### 4.5. Ngưỡng cảnh báo gợi ý

~~~promql
(
  scrape_duration_seconds{job="checkout"}
  /
  scrape_timeout_seconds{job="checkout"}
) > 0.8
~~~

Đây là tín hiệu **capacity risk**, không phải failure. Dùng for: 10m hoặc window smoothing để tránh nhiễu, phân biệt service-critical và batch/exporter probes có thời gian chạy dài bình thường.

### 4.6. Khi extra metric chưa có

Nếu job có timeout cố định 10s và team quản lý đúng cấu hình:

~~~promql
scrape_duration_seconds{job="checkout"} > 8
~~~

Ngưỡng tuyệt đối **8s** chỉ đúng với scrape_timeout=10s. Nếu các scrape targets có timeout override theo relabel/config, một ngưỡng chung có thể sai. Kiểm tra actual Targets scrapeTimeout và loaded config.

### 4.7. Dùng max_over_time và quantile_over_time

~~~promql
max_over_time(
  scrape_duration_seconds{job="checkout"}[15m]
)
~~~

cho scrape duration lớn nhất được ghi trong 15 phút.

~~~promql
quantile_over_time(
  0.95,
  scrape_duration_seconds{job="checkout"}[30m]
)
~~~

cho p95 của **các phép đo duration scrape** trong 30 phút, không phải p95 request latency ở ứng dụng. Với interval khác nhau, samples phân bố không đều và Prometheus outage, đây là quantile trên dữ liệu có mặt, không phải sự thật thời gian liên tục.

### 4.8. Khi duration gần timeout nhưng up vẫn 1

~~~text
12:00 up=1, duration=6.2s / timeout=10s
12:01 up=1, duration=8.9s / timeout=10s
12:02 up=0, duration xấp xỉ 10s
~~~

Đây là một chuỗi giả định có thể xảy ra. **Duration tăng là leading indicator**, nhưng không thể tự khẳng định 12:02 fail chỉ do duration; phải xem lastError để phân biệt timeout/parse/limit.

### 4.9. Scrape interval và timeout không đồng nhất

- **scrape_interval:** Prometheus lên lịch thu thập bao lâu một lần.
- **scrape_timeout:** tối đa bao lâu được chờ một lần scrape; theo config không được lớn hơn interval.
- **scrape_duration_seconds:** độ dài thực tế lần scrape gần đây.
- **evaluation_interval:** tần suất evaluate recording/alerting rules; khác scrape interval.

Ví dụ interval=30s, timeout=10s, duration=9s. Việc duration < interval không có nghĩa headroom an toàn: còn đúng 1s đến deadline của lần scrape đó.

### 4.10. Headroom gần hết không được giải quyết chỉ bằng tăng timeout

Tăng timeout có thể làm scrape chuyển từ fail sang success, nhưng đồng thời trì hoãn phát hiện target down và tăng concurrent scrape footprint. Trước khi tăng, kiểm tra exporter collection cost, payload size, unnecessary label dimensions, CPU/RAM và network. Chỉ tăng khi đã đánh giá tradeoffs và giảm tải nguồn không đủ.

## 5. Samples scraped, post relabel và độ đúng dữ liệu

### 5.1. Đếm samples theo một target

~~~promql
scrape_samples_scraped{
  job="checkout",
  instance="checkout-a:9100"
}
~~~

Một target trả 1000 samples hôm qua và 5000 hôm nay có thể do thêm nhiều metrics, histogram buckets hoặc labels; nhưng cũng có thể do **cấu hình scrape/native histogram format** thay đổi. Không dùng chỉ con số này để suy unique active series hay số observations nghiệp vụ.

### 5.2. Sau metric relabeling còn bao nhiêu?

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Lúc này có thể có filter như:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'go_.*|process_.*'
    action: drop
~~~

Filter ở ví dụ bỏ Go/process metrics trước TSDB, nhưng HTTP scrape vẫn tải chúng. Nếu cần giảm exporter CPU/network, phải chỉnh instrumentation/collector source, **không** chỉ metric_relabel.

### 5.3. Số mẫu bị lọc trong một lần scrape

~~~promql
scrape_samples_scraped{job="checkout"}
-
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Ví dụ 1200 trước, 300 sau → chênh 900. Một tỷ lệ:

~~~promql
100 *
(
  scrape_samples_scraped{job="checkout"}
  -
  scrape_samples_post_metric_relabeling{job="checkout"}
)
/
clamp_min(scrape_samples_scraped{job="checkout"}, 1)
~~~

Diễn giải là **phần trăm samples giảm qua metric relabeling** theo các gauge hiện hữu, có tránh chia cho 0 ở mẫu số. Nếu scrape thất bại hoặc response không hợp lệ, các scrape gauge có thể không phản ánh một payload đã được chấp nhận đầy đủ; không coi tỷ lệ này là accounting chắc chắn khi up=0.

### 5.4. Tỷ lệ còn lại sau filter

~~~promql
100 *
scrape_samples_post_metric_relabeling{job="checkout"}
/
clamp_min(scrape_samples_scraped{job="checkout"}, 1)
~~~

- 100%: không có chênh lệch giữa hai metric.
- 25%: ví dụ còn 300/1200.
- 0%: không còn samples từ target sau metric relabeling; **up vẫn có thể bằng 1**.

Không luôn coi 25% là sai: exporter có thể expose nhiều runtime metrics được chủ ý drop. Cần baseline theo từng job/team và kiểm tra business metrics bắt buộc.

### 5.5. Khi post samples giảm đột ngột

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
<
0.5 * avg_over_time(
  scrape_samples_post_metric_relabeling{job="checkout"}[1h]
)
~~~

Biểu thức là ví dụ so giá trị hiện tại với mức trung bình 1 giờ **theo cùng target labels**. Cần đảm bảo window có đủ dữ liệu đại diện và không đúng lúc autoscaling/rollout, khi metric count biến đổi hợp lệ. Không alert cứng chỉ dựa vào 50% cho tất cả exporters.

### 5.6. Giám sát spikes về số mẫu

~~~promql
scrape_samples_scraped{job="checkout"}
>
2 * avg_over_time(
  scrape_samples_scraped{job="checkout"}[1h]
)
~~~

Tình huống này gợi ý exporter vừa expose thêm nhiều samples. Cần kiểm tra sample_limit, memory/CPU và label cardinality. Nếu 1 giờ trước toàn 0 hoặc scraper chưa đủ 1 giờ hoạt động, biểu thức dễ gây nhiễu; cần startup grace period và window hợp lý.

### 5.7. Đọc scrape_series_added

~~~promql
scrape_series_added{job="checkout"}
~~~

Một spike ở series_added có thể xảy ra trong rollout hoặc sau khi đổi label cardinality. Nhưng đây là **ước lượng series mới của một scrape**, không phải Counter. Đừng dùng rate(scrape_series_added[5m]) như "series mới mỗi giây". Muốn đo churn tổng thể, phải kết hợp TSDB self-metrics, metadata metrics và so sánh active/historical series.

### 5.8. Sample counts không đo số request ứng dụng

~~~text
Service A có 100 req/s, exporter expose 2.000 metric samples
Service B có 1.000 req/s, exporter expose 500 metric samples
~~~

Tốc độ request không tỷ lệ với số mẫu Prometheus scrape. Một Counter metric http_requests_total có thể lưu **một time series cho một label combination**, bất kể có 10 hay 10 triệu requests trong khoảng scrape.

### 5.9. Khi sample counts đều khỏe nhưng metric quan trọng thiếu

~~~promql
absent(
  http_requests_total{job="checkout",service="checkout"}
)
~~~

Đây là kiểm tra một metric cụ thể theo expected labels, không thay thế up. Một exporter có thể trả 300 Go/process metrics và bỏ metric API latency; scrape sample counts vẫn có thể trông ổn. Nên định nghĩa "required metrics" theo instrumentation contract, và điều chỉnh khi metric chỉ xuất hiện sau event.

### 5.10. Post relabel không phải TSDB durability

Scrape samples post metric relabeling có thể là đầu vào được chấp nhận của scrape pipeline, nhưng các điểm sau vẫn cần giám sát độc lập:

- Write errors, duplicate/out-of-order timestamps hoặc invalid samples.
- Storage/WAL persistence/disk capacity.
- Recording rules fail hoặc evaluation misses.
- Remote write queue/receiver lag, retry và dropped samples.
- Downstream query backend retention và tenant authorization.

Không dùng một gauge post relabel để cam kết dữ liệu cuối cùng đã đến Grafana hoặc long-term backend.

## 6. Extra scrape metrics và giới hạn bảo vệ

### 6.1. Bật metric theo dõi timeout, sample limit và body size

Prometheus mới hỗ trợ cấu hình:

~~~yaml
global:
  extra_scrape_metrics: true

scrape_configs:
  - job_name: checkout
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 5000
    body_size_limit: 20MB
    static_configs:
      - targets: ["checkout-a:9100", "checkout-b:9100"]
~~~

Khi được bật, Prometheus phát thêm các metrics:

| Metric | Đơn vị | Ý nghĩa |
|---|---|---|
| **scrape_timeout_seconds** | seconds | Timeout được cấu hình cho scrape target |
| **scrape_sample_limit** | samples | Giới hạn số samples/scrape; 0 nghĩa không giới hạn |
| **scrape_body_size_bytes** | bytes | Kích thước response không nén; có sentinel lỗi |

**Mặc định extra_scrape_metrics=false** theo tài liệu config hiện hành. Feature flag CLI trước đây **--enable-feature=extra-scrape-metrics** đã deprecated; kiểm tra đúng phiên bản trước khi bật.

### 6.2. Headroom trước khi timeout

~~~promql
scrape_duration_seconds{job="checkout"}
/
scrape_timeout_seconds{job="checkout"}
~~~

Duration 8.5 giây và timeout 10 giây cho tỷ lệ 0.85. Cảnh báo khi cao hơn 80% trong khoảng dài:

~~~promql
(
  scrape_duration_seconds{job="checkout"}
  /
  scrape_timeout_seconds{job="checkout"}
) > 0.8
~~~

Đây là **capacity risk**, chưa phải scrape failure. Cần kiểm tra network, CPU, memory, payload và source exporter.

### 6.3. Sample limit được tính sau metric relabeling

~~~text
Exporter trả:                         6000 samples
Metric relabeling giữ lại:            5500 samples
sample_limit:                         5000
Kết quả:                              scrape failed
~~~

Theo Prometheus configuration, vượt sample_limit sau metric relabel khiến **toàn bộ scrape bị coi là thất bại**, không mặc định lưu 5000 samples đầu rồi bỏ phần dư.

Nếu giữ 4500/6000 thì đã qua sample limit, nhưng vẫn có thể lỗi body size, labels, parsing, TLS hoặc timeout.

### 6.4. Tỷ lệ sử dụng sample limit

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
/
(scrape_sample_limit{job="checkout"} > 0)
~~~

Phép so sánh giữ nguyên các giá trị giới hạn **lớn hơn 0** nên tránh chia cho 0 ở những target không cấu hình sample limit. Ví dụ 4500/5000=0.90. Tùy baseline, có thể cảnh báo trước khi đạt 100%.

### 6.5. Kích thước body phản hồi

~~~promql
scrape_body_size_bytes{job="checkout"}
~~~

Theo tài liệu, đây là **uncompressed response size** khi scrape thành công. Nếu vượt body_size_limit, metric có thể là **-1**; với các lỗi scrape khác là **0**. Giá trị -1 là sentinel lỗi, không phải một response có kích thước âm.

~~~promql
scrape_body_size_bytes{job="checkout"} == -1
~~~

Phép kiểm tra trên cần extra scrape metrics; nếu metric vắng mặt, kết quả rỗng không có nghĩa chắc chắn không bị body limit.

### 6.6. Các giới hạn thường gặp

| Giới hạn | Giai đoạn ảnh hưởng | Hành vi cần lưu ý |
|---|---|---|
| sample_limit | Sau metric relabel | Cả scrape failed nếu vượt |
| body_size_limit | Khi nhận response | Có thể fail toàn scrape |
| label_limit | Số nhãn của sample | Fail scrape nếu có sample vượt |
| label_name_length_limit | Số bytes của tên nhãn | Fail scrape |
| label_value_length_limit | Số bytes của giá trị nhãn | Fail scrape |
| target_limit | Sau target relabel, trước scrape | Có thể đánh dấu targets failed mà không HTTP scrape |

Không dùng các limits để thay chính sách kiểm soát cardinality. Một target_limit=100 không phải bộ chọn ngẫu nhiên 100 targets trong số 1000.

### 6.7. Lưu ý về native histograms

Một classic histogram có nhiều float bucket series, trong khi native histogram có thể là một histogram sample chứa nhiều buckets bên trong. Khi migrate sang native, **scrape_samples_scraped** có thể giảm mà số observations nghiệp vụ không đổi. **scrape_body_size_bytes** và TSDB storage bytes cũng không giảm theo tỷ lệ cố định.

Nếu cùng thời điểm chuyển schema, baseline alert samples count cần được xem lại. Không gọi sample count giảm là data loss trước khi kiểm tra histogram_count và query thực.

### 6.8. Metric biến mất do chưa bật extra

Nếu query scrape_timeout_seconds không có dữ liệu, kiểm tra:

1. Server Prometheus version.
2. global.extra_scrape_metrics và job.extra_scrape_metrics.
3. Reload/config đang chạy thực tế.
4. Datasource và labels của query.
5. Remote write filtering nếu querying downstream backend.

Đừng tạo alert duration/timeout ratio cho toàn cluster khi một số Prometheus shards chưa bật metrics đó.

## 7. Cấu hình tự scrape và giám sát Prometheus từ bên ngoài

### 7.1. Prometheus scrape chính nó

Một cấu hình tự chứa cho **lab**:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s
  extra_scrape_metrics: true

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: checkout
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 5000
    body_size_limit: 20MB
    static_configs:
      - targets:
          - "checkout-a:9100"
          - "checkout-b:9100"
~~~

Các host là placeholder, không được coi là DNS production. **localhost:9090** trỏ tới chính network namespace của Prometheus process/container; trong Kubernetes một container khác có thể cần Service DNS, không được tự giả định localhost trỏ đúng.

### 7.2. Kiểm tra YAML và reload theo quyền

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Lệnh trên kiểm tra config syntax và một số quy tắc, không kiểm tra endpoint HTTP reachable. Reload cấu hình theo deployment hoặc lifecycle API có cấp quyền; **POST /-/reload** chỉ hoạt động khi server bật **--web.enable-lifecycle** hoặc có phương thức reload phù hợp.

Sau reload:

~~~promql
prometheus_config_last_reload_successful
~~~

Giá trị 1 cho biết lần reload gần nhất thành công, không đảm bảo các targets mới đều scrape khỏe. Xem Targets UI và cấu hình đã load thực.

### 7.3. Giám sát job tự scrape

~~~promql
up{job="prometheus-self"}
~~~

~~~promql
scrape_duration_seconds{job="prometheus-self"}
~~~

~~~promql
scrape_samples_scraped{job="prometheus-self"}
~~~

Từ job này còn có các Prometheus self-metrics như:

~~~promql
prometheus_tsdb_head_series{job="prometheus-self"}
~~~

**prometheus_tsdb_head_series** đếm active series ở head TSDB; nó không cùng đơn vị với **scrape_samples_scraped** (samples trong một lần scrape). Không so hai số như một phép đo biến động ingestion duy nhất.

### 7.4. Một Prometheus chết không thể tự báo up=0

~~~text
A alive: A scrape /metrics của A → A ghi up{job="prometheus-self"}=1
A dies: A ngừng ghi mọi samples, kể cả up=0 của chính A
~~~

Vì vậy cần một checker/Prometheus B ở **failure domain khác** để giám sát A, và một đường gửi alert hoạt động ngoài A. Có thể kết hợp endpoint health/readiness với blackbox probe, nhưng **HTTP readiness** và scrape-self-health là các tín hiệu khác nhau.

### 7.5. Kiến trúc white-box + black-box

~~~mermaid
flowchart LR
  Targets["Exporters + apps"] --> A["Prometheus A"]
  A --> AlertA["Alertmanager"]
  B["Prometheus B độc lập"] -->|"scrape metrics/health A"| A
  B --> AlertB["Alertmanager / alert route"]
~~~

Đường B→A trong sơ đồ có nghĩa **B chủ động quan sát A**, không phải A gửi mẫu khi đã chết. Sơ đồ chỉ minh họa, chưa thay thế kế hoạch HA, query failover, alert dedup và notification end-to-end tests.

### 7.6. Không nhầm scrape health với dữ liệu remote

Prometheus có thể scrape local targets thành công và lưu local TSDB, trong khi **remote_write** bị backlog, receiver reject hoặc network outage. Trong tình huống này up và scrape sample metrics có thể vẫn bình thường. Cần monitor remote storage queue/lag/retry/receiver bằng self-metrics riêng theo phiên bản.

### 7.7. Sử dụng nguồn inventory độc lập

Trong môi trường Kubernetes, số Pod replicas mong muốn có thể lấy từ kube-state-metrics hoặc control-plane; trong static targets, lấy từ inventory/IaC. Target list tự quan sát là **observed set**, không đủ để chứng minh không mất target.

Một ví dụ job cố định kỳ vọng đúng hai endpoints:

~~~promql
(count(up{job="checkout"}) or vector(0)) != 2
~~~

Khi autoscaling thay đổi target count hợp lệ, một số cố định có thể alert sai. Thiết kế expected set theo workload ownership và policy.

### 7.8. Các self-metrics bổ trợ khi scrape có vấn đề

- **prometheus_tsdb_head_series**: series đang ở TSDB head, hữu ích khi sample count/cardinality tăng.
- **process_resident_memory_bytes** và **process_cpu_seconds_total**: tải của Prometheus process.
- **prometheus_rule_evaluation_failures_total** hoặc rule manager metrics tương đương: kiểm tra evaluation errors khi alert không chạy.
- Metrics remote storage, WAL và TSDB append errors phù hợp phiên bản: xem lỗi ingestion hoặc remote write.
- Go runtime metrics trên exporter: giúp hiểu memory/GC khi scrape_duration tăng.

Không mặc định mọi metric tồn tại trên mọi exporter/distro. Xác minh metric names/labels trong self /metrics của phiên bản đang chạy.

### 7.9. Bảo vệ self-metrics và UI

Prometheus /metrics, /targets, /api/v1/targets và admin endpoints có thể tiết lộ địa chỉ nội bộ, labels và topology. Dùng network/TLS/authn/authz thích hợp; không public dashboard/source metadata tùy tiện. Không bật admin/lifecycle write API chỉ để làm bài lab.

## 8. Bộ truy vấn PromQL cho dashboard sức khỏe scrape

### 8.1. Failed targets tại thời điểm hiện tại

~~~promql
up == 0
~~~

Có thể chọn job:

~~~promql
up{job="checkout"} == 0
~~~

Từng target được giữ nguyên labels. Đây không phải danh sách những target đã biến mất khỏi discovery.

### 8.2. Tổng số targets lỗi theo job

~~~promql
count by (job) (
  up == 0
)
~~~

Do so sánh lọc series healthy, những job không có failed targets **không xuất hiện**. Muốn hiển thị số lỗi kể cả 0 cho jobs đang tồn tại:

~~~promql
count by (job) (up)
-
sum by (job) (up)
~~~

Nếu toàn job biến mất, cả hai aggregate cũng có thể không xuất hiện. Cần panel kiểm tra expected count/absence riêng.

### 8.3. Tỷ lệ scrape success tức thời theo job

~~~promql
100 *
sum by (job) (up)
/
count by (job) (up)
~~~

Định dạng Grafana **percent 0–100**. Chỉ là ratio trên **observed up time series hiện tại**, không phải customer availability hoặc tỷ lệ đủ target inventory.

### 8.4. Scrape success theo thời gian của một target

~~~promql
avg_over_time(
  up{job="checkout",instance="checkout-a:9100"}[1h]
)
~~~

Định dạng **percent 0–1** hoặc nhân 100 để dùng 0–100. Tỷ lệ tính trên samples quan sát, không tự đánh giá missing samples như failures.

### 8.5. Số targets hiện diện và khỏe

~~~promql
count by (job) (up)
~~~

~~~promql
sum by (job) (up)
~~~

Hai truy vấn trả **observed** và **healthy** target counts. So với expected count từ inventory để phát hiện discovery gaps.

### 8.6. Timeout headroom

~~~promql
100 *
scrape_duration_seconds
/
scrape_timeout_seconds
~~~

Cần extra scrape metrics; nếu metric chưa bật thì query rỗng. Để thấy target chậm nhất trong job:

~~~promql
max by (job) (
  100 *
  scrape_duration_seconds
  /
  scrape_timeout_seconds
)
~~~

Metric theo percent. Dùng thresholds có chủ đích và link runbook, không hứa threshold 80% là một nguyên tắc phổ quát.

### 8.7. p95 thời gian scrape theo target

~~~promql
quantile_over_time(
  0.95,
  scrape_duration_seconds[30m]
)
~~~

Đây là p95 **theo thời gian cho từng target**, không phải p95 API requests. Khác với:

~~~promql
quantile by (job) (
  0.95,
  scrape_duration_seconds
)
~~~

vốn tính p95 **qua các targets** ở một evaluation instant.

### 8.8. Số mẫu trước và sau metric relabel

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Nên overlay hai lines theo instance để thấy sự khác biệt. Đừng chỉ hiển thị tổng job; một target expose quá nhiều mẫu có thể bị che bởi trung bình.

### 8.9. Mức lọc samples, tính phần trăm

~~~promql
100 * (
  1
  -
  scrape_samples_post_metric_relabeling{job="checkout"}
  /
  clamp_min(scrape_samples_scraped{job="checkout"}, 1)
)
~~~

Nếu before=1200, after=300, ratio lọc=75%. Khi before=0, công thức dùng clamp để tránh chia 0; phải thêm alert/annotation riêng cho target không còn samples thay vì tin ratio phản ánh đầy đủ.

### 8.10. Top 10 targets theo post samples

~~~promql
topk(
  10,
  scrape_samples_post_metric_relabeling
)
~~~

Dùng khi muốn tìm outliers. Đây là top target sample count, không phải top request rate. Muốn phân tích nhãn gây nở series, bổ sung TSDB/cardinality analysis.

### 8.11. Scrape series churn

~~~promql
scrape_series_added{job="checkout"}
~~~

~~~promql
max_over_time(
  scrape_series_added{job="checkout"}[15m]
)
~~~

Metric series_added là gauge/ước lượng, không dùng rate cho metric này. Sau deploy mới, burst có thể hợp lệ; xem labels có high-cardinality/ephemeral IDs.

### 8.12. Body bytes hoặc sentinel lỗi

~~~promql
scrape_body_size_bytes
~~~

~~~promql
scrape_body_size_bytes == -1
~~~

Body size trong bytes **không nén**; -1 là dấu hiệu vượt body_size_limit theo tài liệu. Cần extra scrape metrics; không hứa metric xuất hiện mọi nơi.

### 8.13. Tách panel theo nhóm

| Nhóm dashboard | Panel đề xuất |
|---|---|
| Coverage | Expected/observed targets, missing job, dropped target count |
| Reliability | up per target, failed targets, avg_over_time(up) |
| Latency/headroom | scrape_duration, duration/timeout, p95 scrape duration |
| Ingestion shape | scraped/post samples, filtered %, series_added |
| Limits | sample_limit usage, body_size_bytes sentinel, target/label limits errors |
| Context | Prometheus head series, source CPU, rollout/version, query labels |

### 8.14. Biến job/instance và source datasource

Khi dùng Grafana, biến job/instance từ label values của up chỉ thể hiện **những targets còn được quan sát**. Nếu một job biến mất, biến chọn có thể biến mất theo; nên có inventory-derived panels hoặc static references cho các targets bắt buộc.

Lựa chọn datasource cũng rất quan trọng: local Prometheus và long-term backend có thể khác labelsets, retention hoặc remote write lag. Một dashboard scrape-health nên ưu tiên truy vấn nơi **thực sự ingest scrape metrics**, không chỉ nhìn external storage tình cờ có khoảng trống.

## 9. Alerting rules cho scrape health có kiểm soát nhiễu

### 9.1. Mục tiêu thiết kế

Một alert tốt phải trả lời **điều gì hỏng**, **ở đâu**, **khi nào**, **mức ảnh hưởng**, **ai chịu trách nhiệm** và **runbook cần làm gì**. Scrape failures có thể chỉ là một nấc suy giảm observability, chưa chắc người dùng bị ảnh hưởng. Phân loại severity theo criticality, số replicas, thời gian mất telemetry và khả năng dự phòng.

### 9.2. Ví dụ rules file đầy đủ

~~~yaml
groups:
  - name: scrape-health
    interval: 30s
    rules:
      - alert: TargetScrapeFailed
        expr: up{job="checkout"} == 0
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape failed for {{ $labels.job }}/{{ $labels.instance }}"
          description: "Target has failed scrapes for 5 minutes. Check Targets lastError and exporter/network."

      - alert: CheckoutJobMissing
        expr: absent(up{job="checkout"})
        for: 5m
        labels:
          severity: critical
          team: platform
        annotations:
          summary: "No observed scrape targets for checkout"
          description: "Entire checkout job has no up series; inspect service discovery, relabeling, Prometheus health."

      - alert: CheckoutTargetCountLow
        expr: (count(up{job="checkout"}) or vector(0)) < 2
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Observed checkout targets below expected inventory"
          description: "Static lab expects 2 targets; replace this threshold with a maintained source of truth."

      - alert: TargetScrapeNearTimeout
        expr: |
          (
            scrape_duration_seconds{job="checkout"}
            /
            scrape_timeout_seconds{job="checkout"}
          ) > 0.8
          and
          (up{job="checkout"} == 1)
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape duration is near timeout on {{ $labels.instance }}"
          description: "Check exporter CPU, response volume, timeout and network."

      - alert: TargetNearSampleLimit
        expr: |
          (
            scrape_samples_post_metric_relabeling{job="checkout"}
            /
            (scrape_sample_limit{job="checkout"} > 0)
          ) > 0.85
          and
          (up{job="checkout"} == 1)
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape sample count near limit on {{ $labels.instance }}"
          description: "Review sample growth, metric labels and scrape sample_limit."

      - alert: ScrapeBodySizeExceeded
        expr: scrape_body_size_bytes{job="checkout"} == -1
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape body size limit hit on {{ $labels.instance }}"
          description: "Inspect Targets lastError and exporter response size."

      - alert: CheckoutScrapeSamplesUnexpectedlyEmpty
        expr: |
          (scrape_samples_post_metric_relabeling{job="checkout"} == 0)
          and
          (up{job="checkout"} == 1)
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape succeeds but no exporter samples survive relabeling"
          description: "Check metric_relabel_configs and exporter metric family names."
~~~

**Quan trọng:** các rules này giả định job tĩnh **checkout** với 2 expected targets, và **extra_scrape_metrics=true**. Đừng copy toàn bộ cho môi trường không có extra metrics; những alert như NearTimeout/NearSampleLimit/BodySizeExceeded sẽ không có input, thường giữ trạng thái inactive dù hệ thống gặp vấn đề.

### 9.3. Rule MissingJob có thể trùng với TargetCountLow

Khi mất toàn bộ job, cả **CheckoutJobMissing** và **CheckoutTargetCountLow** có thể active. Trong production, dùng Alertmanager routing/inhibition theo policy để tránh spam, hoặc gộp severity phù hợp. Đây là vấn đề operational design, không phải PromQL tự loại trừ.

### 9.4. Alert for không đồng nghĩa kiểm tra mọi scrape

~~~yaml
- alert: TargetScrapeFailed
  expr: up{job="checkout"} == 0
  for: 5m
~~~

Nếu evaluation_interval=30s, trạng thái phải duy trì đủ 5 phút **qua các evaluations**, không phải đúng 10 HTTP scrapes theo nghĩa tuyệt đối. Khi target biến mất làm expression rỗng, alert có thể resolve thay vì chờ forever; cần MissingJob/TargetCountLow.

### 9.5. Tùy chọn keep_firing_for

Prometheus alert rule hỗ trợ **keep_firing_for** ở các phiên bản mới để hạn chế flapping sau một lần điều kiện không còn true. Đây **không thay thế** absence detection và có thể làm alert tiếp tục firing dù một target đã recovered. Dùng có chủ đích, được document rõ.

### 9.6. Cảnh báo toàn job không còn samples up

~~~yaml
- alert: TargetListEmpty
  expr: absent_over_time(up{job="checkout"}[10m])
  labels:
    severity: critical
  annotations:
    summary: "No checkout scrape state samples in the last 10 minutes"
~~~

Expression kiểu này chỉ phát sau khi cửa sổ không có samples, khác TargetScrapeFailed (có up=0). Tuy nhiên khi **chính Prometheus đã chết**, rule engine không chạy; cần monitor từ bên ngoài.

### 9.7. Alert cho một metric nghiệp vụ bắt buộc

~~~yaml
- alert: CheckoutHttpRequestMetricMissing
  expr: absent(http_requests_total{job="checkout",service="checkout"})
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Expected HTTP request metric is missing for checkout"
~~~

Chỉ dùng nếu instrumentation contract bảo đảm metric tồn tại khi ứng dụng ít traffic; không alert bất cứ metric event-driven nào chưa từng được khởi tạo rồi cho đó là lỗi scrape.

### 9.8. Validation về cú pháp và đánh giá

Nếu có rules file trong môi trường được phép:

~~~bash
promtool check rules /etc/prometheus/rules/scrape-health.yml
~~~

Cần tham chiếu rules file qua **rule_files** trong prometheus.yml và xác minh **reload**. Test expressions bằng PromQL instant/range tại data đã biết, hoặc dùng **promtool test rules** với rule test YAML theo Prometheus docs. Chỉ check syntax không bảo đảm alert logic đúng với missing targets và dynamic inventory.

### 9.9. Severity theo mức ảnh hưởng

| Sự kiện | Gợi ý mức độ | Cần cân nhắc |
|---|---|---|
| Một scrape fail thoáng qua | Không page | Ngắn hơn tolerance |
| Một target fail 5–10 phút, có HA | Warning | Nguồn khác vẫn giám sát |
| Mọi targets của service mất | Critical nếu không còn telemetry tin cậy | Expected inventory và failure domain |
| Duration >80% timeout lâu dài | Warning/capacity | Chưa là outage |
| Sample growth gần limit | Warning/capacity | Nguy cơ fail sau release |
| Required metric biến mất | Tùy SLO | Có thể mất quan sát nghiệp vụ |
| Prometheus/Alertmanager không còn reachable | Critical, từ monitor độc lập | Self-alert sẽ không chạy |

Không tự động page người trực cho mỗi series_added spike do autoscaling bình thường.

### 9.10. Alert annotations phải có thông tin điều tra

Nên đưa **job**, **instance**, **cluster**, **source Prometheus**, last scrape window, link Targets/runbook và team owner qua labels được kiểm soát. Không nhét toàn bộ Kubernetes dynamic labels vào alert identity, làm notification chập chờn hoặc cardinality alert cao.

### 9.11. Kiểm thử nhánh vắng dữ liệu

Trước rollout, mô phỏng ít nhất:

1. Target exporter chết nhưng vẫn trong static config → up=0.
2. Target remove khỏi discovery → up trở thành stale/absent.
3. Cả job bị loại khỏi config → absent(up{job=...}) có thể được quan sát nếu Prometheus chạy.
4. Prometheus tự chết → chỉ monitor độc lập mới phát hiện.
5. HTTP scrape thành công nhưng metric_relabel drop toàn bộ exporter metrics → up=1, post samples=0.
6. Vượt sample_limit → cả scrape failed; cần xem last error.
7. Extra metrics không bật → alert NearTimeout không có input; cần safeguard deployment test.

Một bộ rules hoạt động đúng mới chỉ đủ **local alert evaluation**; còn phải xác nhận Alertmanager nhận và gửi thông báo tới kênh thực.

## 10. Runbook khi scrape thất bại, chậm hoặc thiếu samples

### 10.1. Ma trận triệu chứng

| Triệu chứng | Khả năng | Kiểm tra đầu tiên |
|---|---|---|
| up=0 và HTTP timeout | Endpoint chậm, network/NetworkPolicy | Targets lastError, duration/timeout |
| up=0 với 401/403 | Auth/TLS/proxy policy | LastError và secret/token config |
| up=0 với 404 | metrics_path hoặc routing sai | Scrape URL và app/exporter HTTP routes |
| up=0, HTTP 200 | Parse invalid, sample/label/body limits | LastError và scrape config |
| up không tồn tại | Target drop/discovery mất, stale, query labels sai | /api/v1/targets?state=any |
| Self up không tồn tại | Prometheus chết hoặc self scrape config thiếu | External monitor/blackbox |
| up=1 nhưng metric HTTP rỗng | Exporter không expose, relabel drop, name change | Direct /metrics và metric_relabel_configs |
| Duration tăng dần | Source CPU/network, response nở | Duration, body size, sample count |
| Samples scraped tăng mạnh | Exporter labels/buckets/metrics tăng | Diff /metrics và release |
| Post relabel giảm mạnh | Mới thêm keep/drop rule | Active loaded config |
| Scrape body metric=-1 | Response vượt body_size_limit | LastError và payload sizing |
| Sample limit gần đầy | Post samples tăng tới quota | scrape_sample_limit ratio |
| scrape_series_added spike | Series churn, rollout, high-cardinality labels | Exporter labels, TSDB head series |
| Grafana thiếu dữ liệu, local có | Datasource/query/remote-write lag | Local query, remote backend |
| Một job biến mất mà không alert up=0 | Không còn target nào tạo up | Absent/expected inventory |
| Targets UP nhưng alert vẫn không gửi | Rule evaluation/Alertmanager/notification lỗi | Rules UI, Alertmanager path |

### 10.2. Bước 1 — xác định scope và mốc thời gian

Ghi:

~~~text
Prometheus server/version:
Job and instance labels:
Expected targets/count:
Scrape interval and timeout:
Target URL/path/scheme:
Time T and failing window:
Up at T and last seen timestamp:
Scrape duration/sample count at T:
Last config reload/deployment:
Alert rule and datasource:
~~~

Một query ở now có thể không tái hiện sự cố 30 phút trước; cần so instant/query_range với cùng evaluation timestamps. Không bỏ qua sự khác biệt giữa UTC và giờ địa phương trên Grafana.

### 10.3. Bước 2 — xem Prometheus Targets UI

Mở **Status → Targets** hoặc **/targets** (UI tùy phiên bản). Đọc:

- Active target health và last scrape status.
- **lastError** (nếu có), last scrape timestamp, lastScrapeDuration.
- **scrapeUrl** thực tế, scheme/port/path.
- Target labels sau relabel và discoveredLabels trước relabel.
- Dropped targets và lý do target relabel khi UI hỗ trợ.

Nếu target **dropped**, không điều tra HTTP lỗi của nó như một active target.

### 10.4. Bước 3 — HTTP API để chẩn đoán có kiểm soát

~~~bash
curl -fsS 'http://prometheus-lab:9090/api/v1/targets?state=any'
~~~

Theo Prometheus HTTP API, response có **activeTargets**, **droppedTargets**, **health**, **lastError**, **lastScrape**, **lastScrapeDuration**, **labels**, **discoveredLabels** và **scrapeUrl**. Tên các field và giá trị có thể thay theo version; kiểm tra JSON response thực.

**Lưu ý:** API list dropped targets có thể bị giới hạn bởi keep_dropped_targets; không xem một danh sách dropped rỗng là bằng chứng không có target từng bị drop.

### 10.5. Bước 4 — kiểm tra nguồn metrics endpoint

Nếu được phép kết nối từ cùng network context:

~~~bash
curl -fsS 'http://checkout-a:9100/metrics'
~~~

Kiểm tra body là Prometheus exposition đúng format, response không quá lớn, các metric families quan trọng có tồn tại và unit/labels đúng. Đừng tải body chứa secrets/nhãn nhạy cảm vào ticket public; lấy mẫu có redaction trong lab.

Một curl chạy trên laptop của kỹ sư **không cùng đường network/TLS/auth** với Prometheus Pod; nếu laptop kết nối được nhưng Prometheus target up=0, kiểm tra NetworkPolicy/service mesh/DNS ở đường Prometheus → exporter.

### 10.6. Bước 5 — kiểm tra config và reload

- scrape_interval/scrape_timeout thực tế có đúng không?
- scheme, metrics_path, params, auth, tls_config?
- target discovery/relabel có viết lại instance/address không?
- sample_limit/body_size_limit/label limits?
- metric_relabel_configs có drop metric cần thiết?
- Reload đã thành công, rules có được load?

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Chỉ dùng lệnh khi có quyền/đúng file cấu hình. Không sửa trực tiếp production chỉ để thử; muốn rollback phải có IaC/change control.

### 10.7. Bước 6 — đọc đúng up trước

~~~promql
up{job="checkout",instance="checkout-a:9100"}
~~~

- **0:** scrape failed; xem Targets lastError.
- **1:** scrape healthy; tiếp tục samples/rules/biz metrics.
- **empty:** xem discovered/dropped status, label changes, staleness và datasource.

Nếu dùng job theo Kubernetes Operator, nhãn instance có thể không phải host:port mong đợi; query bằng job hoặc labelset thực từ Targets.

### 10.8. Bước 7 — so duration, timeout và sample counts

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout"}
~~~

Nếu extra metrics bật:

~~~promql
scrape_timeout_seconds{job="checkout"}
~~~

~~~promql
scrape_sample_limit{job="checkout"}
~~~

~~~promql
scrape_body_size_bytes{job="checkout"}
~~~

So cùng labelsets, cùng time T. Khi up=0, ưu tiên lastError để biết vấn đề HTTP/parse/limit trước khi giải thích sample counts.

### 10.9. Bước 8 — target khỏe nhưng metric nghiệp vụ thiếu

Kiểm tra:

1. Direct /metrics có metric?
2. Metric name đổi sau cập nhật exporter/SDK?
3. Metric là event-driven chưa từng sinh?
4. **metric_relabel_configs** có keep/drop?
5. Recording rules có evaluation failure/missed iterations?
6. Labels PromQL có match, đặc biệt job/instance/namespace/cluster?
7. Native vs classic histogram representation có thay đổi?
8. Local Prometheus query có data nhưng remote backend chưa có?

Một service có 2000 scraped samples chưa chắc có đủ metrics HTTP/SLO.

### 10.10. Bước 9 — khi sample counts tăng bất thường

- Đếm số targets và sample counts theo job/instance.
- Inspect exporter metric families và biến động labels.
- So thay đổi release/deployment với thời điểm spike.
- Xác minh scrape_series_added và TSDB head series.
- Kiểm tra sample_limit, body_size_limit, duration và CPU.
- Giảm cardinality tại source khi có thể, không chỉ metric_relabel.
- Nếu cần, thay đổi quotas có phê duyệt sau capacity sizing.

Đừng drop toàn bộ latency histogram vì nó nhiều buckets nếu alerts/SLO phụ thuộc nó; thay vào đó thiết kế bucket layout và labels có ngân sách.

### 10.11. Bước 10 — kiểm chứng sau sửa

Một sửa được coi là giải quyết đúng khi:

~~~text
Expected target exists in active discovery
up=1 for sustained observation window
scrape_duration has stable headroom
samples scraped/post relabel match expected ranges
required business metrics can be queried
no unexpected duplicate targets or series churn
remote backend ingestion, if needed, catches up
alerts/dashboards match and rollback is documented
~~~

Không tuyên bố hết lỗi chỉ vì up chuyển 0→1 trong một scrape khi sample_limit và expected metrics chưa được kiểm tra.

### 10.12. Mẫu báo cáo sự cố

~~~text
INCIDENT:
  Job/target:
  First bad timestamp:
  Observed / expected target count:
  up before/after:
  Last scrape error:
  Scrape duration and timeout:
  Samples scraped / post relabel:
  Body bytes and sample limit:
  New-series churn:
  Discovery/relabel changes:
  Exporter/HTTP path checks:
  TSDB/query/remote-write implications:
  Root cause:
  Fix and validation:
  Rollback, owner and follow-up:
~~~

Phân biệt kết luận **scrape failure**, **discovery gap**, **missing business metric**, **ingestion gap** và **notification failure**; đây là các failure modes khác nhau.

## 11. Sizing: số mẫu mỗi scrape và ảnh hưởng chi phí

### 11.1. Ước lượng samples mỗi ngày

Giả sử 100 targets, mỗi target còn **2000 samples sau metric relabeling** và scrape interval 15 giây:

~~~text
Scrapes/target/day = 86.400 / 15 = 5760
Samples/target/day ≈ 2000 × 5760 = 11.520.000
Samples/job/day ≈ 100 × 11.520.000 = 1.152.000.000
Samples/s ≈ 100 × 2000 / 15 ≈ 13.333
~~~

Đây là **ước lượng khi mọi scrape thành công và cadence ổn định**, không phải số bytes trên disk và không bao gồm sample churn, native histogram sizes hay dữ liệu tự sinh scrape metrics.

### 11.2. Nếu post relabel giảm 40%

Từ 2000 còn 1200 samples/scrape:

~~~text
100 targets × 1200 × 5760 = 691.200.000 samples/ngày
Chênh lệch ≈ 460.800.000 samples/ngày
~~~

Sự giảm này có thể tiết kiệm ingestion/TSDB/remote write, nhưng **không giảm HTTP payload của exporter** nếu chỉ drop sau scrape. Cần cân đối với business metrics bị loại, nhất là SLO buckets/counters cần giữ.

### 11.3. Không đồng nhất samples/day và active series

Một time series có thể tạo hàng nghìn samples trong một ngày; nhiều samples được gắn cùng nhãn không làm active series count tăng. Ngược lại, nếu mỗi scrape có nhãn request_id khác nhau, series count có thể tăng dù samples/scrape không đổi.

**scrape_samples_post_metric_relabeling** phản ánh samples của một scrape; **scrape_series_added** và **prometheus_tsdb_head_series** là tín hiệu khác về cardinality.

### 11.4. Scrape interval ảnh hưởng độ phân giải

Nếu đổi từ 15s lên 60s với cùng target sample count, số samples/day lý tưởng giảm 4 lần. Nhưng nguy cơ:

- Mất ngữ cảnh spikes ngắn.
- Counter rate() có ít điểm trong range window, nhất là khi missed scrapes.
- SLO/alert delay tăng.
- Staleness và detection time đổi.
- Thời gian query và Grafana step cần điều chỉnh.

Không tăng scrape_interval chỉ để giảm disk khi ứng dụng cần phát hiện sự cố 20 giây.

### 11.5. Overlap jobs và double-count

Khi một exporter được scrape bởi cả job static và job Kubernetes SD, có thể tạo hai series sets với labels khác nhau cho cùng nguồn:

~~~text
job=checkout-static, instance=10.0.1.10:9100
job=checkout-k8s,    instance=10.0.1.10:9100
~~~

Nếu query sum không phân biệt jobs, throughput có thể gấp đôi. Sample counts cũng tăng nhưng không hẳn số quan sát thật tăng. Xem /api/v1/targets và dedup plan trước khi tính budget.

### 11.6. Không đo user request rate bằng scrape count

Exporter có 100 time series cho một Counter và xử lý 1000 requests/s vẫn chỉ expose khoảng 100 metric samples tại một scrape, nếu labels không đổi. Muốn request rate dùng:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

chứ không dùng scrape_samples_scraped/interval làm user requests/s.

### 11.7. Khi cần giám sát chính Prometheus capacity

Kết hợp các tín hiệu:

- Scrape sample counts per target/job.
- Scrape duration/timeout headroom.
- scrape_series_added theo target.
- TSDB head series/chunks/WAL/disk.
- Prometheus process CPU/RAM.
- Query durations/missed rule evaluations.
- Remote write lag/drop/retry.
- Expected inventory và business metric completeness.

Đánh giá theo failure domain và chủ sở hữu; không tăng quotas chung khi chỉ một exporter thay label schema gây nở series.

## 12. Lab thực hành: đo chất lượng scrape theo từng target

### 12.1. Điều kiện và phạm vi

Lab có thể làm **hoàn toàn bằng tính tay** với dữ liệu giả định; nếu dùng Prometheus thật, chỉ truy cập instance/test targets được phép và không thay đổi production. Những lệnh curl hoặc promtool là ví dụ kiểm tra cho môi trường có quyền, không tự chạy trên dịch vụ đang hoạt động.

Giả sử:

~~~text
Prometheus: prom-lab
Job checkout: 3 targets static, scrape_interval=30s, timeout=10s
sample_limit=5000
extra_scrape_metrics=true
Expected instances:
  checkout-a:9100
  checkout-b:9100
  checkout-c:9100
~~~

### 12.2. Bảng dữ liệu giả định tại T0

| Instance | up | Duration | Scraped | Post relabel | Series added | Timeout |
|---|---:|---:|---:|---:|---:|---:|
| checkout-a | 1 | 0.40s | 1200 | 1100 | 2 | 10s |
| checkout-b | 1 | 8.50s | 3000 | 2800 | 15 | 10s |
| checkout-c | 0 | 10.00s | 0 | 0 | 0 | 10s |

Cảnh báo: với scrape failed, các số scraped/post/series_added cụ thể còn tùy thời điểm và đường lỗi; bảng này là **một snapshot minh họa**, không phải quy luật bắt buộc.

### 12.3. Bài A — tổng số targets observed

~~~promql
count(up{job="checkout"})
~~~

**Đáp án:** 3, vì cả ba có up series lúc T0, bao gồm instance failed.

### 12.4. Bài B — số targets successful

~~~promql
sum(up{job="checkout"})
~~~

**Đáp án:** 2. Chỉ checkout-a và checkout-b có up=1.

### 12.5. Bài C — success ratio tại T0

~~~text
Successful = 2
Observed = 3
Success ratio = 2/3 ≈ 66.67%
~~~

**Đáp án:** 66.67% trên observed targets, không phải customer SLA.

### 12.6. Bài D — failed target selector

~~~promql
up{job="checkout"} == 0
~~~

**Đáp án:** Chỉ checkout-c xuất hiện trong instant vector kết quả.

### 12.7. Bài E — headroom timeout

~~~text
checkout-a: 0.40/10 = 4%
checkout-b: 8.50/10 = 85%
checkout-c: duration≈10/10 =100% nhưng scrape failed
~~~

**Đáp án:** checkout-b nên được điều tra vì gần timeout dù up=1. checkout-c cần đọc lastError; không tự khẳng định timeout chỉ từ bảng.

### 12.8. Bài F — số mẫu lọc ở checkout-a

~~~text
scraped=1200
post=1100
filtered difference = 100
filtered percentage = 100/1200 × 100 ≈ 8.33%
~~~

**Đáp án:** Khoảng 8.33% samples bị loại trong mô hình so counts cùng scrape. Chưa biết đó là lỗi hay filter chủ đích.

### 12.9. Bài G — số mẫu lọc ở checkout-b

~~~text
scraped=3000
post=2800
filtered=200
filtered percentage ≈ 6.67%
~~~

**Đáp án:** Mức lọc thấp hơn checkout-a theo phần trăm, nhưng không nói checkout-b phục vụ ít requests hơn.

### 12.10. Bài H — sample limit headroom

~~~text
sample_limit = 5000
checkout-a post 1100/5000 = 22%
checkout-b post 2800/5000 = 56%
~~~

**Đáp án:** Hai targets đang pass sample_limit tại snapshot T0. checkout-c failed nên không dùng post=0 để kết luận có nhiều headroom hữu ích.

### 12.11. Bài I — tăng samples sau rollout

Giả sử T1 checkout-b expose 7000 samples và sau metric relabel còn 6000, trong khi sample_limit=5000.

**Đáp án:** **Toàn bộ scrape có thể bị coi là failed** vì post samples vượt limit, với up=0. Không hứa Prometheus vẫn lưu 5000 samples.

### 12.12. Bài J — up=1 nhưng metric nghiệp vụ không có

Một relabel rule chỉ giữ go_.* và process_.*; exporter có http_requests_total nhưng đã bị drop.

**Đáp án:** up vẫn có thể là 1 vì metric relabel không áp lên automatically generated up. Kiểm tra scrape_samples_scraped, post relabel, raw /metrics và filter rules.

### 12.13. Bài K — một target biến mất khỏi discovery

Ở T2, checkout-c bị remove khỏi static config, không còn up samples sau staleness; checkout-a và checkout-b vẫn up=1.

~~~promql
up{job="checkout"} == 0
~~~

**Đáp án:** Có thể trả **rỗng**, dù expected target count là 3 nhưng observed chỉ còn 2. Phải có alert expected count/absence độc lập.

### 12.14. Bài L — cả job biến mất

Ở T3, không còn bất kỳ series up{job="checkout"} nào.

~~~promql
absent(up{job="checkout"})
~~~

**Đáp án:** Một phần tử giá trị 1 khi query không match series. Không suy nó sẽ chạy được nếu **Prometheus server chết hoàn toàn**.

### 12.15. Bài M — thiếu dữ liệu 10 phút

~~~promql
absent_over_time(up{job="checkout"}[10m])
~~~

**Đáp án:** Trả 1 khi **không có bất kỳ up sample nào cho job trong 10 phút**. Nếu có up=0 liên tục, biểu thức này rỗng vì samples vẫn tồn tại.

### 12.16. Bài N — phân biệt gauge và Counter

~~~text
scrape_samples_scraped: 1000, 1200, 900
~~~

**Đáp án:** Đây là gauge thay đổi theo từng scrape, không dùng rate() để tính samples/s. Ước lượng ingestion theo interval cần ghi rõ giả định và phân biệt scrape sample count với TSDB ingest counter.

### 12.17. Bài O — tính daily samples

~~~text
100 targets
2000 post samples/scrape
interval 15s
scrapes/day=5760
daily samples=100×2000×5760
~~~

**Đáp án:** **1,152,000,000 samples/day** trong mô hình lý tưởng. Không đổi con số này thành bytes disk hoặc active series count nếu chưa đo compression và labels.

### 12.18. Bài P — response body limit

Extra scrape metric:

~~~text
scrape_body_size_bytes = -1
~~~

**Đáp án:** Theo tài liệu, đây là sentinel khi response vượt body_size_limit. Kiểm tra Targets lastError; không gọi kích thước response là âm một byte.

### 12.19. Bài Q — không bật extra metrics

Job checkout có scrape_duration_seconds nhưng scrape_timeout_seconds query rỗng.

**Đáp án:** Kiểm tra extra_scrape_metrics option/Prometheus version/job override, không suy exporter thiếu metric vì các metric này do scraper tự sinh.

### 12.20. Bài R — scrape self-monitoring khi server down

Prometheus A chỉ tự scrape /metrics và gửi alerts từ chính A. A chết toàn bộ.

**Đáp án:** A không tự ghi up=0 hoặc chạy alert sau khi chết. Cần B/blackbox độc lập và kiểm tra đường thông báo.

### 12.21. Bài S — series_added tăng

~~~text
scrape_series_added:
  trước rollout: 0-2 mỗi scrape
  sau rollout: 200-500 mỗi scrape
~~~

**Đáp án:** Điều tra label churn: Pod UID, raw path, request ID, dynamic labels hoặc lần đầu thấy nhiều series hợp lệ sau rollout. Không dùng rate() trên series_added và không gọi 500 là tổng head series.

### 12.22. Bài T — sample counts không thay đổi nhưng app lỗi

Một exporter vẫn up=1, scrape_duration=0.2s, post samples=1200 trong khi HTTP 5xx ratio tăng 30%.

**Đáp án:** Scrape health có thể vẫn tốt dù ứng dụng suy giảm nghiêm trọng. Phải theo dõi error rate, user latency và SLO riêng.

### 12.23. Lab thực hành với Targets API

Khi có quyền truy cập Prometheus lab:

~~~bash
curl -fsS \
  'http://prometheus-lab:9090/api/v1/targets?state=any'
~~~

Quan sát **activeTargets** so với **droppedTargets**, **labels**, **scrapeUrl**, **lastScrape**, **health** và **lastError**. Không suy một instance mất chỉ từ query up; đối chiếu inventory trước.

### 12.24. Mẫu biên bản lab

~~~text
Prometheus / version:
Job/instance:
Expected targets:
Observed active/dropped:
Scrape interval/timeout:
up at time T:
scrape duration and timeout ratio:
Samples scraped/post relabel/series added:
sample_limit/body_size_limit:
Required metrics presence:
Last scrape error:
Diagnosis:
Change decision:
Validation/rollback:
~~~

Một bài lab đạt khi học viên phân biệt được **failed scrape**, **missing target**, **scrape healthy nhưng thiếu business metric** và **Prometheus không tự báo được khi chính nó đã dừng**.

## 13. Câu hỏi ôn tập và đáp án

### 13.1. Câu 1 — up đo điều gì?

**Hỏi:** up=1 có chứng minh dịch vụ đang đạt SLO về latency không?

**Đáp án:** Không. Nó chỉ cho biết scrape thành công. Cần RED/SLO/application metrics để đo latency, errors và traffic thực.

### 13.2. Câu 2 — up=0 và HTTP 200

**Hỏi:** Target HTTP trả 200 nhưng up=0 có thể xảy ra?

**Đáp án:** Có. Response parse invalid, exceed sample/label/body limits hoặc ingestion validation có thể khiến scrape bị coi là failed.

### 13.3. Câu 3 — target biến mất

**Hỏi:** Nếu Kubernetes Pod biến mất khỏi service discovery, Prometheus có tự ghi up=0 mãi mãi cho Pod đó?

**Đáp án:** Không. Khi target bị remove, series up có thể stale/absent; up==0 không bao phủ trường hợp này. Cần expected inventory/absence detection.

### 13.4. Câu 4 — Prometheus tự dừng

**Hỏi:** Một Prometheus chỉ tự scrape bản thân có thể tự gửi alert khi chính nó chết hoàn toàn không?

**Đáp án:** Không. Rule evaluation và write dừng cùng process; cần một checker/Prometheus khác hoặc blackbox theo dõi độc lập.

### 13.5. Câu 5 — số mẫu

**Hỏi:** scrape_samples_scraped=1200 nghĩa là application đã xử lý 1200 requests/s?

**Đáp án:** Không. Đây là số samples exporter expose trong lần scrape, không phải user request rate.

### 13.6. Câu 6 — post relabel

**Hỏi:** Before=1200, post=300. Có bao nhiêu samples khác biệt tại lần scrape đó?

**Đáp án:** 900 samples. Mức lọc theo tỷ lệ là 75%, nếu hai giá trị cùng target và cùng lần scrape.

### 13.7. Câu 7 — metric_relabel và up

**Hỏi:** Nếu metric_relabel_configs drop toàn bộ exporter metrics, up có bắt buộc biến mất không?

**Đáp án:** Không. Prometheus không áp metric relabeling lên automatically generated series như up, nên scrape HTTP khỏe vẫn có up=1.

### 13.8. Câu 8 — duration

**Hỏi:** scrape_duration_seconds=0.25 có nghĩa 0.25 milliseconds?

**Đáp án:** Không. Đơn vị seconds, tức 250 milliseconds. Nó cũng không phải HTTP request latency trong ứng dụng.

### 13.9. Câu 9 — gần timeout

**Hỏi:** Duration=9s với timeout=10s, headroom còn bao nhiêu phần trăm?

**Đáp án:** Scrape đang sử dụng 90% timeout, còn khoảng 10% thời gian headroom; cần cảnh báo capacity theo baseline khi kéo dài.

### 13.10. Câu 10 — extra scrape metrics

**Hỏi:** Vì sao scrape_timeout_seconds có thể không tồn tại dù up và duration có mặt?

**Đáp án:** Nhóm extra_scrape_metrics có default false trên config hiện hành; kiểm tra phiên bản và global/job option.

### 13.11. Câu 11 — sample limit bằng 0

**Hỏi:** scrape_sample_limit=0 nghĩa là target không được expose samples nào?

**Đáp án:** Không. Trong Prometheus, limit=0 nghĩa là không cấu hình giới hạn. Tránh chia cho 0 khi tính utilization.

### 13.12. Câu 12 — vượt sample limit

**Hỏi:** Exporter expose 6000, post metric relabel 5500, sample_limit=5000. Prometheus tự nhận 5000 và bỏ 500 còn lại?

**Đáp án:** Không. Theo config, toàn bộ scrape bị coi là failed vì vượt giới hạn sau metric relabel.

### 13.13. Câu 13 — body size âm

**Hỏi:** scrape_body_size_bytes=-1 tương ứng payload -1 bytes?

**Đáp án:** Không. Đây là sentinel báo body_size_limit bị vượt theo tài liệu; kiểm tra lastError.

### 13.14. Câu 14 — series_added

**Hỏi:** scrape_series_added=15 nghĩa Prometheus TSDB chỉ có 15 active series?

**Đáp án:** Không. Nó là số series mới xấp xỉ trong một lần scrape của target. Cần prometheus_tsdb_head_series để xem head-series count.

### 13.15. Câu 15 — rate trên scrape_samples_scraped

**Hỏi:** Có đúng dùng rate(scrape_samples_scraped[5m]) để tính ingestion samples/s không?

**Đáp án:** Không. scrape_samples_scraped là gauge thay đổi theo scrape, không phải Counter tăng tích lũy.

### 13.16. Câu 16 — sum(up)

**Hỏi:** Có 5 up series, trong đó 3 bằng 1, 2 bằng 0. sum(up) trả bao nhiêu?

**Đáp án:** 3. count(up) trả 5. Scrape success ratio trên observed population là 60%.

### 13.17. Câu 17 — thiếu một trong ba target

**Hỏi:** Job kỳ vọng 3 targets, nhưng chỉ còn 2 và cả hai up=1. Success ratio theo sum(up)/count(up) bằng bao nhiêu?

**Đáp án:** 100% trên **observed targets**, không phải coverage 100%; expected inventory cho thấy chỉ còn 2/3.

### 13.18. Câu 18 — absent theo toàn job

**Hỏi:** absent(up{job="checkout"}) có active khi một target checkout mất nhưng còn target khác không?

**Đáp án:** Không. Hàm chỉ trả 1 nếu **không có bất kỳ up series nào** khớp job. Cần target-specific absence hoặc expected count alert.

### 13.19. Câu 19 — absent_over_time

**Hỏi:** up của một target liên tục bằng 0 trong 10 phút, absent_over_time(up[10m]) có báo không?

**Đáp án:** Không nếu vẫn có samples. absent_over_time phát hiện **không có samples**, khác với failed-scrape up=0.

### 13.20. Câu 20 — relabel khác nhau

**Hỏi:** Target relabel drop và metric relabel drop ảnh hưởng đến HTTP scrape thế nào?

**Đáp án:** Target relabel drop loại target trước scrape. Metric relabel drop chỉ loại samples sau khi HTTP scrape; vẫn có up và duration.

### 13.21. Câu 21 — ngưỡng duration

**Hỏi:** Có nên đặt cố định scrape_duration_seconds>8 cho mọi target với timeout khác nhau không?

**Đáp án:** Không. Nên so duration/scrape_timeout_seconds cho mỗi target khi có extra scrape metrics; nếu không, ngưỡng tuyệt đối phải theo job.

### 13.22. Câu 22 — native histogram ảnh hưởng sample count

**Hỏi:** Chuyển classic histogram sang native có thể làm scrape_samples_scraped giảm mà không giảm observations nghiệp vụ không?

**Đáp án:** Có. Native histogram biểu diễn buckets trong sample thay vì nhiều float bucket series. Phải so histogram Count/Sum và bytes, không chỉ sample count.

### 13.23. Câu 23 — Target lastError

**Hỏi:** up=0 với scrape_duration=10s có chắc là timeout không?

**Đáp án:** Không. Đọc lastError từ Targets API/UI, vì parsing, limits, auth, network và timeout có thể gây failure.

### 13.24. Câu 24 — target_limit

**Hỏi:** target_limit=100 trong job với 1000 discovered active candidates có tự chọn 100 targets để scrape không?

**Đáp án:** Không. Prometheus có thể đánh dấu targets failed mà không scrape khi vượt giới hạn; điều chỉnh discovery/relabel target scope và capacity trước.

### 13.25. Câu 25 — Grafana query empty

**Hỏi:** Dashboard query không có dữ liệu nhưng Prometheus Targets có up=1. Chắc chắn exporter không expose metric?

**Đáp án:** Chưa chắc. Có thể PromQL label mismatch, data source khác tenant, metric name đổi, metric relabel drop, metric event-driven hoặc query time/staleness.

### 13.26. Câu 26 — post samples không là durability

**Hỏi:** scrape_samples_post_metric_relabeling=1000 có bảo đảm remote backend lưu đủ 1000 samples không?

**Đáp án:** Không. Remote write queue/receiver/retention là những chặng khác; phải monitor lag/reject và query backend.

### 13.27. Câu 27 — self scrape không là HA

**Hỏi:** Prometheus scrape localhost:9090 và up=1. Có thể bỏ external monitoring không?

**Đáp án:** Không. Nếu process dừng, không còn self writes/alerts. Monitor độc lập và alert delivery test vẫn cần.

### 13.28. Câu 28 — sizing ingest lý tưởng

**Hỏi:** 100 targets × 2000 post samples × 5760 scrapes/ngày bằng bao nhiêu?

**Đáp án:** 1,152,000,000 samples/day. Đây chưa phải bytes disk hay số active time series.

### 13.29. Câu 29 — số mẫu không đổi, app lỗi

**Hỏi:** up=1 và post samples=1000 giữ ổn định, còn 5xx tăng 20%. Có cần alert ứng dụng không?

**Đáp án:** Có. Scrape health không thay user-visible availability; dùng error-rate/SLO alerts riêng.

### 13.30. Câu 30 — đánh giá hoàn thành

**Hỏi:** Khi nào nói hệ thống giám sát scrape đủ đáng tin?

**Đáp án:** Khi kiểm tra được expected inventory, up success/absence, duration headroom, sample counts và limits, business metrics completeness, independent monitor cho chính Prometheus, và đường alert notification hoạt động.

### 13.31. Tiêu chí đạt

Người học phải chứng minh được bằng dữ liệu: **target hiện diện hay đã biến mất**, **scrape success/failure**, **duration so timeout**, **sample counts trước/sau relabel**, **giới hạn nào bị vượt**, và **có một monitor độc lập khi Prometheus không còn tự chạy**. Không lấy một dashboard up màu xanh làm điều kiện duy nhất để nghiệm thu.

## 14. Checklist nghiệm thu, ma trận quyết định và nguồn tham khảo

### 14.1. Checklist: phạm vi targets và success

- [ ] Đã biết tất cả Prometheus servers/shards/replicas nào đang thực hiện scrape?
- [ ] Mỗi job có owner, danh sách targets kỳ vọng và một nguồn inventory tin cậy?
- [ ] Biết cách đọc active/dropped targets trong Targets UI hoặc /api/v1/targets?
- [ ] Đã phân biệt target mất khỏi discovery với target còn được scrape nhưng up=0?
- [ ] Nếu target là Pod có địa chỉ thay đổi, expected target check không phụ thuộc Pod IP tĩnh?
- [ ] Đã kiểm tra labels job, instance, cluster, replica và tenant đúng source?
- [ ] Đã có query up==0 theo target và một metric absence/expected count riêng?
- [ ] Có dashboard ghi rõ hiện tại là observed target health, không gọi đó là customer SLA?
- [ ] Có monitor độc lập cho chính Prometheus và kiểm thử đường gửi alert khi Prometheus chết?
- [ ] Có kế hoạch dự phòng cho Alertmanager, external storage hoặc query frontend nếu chúng critical?

### 14.2. Checklist: duration, limits và chi phí

- [ ] Scrape interval, timeout và actual duration được ghi rõ theo job?
- [ ] Đã bật extra_scrape_metrics nếu cần theo dõi timeout, sample limit và body bytes?
- [ ] Không dùng deprecated feature flag như một assumption cho mọi version?
- [ ] Có alert/đồ thị duration/timeout headroom và ngưỡng theo baseline?
- [ ] Đã kiểm tra response size, CPU/memory exporter, network và TLS khi duration tăng?
- [ ] Có phân biệt sample_limit=0 (unlimited) với sample count=0?
- [ ] Có guard tránh chia cho 0 khi tính sample limit utilization?
- [ ] Khi sample_limit bị vượt, đã hiểu toàn scrape bị coi failed?
- [ ] Body size sentinel -1 được xử lý như lỗi, không vẽ như kích thước âm thực?
- [ ] Có kiểm tra target_limit, label_limit và các hạn mức khác khi up=0 dù HTTP trả 200?
- [ ] Không chỉ tăng timeout/limits để che nguồn high-cardinality hay response quá lớn?

### 14.3. Checklist: số mẫu và data completeness

- [ ] Có xem cả scrape_samples_scraped và scrape_samples_post_metric_relabeling?
- [ ] Các phép so counts đều dùng cùng labels, scrape timestamp và query datasource?
- [ ] Đã hiểu scrape samples là gauge theo từng lần, không dùng rate() để gọi sample throughput?
- [ ] Đã kiểm tra metric_relabel_configs không vô tình loại metric nghiệp vụ cần thiết?
- [ ] Có phát hiện up=1 nhưng required metrics missing?
- [ ] Đã hiểu scrape_series_added là ước lượng series mới một scrape, không phải total TSDB series?
- [ ] Có đối chiếu series churn với TSDB head series/process memory?
- [ ] Với histogram native/classic migration, đã đánh giá lại sample count baselines?
- [ ] Có so sample counts với expected exporter behavior sau rollout?
- [ ] Không đồng nhất post metric relabeling samples với remote backend durable ingestion?
- [ ] Có kiểm tra scrape overlap jobs và double-count khi tổng hợp metrics?

### 14.4. Checklist: cảnh báo và vận hành

- [ ] Có alert TargetScrapeFailed theo up==0 với for duration hợp lý?
- [ ] Có alert missing job/target count dựa trên expected inventory?
- [ ] Không suy absent_over_time(up) bằng tình huống up=0 liên tục?
- [ ] Có alert duration near timeout nếu extra metrics tồn tại?
- [ ] Có warning về sample_limit nearing capacity và body_size_limit exceeded?
- [ ] Có xác minh alert rules được load, evaluation success và Alertmanager delivery?
- [ ] Có inhibition/grouping để tránh nhiều alerts trùng khi cả job biến mất?
- [ ] Alert annotations chứa job/instance/cluster, runbook và owner?
- [ ] Có test nhánh exporter down, target removed, filter drops, sample-limit exceeded và Prometheus down?
- [ ] Sau sửa, đã kiểm tra liên tục nhiều scrape intervals, không chỉ một up=1?

### 14.5. Bảng chọn nhanh

| Triệu chứng/câu hỏi | Tín hiệu phù hợp | Điều không được kết luận |
|---|---|---|
| Exporter scrape thất bại? | up==0, Targets lastError | Ứng dụng chắc đang down |
| Có target nào biến mất? | Expected inventory vs up, absence | up==0 sẽ luôn báo |
| Scrape mất bao lâu? | scrape_duration_seconds | End-user HTTP latency |
| Scrape gần timeout? | duration/timeout, extra metric | Chắc sẽ fail lần sau |
| Exporter trả bao nhiêu mẫu? | scrape_samples_scraped | Request rate hoặc TSDB bytes |
| Sau relabel còn bao nhiêu? | scrape_samples_post_metric_relabeling | All samples durably stored |
| Có bao nhiêu mẫu bị filter? | scraped-post, phần trăm | Filter là lỗi |
| Có tăng series churn? | scrape_series_added, TSDB metrics | Series_added là Counter |
| Mức dùng sample limit? | post/(sample_limit>0) | sample_limit=0 nghĩa không nhận sample |
| Response vượt body limit? | scrape_body_size_bytes==-1, lastError | Payload có -1 bytes |
| Toàn job không có up? | absent(up{job=...}) | Có thể bắt một instance missing giữa nhiều instance |
| Target có up nhưng business metric mất? | absent(metric), raw /metrics, metric relabel | Prometheus chết |
| Prometheus không còn chạy? | External checker / independent Prometheus | Self alert engine vẫn chạy |
| Local data đủ nhưng remote backend thiếu? | Remote write queue/receiver health | up=1 là chứng cứ end-to-end |
| Bài toán cardinality? | sample counts, series_added, TSDB head, labels | Samples/scrape = active series |

### 14.6. Template báo cáo nghiệm thu

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Theo dõi thành công scrape, thời lượng và số mẫu thu thập

Prometheus:
  Server/version:
  Instance/shard/replica:
  Scrape job:
  Source of expected inventory:

Target:
  Expected target count:
  Active/dropped observed:
  Labels job/instance/cluster:
  Scrape URL/path/protocol:
  Last scrape and lastError:

Health:
  up at T:
  Success ratio observed:
  Missing targets check:
  Independent monitor status:

Duration/limits:
  scrape_interval:
  scrape_timeout:
  scrape_duration_seconds:
  extra_scrape_metrics enabled:
  sample_limit/body_size_limit:
  timeout/limit utilization:

Samples:
  scrape_samples_scraped:
  scrape_samples_post_metric_relabeling:
  scrape_series_added:
  Required business metric check:
  TSDB head/cardinality check:

Delivery:
  Alert rules and for:
  Alertmanager notification test:
  Remote write/backend check if relevant:
  Change/release and rollback:
  PASS / CONDITIONAL / FAIL:
~~~

**Chỉ đánh dấu PASS khi có bằng chứng về target coverage, scrape health, headroom và sample completeness ở đúng phạm vi.** Nếu chỉ biết up=1 mà không có expected target inventory hoặc không kiểm tra business metrics, ghi **CONDITIONAL**.

### 14.7. Tài liệu Prometheus chính thức

1. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): định nghĩa up, scrape_duration_seconds, scrape_samples_scraped, scrape_samples_post_metric_relabeling và scrape_series_added.
2. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape interval, timeout, sample_limit, body_size_limit, label limits, target_limit và extra_scrape_metrics.
3. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): extra-scrape-metrics CLI flag deprecated và cấu hình mới.
4. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): /api/v1/targets, activeTargets/droppedTargets, lastScrape, health, lastError.
5. [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): /targets UI, static scrape configs, metric explorer.
6. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range queries, staleness, lookback và time selection.
7. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): absent, absent_over_time, avg_over_time, max_over_time, quantile_over_time và rate.
8. [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): vector matching, aggregation, comparison filter, and/or.
9. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): for, keep_firing_for và alert labels/annotations.
10. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, evaluation, missed iterations.
11. [Prometheus — Alerting practices](https://prometheus.io/docs/practices/alerting/): metamonitoring, blackbox và external monitoring.
12. [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric design, labels và dữ liệu nghiệp vụ từ exporters.
13. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms và số series/observation semantics.
14. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): khi scrape local thành công nhưng remote backend chậm hoặc mất data.
15. [Prometheus — Command-line promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check config, check rules và test rules.

### 14.8. Tài liệu Grafana và Kubernetes liên quan

16. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): chọn datasource Prometheus cho scrape-health panels.
17. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): instant/range queries và cách inspection PromQL.
18. [Grafana — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): xem query result, timestamps và frames.
19. [Kubernetes — Monitoring components](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/): phân biệt metrics pipeline/thu thập; kiểm tra tài liệu đúng phiên bản K8s.
20. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): target selection, ServiceMonitor và scraped target debugging khi dùng Operator.

**Lưu ý phiên bản:** Nguồn Prometheus hiện hành có extra_scrape_metrics trong global/scrape-config và cảnh báo deprecated đối với feature flag cũ. Cấu hình và self-metric availability có thể khác ở bản Prometheus đang triển khai. Những hostname, số mẫu, thresholds và file paths trong bài đều là **mô phỏng/lab**; trước khi dùng production phải test trên đúng phiên bản và đúng workload.

**Kết luận:** Một hệ thống metrics đáng tin phải giám sát **chính khả năng thu thập**. **up** cho biết scrape gần nhất thành công hay thất bại; **scrape_duration_seconds** và **scrape_timeout_seconds** cho headroom; **scrape_samples_scraped** và **scrape_samples_post_metric_relabeling** cho biết dữ liệu đã được expose và còn lại sau filter; **scrape_series_added** gợi ý churn. Nhưng **up=1 không đảm bảo business metrics đầy đủ**, **up=0 không phát hiện target đã biến mất**, và **Prometheus không thể tự cảnh báo khi chính nó ngừng chạy**. Kết hợp các metric này với expected inventory, limits, Targets API, monitor độc lập và runbook mới tạo được bằng chứng scrape-health end-to-end.
