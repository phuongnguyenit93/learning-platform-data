# Tạo tải để đo lưu lượng, tỷ lệ lỗi và phân phối độ trễ

## Mục tiêu và sản phẩm đầu ra

Một dịch vụ HTTP có thể báo **200 OK** khi chạy bình thường, trả **503** khi downstream lỗi và trả **200 nhưng chậm** khi tài nguyên bị tranh chấp. Khi tăng tải, chỉ nhìn CPU hoặc số request đếm được là không đủ. Người vận hành cần trả lời đồng thời: dịch vụ xử lý bao nhiêu yêu cầu/giây (**traffic**), bao nhiêu yêu cầu thất bại (**errors**), và thời gian phản hồi phân bố thế nào (**latency distribution**). Ba tín hiệu này phải được đo từ **dữ liệu có nhãn, đơn vị và cửa sổ thời gian đúng**, không dựa vào một con số trung bình.

Đây là bài thực hành tổng hợp thuộc module **OBSERVABILITY_METRICS_PROMETHEUS**: kết nối thu thập metrics dạng time series, scrape/config, thiết kế nhãn, PromQL, recording/alerting rules, Grafana, TSDB, capacity và hiệu năng. Bài sử dụng **Prometheus server mode**, một **ứng dụng HTTP Python mẫu có instrumentation**, và **Grafana k6** tạo tải có kiểm soát. Kỹ thuật có thể chuyển sang Go/Java/Node.js và orchestrators khác, nhưng các file mẫu được xây dựng để người học có thể tái lập độc lập.

Sau khi hoàn thành, người học có thể:

1. Thiết kế một request counter với nhãn ổn định, đo **RPS** bằng `rate`.
2. Đo **tốc độ lỗi 5xx** (errors/s) và **tỷ lệ lỗi** (errors ÷ total) theo cùng job/route/time window.
3. Phân biệt **HTTP error**, **network/timeout error**, **failure kỳ vọng của k6** và **business failure**.
4. Instrument classic histogram với các bucket seconds hợp lý, tính `p50/p95/p99`, average latency, bucket fractions và latency SLO.
5. Giải thích vì sao percentile là **ước lượng từ bucket** và tại sao không cộng/trung bình p95 giữa các instances.
6. Dùng k6 `constant-arrival-rate` tạo ba pha **baseline → degraded → recovery** với arrival rate cố định, kiểm soát VUs và `dropped_iterations`.
7. Đối chiếu client-side k6 metrics với server-side Prometheus, giải thích sai khác do time window, scrape, lỗi kết nối, dropped iterations và đo latency ở các điểm khác nhau.
8. Viết recording rules và alerting rules có minimum traffic guard, kiểm tra `for`/pending/firing và tránh false positive khi không có dữ liệu.
9. Tạo dashboard traffic/errors/duration histogram có nhãn, đơn vị, legends và annotations đúng.
10. Tính thô TSDB series cardinality/scrape samples, nhận biết nhãn không giới hạn như `request_id` hoặc raw URL.
11. Thực hiện phép đo baseline, can thiệp có giới hạn, xác minh hồi phục và viết báo cáo expected/actual.
12. Làm bài tập định lượng và giải thích các trường hợp dữ liệu thiếu, tải không đạt mục tiêu, sampling và phân phối latency thay đổi.

**Sản phẩm cần nộp:** bộ cấu hình ứng dụng/Prometheus/k6 theo mẫu, bảng kết quả ba pha, các biểu thức PromQL có thể tái chạy, ảnh hoặc JSON panel dashboard, ít nhất hai rule cảnh báo được kiểm thử, runbook lý giải chênh lệch và báo cáo kết luận dựa trên chứng cứ.

> **An toàn và tính trung thực:** Chỉ chạy trên **localhost, container lab hoặc staging đã được cho phép**. Không đưa k6 load vào domain công khai, production service, dịch vụ của bên thứ ba hoặc tài khoản có dữ liệu thật. Các endpoint trả 503 và độ trễ trong bài là **cố ý của ứng dụng lab**, không phải lỗ hổng cần khai thác. Không tạo tải vượt capacity của máy, không cố làm đầy PVC/TSDB và không tự gửi alert thử vào hệ thống paging production. Đoạn cấu hình/lệnh ở đây là **mẫu hướng dẫn**, chưa được thực thi trên hệ thống của người học; phải xác minh kết quả runtime khi làm lab.

## 1. Bài toán, giả thuyết và tiêu chí đạt

### 1.1. Tình huống

Dịch vụ `demo-api` phục vụ endpoint `GET /work`. Người học muốn đo:

- **Pha baseline:** request-rate mục tiêu khoảng **10 requests/s**, HTTP 200, độ trễ ngắn.
- **Pha degraded:** request-rate khoảng **20 requests/s**; chủ động cho khoảng **15%** yêu cầu trả 503 và **20%** yêu cầu phản hồi chậm hơn baseline.
- **Pha recovery:** quay lại khoảng **10 requests/s**, không còn lỗi/slow requests được k6 chủ động tạo.

Các tỷ lệ là **phân phối xác suất** theo code k6. Tỷ lệ quan sát có thể khác 15%/20% ở từng cửa sổ ngắn; không đòi kết quả bằng tuyệt đối.

### 1.2. Các đại lượng cần phân biệt

| Đại lượng | Ký hiệu | Đơn vị | Nguồn đo chính |
|---|---|---|---|
| Request throughput | `R` | requests/s | `rate(demo_http_requests_total[5m])` |
| Server 5xx throughput | `E` | errors/s | `rate(...{status=~"5.."}[5m])` |
| Server error ratio | `E/R` | 0–1 hoặc % | Counters cùng thời gian |
| Success fraction | `1-E/R` | 0–1 hoặc % | Sau khi định nghĩa success |
| Average server latency | `Σduration / count` | seconds/request | Histogram `_sum` / `_count` |
| Latency p95 | `Q(0.95)` | seconds | `histogram_quantile` trên histogram buckets |
| Fraction ≤ 300 ms | `F(0.3)` | 0–1 hoặc % | Bucket `le="0.3"` / count |
| Target arrival rate | `λ` | iterations/s | k6 `rate` trong executor |
| Achieved load | `A` | actual requests/s | k6 HTTP requests và server Counter |
| Dropped iterations | `D` | iterations | k6 `dropped_iterations` |

**Quan trọng:** một k6 iteration trong kịch bản này gửi **đúng một HTTP request**. Nếu sửa script thành nhiều HTTP requests/iteration, `iterations/s` không còn tương đương `requests/s`.

### 1.3. Giả thuyết khoa học có thể kiểm chứng

**H1 — Traffic:** khi k6 tăng arrival rate 10 → 20 iterations/s mà không rơi iterations, Prometheus server-side RPS tăng tương ứng sau khi window đủ ổn định.

**H2 — Errors:** trong pha degraded, Counter 503 tăng; error ratio 5xx từ gần 0% sang gần 15%, với dao động xác suất/thời gian lấy mẫu.

**H3 — Latency:** histogram p95 tăng vì có khoảng 20% requests cố ý chậm; trung bình cũng tăng nhưng không phản ánh tốt tail.

**H4 — Recovery:** sau khi ngừng injection, error rate và p95 **không lập tức trở về baseline trong query `rate[5m]`** vì cửa sổ còn chứa mẫu từ pha degraded; sau khi cửa sổ trôi qua, metrics tiến tới baseline nếu service hồi phục và dữ liệu thu đầy đủ.

**H5 — Measurement integrity:** nếu `dropped_iterations` tăng hoặc target scrape lỗi, không được kết luận target thực sự nhận đúng tải k6 cấu hình.

### 1.4. Ngưỡng nghiệm thu đề xuất cho lab

| Kiểm tra | Mức đạt trong lab | Giải thích |
|---|---|---|
| Target availability | `up{job="demo-api"}=1` trong phép đo bình thường | Chứng minh scrape được |
| Metric names | Counter và classic histogram đủ `_bucket/_sum/_count` | Instrumentation đúng |
| Baseline traffic | Gần 10 RPS sau warm-up | Không cần bằng 10 từng giây |
| Degraded traffic | Gần 20 RPS nếu không dropped iterations | Dưới tải k6 có thể không đạt |
| Baseline 5xx | Gần 0% | Chỉ tính `/work` |
| Degraded 5xx | Khoảng 15% (chấp nhận dao động thống kê) | Không ép chính xác |
| Degraded p95 | Tăng đáng kể so baseline | Histogram **ước lượng** |
| Recovery | 5xx → gần 0%, p95 giảm sau cửa sổ rate | Không tức thời |
| k6 health | `dropped_iterations` bằng 0 hoặc được giải thích rõ | Không che thiếu tải |
| Security | Ports chỉ bind localhost và load target nằm trong lab | Không traffic ngoài phạm vi |

Nếu thiếu điều kiện, ghi **NOT_MET**, không sửa expected values sau khi nhìn đồ thị để tạo vẻ thành công.

### 1.5. Kiến thức nền

Người học nên biết Counter/Gauge/Histogram, `rate`/`sum by`, `histogram_quantile`, `scrape_interval`, labels, Docker Compose và cách mở Prometheus expression browser. Không cần có Grafana trước: mọi chỉ số thiết yếu đều đo được qua Prometheus UI/HTTP API.

### 1.6. Vì sao đây là một project thay vì một script benchmark?

Benchmark thông thường báo một dòng “RPS=500, p95=100ms”. Bài này yêu cầu chứng minh đường đi:

```text
Load generator ──HTTP──▶ Application
                            │ Counter + Histogram observations
                            ▼
                         /metrics
                            │ scrape
                            ▼
                         Prometheus
                            │ PromQL, rules
                            ▼
                   Dashboard / Alerting
                            │
                            ▼
                 Triage & evidence report
```

Mỗi tầng có thể khác nhau: k6 dự kiến gửi 20/s không có nghĩa application nhận 20/s; Counter đã tăng không bảo đảm Prometheus scrape đủ; rule đã firing không đảm bảo Alertmanager đã gửi notification.

## 2. Thiết kế đo lường trước khi viết code

### 2.1. Định nghĩa request

Trong lab, một **request** là một lần handler `GET /work` xử lý xong, bất kể trả HTTP 200 hay 503. `/metrics` và `/healthz` **không** được đếm trong application request counter, để scrape/poll không làm sai user traffic.

### 2.2. Định nghĩa HTTP error

**Server error** là status code thuộc `5xx`, ở lab cụ thể là 503. Trong hệ thống thật, 4xx có thể thuộc client error, business validation hoặc một dạng failure theo SLO; **không tự gộp mọi non-2xx vào “lỗi hệ thống”** mà chưa định nghĩa policy.

### 2.3. Định nghĩa latency

Ứng dụng đo thời gian từ khi handler bắt đầu xử lý `/work` đến khi ghi xong response body (đồng hồ monotonic). k6 đo thời gian HTTP nhìn từ client, gồm network/proxy/queue và overhead khác. Hai con số **không bắt buộc bằng nhau**.

### 2.4. Phân phối ba nhóm yêu cầu

| Scenario | Status | Delay chủ động | Vai trò |
|---|---:|---:|---|
| `ok` | 200 | ~25 ms | Baseline/healthy traffic |
| `slow` | 200 | ~400 ms | Tạo tail latency |
| `error` | 503 | ~60 ms | Tạo server-side 5xx |

Delay chủ động chỉ là phần cố định; thời gian thực sẽ cao hơn một chút do thread scheduling/serialization/network. Không diễn giải `p95=400ms` chính xác từ giá trị `sleep(0.4)`.

### 2.5. Giữ labels có giới hạn

| Metric | Labels | Cardinality dự kiến |
|---|---|---|
| `demo_http_requests_total` | `route,method,status` | 1 route × 1 method × 4 status khởi tạo |
| `demo_http_request_duration_seconds_bucket` | `route,method,le` | 1 route × 1 method × số bucket bounds +Inf |
| `demo_http_request_duration_seconds_sum` | `route,method` | 1 |
| `demo_http_request_duration_seconds_count` | `route,method` | 1 |

Không dùng `request_id`, timestamp, raw `?scenario=...`, user ID, full path có UUID hoặc IP khách hàng làm metric labels. `scenario` là **input điều khiển lab**, không phải nhãn trong metrics backend.

### 2.6. Chọn buckets theo SLO

Classic histogram có các ranh giới seconds:

```text
0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, +Inf
```

Bucket `le="0.3"` cho phép đo trực tiếp fraction các requests có server latency ≤300ms. `0.5` chứa slow requests 400ms. Ranh giới phù hợp domain quan trọng hơn việc thêm hàng trăm buckets cho đẹp đồ thị.

### 2.7. Cumulative buckets

Với một classic histogram, `bucket{le="0.3"}` là số observations **≤0.3s**, còn `bucket{le="0.5"}` bao gồm cả những observations ≤0.3s. Chúng **không** là hai dải độc lập để cộng trực tiếp.

### 2.8. SLO minh họa

Giả sử mục tiêu dự án:

- **Availability/error:** tỷ lệ 5xx dưới 1% với traffic đủ lớn.
- **Latency:** ít nhất 95% requests được phục vụ trong **≤300ms**.

Đây là **mục tiêu lab giả định** dùng để kiểm thử alert và dashboard, không phải SLO phổ quát cho mọi dịch vụ.

## 3. Kiến trúc và sơ đồ kết nối

### 3.1. Các thành phần

```mermaid
flowchart LR
  K["Grafana k6<br/>3 pha, arrival-rate"] -->|GET /work| A["demo-api<br/>Python HTTP"]
  A -->|/metrics| P["Prometheus<br/>scrape 5s"]
  P --> R["Recording + Alerting Rules"]
  P --> Q["Expression Browser / HTTP API"]
  P --> G["Grafana (tùy chọn)"]
  R --> G
  K --> L["k6 summary + logs"]
  Q --> B["Bảng kết quả và báo cáo"]
  L --> B
  G --> B
```

Sơ đồ mô tả logic: Prometheus **chủ động scrape** `/metrics` của demo-api; ứng dụng không push Counter/Histogram sang Prometheus trong bài này. k6 gọi `/work` độc lập với Prometheus.

### 3.2. Networking

- Trong Docker Compose, hostname `demo-api:8000` dùng **giữa containers** trên mạng mặc định của project.
- Trên máy người học, `http://127.0.0.1:8000` là endpoint demo khi Docker ports bind loopback.
- Prometheus giao diện tại `http://127.0.0.1:9090`.
- `/metrics` không cần public internet. Nếu bật cả Grafana, chỉ cho phép truy cập từ mạng lab.
- k6 phải gọi **`demo-api:8000` từ container**, không gọi `localhost:8000` vì localhost của k6 là chính container k6.

### 3.3. Nơi đặt hồ sơ kết quả

Giữ log riêng cho từng lượt chạy, kèm:

```text
start UTC / end UTC
git revision của ví dụ lab
Prometheus image tag / k6 image tag / Python version
scrape interval / rule evaluation interval
k6 target arrival rates và scenario probabilities
actual k6 dropped_iterations, http_reqs, http_req_failed
PromQL query strings và query timestamps
expected vs actual table
limitations / anomalies / rollback
```

### 3.4. Không cần Alertmanager để quan sát ba signals

Đo RPS, errors và latency distribution hoàn toàn thực hiện được bằng **Prometheus expression browser**. Alertmanager chỉ cần nếu muốn kiểm tra notification route; dùng Alertmanager **lab** với sink nhận thử, không nối vào production.

## 4. Cấu trúc thư mục lab có thể tái lập

Ví dụ tạo **một thư mục lab riêng của người học**:

```text
prometheus-load-lab/
├── compose.yaml
├── app/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── prometheus/
│   ├── prometheus.yml
│   └── rules.yml
└── k6/
    └── load.js
```

Từng file được trình bày đầy đủ trong các mục tiếp theo. Trong quy trình tác giả của bài học này, các đoạn là **mẫu Markdown**, không phải tệp lab đã được tạo hoặc chạy trong repository module.

### 4.1. Môi trường đề xuất

| Thành phần | Điều kiện | Ghi chú |
|---|---|---|
| Docker Engine + Compose v2 | Chạy được container Linux | Có thể dùng Docker Desktop |
| Python | 3.12 trong container | Không cần cài Python host nếu dùng Compose |
| `prometheus-client` | Phiên bản cố định trong requirements | Classic Histogram |
| Prometheus | Server mode, image pin cụ thể | Tránh `latest` để tái lập |
| Grafana k6 | Container image pin cụ thể | Arrival-rate executors |
| RAM/disk | Dư địa cho vài containers và volume lab | Theo dõi resource limits thực |
| Network | Không yêu cầu internet sau khi đã pull images/build | Không gửi traffic ra ngoài lab |

Các image tags trong ví dụ là **minh họa phát hành đã tồn tại**, không có nghĩa là latest/security-patched. Trong doanh nghiệp, nên pin image digests qua registry nội bộ và kiểm tra vulnerability policy.

### 4.2. Quyền hạn và stop condition

Người học phải được quyền chạy containers và chỉ thao tác trên thư mục/Compose project riêng. Dừng lab nếu host CPU/RAM quá tải, k6 drop iterations liên tục, Prometheus `up=0`, host disk/PVC gần hết hoặc traffic thoát mạng không mong đợi.

### 4.3. Trước khi code: định nghĩa output contract

Ứng dụng expose:

```text
GET /healthz
  → HTTP 200, JSON {"status":"ok"}

GET /metrics
  → Prometheus text exposition, HTTP 200

GET /work?scenario=ok
  → HTTP 200, độ trễ khoảng 25ms

GET /work?scenario=slow
  → HTTP 200, độ trễ khoảng 400ms

GET /work?scenario=error
  → HTTP 503, độ trễ khoảng 60ms
```

Ứng dụng không tạo ngẫu nhiên status; **k6 quyết định** xác suất từng scenario. Điều này cho phép so xác suất nguồn tạo tải với số 5xx ghi nhận.

### 4.4. Bảo toàn metric contract

Tên metric là một hợp đồng:

```text
demo_http_requests_total{route="/work",method="GET",status="200|503|400|500"}
demo_http_request_duration_seconds_bucket{route="/work",method="GET",le="..."}
demo_http_request_duration_seconds_sum{route="/work",method="GET"}
demo_http_request_duration_seconds_count{route="/work",method="GET"}
```

Giá trị `job="demo-api"` được Prometheus gắn khi scrape; nó **không** phải label do Python client phải viết sẵn. K6 `phase`/`scenario` có thể xuất ở k6 summary nhưng không nằm trong server metrics để tránh thêm cardinality không cần thiết.

## 5. Viết ứng dụng HTTP được instrument bằng Counter + Histogram

### 5.1. File `app/requirements.txt`

```text
prometheus-client==0.21.1
```

Phiên bản cố định để lab dễ tái lập; nếu dùng bản mới theo policy, kiểm tra API `Counter`/`Histogram`/`generate_latest` tương ứng và ghi lại phiên bản.

### 5.2. File `app/app.py`

```python
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)


# Counter tự động xuất ra metric tên demo_http_requests_total.
# Label status là HTTP status code có tập giá trị hữu hạn trong lab.
REQUESTS = Counter(
    "demo_http_requests",
    "Completed HTTP /work requests by route, method and status",
    ["route", "method", "status"],
)

# Một observation = thời gian xử lý của một lần GET /work.
# Bucket units luôn là seconds.
DURATION = Histogram(
    "demo_http_request_duration_seconds",
    "Server-side time spent serving HTTP /work requests",
    ["route", "method"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0),
)

# Khởi tạo những series bounded để có 0 thay vì absent trước lỗi đầu.
for code in ("200", "400", "500", "503"):
    REQUESTS.labels(route="/work", method="GET", status=code).inc(0)
DURATION.labels(route="/work", method="GET")


class Handler(BaseHTTPRequestHandler):
    # Không ghi log từng request khi đo tải, tránh console I/O noise.
    def log_message(self, format, *args):
        pass

    def send_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/metrics":
            payload = generate_latest()
            self.send_bytes(200, payload, CONTENT_TYPE_LATEST)
            return

        if parsed.path == "/healthz":
            self.send_bytes(
                200,
                b'{"status":"ok"}',
                "application/json",
            )
            return

        if parsed.path != "/work":
            self.send_bytes(
                404, b'{"error":"not found"}', "application/json"
            )
            return

        start = time.perf_counter()
        status = 500
        try:
            params = parse_qs(parsed.query)
            scenario = params.get("scenario", ["ok"])[0]

            if scenario == "ok":
                time.sleep(0.025)
                status = 200
            elif scenario == "slow":
                time.sleep(0.400)
                status = 200
            elif scenario == "error":
                time.sleep(0.060)
                status = 503
            else:
                status = 400

            body = json.dumps(
                {"scenario": scenario, "status": status}
            ).encode("utf-8")
            self.send_bytes(status, body, "application/json")
        finally:
            elapsed = time.perf_counter() - start
            REQUESTS.labels(
                route="/work", method="GET", status=str(status)
            ).inc()
            DURATION.labels(
                route="/work", method="GET"
            ).observe(elapsed)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("demo-api listening on :8000", flush=True)
    server.serve_forever()
```

