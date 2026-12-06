# Mô phỏng mất đích, khởi động ứng dụng và dữ liệu bị thiếu

## 1. Tình huống thực hành tổng hợp: một biểu đồ trống, nhiều nguyên nhân

Bạn trực ca cho dịch vụ `checkout`. Biểu đồ `demo_queue_depth` đột nhiên không hiển thị. Người dùng hỏi: hàng đợi về 0, ứng dụng đã dừng, app restart, exporter ngừng xuất metric hay Prometheus không còn biết target tồn tại? Năm câu trả lời này khác nhau về tác động nghiệp vụ, dữ liệu TSDB và cách cảnh báo.

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, người học vận hành hệ thống từ scrape, discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB và Grafana đến xử lý dữ liệu thiếu. Bài thuộc chương **Thực hành tổng hợp**: **tự dựng lab cô lập, chủ động tạo từng sự cố, quan sát chứng cứ và phục hồi**.

Ta thử bốn kịch bản và một phép đối chứng:

1. **Target vẫn được discovery nhưng không kết nối được:** `up=0`; samples nghiệp vụ cũ trở thành stale.
2. **Ứng dụng restart, metrics chưa sẵn sàng lúc startup:** `up` tạm 0; Counter reset; process-start timestamp thay đổi.
3. **Endpoint vẫn trả HTTP 200 nhưng bỏ một Gauge:** `up=1`, metric bị thiếu; hoàn toàn khác Gauge bằng 0.
4. **Target bị xóa khỏi file service discovery:** không còn `up` cho target; `up == 0` không phát hiện được.
5. **Đối chứng Gauge bằng zero:** `up=1` và Gauge thật sự `0`, không phải no-data.

Các con số trong bài là **kỳ vọng từ dữ liệu giả lập**, không phải kết quả đã chạy trên một Prometheus production.

### Sản phẩm cuối

Người học sẽ có một mini stack gồm Prometheus, hai Python exporters, file discovery JSON, recording/alerting rules, PromQL và Query API probes, bộ `promtool test rules`. Báo cáo cuối phải trình bày **timeline, kết quả query, trạng thái alert, khác biệt instant/range query và hướng phục hồi**.

## 2. Mục tiêu và tiêu chí PASS

Sau bài, người học có thể:

- Giải thích `up=1`, `up=0` và **`up` không có series**.
- Phân biệt zero, absent, stale, Counter reset, exporter 503 và target removed.
- Dùng `absent`, `absent_over_time`, `last_over_time`, `timestamp`, `resets`, `changes` và `rate` đúng ngữ cảnh.
- Diễn giải lookback mặc định, stale markers và range-vector data còn tồn tại.
- Sử dụng `file_sd_configs` để loại/khôi phục target mà không xóa Prometheus TSDB.
- Kiểm tra app startup health riêng với scrape readiness.
- Xây alert tách biệt cho target down, removed target, metric omitted khi `up=1` và Counter reset.
- Tạo deterministic tests bằng `promtool` với samples `stale`/`_`.
- Có runbook production không biến no-data thành zero và không bỏ qua partial fleet coverage.

**PASS lab** khi baseline có hai targets UP, queue B là 3; stop B khiến `up=0`; restart làm xuất hiện Counter reset/start timestamp mới; chế độ omit khiến queue metric missing dù `up=1`; chế độ zero trả 0; xóa B khỏi file SD khiến `up` biến mất; unit-test alerts phân biệt được các trạng thái đó.

## 3. Kiến trúc, topology và ranh giới an toàn

```mermaid
flowchart LR
  A["demo-a Python exporter\n:8000 stable"] -->|"scrape 5s"| P["Prometheus :9090"]
  B["demo-b Python exporter\n:8000 fault injection"] -->|"scrape 5s"| P
  F["config/targets.json\nfile_sd_configs"] -->|"target list"| P
  P --> T[("TSDB Head + WAL")]
  T --> R["PromQL + recording/alert rules"]
  R --> UI["Query API / UI / Grafana tùy chọn"]
```

Hai exporters nằm trong Docker Compose network, không publish host ports. Prometheus chỉ publish `127.0.0.1:9090`. Tệp JSON chứa tập targets và được Prometheus theo dõi bằng `file_sd_configs`.

| Thành phần | Vai trò | Thay đổi trong lab |
| --- | --- | --- |
| `demo-a` | Exporter đối chứng ổn định | Không fault injection |
| `demo-b` | Exporter có Gauge/Counter/start timestamp | Stop/restart/omit/zero |
| `prometheus` | Scrape, TSDB, alerts | Giữ ổn định để phân biệt nguyên nhân |
| `targets.json` | Danh sách target discovery | Xóa/thêm B |
| `rules.yml` | Alerts và recording rules | Unit test + runtime |
| `scenarios.test.yml` | Sample fixtures có `stale`, reset | Dùng `promtool` |

**Ràng buộc:** chỉ dùng ID giả, không đụng ứng dụng/metrics thật. Không bật admin hoặc lifecycle API. Không mở exporter ra Internet. Không xóa volumes production/shared. Đặt `for` alert ngắn chỉ để học, không áp dụng vào môi trường thật khi chưa kiểm soát noise.

## 4. Bảng trạng thái: định nghĩa thật chính xác

| Trạng thái | Target được discovery? | HTTP `/metrics` | `up` | Queue B instant query |
| --- | --- | --- | --- | --- |
| Baseline | Có | 200 + Gauge | 1 | 3 |
| App down | Có | Kết nối thất bại | 0 | Absent sau stale |
| Startup not ready | Có | 503 tạm | 0 | Absent rồi phục hồi |
| Metric omitted | Có | 200, không có Gauge | 1 | Absent sau stale |
| Queue bằng 0 | Có | 200, Gauge=0 | 1 | 0 |
| B bị gỡ discovery | **Không** | Không scrape B | **Không có series `up` B** | Absent/stale |

Đọc bảng như một **state machine**, không suy từ một biểu đồ trống rằng mọi trường hợp là “ứng dụng down”. Chuyển trạng thái có độ trễ do scrape interval, evaluation time và stale markers.

## 5. Staleness và lookback: vì sao dữ liệu cũ còn xuất hiện?

Prometheus instant selector chọn sample gần nhất trước evaluation time trong lookback period (mặc định thường 5 phút) **nếu không gặp stale marker làm series không còn hiện hành**. Khi scrape fail, exporter ngừng xuất metric hoặc target bị gỡ khỏi discovery, Prometheus đánh dấu các series cũ là stale theo cơ chế/lịch xử lý phù hợp.

### Instant selector

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
```

Sau stale marker, query không trả series B nữa. Nó **không trả 0** và không nhất thiết trả giá trị 3 của lần scrape trước.

### Range selector và `last_over_time`

```promql
last_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[5m]
)
```

Range vector có thể tiếp tục chứa samples thực từ **trước lúc stale**; stale markers bị các range functions bỏ qua. Vì vậy kết quả 3 ở đây là **giá trị từng được quan sát trong 5 phút**, không có nghĩa queue hiện tại còn bằng 3.

### Caveats

- Khi một target bị removed, stale markers có thể xuất hiện trễ hơn một scrape interval; đừng coi action và query result đồng thời.
- Nếu Prometheus restart trước khi ghi stale marker chờ xử lý, lookback có thể tạm biểu diễn sample cũ cho tới khi hết window.
- Exporter tự gắn timestamps có thể tạo behavior khác; xem cấu hình `honor_timestamps` và `track_timestamps_staleness` theo version.
- Staleness marker là giá trị NaN đặc biệt **bên trong TSDB**, không phải một Gauge nghiệp vụ bằng NaN hoặc zero.
- Một target `up=0` vẫn có series `up`; target bị removed thì `up` B có thể **absent** hoàn toàn.

Nguồn: https://prometheus.io/docs/prometheus/latest/querying/basics/

## 6. Những truy vấn nhận biết trạng thái

| Mục tiêu | PromQL | Diễn giải |
| --- | --- | --- |
| Target B scrape thành công? | `up{job="demo-lab",instance="demo-b:8000"}` | 1 OK, 0 failed, empty removed |
| Chỉ khi target B failed | `up{job="demo-lab",instance="demo-b:8000"} == 0` | Không phát hiện removed target |
| Target B hoàn toàn vắng? | `absent(up{job="demo-lab",instance="demo-b:8000"})` | 1 khi không có instant series `up` |
| Queue metric B hiện hành | `demo_queue_depth{job="demo-lab",instance="demo-b:8000"}` | 0 là số đo thật, empty là absent |
| Queue metric B absent | `absent(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})` | 1 khi không có instant matching series |
| Không có queue sample suốt 2m | `absent_over_time(demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[2m])` | 1 sau khi window không còn samples |
| Giá trị queue cuối từng thấy trong 5m | `last_over_time(demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[5m])` | Dữ liệu lịch sử, không xác minh current |
| Counter reset | `resets(demo_events_total{instance="demo-b:8000"}[10m])` | Số giảm counter trong range |
| Process-start timestamp đổi | `changes(demo_process_start_time_seconds{instance="demo-b:8000"}[10m])` | Nếu samples trước/sau restart đều có |

### Hai bẫy PromQL

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"} or vector(0)
```

Không dùng mặc định để chữa no-data: có thể sinh thêm một series không có nhãn `instance` và khiến dashboard hiển thị “0” dù source metric vắng. **Zero là một observation có nghĩa**, không phải giá trị fallback đúng cho mọi sự cố.

```promql
time() - timestamp(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})
```

Khi queue metric absent, biểu thức này cũng absent. Không suy “đã bao lâu từ lần thấy cuối” bằng `timestamp()` trên một instant series đã biến mất; nếu muốn truy cứu lịch sử, dùng range query `last_over_time`/`ts_of_last_over_time` theo phiên bản và ghi rõ giới hạn window.

## 7. Chuẩn bị môi trường

Yêu cầu Docker Engine/Desktop, Docker Compose V2, `curl`, và terminal Bash/zsh hoặc PowerShell có điều chỉnh quoting. Host port 9090 phải còn trống.

```bash
mkdir -p prometheus-missing-data-lab/app
mkdir -p prometheus-missing-data-lab/config
cd prometheus-missing-data-lab
```

```text
prometheus-missing-data-lab/
├── compose.yaml
├── app/
│   └── exporter.py
└── config/
    ├── prometheus.yml
    ├── targets.json
    ├── rules.yml
    └── scenarios.test.yml
```

Chạy trên máy/dev namespace riêng; dùng synthetic data, không mở endpoint công khai. Không dùng `down --volumes` hoặc xóa directory TSDB/WAL không thuộc dự án lab.

## 8. Python exporter: Counter, Gauge, process-start và ba chế độ queue

Tạo `app/exporter.py`:

```python
import os
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPLICA = os.getenv("REPLICA", "a")
if REPLICA not in {"a", "b"}:
    raise ValueError("REPLICA must be a or b")

MONOTONIC_START = time.monotonic()
WALL_START = time.time()
STARTUP_DELAY = int(os.getenv("STARTUP_DELAY_SECONDS", "0"))
MODE_PATH = Path("/tmp/demo-queue-mode")
EVENTS_PER_SECOND = 7 if REPLICA == "a" else 11


def current_mode():
    if not MODE_PATH.exists():
        return "normal"
    value = MODE_PATH.read_text(encoding="utf-8").strip()
    return value if value in {"normal", "zero", "omit"} else "normal"


def format_metrics():
    elapsed = max(0, int(time.monotonic() - MONOTONIC_START))
    labels = f'replica="{REPLICA}"'
    rows = [
        "# HELP demo_events_total Synthetic completed events, cumulative.",
        "# TYPE demo_events_total counter",
        f'demo_events_total{{{labels},route="/orders/{{id}}"}} '
        f"{elapsed * EVENTS_PER_SECOND}",
        "# HELP demo_process_start_time_seconds UNIX process start time.",
        "# TYPE demo_process_start_time_seconds gauge",
        f"demo_process_start_time_seconds{{{labels}}} {WALL_START:.3f}",
    ]
    mode = current_mode()
    if mode != "omit":
        depth = 0 if mode == "zero" else 3
        rows.extend([
            "# HELP demo_queue_depth Synthetic queued items.",
            "# TYPE demo_queue_depth gauge",
            f"demo_queue_depth{{{labels}}} {depth}",
        ])
    return ("\n".join(rows) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            body = b"alive\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path != "/metrics":
            self.send_error(404, "Only /metrics or /healthz exists")
            return

        if time.monotonic() - MONOTONIC_START < STARTUP_DELAY:
            body = b"metrics not ready\n"
            self.send_response(503)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        body = format_metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Đọc kỹ semantics của ba metrics

`demo_events_total` là Counter tính `floor(uptime_seconds) × EVENTS_PER_SECOND`; A tăng khoảng 7/s, B khoảng 11/s. Sau process restart, Counter bắt đầu tính lại từ uptime mới (có thể hiện reset khi samples trước/sau trong window đủ rõ). **Đây là dữ liệu giả, không phải số HTTP requests thật.**

`demo_process_start_time_seconds` là Gauge lưu UNIX time lúc khởi động process. Nó cho dấu vết source restart độc lập với `up`, nhưng nếu bản thân metric bị mất khi exporter 503 thì không thể đọc timestamp hiện tại cho tới khi exporter sẵn sàng.

`demo_queue_depth` có ba chế độ:

| Tệp nội bộ | Nội dung exposition | Dữ liệu tức thời |
| --- | --- | --- |
| Không có `/tmp/demo-queue-mode` | Gauge=3 | queue 3 |
| Nội dung `zero` | Gauge=0 | queue 0 có nghĩa |
| Nội dung `omit` | Không có Gauge family | queue absent sau stale |

### Hai endpoints khác ý nghĩa

`GET /healthz` trả 200 khi HTTP server sống, kể cả trong delay startup. `GET /metrics` có thể trả 503 trong `STARTUP_DELAY_SECONDS` đầu. Với B dùng 20 giây: **scrape failed không nhất thiết process đã chết**. Đối với Java/Spring Boot, tương tự khi app process đã chạy nhưng metrics endpoint/Actuator chưa ready hoặc bị auth/TLS/route lỗi.

### Bảo mật công tắc lỗi

Mode được đổi bằng file **bên trong container lab**, không có HTTP admin endpoint. Tránh xây API `/toggle-metrics` không auth rồi public, vì sẽ tạo denial-of-observability vector. Khi port exporter được bảo vệ, chỉ người có quyền vào container mới đổi mode.

## 9. File service discovery JSON: hai targets ở baseline

Tạo `config/targets.json`:

```json
[
  {
    "targets": ["demo-a:8000", "demo-b:8000"],
    "labels": {
      "service": "checkout",
      "environment": "lab"
    }
  }
]
```

`file_sd_configs` nạp danh sách target từ file JSON/YAML, có thể phát hiện thay đổi tệp khi đang chạy; ta đặt `refresh_interval: 5s` như fallback. Nó cho phép mô phỏng **target bị gỡ khỏi service discovery** mà không cần restart Prometheus hoặc phá TSDB.

### Đừng xóa file khi muốn thử removed target

Để xóa B, hãy thay file JSON bằng **JSON hợp lệ chỉ chứa A**. Nếu file bị invalid/truncated, behavior có thể là giữ config cuối thành công hoặc báo lỗi discovery, không phải kịch bản “B được xóa hợp lệ”. Backup nội dung baseline là cách phục hồi dễ nhất.

### Khi label target trùng metric label

Trong cấu hình, `service="checkout"` và `environment="lab"` được gắn từ file SD. Exporter chỉ tự phát `replica`/`route`; không dùng cả hai phía tranh chấp nhãn `service`. Điều này giúp các truy vấn aggregate theo service và theo instance rõ nguồn.

## 10. Prometheus scrape config và các thời gian mô phỏng

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-lab
    scrape_interval: 5s
    scrape_timeout: 3s
    metrics_path: /metrics
    file_sd_configs:
      - files:
          - /etc/prometheus/targets.json
        refresh_interval: 5s
```

### Các ý nghĩa thời gian

- `scrape_interval: 5s` cho các trạng thái thay đổi đủ nhanh để quan sát bằng mắt.
- `scrape_timeout: 3s` là thời gian tối đa chờ HTTP response của mỗi scrape; container đã stop thường fail ngay.
- `evaluation_interval: 5s` cho alerts/rules nhanh trong lab. Đừng dùng cho hàng nghìn production rules mà không tính query cost.
- `STARTUP_DELAY_SECONDS: 20` trên B sẽ làm khoảng 4 lần scrape lỗi đầu tiên (có thể lệch theo lịch scheduling).
- `file_sd refresh_interval: 5s` là fallback; filesystem watch có thể cập nhật nhanh hơn.

**Không bật** `--web.enable-lifecycle`: thay đổi `targets.json` được file SD nhận mà không yêu cầu HTTP POST `/-/reload`. Nếu cần thay `prometheus.yml` hoặc `rules.yml`, config reload/restart là một thao tác **khác**, phải validate bằng `promtool` trước.

## 11. Alerting và recording rules: phân biệt down, removed, missing, reset

Tạo `config/rules.yml`:

```yaml
groups:
  - name: demo-missing-data
    interval: 5s
    rules:
      - record: demo:events:rate1m
        expr: |
          sum by (service) (
            rate(demo_events_total{job="demo-lab"}[1m])
          )

      - record: demo:observed_targets:count
        expr: |
          count(up{job="demo-lab"})

      - alert: DemoTargetScrapeFailed
        expr: up{job="demo-lab"} == 0
        for: 15s
        labels:
          severity: warning
          scenario: scrape-failure
        annotations:
          summary: "Scrape failed for {{ $labels.instance }}"

      - alert: DemoExpectedTargetMissing
        expr: |
          absent(up{job="demo-lab",instance="demo-b:8000"})
        for: 15s
        labels:
          severity: critical
          scenario: discovery-absent
        annotations:
          summary: "Expected demo-b target is missing"

      - alert: DemoQueueMetricMissingWhileUp
        expr: |
          (up{job="demo-lab"} == 1)
          unless on (job, instance)
          demo_queue_depth{job="demo-lab"}
        for: 15s
        labels:
          severity: warning
          scenario: missing-metric
        annotations:
          summary: "Queue metric missing for {{ $labels.instance }}"

      - alert: DemoCounterResetObserved
        expr: |
          resets(demo_events_total{job="demo-lab"}[5m]) > 0
        for: 0m
        labels:
          severity: info
          scenario: restart
        annotations:
          summary: "Counter reset observed on {{ $labels.instance }}"
```

### Tại sao cần bốn alerts?

1. `DemoTargetScrapeFailed` chỉ chạy khi **`up=0`**. Khi target bị loại hoàn toàn khỏi discovery, alert này **không** có input.
2. `DemoExpectedTargetMissing` dùng một **expected target cố định của lab**. Khi B removed, `absent(up{...})` trả một sample 1 với labels suy từ exact matchers. Trong production, kỳ vọng phải xuất phát từ inventory/controller đáng tin, không mãi hard-code một Pod name dễ biến thiên.
3. `DemoQueueMetricMissingWhileUp` chỉ bật khi target vẫn **`up=1`** mà metric queue không có. `unless on(job,instance)` là **set matching**, không so giá trị Gauge; ngay cả Gauge=0 vẫn có sample nên không firing.
4. `DemoCounterResetObserved` xem reset từ numeric Counter, không nhất thiết chứng minh process restart (một exporter bug cũng có thể reset Counter); đối chiếu process-start timestamp và deployment logs.

### Cẩn thận alert absence khi metric vốn không bắt buộc

Nếu một metric chỉ được phát khi queue có requests, `absent` là trạng thái instrumentation thiết kế, không phải lỗi. Trong bài, contract quy định **`demo_queue_depth` phải xuất tại mọi scrape thành công**; vì vậy thiếu Gauge khi target UP được coi là fault. Với production, phải xác định metric là mandatory hay sparse trước khi viết alert missing.

### Không có Alertmanager trong Compose

Alerts được đánh giá và thấy qua `/api/v1/alerts`, nhưng lab **không cấu hình receiver**, nên không gửi email/Slack. `for: 15s` có nghĩa alert cần giữ true liên tục đủ thời gian evaluation; nếu lỗi chỉ kéo dài ngắn hơn `for`, có thể chỉ Pending hoặc không Firing.

## 12. Docker Compose cô lập

Tạo `compose.yaml`:

```yaml
services:
  demo-a:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      REPLICA: a
      STARTUP_DELAY_SECONDS: "0"
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  demo-b:
    image: python:3.12-alpine
    restart: unless-stopped
    environment:
      REPLICA: b
      STARTUP_DELAY_SECONDS: "20"
    command: ["python", "-u", "/app/exporter.py"]
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-a
      - demo-b

volumes:
  prometheus-data:
```

### Các giới hạn cần biết

- `prom/prometheus:v3.5.0` là image tag phục vụ **một lab có tính tái lập**, không có nghĩa mới nhất hoặc đã pin digest; production phải kiểm tra security/compatibility của version mục tiêu.
- `depends_on` chỉ điều chỉnh thứ tự start, **không bảo đảm exporters ready**. B cố tình có 20s startup 503, nên có `up=0` ở giai đoạn đầu dù Compose containers chạy.
- Prometheus bind host loopback, exporters không có `ports`. `docker compose exec` dùng cho các thao tác kiểm tra bên trong container.
- `prometheus-data` là named volume riêng, không cho hai Prometheus processes cùng ghi một TSDB directory.
- `restart: unless-stopped` không tự khôi phục exporter khi người học dùng `docker compose stop demo-b` cho scenario down; lệnh `docker compose start demo-b` sẽ mở lại.

## 13. Preflight, khởi động và quan sát baseline

Chạy trong thư mục `prometheus-missing-data-lab`:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules.yml
```

`promtool check config` kiểm tra YAML và scrape config semantics; **không** xác nhận exporters đã hoạt động hoặc stale markers đã xuất hiện. Nếu config invalid, không chạy tiếp và không sửa expected test values để tạo pass giả.

### Start và đợi các scrapes đầu tiên

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=60 prometheus
docker compose logs --tail=40 demo-b
```

Mở `http://127.0.0.1:9090/targets`. Sau startup delay B hoàn tất, kỳ vọng `demo-a:8000` và `demo-b:8000` đều **UP**. Nếu B chưa UP trong 20s đầu, đó là **bài học khởi động chậm**, không phải cấu hình sai ngay lập tức.

### Query baseline

```promql
up{job="demo-lab"}
```

Kỳ vọng hai series bằng 1 (A, B).

```promql
demo_queue_depth{job="demo-lab"}
```

Kỳ vọng hai series bằng 3.

```promql
sum by (service) (
  rate(demo_events_total{job="demo-lab"}[1m])
)
```

Khi đã có đủ samples trong `[1m]`, kỳ vọng gần **18 synthetic events/s** (A≈7, B≈11), với dao động do rounding/uptime/scrape timing. Đây là **kết quả lý thuyết**, không phải một benchmark throughput HTTP.

### Bắt đầu nhật ký quan sát

| Thời điểm | Sự kiện | B `up` | Queue B instant | Last B 5m | Counter reset |
| --- | --- | --- | --- | --- | --- |
| Baseline sau warm-up | Không fault | 1 | 3 | 3 | 0 trong window nếu chưa restart |
| Scenario 1 | Dừng B | 0 | Empty sau stale | Có thể 3 | Chưa chắc có dữ liệu sau restart |
| Scenario 2 | Restart B | 0→1 | Empty→3 | Có thể 3 | Có thể ≥1 |
| Scenario 3a | Omit queue | 1 | Empty | Có thể 3 | Không liên quan |
| Scenario 3b | Zero queue | 1 | 0 | 0 | Không liên quan |
| Scenario 4 | Gỡ B từ SD | Empty | Empty | Có thể 3/0 cũ | Data lịch sử còn trong range |

Ghi **real timestamps** lúc bạn chạy thực tế, không sao chép các dòng kỳ vọng thành “đã xác minh”.

## 14. Scenario 1 — Dừng exporter nhưng giữ target trong discovery

Trước khi bắt đầu, xác nhận baseline hai targets UP và file `targets.json` vẫn liệt kê A/B. Ghi một snapshot `demo_events_total` và `demo_queue_depth` của B.

Trong thư mục lab:

```bash
docker compose stop demo-b
docker compose ps
```

**Không sửa `targets.json` trong scenario này.** Prometheus vẫn biết B theo file SD và tiếp tục cố scrape `http://demo-b:8000/metrics`.

### Truy vấn sau chu kỳ scrape tiếp theo

```promql
up{job="demo-lab",instance="demo-b:8000"}
```

