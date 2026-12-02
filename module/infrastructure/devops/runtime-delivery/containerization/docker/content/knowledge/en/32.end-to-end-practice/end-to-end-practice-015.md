# Đánh giá một cấu hình container về quyền, tài nguyên và khả năng vận hành

Một nhóm đã đưa API vào Docker Compose. Ứng dụng trả HTTP 200, vì vậy bản cấu hình được coi là “ổn”. Nhưng khi kiểm tra sâu, container chạy dưới quyền `root`, bật `privileged: true`, mount Docker socket từ host, publish cổng lên mọi interface, không có giới hạn CPU/bộ nhớ/PIDs, ghi log không xoay vòng và không có healthcheck. Nếu dependency bị khai thác, mức ảnh hưởng có thể vượt xa tiến trình API. Nếu ứng dụng lỗi vòng lặp hoặc bị spam request, nó có thể chiếm tài nguyên của các workload khác; khi process vẫn tồn tại nhưng không trả lời, lệnh `docker ps` vẫn báo `Up` và cơ chế restart cũng chưa chắc giúp được.

Ngược lại, một nhóm khác “siết bảo mật” bằng cách đặt `read_only: true`, `cap_drop: [ALL]` và memory limit cực thấp trên mọi container, không kiểm tra nhu cầu ghi file, cổng đặc quyền hay hoạt động của ứng dụng. Kết quả là service không khởi động hoặc liên tục bị OOM. **Một cấu hình tốt không phải tập hợp nhiều cờ bảo mật nhất; nó là tập hợp kiểm soát phù hợp với chức năng, có bằng chứng đã kiểm thử và có khả năng vận hành.**

Đây là bài của chương **Thực hành tổng hợp** trong module Docker, nối kiến thức Docker Engine, image, container, Dockerfile/BuildKit, mạng, volume, resource constraints, healthcheck, logging, Compose, bảo mật và sự cố triển khai. Mục tiêu là học cách **đánh giá một cấu hình theo rủi ro và thực tế runtime**, sửa có kiểm soát, kiểm chứng và lập báo cáo đủ để người khác tái đánh giá.

> **Phạm vi an toàn:** Các cấu hình nguy hiểm ở phần phân tích chỉ dùng để đọc và chấm điểm, **không được triển khai**. Bài thực hành chạy một HTTP app Python **không có dữ liệu thật**, không mount Docker socket, không bật đặc quyền, chỉ publish tới loopback host và dùng namespace tài nguyên đặt tên riêng. Không có yêu cầu thử trên daemon production.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **bề mặt tấn công**, mục tiêu vận hành, trust boundary và chủ sở hữu cấu hình trước khi sửa.
2. Đọc Docker Compose YAML và phân biệt **giá trị khai báo**, **cấu hình đã resolve** và **HostConfig/State thực tế** của container.
3. Đánh giá quyền: user/UID/GID, `privileged`, Linux capabilities, seccomp/AppArmor/SELinux, `no-new-privileges`, PID/network namespaces và Docker socket.
4. Kiểm tra filesystem: `read_only`, `tmpfs`, bind mount, named volumes, quyền ghi và vòng đời dữ liệu.
5. Kiểm tra cổng, DNS, bridge network, quyền truy cập service, dữ liệu nhạy cảm, image provenance và supply-chain risks.
6. Đánh giá CPU, memory/swap, PIDs, ulimits, storage, log rotation, quota và tác động khi tài nguyên cạn.
7. Đánh giá healthcheck, startup/readiness, restart policy, PID 1, signal handling, graceful shutdown, logging và observability.
8. Biết lý do vì sao `Up` khác `healthy`, một probe tốt khác “chỉ ping port”, và trạng thái `unhealthy` **không tự động** kích hoạt restart trong Docker Engine thông thường.
9. Dựng một container Python HTTP trong sandbox với Dockerfile/Compose được harden, kiểm chứng bằng `docker compose config`, `docker inspect`, `docker stats` và HTTP/health test.
10. Lập bảng phát hiện có mức độ ưu tiên, bằng chứng, tác động vận hành, hành động sửa, tiêu chí nghiệm thu và rollback.
11. Phân biệt thay đổi an toàn trong dev/test với thay đổi production có yêu cầu backup, change window, canary và giữ đường khôi phục.
12. Tự đánh giá những trường hợp đặc biệt như database stateful, privileged sidecar, GPU workload, Docker Desktop/WSL hoặc remote daemon.

## 1. Đặt câu hỏi đúng: “cấu hình này đủ an toàn và chạy được trong điều kiện nào?”

Câu hỏi “Container đã chạy chưa?” chỉ kiểm tra một phần rất nhỏ. Một cuộc review phải biết:

- **Workload:** HTTP API, batch job, database, proxy, build worker hay monitoring agent?
- **Dữ liệu:** có chứa PII, dữ liệu tài chính, credential, volume quan trọng hay chỉ trả lời health probe?
- **Traffic:** chỉ localhost dev, private network, Internet public hay giao tiếp giữa các services?
- **Mối đe dọa:** lỗi ứng dụng, dependency bị khai thác, escape/rủi ro host, DoS, log flood, lộ secret, truy cập ngoài ý muốn.
- **SLO:** lưu lượng, p95/p99, uptime, RTO/RPO, khả năng giảm tải hoặc failover.
- **Hạ tầng:** Linux Engine standalone, Docker Desktop/WSL 2, remote daemon, rootless Engine hay Swarm; các trường có được backend hỗ trợ?
- **Quyền thao tác:** ai có thể sửa Compose/Dockerfile, gọi Docker API, đọc volumes, xem logs và cấp secrets?
- **Nguồn sự thật:** YAML trong Git, lệnh CLI đã thực thi, image digest và container hiện tại có trùng nhau không?

Một container ghi dữ liệu vào volume có yêu cầu khác image stateless. Một exporter cần truy cập host metrics có thể cần quyền bổ sung, nhưng **quyền ngoại lệ phải được giải thích và bù trừ**, không sao chép sang mọi container khác.

### Ba câu hỏi không được bỏ qua

1. **Nếu ứng dụng bị chiếm quyền**, kẻ tấn công có thể đọc/ghi đến đâu?
2. **Nếu tiến trình bị lỗi hoặc dùng cạn tài nguyên**, nó ảnh hưởng host và các services khác đến mức nào?
3. **Nếu phải triển khai lại, đổi cấu hình hoặc khôi phục**, hệ thống có đủ health evidence, dữ liệu, logs và rollback path không?

## 2. Ba trục đánh giá và cách chấm

| Trục | Mục tiêu | Nhóm kiểm soát |
| --- | --- | --- |
| **Quyền & bảo mật** | Giảm quyền thực thi và vùng ảnh hưởng khi app bị xâm nhập | UID/GID, capabilities, namespaces, read-only rootfs, mounts, ports, secrets, image trust |
| **Tài nguyên & cô lập** | Workload không chiếm/đánh sập tài nguyên dùng chung; có headroom phù hợp | CPU, RAM/swap, PIDs, ulimits, disk, log quotas, backend/VM ceiling |
| **Khả năng vận hành** | Phát hiện lỗi, xử lý vòng đời, chẩn đoán, cập nhật và rollback dự đoán được | healthchecks, startup, PID 1, signals, logs, restart, deployment evidence, volumes/backup |

Chúng bổ trợ nhau nhưng không thay nhau: `read_only: true` không thay memory limit; `mem_limit` không thay healthcheck; healthcheck không khóa Docker socket.

### Mẫu mức độ phát hiện

| Mức | Ý nghĩa gợi ý | Ví dụ |
| --- | --- | --- |
| **Critical** | Khả năng xâm nhập/thiệt hại rất lớn trong bối cảnh này; cần xử lý trước khi triển khai | API không tin cậy mount `/var/run/docker.sock` writable trên host có quyền cao |
| **High** | Tác động đáng kể tới an toàn hoặc tính sẵn sàng; có thể là release blocker | Container public-facing bật `privileged` không có lý do, secrets hard-coded |
| **Medium** | Rủi ro đáng xử lý theo lịch, phụ thuộc điều kiện vận hành | Không giới hạn log size trên host đĩa nhỏ, chưa có memory limit cho app biến động |
| **Low** | Thiếu nhất quán hoặc cải tiến nên làm | OCI labels truy vết chưa đầy đủ ở lab |
| **Conditional/Not applicable** | Cần làm rõ workload hoặc có kiểm soát khác thay thế | `read_only` không áp dụng nguyên trạng cho DB ghi vào rootfs vì cần thiết kế mount trước |

Mức độ không phải điểm CVSS cố định. Nó phụ thuộc exposure, quyền host, loại dữ liệu và biện pháp bảo vệ sẵn có. **Đừng chấm “Critical” cho mọi giá trị không đúng checklist**; phải ghi tác động và điều kiện khai thác.

### Tiêu chí chấp nhận

Một phát hiện được đóng khi đã có đủ:

- Bằng chứng của vấn đề **trước sửa**.
- Thay đổi có rationale, owner và impact dự kiến.
- Bằng chứng **sau sửa** từ config đã resolve **và** runtime.
- Test chức năng, health, hiệu năng và đường rollback phù hợp.
- Ngoại lệ/rủi ro còn lại nếu không thể sửa triệt để.

## 3. Sơ đồ phạm vi đánh giá: YAML không phải trạng thái thực

```mermaid
flowchart TD
    G["Git: Dockerfile / Compose / CI policy"] --> C["docker compose config: resolved model"]
    C --> D["docker compose up / Engine API"]
    D --> R["Runtime container HostConfig + State"]
    R --> O["Ứng dụng: health / logs / metrics / dữ liệu"]
    I["Registry: image tag/digest / base layers"] --> D
    S["Host/VM: cgroups / kernel / storage / network"] --> R
    T["External DB / secrets / identity"] <--> R
    O --> A["Bằng chứng nghiệm thu & rollback"]
```

Bộ ba thường bị nhầm:

- **Khai báo:** tệp Compose đặt `mem_limit: 256m`.
- **Resolved config:** `docker compose config` cho biết tệp đang áp dụng biến môi trường/profile/override nào.
- **Actual runtime:** `docker inspect` cho thấy `HostConfig.Memory` thực, container image ID, network/mount và state của container **đang chạy**.

Nếu chỉ sửa YAML nhưng không recreate container, runtime có thể **chưa dùng thiết lập mới**. `docker compose restart` không tự cập nhật mọi thuộc tính cấu hình image, limit, user hoặc mounts.

## 4. Snapshot read-only trước khi sửa

Trước khi tác động production, xác định CLI đang kết nối đến đâu:

```bash
docker context show
docker context ls
docker version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} cpus={{.NCPU}} mem={{.MemTotal}}'
docker compose version
```

Trong thư mục Compose được cấp quyền:

```bash
docker compose ls
docker compose config --services
docker compose config --images
docker compose ps --all
```

Với **container ID chính xác**:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image={{.Image}} user={{.Config.User}} state={{.State.Status}}'

docker inspect CONTAINER_ID \
  --format 'privileged={{.HostConfig.Privileged}} rootfs_ro={{.HostConfig.ReadonlyRootfs}}'

docker inspect CONTAINER_ID \
  --format 'caps_add={{json .HostConfig.CapAdd}} caps_drop={{json .HostConfig.CapDrop}} secopts={{json .HostConfig.SecurityOpt}}'

docker inspect CONTAINER_ID \
  --format 'limits mem={{.HostConfig.Memory}} cpus_nano={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'

docker inspect CONTAINER_ID \
  --format 'ports={{json .NetworkSettings.Ports}} mounts={{json .Mounts}}'

docker inspect CONTAINER_ID \
  --format 'restart={{json .HostConfig.RestartPolicy}} log={{json .HostConfig.LogConfig}}'
```

Các lệnh này chủ yếu **đọc metadata**. Kết quả tùy Engine/version; một giá trị `null` ở `CapDrop` không đồng nghĩa container đã drop mọi capabilities. Khi chạy trên Docker Desktop hoặc remote Engine, một số thông tin host/cgroups thuộc Linux VM/daemon host chứ không phải laptop CLI.

### Bảo vệ dữ liệu nhạy cảm khi lưu evidence

`docker inspect` đầy đủ hoặc `docker compose config` có thể chứa environment variables, paths, internal topology hoặc credentials. Chỉ trích đúng fields cần audit và **không đăng toàn bộ output chưa redact** lên issue công khai.

## 5. Case study: một cấu hình có nhiều lỗ hổng

Dưới đây là **đoạn YAML giả lập để phân tích, tuyệt đối không chạy** trên bất kỳ daemon nào:

```yaml
# CHỈ ĐỌC ĐỂ ĐÁNH GIÁ; CẤU HÌNH CỐ Ý NGUY HIỂM.
services:
  api:
    image: example.invalid/team/api:latest
    user: "0:0"
    privileged: true
    pid: host
    network_mode: host
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./:/app:rw
    environment:
      DEBUG: "true"
      APP_PASSWORD: "FAKE_EXAMPLE_NOT_A_SECRET"
    restart: always
    logging:
      driver: json-file
