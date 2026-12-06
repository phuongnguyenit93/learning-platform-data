# Chạy Prometheus bằng Docker với cấu hình và dữ liệu được gắn ngoài

## 1. Mục tiêu và bối cảnh vận hành

Trong chương **Cài đặt** của module **OBSERVABILITY_METRICS_PROMETHEUS**, Docker là một cách triển khai Prometheus thuận tiện: ứng dụng được đóng gói vào image, còn cấu hình scrape, recording/alerting rules và dữ liệu chuỗi thời gian được quản lý độc lập với vòng đời container. Thiết kế đúng ngay từ đầu giúp bạn nâng cấp image, thay cấu hình, khởi động lại container và kiểm tra sự cố mà không vô tình làm mất cơ sở dữ liệu metrics.

Bài học tập trung vào ba mục tiêu thực tế:

1. **Cấu hình gắn ngoài**: file `prometheus.yml` và các file rule nằm trên host, được mount chỉ đọc vào container.
2. **Dữ liệu gắn ngoài**: thư mục TSDB được mount tới `/prometheus`, tồn tại ngay cả khi container bị xóa/tạo lại.
3. **Kiểm chứng và vận hành**: xác nhận target `UP`, truy vấn PromQL, kiểm tra lỗi, điều chỉnh retention, xử lý quyền ghi, nạp lại cấu hình, sao lưu và nâng cấp có kiểm soát.

Các kỹ năng này là nền tảng cho quá trình mở rộng sang service discovery, relabeling, TSDB tuning, recording/alerting rules, Grafana và kiểm soát cardinality.

> **Phạm vi:** các lệnh dưới đây là hướng dẫn thực hành trên máy lab với Docker Engine và Docker Compose v2 (`docker compose`), ưu tiên host Linux hoặc terminal tương thích POSIX. Không chạy các thao tác quyền sở hữu, backup/restore hoặc thay cấu hình trên production nếu chưa kiểm tra đường dẫn và chính sách vận hành. Các file lab được tạo ở thư mục riêng do người thực hành lựa chọn, không thuộc dữ liệu khóa học này.

### Những gì bạn cần chuẩn bị

- Máy có Docker Engine hoặc Docker Desktop và Compose plugin, có quyền chạy container.
- Port TCP `9090` của host chưa bị chương trình khác sử dụng.
- Dung lượng ổ đĩa dành cho TSDB và quyền tạo thư mục trong workspace lab.
- Terminal và tiện ích HTTP như `curl`; nếu dùng PowerShell, điều chỉnh cú pháp tạo thư mục và cách gọi `curl.exe`.
- Một image Prometheus đã được tổ chức kiểm tra, phù hợp hệ điều hành/CPU. Ví dụ dưới dùng tag **`prom/prometheus:v3.5.0` để minh họa thao tác pin version**, không khẳng định đó là bản mới nhất hay bản còn hỗ trợ lâu dài tại thời điểm triển khai; production cần xác minh bản vá bảo mật và ưu tiên pin digest.

## 2. Vì sao không nên giữ cấu hình và TSDB bên trong container?

Docker container có một **writable layer** đi kèm vòng đời của chính container. Nếu bạn chỉ chạy image với cấu hình mặc định rồi xóa container, những file được tạo **chỉ trong writable layer** có thể mất theo container. Trong khi đó, Prometheus có các dữ liệu quan trọng cần được duy trì:

- **Cấu hình thu thập**: jobs, scrape interval, timeout, service discovery và relabeling.
- **Các file rule**: recording rules, alerting rules và những định nghĩa được tham chiếu từ `prometheus.yml`.
- **TSDB**: các block chuỗi thời gian, index, WAL, head chunks và metadata liên quan.
- **Chính sách lưu giữ**: thời hạn retention và ngân sách đĩa; đây là **thiết lập**, không phải một phương án backup.

Sơ đồ triển khai:

```mermaid
flowchart LR
    H["Host: ./config/<br/>prometheus.yml + rules/"] -->|"bind mount read-only"| C["Container: Prometheus<br/>/etc/prometheus"]
    D["Host: ./data/<br/>TSDB blocks + WAL"] <-->|"bind mount read-write"| T["Container: /prometheus"]
    C --> S["Scrape targets<br/>/metrics"]
    T --> Q["PromQL / API / Grafana"]
    C --> Q
```

**Container và dữ liệu có vòng đời khác nhau.** Khởi động lại, thay image hoặc tái tạo container vẫn có thể dùng lại `./data` nếu mount đúng. Ngược lại, xóa hoặc thay sai đường dẫn dữ liệu trên host vẫn có thể làm mất lịch sử dù đã dùng Docker.

### Ba lựa chọn lưu trữ cần hiểu

| Cách lưu | Đặc điểm | Có phù hợp dữ liệu Prometheus? |
| --- | --- | --- |
| Writable layer của container | Đi theo vòng đời container, khó backup/di chuyển độc lập | Không nên dùng làm chiến lược lưu trữ bền vững |
| **Bind mount** `./data:/prometheus` | Đường dẫn host do bạn quản lý, dễ thấy file và tích hợp quy trình backup | Phù hợp khi chủ động quản lý quyền, filesystem và dung lượng |
| **Docker named volume** `prometheus-data:/prometheus` | Docker quản lý vị trí lưu, tách khỏi container, tiện với Compose | Phù hợp khi không cần cố định đường dẫn host |

Bài này dùng **bind mount cho cả cấu hình và dữ liệu** để thấy rõ hai thư mục gắn ngoài. Phần sau có biến thể named volume để so sánh.

## 3. Hiểu trước các đường dẫn mặc định

Với image Prometheus chính thức, các vị trí thường dùng là:

| Đường dẫn trong container | Mục đích | Cách mount |
| --- | --- | --- |
| `/etc/prometheus/prometheus.yml` | File cấu hình chính, được trỏ bởi `--config.file` | Read-only |
| `/etc/prometheus/rules/` | Các file recording/alerting rules khi được cấu hình `rule_files` | Read-only |
| `/prometheus` | Thư mục dữ liệu TSDB, được trỏ bởi `--storage.tsdb.path` | **Phải writable** |
| `:9090` | Giao diện web, PromQL và HTTP API trong container | Xuất port phù hợp phạm vi truy cập |

Đây là các đường dẫn trong **container**, không nhất thiết tồn tại trên host. Bạn quyết định đường dẫn host qua mục `volumes`. Việc mount **cùng một path** cho dữ liệu và cấu hình là sai: Prometheus cần đọc cấu hình nhưng phải được ghi WAL và blocks vào TSDB.

Các cờ quan trọng:

```text
--config.file=/etc/prometheus/prometheus.yml
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=15d
--web.listen-address=0.0.0.0:9090
```

- `--config.file` quyết định file cấu hình chính.
- `--storage.tsdb.path` quyết định nơi lưu TSDB; **phải trùng với đích mount dữ liệu**.
- `--storage.tsdb.retention.time` giới hạn giữ dữ liệu theo thời gian; không có nghĩa dữ liệu được backup.
- `--web.listen-address=0.0.0.0:9090` cho phép server lắng nghe trên các interface bên trong container. Việc ai được kết nối từ host hoặc mạng ngoài còn phụ thuộc Docker port publishing, firewall và reverse proxy.

## 4. Tạo cây thư mục lab

Ở terminal host, tạo một thư mục riêng và đi vào đó:

```bash
mkdir -p prometheus-docker-lab/config/rules
mkdir -p prometheus-docker-lab/data
cd prometheus-docker-lab
```

Sau khi tạo các file ở bước tiếp theo, cấu trúc sẽ là:

```text
prometheus-docker-lab/
├── compose.yaml
├── config/
│   ├── prometheus.yml
│   └── rules/
│       └── demo-alerts.yml
└── data/
    └── ... (Prometheus tự tạo block, WAL và metadata TSDB)
```

Thư mục `data/` ban đầu phải rỗng; Prometheus sẽ ghi file vào đó khi khởi động thành công. **Không tự tạo hoặc chỉnh sửa file WAL, block/index bên trong** để “chuẩn bị dữ liệu”.

Nếu máy dùng Windows và Docker Desktop, tạo các thư mục tương đương bằng File Explorer hoặc PowerShell; Compose vẫn đọc `compose.yaml` và phân giải đường dẫn tương đối theo project. Cần bảo đảm thư mục host được Docker Desktop cho phép chia sẻ với Linux container.

## 5. Tạo cấu hình Prometheus gắn ngoài

Tạo file `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - localhost:9090
```

Đây là một cấu hình tối thiểu tự scrape Prometheus:

1. Cứ khoảng 15 giây, Prometheus lấy metrics của chính nó qua `http://localhost:9090/metrics`.
2. `localhost:9090` trong **job này** hợp lệ vì Prometheus tự scrape trên chính network namespace của container, nơi web server cũng đang lắng nghe.
3. `rule_files` trỏ đến thư mục rule được mount qua `./config`. File rule ví dụ được tạo bên dưới.
4. Các tham số scrape khác có thể bổ sung sau khi bạn cần thêm exporters, discovery hoặc relabeling.

Tạo `config/rules/demo-alerts.yml`:

```yaml
groups:
  - name: prometheus-lab
    interval: 30s
    rules:
      - alert: PrometheusSelfScrapeFailed
        expr: up{job="prometheus"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus tự scrape thất bại"
          description: "Kiểm tra target prometheus và các lỗi scrape."
```

Rule này chỉ minh họa cơ chế alerting và sự hiện diện của file rule bên ngoài container. **Nếu toàn bộ tiến trình Prometheus ngừng hoạt động**, nó không thể tự đánh giá rule hoặc gửi alert; giám sát availability của Prometheus cần một hệ thống kiểm tra **bên ngoài**.

## 6. Tạo Docker Compose với hai bind mount

Tạo file `compose.yaml` ở thư mục gốc lab:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - type: bind
        source: ./config
        target: /etc/prometheus
        read_only: true
      - type: bind
        source: ./data
        target: /prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=15d
      - --web.listen-address=0.0.0.0:9090
