# Dựng Docker Compose cho Prometheus, ứng dụng và exporter

## 1. Mục tiêu và kiến trúc thực hành

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, một nền tảng giám sát thực tế cần kết nối **nguồn sinh metric**, **bộ thu thập**, **kho chuỗi thời gian** và **lớp truy vấn**. Bài này dựng một môi trường học tập bằng Docker Compose với ba service chính:

1. **`app`**: API Python/Flask chạy cổng 8000, tự instrument Counter và Histogram, xuất metric trên `/metrics` và health endpoint `/health`.
2. **`blackbox`**: Prometheus Blackbox Exporter chạy cổng nội bộ 9115, kiểm tra HTTP `/health` của ứng dụng từ bên ngoài tiến trình ứng dụng.
3. **`prometheus`**: server scrape metric từ chính nó, từ ứng dụng và từ Blackbox Exporter; lưu TSDB trong Docker named volume; cung cấp giao diện PromQL ở cổng 9090.

Hai cách giám sát ứng dụng bổ sung cho nhau: **white-box** lấy metric do ứng dụng chủ động công bố (số request, latency), còn **black-box** kiểm tra endpoint HTTP từ góc nhìn một client trong mạng Compose. Blackbox Exporter ở đây là một exporter chuyên dụng cho phép đo khả năng truy cập, không thay thế instrumentation của ứng dụng.

```mermaid
flowchart LR
    U["Người dùng / test client"] -->|HTTP :8000| A["app<br/>Flask :8000"]
    A -->|/metrics| P["prometheus<br/>:9090"]
    P -->|scrape /metrics| A
    P -->|scrape /metrics| B["blackbox<br/>:9115"]
    P -->|scrape /probe?target=...| B
    B -->|HTTP GET /health| A
    P --> T[("TSDB<br/>named volume")]
    P --> Q["PromQL UI / HTTP API"]
    Q --> G["Grafana<br/>(tích hợp tùy chọn)"]
```

Mũi tên `app → prometheus` trong sơ đồ chỉ quan hệ **nguồn metric → nơi lưu**, không phải ứng dụng tự gửi mẫu vào Prometheus. Trong luồng thực tế, **Prometheus chủ động HTTP GET `/metrics`** theo chu kỳ (mô hình *pull*). Tương tự, Prometheus gọi `/probe` của exporter, còn exporter mới gửi HTTP request đến ứng dụng.

### Kết quả mong đợi

- Truy cập ứng dụng tại `http://localhost:8000/` và Prometheus tại `http://localhost:9090/` trên máy đang chạy Docker.
- Trang **Status → Targets** trong Prometheus có các job `prometheus`, `demo-app`, `blackbox-exporter` và `app-http-probe`.
- Truy vấn `up{job="demo-app"}` trả về `1` khi Prometheus scrape được endpoint metrics của ứng dụng.
- Truy vấn `probe_success{job="app-http-probe"}` trả về `1` khi exporter gọi `/health` thành công.
- Sau khi thử các endpoint nghiệp vụ, các series `demo_http_requests_total` và `demo_http_request_duration_seconds_bucket` có mẫu để truy vấn.

## 2. Điều kiện và phiên bản mẫu

Cần Docker Engine hoặc Docker Desktop đang chạy **Linux containers**, cùng plugin **Docker Compose V2** (lệnh `docker compose`, có dấu cách). Máy cần đủ tài nguyên cho ba container và các cổng host 8000, 9090 đang rảnh.

| Thành phần | Ví dụ sử dụng trong bài | Lưu ý |
| --- | --- | --- |
| Prometheus | `prom/prometheus:v3.5.5` | Ví dụ pin phiên bản thuộc nhánh 3.5 LTS; chọn tag đã kiểm thử trong môi trường thật |
| Blackbox Exporter | `prom/blackbox-exporter:v0.29.1` | Pin tag để thay đổi cấu hình có kiểm soát |
| Python | `python:3.13-slim` | Image ứng dụng tự build từ Dockerfile |
| Flask | `3.1.1` | Framework cho API demo |
| prometheus-client | `0.22.1` | Client library Python cung cấp metrics định dạng Prometheus |

