# Theo dõi trạng thái sẵn sàng, tiến trình và tài nguyên máy chủ

> **Chương:** Giám sát vận hành. **Phạm vi:** Xác định InfluxDB có đang chạy, đã sẵn sàng phục vụ, tiến trình có ổn định và máy chủ còn đủ tài nguyên hay không. Bài tập trung vào health/readiness endpoint, process/service supervisor, CPU, memory, disk, I/O, network và metrics nội bộ; dùng Telegraf để thu thập và lưu ở hệ thống giám sát độc lập. Endpoint được phân biệt theo InfluxDB OSS 2.x, InfluxDB 3 Core, Enterprise và Cloud. Trọng tâm là quan sát tính sẵn sàng và hạ tầng; không đi sâu vào tuning truy vấn hay thiết kế dashboard hoàn chỉnh.

## 1. Vì sao cần giám sát nhiều lớp?

Một tiến trình `influxd` hoặc `influxdb3` còn tồn tại không chứng minh InfluxDB đã sẵn sàng nhận ghi. HTTP server có thể phản hồi nhưng storage chưa khởi tạo xong; endpoint health có thể trả OK nhưng ứng dụng vẫn không ghi được do token sai quyền, bucket/database không tồn tại hoặc filesystem hết dung lượng. Ngược lại, query chậm có thể do máy chủ thiếu CPU, memory, disk IOPS hoặc do object storage bên ngoài.

Giám sát vận hành cần trả lời các câu hỏi khác nhau:

1. **Process:** tiến trình có tồn tại, có bị restart liên tục, có dùng CPU/memory bất thường?
2. **Service:** systemd/Windows Service/container runtime có báo dịch vụ đang chạy?
3. **Liveness:** HTTP endpoint của InfluxDB có phản hồi không?
4. **Readiness:** InfluxDB đã hoàn tất khởi động và có thể nhận traffic chưa?
5. **Functional availability:** client thực tế có thể xác thực, ghi và đọc dữ liệu bằng quyền cần thiết không?
6. **Host resources:** CPU, RAM, swap, filesystem, inode, disk I/O và network có còn đủ headroom?
7. **Internal workload:** InfluxDB có dấu hiệu tăng lỗi HTTP, query/write, compaction, WAL, GC hoặc backlog không?

Không có một tín hiệu duy nhất trả lời được tất cả câu hỏi. Process có thể sống nhưng service không nghe port; `/ping` có thể phản hồi nhưng không kiểm tra đường đi của một truy vấn thực tế; host CPU thấp không loại trừ disk latency cao.

### 1.1. Mô hình giám sát theo lớp

```mermaid
flowchart TD
    A[Host / VM / Container] --> B[Process và service manager]
    A --> C[CPU, RAM, disk, I/O, network]
    B --> D[InfluxDB HTTP endpoints]
    D --> E[Health / readiness / ping]
    D --> F[Internal Prometheus metrics]
    C --> G[Telegraf host inputs]
    E --> H[Telegraf HTTP response probe]
    F --> I[Telegraf Prometheus input]
    G --> J[Monitoring backend độc lập]
    H --> J
    I --> J
    J --> K[Dashboard và alert]
    L[Synthetic read/write probe] --> D
    L --> J
```

### 1.2. Phân biệt liveness, readiness và functional probe

| Loại kiểm tra | Câu hỏi | Ví dụ | Hành động khi thất bại |
|---|---|---|---|
| Process liveness | Process có còn chạy? | PID, service state, container state | Kiểm tra crash/restart, log và exit code |
| HTTP liveness | HTTP server có phản hồi? | `/ping` hoặc `/health` theo edition | Báo service unreachable; tránh restart chỉ vì một lỗi mạng ngắn |
| Readiness | Có nên gửi traffic tới node này? | `/ready` khi sản phẩm hỗ trợ | Không đưa node vào load balancer cho đến khi ready |
| Functional probe | Client thật có đọc/ghi được? | Write một điểm thử và query lại | Kiểm tra auth, resource, storage, query path |
| Resource telemetry | Máy còn đủ năng lực? | CPU, memory, filesystem, I/O | Cảnh báo trước khi cạn tài nguyên |

Liveness và readiness thường được dùng bởi systemd watchdog, container orchestrator hoặc load balancer. Functional probe thường chạy chậm hơn và cần credential/quyền riêng; không nên ghi dữ liệu mỗi giây nếu điều đó làm tăng tải hoặc tạo nhiều dữ liệu kiểm thử.

## 2. Health endpoint theo phiên bản và edition

Endpoint không giống nhau giữa các thế hệ. Xác định sản phẩm và phiên bản trước khi cấu hình probe; nếu endpoint không được edition hỗ trợ, `404` không đồng nghĩa server chết.

| Sản phẩm | Liveness / trạng thái | Readiness | Metrics nội bộ | Ghi chú |
|---|---|---|---|---|
| InfluxDB OSS 1.x | `GET /ping` thường trả `204`; v1.8+ có `GET /health` kiểu v2 | Không có readiness API giống OSS 2.x | `/debug/vars` và metrics tùy bản/cấu hình | Không dùng lệnh CLI của v2 để suy luận về v1 |
| InfluxDB OSS 2.x | `GET /ping` trả `204`; `GET /health` trả `200` healthy hoặc `503` unhealthy | `GET /ready`: `200` khi ready, `503` khi starting/shutting down | `GET /metrics` Prometheus text | `/health` và `/ready` được cải thiện trong 2.10; kiểm tra `health-auth-mode` |
| InfluxDB Cloud (TSM/v2) | `GET /ping` trả `204` | Không tự quản lý process/host | Dựa vào Cloud UI, usage và API được cung cấp | Managed service; không có quyền đọc filesystem/CPU process |
| InfluxDB 3 Core | `GET /health` và `GET /api/v1/health` trả `OK` khi service chạy; `GET /ping` trả version/process info | Từ Core 3.10.0, `GET /ready` trả `200` khi truy cập được object storage, `503` khi không; bản cũ hơn chưa có endpoint này | `GET /metrics` Prometheus-compatible | Server-information API liệt kê health/ping/metrics; `/ready` được bổ sung trong release notes 3.10.0. Dùng GET cho `/ping`, không dùng HEAD |
| InfluxDB 3 Enterprise | `GET /health`, `GET /api/v1/health`, `GET /ping` | Từ Enterprise 3.10.0, `GET /ready` trả `200` khi truy cập được object storage, `503` khi không | `GET /metrics` Prometheus-compatible | Health/ping/metrics dùng system token hoặc admin token theo quyền |
| InfluxDB 3 Cloud | `GET /ping` để kiểm tra reachability và version | Không có public readiness endpoint được tài liệu hóa; `/health` trả `404` | Không giả định có endpoint host metrics cho khách hàng | Dùng Admin UI instance state/usage và synthetic probe từ client network |

### 2.1. InfluxDB OSS 2.x: /ping, /health, /ready, /metrics

Với OSS 2.x, bốn endpoint có mục đích khác nhau:

- `GET /ping`: kiểm tra instance có phản hồi. Endpoint trả HTTP `204 No Content` khi khả dụng; thích hợp cho uptime probe đơn giản.
- `GET /health`: trả JSON chứa trạng thái `pass`/`fail`, thông tin build và checks; HTTP `200` khi healthy, `503` khi unhealthy.
- `GET /ready`: kiểm tra instance có sẵn sàng nhận request không. HTTP `200` khi ready; HTTP `503` khi vẫn starting hoặc đang shutting down. Response có thể liệt kê readiness gates chưa đạt.
- `GET /metrics`: xuất metrics nội bộ theo Prometheus exposition format.

Ví dụ kiểm tra trên máy cài InfluxDB:

```bash
curl --silent --show-error --fail http://127.0.0.1:8086/ping
curl --silent --show-error --fail http://127.0.0.1:8086/health
curl --silent --show-error --fail http://127.0.0.1:8086/ready
curl --silent --show-error \
  --header "Authorization: Bearer $INFLUX_METRICS_TOKEN" \
  http://127.0.0.1:8086/metrics | head
```

Nếu server bật HTTPS hoặc yêu cầu authentication, thay URL bằng HTTPS và thêm Authorization header theo token được cấp. Không dùng tùy chọn bỏ xác minh TLS để né lỗi chứng chỉ trong production; cài CA đúng cho client.

`/metrics` có thể bị tắt bằng cấu hình `metrics-disabled`. Nếu endpoint không có, kiểm tra phiên bản và cấu hình server trước khi coi đó là lỗi process.

#### Cấu hình bảo vệ thông tin health từ InfluxDB 2.10

InfluxDB OSS 2.10 có `health-auth-mode`. Khi đặt `required`, caller không có operator permission vẫn có thể dùng `/health` và `/ready` để kiểm tra HTTP status, nhưng response body bị rút gọn: không trả check message, measure groups, version hoặc commit. Điều này hữu ích vì thông báo startup failure có thể chứa raw error và đường dẫn filesystem.

`hardening-enabled` cũng ảnh hưởng cách `health-auth-mode = auto` giới hạn chi tiết. HTTP status code không đổi, nên probe không có credential vẫn có thể dùng status code cho liveness/readiness.

Tùy chọn `startup-error-linger` trong 2.10+ giữ `/health` và `/ready` phục vụ sau startup failure để người vận hành kịp lấy thông tin lỗi trước khi process thoát. Giá trị mặc định là `0`; có thể đặt tối đa `30m`. Chỉ tăng giá trị này khi cần chẩn đoán container/orchestrator restart quá nhanh, không coi nó là cách chữa lỗi startup.

### 2.2. InfluxDB 3 Core: health, ping và readiness theo phiên bản

InfluxDB 3 Core tài liệu hóa:

- `GET /health` và `GET /api/v1/health`: trả `OK` nếu service đang chạy; không trả version.
- `GET /ping`: trả JSON gồm `version`, `revision`, `process_id` và header build/version. Phải dùng `GET`; `HEAD /ping` trả `404`.
- `GET /metrics`: trả metrics theo Prometheus format.
- Từ Core 3.10.0, `GET /ready` trả `200 OK` khi server có thể truy cập object storage và `503 Service Unavailable` khi không thể. Các bản Core cũ hơn không có endpoint này.

Các endpoint server-information (`/health`, `/ping`, `/metrics`) yêu cầu authentication mặc định khi Core khởi chạy với auth bật. API v3 sử dụng Bearer token. Với `/ready` từ 3.10.0, áp dụng auth policy của build đang triển khai; thêm Bearer token vào probe khi server yêu cầu authentication:

```bash
curl --request GET \
  "https://localhost:8181/health" \
  --header "Authorization: Bearer $INFLUX_MONITOR_TOKEN"

curl --request GET \
  "https://localhost:8181/ping" \
  --header "Authorization: Bearer $INFLUX_MONITOR_TOKEN"

curl --request GET \
  "https://localhost:8181/metrics" \
  --header "Authorization: Bearer $INFLUX_MONITOR_TOKEN"

# Core 3.10.0+ only
curl --request GET \
  "https://localhost:8181/ready" \
  --header "Authorization: Bearer $INFLUX_MONITOR_TOKEN"
```

`/health` của Core chỉ xác nhận service đang chạy. Nó không thay thế một probe truy vấn/ghi thử. `/ready` bổ sung từ Core 3.10.0 để kiểm tra object-storage readiness; không cấu hình endpoint này cho Core cũ hơn 3.10.0.

Core sử dụng operator/named admin token thay vì resource token có scope hệ thống như Enterprise. Nếu phải dùng token để scrape `/metrics` hoặc gọi `/health` (và `/ready` từ Core 3.10.0+), lưu token trong secret store và giới hạn mạng tới endpoint; không nhúng token admin vào dashboard hoặc source code.

### 2.3. InfluxDB 3 Enterprise: health, system token và readiness object storage

Enterprise hỗ trợ `/health`, `/ping`, `/metrics`. Khi authentication bật:

- `/health` cần token có quyền `system:health:read` hoặc admin token.
- `/ping` cần token có quyền `system:ping:read` hoặc admin token.
- `/metrics` cần system metrics permission hoặc admin token.
- Database-scoped token như `db:telemetry:read` không có quyền gọi `/health` hoặc `/ping`; server trả `403`.

Tạo system token chỉ đọc health:

```bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "monitoring-health" \
  --expiry 90d
```

Tạo token riêng cho metrics:

```bash
influxdb3 create token \
  --permission "system:metrics:read" \
  --name "monitoring-metrics" \
  --expiry 90d
```

Và token riêng cho ping/version:

```bash
influxdb3 create token \
  --permission "system:ping:read" \
  --name "monitoring-ping" \
  --expiry 90d
```

Lưu từng token vào secret manager; token string chỉ xuất hiện khi tạo. Token system là read-only, không cấp quyền đọc/ghi database. `--expiry 90d` là ví dụ chính sách; thay bằng thời hạn do tổ chức quy định.

Từ InfluxDB 3.10.0, `GET /ready` có trong Core và Enterprise, trả `200 OK` khi server có thể truy cập object storage và `503 Service Unavailable` khi không thể. Đây là tín hiệu quan trọng cho load balancer/orchestrator vì process có thể chạy trong khi object storage không sẵn sàng. Hãy xác minh auth policy theo đúng build đang triển khai; không dùng database token để thay thế system health token cho `/health` và `/ping` trong Enterprise.

### 2.4. InfluxDB Cloud: dùng endpoint được hỗ trợ

InfluxDB 3 Cloud không hỗ trợ `/health`; request tới `/health` trả `404`. Dùng `GET /ping` để kiểm tra instance reachability và lấy version/build metadata. `HEAD /ping` cũng không hợp lệ trên endpoint này; dùng GET.

Cloud là managed service. Người dùng không giám sát trực tiếp PID, RSS, CPU host, filesystem hoặc disk IOPS của node chạy dịch vụ. Dùng:

- Instance state và usage trong InfluxDB 3 Cloud Admin UI.
- API `/ping` từ mạng ứng dụng; endpoint yêu cầu authentication mặc định, dùng Bearer token Cloud cấp.
- Ví dụ:

  ```bash
  curl --request GET \
    "https://<CLOUD_HOST>/ping" \
    --header "Authorization: Bearer $INFLUX_CLOUD_TOKEN"
  ```

- Telegraf hoặc blackbox probe từ client network để đo DNS, TLS, kết nối, HTTP status và response time.
- Synthetic write/query với token database có quyền phù hợp.
- Overview trong Admin UI hiển thị compute resources được cấp cho từng component, CPU/memory theo component, ingest/query rates, storage used và object-storage request counts. Object-storage request counts không phải số HTTP API requests của ứng dụng. Đây là telemetry của dịch vụ managed, không phải PID, filesystem hoặc disk I/O của host.

Không phát cảnh báo host disk hoặc process restart của node Cloud nếu khách hàng không có dữ liệu đó; theo dõi tín hiệu service-level và liên hệ nhà cung cấp khi cần điều tra hạ tầng.

## 3. Kiểm tra chức năng đọc/ghi ngoài health endpoint

Health endpoint là một phép thử rẻ, nhưng chưa chứng minh luồng ứng dụng hoạt động. Một probe chức năng cần đi qua cùng đường mạng, DNS, TLS, authentication, database/bucket và query engine mà ứng dụng sử dụng.

### 3.1. Synthetic write/read

Thiết kế một database/bucket riêng cho monitoring probe:

- Tên rõ ràng như `ops_probe` hoặc `monitoring`.
- Token riêng chỉ có quyền ghi và đọc đúng resource thử nghiệm.
- Retention ngắn để dữ liệu probe không tích lũy vô hạn.
- Measurement cố định, ví dụ `availability_probe`.
- Tag có cardinality thấp: `probe_name`, `environment`, `region`.
- Field thể hiện giá trị thử nghiệm và ID lần kiểm tra; không đưa timestamp/PID động vào tag.

Luồng kiểm tra:

1. Ghi một điểm có timestamp hiện tại.
2. Query điểm vừa ghi trong khoảng thời gian ngắn.
3. Xác nhận giá trị đọc khớp với giá trị gửi.
4. Ghi lại latency của write và query, cùng kết quả.
5. Nếu có chính sách, dọn dữ liệu thử nghiệm cũ theo retention.

Không chạy probe ghi/đọc quá dày. Với phần lớn hệ thống, chu kỳ 30–60 giây là điểm bắt đầu hợp lý; điều chỉnh theo SLA và tải. Probe không nên chiếm phần đáng kể write/query workload.

### 3.2. Vì sao phải tách health và functional probe?

| Health probe | Functional probe |
|---|---|
| Ít tải, thường chỉ gọi endpoint nội bộ | Có write/query thực |
| Kiểm tra service/process readiness | Kiểm tra đường đi ứng dụng end-to-end |
| Có thể dùng token system read-only | Cần token có quyền write/read trên bucket/database thử nghiệm |
| Phù hợp probe mỗi vài giây | Nên chạy thưa hơn, có timeout rõ |
| Không chứng minh quyền ứng dụng đúng | Phát hiện token, bucket/database hoặc query path lỗi |

Nếu `/health` trả `200` nhưng synthetic write/read thất bại, đừng lập tức kết luận process chết. Phân loại lỗi auth, network, write API, query API, resource scope, storage và latency.

## 4. Theo dõi tiến trình và service manager

### 4.1. Trạng thái tiến trình

Theo dõi ít nhất:

- Process tồn tại đúng executable/service.
- PID và thời điểm process khởi động.
- Số lần restart/crash trong một cửa sổ thời gian.
- CPU process, resident memory (RSS), virtual memory, số thread và file descriptor nếu hệ điều hành cung cấp.
- Process status, zombie process hoặc child process bất thường.
- Exit code và lý do dừng từ service manager/container runtime.

PID có thể thay đổi sau restart. Không dùng PID làm tag lâu dài trong schema time-series; dùng `host`, `service`, `environment` làm tag ổn định và giữ PID ở field nếu cần điều tra.

### 4.2. Linux systemd

Trên Linux, kiểm tra trạng thái thủ công:

```bash
systemctl status influxdb
systemctl is-active influxdb
systemctl show influxdb \
  --property=ActiveState,SubState,MainPID,NRestarts,ExecMainStatus
```

Tên unit có thể khác theo cách cài đặt, ví dụ `influxdb.service` cho OSS 2.x hoặc unit tự tạo cho InfluxDB 3. Dùng đúng unit trên máy thay vì mặc định mọi hệ thống có cùng tên.

Telegraf `inputs.systemd_units` thu thập trạng thái systemd unit qua D-Bus, chỉ hỗ trợ Linux và cần systemd v230 trở lên. Mặc định plugin chỉ thu thập trạng thái; đặt `details = true` để lấy thêm thông tin như memory usage, restart count và PID. Giới hạn pattern vào các unit cần theo dõi; dùng wildcard `*` không cần thiết có thể làm tăng tải khi plugin phải nạp nhiều unit.

```toml
[[inputs.systemd_units]]
  pattern = "influxdb.service telegraf.service"
  unittype = "service"
  scope = "system"
  details = true
```

### 4.3. Theo dõi CPU và memory của process

Telegraf `inputs.procstat` có thể lọc theo executable, PID file, systemd unit, cgroup hoặc Windows service. Plugin thu thập CPU/memory cho process và có thể cộng gộp khi filter khớp nhiều PID.

Ví dụ Linux cho OSS 2.x:

```toml
[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]
```

Ví dụ cho InfluxDB 3 khi process executable có tên `influxdb3`:

```toml
[[inputs.procstat]]
  exe = "influxdb3"
  properties = ["cpu", "memory"]
```

Xác minh executable name thực tế bằng `ps`, systemd unit hoặc container image. Với Windows, có thể lọc theo `win_service` (service name) hoặc executable phù hợp:

```toml
[[inputs.procstat]]
  win_service = "InfluxDB"
  properties = ["cpu", "memory"]
```

Tên `InfluxDB` chỉ là ví dụ; dùng service name được đăng ký trên máy. Không bật các thuộc tính nặng như `mmap` nếu chưa cần vì chúng có thể tăng tải thu thập.

### 4.4. Process count và trạng thái zombie

Telegraf `inputs.processes` ghi số lượng process theo trạng thái như running, sleeping, stopped hoặc zombie. Dùng plugin này để phát hiện host có nhiều zombie hoặc số process tăng bất thường. Nó không thay thế `procstat`, vì `processes` quan sát toàn host trong khi `procstat` lọc process InfluxDB.

### 4.5. Container và orchestrator

Nếu InfluxDB chạy trong Docker/Kubernetes:

- Theo dõi container state, restart count, OOMKilled, exit code và readiness probe.
- Thu thập CPU/memory theo container/cgroup, không chỉ host tổng.
- Đặt readiness probe theo endpoint mà đúng edition hỗ trợ.
- Dùng liveness probe riêng; không dùng readiness failure ngắn để restart process ngay.
- Kiểm tra volume mount, filesystem capacity và quyền truy cập thư mục dữ liệu.
- Không để probe đọc/ghi dữ liệu lớn hoặc dùng token admin nếu endpoint chỉ cần liveness.

Một pod có thể `Running` nhưng process trong container không sẵn sàng; một container có thể restart thành công nhưng volume mount vẫn hết dung lượng. Kết hợp container state, HTTP health và host/storage metrics.

## 5. Theo dõi tài nguyên máy chủ

### 5.1. CPU và load average

Thu thập:

- CPU user, system, idle, iowait, steal.
- CPU utilization tổng và theo core khi cần.
- Load average 1/5/15 phút.
- CPU process InfluxDB.

CPU usage cao liên tục có thể do query concurrency, write workload, compaction, cardinality, GC hoặc tác vụ nền. `iowait` cao gợi ý CPU đang chờ storage; khi đó chỉ tăng CPU quota có thể không giải quyết được nguyên nhân.

Load average cần đọc cùng số logical CPU. Load 8 trên máy 8 vCPU có ý nghĩa khác load 8 trên máy 64 vCPU. Dùng ngưỡng theo baseline và theo dõi kéo dài thay vì alert từ một sample.

### 5.2. Memory, swap và áp lực bộ nhớ

Thu thập:

- Total, available, used memory.
- RSS của process InfluxDB.
- Swap used và swap-in/swap-out rate.
- Page faults, OOM kill và memory pressure nếu hệ điều hành cung cấp.
- Go heap/GC metrics ở OSS 2.x; process/runtime metrics tương ứng ở bản InfluxDB đang dùng.

Phân biệt memory process với memory host. RSS tăng nhưng ổn định có thể là cache/runtime behavior bình thường; RSS tăng liên tục không giảm, swap-in tăng và latency cùng tăng là dấu hiệu đáng điều tra.

Không đặt alert chỉ dựa trên `used_percent` của RAM. Linux dùng RAM trống làm page cache; `MemAvailable`, swap activity và memory pressure thường hữu ích hơn để xác định host thực sự thiếu bộ nhớ.

### 5.3. Filesystem, dung lượng và inode

Theo dõi riêng các filesystem chứa:

- Data directory.
- WAL directory.
- Engine/TSM files của InfluxDB 2.x.
- Local cache, temporary files và log directory.
- Local WAL/metadata/cache directory của InfluxDB 3 self-managed.

