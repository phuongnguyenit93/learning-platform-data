# Cập nhật Engine và đánh giá tác động đến container đang chạy

Một máy chủ đang chạy API, worker và database bằng Docker. Nhóm vận hành cần nâng cấp Docker Engine để nhận bản vá bảo mật, nhưng dịch vụ phải duy trì tính sẵn sàng và không được mất dữ liệu. Người quản trị gõ `sudo systemctl restart docker`, thấy Docker CLI tạm thời mất kết nối rồi tự hỏi: **Các tiến trình trong container có bị dừng? Cổng đã publish có ngừng phục vụ? `restart: always` có bảo đảm không downtime? Nếu bật `live-restore`, liệu có thể nâng cấp mọi thành phần mà không ảnh hưởng ứng dụng?**

Không có một câu trả lời chung cho mọi lần “cập nhật Docker”. Việc **chỉ nâng cấp CLI**, **reload cấu hình của `dockerd`**, **khởi động lại daemon**, **nâng cấp package Docker Engine và `containerd`**, **đổi storage/network settings**, **cập nhật Docker Desktop** hoặc **reboot kernel/host** là những sự kiện khác nhau, có phạm vi tác động khác nhau. Một container giữ nguyên PID sau khi daemon trở lại cũng chưa chứng minh rằng toàn bộ quá trình không có mất gói mạng, không mất logs hoặc không làm hỏng giao dịch dữ liệu.

Bài thuộc chương **Vận hành Docker Engine** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Mục tiêu là xây dựng quy trình đánh giá rủi ro và nâng cấp có bằng chứng trong hệ sinh thái Docker Engine, container, image, volumes, networks, BuildKit, Compose, resource limits và bảo mật chuỗi cung ứng.

Sau bài này, người học có thể:

- Phân biệt vòng đời **Docker CLI, `dockerd`, `containerd`, container shim và tiến trình ứng dụng**.
- Hiểu khả năng, điều kiện và giới hạn của **live restore** và **restart policy**.
- Lập danh sách workload, dependency, dữ liệu, published ports, phiên bản và điểm rollback trước cập nhật.
- Thực hiện dry-run/canary trong **VM thử nghiệm riêng**, không phá workload đang được người khác sử dụng.
- Xác minh container có tiếp tục chạy hay phải khởi động lại, đồng thời kiểm tra dữ liệu, kết nối mạng, healthcheck, logging và các ứng dụng phụ thuộc.
- Thiết kế bảo trì có kế hoạch cho Compose single-host, Swarm hoặc môi trường Docker Desktop/rootless mà **không hứa hẹn zero downtime khi chưa có bằng chứng**.

## 1. “Cập nhật Docker” là cập nhật thành phần nào?

Từ “Docker” có thể chỉ nhiều chương trình và đối tượng:

| Thành phần | Vai trò | Tác động thường cần đánh giá khi cập nhật |
| --- | --- | --- |
| Docker CLI (`docker`) | Gửi lệnh tới Docker API | Tương thích client/server API; không tự nâng cấp daemon |
| Compose CLI plugin | Hợp nhất Compose model, gọi Docker API | Khác biệt parse/merge/config và hành vi triển khai |
| Buildx/BuildKit | Build image, quản lý cache và build workers | Build cache, Dockerfile frontend, provenance và secret mounts |
| Docker daemon (`dockerd`) | Quản lý containers, images, networks, volumes và API | API gián đoạn khi daemon reload/restart; tác động tới container tùy cấu hình |
| `containerd` | Quản lý lifecycle của container runtime và image tasks | Thay đổi runtime có thể làm gián đoạn workloads; không bảo đảm giống restart riêng `dockerd` |
| Container shim/runtime | Hỗ trợ vòng đời các tiến trình container | Cách duy trì tiến trình qua daemon interruption phụ thuộc thành phần/runtime |
| Linux kernel/cgroups/namespaces | Thực thi cô lập, mạng, giới hạn tài nguyên | Reboot/kernel/cgroup changes có thể dừng toàn bộ container |
| Networking stack | Bridges, firewall/NAT, DNS, drivers, CNI/plugin tùy môi trường | Có thể mất kết nối hoặc thay chính sách reachability |
| Storage driver/volume backend | Image layers và dữ liệu gắn ngoài | Tương thích driver, mounting, filesystem và tính bền dữ liệu |
| Docker Desktop | Sản phẩm gồm ứng dụng, Linux VM/WSL integration và Engine | Cập nhật có thể restart VM, ảnh hưởng tất cả Linux containers |
| Ứng dụng trong image | Tiến trình nghiệp vụ trong container | **Không tự cập nhật** chỉ vì Docker Engine được nâng cấp |

**Quy tắc đầu tiên:** ghi rõ thành phần nào sẽ bị thay, phiên bản trước/sau, services nào có thể bị restart và cơ chế thực thi maintenance của hệ điều hành. Không dùng câu “nâng Docker không ảnh hưởng container” như một bảo đảm chung.

## 2. Kiến trúc: daemon không đồng nghĩa tiến trình ứng dụng

Một mô hình đơn giản cho Linux Engine:

```mermaid
flowchart TD
    CLI["Docker CLI / Compose"] -->|"Docker API"| D["dockerd"]
    D --> C["containerd"]
    C --> SHIM["Container shim / OCI runtime"]
    SHIM --> PROC["Process trong container"]
    PROC --> K["Linux kernel: namespaces, cgroups, networking"]
    D --> IMG["Image/content metadata"]
    D --> NET["Bridge, network/port configuration"]
    D --> VOL["Volume lifecycle"]
```

Thực tế nhiều cơ chế và tiến trình có thể khác theo phiên bản Engine, runtime và platform. Sơ đồ nhằm phân biệt **control plane** với **tiến trình workload**.

- **Control plane:** CLI/daemon tạo, dừng, inspect, attach, build, đổi networks và quản lý objects.
- **Data plane:** process ứng dụng xử lý HTTP, ghi dữ liệu, gửi packets theo tài nguyên kernel hiện có.
- **Persistent state:** database records, volumes hoặc external storage có vòng đời và cơ chế khôi phục riêng.

Một daemon tạm thời không trả lời API **không nhất thiết** có nghĩa tiến trình ứng dụng đã bị kill. Ngược lại, việc ứng dụng còn chạy **không chứng minh** mọi chức năng quản lý, log, attach hoặc mạng tiếp tục hoạt động giống trước.

### Vì sao không thể chỉ xem `docker ps`?

Trong lúc `dockerd` không sẵn sàng:

```bash
docker ps
```

có thể thất bại vì Docker CLI không kết nối được daemon, dù một số tiến trình container vẫn đang chạy. Phải dùng các chỉ số **ngoài Docker API** như HTTP probes, external monitoring, host process inspection hoặc telemetry của ứng dụng để phân biệt:

```text
Docker API unavailable
          ≠
Application unavailable
```

Nhưng hai trạng thái **có thể đồng thời xảy ra** nếu daemon restart làm container dừng.

## 3. Ma trận sự kiện và kỳ vọng tác động

| Sự kiện | Docker API | Container đang chạy | Điều cần xác minh |
| --- | --- | --- | --- |
| Chỉ đổi Docker CLI binary | Daemon có thể vẫn hoạt động | Thường không có thay đổi lifecycle trực tiếp | API compatibility, plugin versions |
| `dockerd` reload một cấu hình được hỗ trợ | Có thể gián đoạn quản lý rất ngắn | Thường không chủ đích stop containers | Field có được reload, logs và network |
| Restart `dockerd` không có live restore | Không sẵn sàng trong khoảng restart | **Có thể bị dừng rồi khởi động lại** theo daemon/restart policy | PID, StartedAt, RestartCount, HTTP downtime |
| Restart `dockerd` có live restore tương thích | API tạm không sẵn sàng | **Có thể tiếp tục chạy** như một process | End-to-end traffic, logs, daemon reconnect |
| Nâng cấp package `dockerd` | Có thể restart service | Tùy live restore và package scripts | Runtime dependencies, daemon config |
| Nâng cấp `containerd`/shim/runtime | Có thể gián đoạn nhiều lớp | **Không mặc định không downtime** | Version compatibility, task/shim behavior |
| Thay network/bridge/storage config | Có thể yêu cầu restart | Live restore có thể không khôi phục quản lý đúng | Port maps, overlay, networks, volumes |
| Reboot host hoặc VM | Không sẵn sàng | **Các tiến trình container bị dừng** | Restart after boot, data integrity, readiness |
| Docker Desktop upgrade | VM/Engine có thể restart | Có nguy cơ dừng containers | Desktop release notes, VM lifecycle |
| `docker compose up -d` sau cập nhật | API hoạt động nếu daemon lên | Có thể tạo/recreate nếu model thay đổi | Image/config diff và service availability |

Bảng chỉ nêu **xu hướng và nguy cơ**, không thay tài liệu tương thích của đúng phiên bản, hệ điều hành, runtime và bản vá đang áp dụng.

## 4. Vì sao phải phân biệt `reload` và `restart`?

Ở môi trường Linux dùng systemd, những lệnh sau có mục đích khác nhau:

```bash
sudo systemctl reload docker
```

```bash
sudo systemctl restart docker
```

```bash
sudo systemctl daemon-reload
```

