# Bảo mật runtime và giảm quyền của container

## Kiểm tra cấu hình bảo mật thực tế bằng inspect trước khi triển khai

File Compose, Dockerfile và lệnh chạy mô tả cấu hình mong muốn, nhưng container được tạo mới là đối tượng mà Docker Engine thực sự lưu cấu hình để chuyển cho runtime. Trước khi đưa một image vào môi trường triển khai, cần xác minh user, capabilities, privileged mode, security options, namespace, mount và device trên container đã được tạo. `docker inspect` cung cấp cấu hình container mà daemon ghi nhận; kết quả này giúp phát hiện sai khác giữa cấu hình dự kiến và cấu hình được áp dụng.

`docker inspect` không tự chứng minh mọi lớp bảo vệ đang được kernel thực thi đúng. Một số giá trị là cấu hình khai báo, một số giá trị phản ánh trạng thái runtime, còn trạng thái hiệu lực như capability của process, `NoNewPrivs`, seccomp mode và LSM label cần được kiểm tra khi container đã chạy trong môi trường kiểm thử. Quy trình tốt kết hợp kiểm tra Compose đã resolve, inspect container được tạo trước khi start, rồi xác minh process thực tế trên staging trước khi promote.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Kiểm tra cấu hình bảo mật bằng inspect giúp xác nhận các lớp giảm quyền của runtime trước khi phát hành, đồng thời tránh để một cấu hình sai như `privileged`, host namespace hoặc bind mount nhạy cảm đi vào production.

### 1. Vì sao phải kiểm tra cấu hình đã tạo?

Một file Compose có thể khai báo `user: "10001:10001"`, `read_only: true` và `cap_drop: ["ALL"]`, nhưng container đang chạy có thể được tạo từ file khác, project override khác, biến interpolation khác hoặc phiên bản cấu hình cũ. Chỉ đọc file nguồn không cho biết container hiện tại đã được tạo với các giá trị nào.

Các nguyên nhân thường làm cấu hình thực tế khác mong đợi:

- Compose merge nhiều file `-f` theo thứ tự, file sau có thể override file trước.
- Biến môi trường trên shell hoặc `.env` làm thay đổi giá trị nội suy.
- Container chưa được recreate sau khi sửa YAML.
- Lệnh `docker run` thủ công tạo container ngoài Compose project.
- Pipeline triển khai dùng image tag khác hoặc digest khác.
- Một cấu hình override ở môi trường staging/production thêm capability, mount hoặc namespace sharing.
- Daemon có cấu hình user namespace, seccomp, AppArmor hoặc SELinux khác với máy phát triển.

Vì vậy, kiểm tra trước triển khai nên trả lời ba câu hỏi:

1. Cấu hình khai báo sau khi merge/interpolation có đúng chính sách không?
2. Container được tạo bởi Docker Engine có lưu đúng các thuộc tính bảo mật mong muốn không?
3. Khi chạy trên host đích, process có danh tính và security state phù hợp không?

### 2. Quy trình kiểm tra theo ba lớp

```mermaid
flowchart TD
    A[Dockerfile + Compose + deployment inputs] --> B[Compose config validation]
    B --> C{Cấu hình khai báo đạt policy?}
    C -->|Không| X[Dừng pipeline và sửa cấu hình]
    C -->|Có| D[Compose create: tạo container chưa start]
    D --> E[docker inspect container object]
    E --> F{User, caps, namespaces, mounts, devices đạt?}
    F -->|Không| X
    F -->|Có| G[Chạy trên staging]
    G --> H[Kiểm tra /proc, LSM, seccomp và mount thực tế]
    H --> I{Runtime enforcement đạt?}
    I -->|Không| X
    I -->|Có| J[Cho phép promote theo release process]
```

Lớp đầu kiểm tra cấu hình đã resolve. Lớp thứ hai kiểm tra object container mà daemon đã tạo. Lớp thứ ba cần process đang chạy để xác minh trạng thái kernel. Nếu chỉ cần kiểm tra cấu hình trước khi start, `docker compose create` tạo container mà chưa khởi động tiến trình; nếu cần đọc `/proc/1/status` hoặc LSM context thì phải chạy container trên môi trường kiểm thử có kiểm soát.

### 3. Kiểm tra Compose đã resolve