```

Không có giả định rằng image `example.invalid` tồn tại; đây là đối tượng review lý thuyết. Không gắn nó vào CI test thật để “xem có chạy được” vì `privileged` và Docker socket mount có thể tạo quyền host rất lớn.

### Những vấn đề ban đầu

| Dấu hiệu | Nhóm | Nguy cơ |
| --- | --- | --- |
| `image: ...:latest` | Supply chain | Tag có thể trôi; khó chứng minh đúng artifact/rollback |
| `user: "0:0"` | Quyền | App chạy UID 0 trong container khi không cần |
| `privileged: true` | Quyền | Mở rộng rất mạnh capabilities/devices/LSM restrictions |
| `pid: host` | Namespaces | Cho workload nhìn thấy PID namespace host, giảm cô lập |
| `network_mode: host` | Network | Dùng network stack host, không còn cách ly port như bridge |
| Docker socket mount | Host control | Workload có thể gọi Docker API với quyền daemon; thường là quyền rất lớn |
| Bind mount `./:/app:rw` | Filesystem | App có thể thay đổi source tree host; path tương đối theo Compose context |
| `APP_PASSWORD` trong YAML/env | Secrets | Secret thật nếu viết kiểu này có thể lộ trong Git/Config/inspect |
| Không CPU/memory/PID limits | Tài nguyên | Độ rộng tác động lớn khi app bị leak/bão request |
| `restart: always` không healthcheck | Vận hành | Crash loop có thể lặp; treo HTTP nhưng process còn sống không được phát hiện |
| Không có log quota | Storage | Logs tăng lâu ngày có thể làm đầy disk nếu backend không có rotation |
| Không có lifecycle/backup evidence | Vận hành | Không biết khả năng khởi phục khi image/config/data đổi |

Không suy rằng sửa hết bằng cách thêm cờ bất kỳ. Đầu tiên phải xác minh **app cần ghi path nào, listener port nào, capabilities nào, CPU/memory peak ra sao**.

## 6. Bảng phát hiện: từ cấu hình xấu tới yêu cầu sửa có kiểm chứng

| ID | Mức tham khảo | Phát hiện | Biện pháp đề xuất | Bằng chứng nghiệm thu |
| --- | --- | --- | --- | --- |
| F-01 | Critical | Docker socket writable trong public-facing app | Bỏ mount; dùng API service trung gian có scope rõ nếu thật sự cần | `inspect .Mounts` không còn socket |
| F-02 | High | `privileged: true` | Bỏ; chỉ thêm capability/device cụ thể khi có justification | `HostConfig.Privileged=false`, smoke test pass |
| F-03 | High | App chạy root | Chạy UID/GID không đặc quyền, sửa sở hữu path ghi | `Config.User`, runtime `id`, write tests |
| F-04 | High/Medium | `pid: host` và host network | Dùng namespaces mặc định; publish đúng cổng/interface | `PidMode`, `NetworkMode`, port mapping |
| F-05 | High | Password trong YAML | Secret manager/runtime secret, không commit plaintext | Không có value trong Git/config/image; auth tests |
| F-06 | Medium | Source bind mount RW | Bỏ mount production; chỉ mount dữ liệu có mục đích, dùng `:ro` nếu đọc | Mounts/permissions actual |
| F-07 | Medium | Không memory/CPU/PID budget | Đặt limits dựa trên đo peak, kiểm tra OOM/throttle | `HostConfig` + load test/SLO |
| F-08 | Medium | Thiếu healthcheck | Probe app phù hợp, bounded timeout, observe status | `State.Health.Status` và HTTP tests |
| F-09 | Medium | Không giới hạn logs | `local` hoặc `json-file` có rotation; gom logs tập trung | LogConfig và dung lượng theo thời gian |
| F-10 | Medium | Tag mutable | Pin release digest, verify registry/signature và metadata | Image digest/release manifest |
| F-11 | Conditional | Restart policy không kiểm soát | Chọn `on-failure`/`unless-stopped` theo loại workload | RestartCount, exit status, runbook |
| F-12 | Conditional | Không có rollback/data plan | Ghi image/config/data compatibility và thủ tục phục hồi | Tập rollback/restore ở staging |

Mức ở đây là **giả định API production có thể nhận dữ liệu không tin cậy**. Với container sandbox dùng một lần, một số ưu tiên khác; vẫn không hợp lý khi vô cớ trao Docker socket hoặc `privileged`.

## 7. Quyền: `USER`, Compose `user` và UID/GID

Dockerfile có thể khai báo:

```dockerfile
USER 10001:10001
```

Compose có thể override:

```yaml
services:
  api:
    user: "10001:10001"
```

Kiểm tra runtime:

```bash
docker inspect CONTAINER_ID --format '{{.Config.User}}'
docker exec CONTAINER_ID id
```

**Điều cần hiểu:**

- Chạy không phải root giảm quyền trong container và nhiều rủi ro ghi file/khai thác ứng dụng.
- UID 10001 bên trong container **không tự động đồng nghĩa** user với UID ấy có cùng quyền/identity trên host ở mọi mô hình user namespace.
- Docker Engine chạy rootless, `userns-remap` và “process trong container chạy non-root” là các cơ chế **khác nhau**.
- Với bind mount/volume, UID/GID và permissions của path cần được thiết kế để app ghi **đúng nơi**, không dùng `chmod -R 777` như đường tắt.
- Một app cần bind port 80 hoặc truy cập device đặc biệt có thể cần điều chỉnh port/capability; không vì thế mà toàn service phải chạy root.

### Khi chặn root làm app không chạy

Đừng bỏ `USER` ngay. Kiểm tra file ownership, application startup scripts, port, cache directory, certificate stores và volume permissions. Ví dụ web server có thể chuyển từ port 80 sang 8080 bên trong container rồi publish host port 80 qua proxy có kiểm soát.

**Bằng chứng tốt:** UID/GID thực, danh sách writable paths, smoke test nghiệp vụ và không có volume bị ghi nhầm.

## 8. `privileged` và Linux capabilities: bỏ quyền rộng, thêm đúng quyền thiếu

Linux capabilities chia các đặc quyền của UID 0 thành từng khả năng. Docker thường cung cấp một tập capabilities mặc định; các cờ:

```yaml
cap_drop:
  - ALL
cap_add:
  - NET_BIND_SERVICE
```

cho phép giảm toàn bộ rồi cấp lại capability cụ thể (nếu workload thật cần). Nhưng **không phải container nào cũng cần `NET_BIND_SERVICE`**: API nghe port 8080 thường không cần capability bind cổng thấp.

### Những quyền cần tránh tùy tiện

| Cơ chế | Rủi ro điển hình | Khi nào mới cân nhắc |
| --- | --- | --- |
| `privileged: true` | Rộng hơn việc add một capability; thay đổi nhiều lớp isolation | Trường hợp hạ tầng đặc biệt đã đánh giá sâu |
| `CAP_SYS_ADMIN` | Capability rất rộng, nhạy cảm với host/kernel | Thiết kế riêng có justification, không cho app thường |
| `CAP_NET_ADMIN` | Chỉnh network config/routes/firewall trong namespace | Công cụ vận hành mạng đã kiểm soát |
| `CAP_SYS_PTRACE` | Truy cập/debug processes | Profiler/debug container có scope đặc biệt |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số filesystem DAC checks | Không dùng để “sửa” path permissions sai |
| `NET_BIND_SERVICE` | Bind privileged ports trong điều kiện phù hợp | App cần cổng thấp, xem port mapping thay thế |
| `cap_drop: [ALL]` | Chặn capabilities không cần | Tốt cho app đơn giản, nhưng phải kiểm thử chức năng |

Kiểm tra cấu hình thực:

```bash
docker inspect CONTAINER_ID \
  --format 'privileged={{.HostConfig.Privileged}} add={{json .HostConfig.CapAdd}} drop={{json .HostConfig.CapDrop}}'
```

**Không kết luận `cap_drop: [ALL]` là chống mọi escape**: kernel vulnerabilities, host volumes, Docker API, runtime/LSM config, supply-chain còn những rủi ro riêng.

## 9. `no-new-privileges`, seccomp, AppArmor/SELinux và namespaces

Ví dụ cấu hình Compose:

```yaml
security_opt:
  - no-new-privileges:true
```

Tùy Engine/kernel, `no-new-privileges` ngăn process giành thêm privileges qua một số cơ chế như setuid/setgid exec và file capabilities. Đây là một lớp phòng vệ; nó **không thay** việc chạy non-root, giảm capabilities hoặc hạn chế mounts.

### Lớp phòng vệ OS

- **seccomp**: lọc syscalls theo profile; Docker thường có default seccomp profile phù hợp platform. Đừng set `seccomp=unconfined` để xử lý lỗi tạm thời.
- **AppArmor** (một số Linux distributions): profile Mandatory Access Control; không tự có trên mọi host.
- **SELinux** (một số distributions): label/type enforcement; bind mounts có thể cần labeling đúng theo host policy.
- **Namespaces**: PID, network, mount, IPC, user; cho mỗi container một góc nhìn OS có phạm vi.
- **Rootless Docker / userns-remap**: thay đổi mapping/đặc quyền daemon/containers; không tự suy từ `user: "10001"`.
- **Device mappings**: cấp thiết bị cụ thể theo nhu cầu và policy, thay vì mở toàn bộ host devices.

### Một số cờ đỏ

```yaml
# Ví dụ cần đánh giá kỹ trước khi dùng:
security_opt:
  - seccomp=unconfined
pid: host
network_mode: host
ipc: host
privileged: true
```

Mỗi dòng giảm một phần isolation hoặc mở quyền; **không triển khai chung một cách máy móc**. Trong một số tool hệ thống đặc biệt, có thể cần ngoại lệ nhưng phải ghi reason, compensating controls, ownership và thời hạn.

## 10. Docker socket và host mounts: một cửa ngõ đặc biệt nguy hiểm

`/var/run/docker.sock` là Unix socket của Docker Engine API trên nhiều Linux Engine installations. Ai có thể gọi API với quyền daemon có thể tạo containers, mount host files, thao tác image/volumes, networks và nhiều hoạt động quyền cao.

```yaml
# ANTI-PATTERN cho ứng dụng web:
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

**Ngay cả mount socket `:ro` không nhất thiết biến Docker API thành chỉ đọc**: Unix socket vẫn có thể được client dùng để gửi API requests. Cách tốt nhất đối với application container là **không mount socket**.

Nếu tooling CI/management thực sự cần Docker API:

- Cấp quyền qua một thành phần trung gian với authentication/authorization chi tiết.
- Tách khỏi public-facing workloads và secret-bearing applications.
- Sử dụng daemon/runner cô lập với scope tối thiểu.
- Ghi audit actions và bảo vệ credentials/transport.
- Đánh giá biến thể rootless, remote builder hoặc job platform thích hợp.

Một bind mount đường dẫn host khác như `/:/host` hay `/etc:/host-etc` cũng làm rộng vùng ảnh hưởng; đánh giá cả **source, target, mode read-only, propagation và ownership**.

## 11. Filesystem: `read_only` khác volume, bind mount và `tmpfs`

Ví dụ:

```yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,noexec,size=32m
```

`read_only: true` làm filesystem root của container không cho ghi theo cách thông thường, nhưng **không tự biến mọi volume/bind mount thành read-only**. Một mount RW trên `/data` vẫn cho ghi nếu permissions/driver cho phép.

| Đối tượng | Dùng làm gì | Điều phải đánh giá |
| --- | --- | --- |
| Image layers | Code/binaries/config bất biến | Không chứa secret hoặc data viết runtime |
| Writable rootfs layer | Dữ liệu tạm nếu không `read_only` | Dễ phát sinh logs/cache ẩn, mất khi recreate |
| Named volume | Dữ liệu bền hơn vòng đời container | Driver, permissions, backup, encryption, quota |
| Bind mount | Host source/config/dữ liệu cụ thể | Path host, RW/RO, propagation, SELinux, file sharing |
| Tmpfs | Tệp tạm nhạy cảm/ephemeral | RAM budget, kích thước, mode, mất khi restart |
| External DB/object store | Dữ liệu tách khỏi container | Credentials, network, RPO/RTO, consistency |

### Khi app cần ghi

- `/tmp`, cache, PID/socket files có thể chuyển sang bounded tmpfs nếu phù hợp.
- Uploads/database cần volume hoặc external storage với backup và quyền ghi thích hợp.
- Configuration/tls certificate files có thể mount read-only.
- Logs ứng dụng nên ghi stdout/stderr hoặc external log backend thay vì ghi không giới hạn trong container root.
- `read_only` cộng tmpfs có thể làm **một số scripts/package managers không chạy** nếu chúng mặc định ghi path khác. Phải sửa đường ghi có mục đích, không tắt `read_only` ngay.

**Tmpfs dùng RAM**, không phải “đĩa vô hạn miễn phí”; làm đầy tmpfs vẫn có thể ảnh hưởng memory cgroup/host pressure.

## 12. Network và cổng: cấu hình publish phải phục vụ đúng đối tượng