Kỳ vọng sample bằng **0** sau scrape thất bại. Trên `/targets`, target B vẫn nằm trong **active targets** với health down và thông báo lỗi kết nối; target A vẫn UP.

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
```

Sau marker stale, kết quả **empty vector**. Nó không trở thành 0 và không giữ 3 mãi.

```promql
last_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[5m]
)
```

Có thể vẫn ra **3** vì các real samples trước stop vẫn nằm trong 5 phút. Nếu chạy bài sau 6 phút, window có thể không còn sample và kết quả empty. **Đừng dùng last-over-time để khẳng định sức khỏe hiện hành.**

### Kiểm tra alerts

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Kỳ vọng `DemoTargetScrapeFailed` ở Pending rồi Firing nếu `up=0` liên tục ít nhất 15s theo evaluation times. `DemoExpectedTargetMissing` **không** firing vì `up` B vẫn tồn tại bằng 0. `DemoQueueMetricMissingWhileUp` không firing cho B vì điều kiện bên trái `up==1` là false.

### Câu hỏi cần trả lời

**Tại sao `absent(up{instance="demo-b:8000"})` không trả 1 khi Docker container B đã dừng?** Vì `up` của target B **vẫn có một sample bằng 0** khi target còn trong scrape configuration. `absent` xét **sự tồn tại series**, không kiểm tra giá trị 0/1.

## 15. Timeline của target down: ba query có thể mâu thuẫn bề ngoài

Khi B đã down, thử:

```promql
up{job="demo-lab",instance="demo-b:8000"} == 0
```

```promql
absent(up{job="demo-lab",instance="demo-b:8000"})
```

```promql
absent_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[2m]
)
```

Kỳ vọng:

| Thời điểm | `up==0` | `absent(up)` | `absent_over_time(queue[2m])` |
| --- | --- | --- | --- |
| Vừa gửi lệnh stop, chưa có failed scrape | Có thể empty | Empty | Empty |
| Sau failed scrape và stale marker | B bằng 0 xuất hiện trong query | Empty | Chưa chắc có vì còn samples trước stop |
| Sau >2m không có queue samples | B bằng 0 | Empty | Trả 1 |

### Diễn giải range functions

`absent_over_time(metric[2m])` hỏi “có **bất kỳ sample thật** trong 2 phút gần đây không?”. Nó không có ý nghĩa “metric đang thiếu ngay bây giờ” nếu last sample còn trong window. Còn `absent(metric)` với instant selector có thể phát hiện sớm sau stale marker. Cần chọn theo **độ trễ phát hiện chấp nhận được** và liệu metric có cố tình sparse hay không.

### Tín hiệu hệ thống có thể nói nhiều hơn

Nếu muốn phân biệt networking/TLS/auth/app down, xem `/api/v1/targets` trường `lastError`, logs của exporter và metrics readiness; `up=0` chỉ nói **scrape fail** chứ không chứng minh process chết. Khi Prometheus không kết nối được vì port sai, DNS lỗi, HTTP 401, 503 hay timeout, `up` đều có thể là 0.

## 16. Scenario 2 — Khởi động lại ứng dụng: scrape 503 và Counter reset

Giữ B ở trạng thái stopped từ scenario 1, hoặc nếu đã chạy lại thì dùng `docker compose restart demo-b`. Trước khi thử reset, nên để Counter có giá trị đủ lớn (> vài trăm) để sample sau restart thấp hơn sample trước restart.

Khởi động container đã stop:

```bash
docker compose start demo-b
docker compose ps
docker compose logs --tail=50 demo-b
```

Replica B cố ý có `STARTUP_DELAY_SECONDS=20`:

- Process HTTP server bắt đầu lắng nghe; `GET /healthz` trả 200.
- `GET /metrics` trả HTTP **503** trong khoảng 20s đầu.
- Prometheus tiếp tục scrape theo chu kỳ 5s nên `up` có thể vẫn 0 một thời gian.
- Khi delay qua, `/metrics` trả 200; `up` về 1, metrics reappear với Counter tính từ uptime mới.

### Kiểm tra healthz trong container

```bash
docker compose exec demo-b python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/healthz").read().decode())'
```

Nếu chạy trong warm-up, output là `alive` mặc dù `up=0`, chứng minh **process alive khác metrics scrape readiness**. Việc healthz HTTP 200 không chứng minh backend/critical business path cũng sẵn sàng; production health probes phải có contract riêng.

### Truy vấn nhận diện restart

```promql
demo_process_start_time_seconds{
  job="demo-lab",instance="demo-b:8000"
}
```

Khi exporter sẵn sàng, giá trị timestamp UNIX phải khác trước restart:

```promql
changes(
  demo_process_start_time_seconds{
    job="demo-lab",instance="demo-b:8000"
  }[10m]
)
```

Với samples trước và sau restart trong cửa sổ, thường ra **1** (hoặc hơn nếu restart nhiều lần). Nếu tất cả samples cũ đã nằm ngoài window, `changes` không thể chứng minh restart vừa xảy ra.

### Truy vấn Counter reset

```promql
resets(
  demo_events_total{job="demo-lab",instance="demo-b:8000"}[10m]
)
```

Sau restart nếu Counter mới thấp hơn lần cuối trước restart và cả hai samples có mặt trong range, kỳ vọng **≥1**. Nếu chạy restart quá sớm khi Counter cũ thấp, hoặc sau warm-up giá trị mới đã vượt giá trị cũ, **reset có thể không được nhận ra** từ những samples đã scrape. Đó là giới hạn quan sát của Counters, không phải khẳng định không restart.

### Đây không phải cùng một sự cố với target removed

Khi B restart, B vẫn trong `targets.json` và `up` liên tục có sample 0/1. `absent(up{...})` không phải công cụ phát hiện restart. Dùng Counter resets/process-start marker và logs/deployment events.

## 17. `rate` sau Counter reset: dùng đúng phép toán

Counter trong lab được tính:

```text
demo_events_total{replica="a"} ≈ uptime_seconds * 7
demo_events_total{replica="b"} ≈ uptime_seconds * 11
```

Query đúng để cộng throughput:

```promql
sum by (service) (
  rate(demo_events_total{job="demo-lab"}[1m])
)
```

**`rate` trước `sum`** để xử lý Counter resets theo từng source A/B. Khi B tạm down, ngay sau reset hoặc chưa đủ 2 samples, giá trị có thể thiếu/dao động; không kết luận SLA dựa trên một điểm Query API.

### Một phép toán dễ sai

```promql
delta(demo_events_total{job="demo-lab"}[1m])
```

`delta` không phải công cụ chính cho Counter tăng và reset; dùng `rate`/`increase`. `delta` thích hợp cho Gauge thay đổi có dấu. Một biến động âm của Counter sau restart là reset, không phải “hệ thống xử lý -500 requests”.

### Vì sao không `sum` Counter raw trước `rate`?

Nếu B reset về gần 0 trong khi A tăng, `sum(demo_events_total)` có thể che reset của B. Trong production:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Không lấy rate trên series đã aggregate raw Counters qua subquery nếu có các process resets độc lập.

### Chứng cứ song song khi restart

| Tín hiệu | Diễn giải |
| --- | --- |
| `up` 0→1 | Endpoint metrics thất bại rồi phục hồi |
| `demo_process_start_time_seconds` thay đổi | Process mới nếu nguồn instrument đúng |
| `resets(demo_events_total[10m]) > 0` | Numeric Counter giảm theo các samples đã nhận |
| App logs/deployment events | Có thể xác nhận nguyên nhân lifecycle |
| `/api/v1/targets` health/lastScrape/lastError | Trạng thái scrape thực |

Chỉ một trong các tín hiệu trên không đủ để suy restart là nguyên nhân duy nhất. Ví dụ HTTP 503 cũng có thể do auth/config/certificate update.

## 18. Ứng dụng đang chạy nhưng metrics chưa sẵn sàng: đưa alert về đúng nghĩa

Ở môi trường production, exporter HTTP có thể:

- Trả `503` trong giai đoạn warm-up JVM hoặc load cấu hình.
- Trả `401/403` vì token/RBAC sai sau rotation.
- Trả `404` do path `/actuator/prometheus` đổi.
- Timeout do CPU/GC pressure.
- Trả 200 nhưng payload invalid/openmetrics format lỗi.
- Trả 200 và metric set thay đổi do feature flags.

Tất cả có thể tạo `up=0` hoặc missing series, nhưng **đường xử lý khác nhau**.

### Alert theo giai đoạn startup

`up == 0 for:15s` trong lab có thể firing khi app B khởi động bình thường vì delay 20s. Production thường đặt `for` dựa trên SLO monitoring, startup readiness, deployment suppression và scrape interval để tránh alert noise; tuy nhiên không dùng suppression vô hạn khiến app chết nhiều giờ vẫn “pending”.

### Nếu source thật có probe khác

Có thể dùng `blackbox_exporter` hoặc endpoint health được quan sát bởi hệ độc lập để có tín hiệu **network/service availability** tách biệt. Nhưng probe `/healthz` 200 cũng không chứng minh `/metrics` 200; kết hợp các tín hiệu thay vì thay thế.

### Tình huống áp dụng với Kubernetes

Pod có thể ở trạng thái Running nhưng NotReady; Service discovery có thể vẫn liệt kê hoặc lọc target tùy ServiceMonitor/PodMonitor/relabel policy. Không suy rằng `Pod Running` luôn đồng nghĩa với Prometheus target active. Hãy xem **actual targets API**, scrape health và discovery rules của môi trường cụ thể.

## 19. Scenario 3A — Metric biến mất trong khi target vẫn UP

Sau khi B đã trở lại UP và queue=3, tạo file mode **omit** bên trong container B:

```bash
docker compose exec demo-b sh -c 'printf omit > /tmp/demo-queue-mode'
```

Script Python đọc file mode mỗi lần xuất metrics. Nó **không restart** và tiếp tục trả HTTP 200; chỉ **không xuất** family `demo_queue_depth`. Counter và process-start gauge vẫn được phát.

### Xác minh raw exposition

```bash
docker compose exec demo-b python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

Kỳ vọng các dòng `demo_events_total` và `demo_process_start_time_seconds` còn, còn `demo_queue_depth` **không xuất hiện**. Cần phân biệt raw output và Prometheus view; sau khi nguồn ngừng phát, Prometheus phải đợi scrape thành công tiếp theo mới đánh dấu stale cho series cũ.

### PromQL và các Alerts

```promql
up{job="demo-lab",instance="demo-b:8000"}
```

Kỳ vọng **1**.

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
```

Kỳ vọng **empty** sau stale marker.

```promql
absent(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})
```

Kỳ vọng 1 sau khi instant series B vắng. `DemoQueueMetricMissingWhileUp` có thể Firing sau 15s; `DemoTargetScrapeFailed` không Firing vì target vẫn up.

### Kiểm tra một công thức không nhận false positive khi Gauge=0

```promql
(up{job="demo-lab"} == 1)
unless on(job, instance)
demo_queue_depth{job="demo-lab"}
```

Nó trả series `up` của B khi B UP mà không có matching queue series. **Nó không xét queue value**; nếu queue=0 nhưng metric hiện diện, B bị loại khỏi kết quả, đúng như mong muốn.

## 20. Scenario 3B — Gauge bằng 0: không phải missing data

Đổi mode từ omit sang zero:

```bash
docker compose exec demo-b sh -c 'printf zero > /tmp/demo-queue-mode'
```

Sau scrape tiếp theo:

```promql
demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
```

Kỳ vọng **một sample có giá trị 0**, không phải empty vector.

```promql
absent(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})
```

Kỳ vọng **empty**, bởi sample queue tồn tại dù value=0. `DemoQueueMetricMissingWhileUp` phải trở về inactive (sau evaluation).

### Khôi phục về baseline Gauge=3

```bash
docker compose exec demo-b sh -c 'rm -f /tmp/demo-queue-mode'
```

Sau scrape, queue B về **3**. Việc tạo/xóa file mode không restart application process, nên `demo_process_start_time_seconds` không đổi và Counter không reset vì hành động này.

## 21. So sánh `absent`, `absent_over_time` và `last_over_time` trên cùng Gauge

Thử ba truy vấn trong khi mode B = omit:

```promql
absent(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}
)
```

```promql
absent_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[2m]
)
```

```promql
last_over_time(
  demo_queue_depth{job="demo-lab",instance="demo-b:8000"}[5m]
)
```

### Vì sao ba kết quả có thể khác nhau?

- Sau stale marker, `absent(metric)` có thể trả 1 **ngay cả khi** có samples cũ ở 1–2 phút trước.
- `absent_over_time(metric[2m])` **chưa trả 1** cho tới khi window 2 phút hoàn toàn không chứa samples thật.
- `last_over_time(metric[5m])` có thể vẫn trả 3 dù metric đã ngừng xuất — nó trả **last observed sample within range**, không phải giá trị current.

Đây không phải bất nhất của Prometheus; ba biểu thức hỏi **ba câu khác nhau** về dữ liệu.

### Một vấn đề nghiêm trọng với `rate` trên Counter thưa

Khi một Counter tạm ngừng xuất và sau đó reappear, `rate(counter[5m])` có thể vẫn tính trên samples cũ nếu range đủ samples, rồi trở lại sau phục hồi; khoảng trống quan sát không được “bù events thật” bằng phép nội suy khi không biết source đã làm gì trong gap. Đối với alert SLO, phải kiểm tra **source coverage** độc lập với rate số học.

## 22. Scenario 4 — Gỡ target khỏi `file_sd`: không còn series `up`

Trước scenario này, đảm bảo B đang chạy và queue đã phục hồi về 3. Giữ nguyên container B; chỉ thay danh sách targets trong `config/targets.json` để mô phỏng một target **không còn được discovery**.

### Bản JSON chỉ chứa A

Trong thư mục lab, ghi file tạm rồi rename:

```bash
cat > config/targets.next.json.tmp <<'JSON'
[
  {
    "targets": ["demo-a:8000"],
    "labels": {"service": "checkout", "environment": "lab"}
  }
]
JSON
mv config/targets.next.json.tmp config/targets.json
```

`file_sd` hỗ trợ JSON/YAML và theo dõi thay đổi tệp, fallback refresh mỗi 5s. Việc ghi tạm + rename giúp giảm khả năng Prometheus đọc **JSON chưa hoàn chỉnh**. Trên Windows/PowerShell hoặc file system mount khác, thao tác rename có thể phải điều chỉnh theo OS, nhưng luôn giữ file JSON hợp lệ.

### Quan sát discovery và query

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets'
```

