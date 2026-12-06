# Khác biệt giữa lọc đích trước scrape và loại mẫu sau scrape trong Prometheus

## 1. Vì sao hai cách “drop” có hậu quả hoàn toàn khác nhau?

Giả sử một Prometheus được cấu hình để khám phá 500 endpoint xuất metrics. Trong đó có 200 endpoint thuộc môi trường production và 300 endpoint staging. Mỗi endpoint có khoảng 1.000 mẫu metrics tại mỗi lần scrape.

Bạn muốn:

- Không thu thập bất kỳ dữ liệu nào từ 300 endpoint staging.
- Vẫn theo dõi sức khỏe của 200 endpoint production, nhưng bỏ một số metric Go runtime ít giá trị.
- Giảm tải HTTP, CPU, bộ nhớ và dung lượng TSDB mà không làm mất tín hiệu `up`.
- Biết chính xác **đối tượng bị loại là một target hay chỉ một time series/sample của target vẫn đang hoạt động**.

Prometheus có hai cơ chế dễ bị nhầm:

1. **Target relabeling** trong `relabel_configs`: quyết định giữ/loại **đích thu thập** trước khi gửi yêu cầu HTTP scrape.
2. **Metric relabeling** trong `metric_relabel_configs`: quyết định giữ/loại **mẫu metrics đã nhận** sau khi scrape, trước khi ingest vào TSDB.

Cùng dùng cú pháp `action: keep` hoặc `action: drop`, nhưng hai cơ chế chạy tại hai thời điểm khác nhau, đọc dữ liệu khác nhau và tiết kiệm chi phí ở các tầng khác nhau.

Bài học thuộc chương **Tái gán nhãn** trong module vận hành Prometheus. Nội dung liên hệ service discovery, thiết kế nhãn, cardinality, scrape, TSDB, PromQL, recording/alerting rules và Grafana. **Mục tiêu của bài là lựa chọn đúng giai đoạn lọc**, không chỉ viết được YAML hợp lệ.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Vẽ được pipeline từ discovery đến TSDB và chỉ ra vị trí của từng kiểu relabeling.
2. Giải thích vì sao target bị drop **không sinh `up=0`**, trong khi một target được scrape và drop toàn bộ metrics thông thường vẫn có `up`.
3. Phân biệt tác động lên HTTP requests, băng thông scrape, CPU exporter, ingest rate và số series TSDB.
4. Sử dụng đúng `__meta_*`, `__address__`, `job`, `instance` và `__name__`.
5. Viết `keep`/`drop` để lọc môi trường hoặc service trước scrape và để bỏ metric theo tên sau scrape.
6. Dùng `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` để kiểm chứng.
7. Tránh các lỗi làm mất histogram buckets, làm trùng labelset khi `labeldrop` hoặc làm alert im lặng khi target biến mất.
8. Chạy một bài lab so sánh ba job: scrape bình thường, drop target và drop metrics.

## 2. Pipeline thực tế: hai chỗ lọc trong một đường dữ liệu

```mermaid
flowchart TD
    A["scrape_configs + Service Discovery"] --> B["Discovered targets<br/>__address__, __meta_*, labels"]
    B --> C["relabel_configs<br/>Target relabeling"]
    C --> D{"Giữ target?"}
    D -->|"Không"| X["Dropped target<br/>Không HTTP scrape"]
    D -->|"Có"| E["Active target<br/>job, instance, endpoint"]
    E --> F["HTTP GET /metrics<br/>Exporter tạo payload"]
    F --> G["Parse samples<br/>Ghép nhãn target & metric"]
    G --> H["metric_relabel_configs<br/>Metric relabeling"]
    H --> I{"Giữ sample?"}
    I -->|"Không"| Y["Không ingest sample đó"]
    I -->|"Có"| J["TSDB: WAL, head, blocks"]
    E --> K["Prometheus sinh scrape metrics<br/>ví dụ up, scrape_duration_seconds"]
    K --> J
    J --> L["PromQL, Grafana, rules, remote write"]
```

Sơ đồ giản lược các bước nội bộ để làm rõ ý nghĩa của hai điểm lọc. Với `metric_relabel_configs`, các metric tự sinh về lần scrape (chẳng hạn `up`) **không đi qua bước lọc metric thông thường**. Trong hệ thống thực, xử lý lỗi, giới hạn và thời điểm ingest có thêm chi tiết; không nên diễn giải mũi tên như cam kết mọi mẫu chắc chắn được ghi thành công.

### 2.1. Bảng phân biệt nhanh

| Tiêu chí | `relabel_configs` | `metric_relabel_configs` |
| --- | --- | --- |
| Tên thường gọi | Target relabeling | Metric relabeling |
| Thời điểm | **Trước** HTTP scrape | **Sau** HTTP scrape, trước ingest |
| Đơn vị quyết định | Target/endpoint | Sample hoặc time series xuất từ target |
| Dữ liệu được đọc | Target labels, địa chỉ và metadata SD như `__meta_*` | Metric name, labelset của sample đã scrape (ví dụ `__name__`, `route`, `method`) |
| Khi `drop` khớp | Target không được scrape | Sample đó không được ingest |
| Có tạo `up` cho đối tượng bị loại? | **Không** có `up` cho target đã drop | Target vẫn có `up` tự sinh nếu scrape được thực hiện |
| Tiết kiệm HTTP/network scrape? | **Có**, vì không gọi target | **Không**, response vẫn được tải |
| Tiết kiệm CPU exporter tạo payload? | **Có** với target bị loại | **Không** cho request scrape đã thực hiện |
| Tiết kiệm ingest/WAL/TSDB? | Có, vì không ingest samples từ target | Có, đối với samples đã bị loại |
| Có thể lọc theo `__meta_kubernetes_*`? | Có, ở giai đoạn discovery | Không trực tiếp: các nhãn nội bộ đó đã bị loại sau target relabeling |
| Có thể lọc theo tên metric `__name__`? | Không: chưa nhận mẫu metrics | Có |
| Kết quả quan sát | Active/dropped targets, số target, sự hiện diện `up` | Chênh lệch số sample scraped/post-metric-relabeling, metrics còn trong TSDB |

**Quy tắc chọn nhanh:** nếu bạn muốn “không gọi endpoint này”, dùng **target relabeling**. Nếu bạn muốn “vẫn gọi endpoint này, nhưng không lưu metric X”, dùng **metric relabeling**.

## 3. Target relabeling: lọc đích trước khi gửi HTTP

Mỗi `scrape_config` định nghĩa một job và các nguồn target qua `static_configs`, `file_sd_configs`, `kubernetes_sd_configs` hoặc hệ discovery khác.

Sau discovery, Prometheus áp dụng các quy tắc:

```yaml
relabel_configs:
  - source_labels: [environment]
    action: keep
    regex: production
```

Với mỗi target:

1. Prometheus đọc nhãn `environment` của **target**.
2. So khớp giá trị với regex `production`.
3. Nếu khớp, target đi tiếp đến những quy tắc khác và có thể được scrape.
4. Nếu không khớp, target bị loại **trước khi gửi HTTP request**.
5. Target bị loại không sinh series `up` hiện hành dành cho nó.

### 3.1. Ví dụ lọc môi trường bằng nhãn của static_configs

