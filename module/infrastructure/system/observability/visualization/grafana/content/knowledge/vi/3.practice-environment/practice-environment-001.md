# Chuẩn bị Grafana cùng dữ liệu mẫu có thể tái hiện

## 1. Mục tiêu và phạm vi bài thực hành

Trong chương **Môi trường thực hành** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, mục tiêu là dựng một môi trường Grafana có thể chạy lại từ đầu để học cách truy vấn và trực quan hóa **metrics, logs, traces**. Một dashboard chỉ có ý nghĩa khi người học biết dữ liệu đến từ đâu, có thể tạo lại dữ liệu theo thao tác đã biết và xác minh được đường đi của từng tín hiệu.

Bài này xây dựng một lab cục bộ sử dụng **Grafana**, **Prometheus**, **Loki**, **Tempo** và một ứng dụng Python nhỏ tên **checkout-demo**. Ứng dụng trả lời request HTTP, đếm số request dưới dạng Prometheus metrics, gửi dòng log vào Loki và gửi một trace/span tương ứng vào Tempo. Các tín hiệu cùng mang tên dịch vụ và log/trace cùng mang **trace ID**, tạo nền tảng để thực hành Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning trong các bài sau.

Sau khi hoàn thành, người học có thể:

1. Dựng và hủy một stack Grafana bằng Docker Compose với phiên bản image được ghi cố định.
2. Tạo dữ liệu mẫu có quy luật rõ ràng, phân biệt dữ liệu tự sinh và dữ liệu thực tế.
3. Xác minh metrics trong Prometheus, logs trong Loki, traces trong Tempo bằng cả endpoint và Grafana Explore.
4. Khởi tạo ba data source bằng provisioning và kiểm tra liên kết từ một dòng log sang trace.
5. Thu thập bằng chứng, chẩn đoán các lỗi phổ biến và tái tạo lab trong trạng thái sạch.

**Phạm vi an toàn:** đây là lab dùng trên **máy cá nhân/máy ảo tin cậy**, các cổng công bố chỉ bind vào `127.0.0.1`. Không đưa cấu hình demo, mật khẩu mẫu, endpoint không xác thực hoặc cổng tiếp nhận telemetry ra Internet. Không dùng làm cấu hình production.

## 2. Kiến trúc và các điểm kiểm chứng

~~~mermaid
flowchart LR
    Browser[Trình duyệt / người học] -->|localhost:3000| G[Grafana]
    Browser -->|localhost:8000/work| D[checkout-demo]
    P[Prometheus] -->|scrape demo:8000/metrics| D
    D -->|HTTP push:3100| L[Loki]
    D -->|OTLP HTTP:4318| T[Tempo]
    G -->|PromQL| P
    G -->|LogQL| L
    G -->|TraceQL / trace ID| T
~~~

| Thành phần | Phiên bản image minh họa | Giao tiếp trong mạng Compose | Cổng trên máy học viên | Nhiệm vụ |
| --- | --- | --- | --- | --- |
| Grafana | `grafana/grafana:11.4.0` | `grafana:3000` | `127.0.0.1:3000` | Giao diện Explore, dashboard, quản lý nguồn dữ liệu |
| Prometheus | `prom/prometheus:v2.54.1` | `prometheus:9090` | `127.0.0.1:9090` | Scrape metrics của ứng dụng và chính Prometheus |
| Loki | `grafana/loki:3.3.2` | `loki:3100` | `127.0.0.1:3100` | Nhận và truy vấn logs |
| Tempo | `grafana/tempo:2.6.1` | `tempo:3200` và `tempo:4318` | `127.0.0.1:3200`, `127.0.0.1:4318` | Nhận OTLP HTTP traces và phục vụ truy vấn |
| checkout-demo | `python:3.12.8-slim` | `demo:8000` | `127.0.0.1:8000` | Sinh metrics, logs và traces từ cùng một request |

Các tag trên được **cố định để minh họa một phiên bản lab có thể đối chiếu**, không khẳng định đây là các bản phát hành mới nhất hoặc phù hợp với production. Trước khi dùng lâu dài, cần kiểm tra image vẫn có sẵn, yêu cầu tương thích và bản vá bảo mật tại thời điểm triển khai. Để đảm bảo tái tạo **đúng byte image**, một hệ thống nghiêm ngặt nên khóa cả image digest `sha256:...` sau khi kiểm chứng; tag có thể bị nhà phát hành cập nhật.

### Dữ liệu nào được sinh và tái hiện được?

Mỗi lần gọi `GET /work?result=ok`, ứng dụng:

- Tăng bộ đếm `demo_requests_total{result="ok"}` lên một đơn vị.
- Gửi một log ở mức `info` vào Loki, có nhãn `service_name="checkout-demo"`.
- Gửi một OTLP trace chứa một server span vào Tempo.
- Trả về **trace_id** ở dạng hexadecimal cùng mã HTTP phản hồi của hai đích nhận dữ liệu.