Các tag là **phiên bản tham chiếu**, không ngụ ý chúng mãi là bản mới nhất. Trong hệ thống thật, cần kiểm tra tương thích, cập nhật bản vá và có thể pin **image digest** để tái lập tuyệt đối. Bài chỉ dùng tính năng phổ biến: static targets, exporter HTTP probe và TSDB cục bộ.

Kiểm tra Docker trước khi bắt đầu:

```powershell
docker version
docker compose version
```

Nếu lệnh không chạy, kiểm tra Docker Desktop/daemon hoặc quyền truy cập Docker trước khi tạo stack. Trên Windows PowerShell, khi cần gọi HTTP ở các bước sau, dùng `curl.exe` để tránh alias `curl` của PowerShell 5.1.

## 3. Cấu trúc dự án

Tạo một thư mục làm việc riêng, ví dụ `prometheus-compose-lab`, với các tệp sau:

```text
prometheus-compose-lab/
├── compose.yaml
├── prometheus/
│   └── prometheus.yml
├── blackbox/
│   └── blackbox.yml
└── app/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
```

Lưu ý: các khối cấu hình dưới đây là **nội dung của các tệp mẫu trong thư mục thực hành**. Chúng phải được đặt đúng đường dẫn tương đối như cây trên. Một tệp `compose.yaml` không thể thay thế `prometheus.yml` hoặc `app.py`: chúng có vai trò riêng.

## 4. Tệp `compose.yaml`: khởi tạo ba service

Tạo `compose.yaml` ở thư mục gốc:

```yaml
services:
  app:
    build:
      context: ./app
    ports:
      - "127.0.0.1:8000:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 6
      start_period: 5s
    restart: unless-stopped

  blackbox:
    image: prom/blackbox-exporter:v0.29.1
    command:
      - "--config.file=/etc/blackbox_exporter/blackbox.yml"
    volumes:
      - ./blackbox/blackbox.yml:/etc/blackbox_exporter/blackbox.yml:ro
    expose:
      - "9115"
    restart: unless-stopped

  prometheus:
    image: prom/prometheus:v3.5.5
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--storage.tsdb.retention.time=7d"
    depends_on:
      app:
        condition: service_healthy
      blackbox:
        condition: service_started
    restart: unless-stopped

volumes:
  prometheus-data:
```

### Vì sao cần từng phần?

| Cấu hình | Tác dụng |
| --- | --- |
| `build.context: ./app` | Build ứng dụng từ Dockerfile trong thư mục `app` |
| `127.0.0.1:8000:8000` và `127.0.0.1:9090:9090` | Chỉ publish cổng ứng dụng và Prometheus lên **loopback của máy host**, phù hợp lab cục bộ |
| `expose: "9115"` | Tài liệu hóa cổng exporter cho các container cùng mạng; **không publish** cổng 9115 ra host |
| Bind mount `:ro` | Cho Prometheus và exporter đọc cấu hình từ máy host mà không sửa nội dung file |
| `prometheus-data:/prometheus` | Lưu TSDB sang named volume để dữ liệu tồn tại khi container bị tạo lại |
| `--storage.tsdb.retention.time=7d` | Giữ dữ liệu cục bộ tối đa theo thời gian lưu trữ cấu hình, ngoài các giới hạn khác nếu có |
| `depends_on + service_healthy` | Chờ ứng dụng vượt qua healthcheck trước khi khởi chạy Prometheus |
| `restart: unless-stopped` | Đề nghị Docker khởi động lại container khi tiến trình lỗi hoặc daemon khởi động lại, trừ trường hợp dừng chủ động |

Không cần khai báo `networks` để ba service trao đổi: Docker Compose mặc định tạo một **mạng nội bộ** và cung cấp phân giải DNS theo **tên service**. Từ container Prometheus, địa chỉ ứng dụng là `http://app:8000`, **không phải `http://localhost:8000`** (vì `localhost` trong container chính là container đó).