- `reload docker` yêu cầu service nạp lại **những trường cấu hình hỗ trợ dynamic reload**, thường qua tín hiệu do systemd service khai báo. Không phải mọi cấu hình Docker đều được phép đổi khi daemon đang chạy.
- `restart docker` dừng rồi khởi động lại service daemon theo unit/systemd policy; đây là sự kiện phải đánh giá tác động container.
- `daemon-reload` yêu cầu **systemd** nạp lại unit files/drop-ins, **không phải** một lệnh khởi động lại hay cấu hình lại `dockerd`.

### Không đoán cờ nào reload được

Ví dụ đổi logging defaults, registry settings, bridge address, storage driver hoặc các daemon flags có thể có yêu cầu áp dụng khác nhau tùy phiên bản. Một số giá trị không thể thay an toàn bằng HUP khi containers đang chạy.

Quy trình đúng:

1. Đọc tài liệu và release notes cho **phiên bản Engine cụ thể**.
2. Kiểm tra daemon startup flags và `/etc/docker/daemon.json` có xung đột không.
3. Validate JSON/config nếu bản `dockerd` hỗ trợ.
4. Chỉ reload thuộc tính được tài liệu xác nhận.
5. Xác minh cấu hình **thực sự được áp dụng** qua Docker API và daemon logs.
6. Nếu cần restart, lên kế hoạch như một thay đổi có nguy cơ downtime.

**Không chạy `restart docker` trên host production chỉ để xem một option có hiệu lực hay chưa.**

## 5. Live restore là gì?

Docker Engine trên môi trường hỗ trợ có tùy chọn daemon:

```json
{
  "live-restore": true
}
```

Ý nghĩa: khi **Docker daemon tạm dừng hoặc không sẵn sàng**, Docker có thể cho phép những **standalone containers** đã chạy tiếp tục thực thi mà không bị dừng theo cơ chế daemon shutdown thông thường.

```mermaid
sequenceDiagram
    participant Client as Client / Monitoring
    participant API as dockerd
    participant Shim as containerd / shim
    participant App as Application process
    Client->>API: Docker API request
    API->>Shim: Container lifecycle request
    Note over API: Daemon dừng/tạm không có
    Client--xAPI: API tạm thời không kết nối được
    Note over Shim,App: Với live restore phù hợp, process có thể tiếp tục chạy
    Client->>App: HTTP trực tiếp tới published endpoint
    App-->>Client: HTTP response nếu network vẫn ổn
    Note over API: Daemon khởi động và reconnect khi được hỗ trợ
    Client->>API: docker ps / inspect
```

**Live restore không phải high availability:** nó chỉ giải quyết một phần rủi ro khi daemon mất sẵn sàng. Nó không thay load balancer, replicas, failover host, backup hay chiến lược rolling upgrade.

### Những giới hạn cốt lõi

- Không bảo vệ workload trước **host/VM reboot, kernel panic, power loss**.
- Không bảo đảm qua **mọi lần thay phiên bản `containerd`/shim/runtime**, thay đổi cấu hình lớn hoặc nhảy qua các phiên bản Engine xa nhau.
- Không bảo đảm daemon có thể reconnect đến mọi container nếu các tùy chọn daemon thay đổi không tương thích.
- Không duy trì quyền thao tác CLI/Compose trong lúc daemon không trả lời API.
- Không bảo đảm logging/attach hoạt động liên tục; pipeline log có thể bị block nếu buffer liên quan đầy.
- Không nâng cấp image hoặc ứng dụng đang chạy.
- Không phải cơ chế availability cho **Swarm services**; service orchestration có những quy tắc khác.
- Không tự tạo replicas khi host quá tải hoặc tiến trình ứng dụng chết.

**Câu nói đúng:** bật live restore có thể giảm gián đoạn của standalone containers khi **chỉ daemon bị thay và các điều kiện tương thích được đáp ứng**, nhưng phải kiểm chứng bằng lưu lượng thật trên môi trường tương ứng.

## 6. Cách kiểm tra live restore đang được bật hay chưa

Các lệnh **đọc trạng thái**:

```bash
docker version
docker info
```

Trên Docker CLI hỗ trợ Go template của Info:

```bash
docker info --format '{{.LiveRestoreEnabled}}'
```

Kỳ vọng giá trị `true` hoặc `false` theo Engine được kết nối. Nếu field không tồn tại hoặc phiên bản khác, dùng `docker info` và xem phần tương ứng thay vì tự đoán.

### Kiểm tra đúng Docker context

```bash
docker context show
docker context ls
```

Lệnh `docker info` nói về **daemon đang được chọn**; nó không nhất thiết là daemon trên laptop đang chạy terminal. Đặc biệt nếu có remote context qua SSH/TCP hoặc Docker Desktop, cần xác định **đúng host cần bảo trì**.

### Cấu hình khác với trạng thái thực

Một file `/etc/docker/daemon.json` chứa:

```json
{
  "live-restore": true
}
```

không đủ chứng minh daemon đang sử dụng giá trị đó. Có thể:

- Daemon chưa reload/restart.
- Daemon được khởi chạy với một config file khác.
- Có flags xung đột hoặc option không hỗ trợ.
- Bạn đang kiểm tra một Engine **khác Docker context**.
- Engine không phải Linux standalone mode mà bài lab hướng tới.

Vì vậy phải xác minh qua `docker info` trên daemon thật.

## 7. Bật live restore: hiểu rõ thay đổi daemon configuration

Ở một Docker Engine Linux dùng cấu hình daemon mặc định, khóa:

```json
{
  "live-restore": true
}
```

thường nằm trong `/etc/docker/daemon.json`. **Đừng ghi đè toàn bộ file hiện tại** bằng đúng khối JSON này vì có thể xóa registry mirrors, daemon socket settings, logging policy, rootless/data-root config hoặc các thiết lập mạng/bảo mật đang có.

Ví dụ file có nhiều trường:

```json
{
  "live-restore": true,
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Đây chỉ là **cấu trúc minh họa**. Không copy nó vào production khi chưa xem logging driver policy. Chỉ cập nhật field được duyệt và giữ nguyên các field khác.

### Validate theo phiên bản

Trên bản `dockerd` hỗ trợ:

```bash
sudo dockerd --validate --config-file=/etc/docker/daemon.json
```

Lệnh kiểm tra không khởi động một daemon mới theo ý định của chế độ validation, nhưng khả năng hỗ trợ/kiểm tra đầy đủ phụ thuộc phiên bản. Nó cũng không thay việc kiểm tra **xung đột với flags trong systemd service** và tương thích cấu hình trong thực tế.

Nếu bản Engine cho phép reload option này, có thể dùng quy trình reload daemon được phê duyệt trên máy thử nghiệm; **phải đo lại `docker info`** để xác nhận. Với thay đổi không thể reload, cần maintenance window để restart.

### Những nơi không nên áp dụng nguyên mẫu

- Docker Desktop: cập nhật/khởi động Engine qua ứng dụng/VM, không giả định `systemctl` trên host macOS/Windows.
- Rootless Docker: config có thể nằm trong home của user, service có thể là user-level systemd.
- Swarm services: cần quy trình orchestration, không dựa vào live restore cho rollout.
- Managed/container platforms: cấu hình Engine có thể do bên cung cấp quản lý; không tự sửa.

## 8. Live restore không đồng nghĩa restart policy

Một container có thể được chạy với:

```bash
docker run -d \
  --restart unless-stopped \
  --name example-worker \
  alpine:3.21 \
  sleep 3600
