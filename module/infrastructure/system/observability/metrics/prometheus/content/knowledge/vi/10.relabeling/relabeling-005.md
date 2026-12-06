# Thay nhãn bằng replace và chuyển metadata thành nhãn lưu trữ

## 1. Từ metadata tạm thời đến nhãn truy vấn được

Giả sử Prometheus tìm thấy một Pod Kubernetes và nhận metadata:

~~~text
__address__="10.42.1.17:8080"
__meta_kubernetes_namespace="payments"
__meta_kubernetes_pod_label_app="checkout"
__meta_kubernetes_pod_label_team="platform"
__meta_kubernetes_pod_name="checkout-7cf8b9d85f-x2m4q"
~~~

Nhóm vận hành muốn tính request/giây cho từng `service` và `namespace`, hoặc tạo dashboard Grafana chia theo `team`. Nhưng các labels `__meta_kubernetes_*` chỉ tồn tại trong giai đoạn **khám phá và tái gán nhãn target**; Prometheus không tự giữ chúng trong TSDB. Làm sao biến dữ liệu discovery thành các chiều truy vấn ổn định?

Giải pháp cốt lõi là dùng hành động **`replace` trong `relabel_configs`** để chép hoặc chuyển đổi giá trị metadata sang các nhãn thông thường như `service`, `namespace` và `team` **trước khi scrape**.

Bài thuộc chương **Tái gán nhãn** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Kỹ thuật này nối service discovery với scrape, PromQL, recording/alerting rules, Grafana, TSDB và chính sách thiết kế nhãn/cardinality. Bài tập trung vào **replace và việc lưu các nhãn có nguồn từ metadata**, thay vì toàn bộ thao tác relabel khác.

Mục tiêu học tập:

- Giải thích đầu vào, regex, replacement và đầu ra của hành động `replace`.
- Chuyển một hoặc nhiều nhãn `__meta_*` thành labels truy vấn được trong TSDB.
- Hiểu tác động của `source_labels`, `separator`, `regex`, `target_label`, `replacement` và thứ tự quy tắc.
- Phân biệt target relabeling với metric relabeling và external labels.
- Kiểm chứng qua trang Service Discovery, Targets, API và PromQL.
- Biết khi nào **không nên** lưu metadata vì bảo mật, churn hoặc cardinality.

## 2. Replace nằm ở đâu trong đường đi một phép đo?

~~~mermaid
flowchart TD
    D["Service discovery: target và metadata"] --> R["relabel_configs: replace, keep, drop"]
    R --> K{"Có giữ target?"}
    K -->|Không| X["Bỏ target; không gửi HTTP scrape"]
    K -->|Có| I["Loại metadata nội bộ __* chưa được chuyển"]
    I --> S["HTTP scrape /metrics"]
    S --> L["Ghép target labels với metric labels"]
    L --> M["metric_relabel_configs: xử lý samples"]
    M --> T[("TSDB: time series + samples")]
    T --> Q["PromQL / Grafana / recording và alerting rules"]
~~~

Pipeline có ba giai đoạn cần phân biệt:

1. **Discovery:** các cơ chế như Kubernetes SD, file SD, DNS SD hoặc `static_configs` tạo ra targets và nhãn ban đầu. Kubernetes SD có thể tạo nhiều nhãn tạm `__meta_kubernetes_*`.
2. **Target relabeling:** `relabel_configs` chạy **trước HTTP scrape**. Khi rule `replace` tạo `namespace="payments"`, nhãn đó được giữ và sau này gắn vào các series của target.
3. **Metric relabeling:** `metric_relabel_configs` chạy **sau scrape, trước ingest vào TSDB**. Giai đoạn này không còn trực tiếp nhìn thấy phần lớn metadata discovery nội bộ.

Vì vậy:

~~~promql
# Thường không đúng: metadata nội bộ đã bị loại khi lưu.
http_requests_total{__meta_kubernetes_namespace="payments"}

# Đúng khi đã có quy tắc replace tạo nhãn namespace.
http_requests_total{namespace="payments"}
~~~

Một label nguồn và một label đích **không phải hai bản sao lịch sử**. Nếu chỉ có `__meta_*` mà không chuyển, time series đã lưu sẽ không chứa metadata ấy.

## 3. Cấu trúc chuẩn của hành động replace

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [__meta_kubernetes_pod_label_app]
    separator: ";"
    regex: "(.+)"
    target_label: service
    replacement: "$1"
~~~