`depends_on` chỉ điều phối **thứ tự khởi động** và có thể chờ healthcheck được khai báo; nó không thay thế giám sát availability hay cơ chế tự phục hồi của ứng dụng khi container khác chết giữa chừng. Prometheus vẫn báo target down khi scrape thất bại.

## 5. Tệp `prometheus/prometheus.yml`: scrape và relabeling

Tạo `prometheus/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  # Prometheus tự giám sát chính mình.
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  # White-box: ứng dụng tự xuất /metrics.
  - job_name: demo-app
    metrics_path: /metrics
    static_configs:
      - targets: ["app:8000"]
        labels:
          environment: lab

  # Exporter cũng có /metrics cho sức khỏe tiến trình exporter.
  - job_name: blackbox-exporter
    static_configs:
      - targets: ["blackbox:9115"]

  # Black-box: Prometheus hỏi exporter để probe endpoint của app.
  - job_name: app-http-probe
    metrics_path: /probe
    params:
      module: ["http_2xx"]
    static_configs:
      - targets:
          - "http://app:8000/health"
    relabel_configs:
      # Địa chỉ mục tiêu ban đầu trở thành tham số ?target=...
      - source_labels: [__address__]
        target_label: __param_target
      # Giữ URL thật làm nhãn instance cho dễ đọc.
      - source_labels: [__param_target]
        target_label: instance
      # Request scrape thực tế phải gửi tới exporter.
      - target_label: __address__
        replacement: "blackbox:9115"
```

**Bốn job tương ứng với bốn nguồn quan sát**:

1. `prometheus`: metric của bản thân server, ví dụ `prometheus_tsdb_head_series`.
2. `demo-app`: metric nghiệp vụ và runtime từ `app:8000/metrics`.
3. `blackbox-exporter`: metric vận hành của exporter tại `blackbox:9115/metrics`.
4. `app-http-probe`: metric của **lần probe** HTTP `/health` thông qua `blackbox:9115/probe`.

### Điều gì diễn ra trong relabeling của job probe?

Giả sử target gốc là `http://app:8000/health`. Trước relabeling, Prometheus có `__address__=http://app:8000/health`. Ba bước lần lượt:

```text
Target ban đầu:
  __address__    = http://app:8000/health

Sau quy tắc 1:
  __param_target = http://app:8000/health

Sau quy tắc 2:
  instance       = http://app:8000/health

Sau quy tắc 3:
  __address__    = blackbox:9115

Lượt scrape thực tế:
  GET http://blackbox:9115/probe?module=http_2xx&target=http%3A%2F%2Fapp%3A8000%2Fhealth
```

Prometheus **scrape exporter**, exporter **probe ứng dụng**, và kết quả được xuất thành metric `probe_*`. Nếu quên quy tắc đổi `__address__` cuối cùng, Prometheus sẽ gửi request đến sai đích; nếu quên `__param_target`, exporter không biết endpoint cần kiểm tra.

**Phân biệt `up` và `probe_success`:** `up{job="app-http-probe"}=1` chỉ chứng minh **Prometheus scrape endpoint `/probe` thành công**. `probe_success=0` vẫn có thể xảy ra khi exporter chạy bình thường nhưng URL `/health` trả lỗi hoặc không truy cập được. Muốn cảnh báo app có sẵn sàng phục vụ hay không, kiểm tra cả hai tín hiệu.

## 6. Tệp `blackbox/blackbox.yml`: kiểm tra HTTP

Tạo `blackbox/blackbox.yml`:

```yaml
modules:
  http_2xx:
    prober: http
    timeout: 5s
    http:
      method: GET
      valid_status_codes: [200]
      preferred_ip_protocol: ip4
```

