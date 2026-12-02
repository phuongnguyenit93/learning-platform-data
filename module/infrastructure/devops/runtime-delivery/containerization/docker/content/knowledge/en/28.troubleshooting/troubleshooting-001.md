# Quy trình thu thập trạng thái, log, cấu hình và sự kiện trước khi sửa

Một container API bất ngờ thoát với mã 137. Người trực vận hành chạy `docker compose restart api` và thấy ứng dụng hoạt động trở lại. Tuy nhiên, khi lỗi lặp lại vào ngày hôm sau, không ai còn biết lúc trước container có bị **OOM killer** kết thúc, tiến trình tự nhận `SIGKILL`, daemon gặp vấn đề hay host hết tài nguyên. Container cũ đã bị recreate, log bị xoay vòng và không còn bản ghi thời điểm xảy ra sự cố. Một lần “sửa nhanh” đã làm mất bằng chứng xác định nguyên nhân.

Trong tình huống khác, ứng dụng trả HTTP 503. Nhóm chỉ đọc `docker logs` và cho rằng lỗi thuộc mã nguồn, trong khi `docker inspect` cho thấy container mount sai đường dẫn dữ liệu do Compose chạy bằng project khác. Có người nhìn `docker ps` thấy `Up` rồi kết luận ứng dụng khỏe, mặc dù `healthcheck` đang `unhealthy` và gateway đã loại backend khỏi pool.

Vì vậy, bước đầu tiên khi xử lý sự cố Docker không phải là `restart`, `rebuild` hoặc `prune`. Đó là **thu thập bằng chứng đủ chính xác, đúng thời điểm, đúng daemon và đúng phạm vi**, rồi mới xây giả thuyết, chọn hành động sửa nhỏ nhất và đo kết quả.

Bài thuộc chương **Sự cố và chẩn đoán** của module Docker. Bài cung cấp một quy trình thực hành dùng Docker Engine, Docker CLI, Docker Compose, BuildKit và công cụ hệ điều hành để quan sát **trạng thái, log, cấu hình, sự kiện, image, network, volume và tài nguyên** mà không vô tình thay đổi môi trường trước khi hiểu vấn đề.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **incident scope**, mức ảnh hưởng, Docker context/daemon, Compose project, service và container ID trước khi thao tác.
2. Thu thập trạng thái `created/running/exited/restarting`, exit code, `OOMKilled`, health history, timestamps và restart policy.
3. Chọn đúng nguồn chứng cứ: **container stdout/stderr**, **Docker events**, **daemon/containerd journal**, **kernel/host journal**, gateway và dependency logs.
4. Phân biệt Compose configuration dự kiến với **cấu hình thực sự được gắn vào container** tại thời điểm tạo; nhận ra configuration drift.
5. Xác minh image ID/digest, port publishing, network attachments, mounts, UID/GID, resource limits và dung lượng đĩa.
6. Ghép các mốc thời gian để đưa ra giả thuyết có thể kiểm chứng thay vì suy đoán từ một dòng log.
7. Đưa ra quyết định **giữ nguyên để thu thập**, **cô lập sự cố**, **rollback** hay **recreate** theo mức độ khẩn cấp và an toàn dữ liệu.
8. Thực hành một container Alpine cố ý exit 23 để lấy `ps`, `inspect`, `logs`, `events` mà **không restart Docker daemon** hoặc tác động project khác.
9. Ghi lại evidence theo mẫu phục vụ người tiếp nhận, incident review và phòng ngừa lỗi lặp lại.

## 1. Tư duy cốt lõi: trạng thái hiện tại chưa phải nguyên nhân gốc

Một command trả exit code khác 0 là **triệu chứng**, không tự chỉ ra nguyên nhân. Một container ở trạng thái `running` là **trạng thái tiến trình chính**, không tự chứng minh khả năng xử lý request. Một container `unhealthy` là **kết quả healthcheck**, chưa chỉ ra DB, DNS, authentication, code hay resource là lý do.

Đừng vội nối những kết quả sau thành một kết luận chắc chắn:

```text
docker ps       -> api Up
docker logs     -> connection timed out
curl /health    -> HTTP 503
```

Ta còn phải hỏi: timeout đến endpoint nào? Tại mốc thời gian nào? Container đã được recreate giữa hai phép kiểm tra chưa? `/health` đang kiểm tra liveness hay readiness? API dùng mạng, DNS, secret, volume và image nào? Có deploy gần thời điểm lỗi hay không?

### Chuỗi điều tra chuẩn

```mermaid
flowchart TD
    A["Phát hiện sự cố / cảnh báo"] --> B["Xác định tác động, thời gian, host/context/project"]
    B --> C["Bảo toàn dữ liệu và bằng chứng còn dễ mất"]
    C --> D["Thu thập state + logs + events + config"]
    D --> E["Đối chiếu image, mounts, network, resources, dependencies"]
    E --> F["Lập giả thuyết và bằng chứng ủng hộ/phản bác"]
    F --> G{"Có thay đổi an toàn, có thể kiểm chứng?"}
    G -->|"Chưa"| H["Thu thêm dữ kiện hoặc escalate"]
    H --> F
    G -->|"Có"| I["Thực hiện một thay đổi có kiểm soát"]
    I --> J["Kiểm chứng trạng thái, hành vi và dữ liệu"]
    J --> K["Ghi timeline, nguyên nhân, khôi phục và phòng ngừa"]
```

**Quy tắc:** *observe → correlate → hypothesize → intervene → verify*. Không đảo thành *restart → rồi mới tìm log* trừ khi yêu cầu khẩn cấp phải ưu tiên ngăn tổn hại.

## 2. Trường hợp phải hành động trước khi thu đủ bằng chứng

“Thu thập trước khi sửa” là **mặc định**, không phải quy tắc bất chấp an toàn. Khi có mất dữ liệu đang tiếp diễn, lộ credential, bị khai thác đang diễn ra hoặc một tình huống ảnh hưởng nghiêm trọng tới con người/hệ thống, cần kích hoạt incident-response plan để **containment trước hoặc đồng thời với thu thập**.

Ví dụ:

- Một service đang ghi sai hàng loạt bản ghi: có thể cần tạm **rút traffic/khóa tác vụ ghi** theo runbook.
- Một token bị lộ trong log: hạn chế truy cập, thu hồi token và bảo vệ log trước khi chia sẻ.
- Host bị nghi chiếm quyền: dùng quy trình security response, không tiếp tục đăng nhập/thao tác vô tội vạ làm biến đổi bằng chứng.
- Disk đang đầy khiến DB có nguy cơ hỏng: bảo vệ database và tạo đường khôi phục trước, không tự chạy prune diện rộng.

Trong mọi trường hợp, nên ghi lại **ai quyết định, lúc nào, mục đích, hành động nào, tác động và bằng chứng có thể thu được ngay**. Hành động containment không đồng nghĩa được quyền xóa logs hoặc reset dữ liệu.

### Ba mức can thiệp

| Nhóm | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Đọc-only ưu tiên** | `docker ps`, `inspect`, `logs`, `events`, `compose config`, host metrics | Có thể lộ secret hoặc tạo tải quan sát; không chủ động sửa dữ liệu |
| **Tương tác có thể tạo tác động** | HTTP request, `docker exec` chạy lệnh, `run` tạo one-off, debug endpoint | Có thể ghi database, consume queue, làm tăng load |
| **Thay đổi vòng đời/dữ liệu** | `restart`, `up --force-recreate`, `down`, `rm`, `volume rm`, `prune` | Mất log/container layer, gián đoạn, mất dữ liệu nếu sai scope |

Không xem mọi lệnh `GET` là vô hại: một endpoint viết không đúng chuẩn vẫn có thể tạo tác dụng phụ. Chỉ gọi các phép kiểm tra đã biết là safe/read-only.

## 3. Định nghĩa phạm vi sự cố trước khi thu log

Ghi lại **bối cảnh** thay vì chỉ ghi container name:

| Trường | Ví dụ dữ liệu cần lưu | Vì sao quan trọng |
| --- | --- | --- |
| Incident ID | `INC-2026-...` | Ghép evidence từ nhiều người |
| Giờ phát hiện, timezone | UTC và giờ địa phương | So log đa host, cảnh báo |
| Người dùng bị ảnh hưởng | API 5xx, job chậm, data stale | Biết mức ưu tiên |
| Host/VM/cluster node | Node và vùng lỗi | Phân biệt host-wide với container-only |
| Docker context | Context và Engine endpoint | Tránh quan sát nhầm daemon |
| Compose project | Project name và file stack | Không trộn staging/production |
| Service/container | `service=api`, **container ID** | Tên có thể được dùng lại sau recreate |
| Image artifact | Image ID, tag, registry digest nếu có | Phân biệt bản build |
| Thời điểm change gần nhất | Deploy, host reboot, rotate secret | Correlation, không tự là causation |
| Phạm vi state | Volumes, external DB, queue, secret | Quyết định cách sửa an toàn |
| Bằng chứng đã thu | State/log/events/config | Tránh lặp thao tác gây mất dữ liệu |

Nếu có nhiều replicas, cần ghi **tất cả containers liên quan**, không chỉ một replica đang lỗi. So một replica khỏe và một replica lỗi có thể cung cấp bằng chứng mạnh hơn nhiều so với đọc log một phía.

### Đánh dấu khoảng thời gian

Ví dụ:

```text
T0 = 09:40 UTC: 5xx rate tăng
T1 = 09:42 UTC: bắt đầu thu thập
T2 = 09:50 UTC: giảm traffic theo phê duyệt
T3 = 09:55 UTC: thay đổi config
T4 = 10:02 UTC: smoke test đạt
```

Các mốc trên chỉ minh họa. Khi thu thập thật, dùng timestamp có ngày, timezone, nguồn clock và độ chính xác phù hợp; đừng nhầm “5 phút trước” từ những máy có giờ hệ thống khác nhau.