| Trường | Cách hoạt động | Mặc định |
| --- | --- | --- |
| `action` | Loại thao tác, ở đây thay giá trị nhãn đích khi regex khớp | `replace` |
| `source_labels` | Các nhãn nguồn cần đọc theo thứ tự | Danh sách rỗng |
| `separator` | Chuỗi nối các giá trị nguồn nếu có nhiều nhãn | `;` |
| `regex` | Biểu thức chính quy khớp đầu vào đã nối | `(.*)` |
| `target_label` | Tên nhãn được ghi sau khi thay | Bắt buộc cho `replace` |
| `replacement` | Mẫu thay thế, cho phép dùng capture groups | `$1` |

Diễn giải ví dụ:

~~~text
Nhãn nguồn:  __meta_kubernetes_pod_label_app = "checkout"
source_labels tạo đầu vào cho regex: "checkout"
regex "(.+)" khớp và capture group 1 = "checkout"
replacement "$1" → "checkout"
Kết quả trên target: service = "checkout"
~~~

Nếu regex **không khớp**, rule replace không cập nhật target label. Nếu đã có một nhãn đích từ quy tắc trước, việc một regex không khớp không tự xóa nhãn đó; cần thiết kế rõ thứ tự và giá trị mặc định.

### 3.1. `(.+)` và `(.*)` khác nhau

`(.+)` chỉ khớp chuỗi **không rỗng**, hữu ích khi label nguồn có thể vắng mặt. `(.*)` khớp cả chuỗi rỗng. Nếu muốn copy metadata chỉ khi có giá trị, nên khai báo:

~~~yaml
source_labels: [__meta_kubernetes_pod_label_team]
regex: "(.+)"
target_label: team
replacement: "$1"
~~~

Khi Pod không có label `team`, giá trị đầu vào rỗng và rule **không tạo nhãn `team` mới**. Nếu dùng `(.*)`, rule có thể ghi giá trị rỗng; trong ngữ cảnh nhãn Prometheus, giá trị rỗng thường được xử lý tương đương nhãn vắng mặt. Đừng dùng nhãn rỗng để biểu diễn một trạng thái nghiệp vụ quan trọng mà không có quy ước rõ.

### 3.2. Regex relabel được khớp toàn chuỗi

Prometheus dùng regex dựa trên RE2 và các biểu thức relabel được **neo vào toàn bộ chuỗi đầu vào** theo mặc định:

~~~text
regex: "checkout"
input: "checkout"       → khớp
input: "checkout-v2"    → không khớp
~~~

Muốn khớp một họ giá trị phải viết regex phù hợp, ví dụ `(checkout.*)`. Không sử dụng kiểu regex quá rộng chỉ để “có dữ liệu”: metadata bất ngờ xuất hiện có thể bị copy thành labels không được review.

### 3.3. Quy tắc được xử lý tuần tự

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [discovery_app]
    regex: "(.+)"
    target_label: service
    replacement: "$1"

  - action: replace
    source_labels: [service]
    regex: "(checkout|payments-api)"
    target_label: critical_service
    replacement: "true"
~~~

Rule thứ hai đọc `service` **vừa được tạo** bởi rule thứ nhất. Với `service="checkout"`, nhãn `critical_service="true"` xuất hiện. Nếu đảo hai rule, kết quả có thể khác vì lúc xử lý rule thứ hai, `service` chưa tồn tại. Trong ví dụ, `discovery_app` là label mô phỏng do cấu hình cung cấp, không phải metadata Kubernetes.

Một rule khác ghi cùng `target_label` có thể ghi đè kết quả rule trước. Vì vậy thứ tự của `relabel_configs` là một phần quan trọng của thiết kế và cần được review như logic code.

## 4. Chuyển metadata Kubernetes thành nhãn bền vững

Giả sử metadata của Pod:

~~~text
__meta_kubernetes_namespace = "payments"
__meta_kubernetes_pod_label_app = "checkout"
__meta_kubernetes_pod_label_team = "platform"
__meta_kubernetes_pod_name = "checkout-7cf8b9d85f-x2m4q"
~~~

Để giữ ba chiều cần dùng:

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [__meta_kubernetes_namespace]
    regex: "(.+)"
    target_label: namespace
    replacement: "$1"

  - action: replace
    source_labels: [__meta_kubernetes_pod_label_app]
    regex: "(.+)"
    target_label: service
    replacement: "$1"

  - action: replace
    source_labels: [__meta_kubernetes_pod_label_team]
    regex: "(.+)"
    target_label: team
    replacement: "$1"
~~~

Nhãn trên target sau replace:

~~~text
namespace="payments"
service="checkout"
team="platform"
~~~

Khi nhãn `__meta_*` chưa được chuyển, nó sẽ bị loại sau giai đoạn target relabeling. Những nhãn thường vừa tạo không bị loại tự động và có thể đi vào TSDB cùng các samples. Đây là bản chất của việc **chuyển metadata thành nhãn lưu trữ**.

### 4.1. Chọn lọc nhãn, không copy toàn bộ metadata

Một hành động `labelmap` có thể đổi tên hàng loạt labels khớp pattern. Nhưng không nên tự động đưa mọi `__meta_kubernetes_pod_label_*` hoặc annotations vào TSDB:

- Có thể gồm labels tên người dùng, mã khách hàng, URL nội bộ hoặc dữ liệu nhạy cảm.
- Labels thay đổi theo deployment, Pod UID hoặc metadata động gây series churn.
- Nhiều nhãn tăng mức phức tạp của bộ labels và có thể tạo collisions.
- Các nhãn không cần thiết lan vào Grafana, recording/alerting rules, remote write và hệ thống lưu trữ khác.

Hành động `replace` được liệt kê từng nguồn/đích rõ ràng giúp review dễ hơn. Chỉ giữ các chiều phân tích/định tuyến cần thiết, có số giá trị hợp lý và đã được chủ sở hữu hệ thống phê duyệt.

### 4.2. Metadata chỉ có khi discovery thực sự cung cấp

Nếu dùng:

~~~yaml
static_configs:
  - targets: ["localhost:9090"]
~~~

thì **không** tự sinh `__meta_kubernetes_namespace`, vì đây là static job chứ không phải Kubernetes discovery. Một rule lấy nhãn ấy có thể hợp lệ về cú pháp nhưng **không tạo nhãn đích** do nguồn trống.

Các nhãn metadata Kubernetes bị ảnh hưởng bởi `role` và các đối tượng có thật trong cluster. Nhãn Pod có tên `app` sẽ có metadata dạng `__meta_kubernetes_pod_label_app` nếu discovery cung cấp nó; tên Kubernetes labels có dấu phân cách có thể được chuẩn hóa trong tên metadata label. Không suy đoán tên `__meta_*` từ ứng dụng nếu chưa kiểm tra ở Service Discovery.

## 5. Dùng nhiều source labels, separator và capture groups

### 5.1. Ghép namespace và ứng dụng

Tạo `workload="payments/checkout"` từ hai nguồn:

~~~yaml
relabel_configs:
  - action: replace
    source_labels:
      - __meta_kubernetes_namespace
      - __meta_kubernetes_pod_label_app
    separator: ";"
    regex: "([^;]+);([^;]+)"
    target_label: workload
    replacement: "$1/$2"
~~~

Với namespace `payments` và app `checkout`:

~~~text
input: "payments;checkout"
capture 1: "payments"
capture 2: "checkout"
replacement "$1/$2": "payments/checkout"
target label: workload="payments/checkout"
~~~

`separator: ";"` là giá trị mặc định. Pattern trên yêu cầu hai giá trị không rỗng và không chứa dấu `;`. Nếu metadata thiếu hoặc dùng ký tự phân cách ấy trong giá trị, pattern không khớp; phải chọn quy tắc tương ứng với dữ liệu thực tế thay vì tạo kết quả sai.

### 5.2. Chuẩn hóa tên môi trường

Khi nguồn có thể cung cấp `prod` hoặc `production`:

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [discovery_environment]
    regex: "(prod|production)"
    target_label: environment
    replacement: "production"

  - action: replace
    source_labels: [discovery_environment]
    regex: "(dev|development)"
    target_label: environment
    replacement: "development"
~~~

Đối với `discovery_environment="prod"`, kết quả là `environment="production"`. Với `qa`, cả hai rules đều không khớp. Phải có chính sách cho metadata ngoài danh sách: bỏ target, đặt nhóm `unknown` có kiểm soát hoặc tạo cảnh báo về schema. Đừng tự gán `production` khi metadata không rõ nguồn.

### 5.3. Ghi đè instance không đúng có thể phá định danh

Prometheus thường gán `instance` từ địa chỉ target `__address__` sau relabeling nếu nhãn này chưa được đặt. Một cách đổi sang Pod name:

~~~yaml
relabel_configs:
  - action: replace
    source_labels: [__meta_kubernetes_pod_name]
    regex: "(.+)"
    target_label: instance
    replacement: "$1"
~~~

