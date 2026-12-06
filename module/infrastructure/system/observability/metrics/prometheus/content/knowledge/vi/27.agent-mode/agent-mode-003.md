# Chọn cờ khởi động theo phiên bản và kiểm tra chế độ đang chạy

Một nhóm vận hành nâng Prometheus từ nhánh 2.x lên 3.x. Manifest triển khai vẫn truyền `--enable-feature=agent`. Pod báo Running, endpoint `/-/ready` trả thành công, nhưng workload không còn vận hành như một **Prometheus Agent**. Những dashboard trước kia dựa vào remote write có thể thiếu metrics, trong khi health check chỉ xác nhận tiến trình đã khởi động. Trường hợp ngược lại, một nhóm thêm `--agent` vào binary Prometheus 2.x: tiến trình từ chối cờ chưa được nhận diện rồi liên tục restart.

Vấn đề không nằm ở việc viết đúng một mẫu lệnh cho mọi phiên bản. **Chế độ Agent từng là feature flag thử nghiệm trong Prometheus 2.x, sau đó trở thành chế độ ổn định với cờ khởi động riêng trong 3.x.** Vì thế mọi runbook triển khai phải kiểm tra **phiên bản binary thực tế → danh sách flags mà binary hỗ trợ → lệnh được process/container thực thi → dấu hiệu runtime chứng minh đang chạy Agent → dữ liệu thực tới receiver**.

Bài thuộc chương **Chế độ Agent** trong module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ scrape/discovery/relabeling, thiết kế nhãn và PromQL đến recording/alerting rules, TSDB, Grafana, remote storage, hiệu năng/cardinality. Chủ đề này tập trung đúng vào **chọn cờ khởi động theo phiên bản** và **xác minh runtime mode**; remote-write tuning, WAL internals và thiết kế backend phân tán được nhắc đến ở mức cần thiết để chẩn đoán đúng.

**Quy tắc quan trọng:** `--agent` không phải tên khác của `remote_write` trong YAML; **không có một khóa `agent: true` trong Prometheus YAML** thay thế cờ startup. Chọn Agent là một **startup decision**. Sửa `prometheus.yml` hoặc gọi reload configuration không tự chuyển đổi được chế độ Server ↔ Agent.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Prometheus Server mode** và **Agent mode**, đặc biệt về local query, rule evaluation và lưu trữ.
2. Chọn đúng cờ trên **Prometheus 2.32–2.55** so với **Prometheus 3.x**, không sao chép runbook cũ thiếu kiểm chứng.
3. Dùng `prometheus --version`, `prometheus --help`, `promtool --version` và tài liệu **đúng minor version** để chọn flags.
4. Hiểu sự khác nhau giữa `--storage.agent.path` và `--storage.tsdb.path`, cùng những flags có chú thích **Agent only / Server only**.
5. Viết ví dụ khởi động cho **binary trực tiếp, systemd, Docker và Kubernetes** có đường dẫn, ports, volume và remote write rõ ràng.
6. Xác minh qua **process command line**, **startup logs**, **HTTP status endpoints**, **feature endpoint khi có**, và **hành vi query/rules**.
7. Phân biệt `/-/healthy`, `/-/ready` với **remote-write pipeline khỏe**; không coi readiness=200 là chứng minh metrics đã tới backend.
8. Dùng `promtool check config --agent` khi phiên bản hỗ trợ và biết nó **không kiểm tra trực tiếp** auth/network/receiver.
9. Chẩn đoán lỗi do flag bị bỏ, flag chưa được hỗ trợ, YAML không hợp lệ trong Agent mode, sai data path hoặc quyền ghi.
10. Lập bảng nghiệm thu/rollback an toàn khi chuyển Server→Agent hay nâng cấp Agent 2.x→3.x.

## 2. Agent mode là gì và khác Server mode ở đâu?

Prometheus Agent **vẫn dùng pull** để thu metrics: service discovery tìm targets, scrape exporters, relabeling xử lý labels và samples. Sau đó Agent giữ dữ liệu trong một **WAL tối ưu cho chuyển tiếp** và đẩy qua **remote write** tới backend trung tâm để lưu/query.

```mermaid
flowchart TD
    EX["Exporters /metrics"] --> SD["Service discovery / scrape / relabel"]
    SD --> MODE{"Mode của binary"}
    MODE -->|"Server"| TSDB["Local TSDB blocks + query engine"]
    TSDB --> QR["Local PromQL, recording/alerting rules"]
    TSDB --> RW1["Remote write (tùy chọn)"]
    MODE -->|"Agent"| WAL["Agent WAL: buffer phục vụ remote write"]
    WAL --> RW2["Remote-write queue / shards / batches"]
    RW1 --> REC["Remote receiver / trung tâm"]
    RW2 --> REC
    REC --> DASH["Central PromQL / Grafana / Alerting"]
```

| Năng lực | Server mode | Agent mode |
|---|---|---|
| Scrape exporters | Có | Có |
| Service discovery và target relabeling | Có | Có |
| Metric relabeling | Có | Có |
| Remote write | Tùy chọn | **Mục đích chính** |
| TSDB local có blocks lịch sử để query | Có | **Không**; dùng Agent WAL tối ưu forwarding |
| API đánh giá PromQL tại local instance | Có | **Không** |
| Recording rules tại local instance | Có | **Không** |
| Alerting rules / gửi Alertmanager từ local | Có | **Không** |
| Web UI/status, targets, discovery | Có | Có, nhưng khả năng query bị vô hiệu |
| Dữ liệu khi receiver mất mạng | Local TSDB theo retention | Agent WAL buffer hữu hạn; phụ thuộc retention/phiên bản |

**Agent không phải một exporter và cũng không phải một Prometheus Server “đã tắt giao diện query”.** Mô hình dữ liệu bền vững khác. Nếu đang chạy alerting/recording rules trên Server và chuyển sang Agent mà không chuyển rules tới nơi khác, **chức năng đó mất đi**.

### 2.1. Khi nào nên chọn Agent?

Hợp lý khi mục tiêu là **scrape gần workload rồi chuyển toàn bộ hoặc một phần metrics tới hệ lưu/query trung tâm** như backend Remote-Write tương thích. Một Agent có thể giảm overhead so với full TSDB Server trên cùng lượng scrape, nhưng không có nghĩa nó **không dùng RAM, CPU hoặc disk**.

Không nên chuyển sang Agent nếu ứng dụng phụ thuộc trực tiếp:

- Grafana data source query PromQL tới Prometheus cục bộ.
- Local recording/alerting rules.
- Local long-term TSDB blocks để truy cứu sự cố không cần mạng.
- Remote read/federation/query semantics được thực hiện bởi chính Server.

**Quyết định mode là quyết định kiến trúc**, không đơn thuần tuning RAM.

## 3. Bảng phiên bản → cờ khởi động chính xác

| Binary Prometheus | Trạng thái Agent mode | Cờ cần dùng | Điều cần nhớ |
|---|---|---|---|
| **Trước 2.32.0** | Chưa có Agent mode chính thức | Không áp dụng | Cần nâng version nếu muốn Agent |
| **2.32.0 đến 2.55.x** | Agent mode ở dạng **feature flag** | `--enable-feature=agent` | Đây là cách bật Agent trong nhánh 2.x tương ứng |
| **3.0.0 và các bản 3.x hiện hành** | Agent mode đã được **ổn định hóa** | `--agent` | `agent` đã bị gỡ khỏi danh sách `--enable-feature` |

Prometheus 2.32.0 ra mắt Agent dưới feature flag; đến 3.0, tài liệu migration yêu cầu **dùng `--agent` riêng**. Một số bản 3.x có thể chỉ cảnh báo/bỏ qua tên feature cũ, **không được dựa vào đó để bật mode**. Đặc biệt không kết luận “tiến trình không báo lỗi ⇒ đã ở Agent”.

### 3.1. Cách chọn cờ bằng dữ kiện thực, không bằng tên chart

```bash
# Chạy đúng binary thực sự được deploy.
/usr/local/bin/prometheus --version

# Quan sát danh sách flags từ binary đó.
/usr/local/bin/prometheus --help
```

Với 2.x, trong `--help` / `--enable-feature`, kiểm tra có `agent` không. Với 3.x, kiểm tra flag độc lập `--agent` và mục ghi “Run Prometheus in Agent mode”.

**Không suy cờ theo tên Helm release** `prometheus-agent`, Kubernetes Deployment label hay image tag tự đặt. Tên workload không khẳng định binary chạy chế độ nào.

### 3.2. Nếu không rõ bản 2.x có hỗ trợ Agent?

```text
Không biết phiên bản → KHÔNG đoán cờ.
    ↓
Lấy --version trên binary/container đang chạy.
    ↓
Xem --help của chính binary.
    ↓
Đối chiếu tài liệu của đúng bản.
    ↓
Chọn flag, kiểm tra config, chạy canary, xác minh runtime.
```

Với một binary custom/vendor build, bảng phiên bản là hướng dẫn ban đầu; **khả năng thực của binary** do help/version, build và kiểm tra runtime xác nhận.

## 4. Vì sao bài hướng dẫn cũ dễ khiến Prometheus 3.x sai mode?

Ví dụ tài liệu năm 2021:

```bash
# ĐÚNG cho một số Prometheus 2.x, KHÔNG dùng để bật Agent ở 3.x.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --enable-feature=agent
```

Ví dụ 3.x:

```bash
# ĐÚNG với binary Prometheus 3.x có flag --agent.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml
```

**Lỗi nguy hiểm nhất:** khi nâng major version, cờ cũ có thể không còn tác dụng nhưng process vẫn lên Server mode. Nếu người vận hành chỉ kiểm tra `/-/ready`, có thể bỏ sót việc Server mode đang sử dụng `--storage.tsdb.path`, tiếp nhận rules cũ, lưu blocks cục bộ và không có đường remote write đã mong đợi.

### 4.1. Một cờ `--enable-feature` có nhiều giá trị không có nghĩa Agent vẫn là feature

Prometheus 3.x vẫn hỗ trợ **một số** feature flags:

```bash
prometheus --enable-feature=metadata-wal-records
```

Nhưng `agent` **không nằm** trong danh sách đó nữa. Không nhầm “`--enable-feature` còn tồn tại” với “`--enable-feature=agent` còn bật được Agent”.

### 4.2. Cấm đổi mode bằng config reload