Một dòng Compose:

```yaml
ports:
  - "8080:8080"
```

thường publish host port 8080 trên mọi interface phù hợp theo cấu hình Docker/daemon, có thể mở đường truy cập từ ngoài host nếu firewall/routing cho phép.

Đối với app chỉ cần truy cập cục bộ trong lab:

```yaml
ports:
  - "127.0.0.1:18085:8080"
```

Ý nghĩa:

- Host chỉ bind IPv4 loopback `127.0.0.1`, tránh công bố cổng trên tất cả interface.
- 18085 là host port, 8080 là container port.
- Container app vẫn phải listen trên `0.0.0.0:8080` **bên trong container** để published port chuyển tới được; nếu chỉ listen `127.0.0.1` trong namespace của container, published port có thể không truy cập được.
- Docker Desktop/Windows firewall, remote daemon hoặc các backend có ngoại lệ topology riêng; không tự xem loopback mapping là security boundary tuyệt đối nếu có proxy/phần mềm khác publish lại.

### Không nhầm `EXPOSE` với `ports`

`EXPOSE 8080` trong Dockerfile là metadata chỉ ra container dự kiến listen 8080. Nó **không tự publish** host port. Compose `expose` cũng khác `ports`.

### Đánh giá internal communication

- Nếu hai services trong cùng Compose network có Docker DNS, thường gọi bằng **service name và container port**, không cần publish DB/cache ra host.
- Không dùng `network_mode: host` chỉ để “sửa” nhầm `localhost` trong container.
- Kiểm tra outbound egress nếu workload xử lý dữ liệu nhạy cảm, nhất là khi kéo dependencies.
- Docker bridge không thay thế firewall/ACL ứng dụng; network segmentation cần được thiết kế.

## 13. Image provenance, secrets và CI/CD thuộc phạm vi audit

Một Compose file có quyền tốt nhưng dùng image không kiểm chứng hoặc đã cài token trong image layer vẫn không phải “an toàn”.

### Kiểm tra image

- Image đến từ registry/trust domain nào? Có owner, SBOM/vulnerability scan không?
- Trong production có pin **fully qualified image reference theo digest** để chống tag drift không?
- Dockerfile có dùng BuildKit `RUN --mount=type=secret` thay vì `ARG TOKEN`/`ENV PASSWORD` không?
- Image có chạy non-root mặc định, có test trên platform thực và digest thực chưa?
- Build context có `.dockerignore` loại credential/source artifacts không?
- CI đã verify signatures/provenance theo policy chưa? Có release/rollback manifest không?

### Tách build-time và runtime secrets

```text
Build-time token -> CI secret store -> BuildKit secret mount -> dependency fetch
                          |                   |
                   không in giá trị       không copy vào image

Runtime credential -> secrets manager / Swarm secret / mount được bảo vệ
                          |
                   app đọc khi chạy; rotate/audit riêng
```

Compose environment variables có thể chứa giá trị nhạy cảm ở `docker inspect .Config.Env`; `env_file` chỉ là cách nạp giá trị, **không tự biến chúng thành cơ chế secrets an toàn**. Sử dụng secrets/identity mechanism phù hợp, giới hạn quyền file/volume/secret store và không đưa credential vào repo.

### Phân biệt lab và production

Lab ở phần sau dùng base tag `python:3.12-alpine` cho tiện thử; ở production cần chọn digest đã được xác minh, ghi platform và scan/patch theo chính sách. Không đưa digest giả vào Compose vì sẽ làm bài thực hành không chạy.

## 14. CPU: quota, shares/weight và nhu cầu thực

Ứng dụng chạy tốt ở idle có thể bị CPU saturation khi tăng concurrency. Tuy nhiên, không nên đặt `cpus: 0.1` chỉ vì muốn “tiết kiệm” hoặc tăng `cpus` vô hạn để giải quyết request timeout do database.

| Cơ chế | Mục tiêu | Lưu ý |
| --- | --- | --- |
| `cpus: 0.50` / Docker `--cpus=0.5` | Giới hạn CPU time trung bình gần 0,5 logical CPU | Có thể khiến app bị CFS throttling và p95/p99 tăng |
| `cpu_shares` / weight | Phân chia tỷ trọng tương đối khi CPU tranh chấp | Không phải hard limit lúc host rảnh |
| `cpuset` | Giới hạn số CPU IDs có thể chạy | Ảnh hưởng đến scheduling/affinity, không thay quota |
| CPU reservations ở scheduler (Swarm) | Dành ngân sách để xét placement | Không phải guarantee về latency hoặc CPU vật lý độc quyền |
| VM vCPU budget | Tổng CPU mà Docker Desktop/remote VM nhìn thấy | Container không vượt ceiling host/VM chỉ vì cấu hình lớn |

### Quan sát ban đầu

```bash
docker stats --no-stream CONTAINER_ID
docker inspect CONTAINER_ID \
  --format 'nano_cpus={{.HostConfig.NanoCpus}} quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}}'
```

Trên Linux cgroup v2, khi có quyền truy cập:

```bash
docker exec CONTAINER_ID cat /sys/fs/cgroup/cpu.max
docker exec CONTAINER_ID cat /sys/fs/cgroup/cpu.stat
```

`cpu.stat` có thể gồm `nr_throttled`, `throttled_usec`; **cần lấy delta cùng cửa sổ tải**, không diễn giải số tích lũy như tần suất tức thời.

### Tiêu chí review CPU

- Có baseline p95/p99, throughput và CPU trước khi đặt limit?
- Ứng dụng single-thread hay multi-thread? Có JIT/GC/background jobs?
- Có headroom cho burst hợp lý mà không giành quá nhiều tài nguyên khác?
- Host/VM có đủ CPU; `docker info .NCPU` có phản ánh VM chứ không phải CPU laptop?
- Limit có được verify bằng runtime inspect và load test tương đương?
- Nếu p99 xấu đi do throttling, có kế hoạch điều chỉnh hoặc giới hạn concurrency?

**Không dùng CPU% một mình làm bằng chứng thiếu/thừa capacity.** Container có CPU% quanh 50% vẫn có thể bị throttle mạnh khi quota 0,5 CPU.

## 15. Memory: hard limit, working set, GC và OOM

Docker `mem_limit`/`--memory` giới hạn mức dùng memory của container theo cơ chế Linux cgroup/backend; hành vi chi tiết phụ thuộc kernel, cgroup version và cấu hình swap.

Ví dụ:

```yaml
services:
  api:
    mem_limit: 256m
```

### Phải kiểm tra những gì?

- **Peak memory** trong tải thật, không chỉ RSS lúc idle.
- Runtime heap/GC, native allocations, thread stacks và caches.
- Có memory leak hoặc unbounded queue không?
- Có memory reservation/limit phù hợp để không overcommit host?
- Nếu có swap: memory+swap budget, disk pressure và tail latency.
- Docker Desktop/WSL VM RAM ceiling, page cache và workload khác.
- OOMKilled status, restart count và error rate khi tải vượt giới hạn.

Lệnh read-only:

```bash
docker inspect CONTAINER_ID \
  --format 'mem={{.HostConfig.Memory}} memswap={{.HostConfig.MemorySwap}} oom={{.State.OOMKilled}}'

docker stats --no-stream CONTAINER_ID
```

Với cgroup v2 và quyền đọc:

```bash
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.current
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.max
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.events
```

`OOMKilled=false` không chứng minh ứng dụng không chịu memory pressure: GC/reclaim/swap có thể gây chậm trước khi OOM. Ngược lại, một giới hạn quá thấp có thể biến app khỏe thành crash loop.

### Tiêu chí lựa chọn limit

Một memory limit tốt phải dựa trên **working set và burst** đã quan sát trong workload đại diện, cộng headroom phù hợp, trong khi vẫn bảo vệ host. Không chọn con số chỉ vì “256 MiB trông an toàn”. Lab sau dùng 256 MiB cho Python server rất nhỏ, nhưng không thể áp dụng nguyên xi cho Java microservice hoặc database.

## 16. PIDs, process/thread count và `ulimits`

Một ứng dụng có thể bị mất kiểm soát dù CPU chưa đạt 100% và RAM chưa OOM: nó spawn process/thread không giới hạn hoặc mở quá nhiều file descriptors.

### PIDs limit

```yaml
services:
  api:
    pids_limit: 64
```

`pids_limit` theo cơ chế Linux pids cgroup thường tính **tasks** (gồm threads) thay vì chỉ đếm process ở cách hiểu phổ thông. Một Java service có vài chục threads có thể cần mức lớn hơn nhiều 64.

Quan sát:

```bash
docker inspect CONTAINER_ID \
  --format 'pids_limit={{.HostConfig.PidsLimit}}'
docker stats --no-stream CONTAINER_ID
```

Nếu đặt thấp, app có thể không tạo được threads/workers; phải kiểm thử concurrency và error logs.

### File descriptors và ulimits

```yaml
services:
  api:
    ulimits:
      nofile:
        soft: 1024
        hard: 2048
```

`nofile` giới hạn số file descriptors mà process có thể mở, bao gồm sockets. Đặt mức hợp lý theo connection concurrency và FD usage thực. **Tăng vô hạn** cũng không chữa connection leak.

### Vì sao pids limit và memory limit cần đi cùng?

Một app có hàng nghìn threads làm tăng memory stacks/CPU context switching. PIDs cap chặn bùng nổ quá mức, memory cap giới hạn working set; chúng giải quyết hai lớp rủi ro khác nhau.

## 17. Đĩa, writable layer, volume, I/O và quota chưa được bảo đảm

CPU/memory limits không tự hạn chế mọi loại dùng đĩa. Container có thể ghi:

- Log stdout/stderr vào logging driver.
- Cache/temp files trong writable root layer.
- Persistent data vào named volume.
- Host files vào bind mount.
- Data qua volume plugin/network storage.
- Image/BuildKit cache và các artifacts do build tạo.

```bash
docker system df -v
docker ps --size
docker volume ls
```

Những lệnh trên có scope/limitations riêng: `docker ps --size` thường nói về writable layer, **không bao gồm toàn bộ named volume**; `docker system df` không phải tổng mọi dữ liệu trên host. Trên Linux host, `df -h`/`df -i` giúp xem dung lượng và inode, nhưng Docker Desktop VM/remote daemon có topology riêng.

### Tình huống hết đĩa

- `ENOSPC` do filesystem đầy hoặc **inode exhausted**.
- `docker logs` quá lớn do log driver không rotation.
- Local volume database tăng vô hạn.
- Cache/image/build artifacts tích tụ.
- Writable layer tăng do ứng dụng ghi generated files vào rootfs.
- Host bind mount ở đĩa khác với root Docker.

### Quyết định review

- Logs có rotation/retention/off-host shipping không?
- Data volume có backup, encryption, quota/capacity alert không?
- App có ghi cần thiết vào rootfs hay có thể chuyển sang tmpfs/volume đúng mục đích?
- Storage backend đáp ứng IOPS/`fsync` latency khi peak không?
- Có giám sát host/VM disk space **và** inode?
- Cleanup/retention đã ghi rõ owner, không dựa vào `docker system prune -a` tùy tiện?

**Không mặc định `--storage-opt size` hoạt động trên mọi storage driver/platform**; quota filesystem cần kiểm tra tính tương thích driver và backing storage.

## 18. Logging: quan sát được nhưng không tự làm đầy host

Một workload không có log hữu ích khiến incident khó xử lý; workload log vô hạn có thể lấp đầy disk và làm chính hệ thống giám sát gặp sự cố.

Docker logging drivers khác nhau ở cách lưu, xoay vòng và truy xuất. Với local Docker Engine, `local` driver có cơ chế rotation; `json-file` cũng có thể cấu hình giới hạn file để tránh tăng không giới hạn.

Ví dụ:

```yaml
services:
  api:
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

**Kiểm tra:** 

```bash
docker inspect CONTAINER_ID \
  --format '{{json .HostConfig.LogConfig}}'

docker logs --tail 50 --timestamps CONTAINER_ID
```

`docker logs` thường dùng được với `local`/`json-file`, nhưng không phải mọi logging driver/trình thu thập external đều hỗ trợ cách truy xuất như nhau. **Application file logs** ghi vào `/app/logs` hoặc volume **không được rotation chỉ bởi Docker log driver**.

### Checklist logging

- Structured logs có timestamp, severity, request/trace ID nếu phù hợp?
- Logs có thông tin nhạy cảm không? Có redaction?
- Rotation/max-size/max-file có hiệu lực trên container mới không?
- Có central logging và alerting cho incident?
- Disk/quota monitoring có bao gồm backend thực không?
- Không log request body/secrets khi không được phép?
- Có cách truy logs khi container crash/recreate?

**Không thay log retention bằng cách xóa cả volume production.**

## 19. Healthcheck: `Up` không phải `healthy`

Docker Engine có thể thấy process còn chạy trong khi app không xử lý request. Một healthcheck định kỳ giúp phản ánh **một số dấu hiệu sức khỏe ứng dụng**.

Ví dụ:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -B
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).close()"
  interval: 10s
  timeout: 3s
  retries: 3
  start_period: 5s
```