Trước khi tạo container, xác thực file Compose:

```bash
# Kiểm tra cú pháp và tính hợp lệ mà không in cấu hình
docker compose config --quiet

# Xem các service sau khi phân tích
docker compose config --services

# Xem danh sách container hiện thuộc project
docker compose ps --all
```

`docker compose config` hợp nhất các file Compose, xử lý override và nội suy biến. Đây là bước hữu ích để phát hiện lỗi YAML, biến bắt buộc chưa có và cấu hình service không hợp lệ.

Lệnh `docker compose config` không phải lệnh an toàn để đưa nguyên output vào log công khai. Nếu environment có password, token hoặc connection string, output đã resolve có thể chứa giá trị đó. Trong pipeline, ưu tiên `--quiet` để xác thực; nếu cần xem nội dung, dùng môi trường có kiểm soát và không lưu artifact/log chưa được redaction.

### 4. Tạo container để inspect trước khi start

Với Compose, `create` tạo container cho service mà không khởi động tiến trình:

```bash
docker compose create api

# Lấy ID container của service
docker compose ps -aq api
```

Lấy ID vào biến shell và inspect:

```bash
CID=$(docker compose ps -aq api | head -n 1)
test -n "$CID" || { echo "container api was not created" >&2; exit 1; }

docker inspect "$CID"
```

Trong kiểm tra bảo mật tự động, không nên in toàn bộ JSON inspect ra log vì object container có thể chứa environment, command hoặc metadata nhạy cảm. Hãy dùng `--format` để lấy đúng trường cần đánh giá. Nếu cần kiểm tra image mà chưa tạo container, có thể dùng `docker image inspect` để xem metadata image như `Config.User`, nhưng image inspect không thay thế container inspect vì các thuộc tính runtime như capabilities, mount và namespace nằm trong cấu hình container.

Nếu deployment dùng `docker run` thay vì Compose, có thể dùng `docker create` với cùng các tùy chọn dự kiến rồi inspect container ID trước khi start. Cần bảo đảm lệnh kiểm tra và lệnh triển khai dùng cùng bộ tham số; nếu không, kết quả kiểm tra không đại diện cho cấu hình production.

### 5. Kiểm tra user và UID/GID

Trường `.Config.User` cho biết user được cấu hình cho process container. Ví dụ:

```bash
docker inspect --format 'ConfiguredUser={{.Config.User}}' "$CID"
```

Giá trị mong đợi có thể là `10001:10001`, `app` hoặc một user non-root đã được tạo trong image. Nếu giá trị rỗng, không nên tự động kết luận process là root hay non-root mà chưa xem cấu hình user trong image:

```bash
IMAGE=$(docker inspect --format '{{.Config.Image}}' "$CID")
docker image inspect --format 'Image={{.Id}} DefaultUser={{.Config.User}} RepoDigests={{json .RepoDigests}}' "$IMAGE"
```

Nếu cả container config và image default user đều không chỉ định user, tiến trình thường chạy với UID 0 trong container. Chính sách triển khai nên yêu cầu user không đặc quyền trừ khi có lý do được phê duyệt.

Không dùng `docker inspect` để kết luận UID trên host chỉ từ `.Config.User`. Nếu user namespace mapping được bật, UID trong container có thể được ánh xạ sang subordinate UID/GID trên host. Kiểm tra `UsernsMode`, cấu hình daemon và `/proc/<pid>/uid_map` khi container chạy.

### 6. Kiểm tra privileged mode và Linux capabilities

`HostConfig.Privileged` phải là `false` đối với workload ứng dụng thông thường. Kiểm tra:

```bash
docker inspect --format \
  'Privileged={{.HostConfig.Privileged}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}}' \
  "$CID"
```

Chính sách least privilege thường yêu cầu:

- `Privileged=false`.
- Drop các capability không cần thiết; có thể dùng `cap_drop: ["ALL"]` rồi chỉ add lại capability cụ thể đã được đánh giá.
- Không có `CAP_SYS_ADMIN`, `CAP_SYS_MODULE`, `CAP_SYS_PTRACE` hoặc capability rộng khác nếu workload không có lý do rõ ràng.
- Mọi capability được add đều có mục đích, chủ sở hữu và phê duyệt.