```

**Giải thích từng điểm quan trọng:**

| Khai báo | Tác dụng | Lưu ý |
| --- | --- | --- |
| `image: prom/prometheus:v3.5.0` | Dùng tag cố định minh họa | Xác minh tag còn được hỗ trợ và nâng lên bản đã kiểm thử trước production; pin digest để kiểm soát binary chặt chẽ |
| `restart: unless-stopped` | Docker khởi động lại container khi phù hợp | Không thay thế giám sát lỗi hoặc backup |
| `127.0.0.1:9090:9090` | Host chỉ publish web port trên loopback | Tránh phơi giao diện và API ra mạng công cộng trong lab |
| `./config → /etc/prometheus` | Bind thư mục cấu hình host vào container | `read_only: true` ngăn Prometheus sửa file config |
| `./data → /prometheus` | Bind thư mục TSDB từ host | Phải có đủ quyền ghi, tài nguyên đĩa và inode |
| `--config.file` | Chọn file chính đã mount | Đường dẫn phải đúng |
| `--storage.tsdb.path` | Chọn thư mục TSDB đã mount | Nếu lệch, dữ liệu có thể rơi vào writable layer |
| `--storage.tsdb.retention.time=15d` | Giới hạn giữ dữ liệu theo tuổi | Thay đổi tùy yêu cầu lưu trữ; không phải backup |

Compose v2 dùng cú pháp `docker compose` (có dấu cách). Không cần đặt `version:` ở đầu file Compose mới; thuộc tính version ở nhiều môi trường hiện đại chỉ là di sản và có thể sinh cảnh báo.

**Bảo mật:** Prometheus HTTP API không nên xuất trực tiếp ra Internet. Port lab chỉ bind vào loopback của host; với môi trường doanh nghiệp, dùng kiểm soát truy cập, TLS, firewall/reverse proxy hoặc cấu hình web phù hợp. Không bật `--web.enable-admin-api` hay `--web.enable-lifecycle` nếu không thật sự cần và chưa kiểm soát quyền truy cập.

### Luồng kết nối từ Docker đến các targets

```mermaid
flowchart TD
    H["Máy host<br/>127.0.0.1:9090"] -->|"Docker publish port"| P["Prometheus container<br/>:9090"]
    P -->|"self-scrape"| M["localhost:9090/metrics<br/>cùng container"]
    P -->|"scrape app khác"| A["http://service-name:port/metrics<br/>cùng Docker network"]
    C["./config trên host"] -->|"read-only"| P
    P -->|"write TSDB"| D["./data trên host"]
```

Nếu sau này scrape ứng dụng ở **container khác**, `localhost` trong Prometheus trỏ về **chính container Prometheus**, không phải container ứng dụng. Trên cùng Compose network, nên dùng tên service như `app:8000` và port **bên trong container**. Nếu target nằm trên host, dùng cơ chế host gateway phù hợp hệ điều hành thay vì đoán rằng `localhost` là host.

## 7. Xác minh file cấu hình trước khi khởi động

Khi dùng image chứa `promtool`, bạn có thể chạy một container tạm **với cùng các mounts** từ Compose để kiểm tra:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
```

- `docker compose config` kiểm tra và hiển thị cấu hình Compose sau khi được hợp nhất/nội suy, hữu ích để phát hiện lỗi YAML/mount.
- `promtool check config` kiểm tra cấu hình Prometheus và các rule files được tham chiếu; phát hiện nhiều lỗi cú pháp và cấu trúc trước khi khởi động.
- `docker compose run --rm` tạo một container kiểm tra tạm rồi dọn nó. Nó **không phải** container dịch vụ chạy chính; các bind mount vẫn được dùng để truy cập file.

Nếu `promtool` báo file không tồn tại, hãy kiểm tra **đường dẫn bên trong container** `/etc/prometheus/prometheus.yml` và tên file trên host. Nếu nó báo lỗi rule, sửa `config/rules/demo-alerts.yml` trước khi khởi động. Không đánh dấu một cấu hình là hợp lệ chỉ vì `compose.yaml` đúng YAML.

## 8. Khởi động và xác minh dịch vụ

Ở thư mục chứa `compose.yaml`:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Các lệnh trên lần lượt tạo/chạy container ở chế độ nền, xem trạng thái và đọc log khởi động. Nếu image chưa có ở local, Docker sẽ tải image từ registry được cấu hình; môi trường hạn chế Internet có thể cần registry mirror hoặc image nội bộ.

Kiểm tra HTTP readiness:

```bash
curl -fsS http://127.0.0.1:9090/-/ready
```

Kiểm tra endpoint metrics:

```bash
curl -fsS http://127.0.0.1:9090/metrics
```

Mở `http://127.0.0.1:9090` trong trình duyệt trên **máy host** và xem mục **Status → Targets** (tên menu có thể khác theo phiên bản giao diện). Job `prometheus` cần hiển thị trạng thái **UP** sau một lần scrape thành công. Ở trang truy vấn PromQL, chạy:

```promql
up{job="prometheus"}
```

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_http_requests_total[5m])
```

Các biểu thức chạy **riêng**. `up=1` chứng minh lần scrape gần nhất thành công; `prometheus_tsdb_head_series` cho biết số chuỗi đang được giữ trong TSDB head; `rate` cần ít nhất hai mẫu và chỉ có ý nghĩa sau khi đã thu được dữ liệu đủ dài. Có thể kiểm tra thêm API:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/query?query=up'
```

Nếu `curl` chưa trả thành công khi dịch vụ vừa khởi động, kiểm tra `docker compose ps` và log, không tự suy đoán Prometheus bị lỗi dữ liệu.

### Phân biệt health và scrape health

| Kiểm tra | Ý nghĩa | Không chứng minh |
| --- | --- | --- |
| `/-/ready` | Web server đã sẵn sàng phục vụ yêu cầu | Mọi scrape target đều UP |
| `/-/healthy` | Endpoint health của tiến trình | TSDB còn đủ dung lượng lâu dài |
| `up{job="prometheus"} == 1` | Prometheus scrape được target tự thân | Dashboard và recording rules đúng |
| `prometheus_tsdb_head_series` | Số series trong TSDB head | Từng metric nghiệp vụ đều có dữ liệu |
| `docker compose ps` | Tình trạng container | Cấu hình scrape đang đo đúng dữ liệu |

Với ứng dụng thật, phải kiểm tra `up` theo từng `job`/`instance` và chất lượng các series nghiệp vụ, không chỉ trạng thái container.

## 9. Kiểm chứng cấu hình và TSDB thật sự nằm ngoài container

Mục tiêu quan trọng nhất của lab là chứng minh **tái tạo container không làm mất dữ liệu đã ghi** khi bind mount đúng.

### 9.1. Kiểm tra mount bằng Docker

Đọc metadata mount của container:

```bash
docker compose ps -q prometheus
```

Lấy container ID được trả về và thay vào lệnh sau:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

