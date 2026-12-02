# Khả năng live restore và giới hạn khi daemon gián đoạn

Một API đang chạy trong container có thể không cần dừng chỉ vì Docker Engine daemon (`dockerd`) được nâng bản vá, gặp lỗi hoặc phải khởi động lại. Docker cung cấp tùy chọn **live restore** (`live-restore`) nhằm **giữ các container độc lập đang chạy khi Docker daemon tạm thời không khả dụng**, rồi cố gắng kết nối để quản lý lại chúng khi daemon phục hồi. Tuy nhiên, **tiến trình còn sống không đồng nghĩa dịch vụ luôn sẵn sàng**, cũng không đồng nghĩa mọi câu lệnh `docker` sẽ hoạt động trong khoảng daemon gián đoạn.

Bài thuộc chương **Vận hành Docker Engine**, trong mô-đun `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` về kiến trúc Docker Engine, image, container, mạng, volume, BuildKit, Compose, kiểm soát tài nguyên và bảo mật khi triển khai. Chủ đề trực tiếp là **khả năng live restore và giới hạn khi daemon gián đoạn**: phân biệt daemon/host/container, cách bật và xác minh cấu hình, điều kiện daemon kết nối lại được, rủi ro network và logging, kiểm thử gián đoạn có kiểm soát, runbook ứng cứu và chiến lược vận hành cho ứng dụng.

**Mục tiêu học tập:** sau bài bạn có thể giải thích vì sao container vẫn có thể chạy trong lúc `docker ps` lỗi; phân biệt `live-restore` với `restart: always/unless-stopped`, container healthcheck và host reboot; xác định điều kiện hỗ trợ theo nền tảng, nâng cấp và daemon settings; nhận diện rủi ro **FIFO log bị đầy**, mất Docker API và network/input gián đoạn; thiết kế bài test quan sát tiến trình độc lập với daemon; và quyết định khi nào cần maintenance window/HA/backup thay vì dựa vào một flag.

> **Phạm vi an toàn:** Các bước quan sát và lab container thông thường có thể thực hiện trên Docker Engine được phép. **Không dừng/restart Docker daemon trên máy người khác, CI runner chung hoặc môi trường production để “thử” live restore**. Bài thử gián đoạn daemon là **lab tùy chọn**, chỉ dành cho VM/host Docker Engine riêng có quyền quản trị, console ngoài băng và kế hoạch khôi phục. Không có yêu cầu thực thi thay đổi daemon để hoàn thành bài.

## 1. Docker daemon khác tiến trình trong container

Trên Docker Engine Linux, CLI `docker` giao tiếp với Docker daemon qua Docker API; daemon quản lý images, networks, volumes và container lifecycle. Container được khởi chạy bởi runtime stack, với các tiến trình Linux và cơ chế runtime/shim phù hợp. Sau khi container chạy, **mã ứng dụng không phải một hàm được `dockerd` thực thi liên tục**; container có tiến trình của riêng nó và thường có thể tiếp tục tồn tại dù process Docker daemon chết, **nếu runtime, kernel, host, các mount và các thành phần liên quan vẫn tồn tại**.

```mermaid
flowchart TB
    CLI["Docker CLI / Compose / SDK"] --> API["Docker Engine API socket"]
    API --> DAEMON["dockerd (management plane)"]
    DAEMON --> RUNTIME["containerd / runtime shim"]
    RUNTIME --> A["Container A: app PID 1"]
    RUNTIME --> B["Container B: worker PID 1"]
    RUNTIME --> C["Container C: database PID 1"]
    HOST["Linux host kernel / cgroups / namespaces"] -.-> RUNTIME
    HOST -.-> A
    HOST -.-> B
    HOST -.-> C
```

**Điểm phân biệt:** Docker daemon là một phần quan trọng của **mặt phẳng quản lý**; container PID 1 là **workload process**; external client, network và hệ thống storage ảnh hưởng **mặt phẳng phục vụ**. Live restore không làm những tầng này trở thành một khối bất khả lỗi.

### 1.1. Bốn câu hỏi khi daemon gián đoạn

1. **Container PID 1 còn sống không?** Có thể còn khi live restore hoạt động; cần bằng chứng ngoài CLI nếu API không phản hồi.
2. **Ứng dụng có tiếp tục xử lý nghiệp vụ không?** Chỉ khi process, dependencies, network, volumes và nguồn tài nguyên vẫn khả dụng.
3. **Docker API có phản hồi không?** Khi daemon không chạy/không kết nối được thì `docker ps/inspect/exec/logs/start/stop` thường không hoạt động.
4. **Daemon mới có gắn lại và quản lý được container cũ không?** Phụ thuộc version, state, network/storage driver và các daemon options; không được bảo đảm trong mọi trường hợp.

### 1.2. Ví dụ dễ nhầm

```text
Trạng thái trước gián đoạn:
  dockerd: UP
  Container PID 1: UP
  Docker CLI: dùng được
  HTTP endpoint: dùng được

Trong gián đoạn dockerd (live restore có hiệu lực):
  dockerd: DOWN
  Container PID 1: CÓ THỂ VẪN UP
  Docker CLI/API: KHÔNG DÙNG ĐƯỢC
  HTTP endpoint: CÓ THỂ tiếp tục, nhưng KHÔNG ĐƯỢC BẢO ĐẢM

Sau daemon phục hồi và tái kết nối thành công:
  dockerd: UP
  Container PID 1: nếu còn, vẫn là instance cũ
  Docker CLI/API: dùng lại được
  HTTP endpoint: xác minh thực tế
```

Một lệnh `curl` thành công trong khoảng daemon không phản hồi là **bằng chứng ứng dụng và đường mạng đo được còn phục vụ**, không chứng minh mọi container hoặc mọi phụ thuộc trên host đều tốt.

## 2. Live restore làm gì và không làm gì?

Docker Docs định nghĩa **live restore** là tùy chọn cho phép giữ **running standalone containers** khi Docker daemon không còn khả dụng, giảm gián đoạn trong các tình huống daemon crash, maintenance hoặc daemon patch upgrade tương thích.

| Khả năng | Live restore có đáp ứng? | Diễn giải |
| --- | --- | --- |
| Giữ container đang chạy khi `dockerd` tạm dừng | **Có thể**, khi được bật và điều kiện runtime/host phù hợp | Đây là mục tiêu chính |
| Docker CLI quản lý container khi daemon không khả dụng | **Không** | API socket không đáp ứng request |
| Tự tạo/restart container khi application process chết | **Không** | Cần restart policy/monitor/orchestrator tương ứng |
| Tự khởi động container sau host reboot | **Không theo cơ chế live restore** | Host/VM reboot dừng tiến trình; dùng policy và recovery riêng |
| Đảm bảo HTTP/TCP traffic không gián đoạn | **Không** | Networking, forwarding và user input có thể gián đoạn |
| Đảm bảo log không mất hoặc không block | **Không** | FIFO buffer/log path có giới hạn |
| Đảm bảo tương thích mọi nâng cấp daemon | **Không** | Docker Docs chỉ hỗ trợ **patch releases** theo điều kiện |
| Giữ mọi daemon object được quản lý bình thường | **Không** | Control plane không hoạt động khi daemon down |
| Giữ named volume dữ liệu khi daemon gián đoạn | **Không phải nhiệm vụ chính** | Volume có lifecycle và backing store riêng; không phải backup |
| Quản lý Swarm service tasks theo live restore | **Không** | Swarm có cơ chế riêng |
| Tự tạo HA giữa nhiều host | **Không** | Một host vẫn là một failure domain |

**Quy tắc tư duy:** live restore giúp **một số workload không cần khởi động lại** khi daemon chập chờn; nó **không đưa Docker Engine thành nền tảng high availability** hay thay thế việc quan sát ứng dụng từ ngoài host.

## 3. Phân biệt live restore, restart policy và healthcheck

Ba cơ chế thường xuất hiện cạnh nhau nhưng giải quyết **ba loại sự kiện khác nhau**.

### 3.1. Live restore là cấu hình ở cấp daemon

```json
{
  "live-restore": true
}
```

Khi daemon tạm không khả dụng, container đã chạy có thể tiếp tục sống. Tùy chọn này không ra lệnh Docker khởi động một container mới nếu PID 1 tự thoát.

### 3.2. Restart policy là cấu hình ở cấp container

```bash
docker run -d --name demo-worker \
  --restart unless-stopped \
  alpine:3.23 sh -c 'while :; do sleep 60; done'
```

Ví dụ dùng container `demo-worker`; **không chạy trên daemon có container cùng tên**. `--restart unless-stopped` yêu cầu Docker khởi động lại workload nếu container exit khi policy được daemon thực thi và đáp ứng điều kiện; nó không bảo đảm process không chết lần nào. Docker docs có quy tắc đặc biệt khi container bị dừng thủ công hoặc mới start chưa đủ thời gian.

### 3.3. Healthcheck là phép đo điều kiện ứng dụng

```yaml
services:
  web:
    image: example/web:1.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/healthz"]
      interval: 10s
      timeout: 3s
      retries: 3
```

Đây là **ví dụ cấu hình**, không phải manifest chạy được nếu chưa có image/`curl`. Healthcheck cần command tồn tại trong image. Health status là thông tin về điều kiện đã kiểm tra; trong Docker Engine thông thường, **unhealthy không tự gây restart chỉ vì có restart policy**. Nếu daemon ngừng, chính cơ chế Engine quản lý/schedule healthchecks cũng không được coi là một observer đáng tin trong thời gian đó; cần monitoring bên ngoài.

### 3.4. Bảng chọn công cụ theo sự cố

| Sự cố | Live restore | Restart policy | Healthcheck | Cần bổ sung |
| --- | --- | --- | --- | --- |
| `dockerd` restart, host còn chạy | Giúp giữ PID hiện có | Có thể áp khi container cần restart theo policy sau daemon hồi phục | Theo dõi lại khi daemon quản lý được | Endpoint/probe từ ngoài daemon |
| App PID 1 crash | Không ngăn crash | Có thể restart theo policy | Có thể không còn process để kiểm tra | Logs, backoff, root cause |
| App treo nhưng PID 1 còn | Không | Không tự restart chỉ vì unhealthy | Có thể báo unhealthy nếu check đúng | Watchdog/orchestrator hoặc process recovery |
| Host reboot/power failure | Không giữ tiến trình qua reboot | Có thể khởi động lại container khi Engine lên theo policy | Kiểm tra sau start | Multi-host HA, restore, monitoring |
| Network path hỏng | Không sửa network | Restart có thể không giải quyết | Có thể phát hiện kết nối lỗi | Network troubleshooting, routing, ingress |
| Daemon không reconnect container cũ | Không thể bảo đảm | Không tự sửa mọi state mismatch | API khó có trạng thái đúng | Runbook reattach/recovery có kiểm soát |
| Disk/volume đầy hoặc hỏng | Không | Không bảo vệ dữ liệu | Có thể phát hiện một phần | Storage monitoring, backup, sửa hệ thống |

**Không chọn “bật cả live restore và restart always” rồi coi như đã thiết kế HA.** Hai tùy chọn có thể hỗ trợ nhau trong vài tình huống nhưng không thay thế network/storage/app resilience.

## 4. Ma trận tình huống: daemon, containerd, host và orchestrator

