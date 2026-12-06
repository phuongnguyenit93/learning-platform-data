# Bố cục `prometheus.yml` và ý nghĩa của các khối cấu hình chính

## Mục tiêu và bối cảnh

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, việc vận hành Prometheus bắt đầu từ hiểu **server được cấu hình để thu thập, lưu và sử dụng metrics như thế nào**. File `prometheus.yml` là điểm nối giữa các thành phần: scrape, service discovery, target/metric relabeling, PromQL, recording/alerting rules, Alertmanager và các hệ thống lưu trữ từ xa. Cấu hình hợp lý giúp theo dõi metrics ổn định, kiểm soát cardinality và hạn chế sự cố khi quy mô hạ tầng tăng.

Bài này thuộc chương **Cấu hình**, tập trung vào câu hỏi: **Một file `prometheus.yml` được tổ chức ra sao và mỗi khối có chức năng gì?** Sau khi học, bạn có thể:

1. Đọc và giải thích các khối top-level phổ biến trong `prometheus.yml`.
2. Viết cấu hình scrape tĩnh tối thiểu, hiểu cách cấu hình toàn cục được ghi đè ở từng job.
3. Phân biệt khám phá target, `relabel_configs` và `metric_relabel_configs`.
4. Kết nối rules, Alertmanager, remote storage với luồng dữ liệu Prometheus.
5. Xác thực, reload, kiểm tra hiệu lực và chẩn đoán lỗi cấu hình an toàn.

> **Phạm vi:** `prometheus.yml` là **cấu hình Prometheus server**. Nó không phải file cấu hình **Alertmanager** (`alertmanager.yml`), không phải file chứa **recording/alerting rules** và cũng không phải nơi đặt mọi tham số khi khởi chạy server. Các tệp và tham số này liên hệ với nhau nhưng có trách nhiệm khác nhau.

## 1. Bức tranh tổng thể của `prometheus.yml`

Prometheus là hệ thống giám sát dựa trên dữ liệu chuỗi thời gian. Mỗi lần scrape, nó lấy các mẫu metrics từ endpoint của ứng dụng hoặc exporter, gắn nhãn, ghi vào TSDB và dùng PromQL để truy vấn/đánh giá rules. File cấu hình server chỉ định **đích thu thập, chu kỳ và cách kết nối các phần đó**.

```mermaid
flowchart LR
    C["prometheus.yml"] --> G["global"]
    C --> S["scrape_configs"]
    C --> R["rule_files"]
    C --> A["alerting"]
    C --> W["remote_write / remote_read (tùy chọn)"]
    S --> SD["static / service discovery"]
    SD --> TL["target relabeling"]
    TL --> SCR["Scrape /metrics"]
    SCR --> ML["metric relabeling"]
    ML --> TSDB[("Local TSDB")]
    TSDB --> Q["PromQL / Grafana"]
    TSDB --> RULE["Rule evaluation"]
    R --> RULE
    RULE --> A
    A --> AM["Alertmanager"]
    TSDB --> W
```

Các khối quan trọng trong tài liệu này:

| Khối/cấu hình | Tác dụng chính | Câu hỏi được trả lời |
|---|---|---|
| `global` | Thiết lập mặc định dùng chung cho việc scrape, đánh giá rules và các nhãn bên ngoài | *Mặc định scrape và evaluate bao lâu một lần?* |
| `scrape_configs` | Khai báo các **job**, target, đường dẫn metrics, discovery và relabeling | *Prometheus lấy số liệu từ đâu, bằng cách nào?* |
| `rule_files` | Chỉ tới những file định nghĩa recording/alerting rules | *Prometheus cần tải và đánh giá những rule nào?* |
| `alerting` | Cấu hình kết nối từ Prometheus tới một hoặc nhiều Alertmanager | *Alert đã firing được gửi đến đâu?* |
| `remote_write` | Gửi các mẫu dữ liệu ra backend tương thích bằng cơ chế remote write | *Metrics có được chuyển tới kho lưu trữ bên ngoài không?* |
| `remote_read` | Đọc dữ liệu từ backend hỗ trợ remote read khi truy vấn | *Prometheus có thể lấy thêm dữ liệu truy vấn từ đâu?* |

Đây là các khối phổ biến, **không phải toàn bộ schema** của mọi phiên bản Prometheus. Cấu hình hỗ trợ những khối khác tùy phiên bản và tính năng bật lên; khi triển khai cần kiểm tra tài liệu ứng với **phiên bản Prometheus đang chạy**.

## 2. Một cấu hình hoàn chỉnh để đọc và thực hành

Ví dụ bên dưới minh họa server Prometheus giám sát chính nó và hai instance của dịch vụ `checkout`, đồng thời tải rules và gửi cảnh báo tới Alertmanager.

```yaml
# /etc/prometheus/prometheus.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: lab-vn

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - localhost:9090

  - job_name: checkout
    scheme: http
    metrics_path: /metrics
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
          environment: lab
```

