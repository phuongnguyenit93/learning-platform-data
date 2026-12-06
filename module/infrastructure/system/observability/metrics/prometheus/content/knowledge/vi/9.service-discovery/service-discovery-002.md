# Khám phá từ tệp và cập nhật danh sách đích mà không sửa cấu hình chính

## 1. Vấn đề: danh sách target thay đổi nhanh hơn cấu hình Prometheus

Trong chương **Khám phá dịch vụ** của module **OBSERVABILITY_METRICS_PROMETHEUS**, một khó khăn rất thường gặp là danh sách máy chủ, container hoặc exporter thay đổi liên tục. Prometheus cần biết các endpoint `/metrics` để scrape, nhưng bạn không muốn sửa `prometheus.yml` và reload server mỗi khi một instance xuất hiện hay biến mất.

**File-based service discovery** (gọi tắt là **file SD**) giải quyết bài toán đó: cấu hình chính chỉ khai báo nơi tìm các tệp discovery; một quy trình độc lập có thể cập nhật danh sách target trong các tệp JSON/YAML đã khai báo. Prometheus quan sát thay đổi và đồng bộ tập target để scrape.

Hãy tưởng tượng dịch vụ `checkout` ban đầu có hai exporter:

```text
checkout-a.internal:9100
checkout-b.internal:9100
```

Sau khi mở rộng, có thêm `checkout-c.internal:9100`. Với `static_configs`, bạn thường phải sửa file cấu hình chính và nạp lại. Với `file_sd_configs`, bạn có thể cập nhật tệp target, giữ nguyên cấu hình scrape của job. Đây là sự tách biệt quan trọng giữa **quy tắc thu thập** và **danh sách đối tượng cần thu thập**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt `static_configs` và `file_sd_configs`; hiểu target groups, labels và đường dẫn file.
2. Tạo tệp discovery đúng định dạng JSON hoặc YAML và tham chiếu bằng glob.
3. Thêm, bỏ hoặc đổi target mà không sửa `prometheus.yml` và không chủ động reload server.
4. Vận hành lab Docker Compose có Prometheus và nhiều exporter, quan sát tập target thay đổi trực tiếp.
5. Thiết kế quy trình sinh tệp **atomic**, có validation, quyền truy cập và rollback.
6. Xử lý relabeling, cardinality, staleness, alerting/no-data và các lỗi mạng/đường dẫn thường gặp.

## 2. File SD nằm ở đâu trong pipeline thu thập metrics?

Prometheus không tự dò tìm mọi cổng trong mạng. Trước mỗi vòng scrape, nó cần một tập **target** có địa chỉ và nhãn. Các cơ chế service discovery cung cấp tập target đó. File SD là một cơ chế tương đối đơn giản, hữu ích khi có hệ thống inventory, script hoặc controller riêng chịu trách nhiệm viết danh sách target.

```mermaid
flowchart LR
    I["Inventory / automation / operator"] -->|"Ghi JSON hoặc YAML"| F["Target files<br/>file_sd/checkout*.json"]
    C["prometheus.yml<br/>job + file_sd_configs"] --> SD["Discovery"]
    F --> SD
    SD --> R["Target relabeling"]
    R --> S["HTTP scrape /metrics"]
    S --> M["Metric relabeling"]
    M --> T["Prometheus TSDB"]
    T --> Q["PromQL / recording & alerting rules"]
    Q --> G["Grafana / Alertmanager"]
```

Tách hai loại thông tin:

| Phần | Được quản lý ở đâu? | Thay đổi thường gặp |
| --- | --- | --- |
| `scrape_interval`, `scrape_timeout`, `metrics_path`, auth/TLS, relabeling | Job trong `prometheus.yml` | Thay đổi quy tắc thu thập; thường cần **reload config** |
| Địa chỉ `host:port` của target | Tệp discovery | Thêm/bớt/thay endpoint; file SD cập nhật **không cần reload config chính** |
| Nhãn gắn cùng target (`env`, `service`, `team`) | `labels` trong target group, rồi có thể qua relabeling | Cập nhật ngữ cảnh target; thay đổi nhãn tạo danh tính series mới |
| Tên metric và nhãn do exporter phát | HTTP response `/metrics` | Thay đổi instrumentation; không phải chức năng của file SD |
| Dữ liệu chuỗi thời gian | TSDB trên Prometheus | Được ghi qua scrape thành công, không được lưu trong file discovery |

File SD **không** tự phát metric, không tự cài exporter và không bảo đảm một hostname đang có thể truy cập. Nó chỉ quyết định **mục tiêu dự kiến** để Prometheus thử scrape.

### So sánh nhanh với static configuration

```yaml
# Cách tĩnh: thêm target thì phải sửa prometheus.yml.
scrape_configs:
  - job_name: checkout-static
    static_configs:
      - targets:
          - checkout-a.internal:9100
          - checkout-b.internal:9100
```

```yaml
# Cách tách file SD: chỉ khai báo quy tắc đọc file.
scrape_configs:
  - job_name: checkout-file-sd
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/checkout-*.json
        refresh_interval: 30s
```

Hai đoạn là **hai lựa chọn minh họa**, không ghép chúng vào cùng một file nếu không muốn scrape trùng một endpoint. Điểm cần nhớ: khi job `checkout-file-sd` đã được nạp, cập nhật nội dung các file khớp glob không đòi hỏi sửa job này.

## 3. Cấu trúc dữ liệu một tệp file SD

File SD hỗ trợ **JSON** và **YAML** chứa một **danh sách target groups**. Mỗi group gồm:

- `targets`: danh sách địa chỉ target, thường có dạng `host:port`.
- `labels`: các nhãn chung gắn vào mỗi target thuộc group đó.

### 3.1. Ví dụ JSON

Tệp `file_sd/checkout-prod.json`:

```json
[
  {
    "targets": [
      "checkout-a.internal:9100",
      "checkout-b.internal:9100"
    ],
    "labels": {
      "service": "checkout",
      "env": "prod",
      "team": "payments"
    }
  },
  {
    "targets": [
      "checkout-worker.internal:9200"
    ],
    "labels": {
      "service": "checkout-worker",
      "env": "prod",
      "team": "payments"
    }
  }
]
```

Đây là **mảng** chứ không phải một object đơn. Hai target đầu tiên có cùng nhãn target `service="checkout"`, `env="prod"` và `team="payments"`; target thứ ba thuộc group khác nên có `service="checkout-worker"`.

### 3.2. Nội dung tương đương bằng YAML

Tệp `file_sd/checkout-staging.yml`:

```yaml
- targets:
    - checkout-staging-a.internal:9100
    - checkout-staging-b.internal:9100
  labels:
    service: checkout
    env: staging
    team: payments

- targets:
    - checkout-batch-staging.internal:9200
  labels:
    service: checkout-worker
    env: staging
    team: payments
```