Khi gọi `GET /work?result=error`, các bước tương tự diễn ra nhưng tăng bộ đếm `result="error"`, tạo log mức `error`, đánh dấu span lỗi và trả HTTP **500 có chủ đích**. Đây là lỗi mô phỏng để học điều tra, không phải sự cố của Grafana.

Số request và nhãn có thể tái tạo theo cùng kịch bản. **Trace ID, span ID và timestamp sẽ khác nhau ở mỗi lượt chạy** vì chúng được tạo mới; điều này phản ánh hành vi của hệ thống thật và không làm mất tính tái hiện của bài.

## 3. Chuẩn bị máy và cấu trúc thư mục

### 3.1. Điều kiện trước khi bắt đầu

- Có Docker Engine/Docker Desktop đang chạy và hỗ trợ **Docker Compose V2** (`docker compose`).
- Có quyền chạy container và tải image từ registry; dành khoảng **4 GB RAM trở lên cho lab** nếu máy cho phép, cùng dung lượng trống để kéo image.
- Có trình duyệt; có `curl` hoặc `curl.exe` để gọi HTTP. Mỗi cổng **3000, 8000, 9090, 3100, 3200, 4318** chưa bị ứng dụng khác chiếm.
- Dùng mạng tin cậy; không bật cơ chế chuyển tiếp các cổng lab ra mạng công cộng.

Kiểm tra trước:

~~~bash
docker version
docker compose version
~~~

Nếu Docker Desktop trên Windows sử dụng backend Linux containers, giữ chế độ đó khi chạy các image Linux trong bài.

### 3.2. Tạo thư mục lab

Đặt lab trong một thư mục riêng tên **grafana-observability-lab**. Mỗi file bên dưới được tạo bằng trình soạn thảo UTF-8, với đúng tên và đúng phần mở rộng. Không cần cấu hình thêm repository của nền tảng học.

~~~text
grafana-observability-lab/
├── compose.yaml
├── prometheus.yml
├── loki.yml
├── tempo.yml
├── demo.py
└── provisioning/
    └── datasources/
        └── datasources.yml
~~~

Sáu file cấu hình/mã nguồn này là **đầu vào được version hóa của lab**. Không tạo file bổ sung để lưu token hoặc dữ liệu riêng tư. Trong dự án thực tế, nên quản lý phiên bản file cấu hình bằng Git, còn secrets được cấp theo cơ chế quản trị bí mật.

## 4. Docker Compose cho toàn bộ stack

Tạo file **compose.yaml** với nội dung:

~~~yaml
name: grafana-observability-lab

services:
  grafana:
    image: grafana/grafana:11.4.0
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: grafana-lab-change-me
      GF_USERS_ALLOW_SIGN_UP: "false"
    volumes:
      - grafana-data:/var/lib/grafana
      - ./provisioning/datasources/datasources.yml:/etc/grafana/provisioning/datasources/datasources.yml:ro
    depends_on:
      - prometheus
      - loki
      - tempo
    restart: unless-stopped

  prometheus:
    image: prom/prometheus:v2.54.1
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/tmp/prometheus
      - --storage.tsdb.retention.time=1d
    restart: unless-stopped

  loki:
    image: grafana/loki:3.3.2
    ports:
      - "127.0.0.1:3100:3100"
    volumes:
      - ./loki.yml:/etc/loki/loki.yml:ro
    command:
      - -config.file=/etc/loki/loki.yml
    restart: unless-stopped

  tempo:
    image: grafana/tempo:2.6.1
    ports:
      - "127.0.0.1:3200:3200"
      - "127.0.0.1:4318:4318"
    volumes:
      - ./tempo.yml:/etc/tempo/tempo.yml:ro
    command:
      - -config.file=/etc/tempo/tempo.yml
    restart: unless-stopped

  demo:
    image: python:3.12.8-slim
    ports:
      - "127.0.0.1:8000:8000"
    volumes:
      - ./demo.py:/app/demo.py:ro
    environment:
      LOKI_PUSH_URL: http://loki:3100/loki/api/v1/push
      TEMPO_OTLP_URL: http://tempo:4318/v1/traces
    command: ["python", "-u", "/app/demo.py"]
    depends_on:
      - loki
      - tempo
    restart: unless-stopped

volumes:
  grafana-data:
~~~

Các hostname `prometheus`, `loki`, `tempo`, `demo` chỉ được phân giải **giữa các container trên mạng Compose**. Trình duyệt trên máy học viên truy cập qua `localhost`; trong Grafana data source phải dùng `http://prometheus:9090`, **không phải** `http://localhost:9090`, vì yêu cầu truy vấn được thực hiện từ Grafana Server trong container.

`depends_on` điều phối thứ tự khởi chạy, **không bảo đảm dịch vụ đích đã sẵn sàng xử lý request**. Ta sẽ kiểm tra health/ready ở phần sau trước khi phát dữ liệu.

## 5. Cấu hình ba backend quan sát

### 5.1. Prometheus: thu thập metrics

Tạo **prometheus.yml**:

~~~yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: checkout-demo
    metrics_path: /metrics
    static_configs:
      - targets: ["demo:8000"]
