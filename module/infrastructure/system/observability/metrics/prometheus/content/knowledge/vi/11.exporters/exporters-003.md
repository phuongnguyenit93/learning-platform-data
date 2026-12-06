# cAdvisor cho tài nguyên container và giới hạn quan sát của môi trường chạy

## 1. Mục tiêu: hiểu container tiêu thụ tài nguyên gì và cAdvisor có thể nhìn thấy gì

Trong chương **Exporter** của module **OBSERVABILITY_METRICS_PROMETHEUS**, một ứng dụng container có thể bị chậm vì CPU throttling, tăng bộ nhớ, tắc I/O hoặc lưu lượng mạng bất thường. Prometheus không tự đọc trực tiếp cgroup của từng container; nó thu thập số liệu từ một endpoint cung cấp metrics. **cAdvisor (Container Advisor)** là thành phần theo dõi tài nguyên và đặc tính vận hành container, có thể xuất số liệu theo định dạng Prometheus tại `/metrics`.

Tuy nhiên, một biểu đồ CPU hoặc memory lấy từ cAdvisor **không phải bản mô tả đầy đủ trạng thái ứng dụng**. Những gì quan sát được phụ thuộc Linux kernel, cgroups, container runtime, namespace, quyền truy cập host, cấu hình exporter, phiên bản cAdvisor và cách triển khai Kubernetes. Đặc biệt, các nhãn/metric khi chạy cAdvisor độc lập trên Docker có thể khác những gì kubelet công bố qua `/metrics/cadvisor`.

**Nguyên tắc của bài:** đọc cAdvisor theo hai lớp: **(1) phép đo tài nguyên container** và **(2) phạm vi/giới hạn quan sát của môi trường chạy**. Không coi một metric bị thiếu là giá trị bằng không, và không suy luận “container hết CPU” chỉ vì một biểu thức phần trăm không được chuẩn hóa.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của cAdvisor giữa container runtime, cgroups, Prometheus, PromQL, Grafana và alerting.
2. Phân biệt CPU time, CPU cores, CPU quota, CPU throttling, memory usage, working set, network và filesystem I/O.
3. Dựng lab Linux/Docker Compose để scrape cAdvisor qua Prometheus, xác minh quyền/mount và metric thực sự xuất hiện.
4. Viết PromQL cơ bản không cộng trùng cgroups cha/con hoặc gom lẫn container khác nhau.
5. Nhận diện sự khác biệt Docker, Docker Desktop, rootless, containerd/CRI-O, cgroup v1/v2 và Kubernetes.
6. Thiết kế dashboard, cảnh báo, kiểm soát cardinality và runbook khi một metric không xuất hiện hoặc bị gắn nhãn không như mong đợi.

## 2. cAdvisor ở vị trí nào trong hệ thống observability?

```mermaid
flowchart LR
    K["Linux kernel<br/>cgroups, /proc, /sys"] --> C["cAdvisor<br/>thu thập thống kê"]
    R["Container runtime<br/>Docker / containerd / CRI-O"] --> C
    C -->|"HTTP /metrics"| P["Prometheus<br/>scrape + TSDB"]
    P --> Q["PromQL + recording/alerting rules"]
    Q --> G["Grafana / Alertmanager"]
    A["Ứng dụng<br/>request, errors, latency"] -->|"application exporter /metrics"| P
    N["Host OS / node exporter"] -->|"host metrics"| P
```

cAdvisor lấy thống kê từ các cơ chế cô lập tài nguyên, thông tin container và các nguồn mà tiến trình được cấp phép truy cập. Prometheus scrape cAdvisor định kỳ rồi lưu mẫu theo **tên metric + nhãn**, tạo time series cho truy vấn và cảnh báo.

### Đừng nhầm ba nguồn metrics

| Nguồn | Trả lời tốt câu hỏi nào? | Không tự trả lời |
| --- | --- | --- |
| **cAdvisor** | Container đang tiêu tốn bao nhiêu CPU time, memory, network bytes, filesystem I/O? | Request lỗi vì sao, giao dịch có thành công, latency p95 của API là bao nhiêu |
| **node_exporter** | Host có bao nhiêu bộ nhớ, CPU, đĩa, file descriptors, network interfaces? | Mọi chi phí tài nguyên của từng container một cách chính xác |
| **Application instrumentation / exporter** | `http_requests_total`, `http_request_duration_seconds`, business errors, queue depth | Mọi giới hạn và thống kê kernel của container |

Kết luận vận hành thường cần **kết hợp**: cAdvisor cho bằng chứng nghẽn tài nguyên, node metrics cho tình trạng máy và application metrics cho ảnh hưởng đến người dùng. Một container có CPU cao chưa chắc gây lỗi; một dịch vụ có 5xx cao chưa chắc đang thiếu CPU.

### Exporter độc lập và tích hợp qua kubelet

- **cAdvisor độc lập**: chạy một tiến trình/container trên host và xuất `http://HOST:8080/metrics` theo cấu hình mặc định thông dụng. Quyền truy cập và các mounts quyết định cAdvisor nhìn thấy container nào.
- **Kubelet**: trên Kubernetes, kubelet công bố nhiều metrics container/pod qua endpoint `/metrics/cadvisor`. Tên endpoint này **không bảo đảm** dữ liệu container luôn do chính tiến trình cAdvisor thu thập ở mọi phiên bản/runtime: một số cấu hình Kubernetes có thể lấy thống kê Pod/Container từ **CRI** nhưng vẫn giữ endpoint và tên metric tương ứng. Phải kiểm tra provider và khả năng hỗ trợ của cụm thực tế.

Không triển khai thêm một bản cAdvisor trên mọi Pod nếu cụm đã có đường thu thập phù hợp và chưa đánh giá chi phí, tính trùng lặp và quyền truy cập.

## 3. Cơ sở đo đạc: container, cgroup, namespace và nguồn số liệu

Trên Linux, container không phải máy ảo độc lập theo nghĩa có kernel riêng. Nó dùng các **Linux namespaces** để cô lập góc nhìn một số tài nguyên và **control groups (cgroups)** để đo, giới hạn và điều phối sử dụng CPU, bộ nhớ, I/O cùng các tài nguyên khác. cAdvisor cần nhìn được các nguồn này và đối chiếu với metadata của runtime.

### Những tầng cần phân biệt

1. **Process/application**: code gây ra CPU time, allocation, network I/O, ghi file.
2. **Container**: đơn vị triển khai do Docker hoặc runtime quản lý; có tên, ID, image và cgroup liên quan.
3. **Cgroup hierarchy**: có thể bao gồm cgroups của container, parent group, Pod, QoS class hoặc root group. Một thống kê của parent có thể **đã chứa** số liệu children.
4. **Host/kernel**: cung cấp thống kê và quyền truy cập; container cAdvisor cũng chịu hạn chế mount, namespace, capability và security policy.
5. **Exporter endpoint**: chỉ xuất các metric mà cAdvisor/runtime có khả năng thu và được bật.
6. **Prometheus**: chỉ lưu mẫu thực sự scrape thành công sau metric relabeling; số liệu còn lại không tự xuất hiện.

**Hệ quả quan trọng:** khi cAdvisor phát metrics cho nhiều cấp trong cây cgroup, phép `sum(container_cpu_usage_seconds_total)` vô điều kiện có thể **đếm trùng cha và con**. Trước khi xây dashboard tổng tài nguyên, phải xác định series nào là **leaf workload**, series nào là root/parent/infra container.

### cgroup v1 so với cgroup v2

| Khía cạnh | cgroup v1 | cgroup v2 |
| --- | --- | --- |
| Mô hình phân cấp | Các controller có thể theo những cây riêng | Mô hình unified hierarchy |
| CPU quota/throttling | Thường gắn với CFS controller | Thường sử dụng thông tin từ controller CPU v2 |
| Memory stats | Các file controller v1 | Tên/cách biểu diễn các trường trong v2 khác |
| I/O accounting | Block I/O controller kiểu v1 | Controller I/O v2 với semantics khác |
| Khả năng hiển thị metric | Phụ thuộc kernel/runtime/build | Cũng phụ thuộc kernel/runtime/build; không mặc định bằng v1 |

**Không tự tạo quy tắc “cgroup v2 luôn thiếu metric X”**. Cách đúng là xác định chế độ cgroup của **host**, phiên bản exporter/runtime, kiểm tra exposition `/metrics` và đối chiếu nguồn dữ liệu thực. Nâng cấp runtime/kernel có thể làm metric xuất hiện, biến mất, đổi nhãn hoặc thay cách diễn giải.