Khi dùng file YAML, lựa chọn giá trị label dạng **chuỗi rõ ràng** là thực hành tốt. Với những giá trị dễ bị trình phân tích YAML hiểu là số/boolean, dùng dấu nháy (ví dụ `"01"`, `"true"`) thay vì dựa vào suy luận kiểu dữ liệu. Các target phải có địa chỉ parse được và exporter phải cung cấp HTTP endpoint theo `metrics_path`, `scheme` của job.

### 3.3. “Group” là gì?

Group không tạo “một lần scrape cho cả nhóm”. Prometheus vẫn scrape **từng target riêng**. Group chỉ giúp bạn tránh lặp nhãn chung:

```text
Group:
  targets = [A:9100, B:9100]
  labels  = {env="prod", service="checkout"}

Sau discovery:
  target A:9100 + env="prod" + service="checkout"
  target B:9100 + env="prod" + service="checkout"
```

Các nhãn cuối cùng còn có `job`/`instance` do quá trình scrape/target relabeling tạo ra. **Không gán cùng một nhãn `instance` cố định cho mọi target** nếu điều đó khiến nhiều target có tập nhãn cuối giống hệt nhau; bạn sẽ mất khả năng phân biệt nguồn hoặc tạo trùng lặp không mong muốn.

## 4. Cấu hình `file_sd_configs` và phạm vi của glob

Ví dụ một job trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: checkout-file-sd
    metrics_path: /metrics
    scheme: http
    scrape_interval: 10s
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/checkout-*.json
          - /etc/prometheus/file_sd/checkout-*.yml
        refresh_interval: 30s
```

**Diễn giải:**

1. `job_name` là tên job dùng trong nhãn `job` và bộ lọc PromQL.
2. `files` là danh sách đường dẫn/tập mẫu file, được hiểu **trong filesystem của tiến trình Prometheus**. Nếu chạy Docker, đó là filesystem **bên trong container**, không phải đường dẫn của laptop.
3. `refresh_interval` là chu kỳ làm mới định kỳ. File SD còn theo dõi thay đổi của file/hệ thống file để cập nhật; không nên hứa thời gian phát hiện chính xác đến từng mili-giây.
4. `metrics_path: /metrics` và `scheme: http` áp dụng cho targets của job này, trừ khi relabeling có chủ đích thay các nhãn nội bộ tương ứng.
5. Một file không khớp mẫu tên/đuôi mở rộng đã khai báo sẽ không được cơ chế đó tìm thấy.

**Khuyến nghị về glob:** sử dụng pattern đơn giản, ví dụ `/etc/prometheus/file_sd/checkout-*.json`. Đừng giả định cú pháp `**` sẽ duyệt đệ quy các thư mục theo kiểu một số shell/glob libraries. Các tệp nên nằm trong thư mục được quy định rõ, và thay đổi tên/pattern trong `prometheus.yml` là **thay đổi cấu hình chính** cần kiểm tra/reload.

Trong quá trình khám phá, Prometheus quản lý thay đổi file bằng cơ chế theo dõi filesystem và refresh định kỳ. Cách ghi file, mount volume, đặc điểm filesystem và phiên bản Prometheus có thể ảnh hưởng độ trễ nhận thay đổi; vì vậy, luôn **kiểm tra tập target đã được áp dụng** thay vì kết luận chỉ từ việc file trên host đã sửa.

### Khi nào vẫn phải reload cấu hình chính?

| Thay đổi | Thường cần reload `prometheus.yml`? | Lý do |
| --- | --- | --- |
| Thêm target trong file đã khớp glob | **Không** | File SD tự đồng bộ |
| Xóa một target khỏi target group | **Không** | File SD tự đồng bộ |
| Đổi nhãn `env` trong file SD | **Không**, nhưng có tác động series | Thay nhãn target làm thay danh tính series |
| Thêm file mới có tên khớp glob đã cấu hình | **Không** | Discovery được cập nhật khi file xuất hiện |
| Thêm glob/path discovery mới vào `file_sd_configs` | **Có** | Thay cấu hình job |
| Đổi `scrape_interval`/`metrics_path`/`relabel_configs` | **Có** | Thay hành vi scrape hoặc xử lý target |
| Đổi command-line flags lưu trữ/port | Reload config không đủ | Thường cần restart/recreate tiến trình |

Nếu một tệp bị lỗi định dạng, không nên giả định Prometheus đã áp dụng một phần nội dung mới. Hãy xem logs và trạng thái discovery; sửa file trước khi đánh giá kết quả.

## 5. Lab end-to-end: Prometheus + hai exporter trong Docker Compose

Lab này chạy một Prometheus và **hai exporter HTTP tối giản** cùng Docker network. Ban đầu file SD chỉ khai báo exporter A, sau đó bổ sung B bằng cách thay file; không sửa `prometheus.yml`, không restart/reload Prometheus khi cập nhật danh sách.

Các exporter dùng Python standard library để phát một Gauge hợp lệ. Chúng chỉ phục vụ minh họa discovery; trong production, bạn sẽ sử dụng exporter/instrumentation thật, service authentication và cấu hình mạng đúng chính sách.

### 5.1. Chuẩn bị cấu trúc thư mục

Trên host Linux/macOS hoặc terminal hỗ trợ các lệnh POSIX:

```bash
mkdir -p prometheus-file-sd-lab/config
mkdir -p prometheus-file-sd-lab/targets
mkdir -p prometheus-file-sd-lab/exporter
cd prometheus-file-sd-lab
```

Kết quả sau khi tạo file:

```text
prometheus-file-sd-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
├── targets/
│   └── demo.json
└── exporter/
    └── exporter.py
```

Docker Desktop/Windows có thể tạo các thư mục tương đương qua File Explorer hoặc PowerShell. Cú pháp shell `mkdir -p` và redirection khác nhau giữa môi trường; điều quan trọng là đặt file đúng cấu trúc Compose.

### 5.2. Viết exporter HTTP đơn giản

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

started = monotonic()


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        uptime = monotonic() - started
        body = (
            "# HELP demo_uptime_seconds Time since demo exporter started.\\n"
            "# TYPE demo_uptime_seconds gauge\\n"
            f"demo_uptime_seconds {uptime:.3f}\\n"
        ).replace("\\n", "\n").encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 8000), MetricsHandler).serve_forever()
```

`demo_uptime_seconds` là một Gauge theo thời gian chạy của exporter. Cùng tên metric nhưng hai target khác nhau sẽ tạo các series khác nhau nhờ nhãn target `instance`. Đây **không phải metric Prometheus có sẵn**, mà là metric tự tạo trong lab.