```yaml
scrape_configs:
  - job_name: business-api
    scrape_interval: 30s
    static_configs:
      - targets:
          - "checkout-prod-01.internal:8080"
          - "checkout-prod-02.internal:8080"
        labels:
          environment: production
          service: checkout

      - targets:
          - "checkout-staging.internal:8080"
        labels:
          environment: staging
          service: checkout

      - targets:
          - "billing-prod.internal:8080"
        labels:
          environment: production
          service: billing

    relabel_configs:
      - source_labels: [environment]
        action: keep
        regex: production

      - source_labels: [service]
        action: keep
        regex: checkout
```

Kết quả:

| Target | environment | service | Kết quả |
| --- | --- | --- | --- |
| `checkout-prod-01.internal:8080` | production | checkout | Được giữ, được scrape |
| `checkout-prod-02.internal:8080` | production | checkout | Được giữ, được scrape |
| `checkout-staging.internal:8080` | staging | checkout | Bị drop trước scrape |
| `billing-prod.internal:8080` | production | billing | Bị drop trước scrape |

Hai quy tắc `keep` thực hiện **AND**: target phải khớp tất cả quy tắc giữ. Không có lần scrape đến checkout staging hoặc billing production từ **job này** sau khi chúng bị drop. Nếu cùng endpoint được một job khác cấu hình, job khác vẫn có thể scrape nó; quy tắc target relabeling chỉ áp dụng trong job chứa nó.

### 3.2. Tránh dùng drop không đầy đủ

Nếu mục tiêu là chỉ chọn production, quy tắc sau thường an toàn hơn:

```yaml
- source_labels: [environment]
  action: keep
  regex: production
```

so với:

```yaml
- source_labels: [environment]
  action: drop
  regex: staging
```

Với `drop staging`, target có nhãn environment rỗng, không tồn tại hoặc là `development` sẽ **không** khớp regex nên vẫn đi tiếp. `keep production` hoạt động như whitelist: chỉ đúng giá trị production được giữ.

### 3.3. Metadata Kubernetes chỉ có trước scrape

Ví dụ Pod discovery:

```yaml
scrape_configs:
  - job_name: pod-metrics
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["commerce", "payments"]

    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace]
        action: keep
        regex: commerce

      - source_labels: [__meta_kubernetes_pod_label_environment]
        action: keep
        regex: production

      - source_labels: [__meta_kubernetes_pod_label_observability_scrape]
        action: keep
        regex: "true"

      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics

      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace

      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: service
```

Trong ví dụ này, chỉ target thỏa cả bốn điều kiện được giữ để scrape. Metadata `__meta_kubernetes_namespace` và `__meta_kubernetes_pod_label_environment` là nhãn **discovery**, không phải metric label xuất từ exporter. Những nhãn bắt đầu bằng `__` được Prometheus xử lý như nhãn nội bộ và thường bị bỏ khỏi labelset cuối sau target relabeling.

Nếu muốn dùng `namespace` hoặc `service` trong metric relabeling và PromQL, cần sao chép chúng sang nhãn thường trước khi kết thúc target relabeling, như trong hai quy tắc `target_label` ở ví dụ.

### 3.4. Target relabeling còn điều khiển địa chỉ và đường dẫn

Không phải mọi `relabel_configs` đều lọc target. Nó còn có thể sửa các nhãn đặc biệt:

- `__address__`: địa chỉ kết nối đến target.
- `__scheme__`: `http` hoặc `https`.
- `__metrics_path__`: đường dẫn metrics, thường mặc định `/metrics`.
- `__param_<name>`: tham số truy vấn của URL scrape, khi có cấu hình tương ứng.
- `job`/`instance`: nhãn nhận diện theo chính sách.

Sau target relabeling, nếu `instance` chưa được đặt, Prometheus thường dùng `__address__` cuối cùng làm giá trị mặc định. Các nhãn nội bộ `__meta_*` không được lưu vào TSDB.

**Không dùng metric relabeling để sửa đích HTTP scrape**: ở giai đoạn metric relabeling, yêu cầu HTTP đã được gửi và xử lý.

## 4. Metric relabeling: loại mẫu sau khi đã scrape

Cấu hình:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "go_.*"
```

Ý nghĩa:

1. Prometheus vẫn gửi HTTP request đến target active.
2. Exporter vẫn tạo response chứa các metric Go runtime.
3. Prometheus vẫn tải và parse response.
4. Prometheus xem xét các mẫu metric; nếu tên metric khớp `go_.*`, mẫu đó bị loại ở bước trước ingest.
5. Các mẫu không khớp vẫn đi tiếp vào TSDB nếu thỏa các điều kiện ingest khác.

Trong quy tắc này, `__name__` là nhãn đặc biệt đại diện **tên metric của sample**. Nó có ở giai đoạn xử lý metric, khác `__meta_*` chỉ dùng được ở giai đoạn target discovery/relabeling.

### 4.1. Ví dụ chỉ loại một nhóm metrics

```yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 30s
    static_configs:
      - targets: ["checkout.internal:8080"]

    metric_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "(go_.*|process_.*)"
```

Kết quả mong đợi:

- HTTP `GET http://checkout.internal:8080/metrics` **vẫn diễn ra**.
- Những mẫu `go_*` hoặc `process_*` bị loại khỏi ingest từ job đó.
- Các metric nghiệp vụ như `http_requests_total` hoặc `http_request_duration_seconds_bucket`, nếu có, vẫn được ingest.
- `up{job="checkout-api"}` và những metric scrape tự sinh như `scrape_duration_seconds` vẫn phục vụ giám sát scrape.
- Exporter vẫn phải sinh và gửi toàn bộ `go_*`/`process_*` trong response. Đây không phải cách giảm CPU cho exporter khi tạo metric.

**Chú ý:** nếu ứng dụng chạy bằng Go hoặc dùng Prometheus self-metrics, loại `go_*`/`process_*` có thể làm mất các tín hiệu quan trọng về runtime, GC, CPU, bộ nhớ. Đây chỉ là ví dụ kỹ thuật, không phải khuyến nghị mặc định cho production.

### 4.2. Giữ một tập metrics bằng action: keep

Nếu chỉ muốn ingest một số metric xác định:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: keep
    regex: "(http_requests_total|http_request_duration_seconds_.*)"
```

Quy tắc này loại các **mẫu exporter thông thường** có tên không khớp. Với classic histogram, cần nghĩ đến `_bucket`, `_sum`, `_count`; regex `http_request_duration_seconds_.*` giúp giữ các thành phần classic histogram nếu đúng tên metric.

Tuy nhiên, cách whitelist này có thể bỏ mất metric hữu ích vừa được thêm sau một bản phát hành. Khi vận hành, duy trì danh mục metric, có review khi instrumentation thay đổi và kiểm tra dashboard/alerting rules trước khi siết lọc.

### 4.3. Filter theo nhãn metric

Giả sử exporter phát:

```text
http_requests_total{method="GET",route="/orders/{id}",status_class="2xx"} 1830
http_requests_total{method="GET",route="/orders/{id}",status_class="5xx"} 24
http_requests_total{method="GET",route="/health",status_class="2xx"} 10000
```

Muốn bỏ riêng metric HTTP request của route `/health`:

```yaml
metric_relabel_configs:
  - source_labels: [__name__, route]
    separator: ";"
    action: drop
    regex: "http_requests_total;/health"