Việc này có thể giúp đọc dashboard, nhưng Pod name thay đổi khi rollout và có thể trùng giữa namespaces. Nếu các replicas có cùng bộ `job`/`instance` và các labels khác, các samples có nguy cơ trùng danh tính hoặc gây kết quả không đáng tin cậy. Thường nên giữ `instance` đủ phân biệt targets và thêm `pod` riêng khi thực sự cần, rồi tổng hợp theo `service`/`namespace`.

## 6. Ví dụ Kubernetes SD: replace metadata thật

Ví dụ sau giả định Prometheus được cấp quyền Kubernetes API/RBAC phù hợp và Pods có cổng metrics có thể truy cập. Cấu hình tập trung vào **lọc Pod và sao chép metadata**, chưa phải cấu hình triển khai hoàn chỉnh cho mọi cluster.

~~~yaml
scrape_configs:
  - job_name: kubernetes-pods
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      - action: keep
        source_labels:
          - __meta_kubernetes_pod_annotation_prometheus_io_scrape
        regex: "true"

      - action: replace
        source_labels: [__meta_kubernetes_namespace]
        regex: "(.+)"
        target_label: namespace
        replacement: "$1"

      - action: replace
        source_labels: [__meta_kubernetes_pod_label_app]
        regex: "(.+)"
        target_label: service
        replacement: "$1"

      - action: replace
        source_labels: [__meta_kubernetes_pod_label_team]
        regex: "(.+)"
        target_label: team
        replacement: "$1"
~~~

Pod metadata liên quan:

~~~yaml
metadata:
  labels:
    app: checkout
    team: platform
  annotations:
    prometheus.io/scrape: "true"
~~~

**Điều kiện áp dụng:** Kubernetes role `pod` có thể tạo nhiều targets theo ports/containers. Chỉ lọc annotation như trên **chưa bảo đảm** tất cả targets đều trỏ đến đúng metrics port. Production cần thêm điều kiện port/container, `metrics_path`, `scheme`, TLS/auth và network policies phù hợp. Đoạn YAML chỉ minh họa chính xác thao tác `replace` với metadata thực.

### 6.1. Nhãn qua từng giai đoạn

| Thời điểm | Ví dụ labels |
| --- | --- |
| Discovery | `__meta_kubernetes_namespace="payments"`, `__meta_kubernetes_pod_label_app="checkout"`, `__meta_kubernetes_pod_label_team="platform"` |
| Sau replace | `namespace="payments"`, `service="checkout"`, `team="platform"` và metadata nội bộ tạm thời |
| Sau loại nhãn nội bộ | Các nhãn `namespace`/`service`/`team` còn; `__meta_*` không còn |
| Sau ingest | Samples mang các nhãn trên cùng `job`, `instance`, labels metric ứng dụng |
| Khi truy vấn | PromQL có thể lọc `{namespace="payments",service="checkout"}` |

Ví dụ ứng dụng công bố:

~~~text
http_requests_total{route="/checkout",code="200"} 1274
~~~

Series sau scrape có thể tương đương:

~~~text
http_requests_total{
  job="kubernetes-pods",
  instance="10.42.1.17:8080",
  namespace="payments",
  service="checkout",
  team="platform",
  route="/checkout",
  code="200"
} 1274
~~~

Đây là biểu diễn nhiều dòng để dễ đọc. `route`, `code` đến từ ứng dụng; `service`, `namespace`, `team` đến từ metadata discovery qua `replace`.

## 7. Lab không cần Kubernetes: replace nhãn từ static_configs

Lab dùng Docker Compose, một ứng dụng Python và Prometheus. Ta tạo **nhãn nguồn mô phỏng `discovery_*`** trong `static_configs`, dùng `replace` chuyển chúng thành `service`, `environment`, `team` rồi xóa nhãn nguồn mô phỏng. Khác với `__meta_*`, `discovery_*` là nhãn thường nên phải tự loại nếu không muốn nó lưu vào TSDB.

Cần Docker/Compose và kết nối tải image/thư viện. Các file dưới đây chỉ là ví dụ để người học tạo trong **thư mục lab riêng**. Không cần ghi thêm file vào module bài học.

### 7.1. File app.py

~~~python
import random
import time
from prometheus_client import Counter, start_http_server

REQUESTS = Counter(
    "demo_http_requests",
    "Total finished demo requests.",
    ["route", "code"],
)

REQUESTS.labels(route="/checkout", code="200")
REQUESTS.labels(route="/checkout", code="500")
start_http_server(8000, addr="0.0.0.0")

