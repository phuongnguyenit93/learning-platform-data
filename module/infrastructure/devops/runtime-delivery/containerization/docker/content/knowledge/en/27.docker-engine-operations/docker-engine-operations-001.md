# Quản lý dịch vụ daemon và đọc nhật ký phía máy chủ

Một ứng dụng đang phục vụ bình thường thì lệnh `docker ps` bất ngờ trả lỗi `Cannot connect to the Docker daemon`. Người vận hành mở `docker logs api` để tìm nguyên nhân nhưng lệnh cũng thất bại vì client không kết nối được Engine. Ở trường hợp khác, `docker ps` vẫn hoạt động, nhưng `docker run` báo lỗi tạo container, và nhật ký của tiến trình ứng dụng không hề có thông tin về lỗi của `containerd` hoặc runtime OCI.

Các tình huống đó cho thấy cần phân biệt **Docker CLI**, **Docker daemon (`dockerd`)**, **dịch vụ quản lý daemon trên host**, **container runtime**, **nhật ký phía máy chủ** và **nhật ký ứng dụng**. Khi một tầng bị lỗi, công cụ quan sát ở tầng khác có thể không hoạt động hoặc không chứa bằng chứng cần tìm.

Bài học thuộc chương **Vận hành Docker Engine** của module Docker, tập trung vào việc kiểm tra trạng thái dịch vụ daemon, hiểu cách systemd và socket activation quản lý Engine, đọc nhật ký `journalctl`/runtime đúng phạm vi, chẩn đoán nguyên nhân startup failure, quản lý thay đổi an toàn và giữ tính sẵn sàng, bảo mật, dữ liệu của hệ thống container hóa.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò **Docker CLI**, **`dockerd`**, **`containerd`**, **`runc`**, **systemd unit** và **Docker socket**.
2. Dùng các lệnh **đọc-only** để kiểm tra daemon đang hoạt động, service được enable hay không, đang kết nối đúng host/context và có socket activation không.
3. Giải thích khác nhau giữa `systemctl start/stop/restart/reload`, `systemctl daemon-reload` và các tùy chọn enable/disable, cùng tác động tới containers.
4. Đọc nhật ký host bằng `journalctl -u docker.service`, `journalctl -u containerd.service`, time filter, boot filter, severity, follow và định dạng thời gian.
5. Phân biệt **daemon logs**, **container logs**, **Docker events** và **kernel/host logs**; chọn đúng nguồn bằng chứng theo triệu chứng.
6. Điều tra daemon không khởi động, lỗi `daemon.json`, xung đột command-line flags, socket/permissions, storage, network và resource pressure.
7. Hiểu khác biệt khi Docker chạy **rootless**, dùng **Docker Desktop**, một Docker daemon từ xa hoặc hệ thống không sử dụng systemd.
8. Thực hành một lab chỉ tạo **một container demo ngắn hạn**, quan sát ứng dụng, events và daemon journal mà **không restart Docker Engine thật**.
9. Thiết kế quy trình bảo trì/khôi phục có backup, maintenance window, log evidence và kiểm chứng sau thay đổi.

## 1. Docker Engine là dịch vụ máy chủ, Docker CLI chỉ là client

Khi bạn gõ:

```bash
docker ps
```

CLI gửi yêu cầu Docker Engine API đến **daemon endpoint** được chọn. CLI không tự đọc kernel namespaces hay tự liệt kê container bằng cách xem file ở host.

Trên một Linux host điển hình:

```mermaid
flowchart TD
    A["docker CLI / docker compose"] -->|"Engine API qua Unix socket / TLS / SSH"| B["dockerd"]
    M["systemd: docker.service / docker.socket"] -->|"Quản lý process/socket"| B
    B --> C["containerd"]
    C --> D["OCI runtime: runc"]
    D --> E["Container processes"]
    B --> F["Networks, images, volumes, API"]
    J["systemd-journald hoặc host logging backend"] -. "Ghi log" .-> M
    J -. "Ghi log" .-> B
    J -. "Ghi log" .-> C
    E --> L["Container stdout/stderr qua logging driver"]
```

Sơ đồ minh họa quan hệ vận hành; các tiến trình shim, plugins, network components và builder có thể được bố trí khác nhau theo phiên bản/cách cài Docker.

| Thành phần | Vai trò | Khi thành phần lỗi bạn thường thấy gì? |
| --- | --- | --- |
| **Docker CLI** | Chuyển lệnh thành API request | Sai context, sai `DOCKER_HOST`, client version hoặc credential |
| **`dockerd`** | Docker Engine API, quản lý images, containers, volumes, networks | `Cannot connect`, daemon error, thao tác Docker API thất bại |
| **systemd `docker.service`** | Quản lý vòng đời tiến trình daemon trên Linux/systemd | Unit `failed`, `inactive`, restart loop, startup timeout |
| **`docker.socket`** | Socket activation theo package/unit hỗ trợ | Daemon có thể được kích hoạt lại khi client kết nối |
| **`containerd`** | Quản lý vòng đời container, image/runtime theo tích hợp Engine | Fail tạo/start task, shim hoặc runtime-related errors |
| **`runc` / OCI runtime** | Tạo container process theo OCI spec | Lỗi namespace, mount, capabilities, permission, seccomp |
| **Kernel/host** | Cgroup, namespace, filesystem, network, resources | OOM, permission, driver, disk/inode, module/kernel errors |
| **Container process** | Ứng dụng thực thi trong container | Exit code, readiness/HTTP lỗi, stdout/stderr ứng dụng |

**Không đánh đồng `docker ps` thất bại với tất cả container đã dừng.** Có thể daemon/đường API đang lỗi trong khi một số process container vẫn chạy, tùy điều kiện và cấu hình Engine/runtime. Nhưng cũng **không giả định** các container vẫn chạy an toàn khi daemon bị gián đoạn; cần quan sát thực tế trên đúng host.

## 2. Xác định đúng Docker daemon trước khi chẩn đoán

Trước khi thao tác systemd hoặc thay đổi config, phải trả lời: **Docker CLI đang điều khiển daemon nào?**

```bash
docker context show
docker context ls
docker version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} root={{.DockerRootDir}}'
```

Trong kết quả `docker version`, phân biệt:

- `Client`: phiên bản CLI trên máy đang chạy lệnh.
- `Server`: phiên bản daemon được truy cập qua context/endpoint.
- Nếu không liên lạc được daemon, phần `Server` có thể không hiện và CLI báo lỗi.

Các lệnh `docker context ...` có thể giúp xác định tên context mà **không cần** daemon đang hoạt động; `docker ps`/`docker info` lại đòi hỏi API hoạt động.

### Context và `DOCKER_HOST` có thể làm kết quả khác mong đợi

CLI Docker có thể được cấu hình qua context, biến môi trường, CLI flags hoặc công cụ wrapper. Khi người vận hành đứng trên host A nhưng context trỏ tới B, `docker ps` thể hiện trạng thái **B**, không phải A.

Trước khi kết luận daemon A đã chết:

1. Kiểm tra `docker context show` và endpoint được lựa chọn.
2. Xem có `DOCKER_HOST`, `DOCKER_CONTEXT` hoặc CLI `--context`/`-H` ảnh hưởng đến lệnh không.
3. Xác nhận bạn đang đọc nhật ký **trên chính daemon host** của endpoint đó.
4. Nếu daemon ở xa, dùng phương thức quản trị host được cấp quyền để đọc service logs từ **máy đó**; `journalctl` trên laptop không tự lấy nhật ký của server.

**Cảnh báo:** Docker API endpoint, environment hoặc context metadata có thể chứa thông tin hệ thống hoặc tham chiếu credential. Không in/trích xuất nguyên cấu hình nhạy cảm vào ticket công khai.

## 3. Docker trên Linux systemd: hai unit quan trọng

Nhiều bản Linux dùng `systemd` quản lý Docker qua:

- `docker.service`: unit quản lý `dockerd`.
- `docker.socket`: unit socket activation, nếu được package cung cấp/kích hoạt.
- `containerd.service`: unit containerd tách riêng ở các bản cài phổ biến.

Kiểm tra **đọc-only**:

```bash
systemctl status docker.service --no-pager -l
systemctl status docker.socket --no-pager -l
systemctl status containerd.service --no-pager -l

systemctl is-active docker.service
systemctl is-enabled docker.service
systemctl list-unit-files 'docker*'
```

Một số unit có thể không tồn tại trên máy; không vì vậy kết luận mọi cài đặt Docker đều sai. Rootless, Desktop, cài binary thủ công và hệ thống không dùng systemd có cách vận hành khác.

### Phân biệt ba trạng thái thường gặp

| Trường | Ý nghĩa | Điều nó không chứng minh |
| --- | --- | --- |
| `active (running)` | systemd ghi nhận tiến trình service đang chạy | Docker API, container runtime và mọi ứng dụng đều khỏe |
| `inactive (dead)` | Service hiện không chạy | Docker bị gỡ hoặc container data đã mất |
| `failed` | Unit có lỗi start/run theo systemd | Nguyên nhân cụ thể; cần đọc journal |
| `enabled` | Unit được cấu hình để tự start theo điều kiện ở boot | Unit đang running **ngay lúc này** |
| `disabled` | Unit không được enable tự động theo cách đó | Không thể start thủ công hoặc do socket activation |
| `active (listening)` cho socket | Socket unit đang nhận kết nối | `dockerd` đã chạy từ trước hoặc sẽ luôn start thành công |