Docker chạy probe **bên trong container**. Dùng Python standard library vì Python image ở lab có sẵn; không giả định image Alpine tối giản có `curl`/`wget`.

### Kiểm tra status

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}'
```

Có thể nhận các trạng thái `starting`, `healthy` hoặc `unhealthy` (khi đã cấu hình probe). Nếu không có healthcheck, inspect có thể không có `State.Health`.

### Healthcheck không đồng nghĩa readiness hoàn chỉnh

- **Liveness:** process có sống/khả năng tự phục hồi không?
- **Readiness:** service có sẵn sàng phục vụ traffic với dependencies cần thiết không?
- **Startup:** ứng dụng đã qua warmup/migration/initialization chưa?

Docker Engine native healthcheck là một mechanism, **không cung cấp ba probe API độc lập như một số orchestrators**. Cần chọn endpoint/semantics phù hợp topology: probe quá sâu phụ thuộc DB có thể đánh dấu nhiều replicas unhealthy trong lúc DB tạm chậm, nhưng probe quá nông chỉ check process/socket có thể bỏ qua lỗi nghiệp vụ.

### Probe phải có chi phí giới hạn

- Timeout ngắn hơn interval một cách hợp lý.
- Không quét toàn bộ DB hay tạo giao dịch ghi dữ liệu trong `/healthz`.
- Không yêu cầu secret/token mà probe phải log hoặc expose.
- Không tràn stdout/stderr của health command, không thực hiện lệnh có side effect.
- Có `start_period` khi app cần warmup; đừng đặt vô hạn để che lỗi.

**Quan trọng:** Docker Engine/Compose thông thường **không tự restart container chỉ vì health status chuyển `unhealthy`**. Restart policy chủ yếu xử lý process/container exit. Việc tự động thay thế unhealthy task phụ thuộc orchestrator và cấu hình riêng, không nên coi healthcheck tự chữa mọi lỗi.

## 20. Restart policy: hoạt động khi process exit, không thay root cause

Ví dụ Compose:

```yaml
services:
  api:
    restart: unless-stopped
```

Một số policies Docker Engine: `no`, `on-failure[:max-retries]`, `always`, `unless-stopped`. Việc restart sau exit còn có quy tắc về thời gian/container startup/daemon restart.

### Phân biệt theo workload

| Workload | Chính sách cân nhắc | Rủi ro khi chọn sai |
| --- | --- | --- |
| API long-running | `unless-stopped` hoặc theo orchestrator | Crash loop có thể che lỗi nếu không alert |
| One-shot migration/job | Không restart vô hạn; quản lý exit code ở job runner | Mỗi retry có thể chạy migration trùng |
| Queue worker idempotent | Restart có giám sát và backoff/poison-message handling | Lặp lại message gây side effect |
| Database | Phụ thuộc replication/storage/recovery policy | Restart không khắc phục corrupt state |
| Local dev app | `no`/`unless-stopped` tùy workflow | Tự chạy lại app khi người dùng muốn stop |

`restart: on-failure:3` hữu ích trong một số bối cảnh nhưng nếu app cần HA, ba lần retry rồi dừng có thể không hợp mục tiêu vận hành. Không có policy duy nhất tốt cho mọi dịch vụ.

Quan sát:

```bash
docker inspect CONTAINER_ID \
  --format 'restart={{json .HostConfig.RestartPolicy}} count={{.RestartCount}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
```

### Không restart để “tự sửa mọi lỗi”

Nếu process sống nhưng HTTP bị kẹt, `restart: always` không nhận biết tình trạng ấy chỉ từ process exit. Phải có health/metrics/alert và runbook quyết định khi nào restart/rollback, tránh che mất bằng chứng.

## 21. PID 1, signal handling và `stop_grace_period`

Khi container được stop, Docker gửi stop signal (thường SIGTERM) tới PID 1 rồi chờ grace period trước khi cưỡng bức dừng. Tiến trình chính không forward/handle signal phù hợp có thể khiến request đang chạy bị cắt ngang hoặc dữ liệu chưa flush.

Ví dụ:

```yaml
services:
  api:
    init: true
    stop_grace_period: 20s
```

`init: true` cung cấp init process nhỏ để **forward signals và reap zombie processes** theo cơ chế Engine. Nhưng nó **không tự khiến ứng dụng xử lý SIGTERM đúng**; app vẫn cần đóng listener, hoàn tất hoặc ngắt request có kiểm soát, flush state và exit.

### Shell-form vs exec-form

```dockerfile
# Exec-form: Python trực tiếp là process mục tiêu (khi không dùng init).
CMD ["python", "-B", "/app/app.py"]

# Shell-form: thường chạy qua /bin/sh -c, có thể ảnh hưởng signal forwarding.
CMD python -B /app/app.py
```

Với shell-form, một shell trung gian có thể giữ signal hoặc không `exec` child đúng; hãy dùng exec form hoặc script entrypoint dùng `exec` khi phù hợp.

### Khi bảo trì/recreate

- App có readiness fail sớm để LB ngừng cấp kết nối mới?
- Stop grace đủ cho request timeout/transaction flush nhưng không quá dài khiến rollout treo?
- PID 1 xử lý SIGTERM và SIGCHLD đúng?
- Có kiểm tra restart/recreate trong staging mà **không xóa volumes**?
- Logs/events ghi signal, exit code, OOM, health transitions?

Lab Python sau chỉ là HTTP demo đơn giản; nó **không thay thế** việc kiểm thử graceful shutdown của ứng dụng production có DB/queue.

## 22. Startup dependencies và service discovery

Một số Compose projects có database hoặc cache. `depends_on` chỉ giúp biểu đạt quan hệ khởi động; cách dùng đơn giản không chứng minh dependency **sẵn sàng phục vụ**.

Ví dụ khái niệm:

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
  db:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser"]
      interval: 5s
      timeout: 3s
      retries: 5
```

Đây **không phải project deploy được ngay**: database thiếu volumes, user credentials, backup, network/security và migration plan. `depends_on.condition: service_healthy` được Compose hỗ trợ theo version phù hợp để đợi dependency healthy **lúc khởi tạo**, nhưng không thay application retry/backoff, circuit breaker hoặc HA recovery nếu DB sau đó bị down.

Không mở `5432` ra Internet chỉ vì app trong Compose cần truy cập DB. Dùng **service name và container port** qua network chung.

## 23. Rủi ro đặc thù của volume, backup và quyền ghi dữ liệu

Một database container không thể bị đánh giá đủ chỉ với `user: 10001`, `mem_limit` và `healthcheck`. Phải xem:

- Named volume có thật sự tồn tại ở đúng Docker daemon/host không?
- UID/GID và permission tương thích với DB process?
- Backup có nhất quán giao dịch, mã hóa và restore test?
- Volume driver `local` có thể được chuyển node hoặc backup thế nào?
- Container writable layer có bị dùng nhầm cho database data?
- `read_only` có cho các path database thực sự cần ghi qua mount riêng không?
- Log/archive/WAL growth có làm hết disk/inode?
- Migration forward/backwards compatibility và RPO/RTO?
- Khi rollback image, schema/data vẫn tương thích chứ?

`docker volume inspect` cho biết driver/mountpoint/metadata, **không chứng minh volume đã có backup** và không tự kiểm chứng integrity.

### Lỗi khi đánh giá chỉ ở filesystem cuối

Một container có thể dùng rootfs read-only nhưng vẫn mount `/var/lib/app` read-write. Điều đó **có thể là thiết kế đúng** nếu path ấy phải ghi persistent data, có permission/backup/quota. Việc đề xuất “mọi mount phải read-only” sẽ khiến database không hoạt động; review cần phân loại dữ liệu theo **read-only config, ephemeral temp, persistent state**.

## 24. Compose local, Swarm và Docker Desktop: khác phạm vi enforcement

- `docker compose up` quản lý services trên một Engine endpoint, không biến project thành multi-node Swarm.
- Một số fields trong `deploy.resources` có semantics theo scheduler/Compose version; với local Compose, phải kiểm chứng fields thực sự được Engine áp dụng qua `docker inspect`.
- `docker stack deploy` dùng Swarm services và placement/update scheduling riêng; không có nghĩa mọi trường local Compose được hỗ trợ giống hệt.
- Docker Desktop/WSL chạy Linux containers trong VM/backend; CPU/memory VM ceiling có thể thấp hơn tài nguyên laptop vật lý.
- Rootless Engine/user namespaces/LSM profiles được hỗ trợ và thực thi khác theo platform; không thể chứng minh mọi defense từ Compose YAML.
- Docker CLI có thể trỏ remote context; `docker info` nói về daemon host chứ không nhất thiết máy đang gõ lệnh.

### Quy tắc đánh giá portable

1. Kiểm tra Compose/Engine/OS/backend versions.
2. Đọc resolved Compose model.
3. Đọc runtime `HostConfig`/`State` và host/kernel/cgroup evidence.
4. Chạy test nghiệp vụ/resource/health trên platform triển khai thực.
5. Ghi rõ những field **không được hỗ trợ/không có hiệu lực** thay vì chấm PASS theo YAML.

## 25. Thiết kế lab: review cấu hình rồi kiểm chứng runtime

Ta triển khai một HTTP server Python rất nhỏ để kiểm tra user/capabilities, rootfs read-only, tmpfs, CPU/RAM/PID limits, loopback port, healthcheck, logging và signal handling. **Không dùng ứng dụng thật hoặc credential thật.**

```mermaid
flowchart LR
    C["Host curl / browser"] -->|"127.0.0.1:18085"| P["Docker loopback port"]
    P --> S["Python HTTP 8080"]
    H["Docker healthcheck"] -->|"/healthz"| S
    M["docker inspect/stats/logs"] --> S
    T["/tmp bounded tmpfs"] --- S
    R["read-only rootfs"] --- S
    E["Docker Engine/VM cgroups"] --- S
```

### Điều kiện và phạm vi

- Chỉ chạy trên **Docker Engine sandbox** mà bạn được phép tạo image/container/network; tuyệt đối không dùng production daemon để thí nghiệm.
- Linux containers, Docker Compose V2, CLI và quyền pull `python:3.12-alpine` nếu chưa cache.
- Có 256 MiB memory budget, ít dung lượng image và cổng loopback `18085` còn trống. Nếu bị chiếm, chọn một host port khác và sửa nhất quán mọi phép thử.
- Chưa có Compose project `e2e-audit-015`, image `local/e2e-audit-015:reviewed` hoặc resource mang `training.scope=e2e-audit-015` của người khác. Nếu trùng, đổi namespace của lab; **không overwrite/xóa tài nguyên cũ**.
- Tạo các file thực hành trong một **thư mục mới** không chứa source/data production.
- Các block lệnh dùng Bash Linux/macOS/WSL; PowerShell cần đổi cú pháp gán biến/quote nếu khác.
- Không publish host port ra `0.0.0.0`, không mount Docker socket, không dùng `--privileged`/host networking.

Nếu Docker context trỏ **remote daemon**, `127.0.0.1` trong port publish là loopback **daemon host**, không chắc laptop CLI truy cập được. Hãy dùng local sandbox để thử HTTP hoặc thiết kế phép đo hợp pháp ở đúng máy; không mở public port như đường tắt.

## 26. Lab preflight: xác nhận đúng daemon và chưa va chạm

```bash
docker context show
docker version
docker compose version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} cpus={{.NCPU}} mem={{.MemTotal}}'

docker compose ls
docker ps -a --filter 'label=training.scope=e2e-audit-015'
docker image inspect local/e2e-audit-015:reviewed
```

`docker image inspect` trả `No such image` là bình thường khi tag chưa tồn tại. Nếu đã có, **không build đè**; chọn tên khác.

Từ một thư mục sandbox an toàn:

```bash
mkdir e2e-container-audit-015
cd e2e-container-audit-015
pwd
```

Nếu `mkdir` báo đã tồn tại, đặt tên khác thay vì xóa thư mục. Ba file cần tạo bằng editor là `app.py`, `Dockerfile` và `compose.yaml`.

## 27. File `app.py`: một endpoint để kiểm chứng health

Tạo file `app.py` trong thư mục lab:

```python
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, body = 200, b"healthy\n"
        elif self.path == "/":
            status, body = 200, b"docker-review-lab-ok\n"
        else:
            status, body = 404, b"not-found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Không ghi URL/query/body có thể nhạy cảm vào log.
        print("http_request_finished", flush=True)


server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)


def shutdown_handler(signum, frame):
    # shutdown() cần gọi từ thread KHÁC thread serve_forever().
    print("shutdown_requested", flush=True)
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, shutdown_handler)

try:
    print("serving_on_8080", flush=True)
    server.serve_forever(poll_interval=0.2)
finally:
    server.server_close()
    print("server_stopped", flush=True)
```

Giải thích:

- HTTP server listen `0.0.0.0:8080` **bên trong container**; host port sẽ forward vào.
- `/healthz` trả 200 khi server thực sự xử lý request.
- `/` trả body cố định để smoke test.
- `log_message` tránh đưa dữ liệu HTTP/query vào log.
- SIGTERM kích hoạt shutdown có trật tự qua thread khác để tránh deadlock trong `HTTPServer.shutdown()`.
- Không có database, user input storage hoặc network egress cần cho ứng dụng.
- Đây là **demo**, không thay web server production với TLS/auth, backpressure và graceful request draining đầy đủ.

## 28. File `Dockerfile`: process không chạy root

Tạo file `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

LABEL training.scope="e2e-audit-015"
LABEL org.opencontainers.image.description="Docker configuration audit lab"

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080

CMD ["python", "-B", "/app/app.py"]
```

Những thiết kế có chủ đích:

- Python standard library, không `pip install` dependencies hay build-time token.
- `USER 10001:10001` và `COPY --chown` làm app không cần chạy root.
- `-B`/`PYTHONDONTWRITEBYTECODE` tránh ghi bytecode cache.
- Exec-form CMD để hạn chế shell trung gian.
- `EXPOSE` chỉ metadata, không tự publish host port.
- Không dùng writable host mounts hay packages quản trị không cần thiết.

**Production khác lab:** base tag `python:3.12-alpine` có thể cập nhật; nên pin digest đã verify và scan image/SBOM/provenance. Không bịa digest 64 ký tự vào bài lab.

## 29. File `compose.yaml`: cấu hình review mục tiêu

Tạo file `compose.yaml`:

```yaml
name: e2e-audit-015

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: local/e2e-audit-015:reviewed

    labels:
      training.scope: "e2e-audit-015"

    ports:
      - "127.0.0.1:18085:8080"

    user: "10001:10001"
    privileged: false
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

    tmpfs:
      - /tmp:rw,nosuid,noexec,size=32m

    init: true
    cpus: 0.50
    mem_limit: 256m
    pids_limit: 64
    ulimits:
      nofile:
        soft: 1024
        hard: 2048

    restart: unless-stopped
    stop_grace_period: 15s

    healthcheck:
      test:
        - CMD
        - python
        - -B
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).close()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

### Đánh giá những gì từ cấu hình này?

| Biện pháp | Mục đích | Tradeoff / điều kiện |
| --- | --- | --- |
| `user: 10001:10001` | App non-root | Paths cần ghi phải có quyền phù hợp |
| `privileged: false`, `cap_drop: ALL` | Giảm đặc quyền/kernel capabilities | Một số workloads cần capability cụ thể |
| `no-new-privileges` | Giảm privilege escalation qua exec | Không thay seccomp/LSM/identity |
| `read_only` | Chặn write vào rootfs | App phải ghi vào tmpfs/volume đúng nơi |
| `tmpfs /tmp` | Tệp tạm trong RAM, bounded | Tốn memory và bị xóa khi stop |
| `cpus: 0.50` | Giới hạn CPU chiếm dụng | Có thể gây throttling dưới tải |
| `mem_limit: 256m` | Bảo vệ RAM host | Có thể OOM nếu app lớn |
| `pids_limit: 64` | Chặn quá nhiều threads/processes | Không phù hợp mặc định cho mọi runtime |
| `ulimits.nofile` | Kiểm soát số FDs | Đặt thấp gây lỗi khi concurrency lớn |
| `init` và `stop_grace_period` | Forward signals/reap zombies, cho thời gian stop | App vẫn phải xử lý SIGTERM |
| `healthcheck` | Kiểm tra HTTP endpoint có timeout | Không phải orchestrator tự restart `unhealthy` |
| `logging.local` | Lưu/rotate stdout-stderr | Không giới hạn app file logs riêng |
| Host loopback port | Không publish trên mọi interface | Chỉ phù hợp lab/dev hoặc topology local |
| `restart: unless-stopped` | Chạy lại nếu process exit theo policy | Crash loop vẫn cần alert/điều tra |

**Không dùng bản Compose này như “profile chuẩn” cho mọi ứng dụng.** Đặc biệt `cpus: 0.50`/256 MiB là con số demo, `read_only`/`noexec` và PID/FD caps phải được kiểm thử trên workload thực. Production còn cần HTTPS/auth, secret management, backup, image digest, deployment observability và policy riêng.

## 30. Kiểm tra cú pháp, Compose model và phạm vi trước khi build

Sau khi tạo đủ `app.py`, `Dockerfile`, `compose.yaml` trong thư mục lab:

```bash
docker compose -f compose.yaml -p e2e-audit-015 config --quiet
docker compose -f compose.yaml -p e2e-audit-015 config --services
docker compose -f compose.yaml -p e2e-audit-015 config --images
```

`config --quiet` xác minh Compose model được parser chấp nhận nhưng **không khẳng định Docker Engine đã áp dụng các controls** hoặc app sẽ chạy. `config --images` cho thấy image refs sau khi model được resolve.

### Trước khi thay đổi tài nguyên

- Docker context là local sandbox đúng chủ đích.
- Image `local/e2e-audit-015:reviewed` và Compose project không thuộc người khác.
- Port 18085 không bị host service khác sử dụng. `docker ps` chỉ thấy ports của Docker containers, không phát hiện mọi process host đang bind.
- Build chỉ tải base image từ registry và không gửi secrets thật.
- Dữ liệu trong thư mục lab là dữ liệu được phép đưa vào image.
- Đã hiểu `docker compose config` có thể in resolved environment data/secret references; không đăng toàn bộ output chưa lọc trên hệ thống thật.

**Nếu config lỗi:** sửa YAML hoặc version mismatch dựa trên thông báo cụ thể, không bật `privileged`/host network để “chữa” parser.

## 31. Build và khởi chạy trong sandbox

```bash
docker compose -f compose.yaml -p e2e-audit-015 build web
docker compose -f compose.yaml -p e2e-audit-015 up -d web
docker compose -f compose.yaml -p e2e-audit-015 ps --all
```

Đây là lệnh **tạo image/container/network** trên daemon được chọn, không phải quan sát read-only. Nếu base image chưa cache, build sẽ pull từ registry. Không chạy trên daemon production.

### Quan sát quá trình start và health

```bash
docker compose -f compose.yaml -p e2e-audit-015 ps --all

docker compose -f compose.yaml -p e2e-audit-015 logs \
  --timestamps --tail 50 web
```

Trạng thái health có thể là `starting` ở đầu, sau đó `healthy` khi probe trả 200. Không xem `starting` ngay sau lệnh `up` là lỗi. Nếu `unhealthy`, dùng logs/config/container health history để tìm lý do.

### Khi chạy không thành công

| Dấu hiệu | Kiểm tra đầu tiên | Không nên làm |
| --- | --- | --- |
| Port already allocated | Process khác dùng 18085, Compose port binding | Mở tất cả interfaces tùy tiện |
| Image pull fail | Registry/DNS/proxy/CA/context | Tắt TLS verification |
| `Permission denied` khi đọc source | COPY ownership, UID/GID, path permissions | Chạy root/privileged ngay |
| `Read-only file system` | App cần ghi ở path nào; tmpfs/volume đã thiết kế? | Tắt read_only không điều tra |
| `unhealthy` | Health URL/timeout, app listening, Python errors | Bỏ healthcheck cho đẹp status |
| OOMKilled/Restarting | Memory working set, host RAM, memory limit | Tăng memory vô hạn trên host chung |
| PID/threads creation fail | PIDs cgroup/ulimits/worker concurrency | Bỏ mọi giới hạn trên production |
| Startup không nhận port | App listen address và host-port mapping | Chuyển sang host network để thử mù |

## 32. Test HTTP từ đúng phía host

Khi daemon local sandbox và cổng 18085 rảnh:

```bash
curl -fsS http://127.0.0.1:18085/
curl -fsS http://127.0.0.1:18085/healthz
```

Kỳ vọng:

```text
docker-review-lab-ok
healthy
```

Trên PowerShell khi không dùng Bash:

```powershell
(Invoke-WebRequest -Uri http://127.0.0.1:18085/healthz -UseBasicParsing).Content
```

`curl` có thể là alias của PowerShell cmdlet ở một số hệ thống Windows; dùng lệnh phù hợp với shell đang chạy.

Nếu response fail:

1. Xem `docker compose ps --all`, exit/status/health.
2. Đọc `docker compose logs --tail 50 web`, có `serving_on_8080` không?
3. Kiểm tra `docker compose port web 8080` với project được chọn.
4. Confirm app listen trên `0.0.0.0:8080` bên trong container.
5. Kiểm tra host firewall, Docker Desktop port forwarding hoặc remote context.
6. Đừng đổi ngay `ports` sang `0.0.0.0` để bỏ qua việc tìm nguyên nhân.

## 33. Runtime review: xác minh HostConfig thay vì tin YAML

Trong Bash:

```bash
CID="$(docker compose -f compose.yaml -p e2e-audit-015 ps -q web)"
test -n "$CID"
```

Sau đó dùng **container ID thực**:

```bash
docker inspect "$CID" \
  --format 'user={{.Config.User}} privileged={{.HostConfig.Privileged}} ro={{.HostConfig.ReadonlyRootfs}}'

docker inspect "$CID" \
  --format 'caps_add={{json .HostConfig.CapAdd}} caps_drop={{json .HostConfig.CapDrop}}'

docker inspect "$CID" \
  --format 'security_opt={{json .HostConfig.SecurityOpt}} init={{.HostConfig.Init}}'

docker inspect "$CID" \
  --format 'mem_bytes={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}} pids_limit={{.HostConfig.PidsLimit}}'

docker inspect "$CID" \
  --format 'restart={{json .HostConfig.RestartPolicy}} logs={{json .HostConfig.LogConfig}}'

docker inspect "$CID" \
  --format 'ports={{json .NetworkSettings.Ports}} mounts={{json .Mounts}} tmpfs={{json .HostConfig.Tmpfs}}'

docker inspect "$CID" \
  --format '{{if .State.Health}}health={{.State.Health.Status}}{{else}}health=not-configured{{end}}'
```

### Kỳ vọng theo cơ chế Engine hỗ trợ

- `user=10001:10001`, `privileged=false`, `ro=true`.
- `caps_drop` chứa `ALL`; `security_opt` chứa no-new-privileges, không có `seccomp=unconfined`.
- `mem_bytes` khoảng 268.435.456 bytes (256 MiB), `pids_limit=64`.
- `nano_cpus` hoặc CPU quota/period phản ánh gần 0,5 logical CPU tùy backend.
- `logs` thể hiện driver `local` và rotation options.
- `ports` có host IP `127.0.0.1`, không phải `0.0.0.0`.
- `tmpfs` có `/tmp` và options phù hợp.
- `health` chuyển sang `healthy` khi app/probe ổn định.
- `init` true nếu backend hỗ trợ `init: true`.

**Đừng đánh dấu PASS vì YAML có thuộc tính nhưng runtime không áp dụng.** Tên field/value null có thể khác theo Engine/version. Nếu backend không hỗ trợ một cơ chế, phải ghi `N/A` hoặc `FAIL` tùy yêu cầu và nêu căn cứ.

### Thông tin security của daemon

```bash
docker info --format '{{json .SecurityOptions}}'
```

Thông tin này cho thấy một số security mechanisms ở Engine/host. Nó **không tự chứng minh** seccomp/AppArmor/SELinux profile cụ thể đang phù hợp với mọi workloads; cần phối hợp cấu hình container và host policy.

## 34. Runtime review: UID, quyền ghi và capabilities

Chạy các lệnh trong đúng container lab:

```bash
docker exec "$CID" id

docker exec "$CID" sh -c 'grep "^CapEff:" /proc/1/status'
```

Một app non-root và drop capabilities dự kiến không có effective capabilities không cần thiết, nhưng cách thể hiện còn phụ thuộc kernel, init PID 1 và namespace. **Đọc `HostConfig.CapDrop` là bằng chứng cấu hình; xem kernel/process status khi cần xác minh enforcement.**

### Kiểm tra rootfs không ghi được

```bash
docker exec "$CID" sh -c '
  if touch /app/audit-should-not-write 2>/dev/null; then
    rm -f /app/audit-should-not-write
    echo FAIL_APP_DIRECTORY_WRITABLE
    exit 1
  else
    echo PASS_APP_DIRECTORY_WRITE_BLOCKED
  fi
'
```

Kỳ vọng `PASS_APP_DIRECTORY_WRITE_BLOCKED`. Vì app chạy UID không phải root, việc viết thất bại **có thể do permission hoặc read-only rootfs**; để xác nhận chính `read_only` có hiệu lực, kết hợp với `docker inspect .HostConfig.ReadonlyRootfs=true`. Không dùng một phép `touch` đơn lẻ làm chứng minh đầy đủ.

### Kiểm tra tmpfs được ghi đúng mục đích

```bash
docker exec "$CID" sh -c '
  printf "probe" > /tmp/e2e-audit-015-probe
  test "$(cat /tmp/e2e-audit-015-probe)" = "probe"
  rm -f /tmp/e2e-audit-015-probe
  echo PASS_TMPFS_WRITABLE
'
```

Các lệnh chỉ tạo/xóa file **trong tmpfs của chính container lab**. Nếu thất bại, kiểm tra mount options/mode/UID và container user; không bật root hoặc chmod toàn host.

### Không thử phá kernel để xác minh isolation

Không chạy `mount`, `modprobe`, raw socket scans hay syscall fuzzing trên host thật để chứng minh cap/seccomp. Trong bài này, `inspect`, runtime identity, functional test và bản ghi host security profile là phạm vi phù hợp.

## 35. Resource review: kiểm chứng giới hạn nhưng không tự stress host

```bash
docker stats --no-stream "$CID"

docker inspect "$CID" \
  --format 'mem={{.HostConfig.Memory}} pids={{.HostConfig.PidsLimit}} cpus={{.HostConfig.NanoCpus}}'
```

Cột `CPU %`/`MEM USAGE`/`PIDS` ở `docker stats` nói về **sử dụng hiện tại**, không chứng minh giới hạn đã được kiểm thử ở mức peak.

### Những gì có thể xác nhận an toàn

- CPU quota/memory/PIDs limits hiện diện và tương ứng với cấu hình.
- CPU%/RAM khi idle nhỏ và app health OK.
- Không thấy OOMKilled, unexpected restarts hay health failures trong phạm vi thử.
- App xử lý HTTP request cơ bản dưới limits.
- Logs/metrics có thể được lấy bởi operator.

### Những gì lab này **không** thể kết luận

- 256 MiB đủ cho Java app chạy production.
- p95/p99 dưới 1000 RPS vẫn tốt với quota 0,5 CPU.
- PIDs cap 64 phù hợp với mọi số threads/workers.
- Host disk/VM memory không có bottleneck khi nhiều services cùng chạy.
- Memory swap, IO scheduler, cgroup PSI hoặc cgroups enforcement đều giống nhau trên mọi platform.

Nếu cần performance acceptance test, dùng **staging** với workload đại diện, tool có rate limits và theo dõi hệ thống. Không tự chạy fork bomb, memory exhaustion, disk-fill hoặc CPU stress vào host dùng chung.

## 36. Vòng đời vận hành: stop signal, log và health history

Trong sandbox, kiểm tra logs:

```bash
docker compose -f compose.yaml -p e2e-audit-015 logs \
  --timestamps --tail 60 web

docker inspect "$CID" \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{else}}no-probe-history{{end}}'
```

Health log có thể chứa stdout/stderr của probe; trong production không paste nguyên output nếu probe/app vô tình in secrets.

### Tùy chọn: thử stop và start lại trong sandbox

Chỉ khi container thuộc lab và **không có dữ liệu cần giữ**:

```bash
docker compose -f compose.yaml -p e2e-audit-015 stop web