Ví dụ cấu hình Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    privileged: false
    cap_drop:
      - ALL
    cap_add: []
```

`CapDrop` và `CapAdd` phản ánh cấu hình container được daemon lưu. Để xác minh capability hiệu lực của process đang chạy, đọc `CapEff` trong `/proc/<pid>/status` hoặc `/proc/1/status` từ trong container. `docker inspect` một mình không hiển thị đầy đủ capability bitmask sau khi kernel áp dụng mọi lớp policy.

### 7. Kiểm tra security options: no-new-privileges, seccomp và LSM

Kiểm tra các security option đã cấu hình:

```bash
docker inspect --format \
  'SecurityOpt={{json .HostConfig.SecurityOpt}} AppArmor={{.AppArmorProfile}} ProcessLabel={{.ProcessLabel}} MountLabel={{.MountLabel}}' \
  "$CID"
```

Các mục cần xem:

- `no-new-privileges:true`: ngăn process có thêm privilege qua một số cơ chế khi thực thi chương trình khác.
- `seccomp=...`: profile lọc system call. Nếu không khai báo profile tùy chỉnh, Docker trên Linux thường áp dụng profile mặc định, trừ khi cấu hình daemon/runtime thay đổi.
- `apparmor=...`: profile AppArmor nếu host hỗ trợ và policy được áp dụng.
- SELinux labels: `ProcessLabel` và `MountLabel` có thể cho biết label runtime gắn cho process/mount khi SELinux được bật.

Không diễn giải `SecurityOpt=[]` thành “không có seccomp”. Docker có thể áp dụng default seccomp profile mà không cần ghi một tùy chọn explicit trong object container. Tương tự, AppArmor/SELinux phụ thuộc host và runtime; cần xem profile/label thực tế và log audit khi kiểm tra staging.

Ví dụ Compose:

```yaml
services:
  api:
    image: example/api:1.0
    security_opt:
      - no-new-privileges:true
      - seccomp=./security/api-seccomp.json
      - apparmor=docker-default
```

Chỉ dùng custom seccomp profile đã được kiểm thử với workload và runtime đích. Tên profile AppArmor hoặc khả năng sử dụng tùy distro và cấu hình host; không giả định `docker-default` luôn có sẵn ở mọi nền tảng.

### 8. Kiểm tra read-only root filesystem

`HostConfig.ReadonlyRootfs` phản ánh việc root filesystem của container có được cấu hình read-only hay không:

```bash
docker inspect --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' "$CID"
```

Với ứng dụng có thể chạy read-only, giá trị mong đợi là `true`. Những đường dẫn cần ghi nên được cấp mount riêng với phạm vi hẹp, chẳng hạn tmpfs cho `/tmp` hoặc volume cho `/var/lib/app`.

Ví dụ Compose:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: volume
        source: api-data
        target: /var/lib/api

volumes:
  api-data: {}
```

Read-only root filesystem không làm các volume hoặc tmpfs trở thành read-only. Phải kiểm tra riêng từng mount để bảo đảm chỉ những đường dẫn cần ghi mới có quyền ghi.

### 9. Kiểm tra mount và phát hiện host path nhạy cảm

`docker inspect` cung cấp danh sách mount thực tế trong `.Mounts`. Các trường quan trọng gồm `Type`, `Source`, `Destination`, `Mode`, `RW` và `Propagation`:

```bash
docker inspect --format '{{range .Mounts}}{{printf "type=%s source=%s destination=%s rw=%v propagation=%s\\n" .Type .Source .Destination .RW .Propagation}}{{end}}' "$CID"
```

Rà soát từng mount:

- Source có phải thư mục/file đã được phê duyệt không?
- Destination có hẹp và đúng mục đích không?
- `RW=false` nếu ứng dụng chỉ cần đọc?
- Có mount `/`, `/etc`, `/root`, `/home`, SSH directory, Docker data-root hoặc thư mục hệ thống không?
- Có mount `/var/run/docker.sock` hoặc socket quản trị khác không?
- Có mount đè lên thư mục ứng dụng làm che file cần thiết không?
- Có propagation mode rộng hơn nhu cầu không?