Trong output, cần thấy một mount kiểu `bind` đến `/etc/prometheus` với chế độ chỉ đọc và một mount kiểu `bind` đến `/prometheus` với quyền ghi. Tên field/định dạng hiển thị tùy Docker; giá trị quan trọng là `Source` trên host và `Destination` trong container.

Kiểm tra thư mục `./data` trên host:

```bash
ls -la ./data
```

Sau khi Prometheus khởi động và ghi TSDB, thư mục có thể chứa `wal/`, `chunks_head/`, file metadata và các thư mục block theo thời gian. Không nhất thiết thấy block nén ngay từ phút đầu: Prometheus có giai đoạn lưu dữ liệu head/WAL trước khi compact thành block.

### 9.2. Tạo lại container mà giữ nguyên dữ liệu

Trong lab:

```bash
docker compose down
docker compose up -d
```

Vì `./data` nằm trên host, hai lệnh này **không xóa thư mục bind-mounted**. Sau khi Prometheus sẵn sàng, kiểm tra lại `up`, biểu đồ lịch sử và dữ liệu trong `./data`. Bạn có thể dùng truy vấn theo khoảng thời gian để nhìn thấy mẫu đã scrape trước khi tạo lại container.

**Lưu ý về sự gián đoạn:** trong thời gian Prometheus dừng, nó không scrape được target và sẽ có khoảng trống dữ liệu. Dữ liệu cũ được giữ lại không có nghĩa hệ thống tự “điền bù” các mẫu bị bỏ qua trong lúc dừng.

Không dùng thử nghiệm này như một quy trình chứng nhận backup. Bind mount bảo vệ dữ liệu khỏi việc **xóa container**, chứ không bảo vệ khỏi hỏng ổ đĩa, xóa nhầm thư mục hoặc lỗi hệ điều hành.

### 9.3. Các lệnh Docker có thể tác động lên dữ liệu

| Thao tác | Ảnh hưởng thông thường đến `./data` bind mount |
| --- | --- |
| `docker compose stop prometheus` | Dừng tiến trình, dữ liệu vẫn trên host |
| `docker compose start prometheus` | Chạy lại container đã có, dùng lại mount |
| `docker compose restart prometheus` | Khởi động lại, dùng lại mount |
| `docker compose down` | Xóa container/network của Compose, **không xóa bind mount host** |
| `docker compose up -d` | Tạo/chạy container từ cấu hình, gắn lại thư mục host |
| `docker compose down --volumes` | Có thể xóa **named volumes** do Compose quản lý; với bind mount, thư mục host không bị Docker tự xóa |
| Xóa trực tiếp `./data` trên host | **Có thể mất dữ liệu**; không thực hiện nếu chưa có backup |

Đừng mặc định mọi cơ chế lưu trữ giống nhau: bind mounts, named volumes, Kubernetes PVC, Docker Desktop file sharing và lưu trữ mạng có hành vi/quyền khác nhau.

## 10. Reload cấu hình mà không sửa image

Mọi file cấu hình đều nằm ở `./config` trên host. Bạn có thể bổ sung hoặc đổi scrape job, alerting rule hay recording rule bằng cách sửa file rồi nạp lại.

Ví dụ thêm một job mới vào **danh sách hiện có** (không thay mất job `prometheus`):

```yaml
  - job_name: node-exporter
    static_configs:
      - targets:
          - node-exporter:9100
```

Đây chỉ là **mảnh YAML dưới `scrape_configs`**, không phải file cấu hình hoàn chỉnh. Job `node-exporter` chỉ hoạt động nếu trên cùng Docker network tồn tại service `node-exporter` có endpoint `:9100/metrics` hoặc địa chỉ đó phân giải/định tuyến được từ container. Đừng copy mục tiêu này nếu chưa triển khai exporter tương ứng.

### Cách A — Kiểm tra rồi restart (dễ hiểu cho lab)

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose restart prometheus
```

Ưu điểm: đơn giản, không cần mở endpoint admin. Nhược điểm: Prometheus ngừng scrape trong khoảng thời gian khởi động lại; cần tính đến downtime khi vận hành thật.

### Cách B — Gửi SIGHUP để reload (khi được quy trình cho phép)

Prometheus có thể reload cấu hình khi nhận `SIGHUP`. Sau khi kiểm tra config:

```bash
docker compose kill -s SIGHUP prometheus
```

Tên lệnh Compose là `kill` nhưng với `-s SIGHUP`, nó **gửi tín hiệu reload**, không có nghĩa bạn yêu cầu `SIGKILL`. Kiểm tra log và trang configuration sau đó để xác nhận reload thành công; nếu cấu hình lỗi, không được giả định bản mới đã được áp dụng.

Không cần bật `--web.enable-lifecycle` cho hai cách trên. Flag này cho phép HTTP reload endpoint `/-/reload` và cần kiểm soát truy cập chặt chẽ; mặc định bài lab không bật. Cũng không bật `--web.enable-admin-api` chỉ để reload.

### Điều gì có thể reload, điều gì cần tạo lại container?

- Scrape jobs, một số cấu hình liên quan và rule files được đọc lại từ `prometheus.yml`/`rule_files` khi reload thành công.
- **Command-line flags** như `--storage.tsdb.retention.time`, `--storage.tsdb.path` hoặc `--web.listen-address` không thay đổi chỉ bằng reload config; sửa `compose.yaml` và **tạo lại container** theo quy trình vận hành.
- Việc thay image/upgrade cũng cần tạo lại container, vẫn phải giữ mount dữ liệu.

Trong mỗi lần thay đổi, kiểm tra lại `up`, query, rules, dashboard và biểu đồ quanh thời điểm áp dụng. Cấu hình đúng cú pháp chưa bảo đảm các target thực tế có thể kết nối.

## 11. Dùng Docker named volume nếu không muốn quản lý thư mục dữ liệu host

Một biến thể của mục `volumes` trong `compose.yaml` là:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus

volumes:
  prometheus-data:
```