**Điều kiện để ví dụ hoạt động:** Prometheus phải phân giải/truy cập được `checkout-1:8080`, `checkout-2:8080` và `alertmanager:9093` từ chính môi trường chạy của nó. Endpoint `/metrics` của mỗi ứng dụng phải phục vụ định dạng mà Prometheus hiểu. Nếu không chạy Alertmanager hoặc chưa có file rules, có thể **tạm bỏ** hai khối `alerting` và `rule_files` khi thực hành scrape cơ bản. Những hostname trên chỉ là tên minh họa, không phải địa chỉ đã tồn tại.

Các dấu hiệu dễ nhận ra khi đọc YAML:

- **Thụt lề quyết định cấu trúc**: `static_configs` thuộc một phần tử của `scrape_configs`, còn `targets` thuộc một phần tử của `static_configs`.
- Dấu `-` tạo **phần tử mảng**: có thể có nhiều job trong `scrape_configs`, nhiều target trong `targets` và nhiều file trong `rule_files`.
- `job_name` là định danh cấu hình thu thập; thông thường nó trở thành nhãn `job` trên các chuỗi của job đó.
- Mỗi địa chỉ target thường được biểu diễn bằng nhãn `instance`, ví dụ `instance="checkout-1:8080"`.
- `external_labels` phục vụ định danh Prometheus khi giao tiếp bên ngoài, **không phải** quy tắc tự động gắn `cluster` vào mọi series đọc từ local TSDB.

## 3. Khối `global`: các mặc định chung

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prometheus-a
```

| Trường | Ý nghĩa | Tác động vận hành |
|---|---|---|
| `scrape_interval` | Khoảng thời gian mặc định giữa các lần scrape của một target | Scrape nhanh hơn giúp tăng độ phân giải thời gian, đồng thời tăng số mẫu và chi phí ingest. |
| `scrape_timeout` | Thời gian tối đa chờ phản hồi cho một lần scrape | Timeout quá ngắn dễ gây `up=0` với endpoint chậm; không được lớn hơn scrape interval hiệu lực. |
| `evaluation_interval` | Chu kỳ mặc định Prometheus đánh giá recording/alerting rules | Ảnh hưởng độ trễ nhận diện điều kiện và lượng công việc rule engine. |
| `external_labels` | Các nhãn nhận diện server/cụm khi gửi dữ liệu hoặc alerts ra ngoài | Giúp phân biệt cluster/replica ở remote storage, federation hay đường đi cảnh báo. |

Hai cơ chế có lịch riêng: **scrape** lấy mẫu mới, còn **evaluation** thực hiện biểu thức PromQL trên những mẫu đang có. Đặt cả hai bằng 15 giây không có nghĩa mỗi lần đánh giá rule luôn trùng chính xác với một lần scrape.

### 3.1. Quy tắc kế thừa và ghi đè

Một `scrape_config` có thể ghi đè các thiết lập mặc định phù hợp của `global`, đặc biệt `scrape_interval` và `scrape_timeout`:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: fast-api
    scrape_interval: 5s
    scrape_timeout: 3s
    static_configs:
      - targets: ["api:8080"]

  - job_name: slow-exporter
    static_configs:
      - targets: ["exporter:9100"]
```

Trong ví dụ này, `fast-api` dùng **5s/3s**; `slow-exporter` dùng mặc định toàn cục **30s/10s**. Mỗi job vẫn có tập target và các tùy chọn riêng. Cần bảo đảm timeout của một job không vượt interval có hiệu lực. Những giá trị quá thấp thường tăng tải lên endpoint, Prometheus, mạng, đĩa và khiến công việc thu thập chồng chéo khi endpoint phản hồi chậm.

### 3.2. `external_labels` có phải label của tất cả metrics không?

Không. `external_labels` được dùng khi Prometheus giao tiếp với các hệ thống bên ngoài ở những luồng thích hợp, chẳng hạn remote write và alerts. Với hai replica HA, thường đặt cùng nhãn nhận diện cụm, nhưng khác nhãn replica:

```yaml
# Prometheus A
global:
  external_labels:
    cluster: production-vn
    replica: prometheus-a
```

Trên Prometheus B, dùng `replica: prometheus-b`. Hai máy vẫn có **TSDB cục bộ độc lập**; nhãn replica giúp backend bên ngoài nhận biết nguồn và có thể cấu hình dedup đúng cách. Chỉ thêm `external_labels` không tự tạo HA, đồng bộ dữ liệu hoặc failover truy vấn.

## 4. Khối `scrape_configs`: định nghĩa công việc thu thập

Mỗi mục trong `scrape_configs` là một **scrape job**. Nó mô tả cách tìm target, kết nối đến endpoint, cách thao tác với nhãn và những giới hạn có thể áp dụng khi ingest. Một job có thể gồm nhiều target, và Prometheus scrape từng target theo lịch của job.