## 4. Bảng các nguồn bằng chứng và điều chúng chứng minh

| Nguồn | Command/công cụ | Trả lời được | Giới hạn |
| --- | --- | --- | --- |
| **CLI/context** | `docker context show`, `docker version` | Đang điều khiển daemon nào? CLI có kết nối API không? | Client command thất bại chưa chắc container đã dừng |
| **Container list** | `docker ps -a`, `docker compose ps --all` | Container nào đang/đã tồn tại và trạng thái hiện tại? | Không tự chỉ nguyên nhân chết |
| **Container inspect** | `docker inspect` có format chọn trường | Exit code, OOM, health, image ID, mounts, network, ports | Có thể chứa secrets; state phản ánh thời điểm lấy |
| **App logs** | `docker logs`, `docker compose logs` | Stdout/stderr của process đã chạy | Có thể thiếu lỗi xảy ra **trước khi process start** |
| **Engine events** | `docker events` | Timeline create/start/die/health/oom... | Lịch sử có giới hạn, không phải audit lâu dài |
| **Daemon logs** | `journalctl -u docker.service` | Lỗi dockerd, API, storage/network/runtime | Phụ thuộc systemd/log backend và đúng host |
| **Containerd logs** | `journalctl -u containerd.service` | Task/shim/runtime lỗi | Không phải mọi môi trường có unit này |
| **Kernel logs** | `journalctl -k`, logging của OS | OOM, filesystem, network driver, cgroup, LSM | Cần quyền host, có thể rotate |
| **Compose resolved model** | `docker compose config` | Cấu hình CLI **đang đọc hôm nay** | Không phải snapshot chắc chắn của container đã tạo trước đó |
| **Image metadata** | `docker image inspect` | Image ID, OS, platform, repo digests | Không thay code review/SBOM verification |
| **Network/volume** | `docker network inspect`, `volume inspect` | Runtime attachments, storage references | Không tự chứng minh network reachability/data integrity |
| **Host utilization** | `df`, `journalctl --disk-usage`, `docker stats` | Tài nguyên đang bị áp lực? | Snapshot không phản ánh toàn lịch sử |
| **External systems** | Load balancer, DNS, DB, queue, APM | Kết nối client và dependency | Có thể ở failure domain khác |

**Không sử dụng một nguồn để phủ định mù quáng nguồn khác.** `docker logs` trống có thể là do app chưa chạy, logging driver khác, hoặc log bị rotate; nó không chứng minh “không có lỗi”.

**Lưu ý shell:** các khối lệnh nhiều dòng dùng dấu `\` nối dòng theo Bash/Linux/macOS/WSL. Trên Windows PowerShell, chạy từng lệnh trên một dòng hoặc dùng ký hiệu nối dòng của PowerShell; không sao chép nguyên dấu `\` như cú pháp PowerShell. Các lệnh `journalctl`, `df` chỉ thực thi trên đúng Linux host có công cụ tương ứng, không tự áp dụng cho Docker Desktop trên Windows.

## 5. Bước đầu: xác định Docker context và quyền quan sát

Khi đã được cấp quyền chạy Docker CLI:

```bash
docker context show
docker context ls
docker version
docker compose version
docker info --format 'name={{.Name}} os={{.OperatingSystem}} driver={{.Driver}}'
```

Hãy đọc:

- `docker context show`: context được chọn theo lệnh/môi trường hiện tại.
- `docker version`: phân biệt `Client` và `Server`.
- `docker info`: thông tin của **daemon endpoint đã kết nối**, không phải mọi thuộc tính của laptop.
- `docker compose version`: phiên bản Compose plugin đang chạy.

### Khi `docker version` không có phần Server

Có thể gặp:

```text
Cannot connect to the Docker daemon ...
```

Khi đó `docker ps`/`inspect`/`events` cũng khó truy cập. Chuyển hướng sang **host service/journal** hoặc diagnostics của Desktop/remote daemon. Không kết luận các containers đã biến mất nếu chưa có bằng chứng từ host/backend.

### Cẩn trọng môi trường chạy lệnh

- Linux local Engine: CLI và daemon thường cùng host nhưng không bắt buộc.
- Docker Desktop: Engine có thể nằm trong Linux backend/VM.
- Remote context: `docker` điều khiển daemon trên host khác.
- Rootless: socket và service của user có thể khác rootful Engine.
- CI: Docker CLI có thể nói chuyện với daemon/sidecar riêng.

**Quan trọng:** `journalctl`, `df`, `uname -r` trên máy CLI **không tự mô tả host daemon từ xa**. Cần thu qua kênh quản trị đúng host hoặc hệ thống observability tập trung.

## 6. Bước hai: xác định Compose project và các service đúng scope

Với Docker Compose:

```bash
docker compose ls
docker compose config --services
docker compose ps --all
docker compose ps -q api
```

Hai loại thao tác cần hiểu:

- `docker compose config --services` đọc **mô hình Compose** đang resolve từ files, flags, shell/`.env`, không nhất thiết truy cập các containers hiện hữu.
- `docker compose ps --all` cho biết **containers của project được chọn**, theo Docker daemon hiện tại.
- `docker compose ls` giúp phân biệt projects do Compose quản lý trên daemon.

Nếu bạn đứng ở thư mục khác, dùng file `-f` khác hoặc `COMPOSE_PROJECT_NAME`/`-p` khác, kết quả có thể không thuộc stack đang có sự cố.

### Khi có nhiều replicas

```bash
docker compose ps --all api
docker compose ps -q api
```

`docker compose ps -q api` có thể trả **nhiều IDs**. Đừng lấy container đầu tiên rồi coi đó là toàn bộ lỗi. Ghi lại tập IDs và đọc state từng container; so kết quả `running/healthy` và `exited/unhealthy` giữa các replicas.

### Đối chiếu labels do Compose đặt

Một container thuộc Compose thường có labels như:

```text
com.docker.compose.project
com.docker.compose.service
com.docker.compose.container-number
```

Có thể đọc chọn lọc:

```bash
docker inspect CONTAINER_ID \
  --format 'project={{index .Config.Labels "com.docker.compose.project"}} service={{index .Config.Labels "com.docker.compose.service"}}'
```

Điều này giúp xác định container đến từ project/service nào, kể cả khi tên hiển thị đã bị đổi. Các nhãn không tự chứng minh container đang chạy đúng config phiên bản hiện tại; cần so metadata tiếp.

## 7. Bước ba: chụp trạng thái và container ID trước khi recreate

Lệnh toàn cục:

```bash
docker ps -a --no-trunc
```

Với phạm vi nhỏ hơn:

```bash
docker ps -a --filter 'name=example-api'
docker compose ps --all
```

`docker ps` mặc định chỉ liệt kê containers đang chạy, trong khi `docker ps -a` chứa cả containers đã dừng/exited. Đây là lý do `docker ps` trống **không** chứng minh một container chưa từng được tạo.

### Container state không chỉ gồm một chữ “Up”

| State/biểu hiện | Ý nghĩa thực tế | Điều tiếp tục kiểm tra |
| --- | --- | --- |
| `created` | Container object đã tạo, process chưa chạy | Entrypoint, mount, runtime create error |
| `running` / `Up` | Main process còn chạy | Healthcheck và endpoint nghiệp vụ |
| `exited` | Main process kết thúc | Exit code, `FinishedAt`, stdout/stderr |
| `restarting` | Restart policy và process đang lặp vòng khởi động | Exit cause, crash loop, dependencies |
| `paused` | Process bị tạm dừng | Ai pause và vì sao? |
| `dead` | Docker ghi nhận lỗi cleanup/đối tượng không thể xóa bình thường | Daemon/runtime/host diagnostics |
| `unhealthy` | Healthcheck trả thất bại theo policy | Health history, readiness vs liveness |
| `OOMKilled=true` | Engine ghi nhận container bị OOM kill | Memory cgroup, host pressure, kernel/metrics |

**Đừng lấy `ExitCode=137` làm bằng chứng tuyệt đối của OOM.** Mã 137 thường liên quan SIGKILL (`128 + 9`), có thể do nhiều nguyên nhân. Xem `OOMKilled`, daemon/kernel logs và sự kiện trước khi quyết định.

## 8. `docker inspect`: lấy trường đủ dùng, không lộ cả bản cấu hình

`docker inspect` trả JSON chi tiết của Docker objects. Trong incident response, nên trích xuất **trường cụ thể** vì `docker inspect CONTAINER` đầy đủ có thể chứa biến môi trường, command arguments, volume paths và thông tin nhạy cảm.

### State và nguyên nhân thoát

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'

docker inspect CONTAINER_ID \
  --format 'error={{.State.Error}} created={{.Created}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}'

docker inspect CONTAINER_ID \
  --format 'image_id={{.Image}} restart={{json .HostConfig.RestartPolicy}}'
```

Dùng `StartedAt` và `FinishedAt` để so với thời điểm logs, deployments và host events. Nếu container liên tục restart, trạng thái có thể đổi ngay giữa hai lần inspect; snapshot phải có timestamp khi thu.

### Healthcheck có thể không tồn tại

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}status={{.State.Health.Status}} failing={{.State.Health.FailingStreak}}{{else}}no-healthcheck{{end}}'
```

Nếu `Health` có dữ liệu:

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{else}}no-healthcheck{{end}}'
```

History của healthcheck **có giới hạn** và có thể chứa output nhạy cảm nếu script healthcheck in credential hoặc request details. Không coi nó là log store dài hạn.

### Runtime settings đã tạo

```bash
docker inspect CONTAINER_ID \
  --format 'readonly_rootfs={{.HostConfig.ReadonlyRootfs}} network_mode={{.HostConfig.NetworkMode}}'

docker inspect CONTAINER_ID \
  --format 'memory_bytes={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}}'
```