## 4. Những nhóm metric cAdvisor thường xuất

Tên dưới đây là **ví dụ có trong danh mục metric cAdvisor**; mức độ hiện diện phụ thuộc phiên bản, platform, quyền và các nhóm metric được bật/tắt. Chỉ nên dùng truy vấn production sau khi xác nhận đúng trên endpoint thực tế.

| Nhóm | Metric | Loại | Diễn giải và đơn vị |
| --- | --- | --- | --- |
| CPU | `container_cpu_usage_seconds_total` | Counter | Tổng CPU time mà cgroup/container đã sử dụng, **giây CPU** |
| CPU user/system | `container_cpu_user_seconds_total`, `container_cpu_system_seconds_total` | Counter | CPU time ở user/system mode, giây |
| CPU throttling | `container_cpu_cfs_throttled_seconds_total` | Counter | Tổng thời gian bị throttling, giây, khi được cung cấp |
| CPU throttling | `container_cpu_cfs_periods_total`, `container_cpu_cfs_throttled_periods_total` | Counter | Số kỳ quota và số kỳ có throttling |
| Giới hạn CPU | `container_spec_cpu_quota`, `container_spec_cpu_period` | Gauge | Thông tin quota/period, chỉ áp dụng khi được runtime phản ánh |
| Bộ nhớ | `container_memory_usage_bytes` | Gauge | Mức dùng bộ nhớ theo accounting cgroup, byte |
| Bộ nhớ | `container_memory_working_set_bytes` | Gauge | Ước lượng working set, byte; không đồng nhất với heap hoặc RSS |
| Bộ nhớ | `container_memory_rss`, `container_memory_cache` | Gauge | Các thành phần memory accounting, byte |
| Giới hạn bộ nhớ | `container_spec_memory_limit_bytes` | Gauge | Giới hạn bộ nhớ được cAdvisor biểu diễn, byte; giá trị không giới hạn cần xử lý riêng |
| Mạng | `container_network_receive_bytes_total`, `container_network_transmit_bytes_total` | Counter | Tổng byte nhận/gửi qua mạng |
| Mạng | `container_network_receive_errors_total` | Counter | Lỗi nhận mạng theo thống kê được cung cấp |
| Filesystem | `container_fs_usage_bytes`, `container_fs_limit_bytes` | Gauge | Không gian filesystem được tính cho container và giới hạn liên quan |
| I/O | `container_fs_reads_bytes_total`, `container_fs_writes_bytes_total` | Counter | Số byte đọc/ghi được tính theo I/O accounting |
| Vòng đời | `container_start_time_seconds`, `container_last_seen` | Gauge | Thời điểm bắt đầu/được quan sát cuối |
| Host | `machine_cpu_cores`, `machine_memory_bytes` | Gauge | Thông số host/máy theo góc nhìn cAdvisor |

**Không lấy tên metric làm bằng chứng metric luôn tồn tại.** cAdvisor cho phép bật/tắt một số nhóm metrics; một số tính năng cần điều kiện build, kernel, quyền hoặc runtime tương ứng. cAdvisor trực tiếp và nguồn `/metrics/cadvisor` của kubelet cũng có thể khác nhau.

### Cách đọc Counter và Gauge

- **Counter** tích lũy theo thời gian; thường cần `rate(...[5m])` để lấy tốc độ. Counter có thể reset khi container được tạo lại.
- **Gauge** thể hiện giá trị tại thời điểm scrape; thường hiển thị trực tiếp hoặc dùng `max_over_time`/`avg_over_time` để xem cửa sổ.
- `rate(container_cpu_usage_seconds_total[5m])` có đơn vị **CPU-seconds/second = cores**. Giá trị 1,5 có nghĩa trung bình dùng tương đương 1,5 lõi CPU trong cửa sổ, **không** có nghĩa “150% bộ nhớ” hay “150% CPU quota”.
- `rate(container_network_receive_bytes_total[5m])` có đơn vị **byte/giây**. Muốn bit/giây, nhân 8.
- `container_memory_working_set_bytes` là **bytes tại thời điểm đo**, không nên `rate` như Counter.

## 5. CPU usage, CPU quota và CPU throttling: ba điều khác nhau

### 5.1. CPU usage được đo bằng CPU time

Một container có hai luồng chạy song song, mỗi luồng tiêu tốn gần một core trong một khoảng 60 giây có thể tích lũy gần 120 **CPU-seconds** trong 60 giây đồng hồ.

\[
\mathrm{CPU\ cores\ used} \approx \mathrm{rate}(\texttt{container\_cpu\_usage\_seconds\_total}[5m])
\]

Ví dụ:

```promql
rate(container_cpu_usage_seconds_total{job="cadvisor",image!=""}[5m])
```

Lọc `image!=""` trong một số triển khai Docker giúp tránh một phần cgroups gốc hoặc không ánh xạ tới image; **không phải bộ lọc chuẩn dùng được ở mọi runtime**. Sau khi xem raw labels, điều chỉnh selector để chỉ giữ container workload thực sự.

### 5.2. CPU limit không phải CPU usage

Runtime có thể áp dụng quota/period. Nếu quota bằng 50.000 microseconds và period là 100.000 microseconds, giới hạn tương ứng:

\[
\mathrm{CPU\ quota\ cores} = \frac{50000}{100000} = 0{,}5\ \mathrm{core}
\]

Khi metric có sẵn:

```promql
# Giá trị quota/period, thường được biểu diễn theo cùng đơn vị thời gian.
container_spec_cpu_quota{job="cadvisor"}
```

```promql
container_spec_cpu_period{job="cadvisor"}
```

Nếu hai metric có tập nhãn khớp, phép chia sẽ cho số core theo quota:

```promql
container_spec_cpu_quota{job="cadvisor"}
/
container_spec_cpu_period{job="cadvisor"}
```

**Cảnh báo:** quota không được đặt có thể được biểu diễn bằng giá trị đặc biệt (ví dụ âm), metric có thể thiếu, hoặc label matching không tương thích. Chỉ tính tỷ lệ dùng/limit khi **giới hạn hữu hạn và hợp lệ** đã được xác nhận, không nhân 100% trên giá trị “unlimited” hoặc 0. Trong Kubernetes, **CPU requests** và **CPU limits** là hai đại lượng khác nhau; cAdvisor không phải nguồn authoritative cho mọi resource request.

### 5.3. CPU throttling báo hiệu gì?

Khi một cgroup chịu giới hạn CPU quota, kernel có thể tạm ngăn các tiến trình chạy tiếp trong một số kỳ quota. Những metric hữu ích khi có hỗ trợ:

```promql
# Tỷ lệ kỳ bị throttling trong cửa sổ 5 phút.
rate(container_cpu_cfs_throttled_periods_total{job="cadvisor"}[5m])
/
rate(container_cpu_cfs_periods_total{job="cadvisor"}[5m])
```

Tỷ số là **tỷ lệ kỳ quota có ít nhất một lần throttling**, không phải “phần trăm CPU time bị mất” hoặc số phần trăm latency bị ảnh hưởng. Phải xác minh mẫu số lớn hơn 0 và series ghép đúng cùng container.

```promql
# Thời gian throttled cộng dồn tăng nhanh tới mức nào?
rate(container_cpu_cfs_throttled_seconds_total{job="cadvisor"}[5m])
```

Giá trị từ metric throttled seconds có semantics riêng theo kernel/cgroup; đừng đánh đồng nó với tỷ lệ số kỳ bị throttled. Khi nghi throttling ảnh hưởng người dùng, đối chiếu với `http_request_duration_seconds`, queue latency, throughput, lỗi ứng dụng và quota thực tế.

**Bẫy thường gặp:** CPU usage thấp **không loại trừ** throttling. Một workload nhiều luồng có thể bị chặn theo quota trước khi đạt mức tổng host CPU cao. Ngược lại, có vài kỳ throttled chưa đủ để kết luận người dùng đang gặp lỗi.

## 6. Memory usage, working set và RSS: không thể hoán đổi

### Các khái niệm cần phân biệt

| Metric | Cách hiểu vận hành | Sai lầm dễ gặp |
| --- | --- | --- |
| `container_memory_usage_bytes` | Số byte được tính cho cgroup, có thể gồm page cache và các thành phần khác | Đồng nhất với heap của ứng dụng |
| `container_memory_working_set_bytes` | Ước lượng phần memory còn được coi là đang làm việc, thường được tính từ usage trừ inactive file | Đồng nhất với “memory không thể reclaim” hoặc heap size |
| `container_memory_rss` | RSS theo cách exporter/kernel thống kê | Coi là toàn bộ bộ nhớ container dùng |
| `container_memory_cache` | Thành phần cache | Coi toàn bộ cache là memory leak |
| `container_spec_memory_limit_bytes` | Giới hạn bộ nhớ được nhìn thấy nếu có | Coi giá trị cực lớn là RAM host thực hoặc một memory limit hữu hạn |