### 5.3. Những điểm quan trọng của instrumentation

1. `Counter("demo_http_requests",...)` tạo exposition `demo_http_requests_total` (Python client quản lý hậu tố `_total`).
2. `DURATION.observe(elapsed)` ghi **một observation** cho mọi request `/work` xử lý, gồm 200, 400, 503 và các lỗi handler chưa lường trước.
3. `time.perf_counter()` là đồng hồ monotonic phù hợp đo duration; không lấy `datetime.now()` làm thời lượng.
4. `/metrics` và `/healthz` không làm tăng request Counter, vì được xử lý trước `/work`.
5. `scenario` không được làm label; người học không thể kết luận lỗi nào đến từ k6 pha nào chỉ bằng series labels — phải căn theo timeline hoặc tách source nếu bài toán thực cần.
6. `ThreadingHTTPServer` là HTTP server đơn giản cho lab, **không** phải stack triển khai production hay benchmark hiệu năng framework. Kết quả chỉ dùng để học đo lường.
7. `finally` vẫn cập nhật metric nếu lúc ghi response xảy ra exception; Counter đo handler attempt/completion trong process, không bảo đảm client đã nhận payload.
8. Metrics trong process sẽ reset khi container/app restart; Prometheus `rate` trên Counter có khả năng xử lý reset, nhưng bảng kết quả vẫn nên ghi restart.

### 5.4. Nhận diện hạn chế của code mẫu

Code không có request queue instrumentation, request IDs, distributed tracing, TLS termination, load balancing, client retries hoặc background jobs. Histogram đo thời gian **handler server-side**, không gồm hàng đợi trước khi handler được gọi. Nếu cần “user-perceived latency”, dùng k6/real-user monitoring riêng.

Nếu `self.wfile.write` lỗi, metric vẫn cập nhật qua `finally`; có thể là network failure mà HTTP status client quan sát khác với status handler định gửi. Đây là một nguồn chênh lệch quan trọng giữa **client-side failures** và **server-side 5xx**.

### 5.5. File `app/Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

Tất cả dependencies chỉ phục vụ lab; trong môi trường yêu cầu supply-chain controls, pin image digest, dùng internal registry, non-root user, image scan và SBOM.

### 5.6. Kiểm tra output kỳ vọng của `/metrics`

Sau khi gọi một request `/work?scenario=ok`, một bản exposition rút gọn có dạng:

```text
# HELP demo_http_requests_total Completed HTTP /work requests...
# TYPE demo_http_requests_total counter
demo_http_requests_total{route="/work",method="GET",status="200"} 1
demo_http_requests_total{route="/work",method="GET",status="503"} 0

# HELP demo_http_request_duration_seconds Server-side time...
# TYPE demo_http_request_duration_seconds histogram
demo_http_request_duration_seconds_bucket{route="/work",method="GET",le="0.05"} 1
demo_http_request_duration_seconds_bucket{route="/work",method="GET",le="0.3"} 1
demo_http_request_duration_seconds_bucket{route="/work",method="GET",le="+Inf"} 1
demo_http_request_duration_seconds_count{route="/work",method="GET"} 1
demo_http_request_duration_seconds_sum{route="/work",method="GET"} 0.0257
```

`0.0257` là **giá trị giả định**, không phải số đo đã chạy. Các bucket giữa `0.05` và `+Inf` cũng được expose nhưng được lược bỏ trong ví dụ. Số Counter `200=1` giả định đây là request duy nhất và ứng dụng chưa restart.

### 5.7. Đơn vị seconds không được nhầm với milliseconds

Histogram base name kết thúc `_seconds`, buckets như `0.3` là **0.3 giây = 300ms**. Khi xây Grafana panel, đặt unit `seconds (s)` hoặc nhân kết quả p95 với 1000 rồi đặt milliseconds, **không** vừa nhân 1000 vừa hiển thị seconds.

## 6. Dựng môi trường bằng Docker Compose

### 6.1. File `compose.yaml`

```yaml
services:
  demo-api:
    build:
      context: ./app
    ports:
      - "127.0.0.1:8000:8000"
    mem_limit: 512m
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5

  prometheus:
    image: prom/prometheus:v3.5.0
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus_data:/prometheus
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--storage.tsdb.retention.time=1d"
    depends_on:
      demo-api:
        condition: service_healthy

  k6:
    image: ghcr.io/grafana/k6:0.54.0
    profiles:
      - load
    volumes:
      - ./k6/load.js:/scripts/load.js:ro
    environment:
      BASE_URL: http://demo-api:8000
    command:
      - run
      - /scripts/load.js
    depends_on:
      demo-api:
        condition: service_healthy

volumes:
  prometheus_data:
```

### 6.2. Vì sao bind vào localhost?

`127.0.0.1:8000:8000` và `127.0.0.1:9090:9090` chỉ publish host ports trên loopback IPv4 của máy chạy Docker. Các containers vẫn có thể giao tiếp qua mạng Compose theo tên service. **Không thay thành `0.0.0.0` hoặc bỏ prefix một cách tùy tiện** nếu môi trường không cho phép host khác gọi lab.

Trên Docker Desktop hoặc một số môi trường remote Docker engine, cách publish host IP có thể khác; xác minh port reachability bằng công cụ/network policy của host.

### 6.3. Lý do k6 dùng `profiles`

`k6` nằm trong profile `load` để `docker compose up -d` thường không tự tạo tải. Chỉ chạy khi người học gọi tường minh `docker compose run --rm k6`, giúp ngăn một lần khởi động stack vô tình bắn tải.

### 6.4. Nguồn Prometheus persistent trong lab

`prometheus_data` là **named volume** chứa TSDB giữa các lần restart stack; một lần demo tiếp theo có thể thấy dữ liệu cũ trong cùng retention 1 ngày. Vì vậy nên ghi test start UTC hoặc tạo Compose project riêng cho mỗi lab để không nhầm dữ liệu. Không tự động `down -v` ở production; xóa volume là thao tác có thể gây mất dữ liệu.

### 6.5. Version pin

Các tags `prom/prometheus:v3.5.0` và `ghcr.io/grafana/k6:0.54.0` dùng làm ví dụ có version cụ thể, **không phải khuyến nghị vận hành bản mới nhất**. Khi học viên triển khai thật, kiểm tra image availability, policies/security patches, CLI compatibility và pin digest theo môi trường. Không dùng `latest` trong các bài benchmark có yêu cầu tái lập.

### 6.6. Resource ceiling không phải benchmark cap tổng

`mem_limit:512m` giới hạn riêng service demo-api. k6 và Prometheus vẫn dùng tài nguyên host. Nếu máy lab nhỏ hoặc resource pressure, giảm `rate`/`preAllocatedVUs`, không tăng ngưỡng đến khi OOM. Không chạy test song song với production workloads trên cùng server.

### 6.7. Thứ tự khởi động

Trong thư mục `prometheus-load-lab/` chứa `compose.yaml` và các tệp mẫu:

```bash
docker compose config
docker compose up -d --build demo-api prometheus
docker compose ps
```

`docker compose config` validate Compose schema, **không validate Prometheus rules hoặc ứng dụng Python**; phải dùng `promtool` và health checks riêng.

### 6.8. Kiểm tra logs có chọn lọc

```bash
docker compose logs --tail=80 demo-api
docker compose logs --tail=80 prometheus
```

Không dump log toàn bộ khi đang chạy load dài nếu log có dữ liệu nhạy cảm/console I/O làm ảnh hưởng hiệu năng.

### 6.9. Dừng stack đúng phạm vi

```bash
docker compose stop
docker compose down
```

`down` không xóa named volume theo mặc định. Không dùng `docker system prune --volumes` hoặc `docker compose down -v` khi chưa xác định dữ liệu lab nào có thể xóa.

## 7. Cấu hình Prometheus scrape và rule files

### 7.1. File `prometheus/prometheus.yml`

```yaml
global:
  scrape_interval: 5s
  scrape_timeout: 4s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: demo-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - demo-api:8000
        labels:
          service: demo-api
          environment: lab

  - job_name: prometheus-self
    static_configs:
      - targets:
          - localhost:9090
```

`scrape_interval:5s` được chọn **chỉ cho lab ngắn** để có nhiều samples phục vụ biểu đồ; production thường cần cân đối 15s/30s/60s hoặc policy tổ chức. `scrape_timeout` phải nhỏ hơn interval. `evaluation_interval:15s` giúp recording/alerting rules có tick thường xuyên nhưng không cần evaluate mỗi request.

### 7.2. Target name bên trong Docker network

Prometheus container gọi `demo-api:8000/metrics`. Prometheus `localhost:9090` là **chính container Prometheus** để self-scrape. Dùng `localhost:8000` trong Prometheus container sẽ sai vì service demo-api nằm ở container khác.

### 7.3. Metric labels bổ sung của scrape

Python instrument `route`, `method`, `status`; Prometheus thêm `job="demo-api"`, `instance="demo-api:8000"`, `service="demo-api"`, `environment="lab"`. Khi viết query, dùng `job,route` hoặc các labels phù hợp; đừng dựa vào label `phase` — Python không phát label đó.

### 7.4. Rule files có thể để trống ban đầu?

Compose đã mount `/etc/prometheus/rules.yml` từ host; file này phải **tồn tại** trước khi start container. Để chạy riêng phần scrape trước khi làm rules, có thể đặt:

```yaml
groups: []
```

Sau đó thêm rule definitions ở mục 16 và reload/restart Prometheus **trong lab**. Với config hiện tại không bật lifecycle endpoint, cách đơn giản là `docker compose restart prometheus` sau khi cập nhật rule file; có thể dùng SIGHUP nếu quản trị viên kiểm soát process. Không khuyên bật `--web.enable-lifecycle` công khai.

### 7.5. Vì sao cần self-scrape?

Người học nên theo dõi cả sức khỏe công cụ đo:

```promql
up{job="prometheus-self"}

rate(prometheus_tsdb_head_samples_appended_total[5m])

rate(prometheus_rule_evaluation_failures_total[5m])
```

Một dashboard traffic nhìn trống có thể do Prometheus/TSDB/rule engine gặp lỗi, không phải chắc chắn service không có traffic.

### 7.6. Xác minh scrape target

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Tìm job `demo-api`, `health="up"`, `lastScrape` và `lastError`. Trong expression browser:

```promql
up{job="demo-api"}
```

Kỳ vọng trả **một series value 1**. Nếu `up=0`, target discovered nhưng scrape fail. Nếu **không có series `up`**, kiểm tra config/target discovery/job labels trước khi kết luận.

### 7.7. API query và timestamp

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="demo-api"}'
```

HTTP API trả `resultType="vector"` và các metric labels/value tại evaluation timestamp. Để so ba phases sau này, có thể dùng `query_range` với `start`/`end` UTC cụ thể; đừng so hai “now” khác nhau rồi gọi là chênh lệch đo lường.

### 7.8. Xác minh metric names

```promql
demo_http_requests_total{job="demo-api"}

demo_http_request_duration_seconds_bucket{job="demo-api"}

demo_http_request_duration_seconds_count{job="demo-api"}
```

Sau khi container lên, Counter 200/400/500/503 được init ở 0 và histogram child đã init, nên người học có thể thấy series trước khi tạo tải. Nếu thiếu, kiểm tra `/metrics` trực tiếp và scrape target/metric relabeling trước khi đổi PromQL.

### 7.9. Kiểm tra sample type

Các series `_bucket/_sum/_count` của **classic histogram** là **float Counters**. Query quantile dùng `sum by (le) (rate(_bucket[5m]))`; không dùng native histogram query `histogram_quantile(0.95, rate(demo_http_request_duration_seconds[5m]))` nếu client chưa expose native histogram samples.

### 7.10. Không trộn metrics từ hai lab chạy cùng tên

Nếu hai Compose projects hoặc HA replicas bị scrape chung với `job="demo-api"`, aggregation `sum by(job)` sẽ gộp nhiều services. Khi muốn project isolated, dùng labels `environment`/`instance` và target selectors đầy đủ. Với nhiều replicas của cùng service, tổng throughput có thể cộng, nhưng histogram quantiles phải aggregate buckets đúng.

## 8. Smoke test trước khi sinh tải

### 8.1. Gọi health

```bash
curl -i 'http://127.0.0.1:8000/healthz'
```

Expected HTTP 200 JSON `{"status":"ok"}`. Đây là health handler riêng, chưa chứng minh mọi metrics đã được Prometheus scrape.

### 8.2. Gọi ba scenarios thủ công

```bash
curl -i 'http://127.0.0.1:8000/work?scenario=ok'
curl -i 'http://127.0.0.1:8000/work?scenario=slow'
curl -i 'http://127.0.0.1:8000/work?scenario=error'
```

Expected HTTP codes lần lượt **200 / 200 / 503** và độ trễ chậm hơn ở `slow`. Chỉ gọi vài requests tại localhost, không cần load generator.

### 8.3. Kiểm tra Counter tăng

```bash
curl -fsS 'http://127.0.0.1:8000/metrics'
```

Tìm:

```text
demo_http_requests_total{route="/work",method="GET",status="200"}
demo_http_requests_total{route="/work",method="GET",status="503"}
demo_http_request_duration_seconds_count{route="/work",method="GET"}
```

Nếu đã gửi hai HTTP 200 và một HTTP 503 (không có requests trước), tổng Counter phải tăng 3; histogram `count` cũng tăng 3. Nếu values không khớp, kiểm tra có requests khác/restart giữa chừng hoặc phiên bản process bạn đang gọi.

### 8.4. Một HTTP 503 là intentional trong smoke test

`curl -f` trả exit nonzero khi HTTP 503, nên trong smoke step lỗi kỳ vọng hãy dùng `curl -i` hoặc `curl -s -o ... -w '%{http_code}'` để xem status, không coi command nonzero là infrastructure failure khi scenario cố ý là 503.

### 8.5. Kiểm tra Prometheus sau hai scrapes

```promql
up{job="demo-api"}

demo_http_requests_total{job="demo-api",status="503"}

demo_http_request_duration_seconds_bucket{job="demo-api",le="0.5"}
```

Sau ít nhất hai scrapes, có thể dùng `rate` với range đủ dài; ngay sau startup, query `rate(...[5m])` có thể empty hoặc chưa ổn định do ít samples. Không gán empty instant vector thành 0 nếu Prometheus chưa đủ dữ liệu.

### 8.6. Kiểm tra labels

Với bảng raw `/metrics` và query `demo_http_requests_total`, so:

- Python side: route/method/status.
- Prometheus side: thêm job/instance/service/environment.
- K6 side: phase/scenario có thể có trong k6 summary nhưng **không** tự xuất sang Prometheus application metrics.

Đây là bài thực hành **nhận diện provenance của nhãn** trước khi viết dashboard.

## 9. Tạo tải ba pha bằng k6 constant-arrival-rate

### 9.1. Vì sao chọn arrival rate thay vì chỉ tăng virtual users?

Trong một **closed model**, cố định số VUs thì request rate phụ thuộc thời gian hoàn tất request. Khi service chậm đi, mỗi VU phải chờ response rồi mới lặp, vì vậy RPS có thể giảm dù tải nhu cầu của người dùng thật không giảm.

`constant-arrival-rate` là **open model**: k6 cố bắt đầu một số iterations được cấu hình theo đơn vị thời gian **độc lập với latency**, miễn còn VUs rảnh. Điều này phù hợp khi muốn kiểm tra phản ứng của service trước arrival-rate mục tiêu.

**Hạn chế bắt buộc đo:** nếu không đủ VUs hoặc máy tạo tải bị nghẽn, k6 ghi `dropped_iterations` và thực tế có thể **không đạt** arrival rate mục tiêu.

### 9.2. Chiến lược phân phối xác suất

Pha degraded:

```text
Random draw u uniform [0,1)
if u < 0.15         → scenario=error → HTTP 503
else if u < 0.35    → scenario=slow  → HTTP 200, ~400ms
else                → scenario=ok    → HTTP 200, ~25ms

P(error)=0.15
P(slow)=0.20
P(ok)=0.65
```

`error` và `slow` **loại trừ nhau** trong ví dụ. Do vậy tỷ lệ slow ~20% của **tổng** requests, không phải 20% trong các requests còn thành công.

### 9.3. File `k6/load.js`

```javascript
import http from "k6/http";
import { check } from "k6";

const BASE = __ENV.BASE_URL || "http://demo-api:8000";

export const options = {
  discardResponseBodies: true,
  summaryTrendStats: ["avg", "p(50)", "p(95)", "p(99)", "max"],
  thresholds: {
    // Nếu load generator không đạt lịch gửi, coi đây là phép đo
    // cần điều tra, không tự làm ngơ.
    dropped_iterations: ["count==0"],
  },
  scenarios: {
    baseline: {
      executor: "constant-arrival-rate",
      exec: "baseline",
      startTime: "0s",
      rate: 10,
      timeUnit: "1s",
      duration: "3m",
      preAllocatedVUs: 20,
      gracefulStop: "0s",
    },
    degraded: {
      executor: "constant-arrival-rate",
      exec: "degraded",
      startTime: "3m",
      rate: 20,
      timeUnit: "1s",
      duration: "7m",
      preAllocatedVUs: 40,
      gracefulStop: "0s",
    },
    recovery: {
      executor: "constant-arrival-rate",
      exec: "recovery",
      startTime: "10m",
      rate: 10,
      timeUnit: "1s",
      duration: "6m",
      preAllocatedVUs: 20,
      gracefulStop: "0s",
    },
  },
};

function oneRequest(kind, phase) {
  const expectedStatus = kind === "error" ? 503 : 200;
  const response = http.get(
    BASE + "/work?scenario=" + kind,
    {
      timeout: "3s",
      tags: { phase: phase, requested_kind: kind },
    }
  );

  // Check thành công nghĩa là status ĐÚNG KỊCH BẢN,
  // không có nghĩa mọi request đều là HTTP 2xx.
  check(response, {
    "response status matches intentional scenario": (r) =>
      r.status === expectedStatus,
  });
}

export function baseline() {
  oneRequest("ok", "baseline");
}

export function degraded() {
  const u = Math.random();
  const kind = u < 0.15 ? "error" : u < 0.35 ? "slow" : "ok";
  oneRequest(kind, "degraded");
}