`Memory=0` thường biểu thị không có limit tại trường cụ thể đó, không đồng nghĩa host có vô hạn RAM hoặc không có cgroup/parent limits. Đối chiếu Compose config, Engine mode và quota thực tế.

## 9. Bước bốn: log ứng dụng — dùng mốc thời gian và hạn chế phạm vi

Với một container:

```bash
docker logs --timestamps --tail 150 CONTAINER_ID
docker logs --timestamps --since '30m' CONTAINER_ID
```

Với Compose:

```bash
docker compose logs --timestamps --tail 150 api
docker compose logs --since 30m api
```

`--tail` và `--since` giúp giảm lượng dữ liệu cần đọc. Khi sự cố đang tiếp diễn, `-f`/`--follow` có thể theo dõi thêm log, nhưng chỉ dùng khi cần và biết cách dừng bằng Ctrl+C:

```bash
docker logs -f --since '5m' CONTAINER_ID
```

### Tránh đổ tràn log

Không ngay lập tức dùng:

```text
docker logs CONTAINER_ID
docker compose logs
```

trên project lớn trong tình huống chưa biết retention: output có thể khổng lồ, chứa secret/PII, tốn I/O, làm ngập terminal/incident chat. Trích khoảng thời gian phù hợp, ghi lại cờ và timezone.

### Log nói gì, không nói gì?

- `docker logs` chủ yếu trả stdout/stderr của container qua logging driver phù hợp.
- Lỗi xảy ra **trước khi ứng dụng được start** có thể không xuất hiện ở đây.
- Ứng dụng ghi riêng vào file trong volume có thể không xuất hiện trong stdout/stderr.
- Rotation, logging drivers hoặc collector có thể làm lịch sử đọc qua `docker logs` không đầy đủ.
- Không có log lúc lỗi **không** chứng minh không có lỗi.

Nếu `docker logs` trống, hãy quan sát `.HostConfig.LogConfig` và logging backend, daemon/runtime events, đồng thời kiểm tra ứng dụng thực tế có ghi ra stdout/stderr hay không.

## 10. Bước năm: nhật ký Docker daemon, containerd và kernel ở đúng host

Khi Engine không kết nối được hoặc runtime tạo container thất bại, ưu tiên logs **phía máy chủ**, không chỉ container logs.

Trên Linux Docker Engine sử dụng systemd:

```bash
systemctl status docker.service --no-pager -l
sudo journalctl -u docker.service -b -n 150 --no-pager
sudo journalctl -u containerd.service -b -n 100 --no-pager
sudo journalctl -k -b -n 100 --no-pager
```

Mở rộng theo khoảng thời gian:

```bash
sudo journalctl -u docker.service \
  --since '30 minutes ago' --no-pager -o short-iso

sudo journalctl -k \
  --since '30 minutes ago' --no-pager -o short-iso
```

Ý nghĩa:

- `docker.service`: daemon initialization, API, network, storage, plugin và errors.
- `containerd.service`: task/shim/container-runtime lifecycle nếu package dùng service này.
- `-k`: kernel, filesystem I/O, memory killer, network driver và security module messages.
- `-b`: boot hiện tại. Nếu cần boot cũ và journal còn lưu, có thể dùng `-b -1`.
- `--since`/`--until`: thu đúng incident window.

### Không áp dụng `journalctl` sai platform

| Nền tảng | Nguồn thường phù hợp |
| --- | --- |
| Linux rootful/systemd | `sudo journalctl -u docker.service` và `containerd.service` |
| Linux rootless/systemd user | `journalctl --user -u docker.service` của user sở hữu daemon |
| Docker Desktop | Desktop diagnostics/log bundles, backend/VM logs theo tài liệu phiên bản |
| Linux không dùng systemd | Syslog/process manager logs hoặc file backend của distro |
| Remote Docker context | Journal/log backend ở **remote daemon host**, không phải host CLI |
| Windows containers/Windows service | Windows Event Log và service manager phù hợp |

Không tự khởi chạy thêm một `dockerd -D` trên host đang có daemon chỉ để xem lỗi; nó có thể tranh socket/storage/network hoặc gây rủi ro cho workload.

## 11. Bước sáu: Docker events giúp ghép timeline vòng đời

`docker events` ghi lại nhiều loại sự kiện Engine như `create`, `start`, `die`, `destroy`, `oom`, `health_status`, `network connect` hoặc các thao tác image/volume tùy phiên bản.

Để theo dõi **từ thời điểm hiện tại** trong một terminal:

```bash
docker events --filter 'container=CONTAINER_ID'
```

Để thử truy vấn một cửa sổ tương đối trong quá khứ, khi daemon còn giữ dữ liệu:

```bash
docker events --since '15m' --until '1s' \
  --filter 'container=CONTAINER_ID'
```

Lệnh có `--until` là truy vấn có điểm kết thúc; `1s` được hiểu tương đối theo cách phiên bản CLI xử lý và có thể loại những events rất mới. Nếu cần mốc chính xác, dùng timestamps với timezone được hỗ trợ. `docker events` trả stream và có thể **không chứa đầy đủ events cũ**, vì Engine không phải archive/audit log vô hạn.

### Các sự kiện nên tìm

| Event | Câu hỏi điều tra |
| --- | --- |
| `create` | Container object được tạo lúc nào? |
| `start` | Process chính đã được start khi nào? |
| `die` | Container process kết thúc lúc nào, exit code liên quan? |
| `restart` | Có restart lifecycle do policy/người vận hành? |
| `oom` | Docker Engine có ghi nhận OOM event không? |
| `health_status: unhealthy` | Khi nào probe chuyển trạng thái? |
| `destroy` | Container bị xóa lúc nào? Có mất writable layer/log backend không? |
| `network connect/disconnect` | Endpoint mạng có bị nối/rút quanh thời điểm sự cố? |

Không phải mọi sự cố đều phát ra event riêng; và event từ Engine **không tự chứng minh** request của khách hàng thành công hay thất bại. Cần thêm gateway/APM/DB logs.

## 12. Bước bảy: đồng bộ thời gian trước khi kết luận nhân quả

Một chuỗi sự kiện có thể như sau:

```text
09:10:00Z  deploy pipeline: docker compose up -d api
09:10:02Z  Docker events: old api die
09:10:03Z  Docker events: new api create/start
09:10:04Z  Container logs: HTTP server listening
09:10:05Z  Health: starting
09:10:07Z  Gateway: 503 / upstream connection refused
09:10:13Z  Health: healthy
09:10:14Z  Gateway: 200
```

Một giả thuyết hợp lý là **gateway gửi traffic trước readiness**, nhưng cần biết gateway có health-aware routing hay không, client có retry hay không, và container thực sự nhận request lúc nào.

### Các bẫy timestamp

- `docker logs --timestamps` dùng timestamps với precision/timezone riêng; journal có thể hiển thị local time.
- CI runner, daemon host, load balancer và database có thể không đồng bộ clock.
- `Created` của container khác `StartedAt` và khác thời điểm ứng dụng ready.
- API log có thể buffered hoặc async, khiến thời điểm **log được ghi** khác thời điểm sự kiện thật.
- Một deployment cùng phút xảy ra lỗi là **correlation**, chưa chắc là cause.

Đặt mọi timestamp về UTC hoặc ghi rõ offset, so NTP/clock skew và bổ sung request ID/trace ID nếu có.

## 13. Bước tám: đọc Compose model, nhưng đừng đồng nhất với container đang chạy

Compose configuration có thể thay đổi giữa lúc container được tạo và lúc incident xảy ra.

```bash
docker compose config --services
docker compose config --quiet
docker compose config
```

`config` resolve biến, merge files và xuất mô hình Compose **hiện tại**. Đây là bằng chứng của **ý định triển khai bây giờ**, không phải ảnh chụp bảo đảm của container đang chạy từ ba ngày trước.

### Những nguồn có thể gây lệch cấu hình

- Working directory/`COMPOSE_FILE` và danh sách `-f`.
- `-p`/`COMPOSE_PROJECT_NAME` hoặc top-level `name`.
- Shell variables, `.env`, `--env-file` và mức ưu tiên nội suy.
- File override cho môi trường prod/staging.
- Image tag có thể đã được registry cập nhật nhưng container chưa recreate.
- `docker compose restart` chỉ restart container cũ, **không áp dụng** environment/mount/image mới khi config đã đổi.
- Một container được chạy bằng `docker run`/`compose run` không nhất thiết là service container của `up`.

### Không làm lộ secrets trong khi xem config

`docker compose config` và `docker compose config --environment` **có thể in ra biến môi trường/giá trị nội suy**, bao gồm secret nếu quy trình cấu hình dùng chúng. Trong incident ticket:

1. Thu model vào nơi giới hạn quyền.
2. Redact giá trị nhạy cảm, giữ **tên key và nguồn tham chiếu** khi có thể.
3. Dùng `config --services`/`--quiet` cho bước đầu không cần toàn bộ nội dung.
4. Không đăng nguyên output lên issue, chat công khai hoặc CI console mở.

Trong hệ thống dùng secrets, ngay cả đường dẫn/names cũng có thể nhạy cảm; đánh giá theo chính sách.

## 14. Bước chín: so cấu hình thực tế của container với mô hình Compose

Các trường runtime cần đối chiếu chọn lọc:

```bash
docker inspect CONTAINER_ID \
  --format 'name={{.Name}} image={{.Image}} command={{json .Config.Cmd}}'

docker inspect CONTAINER_ID \
  --format 'ports={{json .NetworkSettings.Ports}}'

docker inspect CONTAINER_ID \
  --format 'mounts={{json .Mounts}}'
```

**Không in `.Config.Env`** trong ticket/log không có quyền bảo vệ: nó có thể chứa DB password, API token hoặc secret truyền nhầm qua environment.

### So theo nhóm