| Tình huống | Điều gì còn sống? | Live restore giúp đến đâu? |
| --- | --- | --- |
| `dockerd` process crash ngắn | Host/kernel/runtime shim còn | Có thể giữ running standalone containers |
| `dockerd` stop/start có kế hoạch | Tùy service manager và runtime components | Giảm downtime nếu cấu hình/điều kiện đúng |
| Reload cấu hình `dockerd` (SIGHUP) | Daemon vẫn chạy, tùy option | Không cần gián đoạn daemon khi chỉ reload option hỗ trợ |
| Docker Engine patch upgrade tương thích | Host/runtime và metadata nhất quán | Có thể giữ containers và reconnect sau upgrade |
| Nâng cấp **major** hoặc bỏ qua nhiều releases | Daemon/runtime/metadata có thể không tương thích | **Không bảo đảm reconnect** |
| Thay bridge IP/graph-storage driver trong lần restart | Network/storage state thay đổi | Live restore **có thể không phục hồi quản lý** |
| Host Linux reboot/power-off | Kernel và toàn bộ processes dừng | **Không thể giữ PID chạy xuyên reboot** |
| Docker Desktop backend VM bị restart | Linux VM/containers có thể bị dừng | Không coi live restore là bảo đảm khi VM reboot |
| OOM killer giết application process | Container process không còn | Không giữ được process đã chết |
| OOM killer giết daemon nhưng process/runtime còn | Có thể còn containers, nhưng host thiếu RAM | Cơ hội giữ workload, **không chữa OOM** |
| Containerd/runtime shim hay mount/network bị dừng | Thành phần cần để workload chạy/được quản lý không còn | Không bảo đảm tiếp tục hoặc reconnect |
| Swarm manager mất quorum | Swarm tasks theo cơ chế orchestration riêng | Live restore **không áp cho Swarm services** |

### 4.1. Swarm không phải standalone container

Docker Docs ghi rõ **live restore chỉ áp dụng standalone containers, không phải Swarm services**. Swarm manager và workers điều phối tasks; nếu manager quorum mất, running tasks có thể tiếp tục trên workers nhưng **không thể quản lý đầy đủ cho tới khi có quorum**. Đây là hành vi của Swarm, không phải bằng chứng `live-restore` bảo đảm Swarm HA.

### 4.2. Compose là CLI, không phải daemon HA

`docker compose up` tạo containers qua Docker Engine. Sau khi Compose CLI thoát, runtime containers thường tiếp tục chạy và được quản lý bởi Engine. Khi `dockerd` không khả dụng, các lệnh `docker compose ps/logs/exec/up/down` **không có Docker API để thao tác**. Nếu containers do Compose tạo là **standalone containers**, chúng thuộc phạm vi live restore khi thỏa điều kiện; việc chúng “được tạo bằng Compose” không biến thành Swarm service.

## 5. Cấu hình live restore ở đúng Docker daemon

Tùy chọn `live-restore` thuộc **Docker daemon**, không phải Dockerfile, Compose service hay cấu hình container. Bật `restart: always` ở Compose **không tự bật** live restore. Ngược lại, sửa `daemon.json` của **máy khác** sẽ không có tác dụng lên Docker context bạn đang sử dụng.

### 5.1. Trước tiên xác định Docker Engine nào sẽ bị tác động

```bash
# Các lệnh chỉ đọc:
docker context ls
docker context show
docker version
docker info
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker info --format 'server={{.ServerVersion}} name={{.Name}}'
```

Nếu server không kết nối được, `docker info` sẽ lỗi; đó chưa đủ bằng chứng container đã chết. `.LiveRestoreEnabled` là trường daemon info phản ánh live restore đang có hiệu lực **khi daemon phản hồi**. Đừng nhầm giá trị trong file cấu hình với trạng thái thực đang áp dụng.

Ghi lại **context, daemon identity/version, live restore status, thời gian và phạm vi workload** trước khi thay đổi. Một context tên `default` không bảo đảm đó là Docker Engine production hay local; `docker context inspect` giúp xác định endpoint.

### 5.2. Daemon rootful Linux: `/etc/docker/daemon.json`

Docker Docs khuyến nghị cấu hình qua file JSON:

```json
{
  "live-restore": true
}
```

Đây là **đoạn minh họa cấu hình**, không phải chỉ thị ghi đè nguyên file `/etc/docker/daemon.json`. Trên host thật, file có thể chứa `data-root`, `log-driver`, registry mirrors, DNS, network và các options khác: **phải giữ nguyên những khóa đang dùng**, thêm/chỉnh duy nhất `live-restore` theo quy trình change management.

Tình huống rootful Linux thường dùng đường dẫn:

```text
/etc/docker/daemon.json
```

Khi chạy rootless Docker Engine, file cấu hình daemon mặc định thường là:

```text
~/.config/docker/daemon.json
```

nếu có `XDG_CONFIG_HOME` thì vị trí có thể là `$XDG_CONFIG_HOME/docker/daemon.json`. **Không dùng `sudo` để chỉnh nhầm rootful config nếu Docker context đang trỏ rootless daemon của user**.

### 5.3. Kiểm tra JSON và option conflict trước khi áp dụng

Trên Linux host riêng được phép quản trị, nếu daemon binary hỗ trợ `--validate`:

```bash
# CHỈ ĐỌC file cấu hình, không khởi động/restart daemon:
sudo dockerd --validate --config-file=/etc/docker/daemon.json
```

Lệnh `dockerd --validate` kiểm tra cấu hình theo phiên bản daemon hiện có, **không chứng minh container sẽ sống qua một outage**. Kiểm tra thêm rằng option không được set **trùng** giữa `daemon.json` và flags daemon: Docker có thể từ chối khởi động hoặc reload khi có option conflict. Xác định systemd unit/override và flags đang thực thi theo quyền admin.

**Không tự chạy** `sudo systemctl restart docker` để thử xem JSON có hợp lệ không. Nếu cấu hình sai, daemon có thể không lên; host vẫn đang có containers quan trọng cần quản lý.

### 5.4. Reload Linux daemon thay vì restart chỉ để bật tùy chọn

Docker Docs nêu `live-restore` thuộc nhóm tùy chọn có thể **reload qua SIGHUP**. Trên host rootful dùng systemd, người có quyền và maintenance plan có thể thực hiện:

```bash
# TÁC ĐỘNG DAEMON: chỉ admin trên VM/host riêng đã được phê duyệt.
sudo systemctl reload docker

# Khi daemon phản hồi, kiểm tra lại:
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
```

`systemctl reload` yêu cầu daemon tải lại các option hỗ trợ; khác với `systemctl restart` vốn có thể làm `dockerd` dừng thật. Với host không dùng systemd, Docker Docs cho phép gửi **SIGHUP đến đúng `dockerd` process**, nhưng **không suy từ một PID không xác minh** hoặc phát signal tới process khác.

**Nếu status không chuyển thành true**, xem daemon logs và option conflicts, không tiếp tục thử restart/kill trên máy có workload cần giữ. Nếu systemd unit không hỗ trợ `reload` theo bản phân phối, phải dùng tài liệu và runbook của môi trường đó.

### 5.5. Cách bật bằng flag, và vì sao ít được khuyến nghị

Docker daemon có flag `--live-restore`:

```bash
# MINH HỌA cú pháp, KHÔNG chạy daemon thứ hai trên host đang có workload:
dockerd --live-restore
```

Docker Docs không khuyến nghị khởi chạy `dockerd` thủ công như phương pháp triển khai thường xuyên, vì có thể **không thừa hưởng thiết lập systemd/process manager, socket, environment, data-root và cgroup** như service thực tế. Không chạy đồng thời hai daemons dùng chung `data-root`, network/firewall hoặc socket.

### 5.6. Compose không có `live_restore: true` cho mỗi service

Một service như:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
```

chỉ khai báo restart policy của container. **Không tự thêm `live_restore: true` vào `services.api`** rồi kỳ vọng Compose bật tính năng daemon; đó không phải thuộc tính service hợp lệ theo cách cấu hình này.

## 6. Giới hạn nền tảng và phiên bản

### 6.1. Linux containers và Windows containers không như nhau

Tài liệu Docker live restore ghi rõ: **không hỗ trợ Windows containers**, nhưng **có thể hoạt động với Linux containers trên Docker Desktop for Windows**. Điều đó không có nghĩa mọi thao tác Docker Desktop app/WSL 2 backend/VM restart đều giữ được containers: **nếu Linux VM/kernel bị khởi động lại, tiến trình Linux dừng**.

Trên Docker Desktop for Mac/Windows, daemon settings thường được quản lý qua **Settings → Docker Engine** trong giao diện Desktop, **không sửa `/etc/docker/daemon.json` của máy Windows/macOS** rồi mong nó áp cho backend. UI và đường dẫn settings có thể thay theo Desktop version.

### 6.2. Nâng cấp Docker Engine daemon

Theo hướng dẫn chính thức, live restore **chỉ được hỗ trợ qua nâng cấp patch releases** (tài liệu minh họa cách đặt phiên bản kiểu `YY.MM.x`), **không bảo đảm cho nâng cấp major/minor lớn**. Nếu bỏ qua nhiều phiên bản, daemon có thể **không nối lại được** với container còn chạy.

Nếu daemon không reconnect:

- Container PID có thể còn nhưng Docker API không quản lý được container đó.
- Các thao tác như inspect, exec, logs, stop, attach hay update có thể không hoạt động như mong đợi.
- Không nên tự chạy một daemon phiên bản khác liên tục với dữ liệu hiện hữu để “thử vận may”.
- Cần runbook khôi phục có owner, maintenance window và kế hoạch dừng container thủ công **khi thực sự cần** theo chính sách host.

### 6.3. Cấu hình daemon phải tương thích khi nối lại

Docker Docs cảnh báo live restore có thể không hoạt động nếu thay những daemon-level options như:

- **Bridge network IP addresses** hoặc những tham số network/bridge thay đổi quan trọng.
- **Graph/storage driver** dùng để quản lý filesystem/container state.
- Những cấu hình runtime/daemon khác làm state của instance mới không còn phù hợp instance cũ.

Điều này không có nghĩa mọi thay đổi metadata nhỏ đều hỏng. Quy tắc thực hành là **tách change cho live restore khỏi change network/storage**, xác minh bằng docs/version cụ thể, backup và thử trên staging/VM tương đương trước.

### 6.4. Live restore không chuyển workload sang host khác

Nếu host/VM mất điện, kernel panic, bị reboot hoặc bị phá hủy, tiến trình container **không thể giữ nguyên PID và chạy liên tục** qua sự kiện đó. Các giải pháp cho yêu cầu availability cao hơn là **multi-host replication/orchestration, load balancing, application retry, data durability/backup và failure testing** phù hợp.

**Live restore thuộc phạm vi lỗi daemon**, không bảo vệ khỏi **toàn bộ lỗi hạ tầng host**.

## 7. Giới hạn quan trọng nhất: Docker API và mặt phẳng quản lý mất

Trong lúc `dockerd` không phản hồi:

```text
docker ps                 -> thường lỗi kết nối Engine
docker inspect <id>       -> không gọi được API
docker exec <id> ...      -> không tạo được exec session
docker logs <id>          -> không đọc logs qua API
docker stop/start         -> không điều khiển lifecycle qua API
docker compose ps/up/down -> không điều phối project
docker events             -> không subscribe qua daemon
```

Một daemon downtime có thể ảnh hưởng cả **CI jobs build/push, container image pulls, service discovery qua Engine API, daemon-managed health events, monitoring agents dựa `docker.sock` và automation rollback**. Tùy ứng dụng, API data plane có thể tiếp tục hoặc bị gián đoạn, nhưng **không thể dùng `docker ps` làm nguồn duy nhất để đánh giá nó trong chính khoảng downtime**.

### 7.1. Ngoài Docker API thì quan sát bằng gì?

- **Client bên ngoài host/daemon:** HTTP health endpoint, gRPC readiness, metrics qua network đã được thiết kế.
- **Host process observations** (nếu có quyền): `ps`, process tree, /proc, systemd journal; chú ý PID namespace mapping.
- **Network-level probe:** đo kết nối/latency từ client độc lập, không giả định port mapping hoạt động hoàn hảo.
- **Application logging/telemetry:** gửi tới collector độc lập, nếu network/collector vẫn hoạt động; không mặc định logs qua Docker daemon sẵn có.
- **Storage/DB metrics:** theo dõi volume, disk errors, transactional health từ hệ thống ngoài daemon.

Không nên tạo một monitoring script **chỉ gọi Docker socket** rồi coi nó có thể đo uptime ứng dụng khi chính daemon/socket chết.

### 7.2. Sau daemon phục hồi cần xác minh lại

```bash
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps -a
docker inspect --format \
  'id={{.Id}} running={{.State.Running}} pid={{.State.Pid}} started={{.State.StartedAt}} restarts={{.RestartCount}}' \
  CONTAINER_ID