Kỳ vọng B không còn trong **active targets** sau khi file SD cập nhật. Các dropped target metadata nếu có là khái niệm khác; một target bị xóa khỏi config file không còn là target đang scrape.

```promql
up{job="demo-lab",instance="demo-b:8000"}
```

Sau stale handling, **empty vector**, khác tình huống stop B là `up=0`.

```promql
up{job="demo-lab",instance="demo-b:8000"} == 0
```

**Empty**, nên một alert chỉ dựa `up==0` sẽ bỏ sót tình huống này.

```promql
absent(up{job="demo-lab",instance="demo-b:8000"})
```

Trả **1** khi không có matching up series. Alert `DemoExpectedTargetMissing` có thể Firing sau `for: 15s`, còn `DemoTargetScrapeFailed` không firing cho B vì không có up=0.

### Vì sao việc gỡ target có thể che incident?

Một kỹ sư “chữa dashboard đỏ” bằng cách xóa endpoint đang down khỏi discovery. Khi đó `up==0` alert biến mất, và sum/avg SLIs chỉ dựa trên các replicas còn được scrape. **Không có dữ liệu không phải hiệu năng cải thiện.** Production cần expected inventory từ Kubernetes Deployment, service registry, inventory/CMDB hoặc release state và một alert đối chiếu observed/expected targets.

## 23. Khôi phục `file_sd` và xác minh đầy đủ nguồn

Để thêm B lại vào config, ghi file baseline (cũng dùng temp + rename):

```bash
cat > config/targets.next.json.tmp <<'JSON'
[
  {
    "targets": ["demo-a:8000", "demo-b:8000"],
    "labels": {"service": "checkout", "environment": "lab"}
  }
]
JSON
mv config/targets.next.json.tmp config/targets.json
```

Sau file SD update và scrape:

```promql
up{job="demo-lab"}
```

Kỳ vọng 2 series bằng 1. `DemoExpectedTargetMissing` không firing, `DemoTargetScrapeFailed` không firing.

```promql
demo_queue_depth{job="demo-lab"}
```

Kỳ vọng 2 series bằng 3 (nếu B mode đã restore).

### Phân biệt “target lại xuất hiện” và “metric đã hồi phục”

Có thể target B lại trong discovery và `up=1` nhưng Gauge vẫn absent nếu file mode còn `omit`. Vì vậy **restore target list không đủ**; phải kiểm tra metric contract (queue hiện diện) và source availability. Nếu exporter code/version vừa đổi, có thể mất tên metric, đổi labels hoặc gắn metric relabel drop trong cùng thời gian.

### Test đầy đủ sau phục hồi

```promql
count(up{job="demo-lab"})
```

Kỳ vọng 2.

```promql
sum(up{job="demo-lab"})
```

Kỳ vọng 2 (khi cả hai UP). **Nhưng** khi B down mà vẫn discovered, sum=1; khi B removed, sum=1 — chỉ riêng sum không thể phân biệt. Cần kết hợp count/inventory và explicit absence check.

## 24. Ma trận tổng hợp so sánh mọi lỗi

| Query/tín hiệu | B DOWN vẫn discovered | B STARTUP 503 | B omit queue, UP | B zero queue | B REMOVED |
| --- | --- | --- | --- | --- | --- |
| `up{instance="demo-b:8000"}` | 0 | 0 tạm, rồi 1 | 1 | 1 | Absent |
| `up==0` | Có row B | Có row B tạm | Không | Không | Không |
| `absent(up{...B...})` | Empty | Empty | Empty | Empty | 1 |
| `demo_queue_depth B` | Absent sau stale | Absent rồi về 3 | Absent | 0 | Absent |
| `absent(queue B)` | 1 | 1 tạm | 1 | Empty | 1 |
| `last_over_time(queue B[5m])` | Có thể 3 | Có thể 3 | Có thể 3 | 0 khi có sample mới | Có thể 3 |
| `resets(events B[10m])` | Không nhất thiết | Có thể ≥1 khi restart | Thường 0 | Thường 0 | Còn lịch sử trong window |
| `process_start_time` | Absent/stale | Mới khi ready | Không đổi | Không đổi | Absent/stale |
| Down alert | Có thể firing | Có thể firing | Không | Không | Không |
| Expected target missing alert | Không | Không | Không | Không | Có thể firing |
| Queue metric missing while UP alert | Không | Không trong 503 | Có thể firing | Không | Không |

**Lưu ý:** ô `absent(queue B)=1` của DOWN/STARTUP/REMOVED áp dụng **sau stale handling**. Trong khoảng cực ngắn giữa thao tác và lần scrape tiếp theo, instant sample cũ vẫn có thể nhìn thấy. Matrix này mô tả **steady-state sau cập nhật quan sát**, không phải tại đúng mili-giây đổi trạng thái.

## 25. Query API: lưu bằng chứng thay vì chỉ chụp màn hình

Prometheus HTTP API hỗ trợ `GET /api/v1/query` và `GET /api/v1/query_range`. Với PromQL có dấu ngoặc, dấu bằng, nhãn hoặc ký tự đặc biệt, dùng `curl -G --data-urlencode` để tránh lỗi escaping:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="demo-lab",instance="demo-b:8000"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

```bash
curl -fsSG \
  --data-urlencode 'query=absent(up{job="demo-lab",instance="demo-b:8000"})' \
  'http://127.0.0.1:9090/api/v1/query'
```

```bash
curl -fsSG \
  --data-urlencode 'query=last_over_time(demo_queue_depth{instance="demo-b:8000"}[5m])' \
  'http://127.0.0.1:9090/api/v1/query'
```

### Đọc response đúng

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Đây là mẫu minh họa khi query **không khớp series ở evaluation instant**. `status="success"` chỉ cho biết PromQL request chạy được; `result=[]` **không phải** giá trị 0, không chứng minh target khỏe, cũng không chứng minh query sai syntax. Khi `up=0`, `result` thường có một sample với value `"0"`; khi `absent(up)` true, result chứa sample value `"1"`.

### Lưu timestamp của từng phép đo

Query API trả sample timestamp theo Unix seconds và value thường là **string**; khi so giữa các thời điểm, ghi cả `time`/`start/end/step` và labels:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="demo-lab"}' \
  --data-urlencode 'start=2026-12-06T09:00:00Z' \
  --data-urlencode 'end=2026-12-06T09:05:00Z' \
  --data-urlencode 'step=5s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

Các timestamps ISO trên là **ví dụ cố định**, không trùng thời gian lab thực tế thì response có thể empty. Khi thực hành, thay chúng bằng mốc UTC quanh thời điểm bạn vừa fault-inject; tránh so query hiện tại với range query ở ngày khác.

### Các API bổ trợ

```text
GET /api/v1/targets
GET /api/v1/rules
GET /api/v1/alerts
GET /api/v1/status/config
GET /api/v1/status/buildinfo
```

`/targets` giúp biết target B còn active hay đã removed; `/rules` cho biết rule groups có được nạp và đang evaluate; `/alerts` cho thấy pending/firing; `/status/config` cho biết scrape config đang chạy, nhưng **file SD contents thay đổi không nhất thiết được phản ánh như một bản sao targets.json trong status/config**. Dùng `/targets` để kiểm tra active discovered targets.

## 26. Thiết kế deterministic tests cho alerting rules

Docker lab cần thời gian, lịch scrape và thời điểm fault injection; kết quả runtime có thể lệch vài giây. `promtool test rules` cho phép kiểm tra với **series giả theo mốc thời gian cố định**, thích hợp CI cho nghĩa của alerts.

### Quy ước fixture

- `evaluation_interval: 1m` trong test file; mỗi sample cách 1 phút.
- `'1x3'` nghĩa bốn samples bằng 1 tại 0m,1m,2m,3m.
- `'0x7'` nghĩa tám samples bằng 0 tại các bước tiếp theo.
- `stale` mô phỏng marker series thôi hiện hành.
- `_` và `_xN` mô phỏng sample không tồn tại ở một/một số bước.
- `'0+15x5'` nghĩa sáu samples 0,15,30,45,60,75.
- `eval_time: 10m` lấy kết quả rule tại phút 10.

**Đừng nhầm** `stale` với một sample numeric `0`. Chúng dẫn đến kết quả `absent` và `up==0` khác nhau.

### Các asserts cần có

| Case | `up` input | Gauge input | Expected alert |
| --- | --- | --- | --- |
| Target DOWN | 1→0 | Stale sau failure | `DemoTargetScrapeFailed` |
| Target REMOVED | 1→stale→missing | Không quan trọng | `DemoExpectedTargetMissing` |
| Metric OMITTED | `up=1` | 3→stale→missing | `DemoQueueMetricMissingWhileUp` |
| Queue ZERO | `up=1` | Gauge=0 | Không có missing alert |
| Counter RESET | `up=1` | Queue bình thường | `DemoCounterResetObserved` + `resets=1` |

### Mục tiêu kiểm thử negative

Một unit test chỉ xác minh “không có alerts” trên đầu vào **toàn bộ series rỗng** có thể vô tình PASS dù quy tắc sai. Mỗi group nên có **positive assertion**: ví dụ khi target DOWN thì Down alert phải có nhãn/annotation cụ thể, khi metric OMITTED thì missing metric alert phải firing, khi REMOVED thì expected-target alert phải firing. Với ZERO, kiểm tra thêm query có sample giá trị 0 để chắc metric tồn tại thật.

## 27. Tạo `scenarios.test.yml` — test target DOWN

Tạo `config/scenarios.test.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules.yml

evaluation_interval: 1m

tests:
  - name: still-discovered-but-scrape-failed
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x3 0x7'
      - series: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        values: '3x3 stale _x6'
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts:
          - exp_labels:
              job: demo-lab
              instance: demo-b:8000
              severity: warning
              scenario: scrape-failure
            exp_annotations:
              summary: "Scrape failed for demo-b:8000"
      - eval_time: 10m
        alertname: DemoExpectedTargetMissing
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts: []
    promql_expr_test:
      - expr: 'up{job="demo-lab",instance="demo-b:8000"}'
        eval_time: 10m
        exp_samples:
          - labels: 'up{job="demo-lab",instance="demo-b:8000"}'
            value: 0
```

### Vì sao test này PASS theo nghĩa logic?

`up` tồn tại bằng 0 sau phút 4, nên `DemoTargetScrapeFailed` có thể firing. `DemoExpectedTargetMissing` không có lý do kích hoạt vì `up` series vẫn **tồn tại**, chỉ có value zero. `DemoQueueMetricMissingWhileUp` không firing vì target không UP.

Tệp mới chỉ có **một test group**; các mục tiếp theo hướng dẫn **append thêm items dưới khóa `tests:` duy nhất**. Không khai báo `rule_files` và `tests` lần thứ hai trong cùng file.

## 28. Thêm test metric OMITTED khi target vẫn UP

Nối item sau dưới `tests:`, cùng indentation với group trước:

```yaml
  - name: mandatory-queue-metric-omitted
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x10'
      - series: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        values: '3x3 stale _x6'
      - series: 'demo_events_total{job="demo-lab",instance="demo-b:8000"}'
        values: '0+11x10'
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts:
          - exp_labels:
              job: demo-lab
              instance: demo-b:8000
              severity: warning
              scenario: missing-metric
            exp_annotations:
              summary: "Queue metric missing for demo-b:8000"
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoExpectedTargetMissing
        exp_alerts: []
    promql_expr_test:
      - expr: 'absent(demo_queue_depth{job="demo-lab",instance="demo-b:8000"})'
        eval_time: 10m
        exp_samples:
          - labels: '{job="demo-lab",instance="demo-b:8000"}'
            value: 1
```

**Hành vi chủ đích:** `up` bằng 1 xuyên suốt test, queue từng là 3 nhưng trở thành stale sau phút 4. Tại phút 10, queue instant selector không match, `absent` trả 1, missing-metric alert Firing. Như vậy unit test không nhầm mất metric với scrape failure.

### Vì sao phải test alert chứ không chỉ expression?

PromQL expression có thể trả đúng nhưng rule `for`, labels hoặc annotations sai. `promtool alert_rule_test` đối chiếu cả firing instances và metadata. Sau này nếu thay routing labels/severity, tests phải thay theo spec được phê duyệt, không xóa assertions chỉ để CI xanh.

## 29. Thêm test target REMOVED khỏi discovery

Nối group tiếp:

```yaml
  - name: expected-target-removed-from-discovery
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x3 stale _x6'
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoExpectedTargetMissing
        exp_alerts:
          - exp_labels:
              job: demo-lab
              instance: demo-b:8000
              severity: critical
              scenario: discovery-absent
            exp_annotations:
              summary: "Expected demo-b target is missing"
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts: []
    promql_expr_test:
      - expr: 'absent(up{job="demo-lab",instance="demo-b:8000"})'
        eval_time: 10m
        exp_samples:
          - labels: '{job="demo-lab",instance="demo-b:8000"}'
            value: 1
```

**Điểm then chốt:** stale marker khiến `up` B biến mất khỏi instant vector. `up==0` không có matching sample; nếu chỉ có Down alert, việc xóa B khỏi discovery sẽ **làm alert down biến mất**, tạo trạng thái xanh giả. `DemoExpectedTargetMissing` giải quyết điều đó cho **một target expected cố định trong lab**.

## 30. Thêm test queue ZERO không tạo false missing alert

Một Gauge bằng zero có nghĩa queue trống, **không** có nghĩa metric bị mất.

```yaml
  - name: zero-is-a-present-measurement
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x10'
      - series: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        values: '0x10'
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoExpectedTargetMissing
        exp_alerts: []
    promql_expr_test:
      - expr: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        eval_time: 10m
        exp_samples:
          - labels: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
            value: 0
```

### Vì sao test “empty expected alerts” này không vô nghĩa?

Vì đồng thời có **positive PromQL assertion** cho Gauge sample bằng 0. Điều đó ngăn tình huống file input trống mà test không alert vẫn PASS. Test chứng minh **zero vẫn là sample hiện diện** và set operator `unless` phải loại B khỏi missing-metric alert.

## 31. Thêm test Counter reset và chứng cứ số học

Nối group cuối:

```yaml
  - name: counter-reset-after-process-restart
    interval: 1m
    input_series:
      - series: 'up{job="demo-lab",instance="demo-b:8000"}'
        values: '1x10'
      - series: 'demo_queue_depth{job="demo-lab",instance="demo-b:8000"}'
        values: '3x10'
      - series: 'demo_events_total{job="demo-lab",instance="demo-b:8000"}'
        values: '0+15x5 0+15x4'
    promql_expr_test:
      - expr: 'resets(demo_events_total{job="demo-lab",instance="demo-b:8000"}[5m])'
        eval_time: 10m
        exp_samples:
          - labels: '{job="demo-lab",instance="demo-b:8000"}'
            value: 1
    alert_rule_test:
      - eval_time: 10m
        alertname: DemoCounterResetObserved
        exp_alerts:
          - exp_labels:
              job: demo-lab
              instance: demo-b:8000
              severity: info
              scenario: restart
            exp_annotations:
              summary: "Counter reset observed on demo-b:8000"
      - eval_time: 10m
        alertname: DemoTargetScrapeFailed
        exp_alerts: []
      - eval_time: 10m
        alertname: DemoQueueMetricMissingWhileUp
        exp_alerts: []
```

### Diễn giải values

`'0+15x5'` tạo `0,15,30,45,60,75` từ 0m tới 5m. Đoạn `'0+15x4'` tiếp tục từ phút 6 với `0,15,30,45,60`. Sự giảm `75→0` ở phút 6 được `resets` nhìn thấy trong window `[5m]` tại phút 10. Query trả **1 reset**. Đó là một numerical fixture, không tự chứng minh process restart nếu không có process-start marker/logs.

### Vì sao không test Counter bằng `delta`?

`delta` trên Counter có thể ra số âm quanh reset và không diễn giải đúng tổng events thực. `rate`/`increase` xử lý Counter reset, `resets` là công cụ đếm reset theo sample behavior. Với nhiều independent sources, áp `rate` theo source trước `sum`.

## 32. Chạy unit tests và giải quyết khi test FAIL

File `config/scenarios.test.yml` hoàn chỉnh phải có **một** `rule_files`, **một** `evaluation_interval` và **năm test groups** theo thứ tự ở các mục 27–31. Vì Compose mount `./config:/etc/prometheus:ro`, chạy:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/scenarios.test.yml
```

### Kết quả kỳ vọng

Nếu version và cấu hình phù hợp, `promtool` báo các group PASS. Không có một “số điểm” riêng ngoài việc các assertions đều đúng. **Đây là tài liệu thực hành**; người viết chưa thực thi lệnh nên không khẳng định đã có output PASS trên runtime.

### Nhánh xử lý FAIL

| Dấu hiệu FAIL | Kiểm tra |
| --- | --- |
| YAML parse error | `tests:` bị khai báo hai lần, indentation, quoted strings |
| Unexpected labels | Label do expr `absent`/`up` tạo ra, labels rule thêm vào, annotation templates |
| Alert chưa Firing | `for` và evaluation time; input series có thật sự giữ condition true? |
| Zero test ra missing | Gauge input có `0x10` hay accidentally dùng `_x10` |
| Removed target test không có absent | `up` có stale marker đúng vị trí? Selector exact matchers? |
| Reset count khác 1 | Values notation, reset ở mốc phút 6, range `[5m]` |
| Runtime lab khác unit tests | Scrape jitter/503/startup timing; unit time series là deterministic |
| Tool không hỗ trợ syntax | Dùng `promtool` đúng version server và tài liệu unit_testing_rules tương ứng |

**Không sửa expected outputs chỉ để test xanh.** Nếu thực tế và fixture sai khác, phải giải thích version, interpolation, series labels, evaluation time hoặc lỗi logic, rồi cập nhật spec/test có chủ đích.

### Một hạn chế lớn của test engine

`promtool test rules` mô phỏng **series data** và rule evaluation; nó không giả lập Docker network, HTTP 503, file watcher, TLS auth hoặc source lifecycle thật. Do đó **unit tests và live fault-injection lab bổ sung cho nhau**, không thay thế được nhau.

## 33. Dashboard Grafana: phân tách trạng thái nguồn với số liệu nghiệp vụ

Sau khi đã hiểu Query API, người học có thể tích hợp Prometheus datasource vào Grafana tùy chọn. Không bắt buộc chạy thêm Grafana container để hoàn thành lab; các panels sau có thể xem trực tiếp trong Prometheus UI.

| Panel | PromQL / nguồn | Tại sao cần |
| --- | --- | --- |
| Targets active | `count(up{job="demo-lab"})` | B removed: số targets từ 2 xuống 1 |
| Targets UP | `sum(up{job="demo-lab"})` | 2→1 khi B down **hoặc removed**, không phân biệt |
| Per-instance UP | `up{job="demo-lab"}` | Nhận diện instance `up=0` vs series biến mất |
| Expected B absent | `absent(up{job="demo-lab",instance="demo-b:8000"})` | Chặn silent discovery removal |
| Queue depth | `demo_queue_depth{job="demo-lab"}` | Phân biệt 0, 3, absent |
| Queue missing while UP | `(up{job="demo-lab"}==1) unless on(job,instance) demo_queue_depth{job="demo-lab"}` | Phát hiện mất metric trên target khỏe |
| Last observed queue | `last_over_time(demo_queue_depth{job="demo-lab"}[5m])` | Dữ liệu **lịch sử**, không phải current |
| Events/s per instance | `rate(demo_events_total{job="demo-lab"}[1m])` | So với Counter reset/gaps |
| Counter resets | `resets(demo_events_total{job="demo-lab"}[10m])` | Đối chiếu process restarts |
| Process start | `demo_process_start_time_seconds{job="demo-lab"}` | Có data khi exporter xuất |
| Alert states | `/api/v1/alerts` hoặc Grafana Alerting | Pending/Firing/Resolved |

### Không đổi No data thành zero mặc định

Grafana có thể cho phép `null as zero` hoặc `connect null values`. Với `demo_queue_depth`, làm vậy tạo một đường bằng 0 khi exporter ngừng xuất, khiến on-call nghĩ backlog đã hết. Khi theo dõi sức khỏe telemetry, hãy hiển thị **No data** rõ ràng cùng `up` và inventory, thay vì lấp số giả.

### Query step không phải sample frequency

Một panel step 1s không tạo samples scrape mỗi giây nếu Prometheus scrape 5s. Query engine có thể dùng sample gần nhất trong lookback giữa các scrape, nhưng không tạo observation mới. Khi so Grafana với Prometheus UI, ghi `scrape_interval, evaluation_interval, query_range step, time range, datasource/backend, labels`.

### Alerting ở đâu?

Lab có Prometheus alerting rules, không cấu hình Grafana-managed alerts/Alertmanager receiver. Khi chuyển qua Grafana Alerting production, phải xét no-data handling, evaluation policy, rule ownership và notification routing; đừng vô tình page đôi với alerts của Prometheus.

## 34. Thiết kế cảnh báo production không bị “mất target là hết đỏ”

### A. Down alert chỉ đánh giá targets còn active

```promql
up{job="checkout"} == 0
```

Khi target rơi khỏi service discovery, biểu thức này không có sample của target đã removed. Cần một nguồn **expected endpoints/replica count** độc lập như Kubernetes desired replicas, service registry, inventory/CMDB hoặc controller đáng tin cậy.

### B. So observed UP với expected replicas

Giả sử inventory cung cấp:

```text
service_expected_replicas{service="checkout"} 4
```

Dùng:

```promql
sum by (service) (
  up{job="checkout"}
)
<
on (service)
service_expected_replicas{service="checkout"}
```

Đây là kiểm tra **scrape-success coverage**. Nếu `service_expected_replicas` itself missing, expression có thể empty chứ không firing; inventory phải được giám sát độc lập. Biểu thức này có thể thấy “thiếu một replica” dù target vẫn hiện nhưng `up=0`.

### C. Count active target để phân biệt discovery coverage

```promql
count by (service) (
  up{job="checkout"}
)
<
on (service)
service_expected_replicas{service="checkout"}
```

`count` đếm cả up=0, nên chỉ báo số **discovered targets** thấp hơn expected. Khi **không có bất kỳ target nào**, `count by(service)` trả empty; so sánh cũng có thể empty. Một cách inventory-anchored để bắt missing-all:

```promql
service_expected_replicas{service="checkout"}
unless on (service)
count by (service) (
  up{job="checkout"}
)
```

Hai phép kiểm bổ sung nhau. Chúng không tự sửa được inventory missing; giám sát nguồn inventory cũng là bắt buộc.

### D. Mandatory metric khác event-driven metric

```promql
(up{job="checkout"} == 1)
unless on (job, instance)
checkout_queue_depth{job="checkout"}
```

Chỉ dùng khi Gauge queue **phải xuất ở mọi scrape thành công**, kể cả khi bằng 0. Với metric chỉ emit lúc có error, absence có thể là thiết kế chứ không nhất thiết hỏng telemetry. Nếu cần đo zero errors, khởi tạo Counter series theo tập error categories hữu hạn hoặc có explicit health instrumentation.

### E. Counter reset không tự là incident

`resets` có thể tăng do rolling deployments hợp lệ, process crash hoặc Counter producer bug. Kết hợp process-start gauge, deployment timeline, pod restart reason và traffic context. Một lần reset trong maintenance window không nhất thiết cần page; một crash loop liên tiếp lại có thể cần alert riêng.

### F. Alert không “xanh” khi process monitoring đã chết

Prometheus có thể tự scrape, nhưng nếu chính Prometheus process chết, các self-metrics sẽ không còn phát alert. Với production quan trọng, dùng external/HA monitoring, kiểm tra remote storage partial responses và expected sources độc lập. Một dashboard trở thành no-data không phải một hệ thống khỏe.
## 35. Những nguyên nhân ngoài lab dễ tạo biểu đồ thiếu dữ liệu

| Dấu hiệu | Nguyên nhân có thể | Xác minh và cách xử lý |
| --- | --- | --- |
| `up=0`, connection refused | Exporter process down/port sai | Container/Pod logs, target port |
| `up=0`, HTTP 503 | Metrics chưa ready hoặc overload | Startup/readiness logs, `/metrics` |
| `up=0`, HTTP 401/403 | Token/RBAC sai | Scrape authorization/TLS config |
| `up=0`, HTTP 404 | Metrics path đổi | `metrics_path`, endpoint thật |
| `up=0`, timeout | CPU/GC/network | `scrape_timeout`, duration, CPU |
| `up=0`, sample limit exceeded | `sample_limit` quá thấp | Config và `scrape_samples_*` |
| `up=1`, chỉ một metric absent | SDK đổi tên, conditional export | Raw `/metrics`, registry/flags |
| `up=1`, Gauge=0 | Giá trị thật bằng zero | Query series presence |
| `up` series biến mất | SD removed/relabel drop target | `/targets`, file SD/K8s SD |
| `up=1` nhưng p95 rỗng | Bucket thiếu, range thiếu samples | Raw bucket `le`, count, window |
| `rate` tụt sau restart | Reset và thiếu samples | `resets`, start time, range |
| Local Query API OK, remote empty | Remote-write lag/partial data | Receiver/backend/tenant |
| Metric labels đổi sau deploy | Old series stale, new identity | Raw labelsets và release diff |
| Pod Running nhưng `up=0` | Metrics endpoint chưa ready | `/metrics` vs `/healthz` |
| Prometheus OOM | Self-monitor mất | External/HA monitoring |
| Last observed value tồn tại rất lâu | Lookback/explicit timestamps | Query timestamp, stale settings |

### Metric relabel có thể bỏ chỉ một family

Ví dụ một cấu hình lỗi:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: '^demo_queue_depth$'
    action: drop
```

