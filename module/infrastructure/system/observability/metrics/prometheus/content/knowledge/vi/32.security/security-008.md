# Ngăn lộ dữ liệu nhạy cảm qua nhãn, kết quả truy vấn hoặc nhật ký

## 1. Bài toán bảo mật của một hệ metrics

Prometheus thu thập và lưu **chuỗi thời gian**, trong đó danh tính mỗi series được tạo từ **metric name và tập nhãn**. Cấu trúc này rất hiệu quả cho việc theo dõi tải, độ trễ, tỷ lệ lỗi và tài nguyên. Nhưng nếu instrumentation hoặc pipeline đưa thông tin nhạy cảm vào labels, help text, URL, annotations hay logs, hệ thống monitoring có thể trở thành một **đường phát tán thông tin** ngoài hệ thống nghiệp vụ.

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, các thành phần đã học—scrape, discovery/relabeling, exporters, PromQL, recording/alerting rules, TSDB, remote write, federation và Grafana—đều nằm trong phạm vi cần xem xét. Quy tắc quan trọng: **“Dữ liệu không xuất hiện trong dashboard” không đồng nghĩa dữ liệu chưa được lưu, chưa thể truy vấn hoặc chưa bị sao chép.**

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện PII, secrets, thông tin định danh và metadata hạ tầng nhạy cảm trong metric names, labels, values, exemplars và metadata.
2. Theo dõi các đường lộ thông tin: exporter `/metrics` → scrape → TSDB → PromQL/API → Grafana/alerts/logs → remote backends/backups.
3. Thiết kế instrumentation **không chứa dữ liệu nhạy cảm ngay từ nguồn**.
4. Dùng `relabel_configs`, `metric_relabel_configs`, `write_relabel_configs` đúng phạm vi, không nhầm chúng với phân quyền.
5. Hạn chế Kubernetes/service-discovery label promotion và OpenTelemetry resource attributes.
6. Hiểu rằng **PromQL aggregation không phải cơ chế redaction**, và API nhãn/series có thể phơi dữ liệu không có trong panels.
7. Kiểm soát query permissions, Grafana Explore/dashboard variables, link sharing, alerts/Alertmanager và query/proxy logs.
8. Làm lab với **dữ liệu hoàn toàn giả lập** để so sánh Prometheus raw ingest và Prometheus đã lọc trước ingest.
9. Lập quy trình ứng phó khi dữ liệu đã vào TSDB, WAL, remote write, snapshots hoặc logs.
10. Áp dụng checklist, runbook và bài tập cho một hệ Prometheus production.

**Phạm vi:** tập trung ngăn lộ dữ liệu qua **nhãn, kết quả truy vấn và nhật ký**. Bảo mật TLS/auth rất quan trọng nhưng là lớp hỗ trợ; nếu metric đã chứa secret và người dùng được cấp quyền query đầy đủ, TLS không làm secret biến mất khỏi kết quả.

## 2. Mô hình đe dọa: ai thấy dữ liệu ở đâu?

```mermaid
flowchart LR
  A["Application / exporter\n/metrics + metadata"] -->|"scrape"| P["Prometheus ingestion\nlabels + samples"]
  P --> T[("Head/WAL + TSDB blocks")]
  T --> Q["PromQL / Series API\nlabel values, series"]
  Q --> G["Grafana dashboards\nExplore, variables, links"]
  T --> W["Remote write / federation"]
  W --> B[("Backend trung tâm\nretention + backups")]
  Q --> L["Query logs / HTTP proxy logs"]
  P --> R["Recording / alert rules"]
  R --> N["Alertmanager\nchat, email, webhook"]
```

Các đối tượng có thể nhìn thấy metrics:

| Người/thành phần | Bề mặt có thể truy cập | Nguy cơ |
| --- | --- | --- |
| Người dùng Grafana có quyền query datasource | Panels, Explore, variables, Query Inspector | Lấy nhiều series hơn panel hiển thị |
| Người có quyền HTTP tới Prometheus | `/api/v1/query`, `/series`, `/labels`, `/metadata`, `/federate` | Enumerate toàn bộ nhãn/metadata |
| Người đọc log hoặc backup | Query log, proxy request URI, alert logs, TSDB backup | Dữ liệu tồn tại ngoài dashboard |
| Người quản trị Alertmanager hoặc receiver | Alert labels/annotations, silences, webhook payload | Alert chứa secret lan tới chat/email |
| Người có quyền tới exporter | `GET /metrics`, health/debug endpoints | Thấy raw data **trước** lọc scrape |
| Remote backend/operator | Remote write, snapshots, block storage | Bản sao tồn tại sau khi lọc local |
| Người có quyền đổi Kubernetes labels/annotations | Service discovery metadata | Đưa dữ liệu nhạy cảm vào targets/series qua labelmap |

**Điểm tin cậy:** Prometheus Security Model giả định những ai truy cập HTTP endpoint có thể nhìn thấy time series và thông tin vận hành ở đó; không coi Prometheus đơn lẻ là hệ thống phân quyền chi tiết theo từng label/tenant. Xem https://prometheus.io/docs/operating/security/ .

### Một chuỗi sự cố điển hình

1. Ứng dụng gắn `customer_email` vào metric label để dễ debug.
2. Exporter công khai `customer_email="demo-user@example.invalid"` trong `/metrics`.
3. Prometheus scrape và ghi series vào Head/WAL/TSDB.
4. Người chỉ có quyền xem một dashboard nhưng có quyền query datasource dùng `/api/v1/label/customer_email/values` để liệt kê.
5. Một recording rule hoặc alert annotation sao chép label vào notification.
6. Backend remote-write và backup giữ dữ liệu ngay cả sau khi dashboard xóa panel đó.

**Bảo mật phải bắt đầu từ producer**, không thể chữa bằng cách ẩn column trong Grafana.

## 3. Phân loại thông tin cần bảo vệ

| Loại | Ví dụ cần tránh trong metrics | Hướng xử lý |
| --- | --- | --- |
| **Secret thực** | API key, bearer token, mật khẩu, cookie, private key, database DSN có password | **Không đưa vào metrics/logs**; rotate ngay nếu lộ |
| **PII trực tiếp** | Email, số điện thoại, họ tên, số định danh, địa chỉ đầy đủ | Không đưa vào labels; chọn aggregate/route template |
| **Định danh gián tiếp** | Customer ID, account ID, device ID ổn định, session ID | Xem phân loại nội bộ; tránh high-cardinality labels |
| **Thông tin hạ tầng nhạy cảm** | Hostnames nội bộ, pod/IP private, tenant IDs, branch/deployment IDs | Chỉ giữ khi cần vận hành; phân quyền/phạm vi truy cập |
| **Metadata thương mại** | Tên khách hàng, hợp đồng, loại gói, vùng hoạt động kín | Tối thiểu hóa; hạn chế quyền query |
| **Nội dung nghiệp vụ** | Raw URL query, SQL statement, exception message, request/response body | Không dùng làm nhãn/annotation |
| **Trace/exemplar references** | Trace ID liên kết đến dữ liệu request có thể nhạy cảm | Chỉ dùng như exemplar với hệ truy cập trace được bảo vệ |

**Dữ liệu tổng hợp vẫn có thể nhạy cảm:** một Gauge biểu diễn số khách hàng của một khách hàng cụ thể, hoặc số sự kiện trong nhóm rất nhỏ, có thể làm lộ thông tin dù không chứa email. Vì vậy không chỉ kiểm tra regex của label values, mà còn phải review **metric semantics và quyền truy cập đến kết quả**.

### Giá trị label “vô hại” khi đứng riêng có thể không vô hại khi ghép

`region="vn-south"`, `customer_segment="enterprise"`, `service="checkout"` có thể được chấp nhận riêng lẻ. Nhưng nhiều dimension kết hợp với một metric có tần suất thấp có thể giúp suy luận hành vi của một khách hàng duy nhất. Phân quyền và ngưỡng tổng hợp phải được xác định theo **mức độ nhận diện lại**, không chỉ danh sách từ khóa.

## 4. Những nơi dữ liệu nhạy cảm có thể xuất hiện

Một exposition **không an toàn** (mọi giá trị dưới đây hoàn toàn giả lập):

```text
# HELP demo_login_total Authentication events for the demonstration only.
# TYPE demo_login_total counter
demo_login_total{
  service="auth",
  customer_email="student@example.invalid",
  request_id="LAB-REQ-0001",
  api_token="FAKE-LAB-TOKEN-NOT-A-SECRET",
  status="success"
} 12
```

Trong response `/metrics` thực, một mẫu được ghi **trên một dòng**; ví dụ được xuống dòng để dễ đọc.

Những trường không được quên:

- **Metric name**: `my_customer_alice_requests_total` tự làm lộ tên khách hàng.
- **Label keys**: `credit_card_last4` hoặc `customer_email` có thể thể hiện dữ liệu nhạy cảm dù giá trị bị ẩn trên một dashboard.
- **Label values**: email, ID, token, URL query, raw SQL.
- **Metric value**: số dư, tài sản, tình trạng bệnh hoặc sự kiện kinh doanh của một cá nhân.
- **HELP/TYPE metadata**: `HELP` text hoặc unit có thể chứa mô tả nhạy cảm.
- **Exemplars**: span/trace ID có thể dẫn sang trace chứa request details.
- **Annotations/alerts**: các chuỗi Go template sao chép labels sang kênh chat.
- **Logs**: query log hoặc HTTP request log có thể ghi nguyên PromQL chứa literal nhạy cảm.
- **Service discovery metadata**: labels/annotations của Pod/Service có thể bị `labelmap` thành labels lưu trong TSDB.

### Vì sao labels vừa dễ lộ vừa tốn tài nguyên?

Mỗi tổ hợp metric name + labels tạo **một time series**. 10.000 customer IDs × 20 routes × 5 status codes có thể tạo tới:

\[
10{,}000 \times 20 \times 5 = 1{,}000{,}000\ \text{series}
\]

cho **một Counter family**, chưa tính pods, buckets hay environments. Label có độ phân biệt cao vừa gây **rủi ro privacy** vừa làm tăng memory, WAL, TSDB index, remote write và thời gian query. Tài liệu Prometheus chính thức cũng khuyến nghị không dùng email/user IDs làm labels: https://prometheus.io/docs/practices/naming/ .

## 5. Quy tắc số một: thiết kế instrumentation an toàn trước khi xuất dữ liệu

Ví dụ ban đầu:

```python
# KHÔNG NÊN: mỗi user/URL tạo một series và có thể chứa dữ liệu riêng.
requests.labels(
    email=request.user.email,
    path=request.full_path,
    authorization=request.headers.get("Authorization"),
).inc()
```

Thay bằng metric contract dùng **dimensions hữu hạn, công khai trong phạm vi giám sát**:

```python
from prometheus_client import Counter

requests = Counter(
    "service_http_requests_total",
    "Number of handled HTTP requests.",
    ["service", "method", "route", "status_class"],
)

requests.labels(
    service="checkout",
    method="GET",
    route="/orders/{order_id}",
    status_class="2xx",
).inc()
```

Chỉ chọn `route` từ **router's static route template**, không tự “lọc số” trong raw URL rồi tin rằng mọi GUID/email/encoded IDs đã được xóa. Khi route không được nhận diện, dùng hằng số `"unmatched"` hoặc bucket được quy định trước.

### Không đưa secrets vào HELP, metric name hoặc exemplar labels

Thiết kế review phải xem cả tên và metadata:

```text
# TỐT
service_db_connection_errors_total{db_role="reader"} 3

# KHÔNG NÊN — chứa endpoint/credentials:
service_db_connection_errors_total{
  dsn="postgresql://demo:FAKE-PASSWORD@db.internal:5432/app"
} 3
```

Nếu cần debug một request cụ thể, gửi ID/sensitive details tới **log/traces được bảo vệ** theo chính sách riêng (cũng phải redaction/auth/retention). Metric chỉ cần aggregate counters/histograms để phát hiện xu hướng. Tracing không phải nơi cho phép tự do ghi secrets.

## 6. Phân biệt ba thời điểm relabeling trước khi chọn công cụ lọc

Prometheus có nhiều điểm biến đổi labels:

| Cấu hình | Khi nào chạy? | Có ngăn dữ liệu nhạy cảm vào local TSDB? |
| --- | --- | --- |
| `relabel_configs` trong `scrape_configs` | **Trước scrape**, xử lý nhãn của target từ service discovery | Ngăn việc **promotion metadata** sang target labels, nhưng không lọc các labels do exporter gửi trong payload |
| `metric_relabel_configs` | **Sau scrape/parsing, trước local ingestion**, xử lý samples | **Có** với series bị drop/labeldrop trước ingest; raw `/metrics` vẫn đã lộ ở source |
| `write_relabel_configs` trong `remote_write` | **Trước khi gửi remote**, sau external labels | **Không** xóa dữ liệu đã vào local TSDB; chỉ giới hạn bản sao remote |
| `external_labels` | Thêm nhãn vào giao tiếp ngoài theo semantics | Không phải security filter và không tự có trên mọi local series |
| Recording rule/PromQL | **Sau ingest** | Không xóa dữ liệu raw đã lưu |
| Grafana panel transform | **Sau query** | Chỉ thay trình bày; API nguồn vẫn có data |

### Timeline quan trọng

