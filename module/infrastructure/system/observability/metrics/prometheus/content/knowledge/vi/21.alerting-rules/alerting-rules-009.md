# Cấu hình gửi tới Alertmanager và kiểm tra đường đi đầu cuối

Một cảnh báo xuất hiện ở trạng thái **Firing** trên giao diện Prometheus nhưng không có tin nhắn nào đến nhóm trực vận hành. Không nhất thiết quy tắc PromQL sai: Prometheus có thể chưa tìm được Alertmanager, không kết nối được qua TLS, Alertmanager đang gom nhóm chờ `group_wait`, alert bị silence/inhibition, route chuyển tới receiver khác, hoặc webhook thất bại. Chỉ quan sát kết quả của `expr` chưa thể kết luận đường gửi cảnh báo hoạt động.

Bài thuộc chương **Quy tắc cảnh báo** trong module `OBSERVABILITY_METRICS_PROMETHEUS`, gắn với việc vận hành Prometheus từ mô hình chuỗi thời gian, scrape, discovery và relabeling đến PromQL, recording/alerting rules, TSDB, Grafana và vấn đề hiệu năng/cardinality. Trọng tâm là **cấu hình Prometheus gửi alerts đến Alertmanager** và **kiểm tra toàn bộ đường đi từ điều kiện dữ liệu đến receiver nhận thông báo**, bao gồm cả lúc cảnh báo được giải quyết.

**Phân biệt trách nhiệm ngay từ đầu:** Prometheus **đánh giá biểu thức và quyết định Pending/Firing**; Alertmanager **nhận các alerts đã firing, định danh/deduplicate, group, route, silence/inhibit và gửi notifications**. Alertmanager không tự chạy PromQL để quyết định một dịch vụ đã lỗi hay chưa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích các chặng **metrics → rule evaluation → firing alert → Alertmanager API v2 → route → receiver**.
2. Phân biệt `alerting.alertmanagers` trong `prometheus.yml` với `route` và `receivers` trong `alertmanager.yml`.
3. Viết cấu hình tối thiểu để Prometheus gửi alerts qua API v2 và Alertmanager chuyển đến một **webhook receiver trong lab**.
4. Phân biệt Alert **Pending**, **Firing**, **Resolved** và các timer `for`, `group_wait`, `group_interval`, `repeat_interval`.
5. Dùng `promtool` và `amtool` để kiểm tra cấu hình trước khi nạp.
6. Xác minh từng chặng bằng `/api/v1/rules`, `/api/v1/alerts`, `/api/v1/alertmanagers`, `/api/v2/alerts` và log receiver.
7. Tự tạo alert kiểm thử an toàn trong môi trường lab, rồi kiểm tra **firing và resolved notification**.
8. Chẩn đoán trường hợp Prometheus firing nhưng Alertmanager không nhận, hoặc Alertmanager nhận nhưng không gửi.
9. Nhận biết ảnh hưởng của labelset, external labels, alert relabeling, silence/inhibition, HA, TLS và network.
10. Thiết kế checklist vận hành và các chỉ số giám sát **chính pipeline cảnh báo**.

## 2. Kiến trúc đường đi của alert

```mermaid
flowchart LR
    APP["Ứng dụng / exporter"] --> SCR["Prometheus scrape"]
    SCR --> TSDB["TSDB: time series"]
    TSDB --> EVAL["PromQL rule evaluation"]
    EVAL -->|Pending, chưa gửi| P["Prometheus Alerts UI"]
    EVAL -->|Firing| SEND["Notification queue / HTTP client"]
    SEND -->|POST API v2| AM["Alertmanager"]
    AM --> GROUP["Dedup, grouping, routing"]
    GROUP --> FILTER["Silences, inhibition, time intervals"]
    FILTER --> RCV["Receiver: webhook / email / paging"]
    RCV --> HUMAN["Người trực / hệ thống tiếp nhận"]
```

Các nguồn dữ liệu Prometheus có thể được thu qua `static_configs` hoặc service discovery rồi trải qua target/metric relabeling. Những bước đó quyết định **series có xuất hiện và mang labels nào**; labels sau đó có thể trở thành labels của cảnh báo. Vì vậy lỗi ở scrape/discovery đôi khi khiến rule **không có dữ liệu**, hoàn toàn không sinh alert để gửi.

| Thành phần | Trách nhiệm | Nơi cấu hình chính |
|---|---|---|
| Exporter / instrumentation | Công bố metric, labels, Counter/Gauge | Ứng dụng hoặc exporter |
| Prometheus scrape | Thu và lưu samples | `prometheus.yml` |
| Alerting rule | Xác định điều kiện, thời gian `for`, labels/annotations | `alerts.yml` trong `rule_files` |
| Prometheus alert delivery | Tìm Alertmanager và đẩy alerts qua HTTP | `alerting.alertmanagers` trong `prometheus.yml` |
| Alertmanager | Nhóm, định tuyến, hạn chế trùng và nhiễu | `alertmanager.yml` |
| Receiver | Nhận và xử lý thông báo | `receivers` và tích hợp downstream |

**Hai kênh HTTP khác nhau:** Prometheus thường gửi đến **Alertmanager API v2**, ví dụ `http://alertmanager:9093/api/v2/alerts`. Alertmanager sau đó gửi **webhook POST** đến endpoint riêng của receiver, ví dụ `http://webhook-listener:8080/alertmanager`. Không cấu hình URL receiver trực tiếp vào `alerting.alertmanagers` và không cấu hình URL Prometheus thành receiver thay cho Alertmanager.

## 3. Ba trạng thái vòng đời của một cảnh báo

Giả sử một rule:

```yaml
- alert: ExampleHighErrorRate
  expr: job:http_5xx:ratio5m{job="api"} > 0.05
  for: 2m
  labels:
    severity: warning
  annotations:
    summary: "HTTP 5xx ratio của job api vượt 5%"
```

| Trạng thái | Khi nào | Có gửi tới Alertmanager không? |
|---|---|---|
| **Inactive** | Biểu thức không tạo phần tử vượt điều kiện | **Không**, trừ việc giải quyết một alert đã firing trước đó |
| **Pending** | Biểu thức đang đúng, chưa đủ thời gian `for` liên tục | **Chưa gửi** alert firing |
| **Firing** | Điều kiện duy trì đủ `for` (hoặc rule không có `for`) | **Có**, Prometheus bắt đầu gửi/duy trì tới Alertmanager đã cấu hình |
| **Resolved** | Alert từng firing nhưng điều kiện không còn đúng hoặc kết thúc theo quy tắc | Prometheus cập nhật trạng thái; Alertmanager có thể phát thông báo resolved theo receiver và timing |

**Chú ý:** Alertmanager UI thường hiển thị alert **firing/active** đã nhận, không phải mọi rule đang Pending ở Prometheus. Nếu kiểm tra Alertmanager lúc rule còn Pending, danh sách rỗng là hành vi bình thường. Muốn debug, bắt đầu từ **Prometheus Alerts/Rules** để biết rule đã thực sự vào Firing chưa.

### 3.1. `for` không phải `group_wait`

- `for: 2m` thuộc **rule của Prometheus**: điều kiện phải tiếp tục đúng đủ thời gian để trở thành Firing.
- `group_wait: 30s` thuộc **route của Alertmanager**: Alertmanager giữ nhóm trong một khoảng để gom thêm alerts và cho inhibition hoạt động trước notification đầu tiên.
- `group_interval` thuộc **Alertmanager**: khoảng xem xét các thay đổi mới trong một nhóm đã gửi.
- `repeat_interval` thuộc **Alertmanager**: khoảng nhắc lại khi một nhóm không có thay đổi cần gửi và vẫn có alerts firing.

Nếu rule có `for: 2m` và route có `group_wait: 30s`, notification đầu tiên **không thể** đến trong giai đoạn Pending. Thời điểm thực còn phụ thuộc evaluation interval, độ trễ giao tiếp, batching và receiver; không nên dựa vào phép cộng thời lượng một cách tuyệt đối.

## 4. Bộ lab tối thiểu và phạm vi an toàn

Ta dùng bốn thành phần:

```text
Prometheus Server  :9090
Alertmanager       :9093
Webhook listener   :8080
Prometheus rule    DemoAlertDelivery
```