Các tín hiệu quan trọng:

- Dung lượng còn trống theo bytes và phần trăm.
- Inode còn lại.
- Filesystem read-only hoặc mount biến mất.
- Tốc độ tăng dung lượng theo giờ/ngày.
- Tuổi của file tạm hoặc log nếu có rotation bất thường.

Disk full có thể làm write thất bại, compaction không hoàn tất hoặc process không khởi động được. Theo dõi trend và ước lượng thời gian đến khi hết dung lượng; alert khi còn đủ thời gian để mở rộng volume hoặc giảm tải.

Telegraf `inputs.disk` thu thập dung lượng filesystem; `inputs.diskio` thu thập hoạt động thiết bị. `inputs.disk.used_percent` của plugin được tính bằng `used / (used + free)`, không phải lúc nào cũng giống phép tính `used / total` của công cụ `df` do filesystem reserve.

### 5.4. Disk I/O và latency

Thu thập theo thiết bị:

- Read/write bytes và operations per second.
- Read/write time hoặc latency.
- I/O time, queue depth và utilization nếu hệ điều hành cung cấp.
- Disk await/average request time và I/O pressure trên Linux.

InfluxDB OSS 2.x sử dụng storage engine TSM/WAL; write và compaction có thể tạo I/O đáng kể. InfluxDB 3 self-managed có thể dùng local WAL/cache và object storage; cần phân biệt local disk pressure với độ trễ truy cập object storage.

Một filesystem còn 70% dung lượng nhưng latency tăng cao vẫn có thể gây query/write chậm. Theo dõi cả capacity và performance.

### 5.5. Network và kết nối

Thu thập:

- Bytes/packets sent/received.
- Interface errors, drops, retransmits.
- TCP connection count, listen backlog nếu có.
- DNS resolution latency, TLS handshake và HTTP response time từ client network.
- Packet loss/latency tới object storage hoặc endpoint phụ thuộc.

Khi InfluxDB nằm sau reverse proxy/load balancer, probe từ localhost chỉ kiểm tra đường loopback. Cần ít nhất một probe từ cùng mạng với ứng dụng để phát hiện DNS, firewall, routing, TLS certificate và proxy timeout.

### 5.6. File descriptor và giới hạn hệ điều hành

Theo dõi số file descriptor đang dùng so với `ulimit -n`/systemd `LimitNOFILE`, số socket mở và lỗi `too many open files`. InfluxDB có thể mở nhiều file TSM/Parquet/WAL, socket và file log. Nếu chỉ theo dõi CPU/RAM, sự cố cạn descriptor có thể xuất hiện đột ngột dù host vẫn còn nhiều tài nguyên.

Kiểm tra trên Linux:

```bash
systemctl show influxdb --property=LimitNOFILE
cat /proc/$(pidof -s influxd)/limits
ls /proc/$(pidof -s influxd)/fd | wc -l
```

Thay service/process theo máy thực tế. Các lệnh trên chỉ đọc thông tin; không tự động tăng giới hạn nếu chưa đánh giá giới hạn hệ điều hành và workload.

## 6. Theo dõi metrics nội bộ của InfluxDB

### 6.1. Prometheus exposition format

`/metrics` trả về các dòng có metric name, labels và value. Các dòng `HELP` mô tả ý nghĩa; `TYPE` cho biết metric là `counter`, `gauge`, `histogram` hoặc `summary`.

Ví dụ:

```text
# HELP go_goroutines Number of goroutines that currently exist.
# TYPE go_goroutines gauge
go_goroutines 1566

# HELP go_memstats_alloc_bytes Number of bytes allocated and still in use.
# TYPE go_memstats_alloc_bytes gauge
go_memstats_alloc_bytes 2.27988488e+08
```

Đọc `HELP` và `TYPE` từ đúng phiên bản đang chạy. Tên metric, labels và subsystem có thể thay đổi theo phiên bản/edition; tránh xây alert dựa trên một tên metric lấy từ server khác mà không xác nhận.

### 6.2. Các nhóm metrics cần quan sát

| Nhóm | Tín hiệu nên quan sát | Ý nghĩa vận hành |
|---|---|---|
| HTTP API | Request rate, status/error count, latency, response bytes | Client có gọi được API? Lỗi/latency có tăng? |
| Query | Query count, duration, concurrency, cancellation/timeout | Query workload có vượt năng lực? |
| Write | Write requests, accepted/rejected points/bytes, latency | Ingest có bị nghẽn hoặc bị từ chối? |
| Storage | WAL, cache, TSM/Parquet files, compaction/flush, storage operations | Storage engine có backlog hoặc lỗi? |
| Go runtime (OSS 2.x) | Heap, allocations, GC pause, goroutines | Process có memory pressure hoặc GC bất thường? |
| Task/background jobs | Task runs, failures, duration | Tác vụ nền có bị lỗi hoặc chậm? |
| InfluxDB 3 | Process/resource, query/write, cache/compaction và storage/object-store metrics theo edition | Phân biệt bottleneck compute, local storage và remote object storage |

Không cần đưa mọi metric lên dashboard. Chọn tín hiệu liên quan tới câu hỏi vận hành, giữ labels có cardinality hợp lý và không lưu toàn bộ raw scrape nếu không có mục đích.

### 6.3. Counter, gauge và histogram

- `counter`: chỉ tăng (có thể reset khi process restart). Alert/rate nên dựa trên tốc độ tăng trong khoảng thời gian, không dựa vào giá trị tích lũy tuyệt đối.
- `gauge`: có thể tăng hoặc giảm, ví dụ memory bytes, goroutines, concurrent queries.
- `histogram`: có bucket/count/sum; dùng để tính percentile theo đúng cách hệ thống metrics cung cấp.
- `summary`: có thể cung cấp quantile đã tính ở phía ứng dụng; không phải lúc nào cũng tổng hợp được chính xác giữa nhiều instance.

Khi process restart, counter có thể quay về 0. Dashboard phải xử lý reset, tránh hiểu counter giảm là workload giảm.

### 6.4. OSS 2.x có những nhóm metric nào?

Tài liệu InfluxDB OSS 2.x liệt kê các nhóm như BoltDB, Go runtime, HTTP API, InfluxDB objects/queries (bao gồm query controller), services, storage và tasks. Dùng chúng để xác định:

- HTTP request tăng nhưng response/error tăng theo?
- Query controller có nhiều query đang chạy hoặc bị timeout?
- Go GC pause/goroutines có tăng cùng RSS?
- Storage flush/compaction có bị chậm?
- Task failures có xuất hiện sau khi workload tăng?

Metric cụ thể cần đối chiếu với `HELP`/`TYPE` trên đúng bản 2.x. Không áp dụng tên metric của TSM/Go runtime sang InfluxDB 3.

### 6.5. InfluxDB 3 Core và Enterprise

Core và Enterprise cung cấp `/metrics` theo Prometheus format. Enterprise bổ sung các quyền system token và telemetry theo edition. Khi monitor Enterprise:

- Tạo token `system:metrics:read` riêng cho scraper.
- Tạo token `system:health:read` cho health probe.
- Tạo token `system:ping:read` cho ping/version probe.
- Không tái sử dụng database read token; nó sẽ bị `403` ở `/health` và `/ping`.

Với Enterprise cluster, quan sát node/service role và tình trạng object storage/compaction theo đúng kiến trúc triển khai. Một node có process healthy không chứng minh cả cluster có đủ node hoặc storage backend đang khỏe.

## 7. Thu thập bằng Telegraf

Telegraf tách input plugins (thu thập), processor/aggregator (biến đổi) và output plugins (gửi dữ liệu). Hầu hết input plugins polling theo `interval`; một số service input lắng nghe dữ liệu liên tục. Cấu hình plugin nên dùng interval phù hợp, không scrape mọi endpoint mỗi giây nếu không có yêu cầu.

