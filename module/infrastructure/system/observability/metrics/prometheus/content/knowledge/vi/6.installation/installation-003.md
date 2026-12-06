# Quản lý tiến trình bằng systemd và tài khoản dịch vụ

Khi chạy Prometheus trên một máy Linux lâu dài, chỉ khởi động bằng lệnh `./prometheus --config.file=prometheus.yml` trong terminal là chưa đủ. Tiến trình có thể bị dừng khi phiên SSH kết thúc; việc tự khởi động sau reboot, thu thập log, kiểm soát quyền truy cập dữ liệu và nạp lại cấu hình trở nên khó quản lý. **systemd** giải quyết vòng đời tiến trình, còn **tài khoản dịch vụ riêng** giúp giới hạn quyền mà Prometheus có thể sử dụng trên máy.

Bài này thuộc chương **Cài đặt** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Nội dung tập trung vào một triển khai **Prometheus Server mode** trên Linux: bảo vệ tài khoản và dữ liệu TSDB, cấu hình unit systemd, vận hành, reload, theo dõi scrape và xử lý lỗi. Đây là nền tảng cho các phần tiếp theo về service discovery, relabeling, PromQL, recording/alerting rules, tích hợp Grafana, hiệu năng và cardinality.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao Prometheus cần chạy dưới một **service account không đăng nhập** và cách phân quyền cho binary, cấu hình, secret và TSDB.
2. Tạo cấu trúc thư mục theo quy ước Linux và viết một unit `prometheus.service` dùng `User=`, `Group=`, `StateDirectory=`, `ExecStart=`, `ExecReload=`.
3. Quản lý dịch vụ bằng `systemctl`: start, stop, restart, reload, enable, disable, status và kiểm tra log bằng `journalctl`.
4. Phân biệt **reload cấu hình** với **restart tiến trình**, kiểm tra health/readiness và xác minh Prometheus scrape được chính nó.
5. Phát hiện những lỗi phổ biến: `203/EXEC`, `217/USER`, không đọc được YAML, không ghi được TSDB, trùng cổng, service crash loop, cấu hình reload không thành công.
6. Áp dụng các ràng buộc systemd vừa đủ cho Prometheus mà vẫn giữ quyền ghi cần thiết ở thư mục dữ liệu.

## 2. Phạm vi và mô hình triển khai

Ví dụ trong bài giả định một máy **Ubuntu/Debian hoặc Linux tương đương có systemd**, quyền quản trị qua `sudo`, Prometheus cài bằng **binary chính thức đã kiểm tra checksum**, và lưu dữ liệu ở một filesystem cục bộ. Tên đường dẫn, tài khoản và cổng là ví dụ có thể điều chỉnh theo bản phân phối hoặc chính sách tổ chức.

| Thành phần | Đường dẫn hoặc định danh minh họa | Vai trò |
|---|---|---|
| Binary Prometheus | `/usr/local/bin/prometheus` | Chạy Server, scrape metrics, lưu TSDB, phục vụ PromQL |
| Công cụ kiểm tra | `/usr/local/bin/promtool` | Xác minh cấu hình và rules |
| Cấu hình chính | `/etc/prometheus/prometheus.yml` | Scrape jobs, rules, storage retention và tích hợp |
| Tài khoản riêng | `prometheus`, nhóm `prometheus` | Chạy tiến trình không cần quyền root |
| TSDB và WAL | `/var/lib/prometheus` | Ghi dữ liệu time series, index và WAL |
| Unit systemd | `/etc/systemd/system/prometheus.service` | Quản lý khởi động, dừng, restart, reload, quyền và sandbox |
| Log vận hành | systemd journal | Dòng log khởi động, scrape, TSDB, reload, cảnh báo lỗi |
| API/UI cục bộ | `http://127.0.0.1:9090` | Query, kiểm tra target, health/readiness |

```mermaid
flowchart LR
    D["systemd / PID 1"] -->|"start / stop / restart / reload"| P["Prometheus process<br/>User=prometheus"]
    C["/etc/prometheus<br/>root-owned, service readable"] -->|"read config"| P
    P -->|"write WAL, head, blocks"| T["/var/lib/prometheus<br/>service writable"]
    P -->|"HTTP GET /metrics"| E["Exporters / targets"]
    P -->|"PromQL API"| G["Grafana / local operator"]
    P -->|"stdout/stderr"| J["journald"]
```

**Điểm cần nhớ:** systemd có thể khởi chạy tiến trình với các quyền root **để thiết lập môi trường**, sau đó chạy chính Prometheus dưới tài khoản `prometheus` theo `User=`. Prometheus không cần quyền root chỉ để lắng nghe cổng 9090 hoặc ghi TSDB trong một thư mục được cấp quyền đúng.

### Không nhầm ba cơ chế

- **Service account** là danh tính Linux (UID/GID), quyết định ai được đọc/ghi tệp và dùng tài nguyên hệ thống.
- **Unit systemd** mô tả tiến trình chạy thế nào, khi nào tự bật, lỗi thì xử lý ra sao và áp dụng giới hạn quyền gì.
- **Prometheus configuration** mô tả scrape/discovery, rule files, remote write và các tùy chọn hỗ trợ runtime; một số thiết lập bất biến vẫn nằm ở flags khởi chạy.