Các trường memory accounting **không phải tập các ngăn cộng trừ trực tiếp** nếu không nắm rõ cách kernel/cgroup tính chúng. Một process Java tăng heap có thể làm working set tăng, nhưng working set cũng có thể biến động vì page cache hoặc kernel accounting. Muốn biết heap, GC pause, allocation rate, cần metrics của runtime/ngôn ngữ ứng dụng.

### Ví dụ PromQL

```promql
# Quan sát raw working set theo container hiện diện trong deployment đang dùng.
container_memory_working_set_bytes{job="cadvisor",image!=""}
```

```promql
# Đổi working set sang MiB để xem dashboard.
container_memory_working_set_bytes{job="cadvisor",image!=""}
/ 1024 / 1024
```

```promql
# Giá trị lớn nhất trong 30 phút (không phải thay cho phép đo OOM).
max_over_time(
  container_memory_working_set_bytes{job="cadvisor",image!=""}[30m]
)
```

Để tính phần trăm giới hạn:

\[
\mathrm{Memory\ usage\ fraction}
=
\frac{\mathrm{Working\ set\ bytes}}{\mathrm{Memory\ limit\ bytes}}
\]

Nhưng chỉ thực hiện khi memory limit thực sự hữu hạn, hợp lệ và metric có thể đối chiếu **cùng container**. Cgroup không có memory limit có thể được biểu diễn bằng sentinel rất lớn, một số platform không phát metric limit, còn Kubernetes ResourceQuota/request không phải memory limit cgroup của container. Không dùng biểu thức “working set / một số cực lớn” rồi báo dashboard kết luận container gần 0% limit.

### cAdvisor có đủ để chẩn đoán OOMKilled?

Không. Working set/usage giúp thấy xu hướng và thời điểm áp sát limit, nhưng sự kiện **OOM kill** cần được xác minh từ Kubernetes Pod status, container termination reason, runtime events, kernel logs hoặc nguồn giám sát phù hợp. Những metric liên quan memory failures/oom events có thể tồn tại tùy runtime và cấu hình, nhưng không nên xem một metric cAdvisor duy nhất là nguồn sự thật cho mọi sự kiện OOM.

Một container có thể bị kill nhanh giữa hai lần scrape: đồ thị 15 giây/lần có thể **không bắt được đỉnh** ngay trước khi OOM. Kết hợp events và ứng dụng logs để giải thích điều đó.

## 7. Network và filesystem I/O: số liệu phụ thuộc namespace và runtime

### Network

```promql
# Bytes/giây nhận qua mạng.
rate(container_network_receive_bytes_total{job="cadvisor"}[5m])
```

```promql
# Bits/giây truyền đi.
8 * rate(container_network_transmit_bytes_total{job="cadvisor"}[5m])
```

Các Counter này có thể gắn nhãn interface, container ID/name hoặc các chiều khác. Trước khi `sum by(...)`, xem **raw labels**: có host interfaces, loopback, cgroup root hoặc network namespace được chia sẻ không? Trên Kubernetes, mạng thường được dùng chung ở mức Pod; một metric mạng có thể gắn vào **Pod sandbox/infra container** hơn là từng ứng dụng trong Pod. Không tự chia đều bytes theo số containers rồi ghi đó là usage thật của mỗi container.

### Filesystem và block I/O

```promql
# Byte đọc từ thiết bị mỗi giây, khi metric được exporter cung cấp.
rate(container_fs_reads_bytes_total{job="cadvisor"}[5m])
```

```promql
# Byte ghi mỗi giây.
rate(container_fs_writes_bytes_total{job="cadvisor"}[5m])
```

```promql
# Dung lượng filesystem container đang sử dụng, khi nguồn dữ liệu hỗ trợ.
container_fs_usage_bytes{job="cadvisor"}
```

I/O ở container không nhất thiết bằng **tổng physical bytes do ổ đĩa thật ghi**. Page cache, overlay filesystem, filesystem mount trực tiếp, volume driver, device mapping và runtime có thể làm số liệu không hiển thị hoặc quy về thiết bị khác. Thống kê block I/O cũng không mặc định bao quát mọi truy cập network filesystem, object storage hoặc nội dung log được quản lý ngoài lớp filesystem container.

### Thế nào là “giới hạn quan sát” hợp lệ?

Nếu không có `container_fs_reads_bytes_total`, hãy xác minh hệ điều hành, hỗ trợ controller I/O, quyền đọc host, nhóm metric cAdvisor đã bật và metadata của runtime. **Không biến metric thiếu thành 0 byte/s**: một trường hợp là “không thể đo”, trường hợp còn lại là “đã đo và không phát sinh hoạt động”.

## 8. Lab: chạy cAdvisor và Prometheus với Docker Compose trên Linux

Lab này phù hợp nhất với **Linux host chạy Docker Engine** và người quản trị cho phép thử nghiệm. Ví dụ mount theo hướng dẫn triển khai cAdvisor thường cần truy cập các đường dẫn nhạy cảm của host và trong một số cấu hình cần quyền nâng cao. **Không chạy nguyên mẫu trên máy production, host dùng chung không tin cậy hoặc cụm có chính sách bảo mật nghiêm ngặt**. Với Docker Desktop, rootless Docker, Windows containers hoặc runtime khác, các đường dẫn/thiết bị có thể không tồn tại hoặc chỉ trỏ tới VM Linux của Docker Desktop.

Để tránh suy đoán phiên bản, lab minh họa một image **được gắn tag cụ thể** `ghcr.io/google/cadvisor:v0.55.1` và `prom/prometheus:v3.5.0`. Đây là tag tham chiếu từ nguồn chính thức và ví dụ lab, **không phải tuyên bố về phiên bản mới nhất hay bản được hỗ trợ dài hạn**. Trước triển khai thực, xác minh release notes, registry, vulnerability fixes và pin digest.

### 8.1. Chuẩn bị cây thư mục

Trên shell Linux:

```bash
mkdir -p cadvisor-prometheus-lab/config
cd cadvisor-prometheus-lab
```

Cây file của lab:

```text
cadvisor-prometheus-lab/
├── compose.yaml
└── config/
    └── prometheus.yml
```

### 8.2. Cấu hình Prometheus

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: cadvisor
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["cadvisor:8080"]
        labels:
          env: lab
          source: cadvisor
```

Hai địa chỉ `prometheus:9090` và `cadvisor:8080` là **tên service Docker Compose** trong network của project, không phải DNS Internet. Prometheus trong container không thể dùng `127.0.0.1:8080` để truy cập cAdvisor ở container khác.

### 8.3. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  cadvisor:
    image: ghcr.io/google/cadvisor:v0.55.1
    restart: unless-stopped
    privileged: true
    devices:
      - /dev/kmsg:/dev/kmsg
    volumes:
      - /:/rootfs:ro
      - /var/run:/var/run:ro
      - /sys:/sys:ro
      - /var/lib/docker:/var/lib/docker:ro
      - /dev/disk:/dev/disk:ro
    ports:
      - "127.0.0.1:8080:8080"

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - cadvisor

volumes:
  prometheus-data:
```

**Lưu ý bảo mật bắt buộc:** Compose này có `privileged: true` và mounts host như `/:/rootfs`, `/var/run`, `/var/lib/docker`. Đây là mô hình **quyền rất rộng**, chỉ dùng khi được phép tại host lab. Đặc biệt, mount `/var/run` có thể chứa **Docker socket**: gắn mount dưới dạng `:ro` **không ngăn tiến trình kết nối tới socket** và không biến quyền điều khiển Docker thành read-only. Quyền truy cập Docker API có thể tương đương quyền kiểm soát host. Triển khai production cần security review, hạn chế host access, network policies, cơ chế xác thực và phương án giảm quyền phù hợp nền tảng.

**Giới hạn thực tế của Compose này:**