```mermaid
flowchart LR
  SD["Discovery labels"] --> TR["Target relabel"]
  TR --> GET["HTTP GET /metrics"]
  GET --> MR["Metric relabel"]
  MR --> TSDB[("Local TSDB + WAL")]
  TSDB --> WR["Write relabel"]
  WR --> R[("Remote backend")]
  TSDB --> Q["PromQL / HTTP API"]
  Q --> G["Grafana transform"]
```

Từ sơ đồ: `write_relabel_configs` **không ngăn** query local bị lộ; chỉ dùng Grafana transform còn yếu hơn. Lớp bảo vệ đầu tiên vẫn phải là **không phát dữ liệu nhạy cảm từ exporter**.

### Tại sao không chỉ `labeldrop` mọi thứ?

Vì label xác định **danh tính time series**. Nếu có hai series:

```text
http_requests_total{route="/orders",method="GET",customer_id="A"} 8
http_requests_total{route="/orders",method="GET",customer_id="B"} 10
```

drop `customer_id` cho cả hai sẽ để lại **cùng metric name + labels**. Trong một scrape có thể có **duplicate samples/timestamps** cho cùng series; Prometheus có thể reject/ghi lỗi hoặc ingest sai ngữ nghĩa. **Labeldrop không phải phép `sum`**, không tự tổng hợp hai Counters thành 18.

Đúng hơn: **sửa instrumentation** để Counter được cộng theo các dimensions hữu hạn ngay tại nguồn, hoặc **drop cả metric family chứa PII** nếu chưa có nguồn thay thế. Nếu bắt buộc tạm lọc một nhãn mà nhãn đó đang phân biệt series, phải có kiểm thử uniqueness và dữ liệu nghiệp vụ sau lọc.

## 7. Chặn metric family không an toàn trước khi ingest

Khi đã biết một metric chứa PII nhưng chưa thể sửa exporter ngay, **ưu tiên drop toàn bộ metric family** thay vì xóa nhãn phân biệt series để tạo collisions.

```yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_login_total|demo_transaction_by_account'
        action: drop
```

Ở đây Prometheus vẫn HTTP GET và nhận payload từ exporter, nhưng sau scrape parsing, các samples có tên trên bị **loại trước khi ghi vào local TSDB**. Những metric families khác vẫn có thể ingest. Việc cấu hình đúng **không** làm exporter trở nên an toàn với người có thể truy cập `/metrics`.

### Cẩn trọng với regex và naming

Prometheus relabeling regex mặc định được **anchored** cho toàn bộ chuỗi. Đừng giả định một regex `transaction` tự match mọi metric có tiền tố/hậu tố đó. Đọc output của `promtool check config`, test trên exposition thật và so số samples trước/sau.

### Trường hợp cần allowlist thay vì denylist

Nếu exporter mang nhiều metric families không kiểm soát được, một **positive allowlist** sau khi đã review tên/types có thể tốt hơn:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'service_http_requests_total|service_queue_depth|service_request_duration_seconds_(bucket|sum|count)'
    action: keep
```

Đây là **một cấu hình thay thế**, không chạy cùng denylist trong mọi tình huống mà chưa hiểu kết quả. Nó sẽ bỏ **mọi metric không có trong allowlist**, kể cả metrics mới cần theo dõi. Sau rollout phải theo dõi `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling` và danh sách metric kỳ vọng để tránh data loss im lặng.

### `up` có bị drop không?

`up` và một số **series do Prometheus tự tạo sau scrape** không được xử lý như những samples exporter trong `metric_relabel_configs`. Đừng coi việc `up=1` là minh chứng metric đã qua allowlist tồn tại.

## 8. `labeldrop`: lớp phòng vệ có điều kiện, không phải công cụ ẩn danh tuyệt đối

Nếu đã **chứng minh** một số nhãn không cần thiết và việc bỏ chúng không làm collisions:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'debug_build|debug_session|temporary_correlation'
```

Cấu hình xóa những **label names** khỏi tất cả samples của scrape job. Nó không phân biệt label value có chứa PII hay không; một label `customer_name` với tên khác sẽ vẫn lọt qua nếu không có rule khác.

### Phép kiểm tra uniqueness trước labeldrop

Giả sử có ba series:

```text
queue_depth{pod="a",queue="billing",debug_build="42"} 5
queue_depth{pod="b",queue="billing",debug_build="43"} 7
queue_depth{pod="c",queue="billing",debug_build="44"} 9
```

Sau khi drop `debug_build`, vẫn còn `pod` khác nhau, nên ba series vẫn phân biệt được. Nhưng nếu chỉ còn `queue` sau khi drop, chúng sẽ **va chạm**. Cần biết metric semantics: muốn tổng queue depth có thể dùng **recording rule** trên những series raw an toàn, hoặc tính aggregate tại nguồn; không dùng labeldrop làm phép cộng.

### Vì sao ghi label “ẩn danh hóa” vẫn không đủ?

- Nhãn khác có thể cho phép **tái nhận diện** một đối tượng.
- Một token/hash ổn định vẫn là định danh có khả năng link các sự kiện.
- HMAC/hashed account ID vẫn có nguy cơ tra cứu/tương quan khi phạm vi giá trị nhỏ.
- Raw metadata hoặc logs có thể vẫn chứa giá trị gốc.
- Nếu metric value mang ý nghĩa của một cá nhân duy nhất, bỏ nhãn không bảo đảm tính riêng tư.

**Anonymization** là một quy trình được đánh giá theo mô hình đe dọa/chính sách pháp lý, không phải tên khác của Prometheus `labeldrop`.

## 9. Target relabeling: ngăn promotion metadata từ service discovery

Trong Kubernetes, Prometheus discovery có nhiều labels nội bộ như:

```text
__meta_kubernetes_namespace
__meta_kubernetes_pod_name
__meta_kubernetes_pod_label_app_kubernetes_io_name
__meta_kubernetes_pod_label_owner_email
__meta_kubernetes_pod_annotation_debug_token
```

Các nhãn `__meta_*` thường là **temporary discovery metadata**, không tự chuyển thành time-series labels sau mọi scrape. Rủi ro phát sinh nếu cấu hình có rule quá rộng:

```yaml
# RỦI RO: sao chép toàn bộ Pod labels thành nhãn TSDB.
relabel_configs:
  - action: labelmap
    regex: __meta_kubernetes_pod_label_(.+)
```

Nếu Pod label chứa email hoặc mã khách hàng, `labelmap` có thể sao chép nó lên **mọi series được scrape** từ Pod, làm lộ metadata và tăng cardinality.

### Chọn chính xác labels vận hành cần thiết

Ví dụ cấu hình `kubernetes_sd_configs` với `role: pod`, sau đó:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
    action: replace

  - source_labels: [__meta_kubernetes_pod_label_app_kubernetes_io_name]
    target_label: app
    action: replace

  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
    action: replace
```

Nhãn `pod` cũng có thể tiết lộ topology và sinh churn; nếu không cần drill-down per Pod, cân nhắc tổng hợp ở recording rules hoặc exporter metrics cấp service. Chỉ giữ `namespace`/`app` nếu metadata đó được duyệt theo data classification. Đừng sao chép annotation tùy ý vào labels, đặc biệt annotation debug có thể chứa secret.

### Lưu ý về quyền trên Kubernetes

Không nên đặt Kubernetes Secrets vào Pod labels/annotations ngay từ đầu. Cấp ServiceAccount Prometheus quyền list/watch đúng namespace/resources cần thiết, không cấp mọi Secrets chỉ để service discovery. Nếu metadata nhạy cảm vẫn tồn tại, sửa nguồn Kubernetes manifest/controller trước; relabeling chỉ là một **lớp hạn chế phát tán**, không phải thay thế hardening của Kubernetes API.

## 10. Exporters tùy biến và textfile collectors: dữ liệu vào từ đường phụ

Ngoài ứng dụng web, Prometheus có thể scrape:

- Custom exporters lấy dữ liệu database, queue hoặc APIs.
- Node exporter và textfile collector đọc các tệp `*.prom` do cron/job tạo.
- Kubernetes state metrics exporters chuyển labels/annotations thành series.
- Blackbox/SNMP exporters sử dụng target query parameters.
- Pushgateway và gateway từ metrics pipelines khác.

Một script shell chạy:

```bash
# KHÔNG NÊN: echo biến SECRET thành label của metric.
printf 'backup_status{access_token="%s"} 1\n' "$ACCESS_TOKEN"
```

có thể tạo file chứa plaintext secret rồi bị textfile collector expose. **Không chạy ví dụ này với token thật.**

Thiết kế an toàn thay thế:

```text
backup_status{job="nightly",result="success"} 1
backup_last_success_timestamp_seconds{job="nightly"} 1750000000
```

Đừng đặt tên bucket/object key, database DSN, webhook URL, auth header hoặc path chứa customer ID thành label chỉ để thuận tiện troubleshooting. Với exporter có khả năng nhận arbitrary URLs từ query parameters, bắt buộc network restrict và auth; endpoint có thể tạo **SSRF hoặc gửi credential đến đích ngoài dự kiến** nếu mở cho bên không tin cậy.

## 11. OpenTelemetry Collector và resource attributes

OTel metrics có **resource attributes** mô tả service/process/host (ví dụ `service.name`, `service.instance.id`, `k8s.cluster.name`) cùng **data-point attributes**. Khi chuyển OTLP sang Prometheus, những thuộc tính này có thể:

- Được **promote thành labels** trên mỗi series.
- Nằm trên một metric metadata như `target_info`.
- Bị transform/filter/drop ở Collector hoặc Prometheus receiver.

Một cấu hình **nguy hiểm trong môi trường có metadata không kiểm soát** là chọn `promote_all_resource_attributes` cho mọi resource. Nó có thể nhân bản `customer.id`, `container.id` hoặc debug tags thành hàng loạt time series.

### Chọn danh sách resource attributes được phép

Nếu Prometheus nhận OTLP/HTTP trực tiếp, có thể dùng:

```yaml
otlp:
  promote_resource_attributes:
    - service.name
    - service.namespace
    - k8s.cluster.name
    - deployment.environment.name
```

Fragment này phụ thuộc phiên bản Prometheus có OTLP receiver được bật, và chỉ hợp lý nếu các trường đã được duyệt. Đừng đặt các thuộc tính định danh cá nhân vào `promote_resource_attributes`. Nếu không promote, **resource metadata có thể vẫn xuất hiện trên `target_info`**, nên **không coi việc bỏ khỏi allowlist promotion là đã loại hoàn toàn dữ liệu nhạy cảm khỏi backend**.

### Collector là nơi lọc trước khi export

Với OTel Collector, filter/transform processors có thể **xóa resource attributes hoặc data-point attributes trước khi gửi** sang Prometheus exporter/Remote Write. Cần cấu hình cho đúng pipeline metrics, kiểm tra ordering và tests:

```yaml
processors:
  transform/remove_sensitive:
    metric_statements:
      - context: resource
        statements:
          - delete_key(attributes, "customer.email")
          - delete_key(attributes, "http.request.header.authorization")
```

Ví dụ sử dụng OTTL transform processor của Collector Contrib; cú pháp và support cần kiểm tra đúng version/distribution. **Xóa ở resource context không tự xóa một data-point attribute cùng tên**, phải kiểm tra từng context. Đây là một lớp dự phòng, không được dùng để biện minh instrumentation phát secrets vào collector/logs trước đó.

## 12. Remote Write, federation và external labels mở rộng vùng phát tán

Khi Prometheus đã ingest một series chứa PII, hai cơ chế có thể làm rò rỉ dữ liệu sang hệ thống khác:

**Remote Write** gửi samples theo cấu hình `remote_write`, có thể tới một backend do team/platform khác quản lý.

**Federation** cho phép một Prometheus cấp trên gọi `/federate` với `match[]` để lấy các time series nguồn. Nếu source chứa PII và endpoint có quyền truy cập rộng, việc chỉ viết một số selector trong global config **không phải server-side access control** đối với các người dùng khác có thể gọi endpoint.

### Lọc ở riêng đường Remote Write

```yaml
remote_write:
  - url: https://metrics.example.invalid/api/v1/write
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_login_total|demo_transaction_by_account'
        action: drop
```

Đây là **filter trước khi gửi**, áp dụng sau external labels; không làm những series đã vào local TSDB trở nên an toàn. Ví dụ URL `example.invalid` là placeholder, cần auth/TLS/receiver thật. Để ngăn lộ từ đầu, sửa instrumentation và `metric_relabel_configs`.

### External labels không phải nơi chứa metadata tùy ý

`global.external_labels` thường mang `cluster`, `replica`, `environment`. Không gắn:

```yaml
global:
  external_labels:
    customer_email: "student@example.invalid" # KHÔNG NÊN
    api_token: "FAKE-LAB-TOKEN"                # KHÔNG NÊN