```

`--restart unless-stopped` là **chính sách khởi động lại container trong các điều kiện được Docker áp dụng**, không phải cơ chế giữ tiến trình chạy không gián đoạn trong lúc daemon dừng.

| Câu hỏi | Live restore | Restart policy |
| --- | --- | --- |
| Mục tiêu | Giữ process container đang chạy qua một số daemon outages | Khởi động lại container khi thỏa điều kiện |
| Giữ nguyên process/PID? | Có thể, trong trường hợp được hỗ trợ | **Không**, nếu process đã dừng và phải start lại |
| Có thể có downtime? | **Có**, không bảo đảm network/log/host | **Có**, vì có giai đoạn process dừng và startup |
| Tác dụng với host reboot? | Không giữ tiến trình qua reboot | Có thể giúp start lại sau boot theo policy |
| Có tác dụng khi app bị lỗi thoát? | Không phải cơ chế tự sửa app | Tùy policy, có thể restart |
| Đảm bảo readiness? | Không | Không |
| Đảm bảo database integrity? | Không | Không |

### Những chính sách thường thấy

```text
no
on-failure[:max-retries]
always
unless-stopped
```

- `no`: không tự restart theo restart policy.
- `on-failure`: thường restart khi process exit khác 0 theo các điều kiện áp dụng; không phải chính sách khởi động lại mọi container sau reboot.
- `always`: thường khởi động lại theo daemon policy, nhưng lệnh dừng thủ công có quy tắc riêng cho đến khi daemon được restart hoặc container được start lại.
- `unless-stopped`: tương tự cơ chế restart cho workload bình thường, nhưng tôn trọng trạng thái bị dừng trước đó theo semantics của Docker.

**Chi tiết phụ thuộc phiên bản/runtime và tình huống dừng.** Không chuyển mọi production container sang `always` chỉ vì sợ upgrade; hãy xác định hành vi mong muốn khi host reboot, app crash, operator stop và maintenance.

## 9. Container vẫn chạy không có nghĩa workload vẫn khỏe

Sau khi Engine được nâng cấp, một container có thể báo:

```text
State.Status = running
State.Running = true
```

nhưng ứng dụng thực vẫn không hoạt động đúng do:

- TCP listener đã mất route/firewall hoặc backend DNS lỗi.
- Database không sẵn sàng hoặc schema không tương thích.
- Application thread bị block vì logging output/buffer.
- Resource limits thay đổi tác động tới memory/CPU pressure.
- Network plugin hoặc volume driver mất kết nối.
- Healthcheck command đang thất bại.
- TLS/certificate/mTLS phụ thuộc host time, trust store hoặc network.
- Kết nối đến registry/messaging broker chậm hoặc bị firewall đổi rules.
- Container còn process PID 1 nhưng đã deadlock.

### Bốn lớp bằng chứng cần theo dõi

| Lớp | Ví dụ đo |
| --- | --- |
| Host/daemon | `systemctl status docker`, daemon journal, Docker API response |
| Container lifecycle | Container ID, `.State.Pid`, `.State.StartedAt`, `.RestartCount` |
| Data plane | HTTP/TCP health từ ngoài daemon, request success/error, latency |
| Dữ liệu/phụ thuộc | Database transaction, volume integrity, queue lag, upstream/downstream |

**Không kết luận “zero downtime” chỉ bằng ảnh chụp `docker ps` sau maintenance.** Nếu SLO yêu cầu không gián đoạn, phải có probe liên tục và định nghĩa rõ các ngưỡng lỗi/latency.

## 10. Những yếu tố khiến live restore không đủ

Có ba nhóm đặc biệt quan trọng.

### 10.1. Thay đổi cấu hình daemon lớn

Ví dụ thay storage driver hoặc địa chỉ bridge có thể làm daemon mới không quản lý lại trạng thái cũ theo dự kiến. Docker có những giới hạn reconnect khi daemon options thay đổi. Khi bảo trì network/data-root/storage, hãy coi đó là **migration có kế hoạch**, không chỉ reload daemon.

### 10.2. Thay đổi runtime dependencies

Gói Docker Engine trên Linux có thể phụ thuộc vào `containerd.io`, `runc` và các tiến trình shim. Một package upgrade có thể làm các services liên quan được restart hoặc thay runtime state. **Không suy luận `live-restore` bảo vệ một cách tuyệt đối nếu package script cùng lúc thay `containerd`/shim.**

### 10.3. Logging khi daemon không sẵn sàng

Với một số cơ chế logging/attach, dữ liệu stdout/stderr có thể đi qua pipeline mà Docker daemon quản lý. Khi daemon bị tạm dừng lâu, buffer có thể đầy và process ghi logs có thể **bị block** hoặc ứng dụng có thể chịu ảnh hưởng gián tiếp.

Nếu app viết log tốc độ cao, cần test thời gian daemon outage đủ dài và đo ứng dụng, không chỉ kiểm tra HTTP một lần ngay lúc restart.

### 10.4. Swarm hoặc orchestrator

Swarm service tasks có cơ chế reconciliation/scheduling; live restore dành cho standalone containers không thay hoạch định node drain, replica placement, rescheduling và service health.

**Nguyên tắc:** một sự kiện nâng cấp càng nhiều lớp cùng lúc, giả định “giữ nguyên tất cả container” càng ít đáng tin.

## 11. Phân loại rủi ro theo workload

Trước maintenance, lập danh sách:

| Workload | Khả năng chịu gián đoạn | Trạng thái dữ liệu | Chiến lược |
| --- | --- | --- | --- |
| Stateless HTTP API, nhiều replicas trên nhiều hosts | Có thể chịu mất một node nếu đủ capacity | External DB/cache | Rolling host maintenance, LB health |
| Stateless API chỉ có một container trên một host | Thường có nguy cơ downtime | External DB | Maintenance window hoặc thêm standby |
| Worker xử lý hàng đợi | Có thể retry nhưng phải idempotent | Queue/external state | Drain jobs, ack/visibility timeout |
| Database một node dùng volume local | **Rủi ro cao** | Persistent volume/WAL | Backup/restore test, downtime/HA plan |
| Local cache | Có thể mất tùy chính sách | Cache data | Đánh giá warmup và failover |
| Reverse proxy duy nhất | Điểm lỗi duy nhất | Config/certs | Redundant ingress hoặc outage window |
| Container quan sát/log collector | Mất telemetry gây mù giám sát | Buffer/remote store | Out-of-band monitoring, retention |
| Registry/private builder trên host | Có thể chặn deploy/build | Images/cache | Maintenance schedule, artifact backup |

Đối với mỗi service, hỏi: **Có replica dự phòng ở host khác không? Đã test failover chưa? Dữ liệu nào vẫn phải nhất quán? Healthcheck có phản ánh readiness không?**

Nếu chỉ có một host và một container, **không nên cam kết zero downtime chỉ dựa vào live restore**. Có thể giảm rủi ro nhưng thiếu fault domain độc lập.

## 12. Kiểm kê phiên bản, context và plugin trước khi nâng cấp

Các lệnh read-only phổ biến:

```bash
docker context show
docker version
docker info
docker compose version
docker buildx version
```

Ghi lại:

- Client version và Server/Engine version.
- Client/server API versions và mức tương thích.
- Docker context/host/socket.
- Compose plugin và Buildx plugin versions.
- Docker root dir/data-root, storage driver, cgroup driver/version.
- Logging driver mặc định.
- Network drivers/volume plugins đang dùng.
- Rootless mode hoặc Docker Desktop/VM mode.
- Live restore hiện bật hay chưa.
- Container runtime information trong Engine info.

### Vì sao tương thích API quan trọng?

CLI/Compose là **client** nói chuyện với daemon qua API. Nếu chỉ nâng CLI trước daemon hoặc CI dùng client cũ với server mới, một số lệnh có thể:

- Bị từ chối vì API version không được hỗ trợ.
- Thiếu tính năng mới.
- Diễn giải khác Compose config/build options.
- Gây lỗi automation dù containers vẫn chạy.

**Không cần nâng mọi client cùng lúc, nhưng phải kiểm tra matrix tương thích của bản phát hành và chạy smoke tests cho workflow thực**, như `compose config`, `ps`, `pull`, `build`, `inspect` và deployment automation.

## 13. Kiểm kê containers và cấu hình thực tế

Đừng chỉ nhìn tên service trong Compose file. Trạng thái triển khai thực có thể khác model sau nhiều lần thay đổi.

Các lệnh **chỉ đọc**:

```bash
docker ps --no-trunc
docker ps -a
docker stats --no-stream
docker system df
docker network ls
docker volume ls
```

Kiểm tra container cụ thể:

```bash
docker inspect --format \
  'id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}} imageID={{.Image}}' \
  CONTAINER_NAME
```

Và:

```bash
docker inspect --format \
  'restartPolicy={{json .HostConfig.RestartPolicy}} mounts={{json .Mounts}} ports={{json .NetworkSettings.Ports}}' \
  CONTAINER_NAME
```

`CONTAINER_NAME` là placeholder. **Docker inspect có thể hiển thị thông tin nhạy cảm**, nhất là environment, mounts và labels. Không lưu toàn bộ output vào issue/CI logs công khai.

### Các dấu hiệu drift

- Image tag đã đổi nhưng container vẫn dùng image ID cũ.
- Published port thực tế không còn khớp Compose files.
- Container có bind mount vào path host đã bị di chuyển.
- Restart policy được thay bằng lệnh thủ công không phản ánh file deployment.
- Volume name khác vì Compose project name thay đổi.
- Network plugin cũ hoặc firewall rules bị sửa ngoài Docker.
- Container có exit/restart count tăng trước maintenance.

**Ghi baseline trước khi thay** giúp phân biệt lỗi đã tồn tại với lỗi phát sinh từ upgrade.

## 14. Storage và dữ liệu: backup không đồng nghĩa copy image

Docker có nhiều lớp dữ liệu:

```text
Image layers         → artifact có thể pull/rebuild bằng digest
Container writable   → dữ liệu tạm gắn với một container cụ thể
Named volumes        → dữ liệu có lifecycle ngoài container
Bind mounts          → dữ liệu trên Docker host
External storage     → database/object/NFS/CSI/volume driver khác
Daemon data-root     → metadata của Engine, image/container state, volume backend
```

Cần lập kế hoạch riêng cho từng loại.

### Trước nâng cấp

1. Xác định database, upload, queue, state và nơi chứa dữ liệu thật.
2. Thực hiện **backup nhất quán với ứng dụng**: DB dump/snapshot được phối hợp với WAL/quiesce khi cần.
3. Kiểm tra khả năng **restore** trên môi trường tách biệt, không chỉ kiểm tra file backup tồn tại.
4. Ghi volume IDs/names, mount target, encryption/ACL và cơ chế shared storage.
5. Lưu cấu hình deployment, Dockerfile/image digests và daemon/service options qua kênh được kiểm soát.
6. Xem tương thích storage driver, filesystem và data-root khi đổi Engine/kernel.
7. Lập rollback plan nếu package downgrade không được hỗ trợ do metadata/runtime đã thay.

**Không backup volume bằng cách mặc định `cp -a /var/lib/docker` trong lúc Engine đang ghi dữ liệu.** Sao chép raw Docker data-root có thể không nhất quán và không phải phương pháp database backup an toàn. Đừng thay đổi trực tiếp nội dung internal metadata dưới `/var/lib/docker` để “sửa” upgrade.

### Xóa nhầm dữ liệu là một rủi ro maintenance

Tránh các lệnh như:

```bash
docker system prune --all --volumes
docker compose down -v
docker volume prune
```

trong quy trình cập nhật Engine nếu không có một thay đổi dọn dẹp **riêng được phê duyệt**. Chúng không phải bước nâng cấp bắt buộc và có thể xóa dữ liệu/artifacts cần rollback.

## 15. Image pinning và khả năng rollback

Cập nhật Docker Engine **không tự nâng cấp image ứng dụng**. Dù tag `latest` ngoài registry thay đổi, container đang chạy vẫn dùng image đã được tạo từ artifact trước đó.

Ví dụ:

```bash
docker inspect --format '{{.Image}}' CONTAINER_NAME
```

trả về image ID thực gắn với container. Khi triển khai mới, để tránh nhầm tag mutable có thể tham chiếu image qua digest được phê duyệt:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<DIGEST_DA_XAC_MINH>
```

