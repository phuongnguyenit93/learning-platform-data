# Dựng hai replica và đối chiếu dữ liệu hoặc cảnh báo khi mất một máy

**Tình huống dự án:** dịch vụ `checkout` đã phát metrics cho Prometheus. Khi chỉ có một Prometheus Server, một lần bảo trì máy, crash hoặc mất ổ đĩa có thể khiến hệ thống **ngừng scrape**, **ngừng đánh giá alerting rules** và làm dashboard không truy vấn được. Mục tiêu của dự án là triển khai **hai Prometheus replicas độc lập**, cùng scrape dịch vụ, gửi alerts tới Alertmanager và thực nghiệm khi **một replica mất kết nối/được dừng**. Sau đó phân biệt dữ liệu vẫn được thu bởi replica còn sống với dữ liệu bị thiếu trong TSDB của replica đã chết, và kiểm chứng việc cảnh báo vẫn đến nơi nhận.

Đây là bài thuộc chương **Thực hành tổng hợp** của module `OBSERVABILITY_METRICS_PROMETHEUS`: học vận hành Prometheus từ time-series, scrape/discovery/relabeling, PromQL, thiết kế nhãn, recording/alerting rules, TSDB, tích hợp Grafana tới hiệu năng và cardinality. Dự án kết hợp tất cả các chủ đề đó quanh một bài toán **high availability (HA) và kiểm chứng failover**. Không có ràng buộc học thuật bổ sung từ `SPECIAL_NOTE`.

> **Phân biệt quan trọng:** hai container trên **cùng một máy** giúp thực hành **một tiến trình/replica bị dừng**, nhưng **không chịu được mất cả máy Docker host**. Để thử mất **một máy vật lý/VM thực sự**, đặt hai Prometheus trên **hai failure domains**, mỗi máy có storage riêng; exporter, Alertmanager và hệ thống kiểm tra phải nằm ngoài máy bị gây lỗi. Bài có cả phương án mở rộng này, không gọi lab một-host là HA cấp máy.

## 1. Mục tiêu và sản phẩm bàn giao

Sau bài học, người thực hành phải:

1. Giải thích vì sao Prometheus HA sử dụng **hai instances cùng scrape** nhưng **không chia sẻ TSDB**.
2. Dựng hai Prometheus Server với cùng scrape/rule config, khác nhãn `replica`.
3. Có một HTTP exporter lab phát Counter, Gauge/heartbeat và metric `process_start_time_seconds`.
4. Dựng Alertmanager và webhook lab để **quan sát notification thật**, không dừng ở `ALERTS` query.
5. Hiểu cách `external_labels` và `alert_relabel_configs` giữ HA identity khi remote-write nhưng loại nhãn replica khỏi alert identity.
6. Kiểm tính đúng của target discovery/`up`, sample freshness, Counter `rate` và ratio trên cả hai instances.
7. Gây lỗi **có kiểm soát** bằng dừng replica A, xác minh replica B vẫn thu mẫu.
8. Chứng minh replica B phát hiện A không thể scrape qua `up{job="prometheus"}==0`.
9. Phân biệt Prometheus `firing` với Alertmanager nhận alert và webhook nhận notification.
10. Khôi phục replica A, đối chiếu khoảng mất mẫu **riêng A**; không tuyên bố A đã được “backfill” bởi B.
11. Thử ngược B, lập luận về trường hợp **cả hai** replicas chết và yêu cầu monitoring bên ngoài.
12. Thiết kế kiến trúc thực trên **hai máy độc lập**, có một Alertmanager/query path không nằm chung failure domain.
13. Dùng `promtool test rules` để kiểm timeline pending/firing/resolved của một replica-down alert.
14. Đánh giá sự cần thiết của **HA dedup ở remote backend** và query failover cho Grafana.
15. Viết biên bản kết quả, checklist production và runbook rollback.

**Đầu ra học viên tạo trong lab:** `compose.yaml`, hai file cấu hình Prometheus, `rules.yml`, `alertmanager.yml`, `app.py`, `webhook.py` và `peer-down.test.yml`. Các tên file xuất hiện **trong ví dụ Markdown**, không được worker tạo ngoài bài học.

## 2. Kiến trúc mục tiêu và các failure domains

```mermaid
flowchart TB
    APP["Demo app exporter :8080"]
    PA["Prometheus A :9090\nTSDB A riêng\nreplica=a"]
    PB["Prometheus B :9090\nTSDB B riêng\nreplica=b"]
    AM["Alertmanager :9093"]
    WH["Webhook nhận thông báo"]
    API["Grafana / API clients"]
    APP -->|"scrape"| PA
    APP -->|"scrape"| PB
    PA -->|"scrape peer + self"| PA
    PA -->|"scrape peer"| PB
    PB -->|"scrape peer"| PA
    PB -->|"scrape peer + self"| PB
    PA -->|"alerts đã relabel"| AM
    PB -->|"alerts đã relabel"| AM
    AM --> WH
    API -.->|"chọn datasource A hoặc B"| PA
    API -.->|"chọn datasource A hoặc B"| PB
```

Các mũi tên `scrape` biểu diễn **Prometheus kéo metrics**, không phải exporter tự đẩy dữ liệu vào Prometheus. Cả A và B cùng chọn một target app. Mỗi replica có **WAL, Head, TSDB blocks, retention và rule state riêng**.

### 2.1. Bảng “cái gì còn sống” khi A bị dừng

| Thành phần | Trước khi A dừng | Khi A dừng, B khỏe | Sau A khởi động lại |
|---|---|---|---|
| Demo app/exporter | Có metrics | Vẫn phục vụ B | Vẫn phục vụ cả hai |
| Prometheus A | Scrape + rule eval | **Không hoạt động** | Scrape + rule eval trở lại |
| TSDB của A | Ghi local samples | **Không có samples mới** | Có khoảng trống cần ghi nhận |
| Prometheus B | Scrape + rule eval | **Tiếp tục hoạt động** | Tiếp tục hoạt động |
| TSDB của B | Ghi local samples | **Tiếp tục có samples** | Không bị reset bởi A |
| Alertmanager | Nhận alerts A/B | Nhận alerts từ B | Nhận lại từ cả A/B |
| Webhook | Nhận notification | Có thể nhận cảnh báo A down | Nhận resolved theo policy |
| Grafana trỏ **chỉ A** | Query được | **Mất datasource** | Query A được trở lại |
| Grafana trỏ **B** | Query được | Vẫn query được | Vẫn query được |

**Hai Prometheus không tự đồng bộ local samples.** Nếu cần dashboard truy vấn qua các replicas hoặc lịch sử liên tục trên một endpoint, bổ sung **query layer có failover/dedup**, hoặc remote-storage backend phù hợp; đó là một thành phần kiến trúc **riêng**, không có sẵn chỉ nhờ hai process.

### 2.2. Ba khái niệm dễ nhầm

- **HA replication:** hai Prometheus scrape cùng targets để giữ data collection/rules khi một instance chết.
- **Sharding:** chia targets thành những tập khác nhau để mở rộng capacity; một shard chết thì các target thuộc shard có thể ngừng được scrape nếu không có replica của shard.
- **Remote write:** gửi samples ra backend khác; không đồng nghĩa local TSDB của A và B được mirror qua nhau.

Đồ án dùng **HA replication**, không triển khai sharding.

## 3. Điều kiện tiên quyết và giới hạn an toàn

### 3.1. Môi trường lab

- Một máy chạy Docker Engine + Docker Compose V2 (hoặc Docker Desktop trên Windows/macOS).
- Có thể dùng terminal Bash hoặc PowerShell; một số ví dụ vòng lặp được trình bày riêng.
- Cổng host lab: `18080` (app), `19090` (Prometheus A), `29090` (Prometheus B), `19093` (Alertmanager).
- Kết nối để lấy container images đã được tổ chức cho phép.
- Một directory lab riêng, **không chứa production credentials**.
- Có người quan sát dashboard/logs của hệ lab khi thực hiện fault injection.

### 3.2. Không dùng production để thử

Chỉ dừng container/VM **được dành riêng cho lab**. Không `kill -9` Prometheus production, phá kết nối mạng của host thật hoặc ngắt exporter phục vụ khách hàng. Lab có thể dùng container stop (shutdown sạch) để chứng minh **không còn scrape từ A**; crash/power loss thực có thêm rủi ro WAL/IO, nên được kiểm bằng diễn tập nâng cao có owner và backup.

### 3.3. Version trong ví dụ

Bài minh họa bằng `prom/prometheus:v3.5.0` và `prom/alertmanager:v0.28.1` với image Python `python:3.12-alpine`. Đây là **các tag dành cho lab**, không khẳng định đây là phiên bản mới nhất hoặc phiên bản được tổ chức chuẩn hóa. Trước khi triển khai, kiểm image availability, digest, notes bảo mật và tính tương thích của binary/flags. Không dùng `latest` trong production.

### 3.4. Thế nào là PASS?

Bài đạt khi có **bằng chứng** cả bốn nhóm:

1. **Availability:** Khi A dừng, B vẫn `Ready` và target `demo-app` có `up=1`.
2. **Data:** B tiếp tục có sample timestamps mới cho app; A không có samples trong khoảng A ngừng hoạt động.
3. **Alert:** B phát `PrometheusReplicaEndpointDown`, Alertmanager nhận và webhook có notification; `LabHeartbeat` không gây spam nhân đôi do replica label.
4. **Recovery:** A trở lại, B phát hiện A `up=1` và alert resolved; A khởi động với TSDB riêng không tự lấp gap từ B.

**Không được đánh dấu PASS chỉ vì Docker Compose hiển thị container B đang chạy.**

## 4. Thiết kế nhãn và alert identity

Mỗi Prometheus có:

```yaml
global:
  external_labels:
    cluster: training-ha
    replica: a # A dùng a, B dùng b
```

**`external_labels` thường được thêm khi gửi dữ liệu ra ngoài Prometheus** (remote write, federation, alerts) theo cơ chế tương ứng; chúng **không mặc định xuất hiện trong instant-vector output local `up`**. Không viết query local `up{replica="a"}` rồi kết luận hệ lỗi khi nó empty.

### 4.1. Vì sao cần `replica` ở remote write?

Hai Prometheus scrape cùng exporter, tạo logical samples gần trùng. Backend long-term/HA dedup cần phân biệt nguồn và áp dụng cơ chế dedup theo nhãn replica/HA group. Nếu bỏ replica trước remote write mà backend không có quy tắc HA ingestion, có thể gặp duplicate/out-of-order hoặc overwrite không mong muốn.

### 4.2. Vì sao lại **bỏ** `replica` trước Alertmanager?

Một alert `LabHeartbeat` được đánh giá bởi A và B nên hai instances gửi cùng alert về mặt nghiệp vụ. Nếu alert identity gồm `replica=a` hoặc `replica=b`, Alertmanager có thể xem đó là **hai alerts khác nhau** và gửi thông báo trùng.

Trong cả hai config Prometheus, đặt dưới **`alerting`**:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets: ["alertmanager:9093"]
```

Alert relabeling chạy sau việc áp external labels khi gửi alerts, do đó loại `replica` khỏi **alert identity** mà vẫn giữ `cluster`. **Không bỏ `instance` hoặc `job` tùy tiện**: peer-down alert cần `instance` để biết replica nào không truy cập được.

### 4.3. Điều kiện Alertmanager dedup đúng

- Cùng tên `alertname`, cùng biểu thức/rule labels/annotations có mục đích như nhau.
- Cùng nhóm labels **sau alert relabeling** cho logical alert giống nhau.
- `replica` bị loại **chỉ trên alert path**, không làm mất identity ở remote backend.
- Alertmanager route/grouping/repeat policy được kiểm bằng webhook log.

Nếu A và B có rule versions khác nhau, labels `team/severity/namespace` có thể khác và Alertmanager xem là hai alerts khác nhau — không tự dedup mọi thứ chỉ vì cùng `alertname`.

## 5. Cấu trúc dự án lab

Các đường dẫn ví dụ học viên có thể tạo **trong một thư mục lab riêng**:

```text
prometheus-ha-lab/
├── compose.yaml
├── prometheus-a.yml
├── prometheus-b.yml
├── rules.yml
├── alertmanager.yml
├── app.py
├── webhook.py
└── peer-down.test.yml
```

**Các file trên chỉ là minh họa để học viên dựng lab**; worker viết một bài Markdown duy nhất, không tạo các file lab trong repository của module.

## 6. `compose.yaml` — hai Prometheus và các dịch vụ quan sát

Tạo file `compose.yaml` trong thư mục lab:

```yaml
name: prometheus-ha-lab

services:
  demo-app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/app.py"]
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:18080:8080"
    networks:
      - ha-lab

  webhook:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/webhook.py"]
    volumes:
      - ./webhook.py:/app/webhook.py:ro
    networks:
      - ha-lab

  alertmanager:
    image: prom/alertmanager:v0.28.1
    command:
      - --config.file=/etc/alertmanager/alertmanager.yml
      - --storage.path=/alertmanager
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro
      - alertmanager_data:/alertmanager
    ports:
      - "127.0.0.1:19093:9093"
    depends_on:
      - webhook
    networks:
      - ha-lab

  prometheus-a:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
    volumes:
      - ./prometheus-a.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus_a_data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - demo-app
      - alertmanager
    networks:
      - ha-lab

  prometheus-b:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=24h
      - --web.listen-address=0.0.0.0:9090
    volumes:
      - ./prometheus-b.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus_b_data:/prometheus
    ports:
      - "127.0.0.1:29090:9090"
    depends_on:
      - demo-app
      - alertmanager
    networks:
      - ha-lab

networks:
  ha-lab: {}

volumes:
  prometheus_a_data: {}
  prometheus_b_data: {}
  alertmanager_data: {}