- `/dev/kmsg` và `/dev/disk` có thể không tồn tại, hoặc có chính sách bảo mật chặn mount. Nếu không có, **không chạy bừa cấu hình đặc quyền**; hãy đối chiếu yêu cầu thực tế của image/cgroup/runtime và điều chỉnh theo hướng dẫn deployment phù hợp.
- Trên Docker Desktop, các mounts có thể trỏ vào **VM Linux chạy Docker**, không phải toàn bộ host Windows/macOS; không suy luận cAdvisor nhìn thấy tất cả process/containers trên hệ điều hành host.
- `depends_on` chỉ sắp xếp thứ tự tạo container, **không bảo đảm** cAdvisor đã ready trước lần scrape đầu.
- Named volume `prometheus-data` là TSDB của Prometheus; cAdvisor không cần ghi trực tiếp vào volume TSDB.
- Ports được bind vào loopback host để tránh phơi endpoint ra mạng bên ngoài trong lab. Điều này không thay thế firewall, quyền Docker và chính sách dịch vụ.

### 8.4. Chạy và kiểm tra

Ở thư mục lab:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 cadvisor
docker compose logs --tail=100 prometheus
```

Từ host Linux:

```bash
# Kiểm tra cAdvisor xuất Prometheus text exposition.
curl -fsS http://127.0.0.1:8080/metrics

# Kiểm tra Prometheus đã ready.
curl -fsS http://127.0.0.1:9090/-/ready

# Trạng thái targets dạng JSON.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Mở `http://127.0.0.1:9090` trên host, kiểm tra job `cadvisor` ở trang **Targets**. `up{job="cadvisor"}` kỳ vọng bằng **1** nếu scrape thành công. Nếu `up=0`, đọc `lastError` và log trước khi sửa metric queries.

```promql
up{job="cadvisor"}
```

```promql
count(container_cpu_usage_seconds_total{job="cadvisor"})
```

```promql
container_memory_working_set_bytes{job="cadvisor"}
```

Kết quả thực tế có thể có root cgroup và nhiều nhóm/container; không giả định tất cả series đều là **container ứng dụng duy nhất**. Kiểm tra label set thực tế trước khi nhóm tổng.

## 9. Kiểm tra metric và nhãn ngay tại nguồn trước khi viết dashboard

Trên host:

```bash
# Xem vài dòng metric CPU nếu có.
curl -fsS http://127.0.0.1:8080/metrics \
  | grep '^container_cpu_usage_seconds_total' \
  | head -n 5

# Tìm các dòng HELP/TYPE để xác nhận metric và đơn vị.
curl -fsS http://127.0.0.1:8080/metrics \
  | grep -E '^# (HELP|TYPE) container_memory_working_set_bytes'
```

Nếu có rất nhiều series, đầu ra có thể dài; tránh lưu toàn bộ exposition vào log công khai vì nhãn có thể chứa metadata về image/container/host. Không bao giờ suy đoán tên nhãn `container`, `name`, `id`, `pod`, `namespace` giống nhau ở mọi endpoint.

### Một mẫu dữ liệu mang tính minh họa

```text
# HELP container_cpu_usage_seconds_total Cumulative cpu time consumed in seconds.
# TYPE container_cpu_usage_seconds_total counter
container_cpu_usage_seconds_total{id="/docker/abc...",image="nginx:example",name="web-demo"} 42.5
```

**Dòng này được giản lược để minh họa ý nghĩa**, không phải cam kết cAdvisor luôn phát chính xác bộ nhãn ấy. Với Kubernetes/kubelet, có thể có `namespace`, `pod`, `container` thay vì `name` như trong Docker trực tiếp, và có thể xuất nhiều cấp cgroup khác nhau.

### Phương pháp chọn bộ lọc workload

1. Tìm một container cụ thể trong `/metrics` hoặc trang chi tiết cAdvisor, xác định nhãn phân biệt được nó.
2. Kiểm tra cùng nhãn trên CPU/memory/network/I/O, vì **không phải mọi metric family có bộ nhãn giống hệt**.
3. Loại cgroup root/parent/infra nếu mục đích là đo application containers, nhưng giữ chúng trong phân tích riêng khi cần.
4. Thử truy vấn trên ít nhất hai container thật để chắc aggregation không gộp lẫn nguồn.
5. Khi container restart hoặc rollout, kiểm tra label churn; tránh dựa vào ID động nếu dashboard cần ổn định theo service.

Không khuyên lọc mặc định bằng `container!=""` trên cAdvisor Docker độc lập khi chưa xác minh nó thực sự có nhãn `container`. Ngược lại, trên Kubernetes, nhãn `name` của Docker có thể không phải chiều ổn định để phân tích Pod.

## 10. PromQL CPU: đọc đúng số core và tìm container tiêu thụ nhiều

### 10.1. Đo core đã sử dụng

```promql
# CPU cores trung bình trong 5 phút cho mỗi series đã lọc.
rate(
  container_cpu_usage_seconds_total{job="cadvisor",image!=""}[5m]
)
```

Trong môi trường Docker mà nhãn `name` đã được xác nhận hợp lệ:

```promql
# Chỉ dùng khi name được cAdvisor của bạn phát ra ổn định.
sum by (instance, name) (
  rate(
    container_cpu_usage_seconds_total{
      job="cadvisor",
      image!="",
      name!=""
    }[5m]
  )
)
```

**Diễn giải:** nếu kết quả là 0,25, container trung bình dùng 0,25 core trong 5 phút; nếu là 2,0 thì tương đương hai core. Một máy nhiều core cho phép tổng sử dụng trên một core. Không đặt trục dashboard là “% CPU” nếu truy vấn thực tế đang trả **cores**.

### 10.2. Top containers

```promql
topk(
  5,
  rate(
    container_cpu_usage_seconds_total{
      job="cadvisor",
      image!=""
    }[5m]
  )
)
```

`topk` giữ nguyên nhãn của từng series; nếu tập đầu vào gồm parent cgroups, root cgroups, duplicate streams hoặc nhiều nhãn không cần thiết, danh sách top cũng có thể gây hiểu lầm. Nên xây một recording rule canonical đã loại đúng các nhóm không muốn tính.

### 10.3. CPU throttling không thay thế latency

```promql
rate(container_cpu_cfs_throttled_periods_total{job="cadvisor"}[5m])
/
rate(container_cpu_cfs_periods_total{job="cadvisor"}[5m])
```

Nếu kết quả là 0,2 với mẫu số hợp lệ, khoảng 20% các kỳ quota quan sát bị throttled ít nhất một lần. Điều đó **không có nghĩa** “CPU usage bằng 20%” hoặc “latency tăng 20%”. Đối chiếu với ứng dụng và resource limits để đánh giá tác động.

### 10.4. Cửa sổ rate và container ngắn đời

`rate(...[5m])` cần có ít nhất hai mẫu trong cửa sổ. Container vừa khởi động có thể chưa đủ mẫu; container kết thúc trong thời gian rất ngắn có thể biến mất trước khi Prometheus kịp scrape. Với short-lived jobs, hãy bổ sung batch/job metrics, events hoặc cơ chế quan sát khác; **không suy luận container chưa từng chạy chỉ vì không có series cAdvisor**.

## 11. PromQL memory, network và disk I/O có chọn lọc

### Memory

```promql
# Working set hiện tại, với điều kiện image là nhãn hợp lệ trên endpoint.
container_memory_working_set_bytes{job="cadvisor",image!=""}
```

```promql
# Đỉnh working set trong 15 phút cho mỗi series.
max_over_time(
  container_memory_working_set_bytes{job="cadvisor",image!=""}[15m]
)
```

Không lấy hiệu `working_set - rss` rồi khẳng định là cache “có thể thu hồi hoàn toàn”; các metric không được thiết kế đơn giản như vậy trên mọi kernel.

### Network throughput

```promql
# Bytes/s nhận, để nguyên các labels quan sát được.
rate(container_network_receive_bytes_total{job="cadvisor"}[5m])
```

```promql
# Bytes/s gửi.
rate(container_network_transmit_bytes_total{job="cadvisor"}[5m])
```

Nếu metric có thêm `interface`, cẩn thận khi sum các interfaces: loopback, overlay/tunnel và shared network namespace có thể tạo cách đếm khác mong muốn. Không cộng network usage theo container ứng dụng trong cùng Pod nếu dữ liệu thực sự thuộc network namespace chung.

### Filesystem I/O

```promql
# Bytes đọc/giây.
rate(container_fs_reads_bytes_total{job="cadvisor"}[5m])
```

```promql
# Bytes ghi/giây.
rate(container_fs_writes_bytes_total{job="cadvisor"}[5m])
```