Việc reload `prometheus.yml` qua `SIGHUP` hoặc `POST /-/reload` (khi được bật) chỉ thay **phần cấu hình reloadable**, không thêm/xóa CLI flag của tiến trình. Muốn chuyển Server ↔ Agent phải chỉnh **startup command** và **khởi động lại có kiểm soát**, đồng thời chuẩn bị data path và backend/query architecture.

## 5. Phân biệt flags dùng chung, Agent only và Server only

Tài liệu CLI của Prometheus ghi rõ “Use with agent mode only” hoặc “Use with server mode only” cho nhiều cờ.

| Cờ | Phạm vi | Tác dụng |
|---|---|---|
| `--agent` | Agent, Prometheus 3.x | Chọn chế độ Agent |
| `--enable-feature=agent` | Agent, Prometheus 2.32–2.55 | Cách bật Agent 2.x |
| `--config.file` | Cả hai | Chọn file YAML cấu hình scrape/remote_write |
| `--web.listen-address` | Cả hai | Chọn HTTP listen address/port |
| `--web.external-url` | Cả hai | URL public khi sau reverse proxy |
| `--storage.agent.path` | **Agent only** | Đường dẫn Agent WAL/data |
| `--storage.agent.wal-compression` | **Agent only** | Nén WAL Agent, theo binary hiện hành |
| `--storage.agent.retention.min-time` | **Agent only** | Thời gian tối thiểu xem xét trước khi truncate WAL |
| `--storage.agent.retention.max-time` | **Agent only** | Tuổi tối đa mẫu trước khi có thể bị xóa cưỡng bức khi truncate |
| `--storage.tsdb.path` | **Server only** | Thư mục TSDB local có persistent blocks |
| `--storage.tsdb.retention.time` | **Server only**, một số bản đã deprecated | Retention blocks Server; không phải WAL Agent |
| `--query.timeout` | **Server only** | Giới hạn thực thi PromQL query |
| `--query.max-samples` | **Server only** | Giới hạn samples trong query engine |

**Không được dùng `--storage.tsdb.path` để “chỉ đường WAL” của Agent.** Khi Agent hoạt động, data path phù hợp là `--storage.agent.path`; hai path phục vụ hai cơ chế lưu trữ khác nhau.

### 5.1. Default flags có thể đổi theo bản phát hành

Tài liệu command line hiện hành liệt kê, trong nhóm Agent:

```text
--storage.agent.path=data-agent/
--storage.agent.wal-compression=true
--storage.agent.retention.min-time=5m
--storage.agent.retention.max-time=4h
```

Đây là **các giá trị hiển thị trong tài liệu CLI của bản mới**, không phải cam kết mặc định cho mọi Prometheus 2.x, distro hay operator. Bài giới thiệu Agent đời đầu nói về buffer thời gian ngắn khác trị mặc định mới. **Khi có khác nhau, ưu tiên `--help`/`/api/v1/status/flags` của chính binary đang chạy.**

### 5.2. Agent WAL retention không phải local block retention

Ngay cả khi bản Agent cho phép cấu hình `retention.max-time=4h`, **đó không phải bảo đảm** mọi sample chưa gửi sẽ được lưu đúng bốn giờ không điều kiện. WAL truncation, disk pressure, remote-write backpressure, version và thành phần queue đều có ảnh hưởng. Không đặt retention Agent giống Server 15 ngày rồi giả định có local TSDB 15 ngày để query.

## 6. Mẫu cấu hình YAML tối thiểu hợp lệ cho Agent

```yaml
# /etc/prometheus/agent.yml — ví dụ sử dụng trong lab/staging.
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: agent-lab
    replica: agent-a

scrape_configs:
  - job_name: node
    static_configs:
      - targets:
          - node-exporter:9100

  - job_name: self
    static_configs:
      - targets:
          - 127.0.0.1:9095

remote_write:
  - name: central
    url: https://metrics-receiver.example.internal/api/v1/push
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 10
      max_samples_per_send: 2000
      batch_send_deadline: 5s
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/receiver-ca.pem
```

Mẫu này cần **thay receiver URL, DNS exporter, CA/token và network policy** để chạy thật. Nếu chỉ chạy lab cô lập không có receiver, tạo một receiver thử nghiệm theo tài liệu chính thức, không đẩy telemetry đến địa chỉ không được ủy quyền. Port 9095 được dùng trong **toàn bộ ví dụ của bài** vì ta sẽ **chỉ định rõ** `--web.listen-address=0.0.0.0:9095`; không dựa vào port mặc định.

**Không có trong Agent YAML:**

```yaml
# CHỐNG CHỈ ĐỊNH trong Agent mode: đừng trộn vào config Agent.
rule_files:
  - /etc/prometheus/rules.yml
alerting:
  alertmanagers: []
remote_read: []
```

Những sections liên quan **rules, alerting, remote_read** bị cấm/không có chức năng ở Agent mode trong các bản tương ứng; ví dụ trên chỉ để **nêu anti-pattern**, không phải file để copy/chạy.

### 6.1. Có cần ít nhất một `remote_write`?

**Về kiến trúc: có**, nếu muốn Agent chuyển metrics và tạo giá trị. Một số bản 2.x từng yêu cầu ít nhất một remote write target để load config thành công; các bản 3.x mới có thể cho phép config không có `remote_write` nhưng **Agent sẽ không chuyển dữ liệu tới nơi nào**. Dù startup thành công, không được nghiệm thu khi không có receiver được cấu hình và thử gửi thực tế.

### 6.2. Config chỉ mô tả scrape/remote, không quyết định mode

Cùng một YAML có `scrape_configs` và `remote_write` **có thể được chạy bằng Server mode** nếu thiếu cờ `--agent` trên 3.x. Một config file tên `agent.yml` cũng không chứng minh Agent mode. Nguồn sự thật là **binary + startup args + runtime behavior**.

## 7. Khởi động binary 3.x trong lab theo cách kiểm chứng được

```bash
# Bước 1: phiên bản và khả năng của binary.
prometheus --version
prometheus --help

# Bước 2: kiểm tra config bằng promtool cùng phiên bản.
promtool --version
promtool check config --agent /etc/prometheus/agent.yml

# Bước 3: khởi động Prometheus Agent.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=127.0.0.1:9095
```

**Điều kiện:** binary hỗ trợ `--agent` và `promtool check config --agent`, thư mục WAL có quyền ghi, endpoint remote_write có đường mạng/credentials. Nếu `promtool` cũ không có `--agent`, xem `promtool check config --help` của bản đó và dùng cú pháp tương ứng; không xem lỗi unknown flag của promtool là chứng cứ Agent binary không hỗ trợ.

### 7.1. Phiên bản 2.32–2.55

```bash
# Đúng trong nhánh 2.x có Agent feature flag.
prometheus \
  --enable-feature=agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=127.0.0.1:9095
```

**Đừng chạy lệnh 2.x trên 3.x**. Với cả hai, xem `--help` để biết các option storage-agent/retention được phiên bản đó chấp nhận.

### 7.2. Không dùng volume TSDB Server cũ cho Agent

```text
/var/lib/prometheus-server/   # Dữ liệu TSDB Server theo --storage.tsdb.path
/var/lib/prometheus-agent/    # Dữ liệu WAL Agent theo --storage.agent.path
```

Hai thư mục phải tách biệt. Trước khi chuyển mode từ Server sang Agent, cần hoàn tất backup/retention/di trú rule/query theo quy trình. Không đổi đường dẫn rồi trỏ Agent vào cùng data directory của Server; không cho hai tiến trình ghi chung volume.

## 8. Khởi động bằng systemd: cờ phải nằm trong `ExecStart` thật

Với Linux triển khai Prometheus như một systemd service, phần quan trọng nhất là **lệnh chạy thực tế** được systemd sử dụng, không phải nội dung file tài liệu nội bộ.

```ini
# /etc/systemd/system/prometheus-agent.service — mẫu lab, cần chỉnh quyền/paths.
[Unit]
Description=Prometheus Agent (remote-write only)
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=prometheus
Group=prometheus
ExecStart=/usr/local/bin/prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=127.0.0.1:9095
Restart=on-failure
RestartSec=5s
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
```

**Đây là mẫu cho Prometheus 3.x.** Các dòng nối tiếp của `ExecStart` tuân theo cú pháp systemd; kiểm tra bằng `systemd-analyze verify` của máy thực và quan sát `systemctl cat`. Cần tạo trước tài khoản `prometheus`, thư mục WAL có quyền ghi cho account đó và các tệp cấu hình/secret đọc được đúng quyền.

### 8.1. Kiểm tra thứ tự vận hành

```bash
# Kiểm tra unit file và override/drop-ins.
sudo systemctl cat prometheus-agent.service
sudo systemd-analyze verify /etc/systemd/system/prometheus-agent.service

# Chỉ thực hiện sau khi đã review/phe duyệt cấu hình mới.
sudo systemctl daemon-reload
sudo systemctl restart prometheus-agent.service

# Xác minh trạng thái, command line và nhật ký.
systemctl status prometheus-agent.service --no-pager
systemctl show prometheus-agent.service -p ExecStart -p MainPID
journalctl -u prometheus-agent.service -n 100 --no-pager
```

**Lưu ý:** chạy `systemctl restart` là một thay đổi trạng thái dịch vụ. Trên production phải theo quy trình change management và ưu tiên rolling/canary. Các lệnh là ví dụ để người học tự thực hiện ở lab, không phải bước đã được thực thi trong bài.

### 8.2. Những nguồn làm lệch lệnh chạy

| Nguồn | Rủi ro |
|---|---|
| `ExecStart` trong unit chính | Dùng nhầm `--enable-feature=agent` khi nâng lên 3.x |
| Override ở `/etc/systemd/system/...service.d/*.conf` | Ghi đè hoàn toàn `ExecStart` cũ |
| `EnvironmentFile` | Biến được thay thế khác với kỳ vọng |
| Wrapper shell script | Script chọn binary/cờ khác so với unit |
| Binary qua symlink | `prometheus --version` gọi từ shell khác binary systemd thực chạy |
| Multiple services | Có `prometheus.service` Server và `prometheus-agent.service` Agent cùng chạy |

**Nguồn kiểm chứng ưu tiên:** `systemctl cat` + `systemctl show ... ExecStart/MainPID` + command line của PID đang chạy, sau đó kiểm tra HTTP runtime/logs.

### 8.3. Quan sát process flags trên Linux