Mount Docker socket rootful thường trao quyền điều khiển Docker daemon rất lớn và cần được xem như quyền quản trị host. Một bind mount read-write vào thư mục nhạy cảm cũng có thể cho container thay đổi dữ liệu host dù container chạy non-root.

Để kiểm tra nhanh các mount được cấu hình read-write:

```bash
docker inspect --format '{{range .Mounts}}{{if .RW}}{{printf "RW %s -> %s\\n" .Source .Destination}}{{end}}{{end}}' "$CID"
```

Danh sách RW không tự động là lỗi; volume dữ liệu ứng dụng có thể cần ghi. Điều quan trọng là source, destination, quyền và mục đích có nằm trong allowlist đã phê duyệt hay không.

### 10. Kiểm tra device và device requests

Container ứng dụng thông thường không nên được cấp thiết bị host nếu không có yêu cầu. Kiểm tra:

```bash
docker inspect --format \
  'Devices={{json .HostConfig.Devices}} DeviceRequests={{json .HostConfig.DeviceRequests}}' \
  "$CID"
```

`Devices` có thể liệt kê ánh xạ device cụ thể; `DeviceRequests` thường được dùng cho yêu cầu thiết bị như GPU qua runtime/plugin. Xác minh mỗi thiết bị có đúng major/minor, quyền đọc/ghi/mknod và mục đích. Không cấp toàn bộ `/dev` hoặc bật privileged để giải quyết lỗi thiết bị.

Nếu workload cần GPU, kiểm tra cả cấu hình device request, runtime/toolkit và chính sách host. `docker inspect` cho thấy yêu cầu container, nhưng việc thiết bị thực sự khả dụng cần xác minh trên staging bằng công cụ runtime/vendor tương ứng.

### 11. Kiểm tra namespace mode và user namespace

Các trường namespace quan trọng trong `HostConfig` gồm:

```bash
docker inspect --format \
  'UsernsMode={{.HostConfig.UsernsMode}} PidMode={{.HostConfig.PidMode}} IpcMode={{.HostConfig.IpcMode}} NetworkMode={{.HostConfig.NetworkMode}} CgroupnsMode={{.HostConfig.CgroupnsMode}}' \
  "$CID"
```

Đối với workload thông thường:

- Tránh `PidMode=host` vì container sẽ chia sẻ PID namespace host.
- Tránh `IpcMode=host` nếu không có nhu cầu chia sẻ IPC với host.
- Tránh `NetworkMode=host` nếu không cần dùng trực tiếp network namespace host.
- Xác nhận user namespace mapping theo chính sách daemon; `UsernsMode` rỗng không nhất thiết có nghĩa mapping tắt, vì daemon có thể bật `userns-remap` mặc định.
- Cgroup namespace và chế độ mặc định phụ thuộc kernel/runtime; không suy diễn chỉ từ một trường rỗng.

Một container có thể có network mode là tên user-defined bridge network thay vì chuỗi `bridge`. Hãy xác định mode thực tế và xem network attachment khi cần; không coi mọi giá trị khác `host` đều giống nhau.

### 12. Kiểm tra image identity và default user

Runtime security phụ thuộc cả image được triển khai. Cần xác minh image ID/digest và user mặc định:

```bash
IMAGE=$(docker inspect --format '{{.Image}}' "$CID")
docker image inspect --format \
  'Id={{.Id}} User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} RepoDigests={{json .RepoDigests}}' \
  "$IMAGE"
```

Image ID là content identifier cục bộ; RepoDigests giúp xác định digest từ registry nếu image được pull theo digest. Trong pipeline production, nên pin image bằng digest hoặc xác minh digest được ký/attest theo supply-chain policy. Không chỉ dựa vào tag có thể thay đổi như `latest`.

Không in toàn bộ `.Config.Env` vì image/container metadata có thể chứa biến nhạy cảm. Cũng không đưa command line có token trực tiếp vào output audit. Nếu entrypoint/cmd chứa credential, cần chuyển sang secret file/provider và tránh log nguyên văn.

### 13. Kiểm tra cấu hình runtime bằng một lệnh audit chọn lọc

Có thể lấy một tập trường quan trọng mà không dump toàn bộ inspect JSON:

```bash
docker inspect --format '
Name={{.Name}}
Image={{.Config.Image}}
User={{.Config.User}}
Privileged={{.HostConfig.Privileged}}
ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}
CapAdd={{json .HostConfig.CapAdd}}
CapDrop={{json .HostConfig.CapDrop}}
SecurityOpt={{json .HostConfig.SecurityOpt}}
UsernsMode={{.HostConfig.UsernsMode}}
PidMode={{.HostConfig.PidMode}}
IpcMode={{.HostConfig.IpcMode}}
NetworkMode={{.HostConfig.NetworkMode}}
Devices={{json .HostConfig.Devices}}
Mounts={{json .Mounts}}
' "$CID"
```

Đây là điểm bắt đầu cho người vận hành; với audit tự động, nên chuyển output sang JSON đã lọc theo schema allowlist rồi đánh giá bằng policy engine. Tránh xuất `Config.Env`, labels hoặc command đầy đủ nếu có khả năng chứa secret.

### 14. Ví dụ policy kiểm tra trước khi cho phép triển khai

Một policy cơ bản cho service API có thể yêu cầu:

| Kiểm tra | Điều kiện mong đợi | Hành động khi không đạt |
|---|---|---|
| User | Non-root được chỉ định rõ | Chặn release, yêu cầu khai báo UID/GID |
| Privileged | `false` | Chặn release |
| Capabilities | Không add capability ngoài allowlist; drop phần không cần | Chặn hoặc yêu cầu phê duyệt ngoại lệ |
| No-new-privileges | Bật | Chặn hoặc yêu cầu giải trình |
| Seccomp | Default hoặc custom profile được phê duyệt | Chặn nếu `unconfined` không có ngoại lệ |
| AppArmor/SELinux | Profile/label theo chính sách host | Cảnh báo hoặc chặn theo môi trường |
| Root filesystem | Read-only nếu workload hỗ trợ | Yêu cầu mount writable path riêng |
| Namespace | Không chia sẻ host PID/IPC/network ngoài allowlist | Chặn release |
| Mount | Không có host path/socket nhạy cảm ngoài allowlist | Chặn release |
| Device | Chỉ thiết bị đã phê duyệt | Chặn release |
| Image | Digest được phê duyệt | Chặn release |

Policy cần tính tới ngoại lệ hợp lệ, ví dụ agent giám sát host hoặc network appliance có nhu cầu đặc biệt. Ngoại lệ nên gắn với service, môi trường, chủ sở hữu và thời hạn; không nên biến thành mặc định toàn module.

### 15. Kiểm tra cấu hình thực tế khi container đã chạy trên staging

Container được tạo nhưng chưa start có thể inspect cấu hình Docker, nhưng chưa có PID để đọc trạng thái kernel của process. Sau khi chạy trên staging, lấy PID và kiểm tra:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' "$CID")
test "$PID" -gt 0 || { echo "container is not running" >&2; exit 1; }

# Trên host Linux: UID/GID, capabilities, no_new_privs và seccomp mode
grep -E '^(Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' "/proc/$PID/status"

# UID mapping của process
cat "/proc/$PID/uid_map"
cat "/proc/$PID/gid_map"