Lệnh `systemctl is-active` có thể trả non-zero khi service inactive; đây là kết quả kiểm tra trạng thái, không phải một “lỗi lệnh shell” cần bỏ qua khi làm automation.

### Trạng thái systemd chỉ là một lớp bằng chứng

Một quy trình xác minh cơ bản:

```text
systemctl active?
    |
    +-- No  --> journalctl -u docker.service / containerd.service
    |
    +-- Yes --> docker version / docker info qua đúng context
                 |
                 +-- API lỗi --> socket, permissions, endpoint, daemon logs
                 +-- API OK  --> kiểm tra container lifecycle / network / storage
```

Không dùng riêng `systemctl status docker` để kết luận tất cả services đã sẵn sàng nhận traffic.

## 4. Những thao tác systemd: start, stop, restart, reload và enable

Các lệnh thay đổi dịch vụ cần quyền quản trị, kế hoạch bảo trì và **đúng host**. Bảng sau là tài liệu tham khảo, **không phải danh sách lệnh phải chạy trong lab**:

| Lệnh trên Linux systemd | Mục tiêu | Rủi ro/tác động |
| --- | --- | --- |
| `sudo systemctl start docker.service` | Yêu cầu start Docker daemon unit | Có thể khởi động daemon và xử lý lại state đã lưu |
| `sudo systemctl stop docker.service` | Dừng daemon service | Có thể ảnh hưởng quản lý/running containers; socket vẫn có thể kích hoạt lại |
| `sudo systemctl restart docker.service` | Stop rồi start daemon service | Có nguy cơ downtime; không mặc định giữ container đang chạy |
| `sudo systemctl reload docker.service` | Yêu cầu reload qua unit nếu hỗ trợ | Chỉ cập nhật những setting daemon reload được; không phải restart |
| `sudo systemctl enable docker.service` | Thiết lập tự start theo unit dependencies/boot policy | Không nhất thiết start daemon ngay |
| `sudo systemctl disable docker.service` | Bỏ enable qua service unit | Không nhất thiết stop daemon ngay; socket có thể vẫn active |
| `sudo systemctl enable --now docker.service` | Enable và start ngay | Thay đổi boot policy và trạng thái runtime |
| `sudo systemctl daemon-reload` | Buộc **systemd** đọc lại unit/drop-in definitions | **Không** phải lệnh reload Docker daemon config |
| `sudo systemctl mask docker.service` | Ngăn start unit qua systemd cho đến khi unmask | Có thể gây gián đoạn nghiêm trọng; chỉ dùng với kế hoạch cụ thể |

**Hai thứ khác nhau:** “Enable tại boot” và “Running bây giờ”. Chỉ chạy `enable` không bảo đảm service đã start; chỉ chạy `start` không bảo đảm service sẽ tự start sau reboot.

### Đừng restart daemon để “thử xem hết lỗi không”

Trên host production, `restart` daemon có thể làm gián đoạn container management, socket/API access, logging và thậm chí workload đang chạy, tùy Engine/platform và cấu hình. Với host chỉ chạy một bộ API/DB bằng Compose, đây có thể là sự cố toàn hệ thống.

Trước một thay đổi chủ động:

1. Chốt maintenance window và người chịu trách nhiệm.
2. Kiểm tra traffic/draining và HA/failure domains.
3. Sao lưu dữ liệu quan trọng, xác minh restore plan.
4. Ghi baseline `docker version`, container inventory, daemon config.
5. Kiểm tra unit/config thay đổi trên staging.
6. Xác định đường truy cập khẩn khi Docker API không lên sau restart.
7. Thực hiện thay đổi có phê duyệt rồi kiểm tra runtime và ứng dụng.

## 5. Socket activation: vì sao stop service rồi docker vẫn làm daemon chạy lại?

Một số package systemd dùng socket activation: `docker.socket` mở Unix socket và kích hoạt `docker.service` khi có kết nối từ client.

Ví dụ, trên một host hỗ trợ mô hình này, người quản trị có thể:

1. Stop `docker.service` nhưng để `docker.socket` active.
2. Chạy `docker version`.
3. Kết nối vào socket làm systemd kích hoạt lại `docker.service`.

Hành vi này **phụ thuộc unit/package thực tế**, không phải mọi nền tảng.

### Quan sát socket unit

```bash
systemctl status docker.socket --no-pager
systemctl is-active docker.socket
systemctl cat docker.socket
systemctl show docker.service -p TriggeredBy -p Triggers
```

Với unit có socket activation, khi muốn **dừng hoàn toàn** trong maintenance, người quản trị phải xét cả socket và service theo hướng dẫn của bản cài. Không đơn thuần kết luận daemon “tự khởi động vì restart policy bị lỗi”.

### Lệnh ví dụ thay đổi trạng thái — không chạy trong lab

```bash
# CHỈ MINH HỌA trong maintenance window đã được phê duyệt.
sudo systemctl stop docker.service docker.socket

# Khi kế hoạch cho phép phục hồi:
sudo systemctl start docker.socket
sudo systemctl start docker.service
```

**Không chạy những lệnh này trên máy dùng chung hoặc production mà không có quyền và kế hoạch phục hồi.** Nếu Docker Engine do Desktop/another manager quản lý, systemd unit trên host CLI có thể không phải đối tượng cần tác động.

## 6. `reload` của Docker và `daemon-reload` của systemd hoàn toàn khác nhau

Đây là nhầm lẫn vận hành đặc biệt phổ biến:

```bash
sudo systemctl daemon-reload
```

Lệnh này yêu cầu **systemd reload unit files và drop-ins**. Nó không tự bảo Docker daemon đọc lại tất cả tùy chọn trong `/etc/docker/daemon.json` và không làm ứng dụng/container nhận environment mới.

Còn:

```bash
sudo systemctl reload docker.service
```

yêu cầu **reload service** thông qua hành vi được unit định nghĩa. Docker daemon có thể hỗ trợ reload **một tập setting nhất định** (thường qua SIGHUP), nhưng không phải mọi option đều reloadable và không phải mọi package/unit đều cung cấp `ExecReload`.

### Kiểm tra trước khi dựa vào reload

```bash
systemctl show docker.service -p CanReload -p ExecReload
systemctl cat docker.service
```

Nếu `CanReload=no` hoặc unit không có cơ chế reload thích hợp, `systemctl reload` không phải phương án áp dụng cấu hình. Đọc tài liệu version và lựa chọn maintenance restart có kiểm soát khi cần.

### Ví dụ khác nhau về đối tượng reload

| Thay đổi | Thao tác nào đọc thay đổi? |
| --- | --- |
| Sửa `docker.service` drop-in `ExecStart` hoặc `Environment` | systemd `daemon-reload` cập nhật định nghĩa unit; thường cần service restart để process nhận giá trị mới |
| Sửa tùy chọn Docker daemon hỗ trợ reload | Docker service reload qua unit/daemon được hỗ trợ sau khi validate |
| Sửa tùy chọn Docker daemon **không** hỗ trợ reload | Có thể cần restart daemon trong maintenance window |
| Sửa `environment` của container trong Compose | Cần recreate service container, `systemctl reload docker` không áp dụng |
| Sửa Dockerfile/base image | Cần rebuild image và rollout/recreate container, không dùng reload daemon |

**Không dùng `reload`/`restart` như một phép sửa lỗi mù.** Phải xác định file nào đổi, tiến trình nào sẽ đọc lại file đó và có cần recreate container không.

## 7. Tệp cấu hình daemon và cách kiểm tra không phá dịch vụ

Trên Linux Engine cài theo cách thông thường, Docker daemon có thể dùng:

```text
/etc/docker/daemon.json
```

Một ví dụ **chỉ minh họa**, không ghi đè file thực:

```json
{
  "log-level": "info",
  "live-restore": false
}
```

Các option trong file này phải phù hợp version Docker và cách daemon khởi động. Docker daemon cũng có thể nhận flags từ unit `ExecStart` hoặc cấu hình khác.

### Xem unit và nguồn command-line flags

```bash
systemctl cat docker.service
systemctl show docker.service -p FragmentPath -p DropInPaths
systemctl show docker.service -p ExecStart
```

`systemctl cat` hiển thị unit gốc và các drop-ins theo systemd. Hãy kiểm tra `-H`, `--host`, `--containerd`, `--config-file`, proxy variables hoặc overrides đã được cấu hình ở service.

### Xung đột giữa flags và `daemon.json`

Ví dụ nguy cơ điển hình:

- systemd `ExecStart` đã đặt Docker socket qua `-H fd://`.
- Người quản trị bổ sung `"hosts": ["unix:///var/run/docker.sock"]` vào `daemon.json`.
- Docker có thể từ chối start vì cùng một directive được khai báo cả ở flags và JSON, tùy bản cài.

Không sửa bằng cách xóa bừa `ExecStart`/`docker.socket`. Cần hiểu socket activation, unit dependencies và cấu hình mà package đang hỗ trợ.

### Validate config trước khi áp dụng