Module `http_2xx` sẽ gửi HTTP GET tới URL nhận từ `target` và coi HTTP 200 là thành công. Cấu hình `valid_status_codes: [200]` ở đây là lựa chọn chặt chẽ cho endpoint `/health`; có thể điều chỉnh cho các endpoint khác khi ý nghĩa nghiệp vụ khác. `preferred_ip_protocol: ip4` giúp demo ưu tiên IPv4 trong mạng Docker.

Blackbox Exporter cũng hỗ trợ nhiều kiểu probe khác như HTTPS, DNS, TCP hoặc ICMP. Với ICMP, quyền chạy và mạng container phức tạp hơn; bài này chỉ dùng HTTP để giữ stack đơn giản và có tính di động trên Docker Desktop.

## 7. Ứng dụng Python tự instrument metric

### `app/requirements.txt`

```text
Flask==3.1.1
prometheus-client==0.22.1
```

### `app/Dockerfile`

```dockerfile
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
EXPOSE 8000

CMD ["python", "app.py"]
```

Dockerfile sử dụng Python base image, cài thư viện trong image và chạy API tại cổng 8000. `EXPOSE` chỉ là thông tin về cổng trong container; quyền truy cập từ máy host được quyết định bởi `ports` trong Compose.

### `app/app.py`

```python
import time

from flask import Flask, Response, g, jsonify, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)

app = Flask(__name__)

REQUESTS = Counter(
    "demo_http_requests_total",
    "Completed business HTTP requests",
    ["method", "route", "status"],
)

LATENCY = Histogram(
    "demo_http_request_duration_seconds",
    "Time spent handling business HTTP requests",
    ["route"],
    buckets=(0.01, 0.05, 0.1, 0.3, 1.0, 5.0),
)

# Tạo trước các tổ hợp hữu hạn để có Counter ở 0 trước request đầu.
for route, status in [
    ("/", "200"),
    ("/orders", "200"),
    ("/fail", "503"),
]:
    REQUESTS.labels(method="GET", route=route, status=status)
    LATENCY.labels(route=route)


@app.before_request
def start_timer():
    g.started_at = time.perf_counter()


@app.after_request
def observe_request(response):
    # Bỏ traffic scrape/probe khỏi số liệu request nghiệp vụ.
    if request.path in ("/metrics", "/health"):
        return response

    # Dùng route template thay cho URL động chứa ID hoặc query string.
    route = request.url_rule.rule if request.url_rule else "unmatched"
    REQUESTS.labels(
        method=request.method,
        route=route,
        status=str(response.status_code),
    ).inc()
    LATENCY.labels(route=route).observe(
        max(time.perf_counter() - g.started_at, 0.0)
    )
    return response


@app.get("/")
def index():
    return jsonify(service="orders-api", message="hello")


@app.get("/orders")
def orders():
    return jsonify(orders=[{"id": 1}, {"id": 2}])


@app.get("/fail")
def fail():
    return jsonify(error="simulated failure"), 503


@app.get("/health")
def health():
    return "ok", 200


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    # Chỉ phù hợp cho lab; production cần WSGI server tương ứng.
    app.run(host="0.0.0.0", port=8000)
```

Mỗi request nghiệp vụ hoàn tất sẽ tăng Counter `demo_http_requests_total` và ghi một quan sát độ trễ vào Histogram. Sử dụng `request.url_rule.rule` giúp nhãn `route` ổn định, giảm nguy cơ tạo một series mới cho mỗi URL động. Response `/fail` có HTTP 503 để kiểm tra truy vấn lỗi; đây là **lỗi giả lập có chủ ý**, không có nghĩa container bị hỏng.

Ứng dụng **không tính request `/metrics` và `/health`** vào chỉ số nghiệp vụ. Nếu tính chúng, chu kỳ scrape/probe đều đặn sẽ tạo lưu lượng giả trên dashboard. Trong môi trường production, phải quyết định rõ endpoint nào thuộc phạm vi SLI/SLO.

## 8. Khởi động, kiểm tra cấu hình và phát sinh dữ liệu