```

Các thông tin trên chỉ khả dụng **sau khi daemon phục hồi và quản lý được container**. Container ID/PID/`StartedAt` và application instance marker giúp kiểm tra liệu workload còn là instance cũ hay đã restart; **chỉ thấy `Up` chưa đủ chứng minh tiến trình không hề gián đoạn**.

## 8. Rủi ro FIFO logging buffer: container sống nhưng ứng dụng bị chặn

Đây là giới hạn ít người để ý nhất của live restore. Docker Docs mô tả rằng khi `dockerd` tạm ngừng, các container còn chạy **có thể tiếp tục ghi log vào FIFO/pipe mà daemon thường đọc**. Nếu daemon không tiêu thụ dữ liệu đủ lâu, **buffer có thể đầy**, làm process đang ghi stdout/stderr **bị block**.

### 8.1. Sơ đồ backpressure

```mermaid
flowchart TD
    APP["App ghi stdout/stderr"] --> FIFO["Container log FIFO / pipe"]
    FIFO --> D{"Daemon/log reader còn đọc?"}
    D -->|Có| DRIVER["Logging driver / collector"]
    D -->|Không| FILL["Buffer tích lũy"]
    FILL --> FULL{"Đã đầy?"}
    FULL -->|Chưa| APP
    FULL -->|Rồi| BLOCK["write() có thể block<br/>app không tiến tiếp ở điểm ghi"]
    REC["Daemon reconnect, tiêu thụ logs"] -.-> FIFO
```

Theo tài liệu Docker live restore, **buffer mặc định khoảng 64 KiB** cho tình huống này. Không hiểu 64 KiB là “số lượng log tối đa được lưu trong mọi driver”, cũng không nhầm với `max-buffer-size` của logging-driver non-blocking mode; đó là **hai tầng buffering khác nhau**.

### 8.2. Triệu chứng khi FIFO đầy

- Container process **vẫn có PID**, nhưng HTTP request bị treo hoặc chậm vì thread xử lý request cần ghi log trước khi trả response.
- Ứng dụng logging đồng bộ ghi cực nhiều stdout/stderr trở nên **không đáp ứng** dù CPU/memory có thể còn.
- Daemon vừa kết nối lại thì application latency có thể cải thiện sau khi buffer được tiêu thụ.
- `docker ps` không thể cung cấp bằng chứng trong khi daemon down; khi lên lại, logs/event history có thể không đủ để tái hiện mọi request.

**Đây không phải bằng chứng live restore thất bại trong việc giữ PID:** PID có thể còn, nhưng application availability đã giảm do **backpressure**.

### 8.3. Ví dụ ước lượng thời gian đầy FIFO

Để minh họa, giả sử container có thể ghi liên tục vào pipe, không có reader và buffer khả dụng đúng 64 KiB:

| Tốc độ ghi liên tục | Thời gian lý thuyết để ghi 64 KiB | Điều kiện |
| --- | --- | --- |
| 1 KiB/s | Khoảng 64 giây | Chưa tính các chi phí/buffer khác |
| 8 KiB/s | Khoảng 8 giây | Ghi liên tục, không có consumer |
| 64 KiB/s | Khoảng 1 giây | Độ trễ phụ thuộc kernel/runtime |
| 256 KiB/s | Khoảng 0,25 giây | Có thể block gần như ngay |

Đây là **phép tính minh họa**, không phải SLA đo được trên mọi Linux distro. Pipe capacity, cách ứng dụng flush, logging driver, runtime shim và buffering khác có thể làm kết quả thay đổi; Docker Docs chỉ mô tả vấn đề buffer và default trong tình huống live restore.

### 8.4. Có nên tăng `/proc/sys/fs/pipe-max-size`?

Docker Docs nêu một tùy chọn Linux liên quan **`/proc/sys/fs/pipe-max-size`** để cấu hình giới hạn pipe buffer theo kernel. **Không suy rằng đặt giá trị này sẽ tự nới mọi FIFO hiện tại**, hoặc luôn khắc phục mọi loại log backpressure. Việc tăng giới hạn là thay đổi host/kernel, ảnh hưởng memory và các tiến trình khác; Docker Desktop Mac/Windows không cho chỉnh tùy ý theo cách đó.

**Không viết lệnh `sysctl -w` hay `echo > /proc/sys/...` vào bài lab mặc định.** Nếu workload log-heavy cần live restore outage dài, admin phải đánh giá buffer behavior của đúng kernel/runtime, resource budgets, test trên môi trường cô lập và cách hạn chế log khi daemon down.

### 8.5. `mode=non-blocking` có giải quyết không?

Docker logging driver có chế độ **non-blocking** với buffer trung gian; khi buffer đầy, **log messages có thể bị drop** thay vì chặn process. Cơ chế đó là một lớp khác với FIFO được nêu trong tài liệu live restore. Nó có thể giúp giảm backpressure trong một số tình huống khi đường log driver hoạt động, **nhưng không nên khẳng định bật `mode=non-blocking` sẽ loại bỏ hoàn toàn FIFO block trong mọi outage daemon**.

Ví dụ cấu hình logging:

```yaml
services:
  web:
    image: example/web:1.0
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

Đoạn này chỉ minh họa **log rotation/disk usage**, không phải cấu hình chữa FIFO 64 KiB; image là placeholder. Với nhu cầu audit bắt buộc không mất log, phải xét trade-off: **blocking có thể ảnh hưởng service availability**, non-blocking có thể làm **mất log** nếu quá tải. Thiết kế alerting, log shedding, asynchronous application logging và collector độc lập cần dựa threat model.

### 8.6. Vì sao lab sẽ hạn chế log?

Lab thực hành có HTTP server không in log cho từng request và không chạy lệnh tạo log vô hạn. **Không cố lấp đầy FIFO để chứng minh** trên máy có workload quan trọng; thử nghiệm stress/log buffer chỉ dành cho VM riêng với giới hạn tài nguyên và giám sát host phù hợp.

## 9. Networking và I/O: còn PID nhưng đường phục vụ có thể bị ngắt

Docker Docs về restart policies/live restore ghi rõ **networking và user input có thể bị gián đoạn** trong thời gian daemon upgrade/downtime. Điều này cần đọc cùng kiến trúc ứng dụng:

| Đường dữ liệu | Điều có thể xảy ra | Phép kiểm chứng |
| --- | --- | --- |
| Process nghe socket `0.0.0.0:8080` trong container | Process vẫn nghe nếu còn chạy | HTTP probe tới application endpoint |
| Published host port | Có thể còn hoạt động hoặc gián đoạn theo NAT/proxy/runtime/platform | Probe từ client đã định vị |
| Existing TCP connections | Có thể tiếp tục hoặc bị reset/timeout | Kiểm thử long-lived connection/retry |
| DNS/container network | Một số giao tiếp có thể tiếp tục; daemon-dependent config/systems có thể bất thường | App-level DNS/connectivity checks |
| Docker bridge/NAT/iptables | Nếu network daemon settings hoặc host firewall thay đổi, traffic có thể hỏng | Network routes/firewall kiểm tra bởi admin |
| `docker exec`/`docker attach` | API không sẵn sàng | Không dùng chúng như service continuity probe |
| TTY/stdin interactive session | Có thể bị ngắt, CLI gắn vào daemon không còn hoạt động | Ưu tiên detached workloads |
| Volume-backed I/O | Có thể tiếp tục khi mount/backend hoạt động | File/DB I/O checks riêng |
| Host-mounted external services | Nếu phụ thuộc/network/storage hỏng, app vẫn lỗi | End-to-end health từ ngoài |

### 9.1. Không khẳng định “HTTP luôn sống” chỉ vì container sống

Docker có thể giữ container process khi daemon down, nhưng routing trên host, Docker Desktop forwarding, userland proxy, firewall rules hay rootless networking là các tầng khác. Một service có thể giữ cùng process instance nhưng **một vài request lỗi**. Tách hai chỉ số:

1. **Process continuity:** cùng container ID/PID, application `instance_id` và start timestamp.
2. **Service availability:** tỷ lệ HTTP/gRPC probes thành công, connection errors, latency/SLO từ client bên ngoài.

### 9.2. Phân biệt HTTP healthcheck của Docker và probe bên ngoài

Docker `HEALTHCHECK` được cấu hình qua Dockerfile/Compose, nhưng việc ghi nhận và quản lý trạng thái là trách nhiệm của Docker daemon. Khi daemon không hoạt động, **đừng xem lần `docker inspect .State.Health` gần nhất là chứng cứ hiện tại**.

Một monitor độc lập có thể gửi request trực tiếp đến ứng dụng qua network/ingress. Nếu networking bị gián đoạn, monitor báo thất bại; đó là thông tin về **availability**, không tự trả lời container PID 1 còn sống hay không.

### 9.3. App-level resilience vẫn cần

Giảm tác động của network outage bằng:

- Retry/backoff có jitter cho client và phụ thuộc, bảo đảm idempotency phù hợp.
- Connection timeout, circuit breaker, bounded queues và deadline.
- Session/connection recovery cho WebSocket/streaming/gRPC khi cần.
- State/dữ liệu lưu bền vững ở nơi được thiết kế, có backup, replication theo RPO/RTO.
- External load balancer/ingress phân phối request sang node còn khỏe khi cần HA.
- Không ghi log đồng bộ quá mức trên đường xử lý request nếu buffer có thể block.

Live restore là **một tầng giảm downtime**, không thay thế thiết kế distributed-systems resilience.

## 10. Storage và data integrity khi daemon down

Container đang chạy có thể tiếp tục dùng named volume, bind mount hoặc external storage nếu **mount và backing storage còn khả dụng**, nhưng điều này không chứng minh dữ liệu được an toàn:

- **Named volume** không tự trở thành backup hoặc RAID vì bật live restore.
- **Bind mount** có thể phụ thuộc đường dẫn host/file sharing; nếu host mất đĩa hoặc mount biến mất, container I/O có thể fail.
- **Remote volume plugin/NFS/CIFS** có thể phụ thuộc daemon/plugin/network; phải thử và xem hợp đồng hỗ trợ của driver.
- **Application database** cần crash recovery/consistency/replication riêng, kể cả PID không restart.
- **Tmpfs** vẫn mang tính tạm; live restore không biến RAM thành dữ liệu bền vững qua reboot.
- **Disk full** do logs/data có thể làm service fail dù daemon sống hoặc đã bật live restore.

### 10.1. `docker compose down` khác daemon downtime

Lệnh `docker compose down` có chủ đích yêu cầu Docker Engine **dừng và remove containers**. Live restore **không làm lệnh `down` trở nên “không xóa container”**; nó chỉ xử lý daemon không khả dụng. Tương tự, `docker stop`/`docker kill` là các yêu cầu quản lý container, không phải sự kiện daemon bị gián đoạn.

### 10.2. Backup vẫn bắt buộc

Với dữ liệu thật, cần snapshots/backup có tính nhất quán, kiểm thử restore, RPO/RTO và lịch khắc phục khi database/mount bị lỗi. **Không sử dụng live restore thay cho backup**.

## 11. Điều kiện tiền kiểm trước maintenance daemon

Đối với host có workload quan trọng, cần thực hiện các bước **trước** khi restart/nâng cấp `dockerd`:

| Nhóm | Câu hỏi kiểm tra |
| --- | --- |
| **Phạm vi** | Docker context/daemon/version nào? Host hay Docker Desktop backend? Có Swarm services không? |
| **Quyền** | Ai được phép thay daemon config? Có change approval/maintenance window không? |
| **Workloads** | Những containers nào đang chạy? Có PID 1 cần stdin/TTY hoặc container không detached không? |
| **Tính năng** | `docker info` có `LiveRestoreEnabled=true` không? Được bật bằng config nào? |
| **Tương thích** | Nâng patch release hay major? Có thay bridge IP, storage driver, runtime settings không? |
| **Đường phục vụ** | Network/ports/ingress được kiểm thử ra sao? Có probe bên ngoài không? |
| **Logging** | Log rate, FIFO risk, collector, rotation, retention; có đường log blocking không? |
| **Storage** | Backups/snapshots hợp lệ? Driver/mount/plugin có phụ thuộc daemon không? |
| **Khôi phục** | Nếu daemon không reconnect, có console, rollback binary/config và runbook để dừng workload an toàn không? |
| **Bằng chứng** | Trước/sau: container ID, PID, start time, application instance marker, response uptime và event logs? |
| **Thông báo** | Người vận hành và khách hàng được thông tin về rủi ro outage ở mức nào? |