### 7.1. Thu thập host metrics

Ví dụ cơ bản cho Linux:

```toml
[global_tags]
  environment = "production"
  service = "influxdb"

[agent]
  interval = "10s"
  round_interval = true
  flush_interval = "10s"
  flush_jitter = "2s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "overlay", "squashfs"]

[[inputs.diskio]]

[[inputs.net]]
  interfaces = ["eth*", "ens*", "enp*"]

[[inputs.system]]
```

Chỉnh interface pattern theo tên NIC thực tế. Nếu host có nhiều filesystem quan trọng, không loại bỏ chúng khỏi `inputs.disk`; thêm tag/processor để xác định mountpoint data/WAL. Interval 10 giây là ví dụ, không phải yêu cầu chung cho mọi máy.

### 7.2. Theo dõi process InfluxDB

Với OSS 2.x:

```toml
[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]
```

Với InfluxDB 3, thay filter theo executable thực tế:

```toml
[[inputs.procstat]]
  exe = "influxdb3"
  properties = ["cpu", "memory"]
```

Xác minh executable name thực tế bằng `ps`, systemd unit hoặc container image. Với Windows, có thể lọc theo `win_service` (service name) hoặc executable phù hợp:

```toml
[[inputs.procstat]]
  win_service = "InfluxDB"
  properties = ["cpu", "memory"]
```

Tên `InfluxDB` chỉ là ví dụ; dùng service name được đăng ký trên máy. Không bật các thuộc tính nặng như `mmap` nếu chưa cần vì chúng có thể tăng tải thu thập.

### 7.3. Scrape /metrics bằng Telegraf

Telegraf `inputs.prometheus` đọc Prometheus exposition endpoint. Ví dụ OSS 2.x:

```toml
[[inputs.prometheus]]
  urls = ["http://127.0.0.1:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influx-metrics.token"
```

`bearer_token` của plugin là đường dẫn file chứa token; file cần được bảo vệ bằng permission chỉ Telegraf đọc được. Dùng token mà endpoint metrics chấp nhận theo cấu hình server; vì metrics có thể tiết lộ trạng thái toàn instance, chỉ cho phép scraper nội bộ truy cập và không expose endpoint ra Internet:

```toml
[[inputs.prometheus]]
  urls = ["https://127.0.0.1:8181/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influx-metrics.token"
  tls_ca = "/etc/telegraf/ca/influx-ca.pem"
```

Ví dụ thứ hai phù hợp với endpoint v3 được bảo vệ bằng TLS và Bearer token, nếu chứng chỉ CA được cài tại đường dẫn tương ứng. Không bật bỏ qua xác minh TLS.

`metric_version = 1` giữ metric name thành measurement và labels thành tags, hữu ích khi lưu metrics Prometheus thành nhiều measurement. `metric_version = 2` ánh xạ nhiều metric name thành field trong measurement chung, tạo schema sparse hơn; chọn theo cách query và output của bạn.

### 7.4. Probe HTTP status và response time

`inputs.http_response` tạo metrics từ HTTP response, gồm status code, response time và kết quả kết nối. Ví dụ probe health OSS 2.x:

```toml
[[inputs.http_response]]
  urls = ["http://127.0.0.1:8086/health"]
  method = "GET"
  response_timeout = "3s"
  response_status_code = 200
```

Ví dụ probe Core 3 có authentication:

```toml
[[inputs.http_response]]
  urls = ["https://127.0.0.1:8181/health"]
  method = "GET"
  response_timeout = "3s"
  response_status_code = 200
  token = "@{influx_monitor:health_token}"
  tls_ca = "/etc/telegraf/ca/influx-ca.pem"
```

Secret store `influx_monitor` phải được khai báo và cấp quyền cho Telegraf. Với plugin này, `token` là Bearer token. Có thể đặt `response_string_match` để kiểm tra body nếu endpoint trả một chuỗi xác định; đừng giả định body của OSS 2.x và v3 giống nhau.

Tùy chọn `response_status_code` so sánh HTTP status với mã mong đợi và tạo field `response_status_code_match` bằng 1 hoặc 0; hãy dùng field này trong alert. Nó không thay thế việc quan sát `result`, `result_code` và `response_time` của plugin.

Với OSS 2.x, có thể probe thêm `/ready` để theo dõi startup/shutdown. Với Core 3.10.0+ và Enterprise 3.10.0+, probe `/ready` để kiểm tra object storage reachability. Với Core cũ hơn 3.10.0 và Cloud, không cấu hình `/ready` vì endpoint chưa được cung cấp.

### 7.5. Theo dõi Telegraf agent

Bật `inputs.internal` để thu thập tình trạng chính Telegraf:

```toml
[[inputs.internal]]
  collect_memstats = true
```

Quan sát số metric thu thập, số metric ghi, buffer, write errors và thời gian gather. Nếu InfluxDB khỏe nhưng Telegraf không scrape được, dashboard host sẽ có khoảng trống; nếu Telegraf scrape được nhưng output backend lỗi, cần alert riêng cho agent/output.

### 7.6. Gửi dữ liệu sang backend giám sát độc lập

Với InfluxDB OSS 2.x:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://monitoring.example.internal:8086"]
  organization = "operations"
  bucket = "infrastructure"
  token = "@{monitoring:write_token}"
```

Với InfluxDB 3 Core/Enterprise và Telegraf v1.38+:

```toml
[[outputs.influxdb_v3]]
  urls = ["https://monitoring3.example.internal:8181"]
  database = "infrastructure"
  token = "@{monitoring3:write_token}"
```

`outputs.influxdb_v3` được giới thiệu trong Telegraf v1.38. Nếu Telegraf cũ hơn, kiểm tra plugin output và compatibility API được edition hỗ trợ trước khi cấu hình. Backend đích nên nằm ngoài failure domain của InfluxDB đang monitor.

### 7.7. Vì sao không nên chỉ ghi monitoring vào chính InfluxDB đang được monitor?

Nếu InfluxDB bị dừng, hết disk, mất network hoặc từ chối write, chính các metrics cảnh báo cũng không được lưu. Điều này tạo vòng lặp: hệ thống cần được quan sát nhất vào lúc lỗi nhưng telemetry lại biến mất.

Thiết kế an toàn hơn:

- Telegraf agent chạy trên host/sidecar, gửi tới monitoring backend thứ hai.
- Dùng Prometheus/remote monitoring độc lập hoặc dịch vụ observability bên ngoài.
- Giữ buffer trên Telegraf theo giới hạn disk được kiểm soát.
- Có probe từ mạng bên ngoài host để phát hiện host/network mất hoàn toàn.
- Dùng alert khi telemetry stale, không chỉ alert khi giá trị metric vượt ngưỡng.

Có thể ghi thêm một bản metrics vào chính InfluxDB để phân tích nội bộ, nhưng không coi đó là nguồn cảnh báo duy nhất.

### 7.8. System Metrics Plugin tích hợp trong InfluxDB 3

InfluxDB 3 Core và Enterprise có official System Metrics Plugin trong plugin library. Plugin không tự bật khi cài server: cần bật Processing Engine, khởi chạy server với plugin directory, tạo database đích và cài Python packages `influxdata-plugin-utils>=0.4.0` cùng `psutil`:

```bash
influxdb3 install package "influxdata-plugin-utils>=0.4.0"
influxdb3 install package psutil
influxdb3 create database system_monitoring
```

Sau khi các điều kiện trên sẵn sàng, tạo scheduled trigger để thu thập:

- CPU tổng và theo core, load average.
- Memory, swap, page faults.
- Filesystem usage và disk I/O.
- Network interface throughput và errors.

Các tùy chọn như `include_cpu`, `include_memory`, `include_disk`, `include_network` cho phép tắt nhóm không cần; `max_retries` giới hạn số lần thử lại khi collector lỗi. Ví dụ tạo trigger mỗi 30 giây:

```bash
influxdb3 create trigger \
  --database system_monitoring \
  --path "gh:influxdata/system_metrics/system_metrics.py" \
  --trigger-spec "every:30s" \
  system_metrics_trigger