| Trường | Model kỳ vọng | Runtime cần kiểm tra |
| --- | --- | --- |
| Image | `image: repo/app@sha256:...` | Container `.Image` là image ID nào? |
| Entrypoint/command | Dockerfile + Compose `entrypoint/command` | `.Config.Entrypoint`/`.Config.Cmd` |
| Environment | `environment`/`env_file`/image ENV | Key đã truyền? Không công khai giá trị secret |
| Ports | `ports` và host binding | `.NetworkSettings.Ports`/`docker port` |
| Mounts | `volumes`/`tmpfs`, read-only | `.Mounts`, `ReadonlyRootfs` |
| Resource limits | `mem_limit`/CPUs/pids theo cấu hình | `.HostConfig.Memory`, CPU/Pids cgroup settings |
| Healthcheck | Dockerfile/Compose `healthcheck` | `.Config.Healthcheck` và `.State.Health` |
| Restart policy | `restart:` hoặc runtime setting | `.HostConfig.RestartPolicy` |
| Network | Compose networks/aliases | `.NetworkSettings.Networks` và actual connectivity |

Nếu model đúng nhưng runtime sai, có thể service chưa được recreate; **đừng sửa file Compose lặp lại** mà không kiểm tra container ID/time. Nếu runtime đúng nhưng app không hoạt động, chuyển sang dependency, data, DNS và logic ứng dụng.

## 15. Bước mười: đối chiếu image ID, registry digest và build metadata

Một tag là tên tham chiếu; container gắn với **image ID** khi được tạo. Tag ở registry có thể thay đổi, nhưng container không tự chuyển sang artifact mới.

```bash
docker image inspect IMAGE_REFERENCE \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} digests={{json .RepoDigests}}'

docker inspect CONTAINER_ID \
  --format 'image_id={{.Image}} created={{.Created}}'
```

Nếu dùng Docker Compose:

```bash
docker compose images
docker compose ps --all
```

### Cẩn thận các nhận định về image

- `docker pull` có thể tải image mới nhưng **không cập nhật container đang chạy**.
- `docker compose restart` không áp dụng Dockerfile/image/environment mới.
- `docker compose up` có thể recreate khi model/image khác theo cơ chế Compose; phải xác minh container ID/image ID sau đó.
- `RepoDigests` có thể trống cho image chỉ build local chưa push/pull theo reference có digest.
- Image ID và registry manifest digest là **hai loại định danh không đồng nhất**; phải đối chiếu artifact được phát hành và platform cụ thể.
- Một image mới nhưng data volume cũ/schema khác vẫn có thể gây lỗi nghiệp vụ.

Nếu có cảnh báo supply-chain, thu thông tin SBOM/provenance/chữ ký theo pipeline đã duyệt, không dùng một tag `latest` làm bằng chứng an toàn.

## 16. Bước mười một: chứng minh mount, storage path và quyền ghi

Khi app báo `Permission denied`, `Read-only file system` hoặc “mất dữ liệu”, cần biết app thực sự ghi vào **đâu**.

```bash
docker inspect CONTAINER_ID \
  --format '{{json .Mounts}}'

docker inspect CONTAINER_ID \
  --format 'readonly_root={{.HostConfig.ReadonlyRootfs}}'

docker volume ls
docker volume inspect VOLUME_NAME
```

Chỉ inspect volume đã xác định thuộc đúng project. Output có thể chứa source paths/backend metadata; không phát tán toàn bộ dữ liệu host.

### Phân biệt bốn nơi ghi

| Nơi ghi | Dấu hiệu | Hệ quả khi recreate |
| --- | --- | --- |
| Writable layer container | Path không nằm trong mount riêng | Có thể mất khi container bị xóa/recreate |
| Named volume | `.Mounts.Type=volume` | Thường còn khi container recreate nếu vẫn dùng đúng volume |
| Bind mount | `.Mounts.Type=bind` | Data trên host daemon; quyền/phạm vi host quan trọng |
| Tmpfs | `.Mounts.Type=tmpfs` | Data không bền vững sau container stop/removal |
| External DB/object storage | Endpoint cấu hình riêng | Vòng đời dữ liệu độc lập container; cần quan sát backend |

### Một số bẫy

- `/data` trong container không chứng minh có mount `/data`; xem `.Mounts.Destination`.
- Volume cùng tên được tham chiếu ở **hai Docker daemons** không tự là cùng dữ liệu.
- Docker Desktop/remote context có thể có path backing khác máy CLI.
- `USER` trong Dockerfile không tự cấp quyền ghi vào bind mount/named volume.
- `read_only: true` của root filesystem không tự biến mounted volume thành read-only.
- `docker compose down -v` và `docker volume rm` có nguy cơ **mất dữ liệu**; không dùng để debug khi chưa backup/xác nhận.

### Quan sát quyền một cách hạn chế

Nếu container đã chạy, user được cấp quyền có thể kiểm tra:

```bash
docker exec CONTAINER_ID id
docker exec CONTAINER_ID ls -ldn /data
```

Đây là **lệnh thực thi process trong container**, không hoàn toàn đọc-only ở tầng runtime; chỉ chạy khi được phép, image có `id`/`ls` và không cần thay đổi user/privileges. Với container đang exited, `docker exec` không chạy được; đừng tạo container one-off gắn volume sản xuất chỉ để xem permission nếu chưa đánh giá rủi ro.

## 17. Bước mười hai: mạng, DNS và port publishing là ba câu hỏi riêng

Một container đang `running` nhưng client không kết nối được chưa chắc do daemon hoặc ứng dụng bị lỗi.

```bash
docker inspect CONTAINER_ID \
  --format 'networks={{json .NetworkSettings.Networks}}'

docker inspect CONTAINER_ID \
  --format 'ports={{json .NetworkSettings.Ports}}'

docker port CONTAINER_ID
docker network ls
```

Chọn đúng network liên quan trước khi dùng `docker network inspect NETWORK_NAME`. Không dump mọi network topology vào issue công khai.

### Hỏi theo thứ tự kết nối

1. **Ứng dụng có lắng nghe trong container không?** Port nào, địa chỉ `127.0.0.1` hay `0.0.0.0`?
2. **Container đang gắn network nào?** Có đúng user-defined network/Compose project không?
3. **Tên service có phân giải được ở network đó?** Nếu không, đây có thể là vấn đề DNS/alias/network scope.
4. **Có publish port ra host không?** `expose` chỉ biểu thị cổng dùng trong mạng container, không tự publish.
5. **Host bind ở interface nào?** `127.0.0.1:18080:8080` khác `0.0.0.0:18080:8080` về đường truy cập và rủi ro.
6. **Có external firewall/proxy/load balancer/TLS không?** Một container hoạt động nội bộ không chứng minh người dùng truy cập được từ ngoài.

### Bảng chẩn đoán mạng

| Triệu chứng | Bằng chứng cần đối chiếu |
| --- | --- |
| Container dùng `curl localhost` thành công, host client thất bại | App listen address, `docker port`, firewall, daemon host |
| Host curl tới port công bố được, client Internet không được | Host bind `127.0.0.1`, firewall/security groups, ingress |
| Container A không gọi được `http://db:5432` | Network chung, Compose service DNS, DB readiness, auth |
| Hai container cùng name ở hai host không tìm nhau | Bridge networks theo daemon; không có cluster discovery |
| Publish port báo đã được sử dụng | Host listener và port mapping; không sửa bằng restart toàn Engine |
| Docker Desktop khác Linux host | Port forwarding backend/VM, Desktop context và firewall |
| TLS handshake lỗi nhưng TCP kết nối được | CA, certificate expiry, SNI, clock, server config |

Một phép thử network chủ động như `curl`, `ping`, `nslookup` hoặc `docker exec` có thể phù hợp, nhưng phải tuân theo phạm vi được phép và hiểu tác dụng phụ. Không cài thêm package vào container production chỉ để debug; việc đó làm thay đổi writable layer và có thể gây mất dấu vết.

## 18. Bước mười ba: CPU, RAM, I/O, disk và inode

Container chết do quá tải tài nguyên có thể để lại dấu vết ở Docker state, kernel và metrics thay vì app stack trace.

Một nhóm lệnh thu thập ban đầu:

```bash
docker stats --no-stream
docker system df -v

# Trên chính Linux daemon host, không phải một remote CLI laptop:
df -h
df -i
```

Thêm host/system metrics theo hạ tầng tổ chức nếu có, ví dụ load, memory pressure, filesystem I/O latency, network drops và cgroup events.

### Những điều dễ diễn giải sai

- `docker stats --no-stream` là **ảnh chụp tại thời điểm đo**, không phải peak usage trước lúc container chết.
- Docker stats không tự hiển thị mọi memory pressure từ kernel/host, và cách thống kê cache phụ thuộc platform.
- `docker system df -v` không tính mọi byte từ bind mounts, external storage hoặc systemd journal.
- `docker ps --size` cho biết writable layer theo cách Docker thống kê, không bao trùm named volume.
- `df -h` có thể còn dung lượng nhưng `df -i` hết inode, khiến tạo file mới báo `No space left on device`.
- `ExitCode=137` không đủ để kết luận OOM. Cần `OOMKilled`, kernel logs và monitoring.
- Lỗi `Out of memory` trong app có thể do runtime heap limit, memory cgroup, host pressure hoặc leak; tăng memory một lần chưa giải thích gốc.

### Một phép đối chiếu cơ bản cho OOM

```bash
docker inspect CONTAINER_ID \
  --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} memory_limit={{.HostConfig.Memory}}'

# Chỉ trên daemon host có systemd:
sudo journalctl -k -b --since '30 minutes ago' --no-pager
```

Nếu kernel logs không còn/không được phép đọc, tìm metrics lịch sử ở monitoring. **Không tạo stress test OOM trên host đang phục vụ khách hàng chỉ để thử giả thuyết.**

## 19. Khi không build hoặc pull được: chọn nguồn chứng cứ khác runtime lỗi