```bash
pid=$(systemctl show --value -p MainPID prometheus-agent.service)
tr '\0' ' ' < "/proc/$pid/cmdline"
```

Điều này phản ánh **argv của process** được kernel lưu (nếu có quyền đọc), không phải nội dung YAML. Không in command line ra logs công khai nếu flags chứa secrets; riêng `authorization.credentials_file` tốt hơn việc đưa token trực tiếp vào startup args.

## 9. Docker: thứ tự entrypoint/command và port

Một image Prometheus 3.x có thể chạy ở Agent mode bằng `--agent`, nhưng phải **kiểm tra image tag thực tế và help**. Mẫu:

```bash
# Dùng image 3.x đã được kiểm định/pin digest trong tổ chức.
# Ví dụ tag cụ thể để minh họa, không mặc định phù hợp hệ production.
docker run --rm \
  --name prometheus-agent-lab \
  --network monitoring-lab \
  -p 127.0.0.1:9095:9095 \
  -v /lab/agent.yml:/etc/prometheus/agent.yml:ro \
  -v /lab/prometheus-agent-data:/prometheus-agent \
  quay.io/prometheus/prometheus:v3.16.0 \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/prometheus-agent \
  --web.listen-address=0.0.0.0:9095
```

Đây là **mẫu cách truyền args**, không phải lệnh chắc chắn chạy trên mọi máy: Docker network `monitoring-lab`, các paths bind mounts, receiver DNS và quyền ghi volume phải được chuẩn bị. Image tag phải được kiểm tra với registry nội bộ và pin theo chính sách; tránh dùng `latest` trong production.

### 9.1. Xác minh image và container đang dùng

```bash
# Phiên bản binary ngay trong image.
docker run --rm \
  --entrypoint /bin/prometheus \
  quay.io/prometheus/prometheus:v3.16.0 \
  --version

# Image ID, actual configured args và trạng thái container.
docker inspect prometheus-agent-lab \
  --format 'Image={{.Image}} Path={{.Path}} Args={{json .Args}}'

docker logs --tail 100 prometheus-agent-lab
```

**Đọc `docker inspect` và logs của container thực**, không chỉ compose source YAML. Một image mới có thể được chạy với command cũ sau rollout lỗi; biến/entrypoint cũng có thể thay đổi đường đi.

### 9.2. Cảnh báo cổng mặc định

Tài liệu giới thiệu Agent có nêu cổng **9095**, nhưng một số bản CLI hiển thị mặc định `--web.listen-address=0.0.0.0:9090`. Để tránh nhầm, **bài này luôn thiết lập `--web.listen-address=...:9095` rõ ràng**. Trên production, xác minh cổng từ process argv, logs, Service và địa chỉ thật đang lắng nghe.

**Không coi `9095` là một dấu hiệu bất biến để xác nhận mode.** Server mode cũng có thể lắng nghe ở 9095 nếu được cấu hình; Agent có thể lắng nghe ở 9090 hoặc cổng khác.

## 10. Kubernetes: `args` phải khớp image, không chỉ Helm values

Ví dụ phần container của một `Deployment` Kubernetes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus-agent-lab
  namespace: monitoring
spec:
  replicas: 1
  selector:
    matchLabels:
      app: prometheus-agent-lab
  template:
    metadata:
      labels:
        app: prometheus-agent-lab
    spec:
      containers:
        - name: prometheus-agent
          image: quay.io/prometheus/prometheus:v3.16.0
          args:
            - --agent
            - --config.file=/etc/prometheus/agent.yml
            - --storage.agent.path=/prometheus-agent
            - --web.listen-address=0.0.0.0:9095
          ports:
            - name: http
              containerPort: 9095
          readinessProbe:
            httpGet:
              path: /-/ready
              port: http
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /-/healthy
              port: http
            periodSeconds: 30
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: agent-wal
              mountPath: /prometheus-agent
      volumes:
        - name: config
          configMap:
            name: prometheus-agent-lab
        - name: agent-wal
          emptyDir: {}
```

**Đây là manifest học tập**, chưa đủ cho production: ConfigMap phải tồn tại; nếu `agent.yml` có secret references cần mount Secret riêng; `emptyDir` mất dữ liệu sau khi Pod bị hủy/recreate, vì vậy **không đảm bảo phục hồi backlog WAL khi Pod chuyển node**. Production cần thiết kế persistence/PVC, securityContext, resources, NetworkPolicy và lifecycle phù hợp.

### 10.1. Lấy command/args đã triển khai

```bash
# Kiểm tra YAML thực trong API server.
kubectl -n monitoring get deployment prometheus-agent-lab -o yaml

# Kiểm tra image, command/args và trạng thái Pod đang chạy.
kubectl -n monitoring get pods -l app=prometheus-agent-lab -o wide
kubectl -n monitoring describe pod -l app=prometheus-agent-lab

# Đọc log startup Agent (chọn Pod cụ thể khi có nhiều Pod).
kubectl -n monitoring logs deploy/prometheus-agent-lab \
  -c prometheus-agent --tail=100
```

Chọn tên release/namespace/service thực thay vì copy mọi giá trị lab. Khi dùng Helm hoặc Prometheus Operator, manifest đầu ra có thể khác templates/values; nguồn kiểm tra phải là **PodSpec và binary đang chạy**, không chỉ file `values.yaml`.

### 10.2. Helm values và lỗi “thừa hai dấu gạch ngang”

Một số Helm chart khai báo `extraFlags` là **tên flag không có tiền tố `--`**, rồi template tự thêm dấu gạch khi render. Nếu người dùng truyền `--agent` vào một field như vậy, PodSpec có thể thành `----agent` (sai). Chart khác yêu cầu truyền args đầy đủ.

**Không có cú pháp Helm chung cho mọi chart.** Cách đúng:

1. Xem schema của **chart version đang cài**.
2. Render `helm template` trong CI hoặc staging.
3. Đọc `args` thật ở manifest và Pod.
4. Xác minh binary hỗ trợ cờ với `--help`.
5. Xác nhận runtime mode qua logs/API/feature endpoint.

Ví dụ bảng **chỉ mang tính minh họa**:

| Chart value input | Nếu chart tự thêm `--` | Kết quả |
|---|---|---|
| `agent` | `--agent` | Có thể đúng trên Prometheus 3.x |
| `--agent` | `----agent` | Sai |
| `enable-feature=agent` | `--enable-feature=agent` | Chỉ phù hợp Prometheus 2.x |

**Không sửa chart template của môi trường production theo phỏng đoán.** Kiểm tra outputs rồi mới triển khai.

## 11. Kiểm tra file cấu hình ở đúng mode

Việc parse một YAML hợp lệ **không có nghĩa** YAML đó hợp lệ cho Agent mode. Ví dụ Server config có `rule_files` hoặc `remote_read` có thể hợp lệ khi Server chạy nhưng bị từ chối khi Agent load.

### 11.1. Với promtool bản hỗ trợ `--agent`

```bash
promtool --version
promtool check config --help

# Kiểm tra Agent config theo Agent rules.
promtool check config --agent /etc/prometheus/agent.yml
```

**Kết quả PASS của promtool** chỉ xác minh cấu hình/những tệp tham chiếu theo khả năng tool, không chứng minh:

- DNS receiver phân giải được từ container/Pod.
- Secret/token đúng với tenant.
- TLS chain/CA của receiver hợp lệ.
- Receiver hỗ trợ version protobuf đang cấu hình.
- Agent đang được khởi động với đúng `--agent`.
- Samples đã xuất hiện trên backend.

### 11.2. Nếu promtool không hỗ trợ `--agent`

Một số bản cũ không có cờ tương đương hoặc semantics khác. Không được cố sửa bằng cách xóa `rule_files` cho qua rồi bỏ qua việc kiểm tra version. Hãy dùng `promtool check config --help` thực của bản được cài, và thử khởi động canary trong môi trường lab để xác minh behavior.

**Quan trọng:** `promtool --version` và `prometheus --version` phải được so đối chiếu, vì dùng promtool mới để kiểm tra YAML cho binary cũ (hoặc ngược lại) có thể bỏ sót incompatibility.

## 12. Runtime proof 1 — log startup phải nói rõ Agent

Khi Prometheus 3.x khởi động, log của bản hiện hành có dạng:

```text
Starting Prometheus Agent ... mode=agent ... version=...
```

**Dòng trên mô tả pattern, không cam kết format logging chính xác**; Prometheus log format/wording có thể thay đổi theo bản phát hành và tùy cài đặt `log.format`. Ở các bản 2.x, log có thể dùng wording khác, nên:

1. Xác nhận process ID/container ID gắn với log.
2. Tìm thông tin mode/Agent trong giai đoạn startup, không chỉ các dòng “Server is ready to receive web requests”.
3. Kiểm tra log không có lỗi config/load storage/remote write.
4. Đối chiếu với runtime API và cấu trúc data directory.

### 12.1. Log chỉ là một bằng chứng, không phải toàn bộ nghiệm thu

Log cũ từ container trước restart có thể nói `mode=agent` trong khi process mới lại Server mode. Vì vậy **chỉ đọc log mới nhất của đúng PID/POD**, sau đó xác minh một endpoint runtime ở process hiện tại.

## 13. Runtime proof 2 — HTTP build info và flags

Với Agent đang lắng nghe `127.0.0.1:9095` trong ví dụ lab:

```bash
# Build info: phiên bản đang chạy, khác với binary trên shell host nếu image khác.
curl -sS http://127.0.0.1:9095/api/v1/status/buildinfo