**Quy ước mạng của ví dụ:** các hostname `prometheus`, `alertmanager` và `webhook-listener` là tên dịch vụ trong **cùng mạng container/DNS nội bộ**. Nếu chạy cả ba trực tiếp trên một máy, thay bằng địa chỉ thích hợp, ví dụ `127.0.0.1:9093` khi thực sự chạy chung host. Trong container, `localhost` thường là **chính container**, không phải container khác và không nhất thiết là host.

Lab dùng một webhook receiver có thể in JSON ra console. **Không** đặt endpoint receiver này ra Internet hoặc route tới email/pager thật. Rule thử nghiệm `vector(1)` được dùng chỉ trong lab, **không đưa vào production** vì nó sẽ luôn firing và có thể spam receiver hoặc tạo nhiễu paging.

Các đoạn cấu hình dưới đây là **mẫu để người học tạo trong môi trường lab**; bài viết không tạo các file cấu hình runtime đó trong dự án đang soạn nội dung.

## 5. Cấu hình Prometheus: `prometheus.yml`

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    cluster: observability-lab

rule_files:
  - /etc/prometheus/alerts.yml

alerting:
  alertmanagers:
    - api_version: v2
      scheme: http
      timeout: 10s
      static_configs:
        - targets:
            - alertmanager:9093

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - prometheus:9090
```

**Giải thích:**

1. `evaluation_interval: 15s` là nhịp mặc định đánh giá rules; group có thể đặt `interval` riêng.
2. `rule_files` trỏ **đường dẫn bên trong môi trường chạy Prometheus** đến file `alerts.yml`, không phải file Alertmanager.
3. `alerting.alertmanagers` quy định **đích mà Prometheus đẩy alerts**. `api_version: v2` là phiên bản API cần dùng với Prometheus hiện hành; API v1 Alertmanager đã bị loại bỏ ở những phiên bản mới.
4. `scheme: http` chỉ phù hợp mạng lab đáng tin cậy. Với production, dùng HTTPS/mTLS hay reverse proxy được bảo vệ.
5. `static_configs.targets` là host:port của **Alertmanager Server** (đích HTTP API), không phải port webhook receiver.
6. `external_labels.cluster` giúp phân biệt nguồn alert của lab. External labels có thể được gắn khi gửi alerts tới Alertmanager; xem mục HA về deduplication.

**Không bắt buộc scrape Prometheus để `vector(1)` hoạt động**, vì biểu thức tạo một vector bằng PromQL, nhưng `scrape_configs` ở đây giúp có sẵn metrics Prometheus Server để quan sát chính hệ thống kiểm thử.

### 5.1. Các cách phát hiện Alertmanager khác static_configs

Trong môi trường cloud/Kubernetes, Alertmanager có thể được phát hiện qua `kubernetes_sd_configs`, `file_sd_configs` hoặc cơ chế service discovery tương ứng. `relabel_configs` bên trong một cấu hình `alertmanagers` được dùng để chọn/biến đổi **đích Alertmanager**, khác với `alert_relabel_configs` biến đổi **nhãn của alerts sắp gửi**.

**Phân biệt rõ:**

| Cơ chế | Đối tượng |
|---|---|
| `scrape_configs[*].relabel_configs` | Các scrape targets |
| `scrape_configs[*].metric_relabel_configs` | Samples trước local ingest |
| `alerting.alertmanagers[*].relabel_configs` | Các đích Alertmanager được phát hiện |
| `alerting.alert_relabel_configs` | Labels của alerts **trước khi gửi** đến Alertmanager |

Đừng đặt `alert_relabel_configs` vào `scrape_configs` rồi kỳ vọng Prometheus thay đổi nhãn cảnh báo. Đừng dùng metric relabeling để “sửa” thông báo đã tạo ra.

## 6. Cấu hình rule thử nghiệm: `alerts.yml`

```yaml
groups:
  - name: alert-delivery-lab
    interval: 15s
    rules:
      - alert: DemoAlertDelivery
        expr: vector(1)
        for: 30s
        labels:
          severity: warning
          team: observability-lab
          environment: lab
        annotations:
          summary: "Kiểm tra đường gửi cảnh báo Prometheus → Alertmanager"
          description: "Alert giả lập có giá trị {{ $value }}; chỉ dùng trong lab."
          runbook_url: "https://prometheus.io/docs/alerting/latest/alertmanager/"
