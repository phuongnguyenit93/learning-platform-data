# Tổ chức thư mục cấu hình, quy tắc và dữ liệu cho môi trường thử nghiệm Prometheus

## Mục tiêu và phạm vi

Trong chương **Cài đặt** của module `OBSERVABILITY_METRICS_PROMETHEUS`, mục tiêu của bài này là xây dựng một môi trường thử nghiệm Prometheus có cấu trúc thư mục rõ ràng: biết **file nào do người vận hành quản lý**, **file nào Prometheus tự sinh**, cách mount chúng vào container và cách kiểm chứng một thay đổi cấu hình trước khi dùng.

Sau bài học, bạn có thể:

1. Thiết kế bố cục tách biệt `prometheus.yml`, file **recording/alerting rules**, inventory targets, dữ liệu TSDB và tài liệu lab.
2. Tạo môi trường thực hành bằng Docker Compose với Prometheus tự scrape chính nó, ghi dữ liệu vào volume riêng và nạp rules từ thư mục riêng.
3. Phân biệt ba đường dẫn: **đường dẫn trên máy chủ**, **đường dẫn bên trong container** và **đường dẫn của TSDB**; tránh lỗi “file not found”, mount sai vị trí hoặc mất dữ liệu.
4. Kiểm tra YAML, rule files, target discovery, nhịp scrape, kết quả PromQL, tính bền vững của dữ liệu sau khi khởi động lại.
5. Biết cách mở rộng bố cục sang Grafana, nhiều exporters và service discovery, đồng thời tránh đẩy dữ liệu runtime hay thông tin nhạy cảm lên Git.

Đây là **lab cho máy cá nhân/VM thử nghiệm**. Ví dụ sử dụng Docker Compose và chỉ mở cổng Prometheus tại loopback `127.0.0.1:9090` của máy host. Không cần cài thêm exporter hoặc Alertmanager để chạy cấu hình khởi đầu.

## 1. Vì sao phải tách cấu hình, quy tắc và dữ liệu?

Prometheus làm nhiều việc: scrape targets qua các job đã cấu hình, dùng nhãn để xác định chuỗi thời gian, ghi samples vào TSDB, thực thi PromQL theo yêu cầu hoặc qua recording/alerting rules, rồi phục vụ Grafana hay chuyển alert tới Alertmanager.

Các hoạt động này liên quan chặt chẽ nhưng có vòng đời file khác nhau:

| Thành phần | Được ai quản lý? | Nguồn thay đổi | Có nên đưa vào Git? |
| --- | --- | --- | --- |
| `prometheus.yml` | Người quản trị | Job, discovery, relabeling, interval, rule file pattern, cấu hình liên quan đến lưu trữ | **Có**, sau khi tách credential |
| `rules/*.rules.yml` | Người quản trị | Recording và alerting rules, ngưỡng, `for`, nhãn, annotation | **Có**, nên review và kiểm tra |
| `targets/*.yml` | Người quản trị hoặc công cụ discovery | Địa chỉ endpoint và nhãn target của file-based discovery | **Có thể**, với target tĩnh của lab; đừng ghi secret |
| `compose.yaml` | Người quản trị lab | Image, cổng, mount, volume, args khởi động | **Có** |
| Thư mục TSDB `/prometheus` | Chính Prometheus ghi | WAL, head chunks, block, index, metadata, lockfile | **Không**; bảo vệ như dữ liệu database |
| Dashboard JSON / provisioning Grafana | Người quản trị | Datasource, bảng điều khiển, alert visualization | **Có** nếu loại bỏ credential |
| `.env` chứa secret (nếu có) | Người vận hành/secret manager | Mật khẩu, token hoặc thông số môi trường | **Không** nếu có secret |

Hai nguyên tắc nền tảng:

- **Cấu hình và rules có thể đọc, review, kiểm thử, triển khai lại.** TSDB là dữ liệu runtime. Không sửa thủ công file trong WAL hoặc block; thay đổi một file YAML không được thực hiện bằng cách “dọn” database.
- **Đường dẫn cần được giải thích theo môi trường thực thi.** File `./rules/alerts.rules.yml` trên host không tự động tồn tại tại `/etc/prometheus/rules/alerts.rules.yml` trong container nếu chưa mount đúng.

## 2. Bố cục thư mục đề xuất

Tạo một thư mục gốc riêng cho lab:

```text
prometheus-lab/
├── compose.yaml
├── config/
│   ├── prometheus.yml
│   └── targets/                      # tùy chọn: file-based service discovery
│       └── README-optional.txt      # không cần tạo cho lab khởi đầu
├── rules/
│   ├── recording.rules.yml
│   └── alerts.rules.yml
├── dashboards/                       # tùy chọn: JSON dashboard Grafana
├── data/                             # chỉ dùng nếu chạy binary trên host/bind mount
└── .gitignore
```

