# Kiến thức đầu vào và trình tự học từ thu thập đến vận hành Prometheus

## 1. Mục tiêu và bức tranh tổng thể

Prometheus là hệ thống giám sát và lưu trữ **dữ liệu metrics dạng chuỗi thời gian** (*time series*). Một chuỗi thời gian được xác định bởi tên metric và tập nhãn (*labels*) của nó; mỗi mẫu dữ liệu có giá trị và thời điểm lấy mẫu. Prometheus thường **chủ động kéo** dữ liệu qua HTTP từ endpoint metrics (*scrape*), lưu các mẫu vào cơ sở dữ liệu chuỗi thời gian cục bộ (*TSDB*), cho phép truy vấn bằng **PromQL**, đồng thời đánh giá các **recording rules** và **alerting rules**. Grafana có thể truy vấn Prometheus để tạo dashboard; Alertmanager nhận cảnh báo để nhóm, định tuyến và gửi thông báo.

Bài này thuộc chương **Tổng quan** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Mục tiêu không chỉ là chạy được một Prometheus, mà là biết **phải học và kiểm chứng những gì theo thứ tự nào** để vận hành hệ thống metrics hữu ích, tin cậy và kiểm soát được chi phí. Sau bài học, người học có thể:

1. Giải thích luồng dữ liệu từ ứng dụng/exporter tới TSDB, truy vấn, dashboard và cảnh báo.
2. Nhận diện kiến thức nền cần có trước khi cấu hình scrape, discovery, relabeling và PromQL.
3. Triển khai một lab nhỏ, xác minh targets, tính đúng đắn của nhãn và vòng đời cảnh báo.
4. Lập lộ trình tiếp theo cho việc thiết kế metric, recording/alerting rules, lưu trữ, Grafana, cardinality và xử lý sự cố.

Luồng xử lý cần ghi nhớ:

```mermaid
flowchart LR
    A["Ứng dụng / exporter<br/>HTTP /metrics"] --> B["Service discovery<br/>Tìm targets"]
    B --> C["Target relabeling<br/>Chọn target, chuẩn hóa nhãn"]
    C --> D["Scrape qua HTTP<br/>Kiểm tra trạng thái up"]
    D --> E["Metric relabeling<br/>Lọc mẫu trước khi nạp"]
    E --> F["Prometheus TSDB<br/>WAL, block, retention"]
    F --> G["PromQL và recording rules"]
    G --> H["Grafana / API"]
    G --> I["Alerting rules"]
    I --> J["Alertmanager"]
```

Prometheus không tự tạo ra số liệu nghiệp vụ của ứng dụng. Bạn phải **instrument** ứng dụng bằng thư viện phù hợp, hoặc sử dụng **exporter** để biến số liệu của hệ thống khác thành định dạng Prometheus. Những khối này có trách nhiệm khác nhau: scrape là quá trình thu thập; PromQL trả lời câu hỏi về dữ liệu đã thu thập; alerting chuyển tín hiệu thành điều kiện cần hành động.

## 2. Kiến thức đầu vào phải nắm

### 2.1. Hệ thống, mạng và vận hành ứng dụng

| Nền tảng | Cần hiểu tới mức nào? | Vì sao cần cho Prometheus? |
| --- | --- | --- |
| Linux và tiến trình | Biết CPU, RAM, file descriptor, disk, process, service và đọc log | Xác định exporter hỏng, Prometheus quá tải hay ổ đĩa đầy |
| HTTP và mạng | Biết URL, DNS, IP, cổng, status code, timeout, TLS và firewall | Kiểm tra Prometheus có truy cập được `/metrics` hay không |
| Container/Kubernetes | Biết container, network namespace, service DNS và cách kiểm tra Pod/Service khi dùng Kubernetes | Địa chỉ `localhost` trong container không chỉ sang container khác; targets có thể thay đổi |
| YAML và cấu hình | Đọc được cấu trúc lồng nhau, danh sách, chuỗi, indentation | Viết và kiểm tra `prometheus.yml`, rules, cấu hình discovery |
| Giám sát và SRE | Phân biệt metrics, logs, traces; hiểu SLI/SLO, lỗi, độ trễ và khả dụng | Chọn tín hiệu và điều kiện cảnh báo phản ánh trải nghiệm thực |
| Thời gian và thống kê | Hiểu timestamp, khoảng lấy mẫu, tỷ lệ/giây, trung bình, phân vị | Tránh tính sai `rate`, `increase`, p95 hoặc đọc nhầm dữ liệu thưa |