~~~

Prometheus lấy mẫu `/metrics` sau mỗi 5 giây. Vì vậy, sau một lượt gọi tạo request cần chờ ít nhất một chu kỳ scrape để thấy thay đổi; để tính `rate()` hoặc `increase()` đáng tin cậy cần **nhiều mẫu theo thời gian**, không chỉ một mẫu duy nhất.

Một môi trường mới sẽ có các chuỗi `up{job="prometheus"}` và `up{job="checkout-demo"}` nếu cả hai target đáp ứng được việc scrape. `up = 1` có nghĩa **scrape thành công**, không chứng minh logs hoặc traces đã được xuất thành công.

### 5.2. Loki: lưu logs trong lab

Tạo **loki.yml**:

~~~yaml
auth_enabled: false

server:
  http_listen_port: 3100

common:
  path_prefix: /tmp/loki
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory
  storage:
    filesystem:
      chunks_directory: /tmp/loki/chunks
      rules_directory: /tmp/loki/rules

schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h

limits_config:
  allow_structured_metadata: true

analytics:
  reporting_enabled: false
~~~

Đây là Loki **một tiến trình, một replica, lưu dữ liệu cục bộ tạm thời**, thích hợp cho thực hành. Vì `auth_enabled: false`, không được triển khai cấu hình này ở mạng không tin cậy. Loki nhận JSON qua `/loki/api/v1/push`, trong đó **stream labels** nằm ở trường `stream`, còn mỗi dòng log cùng timestamp nằm trong `values`. Ứng dụng demo sẽ gửi đúng cấu trúc này.

### 5.3. Tempo: nhận traces qua OTLP HTTP

Tạo **tempo.yml**:

~~~yaml
server:
  http_listen_port: 3200

distributor:
  receivers:
    otlp:
      protocols:
        http:
          endpoint: 0.0.0.0:4318

storage:
  trace:
    backend: local
    local:
      path: /tmp/tempo/blocks
    wal:
      path: /tmp/tempo/wal

compactor:
  compaction:
    block_retention: 24h
~~~

Tempo nhận dữ liệu trace tại `http://tempo:4318/v1/traces`. Cổng `3200` dùng cho API truy vấn/health của Tempo; cổng `4318` nhận OTLP HTTP. Không nhầm hai cổng.

Lưu ý OTLP JSON: `traceId` và `spanId` trong payload mã hóa bằng **Base64 của bytes**, còn trace ID được trình bày trong log và giao diện Grafana là chuỗi **hex**. Ứng dụng sẽ chuyển đổi đúng định dạng khi gửi; đưa nguyên chuỗi hex vào trường OTLP bytes có thể gây lỗi parse hoặc khiến trace không hợp lệ.

## 6. Tự động cấu hình ba data source cho Grafana

Tạo **provisioning/datasources/datasources.yml**:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: true

  - name: Loki
    uid: loki
    type: loki
    access: proxy
    url: http://loki:3100
    editable: true
    jsonData:
      derivedFields:
        - name: TraceID
          matcherRegex: '"trace_id":"([0-9a-f]{32})"'
          datasourceUid: tempo
          url: '$${__value.raw}'

  - name: Tempo
    uid: tempo
    type: tempo
    access: proxy
    url: http://tempo:3200
    editable: true
    jsonData:
      tracesToLogsV2:
        datasourceUid: loki
        filterByTraceID: false
        filterBySpanID: false
        spanStartTimeShift: "-1m"
        spanEndTimeShift: "1m"
        tags:
          - key: service.name
            value: service_name
~~~

Ý nghĩa các cấu hình chính:

- **UID ổn định** (`prometheus`, `loki`, `tempo`) giúp dashboard và liên kết tham chiếu cùng data source sau khi tái tạo môi trường.
- **access: proxy** để Grafana Server truy vấn data source qua mạng Compose.
- **derivedFields** lấy chuỗi `trace_id` 32 ký tự hex từ log JSON, rồi mở trace có ID đó trong Tempo.
- **tracesToLogsV2** hướng truy vấn từ Tempo sang Loki theo nhãn dịch vụ, với khoảng thời gian mở rộng trước/sau span. Bài thực hành vẫn phải **xác minh** thao tác trên phiên bản đang chạy.

Đối với trường `url` của derived field, ký hiệu hai dấu `$` ở đầu (`$${__value.raw}`) có chủ ý: khi provisioning, Grafana xử lý nội suy biến môi trường; dấu `$` thừa được dùng để thoát ký tự để biểu thức liên kết Grafana còn nguyên. Nếu người học thiết lập bằng giao diện thay vì YAML, cú pháp hiển thị của trường liên kết có thể khác; hãy đối chiếu cách cấu hình theo phiên bản đang học.

**Provisioning không đồng nghĩa data source hoạt động.** Sau khi khởi động, vẫn phải xác nhận data source xuất hiện đúng UID và truy vấn được.

## 7. Ứng dụng checkout-demo: sinh ba tín hiệu có liên kết