Hai metric này có thể **không có** do kernel/controller/runtime không hỗ trợ hoặc bị cấu hình disable. Nếu output có nhãn `device`, một container có thể có nhiều series cho các thiết bị. Đừng sum mọi device rồi coi đó chắc chắn là lượng write trên ổ vật lý; đối chiếu host I/O khi đánh giá nút thắt.

### Số container đang xuất metric không phải số replica đã chạy

```promql
count(
  container_memory_working_set_bytes{job="cadvisor",image!=""}
)
```

Biểu thức này đếm **số series được chọn**, không phải số containers thực hoặc số replicas mong muốn. Nếu một container có nhiều series theo device/ID hoặc dataset chứa cgroup cha, số đếm sẽ sai. Để xác định inventory, dùng Docker/Kubernetes/CMDB hoặc nguồn điều phối chuyên trách.

## 12. Giới hạn quan sát trong Docker và container runtimes

### Trường hợp Docker Engine Linux

cAdvisor có thể thu thập thông tin về containers của host nếu được cấp đúng mounts, quyền và runtime metadata. Tuy nhiên:

- Docker daemon có thể dùng cgroup v1/v2 và storage/network drivers khác nhau.
- Thông tin image/container name có thể bị thiếu hoặc thay đổi theo phiên bản/runtime.
- Một số metrics phụ thuộc quyền truy cập `/sys`, `/proc`, `/var/lib/docker`, device và group controllers.
- Host root cgroup và container cgroups có thể cùng xuất; số liệu parent/child không nên cộng trực tiếp.
- File system mount đặc thù hoặc host security hardening có thể làm disk/network metric thiếu.

### Rootless Docker / user namespace remapping

Rootless hoặc user-namespace remapping thay đổi cách ánh xạ UID/GID và quyền truy cập hệ thống. Việc đọc Docker socket, cgroups hoặc host devices từ cAdvisor có thể thất bại hoặc chỉ nhìn được một phần. Không giải quyết bằng cách bật `privileged`/mount toàn host tùy tiện; cần kiểm tra tài liệu hỗ trợ của runtime, chính sách host và phương án telemetry khác phù hợp.

### Docker Desktop trên Windows/macOS

Docker Desktop thường chạy Linux containers bên trong **VM Linux**. Nếu cAdvisor chạy trong VM/container, nó có thể quan sát các container thuộc môi trường đó, nhưng không cung cấp cùng phạm vi host native về CPU, process hay memory như một cAdvisor chạy trực tiếp trên Linux server. Các đường dẫn `/dev/kmsg`, `/dev/disk`, `/var/lib/docker` cũng có thể không truy cập được như ví dụ Linux.

**Không gắn nhãn “Windows host CPU” cho metrics machine_* nếu nguồn thực tế là VM của Docker Desktop.** Điều này đặc biệt quan trọng khi đem dữ liệu vào Grafana đa nền tảng.

### containerd, CRI-O và runtime không phải Docker

Kubernetes có thể dùng containerd hoặc CRI-O; cAdvisor độc lập không nên được cấu hình theo giả định mọi container đều có metadata/sock của Docker. Khả năng ánh xạ từ cgroup sang container name, image, Pod và namespace tùy runtime. Nếu environment không cung cấp metadata cần thiết, chọn đường scrape kubelet/CRI hoặc exporter/inventory khác được hỗ trợ thay vì dựng nhãn bằng regex tùy tiện trên container ID.

## 13. Kubernetes: không đồng nhất `/metrics/cadvisor` với Docker cAdvisor

Trong Kubernetes, Prometheus thường scrape các metrics container/pod qua **kubelet**. Endpoint quen thuộc là:

```text
https://<node-address>:10250/metrics/cadvisor
```

Đây là **đường dẫn minh họa**, không phải chỉ dẫn mở port 10250 ra Internet. Kubelet secure port yêu cầu cấu hình TLS, authentication, authorization và RBAC phù hợp; không scrape đường truy cập không bảo vệ hoặc đưa token thật vào bài lab. Nếu tổ chức dùng Prometheus Operator, hãy xem cấu hình ServiceMonitor/PodMonitor/kubelet scrape hiện hữu và tránh lặp scraping cùng metrics.

### Provider có thể là cAdvisor hoặc CRI

Ở những cụm/version hỗ trợ thu thập **Pod/Container stats từ CRI**, kubelet có thể cung cấp chúng qua cùng `/metrics/cadvisor` nhưng nguồn dữ liệu pod/container thực tế đến từ CRI runtime. Node/machine metrics có thể tiếp tục đến từ cAdvisor. Có thể kiểm tra metric `kubelet_metrics_provider` với label `provider` khi môi trường/kubelet hỗ trợ để hiểu provider đang hoạt động. Không mặc định kubelet cũ/new nhất đều có đầy đủ metric ấy.

**Hệ quả quan trọng:** cùng tên endpoint không bảo đảm:

- Tất cả metric families đều hiện diện y hệt khi đổi runtime.
- Labels `namespace`, `pod`, `container` được giữ nguyên ở mọi phiên bản provider.
- Cách tính network/I/O có cùng semantics trong mọi CRI implementation.
- Lịch sử so sánh sau nâng cấp có thể nối liền mà không kiểm tra schema.

Khi nâng cấp Kubernetes/runtime, hãy so exposition của **một node trước và sau** đổi provider, test các dashboard, recording/alerting rules và quan sát cardinality.

### Nhãn Kubernetes và loại trừ infra container

Một mẫu truy vấn hay gặp trên các cụm phát nhãn `namespace`, `pod`, `container`:

```promql
sum by (namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      job="kubelet",
      container!="",
      container!="POD",
      image!=""
    }[5m]
  )
)
```

**Đây là template có điều kiện**, chỉ áp dụng khi job thực tế tên `kubelet` và metrics có các nhãn đã nêu. Một số provider/phiên bản CRI không phát đủ nhãn, nên selector này có thể trả vector rỗng dù endpoint khỏe. Phải kiểm tra raw `container_cpu_usage_seconds_total` trước khi sử dụng.

Các nhãn `container="POD"` và `container=""` thường được loại trong dashboards muốn chỉ hiển thị application containers, nhưng không áp dụng máy móc cho mọi nguồn. Một Pod nhiều containers có thể có cgroup cấp Pod và cgroup cấp container; sum cả hai có thể đếm chồng.

### cAdvisor không thay thế kube-state-metrics

cAdvisor nói về **mức sử dụng/giới hạn mà kernel/runtime ghi nhận**. Để phân tích **requests, limits, desired replicas, Pod phase, restart/termination reason, owners**, Kubernetes users thường cần **kube-state-metrics** hoặc API điều phối.

Ví dụ ratio CPU usage với CPU limit nếu bạn có **đủ hai nguồn** và matching labels đồng nhất:

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    job="kubelet", container!="", container!="POD"
  }[5m])
)
/
on (namespace, pod, container)
kube_pod_container_resource_limits{
  resource="cpu", unit="core"
}
```

Đây là một công thức **thiết kế cần kiểm chứng**, không phải biểu thức universal copy/paste. Nó chỉ đúng nếu left/right có nhãn khớp, nguồn KSM đã cấu hình, limit CPU hữu hạn và không có duplicate series; xét thêm các replica/scrape jobs khác có thể phải deduplicate trước khi vector matching.

CPU **requests** phản ánh phần được scheduler dùng để đặt Pod, không phải quota cứng; CPU **limits** nếu được cấu hình mới là cơ sở ràng buộc quota tương ứng. Không nhầm `usage / request` với `usage / limit` hoặc với phần trăm tổng node CPU.

## 14. Phạm vi host, Pod và container: đặt nhãn để không cộng sai

Một dashboard có thể muốn “tổng CPU của service checkout” qua nhiều containers. Muốn tính đúng, phải chọn **cấp tài nguyên đo**:

| Mục tiêu | Nhóm dữ liệu nên dùng | Sai lầm cần tránh |
| --- | --- | --- |
| CPU của một container | Series cgroup/container leaf đã xác minh | Lấy root cgroup host rồi gắn nhãn container |
| CPU tổng của một Pod | Các application containers phù hợp hoặc nguồn Pod-level đã biết | Cộng cả Pod parent + từng child |
| CPU của một service | Tổng các workload containers thuộc service theo inventory/labels ổn định | Cộng cả replicas HA scrape trùng hoặc các job shadow |
| CPU toàn node | node_exporter hoặc node/machine metrics có semantics rõ | Cộng cAdvisor container totals rồi kết luận bằng 100% node |
| Network của Pod | Dữ liệu namespace/Pod-level được provider hỗ trợ | Cộng cùng network namespace cho mỗi container |
| Filesystem host | node_exporter/filesystem/OS | Dùng `container_fs_usage_bytes` như disk free của host |

**Ví dụ đếm trùng:** nếu một container sử dụng 0,5 core và cgroup Pod parent đã chứa 0,5 core đó, cộng cả hai có thể hiện 1 core dù usage thực tế chỉ 0,5 core. Điều này không phải lỗi `rate`; đó là lỗi chọn **series cha và con** trong aggregation.

### Khuyến nghị cho recording rules

Thay vì lặp logic lọc phức tạp ở mọi Grafana panel, xác định trước tập “container workload” và viết recording rule có hợp đồng nhãn:

```yaml
groups:
  - name: container-usage-recording
    interval: 30s
    rules:
      - record: workload_container:cpu_usage_cores:rate5m
        expr: |
          sum by (instance, name) (
            rate(
              container_cpu_usage_seconds_total{
                job="cadvisor",
                image!="",
                name!=""
              }[5m]
            )
          )