Ví dụ: với ứng dụng trên cổng 8080, kiểm tra `curl -i http://app:8080/metrics` từ **cùng môi trường mạng mà Prometheus chạy** sẽ có ích hơn việc chỉ thử trên máy cá nhân. Kết quả HTTP 200 và phần thân dữ liệu hợp lệ là điều kiện đầu tiên; vẫn phải kiểm tra target xuất hiện là `UP` trên giao diện Prometheus.

### 2.2. Mô hình time series, metric và nhãn

Một metric có thể có nhiều chuỗi khác nhau:

```text
http_requests_total{service="checkout",method="GET",code="200"} 12500
http_requests_total{service="checkout",method="POST",code="500"} 38
```

Hai dòng trên cùng tên metric nhưng khác tổ hợp nhãn, vì vậy là **hai chuỗi thời gian**. Nhãn giúp lọc và tổng hợp dữ liệu theo chiều có ý nghĩa như `service`, `instance`, `method`, `code` hoặc `env`. Ngược lại, nhãn chứa `user_id`, `request_id`, UUID hoặc đường dẫn có tham số ngẫu nhiên có thể tạo số lượng chuỗi rất lớn.

Nắm rõ các kiểu metric được sử dụng phổ biến:

| Kiểu | Ý nghĩa | Ví dụ | Cách sử dụng đúng |
| --- | --- | --- | --- |
| **Counter** | Giá trị thường tăng và có thể trở về 0 khi tiến trình khởi động lại | `http_requests_total` | Tính tốc độ bằng `rate(...[5m])`, hoặc số lần tăng bằng `increase(...)` |
| **Gauge** | Có thể tăng hoặc giảm | `process_resident_memory_bytes` | Đọc giá trị tức thời, `avg_over_time`, `max_over_time` tùy mục đích |
| **Histogram** | Ghi nhận phân bố quan sát theo bucket, kèm count và sum; ở dạng *classic* có hậu tố `_bucket`, `_count`, `_sum` | `http_request_duration_seconds_bucket` | Tính p95 bằng `histogram_quantile` sau khi cộng tốc độ các bucket phù hợp |
| **Summary** | Đo tổng số và tổng quan sát; có thể công bố quantile được tính ở phía ứng dụng | `rpc_duration_seconds` | Tránh cộng trực tiếp quantile từ nhiều instance để tạo quantile toàn dịch vụ |

Histogram hiện có cả biến thể **native histogram**. Người mới nên làm chắc cách đọc classic histogram trước, rồi học cú pháp native histogram ở phần nâng cao. Metric cần có **đơn vị rõ ràng**: thời gian thường tính bằng giây (`_seconds`), dung lượng bằng byte (`_bytes`), counter thường mang hậu tố `_total`.

### 2.3. Chọn tín hiệu trước khi chọn dashboard

Với một API, bắt đầu từ bốn nhóm tín hiệu:

- **Traffic:** số request/giây theo service, endpoint đã chuẩn hóa.
- **Errors:** tỷ lệ request lỗi (định nghĩa rõ lỗi 5xx, timeout hay lỗi nghiệp vụ).
- **Latency:** p50/p95/p99 từ histogram đủ bucket thích hợp.
- **Saturation:** CPU, RAM, queue depth, số kết nối, giới hạn thread hoặc pool.

Ví dụ một câu hỏi vận hành tốt là: “Trong 10 phút qua, tỷ lệ 5xx của checkout có vượt ngưỡng SLO không?”. Câu hỏi “Máy chủ có metric gì?” thường tạo nhiều biểu đồ nhưng thiếu tín hiệu hành động.

## 3. Thứ tự học khuyến nghị và tiêu chí qua từng chặng

Học theo thứ tự **sinh dữ liệu → thu thập → tổ chức nhãn → truy vấn → phát hiện bất thường → hiển thị → vận hành**. Không nên thiết kế cảnh báo phức tạp khi còn chưa chắc counter, nhãn và scrape hoạt động.