### 11.1. Các phép kiểm tra chỉ đọc

```bash
docker context show
docker version
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
docker info --format 'driver={{.Driver}} name={{.Name}}'

# Trên Linux host dùng systemd, nếu có quyền xem:
systemctl status docker --no-pager
systemctl cat docker
```

`systemctl cat docker` có thể hiển thị unit/overrides giúp biết cách daemon được start, nhưng **không tự sửa**. Người quản trị cần kiểm tra có service nào cùng transaction với docker.service gây tác động tới `containerd`/runtime/network.

### 11.2. Khi nào không nên tiếp tục một maintenance

- Không xác định được Docker context hoặc host mục tiêu.
- `LiveRestoreEnabled=false` nhưng kế hoạch kỳ vọng không gián đoạn container.
- Upgrade vượt phạm vi compatibility đã xác nhận.
- Thay `data-root`, network bridge IP hoặc storage driver cùng lúc.
- Không có external probe, không có console/out-of-band recovery.
- Log-heavy workload không có kế hoạch xử lý backpressure.
- Không có backup/restore test của dữ liệu cần bảo vệ.
- Host chung hoặc production không có thẩm quyền thực hiện.

**Bảo toàn tính quản lý được và dữ liệu quan trọng hơn một thử nghiệm lý thuyết**. Có thể chọn maintenance window với graceful stop/restart có kiểm soát nếu live restore không đáp ứng yêu cầu của workload.

## 12. Chuẩn bị lab: HTTP server có dấu vân tay tiến trình

Để đánh giá **process continuity**, không nên chỉ đọc một endpoint trả chữ `OK`. Sau khi container/app restart, endpoint vẫn có thể trả `OK` như cũ. Ta tạo một server có:

- `instance_id`: UUID **sinh một lần khi Python process khởi động**.
- `started_at`: Unix timestamp lúc Python process bắt đầu.
- `pid`: process ID **bên trong container**.
- `uptime_seconds`: thời gian process đã chạy.
- `request_count`: tổng số request process đã xử lý.

Nếu daemon gián đoạn nhưng app process **thật sự tiếp tục**, `instance_id` và `started_at` không đổi. Nếu process bị restart, chúng sẽ đổi ngay cả khi container name/service name giữ nguyên.

**Yêu cầu:** Docker Engine chạy Linux containers, Docker Compose CLI hỗ trợ lệnh `docker compose`, `curl` trong shell host, có thể pull `python:3.13-alpine`, host port loopback `18091` chưa bị sử dụng. Lab chỉ tạo **một container Python riêng**, không cần Dockerfile, build, secrets hoặc cấu hình daemon mới. Trước khi chạy, xác minh không có project tài nguyên quan trọng trùng tên `de011-live-restore-lab`.

### 12.1. Tạo thư mục học tập độc lập

```bash
# Bash/POSIX shell trên máy thử nghiệm:
mkdir -p de011-live-restore-lab
cd de011-live-restore-lab

docker context show
docker compose version
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps -a --filter 'label=com.docker.compose.project=de011-live-restore-lab'
```

Nếu Docker info báo `false`, **vẫn làm được lab 1 và 2** về quan sát/kiểm soát process. Chỉ lab gián đoạn daemon tùy chọn ở phần sau yêu cầu live restore thực sự bật. Không yêu cầu sửa `daemon.json` chỉ để học cơ chế.

### 12.2. File `compose.yaml` hoàn chỉnh

```yaml
name: de011-live-restore-lab

services:
  web:
    image: python:3.13-alpine
    command:
      - python
      - -u
      - -c
      - |
        import json
        import os
        import time
        import uuid
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        INSTANCE_ID = uuid.uuid4().hex
        STARTED_AT = time.time()
        REQUEST_COUNT = 0

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                global REQUEST_COUNT
                if self.path not in ("/identity", "/healthz"):
                    self.send_error(404)
                    return
                REQUEST_COUNT += 1
                if self.path == "/healthz":
                    body = json.dumps({"status": "ok"}).encode("utf-8")
                else:
                    body = json.dumps({
                        "instance_id": INSTANCE_ID,
                        "started_at": STARTED_AT,
                        "pid": os.getpid(),
                        "uptime_seconds": round(time.time() - STARTED_AT, 2),
                        "request_count": REQUEST_COUNT,
                    }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt, *args):
                # Tránh spam stdout khi thực hành live restore.
                pass

        print("started instance_id=" + INSTANCE_ID, flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()

    ports:
      - "127.0.0.1:18091:8080"

    # Cố ý không tự restart nếu app chết, để tách live restore
    # khỏi restart policy trong thí nghiệm.
    restart: "no"

    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).read()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

    logging:
      driver: local
      options:
        max-size: "1m"
        max-file: "2"
```

**Tại sao cấu hình như vậy?**

- Image `python:3.13-alpine` dùng Python stdlib, không cần tải package để chạy ứng dụng.
- `ThreadingHTTPServer` có thể xử lý nhiều request; counter chỉ là tín hiệu thí nghiệm, không được thiết kế cho thống kê đồng bộ/production.
- `instance_id` là marker trong RAM của **process**, không được ghi ra volume.
- `restart: "no"` loại bỏ sự can thiệp của automatic restart policy vào cách diễn giải.
- Port host được bind ở `127.0.0.1` để không mở lab ra toàn mạng theo mặc định.
- Healthcheck dùng `python` có sẵn trong image; **không cần cài curl bên trong**.
- `log_message` không in theo từng request, hạn chế nguy cơ FIFO đầy trong thời gian thử nghiệm.
- Logging rotation giảm nguy cơ chiếm dung lượng disk nhưng **không bảo đảm chữa được FIFO buffer khi daemon down**.

**Đây là cấu hình dạy học, không phải service production:** không có TLS/auth, chưa pin image digest, `instance_id` endpoint tiết lộ metadata nhỏ, dùng một process Python không có backend DB, thiếu graceful lifecycle/metrics hoàn chỉnh. Chỉ publish trên loopback của host thử nghiệm.

## 13. Lab 1 — Lấy mốc trước bất kỳ daemon downtime nào

### Bước 1. Kiểm tra Compose model

```bash
docker compose config -q
docker compose config --services
docker compose config
```

Kỳ vọng một service `web` và host port `127.0.0.1:18091:8080`. `config` chỉ phân tích YAML/merge/interpolation, **chưa tạo container**.

### Bước 2. Khởi động ứng dụng

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 15 web
```

Kỳ vọng server in `started instance_id=...`. Khi service healthy, kiểm tra:

```bash
curl -fsS --max-time 3 http://127.0.0.1:18091/healthz
curl -fsS --max-time 3 http://127.0.0.1:18091/identity
```

Mẫu **minh họa**, giá trị mỗi máy sẽ khác:

```json
{
  "instance_id": "4f9085a1cd8c4b31ad97106ac88313dd",
  "started_at": 1796000000.0,
  "pid": 1,
  "uptime_seconds": 23.8,
  "request_count": 5
}
```

`instance_id` và `started_at` phải ổn định giữa các request khi process chưa restart; `uptime_seconds` và `request_count` tăng dần.

### Bước 3. Ghi dấu mốc từ Docker Engine

```bash
LAB_ID="$(docker compose ps -q web)"
printf 'Container ID: %s\n' "$LAB_ID"

docker inspect --format \
  'container_id={{.Id}} pid={{.State.Pid}} started_at={{.State.StartedAt}} restarts={{.RestartCount}} running={{.State.Running}}' \
  "$LAB_ID"

docker inspect --format \
  'restart_policy={{.HostConfig.RestartPolicy.Name}} log_driver={{.HostConfig.LogConfig.Type}}' \
  "$LAB_ID"
```

`.State.Pid` là PID trong **namespace host Linux** (khi daemon có thể báo); `pid` trong JSON từ Python là PID ở **container PID namespace**, thường 1. Hai con số **không bắt buộc bằng nhau**. Ghi kết quả ra ghi chú, không cần tạo file mới trong workspace.

### Bước 4. Đo từ ngoài Docker API

```bash
# Probe dùng HTTP, không gọi docker inspect/exec/logs.
for n in 1 2 3 4 5; do
  printf 'probe=%s ' "$n"
  curl -fsS --max-time 2 http://127.0.0.1:18091/identity
  printf '\n'
  sleep 1
done
```

Đây là một phép đo **khả năng phục vụ HTTP**. Khi daemon mất kết nối, cách probe này vẫn có thể được thực hiện từ **shell host bên ngoài Docker**, nhưng vẫn phụ thuộc network/port path. Nếu muốn giám sát từ máy khác, phải thiết kế route/ingress có firewall/auth phù hợp; port loopback lab không truy cập trực tiếp từ máy khác.

### Bước 5. Tạm dừng để diễn giải bằng chứng

Trả lời:

1. `instance_id` có đổi giữa các lần GET không?
2. `LAB_ID` có xác định một container cụ thể không?
3. `restart_policy` có phải `no` không?
4. Nếu `docker ps` không chạy được trong một sự cố, HTTP probe có thể giúp trả lời câu hỏi gì, và **không thể** trả lời câu hỏi gì?

## 14. Lab 2 — So sánh một container restart có chủ đích

Lab này **không đụng daemon** nên có thể làm trên môi trường thử nghiệm bình thường. Mục đích là nhận biết dấu hiệu khi **process thật sự restart**, để sau đó không nhầm với live restore.

### Bước 1. Lưu marker hiện tại

```bash
curl -fsS --max-time 3 http://127.0.0.1:18091/identity
docker compose ps -q web
```

Ghi `instance_id`, `started_at` và container ID.

### Bước 2. Restart đúng service lab

```bash
# Chỉ tác động container web của project lab:
docker compose restart web

# Đợi server sẵn sàng rồi đọc lại. Các lần đầu có thể chưa phản hồi:
docker compose ps
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 3 http://127.0.0.1:18091/healthz; then
    break
  fi
  sleep 1
done
curl -fsS --max-time 3 http://127.0.0.1:18091/identity
```

Kỳ vọng:

- `instance_id` **thay đổi** vì Python process được start lại.
- `started_at` thay đổi và `uptime_seconds` quay về nhỏ.
- Container ID có thể **giữ nguyên** với lệnh restart cùng container.
- `docker inspect .State.StartedAt` phản ánh lần start mới; cần so với mốc trước.

Đây là **restart container**, không phải restart `dockerd`. **Live restore không có nhiệm vụ giữ PID khi người vận hành chủ đích restart service**.

### Bước 3. Tại sao không dùng `up -d --force-recreate` thay thế?

Lệnh đó **recreate container** và thường đổi cả container ID, làm tăng biến số thí nghiệm. Lab muốn thấy app instance mới trên cùng container object khi `restart`, nên chỉ dùng `docker compose restart web`.

### Bước 4. Chuẩn bị baseline mới

Sau Lab 2, coi marker vừa đọc là **baseline mới**. Nếu tiến hành lab daemon downtime tùy chọn, phải ghi lại marker này **sau khi** mọi lần restart container đã kết thúc, không so với marker từ trước Lab 2.

## 15. Lab 3 — Gián đoạn `dockerd` có kiểm soát trên VM riêng (tùy chọn)

Đây là **lab quản trị hệ thống có khả năng gây outage**, hoàn toàn không bắt buộc. Mục đích là kiểm tra một tình huống cụ thể: Docker daemon có live restore, host Linux/kernel/runtime còn sống, container Python của lab đang chạy, admin cho `dockerd` restart, rồi thu bằng chứng **container process có restart hay không**, API có phục hồi và HTTP có gián đoạn không.

### 15.1. Điều kiện bắt buộc

Chỉ tiếp tục nếu **tất cả** điều kiện sau đúng:

- Bạn **sở hữu và được phép quản trị** một Linux VM/host Docker Engine dùng riêng cho thí nghiệm, không có workload hay data quan trọng của người khác.
- Có console/SSH ngoài băng để phục hồi khi Docker daemon không lên, và biết cách khôi phục file cấu hình/phiên bản.
- Đã backup state cần thiết; nếu có bất kỳ container quan trọng nào khác, **không chạy thử**.
- `docker info --format '{{.LiveRestoreEnabled}}'` trả `true` **trước khi** thử; không chỉ nhìn file `daemon.json`.
- Không nâng major version, không đổi Docker daemon network/storage options trong cùng thử nghiệm.
- `systemctl cat docker` đã được admin kiểm tra để hiểu ảnh hưởng tới `containerd`/runtime, cgroups/socket; không giả định mọi Linux distro giống nhau.
- Container lab `de011-live-restore-lab` đang chạy, `restart: "no"`, HTTP endpoint truy cập được, marker đã được ghi.
- Có hai terminal/quan sát độc lập: một dùng HTTP probe ngoài Docker CLI, một để admin thao tác daemon.

**Không thử bằng `kill -9 dockerd`, `pkill dockerd`, tắt `containerd`, reset Docker Desktop app hoặc reboot host**. Những cách này thay đổi phạm vi sự cố và có thể làm mất quản lý/khả năng phục hồi. Trong lab, dùng restart service do admin thực hiện là thao tác vẫn có rủi ro nhưng có phạm vi và cơ chế quan sát rõ hơn.

### 15.2. Terminal A — bắt đầu external HTTP probe

Từ shell **host Linux của VM lab** (không phải `docker exec`), khi Docker daemon còn hoạt động:

```bash
# In marker đầu vào trước:
curl -fsS --max-time 3 http://127.0.0.1:18091/identity