Tạo **demo.py**. Mã chỉ dùng thư viện chuẩn của Python, không cần cài thêm package. Một request tạo một trace ID chung cho log và span; bộ đếm metrics được cập nhật ngay cả khi quá trình gửi log/trace gặp lỗi. Nhờ vậy, người học có thể phân biệt **ứng dụng chạy** với **pipeline quan sát chạy**.

~~~python
import base64
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

SERVICE_NAME = "checkout-demo"
LOKI_PUSH_URL = os.environ.get(
    "LOKI_PUSH_URL", "http://loki:3100/loki/api/v1/push"
)
TEMPO_OTLP_URL = os.environ.get(
    "TEMPO_OTLP_URL", "http://tempo:4318/v1/traces"
)
COUNTERS = {"ok": 0, "error": 0}
COUNTER_LOCK = threading.Lock()


def post_json(url, payload):
    data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=4) as response:
            return response.status
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
        return "export_failed: " + str(exc)


def as_base64_id(hex_id):
    # OTLP/JSON uses Base64 for protobuf bytes (traceId, spanId).
    return base64.b64encode(bytes.fromhex(hex_id)).decode("ascii")


def emit_log(trace_id, result, end_ns, duration_ms):
    line = {
        "service": SERVICE_NAME,
        "level": "error" if result == "error" else "info",
        "message": (
            "simulated checkout failure"
            if result == "error"
            else "checkout completed"
        ),
        "result": result,
        "duration_ms": duration_ms,
        "trace_id": trace_id,
    }
    payload = {
        "streams": [
            {
                "stream": {
                    "service_name": SERVICE_NAME,
                    "environment": "lab",
                },
                "values": [
                    [str(end_ns), json.dumps(line, separators=(",", ":"))]
                ],
            }
        ]
    }
    return post_json(LOKI_PUSH_URL, payload)


def emit_trace(trace_id, span_id, result, start_ns, end_ns):
    status_code = 2 if result == "error" else 1
    response_code = "500" if result == "error" else "200"
    payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "service.name",
                            "value": {"stringValue": SERVICE_NAME},
                        }
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "checkout-demo-lab"},
                        "spans": [
                            {
                                "traceId": as_base64_id(trace_id),
                                "spanId": as_base64_id(span_id),
                                "name": "GET /work",
                                "kind": 2,
                                "startTimeUnixNano": str(start_ns),
                                "endTimeUnixNano": str(end_ns),
                                "attributes": [
                                    {
                                        "key": "http.request.method",
                                        "value": {"stringValue": "GET"},
                                    },
                                    {
                                        "key": "http.route",
                                        "value": {"stringValue": "/work"},
                                    },
                                    {
                                        "key": "http.response.status_code",
                                        "value": {"intValue": response_code},
                                    },
                                    {
                                        "key": "demo.result",
                                        "value": {"stringValue": result},
                                    },
                                ],
                                "status": {"code": status_code},
                            }
                        ],
                    }
                ],
            }
        ]
    }
    return post_json(TEMPO_OTLP_URL, payload)


class Handler(BaseHTTPRequestHandler):
    def send_body(self, status, body, content_type="application/json"):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        request = urlparse(self.path)

        if request.path == "/healthz":
            return self.send_body(200, '{"status":"ok"}')

        if request.path == "/metrics":
            with COUNTER_LOCK:
                counts = COUNTERS.copy()
            lines = [
                "# HELP demo_requests_total Completed synthetic HTTP requests",
                "# TYPE demo_requests_total counter",
            ]
            for result in ("ok", "error"):
                lines.append(
                    'demo_requests_total{service="checkout-demo",'
                    'result="' + result + '"} ' + str(counts[result])
                )
            return self.send_body(
                200,
                "\n".join(lines) + "\n",
                "text/plain; version=0.0.4; charset=utf-8",
            )

        if request.path != "/work":
            return self.send_body(404, '{"error":"path not found"}')

        result = parse_qs(request.query).get("result", ["ok"])[0]
        if result not in ("ok", "error"):
            return self.send_body(
                400, '{"error":"result must be ok or error"}'
            )

        start_ns = time.time_ns()
        time.sleep(0.08 if result == "error" else 0.03)
        end_ns = time.time_ns()
        duration_ms = round((end_ns - start_ns) / 1_000_000, 2)
        trace_id = secrets.token_hex(16)
        span_id = secrets.token_hex(8)

        with COUNTER_LOCK:
            COUNTERS[result] += 1

        loki_status = emit_log(trace_id, result, end_ns, duration_ms)
        tempo_status = emit_trace(
            trace_id, span_id, result, start_ns, end_ns
        )

        response = {
            "result": result,
            "service": SERVICE_NAME,
            "trace_id": trace_id,
            "duration_ms": duration_ms,
            "exports": {"loki": loki_status, "tempo": tempo_status},
        }
        return self.send_body(
            500 if result == "error" else 200,
            json.dumps(response, separators=(",", ":")),
        )


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("checkout-demo listening on 0.0.0.0:8000", flush=True)
    server.serve_forever()