**Trong lab Docker Compose bên dưới**, TSDB sẽ nằm trong **Docker named volume `prometheus_tsdb`**, nên thư mục host `data/` không cần tạo. Nó được vẽ để minh họa phương án khác khi chạy Prometheus binary trực tiếp hoặc chủ động bind-mount data vào máy host. Hai phương án lưu trữ không nên được dùng cùng lúc cho một Prometheus process.

### Ánh xạ đường dẫn

| Host (tương đối với `compose.yaml`) | Bên trong container Prometheus | Mục đích |
| --- | --- | --- |
| `./config/prometheus.yml` | `/etc/prometheus/prometheus.yml` | Cấu hình chính |
| `./rules/recording.rules.yml` | `/etc/prometheus/rules/recording.rules.yml` | Recording rules |
| `./rules/alerts.rules.yml` | `/etc/prometheus/rules/alerts.rules.yml` | Alerting rules |
| Named volume `prometheus_tsdb` | `/prometheus` | TSDB: WAL, head, blocks |
| `./config/targets/*.yml` (nếu có) | `/etc/prometheus/targets/*.yml` | File-based discovery |

Khi viết `rule_files` trong `prometheus.yml`, dùng đường dẫn mà **tiến trình Prometheus bên trong container nhìn thấy**, chẳng hạn `/etc/prometheus/rules/*.rules.yml`, thay vì đường dẫn của Windows như `C:\lab\rules`.

```mermaid
flowchart LR
    subgraph Host["Host: prometheus-lab/"]
        A["config/prometheus.yml"]
        B["rules/*.rules.yml"]
        C[("Docker named volume<br/>prometheus_tsdb")]
        D["compose.yaml"]
    end
    subgraph Container["Container: prometheus"]
        E["/etc/prometheus/prometheus.yml"]
        F["/etc/prometheus/rules/*.rules.yml"]
        G[("/prometheus<br/>TSDB")]
        H["Prometheus process"]
    end
    A -->|"read-only bind mount"| E
    B -->|"read-only bind mount"| F
    C <-->|"persistent volume"| G
    D -->|"runtime configuration"| H
    E --> H
    F --> H
    H -->|"read + write"| G
```

## 3. Tạo cấu trúc thư mục trên host

Mở terminal trong thư mục dành cho bài thực hành. Ví dụ trên **PowerShell** (Windows):

```powershell
New-Item -ItemType Directory -Force -Path .\prometheus-lab
Set-Location .\prometheus-lab
New-Item -ItemType Directory -Force -Path .\config, .\rules
```

Trên Linux/macOS với shell tương thích POSIX:

```bash
mkdir -p prometheus-lab/config prometheus-lab/rules
cd prometheus-lab
```

Tạo những file đúng tên theo các code block ở phần tiếp theo. Không cần tạo thư mục `data/` trong ví dụ dùng named volume.

**Lưu ý khi dùng Windows và Docker Desktop:** shell chạy trên Windows nhưng đường dẫn như `/etc/prometheus`, `/prometheus` là đường dẫn Linux **bên trong container**. Docker Compose ánh xạ host `./config`, `./rules` từ thư mục chứa `compose.yaml` sang các đường dẫn này.

## 4. File chính: `config/prometheus.yml`

Đây là nội dung đầy đủ cho lab khởi đầu:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

# Các bản Prometheus hiện hành hỗ trợ retention trong YAML.
# Nếu dùng phiên bản cũ không hỗ trợ khối này, kiểm tra tài liệu
# đúng phiên bản và chuyển cấu hình retention sang cờ phù hợp.
storage:
  tsdb:
    retention:
      time: 3d

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    metrics_path: /metrics
    static_configs:
      - targets:
          - localhost:9090
        labels:
          env: lab
          component: prometheus