# Chạy một vòng đo hữu hạn. Không dùng Docker API trong vòng đo.
for n in $(seq 1 60); do
  printf '%s probe=%s ' "$(date -Is)" "$n"
  if curl -fsS --max-time 2 \
       http://127.0.0.1:18091/identity; then
    printf '\n'
  else
    printf 'HTTP_PROBE_FAILED\n'
  fi
  sleep 1
done
```

**Vì sao chỉ HTTP?** Khi daemon không sẵn sàng, `docker inspect`/`docker exec`/`docker logs` sẽ thất bại, khiến một “giám sát” dựa vào chúng không phân biệt được ứng dụng còn phục vụ hay không. HTTP từ host có thể vẫn phụ thuộc Docker port forwarding; nếu HTTP fail, đó là **mất availability theo đường đo** chứ chưa chắc process đã chết.

Nếu muốn probe từ **máy giám sát khác**, phải thiết kế ingress/route và quyền truy cập rõ. Port loopback `127.0.0.1` của lab không dùng để truy cập trực tiếp từ bên ngoài VM.

### 15.3. Terminal B — lấy baseline và restart daemon

**Chỉ admin trên VM lab riêng đã được phép**, trước khi restart:

```bash
docker context show
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps --filter 'label=com.docker.compose.project=de011-live-restore-lab'

LAB_ID="$(docker compose ps -q web)"
docker inspect --format \
  'pid={{.State.Pid}} started={{.State.StartedAt}} restarts={{.RestartCount}}' \
  "$LAB_ID"

# Đọc mô tả service manager/impact trước khi cho phép thao tác:
systemctl cat docker
```

Sau khi xác nhận Terminal A đang chạy và không có workload khác bị ảnh hưởng, admin mới thực hiện:

```bash
# THAO TÁC GIÁN ĐOẠN DOCKER DAEMON:
# CHỈ chạy trên VM/host lab riêng, có phê duyệt và console phục hồi.
sudo systemctl restart docker
```

**Cảnh báo:** tùy service unit/distribution, restart có thể ảnh hưởng thêm `containerd`/runtime, Docker socket, network hoặc cgroups. Vì thế kết quả có thể khác tài liệu minh họa. Nếu service manager còn được cấu hình kill container processes hoặc backend VM bị restart, live restore **không thể bảo đảm** giữ process.

Không gửi lệnh restart vào một script tự động có thể chạy nhầm target Docker context: `systemctl` luôn tác động **host nơi command chạy**, không phải Docker context remote được CLI chỉ định. Đừng thử trên remote server bằng suy luận rằng `docker context show` sẽ thay đổi đích của `sudo systemctl`.

### 15.4. Trong khi daemon gián đoạn

Khi Docker API socket không phản hồi:

```text
docker ps          -> có thể lỗi "Cannot connect to Docker daemon"
docker inspect     -> không xác minh PID qua API được
docker compose ps  -> không thể đọc state mới
curl /identity     -> có thể tiếp tục trả cùng instance_id,
                      hoặc fail nếu đường network/port bị gián đoạn
```

Đừng cố `docker compose up -d` nhiều lần trong lúc API hỏng để “cứu service”: khi daemon quay lại, lệnh tạo/recreate container có thể làm mất bằng chứng process continuity hoặc thay đổi workload chưa cần thiết.

### 15.5. Sau restart: xác minh quản lý lại được container cũ

Chỉ tiếp tục khi Docker API phản hồi trở lại:

```bash
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker compose ps -a
docker ps --filter 'label=com.docker.compose.project=de011-live-restore-lab'

LAB_ID_AFTER="$(docker compose ps -q web)"
docker inspect --format \
  'id={{.Id}} running={{.State.Running}} pid={{.State.Pid}} started={{.State.StartedAt}} restarts={{.RestartCount}}' \
  "$LAB_ID_AFTER"

curl -fsS --max-time 3 http://127.0.0.1:18091/identity
```

So sánh với mốc **trước chính lượt restart daemon**:

| Bằng chứng | Nếu giữ được process | Nếu app/container bị restart |
| --- | --- | --- |
| Application `instance_id` | **Giữ nguyên** | Thường đổi |
| Application `started_at` | **Giữ nguyên** | Đổi |
| Process uptime | Tiếp tục tăng | Reset |
| Container ID | Thường giữ nguyên khi reattach | Có thể giữ nguyên với restart; đổi nếu recreate |
| Container `State.StartedAt` | Không đổi nếu process cũ được giữ | Có thể đổi |
| `RestartCount` | Không tăng do không restart app | Có thể tăng theo runtime/policy; **không phải chỉ số duy nhất** |
| HTTP probe trong thời gian daemon down | Có thể thành công hoặc thất bại | Có thể mất trong khoảng restart |

**Kết luận đúng cần xét tổng hợp**, không chỉ `docker ps` báo `Up` sau cùng. Ví dụ: cùng container ID nhưng `instance_id` khác có nghĩa Python process đã start lại; HTTP request thất bại vài giây nhưng `instance_id` còn giữ chứng minh **process continuity**, không chứng minh availability tuyệt đối.

### 15.6. Bảng diễn giải kết quả

| API sau thử nghiệm | HTTP trong outage | Marker sau thử nghiệm | Diễn giải |
| --- | --- | --- | --- |
| Phục hồi | Liên tục thành công | Không đổi | Process và đường HTTP quan sát được có thể đã duy trì qua khoảng đo |
| Phục hồi | Có lỗi/timeout | Không đổi | Process được giữ, **network/forwarding/service availability bị gián đoạn** |
| Phục hồi | Có lỗi | Đổi | App đã restart; cần xem unit/runtime/logs, không tuyên bố live restore giữ process |
| Phục hồi | Không đo được | Không đổi | Có bằng chứng process continuity, **chưa đo được availability** |
| Không phục hồi | HTTP còn phục vụ | Không có dữ liệu sau qua Docker API | Process có thể còn nhưng **daemon không quản lý lại được**; cần runbook |
| Không phục hồi | HTTP lỗi | Không có dữ liệu | Chưa xác định container còn sống hay không; không suy kết luận từ Docker CLI |

### 15.7. Khi daemon không khởi động hoặc không reconnect

**Không tiếp tục thử `kill` các container hoặc xóa state files.** Admin cần:

1. Đánh giá logs của Docker/containerd và service manager (ví dụ `journalctl -u docker -b --no-pager` khi có quyền).
2. Kiểm tra configuration conflicts, version incompatibility, bridge/storage driver options, disk, runtime backend.
3. Xác định container process còn sống bằng host-level observation/independent probe khi được phép.
4. Tránh khởi chạy daemon thứ hai trên cùng data-root.
5. Khôi phục binary/config theo maintenance rollback có kiểm soát; nếu không nối lại được, lập kế hoạch **dừng containers thủ công an toàn** với hiểu biết về process/data integrity, theo Docker Docs/runbook.
6. Đảm bảo ứng dụng có đủ backup, traffic draining, data consistency và phương án đưa service lên môi trường thay thế.

**Không hướng dẫn một lệnh `kill -9` hoặc xóa `/var/lib/docker` chung cho mọi sự cố**: chúng có thể làm mất dữ liệu/trạng thái và khiến khôi phục khó hơn.

### 15.8. Dọn lab sau khi daemon đã ổn định

```bash
# Chỉ sau khi xác nhận đúng context và project lab:
docker compose ps -a
docker compose down
```

`down` dừng và remove container/network của project lab; live restore không áp dụng để ngăn lệnh teardown có chủ đích. Không dùng `docker system prune` hoặc `docker rm -f` trên daemon dùng chung để “dọn dấu vết” của bài thử.

## 16. Lab 4 — Kiểm tra cấu hình mà không làm daemon gián đoạn

Nếu không có VM riêng hoặc không được phép restart daemon, vẫn có thể học cách **kiểm tra cấu hình live restore** qua read-only commands:

```bash
docker context show
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker version
docker info --format 'driver={{.Driver}} server={{.ServerVersion}}'
```

Trên Linux host có quyền xem cấu hình:

```bash
# Chỉ đọc, không sửa file:
sudo cat /etc/docker/daemon.json
systemctl cat docker
```

**Không in nguyên `daemon.json` ra log/ticket công khai** nếu nó chứa registry URLs, proxies, paths hoặc thông tin nội bộ. Mục tiêu:

- So giá trị `"live-restore": true` trong file (cấu hình mong muốn) với `.LiveRestoreEnabled` của daemon (trạng thái đang áp).
- Xem liệu daemon đã bật `--live-restore` qua flags hay có option conflict.
- Xác nhận context trỏ đúng daemon trước khi kết luận.
- Nếu bản thân Docker daemon đang down, **đừng dùng `docker info` để kết luận flag đang bật hay tắt**; nó không đọc được status runtime.

### 16.1. Thực hành dự đoán kết quả

Giả sử `daemon.json` có `"live-restore": true` nhưng `docker info` trả `false`. Các khả năng cần xem:

1. File đã sửa nhưng chưa reload/restart daemon theo phương thức được hỗ trợ.
2. CLI đang trỏ **daemon khác** với file vừa xem.
3. Reload thất bại do JSON sai hoặc option conflict.
4. Rootless/Docker Desktop config nằm ở **đường dẫn/settings khác**.

**Không tự chạy restart** cho đến khi xác định nguyên nhân và có quyền/thời điểm bảo trì.

## 17. Runbook khi `dockerd` mất phản hồi ngoài kế hoạch

Sự cố thật thường không bắt đầu bằng một maintenance có chuẩn bị. Khi Docker API báo lỗi, hãy **phân loại trước** thay vì chạy ngay một loạt lệnh restart:

```mermaid
flowchart TD
    OBS["Docker CLI/API timeout hoặc connection refused"]
    OBS --> TARGET{"Đúng context/endpoint?"}
    TARGET -->|Không| FIX["Chọn đúng context/credentials/route"]
    TARGET -->|Có| HOST{"Host và daemon service còn?"}
    HOST -->|Host down| HREC["Host recovery / HA failover<br/>live restore không giữ PID qua reboot"]
    HOST -->|Daemon down| APP{"App endpoint độc lập còn phục vụ?"}
    APP -->|Có| HOLD["Tránh phá workload còn sống<br/>thu evidence, chuẩn bị daemon recovery"]
    APP -->|Không| DIST["Phân biệt process chết<br/>với networking/log blocking"]
    HOLD --> REC["Khôi phục daemon theo runbook"]
    DIST --> REC
    REC --> REATTACH{"Daemon reattach quản lý được?"}
    REATTACH -->|Có| CHECK["Kiểm tra instance/PID/HTTP/log/data"]
    REATTACH -->|Không| ESC["Escalate admin, rollback<br/>manual stop khi thật sự cần"]