```

Các nhãn này có thể được gắn lên dữ liệu khi remote write/federation/alerts, mở rộng phạm vi lộ thông tin. Chọn các nhãn nguồn **ổn định, hữu hạn và không nhạy cảm**. Cần xem kết quả thực tế trên remote backend và Alertmanager, không suy từ local raw query rằng external labels không tồn tại ở nơi khác.

## 13. Prometheus Query API: lộ nhãn ngay cả khi dashboard không dùng

Prometheus không chỉ có `/api/v1/query` và `/api/v1/query_range`. Có các API khác cho phép tìm hiểu dữ liệu:

| Endpoint | Trả về | Rủi ro nếu labels chứa dữ liệu nhạy cảm |
| --- | --- | --- |
| `/api/v1/query` | Instant vector/scalar/matrix kết quả PromQL | Trả nguyên labels của matching series |
| `/api/v1/query_range` | Dữ liệu series theo nhiều evaluation timestamps | Phơi lịch sử các labels và values |
| `/api/v1/series` | Danh sách labelsets matching selectors | **Không cần hiển thị sample values** vẫn thấy label values |
| `/api/v1/labels` | Tên các labels | Liệt kê những nhãn nhạy cảm đang tồn tại |
| `/api/v1/label/{name}/values` | Tất cả giá trị của label trong phạm vi query | Liệt kê email/account IDs đã lưu |
| `/api/v1/metadata` | HELP/TYPE/unit metadata | Metadata có thể chứa mô tả nhạy cảm |
| `/api/v1/targets` | Targets, discovered labels, scrape URLs và errors | Có thể lộ topology/endpoint/metadata |
| `/api/v1/status/config` | Cấu hình đã nạp (biểu diễn YAML) | Có thể lộ internal endpoints, logic relabeling |
| `/federate` | Selected series qua exposition | Có thể xuất series rộng nếu endpoint không được bảo vệ |

Lưu ý: behavior về thời gian của `/series` và `/label/.../values` có thể bao gồm các series không có sample trong khoảng thời gian chính xác do chỉ số/chọn thời gian gần đúng. Không lấy `result=[]` ở một truy vấn tức thời để khẳng định index/historical metadata đã sạch.

### Ví dụ chỉ với nhãn giả lập

```bash
curl -fsSG \
  --data-urlencode 'match[]=demo_login_total' \
  'http://127.0.0.1:9090/api/v1/series'

curl -fsS \
  'http://127.0.0.1:9090/api/v1/label/customer_email/values'

curl -fsS \
  'http://127.0.0.1:9090/api/v1/labels'
```

Những endpoint này **không phải “chiêu tấn công”**; chúng là chức năng hợp lệ của API. Vì thế quyền truy cập/query phải dựa trên data classification. Chỉ ẩn một Grafana panel không chặn được người có quyền Query API tương đương.

### Có nên dùng POST thay GET để giấu query chứa secret?

Prometheus hỗ trợ POST form-data cho một số Query API endpoints. POST có thể tránh đưa query vào URL ở một số lớp HTTP access logging, nhưng **không biến secret trong query thành an toàn**: body có thể được ghi bởi APM/proxy, query logger, audit tooling hay Query Inspector. **Không chèn secret vào PromQL selectors ngay từ đầu**; thay vào đó dùng labels vận hành không nhạy cảm và một hệ nghiệp vụ/tracing có truy cập phù hợp.

## 14. PromQL aggregation không xóa dữ liệu đã nằm trong TSDB

Giả sử có metric raw:

```text
demo_payment_requests_total{service="checkout",customer_email="one@example.invalid"} 30
demo_payment_requests_total{service="checkout",customer_email="two@example.invalid"} 50
```

Dashboard dùng query:

```promql
sum by (service) (
  rate(demo_payment_requests_total[5m])
)
```

Kết quả có thể chỉ còn label `service="checkout"`, nhưng:

- `demo_payment_requests_total` raw vẫn được lưu trong local TSDB.
- `/api/v1/series` vẫn có thể trả các raw labelsets.
- `/api/v1/label/customer_email/values` có thể tiết lộ các email.
- Recording rule ghi aggregate mới **không xóa** các raw series.
- Remote write có thể đã gửi bản sao raw trước khi aggregate query được chạy.

**Aggregation phục vụ phân tích và performance, không phải access-control hay data sanitization**.

### PromQL `label_replace` cũng không phải lọc dữ liệu gốc

Một `label_replace` có thể tạo/sửa labels trong **kết quả expression**, không thay đổi các samples đã nằm trong TSDB. Nếu người dùng vẫn có quyền query metric raw, họ có thể bỏ qua expression “an toàn” và query metric nguyên bản.

### Một ngoại lệ thiết kế hữu ích

Nếu hệ thống thu raw metrics **trong một môi trường được bảo vệ rất chặt**, chỉ export một subset **aggregates không nhạy cảm** sang backend dành cho người xem rộng hơn, thì các boundary giữa hai hệ có thể thực thi data minimization. Nhưng phải kiểm thử rằng **backend/query gateway dành cho người xem không thể gọi raw TSDB qua đường khác**, và histogram/rate/label aggregation giữ đúng business semantics, không rò rỉ nhóm nhỏ.

## 15. Phân quyền Query API: không dùng dashboard như security boundary

Prometheus có thể bảo vệ web/API bằng **TLS và Basic Auth** thông qua `--web.config.file`, hoặc đặt sau reverse proxy/auth gateway. Nhưng **có đăng nhập không có nghĩa Prometheus tự thực thi RBAC theo từng label/tenant**.

### Cấp quyền theo mức dữ liệu

| Mức độ | Nhu cầu | Kiến trúc phù hợp |
| --- | --- | --- |
| Platform on-call | Raw host/pod/instance metrics | Backend nội bộ được bảo vệ, audit truy cập |
| Service team | Metrics của service/namespace được duyệt | Query gateway hoặc backend tenant/project scope |
| Business viewer | SLI/KPI aggregate không nhạy cảm | Data source chỉ chứa aggregate an toàn, không raw access |
| Public status page | Một vài SLO tổng hợp | Export API riêng chỉ có schema/fields cho phép |

Một **viewer** chỉ nhìn một dashboard nhưng được cấp quyền query toàn bộ Prometheus backend **không** có “chỉ được xem query trong panel”. Xem quyền datasource và Query API; đừng dùng dashboard folder permissions như biện pháp duy nhất để giới hạn dữ liệu trong datasource.

### Prometheus TLS + Basic Auth

Fragment minh họa `web.yml`:

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key

basic_auth_users:
  metrics_reader: "$2y$10$REPLACE_WITH_A_REAL_BCRYPT_HASH"
```

Khởi động Prometheus:

```text
--web.config.file=/etc/prometheus/web.yml
```

Đây **không phải file chạy được trước khi có TLS certificates và bcrypt hash thật**. Không đưa mật khẩu thực vào tài liệu hoặc dùng dịch vụ hash bên thứ ba cho secret production. `basic_auth_users` cho phép xác thực **đối với web/API**, nhưng không tạo luật “user này chỉ được query label X”. Thêm auth proxy/RBAC/backend isolation theo mô hình tổ chức và dùng HTTPS vì Basic Auth không che username/password nếu gửi qua plaintext HTTP.

### Quy tắc HTTP endpoint exposure

- Không publish Prometheus `:9090`/Alertmanager `:9093`/exporter `/metrics` ra Internet mặc định.
- Đặt proxy/ingress TLS có authentication, authorization và rate limiting phù hợp.
- Chỉ mở endpoints cần thiết; các đường admin/lifecycle `--web.enable-admin-api` và `--web.enable-lifecycle` thường để **tắt**.
- Đối với sensitive tenants, chọn **backend/tenant isolation** hoặc query gateway có policy thực thi thật sự, không coi regex selectors trong dashboard là RBAC.
- Kiểm thử đường truy cập trực tiếp tới Pod IP, Service/LoadBalancer, port-forward và internal APIs để tránh bypass proxy.

## 16. Grafana: Explore, variables và datasource permissions

Grafana giúp vẽ biểu đồ nhưng cũng là một **bề mặt truy cập Query API**. Các tính năng cần review:

1. **Explore:** người có quyền dùng có thể viết PromQL tùy ý dựa trên datasource được cấp quyền.
2. **Dashboard variables:** danh sách label values có thể hiện khách hàng/email nếu variable query liệt kê `label_values(...)`.
3. **Query Inspector:** hiển thị request/response, labelsets và đôi khi URLs.
4. **Panel legend/table:** `{{customer_email}}` hoặc nhãn đặc thù có thể in ra trên ảnh/chia sẻ.
5. **Data links/drilldowns:** đường dẫn có query parameters chứa label values có thể được copy vào chat/browser history/proxy logs.
6. **Dashboard export/JSON:** chứa queries, variable definitions, hard-coded literals.
7. **Snapshots/scheduled reports/sharing:** có thể tạo bản sao dữ liệu ngoài quyền truy cập thường ngày.
8. **Grafana Alerting:** labels/annotations có thể được gửi tới contact points.

### Một nguy cơ phổ biến: chỉ hạn chế dashboard folders

Bạn chỉ cấp quyền xem dashboard `Service Overview` nhưng vẫn cho query datasource Prometheus chứa metric raw nhạy cảm. Người dùng có quyền query datasource có thể viết một PromQL khác qua Explore hoặc một panel mới, tùy Grafana permissions. **Folder permissions không tự bảo vệ toàn bộ dữ liệu bên dưới datasource**.

Grafana Enterprise/Cloud có **datasource permissions** và một số khả năng **Label Based Access Control (LBAC)** tùy edition/product support; không giả định mọi phiên bản OSS có cùng chức năng. Xem https://grafana.com/docs/grafana/latest/administration/data-source-management/ .

### Chính sách vận hành Grafana

- Tạo datasource theo **data classification**, tenant/namespace scope.
- Giới hạn Query/Edit/Admin permissions cho datasource, không chỉ folders/panels.
- Review variables dùng label values; chỉ dùng các nhãn cho phép trong dropdown.
- Không dán raw Query Inspector response/query result vào ticket công khai.
- Kiểm soát exports, snapshots, report recipients, data links và permalink lifecycle.
- Khi cần BI/public dashboard, xuất **aggregate sanitized data** qua một datasource riêng.

## 17. Grafana query history và audit logs có thể giữ query chứa secret

Grafana Explore có **query history**, có thể lưu biểu thức đã chạy. Theo tài liệu hiện hành, lịch sử thường được lưu trong Grafana database theo chính sách thời gian (ví dụ khoảng hai tuần cho non-starred queries), còn starred queries có vòng đời khác; không lấy một mốc thời gian mặc định làm **cam kết xóa dữ liệu** của tổ chức. Các features/retention cụ thể phụ thuộc phiên bản, cấu hình và edition.

Ví dụ một người gửi:

```promql
demo_login_total{api_token="FAKE-LAB-TOKEN-NOT-A-SECRET"}
```

Dù chỉ là truy vấn, chuỗi literal có thể được lưu ở:

- Grafana query history/saved queries.
- Dashboard JSON/versions hoặc browser copy/permalink.
- Prometheus query log nếu bật.
- Reverse proxy/WAF/ingress access logs khi query được chuyển qua HTTP GET.
- Error reports/tracing/APM/query performance tooling.
- Screenshots, reports hoặc ticket người dùng dán vào.

**Không dựa vào “query không khớp metric nên an toàn”**. Literal secret có thể bị ghi log trước khi Prometheus trả kết quả rỗng. Nếu nghi lộ, xử lý theo incident workflow gồm xóa/restrict bản sao và **rotate credentials**, không chỉ đổi query.

## 18. Prometheus query log: hữu ích để debug nhưng tăng bề mặt nhạy cảm

Prometheus hỗ trợ query log theo cấu hình `global.query_log_file`:

```yaml
global:
  scrape_interval: 15s
  query_log_file: /var/log/prometheus/query.log
```

Đường dẫn phải được process ghi được và có retention/rotation/log shipping rõ. Query log giúp điều tra expensive queries và usage nhưng có thể chứa **PromQL expressions, selectors, identifiers, timing/caller-related metadata** theo format/version. Không bật log rộng mà không review data classification.

### Cơ chế lộ qua HTTP access logs

Với request:

```text
GET /api/v1/query?query=demo_login_total%7Bapi_token%3D%22FAKE-LAB-TOKEN%22%7D
```

reverse proxy có thể ghi nguyên request URI, bao gồm query string đã URL-encoded. Encoding **không phải mã hóa bảo mật**. Tránh đặt secrets vào PromQL literals, sample names/labels, URL parameters hoặc debug endpoints.

### Lọc logs đúng cách

- Không log Authorization/Cookie headers, Remote Write payloads hay OTLP bodies.
- Ở reverse proxy, tắt/mask query-string cho các paths nhạy cảm hoặc log **route/status/latency** thay vì full URI.
- Nếu cần audit ai query metrics, giữ **authenticated principal, timestamp, response status, coarse resource/query category** với chính sách không chứa query text có secrets nếu có thể.
- Hạn chế đọc log theo role, đặt retention ngắn phù hợp, quản lý backups và log shipping destinations.
- Đảm bảo debug log/traces của exporter không vô tình ghi scrape URLs có `?token=...` hoặc exception chứa credentials.

**Log redaction là defense-in-depth**. Bộ lọc log có thể bỏ sót URL encoding, nested JSON, unicode escapes, stack traces và các biến thể của secret. Cách mạnh nhất vẫn là không đưa secret vào query/labels ở upstream.

## 19. Alerting rules và Alertmanager: labels đi theo notification

Prometheus tạo alert instances từ vector labels của biểu thức. Rule có thể giữ/gắn labels và render annotations bằng template. Nếu input label chứa PII, nó có thể được chuyển qua:

```text
Prometheus alert evaluation
  → ALERTS series / API
  → Alertmanager grouping/routing
  → email / chat / webhook / ticket
  → notification logs / retention / forwarding
```

### Ví dụ không nên dùng