```

### Ý nghĩa của từng khối

**`global`** quy định scrape khoảng mỗi 15 giây, timeout 10 giây, và mặc định đánh giá rule khoảng mỗi 30 giây. Rule group có thể đặt `interval` riêng. Đừng nhầm các interval này với lịch refresh của Grafana hay `step` của range query.

**`storage.tsdb.retention.time`** đặt retention thời gian ba ngày cho bản Prometheus hỗ trợ cấu hình runtime này. Prometheus có thể ghi nhiều hoặc ít dữ liệu tùy số series và interval. Retention không phải giới hạn cứng về dung lượng tổng của cả WAL/head; cần đo disk thực tế. Các cờ `--storage.tsdb.retention.time` và `--storage.tsdb.retention.size` từng phổ biến nhưng đã được đánh dấu deprecated trong tài liệu dòng phiên bản hiện hành; khi dùng phiên bản khác hãy đối chiếu tài liệu tương ứng.

**`rule_files`** chỉ dẫn Prometheus nạp mọi file kết thúc bằng `.rules.yml` trong thư mục đã mount. Với pattern này, tên `recording.rules.yml` và `alerts.rules.yml` đều khớp. Nếu đặt file `alert.yml` thì file đó **không khớp pattern**, sẽ không được nạp.

**`scrape_configs`** tạo job tự scrape Prometheus tại `localhost:9090` **từ bên trong chính container**. Đây là ví dụ thích hợp vì Prometheus tự xuất metrics tại `/metrics`, không cần node-exporter để bắt đầu. Nhãn `env` và `component` được gắn vào dữ liệu của job để minh họa label design; chúng có cardinality thấp.

### Vì sao có cả cấu hình file và cờ khởi động?

Prometheus nhận hai nhóm cấu hình:

- `--config.file` xác định file YAML chính; cùng với YAML, đây là nơi khai báo scrape/discovery, rule files, các tham số reload được hỗ trợ.
- `--storage.tsdb.path` là cờ khởi động xác định nơi Prometheus lưu database; ví dụ container dùng `/prometheus`. Việc đổi vị trí lưu trữ thường cần khởi động/recreate service với mount phù hợp.

Đường dẫn storage **không phải `rule_files`** và cũng không phải thư mục đặt YAML. Không dời `prometheus.yml` vào nơi TSDB đang được ghi.

## 5. Recording rules: `rules/recording.rules.yml`

Tạo file:

```yaml
groups:
  - name: lab-recording
    interval: 30s
    rules:
      - record: job:prometheus_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(prometheus_http_requests_total{job="prometheus"}[5m])
          )
        labels:
          source: prometheus-lab
```

Rule này lấy counter số HTTP request nội bộ của Prometheus, tính tốc độ trung bình trong cửa sổ 5 phút và tổng hợp theo `job`. Recording rule sẽ ghi thêm một metric mới `job:prometheus_http_requests:rate5m` vào **cùng TSDB**, tại các thời điểm nhóm rule được đánh giá.

Dùng rule cho mục đích thực hành:

- Sau khi mới khởi động, cửa sổ `[5m]` chưa có đủ các samples cần thiết; kết quả có thể rỗng trong thời gian ngắn. Chờ hệ thống thu thập thêm dữ liệu trước khi kết luận rule lỗi.
- `sum by (job) (rate(...[5m]))` tính `rate` **trước** khi cộng các series counter, giúp xử lý counter reset đúng hơn so với cộng counter trước.
- Nếu phiên bản Prometheus thay đổi tên/nhãn metric tự giám sát, hãy truy vấn metric gốc bằng PromQL trước khi kết luận rule đang hoạt động. Lab được xây dựng theo metric tự scrape thông dụng.

Để biểu diễn khác biệt giữa data model và cấu trúc thư mục, recording metric **không lưu vào một file YAML kết quả**: YAML chỉ định nghĩa phép tính, còn mẫu output được Prometheus ghi vào TSDB.

## 6. Alerting rules: `rules/alerts.rules.yml`

Tạo file:

```yaml
groups:
  - name: lab-alerts
    interval: 30s
    rules:
      - alert: PrometheusSelfScrapeFailed
        expr: up{job="prometheus"} == 0
        for: 1m
        labels:
          severity: warning
          env: lab
        annotations:
          summary: "Prometheus không tự scrape được chính nó"
          description: "Target self-scrape của job prometheus trả up=0."

      - alert: PrometheusRuleEvaluationMissed
        expr: |
          increase(prometheus_rule_group_iterations_missed_total[10m]) > 0
        for: 1m
        labels:
          severity: warning
          env: lab
        annotations:
          summary: "Một rule group đã bỏ lỡ lịch đánh giá"
```

File này giúp học về **lifecycle** của alert:

1. Prometheus đọc biểu thức theo lịch `interval` của group.
2. Khi biểu thức trả series phù hợp, một alert được tạo; `for: 1m` giữ nó ở `pending` trước khi chuyển thành `firing` nếu điều kiện vẫn đúng.
3. Trạng thái xem được ở trang `/alerts` hoặc qua API. **Lab chưa cấu hình Alertmanager**, nên không có thông báo email/Slack dù có alert firing.

Lưu ý trường hợp tự scrape thất bại: nếu cả tiến trình Prometheus dừng hoàn toàn, chính Prometheus sẽ **không còn chạy rule** để tự báo sự cố. Trong môi trường thật cần quan sát health từ bên ngoài hoặc một hệ giám sát độc lập. Rule `up==0` hữu ích khi job vẫn được biết nhưng scrape bị lỗi trong khi tiến trình còn chạy.

File recording và alerting được tách riêng để có thể review, thay đổi và kiểm tra độc lập. Việc tách file **không tạo hai TSDB**; kết quả recording vẫn được ghi chung vào Prometheus đang chạy.

## 7. Docker Compose: `compose.yaml`

Tạo file ở **gốc** `prometheus-lab/`:

```yaml
services:
  prometheus:
    image: prom/prometheus:latest
    container_name: prometheus-lab
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - ./rules:/etc/prometheus/rules:ro
      - prometheus_tsdb:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    restart: unless-stopped

volumes:
  prometheus_tsdb:
```

**Vì sao các dòng này cần thiết?**

- `image` dùng Prometheus chính thức. `latest` thuận tiện cho lab; để tái hiện kết quả, nên **pin một phiên bản ổn định đã kiểm tra hoặc image digest** trong repository của nhóm. Đừng lấy số phiên bản minh họa trong bài làm cam kết hỗ trợ vô thời hạn.
- `127.0.0.1:9090:9090` chỉ publish HTTP API/UI ra loopback host. Phía trong container, Prometheus vẫn nghe `0.0.0.0:9090` để container khác cùng mạng truy cập nếu cần.
- `:ro` gắn cấu hình và rules **chỉ đọc** cho container, giảm khả năng tiến trình vô tình thay đổi cấu hình. Bạn vẫn sửa các file đó trên host.
- `prometheus_tsdb:/prometheus` gắn một **named volume có thể ghi**; Prometheus tạo WAL, blocks và index trong đó. Named volume tồn tại qua việc recreate container thông thường.
- `command` chỉ định rõ các cờ cần dùng; khi ghi đè command mặc định của image, bạn phải cung cấp lại những cờ khởi động cần thiết cho môi trường của mình.
- Không bật `--web.enable-lifecycle` trong lab này. Tính năng HTTP reload/quit mặc định không mở; khi cần cập nhật YAML ta có thể restart/recreate service sau khi kiểm tra.

Nếu máy đã có dịch vụ khác chiếm cổng 9090, thay **phần cổng host** của mapping, ví dụ `"127.0.0.1:19090:9090"`, rồi truy cập `http://127.0.0.1:19090`. **Không đổi** target self-scrape `localhost:9090` trong container theo cổng host mới.

## 8. Kiểm tra trước khi khởi chạy

Trong thư mục `prometheus-lab/` (cùng nơi với `compose.yaml`):

**Bước 1 — Kiểm tra Compose:**

```bash
docker compose config
```

Lệnh phải phân tích được cấu trúc Compose. Nó không tự chứng minh nội dung Prometheus YAML/PromQL là đúng.

**Bước 2 — Kiểm tra file cấu hình Prometheus bằng `promtool` trong image:**

```bash
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

**Bước 3 — Kiểm tra từng file rules:**

```bash
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check rules /etc/prometheus/rules/recording.rules.yml /etc/prometheus/rules/alerts.rules.yml
```

Hai lệnh dùng cùng volumes khai báo trong Compose. Lệnh `check config` kiểm tra cấu hình và các file được tham chiếu theo khả năng của promtool; `check rules` giúp nhìn lỗi YAML hoặc biểu thức/rule rõ ràng hơn. Nếu container image chưa có sẵn, Docker sẽ cần tải image qua mạng.

**Bước 4 — Chạy Prometheus:**

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=50 prometheus
```

Nếu log báo không mở được `/etc/prometheus/prometheus.yml`, hoặc không tạo được `/prometheus`, kiểm tra thứ tự: file host tồn tại, mount đúng đường dẫn, quyền đọc cấu hình, quyền ghi volume.

**Bước 5 — Kiểm tra readiness qua HTTP:**

```bash
curl -fsS http://127.0.0.1:9090/-/ready
```

Mở trình duyệt tại `http://127.0.0.1:9090`, vào trang **Status → Targets** và kiểm tra job `prometheus` ở trạng thái `UP` sau ít nhất một lần scrape. Trong một số bản giao diện, đường dẫn Targets là `/targets` và Rules là `/rules`.

Các endpoint có ích:

| Endpoint | Điều muốn xác minh |
| --- | --- |
| `/-/healthy` | Tiến trình HTTP còn sống (health); không khẳng định scrape thành công |
| `/-/ready` | Server sẵn sàng phục vụ truy vấn |
| `/api/v1/targets` | Target active và trạng thái scrape |
| `/api/v1/rules` | Các recording/alerting rules đã nạp và lỗi đánh giá |
| `/api/v1/query?query=up` | Truy vấn PromQL tức thời |
| `/metrics` | Các metric tự xuất của Prometheus |

Bạn cũng có thể chạy từng biểu thức ở mục **Query**:

```promql
up{job="prometheus"}
prometheus_build_info
prometheus_tsdb_head_series
prometheus_rule_group_iterations_missed_total
job:prometheus_http_requests:rate5m
```

Sau khi self-scrape bắt đầu, `up{job="prometheus"}` thường bằng `1`. Recording metric có thể xuất hiện muộn hơn do cần đủ mẫu cho cửa sổ `rate[5m]` và phải chờ lịch evaluation. Đừng coi khoảng trống ban đầu là lỗi TSDB.

## 9. TSDB nằm ở đâu và có những gì?

Prometheus lưu sample vào **TSDB cục bộ**, tách khỏi YAML của người vận hành. Trong mô hình Docker Compose trên, `--storage.tsdb.path=/prometheus` trỏ tới named volume `prometheus_tsdb`.