`<DIGEST_DA_XAC_MINH>` chỉ là placeholder, không được copy nguyên để chạy.

### Hai kiểu rollback khác nhau

- **Rollback ứng dụng:** triển khai lại image digest/Compose model đã hoạt động và khôi phục dữ liệu nếu migration yêu cầu.
- **Rollback Docker Engine:** quay về daemon/runtime/package trước đó, phụ thuộc khả năng tương thích state, driver và package scripts.

Rollback Engine **không phải lúc nào chỉ là cài lại phiên bản cũ**. Nếu metadata/storage format đã thay, downgrade có thể không được hỗ trợ hoặc làm hệ thống lỗi nặng hơn. Cần tham khảo release notes, test trên VM và dự phòng restore/migrate host khi cần.

## 16. Network và firewall sau nâng cấp

Docker Engine có thể quản lý bridge interfaces, network namespaces, published ports, firewall/NAT chains và DNS trong container. Một cập nhật Engine hoặc host firewall có thể ảnh hưởng reachability ngay cả khi PID ứng dụng không đổi.

### Những tình huống cần kiểm tra

| Tình huống | Dấu hiệu có thể thấy |
| --- | --- |
| Bridge interface hoặc subnet thay đổi | Container-to-container hoặc outbound routing lỗi |
| Firewall backend/iptables/nftables policy đổi | Host port publish không còn truy cập từ client |
| IP forwarding/firewall host thay đổi | Container ra Internet hoặc NAT thất bại |
| Network plugin/overlay lỗi | Service discovery hoặc cross-host traffic bị mất |
| DNS configuration thay đổi | Container resolve hostnames lỗi |
| IPv4/IPv6 behavior đổi | Client trên một IP family không kết nối được |
| Proxy/reverse proxy chưa ready | HTTP 502/503 dù container chính báo running |
| Host reboot và ephemeral port/network state mất | Connections phải được thiết lập lại |

### Kiểm tra theo chiều traffic

```text
Client → host published port → container process
Container A → Docker network DNS → Container B
Container → gateway/NAT → external service
External dependency → return path
```

Cần test **cả inbound lẫn outbound** trên môi trường đích, không chỉ `curl localhost` của một container. Trong môi trường có LB, cần test từ **outside host** để phát hiện firewall/route problems.

## 17. Logging và observability khi dockerd mất kết nối

Cấu hình logging driver và output pattern của ứng dụng có thể quyết định mức rủi ro trong lúc daemon không sẵn sàng.

### Tại sao log throughput quan trọng?

Khi `dockerd` tạm thời không nhận logs và cơ chế buffering có giới hạn, một ứng dụng ghi stdout/stderr liên tục có thể gặp hiện tượng backpressure. Nó có thể:

- Bị block ở thao tác ghi log.
- Tăng request latency.
- Kéo theo timeouts/upstream errors.
- Không tạo được logs trong khoảng thời gian cần điều tra.
- Gây ấn tượng container “vẫn running” nhưng workload không còn đáp ứng SLO.

Các chi tiết phụ thuộc logging driver, daemon/container runtime, chế độ log delivery và version. Không áp dụng một con số buffer chung cho mọi Engine.

### Bằng chứng cần thu

- External request latency/error rate trước–trong–sau daemon restart.
- Thời điểm mất/khôi phục Docker API.
- Application logs/metrics từ pipeline ngoài Docker API nếu có.
- Journal của Docker daemon và containerd.
- RestartCount/StartedAt và health history.
- Dung lượng/retention logs, disk pressure.

**Không để cả việc quan sát lẫn ứng dụng chỉ phụ thuộc một daemon đang được nâng cấp.** Với workload quan trọng nên có monitoring ngoài host.

## 18. Cgroups, resource limits và container runtime

Một phiên bản Docker Engine/kernel mới có thể thay hành vi quan sát hoặc áp dụng resource constraints khi host đổi cgroup mode/runtime.

Các tham số cần xem:

```text
Memory limits
CPU quotas / cpuset
PIDs limit
OOM-kill behavior
Cgroup driver/version
Ulimits
Seccomp/AppArmor/SELinux
User namespaces / rootless
```

Trong Docker CLI:

```bash
docker info
docker stats --no-stream
```

Kiểm tra một container:

```bash
docker inspect --format \
  'memory={{.HostConfig.Memory}} nanoCpus={{.HostConfig.NanoCpus}} pidsLimit={{.HostConfig.PidsLimit}}' \
  CONTAINER_NAME
```

**Có trong manifest chưa chắc đã được áp dụng đúng như kỳ vọng trên mọi kernel/platform.** Ngoài inspect, đo resource usage và OOM events; nếu package upgrade đi kèm host reboot/kernel, kiểm thử cgroups mới đặc biệt quan trọng.

### Không giải quyết lỗi resource bằng cách tắt bảo vệ

Nếu sau nâng cấp một service không khởi động do seccomp, capability hoặc quyền cgroup, đừng thêm `--privileged` hoặc tắt LSM cho toàn bộ workload. Phải chẩn đoán thay đổi API/kernel/runtime cụ thể và sửa policy có phạm vi, được phê duyệt.

## 19. Docker Compose: điều gì xảy ra khi nâng Engine?

Compose là CLI plugin gọi Docker API. Việc daemon restart không đồng nghĩa Compose đã thực hiện `up`, `down` hay tái tạo toàn bộ project. Tuy nhiên những thay đổi đi kèm có thể khiến thao tác tiếp theo của Compose tạo/recreate containers.

### Phân biệt các lệnh

| Lệnh | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `docker compose config` | Parse và in model đã xử lý | Có thể làm lộ giá trị đã nội suy |
| `docker compose ps` | Xem containers thuộc project | Không trả kết quả khi daemon unavailable |
| `docker compose restart` | Restart service containers hiện có | Có downtime, không áp dụng mọi config mới |
| `docker compose up -d` | Reconcile service state/model | Có thể create/recreate nếu config/image khác |
| `docker compose up -d --build` | Build rồi up | Có thể đổi image và recreate ngoài mục tiêu nâng Engine |
| `docker compose down` | Dừng/xóa project containers/networks theo semantics | Có downtime; không phải bước cập nhật Engine |
| `docker compose down -v` | Dọn cả volumes theo phạm vi lệnh | **Nguy cơ mất dữ liệu** |

### Quy tắc khi bảo trì Engine

- **Không** chạy `docker compose down` chỉ để nâng Docker daemon.
- Sau maintenance, dùng `ps`, inspect, health/logs và probes để xác nhận hiện trạng trước khi `up`.
- Nếu Compose file, image digest hoặc `.env` đã thay từ lần deploy trước, `up -d` có thể **recreate** một service; không coi đó là lệnh kiểm tra read-only.
- Với trạng thái cần giữ, đánh giá app migration, volumes, stop grace period và backup trước khi thực hiện reconcile.
- `healthcheck` không tự bảo đảm Docker/Compose sẽ thay một container unhealthy bằng instance mới khi Engine vừa được nâng cấp.

### Tình huống nhiều file Compose

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  ps
```

Cần dùng **đúng file set/project name/profile** như deployment hiện tại. Nếu deploy sử dụng `COMPOSE_FILE`, `-p` hoặc `--project-directory`, đừng chạy lệnh trong thư mục khác rồi kết luận containers đã mất.

## 20. Swarm và nhiều host: drain đúng workload

Trong một Swarm cluster, host đang được nâng cấp có thể mang **Swarm service tasks** và **standalone containers** đồng thời. Với Swarm service, một chiến lược phổ biến là chuyển node sang chế độ drain từ manager:

```bash
docker node update --availability drain NODE_NAME
```

Lệnh này thuộc quy trình **Swarm được quản trị** và có thể khiến service tasks được reschedule sang nodes đủ điều kiện. **Không chạy khi chưa xem placement constraints, capacity và storage**, vì có thể gây gián đoạn hoặc làm service không còn node hợp lệ.

### Điều cần hiểu

- **Drain phục vụ Swarm tasks**, không tự di chuyển container do `docker run` hoặc Docker Compose standalone quản lý.
- Một service với local named volume/bind mount trên node cũ có thể **không tự mang dữ liệu** sang node mới.
- Service replicas cần đủ capacity và readiness trước khi tháo node.
- Manager quorum/availability cần được giữ khi cập nhật manager nodes.
- Sau maintenance phải kiểm tra tasks thực chạy và service converged.
- Live restore không được dùng như thay thế cho Swarm upgrade orchestration.

Một chu trình theo khái niệm:

```mermaid
flowchart TD
    B["Baseline health, quorum, data backup"] --> C["Drain 1 node (nếu là Swarm)"]
    C --> R{"Replicas healthy ở nodes khác?"}
    R -->|Không| STOP["Dừng rollout, khôi phục capacity"]
    R -->|Có| U["Upgrade đúng node theo runbook"]
    U --> T["Verify Engine + service tasks"]
    T --> A["Đưa node trở lại active theo quy trình"]
    A --> N{"Còn node cần nâng?"}
    N -->|Có| C
    N -->|Không| DONE["Kết thúc, lưu bằng chứng"]