Prometheus vẫn `up=1`; exporter vẫn phát Gauge từ raw `/metrics`, nhưng local TSDB không ingest nó. Đây **không** phải lỗi Python exporter. So raw endpoint, `scrape_samples_scraped`/`scrape_samples_post_metric_relabeling`, active config và Query API.

### Service discovery cũng có thể lọc sai

Một relabel `action: keep` với regex không khớp `__meta_kubernetes_namespace` hoặc target address có thể khiến target **bị loại khỏi activeTargets**, giống file SD xóa B. Trong production, xem service discovery/relabel debug và expected inventory, không chỉ `up==0`.

### Remote backend có thể trả partial results

Hai Prometheus HA replicas hoặc Thanos/Mimir có thể thấy targets ở những thời điểm khác nhau. Load-balanced query/long-term store với partial response có thể làm `sum(rate())` thấp giả. Đọc warnings/info, external labels, replica dedup/tenant/receive path và source coverage trước khi kết luận lượng traffic giảm.

## 36. Hậu quả của missing data đối với TSDB, PromQL và SLO

### A. Stale không xóa lịch sử

Stale marker làm instant query không xem sample cũ như current, nhưng chunks/blocks lịch sử còn đến retention. Range queries có thể truy lại dữ liệu trước incident. `/api/v1/series` vẫn có thể liệt kê một labelset từng tồn tại trong khoảng thời gian, **không** chứng minh target đang UP.

### B. Counter sparse có thể làm `rate` empty

Một Counter chỉ phát khi error xảy ra và chưa có đủ samples trong window có thể khiến `rate(counter[5m])` empty. Nếu số lỗi có thể bằng zero, tốt hơn khởi tạo Counters theo các error categories hữu hạn hoặc dùng explicit status gauge; không ép absence thành zero tràn lan.

### C. Mất replica có thể làm tổng traffic “cải thiện” giả

Trong lab A≈7 events/s và B≈11 events/s. Khi B down hoặc removed, sau khi old samples rời window, `sum(rate(demo_events_total[1m]))` chỉ còn khoảng **7 events/s**, giảm từ ~18/s. Đó có thể là **mất dữ liệu quan sát**, không phải tải thực của service tự nhiên giảm. Một fleet p95 cũng có thể giảm giả khi replica chậm bị thiếu; phải đo coverage cùng KPI.

### D. Xóa distinguishing labels gây collision

Nếu xóa `instance`/`replica` của các Counter sources có cùng metric name/labels, series identity có thể collision. `labeldrop` không phải phép tổng hợp. Muốn metric service-level, dùng `sum by(service)(rate(counter[5m]))` trên đầy đủ source Counters; không gộp Counters raw trước `rate`.

### E. Retention không sửa exporter missing

Giảm `--storage.tsdb.retention.time` hoặc xóa WAL/TSDB không làm app bắt đầu phát metric đã biến mất. Xóa dữ liệu phá evidence và có thể ảnh hưởng service. Lab giữ volume TSDB khi stop/restore để điều tra stale/history.

### F. `increase` và `rate` đều dựa trên samples thật

```promql
sum by (service) (
  increase(demo_events_total{job="demo-lab"}[5m])
)
```

`increase` trả số tăng ước lượng trên range, có extrapolation nên có thể không phải integer; `rate` trả events/s. Cả hai xử lý Counter resets khi đủ samples nhưng **không phục hồi events của một source hoàn toàn không được scrape**.

### G. Label drift có thể trông như metric biến mất

Nếu SDK đổi `route="/orders/{id}"` thành raw path `route="/orders/123"`, old series stale và các series mới có labels khác; có thể đồng thời tăng cardinality, biến mất dashboard selector và thiếu metric ở route cũ. Xem raw `/metrics`, TSDB labelsets, deployment diff và Head series trước khi dùng zero fallback.

### H. Missing-data windows ảnh hưởng alert rules thế nào?

`for` của một alert cần expression trả matching series liên tục trong thời gian đủ dài; khi expression trở thành empty do missing data, pending state có thể mất và firing alert được giải quyết. Vì vậy một SLO alert chỉ dựa trên `rate(error_total) > threshold` có thể biến mất khi exporter chết — **không phải bằng chứng lỗi ứng dụng đã hết**. Cần một alert source-health độc lập.

## 37. Runbook 12 bước cho on-call: “metric biến mất”

### Bước 1 — Xác định phạm vi

Ghi service, cluster, environment, datasource, metric name, Query API endpoint, time range, labels và người dùng thấy **zero, empty, NaN hay lỗi HTTP**. Không vội thay dashboard.

### Bước 2 — Kiểm tra discovery

Xem `/api/v1/targets` và `up{job,instance}`. Target còn active với `up=0` khác hoàn toàn target không còn active. So expected inventory nếu có.

### Bước 3 — Phân loại scrape

Xem lastScrape/lastError, duration, HTTP status, auth/TLS/path/timeout. `up=0` chỉ xác nhận scrape thất bại; không chứng minh process chết.

### Bước 4 — Kiểm tra raw exporter

Trong mạng/tenant được phép, đọc `/metrics` và TYPE/HELP/labels. Nếu Gauge thiếu ngay ở raw source, điều tra SDK/flags; nếu raw có nhưng TSDB không có, điều tra relabel/ingest.

### Bước 5 — Phân biệt zero và absence

Query Gauge instant theo instance. Sample `0` là quan sát thực; empty vector là thiếu series. Dùng `absent`, tránh Grafana null-to-zero transform mặc định.

### Bước 6 — So current và historical

Đối chiếu instant selector, `last_over_time(metric[5m])`, `absent_over_time(metric[2m])`. Giá trị cũ trong window không bảo đảm current source khỏe.

### Bước 7 — Kiểm tra restart/reset

Xem `resets(counter[10m])`, `changes(process_start_time_seconds[10m])`, deployment/logs. Sau restart cần đủ samples cho rate; không suy từ một data point.

### Bước 8 — Điều tra discovery/relabel config

So file SD, ServiceMonitor/PodMonitor, target `keep/drop` rules, metric relabel và rollout changes. Không xóa target chỉ để làm alert `up==0` biến mất.

### Bước 9 — Kiểm tra partial fleet coverage

So active targets, UP targets, expected replicas. `sum(rate)` và p95 của subset có thể “đẹp giả” khi source bị mất.

### Bước 10 — Contain và khôi phục

Khôi phục exporter, discovery hoặc schema cũ theo change control. Với metrics 503, xử lý readiness/startup; với TLS/auth, sửa quyền/credentials an toàn. Không xóa WAL/TSDB.

### Bước 11 — Xác minh hoàn tất

Không chỉ xem `up=1`: kiểm tra mandatory metric type/labels/value, Counter rate đủ samples, expected target inventory, alerts không firing và dashboard không dùng cached historical value.

### Bước 12 — Ghi incident và ngăn tái diễn

Lưu timeline, scrape interval, stale state, nguyên nhân DOWN/STARTUP/OMITTED/REMOVED/RESET/relabel/remote, ảnh hưởng SLO, khôi phục, owner và negative tests CI.

### Bảng quyết định

| Bằng chứng | Chẩn đoán ưu tiên | Kiểm tra kế |
| --- | --- | --- |
| B active, `up=0` | Scrape failure | LastError/HTTP/logs |
| B active, `up=1`, Gauge absent | Exporter/metric relabel | Raw `/metrics` vs TSDB |
| B active, `up=1`, Gauge 0 | Queue zero thật | Business state nếu cần |
| B inactive, `absent(up B)=1` | Discovery removal | File SD/Kubernetes inventory |
| Process-start mới, Counter reset | Restart hoặc producer bug | Deployment/startup logs |
| `last_over_time` có giá trị, instant empty | History còn, current absent | Staleness/window |
| `up=1` nhưng `rate` empty | Thiếu samples/window | Type/range/scrape |
| Local OK, remote empty | Remote write/query | Backend, warnings, tenant |
| `sum(rate)` giảm khi replica mất | Partial observation | Completeness trước SLO |

## 38. Bài tập thực hành và đáp án

Tất cả bài tập dùng synthetic metrics hoặc tình huống giả lập; không dùng các con số này làm báo cáo production.

### Bài 1 — Ba trạng thái của up

B có `up=1`, sau đó `up=0` rồi `up` absent. Ba trạng thái nói gì?

**Đáp án:** 1 là scrape thành công; 0 là target vẫn nằm trong scope scrape nhưng lần scrape thất bại; absent là không có matching instant series, có thể do target removed, label selector sai hoặc stale handling. Không đồng nhất absent với 0.

### Bài 2 — Dừng container mà không sửa file SD

`docker compose stop demo-b` nhưng `targets.json` vẫn chứa B. `up B` dự kiến thế nào?

**Đáp án:** `up{instance="demo-b:8000"}=0` sau failed scrape vì B vẫn được discovery. `absent(up B)` không trả 1.

### Bài 3 — Scrape fail không chứng minh process chết

Exporter B `/healthz` trả 200 nhưng `/metrics` trả 503. `up B=0` có mâu thuẫn không?

**Đáp án:** Không. `up` theo dõi scrape metrics endpoint, không đo health endpoint hoặc mọi business readiness.

### Bài 4 — Metric mất không thành 0

Sau khi B không xuất `demo_queue_depth`, instant query empty. Vì sao không điền zero?

**Đáp án:** Zero nghĩa queue rỗng thực, empty nghĩa không có telemetry; điền zero che mất exporter/ingestion failure và tạo SLO/alert xanh giả.

### Bài 5 — Gauge bằng 0 hợp lệ

Mode `zero` xuất queue=0 và up=1. `absent(demo_queue_depth{instance="demo-b:8000"})` trả gì?

**Đáp án:** Empty vector vì series tồn tại với sample 0; `absent` kiểm tra sự hiện diện, không xét giá trị.

### Bài 6 — Metric omitted khi target UP

`/metrics` trả 200, Counter và process-start còn nhưng Gauge không có. Alert nào cần firing?

**Đáp án:** `DemoQueueMetricMissingWhileUp` sau `for`, do `up==1 unless on(job,instance) demo_queue_depth`; Down alert không nên firing.

### Bài 7 — Stale vs zero trong promtool

Fixture `values: '1x3 stale _x6'` cho `up` nghĩa gì?

**Đáp án:** Samples bằng 1 tại phút 0..3, marker stale ở phút 4, thiếu samples phút 5..10. Khác `'1x3 0x6'` là có samples zero.

### Bài 8 — absent_over_time phát trễ

Queue vừa bị omitted 30 giây, `absent(queue)` trả 1 nhưng `absent_over_time(queue[2m])` chưa trả 1. Vì sao?