Chạy các lệnh sau **trong thư mục `prometheus-compose-lab`**, nơi có `compose.yaml`. Các ví dụ HTTP bên dưới dùng `curl.exe` trên Windows PowerShell; macOS/Linux thay bằng `curl`.

### Bước 1 — Kiểm tra cấu hình Compose

```powershell
docker compose config -q
```

Lệnh này kiểm tra cấu trúc Compose và hợp nhất cấu hình; **không** chứng minh `prometheus.yml` hoặc `blackbox.yml` đã đúng toàn bộ. Nếu có lỗi YAML, sửa trước khi chạy.

### Bước 2 — Kiểm tra cấu hình Prometheus bằng promtool

```powershell
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

Lệnh tạo container ngắn hạn từ image Prometheus, sử dụng bind mount của service `prometheus` và kiểm tra file bằng `promtool`. Đây là kiểm tra cú pháp/ngữ nghĩa cấu hình Prometheus; kiểm tra **khả năng kết nối tới target** vẫn cần chạy stack thực tế.

### Bước 3 — Build và chạy ba service

```powershell
docker compose up -d --build
docker compose ps
```

Compose sẽ build `app` rồi khởi động các service. Vì Prometheus phụ thuộc app ở trạng thái healthy, quá trình chạy Prometheus có thể bắt đầu sau khi healthcheck thành công. Khi Prometheus đã chạy, nó scrape theo `scrape_interval: 15s`. Kiểm tra log:

```powershell
docker compose logs --tail=50 prometheus
docker compose logs --tail=50 blackbox
docker compose logs --tail=50 app
```

### Bước 4 — Kiểm tra HTTP và metrics

```powershell
curl.exe -fsS http://127.0.0.1:8000/health
curl.exe -fsS http://127.0.0.1:8000/metrics
curl.exe -fsS http://127.0.0.1:9090/-/ready
```

Kết quả mong đợi: `/health` trả nội dung `ok`, `/metrics` chứa `demo_http_requests_total`, `demo_http_request_duration_seconds_bucket` và các metrics runtime khác, còn `/-/ready` trả HTTP 200 khi Prometheus sẵn sàng phục vụ truy vấn.

Tiếp theo gọi endpoint để tạo quan sát nghiệp vụ:

```powershell
curl.exe -fsS http://127.0.0.1:8000/
curl.exe -fsS http://127.0.0.1:8000/orders
curl.exe -s http://127.0.0.1:8000/fail
```

Lệnh cuối dự kiến trả **HTTP 503**, nên ví dụ không sử dụng `-f` cho `/fail`. Đây là phương pháp kiểm thử nhãn `status="503"`. Chạy lặp lại các lệnh thành công/lỗi trong vài phút nếu muốn kiểm tra tốc độ theo `rate(...[5m])`.

### Bước 5 — Truy cập UI và API

Mở giao diện:

- `http://127.0.0.1:9090/`: thực thi biểu thức PromQL, xem biểu đồ.
- `http://127.0.0.1:9090/targets`: kiểm tra trạng thái scrape của bốn job (tùy phiên bản UI, trang nằm trong menu **Status → Targets**).

Hoặc dùng HTTP API để đọc biểu thức nhanh:

```powershell
curl.exe -G -s --data-urlencode "query=up" http://127.0.0.1:9090/api/v1/query
curl.exe -G -s --data-urlencode "query=probe_success" http://127.0.0.1:9090/api/v1/query
```

API trả JSON có trường `status` và `data.result`; có thể có nhiều kết quả vì nhiều job/instance. Đây là truy vấn instant, vì vậy phải đã có scrape thành công trước khi mong thấy dữ liệu.

## 9. Thực hành đọc ba tầng tín hiệu bằng PromQL

### A. Prometheus thu thập được metric không?

```promql
up{job="demo-app"}
up{job="prometheus"}
up{job="blackbox-exporter"}
up{job="app-http-probe"}
```

`up=1` nghĩa là lần scrape cuối của **target đó** thành công; `up=0` nghĩa là không scrape được. `up` không tự nói API có đang xử lý nghiệp vụ đúng hay không.