while True:
    code = "500" if random.random() < 0.08 else "200"
    REQUESTS.labels(route="/checkout", code=code).inc()
    time.sleep(0.5)
~~~

Counter Python công bố thành `demo_http_requests_total`. Code ứng dụng **không khai báo** `service`, `environment` hoặc `team`.

### 7.2. File prometheus.yml

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: relabel-demo
    static_configs:
      - targets: ["localhost:9090"]
        labels:
          discovery_service: prometheus
          discovery_environment: lab
          discovery_team: platform

      - targets: ["sample-app:8000"]
        labels:
          discovery_service: checkout
          discovery_environment: staging
          discovery_team: payments

    relabel_configs:
      - action: replace
        source_labels: [discovery_service]
        regex: "(.+)"
        target_label: service
        replacement: "$1"

      - action: replace
        source_labels: [discovery_environment]
        regex: "(.+)"
        target_label: environment
        replacement: "$1"

      - action: replace
        source_labels: [discovery_team]
        regex: "(.+)"
        target_label: team
        replacement: "$1"

      # Gỡ nhãn nguồn mô phỏng, sau khi đã copy sang labels mới.
      - action: labeldrop
        regex: "discovery_.*"
~~~

Ở đây có **hai static target groups**. Các quy tắc `replace` chạy trước; `labeldrop` chạy sau. Cả hai targets vẫn phân biệt bởi `instance` và `job`, nên thao tác bỏ các nhãn `discovery_*` không làm chúng trùng nhau. Trong môi trường khác, không tùy tiện `labeldrop` những nhãn đang cần để phân biệt các series.

**Tại sao lab phải dùng `labeldrop`?** Vì `discovery_*` là nhãn bình thường và sẽ được giữ nếu không bị xóa. Trong Kubernetes, `__meta_*` là nhãn nội bộ và tự bị loại sau target relabeling; không cần lặp lại cùng một bước `labeldrop`.

### 7.3. File compose.yaml

~~~yaml
services:
  sample-app:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:8000:8000"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus-data:
~~~

`localhost:9090` trong Prometheus job là loopback của container **Prometheus**; `sample-app:8000` là hostname service trong mạng Compose. Cổng host bind `127.0.0.1` phục vụ lab local; không công khai Prometheus API hoặc exporter ra Internet. Với production, cần pin image versions, build dependencies cố định và thiết lập auth/TLS/network/TSDB retention theo quy định.

### 7.4. Khởi chạy và quan sát labels

~~~bash
docker compose up -d
docker compose ps
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

`promtool check config` chỉ kiểm tra cấu trúc/cú pháp, không bảo đảm target HTTP hoạt động. Ứng dụng Python có thể cần thời gian tải dependency, nên target app có thể tạm thời DOWN lúc startup.

Mở từ máy host:

~~~text
http://127.0.0.1:9090/service-discovery
http://127.0.0.1:9090/targets
~~~

Ở trang Service Discovery (tên menu có thể thay đổi theo phiên bản), so sánh **discovered labels** với **target labels sau relabeling**:

| Target | Nhãn nguồn | Nhãn sau replace |
| --- | --- | --- |
| `localhost:9090` | `discovery_service="prometheus"`, `discovery_environment="lab"`, `discovery_team="platform"` | `service="prometheus"`, `environment="lab"`, `team="platform"` |
| `sample-app:8000` | `discovery_service="checkout"`, `discovery_environment="staging"`, `discovery_team="payments"` | `service="checkout"`, `environment="staging"`, `team="payments"` |

Sau `labeldrop`, `discovery_*` không còn trên bộ target labels cuối. `job="relabel-demo"` và `instance` vẫn tồn tại.

Thử các truy vấn:

~~~promql
# Targets với nhãn đã được tạo.
up{job="relabel-demo"}

# Chỉ target checkout sau replace.
up{job="relabel-demo",service="checkout",environment="staging"}

# Counter do app xuất, đã được gắn nhãn target.
demo_http_requests_total{service="checkout",team="payments"}

# Tốc độ request/giây theo labels được tạo từ metadata.
sum by (service, environment) (
  rate(demo_http_requests_total[1m])
)

# Truy vấn này không còn match vì đã labeldrop nhãn mô phỏng.
up{discovery_service="checkout"}
~~~

Nếu target app đã UP nhưng `rate()` trả rỗng, cần có ít nhất hai samples phù hợp trong cửa sổ. Với lab scrape mỗi 10 giây, chờ vài chu kỳ rồi chạy lại. Truy vấn cuối rỗng là **kết quả mong đợi** sau khi bỏ nhãn nguồn, không phải bằng chứng mất target.

