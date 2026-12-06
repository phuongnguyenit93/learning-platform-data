# Thu thập nhiều instance ứng dụng với nhãn dịch vụ và môi trường nhất quán

## 1. Bài toán dự án

Một nền tảng thương mại điện tử đang chạy hai dịch vụ `checkout` và `catalog`. Mỗi dịch vụ có hai instance để phục vụ tải và chịu lỗi:

| Dịch vụ | Instance | Môi trường | Nhóm sở hữu |
| --- | --- | --- | --- |
| `checkout` | `checkout-1`, `checkout-2` | `staging` | `payments` |
| `catalog` | `catalog-1`, `catalog-2` | `staging` | `commerce` |

Nhóm SRE cần thu thập metrics từ cả bốn instance trong cùng một Prometheus, sau đó trả lời được các câu hỏi vận hành:

- Instance nào đang được scrape thành công?
- Tổng tốc độ request của từng service là bao nhiêu?
- Môi trường staging có tỷ lệ HTTP 5xx hoặc độ trễ p95 bất thường không?
- Khi một instance dừng, dashboard có chỉ ra đúng service và instance không?
- Khi thêm instance thứ ba, nhãn có tiếp tục nhất quán mà không phải sửa từng dashboard không?
- Khi một metric mới xuất hiện, cấu hình có vô tình tạo cardinality quá lớn không?

Đây là dự án thực hành tổng hợp của module `OBSERVABILITY_METRICS_PROMETHEUS`. Học viên sẽ dựng bốn ứng dụng synthetic, Prometheus, Alertmanager và Grafana; cấu hình scrape, target relabeling, recording/alerting rules; tạo dashboard theo service/environment; phát traffic giả lập; thử lỗi và nghiệm thu.

**Kết quả mong đợi:** mỗi sample ứng dụng đều có một hợp đồng nhãn nhất quán, tối thiểu gồm `job`, `instance`, `instance_id`, `service`, `environment` và các nhãn metric có miền giá trị hữu hạn. Người vận hành có thể tổng hợp theo service/environment hoặc drill down tới một instance mà không phải viết những query riêng cho từng container.

### 1.1. Mục tiêu học tập

Hoàn thành dự án, học viên có thể:

1. Thiết kế một **label contract** chung cho nhiều instance và nhiều service.
2. Phân biệt nhãn do exporter tạo với nhãn target do Prometheus gắn.
3. Dùng static service discovery trong Docker Compose và giải thích cách thay bằng Kubernetes/service discovery động.
4. Dùng `relabel_configs` để tạo `instance_id` ổn định từ địa chỉ target.
5. Giữ `service` và `environment` nhất quán trên mọi series, không lặp logic label trong từng metric.
6. Hiểu thứ tự scrape, target relabeling, scrape, metric relabeling và local TSDB.
7. Tạo recording rules tổng hợp RPS và tỷ lệ lỗi theo service/environment.
8. Tạo alert cho instance DOWN, tỷ lệ lỗi cao và p95 latency cao.
9. Tích hợp Alertmanager và kiểm tra notification qua một webhook sink trong lab.
10. Dựng dashboard Grafana có overview, per-service, per-instance và telemetry health.
11. Kiểm tra label coverage, missing targets, cardinality và tác động của việc thêm instance.
12. Viết runbook và tiêu chí nghiệm thu có bằng chứng.

### 1.2. Phạm vi

| Thành phần | Có trong dự án | Mục đích |
| --- | --- | --- |
| 4 app instances | Có | Cùng một code, cấu hình instance khác nhau |
| Exporter `/metrics` | Có | Counter, Histogram, Gauge synthetic |
| Prometheus | Có | Scrape, discovery, relabeling, TSDB, PromQL |
| Alertmanager | Có | Grouping, routing và gửi webhook |
| Webhook sink | Có | Ghi nhận notification trong console lab |
| Grafana | Có | Datasource và dashboard vận hành |
| Kubernetes Operator | Phần mở rộng | Ánh xạ sang ServiceMonitor/PodMonitor |
| Remote storage | Phần mở rộng | Thảo luận remote_write và label consistency |
| HA Prometheus/Thanos/Mimir | Ngoài lab cơ sở | Hướng mở rộng và các rủi ro dedup |

Lab chỉ dùng dữ liệu giả lập, không kết nối hệ thống thật, không cần credentials production. Các cấu hình mẫu phải được review/pin image versions và secrets trước khi dùng ở môi trường doanh nghiệp.

## 2. Kiến trúc tổng thể

### 2.1. Sơ đồ các thành phần

~~~mermaid
flowchart TB
    subgraph APPS["Docker network: monitoring"]
      C1["checkout-1<br/>app :8080 / metrics :9100"]
      C2["checkout-2<br/>app :8080 / metrics :9100"]
      K1["catalog-1<br/>app :8080 / metrics :9100"]
      K2["catalog-2<br/>app :8080 / metrics :9100"]
    end
    P["Prometheus<br/>service discovery + relabel<br/>scrape + TSDB + rules"]
    AM["Alertmanager<br/>group + route"]
    SINK["Webhook sink<br/>lab notifications"]
    G["Grafana<br/>datasource + dashboard"]
    C1 -->|"scrape"| P
    C2 -->|"scrape"| P
    K1 -->|"scrape"| P
    K2 -->|"scrape"| P
    P -->|"alerts"| AM
    AM -->|"webhook"| SINK
    G -->|"PromQL / HTTP API"| P
~~~

Prometheus chủ động scrape các target; exporter không push metrics vào Prometheus. Ứng dụng expose HTTP API ở port `8080` để tạo request synthetic và endpoint metrics ở port `9100` để Prometheus scrape. Grafana query Prometheus; Alertmanager nhận alerts từ Prometheus rồi gửi webhook tới sink nội bộ.

### 2.2. Luồng dữ liệu và nhãn

~~~text
Application event
  → Python client library Counter/Histogram
  → exporter /metrics
  → Prometheus target discovery
  → relabel_configs (target labels)
  → HTTP scrape + parse
  → metric_relabel_configs (nếu cấu hình)
  → local TSDB
  → PromQL / recording rules
  → Grafana panels
  → alerting rules → Alertmanager → webhook sink
~~~

Nhãn `service`, `environment`, `team` được khai báo ở **target level** trong Prometheus `static_configs`, vì đó là metadata của ứng dụng/target. `instance_id` được tạo từ `__address__` ở target relabel stage. Exporter chỉ phát các labels thuộc từng quan sát như `method`, `code`, `operation`; nó không tự lặp `service` và `environment` ở từng metric.

### 2.3. Ranh giới trách nhiệm

| Thành phần | Chịu trách nhiệm | Không nên dùng để |
| --- | --- | --- |
| Exporter | Định nghĩa metric, type, bounded event labels | Tự đoán cluster/environment từ hostname nếu metadata do platform quản lý |
| Service discovery | Tìm địa chỉ target và metadata | Thay thế hợp đồng metric |
| `relabel_configs` | Chọn/sửa target labels trước scrape | Drop từng sample metric |
| `metric_relabel_configs` | Lọc/sửa sample labels sau scrape, trước local ingestion | Đổi target discovery hoặc gắn nhãn cho target không scrape |
| TSDB | Lưu series/samples | Tự hiểu ý nghĩa service/team |
| PromQL | Chọn, biến đổi và tổng hợp series | Bù dữ liệu chưa từng được scrape |
| Grafana | Query, transform, format và hiển thị | Sửa nhãn gốc đã lưu trong TSDB |
| Alertmanager | Group, route, inhibit, silence và notify | Thu thập metrics hoặc đánh giá PromQL |

## 3. Thiết kế label contract trước khi triển khai

### 3.1. Hợp đồng nhãn mục tiêu

| Label | Nguồn | Ví dụ | Miền giá trị | Mục đích |
| --- | --- | --- | --- | --- |
| `job` | Prometheus scrape config | `app-instances` | Một job name ổn định | Nhóm scrape targets |
| `instance` | Prometheus tự gắn từ target address | `checkout-1:9100` | Một địa chỉ scrape | Nhận diện target endpoint |
| `instance_id` | Target relabeling | `checkout-1` | Một ID ổn định trong lab | Drill down/đối chiếu inventory |
| `service` | Target metadata | `checkout`, `catalog` | Danh sách service đã duyệt | Tổng hợp theo dịch vụ |
| `environment` | Target metadata | `staging` | `dev`, `staging`, `production` theo policy | Phân biệt môi trường |
| `team` | Target metadata | `payments`, `commerce` | Team đã đăng ký | Ownership/routing |
| `method` | Exporter | `GET` | `GET`, `POST` | Phân tích request |
| `code` | Exporter | `200`, `500` | HTTP status class/allowlist | Error ratio |
| `operation` | Exporter | `ok`, `error`, `slow` | Ba thao tác synthetic | Phân biệt kịch bản lab |

Mọi instance của cùng service phải dùng cùng `service` và `environment`. `instance` và `instance_id` khác nhau giữa các target. Nhãn `team` được giữ nhất quán trong phạm vi service; nếu ownership đổi, cần quy trình thay đổi metadata có kiểm soát.

### 3.2. Nhãn nào là identity, nhãn nào là dimension?

Một Prometheus time series được nhận diện bởi **metric name và toàn bộ label set**. Chỉ cần một label value thay đổi, đó là một series khác. Trong dự án:

- `service`, `environment`, `instance_id` là dimensions có cardinality dự kiến hữu hạn.
- `method`, `code`, `operation` là dimensions của metric, cũng có miền hữu hạn.
- `instance` phụ thuộc target inventory; số series tăng theo số instance.
- Không dùng `request_id`, `user_id`, `email`, URL có ID, trace ID hoặc raw exception message làm label.

Ví dụ tốt:

~~~text
app_http_requests_total{
  job="app-instances",
  service="checkout",
  environment="staging",
  instance_id="checkout-1",
  method="GET",
  code="500",
  operation="error"
}
~~~

Ví dụ không tốt:

~~~text
app_http_requests_total{
  user_id="user-849302",
  request_id="req-20261206-...",
  path="/orders/849302"
}
~~~

Ba nhãn động ở ví dụ thứ hai có thể tạo số series gần bằng số requests/users, làm tăng RAM, WAL, disk, query cost và có thể đưa dữ liệu nhạy cảm vào TSDB.

### 3.3. Không lặp metadata ở exporter nếu Prometheus đã sở hữu

Trong dự án, exporter **không** expose `service` và `environment` labels. Prometheus gắn chúng từ target metadata. Điều này giúp:

- Cùng một binary/container được tái sử dụng cho checkout và catalog.
- Thay môi trường bằng scrape metadata mà không đổi code.
- Một quy tắc gắn nhãn thống nhất áp dụng cho tất cả metrics từ target.
- Tránh các instance khai báo sai môi trường khác nhau trong cùng service.

Nếu exporter cố tình phát label `service` trùng với target label, Prometheus mặc định `honor_labels: false` sẽ giữ target label và xử lý label xung đột theo cơ chế `exported_...`. Không dựa vào cơ chế này để chữa schema; tốt nhất thống nhất **một nguồn metadata** và tránh conflict.

### 3.4. Quy tắc chuẩn hóa