Đây là **một phương án thay thế** cho Compose ở mục 6, không chạy đồng thời hai Compose files để tranh chấp cùng port. Với named volume, Docker quản lý nơi lưu dữ liệu, nhưng volume vẫn độc lập với vòng đời container.

Lệnh kiểm tra:

```bash
docker volume ls
docker compose down
```

Sau `docker compose down` thông thường, named volume vẫn còn; nhưng `docker compose down --volumes` có thể xóa nó. Đừng dùng flag `--volumes` trong các thao tác dọn dẹp production nếu chưa biết hậu quả và có phương án backup phù hợp.

| Nhu cầu | Bind mount `./data` | Named volume |
| --- | --- | --- |
| Biết chính xác đường dẫn dữ liệu trên host | Rõ ràng | Docker quản lý vị trí |
| Chạy thử nhanh và ít thao tác quyền host | Có thể phải chỉnh quyền | Thường tiện hơn |
| Sao lưu theo quy trình host | Có thể kiểm soát trực tiếp khi dừng dịch vụ | Cần mount volume vào container hỗ trợ/backup tool |
| Chuyển dữ liệu giữa máy | Cần di chuyển và map đường dẫn | Cần export/import hoặc giải pháp volume |
| Rủi ro khi dùng lệnh xóa volume | Bind path không bị `down -v` xóa | Named volume có thể bị xóa |

**Không nhầm named volume với backup.** Nếu đĩa Docker daemon gặp lỗi, named volume vẫn có thể mất dữ liệu.

## 12. Quyền truy cập thư mục TSDB và vấn đề filesystem

Một lỗi thường gặp với bind mount là Prometheus không thể ghi vào `/prometheus`:

```text
permission denied
error opening storage
opening storage failed
```

Nguyên nhân: tiến trình trong image thường chạy dưới user **không đặc quyền**, còn thư mục `./data` trên host có thể thuộc user khác hoặc bị chặn bởi filesystem/SELinux/ACL.

### Quy trình kiểm tra an toàn

1. Xem log khởi động: `docker compose logs --tail=100 prometheus`.
2. Kiểm tra Compose mount: `./data` có đúng target `/prometheus` và writable không?
3. Kiểm tra ownership/quyền của **đúng thư mục lab** trên host.
4. Xác định UID/GID thực của tiến trình từ image hoặc cấu hình runtime; không đoán mọi image đều chạy cùng UID/GID.
5. Chỉ sau khi xác minh UID/GID, cấp quyền **cho riêng thư mục lab**; không chạy `chmod -R 777` hay `chown -R` trên một cây thư mục không được kiểm soát.

Ví dụ các lệnh kiểm tra từ host Linux:

```bash
ls -ld ./data
docker image inspect prom/prometheus:v3.5.0 --format '{{.Config.User}}'
docker compose logs --tail=100 prometheus
```

Một số image Prometheus chạy với user `nobody` (thường tương ứng UID/GID 65534 trên Linux), nhưng phải xác minh ở image đang dùng. Nếu **đã xác minh** container thực sự cần UID/GID 65534 và thư mục `./data` được tạo riêng cho bài lab, cách cấp quyền ví dụ là:

```bash
sudo chown 65534:65534 ./data
sudo chmod 750 ./data
```

Các lệnh này **chỉ minh họa trên Linux khi UID/GID đã được xác nhận**, không phải yêu cầu áp dụng cho mọi môi trường. Với container dùng user namespace remapping/rootless Docker, UID ánh xạ trên host có thể khác. Với Docker Desktop hoặc host có SELinux, cần kiểm tra chính sách file sharing/label tương ứng thay vì chỉ sửa ownership. Nếu thư mục đã có dữ liệu từ tiến trình cũ, phải xem quyền từng file trước khi thay đổi đệ quy.

### Yêu cầu đối với nơi lưu TSDB

TSDB là database có WAL và compaction; quan tâm:

- Dùng filesystem có khả năng ghi và tính ổn định phù hợp, không để filesystem chỉ đọc.
- Có đủ **dung lượng, inode và I/O**; theo dõi đĩa trước khi retention chạm giới hạn.
- Tránh nhiều Prometheus **cùng ghi một thư mục TSDB**; mỗi tiến trình cần đường dẫn dữ liệu riêng.
- Không tự chỉnh sửa, dọn dẹp từng file WAL/block khi Prometheus đang chạy.
- Khi dùng network filesystem hoặc hệ thống lưu trữ đặc thù, kiểm tra khuyến nghị và đặc tính an toàn/hiệu năng của phiên bản Prometheus thay vì giả định mọi shared mount đều phù hợp cho TSDB.

Nếu muốn hai instance Prometheus độc lập để high availability, **không** chia sẻ chung một `./data`. Mỗi instance cần TSDB riêng; deduplication/federation/remote storage là bài toán kiến trúc khác.

## 13. Retention, backup và restore: dữ liệu gắn ngoài chưa đủ

### 13.1. Retention theo thời gian và dung lượng

Để giới hạn dữ liệu lưu giữ, đã có:

```text
--storage.tsdb.retention.time=15d
```

Có thể cân nhắc bổ sung giới hạn dung lượng, ví dụ:

```text
--storage.tsdb.retention.size=10GB
```