Một sự cố `docker build` hoặc `docker pull` không nhất thiết tạo container ứng dụng, nên `docker logs api` có thể không liên quan.

### Thu thập theo loại failure

| Failure | Evidence quan trọng |
| --- | --- |
| `no matching manifest for linux/...` | Platform thực, architecture, image manifest/index, tag |
| `pull access denied` / `unauthorized` | Registry hostname, quyền, token scope, repository/path; không log token |
| `x509: certificate signed by unknown authority` | CA trust trên **daemon/builder** phù hợp, proxy, registry TLS chain |
| DNS timeout khi kéo image | Daemon network/proxy/DNS, registry reachability |
| Dockerfile `COPY failed` | Build context, `.dockerignore`, path, target stage, case sensitivity |
| Build cache cho kết quả không mong muốn | Dockerfile layer order, cache keys, BuildKit mounts, lockfiles |
| `no space left on device` khi build | Host disk/inode, BuildKit cache, image store, volume khác |
| `permission denied` khi build | BuildKit builder mode, mount permissions, UID/GID, secret mount |

### Những command để nhận diện môi trường build

```bash
docker buildx version
docker buildx ls
docker version
docker info --format 'name={{.Name}} os={{.OperatingSystem}}'
```

Một Buildx builder có thể có **môi trường và lifecycle riêng** so với daemon mặc định, nhất là với driver `docker-container` hoặc builder từ xa. Cần ghi lại builder được chọn và target platform trước khi sửa Dockerfile.

Không phản xạ bằng `docker builder prune --all`: việc xóa cache chung có thể làm tốn tài nguyên, ảnh hưởng jobs khác, chưa chắc khắc phục nguyên nhân.

## 20. Giữ bằng chứng dễ mất: snapshot trước restart, recreate hoặc down

Các lệnh thay đổi vòng đời có thể làm một số dữ liệu điều tra mất giá trị:

| Hành động | Có thể làm mất/thay đổi bằng chứng nào? |
| --- | --- |
| `docker restart` | Process memory, trạng thái process trước restart, log bổ sung làm thay đổi timeline |
| `docker compose up -d` khi config/image đổi | Recreate container, thay ID, writable layer, health history của container cũ |
| `docker compose down` | Xóa service containers và network project, mất khả năng inspect container cũ |
| `docker rm` | Xóa object container và writable layer; logs có thể không còn truy xuất qua Docker |
| `docker compose down -v` | Có thể xóa named/anonymous volumes thuộc project; **mất dữ liệu** |
| `docker system prune` | Dọn nhiều loại tài nguyên không còn được Engine đánh dấu đang dùng; có thể phá bằng chứng |
| `docker exec apt upgrade` | Sửa writable layer, khiến image/runtime khác artifact ban đầu |
| Sửa `.env`/`compose.yaml` rồi `config` | Không còn ảnh chụp nguyên trạng của file trước change nếu không version/backup |
| Reboot host | Mất transient state và có thể mất journal volatile |
| Đổi logging driver | Cách đọc log và retention có thể thay đổi với containers tạo lại |

**Bảo toàn không nhất thiết là sao chép toàn bộ Docker data root.** Thu đúng container IDs, state, events, logs, mount metadata, image references và dữ liệu hệ thống trong một nơi bảo vệ là cách tiếp cận ít rủi ro hơn.

### Khi phải thay đổi gấp

Trước khi thực hiện lệnh thay đổi theo runbook, cố thu tối thiểu:

```bash
docker context show
docker version
docker compose ps --all
docker compose logs --timestamps --tail 200 api

# Thay container ID cụ thể:
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} state={{json .State}} image={{.Image}} mounts={{json .Mounts}}'
```

Dòng `State` có thể chứa health output nhạy cảm; cần bảo vệ/redact khi lưu evidence. Nếu một lệnh lỗi vì daemon mất kết nối, ghi nhận chính lỗi đó và chuyển sang host logs.

## 21. Quy trình thu thập nhanh trong 10–15 phút đầu

Đây là một thứ tự thực dụng cho **dịch vụ Compose đã biết project/service**. Chọn lệnh đúng platform và quyền truy cập; không chạy nguyên bộ trong mọi incident nếu nó tạo tải/đụng dữ liệu không cần thiết.

**Giai đoạn 0 — An toàn và scope.** Ghi incident ID, giờ, ảnh hưởng, service owner, gần nhất có deploy/host change không. Khi có nguy cơ dữ liệu hoặc an ninh đang tiếp diễn, thực hiện containment theo runbook đã duyệt.

**Giai đoạn 1 — Context và API.**

```bash
docker context show
docker version
docker compose version
docker compose ls
```

**Giai đoạn 2 — Project và containers.**

```bash
docker compose config --services
docker compose ps --all
docker compose ps -q api
```

**Giai đoạn 3 — State và health.**

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}'

docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health}}{{else}}no-healthcheck{{end}}'
```

**Giai đoạn 4 — Logs và events trong cửa sổ incident.**

```bash
docker compose logs --timestamps --since 30m --tail 200 api
docker events --since 30m --until 1s \
  --filter 'container=CONTAINER_ID'
```

**Giai đoạn 5 — Config/runtime và tài nguyên.**

```bash
docker compose config --quiet
docker inspect CONTAINER_ID \
  --format 'image={{.Image}} ports={{json .NetworkSettings.Ports}} mounts={{json .Mounts}}'

docker stats --no-stream
docker system df -v
```

**Giai đoạn 6 — Host/kernel/external systems nếu liên quan.**

```bash
# Chỉ trên Linux daemon host được quản lý bởi systemd:
sudo journalctl -u docker.service -b --since '30 minutes ago' --no-pager
sudo journalctl -k -b --since '30 minutes ago' --no-pager
df -h
df -i
```

Cuối cùng, **đối chiếu timeline** với CI/deploy events, gateway/access logs và database/queue telemetry, ghi hai hoặc ba giả thuyết rõ ràng cùng phép kiểm chứng phân biệt chúng.

Nếu chưa có xác nhận nguyên nhân, **không ghi “root cause = unknown Docker bug”**. Hãy đánh dấu chưa xác định và nêu đúng dữ liệu còn thiếu.

## 22. Cây quyết định: chọn tầng quan sát đầu tiên theo triệu chứng

```mermaid
flowchart TD
    A["Dịch vụ Docker có sự cố"] --> B{"Docker API qua context đúng có hoạt động?"}
    B -->|"Không"| C["Client endpoint / auth / socket"]
    C --> D["Host daemon logs / Desktop diagnostics"]
    B -->|"Có"| E{"Container tồn tại?"}
    E -->|"Không"| F["Compose project, -p/-f, image, tạo container errors"]
    E -->|"Có"| G{"Container running?"}
    G -->|"Không"| H["Inspect state / exit / OOM / logs / events"]
    G -->|"Có"| I{"Healthy và endpoint nội bộ hoạt động?"}
    I -->|"Không"| J["Health history / dependency / app logs / resource"]
    I -->|"Có"| K["Host port / DNS / ingress / TLS / client route"]
    F --> L["Đối chiếu config và image"]
    H --> L
    J --> L
    K --> L
    D --> M["Timeline + giả thuyết"]
    L --> M
    M --> N["Một thay đổi có kiểm soát + kiểm chứng"]
```

Điểm mấu chốt là **mỗi nhánh có một nguồn chứng cứ ưu tiên khác nhau**. Không phải mọi lỗi `HTTP 503` đều bắt đầu bằng `docker logs`; không phải mọi lỗi `Cannot connect` đều bắt đầu bằng `systemctl restart docker`.

## 23. Lab: cố ý tạo một container thất bại để thu bằng chứng

Bài lab dùng image Alpine chỉ chạy shell, in hai dòng rồi thoát với **exit code 23**. Đây là một lỗi giả lập **do chính command quyết định**, không phải lỗi của Docker Engine, CPU, memory hoặc network.

Bạn sẽ phân biệt:

- Container **`Exited (23)`**.
- Output `stdout/stderr`.
- `State.ExitCode=23` và `OOMKilled=false`.
- Event `create/start/die` khi daemon còn giữ lịch sử.
- Container được giữ lại để inspect vì ta **không dùng `--rm` ngay lập tức**.

### Yêu cầu và an toàn

- Docker Engine hoặc Docker Desktop chạy Linux containers, Docker CLI có quyền sử dụng.
- Có thể pull `alpine:3.23` nếu chưa tồn tại; lệnh pull được daemon thực hiện và có thể cần mạng.
- Chỉ sử dụng tên container `evidence-lab-exit23` **nếu tên này chưa thuộc công việc khác**.
- Không publish ports, không mount host/volume, không cấp `--privileged` hoặc Docker socket.
- Không chạy trên daemon/host production nếu policy không cho phép tạo container demo.

**Không xóa container trùng tên.** Nếu `evidence-lab-exit23` đã tồn tại, chọn tên khác và thay đồng nhất mọi lệnh trong lab; đừng chạy `docker rm -f` để giành tên.

### 23.1. Preflight: kiểm tra scope

```bash
docker context show
docker version
docker ps -a --filter 'name=^/evidence-lab-exit23$'
```

Nếu kết quả đã có container, dừng lab với tên này và chọn tên mới.

### 23.2. Tạo một container demo và cho nó exit 23

```bash
docker run -d \
  --name evidence-lab-exit23 \
  --label training.scope=troubleshooting-001 \
  --network none \
  --read-only \
  alpine:3.23 \
  sh -c 'echo "APP_STDOUT: boot"; echo "APP_STDERR: synthetic failure" >&2; exit 23'
```

Lệnh `docker run -d` trả container ID khi tạo/start thành công. Process `sh` thoát rất nhanh; container object còn vì không dùng `--rm`.

`--network none` chỉ áp dụng cho container demo; việc pull image nếu cần vẫn có thể dùng network ở **daemon**. `--read-only` phù hợp vì script không ghi file.

### 23.3. Đọc state và mã lỗi

```bash
docker ps -a --filter 'name=^/evidence-lab-exit23$'