Cấu trúc thư mục dữ liệu do Prometheus tự sinh thường gần như:

```text
/prometheus/
├── wal/                        # write-ahead log, ghi dữ liệu mới
│   ├── 00000000...
│   └── checkpoint.000...
├── chunks_head/                # dữ liệu chunks của phần head
├── 01.../                      # một block TSDB có ULID
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones              # có thể có, tùy block
└── lock                        # file khóa, khi server sử dụng storage
```

Các file thực tế xuất hiện tùy uptime, version và thời điểm compaction. Không mong đợi có block `01...` ngay lập tức sau vài giây chạy lab: các block khoảng hai giờ đầu tiên được tạo khi dữ liệu được đóng/compact.

- **WAL** giúp Prometheus khôi phục các sample chưa được lưu trong block hoàn chỉnh sau restart.
- **Head/chunks_head** giữ phần dữ liệu gần đây đang được ingest.
- **Block** chứa chunks, index và `meta.json` để query dữ liệu đã compact.
- **Tombstones** ghi dấu xóa logic khi thao tác xóa series theo API (nếu được bật), không tương đương xóa thủ công file block.
- **Retention** xóa block cũ theo thời gian/dung lượng được cấu hình; việc dọn có độ trễ và cần không gian đĩa cho compaction.

### Named volume hay bind mount dữ liệu?

| Phương án | Ưu điểm trong lab | Điểm phải chú ý |
| --- | --- | --- |
| Named volume `prometheus_tsdb:/prometheus` | Ít vướng permission host; tách data khỏi Git; survive container recreate | File vật lý do Docker quản lý, không ở `./data` |
| Bind mount `./data:/prometheus` | Dễ nhìn đường dẫn host và backup thủ công khi lab | Phân quyền ghi, filesystem, Windows Docker Desktop; dễ vô tình add TSDB vào Git |
| Không mount `/prometheus` ra storage bền vững | Nhanh để thử tạm | Mất dữ liệu khi container mới thay thế; không phù hợp lab cần xem retention/persistence |

Trong phần ví dụ này chọn **named volume**. Không khai báo đồng thời `./data:/prometheus` và `prometheus_tsdb:/prometheus`: cùng mount point gây xung đột/ghi đè, không mang lại “hai bản sao”.

**Điểm quan trọng:** `docker compose stop` rồi `docker compose start` giữ container và dữ liệu. `docker compose down` thường xóa containers và network nhưng **giữ named volume**. `docker compose down --volumes` (hoặc `-v`) **xóa named volume của project và dữ liệu TSDB bên trong**, chỉ làm khi chủ đích xóa dữ liệu thử nghiệm. Không dùng tùy chọn đó khi đang kiểm tra tính bền vững dữ liệu.

## 10. Kiểm tra tính bền vững của dữ liệu sau restart

Sau khi Prometheus chạy vài phút và có các sample `up`, thử:

1. Ghi lại một mốc thời gian và quan sát biểu đồ `up{job="prometheus"}` trong một khoảng gần đây.
2. Dừng dịch vụ bằng `docker compose stop prometheus`; trong thời gian dừng Prometheus không scrape hay đánh giá rule.
3. Khởi động lại bằng `docker compose start prometheus`, kiểm tra `/-/ready` rồi query biểu đồ cho khoảng thời gian trước lúc dừng.
4. Kiểm tra các sample **trước khi stop** vẫn có; khoảng thời gian dừng có thể thiếu sample. Đây là dấu hiệu TSDB được giữ trên named volume.
5. Nếu cần kiểm tra việc recreate, có thể chạy `docker compose up -d --force-recreate prometheus` trong lab và truy vấn lại. Việc recreate thay container nhưng giữ volume đã gắn.

Dừng/restart không làm dữ liệu lịch sử tự đổi thành 0. Query tại mốc thời gian đã dừng có thể không có dữ liệu mới; việc còn các sample lịch sử phụ thuộc retention.

Không mở cùng một TSDB path cho **hai process Prometheus chạy đồng thời**. Prometheus dùng khóa dữ liệu và thiết kế storage local đơn node; đây không phải một volume database được thiết kế cho nhiều writers.

## 11. Tổ chức service discovery và relabeling khi lab phát triển

Với một target tự scrape, `static_configs` là đủ. Khi lab có thêm exporters, đưa inventory target vào `config/targets/` thay vì chép dài một danh sách vào `prometheus.yml`.

Ví dụ **mở rộng tùy chọn** (chỉ bật khi đã có Node Exporter thật sự chạy và truy cập được từ container):

**Bổ sung vào `scrape_configs` trong `config/prometheus.yml`:**

```yaml
  - job_name: node-lab
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/*.yml
        refresh_interval: 30s
    relabel_configs:
      - source_labels: [__address__]
        target_label: exported_endpoint
```

**Ví dụ `config/targets/nodes.yml`:**

```yaml
- targets:
    - host.docker.internal:9100
  labels:
    env: lab
    team: observability
```