```

### 6.1. Vì sao mỗi replica dùng volume riêng?

`prometheus_a_data` chứa TSDB của A, `prometheus_b_data` chứa TSDB của B. Không dùng một volume chung để “đồng bộ” vì local Prometheus TSDB **không phải multi-writer database**; hai processes cùng ghi có thể tranh khóa hoặc gây corruption. Data resilience ở bài này đến từ **hai lần scrape độc lập**, không từ shared filesystem.

### 6.2. Vì sao bind cổng host vào `127.0.0.1`?

Port mappings chỉ mở trên loopback của máy lab để giảm nguy cơ expose endpoints. Trong Docker network, các containers vẫn gọi nhau qua tên service: `demo-app:8080`, `prometheus-a:9090`, `prometheus-b:9090` và `alertmanager:9093`. **Không dùng `localhost` làm scrape target giữa containers** vì mỗi container có loopback riêng.

### 6.3. `depends_on` chưa bảo đảm service đã Ready

Docker Compose `depends_on` cơ bản kiểm thứ tự start, không chứng minh application đã sẵn sàng. Những lần scrape đầu tiên có thể `up=0` khi app/Alertmanager chưa ready. Chờ health endpoints hoạt động và nhiều scrape intervals trước khi lấy baseline.

### 6.4. Một host vẫn là single point of failure

Nếu Docker host chết hoặc mất điện, **tất cả** services trong Compose, bao gồm cả Alertmanager/webhook, sẽ chết. Cần lab trên hai hoặc ba máy nếu yêu cầu kiểm failure domain thật; Compose chỉ là phương tiện mô phỏng dừng **một replica**.

### 6.5. Không chọn `restart: always` trong bài fault injection cơ bản

Bài dùng `docker compose stop prometheus-a` để tạo trạng thái dừng lâu đủ cho alert `for`. Nếu Compose hoặc orchestration tự restart container ngay, thời gian mất target có thể quá ngắn để alert firing; phải điều khiển restart policy trong **lab** rõ ràng. Trên production, tự restart thường là hành vi mong muốn.

## 7. `app.py` — exporter HTTP có Counter và heartbeat

App đơn giản chỉ dùng Python standard library để không phụ thuộc framework, hỗ trợ:

- `GET /ok`: tăng Counter response code 200, trả HTTP 200.
- `GET /fail`: tăng Counter response code 500, trả HTTP 500 **có chủ đích**.
- `GET /metrics`: phát metric Counter 200/500, Gauge heartbeat và thời điểm process start.

```python
# app.py — chỉ chạy trong lab.
import time
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

lock = threading.Lock()
counts = {"200": 0, "500": 0}
started = time.time()


class Handler(BaseHTTPRequestHandler):
    def respond(self, code: int, payload: bytes, content_type: str):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/metrics":
            with lock:
                success = counts["200"]
                failed = counts["500"]

            lines = [
                "# HELP lab_http_requests_total Synthetic HTTP requests.",
                "# TYPE lab_http_requests_total counter",
                f'lab_http_requests_total{{service="checkout",code="200"}} {success}',
                f'lab_http_requests_total{{service="checkout",code="500"}} {failed}',
                "# HELP lab_heartbeat Whether lab exporter is alive.",
                "# TYPE lab_heartbeat gauge",
                'lab_heartbeat{service="checkout"} 1',
                "# HELP lab_process_start_time_seconds Process start time.",
                "# TYPE lab_process_start_time_seconds gauge",
                f'lab_process_start_time_seconds{{service="checkout"}} {started:.3f}',
            ]
            data = ("\n".join(lines) + "\n").encode("utf-8")
            self.respond(
                200,
                data,
                "text/plain; version=0.0.4; charset=utf-8",
            )
            return

        if path == "/ok" or path == "/fail":
            code = "200" if path == "/ok" else "500"
            with lock:
                counts[code] += 1
            self.respond(int(code), b"lab response\n", "text/plain")
            return

        self.respond(404, b"not found\n", "text/plain")

    def log_message(self, format_string, *args):
        # Hạn chế log noise do Prometheus scrape mỗi 15s.
        pass