docker inspect evidence-lab-exit23 \
  --format 'id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'

docker inspect evidence-lab-exit23 \
  --format 'started={{.State.StartedAt}} finished={{.State.FinishedAt}} error={{.State.Error}}'
```

Kết quả về nội dung:

```text
status=exited exit=23 oom=false
```

`State.Error` có thể rỗng: Docker tạo/start container thành công; **chính shell cố ý exit 23**. Điều này chứng minh mã exit khác 0 chưa đủ để đổ lỗi cho daemon.

### 23.4. Đọc log có timestamps

```bash
docker logs --timestamps --tail 20 evidence-lab-exit23
```

Dự kiến có hai dòng sau (thời gian đứng đầu sẽ khác):

```text
... APP_STDOUT: boot
... APP_STDERR: synthetic failure
```

Đây là log **ứng dụng/process**, không phải log daemon. Nếu logging driver/daemon không hỗ trợ `docker logs` theo cấu hình hiện tại, dùng backend logging được khai báo và ghi nhận hạn chế đó.

### 23.5. Đọc Docker events trong khoảng thời gian vừa chạy

```bash
docker events --since 15m --until 1s \
  --filter 'container=evidence-lab-exit23'
```

Có thể thấy `create`, `start`, `die`, nhưng **không bảo đảm đầy đủ** nếu có nhiều events, daemon đã restart, khoảng thời gian sai hoặc Engine không giữ lại history tương ứng. Nếu không thấy events, đừng chạy lại demo hoặc đổi tên ngay để tạo log “đẹp”; ghi nhận nguồn thiếu và lý do khả dĩ.

Đối chiếu `StartedAt/FinishedAt` với timestamp log và event. Không cần sửa file hay thao tác daemon.

### 23.6. Bảng ghi bằng chứng của lab

| Evidence | Kỳ vọng | Diễn giải |
| --- | --- | --- |
| `docker ps -a` | `Exited (23)` | Main process đã kết thúc |
| `inspect .State.Status` | `exited` | Container hiện không chạy |
| `inspect .State.ExitCode` | `23` | Exit code do shell command trả |
| `inspect .State.OOMKilled` | `false` | Không có tín hiệu Engine ghi nhận OOM kill cho lỗi giả lập |
| `docker logs` | Hai dòng stdout/stderr | Process đã thực thi và tự in lỗi |
| `docker events` | Có thể có create/start/die | Timeline Engine nếu sự kiện còn được giữ |
| `docker journal` | Không bắt buộc có dòng riêng | Daemon không nhất thiết log một lần exit bình thường như lỗi |

**Kết luận cần rút ra:** “Exit code 23 do command giả lập quyết định; không có evidence OOM trong lab” là nhận định có căn cứ. “Docker Engine bị crash” sẽ là kết luận sai nếu chỉ nhìn container `Exited`.

## 24. Lab: giữ nguyên container để điều tra rồi mới dọn

Điều này mô phỏng một kỷ luật quan trọng: **đọc bằng chứng trước, xóa đúng đối tượng sau**.

### 24.1. Xác nhận label định danh

```bash
docker inspect evidence-lab-exit23 \
  --format '{{index .Config.Labels "training.scope"}}'
```

Kỳ vọng:

```text
troubleshooting-001
```

Nếu label không đúng, **không thực hiện cleanup** vì bạn có thể đang nhìn container khác.

### 24.2. Kiểm tra không có dữ liệu bền vững

```bash
docker inspect evidence-lab-exit23 \
  --format 'mounts={{json .Mounts}} network_mode={{.HostConfig.NetworkMode}}'
```

Bài lab không khai báo bind mounts hoặc named volumes; `.Mounts` thường là mảng rỗng.

### 24.3. Xóa riêng container đã kết thúc

```bash
docker rm evidence-lab-exit23
```

Không cần `-f` nếu container đã exited. Không xóa image Alpine vì image có thể được nhiều bài lab/project khác sử dụng. Không dùng `docker system prune` hoặc `docker volume prune`.

**Sau `docker rm`, bạn sẽ không còn inspect được container cũ nữa.** Đây chính là lý do phải thu bằng chứng trước thay vì dọn trước.

### 24.4. Bài nâng cao: so event với các nguồn khác

Nếu có quyền đọc journal trên một Linux daemon host:

```bash
sudo journalctl -u docker.service -b --since '15 minutes ago' --no-pager
```

Bạn **không bắt buộc** thấy `APP_STDERR` hay exit code 23 trong daemon journal. Chúng nằm trong process/container log và Engine event stream theo mô hình logging. Nếu muốn so cross-host, ghi rõ journal là của **daemon nào** và timezone nào.

## 25. Ca thực tế A: API restart liên tục sau deploy

**Triệu chứng:** `docker compose ps --all` cho thấy API liên tục `Restarting`, gateway tăng 502/503.

**Thu thập trước khi sửa:**

```bash
docker compose ps --all
docker compose logs --timestamps --tail 200 api
docker compose ps -q api
```

Lấy ID thực tế rồi:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}'

docker inspect CONTAINER_ID \
  --format 'image={{.Image}} restart={{json .HostConfig.RestartPolicy}}'
```

Đối chiếu thời điểm với release pipeline, resolved Compose config **đã được bảo vệ secret**, healthcheck và dependency logs.

### Các giả thuyết có thể kiểm tra

1. Entrypoint lỗi ngay khi boot → app logs/exit code, image command.
2. Không có biến bắt buộc → config source/runtime env được kiểm tra **không in giá trị secret**.
3. DB chưa ready → DB/gateway logs, `depends_on` không thay runtime retries.
4. OOM → `OOMKilled`, cgroup/host metrics, kernel journal.
5. Image sai kiến trúc → image metadata, `exec format error`.
6. Volume permission → UID/GID, mounts, runtime failure message.

**Tránh sửa sớm:** `restart` có thể làm lỗi lặp lại nhanh hơn; `up --force-recreate` có thể xóa layer cũ. Thu trạng thái và tìm nguyên nhân rồi mới triển khai thay đổi phù hợp.

## 26. Ca thực tế B: healthy container nhưng HTTP từ ngoài thất bại

**Triệu chứng:** `docker ps` báo `Up`, `healthcheck` báo healthy, nhưng client ngoài trả `Connection refused` hoặc `502`.

Các bước:

1. Ghi endpoint/host/port từ client đang lỗi.
2. Kiểm tra `docker inspect ... .NetworkSettings.Ports` và `docker port`.
3. Xác nhận app lắng nghe trên đúng port và interface trong container; healthcheck có thể chỉ gọi `127.0.0.1` nội bộ.
4. Xem Compose `ports`, `networks` và host binding `127.0.0.1` vs `0.0.0.0`.
5. Quan sát gateway/load balancer, TLS certificate, DNS và host firewall.
6. So request IDs và timestamp giữa client, gateway và app.

### Kết luận tránh đưa ra quá sớm

- “Container healthy nên Docker networking chắc chắn đúng” → **không đủ**.
- “Docker port đã publish thì Internet chắc chắn vào được” → **sai** nếu bind loopback/firewall/ingress không phù hợp.
- “Mở `--network host` hoặc `--privileged` sẽ sửa” → **không có cơ sở**, tăng rủi ro bảo mật.

Thử connectivity chủ động trên hệ thống production phải tuân theo policy và tránh endpoint ghi dữ liệu.

## 27. Ca thực tế C: dữ liệu “mất” sau khi recreate

**Triệu chứng:** API vẫn chạy nhưng database/table hoặc file upload trống sau `docker compose up -d`.

Cần **ngưng mọi thao tác xóa/reset** và thu:

```bash
docker context show
docker compose config --services
docker compose ps --all
docker volume ls

docker inspect CONTAINER_ID \
  --format 'project={{index .Config.Labels "com.docker.compose.project"}} mounts={{json .Mounts}}'
```

Đối chiếu:

- Cùng daemon/context hay máy khác?
- Tên Compose project trước/sau có khác không?
- Named volume mặc định có prefix project khác?
- Có `external: true` hoặc `name:` làm volume tham chiếu chung?
- App `DATA_DIR` có đổi sau deploy?
- Có migration/bootstrap reset dữ liệu?
- Data từng nằm trong **container writable layer** không?
- Có lệnh `down -v`/`volume rm` hoặc backup/restore nào xảy ra?

**Không kết luận “Docker xóa volume”** chỉ vì app trả dữ liệu rỗng. Volume cũ có thể vẫn tồn tại nhưng container đang gắn volume khác. Nếu cần phục hồi, bảo toàn trạng thái/storage metadata và theo runbook, không gắn volume vào one-off job có quyền ghi mà chưa hiểu hệ quả.

## 28. Ca thực tế D: daemon không hoạt động hoặc Docker API mất kết nối

**Triệu chứng:** mọi lệnh `docker ps`, `compose ps` đều báo không liên lạc được Engine.

Trước tiên kiểm tra context, vì lỗi có thể là sai endpoint, socket hoặc TLS:

```bash
docker context show
docker version
```

Với Linux daemon host do systemd quản lý:

```bash
systemctl status docker.service --no-pager -l
systemctl status docker.socket --no-pager -l
sudo journalctl -u docker.service -b -n 200 --no-pager
sudo journalctl -u containerd.service -b -n 100 --no-pager
```

Hướng điều tra:

- Cấu hình `daemon.json` JSON invalid hoặc xung đột flags/`-H` trong unit.
- Docker socket không đúng path/permission hoặc socket activation.
- `containerd`/runtime bị lỗi.
- Disk/inode đã đầy, filesystem read-only hoặc backing filesystem không mount.
- Network/iptables/bridge errors sau host update.
- Docker Desktop backend/WSL VM chưa chạy.
- Rootless service của user không hoạt động hoặc context trỏ sai socket.
- Remote SSH/TLS, certificate hoặc firewall mất kết nối.