export function recovery() {
  oneRequest("ok", "recovery");
}
```

### 9.4. Vì sao không có `sleep()` ở cuối iteration?

Arrival-rate executor đã tự định nhịp `rate`/`timeUnit`. Thêm `sleep(1)` ở cuối script làm VU bị giữ lâu hơn, có thể gây `dropped_iterations` mà không tăng ích lợi về mô hình tải. Đây là hướng dẫn chính thức của k6 cho arrival-rate executors.

### 9.5. Vì sao không đặt `http_req_failed: ["rate<0.01"]`?

Trong pha degraded, **503 là chủ động**; built-in k6 `http_req_failed` có thể coi 503 là failed response theo expected-response defaults. Threshold toàn test dưới 1% sẽ **FAIL như dự kiến**, không chứng minh lỗi ngoài ý muốn.

Chúng ta dùng:

- `check(response.status === expectedStatus)` để xác minh service trả **đúng status đã yêu cầu**.
- `http_req_failed` để đo tỷ lệ HTTP/network failures theo semantics k6.
- `dropped_iterations` để biết generator đã không bắt đầu đủ iterations.
- **Prometheus 5xx Counter** để đo lỗi quan sát từ server.

Nếu mở rộng test CI, nên đặt phase-specific thresholds hoặc custom metrics phân biệt **intentional error** với unexpected transport/app failures; không tắt toàn bộ failure checks.

### 9.6. `preAllocatedVUs` là capacity của load generator

Ví dụ degraded rate 20/s, slow request khoảng 0.4s và các request khác nhanh hơn. VUs cần thiết tương quan với **arrival rate × iteration duration** (Little's Law là xấp xỉ điều kiện ổn định), cộng buffer cho jitter. `preAllocatedVUs:40` là **mức dư giả cho lab**, không nói service phải có 40 users đồng thời hay CPU cần 40 cores.

Nếu k6 tăng `dropped_iterations`, điều tra CPU/network latency, VU allocation và target saturation. **Không** tự đổi target rate từ 20 xuống 10 rồi báo test “đạt 20”.

### 9.7. Tại sao không đặt `maxVUs`?

Theo k6 docs, dynamic allocation tới `maxVUs` có overhead và có thể làm kết quả đo thiếu ổn định. Trong lab ta pre-allocate đủ VUs, giữ ceiling cố định. Nếu muốn thử `maxVUs` để tìm capacity cần thêm, đó là **thí nghiệm riêng**, phải ghi config và so `dropped_iterations`.

### 9.8. `gracefulStop: "0s"` ảnh hưởng biên pha

Vì k6 scenarios bắt đầu tiếp nhau tại 3m và 10m, đặt `gracefulStop: "0s"` nhằm tránh chúng tiếp tục chạy sau khi kết thúc thời lượng. Một vài requests **đang in-flight** ở đúng biên có thể bị hủy; do đó counts và error ratio ở vài giây chuyển pha không cần khớp lý thuyết chính xác. Khi cần phép đo yên ổn, phân tích **plateau bên trong pha**, không đánh giá chính những boundary seconds.

### 9.9. Lịch tải

| Khoảng tính từ test start | Scenario | Target | Expected HTTP behavior |
|---|---|---:|---|
| 0–3 phút | baseline | 10 req/s | ~100% 200, nhanh |
| 3–10 phút | degraded | 20 req/s | ~15% 503, ~20% slow 200 |
| 10–16 phút | recovery | 10 req/s | ~100% 200, nhanh |

### 9.10. Cảnh báo về client timeout

`timeout:"3s"` là giới hạn mỗi k6 request. Nếu server quá tải và request vượt thời gian này, client có thể báo timeout; Python handler có thể vẫn xử lý rồi ghi metrics sau đó. Đó là **network/timeout failure** riêng với intended 503, và cần đối chiếu cả phía k6/Prometheus. Nếu nhiều timeouts trong lab nhỏ, dừng hoặc giảm tải theo tiêu chí an toàn.

### 9.11. Xác suất không đảm bảo counts tuyệt đối

Ở degraded target 20/s × 7m = **8.400 iterations dự kiến**. Expected intentional errors ~`8.400×0.15=1.260`, slow requests ~`8.400×0.20=1.680`, nhưng số thực dao động theo random draws và các iterations không được bắt đầu/hoàn tất. Không xem thiếu 20 intentional errors là bug nếu interval confidence phù hợp.

### 9.12. Một k6 iteration có đúng một request

Đây là contract quan trọng để đối chiếu `k6 iterations` và HTTP request counts. Nếu sau này thêm token/auth request trước `/work`, `iterations/s` vẫn 20 nhưng `http_reqs/s` có thể 40. Hãy ghi số requests/iteration trong biên bản.

## 10. Chạy bài thực hành và ghi các mốc thời gian

### 10.1. Bắt đầu test có kiểm soát

Sau khi `demo-api` và Prometheus đã healthy, từ thư mục Compose lab:

```bash
docker compose run --rm k6
```

Đây là một lệnh chạy **16 phút** theo cấu hình bài; không chạy nếu chưa xác nhận mục tiêu **localhost lab**, tài nguyên và quyền thử tải.

### 10.2. Xác nhận URL nguồn tải

Trong Compose, `BASE_URL=http://demo-api:8000`. Không đặt `BASE_URL` thành production URL hoặc arbitrary public domain. Nếu chạy k6 trực tiếp trên host, giá trị tương đương là `http://127.0.0.1:8000`; nhưng địa chỉ host không dùng nguyên cho container k6.

### 10.3. Chụp UTC start

```bash
date -u
```

Trên Windows PowerShell người học có thể dùng `Get-Date -AsUTC` nếu shell hỗ trợ, hoặc `(Get-Date).ToUniversalTime()`. Dấu thời gian UTC giúp nối k6 phase timeline với Prometheus TSDB query_range.

### 10.4. Tính ba mốc chuyển pha

Giả sử test bắt đầu lúc **10:00:00 UTC**:

```text
10:00:00 → baseline start
10:03:00 → degraded start
10:10:00 → recovery start
10:16:00 → test ends
```

Đây là **mốc minh họa**, không phải timestamp đã chạy. Trong thực nghiệm, ghi giờ từ k6 thực tế, có thể lệch một ít do container startup/scheduling và `gracefulStop`.

### 10.5. Tránh tự tạo request ngoài bài khi đang đo

Những request `curl /work` người học chạy thêm sẽ tăng Counter và Histogram, khiến tỷ lệ 503/p95 sai khỏi kỳ vọng k6. Trong pha đo chính, chỉ dùng Prometheus query endpoints, `/metrics` hoặc health; không gửi `/work` thủ công. `/metrics` và `/healthz` không được instrument trong application Counter theo code mẫu.

### 10.6. Quan sát không can thiệp

Trong một cửa sổ khác:

```promql
up{job="demo-api"}

sum by (job, route) (
  rate(demo_http_requests_total{job="demo-api"}[1m])
)
```

`[1m]` dùng để thấy thay đổi pha nhanh hơn, nhưng nhiễu hơn `[5m]`. Phần báo cáo SLO chính nên dùng `[5m]`/recorded series, ghi rõ query window.

### 10.7. Dùng Prometheus graph với cửa sổ tối thiểu đủ dài

Chọn time range ít nhất **20 phút** để thấy toàn bộ 16 phút và warm-up, phù hợp scrape 5s. Grafana dashboard có thể dùng `$__rate_interval` cho rate panel, nhưng để so ba pha trong bài, **cố định `[5m]`** giúp tránh dashboard tự đổi window khi zoom.

### 10.8. Đọc k6 summary

Các metric quan trọng:

```text
iterations
http_reqs
http_req_duration (avg,p50,p95,p99,max)
http_req_failed
checks
dropped_iterations
vus / vus_max
```

Không so p95 toàn bộ 16 phút với p95 Prometheus 5 phút tại một thời điểm; hai đại lượng dùng **hai quần thể/cửa sổ thời gian khác nhau**.

### 10.9. Xác nhận load generator không bỏ lịch

Nếu `dropped_iterations>0`:

1. Kết quả đạt target rate chưa?
2. VUs bị thiếu hay server response quá chậm?
3. CPU/RAM của k6 host/container có đủ?
4. Network/DNS/timeout có lỗi?

Chỉ sau khi xử lý nguyên nhân, mới kết luận về khả năng chịu tải của ứng dụng. `dropped_iterations` đo các iterations **không được chạy**, không trực tiếp là HTTP 503 từ server.

### 10.10. Warm-up và scrape window

Trong vài phút đầu tiên, `rate(...[5m])` có thể chưa ổn định do cold start và số samples ít. Khi degraded bắt đầu, `rate[5m]` trộn baseline/degraded trong tối đa khoảng 5 phút; khi recovery bắt đầu, trộn degraded/recovery tương tự. Vì vậy:

**Không đánh giá incident “không tạo lỗi” chỉ vì 30 giây đầu của degraded chưa đạt 15% trên `[5m]`.**

### 10.11. Ghi snapshot không sửa dữ liệu

Tại các mốc gần:

```text
baseline late         ≈ t+02:30
degraded early        ≈ t+04:00
degraded plateau      ≈ t+08:30
recovery early        ≈ t+11:00
recovery settled      ≈ t+15:30
```

Lưu query timestamp UTC, labels và values. Không chép “expected ~15%” vào cột actual nếu không có số PromQL thực.

### 10.12. Kết thúc phép đo

Sau khi k6 hoàn thành:

```bash
docker compose ps
docker compose logs --tail=80 demo-api
docker compose logs --tail=80 prometheus
```

Kiểm tra ứng dụng vẫn healthy, không có restart/OOM, target `up=1`. Nếu process restart trong lúc thử, xử lý Counter resets khi đọc `rate` và ghi incident vào báo cáo.

## 11. Đo lưu lượng (traffic) bằng Counter và `rate`

### 11.1. Counter raw không phải RPS

```promql
demo_http_requests_total{job="demo-api"}
```

Metric này là số requests tích lũy **từ khi process khởi động** cho mỗi label set, có thể reset khi restart. Một giá trị 10.000 không cho biết dịch vụ đang xử lý 10 hay 100 requests/s.

### 11.2. Total requests/s

```promql
sum by (job, route) (
  rate(
    demo_http_requests_total{
      job="demo-api",
      route="/work"
    }[5m]
  )
)
```

**Ý nghĩa:** tổng tốc độ tăng Counter từ mọi status và instances theo job/route trong 5 phút gần nhất. Unit **requests/s**. Trong lab có một target, expected plateau baseline gần 10/s và degraded gần 20/s.

### 11.3. Thứ tự quan trọng: `rate` trước `sum`

**Nên dùng:**

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

**Không nên:**

```promql
rate(
  (sum by(job,route)(demo_http_requests_total))[5m:]
)
```

Biểu thức thứ hai dùng subquery của tổng Counter; reset một instance có thể bị che bởi Counter khác tăng, gây kết quả sai và tốn query hơn. Theo khuyến nghị Prometheus, **`rate` trên từng Counter trước khi aggregation**.

### 11.4. RPS theo HTTP status

```promql
sum by (job, route, status) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

Trong degraded, expected một đường HTTP 200 gần **17 requests/s**, HTTP 503 gần **3 requests/s**, nếu 20/s đạt và lỗi ~15%. Giá trị quan sát phụ thuộc phân phối ngẫu nhiên, scrape/rate window và request cancellations.

### 11.5. RPS theo instance

```promql
sum by (job, instance) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

Trong lab một replica chỉ có một đường. Nếu scale demo-api thành nhiều instances và Prometheus scrape từng instance, metric này giúp phát hiện imbalance. Không lấy `sum without(instance)` rồi kết luận traffic phân phối đều.

### 11.6. So `rate[1m]` với `rate[5m]`

```promql
sum(rate(demo_http_requests_total{job="demo-api"}[1m]))

sum(rate(demo_http_requests_total{job="demo-api"}[5m]))
```

- `[1m]` phản ứng nhanh khi đổi pha nhưng dễ nhiễu hơn.
- `[5m]` giảm nhiễu nhưng thay đổi được làm mượt qua 5 phút.
- `[30m]` không phù hợp để đánh giá riêng từng pha của test 16 phút vì sẽ trộn mọi pha.

**Không** so hai panel có windows khác nhau rồi gọi đường nào cao hơn là “Prometheus bị lỗi”.

### 11.7. Vì sao không dùng `increase` làm RPS?

```promql
sum(
  increase(demo_http_requests_total{job="demo-api"}[5m])
)
```

Unit là **số requests tăng xấp xỉ trong 5 phút**, không phải requests/s. Nếu muốn RPS, dùng `rate`; nếu muốn ước lượng request count trong khoảng 5 phút, `increase` hợp lý. `increase` có extrapolation, có thể trả số lẻ dù Counter gốc đếm nguyên.

### 11.8. Raw Counter reset không phá `rate` như thế nào?

Ví dụ một series:

```text
time:     10:00   10:01  10:02   10:03
counter:   2000    2600     100     700
                           restart
```

`rate` nhận biết Counter reset và xử lý theo thuật toán PromQL. Nhưng nếu process mất hoàn toàn metrics hoặc label set thay đổi, không thể “khôi phục” requests đã không được đo. Ghi restart timestamp trong báo cáo.

### 11.9. Vì sao `count(demo_http_requests_total)` không phải traffic?

```promql
count(demo_http_requests_total{job="demo-api"})
```

trả **số time series đang được chọn**, ví dụ 4 status labels (200/400/500/503), không trả số requests. Đây là lỗi nhầm giữa **series cardinality** và **số sự kiện**.

### 11.10. Không đồng nhất RPS với server CPU

RPS tăng 2× không đảm bảo CPU tăng 2×: trong mô phỏng, phần lớn delay là `time.sleep` nên có thể tăng concurrency/latency mà CPU không tăng tương ứng. Trong dịch vụ thật, IO wait, caching, retries, queueing và background jobs làm quan hệ không tuyến tính.

### 11.11. Traffic ≠ accepted traffic

K6 có thể có:

```text
target arrival rate = 20 iterations/s
dropped_iterations = 0
client http_reqs/s  ≈ 20
Prometheus /work RPS ≈ 19.5–20.5
```

Một chênh lệch nhỏ có thể do window/boundary/extrapolation. Nếu client báo 20 req/s mà server chỉ 15 req/s kéo dài, kiểm tra network timeouts/retries, HTTP endpoints khác, proxy drop/503 trước handler và metric instrumentation, không coi máy chủ đang nhận đủ 20.

### 11.12. Query range để chụp lịch sử

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by(job,route)(rate(demo_http_requests_total{job="demo-api"}[5m]))' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:16:00Z' \
  --data-urlencode 'step=15s'
```

UTC values **minh họa**, thay bằng timestamps của lượt chạy thật. `step=15s` là độ phân giải trả kết quả, không làm Prometheus có sample scrape mỗi 15s nếu thực tế đã cấu hình khác.

### 11.13. Các trường hợp `rate` có thể rỗng

- Chưa đủ **hai samples** trong range.
- Selector labels không match (sai `job`/`route`).
- Series stale hoặc target scrape fail.
- Process mới start và vừa đổi labels.
- Recording/query đang evaluate ở timestamp trước lúc series xuất hiện.

Không dùng `or vector(0)` để che tất cả no-data rồi báo “traffic=0 và hệ thống khỏe”.

### 11.14. Bảng tính từ số request lý thuyết

| Pha | Thời lượng | Target RPS | Expected requests nếu đạt tải |
|---|---:|---:|---:|
| Baseline | 180s | 10/s | 1.800 |
| Degraded | 420s | 20/s | 8.400 |
| Recovery | 360s | 10/s | 3.600 |
| **Tổng** | **960s** | Thay đổi | **13.800** |

Đây là **expected attempts** dựa vào schedule và một request/iteration, không là số k6/Prometheus thực đã xác minh. Biên pha, canceled requests, dropped iterations hoặc downtime làm actual count khác.

## 12. Đo lỗi: rate 5xx, error ratio, tỷ lệ thành công và mẫu thiếu

### 12.1. Phân biệt numerator/denominator

Định nghĩa:

```text
Numerator E = số HTTP 5xx responses của /work
Denominator R = tất cả HTTP responses của /work
Error ratio   = E / R
Error percent = 100 * E / R
```

Server metric `demo_http_requests_total` đếm handler requests theo status. Client k6 có thể thấy transport failures không tạo status 5xx ở server — đó là phần **không nằm trong numerator 5xx server**.

### 12.2. 5xx requests/s

```promql
sum by (job, route) (
  rate(
    demo_http_requests_total{
      job="demo-api",
      route="/work",
      status=~"5.."
    }[5m]
  )
)
```

Expected ở degraded plateau gần **3 5xx/s** khi RPS đạt 20/s và error share 15%.

### 12.3. Error ratio

```promql
(
  sum by (job, route) (
    rate(
      demo_http_requests_total{
        job="demo-api",route="/work",status=~"5.."
      }[5m]
    )
  )
)
/
(
  sum by (job, route) (
    rate(
      demo_http_requests_total{
        job="demo-api",route="/work"
      }[5m]
    )
  )
)
```

Kết quả dạng **ratio**, ví dụ 0.15; Grafana có thể định dạng `Percent (0–1)` để hiển thị 15%. Nếu nhân 100 trước, dùng unit `Percent (0–100)`.

### 12.4. Error percentage

```promql
100 *
sum by (job, route) (
  rate(demo_http_requests_total{job="demo-api",status=~"5.."}[5m])
)
/
sum by (job, route) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

Unit **%**, expected degraded plateau gần 15%; baseline/recovery settled gần 0%.

### 12.5. Có mẫu 503 trước khi lỗi không?

Trong code `REQUESTS.labels(...status="503").inc(0)` tạo trước series Counter 503 ở 0. Đây là chi tiết **rất quan trọng**: nếu không khởi tạo trước, một service chưa từng có 503 có thể **không có time series 503**, và tổng numerator trở thành empty vector; phép chia ratio có thể empty thay vì 0.

Trong hệ thống thật, có thể:

- Khởi tạo các label combinations **bounded** với 0 nếu feasible.
- Hoặc dùng phép ghép/fallback rõ mục đích với labels và denominator được bảo toàn.
- Không tự áp dụng `or vector(0)` toàn cục gây mất job/route labels.

### 12.6. Không có traffic

Ngay cả khi series initialized, nếu total RPS=0:

```text
error rate   = 0
request rate = 0
ratio = 0/0 → NaN (hoặc empty do query semantics)
```

Không thể diễn giải “0% lỗi” như quality pass nếu **không có request nào**. Nên có **minimum traffic guard** và separate no-traffic observability.

### 12.7. Guard cho alert quan sát lỗi

```promql
(
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api",status=~"5.."}[5m])
  )
  /
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api"}[5m])
  )
  > 0.10
)
and on (job, route)
(
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api"}[5m])
  ) > 5
)
```

Nghĩa là chỉ có alert **nếu error ratio >10% và RPS >5** (ngưỡng lab). `and on(job,route)` giữ đúng alert label identity, không gộp nhầm jobs.

### 12.8. HTTP 4xx có phải lỗi?

Lab không cố tình tạo nhiều 4xx; nhưng `scenario` không hợp lệ sẽ trả HTTP 400. Nếu một ứng dụng thực xem 4xx từ user input là expected client behavior, nên báo riêng. Nếu 429 do server rate limiting hoặc 408 do gateway timeout, policy có thể xem là availability failure.

**Định nghĩa SLI trước**, rồi chọn `status=~"5.."` hay công thức khác — không mặc định “non-200 = server error”.

### 12.9. Business errors với HTTP 200

Một API có thể trả HTTP 200 JSON `{"success":false}`. Counter HTTP 5xx sẽ **không phát hiện business error** này. Trong sản phẩm thật, bổ sung Counter bounded như `business_operations_total{result="ok|rejected|failed"}` với semantics rõ ràng; không parse payload request/PII làm labels.

### 12.10. Expected số errors trong degraded

`8.400 × 0.15 = 1.260` intentional errors **trung bình kỳ vọng**. Trong một test có random độc lập với đủ 8.400 requests, standard error của tỷ lệ là xấp xỉ:

\[
\sqrt{\frac{p(1-p)}{n}}
= \sqrt{\frac{0.15\times0.85}{8400}}
\approx 0.0039
\]

tức khoảng **0,39 điểm phần trăm**; khoảng 95% theo xấp xỉ chuẩn ±0,76 điểm phần trăm. Đây chỉ là **dao động lấy mẫu ngẫu nhiên**, không bao gồm systematic bias do dropped iterations, connection failures, time windows và instrumentation gaps.

### 12.11. So error ratio qua hai cửa sổ

```promql
100 * sum(rate(demo_http_requests_total{status=~"5.."}[1m]))
    / sum(rate(demo_http_requests_total[1m]))

100 * sum(rate(demo_http_requests_total{status=~"5.."}[5m]))
    / sum(rate(demo_http_requests_total[5m]))
```

Trong 1 phút đầu degraded, `[1m]` tăng nhanh về ~15%, `[5m]` tăng dần vì còn baseline. Sau recovery ngược lại: `[1m]` gần 0 sớm hơn `[5m]`.

### 12.12. Vì sao ratio toàn lượt chạy khác ratio degraded?

Tổng expected 13.800 requests, expected 1.260 intentional 503, nên **error fraction của toàn lượt chạy**:

\[
\frac{1260}{13800} \approx 0.0913 = 9.13\%
\]

K6 `http_req_failed` toàn 16 phút có thể gần 9,1% (nếu không có transport failures), trong khi Prometheus `[5m]` **cuối pha degraded** gần 15%. Hai con số **không mâu thuẫn** vì time population khác nhau.

### 12.13. Một số request 503 có thể vẫn nhanh

Trong ứng dụng lab, 503 mất ~60ms, còn slow 200 ~400ms. Vì vậy một pha có **tỷ lệ lỗi cao** không nhất thiết có **p95 latency cao do các request lỗi**; p95 cao ở đây chủ yếu do slow 200. Không tự suy quan hệ nhân quả giữa errors và latency khi code tạo hai nhóm độc lập.