Ở Docker Engine phiên bản hỗ trợ, có thể dùng:

```bash
# Chỉ validate, không chạy daemon thứ hai:
sudo dockerd --validate --config-file=/etc/docker/daemon.json
```

Xác minh cú pháp hỗ trợ của phiên bản cài đặt:

```bash
dockerd --help
```

**Lưu ý:** validate cấu hình giúp phát hiện một số lỗi JSON/setting/flag, nhưng **không chứng minh** daemon start thành công, plugin hoạt động, network có đủ quyền hay ứng dụng sẵn sàng. Nó cũng không thay thử nghiệm staging. Nếu công cụ báo lỗi do một option chỉ tồn tại trong unit flags, phải đối chiếu cấu hình khởi động thực tế.

### Không mở Docker API ra Internet để “dễ giám sát”

Docker socket/API có đặc quyền cao. Tránh cấu hình `tcp://0.0.0.0:2375` không bảo vệ TLS/xác thực. Nếu cần quản trị daemon ở xa, dùng giải pháp SSH/TLS có xác thực, network restriction, audit và quyền tối thiểu theo môi trường.

## 8. Daemon logs là gì và vì sao khác `docker logs`?

Ba nguồn dữ liệu dễ bị nhầm:

| Nguồn | Ai phát sinh? | Dùng khi nào? |
| --- | --- | --- |
| **Docker daemon logs** | `dockerd`, unit systemd, backend logging của host | Daemon start/stop, lỗi image/network/storage/API, plugin/bridge |
| **Container logs** | Stdout/stderr của ứng dụng qua logging driver Docker | Stack trace ứng dụng, request log, business error |
| **Docker events** | Docker Engine event stream (create/start/die/oom/health_status...) | Trình tự thay đổi vòng đời và một số sự kiện Engine |
| **Containerd/runtime logs** | `containerd`, runtime/shim/system service | Tạo container/task, OCI runtime failure, shim/namespace |
| **Kernel/host logs** | Kernel/system services trên host | OOM, filesystem error, device/driver, firewall hoặc network |
| **Gateway/database logs** | Dịch vụ phụ thuộc bên ngoài | TLS/auth, HTTP routing, DB/queue latency hoặc lỗi backend |

### Một ví dụ phân biệt

`docker run` thất bại trước khi process ứng dụng được tạo:

```text
Error response from daemon:
failed to create task for container: ...
```

Khi đó **không thể mong `docker logs APP` chứa stack trace của app**, vì app có thể chưa bắt đầu. Cần xem output API/CLI, daemon journal, containerd service logs và host/kernel evidence.

Ngược lại, container đã start thành công nhưng API trả HTTP 500 vì bug logic trong ứng dụng thì `docker logs`/APM thường hữu ích hơn daemon journal.

## 9. `journalctl`: cách đọc Docker daemon logs trên Linux systemd

Nếu Engine được quản lý bởi systemd và stdout/stderr của daemon đi tới journald theo unit, cách phổ biến:

```bash
sudo journalctl -u docker.service --no-pager -n 100
```

Các cờ quan trọng:

| Tùy chọn | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `-u docker.service` | Chỉ journal của unit Docker | `journalctl -u docker.service` |
| `-u containerd.service` | Thêm/đọc unit containerd khi chạy riêng | `journalctl -u containerd.service` |
| `-b` | Giới hạn vào **boot hiện tại** | `journalctl -u docker.service -b` |
| `-b -1` | Xem boot trước **nếu journal còn dữ liệu boot đó** | `journalctl -u docker.service -b -1` |
| `-n 100` | Xem 100 dòng gần nhất | `journalctl -u docker.service -n 100` |
| `--since` | Lọc từ thời điểm | `--since "30 minutes ago"` |
| `--until` | Lọc tới thời điểm | `--until "2026-11-30 12:00:00"` |
| `-f` | Theo dõi liên tục đến khi Ctrl+C | `journalctl -fu docker.service` |
| `-p warning` | Lọc theo mức ưu tiên journald | Có thể che thông tin context ở mức info |
| `-o short-iso` | Hiển thị timestamp dạng ISO dễ so sánh | `journalctl -o short-iso ...` |
| `--utc` | Hiển thị thời gian theo UTC | Hữu ích khi đối chiếu log đa host |
| `--no-pager` | In ra trực tiếp, không qua pager | Dễ dùng trong triage/script |

### Ba lệnh thường đủ cho điều tra ban đầu

```bash
# Nhật ký Docker daemon trong lần boot hiện tại:
sudo journalctl -u docker.service -b -n 150 --no-pager

# Theo khoảng thời gian gần sự cố:
sudo journalctl -u docker.service \
  --since "30 minutes ago" --no-pager -o short-iso

# Đọc cả containerd service nếu hệ thống cài theo mô hình này:
sudo journalctl -u containerd.service -b -n 100 --no-pager
```

Nếu không có quyền journal, `sudo`/membership nhóm `systemd-journal` và policy truy cập phụ thuộc tổ chức. Không tự thay permissions của system logs chỉ để đọc tiện hơn.

### Nhật ký hệ thống có thể không còn sau reboot

Một số Linux distributions cấu hình journald **volatile** thay vì persistent; log boot trước có thể không còn sau restart. Log retention còn phụ thuộc disk quotas, log rotation/vacuum, forwarder và chính sách tổ chức.

Nếu cần bằng chứng điều tra production, cần chuyển/thu thập nhật ký vào hệ thống logging được bảo vệ trước khi mất host. Không tự xóa/vacuum journal khi đang điều tra sự cố chỉ vì đĩa gần đầy.

## 10. Đọc timeline của một lần Docker daemon khởi động

Giả sử output `journalctl` (minh họa, **không phải log thực**) như sau:

```text
10:11:02 systemd[1]: Starting Docker Application Container Engine...
10:11:03 dockerd[1234]: Starting up
10:11:03 dockerd[1234]: Loading containers: start.
10:11:04 dockerd[1234]: Loading containers: done.
10:11:04 dockerd[1234]: Daemon has completed initialization
10:11:04 dockerd[1234]: API listen on /run/docker.sock
10:11:04 systemd[1]: Started Docker Application Container Engine.
```

**Cách đọc theo tầng:**

1. `systemd[1]` nhận yêu cầu start unit.
2. `dockerd` bắt đầu khởi tạo subsystem, metadata và containers.
3. Daemon thông báo hoàn tất init và mở API endpoint.
4. systemd đánh dấu service started.
5. **Chưa có gì trong timeline này chứng minh ứng dụng HTTP/DB bên trong containers đã ready.** Cần healthcheck và smoke test riêng.

Nếu timeline dừng giữa `Loading containers` hoặc xuất hiện lỗi storage/network, hãy tìm dòng log **sớm nhất mô tả nguyên nhân**, không chỉ dòng `Start request repeated too quickly` ở cuối.

### Đừng suy ra “Docker đã dùng hết CPU vì log có nhiều dòng”

Tần suất log cao có thể là dấu hiệu retry, nhưng cần metrics/resource/host evidence để kết luận bottleneck. Log level `debug` sẽ tạo nhiều output hơn `info` ngay cả khi không có sự cố.

## 11. Tìm đúng thông điệp lỗi đầu tiên khi daemon không start

Một failure sequence thường có hai phần:

```text
dockerd: failed to start daemon: <nguyên nhân cụ thể>
systemd: docker.service: Main process exited, code=exited, status=1/FAILURE
systemd: docker.service: Failed with result 'exit-code'.
systemd: docker.service: Start request repeated too quickly.
```

Các dòng systemd phía sau mô tả **hậu quả của start failure**. Nguyên nhân thực nằm ở dòng `dockerd` hoặc `containerd` trước đó, có thể xuất hiện nhiều dòng trước.

### Quy trình đọc có thứ tự

```bash
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b --no-pager -n 200
sudo journalctl -u containerd.service -b --no-pager -n 200
```

Nếu cần nới khoảng thời gian:

```bash
sudo journalctl -u docker.service \
  --since "2 hours ago" --no-pager -o short-iso
```

**Đừng nhấn restart liên tục** khi lỗi có tính quyết định như JSON sai, storage driver không mount được hoặc disk đầy. Restart loop làm khó xác định nguyên nhân, tăng log/disk usage và có thể khiến phụ thuộc mất ổn định.

## 12. Một bảng nhóm nguyên nhân khiến daemon không khởi động