```

Với `source_labels` có hai nhãn, Prometheus nối bằng `;` theo mặc định. Quy tắc khớp cả tên metric và giá trị `route`, vì vậy không áp dụng cho mọi metric có nhãn route `/health`.

**Hệ quả:** dashboard thống kê “tổng số HTTP request” của job sẽ không bao gồm request `/health` nữa. Đó có thể là ý định đúng nếu chỉ muốn traffic nghiệp vụ, nhưng phải được thống nhất trong định nghĩa metric và alert.

### 4.4. Metric relabeling không áp dụng cho up

Prometheus tự tạo một số series về lần scrape, bao gồm:

```text
up{job="checkout-api",instance="checkout.internal:8080"} 1
scrape_duration_seconds{job="checkout-api",instance="checkout.internal:8080"} ...
scrape_samples_scraped{job="checkout-api",instance="checkout.internal:8080"} ...
scrape_samples_post_metric_relabeling{job="checkout-api",instance="checkout.internal:8080"} ...
```

Theo cơ chế Prometheus, `metric_relabel_configs` **không áp dụng cho các time series tự sinh này**, điển hình là `up`. Vì vậy, một quy tắc cố lọc metric `up` bằng `metric_relabel_configs` không phải cách để xóa tín hiệu `up`.

Để không có `up` cho một đối tượng, bạn phải loại đối tượng trước khi nó trở thành target active (hoặc không discovery đối tượng đó). Đây là điểm phân biệt đặc biệt quan trọng khi viết alerting rules.

## 5. Bảng so sánh: một target bị drop và một metric bị drop

Giả sử job `checkout` discovery hai endpoint:

- `api-01.internal:8080`: production.
- `api-02.internal:8080`: staging.

Cả hai đều trả `http_requests_total`, `go_goroutines` và các metric khác.

### 5.1. Kịch bản A — Drop target staging

```yaml
relabel_configs:
  - source_labels: [environment]
    action: keep
    regex: production
```

Đối với `api-02`:

- Nó có thể được liệt kê là **dropped target** trong phần Service Discovery/Targets, tùy khả năng hiển thị của phiên bản/cấu hình.
- Prometheus **không gửi HTTP GET** đến endpoint đó từ job này.
- Không ghi mẫu `http_requests_total`, `go_goroutines` từ nó.
- Không có `up{instance="api-02.internal:8080"}` hiện hành do job này tạo cho target đã drop.
- Không tạo các chỉ số scrape riêng của target đó.

### 5.2. Kịch bản B — Giữ target, drop Go metrics

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "go_.*"
```

Đối với `api-02` nếu target còn active:

- Prometheus **vẫn gửi HTTP GET** đến nó.
- Exporter **vẫn trả** `go_goroutines` và những metric khác.
- `go_goroutines` bị loại trước ingest.
- `http_requests_total` vẫn được lưu.
- `up{instance="api-02.internal:8080"}` vẫn có giá trị `1` hoặc `0` tùy kết quả scrape.

### 5.3. Kịch bản C — Giữ target, drop toàn bộ mẫu exporter

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: ".*"
```

Đây là một **anti-pattern** để so sánh, không phải cấu hình khuyến nghị. Prometheus vẫn scrape endpoint và tự tạo `up`/scrape metrics, nhưng gần như mọi mẫu exporter thông thường đều bị loại khỏi ingest.

Điều này có thể tạo cảm giác “không có metric nào của ứng dụng” trong khi target vẫn `UP`. Nếu mục đích là không giám sát endpoint, nên loại target từ giai đoạn trước scrape hoặc gỡ nó khỏi cấu hình/discovery, thay vì trả chi phí scrape mà không lấy dữ liệu.

## 6. Vì sao regex giống nhau mà kết quả khác nhau?

Cả hai loại relabeling dùng chung cấu trúc:

```yaml
- source_labels: [some_label]
  separator: ";"
  regex: "some-pattern"
  action: keep
```

Nhưng **nội dung labelset đầu vào ở hai giai đoạn khác nhau**:

| Nhãn cần đọc | Trong target relabeling | Trong metric relabeling |
| --- | --- | --- |
| `environment` của static target | Có nếu khai báo ở `static_configs.labels` | Có nếu giữ lại ở target labels và ghép vào metric |
| `__meta_kubernetes_namespace` | Có với role Kubernetes SD phù hợp | Không trực tiếp |
| `__address__` | Có, đại diện endpoint | Không phải trường metadata target để dựa vào sau scrape |
| `job` | Có nhãn target từ `job_name` | Có nhãn của mẫu sau khi ghép với target, trừ những xung đột/biến đổi được cấu hình |
| `instance` | Có thể chưa được đặt tại thời điểm đầu | Thường đã có sau target relabeling |
| `__name__` | Không có tên metric exporter trước HTTP scrape | Có cho mẫu metrics |
| `route` từ exporter | Không, trừ khi là nhãn target do nguồn discovery cung cấp | Có trên những metric được exporter gắn nhãn route |
| `status_class` từ exporter | Không | Có nếu exporter xuất |

Ví dụ **không đúng mục tiêu**:

```yaml
relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "go_.*"
```

Ở target relabeling chưa có các mẫu `go_*`, nên `__name__` không thể dùng để chọn từng metric. Muốn drop `go_*`, đặt quy tắc trong `metric_relabel_configs`.

Ví dụ **không đúng giai đoạn**:

```yaml
metric_relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: production
```

Khi metric relabeling chạy, `__meta_kubernetes_namespace` không còn là nhãn được cung cấp cho từng sample. Quy tắc này có thể loại toàn bộ mẫu exporter do giá trị đầu vào rỗng, không phải lọc target theo namespace.

Muốn chọn namespace, dùng `relabel_configs` với `__meta_kubernetes_namespace`. Nếu vẫn cần nhãn namespace trong mẫu sau scrape, sao chép metadata sang nhãn `namespace` khi target relabeling.

## 7. Keep, drop, thứ tự quy tắc và giới hạn RE2

Với cả hai kiểu relabeling:

- `action: keep`: **giữ** đối tượng khớp regex; đối tượng không khớp bị loại.
- `action: drop`: **loại** đối tượng khớp regex; đối tượng không khớp được giữ để đi tiếp.
- Các quy tắc chạy **theo thứ tự khai báo**.
- Nhiều quy tắc `keep` thường tạo điều kiện **AND**.
- Regex sử dụng cú pháp RE2 và được **anchor toàn chuỗi** theo mặc định.
- Nếu `source_labels` gồm nhiều nhãn, giá trị được nối bằng `separator`, mặc định dấu chấm phẩy (`;`).
- Nhãn không tồn tại thường được đọc như chuỗi rỗng.

### 7.1. Các ví dụ regex quan trọng

| Regex | Khớp | Không khớp |
| --- | --- | --- |
| `production` | `production` | `preproduction`, `production-blue` |
| `(production|staging)` | `production` hoặc `staging` | `development` |
| `go_.*` | `go_goroutines`, `go_memstats_alloc_bytes` | `process_cpu_seconds_total` |
| `(go_.*|process_.*)` | Metrics bắt đầu bằng `go_` hoặc `process_` | `http_requests_total` |
| `http_requests_total;/health` | Tên metric và route ghép bằng `;` | Metric khác hoặc route khác |
| `.+` | Chuỗi không rỗng | Chuỗi rỗng |

### 7.2. Không dùng drop staging nếu muốn whitelist production

```yaml
- source_labels: [environment]
  action: drop
  regex: staging