docker compose -f compose.yaml -p e2e-audit-015 logs \
  --timestamps --tail 40 web

docker compose -f compose.yaml -p e2e-audit-015 up -d web
docker compose -f compose.yaml -p e2e-audit-015 ps --all
```

Nếu signal handling hoạt động, logs có thể chứa `shutdown_requested` và `server_stopped`. `stop_grace_period` tạo thời gian chờ cho process tự kết thúc trước khi bị force kill, nhưng lab không chứng minh các giao dịch database/HTTP requests thật đã được drain.

**Không áp dụng lệnh stop/up này cho production project chỉ để thử healthcheck.** Dừng container có thể gây downtime nếu service chỉ có một replica.

### Quan sát restart/OOM

```bash
CID="$(docker compose -f compose.yaml -p e2e-audit-015 ps -q web)"
docker inspect "$CID" \
  --format 'restarts={{.RestartCount}} state={{.State.Status}} oom={{.State.OOMKilled}}'
```

Nếu restart count tăng bất ngờ, kiểm tra logs/exit code/resource limits; đừng tự kết luận `restart: unless-stopped` đã chữa root cause.

## 37. Cleanup: chỉ thu hồi đúng tài nguyên do lab tạo

Trước khi cleanup, đọc nhãn để xác nhận ownership:

```bash
CID="$(docker compose -f compose.yaml -p e2e-audit-015 ps -q web)"
test -n "$CID"

docker inspect "$CID" \
  --format '{{index .Config.Labels "training.scope"}}'

docker image inspect local/e2e-audit-015:reviewed \
  --format '{{index .Config.Labels "training.scope"}}'
```

Cả hai phải là:

```text
e2e-audit-015
```

Nếu một trong các nhãn không khớp hoặc project name là của người khác, **không cleanup**.

Chỉ sau khi xác minh đây là lab của bạn:

```bash
docker compose -f compose.yaml -p e2e-audit-015 down
```

Lệnh này dừng/xóa containers và network thuộc project theo Compose semantics; **không dùng `-v`**. Trong ví dụ không có named volume, nhưng quy tắc bỏ `-v` là quan trọng khi tái sử dụng kiến thức cho hệ thống thật.

Tùy chọn xóa **chỉ local image lab** khi không còn container phụ thuộc và nhãn đã kiểm tra:

```bash
docker image rm local/e2e-audit-015:reviewed
```

Nếu Engine báo image đang được dùng, **không thêm `--force`**. Các file `app.py`, `Dockerfile` và `compose.yaml` trong thư mục lab do người học tạo vẫn ở đó; chỉ xóa nếu bạn chủ động muốn và đã xác minh đúng path/owner.

**Không chạy** `docker system prune`, `docker volume prune`, `docker builder prune` hoặc xóa base image Python để dọn một bài lab. Chúng có thể tác động các project khác.

## 38. Ma trận nghiệm thu: không chỉ “container chạy được”

Sau khi thực hành, nên thu bằng chứng cho từng kiểm soát theo cùng một lần build/config/daemon. Bảng sau là **kết quả kỳ vọng**, không phải kết quả thực đã đo trên máy của bạn.

| Nhóm | Tiêu chí | Evidence | Kỳ vọng |
| --- | --- | --- | --- |
| Identity | UID/GID non-root | `docker exec id`, `inspect .Config.User` | 10001:10001 |
| Privilege | Không `privileged` | `inspect .HostConfig.Privileged` | False |
| Capabilities | Drop defaults | `inspect CapDrop` | ALL |
| Privilege escalation | Không tăng quyền qua exec | `inspect SecurityOpt` | no-new-privileges |
| Root filesystem | Không ghi rootfs | `inspect ReadonlyRootfs` + write test | True, write blocked |
| Tmpfs | Path tạm hữu dụng/có kích thước | `HostConfig.Tmpfs` + write test | `/tmp`, 32 MiB, writable |
| Process | PIDs budget | `inspect PidsLimit` | 64 |
| CPU | Có quota | `inspect NanoCpus`/quota+period | Khoảng 0,5 CPU |
| Memory | Có hard limit | `inspect Memory` | 256 MiB |
| Ulimits | FDs giới hạn | `HostConfig.Ulimits` | nofile soft/hard |
| Network | Host port không public | `NetworkSettings.Ports` | 127.0.0.1:18085 |
| Logging | Có rotation | `HostConfig.LogConfig` | driver local, size/count |
| Health | Endpoint đáp ứng | `curl` + `State.Health` | 200, healthy |
| Lifecycle | init/stop window | `HostConfig.Init`, `stop_grace_period`, log SIGTERM | Policy đúng, stop hợp lý |
| App correctness | Smoke test | HTTP `/` | `docker-review-lab-ok` |
| Recreate | Bản build/config thực sự chạy | Image ref/ID + config + app test | Nhất quán |
| Cleanup | Không xóa dữ liệu ngoài lab | Labels, project scope | Chỉ resources lab |
| Residual risk | Docker VM/host/registry | Context, Engine, image tag/scan | Có ghi hạn chế rõ ràng |

**Hai mức chấp nhận khác nhau:** `PASS ở lab` chứng minh một cấu hình demo hoạt động ở môi trường test; `Approved for production` cần security policy, supply-chain evidence, tải đại diện, backup/restore, deployment/rollback và vận hành thực tế.

## 39. Báo cáo phát hiện: bằng chứng, tác động và owner

Mẫu review nên có các trường:

```text
REVIEW_ID:
Date/time UTC:
Reviewer and workload owner:
Environment / Docker context / daemon:
Image repository + digest / platform:
Dockerfile and Compose revision:
Container / Compose project ID:

Control ID:
Observed config value:
Observed runtime value:
Evidence source and timestamp:
Threat or failure scenario:
Affected data/host/service:
Severity and rationale:
Recommended change:
Functional/performance impact:
Owner and due date:
Exception / compensating controls:
Change and rollback plan:
Retest result:
Final decision: PASS / FAIL / CONDITIONAL / N/A
```

### Ví dụ phát hiện có căn cứ

```text
ID: F-01
Workload: Internet-facing API (giả định)
Issue: Docker socket được mount writable vào container.
Evidence: Runtime .Mounts chứa /var/run/docker.sock
Risk: App compromise có thể dẫn tới quyền điều khiển Engine/host.
Decision: FAIL, block production deploy.
Remediation: Bỏ socket; tách thành API service có scope nếu cần.
Validation: .Mounts không còn socket + app smoke test pass.
Owner: Platform/security.
Rollback: Quay lại release/config đã duyệt trước đó nếu app fail,
          nhưng không bật lại socket trên production mà không có
          phê duyệt ngoại lệ/bảo vệ thích hợp.
```

### Vì sao phải ghi cả impact của biện pháp sửa?

Một bản sửa `read_only` có thể khiến app không ghi được upload file; giới hạn 64 PIDs có thể làm ứng dụng Java không tạo được threads. Nếu chỉ sửa để đạt static checklist mà không kiểm tra chức năng, ta **chuyển rủi ro bảo mật thành downtime**. Mỗi recommendation nên kèm lệnh kiểm tra chức năng và rollback.

## 40. CI gate: kiểm tra Compose không có cờ đỏ trước build/deploy

Một CI pipeline có thể kết hợp:

1. Validate Compose syntax/model.
2. Kiểm tra policy rõ theo loại service.
3. Scan Dockerfile/image/security vulnerabilities.
4. Test container với runtime limits trên sandbox runner.
5. Verify health, config, image identity và functional smoke tests.
6. Chỉ promote image digest đã được kiểm thử, lưu evidence/approval.

### Ví dụ policy gate dùng `jq` (nếu CI runner có sẵn)

```bash
# Chạy trên source Compose của project lab, không log full resolved config.
docker compose -f compose.yaml -p e2e-audit-015 config --quiet