### B. Endpoint HTTP có trả kết quả đúng không?

```promql
probe_success{job="app-http-probe"}
probe_http_status_code{job="app-http-probe"}
probe_duration_seconds{job="app-http-probe"}
```

`probe_success=1` nghĩa là probe thành công theo module; `probe_http_status_code` cho mã HTTP quan sát được nếu probe tiến tới bước HTTP; `probe_duration_seconds` cho thời lượng probe. **Một API có endpoint `/health` trả 200 vẫn có thể trả 503 tại `/fail`**: probe kiểm tra đúng URL được cấu hình, không bao phủ mọi nghiệp vụ.

### C. API có bao nhiêu request và độ trễ như thế nào?

```promql
# Tổng tích lũy (của từng tổ hợp route, status, instance)
demo_http_requests_total{job="demo-app"}

# Request/giây cho tất cả request nghiệp vụ
sum(rate(demo_http_requests_total{job="demo-app"}[5m]))

# Request/giây theo mã HTTP
sum by (status) (
  rate(demo_http_requests_total{job="demo-app"}[5m])
)

# Tỷ lệ 5xx (chỉ có ý nghĩa khi có lưu lượng)
sum(rate(demo_http_requests_total{job="demo-app",status=~"5.."}[5m]))
/
sum(rate(demo_http_requests_total{job="demo-app"}[5m]))

# P95 latency theo route từ classic histogram
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(demo_http_request_duration_seconds_bucket{job="demo-app"}[5m])
  )
)
```

Histogram sinh các series `_bucket`, `_sum` và `_count`. Để tính p95 classic histogram, phải giữ nhãn `le` khi tổng hợp; kết quả là **ước lượng từ bucket**, không phải percentile chính xác tuyệt đối. Nếu chưa có đủ request hoặc chưa đủ ít nhất hai mẫu trong khoảng `5m`, biểu thức có thể chưa trả kết quả có nghĩa.

### D. Tách các loại sự cố

| Quan sát | Khả năng xảy ra | Điểm cần kiểm tra |
| --- | --- | --- |
| `up{job="demo-app"}=0` | Prometheus không scrape được `/metrics` của app | Endpoint, DNS, mạng, timeout, lỗi parser |
| `up{job="app-http-probe"}=1` nhưng `probe_success=0` | Exporter trả metrics tốt, **probe HTTP thất bại** | `/health`, DNS từ exporter, status HTTP |
| `up{job="demo-app"}=1` nhưng không có `demo_http_requests_total` | App đã scrape nhưng thiếu metric dự kiến | Instrumentation, tên metric, relabeling |
| `up=1`, `probe_success=1` và `status="503"` tăng | Metrics/probe vẫn hoạt động nhưng endpoint khác có lỗi nghiệp vụ | Counter theo `status`, logs, traces |
| Query `rate()` rỗng sau startup | Chưa đủ samples trong cửa sổ hoặc filter không khớp | Selector instant, nhãn, thời gian scrape |

**Không đánh đồng `up`, `probe_success` và metric nghiệp vụ.** Mỗi tín hiệu đo một chặng của luồng từ nguồn phát dữ liệu đến Prometheus.

## 10. Điều tra cấu hình Compose và đường mạng nội bộ

### Lỗi phổ biến: dùng `localhost` trong `prometheus.yml`

Nếu khai báo:

```yaml
static_configs:
  - targets: ["localhost:8000"]
```

thì Prometheus sẽ tìm cổng 8000 **trong chính container Prometheus**, không phải container app. Đổi target thành `app:8000`. Cùng quy tắc cho exporter: dùng `blackbox:9115`, không dùng `localhost:9115` bên trong cấu hình Prometheus.

### Lỗi: Blackbox job hiện UP nhưng probe failed