`host.docker.internal` có sẵn trong một số môi trường Docker Desktop, nhưng có thể không phân giải trên Linux Docker Engine; hãy thay bằng hostname/IP từ **mạng container** tới exporter thực tế. Nếu exporter chưa chạy, target sẽ `DOWN` và đó là kết quả đúng của bài kiểm tra kết nối, không phải lỗi thư mục rules.

Các điểm cần giữ:

- `file_sd_configs` tải **targets/labels**, không tải recording rules. Nó có cơ chế theo dõi file inventory riêng; thay đổi file được phát hiện theo cơ chế watch/refresh tương ứng.
- `relabel_configs` thao tác nhãn ở cấp target **trước** scrape. `metric_relabel_configs` lọc/chỉnh metrics **sau** scrape trước khi ghi TSDB. Chúng ở trong scrape job, không ở `rules/`.
- Nhãn linh hoạt như `request_id`, `session_id` hoặc đường dẫn URL chứa ID riêng không nên thêm vào metrics vì gây cardinality cao. Có thể dùng nhãn ổn định `env`, `team`, `job`, `instance` cho lab.
- Nếu chuyển từ static discovery sang file-based discovery, chủ động tránh khai báo trùng target trong hai scrape jobs nếu không có ý định thu thập hai lần.

## 12. Quy trình thay đổi cấu hình và rules

Sau khi sửa `config/prometheus.yml` hoặc một file trong `rules/`, dùng chuỗi thao tác:

```text
Sửa file trên host
       ↓
docker compose config
       ↓
promtool check config
       ↓
promtool check rules
       ↓
Reload cấu hình hoặc restart service
       ↓
Kiểm tra logs + Targets + Rules + biểu thức PromQL
```

Ví dụ **cách đơn giản, tái hiện được trong lab**:

```bash
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check rules /etc/prometheus/rules/recording.rules.yml /etc/prometheus/rules/alerts.rules.yml
docker compose restart prometheus
docker compose logs --tail=50 prometheus
```

Restart hữu ích cho môi trường thử nghiệm; trên production thường cân nhắc **reload không gián đoạn** khi chỉ đổi YAML/rules. Prometheus hỗ trợ `SIGHUP` hoặc HTTP `POST /-/reload` khi cờ `--web.enable-lifecycle` được bật. Nếu cấu hình mới không hợp lệ, Prometheus sẽ không áp dụng bản reload đó. Lab mặc định không bật endpoint lifecycle. Ví dụ gửi `SIGHUP` tới container (chỉ khi hiểu cách điều phối process):

```bash
docker compose kill --signal=SIGHUP prometheus
```

Lệnh `kill --signal=SIGHUP` gửi tín hiệu và Prometheus bắt tín hiệu này để reload; đây **không phải** lệnh dừng container theo ngữ nghĩa `SIGKILL`. Cần kiểm tra logs và metric `prometheus_config_last_reload_successful` sau khi thực hiện. Khi thay đổi **image, mount, port hoặc command trong `compose.yaml`**, dùng `docker compose up -d` để Compose tái tạo container khi cần; `docker compose restart` không áp dụng những thay đổi cấu hình Compose đó.

**Đừng chỉ tin vào “process đang chạy”.** Một rule chứa selector sai nhãn có thể hợp lệ về cú pháp nhưng trả vector rỗng. Phải kiểm tra kết quả truy vấn, nhãn và trạng thái rule sau reload.

## 13. Git, quyền file và thông tin nhạy cảm

Môi trường học tập thường được đưa vào repository để nhiều người dựng lại. Mẫu `.gitignore`:

```gitignore
# Không commit dữ liệu runtime nếu chạy binary/bind mount trên host.
data/

# File môi trường thực có thể chứa token hoặc password.
.env
.env.local

# File tạm của editor / log chạy thử.
*.log
*.tmp
```

Nên commit `compose.yaml`, `config/prometheus.yml`, `rules/*.rules.yml`, tài liệu hướng dẫn và các file inventory an toàn. **Không commit** WAL, block TSDB, credentials, token bearer, chứng chỉ private key hoặc endpoint nội bộ nhạy cảm trong repository công khai.

Nếu dùng bearer token, TLS client key, basic auth cho exporters hoặc remote write, bố trí secret riêng (file/mount/secret manager phù hợp) và cấp quyền tối thiểu cho container. Ví dụ của bài không cần secret.

### Quyền truy cập mount

- File `prometheus.yml` và `rules/*.rules.yml` phải **đọc được** bởi tiến trình Prometheus trong container.
- Volume gắn vào `/prometheus` phải **ghi được**. Với bind mount `./data` trên Linux, user/group và quyền thư mục host là nguyên nhân lỗi thường gặp.
- Trên một số host bật SELinux, bind mounts có thể cần nhãn SELinux phù hợp; xử lý theo hướng dẫn Docker/host, tránh nới quyền toàn bộ filesystem chỉ để lab khởi động.
- Nên lưu TSDB local trên filesystem phù hợp; Prometheus không khuyến nghị NFS làm storage local TSDB vì rủi ro không đáp ứng yêu cầu filesystem.