# LSM context nếu host cung cấp
cat "/proc/$PID/attr/current"
```

Trong `/proc/<pid>/status`, `NoNewPrivs: 1` cho biết cờ no-new-privileges đã được bật cho process; `Seccomp: 2` cho biết process đang ở seccomp filter mode, nhưng không chỉ ra tên profile. `CapEff` là bitmask capability hiệu lực. `/proc/<pid>/attr/current` có thể hiển thị AppArmor profile hoặc SELinux context tùy LSM/host.

Các lệnh này cần quyền đọc phù hợp trên host và phải chạy trên Linux host nơi container thực thi. Docker Desktop chạy Linux container trong VM; `/proc` của Windows host không đại diện process trong Linux VM. Trong môi trường đó, dùng cơ chế kiểm tra được hỗ trợ bên trong VM/runtime hoặc staging Linux.

### 16. Kiểm tra mount read-only và filesystem thực tế

`ReadonlyRootfs=true` cho biết Docker đã cấu hình root filesystem read-only. Khi container chạy, có thể xác minh mount option trong mount namespace:

```bash
docker exec api sh -c 'grep -E " / | /app | /tmp " /proc/self/mountinfo'
```

Mountinfo có format phức tạp; các option `ro`/`rw` nằm trong trường mount options và superblock options. Không nên chỉ grep một chuỗi tùy tiện rồi kết luận toàn bộ filesystem đã read-only. Đối chiếu `docker inspect .Mounts`, rootfs setting và mount table thực tế.

Một bài kiểm tra ghi file có kiểm soát có thể xác nhận đường dẫn ứng dụng cần bất biến thực sự không ghi được. Chỉ thực hiện trên staging và thư mục thử nghiệm; không tạo file thử hoặc sửa dữ liệu trong production khi chưa có kế hoạch.

### 17. Phân biệt cấu hình khai báo, cấu hình daemon và trạng thái kernel

Một số trường không thể được hiểu độc lập:

| Lớp | Nguồn kiểm tra | Ví dụ |
|---|---|---|
| Image | `docker image inspect` | Default user, entrypoint, image ID/digest |
| Compose/deployment input | `docker compose config --quiet` và file đã resolve trong môi trường kiểm soát | User, cap drop, mount, security_opt |
| Container object | `docker inspect` | `.Config.User`, `.HostConfig.Privileged`, `.Mounts`, namespace modes |
| Daemon/host | `docker info`, daemon config, kernel/LSM state | Rootless, userns-remap, default seccomp, AppArmor/SELinux support |
| Process runtime | `/proc/<pid>/status`, uid_map, attr/current | UID, capabilities hiệu lực, no_new_privs, seccomp mode, LSM label |

Ví dụ, `SecurityOpt` rỗng trong inspect container không chứng minh seccomp bị tắt, vì daemon có thể dùng default profile. `UsernsMode` rỗng cũng không nhất thiết chứng minh user namespace remapping không hoạt động nếu daemon đặt chế độ mặc định. Cần kết hợp inspect container với cấu hình daemon và trạng thái process.

### 18. Lưu kết quả audit mà không làm lộ dữ liệu nhạy cảm

Kết quả kiểm tra bảo mật thường được lưu vào CI artifact, ticket hoặc hệ thống compliance. Chỉ lưu các trường cần thiết:

- Container/service name, image digest, môi trường và timestamp.
- Kết quả pass/fail theo policy ID.
- User, privileged, capability allowlist, security options và namespace mode.
- Danh sách mount đã được lọc, gồm type, destination, RW và phân loại source; che hoặc chuẩn hóa path nhạy cảm nếu cần.
- Device request và ngoại lệ đã phê duyệt.
- Phiên bản Docker Engine/Compose và thông tin host cần cho việc tái lập.

Không lưu toàn bộ `docker inspect` nguyên trạng nếu `.Config.Env`, command, label hoặc mount source có thể chứa credential, token, customer data hoặc đường dẫn nhạy cảm. Không log secret chỉ để chứng minh rằng secret đã được cấu hình; lưu trạng thái `present`, secret reference hoặc version ID theo chính sách.

### 19. Ví dụ Compose với cấu hình giảm quyền

Ví dụ dưới đây thể hiện một service API thông thường chạy non-root, read-only rootfs, drop capability và không chia sẻ host namespace:

```yaml
services:
  api:
    image: registry.example.com/orders/api@sha256:REPLACE_WITH_APPROVED_DIGEST
    user: "10001:10001"
    privileged: false
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: volume
        source: api-data
        target: /var/lib/api
    ports:
      - "127.0.0.1:8080:8080"
    restart: unless-stopped

volumes:
  api-data: {}
```

Digest ở ví dụ là placeholder, phải thay bằng digest thực đã được phê duyệt. Service không khai báo `network_mode: host`, `pid: host`, `ipc: host`, `devices` hoặc Docker socket mount. Volume writable chỉ gắn vào thư mục dữ liệu cần thiết. Tùy ứng dụng, có thể cần bổ sung capability cụ thể hoặc mount khác; mọi ngoại lệ cần được giải thích và kiểm tra.

Tạo container và inspect trước khi start:

```bash
docker compose config --quiet
docker compose create api
CID=$(docker compose ps -aq api | head -n 1)

docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} Readonly={{.HostConfig.ReadonlyRootfs}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}} Pid={{.HostConfig.PidMode}} Ipc={{.HostConfig.IpcMode}} Network={{.HostConfig.NetworkMode}}' \
  "$CID"