```

Với Docker Compose trên một máy, không có cơ chế tự động drain workloads sang máy khác chỉ vì có nhiều services trong `compose.yaml`.

## 21. Docker Desktop và rootless Engine: không dùng runbook Linux systemd một cách máy móc

### Docker Desktop

Trên macOS/Windows, Docker Desktop thường vận hành Linux containers trong VM/WSL-like environment. Một bản update Docker Desktop có thể thay cả Engine và Linux VM. **Live restore của standalone containers không bảo đảm chúng sống qua restart VM**.

Khi kiểm thử Desktop:

- Đọc release notes và backup policy của Docker Desktop phiên bản đích.
- Kiểm tra images/volumes trong Linux VM và cơ chế sao lưu phù hợp.
- Đảm bảo không có container quan trọng chỉ tồn tại trên laptop chưa được backup.
- Chấp nhận khả năng VM/container restart trong maintenance.
- Kiểm tra file sharing, host ports, DNS, proxy và volume permissions sau update.
- Không chạy `sudo systemctl restart docker` trên host macOS rồi cho rằng đã cập nhật Desktop Engine.

### Rootless Docker

Rootless Engine thường chạy theo user service/context riêng, ví dụ dùng systemd user service trên một số distro:

```bash
systemctl --user status docker
```

Tùy setup, daemon config có thể nằm trong user home thay vì `/etc/docker/daemon.json`; socket/context cũng khác Engine rootful. **Không chạy `sudo systemctl restart docker` như một lệnh mặc định** nếu workload thực nằm ở rootless daemon.

Đặc biệt khi đổi user namespace/cgroup mode, cần kiểm tra UID mapping, bind mount permissions, ports và service startup sau login/reboot.

## 22. Thiết kế maintenance window theo mức chịu lỗi

Một bảng quyết định thực tế:

| Điều kiện | Chiến lược nên cân nhắc |
| --- | --- |
| Chỉ cập nhật CLI plugin, daemon giữ nguyên | Thay client có kiểm soát, test API/Compose commands |
| Patch `dockerd`, Linux standalone, live restore tương thích | Test canary cùng version, đo downtime và logs |
| Update cả `containerd`/runtime | Bảo trì có dự phòng hoặc chấp nhận restart theo kết quả test |
| Host reboot/kernel patch | Drain/failover hoặc maintenance window, startup/restore checks |
| Production có một host duy nhất | Công bố risk/downtime budget, backup, rollback plan |
| Stateless replicas phân tán trên nhiều hosts | Rolling update từng node sau readiness |
| Database local một instance | Backup nhất quán, recovery test và kế hoạch data service |
| Swarm nhiều nodes | Drain từng node, kiểm tra capacity/quorum, task health |
| Docker Desktop developer workstation | Lưu dữ liệu và chấp nhận VM restart |
| Rootless Engine | User-service-specific runbook, UID/cgroup/network tests |

### Những thông số SLO nên định nghĩa

- **RTO:** thời gian tối đa để khôi phục service.
- **RPO:** lượng dữ liệu tối đa được chấp nhận mất khi phục hồi.
- **Maintenance budget:** tỷ lệ lỗi/latency có thể chấp nhận.
- **Canary stop conditions:** những tín hiệu buộc dừng rollout.
- **Rollback checkpoint:** trạng thái và artifact có thể phục hồi.

Không nên đưa ra “nâng cấp sẽ mất đúng 30 giây” khi chưa đo trên chính workload/host. Thời gian package download, restart, filesystem recovery và database readiness có thể rất khác nhau.

## 23. Trước bảo trì: checklist kỹ thuật và điều phối

| Nhóm | Việc cần xác minh |
| --- | --- |
| Phạm vi | Host/context/node nào, phiên bản Engine trước/sau, package list |
| Version | Release notes, API compatibility, deprecations, plugin/runtime matrix |
| Workload | `docker ps -a`, Compose projects, Swarm tasks, one-off jobs |
| Availability | Replicas, LB, readiness, failover, capacity |
| Storage | Named volumes, bind mounts, backups, restore test |
| Networking | Bridges, host port mappings, firewall rules, DNS, overlay plugins |
| Security | Daemon TLS/socket auth, seccomp/LSM, capabilities, rootless settings |
| Logging | Driver, retention, external monitoring, expected outage gaps |
| Resources | Disk space, image/cache storage, cgroups, memory/PID limits |
| Live restore | Đã bật **và** test trên phiên bản/tình huống tương thích? |
| Restart policy | Không nhầm restart sau outage với giữ process liên tục |
| Change approval | Owner, maintenance window, rollback authority |
| Recovery | Package/runtime rollback strategy, host restore, immutable images |
| Validation | External probes, transaction test, container PID/StartedAt, data checks |
| Incident | Lối liên lạc, người trực, stop criteria và escalations |

Khi thiếu restore test cho dữ liệu quan trọng, một bản vá bảo mật khẩn cấp vẫn có thể cần thực hiện theo chính sách rủi ro của tổ chức, nhưng **không được giả vờ rằng backup chưa kiểm chứng là đủ**.

## 24. Kịch bản canary trong VM: quan sát container khi daemon bị restart

**Toàn bộ bài lab tiếp theo chỉ dành cho một Linux VM/host thử nghiệm riêng, được quyền kiểm soát hoàn toàn và không chạy workload của người khác.** Không thực hiện trên production, máy chia sẻ CI runner hay Docker Desktop VM nếu chưa có cơ chế phục hồi.

Ta sẽ dùng:

- Một Nginx container phục vụ HTTP qua loopback host.
- Một Alpine worker ghi heartbeat vào named volume.
- Hai phép kiểm: tình trạng container và external HTTP response.
- Một lần khởi động lại `dockerd` **có kế hoạch**, nếu người vận hành VM đã xác minh live restore và phương án khôi phục.

### Vì sao cần kiểm thử trong VM?

Các câu lệnh liên quan tới daemon service có thể làm **mọi container trong cùng Docker Engine** chịu ảnh hưởng. Một tập container lab riêng **không cách ly chúng khỏi daemon** nếu VM vẫn chia sẻ với workloads khác.

### Tiền điều kiện

1. VM Linux có Docker Engine, Compose không bắt buộc cho lab này.
2. Người học có quyền quản trị VM, snapshot/recovery mechanism và console/SSH dự phòng.
3. Docker context trỏ đúng **VM thử nghiệm**.
4. Không có production workload trên Docker Engine đó.
5. Port `18110` chưa dùng; tên `engine-update-web`, `engine-update-worker` và volume `engine-update-lab-state` chưa tồn tại.
6. Có thể pull `nginx:alpine` và `alpine:3.21`; không dùng credentials thật.
7. Hiểu rõ rằng **bước restart daemon có thể làm gián đoạn containers**, kể cả khi live restore được bật, nếu runtime/package/config không đáp ứng.

**Lưu ý:** Không chạy cập nhật package thật trong lab nếu chỉ muốn kiểm tra ảnh hưởng của restart daemon. Việc restart daemon là **một mô phỏng thành phần**, không bao trùm tác động của nâng cấp `containerd`, kernel hoặc Docker Desktop.

## 25. Lab bước 1: tạo container HTTP và worker ghi volume

### 25.1. Xác nhận Docker context/Engine

```bash
docker context show
docker version
docker info --format '{{.LiveRestoreEnabled}}'
```

Nếu không chắc đây là VM riêng, **dừng bài lab tại đây**. Đừng kiểm thử restart daemon trên máy có workload của người khác.

### 25.2. Tạo named volume

```bash
docker volume create engine-update-lab-state
```

Volume này dùng để quan sát tính bền của dữ liệu, **không chứa dữ liệu thật**.

### 25.3. Chạy Nginx HTTP

```bash
docker run -d \
  --name engine-update-web \
  --restart unless-stopped \
  -p 127.0.0.1:18110:80 \
  nginx:alpine
```

Port chỉ bind vào loopback **của Docker host VM** theo môi trường hỗ trợ. Không gắn public host interface để thử nghiệm.

### 25.4. Chạy worker ghi heartbeat

```bash
docker run -d \
  --name engine-update-worker \
  --restart unless-stopped \
  --mount type=volume,src=engine-update-lab-state,dst=/data \
  alpine:3.21 \
  sh -c 'while :; do date -u +%Y-%m-%dT%H:%M:%SZ >> /data/heartbeat.log; sleep 2; done'