```

### 17.1. Giai đoạn A — Xác nhận lỗi ở đúng nơi

Không phải mọi lỗi `Cannot connect to the Docker daemon` đều do `dockerd` crash:

| Triệu chứng | Có thể là | Hướng xác minh |
| --- | --- | --- |
| Client CLI không nối được một remote daemon | Mạng, VPN, TLS certificate, SSH context, endpoint sai | Kiểm tra network/identity và `docker context inspect` trên client |
| Host còn nhưng `systemctl status docker` failed | Daemon process/config lỗi | Journal, flags/`daemon.json`, disk, OOM |
| `docker ps` lỗi ở một user nhưng được với admin | Unix socket permissions/authorization | Quyền socket, group/rootless user service |
| `docker ps` vẫn được nhưng `docker exec` lỗi | Container/runtime state riêng, không phải daemon down | Inspect container state, runtime logs |
| `curl` lỗi nhưng `docker ps` bình thường | App/network/port/health vấn đề | App logs, inspect ports/network, dependencies |
| Host reboot/VM mất | Toàn bộ failure domain host | Hạ tầng, console, load balancer và backup |
| Daemon up nhưng không liệt kê container đã chạy | Khác context/data-root hoặc reattach failure | Daemon endpoint, state, version, host processes |

**Không tự “sửa quyền” bằng `chmod 666 /var/run/docker.sock` hoặc expose API qua TCP không bảo vệ**. Docker socket là ranh giới đặc quyền mạnh; lỗi permissions không phải lý do bỏ authentication/authorization.

### 17.2. Giai đoạn B — Thu bằng chứng ít phá hủy

Từ client:

```bash
docker context show
docker context inspect "$(docker context show)"
docker version
```

Từ Linux host đích, **nếu được phép**:

```bash
systemctl status docker --no-pager
systemctl status containerd --no-pager
journalctl -u docker -b --no-pager -n 100
```

**Không xem những lệnh này là bắt buộc trên rootless daemon/Docker Desktop**. Rootless thường có user service và đường log riêng; Desktop dùng VM/backend; remote host có thể không dùng systemd. Các log có thể chứa hostname, image paths, network, tokens do ứng dụng ghi, nên cần xử lý theo phân loại dữ liệu nội bộ.

Đồng thời chạy **application probe** ngoài Docker:

```bash
curl -fsS --max-time 3 http://127.0.0.1:18091/healthz
```

URL chỉ đúng với **project lab** trên host đã publish loopback; với hệ thống thật dùng endpoint do monitoring sở hữu. Kết quả lỗi không chứng minh container PID đã chết.

### 17.3. Giai đoạn C — Ưu tiên giữ workload đang phục vụ

Nếu daemon down nhưng app còn phục vụ, việc khẩn cấp không nhất thiết là “tắt mọi thứ cho sạch”. Cần:

1. Giữ traffic ở mức an toàn nếu lỗi chưa lan rộng.
2. Hạn chế thay đổi daemon network/storage config.
3. Không phát `docker compose down`/`rm -f` sau khi daemon mới lên nếu chưa xác định danh tính container.
4. Đo latency/HTTP errors, log rate, storage usage và disk I/O để tìm dấu hiệu FIFO backpressure/host pressure.
5. Chuẩn bị khôi phục daemon theo version và config hiện có; ghi mốc thời gian, artifact/image digest, container IDs.
6. Có phương án **drain traffic/failover** nếu cần thay đổi daemon không tương thích và phải restart containers.

Trong trường hợp **security incident** (nghi attacker chiếm daemon/host), cần phối hợp incident response thay vì cố duy trì workload bằng mọi giá: mức độ tin cậy của process đang chạy có thể không còn. Live restore không đảm bảo một container bị compromise trở thành an toàn.

### 17.4. Giai đoạn D — Khôi phục rồi kiểm tra reattach

Sau khi daemon được quản trị viên khôi phục:

```bash
docker version
docker info --format 'live_restore={{.LiveRestoreEnabled}}'
docker ps -a
docker events --since 10m
```

`docker events --since` là nguồn sự kiện daemon còn lưu/biết, **không bảo đảm là lịch sử đầy đủ của toàn bộ thời gian daemon down**. Nếu daemon không theo dõi một số sự kiện trong khoảng gián đoạn, không thể dùng `docker events` làm bằng chứng “không hề có gián đoạn”.

Kiểm tra từng container quan trọng: `State.StartedAt`, PID, restart count, labels, mounts, published ports và health. Đối chiếu **external app instance marker** và traffic monitoring với timeline daemon outage.

### 17.5. Giai đoạn E — Nếu container bị “orphan” khỏi daemon

Docker Docs cảnh báo khi upgrade không tương thích hoặc daemon options thay đổi, daemon có thể **không tái kết nối/không quản lý được container đang chạy**. Đây là tình huống khó: workload có thể còn xử lý request, nhưng CLI không kiểm soát được lifecycle.

Phản ứng phù hợp là:

- **Ngừng thay đổi host/runtime bừa bãi** và xác định backend process/container shim đang sống.
- Thu thập daemon/containerd/runtime logs, version compatibility và network/storage options.
- Cân nhắc rollback daemon **nếu được vendor hỗ trợ và có runbook**; tránh hạ cấp ngẫu nhiên có thể thay metadata.
- Lập kế hoạch thay thế service instance, drain traffic, thực hiện graceful shutdown bằng cơ chế ứng dụng/host được phê duyệt.
- Nếu buộc phải **manual stop**, người quản trị phải hiểu chính xác process tree, cgroups, state và data consistency. Không cung cấp một lệnh `pkill`/`kill -9` chung cho mọi host.
- Kiểm thử khả năng restore dữ liệu và automation/scheduling sau sự cố.

**Không cố gắn container cũ vào một Docker daemon hoàn toàn khác bằng cách tự sao chép/xóa `/var/lib/docker`**. Trạng thái runtime, mounts và network không đơn thuần là vài file cấu hình có thể copy nóng.

## 18. Maintenance plan cho daemon patch upgrade

Live restore thường hữu ích nhất khi cập nhật **patch release tương thích** của Docker Engine mà không muốn làm các standalone containers restart. Tuy nhiên, cần chọn chiến lược theo yêu cầu dịch vụ.

### 18.1. Kịch bản maintenance đề xuất

| Giai đoạn | Công việc | Điều kiện dừng |
| --- | --- | --- |
| Chuẩn bị | Xác định host/context/Engine version, standalone vs Swarm, state backups | Không biết scope |
| Tương thích | Kiểm tra release notes, chỉ patch upgrade được hỗ trợ, config không đổi bridge/storage driver | Version/config change vượt phạm vi |
| Quan sát | Đặt external probes, metrics, log-rate, process markers | Không có bằng chứng continuity |
| Xác minh | `LiveRestoreEnabled=true` và systemd/runner behavior phù hợp | Flag false hoặc service unit không hỗ trợ kế hoạch |
| Thực hiện | Admin upgrade theo runbook của distro/vendor | Daemon/runtime/backend có lỗi vượt tolerance |
| Tái kết nối | Docker API lên, enumerate/inspect containers cũ | Không reattach hoặc metadata không nhất quán |
| Đánh giá | HTTP/SLO, PID/instance continuity, mounts, logs, dependencies | Dữ liệu hoặc application health hỏng |
| Hoàn tất | Thu events, audit, post-maintenance notes | Chưa xác minh các dịch vụ |

### 18.2. Không chỉ xem uptime process

Một daemon upgrade có thể không làm Python process restart nhưng vẫn có:

- Một số network requests lỗi do port forwarding hoặc host firewall reset.
- Khoảng trống/không liên tục của Docker API-driven monitoring.
- Log buffer/backpressure nếu daemon down quá lâu.
- Phụ thuộc external database/queue bị timeout.
- Việc apply config/deploy mới bị chặn tới khi daemon phục hồi.

Do đó, chỉ số chất lượng maintenance nên gồm **duration daemon API unavailable**, **request error rate/latency**, **application process restarts**, **storage consistency** và **time to regain management**, không chỉ câu hỏi “container còn Up không?”.

### 18.3. Phân tích rủi ro đổi nhiều thứ cùng lúc

Đừng kết hợp trong một lần “nâng Docker cho tiện” các thay đổi:

```text
Docker daemon patch upgrade
+ đổi bridge CIDR
+ đổi storage driver/data-root
+ đổi container runtime
+ đổi host firewall/proxy
+ xoá hoặc migrate volumes
```

Mỗi biến đổi có thể ảnh hưởng khả năng daemon **nối lại các container cũ**. Với thay đổi major/kiến trúc, nên chuẩn bị maintenance **có dừng/recreate/rollback có chủ đích**, hoặc rolling migration sang node khác thay vì trông chờ live restore.

## 19. Sự khác nhau giữa `reload`, `restart`, `stop` và host reboot

| Thao tác | Ví dụ | Daemon process bị dừng? | Container process có thể giữ liên tục? |
| --- | --- | --- | --- |
| Reload cấu hình hỗ trợ | `sudo systemctl reload docker` | Thường không | Có, do daemon không bị restart |
| Restart Docker daemon service | `sudo systemctl restart docker` | **Có** | Có thể, nếu live restore và runtime/service manager phù hợp |
| Stop Docker daemon service | `sudo systemctl stop docker` | **Có** | Có thể, nếu live restore và runtime/service manager phù hợp |
| Restart container | `docker restart CONTAINER` | Không | **Không**, process được restart |
| Compose restart service | `docker compose restart web` | Không | **Không**, process service được restart |
| Compose down | `docker compose down` | Không | **Không**, container bị stop/remove |
| Host reboot | `sudo reboot` | Có, cả OS/kernel restart | **Không**, PID không sống qua reboot |
| Docker Desktop backend VM restart | Qua Docker Desktop backend | Linux VM/kernel có thể restart | Không được bảo đảm |

**Không chạy các thao tác daemon/host ở bảng chỉ vì chúng được liệt kê.** Chúng có tác dụng thật đối với những container khác trên host. Live restore không được dùng để chống lại **lệnh quản lý cố tình stop/remove container**.

### 19.1. Không nhầm Docker daemon restart với restart policy

Nếu có `--restart unless-stopped`, Docker có thể khởi động lại container khi nó **đã exit** và daemon quản lý được. Điều đó là một **lần start mới**. Live restore có mục tiêu khác: **giữ tiến trình cũ** qua downtime daemon. Muốn phân biệt, hãy so instance marker, `StartedAt`, PID và runtime events.

### 19.2. Không xem systemd service manager là chi tiết phụ

Một distro hoặc custom unit có thể stop thêm processes/cgroups phụ khi restart service. Với rootless Docker, user service và session lifecycle khác rootful system service; với Docker Desktop, UI có thể restart backend VM. Thực tế cần đọc **unit dependencies/stop semantics** và test trên môi trường tương đương. **Không cam kết “bật live-restore là systemctl restart docker chắc chắn không downtime”**.

## 20. Bảo mật khi Docker daemon gián đoạn

Live restore giảm downtime của process nhưng **không cung cấp cơ chế điều khiển/khôi phục an toàn tự động khi Engine API không sẵn sàng**:

- **Không thể nhanh chóng `docker stop` hoặc `docker update`** container qua daemon đang down; incident response cần out-of-band control.
- Docker API socket được khôi phục **không có nghĩa người gọi bất kỳ đều được phép truy cập**. Không mở TCP 2375 plaintext hoặc `chmod 666 docker.sock` để “troubleshoot nhanh”.
- Nếu ứng dụng bị compromise trong thời gian daemon down, khả năng quan sát qua Docker API bị hạn chế; cần host/network/security telemetry khác.
- Image/daemon patch maintenance nên đi kèm thông tin image digests, CVE, workload credentials và kiểm tra sau upgrade.
- Secret đã mount vào container vẫn có thể được process truy cập khi daemon down; live restore **không thu hồi secret** chỉ vì API không phản hồi.
- Một container đang chạy độc hại có thể tiếp tục hoạt động nếu được giữ sống; đừng dùng live restore thay cho policy/isolated host.
- External monitoring/alerting và runbook failover phải được thiết kế để **không phụ thuộc duy nhất vào Docker socket**.

### Quy tắc ứng cứu

Nếu nghi mất quyền kiểm soát Docker daemon hoặc host, đặt mục tiêu **cô lập và bảo toàn bằng chứng**, phối hợp người quản trị/security team. Đừng cố “đảm bảo uptime” bằng cách giữ mọi container chạy khi tin cậy của host đã mất.

## 21. Bảng xử lý sự cố live restore thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng và hướng xử lý |
| --- | --- | --- |
| `docker info` báo `Live Restore Enabled: false` | Flag chưa bật hoặc đang xem daemon khác | Context, đúng `daemon.json`, reload outcome |
| Có `"live-restore": true` nhưng trạng thái daemon false | Chưa reload, conflict flag/file, sai config path | Reload logs, unit flags, daemon identity |
| `docker info` lỗi sau restart Docker daemon | Daemon chưa lên, JSON invalid, socket/context hoặc permissions | `systemctl status`, journal, `dockerd --validate` theo quyền admin |
| `docker ps` lỗi nhưng HTTP vẫn trả dữ liệu | Daemon/API down, container/network còn sống | External probe, host process; không restart app bừa |
| HTTP timeout trong khi daemon down | Port forwarding/network/iptables/proxy hoặc app blocked | Probe độc lập, host network state, logs sau hồi phục |
| HTTP trả dữ liệu lại nhưng marker mới | App/container restart trong khoảng outage | So started timestamp, restart count, service manager logs |
| HTTP có lúc fail nhưng marker không đổi | Process còn, service availability bị gián đoạn | Network recovery, latency, app retry policy |
| Container có PID nhưng ghi log bị treo | FIFO pipe đầy, không có reader | Log-rate và blocked writes, daemon recovery; logging design |
| Log ít nhưng app vẫn treo | App lock/I/O/network dependency hoặc lỗi khác | Thread/process state, downstream health, filesystem |
| Daemon lên nhưng không quản lý được container cũ | Incompatible upgrade, bridge/storage driver change, runtime mismatch | Compatibility, journal/runtime, rollback |
| Container bị remove dù live restore bật | Có lệnh stop/down/rm hoặc service manager kill workload | Audit actions, unit semantics, lifecycle events |
| Docker Desktop app restart làm mất PID | Backend Linux VM có thể restart | Desktop backend state, không coi là daemon-only outage |
| Windows container không được giữ | Windows containers không hỗ trợ live restore | Kiểm tra OS/container type, dùng maintenance/failover khác |
| Swarm task không theo live restore | Swarm lifecycle riêng | Manager quorum, services/tasks |
| `restart: always` mà app vẫn không chạy khi daemon down | Restart policy cần daemon tham gia quản lý | Chờ daemon phục hồi, kiểm tra policy/process exit |
| Container unhealthy mà không tự restart | Healthcheck không phải automatic restart trigger | App/orchestrator watchdog, đúng health semantics |
| `docker events` không thấy event trong khoảng outage | Daemon không theo dõi lúc down | External monitoring/logs, không coi absence là bằng chứng |
| App tiếp tục nhưng database unavailable | Dependency network/storage hỏng | DB/queue monitoring, retry/backoff, recovery |
| Sau reboot container ID vẫn có nhưng PID đổi | Host kernel/process đã restart | Không phải live-restore process continuity |
| Rootless context khác có container list trống | Đang kết nối daemon/data-root khác | `docker context inspect`, rootless socket, đúng host |
| Cố reload báo unit không hỗ trợ | Systemd/distro khác cấu hình | Dùng runbook cho host, không tự restart |
| Không gửi Docker command từ CI khi daemon down | Build/push/CLI cần Engine API | Bounded retry/queue, HA builder |
| Container log chiếm nhiều disk | Log retention/rotation chưa phù hợp | Log rotation, disk monitoring, giải phóng theo policy |
| Không có PID marker trước maintenance | Thiếu baseline | Dùng app telemetry/StartedAt/events còn khả dụng, ghi mức không chắc chắn |

### 21.1. Trình tự chẩn đoán tránh gây mất dữ liệu

Đừng thay ba tầng cùng lúc. Một trình tự ít phá hủy:

1. **Xác nhận Docker context/host thực**, không suy theo tên terminal.
2. **Xác nhận daemon API status** và Linux service/containerd status nếu được phép.
3. **Đo application endpoint từ bên ngoài** và ghi timeline/timeout.
4. **Xác nhận live restore config** từ daemon info (nếu API lên) và config file/unit (nếu có quyền).
5. **Kiểm tra network/log/storage** theo symptom, không đổi firewall/driver ngay.
6. **Khôi phục daemon** theo runbook được phê duyệt; không khởi động daemon thứ hai.
7. **Xác minh reattach** bằng container metadata, process marker và business metrics.
8. **Quyết định có cần container restart/failover** nếu process/app không lành mạnh; backup trước nếu có dữ liệu.

## 22. Tình huống thực tế: quyết định vận hành

### Tình huống A — Patch daemon trên host chạy API một instance

Một API duy nhất chạy trên Docker Engine Linux, host chưa dùng load balancer. Team muốn cập nhật Docker Engine patch release và kỳ vọng không mất bất kỳ request nào.

**Đánh giá:** bật live restore có thể giúp giữ process, nhưng **không cam kết zero failed requests**. Cần test trên host tương đương, đo network path, FIFO log, giữ daemon settings tương thích và có maintenance window. Nếu yêu cầu không mất request nghiêm ngặt, một host duy nhất là failure domain; cần rolling traffic qua instance ở host khác và failover thay vì chỉ một flag.

### Tình huống B — Daemon crash nhưng container phục vụ bình thường

Monitoring Docker API báo đỏ, HTTP /healthz của ứng dụng vẫn trả 200 và marker không đổi.

**Đánh giá:** ứng dụng có thể còn sống nhờ live restore hoặc nhờ runtime/process tồn tại trong điều kiện cụ thể. Không thể kết luận “mọi thứ ổn”: không còn Docker API để scale/stop/update, log FIFO có thể sắp đầy và automation deploy có thể hỏng. Thu evidence rồi khôi phục daemon sớm có kiểm soát.

### Tình huống C — Log-heavy service treo sau daemon downtime

Một service ghi vài trăm KiB log mỗi giây, daemon down đủ lâu; container PID vẫn tồn tại nhưng HTTP responses treo.

**Đánh giá:** FIFO logging buffer/backpressure là giả thuyết có cơ sở, bên cạnh thread lock/dependency failure. Cần host/runtime investigation theo quyền và **khôi phục daemon/log reader**. Về lâu dài: giảm log đồng bộ, test bounded outage, cân nhắc non-blocking log path và chấp nhận rủi ro log drop nếu phù hợp, giám sát log throughput.

### Tình huống D — Đổi bridge CIDR trong lúc nâng daemon

Một nhóm đổi từ mạng Docker bridge cũ sang CIDR mới cùng với patch daemon. Sau đó daemon không reconnect được containers mặc dù service app process còn.

**Đánh giá:** Docker Docs cảnh báo thay bridge IP address/graph driver ảnh hưởng khả năng live restore. Cần rollback/kế hoạch dừng và recreate đúng network; không hứa có thể reconnect bằng một flag sau khi môi trường đã thay đổi cơ bản. Lần sau tách maintenance patch khỏi network migration.

### Tình huống E — Laptop dùng Docker Desktop for Windows

Developer bật `live-restore` cho Linux containers rồi chọn Restart Docker Desktop; containers bị restart.

**Đánh giá:** Linux containers trên Desktop for Windows có thể hỗ trợ live restore **khi Linux daemon gián đoạn**, nhưng thao tác restart Desktop có thể khởi động lại cả Linux VM/backend. Không lấy kết quả này để phủ định hoặc chứng minh tính năng daemon-only; cần xác định loại outage, backend events và Docker Desktop version.

### Tình huống F — Host reboot, `restart: unless-stopped` đưa service lên lại

Sau reboot host, container có process mới và trả HTTP 200. Người vận hành báo “live restore thành công”.

**Đánh giá:** không chính xác. Host reboot đã dừng các Linux processes; restart policy có thể giúp container **start lại sau khi daemon lên**, nhưng **không giữ process**. Dữ liệu bền vững/phục hồi ứng dụng phụ thuộc volumes, backup, database và startup procedures.

### Tình huống G — Swarm service chạy khi manager mất quorum

Một Swarm cluster mất quorum nhưng tasks đang chạy trên workers chưa dừng.

**Đánh giá:** đây là hành vi của Swarm control plane trong tình huống cụ thể; không được ghi là live restore bảo vệ Swarm services. Cần khôi phục quorum, kiểm tra tasks/overlay networking, yêu cầu HA của cluster và runbook Swarm.

## 23. Checklist trước/sau khi bật và sử dụng live restore

### 23.1. Trước khi thay daemon config

- [ ] Đã xác định Docker Engine/host/context sẽ bị tác động?
- [ ] Đã phân loại Linux containers, Windows containers, Docker Desktop VM và Swarm services?
- [ ] Có quyền, maintenance window, owner, backup và console recovery?
- [ ] Đã kiểm tra hiện trạng `docker info --format '{{.LiveRestoreEnabled}}'`?
- [ ] Đã kiểm tra config file đang dùng, rootful/rootless/Desktop và các option flags?
- [ ] Đã bảo toàn nội dung `daemon.json` hiện có, tránh overwrite các khóa khác?
- [ ] Đã xác minh JSON và option conflict?
- [ ] Có thể reload `live-restore` thay vì restart daemon để áp dụng không?
- [ ] Network bridge/storage driver/runtime settings có giữ nguyên không?
- [ ] Có policy theo dõi Docker API, application endpoint và logs độc lập?

### 23.2. Trước khi thử daemon downtime hoặc nâng cấp

- [ ] **Chỉ trên VM/host riêng được phép** nếu là thí nghiệm; không chạy trên production/chung?
- [ ] Docker daemon đang báo `LiveRestoreEnabled=true` thực sự?
- [ ] Có danh sách running standalone containers và data owners?
- [ ] Có marker ứng dụng/`StartedAt`/container ID/restart count baseline?
- [ ] Đã kiểm tra systemd unit dependencies để biết có stop runtime/cgroups không?
- [ ] Nâng patch release tương thích, không đổi network/storage cùng lúc?
- [ ] HTTP/gRPC probe độc lập được chạy từ nơi không cần Docker API?
- [ ] App log rate và FIFO risk đã đánh giá? Có external telemetry?
- [ ] Có backup, data-consistency checks, manual stop/failover runbook nếu reattach lỗi?
- [ ] Biết cách rollback, có cảnh báo và người chịu trách nhiệm quan sát?

### 23.3. Sau khi daemon trở lại

- [ ] `docker version/info` kết nối đúng daemon và live restore setting còn đúng?
- [ ] Container cũ được liệt kê/quản lý lại? `docker inspect` hoạt động?
- [ ] Process marker/uptime/`StartedAt`/PID/restart count được so với baseline?
- [ ] HTTP request failures, latency và connection recovery được đo?
- [ ] Healthchecks, networking/port mapping, DNS và downstream dependencies hoạt động?
- [ ] Named/bind volumes và database consistency được kiểm tra?
- [ ] Log gaps/backpressure/disk usage đã được xem xét?
- [ ] Docker API monitoring, events, CI/build/deploy automation phục hồi?
- [ ] Không còn container không quản lý được hoặc state mismatch?
- [ ] Nhật ký bảo trì ghi rõ kết quả, incident/rollback và action items?

## 24. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Live restore của Docker là gì, bảo vệ sự kiện nào?

**Câu 2.** Vì sao `dockerd` dừng không nhất thiết làm container PID 1 dừng ngay trên Linux?

**Câu 3.** Live restore có giúp `docker ps`/`docker exec` dùng được khi Docker daemon down không?

**Câu 4.** Phân biệt live restore và restart policy `unless-stopped`.

**Câu 5.** Host reboot có thể giữ nguyên container PID nhờ live restore không?

**Câu 6.** Container có `healthcheck` và đang ở trạng thái `healthy` trước outage. Có thể suy ra nó vẫn healthy trong lúc daemon down không?

**Câu 7.** Cho hai ví dụ tình huống ứng dụng vẫn còn process nhưng client HTTP không truy cập được.

**Câu 8.** Docker live restore hỗ trợ Windows containers không? Với Linux containers trên Docker Desktop for Windows thì sao?

**Câu 9.** Cấu hình JSON nào bật live restore cho Docker Engine, và file thường nằm ở đâu trên rootful Linux?

**Câu 10.** Khi thay đúng tùy chọn `live-restore` trên Linux dùng systemd, vì sao thường ưu tiên `reload` hơn `restart`?

**Câu 11.** Trường nào của `docker info` cho biết daemon đã bật live restore? Vì sao phải xác minh cả context?

**Câu 12.** `restart: always` trong Compose có làm `live-restore` của daemon tự bật không?

**Câu 13.** Theo Docker Docs, vì sao không nên tin live restore cho mọi major/skip-version upgrade?

**Câu 14.** Nêu hai ví dụ daemon-level changes có thể làm Docker không reconnect được với container đang chạy.

**Câu 15.** FIFO log buffer mặc định trong tài liệu live restore khoảng bao nhiêu? Điều gì xảy ra khi nó đầy?

**Câu 16.** Sự khác nhau giữa FIFO log buffer của live restore và `logging.options.max-buffer-size` trong non-blocking mode là gì?

**Câu 17.** Có nên tăng toàn host `pipe-max-size` để sửa mọi lỗi log block mà không thử nghiệm không?

**Câu 18.** Vì sao container PID tồn tại không đồng nghĩa service đạt SLO?

**Câu 19.** Khi daemon down, chọn một phương pháp kiểm tra HTTP mà không phụ thuộc Docker API.

**Câu 20.** Vì sao cần application `instance_id`/start time nếu muốn chứng minh process continuity?

**Câu 21.** Sau một lệnh `docker compose restart web`, marker nào thường đổi? Daemon có cần restart không?

**Câu 22.** Một `docker compose down` có bị live restore ngăn xóa containers không?

**Câu 23.** Live restore áp dụng cho Swarm services không? Nếu Swarm manager mất quorum, cơ chế nào liên quan?

**Câu 24.** Khi Docker daemon lên lại nhưng không nhận/không quản lý được container cũ, bước ưu tiên là gì?

**Câu 25.** Vì sao `docker events` sau outage không đủ chứng minh không hề có gián đoạn?

**Câu 26.** Live restore có thể thay backup database và multi-host HA không?

**Câu 27.** Tại sao không chạy `sudo systemctl restart docker` chỉ dựa vào `docker context show` khi bạn đang quản lý remote Docker Engine?

**Câu 28.** Nếu `docker info` đã báo `LiveRestoreEnabled=true` nhưng HTTP vẫn fail trong outage, đó có nhất thiết là cấu hình live restore sai không?

**Câu 29.** Vì sao live restore không giúp bạn xử lý app bị compromise nếu Docker API không phản hồi?

**Câu 30.** Thiết kế một kế hoạch chứng minh live restore thành công về **process continuity** nhưng vẫn định lượng được **service downtime**.

### Gợi ý đáp án

1. Tùy chọn daemon giúp giữ running standalone containers khi `dockerd` tạm không khả dụng, giảm restart process trong daemon downtime tương thích.
2. Container có process Linux/runtime của riêng nó; nếu host/kernel/shims còn và service manager không dừng chúng, có thể chạy tiếp.
3. Không. Docker CLI/Compose cần API của daemon để quản lý container.
4. Live restore cố **giữ process hiện tại** khi daemon down; restart policy **khởi động lại process/container đã exit** khi policy được Engine thực thi.
5. Không. Reboot host dừng kernel/process; lần lên lại là process mới, có thể do restart policy.
6. Không. Docker health status là snapshot; trong downtime cần external probes.
7. Port forwarding/NAT bị gián đoạn; FIFO log block app thread; hoặc database/network dependency hỏng.
8. Không hỗ trợ Windows containers; Docker Docs nêu có thể hoạt động với Linux containers trên Desktop for Windows, nhưng VM restart là tình huống khác.
9. `{"live-restore": true}`; rootful Linux thường là `/etc/docker/daemon.json`.
10. `live-restore` có thể reload qua SIGHUP mà không cần dừng daemon; restart tạo outage không cần thiết.
11. `.LiveRestoreEnabled`; client có thể trỏ local/rootless/remote daemon khác với file vừa xem.
12. Không. Restart policy là service/container config, live restore là daemon config.
13. Thay đổi phiên bản API/runtime/metadata có thể làm daemon không nối lại được; Docker chỉ hỗ trợ live restore qua patch upgrades theo điều kiện docs.
14. Đổi Docker bridge IP/CIDR và đổi graph/storage driver là hai ví dụ.
15. Khoảng **64 KiB** mặc định theo Docker Docs; FIFO đầy có thể làm ghi stdout/stderr block, khiến ứng dụng treo ở điểm log.
16. FIFO buffer liên quan daemon log reader bị gián đoạn; non-blocking driver buffer là tầng trung gian có thể drop logs khi đầy; không đồng nhất hai cơ chế.
17. Không. Cần admin đánh giá runtime/kernel/buffer, log rate và memory budgets; thay giới hạn kernel không tự bảo đảm hết vấn đề.
18. Process có thể không phục vụ request do network, log backpressure, downstream và application bugs; SLO dựa kết quả client.
19. Dùng `curl --max-time` từ host/external monitor đến endpoint ứng dụng/ingress được phép.
20. App restart có thể trả HTTP 200 và cùng container name/ID; marker trong RAM phân biệt instance cũ/mới.
21. `instance_id` và `started_at` của app thường đổi; daemon **không cần restart**.
22. Không. `down` chủ động yêu cầu stop/remove container; live restore chỉ dành cho daemon downtime.
23. Không. Swarm tasks được Swarm quản lý; mất manager quorum ảnh hưởng việc quản lý cluster theo cơ chế Swarm.
24. Giữ evidence, không xóa state/ngẫu nhiên kill process; kiểm tra version/network/storage/daemon logs, áp runbook rollback/manual stop an toàn có admin.
25. Daemon không thể ghi nhận đầy đủ mọi sự kiện trong lúc không hoạt động; cần external monitoring và timeline.
26. Không. Data durability/restore và host HA là các mục tiêu khác, cần backup/replication/orchestration.
27. `docker context` đổi endpoint của CLI, **không đổi host đích của lệnh `systemctl` đang chạy**; có thể restart nhầm local daemon.
28. Không. Live restore không bảo đảm networking, logging hoặc dependency không gián đoạn.
29. Mất Docker API hạn chế lệnh stop/inspect; cần host/network security telemetry và out-of-band controls.
30. Đo `instance_id`, `started_at`, container ID/PID/`State.StartedAt` trước và sau; đồng thời chạy HTTP probe với timestamp/latency/error rate từ bên ngoài daemon, ghi log timeline và kết luận riêng hai tiêu chí.

## 25. Bài tập tổng hợp: giải thích timeline daemon outage

Giả sử một VM thử nghiệm báo:

```text
10:20:00  docker info: live_restore=true
10:20:00  /identity: instance_id=ab12, uptime=361s, HTTP=200
10:20:01  systemctl restart docker (admin, VM lab)
10:20:02  docker ps: Cannot connect to Docker daemon
10:20:02  /identity: instance_id=ab12, HTTP=200
10:20:03  /identity: request timeout
10:20:04  /identity: request timeout
10:20:05  /identity: instance_id=ab12, HTTP=200
10:20:06  docker info: live_restore=true
10:20:06  docker inspect: same container ID, same StartedAt
10:20:08  /identity: instance_id=ab12, uptime=369s, HTTP=200
```

### Bài tập A — Kết luận nào được hỗ trợ?

Có bằng chứng mạnh rằng **Python process được giữ** vì `instance_id` và start time không đổi, uptime tăng qua thời điểm daemon restart. Nhưng đường HTTP có **hai lần timeout được đo**, nên câu “hoàn toàn zero-downtime” **không được hỗ trợ**. API không dùng được ở `10:20:02`, sau đó quay lại `10:20:06`.

### Bài tập B — Vì sao không thể suy nguyên nhân timeout chỉ từ timeline?

Timeout có thể do Docker port forwarding, network, application scheduling, log backpressure hoặc probe timeout quá ngắn. Cần thêm host/network/HTTP server logs, process telemetry và thông tin về service manager; không khẳng định FIFO đã đầy khi không có chứng cứ log throughput/blocked write.

### Bài tập C — Nếu marker đổi thành `cd34` sau restart?

Điều đó báo **application process đã bắt đầu lại**; phải kiểm tra unit/runtime/host events và container `StartedAt`. Việc HTTP 200 sau reboot/restart không đủ chứng minh live restore giữ process. Nếu daemon còn quản lý container, có thể so `RestartCount` nhưng đừng dựa vào một chỉ số duy nhất.

### Bài tập D — Nếu daemon không quản lý lại được nhưng HTTP vẫn 200?

Đó là **management recovery failure** dù workload có thể vẫn phục vụ. Giữ evidence và traffic an toàn, không gọi dồn dập `up`/`rm`; admin cần điều tra compatibility/bridge/storage/runtime và cân nhắc rollback hoặc thay instance theo kế hoạch. **Khả năng còn sống** và **khả năng quản trị được** là hai mục tiêu độc lập.

## Tài liệu tham khảo chính thức

- [Docker Docs — Live restore](https://docs.docker.com/engine/daemon/live-restore/): định nghĩa, bật cấu hình, giới hạn nâng patch upgrades, network/storage, FIFO buffer 64 KiB, Windows containers và Swarm.
- [Docker Docs — Docker daemon overview](https://docs.docker.com/engine/daemon/): `daemon.json`, vị trí rootful/rootless/Desktop và option conflicts.
- [Docker Docs — `dockerd` CLI reference](https://docs.docker.com/reference/cli/dockerd/): `--live-restore`, `--validate`, các option có thể reload qua SIGHUP, network/storage và daemon API.
- [Docker Docs — Docker system info](https://docs.docker.com/reference/cli/docker/system/info/): `docker info`, `LiveRestoreEnabled` và thông tin daemon.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies, khác live restore và giới hạn networking/input.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--restart`, `--rm` và container lifecycle.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `restart`, healthcheck, logging và ports của service.
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): blocking/non-blocking delivery, log buffer và rotation.
- [Docker Docs — Docker daemon troubleshooting](https://docs.docker.com/engine/daemon/troubleshoot/): daemon connectivity, configuration/permissions và host issues.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): chọn đúng daemon local/rootless/remote.
- [Docker Docs — Docker Engine architecture](https://docs.docker.com/engine/docker-overview/): Docker client, daemon và container/runtime model.
- [Docker Docs — Docker Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/): quản lý project qua Engine API.
- [Docker Docs — Swarm administration](https://docs.docker.com/engine/swarm/admin_guide/): manager quorum và hành vi quản lý tasks trong cluster.
- [Docker Docs — Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/): Docker Engine settings và khác biệt Desktop backend.

**Kết luận:** **Docker live restore là cơ chế giảm gián đoạn do Docker daemon không khả dụng**, bằng cách giữ các standalone container processes còn chạy khi host/kernel/runtime phù hợp; nó **không giữ Docker API hoạt động**, không tự restart app đã chết, không bảo vệ qua host reboot, không áp dụng như vậy cho Swarm services và không bảo đảm network/logging/reconnect trong mọi môi trường. Khi vận hành, phải phân biệt **process continuity**, **service availability** và **regain management** thành ba mục tiêu đo riêng. Bật `"live-restore": true` ở đúng daemon, kiểm tra `LiveRestoreEnabled`, chỉ thử daemon outage trên VM riêng, chuẩn bị external probes và rollback. Với nâng cấp không tương thích, host failure hoặc yêu cầu HA nghiêm ngặt, cần maintenance/failover/backup thay vì dựa vào một flag.