# Flags mà Prometheus process đã được cấu hình sử dụng.
curl -sS http://127.0.0.1:9095/api/v1/status/flags
```

Build info có những trường thường gặp `version`, `revision`, `branch`, `buildDate`, `goVersion`. Cấu trúc cụ thể có thể thay đổi, nhưng mục tiêu là **xác định đúng binary đang lắng nghe**.

Ví dụ response `flags` **minh họa rút gọn** cho Agent 3.x:

```json
{
  "status": "success",
  "data": {
    "agent": "true",
    "config.file": "/etc/prometheus/agent.yml",
    "storage.agent.path": "/var/lib/prometheus-agent",
    "web.listen-address": "127.0.0.1:9095"
  }
}
```

`/api/v1/status/flags` có các giá trị được trả dưới dạng **string** trong bản API được tài liệu hóa, không phải nhất thiết boolean JSON. Nếu một build không trả trường `agent` hoặc có format khác, đừng đoán từ absence; dùng bước runtime proof tiếp theo và log/process command.

### 13.1. Vì sao `--version` trên laptop chưa đủ?

```text
Laptop host: prometheus --version → 3.x
Container: image pinned v2.55 → binary 2.x
YAML Helm: args --agent
Kết quả: container có thể CrashLoop do unknown flag.
```

**Luôn lấy version từ binary bên trong image/Pod** hoặc `/api/v1/status/buildinfo` khi process đang chạy. Không trộn thông tin từ môi trường khác.

### 13.2. Kiểm tra loaded config khác kiểm tra mode

```bash
curl -sS http://127.0.0.1:9095/api/v1/status/config
```

Endpoint giúp xác định `scrape_configs` và `remote_write` **đã được nạp**; tuy nhiên nội dung có thể chứa endpoint names/secret references và không phải chứng cứ Agent mode độc lập. Bảo vệ API status bằng network policies/auth phù hợp. **Không công khai các dữ liệu config lên logs.**

## 14. Runtime proof 3 — `/api/v1/features` ở Prometheus 3.8+

Các bản Prometheus **3.8 trở lên** có HTTP API `GET /api/v1/features` liệt kê enabled/disabled features, gồm mode khi được triển khai theo schema hiện hành.

```bash
curl -sS http://127.0.0.1:9095/api/v1/features
```

Mô hình phần dữ liệu:

```json
{
  "status": "success",
  "data": {
    "prometheus": {
      "agent_mode": true
    }
  }
}
```

Khi thấy `data.prometheus.agent_mode == true` trên **endpoint của process đang kiểm tra**, đây là tín hiệu runtime trực tiếp rằng Agent mode được bật. Với Server mode trong ví dụ API, thuộc tính này có thể là `false` hoặc có thể bị lược theo quy tắc “false may be omitted”.

**Không áp endpoint này cho mọi Prometheus 2.x và 3.0–3.7.** Nếu bản cũ trả 404, điều đó chứng minh endpoint chưa được hỗ trợ, **không chứng minh đang ở Server mode**. Với các bản ấy, dùng `status/flags`, command line, logs và behavior.

### 14.1. Phân loại đúng response

| Kết quả gọi `/api/v1/features` | Diễn giải |
|---|---|
| HTTP 200, `data.prometheus.agent_mode=true` | Agent mode đang được bật (theo contract bản hỗ trợ) |
| HTTP 200, `agent_mode=false` | Không bật Agent mode |
| HTTP 200, không có `agent_mode` | Có thể là false/omitted hoặc schema khác; đối chiếu version |
| HTTP 404 ở bản cũ | Endpoint không được hỗ trợ, **không suy mode** |
| HTTP 401/403 | Lỗi xác thực/proxy, **không suy mode** |
| Connection refused/timeout | Địa chỉ/container/port sai hoặc process down; **không suy mode** |

**Một health checker đúng không được trả “Server mode” chỉ vì không gọi được feature endpoint**. Mode chưa xác minh phải được biểu diễn là **UNKNOWN** cho đến khi có bằng chứng.

## 15. Runtime proof 4 — hành vi query/rules và Agent UI

Một Agent đúng chế độ **không hỗ trợ local PromQL querying, alerting rules và recording rules**, dù vẫn có web/status/targets APIs. Điều này có thể được dùng làm **kiểm tra hỗ trợ**, nhưng không phải tiêu chí duy nhất vì proxy có thể chặn query endpoints ngay cả trên Server.

### 15.1. Truy vấn để thử phân biệt

```bash
curl -i -sS --get 'http://127.0.0.1:9095/api/v1/query' \
  --data-urlencode 'query=up'
```

Với **Server mode**, endpoint local query thường chạy và trả `status="success"` nếu query hợp lệ và service sẵn sàng. Với **Agent mode**, query không được cung cấp; response cụ thể (HTTP status/body) **phụ thuộc version/route handling**, nên không hardcode “Agent luôn 404” hoặc “Agent luôn 422”.

### 15.2. Agent UI và targets

Truy cập web UI của Agent ở cổng đã cấu hình. Các trang targets/service discovery/status vẫn hữu ích để xác minh scrape configuration, nhưng **không có bộ query console như Server**. Không kết luận một UI có chữ “Prometheus” là Server mode.

### 15.3. Tại sao “query local thất bại” chưa chứng minh Agent?

Lỗi query có thể do:

- Server mode có proxy chặn `/api/v1/query`.
- Server mode vừa restart và chưa Ready.
- Cấu hình `--web.route-prefix`/reverse proxy sai.
- HTTP auth không có quyền truy vấn.
- Biểu thức sai cú pháp hoặc quá tốn samples.
- Kết nối tới **sai port hoặc sai Pod**.

Vì vậy **runtime proof ưu tiên** là `--version`/flags/logs + `/api/v1/features` (nếu có). Hành vi query bị tắt chỉ là **dấu hiệu bổ trợ**.

## 16. `/-/healthy` và `/-/ready` không phải xác minh mode hay pipeline

```bash
curl -i http://127.0.0.1:9095/-/healthy
curl -i http://127.0.0.1:9095/-/ready
```

Ý nghĩa tổng quát:

- `/-/healthy`: tiến trình HTTP service đang khỏe theo điều kiện endpoint.
- `/-/ready`: tiến trình được xem là đã sẵn sàng để phục vụ những HTTP endpoints tương ứng.
- Cả hai **không chứng minh receiver đang nhận remote write**, không kiểm tra từng target exporter và không thể thay `data.prometheus.agent_mode`.

Một Agent có thể vẫn Ready dù:

- Endpoint remote_write bị DNS lỗi.
- Token hết hạn, receiver trả HTTP 401/403.
- Receiver trả HTTP 429 và queue backlog tăng.
- WAL gần hết khả năng giữ samples vì outage kéo dài.
- `write_relabel_configs` lọc hết dữ liệu cần gửi.

**Production readiness/liveness và data-pipeline SLO là hai lớp giám sát riêng**. Nếu đặt liveness probe khởi động lại Agent chỉ vì receiver bị mất mạng, bạn có thể tăng churn/replay cost mà không sửa được remote backend.

## 17. Runtime proof 5 — Agent thật sự scrape và remote write

Ngay cả sau khi xác nhận `agent_mode=true`, cần kiểm tra **đường dữ liệu**. Agent có thể chạy đúng mode nhưng không gửi được một sample nào do cấu hình/receiver.

```mermaid
flowchart TD
    A["Process Agent đúng mode?"] --> B{"Targets tồn tại và scrape?"}
    B -->|"Không"| C["Xem discovery, relabel, auth exporter"]
    B -->|"Có"| D{"Remote_write được cấu hình?"}
    D -->|"Không"| E["Chưa có đích gửi, cần sửa config"]
    D -->|"Có"| F{"Queue gửi batch thành công?"}
    F -->|"Không"| G["WAL/queue/retry/auth/TLS/receiver"]
    F -->|"Có"| H{"Remote backend query thấy sample?"}
    H -->|"Không"| I["Tenant, labels, ingestion delay, filtering"]
    H -->|"Có"| J["Agent mode + pipeline verified"]
```

### 17.1. Kiểm tra targets đang được scrape

```bash
curl -sS http://127.0.0.1:9095/api/v1/targets
```

Đọc các thông tin về target health, labels sau relabeling, last scrape và lỗi scrape nếu có. **Một target healthy không đồng nghĩa mọi metric của nó còn được gửi remote**: `metric_relabel_configs` và `write_relabel_configs` có thể loại những series cụ thể.

Các phiên bản/route API có thể có các khác biệt trong Agent; dùng cả trang Targets UI và log scrape khi cần, không chỉ hardcode một trường JSON.

### 17.2. Kiểm tra metrics của chính Agent

```bash
curl -sS http://127.0.0.1:9095/metrics
```

Tìm trên **process thực** những metrics remote write thường gặp:

| Metric (tùy phiên bản) | Cần đọc |
|---|---|
| `prometheus_remote_storage_samples_pending` | Có backlog samples trong shard queues? |
| `prometheus_remote_storage_samples_total` | Sender đã báo gửi thành công samples nào? |
| `prometheus_remote_storage_samples_retried_total` | Có temporary errors và retries không? |
| `prometheus_remote_storage_samples_failed_total` | Có permanent failures không? |
| `prometheus_remote_storage_samples_dropped_total` | Có samples bị lọc/drop theo lý do nào? |
| `prometheus_remote_storage_shards` | Số shard đang dùng? |
| `prometheus_remote_storage_shards_desired` | Sender muốn tăng shard nhưng bị giới hạn? |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Tiến độ timestamp đã gửi tới đích? |

**Các tên/labels có thể đổi qua versions**, vì metrics từ `/metrics` của Prometheus không được cam kết ổn định như HTTP API. Dùng tên thật đã thấy ở Agent; tránh copy dashboard cũ rồi suy không có remote write vì metric bị đổi tên.

### 17.3. Xem per-destination metrics

Nếu có nhiều `remote_write` URLs, xem labels `remote_name`/`url` tương ứng:

```promql
# Query này chạy ở hệ giám sát đã thu nhận Agent self-metrics,
# KHÔNG chạy trên Agent local (Agent không có PromQL engine).
prometheus_remote_storage_samples_pending{remote_name="central"}
```

```promql
rate(
  prometheus_remote_storage_samples_total{
    remote_name="central"
  }[5m]
)
```

**Bẫy:** ghi một PromQL query vào tài liệu Agent rồi người học thử `/api/v1/query` ngay trên Agent; đó là **đường sai**. Cần query từ remote backend nhận dữ liệu self-scrape hoặc từ một Prometheus Server giám sát độc lập.

### 17.4. Xác minh thật ở receiver

Với config mẫu:

```yaml
global:
  external_labels:
    cluster: agent-lab
    replica: agent-a
```

Trên **backend trung tâm**, query:

```promql
up{job="self",cluster="agent-lab",replica="agent-a"}
```

Mẫu phải có đúng labels/timestamps và freshness hợp lý. **Query ở remote backend**, không ở `http://agent:9095/api/v1/query`. Nếu backend dùng tenant isolation, phải query **đúng tenant**. HTTP 2xx ở sender là bằng chứng có gửi thành công, nhưng không thay thế bài test data visibility ở query path của backend.