```

Plugin ghi metrics vào database qua local plugin API, nên thuận tiện để phân tích tài nguyên cùng dữ liệu telemetry.

Plugin này chạy bên trong InfluxDB. Nếu process dừng hoặc server không thể ghi dữ liệu, plugin cũng không thể tiếp tục cung cấp telemetry. Vì vậy, dùng nó bổ sung cho Telegraf/monitoring bên ngoài; `procstat`, service state và external `/ping` vẫn cần để phát hiện process chết.

## 8. Thiết kế schema cho dữ liệu vận hành

### 8.1. Tag và field

Tag phù hợp cho các chiều lọc có cardinality tương đối thấp:

- `host`
- `environment`
- `region`
- `service`
- `device`
- `mountpoint` (nếu số mount ổn định và được kiểm soát)

Field phù hợp cho giá trị thay đổi theo thời gian:

- `cpu_usage`
- `memory_rss`
- `disk_free_bytes`
- `disk_used_percent`
- `response_time`
- `http_response_code`
- `process_count`
- `restart_count`

Không biến PID, request ID, timestamp dạng string hoặc command line động thành tag nếu không có lý do rõ. PID thay đổi khi process restart và tạo series mới; command line có thể chứa path/argument biến thiên.

### 8.2. Ví dụ Line Protocol

```text
host_cpu,host=db-01,environment=production usage_user=12.4,usage_system=4.2,usage_idle=83.4 1796631330000000000
host_mem,host=db-01,environment=production available_bytes=12884901888i,used_percent=62.5 1796631330000000000
process,host=db-01,service=influxdb,environment=production cpu_usage=18.2,memory_rss=2147483648i 1796631330000000000
http_response,host=db-01,endpoint=health result_code=0i,response_time=0.0042,http_response_code=200i 1796631330000000000
```

Các giá trị và timestamp trên chỉ là dữ liệu minh họa. Giữ measurement/field ổn định, thống nhất đơn vị (bytes, seconds, percent) và dùng cùng naming convention giữa host.

## 9. Dashboard và alert cho vận hành

### 9.1. Dashboard nên có những panel nào?

| Nhóm panel | Nội dung | Mục đích |
|---|---|---|
| Availability | `/ping`, `/health`, `/ready`, synthetic read/write | Nhìn nhanh node có thể phục vụ không |
| Process | Service state, PID changes, restart count, CPU/RSS | Phát hiện crash/restart và process bất thường |
| CPU | Total/per-core, iowait, load average | Nhận biết compute pressure và I/O wait |
| Memory | Available, swap, RSS, GC | Phát hiện memory pressure/OOM |
| Disk | Free bytes, used %, inode, growth rate | Cảnh báo sớm filesystem đầy |
| Disk I/O | Read/write latency, queue, utilization | Phân biệt capacity với performance bottleneck |
| Network | Throughput, errors, drops, probe latency | Phát hiện lỗi mạng/TLS/DNS |
| InfluxDB internal | HTTP errors, query/write rate/latency, storage/compaction | Nhận biết workload và lỗi nội bộ |
| Telegraf | Gather/write errors, buffer, last successful output | Đảm bảo chính pipeline monitoring còn hoạt động |

Đặt dashboard có host/service/environment variables để lọc node. Dùng cùng đơn vị và cùng khoảng thời gian giữa các panel liên quan.

### 9.2. Alert availability

Ví dụ chính sách ban đầu:

- `/health` hoặc `/ready` thất bại liên tục trong 2–3 lần probe: cảnh báo critical.
- `/ping` không phản hồi từ ít nhất hai vantage point: cảnh báo service/network unavailable.
- Synthetic write thành công nhưng query thất bại: cảnh báo query path hoặc auth/resource.
- Không có telemetry mới trong thời gian lớn hơn 3–5 lần scrape interval: cảnh báo monitoring pipeline stale.

Một probe lỗi đơn lẻ có thể do packet loss hoặc restart ngắn. Dùng retry/pending duration và phân biệt `connection_failed`, `timeout`, `401/403`, `404`, `5xx`.

### 9.3. Alert tài nguyên

Các ngưỡng dưới đây là điểm khởi đầu để hiệu chỉnh theo baseline, không phải giá trị mặc định của InfluxDB:

| Tín hiệu | Warning để điều tra | Critical cần hành động |
|---|---|---|
| CPU tổng | > 80–85% kéo dài 10 phút | > 95% kéo dài và latency/error tăng |
| CPU iowait | Cao hơn baseline rõ rệt | Kéo dài cùng disk latency/query timeout |
| Memory available | < 15–20% | < 5–10%, swap/OOM tăng |
| Filesystem data/WAL | > 80% used hoặc tăng nhanh | > 90–95% hoặc free bytes không đủ cho growth |
| Inode | < 15% còn lại | < 5% còn lại |
| Disk latency | Tăng gấp nhiều lần baseline | Kéo dài cùng write/query degradation |
| Network errors/drops | Tăng liên tục | Mất kết nối tới client/object storage |
| Process restart | Có restart ngoài maintenance | Restart loop hoặc process liên tục biến mất |
| File descriptors | Tiến gần giới hạn cấu hình | Cạn descriptor hoặc lỗi `too many open files` |

Không alert chỉ dựa vào CPU 85% trong một sample. Ghép với query/write latency, error rate, load average và host capacity. Disk free nên cảnh báo dựa trên cả phần trăm lẫn bytes còn lại; filesystem rất lớn có thể đạt 90% nhưng còn nhiều TB, trong khi volume nhỏ có thể hết nhanh dù phần trăm chưa cao.

### 9.4. Alert theo metric type

- Counter lỗi HTTP: tính rate/delta trong cửa sổ thời gian, chia cho tổng request nếu muốn error ratio.
- Gauge memory/disk: dùng giá trị hiện tại và trend.
- Histogram latency: tính p95/p99 từ bucket đúng cách; không lấy trung bình các bucket tùy tiện.
- Process restart counter: cảnh báo khi tăng khác 0 trong cửa sổ ngoài maintenance.
- Telemetry freshness: so sánh timestamp mới nhất với thời điểm hiện tại, không chỉ kiểm tra series có tồn tại.

### 9.5. Tránh alert storm

- Dùng pending duration để yêu cầu điều kiện tồn tại đủ lâu.
- Gộp cảnh báo cùng nguyên nhân, ví dụ disk full có thể kéo theo write errors và readiness failure.
- Dùng maintenance window khi nâng cấp/restart có kế hoạch.
- Phân tầng severity: symptom availability critical, resource warning, trend informational.
- Alert về monitoring backend và Telegraf output riêng.
- Kiểm tra alert bằng cách tạo điều kiện thử trong staging; không cố làm đầy production disk để test.

## 10. Quy trình chẩn đoán khi InfluxDB không sẵn sàng

Đi theo thứ tự từ rẻ và ít xâm lấn đến kiểm tra sâu:

1. **Xác định phạm vi:** một host, một node, toàn cluster hay chỉ một client/network path?
2. **Kiểm tra service manager:** systemd/Windows Service/container có running không? PID/restart count/exit code?
3. **Kiểm tra HTTP liveness:** gọi endpoint phù hợp edition từ localhost và từ client network.
4. **Kiểm tra readiness:** OSS 2.x `/ready`; Core 3.10.0+ và Enterprise 3.10.0+ `/ready` cho object storage. Không dùng endpoint edition khác.
5. **Kiểm tra auth:** 401/403 có thể là token thiếu/sai scope; không kết luận process unhealthy chỉ từ 403.
6. **Kiểm tra host:** disk free/inode, read-only mount, CPU, memory, swap, I/O latency, network.
7. **Đọc logs:** systemd journal, container logs, InfluxDB logs; đối chiếu timestamp với probe failure.
8. **Kiểm tra internal metrics:** HTTP errors, query/write, compaction/WAL, Go runtime hoặc storage metrics theo phiên bản.
9. **Chạy synthetic read/write:** dùng token probe và bucket/database riêng nếu service đã sẵn sàng.
10. **Khôi phục theo nguyên nhân:** giải phóng/expand storage, sửa TLS/auth/network, giảm tải query hoặc xử lý dependency; không restart liên tục nếu nguyên nhân chưa rõ.

### 10.1. Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên |
|---|---|---|
| Process không tồn tại | Crash, OOM kill, unit sai hoặc executable lỗi | Service manager, exit code, kernel log |
| Process chạy nhưng `/ping` timeout | Port bind, firewall, TLS/proxy hoặc event loop quá tải | Listen socket, local curl, CPU, logs |
| `/ping` OK nhưng `/ready` 503 | Startup chưa hoàn tất hoặc object storage không truy cập được (Core 3.10.0+/Enterprise 3.10.0+) | Readiness checks, object-store connectivity, startup logs |
| `/health` 503 ở OSS 2.x | Một health check thất bại | JSON `checks`, message và startup/storage logs |
| `/health` 404 trên InfluxDB 3 Cloud | Endpoint không được Cloud hỗ trợ | Dùng `GET /ping` |
| `/health` 403 trên Enterprise | Dùng database token không có system permission | Tạo/dùng `system:health:read` |
| `/metrics` 401 | Scraper thiếu token hoặc scheme sai | Bearer token, secret file, endpoint policy |
| `/metrics` 403 trên Enterprise | Token thiếu `system:metrics:read` | Scope system token |
| Write lỗi nhưng health OK | Token/bucket/database, payload, write path hoặc storage | Synthetic write và response body |
| Query lỗi nhưng write OK | Query token, query engine, query timeout/concurrency | Synthetic query, query metrics, logs |
| CPU thấp nhưng latency cao | Disk I/O, object storage, network hoặc lock/contention | iowait, disk latency, remote storage |
| RSS tăng đều | Cache/workload/GC hoặc memory leak | RSS, heap/runtime metrics, GC trend |
| Telegraf không có sample | Input plugin lỗi, service env/permission, output backend down | Telegraf logs, `inputs.internal`, `--test` |
| Telemetry dừng cùng InfluxDB | Monitoring backend cùng failure domain | External probe/second backend |

### 10.2. Cẩn thận khi đọc HTTP status

- `401`: thường là authentication thiếu/sai.
- `403`: đã xác thực nhưng không đủ quyền; Enterprise health endpoint có thể trả 403 cho database token.
- `404`: có thể endpoint không tồn tại trong edition (ví dụ `/health` trên InfluxDB 3 Cloud) hoặc sai path.
- `429`: rate limiting nếu có ở proxy/service layer.
- `500`/`503`: service hoặc dependency không sẵn sàng; đọc response body/logs.
- Timeout/DNS/TLS error: có thể xảy ra trước khi request đến InfluxDB.

HTTP status phải được diễn giải cùng endpoint, edition, auth policy và vị trí probe.

## 11. Lab: xây dựng bộ giám sát cho InfluxDB

### Bối cảnh

Một host Linux chạy InfluxDB OSS 2.x, Telegraf và một monitoring backend riêng. Người học sẽ kiểm tra health/readiness, scrape `/metrics`, thu thập host/process metrics và thiết kế alert.

### Bước 1 — Xác nhận phiên bản và endpoint

```bash
influxd version
curl --silent --show-error --fail http://127.0.0.1:8086/ping
curl --silent --show-error --fail http://127.0.0.1:8086/health
curl --silent --show-error --fail http://127.0.0.1:8086/ready
```

Ghi lại phiên bản và HTTP status. Nếu dùng OSS 2.10+, kiểm tra `health-auth-mode` và `hardening-enabled` để hiểu vì sao response body có thể bị rút gọn. Nếu server đang starting, `/ready` có thể trả 503; chờ startup gates hoàn tất và kiểm tra logs thay vì lập tức restart.

### Bước 2 — Xem metrics exposition

```bash
curl --silent --show-error \
  http://127.0.0.1:8086/metrics \
  --header "Authorization: Bearer $INFLUX_METRICS_TOKEN" \
  | head -n 40