```

Target thiếu nhãn `environment` sẽ không bị drop. Cách này chỉ phù hợp khi mục đích thật sự là bỏ staging và chấp nhận mọi môi trường còn lại. Nếu chính sách là chỉ giữ production, dùng `keep production`.

### 7.3. Không dùng regex quá rộng nếu mục tiêu chỉ có vài metric

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: "http_.*"
```

Quy tắc sẽ loại tất cả metric bắt đầu `http_`, bao gồm cả các counter và histogram hữu ích cho SLO nếu chúng có prefix đó. Trước khi triển khai, liệt kê metric names trong `/metrics` và xác định chính xác tập cần giữ/bỏ.

## 8. Tiết kiệm tài nguyên: giảm target khác giảm sample

Giả sử 500 target, mỗi target trả **1.000 sample/lần scrape**, chu kỳ 15 giây. Bỏ qua lỗi scrape, sample tự sinh, overhead, chênh lệch kích thước mẫu và những khác biệt trong thực tế.

### 8.1. Không lọc

```text
Số lần scrape trung bình mỗi giây:
500 / 15 ≈ 33,33

Số sample được đọc trung bình mỗi giây:
500 × 1.000 / 15 ≈ 33.333
```

### 8.2. Drop 80% target trước scrape

Chỉ giữ 100/500 target:

```text
Số lần scrape trung bình mỗi giây:
100 / 15 ≈ 6,67

Số sample đọc trung bình mỗi giây:
100 × 1.000 / 15 ≈ 6.667
```

Tác động: có thể giảm khoảng 80% lượng công việc HTTP scrape, số sample cần parse và ingest từ những target bị loại, nếu các target tương đương nhau. Chi phí service discovery và target relabeling vẫn có thể tồn tại, nhất là khi nguồn discovery còn phạm vi rộng.

### 8.3. Giữ 500 target, drop 80% sample sau scrape

Nếu mỗi target vẫn trả 1.000 mẫu, nhưng metric relabeling bỏ 800 mẫu:

```text
Số lần scrape trung bình mỗi giây:
500 / 15 ≈ 33,33

Số sample đọc trung bình mỗi giây:
500 × 1.000 / 15 ≈ 33.333

Số sample exporter còn sau metric relabeling mỗi giây:
500 × 200 / 15 ≈ 6.667
```

**Số sample được ingest có thể tương tự kịch bản lọc target**, nhưng vẫn tốn tải HTTP, tạo response tại exporter và parse 33.333 mẫu/giây trước metric relabeling.

### 8.4. Bảng so sánh chi phí

| Chi phí | Không lọc | Giữ 20% target | Giữ 20% sample sau scrape |
| --- | ---: | ---: | ---: |
| Target active | 500 | 100 | 500 |
| HTTP scrape/giây, lý thuyết | ~33,33 | ~6,67 | ~33,33 |
| Mẫu exporter tải/parse mỗi giây | ~33.333 | ~6.667 | ~33.333 |
| Mẫu exporter còn trước ingest mỗi giây | ~33.333 | ~6.667 | ~6.667 |
| Số target được theo dõi bằng `up` | 500 | 100 | 500 |
| Lượng TSDB ingest từ metric exporter | Nhiều nhất | Giảm | Giảm |
| CPU/network phía exporter của target bị loại | Không giảm | Có thể giảm | Không giảm |

Con số là ví dụ định lượng để hiểu **cơ chế**, không phải dự báo chính xác RAM/CPU hay chi phí đĩa. Mỗi sample có kích thước khác nhau; series churn, metadata, compression, scrape failures và các metric tự sinh làm chi phí thực tế thay đổi.

### 8.5. Tương tác với cardinality

Metric relabeling có thể giảm số **series được lưu** nếu loại bỏ toàn bộ một số labelset. Tuy nhiên, không giảm bộ nhớ/thời gian exporter đã bỏ ra để tạo các series đó.

Ví dụ một exporter tạo metrics với `request_id` khác nhau trên mỗi request. Dù metric relabeling cuối cùng bỏ hầu hết series, client exporter có thể đã tích lũy quá nhiều child metrics trong bộ nhớ. Cần sửa instrumentation để ngăn tạo series có high cardinality, không chỉ dựa vào bộ lọc trước ingest.

## 9. Sức khỏe target: vì sao up và sự vắng mặt là hai tín hiệu khác nhau?

Đây là hệ quả vận hành quan trọng nhất.

### 9.1. Target active nhưng scrape thất bại

```promql
up{job="checkout-api",instance="checkout-01.internal:8080"}
```

Nếu target active và lần scrape gần nhất thất bại, `up` có thể bằng `0`. Đây là tín hiệu phù hợp cho alert “đã cấu hình target nhưng endpoint không scrape được”.

### 9.2. Target bị drop trước scrape

Nếu target bị `relabel_configs` loại, Prometheus không scrape nó. Do đó, **không có một series `up=0` hiện hành cho target đã drop** từ job đó. PromQL instant query có thể trả vector rỗng cho matcher của target này.

Vì vậy:

```promql
up == 0
```

**không phát hiện mọi trường hợp thiếu target kỳ vọng**. Nó chỉ tìm những target còn active và có giá trị `up=0`.

### 9.3. Target vẫn scrape nhưng drop tất cả metrics thông thường

Nếu `metric_relabel_configs` loại toàn bộ các samples exporter, `up` vẫn có thể bằng `1` vì lần scrape HTTP thành công. Khi dashboard query `http_requests_total`, nó sẽ không thấy dữ liệu dù target trạng thái UP.

Không kết luận “ứng dụng không có traffic” chỉ vì series nghiệp vụ biến mất; cần kiểm tra cả bước metric relabeling và số sample post-relabeling.

### 9.4. Dùng absent khi thiếu cả nhóm target

```promql
absent(up{job="checkout-api"})
```

Biểu thức trả một series khi **không có bất kỳ** series `up` nào khớp job. Điều này giúp phát hiện thiếu toàn bộ job, nhưng không phát hiện trường hợp job kỳ vọng 10 replica mà chỉ còn 8. Với bài toán replica count, cần một nguồn số lượng kỳ vọng hoặc metric inventory độc lập và so sánh với số target được discovery/active.

**Lưu ý:** nếu bạn chủ động drop toàn bộ target của job, một alert `absent(up{job="checkout-api"})` sẽ có thể kích hoạt — vì job không còn `up`. Cần phân biệt thay đổi được lên kế hoạch với sự cố mất dịch vụ.

## 10. Kiểm chứng bằng các metric về scrape

Prometheus tự sinh các metric dùng để xác minh hiệu quả lọc:

| Metric | Ý nghĩa |
| --- | --- |
| `up` | Lần scrape gần nhất của target active thành công (`1`) hay thất bại (`0`) |
| `scrape_duration_seconds` | Thời gian thực hiện scrape |
| `scrape_samples_scraped` | Số mẫu đọc từ endpoint trong lần scrape, trước metric relabeling |
| `scrape_samples_post_metric_relabeling` | Số mẫu còn lại sau metric relabeling |
| `scrape_series_added` | Ước lượng số series mới trong lần scrape, hữu ích khi xét churn |

### 10.1. So sánh số sample trước/sau

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

Nếu metric relabeling bỏ nhiều mẫu, giá trị **post** thường thấp hơn **scraped**. Tỷ lệ được giữ (khi mẫu số > 0):

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
/
scrape_samples_scraped{job="checkout-api"}
```

Đây là tỷ lệ mẫu **còn sau lọc**, không phải tỷ lệ request nghiệp vụ thành công và cũng không phải phần trăm tiết kiệm băng thông HTTP scrape.

### 10.2. Đọc đúng ý nghĩa số sample

Nếu một target đã bị drop trước scrape, nó **không có** các series scrape metrics hiện hành của target ấy. Việc không có `scrape_samples_scraped` không có nghĩa số mẫu scrape bằng `0`; đơn giản là Prometheus không thực hiện scrape tới target.

Nếu target active và trả endpoint trống hợp lệ, số sample có thể rất thấp trong khi `up=1`. Phải xem cả Targets và HTTP endpoint để hiểu.

### 10.3. Cảnh báo bộ lọc metric quá mạnh

Ví dụ một job phải xuất nhiều metric nhưng chỉ còn gần như không có sample:

```promql
(
  scrape_samples_post_metric_relabeling{job="checkout-api"}
  /
  scrape_samples_scraped{job="checkout-api"}
) < 0.05
```

Đây là điều kiện **minh họa**, không phải threshold chung cho mọi job. Một job được thiết kế chỉ giữ vài metric có thể có tỷ lệ thấp hợp lệ. Trong production, đặt ngưỡng theo baseline đo được và bổ sung kiểm tra target/metric thiết yếu.

## 11. sample_limit, body_size_limit và điều kiện scrape thất bại

Một số người nhầm rằng chỉ cần có `metric_relabel_configs` là bất kỳ scrape lớn nào cũng sẽ rẻ hoặc chắc chắn thành công. Thực tế, các giới hạn có vị trí kiểm tra khác nhau.

### 11.1. sample_limit áp dụng sau metric relabeling

```yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 5000
    static_configs:
      - targets: ["checkout.internal:8080"]

    metric_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "debug_.*"
```

`sample_limit` kiểm tra số sample **còn lại sau metric relabeling**. Nếu vẫn vượt giới hạn, **toàn bộ scrape được coi là thất bại** theo hành vi cấu hình của Prometheus. `up` có thể bằng `0` dù exporter trả HTTP thành công, vì scrape không đáp ứng điều kiện nhập dữ liệu.

Giả sử:

- Exporter trả 6.000 mẫu.
- Quy tắc drop loại 1.500 mẫu.
- Còn 4.500 mẫu sau metric relabeling.
- Nếu không có lỗi khác, ngưỡng `sample_limit: 5000` không bị vượt do mẫu còn lại.

Nhưng exporter vẫn đã tạo, truyền và Prometheus đã tiếp nhận payload của **6.000 mẫu** trước bước lọc này.

### 11.2. body_size_limit kiểm tra kích thước phản hồi

Nếu `body_size_limit` bị vượt trong lúc nhận HTTP response, scrape có thể thất bại **trước khi metric relabeling có cơ hội loại mẫu**. Điều tương tự áp dụng với nhiều lỗi network, timeout hoặc parsing.

Vì thế, metric relabeling **không chữa được** một exporter trả response quá lớn, chậm tạo dữ liệu hoặc không thể truy cập.

### 11.3. target_limit và sample_limit không giống nhau

| Giới hạn | Đối tượng | Tác dụng |
| --- | --- | --- |
| `target_limit` | Số target được chấp nhận sau target relabeling của job | Chặn tình huống job discovery quá nhiều target |
| `sample_limit` | Số sample sau metric relabeling trong một scrape | Chặn một lần scrape ingest quá nhiều mẫu |
| `body_size_limit` | Kích thước response scrape chưa nén | Chặn payload quá lớn |
| `label_limit` | Số nhãn trên mỗi sample sau metric relabeling | Chặn labelset có quá nhiều nhãn |

Mức hỗ trợ chi tiết và hành vi khi vượt giới hạn cần được xác minh với phiên bản Prometheus vận hành. Các giới hạn là **hàng rào bảo vệ**, không thay thế việc thiết kế instrumentation, discovery và nhãn tốt.

## 12. Hệ quả với histogram và các metric family

Một classic histogram thường xuất nhiều series có cùng tên gốc:

```text
http_request_duration_seconds_bucket{le="0.1"} ...
http_request_duration_seconds_bucket{le="0.3"} ...
http_request_duration_seconds_bucket{le="+Inf"} ...
http_request_duration_seconds_sum ...
http_request_duration_seconds_count ...
```

Ví dụ quy tắc:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    action: drop
    regex: ".*_bucket"
```

sẽ bỏ các bucket series, nhưng có thể vẫn giữ `_sum` và `_count`. Điều đó khiến truy vấn p95 cho classic histogram không còn đủ bucket đầu vào:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Nếu metric `_bucket` đã bị drop, query không còn dữ liệu phân phối để tính quantile từ classic histogram. Trong khi đó, trung bình từ `_sum / _count` vẫn có thể tính được nếu hai series đó còn tồn tại.

### 12.1. Không xóa một số bucket rồi mong p99 chính xác như cũ

Nếu chỉ giữ bucket `le="+Inf"` hoặc vài bucket rất thưa, khả năng ước lượng quantile giảm rõ rệt. Nếu cần giảm series histogram, tốt hơn nên thiết kế lại bucket ở **instrumentation** theo ngưỡng SLO và độ phân giải thực sự cần thiết, hoặc cân nhắc native histogram khi đường dữ liệu hỗ trợ.

### 12.2. Không dùng labeldrop để gộp phân phối

