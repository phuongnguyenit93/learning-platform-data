# Hoàn thiện dashboard, quy trình sao lưu và hồ sơ chẩn đoán hệ thống

## 1. Đồ án cuối kỳ: từ metrics tới một hệ thống có thể vận hành

Một hệ thống **OBSERVABILITY_METRICS_PROMETHEUS** trưởng thành không chỉ là Prometheus scrape được `/metrics`, Grafana vẽ ra đường biểu đồ hoặc Alertmanager gửi một thông báo thử. Người vận hành cần trả lời được ba câu hỏi vào lúc xảy ra sự cố:

1. **Thấy đúng:** Dashboard có phát hiện dịch vụ lỗi, mất target, dữ liệu stale, lỗi query và giám sát chính bị chết không?
2. **Khôi phục được:** Nếu thay retention, mất volume hoặc nâng cấp Prometheus thất bại, bản sao dữ liệu ở đâu, khôi phục được đến timestamp nào và mất bao lâu?
3. **Giải thích được:** Có thể dựng lại timeline, bằng chứng PromQL/logs/config, giả thuyết, nguyên nhân gốc, quyết định và hiệu quả khắc phục không?

Bài thực hành tổng hợp này yêu cầu hoàn thiện **ba sản phẩm có thể kiểm tra độc lập**: dashboard vận hành, quy trình backup–restore đã diễn tập và hồ sơ chẩn đoán (diagnostic dossier). Các phần scrape, service discovery/relabeling, thiết kế labels, PromQL, recording/alerting rules, TSDB, Grafana, remote write, performance và cardinality được sử dụng xuyên suốt.

> **Giới hạn thực hành:** Tất cả ví dụ chạy trên **lab/staging được cấp quyền**, với dữ liệu synthetic. Không tự bật Admin API, xóa WAL/blocks, thay PVC/retention, phá networking, bắn notification tới người trực production hay phục hồi data vào volume đang sử dụng. Các đoạn cấu hình là mẫu học tập; phải pin version/digest và đối chiếu khả năng hỗ trợ của stack thực khi áp dụng.

## 2. Tiêu chí hoàn thành: ba deliverables và bằng chứng

| Sản phẩm | Nội dung bắt buộc | Bằng chứng nghiệm thu |
| --- | --- | --- |
| **D1. Dashboard sức khỏe** | Service SLI, target/discovery coverage, TSDB, rules, remote/alert delivery; phân biệt No Data và zero | Dashboard JSON/provisioning revision, screenshot có timestamp, danh sách panel queries và test cases |
| **D2. Sao lưu và khôi phục** | Strategy TSDB snapshot/off-volume; manifest/checksum, RPO/RTO, restore trên instance cô lập và rollback | Snapshot name, backup URI, checksums, test logs, restored query timestamps, actual RPO/RTO |
| **D3. Hồ sơ chẩn đoán** | Topology, baseline, symptom, hypotheses, evidence, decision tree, root cause, mitigation/verification, preventive actions | Dossier Markdown/JSON, UTC timeline, sanitized API logs, Grafana panel links, reviewer sign-off |

**Pass** không phải đã đủ ba tên file. Cần chứng minh dashboard phát hiện lỗi giả lập, bản backup thực sự đọc được và hồ sơ chẩn đoán phân biệt kết quả đo với suy đoán.

## 3. Sơ đồ kiến trúc capstone và failure domains

```mermaid
flowchart TD
  E["Synthetic checkout exporter"] -->|scrape 15s| P["Prometheus main"]
  N["Optional node exporter"] -->|scrape| P
  P --> T["Local TSDB: WAL/head/blocks"]
  P -->|"recording + alert rules"| A["Alertmanager test"]
  P -->|"PromQL HTTP API"| G["Grafana lab"]
  P -->|"Remote Write (optional)"| R["Remote backend"]
  T -->|"TSDB snapshot"| S["Snapshots on local data path"]
  S -->|"off-volume copy + checksums"| B["Backup repository"]
  B -->|"isolated restore"| X["Restored Prometheus test"]
  W["Independent watchdog (separate instance)"] -->|"probe main"| P
  W -->|"test notification path"| A
  G --> D["Evidence: dashboards, queries, timestamps"]
  X --> D
  A --> D
```

Không mặc định watchdog độc lập hoàn toàn chỉ vì nó chạy trong container khác: nếu dùng chung host/storage/network/Alertmanager với main, vẫn có **failure domain chung**. Nghiệm thu production-grade cần xác định failure domains và một notification route thực sự còn sống khi monitoring chính chết.

## 4. Môi trường đầu vào và giả định minh bạch

| Thuộc tính | Giá trị lab minh họa |
| --- | --- |
| Mô hình | Một Prometheus main, một demo exporter, Grafana, Alertmanager test; watchdog tùy chọn |
| Cluster identity | `cluster="lab-hcm"`, `environment="staging"` |
| Scrape interval | 15s |
| Rule evaluation interval | 30s |
| Dashboard refresh | 30s hoặc chậm hơn theo cost budget |
| Backup | TSDB snapshot + off-volume transfer + verified restore |
| Dữ liệu | Synthetic requests, request duration, readiness/event timestamp |
| RPO | 5 phút **mục tiêu**, phải đo và chấp nhận khoảng thiếu thật |
| RTO | 30 phút **mục tiêu**, không phải lời hứa |
| Scope lỗi | Chỉ dừng/sửa demo exporter và Prometheus lab được cấp phép |

Những giá trị trên là **đề bài**, không phải khuyến nghị áp dụng mọi production cluster. Version/digest Prometheus, Grafana, Python client, Docker/Compose và Alertmanager phải được pin phù hợp với nơi chạy lab.

## 5. Quy ước nộp bài và cấu trúc repository đề xuất

```text
observability-capstone/
  README.md
  compose.yaml
  .env.example                       # version pins, never secrets
  prometheus/
    prometheus.yml
    rules/
      checkout.rules.yml
      platform.rules.yml
    tests/
      checkout.test.yml
  exporter/
    demo.py
    requirements.lock                # version + hash pinned
  alertmanager/
    alertmanager.yml
  grafana/
    provisioning/
      datasources/prometheus.yaml
      dashboards/provider.yaml
    dashboards/platform-health.json
  backups/
    README.md                        # instructions, not raw secrets
  evidence/
    evidence-manifest.json
    dashboard-query-catalog.md
    restore-test.md
    incident-dossier.md
    checksums.sha256
  runbooks/
    monitoring-down.md
    missing-target.md
    tsdb-restore.md
```

**Đây là một cấu trúc dành cho repository lab giả định.** Worker của bài học chỉ ghi Markdown này; không tạo các files trên máy người học hoặc trong module ngoài phạm vi được giao.

## 6. Phân công vai trò và chuẩn nghiệm thu

| Vai trò | Quyền và trách nhiệm |
| --- | --- |
| Platform/SRE owner | Prometheus config, data contract, quality gates, rollback |
| App instrumentation owner | Metric naming/labels, request/histogram semantics |
| Dashboard owner | Grafana panels, variables, No Data/threshold behavior |
| Backup/storage owner | Snapshot, off-volume retention, restore drill, RPO/RTO |
| Alert delivery owner | Route/silence/test receiver, independent watchdog |
| Reviewer | Tái hiện kết quả, xem evidence và chấp nhận/bác bỏ |

Một người học có thể đảm nhiệm tất cả trong sandbox, nhưng khi vận hành thật phải có owner độc lập cho quyết định xóa dữ liệu hoặc thay đổi failure domain chung.

## 7. Lập kế hoạch trong bốn pha

```text
Pha 1. Foundation
  -> Metric contracts, identity, scrape, recording/alerting rules

Pha 2. Dashboard
  -> Datasource, panels, targets, labels, query cost, No Data

Pha 3. Recovery
  -> Snapshot, off-volume, hash, isolated restore, RPO/RTO

Pha 4. Diagnostics and acceptance
  -> Fault drills, evidence, causal analysis, rollback, review
```

Mỗi pha có các **điểm chặn**: không tính dashboard PASS khi nguồn metric không có contract; không tính backup PASS trước restore test; không tính incident closed khi chưa chứng minh điều kiện khỏe trở lại.

## 8. Chọn metric contract trước khi tạo dashboard

Đề xuất những series synthetic:

| Metric | Type | Labels ổn định | Ý nghĩa |
| --- | --- | --- | --- |
| `demo_requests_total` | Counter | `service,code` | Tổng lượt requests mô phỏng |
| `demo_request_duration_seconds_bucket` | Classic Histogram bucket | `service,le` | Phân phối thời gian xử lý |
| `demo_request_duration_seconds_sum` | Histogram sum | `service` | Tổng latency quan sát |
| `demo_request_duration_seconds_count` | Histogram count | `service` | Số lần quan sát |
| `demo_last_event_timestamp_seconds` | Gauge | `service` | Thời điểm business event gần nhất |
| `demo_inflight_requests` | Gauge | `service` | Số yêu cầu đang xử lý mô phỏng |
| `up{job="demo-checkout"}` | Prometheus-generated | `job,instance` | Trạng thái scrape có target |
| `prometheus_tsdb_head_series` | Gauge | Job của Prometheus | Cardinality local TSDB |

**Các nhãn bị cấm trong demo production-like:** raw URL chứa ID, `request_id`, `user_id`, email, token, dynamic pod UID vô hạn. Label `code` có tập giá trị nhỏ; `service` là tên hữu hạn. Số lượng series có thể dự báo và kiểm trong bài tập.

## 9. Đặt tên labels để kết nối bốn lớp

```text
Metric labels:  service="checkout", code="200"
Target labels:  job="demo-checkout", instance="demo-checkout:9464"
External:       cluster="lab-hcm", environment="staging"
Alert labels:   alertname, severity, team, service
Remote labels:  cluster, replica (nếu HA)
```

Prometheus **target labels**, **metric labels** và **external labels** không hiện diện giống nhau ở mọi query. External labels được thêm khi trao đổi với một số hệ thống bên ngoài (remote write/alerts), không tự động xuất hiện trên mọi local PromQL query. Đừng buộc Grafana local datasource lọc `cluster="lab-hcm"` khi series local không có label đó.

## 10. Tách đường dữ liệu và đường kiểm chứng

Dashboard dùng Prometheus main có thể mất dữ liệu khi main chết. Do đó hồ sơ nghiệm thu có hai loại evidence:

- **In-band:** tự metrics của main: `up`, scrape duration, WAL/head, rule duration, HTTP API.
- **Out-of-band:** probe/monitor độc lập tới main endpoints và canary/notification route.

Nếu main chết hoàn toàn, không thể yêu cầu **chính main** sinh alert rằng nó đã chết. Lỗi kiểu này phải được nhận biết từ một evaluator khác hoặc external uptime probe. Đừng để toàn bộ test “mất Prometheus” chỉ là panel Grafana đổi thành No Data mà không có alert đến nơi nhận.

## 11. Khởi tạo sandbox bằng Docker Compose: yêu cầu an toàn

Trong repository lab giả định, dùng Docker Compose hoặc Kubernetes namespace staging tương đương. **Không dùng default `latest` tags**. Ghi các biến trong `.env` bằng *image reference có tag/digest đã được xác minh*:

```dotenv
# Đây là biểu mẫu; điền refs đã kiểm và được phê duyệt.
PROMETHEUS_IMAGE=prom/prometheus@sha256:<digest>
ALERTMANAGER_IMAGE=prom/alertmanager@sha256:<digest>
GRAFANA_IMAGE=grafana/grafana@sha256:<digest>
PYTHON_IMAGE=python@sha256:<digest>
```

Các giá trị `<digest>` không phải literal image references hợp lệ: phải thay bằng digest thật trước khi chạy. Không ghi tokens hoặc mật khẩu Grafana vào `.env` commit công khai; secrets dùng secret manager/file riêng bỏ qua bởi Git. Quy trình preflight: Docker/Compose hỗ trợ, image refs đúng kiến trúc CPU, đủ RAM/disk cho Prometheus và quyền mount backup.

### Compose template

```yaml
# compose.yaml — staging/local only
services:
  prometheus:
    image: ${PROMETHEUS_IMAGE:?pin_image}
    container_name: prometheus-capstone-lab
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=7d
      # CHỈ lab: cho phép chụp TSDB snapshot qua Admin API.
      - --web.enable-admin-api
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules:/etc/prometheus/rules:ro
      - prom_data:/prometheus
    networks: [observability_lab]

  demo-checkout:
    image: ${PYTHON_IMAGE:?pin_image}
    command: >
      sh -c "python -m pip install --disable-pip-version-check
      -r /app/requirements.lock &&
      python /app/demo.py"
    environment:
      FAIL_EVERY: "50"
      SERVICE: "checkout"
    volumes:
      - ./exporter:/app:ro
    networks: [observability_lab]

  lab-webhook:
    image: ${PYTHON_IMAGE:?pin_image}
    command: python /app/webhook_sink.py
    volumes:
      - ./exporter:/app:ro
    networks: [observability_lab]

  alertmanager:
    image: ${ALERTMANAGER_IMAGE:?pin_image}
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
    ports:
      - "127.0.0.1:9093:9093"
    volumes:
      - ./alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
    networks: [observability_lab]

  grafana:
    image: ${GRAFANA_IMAGE:?pin_image}
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SECURITY_ADMIN_PASSWORD__FILE: /run/secrets/grafana_admin_password
    secrets: [grafana_admin_password]
    volumes:
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/var/lib/grafana/dashboards:ro
      - grafana_data:/var/lib/grafana
    networks: [observability_lab]

networks:
  observability_lab:
    internal: false

volumes:
  prom_data:
  grafana_data:

secrets:
  grafana_admin_password:
    # File local được gitignore; tạo với quyền riêng trong lab.
    file: ./secrets/grafana_admin_password
```

Lưu ý Compose ở đây là **template cho lab**: `internal: false` cho phép container có đường đi outbound tùy host policy; trong production-like staging cần chặn các egress không cần và không mount secrets production. Các cổng HTTP chỉ bind loopback. Tệp `./secrets/grafana_admin_password` phải có trước khi chạy Compose, nằm ngoài Git và không dùng default password; Grafana hỗ trợ `GF_SECURITY_ADMIN_PASSWORD__FILE` với Docker secrets. `--web.enable-admin-api` có quyền xóa dữ liệu qua các API khác; tuyệt đối không dùng bản Compose này để cung cấp một dịch vụ chia sẻ ngoài sandbox.

## 12. Exporter demo có metrics thật thay vì chỉ vẽ số ngẫu nhiên trên dashboard

Tạo `exporter/demo.py` trong **repository lab riêng**. Python client library `prometheus_client` cần được pin version trong `requirements.lock` (bao gồm hashes khi quy trình yêu cầu).

Ví dụ dependency pin tại thời điểm soạn bài:

```text
# exporter/requirements.lock
prometheus-client==0.26.0
```

Đây là release đã công bố trên PyPI vào tháng 7/2026; khi triển khai, kiểm compatibility/Python runtime và có thể tạo lock kèm hashes từ index đáng tin cậy. Compose mẫu cũng cần đặt mật khẩu Grafana admin mạnh qua **secret mount/secret manager của lab** thay vì dùng thông tin đăng nhập mặc định, ngay cả khi cổng chỉ bind loopback.