Đây là hai tầng khác nhau. Kiểm tra `probe_success`, `probe_http_status_code` và log exporter. Nếu `up{job="app-http-probe"}=1` nhưng `probe_success=0`, Prometheus đã đọc response metric của exporter, còn exporter không thỏa điều kiện probe. Kiểm tra module `http_2xx` có khớp cấu hình, URL `target`, hostname, đường dẫn và status trả về.

### Lỗi: `prometheus` không khởi động được do YAML

```powershell
docker compose logs prometheus
docker compose config -q
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

Đọc lỗi ở log để xác định file cấu hình, tên field hoặc quyền đọc bind mount. **Prometheus 3.x cần HTTP Content-Type phù hợp** từ endpoint scrape; trong ví dụ Python, `CONTENT_TYPE_LATEST` của client library được dùng để trả định dạng exposition.

### Lỗi: thay `prometheus.yml` nhưng targets chưa đổi

File bind-mounted thay đổi trên host **không có nghĩa Prometheus tự reload**. Cách đơn giản trong lab là:

```powershell
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
docker compose restart prometheus
```

Restart đọc cấu hình mới và dùng lại named volume TSDB. Endpoint `POST /-/reload` chỉ hoạt động khi server bật `--web.enable-lifecycle`; bài này không bật tính năng đó. Muốn triển khai reload không restart trong môi trường thật, cấu hình cơ chế reload có kiểm soát.

### Lỗi: thay `app.py` nhưng hành vi không đổi

Ứng dụng được **COPY vào image lúc build**, không bind mount mã nguồn. Sau khi thay mã, cần build lại:

```powershell
docker compose up -d --build app
```

Prometheus tiếp tục scrape target sau khi app hoạt động trở lại. Nếu Counter reset sau restart thì `rate()` được thiết kế để xử lý reset; đừng lấy hiệu hai giá trị counter thủ công.

## 11. Dữ liệu TSDB, vòng đời container và bảo mật

Để dừng stack mà giữ named volume:

```powershell
docker compose down
```

Lệnh này xóa container và mạng Compose nhưng **giữ named volume `prometheus-data`**, trừ khi có thao tác xóa volume riêng. Khi chạy lại `docker compose up -d`, Prometheus có thể đọc dữ liệu TSDB cũ trong volume.

**Xóa cả dữ liệu thử nghiệm** chỉ khi chắc chắn không cần lịch sử:

```powershell
docker compose down --volumes
```

Thao tác có `--volumes` sẽ xóa các named volumes do stack tạo và dữ liệu trong đó; **không dùng cho môi trường chứa dữ liệu cần giữ**. Retention 7 ngày không thay thế backup hoặc thiết kế lưu trữ lâu dài.

### Bảo mật và khả năng mở rộng

- Ví dụ publish cổng 8000/9090 chỉ tại `127.0.0.1` trên host. Nếu truy cập từ máy khác, cần thiết kế địa chỉ bind, firewall, TLS và xác thực phù hợp; **không mở Prometheus UI công khai trên Internet**.
- Không mount Docker socket `/var/run/docker.sock` hoặc bật `privileged` cho lab này: ba service không cần quyền đó.
- `restart: unless-stopped` giúp tự khởi động lại container, nhưng không phải cơ chế HA. Môi trường production cần giám sát container, tài nguyên CPU/RAM, đĩa và quy trình backup/recovery.
- TSDB cục bộ nằm trong **named volume**. Với Prometheus nhiều replica, không cùng mount một thư mục TSDB để ghi đồng thời; mỗi Prometheus cần lưu trữ riêng và có chiến lược HA/remote storage thích hợp.
- Khi số series tăng, hãy theo dõi `prometheus_tsdb_head_series`, `scrape_samples_scraped` và thời lượng scrape. Không gắn `user_id`/`request_id`/URL động làm label gây cardinality lớn.
- Nếu thêm Grafana vào **cùng mạng Compose**, URL data source Prometheus là `http://prometheus:9090`; nếu Grafana chạy trực tiếp trên host thì dùng `http://127.0.0.1:9090`. Đường dẫn truy cập phải được xác định từ **nơi Grafana chạy**.