### 17.5. Receiver lỗi thì Agent vẫn là Agent

Một Agent đúng mode có thể giữ backlog trong WAL khi remote write thất bại. Đừng đánh giá mode bằng `samples_total > 0` **một cách duy nhất**: nếu vừa khởi động, chưa scrape gì hoặc receiver tạm unavailable thì metric gửi có thể bằng 0. Mode proof và pipeline proof là **hai phép kiểm tra khác nhau**.

## 18. Một phương pháp nghiệm thu theo ba tầng

| Tầng | Câu hỏi | Bằng chứng |
|---|---|---|
| **Binary/version** | Image/bin thực hỗ trợ flag nào? | `--version`, `--help`, build info |
| **Runtime/mode** | Process hiện tại có thực sự là Agent? | argv/logs, `status/flags`, `features.agent_mode` nếu hỗ trợ |
| **Pipeline/data** | Scrape và remote write thật sự chạy? | targets, sender metrics, remote backend query |

**Chỉ được ghi “Agent đã nghiệm thu” khi đủ cả ba tầng.** Pod Running/Ready là điều kiện hữu ích nhưng chưa đủ.

### 18.1. Thứ tự kiểm tra ngắn dưới 5 bước

1. `prometheus --version` từ **đúng binary/image chạy thật**.
2. `--help` xác nhận flag cho version, `argv` thực có flag ấy.
3. Startup log và `status/flags` có bằng chứng Agent.
4. `/api/v1/features` đối với 3.8+, xác nhận `data.prometheus.agent_mode=true`.
5. Targets/remote write sender/receiver thực đều có bằng chứng.

### 18.2. Mẫu lệnh đọc trạng thái qua curl + jq

```bash
# Chỉ áp dụng với Prometheus >= 3.8 có /api/v1/features.
# jq cần được cài sẵn trong môi trường shell.
curl --fail-with-body --silent --show-error \
  http://127.0.0.1:9095/api/v1/features \
  | jq -e '.status == "success" and .data.prometheus.agent_mode == true'
```

Exit code 0 của `jq -e` trong ví dụ cho biết trường đó đúng `true`. Nếu command thất bại, **phân loại**: endpoint không tồn tại do version, HTTP auth/connection error, invalid JSON, hoặc agent_mode không true. Không tuyên bố “Server mode” khi thiếu dữ kiện.

### 18.3. Với bản 3.0–3.7 hoặc 2.x

```bash
# Không dựa vào /api/v1/features ở bản chưa hỗ trợ.
curl -sS http://127.0.0.1:9095/api/v1/status/buildinfo
curl -sS http://127.0.0.1:9095/api/v1/status/flags
curl -sS http://127.0.0.1:9095/api/v1/status/config
```

Sau đó xem **startup logs**, `argv` và behavior query disabled. Nếu dữ liệu chưa đủ, trả trạng thái **UNVERIFIED** và điều tra tiếp; không tự điền PASS.

## 19. Tại sao không nên dùng duy nhất `prometheus_build_info`?

`prometheus_build_info` (khi được xuất) thể hiện version/build của process. Nó **không phải một metric “agent_mode=1” được bảo đảm**. Cùng binary Prometheus 3.x có thể chạy Server hoặc Agent tùy startup flag; build version giống nhau không chứng minh mode.

Tương tự:

- `process_start_time_seconds` cho biết process restart gần đây, không biết mode.
- `up{job="prometheus"}` chỉ biết việc **scrape chính exporter self-metrics** thành công.
- `prometheus_tsdb_head_series` nếu xuất hiện là dấu hiệu về TSDB Server, nhưng absence có thể do metric đổi tên/filter.
- `prometheus_remote_storage_samples_total` có thể xuất hiện ở **Server mode** cũng có remote write, nên presence không chứng minh Agent.

**Bằng chứng mạnh nhất trong 3.8+** là runtime feature `agent_mode`, kết hợp version/process args.

## 20. Kiểm tra Agent WAL path và quyền ghi

Agent mode dùng đường dẫn được chọn bằng:

```text
--storage.agent.path=/var/lib/prometheus-agent
```

Khi khởi động:

1. Thư mục phải được tạo/mount phù hợp.
2. UID/GID process cần quyền đọc/ghi và lock.
3. Đĩa cần còn không gian cho backlog khi remote-write receiver gián đoạn.
4. Không dùng cùng đường dẫn với Server TSDB hoặc một Agent khác cùng lúc.
5. Sau restart, kiểm tra WAL replay/recovery logs và sender progress.

### 20.1. Lỗi quyền ghi

Ví dụ:

```text
Agent binary có --agent.
Config YAML hợp lệ.
Agent WAL path /var/lib/prometheus-agent không ghi được.
Kết quả: startup có thể fail dù mode flag đúng.
```

Hướng xử lý là **sửa quyền/mount path đúng với account runtime**, không xóa `--agent` để “khởi động lên được”. Trên Kubernetes, cần xem `securityContext.fsGroup`/`runAsUser`/storage class, không dùng `chmod -R 777` cho volume chứa telemetry.

### 20.2. Mặc định storage path không nên để tương đối trong production

`--storage.agent.path=data-agent/` là một ví dụ path tương đối. Với systemd/container, working directory có thể khác nhau. Trên production **chỉ định đường dẫn tuyệt đối** và mount/backup policy rõ ràng để tránh WAL nằm ở một filesystem không mong đợi.

### 20.3. Không tắt lockfile bừa bãi

`--storage.agent.no-lockfile` (nếu được hỗ trợ) thay đổi hành vi file lock. Không bật nó để “chữa” lỗi khóa khi có hai tiến trình đang dùng chung volume. Trước tiên xác định process, volume mount và lock owner; chỉ thực hiện thay đổi lock policy trong trường hợp có thiết kế phù hợp và tài liệu version xác nhận.

## 21. Agent WAL retention theo phiên bản và độ tin cậy remote write

Agent WAL giữ dữ liệu tạm khi receiver unavailable, nhưng **không phải bộ lưu lịch sử để truy vấn**. Tài liệu Agent đời đầu mô tả thời gian đệm ngắn, trong khi bản CLI 3.x hiện hành có:

```text
--storage.agent.retention.min-time=5m
--storage.agent.retention.max-time=4h
```

Đây là hai tham số **tại thời điểm WAL truncation**; giá trị có thể khác qua versions. **Không biến `max-time=4h` thành “SLA an toàn chính xác 4 giờ cho mọi sample”.** Những tình huống có nguy cơ mất dữ liệu vẫn gồm:

- Receiver unavailable lâu hơn khả năng WAL lưu.
- Disk full/volume bị xóa hoặc Pod `emptyDir` bị recreate.
- Queue backlog tăng do receiver capacity thấp hơn incoming sample rate.
- Labels/samples bị `write_relabel_configs` drop theo chính sách.
- Receiver từ chối 4xx vì auth, timestamps, schema hoặc quota.
- Phần mẫu cũ bị truncate khỏi WAL trước khi kịp remote write.

### 21.1. Cấu hình retention có điều kiện

```bash
# CHỈ nếu binary/version hỗ trợ các flags Agent retention tương ứng.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --storage.agent.retention.min-time=5m \
  --storage.agent.retention.max-time=4h \
  --web.listen-address=127.0.0.1:9095
```

**Không khuyến cáo tăng max-time thành 30 ngày để thay thế backend**, vì WAL dung lượng, CPU/replay, throughput catch-up và disk phải được dự toán. Quan trọng hơn, phiên bản có thể áp dụng giới hạn/truncation khác, nên kiểm chứng bằng tài liệu/metrics thực.

### 21.2. Sizing đơn giản cho thời gian outage

Giả sử Agent thu 20.000 samples/giây, receiver mất kết nối 15 phút:

```text
Samples mới trong outage:
20.000 × (15 × 60) = 18.000.000 samples.
```

Mười tám triệu samples là lượng **phải buffer/replay theo nghĩa logic**, không phải 18 MB hay 18 triệu bytes disk; WAL encoding, labels/series records, histograms, compression và overhead khiến số bytes rất khác.

Nếu receiver sau hồi phục xử lý 30.000 samples/s trong khi scrape vẫn sinh 20.000/s:

```text
Throughput xả backlog ròng = 30.000 - 20.000 = 10.000 samples/s.
Thời gian xả lý tưởng = 18.000.000 / 10.000 = 1.800s = 30 phút.
```

Phép tính giả định không mất WAL, receiver nhận tất cả requests, không có retry/throttling và đủ RAM/disk. Nếu receiver chỉ xử lý 15.000/s trong lúc incoming 20.000/s, backlog **tiếp tục tăng** dù network đã phục hồi.

## 22. Agent mode không phải tự động thay thế một hệ giám sát hoàn chỉnh

Trong Server mode, bạn có thể dùng:

```yaml
rule_files:
  - /etc/prometheus/rules.yml
```

Agent mode **không đánh giá recording/alerting rules** này. Khi chuyển Server→Agent, cần:

1. Inventory các recording rules, alerting rules hiện dùng.
2. Chuyển rule evaluation tới một backend có PromQL/rule engine, hoặc Prometheus Server trung tâm phù hợp.
3. Xác nhận metrics remote có **đủ labels và series** mà rules cần.
4. Kiểm tra `for`/`keep_firing_for`, delays, evaluation intervals và quy trình routing tới Alertmanager.
5. Đổi Grafana datasource sang query backend trung tâm.
6. Duy trì một nguồn giám sát **Agent process/remote-write pipeline** ngay cả khi receiver trục trặc.

**Nếu không thực hiện các bước này, Agent vẫn có thể Ready nhưng tổ chức mất khả năng cảnh báo.**

### 22.1. Không nhầm “Agent đang scrape” với “Alerting đã chuyển”

Agent vẫn tạo metrics scrape (như `up`) và gửi đi remote theo cấu hình. Nhưng biểu thức `up == 0` **chỉ trở thành alert** nếu có rule engine ở nơi khác đánh giá. Việc tự scrape Agent không tương đương có một alert manager chạy.

## 23. Các kịch bản lỗi cờ khởi động qua versions