| Chặng | Chủ đề trọng tâm | Bài thực hành bắt buộc | Dấu hiệu đã nắm vững |
| --- | --- | --- | --- |
| **0. Nền tảng** | HTTP, DNS, container, counter/gauge/histogram, time series | Phân tích vài dòng exposition format | Giải thích được một metric tạo bao nhiêu chuỗi và vì sao |
| **1. Sinh metrics** | Instrumentation, exporter, tên metric, đơn vị | Truy cập một endpoint `/metrics` | Chỉ ra metric hữu ích và kiểu dữ liệu của nó |
| **2. Thu thập** | `scrape_interval`, `scrape_timeout`, targets, `up` | Cấu hình ít nhất hai scrape jobs | Cả hai targets `UP`; xác định được nguyên nhân khi một target `DOWN` |
| **3. Discovery và labels** | Static, file/service discovery, `relabel_configs`, `metric_relabel_configs`, nhãn ổn định | Tạo nhãn `env`/`service`; phân biệt lọc target và lọc metric | Không dùng ID biến thiên làm nhãn, biết tác động tới cardinality |
| **4. Truy vấn** | Instant/range vectors, selector, `rate`, `increase`, `sum by`, histogram | Viết truy vấn throughput, error rate, p95 | Giải thích được đơn vị và cửa sổ truy vấn |
| **5. Rules và cảnh báo** | Recording rule, alerting rule, `for`, Alertmanager | Đánh rớt exporter và quan sát trạng thái alert | Phân biệt `pending`/`firing`/`resolved`; biết nơi cấu hình kênh thông báo |
| **6. Trực quan hóa** | Grafana datasource, dashboard, biến lọc, query range | Tạo panel `up`, request rate, CPU | Dashboard phản ánh đúng service, môi trường và thời gian |
| **7. Vận hành** | TSDB, retention, WAL, backup/HA, bảo mật, hiệu năng | Đọc `prometheus_tsdb_head_series`, thử sự cố timeout/disk | Có runbook kiểm tra, kế hoạch lưu trữ và ngân sách nhãn |

Các chặng trên là một **chuỗi phụ thuộc** chứ không phải yêu cầu hoàn thành mọi chuyên đề ở mức chuyên gia trong một buổi. Kết thúc từng chặng bằng chứng cứ quan sát được: URL endpoint, trang Targets, biểu thức PromQL, trạng thái alert, ảnh dashboard hoặc ghi chép nguyên nhân sự cố.

## 4. Lab xuyên suốt: từ scrape tới alert và Grafana

Lab sử dụng Docker Compose, gồm Prometheus, Node Exporter và Grafana. Node Exporter cung cấp các metric hệ thống; Prometheus cũng tự cung cấp metric vận hành của chính nó. Các image gắn `latest` để ví dụ gọn; **khi dùng lâu dài hoặc triển khai production phải chốt phiên bản đã kiểm thử**, quản lý cấu hình và bảo vệ cổng truy cập.

### Bước 1 — Tạo ba file trong một thư mục lab

File `compose.yml`:

```yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=7d
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus-data:/prometheus

  node-exporter:
    image: prom/node-exporter:latest

  grafana:
    image: grafana/grafana:latest
    ports:
      - "127.0.0.1:3000:3000"
    volumes:
      - grafana-data:/var/lib/grafana

volumes:
  prometheus-data:
  grafana-data:
```

File `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]
        labels:
          env: lab
          service: prometheus

  - job_name: node
    static_configs:
      - targets: ["node-exporter:9100"]
        labels:
          env: lab
          service: node
```

File `rules.yml`:

```yaml
groups:
  - name: lab-rules
    interval: 15s
    rules:
      - record: job:prometheus_http_requests:rate5m
        expr: sum by (job) (rate(prometheus_http_requests_total[5m]))

      - alert: TargetDown
        expr: up{job="node"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Node Exporter không thể scrape"
          description: "Kiểm tra container, mạng và endpoint metrics."
```

**Vì sao khai báo như vậy?** Cả hai container thuộc cùng mạng mặc định của Compose, nên Prometheus truy cập exporter qua tên dịch vụ `node-exporter:9100`. `localhost` trong container Prometheus chỉ trỏ về container Prometheus. Dữ liệu TSDB dùng volume để không mất ngay khi tạo lại container; `retention.time=7d` chỉ định giữ dữ liệu theo thời gian, nhưng cần theo dõi dung lượng đĩa thực tế. Port 9090 và 3000 được gắn vào loopback của máy chạy lab, hạn chế việc vô tình mở giao diện quản trị ra mạng.

### Bước 2 — Chạy và xác minh quá trình thu thập

```bash
docker compose up -d
docker compose ps
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9090/api/v1/targets
```