| Dấu hiệu trong log | Giả thuyết cần kiểm tra | Bước tiếp theo |
| --- | --- | --- |
| `invalid character`, parse JSON error | `daemon.json` không hợp lệ | Validate JSON/config, review change diff |
| `the following directives are specified both as a flag and in the configuration file` | Option bị khai báo đồng thời ở unit flags và JSON | Xem `systemctl cat docker.service` và config, sửa một nguồn có chủ đích |
| `failed to start daemon` liên quan network/bridge | Bridge/VPN/firewall/iptables/nftables conflict | Kiểm tra logs và chính sách network, không tự flush firewall |
| `failed to create NAT chain` | Quyền/driver/backend firewall hoặc chain policy | Đối chiếu OS kernel modules và cấu hình iptables/nftables |
| `overlay2`/mount operation not permitted | Backing filesystem, storage driver, userns/rootless compatibility | `docker info` khi API còn lên, host kernel/fs logs |
| `no space left on device` | Disk bytes hoặc inode đã hết | `df -h`, `df -i` ở daemon host |
| `permission denied` với socket/data path | Unix permission, security module, rootless context | UID/GID/ACL/SELinux/AppArmor, socket unit |
| `failed to start containerd` | containerd service/socket/runtime incompatibility | `journalctl -u containerd.service`, package versions |
| TLS/certificate invalid hoặc client auth error | Remote endpoint cert/time/CA không khớp | Kiểm tra cert chain, quyền truy cập và clock |
| `start-limit-hit` / repeated too quickly | Systemd chặn restart loop sau lỗi ban đầu | Tìm **lỗi gốc** trước khi can thiệp restart rate limit |
| Docker daemon PID/socket bị chiếm | Một daemon khác hoặc unit/socket config trùng | Quan sát process/listener, không kill mù |
| Driver/namespace permission errors | Kernel/runtime/cgroup/LSM bị thay sau update | Kiểm tra version, distro support, host journal |

Một số cụm log thay đổi theo Docker version/platform; bảng là **gợi ý nhận diện**, không phải chuỗi cần tìm chính xác từng ký tự.

## 13. Khi Docker CLI báo không thể kết nối daemon

Ví dụ:

```text
Cannot connect to the Docker daemon at unix:///var/run/docker.sock.
Is the docker daemon running?
```

Đừng kết luận nguyên nhân chắc chắn là `dockerd` đã stop. Các khả năng gồm:

1. Daemon thật sự không chạy hoặc không khởi động thành công.
2. Unix socket chưa tồn tại, unit/socket config lỗi hoặc sai path.
3. Client đang dùng context/`DOCKER_HOST` khác mong đợi.
4. Người dùng không có quyền truy cập socket.
5. Rootless daemon đang chạy ở socket thuộc user khác.
6. Docker Desktop backend chưa khởi chạy.
7. Remote SSH/TLS/proxy/network không kết nối được tới daemon.
8. Version/API compatibility hoặc credential error trong client.

### Cây quyết định

```mermaid
flowchart TD
    A["docker ps: Cannot connect"] --> B["docker context show / docker version"]
    B --> C{"Endpoint local Linux systemd?"}
    C -->|"Không"| D["Kiểm tra remote context, Desktop hoặc rootless"]
    C -->|"Có"| E["systemctl status docker.service/docker.socket"]
    E --> F{"Service active?"}
    F -->|"Không"| G["journalctl docker/containerd tìm lỗi start"]
    F -->|"Có"| H["Socket/path/permission/client env"]
    H --> I["docker version / docker info đúng endpoint"]
    G --> J["Sửa nguyên nhân có kế hoạch, rồi verify"]
    D --> J
    I --> K["Kiểm tra container lifecycle và app readiness"]
```

### Kiểm tra socket không thay đổi cấu hình

```bash
# Trên daemon host Linux:
ls -l /var/run/docker.sock
systemctl status docker.socket --no-pager

# Kiểm tra thông tin endpoint ở client:
docker context show
docker version
```

`/var/run` trên nhiều Linux systems là đường tương đương/symlink tới `/run`. Quyền socket thường được quản lý bởi root và nhóm phù hợp; không dùng `chmod 666` để “sửa nhanh”.

**Quyền truy cập Docker socket gần tương đương quyền quản trị cao trên host** trong cấu hình Docker rootful phổ biến. Bổ sung user vào nhóm `docker` không phải một thao tác cấp quyền thấp rủi ro; phải theo policy.

## 14. Daemon `active` nhưng tạo container mới thất bại

Nếu `docker ps` chạy được nhưng `docker run` báo lỗi runtime, đường điều tra khác với daemon API mất hoàn toàn.

### Chọn đúng tầng quan sát

```bash
docker version
docker info
docker ps -a

sudo journalctl -u docker.service -b -n 150 --no-pager
sudo journalctl -u containerd.service -b -n 150 --no-pager

# Trên chính daemon host:
df -h
df -i
```

Nếu container mới có object nhưng process chưa start, `docker inspect CONTAINER` có thể chứa `State.Error`, `ExitCode`, `OOMKilled` hoặc mount/restart metadata giúp khoanh vùng.

```bash
docker inspect CONTAINER \
  --format 'status={{.State.Status}} error={{.State.Error}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
```

Không phải mọi lỗi runtime đều đến từ daemon. Ví dụ:

- App entrypoint không tồn tại hoặc file không executable.
- Architecture không phù hợp, `exec format error`.
- Bind mount source path sai, volume backend không có quyền.
- Container không đủ resource theo cgroup limits.
- SELinux/AppArmor/seccomp policy từ chối syscall.
- Network bridge hoặc port binding conflict.

**Đừng tắt toàn bộ seccomp/SELinux/AppArmor hoặc chạy `--privileged` như giải pháp mặc định** để làm container start được. Phải tìm policy cụ thể và điều chỉnh hẹp.

## 15. Kernel/host logs: dấu hiệu không nằm trong log ứng dụng

Docker dùng chức năng kernel: cgroups, namespaces, overlay filesystem, veth/bridge, netfilter. Nhiều sự cố để lại bằng chứng ở kernel journal.

Trên Linux systemd host:

```bash
sudo journalctl -k -b --no-pager -n 150
sudo journalctl -k --since "30 minutes ago" --no-pager
```

Những sự kiện có thể gặp:

- OOM killer tiêu diệt process/container.
- I/O errors, filesystem readonly, ext4/xfs/overlay warnings.
- Network link state, firewall/kernel module errors.
- Cgroup/resource controller errors hoặc kernel denials.
- Audit/LSM denial nếu hệ thống ghi theo chính sách tương ứng.

### Phân biệt OOM với lỗi daemon

Một container OOM có thể chết trong khi `dockerd` vẫn active. Hãy kiểm tra:

```bash
docker inspect CONTAINER \
  --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} state={{.State.Status}}'
docker stats --no-stream
```

`docker stats` yêu cầu daemon hoạt động và thể hiện mức sử dụng tại thời điểm đo, không phải lịch sử. Kernel log/metrics ở thời điểm OOM là bằng chứng bổ sung. Tránh tăng memory limit vô hạn chỉ để che memory leak.

## 16. `docker events`: dòng sự kiện vòng đời khác nhật ký daemon

`docker events` trả event stream từ Docker Engine, ví dụ:

```bash
docker events
```

Các sự kiện có thể liên quan `create`, `start`, `die`, `stop`, `destroy`, `health_status`, `oom` hoặc cập nhật network/volume tùy loại và phiên bản.

### Lọc events cho một container cụ thể

```bash
# Chạy ở terminal riêng; Ctrl+C để dừng theo dõi.
docker events --filter 'container=engine-ops-logs-lab'
```

Sau đó từ terminal khác, start/stop **đúng container demo của bài lab** để phát sinh events.

**Ba giới hạn cần nhớ:**

1. Events yêu cầu Docker API hoạt động; nếu daemon chết, `docker events` không thay được `journalctl`.
2. Engine event stream và khả năng xem lại lịch sử có giới hạn; nó **không phải audit log lưu vĩnh viễn**.
3. Event `start` chứng minh container được start theo API, **không chứng minh ứng dụng bên trong đã ready**.

Trong môi trường production, cần hệ thống thu thập events/logs/metrics dài hạn có retention và quyền truy cập phù hợp.

## 17. `docker logs`: chỉ phản ánh output của container theo logging driver

Ví dụ:

```bash
docker logs --timestamps --tail 100 api
docker logs -f --since "10m" api
```

Đây là log **stdout/stderr của process container** qua driver Docker được cấu hình. Nó không phải file nhật ký của daemon `dockerd`.

### Logging driver ảnh hưởng đến khả năng truy xuất

Một Docker daemon có default logging driver; service/container có thể override. Có driver ghi local, `json-file`, `journald` hoặc gửi dữ liệu tới backend ngoài tùy môi trường.

```bash
docker info --format 'default_logging_driver={{.LoggingDriver}}'
docker inspect CONTAINER \
  --format '{{json .HostConfig.LogConfig}}'
```

Một số driver/backends không cho phép `docker logs` đọc đầy đủ dữ liệu theo cách thường thấy, hoặc dùng cơ chế dual logging/local cache tùy cấu hình và phiên bản. Nếu log không xuất hiện, kiểm tra logging driver và hệ thống thu thập log, **không kết luận ứng dụng không ghi log**.

### Container dùng `journald` vẫn không làm daemon log và app log thành một

Nếu container logging driver là `journald`, container stdout/stderr có thể xuất hiện trong journal với metadata phân biệt. Nhưng:

- `journalctl -u docker.service` thường xem log của **unit daemon**, không phải tất cả container logs.
- App logs có thể có fields như container name/ID theo cách driver gắn metadata.
- Sự kiện Engine, log unit và log container vẫn là những nguồn khác nhau.

**Không đổi logging driver trên host production chỉ để “lệnh docker logs dễ chạy”** mà chưa đánh giá retention, performance và pipeline observability.

## 18. So sánh ba timeline trong một sự cố