~~~

**Giải thích thiết kế:** dữ liệu được đẩy trực tiếp qua Loki Push API và OTLP HTTP đến Tempo để giảm phụ thuộc cho bài làm quen. Trong môi trường thực tế, ứng dụng thường sử dụng OpenTelemetry SDK/Collector hoặc agent có cấu hình batching, retry, auth và quản lý tài nguyên. Ứng dụng mẫu này **không có retry**; sau khi các backend sẵn sàng mới nên tạo dữ liệu kiểm chứng.

Hàm `post_json` trả mã trạng thái HTTP từ endpoint. Loki thường trả **204** cho push hợp lệ, còn Tempo OTLP HTTP thường trả **2xx** khi chấp nhận request. Nếu trường `exports` chứa `export_failed`, hãy điều tra trước khi đi tìm trace/log trong Grafana. Giá trị `HTTP 500` của request `result=error` là kỳ vọng; trường `exports` vẫn cần thành công.

## 8. Khởi chạy, kiểm tra sẵn sàng và dữ liệu nền

### 8.1. Kiểm tra cấu hình Compose

Mở terminal tại thư mục **grafana-observability-lab**:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

Lệnh `docker compose config` phải phân tích được YAML và hiển thị cấu hình hợp lệ. `docker compose ps` cho biết container đang chạy và cổng được publish. Nếu có container thoát, xem log của đúng service:

~~~bash
docker compose logs --tail=80 grafana
docker compose logs --tail=80 prometheus
docker compose logs --tail=80 loki
docker compose logs --tail=80 tempo
docker compose logs --tail=80 demo
~~~

Các container đang ở trạng thái `Up` mới chỉ là **đã khởi động**, không chứng minh ingest/query thành công.

### 8.2. Kiểm tra readiness và truy cập

Trên Linux/macOS/Git Bash:

~~~bash
curl -sS http://localhost:3000/api/health
curl -sS http://localhost:9090/-/ready
curl -sS http://localhost:3100/ready
curl -sS http://localhost:3200/ready
curl -sS http://localhost:8000/healthz
~~~

Trên Windows PowerShell, dùng **curl.exe** để tránh alias `curl` của một số bản PowerShell:

~~~powershell
curl.exe -sS http://localhost:3000/api/health
curl.exe -sS http://localhost:9090/-/ready
curl.exe -sS http://localhost:3100/ready
curl.exe -sS http://localhost:3200/ready
curl.exe -sS http://localhost:8000/healthz
~~~

Kết quả mong đợi là mã HTTP **2xx** và nội dung health/ready phù hợp. Nếu Tempo hoặc Loki chưa sẵn sàng, kiểm tra log, xử lý lỗi và thực hiện lại phép thử. Đừng phát traffic ngay khi vừa thấy container xuất hiện.

Mở `http://localhost:3000` và đăng nhập bằng tài khoản lab:

| Trường | Giá trị |
| --- | --- |
| Username | `admin` |
| Password | `grafana-lab-change-me` |

Vào phần **Connections / Data sources** (tên menu có thể khác giữa các phiên bản). Xác nhận ba data source **Prometheus**, **Loki**, **Tempo** xuất hiện và có UID tương ứng với YAML. Với mỗi data source, kiểm tra kết nối/`Save & test` nếu phiên bản giao diện cung cấp thao tác này.

### 8.3. Xác nhận Prometheus scrape được ứng dụng

Truy cập `http://localhost:9090/targets` để xem target **checkout-demo** ở trạng thái **UP**. Trong Grafana, mở **Explore → Prometheus**, chạy:

~~~promql
up{job="checkout-demo"}
~~~

Kết quả mong đợi: giá trị **1**. Có thể thử thêm:

~~~promql
demo_requests_total{service="checkout-demo"}
~~~

Khi chưa gọi `/work`, hai series `result="ok"` và `result="error"` có giá trị **0**. Đây là mốc nền để kiểm tra các request tạo sau đó.

## 9. Tạo một bộ dữ liệu mẫu có thể lặp lại

### 9.1. Thử một request để kiểm tra liên kết

Trong terminal:

~~~bash
curl -sS "http://localhost:8000/work?result=ok"
curl -sS "http://localhost:8000/work?result=error"
~~~

Hai phản hồi có cấu trúc gần như sau (ID, thời gian và mã export là **ví dụ minh họa**, không phải kết quả cố định):

~~~json
{
  "result": "error",
  "service": "checkout-demo",
  "trace_id": "e9c1bb125bf645a38d2b96f1c9408e22",
  "duration_ms": 80.13,
  "exports": {
    "loki": 204,
    "tempo": 200
  }
}
~~~

Request thứ hai trả **HTTP 500 theo thiết kế**; đừng tự động coi đây là lỗi pipeline. Kiểm tra hai trường trong `exports` có mã **2xx**. Dùng `curl.exe` trên PowerShell để xem phản hồi tương tự.