```

Tìm các dòng `HELP`/`TYPE` và xác định nhóm Go runtime, HTTP API, storage, query và task. Không sao chép toàn bộ output vào log nếu có labels nhạy cảm hoặc output quá lớn.

### Bước 3 — Cấu hình Telegraf

Tạo file cấu hình chỉ chứa các plugin cần dùng:

```toml
[global_tags]
  environment = "lab"
  service = "influxdb"

[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.prometheus]]
  urls = ["http://127.0.0.1:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influx-metrics.token"

[[inputs.http_response]]
  urls = ["http://127.0.0.1:8086/health"]
  method = "GET"
  response_timeout = "3s"
  response_status_code = 200

[[inputs.http_response]]
  urls = ["http://127.0.0.1:8086/ready"]
  method = "GET"
  response_timeout = "3s"
  response_status_code = 200

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "devfs", "overlay", "squashfs"]

[[inputs.diskio]]

[[inputs.net]]

[[inputs.procstat]]
  exe = "influxd"
  properties = ["cpu", "memory"]

[[inputs.system]]

[[inputs.internal]]
  collect_memstats = true

[[outputs.influxdb_v2]]
  urls = ["https://monitoring.example.internal:8086"]
  organization = "operations"
  bucket = "infrastructure"
  token = "@{monitoring:write_token}"