### 12.14. Tính success ratio đúng ngữ nghĩa

Nếu định nghĩa success là **không phải 5xx** trên handler:

```promql
1 -
(
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api",status=~"5.."}[5m])
  )
  /
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api"}[5m])
  )
)
```

Unit ratio. Nhưng **success fraction 85%** không có nghĩa 85% requests vừa successful **và** dưới 300ms; đó là **hai conditions khác nhau**, cần đo joint event nếu SLO yêu cầu cả hai.

## 13. Phân phối độ trễ: đọc classic histogram đúng cách

### 13.1. Histogram không phải một series số đơn lẻ

Với `Histogram("demo_http_request_duration_seconds",...)`, Python Prometheus client expose:

```text
demo_http_request_duration_seconds_bucket{...,le="0.01"}
demo_http_request_duration_seconds_bucket{...,le="0.025"}
demo_http_request_duration_seconds_bucket{...,le="0.05"}
demo_http_request_duration_seconds_bucket{...,le="0.1"}
demo_http_request_duration_seconds_bucket{...,le="0.2"}
demo_http_request_duration_seconds_bucket{...,le="0.3"}
demo_http_request_duration_seconds_bucket{...,le="0.5"}
demo_http_request_duration_seconds_bucket{...,le="1.0"}
demo_http_request_duration_seconds_bucket{...,le="2.0"}
demo_http_request_duration_seconds_bucket{...,le="+Inf"}
demo_http_request_duration_seconds_sum{...}
demo_http_request_duration_seconds_count{...}
```

Mỗi `_bucket` là **Counter tích lũy observations có duration ≤ le**. `_count` đếm tổng observations, `_sum` cộng durations (seconds). Chúng tăng theo thời gian và reset khi process restart.

### 13.2. Cumulative buckets không được cộng với nhau

Giả sử sau một khoảng test có 100 observations:

```text
le=0.05:   65
le=0.10:   80
le=0.30:   80
le=0.50:  100
le=+Inf:  100
```

Số requests ≤0.5s là **100**, không phải `65+80+80+100=325`. Tổng của nhiều buckets cộng dồn sẽ **đếm một request nhiều lần**.

### 13.3. Từ cumulative sang dải độc lập

Trong ví dụ 100 observations:

| Dải duration | Phép tính | Số observations |
|---|---:|---:|
| ≤0.05s | `bucket{le="0.05"}` | 65 |
| (0.05,0.1]s | `bucket{le="0.1"}-bucket{le="0.05"}` | 15 |
| (0.1,0.3]s | `bucket{le="0.3"}-bucket{le="0.1"}` | 0 |
| (0.3,0.5]s | `bucket{le="0.5"}-bucket{le="0.3"}` | 20 |
| >0.5s | `bucket{le="+Inf"}-bucket{le="0.5"}` | 0 |

Đây là phân phối **lý thuyết tương ứng xác suất k6**; trong thực nghiệm vẫn có jitter/runtime scheduling, nên values có thể nằm ở các buckets kề nhau.

### 13.4. Vì sao dùng `rate(_bucket[5m])`?

Raw buckets là Counters tích lũy từ startup. Để biết **phân phối requests đang xảy ra trong 5 phút**, dùng per-bucket rates:

```promql
sum by (job, route, le) (
  rate(
    demo_http_request_duration_seconds_bucket{
      job="demo-api",
      route="/work"
    }[5m]
  )
)
```

Result unit là observations/s với mỗi upper bound `le`. Các bucket rates vẫn **cumulative theo le**, không phải dải rời nhau.

### 13.5. Tổng observations/s

```promql
sum by (job, route) (
  rate(
    demo_http_request_duration_seconds_count{
      job="demo-api"
    }[5m]
  )
)
```

Với code mẫu, đây phải xấp xỉ total request RPS, vì mỗi `/work` cập nhật `REQUESTS` và `DURATION` đúng một lần. Độ lệch có thể do scrape timing, lỗi process, một thay đổi instrumentation hoặc labels khác.

### 13.6. Phân bố theo dải ≤50ms

```promql
sum by (job, route) (
  rate(
    demo_http_request_duration_seconds_bucket{
      job="demo-api",le="0.05"
    }[5m]
  )
)
```

Unit observations/s. Nếu lấy chia cho `_count` rate, được **fraction requests ≤50ms**.

### 13.7. Dải (50ms,100ms]

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.1"
  }[5m])
)
-
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.05"
  }[5m])
)
```

Đây là **observations/s trong (0.05,0.1]**, không phải phần trăm. Chia tiếp cho rate `_count` để ra fraction.

### 13.8. Dải >300ms

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
-
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.3"
  }[5m])
)
```

Unit **slow observations/s**, expected degraded plateau khoảng `0.20×20=4 slow requests/s`. Còn số requests **trả 503 nhưng nhanh** không nhất thiết thuộc dải >300ms.

### 13.9. Tỷ lệ requests ≤300ms

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.3"
  }[5m])
)
/
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
```

Expected degraded plateau gần **80%** — gồm cả 65% fast 200 và 15% error 503 (vẫn nhanh ~60ms), loại 20% slow 200. Đây là **latency-only fraction**, không phải “successful and fast” SLO.

### 13.10. Slow fraction

```promql
1 -
(
  sum by (job, route) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api",le="0.3"
    }[5m])
  )
  /
  sum by (job, route) (
    rate(demo_http_request_duration_seconds_count{
      job="demo-api"
    }[5m])
  )
)
```

Expected degraded plateau gần **20%**; baseline/recovery settled gần 0%. Không nhầm với lỗi 5xx ~15%.

### 13.11. Average server latency từ `_sum`/`_count`

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_sum{
    job="demo-api"
  }[5m])
)
/
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
```

Unit **seconds/request**. Lưu ý `_sum` ở histogram duration không âm là Counter phù hợp `rate`. Trong một histogram ghi quan sát có thể âm, `_sum` không luôn monotonic; đó là tình huống khác và không áp dụng cho latency ≥0.

### 13.12. Trung bình bị tail tác động thế nào?

Từ mô hình:

```text
65% × 0.025s  = 0.01625s
20% × 0.400s  = 0.08000s
15% × 0.060s  = 0.00900s
--------------------------------
Expected mean ≈ 0.10525s ≈ 105ms
```

Trong baseline ~25ms, khi degraded mean tăng lên ~105ms dù **65% requests vẫn nhanh ~25ms**. Average không mô tả đủ tail; cần p95/p99 và bucket distribution.

### 13.13. Một histogram cho mọi status có tradeoff

Ứng dụng dùng histogram labels `route,method` chứ **không có status**. Vì vậy không thể query chính xác “p95 của riêng HTTP 503” từ hist này. Nếu thật sự cần status-class latency:

- Có thể thêm histogram label **`status_class="2xx|4xx|5xx"`** (cardinality ×3), nếu budget cho phép.
- Hoặc instrument metric riêng về “successful and fast” (Counter).
- Không tự join bucket rates với status Counter rồi coi đó là **joint distribution**.

### 13.14. Histogram sum/count ≠ raw requests Counter khi scope khác

`demo_http_requests_total` có label `status`; histogram không có. Để so, phải `sum by(job,route)` request Counter qua status labels. So raw unaggregated `requests_total{status="200"}` với histogram `_count` rồi kết luận thiếu requests là sai, vì histogram gồm cả 503.

### 13.15. Vì sao chọn le=0.3 thay vì le=0.35 khi query?

Classic histogram **chỉ** lưu các ranh giới bucket được instrument. Query:

```promql
demo_http_request_duration_seconds_bucket{le="0.35"}
```

trả empty nếu không có bucket `0.35`, không tự nội suy sang `0.3/0.5` như hàm percentile. Để đo fraction chính xác tại SLO 350ms, cần thêm bucket 0.35 tại instrumentation (và chấp nhận series cost), hoặc dùng native histogram với chiến lược resolution phù hợp nếu được hỗ trợ.

### 13.16. Histogram classic vs native

Classic histogram được thể hiện bằng **nhiều float series** `_bucket/_sum/_count`. Native histogram là **một composite sample** với buckets/sum/count nội tại; PromQL dùng `histogram_count`/`histogram_sum`/`histogram_fraction`/`histogram_quantile` khác cách classic.

Bài dùng classic để quan sát trực tiếp cumulative buckets; không áp dụng query native histogram lên metric classic chỉ vì tên giống nhau.

## 14. Tính p50, p95 và p99 đúng từ histogram

### 14.1. Công thức chuẩn cho classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(
      demo_http_request_duration_seconds_bucket{
        job="demo-api"
      }[5m]
    )
  )
)
```

Đây là **ước lượng p95 server-side latency** theo job/route trên 5 phút, unit seconds. `le` **bắt buộc** được giữ trong aggregation cho classic buckets để `histogram_quantile` biết ranh giới.

### 14.2. p50

```promql
histogram_quantile(
  0.50,
  sum by (job, route, le) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api"
    }[5m])
  )
)
```

p50 là median. Vì 65% requests degraded thuộc nhóm fast ~25ms, **p50 có thể vẫn thấp** dù 20% slow requests kéo p95 cao. Vì vậy dashboard chỉ có p50 sẽ bỏ qua tail issue.

### 14.3. p99

```promql
histogram_quantile(
  0.99,
  sum by (job, route, le) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api"
    }[5m])
  )
)
```

p99 quan tâm tail sâu hơn p95 nhưng **không tự chính xác hơn**; nếu bucket quá thưa hoặc ít observations, p99 dễ dao động/ước lượng kém. Không diễn giải độ chính xác tới microsecond từ histogram chỉ có ranh giới 0.3–0.5s.

### 14.4. Dự đoán định tính trong ba pha

| Pha ổn định | p50 | p95 | p99 |
|---|---|---|---|
| Baseline | Thấp, gần 25ms | Trong bucket 25–50ms (có jitter) | Cũng thấp |
| Degraded | Vẫn thường thấp | Cao, thường nằm bucket 300–500ms | Cao, thường nằm bucket 300–500ms |
| Recovery settled | Trở về mức thấp | Giảm dần sau khi window cũ trôi | Giảm tương tự |

Đây là **nhận định kỳ vọng** chứ không phải giá trị đo thực. k6 client-side p95 có thể cao hơn vì gồm network, connection và scheduling khác.

### 14.5. Vì sao histogram có thể cho p95 ~450ms khi slow sleep 400ms?

Trong pha degraded, 80% observations ≤300ms, 20% nằm khoảng (300ms,500ms]. `histogram_quantile(0.95,...)` nội suy **trong bucket 300–500ms**, gần vị trí 75% của bucket tail:

```text
(0.95 - 0.80) / (1.00 - 0.80) = 0.75
Estimated p95 ≈ 0.3 + 0.75 × (0.5 - 0.3)
              ≈ 0.45 seconds
```

Trong data gốc, hầu hết slow requests có thể quanh 400ms. Sự khác biệt là **bucket interpolation error**, không nhất thiết là service thực chậm đúng 450ms.

### 14.6. Không lấy trung bình p95 của từng instance

**Sai khi tổng hợp cluster p95:**

```promql
avg(
  histogram_quantile(
    0.95,
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Vì p95 là thống kê **phi tuyến**, average/weighted average của p95 mỗi instance không bằng global p95.

**Đúng với classic histograms tương thích:**

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Lấy `rate` trước, aggregate **các buckets có cùng ranh giới**, rồi tính percentile.

### 14.7. Không bỏ `le` trong sum

**Sai:**

```promql
histogram_quantile(
  0.95,
  sum by (job, route) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Biểu thức trên bỏ nhãn `le`, khiến classic histogram mất thông tin bucket boundaries; kết quả quantile không còn đúng hoặc không có. Đây là lỗi PromQL rất thường gặp.

### 14.8. Window và quantile

```promql
histogram_quantile(0.95,
  sum by (le) (rate(demo_http_request_duration_seconds_bucket[1m])))

histogram_quantile(0.95,
  sum by (le) (rate(demo_http_request_duration_seconds_bucket[5m])))
```

Cửa sổ 1m phản ứng nhanh hơn nhưng có nhiều variance khi traffic thấp. 5m mượt hơn, song có độ trễ washout sau recovery. Không so hai quantiles với windows khác nhau mà kết luận tính toán bị lỗi.

### 14.9. Bucket boundaries và precision

Precision của p95 phụ thuộc buckets gần percentile mục tiêu:

- Nếu chỉ có `0.1,1.0,+Inf`, một p95 thực 0.4s có thể bị nội suy rất thô.
- Nếu có `0.3,0.35,0.4,0.45,0.5`, tail estimation tốt hơn gần SLO 0.4s nhưng tăng series cardinality.
- Nếu request latency thường >2s mà bucket cao nhất 2s, quantile nằm vùng `+Inf` có thể bị chặn ở highest finite bucket theo thuật toán; không kết luận p99 thực bằng 2s.

Thiết kế bucket theo SLO và actual latency ranges, không dùng quá nhiều chỉ vì có thể.

### 14.10. Histogram với ít requests

Nếu chỉ 2 requests trong 5 phút, p99 từ histogram có thể được tính nhưng **không ổn định/khó diễn giải**. Tách volume panel và minimum-traffic guard để người xem không tin p99 của một mẫu rất nhỏ như một đánh giá chất lượng tổng thể.

### 14.11. Đọc warnings/infos khi histogram data bất thường

Prometheus APIs có thể trả warnings/infos khi histogram buckets không đơn điệu, thiếu buckets hoặc mixed sample types. Khi query percentile `NaN`/trống, kiểm tra `_bucket`, `le="+Inf"` và API warnings trước khi suy service quá nhanh nên p95 bằng 0.

### 14.12. Phân phối khác summary quantile

Summary client-side tính quantiles theo cửa sổ/algorithm của instrumentation; **không thể aggregate** summary quantiles qua replicas bằng `sum by(le)`, vì nó không có cumulative buckets. Trong bài, classic histogram được chọn vì cần aggregate route/service và đo trực tiếp bucket fractions.

### 14.13. Native histogram mở rộng

Khi metrics source chuyển native:

```promql
histogram_quantile(
  0.95,
  sum by(job,route) (
    rate(demo_http_request_duration_seconds[5m])
  )
)
```

Chỉ dùng biểu thức này nếu **series name đó chứa native histogram samples thực sự** và version/client phù hợp. Ứng dụng Python trong bài không expose native histogram, nên đây là **ví dụ mở rộng**, không kỳ vọng chạy trực tiếp trên lab hiện tại.

## 15. SLO latency: tỷ lệ requests đạt ngưỡng và sự khác biệt với error SLO

### 15.1. Không chỉ dùng p95 để định nghĩa phần trăm đạt SLO

Một SLA/SLO “95% requests ≤300ms” có thể tính trực tiếp từ bucket có upper bound **chính xác 0.3s**, phù hợp hơn một percentile nội suy:

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.3"
  }[5m])
)
/
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
```

Ví dụ degraded, latency-only good fraction khoảng **80%**. Tương ứng latency bad fraction ≈20%, vi phạm mục tiêu 95%.

### 15.2. Đo latency bad requests/s

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
-
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.3"
  }[5m])
)
```

Đây là observations/s **lớn hơn 300ms**. Với degraded ~20 req/s và 20% slow, kỳ vọng ~4 slow req/s, không tính 503 nhanh là slow.

### 15.3. Hai tỷ lệ biên (marginal) không cho biết tỷ lệ giao (joint)

Trong degraded:

```text
P(HTTP success)       ≈ 0.85
P(latency ≤300ms)     ≈ 0.80
```

Không thể tự kết luận:

```text
P(HTTP success AND latency≤300ms) = 0.85×0.80 = 0.68
```

Phép nhân 0.68 yêu cầu **hai biến độc lập**, điều không được đảm bảo trong thực tế. Cũng không được lấy `min(0.85,0.80)=0.80` làm joint fraction chính xác.

### 15.4. Tỷ lệ giao thực trong mô hình này

Với script tạo ba nhóm **loại trừ nhau**:

```text
ok:    65% → HTTP 200, nhanh 25ms
slow:  20% → HTTP 200, chậm 400ms
error: 15% → HTTP 503, nhanh 60ms
```

**P(success AND latency≤300ms)** lý thuyết = **65%**, không phải 68%, 80% hoặc 85%. Dù ta biết điều đó từ code generator, **Counter 5xx riêng và Histogram không có status label không đủ để suy ra 65% từ metrics sản xuất độc lập**.

### 15.5. Instrument một Counter cho joint good events khi cần

Trong một phiên bản mở rộng (không có trong app mẫu), có thể thêm:

```python
GOOD = Counter(
    "demo_http_good_requests",
    "Successful /work requests completed in <=300ms",
    ["route", "method"],
)
GOOD.labels(route="/work", method="GET").inc(0)

# Sau khi có status và elapsed của request, nếu đạt CẢ HAI:
if 200 <= status < 400 and elapsed <= 0.3:
    GOOD.labels(route="/work", method="GET").inc()
```

Chỉ chèn đoạn `if` vào **cùng nhánh kết thúc request** sau khi xác định status/elapsed, không để `GOOD` tăng hai lần do retry handler. Khi đó SLI “successful + fast” thực được tính:

```promql
sum by (job, route) (
  rate(demo_http_good_requests_total[5m])
)
/
sum by (job, route) (
  rate(demo_http_requests_total[5m])
)
```

Lưu ý Counter `GOOD` cần đi cùng đúng nguồn của total request Counter (same scope). Nếu có 499/502 tại reverse proxy ngoài app, application instrumentation chưa thấy toàn bộ user events, và SLI end-to-end nên đo tại ingress/client.

### 15.6. Một latency Apdex proxy

Nếu đặt satisfied ≤100ms, tolerated ≤500ms, latency-only Apdex proxy:

```promql
(
  sum by(job,route) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api",le="0.1"
    }[5m])
  )
  +
  sum by(job,route) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api",le="0.5"
    }[5m])
  )
)
/
(
  2 *
  sum by(job,route) (
    rate(demo_http_request_duration_seconds_count{
      job="demo-api"
    }[5m])
  )
)
```

Đây là một **Apdex-like latency score**; 503 nhanh cũng nằm trong satisfied nếu histogram không phân status. Không gọi nó là true user Apdex/SLO nếu policy phải coi lỗi 5xx là frustration.

### 15.7. Rate guard cho latency SLO

Một metric lỗi latency ≤300ms:

```promql
(
  1 -
  (
    sum by(job,route) (
      rate(demo_http_request_duration_seconds_bucket{
        job="demo-api",le="0.3"
      }[5m])
    )
    /
    sum by(job,route) (
      rate(demo_http_request_duration_seconds_count{
        job="demo-api"
      }[5m])
    )
  )
) > 0.05
and on(job,route)
(
  sum by(job,route) (
    rate(demo_http_request_duration_seconds_count{
      job="demo-api"
    }[5m])
  ) > 5
)
```

Alert chỉ khi >5% requests chậm **và** volume >5 req/s. Ngưỡng là ví dụ; thiết kế thực nên xét SLO window/error budget, không dùng một cửa sổ 5m làm toàn bộ policy dài hạn.

### 15.8. Thời gian washout của windows

Khi recovery bắt đầu lúc t=10m, query `rate[5m]` tại t=11m còn có ~4m degraded samples; chỉ tới t≈15m các 5 phút gần nhất mới hầu như thuộc recovery. Vì thế **đừng kỳ vọng alert 5m-window resolved ngay lúc t=10m**.

### 15.9. Histogram bucket và cardinality budget

Nếu một histogram có 9 finite bounds + `+Inf`, cùng `_sum` và `_count`, số series trên **mỗi label combination** khoảng:

```text
10 _bucket series + 1 _sum + 1 _count = 12
```

Client libraries có thể xuất thêm `_created` hoặc process metrics; không lấy 12 là tổng tuyệt đối mọi metrics trong app. Nếu thêm status_class với 3 values, số histogram series nhân ~3, tăng chi phí scrape/TSDB.

### 15.10. Một câu mô tả SLO chính xác

Không viết “p95 chậm 450ms nên 20% requests thất bại”.

Nên viết: “Trong pha degraded, histogram server-side cho thấy khoảng **20% requests >300ms** và error Counter cho thấy khoảng **15% responses 5xx**; hai nhóm không thể xác định mức giao từ các marginal metrics hiện tại. p95 ước lượng từ bucket khoảng 450ms.”

## 16. Recording rules và alerting rules cho lab

### 16.1. Vì sao cần recording rules?

Các panel truy vấn cùng `sum(rate(...[5m]))` và `histogram_quantile` nhiều lần. Recording rules precompute các series theo một cadence để Grafana/alerts tái dùng, giảm số lần quét raw buckets. Nhưng cũng tạo thêm TSDB series và có phụ thuộc vào rule evaluation.

### 16.2. File `prometheus/rules.yml` hoàn chỉnh

```yaml
groups:
  - name: demo-request-observability
    interval: 15s
    rules:
      - record: demo:request_rate5m:rps
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{
              job="demo-api",route="/work"
            }[5m])
          )

      - record: demo:server_error_rate5m:rps
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{
              job="demo-api",route="/work",status=~"5.."
            }[5m])
          )

      - record: demo:error_ratio5m:ratio
        expr: |
          demo:server_error_rate5m:rps
          /
          demo:request_rate5m:rps

      - record: demo:duration_p95_5m:seconds
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, route, le) (
              rate(demo_http_request_duration_seconds_bucket{
                job="demo-api",route="/work"
              }[5m])
            )
          )

      - record: demo:latency_within_300ms5m:ratio
        expr: |
          sum by (job, route) (
            rate(demo_http_request_duration_seconds_bucket{
              job="demo-api",route="/work",le="0.3"
            }[5m])
          )
          /
          sum by (job, route) (
            rate(demo_http_request_duration_seconds_count{
              job="demo-api",route="/work"
            }[5m])
          )

      - alert: DemoHighServerErrorRatio
        expr: |
          (demo:error_ratio5m:ratio > 0.10)
          and on (job, route)
          (demo:request_rate5m:rps > 5)
        for: 2m
        labels:
          severity: warning
          team: lab
        annotations:
          summary: 'HTTP 5xx ratio cao trên {{ $labels.route }}'
          description: 'Error ratio 5m={{ $value }} (0-1)'

      - alert: DemoHighP95Latency
        expr: |
          (demo:duration_p95_5m:seconds > 0.30)
          and on (job, route)
          (demo:request_rate5m:rps > 5)
        for: 2m
        labels:
          severity: warning
          team: lab
        annotations:
          summary: 'P95 latency cao trên {{ $labels.route }}'
          description: 'Server-side p95={{ $value }} seconds'

      - alert: DemoScrapeTargetDown
        expr: up{job="demo-api"} == 0
        for: 1m
        labels:
          severity: critical
          team: lab
        annotations:
          summary: 'Prometheus không scrape được demo-api'