Nếu cả hai bên nhận thành công, hãy ghi lại **trace_id** từ phản hồi lỗi để tìm đúng trace trong các bước tiếp theo.

### 9.2. Sinh lưu lượng có quy luật

Sau khi đã kiểm tra readiness và có thể gửi thành công một request, tạo thêm **30 request thành công và 6 request lỗi**.

Trên Linux/macOS/Git Bash:

~~~bash
for i in $(seq 1 30); do
  curl -sS "http://localhost:8000/work?result=ok" >/dev/null
  if [ $((i % 5)) -eq 0 ]; then
    curl -sS "http://localhost:8000/work?result=error" >/dev/null
  fi
  sleep 1
done
~~~

Trên Windows PowerShell:

~~~powershell
1..30 | ForEach-Object {
  curl.exe -sS "http://localhost:8000/work?result=ok" | Out-Null
  if ($_ % 5 -eq 0) {
    curl.exe -sS "http://localhost:8000/work?result=error" | Out-Null
  }
  Start-Sleep -Seconds 1
}
~~~

Trong một lab **vừa reset, chưa gọi request thử**, kết quả của kịch bản này là **ok = 30** và **error = 6**. Nếu đã làm Bước 9.1, bộ đếm cuối sẽ là **ok = 31** và **error = 7**. Không được ghi số 30/6 như một kỳ vọng cố định khi đã có traffic trước đó.

Sau kịch bản, kiểm tra:

~~~bash
curl -sS http://localhost:8000/metrics
~~~

Kết quả minh họa nếu đã gọi hai request ở Bước 9.1:

~~~text
# HELP demo_requests_total Completed synthetic HTTP requests
# TYPE demo_requests_total counter
demo_requests_total{service="checkout-demo",result="ok"} 31
demo_requests_total{service="checkout-demo",result="error"} 7
~~~

Prometheus có thể chưa thấy lần tăng cuối ngay lập tức vì **scrape_interval = 5s**. Chờ một hoặc hai chu kỳ scrape, rồi refresh Explore.

### 9.3. Kiểm tra metrics trong Grafana Explore

Chọn **Prometheus** trong Explore, khoảng thời gian **Last 15 minutes**, nhập:

~~~promql
sum by (result) (
  demo_requests_total{service="checkout-demo"}
)
~~~

Bạn sẽ thấy hai series thể hiện số lượng request tích lũy. Để nhìn số request tăng trong cửa sổ thời gian, thử:

~~~promql
sum by (result) (
  increase(demo_requests_total{service="checkout-demo"}[5m])
)
~~~

Hàm `increase` ước lượng mức tăng từ các mẫu Prometheus và có thể trả **giá trị không nguyên** do nội suy/extrapolation; không so sánh nó bằng phép bằng tuyệt đối với số request đã phát. Với tính toán tỉ lệ, có thể dùng `rate(...[1m])` sau khi có đủ điểm scrape.

### 9.4. Kiểm tra logs bằng LogQL

Chọn **Loki** trong Explore, khoảng thời gian **Last 15 minutes**, chạy:

~~~logql
{service_name="checkout-demo"}
~~~

Kỳ vọng thấy các dòng JSON chứa `result`, `level`, `message` và `trace_id`. Để lọc lỗi:

~~~logql
{service_name="checkout-demo"} | json | level="error"
~~~

Vì app đưa `level` vào **nội dung JSON của dòng log**, toán tử `| json` trích trường này trước khi lọc. Không nhầm `level` trong nội dung với **stream label**; stream label ở đây là `service_name` và `environment`.

Một dòng log lỗi ví dụ:

~~~json
{
  "service": "checkout-demo",
  "level": "error",
  "message": "simulated checkout failure",
  "result": "error",
  "duration_ms": 80.13,
  "trace_id": "e9c1bb125bf645a38d2b96f1c9408e22"
}
~~~

### 9.5. Kiểm tra traces trong Tempo

Chọn **Tempo** trong Explore. Nếu trình soạn thảo đang ở chế độ TraceQL, có thể thử truy vấn:

~~~traceql
{ resource.service.name = "checkout-demo" }
~~~

Hoặc dùng cơ chế truy vấn theo **trace ID** trong giao diện Tempo để mở ID vừa nhận ở Bước 9.1. Với một trace hợp lệ, người học sẽ thấy span **GET /work**, service **checkout-demo**, khoảng thời gian xử lý và `demo.result` cùng trạng thái span.

Việc trace vừa gửi chưa xuất hiện ngay trong kết quả tìm kiếm có thể do độ trễ ingest/tìm kiếm, time range hoặc chính sách lưu trữ. Trước khi kết luận Tempo không hoạt động, kiểm tra mã export trả từ ứng dụng, health và logs của Tempo, sau đó truy vấn trực tiếp theo trace ID đã biết.

### 9.6. Kiểm tra liên kết logs → traces

Trong kết quả Loki, mở một dòng log chứa `trace_id`, tìm derived field **TraceID** hoặc hành động liên kết tới Tempo (vị trí hiển thị phụ thuộc phiên bản Grafana). Bấm liên kết này.