```

Đây là mẫu Linux/OSS 2.x. Khai báo secret store `monitoring` và write token trước khi chạy; thay URL backend và organization/bucket bằng môi trường lab. Nếu chạy trên Windows, thay input systemd bằng `procstat.win_service`/service monitoring phù hợp. Nếu monitor InfluxDB 3, đổi input URL/auth scheme và output plugin theo edition.

### Bước 4 — Kiểm tra cấu hình Telegraf trước khi triển khai

```bash
telegraf --config /etc/telegraf/telegraf.conf --test
```

Kiểm tra metrics được thu thập, tag `host`/`environment` có mặt và không có lỗi plugin. `--test` kiểm tra gather nhưng không chứng minh output backend ghi thành công; sau đó chạy Telegraf service và kiểm tra output logs.

### Bước 5 — Tạo dashboard

Tạo các panel:

1. Health/readiness response code và response time.
2. Process CPU/RSS và restart count.
3. CPU total/iowait/load average.
4. Memory available/swap.
5. Disk free/inode cho data và WAL filesystem.
6. Disk I/O latency/throughput.
7. HTTP API/query/write metrics.
8. Telegraf gather/write errors và last successful output.

Đổi time range giữa 15 phút, 6 giờ và 7 ngày. Kiểm tra dashboard có khoảng trống dữ liệu khi agent dừng hay không.

### Bước 6 — Kiểm tra readiness và lỗi có kiểm soát

Trong môi trường lab, chỉ khi có quyền quản trị và cửa sổ bảo trì, dừng service để quan sát:

```bash
sudo systemctl stop influxdb
systemctl is-active influxdb
```

Xác nhận process/service state và HTTP probe chuyển sang fail. Sau đó khởi động lại:

```bash
sudo systemctl start influxdb
curl --silent --show-error http://127.0.0.1:8086/ready
```

Quan sát trạng thái `starting`/503 trong startup nếu có, rồi chuyển sang ready/200. Không thực hiện bài test stop service trên production.

### Bước 7 — Chuyển mô hình sang InfluxDB 3

Với Core:

- Dùng `GET /health`, `GET /ping`, `GET /metrics` trên port/API của Core.
- Dùng `Authorization: Bearer ...`.
- Dùng `GET /ready` từ Core 3.10.0; các bản cũ hơn không có endpoint này.
- Dùng host/process metrics từ Telegraf.

Với Enterprise 3.10.0+:

- Tạo system token riêng cho health, ping và metrics.
- Dùng `/ready` để kiểm tra object storage reachability.
- Không dùng database token cho `/health`/`/ping`.
- Đưa object storage latency/error vào dashboard nếu có metrics phù hợp.

Với Cloud:

- Dùng `GET /ping`; `/health` trả 404 là hành vi được tài liệu hóa.
- Theo dõi instance state và usage trong Admin UI.
- Dùng probe từ client network và synthetic read/write để kiểm tra end-to-end.
- Không cố thu thập CPU/RAM/filesystem của host managed.

## 12. Checklist vận hành định kỳ

- [ ] Đã ghi nhận edition/version chính xác và endpoint được hỗ trợ.
- [ ] Có process/service state, PID/start time và restart count.
- [ ] Có liveness probe từ localhost và từ client network.
- [ ] Có readiness probe đúng endpoint của edition.
- [ ] Có synthetic read/write probe riêng, chạy với tần suất hợp lý.
- [ ] Có Telegraf host inputs cho CPU, memory, disk, diskio, network và system.
- [ ] Có process metrics cho `influxd`/`influxdb3`.
- [ ] Linux systemd units được theo dõi bằng pattern cụ thể.
- [ ] Có scrape `/metrics` và lưu metric HELP/TYPE/version khi cập nhật server.
- [ ] Có cảnh báo disk bytes, used %, inode và disk latency.
- [ ] Có cảnh báo memory pressure, swap, OOM và process RSS.
- [ ] Có cảnh báo HTTP error/latency và query/write degradation.
- [ ] Có giám sát Telegraf agent/output và telemetry freshness.
- [ ] Monitoring backend nằm ngoài failure domain của InfluxDB đang monitor.
- [ ] Token monitoring có scope tối thiểu, được lưu trong secret store và có lịch rotation.
- [ ] Không expose `/metrics`, health details hoặc admin token ra mạng công khai.
- [ ] Alert đã được thử trong staging và có maintenance suppression.
- [ ] Runbook ghi rõ cách kiểm tra logs, service, storage, network và rollback.

## 13. Ghi nhớ và tài liệu tham khảo

- Process running, service active, HTTP liveness, readiness và functional read/write là các tín hiệu khác nhau.
- InfluxDB OSS 2.x có `/ping`, `/health`, `/ready`, `/metrics`; `/ready` trả 503 trong lúc startup/shutdown.
- InfluxDB OSS 2.10 bổ sung `health-auth-mode` và `startup-error-linger` để kiểm soát chi tiết health và chẩn đoán startup.
- InfluxDB 3 Core có `/health`, `/api/v1/health`, `/ping` và `/metrics`; `/ping` cần GET, không dùng HEAD. `/ready` được bổ sung từ Core 3.10.0 để kiểm tra object storage.
- InfluxDB 3 Enterprise 3.10.0+ cũng có `/ready`; system token `system:health:read`, `system:ping:read`, `system:metrics:read` dùng đúng endpoint tương ứng.
- InfluxDB 3 Core/Enterprise có System Metrics Plugin tùy chọn; plugin cần Processing Engine và Python packages, đồng thời ghi metrics vào chính InfluxDB nên không thay thế probe/process monitoring bên ngoài.
- InfluxDB 3 Cloud không hỗ trợ `/health`; dùng `/ping`, Admin UI (CPU/memory theo component, ingest/query, storage và object-store requests) và synthetic client probe. Không có quyền giám sát PID, filesystem hoặc disk I/O của managed host.
- Telegraf `inputs.prometheus` scrape `/metrics`; `inputs.http_response` kiểm tra status/response time; `procstat`, `systemd_units` và host inputs cung cấp process/service/resource metrics.
- Theo dõi cả capacity lẫn performance: disk free/inode và disk latency; memory available/swap và process RSS; CPU utilization và iowait.
- Gửi telemetry tới monitoring backend độc lập để vẫn quan sát được khi InfluxDB bị lỗi.
- Dùng `HELP`/`TYPE` và metrics của đúng phiên bản; không giả định tên metric ổn định giữa TSM/OSS 2.x và InfluxDB 3.

Tài liệu chính thức:

1. [InfluxDB OSS 2 — Health API](https://docs.influxdata.com/influxdb/v2/api/health/) — trạng thái pass/fail, HTTP 200/503 và health checks.
2. [InfluxDB OSS 2 — Ready API](https://docs.influxdata.com/influxdb/v2/api/ready/) — readiness khi startup, HTTP 200/503.
3. [InfluxDB OSS 2 — Metrics API](https://docs.influxdata.com/influxdb/v2/api/metrics/) — Prometheus exposition endpoint.
4. [InfluxDB OSS 2 — System information endpoints](https://docs.influxdata.com/influxdb/v2/api/system-information-endpoints/) — `/ping` và `/ready`.
5. [InfluxDB OSS 2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — `health-auth-mode`, `startup-error-linger` và hardening.
6. [InfluxDB OSS 2 — Internal metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — nhóm BoltDB, Go runtime, HTTP API, query, storage và tasks.
7. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/) — `/health`, `/api/v1/health`, `/ping`, `/metrics`.
8. [InfluxDB 3 Core — Authentication](https://docs.influxdata.com/influxdb3/core/api/authentication/) — Bearer/Token authentication theo API.
9. [InfluxDB 3 Enterprise — Server information](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/) — health, ping và metrics endpoints.
10. [InfluxDB 3 Enterprise — Create a resource token](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/) — system token permissions cho health, ping và metrics.
11. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — Core 3.10.0 giới thiệu `GET /ready` để kiểm tra khả năng truy cập object storage; Enterprise bao gồm các thay đổi Core.
12. [InfluxDB 3 Cloud — Server information](https://docs.influxdata.com/influxdb3/cloud/api/server-information/) — Cloud dùng `/ping`, không hỗ trợ `/health`.
13. [Telegraf — Prometheus input](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) — scrape Prometheus metrics và Bearer token file.
14. [Telegraf — HTTP Response input](https://docs.influxdata.com/telegraf/v1/input-plugins/http_response/) — status code, response time, timeout và TLS.
15. [Telegraf — Procstat input](https://docs.influxdata.com/telegraf/v1/input-plugins/procstat/) — theo dõi CPU/memory/process theo executable, unit hoặc service.
16. [Telegraf — Systemd Units input](https://docs.influxdata.com/telegraf/v1/input-plugins/systemd_units/) — trạng thái systemd trên Linux.
17. [Telegraf — CPU input](https://docs.influxdata.com/telegraf/v1/input-plugins/cpu/) — CPU theo core và tổng.
18. [Telegraf — Disk I/O input](https://docs.influxdata.com/telegraf/v1/input-plugins/diskio/) — lưu lượng và timing thiết bị lưu trữ.
19. [Telegraf — Monitor system metrics](https://docs.influxdata.com/telegraf/v1/examples/monitor-system-metrics/) — cấu hình CPU, memory, disk, network và output InfluxDB 3.
20. [Telegraf — InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — gửi host metrics tới InfluxDB 3.
21. [InfluxDB 3 Core — System Metrics Plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/system-metrics/) — scheduled collection cho CPU, memory, disk và network.
22. [InfluxDB 3 Enterprise — System Metrics Plugin](https://docs.influxdata.com/influxdb3/enterprise/plugins/library/official/system-metrics/) — cấu hình collector tài nguyên máy chủ trong Enterprise.
23. [InfluxDB 3 Cloud — Monitor your instance](https://docs.influxdata.com/influxdb3/cloud/admin/monitor-instance/) — Overview, CPU/memory theo component, ingest/query, storage và object-storage requests.