Đây là **một command-line flag** cần đặt trong `command` Compose rồi tạo lại container, không phải dòng của `prometheus.yml`. Khi cấu hình cả giới hạn thời gian và dung lượng, dữ liệu được giữ theo giới hạn áp dụng trước; vẫn cần chừa dung lượng cho WAL/head, thao tác compaction, filesystem và sự gia tăng lượng mẫu.

Chọn retention dựa vào scrape interval, cardinality, tốc độ ingest, khả năng lưu trữ và nhu cầu truy vấn lịch sử. Việc tăng retention không giải quyết được lỗi thiết kế nhãn tạo nhiều series động. Các bài toán long-term metrics thường cần remote storage hoặc giải pháp lưu trữ dài hạn được thiết kế riêng.

### 13.2. Backup nhất quán bằng cách dừng Prometheus trong lab

**Phương án đơn giản, an toàn về mặt nhất quán file trong lab**: dừng tiến trình rồi sao chép toàn bộ thư mục TSDB sang vị trí backup đủ dung lượng. Ví dụ dưới dành cho shell Linux/POSIX, giả sử bạn đã kiểm tra `./data` chính là thư mục TSDB cần backup:

```bash
docker compose stop prometheus

# Sao chép dữ liệu đã dừng sang thư mục backup riêng trên host.
cp -a ./data ./data-backup-lab

docker compose start prometheus
```

Nếu thiếu quyền đọc file TSDB, thực hiện backup bằng công cụ hoặc user được cấp quyền phù hợp; không nới quyền bừa bãi. `cp -a` là ví dụ học cách giữ metadata trên filesystem Linux; production nên dùng công cụ backup có kiểm tra tính toàn vẹn, cách lưu tách biệt và chính sách retention/khôi phục.

**Không sao chép trực tiếp toàn bộ `data/` đang được Prometheus ghi** rồi coi đó là một backup nhất quán tuyệt đối. Để có bản snapshot online, Prometheus hỗ trợ TSDB snapshot qua admin API trong cấu hình phù hợp; cần bật `--web.enable-admin-api` và **hạn chế truy cập chặt chẽ**, dùng quy trình được phê duyệt và kiểm thử bản snapshot. Bài lab mặc định không bật admin API để tránh tạo bề mặt tấn công không cần thiết.

### 13.3. Restore có kiểm chứng

Một quy trình restore hợp lý:

1. Dừng Prometheus và xác minh không tiến trình nào đang ghi vào TSDB đích.
2. **Giữ lại thư mục dữ liệu hiện tại** ở một đường dẫn khác để có phương án quay lui; tránh xóa đè khi chưa có xác nhận.
3. Sao chép **toàn bộ dữ liệu backup đã kiểm tra** vào thư mục bind-mount `./data` mới, bảo toàn ownership/quyền ghi.
4. Kiểm tra khả năng tương thích của dữ liệu với phiên bản Prometheus sử dụng; không tự ý downgrade image khi TSDB đã được nâng định dạng hoặc có thay đổi không tương thích.
5. Khởi động, đọc log, xác nhận readiness, `up`, queries lịch sử và tính đầy đủ dữ liệu.
6. Ghi lại khoảng thời gian mất scrape và quy trình rollback.

Restore phải được **thử định kỳ**, vì có backup nhưng không thể đọc/khôi phục thì chưa đáp ứng yêu cầu phục hồi. Không nên xem Docker volume hoặc `docker compose down` như chiến lược backup.

## 14. Nâng cấp image mà không mất cấu hình và dữ liệu

Với thiết kế bind mount, image chỉ chứa chương trình Prometheus; dữ liệu và cấu hình đã ở ngoài. Điều này làm nâng cấp dễ hơn nhưng **không bảo đảm mọi phiên bản đều tương thích**.

Quy trình khuyến nghị:

1. **Chọn phiên bản**: kiểm tra release notes, thay đổi flags, schema config, khả năng tương thích TSDB và vấn đề bảo mật. Pin image tag/digest đã được kiểm thử, không phụ thuộc `latest` cho production.
2. **Backup**: tạo bản backup/snapshot đã kiểm tra của TSDB; lưu bản cấu hình tương ứng.
3. **Kiểm tra cấu hình** bằng `promtool` của image mục tiêu nếu phù hợp.
4. **Đổi `image`** trong `compose.yaml` rồi tải image phù hợp; xác nhận nguồn registry đáng tin.
5. **Tạo lại container** bằng Compose để nhận image mới, **giữ nguyên mounts**.
6. **Xác minh sau nâng cấp**: log, ready, targets, rules, queries, Grafana, alert delivery và mức sử dụng TSDB.

Ví dụ thao tác **sau khi đã chọn và kiểm tra phiên bản mục tiêu**:

```bash
# Đã cập nhật trường image trong compose.yaml.
docker compose pull prometheus
docker compose up -d --no-deps prometheus
docker compose ps
docker compose logs --tail=100 prometheus
```

`docker compose up -d` sẽ dùng Compose mới và có thể tạo lại container khi cấu hình hoặc image thay đổi. Đường dẫn `./data` vẫn được bind mount; nếu bạn đổi nhầm `source` hoặc `target`, Prometheus có thể khởi chạy với TSDB rỗng, dẫn đến dashboard mất lịch sử.

**Quan trọng:** khả năng quay lại image cũ tùy tương thích dữ liệu trên đĩa. Không giả định mọi upgrade có thể rollback đơn giản bằng cách đổi lại tag; backup và kế hoạch kiểm thử tương thích là bắt buộc cho môi trường quan trọng.

## 15. Bảo mật và vận hành một Prometheus container

Docker giúp đóng gói nhưng không tự bảo vệ toàn bộ Prometheus.

### Giới hạn bề mặt truy cập