Sửa YAML mà quên reload có thể làm hệ thống tiếp tục chạy bằng cấu hình cũ. Sửa `ExecStart` hoặc thay binary mà chỉ reload YAML thì chưa thay đổi được cách khởi chạy tiến trình.

## 3. Chuẩn bị binary và kiểm tra phiên bản

Tải bản phát hành phù hợp với hệ điều hành và kiến trúc CPU tại [trang download chính thức](https://prometheus.io/download/). Chọn **bản stable/LTS đáp ứng yêu cầu hỗ trợ**, đọc release notes và đối chiếu **SHA-256** của archive với giá trị công bố trước khi sử dụng. Không lấy script tải/cài từ nguồn không kiểm soát hoặc copy checksum của phiên bản khác.

Ví dụ lệnh kiểm tra archive sau khi đã tải và biết checksum chính thức:

```bash
sha256sum prometheus-VERSION.linux-amd64.tar.gz
# So sánh giá trị in ra với SHA-256 tương ứng trên trang phát hành.

tar -xzf prometheus-VERSION.linux-amd64.tar.gz
cd prometheus-VERSION.linux-amd64

./prometheus --version
./promtool --version
```

`VERSION` là ký hiệu thay thế bằng **phiên bản thật** bạn đã chọn; `linux-amd64` chỉ áp dụng nếu máy có kiến trúc AMD64, không dùng nguyên xi trên ARM64. Các lệnh cài binary dưới đây giả định bạn đang ở thư mục archive đã giải nén, có hai file `prometheus` và `promtool`.

```bash
sudo install -o root -g root -m 0755 prometheus /usr/local/bin/prometheus
sudo install -o root -g root -m 0755 promtool /usr/local/bin/promtool

/usr/local/bin/prometheus --version
/usr/local/bin/promtool --version
```

**Tại sao root sở hữu binary?** Tài khoản chạy Prometheus chỉ cần quyền **đọc/thực thi**; nó không nên tự sửa executable của mình. Khi có bản cập nhật, quản trị viên chủ động cài phiên bản đã xác minh.

Nếu cài qua gói của bản phân phối, binary và unit có thể nằm ở những đường dẫn khác. Hãy kiểm tra `command -v prometheus` và `systemctl cat prometheus` trước khi áp dụng đường dẫn của ví dụ, tránh tạo unit thứ hai trùng tên hoặc ghi đè cấu hình được package manager quản lý.

## 4. Tạo tài khoản dịch vụ và phân quyền tối thiểu

### 4.1. Tài khoản không có phiên đăng nhập

Trên Linux có `useradd` và `groupadd`, tạo tài khoản hệ thống:

```bash
# Chỉ tạo khi tài khoản/nhóm chưa tồn tại.
sudo groupadd --system prometheus
sudo useradd --system \
  --no-create-home \
  --home-dir /nonexistent \
  --shell /usr/sbin/nologin \
  --gid prometheus \
  prometheus

id prometheus
getent passwd prometheus
```

Trước khi chạy, kiểm tra `getent group prometheus` và `id prometheus`; nếu tài khoản đã được hệ thống package tạo thì dùng tài khoản có sẵn thay vì tạo lại. Đường dẫn `/usr/sbin/nologin` có thể khác trên bản phân phối (ví dụ `/sbin/nologin`); xác nhận bằng `command -v nologin`.

Tài khoản này có UID/GID riêng, không có thư mục home thực và không có shell tương tác. Cấu hình như vậy giúp giảm khả năng một sự cố trong tiến trình mở rộng sang dữ liệu và tiến trình không liên quan. **Không thêm `prometheus` vào nhóm `sudo` hoặc cấp quyền sửa toàn bộ `/etc`.**

Không cần chạy Prometheus với `sudo` từ tài khoản dịch vụ. systemd sẽ tự thiết lập UID/GID theo `User=prometheus` và `Group=prometheus`.

### 4.2. Quyền truy cập theo từng loại tệp

Thiết lập thư mục cấu hình và dữ liệu:

```bash
sudo install -d -o root -g prometheus -m 0750 /etc/prometheus
sudo install -d -o prometheus -g prometheus -m 0750 /var/lib/prometheus
```

| Đối tượng | Owner / group | Quyền mẫu | Lý do |
|---|---|---|---|
| `/usr/local/bin/prometheus`, `promtool` | `root:root` | `0755` | Service được chạy, không sửa binary |
| `/etc/prometheus` | `root:prometheus` | `0750` | Service có thể đi vào thư mục và đọc file được phân quyền |
| `/etc/prometheus/prometheus.yml` | `root:prometheus` | `0640` | Service đọc YAML, chỉ admin sửa |
| Rule files, file_sd configs | Thường `root:prometheus` | `0640` | Đọc để đánh giá rules/discovery |
| File secret cho auth/TLS | Thường `root:prometheus` | `0640` hoặc chặt hơn | Service cần quyền đọc đúng secret, không cấp rộng |
| `/var/lib/prometheus` | `prometheus:prometheus` | `0750` | Service có quyền ghi WAL, chunks, blocks |
| Unit `/etc/systemd/system/prometheus.service` | `root:root` | `0644` | Chỉ quản trị viên sửa cách khởi động |

Ví dụ cài file YAML sau khi bạn đã tạo nội dung cục bộ trong `./prometheus.yml`:

```bash
sudo install -o root -g prometheus -m 0640 \
  ./prometheus.yml /etc/prometheus/prometheus.yml

stat -c '%U:%G %a %n' \
  /usr/local/bin/prometheus \
  /etc/prometheus/prometheus.yml \
  /var/lib/prometheus
```

**Không cấp `chmod -R 777` cho thư mục TSDB**, và không dùng root để chạy Prometheus chỉ nhằm khắc phục `permission denied`. Thay vào đó, xác định đúng đối tượng cần đọc/ghi, owner, group, quyền traverse của thư mục cha và các ràng buộc sandbox systemd.

Nếu secret hoặc rule files nằm trong thư mục con, mọi thư mục cha trên đường dẫn cũng cần có quyền **execute/traverse** cho tài khoản dịch vụ. Không đưa secret dạng plaintext vào biến môi trường hiển thị công khai hoặc file YAML được commit lên Git.

## 5. Tạo cấu hình Prometheus tối thiểu

Ví dụ `/etc/prometheus/prometheus.yml` dành cho **Prometheus Server mode**, tự scrape chính nó để xác nhận đường dữ liệu hoạt động:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

storage:
  tsdb:
    retention:
      time: 15d

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

`scrape_interval` quy định chu kỳ Prometheus chủ động lấy dữ liệu HTTP; `storage.tsdb.retention.time` là ví dụ giữ dữ liệu **15 ngày**, cần chọn theo dung lượng thực tế. Trong các phiên bản Prometheus hiện hành, có thể đặt retention ở YAML; các cờ `--storage.tsdb.retention.time` và `--storage.tsdb.retention.size` đã được đánh dấu **deprecated** trong tài liệu command-line. Đối chiếu cú pháp/khả năng với phiên bản bạn cài.

Sau khi lưu file với quyền `root:prometheus` và `0640`, xác minh bằng chính UID của dịch vụ:

```bash
sudo -u prometheus /usr/local/bin/promtool check config \
  /etc/prometheus/prometheus.yml
```

Chạy `promtool` dưới tài khoản `prometheus` có ích vì ngoài cú pháp, nó còn có thể phát hiện **một số lỗi quyền đọc** YAML hoặc rule file ngay trong đường dẫn hệ thống. `promtool check config` không thay thế kiểm tra target đang chạy, DNS, TLS hoặc dung lượng đĩa.

Lưu ý: cấu hình ví dụ chỉ scrape Prometheus ở cùng máy qua loopback. Nếu Prometheus được chạy trong container hoặc có nhiều network namespace, `127.0.0.1` có thể không trỏ đến nơi bạn kỳ vọng. Unit trong bài chạy trực tiếp trên host Linux.

## 6. Viết unit `prometheus.service`

Tạo file `/etc/systemd/system/prometheus.service` thuộc quyền `root:root`, nội dung:

```ini
[Unit]
Description=Prometheus Metrics Server
Documentation=https://prometheus.io/docs/introduction/overview/
Wants=network-online.target
After=network-online.target

[Service]
Type=exec
User=prometheus
Group=prometheus
UMask=0027

ExecStartPre=/usr/local/bin/promtool check config /etc/prometheus/prometheus.yml
ExecStart=/usr/local/bin/prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.listen-address=127.0.0.1:9090
ExecReload=/bin/kill -HUP $MAINPID

StateDirectory=prometheus
StateDirectoryMode=0750

Restart=on-failure
RestartSec=5s
TimeoutStopSec=120s
LimitNOFILE=65536

NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict

[Install]
WantedBy=multi-user.target
```

Các đường dẫn ở `ExecStart` và `ExecStartPre` là **đường dẫn tuyệt đối** vì systemd chạy unit với môi trường khác shell tương tác. `Type=exec` có trên các hệ systemd hiện đại; nếu bản phân phối quá cũ không hỗ trợ, kiểm tra tài liệu bản đó và cân nhắc `Type=simple`. Cấu hình không khai báo `WorkingDirectory` để tránh dựa vào thư mục hiện tại; tất cả đường dẫn dữ liệu đều tuyệt đối.

### Giải thích các directive quan trọng

| Directive | Tác dụng cụ thể |
|---|---|
| `Wants=network-online.target`, `After=...` | Thứ tự khởi động sau mốc network-online khi có; **không đảm bảo mọi exporter hay remote backend đều sẵn sàng** |
| `Type=exec` | systemd kiểm tra được bước `execve` của binary; **không tương đương health/readiness của Prometheus** |
| `User=` / `Group=` | Thực thi Prometheus bằng UID/GID của tài khoản dịch vụ |
| `UMask=0027` | Giảm quyền mặc định của tệp do process tạo; không thay thế kiểm tra owner/ACL |
| `ExecStartPre=promtool check config` | Không khởi chạy Prometheus nếu cấu hình chưa đạt kiểm tra trước start |
| `ExecStart=prometheus ...` | Trỏ đúng binary, file YAML, nơi lưu TSDB và địa chỉ API |
| `ExecReload=/bin/kill -HUP $MAINPID` | Gửi `SIGHUP` để Prometheus nạp lại cấu hình/rules |
| `StateDirectory=prometheus` | systemd quản lý thư mục `/var/lib/prometheus` cho service |
| `StateDirectoryMode=0750` | Quyền mặc định của thư mục state mới |
| `Restart=on-failure` | Tự khởi động lại khi tiến trình thất bại; không tự restart sau lệnh `systemctl stop` bình thường |
| `RestartSec=5s` | Khoảng nghỉ trước một lần thử restart |
| `TimeoutStopSec=120s` | Cho tiến trình thời gian dừng gọn; sau đó systemd có thể cưỡng chế dừng theo chính sách |
| `LimitNOFILE=65536` | Tăng giới hạn file descriptors nếu phù hợp quy mô triển khai |
| `NoNewPrivileges=true` | Ngăn tiến trình và tiến trình con lấy thêm đặc quyền qua exec |
| `PrivateTmp=true` | Cung cấp namespace `/tmp` riêng cho service |
| `ProtectHome=true` | Che các home directories khỏi tiến trình, tránh phụ thuộc file dưới `/home` |
| `ProtectSystem=strict` | Đặt phần lớn filesystem ở chế độ read-only trong namespace dịch vụ; cần khai báo vùng ghi hợp lệ |
| `WantedBy=multi-user.target` | Cho phép enable service vào chu trình boot hệ thống |

**Vì sao không có `ReadWritePaths=/var/lib/prometheus`?** systemd cho phép các đường dẫn khai báo qua `StateDirectory=` vẫn được ghi ngay cả khi `ProtectSystem=strict`. Với cấu hình này, `/var/lib/prometheus` vừa là thư mục do systemd quản lý owner/group vừa là ngoại lệ ghi. Nếu bạn chuyển TSDB sang `/mnt/metrics`, cần tự kiểm tra ownership, quyền mount, khai báo vùng ghi thích hợp (ví dụ `ReadWritePaths=...`) và thứ tự mount.

**Bảo vệ với thực tế:** một số hạn chế của systemd yêu cầu tính năng kernel hoặc phiên bản systemd nhất định. Nếu hardening làm service không khởi động, đọc log và thay đổi **directive liên quan đến lỗi cụ thể**; không vô hiệu hóa toàn bộ bảo vệ khi chưa xác định nguyên nhân.

## 7. Kích hoạt dịch vụ và xác minh theo ba lớp

Sau khi cài unit file bằng owner `root:root` và mode `0644`:

```bash
# Kiểm tra unit và yêu cầu systemd đọc lại định nghĩa unit.
sudo systemd-analyze verify /etc/systemd/system/prometheus.service
sudo systemctl daemon-reload

# Khởi động ngay và tự bật ở các lần reboot sau.
sudo systemctl enable --now prometheus

# Kiểm tra trạng thái và log gần nhất.
sudo systemctl status prometheus --no-pager
sudo journalctl -u prometheus -n 100 --no-pager
```

`systemd-analyze verify` kiểm tra cấu trúc/tham chiếu unit ở mức systemd, **không chắc chắn** binary chạy được hoặc Prometheus đã sẵn sàng. Có thể cần bỏ bớt những directive không hỗ trợ nếu sử dụng bản systemd cũ; đừng bỏ qua lỗi path và quyền chỉ vì kiểm tra cú pháp thành công.

### Lớp 1 — PID và danh tính của process

```bash
systemctl is-active prometheus
systemctl is-enabled prometheus
systemctl show prometheus -p MainPID -p User -p Group -p ExecMainStatus
ps -o pid,user,group,cmd -C prometheus
```

Kiểm tra cột `USER` và `GROUP` đúng là `prometheus`. `systemctl is-active` cho biết trạng thái process theo systemd; nó **không tự chứng minh Prometheus đã tải xong TSDB hay scrape thành công**.

### Lớp 2 — Health và readiness HTTP

```bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9090/-/ready
```

`/-/healthy` được Prometheus thiết kế trả HTTP 200 khi endpoint phục vụ health; `/-/ready` trả HTTP 200 khi **sẵn sàng phục vụ request/query**. Không được hiểu hai tín hiệu này là mọi target đều UP hoặc cảnh báo, recording rules và Grafana đều đúng. Nếu API chạy trên loopback, phải kiểm tra từ host Linux đó hoặc qua đường truy cập bảo mật phù hợp.

### Lớp 3 — Dữ liệu đã đi qua scrape và vào TSDB

Đợi qua ít nhất một chu kỳ scrape (`15s` trong ví dụ), rồi truy vấn:

```bash
curl -fsSG \
  --data-urlencode 'query=up{job="prometheus"}' \
  http://127.0.0.1:9090/api/v1/query
```

Giá trị `up{job="prometheus"} == 1` cho biết một lần scrape self-target thành công. Có thể mở `http://127.0.0.1:9090/targets` trong môi trường có quyền truy cập để kiểm tra lịch và lỗi scrape. Muốn xem toàn cảnh sẵn sàng, theo dõi thêm `prometheus_tsdb_head_series`, dung lượng đĩa và logs.

## 8. Lệnh quản lý vòng đời hằng ngày

| Mục đích | Lệnh | Ghi chú |
|---|---|---|
| Bắt đầu dịch vụ | `sudo systemctl start prometheus` | Không tự enable boot nếu chưa enable |
| Dừng gọn | `sudo systemctl stop prometheus` | systemd gửi tín hiệu dừng, Prometheus đóng TSDB/WAL |
| Khởi động lại | `sudo systemctl restart prometheus` | PID đổi; thường có gián đoạn scrape/query ngắn |
| Nạp lại YAML/rules | `sudo systemctl reload prometheus` | Sử dụng `ExecReload` gửi `SIGHUP`; không thay flags/binary |
| Tự chạy khi boot | `sudo systemctl enable prometheus` | Không nhất thiết khởi động ngay |
| Ngừng tự chạy khi boot | `sudo systemctl disable prometheus` | Không nhất thiết dừng tiến trình hiện tại |
| Vừa enable vừa start | `sudo systemctl enable --now prometheus` | Dùng ở lần triển khai mới |
| Xem status | `sudo systemctl status prometheus --no-pager` | Kiểm tra `active`, exit status, vài dòng log |
| Theo dõi log | `sudo journalctl -u prometheus -f` | Luồng log realtime từ systemd journal |
| Log theo khoảng | `sudo journalctl -u prometheus --since '1 hour ago'` | Điều tra trước/sau sự cố |
| Xem unit hợp nhất | `sudo systemctl cat prometheus` | Bao gồm override/drop-in nếu có |
| Kiểm tra việc khởi động lỗi | `sudo systemctl show prometheus -p Result -p ExecMainStatus` | Dùng cùng `journalctl` để tìm lỗi gốc |

**Một khác biệt quan trọng:** `systemctl daemon-reload` chỉ bảo systemd **đọc lại unit files**; nó **không yêu cầu Prometheus nạp lại `prometheus.yml`**. Ngược lại, `systemctl reload prometheus` gọi `ExecReload` của unit để Prometheus nạp YAML/rules, nhưng **không nạp lại nội dung `ExecStart=`**.

## 9. Quy trình sửa cấu hình mà không làm gián đoạn không cần thiết

Giả sử thêm một scrape job mới:

```yaml
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: node
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Đây là **phần `scrape_configs` thay thế** của ví dụ YAML, không phải toàn bộ tệp cấu hình. Chỉ thêm job `node` nếu node exporter thực sự chạy trên host và cung cấp `/metrics` tại cổng 9100.

Thực hiện các bước:

1. Sửa `/etc/prometheus/prometheus.yml` bằng quyền quản trị và giữ owner/group `root:prometheus`, mode `0640`.
2. Kiểm tra cấu hình bằng **UID dịch vụ**: `sudo -u prometheus /usr/local/bin/promtool check config /etc/prometheus/prometheus.yml`.
3. Nếu kiểm tra PASS, chạy `sudo systemctl reload prometheus`.
4. Xem log `sudo journalctl -u prometheus -n 50 --no-pager` và metric `prometheus_config_last_reload_successful`.
5. Truy vấn `up{job="node"}` hoặc vào trang Targets để xác nhận target mới có trong danh sách.

```promql
prometheus_config_last_reload_successful{job="prometheus"}
```

Giá trị `1` nghĩa là lần nạp cấu hình được Prometheus ghi nhận là thành công; `0` gợi ý lần nạp cuối lỗi. Có thể theo dõi thời điểm lần reload thành công qua `prometheus_config_last_reload_success_timestamp_seconds`. Dùng thêm logs và kiểm tra job mới; riêng trạng thái `systemctl reload` **có thể trả thành công ngay khi đã gửi tín hiệu `SIGHUP`**, trước khi ứng dụng xử lý xong YAML.

Nếu file YAML mới không hợp lệ, Prometheus từ chối cấu hình mới và tiếp tục dùng cấu hình cũ. Đó là lý do cần **kiểm tra từ trước** và đối chiếu **sau reload**.

### Những thay đổi bắt buộc restart

- Thay binary Prometheus/`promtool` hoặc đổi các tham số bất biến trong `ExecStart` như `--web.listen-address`, `--storage.tsdb.path`.
- Thêm/sửa directive của unit: `User=`, `Group=`, `ProtectSystem=`, `StateDirectory=`, `LimitNOFILE=`.
- Thay thiết lập hệ thống khác mà Prometheus chỉ đọc lúc khởi động.

Khi **sửa unit file**, trước hết chạy `sudo systemd-analyze verify ...` và `sudo systemctl daemon-reload`, sau đó `sudo systemctl restart prometheus` trong thời điểm bảo trì phù hợp. Với hệ thống có yêu cầu HA, nên có collector dự phòng để tránh khoảng trống scrape. **Không giả định mọi thay đổi trong YAML đều cần restart**; cấu hình scrape và rules có thể reload bằng `SIGHUP`.

## 10. Đọc log và chẩn đoán lỗi dịch vụ

Nếu service không chạy:

```bash
sudo systemctl status prometheus --no-pager -l
sudo journalctl -u prometheus -b -n 150 --no-pager
systemctl show prometheus -p ExecMainStatus -p Result -p MainPID
sudo -u prometheus /usr/local/bin/promtool check config /etc/prometheus/prometheus.yml
```

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và hướng khắc phục |
|---|---|---|
| `status=203/EXEC` | Binary không tồn tại, sai path/kiến trúc, không có quyền execute | `ls -l /usr/local/bin/prometheus`, `file /usr/local/bin/prometheus`, `--version`; sửa binary/`ExecStart` |
| `status=217/USER` | Tài khoản dịch vụ thiếu/không hợp lệ | `id prometheus`, `getent passwd prometheus`, kiểm tra `User=` |
| `permission denied` với YAML | Quyền file hoặc quyền traverse thư mục không đúng | `namei -l /etc/prometheus/prometheus.yml`, `sudo -u prometheus promtool check config ...` |
| `permission denied` với TSDB | Owner/thư mục data sai hoặc sandbox chặn ghi | `stat`, `namei -l /var/lib/prometheus`, `StateDirectory=`, `ProtectSystem=` và đường ghi |
| `bind: address already in use` | Cổng 9090 đang bị process khác chiếm | `sudo ss -ltnp '( sport = :9090 )'`; dừng xung đột hoặc chọn cổng khác |
| `active` nhưng `/-/ready` lỗi | TSDB chưa sẵn sàng, startup đang diễn ra hoặc lỗi nội bộ | Đọc `journalctl`; kiểm tra tài nguyên, health và readiness theo thời gian |
| `up=0` cho một target | Target không trả metrics hoặc scrape lỗi | Kiểm tra URL từ máy Prometheus, DNS, firewall, TLS, auth, timeout, `Status → Targets` |
| Reload đã gọi nhưng job mới không xuất hiện | YAML sai, rules không đọc được, service chưa nạp hoặc sửa nhầm file | Kiểm tra `prometheus_config_last_reload_successful`, logs, `--config.file` thực tế và API config |
| Service liên tục restart | Cấu hình fail, thiếu quyền, thiếu tài nguyên hoặc lỗi TSDB | `journalctl -u prometheus`, `ExecMainStatus`; khắc phục gốc trước khi reset lỗi |
| TSDB đầy đĩa | Retention không phù hợp, series/cardinality tăng, volume nhỏ | Kiểm tra filesystem, head series, retention; tăng dung lượng hoặc tối ưu ingest |

`systemctl reset-failed prometheus` chỉ **xóa trạng thái failed / bộ đếm restart limit** của systemd, không sửa lỗi startup. Chỉ dùng khi đã khắc phục gốc và cần yêu cầu khởi động lại.

### Lỗi quyền TSDB phải được xử lý cẩn thận

Nếu chuyển từ tiến trình chạy root sang service account, dữ liệu cũ có thể mang owner `root`. **Không vội chạy `chown -R` trên một TSDB lớn đang được ghi**; việc thay ownership có thể mất nhiều thời gian, tác động bảo trì và gây trạng thái khó kiểm soát. Cần dừng tiến trình có kiểm soát, kiểm tra bản sao/snapshot, xác định đúng directory, chủ sở hữu và kế hoạch chuyển đổi. `StateDirectory=` có thể điều chỉnh ownership nếu dữ liệu hiện hữu có owner không khớp, nên cần đánh giá trước khi đưa vào production.

Tương tự, nếu `/var/lib/prometheus` là mount từ ổ riêng, bảo đảm filesystem được mount **trước khi Prometheus khởi động** và có quyền ghi tương ứng. Với volume khác đường mặc định, cân nhắc `RequiresMountsFor=` và các directive sandbox thích hợp.

## 11. Chọn giới hạn tài nguyên và bảo vệ khi chạy production

### 11.1. Bảo vệ đường HTTP

Unit ví dụ dùng `--web.listen-address=127.0.0.1:9090` để **chỉ lắng nghe loopback**. Đây là lựa chọn dễ kiểm soát cho bài lab hoặc server có reverse proxy đặt cùng host. **Grafana trên máy khác sẽ không truy cập trực tiếp** được cổng này. Các phương án phù hợp:

- Dùng SSH tunnel khi vận hành từ máy cá nhân, ví dụ `ssh -L 19090:127.0.0.1:9090 ops@prometheus-host`, sau đó mở `http://127.0.0.1:19090`.
- Dùng reverse proxy hoặc cấu hình `--web.config.file` để cung cấp TLS/auth phù hợp và chỉ cho phép mạng, người dùng cần thiết.
- Dùng network policy/firewall/VPN để giới hạn API trong hạ tầng giám sát.

Không mặc định bật `--web.enable-lifecycle` hoặc `--web.enable-admin-api`. Các endpoint quản trị có thể gây thay đổi đáng kể; bài này reload qua `SIGHUP` từ systemd và không cần mở HTTP reload API.

### 11.2. Giới hạn bộ nhớ, CPU và file descriptors

Prometheus cần RAM và đĩa tương ứng số lượng series, scrape interval, labels, histograms và tải PromQL. `LimitNOFILE=65536` tăng ngưỡng file descriptors cho một service có thể mở nhiều kết nối/tệp, nhưng **không giải quyết** vấn đề cardinality hay TSDB đầy đĩa.

systemd cho phép cấu hình `MemoryMax=`, `CPUQuota=` và các giới hạn khác, nhưng nên đo profile thực trước. Nếu giới hạn RAM quá thấp, kernel có thể OOM-kill Prometheus; khi `Restart=on-failure`, service khởi động lặp lại và làm tăng nguy cơ khoảng trống quan sát.

Với lưu trữ cục bộ, dùng filesystem phù hợp ngữ nghĩa POSIX và độ bền; **không dùng NFS/EFS làm nơi lưu TSDB cục bộ** theo khuyến nghị Prometheus. Chọn retention theo ngân sách dữ liệu; theo dõi dung lượng, tốc độ ingest và để khoảng trống cho compaction. Với phiên bản hiện hành, cấu hình retention có thể đặt dưới `storage.tsdb.retention` trong YAML.

### 11.3. Metrics tự giám sát đáng theo dõi

| Metric hoặc chỉ báo | Vì sao quan trọng |
|---|---|
| `up{job="prometheus"}` | Prometheus tự scrape thành công; khác với readiness HTTP |
| `prometheus_config_last_reload_successful` | Phát hiện cấu hình reload lỗi sau khi systemd đã gửi tín hiệu |
| `prometheus_tsdb_head_series` | Số series trong TSDB head; liên quan RAM/cardinality |
| `process_resident_memory_bytes` | Dung lượng bộ nhớ resident của tiến trình |
| `process_start_time_seconds` | Dấu mốc start/restart tiến trình |
| `scrape_duration_seconds` | Lượt scrape có gần timeout và gặp target chậm không |
| `node_filesystem_avail_bytes` từ node exporter | Dung lượng filesystem còn trống ở volume TSDB (nếu có exporter) |
| `systemctl` / `journalctl` | PID, mã thoát, restart loop, quyền filesystem và lỗi startup |

Grafana có thể dùng Prometheus đang chạy ở Server mode làm data source; recording/alerting rules chạy theo cấu hình Prometheus. Các giá trị resource giới hạn cần chọn theo nhu cầu đo thực tế. Khi Prometheus bị down hoàn toàn, dashboard chỉ truy vấn **chính Prometheus đó** cũng có thể ngừng hoạt động; để cảnh báo về tình trạng Prometheus nên bổ sung quan sát độc lập phù hợp kiến trúc.

## 12. Nâng cấp và khôi phục: quy trình cần chuẩn bị

Một bản nâng cấp binary đòi hỏi **restart tiến trình**, vì reload YAML không thể nạp executable mới. Luồng chuẩn bị:

1. Kiểm tra phiên bản đang chạy bằng `/usr/local/bin/prometheus --version` và đọc release notes, đặc biệt thay đổi TSDB, cấu hình, CLI flags và cơ chế remote_write.
2. Sao lưu cấu hình, rules, unit và **đảm bảo có cơ chế backup/snapshot TSDB hợp lệ** theo yêu cầu retention và dữ liệu cần giữ. Không coi việc copy tùy ý một thư mục WAL đang ghi là backup nhất quán.
3. Kiểm tra checksum và thử binary, `promtool check config`, `promtool check rules` với phiên bản mới trong môi trường thử.
4. Sắp xếp maintenance hoặc rolling update nếu có cặp Prometheus HA; tránh nâng cấp cả hai replica cùng lúc.
5. Dừng/restart dịch vụ có kiểm soát khi thay binary. Bảo đảm ownership binary `root:root` và quyền `0755`.
6. Sau restart, kiểm tra `/-/ready`, `up`, WAL/TSDB logs, series count, rules và Grafana. Nếu cần rollback, phải đánh giá **tương thích dữ liệu TSDB giữa các phiên bản** trước khi dùng binary cũ.

**Không xóa `/var/lib/prometheus` chỉ vì server khởi động lỗi.** Thư mục đó là dữ liệu lịch sử, WAL và index; xóa sẽ làm mất khả năng truy vấn nhiều khoảng thời gian. Khi nghi corruption, dùng hướng dẫn backup/restore chính thức, nhận diện chính xác block/WAL bị hỏng và đánh giá mức mất dữ liệu trước khi can thiệp.

## 13. Bài thực hành: biến Prometheus thành dịch vụ tự khởi động

**Điều kiện:** VM Linux có systemd và quyền `sudo`, binary Prometheus đã tải/kiểm tra checksum, cổng 9090 không bị chiếm, có đủ đĩa cục bộ. Chỉ thực hiện trên lab; nếu máy đã có Prometheus, kiểm kê service và dữ liệu trước để tránh ghi đè.

### Phần A — Tài khoản và filesystem

1. Kiểm tra `id prometheus`; nếu chưa có, tạo tài khoản/nhóm như mục 4.
2. Cài binary do root sở hữu tại `/usr/local/bin` và xác nhận cả `prometheus --version`, `promtool --version`.
3. Tạo `/etc/prometheus`, `/var/lib/prometheus` và cấp quyền theo bảng ở mục 4.
4. Đặt YAML tự scrape ở `/etc/prometheus/prometheus.yml`; chạy `sudo -u prometheus promtool check config ...`.

**Kết quả kỳ vọng:** tài khoản `prometheus` có thể đọc config và ghi thư mục data, nhưng không sửa binary hay YAML root-owned.

### Phần B — Systemd unit và API

1. Tạo unit `/etc/systemd/system/prometheus.service` theo mục 6, giữ `User=prometheus`, `Group=prometheus`.
2. Chạy `sudo systemd-analyze verify`, `sudo systemctl daemon-reload` và `sudo systemctl enable --now prometheus`.
3. Xác minh `systemctl is-active` trả `active`, `is-enabled` trả `enabled`; `ps` cho thấy USER=`prometheus`.
4. Kiểm tra `/-/ready` trả HTTP 200 khi Prometheus sẵn sàng; sau ít nhất một chu kỳ scrape, `up{job="prometheus"}` trả `1`.
5. Kiểm tra `journalctl -u prometheus` để nhận biết dòng log khởi động và thông báo nạp TSDB.

### Phần C — Reload và kiểm tra trạng thái

1. Tạo một thay đổi YAML hợp lệ (ví dụ tăng `scrape_interval` của job thử nghiệm), kiểm tra bằng `promtool` dưới UID dịch vụ.
2. Chạy `sudo systemctl reload prometheus` và xác minh `prometheus_config_last_reload_successful == 1`.
3. So sánh PID trước và sau reload qua `systemctl show ... -p MainPID`: PID dự kiến **không đổi**.
4. Thực hành `sudo systemctl restart prometheus`; kiểm tra PID và `process_start_time_seconds` thay đổi, sau đó `/-/ready` phục hồi.
5. Thử `sudo systemctl stop prometheus` rồi `start` trên lab; quan sát trạng thái và log, xác nhận dữ liệu lịch sử trong retention vẫn được phục vụ.

### Phần D — Chẩn đoán lỗi có kiểm soát

Trên lab, **tạm thay đổi một đường dẫn hoặc YAML của bản sao test** để tạo lỗi và sau đó khôi phục; không sửa dữ liệu TSDB để tạo corruption. Hãy trả lời:

- Vì sao một unit có `status=203/EXEC` không thể sửa bằng `promtool check config`?
- Vì sao chạy thành công với `sudo` nhưng `User=prometheus` lại thất bại?
- Vì sao `systemctl reload` có thể trả exit code thành công nhưng Prometheus vẫn dùng YAML cũ?
- Vì sao `systemctl daemon-reload` không giúp nạp lại `scrape_configs` khi unit không thay đổi?
- Vì sao `systemctl status active` và `/-/ready` không chứng minh `up` của mọi target bằng 1?

Mỗi câu trả lời cần chỉ ra **lớp chịu trách nhiệm**: đường binary/systemd, UID/quyền filesystem, Prometheus config, API readiness hay scrape.

## 14. Checklist trước khi vận hành production

| Hạng mục | Tiêu chí hoàn thành |
|---|---|
| Binary | Nguồn phát hành đáng tin, đúng CPU/OS, checksum được kiểm chứng, version được ghi nhận |
| Account | `prometheus` có UID/GID riêng, không có login shell, không dùng root cho process |
| Filesystem | Binary và YAML thuộc root; service chỉ đọc config, có quyền ghi riêng vào TSDB |
| Systemd | Unit được verify, `enable --now`, restart policy hợp lý, không crash loop |
| Hardening | `NoNewPrivileges`, `ProtectSystem`, `ProtectHome`, `PrivateTmp` hoạt động với đường dữ liệu |
| HTTP | Listen address, firewall/TLS/auth phù hợp; không bật lifecycle/admin API nếu không cần |
| Scrape | `/-/ready` OK, self-scrape `up=1`, target discovery/rules được kiểm tra |
| Reload | Có quy trình check config → `systemctl reload` → xác minh reload metric/log |
| Storage | Volume POSIX cục bộ phù hợp, theo dõi disk/RAM/cardinality, retention có chủ đích |
| Vận hành | Có log journal, người phụ trách, kế hoạch nâng cấp/rollback/backup và cảnh báo độc lập |

## 15. Tài liệu tham khảo chính thức

- [Prometheus — Download](https://prometheus.io/download/): chọn bản phát hành/kiến trúc và đối chiếu SHA-256.
- [Prometheus — Installation](https://prometheus.io/docs/prometheus/latest/installation/): lựa chọn cài và chạy binary.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--config.file`, `--storage.tsdb.path`, `--web.listen-address` và retention.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): YAML, reload bằng `SIGHUP` và lưu trữ.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready` và reload.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL, filesystem, retention và backup.
- [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): `User=`, `Group=`, `StateDirectory=`, `ProtectSystem=` và namespace.
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): `ExecStart=`, `ExecStartPre=`, `ExecReload=`, restart/stop.
- [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html), [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): quản trị dịch vụ và nhật ký.

**Ghi nhớ:** Prometheus được systemd giám sát vòng đời, chạy dưới **tài khoản dịch vụ có quyền tối thiểu**, đọc config từ `/etc/prometheus` và ghi WAL/TSDB vào `/var/lib/prometheus`. Trước mọi lần start hoặc reload, kiểm tra YAML bằng `promtool` dưới đúng UID; sau thao tác, xác minh **process → readiness → scrape → dữ liệu PromQL**. Bảo vệ dữ liệu và quyền truy cập từ đầu giúp các phần vận hành discovery, rules, Grafana và quản lý cardinality đáng tin cậy hơn.