Điều kiện thành công:

1. Log JSON chứa chuỗi trace ID đúng 32 ký tự hex.
2. Derived field trích được cùng ID.
3. Liên kết mở data source **Tempo** đúng UID.
4. Tempo hiển thị trace chứa span **GET /work** có dữ liệu tương ứng.

Có thể dùng thao tác từ Tempo sang logs nếu `tracesToLogsV2` hoạt động trong phiên bản lab, sau đó kiểm tra service label và thời gian tương ứng. Nếu link xuất hiện nhưng trang đích rỗng, xem lại **khoảng thời gian, trace ID, mapping service.name → service_name, data source UID và dữ liệu ingest**. Không đánh dấu kiểm thử hoàn tất chỉ vì đã nhìn thấy nút liên kết.

## 10. Bài tập tạo dashboard tối thiểu

Mục đích phần này là xác nhận dữ liệu đã đủ tốt để học các tính năng trong module, không phải thiết kế dashboard production.

1. Tạo dashboard tên **Checkout Demo / Signals** và một panel **Requests by result** dùng Prometheus.
2. Chọn query `sum by (result) (increase(demo_requests_total{service="checkout-demo"}[5m]))`. Với panel time series, chuyển sang một truy vấn theo thời gian thích hợp và refresh khi phát thêm traffic.
3. Thêm một panel **Errors observed** từ Loki, dùng truy vấn `{service_name="checkout-demo"} | json | level="error"` và chọn cách hiển thị logs thích hợp.
4. Tạo variable tĩnh tên **result** với hai giá trị **ok,error** hoặc query variable phù hợp từ Prometheus, rồi dùng trong bộ lọc metric nếu muốn luyện variable.
5. Thử một transformation có ý nghĩa đối với kiểu dữ liệu panel, ví dụ **Organize fields** trên bảng kết quả; ghi nhận việc transformation áp dụng lên dữ liệu đã trả về, không thay đổi dữ liệu được Prometheus/Loki lưu.
6. Lưu dashboard; thoát ra rồi mở lại để xác nhận quyền và cấu hình Grafana đã lưu đúng.

Nếu muốn luyện phân quyền, tạo một tài khoản thử **Viewer** riêng cho lab, kiểm tra tài khoản đó xem dashboard được nhưng không có quyền chỉnh sửa nếu chưa được cấp quyền bổ sung. Tránh giả định giao diện/quyền trên các ấn bản Grafana đều giống nhau.

## 11. Xử lý lỗi bằng quan sát có bằng chứng

| Triệu chứng | Kiểm tra đầu tiên | Cách xử lý dự kiến |
| --- | --- | --- |
| `localhost:3000` không mở | `docker compose ps` và `docker compose logs grafana` | Kiểm tra cổng 3000, mount file provisioning, quyền volume và lỗi khởi động. |
| Grafana có datasource nhưng `Save & test` lỗi | Hostname, URL từ **bên trong Grafana container**, trạng thái backend | Dùng hostname service `prometheus`/`loki`/`tempo`; không dùng `localhost` làm URL nội bộ. |
| `up{job="checkout-demo"} = 0` | Target tại `/targets`, `/healthz`, `/metrics` và log demo | Xác minh app còn chạy, target `demo:8000` truy cập được, đúng đường dẫn metrics. |
| Counters bằng 0 dù có mở Grafana | Có thực sự gọi `/work` hay chưa? | Grafana không tự tạo traffic cho ứng dụng; phát request theo kịch bản. |
| Có metrics nhưng không thấy logs | Trường `exports.loki`, Loki `/ready`, query và time range | Nếu push thất bại, sửa Loki hoặc kết nối rồi gọi request mới. |
| Có logs nhưng không thấy trace | Trường `exports.tempo`, trace ID, Tempo `/ready` | Truy vấn ID từ phản hồi; kiểm tra receiver OTLP, ingest và time range. |
| Link log → trace không xuất hiện | Cấu hình derived field và JSON log | Xác minh biểu thức regex, tên field `trace_id` và UID `tempo`. |
| Link xuất hiện nhưng mở sai trace | ID trích xuất, URL template, time range | So sánh ID trong log với ID đã trả về và bản ghi trong Tempo. |
| `docker compose up` báo lỗi port | Cổng bị chiếm trên host | Dừng ứng dụng xung đột hoặc thay đổi **chỉ cổng phía host**, cập nhật URL hướng dẫn tương ứng. |
| Sau reset dữ liệu cũ biến mất | Cấu hình lưu tạm trên `/tmp`, volume Grafana | Đây là chủ đích của lab; tạo lại traffic rồi quan sát lại dữ liệu. |

Khi điều tra, phân tầng kiểm tra theo thứ tự: **container → readiness → app request → export HTTP status → backend query → Grafana data source → Explore/panel → liên kết**. Ví dụ, nếu Loki trả lỗi `500` hoặc app ghi `export_failed`, sửa tầng ingest trước khi điều chỉnh query LogQL.