```yaml
groups:
  - name: unsafe-demo
    rules:
      - alert: DemoLoginFailures
        expr: demo_login_total > 10
        annotations:
          description: 'Failed logins for {{ $labels.customer_email }}'
```

Nó không chỉ làm lộ nhãn vào Alertmanager; **nội dung notification còn cố tình sao chép PII** sang recipient có thể khác quyền truy cập TSDB.

### Cách thiết kế an toàn

```yaml
groups:
  - name: auth-sli
    rules:
      - alert: AuthServiceErrorsHigh
        expr: |
          sum by (service) (
            rate(service_auth_errors_total[5m])
          ) > 5
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: 'Lỗi xác thực tăng ở service {{ $labels.service }}'
          runbook_url: 'https://runbooks.example.invalid/auth-error-rate'
```

Đây là fragment tùy chọn, không phải rule tự động chạy trong lab. Cần nguồn `service_auth_errors_total` đã an toàn từ instrumentation, có data-rate/threshold đúng SLO. **Không render `$labels` toàn bộ** trong message hoặc template như debug dump vì có thể bao gồm labels không được review. Alertmanager routing labels cũng cần tránh customer IDs/emails trong `group_by` hoặc receiver identifiers.

### Bề mặt cần review trong Alertmanager

- `/api/v2/alerts` và UI có thể cho thấy labels/annotations của alerts.
- Silences/matchers có thể chứa literal label values.
- Webhook JSON payload, chat bot logs và third-party paging provider lưu thông tin theo chính sách riêng.
- Notification templates có thể gửi nguyên labels/annotations; chỉ render fields được phép.
- External labels trên Prometheus có thể xuất hiện trong alerts gửi ra, tùy cấu hình.

Lưu ý: `ALERTS` time series là một bản sao labels của alert instance trong Prometheus; vì vậy **một alert rule không an toàn có thể tạo thêm bản sao PII ngay trong TSDB**.

## 20. Khi dữ liệu đã vào TSDB: sửa filter không đồng nghĩa xóa lịch sử

Giả sử Prometheus đã scrape 24 giờ metrics chứa `customer_email`. Hôm nay bạn thêm:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: demo_login_total
    action: drop
```

Kết quả:

1. **Samples mới của metric đó** không được ingest sau khi config có hiệu lực.
2. **Samples cũ vẫn có thể tồn tại** trong TSDB blocks/head/index cho tới khi được xử lý theo lifecycle.
3. `/api/v1/series` hoặc query range quá khứ vẫn có thể phát hiện chúng.
4. TSDB WAL, snapshots, remote write backend, object store, file backups và logs có thể chứa bản sao.
5. Recording rules/alerts có thể đã tạo thêm **derived series** hoặc notifications chứa nhãn từ dữ liệu cũ.
6. Một đối tượng đã có quyền truy cập trước đó có thể đã copy/export dữ liệu; không thể thu hồi bản sao ngoài hệ thống chỉ bằng Prometheus config.

### Vì sao không xóa bằng một câu PromQL?

PromQL là ngôn ngữ truy vấn, không phải lệnh cập nhật/xóa labels trong TSDB. Các hàm `label_replace`, `sum`, `without` và `drop_common_labels` (nếu có trong các phiên bản cũ) chỉ thay kết quả của biểu thức tương ứng; **không xóa metadata đã tồn tại trên disk**.

### Administrative deletion API: quy trình đặc biệt, không phải nút “cứu” thường ngày

Prometheus có TSDB admin APIs (khi bật `--web.enable-admin-api`) phục vụ các thao tác bảo trì như delete series/clean tombstones. Chúng có thể ảnh hưởng dữ liệu và **không tự xóa mọi bản sao** trên WAL/snapshots/backups/remote systems. Chỉ đội có thẩm quyền vận hành theo incident/change-control, với xác minh retention, backup, scope và hậu quả irreversible. Không bật Admin API công khai hoặc chạy delete APIs hàng loạt để sửa một lỗi instrumentation.

### Phân loại tác động

| Nơi dữ liệu đã tồn tại | Cần làm gì? |
| --- | --- |
| Exporter đang phát | Sửa/hủy instrumentation hoặc tắt metric family; rollback có kiểm soát |
| Local Prometheus TSDB | Chặn ingest mới, xác định timeframe và trách nhiệm remediation |
| Remote-write/Mimir/Thanos/VictoriaMetrics | Liên hệ owner/backend để áp chính sách xóa/retention tương ứng |
| Snapshots/backups/object store | Kiểm kê và thực hiện remediation có phê duyệt, không bỏ sót bản copy |
| Grafana dashboards/history/reports | Xóa/hạn chế artifact và quyền truy cập theo quy trình |
| Alertmanager/chat/email/ticket | Xác định recipients, propagation và retention bên thứ ba |
| Proxy/query/debug logs | Redact/delete theo retention, audit và legal hold |
| Secret đã lộ | **Rotate/revoke ngay** theo mức độ rủi ro, không chờ xóa hết TSDB |

### Không tùy tiện rút ngắn retention

Đổi Prometheus retention để “xóa nhanh” có thể làm mất dữ liệu SLO/forensics quan trọng, và cũng không xử lý remote copies hoặc người đã lấy dữ liệu. Hãy xác định **thời điểm lộ, phạm vi recipients, nghĩa vụ lưu giữ/incident response** rồi dùng phương án được phê duyệt.

## 21. Kịch bản cụ thể: lọc trước ingest và thu hẹp bề mặt truy vấn

Một chiến lược phòng vệ nhiều lớp:

```mermaid
flowchart TB
  A["Code review instrumentation\nKhông gắn PII/secrets"] --> B["Exporter /metrics\nPrivate network"]
  B --> C["Prometheus target relabel\nChọn metadata cần thiết"]
  C --> D["Metric relabel\nDrop unsafe families"]
  D --> E[("TSDB an toàn hơn\nretention/backup")]
  E --> F["Query API / Grafana\nAuthZ, isolation"]
  F --> G["Safe dashboards / alerts\nOnly approved labels"]
  E --> H["Remote write / federation\nScope restricted"]
  E --> I["Query logs\nRedaction + retention"]
```

### Phạm vi bảo vệ của từng lớp

**Code review:** nguồn phát không có secret, giảm mạnh khả năng rò rỉ ở mọi chặng.

**Private exporter network:** những ai không thuộc scraping plane không thể gọi `/metrics` trực tiếp.

**Scrape relabeling:** ngăn metadata không được duyệt đi vào TSDB; phát hiện metric family có nhãn nguy hiểm.

**Datasource isolation:** tách dữ liệu raw nội bộ khỏi datasource cho viewers hoặc tenants.

**Grafana/Alertmanager controls:** chỉ render labels đã review; không chia sẻ query response không kiểm soát.

**Retention/audit:** biết data tồn tại ở đâu và có thể xử lý incident nếu xảy ra.

Chỉ cần một đường bypass—ví dụ public `/federate` hoặc API pod port-forward được cấp rộng—là một số kiểm soát downstream trở nên vô nghĩa.

## 22. Lab: minh họa rủi ro với dữ liệu tổng hợp hoàn toàn giả

Lab tạo **một exporter Python** phát các metric families đã phân loại, và **hai Prometheus servers độc lập** scrape **cùng exporter**:

1. **Prometheus RAW**: cố ý không lọc metrics để minh họa điều **không được làm với dữ liệu thật**.
2. **Prometheus SAFE**: dùng `metric_relabel_configs` để **drop metric family không an toàn** và `labeldrop` một nhãn debug đã được chứng minh không gây collision.

```mermaid
flowchart LR
  E["Demo Python exporter\nCHỈ FAKE LABELS"] --> RAW["Prometheus RAW\nNo filter - demo only"]
  E --> SAFE["Prometheus SAFE\nMetric relabel before ingest"]
  RAW --> API1["/api/v1/series\ncustomer_email values visible"]
  SAFE --> API2["/api/v1/series\nunsafe family absent"]
```

### Chính sách của lab

- **Tất cả emails/IDs/tokens là chuỗi giả lập**, ví dụ `student@example.invalid` và `LAB-FAKE-TOKEN-NOT-SECRET`. Không dùng dữ liệu từ hệ thống nội bộ hay credential thật.
- Host Prometheus ports chỉ bind `127.0.0.1`; exporter không publish host port.
- Không dùng remote write, federation, Grafana Cloud, email/webhooks hoặc các hệ thống lưu dữ liệu ngoài Compose.
- Hai TSDB dùng **named volumes riêng** để không có series từ RAW “rò” sang SAFE qua cùng data path.
- Không xem RAW server như cấu hình chấp nhận được trong production; đó là đối chứng có chủ ý với dữ liệu vô hại.
- **Không chạy DELETE/clean_tombstones admin API** hoặc copy sample giả thành incident data.

### Các phép kiểm chứng

| Phép thử | RAW | SAFE |
| --- | --- | --- |
| `demo_login_attempts_total` có fake `customer_email` và `api_token` | **Có**, chỉ để thấy rủi ro | **Không** (drop family trước ingest) |
| `demo_service_requests_total` không chứa PII | Có | **Có** |
| `demo_service_queue_depth` không chứa PII | Có | **Có** |
| `demo_build_info` có `debug_session` giả | Có nhãn này | Metric còn, **debug_session bị drop** |
| `up{job="demo-exporter"}` | 1 khi exporter khỏe | 1 khi exporter khỏe |
| `/api/v1/label/customer_email/values` | Trả giá trị giả | **Không trả** giá trị giả nếu TSDB SAFE chỉ có dữ liệu lab |

Kết luận cần đạt: **lọc trước ingest ngăn hình thành series mới chứa PII ở SAFE**, nhưng RAW và bản thân exporter vẫn có dữ liệu giả, chứng minh vì sao source hygiene/network isolation quan trọng.

## 23. Tạo cấu trúc lab và thư mục

Với Docker Engine/Desktop + Compose V2, trong một thư mục lab riêng:

```bash
mkdir -p prometheus-sensitive-labels-lab/exporter
mkdir -p prometheus-sensitive-labels-lab/config
cd prometheus-sensitive-labels-lab
```

Cấu trúc files:

```text
prometheus-sensitive-labels-lab/
├── compose.yaml
├── exporter/
│   └── exporter.py
└── config/
    ├── prometheus-raw.yml
    └── prometheus-safe.yml
```

### Versions

- `python:3.12-alpine` để chạy exporter dùng Python standard library.
- `prom/prometheus:v3.5.0` cho hai servers Prometheus có TSDB và Query API riêng.
- Image tags **chỉ minh họa**, không tuyên bố là release mới nhất hoặc production-hardened; kiểm tra security advisory và pin digest đã duyệt trước triển khai thực.

Trong Windows PowerShell có thể tạo thư mục tương đương bằng File Explorer/`New-Item`. Những tệp lab là **ví dụ người học tự tạo**, không phải tệp Worker được cấp phép viết ngoài hai tệp bài học.

## 24. Python exporter: tạo ba loại metric an toàn và một metric không an toàn giả lập

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

START = monotonic()
FAKE_EMAIL = "student@example.invalid"
FAKE_TOKEN = "LAB-FAKE-TOKEN-NOT-SECRET"


def build_exposition():
    elapsed = max(0, int(monotonic() - START))

    lines = [
        "# HELP demo_service_requests_total Safe request counter.",
        "# TYPE demo_service_requests_total counter",
        (
            'demo_service_requests_total{service="checkout",'
            'route="/orders/{order_id}",code="200"} '
            + str(elapsed * 5)
        ),
        (
            'demo_service_requests_total{service="checkout",'
            'route="/orders/{order_id}",code="500"} '
            + str(elapsed)
        ),

        "# HELP demo_service_queue_depth Safe queue depth.",
        "# TYPE demo_service_queue_depth gauge",
        'demo_service_queue_depth{service="checkout"} 3',

        "# HELP demo_build_info Synthetic build info.",
        "# TYPE demo_build_info gauge",
        (
            'demo_build_info{service="checkout",version="1.0.0",'
            'debug_session="LAB-SESSION-ONE"} 1'
        ),

        "# HELP demo_login_attempts_total Unsafe label example, FAKE ONLY.",
        "# TYPE demo_login_attempts_total counter",
        (
            'demo_login_attempts_total{service="auth",'
            f'customer_email="{FAKE_EMAIL}",api_token="{FAKE_TOKEN}",'
            'result="success"} '
            + str(elapsed * 2)
        ),
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return

        payload = build_exposition()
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

### Các điểm an toàn trong lab

Chỉ có hai fake strings cố định; không đọc môi trường, database, request headers, Kubernetes Secrets, account dữ liệu thật hay file credentials. Metric không an toàn được tạo **cố ý** để học cách phát hiện, nhưng khi áp dụng với hệ thống thật **phải sửa exporter để không phát metric đó**, chứ không chủ động tạo thêm PII để test.

### Metric name và label semantics

Hai request Counters đã được aggregate theo route template `/orders/{order_id}`, không theo individual order IDs; status code khác nhau tạo hai series hợp lệ. `demo_build_info` chỉ có một series với `debug_session`, nên sau khi drop label đó **không va chạm với series khác** trong tập dữ liệu lab. `demo_login_attempts_total` mang một email/token giả, sẽ bị drop **cả family** ở SAFE.

### Query throughput kỳ vọng

Ở cả RAW và SAFE:

```promql
sum by (service) (
  rate(demo_service_requests_total[1m])
)
```

sẽ gần **6 requests/s** khi scrape đủ hai mẫu và Counter rates ổn định (5/s + 1/s), có sai số do scrape timing/extrapolation. Không áp `rate` trên Gauge `demo_service_queue_depth`.

## 25. Prometheus RAW: cấu hình đối chứng không lọc

Tạo `config/prometheus-raw.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 10s