```

Worker ghi một timestamp cách nhau khoảng hai giây vào volume. Nó không cần network hoặc cổng public để tạo dữ liệu, nhưng mặc định vẫn có network theo Docker nếu không thêm tùy chọn giới hạn; trong lab này không có dữ liệu nhạy cảm.

Để cô lập network tốt hơn, có thể tạo worker với `--network none` **ngay từ đầu** nếu workload chỉ ghi file. Không thêm flag sau khi container đã tạo rồi suy luận config đã thay.

### 25.5. Kiểm tra ngay sau khi tạo

```bash
docker ps --filter name=engine-update-
curl --fail --show-error http://127.0.0.1:18110/
docker exec engine-update-worker tail -n 5 /data/heartbeat.log
```

Dự kiến:

- Nginx trả HTML mặc định.
- Worker ghi timestamps vào `/data/heartbeat.log`.
- Cả hai containers đang ở trạng thái running.

Nếu host thiếu `curl`, dùng một HTTP client tương đương trên **VM**; không cài hay sửa system packages của host thật chỉ để chạy bài lab.

## 26. Lab bước 2: ghi baseline trước khi restart

Quan sát container IDs và process state:

```bash
docker inspect --format \
  'name={{.Name}} id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}}' \
  engine-update-web
```

```bash
docker inspect --format \
  'name={{.Name}} id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}}' \
  engine-update-worker
```

Ghi lại thông số ở một nơi **an toàn, không chứa secrets**. Với VM riêng, có thể lưu vào note bên ngoài Docker daemon để còn so sánh khi API gián đoạn.

### Đọc trực tiếp HTTP trong lúc daemon có thể vắng mặt

Ở một terminal **trên VM**, chạy vòng probe:

```bash
while :; do
  date -u +%H:%M:%S
  curl --max-time 2 --silent --output /dev/null \
    --write-out 'HTTP %{http_code}\n' \
    http://127.0.0.1:18110/ || echo 'HTTP probe failed'
  sleep 1
done
```

Vòng này không phụ thuộc Docker API; nó gọi thẳng host published port. Dừng bằng `Ctrl+C` khi kết thúc.

**Định nghĩa của phép đo:** nếu một request báo lỗi hoặc tăng latency qua ngưỡng, có gián đoạn quan sát được từ vị trí probe. Một vòng probe 1 giây **không chứng minh chính xác downtime dưới 1 giây**, vì có thể bỏ sót lỗi giữa hai lần gọi.

### Theo dõi heartbeat

Trước restart, ghi nhận cuối file:

```bash
docker exec engine-update-worker tail -n 10 /data/heartbeat.log
```

Trong lúc daemon không trả lời, `docker exec` có thể không hoạt động; **đừng dùng việc `docker exec` thất bại làm bằng chứng worker đã ngừng ghi**. Kiểm tra nội dung volume sau khi daemon trở lại và so timestamp gaps.

## 27. Lab bước 3: đánh giá trước khi khởi động lại daemon

Không tự bật `live-restore` bằng cách ghi đè daemon config. Nếu VM đã có:

```bash
docker info --format '{{.LiveRestoreEnabled}}'
```

trả `true`, bạn có thể thử **mô phỏng daemon restart** theo điều kiện lab. Nếu trả `false`, phép thử có thể gây dừng containers và cần coi đó là **bài kiểm tra downtime**; không chuyển sang bước restart khi VM không có recovery/approval.

### Kiểm tra systemd service của VM

```bash
systemctl status docker
systemctl status containerd
```

Nếu host không dùng systemd, **không** áp dụng lệnh `systemctl` dưới đây. Nếu containerd là một service riêng, **không tự restart nó cùng lúc** trong lab này; mục tiêu là giới hạn biến số ở `dockerd`.

### Lệnh restart daemon — chỉ trên VM lab được phép

```bash
sudo systemctl restart docker
```

**Cảnh báo:** Đây là lệnh ảnh hưởng **toàn bộ Docker Engine trên VM**, không chỉ hai container lab. Nếu không xác minh VM độc lập, quyền quản trị và phương án khôi phục, **không chạy**. Lệnh có thể làm Docker API gián đoạn và containers dừng/tái khởi động tùy cấu hình/runtime.

Nếu `systemctl restart` thất bại hoặc daemon không lên, dùng **VM console và service journal** để khôi phục theo runbook; không lặp lại restart mù quáng.

### Bằng chứng quan trọng nhất nằm ở terminal probe

Quan sát chuỗi HTTP status trong terminal đang gọi `curl`:

- Nếu HTTP liên tục thành công trong khoảng daemon restart, điều đó **hỗ trợ** giả thuyết data plane không bị gián đoạn ở vị trí/với chu kỳ probe ấy.
- Nếu có error hoặc timeout, phải ghi nhận outage, cho dù `live-restore=true`.
- Nếu daemon đã lên nhưng HTTP vẫn lỗi, kiểm tra port mappings/network và process.
- Không dừng daemon lâu cố ý chỉ để “tăng độ khó” mà không đo buffer/log pressure và có recovery plan.

## 28. Lab bước 4: so sánh container state sau khi daemon trở lại

Khi Docker API kết nối lại:

```bash
docker version
docker ps -a --filter name=engine-update-
```

Đọc lại identity/lifecycle:

```bash
docker inspect --format \
  'id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}}' \
  engine-update-web
```

```bash
docker inspect --format \
  'id={{.Id}} pid={{.State.Pid}} started={{.State.StartedAt}} restartCount={{.RestartCount}}' \
  engine-update-worker
```

So sánh với baseline:

| Trường | Diễn giải |
| --- | --- |
| Container ID | Nếu giống, vẫn là cùng container object |
| `.State.Pid` | Nếu đổi, tiến trình trên host có thể đã được tạo lại |
| `.State.StartedAt` | Nếu đổi, container đã có sự kiện start khác |
| `.RestartCount` | Nếu tăng, có dấu hiệu restart được ghi nhận theo semantics Engine |
| `.State.Status` | `running`/`exited`, nhưng không đủ chứng minh readiness |
| HTTP probe history | Tác động tới một endpoint tại nơi/chu kỳ quan sát |
| Worker heartbeat gap | Tác động tới tiến trình ghi file và thời gian daemon outage |

**Không coi PID giữ nguyên là một kiểm chứng độc lập hoàn hảo**: PID có thể được kernel tái sử dụng trong những điều kiện nhất định. Kết hợp container ID, StartedAt, RestartCount, timestamps và HTTP probe để có bằng chứng vững hơn.

### Kiểm tra dữ liệu volume sau thử nghiệm

```bash
docker exec engine-update-worker tail -n 15 /data/heartbeat.log
```

Nếu worker đã stop/restart, timestamps có thể có khoảng trống. Nếu nó sống qua daemon outage, file thường tiếp tục có timestamps; cần phân biệt khả năng clock drift/time sync hoặc vòng lặp bị block.

**Giới hạn bài lab:** HTTP success và heartbeat không chứng minh durability của database transaction, điều kiện storage failover hoặc containerd package upgrade. Những nội dung đó đòi hỏi test riêng.

## 29. Lab bước 5: dọn đúng tài nguyên đã tạo

Dừng đúng hai containers đã xác minh là của lab:

```bash
docker stop engine-update-web engine-update-worker
docker rm engine-update-web engine-update-worker
```

Chỉ khi chắc chắn volume là **volume lab không có dữ liệu cần giữ**, có thể dọn:

```bash
docker volume rm engine-update-lab-state
```

Nếu volume vẫn đang được container khác gắn, lệnh có thể báo đang được sử dụng; **không cố xóa cưỡng bức hoặc prune toàn host**.

Không dọn image base hay Docker data-root theo thói quen. Không yêu cầu revert `live-restore` sau lab nếu đó là cấu hình sẵn có của VM trước thử nghiệm; cấu hình daemon phải theo chính sách quản trị của người sở hữu VM.

## 30. Quy trình nâng cấp Engine trong Linux production: khung runbook an toàn

Đây là **khung quy trình**, không phải các lệnh đủ để chạy trực tiếp trong một môi trường production không được biết trước. Package manager/unit names khác nhau giữa Debian, Ubuntu, RHEL, rootless và các bản phân phối khác.

### Giai đoạn A — chuẩn bị trước change

1. Chọn **phiên bản đích chính xác**, đọc release notes và security fixes.
2. Kiểm tra packaging và version compatibility của `docker-ce`, CLI, `containerd.io`, Buildx, Compose plugin, runtime, kernel.
3. Ghi snapshot/baseline cấu hình (theo kênh an toàn), containers, networks, volumes, daemon info.
4. Backup nhất quán dữ liệu quan trọng và xác nhận restore.
5. Test cùng upgrade path trên **VM/canary node tương đương**.
6. Chuẩn bị maintenance window, người trực, phê duyệt và rollback decision points.
7. Nếu workload phân tán, chuyển traffic/drain theo orchestrator/Load Balancer trước khi thao tác node.
8. Kiểm tra dung lượng đĩa, package repository, signature trust, DNS và registry reachability.

### Giai đoạn B — thay Engine trong phạm vi đã duyệt

Với hệ Debian/Ubuntu sử dụng APT, **các lệnh chỉ đọc** giúp thấy version packages:

```bash
apt-cache policy docker-ce docker-ce-cli containerd.io
```

```bash
dpkg-query -W docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

Lệnh nâng cấp thực phụ thuộc **mã phiên bản có sẵn**, package pinning, repository và unit scripts của OS. Vì cài package có thể dừng/restart daemon/runtime, cần thực hiện bằng runbook của tổ chức thay vì `apt upgrade` đại trà không kiểm soát.