```

### 16.3. Kiểm tra syntax trước khi nạp

```bash
# Rule file trong thư mục lab có thể validate ngay trên host:
promtool check rules prometheus/rules.yml

# Config dùng rule_files path tuyệt đối BÊN TRONG container.
# Kiểm tra config trên filesystem mà Prometheus thực sự nhìn thấy:
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
```

Hoặc dùng binary tương thích trong container Prometheus **được cấp quyền**, với đúng mount paths. `promtool check rules` PASS chỉ chứng minh parsing/semantic syntax, không chứng minh alert đã firing hoặc Alertmanager gửi notification.

### 16.4. Recording rules phụ thuộc nhau trong cùng group

`demo:error_ratio5m:ratio` dùng hai recording outputs được đặt trước trong **cùng group**. Prometheus đánh giá rules trong group tuần tự tại cùng evaluation timestamp, phù hợp dependency này. Nếu tách groups, không giả định chúng evaluate theo thứ tự cố định; cần thiết kế offset/cadence hoặc query raw counters trực tiếp.

### 16.5. Tại sao recording ratio trước khi alert?

Gom metric names giúp:

- Dashboard dùng một query ngắn `demo:error_ratio5m:ratio`.
- Alert threshold dùng đúng cùng ratio và time window.
- Người học dễ so raw expression với recorded result.

Nhưng recording rule có thể failed/stale; phải theo dõi rule health và `lastEvaluation`, không cho rằng recording metric luôn mới.

### 16.6. `for:2m` nghĩa là gì trong thí nghiệm?

Nếu error ratio vượt 10% lần đầu tại evaluation t=5m và giữ liên tục:

```text
t=5m    → pending
t=5m15s → pending
t=5m30s → pending
...
t=7m    → firing nếu liên tục match đủ 2 phút
```

**Không tính từ thời điểm k6 bắt đầu degraded t=3m**. Query `[5m]` ban đầu còn trộn baseline, nên alert chỉ pending khi ratio vượt threshold tại evaluation thực.

### 16.7. Threshold trong lab không phải production

`0.10` và `0.30` là ngưỡng minh họa để pha degraded có khả năng kích hoạt alerts, không là SLO của sản phẩm nào. Khi áp dụng thật, thiết kế ngưỡng theo SLI/SLO, traffic volume, severity và route ownership.

### 16.8. Minimum traffic guard tránh alert vô nghĩa

Nếu traffic gần 0, `p95` có thể không ổn định và tỷ lệ 5xx có mẫu rất ít. Điều kiện `demo:request_rate5m:rps > 5` ngăn những alerts này trong lab. Nhưng nếu service **đáng lẽ phải có traffic**, vẫn cần alert no-traffic/availability khác, không xem “guard khiến alert không firing” là tất cả hệ thống khỏe.

### 16.9. Tại sao `severity` không chứa `$value`?

Alert labels nên ổn định. Không đưa giá trị p95/error ratio hiện tại vào `labels` vì chúng thay đổi mỗi tick, có thể tạo alert identity mới và reset pending; thông số động đưa vào `annotations`.

### 16.10. Alert tại Prometheus không đồng nghĩa notification

Khi không cấu hình Alertmanager, Prometheus vẫn có thể tạo `ALERTS{alertstate="pending"}`/`firing` và hiển thị `/api/v1/alerts`. Chỉ khi có Alertmanager integration + receiver test, mới đánh giá notification delivery.

### 16.11. Reload rules trong lab

Với Compose ở mục 6, chưa bật lifecycle endpoint. Sau khi sửa `prometheus/rules.yml`:

```bash
docker compose restart prometheus
```

Chỉ thao tác trong lab; restart có thể reset/khôi phục state tùy version/flags, vì vậy trong thực nghiệm cần deploy rules **trước khi bắt đầu k6**, không reload giữa incident trừ khi đó là test riêng. Production nên dùng reload/SIGHUP/change procedure đã phê duyệt.

### 16.12. Kiểm tra rules đã load

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
```

Đảm bảo đúng names và `health`, `lastEvaluation` tiến, `lastError` trống. Rule file hợp lệ nhưng `rule_files` mount/path sai sẽ không xuất hiện.

### 16.13. Quan sát alert pending/firing

```promql
ALERTS{alertname="DemoHighServerErrorRatio",alertstate="pending"}

ALERTS{alertname="DemoHighServerErrorRatio",alertstate="firing"}

ALERTS{alertname="DemoHighP95Latency",alertstate="firing"}
```

Với alert này, `ALERTS` synthetic series value 1 khi active trong state đó và sẽ stale khi hết trạng thái. Không đòi nó về sample value 0 khi resolved.

### 16.14. Recovery và `[5m]` + `for`

Sau khi k6 bắt đầu recovery, error ratio/p95 từ `rate[5m]` giảm dần. Alert chỉ resolved tại **evaluation không còn match** (và nếu không khai `keep_firing_for`, không còn grace). Thời điểm resolved không nhất thiết trùng ngay t=10m; dùng `/api/v1/alerts` và query data để xác nhận.

## 17. Thiết kế dashboard Grafana từ ba golden signals

### 17.1. Grafana là giao diện, PromQL là nguồn sự thật

Đo RPS/error ratio/p95 có thể thực hiện trong Prometheus expression browser mà không cần Grafana. Grafana giúp đặt các đường trên cùng một timeline, annotations về pha load, phân nhóm panels và chia sẻ dashboard.

### 17.2. Nếu muốn thêm Grafana vào Compose

Thêm fragment này vào phần `services:` của `compose.yaml` trong thư mục lab:

```yaml
  grafana:
    image: grafana/grafana:11.6.0
    ports:
      - "127.0.0.1:3000:3000"
    depends_on:
      - prometheus
```

Khởi động service lab:

```bash
docker compose up -d grafana
```

Giao diện ở `http://127.0.0.1:3000`. Sử dụng tài khoản lab và đổi mật khẩu mặc định nếu image yêu cầu; **không public port 3000**, không nhập credential production vào lab. Khi tạo Prometheus data source từ **Grafana container**, URL là `http://prometheus:9090`, không phải `127.0.0.1:9090` (vì localhost bên trong Grafana trỏ Grafana container).

### 17.3. Các biến dashboard

Trong lab một instance, ít nhất:

```text
$job          = demo-api
$route        = /work
$instance     = demo-api:8000 (nếu cần)
```

Trong production nhiều instances, dùng variables từ labels và queries có matchers bounded, ví dụ `job="$job"`, `route="$route"`. Tránh variable chọn toàn bộ raw URL paths hoặc user IDs gây cardinality query.

### 17.4. Bảng panel tối thiểu

| Panel | Query | Unit | Biểu đồ |
|---|---|---|---|
| 1. Request RPS | `demo:request_rate5m:rps` | requests/s | Time series |
| 2. HTTP 5xx RPS | `demo:server_error_rate5m:rps` | errors/s | Time series |
| 3. Error ratio | `demo:error_ratio5m:ratio` | percent (0–1) | Time series |
| 4. p50 latency | `histogram_quantile(0.50, sum by(job,route,le)(rate(..._bucket[5m])))` | seconds | Time series |
| 5. p95 latency | `demo:duration_p95_5m:seconds` | seconds | Time series |
| 6. p99 latency | `histogram_quantile(0.99, sum by(job,route,le)(rate(..._bucket[5m])))` | seconds | Time series |
| 7. ≤300ms fraction | `demo:latency_within_300ms5m:ratio` | percent (0–1) | Time series |
| 8. Buckets | `sum by(job,route,le)(rate(..._bucket[5m]))` | observations/s | Heatmap/histogram-aware |
| 9. Demo target up | `up{job="demo-api"}` | 0/1 | State timeline |
| 10. Alert states | `ALERTS{alertname=~"Demo.*"}` | 0/1 presence | State timeline |

Thay dấu `...` trong bảng bằng **full metric name** của các biểu thức ở mục 13–14; không dán nguyên `..._bucket` vào Prometheus như một identifier hợp lệ.

### 17.5. RPS query dùng trực tiếp raw Counter

```promql
sum by(job,route) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

Dùng để so với recording metric `demo:request_rate5m:rps`. Nếu recorded series không có nhưng raw expression có data, kiểm tra rule load/evaluation health trước.

### 17.6. Error percentage panel

```promql
100 * demo:error_ratio5m:ratio
```

Nếu chọn Grafana unit **Percent (0–100)**, hiển thị 15% cho raw value 15. Nếu chọn **Percent (0.0–1.0)**, dùng nguyên recording ratio 0.15. Không nhân 100 hai lần.

### 17.7. P95 đơn vị milliseconds

```promql
1000 * demo:duration_p95_5m:seconds
```

Hiển thị đơn vị **milliseconds (ms)**. Nếu để nguyên recording value 0.45, chọn seconds. Có thể cùng hiển thị p50/p95/p99, nhưng legend phải nêu quantile rõ ràng.

### 17.8. Cấu hình histogram heatmap

Với classic histogram, query:

```promql
sum by (le) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",route="/work"
  }[5m])
)
```

Trả các bucket rates **cumulative** theo `le`. Khi dùng Grafana Heatmap cần bật chế độ/transformations tương thích Prometheus classic histogram buckets để biến chúng thành các bands; không vẽ cumulative values như thể mỗi `le` là số requests **chỉ trong band đó**.

Nếu phiên bản Grafana không hỗ trợ chuyển phù hợp, dùng PromQL **phép trừ buckets** ở mục 13 và tạo các series bands độc lập.

### 17.9. Annotations pha tải

Đặt annotations/dòng mốc:

```text
T0       baseline starts
T0+3m    degraded starts (15% 503, 20% slow)
T0+10m   recovery starts
T0+16m   load ends
```

Annotations là mốc **thay đổi test input**, không phải mốc RPS/error ratio đạt ngay kỳ vọng (PromQL `[5m]` còn làm mượt dữ liệu).

### 17.10. Tô ngưỡng nhưng đừng che traffic

Đặt threshold 10% errors và p95 300ms có thể giúp người xem. Nhưng khi RPS rất thấp, p95 ratio có thể nhiễu, dashboard nên đặt RPS ngay cạnh errors/latency panels. Một status xanh khi thiếu dữ liệu không được coi là kết quả success.

### 17.11. Legend nên có gì?

```text
{{job}} / {{route}}
{{instance}} (khi hiển thị per instance)
{{status}} (đối với status breakdown)
{{le}} (bucket debugging)
```

Không trộn legend instance với route khi cả hai labels được group thành một aggregate; phải thể hiện đúng dimension query giữ lại.

### 17.12. Tốc độ refresh dashboard

Lab Prometheus scrape 5s và rules evaluate 15s; refresh Grafana 5–15s là đủ để quan sát, không cần refresh mỗi 100ms. Khi query nặng, refresh quá nhanh có thể cạnh tranh CPU với app/Prometheus và làm nhiễu benchmark.

### 17.13. Heatmap và time-series không phải cùng sản phẩm

Heatmap trả lời “mật độ observations trải trên các dải latency theo thời gian như thế nào?”. P95 panel trả lời “ước lượng ngưỡng 95% tại từng cửa sổ là bao nhiêu?”. Một p95 spike không chỉ ra nhóm requests nào tăng, còn heatmap giúp nhìn phân bố/bimodal latency.

### 17.14. Xác nhận datasource và timestamp

Nếu Grafana panel không khớp Prometheus expression browser, kiểm tra datasource URL, time range, step/min interval, query window, global variables và data freshness. Không thay PromQL cho khớp hình khi chưa biết hai công cụ query **cùng Prometheus instance và cùng time range**.

### 17.15. Gói ảnh/bằng chứng tối thiểu

Người học có thể nộp:

- Một ảnh dashboard toàn bộ ba pha, có annotations.
- Một ảnh truy vấn histogram buckets/heatmap trong degraded plateau.
- Một ảnh/table Alerts pending/firing (nếu chạy rules).
- k6 summary và dropped_iterations.
- Bảng PromQL raw values với UTC evaluation timestamps.

Ảnh không có timestamp/legend/query string cần đi kèm bảng JSON/PromQL để không trở thành bằng chứng mơ hồ.

## 18. Đối chiếu hai nguồn đo k6 và Prometheus

### 18.1. Hai bên đo hai nơi khác nhau

```mermaid
sequenceDiagram
  participant K as k6 client
  participant A as demo-api
  participant P as Prometheus
  K->>A: GET /work
  Note over K: http_req_duration starts/ends at client
  Note over A: Handler perf_counter start
  A-->>K: HTTP 200 or 503
  Note over A: Counter + Histogram updated
  P->>A: GET /metrics (every 5s)
  A-->>P: Cumulative counters + buckets
  Note over P: rate/quantiles over 5m window
```

k6 thấy network/proxy/connection cost và timeouts; Prometheus app metrics thấy handler execution duration và only handler paths that executed.

### 18.2. Bảng mapping

| Góc nhìn k6 | Góc nhìn Prometheus | Khi nào có thể khác? |
|---|---|---|
| `iterations` | `increase(requests_total)` | Iteration nhiều requests, dropped/cancelled, handler unreachable |
| `http_reqs` | Counter `/work` | K6 có health/auth calls, network reject trước handler |
| `http_req_failed` | Error ratio 5xx | Client timeout/transport failure vs intentional 503 |
| `http_req_duration avg` | `rate(_sum)/rate(_count)` | Client vs server latency đo ở điểm khác |
| `http_req_duration p95` | `histogram_quantile(0.95,rate(_bucket))` | Raw latency vs bucket interpolation/window khác |
| `dropped_iterations` | Không có HTTP metric tương ứng | Iteration không được khởi phát |
| k6 scenario tags | Prometheus `job/route/status` labels | k6 phase tags không tự thành server labels |

### 18.3. Chênh lệch đúng kỳ vọng về mean

Nếu server handler chỉ `time.sleep` ~25ms, client HTTP latency có thể cao hơn do TCP handshake, DNS, scheduling hoặc host networking. Với Docker bridge localhost trên cùng host, chênh lệch thường nhỏ nhưng **không thể đảm bảo 0ms**.

### 18.4. Chênh lệch percentile do độ phân giải histogram

k6 giữ raw/trend timing samples, còn classic histogram chỉ giữ bucket counts. Trong ví dụ p95 thật có thể gần 400ms nhưng Prometheus nội suy ~450ms. Không nên ép hai công cụ ra cùng p95 đến hàng đơn vị ms.

### 18.5. Chênh lệch do cửa sổ

`k6 summary` thường là **tổng toàn lượt chạy** trừ khi lọc theo submetric/scenario tag. PromQL `rate[5m]` là một **rolling window**. Phải so k6 per-phase/per-time results với Prometheus cùng khoảng, không so k6 global p95 với Prometheus p95 tại một tick.

### 18.6. Chênh lệch do `rate` extrapolation

Prometheus `rate` tính slope/extrapolate từ samples trong range và xử lý Counter resets. Vì vậy RPS 19.97 thay vì đúng 20 không phải lỗi; `increase` cũng có thể cho request count số lẻ. Chênh lệch nhỏ cần được đánh giá với scrape/window, không chỉ rounding.

### 18.7. Chênh lệch khi tải không đạt

Nếu k6 target 20/s nhưng `dropped_iterations` tăng, Prometheus chỉ nhận traffic từ **iterations thật đã bắt đầu**. Không dùng số lý thuyết 8.400 làm denominator của “observed server error ratio”. Denominator đúng là Counter measurements trong cùng phạm vi.

### 18.8. Chênh lệch khi k6 timeout

K6 có thể timeout trước khi handler hoàn thành. Python handler có thể vẫn ghi status 200/503 rồi update Counters; k6 lại ghi network failure. Điều đó không nhất thiết là metrics bug, mà là **khác điểm quan sát và transaction completion**.

### 18.9. Chênh lệch khi HTTP retry được bật

Kịch bản k6 hiện gửi một GET/iteration, không tự implement application retry. Nếu thay bằng client tự retry, một business operation có thể tạo nhiều HTTP attempts và Counter tăng nhiều hơn số user operations. Tách `operations_total` vs `http_requests_total` nếu cần và ghi retry semantics.

### 18.10. Chênh lệch do mốc thời gian

Ngay cả khi đồng hồ host/container cùng UTC, k6 scheduling, Prometheus scrape ticks và query evaluation time không đồng bộ tuyệt đối. Dùng annotations và window đủ dài, đối chiếu các plateau chứ không buộc matching second-by-second.

### 18.11. Cross-check dựa trên request totals

Nếu không có resets và metrics đầy đủ, tổng Counter tăng của server giữa `t_start` và `t_end` sẽ gần với số requests thực sự handler nhận. Có thể dùng:

```promql
sum(
  increase(demo_http_requests_total{
    job="demo-api",route="/work"
  }[16m])
)
```

Nhưng để so đúng 16 phút, phải query tại `t_end` và không gộp requests ngoài test. `increase` có extrapolation, nên chênh lệch ít requests là bình thường.

### 18.12. Một bảng expected/actual

| Chỉ số | Baseline | Degraded | Recovery settled |
|---|---:|---:|---:|
| k6 target requests/s | 10 | 20 | 10 |
| k6 achieved requests/s | (Đo) | (Đo) | (Đo) |
| Server RPS `[5m]` | (Đo) | (Đo) | (Đo) |
| Server 5xx/s | (Đo) | (Đo) | (Đo) |
| Error ratio | ≈0% expected | ≈15% expected | ≈0% expected |
| p50 server | (Đo) | (Đo) | (Đo) |
| p95 server | (Đo) | (Đo) | (Đo) |
| p99 server | (Đo) | (Đo) | (Đo) |
| Fraction ≤300ms | ≈100% | ≈80% | ≈100% |
| k6 dropped iterations | (Đo) | (Đo) | (Đo) |
| Prometheus `up` | 1 | 1 | 1 |

Các ký hiệu expected không phải actual. Nếu không có runtime environment, ghi `SIMULATED` rõ trong bảng và không đánh dấu đo thành công.

### 18.13. Confidence vs correctness

Một kết quả gần 15% errors chưa chứng minh hệ thống instrumentation đúng nếu:

- Số request đủ nhỏ hoặc nhiều series không được scrape.
- Counter chỉ đếm 503 do k6 tạo, còn errors từ load balancer bị bỏ.
- App restart giữa pha khiến source metrics stale.
- Query bỏ status/instance labels sai làm thiếu dữ liệu.

Cross-check full pipeline là điều kiện cần để tin số đo, không chỉ “đúng con số mong đợi”.

### 18.14. Ưu tiên evidence theo mục tiêu

- Nếu hỏi **người dùng có thấy timeout?** ưu tiên client ingress/k6/RUM metrics.
- Nếu hỏi **handler xử lý bao nhiêu?** ưu tiên server Counter.
- Nếu hỏi **Prometheus có scrape đầy đủ?** ưu tiên `up`, scrape samples và logs.
- Nếu hỏi **SLO alert có firing?** ưu tiên Prometheus rule API/`ALERTS` và exact expression.
- Nếu hỏi **on-call có nhận được?** kiểm tra Alertmanager/receiver riêng.

## 19. Cardinality, tài nguyên và năng lực chịu tải của hệ đo

### 19.1. Tách ba kiểu tải

```text
Application load
  = incoming requests/s × CPU/IO/heap work per request