| Triệu chứng | Khả năng nguyên nhân | Bước kiểm tra đầu tiên |
|---|---|---|
| 2.x báo `unknown flag: --agent` | Binary chưa hỗ trợ cờ độc lập | `--version`/`--help`; dùng `--enable-feature=agent` theo đúng 2.x |
| 3.x chạy Server dù YAML tên agent | Thiếu `--agent` hoặc cờ 2.x cũ đã bị bỏ | `status/flags`, logs, `features.agent_mode` nếu có |
| 3.x log warning về `agent` feature | `--enable-feature=agent` không còn phù hợp | Chuyển sang `--agent` trong startup args |
| Config bị từ chối trong Agent | Có `rule_files`, `alerting` hoặc `remote_read` | `promtool check config --agent` và startup error |
| Agent process CrashLoop khi start | Cờ sai, quyền WAL, thiếu mount, config invalid | `kubectl logs --previous`/systemd journal |
| Agent chạy mà remote không có dữ liệu | Không có `remote_write`, filter, TLS/auth, backend lỗi | `status/config`, sender metrics, receiver query |
| Agent chạy UI ở 9090 thay 9095 | Port được đặt/mặc định khác | `--web.listen-address` từ process/flags |
| `/-/ready` 200 nhưng query local thất bại | **Có thể là Agent đúng** | Xác minh mode bằng feature/flags/logs, không coi query là readiness |
| `/api/v1/features` trả 404 | Version trước 3.8/route khác | `status/buildinfo`, `status/flags`, process logs |
| Agent log có 3.x nhưng PodSpec là 2.x | Log/POD/container cũ, rollout chưa hết | Kiểm tra imageID, PID, revision, deployment selector |
| Agent WAL đặt vào Server data path | Dùng nhầm `--storage.tsdb.path`/volume | Kiểm tra flags, mounts, tránh ghi chồng |
| Remote write backlog lớn sau restart | Receiver chậm, WAL replay, shard tuning | Sender/receiver metrics và WAL progress |
| `promtool check config` PASS nhưng startup failed | Binary mismatch hoặc runtime permission | So versions, WAL path, remote TLS/config |
| `remote_write` được nạp nhưng 0 samples | Targets chưa scrape, relabel drop, receiver lỗi | Targets + pending/failed/dropped/sent |
| Một vài Pod Agent đúng mode, vài Pod sai | Rolling update/hai ReplicaSets tồn tại | Liệt kê **từng Pod** và version/mode runtime |

### 23.1. Cách xử lý `unknown flag`

**Không xóa cờ rồi restart vô điều kiện.** Nếu xóa `--agent` khỏi 2.x để process lên Server mode, bạn đã thay ý nghĩa vận hành. Cách đúng là dùng cờ hợp lệ với binary được yêu cầu **hoặc nâng binary**, sau đó xác minh mode.

### 23.2. Cách xử lý config được chấp nhận nhưng mode sai

**Không chỉ đổi tên file `prometheus.yml` thành `agent.yml`.** Hãy sửa command line thực, khởi động lại trong change window, xác minh process args, status flags và backend sample. Nên có automated test phát hiện chính trường hợp “ready nhưng `agent_mode=false`”.

## 24. Runbook nâng cấp Agent Prometheus 2.x → 3.x

Đây là quy trình tổng quát cho workload **đã chạy Agent mode trên 2.x**, không phải quy trình biến một Server đầy đủ thành Agent mà bỏ qua rules/query.

### Giai đoạn A — inventory trước thay đổi

1. Xác định binary/image tag và `prometheus --version` của mọi replicas đang chạy.
2. Lưu `argv` thực, `/api/v1/status/flags`, cấu hình scrape và `remote_write` đã nạp.
3. Kiểm tra feature flag `--enable-feature=agent` hiện đang được dùng.
4. Lưu baseline queue pending, samples sent/retried/failed, WAL lag, scrape targets, RAM, disk và receiver freshness.
5. Kiểm tra receiver protocol và auth/TLS; v3 có thể kèm những thay đổi mặc định **không trực tiếp liên quan Agent** (ví dụ scrape protocol, validation), cần đánh giá theo migration guide.
6. Pin image digest, kiểm tra release notes của phiên bản đích và khả năng rollback.

### Giai đoạn B — thay cờ và cấu hình

Đổi:

```text
Prometheus 2.x:
  --enable-feature=agent
```

thành:

```text
Prometheus 3.x:
  --agent
```

**Không giữ cả hai để “chắc ăn”.** Bỏ flag Agent cũ sau khi chuyển, đảm bảo các feature flags khác còn hợp lệ với 3.x. Giữ `--storage.agent.path` trỏ đúng Agent WAL path **đã được thiết kế tương thích**; không đổi chung với `--storage.tsdb.path`.

Chạy trước:

```bash
prometheus --version
prometheus --help
promtool --version
promtool check config --agent /etc/prometheus/agent.yml
```

### Giai đoạn C — canary / rolling update

1. Triển khai một instance Agent 3.x có **scrape scope không trùng không kiểm soát** hoặc có replica labels bảo đảm dedup downstream.
2. Xác nhận startup log nhận diện Agent, `argv` chứa `--agent`.
3. Với 3.8+, xác minh `/api/v1/features` trả `data.prometheus.agent_mode=true`.
4. Kiểm tra danh sách targets, scrape success và relabeling.
5. Quan sát sender metrics trong vài chu kỳ scrape/batch, không chỉ ở lúc container Ready.
6. Query receiver ở đúng tenant để kiểm tra series/timestamps và external labels.
7. Chỉ tăng rollout khi freshness, error rates và data coverage đạt baseline được chấp thuận.

### Giai đoạn D — nghiệm thu và rollback

| Điều kiện nghiệm thu | Cần có |
|---|---|
| Bản binary đúng | `buildinfo.version` khớp planned version |
| Cờ thực đúng | `--agent` trên 3.x argv |
| Mode đúng | Feature Agent mode hoặc tổ hợp flags+logs+behavior |
| WAL path đúng | Mỗi Agent ghi vào path riêng có quyền và persistence |
| Scrapes đúng | Targets healthy/labels đúng scope |
| Queue khỏe | Backlog, retries/failures trong giới hạn |
| Dữ liệu nhận đúng | Metric canary nhìn được từ receiver |
| Alerting vẫn tồn tại | Rules có người chịu trách nhiệm đánh giá ở trung tâm |
| Rollback | Image/flags/config cũ được lưu và kiểm tra tương thích WAL |

**Rollback cần xem data format.** Không giả định phiên bản cũ có thể đọc toàn bộ WAL mà phiên bản mới đã ghi, nhất là nếu bật các experimental feature flags thay đổi encoding. Trên các nhánh/feature phức tạp, cần snapshot/backup và kế hoạch tạo WAL path mới, chấp nhận trade-off mất backlog nếu buộc chuyển.

## 25. Runbook chuyển Prometheus Server → Agent

Đây là thay đổi có tác động **kiến trúc**, vì Server TSDB và Agent WAL khác nhau. Một kế hoạch đúng phải liệt kê:

### 25.1. Những gì mất khỏi local

- Query PromQL local qua `/api/v1/query`/`query_range`.
- Local rule evaluation, recording và alerting.
- Local TSDB blocks/retention để đọc dữ liệu lịch sử.
- Một số API/metrics gắn với Server TSDB/query engine không còn có cùng ý nghĩa.

### 25.2. Những gì phải thay thế

- Backend metrics trung tâm hỗ trợ **Remote-Write ingestion** và query interface.
- Recording/alerting rule evaluation nơi khác và Alertmanager routing nếu sử dụng.
- Grafana datasource của dashboards đang trỏ tới Server cục bộ.
- Observability của chính Agent, remote-write backlog và receiver.
- Persistence/retention policy cho Agent WAL, volume sizing và outage recovery.
- Quy trình backup/retire TSDB Server cũ theo retention và compliance.

### 25.3. Không chuyển trực tiếp cùng data directory

```text
Server đang chạy:
  --storage.tsdb.path=/var/lib/prometheus
  có block history, Head/WAL, index, rules/query

Agent mới:
  --agent
  --storage.agent.path=/var/lib/prometheus-agent
  remote_write → backend trung tâm
```

**Không có bước “đổi flag rồi khởi chạy Agent trên thư mục Server cũ” được xem là migration an toàn chung.** Chuẩn bị volume riêng, chuyển những chức năng bị bỏ, và chỉ đóng Server sau khi backend query đầy đủ những metric quan trọng.

### 25.4. Cẩn thận trùng dữ liệu khi chạy song song

Nếu Server cũ và Agent mới cùng scrape một exporter rồi cùng remote_write vào một receiver **với cùng labelset**, backend có thể gặp duplicate/out-of-order hoặc cần deduplication. Dùng external labels có danh tính replica riêng, thiết kế HA dedup đúng sản phẩm và định nghĩa rõ giai đoạn cutover. Không tự gắn `replica` mà không hiểu group-by của downstream SLO rules.

## 26. Mẫu kiểm tra tự động mode với hai nhánh phiên bản

Một automated preflight trong CI/CD nên tách **khả năng của binary** khỏi **runtime của deployment**.

### 26.1. Kiểm tra help text trước deploy

```bash
# 3.x: tìm cờ độc lập --agent trong help.
prometheus --help | grep -- '--agent'

# 2.x: kiểm tra danh sách feature flags có agent.
prometheus --help | grep -- 'enable-feature'
```

**`grep` phù hợp môi trường Linux**, không portable sang mọi shell. Chỉ tìm chuỗi `enable-feature` chưa đủ chứng minh một binary 2.x hỗ trợ `agent`; cần xem cả danh sách flags và phiên bản.

### 26.2. Kiểm tra runtime 3.8+ với curl/jq

```bash
#!/usr/bin/env bash
# Ví dụ read-only health assertion cho Agent 3.8+.
# Yêu cầu curl và jq cài sẵn; giả định local HTTP access đã được cấp.
set -euo pipefail

base="http://127.0.0.1:9095"

curl -fsS "$base/-/ready" > /dev/null

features=$(curl -fsS "$base/api/v1/features")
echo "$features" | jq -e \
  '.status == "success" and .data.prometheus.agent_mode == true' \
  > /dev/null

version=$(curl -fsS "$base/api/v1/status/buildinfo" \
  | jq -r '.data.version // "UNKNOWN"')

echo "Agent mode verified on runtime version: $version"
```

Lệnh chỉ chứng minh **mode** và HTTP readiness, **chưa** kiểm tra sender/receiver. Trong một pipeline production, cần thêm smoke test remote-write sample trên backend và rollback logic.

### 26.3. Xử lý bản 3.0–3.7 và 2.x