scrape_configs:
  - job_name: demo-exporter
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]
```

**Cấu hình này chỉ tồn tại để chứng minh rủi ro với data giả lập.** Nó sẽ ingest `demo_login_attempts_total` cùng nhãn `customer_email` và `api_token` giả vào **TSDB riêng của RAW**. Không áp dụng cấu hình kiểu này với metric family thực có secrets/PII.

### Điều cần quan sát

Prometheus RAW nhận cả Counter an toàn lẫn metric chứa nhãn giả nguy hiểm. Query `demo_login_attempts_total`, `/api/v1/series` và `/api/v1/label/api_token/values` có thể thấy thông tin dù dashboard không tạo một panel nào cho metric đó.

## 26. Prometheus SAFE: lọc trước local ingestion

Tạo `config/prometheus-safe.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 10s

scrape_configs:
  - job_name: demo-exporter
    scrape_interval: 5s
    static_configs:
      - targets: ["demo-exporter:8000"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: demo_login_attempts_total
        action: drop

      - action: labeldrop
        regex: debug_session
```

**Thứ tự có chủ đích:**

1. Drop **toàn bộ series** `demo_login_attempts_total` trước khi chúng vào TSDB.
2. Với các series còn lại, bỏ label `debug_session` giả đã xác minh không gây collision (trong lab chỉ có một `demo_build_info`).
3. Không đổi các labels `service`, `route`, `code` vốn cần cho PromQL và source identity.

### Đây chưa phải end-to-end sanitization

Exporter `demo-exporter:8000/metrics` vẫn phát nhãn giả **trong HTTP payload**, trước khi SAFE lọc. Nếu có người truy cập exporter trực tiếp, họ vẫn thấy chúng. Vì vậy production phải **sửa instrumentation**, đồng thời dùng network policy/auth để bảo vệ exposition endpoint; `metric_relabel_configs` là lớp phụ trợ khi nguồn chưa sửa.

### Vì sao không lọc theo giá trị giả?

Một regex dựa vào literal `LAB-FAKE-TOKEN-NOT-SECRET` chỉ chặn một giá trị đã biết và bỏ lọt giá trị mới. **Lọc theo data contract/metric family hoặc toàn bộ label policy** đáng tin hơn regex blacklist secret value đơn lẻ. Nếu muốn giữ số lượng login attempts, cần sửa exporter tạo **Counter tổng hợp không chứa customer/email/token**, rồi cho phép metric mới vào TSDB; không cố xóa email để ghép hai user Counters bằng cách đổi nhãn.

## 27. Compose: hai TSDB tách biệt để thử nghiệm an toàn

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
      - ./config/prometheus-raw.yml:/etc/prometheus/prometheus.yml:ro
      - raw-tsdb:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

  prom-safe:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus-safe.yml:/etc/prometheus/prometheus.yml:ro
      - safe-tsdb:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  raw-tsdb:
  safe-tsdb:
```

### Ports và trust boundary

| URL trên host | Dữ liệu | Mục đích |
| --- | --- | --- |
| `http://127.0.0.1:9091` | Prometheus RAW | Đối chứng **chỉ có fake sensitive values** |
| `http://127.0.0.1:9090` | Prometheus SAFE | Kiểm tra labels đã bị chặn trước ingest |
| `http://demo-exporter:8000/metrics` | Raw exporter trong network Compose | Không publish trực tiếp lên host |

**Không dùng nguyên Compose cho production.** Mặc dù ports bind loopback, môi trường Docker/host vẫn có người dùng với quyền tương ứng, TSDB volumes vẫn giữ dữ liệu nếu không xóa theo policy. Lab không có TLS/auth vì chỉ dùng synthetic data.

### Vì sao không dùng chung TSDB volume?

Hai Prometheus processes không được cùng ghi một TSDB directory, và nếu dùng chung data sẽ không phân biệt series bị chặn ngay từ ingest. Volumes `raw-tsdb` và `safe-tsdb` độc lập, đảm bảo khi SAFE query thấy dữ liệu đã lọc, đó là kết quả **metric relabeling trước ingest** của nó, không phải “xóa series” từ RAW.

## 28. Kiểm tra cấu hình bằng promtool và khởi động

Trong thư mục `prometheus-sensitive-labels-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-raw \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prom-safe \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
```

### Kiểm tra readiness

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9091/-/ready'
```

Nếu container restart loop:

```bash
docker compose logs --tail=80 demo-exporter
docker compose logs --tail=80 prom-raw
docker compose logs --tail=80 prom-safe
```

`promtool check config` chỉ chứng minh **schema và cú pháp cấu hình hợp lệ**, không xác minh exporter có đúng data, series đã sanitize, hoặc đã đáp ứng các chính sách riêng tư. Các phép thử tiếp theo là **runtime verification**, cần làm trên máy người học.

### Kiểm tra exporter tại bên trong container

Không cần publish port 8000 ra host:

```bash
docker compose exec demo-exporter python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

Kỳ vọng cả **fake sensitive label values** và các metric families an toàn đều xuất hiện trên raw exposition. Đó là lý do **không được để mọi người tùy ý truy cập exporter production**, dù downstream SAFE đã lọc.

## 29. Thí nghiệm 1: Query API RAW có thể liệt kê labels giả

### Kiểm tra tất cả series của metric cố ý không an toàn

```bash
curl -fsSG \
  --data-urlencode 'query=demo_login_attempts_total' \
  'http://127.0.0.1:9091/api/v1/query'
```

Sau khi scrape thành công, JSON result thường chứa:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "demo_login_attempts_total",
          "customer_email": "student@example.invalid",
          "api_token": "LAB-FAKE-TOKEN-NOT-SECRET",
          "result": "success",
          "service": "auth",
          "job": "demo-exporter",
          "instance": "demo-exporter:8000"
        },
        "value": [1750000000, "42"]
      }
    ]
  }
}
```

**Giá trị timestamp/value chỉ minh họa cấu trúc**, không phải một phản hồi bắt buộc chính xác từ server. Điều cần thấy là labelset phản ánh những gì exporter phát; panel không hiển thị thì API vẫn thấy.

### `/series`: không cần sample value vẫn thấy PII giả

```bash
curl -fsSG \
  --data-urlencode 'match[]=demo_login_attempts_total' \
  'http://127.0.0.1:9091/api/v1/series'
```

Endpoint trả danh sách labelsets; mọi `customer_email`/`api_token` hiện diện trong index có thể lộ cho người có quyền truy cập tương ứng.

### `/label/{name}/values`: một request liệt kê giá trị

```bash
curl -fsS \
  'http://127.0.0.1:9091/api/v1/label/customer_email/values'

curl -fsS \
  'http://127.0.0.1:9091/api/v1/label/api_token/values'
```

Kỳ vọng danh sách chứa các **giá trị giả**. Nếu chúng là secrets/PII thật, đây là một sự cố bảo mật, không phải “tính năng Grafana chưa bật”. Không thực hiện enumeration tương tự trên production nếu không có quyền và nhiệm vụ audit được phê duyệt.

### Kiểm tra metric an toàn vẫn có data

```promql
sum by (service) (
  rate(demo_service_requests_total[1m])
)
```

Kết quả gần **6 requests/s** sau khi đủ samples, chứng minh RAW không gặp vấn đề về scrape/Counter nguồn.

## 30. Thí nghiệm 2: SAFE chỉ giữ metric families/labels cho phép

Query ở `http://127.0.0.1:9090`:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_login_attempts_total' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'match[]=demo_login_attempts_total' \
  'http://127.0.0.1:9090/api/v1/series'

curl -fsS \
  'http://127.0.0.1:9090/api/v1/label/customer_email/values'

curl -fsS \
  'http://127.0.0.1:9090/api/v1/label/api_token/values'
```

Kỳ vọng **kết quả rỗng** đối với `demo_login_attempts_total` và các nhãn giả đã chỉ tồn tại trong metric đó. API có thể trả `status="success"` với `result=[]`/`data=[]`; đó là **kết quả đúng thiết kế**, không phải query failure.

### Kiểm tra `labeldrop` chỉ xóa debug label

```bash
curl -fsSG \
  --data-urlencode 'query=demo_build_info' \
  'http://127.0.0.1:9090/api/v1/query'
```

Kỳ vọng vẫn có `demo_build_info{service="checkout",version="1.0.0",job="demo-exporter",instance="demo-exporter:8000"}` và **không có `debug_session`**. Trên RAW, `demo_build_info` có `debug_session="LAB-SESSION-ONE"`.

### Kiểm tra không vô tình drop KPI an toàn

```bash
curl -fsSG \
  --data-urlencode 'query=demo_service_queue_depth' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'query=sum by(service)(rate(demo_service_requests_total[1m]))' \
  'http://127.0.0.1:9090/api/v1/query'