## 12. Bài tập mở rộng

### Bài tập A — Khi endpoint nghiệp vụ lỗi nhưng probe vẫn thành công

Gọi `/fail` nhiều lần, đồng thời để Blackbox Exporter tiếp tục probe `/health`.

**Câu hỏi:** Những series nào thay đổi và tại sao?

**Gợi ý:** Counter `demo_http_requests_total{status="503"}` tăng; `probe_success` cho `/health` vẫn có thể bằng 1. Điều này cho thấy healthcheck đơn giản không bao phủ mọi lỗi nghiệp vụ. Có thể thêm probe hoặc metric SLI cho luồng quan trọng, nhưng phải xác định đúng mục tiêu giám sát.

### Bài tập B — Thêm một endpoint black-box

Muốn probe thêm `http://app:8000/orders`, thêm URL vào `static_configs.targets` của job `app-http-probe` trong `prometheus.yml`, kiểm tra bằng promtool rồi restart Prometheus.

**Kết quả:** Job `app-http-probe` có thêm một target với nhãn `instance` là URL `/orders`; `probe_success` được tách theo URL. Lưu ý probe endpoint tạo request đến ứng dụng, nên nếu đo cả request nghiệp vụ, các probe này có thể xuất hiện trong Counter của ứng dụng.

### Bài tập C — Mất kết nối app

Dừng riêng app:

```powershell
docker compose stop app
```

**Dự đoán:** Sau một vài lần scrape, `up{job="demo-app"}` chuyển về 0; `probe_success` của `app-http-probe` chuyển về 0 nếu exporter vẫn hoạt động; `up{job="blackbox-exporter"}` có thể vẫn bằng 1.

Khôi phục:

```powershell
docker compose start app
docker compose ps
```

### Bài tập D — Thay đổi nhãn và kiểm tra cardinality

Thêm nhãn `method` vào Histogram hoặc thêm route template hợp lệ. Build lại app, truy vấn `count(demo_http_request_duration_seconds_bucket)` và so sánh với số series trước đó.

**Giải thích:** Với classic histogram, mỗi tổ hợp nhãn tăng thêm tạo **một series cho mỗi bucket và các series `_sum`/`_count`**. Nhãn theo request ID sẽ tạo số lượng series rất lớn, không phù hợp cho metrics.

## 13. Checklist hoàn thành bài thực hành

1. Docker Compose đang chạy được; `docker compose config -q` không báo lỗi.
2. Cấu hình Prometheus vượt qua `promtool check config`.
3. Service `app` có `/health` trả 200 và `/metrics` xuất Counter/Histogram.
4. Blackbox Exporter nhận module `http_2xx` và probe được URL nội bộ `http://app:8000/health`.
5. Prometheus có cả bốn job, các target cần thiết đều được scrape.
6. `up{job="demo-app"}` và `probe_success{job="app-http-probe"}` đều cho tín hiệu đúng.
7. Gọi `/orders`, `/fail` làm các series nghiệp vụ thay đổi; `rate()` hoạt động sau khi có đủ mẫu.
8. `prometheus-data` giữ dữ liệu khi restart/recreate container, trong phạm vi retention.
9. Có thể chẩn đoán trường hợp **scrape lỗi**, **probe lỗi**, **API 503** và **metric chưa phát sinh** bằng các truy vấn khác nhau.
10. Không publish exporter ra Internet, không dùng nhãn biến thiên cao và hiểu sự khác nhau giữa môi trường demo với triển khai production.

### Tài liệu tham khảo chính thức

- [Prometheus – Installation using Docker](https://prometheus.io/docs/prometheus/latest/installation/)
- [Prometheus – Configuration and scrape jobs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Management API: health, ready và reload](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus – promtool check config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Blackbox Exporter – README và relabeling](https://github.com/prometheus/blackbox_exporter)
- [Docker Compose – Startup order và healthcheck](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose – Service specification](https://docs.docker.com/reference/compose-file/services/)