```

**Giới hạn ví dụ:** rule chỉ phù hợp với **cAdvisor Docker lab** có nhãn `name` đáng tin, không phải mẫu tiêu chuẩn cho Kubernetes. Với production, cần thiết kế nhãn canonical như `cluster`/`node`/`namespace`/`pod`/`container` và tránh nhập trùng dữ liệu từ nhiều exporters. Recording rule tạo series mới, nên cũng có chi phí TSDB/cardinality và phải được review tên, nhãn, đơn vị.

## 15. Grafana: thiết kế dashboard tài nguyên có ngữ cảnh

Dashboard cAdvisor hữu ích nhất khi có khả năng **drill-down**, thể hiện đơn vị và phân biệt no-data.

| Panel | Query/nguồn chủ đạo | Đơn vị | Câu hỏi vận hành |
| --- | --- | --- | --- |
| Container CPU cores | `rate(container_cpu_usage_seconds_total[5m])` | cores | Có CPU burst/sustained load không? |
| CPU throttling periods | `rate(throttled_periods)/rate(periods)` | fraction/% | Container có bị quota ép không? |
| Working set | `container_memory_working_set_bytes` | bytes/MiB/GiB | Bộ nhớ có tăng liên tục không? |
| Memory usage và limit | Usage/working set + nguồn limit đáng tin | bytes, % khi limit hữu hạn | Có áp sát giới hạn không? |
| Receive/transmit | `rate(container_network_*_bytes_total[5m])` | bytes/s hoặc bits/s | Lưu lượng tăng ở interface nào? |
| FS read/write rate | `rate(container_fs_*_bytes_total[5m])` | bytes/s | I/O tăng khi latency tăng không? |
| Scrape health | `up{job="cadvisor"}` | 0/1 | cAdvisor có được scrape không? |
| Scope/provider | runtime, node, kubelet provider metadata | text | Dữ liệu đang đại diện Linux host, VM, Pod hay container? |

### Dashboard variables

Chỉ tạo variables từ nhãn **thực sự có** trong metrics: Docker trực tiếp có thể dùng `instance`, `name`, `image`; Kubernetes dùng `cluster`, `node`, `namespace`, `pod`, `container` nếu các nhãn đã được bảo đảm qua scrape/relabel.

Nên có một panel “Telemetry health” hiển thị `up` và số series của các family quan trọng. Nếu metric network không tồn tại, hiển thị “No data / unsupported” thay vì biến nó thành 0. Một pipeline “hết dữ liệu” cũng cần cảnh báo riêng nếu nền tảng yêu cầu.

### Trước–trong–sau rollout

Khi rollout tạo container ID mới, dashboard theo `id` có thể tách thành nhiều series; nếu dashboard theo service ổn định thì cần aggregation trên **các workload container hiện hành**. Không bỏ qua thời điểm Pod cũ/mới cùng tồn tại; tổng container usage có thể tăng hợp lệ trong rolling deployment, nhưng cũng có thể tăng do duplicate scraping.

## 16. Alerting: cảnh báo theo tài nguyên cần biết limit và độ tin cậy dữ liệu

### 16.1. Alert scrape của cAdvisor

```yaml
groups:
  - name: cadvisor-health
    rules:
      - alert: CAdvisorScrapeDown
        expr: up{job="cadvisor"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus không scrape được cAdvisor"
          description: "Kiểm tra target, Docker network, logs và quyền truy cập runtime."
```

Rule này bắt target **vẫn còn trong discovery nhưng scrape thất bại**. Nếu target biến mất khỏi discovery, `up==0` có thể không trả kết quả; cần đối chiếu với expected inventory hoặc expected target count.

### 16.2. Alert CPU usage cao theo core

```yaml
groups:
  - name: cadvisor-resource-lab
    rules:
      - alert: ContainerHighCPUUsageLab
        expr: |
          rate(container_cpu_usage_seconds_total{
            job="cadvisor",image!="",name!=""
          }[5m]) > 0.8
        for: 10m
        labels:
          severity: info
        annotations:
          summary: "Một container dùng trung bình trên 0,8 CPU core"
```

**Ngưỡng 0,8 core là giả định lab, không phải ngưỡng production**. Trên máy nhiều core, 0,8 core có thể bình thường; trên container bị limit 0,5 core, một tỷ lệ >0,8 có thể không phản ánh phép đo mong đợi hoặc cấu hình limit khác. Nên đặt alert theo SLA, quota, request/limit, loại workload và tín hiệu người dùng.

### 16.3. Nguy cơ memory không có giới hạn

Alert phần trăm memory limit không nên tự ý chạy cho container **không đặt memory limit**, bởi sentinel limit rất lớn tạo kết quả sai. Nếu không có limit hữu hạn, xem trend working set, node memory pressure, OOM events và điều kiện riêng của workload. Nếu có limit từ KSM/API, chuẩn hóa labels và xác minh mẫu số trước khi đánh giá alert.

### 16.4. Alert throttling đi kèm tác động ứng dụng

Trong hệ thống quan trọng, kết hợp tín hiệu CPU throttling liên tục với SLO latency/error rate hoặc queue buildup sẽ có giá trị hơn một ngưỡng đơn giản. Một vài kỳ throttled không có nghĩa mọi request bị chậm; trong các ứng dụng không nhạy latency, việc quota hoạt động có thể là điều được thiết kế.

### 16.5. Alert “không có dữ liệu” phải tách khỏi “giá trị 0”

Ba trường hợp:

1. `up{job="cadvisor"} == 0`: target active nhưng scrape thất bại.
2. `up{job="cadvisor"}` rỗng: target không còn discovery, bị relabel drop hoặc chưa có dữ liệu.
3. `container_memory_working_set_bytes` rỗng nhưng `up=1`: exporter có thể không thấy container, metric bị disable hoặc nhãn selector sai.

Chúng cần cách điều tra **khác nhau**. Không dùng `or vector(0)` vô điều kiện cho dashboard memory hay network vì làm mất phân biệt “không thể đo” và “đã đo bằng 0”.

## 17. Cardinality và vòng đời container

Một host có thể chạy hàng chục đến hàng trăm containers, mỗi container xuất nhiều series về CPU, memory, network, devices và filesystem. Những nhãn sinh động như ID container, image digest, Pod UID hoặc deployment revision thường thay đổi sau rollout.

Ước lượng:

```text
80 containers x 200 series/container = khoảng 16.000 series
400 containers x 200 series/container = khoảng 80.000 series
```

Đây là **ước lượng giả định**, không phải cam kết của cAdvisor. Số thực tế tùy metric groups bật, interfaces/devices, cgroups parent/child, các nhãn exporter và tần suất thay đổi workloads.

### Churn và retention

Container được xóa sau vài phút có thể để lại series lịch sử cho đến khi hết retention. Nếu `id` đổi liên tục, lượng series tạo mới/churn có thể lớn dù số containers đang chạy ổn định. Tăng retention trong TSDB sẽ giữ nhiều series lịch sử hơn; không chữa được thiết kế nhãn tùy ý.

### Tránh labels động không kiểm soát

- Không tự biến ID request/trace/user hoặc error text thành nhãn metric.
- Đánh giá nhu cầu giữ `container_label_*` từ metadata Docker; một số nhãn môi trường/campaign/build có thể tạo nhiều series không cần thiết.
- Không copy toàn bộ nhãn orchestrator vào Prometheus chỉ vì có sẵn.
- Xem xét drop metric families không dùng, nhưng **trước tiên** kiểm kê dashboards/rules/alerts phụ thuộc và đánh giá cẩn thận.
- Nếu thay config metric selection của cAdvisor, test exposition và schema trước/sau; không giả định mỗi metric family đều được phép bật/tắt giống nhau trên mọi build.

### PromQL kiểm tra số series

```promql
# Số series CPU usage hiện hành từ job cAdvisor.
count(container_cpu_usage_seconds_total{job="cadvisor"})
```

```promql
# Tổng số series head toàn Prometheus.
prometheus_tsdb_head_series
```

```promql
# Số mẫu scrape theo cAdvisor target.
scrape_samples_scraped{job="cadvisor"}
```

```promql
# Thời gian scrape của cAdvisor.
scrape_duration_seconds{job="cadvisor"}
```

`prometheus_tsdb_head_series` phản ánh **toàn server**, không riêng cAdvisor. Nếu cardinality tăng, so đầu–cuối rollout, kiểm tra số containers/metric families và nhãn tạo nhiều series. Khi có HA Prometheus hoặc duplicate cAdvisor job, cũng phải loại trừ việc cùng target bị scrape hai lần.

## 18. Bảo mật: quyền host của cAdvisor là một quyết định kiến trúc

cAdvisor có thể cần truy cập host filesystem, cgroups và runtime metadata. Điều này khiến cAdvisor **khác một exporter ứng dụng chỉ phục vụ request counters**: cấp quyền quá rộng có thể làm lộ thông tin hoặc tạo đường truy cập host.

### Ma trận rủi ro

| Thành phần | Lợi ích | Rủi ro phải kiểm soát |
| --- | --- | --- |
| Mount `/sys`/`/rootfs` | Đọc thống kê kernel/cgroup và metadata host | Tiết lộ thông tin host, đụng chính sách namespace/LSM |
| Mount `/var/lib/docker` | Truy cập metadata và filesystem Docker | Có thể lộ dữ liệu nhạy cảm tùy quyền/mount |
| Mount `/var/run` | Có thể cần runtime socket | `docker.sock` cho phép gửi API commands; `:ro` không chặn kết nối socket |
| `privileged: true` | Thử nghiệm trên host với ít hạn chế capability | Quyền rất rộng, không chấp nhận mặc định trong môi trường hạn chế |
| Cổng HTTP 8080 | Prometheus scrape dễ dàng | Có thể lộ names/images/IDs/metadata; không public |
| Metadata nhãn container | Phân nhóm theo service/team | Labels có thể chứa dữ liệu nhạy cảm và gây cardinality |

**Các biện pháp ưu tiên:**

1. Đặt cAdvisor trên mạng nội bộ chỉ cho Prometheus hoặc collector truy cập; bảo vệ endpoint qua TLS/auth/reverse proxy khi cần.
2. Đánh giá có thể dùng kubelet/CRI metrics hiện có, agent được vận hành bởi platform hoặc cơ chế **ít đặc quyền hơn** trước khi cấp `privileged`.
3. Kiểm kê chính xác mounts, capabilities, runtime sockets và SELinux/AppArmor/Pod Security restrictions của môi trường.
4. Không đưa cAdvisor hoặc Docker socket ra Internet, không mount Docker socket theo mặc định trong mọi Pod.
5. Pin image digest đã duyệt, cập nhật bảo mật định kỳ và theo dõi các advisories của image/runtime.
6. Hạn chế nhãn mang secret hoặc dữ liệu nhận diện cá nhân trong metrics; bảo vệ Prometheus API và Grafana tương ứng.
7. Lưu cấu hình exporter/scrape trong version control, test config bằng `promtool` và review ảnh hưởng của relabeling đến series.

**Bài lab có `privileged` là minh họa cần quyền host, không phải khuyến nghị triển khai production nguyên xi.**

## 19. Runbook: cAdvisor không phát đủ metric hoặc biểu đồ không khớp

| Hiện tượng | Nguyên nhân khả dĩ | Bước xác minh |
| --- | --- | --- |
| Container cAdvisor không start | Image/architecture sai, thiếu `/dev/kmsg`, mount/permission bị chặn | `docker compose logs cadvisor`, xác minh host Linux và mount/device |
| HTTP `/metrics` không truy cập từ host | Port 8080 chưa publish, container chưa ready, firewall/network | `docker compose ps`, `curl 127.0.0.1:8080/metrics` |
| `up{job="cadvisor"}=0` | Scrape URL, DNS/port, timeout hoặc cAdvisor lỗi | Trang Targets, `lastError`, log Prometheus |
| `up=1` nhưng thiếu `container_cpu_usage_seconds_total` | Metric disabled, exporter không có container/cgroup, selector sai, metric relabel drop | Xem raw `/metrics`, kiểm tra flags/runtime, raw PromQL |
| Có CPU/memory nhưng không có disk I/O | Controller I/O, kernel, mount, quyền, build/metric groups | Kiểm tra cgroups, nguồn và metric family support |
| Memory working set khác số liệu ứng dụng | Page cache, RSS, heap semantics khác, sample timing | So heap/GC, host pressure, runtime event và memory accounting |
| CPU “150%” khiến nhóm tưởng lỗi | Query nhân 100 trên core usage, không chuẩn hóa quota | Xem unit cores, quota/period/limit, số cores host |
| CPU throttling không thấy | Runtime không đặt quota, metric family không hỗ trợ/được tắt | Kiểm tra CPU limit thật và raw metrics |
| Network bytes bằng 0 hoặc thiếu | Network namespace chia sẻ, Pod sandbox, disabled metrics | So `container_network_*`, Pod/network provider và interfaces |
| PromQL trong K8s dùng `name` rỗng | Các labels không giống Docker standalone | Xem raw labels `namespace/pod/container` và provider |
| Dashboard bị đếm gấp đôi | Scrape hai jobs, HA streams, sum root/parent + child | So targets/jobs, cgroup hierarchy và final labels |
| TSDB/cardinality tăng khi deploy | Container IDs mới, exporter sinh nhiều labels, duplicate scraping | So series count và churn, nhãn ID, jobs |
| Sau nâng runtime dữ liệu biến mất | Cgroup v1→v2, containerd/CRI-O, kubelet CRI provider, RBAC | So exposition trước/sau, kernel/runtime/provider |
| OOMKill không thấy đỉnh memory | Scrape interval bỏ lỡ burst, thiếu events | Xem Kubernetes events/termination reason, kernel logs |
| Docker Desktop chỉ thấy VM | cAdvisor chạy bên trong Linux VM | Xác định host scope thật của exporter |

### Runbook theo thứ tự

**Bước 1 — Xác định phạm vi:** host Linux thực, Docker Desktop VM, Kubernetes node hay runtime rootless? Xác minh cgroup mode, container runtime và bản exporter.

**Bước 2 — Kiểm tra process:** container cAdvisor có chạy, mở được `/metrics` trực tiếp không? Nếu không, kiểm tra logs, quyền, mounts, thiết bị và security policy.

**Bước 3 — Kiểm tra Prometheus:** job đúng, `up`, target URL, lỗi scrape, network namespace, scrape timeout. Xác nhận không scrape lặp cùng endpoint.

**Bước 4 — Kiểm tra exposition:** tìm tên metric và bộ nhãn **nguyên bản** trên `/metrics`, phân biệt metric thật sự thiếu với selector lọc sai.

**Bước 5 — Kiểm tra container identity:** so Docker/Kubernetes inventory với nhãn `id/name/image` hoặc `namespace/pod/container`; xác định root/parent/infra series.

**Bước 6 — Đúng ngữ nghĩa:** CPU time vs cores/quota; memory usage vs working set/RSS; network theo namespace; I/O theo thiết bị/volume. So với application metrics và OS/CRI events khi cần.

**Bước 7 — Kiểm tra thay đổi:** nâng kernel, cgroup, runtime, cAdvisor, kubelet/CRI provider hay relabeling có làm metric/labels đổi không?

**Bước 8 — Phục hồi:** sửa cấu hình/permission theo chính sách, test trên một node, kiểm tra dashboards/alerts, rồi rollout có kiểm soát. Không chữa lỗi “không có metric” bằng cách ép `or vector(0)`.

## 20. Bài tập có đáp án gợi ý

### Bài 1 — Đọc đúng CPU core

Một container có `rate(container_cpu_usage_seconds_total[5m]) = 1.4`. Có nghĩa nó đang “140% vượt quota CPU”?

**Đáp án:** chưa thể kết luận. Giá trị là **1,4 CPU cores trung bình**. Nếu quota là 2 cores, mức đó tương ứng 70% quota; nếu không đặt quota, khái niệm “% quota” không áp dụng. Cần xác minh container leaf, limit và metric quota thực tế trước khi suy diễn.

### Bài 2 — Memory working set

Container có `container_memory_usage_bytes = 1.2 GiB` và `container_memory_working_set_bytes = 800 MiB`. Có thể kết luận chính xác heap ứng dụng đang dùng 800 MiB?

**Đáp án:** không. Working set là ước lượng accounting cgroup, không phải heap; phần chênh cũng không đơn giản đồng nghĩa với “cache chắc chắn có thể reclaim”. Cần metrics runtime/heap và bối cảnh page cache, RSS, memory limit.

### Bài 3 — Network metrics trong Kubernetes

Hai application containers trong một Pod không có hai series network receive riêng; chỉ Pod sandbox/infra container có. Hệ thống bị lỗi?

**Đáp án:** chưa chắc. Pod thường chia sẻ network namespace; provider có thể gán thống kê network ở mức Pod/sandbox. Kiểm tra các nhãn và nguồn dữ liệu, không tự chia đều Pod bytes cho các containers rồi coi đó là phép đo thật.

### Bài 4 — Cgroup cha và con

Raw metrics có một series `id="/"` và nhiều series child. Dashboard dùng:

```promql
sum(rate(container_cpu_usage_seconds_total{job="cadvisor"}[5m]))
```

Vì sao kết quả có thể lớn hơn tổng CPU của workloads?

**Đáp án:** parent/root cgroup có thể **đã bao gồm** CPU của children. Cộng toàn bộ series là double counting. Cần lọc đúng leaf/application cgroups hoặc sử dụng nguồn host CPU riêng theo mục tiêu phân tích.

### Bài 5 — Metric disk I/O không xuất hiện

`up{job="cadvisor"} = 1`, có CPU và memory, nhưng không có `container_fs_reads_bytes_total`. Nên điền `0` vào panel hay mở quyền host vô hạn?

**Đáp án:** không. Kiểm tra trước metric có bị disabled, nguồn cgroup/kernel/runtime hỗ trợ I/O accounting không, mount và quyền cần thiết có được chấp thuận không. Thiếu metric là trạng thái **không quan sát được**, không phải 0 byte/s. Chỉ cấp thêm quyền sau security review.

### Bài 6 — Docker Desktop

cAdvisor chạy trong Docker Desktop trên laptop macOS và báo `machine_memory_bytes` nhỏ hơn RAM vật lý của laptop. Có thể là bug?

**Đáp án:** không nhất thiết. cAdvisor có thể nhìn thấy **Linux VM** của Docker Desktop, không phải toàn bộ macOS host. Ghi rõ scope nguồn dữ liệu và dùng exporter host thích hợp nếu muốn đo hệ điều hành native.

### Bài 7 — So CPU usage với request và limit trên Kubernetes

Pod có CPU request 0,25 core, CPU limit 1 core; cAdvisor đo usage 0,5 core. Hãy tính:

- Usage/request: `0.5/0.25 = 2` (200% của request).
- Usage/limit: `0.5/1 = 0.5` (50% của limit).

**Giải thích:** hai tỷ số phục vụ mục đích khác nhau. Request không phải quota cứng. Limit mới là cơ sở để đánh giá mức sử dụng so với giới hạn; phải xác nhận cgroups/provider và labels trước khi dashboard hóa.

### Bài 8 — cAdvisor và SLO

Dashboard cAdvisor cho thấy CPU usage cao và CPU throttling, nhưng request p95 vẫn tốt. Có nên khẳng định SLO đang bị vi phạm?

**Đáp án:** không. SLO cần đo bằng **tín hiệu ứng dụng**, ví dụ latency/error budget. cAdvisor cung cấp bằng chứng tài nguyên và nguyên nhân tiềm năng, không thay thế metric request latency và tỷ lệ lỗi.

### Bài 9 — Rủi ro Docker socket

Trong Compose cAdvisor, người vận hành mount `/var/run:/var/run:ro` và kết luận Docker socket không thể bị ghi vì volume read-only. Đúng hay sai?

**Đáp án:** sai. Chế độ bind mount `ro` không biến một UNIX socket thành giao diện API chỉ đọc. Nếu container có khả năng kết nối tới Docker socket, nó có thể thực hiện các API actions tùy quyền. Cần bảo vệ hoặc tránh cấp quyền truy cập runtime socket không cần thiết.

### Bài 10 — Nâng kubelet/CRI provider

Sau nâng cấp, một số metric ở `/metrics/cadvisor` vẫn còn nhưng nhãn `namespace/pod/container` biến mất. Dashboard trả No data. Có nên đổi ngay `or vector(0)`?

**Đáp án:** không. Kiểm tra provider (cAdvisor/CRI), runtime versions, feature gates và exposition thực tế; so nhãn trước/sau. Cập nhật cấu hình/metric contract hoặc chọn nguồn được hỗ trợ, kiểm thử alerts và queries. Zero giả sẽ che sự cố telemetry.

## 21. Checklist triển khai thực tế và tài liệu đọc thêm

### Checklist

- [ ] Xác định **scope**: Linux host, Docker Desktop VM, Kubernetes node hay Pod.
- [ ] Đã xác minh runtime và cgroup v1/v2, phiên bản cAdvisor/kubelet/CRI provider.
- [ ] Endpoint `/metrics` hoặc `/metrics/cadvisor` được scrape có auth/TLS/network policy phù hợp.
- [ ] Quyền host mounts và runtime sockets được security review; không coi `:ro` là hạn chế Docker API.
- [ ] `up` và raw metric families đã kiểm tra trực tiếp; metric thiếu không bị coi là 0.
- [ ] PromQL CPU được đặt đúng đơn vị **cores**; tỷ số quota chỉ tính với limit hữu hạn hợp lệ.
- [ ] Memory working set không bị gọi nhầm là heap, và OOM được xác minh qua events/runtime.
- [ ] Network metrics được giải thích theo network namespace/Pod, I/O theo device/filesystem thực tế.
- [ ] Các root/parent cgroups, infra containers và duplicate scrape streams đã được loại trừ đúng mục đích.
- [ ] Nhãn Docker/Kubernetes được kiểm chứng; `name`, `id`, `namespace`/`pod`/`container` không được giả định universal.
- [ ] Recording/alerting rules và Grafana được thử trước/sau nâng cấp exporter, runtime hoặc kubelet.
- [ ] Tài nguyên Prometheus scrape/TSDB, label cardinality và churn nằm trong ngân sách.
- [ ] Có giám sát việc cAdvisor target biến mất, scrape DOWN và metric family quan trọng thiếu riêng biệt.
- [ ] Có runbook theo **runtime → exporter → scrape → metric labels → PromQL**.

### Tài liệu tham khảo để tự kiểm tra theo phiên bản đang chạy

- **Google cAdvisor — dự án và ví dụ chạy Docker:** https://github.com/google/cadvisor
- **cAdvisor — danh mục Prometheus metrics:** https://github.com/google/cadvisor/blob/master/docs/storage/prometheus.md
- **cAdvisor — runtime options, nhóm metrics bật/tắt:** https://github.com/google/cadvisor/blob/master/docs/runtime_options.md
- **Kubernetes — CRI Pod & Container Metrics:** https://kubernetes.io/docs/reference/instrumentation/cri-pod-container-metrics/
- **Kubernetes — System Component Metrics:** https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/

Các liên kết là nguồn giúp đối chiếu **phiên bản cụ thể** khi làm lab hoặc production. Những gì cAdvisor thực sự xuất phụ thuộc hệ thống; luôn xác minh `/metrics`, target labels, cgroup mode và provider trước khi dùng một metric làm ngưỡng alert.

**Kết luận:** cAdvisor giúp Prometheus nhìn thấy **dấu hiệu sử dụng tài nguyên container**, từ CPU time, working set, network đến I/O và throttling. Giá trị của các metric chỉ đúng khi bạn biết chúng đại diện cho **container nào, cấp cgroup nào, phạm vi host nào và nguồn runtime nào**. Trong Docker phải kiểm soát quyền host; trong Kubernetes phải hiểu kubelet và khả năng thay đổi CRI provider; trong PromQL phải tránh đếm trùng và dùng đúng đơn vị. Kết hợp cAdvisor với node metrics, application metrics, TSDB, recording/alerting rules và Grafana theo các ranh giới đó sẽ tạo ra hệ thống quan sát container đáng tin cậy thay vì những dashboard có vẻ đầy đủ nhưng dễ dẫn tới kết luận sai.