**Không** suy luận live restore sẽ hoạt động chỉ vì package manager hiển thị nó đang nâng `docker-ce`: thay `containerd`/kernel hoặc daemon flags có thể thay đổi kết quả.

### Giai đoạn C — xác minh sau khi cập nhật

Trên host Linux dùng systemd:

```bash
systemctl status docker
systemctl status containerd
```

```bash
docker version
docker info
```

Thêm kiểm tra workload:

```bash
docker ps -a
docker network ls
docker volume ls
```

Và **external probes** từ monitoring/lb/kết nối client, plus data transaction tests, health checks, traffic metrics, log collection.

### Giai đoạn D — trở lại vận hành bình thường

- Xác nhận service capacity/replica counts.
- Re-enable LB traffic hoặc chuyển Swarm node về trạng thái hợp lệ **sau khi** các checks đạt.
- Theo dõi một khoảng quan sát phù hợp với workload và SLO.
- Ghi version, host, artifact digests, downtime/error evidence và bất thường.
- Giữ backup/rollback resources cho đến khi change đạt tiêu chí hoàn thành.

**Không “kết thúc thành công” chỉ vì `systemctl status docker` hiện `active (running)`**. Cần cả application-level và data-level validation.

## 31. Trình tự nâng cấp từng node khi cần tính sẵn sàng cao

Với các application instances thật sự chạy trên nhiều hosts, có thể tổ chức rollout:

```mermaid
flowchart TD
    PLAN["Kiểm tra SLO, replicas, backup và khả năng rollback"] --> CANARY["Upgrade canary node"]
    CANARY --> VERIFY{"API, traffic, storage, logs đạt?"}
    VERIFY -->|Không| HALT["Dừng rollout, chẩn đoán/rollback"]
    VERIFY -->|Có| DRAIN["Drain / chuyển traffic khỏi node kế"]
    DRAIN --> UPDATE["Upgrade Engine + runtime trên node"]
    UPDATE --> POST["Verify node + workloads"]
    POST --> READY{"Sẵn sàng nhận traffic?"}
    READY -->|Không| HALT
    READY -->|Có| NEXT{"Còn node?"}
    NEXT -->|Có| DRAIN
    NEXT -->|Không| DONE["Đóng change và lưu bằng chứng"]
```

Những điểm cần lưu ý:

- Không nâng **tất cả nodes cùng lúc** nếu SLO cần giữ capacity.
- Không drain một Swarm manager gây mất quorum.
- Không chuyển một database có local volume sang host khác rồi giả định dữ liệu đã theo.
- Đối với queues/jobs, quản lý in-flight work, ack, retry và idempotency.
- Đối với ingress, chuẩn bị connection draining, TLS session/retry behavior.
- Với rollback, một node downgrade có thể không tương thích nếu state/schema đã đổi; test trước.
- Sau mỗi node, xác minh monitoring, network reachability và storage trước node tiếp theo.

Nếu tổ chức không có fault domains độc lập, chỉ áp dụng sơ đồ này khi có infrastructure thực đáp ứng, không dùng nó làm lý do tuyên bố HA trên một host.

## 32. Khi daemon không lên sau upgrade: xử lý theo bằng chứng

Triệu chứng:

```text
Cannot connect to the Docker daemon
```

không cho biết nguyên nhân duy nhất. Có thể do:

- `dockerd` không chạy.
- Docker context/DOCKER_HOST trỏ sai daemon.
- Unix socket/TCP endpoint không có hoặc thiếu quyền.
- `daemon.json` invalid JSON hoặc option không còn hỗ trợ.
- Config file và startup flags khai báo trùng/xung đột.
- Storage driver/metadata không thể đọc hoặc host disk đầy.
- `containerd` hoặc runtime dependencies không sẵn sàng.
- Firewall/TLS certificate/network path tới remote Engine lỗi.
- Một systemd unit/drop-in sai.
- Kernel/cgroups/LSM incompatibility.
- Docker Desktop VM chưa khởi động hoặc bị lỗi.

### Lệnh quan sát trên Linux systemd được phép

```bash
systemctl status docker --no-pager
systemctl status containerd --no-pager
```

```bash
journalctl -u docker.service --no-pager -n 100
journalctl -u containerd.service --no-pager -n 100
```

```bash
docker context show
docker version
```

Nếu daemon không chạy, `docker info` cũng thất bại; **đừng dùng việc đó làm bằng chứng containers nhất định đã dừng** trong môi trường live restore. Với production phải đánh giá qua monitoring/process state ngoài Docker.

### Lưu ý khi khôi phục

- Giữ nguyên logs, config và dữ liệu để phân tích.
- Kiểm tra JSON/flag conflict trước khi lặp restart.
- Không đổi `data-root`, storage driver hoặc xóa Docker metadata trong lúc chưa xác định nguyên nhân.
- Không chạy `docker system prune` để “dọn cho daemon lên”.
- Nếu rollback package không được hỗ trợ, dùng phương án host restore/migration đã chuẩn bị.
- Nếu volume/database có dấu hiệu lỗi, ưu tiên consistency/backup trước khi start lại writer.

## 33. Triệu chứng sau nâng cấp và hướng điều tra

| Hiện tượng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| Docker CLI không kết nối được | Daemon down, socket/context/TLS lỗi | `docker context show`, systemd status/journal |
| `docker ps` thất bại nhưng HTTP vẫn chạy | Daemon down, app còn chạy với live restore | External probe, host process metrics |
| `docker ps` báo running nhưng HTTP 503 | App/dependency/network lỗi | Request logs, LB status, container health |
| Container PID/StartedAt thay đổi | Container đã restart | Baseline, inspect, event timeline |
| RestartCount tăng | Engine ghi nhận sự kiện restart | Inspect và logs, nguyên nhân process exit |
| Containers không tự chạy sau reboot | Policy/boot order/dependencies không phù hợp | RestartPolicy, systemd ordering, app logs |
| Live restore bật nhưng app ngừng trả lời | Network/log buffer/runtime change | Continuous probe, log throughput, kernel stats |
| Daemon mới không reconnect container | Unsupported config/version/runtime transition | Daemon logs, live restore constraints |
| Published ports biến mất | Firewall/bridge/NAT/network plugin khác | External HTTP, host network inspection |
| DNS trong container lỗi | Resolver/network state thay đổi | Test resolve từ service, network config |
| Volume gắn sai hoặc trống | Sai project/volume name/driver | `docker inspect .Mounts`, volume inventory |
| App bị `Permission denied` sau update | UID mapping, rootless/SELinux/ACL đổi | `id`, owner/mode, mount flags, audit logs |
| OOM xuất hiện | Cgroup/kernel/runtime semantics, memory pressure | `docker stats`, OOM metrics, cgroup |
| Logs ngừng/trễ | Log driver/buffer/collector mất kết nối | Journal, collector monitoring, app logs |
| Compose báo API không tương thích | Client/Compose mới hoặc cũ so với Engine | `docker version`, plugin version |
| `docker compose up -d` recreate bất ngờ | Image/config model drift | `docker compose config`, inspect image ID |
| Container restart nhưng DB phục hồi lâu | WAL recovery, locks hoặc storage consistency | DB-native health/transaction checks |
| Remote clients vẫn lỗi dù curl localhost OK | Host firewall/LB/routing/TLS | Probe từ ngoài host, ingress metrics |
| BuildKit jobs lỗi sau daemon upgrade | Builder/runtime/frontend/cache compatibility | Buildx version, builder status, build logs |
| Disk usage tăng mạnh | Cache/image migration hoặc log growth | `docker system df`, disk metrics |
| Rootless containers không thấy như trước | Docker context đổi rootful/rootless | Context/socket/user service |

### Trình tự tìm nguyên nhân

1. **Xác minh đúng host và context**, ghi timestamp bắt đầu sự cố.
2. **Đọc trạng thái daemon/runtime** từ systemd/journal hoặc công cụ của platform.
3. **Đọc baseline và container state** sau khi API sẵn sàng; so image ID, PID, StartedAt.
4. **Đối chiếu data-plane checks**: HTTP, TCP, queue lag, DB transactions.
5. **Tách lỗi storage/network/resource/logging** theo dấu hiệu cụ thể.
6. **Kiểm tra change set thật**: package versions, daemon config, kernel/iptables/LSM changes.
7. **Áp dụng khắc phục tối thiểu và có rollback**, không sửa ngẫu nhiên nhiều subsystem cùng lúc.
8. **Chạy lại test và thu bằng chứng** trước khi tiếp tục canary/rollout.

## 34. Những điều không nên làm để “nâng cấp cho nhanh”