**Không dùng `systemctl restart docker` như phản xạ khi chưa biết lỗi gốc.** Restart có thể gây ảnh hưởng tới mọi containers trên host. Nếu cần thay đổi dịch vụ, phải có quyền, maintenance decision, backup/recovery và verification.

## 29. Bảo vệ dữ liệu nhạy cảm trong evidence bundle

Trạng thái/log/config là tài sản phục vụ điều tra nhưng cũng có thể chứa credential, PII, IP nội bộ, tên registry, filesystem path hoặc thông tin sản xuất.

### Những trường không nên đẩy nguyên vào ticket công khai

- `docker inspect` toàn bộ JSON: đặc biệt `.Config.Env`, command arguments, mount paths.
- `docker compose config`: resolved env, secret source/reference.
- App logs: authorization header, cookies, email, token, payload hoặc stack trace chứa connection strings.
- Daemon logs: registry endpoints, network topology, certificate paths và metadata.
- `docker info`/`docker context inspect`: cấu hình host và remote endpoint.
- `docker exec env`, `printenv`: môi trường runtime có thể chứa secrets.

### Quy trình evidence an toàn

1. Thu **ít nhất cần thiết**, chọn đúng IDs và time range.
2. Ghi giờ thu thập và danh tính người thực hiện.
3. Đặt evidence trong kho có ACL, retention, encryption và audit.
4. Redact khi trích dẫn; giữ bản gốc có kiểm soát nếu chính sách incident yêu cầu.
5. Không sửa/xóa bản gốc trước khi hiểu yêu cầu forensics/legal hold.
6. Khi sử dụng công cụ ngoài/cloud scanner, kiểm tra chính sách truyền dữ liệu.
7. Nếu phát hiện token đã lộ qua log, thực hiện rotation/revocation theo security response.
8. Tránh đưa dữ liệu sản xuất vào ví dụ học, screenshot hoặc chat không được phê duyệt.

### Một mẫu biên bản không chứa secret

```text
INCIDENT ID:
UTC START / DETECTED / COLLECTED:
SERVICE / PROJECT:
DAEMON HOST / CONTEXT:
CUSTOMER IMPACT:
CONTAINER IDS (affected / healthy peers):
IMAGE IDS / RELEASE DIGEST:
STATE / EXIT CODE / OOM / HEALTH:
LOG WINDOW:
EVENT WINDOW:
COMPOSE FILES / ENV SOURCE (redacted):
NETWORK / PORT / MOUNT SUMMARY:
HOST RESOURCE / KERNEL EVIDENCE:
CHANGES BEFORE INCIDENT:
HYPOTHESES WITH SUPPORTING / CONTRADICTING EVIDENCE:
NEXT SAFE EXPERIMENT OR CHANGE:
OWNER / APPROVER / ROLLBACK:
VERIFICATION / FOLLOW-UP:
```

Ghi rõ dữ liệu **chưa thu được** và lý do, ví dụ “daemon inaccessible” hoặc “journal boot trước không tồn tại”. Đây là thông tin có giá trị, không nên thay bằng phỏng đoán.

## 30. Một hypothesis tốt phải có phép kiểm chứng phân biệt

Sau khi thu evidence, hãy tránh kết luận chung chung “Docker bị lỗi”.

| Giả thuyết | Evidence ủng hộ | Evidence có thể phản bác | Bước kiểm chứng ít rủi ro |
| --- | --- | --- | --- |
| API bị OOM | `OOMKilled=true`, kernel/cgroup memory pressure | Exit khác, resource normal, không có OOM evidence | Đối chiếu memory limit, metrics tại thời điểm lỗi |
| Ứng dụng nghe sai interface | Health local OK, host port không vào | Internal listener đúng và host mapping OK | Xem container config và listener nếu có quyền |
| Database chưa sẵn | App log timeout, DB health xấu cùng thời gian | DB healthy và request path khác | So gateway/app/DB timeline |
| Config drift sau deploy | Compose model mới khác runtime inspect | Container đã recreate với config hiện tại | So container ID/Created với deploy |
| Image sai | Image ID khác release manifest | Image ID/digest khớp | So artifact theo platform và provenance |
| Volume khác/permission sai | Mount destination/source khác hoặc UID/GID mismatch | Mount đúng và quyền hợp lệ | Inspect mounts, check host/storage metadata |
| Docker daemon chết | `docker version` server không lên; journal fatal error | Context sai, remote network lỗi, daemon vẫn active | Xác minh đúng daemon host + service journal |
| Host disk đầy | `df -h`/`df -i` cạn, daemon errors | Filesystem còn quota, lỗi thuộc path khác | Đối chiếu filesystem và path backing |
| Healthcheck kiểm tra sai endpoint | Container unhealthy nhưng endpoint nghiệp vụ vẫn làm việc | Probe phản ánh đúng request failure | Xem `.State.Health.Log` và hợp đồng readiness |

**Một giả thuyết càng tốt khi nó dự đoán được một quan sát khác với giả thuyết cạnh tranh.** Ví dụ “OOM vs SIGKILL do admin” không thể phân biệt chỉ bằng exit 137; cần OOM flags/kernel logs và audit/operation timeline.

## 31. Chọn sửa nhỏ nhất và xác minh sau thay đổi

Khi đã có nguyên nhân/hypothesis đủ tin cậy, chọn hành động có phạm vi hẹp nhất:

- Lỗi config Compose → sửa đúng biến/field, validate `docker compose config` và triển khai `up` khi cần recreate.
- Image chứa bug → rollback/pin image digest đã kiểm chứng, không chỉ `restart` container cũ.
- DB chưa ready → sửa readiness, retry/timeout, dependency policy thay vì restart lặp vô hạn.
- Volume permission → sửa UID/GID/ACL/mount đúng path, không `chmod 777` hoặc chạy root toàn bộ.
- Host disk pressure → quản lý retention, tìm đúng nguồn dữ liệu, backup trước cleanup có rủi ro.
- Docker daemon config lỗi → validate và áp dụng sửa trong maintenance window, không xóa Docker data root.
- Lỗi gateway route → sửa routing/health-aware pool, không mặc định bỏ qua network security.

### Bằng chứng trước/sau phải so cùng tiêu chí

```text
BEFORE
- error rate: ...
- affected container ID/state: ...
- image ID/digest: ...
- last failing request / timestamp: ...
- volume mount/network/health: ...

CHANGE
- approved action:
- owner/time:
- rollback trigger:

AFTER
- new container ID/state if recreated: ...
- image ID/digest/config match: ...
- readiness + business smoke tests: ...
- latency/error rate + user impact: ...
- data consistency + logs/events over observation window: ...
```

Nếu chỉ thấy lệnh `docker compose up -d` trả thành công mà không thử hành vi người dùng, chưa đủ kết luận đã khôi phục. Cần quan sát thêm trong một cửa sổ đủ phù hợp với loại sự cố.

### Nguyên nhân gốc và bài học hệ thống

Sau khi dịch vụ ổn định, tổng kết:

1. **Trigger:** thay đổi hoặc sự kiện cụ thể.
2. **Mechanism:** cơ chế gây lỗi, được chứng minh bằng evidence.
3. **Why not detected earlier:** thiếu healthcheck, test, alert, capacity hoặc guardrail nào?
4. **Recovery:** hành động nào có hiệu quả, chi phí gián đoạn bao nhiêu?
5. **Preventive actions:** kiểm thử/regression, policy, observability, runbook.
6. **Uncertainty:** điều gì vẫn chưa xác định hoặc dữ liệu đã mất?
7. **Owner/deadline:** ai chịu trách nhiệm xử lý đến nơi đến chốn?

## 32. Các sai lầm chẩn đoán thường gặp

| Nhận định/hành vi | Vì sao sai hoặc thiếu |
| --- | --- |
| “`docker ps` thấy `Up` nghĩa ứng dụng healthy.” | Chỉ thấy main process running, cần health/readiness |
| “Exit 137 chắc chắn do OOM.” | SIGKILL có nhiều nguồn; cần OOM và kernel/metrics |
| “`docker logs` trống nghĩa không có sự cố.” | App có thể chưa start, driver/retention khác |
| “`docker compose config` phản ánh chính xác container hiện tại.” | Model hiện tại có thể đổi sau lần tạo container |
| “`docker pull` đã cập nhật container đang chạy.” | Container giữ image ID đến khi recreate |
| “`docker compose restart` áp dụng environment mới.” | Restart giữ cấu hình khi container được tạo |
| “Volume có tên giống nhau trên hai host là chung dữ liệu.” | Local volumes theo daemon/backend, không tự sync |
| “Nếu client lỗi thì Docker daemon chắc đã chết.” | Context/socket/TLS/remote network cũng có thể lỗi |
| “`journalctl` trên laptop đọc log của remote Docker host.” | Journal là dữ liệu của host nơi lệnh chạy |
| “Chỉ cần screenshot `docker ps` là đủ RCA.” | Thiếu timeline, config, logs, state và resource evidence |
| “`docker events` là nhật ký audit vô hạn.” | Event stream và lịch sử có giới hạn |
| “Khởi động lại trước rồi thu log sau cũng như nhau.” | Có thể mất state, log, writable layer hoặc thời gian |
| “`down -v` là cách dọn lỗi an toàn.” | Có thể xóa dữ liệu volumes |
| “`docker system prune -a` không ảnh hưởng ai khác.” | Có thể dọn artifact dùng cho rollback hoặc project khác |
| “`docker inspect` chia sẻ công khai luôn an toàn.” | Có thể lộ environment, mounts và metadata |
| “Không thấy healthcheck là healthcheck đã pass.” | Có thể không được khai báo |
| “`--network host`/`--privileged` chữa mọi lỗi kết nối/quyền.” | Tăng đặc quyền, thường không giải quyết nguyên nhân |
| “Lỗi OOM thì luôn phải tăng RAM.” | Cần xác định memory leak, concurrency, quota và memory pressure |
| “Một lần HTTP 200 chứng minh outage đã kết thúc.” | Cần SLO/time-window và dữ liệu nghiệp vụ |
| “Đã sửa thành công thì không cần lưu evidence.” | Không có RCA/regression guardrails thì lỗi dễ tái diễn |