```python
import os
import time

from prometheus_client import Counter, Gauge, Histogram, start_http_server

SERVICE = os.getenv("SERVICE", "checkout")
FAIL_EVERY = max(1, int(os.getenv("FAIL_EVERY", "50")))

REQUESTS = Counter(
    "demo_requests_total",
    "Synthetic checkout operations",
    ["service", "code"],
)
DURATION = Histogram(
    "demo_request_duration_seconds",
    "Synthetic operation duration",
    ["service"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
LAST_EVENT = Gauge(
    "demo_last_event_timestamp_seconds",
    "Unix event time of last synthetic operation",
    ["service"],
)
INFLIGHT = Gauge(
    "demo_inflight_requests",
    "Synthetic operations currently being processed",
    ["service"],
)

for code in ("200", "500"):
    REQUESTS.labels(SERVICE, code).inc(0)
INFLIGHT.labels(SERVICE).set(0)

start_http_server(9464, addr="0.0.0.0")
counter = 0

while True:
    counter += 1
    code = "500" if counter % FAIL_EVERY == 0 else "200"
    with INFLIGHT.labels(SERVICE).track_inprogress():
        REQUESTS.labels(SERVICE, code).inc()
        DURATION.labels(SERVICE).observe(0.60 if code == "500" else 0.045)
        LAST_EVENT.labels(SERVICE).set(time.time())
    time.sleep(0.2)
```

### Ý nghĩa

- Một dòng request được mô phỏng sau khoảng 200ms, **không phải HTTP business requests thật**.
- `FAIL_EVERY=50` tương đương khoảng 2% errors theo chu kỳ dài; `FAIL_EVERY=5` tương đương khoảng 20%, tạo dữ liệu cho alerting drill.
- Classic histogram gồm bucket, sum, count, có thể tính p95 với `histogram_quantile`.
- `LAST_EVENT` lấy timestamp của sự kiện, khác timestamp Prometheus scrape.
- Không dùng dynamic user IDs/requests IDs trong labels.

**Không dùng exporter synthetic này làm SLI production.** Nó chỉ cung cấp dữ liệu kiểm chứng được để thực hành.

## 13. Webhook test receiver để quan sát alert delivery

Trong `exporter/webhook_sink.py`, sử dụng Python standard library. Đây là một endpoint **chỉ cho lab network**:

```python
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

MAX_BODY = 65536

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/alerts":
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length", "0"))
        if n <= 0 or n > MAX_BODY:
            self.send_error(413)
            return
        try:
            payload = json.loads(self.rfile.read(n))
            items = [
                {
                    "name": a.get("labels", {}).get("alertname"),
                    "status": a.get("status"),
                }
                for a in payload.get("alerts", [])
            ]
        except (ValueError, TypeError, AttributeError):
            self.send_error(400)
            return
        print(json.dumps({"received": items}), flush=True)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Receiver này **không làm bằng chứng người trực thật đã nhận page**. Nó chỉ xác nhận Alertmanager đã POST thành công tới webhook lab; không lưu raw alert labels để tránh PII/secret leakage trong logs.

## 14. Prometheus config: scrape và rule evaluations

```yaml
# prometheus/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: lab-hcm
    environment: staging

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-checkout
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-checkout:9464"]
        labels:
          service: checkout
          team: platform
```

### Kiểm logic labels

`service="checkout"` có thể xuất hiện từ target static labels và exporter metric labels. Nếu hai nơi cùng đặt label với giá trị khác nhau, hành vi `honor_labels` ảnh hưởng kết quả; không tùy ý bật `honor_labels: true` để che xung đột. Demo dùng cùng giá trị; production nên có **một chủ sở hữu cho label contract**.

### Không đưa kết quả của `external_labels` vào local Grafana selector mù quáng

Một local query `up{cluster="lab-hcm"}` có thể rỗng dù `up{job="demo-checkout"}` có sample. External labels phục vụ đường truyền/alerting; muốn local dashboard theo cluster phải gắn label thực vào targets hoặc dùng datasource/multi-cluster contract phù hợp.

## 15. Recording rules: ổn định dashboard và giảm query lặp lại

```yaml
# prometheus/rules/checkout.rules.yml
groups:
  - name: demo-checkout-sli
    interval: 30s
    rules:
      - record: job:demo_requests:rate5m
        expr: |
          sum by (job, service) (
            rate(demo_requests_total{job="demo-checkout"}[5m])
          )

      - record: job:demo_errors:rate5m
        expr: |
          sum by (job, service) (
            rate(demo_requests_total{
              job="demo-checkout",code=~"5.."
            }[5m])
          )

      - record: job:demo_errors:ratio5m
        expr: |
          job:demo_errors:rate5m
          /
          clamp_min(job:demo_requests:rate5m, 1e-9)

      - record: job:demo_latency_p95:seconds
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, service, le) (
              rate(demo_request_duration_seconds_bucket{
                job="demo-checkout"
              }[5m])
            )
          )
```

### Điều kiện đúng

- Các recording metrics chỉ xuất hiện sau đủ mẫu trong cửa sổ 5m và evaluation chạy thành công.
- `demo_errors:ratio5m` là tỷ lệ lỗi trên requests hợp lệ; **không** gọi một vector rỗng là tỷ lệ lỗi 0%.
- `clamp_min` tránh chia cho 0 nhưng **không** thay bài toán missing-data: phải có panel coverage và freshness khác.
- `histogram_quantile` áp dụng cho classic histogram sau `sum by (le,...)`; không lấy `avg(p95)` của nhiều instances làm p95 toàn hệ thống.
- Dashboard phải cho biết alert/rule engine có chạy không, tránh đánh đồng recording metric stale với ứng dụng khỏe.

## 16. Alerting rules cho bài tập, không route đến on-call thật

```yaml
# Đặt tiếp trong nhóm rules hoặc nhóm riêng ở file lab.
groups:
  - name: demo-checkout-alerts
    interval: 30s
    rules:
      - alert: DemoCheckoutTargetDown
        expr: up{job="demo-checkout"} == 0
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Demo checkout target down"

      - alert: DemoCheckoutHighErrorRatio
        expr: |
          (job:demo_errors:ratio5m{job="demo-checkout"} > 0.05)
          and on (job, service)
          (job:demo_requests:rate5m{job="demo-checkout"} > 0.1)
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Synthetic checkout error ratio over 5%"

      - alert: DemoCheckoutEventStale
        expr: |
          time() - demo_last_event_timestamp_seconds{
            job="demo-checkout"
          } > 120
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Checkout event timestamp has not advanced"
```

**Quan trọng:** Nếu exporter chết và series stale/biến mất, alert `DemoCheckoutEventStale` có thể **không firing** vì biểu thức trả empty vector. `DemoCheckoutTargetDown` bắt lỗi scrape; để phát hiện target mất khỏi discovery phải có **expected inventory** được giám sát độc lập.

## 17. Alertmanager route tới webhook sandbox

```yaml
# alertmanager/alertmanager.yml
global:
  resolve_timeout: 5m

route:
  receiver: lab-webhook
  group_wait: 10s
  group_interval: 30s
  repeat_interval: 4h
  group_by: [alertname, job]

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://lab-webhook:8000/alerts
        send_resolved: true
```

### Thực hành

1. Xác minh Alertmanager đọc config: `amtool check-config` với binary tương thích.
2. Khi synthetic alert firing, kiểm `ALERTS` ở Prometheus.
3. Kiểm Alertmanager UI có alert identity/receiver.
4. Kiểm `docker compose logs lab-webhook` thấy một entry sanitized.
5. Giữ test endpoint **không có host port mapping**, không gửi notifications tới production channels.

Việc Grafana hiển thị alert firing không chứng minh receiver nhận được. Nếu Alertmanager hoặc webhook xuống, cần phân biệt firing state với delivery state.

## 18. Grafana provisioning: datasource và dashboard cùng version control

```yaml
# grafana/provisioning/datasources/prometheus.yaml
apiVersion: 1
datasources:
  - name: Prometheus Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
```

```yaml
# grafana/provisioning/dashboards/provider.yaml
apiVersion: 1
providers:
  - name: capstone-health
    type: file
    updateIntervalSeconds: 30
    disableDeletion: true
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
```

Grafana có nhiều schema/version dashboard, trong đó **classic JSON và dashboard v2 resource format** có khác biệt. Chọn một format hợp với version đang pin, kiểm import/provision rồi commit exported file tương ứng; không hứa một JSON cho mọi release. File provisioning là **source of truth**: sửa dashboard trong UI có thể bị ghi đè khi provisioning cập nhật. <https://grafana.com/docs/grafana/latest/administration/provisioning/>.

## 19. Khởi động, kiểm parser và đọc các đường dữ liệu

Trong **repo lab** đã tạo đầy đủ files và thay placeholders:

```bash
# Không dùng những lệnh này với cluster production.
docker compose config
docker compose up -d
docker compose ps

# Kiểm Prometheus main qua port loopback.
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="demo-checkout"}'

# Xem alerts ở môi trường lab.
curl -fsS http://127.0.0.1:9090/api/v1/alerts
```

**Lưu ý:** Demo exporter cần thư viện `prometheus_client` theo `requirements.lock`. Các container chính có thể mất thời gian tải image/replay WAL; readiness là điều kiện bắt đầu test, không chứng minh metric family đã có. Đợi nhiều chu kỳ scrape/rule evaluation rồi kiểm output.

## 20. Bộ preflight tests để chặn lỗi từ sớm

```bash
# Chạy bằng promtool/amtool tương thích version đã pin.
promtool check config prometheus/prometheus.yml
promtool check rules prometheus/rules/checkout.rules.yml
amtool check-config alertmanager/alertmanager.yml