## 14. Khi mở rộng sang Grafana và Alertmanager

Tổ chức theo mỗi thành phần một phạm vi cấu hình, ví dụ:

```text
observability-lab/
├── compose.yaml
├── prometheus/
│   ├── prometheus.yml
│   ├── rules/
│   └── targets/
├── grafana/
│   ├── provisioning/
│   │   └── datasources/
│   └── dashboards/
└── alertmanager/
    └── alertmanager.yml
```

Trong ví dụ mở rộng này, cần **đổi volume mounts và `rule_files` cho đúng cấu trúc mới**. Không chép nguyên đường dẫn tương đối của cấu trúc trước rồi giả định chúng vẫn khớp.

Grafana nên dùng Prometheus như một **data source**, không trực tiếp đọc thư mục WAL/blocks. Nếu Grafana chạy **cùng Docker Compose network**, URL data source có thể là `http://prometheus:9090` (tên service), còn với Grafana chạy trên host có thể dùng `http://127.0.0.1:9090`. Không dùng `localhost:9090` trong container Grafana để chỉ container Prometheus, vì `localhost` khi đó là chính Grafana container.

Alertmanager có **cấu hình riêng**, không đặt receiver trong recording rule file. Prometheus dùng `alerting.alertmanagers` trong `prometheus.yml` để gửi alert đã active đến Alertmanager; Alertmanager xử lý grouping, routing, silence và notification.

Không cần thêm hai dịch vụ này để hoàn thành bài thực hành tổ chức thư mục ban đầu.

## 15. Chẩn đoán lỗi thường gặp theo vị trí file

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra và sửa |
| --- | --- | --- |
| `Error loading config`, báo không tìm thấy `/etc/prometheus/prometheus.yml` | Mount `./config` trỏ sai hoặc file trên host chưa tồn tại | Kiểm tra cấu trúc host và kết quả `docker compose config` |
| `rule_files` không nạp file mong muốn | Sai pattern `*.rules.yml` hoặc rules không mount vào đúng path | Đối chiếu glob trong YAML với vị trí file trong container; chạy `promtool check rules` |
| YAML hợp lệ nhưng không có recording metric | Counter chưa có đủ mẫu, selector không khớp, rule group lỗi hoặc chưa đến lịch evaluation | Query metric gốc, kiểm tra `/rules` và cửa sổ `rate` |
| `up{job="prometheus"} = 0` | Self-scrape thất bại | Đảm bảo target bên trong container dùng `localhost:9090` và Prometheus còn chạy |
| Không có cả series `up` cho job | Job không được cấu hình hoặc bị loại bởi relabel | Xem trang Targets/Service Discovery và cấu hình đang nạp |
| Không ghi được `/prometheus` | Volume không ghi được hoặc path storage sai | Kiểm tra mount mode, quyền UID/GID host, logs và disk |
| Dữ liệu biến mất sau tạo lại container | TSDB không có persistent volume hoặc dùng `down -v` | Kiểm tra named volume, `--storage.tsdb.path` và thao tác teardown |
| Cấu hình sửa rồi nhưng không đổi | Chưa reload/restart hoặc sửa sai bản host file | Chạy `promtool`, reload, xem `prometheus_config_last_reload_successful` và Status → Configuration |
| HTTP cổng 9090 không truy cập được | Cổng host khác, container chưa ready hoặc conflict | Xem `docker compose ps`, logs, port mapping, readiness |
| Quá nhiều series/dung lượng tăng | Nhãn cardinality cao, scrape quá dày, rules tạo nhiều output | Kiểm tra `prometheus_tsdb_head_series`, `scrape_samples_scraped`, interval và nhãn |
| Grafana kết nối sai | Dùng `localhost` trong Grafana container | Dùng DNS service `http://prometheus:9090` khi cùng Compose network |

### Một bộ truy vấn vận hành ngắn

```promql
# Target khỏe?
up{job="prometheus"}

# Có bao nhiêu chuỗi hoạt động trong head TSDB?
prometheus_tsdb_head_series

# Cấu hình gần nhất reload có thành công?
prometheus_config_last_reload_successful

# Có rule group bị bỏ lỡ lượt đánh giá?
increase(prometheus_rule_group_iterations_missed_total[10m])

# Kết quả recording rule của lab?
job:prometheus_http_requests:rate5m
```

Nếu lệnh `promtool check config` pass nhưng trong UI không có target/rule như dự kiến, cần kiểm tra **instance Prometheus đang phục vụ**, file thực sự được container mount và trạng thái reload. Một file đúng cú pháp không đảm bảo đúng môi trường hoặc đúng dữ liệu.

## 16. Bài thực hành: tự dựng và kiểm chứng

