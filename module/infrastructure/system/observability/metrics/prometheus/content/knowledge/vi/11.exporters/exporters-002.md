# Node Exporter cho tài nguyên hệ điều hành và máy chủ

## 1. Node Exporter giải quyết bài toán gì?

Trong hệ thống **OBSERVABILITY_METRICS_PROMETHEUS**, ứng dụng tự instrument có thể cho biết số request, độ trễ và lỗi nghiệp vụ. Nhưng khi ứng dụng chậm hoặc ngừng phản hồi, người vận hành còn cần biết **máy chủ có cạn RAM, CPU quá tải, filesystem gần đầy, disk I/O nghẽn hay network bị lỗi hay không**. Đó là nhóm tín hiệu mà **Prometheus Node Exporter** cung cấp.

**Node Exporter** là một tiến trình chạy trên máy chủ hoặc trong môi trường được cấp quyền quan sát host; nó thu thập thông tin hệ điều hành, kernel và phần cứng qua các *collectors*, rồi công bố các metric theo định dạng Prometheus, thường trên endpoint HTTP `/metrics` ở **cổng 9100**. Prometheus định kỳ **scrape** endpoint này, lưu samples vào TSDB, dùng PromQL để tính xu hướng và áp dụng recording/alerting rules; Grafana có thể hiển thị các biểu đồ tương ứng.

Node Exporter **không phải** agent đẩy số liệu mặc định qua Pushgateway, không phải bộ thu log/traces, không tự tạo CPU profile, và không thay thế metrics của ứng dụng hoặc container. Nó cung cấp các đại lượng nền giúp tìm nguyên nhân khi SLO ứng dụng xấu đi.

```mermaid
flowchart LR
    K["Linux kernel / procfs / sysfs<br/>CPU, RAM, disk, network"] --> E["Node Exporter<br/>collectors /metrics :9100"]
    E -->|"HTTP scrape response"| P["Prometheus<br/>scrape_interval"]
    P --> T[("TSDB<br/>series + labels + samples")]
    T --> Q["PromQL / recording rules<br/>alerting rules"]
    Q --> G["Grafana"]
    Q --> A["Alertmanager"]
    APP["Ứng dụng<br/>/metrics"] --> P
```

Trong thực tế, **Prometheus chủ động HTTP GET tới exporter**. Mũi tên exporter → Prometheus trong sơ đồ biểu diễn đường trả **response**; exporter không tự gửi mẫu lên Prometheus ở chế độ mặc định.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Cài và scrape Node Exporter trên Linux, nhận biết đúng host khi chạy qua Docker.
2. Phân biệt metric **Counter** và **Gauge** của hệ điều hành; viết PromQL với `rate()` đúng chỗ.
3. Tính tỷ lệ CPU không idle, RAM khả dụng, dung lượng filesystem, throughput mạng và disk I/O.
4. Phân biệt **exporter down**, **scrape down**, **một collector lỗi** và **tài nguyên thực sự bị quá tải**.
5. Thiết kế nhãn, dashboard Grafana và alerts tránh ngộ nhận và cardinality không cần thiết.

## 2. Kiến trúc collector và phạm vi hỗ trợ

Node Exporter gồm nhiều collector chuyên trách. Trên Linux, phần lớn thông tin được lấy từ `/proc`, `/sys`, các syscall hoặc giao diện kernel, chứ không đòi hỏi ứng dụng có mã instrumentation riêng.

| Collector / nhóm | Nguồn thông tin điển hình | Các metric thường gặp | Trả lời câu hỏi |
| --- | --- | --- | --- |
| `cpu` | Trạng thái CPU tích lũy của kernel | `node_cpu_seconds_total` | CPU dành thời gian cho idle/user/system/iowait bao nhiêu? |
| `meminfo` | `/proc/meminfo` | `node_memory_MemTotal_bytes`, `node_memory_MemAvailable_bytes` | RAM còn khả dụng bao nhiêu? |
| `filesystem` | Thông tin filesystem/mounts | `node_filesystem_size_bytes`, `node_filesystem_avail_bytes` | Volume nào sắp đầy hoặc read-only? |
| `diskstats` | Block-device statistics | `node_disk_read_bytes_total`, `node_disk_written_bytes_total` | Disk đọc/ghi bao nhiêu byte mỗi giây? |
| `netdev` | Interface statistics | `node_network_receive_bytes_total`, `node_network_transmit_bytes_total` | Network traffic theo interface là bao nhiêu? |
| `loadavg` | Kernel load averages | `node_load1`, `node_load5`, `node_load15` | Hàng đợi runnable/uninterruptible đang cao không? |
| `uname`, `time` | Kernel identity, đồng hồ | `node_uname_info`, `node_time_seconds` | Host nào, clock có lệch? |
| `stat`, `vmstat` | Thống kê kernel | `node_boot_time_seconds` và các metric chuyên sâu | Host uptime, trạng thái kernel |

**Lưu ý phiên bản:** danh sách collectors mặc định, nhãn và metrics cụ thể thay đổi theo hệ điều hành, kernel và phiên bản Node Exporter. Các tên trong bảng là ví dụ Linux phổ biến; không kỳ vọng tất cả metric luôn xuất hiện trên mọi máy.

### Collector mặc định và collector tùy chọn

Nhiều collector được bật mặc định. Một số khác chỉ nên bật khi cần vì có thể:

- Đòi hỏi quyền truy cập bổ sung (ví dụ thông tin systemd hay kernel riêng).
- Tạo lượng series lớn do số thiết bị, mountpoint, interface hoặc đơn vị hệ thống cao.
- Làm thời gian scrape dài hơn.
- Phụ thuộc hệ điều hành/phân phối Linux.

Ví dụ collector **`systemd`** (nếu phiên bản và quyền cho phép) có thể xuất trạng thái các systemd units; collector **`textfile`** nhận các metric từ file do script bên ngoài tạo. Không bật tất cả collectors để “có nhiều metric hơn” khi chưa xác định câu hỏi vận hành và ngân sách cardinality.

Khám phá tùy chọn của binary:

```bash
./node_exporter --help
```

Đọc flags đúng theo phiên bản đang chạy, thay vì giả định mọi cờ có mặt ở tất cả bản phát hành.

## 3. Cài Node Exporter trên máy Linux