## 33. Câu hỏi và bài tập tự kiểm tra

**Bài 1 – Phạm vi.** Bạn nhận cảnh báo API ở server B lỗi, nhưng Docker CLI trên laptop A đang dùng context khác. Ba kiểm tra đầu tiên nên làm là gì? Vì sao `journalctl` trên A có thể gây hiểu nhầm?

**Bài 2 – Exit 137.** Một container `Exited (137)`. Hãy nêu các chứng cứ cần thu trước khi ghi “OOM” vào incident ticket.

**Bài 3 – State vs health.** Container hiện `Up 20 minutes` nhưng có health status `unhealthy`. Lệnh nào cho biết lịch sử healthcheck? Tại sao `Up` chưa đủ?

**Bài 4 – Không có log.** `docker logs` không in gì, nhưng `docker run` lỗi `OCI runtime create failed`. Nên xem nguồn bằng chứng nào?

**Bài 5 – Thời gian.** CI ghi release lúc 10:00 UTC, journal trên host in 17:00 local time, app logs ghi `Z`. Những bước nào giúp tránh kết luận sai về thứ tự?

**Bài 6 – Cấu hình.** `docker compose config` hiện `APP_MODE=prod`, nhưng container đang chạy vẫn nhận `dev`. Có thể do đâu? Vì sao `restart` không đủ?

**Bài 7 – Multi-file Compose.** Một người dùng `-f compose.yaml -f compose.prod.yaml`, người khác chạy không có override. Điều gì cần ghi vào evidence?

**Bài 8 – Image.** Registry có tag `app:release` mới, container vẫn chạy image ID cũ. Dùng lệnh nào để xác nhận, và vì sao `docker pull` không làm container đổi image?

**Bài 9 – Dữ liệu.** Sau `up --force-recreate` app thấy thư mục upload trống. Bạn cần chứng cứ gì trước khi kết luận mất volume?

**Bài 10 – Host port.** App trong container gọi `http://127.0.0.1:8080` thành công, client ở host gọi `http://127.0.0.1:18080` thất bại. Hãy liệt kê đường điều tra.

**Bài 11 – Disk.** `docker system df -v` nhỏ nhưng `df -h` báo filesystem đầy. Nêu những nguồn dữ liệu nằm ngoài thống kê Docker.

**Bài 12 – Security.** Một kỹ sư định đăng toàn bộ `docker inspect` lên issue công khai. Rủi ro gì và cách ghi bằng chứng an toàn hơn?

**Bài 13 – Events.** Vì sao `docker events --since 24h` không nên được coi là audit trail hoàn chỉnh? Nếu phải điều tra lâu dài cần gì?

**Bài 14 – Lab.** Container demo trả exit code 23, `OOMKilled=false`, logs có `synthetic failure`. Kết luận mạnh nhất được hỗ trợ là gì?

**Bài 15 – Việc khẩn.** Dịch vụ đang ghi dữ liệu sai liên tục, người trực chưa thu đủ logs. Có được containment trước không? Cần làm gì để bảo toàn thông tin?

**Bài 16 – Docker Desktop.** Không có `docker.service` trên laptop Windows, Docker CLI `Cannot connect`. Tại sao `sudo systemctl restart docker` không phải câu trả lời?

**Bài 17 – Bằng chứng trước/sau.** Sau khi sửa port mapping, container healthy nhưng người dùng ngoài vẫn thất bại. Hãy đề xuất ba phép kiểm chứng ở các tầng khác nhau.

**Bài 18 – Root cause.** Một log ghi `database connection timed out` ngay sau deploy. Nêu ít nhất ba giả thuyết cạnh tranh và cách phân biệt từng giả thuyết mà không xóa dữ liệu.

### Đáp án định hướng

1. Xem `docker context show`, `docker version` và endpoint/Compose project. `journalctl` trên A đọc journal của A chứ không tự lấy log Docker host B.
2. `State.ExitCode`, `OOMKilled`, `State.Error`/timestamps, kernel OOM journal, cgroup/memory monitoring, Docker events và operation history.
3. `docker inspect CONTAINER --format '{{json .State.Health}}'` khi healthcheck có tồn tại; running chỉ nói process còn sống, không bảo đảm readiness.
4. CLI/API error, `State.Error` nếu container object đã có, daemon/containerd journal và host/kernel logs; app chưa start thì có thể không có stdout/stderr.
5. Quy đổi timezone/UTC, kiểm tra clock sync/NTP, timestamps source, buffering và correlation/request IDs.
6. Container có thể được tạo từ model cũ; `restart` không recreate environment. So container Created/image/config, áp dụng `up` khi thay model theo plan.
7. Thư mục chạy, danh sách/thứ tự `-f`, `--env-file`, project name, CLI version, resolved model đã redact và thời điểm tạo container.
8. `docker inspect CONTAINER --format '{{.Image}}'` và `docker image inspect` theo release reference. Pull chỉ cập nhật image store; service cần recreate/rollout.
9. Docker context, project, tên volume/source/destination, `.Mounts`, app data path, previous release và thao tác `down -v`/migration.
10. App listening address/port, `docker port`, inspect published ports, host bind, Docker Desktop/remote context, firewall/ingress.
11. Host journal, bind mounts, OS files, external storage, logs trên backend khác, inode usage và caches không được thống kê đầy đủ.
12. Environment, command arguments, secret paths, IP/topology có thể lộ. Trích fields cần thiết, redact và lưu bản gốc ở kho ACL phù hợp.
13. Event history có giới hạn, daemon restart/retention có thể làm thiếu; cần audit/observability collector lưu dài hạn với timestamps và access controls.
14. Shell command trong lab đã start rồi tự exit 23; không có bằng chứng Docker ghi nhận OOM kill ở lần chạy ấy. Chưa đủ để kết luận điều gì về workload khác.
15. Có nếu bảo vệ dữ liệu/an toàn là ưu tiên; ghi quyết định, time/action/owner, thu evidence tối thiểu khả thi và theo incident-response runbook.
16. Docker Desktop quản lý backend/VM riêng; cần diagnostics, Docker context, Engine state và platform logs đúng nơi, không áp lệnh systemd Linux sai máy.
17. Nội bộ container/app listener, host port mapping + local host request, gateway/client external route + TLS/firewall và request tracing.
18. DB chưa ready, DNS/network/secret/TLS sai, connection pool cạn hoặc DB quá tải. So DB health, API runtime config đã bảo vệ, network metrics và timeline gateway/DB.

## Tài liệu tham khảo

- [Docker CLI – docker ps](https://docs.docker.com/reference/cli/docker/container/ls/): liệt kê và lọc container theo trạng thái.
- [Docker CLI – docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): metadata runtime, health, mounts, network và Go templates.
- [Docker CLI – docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): timestamps, tail và follow.
- [Docker CLI – docker system events](https://docs.docker.com/reference/cli/docker/system/events/): sự kiện Engine và bộ lọc.
- [Docker CLI – docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/): trạng thái service/container theo project.
- [Docker CLI – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): mô hình sau merge/interpolation.
- [Docker CLI – docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/): log của services trong project.
- [Docker Docs – Docker daemon logs](https://docs.docker.com/engine/daemon/logs/): nhật ký daemon trên Linux, Docker Desktop và các nền tảng.
- [Docker Docs – Logging drivers](https://docs.docker.com/engine/logging/configure/): lưu và truy xuất stdout/stderr container.
- [Docker Docs – Docker context](https://docs.docker.com/engine/manage-resources/contexts/): xác định endpoint Docker CLI.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): vị trí và vòng đời dữ liệu.
- [Docker Docs – Networking](https://docs.docker.com/engine/network/): network, DNS và kết nối container.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): memory/CPU limits và tác động OOM.
- [Docker Docs – HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): trạng thái và lịch sử healthcheck.
- [systemd – journalctl manual](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): lọc nhật ký theo unit, boot, time, priority.

## Kết luận

**Chẩn đoán Docker đáng tin cậy bắt đầu bằng việc bảo toàn trạng thái, log, cấu hình và sự kiện trước khi can thiệp.** Xác định đúng daemon/context/Compose project, ghi container ID cùng thời điểm, kiểm tra `State`/exit/OOM/health, đọc log trong cửa sổ sự cố và đối chiếu events với daemon/kernel journal. Tiếp theo kiểm tra **model Compose hiện tại** so với **runtime container đã tạo**, image ID/digest, mounts, network/ports và tài nguyên host.

Không để một phép đo đơn lẻ dẫn đến kết luận chắc chắn: `Up` không bằng ready, exit 137 không tự bằng OOM, `docker logs` không đại diện daemon logs, Compose config không nhất thiết giống container đang chạy, và image pull không đổi container cũ. Bằng chứng phải được ghép theo timeline, ghi nguồn và hạn chế lộ secret.

Khi đã có giả thuyết có thể kiểm chứng, mới lựa chọn thay đổi nhỏ nhất với owner, backup/rollback và đánh giá tác động. Sau sửa, đo lại **cùng tiêu chí trước/sau**, xác minh cả endpoint người dùng và dữ liệu nghiệp vụ, rồi ghi root cause, điểm chưa chắc chắn và biện pháp phòng ngừa. Làm như vậy giúp xử lý sự cố Docker nhanh hơn mà không đánh đổi tính toàn vẹn dữ liệu hay làm mất dấu vết cần cho lần điều tra tiếp theo.