```

Gauge phải vẫn là **3**, Counter rate gần **6 req/s**, nếu đủ samples và app hoạt động. Không chấp nhận “lọc tốt” bằng cách **drop toàn bộ dữ liệu cần để vận hành**.

### Chứng minh scrape vẫn khỏe dù metric nhạy cảm bị loại

```promql
up{job="demo-exporter"}
```

Phải bằng 1 ở cả RAW và SAFE khi exporter responsive. `up=1` không nói rằng mọi series raw đã ingest; mục tiêu chính xác ở SAFE là **ngăn những series không được phép**.

## 31. Thí nghiệm 3: so lượng samples và kiểm soát tác dụng phụ

Ở mỗi Prometheus:

```promql
scrape_samples_scraped{job="demo-exporter"}
```

```promql
scrape_samples_post_metric_relabeling{job="demo-exporter"}
```

Hai metrics giúp thấy số mẫu Prometheus **đã scrape trước relabeling** và **còn lại sau metric relabeling**. Trong dữ liệu lab, SAFE phải loại các samples của `demo_login_attempts_total`; `labeldrop` chỉ sửa labels nên không làm giảm số sample tự thân. Các self-generated scrape series không được tính như từng mẫu exporter.

### Một phép đo tỷ lệ drop (chỉ để audit có mục đích)

```promql
(
  scrape_samples_scraped{job="demo-exporter"}
  -
  scrape_samples_post_metric_relabeling{job="demo-exporter"}
)
/
scrape_samples_scraped{job="demo-exporter"}
```

Mẫu số bằng 0 hoặc source scrape rỗng có thể gây NaN/no-data; không coi đó là “không có rò rỉ”. KPI này chỉ đo số sample bị filter, **không chứng minh toàn bộ metric còn lại không chứa PII**. Cần kiểm toán labels/metadata và thay đổi code.

### Không đưa các label values nghi ngờ vào logs khi kiểm thử

Trong production, một compliance test có thể dùng **test harness nhận diện types/đếm matches** và chỉ lưu verdict PASS/FAIL hoặc số series vi phạm, thay vì dump toàn bộ label values chứa secrets ra CI logs. Trên lab hoàn toàn giả, in values để minh họa là chấp nhận được; không copy cách làm đó sang production dữ liệu thật.

## 32. Thí nghiệm 4: vì sao thêm filter hôm nay không xóa lịch sử RAW

Trong một **lab có dữ liệu giả**, giả sử `prom-raw` đã scrape 15 phút. Sau đó bạn sửa `prometheus-raw.yml` thành cấu hình có `metric_relabel_configs` drop metric family và reload/restart Prometheus, **không xóa named volume**.

Ngay sau thay đổi:

- Query instant `demo_login_attempts_total` có thể còn mẫu cũ theo **lookback/staleness** trong một khoảng thời gian, tùy restart/scrape behavior.
- Query `/api/v1/query_range` tại **15 phút trước đó** vẫn có thể thấy labels/series đã ingest.
- `/api/v1/series` có thể trả labelsets cũ còn trong index/retention.
- Không có gì thay đổi ở exporter `/metrics` nếu bạn chưa sửa source.

Nếu sau đó SAFE đã sạch nhưng RAW vẫn còn dữ liệu, **đó là minh họa chính xác của vấn đề historical persistence**. Trong hệ thật cần incident response, retention/backups/remote copies và quyết định remediation có thẩm quyền; không bật admin delete API để giải quyết một bài demo.

## 33. Các đường lộ ít thấy: exemplars, traces, service discovery và external notifications

### Exemplars không phải labels thông thường

Một Histogram/Counter observation có thể có **exemplar** chứa trace/span ID để chuyển từ biểu đồ sang hệ tracing. Việc này rất hữu ích cho root-cause analysis, nhưng:

- Trace ID là một **khóa tham chiếu**, không nên gắn làm label trên mọi time series.
- Tracing backend có thể chứa HTTP headers, URL, user attributes hoặc DB statements, nếu instrumentation không loại bỏ.
- Người được xem metrics **không mặc định nên được truy cập trace** của mọi tenant.
- Grafana data links từ exemplar có thể mở trace chứa dữ liệu nhạy cảm nếu trace backend auth yếu.

**Thiết kế:** giữ exemplar metadata tối thiểu, không đặt bearer tokens/user emails vào exemplar attributes và thực thi authorization độc lập trên tracing backend.

### Service discovery/target pages

Kubernetes service discovery labels hay `__param_*` / `__address__` có thể mang URL/port/annotation. Prometheus target pages/Targets API có thể lộ **hostnames nội bộ, metadata và thông tin scrape failure**, ngay cả khi `metric_relabel_configs` đã drop một metric family. Không đưa credentials vào target query-string; dùng `authorization.credentials_file`/`basic_auth.password_file` hoặc cơ chế workload identity phù hợp.

### Exporter debug endpoints

Một Go exporter có thể có `/debug/pprof`; một exporter khác cho phép chọn target qua query parameter; một service có /health trả config chi tiết. **Không** coi `/metrics` là endpoint duy nhất cần hạn chế truy cập. Kiểm tra toàn bộ routes/listening ports, debug flags và ingress/pod Services.

### Notification destinations

Chat/email/webhook providers có thể:

- Có retention ngoài tầm kiểm soát của TSDB owner.
- Ghi webhooks vào audit logs và delivery retries.
- Có thành viên mới tham gia channel sau thời điểm alert đầu tiên.
- Sao chép nội dung sang ticket/search index.

**Chỉ gửi summary/runbook links và labels vận hành được duyệt**, không gửi raw email, session, tenant secret, full label dump hoặc tokenized URL.

### Dashboard ảnh chụp và CSV

Một panel đã render có thể bị chụp ảnh/xuất CSV hoặc đính kèm báo cáo. Thậm chí khi backend query permission bị rút sau đó, bản ảnh/file vẫn có thể tồn tại. Vì vậy dữ liệu **được phép nhìn thấy ở kênh chia sẻ** cần được tổng hợp và duyệt từ trước, không dựa vào việc URL sẽ hết hạn.

## 34. Kiểm soát phát hiện: policy và negative tests

Không thể chứng minh “không có PII” chỉ bằng một vài regex. Nhưng có thể xây một lớp **automated checks** để phát hiện lỗi dễ gặp trước release.

### Policy labels theo mục tiêu phân tích

Ví dụ:

| Metric family | Nhãn được phép | Nhãn phải review/cấm |
| --- | --- | --- |
| `service_http_requests_total` | `service,method,route,status_class,cluster` | `user_id,email,session,token,raw_path` |
| `service_auth_errors_total` | `service,result,reason_category` | `username,password,ip_full,auth_header` |
| `service_queue_depth` | `service,queue_role,region` | `order_id,account_id,payload_id` |
| `service_db_connections` | `db_role,service,cluster` | `dsn,password,connection_string` |
| `service_request_duration_seconds_bucket` | `service,method,route,le` | `request_id,trace_id,customer_email` |

Một allowlist **per metric family** tốt hơn một regex toàn cục chặn `token`: cùng một label key `id` có thể là `pod` định danh vận hành hợp lệ ở raw metrics, nhưng là `customer_id` không phù hợp ở metric khác.

### Negative test chống reintroduction

Tạo synthetic fixtures, cho pipeline xử lý và assert:

1. Exposition an toàn không có label names `customer_email`, `api_token`, `authorization`, `request_id`.
2. `/api/v1/series` của backend viewer không có nhãn ngoài policy.
3. Metric families quan trọng vẫn có dữ liệu/rate đúng, không bị drop quá tay.
4. Labeldrop không tạo duplicate series giữa các targets.
5. Grafana dashboard JSON/variables không có selectors/legend hiển thị sensitive labels.
6. Alertmanager templates không render `$labels` nguyên bản, không có PII destinations.
7. Remote backend không có samples vượt phạm vi được phép sau `write_relabel_configs`/routing.
8. Query/proxy logs không ghi Authorization headers hoặc query strings chứa dữ liệu thật.

### Test trên dữ liệu thật phải tránh tạo thêm bản sao nhạy cảm

CI scanner hoặc audit script **không nên in toàn bộ offending values** ra logs. Nên giữ:

```text
Policy: prometheus-labels/checkout-v3
Checked: 42 metric families
Unexpected label keys: 2
Offending series count: 17
Verdict: FAIL
Values: REDACTED
```

Số lượng/loại label đủ để developer xử lý trong một kênh bảo mật; không tạo thêm “bản sao chứng cứ” chứa email/token trong GitHub Actions logs, artifacts hoặc hệ issue tracker công khai.

### Khi tên label không đủ phát hiện

Giá trị nhạy cảm có thể nằm trong label `path`, `error`, `info`, `instance` hoặc metric HELP. Scan key names là **không đủ**. Cần instrumentation review, structured field classification, có thể dùng pattern checks trên **dữ liệu giả/test** và sampling dưới quyền giám sát hợp lệ. Tránh quét toàn bộ production raw metrics rồi xuất kết quả chưa redacted sang một kênh mới.

## 35. Runbook sự cố: nhãn, query response hoặc log đã lộ dữ liệu

### Bảng quyết định nhanh

| Phát hiện | Hành động ưu tiên | Điều không được làm |
| --- | --- | --- |
| Exporter phát API key/token thật | Chặn nguồn, **revoke/rotate key**, hạn chế truy cập | Chỉ ẩn Grafana label rồi kết luận xong |
| User email xuất trong TSDB labels | Ngừng tạo series mới, đánh giá phạm vi/retention | Drop label gây collisions không kiểm thử |
| Public `/api/v1/label/.../values` | Thu hẹp network/auth/authorization ngay | Coi Basic Auth chung là per-tenant isolation |
| Query log có secret literal | Khóa quyền đọc/ship logs, rotate/revoke, remediation theo policy | Dán log raw vào ticket công khai |
| Grafana dashboard/report có PII | Hạn chế chia sẻ, review variables/links/query permissions | Chỉ xóa panel mà bỏ qua TSDB |
| Alert notification gửi email người dùng | Tắt template unsafe, xác định recipients/propagation | Xóa alert mà bỏ qua chat/webhook copies |
| Remote backend đã nhận labels nhạy cảm | Liên hệ backend owner, áp retention/deletion policy | Nghĩ `write_relabel` hồi tố xóa remote data |
| Nhiều labels bị promote từ Kubernetes | Rollback `labelmap`, sửa metadata nguồn | Drop toàn bộ labels làm mất source identity |
| Một query aggregate che giấu PII | Kiểm tra raw TSDB/API và quyền datasource | Dùng query result đã tổng hợp làm chứng cứ “đã sạch” |

### Bước 1 — Xác định loại và mức độ nhạy cảm

Phân biệt secret có thể bị lạm dụng ngay (token/password) với email/identifier/metadata, nhưng **không trì hoãn bảo vệ** khi chưa xác minh hết. Ghi rõ **metric family, môi trường, timeframe, dữ liệu nguồn và nơi có khả năng bị copy**, dùng identifier đã redacted trong ticket.

### Bước 2 — Contain đường phát tán

- Tạm thời vô hiệu metric family hoặc deploy instrumentation sửa lỗi.
- Hạn chế exporter `/metrics`, Prometheus Query API, `/federate`, remote receivers và Grafana datasource theo quyền.
- Vô hiệu notifications/template hoặc reports đang forward raw labels.
- Nếu nghi credential đã lộ: **rotate/revoke theo incident policy**, không chờ hoàn thành điều tra lịch sử.
- Không cắt toàn bộ monitoring một cách mù quáng khi còn SLO/alerts quan trọng; chọn phương án cô lập có fallback.

### Bước 3 — Ngăn ingest mới

Ưu tiên code fix. Nếu chưa triển khai được, thêm `metric_relabel_configs` drop family không an toàn trước local TSDB. Nếu data đã đi remote, xem `write_relabel_configs`/routing và backend ingest rules theo topology. Validate bằng `promtool` và **negative tests với synthetic labels**, không in secrets ra logs.

### Bước 4 — Inventory các bản sao

```text
Exporter → Collector/receivers → local TSDB/WAL
         → remote write/federation → backend/object store
         → PromQL Query API → Grafana panels/Explore/report
         → recording/alert rules → Alertmanager/chat/ticket
         → query logs/proxy logs/APM/CI → backups/snapshots