- Dùng lowercase và một quy ước tên nhất quán: `checkout`, không trộn `Checkout`/`check-out`.
- `environment` phải đến từ inventory/deployment metadata, không suy đoán từ một phần hostname trong production.
- `instance_id` phải ổn định đủ để điều tra, nhưng không nhúng Pod UID nếu mục tiêu là identity logic lâu dài.
- Không thay `service` bằng `job` nếu một service có nhiều scrape jobs; mỗi nhãn có ý nghĩa riêng.
- Không xóa `service`/`environment` ở `metric_relabel_configs` nếu dashboard, recording rules và alert routing cần chúng.
- Dùng cùng label names/casing ở tất cả services.

## 4. Cấu trúc thư mục dự án

Tạo một thư mục sandbox riêng, ví dụ `prometheus-multi-instance-lab/`:

~~~text
prometheus-multi-instance-lab/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── prometheus/
│   ├── prometheus.yml
│   └── rules/
│       └── app-rules.yml
├── alertmanager/
│   └── alertmanager.yml
├── alert-sink/
│   └── alert_sink.py
└── grafana/
    └── provisioning/
        └── datasources/
            └── prometheus.yml
~~~

Các file trong phần tiếp theo là nội dung mẫu để học viên tạo trong thư mục lab của mình. Bài viết không tạo thêm file trong repository ngoài Markdown được giao. Docker images được pin ở ví dụ để tăng khả năng tái lập; khi triển khai thực tế, chọn phiên bản đã được tổ chức phê duyệt, scan và kiểm thử.

## 5. Xây exporter synthetic dùng chung cho mọi instance

### 5.1. File `app/requirements.txt`

~~~text
prometheus-client==0.21.1
~~~

Pin phiên bản thư viện trong lab để output exposition ổn định hơn. Trong dự án thật, cập nhật dependency theo quy trình lockfile/security review của đội phát triển.

### 5.2. File `app/Dockerfile`

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

ENV PYTHONUNBUFFERED=1
EXPOSE 8080 9100
USER 10001
CMD ["python", "app.py"]
~~~

Image chạy bằng user không phải root. Hai ports: `8080` cho synthetic HTTP app và `9100` cho Prometheus metrics. Chỉ các cổng ứng dụng cần được publish ra host để học viên tạo traffic; metrics port chỉ cần nằm trong Docker network.

### 5.3. File `app/app.py`

~~~python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from prometheus_client import Counter, Gauge, Histogram, start_http_server


APP_INSTANCE = os.environ.get("APP_INSTANCE", "unknown")

# Exporter chỉ phát event dimensions hữu hạn.
# service/environment/instance được Prometheus gắn ở target level.
REQUESTS = Counter(
    "app_http_requests",
    "Synthetic HTTP requests handled by this application instance.",
    ["method", "code", "operation"],
)