**Bối cảnh:** Bạn cần một lab mà mọi người có thể checkout cấu hình/rules từ repository, khởi chạy Prometheus, giữ sample qua restart và chủ động sửa rules mà không đụng vào TSDB.

**Nhiệm vụ A — Dựng từ đầu.** Tạo `prometheus-lab/` với đúng ba file YAML `prometheus.yml`, `recording.rules.yml`, `alerts.rules.yml` và `compose.yaml`. Chạy ba bước kiểm tra rồi `docker compose up -d`. Kết quả kỳ vọng: một target self-scrape `UP`, rule groups hiển thị ở trang Rules.

**Nhiệm vụ B — Nhận diện đường dẫn.** Hãy chỉ ra file trên host tương ứng với `/etc/prometheus/rules/alerts.rules.yml` và named volume chứa `/prometheus/wal`. Trả lời vì sao sửa YAML không được tác động trực tiếp tới WAL.

**Nhiệm vụ C — Kiểm chứng persistence.** Chờ ghi sample, stop rồi start service, truy vấn biểu đồ `up{job="prometheus"}` cho khoảng trước khi stop. Giải thích vì sao TSDB còn dữ liệu, trong khi khoảng dừng thiếu sample.

**Nhiệm vụ D — Sửa một recording rule.** Đổi nhãn `source: prometheus-lab` thành `source: prometheus-lab-v2`, chạy `promtool`, reload/restart rồi xem output series có nhãn mới. Nhớ rằng thay đổi nhãn tạo **danh tính time series mới** và chuỗi cũ có thể còn trong lịch sử.

**Nhiệm vụ E — Gây một lỗi có kiểm soát.** Trong lab, đổi sai pattern `rule_files` thành `/etc/prometheus/unknown/*.rules.yml` rồi khởi động/reload theo quy trình. Phân biệt trường hợp “file glob không khớp và không có rule được nạp” với “file YAML tồn tại nhưng sai cú pháp”. Hoàn nguyên file và xác minh Rules trở lại. **Đừng sửa nội dung TSDB để thử sửa lỗi cấu hình.**

### Câu hỏi tự kiểm tra

1. Vì sao `prometheus.yml`, `rules/*.rules.yml` và `/prometheus/wal` không nên đặt chung thư mục có vòng đời Git giống nhau?
2. Khi chạy Docker Compose, `./rules` và `/etc/prometheus/rules` đại diện cho hai ngữ cảnh nào?
3. Vì sao `docker compose restart` sau khi sửa `compose.yaml` chưa chắc áp dụng cổng/volume mới?
4. Điều gì xảy ra với sample lịch sử nếu chỉ restart Prometheus khi dùng named volume?
5. Nếu Prometheus tự scrape `localhost:9090` thành công nhưng recording metric rỗng ngay sau startup, cần kiểm tra những gì?
6. Khi Grafana chạy trong container riêng cùng Compose, `localhost:9090` trỏ tới dịch vụ nào?

**Đáp án định hướng:** (1) YAML là cấu hình khai báo, WAL là dữ liệu runtime; (2) đường dẫn host và container; (3) restart tiến trình không recreate từ Compose spec mới; (4) dữ liệu trước restart còn trong volume nếu chưa bị retention xóa; (5) metric nguồn, đủ mẫu cho cửa sổ, rule group và biểu thức; (6) chính Grafana container, phải dùng tên service Prometheus.

## 17. Checklist trước khi hoàn thành lab

- [ ] Có một thư mục gốc dễ dựng lại, chứa `compose.yaml`, `config/` và `rules/`.
- [ ] `prometheus.yml` ghi rõ scrape jobs, intervals, retention và `rule_files` dùng đúng đường dẫn container.
- [ ] File recording và alerting rules tách riêng, tên khớp glob đã khai báo.
- [ ] Docker Compose mount cấu hình/rules ở chế độ read-only và TSDB vào named volume có quyền ghi.
- [ ] `docker compose config` và `promtool check config/rules` trả kết quả thành công.
- [ ] Prometheus ready, self-scrape `UP`, rule groups đã nạp, query trả samples hợp lệ.
- [ ] Dữ liệu lịch sử còn sau stop/start hoặc recreate container mà không xóa volume.
- [ ] `.gitignore` loại trừ data, secret và file runtime; repository chỉ chứa những file cần để dựng lại lab.
- [ ] Khi mở rộng sang Grafana/exporters/Alertmanager, mọi URL và path đã được xem theo đúng ngữ cảnh host/container.

## Tài liệu tham khảo

- [Prometheus — Installation](https://prometheus.io/docs/prometheus/latest/installation/): Docker image, bind mounts và volume lưu dữ liệu.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `rule_files`, `scrape_configs`, service discovery, storage TSDB settings.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): nhóm rules, interval và kiểm tra cú pháp.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): biểu thức, `for` và trạng thái alert.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): WAL, blocks, retention, yêu cầu filesystem và persistence.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready` và `/-/reload`.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm tra cấu hình và rules.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): vòng đời named volume.