```

Từng owner xác nhận thời gian tồn tại và chính sách retention; ghi trạng thái “đã xác minh/đang chờ/không thuộc quyền” thay vì giả định không có bản sao khi endpoint trả result rỗng.

### Bước 5 — Phục hồi/remediation dữ liệu cũ

Tuân thủ playbook của security/privacy/storage owners để hạn chế quyền, áp chính sách xóa hoặc retention phù hợp cho **local TSDB, remote backend, object storage, backups, logs và notifications**. Không kích hoạt admin delete/clean tombstones tùy tiện; có thể mất dữ liệu giám sát khác, và không bảo đảm xóa mọi bản sao.

### Bước 6 — Kiểm tra dữ liệu an toàn mới và metrics quan trọng

Trên **backend sanitized**:

```promql
sum by (service) (
  rate(demo_service_requests_total[5m])
)
```

để chứng minh KPI vẫn đúng. Đồng thời kiểm tra `/api/v1/series`, labels/values, exporter raw output và remote data theo phạm vi cho phép để xác nhận **không tiếp tục tái tạo series nhạy cảm**. Không coi success/no data ở một query là xác minh mọi historical copies đã bị xử lý.

### Bước 7 — Thông báo và bằng chứng

Theo quy trình nội bộ và luật áp dụng, xác định ai cần được thông báo (security, privacy, data controller, backend owners, khách hàng/cơ quan quản lý nếu có nghĩa vụ). Chứng cứ cần **redacted**, có access-control, audit trail và retention; tránh phát tán thêm qua báo cáo incident.

### Bước 8 — Chống tái phát

Tạo test metrics schema/labels trong CI, review Kubernetes labelmap, OTel resource promotion, Grafana permissions, Alertmanager templates và query/proxy log policy. Ghi rõ owner cho các metric families nhạy cảm, deadline remediation, regression test và rollback plan.

## 36. Lộ trình hardening trong một hệ đang chạy

### Phase A — Inventory

1. Liệt kê exporters và metric families theo từng team, cả custom/textfile/Pushgateway/OTel.
2. Phân loại nhãn theo service/environment/identity; nhận diện user/account IDs và secrets.
3. Kiểm tra quyền truy cập exporter HTTP, Prometheus Query API, Grafana datasources và Alertmanager.
4. Tìm những rule có `labelmap` quá rộng hoặc `promote_all_resource_attributes`.
5. Kiểm kê remote write/federation paths, long-term storage, snapshots/logging sinks.

### Phase B — Thiết kế contract an toàn

1. Quy định metric names, allowed labels, units, cardinality budget, aggregation grain.
2. Sửa instrumentation dùng route templates, status class, service/cluster/role.
3. Không dùng user/account IDs làm chiều phân tích; chuyển nhu cầu drill-down cá nhân sang hệ nghiệp vụ/tracing có kiểm soát.
4. Với trường hợp buộc phải lọc tạm, chọn **drop metric family** thay vì labeldrop gây collisions.
5. Chọn datasource/backend tenant boundaries theo người đọc.

### Phase C — Staging và canary

1. Tạo synthetic sensitive fixtures tương tự lab, không dùng secrets thật.
2. Chạy `promtool check config`, test scrape và negative API tests.
3. So baseline `scrape_samples_scraped`/`post_metric_relabeling` và danh sách KPI expected.
4. Thử recording/alert rules, Grafana variables/permissions và remote-write scopes.
5. Thử một thay đổi Kubernetes label/annotation, OTel resource attrs và exporter deployment mới.

### Phase D — Rollout và giám sát

- Triển khai từng job/namespace; không làm mất toàn bộ observability chỉ vì một regex allowlist thiếu tên metric.
- Theo dõi sample count, TSDB head series, ingest errors, rule evaluation failures và query data freshness.
- Review raw exporter output, query access scope và alert templates sau mỗi thay đổi.
- Không log offending values khi scan production.
- Có rollback chỉ đưa lại metrics an toàn; không khôi phục source instrumentation đã lộ secret.

### Phase E — Audit định kỳ

Hàng tháng/quý tùy chính sách, kiểm toán **metadata/labels inventory, Grafana datasource permissions, query/report sharing, Alertmanager receivers, remote backend access, retention/backups và CI schema tests**. Không coi một lần “đã lọc” là miễn kiểm tra sau khi thêm exporters/service discovery rules mới.

## 37. Bài tập thực hành và đáp án

Các câu hỏi giả định **không có credential hoặc PII thật** trong dữ liệu đề bài. Khi làm lab, chỉ dùng synthetic values `example.invalid` hoặc `LAB-FAKE-*`. Mục tiêu là luyện tư duy **rủi ro nằm ở đâu trước/sau ingest**, không phải học một regex là đủ.

### Bài 1 — Nhãn email có an toàn nếu chỉ viewer nội bộ?

Một exporter có `http_requests_total{user_email="student@example.invalid"}`. Team nói “chỉ dùng nội bộ, không sao”. Nhận xét?

**Đáp án:** **không đủ**. Email là dimension không nên đặt trong TSDB labels vì nguy cơ privacy/cardinality và nhiều đường truy cập nội bộ. Dùng route/status/service aggregate, truy vấn thông tin per-user ở hệ có authorization/retention thích hợp.

### Bài 2 — Sau khi ẩn panel, nhãn có mất?

Grafana bỏ column `customer_email` khỏi table. `/api/v1/series` của Prometheus còn thấy label không?

**Đáp án:** **có thể vẫn thấy**. Grafana transform chỉ sửa presentation sau Query API; không xóa raw labelset khỏi TSDB/index.

### Bài 3 — Hàm `sum without` là redaction?

`sum without(customer_email)(metric)` trả kết quả không có email. Đã xóa PII trong database chưa?

**Đáp án:** **chưa**. Query result được aggregate; raw samples/metadata vẫn tồn tại và có thể query qua endpoints khác.

### Bài 4 — Endpoint nào liệt kê giá trị label?

Với một Prometheus được phép truy cập, muốn biết toàn bộ values của label `customer_email` thuộc API nào?

**Đáp án:** `GET /api/v1/label/customer_email/values`, cùng với `/api/v1/series` có thể hiện labelsets. Vì vậy access policy phải bảo vệ Query API, không chỉ panel.

### Bài 5 — Target relabel có lọc nhãn trong exporter không?

Exporter phát series `metric{api_token="FAKE"} 1`. Chỉ cấu hình `relabel_configs` trên `__meta_kubernetes_*` có chắc xóa label này khỏi sample?

**Đáp án:** **không**. Target relabel xử lý discovered target labels trước scrape. Label từ payload exporter cần sửa instrumentation hoặc xử lý `metric_relabel_configs` sau scrape/trước ingest.

### Bài 6 — Phân biệt `metric_relabel_configs`

Khi nào metric relabel chạy, và nó có ngăn dữ liệu trước khi raw exporter HTTP phản hồi không?

**Đáp án:** chạy **sau scrape parsing nhưng trước local TSDB ingestion**, không ngăn exporter đã phát sensitive data trên `/metrics`.

### Bài 7 — Write relabel chặn nơi nào?

`write_relabel_configs` drop `unsafe_metric`. Metric đã ingest trước đó ở local Prometheus có biến mất không?

**Đáp án:** **không**. Write relabel chỉ giới hạn samples đưa sang remote endpoint; local TSDB raw vẫn có data.

### Bài 8 — Vì sao `labeldrop` có thể gây lỗi?

Hai series chỉ khác `account_id`, sau khi bỏ label này chúng có cùng metric name+labels. Hậu quả?

**Đáp án:** **collision/duplicate timestamps, sai samples hoặc ingest errors**. Labeldrop không tự cộng giá trị. Sửa instrumentation hoặc drop family, không hy vọng Prometheus tự aggregate.

### Bài 9 — Khi nào `labeldrop` tương đối an toàn?

Metric `build_info{pod="a",debug_build="42"}` và `build_info{pod="b",debug_build="43"}`, không có series khác cùng `pod`. Có thể drop `debug_build`?

**Đáp án:** có thể **nếu đã kiểm chứng uniqueness** còn được bảo đảm bởi `pod` và business semantics đúng; vẫn cần kiểm tra impact khi rollout/restarts/metadata.

### Bài 10 — Kubernetes labelmap

Điều gì nguy hiểm khi viết `action: labelmap` với regex `__meta_kubernetes_pod_label_(.+)`?

**Đáp án:** mọi Pod labels có thể được promote thành TSDB labels, gồm PII/debug metadata và high-cardinality values. Nên chọn cụ thể namespace/app/cluster labels đã duyệt.

### Bài 11 — OpenTelemetry resource promotion

Không đưa `customer.email` vào `otlp.promote_resource_attributes` có chắc email không đến Prometheus OTLP receiver?

**Đáp án:** **không**. Resource metadata có thể tồn tại trên `target_info` hoặc thông qua processor/exporter khác; phải lọc ở source/Collector trước export và kiểm tra backend.

### Bài 12 — HELP text có thể lộ thông tin?

Exporter HELP string chứa một database DSN có password nhưng metric labels an toàn. Có rủi ro không?

**Đáp án:** **có**. HELP/metadata là một phần exposition và có thể lộ qua `/metrics`, metadata APIs/logs; secret không được xuất trong bất kỳ trường telemetry nào.

### Bài 13 — Basic Auth và label-based RBAC

Prometheus bật `--web.config.file` với Basic Auth. Có thể mặc định coi user A chỉ xem label `team="a"`?

**Đáp án:** **không**. Basic Auth xác thực truy cập web/API, không tự cung cấp per-label/per-tenant query authorization. Cần gateway/backend isolation/policy được thực thi.

### Bài 14 — Dashboard folder permission

Viewer chỉ được xem folder “Public KPIs” nhưng datasource Prometheus đầy raw metrics. Đã ngăn viewer query metric khác chưa?

**Đáp án:** **chưa chắc**, đặc biệt nếu viewer vẫn có `datasources:query`/Explore query permissions. Phải kiểm tra quyền datasource và backend access scope, không dùng folder permissions làm boundary duy nhất.

### Bài 15 — Dữ liệu trong query string

Một người dán thật một token vào `/api/v1/query?query=metric{token="..."}` để tìm series. Có thể lộ ở đâu?

**Đáp án:** HTTP proxy/access logs, Prometheus query log nếu bật, Grafana query history, browser history/permalinks, debugging/tracing/APM. URL encoding không bảo vệ.

### Bài 16 — Chuyển GET sang POST có giải quyết hết?

Query chứa secret được gửi bằng POST thay GET. Đã an toàn hoàn toàn chưa?

**Đáp án:** **chưa**. HTTP body/query logger/APM/CI logs hoặc dashboard saves có thể ghi text. Đúng nhất là **không đưa secret vào query**.

### Bài 17 — Alert template

Alert annotation dùng `{{ $labels.customer_email }}`, receiver là channel công khai. Điều gì xảy ra?

**Đáp án:** PII từ TSDB labels có thể được chuyển vào Alertmanager/webhook/chat/logs và lưu thêm bản sao. Dùng label service/runbook an toàn và giới hạn recipients.

### Bài 18 — Nhãn alert có tạo series khác?

Một alert firing với label email. Prometheus có thể tạo metric `ALERTS` cũng chứa label đó không?

**Đáp án:** **có thể**. Synthetic `ALERTS` series chứa alert labels, nên alerting rules không an toàn làm tăng nơi lưu nhãn nhạy cảm.

### Bài 19 — Raw exporter có còn lộ sau metric relabel?

Prometheus SAFE drop `demo_login_attempts_total` thành công. Một người khác GET trực tiếp exporter `/metrics` có thấy fake sensitive values không?

**Đáp án:** **có** trong lab; metric relabel chạy **sau khi exporter đã phát data**. Cần source fix và bảo vệ exporter endpoint.

### Bài 20 — Kỳ vọng ở hai TSDB lab

Query `demo_login_attempts_total` ở RAW và SAFE cho kết quả gì?

**Đáp án:** RAW có series với fake `customer_email/api_token`; SAFE không có series vì `metric_relabel_configs` drop toàn family trước ingest, trong khi `demo_service_requests_total` vẫn có ở cả hai.

### Bài 21 — Sample count relabel

Ở SAFE, `scrape_samples_scraped` lớn hơn `scrape_samples_post_metric_relabeling`. Có nghĩa tất cả series còn lại đều đã qua privacy review?

**Đáp án:** **không**. Chỉ chứng minh có một số samples bị drop trước ingest; không đánh giá những samples còn lại hoặc metadata khác. Cần label inventory/policy tests/source review.

### Bài 22 — Metric đã tồn tại trước filter

RAW scrape một metric chứa nhãn fake 1 giờ. Sau đó thêm rule drop, restart Prometheus nhưng giữ TSDB volume. Query range về 1 giờ trước có thể còn label không?

**Đáp án:** **có** cho tới khi historical data được xử lý theo retention/remediation. Filter không retroactively xóa samples đã lưu.

### Bài 23 — Remote Write copy

Local TSDB đã ingest nhãn email và gửi tới backend Mimir/Thanos Receive. Team chỉ sửa local metric relabel. Cần làm gì thêm?

**Đáp án:** đánh giá dữ liệu đã ở remote backend, tenants, backups, retention và owner để remediation có phê duyệt; sửa local filter chỉ chặn dữ liệu mới, không xóa bản sao remote cũ.

### Bài 24 — Source metric khác nhau bởi customer

Hai Counters đã phân chia theo customer, bạn drop `customer_id` nhưng giữ cùng service/route/status. Có nên coi giá trị còn lại là tổng business traffic không?

**Đáp án:** **không**. Labeldrop không aggregate; có nguy cơ duplicate/OOO. Cần instrumentation aggregate theo dimensions không nhạy cảm hoặc recording rule trong boundary nội bộ với raw ingestion được bảo vệ, rồi xuất aggregates sang boundary ngoài.

### Bài 25 — Query API `result=[]` có nghĩa là đã xóa?

Instant query trên SAFE trả empty. Có thể tuyên bố tất cả historical copies/logs đã bị xóa chưa?

**Đáp án:** **không**. Kiểm tra query ranges, index/series metadata, logs, snapshots, remote copies; chưa kể exporter còn có raw output. Một endpoint rỗng không phải bằng chứng xóa hết.

### Bài 26 — Secrets trong scrape URL

Exporter có URL `https://exporter.internal/metrics?token=...`. Dùng token thật trong query string là lựa chọn tốt không?

**Đáp án:** **không nên**. URL có thể lộ qua targets/API/access logs/proxy. Dùng cơ chế auth được hỗ trợ như `authorization.credentials_file`, Basic Auth password file, TLS hoặc workload identity và vẫn giới hạn truy cập/logging.

### Bài 27 — Dữ liệu aggregate vẫn nhạy cảm?

Một metric tổng hợp không chứa email nhưng mỗi time series mô tả duy nhất một khách hàng nhỏ. Có bảo đảm không lộ nghiệp vụ không?

**Đáp án:** **không**. Có thể suy luận data từ nhóm nhỏ/nhãn tương quan; cần classification, threshold, coarsening, RBAC/tenant isolation và review cùng privacy owner.

### Bài 28 — Token bị lộ rồi xóa series

Một API token thật đã có trong alert notification trước khi bị xóa khỏi Prometheus. Chỉ xóa local TSDB có đủ không?

**Đáp án:** **không**. Phải revoke/rotate token, rà các Alertmanager/chat/webhook/logs/backups và thực hiện incident process. Token vẫn có thể bị sao chép ngoài TSDB.

### Bài 29 — Audit policy test log

Một CI scanner phát hiện 17 series có label nhạy cảm. Nên log toàn bộ label values làm bằng chứng không?

**Đáp án:** **không**. Log label keys/policy ID/counts/redacted evidence trong kênh hạn chế; raw offending values chỉ được xử lý theo quy trình bảo mật có thẩm quyền.

### Bài 30 — Quy trình kiểm chứng từ đầu tới cuối

Nêu ít nhất sáu bước khi triển khai chống lộ dữ liệu nhạy cảm trong Prometheus.

**Đáp án:** (1) sửa instrumentation; (2) review resource/SD labels; (3) chặn metrics không an toàn trước ingest; (4) xác minh Query/Series/Label API và raw exporter; (5) bảo vệ Grafana datasource/Alertmanager/query logs; (6) kiểm toán remote copies/retention/backups; (7) xác minh KPI an toàn còn đúng; (8) thiết lập negative tests/monitoring và incident response.

## 38. Checklist production: từ nguồn phát đến bản sao cuối cùng

### A. Instrumentation và metric contracts

- [ ] Không phát API keys/passwords/cookies/auth headers/private keys trong metric labels, HELP, names hoặc values.
- [ ] Không đưa email, customer/account ID, full IP/URL query hoặc dữ liệu cá nhân lên nhãn không kiểm soát.
- [ ] Dùng route templates thay raw request path, status category thay request-specific strings.
- [ ] Các metric families có **owner**, schema review, intended audience và data classification rõ.
- [ ] Có label allowlist/denylist policy theo metric family, không chỉ một regex blacklist tổng quát.
- [ ] Biết Counter/Gauge/Histogram semantics trước khi gộp/drop labels.
- [ ] Không gắn `trace_id`/`span_id` thành nhãn của mọi sample; chỉ dùng exemplars/tracing với auth phù hợp.
- [ ] Metric values/tiny groups không làm suy luận dữ liệu cá nhân hoặc thương mại nhạy cảm.
- [ ] HELP/metadata, textfile collectors và exporters tùy biến nằm trong policy review.
- [ ] Không dùng secret thật trong fixtures hoặc ảnh chụp demo/test.

### B. Scrape, discovery và relabeling

- [ ] Exporter `/metrics` chỉ reachable từ scraping plane tin cậy, không public không auth.
- [ ] `relabel_configs` chỉ promote metadata Kubernetes/service discovery đã được phép.
- [ ] Không có `labelmap` quá rộng copy toàn bộ Pod labels/annotations vào TSDB.
- [ ] ServiceAccount discovery chỉ có quyền tài nguyên/namespace cần thiết, không tự xem Secrets.
- [ ] `metric_relabel_configs` chặn metric families đã phân loại không an toàn **trước local ingest**.
- [ ] Nếu dùng `labeldrop`, đã chứng minh không tạo duplicate series/collisions.
- [ ] Đã so `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling`, không mất KPI ngoài ý muốn.
- [ ] `up=1` không bị dùng để kết luận mọi metric expected đều hiện diện.
- [ ] Không đưa credentials vào scrape URL query parameters hoặc target labels.
- [ ] `basic_auth.password_file`/`authorization.credentials_file`, TLS và secret mounts được quản lý an toàn.

### C. OpenTelemetry và backends