Giả sử một API trả HTTP 503 rồi container bị restart:

| Thời điểm | Nguồn | Ví dụ thông tin | Câu hỏi được giải đáp |
| --- | --- | --- | --- |
| 10:00:01 | Docker events | `container start` | Container được start khi nào? |
| 10:00:03 | Container logs | `Application booting` | Process ứng dụng làm gì? |
| 10:00:10 | Container health | `health_status: unhealthy` | Probe đã fail đủ điều kiện chưa? |
| 10:00:10 | Daemon journal | Có thể không có log tương ứng | Daemon có lỗi quản lý không? |
| 10:00:12 | Gateway logs | `upstream returned 503` | User thực sự nhận lỗi gì? |
| 10:01:00 | Container logs | `DB connection timeout` | Nguyên nhân nghiệp vụ/dependency |
| 10:02:00 | Events | `die` hoặc `restart` nếu process lifecycle đổi | Có xảy ra container process transition? |

**Không gán một event Docker với một bản ghi journal duy nhất**; các nguồn có phạm vi khác nhau và timestamp có thể bị lệch khi các host không đồng bộ clock.

### Đồng bộ thời gian

Khi ghép log qua host:

- Xem timezone local và UTC của journal/log collector.
- Kiểm tra NTP/time synchronization giữa các hosts.
- Ghi rõ timestamp của deployment/change.
- Dùng correlation ID/request ID nếu ứng dụng/gateway có hỗ trợ.
- Không suy ra quan hệ nhân quả chỉ từ hai dòng log có giây gần nhau.

## 19. Rootless Docker: daemon của user, không phải service rootful

Với Docker Engine rootless được cài theo cách hỗ trợ, daemon có thể chạy dưới **systemd user service**, không phải `docker.service` system-wide.

Lệnh quan sát thường phù hợp:

```bash
systemctl --user status docker.service --no-pager -l
systemctl --user is-active docker.service
journalctl --user -u docker.service -n 100 --no-pager
```

Socket có thể nằm ở đường dẫn kiểu:

```text
/run/user/<UID>/docker.sock
```

và CLI thường dùng context/rootless endpoint phù hợp. Đừng mặc định `/var/run/docker.sock` luôn là socket được dùng.

### Khác biệt điều hành

| Cấu hình | Rootful Engine phổ biến | Rootless Engine theo user |
| --- | --- | --- |
| Service management | `sudo systemctl ... docker.service` | `systemctl --user ... docker.service` |
| Journal | `sudo journalctl -u docker.service` | `journalctl --user -u docker.service` |
| Socket | `/run/docker.sock` hoặc đường tương ứng | `/run/user/<UID>/docker.sock` khi cấu hình |
| Process privilege | Daemon thường chạy root | Daemon chạy dưới user, namespace mapping theo cấu hình |
| Enable at boot | Unit/system boot policy | User session/linger policy khi được cấu hình |
| Network/storage limits | Theo host/daemon | Có thể có giới hạn khác do rootless |

Rootless không có nghĩa “không cần vá kernel/daemon” và không làm biến mất nhu cầu quản lý log/backup. Nó giảm một số đặc quyền nhưng vẫn phải kiểm soát user, namespaces và kết nối tới host.

### Đừng dùng `sudo systemctl restart docker` để điều khiển daemon rootless của user

Lệnh đó có thể tác động **một daemon rootful khác**, hoặc không có unit nào. Hãy kiểm tra context/socket và chạy `systemctl --user` dưới đúng tài khoản sở hữu daemon.

Nếu cần rootless service chạy khi user không đăng nhập, systemd **linger** có thể liên quan; đây là policy của hệ thống và cần quyền/phê duyệt phù hợp, không tự bật cho mọi user.

## 20. Docker Desktop: không mặc định có systemd service trên máy CLI

Docker Desktop trên Windows/macOS thường vận hành Docker Engine trong backend/VM với cơ chế quản lý riêng. Không thể giả định:

```bash
sudo systemctl restart docker
```

trên host Windows/macOS sẽ điều khiển đúng Docker Desktop Linux Engine.

Khi gặp lỗi:

1. Xác định Docker Desktop đang chạy hay backend bị stop.
2. Kiểm tra Docker Desktop version, Docker context và Engine client/server.
3. Dùng giao diện **Troubleshoot / diagnostics / log collection** của phiên bản Desktop tương ứng.
4. Đọc release notes/các thành phần WSL/VM/file sharing/proxy/VPN liên quan.
5. Xác minh images, containers và volumes trước khi chọn bất kỳ thao tác reset nào.

**Reset to factory defaults** hay các thao tác dọn dữ liệu Desktop có thể làm mất resources. Không dùng nó như bước đầu tiên khi `docker ps` mất kết nối.

### Docker Engine trên Windows Server là trường hợp khác

Windows Server có thể vận hành Docker Engine/Windows container runtime theo dịch vụ Windows và logging backend phù hợp. Quy trình khác với `systemctl` trên Linux; cần dùng công cụ quản lý service và Event Viewer/Windows Event Log theo bản cài. Không lấy hướng dẫn systemd của bài làm recipe áp dụng nguyên xi cho Windows Server.

## 21. Docker daemon không dùng systemd: tra đúng trình quản lý dịch vụ

Một số môi trường dùng OpenRC, SysV init, supervisord hoặc process manager riêng, ví dụ trên một số Linux distributions.

Khi đó:

- `systemctl` có thể không có hoặc không quản lý Docker daemon.
- Nhật ký có thể ở syslog, host log files, tập trung logging hoặc output của process manager.
- Cấu hình daemon có thể dùng flags/tệp khác với Linux package Docker CE trên systemd.
- Không khởi động một **`dockerd` thứ hai** bằng shell trên host đang có daemon chỉ vì không thấy `docker.service`.

### Vì sao `dockerd -D` không phải lệnh xem log an toàn?

`dockerd -D` là cách chạy Docker daemon trong chế độ debug/foreground ở một số tình huống phát triển/chẩn đoán; nếu chạy trực tiếp trên host đang có daemon, nó có thể tranh socket, network, storage directory hoặc tài nguyên quản lý.

Để **xem log của daemon hiện tại**, hãy đọc output từ **process manager đang quản lý nó**. Chỉ dùng debug daemon riêng trong môi trường cô lập với sockets/data dirs khác khi có kế hoạch rõ ràng.

## 22. Nhật ký nhiều hay ít phụ thuộc log level và retention

Daemon hỗ trợ các mức logging theo cấu hình/version. Mức `debug` thường sinh nhiều dòng hơn `info`, hữu ích khi chẩn đoán sâu nhưng cũng có rủi ro:

- Log volume lớn, chiếm disk hoặc journal quota.
- Chứa metadata về registry, network, request/paths hoặc thông tin nhạy cảm.
- Tăng noise khiến tìm lỗi gốc khó hơn.
- Chi phí thu thập/logging pipeline tăng.
- Nếu chưa có retention, có thể đẩy host đến disk-pressure.

### Cách xử lý khi cần debug trong thời gian ngắn

1. Xác nhận lỗi khó tái hiện và vì sao `info`/`warning` không đủ.
2. Chọn staging hoặc một node ít rủi ro trước.
3. Biết Docker daemon/version có hỗ trợ reload log level không; kiểm tra trước.
4. Đặt thời gian bật debug, giới hạn người đọc log, bảo vệ secrets.
5. Thu thập dữ liệu, khôi phục level chuẩn và ghi nhận kết quả.
6. Kiểm tra disk/journal usage và retention.

Không sửa `daemon.json` bật debug vĩnh viễn rồi restart production không kiểm soát.

### Xem journal usage một cách read-only

```bash
journalctl --disk-usage
df -h
df -i
docker system df -v
```

`journalctl --disk-usage` chỉ tính lượng journal mà journald quản lý, không đại diện tổng Docker image layers, volumes, container logs và bind mounts. `docker system df -v` cũng không bao quát mọi byte từ host-side journald, bind mounts hay external storage. Phải nhìn cả hai bên.

## 23. Bảo mật nhật ký: log là bằng chứng và cũng là dữ liệu nhạy cảm

Daemon/kernel/container logs có thể chứa:

- Tên host, path, image repository, network topology, service labels.
- Dấu vết registry endpoints, image tags/digests và request metadata.
- Lỗi TLS, credential/auth, thông tin trong command hoặc environment nếu phần mềm log sai.
- Dữ liệu nghiệp vụ trong stdout/stderr ứng dụng.
- Thông tin user/session hoặc PII trong request logs.

**Nguyên tắc:**

- Chỉ cấp quyền đọc host journal và Docker socket cho người thực sự cần.
- Không đưa toàn bộ `docker info`, `journalctl` hoặc `docker inspect` chưa lọc lên issue công khai.
- Redact secrets nhưng giữ timestamp, error code, version và correlation IDs cần thiết.
- Thiết lập retention/rotation và log forwarding theo quy định dữ liệu.
- Bảo vệ tính toàn vẹn nhật ký khi phục vụ audit/incident response.
- Không xóa journal hoặc reset Docker data store khi chưa thu thập bằng chứng quan trọng.
- Khi chia sẻ stack trace, loại token, session cookie, private key, database URL chứa mật khẩu.

### Docker group không phải quyền quan sát log vô hại