Truy cập `http://127.0.0.1:9090/targets` hoặc giao diện `Status → Target health` (tùy phiên bản). Cả hai jobs `prometheus` và `node` phải ở trạng thái **UP**. Trong trang Query, thử:

```promql
up
up{job="node"}
scrape_duration_seconds{job="node"}
scrape_samples_scraped{job="node"}
prometheus_tsdb_head_series
```

Một target đã được khám phá mà scrape lỗi thường tạo `up = 0`. Nếu selector **không trả về chuỗi nào**, hãy kiểm tra job, service discovery, nhãn, thời gian truy vấn và liệu target có từng tồn tại. Hai trường hợp “0” và “không có dữ liệu” có ý nghĩa khác nhau.

### Bước 3 — Đọc PromQL từ đơn giản đến tổng hợp

Luyện theo thứ tự sau:

```promql
# 1. Giá trị tức thời: trạng thái scrape
up{env="lab"}

# 2. Tốc độ request mỗi giây của HTTP handler Prometheus
rate(prometheus_http_requests_total{job="prometheus"}[5m])

# 3. Tổng tốc độ theo job, gộp các nhãn khác
sum by (job) (rate(prometheus_http_requests_total[5m]))

# 4. Mức sử dụng CPU (không tính thời gian idle)
100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))

# 5. Dung lượng RAM khả dụng tính bằng MiB
node_memory_MemAvailable_bytes / 1024 / 1024

# 6. Xem chuỗi được lưu bởi recording rule
job:prometheus_http_requests:rate5m
```

Mỗi dòng bên trên là **một truy vấn riêng**. Không dán cả khối vào ô truy vấn. `rate(counter[5m])` tính tốc độ tăng trung bình mỗi giây và xử lý các lần counter reset; đối với counter không nên lấy phép trừ đơn giản giữa hai mẫu. `sum by (job)` loại bỏ các nhãn không có trong nhóm, làm thay đổi tập chuỗi kết quả. `scrape_interval` là tần suất thu thập; cửa sổ `[5m]` là phạm vi dữ liệu được dùng để tính tốc độ, hai tham số này có vai trò khác nhau.

Khi bổ sung ứng dụng có metric classic histogram `http_request_duration_seconds_bucket`, có thể ước lượng p95 theo service bằng biểu thức sau:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Truy vấn p95 trên **chỉ có kết quả khi ứng dụng đã phát ra metric histogram tương ứng**; lab Node Exporter không tự tạo histogram HTTP này. Với classic histogram, cần giữ nhãn `le` khi tổng hợp bucket. Giá trị p95 ước lượng phụ thuộc ranh giới bucket, khác với việc tính trung bình độ trễ bằng `rate(_sum[5m]) / rate(_count[5m])`. Nếu có nhiều instance, đừng tính trung bình các p95 riêng lẻ để suy ra p95 toàn hệ thống.

### Bước 4 — Quan sát vòng đời cảnh báo

Truy cập trang `/rules` và `/alerts` để xác nhận nhóm `lab-rules` đã nạp. Sau đó mô phỏng exporter không truy cập được:

```bash
docker compose stop node-exporter
```

Sau một vài chu kỳ scrape, `up{job="node"}` chuyển sang `0`. Alert `TargetDown` sẽ chuyển từ **inactive** sang **pending**; khi điều kiện liên tục đúng đủ `for: 2m`, nó chuyển sang **firing**. Khởi động lại exporter:

```bash
docker compose start node-exporter
```

Khi scrape thành công trở lại và biểu thức không còn đúng, alert không còn firing. Lab chỉ khai báo **alerting rule trong Prometheus**; muốn gửi email, Slack hoặc kênh trực ca cần triển khai **Alertmanager**, khai báo kết nối `alerting.alertmanagers` và cấu hình route/receiver ở Alertmanager. Cần học thêm `group_wait`, `group_interval`, `repeat_interval`, silence và inhibition trước khi vận hành cảnh báo nhiều nhóm.

### Bước 5 — Kết nối Grafana

Vào `http://127.0.0.1:3000` và hoàn tất thiết lập ban đầu. Thêm datasource **Prometheus** với URL `http://prometheus:9090` vì Grafana chạy trong cùng mạng Compose. Tạo dashboard tối thiểu với các panel:

- **Target health:** `up{env="lab"}` theo `job` và `instance`.
- **Scrape duration:** `scrape_duration_seconds{env="lab"}`, đặt đơn vị giây.
- **Traffic Prometheus:** `sum by(job) (rate(prometheus_http_requests_total[5m]))`, đơn vị request/giây.
- **CPU Node Exporter:** biểu thức CPU ở Bước 3, đơn vị phần trăm.

Kiểm tra panel khi dừng và bật lại exporter. Dashboard chỉ đáng tin khi truy vấn, nhãn, bộ lọc thời gian và đơn vị hiển thị đều đúng. Không dùng màu xanh của một panel để kết luận hệ thống khỏe nếu một nhóm metric đã biến mất.

### Bước 6 — Thu dọn lab

```bash
docker compose down
```

Lệnh trên dừng các dịch vụ nhưng giữ các volume có dữ liệu. Chỉ dùng `docker compose down -v` **khi chủ động muốn xóa dữ liệu lab**.

## 5. Học sâu theo luồng dữ liệu và các quyết định quan trọng

### 5.1. Instrumentation và scrape: đặt nền móng chính xác

Prometheus lấy mẫu tại từng thời điểm. Không phải mọi sự kiện đều được giữ lại như log; metrics thể hiện các phép đo đã tổng hợp. Khi thêm metric vào ứng dụng, cần xác định: “Ai dùng metric này?”, “Đơn vị là gì?”, “Nhãn nào cần thiết cho quyết định vận hành?” và “Khi tiến trình restart thì metric thay đổi ra sao?”.

Một cấu hình job phải có mục tiêu rõ ràng. Các thành phần cần nhớ:

- `scrape_configs` định nghĩa jobs và targets. `job` và `instance` là nhãn thông dụng để nhận diện nguồn dữ liệu.
- `scrape_interval` là khoảng Prometheus thực hiện scrape; `scrape_timeout` phải không dài hơn khoảng đó.
- `up` do Prometheus tạo để phản ánh lần scrape có thành công hay không, **không đồng nghĩa API nghiệp vụ đã sẵn sàng phục vụ**.
- `scrape_samples_scraped` và `scrape_duration_seconds` giúp phát hiện endpoint quá nặng hoặc scrape gần timeout.
- Exporter phù hợp có thể đo hệ điều hành, cơ sở dữ liệu hoặc dịch vụ bên ngoài; tránh tạo exporter tùy biến khi thư viện instrumentation chuẩn đã đáp ứng.

Một phép đo có thể bị sai dù target vẫn `UP`, chẳng hạn ứng dụng không cập nhật gauge, đồng hồ hệ thống bất thường, metric đổi tên sau khi deploy hoặc exporter thiếu quyền truy cập nguồn. Vì vậy phải kiểm tra cả **khả năng scrape** và **ngữ nghĩa dữ liệu**.

### 5.2. Discovery, relabeling và tính ổn định của nhãn

Với vài targets cố định, `static_configs` đủ để bắt đầu. Khi số instance thay đổi liên tục, sử dụng file discovery, Kubernetes service discovery hoặc cơ chế khám phá phù hợp nền tảng. Discovery trả về tập targets kèm metadata; **target relabeling** sẽ quyết định giữ, bỏ, đổi địa chỉ hoặc chuẩn hóa nhãn trước khi scrape.

| Cơ chế | Chạy ở thời điểm nào? | Công việc điển hình |
| --- | --- | --- |
| `relabel_configs` | Sau discovery, **trước scrape** | Chọn Pod có annotation phù hợp, sửa `__address__`, gán `service` từ metadata |
| `metric_relabel_configs` | Sau scrape, **trước khi nạp samples** | Bỏ một số metric/nhãn không cần lưu, giảm số chuỗi được ingest |
| `write_relabel_configs` | Trước khi gửi tới `remote_write` | Lọc/đổi nhãn của mẫu gửi ra hệ thống lưu trữ bên ngoài |