### 5.3. Viết cấu hình chính một lần

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-file-sd
    scrape_interval: 5s
    metrics_path: /metrics
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/*.json
        refresh_interval: 15s
    relabel_configs:
      - source_labels: [env]
        regex: lab
        action: keep
```

Cấu hình **giữ lại duy nhất các target có nhãn `env="lab"`** qua bước target relabeling. Đây là điều kiện có chủ đích trong lab: nếu một target có nhãn khác hoặc thiếu nhãn `env` thì target sẽ bị loại trước scrape. Không sao chép bộ lọc này vào môi trường thật nếu chưa xác định rõ phạm vi target hợp lệ.

Điểm nổi bật là `file_sd_configs` chỉ đọc `/etc/prometheus/file_sd/*.json`. Sau khi khởi động, ta sẽ **không chỉnh lại file này** trong quá trình thêm exporter B.

### 5.4. Khởi tạo file discovery chỉ có exporter A

Tạo `targets/demo.json`:

```json
[
  {
    "targets": ["demo-a:8000"],
    "labels": {
      "service": "demo",
      "env": "lab",
      "team": "platform"
    }
  }
]
```

Target `demo-a:8000` dùng tên service được Docker Compose DNS phân giải trong network của project, **không** cần publish cổng exporter ra host. Hai exporter đều được khởi chạy nhưng chỉ A nằm trong tập target được Prometheus khám phá ban đầu.

### 5.5. Khai báo Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./targets:/etc/prometheus/file_sd:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-a
      - demo-b

  demo-a:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  demo-b:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

volumes:
  prometheus-data:
```

Các tag trên là **ví dụ có chỉ định phiên bản** để lab dễ tái hiện; trước khi triển khai thực tế, kiểm tra tag còn khả dụng, các bản vá bảo mật và cân nhắc pin digest. Không coi một tag minh họa là bản Prometheus/Python mới nhất.

Trong Compose:

- `./config/prometheus.yml` được mount **chỉ đọc**, vì việc cập nhật target không cần ghi vào config.
- `./targets` được mount **chỉ đọc vào container**; host hoặc automation vẫn được phép cập nhật file tùy quyền host. Giữ read-only là chủ đích giới hạn khả năng tiến trình Prometheus tự sửa inventory.
- Named volume `prometheus-data` dùng cho TSDB, tách khỏi vòng đời container.
- Port web Prometheus được publish lên `127.0.0.1` của host để tránh vô tình phơi API ra Internet trong lab.
- `depends_on` chỉ sắp xếp thứ tự bắt đầu các container, **không bảo đảm exporter đã sẵn sàng**. Prometheus sẽ thử scrape và hiển thị `up=0` nếu exporter chưa sẵn sàng tại thời điểm đó.

## 6. Chạy lab và chứng minh target A được khám phá

Ở thư mục lab:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Sau đó mở `http://127.0.0.1:9090` từ host. Trong trang **Status → Targets**, cần có job `prometheus` và `demo-file-sd`. Sau một vài chu kỳ discovery/scrape, job `demo-file-sd` ban đầu chỉ có một target `demo-a:8000`.

Chạy các biểu thức PromQL **từng biểu thức riêng**:

```promql
up{job="demo-file-sd"}
```

```promql
demo_uptime_seconds{job="demo-file-sd"}
```

```promql
count(up{job="demo-file-sd"})
```

Kỳ vọng sau khi exporter A sẵn sàng:

| Quan sát | Kết quả kỳ vọng | Diễn giải |
| --- | --- | --- |
| `up{job="demo-file-sd"}` | Một series có `instance="demo-a:8000"`, giá trị 1 | Target được scrape thành công |
| `demo_uptime_seconds{job="demo-file-sd"}` | Một series mang `service="demo"`, `env="lab"` | Metrics đã được ingest |
| `count(up{job="demo-file-sd"})` | 1 | Có một target `up` hiện diện tại thời điểm truy vấn |
| `up{job="prometheus"}` | 1 | Self-scrape hoạt động độc lập |

Nếu chưa thấy target, kiểm tra file `targets/demo.json` và log Prometheus; nếu target xuất hiện nhưng `up=0`, kiểm tra DNS/port hoặc exporter process. `up=0` là **một kết quả khác** với việc hoàn toàn không có series `up` cho job.

Bạn có thể xem JSON runtime qua API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=any'
```

Kết quả API thường phân biệt nhãn **discovered** và nhãn **sau relabeling**. Không đánh giá thành công chỉ từ việc file có target; hãy xác minh nhãn cuối cùng và sức khỏe scrape.

## 7. Thêm exporter B mà không sửa `prometheus.yml`

Đây là bước quan trọng nhất. **Giữ nguyên** `config/prometheus.yml` và `compose.yaml`; chỉ thay nội dung `targets/demo.json` thành:

```json
[
  {
    "targets": [
      "demo-a:8000",
      "demo-b:8000"
    ],
    "labels": {
      "service": "demo",
      "env": "lab",
      "team": "platform"
    }
  }
]
```

Sau khi lưu file, Prometheus dùng file SD để cập nhật tập target. Không chạy `docker compose restart prometheus`, không gửi `SIGHUP` và không gọi `/-/reload` cho thay đổi danh sách này. **Bước thay nội dung bằng editor thích hợp để thử nhanh; để hệ thống tự động ghi file, nên dùng ghi atomic ở phần 9.**

Đợi cơ chế đồng bộ của file SD và một lần scrape, rồi chạy:

```promql
up{job="demo-file-sd"}
```

```promql
count(up{job="demo-file-sd"})
```

```promql
demo_uptime_seconds{job="demo-file-sd"}
```

Kỳ vọng: hai series `up` và hai series `demo_uptime_seconds`, mỗi series có `instance` khác nhau. `count(up{job="demo-file-sd"})` kỳ vọng là **2** khi cả hai targets đã được đồng bộ; giá trị `up` của mỗi target là 1 khi scrape thành công.

### Điều gì thật sự thay đổi?

```text
Trước:
  prometheus.yml --> file_sd/*.json --> demo-a:8000

Sau:
  prometheus.yml --> file_sd/*.json --> demo-a:8000
                               \-----> demo-b:8000
```

Tệp `prometheus.yml` giữ nguyên. Prometheus chỉ thay **tập target được discovery**, không khởi động lại server, không làm mất TSDB và không tạo lại rules. Một target mới thường bắt đầu có sample ngay sau những lần scrape đầu tiên, nhưng query `rate(...[5m])` có thể cần thêm dữ liệu để có kết quả.

### Thử loại bỏ target A

Để hiểu chiều ngược lại, thay tệp thành:

```json
[
  {
    "targets": ["demo-b:8000"],
    "labels": {
      "service": "demo",
      "env": "lab",
      "team": "platform"
    }
  }
]
```

Sau khi đồng bộ, chỉ B còn là target hiện hành. Dữ liệu lịch sử A không bị xóa ngay khỏi TSDB; nhưng A không còn được scrape, nên các series A có thể trở thành **stale** và biến mất khỏi instant queries. Đây là hành vi khác với A vẫn thuộc discovery nhưng endpoint hỏng (`up=0`).

## 8. Các cập nhật file không phải lúc nào cũng có hiệu lực ngay

File SD không phải một hệ thống message queue bảo đảm cập nhật trong thời gian cố định. Cần phân biệt:

1. **Thời điểm file được ghi trên host**.
2. **Thời điểm thay đổi xuất hiện trong filesystem của tiến trình Prometheus**.
3. **Thời điểm cơ chế watcher/refresh đọc và parse phiên bản mới**.
4. **Thời điểm target được tạo/gỡ sau relabeling**.
5. **Thời điểm scrape thành công và mẫu mới xuất hiện trong TSDB**.

Với `refresh_interval: 15s`, bạn có một chu kỳ làm mới định kỳ, còn file watcher có thể nhận sự kiện nhanh hơn. Tuy nhiên, latency thực tế còn phụ thuộc OS, bind mount, network filesystem, batch updater, áp lực tải và lịch scrape. **Đừng hứa “sửa file xong đúng 15 giây sau có metric”** trong runbook vận hành.

Nếu cần thời gian cập nhật chặt chẽ, hãy đo thời gian hội tụ thực tế, kiểm tra định kỳ API Targets và thiết kế SLA phù hợp; không suy diễn từ một tham số cấu hình.

### Tác động của file invalid/partial write

Một automation ghi trực tiếp vào file JSON như sau có rủi ro:

```text
Mở demo.json bằng chế độ truncate
 -> file tạm thời trống
 -> ghi từng phần nội dung JSON
 -> hoàn tất
```

Nếu Prometheus đọc vào lúc file trống hoặc JSON chưa đầy đủ, quá trình parse có thể thất bại và tạo khoảng sai lệch discovery. Cách tốt hơn là **tạo file tạm hợp lệ, kiểm tra, rồi thay thế file đích bằng thao tác rename/replace atomic** trên cùng filesystem, kết hợp cơ chế rollback.

## 9. Ghi target file theo cách atomic và có kiểm tra

Khi danh sách target được tạo từ CMDB, inventory hoặc hệ thống điều phối, tránh cho mỗi workflow ghi trực tiếp vào file đang được Prometheus đọc. Một publisher tốt có các bước:

1. Thu thập danh sách target từ nguồn sự thật đã xác định.
2. Chuẩn hóa địa chỉ và nhãn, giới hạn các giá trị cho phép.
3. Loại các bản ghi trùng địa chỉ/tập nhãn theo policy.
4. Sinh JSON/YAML đầy đủ vào file tạm **không khớp glob discovery**.
5. Kiểm tra cú pháp, schema, số lượng target và khác biệt trước/sau.
6. Ghi xuống đĩa theo khả năng filesystem, rồi **atomic replace** file đích.
7. Xác minh Prometheus đã áp dụng danh sách mới và có rollback khi bất thường.

### Ví dụ publisher Python dùng standard library

Tạo `publish_targets.py` tại thư mục lab. Script minh họa cập nhật danh sách thành **hai target**; bạn không cần chạy nó để hiểu nguyên tắc, nhưng có thể dùng thay thao tác sửa bằng editor ở phần 7.

```python
import json
import os
import tempfile
from pathlib import Path

destination = Path("targets/demo.json")

# Dữ liệu giả lập sau khi lấy từ inventory tin cậy.
groups = [
    {
        "targets": ["demo-a:8000", "demo-b:8000"],
        "labels": {
            "service": "demo",
            "env": "lab",
            "team": "platform",
        },
    }
]

# Kiểm tra cơ bản trước khi ghi.
if not isinstance(groups, list):
    raise ValueError("Discovery document must be a list")

for group in groups:
    targets = group.get("targets")
    labels = group.get("labels", {})
    if not isinstance(targets, list) or not targets:
        raise ValueError("Every lab group must contain targets")
    if not isinstance(labels, dict) or labels.get("env") != "lab":
        raise ValueError("Unexpected discovery labels")
    if len(targets) != len(set(targets)):
        raise ValueError("Duplicate targets within group")
    for target in targets:
        if not isinstance(target, str) or not target.endswith(":8000"):
            raise ValueError(f"Unexpected lab target: {target!r}")

destination.parent.mkdir(parents=True, exist_ok=True)

# Temp file nằm cùng directory/filesystem để os.replace có thể atomic.
# Phần mở rộng .tmp không khớp *.json trong file_sd_configs.
fd, temp_name = tempfile.mkstemp(
    prefix=".demo-",
    suffix=".tmp",
    dir=destination.parent,
)

try:
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
        json.dump(groups, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())

    # Replace đích sau khi toàn bộ nội dung đã được ghi.
    os.replace(temp_name, destination)
except BaseException:
    try:
        os.unlink(temp_name)
    except FileNotFoundError:
        pass
    raise

print(f"Published {destination}")
```

Đây là **mã lab, không phải inventory controller production**. Kiểm tra hậu tố `:8000` chỉ hợp với hai exporter trong bài. Ở production, cần parser/allowlist địa chỉ, giới hạn số target, kiểm tra nhãn, độ tin cậy nguồn, quyền ghi, kiểm soát đồng thời và bảo vệ khỏi dữ liệu không hợp lệ hoặc endpoint không mong muốn.

`os.replace` thường thay file đích atomically khi nguồn/đích cùng filesystem có hỗ trợ, nhưng khả năng/thời điểm quan sát sự kiện có thể khác với Docker Desktop, Windows, NFS và các filesystem khác. Với yêu cầu chống mất dữ liệu khi mất điện, còn cần xem xét `fsync` của thư mục và chiến lược backup; **atomic rename không tự đảm bảo mọi điều kiện durability**.

### Kiểm tra tệp JSON trước khi publish

Nếu sửa bằng tay, ở thư mục lab:

```bash
python -m json.tool targets/demo.json
```

Lệnh trên chỉ kiểm tra JSON parse được. Nó **không** kiểm tra endpoint có tồn tại, port có kết nối, nhãn có vi phạm hợp đồng hoặc target count có vượt ngân sách hay không. Kiểm tra semantic phải được thêm vào publisher/CI.

### Cập nhật đồng thời từ nhiều publisher

Nếu hai tiến trình ghi cùng `demo.json`, thao tác atomic trên từng file **không giải quyết được race điều phối**: bản viết sau có thể ghi đè bản trước. Dùng một chủ sở hữu duy nhất cho tập targets hoặc cơ chế lock/version/compare-and-swap ở nguồn dữ liệu. Một publisher nên ghi file mới từ **ảnh chụp đầy đủ của inventory**, không dùng chiến lược “mỗi script nối thêm một dòng JSON”.

## 10. Nhãn target, relabeling và danh tính time series

File SD chỉ sinh targets và nhãn ban đầu; tiếp theo Prometheus thực hiện **target relabeling**. Các nhãn nội bộ như `__address__` phục vụ việc tạo địa chỉ scrape; metadata nội bộ thường không tự được lưu vào series sau khi kết thúc relabeling.

Ví dụ:

```yaml
scrape_configs:
  - job_name: checkout-file-sd
    file_sd_configs:
      - files: ["/etc/prometheus/file_sd/checkout-*.json"]
    relabel_configs:
      - source_labels: [env]
        regex: prod
        action: keep
      - source_labels: [team]
        target_label: owner_team
        action: replace
```

Tại đây:

- Chỉ target có `env="prod"` được giữ lại. Nhãn này phải có trong target group.
- `owner_team` được sao chép từ `team`, giúp query theo chiều owner nếu thật sự cần.
- Nhãn `service`, `env`, `team` từ file có thể đi vào các series scrape, trừ khi relabeling thay/bỏ chúng.
- Nếu bạn đổi `env` hoặc `service` của một target, **danh tính các series từ target có thể đổi** ngay cả khi hostname và exporter không đổi.

Thực hành tốt hơn là chọn một nguồn sở hữu rõ ràng: automation/CMDB sở hữu `service`/`env`/`team`, exporter sở hữu nhãn nghiệp vụ như `route`/`method`/`code`. Tránh đặt cùng một nhãn với nhiều định nghĩa khác nhau ở instrumentation và file SD.

### Lỗi rất thường gặp: `keep` làm “biến mất” target

Giả sử bạn có:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

nhưng file discovery lại chứa `env="production"`. Target bị loại **trước khi scrape**. Điều này không tạo `up=0` như một scrape thất bại; target không còn trong tập active. Cần kiểm tra nhãn discovered và nhóm target đã bị drop tại API/GUI khi phiên bản Prometheus cung cấp thông tin đó.

Nếu muốn chuẩn hóa `production` thành `prod`, hãy thiết kế mapping nhất quán tại nguồn hoặc một relabel rule rõ ràng **trước** rule `keep`, rồi kiểm thử. Không âm thầm đổi danh mục nhãn giữa các môi trường vì Grafana/alerts có thể đang dùng selector cũ.

### Target relabeling khác metric relabeling

| Giai đoạn | Xử lý gì? | Ví dụ |
| --- | --- | --- |
| `relabel_configs` | Danh sách target/nhãn target **trước scrape** | Giữ targets có `env="prod"` |
| HTTP scrape | Đọc các mẫu metric từ `/metrics` | `checkout_requests_total{code="200"} 12` |
| `metric_relabel_configs` | Mẫu/nhãn metrics **sau scrape, trước ingest** | Bỏ những metric không cần lưu |
| PromQL | Dữ liệu đã ingest | `sum by(service)(rate(...[5m]))` |

Một bộ lọc `metric_relabel_configs` không ngăn Prometheus kết nối với target, cũng không chữa việc discovery tự bỏ target. Ngược lại, lọc bỏ target ở `relabel_configs` làm target không được scrape và không sinh `up=0` cho target đã bị loại.

## 11. Tránh trùng targets và hạn chế cardinality

Mỗi target được scrape có thể tạo hàng trăm hoặc hàng nghìn time series qua metrics do exporter công bố. Một thay đổi file SD làm số target tăng từ 10 lên 100 có thể khiến tài nguyên TSDB tăng đáng kể dù cấu hình chính không đổi.

Ước lượng sơ bộ:

```text
20 targets × 1.500 series/target = khoảng 30.000 series
80 targets × 1.500 series/target = khoảng 120.000 series
```

Đây là **ước lượng minh họa**. Số thực tế còn phụ thuộc bộ metric của exporter, labels, các sample chỉ xuất hiện khi có sự kiện, histogram buckets, relabeling và vòng đời target.

### Hai cách dễ tạo dữ liệu không mong muốn

1. **Cùng một target xuất hiện trong nhiều job** với tập nhãn khác nhau: Prometheus có thể scrape endpoint nhiều lần, tăng tải exporter và sinh series không cần thiết.
2. **Tên target thay đổi liên tục** dù trỏ tới cùng workload (`ip:port` thay theo từng rollout): label `instance` biến động, tạo churn và kéo dài lịch sử nhiều danh tính trong TSDB.

Nếu nhiều tệp cùng khai báo một target, hãy có chính sách deduplicate đầu vào và kiểm tra nhãn cuối cùng. Không giả định Prometheus sẽ tự cộng, gộp hoặc “sửa” mọi định nghĩa trùng. Đặc biệt tránh ép nhiều targets chia cùng nhãn `instance` khi labels không đủ phân biệt nguồn.

### Nhãn trong file SD phải có miền giá trị kiểm soát

Những nhãn hợp lý: `env`, `service`, `cluster`, `team`, `region` nếu các chiều này giúp lọc/nhóm dữ liệu và có danh mục quản lý. Những giá trị nên tránh: `request_id`, `trace_id`, `user_id`, URL có ID động hoặc một chuỗi error message tự do.

File SD là **một tầng thiết kế metric**, không chỉ danh sách IP. Mỗi nhãn mới có thể nhân số series; nếu automation đưa metadata thay đổi theo từng phiên chạy vào labels, có thể sinh high cardinality và churn kéo theo WAL, RAM, đĩa, remote_write và độ trễ truy vấn.

### Giám sát tăng trưởng sau khi cập nhật file

```promql
count(up{job="demo-file-sd"})
```

```promql
count by (service, env) (up{job="demo-file-sd"})
```

```promql
scrape_samples_scraped{job="demo-file-sd"}
```

```promql
prometheus_tsdb_head_series
```

Các biểu thức này trả kết quả khác nhau: `count(up)` đếm series target hiện diện (kể cả target DOWN vẫn có `up=0`); `scrape_samples_scraped` cho biết số mẫu exporter trả về; `prometheus_tsdb_head_series` là số series head của **toàn Prometheus**, không riêng một job. Phải quan sát cả dashboard nội bộ và raw target list để truy ra nguyên nhân tăng.

## 12. Khi xóa target: `up=0`, no-data và staleness là ba điều khác nhau

### Trường hợp A — Target còn trong file nhưng không scrape được

```text
targets/demo.json: ["demo-a:8000"]
demo-a container dừng hoặc port không kết nối được
=> target vẫn tồn tại trong discovery
=> sau scrape thất bại, up{instance="demo-a:8000"} = 0
```

Alert `up == 0` có thể phát hiện tình huống này nếu rule được nạp, đánh giá và Prometheus còn chạy.

### Trường hợp B — Target bị loại khỏi file discovery

```text
targets/demo.json: ["demo-b:8000"]
demo-a không còn trong tập target
=> Prometheus ngừng scrape demo-a
=> không có chuỗi up=0 đang hoạt động chỉ để thông báo "đã bị xóa"
=> các series cũ trở thành stale / không còn khớp instant query hiện hành
```

Không nên diễn giải “không thấy `up=0`” là “tất cả targets đều khỏe”. Đây là điểm đặc biệt quan trọng khi automation hoặc người quản trị có quyền **xóa target khỏi inventory**.

### Trường hợp C — Target có dữ liệu nhưng metric nghiệp vụ biến mất

Exporter vẫn có thể trả HTTP 200 (`up=1`) nhưng không xuất `checkout_requests_total` do đổi instrumentation, filter metric hoặc lỗi nhãn. Cần cảnh báo riêng cho **metric presence** hoặc kiểm tra thiết kế telemetry, không chỉ `up`.

| Hiện tượng | `up` | Khả năng quan sát | Cách phản ứng |
| --- | --- | --- | --- |
| Target khám phá được và scrape thành công | 1 | Metrics hiện diện nếu exporter phát | Kiểm tra nội dung và semantics metric |
| Target khám phá được nhưng scrape lỗi | 0 | Lỗi target cụ thể | Điều tra mạng, exporter, path, timeout |
| Target không còn được discovery | Series `up` của target vắng khỏi instant query | Có thể không có cảnh báo `up==0` | So với inventory kỳ vọng/expected target count |
| Scrape thành công nhưng metric bị mất | 1 | Metric nghiệp vụ không có | Điều tra instrumentation và metric relabel |

**Chú ý:** thời điểm series biến mất trong instant queries còn phụ thuộc staleness/lookback và lịch đánh giá. Dữ liệu lịch sử không bị xóa ngay lúc một target bị remove khỏi file SD; nó có thể vẫn truy vấn được ở quá khứ cho tới khi hết retention.

## 13. Thiết kế alert cho discovery và sức khỏe scrape

Với lab, một rule phát hiện exporter còn được discovery nhưng scrape thất bại:

```yaml
groups:
  - name: file-sd-lab
    interval: 15s
    rules:
      - alert: DemoTargetDown
        expr: up{job="demo-file-sd"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter được discovery nhưng scrape thất bại"
          description: "Kiểm tra target, endpoint /metrics và mạng Docker."
```

Rule này **không tự phát hiện toàn bộ** các trường hợp một target bị xóa khỏi file. Đối với lab vốn **mong đợi đúng hai target**, có thể dùng thêm:

```yaml
groups:
  - name: file-sd-inventory-lab
    interval: 15s
    rules:
      - alert: DemoTooFewDiscoveredTargets
        expr: |
          (count(up{job="demo-file-sd"}) or vector(0)) < 2
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Số target demo thấp hơn hai"
          description: "So file SD, target relabeling và số target kỳ vọng."
```

Đây là **ngưỡng cố định chỉ cho lab sau khi hoàn thành bước thêm B**. Khi mới khởi chạy lab và chỉ khai báo A, alert này sẽ phản ánh “thiếu target” theo ngân sách hai target. Trong production autoscaling, số replica có thể tăng/giảm hợp lệ; không nên hardcode `< 2` nếu nguồn sự thật không yêu cầu ít nhất hai.

Một thiết kế production tốt hơn thường dùng **desired target count** từ inventory/control plane, so sánh tập target được discovery với số/tập mong đợi và theo dõi sự mất hoàn toàn job. Nếu cần đối chiếu từng endpoint, có thể xuất một metric “expected target” từ hệ thống quản lý inventory với nhãn có kiểm soát rồi so bằng PromQL vector matching phù hợp.

### Không che dữ liệu vắng mặt bằng số 0 tùy tiện

Một panel Grafana không có series `up` vì job không còn trong discovery khác bản chất với panel có `up=0`. Dùng `or vector(0)` có ích **trong biểu thức cụ thể được thiết kế để đếm số target**, nhưng không nên thêm vào mọi truy vấn traffic/availability: nó có thể biến mất telemetry thành “giá trị bình thường”.

### Kiểm tra alert thực tế

Sau khi đưa rule vào `prometheus.yml` thông qua `rule_files`, cần validate/reload đúng quy trình. Việc sửa file SD **không reload** cấu hình rules; hai quy trình này khác nhau. Kiểm tra `/api/v1/rules`, `/alerts`, evaluation failures và Alertmanager khi dùng thông báo production. Nếu Prometheus ngừng hoạt động hoàn toàn, nó không thể tự đánh giá alert; cần giám sát từ hệ thống bên ngoài.

## 14. Kiểm tra cấu hình, file discovery và quy trình CI

Một pipeline phát hành file SD nên có hai bộ kiểm tra riêng:

**A. Thay cấu hình chính**: validate `prometheus.yml` và rules, sau đó mới reload.

**B. Thay danh sách target**: validate nội dung JSON/YAML, nhãn và endpoint, publish file nguyên vẹn, rồi kiểm tra target convergence. Không cần reload config nếu file đã nằm trong glob.

### Kiểm tra cấu hình chính

Trên host có `promtool` phù hợp phiên bản Prometheus:

```bash
promtool check config config/prometheus.yml
```

Với Compose lab, chạy công cụ từ image có các mount phù hợp:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

Lưu ý: `promtool check config` kiểm tra cấu hình Prometheus, không có nghĩa mọi file SD sẽ parse hợp lệ **trong tương lai** hoặc mọi endpoint đang truy cập được. Những tệp target được controller tạo sau lần kiểm tra cần validator và giám sát **riêng**.

### Kiểm tra JSON discovery

```bash
python -m json.tool targets/demo.json
```

Thêm kiểm tra nghiệp vụ trong CI/publisher:

| Kiểm tra | Vì sao cần? |
| --- | --- |
| Tài liệu là list các target groups | Đúng schema file SD |
| Mỗi group có `targets` và `labels` hợp lệ | Tránh lỗi parse/nhãn thiếu |
| Host/port nằm trong inventory/allowlist | Tránh scrape nhầm endpoint |
| Target count trong ngân sách hợp lệ | Phát hiện inventory rỗng đột ngột hoặc nổ cardinality |
| Không có trùng mục tiêu không mong muốn | Tránh scrape thừa/va chạm danh tính |
| `env`, `service`, `team` đúng danh mục | Tránh nhãn đổi danh tính và lỗi relabel |
| Temp file không khớp glob | Tránh watcher đọc file chưa hoàn tất |
| Kết quả API Targets hội tụ sau publish | Xác minh dữ liệu đã được nạp, không chỉ file được ghi |

### Kiểm tra trong CI/CD

```mermaid
flowchart LR
    A["Inventory snapshot"] --> B["Generate + validate target groups"]
    B --> C["Check diff, duplicate, limits"]
    C --> D["Write temp file + atomic replace"]
    D --> E["Observe discovery targets / up"]
    E -->|PASS| F["Record revision"]
    E -->|FAIL| G["Rollback target file + investigate"]
```

Đối với hệ thống nhiều instance Prometheus, mỗi replica phải nhận cùng phiên bản file target phù hợp khi tổ chức yêu cầu chúng scrape cùng inventory. Không nghĩ rằng thay một file trên host A sẽ tự động cập nhật host B. Dùng distribution/config management có tính nhất quán phù hợp và theo dõi độ trễ cập nhật giữa replicas.

## 15. Bảo mật khi target files do automation tạo

File SD trao quyền ảnh hưởng tới nơi Prometheus gửi HTTP requests. Nếu một nguồn không tin cậy có thể tự điền `targets`, nó có thể khiến Prometheus cố kết nối các địa chỉ nội bộ hoặc dịch vụ không được phép. Đây là lý do target file cũng phải được quản lý như **đầu vào cấu hình có mức độ tin cậy cao**.

Những biện pháp thực tế:

1. **Giới hạn quyền ghi** target directory cho publisher đáng tin; Prometheus chỉ cần quyền đọc.
2. Kiểm tra/allowlist hostname, port, scheme và môi trường; không cho một giá trị tùy ý từ người dùng trở thành `targets`.
3. Không đưa token, mật khẩu, email hoặc dữ liệu cá nhân vào nhãn. Labels có thể lộ qua API, TSDB và hệ thống remote storage.
4. Khi cần auth/TLS cho exporters, quản lý credentials bằng cơ chế bí mật được phép; không nhúng thông tin xác thực vào địa chỉ `host:port` trong file SD.
5. Phân tách inventory production và staging bằng namespace/thư mục/ACL và `env` nhất quán, tránh một cập nhật lab làm thay đổi targets production.
6. Xem xét DNS, network policies, firewall và quyền truy cập của Prometheus container; không giả định mọi target nội bộ đều an toàn để scrape.
7. Theo dõi audit trail: ai/automation nào đã publish, vào thời điểm nào, thay đổi từ bao nhiêu target thành bao nhiêu target.
8. Có quy trình thu hồi và rollback khi một target file bị sửa ngoài dự kiến.

Nếu một file discovery được tạo từ Kubernetes, Consul, cloud API hoặc CMDB, file SD chỉ là **adapter** giữa nguồn quản lý đó và Prometheus. Hệ thống nguồn chịu trách nhiệm inventory và tính nhất quán; file SD không tự thêm auth hay đảm bảo cập nhật đúng sự thật.

## 16. Runbook khi file SD không cập nhật hoặc scrape mất dữ liệu

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Thêm target vào file nhưng trang Targets không đổi | File không khớp glob, sai path/container mount | So `file_sd_configs.files`, tên file và Docker mount |
| Sau khi sửa file, discovery bị lỗi | JSON/YAML thiếu, editor ghi dở, nhãn sai kiểu | Validate tệp, xem logs, dùng atomic replace |
| File đúng trên host nhưng Prometheus không thấy | Host mount khác container, quyền đọc, bind mount không cập nhật | Kiểm tra mounts, trạng thái file trong môi trường Prometheus |
| Tên target xuất hiện nhưng `up=0` | DNS, port, mạng, exporter chưa chạy, sai path/scheme/TLS | Xem `lastError` trong API Targets, thử kết nối từ network của Prometheus |
| Target mới biến mất sau relabeling | Rule `keep`/`drop` hoặc source label thiếu/giá trị không khớp | So discovered labels và final labels; xem target đã drop |
| `up=1` nhưng không thấy metric nghiệp vụ | Exporter không phát metric, đổi tên, metric relabel drop | So response `/metrics` với PromQL và config relabel |
| Mất target nhưng không có alert `up==0` | Target bị remove khỏi discovery, không còn series `up` | So expected inventory, dùng missing-target alert riêng |
| Alert liên tục firing sau autoscale | Hardcode expected replica count hoặc label churn | Thiết kế desired target count động và điều kiện ổn định |
| `count(up)` tăng sau mỗi lần cập nhật | Duplicates giữa files/jobs, target tạm chưa bị xóa | Kiểm tra inventory, glob và job definitions |
| `prometheus_tsdb_head_series` tăng đột biến | Quá nhiều targets hoặc labels động | Kiểm tra series/target và nhãn thêm mới |
| Thêm target nhưng `rate` rỗng | Counter vừa bắt đầu, chưa đủ mẫu | Đợi đủ scrape mẫu và kiểm tra `up`, raw series |
| Chỉnh `prometheus.yml` rồi file SD không như mong đợi | Chưa reload config hoặc reload thất bại | `promtool check config`, reload metrics và API status/config |
| Chỉnh file qua shared network filesystem bị trễ | Watcher không nhận sự kiện kịp hoặc refresh chậm | Kiểm tra refresh, mount propagation, thời gian hội tụ thực tế |

### Quy trình điều tra theo tầng

**Bước 1 — Nguồn:** inventory có target này không, bản snapshot/revision nào được publish, file JSON/YAML đã hợp lệ chưa?

**Bước 2 — Đường dẫn:** pattern `files` có khớp tên file, thư mục có được mount/readable trong **Prometheus container** không?

**Bước 3 — Discovery:** xem API `/api/v1/targets?state=any` để phân biệt nhãn ban đầu với nhãn cuối. Target có bị `keep/drop` không?

**Bước 4 — Scrape:** nếu target active, xem `up` và lỗi scrape. `up=0` hướng tới network/exporter/HTTP, không phải lỗi TSDB.

**Bước 5 — Metrics:** nếu `up=1` mà không có metric, đối chiếu exporter `/metrics`, `metric_relabel_configs` và selectors PromQL.

**Bước 6 — Rules/Grafana:** kiểm tra recording/alerting rules và dashboard còn dùng nhãn `job`, `service`, `env` đúng hay không.

**Bước 7 — Tài nguyên:** nếu targets tăng nhanh, theo dõi số series, sample scrape, TSDB head, WAL và thời gian scrape. Đặt ngân sách theo quy mô thực tế.

### Đừng thử sửa những thứ không liên quan

- Không tăng `--storage.tsdb.retention.time` để chữa một target `DOWN`.
- Không xoá WAL hay block khi target biến mất; lịch sử TSDB không phải nguyên nhân gây thiếu target discovery.
- Không bật `--web.enable-admin-api` chỉ để “làm mới” file SD.
- Không thêm `or vector(0)` vô điều kiện vào các panel nhằm che đi lỗi thiếu metric.
- Không restart Prometheus mỗi lần file discovery thay đổi nếu cơ chế file SD đang hoạt động bình thường; trước hết xác minh watcher, refresh và format file.

## 17. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Chọn cấu trúc đúng

Trong ba tệp dưới đây, đâu là cấu trúc phù hợp cho file SD?

**A:**

```json
{"targets": ["a:9100", "b:9100"], "labels": {"env": "prod"}}
```

**B:**

```json
[
  {
    "targets": ["a:9100", "b:9100"],
    "labels": {"env": "prod"}
  }
]
```

**C:**

```json
["a:9100", "b:9100"]
```

**Đáp án:** B. Root phải là danh sách target groups, mỗi group có `targets` và nhãn tùy chọn. A thiếu mảng bao ngoài, C không trình bày các target groups theo schema.

### Bài 2 — Có cần reload không?

Một job có:

```yaml
file_sd_configs:
  - files: ["/etc/prometheus/file_sd/checkout-*.json"]
    refresh_interval: 30s
```

Người vận hành thêm `checkout-d.json` vào thư mục đã mount, file hợp lệ, tên khớp glob. Có cần gửi SIGHUP?

**Đáp án:** không, vì file SD theo dõi tệp khớp pattern; danh sách target được cập nhật độc lập. Nhưng phải kiểm tra file đã được Prometheus đọc, target đi qua relabeling và có scrape thành công; không khẳng định thời gian phát hiện chính xác bằng một số giây cứng.

### Bài 3 — Mất target nhưng không có cảnh báo

Sau khi bỏ `checkout-a:9100` khỏi file SD, metric `up{instance="checkout-a:9100"}` không còn ở instant query; alert `up == 0` không firing. Đây có phải bug?

**Đáp án:** không nhất thiết. Target đã bị remove nên không còn `up` hiện hành của target ấy để so sánh bằng 0. Muốn phát hiện **mất target không mong đợi**, cần tập target/replica kỳ vọng được giám sát riêng và đối chiếu với discovery. Lịch sử chuỗi có thể vẫn nằm trong TSDB đến khi hết retention.

### Bài 4 — Đánh giá một bộ lọc relabel

Config:

```yaml
relabel_configs:
  - source_labels: [env]
    regex: prod
    action: keep
```

File SD chứa `env="production"`. Tại sao target mất?

**Đáp án:** `keep` chỉ giữ giá trị khớp `prod`; `production` bị loại **trước scrape**. Chuẩn hóa tên môi trường tại nguồn hoặc ở relabeling với thứ tự phù hợp, kiểm tra discovered/final labels và các dashboard selectors liên quan.

### Bài 5 — Thiết kế publisher tránh partial write

Một script làm:

```python
with open("targets/demo.json", "w") as f:
    f.write(json_content)
```

Vì sao cần cải tiến?

**Gợi ý:** mode `"w"` truncate tệp ngay lập tức; watcher có thể đọc giữa lúc file chưa hoàn tất. Ghi vào file tạm khác glob, kiểm tra nội dung rồi `os.replace` trên cùng filesystem; cần xử lý đồng thời, permission, rollback và kiểm tra hội tụ. Atomic replace không thay thế kiểm thử cú pháp và sức khỏe targets.

### Bài 6 — Tính ngân sách tác động tới TSDB

Một job đang scrape 40 exporters, mỗi exporter trung bình công bố 2.000 series. Automation tăng lên 150 exporters mà không đổi bộ metric.

```text
Trước: 40 × 2.000 = khoảng 80.000 series
Sau:  150 × 2.000 = khoảng 300.000 series
Tăng thêm: khoảng 220.000 series
```

**Câu hỏi:** ngoài dung lượng TSDB, cần kiểm tra điều gì?

**Gợi ý:** I/O scrape và HTTP timeouts, mạng, CPU/memory, cardinality nhãn, WAL, compaction, recording rule evaluation, remote_write, biểu đồ Grafana và alert thresholds. Đây là ước lượng đơn giản, số series thực tế phụ thuộc các labels và mẫu có xuất hiện hay không.

### Bài 7 — Tách ba loại hành động

Phân loại:

1. Thêm `demo-c:8000` vào `targets/demo.json`.
2. Đổi `scrape_interval` từ 10s thành 5s trong `prometheus.yml`.
3. Đổi `--storage.tsdb.retention.time` từ 15d thành 30d trong Compose.

**Đáp án:** (1) cập nhật file SD, không reload config chính; (2) sửa cấu hình chính, validate rồi reload; (3) đổi command-line flag, cần tạo lại/restart tiến trình theo quy trình, không chỉ gửi SIGHUP.

### Bài 8 — Thiết kế alert cho inventory có autoscaling

Đội vận hành muốn cảnh báo nếu một Pod mất khỏi discovery nhưng Pod count hợp lệ thay đổi từ 3 đến 20 theo autoscaling. Có nên dùng `count(up) < 20`?

**Đáp án:** không. Ngưỡng cố định 20 sẽ tạo cảnh báo giả mỗi khi autoscaler giảm hợp lệ. Cần lấy **desired/current expected targets** từ nguồn có thẩm quyền, so với discovered targets theo nhãn phù hợp, thêm thời gian ổn định và xử lý các giai đoạn rolling deployment. Alert `up == 0` tiếp tục dùng để phát hiện **target đã discover nhưng scrape thất bại**.

## 18. Checklist vận hành file SD và tổng kết

Trước khi dùng file SD cho một job quan trọng:

- [ ] `prometheus.yml` khai báo đúng `file_sd_configs.files` và `refresh_interval`.
- [ ] Các tệp discovery là danh sách target groups hợp lệ; target addresses và labels theo schema.
- [ ] Pattern chỉ khớp đúng vùng inventory cần thiết, không dùng glob đệ quy theo giả định.
- [ ] Trong container, đường dẫn target file tồn tại và readable; volume nên mount read-only cho Prometheus.
- [ ] Automation publisher có nguồn dữ liệu đáng tin, validation, chống trùng, ngân sách cardinality và một chủ sở hữu cập nhật.
- [ ] Publisher ghi temp file không khớp glob rồi thay thế nguyên vẹn; có phương án rollback.
- [ ] Các nhãn `service`, `env`, `team` ổn định; relabel `keep/drop` đã được thử với giá trị thực.
- [ ] Có kiểm chứng sau publish bằng API Targets, `up` và metric nghiệp vụ, không chỉ dựa vào file trên host.
- [ ] Đã phân biệt target mất khỏi discovery, target `up=0` và metric nghiệp vụ thiếu khi `up=1`.
- [ ] Cảnh báo missing target dựa trên expected inventory hoặc chính sách số lượng mục tiêu hợp lý.
- [ ] Đã theo dõi sample scrape, series count, head TSDB và churn khi tăng số targets.
- [ ] Quyền truy cập file và network scrape được giới hạn; không đưa secrets hoặc thông tin nhạy cảm vào nhãn.
- [ ] Biết rõ thay đổi nào chỉ sửa file SD, thay đổi nào yêu cầu reload `prometheus.yml`, và thay đổi nào yêu cầu restart.

**Kết luận:** `file_sd_configs` là một cơ chế đơn giản nhưng mạnh để tách **danh sách endpoint cần scrape** khỏi **quy tắc thu thập**. Khi ứng dụng/đội platform cập nhật file JSON/YAML hợp lệ, Prometheus có thể tự đồng bộ targets mà không phải chỉnh sửa cấu hình chính. Để vận hành đáng tin cậy, cần kết hợp file watcher/refresh với ghi file atomic, schema/label contract, kiểm tra mục tiêu sau relabeling, cảnh báo đúng cho no-data và bảo vệ tài nguyên TSDB. Khi làm tốt, file SD trở thành một cầu nối rõ ràng giữa inventory tự động và pipeline **discovery → scrape → TSDB → PromQL → rules → Grafana** của Prometheus.