Một user được quyền gọi Docker API rootful trên host thường có khả năng tạo container với mounts/privileges rất mạnh. Đừng mở rộng nhóm `docker` cho mọi người chỉ để đọc daemon logs; có thể cấp quyền journal **riêng** theo chính sách và dùng hệ thống observability thay cho quyền quản trị host.

## 24. Lab an toàn: đối chiếu container log, Docker events và daemon journal

Lab này **không yêu cầu sửa unit**, không bật debug, không thay `daemon.json` và không restart daemon thật. Nó chỉ tạo **một container Alpine thử nghiệm** rồi quan sát ba nguồn log.

Yêu cầu: Docker Engine hoặc Docker Desktop hoạt động, quyền pull `alpine:3.21` nếu image chưa có, quyền tạo container demo trong daemon đúng context. Đối với phần `journalctl`, chỉ thực hiện nếu bạn thực sự ở **Linux host dùng systemd** và có quyền đọc journal; nếu không, xem hướng dẫn tương ứng cho Desktop/rootless phía trên.

**An toàn:** tên `engine-ops-logs-lab` phải chưa thuộc container khác. Nếu đã có, không xóa hay thay thế; chọn tên demo mới và thay đồng nhất trong các lệnh.

### 24.1. Xác định endpoint và trạng thái (đọc-only)

```bash
docker context show
docker version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}}'
docker ps --filter name=engine-ops-logs-lab
```

Nếu `docker version` không kết nối được daemon, **không chạy lab**; hãy chẩn đoán theo mục 13.

### 24.2. Chạy một container chỉ in log

```bash
docker run -d \
  --name engine-ops-logs-lab \
  --label training.scope=engine-log-lab \
  --network none \
  alpine:3.21 \
  sh -c 'echo "APP_STDOUT: demo started"; echo "APP_STDERR: demo sample" >&2; sleep 900'
```

Container chỉ in hai dòng rồi ngủ tạm thời. Nó không publish port, không mount host, không có volume và không cần thêm capabilities. `--network none` giúp tránh phát sinh kết nối ngoài không cần thiết; lần pull image ban đầu do daemon thực hiện và có thể cần network.

### 24.3. Xem container stdout/stderr

```bash
docker logs --timestamps --tail 50 engine-ops-logs-lab

docker inspect engine-ops-logs-lab \
  --format 'id={{.Id}} image={{.Image}} status={{.State.Status}}'
```

Kết quả log mang tính minh họa:

```text
2026-11-30T09:00:00.000000000Z APP_STDOUT: demo started
2026-11-30T09:00:00.000000000Z APP_STDERR: demo sample
```

Thời điểm thực tế thay đổi. Đây là output của lệnh `sh` **trong container**, không phải lời báo của `dockerd` về trạng thái socket.

### 24.4. Xem daemon journal nếu là Linux systemd host

```bash
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b -n 80 --no-pager
sudo journalctl -u containerd.service -b -n 60 --no-pager
```

Bạn có thể thấy sự kiện daemon/service khác với hai dòng `APP_STDOUT` và `APP_STDERR`.

**Không bảo đảm** thao tác khởi tạo container bình thường sẽ tạo một dòng daemon journal riêng: mức log và cách Engine ghi dữ liệu có thể khác. Mục đích là **biết đọc đúng nguồn**, không ép phải tìm thấy một chuỗi cố định.

Nếu chạy Docker Desktop hoặc remote daemon, `journalctl` trên laptop CLI không phải nguồn journal phù hợp; bỏ qua phần này hoặc truy cập nhật ký phía server bằng kênh được phép.

### 24.5. Theo dõi events khi dừng và start đúng container demo

Trong terminal thứ nhất:

```bash
docker events --filter 'container=engine-ops-logs-lab'
```

Giữ terminal này mở trong thời gian thử, nhấn **Ctrl+C** khi kết thúc.

Trong terminal thứ hai, sau khi xác nhận `engine-ops-logs-lab` đúng là container demo:

```bash
docker stop engine-ops-logs-lab
docker start engine-ops-logs-lab

docker ps --filter name=engine-ops-logs-lab
docker logs --tail 10 engine-ops-logs-lab
```

Terminal sự kiện thường hiển thị những event kiểu `stop`, `start` và các bước liên quan theo phiên bản. Container có thể in lại dòng `APP_STDOUT` khi process khởi động lại. Số lượng/thứ tự event và output phụ thuộc Engine/platform.

**Điều chứng minh được:** `docker events` biểu diễn vòng đời container; `docker logs` biểu diễn stdout/stderr app; journal biểu diễn hoạt động của unit/daemon. Ba nguồn **không thay thế nhau**.

### 24.6. Dọn đúng đối tượng lab

Sau khi đã xác nhận ID/label thuộc đúng lab và không còn cần dữ liệu log:

```bash
docker inspect engine-ops-logs-lab \
  --format '{{index .Config.Labels "training.scope"}}'

# Chỉ xóa đúng container demo sau khi nhãn là engine-log-lab:
docker rm -f engine-ops-logs-lab
```

Không chạy `docker system prune` hoặc `docker volume prune`. Vì demo không có named volumes, việc xóa container không ảnh hưởng data volumes của project khác.

## 25. Sự cố mẫu A: daemon fail sau khi sửa cấu hình

Giả sử một kỹ sư sửa `/etc/docker/daemon.json`, sau đó Docker API mất kết nối. Mục tiêu là **chẩn đoán nguyên nhân trước khi thử lại**.

### Dấu hiệu

```text
docker ps
→ Cannot connect to Docker daemon ...

systemctl status docker.service
→ failed / exit-code
```

### Thu thập bằng chứng

```bash
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b -n 200 --no-pager
systemctl cat docker.service
```

Nếu journal cho thấy JSON invalid hoặc duplicate directive, hãy:

1. So sánh thay đổi gần nhất của `daemon.json` và các unit drop-ins.
2. Kiểm tra config bằng validator của phiên bản đã cài.
3. Đánh giá systemd `ExecStart` có đang cung cấp cùng option không.
4. Phục hồi **config đã kiểm chứng**, không xóa bỏ toàn bộ daemon configuration.
5. Chỉ khởi động lại/reload theo kế hoạch và kiểm tra API sau thay đổi.

**Không khắc phục bằng cách xóa `/var/lib/docker`.** Image store, containers metadata và volumes là tài sản dữ liệu; lỗi JSON không yêu cầu reset toàn bộ Docker data root.

## 26. Sự cố mẫu B: nâng kernel, daemon active nhưng containers không start

Sau khi cập nhật OS/kernel, `systemctl is-active docker` báo `active`, nhưng container start thất bại với lỗi overlay/cgroup hoặc OCI runtime.

### Quy trình khoanh vùng

```bash
# Trên Linux daemon host:
uname -r
cat /etc/os-release
systemctl status docker.service --no-pager

# Qua đúng Docker context:
docker version
docker info
docker ps -a

# Trên daemon host:
sudo journalctl -u docker.service -b -n 150 --no-pager
sudo journalctl -u containerd.service -b -n 150 --no-pager
sudo journalctl -k -b -n 150 --no-pager
```

Đối chiếu:

- Kernel đang boot với kernel/package dự kiến sau maintenance.
- Docker Engine/containerd/runc version và compatibility.
- Storage driver/backing filesystem.
- Cgroup version/controller.
- Security module denials hoặc mount permission.
- Khả năng khôi phục từ host snapshot/previous kernel theo runbook.

**Không đổi sang `--privileged` cho mọi container** chỉ để vượt lỗi cgroup/namespace chưa hiểu. Điều đó làm tăng quyền rất mạnh mà không bảo đảm giải quyết nguyên nhân gốc.

## 27. Sự cố mẫu C: Docker daemon chạy, nhưng đĩa hoặc journal đầy

Khi host disk gần đầy, Docker có thể không ghi metadata/container writable layer/logs hoặc pull image mới. Journal nhiều dữ liệu cũng có thể chiếm một phần dung lượng host.

### Quan sát trước khi dọn

```bash
df -h
df -i
journalctl --disk-usage
docker system df -v
docker ps --size
```

So sánh:

- `df -h`: dung lượng filesystem.
- `df -i`: inode usage, giúp phát hiện trường hợp **còn byte nhưng hết inode**.
- `journalctl --disk-usage`: dung lượng journal ở phía host.
- `docker system df -v`: image/container/volume/build cache theo Engine.
- `docker ps --size`: writable layer/container size theo Engine, **không cộng toàn bộ volume hoặc logging backend**.

### Bảo vệ bằng chứng và dữ liệu

Không tự thực hiện:

```text
rm -rf /var/lib/docker
docker system prune --all --volumes
journalctl --vacuum-time=1s
truncate -s 0 /var/log/...
```

trên hệ thống đang điều tra. Những thao tác đó có thể xóa dữ liệu, backup/log evidence hoặc phá image rollback. Hãy xác định phần tiêu thụ dung lượng, retention policy, owner và tác động trước khi dọn một đối tượng cụ thể.

Khi cần log rotation cho ứng dụng, ưu tiên cấu hình logging driver và retention từ lúc tạo container; thay default logging config của daemon **không tự áp dụng cho mọi container đã được tạo trước đó**. Kiểm tra policy của driver và rollout container hợp lệ.