Ví dụ:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: instance
```

Nếu áp dụng tùy tiện, nhiều series từ các instance khác nhau có thể bị biến thành **cùng một tên metric và labelset** nhưng xuất hiện trong các lần scrape giống nhau. Đây **không phải phép cộng counter hay histogram**; nó có thể tạo trùng mẫu và làm sai định danh series.

Cách tổng hợp đúng thường nằm trong PromQL:

```promql
sum by (job, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

Phép tính `sum` diễn ra sau khi từng series nguồn đã được lưu đúng danh tính của nó. Không dùng metric relabeling để thực hiện phép toán tổng hợp mà nó không được thiết kế để thực hiện.

## 13. Trường hợp dữ liệu nhạy cảm và nhãn cardinality cao

Giả sử exporter phát metric:

```text
http_request_debug_total{
  request_id="req-9f1a",
  user_id="user-4201",
  url="/orders/429?token=example"
} 1
```

Dùng metric relabeling drop toàn bộ metric này có thể giảm nguy cơ **lưu dữ liệu trên Prometheus/remote storage**, nhưng:

- Exporter **đã tạo** các metric đó và có thể giữ labelset trong bộ nhớ.
- HTTP `/metrics` **vẫn có thể xuất** dữ liệu nhạy cảm.
- Dữ liệu đã có thể đi qua kết nối và những thành phần giám sát endpoint trước khi Prometheus lọc.
- Cardinality của exporter không được giải quyết.
- Các bản ghi lịch sử đã ingest trước khi thay đổi không biến mất tự động khỏi TSDB.

Giải pháp bền vững là **không tạo metric với `request_id`/`user_id`/URL thô ngay từ instrumentation**. Dùng route template có tập giá trị hữu hạn; giữ chi tiết request trong logs/traces với chính sách quyền truy cập và lưu trữ phù hợp.

Nếu muốn giảm rủi ro tạm thời, có thể drop cả metric debug theo tên ở bước metric relabeling và ưu tiên sửa tại nguồn. Nhưng tuyệt đối không coi metric relabeling là cơ chế che dữ liệu bí mật cho endpoint đã được công bố trên mạng.

### 13.1. Không drop target chỉ để ẩn một metric

Nếu endpoint production vẫn cung cấp các metric thiết yếu cho SLO, drop cả target sẽ mất **tất cả dữ liệu** của target đó, kể cả `up`. Nếu chỉ có một metric debug không phù hợp, metric relabeling có thể làm giảm dữ liệu lưu trữ trong ngắn hạn mà vẫn giữ các metric cần giám sát.

Ngược lại, khi toàn bộ một môi trường hoặc namespace không thuộc phạm vi Prometheus hiện tại, dùng target relabeling là lựa chọn đúng để không scrape những endpoint đó.

## 14. Thực hành đối chứng: ba job trên một Prometheus local

Bài lab dùng **chính endpoint metrics của Prometheus** tại `127.0.0.1:9090/metrics` để quan sát hai cơ chế. Không cần exporter bên ngoài.

Thiết kế:

- **Job `self-baseline`:** scrape self-metrics bình thường.
- **Job `self-target-dropped`:** phát hiện target nhưng loại nó ở target relabeling.
- **Job `self-sample-filtered`:** scrape self-metrics nhưng bỏ `go_*` và `process_*` trước ingest.

Ba job dùng tên riêng nên các series `job` không bị lẫn. Hai job đầu và cuối thực sự scrape cùng endpoint; cách này chỉ dùng cho thí nghiệm, không phải khuyến nghị tạo nhiều scrape trùng trong production.

### 14.1. Cấu hình prometheus.yml hoàn chỉnh

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  # A. Baseline: giữ target và giữ metric.
  - job_name: self-baseline
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          environment: production

  # B. Discovery thấy target, nhưng relabel loại trước HTTP.
  - job_name: self-target-dropped
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          environment: staging
    relabel_configs:
      - source_labels: [environment]
        action: keep
        regex: production

  # C. Vẫn scrape, nhưng không ingest go_*/process_*.
  - job_name: self-sample-filtered
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          environment: production
    metric_relabel_configs:
      - source_labels: [__name__]
        action: drop
        regex: "(go_.*|process_.*)"
```

Với job B, target có `environment="staging"`, không khớp `keep production` nên bị loại trước khi scrape. Job C không có target relabeling, vẫn scrape và drop mẫu theo tên metric.

**Lưu ý:** nếu Prometheus đang chạy production hoặc đã có một tệp config khác, đừng ghi đè trực tiếp. Chỉ dùng cấu hình này trong môi trường lab do bạn kiểm soát, rồi khôi phục cấu hình đã được quản lý sau thử nghiệm.

### 14.2. Kiểm tra và khởi chạy

Trên máy có binary `prometheus` và `promtool` trong `PATH`:

```bash
promtool check config ./prometheus.yml
```

Nếu chạy từ thư mục binary giải nén:

```bash
./promtool check config ./prometheus.yml
```

Cách khởi chạy local minh họa:

```bash
./prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090
```

Nếu Prometheus lab đang chạy, dùng cơ chế reload hoặc restart phù hợp; kiểm tra config trước khi áp dụng và xác minh log load thành công. Không chạy hai tiến trình ghi chung một thư mục TSDB.

Đợi qua một vài lần scrape 15 giây trước khi đánh giá. Nếu đang vận hành dưới container/VM, `127.0.0.1` là loopback trong ngữ cảnh mạng của tiến trình Prometheus, nên xác minh địa chỉ đúng với môi trường của bạn.

### 14.3. Kiểm tra Targets và dropped targets

Trong Prometheus UI, xem **Status → Targets** và **Service Discovery** (tên vị trí có thể thay đổi theo phiên bản).

Dự kiến:

| Job | Trạng thái target | Có HTTP scrape? | Có `up`? |
| --- | --- | --- | --- |
| `self-baseline` | Active, có thể UP | Có | Có |
| `self-target-dropped` | Discovered rồi dropped | **Không** | **Không** |
| `self-sample-filtered` | Active, có thể UP | Có | Có |

Nếu dropped target không hiện chi tiết trên UI, xem khả năng giới hạn danh sách dropped targets và API; đừng kết luận filter không hoạt động chỉ vì UI không lưu các đối tượng đã bị loại lâu dài.

### 14.4. Truy vấn up của ba job

```promql
up{job=~"self-baseline|self-target-dropped|self-sample-filtered"}
```

Nếu self-scrape thành công, kỳ vọng có series cho `self-baseline` và `self-sample-filtered` bằng `1`, **không có series cho `self-target-dropped`**.

Một truy vấn dùng `absent` để xác nhận job B không có `up` hiện hành:

```promql
absent(up{job="self-target-dropped"})
```

Kết quả này đúng với thiết kế lab, nhưng trong hệ thống thật cần biết trước job nào **được kỳ vọng phải xuất hiện** mới kết luận là sự cố.

### 14.5. So sánh sự tồn tại của metric runtime

Giả sử phiên bản Prometheus đang chạy xuất metric Go runtime như `go_goroutines`. Truy vấn:

```promql
go_goroutines{job="self-baseline"}
```

```promql
go_goroutines{job="self-sample-filtered"}
```

Kỳ vọng:

- Baseline: metric `go_goroutines` hiện diện nếu self-endpoint có xuất.
- Sample-filtered: không hiện diện vì `regex: "(go_.*|process_.*)"` đã drop nó.
- Cả hai job vẫn có `up` vì vẫn scrape.

Nếu tên metric runtime thay đổi trong phiên bản bạn đang dùng, xem endpoint `/metrics` để chọn một tên thật sự có trong payload và khớp regex; không kết luận lỗi chỉ từ một tên metric vốn không được xuất.

### 14.6. So sánh số sample bị loại

```promql
scrape_samples_scraped{
  job=~"self-baseline|self-sample-filtered"
}
```

```promql
scrape_samples_post_metric_relabeling{
  job=~"self-baseline|self-sample-filtered"
}
```

Đối với `self-sample-filtered`, số sample **post** thường thấp hơn số `scraped` vì đã loại những metric có prefix `go_` và `process_`. Với `self-baseline`, hai số thường gần bằng nhau nếu không có rule lọc và scrape hợp lệ.

Số mẫu có thể thay đổi giữa các lần scrape do metric phiên bản hoặc runtime khác nhau. Mục tiêu của lab là so sánh **cơ chế trước/sau** trên cùng một job, không phải yêu cầu hai job có con số tuyệt đối giống nhau.

### 14.7. Thử nghiệm đối chứng bổ sung

Trong môi trường lab, thực hiện lần lượt:

1. Đổi environment của job `self-target-dropped` từ `staging` sang `production`, reload. Target B xuất hiện active và có `up` sau scrape.
2. Đưa `environment` về `staging`, reload. Target B lại bị drop; kiểm tra `up` không còn hiện hành sau cơ chế staleness.
3. Tạm bỏ rule `metric_relabel_configs` của job C và reload. Các metric `go_*` có thể bắt đầu được ingest ở job C từ những lần scrape tiếp theo.
4. Khôi phục rule drop và kiểm tra `scrape_samples_post_metric_relabeling` giảm tương ứng.
5. Dọn lab hoặc khôi phục cấu hình được quản lý, không để nhiều job trùng scrape self trong môi trường vận hành lâu dài.

Dữ liệu lịch sử đã lưu không bị tự xóa ngay khi thay đổi rule. Sau khi một metric ngừng được ingest, những series cũ có thể còn trong range queries và dữ liệu lịch sử theo retention, dù không còn hiện diện trong instant query hiện tại.

## 15. Công cụ kiểm tra: từ Service Discovery đến TSDB

### 15.1. promtool check config

```bash
promtool check config /etc/prometheus/prometheus.yml
```

`promtool` kiểm tra cú pháp và cấu hình; **không đảm bảo** nguồn discovery có metadata thực tế khớp regex hay endpoint scrape thành công. Sau khi reload, luôn kiểm tra trạng thái runtime.

### 15.2. HTTP API Targets

```bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
```

API có thể cung cấp `activeTargets`, `droppedTargets`, `discoveredLabels`, `labels`, `scrapeUrl` và `lastError` theo đối tượng và phiên bản Prometheus. Dùng để xác định:

- Target bị loại do bộ lọc nào về mặt logic.
- Target còn active có URL scrape và nhãn đúng không.
- Target vẫn active nhưng scrape lỗi ở tầng HTTP hay không.

### 15.3. PromQL cho mục tiêu lưu trữ

```promql
count by (job) (up)
```

```promql
count by (job) (scrape_samples_scraped)
```

```promql
sum by (job) (scrape_samples_post_metric_relabeling)
```

```promql
prometheus_tsdb_head_series
```

`count by(job)(up)` cho biết số series `up` của target đang hiện diện, bao gồm cả target `up=0`. Nó **không** biết bao nhiêu target đã bị drop trước scrape hoặc bao nhiêu replica được kỳ vọng phải tồn tại.

Metric `prometheus_tsdb_head_series` hữu ích để nhìn tổng số series trong TSDB head, nhưng thay đổi của nó còn bị ảnh hưởng bởi nhiều job/metric khác. Muốn quy trách nhiệm cho một bộ lọc, cần cùng lúc đối chiếu log thay đổi, Targets và số mẫu post-metric-relabeling.

## 16. Các anti-pattern và sự cố thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Hướng khắc phục |
| --- | --- | --- |
| Muốn bỏ staging nhưng vẫn thấy target staging | Dùng `metric_relabel_configs` lọc env; target vẫn active | Dùng `relabel_configs` ở giai đoạn trước scrape |
| Không còn `up` cho một target | Target bị drop khỏi discovery/relabeling hoặc đã biến mất | Kiểm tra active/dropped targets; không giả định `up=0` |
| `up=1` nhưng không thấy metric nghiệp vụ | Metric relabeling quá rộng hoặc metric không còn được exporter xuất | Kiểm tra `metric_relabel_configs`, `/metrics`, scrape samples post |
| Có nhiều `up` nhưng TSDB vẫn rất lớn | Metrics chứa high-cardinality labels hoặc nhiều samples mỗi target | Sửa instrumentation, lọc metric không cần thiết và xem cardinality |
| Metric relabeling không giảm traffic HTTP | Nó chạy sau scrape | Drop target trước scrape nếu endpoint không cần |
| `keep` theo `__name__` trong target relabeling không tác dụng | Chưa có tên metric trước scrape | Chuyển sang metric relabeling |
| `keep` theo `__meta_kubernetes_namespace` trong metric relabeling làm mất dữ liệu | Metadata discovery đã bị loại | Lọc ở target stage hoặc copy sang nhãn thường |
| Classic histogram không tính được p95 | `_bucket` bị drop hoặc lọc quá nhiều bucket | Giữ các series histogram cần thiết hoặc sửa bucket tại nguồn |
| Dữ liệu bị trùng hoặc sai sau `labeldrop` | Nhiều series khác nhau bị ép cùng labelset | Tránh xóa nhãn định danh; gộp bằng PromQL `sum by` |
| `sample_limit` vượt dù đã drop một số metrics | Sau lọc vẫn còn quá nhiều sample | Đo số sample post, tăng hiệu quả lọc hoặc sửa exporter |
| Endpoint `/metrics` vẫn quá lớn | Metric relabeling không thay payload exporter tạo | Giảm số metric/labelset từ nguồn; lọc target nếu không cần |
| Alert `up==0` không báo thiếu cả service | Target đã mất khỏi discovery, không có `up` | Theo dõi hiện diện và số lượng target kỳ vọng |
| Sau khi đổi bộ lọc, Grafana còn điểm dữ liệu cũ | Lịch sử TSDB vẫn còn trong retention | Phân biệt instant query và range query, xem thời điểm thay đổi |
| Cấu hình YAML hợp lệ nhưng lọc sai | Regex, nhãn nguồn hoặc thứ tự quy tắc không phù hợp metadata thực | Đối chiếu `discoveredLabels`, tên metric và kết quả thực tế |

### 16.1. Quy trình chẩn đoán đúng tầng

1. **Discovery:** đối tượng target có được Prometheus tìm thấy không?
2. **Target relabeling:** target active hay dropped? `__meta_*` và regex có đúng không?
3. **HTTP scrape:** target active có `up=1` hay `up=0`? URL/path/auth/TLS đúng không?
4. **Metric parse:** exporter trả những metric nào? `scrape_samples_scraped` có bao nhiêu?
5. **Metric relabeling:** `scrape_samples_post_metric_relabeling` còn bao nhiêu? Quy tắc `__name__`/label có quá rộng không?
6. **Ingest/limits:** scrape có bị `sample_limit`, body size hoặc lỗi dữ liệu từ chối không?
7. **PromQL/TSDB:** series cần thiết có tồn tại đúng tên và labelset trong instant/range query không?
8. **Dashboard/rules:** recording/alerting rules có phụ thuộc series vừa bị loại không? Mục tiêu giám sát có bị thay đổi không?

Nếu đã loại target ở bước 2, không nên tiếp tục suy lỗi “metric không được ingest” ở bước 5: ngay từ đầu đã không có HTTP scrape.

## 17. Ma trận lựa chọn theo tình huống thực tế

| Yêu cầu | Chọn cơ chế | Vì sao |
| --- | --- | --- |
| Không scrape bất kỳ Pod nào ngoài production | `relabel_configs` hoặc thu hẹp discovery từ nguồn | Giảm HTTP, ingest; không tạo `up` cho target ngoài phạm vi |
| Chỉ giữ các namespace commerce, payments | Giới hạn namespace SD, rồi target relabel nếu cần | Tránh discovery/scrape ngoài phạm vi |
| Bỏ riêng `debug_request_details_total` nhưng giữ metrics còn lại | `metric_relabel_configs` | Vẫn theo dõi target và các metric cần thiết |
| Bỏ một số route health-check khỏi thống kê HTTP | `metric_relabel_configs` hoặc sửa instrumentation | Giữ target, loại đúng samples của route không cần |
| Không lấy dữ liệu từ endpoint có access policy khác | **Giới hạn discovery và quyền truy cập**, không chỉ relabel | Relabel không phải cơ chế xác thực/phân quyền |
| Endpoint quá chậm vì xuất hàng triệu series | Sửa instrumentation; cân nhắc bỏ target nếu không cần | Metric relabeling không giảm CPU tạo payload và chi phí scrape |
| Cần giữ `up` nhưng không muốn lưu nhiều metric runtime | Metric relabeling whitelist/drop có chủ đích | Tín hiệu scrape tự sinh vẫn còn |
| Muốn giảm series bằng cách bỏ `instance` | Không dùng `labeldrop` để gộp | Có nguy cơ va chạm series; tổng hợp bằng PromQL |
| Muốn alert khi replica biến mất khỏi discovery | Inventory/expected targets + alert hiện diện | `up==0` chỉ báo target active scrape lỗi |
| Muốn giảm chi phí dài hạn cho remote storage | Cân nhắc cả hai, tùy đích cần và sample cần | Target filtering giảm toàn bộ scrape; metric filtering giảm ingestion chọn lọc |

Một hệ thống thực tế có thể dùng **cả hai**:

- Target relabeling để chỉ giữ các đối tượng cần giám sát.
- Metric relabeling để bỏ một số metric không cần thiết từ những target được giữ.
- Instrumentation design để tránh metric cardinality cao ngay tại nguồn.
- Recording rules và PromQL để tổng hợp chính xác khi cần, thay vì làm mất nhãn định danh bằng `labeldrop`.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Bạn muốn bỏ toàn bộ namespace `staging` ra khỏi phạm vi Prometheus hiện tại. Chọn target hay metric relabeling?

*Đáp án:* Target relabeling, hoặc giới hạn phạm vi ngay ở nguồn service discovery. Không scrape target sẽ tiết kiệm HTTP và CPU ingest tốt hơn là scrape xong mới bỏ mẫu.

**Câu 2.** Một target được scrape HTTP thành công và metric relabeling drop mọi mẫu `http_.*`. `up` có còn không?

*Đáp án:* Có; `up` là metric tự sinh cho lần scrape, không chịu `metric_relabel_configs` của exporter samples. Mặt khác, không còn dữ liệu `http_*` từ job đó nếu bị drop toàn bộ.

**Câu 3.** Một target bị `relabel_configs` loại. `up{instance="target"}` bằng `0` hay không có series?

*Đáp án:* Không có series `up` hiện hành do job đó tạo cho target đã drop. `0` biểu thị target active nhưng scrape thất bại; không phải target bị drop.

**Câu 4.** Bạn viết quy tắc trong `relabel_configs`:

```yaml
- source_labels: [__name__]
  action: drop
  regex: "go_.*"
```

Vì sao nó không loại được metric Go runtime?

*Đáp án:* Trước HTTP scrape chưa tồn tại sample để có `__name__`. Chuyển quy tắc vào `metric_relabel_configs`.

**Câu 5.** Một endpoint trả 10.000 sample nhưng chỉ giữ 2.000 sample sau metric relabeling. Với `sample_limit: 5000`, ngưỡng này có bị vượt không? Endpoint đã phải gửi bao nhiêu sample?

*Đáp án:* Theo điều kiện đếm sau metric relabeling, 2.000 không vượt 5.000; exporter vẫn đã tạo và gửi payload chứa 10.000 mẫu.

**Câu 6.** Vì sao xóa nhãn `instance` bằng `labeldrop` không tương đương `sum without(instance)` trong PromQL?

*Đáp án:* `labeldrop` làm đổi định danh series và có thể gây va chạm sample; `sum` thực hiện phép tổng hợp số học trên các series khác nhau đã được lưu, với ngữ nghĩa riêng.

**Câu 7.** Mục tiêu là dashboard p95 từ classic histogram. Bạn có nên drop toàn bộ `*_bucket` để giảm TSDB không?

*Đáp án:* Không nếu vẫn muốn p95 theo `histogram_quantile` từ classic histogram. Phải giữ các bucket cần thiết hoặc thiết kế lại bucket tại instrumentation.

**Câu 8.** Nếu muốn giảm network scrape mà vẫn discovery rất nhiều target, chỉ metric relabeling có giúp không?

*Đáp án:* Không. Vì nó chạy sau HTTP scrape. Cần target relabeling, thu hẹp SD hoặc tối ưu endpoint.

## 19. Tổng kết

- **Target relabeling (`relabel_configs`) chạy trước scrape:** lọc **target**, tiết kiệm kết nối và dữ liệu scrape của target bị loại. Target bị drop không tự có `up=0`.
- **Metric relabeling (`metric_relabel_configs`) chạy sau scrape, trước ingest:** lọc **samples**, giảm dữ liệu được lưu nhưng không giảm tải tạo/truyền/parse HTTP response ban đầu.
- Hai loại dùng cùng các action như `keep`, `drop`, nhưng **đọc labelset ở hai giai đoạn khác nhau**. Metadata `__meta_*` chỉ khả dụng trước scrape; `__name__` của metric chỉ có khi đã nhận sample.
- `up` và các metric scrape tự sinh **không được xử lý như các sample exporter thông thường** bởi metric relabeling.
- Dùng `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling` để đo số sample trước/sau lọc metric; dùng Targets/Service Discovery để xác nhận target bị giữ hay bị loại.
- `sample_limit` được kiểm tra **sau metric relabeling**; `body_size_limit`, timeout và lỗi parse có thể xảy ra trước khi bước lọc mẫu có ích.
- Không giải quyết cardinality tại exporter bằng cách chỉ drop sample sau scrape. Sửa instrumentation để không tạo nhãn động `user_id`, `request_id` và URL thô.
- Không dùng `labeldrop` như phép tổng hợp. Muốn gộp counter/histogram qua replica, hãy dùng PromQL hoặc recording rule có ngữ nghĩa tính toán rõ ràng.
- Lựa chọn nên dựa trên nhu cầu: **không cần endpoint → target filter; cần endpoint nhưng bỏ một vài metric → metric filter**.

### Tài liệu tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cấu hình `scrape_configs`, `relabel_configs`, `metric_relabel_configs`, `sample_limit` và `target_limit`.
- [Prometheus — Relabel config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): các action `keep`, `drop`, `replace`, `labeldrop` và hành vi regex.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): nhãn `job`, `instance` và các metric scrape như `up`, `scrape_samples_scraped`.
- [Prometheus — HTTP API: Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): active targets, dropped targets và discovered labels.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): thiết kế metric và tránh các nhãn cardinality cao.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): dữ liệu bucket/sum/count và truy vấn phân phối.