Thay vì ép gọi feature endpoint không tồn tại:

1. Kiểm tra `version`.
2. Đọc `argv` process (Agent 2.x có feature flag, Agent 3.x có `--agent`).
3. Đối chiếu `status/flags` với lệnh process thực.
4. Xem log startup mới nhất và mode UI/query disabled.
5. Query mẫu ở remote backend.

Nếu vẫn không chắc, đánh dấu “**MODE_UNVERIFIED**” và dừng rollout. Không lặng lẽ cho PASS chỉ vì không tìm thấy lỗi.

## 27. Bài thực hành A — chọn cờ từ version

Cho các tình huống:

| Trường hợp | Version báo trong `--version` | Đề nghị startup flag |
|---|---|---|
| A | `2.31.1` | Không có Agent mode chính thức; cần nâng version |
| B | `2.32.0` | `--enable-feature=agent` |
| C | `2.55.0` | `--enable-feature=agent` |
| D | `3.0.0` | `--agent` |
| E | `3.8.0` | `--agent`; có thể kiểm tra `/api/v1/features` |
| F | `3.16.0` | `--agent`; kiểm tra help vì flags phụ có thể đổi |

**Bài tập:**

1. Viết lệnh khởi động mỗi trường hợp với `--config.file`, `--storage.agent.path` và `--web.listen-address`.
2. Giải thích tại sao trường hợp A không thể giải bằng việc viết thêm YAML `agent: true`.
3. Giải thích vì sao trường hợp D không nên giữ `--enable-feature=agent`.
4. Nêu ít nhất ba bằng chứng runtime mode cho D, E, F.
5. Lập kế hoạch nâng B→E mà không dùng dữ liệu Server TSDB cũ làm Agent WAL.

**Đáp án trọng tâm:** B/C dùng feature flag; D/E/F dùng cờ độc lập; mọi tình huống phải kiểm tra binary thực. E/F có feature endpoint; D cần flags/logs/behavior.

## 28. Bài thực hành B — phân biệt Server ready với Agent ready

### Dữ liệu giả định

Hai service đều có HTTP `/-/ready=200`:

```text
Service 1:
  buildinfo.version="3.16.0"
  status.flags.agent="true"
  /api/v1/features -> data.prometheus.agent_mode=true
  query API local disabled

Service 2:
  buildinfo.version="3.16.0"
  status.flags.agent="false"
  /api/v1/features -> data.prometheus.agent_mode=false
  query API local available
```

**Câu hỏi:**

1. Service nào chắc chắn là Agent theo runtime feature? **Service 1**.
2. Service nào là Server theo dữ liệu mẫu? **Service 2**.
3. Vì sao cả hai đều Ready? Vì readiness không có nghĩa mode cụ thể.
4. Service 1 có thể chưa gửi được remote_write không? **Có**: receiver có thể 401/429/503.
5. Nếu Service 1 không có `/api/v1/features` do version cũ, có được gán Server? **Không**; cần bằng chứng khác.

### Kết luận

**Ready ≠ Agent verified ≠ Remote write verified.** Đây là ba trạng thái khác nhau trong runbook.

## 29. Bài thực hành C — phát hiện lỗi Helm values

Giả sử một Helm chart có template:

```yaml
# Mẫu template giả định (không phải chart cụ thể)
args:
  - --config.file=/etc/prometheus/agent.yml
  - {{ .Values.agent.extraFlag | printf "--%s" }}
```

Người dùng điền:

```yaml
agent:
  extraFlag: --agent
```

**Câu hỏi:** biểu thức template đang thêm tiền tố `--`. Output có thể thành `----agent`, khiến binary từ chối. Cách khắc phục là điền `agent` **cho đúng chart này**; với chart khác, phải đọc template/schema.

**Thực hành an toàn:**

1. Xác định chart version và image tag.
2. Render manifest bằng `helm template` trên môi trường staging.
3. Đọc `containers[].args` đã render.
4. Kiểm tra `--version`/`--help` của image.
5. So PodSpec sau khi apply với bản render, phát hiện mutating webhook/override nếu có.
6. Xác minh runtime mode và samples ở remote backend.

**Không khẳng định mọi chart cần `extraFlag: agent`**. Chỉ đúng với template có thao tác thêm dấu gạch như đề bài.

## 30. Bài thực hành D — kiểm tra mode và pipeline bằng HTTP

### Chuẩn bị

Có một Agent 3.8+ đang chạy trong **lab**, một receiver tương thích Remote-Write và quyền đọc trạng thái từ đúng port. Đường dẫn và credentials phải thuộc môi trường cho phép.

### Phần A: mode proof

```bash
curl -sS http://127.0.0.1:9095/api/v1/status/buildinfo
curl -sS http://127.0.0.1:9095/api/v1/status/flags
curl -sS http://127.0.0.1:9095/api/v1/features
```

Ghi:

| Tín hiệu | Giá trị cần ghi |
|---|---|
| Version/runtime | *Theo buildinfo thực* |
| Mode flag | *Theo status/flags* |
| `agent_mode` | `true` / `false` / *not supported* |
| Agent port | *Theo process flags* |
| Agent WAL path | *Theo process flags* |

### Phần B: targets và remote

```bash
curl -sS http://127.0.0.1:9095/api/v1/targets
curl -sS http://127.0.0.1:9095/metrics
```

Tìm:

- Targets có scrape thành công không?
- Có remote-write metrics cho destination được đặt tên không?
- `samples_pending` tăng/giảm ra sao?
- `samples_failed_total`/`samples_retried_total` có tăng không?
- Có log HTTP 401/403/429/5xx tới receiver không?

### Phần C: receiver query

Trên **remote backend** query:

```promql
up{job="self",cluster="agent-lab"}
```

Nếu không có dữ liệu, kiểm tra namespace/tenant/external labels, `write_relabel_configs`, queue lag và API query của backend. Không sửa flag Agent khi mode đã được xác minh đúng nhưng pipeline lỗi.

**Tiêu chí đạt:** có bằng chứng **mode + target scrape + remote sample**. Ba loại bằng chứng phải gắn cùng instance/cùng khoảng thời gian.

## 31. Bài thực hành E — diễn tập lỗi do đổi cờ trên version

*Chỉ mô phỏng trên canary/staging. Không cố ý làm Prometheus production CrashLoop.*

### Kịch bản 1 — Binary 2.55 nhận `--agent`

Dự kiến startup có thể lỗi `unknown flag`. Kiểm tra `--help`; chuyển sang `--enable-feature=agent` cho chính nhánh này.

### Kịch bản 2 — Binary 3.x nhận `--enable-feature=agent`

Không dựa vào việc tiến trình có thể chạy. Kiểm tra `status/flags`, `agent_mode`, logs; nếu Agent chưa bật thì sửa startup thành `--agent` và restart canary.

### Kịch bản 3 — Agent config chứa `rule_files`

Chạy `promtool check config --agent` (nếu hỗ trợ) hoặc startup canary; xử lý bằng cách chuyển rules tới backend trung tâm, **không cố bật query engine trong Agent**.

### Kịch bản 4 — Port sai

Agent lắng nghe 9095 nhưng Kubernetes Service health-check 9090; probes thất bại dù binary đúng. Kiểm tra `--web.listen-address`, containerPort, Service targetPort và ingress rewrite.

### Kịch bản 5 — Mode đúng nhưng receiver mất mạng

`agent_mode=true`, targets vẫn khỏe, `samples_retried_total`/pending tăng, remote query trễ. Đây là **lỗi remote-write pipeline**, không phải lỗi Agent flag. Khôi phục network/receiver và theo dõi WAL retention.

## 32. Runbook một trang: Agent không đúng mode sau deploy

```text
Triệu chứng: Pod Ready nhưng không chắc Agent hay Server
  ↓
[1] Đọc đúng runtime version / image digest
  ↓
[2] So flags --agent hoặc --enable-feature=agent theo bảng version
  ↓
[3] Đọc argv của process thực / PodSpec / systemd ExecStart
  ↓
[4] Đọc logs startup mới nhất + status/flags
  ↓
[5] Nếu >=3.8: /api/v1/features agent_mode=true?
  ↓
       Có  → Agent verified, chuyển sang kiểm tra pipeline
       Không→ Sửa startup args và restart canary
       Lỗi  → Phân loại version/API/transport; chưa gán mode
  ↓
[6] Targets scrape → remote_write metrics → receiver query
  ↓
       Đủ cả 3 tầng → COMPLETED
       Thiếu        → BLOCKED/UNVERIFIED với bằng chứng cụ thể
```

**Không đi tắt:** tiến trình bắt đầu thành công không có nghĩa feature flag được áp dụng; queue gửi được samples không chứng minh mode vì Server cũng hỗ trợ remote_write; Agent UI không có query cũng chưa đủ vì reverse proxy có thể chặn query.

## 33. Bộ lỗi thường gặp và cách xử lý

| Phát hiện | Không nên làm | Việc cần làm |
|---|---|---|
| `--agent` unknown flag trên binary 2.x | Bỏ hết flags rồi để Server mode chạy | Kiểm tra binary và dùng feature flag Agent 2.x |
| 3.x log deprecation/removal của `agent` feature | Bỏ qua vì `/-/ready` thành công | Đổi thành `--agent`, xác nhận runtime |
| YAML tên `agent.yml` nhưng `agent_mode=false` | Nghĩ tên file quyết định mode | Kiểm tra startup args thực |
| Promtool mới PASS, Prometheus cũ không start | Kết luận binary hỏng | So hai phiên bản và flags |
| Agent reject `rule_files` | Tìm hack bật rule engine | Chuyển rules tới Server/backend trung tâm |
| `/api/v1/features` không tồn tại ở 3.7 | Kết luận không ở Agent | Dùng logs, flags, argv và behavior |
| Agent mode true nhưng `/-/ready` không OK | Đổi lại Server mode | Kiểm tra startup/data path/readiness/network |
| `/-/ready` OK nhưng remote query không có data | Kết luận mode sai | Xem targets, write relabeling, queue, receiver |
| WAL path không ghi được | `chmod -R 777` cho nhanh | Đúng UID/GID/PVC/storage policies |
| Agent và Server cùng mount một TSDB path | Cho hai processes cùng ghi để HA | Dùng tách data directories |
| Agent `emptyDir` bị Pod recreate mất WAL | Giảm retention để “sửa” | Đánh giá persistent volume và RPO |
| Remote write 401/403 | Tăng shards và retries | Kiểm tra secret/auth/tenant |
| Remote write 429 | Tăng `max_shards` ngay | Điều tra receiver quotas/capacity |
| Dữ liệu receiver xuất hiện nhưng labels sai | Tin lệnh đã gửi đủ | Kiểm tra `external_labels`/relabeling |
| Server→Agent làm alert im lặng | Bật `--agent` thêm một lần | Khôi phục rule evaluation ở trung tâm |
| Rollback về binary cũ không đọc Agent WAL mới | Xóa WAL không đánh giá | Xem format compatibility, backup và nguy cơ mất backlog |
| HTTP ports khác docs | Buộc mọi hệ dùng 9095 | Đọc `--web.listen-address` từ process |
| Hai Agent replica có cùng external labels | Bỏ qua duplicate/out-of-order | Thiết kế replica label + downstream dedup |
| Query từ Grafana trỏ Agent | Cố gọi `/api/v1/query` đến Agent | Chuyển datasource sang remote query backend |
| Container image tag là 3.x, logs lại 2.x | Tin tag trong manifest | Đọc imageID, process buildinfo, rollout status |