## 28. Chuẩn bị bảo trì daemon có kiểm soát

Một thay đổi chủ động như nâng Docker Engine, cập nhật daemon config hoặc reboot host cần kiểm chứng nhiều tầng.

```mermaid
flowchart TD
    A["Change request được phê duyệt"] --> B["Inventory daemon/container/volumes"]
    B --> C["Backup + restore plan + maintenance window"]
    C --> D["Staging validation / compatibility"]
    D --> E["Drain traffic nếu có khả năng"]
    E --> F["Stop/reload/restart/update theo plan"]
    F --> G["Docker service + API + runtime checks"]
    G --> H["Health, logs, network, storage, smoke tests"]
    H --> I{"Tiêu chí đạt?"}
    I -->|"Có"| J["Đưa traffic trở lại + giám sát"]
    I -->|"Không"| K["Thu evidence + recovery/rollback"]
```

### Trước khi thay đổi

- Xác nhận **đúng Docker context và daemon host**.
- Kiểm tra Engine, OS/kernel, containerd/runc, Compose/Buildx versions.
- Ghi danh sách critical containers, restart policies, healthcheck, volumes và networks.
- Xác nhận backup dữ liệu quan trọng/khả năng restore.
- Đọc Docker/OS release notes và config compatibility.
- Kiểm tra disk/inode headroom cho image, logs và temp files.
- Chốt maintenance window, thông báo service owners và theo dõi SLO.
- Nếu có nhiều nodes, rút traffic và cập nhật từng failure domain.
- Ghi quyết định có dùng live-restore hay không dựa trên **đúng tình huống được hỗ trợ**.

### Sau khi thay đổi

```bash
# Trên daemon host Linux systemd:
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b -n 100 --no-pager

# Qua đúng context của daemon:
docker version
docker info
docker ps -a
```

Sau đó kiểm tra:

1. Khởi tạo container test được trên runtime mới.
2. App services có state đúng, mounts/volumes/ports/DNS bình thường.
3. Health/readiness và business smoke tests pass.
4. Image/digest, config và secrets đúng với release target.
5. Không có lỗi mới ở kernel/containerd/daemon journal.
6. Logging/metrics/alerts và disk utilization bình thường.
7. Có đường rollback/recovery nếu phát sinh regression sau khi đưa traffic trở lại.

**Đừng gọi bảo trì thành công chỉ vì `docker version` in ra số phiên bản mới.** Cần xác minh ứng dụng thực sự có khả năng phục vụ và dữ liệu không bị hỏng.

## 29. `live-restore` không bảo đảm daemon restart không gián đoạn

Docker có tùy chọn **live restore** để giữ một số standalone container processes chạy khi daemon trở nên không khả dụng, theo phiên bản và điều kiện hỗ trợ.

Ví dụ tham khảo:

```json
{
  "live-restore": true
}
```

Nhưng:

- Không bảo vệ được **host reboot hoặc kernel reboot**.
- Không được bảo đảm hoạt động qua mọi nâng cấp daemon không tương thích.
- Không thay thế load balancing, readiness hoặc multi-host failover.
- Các thao tác tạo/quản lý container mới không hoạt động bình thường khi daemon chưa trở lại.
- Nếu daemon ngừng đọc stdout/stderr quá lâu, buffer log có thể đầy và ảnh hưởng tiến trình ghi log.
- Có khác biệt giữa standalone containers và Swarm-managed services.

Do vậy hãy **thử trên staging** theo đúng bản Docker đang dùng; không dùng `live-restore` làm lời hứa zero downtime để bỏ qua maintenance window/backup.

## 30. CI/CD và tự động hóa: đọc trạng thái an toàn, thay đổi có điều kiện

Một số job automation cần biết daemon nào chạy và tình trạng của nó. Đừng dùng những vòng lặp tự động `systemctl restart docker` khi API chậm; chúng có thể tạo outage lan rộng.

### Checks an toàn hơn khi điều tra

```bash
docker context show
docker version
docker info --format 'daemon={{.Name}} driver={{.Driver}}'
docker ps --format '{{.Names}} {{.Status}}'
```

Nếu kết quả cho thấy daemon không hoạt động, pipeline nên:

1. Phân loại lỗi endpoint/context/auth/network với daemon failure.
2. Thu thập event/status hoặc gửi cảnh báo phù hợp; nếu API down, dùng host journal agent/monitor.
3. Không tự reset `daemon.json` hoặc xóa volumes.
4. Tách check service health với check ứng dụng nghiệp vụ.
5. Chỉ thực hiện remediation/restart khi có runbook, owner, giới hạn lần thử và điều kiện an toàn.

### Không đặt Docker socket trong mọi CI container

Mount `/var/run/docker.sock` vào một build/test container cho quyền mạnh với host daemon. Nếu pipeline cần build, cân nhắc builder được cô lập, runner chuyên biệt, rootless/remote build service hoặc phương án có kiểm soát quyền.

**Audit sự thay đổi daemon** cần ghi ai đã áp dụng config/update, phiên bản trước/sau, log evidence và kết quả sau rollout.

## 31. Ma trận chẩn đoán theo triệu chứng

| Triệu chứng | Nguồn xem trước | Nhóm giả thuyết | Hướng xử lý |
| --- | --- | --- | --- |
| `docker ps` báo Cannot connect | Context/client + `systemctl`/journal phía host | Daemon stop, socket, permission, remote endpoint | Kiểm tra đúng daemon, đọc lỗi start |
| `systemctl active` nhưng CLI không vào được | Socket/context/TLS/client metadata | Context khác, socket access, API endpoint | Kiểm tra `docker version`/endpoint |
| Docker daemon vừa crash lúc start | `journalctl -u docker.service` | Config JSON, duplicate flags, disk, runtime | Đọc lỗi gốc, validate config |
| `Start request repeated too quickly` | Journal các dòng trước | Startup fail lặp, systemd rate limiting | Sửa nguyên nhân gốc trước khi start lại |
| `docker run` tạo container lỗi | CLI output + daemon/containerd journal | OCI runtime, mount, network, cgroup | Inspect container state, host kernel |
| API container HTTP 500 | `docker logs`, APM, gateway logs | App logic, dependency | Debug ứng dụng, không restart daemon mù |
| Container unhealthy nhưng running | `docker inspect .State.Health` | Probe, startup, dependency | Kiểm tra readiness/liveness hợp đồng |
| Container OOMKilled | `docker inspect` + kernel journal | Memory limit/host pressure | Resource profiling và tuning |
| Container `docker logs` rỗng | `HostConfig.LogConfig`/logging backend | Driver, collector, app không ghi stdout | Kiểm tra đúng pipeline log |
| `journalctl -u docker` không có dòng APP_LOG | Daemon/unit journal không phải app stdout | Đang xem nhầm nguồn | Dùng `docker logs`/container logging backend |
| Container start xong rồi die | `docker events` + `docker logs` | Entrypoint exit/crash | Inspect exit code và app error |
| `docker stop` xong daemon tự lên lại | `docker.socket`/unit triggers | Socket activation | Kiểm tra socket/service scope |
| Sửa `daemon.json` nhưng không áp dụng | Reload support/daemon restart | Thay đổi chưa được daemon đọc | Kiểm tra `CanReload` và maintenance plan |
| `systemctl daemon-reload` xong vẫn config cũ | Unit reload khác daemon reload | Nhầm đối tượng | Xác định config và áp dụng đúng tầng |
| Không có `docker.service` trên laptop | Desktop/rootless/remote/non-systemd | Sai platform/host | Dùng backend/service manager đúng |
| Kernel reboot xong container không lên | Host/kernel/daemon journal | Service enable/restart policy/mounts | Xác nhận boot + storage/network |
| Docker pull/build lỗi TLS/DNS | Daemon logs + network/proxy/cert | Host proxy, CA, registry auth | Test từ đúng daemon endpoint |
| Disk đầy dù `docker system df` nhỏ | Host journal, bind mount, filesystem, inodes | Logger/disk backend ngoài Docker accounting | `df`/`journalctl --disk-usage` |
| Cổng publish lỗi | Daemon journal + host listener/firewall | Host port conflict, rootless network policy | Chọn đúng port/network, không flush firewall |
| Rootless Docker không có log ở system journal | `journalctl --user` | Per-user service | Đọc đúng user unit |
| Docker context mới nhưng volume cũ “mất” | Context + volume inventory | Đang dùng daemon/backend khác | Không tạo volume mới rồi kết luận dữ liệu mất |
| Bật debug xong journal tăng mạnh | Daemon log level/journal usage | Log verbosity cao | Hạn chế thời gian debug, rotation policy |

## 32. Bài tập và câu hỏi tự kiểm tra

**Bài 1 – Client và server.** `docker version` hiển thị phần `Client` nhưng không có `Server` và báo `Cannot connect`. Có thể khẳng định toàn bộ containers đã dừng không? Ba bước kiểm tra tiếp theo là gì?

**Bài 2 – Systemd state.** `systemctl is-enabled docker.service` trả `enabled` nhưng `is-active` trả `inactive`. Ý nghĩa của hai kết quả này khác nhau ở đâu?