```yaml
scrape_configs:
  - job_name: payments
    scheme: https
    metrics_path: /internal/metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - payments-1.internal:8443
          - payments-2.internal:8443
        labels:
          team: payments
          environment: staging
```

| Thuộc tính | Công dụng |
|---|---|
| `job_name` | Đặt tên job; mỗi tên job trong cấu hình phải định danh được job riêng. |
| `scheme` | Chọn `http` hoặc `https` khi truy cập endpoint. |
| `metrics_path` | Chọn đường dẫn endpoint, thường là `/metrics`. |
| `params` | Cung cấp query parameters nếu exporter cần tham số HTTP. |
| `static_configs` | Liệt kê target tĩnh và các nhãn gắn cho nhóm target. |
| `file_sd_configs`, `kubernetes_sd_configs`, ... | Khai báo các cơ chế **service discovery** ngoài danh sách tĩnh. |
| `relabel_configs` | Xử lý nhãn **target trước scrape**: chọn/bỏ target, sửa `__address__` hoặc gắn nhãn. |
| `metric_relabel_configs` | Xử lý các mẫu metrics **sau scrape, trước ingest**: đổi/bỏ nhãn hoặc bỏ mẫu. |
| `sample_limit`, `label_limit`, ... | Giới hạn lượng dữ liệu hoặc nhãn theo target khi cần bảo vệ tài nguyên. |

Nếu có `params`, endpoint nhận chúng như tham số truy vấn URL. Nếu dùng `https`, cần kiểm tra chứng chỉ và cơ chế xác thực bằng các trường được phiên bản Prometheus hỗ trợ, ví dụ `tls_config`, `authorization` hoặc `basic_auth`.

### 4.1. Vì sao một job có nhiều target?

Giả sử có ba instance `checkout`. Cấu hình:

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
          - checkout-3:8080
```

Prometheus tạo ba target cần scrape. Khi scrape thành công, ứng dụng có thể xuất các mẫu `http_requests_total` với nhãn `method`, `route`, `status`; Prometheus bổ sung nhãn `job` và `instance` phù hợp với target. Những bộ nhãn khác nhau tạo ra **time series khác nhau**:

```promql
http_requests_total{job="checkout",instance="checkout-1:8080"}