**Đáp án:** Range 2 phút còn các samples trước omission; chỉ trả 1 khi toàn bộ window không còn sample thật.

### Bài 9 — last_over_time vẫn bằng 3

Queue đã absent 1 phút nhưng `last_over_time(queue[5m])` trả 3. Có thể nói queue hiện tại là 3 không?

**Đáp án:** Không, đó là last **historical** sample trong window, không phải trạng thái current.

### Bài 10 — Removed target và Down alert

B bị xóa khỏi file SD nhưng container vẫn chạy. Vì sao `up B == 0` không báo?

**Đáp án:** Không còn active up sample để so với 0. Dùng `absent(up{job="demo-lab",instance="demo-b:8000"})` hoặc inventory expected targets.

### Bài 11 — API success và result rỗng

Query API trả `status="success",resultType="vector",result=[]`. Có nghĩa bằng 0?

**Đáp án:** Không. Query hợp lệ nhưng không có matching instant samples; phân biệt với vector chứa sample `"0"` và với syntax/HTTP error.

### Bài 12 — time()-timestamp(metric) empty

Vì sao `time()-timestamp(demo_queue_depth{instance="demo-b:8000"})` không trả số giây từ lần thấy queue cuối khi series đã stale?

**Đáp án:** `timestamp(metric)` chỉ làm việc trên matching instant series. Nếu input empty thì expression empty. Để xem lịch sử có thể dùng range query theo giới hạn window.

### Bài 13 — Xác minh process restart

Process-start timestamp B thay đổi, Counter giảm. Hai hàm PromQL nào kiểm tra?

**Đáp án:** `changes(demo_process_start_time_seconds[10m])` và `resets(demo_events_total[10m])`, đối chiếu deployment/container logs.

### Bài 14 — resets=0 dù restart thật

Vì sao sau restart `resets(counter[5m])` vẫn có thể trả 0?

**Đáp án:** Nếu thiếu samples trước/sau reset trong window hoặc Counter sau restart đã tăng vượt sample cuối trước restart, không có numeric decrease được quan sát. `resets` không chứng minh mọi lần restart.

### Bài 15 — Counter dùng delta hay rate?

Counter có reset; viết query throughput tổng A+B.

**Đáp án:**

```promql
sum by (service) (
  rate(demo_events_total{job="demo-lab"}[1m])
)
```

`rate` áp trước `sum`, xử lý resets của từng source. `delta` không phù hợp để diễn giải Counter resets.

### Bài 16 — Events per second baseline

A tăng ~7/s và B ~11/s. `sum(rate)` ở baseline có giá trị kỳ vọng?

**Đáp án:** Gần **18 synthetic events/s**. Có thể dao động do làm tròn uptime/scrape jitter/extrapolation.

### Bài 17 — Fleet chỉ còn A

Khi B down lâu, sum rate giảm từ 18 xuống ~7/s. Có thể kết luận traffic thực giảm vì ít khách hơn?

**Đáp án:** Không. Có thể chỉ mất nguồn quan sát của B; phải kiểm tra source completeness và business traffic.

### Bài 18 — count(up) khác sum(up)

Khi B down: `count(up)=2`, `sum(up)=1`. Khi B removed: `count(up)=1`, `sum(up)=1`. Bài học?

**Đáp án:** `sum(up)` không phân biệt down và removed; cần `count(up)`, per-instance up, targets API và expected inventory.

### Bài 19 — Container stopped có phải target removed?

Một kỹ sư dừng container B nhưng file SD vẫn còn B. Họ nói đã mô phỏng discovery removal. Đúng không?

**Đáp án:** Không. Đây là scrape failure, up=0. Discovery removal yêu cầu thay target list hợp lệ để Prometheus không còn target B.

### Bài 20 — Ghi JSON tạm rồi rename

Tại sao bài hướng dẫn ghi `targets.next.json.tmp` rồi rename thành `targets.json`?

**Đáp án:** Giảm nguy cơ file watcher đọc JSON dở dang. Một file SD update phải là target group hợp lệ; luôn giữ baseline để restore.

### Bài 21 — Counter reset fixture notation

Fixture `'0+15x5 0+15x4'` tại interval 1m tạo reset vào phút nào?

**Đáp án:** Phút 0–5 lần lượt 0,15,30,45,60,75; phút 6 bắt đầu 0, nên có numeric decrease 75→0 ở phút 6. `resets(counter[5m])` tại phút 10 có thể trả 1.

### Bài 22 — Alert Down có bắt target removed?

Một alert duy nhất `up == 0`. Target biến mất khỏi discovery và alert không còn firing. Đây là “đã khôi phục” không?

**Đáp án:** Không. Alert thiếu coverage cho target absent. Cần expected-target inventory và `absent(up{...})`/count-of-discovered so expected.

### Bài 23 — Metric-relabel gây missing data

Raw exporter vẫn có `demo_queue_depth`, `up=1`, nhưng Query API không thấy Gauge. Nhánh cần kiểm tra?

**Đáp án:** `metric_relabel_configs`/scrape sample filtering, relabel count, metric name/label transformations và TSDB ingestion. Không mặc định sửa exporter khi raw còn metric đúng.

### Bài 24 — Vì sao sparse Counter làm `rate` empty?

Counter chỉ có một sample trong range `[1m]`. `rate` có thể trả gì?

**Đáp án:** Empty vector vì thiếu tối thiểu hai samples để tính tốc độ. Không ép empty thành 0 throughput mà bỏ qua source readiness.

### Bài 25 — Bị mất cả job khỏi discovery

Một service expected có bốn targets nhưng không còn `up{job="checkout"}` series nào. Vì sao `count by(service)(up) < expected` có thể không firing?

**Đáp án:** Khi không có input series, `count by(service)` có thể trả empty thay vì zero-labeled service. Cần expected-inventory anchored checks/`unless` và alert availability của inventory source.

### Bài 26 — Service p95 đẹp giả khi replica chậm mất

Fleet latency p95 giảm sau khi replica B bị removed, B vốn chậm và xử lý nhiều requests. Có thể coi là performance gain?

**Đáp án:** Không. Quantile chỉ được tính trên **subset còn được scrape**; cần coverage completeness, source counts và data correctness trước kết luận.

### Bài 27 — Có thể dùng last_over_time để đánh giá availability?

`last_over_time(queue[5m])` trả 3 khi exporter down. Có nên đặt alert “queue still healthy” dựa trên kết quả này?

**Đáp án:** Không. Nó là last historical sample, không chứng minh source đang phát metric. Kết hợp `up`/`absent`/inventory.

### Bài 28 — Promtool test cả absent và zero

Vì sao test `exp_alerts: []` cho Gauge zero chưa đủ nếu không kiểm tra có sample zero?

**Đáp án:** Một fixture rỗng hoặc rule không evaluate cũng có thể PASS alert-empty assertion. Positive expression assertion `demo_queue_depth = 0` xác nhận zero là **real sample**.

### Bài 29 — Chẩn đoán app startup 503

Ứng dụng mất 20 giây để sẵn sàng `/metrics` sau restart, scrape 5s và alert down for15s. Alert có thể firing không?

**Đáp án:** Có thể, tùy lịch evaluation/scrape. Đây có thể là expected startup latency; production cần readiness/startup contract và `for` được thiết kế theo risk, không che down vĩnh viễn.

### Bài 30 — Viết runbook hoàn chỉnh

Hãy nêu ít nhất 10 bước khi một dashboard báo “No data” sau rollout.

**Đáp án:** (1) Ghi metric/query/time/source, (2) phân biệt zero/empty/NaN, (3) xem `/targets` và expected inventory, (4) kiểm tra `up=0` vs absent, (5) đọc lastError/HTTP auth/TLS/path/timeout, (6) so raw `/metrics`, (7) kiểm tra relabel/ingest, (8) kiểm tra staleness bằng instant/range queries, (9) kiểm tra process-start và Counter resets, (10) xác minh SLO/traffic source coverage, (11) khôi phục exporter/discovery/schema có kiểm soát, (12) kiểm tra alert/rule/dashboard và đủ samples, (13) ghi timeline/incident evidence, (14) thêm regression fixtures vào CI.

## 39. Checklist thực hành, đánh giá và đưa tri thức vào vận hành

### A. An toàn và chuẩn bị môi trường

- [ ] Docker Engine và Compose V2 hoạt động; host port `127.0.0.1:9090` trống.
- [ ] Lab có thư mục riêng `prometheus-missing-data-lab`, không gắn production volumes.
- [ ] Không có credentials, PII, request IDs thật hoặc thông tin khách hàng trong exporter metrics.
- [ ] Exporter không publish port ra host/network public; Prometheus chỉ bind loopback.
- [ ] Không bật admin, snapshot delete, lifecycle reload hoặc mutation API không cần thiết.
- [ ] File `targets.json` baseline được giữ để có thể phục hồi.
- [ ] `docker compose config` có cấu trúc hợp lệ.
- [ ] `promtool check config` và `check rules` chạy trên đúng image/version của lab.
- [ ] Hai exporter `demo-a`/`demo-b` dùng Python stdlib, không cần tải SDK ngoài.
- [ ] Mọi faults chỉ ảnh hưởng container/file discovery của lab.

### B. Baseline và metric contract

- [ ] Sau warm-up, `up{job="demo-lab"}` trả đúng hai instances bằng 1.
- [ ] `/api/v1/targets` hiển thị A/B là active và UP.
- [ ] `demo_queue_depth` có hai samples bằng 3.
- [ ] `demo_events_total` Counter tăng theo uptime, A≈7/s, B≈11/s.
- [ ] `demo_process_start_time_seconds` phản ánh process start và không đổi trong một process lifetime.
- [ ] Trong `/metrics` có HELP/TYPE đúng cho Counter, Gauge và process-start.
- [ ] `replica` do exporter phát, `job/instance/service` do Prometheus gắn, không gây nhãn collision.
- [ ] `demo_queue_depth` là **mandatory metric** theo contract, kể cả khi queue=0.
- [ ] Source metrics được kiểm tra bằng raw HTTP và PromQL, không chỉ Grafana.
- [ ] Query timestamps và khoảng thời gian quan sát được ghi rõ.

### C. Scenario 1 — target DOWN nhưng vẫn discovered

- [ ] Ghi một snapshot baseline B trước khi stop.
- [ ] `docker compose stop demo-b` dừng đúng exporter trong lab.
- [ ] `targets.json` vẫn chứa B; không sửa discovery ở scenario này.
- [ ] `/targets` vẫn hiển thị B active, health DOWN và lastError.
- [ ] `up{instance="demo-b:8000"}` trở thành 0 sau failed scrape.
- [ ] `absent(up{instance="demo-b:8000"})` **không** trả 1 khi up=0 còn tồn tại.
- [ ] `demo_queue_depth` instant biến mất sau stale marker.
- [ ] `last_over_time(queue[5m])` có thể còn 3; diễn giải là historical.
- [ ] `DemoTargetScrapeFailed` có thể Pending/Firing sau `for`.
- [ ] `DemoExpectedTargetMissing` không firing khi target vẫn active.
- [ ] `DemoQueueMetricMissingWhileUp` không firing khi B up=0.

### D. Scenario 2 — restart và startup 503

- [ ] `docker compose start demo-b` sau stop hoặc `restart` từ trạng thái running.
- [ ] `/healthz` trả 200 khi exporter process lắng nghe.
- [ ] `/metrics` có thể trả 503 trong `STARTUP_DELAY_SECONDS=20`.
- [ ] `up` chuyển 0→1 khi metrics trở lại.
- [ ] `demo_process_start_time_seconds` B khác trước restart.
- [ ] `changes(start_time[10m])` có thể ≥1 nếu samples trước/sau còn trong range.
- [ ] `resets(demo_events_total[10m])` có thể ≥1 nếu Counter decrease được scrape.
- [ ] Hiểu vì sao `resets=0` không chứng minh “chưa restart”.
- [ ] `rate` theo source trước `sum` để không che resets.
- [ ] Không dùng `delta(counter)` để giải thích throughput qua restart.
- [ ] Counter/Gauge source đã có đủ fresh samples trước khi báo baseline phục hồi.
- [ ] Startup alert noise được ghi nhận, không mặc định `up=0` luôn là process crash.

### E. Scenario 3 — OMITTED vs ZERO