**Bài 3 – Socket activation.** Bạn stop `docker.service`, nhưng một lệnh `docker version` sau đó khiến daemon chạy lại. Cơ chế nào có thể gây ra hiện tượng và cần xem unit nào?

**Bài 4 – Reload.** Người vận hành sửa `ExecStart` bằng drop-in, chạy `systemctl daemon-reload` rồi kết luận daemon đã dùng flags mới. Nhận định này sai ở đâu? Đâu là bước kiểm chứng?

**Bài 5 – Container log vs daemon journal.** Process API in stack trace do database timeout. `journalctl -u docker.service` không có stack trace. Nên đọc ở đâu và vì sao?

**Bài 6 – Daemon failed.** Log cuối có `Start request repeated too quickly`. Có nên chỉ chạy `systemctl reset-failed docker` rồi restart lặp lại không? Phải tìm dòng nào trước?

**Bài 7 – JSON config.** Docker service không start sau khi thêm `hosts` vào `daemon.json`. `systemctl cat docker.service` cho thấy `-H fd://`. Vì sao có thể xung đột?

**Bài 8 – Rootless.** User A chạy rootless Docker nhưng admin gõ `sudo journalctl -u docker.service` và không thấy lỗi. Bạn chọn cách kiểm tra nào theo đúng user service?

**Bài 9 – Docker Desktop.** Trên laptop Windows dùng Docker Desktop, `systemctl status docker` không hoạt động. Nên xác định những thành phần nào trước khi reset backend?

**Bài 10 – Event stream.** Một container `start` rồi `die` sau hai giây. `docker events` và `docker logs` lần lượt trả lời hai câu hỏi gì?

**Bài 11 – Daemon API khỏe nhưng run lỗi.** `docker ps` chạy được, `docker run` trả `OCI runtime create failed`. Nên thu các log và metadata nào trước khi thử tắt seccomp?

**Bài 12 – Kernel OOM.** Container exit code 137. Có thể kết luận chắc chắn OOM không? Cần dùng `docker inspect` và nguồn nào để xác minh?

**Bài 13 – Remote context.** CLI trên máy A dùng context trỏ tới host B. `journalctl -u docker.service` trên A không có lỗi B. Vì sao và làm sao thu đúng logs?

**Bài 14 – Disk full.** `docker system df -v` cho thấy image store nhỏ nhưng `df -h` báo filesystem gần đầy. Kể ít nhất bốn nguồn dữ liệu có thể nằm ngoài thống kê đó.

**Bài 15 – Maintenance.** Bạn cần nâng Docker Engine trên một host chạy API và DB. Vì sao restart daemon chưa được phê duyệt là rủi ro? Liệt kê tối thiểu sáu điều kiện trước/sau cần xác minh.

**Bài 16 – Live restore.** `live-restore=true` có làm container tiếp tục chạy sau host reboot và qua mọi major Engine upgrade không? Những giới hạn nào phải kiểm tra?

**Bài 17 – Security.** Một nhân viên đề xuất `chmod 666 /var/run/docker.sock` để mọi người đọc daemon logs. Vì sao nguy hiểm và giải pháp nào giảm quyền hơn?

**Bài 18 – Lab.** Trong lab, `docker logs engine-ops-logs-lab` hiển thị `APP_STDOUT` nhưng `journalctl -u docker` không có dòng đó. Đây có phải lỗi Docker không? Giải thích.

### Đáp án định hướng

1. Không. Có thể lỗi daemon API/context/permissions trong khi process container vẫn tồn tại. Kiểm tra context/endpoint, unit/socket nếu đúng Linux host, journal daemon/containerd.
2. `enabled` nói về chính sách tự start theo unit; `inactive` nói về trạng thái chạy hiện tại.
3. `docker.socket` với socket activation; xem `systemctl status/cat docker.socket` và các thuộc tính `TriggeredBy`/`Triggers` phù hợp.
4. `daemon-reload` chỉ cho systemd đọc lại unit definitions; process đang chạy chưa chắc đổi flags. Xem `systemctl show ExecStart` và daemon runtime, áp dụng restart theo maintenance plan nếu cần.
5. `docker logs API` hoặc backend logging container/APM; daemon journal phản ánh `dockerd`, không mặc nhiên chứa app stdout/stderr.
6. Không. Tìm lỗi `dockerd`/`containerd` ban đầu (JSON, flags, storage, network...) và sửa trước. Rate limit là hậu quả của start failures.
7. Có thể khai báo cùng tùy chọn host listening ở flags và JSON; Docker từ chối conflict. Phải xử lý theo socket activation/unit configuration thực tế.
8. `systemctl --user status docker.service` và `journalctl --user -u docker.service` dưới đúng user; xác nhận socket/context.
9. Desktop/backend VM/WSL, Docker context, Client/Server, diagnostics/logs và volume state trước reset.
10. Events cho biết timeline create/start/die; container logs cho biết app đã in gì và lỗi gì.
11. Daemon/containerd service journals, `docker inspect .State.Error`, host/kernel journal, mounts/cgroup/LSM versions; không tắt security controls khi chưa rõ.
12. Không. 137 có thể do SIGKILL nhiều nguyên nhân; xem `.State.OOMKilled`, kernel OOM logs và metrics/history.
13. `journalctl` chạy trên A, trong khi daemon là B; cần truy cập host B qua kênh quản trị được cấp phép/central logging.
14. Host journald, bind mounts, external storage, container logs trên backend không tính đầy đủ, file host khác, inode exhaustion.
15. Cần backup/restore, inventory, readiness, maintenance window, người trực, compatibility, capacity và rollback; sau đổi xác minh Engine API, runtime, network, mounts, app health và data consistency.
16. Không. Reboot dừng tiến trình; version/config/logging constraints giới hạn live-restore, không tạo HA multi-host.
17. Docker socket có đặc quyền cao; thay vì mở socket cho mọi user, dùng quyền đọc journal hạn chế, observability và phân quyền theo policy.
18. Không. Hai dòng thuộc container stdout/stderr, nên đọc `docker logs`/container backend; daemon journal không phải container log stream.

## Tài liệu tham khảo

- [Docker Docs – Docker daemon overview](https://docs.docker.com/engine/daemon/): `dockerd`, cấu hình và vận hành Docker Engine.
- [Docker Docs – Daemon configuration file](https://docs.docker.com/engine/daemon/): tệp config, flags và validation theo phiên bản.
- [Docker Docs – Docker daemon logs](https://docs.docker.com/engine/daemon/logs/): nguồn log của daemon trên từng nền tảng.
- [Docker Docs – Configure the daemon to use a proxy](https://docs.docker.com/engine/daemon/proxy/): cấu hình proxy của Docker daemon và ví dụ systemd drop-ins.
- [Docker Docs – Start the Docker daemon](https://docs.docker.com/engine/daemon/start/): khởi chạy Docker Engine qua service manager theo hệ điều hành.
- [Docker Docs – Docker rootless mode](https://docs.docker.com/engine/security/rootless/): user service, socket và giới hạn của rootless Engine.
- [Docker Docs – Docker logging drivers](https://docs.docker.com/engine/logging/configure/): container stdout/stderr và logging drivers.
- [Docker CLI – docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): `docker logs`, timestamps và follow.
- [Docker CLI – docker system events](https://docs.docker.com/reference/cli/docker/system/events/): Engine event stream và các filters.
- [Docker Docs – Live restore](https://docs.docker.com/engine/daemon/live-restore/): khả năng giữ container chạy khi daemon unavailable và những giới hạn.
- [Docker Docs – Docker context](https://docs.docker.com/engine/manage-resources/contexts/): chọn daemon endpoint khi chạy Docker CLI.
- [systemd manual – systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): unit status, enable, start/stop, reload và daemon-reload.
- [systemd manual – journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): lọc và đọc logs theo unit, boot, time và priority.

## Kết luận

**Quản lý Docker daemon là quản lý dịch vụ máy chủ, không phải chỉ chạy lại container.** Trên Linux systemd, `docker.service` và đôi khi `docker.socket`/`containerd.service` quyết định trạng thái của Engine; `systemctl start/stop/restart/reload` có tác động khác `systemctl daemon-reload`. Trên rootless, Desktop và remote daemon, service manager/socket/log backend có thể khác, nên bước đầu luôn là **xác định đúng context và host**.

Khi sự cố xảy ra, hãy tìm đúng nguồn bằng chứng: **`journalctl -u docker.service` cho daemon**, **`journalctl -u containerd.service` cho runtime service**, **`docker logs` cho stdout/stderr ứng dụng**, **`docker events` cho vòng đời**, và **kernel/host journal** cho OOM/filesystem/network. Tìm lỗi gốc trước khi restart, không mở rộng quyền Docker socket hoặc xóa Docker data root để khắc phục theo cảm tính.

Với mọi thay đổi daemon/config, áp dụng maintenance window, backup/restore plan, kiểm tra compatibility, health/readiness, log retention và xác minh service sau thay đổi. Khả năng đọc đúng nhật ký phía máy chủ cùng quy trình quản trị có kiểm soát là nền tảng để vận hành Docker Engine an toàn, giảm downtime và chẩn đoán các lỗi mà chỉ nhìn log container không thể giải thích.