REQUEST_DURATION = Histogram(
    "app_request_duration_seconds",
    "Synthetic request duration in seconds.",
    ["method", "operation"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

APP_READY = Gauge(
    "app_ready",
    "Whether this synthetic application process is ready.",
)
APP_READY.set(1)

# Khởi tạo tập label tuples hữu hạn để metric có sample 0 từ startup.
# Đây là lựa chọn có chủ đích cho contract của lab.
for operation, code in (
    ("ok", "200"),
    ("error", "500"),
    ("slow", "200"),
):
    REQUESTS.labels(method="GET", code=code, operation=operation)
    REQUEST_DURATION.labels(method="GET", operation=operation)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/healthz":
            return self.respond(200, "ok\n")

        operations = {
            "/work/ok": ("ok", "200", 0.02),
            "/work/error": ("error", "500", 0.05),
            "/work/slow": ("slow", "200", 0.80),
        }
        if path not in operations:
            return self.respond(404, "not found\n")

        operation, code, delay = operations[path]
        started = time.monotonic()
        time.sleep(delay)
        elapsed = time.monotonic() - started

        REQUESTS.labels(
            method="GET",
            code=code,
            operation=operation,
        ).inc()
        REQUEST_DURATION.labels(
            method="GET",
            operation=operation,
        ).observe(elapsed)

        status = int(code)
        return self.respond(status, f"operation={operation}\n")

    def log_message(self, fmt, *args):
        # Không ghi request path tùy ý hoặc query string vào log.
        print(f"[{APP_INSTANCE}] request completed", flush=True)


if __name__ == "__main__":
    start_http_server(9100, addr="0.0.0.0")
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(f"starting instance={APP_INSTANCE}", flush=True)
    server.serve_forever()
~~~

**Giải thích contract:** `Counter` được khai báo với tên `app_http_requests`; Python client expose tên `_total` là `app_http_requests_total`. Histogram expose `_bucket`, `_sum`, `_count`. Các label tuples được initialize từ startup, nên dashboard có thể quan sát value 0 khi chưa có traffic. Nếu metric không được initialize, absence có thể khác zero; dự án chọn initialize vì `operation` có ba giá trị hữu hạn và metric contract yêu cầu hiện diện.

`service`, `environment`, `team`, `instance_id` không được exporter tạo. Prometheus sẽ gắn chúng vào tất cả scraped series. Nhờ đó cùng image được dùng cho bốn instances mà không tạo nhãn khác nhau do code.

### 5.4. Ba endpoint để sinh traffic

| Endpoint | HTTP status | Độ trễ mô phỏng | Metric labels |
| --- | ---: | ---: | --- |
| `/work/ok` | 200 | khoảng 20 ms | `operation="ok"` |
| `/work/error` | 500 | khoảng 50 ms | `operation="error"` |
| `/work/slow` | 200 | khoảng 800 ms | `operation="slow"` |

`/healthz` không làm tăng request business counters. Các path khác trả 404 và không tạo operation labels mới. Thiết kế này giúp tập label values hữu hạn, có thể kiểm tra histogram và error ratio mà không dùng randomness khó tái hiện.

## 6. Khai báo Prometheus thu thập bốn instances

### 6.1. File `prometheus/prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: app-instances
    honor_labels: false
    static_configs:
      - targets:
          - checkout-1:9100
          - checkout-2:9100
        labels:
          service: checkout
          environment: staging
          team: payments

      - targets:
          - catalog-1:9100
          - catalog-2:9100
        labels:
          service: catalog
          environment: staging
          team: commerce

    relabel_configs:
      - source_labels: [__address__]
        regex: '([^:]+):9100'
        target_label: instance_id
        replacement: '$1'
~~~

### 6.2. Vì sao cấu hình này gắn nhãn nhất quán?

- Cả bốn targets cùng thuộc `job="app-instances"` nên có chung job identity.
- Hai targets checkout nằm trong một static target group có `service="checkout"`, `environment="staging"`, `team="payments"`.
- Hai targets catalog nằm trong target group khác với `service="catalog"`, `environment="staging"`, `team="commerce"`.
- Prometheus tự gắn `instance` theo target address, ví dụ `checkout-1:9100`.
- `relabel_configs` tạo thêm `instance_id` từ `__address__`, ví dụ `checkout-1`.
- Exporter không emit `service`, `environment`, `team` hoặc `instance_id`, nên không có hai nguồn metadata cạnh tranh.

Regex `([^:]+):9100` phù hợp DNS names trong lab, không xử lý địa chỉ IPv6 có dấu hai chấm. Nếu target là IPv6 hoặc endpoint có port động, phải thiết kế regex/relabel riêng và kiểm tra bằng target labels thực tế.

### 6.3. Target relabeling diễn ra trước scrape

Trong Prometheus, các nhãn nội bộ như `__address__` tồn tại trong giai đoạn xử lý target. `relabel_configs` chạy trước khi request HTTP được gửi. Các nhãn `__meta_*` do service discovery cung cấp cũng thường được dùng ở giai đoạn này. Những nhãn nội bộ bắt đầu bằng `__` không được giữ như nhãn series thông thường nếu không được chuyển thành nhãn đích.

Ví dụ target relabel:

~~~yaml
relabel_configs:
  - source_labels: [__address__]
    regex: '([^:]+):9100'
    target_label: instance_id
    replacement: '$1'
~~~

Đây là nơi thích hợp để tạo `instance_id` từ metadata target. Không dùng `metric_relabel_configs` để sửa địa chỉ target hoặc lọc target discovery.

### 6.4. Không thêm `metric_relabel_configs` khi chưa có yêu cầu

Dự án cơ sở **không cần** metric filter. Khi có yêu cầu loại metric debug, có thể thêm một rule có scope hẹp:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'app_debug_.*'
    action: drop
~~~

Rule trên loại sample tên bắt đầu bằng `app_debug_` sau scrape và trước local TSDB ingestion; target vẫn có thể `up=1`. Không dùng allowlist rộng hoặc drop `service`/`environment` để chữa dashboard. Đo tác động bằng `scrape_samples_scraped` và `scrape_samples_post_metric_relabeling`, rồi xác minh metric cần thiết vẫn tồn tại.

### 6.5. Static discovery là lựa chọn cho lab, không phải mặc định cho production

Docker Compose DNS giúp Prometheus phân giải tên service trong network lab. Trong production:

- Kubernetes thường dùng Kubernetes service discovery hoặc Prometheus Operator.
- VM/cloud có thể dùng cloud service discovery, file_sd hoặc DNS SD.
- Metadata service/environment/team nên đến từ inventory, deployment metadata hoặc selector đã được quản trị.
- Khi target biến mất khỏi discovery, series `up` có thể stale/biến mất; không chỉ dựa vào `up == 0` để phát hiện target bị gỡ khỏi inventory.

## 7. Recording rules và alerting rules

### 7.1. File `prometheus/rules/app-rules.yml`

~~~yaml
groups:
  - name: app.recording
    interval: 15s
    rules:
      - record: service_environment_team:app_http_requests:rate5m
        expr: |
          sum by (service, environment, team) (
            rate(app_http_requests_total[5m])
          )

      - record: service_environment_team:app_http_5xx:ratio_rate5m
        expr: |
          sum by (service, environment, team) (
            rate(app_http_requests_total{code=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (service, environment, team) (
              rate(app_http_requests_total[5m])
            ),
            1e-9
          )

  - name: app.alerts
    interval: 15s
    rules:
      - alert: AppInstanceDown
        expr: up{job="app-instances"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Application instance is not scrapeable"
          description: "{{ $labels.service }} / {{ $labels.instance_id }} in {{ $labels.environment }} is down."

      - alert: AppHigh5xxRatio
        expr: |
          (
            sum by (service, environment, team) (
              rate(app_http_requests_total{code=~"5.."}[5m])
            )
            /
            clamp_min(
              sum by (service, environment, team) (
                rate(app_http_requests_total[5m])
              ),
              1e-9
            )
          )
          and on (service, environment, team)
          (
            sum by (service, environment, team) (
              rate(app_http_requests_total[5m])
            ) > 0.1
          )
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx ratio is high"
          description: "{{ $labels.service }} in {{ $labels.environment }} has a 5xx ratio above 5%."

      - alert: AppHighP95Latency
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, service, environment, team) (
              rate(app_request_duration_seconds_bucket[5m])
            )
          ) > 0.5
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Application p95 latency is high"
          description: "{{ $labels.service }} p95 latency exceeded 0.5 seconds."
~~~

### 7.2. Vì sao record theo service/environment/team?

`sum by (service, environment, team)` gộp các instances của cùng một service trong cùng môi trường và ownership. Nó loại bỏ `instance`, `instance_id`, `method`, `code`, `operation` khỏi output, vì các dimension đó không cần thiết cho KPI tổng.

Điều này giúp:

- Dashboard tổng không cần lặp query theo từng instance.
- Tên recording rule mô tả level và metric.
- Alert ratio dùng numerator/denominator ở cùng label dimensions.
- Alert expression tính trực tiếp từ raw samples để không phụ thuộc thứ tự evaluation giữa hai rule groups; recording rule ratio được giữ cho dashboard.
- Số output series nhỏ hơn query giữ toàn bộ instance/operation labels.

Nếu muốn per-instance panel, query raw metric và group theo `instance_id`; không cố nhét instance vào recording rule tổng.

### 7.3. Tại sao ratio dùng `clamp_min` và volume guard?

Nếu tổng request rate bằng 0, phép chia có thể tạo NaN/Inf hoặc không có kết quả hữu ích. `clamp_min(..., 1e-9)` bảo vệ phép chia ở recording expression. Alert tiếp tục yêu cầu tổng traffic `> 0.1` requests/s trong 5 phút để không cảnh báo một tỷ lệ cao dựa trên một mẫu traffic quá nhỏ.

Trong production, phải định nghĩa chính sách **no traffic** riêng. Một service không có request có thể bình thường ở môi trường test, hoặc là lỗi routing ở production. Không coi `clamp_min` là cách phát hiện telemetry absence.

### 7.4. Điều kiện alert và độ trễ phát hiện

`AppInstanceDown` chỉ phát hiện target vẫn nằm trong scrape pool nhưng scrape thất bại (`up=0`). Nếu target bị xóa khỏi service discovery hoàn toàn, series `up` có thể biến mất; khi đó cần expected inventory/target coverage monitor riêng.

`AppHigh5xxRatio` dùng cửa sổ `rate(...[5m])` và `for: 2m`. Vì vậy alert không xuất hiện ngay sau một request 500. Học viên cần tạo đủ traffic lỗi, chờ scrape/evaluation và đủ thời gian `for`; đây là hành vi có chủ đích để giảm noise.

`AppHighP95Latency` tính p95 từ histogram buckets classic. Giữ label `le` trong phép `sum by` để `histogram_quantile` có bucket boundaries. Không lấy trung bình p95 của từng instance.

### 7.5. Kiểm tra cấu hình và rules

~~~bash
docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check rules /etc/prometheus/rules/app-rules.yml
~~~

`promtool` kiểm tra cú pháp/cấu trúc; nó không chứng minh target labels đúng, traffic đã phát sinh hoặc alert route tới đúng người nhận. Các điều đó cần kiểm thử runtime sau khi khởi động.

## 8. Alertmanager và webhook sink

### 8.1. File `alertmanager/alertmanager.yml`

~~~yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-webhook
  group_by:
    - alertname
    - service
    - environment
    - instance_id
  group_wait: 10s
  group_interval: 1m
  repeat_interval: 2h

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://alert-sink:8080/alerts
        send_resolved: true
~~~

Lab dùng một receiver nội bộ để người học quan sát payload. `group_wait`, `group_interval` và `repeat_interval` ảnh hưởng nhịp notification; chúng không đồng nghĩa với `scrape_interval` hoặc `evaluation_interval`.

### 8.2. File `alert-sink/alert_sink.py`

~~~python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/healthz":
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok\n")

    def do_POST(self):
        if self.path != "/alerts":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", "0"))
        if length > 1024 * 1024:
            self.send_error(413)
            return

        payload = json.loads(self.rfile.read(length) or b"{}")
        for alert in payload.get("alerts", []):
            labels = alert.get("labels", {})
            annotations = alert.get("annotations", {})
            print(
                "alert status={status} name={name} service={service} "
                "environment={environment} instance={instance} summary={summary}".format(
                    status=alert.get("status", "unknown"),
                    name=labels.get("alertname", "unknown"),
                    service=labels.get("service", "unknown"),
                    environment=labels.get("environment", "unknown"),
                    instance=labels.get("instance_id", "service-level"),
                    summary=annotations.get("summary", ""),
                ),
                flush=True,
            )

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"accepted\n")

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

Webhook sink chỉ in một tập trường giới hạn; không dump toàn bộ alert payload. Đây là demo **không có authentication/TLS**, chỉ được sử dụng trong network lab loopback. Production receiver phải có AuthN, TLS/mTLS, access control, durable queue/state, rate limits, input validation và log redaction.

### 8.3. Kiểm tra Alertmanager config

~~~bash
docker compose run --rm --no-deps \
  --entrypoint /bin/amtool alertmanager \
  check-config /etc/alertmanager/alertmanager.yml
~~~

Nếu phiên bản image đặt `amtool` ở path khác, dùng shell/container documentation của image đã pin để xác định binary. Không coi ví dụ path là bảo đảm cho mọi image variant.

## 9. Grafana datasource và dashboard

### 9.1. File `grafana/provisioning/datasources/prometheus.yml`

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus-Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
~~~

Grafana container truy cập Prometheus qua Docker network bằng hostname `prometheus`. Trình duyệt host không cần resolve hostname này; browser mở Grafana qua port được publish.

### 9.2. Khởi tạo dashboard

Mở Grafana tại `http://127.0.0.1:13000`, đăng nhập bằng thông tin lab trong file Compose, tạo dashboard mới và chọn datasource `Prometheus-Lab`. Tạo các panels sau. Các query phải giữ cùng label contract; đổi range hoặc step không được âm thầm đổi ý nghĩa KPI.

#### Panel 1 — Target health theo instance

~~~promql
up{job="app-instances"}
~~~

- Visualization: State timeline hoặc Table.
- Legend/table columns: `service`, `environment`, `team`, `instance_id`, `instance`.
- Giá trị `1` nghĩa là scrape thành công; `0` nghĩa target được biết nhưng scrape thất bại.
- Nếu target biến mất khỏi discovery hoàn toàn, series `up` có thể stale/biến mất; dashboard không tự biết target kỳ vọng nếu không có inventory.

#### Panel 2 — Số instance được scrape theo service/environment

~~~promql
count by (service, environment, team) (
  up{job="app-instances"}
)
~~~

Kỳ vọng: checkout/staging/payments = 2; catalog/staging/commerce = 2.

#### Panel 3 — Instance khỏe theo service/environment

~~~promql
count by (service, environment, team) (
  up{job="app-instances"} == 1
)
~~~

Đặt cạnh Panel 2 để so số target hiện được biết với số target scrape thành công. Nếu tất cả instances của một service DOWN, group có thể không còn trong kết quả vế khỏe; không diễn giải empty group thành zero traffic.

#### Panel 4 — Tổng request rate theo service

~~~promql
service_environment_team:app_http_requests:rate5m
~~~

- Visualization: Time series.
- Unit: requests/second.
- Legend: `{{service}} / {{environment}}`.
- Đây là recording rule đã tổng hợp qua các instances; không cộng lại một lần nữa ở Grafana.

#### Panel 5 — Request rate theo từng instance

~~~promql
sum by (service, environment, team, instance_id) (
  rate(app_http_requests_total[5m])
)
~~~

Panel này dùng raw series để drill down. So tổng các instance với Panel 4 trong cùng evaluation window; sai khác có thể xảy ra khi instance thiếu samples, target mới/đã stale hoặc query time không giống nhau.

#### Panel 6 — Tỷ lệ HTTP 5xx

~~~promql
service_environment_team:app_http_5xx:ratio_rate5m
~~~

- Unit: Percent (0.0–1.0) nếu query trả fraction.
- Threshold minh họa: 5%.
- Tách telemetry missing khỏi ratio bằng cách theo dõi Panel 1/3.

#### Panel 7 — p95 latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, team) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
~~~

- Unit: seconds (hoặc milliseconds nếu đổi unit đúng cách).
- Không lấy trung bình p95 của từng instance.
- Giữ label `le` trong phép `sum by` để `histogram_quantile` có bucket boundaries.

#### Panel 8 — Scrape samples trước/sau metric relabeling

~~~promql
scrape_samples_scraped{job="app-instances"}

scrape_samples_post_metric_relabeling{job="app-instances"}
~~~

Hai metrics này giúp phát hiện số samples bị loại trong metric relabel stage. Nếu dự án không cấu hình filter, hai giá trị thường bằng nhau; không dùng chênh lệch tổng để kết luận metric cụ thể nào bị drop.

### 9.3. Template variables

Tạo variables theo nhãn:

| Variable | Query gợi ý | Multi-value |
| --- | --- | --- |
| `environment` | `label_values(up{job="app-instances"}, environment)` | Có |
| `service` | `label_values(up{job="app-instances",environment=~"$environment"}, service)` | Có |
| `instance_id` | `label_values(up{job="app-instances",service=~"$service"}, instance_id)` | Có |

Áp dụng filters nhất quán:

~~~promql
sum by (service, environment) (
  rate(app_http_requests_total{
    environment=~"$environment",
    service=~"$service",
    instance_id=~"$instance_id"
  }[5m])
)
~~~

Nếu dashboard variables chọn nhiều values, dùng regex matcher `=~` và kiểm tra query đã expand. Không dùng variable rỗng hoặc `All` khiến selector vô tình quét mọi service/tenant ngoài phạm vi.

### 9.4. Thiết lập hiển thị có chủ đích

- Dashboard overview mặc định dùng Last 1h, refresh phù hợp với scrape 15s (ví dụ 30s).
- RPS/ratio dùng cửa sổ 5m nhất quán với recording rules.
- Hiển thị `No data`/`Unknown` khi telemetry mất; không tự chuyển null thành 0.
- Per-instance panel phải hiện `instance_id`, tránh chỉ hiện `service` làm nhiều series có tên giống nhau.
- Stacking Off cho các biểu đồ so sánh instance; nếu bật stacking, ghi rõ đường top là tổng cộng dồn.
- Ghi đơn vị và cửa sổ tính trong title/subtitle của panel.
- Với SLI, ưu tiên query semantics rõ trong PromQL thay vì chuỗi transformations khó kiểm soát.

## 10. Docker Compose: kết nối toàn bộ dự án

### 10.1. File `compose.yaml`

~~~yaml
x-app-common: &app-common
  build:
    context: ./app
  restart: unless-stopped
  networks:
    - monitoring
  healthcheck:
    test:
      - CMD
      - python
      - -c
      - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"
    interval: 10s
    timeout: 3s
    retries: 5

services:
  checkout-1:
    <<: *app-common
    environment:
      APP_INSTANCE: checkout-1
    ports:
      - "127.0.0.1:18081:8080"

  checkout-2:
    <<: *app-common
    environment:
      APP_INSTANCE: checkout-2
    ports:
      - "127.0.0.1:18082:8080"

  catalog-1:
    <<: *app-common
    environment:
      APP_INSTANCE: catalog-1
    ports:
      - "127.0.0.1:18083:8080"

  catalog-2:
    <<: *app-common
    environment:
      APP_INSTANCE: catalog-2
    ports:
      - "127.0.0.1:18084:8080"

  alert-sink:
    image: python:3.12-slim
    command: ["python", "/app/alert_sink.py"]
    volumes:
      - ./alert-sink/alert_sink.py:/app/alert_sink.py:ro
    networks:
      - monitoring
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 5

  alertmanager:
    image: prom/alertmanager:v0.28.1
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager-data:/alertmanager
    networks:
      - monitoring
    ports:
      - "127.0.0.1:19093:9093"
    depends_on:
      alert-sink:
        condition: service_healthy

  prometheus:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules:/etc/prometheus/rules:ro
      - prometheus-data:/prometheus
    networks:
      - monitoring
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      checkout-1:
        condition: service_healthy
      checkout-2:
        condition: service_healthy
      catalog-1:
        condition: service_healthy
      catalog-2:
        condition: service_healthy
      alertmanager:
        condition: service_started

  grafana:
    image: grafana/grafana:11.5.2
    environment:
      GF_SECURITY_ADMIN_USER: labadmin
      GF_SECURITY_ADMIN_PASSWORD: lab-only-change-me
      GF_USERS_ALLOW_SIGN_UP: "false"
      GF_AUTH_ANONYMOUS_ENABLED: "false"
    volumes:
      - ./grafana/provisioning/datasources/prometheus.yml:/etc/grafana/provisioning/datasources/prometheus.yml:ro
      - grafana-data:/var/lib/grafana
    networks:
      - monitoring
    ports:
      - "127.0.0.1:13000:3000"
    depends_on:
      - prometheus

networks:
  monitoring: {}

volumes:
  prometheus-data: {}
  alertmanager-data: {}
  grafana-data: {}
~~~

### 10.2. Giải thích port và network

| Thành phần | Port trong container | Port host | Ai truy cập? |
| --- | ---: | ---: | --- |
| checkout-1 app | 8080 | 18081 | Học viên tạo traffic |
| checkout-2 app | 8080 | 18082 | Học viên tạo traffic |
| catalog-1 app | 8080 | 18083 | Học viên tạo traffic |
| catalog-2 app | 8080 | 18084 | Học viên tạo traffic |
| Prometheus | 9090 | 19090 | Học viên/Grafana |
| Alertmanager | 9093 | 19093 | Học viên kiểm tra route |
| Grafana | 3000 | 13000 | Trình duyệt |
| Exporter metrics | 9100 | Không publish | Chỉ Prometheus trong network |
| Alert sink | 8080 | Không publish | Chỉ Alertmanager trong network |

Mọi host binding đều vào loopback `127.0.0.1`. Không mở Prometheus/Grafana/Alertmanager ra mạng LAN hoặc Internet trong lab. Các service liên lạc nội bộ bằng DNS names trong network `monitoring`.

### 10.3. Lưu ý image và bảo mật

- Các tag image trong ví dụ là **mốc lab có chủ đích**, không phải khuyến nghị phiên bản mới nhất. Kiểm tra phiên bản được phê duyệt và cập nhật đồng bộ trước khi chạy.
- `labadmin`/`lab-only-change-me` chỉ dùng cho máy lab cô lập. Không tái sử dụng mật khẩu này.
- Webhook sink không có auth và chỉ nên dùng trong network nội bộ disposable.
- Không bật `--web.enable-admin-api`, `--web.enable-lifecycle` hoặc remote write receiver chỉ để tiện thao tác lab.
- Named volumes giữ TSDB/Grafana/Alertmanager state qua lần restart; `docker compose down` không xóa volumes.
- `depends_on` với health condition chỉ dùng cho startup order/health check của app; vẫn phải xác minh Prometheus Targets sau khi khởi động.

## 11. Khởi động và tạo traffic

### 11.1. Kiểm tra Compose và cấu hình trước khi chạy

~~~bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check rules /etc/prometheus/rules/app-rules.yml

docker compose run --rm --no-deps \
  --entrypoint /bin/amtool alertmanager \
  check-config /etc/alertmanager/alertmanager.yml
~~~

Nếu một command báo không tìm thấy binary, kiểm tra image/tag đã pin và binary path tương ứng. Không bỏ qua lỗi parse chỉ để tiếp tục khởi động.

### 11.2. Build và khởi động

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=50 prometheus
docker compose logs --tail=30 alertmanager
docker compose logs --tail=30 grafana
~~~

Chờ bốn app instances ở trạng thái healthy. Mở:

- Prometheus: `http://127.0.0.1:19090`
- Alertmanager: `http://127.0.0.1:19093`
- Grafana: `http://127.0.0.1:13000`

Grafana lab đăng nhập bằng user `labadmin` và password `lab-only-change-me`. Nếu Grafana đã có state trong named volume từ lần chạy trước, user/password trong environment có thể không ghi đè credential đã khởi tạo; dùng volume disposable mới hoặc reset theo quy trình lab, không xóa volume production.

### 11.3. Kiểm tra exporter từ host

~~~bash
curl --fail --silent --show-error http://127.0.0.1:18081/healthz
curl --fail --silent --show-error http://127.0.0.1:18082/healthz
curl --fail --silent --show-error http://127.0.0.1:18083/healthz
curl --fail --silent --show-error http://127.0.0.1:18084/healthz
~~~

Các endpoint này chỉ xác nhận app HTTP server; chúng **không** thay thế việc kiểm tra metrics port `9100` hoặc Prometheus scrape health.

### 11.4. Phát traffic thành công

~~~bash
for port in 18081 18082 18083 18084; do
  for i in $(seq 1 30); do
    curl --silent --show-error --output /dev/null \
      "http://127.0.0.1:$port/work/ok"
  done
done
~~~

Mỗi instance nhận 30 requests synthetic. Do request duration khoảng 20ms, thời gian chạy thực tế có thể khác tùy máy.

### 11.5. Phát traffic lỗi và chậm

~~~bash
# Tạo 5xx ở checkout-1.
for i in $(seq 1 40); do
  curl --silent --show-error --output /dev/null \
    "http://127.0.0.1:18081/work/error"
done

# Tạo latency cao ở catalog-2.
for i in $(seq 1 30); do
  curl --silent --show-error --output /dev/null \
    "http://127.0.0.1:18084/work/slow"
done
~~~

Endpoint `/work/error` trả HTTP 500; curl không có `--fail` nên vẫn hoàn tất và metric Counter tăng. `/work/slow` cố ý sleep khoảng 800ms để đẩy observations vào các histogram buckets cao hơn.

### 11.6. Tạo traffic từ Windows PowerShell

Nếu không dùng Bash, có thể dùng `curl.exe`:

~~~powershell
1..30 | ForEach-Object {
  curl.exe --silent --show-error --output NUL "http://127.0.0.1:18081/work/ok"
}

1..40 | ForEach-Object {
  curl.exe --silent --show-error --output NUL "http://127.0.0.1:18081/work/error"
}

1..30 | ForEach-Object {
  curl.exe --silent --show-error --output NUL "http://127.0.0.1:18084/work/slow"
}
~~~

Trên Windows, dùng `curl.exe` để tránh nhầm alias `curl` của một số phiên bản PowerShell. Lệnh tạo dữ liệu giả lập, không gọi API bên ngoài.

### 11.7. Xác minh Prometheus Targets

Mở `Status → Targets` trong Prometheus hoặc gọi:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:19090/api/v1/targets
~~~

Kỳ vọng có bốn active targets:

| Target | `job` | `service` | `environment` | `team` | `instance_id` |
| --- | --- | --- | --- | --- | --- |
| checkout-1:9100 | app-instances | checkout | staging | payments | checkout-1 |
| checkout-2:9100 | app-instances | checkout | staging | payments | checkout-2 |
| catalog-1:9100 | app-instances | catalog | staging | commerce | catalog-1 |
| catalog-2:9100 | app-instances | catalog | staging | commerce | catalog-2 |

Mỗi target phải `UP`. Kiểm tra cả **Discovered labels**, **Target labels** và scrape URL. Nếu `instance_id` thiếu, xem target relabel regex và target address. Nếu service/environment sai, xem target group labels, không sửa dashboard để bù metadata.

## 12. Truy vấn và xác minh label contract bằng PromQL

### 12.1. Liệt kê service và environment đang được lưu

~~~promql
count by (service, environment, team) (
  up{job="app-instances"}
)
~~~

Kỳ vọng hai nhóm:

~~~text
{service="checkout", environment="staging", team="payments"} 2
{service="catalog", environment="staging", team="commerce"} 2
~~~

Đây là số target hiện được biết trong scrape pool. Nó không phải inventory độc lập; nếu ai đó xóa target khỏi cấu hình/service discovery, Prometheus không còn series để đếm. Production cần đối chiếu inventory mong đợi hoặc monitor target discovery riêng.

### 12.2. Đếm target khỏe

~~~promql
count by (service, environment, team) (
  up{job="app-instances"} == 1
)
~~~

Nếu checkout-1 DOWN nhưng checkout-2 UP, kết quả checkout vẫn bằng 1. Để xem từng instance:

~~~promql
up{
  job="app-instances",
  service="checkout",
  environment="staging"
}
~~~

### 12.3. Kiểm tra danh tính instance

~~~promql
count by (service, environment, team, instance, instance_id) (
  up{job="app-instances"}
)
~~~

Kỳ vọng bốn labelsets, mỗi series có value 1. `instance` và `instance_id` đều phân biệt target trong lab, nhưng không phải hai nhãn có thể thay thế nhau trong mọi môi trường: `instance` thường là địa chỉ scrape, còn `instance_id` là định danh logic do relabeling tạo.

### 12.4. Tổng request rate theo service

~~~promql
sum by (service, environment, team) (
  rate(app_http_requests_total[5m])
)
~~~

Query này tổng hợp mọi instances và mọi bounded operations của từng service. Vì Counter được khởi tạo từ startup, sau khi có ít nhất hai scrape samples trong cửa sổ, service chưa nhận traffic có thể cho rate 0 thay vì empty vector.

### 12.5. Request rate theo từng instance

~~~promql
sum by (service, environment, team, instance_id) (
  rate(app_http_requests_total[5m])
)
~~~

Dùng để tìm instance không nhận tải hoặc có lưu lượng khác biệt. Khi so với tổng service, phải dùng cùng thời điểm evaluation và cửa sổ 5 phút.

### 12.6. Error ratio theo service

~~~promql
sum by (service, environment, team) (
  rate(app_http_requests_total{code=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, environment, team) (
    rate(app_http_requests_total[5m])
  ),
  1e-9
)
~~~

Kết quả là fraction trong khoảng 0–1. Nếu muốn hiển thị phần trăm, chọn Grafana unit Percent (0.0–1.0) hoặc nhân 100 một lần rồi dùng unit tương ứng. Không nhân 100 đồng thời dùng unit tự nhân 100.

### 12.7. p95 latency từ histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, team) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
~~~

Histogram buckets được cộng trước khi tính quantile. Giữ label `le`; không lấy trung bình p95 của các instances vì percentiles không có tính tuyến tính. Kết quả là ước lượng theo bucket boundaries đã cấu hình.

### 12.8. Xem các series thực và labels

~~~promql
app_ready{job="app-instances"}

app_http_requests_total{job="app-instances"}

app_request_duration_seconds_count{job="app-instances"}
~~~

Kiểm tra `service`, `environment`, `team`, `instance_id`, `instance`, `method`, `code`, `operation`. Nếu một series thiếu metadata, xem target labels và conflict `honor_labels` trước khi thêm label bằng dashboard.

### 12.9. Dùng HTTP API để lưu bằng chứng

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=count by (service,environment,team) (up{job="app-instances"})'

curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/label/service/values'

curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/label/environment/values'
~~~

Lưu response JSON đã loại bỏ thông tin nhạy cảm nếu dùng làm evidence. Query API instant trả kết quả tại một evaluation time; khi so với Grafana range query, ghi rõ start/end/step.

## 13. Mở rộng: thêm instance mà không phá label contract

### 13.1. Thêm checkout-3

Trong `compose.yaml`, khai báo một service mới dùng cùng anchor:

~~~yaml
  checkout-3:
    <<: *app-common
    environment:
      APP_INSTANCE: checkout-3
    ports:
      - "127.0.0.1:18085:8080"
~~~

Trong `prometheus/prometheus.yml`, thêm target vào đúng static group:

~~~yaml
      - targets:
          - checkout-1:9100
          - checkout-2:9100
          - checkout-3:9100
        labels:
          service: checkout
          environment: staging
          team: payments
~~~

Không tạo `service="checkout-3"` hoặc `environment="checkout-3"`. Instance mới thuộc service checkout nên giữ nguyên service/environment/team; chỉ `instance` và `instance_id` thay đổi.

### 13.2. Validate và áp dụng thay đổi lab

~~~bash
docker compose config

docker compose up --build -d checkout-3

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d --force-recreate --no-deps prometheus
~~~

Prometheus trong lab không bật lifecycle API; recreate service để đọc config mount mới. Trong production, áp dụng quy trình rollout/reload có review, không bật admin/lifecycle chỉ để bỏ qua change control.

### 13.3. Kiểm tra kết quả

~~~promql
count by (service, environment, team) (
  up{job="app-instances"}
)
~~~

Kỳ vọng checkout/staging/payments = 3 và catalog/staging/commerce = 2. Query instance:

~~~promql
up{
  job="app-instances",
  service="checkout",
  instance_id="checkout-3"
}
~~~

phải xuất hiện với value 1 sau scrape thành công. Các dashboard theo service không cần sửa query; per-instance dashboard tự có thêm series.

### 13.4. Thêm một môi trường khác

Nếu thêm `checkout-prod-1`, tạo một target group riêng:

~~~yaml
      - targets:
          - checkout-prod-1:9100
        labels:
          service: checkout
          environment: production
          team: payments
~~~

Không dùng `environment="staging"` chỉ vì exporter binary giống nhau. Môi trường là metadata deployment/target, không phải thuộc tính cố định của code. Kiểm tra quyền dashboard/tenant để dữ liệu production không vô tình hiển thị cho người chỉ được xem staging.

### 13.5. Quy tắc tránh drift khi số instance tăng

- Mọi target của cùng service/environment phải đi qua cùng metadata source.
- Dùng template/Helm/Kustomize/GitOps để sinh target metadata có review; tránh copy-paste labels lệch nhau.
- Kiểm tra duplicate `instance_id` trong cùng job/service/environment.
- Không tái sử dụng một `instance_id` cho hai targets đang chạy đồng thời.
- Khi thay địa chỉ Pod/VM, giữ logical identity ổn định nếu phù hợp, nhưng `instance` vẫn phản ánh scrape address.
- Khi đổi team/service/environment, coi đó là thay đổi metadata contract và review downstream dashboards/alerts.

## 14. Diễn tập lỗi và xác minh alert path

### 14.1. Diễn tập A — Dừng một instance

~~~bash
docker compose stop checkout-1
~~~

Sau một hoặc vài scrape intervals:

~~~promql
up{
  job="app-instances",
  service="checkout",
  instance_id="checkout-1"
}
~~~

Kỳ vọng value 0. Sau `for: 1m`, alert `AppInstanceDown` có thể chuyển FIRING. Xem:

- Prometheus Alerts/Rules.
- Alertmanager UI/API.
- Console webhook sink: `docker compose logs --tail=100 alert-sink`.

Khôi phục:

~~~bash
docker compose start checkout-1
~~~

Chờ scrape thành công; alert sẽ chuyển resolved theo rule/notification lifecycle. Không đòi webhook đến ngay trong một scrape cycle vì Alertmanager có grouping/retry timings.

### 14.2. Diễn tập B — Tỷ lệ 5xx cao

Phát đủ traffic lỗi vào checkout-1:

~~~bash
for i in $(seq 1 40); do
  curl --silent --show-error --output /dev/null \
    http://127.0.0.1:18081/work/error
done
~~~

Query:

~~~promql
service_environment_team:app_http_5xx:ratio_rate5m
~~~

Kỳ vọng tỷ lệ checkout tăng cao trong cửa sổ 5 phút sau khi scrape các requests. Alert chỉ firing khi tỷ lệ trên 5%, tổng request rate vượt 0.1/s và điều kiện kéo dài đủ 2 phút. Nếu burst quá ngắn hoặc traffic nền thay đổi, kết quả có thể khác; hãy kiểm tra numerator, denominator và `for` thay vì đoán.

### 14.3. Diễn tập C — p95 latency cao

Tạo các request chậm ở catalog-2:

~~~bash
for i in $(seq 1 30); do
  curl --silent --show-error --output /dev/null \
    http://127.0.0.1:18084/work/slow
done
~~~

Query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, team) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
~~~

Kỳ vọng p95 của catalog tăng về vùng bucket cao. Do histogram gộp mọi instances trong service, số requests bình thường từ catalog-1 có thể ảnh hưởng phân phối. Nếu cần kiểm tra riêng catalog-2, thêm `instance_id` vào `sum by` trong query điều tra; alert tổng service vẫn giữ logic global.

### 14.4. Diễn tập D — Một instance ngừng nhận traffic nhưng vẫn scrape UP

Không dừng container; chỉ ngừng gửi requests tới checkout-2. Target vẫn `up=1`, nhưng `rate(app_http_requests_total{instance_id="checkout-2"}[5m])` có thể về 0 sau khi đủ samples. Đây không phải `AppInstanceDown`.

Phân biệt:

- `up=0`: scrape target lỗi.
- `up=1` và request rate 0: exporter scrape được, nhưng không có request được quan sát trong cửa sổ.
- Target không còn trong discovery: cần inventory/coverage check.

Đừng page về application availability chỉ vì một instance không có traffic nếu load balancer có thể không route request tới nó; cần health/readiness và expected traffic contract riêng.

### 14.5. Diễn tập E — Nhãn sai ở target group

Trong lab copy, cố ý đổi `environment: staging` thành `environment: stage` cho một target group. Kiểm tra:

~~~promql
count by (service, environment, team) (
  up{job="app-instances"}
)
~~~

Dashboard sẽ tạo group `stage` riêng, không còn gom chung `staging`. Khôi phục nhãn chuẩn từ source config và recreate Prometheus. Không thêm matcher để gom `stage|staging` như một cách che metadata drift.

### 14.6. Diễn tập F — Target bị xóa khỏi discovery

Trong sandbox, bỏ `checkout-2:9100` khỏi static target list rồi recreate Prometheus. Sau staleness, series `up` của target có thể biến mất. Alert `up == 0` không thể phát hiện một target đã bị loại khỏi danh sách.

Production cần expected inventory metric, file-based expected targets hoặc monitor từ control plane để so **targets kỳ vọng** với **targets đang được scrape**. Không tạo một `absent(up{job="app-instances"})` duy nhất rồi tuyên bố đã kiểm tra từng instance.

### 14.7. Phiếu ghi kết quả diễn tập

| Scenario | Kết quả cần có | Bằng chứng |
| --- | --- | --- |
| Bốn instances healthy | 4 target UP, label contract đúng | `/api/v1/targets`, query `up` |
| Dừng checkout-1 | Một target `up=0`, alert FIRING sau `for` | Prometheus Alerts, Alertmanager, sink log |
| Khôi phục checkout-1 | Target UP, alert resolved | Targets + notification resolved |
| 5xx burst | Ratio checkout tăng, alert khi đủ điều kiện | Recording rule + alert state |
| Slow requests | Histogram buckets/p95 catalog tăng | Query bucket + quantile |
| Thêm checkout-3 | Checkout group count tăng lên 3 | `up` labels và target API |
| Nhãn môi trường sai | Group drift được nhìn thấy | `count by(service,environment,team)` |
| Target biến mất | `up` series stale/absent | Target inventory so với scrape pool |

## 15. Ánh xạ dự án sang Kubernetes và Prometheus Operator

### 15.1. Từ Docker static targets sang Kubernetes Service

Trong Docker Compose, Prometheus scrape các DNS names `checkout-1:9100`, `checkout-2:9100`. Trên Kubernetes, một Service có thể chọn nhiều Pods; Prometheus Operator dùng ServiceMonitor để phát hiện từng endpoint/Pod target qua Kubernetes service discovery.

Ví dụ Service của checkout:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: staging
  labels:
    app: checkout
    service: checkout
    environment: staging
    team: payments
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 9100
      targetPort: metrics
      protocol: TCP
~~~

Deployment Pods phải expose container port có tên `metrics`:

~~~yaml
spec:
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.invalid/checkout:approved-version
          ports:
            - name: metrics
              containerPort: 9100
              protocol: TCP
~~~

Tên image và registry ở trên là placeholder minh họa, không phải image có thể pull trực tiếp. Port name `metrics` phải khớp `targetPort` và `ServiceMonitor.endpoints[].port`.

### 15.2. ServiceMonitor gắn metadata ở target level

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: monitoring
  labels:
    monitoring: platform
spec:
  namespaceSelector:
    matchNames:
      - staging
  selector:
    matchLabels:
      app: checkout
  targetLabels:
    - service
    - environment
    - team
  endpoints:
    - port: metrics
      path: /metrics
      interval: 15s
      scrapeTimeout: 10s
      relabelings:
        - sourceLabels:
            - __meta_kubernetes_pod_name
          targetLabel: instance_id
~~~

`targetLabels` copy labels từ Kubernetes Service metadata sang scraped target/series. `relabelings` ánh xạ metadata Pod name thành `instance_id` trong target relabel stage. Cấu hình này giữ service/environment/team giống nhau trên mọi Pods của checkout, còn instance identity khác nhau.

Nếu cần phân biệt một service có nhiều ports hoặc nhiều endpoint types, dùng `jobLabel`, endpoint labels và scrape config contract rõ ràng; không để job names/labels thay đổi tùy ý giữa releases.

### 15.3. Prometheus CR phải chọn đúng ServiceMonitor

Một đoạn cấu hình Prometheus Operator:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  serviceMonitorSelector:
    matchLabels:
      monitoring: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring: enabled
~~~

Trong ví dụ, namespace `monitoring` cần có label `monitoring=enabled` để Prometheus chọn ServiceMonitor ở namespace đó. Hai selectors có hai nhiệm vụ:

- `serviceMonitorSelector`: chọn ServiceMonitor objects theo labels của chính CR.
- `serviceMonitorNamespaceSelector`: chọn namespaces chứa ServiceMonitor objects.

Bên trong ServiceMonitor:

- `spec.namespaceSelector`: chọn namespaces chứa Services cần monitor.
- `spec.selector`: chọn Services theo metadata labels.

Đừng nhầm namespace chứa ServiceMonitor với namespace chứa Service/Pods. Nếu selector sai, Prometheus có thể không tạo targets dù Service và Pods vẫn Ready.

### 15.4. PrometheusRule thay cho file rule trong Operator

Trong Docker lab, `rule_files` đọc YAML trực tiếp. Với Prometheus Operator, có thể đóng gói các groups trong CR:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: app-observability
  namespace: monitoring
  labels:
    monitoring: platform
spec:
  groups:
    - name: app.recording
      interval: 15s
      rules:
        - record: service_environment_team:app_http_requests:rate5m
          expr: |
            sum by (service, environment, team) (
              rate(app_http_requests_total[5m])
            )
~~~

Prometheus CR còn cần `ruleSelector` và `ruleNamespaceSelector` chọn đúng PrometheusRule objects/namespaces. Sau khi apply, kiểm tra Operator reconciliation, Prometheus `/rules` và rule group health; Kubernetes API nhận CR thành công chưa chứng minh Prometheus đã nạp rule.

### 15.5. Bảo đảm label contract qua deployment metadata

Trong Kubernetes, quy định:

- Service labels `service`, `environment`, `team` được quản lý bởi Helm/GitOps hoặc platform inventory.
- Pod labels phục vụ deployment selection; chỉ copy Pod labels cần thiết qua `podTargetLabels`.
- `instance_id` có thể là Pod name cho per-Pod troubleshooting; nếu cần identity ổn định qua restart, cân nhắc StatefulSet ordinal hoặc logical replica ID.
- Không copy toàn bộ Pod labels vào mọi metric; labels của Deployment/ReplicaSet có thể thay đổi theo release và làm tăng series churn.
- `namespace` và `cluster` có thể là dimensions bổ sung; thống nhất naming/ownership trước khi dashboard tổng hợp nhiều clusters.

### 15.6. Khi ServiceMonitor không tạo target

Đi theo thứ tự:

1. Prometheus CR có chọn namespace chứa ServiceMonitor không?
2. `serviceMonitorSelector` có chọn label của ServiceMonitor không?
3. ServiceMonitor `namespaceSelector` có trỏ đúng namespace của Service không?
4. Service `selector` có chọn đúng Pods không?
5. Port name `metrics` có tồn tại và `targetPort` đúng không?
6. NetworkPolicy có cho Prometheus tới metrics port không?
7. Target có xuất hiện trong Prometheus `/targets` và `service-discovery` không?
8. Nếu target UP nhưng thiếu labels, xem `targetLabels`/`relabelings`.

Không chỉnh PromQL hoặc dashboard để che một ServiceMonitor chưa được chọn.

## 16. Hiệu năng, TSDB và cardinality

### 16.1. Ước lượng số series của exporter lab

Exporter cố ý có một label space nhỏ:

- Counter: 3 tuples (`ok/200`, `error/500`, `slow/200`).
- Histogram: 3 operation tuples; mỗi tuple có 7 bucket hữu hạn + bucket `+Inf` + `_sum` + `_count` = 10 series.
- Gauge `app_ready`: 1 series.

Số series do exporter tạo trên mỗi instance:

~~~text
3 + (3 × 10) + 1 = 34 series / instance
~~~

Với bốn instances:

~~~text
4 × 34 = 136 exporter series
~~~

Đây là ước lượng **chỉ tính các series ứng dụng**; không tính `up`, scrape self-metrics, Prometheus internal metrics hoặc các series bổ sung của phiên bản client library. Với scrape interval 15s, lượng exporter samples khoảng 136/15 ≈ 9,1 samples/second nếu mọi series đều được expose ở mỗi scrape.

Thêm checkout-3 làm số series ứng dụng tăng xấp xỉ 34, không làm số dimension của mỗi metric bùng nổ. Nếu thêm một label có 100 values cho mỗi metric tuple, số series có thể tăng theo tích số combinations, không chỉ tăng thêm 100 samples.

### 16.2. Cardinality tăng theo tích label values

Một ước lượng bảo thủ cho metric có dimensions độc lập:

~~~text
series_count ≈ instance_count
             × method_values
             × code_values
             × operation_values
~~~

Thực tế số combinations được emit có thể ít hơn tích tối đa, nhưng không nên dựa vào điều đó để chấp nhận labels vô hạn. Nếu thêm `user_id` có hàng trăm nghìn giá trị, mỗi method/code/operation có thể tạo thêm rất nhiều series.

**Không thêm**:

- `request_id`, `trace_id`, `session_id`, `user_id`, email.
- Raw URL có path parameters như `/orders/123456`.
- SQL query, exception text, payload, IP client động nếu không có bounded classification.
- Timestamp hoặc random UUID làm label.

Nếu cần truy vết một request, dùng distributed tracing/logging với trace IDs; metrics giữ dimensions hữu hạn như service, environment, operation, status class.

### 16.3. Histogram bucket là một chi phí có chủ đích

Mỗi label tuple histogram tạo nhiều bucket series, cộng `_sum` và `_count`. Tăng số buckets hoặc số label tuples làm tăng series gần tuyến tính theo số buckets × combinations. Trước khi thêm bucket boundaries:

1. Xác định SLO latency và vùng cần phân giải.
2. Đặt bucket boundaries phù hợp với ngưỡng vận hành.
3. Kiểm tra histogram type và compatibility của consumers.
4. Ước lượng series/sample rate tăng thêm.
5. Đánh giá memory, WAL, disk, remote write và query cost.

Không thêm hàng trăm bucket chỉ vì muốn p99 “chính xác hơn”; classic histogram quantiles là ước lượng theo bucket boundaries.

### 16.4. Nhãn target và series churn

Mỗi label value change tạo series mới. Trong lab, `instance_id` dựa trên DNS name ổn định nên thêm/restart container với cùng name có thể giữ label identity; counter vẫn reset khi process restart.

Trong Kubernetes, Pod IP/Pod name có thể đổi sau rollout. Nếu `instance_id` lấy Pod name, mỗi Pod replacement tạo labelset mới. Đây có thể là điều cần thiết để điều tra theo Pod, nhưng làm tăng churn. Với workload có replica identity ổn định, cân nhắc StatefulSet ordinal hoặc logical replica ID; với Deployment ephemeral, giữ `instance_id` để troubleshooting nhưng aggregate dashboards/rules ở service/environment.

Không cố giữ một `instance_id` cố định cho hai Pods cùng chạy đồng thời; điều đó làm identity mơ hồ và có thể gây collision.

### 16.5. Những self-metrics nên theo dõi

Các metric names cụ thể phụ thuộc phiên bản Prometheus; xác minh tại Prometheus `/metrics` trước khi tạo alerts:

~~~promql
# Active series trong Head block.
prometheus_tsdb_head_series

# Samples append vào TSDB mỗi giây.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Thời lượng scrape của app targets.
scrape_duration_seconds{job="app-instances"}

# Samples được đọc và sau metric relabeling.
scrape_samples_scraped{job="app-instances"}

scrape_samples_post_metric_relabeling{job="app-instances"}

# Thời lượng query engine (nếu metric có trong version đang dùng).
prometheus_engine_query_duration_seconds
~~~

Theo dõi thêm:

- Rule evaluation failures và group duration.
- TSDB Head memory, WAL size, compaction duration/failures.
- Scrape timeout/failures, target churn và sample limits.
- Query latency, query concurrency, timeout/partial responses.
- Remote write queue/rejections nếu tích hợp remote storage.

Không giả định tên self-metrics bất biến giữa mọi Prometheus versions; kiểm tra runtime và tài liệu phiên bản đã pin.

### 16.6. Ước lượng lưu trữ và retention

Một ước lượng sơ bộ:

~~~text
samples_in_retention ≈ samples_per_second × retention_seconds
~~~

Disk thực tế còn phụ thuộc compression, label indexes, series churn, WAL, Head block, compaction và block retention. Không lấy một hệ số bytes/sample cố định từ lab để dự báo production mà không benchmark trên dữ liệu tương tự.

Prometheus lab giữ 24h để giới hạn footprint. Production phải định nghĩa retention, capacity, backup/restore, persistent volumes, disk alerts và kế hoạch mở rộng; không coi Docker named volume là HA backup.

### 16.7. Giảm query cost bằng recording rules

Dashboard nhiều người cùng truy vấn:

~~~promql
sum by (service, environment, team) (
  rate(app_http_requests_total[5m])
)
~~~

có thể dùng recording rule `service_environment_team:app_http_requests:rate5m` để tính định kỳ và tái sử dụng. Điều này giảm query work lặp lại, nhưng tạo series ghi thêm và có evaluation cadence riêng. Không ghi mọi tổ hợp label nếu consumer chỉ cần tổng theo service.

### 16.8. Scrape interval và timeout

Lab dùng `scrape_interval: 15s`, `scrape_timeout: 10s`. Trong production:

- Timeout phải nhỏ hơn hoặc bằng interval.
- Scrape quá dày làm tăng CPU/network/TSDB samples.
- Scrape quá thưa làm giảm khả năng phát hiện spike và có thể khiến `rate()` thiếu samples ở range ngắn.
- Các jobs có độ quan trọng/cadence khác nhau có thể dùng intervals riêng, nhưng phải ghi rõ contract cho Grafana `$__rate_interval` và alert windows.
- Không giảm interval toàn cục chỉ để một dashboard mượt hơn.

### 16.9. Checklist capacity trước khi scale

- [ ] Có baseline active series theo service/instance.
- [ ] Có ước lượng samples/s và số histogram buckets.
- [ ] Đã kiểm tra label cardinality và churn.
- [ ] Đã đo Head memory, WAL, disk growth và compaction.
- [ ] Query/dashboard có giới hạn time range/step hợp lý.
- [ ] Recording rules chỉ lưu aggregate cần thiết.
- [ ] Alerting rules không tạo nhiều alert instances vô ích.
- [ ] Remote write/long-term backend capacity được tính riêng nếu dùng.
- [ ] Retention/backup/restore đã được định nghĩa.

## 17. Bảo mật và phân quyền vận hành

### 17.1. Giới hạn bề mặt truy cập

Trong lab, app ports, Prometheus, Alertmanager và Grafana bind host loopback; metrics port chỉ nằm trong Docker network. Production cần:

- NetworkPolicy/firewall chỉ cho Prometheus tới exporter metrics ports.
- Không expose `/metrics` công khai qua Internet hoặc ingress dùng chung không có kiểm soát.
- AuthN/TLS/mTLS hoặc network trust boundary phù hợp cho scrape endpoints.
- Grafana SSO/RBAC và quyền datasource theo team/environment.
- Hạn chế Prometheus/Alertmanager admin APIs và không mở lifecycle/admin endpoints công khai.
- Alertmanager receiver/webhook có AuthN, TLS, allowlist, retry policy và secret rotation.

### 17.2. Metrics labels có thể tiết lộ dữ liệu

Không ghi PII, token, secret, raw query, email, customer ID hoặc request path có ID vào labels. Labels được lưu trong TSDB, gửi qua remote_write, query APIs, Grafana và alert providers; dữ liệu có thể tồn tại ở nhiều nơi hơn exporter.

Dùng dimensions được duyệt: service, environment, team, method, code, operation. Nếu cần phân tích customer-level, dùng hệ thống analytics/tracing được thiết kế cho dữ liệu đó với quyền và retention riêng.

### 17.3. Tách quyền thay đổi metadata và query

| Vai trò | Quyền phù hợp |
| --- | --- |
| Application owner | Thay đổi instrumentation/metric schema qua review |
| Platform/SRE | Thay đổi scrape discovery/relabel và Prometheus rules |
| Service owner | Xem dashboard và alerts của service được phân quyền |
| Grafana editor | Sửa dashboard/panels theo folder permissions |
| Grafana admin | Quản lý datasource/auth; số người hạn chế |
| Alertmanager config owner | Sửa routes/receivers/silences theo change control |

Người có quyền sửa `service`/`environment` metadata có thể ảnh hưởng dashboard, alert routing, tenant filters và ownership. Xem đây là thay đổi có tác động vận hành, không phải nhãn trang trí.

### 17.4. Secrets và webhook

Các thông tin lab trong Compose không phải mẫu production secrets. Production:

- Dùng secret manager hoặc Kubernetes Secret với encryption/access controls phù hợp.
- Không commit webhook URLs chứa tokens vào Git.
- Không log Authorization headers hoặc toàn bộ webhook payload.
- Validate content length/schema và chống request giả mạo/replay theo threat model.
- Theo dõi webhook receiver failures và delivery lag.
- Có backup notification path nếu cảnh báo critical.

## 18. Troubleshooting và runbook

### 18.1. Ma trận triệu chứng

| Triệu chứng | Lớp cần kiểm tra trước | Bằng chứng |
| --- | --- | --- |
| Không có target trong Prometheus | Service discovery/selectors/config | `/service-discovery`, `/targets`, config |
| Target có nhưng DOWN | DNS/network/TLS/port/path/timeout | `up=0`, `lastError`, exporter health |
| Target UP nhưng thiếu `service`/`environment` | Target labels/relabeling | Discovered labels vs Target labels |
| `instance_id` trống/sai | Regex `relabel_configs` | Target address và relabel output |
| Raw metric có nhưng TSDB/query không thấy | Metric relabeling/limits/ingestion | Payload, scraped/post-relabel sample counts |
| Metric có nhưng dashboard rỗng | Datasource/query labels/time range | Expanded PromQL, Explore, Query inspector |
| RPS bằng 0 sau deploy | Counter reset/traffic/window | Counter samples, `rate`, scrape timestamps |
| Error ratio cao | Traffic/error code/window/denominator | Numerator, denominator, request volume |
| p95 không tăng dù endpoint slow | Histogram scrape/buckets/range | `_bucket`, `rate`, `le`, query window |
| Alert không gửi | Rule load/state, Alertmanager route/sink | `/rules`, `/alerts`, AM UI/logs |
| Một service có hai group gần giống | Metadata drift/casing | `count by(service,environment,team)(up)` |
| Cardinality tăng nhanh | Dynamic labels/churn/histogram | Head series, label values, deployment diff |

### 18.2. Runbook A — Target không xuất hiện

1. Xác minh target có trong `static_configs` hoặc discovery source.
2. Xem Prometheus `Status → Service Discovery`.
3. Kiểm tra target relabel `keep/drop` và label selectors.
4. Kiểm tra DNS name trong Docker/Kubernetes network.
5. Nếu dùng Operator, kiểm tra Prometheus selectors và ServiceMonitor namespace/Service selectors.
6. Chỉ khi target active mới điều tra HTTP scrape và metric payload.

### 18.3. Runbook B — Target DOWN

1. Xem `up{job="app-instances"}` và `lastError`.
2. Xác nhận container/Pod Ready và metrics port `9100` đang listen.
3. Kiểm tra DNS, NetworkPolicy, port, path `/metrics`, TLS/auth và timeout.
4. Gọi endpoint từ cùng network/fault domain của Prometheus nếu được phép.
5. Sau khi khôi phục, xác minh target UP và samples mới vào TSDB.

### 18.4. Runbook C — Service/environment labels không nhất quán

1. Query `count by(service,environment,team)(up{job="app-instances"})`.
2. So từng target trong `/api/v1/targets`.
3. Xem labels được gắn từ đúng `static_configs` group hay Service metadata.
4. Kiểm tra exporter có emit nhãn cùng tên gây conflict không.
5. Sửa source inventory/config; không dùng Grafana transformation để đổi nhãn.
6. Recreate/reload Prometheus theo change process, rồi xác minh toàn bộ instances.

### 18.5. Runbook D — Một instance UP nhưng không có traffic

1. Kiểm tra `app_ready` và target `up`.
2. Xem Counter theo `instance_id` và `operation`.
3. Xác minh load balancer/client có route request tới instance đó không.
4. Phân biệt zero traffic với metric missing; kiểm tra series có sample 0.
5. Nếu service contract yêu cầu mọi instance phải nhận traffic, tạo monitor cho traffic distribution riêng.

### 18.6. Runbook E — Alert không tới webhook

1. Xác minh alert expression đã có series và rule group healthy trong Prometheus `/rules`.
2. Xem alert state PENDING/FIRING trên Prometheus `/alerts`.
3. Xác minh Prometheus kết nối Alertmanager.
4. Kiểm tra Alertmanager route match labels, silences/inhibitions và receiver.
5. Xem Alertmanager logs và webhook sink logs.
6. Phân biệt HTTP acceptance từ sink với notification delivery tới người trực; lab sink chỉ xác nhận webhook đã tới.

### 18.7. Runbook F — Cardinality hoặc query cost tăng

1. So active series/Head series với baseline.
2. Kiểm tra label values mới và số combinations tăng.
3. So sánh deployment/metric schema diff.
4. Xác định dynamic labels, histogram bucket count hoặc target churn.
5. Sửa instrumentation/relabeling theo owner; không drop bừa `service`/`environment`.
6. Đánh giá tác động đến dashboards/alerts và retention trước rollout.
7. Theo dõi Head memory, WAL, disk, query latency sau thay đổi.

### 18.8. Evidence sheet cho incident

~~~text
Incident ID / owner:
Observed at UTC:
Prometheus instance / version:
Target job / instance / instance_id:
Expected service / environment / team:
Discovered labels:
Final target labels:
Target state / lastError:
Exporter /metrics check:
scrape_samples_scraped:
scrape_samples_post_metric_relabeling:
Relevant PromQL and evaluation time:
Rule group / alert state:
Alertmanager route / receiver:
Grafana datasource / panel / expanded query:
Root cause and change revision:
Post-change verification:
~~~

Không đưa tokens, secrets hoặc raw PII vào evidence. Chỉ lưu những labels/metrics cần thiết và theo chính sách audit/retention của tổ chức.

## 19. Nghiệm thu dự án và bàn giao

### 19.1. Danh sách deliverables

| Deliverable | Nội dung phải có |
| --- | --- |
| Exporter | Một codebase dùng cho bốn instances, metrics có type/labels rõ |
| Label contract | `service`, `environment`, `team`, `instance_id`, `job`, `instance` |
| Prometheus config | Bốn targets, target relabeling, scrape interval/timeout |
| Recording rules | Request rate và 5xx ratio theo service/environment/team |
| Alert rules | Instance DOWN, 5xx ratio cao, p95 latency cao |
| Alertmanager | Grouping/route tới lab webhook sink |
| Grafana | Datasource, overview, per-service, per-instance và health panels |
| Failure drills | Instance down/recovery, 5xx, slow, metadata drift, target removal |
| Runbook | Cách điều tra target, labels, query, rules và cardinality |
| Evidence | Target list, query outputs, alert notifications và acceptance record |

### 19.2. Checklist nghiệm thu kỹ thuật

#### A. Discovery và labels

- [ ] Prometheus có đủ bốn active targets.
- [ ] Mọi target có `job="app-instances"`.
- [ ] Checkout targets có `service="checkout"`, `environment="staging"`, `team="payments"`.
- [ ] Catalog targets có `service="catalog"`, `environment="staging"`, `team="commerce"`.
- [ ] `instance` khác nhau theo địa chỉ target.
- [ ] `instance_id` được tạo đúng từ `__address__`.
- [ ] Không có conflict exporter/target labels.
- [ ] Không có label động như request ID/user ID/raw URL.
- [ ] Query `count by(service,environment,team)(up)` cho số target mong đợi.

#### B. Metrics và PromQL

- [ ] `app_ready` có series cho từng target.
- [ ] `app_http_requests_total` có các operation/code labels đã định nghĩa.
- [ ] Histogram có `_bucket`, `_sum`, `_count`.
- [ ] RPS theo service khớp tổng các instances ở cùng evaluation window.
- [ ] Error ratio là fraction đúng, không bị nhân 100 hai lần.
- [ ] p95 được tính từ bucket aggregation và giữ `le`.
- [ ] No traffic/No data được phân biệt với scrape failure.
- [ ] Không dùng Gauge như Counter hoặc lấy mean-of-percentiles.

#### C. Rules và notification

- [ ] `promtool check config` PASS.
- [ ] `promtool check rules` PASS.
- [ ] Prometheus `/rules` hiển thị cả recording và alerting groups healthy.
- [ ] Dừng một instance tạo `up=0` và alert sau thời gian `for`.
- [ ] Alertmanager nhận alert và route tới `lab-webhook`.
- [ ] Webhook sink ghi nhận firing/resolved notification.
- [ ] Khôi phục instance làm target UP và alert resolved.
- [ ] Hiểu rõ alert `up=0` không phát hiện target bị xóa khỏi discovery hoàn toàn.

#### D. Grafana

- [ ] Datasource `Prometheus-Lab` kết nối đúng.
- [ ] Overview có service/environment labels.
- [ ] Per-instance panel có `instance_id`.
- [ ] RPS/error ratio/p95 có unit đúng.
- [ ] Panel hiển thị No data/Unknown khi telemetry thiếu.
- [ ] Dashboard variables lọc đúng service/environment/instance.
- [ ] Không dùng transformation để che label drift hoặc missing data.

#### E. Vận hành và bảo mật

- [ ] Có thể thêm checkout-3 mà không đổi service/environment/team.
- [ ] Đã ước lượng cardinality/sample rate.
- [ ] Không expose metrics port công khai.
- [ ] Không dùng credentials production trong lab.
- [ ] Có runbook cho target DOWN, label drift, alert delivery và cardinality.
- [ ] Có change/rollback record và người owner.

### 19.3. Thang điểm gợi ý

| Hạng mục | Điểm |
| --- | ---: |
| Discovery và label contract đúng | 25 |
| Exporter metrics và PromQL đúng semantics | 20 |
| Recording/alerting rules và Alertmanager | 20 |
| Grafana panels/variables/units | 15 |
| Failure drills và evidence | 10 |
| Cardinality/security/runbook | 10 |
| **Tổng** | **100** |

Mức đạt gợi ý: từ 80/100 và **không có lỗi nghiêm trọng** như label chứa PII, service/environment sai, không phát hiện được instance DOWN, query ratio sai semantics hoặc webhook endpoint lab bị expose công khai. Điểm số không thay thế review vận hành của tổ chức.

### 19.4. Bàn giao và ghi lại kết quả

Mẫu báo cáo:

~~~text
Project:
Environment:
Prometheus version:
Grafana version:
Alertmanager version:
Expected app instances:
Observed targets UP:
Label contract verified:
Recording rules healthy:
Alert tests passed:
Grafana panels verified:
Cardinality estimate:
Known limitations:
Runbook owner:
Change/revision:
Acceptance status:
~~~

Không ghi thông tin secrets/PII trong báo cáo. Nếu có lỗi chưa khắc phục, ghi trạng thái và owner thay vì đánh dấu PASS.

### 19.5. Dừng lab

~~~bash
docker compose down
~~~

Lệnh này dừng containers và network của Compose project nhưng giữ named volumes. Nếu muốn reset hoàn toàn lab, chỉ xóa volumes **đã xác minh thuộc đúng project disposable** sau khi không còn cần evidence; không áp dụng lệnh xóa volume rộng cho máy có workload khác.

## 20. Bài tập mở rộng và câu hỏi tự kiểm tra

### 20.1. Bài tập 1 — Thêm service search với hai instances

Nền tảng bổ sung service `search`, thuộc team `discovery`, môi trường `staging`, có hai instances `search-1` và `search-2`.

Yêu cầu:

1. Thêm hai app services dùng chung exporter code và cùng label contract.
2. Publish host ports khác nhau, giữ metrics port nội bộ.
3. Thêm target group `service="search"`, `environment="staging"`, `team="discovery"`.
4. Không sửa code exporter để hardcode service/team.
5. Kiểm tra `instance_id` được tạo tự động.
6. Xác minh tổng target count theo service là checkout=2, catalog=2, search=2.
7. Dashboard overview phải tự xuất hiện search mà không thêm một query riêng cho service.

**Tiêu chí đạt:** nhãn service/environment/team đúng trên tất cả series; không có label conflict; dashboard filter được search và per-instance drill down.

### 20.2. Bài tập 2 — Thêm production environment an toàn

Tạo một target `checkout-prod-1` cho service checkout trong môi trường production.

Yêu cầu:

1. Giữ cùng metric schema và label names.
2. Đặt `environment="production"` từ deployment metadata.
3. Dùng datasource/folder/permissions phù hợp để người chỉ có quyền staging không đọc được production.
4. Tạo variable filter environment và xác minh query expand đúng.
5. Không dùng dashboard transform để gộp staging và production.
6. Ghi lại policy retention/access nếu production được lưu cùng Prometheus.

**Tiêu chí đạt:** cùng service name nhưng environment được phân biệt rõ; query có thể lọc chính xác từng môi trường; quyền truy cập không bị mở rộng ngoài yêu cầu.

### 20.3. Bài tập 3 — Đánh giá cardinality khi mở rộng

Giả sử có 20 instances, 3 methods, 5 code values, 4 operations và histogram có 12 finite buckets.

Tính số series ứng dụng xấp xỉ:

- Counter: `20 × 3 × 5 × 4` nếu mọi combinations đều được tạo.
- Histogram: `20 × 3 × 4 × (12 + 1 + 2)` nếu histogram labels là method/operation, có 12 buckets hữu hạn + `+Inf` + `_sum` + `_count`.
- Gauge: 20 series nếu một gauge không có metric labels.

Hãy so sánh với lab cơ sở và đề xuất:

1. Label values nào cần giới hạn/chuẩn hóa?
2. Có cần tất cả histogram buckets không?
3. Có cần giữ method/code/operation trên recording rules tổng không?
4. Ước lượng samples/s theo scrape interval 15s.
5. Theo dõi self-metrics nào khi triển khai?

**Tiêu chí đạt:** phép tính có giả định rõ; phân biệt series count với samples/s; đề xuất giảm cardinality mà không làm mất dimensions cần thiết cho SLI.

### 20.4. Ba mươi câu hỏi tự kiểm tra

1. Vì sao `service` và `environment` nên được gắn ở target level trong dự án?
2. Nhãn nào Prometheus tự gắn để nhận diện scrape target?
3. `instance` khác `instance_id` trong lab như thế nào?
4. `job` có thể thay thế `service` trong mọi dashboard không?
5. `relabel_configs` chạy ở giai đoạn nào?
6. `metric_relabel_configs` khác `relabel_configs` ra sao?
7. Vì sao target vẫn có thể `up=1` khi một metric bị metric relabel drop?
8. `write_relabel_configs` ảnh hưởng local TSDB hay remote write?
9. Vì sao exporter không nên emit `service` nếu Prometheus đã sở hữu target metadata?
10. `honor_labels: false` xử lý xung đột target/exporter labels theo hướng nào?
11. Vì sao không dùng `request_id` làm metric label?
12. Python Counter `app_http_requests` được expose với suffix nào?
13. Một classic histogram có 7 finite buckets tạo bao nhiêu bucket series cho một label tuple, tính cả `+Inf`?
14. Vì sao phải giữ `le` khi tổng hợp classic histogram buckets?
15. Vì sao `rate()` nên được tính trước khi sum counters giữa instances?
16. Recording rule tổng theo service/environment/team loại bỏ những labels nào?
17. Vì sao alert 5xx có volume guard?
18. `AppInstanceDown` có phát hiện target bị xóa khỏi discovery hoàn toàn không?
19. Vì sao một target UP nhưng không có traffic không nhất thiết là application DOWN?
20. `group_wait`/`group_interval`/`repeat_interval` thuộc thành phần nào?
21. HTTP 200 từ lab webhook sink chứng minh điều gì và không chứng minh điều gì?
22. Vì sao Grafana per-instance panel cần `instance_id` trong legend?
23. Tại sao `count by(service,environment,team)(up)` không phải expected inventory độc lập?
24. Khi thêm checkout-3, những labels nào phải giữ nguyên?
25. Trong Kubernetes, ServiceMonitor `namespaceSelector` chọn namespace của đối tượng nào?
26. Prometheus `serviceMonitorSelector` chọn theo labels của đối tượng nào?
27. `targetLabels` trong ServiceMonitor copy metadata từ đâu?
28. Vì sao không copy toàn bộ Pod labels vào mọi metric?
29. Nếu 4 instances có 34 series ứng dụng mỗi instance, tổng xấp xỉ bao nhiêu?
30. Nêu các bằng chứng tối thiểu để nghiệm thu dự án end-to-end.

### 20.5. Đáp án định hướng

- **1–4.** (1) Metadata chung của target, áp dụng đồng nhất cho mọi samples. (2) `instance` (và `job`). (3) `instance` thường là scrape address; `instance_id` là logical ID từ relabeling. (4) Không; một service có thể có nhiều jobs.
- **5–8.** (5) Trước HTTP scrape, trên target labels. (6) Metric relabel chạy sau scrape trên samples trước local ingestion. (7) Vì target HTTP scrape vẫn thành công; `up` được Prometheus tạo riêng. (8) Remote write samples, không xóa local TSDB.
- **9–12.** (9) Tránh nhiều nguồn metadata/conflict và giữ code reusable. (10) Target labels được ưu tiên; exporter labels xung đột được xử lý theo semantics `exported_...`. (11) Cardinality rất lớn và có thể chứa dữ liệu nhạy cảm. (12) `app_http_requests_total`.
- **13–16.** (13) 8 bucket series: 7 finite + `+Inf`. (14) `histogram_quantile` cần bucket boundary. (15) Giữ reset semantics của từng counter trước khi tổng hợp. (16) `instance`, `instance_id`, `method`, `code`, `operation`.
- **17–20.** (17) Tránh alert trên tỷ lệ cao do lượng traffic quá nhỏ. (18) Không; cần inventory/coverage monitor. (19) Có thể load balancer không route request hoặc không có traffic. (20) Alertmanager.
- **21–24.** (21) Sink đã nhận webhook; không chứng minh provider/human ACK. (22) Để phân biệt các instances cùng service. (23) Nếu target bị xóa, series `up` cũng có thể biến mất. (24) `service=checkout`, `environment=staging`, `team=payments`.
- **25–28.** (25) Namespace chứa Service được ServiceMonitor chọn. (26) ServiceMonitor objects. (27) Kubernetes Service labels. (28) Pod labels có thể chứa values thay đổi/churn và tăng cardinality.
- **29–30.** (29) 136 series ứng dụng. (30) Target list/UP, labels, raw metric schema, recording/alert rules, notification path, Grafana panels, failure drills, cardinality/security và evidence.

## 21. Tài liệu tham khảo và kết luận

### 21.1. Tài liệu Prometheus

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape configs, static/file/service discovery, `relabel_configs`, `metric_relabel_configs`, alerting và rule files.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric names, labels, time series identity và samples.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/) — Counter, Gauge, Histogram, Summary và native histograms.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — quy ước tên metric, units và bounded labels.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/) — thiết kế instrumentation cho ứng dụng.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, lookback, staleness và label matchers.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `histogram_quantile` và range functions.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — rule groups, evaluation intervals và recording outputs.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — alert expressions, `for`, labels và annotations.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — bucket aggregation và percentile semantics.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB, retention và disk considerations.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — remote write queues, throughput và tuning.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — kiểm tra config, rules và unit testing.