docker compose -f compose.yaml -p e2e-audit-015 config --format json |
  jq -e '
    .services.web as $w
    | ($w.privileged == false)
      and ($w.read_only == true)
      and ($w.user == "10001:10001")
      and (($w.cap_drop // []) | index("ALL") != null)
      and (($w.security_opt // []) | index("no-new-privileges:true") != null)
      and ($w.pids_limit == 64)
      and ($w.mem_limit != null)
      and ($w.cpus != null)
      and (($w.ports // []) | length == 1)
      and (($w.ports // []) | all(.host_ip == "127.0.0.1"))
  '
```

Đây là **mẫu kiểm tra cấu hình đã resolve** của riêng lab; phiên bản Compose cũ có thể không hỗ trợ `--format json` và jq không cài mặc định. Các hệ thống thực nên dùng policy engine/schema phù hợp và **kiểm tra JSON model đã normalize** trước khi viết rule.

### Giới hạn của static gate

- Chỉ dựa vào field tồn tại mà không đọc Engine runtime thực vẫn có thể tạo false assurance.
- `mem_limit != null` không kiểm tra limit có đủ để vận hành; cần load tests.
- Quy tắc `user == "10001:10001"` là **ràng buộc của lab**, không phải mọi service đều phải dùng cùng UID.
- Compose có override, profiles và biến môi trường; CI phải kiểm tra **cấu hình deploy thực**, không chỉ file đơn lẻ.
- Nếu Compose resolve chứa secret plaintext, không in JSON ra logs; ở ví dụ trên chỉ pipe vào jq.
- Nếu có service khác ngoài `web`, gate trên không kiểm tra chúng. Policy production phải duyệt **toàn bộ services**.
- Kết quả PASS không thay security audit của Docker Engine/host/network/registry.
- Với image digest pinning, gate cần kiểm tra runtime image ID/index/provenance theo đúng loại digest.

**Policy cần theo ngữ cảnh:** một service cần ghi vào persistent volume không tự fail vì có mount RW đã kiểm soát; một monitoring daemon cần capability đặc biệt phải có ngoại lệ có thời hạn, không bị cấu hình chung che giấu.

## 41. Bảng quyết định khi phát hiện vấn đề

| Phát hiện | Nên ưu tiên | Cần kiểm thử sau sửa |
| --- | --- | --- |
| Docker socket, `privileged` hoặc host PID không có lý do | Chặn trước deploy/loại bỏ quyền | App function, runtime mounts/flags |
| Container chạy root không cần thiết | Chuyển UID/GID và sửa path ownership | Health, startup, file permissions |
| Secret chứa trong `ENV`/YAML | Chuyển secrets mechanism, rotate nếu credential lộ | Auth, config exposure, audit |
| Image mutable tag, registry không được verify | Pin/verify digest | Pull/deploy/rollback từ đúng digest |
| Không có CPU/memory/PIDs limits | Đo workload, đặt limits có headroom | p95/p99, throughput, OOM/throttling |
| Rootfs writable và temp files lan rộng | read_only + bounded tmpfs/volume | Write paths, disk footprint |
| Log tăng vô hạn | Rotation + central log collection | Logging under burst, disk monitoring |
| Không có healthcheck | Probe app đúng semantics | Healthy/unhealthy scenarios |
| Restart policy che crash loop | Alert/exit code/root cause, chọn policy | RestartCount, on-call workflow |
| Shutdown chậm/mất request | SIGTERM handler/init/grace | Graceful stop/rolling deploy |
| Volume không backup | Backup/restore/drills, RPO/RTO | Restore trên sandbox và integrity |
| Host VM thiếu tài nguyên | Capacity planning/backend tuning | CPU steal, memory/disk pressure |

### Quy tắc thay đổi nhỏ và có thể đo

- Sửa một nhóm controls mỗi lần nếu có thể, tránh cùng lúc tăng limits, đổi network mode và thay image.
- Có baseline, metrics/health/data correctness và tiêu chí dừng.
- Trên production dùng canary/change window, có owner và rollback path.
- Nếu phát hiện ảnh hưởng dịch vụ, không mở lại quyền nguy hiểm chỉ để “PASS nhanh”; dùng biện pháp sửa tương thích hoặc exception đã duyệt.

## 42. Tình huống A: app `Up` nhưng `unhealthy`

Triệu chứng: `docker ps` báo Up, Docker Health là `unhealthy` và HTTP timeout. `restart: unless-stopped` không tự chữa.

**Điều tra:**

1. Xem healthcheck command, timeout, start_period và exit code/output.
2. Kiểm tra app logs, p95 latency, thread pool/DB dependencies.
3. So container CPU throttling, memory pressure và network path.
4. Kiểm tra probe có quá sâu, gây tự DoS hoặc phụ thuộc external service thiếu ổn định không.
5. Nếu app thực sự treo, thực hiện incident runbook/controlled restart/rollback theo SLA; không chỉ bỏ probe.

**Bài học:** healthcheck là signal về sức khỏe theo tiêu chí đã định, còn restart policy thông thường dựa process exit. Cần giám sát/automation/orchestrator riêng nếu muốn tự xử lý unhealthy service.

## 43. Tình huống B: non-root + read-only làm app không khởi động

Triệu chứng: log có `Permission denied` hoặc `Read-only file system` sau khi bật `USER`/`read_only`.

**Điều tra:**

- App đang cần ghi file/dir nào? Cache, tmp, pid, socket, certificates, uploads?
- UID/GID trong image và runtime có khớp ownership của thư mục không?
- Một mount thực có `RW=true` hay chỉ rootfs mới read-only?
- Có tmpfs size/mode phù hợp và memory headroom không?
- Filesystem share trên Docker Desktop/Windows có semantics permission khác Linux native không?

**Khắc phục có kiểm chứng:** tách read-only config/code, tmpfs ephemeral, volume persistent với backup; sửa path/mode/UID. Không dùng `privileged: true` hay `chmod -R 777` trên host làm giải pháp mặc định.

## 44. Tình huống C: CPU%, memory và PIDs đều thấp nhưng p99 rất cao

Triệu chứng: API có latency p99 tăng mạnh trong khi `docker stats` cho CPU 30%, RAM thấp, PIDs ít.

**Đừng kết luận container “còn nhiều CPU”.**

- Container bị quota 0,5 CPU, CPU% 30% có thể chưa đầy quota nhưng single-thread hot loop hoặc burst throttling vẫn có thể xảy ra.
- App có thể chờ DB/queue lock, network/TLS/DNS hoặc volume I/O.
- Host/VM có pressure ngoài cgroup container.
- Connection pool/thread pool có hàng đợi; tổng CPU thấp không loại bottleneck.

**Bằng chứng phân biệt:** `cpu.stat` deltas, host PSI/steal, request tracing, DB pool wait, disk I/O latency, network timings và cùng cửa sổ p95/p99/RPS. Tăng mọi limits không phải giải pháp có bằng chứng.

## 45. Tình huống D: log đầy disk dù container có memory limit

Triệu chứng: host/VM báo `No space left on device`, trong khi app RAM ổn.

**Điều tra:**

- Logging driver `json-file`/`local`, max-size/max-file và daemon defaults.
- App ghi file logs bên trong volume hay rootfs; Docker log rotation **không áp dụng** lên file ấy.
- Writable layer, BuildKit cache, image layers và named volumes.
- `df -h`/`df -i` trên đúng daemon host, không nhầm laptop vs VM.
- Registry/remote logging backend và retention/shipper lag.

Không chạy `docker system prune -a --volumes`, xóa random volumes hoặc ngắt daemon khi chưa rõ dữ liệu nào quan trọng. Ưu tiên xác định đúng nguồn tăng, containment phù hợp, backup, rồi dọn có ownership.

## 46. Tình huống E: dùng `privileged` để sửa lỗi network hoặc volume

Triệu chứng: app không bind port hoặc không ghi được bind mount, engineer thêm `privileged: true` và lỗi biến mất.

**Vì sao đây là dấu hiệu nguy hiểm?**

- `privileged` có thể che lỗi capability/UID/GID/SELinux/AppArmor và mở rủi ro rất lớn.
- Lỗi port thấp đôi khi chỉ cần bind container port >1024 hoặc `NET_BIND_SERVICE` cụ thể.
- Lỗi filesystem có thể do host file ownership, `:ro` mount, rootfs `read_only` hoặc SELinux labeling.
- Lỗi DNS/TCP không nên chữa bằng host network/privileged khi chưa phân tích route/publish/listener.

**Đường sửa:** xác định syscall/permission/path/network contract thật, áp dụng quyền nhỏ nhất có chức năng, test lại và ghi ngoại lệ nếu thực sự không thể loại bỏ quyền.

## 47. Bảng sai lầm thường gặp

| Nhận định | Đánh giá | Giải thích |
| --- | --- | --- |
| “YAML có `read_only` nên runtime chắc chắn read-only.” | **Sai** | Phải inspect actual container, kiểm tra Compose recreate |
| “Non-root trong container đồng nghĩa Docker Engine rootless.” | **Sai** | Là các lớp identity/isolation khác nhau |
| “`privileged` chỉ thêm vài capabilities.” | **Sai** | Nó mở nhiều quyền/devices/LSM boundaries hơn |
| “`cap_drop: ALL` đảm bảo không thể tấn công host.” | **Sai** | Docker socket, kernel, mounts và ứng dụng vẫn có rủi ro |
| “Mount `docker.sock:ro` khiến Docker API read-only.” | **Sai** | Unix socket permission không tương ứng API method read-only |
| “`ENV PASSWORD` giấu password bên trong container.” | **Sai** | Image config/`inspect` có thể thấy value |
| “`EXPOSE` publish cổng ra Internet.” | **Sai** | Metadata khác host `ports` |
| “Port mapping `8080:8080` luôn chỉ mở localhost.” | **Sai** | Host binding mặc định có thể trên mọi interface |
| “`read_only` tự biến named volume RW thành RO.” | **Sai** | Mounts có permission/mode riêng |
| “Tmpfs 32 MiB không dùng RAM.” | **Sai** | Tmpfs tính vào memory pressure theo backend |
| “CPU% 50 luôn còn nửa năng lực container.” | **Sai** | Có thể đã chạm quota 0,5 CPU |
| “`mem_limit` là memory reservation đảm bảo.” | **Sai** | Limit là trần, không phải tài nguyên đã dành độc quyền |
| “`pids_limit` chỉ tính processes, không tính threads.” | **Sai** | PIDs cgroup accounting có thể gồm threads |
| “`docker stats BLOCK I/O` là disk latency.” | **Sai** | Không thay host storage queue/fsync metrics |
| “Docker log rotation giới hạn mọi file log trong volume.” | **Sai** | Chỉ stdout/stderr của logging driver tương ứng |
| “Container Up nghĩa HTTP service ready.” | **Sai** | Cần probe/ứng dụng thực |
| “Health unhealthy thì Compose sẽ tự restart.” | **Sai** | Restart policy dựa vào process/container exit theo cơ chế Engine |
| “`init: true` tự làm app graceful shutdown.” | **Sai** | App vẫn cần xử lý SIGTERM, flush/close đúng |
| “`docker compose restart` cập nhật image/user/limits mới.” | **Sai** | Thường cần `up` recreate/apply config |
| “Một static CI gate chứng minh hệ thống production an toàn.” | **Sai** | Cần runtime/host/backend/ops và policy khác |
| “Task Running hay container Up chứng minh DB dữ liệu đúng.” | **Sai** | Cần functional/data integrity checks |
| “`docker compose down -v` là cách cleanup vô hại.” | **Sai nguy hiểm** | Có thể xóa volumes và dữ liệu persistent |
| “Mọi service đều nên dùng 256 MiB RAM/64 PIDs.” | **Sai** | Phụ thuộc app/runtime/load đã đo |
| “Thêm quyền root để app start là phương án tối ưu.” | **Không được chứng minh** | Cần sửa ownership/ports/capability cụ thể |
| “Một image tag `latest` đủ cho rollback.” | **Sai** | Cần immutable digest/release manifest |
| “Docker Desktop nhìn thấy toàn bộ RAM laptop.” | **Không mặc định** | Linux VM/backend có giới hạn riêng |
| “Host rootfs read-only nghĩa không có đường ghi nào.” | **Sai** | Tmpfs/volumes/bind mounts vẫn ghi tùy mode |
| “App chạy đúng trong lab nghĩa đã đạt production SLO.” | **Sai** | Cần load/security/backup/HA test thực tế |

## 48. Bài tập tự kiểm tra và bài review tổng hợp

**Bài 1 — Mô hình ba trục.** Một API chạy ổn ở idle, không có `mem_limit`, user root, healthcheck chưa cấu hình. Hãy phân nhóm phát hiện theo quyền, tài nguyên và vận hành; đề xuất bằng chứng trước khi sửa.

**Bài 2 — YAML khác runtime.** Bạn đã thêm `read_only: true` và `user: "10001:10001"` vào Compose, nhưng container vẫn chạy cấu hình cũ. Lệnh nào cần dùng để xác minh vấn đề và cách triển khai lại có kiểm soát?

**Bài 3 — Privileged.** Một app không cần thiết bị đặc biệt nhưng có `privileged: true`. Tại sao đây là red flag lớn hơn việc add một capability cụ thể?

**Bài 4 — Socket.** API container có mount `/var/run/docker.sock:/var/run/docker.sock:ro`. Có thể coi Docker API là read-only đối với API này không? Biện pháp nào hợp lý hơn?

**Bài 5 — UID và userns.** App chạy `USER 10001`; điều này có chứng minh daemon đang chạy rootless và host files không bị ảnh hưởng không? Cần kiểm tra thêm gì?

**Bài 6 — Port.** App đang listen cổng 8080 trong container. So sánh `ports: ["8080:8080"]` với `ports: ["127.0.0.1:18085:8080"]` về bề mặt truy cập.

**Bài 7 — Privileged port.** Một server non-root không bind được cổng 80 trong container. Nêu hai lựa chọn ít quyền hơn `privileged: true`.

**Bài 8 — Volumes.** Một DB bắt buộc ghi `/var/lib/postgresql/data`. Có nên cấm mọi mount RW vì muốn `read_only: true` không? Cấu trúc nào phù hợp hơn?

**Bài 9 — TMPFS.** App cần ghi temporary files, rootfs read-only. Khi đặt tmpfs 32 MiB, điều gì xảy ra nếu app ghi 300 MiB vào `/tmp`? Vì sao không được coi tmpfs là disk vô hạn?

**Bài 10 — CPU.** Container `cpus: 0.5` có CPU% khoảng 50% dưới tải và p99 tăng. Có thể kết luận chưa dùng hết CPU không? Cần thêm counters/metrics nào?

**Bài 11 — Memory.** Container không bị OOM nhưng GC pauses tăng và latency cao. `OOMKilled=false` có đủ để loại memory pressure khỏi giả thuyết không?

**Bài 12 — PIDs.** Một JVM có 180 worker threads nhưng bị đặt `pids_limit: 64`. Vì sao cấu hình “giảm quyền” có thể làm app lỗi dù CPU/memory chưa đầy?

**Bài 13 — File descriptors.** API phục vụ 1.500 sockets đồng thời với `nofile.soft=1024`. Những triệu chứng nào có thể xuất hiện và phải điều chỉnh theo dữ liệu gì?

**Bài 14 — Healthcheck.** Một `healthcheck` chỉ chạy `pgrep java` và luôn pass khi JVM còn chạy nhưng thread pool đã treo. Nên thiết kế probe nào tốt hơn và có bẫy gì khi probe phụ thuộc DB?

**Bài 15 — Unhealthy.** Docker Engine báo health `unhealthy` nhưng PID 1 vẫn chạy. `restart: unless-stopped` có tự khởi động lại container vì tình trạng đó không?

**Bài 16 — PID 1.** Dockerfile dùng shell-form `CMD python app.py`. Nếu `docker stop` chờ hết timeout rồi SIGKILL, bạn điều tra những gì trước khi tăng grace period?

**Bài 17 — Logs.** Container có `logging: {driver: local, options: ...}`, nhưng `/data/app.log` trên named volume vẫn tăng liên tục. Vì sao Docker log rotation không giải quyết?

**Bài 18 — Disk.** `docker system df` nhỏ nhưng host gần đầy. Những nguồn dữ liệu ngoài image layers nên điều tra?

**Bài 19 — Registry.** Đội triển khai dùng `image:latest` và muốn rollback chính xác về bản đã chạy hôm qua. Những artifact/metadata nào cần được lưu từ trước?

**Bài 20 — Compose và Swarm.** Một policy chỉ kiểm tra `deploy.resources` trong YAML và kết luận container local chắc chắn đã giới hạn CPU/RAM. Sai ở đâu?

**Bài 21 — Docker Desktop.** Laptop có 32 GiB RAM nhưng Docker Desktop Linux VM đang được cấp ít RAM. Vì sao `mem_limit: 8g` không tự giúp app có 8 GiB?

**Bài 22 — Lab.** Liệt kê tối thiểu sáu bằng chứng runtime chứng minh image/config đã harden theo bài này, và một việc lab **không thể chứng minh** về production.

**Bài 23 — Kiểm soát ngoại lệ.** Một monitoring agent cần `NET_ADMIN` hoặc truy cập host namespace, nhưng web API thì không. Bạn xử lý hai services ra sao?

**Bài 24 — Báo cáo.** Viết một finding cho trường hợp Docker socket writable, có severity, evidence source, impact, owner, remediation, acceptance test và rollback.

**Bài 25 — Giảm tính sẵn sàng.** Sau hardening, app liên tục restart vì memory limit quá thấp. Nên bỏ toàn bộ limits hay xử lý theo quy trình nào?

**Bài 26 — Health và dữ liệu.** Container báo `healthy`, HTTP 200, nhưng database migration đã làm mất dữ liệu. Vì sao healthcheck không phải bằng chứng tính đúng đắn của dữ liệu? Cần test nào?

**Bài 27 — Security policy.** CI gate thấy `privileged=false` và `read_only=true` nên cho release. Tại sao cần thêm các gates khác về image, secrets, networks và host?

**Bài 28 — Cleanup.** Sau lab, có người muốn chạy `docker compose down -v` và `docker system prune -a` cho “sạch”. Các tác động ngoài dự kiến có thể là gì?

### Bài thực hành tổng hợp: phân tích cấu hình mà không chạy

Đọc đoạn YAML cố ý thiếu kiểm soát (chỉ là dữ liệu để review):

```yaml
# KHÔNG CHẠY. ĐÂY LÀ ĐỀ BÀI REVIEW.
services:
  billing:
    image: example.invalid/internal/billing:latest
    user: root
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /srv/billing/data:/data:rw
    ports:
      - "8090:8090"
    environment:
      API_TOKEN: "FAKE_DO_NOT_USE"
    restart: always
```

Hãy tạo bảng ít nhất 10 dòng theo cột:

| Control | Phát hiện | Mức rủi ro có giải thích | Bằng chứng cần thu | Thay đổi đề xuất | Test chấp nhận |
| --- | --- | --- | --- | --- | --- |
| User identity | ... | ... | ... | ... | ... |
| Docker socket | ... | ... | ... | ... | ... |
| Image trust | ... | ... | ... | ... | ... |

Không trả lời “chỉ cần thêm cap_drop” cho mọi dòng. Với `/srv/billing/data` cần xác định đây là dữ liệu persistent thật hay source không nên mount; nếu là DB data thì phải có backup, permissions và RPO/RTO chứ không xóa mount mù quáng. `API_TOKEN` trong đề là chuỗi **giả**; với hệ thống thật nếu credential từng lộ cần rotate.

## 49. Đáp án định hướng và tiêu chí chấm bài

1. Root là rủi ro quyền; thiếu limits là rủi ro tài nguyên; thiếu health là rủi ro vận hành. Thu config đã resolve, runtime HostConfig/State, logs, SLO, data context trước khi sửa.
2. Dùng `docker compose config` + `docker inspect .Config.User/.HostConfig.ReadonlyRootfs`. Thực hiện `docker compose up -d` theo change plan để reconcile/recreate, rồi inspect và test; `restart` không đủ.
3. `privileged` mở rộng capabilities, devices và một số isolation/LSM controls; nên loại bỏ và cấp đúng quyền/device cần có nếu được review.
4. Không. Mount `:ro` không biến Docker API thành read-only. Tránh mount socket, dùng management API/service/runner cô lập và quyền scoped nếu cần.
5. Không. Container user và rootless/userns-remap độc lập; cần xác minh Engine `SecurityOptions`, host namespace, mounts và runtime UID/GID.
6. Cặp không chỉ host IP có thể mở trên nhiều interfaces tùy daemon; `127.0.0.1:18085:8080` thu hẹp host binding IPv4 loopback trong môi trường phù hợp.
7. Dùng container port >1024 và publish host port 80 qua proxy/port mapping; hoặc cân nhắc `NET_BIND_SERVICE` cụ thể nếu thực sự bắt buộc và được kiểm tra.
8. Không. Rootfs read-only có thể kết hợp một named volume/mount RW đúng path, ownership/backup/quota và data lifecycle rõ.
9. Tmpfs có size cap; ghi quá dung lượng sẽ fail, và memory accounting/pressure cũng có thể ảnh hưởng container. Không phải đĩa không giới hạn.
10. Không. 50% có thể đã chạm quota 0,5 CPU. Xem `cpu.stat` throttle delta, actual quota, host/VM pressure và p95/p99/RPS.
11. Không. GC, swap, memory reclaim và page cache pressure có thể làm chậm trước khi OOM; đo heap/native/GC + cgroup memory/PSI.
12. PIDs cgroup bao gồm threads theo accounting của kernel; 64 có thể thấp hơn nhu cầu JVM, gây lỗi tạo thread/process.
13. Lỗi too many open files, thất bại accept/connect hoặc mở file; xem actual FD usage, connection concurrency, leaks và OS limits trước khi chỉnh nofile.
14. Probe HTTP kiểm tra đường xử lý ứng dụng/critical path với timeout nhỏ; nếu phụ thuộc DB quá sâu, một sự cố DB có thể làm mọi replicas bị đánh dấu unhealthy và tạo alert storm.
15. Không theo Docker Engine restart policy thông thường: unhealthy khác process exit. Cần monitoring/orchestrator/runbook riêng.
16. Signal có tới app không, PID 1/shell process tree, app SIGTERM handler, request/transaction duration, init và stop timeout; không tăng grace mù.
17. Docker log driver thường xử lý stdout/stderr; file app.log trong volume cần rotation/retention riêng.
18. Named volumes, bind mounts, host files, journald, build caches, registry/image storage và inode; đo trên đúng daemon host/VM.
19. Full registry repository@digest, platform/index, source/CI run, release manifest, deployment actual image/config và registry retention/rollback eligibility.
20. Local Compose/Swarm semantics và version khác; phải inspect `HostConfig`/cgroup runtime trên Engine mục tiêu, không chỉ YAML.
21. VM memory ceiling là tầng khác. Container limit không tạo thêm RAM cho host/VM; cần đo working set, VM budget và host memory pressure.
22. Ví dụ: user, privileged, CapDrop, SecurityOpt, ReadonlyRootfs/Tmpfs, Memory/NanoCpus/PidsLimit, Ports, LogConfig, Health, HTTP smoke. Lab không chứng minh production load/SLO/data HA hoặc security tuyệt đối.
23. Tách service roles, chỉ cấp capability/namespace chính xác cho agent nếu có justification, ownership, monitoring và compensating controls; API giữ least privilege.
24. Xem ví dụ F-01: high/critical tùy exposure, mount runtime evidence, khả năng điều khiển daemon, loại mount, smoke test và owner/approval/rollback.
25. Thu logs/OOM/metrics, đo working set trên staging, điều chỉnh limit có headroom và kiểm tra lại; không bỏ mọi giới hạn hoặc kéo production xuống chỉ để thử.
26. Probe 200 chỉ chứng minh một đường kiểm tra trả lời; cần DB integrity checks, migration verification, functional tests và backup/restore evidence.
27. Phải kiểm tra image digest/provenance/vulnerabilities, secrets/Env, ports/mounts/network, seccomp/daemon backend và runtime + SLO để tránh false assurance.
28. `down -v` có thể xóa persistent volumes; `prune -a` xóa images/cache/resources của workloads khác. Chỉ cleanup lab đã xác minh owner/names/labels.
 
### Gợi ý chấm đề tình huống

Một bảng đạt yêu cầu phải nêu tối thiểu: image tag mutable, user root, privileged, Docker socket, host bind mount RW, published port mọi interface, environment token, thiếu limits, thiếu healthcheck, thiếu logging rotation/observability và recovery/data plan. Mỗi phát hiện cần có **bằng chứng runtime dự kiến** (không bịa rằng đã inspect host thật), tác động cụ thể, owner và kiểm tra hồi quy.

Đánh giá cao câu trả lời có phân biệt **rủi ro giả định từ YAML** với **rủi ro đã xác nhận ở runtime**; có thứ tự ưu tiên; không xóa dữ liệu thật; không áp một bộ limits cứng cho mọi app.

## 50. Tài liệu tham khảo

- [Docker Docs – Docker Engine security](https://docs.docker.com/engine/security/): mô hình bảo mật của Docker Engine và các ranh giới cô lập.
- [Docker Docs – Rootless mode](https://docs.docker.com/engine/security/rootless/): rootless Engine và những giới hạn cần hiểu.
- [Docker Docs – User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): phân biệt UID mapping và container user.
- [Docker Docs – Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): seccomp và profile mặc định.
- [Docker Docs – AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): Mandatory Access Control trên host hỗ trợ.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory/swap limits.
- [Docker Docs – Compose services reference](https://docs.docker.com/reference/compose-file/services/): `user`, `cap_drop`, `security_opt`, `read_only`, `pids_limit`, `healthcheck`, `logging`.
- [Docker CLI – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): validate và resolve Compose model.
- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): reconcile và recreate container khi config thay đổi.
- [Docker Docs – Container logging](https://docs.docker.com/engine/logging/configure/): logging drivers, defaults và cách cấu hình.
- [Docker Docs – Local logging driver](https://docs.docker.com/engine/logging/drivers/local/): giới hạn file và rotation.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, permissions và mount modes.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): persistent data và vòng đời volume.
- [Docker Docs – Publishing container ports](https://docs.docker.com/engine/network/port-publishing/): network exposure khi publish ports.
- [Dockerfile reference – USER](https://docs.docker.com/reference/dockerfile/#user): Dockerfile user identity.
- [Dockerfile reference – HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): healthcheck behavior của Docker image.
- [Docker CLI – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): actual runtime HostConfig/State.
- [Docker CLI – docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): CPU, memory, network/block I/O/PIDs usage.
- [Docker CLI – docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal và stop timeout.
- [Docker Docs – Build best practices](https://docs.docker.com/build/building/best-practices/): image build, minimal image và supply-chain hygiene.
- [Linux kernel documentation – cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): controllers và kernel resource accounting.

## Kết luận

**Đánh giá một cấu hình container không dừng ở việc YAML hợp lệ hoặc service trả HTTP 200.** Một đánh giá đầy đủ phải chứng minh cả ba trục: **quyền tối thiểu** (user/capabilities/namespaces/mounts/secrets), **tài nguyên có giới hạn phù hợp** (CPU, memory, PIDs, FDs, I/O/disk/logs) và **khả năng vận hành có kiểm chứng** (health, signal handling, restart, logs, dữ liệu, rollout và rollback).

Bài thực hành đã đưa một app HTTP đơn giản từ Dockerfile/Compose đến container thực, với cổng loopback, non-root UID, rootfs read-only, bounded tmpfs, capabilities được giảm, CPU/memory/PIDs/FDs budgets, healthcheck, logging rotation và stop grace. Điểm quan trọng nhất là luôn **đối chiếu cấu hình đã resolve với HostConfig/State đang chạy**, bổ sung smoke tests và bằng chứng khi tài nguyên hoặc quyền gây lỗi; không mặc định một cờ “hardening” áp dụng đúng cho mọi workload.

Đối với production, giữ báo cáo phát hiện có severity/rationale/owner, áp dụng change theo canary/staging, xác minh SLO và tính đúng đắn dữ liệu, bảo vệ registry digest/secrets/volumes và giữ đường khôi phục. **Mục tiêu là giảm vùng ảnh hưởng của sự cố mà vẫn duy trì khả năng vận hành**, không phải đạt điểm checklist bằng cách siết giới hạn quá thấp, mở đặc quyền tùy tiện hoặc xóa dữ liệu để xử lý lỗi.