Prometheus ingestion load
  = scraped series count × scrape frequency

PromQL/query load
  = samples/series scanned × query frequency/concurrency
```

Ba đại lượng liên quan nhưng **không đồng nhất**. Một Counter tăng nhanh vì requests/s cao vẫn chỉ là **một series** (nếu labels không thay đổi). Thêm `request_id` tạo series mới cho mỗi request là rủi ro khác hoàn toàn.

### 19.2. Tại sao tăng RPS không tự làm tăng series cardinality?

Khi 10/s →20/s nhưng labels `route="/work"`/`method="GET"`/`status="200|503"` không đổi, **tập series vẫn như cũ**. Chỉ value của Counters/buckets tăng nhanh hơn. TSDB ghi một sample/series/scrape, không ghi trực tiếp 20 samples/giây cho mỗi Counter vì có 20 requests/giây.

### 19.3. Ước lượng số classic histogram series

Trong code:

```text
Finite buckets = 9
+Inf bucket    = 1
_sum           = 1
_count         = 1
-----------------
Total core histogram series per route+method = 12
```

Counter statuses khởi tạo `200,400,500,503` tạo **4 core Counter series**. Tổng metric core demo ≈**16 time series/instance**. Các `_created` auxiliary series do Python client và process/python runtime metrics **không** nằm trong phép tính 16; đo actual inventory mới là nguồn đầy đủ.

### 19.4. Series cost khi tăng labels

Nếu project thật có:

```text
routes             = 500 distinct normalized routes
methods            = 2
status codes       = 5
histogram time series per route-method = 12
```

Thô:

```text
Counter series     ≈ 500 × 2 × 5   =  5.000
Histogram series   ≈ 500 × 2 × 12  = 12.000
Total core         ≈ 17.000 series / instance
```

Đây là **upper estimate nếu mọi combination tồn tại**; Python client lazy-create label combinations và actual source may be fewer. Với 10 replicas, core series có thể ~170.000 nếu mỗi replica thực phát tất cả combinations. Không lấy tổng 17.000 làm con số chắc chắn cho lab chỉ có một route.

### 19.5. Rủi ro từ raw URL

Nếu metric label `route="/user/12345"`, `route="/user/12346"`, ... thay vì `route="/user/{id}"`, số route values có thể tăng theo số requests. Histogram 12 series/route-method còn khuếch đại số series. Nên normalize route tại instrumentation, không dùng full request path hay query string.

### 19.6. Scrape frequency ảnh hưởng ingestion

Với **16 core series**, scrape mỗi 5s:

```text
16 / 5 ≈ 3,2 core samples/s (chỉ metrics của demo request/histogram)
```

Scrape mỗi 30s:

```text
16 / 30 ≈ 0,53 core samples/s
```

Khoảng chênh **6 lần** về sample frequency, nếu series count không đổi. Nhưng tăng scrape interval giảm temporal resolution, ảnh hưởng alert latency/rate windows; cần cân đối chất lượng giám sát và chi phí ingestion.

### 19.7. Không nhầm request samples với Prometheus samples

Khi k6 gửi 20 requests/s, Counter trong ứng dụng tăng 20 đơn vị mỗi giây nhưng Prometheus **scrape giá trị Counter** mỗi 5s, khoảng 0,2 TSDB samples/s **cho series đó**. Lấy `rate` từ các samples để ước lượng slope 20 requests/s.

### 19.8. Estimate disk sample component

Giả sử 16 series × scrape 5s × một ngày:

```text
16 × (86400 / 5) = 276.480 float samples/ngày
```

Với giả định compressed sample cost 1.5 B/sample:

```text
276.480 × 1,5 ≈ 414.720 bytes ≈ 405 KiB
```

**Đây không phải tổng TSDB disk**. Còn label/index metadata, WAL, checkpoints, Head chunks, compaction peak, Python/runtime/self metrics, file system overhead và mọi jobs khác. Sử dụng `prometheus_tsdb_storage_blocks_bytes`, `chunks_head`, disk/PVC available metrics và tăng trưởng thực để size volume.

### 19.9. Target `scrape_samples_scraped`

```promql
scrape_samples_scraped{job="demo-api"}

scrape_samples_post_metric_relabeling{job="demo-api"}
```

Đây là **Gauges per scrape** cho số samples, **không phải Counters tích lũy**. Không dùng `rate(scrape_samples_scraped[5m])` để tính requests/s hoặc sample append rate.

### 19.10. TSDB append throughput

```promql
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

Metric self-monitoring đo samples/s Prometheus append vào Head (label `type` có thể có tùy version), gồm tất cả sources/rules trên process. **Không** bằng application requests/s và không phải Counter `demo_http_requests_total`.

### 19.11. Kiểm soát query cost

Query:

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

có thể scan nhiều series khi routes/instances tăng. Recording rules có thể giảm repeated dashboard cost, nhưng tạo additional time series và evaluations. Theo dõi `prometheus_rule_group_last_duration_seconds`/`interval_seconds`, failures và missed iterations khi scale project.

### 19.12. Tránh load generator trở thành bottleneck

k6 cũng cần CPU/RAM/network/VUs. Nếu generator ở cùng host với demo-api/Prometheus, tài nguyên tranh chấp có thể làm latency tệ **vì chính load generator**, không phải vì application code. Với phép benchmark sản phẩm thật, đặt load generator trên máy tách biệt và theo dõi cả hai phía; trong lab học tập, ít nhất ghi giới hạn co-location.

### 19.13. VUs không phải số concurrent requests cố định

Ở arrival-rate executor, VUs chỉ là workers để tạo lịch iterations. Concurrency thực phụ thuộc thời gian request và phân phối slow. Dựa vào Little's Law `L≈λW` trong điều kiện ổn định, nhưng lưu ý hàng đợi và nonsteady phases có thể làm lệch xấp xỉ.

### 19.14. Backpressure và queueing

Nếu server không chịu được 20/s, requests có thể xếp hàng, tăng p95, client timeouts hoặc dropped iterations. Ứng dụng mẫu dùng `ThreadingHTTPServer` và sleep nên không mô phỏng queue của production framework đầy đủ. Điều này không làm hỏng bài học metrics, nhưng **giới hạn suy luận về capacity thực**.

### 19.15. Thử tải không phải kiểm thử độ bền production

Một lượt 16 phút với workload synthetic không đủ kết luận:

- Service chịu tải 24/7.
- Database/Cache downstream thực không gây failures.
- Tài nguyên autoscaling hoạt động đúng.
- p99 trong production traffic phân phối như lab.
- SLO 30 ngày đã đáp ứng.

Muốn đánh giá production readiness cần kế hoạch workload, soak testing, data set đại diện, quotas và security/approval riêng.

## 20. Runbook chẩn đoán kết quả bất thường

### 20.1. Luôn kiểm tra integrity của phép đo trước

```mermaid
flowchart TD
  A["RPS/errors/p95 không như kỳ vọng"] --> B{"k6 dropped_iterations?"}
  B -->|Có| C["VU/CPU/network/target saturation"]
  B -->|Không| D{"Prometheus up=1?"}
  D -->|Không| E["Scrape/target/network/exporter"]
  D -->|Có| F{"Counter tăng và labels đúng?"}
  F -->|Không| G["App instrumentation/label/target mismatch"]
  F -->|Có| H{"Cùng time window và metric semantics?"}
  H -->|Không| I["5m mixing / units / status / histogram buckets"]
  H -->|Có| J["Phân tích service behavior và bottleneck"]
```

### 20.2. Triệu chứng A — k6 20 req/s nhưng Prometheus ~10 req/s

Các bước:

1. Kiểm tra `dropped_iterations`, actual `http_reqs` và scenario tags của degraded.
2. Xác nhận `BASE_URL` đúng container service, không trỏ host khác.
3. Xem k6 network errors/timeouts và average/p95 duration.
4. Xem Prometheus `up`, `scrape_samples_scraped`, Counter labels.
5. Kiểm tra có requests không đi vào `/work`, retries/proxy fail trước handler.
6. So `rate[1m]`/`rate[5m]` và chọn degraded plateau, không ngay boundary.

Không tự tăng RPS biểu đồ bằng cách nhân 2 hoặc giảm denominator cho “khớp k6”.

### 20.3. Triệu chứng B — baseline đã có 503

Xem:

- Có request `/work?scenario=error` từ smoke test trước đo?
- `rate[5m]` đang chứa smoke errors trong vài phút đầu baseline?
- Còn một lượt k6 cũ hoặc Compose project khác?
- Source status labels có biến động?
- Có 503 thật do server exceptions hoặc proxy?

Thực hiện phép đo với timeline và window đủ cách xa smoke test; không xóa TSDB/WAL để chữa baseline error.

### 20.4. Triệu chứng C — error ratio rỗng thay vì 0%

Có thể numerator `status=503` chưa từng được khởi tạo ở implementation khác, denominator absent hoặc query matcher sai. Trong code mẫu, 503 được preinitialize `inc(0)` nên khi có traffic nó thường có series 0. Xác nhận Counter raw và total rate trước khi dùng fallback; nếu no traffic, ratio `0/0` không phải “0% lỗi”.

### 20.5. Triệu chứng D — error ratio trên 100%

Với numerator 5xx là tập con của denominator cùng source/window, tỷ lệ nên ≤1 (bỏ qua sai số nhỏ lúc query/TSDB jitter). Nếu >1 đáng kể:

- Numerator và denominator không cùng labels/instances?
- Denominator lọc `status="200"` thay vì total?
- Có duplicate targets hoặc join lỗi?
- Recording rules dùng các windows/evaluation offsets khác nhau?

Không dùng `clamp_max(ratio,1)` để che dữ liệu sai trước khi điều tra.

### 20.6. Triệu chứng E — p95 không tăng dù có slow requests

1. Histogram có được `observe` cho `slow` không?
2. `_bucket{le="0.5"}` tăng trong degraded không?
3. Có group aggregation giữ `le` và đúng `job/route`?
4. Bucket boundaries có đủ phân biệt ≤300ms vs slow 400ms?
5. Query time range còn nằm baseline/recovery không?
6. K6 actual slow probability/HTTP responses có phù hợp không?
7. Có đang dùng p50 thay p95 hoặc đơn vị ms/s bị nhầm?

### 20.7. Triệu chứng F — p95 ~450ms khi code slow 400ms

Đây có thể là **bucket interpolation** bình thường: 20% observations trong (300,500]ms, p95 nằm khoảng 75% dải bucket nên ước lượng ~450ms. So client-side k6 p95 và bucket distribution; thêm bounds quanh 0.4s nếu muốn độ chính xác cao hơn, cân nhắc series cost.

### 20.8. Triệu chứng G — Grafana heatmap đếm nhiều hơn total RPS

Classic buckets **cumulative**. Nếu panel cộng các `le` như bands rời, một request bị đếm nhiều lần. Dùng histogram-aware heatmap transformation hoặc trừ adjacent bucket rates; không sum tất cả bucket counters trực tiếp.

### 20.9. Triệu chứng H — p95 còn cao sau khi phục hồi

Đầu tiên kiểm tra:

- `rate[5m]` còn chứa degraded window tới khoảng 5 phút sau recovery.
- K6 có còn in-flight slow requests ở boundary không?
- App có thật sự nhận `scenario=ok`, không còn load cũ?
- CPU/memory/queue có đang saturated?
- Recording rule có offset/lag không?

Không reset Prometheus/Histogram chỉ để đồ thị “xanh” ngay sau recovery.

### 20.10. Triệu chứng I — k6 checks PASS nhưng `http_req_failed` ~9%

Hoàn toàn có thể **đúng kịch bản**: checks mong response 503 trong intentional error case, còn `http_req_failed` tính 503 là failed HTTP. Tổng 16 phút expected intentional 503 fraction ~9.13%. Đọc k6 tags/phases và server 5xx Counter; đừng xóa checks.

### 20.11. Triệu chứng J — Counter tăng, Histogram `_count` đứng yên

Trong code mẫu, cả hai được cập nhật trong `finally`. Nếu số liệu không gần nhau trên cùng scope/time:

- Có code path cập nhật Counter nhưng bỏ `observe`?
- Một request được count hai lần?
- Histogram label selector mất route/method?
- Process restart hoặc client library registration mismatch?
- Có hai exporters/versions chạy đồng thời?

Sửa instrumentation trước khi diễn giải percentile.

### 20.12. Triệu chứng K — Prometheus target `up=0`

Kiểm tra container health, logs, address `demo-api:8000` từ Prometheus network, port, `/metrics` exposition, scrape timeout. Một app handler có thể khỏe nhưng metrics endpoint bị chậm/không reachable; `up=0` nói scrape fail, không tự cho biết HTTP user endpoint thất bại.

### 20.13. Triệu chứng L — Prometheus query `rate` trả empty

Có thể mới có một sample, metric name/labels sai, target stale hoặc query time ngoài retention. Chạy raw Counter query, `up` và `/api/v1/targets`; dùng range đủ dài ít nhất hai samples. Không gán empty=0 khi cần phát hiện mất telemetry.

### 20.14. Triệu chứng M — alert không firing

Xác minh:

1. Rule có trong `/api/v1/rules?type=alert`.
2. Rule health ok/lastEvaluation tiến.
3. `demo:error_ratio5m:ratio` hoặc p95 **thực vượt ngưỡng**.
4. Minimum RPS >5.
5. `activeAt` và `for:2m` đã đủ chưa?
6. Source labels có ổn định không?
7. Time window pha degraded đủ dài để threshold giữ liên tục không?

Chưa firing có thể **đúng** khi ratio chưa vượt 10% vì `[5m]` đang trộn baseline.

### 20.15. Triệu chứng N — firing rồi không có Slack/email

Prometheus local firing **không có Alertmanager mặc định trong Compose mẫu**. Muốn notification cần cấu hình Alertmanager lab với receiver sink, routing/silence/inhibition/group_wait. Không sửa `for`/threshold để chữa pipeline delivery chưa được cấu hình.

### 20.16. Triệu chứng O — Grafana gọi Prometheus URL sai

Trong Grafana container, `http://127.0.0.1:9090` trỏ vào chính Grafana container, không phải Prometheus. Dùng `http://prometheus:9090` qua Compose network. Nếu Grafana chạy **trên host**, dùng `http://127.0.0.1:9090`.

### 20.17. Triệu chứng P — CPU host tăng và kết quả biến động

K6, demo-api, Prometheus và Grafana cùng host có thể tranh chấp CPU/disk/network. Dừng những workloads khác không cần thiết trong **lab riêng**, giảm traffic nếu vượt giới hạn an toàn, hoặc tách load generator. Ghi host contention là giới hạn phương pháp.

### 20.18. Mẫu điều tra ngắn

```text
SYMPTOM: error ratio rỗng at 10:05 UTC
PROMETHEUS_INSTANCE: demo-lab Prometheus
K6_PHASE: degraded, target 20/s
K6_DROPPED_ITERATIONS: ...
SCRAPE_UP: ...
RAW_503_COUNTER_PRESENT: ...
RAW_TOTAL_COUNTER_PRESENT: ...
RATE_NUMERATOR: ...
RATE_DENOMINATOR: ...
WINDOW: [5m], evaluation time: ...
ROOT_CAUSE: ...
FIX & RETEST: ...
```

Không chấp nhận root cause “Prometheus bị lỗi” nếu chưa xác định là ingestion/query/semantics/metadata hay generator.

## 21. Thí nghiệm mở rộng: thay đổi tải có chủ đích

### 21.1. Tại sao cần một biến độc lập mỗi lần?

Kịch bản gốc thay đổi **cả arrival rate, error probability và slow probability** ở pha degraded. Nó dạy cách đọc ba signals cùng lúc, nhưng không đủ để xác định một quan hệ nhân quả cụ thể, chẳng hạn “RPS tăng gây p95 tăng”. Muốn phân tích ảnh hưởng riêng:

- Giữ hai yếu tố cố định.
- Thay **một** yếu tố.
- Chạy đủ lâu để window ổn định.
- Lặp lại nếu cần khoảng tin cậy.

### 21.2. Thí nghiệm E1 — chỉ tăng traffic

```text
Baseline: rate=10/s, P(error)=0%, P(slow)=0%
Variant:  rate=20/s, P(error)=0%, P(slow)=0%
```

Kỳ vọng RPS tăng; error ratio/p95 lý tưởng gần baseline nếu server không saturate. Nếu p95 tăng mạnh dù tất cả requests chỉ `scenario=ok`, có thể do contention, queueing hoặc load-generator bottleneck. Đây là test hữu ích hơn để nghiên cứu capacity.

### 21.3. Thí nghiệm E2 — chỉ tăng error probability

```text
Both phases: 20 req/s, 0% slow
Before: 0% errors
After:  15% errors
```

Expected 5xx/s tăng ~3; p95 latency có thể đổi **không tương xứng** vì error path delay 60ms khác ok path 25ms. Đừng mặc định lỗi luôn chậm.

### 21.4. Thí nghiệm E3 — chỉ tăng slow probability

```text
Both phases: 20 req/s, 0% errors
Before: 0% slow
After:  20% slow
```

Expected p95 và fraction >300ms tăng; 5xx remains ~0%. Phân tích này giúp nhận diện **latency degradation không đi kèm HTTP errors**.

### 21.5. Thí nghiệm E4 — độ dài slow requests

Giữ 20% slow, thay `sleep(0.4)` thành `sleep(0.8)` **chỉ trong bản app lab**. Nếu histogram có bounds `0.5` và `1.0`, p95 dự kiến chuyển sang (0.5,1.0]s. Đo thêm k6 dropped iterations vì mỗi slow request chiếm VU lâu hơn.

### 21.6. Thí nghiệm E5 — bucket resolution

So hai phiên bản histogram:

```text
Version A bucket bounds: 0.1, 0.3, 0.5, 1, +Inf
Version B bucket bounds: 0.1, 0.3, 0.35, 0.4, 0.45, 0.5, 1, +Inf
```

Giữ cùng workload. Phiên bản B có thể cho percentile estimate gần raw k6 latency hơn quanh 400ms nhưng tăng `_bucket` series. **Không** đổi histogram bucket schema trong một lượt test rồi gộp data hai schema như thể đồng nhất; dùng rollout/lab tách và record version.

### 21.7. Thí nghiệm E6 — thay scrape interval

So scrape 5s vs 30s, giữ workload và metrics:

- RPS 5m về lâu dài nên gần nhau.
- Đồ thị ngắn hạn có temporal resolution khác.
- Samples/s vào TSDB khác ~6 lần cho cùng series.
- Query `rate[30s]` khi scrape 30s dễ thiếu samples/jitter.

Không kết luận “ít samples hơn = ít requests hơn”.

### 21.8. Thí nghiệm E7 — thay PromQL range window

Với cùng raw data, vẽ `rate[1m]`, `rate[5m]` và `rate[10m]`. Tại pha chuyển đổi, 1m phản ứng nhanh, 10m chậm hơn và trộn nhiều pha. Phân tích tradeoff giữa **noise** và **time-to-detect**.

### 21.9. Thí nghiệm E8 — mô hình tải closed và open

So `constant-vus` 10 VUs với `constant-arrival-rate` 20/s trong lúc latency tăng. Closed-model RPS có thể giảm khi responses chậm do mỗi VU chờ hoàn tất; open-model cố duy trì starts/s nếu đủ VUs. Không gọi hai test có VUs khác nhau là “cùng tải”.

### 21.10. Thí nghiệm E9 — client timeout ngắn