- [ ] Trước khi omit, B UP và queue=3.
- [ ] Tạo `/tmp/demo-queue-mode` nội dung `omit` chỉ trong container B.
- [ ] Raw `/metrics` vẫn 200 và còn Counter/start-time, nhưng không có Queue Gauge.
- [ ] `up B=1` trong khi queue instant query empty sau stale.
- [ ] `absent(queue B)=1`.
- [ ] `DemoQueueMetricMissingWhileUp` có thể Firing theo `for`.
- [ ] `DemoTargetScrapeFailed` không firing do up=1.
- [ ] `absent_over_time(queue B[2m])` chỉ trả 1 khi range không còn samples.
- [ ] `last_over_time(queue B[5m])` được hiểu là last sample lịch sử.
- [ ] Chuyển mode sang `zero`, queue instant có sample **0**.
- [ ] `absent(queue B)` empty khi Gauge=0; missing alert trở về inactive.
- [ ] Xóa mode file, Gauge trở lại 3 mà process không restart.
- [ ] Không dùng panel null-to-zero để che mất Gauge thật.

### F. Scenario 4 — target REMOVED khỏi file SD

- [ ] Khôi phục B đang chạy trước khi sửa target list.
- [ ] Viết JSON hợp lệ chỉ còn A bằng temp-file + rename, không cắt ngang file.
- [ ] `file_sd_configs` nhận update, `/targets` không còn B active.
- [ ] `up B` trở thành empty instant sau stale handling, không phải zero.
- [ ] `up B == 0` không có row cho B, chứng minh down alert có khoảng mù.
- [ ] `absent(up B)=1` khi B vắng khỏi active instant set.
- [ ] `DemoExpectedTargetMissing` có thể firing sau `for`.
- [ ] `DemoTargetScrapeFailed` không firing cho một target không tồn tại.
- [ ] `sum(up)` không đủ phân biệt B removed và B down; đã đối chiếu `count(up)`.
- [ ] Khôi phục baseline JSON chứa A/B với temp-file + rename.
- [ ] `/targets` có A/B active và UP; queue metric B vẫn phải hiện diện.
- [ ] Không dùng xóa target khỏi SD làm cách “đưa alert về xanh”.

### G. PromQL, API và staleness semantics

- [ ] Phân biệt `up=1`, `up=0` và empty up.
- [ ] Phân biệt sample Gauge=0 và empty vector.
- [ ] `absent(metric)` đo instant absence, không phải metric value zero.
- [ ] `absent_over_time(metric[2m])` đo **không có samples suốt window**.
- [ ] `last_over_time(metric[5m])` chỉ ra historical sample, không xác nhận current.
- [ ] `timestamp(metric)` trả empty nếu input instant series empty.
- [ ] Stale markers không được hiểu như ordinary NaN business sample.
- [ ] Lookback của explicit-timestamp exporters và missing stale markers được xét theo version.
- [ ] `rate`/`increase` không tái tạo chính xác events bị mất trong scrape gaps.
- [ ] API `result=[]` được hiểu là query hợp lệ không có matching samples, không phải zero.
- [ ] Query API dùng `--data-urlencode` và ghi timestamp/labels/trạng thái.
- [ ] `/targets`, `/rules`, `/alerts` và `/status/config` được dùng đúng phạm vi.

### H. Alert rules và deterministic tests

- [ ] `DemoTargetScrapeFailed` chỉ dùng `up==0`, có `for`.
- [ ] `DemoExpectedTargetMissing` bắt target B bị removed.
- [ ] `DemoQueueMetricMissingWhileUp` bắt queue absent khi up=1.
- [ ] `DemoCounterResetObserved` có `resets` và không đồng nghĩa lỗi app chắc chắn.
- [ ] `promtool test rules` có năm groups DOWN, OMITTED, REMOVED, ZERO, RESET.
- [ ] Fixture `stale` không bị viết thành `0` và `_` không bị hiểu như numeric zero.
- [ ] Test DOWN có positive alert assertion và sample `up=0`.
- [ ] Test OMITTED có positive missing metric alert và `absent(queue)=1`.
- [ ] Test REMOVED có positive expected-target alert và `absent(up)=1`.
- [ ] Test ZERO có positive Gauge sample bằng 0 và không có missing alert.
- [ ] Test RESET có `resets=1` và alert đúng labels/annotations.
- [ ] Unit tests dùng đúng `promtool` version; không đổi expected để che FAIL.
- [ ] Hiểu unit-test fixtures không mô phỏng HTTP 503/network/file watchers thật.

### I. Production và vận hành

- [ ] Có expected targets inventory/controller được monitor độc lập.
- [ ] Source health/metric availability alerts tách khỏi SLO alerts.
- [ ] Mandatory metrics được document; sparse metrics không bị alert nhầm.
- [ ] Không ép zero để biến missing data thành chỉ số khỏe giả.
- [ ] Không coi p95/traffic giảm khi mất replica là performance improvement.
- [ ] Có runbook xử lý 401/403, 404, 503, timeout, relabel, service discovery và remote write.
- [ ] Có app start time, restart/rollout events và Counter reset metrics.
- [ ] Có monitoring khi Prometheus server tự down, không chỉ self-scrape.
- [ ] Có CI regression test cho metric naming/label contract sau SDK upgrades.
- [ ] Có bản ghi before/after với time windows, query API và trạng thái alerts.
- [ ] Không xóa TSDB/WAL hoặc giảm retention như cách sửa mất metric.
- [ ] Tắt lab bằng `docker compose down`, giữ volumes nếu cần điều tra history.

## 40. Nguồn chính thức, nộp kết quả và kết luận thực hành

### Tài liệu Prometheus về dữ liệu thiếu và PromQL

- **Querying Basics — instant/range vector, lookback và staleness:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Query Functions — `absent`, `absent_over_time`, `last_over_time`, `resets`, `changes`, `rate`, `increase`:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Query Operators — set operators `and`/`or`/`unless` và vector matching:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **Metric Types — Counter, Gauge và Histogram semantics:** https://prometheus.io/docs/concepts/metric_types/
- **Data Model — time-series identity và labelset:** https://prometheus.io/docs/concepts/data_model/
- **Jobs and Instances — target labels và `up` semantics:** https://prometheus.io/docs/concepts/jobs_instances/
- **HTTP API — instant/range query, `/targets`, `/rules`, `/alerts`, status config:** https://prometheus.io/docs/prometheus/latest/querying/api/

### Cấu hình, discovery và unit tests

- **Prometheus Configuration — `file_sd_configs`, `metrics_path`, `scrape_interval`/`timeout`, relabeling:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Unit testing for rules — `promtool test rules`, `input_series`, `stale`, `_`, `promql_expr_test`, `alert_rule_test`:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **Alerting rules — `for`, labels, annotations, evaluation:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Recording rules — rule groups, expressions, validation:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Storage — TSDB Head, WAL, retention và dữ liệu lịch sử:** https://prometheus.io/docs/prometheus/latest/storage/
- **Prometheus Security Model — bảo vệ query/admin endpoints:** https://prometheus.io/docs/operating/security/

### Tích hợp Grafana, Kubernetes và ứng dụng

- **Grafana Prometheus datasource:** https://grafana.com/docs/grafana/latest/datasources/prometheus/
- **Grafana Alerting — no-data/error handling:** https://grafana.com/docs/grafana/latest/alerting/
- **Kubernetes probes — liveness/readiness/startup:** https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- **Spring Boot Actuator/Observability:** https://docs.spring.io/spring-boot/reference/actuator/observability.html
- **Docker Compose reference:** https://docs.docker.com/compose/

### Version notes trước khi ứng dụng vào hệ thật

Những ví dụ dùng `prom/prometheus:v3.5.0` và Python stdlib để dễ lặp lại; không khẳng định đây là phiên bản mới nhất hoặc phù hợp triển khai production. Trước khi chạy hệ thật:

1. Xác định Prometheus build bằng `prometheus_build_info` và `/api/v1/status/buildinfo`.
2. Đối chiếu docs/flags của đúng version, nhất là `lookback_delta`, `track_timestamps_staleness`, file SD reload và sample types.
3. Dùng `promtool` tương ứng với server khi kiểm thử rules.
4. Xác minh active `scrape_config`, `/targets`, discovery filters và source inventory.
5. Không suy rằng một metric xuất timestamp tường minh có stale behavior giống mọi exporter không có timestamp.
6. Phân biệt lỗi exporter (raw `/metrics` thiếu) với metric relabel/remote backend (raw có nhưng TSDB không có).
7. Thiết kế `for` và production alert silences phù hợp startup/rollout, không sao chép thẳng ngưỡng 15s của lab.
8. Không dùng `last_over_time` của một Gauge để thay `up`/expected coverage trong SLO availability.

### Mẫu báo cáo cuối của người học

Một báo cáo thực hành tốt có thể dùng bảng sau:

| Scenario | Thời gian fault UTC | Expected status | Observed query/API evidence | Alert state | Restore evidence | PASS/FAIL |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline A/B | ... | Hai `up=1`; queue=3 | Ghi query output + timestamp | Không alerts | Không cần | ... |
| B DOWN | ... | B `up=0`, queue stale | `/targets` + up/last_over_time | Down Pending/Firing | Start B, verify metrics | ... |
| B STARTUP | ... | `/healthz` 200, `/metrics` 503→200 | `up` 0→1, start-time/reset | Down có thể Firing ngắn | B ready, Counter samples | ... |
| B OMIT | ... | `up=1`, queue empty | Raw metrics + `absent(queue)` | Queue missing Firing | Mode normal/queue=3 | ... |
| B ZERO | ... | `up=1`, queue=0 | Raw Gauge 0, absent empty | Missing alert không Firing | Mode normal/queue=3 | ... |
| B REMOVED | ... | B `up` absent | File SD + `/targets` + `absent(up)` | Target missing Firing | Restore JSON, A/B UP | ... |
| promtool fixtures | ... | 5 nhóm PASS | Lệnh và exit code | Expected label/annotation assertions | Không cần | ... |

**Không điền `PASS` trước khi thực sự chạy lệnh**. Nếu live results khác expected do timing, hãy ghi **độ lệch và nguyên nhân**, không xóa bằng chứng để làm bảng đẹp.

### Kết thúc lab an toàn

Trước khi stop, bảo đảm `targets.json` đã khôi phục A/B và file `/tmp/demo-queue-mode` của B đã bị xóa để lần chạy tiếp theo dễ so baseline:

```bash
docker compose exec demo-b sh -c 'rm -f /tmp/demo-queue-mode'
docker compose ps
docker compose down
```

`docker compose down` mặc định dừng/xóa containers và network của Compose project nhưng **giữ named volume** `prometheus-data`. Nếu sau này cần reset lab từ đầu, tạo Compose project mới hoặc chỉ dọn volume **chính xác thuộc lab sau khi xác minh ownership và nhu cầu giữ dữ liệu**. Không áp dụng xóa WAL/TSDB lên production.

### Tóm tắt những điểm dễ nhớ

1. **`up=0` nghĩa scrape fail trên target đang được theo dõi; `up` absent nghĩa không có active series `up` cho selector.**
2. **Gauge 0 ≠ metric absent.** Số 0 có ý nghĩa nghiệp vụ; dữ liệu thiếu là vấn đề observability.
3. **Stale marker chặn instant query dùng sample cũ**, nhưng range queries vẫn có thể thấy lịch sử trong window.
4. **`last_over_time` cho last observed history**, không xác minh source hiện còn phát.
5. **`absent` nhanh hơn `absent_over_time` trong nhiều tình huống missing instant**, nhưng phải hiểu range window và source contract.
6. **App alive ≠ metrics ready.** HTTP `/metrics` 503 lúc startup làm `up=0` dù `/healthz` có thể 200.
7. **Counter reset ≠ âm throughput**, và `resets=0` không đủ chứng minh không restart nếu thiếu samples.
8. **Target removed có thể làm alert `up==0` biến mất**, nên cần expected inventory, không chỉ observed targets.
9. **Promtool fixtures và live fault injection là hai tầng test khác nhau**; một tầng không thay được tầng kia.
10. **Bản ghi incident phải có source coverage cùng KPI**, không chấp nhận biểu đồ xanh giả nhờ một replica/metric biến mất.

**Kết luận:** Bài **“Mô phỏng mất đích, khởi động ứng dụng và dữ liệu bị thiếu”** biến những khái niệm rời rạc về scrape, discovery, TSDB, PromQL và alerting thành một quy trình điều tra được kiểm chứng. Một lần target DOWN, một giai đoạn startup 503, một Gauge bị bỏ khi `up=1`, một giá trị Gauge bằng zero và một target rơi khỏi service discovery **không được xử lý bằng cùng một quy tắc cảnh báo hoặc một phép điền giá trị 0**. Khi biết kết hợp **`up`, `absent`, `absent_over_time`, `last_over_time`, `resets`, process-start gauge, targets API và expected inventory**, người vận hành sẽ phát hiện đúng nguyên nhân, bảo toàn dữ liệu lịch sử và phục hồi observability mà không đánh đổi sự thật lấy dashboard đẹp.