Ví dụ bổ sung vào một job chuyên biệt để bỏ nhãn có cardinality cao ở bước ingest:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "request_id|trace_id"
```

Đây là **mảnh cấu hình** đặt bên trong một phần tử `scrape_configs`, không phải một file độc lập. Việc xóa nhãn có thể làm các series trước đó khác nhau trở thành trùng tập nhãn; cách tốt nhất vẫn là **không phát ra** nhãn theo request ở tầng instrumentation. Lọc sau scrape cũng không xóa chi phí sinh dữ liệu ở ứng dụng hoặc truyền dữ liệu từ endpoint; target relabeling thích hợp hơn khi muốn bỏ hẳn một target.

Thiết kế nhãn nên có quy ước: `env`, `cluster`, `namespace`, `service`, `instance` và các nhãn nghiệp vụ có số giá trị hữu hạn. Đừng gán các nhãn vô hạn như email, user ID, session ID hoặc URL chứa mã đơn hàng. Thay `/orders/123456` bằng tuyến chuẩn hóa `/orders/{id}` trước khi xuất metrics.

### 5.3. Cardinality: phép nhân dễ bị bỏ qua

Giả sử một metric có 20 endpoints, 5 methods, 6 status-code groups và 30 instances. Trong trường hợp mọi kết hợp đều tồn tại, riêng metric đó có thể tạo tới:

```text
20 × 5 × 6 × 30 = 18.000 chuỗi
```

Nếu mỗi request còn có một `user_id` riêng, số chuỗi có thể tăng mạnh theo số người dùng. Mỗi chuỗi tiêu thụ bộ nhớ cho chỉ mục/head series, dữ liệu WAL/block, chi phí scrape, truy vấn và có thể cả remote storage. Histogram classic nhân thêm số bucket và các chuỗi `_sum`/`_count`; do đó phải ước lượng tổng chuỗi của **cả nhóm metric**, không chỉ một tên.

Theo dõi `prometheus_tsdb_head_series` và số mẫu scrape theo job để nhận biết xu hướng. Khi số chuỗi tăng bất thường, lần theo metric và nhãn gây ra tăng trưởng, sau đó cân nhắc sửa instrumentation, giảm chiều nhãn hoặc bỏ metric không dùng. Việc tăng RAM/đĩa chỉ xử lý triệu chứng trong ngắn hạn.

### 5.4. PromQL: nối phép đo với câu hỏi vận hành

Quy trình đọc một truy vấn PromQL:

1. **Selector:** chọn tên metric và điều kiện nhãn, ví dụ `{service="checkout",env="prod"}`.
2. **Khoảng thời gian:** dùng instant vector hay range vector `[5m]`; khoảng quá ngắn có thể thiếu mẫu.
3. **Hàm:** `rate`, `increase`, `max_over_time`, `histogram_quantile`..., đảm bảo phù hợp loại metric.
4. **Aggregation:** `sum by(...)` hoặc `sum without(...)`, quyết định giữ nhãn nào.
5. **So sánh:** so với baseline/SLO; diễn giải rõ đơn vị và thời điểm.

Với giả định ứng dụng phát metrics theo `service` và `code`, tỷ lệ 5xx có thể viết:

```promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

Truy vấn trên là **mẫu cần điều chỉnh theo nhãn thực tế**: nếu ứng dụng dùng `status` thay vì `code` thì phải đổi selector. Một service chưa có traffic có thể không có mẫu hoặc mẫu bằng 0 ở mẫu số; cần xác định rõ chính sách xử lý “không có lưu lượng” trước khi biến truy vấn thành cảnh báo. Tỷ lệ lỗi tính theo số request khác với số lần restart hay trạng thái `up`.

Recording rule lưu kết quả truy vấn được đánh giá định kỳ thành series mới. Nó phù hợp cho các biểu thức dùng lặp lại, nặng hoặc cần thống nhất giữa dashboard và alert. Tên rule nên phản ánh chiều tổng hợp và phép tính, ví dụ `job:prometheus_http_requests:rate5m` trong lab. Khi đổi nhãn hoặc thay câu PromQL, cần xem lại dashboard và alert đang phụ thuộc rule.

### 5.5. Alerting: từ tín hiệu đến hành động

Một alert có ích phải có **nguyên nhân kiểm chứng được, mức nghiêm trọng, tác động và hành động đầu tiên**. `up == 0` là chỉ báo hạ tầng; tỷ lệ 5xx hoặc latency vượt SLO mới phản ánh rõ hơn tác động người dùng. Dùng khoảng `for` để giảm cảnh báo thoáng qua, nhưng không đặt quá dài nếu sự cố cần xử lý nhanh.

Prometheus đánh giá biểu thức và chuyển alert sang firing. Alertmanager thực hiện deduplication, grouping, routing, silence và gửi thông báo theo receiver. Một rule chuyển sang firing **không bảo đảm có người nhận**, nếu chưa cấu hình đường truyền đến Alertmanager và kênh thông báo.

Trước khi đưa alert vào trực ca, thực hành:

- Cố ý gây sự cố có kiểm soát, xác nhận alert đổi trạng thái và xuất hiện đúng nhãn định tuyến.
- Xác nhận runbook giải thích kiểm tra dashboard, logs, trạng thái service và bước phục hồi.
- Kiểm tra cảnh báo tự phục hồi khi tín hiệu trở về bình thường; tránh ngưỡng gây rung liên tục.
- Kiểm tra người/nhóm nhận thông báo thực tế ở môi trường cho phép; không coi “rule hợp lệ” là đủ.

### 5.6. Lưu trữ TSDB, hiệu năng và vòng đời dữ liệu

Prometheus ghi dữ liệu mới vào phần head và **write-ahead log (WAL)** phục vụ khôi phục sau sự cố; dữ liệu cũ được tổ chức thành các block trong TSDB. Dung lượng chịu ảnh hưởng bởi số chuỗi, số mẫu/giây, thời gian lưu, churn của labels và hiệu quả nén. Giữ dữ liệu nhiều ngày hơn làm tăng nhu cầu dung lượng, nhưng hạ `scrape_interval` chưa chắc giúp nếu số nhãn vẫn tăng vô hạn.

Các khái niệm cần lần lượt tìm hiểu khi chuyển sang vận hành:

| Khía cạnh | Câu hỏi cần trả lời | Dấu hiệu cần theo dõi |
| --- | --- | --- |
| Retention | Cần giữ dữ liệu bao lâu, tại đâu, chi phí nào? | Dung lượng volume, mức tăng dữ liệu, khoảng thời gian truy vấn được |
| Ingestion | Mỗi giây nạp bao nhiêu samples, từ jobs nào? | Số targets, samples/scrape, lỗi scrape, head series |
| Query | Dashboard hoặc rule có truy vấn quá nặng? | Độ trễ query, timeout, truy vấn quét quá nhiều series |
| Availability | Một Prometheus hỏng thì còn dữ liệu/cảnh báo không? | Khả năng phục hồi, mô hình HA, quản lý duplicate alerts |
| Dữ liệu dài hạn | Có cần remote write/query hoặc lưu trữ mở rộng? | Yêu cầu truy vấn dài hạn, tập trung nhiều cluster, ngân sách và độ trễ |

Prometheus TSDB mặc định là lưu trữ **cục bộ của một instance**, không phải cơ sở dữ liệu phân tán tự động. Khi cần HA hoặc dữ liệu dài hạn, phải thiết kế rõ kiến trúc: nhiều replica, quản lý cảnh báo trùng, snapshot/backup được kiểm chứng, hoặc nền tảng remote storage tương thích. Không xem volume container là chiến lược backup hoàn chỉnh. Không thao tác trực tiếp vào WAL/block đang hoạt động khi chưa có quy trình phục hồi phù hợp.

Trong production, kiểm soát truy cập vào UI, API và exporter; chỉ cho phép những mạng cần thiết truy cập endpoint, dùng TLS/xác thực ở vị trí thích hợp, quản lý secrets an toàn và giới hạn quyền service discovery. Một endpoint metrics có thể chứa tên dịch vụ, host, route hoặc thông tin cấu trúc nội bộ; nên coi đây là dữ liệu vận hành cần bảo vệ.

## 6. Quy trình kiểm tra khi dữ liệu hoặc cảnh báo bất thường

Đi từ **nguồn dữ liệu** về **nơi hiển thị**, xác nhận từng điểm bằng bằng chứng:

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Target `DOWN`, `up=0` | `/targets`, lỗi HTTP/TLS/timeout; thử `/metrics` từ mạng của Prometheus | Sửa DNS/port, firewall, TLS, endpoint hoặc tài nguyên exporter |
| Không thấy target nào | Cấu hình job, discovery, `relabel_configs` và bộ lọc nhãn | Kiểm tra cơ chế discovery, quy tắc keep/drop và tên label |
| Target `UP` nhưng không thấy metric mong đợi | Nội dung `/metrics`, tên metric, `metric_relabel_configs`, thời gian truy vấn | Sửa instrumentation, selector hoặc quy tắc lọc samples |
| Query chậm, bộ nhớ tăng | `prometheus_tsdb_head_series`, số nhãn, range quá dài, aggregation | Giảm nhãn/cardinality, tối ưu query, dùng recording rule khi hợp lý |
| p95 sai hoặc quá “đẹp” | Tập bucket, nhãn `le`, cửa sổ `rate`, nhóm aggregation | Sửa cấu hình histogram và truy vấn tổng hợp |
| Alert firing nhưng không nhận được tin | Trang `/alerts`, kết nối Alertmanager, routes/receivers, silence | Xác nhận đường truyền từ rule tới kênh thông báo |
| Dashboard trống | Datasource URL từ mạng Grafana, quyền, range, selector | Kiểm tra datasource rồi chạy nguyên văn PromQL trên Prometheus |
| Ổ đĩa gần đầy | Retention, samples/s, head series, tăng trưởng dữ liệu | Rà soát nhãn, giữ dữ liệu theo nhu cầu, chuẩn bị mở rộng hoặc lưu trữ dài hạn |