Trong lab, đổi timeout từ 3s xuống 100ms trong khi slow path 400ms. K6 bắt đầu thấy nhiều client timeouts, nhưng server có thể vẫn hoàn tất request và ghi HTTP 200 cùng duration 400ms. Đây là test **khác điểm quan sát**, phải có stop condition để không gây quá tải.

### 21.11. Thí nghiệm E10 — recording rule vs raw query

So panel `demo:duration_p95_5m:seconds` (được evaluate mỗi 15s) với raw `histogram_quantile(...[5m])` tại timestamps gần nhau. Chênh lệch nhỏ có thể do evaluation time/recorded series freshness; lớn hơn cần kiểm tra query labels/source/rule health.

### 21.12. Thí nghiệm E11 — histogram per-instance

Nếu có hai demo-api instances trong staging:

```promql
histogram_quantile(
  0.95,
  sum by(instance,le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

so với p95 aggregate:

```promql
histogram_quantile(
  0.95,
  sum by(le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Đừng average per-instance p95 để tính global p95. Đảm bảo cả hai instances có cùng bucket layout, tránh duplicate scrapes làm đếm traffic hai lần.

### 21.13. Thí nghiệm E12 — label cardinality có giới hạn

Trong exporter lab, thêm `region="a|b|c"` **với đúng 3 values** và chia requests theo vùng; đo series count trước/sau. Không tạo raw request IDs hoặc session IDs nhằm minh họa explosion — có thể dùng phép tính trên giấy để chứng minh rủi ro mà không gây TSDB stress.

### 21.14. Thí nghiệm E13 — không có traffic

Tạm ngừng k6 nhưng vẫn giữ app và Prometheus healthy:

```promql
up{job="demo-api"}               # vẫn 1
sum(rate(demo_http_requests_total[5m])) # giảm dần về 0
```

Error ratio có thể NaN khi denominator=0. **Không** hiển thị 0% lỗi như health PASS nếu dịch vụ đáng lẽ phải nhận traffic.

### 21.15. Thí nghiệm E14 — service không scrape được

Chỉ trong lab, cho demo-api container không reachable trong khi target vẫn được Prometheus discovered; `up=0`, server-side Counter dừng cập nhật và có thể stale. Một k6 request lúc này bị network error, không phải intentional 503. Test cảnh báo `DemoScrapeTargetDown`; **khôi phục lab ngay** sau khi thu bằng chứng.

### 21.16. Thí nghiệm E15 — native histograms

Nếu chọn một SDK/backend thực hỗ trợ native histogram, đo cùng workload và so:

- Classic bucket series count vs native histogram samples.
- Query `histogram_quantile` theo sample type.
- `histogram_count`, `histogram_sum` và `histogram_fraction`.
- Cardinality/TSDB storage/Prometheus version constraints.

**Không kỳ vọng** Python app ở mục 5 tự chuyển native chỉ vì đổi PromQL; đây là dự án mở rộng có instrumentation mới.

### 21.17. Thí nghiệm E16 — OpenTelemetry pipeline

Trong kiến trúc thật, instrumentation có thể phát OTel metrics qua Collector rồi export Prometheus. Khi làm bản mở rộng, đối chiếu temporality, histogram bucket translation, resource attributes→labels, scrape metadata và cardinality. Test **đúng một pipeline ingest** để tránh đếm trùng dữ liệu do app vừa expose /metrics vừa được Collector export cùng metric.

### 21.18. Thí nghiệm E17 — tail latency khi có spike ngắn

Cho 30s slow 80% rồi trở lại 0%, giữ rate không đổi. Xem p95 `[1m]` và `[5m]`; cửa sổ dài hơn làm tail spike tồn tại trên graph lâu hơn. Kết luận **window là một phần định nghĩa SLI**, không chỉ tham số hiển thị.

### 21.19. Thí nghiệm E18 — kiểm tra tính nhất quán Counter và Histogram count

```promql
sum(rate(demo_http_requests_total[5m]))
-
sum(rate(demo_http_request_duration_seconds_count[5m]))
```

Theo code mẫu, expected gần 0 (có jitter/precision). Nếu lệch đáng kể, kiểm tra cùng scope và one-observe-per-request. Đừng dùng phép trừ này khi Counter có thêm requests từ routes mà histogram không instrument.

### 21.20. Nguyên tắc diễn giải mọi biến thể

Trong mỗi thí nghiệm mới, ghi:

```text
Independent variable changed:
Variables held constant:
Expected change in RPS:
Expected change in 5xx:
Expected change in latency distribution:
Expected change in resource usage:
Observed values / uncertainties:
Alternative explanations:
```

Không gọi “RPS tăng làm 5xx tăng” là quan hệ nhân quả nếu bạn cũng tăng xác suất `scenario=error` trong cùng thay đổi.

## 22. Báo cáo dự án và tiêu chí nghiệm thu

### 22.1. Cấu trúc báo cáo

Một báo cáo đủ kiểm chứng cần có:

1. **Mục tiêu/SLO:** RPS, 5xx ratio, p95, ≤300ms fraction.
2. **Môi trường:** images/versions, host resources, network, Prometheus scrape/eval interval.
3. **Workload:** k6 scenarios/phases, target arrival rates, VUs, error/slow probabilities.
4. **Input integrity:** `up`, exporter metrics, k6 `dropped_iterations` và process restarts.
5. **Data:** PromQL queries exact + UTC timestamps + chart panels.
6. **Kết quả:** expected và actual cho từng phase, có đơn vị.
7. **Phân tích:** histogram interpolation, window smoothing, error-vs-latency overlap limitations.
8. **Alerts:** firing/resolved state, reasons/`for`, notification test scope.
9. **Chi phí/độ bền:** cardinality, TSDB samples, host saturation, route label policy.
10. **Hạn chế/kế hoạch:** khác biệt client/server, không có production workload, hướng cải thiện.

### 22.2. Mẫu metadata của một run

```text
RUN_ID: demo-load-001
RUN_START_UTC: 2026-12-01T10:00:00Z
RUN_END_UTC: 2026-12-01T10:16:00Z
SUT: demo-api container, Python 3.12
METRICS_LIBRARY: prometheus-client 0.21.1
PROMETHEUS_IMAGE: prom/prometheus:v3.5.0
K6_IMAGE: ghcr.io/grafana/k6:0.54.0
SCRAPE_INTERVAL: 5s
EVALUATION_INTERVAL: 15s
PHASES: baseline 3m/10rps; degraded 7m/20rps; recovery 6m/10rps
K6_DROPPED_ITERATIONS: <actual>
APP_RESTARTS: <actual>
PROMETHEUS_UP: <actual>
NOTES: Synthetic lab only
```

Các timestamps/versions trong ví dụ chỉ làm template; thay bằng dữ liệu thực, không sao chép nguyên `2026-12-01...` làm kết quả đo đã chạy.

### 22.3. Mẫu số liệu ba pha

| Field | Baseline late | Degraded plateau | Recovery settled |
|---|---:|---:|---:|
| Evaluation timestamp UTC | | | |
| Target rate (iterations/s) | 10 | 20 | 10 |
| Actual k6 http_reqs/s | | | |
| Prometheus RPS | | | |
| Prometheus 5xx/s | | | |
| Prometheus 5xx ratio % | | | |
| Server mean latency ms | | | |
| Server p50 ms | | | |
| Server p95 ms | | | |
| Server p99 ms | | | |
| Fraction ≤300ms % | | | |
| k6 client p95 ms | | | |
| k6 dropped iterations | | | |
| `up` / query warnings | | | |
| Alert state | | | |

### 22.4. Mẫu báo cáo tóm tắt điều tra

```text
KPI-1 TRAFFIC
Expected: baseline 10rps, degraded 20rps, recovery 10rps
Observed: ...
Reason of deviations: ...

KPI-2 ERRORS
Expected: 0% / ~15% / 0%
Observed: ...
5xx definition + total denominator: ...

KPI-3 LATENCY
Expected: p95 grows, <=300ms fraction ~100/80/100%
Observed: ...
Histogram bucket interpolation caveat: ...

INTEGRITY
k6 dropped iterations: ...
Prometheus scrape and process resets: ...
Time alignment / PromQL window: ...

DECISION
What do measurements support?
What remains unproven?
What would be changed in production instrumentation?
```

### 22.5. Tiêu chí số liệu

**PASS** nếu:

- Target `up=1` ở các pha đo (trừ các test negative riêng).
- Counter/status histogram xuất đúng labels và tăng theo /work requests.
- PromQL RPS/5xx ratio/p95/bucket fraction có đầy đủ query strings/time scopes.
- Error/slow patterns phù hợp qualitatively với input probabilities.
- k6 `dropped_iterations` được đo và không bị giấu.
- Recovery trend được giải thích bằng rate windows.

Không yêu cầu RPS/p95 bằng giá trị lý thuyết tới hai chữ số thập phân.

### 22.6. Tiêu chí correctness của giải thích

**FAIL về kiến thức** nếu báo cáo:

- Cộng cumulative buckets để tính total requests.
- Lấy `avg(p95_per_instance)` làm global p95.
- Dùng `count(request_counter)` làm total requests.
- Dùng raw Counter hoặc `increase[5m]` mà gọi requests/s.
- Coi 503 có latency thấp là successful request.
- Coi k6 20 iterations/s đồng nghĩa Prometheus ghi 20 samples/s cho Counter.
- Coi null/missing ratio là error 0% và system healthy.
- Coi p95 450ms chứng minh mọi request slow đúng 450ms.
- Tuyên bố test runtime PASS khi chỉ có bảng expected trên giấy.

### 22.7. Rubric đánh giá dự án (100 điểm)

| Hạng mục | Điểm tối đa | Yêu cầu |
|---|---:|---|
| Instrumentation và label design | 20 | Counter/Histogram đúng units, bounded labels, no double counting |
| Prometheus scrape/config | 10 | `up`, raw metric availability, correct targets/time |
| k6 test design | 15 | Ba pha, correct arrival model, VUs, dropped iterations |
| PromQL traffic/errors | 15 | `rate`, aggregation, denominator, no-data guard |
| Histogram/p95/SLO | 20 | Cumulative buckets, p50/p95/p99, boundary fractions, interpretation |
| Dashboard + recording/alerts | 10 | Labels, units, `for`, loaded rules, evidence |
| Báo cáo và triage | 10 | Actual vs expected, limitations, source-of-truth |
| **Tổng** | **100** | |

### 22.8. Phân hạng kết quả

- **90–100:** Có đủ evidence ở cả generator/application/Prometheus/alerts, giải thích sai khác chính xác.
- **75–89:** Đo được ba signals, có runbook và dashboard, còn thiếu một vài kiểm chứng integrity.
- **60–74:** Đo cơ bản được nhưng chưa chứng minh load đạt target hoặc histogram semantics.
- **Dưới 60:** Chưa tái lập được pipeline hoặc nhầm công thức cốt lõi.

Đây là rubric học tập, không phải SLA production.

### 22.9. Nếu lab không chạy được

Người học có thể nộp bản thiết kế và tính số liệu **SIMULATED**, trình bày:

- Hệ số tải và counts lý thuyết.
- PromQL expressions đúng cú pháp/ngữ nghĩa.
- Dự đoán phân phối và error ratio.
- Cách kiểm chứng bằng runtime khi có môi trường.

Nhưng không ghi kết quả `promtool check config`/`docker compose up`/Grafana runtime là PASS nếu không thực thi.

### 22.10. Khi nào nên lặp lại test?

Lặp khi:

- Có dropped iterations đáng kể hoặc host saturation.
- Số failures ngoài intentional errors lớn.
- Prometheus scrape failed/restarted giữa pha.
- Recording rule mới được nạp sau khi k6 đã chạy.
- Lần đầu charts dùng cửa sổ/matcher sai.
- Sự biến động ngẫu nhiên quá lớn so với kích thước samples.

Giữ điều kiện giống nhau và report run IDs, không chọn duy nhất run đẹp nhất rồi bỏ các run fail.

## 23. Hai mươi bài tập có lời giải

**Quy ước:** Bài tập dùng tham số workload của lab: baseline 3 phút/10 req/s, degraded 7 phút/20 req/s với P(error)=15%, P(slow)=20%, recovery 6 phút/10 req/s. Giả sử không dropped iterations, mỗi iteration đúng một request, tất cả requests tới handler, không restart/scrape gap trừ khi bài nêu khác. Các giá trị lý thuyết là **expected**, không phải runtime measurements.

### 23.1. Bài 1 — tổng requests theo kịch bản

Tính số requests dự kiến của mỗi pha và toàn bộ test 16 phút.

**Lời giải:**

```text
Baseline:  3 × 60 × 10 = 1.800 requests
Degraded:  7 × 60 × 20 = 8.400 requests
Recovery:  6 × 60 × 10 = 3.600 requests
Total:                  13.800 requests
```

Tổng 13.800 là lý thuyết; nếu `dropped_iterations` hoặc failed network requests xảy ra, không tự dùng nó làm actual count.

### 23.2. Bài 2 — số requests 503 trong degraded

Degraded dự kiến 8.400 requests, xác suất intentional error 15%. Tính expected HTTP 503.

**Lời giải:** `8.400×0.15=1.260` HTTP 503 trung bình kỳ vọng. Do random generator, actual count có variance; không bắt buộc đúng 1.260.

### 23.3. Bài 3 — lỗi toàn lượt chạy khác lỗi trong degraded

Chỉ degraded có 503, baseline/recovery đều 0. Tính tỷ lệ lỗi 5xx trên toàn bộ requests và giải thích vì sao không bằng 15%.

**Lời giải:** `1.260 / 13.800 ≈ 0.0913 = 9.13%`. Phần baseline/recovery healthy kéo global rate xuống. Một Prometheus query `rate[5m]` ở plateau degraded vẫn có thể gần 15%, vì nó đo một window khác.

### 23.4. Bài 4 — 5xx throughput

Trong plateau degraded, achieved RPS=20/s và 15% trả 503. Tính 5xx/s và 2xx/s.

**Lời giải:** `20×0.15=3` errors/s, `20×0.85=17` HTTP 200/s, nếu không có 400/500 ngoài intended 503 và service nhận đủ tải.

### 23.5. Bài 5 — ý nghĩa của `count`

Ứng dụng init bốn status labels cho Counter. Biểu thức:

```promql
count(demo_http_requests_total{job="demo-api"})
```

có thể trả 4. Nó có nghĩa ứng dụng đã xử lý 4 requests?

**Lời giải:** **không**. `count` đếm **số time series** được chọn; mỗi status label là một series (200,400,500,503). Muốn requests/s dùng `sum(rate(...[5m]))`, muốn approximate request count trong window dùng `sum(increase(...[5m]))`.

### 23.6. Bài 6 — 5m rate ở ranh giới

Degraded bắt đầu tại 10:03, có 20/s và error share 15%; baseline trước đó không 503. Tại 10:04, query ratio `rate[5m]` có buộc bằng 15% không?

**Lời giải:** **không**. Window 09:59–10:04 chứa nhiều baseline healthy samples và một phần degraded, nên ratio thấp hơn plateau. Với sample rate/traffic khác nhau, ratio không đơn giản tuyến tính theo tỉ lệ thời gian; phải tính numerator/denominator từ actual Counter slopes.

### 23.7. Bài 7 — giả lập một window đầy đủ

Trong 5 phút degraded steady state:

```text
Total requests = 6.000
HTTP 503       =   900
Slow HTTP 200  = 1.200
Fast HTTP 200  = 3.900
```

Tính RPS, 5xx/s, error ratio và fast+success fraction.

**Lời giải:**

```text
RPS           = 6.000 / 300 = 20/s
Errors/s      =   900 / 300 = 3/s
Error ratio   =   900 / 6.000 = 15%
Fast+success  = 3.900 / 6.000 = 65%
```

Chú ý fast+success khác cả HTTP success 85% và latency ≤300ms 80%.

### 23.8. Bài 8 — cumulative bucket counts

Với 100 duration observations:

```text
le=0.05 → 65
le=0.10 → 80
le=0.30 → 80
le=0.50 → 100
le=+Inf → 100
```

Tính count cho dải (0.05,0.10] và (0.30,0.50].

**Lời giải:** `80-65=15` ở (0.05,0.10], `100-80=20` ở (0.30,0.50]. **Không** cộng các cumulative counts thành 425 requests.

### 23.9. Bài 9 — tính tỷ lệ latency ≤300ms

Một 5m window có `bucket{le="0.3"}` tăng 4.800 observations và histogram `_count` tăng 6.000. Tính fraction.

**Lời giải:** `4.800/6.000=0.80=80%`. Nếu SLO đòi ≥95% ≤300ms, window đó **vi phạm latency-only SLO**.

### 23.10. Bài 10 — median không cho thấy tail

Từ distribution 65% fast ~25ms, 15% 503 ~60ms, 20% slow ~400ms, có phải p50 chắc chắn >300ms vì p95 >300ms không?

**Lời giải:** **không**. Ít nhất 65% observations vẫn dưới 50ms, nên p50 thuộc nhóm fast; p95 thuộc tail slow. Median thấp không đồng nghĩa không có tail latency.

### 23.11. Bài 11 — p95 nội suy bucket

Histogram rate trên degraded plateau có cumulative fractions:

```text
P(duration ≤0.3s)=0.80
P(duration ≤0.5s)=1.00
```

Ước lượng p95 theo linear interpolation trong classic bucket (0.3,0.5].

**Lời giải:**

\[
0.3+\frac{0.95-0.80}{1.00-0.80}(0.5-0.3)
=0.3+0.75\times0.2=0.45\text{ s}
\]

Kết quả **450ms** là ước lượng từ buckets, không chứng minh raw p95 chính xác 450ms. Các slow requests có thể nằm gần 400ms.

### 23.12. Bài 12 — mean latency

Giả sử durations đúng cố định: 65% ×25ms, 20% ×400ms, 15% ×60ms. Tính mean.

**Lời giải:** `0.65×25+0.20×400+0.15×60=105.25ms`. Baseline mean ~25ms, degraded tăng mạnh do 20% tail requests. Average không thay thế p95/p99.

### 23.13. Bài 13 — tỷ lệ giao không bằng tích của hai tỷ lệ biên

Từ mô hình degraded: success 85%, latency≤300ms 80%. Một người nhân `0.85×0.80=68%` và gọi “good SLI”. Đúng?

**Lời giải:** không. Đó là phép nhân dưới giả định **độc lập** chưa có căn cứ. Với script được biết, fast+success chính xác theo lý thuyết **65%**. Để đo joint success+latency từ metrics thật, instrument joint Counter hoặc histogram theo status-class phù hợp.

### 23.14. Bài 14 — chi phí histogram series

Một classic histogram có 9 finite buckets, một `+Inf` bucket, một `_sum`, một `_count`, tất cả cùng một set labels. Có bao nhiêu core series?

**Lời giải:** `9+1+1+1=12`. Nếu có 4 Counter status label series, hai metric families tạo **16 core series** cho route/method trong lab, chưa gồm `_created`, process metrics hoặc target labels/multiple instances.

### 23.15. Bài 15 — cardinality khi nhiều routes

Giả sử 500 normalized routes, 2 methods, 5 statuses và một histogram 12 series/route-method. Tính core series/instance của Counter và Histogram.

**Lời giải:**

```text
Counter:   500×2×5  =  5.000
Histogram: 500×2×12 = 12.000
Total core           = 17.000
```

Đây là upper estimate nếu mọi label combinations đều xuất hiện. Thêm raw user/request ID có thể làm cardinality tăng không giới hạn; không giải quyết bằng cách chỉ giảm scrape frequency.

### 23.16. Bài 16 — scrape interval và TSDB samples

Metric có 16 core series, scrape 5s. Tính Prometheus samples/s của core series. So với scrape 30s.

**Lời giải:** 5s → `16/5=3.2 samples/s`; 30s → `16/30≈0.533 samples/s`. Ratio ~6×. Con số **không phải** application RPS (có thể là 10–20 requests/s).

### 23.17. Bài 17 — vì sao `sum(rate())` tốt hơn `rate(sum())`?

Hai instances cùng expose Counter, một instance restart giữa cửa sổ. Biểu thức `rate(sum(counter)[5m:])` có thể gặp gì?

**Lời giải:** reset của một instance có thể bị che bởi Counter của instance kia đang tăng, khiến phép rate trên tổng Counter giả định monotonic sai. Dùng `sum(rate(counter[5m]))` để PromQL xử lý reset **từng series trước khi aggregation**.

### 23.18. Bài 18 — mất dữ liệu khi traffic bằng 0

App và Prometheus healthy, k6 dừng, tất cả request counters giữ nguyên. Tỷ lệ lỗi `0/0` trong window là bao nhiêu?

**Lời giải:** không có tỷ lệ lỗi quan sát có ý nghĩa. Trong PromQL, phép chia 0/0 có thể là `NaN`; nếu series absent có thể empty. Không gán 0% làm chứng cứ service healthy. Dùng minimum-traffic guard và expected-traffic alert riêng khi có baseline giao dịch.

### 23.19. Bài 19 — timing của alert

Rule group evaluate mỗi 15s. Error ratio lần đầu vượt threshold tại 10:06:15, giữ liên tục; `for:2m`. Mốc firing sớm nhất?

**Lời giải:** **10:08:15** nếu các evaluations matching liên tục và không có errors/restarts/identity change. Không tính `for` từ 10:03 khi k6 bắt đầu degraded nếu threshold chỉ vượt tại 10:06:15.

### 23.20. Bài 20 — k6 đạt target hay chưa?

K6 configured 20 iterations/s trong 7m; summary có `dropped_iterations=900`. Service ghi được 7.500 /work requests degraded, gần 0 transport errors. Có thể báo “đã thử đủ 8.400 requests, server chỉ xử lý 7.500 nên lỗi 900 requests” không?

**Lời giải:** **không**. `dropped_iterations` là **iterations không được k6 bắt đầu** (vì không có VUs available hoặc lịch bị lỡ), không phải 900 HTTP requests mà server đã nhận rồi thất bại. Với 1 request/iteration, 8.400 planned −900 dropped ≈7.500 requests started là có thể phù hợp. Kiểm tra k6 actual `http_reqs`, generator saturation và server Counter để xác minh; không gán 900 dropped thành 503.

### 23.21. Tình huống tổng hợp — số đo mâu thuẫn tưởng tượng

Một lượt chạy trong lab có báo cáo sau:

```text
Scrape interval: 5s
Prometheus rules: evaluate every 15s
Load: baseline 3m / degraded 7m / recovery 6m

During late degraded:
k6 target rate                    20 iterations/s
k6 achieved HTTP requests/s       19.8/s
k6 dropped iterations             35 (whole test)
Prometheus /work requests/s       19.6/s
Prometheus HTTP 5xx/s              2.9/s
Prometheus error ratio            14.8%
Prometheus p50 server              35ms
Prometheus p95 server             448ms
Prometheus latency <=300ms        81%
k6 HTTP p95 client               411ms

At recovery start:
Prometheus error ratio [5m]       12.2%
Prometheus p95 [5m]              442ms

At recovery settled (+5.5m):
Prometheus error ratio [5m]        0.1%
Prometheus p95 [5m]               48ms
Prometheus up{job="demo-api"}      1
```

**Yêu cầu:**

1. Có đạt đúng 20 req/s tuyệt đối không? Vì sao?
2. `dropped_iterations=35` có nghĩa ứng dụng trả 35 HTTP 503 không?
3. HTTP 5xx/s≈2.9 và RPS≈19.6 có consistent với 14.8% không?
4. Vì sao Prometheus p95 448ms có thể cao hơn k6 p95 411ms?
5. Vì sao error ratio và p95 chưa giảm ngay lúc recovery bắt đầu?
6. Có thể khẳng định 81% ≤300ms đồng nghĩa 81% successful+fast không?
7. `up=1` và p95 hồi phục có chứng minh production SLA không?
8. Nếu muốn đánh giá hệ thống chịu được 20 req/s dưới **zero intentionally injected errors**, phải sửa thí nghiệm thế nào?

**Lời giải mẫu:**

1. **Không đạt tuyệt đối**; achieved 19.8/s là gần target, nhưng có 35 dropped iterations. Xem mức chấp nhận load error budget và variance, không tự làm tròn thành “20.0/s duy trì mọi giây”.
2. **Không**; dropped là sự kiện **load generator không khởi phát iteration**, không phải HTTP 503 từ app. Phải so riêng `http_req_failed` và server status Counter.
3. `2.9/19.6≈0.148=14.8%`, tương thích với intentional error probability 15% có sampling noise.
4. Prometheus classic histogram **nội suy theo bucket**, k6 có raw client-side distribution; chúng dùng measurement points và windows khác nhau. 448ms vs 411ms chưa phải contradiction.
5. `rate[5m]` còn chứa degraded samples sau khi nguồn tải chuyển recovery; các biểu đồ sẽ wash out theo thời gian, và `for`/recording evaluation có thêm cadence.
6. **Không**. Histogram không có status label, 503 nhanh được tính vào latency≤300ms. Cần joint Counter hoặc histogram/SLI instrumentation phù hợp.
7. **Không**. Đây là synthetic 16-minute lab, không đại diện seasonality, dependencies, production autoscaling hay SLO 30 ngày.
8. Chạy **E1 only traffic increase**: 10→20 req/s giữ `P(error)=0`, `P(slow)=0` (hoặc giữ workload baseline khác constant); so RPS/latency/errors và resource saturation; chạy lặp/có control, giữ nguyên k6 VU budget.

**Tiêu chí pass:** phân biệt load target/actual, errors vs dropped, histogram quantile approximation, rolling-window smoothing và giới hạn quy kết nguyên nhân.

## 24. Checklist nghiệm thu và tài liệu tham khảo chính thức

### 24.1. Checklist an toàn và môi trường

- [ ] Có quyền chạy load test trên **lab/staging**, không test production/public third-party URLs.
- [ ] Target `BASE_URL` đã được kiểm tra bằng mắt và DNS/network mapping đúng.
- [ ] Host-published ports của demo-api/Prometheus/Grafana bind localhost.
- [ ] Không bật lifecycle/admin APIs trên public network.
- [ ] Load generator, Prometheus và demo-api không có credential hoặc dữ liệu nhạy cảm của user thật.
- [ ] Có stop condition về CPU, RAM, disk, `dropped_iterations` và `up`.
- [ ] Có thể dừng riêng k6 mà không mất Prometheus TSDB data cần phân tích.
- [ ] Thư mục Compose/project được nhận diện rõ, không xóa volumes ngoài phạm vi lab.
- [ ] Đã ghi image tags/digests và môi trường host để tái lập.
- [ ] Đã phân biệt command được viết trong bài với command **thật sự được thực thi**.

### 24.2. Checklist instrumentation

- [ ] `/healthz` trả HTTP 200 trong điều kiện app healthy.
- [ ] `/metrics` xuất Prometheus text exposition hợp lệ.
- [ ] `/work?scenario=ok` trả 200, `slow` trả 200, `error` trả 503.
- [ ] Counter dùng `_total` trong exposition và có labels `route,method,status` bounded.
- [ ] Không dùng `request_id`/raw URL path/user_id/timestamp làm labels.
- [ ] Histogram base name có `_seconds`, buckets đúng đơn vị seconds.
- [ ] Histogram có bounds gần 300ms và các mức slow dự kiến.
- [ ] `_bucket{le="+Inf"}`, `_sum`, `_count` hiện diện.
- [ ] Mỗi `/work` được count đúng một lần, observe duration đúng một lần.
- [ ] `/metrics` và `/healthz` không làm tăng application request Counter.
- [ ] HTTP 503 nhanh vẫn được count là 5xx và observation latency.
- [ ] Không tự suy status-specific latency nếu histogram không có status label.
- [ ] Có kế hoạch metric contract/labels khi chuyển sang native histogram hoặc OpenTelemetry.

### 24.3. Checklist Prometheus

- [ ] `promtool check config` chạy trên **đúng filesystem/config** mà server dùng.
- [ ] `promtool check rules` PASS cho `prometheus/rules.yml`.
- [ ] `rule_files` đúng path/container mount và rules xuất hiện trong `/api/v1/rules`.
- [ ] `up{job="demo-api"}=1` trước và trong phép đo bình thường.
- [ ] `scrape_samples_scraped` có giá trị và target `lastError` trống.
- [ ] Scrape 5s và evaluation 15s được ghi trong báo cáo; không suy là mặc định universal.
- [ ] Counters/histograms có đủ samples để `rate[5m]` hoạt động.
- [ ] Jobs/routes/instances trong raw metrics/PromQL khớp source data.
- [ ] Không trộn hai Compose projects hoặc duplicate scrape targets khi tổng hợp traffic.
- [ ] Khi process restart, ghi timestamp và dùng `rate` để xử lý Counter resets.
- [ ] API warnings/infos được kiểm tra nếu quantile trống/khác kỳ vọng.
- [ ] Recording rules health và `lastEvaluation` được kiểm tra sau deploy.
- [ ] TSDB/head/volume metrics có observer nếu bài được mở rộng cho tải lớn.

### 24.4. Checklist k6 và tính chất workload

- [ ] `constant-arrival-rate` được chọn có chủ đích thay vì `constant-vus`.
- [ ] Một iteration gửi đúng một `GET /work` trong kịch bản được đo.
- [ ] Ba pha baseline 3m, degraded 7m, recovery 6m có mốc UTC thực.
- [ ] Target rates 10/20/10 req/s được ghi cùng `http_reqs` actual.
- [ ] P(error)=15%, P(slow)=20%, P(ok)=65% chỉ trong degraded.
- [ ] Kịch bản cố ý HTTP 503 được check với expected status 503, không phải “Unexpected error”.
- [ ] `http_req_failed` được diễn giải theo client HTTP/network semantics.
- [ ] Không đặt global error threshold dưới 1% rồi coi intentionally injected 503 là regression.
- [ ] `dropped_iterations` được đọc và giải thích trước khi kết luận load đạt target.
- [ ] VUs đủ để giữ schedule nhưng không overload host.
- [ ] Không thêm `sleep()` vô ích vào arrival-rate iterations.
- [ ] `gracefulStop` và requests in-flight ở boundaries được ghi làm giới hạn.
- [ ] Có ít nhất một snapshot degraded **plateau**, không chỉ đầu phase.

### 24.5. Checklist PromQL Traffic/Errors

- [ ] Counter raw không bị gọi là requests/s.
- [ ] RPS dùng `sum(rate(counter[5m]))`, không `count(counter)`.
- [ ] `rate` áp dụng **trước aggregation** để xử lý resets.
- [ ] Queries có `job="demo-api"` và route labels đúng scope.
- [ ] RPS theo status dùng `sum by(status)` khi cần.
- [ ] 5xx numerator chỉ chọn `status=~"5.."` theo định nghĩa.
- [ ] Error denominator là **tổng requests cùng scope/window**, không chỉ HTTP 200.
- [ ] Error ratio hiển thị đúng unit 0–1 hay 0–100.
- [ ] No-traffic denominator=0 không bị diễn giải thành 0% lỗi healthy.
- [ ] Có minimum traffic guard cho alert ratio/p95 trong lab.
- [ ] 4xx/business errors được phân loại riêng nếu SLI yêu cầu.
- [ ] Raw counter/status breakdown được so với k6 actual request counts.
- [ ] `rate[1m]` và `rate[5m]` không bị so như hai phép đo cùng window.

### 24.6. Checklist Histogram/Latency

- [ ] Classic histogram `_bucket` được hiểu là **cumulative**.
- [ ] Không cộng các bucket values/rates để tính total requests.
- [ ] Dải riêng được tính bằng **hiệu hai cumulative buckets kề nhau**.
- [ ] Bucket `le="0.3"` tồn tại thật để tính SLO ≤300ms.
- [ ] Histogram `_count` rate gần application RPS cùng scope.
- [ ] Mean latency dùng `rate(_sum)/rate(_count)`.
- [ ] p50/p95/p99 dùng `histogram_quantile` trên `sum by(...,le)(rate(_bucket))`.
- [ ] Không bỏ `le` khi aggregate classic buckets.
- [ ] Không average p95 per-instance để báo global p95.
- [ ] Không coi p95 từ classic histogram là raw percentile hoàn toàn chính xác.
- [ ] Đã giải thích có thể nội suy p95≈450ms dù slow requests ~400ms.
- [ ] Units seconds/milliseconds được trình bày nhất quán.
- [ ] Một p95 với rất ít observations phải được diễn giải kèm traffic volume.
- [ ] Latency ≤300ms không đồng nghĩa request vừa fast **và** HTTP success.
- [ ] Nếu muốn joint SLI, có Counter hoặc instrumentation đo cả status và latency cùng một request.
- [ ] Grafana heatmap hiểu đúng cumulative buckets và bucket conversions.

### 24.7. Checklist Rules/Alerts/Dashboard

- [ ] Recording metrics `demo:request_rate5m:rps`, `demo:error_ratio5m:ratio` và `demo:duration_p95_5m:seconds` có data.
- [ ] Recording groups evaluate thành công và labels đúng.
- [ ] Alert ratio >10% và p95 >300ms dùng minimum RPS guard >5/s.
- [ ] `for:2m` tính từ **first matching evaluation**, không từ k6 phase start.
- [ ] Alert statuses pending/firing được quan sát qua `/api/v1/alerts`/`ALERTS` nếu lab chạy.
- [ ] Recovery được giải thích bằng `[5m]` window washout và rule evaluation cadence.
- [ ] Không tuyên bố notification đã gửi khi không có Alertmanager trong Compose mẫu.
- [ ] Dashboard có RPS/5xx ratio/p50/p95/p99/bucket fraction và target health.
- [ ] Dashboard có phase annotations đúng UTC.
- [ ] Legends giữ đúng job/route/status/instance theo query.
- [ ] Grafana datasource từ container dùng `http://prometheus:9090`.
- [ ] Dashboard không refresh quá nhanh gây contention với load test.

### 24.8. Checklist báo cáo và nghiệm thu học thuật

- [ ] Có file/code mẫu đầy đủ và phiên bản môi trường.
- [ ] Bảng expected/actual đầy đủ ba pha với UTC timestamps.
- [ ] `k6 dropped_iterations` và target health được ghi.
- [ ] Có số liệu real runtime hoặc đánh dấu `SIMULATED/NOT_RUN` rõ ràng.
- [ ] Số requests lý thuyết 13.800 không bị gán thành số thực nếu chưa đo.
- [ ] Expected 503 degraded ≈1.260 và toàn bài ≈9.13% được giải thích bằng thời lượng các pha.
- [ ] Có phân tích vì sao error ratio degraded 15% khác toàn test 9.13%.
- [ ] Có phân tích bucket interpolation và latency-only vs joint success SLO.
- [ ] Có ít nhất một sự cố/giới hạn được phân loại đúng theo runbook.
- [ ] Có kết luận dựa trên dữ liệu, không khẳng định production capacity từ synthetic 16-minute test.
- [ ] Có đề xuất thí nghiệm chỉ thay **một biến** để đánh giá quan hệ nhân quả.
- [ ] Không publish logs/secrets/PII hoặc mở lab ports ra internet.

### 24.9. Tóm tắt nhanh PromQL sử dụng trong lab

| Mục tiêu | PromQL rút gọn | Đơn vị |
|---|---|---|
| Traffic | `sum(rate(demo_http_requests_total[5m]))` | requests/s |
| 5xx/s | `sum(rate(demo_http_requests_total{status=~"5.."}[5m]))` | errors/s |
| Error fraction | `sum(rate(5xx_counter[5m]))/sum(rate(total_counter[5m]))` | 0–1 |
| Mean latency | `sum(rate(_sum[5m]))/sum(rate(_count[5m]))` | seconds |
| p95 | `histogram_quantile(0.95,sum by(le)(rate(_bucket[5m])))` | seconds |
| ≤300ms fraction | `sum(rate(_bucket{le="0.3"}[5m]))/sum(rate(_count[5m]))` | 0–1 |
| >300ms/s | `sum(rate(_count[5m]))-sum(rate(_bucket{le="0.3"}[5m]))` | requests/s |
| Scrape health | `up{job="demo-api"}` | 0/1 |
| Alert state | `ALERTS{alertstate="firing"}` | presence |

Trong bảng, `5xx_counter`, `total_counter`, `_bucket`/`_sum`/`_count` là **ký hiệu rút gọn**, không phải metric names thực. Dùng đầy đủ các biểu thức ở mục 11–16 để chạy trên Prometheus.

### 24.10. Bảy nguyên tắc cần nhớ

**1. RPS là tốc độ tăng Counter, không phải số series.** `rate(demo_http_requests_total[5m])` mới đo requests/s.

**2. 5xx ratio phải có cùng scope và denominator.** Chỉ báo 503/total khi metric và định nghĩa server errors tương thích; tránh hiểu empty/NaN là healthy.

**3. Histogram classic buckets là cumulative.** Trừ để lấy dải, dùng `le` khi tính p95; không cộng mọi buckets hoặc average p95 giữa replicas.

**4. SLO latency và SLO error là hai marginal metrics.** Nếu yêu cầu successful+fast, phải instrument joint event, không tự nhân tỷ lệ khi chưa có giả định độc lập.

**5. k6 schedule không bảo đảm service nhận đúng tải.** Kiểm tra `dropped_iterations`/actual HTTP requests, client timeouts và server Counter.

**6. Time windows là một phần của ý nghĩa phép đo.** `rate[5m]` có thể làm degraded/recovery xuất hiện trễ trên biểu đồ, không phải Prometheus phản hồi sự cố chậm đúng 5 phút ở mọi thời điểm.

**7. Không có runtime data thì không có runtime PASS.** Bài có code, config và expected outcomes để tái lập; kết luận chất lượng cần actual metrics, versions, timestamps và giải thích giới hạn.

### 24.11. Tài liệu Prometheus chính thức

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cumulative buckets, quantiles, histogram aggregation, average và bucket-based SLO; đối chiếu classic/native semantics khi chuyển version.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, Summary, classic và native Histograms.
- [Prometheus — Naming metrics and labels](https://prometheus.io/docs/practices/naming/): units, metric labels, high-cardinality pitfalls và convention.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `histogram_count`, `histogram_sum`, `histogram_fraction`.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic, comparison, set operators, label/vector matching, `and on`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant/range vectors, lookback và staleness.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global.scrape_interval`, `scrape_configs`, `rule_files`, labels, evaluation interval.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group evaluation, output semantics và dependencies.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels, annotations, `ALERTS` pending/firing.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `targets`, `rules` và `alerts`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, `test rules`.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB blocks, WAL, Head/chunks, scrape samples và capacity estimates.
- [Prometheus Python client](https://github.com/prometheus/client_python): API `Counter`, `Histogram`, `generate_latest`, exposition format và phiên bản client.

### 24.12. Tài liệu Grafana k6 chính thức

- [Grafana k6 — Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): open-model executor, `rate`/`timeUnit`, `preAllocatedVUs` và không thêm sleep vô ích.
- [Grafana k6 — Arrival-rate VU allocation](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/arrival-rate-vu-allocation/): chọn đủ VUs, dynamic VUs và bottlenecks.
- [Grafana k6 — Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/): phân biệt target vs achieved load.
- [Grafana k6 — Scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/): nhiều phases, executors, `startTime` và scenario options.
- [Grafana k6 — HTTP metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/): `http_reqs`, `http_req_failed`, `http_req_duration` và tags.
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/): failure conditions của test và custom metric criteria.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource URL, query editor và dashboard panels.
- [Docker Compose — How-to](https://docs.docker.com/compose/): services, networking, named volumes, profiles, commands và port publishing.

### 24.13. Giới hạn và bước tiếp theo

Bài dùng **classic histogram** và một HTTP server Python phục vụ mục tiêu học tập. Kết quả không thay thế thử tải một production service có database, queue, TLS, caching, autoscaling và real user mix. Nếu triển khai qua Kubernetes/OpenTelemetry/remote storage, phải xác minh telemetry end-to-end và nhãn/cửa sổ/query semantics trên đúng backend. Nội dung là bài STEP 4; kiểm thử runtime, chuyên gia rà soát content và cập nhật vào hệ thống bài học là các công đoạn riêng.

**Kết luận:** Một phép thử tải có giá trị không dừng ở “gửi 20 requests/s” hoặc “p95 bao nhiêu”. Nó phải chứng minh **bao nhiêu requests thực sự đến service, bao nhiêu trả lỗi theo định nghĩa, phân phối latency đổi ra sao, metrics được scrape và tổng hợp đúng hay không**, đồng thời giải thích được ảnh hưởng của histogram buckets, PromQL windows, generator drops và cardinality. Khi đó ba tín hiệu **traffic – errors – latency** mới trở thành bằng chứng đáng tin để thiết kế dashboard, alerting và kế hoạch vận hành.