docker inspect --format '{{range .Mounts}}{{printf "%s %s -> %s rw=%v\\n" .Type .Source .Destination .RW}}{{end}}' "$CID"
```

Nếu cấu hình đạt policy, chạy trên staging, xác minh process state và thử chức năng ứng dụng. Sau khi xác nhận image digest, runtime settings và policy result, pipeline mới chuyển sang bước promote theo quy trình release.

### 20. Các lỗi thường gặp khi audit bằng inspect

| Biểu hiện | Nguyên nhân có thể có | Cách xử lý |
|---|---|---|
| File Compose có `user` non-root nhưng inspect cho thấy user rỗng | Container cũ hoặc image default user không như dự kiến | Recreate container và kiểm tra cả image config |
| `SecurityOpt=[]` bị hiểu là seccomp tắt | Docker có thể áp dụng default seccomp mà không ghi explicit option | Kiểm tra daemon default và `/proc/<pid>/status` |
| `UsernsMode` rỗng bị hiểu là không remap | Daemon có thể bật userns-remap mặc định | Kiểm tra `docker info`, daemon config và UID map |
| CapDrop thiếu `ALL` | Compose merge/override làm mất policy | Xem `docker compose config` và container inspect |
| Mount source bất ngờ trỏ vào host path | Override file hoặc biến nội suy sai | Rà `.Mounts`, source allowlist và biến deployment |
| `ReadonlyRootfs=false` dù YAML có `read_only` | Container được tạo từ cấu hình cũ hoặc lệnh chạy khác | Recreate và inspect container mới |
| Container privileged ngoài dự kiến | Override hoặc deployment parameter bật privileged | Chặn release và truy nguồn cấu hình |
| Không đọc được `/proc/<pid>` từ Windows host | Container chạy trong Linux VM của Docker Desktop | Kiểm tra từ Linux VM/staging host hoặc runtime-supported interface |
| Inspect output làm lộ credential | Dump toàn bộ JSON hoặc `.Config.Env` | Dùng format allowlist và redaction |
| Cấu hình inspect đúng nhưng hành vi vẫn sai | Host policy/runtime/LSM hoặc trạng thái kernel khác dự kiến | Kiểm tra process state, audit log và host configuration |

### 21. Checklist trước khi triển khai

- [ ] `docker compose config --quiet` thành công với đúng file và biến của môi trường đích.
- [ ] Image được pin bằng digest đã được phê duyệt.
- [ ] User của container là UID/GID non-root theo chính sách.
- [ ] `Privileged=false`.
- [ ] Capability chỉ gồm quyền cần thiết; capability không cần đã được drop.
- [ ] `no-new-privileges` được bật.
- [ ] Seccomp profile không bị đặt `unconfined`; default/custom profile đã được xác định.
- [ ] AppArmor/SELinux policy và label phù hợp với host.
- [ ] Root filesystem read-only nếu workload hỗ trợ.
- [ ] Mount source/destination/RW được rà soát; không có host path hoặc Docker socket ngoài allowlist.
- [ ] Device và DeviceRequests chỉ gồm thiết bị đã phê duyệt.
- [ ] Không chia sẻ host PID/IPC/network namespace ngoài ngoại lệ đã duyệt.
- [ ] User namespace/rootless mode được xác định rõ từ container và daemon.
- [ ] Container object được tạo và inspect trước khi start.
- [ ] Process runtime trên staging được kiểm tra UID, capabilities, no-new-privileges, seccomp và LSM state.
- [ ] Audit output không chứa environment dump, token hoặc secret.
- [ ] Kết quả policy được lưu cùng image digest, môi trường và thời điểm kiểm tra.

`docker inspect` giúp xác nhận cấu hình mà Docker Engine đã lưu cho container: user, privileged mode, capabilities, security options, rootfs, namespace, mount và device. Để kiểm tra trước khi start, có thể dùng `docker compose create` rồi inspect container object; để xác minh kernel enforcement, cần chạy trên staging và đọc trạng thái process qua `/proc` cùng LSM/runtime evidence. Kết hợp cấu hình Compose đã resolve, inspect chọn lọc và kiểm tra runtime giúp phát hiện sai khác trước khi promote mà không làm lộ secret trong log audit.