## 34. Câu hỏi tự kiểm tra

1. **Cờ bật Agent ở Prometheus 2.32 là gì?** `--enable-feature=agent`.
2. **Cờ Agent ở Prometheus 3.x là gì?** `--agent`.
3. **Có thể bật Agent mode chỉ bằng YAML `agent: true` không?** Không.
4. **`--enable-feature=agent` còn là cờ thích hợp cho Prometheus 3.x không?** Không; feature flag này đã bị loại khỏi cơ chế bật Agent.
5. **Binary trước 2.32 có Agent mode chính thức không?** Không.
6. **Tại sao cần `prometheus --help` của đúng image?** Vì flags/defaults thay theo phiên bản và distro.
7. **`promtool --version` có nên trùng nhánh với Prometheus runtime?** Nên tương ứng để giảm lỗi xác thực giả.
8. **`promtool check config --agent` có chứng minh process đang chạy Agent không?** Không; nó chỉ kiểm tra config.
9. **Agent có scrape exporters theo pull không?** Có.
10. **Agent có local PromQL query engine như Server không?** Không.
11. **Agent có đánh giá recording/alerting rules local không?** Không.
12. **`--storage.tsdb.path` có phải WAL path Agent không?** Không.
13. **Cờ data path Agent là gì?** `--storage.agent.path`.
14. **Agent có tự động cung cấp local TSDB block retention không?** Không; dùng WAL tối ưu remote write.
15. **`/-/ready=200` chứng minh Agent mode?** Không.
16. **Agent mode có thể Ready khi receiver down không?** Có.
17. **Endpoint trực tiếp nào từ 3.8+ giúp đọc `agent_mode`?** `GET /api/v1/features`.
18. **Nếu endpoint `/api/v1/features` trả 404 trên 3.5, kết luận gì?** API chưa hỗ trợ; cần kiểm tra flags/logs/argv.
19. **`/api/v1/status/flags` có thể dùng để làm gì?** Đối chiếu các giá trị flags process đã cấu hình.
20. **`/api/v1/status/buildinfo` dùng để làm gì?** Xác nhận binary/version/revision của process đang lắng nghe.
21. **Một process Server có `remote_write` và `samples_total` không?** Có; remote write không chứng minh Agent mode.
22. **`prometheus_build_info` chứng minh Agent không?** Không; một binary có thể chạy hai mode.
23. **Nếu Agent đúng mode nhưng không có data remote, xem gì?** Targets, config, WAL/queue sender metrics, receiver/tenant.
24. **Vì sao không lấy logs từ Pod cũ để nghiệm thu Pod mới?** Vì version/args/mode có thể khác sau rollout.
25. **Có thể reload YAML để chuyển Server→Agent không?** Không; cần thay startup args và restart.
26. **Chuyển Server→Agent nhưng giữ dashboard query local có hoạt động không?** Không; chuyển query datasource tới backend.
27. **Điều gì xảy ra nếu chưa chuyển alerting rules ra backend?** Local alerts không còn được đánh giá.
28. **Nếu `storage.agent.retention.max-time=4h` có chắc backlog được lưu đủ bốn giờ không?** Không; phải xét WAL lifecycle, disk, receiver và version.
29. **Bật Agent có thể làm container nhẹ hơn nhưng vẫn tăng RAM lúc label churn không?** Có.
30. **Dùng `emptyDir` cho Agent WAL có bảo toàn backlog khi Pod bị xóa không?** Không.
31. **Hai Agent cùng remote-write một labelset có thể gây gì?** Duplicate/ordering và cần chính sách HA dedup.
32. **Một chart extraFlags tự thêm `--` thì value `--agent` có thể gây gì?** Thành `----agent` và startup lỗi.
33. **Muốn xác minh port, xem đâu?** `--web.listen-address` trong argv/flags, PodSpec/Service và listener.
34. **Có nên dùng HTTP query error status làm detector Agent duy nhất?** Không; proxy/auth/server errors cũng gây query failure.
35. **Khi đã verified Agent mode, cần thêm bằng chứng gì để production PASS?** Scrape targets hoạt động và receiver query được samples đúng scope/timestamps.

## 35. Checklist trước khi chấp nhận một Agent deployment

| Hạng mục | Điều kiện đạt |
|---|---|
| Phạm vi module | Đã xác định workload chỉ cần scrape + forward, không phụ thuộc local query |
| Binary version | Version/revision của **process thực** được ghi nhận |
| Cờ theo version | 2.32–2.55 dùng `--enable-feature=agent`; 3.x dùng `--agent` |
| Help verification | `--help` của binary thực xác nhận flags |
| Startup command | systemd/PodSpec/container argv thực đúng, không dựa vào tên workload |
| Config syntax | `promtool check config --agent` khi version hỗ trợ |
| Unsupported sections | Không có `rule_files`/`alerting`/`remote_read` trong Agent config |
| WAL data path | `--storage.agent.path` tuyệt đối, mount có quyền ghi |
| TSDB separation | Agent/Server không dùng chung data path |
| Container persistence | Agent WAL volume phù hợp RPO/RTO, không vô tình dùng `emptyDir` production |
| Process logs | Startup mới nhất nói đúng mode, không có config/storage errors |
| Runtime flags | `/api/v1/status/flags` tương thích với command thực |
| Feature API | Với Prometheus ≥3.8, `agent_mode=true` |
| Version fallback | Bản cũ dùng argv/logs/behavior, không coi 404 features là Server |
| HTTP port | `--web.listen-address`, liveness/readiness và Service targetPort khớp |
| Targets | Service discovery, relabeling, scrape health được xác minh |
| External labels | `cluster`/`replica`/environment đủ phân biệt |
| Remote destination | URL/path, protocol, tenant và auth/TLS đúng |
| Write relabeling | Không vô tình drop metrics cần cho SLO/alerts |
| Remote-write sender | Pending, retry, failed/dropped và sent timestamps được quan sát |
| Receiver readback | Query được canary sample ở đúng backend/tenant |
| Alerting migration | Local recording/alerting đã chuyển tới hệ có rule evaluation |
| Grafana migration | Datasource truy vấn remote backend, không trỏ Agent |
| HA policy | Không có duplicate labelsets ngoài chiến lược dedup được hỗ trợ |
| Resource budget | WAL disk, CPU/RAM, network và outage headroom được dự toán |
| Security | Không để token trong command line/log, hạn chế status API access |
| Monitoring độc lập | Có monitor phát hiện Agent process/receiver down ngoài chính Agent |
| Rollout | Có canary, quan sát nhiều chu kỳ scrape/batch và rollback plan |
| Change record | Lưu version, flags, config hash, timestamp và bằng chứng end-to-end |

## 36. Tài liệu tham khảo chính thức

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): định nghĩa Agent, khác Server, chức năng bị vô hiệu và cờ `--agent` ở 3.x.
- [Prometheus — 3.0 migration guide](https://prometheus.io/docs/prometheus/latest/migration/): thay `--enable-feature=agent` bằng `--agent` khi chuyển từ 2.x lên 3.x.
- [Prometheus — CLI flags hiện hành](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--agent`, `--storage.agent.path`, retention/WAL Agent, phạm vi Agent only/Server only.
- [Prometheus — CLI flags bản 2.55](https://prometheus.io/docs/prometheus/2.55/command-line/prometheus/): tài liệu nhánh 2.x để đối chiếu khác biệt.
- [Prometheus — Feature flags bản 2.55](https://prometheus.io/docs/prometheus/2.55/feature_flags/): `--enable-feature=agent` khi Agent còn thử nghiệm.
- [Prometheus — Prometheus 2.32.0 release](https://github.com/prometheus/prometheus/releases/tag/v2.32.0): Agent mode bắt đầu được hỗ trợ bằng feature flag trên nhánh 2.x.
- [Prometheus — Prometheus 3.0 Beta announcement](https://prometheus.io/blog/2024/09/11/prometheus-3-beta/): Agent mode được ổn định hóa trong chuỗi phát hành 3.0.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/buildinfo`, `status/flags`, `status/config`, `/api/v1/features` (từ 3.8).
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config --agent` khi hỗ trợ.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape/discovery/relabeling, remote_write và reload semantics.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue/shards/batches, WAL backlog và giới hạn vận hành khi receiver down.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): phân biệt local Server TSDB và remote storage.
- [Prometheus — 3.x API stability](https://prometheus.io/docs/prometheus/latest/stability/): Agent mode được liệt kê là tính năng ổn định trong 3.x, còn metrics self-exported không có bảo đảm API tương đương.

**Ghi nhớ:** **Prometheus 2.32–2.55 bật Agent bằng `--enable-feature=agent`; Prometheus 3.x bật Agent bằng `--agent`.** Không suy mode chỉ từ tên YAML, Helm release, cổng 9095, readiness hoặc việc remote write có tồn tại. Hãy lấy **version của process thực**, đọc `--help`, xác minh **argv + startup logs + status/flags**, và với **3.8+**, kiểm tra `data.prometheus.agent_mode=true` trong `/api/v1/features`. Sau đó tiếp tục chứng minh **scrape có dữ liệu và receiver thực sự nhận được samples**. Chỉ khi ba tầng **binary → runtime mode → data pipeline** đều đạt mới xem Agent deployment hoàn chỉnh.