- Với lab, publish `127.0.0.1:9090:9090` để chỉ truy cập từ host.
- Production cần thiết kế mạng riêng, firewall, xác thực và TLS qua công cụ thích hợp (reverse proxy hoặc `--web.config.file` theo phiên bản), tránh để HTTP API không bảo vệ trên Internet.
- Không cho phép người không tin cậy sửa `prometheus.yml` hoặc rule files: cấu hình scrape có thể làm Prometheus chủ động kết nối các endpoints; quyền sửa cấu hình là quyền nhạy cảm.
- Giữ mount cấu hình **read-only**, mount dữ liệu chỉ cấp quyền cho user cần ghi.
- Không mount Docker socket `/var/run/docker.sock` vào Prometheus chỉ để làm service discovery nếu chưa có lý do đặc biệt, kiểm soát quyền và đánh giá rủi ro.

### Giám sát chính hệ thống giám sát

Một số truy vấn hữu ích:

```promql
# Tình trạng target tự scrape
up{job="prometheus"}
```

```promql
# Số series TSDB head
prometheus_tsdb_head_series
```

```promql
# Số mẫu đã scrape của từng target
scrape_samples_scraped{job="prometheus"}
```

```promql
# Thời gian scrape
scrape_duration_seconds{job="prometheus"}
```

```promql
# Lỗi thực thi rule trong các nhóm, khi metric này được phiên bản phát ra
prometheus_rule_evaluation_failures_total
```

Theo dõi thêm bộ nhớ tiến trình, CPU, I/O, dung lượng đĩa host, số mẫu ingest, lỗi WAL/compaction và tuổi dữ liệu theo nhu cầu. Không coi `up=1` là bằng chứng mọi recording rule, alert hay Grafana panel hoạt động đúng. Muốn phát hiện **Prometheus process đã chết**, cần một nguồn theo dõi bên ngoài, vì tiến trình chết không thể tự cảnh báo.

### Khi kết nối Grafana

Grafana chạy trên host có thể truy cập `http://127.0.0.1:9090` trong lab. Nếu **Grafana cũng chạy trong container khác**, `127.0.0.1` trong container Grafana là chính Grafana, không phải Prometheus. Khi hai service nằm trên cùng Compose network, dùng địa chỉ dịch vụ như `http://prometheus:9090` và kiểm tra policy mạng.

## 16. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/khắc phục |
| --- | --- | --- |
| Container khởi động rồi thoát ngay | `prometheus.yml` sai cú pháp hoặc file không nằm trong mount | Chạy `promtool check config`, xem log, đối chiếu `--config.file` |
| `permission denied` tại `/prometheus` | Host bind directory không cho user container ghi | Kiểm tra UID/GID, filesystem/SELinux và ownership của đúng thư mục dữ liệu |
| Lỗi `read-only file system` khi ghi WAL | Đặt `read_only` nhầm lên mount TSDB hoặc host filesystem read-only | Đảm bảo `./data → /prometheus` có quyền ghi |
| Prometheus chạy nhưng mất lịch sử sau tạo lại container | Đổi `source` mount, không mount dữ liệu, hoặc đổi `--storage.tsdb.path` | Kiểm tra `docker inspect .Mounts`, đường dẫn host cũ và backup |
| `curl 127.0.0.1:9090` thất bại | Container chưa ready, cổng xung đột, port publish sai | `docker compose ps`, logs, `/-/ready`, trạng thái cổng |
| Target `DOWN` dù Prometheus ready | Endpoint scrape sai, DNS/network/TLS/firewall, timeout | Xem `/targets` và lỗi scrape cụ thể |
| Scrape ứng dụng khác bằng `localhost` nhưng không thấy | `localhost` trỏ vào container Prometheus | Dùng tên service Docker và port nội bộ |
| Sửa `prometheus.yml` nhưng không có hiệu lực | Chưa reload/restart hoặc reload lỗi | `promtool`, SIGHUP hoặc restart, xem log |
| Rules không xuất hiện | `rule_files` sai đường dẫn hoặc file không nằm trong mount | Kiểm tra glob, file YAML và log nạp rule |
| `up=1` nhưng metric ứng dụng bị thiếu | Metric chưa được instrument hoặc đã bị relabel/drop | So endpoint `/metrics` với PromQL, kiểm tra labels |
| TSDB tăng rất nhanh | Scrape interval dày, retention dài, cardinality cao | Kiểm tra số series, nhãn động, histogram buckets và dung lượng |
| Cảnh báo không gửi thông báo | Alert rule chưa firing hoặc chưa cấu hình Alertmanager | Xem rules/alerts, kết nối Alertmanager và routing |
| `docker compose down -v` làm mất volume | Dùng named volume và lệnh xóa volume | Khôi phục từ backup nếu có; quy định thao tác dọn dẹp |
| Lỗi khi upgrade/downgrade | Flags thay đổi hoặc dữ liệu không tương thích | Xem release notes, restore backup đã xác minh, không tự sửa file TSDB |

### Quy trình chẩn đoán theo thứ tự

1. **Container:** `docker compose ps` có đang chạy không? Log có lỗi parse config, TSDB hoặc permission?
2. **Mount:** config có ở `/etc/prometheus`, dữ liệu có ở `/prometheus` đúng mode không?
3. **Process:** `/-/ready` có trả kết quả hợp lệ và web có lắng nghe 9090?
4. **Scrape:** `/targets` có job mong đợi và trạng thái UP không?
5. **Data:** `up`, `count_over_time` và metrics nội bộ có mẫu mới không?
6. **Rules:** expression có dữ liệu, đánh giá thành công, Alertmanager có nhận khi firing?
7. **UI và long-term:** Grafana datasource kết nối đúng mạng, nhãn không bị đổi, TSDB còn dung lượng, retention phù hợp?