### 7.5. Kiểm tra HTTP API

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="relabel-demo"}'
~~~

API Targets thường cho biết `discoveredLabels`, `labels`, `scrapeUrl`, `health` và `lastError`. API Query cho biết labels của các instant-vector samples đã lưu. Từ đó xác định được **nhãn mất ở discovery, target relabeling hay ingest/query**.

### 7.6. Đổi metadata, quan sát series mới

Thử thay `discovery_team: payments` bằng `discovery_team: checkout-platform` trong cấu hình **lab**:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
docker compose restart prometheus
~~~

Sau scrape, các series mới mang `team="checkout-platform"`; series cũ `team="payments"` có thể vẫn được xem qua truy vấn lịch sử trong thời hạn retention. Prometheus **không sửa nhãn của samples đã lưu trước đó**. Đây là lý do không nên thay các nhãn không cần thiết sau mỗi lần rollout.

Kết thúc lab:

~~~bash
docker compose down
~~~

Lệnh trên mặc định không xóa named volumes. Khi cần giữ dữ liệu TSDB để quan sát các thay đổi label qua thời gian, đừng sử dụng tùy chọn xóa volume.

## 8. Replace trong metric relabeling và external labels

### 8.1. Metric relabeling là giai đoạn khác

`metric_relabel_configs` có thể dùng `replace` để đổi **nhãn trên các metric series từ exporter** sau scrape:

~~~yaml
scrape_configs:
  - job_name: legacy-app
    static_configs:
      - targets: ["legacy-exporter.internal.example:9100"]
    metric_relabel_configs:
      - action: replace
        source_labels: [http_method]
        regex: "(.+)"
        target_label: method
        replacement: "$1"

      - action: labeldrop
        regex: "http_method"
~~~

Ví dụ đổi nhãn `http_method` thành `method`, nhưng **không sửa nội dung endpoint nguồn**. Nếu nhiều series chỉ khác ở nhãn bị bỏ, việc `labeldrop` có thể gây trùng định danh series và lỗi ingest. Với những schema cũ, sửa instrumentation gốc thường bền vững hơn.

**Không thể đọc trực tiếp `__meta_kubernetes_*` trong `metric_relabel_configs`**, vì metadata nội bộ đã bị loại ở cuối target relabeling. Muốn đưa discovery metadata vào series, dùng `relabel_configs` để sao chép sang nhãn thông thường trước.

### 8.2. External labels không thay thế target replace

`external_labels` được Prometheus dùng khi giao tiếp với các hệ thống bên ngoài trong những luồng như remote write, federation hoặc alerts, tùy hành vi cụ thể. Nó **không tự chuyển metadata riêng của từng target thành nhãn truy vấn được trong local TSDB**.

Nếu muốn chạy:

~~~promql
sum by (namespace, service) (
  rate(http_requests_total[5m])
)
~~~

thì `namespace` và `service` phải tồn tại trên series đầu vào. Với Kubernetes discovery, hãy ánh xạ chúng bằng target `replace`, không mong `external_labels` tự gắn các chiều riêng cho từng Pod.

## 9. Cardinality, an toàn thông tin và rules

### 9.1. Metadata nên chọn lọc

| Metadata | Nhãn đích có thể dùng | Rủi ro/cân nhắc |
| --- | --- | --- |
| Namespace | `namespace` | Hữu ích phân vùng vận hành |
| Nhãn ứng dụng đã chuẩn hóa | `service` | Hữu ích tính SLI và dashboards |
| Môi trường được chuẩn hóa | `environment` | Tập giá trị nhỏ và ổn định |
| Nhãn owner/team có quản lý | `team` | Có thể phục vụ alert routing |
| Pod name | `pod` (khi cần) | Pod thay đổi sau rollout, tạo series churn |
| Pod UID/container ID/deployment hash | Hạn chế | Có thể gây nhiều series mới qua vòng đời |
| Email, user ID, request ID | **Không copy** | Dữ liệu nhạy cảm và cardinality cao |
| Token, password, API key | **Tuyệt đối không** | Bí mật có thể lan vào TSDB/API/alerts |
| Toàn bộ annotations động | Tránh sao chép hàng loạt | Dễ lộ metadata và tạo labels không kiểm soát |

Một metric có 40 instances × 30 routes × 5 status classes có thể tạo **6.000 series** khi mọi tổ hợp tồn tại. Với scrape interval 15 giây, tối đa khoảng **24.000 samples/phút** đối với metric đó trong trạng thái liên tục xuất đầy đủ. Nếu thêm `request_id`, tập giá trị biến đổi theo từng request và số series có thể tăng không kiểm soát.