Ví dụ: khi dashboard báo “No data”, nên hỏi “Truy vấn này có series ở giao diện Prometheus không?”, rồi “Target có UP không?”, cuối cùng “Exporter có phát ra metric không?”. Nếu Prometheus có dữ liệu mà Grafana không có, tập trung vào datasource, label selector và khung thời gian thay vì sửa exporter một cách ngẫu nhiên.

## 7. Bài tập tổng hợp và điều kiện hoàn thành

Giả sử đội vận hành có ba instance của dịch vụ checkout. Hãy phác thảo một bộ giám sát trả lời được: **dịch vụ có truy cập được, request tăng bao nhiêu mỗi giây, tỷ lệ lỗi 5xx ra sao, p95 có vượt mục tiêu, và khi nào cần báo trực ca?**

Thực hiện theo thứ tự:

1. **Đặc tả metric:** chỉ ra counter request, histogram latency, gauge tài nguyên; chọn nhãn `env`, `service`, `instance`, `route` và `code`, đồng thời nêu nhãn phải loại bỏ.
2. **Đường thu thập:** vẽ endpoint/exporter → discovery → target relabeling → scrape → metric relabeling → TSDB. Giải thích vì sao một instance biến mất khỏi discovery khác với một target có `up=0`.
3. **Truy vấn:** viết biểu thức request/giây, lỗi 5xx/tổng request và p95 theo service; ghi rõ điều kiện ứng dụng phải công bố metric nào.
4. **Vận hành:** chọn một recording rule dùng chung, một alert có `for` và runbook ngắn. Chỉ ra bộ phận của Prometheus và Alertmanager chịu trách nhiệm từng bước.
5. **Kiểm chứng:** chạy lab, chụp/ghi lại trạng thái `UP` → `DOWN` → `UP`, quan sát `pending` → `firing` rồi phục hồi. Kiểm tra volume/retention và số chuỗi hiện tại.

Một bài làm đạt yêu cầu khi có **bằng chứng thực nghiệm** cho từng bước, truy vấn đúng loại metric và đơn vị, cách đặt nhãn không gây tăng cardinality ngoài kiểm soát, cùng hành động rõ ràng khi cảnh báo xảy ra. Không cần dựng cụm Kubernetes hay hệ thống remote storage ngay từ đầu; chỉ mở rộng khi đã hiểu dữ liệu và giới hạn của mô hình một Prometheus.

## 8. Bản đồ học tiếp sau bài Tổng quan

Sau bài này, học các chủ đề theo thứ tự phụ thuộc:

1. **Thu thập và discovery:** exporters, service discovery, target lifecycle, scrape failures.
2. **Nhãn và relabeling:** cấu trúc nhãn, keep/drop, metric filtering, cardinality budget.
3. **PromQL:** selectors, vector matching, rate/increase, aggregation, histogram quantiles.
4. **Recording/alerting rules:** evaluation, trạng thái alert, SLO, Alertmanager routing.
5. **Grafana và khả năng diễn giải:** dashboard theo service, biến lọc, range, đơn vị, liên kết tới logs/traces khi cần.
6. **TSDB và vận hành:** WAL, retention, query/ingestion performance, backup/HA, bảo mật, xử lý lỗi và mở rộng lưu trữ.

Tư duy xuyên suốt là **chất lượng tín hiệu phải đi trước số lượng biểu đồ**. Khi hiểu đường đi của một mẫu dữ liệu, người vận hành có thể xác định vấn đề nằm ở instrumentation, scrape, nhãn, PromQL, rules, Grafana hay hạ tầng lưu trữ, từ đó sửa đúng lớp và tránh tạo thêm chi phí không cần thiết.