- [ ] Không bật `promote_all_resource_attributes` mà không review privacy/cardinality.
- [ ] `target_info`, resource attrs và OTLP data-point attrs được kiểm tra riêng.
- [ ] Collector filter/transform có thật trong `service.pipelines.metrics` và test đúng context.
- [ ] `write_relabel_configs` chỉ dùng làm remote boundary, không được coi là đã xóa local TSDB.
- [ ] Federation `/federate` chỉ cho callers tin cậy, không xem `match[]` trong client config là server-side ACL.
- [ ] External labels `cluster/replica/environment` ổn định, không chứa PII hoặc secrets.
- [ ] Remote backends/Mimir/Thanos/long-term stores có tenant/data classification rõ và retention/backup owners.
- [ ] Không gửi cùng logical stream qua nhiều đường ingest mà thiếu ownership/dedup contract.
- [ ] Các pipeline logs/error reports không dump OTLP bodies hoặc Remote Write samples chưa redacted.

### D. Query API, Grafana và quyền truy cập

- [ ] Prometheus HTTP APIs có authentication, TLS, ingress/network isolation phù hợp.
- [ ] Đã review `/query`, `/query_range`, `/series`, `/labels`, `/label/.../values` và `/metadata`.
- [ ] `/targets`, `/status/config` và các debug/admin/lifecycle endpoints được bảo vệ.
- [ ] Admin/lifecycle APIs disabled trừ khi có nhu cầu riêng và kiểm soát chặt.
- [ ] Biết Basic Auth không cấp label-based RBAC; users có phạm vi Query API tương ứng data classification.
- [ ] Grafana datasources tách dữ liệu raw nội bộ khỏi aggregate viewers/public.
- [ ] Viewer không có quyền query rộng chỉ vì được cấp quyền vào dashboard folder.
- [ ] Datasource permissions/LBAC được xác minh theo Grafana edition/feature support thực tế.
- [ ] Variables, Explore, Query Inspector và data links không phát tán sensitive labels.
- [ ] Dashboard exports, JSON revisions, snapshots, screenshots, reports và permalink sharing có chính sách.
- [ ] Query history/saved queries/query caches được đánh giá về access và retention.

### E. Query logs, Alertmanager và thông báo

- [ ] Query logger `global.query_log_file` chỉ bật khi có mục đích và access/retention rõ.
- [ ] Proxy logs không ghi full query strings/Authorization/Cookie/OTLP bodies khi không cần.
- [ ] Audit logs dùng principal/time/status và redacted query category nếu có thể.
- [ ] Không in raw offending label values vào CI/logs/tickets.
- [ ] Alerting rule labels/annotations chỉ dùng approved fields, không render toàn `$labels` tùy tiện.
- [ ] Alertmanager receiver/chat/email/webhook routes có audience/retention phù hợp.
- [ ] `ALERTS` metric và silence matchers cũng được xem là bề mặt chứa nhãn.
- [ ] Exemplar→trace links và tracing backend có authorization độc lập.
- [ ] Không dùng debug logging làm biện pháp xử lý chính khi nghi dữ liệu đã bị lộ.

### F. Incident response, retention và validation

- [ ] Có runbook cho secret/PII xuất hiện ở labels, metric values, Query API, logs hoặc notifications.
- [ ] Secrets thực lộ ra được revoke/rotate kịp thời theo phân loại sự cố.
- [ ] Ngăn nguồn phát và ingest mới trước khi tính đến data deletion lịch sử.
- [ ] Kiểm kê local TSDB/head/WAL, remote write, federation, snapshots, object store và backups.
- [ ] Kiểm kê Grafana query history/reports, Alertmanager notifications/chat/tickets và proxy logs.
- [ ] Remediation dữ liệu cũ được storage/security/privacy owner phê duyệt; không tùy tiện gọi admin delete APIs.
- [ ] Legal hold/compliance/retention và khả năng hồi phục vận hành được cân nhắc.
- [ ] Negative tests dùng **dữ liệu tổng hợp giả**, kiểm tra cả offending series absence và KPI presence.
- [ ] Thử rollout thêm Pod labels, OTel resource attrs và metric family mới để bắt regressions.
- [ ] Mỗi lần review xác nhận raw exporter endpoint và backend Query API đều có scope phù hợp.
- [ ] Có bằng chứng về thời điểm áp dụng filter và số samples mới an toàn; không tuyên bố đã xóa mọi bản sao chỉ từ empty query.

### G. Checklist dành riêng cho lab

- [ ] `docker compose config` và hai `promtool check config` PASS.
- [ ] RAW `127.0.0.1:9091` chỉ chứa các **fake token/email** cố ý trong tài liệu.
- [ ] SAFE `127.0.0.1:9090` drop `demo_login_attempts_total` từ đầu.
- [ ] `demo_build_info` trên SAFE không còn `debug_session` nhưng vẫn có `service/version`.
- [ ] `demo_service_requests_total` và `demo_service_queue_depth` còn đủ trên cả hai TSDB.
- [ ] `/api/v1/series` và `/api/v1/label/customer_email/values` cho thấy sự khác biệt RAW vs SAFE.
- [ ] `up{job="demo-exporter"}=1` trên cả hai khi exporter khỏe.
- [ ] `scrape_samples_scraped`/`post_metric_relabeling` được kiểm tra nhưng không bị coi là privacy guarantee.
- [ ] Exporter raw `/metrics` vẫn phát chuỗi giả, chứng minh cần source hygiene.
- [ ] Không thử trên PII/secret thật, không public demo servers, không gửi raw metric tới remote cloud.
- [ ] Chỉ xóa volumes thuộc Compose project demo sau khi đã xác minh ownership, không tác động TSDB khác.

## 39. Tài liệu chính thức và những giới hạn cần nhớ

### Prometheus Security Model và HTTP API

- **Prometheus Security Model — các giả định trust, dữ liệu ai có thể thấy khi truy cập HTTP endpoint, SSRF/query abuse và admin APIs:** https://prometheus.io/docs/operating/security/
- **Prometheus HTTP API — Query, Query Range, Series, Labels, Label Values, Metadata, Targets và Status:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus HTTPS & Authentication — `--web.config.file`, TLS, Basic Auth:** https://prometheus.io/docs/prometheus/latest/configuration/https/
- **Prometheus Basic Auth guide:** https://prometheus.io/docs/guides/basic-auth/
- **Prometheus Configuration — target/metric/write relabeling, `query_log_file`, auth files, Kubernetes SD:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Prometheus Metric and Label Naming — không dùng user IDs/email làm labels:** https://prometheus.io/docs/practices/naming/
- **Prometheus Instrumentation Best Practices:** https://prometheus.io/docs/practices/instrumentation/
- **Prometheus Data Model — identity của time series qua metric name + labels:** https://prometheus.io/docs/concepts/data_model/
- **Prometheus Storage — retention/TSDB/WAL:** https://prometheus.io/docs/prometheus/latest/storage/

### Alerting, federation và OpenTelemetry

- **Prometheus Alerting Rules — labels/annotations templating, `ALERTS` series:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus Recording Rules — derived time series và validation:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus Federation — `/federate` và selectors:** https://prometheus.io/docs/prometheus/latest/federation/
- **Prometheus Remote Write Tuning:** https://prometheus.io/docs/practices/remote_write/
- **Prometheus as OpenTelemetry backend — resource attribute promotion/`target_info`:** https://prometheus.io/docs/guides/opentelemetry/
- **OpenTelemetry Collector Configuration:** https://opentelemetry.io/docs/collector/configuration/
- **OpenTelemetry Security Guidelines:** https://opentelemetry.io/docs/security/

### Grafana và quyền truy cập

- **Grafana Data Source Management — permissions, LBAC, caching và quyền query:** https://grafana.com/docs/grafana/latest/administration/data-source-management/
- **Grafana Query Management in Explore — Query Inspector và Query History:** https://grafana.com/docs/grafana/latest/visualizations/explore/query-management/
- **Grafana Security overview:** https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/
- **Grafana Data Sources — query access và quản trị:** https://grafana.com/docs/grafana/latest/datasources/

### Version và phạm vi khẳng định

Những trang `latest` có thể mô tả các tính năng đã thay đổi so với binary đang dùng. Trước triển khai production, xác minh:

- `prometheus --version` và `promtool check config` cho đúng syntax/behavior.
- Prometheus đã bật/tắt những Web/Admin/Remote Write/OTLP receiver flags nào.
- Auth configuration, reverse proxy và RBAC/LBAC có sẵn ở edition thực tế.
- `metric_relabel_configs`/`write_relabel_configs` áp dụng ở đúng stage.
- Grafana Query History/snapshots/datasource permission behavior theo version và organization settings.
- Alertmanager integrations và retention ở từng receiver.
- Các backend Thanos/Mimir/VictoriaMetrics có retention, query isolation và delete APIs khác nhau.

**Không nên suy ra rằng bất kỳ hệ thống nào đã “bảo mật toàn diện” chỉ vì sử dụng HTTPS hoặc đã xóa một label trong panel.** Tài liệu chính thức xác nhận từng khả năng kỹ thuật; đánh giá tuân thủ bảo mật cần dựa trên **data classification, cấu hình thực tế, quyền truy cập, storage copies và threat model** của hệ thống.

## 40. Tổng kết và cách kết thúc lab

### Thu hồi containers nhưng không tự động xóa dữ liệu

Trong thư mục `prometheus-sensitive-labels-lab`:

```bash
docker compose down
```

Lệnh dừng/xóa containers/network, **giữ các named volumes TSDB** theo mặc định. Vì RAW volume chứa những **fake sensitive values**, bạn có thể muốn xóa **chính volumes của demo** sau khi hoàn tất bài và kiểm tra không có dữ liệu cần giữ; phải xác minh đúng Compose project/volume ownership trước khi dùng lệnh destructive như `docker compose down --volumes`. **Không dùng lệnh xóa volumes cho bất kỳ production/shared project nào**.

### 10 điều phải nhớ

1. **Không phát secrets/PII trong metric names, labels, HELP, exemplar attributes hoặc values từ đầu.**
2. **Raw exporter `/metrics` là một bề mặt lộ riêng**, không được bảo vệ chỉ bằng metric relabel ở Prometheus.
3. **Target relabel** quản lý discovery metadata; **metric relabel** chặn samples trước local ingestion; **write relabel** chỉ giới hạn bản sao remote.
4. **`labeldrop` không aggregate values** và có thể tạo duplicate time series khi xóa nhãn phân biệt các nguồn.
5. **PromQL `sum` hoặc Grafana ẩn một column không xóa dữ liệu đã nằm trong TSDB**.
6. **Prometheus Query API có `/series`, `/labels` và label-values endpoints**, không chỉ Query API/panels.
7. **Grafana dashboard folder permissions không thay thế datasource/query authorization**.
8. **Query logs, proxy logs, Alertmanager/webhooks, snapshots và remote storage đều là bản sao cần bảo vệ**.
9. **Dữ liệu đã lộ trong quá khứ có thể vẫn còn**; với credential thật phải revoke/rotate và xử lý incident trên tất cả bản sao.
10. **Kiểm chứng từ instrumentation đến Query API**, dùng synthetic fixtures và xác nhận metrics vận hành vẫn đúng sau filtering.

### Bảng quyết định ngắn

| Vấn đề | Hướng xử lý ưu tiên |
| --- | --- |
| API key bị gắn vào label | Sửa source/rotate key; chặn metric family, rà TSDB/remote/log copies |
| Email/ID ở request path | Instrumentation dùng route template; không ghi raw path |
| Kubernetes Pod labels bị phát tán | Bỏ `labelmap` rộng, chọn metadata allowlist và sửa Pod manifests |
| OTel resource attrs chứa khách hàng | Loại tại SDK/Collector, kiểm tra `target_info` và backend |
| Metric legacy chứa PII không sửa ngay được | Drop cả family trước local ingestion; thay bằng metric aggregate an toàn |
| Chỉ muốn cho viewers thấy KPIs | Datasource/backend riêng chỉ chứa aggregated metrics đã duyệt |
| Query log ghi secret | Ngừng log fields nhạy cảm, hạn chế truy cập, rotate/revoke và remediation |
| Alert gửi PII sang chat | Tắt template unsafe, inventory recipients/copies, thay bằng safe labels |
| Vừa thêm filter nhưng lịch sử còn | Làm incident/retention/remediation trên TSDB và tất cả remote/backups |
| Scanner CI phát hiện label nhạy cảm | Log policy/key/count với values redacted, sửa ở nguồn |

**Kết luận:** **Ngăn lộ dữ liệu nhạy cảm qua nhãn, kết quả truy vấn hoặc nhật ký** là yêu cầu **end-to-end**, không phải một lựa chọn giao diện của Prometheus hay Grafana. Thiết kế đúng bắt đầu từ **instrumentation không chứa PII/secrets**, tiếp theo là discovery metadata allowlist, metric relabeling trước ingest, hạn chế exporter/API access, datasource/tenant isolation, kiểm soát alert notifications và xử lý query/proxy logs an toàn. Khi đã có dữ liệu trong TSDB, một query aggregate hoặc labeldrop không thể thu hồi các bản sao trong WAL, blocks, snapshots, remote stores, Grafana hay chat. Hệ thống đáng tin cậy cần **data classification, kiểm thử negative với dữ liệu giả, giám sát metrics còn hợp lệ, kiểm kê bản sao và incident response có chủ sở hữu**, để observability tiếp tục giúp vận hành mà không trở thành một kênh rò rỉ dữ liệu mới.