### 21.2. Tài liệu Prometheus Operator/Kubernetes

- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/) — Prometheus CR, ServiceMonitor, PodMonitor, PrometheusRule và selectors.
- [Prometheus Operator — Getting started](https://prometheus-operator.dev/docs/getting-started/introduction/) — mô hình triển khai Operator.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/) — resource không được chọn, rule/target reconciliation.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Service selectors, ports và endpoints.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — giới hạn network access tới metrics ports.
- [Kubernetes — Labels and selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — metadata và selection semantics.

### 21.3. Tài liệu Grafana/Alertmanager

- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — datasource setup và query options.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — Instant/Range, resolution, `$__interval`, `$__rate_interval`.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — transformations và data frames.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/) — units, axes, stacking và null behavior.
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/) — Stat calculations và field display.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, routing, silences, inhibition và notification lifecycle.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/) — route, receiver, webhook và notification timings.

Đối chiếu tài liệu với **phiên bản thực tế** của Prometheus, Operator, Grafana và client library đã pin. Tên self-metrics, image paths, UI controls và một số feature flags có thể thay đổi theo release.

### 21.4. Kết luận

Dự án đã xây dựng một hợp đồng nhãn dùng chung cho nhiều instance: `service`, `environment` và `team` mô tả metadata của ứng dụng; `instance` và `instance_id` nhận diện từng target; `method`, `code` và `operation` mô tả các dimension metric có miền giá trị hữu hạn. Prometheus gắn metadata ở target level, scrape các instances, relabel target trước scrape, lưu samples vào TSDB và cung cấp PromQL/recording rules cho dashboard và alerting.

Khi thêm một instance mới, người vận hành chỉ cần đăng ký target với metadata đúng; các query tổng theo service/environment và dashboard đã có thể tự nhận instance đó. Khi mở rộng sang Kubernetes, ServiceMonitor/Prometheus selectors và Service labels tiếp tục giữ cùng contract. Điều này chỉ bền vững khi metadata có một nguồn quản trị rõ, không xung đột với exporter labels, không dùng nhãn động và được kiểm tra sau mỗi thay đổi.

**Dự án chỉ được nghiệm thu khi có bằng chứng runtime:** đủ targets UP, labelsets đúng, PromQL tổng và per-instance hợp lý, histogram/ratio đúng semantics, alert đi tới receiver, dashboard thể hiện đúng service/environment, scale-out không phá contract, và failure drills cho thấy hệ thống nhận diện được instance DOWN cũng như target bị loại khỏi discovery. Một dashboard đẹp hoặc một file cấu hình hợp lệ riêng lẻ chưa chứng minh pipeline đã hoạt động đầu cuối. Hãy giữ runbook, capacity/cardinality budget, bảo mật và regression tests cùng với cấu hình để hợp đồng nhãn tiếp tục đáng tin khi số service, instance và môi trường tăng lên.