Đi từ lớp container ra lớp ứng dụng giúp tránh sửa sai tầng. Ví dụ target scrape bị DOWN do dùng `localhost` sai container thì thay retention hoặc TSDB không giải quyết vấn đề.

## 17. Bài thực hành tổng hợp

### Bài 1 — Chứng minh hai mount độc lập

Yêu cầu:

1. Tạo hai thư mục host `config/` và `data/`.
2. Mount `config/` chỉ đọc vào `/etc/prometheus`.
3. Mount `data/` có quyền ghi vào `/prometheus`.
4. Chạy Compose và kiểm tra cả hai mount qua `docker inspect`.
5. Tạo lại container, xác nhận file cấu hình vẫn nguyên vẹn và lịch sử mẫu cũ còn truy vấn được.

**Đáp án mong đợi:** hai mount có `Destination` khác nhau và đúng quyền; Prometheus self-scrape được; tạo lại container không xóa dữ liệu trên host. Cần giải thích rằng khi container dừng, các **mẫu không được thu thập trong khoảng thời gian đó** sẽ không tự xuất hiện trở lại.

### Bài 2 — Tìm lỗi cấu hình

Cho Compose sai:

```yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    volumes:
      - ./config:/etc/prometheus:ro
      - ./data:/var/lib/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
```

**Câu hỏi:** Vì sao dữ liệu có thể biến mất khi tạo lại container?

**Gợi ý:** `./data` được mount vào `/var/lib/prometheus` nhưng cờ `--storage.tsdb.path` lại trỏ `/prometheus`. Kết quả Prometheus ghi dữ liệu vào đường dẫn **không được mount**, có thể nằm trong writable layer. Sửa `target: /prometheus` hoặc sửa cờ storage để thống nhất; kiểm tra thực tế mounts trước khi coi đã an toàn.

### Bài 3 — Giải thích network namespace

Prometheus và ứng dụng `checkout` chạy ở hai container khác nhau trên cùng Compose network. Ứng dụng công bố `/metrics` ở port 8080. Cấu hình nào hợp lý hơn?

```yaml
# Sai với hầu hết bố trí hai container độc lập:
targets: ["localhost:8080"]

# Đúng nếu checkout là tên service có thể phân giải trong cùng network:
targets: ["checkout:8080"]
```

**Giải thích:** `localhost` trong Prometheus là **Prometheus container**, không phải checkout container. Tên service được DNS nội bộ Compose phân giải khi cùng network và service/port phù hợp.

### Bài 4 — Phân biệt persistence và backup

Một nhóm nói: “Đã bind-mount `./data` nên không cần backup.” Hãy phản biện.

**Gợi ý:** bind mount giúp dữ liệu **không mất theo container**, nhưng vẫn có thể mất do lỗi đĩa, xóa nhầm thư mục, hỏng filesystem, mất host hoặc thao tác quản trị sai. Backup cần bản sao độc lập, nhất quán và được **thử restore**; nếu cần snapshot online, phải dùng quy trình phù hợp với Prometheus và kiểm soát admin API.

### Bài 5 — Viết runbook thay cấu hình không gián đoạn dài

Hãy viết một quy trình:

1. Sửa `config/prometheus.yml` hoặc file rules trên host.
2. Kiểm tra `docker compose config` và `promtool check config`.
3. Gửi `SIGHUP` để Prometheus reload, không bật admin API.
4. Kiểm tra log, trạng thái targets, kết quả query và rules.
5. Nếu reload lỗi, sửa/khôi phục cấu hình và reload lại theo quy trình; không kết luận thành công chỉ vì lệnh gửi signal trả mã 0.

**Tiêu chí hoàn thành:** giải thích được vì sao config mount nên read-only, TSDB mount phải writable, `--storage.tsdb.path` phải trùng đường dẫn mount dữ liệu và việc reload config không thay đổi command-line flags.

## 18. Tổng kết và checklist triển khai

Trước khi coi một Prometheus chạy Docker là sẵn sàng, hãy tự xác nhận:

- [ ] Image được chọn từ nguồn tin cậy, tag/digest đã được kiểm thử và có kế hoạch nâng cấp.
- [ ] File `prometheus.yml` và rules nằm ngoài container, mount **read-only**.
- [ ] TSDB nằm ngoài container, mount **read-write** và trùng `--storage.tsdb.path`.
- [ ] User của tiến trình có quyền ghi, filesystem và dung lượng phù hợp.
- [ ] Giao diện/API không vô tình mở ra Internet, admin/lifecycle API bị kiểm soát.
- [ ] `promtool check config`, readiness, `/targets` và các query PromQL quan trọng đều được xác minh.
- [ ] Reload hoặc restart đã có quy trình; các thay đổi flags được tạo lại container có kiểm soát.
- [ ] Dữ liệu vẫn còn sau khi tạo lại container, nhưng backup/restore có quy trình **riêng**.
- [ ] Retention, cardinality, WAL/TSDB và dung lượng đĩa có giám sát.
- [ ] Grafana, recording/alerting rules và Alertmanager được kiểm tra theo nhu cầu, không đánh đồng `up=1` với toàn bộ hệ thống khỏe.

**Thông điệp then chốt:** Docker giúp Prometheus dễ đóng gói và tái triển khai, nhưng chính việc **tách cấu hình và TSDB khỏi container**, gắn đúng đường dẫn, cấp đúng quyền, kiểm chứng persistence và duy trì backup mới làm hệ thống có thể vận hành an toàn. Khi nền tảng này ổn định, bạn có thể phát triển tiếp pipeline **scrape → discovery/relabeling → TSDB → PromQL → rules → Grafana** mà không phụ thuộc vào vòng đời ngắn của một container.