## 12. Tái hiện lab, dọn dẹp và lưu bằng chứng

### 12.1. Làm lại bài trên môi trường sạch

Muốn **dừng** lab nhưng giữ dữ liệu Grafana của volume:

~~~bash
docker compose stop
~~~

Muốn chạy lại các container đã dừng:

~~~bash
docker compose start
~~~

Muốn xóa toàn bộ container và **các volume do Compose quản lý** để làm lại từ đầu:

~~~bash
docker compose down --volumes
docker compose up -d
~~~

**Cảnh báo thao tác:** `docker compose down --volumes` xóa dữ liệu trong volume Grafana của lab, gồm dashboard, user và thay đổi cục bộ. Chỉ chạy khi thật sự muốn reset. Prometheus, Loki và Tempo trong cấu hình này ghi dữ liệu vào đường dẫn tạm trong container; dữ liệu của chúng cũng mất khi container bị xóa/tạo lại. Các file `compose.yaml`, `*.yml` và `demo.py` lưu trên máy học viên không bị lệnh này xóa.

Vì app tạo ID và timestamp ngẫu nhiên/theo thời gian thực, đừng so sánh lại **byte cho byte** payload telemetry. Thay vào đó, kiểm chứng invariants:

- Một request **ok** làm `demo_requests_total{result="ok"}` tăng 1.
- Một request **error** làm `demo_requests_total{result="error"}` tăng 1, trả HTTP 500 và tạo log lỗi.
- Cùng một request trả **một trace ID** được ghi vào Loki và sử dụng để truy vấn một trace tương ứng ở Tempo.
- Grafana được provision cùng ba UID datasource; query và link vẫn hoạt động sau khi reset và sinh dữ liệu mới.

### 12.2. Hồ sơ tái hiện nên ghi gì?

~~~text
Tên lab: grafana-observability-lab
Thời điểm chạy: [ISO timestamp]
Docker Engine / Docker Compose: [...]
Hệ điều hành / môi trường container: [...]
Image tags đã sử dụng: [...]
Image digests nếu cần tái tạo nghiêm ngặt: [...]
Kết quả docker compose config: PASS/FAIL
Trạng thái service: grafana / prometheus / loki / tempo / demo
Readiness Grafana / Prometheus / Loki / Tempo / demo: [...]
UID data sources: prometheus / loki / tempo
Kịch bản traffic: 30 ok + 6 error (+ request kiểm tra, nếu có)
Counters ứng dụng sau khi phát traffic: [...]
Mẫu PromQL / LogQL / TraceQL và thời gian truy vấn: [...]
Một trace ID đã xác minh được ở logs và traces: [...]
Kết quả link logs → traces: PASS/FAIL
Lỗi/giới hạn quan sát: [...]
~~~

**Không lưu** mật khẩu riêng, token, cookie phiên đăng nhập hoặc dữ liệu sản xuất vào hồ sơ. Có thể dùng ID sinh trong lab để làm bằng chứng nhưng tránh tái sử dụng các ID thực của hệ thống ngoài.

### 12.3. Tiêu chí hoàn thành

| Tiêu chí | Mức đạt |
| --- | --- |
| `docker compose config` hợp lệ và năm container hoạt động | PASS |
| Grafana truy cập được qua `localhost:3000`, ba data source xuất hiện | PASS |
| Prometheus scrape target `checkout-demo` với `up = 1` | PASS |
| Sau phát traffic, metrics tăng đúng theo kịch bản | PASS |
| Loki tìm được log **checkout-demo** có `trace_id` | PASS |
| Tempo mở được trace theo ID mà ứng dụng trả về | PASS |
| Liên kết từ một dòng log mở đúng trace trong Tempo | PASS |
| Dừng và tái tạo lab từ các file cấu hình đã lưu | PASS |

Bài thực hành kết thúc khi có **bằng chứng cho cả ba đường dữ liệu** và có thể làm lại quy trình bằng cùng bộ file cấu hình. Khi đó, người học đã có nền tảng để thực hành dashboard Grafana, Explore, panels, variables, transformations, liên kết metrics/logs/traces, quyền truy cập và provisioning trên một môi trường kiểm soát được.

## 13. Tham chiếu tài liệu chính thức

Các trang sau dùng để kiểm tra cấu hình và những khác biệt khi cập nhật phiên bản:

- Grafana Docker và provisioning: https://grafana.com/docs/grafana/latest/setup-grafana/installation/docker/
- Grafana data source provisioning: https://grafana.com/docs/grafana/latest/administration/provisioning/
- Prometheus configuration: https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- Loki configuration: https://grafana.com/docs/loki/latest/configure/
- Tempo configuration: https://grafana.com/docs/tempo/latest/configuration/
- OpenTelemetry OTLP/HTTP: https://opentelemetry.io/docs/specs/otlp/

Các liên kết ở nhánh **latest** có thể mô tả cú pháp hoặc tính năng mới hơn image cố định trong bài. Khi thay image, kiểm tra release notes và đối chiếu yêu cầu tương thích trước khi áp dụng vào lab.