```

Tại mỗi lần đánh giá, `vector(1)` trả một phần tử có giá trị 1, nên điều kiện luôn có mặt. `for: 30s` yêu cầu trạng thái này liên tục đủ thời gian (theo các mốc evaluation) trước khi thành **Firing**.

Một alert instance được nhận diện bằng **tập labels**, gồm `alertname` và labels trên rule, cộng labels được gắn ở các bước phù hợp. `annotations` chứa thông tin diễn giải, không tham gia định danh/deduplication. Trong thực tế, labels nên gồm các chiều cần route/ownership như `team`, `severity`, `environment`, `cluster`; tránh gắn request ID, timestamp hoặc chuỗi động làm alert fingerprint thay đổi liên tục.

### 6.1. Kiểm tra nội dung và tính an toàn của rule thử nghiệm

```bash
promtool check rules /etc/prometheus/alerts.yml
```

Lệnh chỉ kiểm tra cấu trúc và cú pháp rule file; nó **không** gửi một notification, cũng không chứng minh webhook đã nhận được. Sau lab, phải **xóa/disable** rule thử nghiệm để tránh alerts lặp kéo dài. Nếu thay biểu thức bằng `vector(0) > 0`, instant vector sẽ rỗng và alert sẽ rời trạng thái Firing khi được đánh giá tiếp (trừ khi có `keep_firing_for` hoặc cơ chế khác được cấu hình).

### 6.2. Quy tắc thật dùng nguồn metric

```yaml
groups:
  - name: checkout-production
    interval: 30s
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          (
            sum by (job, environment) (
              rate(http_requests_total{
                job="checkout",
                environment="production",
                status=~"5[0-9]{2}"
              }[5m])
            )
            /
            on (job, environment)
            sum by (job, environment) (
              rate(http_requests_total{
                job="checkout",
                environment="production"
              }[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "HTTP 5xx ratio vượt 5% ở {{ $labels.job }}"
          description: "Giá trị hiện hành: {{ $value }} (tỷ lệ 0–1)."
```

**Giới hạn của ví dụ thật:** nếu numerator không có series 5xx, phép chia có thể không trả một kết quả cho job ấy; nếu denominator bằng 0, tỷ lệ có thể `NaN`. Cần định nghĩa zero-fallback/no-traffic và giám sát scrape độc lập theo yêu cầu SLO. Khi triển khai production, chọn loại nhãn HTTP status đúng exporter, kiểm tra tần suất traffic và dùng rule đã được test trên fixtures.

## 7. Cấu hình Alertmanager: `alertmanager.yml`

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: lab-webhook
  group_by: [alertname, team, environment]
  group_wait: 10s
  group_interval: 30s
  repeat_interval: 5m

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: http://webhook-listener:8080/alertmanager
        send_resolved: true
```

### 7.1. Đọc cấu hình từ trên xuống

- `route.receiver` là receiver mặc định của **root route**. Mọi alert không bị điều hướng qua child routes phù hợp sẽ vào receiver này.
- `group_by` xác định labels dùng để **gom nhiều alert instances thành một nhóm notification**. Nó không sửa định danh individual alerts.
- `group_wait: 10s` cho phép nhóm mới chờ ngắn trước lần gửi đầu tiên; các alerts đã resolved trước thời điểm này có thể không tạo notification.
- `group_interval: 30s` là nhịp xem xét các thay đổi trong nhóm **sau lần gửi đầu**.
- `repeat_interval: 5m` áp dụng khi nhóm không có thay đổi cần gửi nhưng vẫn đang firing. Nên chọn là **bội số của `group_interval`**.
- `webhook_configs.url` là địa chỉ HTTP **mà Alertmanager gọi đến**, ở đây là lab listener, không phải endpoint Prometheus.
- `send_resolved: true` cho phép webhook nhận thông báo cảnh báo đã resolved theo logic notification của Alertmanager. Nó **không bảo đảm** mọi alert Pending đều sinh thông báo resolved.

**Khác với `for`:** cả `group_wait`, `group_interval` và `repeat_interval` chỉ ảnh hưởng notifications tại Alertmanager; chúng không thay đổi lúc Prometheus quyết định alert Firing.

### 7.2. `resolve_timeout` không phải thời hạn cố định của mọi alert

`global.resolve_timeout` chủ yếu dùng để xác định thời điểm hết hiệu lực cho alert **không gửi `endsAt` tường minh**, khi nguồn alert ngừng refresh. Prometheus thường gửi và cập nhật thông tin vòng đời của alert một cách chủ động; không nên diễn giải `resolve_timeout: 5m` là “mọi alert phải tự tắt sau đúng 5 phút”.

### 7.3. Kiểm tra cấu hình Alertmanager

```bash
amtool check-config /etc/alertmanager/alertmanager.yml
```

`amtool check-config` kiểm tra cú pháp/cấu trúc như receiver names, route và integration config. Nó **không thực hiện POST đến webhook thật**, không kiểm tra mật khẩu/tokens ở hệ thống đích và không chứng minh DNS/network hoạt động.

Nếu file không hợp lệ, sửa và kiểm tra lại trước khi reload. Không thay đổi production route để thử debug mà không có kiểm soát vì có thể chuyển hàng loạt alerts đến sai người nhận.

## 8. Webhook listener đơn giản để quan sát notification

Một webhook receiver trong lab có thể viết bằng Python standard library. Mã dưới đây chỉ phục vụ **mạng nội bộ có kiểm soát**, không có xác thực/TLS, không lưu thông tin bền vững và không có cơ chế chống trùng:

```python
# webhook_listener.py -- chỉ dùng trong lab
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(size)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_response(400)
            self.end_headers()
            return
        print(
            json.dumps(
                {
                    "receiver": payload.get("receiver"),
                    "status": payload.get("status"),
                    "groupLabels": payload.get("groupLabels"),
                    "alerts": payload.get("alerts"),
                },
                ensure_ascii=False,
                indent=2,
            ),
            flush=True,
        )
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok\n")


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Chạy trên host/container thuộc mạng lab bằng phương thức thích hợp:

```bash
python3 webhook_listener.py
```

Nếu chạy trong Docker, phải bảo đảm service `webhook-listener` phân giải tới đúng container và port 8080. Nếu chạy listener trực tiếp trên host mà Alertmanager ở container, URL `http://127.0.0.1:8080` **trong Alertmanager container** sẽ không tự trỏ về host. Dùng DNS/bridge network/gateway phù hợp và không mở public chỉ để vượt qua lỗi routing.

**Lưu ý:** HTTP 2xx từ listener chỉ xác nhận listener nhận và chấp nhận request, **không có nghĩa hệ thống paging/email tiếp theo đã giao tới người nhận**. Trong lab này, console listener là **đích cuối cùng có thể quan sát trực tiếp**, nên ta kiểm tra được end-to-end tới đúng receiver đã định nghĩa.

## 9. Alertmanager webhook payload có những gì?

Một thông báo mẫu đã rút gọn có cấu trúc:

```json
{
  "receiver": "lab-webhook",
  "status": "firing",
  "groupLabels": {
    "alertname": "DemoAlertDelivery",
    "team": "observability-lab",
    "environment": "lab"
  },
  "commonLabels": {
    "alertname": "DemoAlertDelivery",
    "team": "observability-lab",
    "environment": "lab",
    "severity": "warning",
    "cluster": "observability-lab"
  },
  "alerts": [
    {
      "status": "firing",
      "labels": {
        "alertname": "DemoAlertDelivery",
        "team": "observability-lab",
        "environment": "lab",
        "severity": "warning",
        "cluster": "observability-lab"
      },
      "annotations": {
        "summary": "Kiểm tra đường gửi cảnh báo Prometheus → Alertmanager"
      },
      "startsAt": "2026-01-01T00:00:00Z",
      "endsAt": "2026-01-01T00:05:00Z",
      "generatorURL": "http://prometheus:9090/graph"
    }
  ]
}
```

**Đây là JSON minh họa**, không phải một thông báo thật: timestamps, `generatorURL`, số lượng/giá trị labels và các trường bổ sung (`version`, `externalURL`, `groupKey`, `commonAnnotations`, `truncatedAlerts`...) phụ thuộc hệ thống. Đặc biệt, một alert Firing vẫn có thể mang `endsAt` trong tương lai vì Prometheus liên tục refresh trạng thái; **đừng chỉ nhìn `endsAt` đã tồn tại rồi cho rằng alert resolved**. Xem `status` và vòng đời cập nhật.

### 9.1. Labels, annotations và groupLabels

| Trường | Vai trò |
|---|---|
| `alerts[].labels` | Danh tính và các thuộc tính của từng alert instance |
| `alerts[].annotations` | Nội dung người đọc như summary/description/runbook; không định danh alert |
| `groupLabels` | Các giá trị nhãn dùng làm khóa nhóm notification |
| `commonLabels` | Những nhãn giống nhau giữa các alerts trong notification |
| `status` | Trạng thái nhóm notification như firing/resolved |
| `alerts[].status` | Trạng thái của từng alert trong nhóm |

**Một notification có thể chứa nhiều alerts**, và một alert vẫn có thể đang Firing trong Alertmanager nhưng không có notification mới vì deduplication/timers. Webhook consumer phải xử lý **danh sách `alerts[]`**, không giả định luôn chỉ một alert trên mỗi POST.

## 10. Chuẩn bị và xác minh trước khi bật lab

Trước khi tải cấu hình:

```bash
# Dùng đúng đường dẫn file trong môi trường chứa promtool/amtool.
promtool check rules /etc/prometheus/alerts.yml
promtool check config /etc/prometheus/prometheus.yml
amtool check-config /etc/alertmanager/alertmanager.yml
```

Kỳ vọng ba command trả **exit status 0** khi tệp hợp lệ. Kiểm tra các nội dung ngoài cú pháp:

1. Prometheus **thực sự mount** `prometheus.yml` và `alerts.yml` tới đúng path.
2. Alertmanager có file `alertmanager.yml` riêng, receiver name `lab-webhook` khớp route.
3. Hostname `alertmanager` mà **Prometheus nhìn thấy** và `webhook-listener` mà **Alertmanager nhìn thấy** đều phân giải đúng trong mạng lab.
4. Port 9093 mở từ Prometheus tới Alertmanager, port 8080 mở từ Alertmanager tới listener.
5. Cấu hình `api_version: v2` và path URL chính xác; không gửi alerts tới `/api/v1/alerts` của Alertmanager cũ.
6. Chưa có silence, inhibition hoặc route khác làm alert thử nghiệm bị muted/chuyển sai đích.

Nếu mọi thành phần đã được khởi chạy, kiểm tra readiness:

```bash
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9093/-/ready
```

Hai URL `127.0.0.1` ở đây giả định cổng đã được publish tới máy đang chạy `curl`. Kiểm tra readiness thành công chỉ chứng minh dịch vụ sẵn sàng nhận yêu cầu HTTP tại endpoint đó, **không** chứng minh các alerts đã đi trọn pipeline.

## 11. Quy trình end-to-end: theo dõi từng chặng

Thực hiện theo đúng thứ tự, mỗi chặng có một bằng chứng cụ thể.

### Chặng 1 — Prometheus đã nạp rule chưa?

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

Tìm group `alert-delivery-lab`, rule `DemoAlertDelivery`, biểu thức `vector(1)`, thời gian `for` và trạng thái đánh giá. Trên giao diện Prometheus, trang **Status → Rules** hoặc **Alerts** (tùy phiên bản) cho thông tin tương ứng.

**Nếu rule không xuất hiện**, kiểm tra `rule_files`, đường dẫn mount, lỗi reload, logs Prometheus; không cần kiểm tra network Alertmanager trước vì Prometheus chưa sinh alert.

### Chặng 2 — Rule đã chuyển Pending → Firing?

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Tìm `alertname="DemoAlertDelivery"` và trạng thái `pending` hoặc `firing`. `expr: vector(1)` luôn cho kết quả, nhưng `for: 30s` cần các chu kỳ đánh giá để chuyển trạng thái.

**Pending không phải lỗi gửi.** Khi chưa Firing, Prometheus chưa có firing alert cần chuyển tiếp. Nếu mãi Pending, kiểm tra `evaluation_interval`, thay đổi labels/expr qua mỗi lần đánh giá, tải CPU hoặc rule group có evaluation failures.

### Chặng 3 — Prometheus có phát hiện Alertmanager đúng đích?

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alertmanagers'
```

Kết quả có các danh sách như `activeAlertmanagers` và `droppedAlertmanagers`. Cần thấy URL đích Alertmanager của lab ở danh sách **active** và phù hợp `scheme`/host/port/API path.

**Lưu ý:** “active” nghĩa là endpoint đang được cấu hình/phát hiện để gửi, **không** chứng minh POST thành công hay receiver downstream nhận được. Một URL sai có thể được discovery tìm ra nhưng liên tục gây lỗi kết nối.

### Chặng 4 — Alertmanager đã nhận alert chưa?

```bash
curl -fsS 'http://127.0.0.1:9093/api/v2/alerts'
```

Tìm alert `DemoAlertDelivery` với labels `team`/`environment`/`severity`. UI Alertmanager cũng có bộ lọc labels và trạng thái nhận/silence. Nếu Prometheus Firing nhưng Alertmanager không có alert, kiểm tra DNS, TLS/auth, HTTP errors, notification queue, Alertmanager logs và kết nối mạng **Prometheus → Alertmanager**.

Để xem các nhóm đang quản lý:

```bash
curl -fsS 'http://127.0.0.1:9093/api/v2/alerts/groups'
```

API groups có thể cho biết receiver và group labels. **Có alert trong Alertmanager không đồng nghĩa đã phát notification**, vì các cơ chế grouping, deduplication, silence, inhibition và time intervals còn áp dụng.

### Chặng 5 — Receiver webhook có nhận POST không?

Quan sát log của `webhook-listener`. Phải thấy JSON có `receiver="lab-webhook"`, trạng thái `firing` và `alerts[].labels.alertname="DemoAlertDelivery"`.

Nếu Alertmanager UI có alert nhưng listener không nhận, kiểm tra:

- Route và child routes có chọn đúng `receiver` không?
- Alert có `silenced` hoặc `inhibited` không?
- `group_wait` đã qua chưa và alert có còn firing không?
- Có `mute_time_intervals` / `active_time_intervals` loại thời điểm đó không?
- Listener có thật sự reachable từ **Alertmanager** không?
- Webhook trả 2xx, 4xx, 5xx hay timeout?
- Alertmanager notification logs và metrics có lỗi integration không?

**Không nên thử bằng cách gửi alert vào email/pager thật** khi chỉ cần chứng minh pipeline. Một webhook internal trả HTTP 200 và ghi log đủ xác minh cấu hình mà không làm phiền trực on-call.

## 12. Bảng bằng chứng cho từng chặng

| Vị trí | Câu hỏi | Bằng chứng / công cụ |
|---|---|---|
| Rule file | Cú pháp và biểu thức hợp lệ? | `promtool check rules` |
| Prometheus config | Có chỉ Alertmanager/API v2? | `promtool check config`, `/api/v1/status/config` |
| Rule engine | Rule đã load và đang đánh giá? | `/api/v1/rules?type=alert` |
| Alert state | Pending hay Firing? | `/api/v1/alerts`, `ALERTS{alertstate="firing"}` |
| AM discovery | Đích Alertmanager có active? | `/api/v1/alertmanagers` |
| HTTP transport | Có gửi POST thành công? | Metrics/log Prometheus notification queue/errors |
| Alertmanager ingress | Có alert mang đúng labels? | `/api/v2/alerts` |
| Routing / grouping | Nhóm đi đến receiver nào? | `/api/v2/alerts/groups` và route config |
| Suppression | Bị silenced/inhibited/muted không? | Alertmanager UI/API |
| Notification | Receiver đã được gọi chưa? | Metrics/log Alertmanager, receiver log |
| Consumer | Đã chấp nhận và xử lý? | HTTP status + ứng dụng nhận webhook |
| Recovery | Đã thấy resolved thông báo? | Đổi rule về inactive, kiểm tra AM & receiver |

Điều quan trọng là **không nhảy cóc bằng chứng**. Một màn hình Prometheus hiển thị “Firing” mới chứng minh rule engine quyết định Firing; chưa chứng minh Alertmanager có mặt hoặc gửi notification.

## 13. Thử vòng đời Resolved an toàn

Sau khi chứng minh webhook đã nhận notification `firing`, sửa **chỉ trong môi trường lab**:

```yaml
groups:
  - name: alert-delivery-lab
    interval: 15s
    rules:
      - alert: DemoAlertDelivery
        expr: vector(0) > 0
        for: 30s
        labels:
          severity: warning
          team: observability-lab
          environment: lab
        annotations:
          summary: "Kiểm tra resolved notification"
```

`vector(0) > 0` trả empty instant vector vì phép so sánh (không có `bool`) lọc phần tử giá trị 0. Từ lần evaluation tiếp theo, alert trước đó không còn điều kiện Firing (nếu không có `keep_firing_for`).

Sau khi kiểm tra cấu hình và reload Prometheus thành công, xem:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
curl -fsS 'http://127.0.0.1:9093/api/v2/alerts'
```

Trong webhook listener, kỳ vọng **một notification resolved phù hợp** nếu alert đã được gửi firing trước đó, receiver bật `send_resolved: true`, Alertmanager routing/timers cho phép và không bị silence/inhibition. Thời điểm có thể chịu ảnh hưởng `group_interval` và deduplication; **không nhất thiết xuất hiện ngay ở giây đổi rule**.

Nếu alert chỉ mới Pending rồi tắt trước `group_wait`/trước notification đầu tiên, có thể **không có cả thông báo firing lẫn resolved** — đây không phải lỗi giải quyết. Nên chạy một lần end-to-end đầy đủ có bằng chứng receiver đã nhận firing trước khi kiểm thử resolved.

### 13.1. Điều gì thay đổi nếu có `keep_firing_for`?

Một alerting rule có thể có:

```yaml
- alert: IntermittentServiceFailure
  expr: probe_success{job="blackbox"} == 0
  for: 2m
  keep_firing_for: 5m
```

`keep_firing_for` giúp Prometheus **giữ trạng thái firing thêm một khoảng** sau khi biểu thức không còn thỏa, giảm các trạng thái hồi phục chập chờn. Nó khác `group_wait`, `repeat_interval` của Alertmanager. Khi thử resolved, phải tính cả khoảng giữ firing này.

**Không kết luận notification resolved bị hỏng khi Prometheus vẫn giữ Firing có chủ đích**. Luôn kiểm tra cấu hình của rule và trạng thái nguồn trước.

## 14. Phân biệt alert và notification: deduplication/grouping

Một HTTP job có năm instances down có thể tạo **năm alert instances** với labels `instance` khác nhau, nhưng Alertmanager có thể gửi **một notification chứa cả năm** nếu `group_by` chỉ gồm `alertname`, `job`, `environment`.

Ví dụ:

```yaml
route:
  receiver: platform-oncall
  group_by: [alertname, job, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

**Đừng dùng số messages nhận được để suy ra số alerts.** Cần xem `alerts[]` trong payload và `groupLabels`. Tương tự, một group vẫn còn firing không phải cứ mỗi `evaluation_interval` là Alertmanager gửi lại notification; có cơ chế dedup và repeat theo cấu hình.

### 14.1. Quy tắc group không thay đổi alert fingerprint

Nếu hai alerts khác `instance` được group cùng một thông báo, chúng vẫn là **hai alert instances khác nhau**. Nếu bạn xóa/ghi đè `instance` bằng alert relabeling trước khi gửi, bạn có thể khiến hai alerts trở thành **cùng bộ labels** và bị deduplicate như một alert; đó là thay đổi danh tính cần cân nhắc, không đơn thuần là “gom tin nhắn”.

Muốn gom notification để giảm nhiễu, ưu tiên điều chỉnh `group_by` và routing trước khi xóa nhãn định danh của cảnh báo.

## 15. Cây route: khi có nhiều nhóm nhận

Một cấu hình production mẫu:

```yaml
route:
  receiver: platform-default
  group_by: [cluster, alertname, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: checkout-oncall
      matchers:
        - team="checkout"
        - severity=~"warning|critical"
      group_by: [alertname, service, environment]
    - receiver: database-oncall
      matchers:
        - team="database"
      group_by: [alertname, cluster, database]

receivers:
  - name: platform-default
    webhook_configs:
      - url: https://hooks.internal.example/platform
  - name: checkout-oncall
    webhook_configs:
      - url: https://hooks.internal.example/checkout
  - name: database-oncall
    webhook_configs:
      - url: https://hooks.internal.example/database
```

**Đây là cấu hình minh họa**, các URLs `hooks.internal.example` không đại diện cho hệ thống có thật. Trong production, tích hợp thực có thể là Slack, email, PagerDuty, Opsgenie, webhook nội bộ; cần secrets và chính sách bảo mật tương ứng.

**Cách route hoạt động:**

1. Root route luôn là điểm vào và có receiver mặc định.
2. Alertmanager kiểm tra các child routes theo thứ tự khai báo; route khớp được áp dụng.
3. Nếu route con khớp và không có `continue: true`, việc tìm các route **cùng cấp** thường dừng; các child routes sâu hơn vẫn tuân theo cây.
4. Nếu không child route nào khớp, dùng receiver của root.
5. Các thiết lập như `group_wait`/`group_interval`/`repeat_interval` có thể được thừa kế từ parent tùy cấu hình; `group_by` thay đổi cách nhóm nhưng không tự đổi labels của alert.

**Đừng thử sửa route không khớp bằng cách thêm mọi team vào một matcher regex rộng**; điều đó có thể gửi cảnh báo nhạy cảm tới người nhận sai. Kiểm tra labels thực của alerts và route matchers từng bước.

## 16. Silence, inhibition và mute không đồng nghĩa đã mất alert

Alertmanager có thể **nhận và lưu trạng thái alert nhưng chủ động không gửi notification**.

| Cơ chế | Mục đích | Ví dụ |
|---|---|---|
| **Silence** | Tắt notification cho alerts khớp bộ matcher trong một khoảng, thường dùng maintenance | Đang nâng cấp database |
| **Inhibition** | Alert nguồn đang firing làm suppress alerts đích liên quan | NodeDown làm giảm nhiễu các service Down cùng node |
| **mute_time_intervals** | Không gửi trên một route tại những giờ/ngày định nghĩa | Báo cáo cảnh báo mức thấp không gửi ngoài giờ |
| **active_time_intervals** | Chỉ gửi trên route ở khoảng giờ định nghĩa | Escalation theo ca trực |
| **Grouping/dedup** | Gom/không lặp lại notifications không đổi | Nhiều instances cùng alertname thành một tin |

### 16.1. Inhibition ví dụ

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="NodeDown"
    target_matchers:
      - severity="warning"
    equal:
      - cluster
      - instance
```

Nếu alert `NodeDown` của một `cluster,instance` đang firing, các warnings cùng `cluster,instance` có thể bị inhibited. **Cảnh báo quan trọng:** nếu một nhãn trong `equal` bị **thiếu ở cả hai phía**, Alertmanager có thể xem hai bên có giá trị tương đương cho nhãn ấy. Vì vậy cần bảo đảm cả nguồn/đích có labels đồng nhất để tránh vô tình mute phạm vi quá rộng.

### 16.2. Debug Alertmanager thấy alert nhưng receiver không có notification

Xem trạng thái silence/inhibition trong UI/API và kiểm tra:

- Receiver thực tế mà route chọn.
- Group đã qua `group_wait` chưa.
- Alert có đang bị silence, inhibited hoặc mute theo time interval không.
- Có notification tương tự đã gửi và đang trong `repeat_interval` không.
- Webhook/downstream có trả 2xx không.

**Không coi việc alert xuất hiện trong `/api/v2/alerts` là bằng chứng notifier phải gửi ngay.** Việc suppress có thể là thiết kế đúng, hoặc là lỗi cấu hình.

## 17. Alert labels, external_labels và HA Prometheus

### 17.1. Thứ tự thêm labels và tính trùng

Một cảnh báo có các labels nguồn từ PromQL, labels được khai báo trong rule và một số labels ngoài do Prometheus bổ sung khi gửi. Khi alert gửi tới Alertmanager, **labels xác định danh tính alert**; annotations không có vai trò fingerprint.

Nếu thêm một label thay đổi theo thời gian:

```yaml
labels:
  severity: warning
  request_id: "{{ $value }}"
```

bạn có thể làm thay đổi labelset liên tục và tạo alerts mới thay vì cập nhật cùng một alert; ví dụ `request_id` ở đây là **anti-pattern**, không phải cách dùng được khuyến nghị. Đặt giá trị biến động vào **annotations** nếu cần diễn giải, giữ labels ổn định và có cardinality thấp.

### 17.2. Hai Prometheus HA cùng đánh giá một alert

Giả sử hai Prometheus replicas `prom-a` và `prom-b` cùng scrape/cùng đánh giá rule:

```yaml
global:
  external_labels:
    cluster: production
    prometheus_replica: prom-a
```

Replica còn lại có `prometheus_replica: prom-b`. Nếu gửi nguyên nhãn này, Alertmanager có thể xem cùng một sự cố thành **hai alert identities khác nhau**, vì labelsets không đồng nhất.

Một cách làm phổ biến để cho phép Alertmanager deduplicate alerts từ HA Prometheus:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - api_version: v2
      static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
```

**Giải thích:**

- `alert_relabel_configs` áp dụng **sau external labels**, trước lúc đẩy alert tới Alertmanager.
- Chỉ bỏ nhãn **nguồn HA replica** nếu hai Prometheus thực sự đánh giá cùng logical alert. Không bỏ `cluster`, `environment`, `instance` làm hai hệ khác nhau vô tình trùng fingerprint.
- Với một cluster Alertmanager HA, Prometheus nên được cấu hình gửi alerts tới **mọi Alertmanager replicas** theo thiết kế HA, không chỉ một endpoint có thể mất. Các Alertmanager peers đồng bộ trạng thái silences/notifications, deduplicate thông báo theo cơ chế cụm; cần cấu hình cluster peers và networking riêng.

**Không tự thêm `alert_relabel_configs` vào production** trước khi kiểm tra các external labels và yêu cầu dedup. Nếu label đó là nguồn phân biệt hai cảnh báo khác nhau về nghiệp vụ, xóa sẽ gây mất danh tính và suppress sai.

## 18. Kết nối bảo mật: HTTP(S), xác thực và secrets

Mạng lab cho phép `scheme: http`; production nên xem đường Prometheus → Alertmanager và Alertmanager → Receiver là kênh chứa **dữ liệu vận hành có thể nhạy cảm**, cần TLS, xác thực và kiểm soát mạng.

### 18.1. Prometheus gọi Alertmanager qua HTTPS

```yaml
alerting:
  alertmanagers:
    - api_version: v2
      scheme: https
      static_configs:
        - targets: [alertmanager.internal.example:9093]
      tls_config:
        ca_file: /etc/prometheus/pki/ca.crt
      authorization:
        credentials_file: /etc/prometheus/secrets/alertmanager-token
```

Ví dụ trên **giả định** Alertmanager hoặc proxy phía trước hỗ trợ TLS và Bearer authentication. Alertmanager standalone **không tự biến thành protected endpoint** chỉ vì Prometheus có bearer token; phải cấu hình server/proxy xác thực tương ứng. Đường dẫn CA/secret phải tồn tại trong container Prometheus, có quyền đọc phù hợp.

### 18.2. Alertmanager gửi webhook HTTPS

```yaml
receivers:
  - name: secure-webhook
    webhook_configs:
      - url: https://hooks.internal.example/prometheus-alerts
        send_resolved: true
        http_config:
          authorization:
            credentials_file: /etc/alertmanager/secrets/webhook-token
```

**Không hardcode API keys/tokens** trong bài lab, Git hay annotations. Với Slack/email/paging, dùng cơ chế `*_file` hoặc secret manager/Kubernetes Secret theo khả năng của phiên bản/tích hợp; ràng buộc least privilege và quy trình rotation.

### 18.3. Lỗi bảo mật thường thấy khi kiểm tra end-to-end

| Dấu hiệu | Nguyên nhân có thể | Điều tra |
|---|---|---|
| TLS handshake failure | CA thiếu, hostname/SAN không đúng, proxy sai chứng chỉ | Kiểm tra CA chain, DNS và server certificate |
| HTTP 401/403 từ Alertmanager | Token thiếu/sai, proxy auth không khớp | Kiểm tra auth configuration và secret mount |
| HTTP 404 | Sai API path, reverse proxy `path_prefix` hoặc URL webhook | Kiểm tra path thực, ingress rewrite |
| Connection refused | Sai host/port hoặc service chưa listen | Kiểm tra process, network policy và listener |
| Timeout | Routing/firewall, DNS, upstream overload hoặc webhook quá chậm | Test kết nối từ đúng pod/container nguồn |

**Tránh** `insecure_skip_verify: true` như “sửa nhanh” lâu dài cho lỗi CA: nó làm mất xác minh danh tính TLS peer. Chỉ dùng chứng chỉ tin cậy và cấu hình path/hostname chính xác.

## 19. Đường dẫn API v2, path_prefix và reverse proxy

Với cấu hình chuẩn, Prometheus gửi tới Alertmanager API v2 theo đường dẫn gần như `/api/v2/alerts`. Nếu Alertmanager được đặt sau reverse proxy dưới path prefix, `path_prefix`/rewrite/ingress phải được cấu hình nhất quán.

```yaml
alerting:
  alertmanagers:
    - api_version: v2
      scheme: https
      path_prefix: /alertmanager
      static_configs:
        - targets: [alerts.example.internal:443]
```

Đây là **mẫu cho hệ có reverse proxy thực sự phục vụ Alertmanager dưới prefix `/alertmanager`**. Không thêm `path_prefix` khi Alertmanager đang chạy tại root `/`. Với ingress, cần kiểm tra thêm external URL, route path rewriting và readiness endpoints của deployment để tránh nhầm URI.

**Không trộn Prometheus API `/api/v1/alerts` với Alertmanager API `/api/v2/alerts`:**

- `GET http://prometheus:9090/api/v1/alerts`: đọc trạng thái alert theo **rule engine Prometheus**.
- `GET http://alertmanager:9093/api/v2/alerts`: đọc alerts mà **Alertmanager đang quản lý**.
- `POST http://alertmanager:9093/api/v2/alerts`: API ingress dành cho client gửi alerts (Prometheus tự dùng).

Khi Prometheus 3.x, Alertmanager API v1 không còn được hỗ trợ; đặt `api_version: v2` và bảo đảm Alertmanager hỗ trợ tương ứng.

## 20. Kiểm tra qua API bằng gửi thủ công: khác end-to-end

Nếu muốn **chỉ cô lập Alertmanager → receiver**, bạn có thể gửi một alert test trực tiếp vào Alertmanager API v2 trong môi trường **lab riêng**, không qua Prometheus:

```bash
curl -fsS -X POST \
  -H 'Content-Type: application/json' \
  --data '[
    {
      "labels": {
        "alertname": "ManualAlertmanagerProbe",
        "team": "observability-lab",
        "environment": "lab",
        "severity": "warning"
      },
      "annotations": {
        "summary": "Thử trực tiếp API ingress Alertmanager; không qua Prometheus"
      }
    }
  ]' \
  'http://127.0.0.1:9093/api/v2/alerts'
```

Theo API v2, POST gửi **JSON array** của alerts; khi bỏ `startsAt`/`endsAt`, Alertmanager có thể đặt mốc khởi đầu hiện tại và dùng `resolve_timeout` cho mốc hết hiệu lực trong trường hợp không được refresh. Không nên xem alert thủ công này là sự cố thật, và cũng không nên lạm dụng test này trên AM production vì vẫn có thể tạo notification.

**Kết luận của test trực tiếp:** nếu webhook nhận được, chỉ chứng minh **Alertmanager ingress → route → receiver** hoạt động. Nó **không chứng minh Prometheus đã đánh giá rule, vượt qua `for`, khám phá đúng Alertmanager hay gửi được HTTP request**. Muốn kiểm tra end-to-end đúng nghĩa, phải dùng lab `DemoAlertDelivery` xuất phát từ Prometheus như các mục 6–13.

### 20.1. Alert được gửi thủ công cần vòng đời rõ ràng

Các clients tự gửi vào API cần **refresh alerts đang firing** định kỳ hoặc đặt `endsAt` phù hợp. Nếu không, Alertmanager sẽ resolve theo timeout. Prometheus xử lý việc gửi/refresh này tự động; đừng viết một client HTTP tùy biến thay thế Prometheus chỉ để sản xuất alerts từ PromQL.

## 21. Tự giám sát pipeline: Prometheus và Alertmanager metrics

Một hệ thống cảnh báo phải có cách quan sát **chính nó**. Những tên metrics thường gặp ở Prometheus:

```promql
# Số Alertmanager endpoints mà Prometheus đã discover.
prometheus_notifications_alertmanagers_discovered
```

```promql
# Số notification gửi thành công/giây, nếu metric này có trong phiên bản.
rate(prometheus_notifications_sent_total[5m])
```

```promql
# Lỗi gửi notification tăng trong 5 phút.
increase(prometheus_notifications_errors_total[5m])
```

```promql
# Hàng đợi và capacity của notification manager.
prometheus_notifications_queue_length
```

```promql
prometheus_notifications_queue_capacity
```

Các metrics trên phải được xác nhận từ `/metrics` của Prometheus Server đang chạy; tên và labels có thể thay đổi theo phiên bản. Một `queue_length` tăng cùng `errors_total` thường đáng điều tra vì Prometheus có thể đang không gửi kịp alerts. Nhưng `sent_total` tăng **không** chứng minh email/pager cuối cùng đã được giao: nó chỉ là bằng chứng ở **chặng Prometheus gửi tới Alertmanager**.

### 21.1. Metrics trên Alertmanager

```promql
# Số notifications gửi qua integrations.
rate(alertmanager_notifications_total[5m])
```

```promql
# Số notifications thất bại trong cửa sổ.
increase(alertmanager_notifications_failed_total[5m])
```

```promql
# Số alerts Alertmanager đang quản lý, nếu metric/version có.
alertmanager_alerts
```

`alertmanager_notifications_total` thường có labels phân biệt integration; khi tổng hợp, giữ các labels thật sự có trong exporter để biết receiver/integration nào lỗi. Ngay cả khi Alertmanager báo gửi thành công (receiver trả HTTP 2xx), một webhook consumer vẫn có thể thất bại **sau khi chấp nhận**; nếu cần kiểm chứng thực nhận bởi người dùng cuối, phải có metrics/logs của downstream.

### 21.2. “Alert về hệ thống cảnh báo” có đủ?

Nếu Prometheus Server hoàn toàn ngừng hoạt động, chính Prometheus đó không thể đánh giá rule `up{job="prometheus"} == 0` trên bản thân nó. Do vậy các hệ quan trọng nên có **đường giám sát độc lập**: một Prometheus khác, external blackbox checks, dead-man's switch/heartbeat hoặc giải pháp ngoài đường cảnh báo đang kiểm tra.

**Thiết kế cảnh báo không tự giám sát đường gửi** có thể thất bại im lặng: mọi application alerts đều Firing trong TSDB nhưng không có notification vì Alertmanager hay network hỏng.

## 22. Bảng điều tra khi không nhận được thông báo

| Vấn đề nhìn thấy | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| Rule không có trong Prometheus | Chưa khai báo `rule_files`, lỗi path, reload fail | `/api/v1/rules?type=alert`, logs, `promtool check config` |
| Rule chỉ Pending | `for` chưa đủ hoặc điều kiện chập chờn | `/api/v1/alerts`, biểu thức gốc, evaluation cadence |
| Firing nhưng `activeAlertmanagers` rỗng | Chưa cấu hình/discovery sai/relabel drop đích | `/api/v1/alertmanagers` |
| Active AM có URL sai | Sai hostname, port, scheme, API path | Kiểm tra `prometheus.yml` và target URL |
| Firing, AM không có alert | HTTP POST lỗi DNS/TLS/auth/firewall, queue bị nghẽn | Prometheus notification metrics/logs |
| AM có alert nhưng chưa có notification | `group_wait` chưa qua, dedup timer, silenced/inhibited | Route, UI silences, groups API |
| AM có alert nhưng route sai | Labels `team/severity/environment` không khớp | Xem labels và matchers |
| AM chọn receiver đúng, POST 401/403 | Credential/authorization downstream sai | AM logs, integration metrics, secret mount |
| AM POST 404 | Sai webhook path hoặc ingress rewrite | URL và receiver access logs |
| Webhook 5xx/timeout | Consumer lỗi hoặc quá tải | Retry/backoff, logs và metrics receiver |
| Firing có notification nhưng không có resolved | Chưa thật sự inactive, `keep_firing_for`, `send_resolved=false`, group timers | Prometheus Alerts, Alertmanager route và webhook config |
| Hai Prometheus HA gửi thông báo trùng | External replica label khác tạo hai fingerprints | `alert_relabel_configs` và Alertmanager HA |
| Mất notification khi AM restart | Không có HA/persistence, receiver unavailable | Cấu hình storage/peers, retries và monitoring |
| Cảnh báo không xuất khi metric mất | Biểu thức trả empty vector, không phải true | `up`, expected inventory, `absent()` theo đúng phạm vi |
| Có nhiều notification hơn dự kiến | `group_by` quá chi tiết, labels thay đổi, repeat interval nhỏ | Nhãn fingerprint, group keys và timers |
| Không có lỗi trong AM metrics nhưng người dùng không thấy | Downstream đã trả 2xx nhưng xử lý nội bộ thất bại | Consumer logs/queue/ack tới người nhận cuối |

### 22.1. Quy tắc debug

**Bắt đầu từ chặng cuối cùng đã có bằng chứng:**

- **Chưa Firing:** điều tra rule/samples, không chỉnh Alertmanager.
- **Đã Firing nhưng AM không nhận:** điều tra config/network/HTTP transport.
- **AM đã nhận nhưng không thông báo:** điều tra route/silence/inhibition/timing.
- **AM đã POST thành công nhưng vẫn “mất tin”:** điều tra webhook consumer và downstream.

Mỗi lần chỉ thay **một yếu tố** của lab rồi kiểm tra lại. Thay cùng lúc rule `for`, router và webhook URL sẽ khiến khó phân biệt nguyên nhân đã được sửa.

## 23. Bài thực hành 1 — dự đoán đường gửi và trạng thái

### Dữ liệu bài toán

Prometheus có rule `DemoAlertDelivery` với:

```yaml
expr: vector(1)
for: 30s
```

Nhịp group evaluation `15s`, Alertmanager route:

```yaml
group_wait: 10s
group_interval: 30s
repeat_interval: 5m
```

### Câu hỏi

1. Tại evaluation đầu tiên có giá trị `1`, trạng thái alert là gì? **Pending**.
2. Nếu điều kiện vẫn đúng liên tục qua các mốc tiếp theo, khi nào có thể thành Firing? Sau khi đủ `for` tính theo evaluation timestamps.
3. Trước khi Firing, Alertmanager đã nhận alert từ rule này chưa? **Chưa** có firing alert để gửi.
4. Sau khi AM nhận Firing, có bắt buộc webhook nhận ngay không? **Không**, còn `group_wait`, route/silence/inhibition và network.
5. Nếu một alert resolved **trước khi `group_wait` kết thúc**, có nhất thiết có một notification? **Không**.
6. Một nhóm Firing không đổi có gửi thông báo lại sau mỗi 15s evaluation không? **Không**, repeat tùy `group_interval` và `repeat_interval`.
7. Sau khi đổi expression thành `vector(0) > 0`, vì sao resolved notification có thể không xuất hiện ngay? Vì còn quy tắc trạng thái/reload, grouping/notification cadence và `send_resolved`.

**Yêu cầu báo cáo:** vẽ timeline với các mốc evaluation, đánh dấu Pending/Firing/receiver notifications; tránh gán timestamp tuyệt đối nếu chưa biết kỳ evaluation và độ trễ xử lý thực tế.

## 24. Bài thực hành 2 — kiểm tra chặng API và webhook

### Chuẩn bị

Trong một mạng lab riêng, triển khai:

- `prometheus.yml` ở mục 5.
- `alerts.yml` ở mục 6.
- `alertmanager.yml` ở mục 7.
- Listener ở mục 8.

Các cổng/hostnames và mount paths phải khớp môi trường thực. **Không dùng receiver production**. Không cần và không nên cấp quyền rộng cho webhook listener ngoài mạng lab.

### Thực hiện

1. Chạy ba kiểm tra: `promtool check rules`, `promtool check config` và `amtool check-config`.
2. Khởi động các thành phần với đúng config; kiểm tra readiness Prometheus/Alertmanager.
3. Query `/api/v1/rules?type=alert` và ghi nhóm `alert-delivery-lab`.
4. Query `/api/v1/alerts` nhiều lần qua các kỳ đánh giá, ghi trạng thái Pending → Firing.
5. Query `/api/v1/alertmanagers`, xác nhận Alertmanager đúng URL ở danh sách active.
6. Query `/api/v2/alerts` trên Alertmanager, xác nhận labels và trạng thái.
7. Xem `/api/v2/alerts/groups`, receiver và group labels.
8. Xem listener log, chụp một webhook POST `firing` có `alertname` đúng.
9. Thay expr thành `vector(0) > 0` và reload; xác minh alert về inactive/được giải quyết và webhook nhận resolved nếu đủ điều kiện.
10. Loại rule thử nghiệm, đảm bảo không còn cảnh báo giả.

### Tiêu chí đạt

| Bằng chứng | Kỳ vọng |
|---|---|
| `promtool` / `amtool` | Cấu hình hợp lệ |
| Prometheus Rules API | Rule đúng tên/expr, không có evaluation error |
| Prometheus Alerts API | Từng thấy Pending, rồi Firing |
| Alertmanager discovery | Có một endpoint đích đúng |
| Alertmanager Alerts API | Nhận đúng alert và labels |
| Groups API | Có group/receiver đúng theo routing |
| Listener | Có POST JSON `firing` và HTTP 2xx |
| Resolved | Alert không còn firing; notification resolved được xác minh nếu đã gửi firing trước đó |
| Cleanup | Không còn rule `vector(1)` trong cấu hình vận hành |

Nếu listener chưa nhận nhưng Alertmanager đã nhận alert, kết quả **chưa đạt**: cần debug route/network thay vì đánh dấu thành công.

## 25. Bài thực hành 3 — tiêm lỗi từng chặng

Trong lab, chỉ thay **một lỗi có chủ đích** ở mỗi lượt:

| Lỗi cài vào | Quan sát dự kiến | Sửa đúng tầng |
|---|---|---|
| Đổi hostname `alertmanager` thành tên không tồn tại | Prometheus Firing, AM không nhận, notification errors tăng | DNS/`alertmanagers` target |
| Đổi `scheme: http` thành `https` trong khi AM chỉ nghe HTTP | Kết nối TLS không thành công | Scheme/TLS config |
| Xóa `rule_files` khỏi `prometheus.yml` | Không còn rule được nạp | Prometheus Server config |
| Đổi `for: 30s` thành `for: 10m` rồi chỉ quan sát ngay | Rule vẫn Pending | Hiểu thời gian `for`, không đổ lỗi AM |
| Sai `team` khiến child route không khớp | Đi root/default receiver | Kiểm tra labels và route matchers |
| Tạo silence cho `alertname="DemoAlertDelivery"` | AM thấy alert nhưng suppress notification | Xem/loại silence trong lab |
| Đổi webhook URL path thành `/wrong` | Listener có thể trả 200 nếu không kiểm tra path; hoặc 404 nếu consumer kiểm tra path | Xem URL/route và receiver logs |
| Khiến listener trả HTTP 500 | AM notification failures/retries | Sửa consumer, không tắt rule |
| Đổi `send_resolved: false` | Firing vẫn có thể gửi, resolved notification không gửi | Webhook receiver config |
| Thêm external label `prometheus_replica` khác giữa HA pairs | Có thể thấy hai identities/thông báo | Dedup labels + alert relabeling |

**Lưu ý về path:** Listener Python ở mục 8 chỉ xử lý mọi POST bằng JSON và **không xác minh `self.path`**, nên việc đổi URL sang `/wrong` có thể vẫn trả 200. Để kiểm thử lỗi 404 đường dẫn, hãy thêm check path trong listener lab hoặc dùng một consumer kiểm tra route thật. Đây là bài học quan trọng: **mã HTTP 200 không đủ chứng minh request đến đúng nghiệp vụ endpoint** nếu receiver chấp nhận mọi path.

## 26. Thực hành route, suppression và group theo labels

Một kịch bản có ba alerts:

```text
{alertname="HighLatency",team="checkout",environment="production",instance="a"}
{alertname="HighLatency",team="checkout",environment="production",instance="b"}
{alertname="DatabaseDown",team="database",environment="production",instance="db-1"}
```

Giả sử root route `group_by: [alertname, team, environment]`:

1. Hai alerts `HighLatency` có thể nằm trong **cùng một group**, dù `instance` khác nhau.
2. `DatabaseDown` sẽ thuộc group khác do `alertname` và `team` khác.
3. Nếu thêm `instance` vào `group_by`, hai alerts HighLatency sẽ tách thành hai groups; số notifications có thể tăng.
4. Nếu route có `team="database"` và receiver riêng, DatabaseDown đi receiver database, bất kể các alerts khác thuộc receiver checkout.
5. Nếu đặt silence khớp `alertname="HighLatency"` và `environment="production"`, các alerts đó vẫn có thể tồn tại trong Alertmanager nhưng **không gửi notification** trong khoảng silence.

**Bài tập:** vẽ cây route hai tầng và đánh dấu group keys, receiver names. Không sửa danh tính alerts để ép grouping khi `group_by` đã giải quyết được nhu cầu.

## 27. Khuyến nghị vận hành production

### Thiết kế labels và routing

- Sử dụng labels ổn định, rõ ownership, ví dụ `team`, `service`, `severity`, `environment`, `cluster`.
- Đưa thông tin biến thiên (giá trị hiện hành, message, runbook URL) vào annotations, không đưa vào identity trừ khi thực sự cần phân biệt alert.
- Chọn `group_by` giúp giảm nhiễu nhưng vẫn giữ đủ bối cảnh; không gom mọi cảnh báo critical thành một thông báo khó đọc.
- Thiết kế root receiver mặc định để các alerts **không khớp child routes** vẫn có nơi tiếp nhận an toàn.
- Dùng silences có phạm vi và thời hạn rõ, review inhibition rules để tránh suppress sai.

### Khả dụng và bảo mật

- Cấu hình Prometheus gửi tới các Alertmanager replicas theo topology HA phù hợp.
- Bảo vệ đường Prometheus → AM và AM → receiver bằng TLS/auth khi cần.
- Đảm bảo NetworkPolicy/firewall và DNS/service discovery đồng bộ.
- Quản lý token/CA bằng secret mounts, không commit plaintext credentials.
- Kiểm tra reload/config với `promtool`/`amtool` trước thay đổi, dùng rollout/canary và rollback.
- Tách lab test receiver khỏi paging/email production, có quy trình cleanup.

### Giám sát chất lượng alerts

- Theo dõi Prometheus rule evaluation failures, Alertmanager discovery, notification queue và errors.
- Theo dõi Alertmanager notification failures theo integration/receiver.
- Có synthetic heartbeat/dead-man's switch từ **đường quan sát độc lập** cho pipeline quan trọng.
- Định kỳ kiểm thử cả **Firing** và **Resolved** tới receiver đã chọn.
- Đảm bảo alerting rules có đường phát hiện **missing data/scrape failure** riêng thay vì để mọi query rỗng im lặng.

## 28. Checklist trước khi kết luận end-to-end đã hoạt động

| Hạng mục | Điều kiện đạt |
|---|---|
| Prometheus Server | Ready, load đúng `prometheus.yml` |
| Rule file | `promtool check rules` PASS, có `rule_files` và đã load |
| Rule state | Đã quan sát Firing sau `for`, không chỉ Pending |
| Alertmanager endpoints | `/api/v1/alertmanagers` active có URL đích đúng |
| API version | Dùng Alertmanager API v2 và đúng path prefix |
| Network | Prometheus → AM, AM → receiver thông suốt |
| Alertmanager config | `amtool check-config` PASS, route/receivers đúng |
| Alert labels | `alertname/team/severity/environment/cluster` đủ và ổn định |
| Grouping | Group key và số alerts/notification đúng yêu cầu |
| Suppression | Silence/inhibition/time intervals được kiểm tra |
| Receiver | Đã nhận POST thật với nhãn và trạng thái đúng, phản hồi 2xx |
| Resolved | Cảnh báo rời Firing, receiver nhận resolved nếu cấu hình và timing cho phép |
| HA | Không có duplicate identities do replica labels, AM peers đồng bộ |
| Security | TLS/auth/secrets và quyền mạng theo chính sách |
| Observability | Có metrics notification failures, queue và receiver logs |
| Operational safety | Lab alerts được xóa, không có notification giả đi production |
| Runbook | Người trực biết debug theo chặng cuối có bằng chứng |

## 29. Câu hỏi tự đánh giá

1. **Prometheus hay Alertmanager chạy biểu thức PromQL của alert?** Prometheus.
2. **Alert đang Pending có được gửi tới Alertmanager như firing alert không?** Không; cần qua `for`.
3. **`alerting.alertmanagers` cấu hình gì?** Đích HTTP để Prometheus gửi alerts đến Alertmanager.
4. **`receivers` cấu hình gì?** Đích notification do Alertmanager gửi, như webhook, email, paging.
5. **`group_wait` có giống `for` không?** Không; một bên là chờ notification tại AM, một bên là điều kiện firing tại Prometheus.
6. **Alertmanager nhận alert nhưng webhook chưa nhận có luôn là lỗi không?** Không; có thể đang chờ grouping hoặc bị silence/inhibit/mute đúng cấu hình.
7. **`/api/v1/alerts` và `/api/v2/alerts` có thuộc cùng server không?** Không; API v1 ở Prometheus, API v2 ở Alertmanager.
8. **Đẩy alert thủ công vào AM API có xác minh cả Prometheus rule engine không?** Không.
9. **Có thể dùng hai Prometheus HA nhưng giữ nhãn `prometheus_replica` khác nhau trên alerts mà vẫn chắc chắn dedup không?** Không; cần xem labels và `alert_relabel_configs`.
10. **Nếu webhook trả 200, có chắc người dùng cuối đã nhận paging không?** Không; receiver có thể còn pipeline nội bộ.
11. **`send_resolved: true` có gửi resolved cho một alert chưa từng Firing notification không?** Không bảo đảm.
12. **Khi mọi alerts biến mất khỏi Prometheus vì scrape failure, Alertmanager có thể tự tính PromQL để bù không?** Không; cần giám sát mất dữ liệu/đường alerting độc lập.

## 30. Tài liệu tham khảo chính thức

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): cú pháp `alert`, `expr`, `for`, `keep_firing_for`, labels/annotations.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `alerting.alertmanagers`, API v2, discovery, `path_prefix`, `alert_relabel_configs` và bảo mật.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/alerts`, `/api/v1/rules`, `/api/v1/alertmanagers`.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/): routing, grouping, deduplication, silences, inhibition và HA.
- [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/): `route`, `group_wait`, `group_interval`, `repeat_interval`, receivers và webhook integration.
- [Prometheus — Alertmanager Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): API v2 `/api/v2/alerts`, payload, labels/annotations, start/end times.
- [Prometheus — Alertmanager Management API](https://prometheus.io/docs/alerting/latest/management_api/): `/-/ready`, `/-/healthy`, reload.
- [Prometheus — Alertmanager High Availability](https://prometheus.io/docs/alerting/latest/high_availability/): cấu hình peers, đồng bộ trạng thái và giảm trùng notifications.
- [Prometheus — Alertmanager notification templates](https://prometheus.io/docs/alerting/latest/notifications/): nội dung notifications và template data.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm tra rule/config trước deploy.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): cảnh báo theo triệu chứng, hướng xử lý, tránh gây nhiễu.

**Ghi nhớ:** Một cảnh báo “Firing” trong Prometheus **mới đi được nửa đường**. Đường đi hoàn chỉnh cần **rule được nạp và đánh giá → Prometheus phát hiện/kết nối Alertmanager qua API v2 → Alertmanager nhận alert với labels đúng → route/group/suppression cho phép gửi → receiver nhận notification và phản hồi thành công → xác minh cả trạng thái resolved**. Khi một thông báo bị mất, hãy debug theo **chặng cuối đã có bằng chứng**, không sửa ngẫu nhiên rule, Alertmanager route và network cùng lúc.