if __name__ == "__main__":
    print("lab exporter listening on :8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

### 7.1. Vì sao `/metrics` không tăng request Counter?

Hai Prometheus cùng scrape `/metrics`. Nếu exporter đếm chính các lần scrape là “business requests”, việc thêm replica B sẽ làm tăng request count giả dù ứng dụng không có thêm traffic. Ở đây Counter chỉ tăng khi người học gọi `/ok` hoặc `/fail`. Vì vậy **SLO request ratio không phụ thuộc vào số scrapers**.

### 7.2. Vì sao Counter của A và B không luôn có giá trị bằng nhau tại một thời điểm query?

A và B scrape theo hai lịch riêng và có jitter; nếu traffic xảy ra giữa hai lần scrape, có thể A lưu value 50 còn B đã lưu 51 tại một instant query. **Counter nguồn là một**, nhưng **samples được quan sát không cùng timestamps**. So sánh đúng bằng labels, freshness, xu hướng `rate/increase` và tolerance hợp lý; không yêu cầu bitwise equality ở mọi instant.

### 7.3. Khởi động lại app khác khởi động lại Prometheus

Nếu restart `demo-app`, Counters trong process được đặt về 0 và `lab_process_start_time_seconds` thay đổi; đây là **Counter reset ở exporter**. Nếu chỉ restart Prometheus A, Counter nguồn vẫn giữ nguyên và B vẫn scrape bình thường. Khi xét HA, tránh vô tình restart app rồi quy kết Counter reset là lỗi failover.

### 7.4. Không dùng app này trong production

Exporter demo không có authentication, authorization, rate limiting, HTTP timeouts, cardinality controls hoặc distributed storage. Nó minh họa semantics Prometheus cho bài thực hành, không phải production exporter mẫu.

## 8. `webhook.py` — ghi nhận Alertmanager notifications

Webhook nhận HTTP POST JSON từ Alertmanager và in các fields hữu ích ra logs:

```python
# webhook.py — receiver thử nghiệm, không dùng production.
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 1 or length > 1_000_000:
            self.send_response(413)
            self.end_headers()
            return

        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.send_response(400)
            self.end_headers()
            return

        print(
            "notification",
            "group_status=", payload.get("status"),
            "receiver=", payload.get("receiver"),
            "group_labels=", payload.get("groupLabels"),
            flush=True,
        )
        for alert in payload.get("alerts", []):
            print(
                "  alert=",
                alert.get("status"),
                alert.get("labels"),
                flush=True,
            )

        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    print("webhook listening on :8081", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8081), Handler).serve_forever()
```

### 8.1. Vì sao cần webhook ngoài Alertmanager UI?

`/api/v2/alerts` của Alertmanager cho biết alert state và labels đã nhận; nó **không tự chứng minh một receiver ngoài đã nhận HTTP notification**. Webhook logs cung cấp bằng chứng thêm một tầng. Một production integration như email/PagerDuty có retry, auth và delivery status riêng, không thể suy từ webhook lab.

### 8.2. Đọc logs an toàn

```bash
docker compose logs --tail=100 webhook
```

Trong lab labels không chứa secrets. Ở production, webhook payload có thể chứa annotations, URLs và internal identifiers; không in nguyên JSON ra logs không bảo vệ.

## 9. `prometheus-a.yml` — cấu hình replica A

```yaml
# prometheus-a.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: training-ha
    replica: a

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: demo-app
    metrics_path: /metrics
    static_configs:
      - targets:
          - demo-app:8080

  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - prometheus-a:9090
          - prometheus-b:9090

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager:9093
```

### 9.1. Hai jobs phục vụ hai mục đích

- `job="demo-app"` cho thấy **business metrics** còn được thu khi một replica Prometheus chết.
- `job="prometheus"` scrape **cả A và B** để instance còn sống phát hiện peer kia có `up=0`.

Nếu chỉ scrape `localhost:9090` trên mỗi replica, khi A chết thì A không thể tự cảnh báo mình và B không biết A đã chết. Cấu hình phải có peer targets (hoặc external monitor độc lập).

### 9.2. Không đặt `replica=a` vào tất cả raw target labels

`external_labels.replica` phân biệt **nguồn Prometheus khi gửi data/alerts ra ngoài**, không phải một nhãn nên thêm vào exporter metric tại scrape thời điểm. Nếu viết `metric_relabel_configs` gắn `replica` vào raw series và sau đó trộn replicas trong query toàn cục, phải hiểu rõ chi phí và HA dedup. Lab giữ external labels đơn giản và tách local-vs-outbound semantics.

### 9.3. `alert_relabel_configs` nằm ở đâu?

Nó nằm **bên trong khối `alerting`** trong cấu hình Prometheus, cùng cấp với `alertmanagers`. Đặt nhầm top-level sẽ khiến validation thất bại ở các parser strict. Chạy `promtool check config` để bắt lỗi trước khi start.

## 10. `prometheus-b.yml` — replica B giống logic, khác identity

```yaml
# prometheus-b.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: training-ha
    replica: b

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: demo-app
    metrics_path: /metrics
    static_configs:
      - targets:
          - demo-app:8080

  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - prometheus-a:9090
          - prometheus-b:9090

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager:9093
```

### 10.1. Diff hợp đồng giữa A và B

| Trường | A | B | Lý do |
|---|---|---|---|
| `scrape_interval` | 15s | 15s | Dễ đối chiếu |
| `evaluation_interval` | 15s | 15s | Cùng lịch logic |
| `cluster` external label | training-ha | training-ha | Cùng logical HA group |
| `replica` external label | a | b | Phân biệt nơi phát data |
| `rule_files` | rules.yml | rules.yml | Logic cảnh báo giống nhau |
| `demo-app` target | demo-app:8080 | demo-app:8080 | Cùng nguồn business |
| `prometheus` targets | A và B | A và B | Phát hiện peer down |
| Local TSDB volume | A riêng | B riêng | Không multi-writer |
| Host API port | 19090 | 29090 | So/query từng nguồn |

**Chỉ khác identity và storage**, không có chuyện “A là leader, B tự động standby”. Cả hai chủ động scrape/rule-evaluate đồng thời. Không thực hiện leader election trên Prometheus Server đơn thuần.

### 10.2. Kiểm drift ở production

Nếu A dùng rules phiên bản N và B dùng N+1, dedup/alerting có thể lệch. Quản lý cả hai bằng GitOps/template, pin release/config digest và so `/api/v1/status/config`, `/api/v1/rules` trên từng instance. **Drift về metric relabeling** có thể khiến A và B lưu khác labels ngay cả khi exporter chung.

## 11. `rules.yml` — heartbeat, peer-down và recording rule

```yaml
# rules.yml
groups:
  - name: lab-ha
    interval: 15s
    rules:
      - alert: LabHeartbeat
        expr: lab_heartbeat{job="demo-app",service="checkout"} == 1
        for: 30s
        labels:
          severity: info
        annotations:
          summary: "Lab exporter is alive"
          description: "Synthetic alert to inspect HA dedup."

      - alert: PrometheusReplicaEndpointDown
        expr: up{job="prometheus"} == 0
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Prometheus target {{ $labels.instance }} down"
          description: "Another Prometheus replica can no longer scrape this endpoint."

      - record: service:lab_http_requests:rate2m
        expr: |
          sum by (service, code) (
            rate(lab_http_requests_total{job="demo-app"}[2m])
          )
```

### 11.1. `LabHeartbeat` không phải production alert

Đây là một alert **cố ý firing liên tục khi exporter khỏe** để kiểm chứng **hai Prometheus cùng phát một logical alert**, và Alertmanager xử lý như một alert identity duy nhất sau khi bỏ nhãn replica. Không dùng trong production vì sẽ tạo thông báo thường trực. Trong bài lab webhook là sink an toàn.

### 11.2. `PrometheusReplicaEndpointDown` phát hiện lỗi thế nào?

Khi A dừng, B vẫn scrape `prometheus-a:9090`. Scrape thất bại sinh `up{job="prometheus",instance="prometheus-a:9090"} = 0`. Rule trở thành **pending**, sau `for:30s` liên tục thì **firing**. Khi A trở lại và scrape thành công, biểu thức không còn match target A; alert **resolved** theo đánh giá tiếp theo.

Nếu A **biến khỏi service discovery** hoàn toàn (không còn target `up`), `up==0` không chắc phát hiện được. Cần expected-target inventory và `absent`/external monitoring riêng cho dynamic discovery.

### 11.3. Vì sao test peer-down không thay thế external monitoring?

Nếu **cả A và B cùng chết** do mất chung Docker host, không còn engine nào để đánh giá rule này. Một hệ ngoài failure domain (blackbox probe, cloud monitor, Alertmanager bên ngoài, uptime monitoring) phải kiểm endpoints của A/B để phát hiện tình huống đó.

### 11.4. Recording rule về tốc độ Counter

`service:lab_http_requests:rate2m` tổng theo `service,code` từ một exporter, để quan sát tốc độ 200/500. Không tổng hợp raw Counter giữa **hai Prometheus replicas** trong một query global không dedup; cùng event sẽ bị đếm hai lần. Local queries ở A/B chỉ xem một bản sao dữ liệu.

### 11.5. Rule file và alert labels

`severity` là label được rule thêm. `job,instance,service` từ vector expression được giữ theo PromQL matching semantics. `cluster,replica` là **external labels outbound**, trong đó `replica` bị alert relabel loại trước Alertmanager. Test labels tại cả Prometheus `/api/v1/alerts` và Alertmanager `/api/v2/alerts` để thấy hai tầng.

## 12. `alertmanager.yml` — gom alerts và gửi webhook

```yaml
# alertmanager.yml
global:
  resolve_timeout: 1m

route:
  receiver: lab-webhook
  group_by:
    - alertname
    - cluster
    - service
  group_wait: 5s
  group_interval: 30s
  repeat_interval: 2h

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://webhook:8081/
        send_resolved: true
```

### 12.1. Vì sao grouping chưa đủ để dedup?

`group_by` quyết định notification groups; nó **không xóa nhãn `replica` khỏi alert identity**. Hai alerts có labels khác nhau vẫn có thể cùng group nhưng được xem là hai alert instances. Vì vậy phải có `alert_relabel_configs` phía Prometheus để tạo cùng logical identity trước khi gửi, rồi mới dùng grouping/repeat policy của Alertmanager.

### 12.2. `group_wait` và `group_interval` ảnh hưởng kỳ vọng

- `group_wait:5s`: đợi trước notification đầu cho một group.
- `group_interval:30s`: khoảng chờ trước khi gửi cập nhật group sau lần trước.
- `repeat_interval:2h`: không gửi lặp nhanh alert chưa thay đổi.
- `send_resolved:true`: webhook có thể nhận thông báo resolved khi alert kết thúc.

Do đó “B chuyển firing” **không đồng nghĩa** webhook lập tức nhận packet tại đúng evaluation timestamp. Đối chiếu alert state và notification log theo ba mốc riêng.

### 12.3. Alertmanager của lab vẫn là SPOF

Chỉ có **một** Alertmanager container. Nếu nó chết, cả A và B vẫn evaluate rules nhưng notification path bị gián đoạn. Một hệ production cần HA Alertmanager cluster hoặc service được quản lý, đặt trên failure domains phù hợp. Bài thực hành mở rộng sẽ xem kiến trúc đó.

## 13. Thêm test rule file vào Compose để chạy `promtool` trong container

Để sau này có thể chạy `peer-down.test.yml` bằng chính binary của image, thêm **một mount read-only** vào `prometheus-a`:

```yaml
# Đặt thêm vào volumes của prometheus-a ở compose.yaml:
- ./peer-down.test.yml:/etc/prometheus/peer-down.test.yml:ro
```

Đây là **một dòng bổ sung** vào danh sách `volumes` đang có, không phải cấu hình Compose độc lập. Học viên phải tạo `peer-down.test.yml` trước khi `docker compose up`. Có thể thay bằng chạy `promtool` ở host nếu đã cài đúng phiên bản; không cần mount test file trên replica B.

### 13.1. Lưu ý file bind mount trên Docker Desktop

Nếu host path của file chưa tồn tại, một số môi trường Docker có thể tạo một **directory** thay vì bind file như mong muốn, khiến container fail startup. Bởi vậy hoàn thành tất cả snippets thành files trước khi chạy Compose và xác minh `docker compose config`.

## 14. `peer-down.test.yml` — kiểm timeline alert trước khi chạy lab

Tạo file test:

```yaml
# peer-down.test.yml
rule_files:
  - /etc/prometheus/rules.yml

evaluation_interval: 15s

tests:
  - name: one-replica-lost-and-restored
    interval: 15s
    input_series:
      - series: 'up{job="prometheus",instance="prometheus-a:9090"}'
        values: '1 1 0 0 0 1 1'

    alert_rule_test:
      - eval_time: 45s
        alertname: PrometheusReplicaEndpointDown
        exp_alerts: []

      - eval_time: 1m
        alertname: PrometheusReplicaEndpointDown
        exp_alerts:
          - exp_labels:
              job: prometheus
              instance: prometheus-a:9090
              severity: warning
            exp_annotations:
              summary: "Prometheus target prometheus-a:9090 down"
              description: "Another Prometheus replica can no longer scrape this endpoint."

      - eval_time: 1m15s
        alertname: PrometheusReplicaEndpointDown
        exp_alerts: []
```

**Timeline:** t=0,15s có `up=1`; t=30s chuyển 0 và bắt đầu pending; t=45s chưa đủ `for:30s`; t=60s đủ 30s thì firing; t=75s `up=1` trở lại nên không còn firing. Evaluation interval là 15s như rule.

### 14.1. Chạy unit test trong container

Sau khi hoàn thành các files lab và start container A:

```bash
docker compose exec prometheus-a /bin/promtool --version
docker compose exec prometheus-a /bin/promtool check config /etc/prometheus/prometheus.yml
docker compose exec prometheus-a /bin/promtool check rules /etc/prometheus/rules.yml
docker compose exec prometheus-a /bin/promtool test rules /etc/prometheus/peer-down.test.yml
```

Nếu image đích đặt `promtool` ở path khác, xem image documentation hoặc chạy binary tương ứng từ host với đường dẫn đã điều chỉnh. Unit test này mô phỏng input `up`; nó **không kiểm Docker network**, không gửi notification và không tự gây lỗi lên container.

### 14.2. Test chưa cover case gì?

`up==0` không phát hiện target đã **biến khỏi discovery** nếu không còn series `up`. Với production, bổ sung expected-target inventory, `absent`/external monitor và case cả hai replicas cùng ngừng.

## 15. Khởi động và kiểm readiness của lab

Từ thư mục `prometheus-ha-lab` sau khi đã lưu đủ tám files:

```bash
docker compose config
docker compose up -d
docker compose ps
```

### 15.1. Kiểm container logs

```bash
docker compose logs --tail=100 demo-app
docker compose logs --tail=100 prometheus-a
docker compose logs --tail=100 prometheus-b
docker compose logs --tail=100 alertmanager
docker compose logs --tail=100 webhook
```

Xem lỗi bind mounts, target config parsing, permissions TSDB, HTTP bind và rule file load. `docker compose up -d` thành công chỉ xác nhận Docker đã start containers, không bảo đảm ứng dụng bên trong sẵn sàng.

### 15.2. Endpoint từ Docker host

| Thành phần | URL | Mục đích |
|---|---|---|
| Demo app | `http://127.0.0.1:18080/metrics` | Raw metrics và Content-Type |
| Prometheus A | `http://127.0.0.1:19090` | Query/targets/rules A |
| Prometheus B | `http://127.0.0.1:29090` | Query/targets/rules B |
| Alertmanager | `http://127.0.0.1:19093` | Alert states/groups |
| Webhook | Không mở host port | `docker compose logs webhook` |

### 15.3. Readiness

```bash
curl -fsS http://127.0.0.1:19090/-/ready
curl -fsS http://127.0.0.1:29090/-/ready
curl -fsS http://127.0.0.1:18080/metrics
```

Prometheus `/-/ready` không phản ánh toàn bộ target/rule health. Nếu vài lần scrape đầu có `up=0` do start order, kiểm lại sau nhiều scrape intervals thay vì kết luận exporter chết.

## 16. Tạo traffic và đối chiếu raw counters

### 16.1. Bash trên Linux/macOS/WSL

```bash
for i in $(seq 1 50); do
  curl -s -o /dev/null http://127.0.0.1:18080/ok
done

for i in $(seq 1 5); do
  curl -s -o /dev/null http://127.0.0.1:18080/fail
done

curl -fsS http://127.0.0.1:18080/metrics
```

`/fail` trả HTTP 500 **theo kịch bản**, không dùng `curl -f` để bắt buộc endpoint thành công. Nếu app mới start và chưa có traffic khác:

```text
lab_http_requests_total{service="checkout",code="200"} 50
lab_http_requests_total{service="checkout",code="500"} 5
lab_heartbeat{service="checkout"} 1
```

Tỷ lệ sự kiện cumulative là `5/(50+5) ≈ 9,09%`. Con số này **không bắt buộc bằng** tỷ lệ `rate[2m]` ở mọi timestamp: query window có thể chỉ chứa một phần burst và các sample timestamps lệch.

### 16.2. PowerShell trên Windows

```powershell
1..50 | ForEach-Object {
    curl.exe -s -o NUL http://127.0.0.1:18080/ok
}
1..5 | ForEach-Object {
    # HTTP 500 là expected; chỉ bỏ response body.
    curl.exe -s -o NUL http://127.0.0.1:18080/fail
}
curl.exe -s http://127.0.0.1:18080/metrics
```

Ở một số bản PowerShell, `curl` là alias của `Invoke-WebRequest`. Dùng `curl.exe` để gọi CLI thật; không copy cú pháp Bash `for i in $(seq...)` vào PowerShell 5.1.

### 16.3. Tạo traffic kéo dài để xem rate

```bash
for i in $(seq 1 6); do
  curl -s -o /dev/null http://127.0.0.1:18080/ok
  curl -s -o /dev/null http://127.0.0.1:18080/fail
  sleep 15
done
```

Tạo traffic synthetic ở vài chu kỳ scrape giúp `rate[2m]` có dữ liệu tăng thay vì các Counter đứng yên. Nếu hoàn toàn không có request trong window, cả tử và mẫu rate có thể bằng 0, nên phép chia 0/0 trả `NaN` chứ không tự 0%.

## 17. Baseline: xác minh A và B scrape cùng target

Trên **cả hai** Prometheus, chạy:

```promql
up{job="demo-app"}
```

Kỳ vọng mỗi instance có:

```text
{job="demo-app",instance="demo-app:8080"} 1
```

Rồi:

```promql
up{job="prometheus"}
```

Khi cả A/B đều khỏe, mỗi instance thấy hai Prometheus targets:

```text
{job="prometheus",instance="prometheus-a:9090"} 1
{job="prometheus",instance="prometheus-b:9090"} 1
```

### 17.1. Kiểm số targets, không chỉ tổng `up`

```promql
count by (job) (up)
```

Với config này:

```text
{job="demo-app"} 1
{job="prometheus"} 2
```

Nếu một target đã biến khỏi discovery, `sum(up)` có thể không phân biệt “hai targets, một fail” với “chỉ còn một target, một pass”. Đối chiếu expected inventory theo `job,instance` và trang `/targets` của mỗi Prometheus.

### 17.2. Kiểm rule evaluation

```promql
ALERTS{alertname="LabHeartbeat",alertstate="firing"}
```

```promql
service:lab_http_requests:rate2m
```

`LabHeartbeat` firing sau khi đủ `for:30s`; recording metric cần ít nhất hai Counter samples trong `[2m]`. Nếu query sớm quá, output recording có thể empty. **Không suy luận No Data là zero**.

### 17.3. Query bằng HTTP API

```bash
curl --silent --show-error --get \
  http://127.0.0.1:19090/api/v1/query \
  --data-urlencode 'query=up{job="demo-app"}'

curl --silent --show-error --get \
  http://127.0.0.1:29090/api/v1/query \
  --data-urlencode 'query=up{job="demo-app"}'
```

JSON phải có `status:"success"` và `data.result` chứa `up=1`. Response success với `result:[]` là query hợp lệ nhưng không có series matching, không phải `up=0`.

## 18. Baseline: đối chiếu Counter, rate và sample freshness

Các queries nên chạy riêng ở A và B, ghi **query time, labels, values** vào biên bản.

### 18.1. Raw Counters

```promql
lab_http_requests_total{job="demo-app",service="checkout"}
```

Nếu vừa gửi 50 requests 200 và 5 requests 500, cả hai Prometheus sẽ dần ghi các giá trị ấy sau những lần scrape. Giá trị có thể chưa đồng bộ tại **cùng query wall-clock time** nếu lịch scrape lệch và app vừa nhận traffic.

### 18.2. Rate của từng response code

```promql
sum by (service, code) (
  rate(lab_http_requests_total{job="demo-app"}[2m])
)
```

So với recording:

```promql
service:lab_http_requests:rate2m
```

Đây là rate requests/giây; sau một khoảng đủ không có traffic, rate về zero nếu Counter vẫn có đủ samples. Đừng dùng `increase(counter)` thay `rate(counter)` mà giữ threshold cũ — hai hàm khác đơn vị.

### 18.3. Tỷ lệ 5xx theo service

```promql
sum by (service) (
  rate(lab_http_requests_total{code="500"}[2m])
)
/
sum by (service) (
  rate(lab_http_requests_total[2m])
)
```

Đây là **ratio of sums**, tránh trung bình các tỷ lệ Pod không trọng số trong dự án thực. Trong lab, chỉ một app phát Counter. Tỷ lệ có thể là `NaN` khi không có requests trong cửa sổ dù exporter vẫn khỏe. Không dùng nó làm tiêu chí duy nhất chứng minh failover.

### 18.4. Timestamp/freshness là bằng chứng quan trọng nhất

```promql
time() - timestamp(lab_heartbeat{job="demo-app"})
```

Giá trị là tuổi mẫu tính bằng giây tại query time, thường ở mức gần scrape interval khi target được scrape đều. Nếu chỉ xem Gauge `lab_heartbeat=1`, một instant selector vẫn có thể lấy một mẫu cũ trong lookback; phải xem **timestamp** để biết có sample mới không.

### 18.5. Đếm samples thật trong cửa sổ

```promql
count_over_time(lab_heartbeat{job="demo-app"}[2m])
```

Nếu scrape interval 15s, dự kiến nhiều mẫu trong 2 phút, nhưng **không khẳng định luôn đúng 8 mẫu**: range trái mở, scrape jitter, target startup và missed scrapes có thể thay count. So A/B bằng context timestamps; không dùng số query_range steps thay số scrape samples.

## 19. Baseline: kiểm Alertmanager dedup khi cả A và B đều sống

Khi app đã được scrape và `LabHeartbeat` đủ `for`, query trong mỗi Prometheus:

```promql
ALERTS{alertname="LabHeartbeat",alertstate="firing"}
```

Lẽ ra **cả A và B đều** đánh giá có một logical `LabHeartbeat` đang firing. Từ Docker host:

```bash
curl -fsS http://127.0.0.1:19093/api/v2/alerts
docker compose logs --tail=100 webhook
```

### 19.1. Kiểm actual labels ở Alertmanager

Một alert `LabHeartbeat` do A/B gửi phải có logical labels giống nhau sau `alert_relabel_configs`:

```text
alertname = LabHeartbeat
cluster   = training-ha
job       = demo-app
instance  = demo-app:8080
service   = checkout
severity  = info
replica   = <không tồn tại trong alert gửi đi>
```

Trong API của Alertmanager, tìm `alertname` và kiểm không có hai alerts chỉ khác `replica`. Có thể xuất hiện thêm fields metadata/annotations/receivers. **Không dựa vào đúng thứ tự JSON array**.

### 19.2. Vì sao logs không nhất thiết chỉ có đúng một dòng?

Webhook có thể nhận thông báo mới, cập nhật group, resolved hoặc retry; `group_wait/group_interval/repeat_interval` tác động thời gian. Điều cần chứng minh không phải “chính xác một dòng log từ lúc lab start”, mà là **một logical alert identity** không gây hai notifications cho một trạng thái do hai replicas cùng firing.

### 19.3. Negative test có kiểm soát

Trong lab riêng, nếu bỏ `alert_relabel_configs` khỏi **cả hai** Prometheus rồi reload/restart đúng quy trình, Alertmanager có thể thấy hai alerts với `replica=a` và `replica=b`. Đây là minh họa vì sao dedup cần **identity contract**. **Không làm kiểu thử đó trên production** và phải khôi phục config chuẩn ngay sau lab.

## 20. Đánh dấu baseline trước fault injection

Ghi vào biên bản một thời điểm `T0` và các truy vấn:

```text
T0: <UTC/Unix timestamp>
Prometheus A: ready=YES; demo-app up=1; self up=1; peer up=1
Prometheus B: ready=YES; demo-app up=1; self up=1; peer up=1
Counter 200/500: <source value và mỗi replica query value>
Freshness A: <giây>
Freshness B: <giây>
ALERTS LabHeartbeat: firing ở A và B
Alertmanager: một logical LabHeartbeat identity
Webhook: có notification theo route lab
```

### 20.1. Nếu baseline chưa đạt

**Không dừng A để thử failover** khi B chưa thực sự scrape được app hoặc chưa gửi alert được tới Alertmanager. Nếu failover thất bại, sẽ không biết do A down hay baseline config đã sai. Sửa baseline trước.

### 20.2. Dùng timestamps thay cho mô tả “vừa rồi”

Ghi các mốc UTC cụ thể khi stop/restart, scrape failure bắt đầu, alert pending/firing và webhook received. Khi so query_range sau đó, chọn cùng start/end/step. Điều này giúp phân biệt quy luật của `for`/grouping với độ trễ thực.


## 21. Fault injection số 1 — dừng replica A, giữ B hoạt động

**Điều kiện bắt buộc:** baseline mục 20 đã PASS, thao tác chỉ trên containers trong lab.

Từ thư mục dự án:

```bash
docker compose stop prometheus-a
docker compose ps
```

Điều này dừng **process/container A** một cách có kiểm soát. Nó **không tắt Docker host** và không làm hỏng volume A. Đừng nhầm kịch bản này với mất điện/vỡ ổ đĩa. Ghi timestamp `T1` lúc lệnh trả về.

### 21.1. Quan sát API A không còn phục vụ

```bash
curl --connect-timeout 2 --max-time 5 \
  http://127.0.0.1:19090/-/ready
```

Kỳ vọng kết nối không thành công hoặc không nhận HTTP ready. **Không dùng status code cụ thể làm tiêu chí duy nhất**: Docker port khi container stop có thể từ chối kết nối, timeout hoặc trả lỗi do reverse proxy tùy môi trường.

### 21.2. Kiểm B vẫn sẵn sàng

```bash
curl -fsS http://127.0.0.1:29090/-/ready
```

Trên B:

```promql
up{job="prometheus",instance="prometheus-b:9090"}
```

Kỳ vọng `1` vì B vẫn tự scrape được. Khi B không ready, dừng bài thử: đã mất điều kiện bảo vệ redundancy.

### 21.3. Không restart app cùng lúc

Giữ `demo-app` và `alertmanager` hoạt động bình thường, vì mục tiêu là **mất collector A**. Nếu đồng thời restart exporter, Counter reset và scrape gap ở cả hai nơi có thể che mất nguyên nhân thật.

## 22. B phát hiện A mất bằng `up=0`

Trên Prometheus B, sau khi B có một lần scrape A thất bại:

```promql
up{job="prometheus",instance="prometheus-a:9090"}
```

Kỳ vọng **0** trong kịch bản target A vẫn được khai báo trong `static_configs`. B vẫn giữ hai Prometheus targets trong inventory; một healthy, một failed.

### 22.1. Tách target failed khỏi target absent

```promql
up{job="prometheus"} == 0
```

Và:

```promql
absent(up{job="prometheus",instance="prometheus-a:9090"})
```

Khi A còn trong scrape pool nhưng request thất bại, biểu thức thứ nhất có series A với value 0, còn `absent(...)` thường trả empty vì `up` vẫn tồn tại. Nếu `absent` trả giá trị có nghĩa target identity ấy **không có series tại thời điểm truy vấn**; cần xem SD/relabeling/config thay vì kết luận ngay process A đã chết.

### 22.2. Timeline pending và firing

```text
T1: A container dừng.
T2: B scrape A thất bại → up(A)=0.
T2: PrometheusReplicaEndpointDown bắt đầu pending ở B.
T3: Điều kiện vẫn đúng đủ for:30s → firing trên B.
T4: Alertmanager nhận alert từ B.
T5: Webhook nhận notification theo group_wait/group_interval.
```

Giữa T1 và T2 có thể có scrape/evaluation scheduling delay. Từ T2 đến T3 phụ thuộc `for`; từ T4 đến T5 phụ thuộc Alertmanager grouping/delivery. **Không bắt buộc tất cả sự kiện xảy ra trong đúng một chu kỳ 15s**.

### 22.3. Query alert state trên B

```promql
ALERTS{
  alertname="PrometheusReplicaEndpointDown",
  alertstate="pending"
}
```

```promql
ALERTS{
  alertname="PrometheusReplicaEndpointDown",
  alertstate="firing"
}
```

Truy vấn trong giai đoạn tương ứng; pending và firing không phải lúc nào cũng cùng xuất hiện. Có thể xem toàn bộ `/api/v1/alerts` ở B để đọc labels, activeAt và state.

### 22.4. Điều kiện PASS của bước phát hiện

- B vẫn self-scrape được (`up(B)=1`).
- B thấy `up(A)=0`, không phải đơn thuần empty vector.
- Alert bắt đầu pending rồi firing nếu A tiếp tục down.
- Alert labels chứa `instance="prometheus-a:9090"`, `severity="warning"` và cluster outbound đúng.
- Có bằng chứng từ Prometheus, không chỉ Docker status.

## 23. Chứng minh business data vẫn được B thu thập

Trong khi A vẫn dừng, tạo traffic **mới** trên demo app:

```bash
for i in $(seq 1 12); do
  curl -s -o /dev/null http://127.0.0.1:18080/ok
done
for i in $(seq 1 3); do
  curl -s -o /dev/null http://127.0.0.1:18080/fail
done
```

Ghi timestamp `T_traffic` khi gửi traffic. Sau các lần B scrape tiếp theo, query trên **B**:

```promql
lab_http_requests_total{job="demo-app",service="checkout"}
```

Kỳ vọng Counter 200 tăng thêm 12 và Counter 500 tăng thêm 3 từ baseline gần nhất **nếu exporter không restart và không có traffic khác**.

### 23.1. Scrape health độc lập với A

```promql
up{job="demo-app",instance="demo-app:8080"}
```

Kỳ vọng vẫn bằng `1` ở B. Đây là tín hiệu nguồn app reachable, không chứng minh Counter đang thay đổi nếu ứng dụng không có requests.

### 23.2. Freshness trên B

```promql
time() - timestamp(lab_heartbeat{job="demo-app"})
```

Kỳ vọng age của sample mới vẫn gần scrape cadence, không tăng đều xuyên suốt khoảng A dừng. Kết quả đọc tại một timestamp quá gần lúc scrape vừa fail có thể khác; lặp query và ghi timestamps.

### 23.3. Sample-count trong cửa sổ

```promql
count_over_time(lab_heartbeat{job="demo-app"}[5m])
```

B tiếp tục có các sample mới trong suốt thời gian A ngừng, trừ khi app hoặc network cũng gặp lỗi. Với `scrape_interval:15s` và nguồn khỏe, cửa sổ 5 phút có nhiều observations; con số chính xác phụ thuộc aligned boundary/scrape jitter, không đặt hard threshold 20 cho mọi lúc.

### 23.4. Rate và recording rule trên B

```promql
service:lab_http_requests:rate2m{service="checkout"}
```

```promql
sum by (service) (
  rate(lab_http_requests_total{code="500"}[2m])
)
/
sum by (service) (
  rate(lab_http_requests_total[2m])
)
```

Những query này phải có dữ liệu trong cửa sổ đủ samples nếu đã gửi traffic mới. Khi traffic dừng và denominator rate=0, ratio có thể `NaN`; dùng heartbeat/freshness cùng `up` để kết luận pipeline vẫn sống.

### 23.5. Điểm cốt lõi

**B thu mẫu mới không có nghĩa A đang có mẫu mới.** Hai TSDB là độc lập. Khi A không chạy, không có process nào ghi dữ liệu vào TSDB A. Dữ liệu B đang giữ được là **một bản sao lịch sử riêng**, không tự chảy vào A.

## 24. Đối chiếu Alertmanager và webhook khi A down

Từ Docker host:

```bash
curl -fsS http://127.0.0.1:19093/api/v2/alerts
docker compose logs --tail=200 webhook
```

Tìm alert:

```text
alertname = PrometheusReplicaEndpointDown
instance  = prometheus-a:9090
job       = prometheus
severity  = warning
cluster   = training-ha
replica   = <đã được loại ở đường gửi alert>
```

### 24.1. Không nhầm 3 trạng thái

| Trạng thái | Nơi quan sát | Điều chứng minh |
|---|---|---|
| `firing` | Prometheus B `/api/v1/alerts` | Rule engine đã đánh giá điều kiện đủ `for` |
| Alert hiện diện | Alertmanager `/api/v2/alerts` | Alertmanager đã nhận logical alert |
| POST đã được ghi | `docker compose logs webhook` | Notification đã đến webhook và HTTP handler xử lý |

Không tự động suy ra webhook delivery từ Prometheus `ALERTS`. Nếu Alertmanager chưa gửi, kiểm `group_wait`, `group_interval`, retry, destination URL, logs và trạng thái nhóm; không tăng `for` chỉ để “chữa” kết nối webhook.

### 24.2. `LabHeartbeat` phải tiếp tục firing

B còn scrape app, nên `LabHeartbeat` của B tiếp tục firing, Alertmanager vẫn có cùng logical alert identity. Khi A dừng, không nên sinh thêm một alert `LabHeartbeat` mới chỉ vì nguồn A biến mất; sau khi bỏ `replica`, hai bên gửi cùng identity.

### 24.3. Tránh đếm notification bằng số process gửi

Không kỳ vọng “hai Prometheus gửi hai notifications” hoặc “mỗi alert đúng một HTTP request từ đầu tới cuối”. Alertmanager grouping/retries/resolved/repeat schedule có thể tạo nhiều POST theo thời gian; so **logical labels, group status và thời điểm notification**, không chia raw POST count cho số replicas.

## 25. Khởi động lại A và kiểm trạng thái hồi phục

Sau khi đã ghi nhận alert và business data ở B:

```bash
docker compose start prometheus-a
docker compose ps
curl -fsS http://127.0.0.1:19090/-/ready
```

Ghi timestamp `T_recover`. Chờ A sẵn sàng và scrape lại app/B theo lịch.

### 25.1. B nhìn lại A

Trên **B**:

```promql
up{job="prometheus",instance="prometheus-a:9090"}
```

Kỳ vọng từ `0` trở lại `1`. Sau một kỳ evaluation, `PrometheusReplicaEndpointDown` không còn firing; Alertmanager nhận resolved và webhook có thể log trạng thái `resolved` theo config.

### 25.2. A tự thấy các targets

Trên **A**:

```promql
up{job="demo-app"}
```

```promql
up{job="prometheus"}
```

Kỳ vọng app và cả A/B đều healthy, tương tự baseline.

### 25.3. Cảnh báo false-positive lúc startup

Ngay sau khi A khởi động, các scrape targets có thể chưa ready hoặc chưa đủ samples; alerts có thể pending ngắn hạn. Ghi rõ grace periods/`for` và theo dõi qua nhiều chu kỳ, không tắt alerts toàn bộ chỉ vì có một sự kiện khởi động expected.

### 25.4. Không có backfill tự động cho TSDB A

Trong lúc A dừng, B đã lưu samples mới vào **B volume**. Khi A restart:

- A mở lại TSDB riêng, replay WAL của **A**, không đọc volume B.
- A scrape app và nhận **giá trị Counter hiện tại**, có thể cao hơn lần cuối trước khi chết.
- A **không tự tạo** các sample timestamps trong thời gian A không scrape.
- Một PromQL `increase` dài có thể ước lượng mức tăng giữa sample cũ/mới, nhưng **không tái tạo timeline từng request** hoặc các sample lẽ ra phải được thu trong gap.

Đây là điểm đánh giá trung tâm của bài: **HA duy trì một nơi còn thu dữ liệu; nó không sao chép lịch sử cục bộ giữa hai server.**

## 26. So số samples A/B sau khôi phục

Khi A đã hoạt động lại, so cùng query và cùng evaluation timestamp trong hai TSDB:

```promql
count_over_time(lab_heartbeat{job="demo-app"}[10m])
```

Nếu A ngừng đủ lâu trong cửa sổ đo, A thường có **ít samples hơn B** vì mất các lần scrape. Nhưng không gán một hiệu số cứng không xét scrape jitter/startup delays và biên range.

### 26.1. Chọn khung thời gian bao phủ outage

Đặt `start = T1 − một khoảng baseline`, `end = T_recover + một khoảng phục hồi`. Query B và A bằng một evaluation timestamp E trong thời gian dữ liệu còn retention:

```bash
curl --silent --show-error --get \
  http://127.0.0.1:19090/api/v1/query \
  --data-urlencode 'query=count_over_time(lab_heartbeat{job="demo-app"}[10m])' \
  --data-urlencode 'time=1765000000'

curl --silent --show-error --get \
  http://127.0.0.1:29090/api/v1/query \
  --data-urlencode 'query=count_over_time(lab_heartbeat{job="demo-app"}[10m])' \
  --data-urlencode 'time=1765000000'
```

**`1765000000` chỉ là timestamp ví dụ.** Phải thay bằng E nằm trong cửa sổ outage **thực đã đo**; nếu dùng timestamp nằm ngoài dữ liệu lab thì cả hai có thể trả empty.

### 26.2. `query_range` không phải danh sách raw scrapes

```bash
curl --silent --show-error --get \
  http://127.0.0.1:19090/api/v1/query_range \
  --data-urlencode 'query=lab_heartbeat{job="demo-app"}' \
  --data-urlencode 'start=1764999400' \
  --data-urlencode 'end=1765000600' \
  --data-urlencode 'step=15s'
```

`query_range` thực hiện **instant-vector evaluation tại các step timestamps**, có thể chọn **sample cũ trong lookback** và vẽ một đường còn liên tục dù không scrape thêm. Đừng lấy số điểm `query_range` làm số raw samples. Để chứng minh mất scrape thực, dùng `count_over_time`, `timestamp()`/raw samples và logs.

### 26.3. So truy vấn tại cùng timestamp

Khi so A/B, không dùng “A query bây giờ, B query lát nữa” nếu traffic mới đang tăng. Gửi `time=E` giống nhau, lấy labels canonical và so giá trị trong tolerance. Với Counter và rate, không yêu cầu bằng nhau tuyệt đối nếu scrape schedules khác.

### 26.4. Nếu A đã dừng ngoài retention window

Khi outage nằm ngoài `--storage.tsdb.retention.time=24h` của lab, local TSDB có thể đã xóa dữ liệu. Phải đo trong thời hạn retention và lưu evidence kịp thời; không kết luận “hai TSDB đồng bộ” khi query chỉ nhìn đoạn mới sau khôi phục.


## 27. Fault injection số 2 — dừng B để kiểm tính đối xứng

Sau khi A/B đã ổn định trở lại, tiếp tục thử ngược:

```bash
docker compose stop prometheus-b
curl -fsS http://127.0.0.1:19090/-/ready
```

Trên A, query:

```promql
up{job="prometheus",instance="prometheus-b:9090"}
```

Kỳ vọng `0`; sau `for:30s`, A phát `PrometheusReplicaEndpointDown` với `instance="prometheus-b:9090"`, Alertmanager/webhook nhận thông báo theo policy.

### 27.1. Tính đối xứng không chỉ là hai lệnh giống nhau

- A còn scrape `demo-app` khi B down.
- A còn đánh giá `LabHeartbeat` và recording rule.
- Alertmanager nhận cảnh báo B down.
- B local TSDB không nhận samples mới trong thời gian ngừng.
- Sau khi khôi phục B, A thấy `up(B)=1`.
- Không có double notifications vì labels A/B vẫn có cùng dedup contract.

### 27.2. Khôi phục B ngay sau test

```bash
docker compose start prometheus-b
docker compose ps
```

Không để lab kết thúc khi một replica vẫn dừng; ghi mốc khôi phục và kết quả `up(B)`. Nếu test fail, xem logs, scrape targets, firewall/container DNS và Alertmanager connection trước khi thử gây lỗi tiếp.

## 28. Nếu cả hai replicas chết thì điều gì xảy ra?

Trong lab một-host, dừng cả A/B hoặc tắt Docker host sẽ khiến:

| Thành phần | Hành vi |
|---|---|
| Prometheus A/B | Không scrape, không query, không rule evaluation |
| Demo app | Có thể vẫn hoạt động nếu host chỉ dừng Prometheus; nếu host chết, app cũng chết |
| Local TSDB A/B | Không có samples mới |
| Alertmanager ở **cùng Docker host** | Có thể vẫn hoạt động khi chỉ A/B dừng, nhưng chết khi host chết |
| `PrometheusReplicaEndpointDown` | **Không có Prometheus còn sống để evaluate** |
| Grafana trỏ A/B trực tiếp | Không lấy được dữ liệu mới |
| External uptime monitor đặt ngoài host | Có thể phát hiện cả hai endpoints down |

**Không thể dựa vào chính một hệ giám sát hoàn toàn chết để thông báo rằng nó đã chết.** Vì vậy production cần **giám sát ngoài failure domain**, chẳng hạn một uptime monitor ở một cluster/khu vực khác, cloud probe hoặc hệ quan sát độc lập.

### 28.1. Thử “cả hai down” phải tách khỏi thử HA thành công

Dừng cả hai là **negative control**, chứng minh giới hạn của in-band monitoring. Không đánh dấu fail của bài hai replicas khi alert nội bộ không firing lúc cả hai đều chết — đó là hạn chế kiến trúc cần được external monitor giải quyết.

### 28.2. Không tự tắt máy thật khi không có quyền

Nếu đang triển khai trên hạ tầng thực, chỉ mô phỏng mất host qua hypervisor/cluster quản lý khi có change approval và backup, hoặc dùng firewall isolation trên các VM lab. Không reboot production nodes để làm bài test.

## 29. Một datasource Grafana không tự failover vì có hai Prometheus

Giả sử Grafana datasource `PROM-A` trỏ `http://prometheus-a:9090`. Khi A chết:

- Grafana vẫn truy vấn **A endpoint**.
- B vẫn khỏe nhưng Grafana **không tự chuyển** sang B nếu chưa thiết kế đường failover.
- Panel có thể báo `No data`/connection error dù B tiếp tục thu samples.

### 29.1. Mô hình hai datasources riêng

Có thể cấu hình hai datasources `PROM-A` và `PROM-B` (trong lab, URLs host-mapped `127.0.0.1:19090` và `:29090` nếu Grafana chạy trên host). So panels có cùng query để chứng minh B khỏe khi A chết.

**Lưu ý:** nếu Grafana chạy trong container riêng, `127.0.0.1` là loopback của container Grafana, phải dùng Docker service names hoặc network phù hợp. Không copy địa chỉ localhost của host sang cấu hình datasource container.

### 29.2. “Đổi datasource thủ công” chưa phải HA query endpoint

Đổi từ A sang B giúp operator xem dữ liệu còn sống, nhưng không đáp ứng yêu cầu dashboard tự phục hồi. Cần một lớp query tập trung hoặc HTTP router/health-check được thiết kế để chọn endpoint còn sống.

### 29.3. Load balancer chỉ giải quyết một phần

Một LB trỏ A/B, health-check `/-/ready` rồi route query tới một replica còn sống có thể **duy trì khả năng truy vấn mới**. Nhưng:

- Lịch scrape A/B khác nhau → kết quả số có thể không hoàn toàn bằng nhau.
- Query lịch sử do A và B trả có thể khác quanh outage.
- Nếu một user request nối nhiều backend không thống nhất, có thể thấy samples trùng hoặc đổi nhãn không mong muốn.
- LB không tự biến hai TSDB thành một lịch sử hợp nhất hoặc dedup.

Với yêu cầu query toàn cục/chính xác nhiều replicas, cân nhắc **Thanos Query, Mimir/Cortex hoặc backend được thiết kế cho HA dedup**.

### 29.4. Dashboard nên hiển thị data freshness

Một panel riêng cho `up` của exporter trên query backend còn sống không đủ; thêm panel về **sample age**, receiver lag, query errors và datasource availability để không che sự cố khi một datasource bị chuyển hướng.

## 30. Mở rộng thành hai máy/VM thật

Đây là phần đáp ứng đúng nghĩa **“mất một máy”**. Đặt:

```text
VM / Host A — Failure domain A:
  Prometheus A
  local TSDB volume A

VM / Host B — Failure domain B:
  Prometheus B
  local TSDB volume B

VM / Host C hoặc managed service — Failure domain C:
  Demo app hoặc metrics endpoint riêng
  Alertmanager / notification path
  External health monitor
  (có thể thêm remote storage/query layer)
```

### 30.1. Sơ đồ thực tế

```mermaid
flowchart LR
    APP["App/exporters\nVM C hoặc bên ngoài"] -->|"scrape"| A["VM A\nPrometheus A\nPV A"]
    APP -->|"scrape"| B["VM B\nPrometheus B\nPV B"]
    A <-->|"Peer scrape qua mạng"| B
    A -->|"Alert v2"| AM["Alertmanager\nVM C / managed"]
    B -->|"Alert v2"| AM
    AM --> WEB["Receiver/on-call"]
    EXT["External monitor\nngoài A/B"] --> A
    EXT --> B
    Q["Global query / Grafana"] -.-> A
    Q -.-> B
```

### 30.2. Dùng DNS/IP thật, không dùng Docker service name xuyên máy

Trong Compose một host, `prometheus-a`/`prometheus-b` là DNS names của Docker network. Trên hai hosts độc lập, cần stable addresses như:

```yaml
scrape_configs:
  - job_name: demo-app
    static_configs:
      - targets:
          - demo-app.lab.internal:8080

  - job_name: prometheus
    static_configs:
      - targets:
          - prom-a.lab.internal:9090
          - prom-b.lab.internal:9090
```

Alertmanager target cũng phải chuyển thành địa chỉ reachable xuyên hosts:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager.lab.internal:9093
```

Địa chỉ `.lab.internal` là **giả định để mô tả kiến trúc**; dùng DNS/route/TLS thực sự được quản lý trong lab hai máy. Không mở HTTP management endpoints ra Internet.

### 30.3. Kiểm độc lập failure domain

Hai VMs chưa chắc độc lập nếu cùng một hypervisor host hoặc một storage controller; hai Pods chưa chắc độc lập nếu scheduler đặt cùng node. Kiểm:

- Mỗi replica chạy trên compute node/host riêng.
- Local volumes không cùng một điểm hỏng (hoặc có storage SLA phù hợp).
- Network path tới exporter/Alertmanager không phụ thuộc máy A.
- Alertmanager/notification path không cùng failure domain với máy được thử tắt.
- Một external monitor ở ngoài A/B nhận ra khi cả hai mất.
- DNS/TLS/credentials vẫn hợp lệ từ B khi A chết.
- Có thể rollback VM A mà không ảnh hưởng B.

### 30.4. Kịch bản kiểm host-loss có phê duyệt

1. Lấy baseline A/B khi cả hai machines khỏe.
2. Xác minh Alertmanager/externals nằm trên host C.
3. Dừng VM A qua hypervisor lab hoặc cô lập network VM A theo change plan.
4. Từ host C, query B/Alertmanager.
5. B thấy A unavailable và tiếp tục scrape app trên C.
6. External monitor cũng phát hiện A down.
7. Khôi phục VM A và kiểm local TSDB gap/Alertmanager resolved.
8. Lặp ngược VM B nếu lab cho phép.

**Nếu Host A giữ cả demo app hoặc Alertmanager**, bài test sẽ đo nhiều điểm hỏng cùng lúc; cần tách chúng ra khỏi failure domain được thử.

## 31. Alertmanager HA trong kiến trúc sản xuất

Bản Compose chỉ dùng **một** Alertmanager. Với production, triển khai Alertmanager HA cluster trên các failure domains độc lập (hoặc dịch vụ managed có SLA phù hợp) để một AM node không cắt đứt thông báo.

### 31.1. Prometheus gửi tới các Alertmanager peers

Mỗi Prometheus nên có discovery/static configs nhận ra **tất cả** Alertmanager nodes theo khuyến nghị HA của Alertmanager, không chỉ một máy AM đơn lẻ không có failover. Cấu hình cụ thể tùy số AM nodes, TLS/auth và network topology.

### 31.2. Alertmanager HA không thay rule evaluation HA

AM có thể dedup và route notifications nhưng **không scrape metrics hoặc tự evaluate PromQL recording/alerting rules**. Nếu cả A/B chết, AM không tự sinh `PrometheusReplicaEndpointDown`; cần external monitor.

### 31.3. Grouping, silences và gossip

Alertmanager HA dùng mesh/gossip để chia sẻ notification state/silences theo cơ chế của release. Không suy rằng mọi network partition hoặc receiver retry đều bảo đảm exactly-once delivery. Kiểm thực tế notification dedup và failure-mode trong lab phù hợp, không đánh giá chỉ từ số AM processes.

## 32. Remote write và global query: khi nào cần?

Để có lịch sử bền hơn local TSDB của từng replica, có thể bổ sung mỗi Prometheus **remote_write** tới cùng long-term backend được thiết kế cho HA ingestion/dedup:

```text
Exporter → Prometheus A (external_labels: cluster=training-ha, replica=a)
         → Remote backend HA ingestion
Exporter → Prometheus B (external_labels: cluster=training-ha, replica=b)
         → Remote backend HA ingestion
                              ↓
                      Global query → Grafana
```

### 32.1. Không cộng hai bản sao

Nếu backend lưu cả series A/B và query:

```promql
sum without (replica) (
  rate(lab_http_requests_total[5m])
)
```

thì đó là **cộng hai replicas**, không phải dedup. Với cùng logical requests, tổng rate có thể gần gấp đôi. Cần cấu hình **dedup logic** của receiver/query layer theo HA group/replica labels và đảm bảo các source labels ổn định.

### 32.2. Dedup không có chung một thiết lập cho mọi backend

- Thanos có query-layer dedup và sidecar/store integration riêng.
- Mimir/Cortex có HA tracker/ingester semantics, labels và tenant policy riêng.
- Một generic remote-write receiver có thể **không dedup**.
- Grafana datasource thường chỉ gửi query tới endpoint; nó không tự biến hai logical series thành một.

Phải đọc docs của backend đang dùng, không giả định đặt `replica` là đủ để mọi hệ tự dedup.

### 32.3. Lưu lượng và chi phí HA

Hai replicas scrape cùng exporters nên số sample operations, remote-write network và TSDB disk có thể tăng gần hai lần so với một collector, dù backend dedup có thể giảm logical results. Khi tải tăng, kiểm `scrape_duration_seconds`, sample appended rate, cardinality, WAL/remote queue memory và disk budget.

### 32.4. Mất A không tạo gap trong toàn bộ hệ nếu B gửi thành công

Khi A chết, B vẫn remote write samples tới backend. Nếu backend có ingest/dedup đúng, global query vẫn có dữ liệu trong thời gian A down. Tuy nhiên A local TSDB vẫn có gap, và backend vẫn có thể lag nếu remote-write queues/network lỗi. **HA collection và HA storage là hai hợp đồng cần đo riêng**.


## 33. Phân tích Counter reset và sự lệch hai TSDB

Một Counter nguồn được một exporter phát ra theo lịch:

```text
Time           Exporter Counter      A scrape     B scrape
10:00:00              100               100          100
10:00:15              110               110          110
10:00:30              120               120          120
10:00:45              130               130          130
10:01:00              140            A stopped       140
10:01:15              150            A stopped       150
10:01:30              160            A stopped       160
10:01:45              170            A stopped       170
10:02:00              180               180          180
```

Đây là bảng lý tưởng hóa để tư duy; ngoài thực tế A/B scrape không đồng bộ từng giây.

### 33.1. A quan sát thấy gì sau hồi phục?

A có các samples trước 10:01 và sau 10:02; **không có các samples 140,150,160,170 tại timestamps trong outage**. Sample mới đầu tiên sau restart có thể bằng 180. Nếu chạy `rate(counter[5m])` trên A, PromQL dùng samples hiện có và extrapolation; nó có thể ước lượng tốc độ trung bình qua khoảng trống, nhưng **không khôi phục series timestamps bị mất**.

### 33.2. B quan sát thấy gì?

B có samples đều suốt outage. Vì vậy B có bằng chứng tốt hơn về thời điểm traffic tăng/giảm và có thể giúp alerts đánh giá chính xác hơn trong khoảng A ngừng. Đó là giá trị của hai independent scrapers.

### 33.3. Counter reset nguồn khác gap collector

Nếu exporter restart ở 10:01, B có thể thấy Counter giảm và `rate` xử lý reset trên B. A đang dừng nên có thể không quan sát được bước giảm; khi A quay lại Counter mới đã tăng vượt giá trị trước đó, reset có thể **bị che**. Đừng khẳng định `resets(...)=0` trên A chứng minh exporter không restart.

### 33.4. Không so bằng phép cộng hai TSDB

```promql
sum without (replica) (lab_http_requests_total)
```

Trên backend không dedup, biểu thức ấy cộng hai bản quan sát của **cùng Counter logical**, tạo double count. Với HA, muốn so old/new hãy query riêng A/B hoặc query layer có dedup; không tổng raw counters từ hai collectors.

## 34. Kiểm đầy đủ expected-target inventory

Trong lab, cả A và B dùng `static_configs` có hai endpoint Prometheus, nên khi A dừng, B tiếp tục có:

```promql
up{job="prometheus",instance="prometheus-a:9090"}
```

với value 0. Nhưng trong Kubernetes/service discovery động, target `prometheus-a` có thể **biến hoàn toàn khỏi kết quả discovery** sau Pod deletion. Khi đó:

```promql
up{job="prometheus"} == 0
```

có thể không có phần tử tương ứng A; engine **không thể phát alert từ một series không còn tồn tại**.

### 34.1. Kiểm expected count

Với hai endpoint cố định:

```promql
count(up{job="prometheus"})
```

Kỳ vọng hai series khi các targets vẫn discovered. Nếu số lượng giảm còn một, cần điều tra SD/target relabel, không chỉ xem `sum(up)==1` rồi tưởng “một chết, một sống”.

### 34.2. `absent` cần selector có danh tính ổn định

```promql
absent(up{job="prometheus",instance="prometheus-a:9090"})
```

Có ý nghĩa cho địa chỉ A **dự kiến cố định**. Nếu dùng tên Pod ephemeral và auto-scaling thường xuyên, alert absent có thể tạo false positives. Production nên có một inventory/heartbeat riêng theo logical replica slot hoặc monitoring từ bên ngoài.

### 34.3. Discovery cả hai bị mất

Nếu một bug relabel/drop loại cả A/B khỏi target list, hai Prometheus có thể còn chạy nhưng **không giám sát nhau**. Test cấu hình SD và số lượng targets sau deploy; không coi `prometheus_config_last_reload_successful=1` là bằng chứng SD trả đủ replicas.

## 35. Kiểm nhãn và cardinality của kiến trúc HA

| Nhãn | Phạm vi | Nên giữ? | Lưu ý |
|---|---|---|---|
| `cluster` | Cùng HA group | Có trên external labels | Cần ổn định để backend/AM định danh |
| `replica` | Prometheus A/B | Có trên outbound data; bỏ ở alert path | Đừng bỏ khi chưa biết backend dedup |
| `job` | Scrape config | Có trên local series | Phân loại demo-app/prometheus |
| `instance` | Target address | Có | Cần để nhận biết peer A/B |
| `service` | Ứng dụng checkout | Có | Business-level aggregation |
| `code` | Response code 200/500 | Có | Counter phân loại lỗi |
| `pod` | Workload instance khi chuyển Kubernetes | Tùy truy vấn | Không gộp Pod identity để làm HA replica label |
| `tenant` | Phân quyền query/storage | Có nếu hệ multi-tenant | Không làm mất trong remote-query join |

### 35.1. Cardinality khi nhân bản scrape

Hai Prometheus Server đọc cùng một target → mỗi TSDB local có xấp xỉ **cùng số raw series** (không phải local A tự gấp đôi). Nếu cả hai remote write vào backend mà **không dedup**, backend có thể lưu **hai bản của mỗi logical series** với `replica` khác nhau.

### 35.2. Churn khi restart A

Prometheus A restart **không tự tạo metric labelset mới** nếu scrape config và target labels không đổi. Nếu Pod name/instance label đổi do scheduler, local series identity mới xuất hiện và series cũ stale. So `job,instance,cluster,namespace` trước/sau để phân biệt restart process với relabel drift.

### 35.3. Theo dõi Head series

```promql
prometheus_tsdb_head_series
```

Đọc riêng A và B. Một đột biến cardinality trên chỉ B khi A dừng có thể báo cấu hình B scrape thêm targets hoặc job collision, **không phải hành vi HA chuẩn**. So cùng traffic/time/target set.

## 36. Alert về sức khỏe demo app khác alert về Prometheus peer

`LabHeartbeat` chỉ tồn tại/firing khi app phát `lab_heartbeat=1`. Nếu app chết và series stale, biểu thức:

```promql
lab_heartbeat{job="demo-app"} == 1
```

có thể **trả empty** và alert được resolved, chứ không báo app chết. Không dùng heartbeat-alive alert làm service-down monitor.

### 36.1. Rule app scrape failure (phần mở rộng)

Thêm vào nhóm rules nếu muốn kiểm một failure source khác:

```yaml
- alert: DemoAppScrapeDown
  expr: up{job="demo-app"} == 0
  for: 30s
  labels:
    severity: warning
  annotations:
    summary: "Demo app target {{ $labels.instance }} is unreachable"
```

Đây là **một rule entry** nằm dưới `groups[].rules` của `rules.yml`, không phải file YAML độc lập. Khi app ngừng phục vụ `/metrics` nhưng vẫn là static target, A/B có thể cùng phát alert; sau khi bỏ replica label trên alert path, Alertmanager sẽ xem là cùng logical alert.

### 36.2. Khi mất app khác mất Prometheus

- App chết: cả A và B `up{job="demo-app"}=0`; exporter không phát metrics.
- A chết: B `up{job="demo-app"}=1` và `up{job="prometheus",instance="prometheus-a:9090"}=0`.
- A/B chết: không có engine nào có thể đánh giá app-down/peer-down rules.
- Alertmanager chết: các Prometheus có thể firing, nhưng delivery path lỗi.

Các sự cố này cần **khác runbook** và bảo vệ bằng failure domains khác nhau.

## 37. Performance và khả năng chịu tải khi tăng replica

HA không miễn phí. Hai scrapers cùng gửi HTTP GET tới exporters, làm tăng query load trên endpoint `/metrics`; hai TSDB cùng ghi WAL, chunks/index và evaluate recording rules.

### 37.1. So baseline trước/sau thêm B

```promql
scrape_duration_seconds{job="demo-app"}
```

```promql
scrape_samples_scraped{job="demo-app"}
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
prometheus_tsdb_head_series
```

Các metrics cần xem riêng trên A/B. Tên hoặc labels nội bộ có thể khác giữa releases, nên kiểm `HELP/TYPE` ở endpoints thật, không giả định mỗi metric tồn tại trên mọi binary.

### 37.2. Các giới hạn cần test

- `scrape_interval` phải lớn hơn ngân sách `scrape_timeout`.
- Exporter CPU/bandwidth đủ cho hai concurrent scrapes.
- Sample body size và cardinality nằm trong giới hạn.
- Disk IOPS/retention đáp ứng hai writers trên volumes độc lập.
- Rule evaluation duration không vượt lịch group.
- Remote-write queues đủ capacity, không tăng shards mù quáng khi backend từ chối.
- Recording output không làm tăng cardinality vì giữ labels không cần thiết.

### 37.3. Dấu hiệu khi thêm B gây tác dụng ngược

Nếu exporter bị quá tải, cả A/B có thể đồng thời `up=0`; HA đã làm source thành điểm nghẽn. Có thể tăng khả năng exporter/giảm số metric/điều chỉnh intervals với SLO cho phép, không nhất thiết chỉ tăng resources cho Prometheus.

## 38. Bảo vệ endpoint và dữ liệu của lab

Ví dụ Compose bind API về `127.0.0.1` để tránh expose HTTP endpoints ra mạng ngoài. Với hai VM thật:

1. Dùng HTTPS/TLS hoặc reverse proxy auth phù hợp chính sách.
2. Giới hạn source IPs cho exporter, Prometheus query API và Alertmanager.
3. Không bật `--web.enable-admin-api` nếu không cần; admin APIs có thể thay TSDB data.
4. Cất remote-write/Alertmanager tokens trong secret store; không đặt trong Git/URL query string.
5. Chặn egress không cần thiết từ lab webhook.
6. Định danh cluster/replica không chứa secrets.
7. Không ghi toàn payload Alertmanager vào public logs.
8. Dùng RBAC cho Grafana, query federation và external monitors.

### 38.1. Lab ports không phải production recommendation

`19090/29090/19093` là host ports tùy chọn để tránh xung đột với dịch vụ khác. Production không cần dùng các port này; cần quản lý namespace/network policy và service discovery riêng.

### 38.2. Quản lý fault injection

Mỗi lần stop/start phải có người chịu trách nhiệm, timestamp, phạm vi chính xác và đường phục hồi. Không thử `docker compose down -v` khi chưa có backup: cờ `-v` **xóa named volumes** và phá dữ liệu local dùng để chứng minh outage.

## 39. Ma trận lỗi và bằng chứng dự kiến

| Sự cố | A/B scrape app | Peer-down alert | App-down alert | Ai còn gửi notification? |
|---|---|---|---|---|
| Bình thường | Cả A và B | Không | Không | Hai senders, AM dedup logical alerts |
| A dừng | Chỉ B | B thấy A down | Không | B qua AM |
| B dừng | Chỉ A | A thấy B down | Không | A qua AM |
| App dừng | Không bên nào scrape app thành công | Không | Cả A/B nếu rule có | A/B qua AM |
| Alertmanager dừng | A/B có thể vẫn scrape | Rule vẫn evaluate | Rule vẫn evaluate | **Không delivery qua AM** |
| A và B dừng | Không | **Không engine nào evaluate** | Không engine nào evaluate | External monitor cần làm việc |
| Docker host mất | Tất cả containers dừng | Không | Không | Không, nếu AM cũng cùng host |
| A VM mất, B/AM ở hosts khác | B tiếp tục | B có thể firing | Không | B tới AM ngoài A |
| B mất đường tới app, A bình thường | Chỉ A scrape thành công | Không nếu B vẫn reachable | B có thể thấy app-down riêng | A/B alerts có thể khác, điều tra network partition |

**Phân biệt lỗi host với lỗi network partition:** B không scrape được A có thể do firewall/DNS/TLS, không nhất thiết process A chết. Cảnh báo `up=0` đo **khả năng scrape từ nơi đang quan sát**, không khẳng định nguyên nhân vật lý.


## 40. Runbook A — B không phát hiện khi A dừng

**Triệu chứng:** `docker compose stop prometheus-a` đã chạy, nhưng ở B không thấy `PrometheusReplicaEndpointDown` firing.

### 40.1. Cây kiểm tra

```text
Prometheus B /-/ready còn OK?
  ├── Không → B bị lỗi, kiểm startup/TSDB/config/network
  └── Có
      ├── up{job="prometheus",instance="prometheus-a:9090"} = 0?
      │   ├── Có → kiểm rule load, pending, for, eval interval
      │   └── Không
      │       ├── up=1 → A có thực sự dừng? Proxy/endpoint thay thế?
      │       └── empty → target bị mất từ discovery, selector/job sai
      └── Rule firing nhưng không notification → Runbook C
```

### 40.2. Query đầu tiên

```promql
up{job="prometheus"}
```

```promql
count by (job) (up)
```

Nếu chỉ có `up` cho B, xem `prometheus-b.yml`: B có scrape target A không, DNS trong Docker network có đúng không, có regex `relabel_configs` loại A không?

### 40.3. Rule status

```bash
curl -fsS http://127.0.0.1:29090/api/v1/rules
curl -fsS http://127.0.0.1:29090/api/v1/alerts
docker compose logs --tail=100 prometheus-b
```

Kiểm group `lab-ha` loaded, rule expression valid, `lastError/health`, `for` và pending/firing. Nếu A chỉ dừng quá ngắn, `for:30s` chưa đủ; đó là behavior đúng.

### 40.4. Cân nhắc network partition

`up(A)=0` từ B có nghĩa B không scrape được A. A có thể vẫn chạy nhưng network B→A bị cắt. Kiểm từ một external monitor khác để phân biệt **process failure** với **network isolation** trước khi reboot máy thật.

### 40.5. Điều kiện đóng

B Ready, B scrape được app và self, B có expected A target, A down được biểu diễn `up=0`, alert đủ `for` và Alertmanager có event đúng nhãn `instance`.

## 41. Runbook B — B còn sống nhưng business samples mất

**Triệu chứng:** B `Ready`, `up{job="prometheus",instance="prometheus-b:9090"}=1` nhưng `lab_http_requests_total` không cập nhật.

### 41.1. Kiểm ba tín hiệu độc lập

```promql
up{job="demo-app"}
```

```promql
time() - timestamp(lab_heartbeat{job="demo-app"})
```

```promql
count_over_time(lab_heartbeat{job="demo-app"}[5m])
```

- `up=0`: scrape request từ B thất bại; kiểm DNS/app/protocol/timeout.
- `up=1` nhưng heartbeat absent: exporter HTTP 200 có thể không phát family hoặc bị metric relabel drop.
- Heartbeat fresh nhưng Counter không tăng: có thể **không có business traffic**; phải phát synthetic requests rồi kiểm source raw.
- Counter tăng ở exporter nhưng B không thấy: kiểm scrape timestamp, schema labels, job name, sample limits, metric relabeling.
- `rate` empty nhưng raw Counter fresh: cửa sổ có thể chỉ một sample, hoặc metric đổi name/labelset.

### 41.2. So HTTP source và TSDB

```bash
curl -fsS http://127.0.0.1:18080/metrics
curl --silent --show-error --get \
  http://127.0.0.1:29090/api/v1/query \
  --data-urlencode 'query=lab_http_requests_total{job="demo-app"}'
```

Nếu source đúng nhưng B empty, kiểm `/targets` và Prometheus logs; đừng sửa Grafana trước khi local API đã đúng.

### 41.3. Không dùng heartbeat constant làm bằng chứng ứng dụng có traffic

`lab_heartbeat=1` chứng minh exporter có sample và trả heartbeat; nó không chứng minh checkout requests được xử lý đúng. Test thêm `/ok`, `/fail` và Counter increments theo số requests synthetic.

### 41.4. Điều kiện đóng

B giữ samples mới, labels `service,code` đúng, HTTP source/TSDB gần đồng bộ theo cadence, recording rule rate có output hợp lệ khi có đủ samples, alert path B còn hoạt động.

## 42. Runbook C — Prometheus firing nhưng Alertmanager/webhook không nhận

**Triệu chứng:** `ALERTS{alertstate="firing"}` trên B có alert, nhưng không thấy notification trong webhook logs.

### 42.1. Kiểm Alertmanager discovery

```bash
curl -fsS http://127.0.0.1:29090/api/v1/alertmanagers
curl -fsS http://127.0.0.1:19093/-/ready
curl -fsS http://127.0.0.1:19093/api/v2/alerts
docker compose logs --tail=100 alertmanager
docker compose logs --tail=100 webhook
```

- Alert firing chỉ tại Prometheus: kiểm `alertmanagers` target, API v2, DNS, HTTP/TLS/auth.
- Alert có ở Alertmanager: kiểm route/grouping, group wait, receiver/webhook URL.
- Webhook HTTP lỗi: kiểm app container `webhook`, port 8081 và JSON handler.
- Webhook nhận nhưng downstream không thấy: nếu tích hợp thêm email/PagerDuty, kiểm provider riêng.

### 42.2. Vì sao có thể chưa thấy webhook ngay?

Với `group_wait:5s` và `group_interval:30s`, notification có thể đến **sau** khi alert firing. Retry cũng có thể sinh nhiều POST. Nếu một alert resolved trước `group_wait` và không bao giờ gửi firing notification, đây có thể là behavior của Alertmanager grouping, không chứng minh kết nối bị mất.

### 42.3. Kiểm labels trước/sau alert relabeling

Trong B local `ALERTS`, `replica` external label có thể không xuất hiện. Trong Alertmanager, label `cluster=training-ha` được gắn outbound, `replica` phải không có nếu relabel hoạt động. Nếu `replica` còn, kiểm vị trí `alert_relabel_configs` và source binary/config effective.

### 42.4. Điều kiện đóng

`firing` ở B → cùng logical alert trong Alertmanager → POST webhook xử lý HTTP 200; resolved notification theo `send_resolved` nếu test có đủ thời gian; không lộ secrets trong logs.

## 43. Runbook D — xuất hiện hai thông báo `LabHeartbeat`

**Triệu chứng:** khi cả A/B khỏe, webhook nhận duplicate notifications tương tự nhau và Alertmanager API có hai alerts chỉ khác `replica`.

### 43.1. Kiểm alert identity

```text
Alert A: {alertname=LabHeartbeat,cluster=training-ha,replica=a,...}
Alert B: {alertname=LabHeartbeat,cluster=training-ha,replica=b,...}
```

Nếu nhận đúng hai labelsets như trên, rule `alert_relabel_configs` có thể chưa được nạp/đặt sai vị trí. Sửa:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
```

Đây là **snippet lược bỏ `alertmanagers`**, không phải toàn bộ valid config; giữ phần `alertmanagers` từ mục 9/10.

### 43.2. Tránh chữa sai tầng

- Không xóa `external_labels.replica` khỏi **remote write** chỉ để Alertmanager ngừng trùng.
- Không dùng `sum without(replica)` trong PromQL, vì không ảnh hưởng Alertmanager alert identity.
- Không tắt rule trên B: mất khả năng cảnh báo khi A chết.
- Không gộp bằng cách xóa `instance/service/cluster` nếu sẽ làm hai alerts **khác nghiệp vụ** trùng identity.

### 43.3. Khi labels giống nhau nhưng logs vẫn nhiều dòng

Một logical alert có thể được thông báo nhiều lần do **repeat_interval**, status transitions, group updates hoặc network retry. Kiểm timestamps, `groupKey`, alert labels, `status` và Alertmanager log để xác định có đúng duplicate paging hay chỉ notification lifecycle.

### 43.4. Điều kiện đóng

Alertmanager có một logical `LabHeartbeat` identity, B tiếp tục gửi khi A down, không double page trong cùng state, replica label vẫn được giữ đúng ở remote storage nếu dùng.

## 44. Runbook E — A khởi động lại nhưng dữ liệu lịch sử không khớp B

**Triệu chứng:** A đã Ready, nhưng `count_over_time` trên A thấp hơn B cho cửa sổ bao gồm outage; dashboard nhìn như “A đã mất dữ liệu”.

### 44.1. Đây có thể là kết quả đúng

A dừng nên không có scrapes trong khoảng ấy. A không đọc TSDB B khi restart. Counter nguồn có thể nhảy đến value hiện tại; không làm phát sinh các raw samples tương ứng mỗi lần B scrape trước đó.

### 44.2. Kiểm riêng source reset và collector downtime

- So `lab_process_start_time_seconds` trước/sau; nếu app restart, Counter reset là một diễn biến riêng.
- Xem A/B `up{job="demo-app"}` lịch sử nếu có.
- Query `count_over_time(lab_heartbeat[window])` tại cùng E.
- Kiểm `time()-timestamp(lab_heartbeat)` tại hiện tại, không chỉ giá trị heartbeat.
- Nếu A TSDB **không ghi sample nào cả sau restart**, kiểm mount/permissions/config.
- Nếu A data directory bị thay đổi/volume mới, xác minh named volume mapping.
- Nếu query historical range đã ngoài retention, không kết luận từ missing data ở quá khứ.

### 44.3. Khi cần lịch sử truy vấn liên tục

Dùng một external query layer hoặc remote storage có HA support để đọc dữ liệu B trong gap A, chứ không ép A tự backfill những timestamp đã không scrape. Nếu cần **không mất dữ liệu mới khi cả A/B dừng**, phải thiết kế nguồn buffer hoặc monitoring khác, không thể giải bằng bản thân hai collectors.

### 44.4. Điều kiện đóng

A và B đều Ready, cả hai scrape mới bình thường; gap cũ của A được giải thích và lưu bằng chứng, query backend chung có data như SLA (nếu triển khai); không có TSDB corruption hoặc duplicate ingestion.

## 45. Runbook F — alert peer-down false positive khi network partition

**Triệu chứng:** B `up(A)=0` nhưng A vẫn hoạt động và exporter vẫn trả data theo quan sát của nơi khác.

### 45.1. Điều kiện có thể xảy ra

- DNS của B không resolve tên A.
- Firewall/network policy chặn đường B→A.
- TLS/credentials expired chỉ ở B.
- Reverse proxy của A unreachable, process A vẫn chạy.
- B scrape timeout vì congestion trong khi người dùng vẫn query A.
- Target A có hostname/port đổi và B chưa reload.

### 45.2. Kiểm từ nhiều vantage points

1. Query A từ host C độc lập.
2. Kiểm B scrape target A error message.
3. Kiểm Docker network/host firewall trong lab.
4. Kiểm Prometheus config effective, expected instance labels.
5. Kiểm metric data freshness trên A nếu API vẫn truy cập được.
6. Xác định outage là **monitoring connectivity** hay **service process**.

### 45.3. Chính sách alert

Tên `PrometheusReplicaEndpointDown` nên được hiểu là **endpoint không scrape được**. Annotation có thể ghi “unreachable from peer”, tránh khẳng định server crash trước khi có external evidence. Trong production, có thể tách alert `PrometheusProcessDown` từ independent external probe và alert network path từ peer.

### 45.4. Điều kiện đóng

Đã xác định DNS/firewall/TLS/process nguyên nhân, kết nối peer scrape phục hồi, alerts resolved, không thay đổi labels làm mất expected inventory.

## 46. Cleanup và giữ bằng chứng sau lab

Khi đã ghi đủ evidence, dừng lab:

```bash
docker compose down
```

Theo behavior Docker Compose, lệnh này dừng và xóa containers/network được Compose quản lý nhưng **không xóa named volumes** theo mặc định. Vì vậy TSDB A/B có thể còn để kiểm lại sau; kiểm cụ thể volume policy của môi trường.

### 46.1. Không tự động dùng `down -v`

```text
docker compose down -v
```

Lệnh được **trích ra để cảnh báo**, không phải bước thực thi mặc định: `-v` xóa các named volumes được khai báo, bao gồm TSDB lịch sử trong lab. Chỉ dùng khi đã có phê duyệt cleanup/data retention, bảo đảm không có evidence cần giữ và chắc chắn đúng Compose project.

### 46.2. Evidence cần giữ

- Config SHA/digest của `compose.yaml`, Prom A/B, rules, Alertmanager.
- Image tags/digests và versions của promtool.
- Timestamps T0/T1/T2/T3/T4/T_recover.
- Query outputs A/B trước, trong và sau outage.
- Alertmanager alert labels, webhook notification records.
- Counter source increments và sample freshness.
- Kết quả `promtool test rules` nếu đã chạy.
- Kết luận về outage TSDB A vs TSDB B.
- Các lỗi đã biết, rollback/cleanup owner.

### 46.3. Không để webhook lab chạy không giới hạn

Nếu container logs chứa internal hostnames/labels, giới hạn retention hoặc xóa theo chính sách lab sau khi đã lưu evidence cần thiết. Không công khai raw logs trong kho mã nguồn.


## 47. Bài tập mở rộng và đáp án định hướng

### 47.1. Bài A — thay `up==0` bằng expected-inventory check

**Yêu cầu:** trong production service discovery, target A có thể biến mất khỏi `up` khi Pod bị xóa. Thiết kế cách phát hiện thiếu một logical replica slot.

**Định hướng:** dùng một expected-inventory metric từ nguồn độc lập, ví dụ `prometheus_expected_replica{cluster="prod",replica="a"} 1`, với heartbeat/blackbox source nhìn thấy mỗi replica. Query phải ghép trên `cluster,replica` đúng labels của inventory. Nếu inventory và `up` từ cùng một Prometheus chết, vẫn cần external monitor để kiểm khi cả hai down.

**Không nên:** pin `absent(up{instance="prometheus-pod-uuid-old"})` nếu Pod name thay thường xuyên; cách ấy tạo false positives khi rollout.

### 47.2. Bài B — thử nhận ra khi Alertmanager mất nhưng rule vẫn firing

**Yêu cầu:** dừng riêng Alertmanager lab, không dừng A/B. Quan sát.

**Kỳ vọng:** A/B tiếp tục scrape và evaluate `LabHeartbeat`, `ALERTS` vẫn có thể firing; notification không tới webhook qua AM. Khi khôi phục AM, kiểm kết nối và retry theo policy.

**Ý nghĩa:** HA của rule evaluation không đồng nghĩa HA của notification delivery. Production phải triển khai AM trên failure domain độc lập hoặc HA AM cluster.

### 47.3. Bài C — thử dedup sai bằng một bản sao labels

**Yêu cầu:** tạo hai mẫu logical metric cùng Counter events có nhãn `replica=a` và `replica=b` trong một backend thử nghiệm, rồi query `sum without(replica)`.

**Đáp án:** nếu values/rates đều tương ứng cùng events, phép sum sẽ gần nhân đôi. Cần dedup theo HA group/replica ở receiver/query layer, không aggregate như hai independent workloads.

### 47.4. Bài D — so tỷ lệ 5xx từ A/B

Tạo 90 requests qua `/ok` và 10 qua `/fail` từ khi app mới khởi chạy; tính raw cumulative error ratio 10/100=10%. Sau nhiều scrapes, query:

```promql
sum by (service) (
  rate(lab_http_requests_total{code="500"}[2m])
)
/
sum by (service) (
  rate(lab_http_requests_total[2m])
)
```

**Câu hỏi:** tại sao có thể không đúng chính xác 10% ở mọi evaluation time?

**Đáp án:** rate chỉ nhìn cửa sổ 2m, có thể chứa một phần traffic, scrape A/B lệch, Counter reset nếu app restart và extrapolation. Nếu trong range không có requests mới, denominator rate=0 và tỷ lệ undefined. Không dùng 10% cumulative làm expected cho mọi window rate.

### 47.5. Bài E — peer down nhưng source vẫn khỏe

Ngắt riêng network B→A trong một sandbox được kiểm soát, giữ A process chạy. Kiểm:

- B thấy `up(A)=0`.
- A vẫn query được từ host C.
- B vẫn scrape app.
- Alert `PrometheusReplicaEndpointDown` chỉ chứng minh endpoint không reachable từ B.
- External monitor xác nhận A process vẫn hoạt động.

**Đáp án:** đây là network partition/viewpoint issue, không nên ghi root cause “A crashed” khi chưa có evidence.

### 47.6. Bài F — một replica thiếu recording output

Giả sử A có recording metric `service:lab_http_requests:rate2m`, B không có vì rule config drift. Hãy kiểm:

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

và rule inventory qua API `/api/v1/rules` trên từng instance.

**Đáp án:** dùng Git commit/config digest + API `/api/v1/status/config` để xác định rule file khác nhau, không tạo query `or vector(0)` làm giả B có data. Sửa config/rule load và kiểm output labels/timestamps.

### 47.7. Bài G — chuyển lab một-host thành mất host thật

Thiết kế một diagram và bảng các component:

```text
A VM: Prometheus A + PV A
B VM: Prometheus B + PV B
C VM/managed: exporter + Alertmanager + external probe
Query tier: global query hoặc switchable datasource
```

**Đáp án:** cấu hình target DNS qua mạng thật, mỗi PV riêng, AM/monitor ngoài host được thử tắt, có control path để tắt/khôi phục VM A. Nếu cả A/B cùng trên một hypervisor host, bài chưa đạt HA failure domain thực.

### 47.8. Bài H — xác minh không có backfill A

Sau khi A đã dừng trong một số scrape intervals, restart A rồi query:

```promql
count_over_time(lab_heartbeat{job="demo-app"}[10m])
```

với cùng timestamp trên A và B, sau đó dùng `query_range` ở cùng thời gian.

**Đáp án:** B thường có nhiều samples hơn A trong outage window; `query_range` có thể hiển thị points do lookback selection của các mẫu cũ, không đủ chứng minh A từng scrape mỗi step. A không tự copy TSDB B.

## 48. Câu hỏi tự kiểm tra và đáp án ngắn

1. **Hai Prometheus HA có master/standby mặc định không?** Không, cả hai scrape/rule-evaluate chủ động.
2. **Có nên dùng cùng một TSDB volume cho A/B?** Không; local TSDB không dành cho multi-writer.
3. **Hai replicas có mặc định copy WAL của nhau không?** Không.
4. **Vì sao một host Docker không chịu được host outage?** Hai containers cùng failure domain.
5. **`external_labels.replica` giúp gì?** Phân biệt nguồn outbound/HA grouping ở backend.
6. **`external_labels` có luôn xuất hiện trong local `up` không?** Không.
7. **Vì sao bỏ replica label trước Alertmanager?** Để hai nguồn cùng logical alert identity.
8. **Có nên bỏ replica label trước remote write?** Không mặc định; xem backend HA dedup contract.
9. **Alert relabel configs đặt ở đâu?** Bên dưới `alerting`.
10. **Hai Prometheus gửi cùng `LabHeartbeat` có mặc định hai logical alerts không?** Chỉ khi identities khác; relabel giúp đồng nhất.
11. **`group_by` trong Alertmanager có tự loại replica identity không?** Không.
12. **`LabHeartbeat` firing khi app khỏe có dùng làm service-down alert không?** Không.
13. **Rule nào phát hiện A không reachable từ B trong lab?** `up{job="prometheus",instance="prometheus-a:9090"}==0`.
14. **Rule `up==0` có phát hiện target đã biến khỏi discovery không?** Không đảm bảo.
15. **Nếu A chết thì A có tự page được không?** Không.
16. **B có thể page khi A chết không?** Có, nếu B và AM/notification path còn hoạt động.
17. **Nếu A và B cùng chết, peer-down rules có còn evaluate?** Không.
18. **Cần gì để phát hiện cả hai chết?** Monitor nằm ngoài failure domain A/B.
19. **`for:30s` tính từ lúc nào?** Khi expression được đánh giá đúng liên tục, không nhất thiết đúng lúc container stop.
20. **Alertmanager `group_wait` ảnh hưởng gì?** Trì hoãn notification group ban đầu.
21. **`firing` trong Prometheus có chứng minh webhook nhận không?** Không.
22. **API nào xem alerts của Prometheus?** `/api/v1/alerts`.
23. **API nào xem alerts đã nhận ở Alertmanager?** `/api/v2/alerts`.
24. **Webhook lab nhận bằng phương thức gì?** HTTP POST JSON.
25. **Nếu exporter metrics HTTP 200 nhưng Prometheus `up=0` có thể vì sao?** Format/Content-Type/parse/sample errors.
26. **Counter tăng do `/metrics` scrape có đúng business events không?** Không trong thiết kế app này.
27. **`/ok` và `/fail` làm gì?** Tăng Counter 200 và 500 tương ứng.
28. **Thêm B có nên làm source request Counter tự tăng?** Không, exporter không tính scrape vào business Counter.
29. **Vì sao samples A/B lệch vài giây?** Scrape schedules và jitter khác nhau.
30. **`time()-timestamp(heartbeat)` đo gì?** Tuổi mẫu hiện được chọn.
31. **`count_over_time` đếm requests không?** Không, đếm samples.
32. **`query_range` points có bằng scrape samples không?** Không, đó là evaluation steps.
33. **B thu mẫu mới khi A dừng có tự lấp TSDB A?** Không.
34. **A sau restart đọc data từ đâu?** Local A TSDB/WAL, rồi scrape nguồn.
35. **Một Counter nhảy sau downtime có phải backfill timestamps không?** Không.
36. **`rate` có thể ước lượng qua gap không?** Có khi đủ samples, không reconstruct raw timeline.
37. **Nếu không có requests, error ratio 0/0 là 0%?** Không, undefined/NaN.
38. **Nếu app restart thì hai Prometheus cùng có thể thấy gì?** Counter reset và process start timestamp đổi.
39. **`promtool test rules` có tự dừng Docker không?** Không, nó test synthetic fixtures.
40. **Vì sao test labels cùng lúc với values?** Mất `cluster/namespace` có thể làm gộp nhầm alerts/data.
41. **Grafana datasource A tự sang B khi A down?** Không nếu chưa cấu hình failover.
42. **Một LB có đồng bộ lịch sử TSDB không?** Không, chỉ route query.
43. **Thanos Query hoặc backend global giải bài toán nào?** Query merge/dedup/failover theo kiến trúc được hỗ trợ.
44. **`sum without(replica)` có dedup HA data không?** Không, nó cộng và có thể double count.
45. **Alertmanager HA có thể tự evaluate PromQL khi cả A/B chết không?** Không.
46. **Một VM A mất nhưng B trên cùng hypervisor host có độc lập không?** Chưa chắc.
47. **Có thể gọi một `up(A)=0` từ B là bằng chứng A process crashed?** Không, có thể là network partition.
48. **Có nên dùng `docker compose down -v` làm cleanup mặc định?** Không, nó xóa named volumes/data.
49. **Cần giữ evidence gì?** Timestamps, configs, queries A/B, alerts, webhook logs và kết quả restore.
50. **Nghiệm thu một-replica failure cần gì?** B giữ scrape/data/rules, alert path hoạt động, A gap được giải thích và recovery được xác minh.


## 49. Checklist nghiệm thu lab và production readiness

| Hạng mục | PASS khi |
|---|---|
| Phạm vi | Thí nghiệm được xác nhận chỉ trên lab |
| Docker Compose | `docker compose config` hợp lệ và services khởi động |
| Config A/B | Scrape/rules giống nhau, external `replica` khác |
| TSDB | A/B dùng named volumes độc lập |
| Exporter | `/metrics` xuất Counter 200/500 + heartbeat + start time |
| HTTP header | Prometheus text exposition có Content-Type phù hợp |
| Self scrape | `up` của mỗi replica tự quan sát bằng 1 |
| Peer scrape | Mỗi replica có hai targets A/B trong inventory |
| App scrape | A và B cùng thấy `up{job="demo-app"}=1` ở baseline |
| Counter semantics | `/ok` và `/fail` tăng đúng counters |
| Scrape không làm giả traffic | `/metrics` không tăng business request counters |
| Recording rule | `service:lab_http_requests:rate2m` có output khi đủ samples |
| PromQL rate | `rate` trước `sum`, errors/total đúng population |
| Rule test | `promtool test rules` kiểm pending→firing→resolved theo timeline |
| Baseline labels | `job,instance,service,code` đúng |
| External labels | `cluster=training-ha`, `replica=a/b` đúng outbound |
| Alert relabel | Chỉ bỏ `replica` trên alert path |
| Alertmanager API | Prometheus gửi alerts bằng v2 |
| AM logical dedup | `LabHeartbeat` là một logical identity |
| Webhook | Nhận notification POST và log có alert/status |
| Before fault | A và B đều ready, targets khỏe và có samples |
| Fault A | Dừng đúng `prometheus-a`, không dừng app/AM/B |
| Detection B | B query `up(A)=0` và `up(B)=1` |
| Alert B | Peer-down alert trên B firing sau `for` |
| Delivery | AM nhận alert và webhook nhận notification |
| Business data | B tiếp tục có samples mới trong outage của A |
| Freshness | `time()-timestamp(heartbeat)` ở B còn mới |
| Sample count | B có observations trong outage window |
| Recovery A | A trở lại, B thấy `up(A)=1` |
| Resolved | Peer-down alert không còn firing; AM/webhook state phù hợp |
| TSDB gap | A có khoảng samples thiếu, không được gọi là tự backfill |
| Counter jump | Phân biệt giá trị mới với historical samples đã bị thiếu |
| Fault B | Kiểm thử ngược và phục hồi B thành công |
| Both-down limit | Giải thích external monitor cần thiết |
| Grafana | Biết datasource trỏ A không tự failover |
| Long-term data | Không nhầm `sum without(replica)` với dedup |
| Real host plan | Có VM/host A và B trên failure domains độc lập |
| External AM/monitor | Không nằm cùng host sẽ bị gây lỗi |
| Security | Management APIs chỉ reachable trong phạm vi được cấp |
| Retention | Evidence được lưu trước khi data ngoài retention |
| Cleanup | Không xóa named volumes trước khi nghiệm thu |
| Rollback | Có lệnh khôi phục A/B và owner chịu trách nhiệm |
| Báo cáo | Có timestamps, query outputs, logs, labels, PASS/FAIL |

### 49.1. Những điều kiện không thể đánh đổi

Dù tổng điểm rubric cao, lab **chưa đạt** nếu một trong các điều kiện sau không có:

- B không còn scrape app khi A dừng.
- Không có bằng chứng Alertmanager/webhook nhận alert khi B firing.
- A/B dùng chung một TSDB data directory read-write.
- Báo cáo khẳng định A được backfill từ B dù không có cơ chế replication.
- Kết luận “HA cấp máy” nhưng cả hai replicas và Alertmanager đều trên cùng một host.
- Đã làm fault injection production ngoài phạm vi phê duyệt.

### 49.2. Định nghĩa PASS của “mất một máy”

Với Docker Compose một-host, ghi **SIMULATED_REPLICA_FAILURE_PASS** khi bài đạt. Chỉ ghi **HOST_FAILURE_PASS** sau khi triển khai hai máy/failure domains riêng, external notification path và **thực hiện** controlled VM/host loss test thành công.

## 50. Mẫu biên bản bàn giao và thang đánh giá

### 50.1. Biên bản thí nghiệm

```text
PROJECT_ID: prometheus-two-replicas-failover
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
LESSON: hands-on-project-010
OWNER: <người thực hành>

ENVIRONMENT
  Docker Compose project: prometheus-ha-lab
  Failure domains: one Docker host / two independent VMs
  Prometheus A image: <tag/digest đã kiểm>
  Prometheus B image: <tag/digest đã kiểm>
  Alertmanager image: <tag/digest đã kiểm>
  Scrape interval: 15s
  Evaluation interval: 15s
  Alert for: 30s
  Storage A: independent named volume/PV
  Storage B: independent named volume/PV

BASELINE
  T0 (UTC): <timestamp>
  A ready: PASS / FAIL / NOT_RUN
  B ready: PASS / FAIL / NOT_RUN
  A→app up: 1 / 0 / ABSENT
  B→app up: 1 / 0 / ABSENT
  A→B up: 1 / 0 / ABSENT
  B→A up: 1 / 0 / ABSENT
  Counter source 200/500: <numbers>
  LabHeartbeat logical alerts in AM: <count>

FAULT_INJECTION_A
  Stop timestamp T1: <UTC>
  B observed up(A)=0 at: <UTC>
  B alert pending at: <UTC>
  B alert firing at: <UTC>
  AM accepted at: <UTC>
  Webhook notified at: <UTC>
  B sample freshness: <seconds>
  B sample count in window: <count>
  A endpoint reachable during outage: YES / NO
  Result: PASS / FAIL / NOT_RUN

RECOVERY_A
  Restart timestamp: <UTC>
  B observed up(A)=1 at: <UTC>
  Alert resolved: YES / NO / NOT_RUN
  A count_over_time after recovery: <count>
  B count_over_time same E/window: <count>
  A local sample gap explained: YES / NO
  Result: PASS / FAIL / NOT_RUN

FAULT_INJECTION_B
  A observed up(B)=0: YES / NO / NOT_RUN
  Alert route works: YES / NO / NOT_RUN
  B recovered: YES / NO / NOT_RUN

LIMITATIONS
  Host-loss actually tested: YES / NO
  External monitor outside A/B: YES / NO
  Alertmanager HA: YES / NO
  Global query failover: YES / NO
  Remote backend HA dedup: YES / NO

FINAL
  Status: PASS / FAIL / INCOMPLETE
  Scope: REPLICA_PROCESS_FAILURE / REAL_HOST_FAILURE
  Blockers: <ghi cụ thể hoặc NONE>
  Evidence: <URLs hoặc paths redacted>
  Cleanup confirmed: YES / NO
  Reviewers: <SRE / Observability team>
```

**Không tự điền PASS nếu học viên chưa chạy lệnh thực tế.** Bài Markdown chỉ chứa hướng dẫn và kịch bản mẫu, không tự chạy Docker, không tạo các file lab ngoài Markdown đã giao.

### 50.2. Rubric gợi ý 100 điểm

| Nhóm | Điểm tối đa | Cần chứng minh |
|---|---:|---|
| Kiến trúc, config, storage tách biệt | 15 | A/B và failure domains được giải thích |
| Baseline scrape + metrics | 15 | `up`, Counter, freshness, labels |
| Lỗi A và dữ liệu B | 20 | B tiếp tục scrape/samples, A down |
| Peer-down alert và AM/webhook | 20 | pending/firing/delivery/dedup |
| Recovery A và gap TSDB | 10 | Khôi phục, resolved, so samples |
| Thử B và kịch bản cả hai chết | 5 | Đối xứng và external monitoring |
| Thiết kế hai host/query HA | 10 | Tách failure domains, AM và query path |
| Bằng chứng, cleanup và bảo mật | 5 | Report, no secrets, rollback |
| **Tổng** | **100** | |

Một khóa học có thể chọn ngưỡng **≥85 điểm và qua mọi critical gates** để công nhận đạt; đây là **đề xuất chấm bài**, không phải tiêu chuẩn chính thức của Prometheus.

### 50.3. Kết luận theo mức độ hoàn thành

- **Demo complete:** Hai containers scrape cùng exporter, dừng A thì B tiếp tục chạy.
- **Observability complete:** Có query freshness/sample-count, alert pending/firing và webhook proof.
- **HA design complete:** Có thiết kế remote query/AM/external monitor và phân tích failure domains.
- **Host-loss verified:** Đã thực sự thử mất VM/host A riêng biệt và B/AM/monitor ở ngoài failure domain vẫn hoạt động.

**Không gộp các mức này thành một câu “đã có HA” mà bỏ qua điều kiện triển khai thật.**

## 51. Tài liệu tham khảo và phần tổng kết

Các tài liệu dưới đây giúp học viên đối chiếu cấu hình với phiên bản đang dùng. Một số trang chính thức dùng `latest`; khi triển khai production cần kiểm hướng dẫn cho đúng binary tag/receiver version.

- [Prometheus — FAQ: High availability](https://prometheus.io/docs/introduction/faq/#can-prometheus-be-made-highly-available): lý do chạy các Prometheus instances giống nhau và gửi alerts tới Alertmanager.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `external_labels`, `alert_relabel_configs`, `alertmanagers` và static/service discovery.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, alert labels và trạng thái pending/firing.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups và output labelsets.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `alert_rule_test`, input samples và expected annotations.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules` và `test rules`.
- [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback, staleness.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `count_over_time`, `timestamp` và `absent`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query/query_range, targets, rules và alertmanager discovery.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB local, WAL, retention và persistence.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): queue, WAL, reliability và memory considerations.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): khi mở rộng project sang latency/p95 SLO.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, inhibition, routing và dedup.
- [Prometheus — Alertmanager HA](https://prometheus.io/docs/alerting/latest/alertmanager/#high-availability): triển khai Alertmanager cluster và gửi alerts tới các peers.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): bảo vệ HTTP/admin/remote endpoints.
- [Thanos — Query component](https://thanos.io/tip/components/query.md/): query aggregation/dedup khi dùng hệ Thanos.
- [Docker Compose — Overview](https://docs.docker.com/compose/): chạy ứng dụng nhiều services bằng Compose.
- [Docker Compose — down command](https://docs.docker.com/reference/cli/docker/compose/down/): sự khác biệt giữa `down` và `down -v` về named volumes.

**Kết luận cuối:** hai Prometheus Server độc lập cung cấp **dư thừa thu thập metrics và đánh giá rules** khi một replica dừng, nhưng **không tự mirror local TSDB**, **không tự làm Grafana datasource failover**, và **không thể tự báo khi cả hai đều chết**. Để chứng minh HA đúng mục tiêu, phải đối chiếu cả **(1) `up`/target inventory, (2) sample freshness và sample-count thực, (3) alert pending/firing + Alertmanager + webhook delivery, (4) khoảng dữ liệu thiếu trong TSDB của replica bị dừng, (5) recovery và failure domains độc lập**. Docker Compose một-host là bài thực hành replica failure; HA cấp máy yêu cầu hai host/VM riêng với exporter, Alertmanager và external monitor ở ngoài host được gây lỗi.