Đây là luồng thực hành tối giản trên Linux. Với môi trường production, dùng quy trình cài đặt do tổ chức kiểm soát, chọn release phù hợp kiến trúc CPU, xác thực checksum/signature nếu nhà phát hành cung cấp và chạy bằng user không đặc quyền.

### Bước 1 — Chuẩn bị binary

Tải bản phát hành chính thức phù hợp với hệ điều hành/kiến trúc từ [prometheus/node_exporter releases](https://github.com/prometheus/node_exporter/releases), giải nén và kiểm tra phiên bản. Các lệnh sau giả sử binary đã nằm tại thư mục hiện tại:

```bash
./node_exporter --version
./node_exporter --help
```

Không tự coi tên file hoặc tag `latest` là đủ để bảo đảm tính toàn vẹn của binary. Bài không cố định một số phiên bản vì mỗi môi trường có chính sách nâng cấp riêng.

### Bước 2 — Chạy thử trên loopback

```bash
./node_exporter --web.listen-address="127.0.0.1:9100"
```

Mở terminal khác:

```bash
curl -fsS http://127.0.0.1:9100/metrics | head -n 25
```

Nhìn thấy các dòng `# HELP`, `# TYPE` và các samples dạng `node_*` là dấu hiệu endpoint trả metrics. Lệnh kiểm tra chỉ chứng minh exporter **đang phản hồi**; vẫn cần kiểm tra Prometheus có scrape thành công và các collector có cung cấp dữ liệu đúng không.

Binding `127.0.0.1` chỉ cho kết nối từ cùng host/network namespace. Nếu Prometheus chạy ở máy khác, cần cấu hình địa chỉ lắng nghe và firewall/đường truyền **một cách có kiểm soát**. Không mở cổng 9100 công khai ra Internet: metrics host có thể để lộ thông tin về hạ tầng.

### Bước 3 — Chạy như một service

Một systemd unit **minh họa** cho binary đã được cài ở `/usr/local/bin/node_exporter`:

```ini
[Unit]
Description=Prometheus Node Exporter
After=network-online.target
Wants=network-online.target

[Service]
User=node_exporter
Group=node_exporter
Type=simple
ExecStart=/usr/local/bin/node_exporter --web.listen-address=127.0.0.1:9100
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
```

Trước khi áp dụng, **tạo user/group `node_exporter` không có quyền đăng nhập**, đặt quyền file phù hợp và lưu unit ở vị trí systemd quy định (ví dụ `/etc/systemd/system/node_exporter.service`). Sau đó:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now node_exporter
sudo systemctl status node_exporter
sudo journalctl -u node_exporter -n 50 --no-pager
```

Không dùng unit trên nguyên xi nếu Prometheus scrape từ host khác: địa chỉ `127.0.0.1` sẽ chặn kết nối từ xa. Trong production, cân nhắc bind tới **mạng quản trị** và áp dụng firewall/ACL, HTTPS và xác thực nếu phù hợp.

### Trường hợp Windows

**Node Exporter chủ yếu dành cho hệ điều hành Unix/Linux**. Để thu thập Windows host metrics, thường sử dụng **windows_exporter** với collectors/tên metric riêng, không chạy Node Exporter Linux trong Docker Desktop rồi mặc nhiên coi đó là metrics của Windows host. Các truy vấn `node_*` trong bài này tập trung vào Linux.

## 4. Cấu hình scrape trong Prometheus

Khi Node Exporter và Prometheus ở **cùng Linux host**:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: node
    metrics_path: /metrics
    static_configs:
      - targets:
          - "127.0.0.1:9100"
        labels:
          environment: lab
          role: worker
```

Đây là cấu hình `prometheus.yml` **khi server Prometheus cũng chạy trực tiếp trên host**. Nếu Prometheus chạy trong một container với mạng riêng, `127.0.0.1` sẽ là loopback **của container**, không phải host Node Exporter. Thay target bằng địa chỉ thực sự kết nối được từ nơi Prometheus chạy.

Nếu Node Exporter chạy trên nhiều máy:

```yaml
scrape_configs:
  - job_name: node
    scrape_interval: 15s
    static_configs:
      - targets:
          - "node-01.internal:9100"
          - "node-02.internal:9100"
          - "node-03.internal:9100"
        labels:
          environment: production
```

Khi scrape thành công, Prometheus bổ sung nhãn target `job="node"` và `instance` theo endpoint cuối cùng (nếu không tự ghi đè). Đó là những nhãn quan trọng để **phân biệt máy chủ**. Đừng đặt mọi target thành cùng một `instance`, vì series trùng danh tính có thể gây lỗi ingest và làm dữ liệu CPU/RAM lẫn nhau.

**Khi fleet thay đổi thường xuyên**, sử dụng file service discovery, DNS SD, Kubernetes SD hoặc cơ chế discovery phù hợp thay vì cập nhật list tĩnh thủ công. Target relabeling có thể thêm nhãn `cluster`, `role`, `environment`; kiểm soát số nhãn động để hạn chế series churn.

### Kiểm tra cấu hình và reload

```bash
promtool check config /etc/prometheus/prometheus.yml

# Nếu Prometheus chạy như tiến trình Linux và đã xác định đúng PID:
kill -HUP "$PROMETHEUS_PID"
```

Hoặc dùng HTTP `POST /-/reload` **chỉ khi** Prometheus đã khởi động với `--web.enable-lifecycle` và endpoint quản trị được bảo vệ. Chỉnh tệp cấu hình không tự động cập nhật target trong tiến trình đang chạy.

Xác minh trên Prometheus:

```promql
up{job="node"}
scrape_duration_seconds{job="node"}
scrape_samples_scraped{job="node"}
```

`up=1` cho biết **Prometheus scrape thành công**, nhưng không chứng minh tất cả collector đều thành công. `up=0` nghĩa là scrape target thất bại; nếu target đã bị loại khỏi discovery thì **có thể không tồn tại `up`**.

## 5. Node Exporter trong Docker: phải quan sát đúng host

Một container Linux thông thường nhìn thấy **filesystem, mạng và namespace** của container tùy cấu hình. Nếu chỉ chạy image Node Exporter mặc định trong Docker rồi scrape, một số metric có thể phản ánh **môi trường container** thay vì Linux host cần giám sát.

Trên **Docker Engine chạy trực tiếp trên Linux**, cách tiếp cận thường thấy là chia sẻ namespace và root filesystem của host theo ví dụ:

```yaml
services:
  node-exporter:
    image: prom/node-exporter:v1.9.1
    network_mode: host
    pid: host
    command:
      - "--path.rootfs=/host"
      - "--web.listen-address=127.0.0.1:9100"
    volumes:
      - "/:/host:ro,rslave"
    restart: unless-stopped
```

Các lựa chọn chính:

| Thiết lập | Mục đích |
| --- | --- |
| `network_mode: host` | Chạy trong network namespace host; cổng 9100 ở host network |
| `pid: host` | Cho phép truy cập host PID namespace khi cần quan sát tiến trình |
| `/:/host:ro,rslave` | Mount root filesystem host **chỉ đọc**, với mount propagation phù hợp |
| `--path.rootfs=/host` | Cho Node Exporter biết đường root filesystem host khi đọc các đường dẫn |
| `--web.listen-address=127.0.0.1:9100` | Không công bố metrics ra mọi interface trong lab một host |

**Đây là ví dụ Linux-host cụ thể**, không phải cấu hình portable giống nhau trên Docker Desktop cho Windows/macOS. Docker Desktop thường chạy container Linux trong một máy ảo; khi đó exporter có thể đo **Linux VM của Docker**, không phải CPU/RAM/disk thực tế của hệ điều hành host Windows/macOS. Với Kubernetes, cân nhắc cách DaemonSet mount host filesystem/namespace, security context và network policy theo chart/operator đã kiểm chứng.

### Cảnh báo quyền truy cập

Mount `/:/host:ro` dù chỉ đọc vẫn phơi bày nhiều đường dẫn và metadata nhạy cảm của host cho tiến trình container. Đánh giá rủi ro, hạn chế quyền container và bảo vệ endpoint. Không cấp `privileged: true` hoặc mount Docker socket chỉ vì muốn Node Exporter chạy; nếu một collector yêu cầu quyền riêng, chỉ bổ sung sau khi xác định nhu cầu.

Nếu muốn Prometheus scrape từ container trên cùng host Linux, có thể:

- Chạy Prometheus trong **host network namespace**, truy vấn `127.0.0.1:9100`; hoặc
- Giữ Prometheus ở bridge network, cung cấp đường kết nối đến host trên cổng nội bộ được phép, và điều chỉnh địa chỉ Node Exporter đang listen cho phù hợp.

Không dùng một target `localhost:9100` trong container Prometheus bridge rồi mong nó chỉ sang Node Exporter host network.

## 6. Hiểu nhãn và loại metric trước khi viết PromQL

Node Exporter có các nhãn hai nhóm:

1. **Target labels** do Prometheus gắn: `job`, `instance`, `environment`, `cluster`...
2. **Metric-specific labels** do collector xuất: `cpu`, `mode`, `device`, `mountpoint`, `fstype`, `operstate`... tùy metric.

Một số mẫu minh họa:

```text
node_cpu_seconds_total{cpu="0",mode="idle"} 45032.12
node_cpu_seconds_total{cpu="1",mode="system"} 2920.42
node_memory_MemAvailable_bytes 6543210496
node_filesystem_avail_bytes{device="/dev/sda1",fstype="ext4",mountpoint="/"} 52428800000
node_network_receive_bytes_total{device="eth0"} 872346120
```

Các ví dụ là **số liệu tích lũy hoặc tức thời tùy loại**:

| Nhóm | Loại Prometheus | Truy vấn điển hình |
| --- | --- | --- |
| `node_cpu_seconds_total` | **Counter** | `rate(...[5m])` để biết phần thời gian CPU/giây theo mode |
| `node_disk_read_bytes_total` | **Counter** | `rate(...[5m])` để tính bytes/s |
| `node_network_receive_bytes_total` | **Counter** | `rate(...[5m])` để tính bytes/s |
| `node_memory_MemAvailable_bytes` | **Gauge** | Dùng trực tiếp hoặc chia tổng RAM |
| `node_filesystem_avail_bytes` | **Gauge** | So với tổng dung lượng filesystem |
| `node_load1` | **Gauge** | Giá trị load trung bình 1 phút |
| `node_boot_time_seconds` | **Gauge** | Unix timestamp máy khởi động |

**Nguyên tắc:** Counter tăng tích lũy, có thể reset khi khởi động lại; hãy dùng `rate()`/`increase()` để đo thay đổi. Gauge có thể tăng/giảm tự nhiên, nên đọc trực tiếp hoặc dùng `*_over_time()` khi cần. Không chạy `rate()` trên dung lượng RAM hiện tại và gọi kết quả đó là “RAM đang dùng”.

## 7. CPU: phần thời gian không idle và giới hạn cách diễn giải

Metric cốt lõi:

```promql
node_cpu_seconds_total{job="node"}
```

Mỗi **logical CPU** có nhiều `mode` như `idle`, `user`, `system`, `iowait`, `irq`, `softirq`, `steal`... tùy OS/kernel. Với một CPU, `rate(node_cpu_seconds_total{mode="idle"}[5m])` xấp xỉ phần thời gian CPU ở trạng thái idle trong cửa sổ năm phút.

### Phần trăm thời gian không idle của mỗi máy

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Giải thích:

1. `rate(...[5m])` biến số giây idle tích lũy thành **giây idle trên giây** cho mỗi core.
2. `avg by(instance)` lấy trung bình phần thời gian idle trên các logical CPU của một host.
3. `1 - idle` cho phần **không idle**; nhân 100 thành phần trăm.

Ví dụ máy bốn logical CPU có idle rates lần lượt `0.2, 0.4, 0.6, 0.8`. Trung bình idle là `0.5`, nên phần không idle là **50%**. Không cộng bốn giá trị rồi coi đó là thang 0–100%; phép cộng có thể cho kết quả tính theo số core.

**Diễn giải cẩn trọng:** trên Linux, `iowait` là thời gian được kernel ghi nhận riêng với `idle`; phép tính `1 - idle` có thể bao gồm iowait và **không hoàn toàn bằng thời gian CPU thực sự chạy tác vụ hữu ích**. Khi cần phân tích bottleneck, xem riêng tỉ lệ `mode="iowait"`, `steal` và các mode khác, thay vì chỉ nhìn một chỉ số CPU%.

### Xem CPU theo mode

```promql
100 * avg by (instance, mode) (
  rate(node_cpu_seconds_total{job="node"}[5m])
)
```

Biểu đồ stack theo mode giúp biết CPU đang ở user/system/idle/iowait/steal. Tổng một số mode có thể chịu ảnh hưởng cách kernel ghi nhận, kiến trúc và nhãn mode có mặt; không giả định mọi máy có cùng tập mode.

### Số logical CPU và load

```promql
# Số CPU logical hiện được exporter công bố
count by (instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)

# Load 1 phút ở thời điểm hiện tại
node_load1{job="node"}
```

Linux load average **không phải phần trăm CPU**: nó bao gồm các tác vụ runnable và một số tác vụ đang chờ không ngắt được (ví dụ I/O). Có thể so sánh load với số logical CPU để nhận biết áp lực, nhưng đừng kết luận “load 4 nghĩa là CPU 400%” trên mọi máy.

### Khi nào cần cảnh báo CPU?

Một ngưỡng kiểu “không idle trên 90% trong 15 phút” là điểm khởi đầu dễ hiểu, nhưng không đủ để chẩn đoán. Kiểm tra **thời gian kéo dài**, iowait/steal, tải ứng dụng, saturation và CPU quotas nếu chạy container. Node Exporter quan sát host, **không tự đo CPU usage per-container** một cách đầy đủ; cần số liệu cgroup/cAdvisor/kubelet hoặc exporter thích hợp nếu muốn tách workload container.

## 8. RAM: phân biệt free, available và cache

Trên Linux, `node_memory_MemFree_bytes` chỉ là RAM hiện chưa dùng; kernel có thể dùng RAM làm page cache và bộ nhớ đệm, giải phóng khi ứng dụng cần. Vì vậy, **dùng `MemAvailable` sẽ hữu ích hơn `MemFree` để ước lượng RAM còn có thể cấp cho ứng dụng mà không cần swap**.

```promql
node_memory_MemTotal_bytes{job="node"}
node_memory_MemAvailable_bytes{job="node"}
node_memory_MemFree_bytes{job="node"}
```

### Tỉ lệ RAM không còn available

```promql
100 * (
  1 -
  node_memory_MemAvailable_bytes{job="node"}
  /
  node_memory_MemTotal_bytes{job="node"}
)
```

Kết quả trả về theo từng `instance` nếu hai metric có cùng bộ nhãn. Đây là **tỉ lệ RAM không sẵn sàng theo ước lượng kernel**, không hoàn toàn đồng nghĩa bộ nhớ resident của một tiến trình hay tổng RAM “đã dùng” theo cách của mọi công cụ.

### Swap: đừng bỏ qua nếu hệ thống đang thiếu RAM

```promql
node_memory_SwapTotal_bytes{job="node"}
-
node_memory_SwapFree_bytes{job="node"}
```

Truy vấn cho số byte swap đang dùng; nếu không cấu hình swap, tổng có thể bằng 0. Không dùng phép chia `SwapFree/SwapTotal` nếu mẫu số bằng 0 mà không có điều kiện bảo vệ. Muốn biết **swap activity** nên kết hợp các metric VMstat tương ứng nếu collector/OS cung cấp, không chỉ nhìn tổng swap đang sử dụng.

### Phân biệt host RAM với container RAM

Máy Linux có 64 GiB RAM, container có limit 2 GiB có thể bị OOM trong khi `MemAvailable` của **host** vẫn rất cao. Node Exporter nhìn thấy tổng quan host, nên **không thay thế metric memory limit/working set của container**. Nếu theo dõi Kubernetes, dùng thêm kubelet/cAdvisor hoặc stack metrics tương ứng.

## 9. Filesystem: dung lượng khả dụng, read-only và mountpoint

Node Exporter cung cấp các gauge phổ biến:

- `node_filesystem_size_bytes`: dung lượng filesystem.
- `node_filesystem_avail_bytes`: dung lượng **khả dụng cho user không đặc quyền**.
- `node_filesystem_free_bytes`: dung lượng trống theo filesystem, có thể bao gồm block dành riêng.
- `node_filesystem_readonly`: trạng thái chỉ-đọc, khi có giá trị 1.

### Dung lượng còn dưới 10% theo filesystem

```promql
100 *
node_filesystem_avail_bytes{
  job="node",
  fstype!~"tmpfs|overlay|squashfs",
  mountpoint!~"/(proc|sys|dev)($|/.*)"
}
/
node_filesystem_size_bytes{
  job="node",
  fstype!~"tmpfs|overlay|squashfs",
  mountpoint!~"/(proc|sys|dev)($|/.*)"
}
```

Biểu thức này trả **phần trăm còn khả dụng**, không phải phần trăm đã sử dụng. Lọc filesystem tạm/ảo giúp dashboard bớt nhiễu, nhưng **filter phải được điều chỉnh theo thiết kế mountpoint thực tế**; nếu ứng dụng lưu dữ liệu trên một mount bị lọc, dashboard có thể bỏ sót rủi ro.

Để kiểm tra ngưỡng dưới 10%:

```promql
(
  node_filesystem_avail_bytes{job="node",fstype!~"tmpfs|overlay|squashfs"}
  /
  node_filesystem_size_bytes{job="node",fstype!~"tmpfs|overlay|squashfs"}
) < 0.10
```

Các labels `device`, `mountpoint`, `fstype` cần được giữ khi muốn cảnh báo **đúng filesystem**. Để tránh chia cho 0 và cảnh báo các hệ thống mount không mong muốn, thêm điều kiện dung lượng và filter thích hợp trong rules production.

### Filesystem readonly

```promql
node_filesystem_readonly{job="node",fstype!~"tmpfs|overlay|squashfs"} == 1
```

Một filesystem **chuyển read-only** có thể làm ứng dụng lỗi ghi dù vẫn còn dung lượng. Vì vậy cảnh báo dung lượng trống và readonly nên là hai tín hiệu riêng. Khi thay mountpoint, labelset có thể đổi, sinh series mới trong TSDB.

### Dung lượng không phải disk I/O

`node_filesystem_*` mô tả filesystem/mountpoint; `node_disk_*` mô tả **block device** và counter I/O. Một mount có thể nằm trên LVM, RAID, filesystem mạng hoặc thiết bị ảo; tên `device` trong hai nhóm metric không nhất thiết ánh xạ một-một. Đừng lấy dung lượng của mount A để chia counter bytes read của một thiết bị B rồi kết luận throughput hay latency của mount.

## 10. Disk I/O: bytes/s, số thao tác và busy time

Với collector diskstats trên Linux, các metric phổ biến:

```promql
node_disk_read_bytes_total{job="node"}
node_disk_written_bytes_total{job="node"}
node_disk_reads_completed_total{job="node"}
node_disk_writes_completed_total{job="node"}
node_disk_io_time_seconds_total{job="node"}
```

### Đọc/ghi bao nhiêu byte mỗi giây?

```promql
# Đọc bytes/s theo instance, device
rate(node_disk_read_bytes_total{job="node"}[5m])

# Ghi bytes/s theo instance, device
rate(node_disk_written_bytes_total{job="node"}[5m])

# Số thao tác đọc/s (IOPS đọc)
rate(node_disk_reads_completed_total{job="node"}[5m])
```

Không dùng giá trị `node_disk_read_bytes_total` trực tiếp làm tốc độ: nó là **Counter tích lũy**. `rate()` xử lý các reset mà Prometheus quan sát được; không lấy hiệu giữa hai giá trị bằng tay rồi bỏ qua restart.

### Busy time và latency

```promql
# Giây disk I/O time trên mỗi giây quan sát
rate(node_disk_io_time_seconds_total{job="node"}[5m])

# Thời gian đọc trung bình trên mỗi thao tác (giây/read),
# chỉ diễn giải khi có thao tác đọc trong cửa sổ.
rate(node_disk_read_time_seconds_total{job="node"}[5m])
/
rate(node_disk_reads_completed_total{job="node"}[5m])
```

Các counter `io_time` và `read_time` phản ánh cách kernel/device driver ghi nhận I/O. Trên SSD/NVMe hiện đại có I/O song song, không suy trực tiếp từ `rate(node_disk_io_time_seconds_total)` rằng “thiết bị đang sử dụng đúng X% công suất”. Để chẩn đoán bottleneck, kết hợp throughput, IOPS, thời gian I/O, queue, độ trễ ứng dụng và metric của storage backend.

**Chú ý device labels:** `sda`, `nvme0n1`, `dm-0`, `loop0` hoặc thiết bị ảo khác có đặc điểm riêng; một lần I/O có thể được tính ở nhiều tầng (physical disk và device mapper). Đừng cộng tất cả thiết bị rồi coi đó là byte thực sự ghi xuống ổ vật lý.

## 11. Network: throughput, errors và interface động

Node Exporter thường công bố Counter theo nhãn `device`:

```promql
node_network_receive_bytes_total{job="node"}
node_network_transmit_bytes_total{job="node"}
node_network_receive_errs_total{job="node"}
node_network_transmit_errs_total{job="node"}
node_network_receive_drop_total{job="node"}
node_network_transmit_drop_total{job="node"}
```

### Bytes/s và bit/s

```promql
# Băng thông nhận theo interface, đơn vị bytes/s
rate(node_network_receive_bytes_total{job="node",device!="lo"}[5m])

# Bit/s phát theo interface (1 byte = 8 bit)
8 * rate(node_network_transmit_bytes_total{job="node",device!="lo"}[5m])

# Số packet lỗi nhận/s
rate(node_network_receive_errs_total{job="node",device!="lo"}[5m])
```

`device!="lo"` chỉ bỏ loopback, **không loại tự động interface veth, bridge Docker, tunnel, VLAN hoặc các thiết bị ảo**. Tùy mục tiêu, bạn có thể chọn một nhóm interface ổn định bằng regex, hoặc theo dõi từng loại riêng để tránh tính trùng lưu lượng qua nhiều tầng mạng.

### Phân biệt bandwidth với traffic và saturation

`rate(node_network_receive_bytes_total)` cho **traffic đang quan sát**, không nói trực tiếp link đã đạt 100% công suất. Để ước tính saturation, cần tốc độ link, duplex, lỗi/drop, queueing và thông tin NIC thích hợp; không giả định mọi interface đều là 1 Gbps.

Interface mới hoặc đổi tên sau khi restart máy/container có thể làm tập nhãn `device` thay đổi, tạo series mới và làm dashboard lọc theo tên cũ trả rỗng.

## 12. Load, uptime, kernel và độ lệch đồng hồ

### Load average

```promql
node_load1{job="node"}
node_load5{job="node"}
node_load15{job="node"}
```

Load average phản ánh **mức số tác vụ đòi CPU/chờ không ngắt được trung bình trong 1/5/15 phút**, không phải một Counter hoặc một phần trăm. Để định tính áp lực, so sánh với số logical CPUs và kiểm tra CPU modes/I/O. Trong máy có cgroup quotas, so sánh đơn thuần với số CPU vật lý có thể đánh lừa.

### Uptime và boot time

```promql
# Thời gian chạy của host, đơn vị giây
time() - node_boot_time_seconds{job="node"}

# Thông tin kernel/kiến trúc dạng nhãn
node_uname_info{job="node"}
```

`node_boot_time_seconds` là timestamp Unix khi host khởi động. Trên container Node Exporter, cần xác minh nó đang đọc **host đúng nghĩa**. Dùng `time() - node_boot_time_seconds` để biết thời gian uptime ước tính tại thời điểm truy vấn; không dùng `rate()` cho timestamp.

### Clock skew

```promql
time() - node_time_seconds{job="node"}
```

Biểu thức có thể dùng như tín hiệu **chênh lệch giữa thời gian đánh giá trên Prometheus và đồng hồ host exporter**, nhưng còn ảnh hưởng độ trễ scrape, độ mới của sample và chu kỳ lấy mẫu. Không coi nó là phép đo đồng bộ thời gian chính xác tuyệt đối; khi cần NTP monitoring chuyên sâu, dùng nguồn đo chuyên dụng.

## 13. Phân biệt ba lớp sức khỏe: target, exporter và collector

Khi dashboard Node Exporter trống, tránh mặc định “CPU bằng 0”.

| Tín hiệu | Ý nghĩa chính | Nếu lỗi nên kiểm tra |
| --- | --- | --- |
| `up{job="node"}` | Prometheus có scrape target được hay không | DNS, network, cổng 9100, TLS, timeout, HTTP format |
| `node_exporter_build_info` | Exporter trả metadata build/version | Có đúng binary/exporter đang chạy không? |
| `node_scrape_collector_success{collector="filesystem"}` | Collector cụ thể có thu thập thành công ở lần chạy gần nhất không | Quyền đọc, kernel API, mountpoint, lỗi collector |
| `node_scrape_collector_duration_seconds` | Collector mất bao lâu để thu thập dữ liệu | Collector chậm/timeout, disk/mount/network filesystem |
| `scrape_samples_scraped` | Số samples Prometheus đã nhận từ target | Tăng cardinality, exporter thêm metric, dữ liệu biến mất |

**`up=1` không chứng minh từng collector thành công**. Exporter có thể trả HTTP response hợp lệ nhưng một collector gặp lỗi và bỏ qua metrics của nhóm đó. Nếu một collector không được bật, có thể **không tồn tại series thành công của collector đó**; không suy `absent` thành `success=0` nếu chưa xác định danh sách collector kỳ vọng.

### Truy vấn kiểm tra

```promql
up{job="node"} == 0

node_scrape_collector_success{job="node"} == 0

topk(5,
  node_scrape_collector_duration_seconds{job="node"}
)
```

`topk(5, ...)` ở ví dụ trả 5 series collector có thời lượng cao nhất trong tập được chọn. Đừng nhầm thời lượng collector với tổng `scrape_duration_seconds` của Prometheus; thời gian xử lý HTTP, scheduling và network còn ảnh hưởng.

### Nếu target biến mất khỏi discovery

Target `up=0` và **không có series `up`** là hai trạng thái khác nhau. Khi target bị bỏ khỏi discovery/relabeling, không còn series `up` mới cho target đó. Hãy đối chiếu số target kỳ vọng, không chỉ tạo alert `up == 0`.

## 14. Alerting rules: ví dụ cho Linux node

Ngưỡng dưới đây là **mẫu học tập**, phải điều chỉnh theo phần cứng, workload, độ dự trữ và thời gian phản ứng của đội vận hành. Rule được nạp bằng `rule_files` của Prometheus; nếu cần gửi cảnh báo, phải có cấu hình Alertmanager.

```yaml
groups:
  - name: node-host-health
    interval: 30s
    rules:
      - alert: NodeExporterScrapeFailed
        expr: up{job="node"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Không scrape được Node Exporter {{ $labels.instance }}"

      - alert: NodeCollectorFailed
        expr: node_scrape_collector_success{job="node"} == 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Collector {{ $labels.collector }} lỗi trên {{ $labels.instance }}"

      - alert: NodeCpuNonIdleHigh
        expr: |
          100 * (
            1 - avg by (instance) (
              rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
            )
          ) > 90
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "CPU non-idle cao trên {{ $labels.instance }}"

      - alert: NodeMemoryAvailableLow
        expr: |
          (
            node_memory_MemAvailable_bytes{job="node"}
            /
            node_memory_MemTotal_bytes{job="node"}
          ) < 0.10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "RAM khả dụng dưới 10% trên {{ $labels.instance }}"

      - alert: NodeFilesystemAvailableLow
        expr: |
          (
            node_filesystem_avail_bytes{job="node",fstype!~"tmpfs|overlay|squashfs"}
            /
            node_filesystem_size_bytes{job="node",fstype!~"tmpfs|overlay|squashfs"}
          ) < 0.10
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Filesystem {{ $labels.mountpoint }} gần đầy trên {{ $labels.instance }}"
```

### Những giới hạn của rules mẫu

- Nếu có nhiều Prometheus scrape cùng Node Exporter hoặc dùng các `job` khác nhau, phải chọn nhãn sao cho **không trộn nguồn** khi aggregation.
- Filesystem alert cần lọc mountpoint phù hợp, tránh filesystem `size=0`, và nên kiểm tra thêm `node_filesystem_readonly`.
- CPU non-idle cao không nhất thiết là CPU bottleneck; kiểm tra iowait/steal/load.
- Nếu `up` vắng mặt vì thiếu target, alert `up == 0` không tự phát hiện; bổ sung kiểm tra target count dựa vào expected inventory.
- `for` làm alert đợi điều kiện duy trì đủ lâu; nó không thay việc xác minh data source.
- Trong hệ thống ít RAM, ngưỡng 10% có thể quá chặt hoặc quá lỏng; kết hợp OOM, reclaim/swap và workload thực tế.

### Recording rules cho dashboard đông người xem

```yaml
groups:
  - name: node-derived-metrics
    rules:
      - record: instance:node_cpu_non_idle:ratio5m
        expr: |
          1 - avg by (instance) (
            rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
          )

      - record: instance:node_memory_available:ratio
        expr: |
          node_memory_MemAvailable_bytes{job="node"}
          /
          node_memory_MemTotal_bytes{job="node"}
```

Recording rules giúp tính trước các phép tổng hợp được sử dụng nhiều lần, nhưng tạo **series mới**, không làm biến mất series gốc. Nếu có nhiều cluster trùng tên `instance`, hãy giữ thêm `cluster` hoặc khóa phân biệt thích hợp trong `by(...)` để tránh gộp nhầm các máy.

## 15. Tích hợp Grafana và tổ chức dashboard

Đối với Prometheus có URL `http://prometheus:9090` trong cùng mạng Compose, Grafana có thể cấu hình **Prometheus data source** trỏ đến URL đó. Nếu Grafana chạy trên host còn Prometheus publish ở loopback, dùng URL host phù hợp. URL chính xác phụ thuộc **nơi Grafana đang chạy**, không phải nơi trình duyệt người vận hành mở.

Một dashboard Linux host nên có các panel:

| Panel | Nguồn PromQL | Cách diễn giải |
| --- | --- | --- |
| Host scrape status | `up{job="node"}` | 1 = scrape được, 0 = scrape lỗi |
| CPU non-idle (%) | `100*(1-avg by(instance)(rate(node_cpu_seconds_total{mode="idle",job="node"}[5m])))` | Phần thời gian không idle theo host |
| CPU modes | `100*avg by(instance,mode)(rate(node_cpu_seconds_total{job="node"}[5m]))` | Tách idle/user/system/iowait/steal |
| RAM available (%) | `100*node_memory_MemAvailable_bytes{job="node"}/node_memory_MemTotal_bytes{job="node"}` | RAM kernel ước lượng còn khả dụng |
| Filesystem available (%) | `100*node_filesystem_avail_bytes{job="node"}/node_filesystem_size_bytes{job="node"}` | Lọc filesystem ảo và size 0 |
| Disk read/write (B/s) | `rate(node_disk_*_bytes_total{job="node"}[5m])` | Tách read và write; không cộng device mapper lẫn physical |
| Network RX/TX (B/s) | `rate(node_network_*_bytes_total{job="node"}[5m])` | Nhóm interface có ý nghĩa |
| Collector health | `node_scrape_collector_success{job="node"}` | Phân biệt lỗi collector với lỗi scrape |

**Không dùng `rate(node_memory_MemAvailable_bytes[5m])` làm “RAM usage %”**: đó là Gauge. **Không dùng Counter tích lũy `node_network_receive_bytes_total` làm lưu lượng hiện tại**: dùng `rate()`. Với các biểu đồ có nhiều series, tạo biến `instance`/`cluster` để chọn host và giới hạn số series tải lên dashboard.

Các dashboard Node Exporter do cộng đồng cung cấp có thể giúp bắt đầu nhanh, nhưng cần kiểm tra **PromQL có khớp phiên bản exporter, tên `job` và hệ điều hành thực tế**. Dashboard import xong chưa đồng nghĩa SLI hay alert đã phù hợp với tổ chức.

## 16. Cardinality, hiệu năng scrape và giảm nhiễu

Node Exporter thường có số series tương đối dễ dự đoán, nhưng nhãn theo thiết bị và mountpoint có thể nhân lên nhanh:

```text
Một host giả định:
  8 logical CPU × 10 CPU modes   = 80 series cho node_cpu_seconds_total
  6 interfaces × nhiều metric   = nhiều series network
  12 block devices × nhiều metric = nhiều series diskstats
  15 filesystem mounts × 4 metric = 60 series filesystem chỉ tính 4 metric
```

Nếu fleet có 1.000 máy, hệ số theo `instance` nhân với hàng trăm hoặc hàng nghìn series/host. Khi bật thêm collector systemd, một host có hàng trăm unit có thể sinh nhiều tổ hợp trạng thái; khi dùng textfile collector, tên/nhãn tùy ý từ script cũng có thể làm tăng mạnh cardinality.

### Chiến lược thực tế

1. **Chỉ bật collectors phục vụ câu hỏi vận hành.** Xem danh sách collector và flags của phiên bản đang chạy.
2. **Loại mountpoint và device ảo phù hợp với host**, nhưng không vô tình loại các volume lưu dữ liệu ứng dụng.
3. **Giữ nhãn `instance`/`cluster` ổn định và duy nhất**, hạn chế nhãn rollout/pod UID hoặc metadata thay đổi liên tục.
4. Dùng `metric_relabel_configs` nếu cần bỏ series không dùng **trước khi ghi TSDB**, nhưng lưu ý exporter vẫn tạo và Prometheus vẫn nhận dữ liệu HTTP.
5. Theo dõi `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, `scrape_duration_seconds` và `prometheus_tsdb_head_series` trước/sau thay đổi.

Ví dụ chỉ **giữ các metric cần thiết để học**, không phải cấu hình mặc định khuyến nghị cho production:

```yaml
scrape_configs:
  - job_name: node-lab
    static_configs:
      - targets: ["node-01.internal:9100"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "(node_cpu_seconds_total|node_memory_.*|node_filesystem_.*|node_network_.*)"
        action: keep
```

Lọc này giảm số sample được lưu local, **không giảm byte HTTP mà Node Exporter đã gửi**. Nó có thể bỏ các metric `node_exporter_build_info`, `node_scrape_collector_success` và diskstats khỏi TSDB; vì thế **không dùng nguyên mẫu để xây giám sát vận hành đầy đủ**.

## 17. Chẩn đoán lỗi Node Exporter theo luồng

```mermaid
flowchart TD
    A["Dashboard node_* trống"] --> B{"Target xuất hiện trong Prometheus?"}
    B -->|Không| C["Kiểm tra discovery / relabeling / target inventory"]
    B -->|Có| D{"up == 1?"}
    D -->|Không| E["Kiểm tra DNS, firewall, TCP :9100,<br/>/metrics, timeout, TLS, logs"]
    D -->|Có| F{"Metric cần dùng xuất hiện?"}
    F -->|Không| G["Kiểm tra collector, OS/kernel,<br/>metric relabeling và tên metric"]
    F -->|Có| H["Kiểm tra selector job/instance,<br/>cửa sổ rate và Grafana data source"]
```

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `curl :9100/metrics` thất bại | Exporter chưa chạy/bind loopback, firewall, port khác | `systemctl status`, log, thử từ đúng host/network |
| `up{job="node"}=0` | Prometheus không scrape được hoặc response lỗi | Trang Targets, `lastError`, DNS, timeout, TLS |
| Có `up=1` nhưng thiếu metric RAM | Collector không hoạt động/OS không hỗ trợ hoặc filter drop | `node_scrape_collector_success`, `/metrics` nguồn, metric relabeling |
| CPU luôn gần 100% nhưng hệ thống bình thường | Diễn giải `1-idle` và iowait chưa đúng | Xem CPU theo mode; đối chiếu công cụ OS |
| RAM “đã dùng” rất cao ngay sau khởi động | Dùng `MemFree` thay vì `MemAvailable`, có page cache | So sánh MemAvailable, cache và swap |
| Dashboard báo đĩa đầy trên overlay/tmpfs | Mountpoint ảo chưa được lọc | Xem `fstype`, `mountpoint`, đối chiếu mount thực |
| Network throughput gấp đôi | Cộng cả physical và bridge/veth | Chọn interface theo vai trò |
| Node Exporter trong Docker Desktop hiển thị Linux VM | Quan sát namespace của VM thay Windows/macOS | Dùng exporter cho OS host phù hợp |
| Collector timeout, scrape chậm | Filesystem mạng treo, nhiều mountpoints, collector nặng | `node_scrape_collector_duration_seconds`, log, `scrape_duration_seconds` |
| Query `rate()` rỗng sau restart | Chưa đủ hai mẫu trong cửa sổ, nhãn đổi | Kiểm tra selector instant và khoảng `[5m]` |
| `up` không có kết quả | Không còn target hoặc selector sai | Service Discovery, status targets, expected inventory |

### Kiểm tra endpoint một cách có hệ thống

```bash
# Chạy từ host có quyền kết nối đến Node Exporter.
curl -fsS http://node-01.internal:9100/metrics | grep '^node_cpu_seconds_total' | head
curl -fsS http://node-01.internal:9100/metrics | grep '^node_memory_MemAvailable_bytes'
```

Nếu endpoint nguồn trả đủ dữ liệu nhưng Prometheus không thấy, kiểm tra `scrape_configs`, `metric_relabel_configs`, dữ liệu ở API targets, nhãn query và trạng thái TSDB. Nếu endpoint nguồn cũng thiếu metric, tập trung vào **exporter, collector, OS** và quyền truy cập.

## 18. Bài tập thực hành và đáp án

### Bài tập A — CPU trung bình trên hai core

Máy có hai core, `rate(idle[5m])` tương ứng `0.2` và `0.6`. Tính phần trăm không idle.

**Đáp án:** idle trung bình `(0.2+0.6)/2=0.4`, nên không idle là `(1-0.4)*100=60%`. Đây là phần thời gian **không idle**, không tự khẳng định có 60% thời gian chạy tác vụ hữu ích nếu iowait đáng kể.

### Bài tập B — RAM hiện tại

Host có `MemTotal=16 GiB` và `MemAvailable=4 GiB`. Tỉ lệ không available là bao nhiêu?

**Đáp án:** `100*(1-4/16)=75%`. Không được dùng `rate(MemAvailable[5m])` làm % RAM dùng.

### Bài tập C — Filesystem hai mountpoint

Host có `/` và `/var/lib/data`. `/` còn 20%, `/var/lib/data` còn 5%. Vì sao chỉ nhìn tổng dung lượng host có thể bỏ sót sự cố?

**Đáp án:** Hai filesystem/mountpoint có thể nằm trên các volume khác nhau. Cần truy vấn giữ `mountpoint` và `device`; volume dữ liệu 5% có thể gây lỗi ghi dù `/` còn nhiều chỗ.

### Bài tập D — Container không phải host

Node Exporter trong Docker Desktop hiển thị Linux kernel và filesystem của VM trong khi bạn dùng Windows.

**Đáp án:** Đây là hệ quả môi trường container Linux chạy trong VM. Để đo Windows host, dùng windows_exporter hoặc hệ thống instrumentation tương ứng, không coi số liệu Linux VM là số liệu đầy đủ của Windows.

### Bài tập E — Collector lỗi nhưng `up=1`

Prometheus scrape exporter thành công, nhưng `node_scrape_collector_success{collector="filesystem"}=0`.

**Đáp án:** Scrape HTTP thành công **không đồng nghĩa collector thành công**. Kiểm tra log Node Exporter, quyền đọc/đường mount và thời gian collector; dashboard filesystem có thể thiếu hoặc không cập nhật mẫu như kỳ vọng.

### Bài tập F — Chọn tín hiệu cho SLO API

API p95 latency tăng; CPU non-idle mới 35%, RAM available 50%, nhưng disk I/O time tăng và node load cao. Kết luận có phải CPU bottleneck không?

**Đáp án:** Chưa đủ cơ sở. Node load có thể tăng do tác vụ chờ I/O. Kết hợp latency metric từ ứng dụng, diskstats, iowait, storage backend, logs/traces và kiểm tra storage queue trước khi xác định nguyên nhân.

## 19. Checklist đưa Node Exporter vào production

1. Đã xác định **đúng host/OS** cần quan sát, không nhầm Linux VM của Docker Desktop với Windows/macOS host?
2. Endpoint `/metrics` chạy bằng quyền phù hợp và có chính sách hạn chế truy cập cổng 9100?
3. `job`, `instance`, `environment`, `cluster` phân biệt duy nhất từng nguồn metrics?
4. Đã cấu hình service discovery và kiểm tra số Node Exporter targets kỳ vọng?
5. `up` và các metric collector health được giám sát riêng, không coi thiếu dữ liệu thành 0?
6. Đã dùng `rate()` cho Counters CPU/disk/network, còn Gauge RAM/filesystem được đọc theo đúng ngữ nghĩa?
7. Đã tách CPU idle/iowait/steal, hiểu load average khác CPU%?
8. Đã dùng `MemAvailable` thay vì chỉ nhìn `MemFree`, đồng thời kiểm tra swap/OOM khi cần?
9. Đã lọc đúng mounts ảo và theo dõi riêng các filesystem dữ liệu ứng dụng?
10. Đã kiểm tra block devices và network interfaces để tránh đếm trùng qua các tầng ảo hóa?
11. Nếu chạy container, đã kiểm tra host mounts/namespaces và nguyên tắc quyền tối thiểu?
12. Đã đánh giá collector tùy chọn, cardinality, thời gian scrape và series churn?
13. Đã có Grafana panels và alert thresholds được hiệu chỉnh theo máy chủ/workload thực tế?
14. Đã thử các sự cố giả lập: exporter down, collector lỗi, filesystem gần đầy, node restart, scrape delay?
15. Đã phân biệt nguyên nhân từ **host**, **container**, **ứng dụng**, **mạng** và **storage ngoài** khi điều tra SLO?

**Tổng kết:** Node Exporter tạo lớp quan sát **máy chủ** quan trọng trong hệ thống Prometheus. Kết hợp đúng **Counter/Gauge**, chu kỳ scrape, nhãn `instance`, các collector cần thiết và PromQL sẽ giúp phân biệt “CPU quá tải”, “RAM thiếu”, “filesystem đầy”, “disk/network nghẽn” với “Prometheus không thu thập được dữ liệu”. Node Exporter là **một lớp của observability**, hiệu quả nhất khi được đối chiếu với metrics ứng dụng, logs, traces và ngữ cảnh hạ tầng.

### Tài liệu tham khảo chính thức

- [Prometheus Node Exporter – Repository, collectors và hướng dẫn chạy](https://github.com/prometheus/node_exporter)
- [Prometheus Node Exporter – Releases](https://github.com/prometheus/node_exporter/releases)
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Configuration: scrape và relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Storage and cardinality](https://prometheus.io/docs/prometheus/latest/storage/)