Một nhãn `team` có 5 giá trị không tự nhân số series hiện tại nếu mỗi target chỉ nhận một giá trị. Tuy nhiên **thay đổi giá trị** vẫn tạo series identity mới, gây churn và tăng dữ liệu lịch sử. Cần đo số series hiện hành, churn và độ nặng truy vấn thay vì chỉ đếm label keys.

### 9.2. Kết quả replace được dùng trong rules

Sau khi `service`/`namespace` tồn tại trên samples, có thể dùng:

~~~yaml
groups:
  - name: request-traffic
    rules:
      - record: namespace_service:http_requests:rate5m
        expr: |
          sum by (namespace, service) (
            rate(http_requests_total[5m])
          )
~~~

Recording rule tạo series kết quả theo các labels đã chọn. Với alerting:

~~~yaml
groups:
  - name: scrape-alerts
    rules:
      - alert: TargetScrapeFailed
        expr: up{job="kubernetes-pods"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được {{ $labels.service }} tại {{ $labels.namespace }}"
          description: "Kiểm tra Service Discovery, Targets và lỗi scrape."
~~~

Vì `up` mang target labels sau relabeling, các thông tin `service`/`namespace` có thể được dùng trong alerts. Không chép nhãn nhạy cảm vào annotations hoặc notifications. Alert `up=0` không đảm bảo bắt được trường hợp target biến mất hẳn khỏi discovery hay Prometheus ngừng chạy; phải bổ sung expected targets/external monitoring khi cần.

## 10. Các lỗi replace thường gặp

| Dấu hiệu | Lý do có thể | Cách kiểm tra |
| --- | --- | --- |
| Config bị từ chối | Sai YAML, sai tên field, `target_label` không hợp lệ | `promtool check config` và logs |
| Không có `service` | Nguồn metadata vắng mặt/sai tên hoặc regex không khớp | Trang Service Discovery, `discoveredLabels` |
| Static job không có `__meta_kubernetes_*` | Metadata đó chỉ xuất hiện từ Kubernetes SD | Kiểm tra loại discovery đang dùng |
| Nhãn đích rỗng | Source rỗng hoặc dùng regex cho phép chuỗi rỗng | Dùng `(.+)` và xử lý giá trị thiếu rõ ràng |
| Rule sau không tạo kết quả | Thứ tự sai, rule trước không tạo nhãn nguồn | Kiểm tra từng quy tắc theo thứ tự |
| Target bị loại | Rule `keep`/`drop` trước scrape loại target | Xem discovery và nhãn nguồn |
| Target DOWN | Đổi `__address__`, scheme/path sai hoặc HTTP/TLS/auth lỗi | `scrapeUrl` và `lastError` ở Targets |
| `instance` bị trùng | Replace thành tên không phân biệt replicas | Giữ target identity duy nhất |
| App metric mất `environment` | Collision với exporter/honor_labels hoặc metric relabel xử lý lại | Xem target labels và metric labels |
| Query lọc `__meta_*` rỗng | Metadata tạm đã bị loại | Lọc theo nhãn bền vững sau replace |
| Nhãn `discovery_*` còn trong lab | Chưa nạp rule `labeldrop` hoặc config chưa reload | Kiểm tra YAML đang được dùng và labels sau relabel |
| TSDB tăng rất nhanh | Sao chép metadata biến động, Pod UID, nhãn nhạy cảm | Đo `prometheus_tsdb_head_series`, labels và churn |

### 10.1. Quy trình tìm lỗi theo từng chặng

1. Xác nhận Prometheus đã nạp đúng cấu hình. `promtool check config` chỉ kiểm tra cấu trúc, không bảo đảm metadata từ runtime phù hợp.
2. Xem Service Discovery hoặc `/api/v1/targets` để biết **discovered labels** và source label thực tế.
3. Đi từng rule `replace` theo thứ tự, xác định đầu vào từ `source_labels` + `separator`, regex match và kết quả `replacement`.
4. Xem bộ **target labels sau relabeling**; kiểm tra rule `keep/drop` hoặc `labeldrop` nằm sau có xóa mất dữ liệu.
5. Xác nhận `/targets` báo UP và đọc `lastError` nếu DOWN.
6. Truy vấn `up` và raw metric để xác minh target labels thực sự được ingest.
7. Sau cùng mới điều tra PromQL aggregation, recording rules, time range/legend của Grafana.

## 11. Câu hỏi và bài tập tự kiểm tra

1. Tại sao `__meta_kubernetes_namespace` không được truy vấn trực tiếp từ các samples trong TSDB? Cần rule nào để có nhãn `namespace`?
2. `regex: "(.+)"` xử lý nhãn nguồn thiếu khác `regex: "(.*)"` ra sao?
3. Dùng `source_labels`, `separator` và `replacement` thế nào để ghép `namespace="payments"` với `app="checkout"` thành `workload="payments/checkout"`?
4. Vì sao thứ tự hai rules `replace` có thể thay đổi kết quả? Cho một ví dụ.
5. Điều gì xảy ra khi một static job dùng `source_labels: [__meta_kubernetes_pod_label_app]` mà không có Kubernetes SD?
6. `labelmap` hàng loạt có thuận tiện không? Vì sao copy chọn lọc bằng `replace` thường an toàn hơn?
7. Tại sao không đặt rule ánh xạ `__meta_kubernetes_namespace` trực tiếp trong `metric_relabel_configs`?
8. Trong lab, vì sao cần `labeldrop` các labels `discovery_*`, nhưng metadata nội bộ `__meta_*` không cần drop y hệt?
9. Tại sao copy Pod name sang `instance` có thể làm lịch sử bị chia ra các series sau rollout?
10. Khi `up{service="checkout"}` tồn tại mà `http_requests_total{service="checkout"}` rỗng, nên kiểm tra những gì?
11. Một metric có 40 instances, 30 route templates và 5 status classes. Tính số series tối đa và samples/phút ở scrape interval 15 giây; thêm `request_id` ảnh hưởng ra sao?
12. Dù alert `up == 0` không firing, khi nào target có thể đã biến mất hoàn toàn?
13. Phân biệt tác dụng của `external_labels` với target relabeling `replace`.
14. Nêu trình tự so sánh `discoveredLabels`, `labels`, `up` và raw metrics để định vị lỗi.

**Gợi ý trả lời:** (1) `__meta_*` bị loại sau target relabel; copy bằng `replace` sang `namespace`. (2) `(.+)` không khớp chuỗi rỗng. (3) Ghép bằng `;`, regex `([^;]+);([^;]+)`, thay `$1/$2`. (4) Rule sau có thể đọc kết quả rule trước. (5) Không có metadata nguồn nên không tạo đích. (6) Dễ đưa vào TSDB nhãn thừa/nhạy cảm, tăng churn. (7) Metadata đã bị loại trước metric relabel. (8) `discovery_*` là nhãn thường, còn `__meta_*` được xử lý nội bộ. (9) Bộ labels đổi thì identity đổi, dữ liệu cũ không được viết lại. (10) Kiểm tra exposition, metric relabel, tên metric, labels và đủ samples. (11) `40 × 30 × 5 = 6.000` series và khoảng `24.000` samples/phút; request ID gây cardinality cao. (12) Discovery/rule drop xóa target hoặc Prometheus dừng. (13) External labels liên quan trao đổi ngoài, không tự lưu per-target metadata vào local TSDB. (14) Metadata nguồn → target nhãn sau replace → sức khỏe scrape → samples ingest.

## 12. Kết luận và nguồn tham khảo

Hành động **`replace`** cho phép chuyển metadata discovery thành nhãn có ý nghĩa vận hành. Điều kiện cốt lõi là chạy **target relabeling trước scrape**, chọn đúng `source_labels`, regex, `target_label` và `replacement`, đồng thời nhớ rằng thứ tự các rules quan trọng. Sau khi `__meta_*` bị loại, chỉ các nhãn đã được giữ lại dưới tên thông thường mới đi cùng samples vào TSDB.

Thiết kế tốt không phải là lưu được càng nhiều metadata càng tốt. Hãy giữ nhãn có tập giá trị hợp lý, không chứa PII/secret, ổn định để phục vụ PromQL, Grafana và alerting. Khi troubleshoot, lần theo tuyến **discovered labels → relabeling → target labels → scrape → series trong TSDB** thay vì chỉ nhìn kết quả dashboard.

Tài liệu chính thức để đối chiếu cú pháp với phiên bản Prometheus đang chạy:

- [Prometheus configuration: relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config).
- [Prometheus configuration: Kubernetes SD](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#kubernetes_sd_config).
- [Prometheus configuration: scrape_config, static_config, file_sd_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).
- [PromQL querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Metric and label naming practices](https://prometheus.io/docs/practices/naming/).