| Sai lầm | Hậu quả | Cách thay thế |
| --- | --- | --- |
| `systemctl restart docker` trên host chưa kiểm kê | Có thể dừng hàng loạt containers | Inventory, backup, window, canary |
| Tin `--restart always` là zero downtime | Process có thể bị dừng rồi khởi động lại | HA/replicas + readiness + probing |
| Tin `live-restore` cho mọi update | Host reboot/containerd/config change vẫn rủi ro | Test đúng upgrade path |
| `docker compose down -v` trước update | Xóa volume dữ liệu | Không down/volume cleanup nếu không cần |
| `docker system prune -a` để có chỗ nâng | Có thể xóa artifacts cần rollback | Capacity planning + cleanup được duyệt riêng |
| Sửa trực tiếp `/var/lib/docker` | Có thể làm hỏng metadata/layer store | Backup/restore theo quy trình chính thức |
| Upgrade Docker Desktop như daemon Linux thường | VM restart ngoài dự kiến | Desktop-specific maintenance |
| Bỏ qua API client/Compose versions | CI/deploy tooling bị lỗi | Matrix version + smoke tests |
| Chỉ kiểm `docker ps` | Bỏ sót lỗi traffic, DB, logs | External metrics và data checks |
| Đưa mọi container lên host khác mà không chuyển volume | Mất data hoặc service crash | Storage migration/HA plan |
| Rollback package ngay khi có lỗi | State incompatibility có thể nặng hơn | Dùng kế hoạch rollback được test |
| Disable seccomp/SELinux để chữa lỗi | Tăng bề mặt tấn công | Điều tra LSM/capability/rule chính xác |
| Quên builder cache/registry | Build mới lỗi dù runtime OK | Buildx/BuildKit validation |
| Không ghi version/digest trước update | Khó so sánh/rollback | Baseline + artifact tracking |
| Thay daemon và ứng dụng trong cùng change | Khó xác định nguyên nhân | Tách thay đổi khi khả thi |

## 35. Checklist trước, trong và sau bảo trì Engine

| Thời điểm | Điều kiện / bằng chứng |
| --- | --- |
| Trước | Đúng Docker context/host/node được phê duyệt |
| Trước | Đã chọn phiên bản Engine/runtime đích, đọc release notes |
| Trước | Có danh sách CLI, Compose, Buildx, kernel và plugin versions |
| Trước | Đã kiểm kê containers/IDs, mounts, networks, restart policies |
| Trước | Có image digests, Compose configs và daemon options đã lưu |
| Trước | Có backup nhất quán và restore test cho state quan trọng |
| Trước | Đã chọn SLO/RTO/RPO và maintenance window |
| Trước | Live restore/HA strategy đã được **test**, không suy đoán |
| Trước | Monitoring nằm ngoài Docker daemon đang cập nhật |
| Trước | Có quyền rollback và dừng rollout khi canary thất bại |
| Trong | Không thay đồng thời nhiều lớp ngoài phạm vi change |
| Trong | Theo dõi HTTP latency/errors, DB/queue health |
| Trong | Không dùng destructive cleanup để “sửa” downtime |
| Trong | Lưu logs/incident timestamps trong kho có quyền hạn chế |
| Trong | Với cluster: một node mỗi đợt, giữ capacity/quorum |
| Sau | Docker API và daemon/runtime services hoạt động |
| Sau | Container IDs/PID/StartedAt/RestartCount được đối chiếu |
| Sau | Published ports, DNS, outbound network và firewall đạt |
| Sau | Volumes/mounts và dữ liệu nghiệp vụ nguyên vẹn |
| Sau | Healthcheck và **external synthetic transactions** đạt |
| Sau | Resource limits/metrics, OOM, logging/collector đạt |
| Sau | Compose config/API/Buildx tests không có regression |
| Sau | Bản vá/digest/version đã được ghi lại |
| Sau | Theo dõi đủ observation window trước khi đóng change |
| Sau | Runbook cập nhật dựa trên bài học và số liệu thực |

**Tiêu chí hoàn thành:** update đạt đúng version/policy, Engine có thể quản lý workloads trở lại, ứng dụng và dữ liệu hoạt động đúng dưới tải/traffic dự kiến, downtime/error budget không vượt giới hạn được chấp thuận và có record phục hồi nếu cần.

## 36. Câu hỏi tự kiểm tra

1. Vì sao “nâng cấp Docker” không phải một thao tác duy nhất?
2. Docker CLI, `dockerd`, `containerd`, shim và kernel có vai trò khác nhau ra sao?
3. Nếu `docker ps` thất bại, có kết luận container process đã dừng được không?
4. `systemctl daemon-reload` khác `systemctl reload docker` và `systemctl restart docker` thế nào?
5. Cấu hình daemon option có phải trường nào cũng reload được không?
6. Live restore có mục tiêu gì khi `dockerd` không sẵn sàng?
7. Vì sao live restore không phải cơ chế high availability?
8. Live restore có giữ tiến trình qua host reboot hay VM restart không?
9. Vì sao nâng `containerd` cùng `dockerd` cần test riêng?
10. Điều gì có thể xảy ra nếu daemon mới không reconnect được tới containers đang chạy?
11. Vì sao app ghi log liên tục có thể bị ảnh hưởng trong daemon outage dù PID không đổi?
12. `--restart unless-stopped` khác `live-restore` về lifecycle như thế nào?
13. `restart: always` có nghĩa không có downtime không? Vì sao?
14. Nếu container đã được restart, `.State.StartedAt` và `.RestartCount` có thể giúp điều tra thế nào?
15. Container ID và PID giống trước/sau có đủ chứng minh không có request failure không?
16. Trong bài lab, vì sao phải dùng HTTP probe gọi thẳng host port thay vì chỉ gọi Docker API?
17. Vì sao heartbeat trong named volume hữu ích khi so sánh daemon outage?
18. Tại sao không nên restart daemon để làm lab trên một Docker host chung của nhiều người?
19. Vì sao nâng cấp Docker Engine không tự cập nhật image ứng dụng?
20. Khi tag `latest` thay đổi, container đã chạy có tự chuyển image không?
21. Vì sao phải ghi image ID/digest trước change?
22. Những loại dữ liệu nào cần backup ngoài Docker image?
23. Vì sao copy raw `/var/lib/docker` lúc host đang hoạt động không phải backup nhất quán cho database?
24. Vì sao rollback Docker Engine phức tạp hơn rollback application image?
25. Những thay đổi network nào có thể làm container đang running vẫn không được client truy cập?
26. Vì sao kiểm tra HTTP ở localhost host không đủ chứng minh LB/external traffic ổn?
27. `docker compose config`, `ps`, `up`, `restart`, `down` có vai trò khác nhau như thế nào?
28. Tại sao chạy `docker compose up -d --build` ngay sau nâng Engine có thể làm mất khả năng cô lập nguyên nhân?
29. Vì sao Swarm node drain không tự di chuyển standalone Compose containers?
30. Nếu Swarm service dùng local volume, vì sao rescheduling có thể không mang dữ liệu sang node khác?
31. Vì sao cần giữ quorum khi cập nhật Swarm managers?
32. Docker Desktop upgrade có thể gây downtime dù Engine bật live restore vì sao?
33. Rootless Docker làm thay đổi runbook systemd/config file như thế nào?
34. API compatibility giữa CLI/Compose và daemon cần được xác minh ra sao?
35. Vì sao cgroups/kernel changes có thể làm container gặp OOM sau update?
36. Nếu `docker info` cho thấy live restore true, cần thêm bằng chứng gì trước khi tuyên bố no downtime?
37. Sau nâng cấp, vì sao phải kiểm tra logging/metrics ngoài ứng dụng chính?
38. Những tiêu chí nào buộc dừng rolling upgrade sau canary node?
39. Khi daemon không lên, vì sao `docker system prune` không phải cách sửa hợp lý?
40. Vì sao phải tránh đổi storage driver hoặc data-root không có migration plan?
41. Những bằng chứng nào giúp phân biệt container restart với daemon chỉ mất API tạm thời?
42. Một HTTP API single-host nên lên kế hoạch downtime/HA khác với multi-host replicas ra sao?
43. Trong workload queue, vấn đề in-flight jobs/idempotency cần giải quyết trước maintenance như thế nào?
44. Vì sao healthcheck đạt chưa đủ chứng minh giao dịch database nhất quán?
45. Khi một package manager upgrade cả Docker Engine và containerd, bạn cần xem những scripts/services nào sẽ bị ảnh hưởng?
46. Tại sao daemon config chứa `live-restore` không đủ chứng minh option đang có hiệu lực?
47. Vì sao Docker image scanning và runtime hardening vẫn cần được duy trì sau Engine patch?
48. Nếu phục hồi host từ snapshot, cần xem RPO/RTO và dữ liệu ghi sau snapshot như thế nào?
49. Vì sao một lần nâng thành công trên developer laptop chưa chứng minh production cluster tương thích?
50. Khi đóng change, cần lưu gì để các lần cập nhật Engine tiếp theo có thể kiểm chứng lại?

**Ghi nhớ:** **Cập nhật Docker Engine phải được đánh giá theo từng lớp**: CLI, `dockerd`, `containerd`/shim, kernel, network, storage và deployment tooling. **Live restore có thể giúp standalone containers tiếp tục chạy trong một số lần daemon outage**, nhưng không bảo đảm qua reboot, runtime change hoặc cấu hình không tương thích; **restart policy giúp khởi động lại, không thay tính liên tục của tiến trình**. Trước nâng cấp cần **baseline phiên bản, container state, image digest, mounts, backup và SLO**, thử trên **VM/canary độc lập** và theo dõi **external traffic**. Sau nâng cấp phải xác minh **Docker API + container lifecycle + network + dữ liệu + logs + application transactions**. Không dùng `down -v`, `prune`, đổi storage driver hoặc rollback package mù quáng để chữa lỗi; giữ một **runbook có bằng chứng và phương án khôi phục được kiểm thử**.