# Khi đã tạo fixture:
promtool test rules prometheus/tests/checkout.test.yml
```

Lệnh `promtool check config` đọc rule references từ những paths có thể không trùng đường dẫn bên ngoài container. Với `rule_files: /etc/prometheus/rules/*.yml`, full-check phải **mount đúng đường dẫn trong validation container** hoặc kiểm config đã render ở môi trường tương thích. Không tự coi `check config` trên host báo “file not found” là lệnh có thể bỏ qua; tách syntax-only và full check theo quy trình.

## 21. Unit test bắt lỗi alert quá sớm và hồi phục

Trong `prometheus/tests/checkout.test.yml` tạo fixture tối thiểu cho rule **DemoCheckoutTargetDown** (file chứa alert ở mục 16 cần được lưu riêng, ví dụ `checkout-alerts.rules.yml`, chứ không thêm root `groups` thứ hai vào cùng file):

```yaml
rule_files:
  - ../rules/checkout-alerts.rules.yml

evaluation_interval: 30s
tests:
  - name: target-down-pending-firing-recovery
    interval: 30s
    input_series:
      - series: 'up{job="demo-checkout",instance="demo-checkout:9464",service="checkout",team="platform"}'
        # 0=healthy, 30s=down, 60s=down, 90s=down, 120s=recovery
        values: '1 0 0 0 1'
    alert_rule_test:
      - eval_time: 60s
        alertname: DemoCheckoutTargetDown
        exp_alerts: []
      - eval_time: 90s
        alertname: DemoCheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: demo-checkout
              instance: demo-checkout:9464
              service: checkout
              team: platform
              severity: warning
            exp_annotations:
              summary: Demo checkout target down
      - eval_time: 120s
        alertname: DemoCheckoutTargetDown
        exp_alerts: []
```

### Diễn giải

- Alert nhận lần đầu tại 30s, chưa firing tại 60s, firing tại 90s khi `for: 1m` thỏa.
- Sau khi `up=1` tại 120s, alert biến mất khỏi firing result.
- `exp_alerts: []` xác nhận không có firing alerts tại mốc đó, **không xác nhận chính xác pending vs inactive**; muốn kiểm pending state dùng API/staging test bổ sung.
- Không gộp expected labels/annotations bằng fixture “rỗng” cho qua, vì `team`/`severity` là hợp đồng định tuyến.

Nguồn chuẩn: [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/).

## 22. Expected target inventory: phân biệt down với missing

Một target đang được scrape nhưng lỗi kết nối tạo `up=0`. Một target bị xóa khỏi service discovery hoặc job config có thể khiến series `up` biến mất sau staleness handling. Chúng phải được ghi nhận khác nhau.

Trong **file rules riêng**, dùng inventory một target lab **cố định**:

```yaml
groups:
  - name: demo-target-inventory
    interval: 30s
    rules:
      - record: monitoring_expected_target
        expr: vector(1)
        labels:
          job: demo-checkout
          instance: demo-checkout:9464

      - alert: DemoCheckoutTargetMissing
        expr: |
          monitoring_expected_target{job="demo-checkout"}
          unless on (job, instance)
          up{job="demo-checkout"}
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Demo checkout target absent from discovery"
```

### Bài kiểm tra tối thiểu

| Kịch bản | `up` của target | Down alert | Missing alert |
| --- | --- | --- | --- |
| Healthy | 1 | Không | Không |
| Exporter tắt nhưng target vẫn cấu hình | 0 | Có sau `for` | Không |
| Target không còn trong discovery | Không có series | Không | Có sau `for` |
| Main Prometheus chết | Không có evaluator | Không tự page | Không tự page |

Inventory constant từ **cùng Prometheus** giúp lab minh họa logic missing, nhưng **chưa độc lập với chính Prometheus hoặc GitOps config**. Khi đưa production, inventory nên bắt nguồn từ desired-state/controller đáng tin, có owner/coverage và watchdog riêng để phát hiện evaluator chết.

## 23. Dashboard layout: từ trạng thái tổng thể đến nguyên nhân

Thiết kế dashboard `Platform & Checkout Health` gồm sáu hàng:

| Hàng | Nội dung | Quy tắc trạng thái |
| --- | --- | --- |
| A. Tín hiệu tin cậy | Prometheus availability (external), source sample age, expected target coverage | Unknown ≠ Healthy |
| B. Dịch vụ checkout | Throughput, error ratio, p95 latency, in-flight | No traffic ≠ missing source |
| C. Discovery & scrape | Target `up`, scrape duration, scraped samples, missing targets | Down khác absent |
| D. Prometheus engine | TSDB head series, append rate, WAL/blocks disk, CPU/RSS | Capacity headroom, rule failures |
| E. Alerts & delivery | Pending/firing, rule evaluation, Alertmanager route/ack | Firing khác delivered |
| F. Recovery & remote | Backup freshness/restore last pass, optional remote write lag | Verified backup khác file exists |

Hàng đầu chỉ có số màu xanh khi **có bằng chứng tích cực**. Một panel rỗng do datasource lỗi phải là *Unknown/Error*, không tự thay thành 0.

## 24. Panel catalog: những query phải chạy được trước khi tạo JSON

| ID | Panel | PromQL | Đơn vị |
| --- | --- | --- | --- |
| A1 | Main self-scrape | `up{job="prometheus"}` | 0/1 |
| A2 | Checkout scrape | `up{job="demo-checkout"}` | 0/1 |
| A3 | Target missing | `monitoring_expected_target unless on(job,instance) up{job="demo-checkout"}` | target list |
| B1 | Requests/s | `job:demo_requests:rate5m` | req/s |
| B2 | Error ratio | `100*job:demo_errors:ratio5m` | % |
| B3 | p95 duration | `job:demo_latency_p95:seconds` | seconds |
| B4 | Business event age | `time()-demo_last_event_timestamp_seconds` | seconds |
| B5 | In-flight synthetic ops | `demo_inflight_requests` | count |
| C1 | Scrape duration | `scrape_duration_seconds{job="demo-checkout"}` | seconds |
| C2 | Scraped samples | `scrape_samples_scraped{job="demo-checkout"}` | samples/scrape |
| D1 | TSDB active series | `prometheus_tsdb_head_series` | series |
| D2 | Local append rate | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | samples/s |
| D3 | Process RSS | `process_resident_memory_bytes{job="prometheus"}` | bytes |
| D4 | TSDB blocks storage | `prometheus_tsdb_storage_blocks_bytes` | bytes |
| E1 | Rule missed evaluations | `increase(prometheus_rule_group_iterations_missed_total[15m])` | count |
| E2 | Active firing | `ALERTS{alertstate="firing"}` | alert list |
| F1 | Remote write pending | `prometheus_remote_storage_samples_pending` | samples |
| F2 | Remote write sent age | `time()-prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | seconds |

**Lưu ý:** Các self-metrics có thể đổi tên/labels giữa Prometheus versions. Chỉ thêm panel khi series được xác nhận trên endpoint `/metrics` của bản đang chạy. F1/F2 optional; nếu chưa cấu hình remote backend, hiển thị *Not applicable* theo thông tin cấu hình, không tô xanh số 0 giả.

## 25. Panel A1: vì sao main self-scrape vẫn có điểm mù

```promql
up{job="prometheus"}
```

Khi main Prometheus chết, query tới nó thất bại; không có cơ chế để chính main đánh giá `up{job="prometheus"}==0` rồi page. Vì vậy:

1. A1 đo self-scrape **khi main còn vận hành**.
2. Một independent watchdog scrape `prometheus:9090` hoặc probe `/-/ready` từ failure domain riêng.
3. Watchdog gửi notification qua một route có thể vẫn hoạt động khi main chết.
4. Dashboard chỉ hiển thị trạng thái watchdog nếu nguồn độc lập thực sự queryable; nếu không, gắn nhãn giới hạn.

Trong capstone một máy, watchdog optional chỉ giúp thử logic; muốn nhận điểm *resilience*, phải chứng minh failure-domain separation.

## 26. Panel A3: số lượng targets expected có mẫu số độc lập

```promql
# Những identities mong đợi không có up series.
monitoring_expected_target{job="demo-checkout"}
  unless on(job,instance)
up{job="demo-checkout"}

# Số expected targets.
count(monitoring_expected_target{job="demo-checkout"})

# Số targets discovered hiện có.
count(up{job="demo-checkout"})
```

### Tình huống giả định

```text
Expected=3
Discovered=2
Scrape successful=2

avg(up) = 100% trong 2 discovered targets
Coverage expected = 2/3 = 66,7%
Expected scrape success = 2/3 = 66,7%
```

Không gọi `avg(up)=1` là 100% availability trên tập expected. Với bài lab hiện tại expected=1, nhưng người học phải mô phỏng trường hợp nhiều targets trong hồ sơ chẩn đoán để chứng minh hiểu mẫu số.

## 27. Panel B2: tránh gán tỷ lệ lỗi bằng zero khi thiếu series

```promql
100 *
(
  sum by(job,service) (
    rate(demo_requests_total{
      job="demo-checkout",code=~"5.."
    }[5m])
  )
  /
  clamp_min(
    sum by(job,service) (
      rate(demo_requests_total{job="demo-checkout"}[5m])
    ),
    1e-9
  )
)
```

Một rate bằng 0 khi exporter đã expose counter đúng và không có requests là hợp lệ. Một **empty vector** sau exporter rớt khỏi target hoặc recording rule ngừng evaluate là thiếu dữ liệu; phải đặt trạng thái No Data/Unknown, không dùng `or vector(0)` mù quáng.

### Cơ chế panel

- Stat gauge error ratio hiển thị %.
- Có indicator `up`/source presence cạnh bên.
- Thresholds ví dụ dưới 1%, 1–5%, trên 5% phải được test bằng dữ liệu; với synthetic exporter baseline 2%, threshold có thể đặt 5% để lab fault.
- Nếu `requests/s` gần 0, alert `error ratio >5%` có thể nhiễu; rule ví dụ có demand gate >0.1 req/s.

## 28. Panel B3: p95 latency từ histogram

```promql
histogram_quantile(
  0.95,
  sum by (job, service, le) (
    rate(demo_request_duration_seconds_bucket{
      job="demo-checkout"
    }[5m])
  )
)
```

Với classic histograms, các bucket theo `le` **cộng dồn**. Khi aggregate phải giữ `le`, và dùng `rate` **trước** `sum` để xử lý counter resets per-series. Không tính p95 toàn hệ thống bằng `avg(p95 của từng Pod)`. Nếu dùng native histogram thì query khác và cần backend compatibility; dự án này dùng classic để dễ quan sát.

### Định nghĩa ngưỡng

Ví dụ SLO p95 dưới 250ms trên tải lab thông thường; khi có lỗi, histogram có sample 600ms. Nhưng thực tế p95 chỉ có ý nghĩa khi sample count đủ: thêm panel `rate(demo_request_duration_seconds_count[5m])` hoặc request volume để tránh nhận định từ vài samples.

## 29. Panel B4: freshness của event khác freshness của sample

```promql
# Tuổi sample scrape — Prometheus vừa lấy được hay không?
time() - timestamp(demo_last_event_timestamp_seconds{
  job="demo-checkout"
})

# Tuổi sự kiện — business loop đã xử lý mới hay chưa?
time() - demo_last_event_timestamp_seconds{
  job="demo-checkout"
}
```

Khi exporter vẫn trả `/metrics` và sample timestamp mới, nhưng business loop đứng, phép tính đầu nhỏ còn phép tính thứ hai tăng. Dashboard phải hiển thị **cả hai hoặc phân biệt bằng nhãn rõ**. Nếu metric biến mất hoàn toàn, age query rỗng; thêm presence/inventory check, không diễn giải rỗng thành 0s.

## 30. Panel D: TSDB và disk headroom

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_samples_appended_total[5m])

prometheus_tsdb_storage_blocks_bytes

prometheus_tsdb_wal_storage_size_bytes
```

### Cần đo thêm bên ngoài Prometheus

```text
Filesystem/PVC capacity and available bytes
Container RSS/working set and memory limit
Query CPU/latency/HTTP error rates
WAL/head/compaction errors and disk IO
Backup snapshot directory size and free-space reserve
```

Không cộng `blocks + WAL + head` rồi khẳng định bằng `df`: filesystem metadata, compaction temporary, snapshots và các files khác có thể tạo chênh lệch. Với Kubernetes dùng `kubelet_volume_stats_*` nếu CSI export; nếu không phải có collector/storage-provider alternative.

## 31. Mẫu dashboard JSON tối thiểu có thể đưa vào provisioning

Trong file `grafana/dashboards/platform-health.json` của repository lab, có thể bắt đầu từ **classic dashboard JSON** này, rồi bổ sung panels theo catalog. Đã dùng đúng UID `prometheus-lab` của datasource provisioning:

```json
{
  "uid": "capstone-platform-health",
  "title": "Capstone | Platform & Checkout Health",
  "tags": ["lab", "prometheus", "capstone"],
  "timezone": "utc",
  "schemaVersion": 39,
  "version": 1,
  "refresh": "30s",
  "time": {"from": "now-1h", "to": "now"},
  "panels": [
    {
      "id": 1,
      "title": "Checkout scrape up",
      "type": "stat",
      "datasource": {"type": "prometheus", "uid": "prometheus-lab"},
      "gridPos": {"h": 6, "w": 8, "x": 0, "y": 0},
      "targets": [
        {
          "refId": "A",
          "expr": "up{job=\"demo-checkout\"}",
          "instant": true
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "none", "noValue": "No Data"},
        "overrides": []
      },
      "options": {
        "colorMode": "value",
        "graphMode": "none",
        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": false}
      }
    },
    {
      "id": 2,
      "title": "Error ratio",
      "type": "timeseries",
      "datasource": {"type": "prometheus", "uid": "prometheus-lab"},
      "gridPos": {"h": 8, "w": 12, "x": 0, "y": 6},
      "targets": [
        {
          "refId": "A",
          "expr": "100 * job:demo_errors:ratio5m{job=\"demo-checkout\"}"
        }
      ],
      "fieldConfig": {
        "defaults": {"unit": "percent", "min": 0, "max": 100},
        "overrides": []
      }
    },
    {
      "id": 3,
      "title": "TSDB head series",
      "type": "timeseries",
      "datasource": {"type": "prometheus", "uid": "prometheus-lab"},
      "gridPos": {"h": 8, "w": 12, "x": 12, "y": 6},
      "targets": [
        {"refId": "A", "expr": "prometheus_tsdb_head_series{job=\"prometheus\"}"}
      ],
      "fieldConfig": {
        "defaults": {"unit": "short"},
        "overrides": []
      }
    }
  ]
}
```

**Version caveat:** `schemaVersion` và panel JSON fields khác nhau giữa Grafana releases; đây là **bản khởi tạo classic format**, phải import/provision trên đúng Grafana version đã pin rồi export JSON đã được Grafana chấp nhận để commit. Dashboard v2 là một resource format khác; không bọc tự ý classic JSON trong schema v2. Các dashboards hoàn chỉnh còn cần annotations, thresholds, panel links, variable definitions và consistency checks.

## 32. Biến Grafana để lọc đúng và không gây query fan-out

| Biến | Loại | Giá trị ví dụ | Matcher |
| --- | --- | --- | --- |
| `job` | Query/constant | `demo-checkout` | `job=~"$job"` nếu multi-value |
| `instance` | Query | `demo-checkout:9464` | `instance=~"$instance"` nếu multi-value |
| `service` | Query | `checkout` | `service=~"$service"` nếu multi-value |
| `environment` | Constant tùy datasource | `staging` | Chỉ lọc nếu series **có** label |

### Cách tạo biến

Trong Grafana, chọn datasource Prometheus, query variables tương thích plugin version. Với single-value có thể dùng `job="$job"`, còn multi-value/All thường cần `job=~"$job"`. Đặt `All` có kiểm soát, tránh regex match mọi series khi dashboard vẫn cần lọc cụ thể theo tenant.

**Tránh ba lỗi:** dùng `=` với multi-value regex; lọc `cluster` ở local metrics không có label này; và cho biến All mở quá nhiều jobs khiến query CPU tăng.

## 33. Dashboard có thể xanh giả nếu lấy 0 thay cho No Data

Sai lầm phổ biến:

```promql
job:demo_errors:ratio5m or vector(0)
```

Khi left vector rỗng, `vector(0)` tạo **một unlabeled series** giá trị 0. Nó không lấp zero đúng từng `job/service` và có thể che mất rule/scrape outage. Một panel tỷ lệ lỗi xanh trong khi source metrics mất là false-green.

### Hành vi mong muốn

| Input | Panel error ratio | Panel scrape health | Overall |
| --- | --- | --- | --- |
| Requests có, errors=0 | 0% | Up | Healthy có điều kiện |
| Requests có, 20% errors | 20% | Up | Degraded |
| Requests=0 nhưng metric present | 0% hoặc N/A theo SLO | Up | Idle/Unknown demand |
| Metric name bị xóa | No Data | Up | Data contract failed |
| Target vẫn discovered nhưng down | No Data/stale | Down | Unavailable |
| Target biến khỏi SD | No Data | Missing inventory | Unavailable |
| Prometheus chính chết | Datasource error | Watchdog external down | Monitoring outage |

Color mapping là **đặc tả nghiệm thu**, không chỉ trang trí. Các panels liên quan phải được test bằng fault injection và timestamps.

## 34. Dashboard annotations là bằng chứng nhân quả

Thêm annotations từ nguồn deploy/incident đã được duyệt:

```text
12:01Z Deploy demo exporter v1
12:05Z Change FAIL_EVERY=5 (20% synthetic errors)
12:08Z High error alert begins firing
12:09Z Alertmanager test webhook ACK
12:12Z Revert FAIL_EVERY=50
12:16Z Alert resolves after evaluation behavior
```

**Các mốc trên chỉ minh họa**, không phải output đã chạy. Khi làm bài, phải lấy thời gian từ events/CI/logs thật. Một screenshot màu đỏ không chứng minh nguyên nhân là deploy nếu không có correlation, before/after metrics và loại trừ các giả thuyết khác.

## 35. Dashboard drilldown: mỗi panel phải dẫn đến nơi sửa được

| Panel | Link gợi ý | Kết quả mong muốn |
| --- | --- | --- |
| Target down | Prometheus `/targets` filtered job | Last scrape error/relabel state |
| Target missing | `/service-discovery` và expected inventory | Missing identity and selector |
| Errors/latency | App service runbook/logs/traces (nếu có) | Ảnh hưởng và phạm vi |
| Rule failures | Prometheus `/rules`/rule API | Rule expression/health/duration |
| TSDB head/PVC | Storage dashboard, TSDB status API | Top series/cardinality/disk |
| Remote write lag | Queue/receiver diagnostics | Sender/receiver/visibility |
| Alert delivery | Alertmanager UI/test receiver | Route/silence/ACK |
| Backup age | Backup manifest + restore report | Last VERIFIED recovery point |

**Links phải mang context** (job, instance, time range, environment) nhưng không gửi tokens/PII qua URL params.

## 36. Cần một panel riêng cho rule evaluation và freshness

```promql
# Lỗi đánh giá rules, theo metric mà version hiện có.
increase(prometheus_rule_evaluation_failures_total[15m])

# Những vòng rule group missed.
increase(prometheus_rule_group_iterations_missed_total[15m])

# Thời gian đánh giá group so interval.
100 *
prometheus_rule_group_last_duration_seconds
/
clamp_min(prometheus_rule_group_interval_seconds, 0.001)

# Kiểm một recording output có sample mới.
time() - timestamp(job:demo_requests:rate5m)
```

**Giải thích:** rule group có thể health flag tốt nhưng expression trả empty vector do input mất; cần kiểm **output presence**. Nếu metric evaluation failure tự biến mất, dashboard phải cho Unknown, không tính zero.

## 37. Kiểm Alertmanager delivery end-to-end

Sử dụng thử nghiệm `DemoCheckoutHighErrorRatio` sau tăng lỗi synthetic:

```text
Demo exporter emits 20% errors
  -> Prometheus recording ratio > 5%
  -> Alert pending for 2m
  -> Prometheus ALERTS{alertstate="firing"}
  -> Alertmanager receives alert
  -> Route lab-webhook
  -> HTTP 2xx + sanitized webhook log
```

### Bằng chứng cần lưu

1. Error ratio trước/sau đổi `FAIL_EVERY`, có UTC timestamp.
2. `ALERTS`/`/api/v1/alerts` shows pending/firing theo `for`.
3. Alertmanager UI/route đã match receiver, không bị silence/inhibit.
4. Log test webhook có alertname + firing/resolved, không chứa raw secrets.
5. Delay từ alert firing tới webhook nhận nằm trong budget test.

**Không gọi webhook ACK là pager acknowledged**. Production cần test channel/receiver thực theo chính sách, nhưng không dùng production paging cho bài tập.

## 38. No Data cho một metric vốn không có cũng là một bài test

Hãy mô phỏng đổi tên `demo_requests_total` thành `demo_ops_total` **trong lab**, trong khi `/metrics` vẫn phục vụ 200 và `up=1`. Khi đó:

1. Panel `up` vẫn xanh.
2. Recording rule dựa trên `demo_requests_total` có thể trả empty vector.
3. Error ratio panel mất dữ liệu và có thể bị Grafana biểu diễn thành No Data.
4. Alert ratio có thể không firing vì không có vector; không có nghĩa ứng dụng đã khỏe.
5. Một contract alert/presence test phải báo thiếu metric family.

Chỉ nghiệm thu dashboard khi người học chứng minh được **tình huống này không bị trình bày là 0% errors/Healthy**.

## 39. Một panel backup freshness cần metric hoặc manifest độc lập

Không thể tin vào “backup process return 0” nếu snapshots chưa transfer hoặc restore fail. Có thể expose **kết quả đã được kiểm** từ job backup riêng, ví dụ:

```text
monitoring_backup_last_verified_timestamp_seconds{
  cluster="lab-hcm",backup_type="tsdb"
} 1796550000

monitoring_backup_restore_test_success{
  cluster="lab-hcm",backup_type="tsdb"
} 1
```

Những metrics trên là **custom contract do backup controller/exporter tạo**, **không phải Prometheus built-in**. Không hardcode số timestamp cố định vào production; phải cập nhật từ kết quả verify/restore thật. Nếu backup controller mất series, freshness query rỗng; cần independent presence check.

### Query

```promql
time() - monitoring_backup_last_verified_timestamp_seconds{
  backup_type="tsdb"
}

monitoring_backup_restore_test_success{backup_type="tsdb"}
```

Không dùng timestamp “snapshot created” thay cho “backup verified” khi transfer/restore chưa hoàn tất.

## 40. Định nghĩa dashboard DONE với kiểm chứng định lượng

Một reviewer có thể đánh dấu DONE khi:

- Datasource connection đúng, read-only access, không dùng admin token.
- Mỗi panel PromQL có source metric contract, unit, threshold, owner và runbook link.
- Six dashboard rows đúng nội dung và có **No Data** handling.
- Dashboard variables không làm trộn tenants/HA replicas hoặc lọc sai external labels.
- Fault normal/high-errors/down/missing/stale có expected panel states.
- Một out-of-band watchdog **được mô tả hoặc triển khai thật** theo mức đề bài.
- Alert pipeline và webhook test có receipt evidence.
- Query CPU/refresh interval hợp lý, không tạo self-induced overload.
- Dashboard JSON đã được **export lại từ Grafana version thực** và lưu trong source control.

Đừng nghiệm thu chỉ bằng một screenshot: nó là ảnh một thời điểm, không chứng minh hệ thống đổi trạng thái đúng khi lỗi xảy ra.

## 41. Chọn chiến lược backup cho capstone trước khi chạm dữ liệu

Đề bài sử dụng TSDB snapshot **có head** qua API Prometheus lab, rồi chuyển ra một **volume/backup store khác**. Nếu không được phép bật Admin API, chọn **cold backup khi đã graceful-stop** Prometheus lab hoặc CSI snapshot có restore drill.

| Phương án | Khi chọn | Rủi ro/giới hạn |
| --- | --- | --- |
| Prometheus TSDB snapshot | Cần snapshot nhất quán theo TSDB khi service đang chạy | Admin API có quyền mạnh, snapshot ban đầu ở data path |
| Snapshot `skip_head=true` | RPO lớn hơn được chấp nhận rõ | Recent samples chưa compact có thể thiếu |
| Cold copy sau graceful stop | Admin API bị cấm, downtime lab được chấp thuận | Không có scrape/alerts từ instance bị dừng |
| CSI VolumeSnapshot | Kubernetes PVC/CSI có snapshot support | Có thể chỉ crash-consistent; cần restore verify |
| Remote backend | Có backend lưu dài hạn với DR design | Không mặc định tái tạo được nguyên TSDB local |

Không gọi một thư mục `snapshots/` trên cùng Docker volume là **backup chống mất volume**. Khi volume bị xóa, snapshot cũng có thể mất; phải chuyển ra failure domain khác và kiểm khôi phục.

## 42. RPO và RTO phải đo theo mẫu dữ liệu, không theo tên snapshot

- **RPO mục tiêu:** tối đa 5 phút mất dữ liệu lịch sử.
- **RTO mục tiêu:** phục hồi truy vấn/scrape/alerting trong 30 phút.
- **Time source:** UTC đồng nhất trên Prometheus, backup host và restore test.
- **Sample cutoff:** timestamp mới nhất phục hồi được của một nhóm metric families đại diện, không phải thời điểm gọi API.
- **RTO measurement:** từ lúc quyết định phục hồi tới khi đạt query/alert/scrape contract, không chỉ thời gian copy file.

### Ví dụ

```text
14:00  Snapshot request started
14:02  Snapshot completed
14:06  Transfer+checksum verified
14:15  Restore drill completes
14:20  Change applied
14:32  Change fails and incident starts

Pre-change snapshot may be at best ~30m behind failure,
so RPO 5m is NOT proven without a more recent verified source.
```

**Điểm cốt lõi:** có backup và có mục tiêu RPO không đồng nghĩa đã đạt mục tiêu RPO. Nếu đề bài yêu cầu 5 phút, người học phải đo gaps thật hoặc nêu cơ chế bổ sung (HA/remote/backup cadence) đã được test.

## 43. Hiểu TSDB trước khi sao chép

```text
/prometheus/
  <ULID-block-A>/
    meta.json
    index
    chunks/
    tombstones
  <ULID-block-B>/
  wal/
  chunks_head/
  snapshots/
    <timestamp-random-name>/
      <blocks...>
```

Trong Prometheus, blocks chứa dữ liệu đã compact, head + WAL chứa recent samples và phục vụ crash recovery. Tài liệu storage khuyến nghị **snapshots làm backup**; copy dữ liệu sống không qua snapshot có thể mất/corrupt vùng chưa compact. Không chép WAL/chunks_head đang được ghi rồi cho rằng backup nhất quán. <https://prometheus.io/docs/prometheus/latest/storage/>.

## 44. Bật Admin API chỉ trên lab cô lập để chụp TSDB

Compose template đã có cờ `--web.enable-admin-api` cho instance lab và cổng HTTP bind `127.0.0.1`. Cờ này **không bật mặc định** ở Prometheus vì Admin API còn có các thao tác xóa data; không sao chép tùy tiện sang production.

```bash
# Chỉ localhost lab đã được phê duyệt.
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=false'
```

Response kiểu:

```json
{
  "status": "success",
  "data": {"name": "20261206T040000Z-abcdef12"}
}
```

`data.name` do Prometheus sinh, không tự đoán. Snapshot nằm trong `<data-dir>/snapshots/<name>`. Nếu endpoint trả 403/404 vì admin disabled hoặc security policy, **không bypass/mở public route**; chọn backup strategy đã được duyệt.

## 45. `skip_head`: lựa chọn RPO không được che giấu

```bash
# So sánh chế độ trong lab; chỉ khi được phép.
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=true'
```

| Giá trị | Phạm vi | Điều phải báo |
| --- | --- | --- |
| `false` | Chụp cả dữ liệu head mà API có thể đưa vào snapshot | Disk/time cost, exact sample cutoff |
| `true` | Bỏ dữ liệu chỉ hiện diện ở head chưa compact | Recent data gap và RPO lớn hơn |

Không lấy `skip_head=true` chỉ vì snapshot chạy nhanh mà vẫn tuyên bố RPO 5 phút. Hãy restore hai bản **vào hai thư mục mới** và query timestamp cuối có thể truy được để chứng minh khác biệt.

## 46. Dung lượng snapshot và giới hạn retention

Trong lab:

```promql
prometheus_tsdb_storage_blocks_bytes
prometheus_tsdb_wal_storage_size_bytes
prometheus_tsdb_head_series
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Ngoài ra kiểm `df`/Docker named volume size/storage backend. Snapshot materialization, WAL, compaction và source block retention có thể tăng peak disk. **Không xóa WAL để nhường chỗ cho snapshot**; nếu dung lượng thiếu, đổi kế hoạch backup, mở rộng storage hợp lệ hoặc dừng change.

### Back-of-envelope sizing

Giả định 10.000 samples/s × 7 ngày × 1.5 byte/sample ≈ 9.1 GB dữ liệu block nén **chưa tính overhead**. Con số 1–2 byte/sample chỉ là một ước lượng trong tài liệu, không phải storage guarantee; series churn, labels/index, histograms, WAL/head và snapshots có thể tăng footprint đáng kể.

## 47. Chuyển snapshot ra volume backup khác

Giả sử `/mnt/backup-lab` là **storage thực sự tách biệt**, đã mount được và đủ quyền, dùng container name trong Compose:

```bash
# Thay SNAP bằng data.name nhận từ API, không ghi đè backup cũ.
SNAP="20261206T040000Z-abcdef12"
DEST="/mnt/backup-lab/prometheus/$SNAP"

test -d /mnt/backup-lab/prometheus
test ! -e "$DEST"
mkdir -p "$DEST"

# Docker cp từ named volume đang mount trong Prometheus lab.
docker cp \
  "prometheus-capstone-lab:/prometheus/snapshots/$SNAP/." \
  "$DEST/"
```

### Điều kiện

- `DEST` thực sự ở volume khác/failure domain khác; không phải một thư mục cùng đĩa.
- Không dùng `docker cp` cho live `/prometheus/wal` thay thế API snapshot.
- Docker copy không phải giao thức backup an toàn có verify: checksum, manifest, offsite encryption và restore test vẫn cần.
- Copy vào **prefix tạm**, verify xong mới publish state `BACKUP_VERIFIED` trong quy trình thật.
- Nếu backup từ Kubernetes không dùng Docker, có thể export qua backup job/CSI controller an toàn tương đương.

**Lệnh ở trên là ví dụ lab**; khi chuyển lớn nên dùng công cụ có resume/atomic publish, access controls và checksum verification theo chính sách.

## 48. Hash nội dung và xây manifest

Trên backup volume:

```bash
cd "/mnt/backup-lab/prometheus/$SNAP"

# Sinh manifest ở đường dẫn ngoài snapshot tree.
find . -type f -print0 | LC_ALL=C sort -z \
  | xargs -0 -r sha256sum \
  > "/mnt/backup-lab/prometheus/$SNAP.sha256"

# Kiểm trên bộ dữ liệu đã chuyển.
sha256sum -c "/mnt/backup-lab/prometheus/$SNAP.sha256"
```

### Manifest JSON mẫu

```json
{
  "schema_version": 1,
  "change_id": "LAB-CHANGE-011",
  "source_cluster": "lab-hcm",
  "source_prometheus_version": "<verified-version>",
  "snapshot_name": "20261206T040000Z-abcdef12",
  "snapshot_skip_head": false,
  "off_volume_uri": "<verified-backup-uri>",
  "backup_verified_utc": "<real-utc-time>",
  "checksum_manifest": "<real-sha256>",
  "restore_test_run_id": "<real-test-run-id>",
  "rpo_target_seconds": 300,
  "rto_target_seconds": 1800,
  "state": "PENDING_RESTORE_TEST"
}
```

**Không chuyển state thành `RESTORE_VERIFIED` trước khi restore/query pass**. Checksum đảm bảo bytes transfer đúng so với hash, không chứng minh snapshot đủ samples hay start/query được. Manifest ở cùng nơi có quyền ghi chung chưa chống được sửa đổi cả hash lẫn data; production DR có thể cần immutable storage/attestation.

## 49. Bảo vệ secrets và dữ liệu trong backup

Prometheus labels đôi khi chứa hostnames/tenant paths hoặc dữ liệu nhạy cảm do instrumentation không đúng. Vì vậy:

1. Mã hóa backup at rest/in transit.
2. Giới hạn quyền đọc, upload, xóa và restore riêng.
3. Không đưa bearer tokens/mật khẩu Grafana/remote-write vào Git hoặc artifact public.
4. Dùng account/service identity cho backup có least privilege.
5. Ghi retention/legal-hold policy, không tự xóa vì chi phí.
6. Đảm bảo snapshot không nằm dưới lifecycle cleanup của Compose/Helm release có thể bị prune.
7. Nếu dựng lab ngoài máy cá nhân, xóa dữ liệu synthetic theo chính sách sau nghiệm thu, không copy production labels.

**Có hash và version control không thay thế bảo mật**. Snapshot nội bộ chỉ giải quyết tính nhất quán, chưa giải quyết quyền và độ bền.

## 50. Phục hồi **vào thư mục TSDB mới** để nghiệm thu

Đừng mở bản backup gốc bằng Prometheus test: process có thể ghi lock, replay WAL hoặc compaction làm thay đổi files. Hãy tạo clone:

```bash
# Chỉ lab và đường dẫn mới được phê duyệt.
BACKUP="/mnt/backup-lab/prometheus/$SNAP"
RESTORE="/mnt/restore-lab/prometheus-$SNAP"

test -d "$BACKUP"
test ! -e "$RESTORE"
mkdir -p "$RESTORE"
cp -a "$BACKUP"/. "$RESTORE"/

# Với promtool tương thích với source TSDB snapshot:
promtool tsdb list "$RESTORE"
```

Snapshot API chứa dữ liệu dưới dạng các block directories; copy **nội dung snapshot vào data root mới**, không copy cả thư mục `snapshots/` vào một cấp sai. Không ghép WAL của một thời điểm khác với các blocks snapshot đã tạo.

### Chuẩn bị isolated runtime

- Prometheus test dùng một data directory riêng, một process duy nhất mở path đó.
- Không dùng cấu hình `remote_write` gửi ra backend production.
- Không có Alertmanager route thật và không scrape production targets.
- Dùng hostname/port/lab namespace riêng, hạn chế egress.
- Retention đủ lớn để không xóa historical blocks ngay sau startup.
- Version phù hợp backup; không giả định binary downgrade đọc được mọi TSDB format.

## 51. Restore smoke test: phải query mốc thời gian trong snapshot

Nếu backup kết thúc lúc 14:00, một query instant `up` vào 15:00 có thể rỗng vì dữ liệu 14:00 đã stale theo lookback. Điều đó **không tự nói backup hỏng**.

```promql
# Chạy ở evaluation timestamp nằm trong snapshot window.
up{job="demo-checkout"}

rate(demo_requests_total{job="demo-checkout"}[5m])

count_over_time(up{job="demo-checkout"}[1h])
```

Với API:

```bash
# Thay EVAL_UNIX_SECONDS bằng mốc thực trong manifest.
curl -fsSG 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="demo-checkout"}' \
  --data-urlencode "time=$EVAL_UNIX_SECONDS"
```

Port 19090 chỉ là ví dụ của **instance restore riêng**; bài không tự tạo một service bind port đó. Cần cấu hình runtime cô lập và network access phù hợp, bảo đảm không có outbound writes. Đánh giá độ đầy đủ của backup bằng *min/max recoverable timestamp*, chứ không chỉ `/-/ready`.

## 52. Kiểm RPO và RTO có số đo thực

Đặt:

\[
\mathrm{RPO}_{\mathrm{actual}} =
T_{\mathrm{failure}} - T_{\mathrm{latest\ recoverable\ sample}}.
\]

\[
\mathrm{RTO}_{\mathrm{actual}} =
T_{\mathrm{service\ verified}} - T_{\mathrm{recovery\ start}}.
\]

Ví dụ nếu failure 14:32 và sample cuối có thể restore là 14:01, RPO thực **31 phút**, dù backup đã hoàn tất lúc 14:06. Nếu restore bắt đầu 14:35 và dashboard/query/alerts thực sự dùng lại được lúc 15:05, RTO **30 phút**.

### Phải ghi rõ

- RPO tính theo từng critical metric family nếu có sự khác biệt; không lấy một metric đẹp nhất.
- RTO gồm start, copy, pod/VM provisioning, WAL replay/TSDB open, restore query validation và cutover.
- Nếu RPO/RTO mục tiêu 5m/30m không đạt, báo **FAIL/WAIVER**, không đổi target sau khi đo để công bố PASS.
- Nếu đáp ứng nhờ HA/remote backend, chỉ tính khi coverage/visibility/restore path đã được **kiểm chứng**, không suy đoán.

## 53. Kubernetes CSI VolumeSnapshot là phương án bổ sung

Với Prometheus chạy trên PVC trong staging Kubernetes, có thể dùng CSI VolumeSnapshot:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: prometheus-pre-change-lab
  namespace: monitoring-lab
spec:
  volumeSnapshotClassName: csi-lab-snapshotclass
  source:
    persistentVolumeClaimName: prometheus-data-lab
```

**Không copy YAML này lên cluster thật** vì class/PVC chỉ là placeholders. CSI driver, snapshot controller/CRDs, `VolumeSnapshotClass` và permissions phải tương thích. `readyToUse=true` không đảm bảo application consistency hoặc query success; cần restore thành PVC mới và thử Prometheus trên đó.

## 54. PVC phục hồi từ VolumeSnapshot: một nguồn dữ liệu, một writer

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prometheus-restore-lab
  namespace: monitoring-lab
spec:
  storageClassName: csi-lab-storageclass
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  dataSource:
    name: prometheus-pre-change-lab
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

Kích thước phải đáp ứng minimum size của source snapshot/provider; **20Gi chỉ là ví dụ**. Không ghi đè PVC của Prometheus đang chạy. Storage-level snapshots có thể crash-consistent thay vì application-consistent; phải startup test, inspect WAL replay, query history và ghi downtime/RPO theo driver thực. Nguồn: <https://kubernetes.io/docs/concepts/storage/volume-snapshots/>.

## 55. Backup DONE không chỉ có file hay checksum

Reviewer đánh dấu D2 pass chỉ khi:

1. Có change ID, source Prometheus version/digest, UTC snapshot time và `skip_head` option.
2. Snapshot được chuyển ra nơi **ngoài failure domain nguồn**.
3. Backup files và manifest checksum kiểm thành công.
4. Có access control/encryption/retention phù hợp.
5. Restore test chạy trên **new data directory/volume, isolated network/config**.
6. Prometheus được restore có blocks/time range và query được samples tương ứng.
7. RPO/RTO **được đo**, không chỉ ghi mục tiêu.
8. Không giả định rollback retention/config tự tái tạo dữ liệu đã xóa.
9. Có rollback plan cho mất PVC, sai path, downgrade và historic data gap.
10. Bằng chứng phục hồi gắn đúng backup ID, commit/image version và người duyệt.

Một backup mới tạo mà chưa qua restore drill phải ghi **PENDING_VERIFICATION**, không tính là phương án quay lui được chứng minh.

## 56. Hồ sơ chẩn đoán không phải một bộ ảnh dashboard

**Diagnostic dossier** là hồ sơ tái hiện cách một nhóm đi từ triệu chứng tới kết luận bằng bằng chứng. Nó không phải một trang “incident fixed” hoặc dump toàn bộ logs.

### Các trường tối thiểu

| Trường | Câu hỏi |
| --- | --- |
| `incident_id` | Sự cố nào, liên hệ change/PR nào? |
| `start/end UTC` | Từ lúc nào, tác động kéo dài bao lâu? |
| `scope` | Cluster, job, service, replicas, dashboard, tenants nào? |
| `symptoms` | Người dùng/on-call thấy gì, đo bằng metric nào? |
| `baseline` | Trạng thái khỏe trước lỗi ra sao? |
| `hypotheses` | Những nguyên nhân khả dĩ và cách bác bỏ? |
| `evidence` | Query, HTTP API, config hash, logs, timestamps, affected labels |
| `root cause` | Cơ chế gây lỗi, không chỉ triệu chứng |
| `mitigation` | Đã làm gì, ai phê duyệt, rollback ảnh hưởng gì? |
| `verification` | Sau sửa dữ liệu/query/alerts được phục hồi như thế nào? |
| `prevention` | Test, alert, quy trình/owner follow-up |

**Yêu cầu quan trọng:** mọi kết luận phải được liên kết với một quan sát có nguồn/UTC và giới hạn tin cậy; khi chưa xác định được nguyên nhân, ghi **UNCONFIRMED** thay vì tự bịa.

## 57. Template hồ sơ chẩn đoán dùng trong đồ án

```markdown
# Diagnostic Dossier — INC-LAB-011

## Summary
- Severity:
- Start UTC / End UTC:
- Service / Cluster / Job / Tenant:
- User impact:
- Monitoring impact:

## Baseline and change context
- Known-good timeframe:
- Git commit / image digest / deploy ID:
- Expected targets and metric families:
- Prometheus/Alertmanager/Grafana versions:

## Symptoms and timeline
| UTC | Observation | Source/Query | Confidence |
| --- | --- | --- | --- |

## Hypothesis table
| Candidate cause | Predicted signals | Test | Outcome |
| --- | --- | --- | --- |

## Root cause and contributing factors
- Trigger:
- Mechanism:
- Why existing controls did not stop it:

## Mitigation and recovery
- Action / Owner / Approval:
- Before and after metrics:
- Remaining data gaps / RPO:

## Verification
- Dashboard state:
- API query:
- Alert route / webhook ACK:
- Backup or restore impact:

## Follow-ups
- Prevention item / Owner / Deadline:
- Regression test / Link:
- Review approval:
```

Đây là **template để người học sao chép vào repository lab**; không điền bằng các phỏng đoán hoặc timestamps lấy từ ví dụ trong bài.

## 58. Evidence catalog: lấy dữ liệu từ đúng lớp

| Lớp | Source có thể dùng | Giới hạn |
| --- | --- | --- |
| App | Exporter metrics, app logs, traces nếu có | Logs thiếu/đồng hồ sai |
| Discovery | `/service-discovery`/`/api/v1/targets` | Bị ảnh hưởng bởi chính SD/config lỗi |
| PromQL | `/api/v1/query`, `query_range` | Selector/time range/step có thể làm rỗng |
| Rules | `/api/v1/rules`, rule group self-metrics | Không bảo đảm Alertmanager delivered |
| TSDB | Head series, append rate, WAL/blocks, TSDB status | Không tự cho biết business symptoms |
| Alertmanager | UI, config route, notifications metrics | Attempt != receiver ack |
| Grafana | Query Inspector, dashboard JSON/UID | Screenshot có thể dùng dữ liệu cache/cũ |
| Backup | API snapshot result, offsite manifest, hashes, restore query | File exists/hash pass != restore pass |
| GitOps | Commit SHA, rendered manifests, image digest, change ID | Code checked != runtime observed |
| Watchdog | Independent probes/notifications | Có thể chung failure domain nếu thiết kế kém |

### Quy tắc

Khi Grafana hiển thị No Data, kiểm **Prometheus API trực tiếp** trước khi kết luận exporter lỗi. Khi Prometheus báo sent Remote Write, kiểm **remote backend query** trước khi kết luận dữ liệu đã đến nơi. Khi snapshot trả 200, kiểm **restore query** trước khi kết luận backup tốt.

## 59. Thu thập API evidence an toàn và có timestamp

Trong lab:

```bash
# Trả thông tin runtime có thể chứa topology;
# lưu output đã sanitize ở kho evidence được kiểm soát.
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo

curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="demo-checkout"}'

curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=job:demo_errors:ratio5m'

curl -fsS http://127.0.0.1:9090/api/v1/targets
curl -fsS http://127.0.0.1:9090/api/v1/rules
```

Response HTTP 200 với `data.result: []` không nghĩa query tìm được metrics. Dossier cần ghi **selector, evaluation time, result type, số series, sample timestamps, warnings/errors**, không chỉ HTTP status.

### Time ranges

Khi so before/after, cố định UTC timestamps và query `step` phù hợp scrape interval. Không lấy một chart auto-downsampled của Grafana làm bằng chứng duy nhất nếu cần xác định data gap ở độ phân giải 15s.

## 60. Ma trận giả thuyết cho một dashboard No Data

Giả định panel checkout No Data nhưng `/-/ready` của Prometheus trả 200:

| Giả thuyết | Dự đoán | Phép thử | Cách bác bỏ |
| --- | --- | --- | --- |
| Exporter chết | `up=0`, HTTP scrape error | `/targets` và `up` | `up=1` và family còn |
| Target mất SD | Không có series `up` | Expected inventory `unless` | Target còn discovered |
| Metric bị đổi tên | `up=1`, family cũ trống | `{__name__=~"demo_.*"}` scoped có kiểm soát | Family cũ còn hiện diện |
| Rule không evaluate | Source present, recording missing | `/rules`, group failures/duration | Recording output fresh |
| Grafana lọc sai | Direct PromQL có data | Query Inspector/datasource UID | Grafana query trùng direct query |
| TSDB time/retention | History missing theo range | Query fixed UTC windows, blocks | Restored data đủ cửa sổ |
| Remote tenant sai | Local data, remote rỗng | Write/read tenant identities | Cùng tenant, receiver query OK |

**Đừng chạy wildcard `{__name__=~".*"}` trên toàn bộ production TSDB** để tìm metric khi cardinality rất cao. Dùng prefix cụ thể, `/api/v1/label/__name__/values` với phạm vi/limits phù hợp hoặc TSDB status read-only theo quyền.

## 61. Phân biệt correlation, contributing factor và root cause

Ví dụ sau một deploy, error ratio tăng và exporter restart:

- **Triệu chứng:** high error ratio, p95 tăng.
- **Correlation:** cùng thời điểm một config change được áp dụng.
- **Giả thuyết:** rollout khiến exporter loop trả lỗi.
- **Bằng chứng:** `FAIL_EVERY` đổi từ 50 sang 5, rate error tăng, rollback trả về baseline, không có target scrape failures.
- **Root cause trong lab:** thay synthetic error configuration; không phải Prometheus TSDB hỏng.
- **Contributing factor:** alert threshold/notification route/test receiver thiếu hoặc không được test.

Không gọi “CPU cao” là root cause nếu CPU cao là hậu quả của retry storm. Cần nêu **cơ chế nhân quả** và điều kiện đã kiểm để bác bỏ những lý do cạnh tranh.

## 62. Tự giám sát Prometheus phải có đường ngoài khi main chết

```text
Bad:
  Main Prometheus -> self scrape -> its own alert rule
  Process crashes -> no evaluator, no alert

Better:
  Independent monitor/watchdog -> main probe
  Independent notification route -> test receiver/on-call
```

Nếu dựng cả main và watchdog trên cùng một máy cho lab, hãy ghi **failure domain chung** trong dossier và không đánh dấu production-grade independent alerting PASS. Trong production, watchdog có thể là Prometheus khác, external probe/uptime service hoặc platform monitoring của nhà cung cấp.

## 63. Dữ liệu mất vì retention khác với một truy vấn Grafana bị sai

Một historical panel No Data có hai nhánh:

1. **Data thật đã bị xóa:** blocks ngoài retention, `query_range` trực tiếp tại mốc cũ cũng không có; backup restore có thể cứu history nếu verified.
2. **Data vẫn còn nhưng read path sai:** direct Prometheus query trong window đúng có samples; Grafana datasource/tenant/labels/timezone/step sai.

### Cách ghi dossier

```text
Evidence A: old sample at 10:00Z returned by direct API? yes/no
Evidence B: block ULID time range includes 10:00Z? yes/no
Evidence C: restore instance returns same historical series? yes/no
Evidence D: Grafana datasource/selector/time range matches? yes/no

Conclusion: DATA_LOSS / QUERY_PATH / INCONCLUSIVE
```

Không khởi động thao tác restore lên live TSDB khi nguyên nhân chỉ là selector Grafana sai.

## 64. Diagnostic dossier cho TSDB cardinality tăng

Các phép đo:

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

rate(prometheus_tsdb_head_series_removed_total[5m])

process_resident_memory_bytes{job="prometheus"}
```

### Kết luận có thể kiểm chứng

Nếu deploy thêm `request_id` label, active series và series created/s tăng đột ngột trong khi requests/s gần như không đổi, đây là **label cardinality explosion**. Nếu samples/s tăng đều nhưng active series không tăng nhiều, có thể do scrape interval giảm hoặc traffic tăng.

Hồ sơ phải chứa: before/after deploy hash, metric name/label contract, measured series delta, impact RSS/CPU/query, remediation (drop/allowlist at instrumentation source) và regression test.

## 65. Một hồ sơ sự cố phải kết thúc bằng các phép kiểm sau sửa

```text
Pre-fix:
  demo error ratio    = 20%
  target up           = 1
  rule firing         = 1
  webhook ACK         = yes

Action:
  restore FAIL_EVERY from 5 to 50 in lab

Post-fix:
  error ratio settles near 2% after rate window
  target up           = 1
  alert resolves      = yes
  p95 returns to normal
  no TSDB backup/data gap
```

**Các con số là mục tiêu minh họa**, không phải bằng chứng đã chạy. Nếu alert chưa resolve vì `for`, query range window hoặc notification delay, ghi rõ cơ chế thay vì đánh dấu sai.

### Định nghĩa D3 DONE

Dossier có thể được reviewer tái hiện theo đúng commit/UTC range, phân biệt hypothesis và observed evidence, không lộ secrets, có quyết định khôi phục/rollback rõ, có follow-up owner và mô tả phần chưa giải quyết.

## 66. Runbook A — Target down hay biến mất khỏi discovery?

**Triệu chứng:** Dashboard checkout No Data hoặc `up=0`.

1. Ghi `job,instance,service` và UTC time của lỗi.
2. Query `up{job="demo-checkout"}` trực tiếp trên Prometheus main.
3. Nếu `up=0`, xem `/targets` để biết last scrape error, port/TLS/connectivity.
4. Nếu `up` series biến mất, so `monitoring_expected_target unless on(job,instance) up`.
5. Kiểm config/ServiceMonitor/SD selectors, static targets và relabel history.
6. Kiểm exporter logs, process readiness và network path; không chỉ Grafana.
7. Nếu exporter vẫn 200 nhưng metric family mất, kiểm instrumentation rename/metric relabel.
8. Không giải quyết bằng `or vector(0)` vì nó che mất dữ liệu.
9. Sau sửa, kiểm `up=1`, expected metric families present, sample timestamp mới.
10. Lưu before/after queries, config revision, error logs và hypothesis outcome.

### Kết luận cần ghi

**DOWN:** target còn discovered nhưng scrape fail. **MISSING:** expected target không còn series. **NO DATA:** chưa chắc là một trong hai; có thể Grafana query/rules/metric family.

## 67. Runbook B — Synthetic error ratio tăng, xác định thay đổi gây ra

**Triệu chứng:** Error ratio tăng >5%, webhook nhận alert.

1. Ghi request rate/error ratio trước và sau, cùng time range.
2. Kiểm `up` để loại scrape failure.
3. Kiểm `demo_requests_total{code="500"}` và counter rate.
4. So p95 histogram và số samples/traffic.
5. Đối chiếu deploy/`FAIL_EVERY` change annotation với UTC.
6. Không kết luận root cause chỉ từ việc hai sự kiện xảy ra cùng lúc.
7. Trong lab, revert `FAIL_EVERY` về baseline có phê duyệt.
8. Quan sát 5m rate window: error ratio giảm **dần**, không tức thì về 2%.
9. Kiểm alert resolves và webhook nhận resolved event.
10. Dossier ghi causal mechanism, impact, evidence và regression test.

**Đáp án tình huống này:** Synthetic error injection là root cause khi config và trước/sau metrics cùng khớp; Prometheus TSDB không hỏng.

## 68. Runbook C — `up=1` nhưng event timestamp stale

**Triệu chứng:** App exporter vẫn scrape được, nhưng business event không tiến.

```promql
time() - timestamp(demo_last_event_timestamp_seconds)
time() - demo_last_event_timestamp_seconds
```

1. Nếu sample age nhỏ nhưng event age lớn, source exposition còn sống nhưng process logic có thể kẹt.
2. Xem process/worker logs và input business workload.
3. Xác minh exporter có cache giá trị cũ mà vẫn trả HTTP 200 không.
4. Nếu cả hai queries rỗng, quay về target/series presence diagnostics.
5. Kiểm source clock/NTP nếu event timestamp ở tương lai hoặc âm.
6. Không đổi dashboard lookback để làm event age “xanh”.
7. Sau xử lý, event value cập nhật và age giảm.
8. Lưu hai ages, input workload và nguyên nhân ứng dụng trong dossier.

**Bài học:** Sample freshness và business event freshness đo hai thuộc tính độc lập; cần cả hai trong dashboard.

## 69. Runbook D — Grafana No Data nhưng Prometheus API có series

**Triệu chứng:** Grafana panel rỗng, query trực tiếp trên Prometheus trả samples.

1. Kiểm Grafana datasource UID `prometheus-lab` và URL internal `http://prometheus:9090`.
2. Mở Query Inspector, ghi expression/HTTP status/step/time range.
3. So query của panel với query trực tiếp **cùng UTC timestamp**.
4. Kiểm variables job/instance/service và regex multi-value.
5. Kiểm panel đang dùng local datasource nhưng selector `cluster` chỉ có ở external labels không.
6. Kiểm Grafana API permissions, datasource auth/TLS/tenant.
7. Kiểm cache/refresh/Min step và range quá ngắn cho rate.
8. Nếu 401/403/502/504, phân tích gateway/network, không sửa PromQL trước.
9. Kiểm sau sửa panel sample matches direct API, No Data mapping còn đúng.
10. Ghi screenshot, dashboard JSON hash, Query Inspector và before/after.

**Không cần restore TSDB nếu dữ liệu hiện diện đúng ở Prometheus API.** Sửa read path, không phá data source.

## 70. Runbook E — Recording rule missing hoặc rule evaluation chậm

**Triệu chứng:** `job:demo_requests:rate5m` không có samples hoặc Grafana recording panels stale.

1. Kiểm raw `demo_requests_total` có data và đủ số điểm trong 5m.
2. Kiểm `/api/v1/rules`: rule group loaded, health, last evaluation.
3. Kiểm `prometheus_config_last_reload_successful` sau deploy.
4. Kiểm `prometheus_rule_evaluation_failures_total`, missed iterations và last duration.
5. Kiểm PromQL expression parse, labels/aggregation và counter reset behavior.
6. So evaluation interval với last evaluation duration, CPU/TSDB query pressure.
7. Nếu recording metric missing do empty vector, không gọi rule engine healthy là toàn bộ data healthy.
8. Không chỉ tăng `evaluation_interval` để che query đắt; xác định expensive joins/series.
9. Chạy lại `promtool check rules`/`test rules` ở đúng version trong CI.
10. Sau sửa, output series present/fresh và dashboard/alerts hoạt động đúng.

**Ghi lại:** expression trước/sau, group identity, evaluation metrics, CI run SHA và data gap do rule missing.

## 71. Runbook F — Alert firing nhưng webhook không nhận

**Triệu chứng:** `ALERTS{alertstate="firing"}` có series, `docker compose logs lab-webhook` không có receipt.

1. Kiểm firing labels `severity,team,job,service` thực tế.
2. Kiểm Prometheus `alerting.alertmanagers` và connectivity tới `alertmanager:9093`.
3. Kiểm Alertmanager UI đã nhận alert identity chưa.
4. Kiểm route tree, receiver name, silence/inhibition và thời gian group_wait.
5. Kiểm webhook URL `http://lab-webhook:8000/alerts`, DNS/network container.
6. Kiểm Alertmanager notification failed counters/logs theo version.
7. Kiểm test sink process, HTTP status, handler path và body limit.
8. Không kết luận “alert delivered” từ Prometheus firing state.
9. Sau sửa, tạo synthetic alert mới hoặc canary được phép, xác minh webhook 2xx/receipt.
10. Ghi alert ID, route, receiver ack time, failures và corrective action.

**Nếu main Prometheus chết hoàn toàn**, rule không còn evaluator; phải có watchdog ngoài main. Nếu Alertmanager và webhook chung failure domain, cần ghi giới hạn của phép thử.

## 72. Runbook G — TSDB series/RSS tăng, disk gần đầy

**Triệu chứng:** `prometheus_tsdb_head_series` và process RSS tăng mạnh, backup snapshot sắp làm đầy volume.

1. Ghi before/after series, created/removed rate, samples appended/s.
2. Kiểm deploy gần đây có thêm label động `request_id`, URL path, tenant ID không.
3. Xem TSDB status/cardinality read-only theo quyền trên version phù hợp.
4. Phân biệt sample rate tăng với **active series count** tăng.
5. Kiểm WAL/head/blocks/snapshot directories và filesystem free thực.
6. Kiểm compaction errors, CPU throttling, OOMKills và query p95.
7. Nếu cần khẩn cấp, bảo vệ backup trước data-destructive operations.
8. Sửa metric label contract/SDK views/metric relabel theo change review.
9. Không xóa WAL hoặc old blocks thủ công để ép phục hồi.
10. Sau sửa, kiểm series churn/RSS/compaction/disk trend, data freshness và gaps.

**Không** chỉ tăng dashboard refresh interval để che vấn đề cardinality; đó là tải TSDB/ingestion khác với query refresh cost.

## 73. Runbook H — TSDB snapshot API thành công nhưng backup chưa đạt

**Triệu chứng:** `POST /admin/tsdb/snapshot` trả success nhưng bản backup chưa được reviewer chấp nhận.

1. Ghi `snapshot data.name` thực từ response.
2. Kiểm `skip_head`/RPO target và source version.
3. Kiểm snapshot file tree không rỗng, free disk còn đủ.
4. Chuyển snapshot ra kho **ngoài volume** của Prometheus.
5. Kiểm hashes, file count/size, access rights/encryption.
6. Ghi manifest với checksum, creation UTC và backup URI.
7. Tạo clone từ backup vào new data directory/volume.
8. Mở Prometheus **isolated restore test**, query blocks và historical samples.
9. Tính latest recoverable sample và RPO thực, đo RTO.
10. Chỉ lúc này mới đánh dấu `BACKUP_VERIFIED`; nếu chưa pass, báo `PENDING/FAILED`.

**Bản snapshot nằm cùng PVC không bảo vệ khỏi mất PVC.** Không dùng `curl 200` hay SHA-256 PASS riêng lẻ làm bằng chứng đủ.

## 74. Runbook I — Rollback storage nhưng lịch sử không còn

**Triệu chứng:** sau giảm retention hoặc đổi PVC/TSDB path, Prometheus Ready nhưng historical queries missing.

1. Giữ current PVC nguyên trạng, tránh mất samples mới.
2. Xác minh TSDB path/volume mount/permissions và oldest block timestamps.
3. Kiểm retention time/size và xem blocks đã bị xóa chưa.
4. Nếu chỉ mount sai, quay lại **old volume được giữ bảo vệ**, bảo đảm một writer.
5. Nếu blocks bị xóa, revert YAML không làm sống lại lịch sử.
6. Restore pre-change verified snapshot vào **historical instance cô lập**.
7. Không trộn blocks/WAL hai thời điểm vào live TSDB một cách tùy tiện.
8. Thiết kế read path kết hợp nếu hạ tầng cho phép, kiểm dedup/overlap.
9. Đo RPO và khả năng mất samples trong lúc failback, không hứa zero loss.
10. Ghi data gap, change decision và policy fix trong hồ sơ chẩn đoán.

**Rollback cấu hình, failback old PVC và restore snapshot là ba hành động khác nhau**, mỗi cái có RPO và hậu quả riêng.

## 75. Runbook J — Remote Write queue lag hoặc remote query không thấy metric

**Chỉ áp dụng khi capstone đã cấu hình receiver optional.**

1. Chứng minh sample có ở local Prometheus, đúng family/labels/time.
2. Kiểm mỗi remote destination/replica, không aggregate mọi queue.
3. Xem `prometheus_remote_storage_samples_pending` và highest-sent timestamp age.
4. So samples in/s, sent/s, retried/failed/dropped theo version.
5. Kiểm `write_relabel_configs`/`external_labels` có lọc/đổi identity.
6. Nếu DNS/TLS/auth timeout, kiểm sender egress/proxy/tenant.
7. Nếu 429/5xx, kiểm receiver quotas/ingesters và request path, không tăng shards vô hạn.
8. Nếu HTTP 2xx nhưng remote query trống, so tenant, indexing/cache/query labels.
9. Dùng remote canary có timestamp để đo query visibility, không chỉ HTTP ack.
10. Ghi risk WAL truncation/sample_age_limit/partial writes và data gaps.

### Khi nào backlog giảm?

Gọi `λ` là input samples/s, `μ` là send accepted/s. Chỉ khi `μ > λ` bền vững, backlog mới có thể drain; thời gian xấp xỉ `B/(μ−λ)` với `B` là tổng lượng còn cần gửi, **không mặc định bằng một `samples_pending` gauge**. Nếu receiver bền vững thiếu capacity, tăng queue shards không chữa được gốc.

## 76. Lab A — Khởi động stack, xác nhận dữ liệu nền và commit baseline

**Mục tiêu:** mọi thành phần lab healthy, exporter phát đúng metrics, rules có input, Grafana đọc được Prometheus.

### Chuẩn bị

1. Pin Docker images và `prometheus-client==0.26.0` (hoặc compatible pinned version đã duyệt).
2. Tạo file Grafana admin password qua secret mechanism trong lab, gitignore.
3. Chạy `docker compose config` để validate interpolation/mount paths.
4. Dùng promtool/amtool **cùng version** với runtime để kiểm rules/config.
5. Chạy `docker compose up -d`; không public ports ra Internet.

### Lệnh quan sát

```bash
docker compose ps

curl -fsS http://127.0.0.1:9090/-/ready
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="demo-checkout"}'
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=demo_requests_total{code="200"}'
```

### Nghiệm thu

| Chỉ tiêu | Kỳ vọng |
| --- | --- |
| Prometheus Ready | 200/Ready |
| Target main & checkout | `up=1` |
| Synthetic counters | Giá trị tăng sau vài chu kỳ |
| Histogram | `_bucket`, `_sum`, `_count` hiện diện |
| Recording rules | Ra rate/ratio sau warm-up |
| Alertmanager/UI | Config valid, webhook test reachable |
| Grafana | Datasource UID đúng, panel queries có samples |

**Không yêu cầu p95/error rate ngay giây đầu**. `rate[5m]` cần ít nhất hai samples và evaluation đủ thời gian. Nếu target `up=0`, xem Docker network/internal service name trước khi sửa dashboard.

### Evidence nộp

Baseline JSON hoặc sanitized screenshots có UTC, image digests, Git SHA, metric query output với series labels và target inventory count.

## 77. Lab B — Dựng dashboard sáu hàng và đo giá trị hiển thị

**Mục tiêu:** hoàn thành D1 từ dashboard JSON ba panels thành **sáu hàng** catalog (mục 23–24), không che No Data.

### Các bước

1. Import/provision JSON classic phù hợp Grafana version đã pin.
2. Kiểm datasource UID `prometheus-lab` và refresh 30s.
3. Tạo Stat main availability, checkout availability, expected target missing.
4. Tạo Time series throughput/error ratio/p95/event age.
5. Tạo table targets scrape/duration/samples scraped.
6. Tạo TSDB head/RSS/append/disk/compaction row.
7. Tạo rules/alerts/Alertmanager row.
8. Thêm backup verification/remote (optional) row, đánh dấu N/A rõ nếu chưa có nguồn.
9. Đặt units: req/s, %, seconds, bytes, series count.
10. Thêm links tới runbooks, Query Inspector và annotations deploy/incident.
11. Kiểm dropdown variable All/multi-value, tránh fanout.
12. Export JSON mới về source control.

### Chứng minh hành vi đúng

| Fault test | Error panel | Scrape panel | Overall |
| --- | --- | --- | --- |
| Baseline | Gần 2% | Up | Healthy |
| High errors | >5% | Up | Degraded |
| Exporter stop | No Data sau staleness | Down | Unavailable |
| Job removed | No Data | Missing inventory | Unavailable |
| Prometheus main down | Datasource error | External watchdog down | Monitoring outage |

### Nghiệm thu

Dashboard không báo Healthy khi mất toàn bộ nguồn dữ liệu; Grafana provisioning source là bản được review; query p95/API không gây tải không cần thiết; mỗi panel có query và owner.

## 78. Lab C — Drill target down và target missing

**Chỉ trong lab Compose/namespace được cấp quyền.** Đảm bảo watchdog/evidence vẫn tồn tại khi demo exporter bị dừng.

### Nhánh A: Down

1. Ghi UTC time `T0` và query `up{job="demo-checkout"}==1`.
2. Thực hiện trên **lab stack**: `docker compose stop demo-checkout`.
3. Kiểm target vẫn được Prometheus discovery như một static target.
4. Sau scrape kế, `up=0` và `DemoCheckoutTargetDown` pending/firing theo `for`.
5. Query `monitoring_expected_target unless on(job,instance) up` phải rỗng.
6. Khởi động lại exporter lab, kiểm `up=1` và alert resolved.

### Nhánh B: Missing

1. Trong một **lab Git commit riêng**, remove job `demo-checkout` khỏi Prometheus config mà không xóa inventory expected rule.
2. Validate config và restart **chỉ Prometheus lab** theo procedure, giữ Docker volume.
3. Sau staleness/lookup, `up{job="demo-checkout"}` không còn series.
4. Expected inventory `unless` trả target bị thiếu; `DemoCheckoutTargetMissing` firing sau `for`.
5. Revert lab config, kiểm actual target hiện lại.

**Không thực hiện fault injection này trên production**. Trước khi dừng Prometheus lab, ghi những alerts tự đánh giá có thể không hoạt động lúc restart.

### Đáp án

`up=0` là target có trong scrape pool nhưng fail. `up` mất hẳn là target missing hoặc query selector không match; chỉ expected inventory đủ tin cậy mới kết luận missing. Cả hai khác metric family biến mất khi `up=1`.

## 79. Lab D — Drill error ratio, histogram p95 và alert delivery

**Mục tiêu:** chứng minh D1 và một phần D3 qua correlation + evidence.

### Baseline

Exporter mô phỏng 1 lỗi/50 ops, tỷ lệ dài hạn ~2%; ghi ratio/throughput/p95 và labels.

### Fault

1. Chỉnh `FAIL_EVERY` thành 5 **trong lab** theo source-of-truth.
2. Restart/recreate riêng demo exporter qua Compose lab.
3. Quan sát `demo_requests_total` Counter reset có hợp lệ không.
4. `rate[5m]` và recording ratio sẽ thay đổi dần do cửa sổ 5m.
5. Kiểm error ratio >5% với throughput >0.1 ops/s.
6. Sau `for: 2m` tính từ condition liên tục đúng, alert firing.
7. Kiểm Alertmanager route và test webhook receipt.
8. Revert `FAIL_EVERY=50`, chờ ratio giảm và alert resolve.
9. Ghi UTC timestamps/counters/ratio/p95/notifications trước–trong–sau.

### Những điểm bắt buộc giải thích

- Counter reset khi restart được `rate` xử lý, không đồng nghĩa request volume âm.
- Error ratio không đổi tức thì khi cập nhật env vì 5m rolling window.
- p95 từ histogram có nội suy trong bucket, không phải exact quantile của mọi sample.
- Alert firing và webhook receipt là hai checks khác nhau.

### Kết quả

Người học nộp một **diagnostic dossier hoàn chỉnh** với 2–3 giả thuyết, phép thử bác bỏ và root cause có bằng chứng, không chỉ ảnh alert đỏ.

## 80. Lab E — Metric family biến mất dù `up=1`

**Mục tiêu:** phân biệt instrumentation/data-contract failure với scrape availability.

### Kịch bản

Exporter lab vẫn trả `/metrics` HTTP 200 nhưng code instrumentation đổi:

```text
Before: demo_requests_total
After:  demo_ops_total
```

### Thử nghiệm

1. Baseline: `up=1`, `demo_requests_total` có series, recording ratio có samples.
2. Tạo một commit code **lab** rename metric rồi restart exporter.
3. Chờ Prometheus staleness handling.
4. Query `up`, metric cũ, metric mới và `job:demo_requests:rate5m`.
5. Kiểm `/rules`/rule group health và output freshness riêng.
6. Quan sát Grafana panel ratio chuyển sang No Data, **không 0%**.
7. Thiết kế alert/contract check:

```promql
absent(demo_requests_total{job="demo-checkout"})
```

8. Revert code lab; kiểm metric family và recording output hồi phục.
9. Ghi labelset và sample timestamp, không chỉ boolean presence.

### Đáp án

`up=1` có thể cùng tồn tại với **missing SLI metric family**; đây là lỗi instrumentation/metric contract hoặc filter. `absent(...)` phát hiện khi cả selector rỗng, không đủ để phát hiện từng instance thiếu khi một instance khác còn series.

## 81. Lab F — Snapshot, off-volume checksum và manifest

**Mục tiêu:** D2 đạt giai đoạn backup verified về bytes nhưng **chưa** được gọi restore verified.

### Quy trình

1. Preflight Admin API chỉ bật trong sandbox, port 9090 bind loopback.
2. Ghi source Prometheus version/digest, data path, retention, baseline time range.
3. Ghi free disk/PVC headroom trước snapshot.
4. POST `/api/v1/admin/tsdb/snapshot?skip_head=false`.
5. Parse `data.name`, xác định snapshot directory thực.
6. Chuyển snapshot sang `/mnt/backup-lab` nằm trên media khác.
7. Tính SHA-256 cho tất cả regular files và verify sau copy.
8. Kiểm backup URI/permissions/encryption/retention policy.
9. Tạo `backup-manifest.json` với state `PENDING_RESTORE_TEST`.
10. Không xóa snapshot nội bộ cho đến khi external copy được verify theo policy.

### Test âm

Sao chép **bản thử riêng**, đổi một byte trong đó và xác minh `sha256sum -c` báo mismatch. Không sửa backup immutable gốc.

### Nghiệm thu

Manifest có source version, snapshot name, `skip_head`, created UTC, off-volume URI, hashes và người chịu trách nhiệm. **Không đánh dấu restore PASS** chỉ vì snapshot response và hash đã pass.

## 82. Lab G — Restore drill và đo RPO/RTO

**Chỉ trên staging/lab** với data directory/volume khác original.

### Trình tự

1. Tạo new restore directory, kiểm không tồn tại từ trước và không dùng live path.
2. Copy snapshot verified từ backup (không dùng trực tiếp backup source).
3. Kiểm `promtool tsdb list` trên clone bằng binary compatible.
4. Khởi động một Prometheus restore instance **không có remote write, alerts outbound hoặc production scrapes**.
5. Query fixed UTC windows trước snapshot: 10m, 1h, 24h hoặc những windows thực sự có data.
6. Kiểm metric names, labelsets, sample timestamps, sample counts.
7. Đo mốc latest recoverable sample của critical series.
8. Tính RPO giữa giả lập failure time và last recoverable timestamp.
9. Đo RTO đến lúc API/query và các chức năng yêu cầu được xác minh.
10. Ghi restore-test report và đổi manifest state sang `RESTORE_VERIFIED` **nếu và chỉ nếu** các gates đạt.

### Bài toán

```text
Failure simulated: 14:32 UTC
Newest recoverable sample: 14:01 UTC
Restore started: 14:35 UTC
Restore query verified: 15:04 UTC
```

**Đáp án:** RPO 31 phút; RTO theo định nghĩa từ bắt đầu recovery đến verification là 29 phút. Mục tiêu RPO 5 phút **FAIL**, còn mục tiêu RTO 30 phút có thể PASS nếu các checks bắt buộc đều hoàn tất. Không sửa các mốc để hợp thức hóa kết quả.

### Nếu RPO fail

Đề xuất thiết kế backup cadence/HA/remote backend bổ sung, rồi diễn tập lại. Không tuyên bố bản sao này không có data loss chỉ vì Prometheus process Ready.

## 83. Lab H — Đóng hồ sơ chẩn đoán, rollback và trình bày kết quả

**Mục tiêu:** kết nối cả D1, D2, D3 trong một change story.

### Kịch bản cuối kỳ

```text
12:00 Baseline checkout + Prometheus healthy
12:10 Approved lab change: synthetic failure rate rises
12:14 Dashboard detects error ratio and alert fires
12:15 Test webhook receives notification
12:18 Operator rolls back demo exporter change
12:23 Error ratio returns to accepted baseline
12:25 Backup snapshot is created and transferred
12:31 Off-volume hashes verified
12:45 Isolated restore drill passes (or records RPO gap)
12:50 Diagnostic dossier reviewed
```

**Mốc này chỉ là tình huống giả định**. Trong báo cáo thực, ghi timestamps có thật.

### Bài nộp

1. Một link/JSON dashboard hoàn chỉnh có owner và version.
2. Danh mục PromQL panels, units, No Data policy và expected metrics.
3. Rules YAML + `promtool`/`amtool` validation logs và test fixtures.
4. Alertmanager test webhook ACK logs (sanitized).
5. Backup manifest, SHA-256, backup storage identity và restore report.
6. RPO/RTO thật hoặc báo không đạt.
7. Incident dossier với hypotheses, before/after, root cause, timeline UTC.
8. Rollback plan và outcome, kể cả data gaps nếu có.
9. Risk assessment / remaining limitations (single-host lab, security).
10. Reviewer sign-off trên đúng commit/artifact.

### Câu hỏi phản biện trong buổi bảo vệ

- Nếu Prometheus main chết, alert nào còn hoạt động?
- Nếu Grafana rỗng nhưng PromQL API có sample, đâu là lỗi?
- Nếu snapshot cùng PVC bị xóa, có bản restore nào ở ngoài failure domain?
- Nếu RPO fail nhưng RTO pass, có được công bố recovery thành công hoàn toàn không?
- Nếu pending Remote Write về 0, có chứng minh không drop data không?

**Đáp án chung:** Cần dùng nguồn kiểm độc lập, evidence theo tầng và báo rõ phần chưa đáp ứng. “Green dashboard” hoặc “Pod Running” không đủ để đóng sự cố.

## 84. Bài tập tự đánh giá (30 câu có đáp án)

### Bài 1 — Ba deliverables của capstone là gì?

**Đáp án:** Dashboard Grafana đúng data/No Data; backup TSDB có transfer/checksum/restore drill/RPO-RTO; diagnostic dossier có timeline, hypotheses, evidence, root cause và verification.

### Bài 2 — `up{job="demo-checkout"}=1` chứng minh app SLI tốt?

**Đáp án:** Không. Exporter có thể trả metrics HTTP 200 trong khi request error ratio cao hoặc business event timestamp stale; cần SLI/freshness riêng.

### Bài 3 — Target `up=0` khác target không còn series `up`?

**Đáp án:** `up=0` nghĩa scrape target đang present nhưng thất bại; missing `up` có thể do discovery/selector/staleness, cần expected inventory để kết luận absent.

### Bài 4 — `absent(up{job="demo-checkout"})` phát hiện từng target thiếu?

**Đáp án:** Không. Chỉ khi toàn bộ selector rỗng. Đối với một target trong nhiều targets cần independent expected identity và `unless on(...)`.

### Bài 5 — Tại sao expected inventory sinh từ cùng SD đang lỗi không đủ?

**Đáp án:** Cả expected và actual có thể mất cùng lúc; missing alert im lặng. Expected inventory nên từ source of truth độc lập, có freshness monitor và owner.

### Bài 6 — Grafana error ratio “0%” và No Data có giống nhau?

**Đáp án:** Không. 0% là giá trị có quan sát hợp lệ, No Data là thiếu vector hoặc query error. `or vector(0)` có thể tạo false-green.

### Bài 7 — `time()-timestamp(metric)` và `time()-metric_value` khác gì?

**Đáp án:** Công thức đầu đo tuổi sample scrape; công thức sau chỉ hợp lệ khi giá trị gauge là Unix event timestamp và đo tuổi sự kiện business.

### Bài 8 — Vì sao recording rule p95 cần `sum by(le,...)`?

**Đáp án:** Classic histogram buckets cần giữ `le` để `histogram_quantile` hiểu cumulative buckets. Tính `rate` trước aggregation để xử lý resets.

### Bài 9 — `avg(p95)` của 5 Pods có phải p95 chung?

**Đáp án:** Không. Quantiles không cộng/trung bình được trực tiếp; aggregate histogram buckets rồi tính quantile.

### Bài 10 — Vì sao Grafana refresh 5s không làm Prometheus scrape 5s?

**Đáp án:** Dashboard refresh chỉ tăng số HTTP queries. Scrape interval/rule evaluation interval là cấu hình độc lập và query overhead có thể gây tải.

### Bài 11 — `job="$job"` dùng cho Grafana multi-value All luôn đúng?

**Đáp án:** Không. Biến multi-value thường được expand thành regex; dùng `job=~"$job"` và kiểm query fanout/access scope.

### Bài 12 — `external_labels.cluster` có tự xuất hiện trên mọi local `up`?

**Đáp án:** Không. External labels phục vụ external communication contexts; local PromQL có thể không có. Chỉ filter nếu series labels tồn tại theo data contract.

### Bài 13 — Counter restart khiến `rate` luôn âm?

**Đáp án:** Không. `rate` xử lý counter resets trong range; vẫn cần đủ samples và đúng family/labels.

### Bài 14 — Alert firing ở Prometheus có chứng minh notification delivered?

**Đáp án:** Không. Kiểm Prometheus→Alertmanager routing→webhook receiver acknowledgment, phân biệt silences/inhibitions và transport errors.

### Bài 15 — Main Prometheus có thể tự page khi chính process chết?

**Đáp án:** Không. Không còn evaluator. Cần independent watchdog và notification path có failure-domain separation thực.

### Bài 16 — Snapshot TSDB nằm cùng Docker volume đã là DR backup?

**Đáp án:** Chưa. Mất volume có thể mất cả data và snapshot; phải transfer off-volume, bảo vệ access và thử restore.

### Bài 17 — `skip_head=true` có ý nghĩa gì?

**Đáp án:** Bỏ recent data chỉ tồn tại trong head chưa compact, có thể làm RPO lớn hơn; không mặc định latest recoverable sample bằng snapshot completion time.

### Bài 18 — Vì sao Admin API chỉ bật trong lab?

**Đáp án:** Bên cạnh snapshot, Admin API còn có routes thay đổi/xóa dữ liệu; phải có security approval, auth/network restrictions ở production, nếu không chọn cold backup/CSI.

### Bài 19 — Hash SHA-256 PASS chứng minh restore được?

**Đáp án:** Không. Hash chứng minh transfer bytes giữ nguyên, nhưng backup gốc có thể thiếu/corrupt hoặc không tương thích binary. Phải mở clone và query history.

### Bài 20 — Vì sao không chạy restore test trực tiếp trên backup immutable?

**Đáp án:** TSDB open có thể tạo lock, WAL replay/compaction ghi vào directory. Dùng new clone/new PVC, một writer và chặn remote write/alert outbound.

### Bài 21 — CSI VolumeSnapshot `readyToUse=true` chứng minh application consistency?

**Đáp án:** Không. Driver snapshot có thể chỉ crash-consistent; cần restore test, kiểm WAL replay/blocks/query time range.

### Bài 22 — RPO 5m nhưng sample cuối khôi phục cách failure 31m, PASS?

**Đáp án:** Không. RPO thực 31m, mục tiêu 5m FAIL dù Prometheus restore `/-/ready` thành công.

### Bài 23 — RTO chỉ đo thời gian `docker cp` hoặc Pod start?

**Đáp án:** Không. RTO từ mốc bắt đầu recovery tới lúc query/alert/scrape contract đạt lại theo định nghĩa đã duyệt.

### Bài 24 — Rollback retention 7d → 30d làm sống các blocks bị xóa?

**Đáp án:** Không. Restore snapshot/remote backend nếu tồn tại, có thể phải phục hồi lịch sử trên instance riêng để không đè samples mới.

### Bài 25 — Có thể trộn WAL của hôm nay với blocks snapshot tuần trước?

**Đáp án:** Không an toàn mặc định. Có nguy cơ duplicate/out-of-order/corruption và format incompatibility; cần chiến lược được chứng minh, không copy thủ công.

### Bài 26 — Một screenshot dashboard xanh có phải diagnostic dossier?

**Đáp án:** Không. Cần UTC timeline, queries/config/version evidence, hypotheses & falsification, root cause, actions, verification và follow-up.

### Bài 27 — Tại sao phải cố định UTC timestamp khi so historical query?

**Đáp án:** Tránh so hai evaluation times/steps khác nhau, gây nhầm staleness/lookback hoặc downsampling thành data loss.

### Bài 28 — HTTP 2xx Remote Write chứng minh remote query có sample?

**Đáp án:** Không. Có thể tenant mismatch, write relabel, asynchronous index/query lag hoặc partial write; cần query canary ở remote backend.

### Bài 29 — Head series tăng mạnh sau thêm `user_id` label, xử lý thế nào?

**Đáp án:** Đo cardinality/churn và load, sửa instrumentation label contract/allowlist, kiểm TSDB memory và query. Không xóa WAL hoặc chỉ tăng memory vô hạn.

### Bài 30 — Khi nào đồ án được nghiệm thu hoàn toàn?

**Đáp án:** D1 dashboard hiển thị đúng kể cả lỗi/No Data và có owner; D2 backup off-volume đã restore tested với RPO/RTO thực; D3 dossier tái hiện được evidence/root cause/verification; configs/tests đúng source SHA, không secrets/blockers chưa giải quyết.

## 85. Rubric 100 điểm và các điều kiện không thể bù trừ

| Hạng mục | Điểm | Tiêu chí |
| --- | ---: | --- |
| A. Source/metric contracts | 10 | Config/target labels đúng, exporter counters/histogram/timestamps, no dynamic labels |
| B. PromQL + rules | 15 | Valid queries, recording rules, alert `for`, negative unit tests |
| C. Grafana dashboard | 20 | Sáu hàng, units, variables, No Data, drilldowns, query cost |
| D. Alert delivery/watchdog | 10 | Receiver test ACK, phân biệt firing/delivery, main-down plan |
| E. Backup | 15 | TSDB snapshot, off-volume copy, checksums, manifest, security |
| F. Restore + rollback | 15 | Isolated restore, historical queries, RPO/RTO, failback plan |
| G. Diagnostic dossier | 10 | Hypotheses/evidence/root cause/UTC timeline, before-after verification |
| H. Reproducibility | 5 | Git SHA, pinned versions, CI logs, reviewer sign-off |
| **Tổng** | **100** | Không cộng điểm cho thao tác production chưa được phép |

### Mức kết quả tham khảo

- **90–100:** Tốt, dashboard và khôi phục có test cases tiêu cực; dossier giải thích nguyên nhân có bằng chứng.
- **75–89:** Đạt yêu cầu nền tảng nhưng còn thiếu một số tự động hóa/coverage nâng cao.
- **60–74:** Cần bổ sung lab, tests hoặc evidence; chưa nên dùng làm production change template.
- **Dưới 60:** Chưa chứng minh end-to-end vận hành.

### Điều kiện bắt buộc để PASS, bất kể điểm

1. **Không có secrets production/raw PII** trong artifacts/logs.
2. **Không có thao tác phá dữ liệu production** ngoài change được duyệt.
3. **D2 restore test phải PASS hoặc báo rõ FAIL**; không nhận claim “đã backup đủ” chỉ có file.
4. Dashboard **không được false-green** khi toàn bộ datasource hoặc metric family mất.
5. Dossier phải có **observed evidence** chứ không giả mạo timestamps/ACK/test results.

Nếu một điều kiện bắt buộc không đạt, kết quả là **BLOCKED**, không thể bù bằng điểm trang trí dashboard.

## 86. Checklist nghiệm thu đồ án (80 điểm kiểm)

### A. Phạm vi, version và quyền truy cập

1. Repository lab có README/setup commands và owner?
2. Compose/Kubernetes namespace thực sự là sandbox được cấp phép?
3. Prometheus, Grafana, Alertmanager image versions/digests được pin?
4. Python Prometheus client version được pin và kiểm compatibility?
5. Không dùng `latest`/untrusted image tùy ý cho release gate?
6. Cổng Prometheus/Grafana/Alertmanager không public ngoài ý muốn?
7. Grafana admin password không còn là mặc định và không commit vào Git?
8. Admin API chỉ bật trong lab hoặc đi qua production change approval?
9. Alertmanager webhook chỉ trỏ test receiver, không page người thật?
10. Không có production Remote Write credentials trong restore/test instances?

### B. Metric contract và Prometheus pipeline

11. `demo_requests_total` là Counter có `service,code` cardinality hữu hạn?
12. Latency histogram có `_bucket`/`_sum`/`_count` và units seconds?
13. Event timestamp Gauge biểu diễn Unix time, không phải sample count?
14. Source `/metrics` có đúng expected metric families?
15. Prometheus target labels `job,instance,service` đúng?
16. External labels được hiểu đúng, không ép filter trên local metrics rỗng?
17. Target `up=1` và scraped samples hiện diện?
18. Expected target inventory được xác định, không chỉ đếm `up`?
19. Có test target down và target missing riêng?
20. Recording rules được load, output có samples mới?
21. Error rate dùng `rate` trước sum, histogram p95 aggregate đúng `le`?
22. Alert `for` và firing labels/annotations phù hợp contract?
23. `promtool check config`/`check rules`/`test rules` chạy trên version phù hợp?
24. `amtool check-config` và receiver routing test được thực hiện?
25. Unit tests có negative cases và expected non-firing behavior?

### C. Dashboard Grafana

26. Dashboard JSON/provisioning được lưu source control?
27. Datasource UID trong JSON và provisioning khớp?
28. Grafana version/schema JSON được import/provision và export kiểm chứng?
29. Dashboard có sáu hàng theo catalog, không chỉ ba panels mẫu?
30. Panel units/thresholds/refresh intervals có căn cứ?
31. Các panel target up, error %, request rate, p95 có data trong baseline?
32. Có panel sample freshness và business event freshness riêng?
33. Dashboard phân biệt zero traffic, No Data và datasource errors?
34. Không dùng `or vector(0)` vô thức để làm dashboard xanh?
35. Multi-value variables dùng đúng regex match và không mở fanout quá lớn?
36. Có target missing inventory/alerts trên dashboard?
37. Có panel TSDB head series, append rate, memory/disk headroom?
38. Có panel rules evaluation failures/missed iterations khi metric hiện diện?
39. Alert firing và test receiver acknowledgment được phân biệt?
40. Optional remote write panel được đánh dấu N/A nếu không có remote backend?
41. Dashboard panels có links tới Prometheus targets/rules, runbooks?
42. Deploy/incident annotations có UTC time và source revision thật?
43. Đã thử healthy, high errors, down, missing, metric renamed, stale?
44. Không có false-green trong các kịch bản mất metrics?
45. Query load/refresh/time step được kiểm để tránh tự làm nghẽn Prometheus?

### D. Backup và restore

46. Có plan RPO/RTO, source failure domains và owner backup?
47. Đã ghi TSDB path, Prometheus version/digest, retention time/size?
48. Snapshot option `skip_head` được chọn dựa trên RPO thực?
49. Admin API chỉ được sử dụng trong sandbox/đã được phê duyệt?
50. Có đo disk/compaction headroom trước khi snapshot?
51. Snapshot API trả `data.name` và name được dùng đúng?
52. Snapshot đã được chuyển ra **volume/failure domain khác**?
53. Backup copy có hash manifest và verify thành công?
54. Backup không nằm trong lifecycle cleanup có thể bị xóa không chủ ý?
55. Off-volume backup có encryption/access control/retention?
56. Backup source/creation UTC/version/skip_head ghi trong manifest?
57. Không gắn nhãn `RESTORE_VERIFIED` trước khi restore test thực?
58. Restore thực hiện trên **new clone/new PVC**, original immutable?
59. Không có hai Prometheus writers cùng mở một TSDB directory?
60. Restore process không gửi alerts/remote-write ra production?
61. TSDB blocks được `promtool tsdb list` kiểm trên clone?
62. Historical PromQL queries dùng UTC timestamps trong snapshot window?
63. Critical metric families và labels/series counts được đối chiếu?
64. Latest recoverable sample và **RPO thực** được ghi?
65. End-to-end restore duration và **RTO thực** được ghi?
66. Nếu RPO/RTO mục tiêu fail, đã báo đúng FAIL/WAIVER?
67. Có phương án khác khi Admin API bị cấm (cold/CSI restore tested)?
68. Retention rollback không được hiểu là hồi sinh blocks đã xóa?
69. Old PVC/backup được giữ theo observation window và change policy?
70. Có stop/rollback conditions cho path/PVC/version migration?

### E. Chẩn đoán, kiểm chứng và bàn giao

71. Dossier có incident ID, UTC timeline, affected cluster/job/instance?
72. Có baseline và observed metrics/query labels/timestamps trước lỗi?
73. Có nhiều hypotheses với test xác minh/bác bỏ, không chỉ một phỏng đoán?
74. Root cause mô tả **cơ chế**, phân biệt contributing factors?
75. Có phân biệt metrics missing với Grafana datasource/query errors?
76. Alert firing, Alertmanager route và receiver acknowledgment có evidence riêng?
77. Có before/after/rollback verification và remaining data gaps?
78. Evidence được redact secrets/PII và liên kết đúng Git SHA/image digest?
79. Có runbook links, owner/next actions và reviewer sign-off?
80. **D1/D2/D3 đều được chứng minh bằng phép thử**, không có blocker cần che giấu?

## 87. Báo cáo bàn giao cuối cùng gửi reviewer

Một báo cáo ngắn đi kèm bộ artifacts có thể ở dạng:

```text
CAPSTONE: Prometheus platform observability
REVISION: <git-sha>
TEST ENVIRONMENT: isolated lab/staging
VERSIONS: Prometheus/Grafana/Alertmanager/<pinned image digests>

D1 DASHBOARD:
  STATUS: PASS | FAIL
  UID: capstone-platform-health
  PANELS: <count>
  NO_DATA_TEST: <pass/fail/evidence>
  ALERT_DELIVERY_TEST: <pass/fail/evidence>

D2 BACKUP/RESTORE:
  STATUS: RESTORE_VERIFIED | FAILED | NOT_RUN
  SNAPSHOT_NAME: <from API>
  OFF_VOLUME_URI: <backup id>
  HASH_VERIFIED: <pass/fail>
  LATEST_RECOVERABLE_SAMPLE_UTC: <actual>
  RPO_TARGET/ACTUAL: <seconds>
  RTO_TARGET/ACTUAL: <seconds>

D3 DIAGNOSTICS:
  STATUS: PASS | FAIL
  INCIDENT_ID: <id>
  ROOT_CAUSE: <supported conclusion>
  MITIGATION: <action>
  POST_FIX_VERIFICATION: <evidence>

SCORE: <n>/100
MANDATORY_GATES: ALL_PASS | BLOCKED
UNRESOLVED_RISKS: <facts or none>
REVIEWER/DATE: <sign-off>
```

**Không ghi `PASS` hoặc `RESTORE_VERIFIED` vào bản nộp thật nếu chưa chạy phép kiểm tương ứng.** Với lab chỉ hỗ trợ một host, khai báo giới hạn independent watchdog và failure-domain coverage thay vì tuyên bố đáp ứng HA production.

## 88. Tổng kết: hoàn thành vòng đời quan sát–phục hồi–giải thích

Đồ án hoàn chỉnh không dừng ở việc “dựng Prometheus + Grafana” mà chứng minh vòng đời:

```mermaid
flowchart TD
  A["Instrument & scrape"] --> B["Validate data contracts"]
  B --> C["Record/alert and render dashboard"]
  C --> D["Fault drills: error, missing, stale"]
  D --> E["Diagnose using independent evidence"]
  E --> F["Snapshot + off-volume backup"]
  F --> G["Isolated restore and RPO/RTO"]
  G --> H["Decision, rollback, prevention"]
  H --> I["Evidence & reviewer sign-off"]
```

### Năm kết luận quan trọng

1. **Đúng dữ liệu hơn biểu đồ đẹp:** 0, No Data, stale, target down và target missing là các trạng thái khác nhau, cần được dashboard biểu diễn đúng.
2. **Rule firing không có nghĩa thông báo đã đến:** kiểm Alertmanager route và receiver acknowledgment; một watchdog phải tồn tại ngoài main Prometheus nếu cần phát hiện main-down.
3. **Snapshot không đồng nghĩa backup:** chỉ sau transfer off-volume, integrity và isolated restore mới có bản sao đáng tin.
4. **Rollback không tự phục hồi lịch sử:** đổi retention/PVC/path/TSDB version có thể gây data loss hoặc format incompatibility; RPO và data gaps phải báo đúng.
5. **Hồ sơ chẩn đoán là dữ liệu vận hành:** commit, UTC timestamps, queries, hypotheses, root cause, hành động, before/after và reviewer tạo khả năng tái hiện sự cố và phòng ngừa lần sau.

**Định nghĩa hoàn tất:** Dashboard thấy đúng và không false-green, backup khôi phục được bằng phép thử, hồ sơ chẩn đoán chứng minh nguyên nhân và hiệu quả xử lý. Nếu một trong ba chưa đạt, đồ án còn việc phải hoàn thiện, kể cả khi container đang chạy và ảnh chụp Grafana trông bình thường.

### Tài liệu chính thức và phiên bản cần đối chiếu

- [Prometheus — Overview, data model, labels and time series](https://prometheus.io/docs/introduction/overview/)
- [Prometheus — Configuration reference: scrape, relabeling, alertmanager, external labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — PromQL query basics, staleness/lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Functions: rate, absent, timestamp, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules: for, pending, firing and ALERTS](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Unit testing for rules with promtool](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — promtool check config/rules/test rules reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — HTTP API: query, query_range, targets, rules, snapshot](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Storage: TSDB/WAL, snapshots, local retention and backup](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write tuning and WAL/queue limitations](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Security model for endpoints and Admin API](https://prometheus.io/docs/operating/security/)
- [Grafana — Provision dashboards and data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Grafana — Configure Docker secrets and admin password](https://grafana.com/docs/grafana/latest/setup-grafana/configure-docker/)
- [Grafana — Prometheus data source variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/)
- [Grafana — Prometheus datasource troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
- [Alertmanager — Configuration and notification routing](https://prometheus.io/docs/alerting/latest/configuration/)
- [Kubernetes — VolumeSnapshots and CSI capabilities](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Persistent volumes and expansion limitations](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Prometheus Python client — Official docs](https://prometheus.github.io/client_python/)
- [PyPI — prometheus-client versions and release artifacts](https://pypi.org/project/prometheus-client/)