sum by (instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Biểu thức thứ nhất chọn dữ liệu của một instance; biểu thức thứ hai so sánh request/giây giữa các instance. Metric `http_requests_total` chỉ là ví dụ, ứng dụng phải instrument và export metric này trước khi truy vấn.

### 4.2. Discovery: danh sách target thay đổi theo hạ tầng

Trong Kubernetes hoặc môi trường autoscaling, viết thủ công tất cả địa chỉ vào `static_configs` dễ gây bỏ sót target mới và giữ các địa chỉ đã mất. **Service discovery** lấy danh sách target từ một nguồn cập nhật được.

Ví dụ dùng **file-based service discovery** (phù hợp khi có hệ thống khác cập nhật file target):

```yaml
# Một phần trong prometheus.yml
scrape_configs:
  - job_name: checkout-dynamic
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/checkout-*.yml
        refresh_interval: 1m
```

Một tệp được tham chiếu bởi mẫu đường dẫn trên có thể chứa:

```yaml
# /etc/prometheus/targets/checkout-prod.yml
- targets:
    - checkout-1:8080
    - checkout-2:8080
  labels:
    service: checkout
    environment: production
```

Tệp này là **đầu vào discovery**, không phải một bản `prometheus.yml` độc lập. Khi các target trong file thay đổi, Prometheus có thể cập nhật danh sách mà không cần viết lại `scrape_configs` thủ công. Phải bảo đảm cấu hình target file đúng định dạng, vị trí file có thể đọc được và thông tin địa chỉ hợp lệ.

Kubernetes discovery thường bắt đầu bằng dạng sau:

```yaml
# Ví dụ riêng để minh họa nguồn Kubernetes; cần cấu hình phù hợp cụm/RBAC.
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod
```

Chỉ khai báo `role: pod` **chưa đủ** để có bộ target sản xuất mong muốn: cần xác định endpoint/port, lọc namespace, nhãn lựa chọn pod, quyền truy cập API, đường mạng và `relabel_configs`. Nếu không lọc, số target được phát hiện có thể lớn hoặc địa chỉ không dùng được.

### 4.3. `relabel_configs`: thay đổi danh sách và nhãn **target**

Sau discovery và **trước scrape**, mỗi target đi qua các quy tắc `relabel_configs` theo thứ tự. Các nhãn nội bộ có dạng `__...` và metadata khám phá như `__meta_kubernetes_namespace` giúp quyết định target nào được giữ, nhãn nào được tạo. Nhãn nội bộ thường được loại bỏ trước khi dữ liệu thành nhãn time series, trừ những nhãn được biến đổi sang nhãn thông thường.

```yaml
# Đoạn minh họa bên trong một scrape job có Kubernetes pod discovery
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    action: keep
    regex: production

  - source_labels: [__meta_kubernetes_pod_label_app]
    action: replace
    target_label: app
```

Quy tắc thứ nhất chỉ giữ pod có namespace phù hợp; quy tắc thứ hai chuyển nhãn pod `app` từ metadata thành nhãn `app` thông thường. Metadata có sẵn phụ thuộc vào role discovery và dữ liệu thực tế trong cụm. Đây là ví dụ một **đoạn cấu hình**, cần được ghép cùng job discovery và cách chọn port/địa chỉ phù hợp.

Một số thao tác thường gặp:

| `action` | Tác dụng thường dùng | Trường hợp |
|---|---|---|
| `keep` | Chỉ giữ target/chuỗi có giá trị khớp `regex` | Chọn đúng namespace hoặc nhóm service |
| `drop` | Bỏ target/chuỗi có giá trị khớp `regex` | Loại đối tượng không muốn giám sát |
| `replace` | Tạo hoặc thay đổi giá trị nhãn đích | Gắn `app`, `team`, đổi `__address__` |
| `labeldrop` | Xóa nhãn theo tên nhãn khớp biểu thức | Loại nhãn thừa sau discovery hoặc scrape |
| `labelkeep` | Chỉ giữ những tên nhãn khớp biểu thức | Kiểm soát tập nhãn cần giữ, phải dùng rất cẩn thận |

**Thứ tự các rules có ý nghĩa**: thao tác phía trước có thể thay đổi dữ liệu đầu vào của thao tác tiếp theo. Một rule `drop` quá rộng có thể khiến toàn bộ target biến mất khỏi giao diện Targets. Các thao tác `labeldrop`/`labelkeep` phải giữ đủ nhãn để không làm các chuỗi khác nhau trở thành trùng nhau.

### 4.4. `metric_relabel_configs`: lọc mẫu sau scrape

`metric_relabel_configs` chạy **sau khi endpoint trả metrics và trước khi mẫu được ghi vào TSDB**. Có thể dùng để giảm các metric không cần lưu hoặc loại nhãn có chi phí cao. Ví dụ:

```yaml
scrape_configs:
  - job_name: app
    static_configs:
      - targets: ["app:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: debug_.*
        action: drop
```

Rule trên loại những **mẫu scrape** có tên metric bắt đầu bằng `debug_` trước khi ingest. Nó **không tiết kiệm lưu lượng HTTP của scrape** vì Prometheus đã nhận payload rồi. Những chuỗi tự sinh ở quá trình scrape, như `up`, không chịu tác động giống các mẫu từ endpoint qua `metric_relabel_configs`.

So sánh ba tầng lọc:

| Giai đoạn | Dữ liệu đang xét | Có thể tiết kiệm gì? |
|---|---|---|
| **Service discovery** | Các target được nguồn khám phá trả về | Giúp chỉ định tập ứng viên đúng; tránh cấu hình tĩnh cồng kềnh |
| **`relabel_configs`** | Target và metadata **trước scrape** | Có thể bỏ hẳn target không cần scrape, giảm request và ingest |
| **`metric_relabel_configs`** | Mẫu metrics **sau scrape** | Có thể giảm số chuỗi/mẫu lưu vào TSDB, nhưng vẫn chịu chi phí scrape payload |

Với vấn đề **cardinality**, cách tốt nhất thường là **sửa instrumentation tại nguồn** để không tạo nhãn `request_id`, `session_id`, `user_id` hoặc URL chứa ID. Dùng relabeling để lọc khi thực sự cần, đồng thời đo tác động của nó trên các chỉ số scrape và TSDB.

## 5. Khối `rule_files`: nạp recording rules và alerting rules

`rule_files` là **danh sách đường dẫn tới file rules**, không phải nơi khai báo trực tiếp biểu thức PromQL cho từng alert:

```yaml
rule_files:
  - /etc/prometheus/rules/recording.yml
  - /etc/prometheus/rules/alerts/*.yml
```

Các file được tham chiếu chứa `groups` và `rules`. Ví dụ **nội dung của một rule file riêng**:

```yaml
groups:
  - name: checkout.rules
    interval: 30s
    rules:
      - record: job:checkout_requests:rate5m
        expr: sum(rate(http_requests_total{job="checkout"}[5m]))

      - alert: CheckoutHighErrorRate
        expr: |
          (
            sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{job="checkout"}[5m]))
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout có tỷ lệ HTTP 5xx cao"
```

Hai loại rules có kết quả khác nhau:

- **Recording rule** với trường `record` tính một biểu thức PromQL và lưu kết quả dưới tên metric mới, hữu ích cho truy vấn được tái sử dụng thường xuyên trên dashboard hoặc cảnh báo.
- **Alerting rule** với trường `alert` tạo trạng thái alert khi điều kiện PromQL được thỏa. `for: 10m` yêu cầu điều kiện duy trì liên tục đủ lâu trước khi alert chuyển thành *firing* (theo lịch đánh giá rule).

Trường `interval` của group có thể ghi đè `global.evaluation_interval` cho group đó. Prometheus phải có **đường dẫn file thực sự tồn tại và đọc được**. Trường hợp ví dụ lỗi 5xx ở trên cần kiểm tra traffic tối thiểu, mẫu số bằng 0 và mất dữ liệu trước khi dùng để cảnh báo sản xuất. Tránh tạo quá nhiều recording rules với nhãn biến thiên vô hạn vì dữ liệu được tính trước cũng tạo chuỗi thời gian trong TSDB.

## 6. Khối `alerting`: Prometheus liên hệ Alertmanager thế nào?

```yaml
alerting:
  alertmanagers:
    - scheme: http
      static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
```

**Prometheus** đánh giá alerting rules và gửi alerts đã phát sinh đến những Alertmanager được cấu hình. **Alertmanager** xử lý việc gom nhóm (*grouping*), ức chế (*inhibition*), im lặng (*silence*) và định tuyến tới các kênh thông báo. Địa chỉ nhận thông báo, receiver, routing tree và chính sách thông báo thường thuộc **cấu hình riêng của Alertmanager**, không phải `alerting` trong `prometheus.yml`.

Đây là một chuỗi xử lý điển hình:

```text
Prometheus scrape metrics
    -> PromQL trong alerting rule
    -> trạng thái pending/firing
    -> gửi alert tới Alertmanager
    -> gom nhóm, route, inhibit, silence
    -> hệ thống nhận thông báo
```

Có thể dùng discovery để phát hiện Alertmanager thay cho danh sách tĩnh; khi cần xác thực hoặc TLS, cấu hình các thuộc tính tương ứng cho kết nối. Nếu Prometheus có cảnh báo *firing* mà không nhận được thông báo, cần kiểm tra **cả tình trạng rule lẫn khả năng gửi sang Alertmanager và routing ở Alertmanager**, thay vì chỉ chỉnh ngưỡng PromQL.

## 7. `remote_write` và `remote_read`: tích hợp lưu trữ từ xa

Mặc định Prometheus ghi metrics vào **TSDB cục bộ** của từng server. Trong kiến trúc nhiều cụm hoặc cần lưu dữ liệu dài hạn, có thể tích hợp backend hỗ trợ giao thức Prometheus.

### 7.1. `remote_write`

Ví dụ **chỉ bật khi đã có receiver thật**:

```yaml
remote_write:
  - url: https://metrics-backend.example.invalid/api/v1/write
    remote_timeout: 30s
```

Giải thích:

- Đây là một **endpoint minh họa**, không phải địa chỉ sử dụng được; cần thay bằng remote-write receiver tương thích và cấu hình xác thực/TLS theo môi trường.
- Prometheus tiếp tục scrape và ghi TSDB cục bộ; bộ phận remote write chuyển mẫu tới backend ngoài, với hàng đợi, cơ chế retry và giới hạn tương ứng.
- Nếu remote endpoint chậm hoặc không sẵn sàng, cần quan sát tình trạng remote-write queue, số mẫu chờ, thất bại và nguy cơ mất dữ liệu khi thời gian gián đoạn kéo dài.
- Hai Prometheus HA cùng remote write có thể gửi hai bộ mẫu cho cùng target; backend phải được cấu hình nhận diện/deduplicate replica nếu mục tiêu là một chuỗi hợp nhất.

### 7.2. `remote_read`

```yaml
remote_read:
  - url: https://metrics-backend.example.invalid/api/v1/read
```

`remote_read` cho phép Prometheus tham khảo dữ liệu từ dịch vụ đọc từ xa tương thích trong quá trình truy vấn. Đây là luồng khác với `remote_write`: một bên **gửi mẫu ra ngoài**, bên kia **nhận dữ liệu trả lời truy vấn**. Không phải backend nào hỗ trợ remote write cũng hỗ trợ remote read. Việc bật cả hai không có nghĩa dữ liệu HA sẽ tự đồng bộ, không cần kiểm tra khả năng tương thích hoặc hiệu năng truy vấn.

### 7.3. Phân biệt cấu hình remote storage và TSDB cục bộ

Một số quyết định quan trọng về **đường dẫn, thời gian lưu và dung lượng TSDB cục bộ** là **tham số khi khởi chạy Prometheus**, không phải các trường `global.scrape_*`:

```text
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --storage.tsdb.retention.time=15d
```

Các cờ ở trên minh họa cách chọn file cấu hình, đường dẫn local TSDB và retention 15 ngày. Cách khởi động cụ thể phụ thuộc container, systemd hay Kubernetes. Mỗi replica Prometheus cần **storage riêng**; thêm remote write không biến TSDB cục bộ thành kho chia sẻ nhiều writer. Một số tùy chọn TSDB nâng cao có thể thuộc cấu hình YAML ở các phiên bản hỗ trợ, nhưng các cờ `--storage.tsdb.path` và `--storage.tsdb.retention.time` trong ví dụ là **command-line flags**.

## 8. Cấu hình truy cập endpoint an toàn

Đối với endpoint nội bộ qua HTTPS và bearer token, có thể khai báo:

```yaml
scrape_configs:
  - job_name: private-api
    scheme: https
    metrics_path: /metrics
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/api-metrics-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
    static_configs:
      - targets:
          - private-api.internal:8443
```

Để cấu hình hoạt động, container/process Prometheus phải **đọc được** secret và CA file; máy chủ đích cần có TLS hợp lệ và chấp nhận token. Tránh nhúng token trực tiếp vào repository hoặc logs. Không bật `insecure_skip_verify` chỉ để chữa lỗi certificate trong vận hành thực tế; hãy cấu hình CA tin cậy và tên máy chủ đúng.

Các cổng và endpoint metrics chỉ nên được cấp quyền truy cập cho những nguồn cần thiết. Phân biệt **đường kết nối scrape** (Prometheus → ứng dụng) với **đường kết nối điều khiển/UI** của chính Prometheus. Các endpoint reload hoặc quản trị, nếu bật, cần có giới hạn truy cập tương ứng.

## 9. Vòng đời thay đổi cấu hình: kiểm tra, áp dụng, xác minh

Một thao tác sửa YAML thành công chưa chứng minh server đã sử dụng cấu hình mới. Quy trình vận hành nên có cả **kiểm tra cú pháp, áp dụng và quan sát hành vi**.

### Bước 1 — Kiểm tra YAML và schema Prometheus

```bash
promtool check config /etc/prometheus/prometheus.yml
```

`promtool` kiểm tra cấu hình theo phiên bản công cụ tương ứng và có thể phát hiện lỗi cấu trúc, trường không hợp lệ hoặc lỗi trong những rule files được tham chiếu. Có thể kiểm tra riêng rules:

```bash
promtool check rules /etc/prometheus/rules/recording.yml
```

Lệnh kiểm tra **không chứng minh** rằng DNS, TLS, credentials, địa chỉ target, Alertmanager hoặc remote storage sẽ truy cập được khi server chạy. Tránh chạy bản `promtool` quá khác phiên bản Prometheus đang triển khai.

### Bước 2 — Áp dụng thay đổi

Prometheus hỗ trợ nạp lại cấu hình bằng tín hiệu `SIGHUP` ở môi trường hỗ trợ. Nếu server được khởi chạy với `--web.enable-lifecycle`, có thể yêu cầu reload qua HTTP:

```bash
curl -X POST http://127.0.0.1:9090/-/reload
```

Lệnh chỉ minh họa endpoint local khi lifecycle API đã bật. Không phơi bày API điều khiển ra mạng không đáng tin cậy. Trong Kubernetes/Helm hoặc môi trường quản lý bằng operator, cách cập nhật có thể thông qua cấu hình, cơ chế reload của hệ thống hoặc rollout tùy thiết kế triển khai.

### Bước 3 — Xác minh cấu hình thực sự được dùng

Sau khi reload hoặc restart, kiểm tra:

1. **Logs của Prometheus**: không có lỗi parse/reload hoặc lỗi truy cập file cấu hình/rules.
2. **Status → Configuration**: nội dung cấu hình đang được Prometheus sử dụng đúng như mong đợi.
3. **Status → Targets**: target xuất hiện đúng, có trạng thái `UP` hoặc lý do lỗi scrape rõ ràng.
4. **Status → Service Discovery** (nếu có): các target được khám phá và biến đổi qua relabeling đúng như thiết kế.
5. **Rules/Alerts**: rule groups được tải, biểu thức có dữ liệu và alert chuyển trạng thái đúng trong tình huống kiểm thử.
6. **Alertmanager/remote endpoints**: kiểm tra kết nối và chỉ số hàng đợi hoặc lỗi giao tiếp nếu đã cấu hình tích hợp.

Một số truy vấn tự kiểm tra:

```promql
# Scrape thành công (1) hay thất bại (0) ở target còn được cấu hình
up{job="checkout"}

# Số series hiện có trong phần head TSDB
prometheus_tsdb_head_series

# Trạng thái reload cấu hình gần nhất (nếu metric có trên phiên bản chạy)
prometheus_config_last_reload_successful

# So sánh số mẫu scrape nhận được với số mẫu còn lại sau metric relabeling
scrape_samples_scraped{job="checkout"}
scrape_samples_post_metric_relabeling{job="checkout"}
```

`up=1` chỉ chứng minh **lần scrape gần nhất thành công**, chưa xác nhận nghiệp vụ dịch vụ khỏe. Nếu một target bị `relabel_configs` loại bỏ, target đó có thể **không còn chuỗi `up`** để đánh giá. Do vậy phải kiểm tra cả **số target được kỳ vọng** và kết quả discovery.

## 10. Lỗi cấu hình thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Prometheus không khởi động/reload | Thụt lề YAML sai, trường không hỗ trợ, timeout vượt interval, file rules lỗi | `promtool check config`, xem thông báo lỗi và version |
| Job không xuất hiện ở Targets | Job chưa nạp, cấu hình reload lỗi, discovery rỗng hoặc relabel loại hết | Status → Configuration, Service Discovery và relabel rules |
| Target xuất hiện nhưng `up=0` | Sai DNS/port/path, timeout, TLS, credentials hoặc endpoint lỗi | Xem lỗi last scrape, thử kết nối **từ môi trường Prometheus** |
| `up=1` nhưng không thấy metric mong muốn | Ứng dụng chưa instrument, tên metric khác hoặc metric relabel đã loại bỏ | Xem `/metrics`, Query, `metric_relabel_configs` và mẫu scrape |
| Cấu hình mới có trong file nhưng không có hiệu lực | Chưa reload, reload bị từ chối, file được mount sai hoặc sửa nhầm instance | Xem config runtime và log từng replica |
| Alert firing nhưng không gửi thông báo | Sai địa chỉ Alertmanager, kết nối hỏng hoặc route/receiver cấu hình chưa đúng | Kiểm tra alerting target, log và cấu hình Alertmanager |
| Remote write tăng backlog | Endpoint ngoài chậm/lỗi, xác thực sai, băng thông hạn chế | Remote write metrics, TLS/auth, queue và giới hạn lưu mẫu |
| RAM/đĩa tăng nhanh sau thêm job | Cardinality từ nhãn động, quá nhiều target/bucket hoặc scrape quá thường xuyên | `prometheus_tsdb_head_series`, phân tích label/metric, tối ưu instrumentation |
| Hai replica HA có dữ liệu gần giống nhưng không trùng | Lịch scrape và TSDB độc lập, timestamp khác nhau | Kiểm tra external labels và lớp dedup/query bên ngoài |

### 10.1. Bẫy thường gặp: chỉnh `metric_relabel_configs` để giảm tải scrape

Nếu ứng dụng trả **20 MB dữ liệu mỗi scrape** và ta dùng metric relabel bỏ 90% số series, Prometheus vẫn phải tải/parse payload của request trước khi áp dụng các quy tắc loại mẫu. Muốn giảm đáng kể chi phí tại nguồn, hãy sửa exporter/instrumentation, giảm số metric/nhãn xuất ra, lựa chọn target hoặc chỉnh interval. Metric relabel vẫn có ích để hạn chế những mẫu **được ghi** vào TSDB.

### 10.2. Bẫy thường gặp: đặt nhãn nhiều giá trị trong `static_configs`

```yaml
# Không nên thiết kế nhãn tăng theo người dùng hoặc từng request.
static_configs:
  - targets: ["checkout:8080"]
    labels:
      service: checkout
      environment: production
```

Ví dụ trên dùng nhãn có số giá trị tương đối ổn định. Không gắn `user_id`, `request_id` hoặc URL chứa định danh vào label của từng metric. Với `100` routes × `5` mã trạng thái × `10` instance đã có thể có **5.000 tổ hợp** cho một metric; histogram classic nhân thêm số bucket và các series `_sum`, `_count` khi các tổ hợp xuất hiện. Đánh giá cardinality từ thiết kế nhãn **trước** khi mở rộng scrape.

## 11. Bài thực hành: viết cấu hình cho ba nguồn giám sát

**Bối cảnh:** Bạn cần giám sát Prometheus, API `checkout` có hai instance và tập target từ file service discovery. API đã export metrics ở `/metrics`; toàn bộ địa chỉ trong bài giả định có thể truy cập từ Prometheus.

### 11.1. Yêu cầu

1. Scrape Prometheus ở `localhost:9090` và API tại `checkout-1:8080`, `checkout-2:8080`.
2. Toàn bộ target dùng chu kỳ 30 giây, riêng checkout dùng 15 giây và timeout 10 giây.
3. Với checkout, thêm nhãn `service="checkout"`, `environment="lab"`.
4. Có thêm một job lấy danh sách target từ `/etc/prometheus/targets/nodes-*.yml`.
5. Nạp các file rules trong `/etc/prometheus/rules/*.yml`.
6. Chỉ cấu hình Alertmanager nếu bạn thực sự chạy dịch vụ đó trong môi trường lab.

### 11.2. Lời giải tham khảo

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prometheus-lab

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: checkout
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
          environment: lab

  - job_name: node-exporters
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/nodes-*.yml
        refresh_interval: 1m
```

Một file discovery cho `node-exporters` có thể như sau:

```yaml
# /etc/prometheus/targets/nodes-lab.yml
- targets:
    - node-1:9100
    - node-2:9100
  labels:
    environment: lab
    role: worker
```

**Thực hiện và quan sát:**

1. Chuẩn bị các endpoint và file discovery thực tế, bảo đảm tên máy được phân giải. Nếu chưa có rule files, bỏ dòng `rule_files` hoặc tạo file rules hợp lệ trong đúng đường dẫn.
2. Chạy `promtool check config` với đường dẫn file cấu hình. Sửa toàn bộ lỗi được báo trước khi reload.
3. Nạp lại cấu hình hoặc khởi động Prometheus theo môi trường của bạn; mở **Status → Targets** để xác nhận hai instance checkout và các node exporter.
4. Truy vấn `up{job="checkout"}`; khi cả hai target scrape thành công, dự kiến có hai chuỗi mang nhãn `instance` khác nhau, mỗi chuỗi bằng `1`.
5. Thử tắt một exporter trong lab; quan sát `up=0` nếu target vẫn còn trong cấu hình/discovery. Sau đó xóa target khỏi file discovery và kiểm tra sự thay đổi ở Targets; phân biệt **scrape thất bại** với **target không còn được discovery**.
6. Dùng `prometheus_tsdb_head_series` để quan sát xu hướng số chuỗi, rồi lý giải tác động nếu thêm hàng nghìn giá trị nhãn động.

### 11.3. Câu hỏi tự kiểm tra

**Câu 1.** Global scrape 30s, một job scrape 15s. Target của job đó dùng interval nào?

**Đáp án:** 15s, vì cấu hình ở scrape job ghi đè mặc định phù hợp ở `global`.

**Câu 2.** Muốn bỏ tất cả target trong namespace `dev` trước khi gửi HTTP scrape, dùng loại relabel nào?

**Đáp án:** `relabel_configs` sau service discovery, với `action: drop` và matcher namespace phù hợp; không dùng `metric_relabel_configs` vì nó chỉ xử lý các mẫu đã scrape.

**Câu 3.** Có thể viết `--storage.tsdb.path` trực tiếp bên trong `global` không?

**Đáp án:** Không. Đây là cờ khởi chạy server; `global` dùng cho những trường theo schema cấu hình Prometheus như scrape/evaluation intervals và external labels.

**Câu 4.** Alert đã firing nhưng người trực không nhận được thông báo, cần kiểm tra ở đâu?

**Đáp án:** Kiểm tra kết nối Prometheus tới Alertmanager trong `alerting`, rồi cấu hình route/receiver, silence/inhibition và trạng thái gửi ở Alertmanager.

**Câu 5.** `external_labels: {replica: prom-a}` có biến TSDB của Prometheus A và B thành một kho chung không?

**Đáp án:** Không. Nhãn replica hỗ trợ phân biệt nguồn trong những luồng giao tiếp bên ngoài; mỗi Prometheus vẫn tự scrape và lưu TSDB độc lập.

## Ghi nhớ

- `prometheus.yml` chỉ dẫn **Prometheus server**: mặc định trong `global`, đối tượng thu thập trong `scrape_configs`, tệp quy tắc trong `rule_files` và đích cảnh báo trong `alerting`.
- **`relabel_configs` áp dụng trước scrape**, còn **`metric_relabel_configs` áp dụng sau scrape nhưng trước ingest**; chọn đúng nơi để xử lý mục tiêu và nhãn.
- `remote_write`/`remote_read` là **tích hợp tùy chọn**, không thay thế việc thiết kế TSDB cục bộ, HA, retention và dedup.
- Các lựa chọn về **storage path và retention** trong ví dụ được đặt bằng cờ khởi chạy server; Alertmanager có tệp cấu hình riêng.
- Luôn chạy **`promtool check config`**, reload đúng instance và xác minh bằng **Configuration, Targets, Rules, logs và PromQL**. Một YAML hợp lệ không bảo đảm target sẽ truy cập được.
- Bắt đầu từ metrics cần quan sát và quản lý **label cardinality, số target, chu kỳ scrape, rules và giới hạn tài nguyên** để tránh Prometheus trở thành điểm nghẽn.

## Tài liệu tham khảo

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cấu trúc file, các trường và quy tắc kết hợp cấu hình.
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): ví dụ cấu hình scrape tối thiểu và các bước chạy Prometheus.
- [Prometheus — Configuration file service discovery](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#file_sd_config): cú pháp file discovery và cập nhật target.
- [Prometheus — Configuration relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): các hành động relabel, nhãn nội bộ và thứ tự xử lý.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): định nghĩa và kiểm tra recording rules.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): điều kiện, thời gian chờ và các nhãn/annotation của alert.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): reload và các endpoint quản lý server.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, retention và remote storage.
