# Kiểm tra quyền thực tế của tiến trình thay vì chỉ dựa vào Dockerfile

## 1. Vì sao `USER app` trong Dockerfile chưa đủ chứng minh container an toàn?

Một Dockerfile có thể kết thúc bằng:

```dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
USER app
CMD ["sleep", "3600"]
```

Nhiều người nhìn `USER app` rồi kết luận: “Container không chạy root, đã đủ an toàn”. Đây mới là **dự định mặc định của image**, không phải bằng chứng đầy đủ về quyền của **tiến trình thực sự chạy**. Khi tạo container, runtime/Compose có thể ghi đè user, bổ sung Linux capabilities, mở quyền thiết bị, bind mount một đường dẫn nhạy cảm hoặc cho tiến trình tương tác với Docker socket. Một tiến trình bắt đầu bằng UID không phải root cũng có thể thực thi chương trình setuid, có file capabilities, nằm trong nhóm có quyền, hoặc được áp dụng các quy tắc kernel khác với điều người viết Dockerfile tưởng tượng.

Các câu hỏi đúng cần trả lời là:

- **Tiến trình nào** đang xử lý request hoặc công việc? PID 1 có phải tiến trình ứng dụng hay chỉ là shell/wrapper? Worker con chạy cùng identity hay khác?
- **Real, effective, saved, filesystem UID/GID** hiện tại là gì, có supplementary groups nào và user namespace đang ánh xạ ra sao?
- **Linux capabilities** thực tế nằm trong `CapEff`, `CapPrm`, `CapBnd`, `CapInh`, `CapAmb` là những bit nào? Có bị thu hẹp bằng `cap_drop`?
- `NoNewPrivs`, seccomp, AppArmor/SELinux, user namespaces/rootless có thực sự có hiệu lực không?
- Root filesystem, bind mounts, named volumes, sockets và device nodes có cho phép **đọc/ghi/thực thi** ngoài phạm vi cần thiết không?
- Docker daemon, Compose, orchestrator hoặc người có quyền truy cập API có thể **ghi đè** những mặc định an toàn từ image theo cách nào?
- Đã thử hành vi **được phép** và **bị từ chối** trong môi trường lab, rồi ghi bằng chứng chưa?

Bài thuộc chương **Bảo mật container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nó áp dụng kiến thức Docker Engine, image, runtime configuration, volumes, resource controls, Compose và security assurance: không chỉ khai báo controls mà còn **xác minh bằng chứng thực tế** rằng tiến trình có quyền vừa đủ cho nhiệm vụ.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Dockerfile image defaults**, **cấu hình Docker/Compose khi tạo container** và **credentials thực của process lúc chạy**.
2. Đọc `id`, `/proc/<pid>/status` và các trường Linux capability/security liên quan mà không nhầm PID 1 với một shell debug.
3. Kiểm tra `Config.User`, `HostConfig.Privileged`, `CapAdd`, `CapDrop`, `SecurityOpt`, `ReadonlyRootfs` và `Mounts` bằng `docker inspect`.
4. Hiểu ranh giới giữa UID 0 trong container và quyền trên host khi có/không có user namespaces hoặc rootless Docker.
5. Thiết kế runtime ít quyền: non-root user, `cap_drop: [ALL]`, `no-new-privileges`, rootfs chỉ đọc, tmpfs/volumes đúng phạm vi, network exposure tối thiểu.
6. Thực hành với lab Alpine có PID 1 `sleep`, đọc credentials/capabilities của **đúng process** và kiểm tra filesystem read-only.
7. Nhận diện rủi ro của `privileged`, Docker socket, host namespaces, device mounts, group membership, setuid binaries và runtime overrides.
8. Lập bảng đối chiếu **yêu cầu quyền → cấu hình → bằng chứng runtime → negative test → quyết định pass/fail** để đưa vào CI/CD hoặc review triển khai.

> **An toàn:** Chỉ thực hành trên Docker host/lab được phép. Không chạy `--privileged`, gắn Docker socket, thử khai thác kernel hoặc can thiệp host security policy. Những bài kiểm tra “bị từ chối” dưới đây chỉ ghi một file test vào đường dẫn lab và đọc các metadata không nhạy cảm; không truy cập secrets của ứng dụng thật. Không có lệnh nào trong bài được thực thi trên máy chủ khi soạn tài liệu này.

## 2. Ba lớp cần kiểm chứng: image, container và process

```mermaid
flowchart TD
    Dockerfile["Dockerfile / image defaults\nUSER, CMD, file owners"] --> Runtime["Docker / Compose runtime config\nuser, capabilities, seccomp,\nsecurity_opt, mounts, namespaces"]
    Runtime --> Kernel["Linux kernel enforcement\nUID/GID, capabilities, LSM,\nseccomp, namespaces, filesystem"]
    Kernel --> Process["Process thực tế\nPID 1 + worker processes"]
    Process --> Evidence["Bằng chứng\n/proc/PID/status, id,\ninspect, mount behavior"]
    Evidence --> Gate{"Đạt yêu cầu least privilege?"}
    Gate -->|Chưa| Fix["Điều chỉnh image, policy,\nCompose hoặc ứng dụng"]
    Gate -->|Đạt| Record["Lưu evidence và giám sát drift"]
```

Ví dụ Dockerfile ghi `USER 10001` nhưng người vận hành tạo container bằng `docker run --user 0`. Trong ảnh image, `Config.User` vẫn cho biết mặc định `10001`, trong khi process được khởi động với UID 0. Nếu chỉ kiểm tra image, bạn bỏ sót override.

Ngược lại, một image mặc định root có thể được chạy với `user: "10001:10001"` trong Compose. Khi đó, kiểm tra chỉ Dockerfile có thể kết luận sai rằng process đang chạy root. Tuy nhiên, override user chưa giải quyết được các quyền khác như privileged mode, devices, capabilities hoặc bind mounts.

### 2.1. Bảng chứng cứ theo tầng

| Tầng | Cấu hình/nguồn thông tin | Có thể xác nhận | Không thể tự xác nhận |
| --- | --- | --- | --- |
| Dockerfile | `USER`, `RUN chown`, `ENTRYPOINT`/`CMD` | Mặc định image và nội dung build | Effective UID/caps của mọi process lúc runtime |
| Image metadata | `docker image inspect .Config.User` | User mặc định image được build | Compose `user` override, process tự đổi identity |
| Container configuration | `docker inspect .Config.User`/`.HostConfig` | Thiết lập runtime mà Engine lưu | Mọi quyền file/LSM/capabilities **đã áp dụng** với từng process |
| Kernel process view | `/proc/1/status`, `/proc/<pid>/status` | Credentials/capabilities/seccomp/NNP hiện tại theo kernel | Quyền thực tế của process **khác** nếu chỉ xem PID 1 |
| Host enforcement | LSM status, userns mapping, filesystem ACL, device permissions | Các lớp kiểm soát bổ sung | Toàn bộ chính sách bảo mật chỉ từ một giá trị |
| Behavioral test | Thử đọc/ghi/truy cập **được cấp phép** và một negative test an toàn | Hành vi thật trong test context | Bảo đảm tuyệt đối không thể bị khai thác |

**Quy tắc:** Một khai báo bảo mật mạnh là **đầu vào** của phép kiểm chứng, không phải kết quả. Một kết luận vững cần ít nhất **kết quả cấu hình + kernel process state + kiểm thử hành vi** phù hợp với threat model.

### 2.2. Root không phải thuộc tính duy nhất của “quyền cao”

Linux dùng nhiều cơ chế phối hợp:

- **DAC (Discretionary Access Control):** UID/GID, nhóm phụ, mode bits, ACL của file/dir.
- **Capabilities:** Chia bớt những quyền truyền thống của UID 0 thành nhóm bit như `CAP_NET_BIND_SERVICE`, `CAP_CHOWN`, `CAP_SETUID`.
- **Mandatory Access Control (MAC):** AppArmor hoặc SELinux theo cấu hình host; có thể chặn thao tác dù DAC cho phép.
- **Seccomp:** Giới hạn các system calls có thể dùng, không phân quyền file theo path.
- **Namespaces:** Cách ly/ánh xạ process IDs, network, mounts, users, IPC và các tài nguyên khác.
- **Cgroups:** Giới hạn/quản lý CPU, memory, PIDs và I/O; không phải cơ chế thay thế phân quyền.
- **Filesystem/mount controls:** Read-only rootfs, read-only bind mounts, mount flags, ownership/ACL.
- **Runtime configuration:** `privileged`, `userns`, host PID/network, devices, security options và Docker API access.

Một tiến trình non-root với bind mount ghi được một thư mục host nhạy cảm vẫn có thể gây hại. Một container root với `privileged` và Docker socket có khả năng tác động host lớn hơn nhiều so với non-root/cap-drop container có network/file access được giới hạn.

### 2.3. Threat model phải nêu tài sản cần bảo vệ

Ví dụ dịch vụ HTTP chỉ cần listen port 8080 và đọc cấu hình không nhạy cảm. Mục tiêu an ninh phù hợp có thể là:

1. Process phục vụ HTTP chạy UID/GID chuyên biệt không phải root.
2. Không yêu cầu Linux capabilities; bounding/effective set được thu hẹp.
3. Không nhận thêm quyền qua `execve` nếu không cần.
4. Không dùng host network/PID namespace, không mount Docker socket, không có devices đặc biệt.
5. Code/rootfs là read-only; chỉ `/tmp` có dung lượng giới hạn nếu app cần scratch.
6. Service không được đọc secrets ngoài phạm vi và không thể ghi lên source host.
7. Chỉ công bố host port theo topology, có authentication/TLS nếu client ngoài thực sự cần.
8. Có bằng chứng kiểm tra cả PID 1 và worker thực thi nghiệp vụ.

Đây là **yêu cầu ví dụ**, không phải mọi container phải có cùng bộ rules. Một agent quản trị, network tool hoặc process cần port thấp có thể cần capability cụ thể, nhưng phải chứng minh nhu cầu và cấp **đúng bit, đúng process, đúng thời gian** thay vì bỏ hết controls.

## 3. Dockerfile `USER` là mặc định, có thể bị ghi đè khi chạy

### 3.1. `USER` tác động tới runtime mặc định và các bước build sau nó

```dockerfile
FROM alpine:3.21

RUN addgroup -g 10001 -S app \
    && adduser -u 10001 -S -G app app

WORKDIR /app
USER 10001:10001

CMD ["sleep", "600"]
```

Trong Dockerfile này:

- `RUN addgroup/adduser` chạy khi **build** (vì chưa có `USER` trước đó).
- `USER 10001:10001` đặt user mặc định cho **các lệnh sau trong build** và process runtime khi không bị override.
- `CMD` mô tả command mặc định khi tạo container, không chứng minh đó là process cuối cùng sẽ chạy sau mọi entrypoint/wrapper.
- UID/GID dạng số giúp giảm phụ thuộc vào name resolution trong `/etc/passwd` giữa các image, nhưng vẫn cần bảo đảm filesystem ownership phù hợp.

Một process có thể cần quyền root ở **giai đoạn build** để cài package và chuẩn bị file, nhưng runtime nên dùng quyền thấp. Không suy “Dockerfile có `RUN apk add` chạy root” đồng nghĩa runtime sẽ root nếu `USER` cuối được set đúng.

### 3.2. Runtime CLI hoặc Compose có thể override

Ví dụ cú pháp, **chỉ chạy trên container lab tự sở hữu**:

```bash
# Dùng image lab được build theo Dockerfile tương ứng.
docker run --rm --user 10001:10001 alpine:3.21 id

# Dockerfile USER 10001 vẫn có thể bị override qua Docker CLI:
docker run --rm --user 0:0 alpine:3.21 id
```

Hai lệnh trên minh họa `--user` chọn UID/GID process được tạo, nhưng dùng image Alpine mặc định để không yêu cầu chuẩn bị Dockerfile trước. **Không dùng `--user 0` trên workloads production chỉ để debug dễ hơn**: người có quyền Docker API mạnh có thể tạo container có quyền cao, và việc đó phải được kiểm soát ở cấp runtime/admission/host access.

Compose:

```yaml
services:
  app:
    image: registry.example.com/team/app:1.0
    user: "10001:10001"
```

`user:` trong Compose có thể override `USER` của image cho container mới. Một lệnh one-off như `docker compose run --user 0` hoặc `docker exec --user 0` cũng có thể tạo **một process khác** với identity khác, tùy runtime policy. Vì vậy, ghi rõ process nào được kiểm tra. `docker exec id` mặc định có thể kiểm tra user của exec command, **không nhất thiết** chính xác user/capabilities của app process.

### 3.3. Tại sao `docker inspect` và `id` có thể trả khác nhau?

```bash
# Chỉ dùng tên container của lab, thay TEN_CONTAINER_ID bằng ID thực.
docker inspect --format \
  'container_user={{.Config.User}} image={{.Image}}' \
  TEN_CONTAINER_ID

docker exec TEN_CONTAINER_ID id
```

Nếu ứng dụng tạo child process qua `su`, `setpriv`, custom entrypoint hoặc setuid binary, PID 1 và child process có thể có identity khác. Nếu một người dùng `docker exec -u 0`, shell debug có UID 0 dù process chính non-root.

Đó không phải lúc nào cũng là dấu hiệu container bị xâm nhập, nhưng là bằng chứng bạn **không thể kết luận quyền của tất cả process** chỉ từ một lệnh `id` trong shell. Đọc trực tiếp `/proc/<pid>/status` cho process đích khi có quyền.

### 3.4. Process startup không nhất thiết trùng `CMD`

Một Dockerfile có:

```dockerfile
ENTRYPOINT ["/usr/local/bin/start.sh"]
CMD ["serve"]
```

Script `start.sh` có thể chạy với root trước rồi drop privileges để chạy app, hoặc ngược lại gọi một helper setuid có quyền cao. Trong trường hợp đó:

- `USER`/`Config.User` là một dữ kiện về startup, không mô tả mọi bước trong process tree.
- Cần xác định PID 1 có phải app server không, app worker nào nhận requests.
- Cần kiểm tra `Exec/CapEff` của process đích và logs startup.
- Nếu image không có `ps`, có thể dùng `/proc`, công cụ observability do tổ chức cấp hoặc host telemetry; không thêm `--privileged` chỉ để cài debugger.

### 3.5. `root` trong container và `root` trên host cần phân biệt

UID 0 trong container khi **không có user namespace mapping** thường ánh xạ trực tiếp tới UID 0 trên host ở tầng DAC, nhưng khả năng tác động host còn bị namespaces, capabilities, mounts, LSM và runtime policy hạn chế. Đây là lý do UID 0 trong container **không mặc nhiên đồng nghĩa toàn quyền host**, nhưng vẫn là bề mặt rủi ro đáng giảm.

Khi dùng **user namespaces** hoặc **rootless Docker**, UID 0 trong container có thể ánh xạ tới UID không đặc quyền trên host. Cần đọc `/proc/<pid>/uid_map`, `gid_map` và Docker daemon context để hiểu mapping. **Không kết luận** “container UID 0 vô hại vì rootless” hoặc “non-root tuyệt đối an toàn” mà không xem devices, socket mounts, host privileges và threat model.

## 4. Đọc credentials thật của một tiến trình Linux

### 4.1. `id` chỉ mô tả process đã chạy chính lệnh `id`

Trong shell của container:

```bash
id
id -u
id -g
id -G
```

`id` thường hiển thị UID, GID và supplementary groups **của process thực thi lệnh**. Nó hữu ích để kiểm tra shell debug, nhưng không chứng minh worker HTTP đang chạy cùng credentials nếu entrypoint/child process tự đổi UID/GID hoặc shell được tạo bằng `docker exec --user ...`.

Đối với service thực tế, phải xác định PID 1 và PID workers; rồi đọc `/proc/<pid>/status` của **đúng đối tượng**.

### 4.2. `/proc/<pid>/status` và bốn bộ UID/GID

Trên Linux có procfs phù hợp:

```bash
# PID 1 của PID namespace container, nếu thực sự là app chính:
grep -E '^(Name|Pid|PPid|Uid|Gid|Groups):' /proc/1/status
```

Ví dụ **giá trị minh họa**:

```text
Name:   sleep
Pid:    1
PPid:   0
Uid:    10001   10001   10001   10001
Gid:    10001   10001   10001   10001
Groups: 10001
```

Thứ tự bốn giá trị trong `Uid:`/`Gid:` là:

1. **Real UID/GID:** nhận dạng gốc của tiến trình theo quy tắc kernel.
2. **Effective UID/GID:** thường dùng để quyết định quyền tại nhiều kiểm tra.
3. **Saved set-user-ID/GID:** cho phép một số chương trình được phép thay đổi identity trở lại theo semantics kernel.
4. **Filesystem UID/GID (fsuid/fsgid):** credentials được dùng cho nhiều kiểm tra quyền truy cập filesystem.

Mặc dù thông thường cả bốn giống nhau, một chương trình setuid hoặc code tự đổi user có thể khiến chúng **khác nhau**. Vì vậy “`id -u` in 10001” chưa mô tả toàn bộ cách kernel kiểm tra file access nếu fsuid/capabilities/ACL khác.

### 4.3. Supplementary groups, ACL và permission trên mount

Trong `/proc/<pid>/status`, `Groups:` thể hiện supplementary group IDs. Một process non-root có thể vẫn đọc/ghi file nhạy cảm nếu thuộc nhóm được cấp quyền. Ngoài `chmod` mode bits còn có POSIX ACL, SELinux/AppArmor labels và mount flags.

Ví dụ:

```bash
# Chỉ đọc metadata; target file phải thuộc lab.
ls -ld /app /tmp
cat /proc/1/status | grep -E '^(Uid|Gid|Groups):'
```

Đừng đoán từ tên user trên `/etc/passwd` rằng quyền như nhau ở mọi image. Nếu host bind mount dùng UID/GID không khớp, `Permission denied` có thể đến từ DAC/ACL hoặc cơ chế labeling chứ không phải thiếu capability.

### 4.4. PID namespace và xác định đúng process

`/proc/1/status` mô tả PID 1 **trong PID namespace bạn đang quan sát**. Nếu dùng `pid: host` hoặc process namespace được chia sẻ, `/proc/1` có thể là process khác, **không phải app container**. Khi container có init wrapper, PID 1 cũng không nhất thiết là application worker.

Một đường kiểm tra từ Docker Engine:

```bash
docker inspect --format \
  'init_pid_on_host={{.State.Pid}} pid_mode={{.HostConfig.PidMode}}' \
  TEN_CONTAINER_ID
```

`.State.Pid` là PID do daemon quan sát trên host Linux thông thường; `.HostConfig.PidMode` cho biết PID namespace mode. **Đừng tự kết luận** process trong container có cùng PID với host hay có quyền xem `/proc` đầy đủ trên mọi Docker Desktop/rootless setup.

Để kiểm tra worker con, có thể dùng `ps` nếu image có, hoặc đọc danh sách `/proc/[0-9]*/status` trong môi trường đủ quyền với đúng process identity. Bài lab phía sau cố ý dùng một process `sleep` làm PID 1 để giảm mơ hồ.

### 4.5. User namespace mapping

Nếu có user namespace:

```bash
cat /proc/1/uid_map
cat /proc/1/gid_map
readlink /proc/1/ns/user
```

Ví dụ mapping hiển thị một dải UID từ container sang host, nhưng **không có một giá trị áp dụng cho mọi daemon**. Có thể thấy mapping identity hoặc subuid/subgid ranges tùy rootful userns-remap, rootless daemon, host OS và namespace. Không suy từ `UID=0` bên trong container rằng host cũng luôn nhìn thấy UID 0 với toàn bộ quyền host.

## 5. Linux capabilities: non-root không phải bằng chứng đủ

### 5.1. Capabilities là các quyền cụ thể của kernel

Một số Linux capabilities thường liên quan container:

| Capability | Mục đích tổng quát | Rủi ro khi cấp không cần |
| --- | --- | --- |
| `CAP_NET_BIND_SERVICE` | Bind một số privileged low ports (phụ thuộc sysctl/userns) | Mở rộng quyền network không cần nếu app đã dùng 8080 |
| `CAP_CHOWN` | Thay owner file trong những điều kiện phù hợp | Có thể làm thay đổi ownership trên writable mounts |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra DAC mode bits | Giảm hiệu lực phân quyền file thông thường |
| `CAP_SETUID` / `CAP_SETGID` | Thao tác thay UID/GID theo semantics kernel | Tăng khả năng thay identity |
| `CAP_NET_ADMIN` | Quản lý nhiều thiết lập network | Mở rộng bề mặt network manipulation |
| `CAP_SYS_PTRACE` | Một số thao tác trace/debug process khác | Có nguy cơ đọc memory/process data |
| `CAP_SYS_ADMIN` | Nhiều thao tác quản trị nhạy cảm | Capability rất rộng, cần tránh khi không bắt buộc |
| `CAP_SYS_MODULE` | Tải/gỡ kernel modules trong điều kiện cho phép | Không phù hợp với application containers |
| `CAP_MKNOD` | Tạo special files/device nodes trong giới hạn | Có thể liên quan quyền truy cập thiết bị |
| `CAP_KILL` | Gửi signals đến processes theo điều kiện | Có thể ảnh hưởng processes khác nếu namespaces/permissions cho phép |

Không phải capability nào cũng cấp toàn quyền cho syscall tương ứng; vẫn có namespaces, seccomp, LSM và kernel policy. Một ứng dụng HTTP lắng nghe port 8080 thường **không cần capabilities bổ sung**, nên `cap_drop: [ALL]` là điểm bắt đầu tốt cho lab.

### 5.2. Năm tập capability trong `/proc/<pid>/status`

```bash
grep -E '^(CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/1/status
```

Có thể nhận các hex bitmasks:

```text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
```

**Đây là ví dụ sau hardening, không phải kết quả mặc định của mọi Docker container.** Ý nghĩa:

- `CapInh` — Inheritable: tập có liên quan đến khả năng kế thừa qua `execve` theo quy tắc kernel.
- `CapPrm` — Permitted: những capabilities process được phép đưa vào effective set trong điều kiện phù hợp.
- `CapEff` — Effective: capabilities **đang có hiệu lực** với kernel permission checks.
- `CapBnd` — Bounding: giới hạn những capabilities có thể được nhận thêm qua một số đường `execve`; thu hẹp bounding set quan trọng để giảm khả năng nâng quyền.
- `CapAmb` — Ambient: capabilities có thể được truyền qua `execve` của chương trình không privileged theo cơ chế kernel.

`CapEff=0` là tín hiệu tốt nhưng **không chứng minh tuyệt đối** tiến trình không thể nhận thêm quyền về sau hoặc không thể ghi host mounts. Kiểm tra `CapPrm`, `CapBnd`, `CapAmb`, `NoNewPrivs` và quyền filesystem. Không suy một chuỗi hex thành danh sách capability bằng cách đoán: công cụ `capsh --decode=...` hoặc `getpcaps` có thể hỗ trợ trên host/tool image được cấp phép, nhưng **không mặc định có trong Alpine/distroless**.

### 5.3. `cap_drop: [ALL]` và cấp lại capability tối thiểu

Compose có thể yêu cầu:

```yaml
services:
  app:
    image: example/app:1.0
    cap_drop:
      - ALL
```

Nếu một chức năng cần `CAP_NET_BIND_SERVICE`, cấu hình có thể là:

```yaml
services:
  app:
    image: example/app:1.0
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
```

Nhưng trước khi cấp, hỏi: **ứng dụng có thể dùng container port 8080 thay vì privileged port không?** Host publishing `-p 443:8080` thường không yêu cầu app trong container bind port 443. Ngoài ra, trên các Linux setups hiện đại, sysctl `net.ipv4.ip_unprivileged_port_start` có thể ảnh hưởng khái niệm low port trong network namespace; đừng suy chỉ từ số port rằng một process chắc chắn cần capability.

### 5.4. File capabilities và setuid chương trình có thể ảnh hưởng quyền tương lai

Một executable trên filesystem có thể có setuid bit hoặc file capabilities (xattrs). Khi `execve`, các cơ chế này có thể thay credentials/capability sets theo các quy tắc kernel, trừ khi bị kiểm soát bởi `NoNewPrivs`, mount `nosuid`, LSM hoặc policy khác.

Vì vậy **không chỉ kiểm tra `CapEff` của một shell debug**, mà phải kiểm tra process thực thi nghiệp vụ và xác minh ứng dụng không phụ thuộc helper nâng quyền ngoài dự kiến. Đừng chạy một setuid exploit hay tùy ý bật capability để “thử an ninh” trên host dùng chung; lab ở mục sau chỉ kiểm tra cấu hình và những hành vi filesystem vô hại.

## 6. `NoNewPrivs`, seccomp và LSM: quyền phải được kiểm tra theo nhiều lớp

### 6.1. `no-new-privileges`: chặn một số con đường nhận thêm quyền khi exec

Linux hỗ trợ cờ `no_new_privs`. Khi bật, tiến trình và hậu duệ của nó không được nhận **quyền mới** qua `execve` theo những cơ chế như setuid/setgid và file capabilities vốn có thể làm tăng privilege. Trong Compose:

```yaml
services:
  app:
    image: example/app:1.0
    security_opt:
      - "no-new-privileges:true"
```

Có thể kiểm tra process từ kernel:

```bash
grep '^NoNewPrivs:' /proc/1/status
```

Giá trị `NoNewPrivs: 1` là tín hiệu cờ đang bật đối với process này. Nếu `0`, bạn cần kiểm tra runtime config, cách start và kernel support; không tự kết luận Compose đã enforce chỉ vì YAML chứa `security_opt`.

**Phạm vi của control:** `no_new_privs` không tự bỏ các capabilities hiện đã có, không tự thay UID 0 thành non-root, không hạn chế Docker socket, không làm filesystem read-only. Do đó phải phối hợp với `cap_drop`, user, seccomp, LSM, mount policy và hạn chế Docker API.

### 6.2. Seccomp kiểm soát system calls, không phải policy theo tên file

Docker thường sử dụng một seccomp profile mặc định trên Linux Engine được cấu hình hỗ trợ. Seccomp filters ở kernel giúp giới hạn những syscalls mà process có thể gọi, ví dụ một số hoạt động nhạy cảm liên quan kernel namespaces, keyrings hay debugging. Trên Linux:

```bash
grep -E '^(Seccomp|Seccomp_filters):' /proc/1/status
```

`Seccomp: 2` thường nghĩa là **filter mode**. `Seccomp: 0` là không có seccomp filter theo trường đó; `1` là strict mode. Một số kernel có `Seccomp_filters` thể hiện số filters gắn vào process.

Nhưng:

- `Seccomp: 2` **không cho biết đầy đủ profile nào** đang được áp dụng hoặc syscalls nào bị chặn.
- Các Docker Engine/rootless/kernel/OS combinations có thể dùng chính sách khác nhau.
- `HostConfig.SecurityOpt` có thể không liệt kê **default profile** mà daemon áp dụng ngầm.
- Một process có thể thất bại syscall vì thiếu capability, LSM hoặc seccomp; không thể chỉ từ `Operation not permitted` kết luận nguồn chặn.
- **Không** thêm `seccomp=unconfined` chỉ để vượt lỗi vận hành trên production; cần xác định syscall requirement và review profile trước.

Muốn xác minh một rule quan trọng, cần cấu hình profile đã được kiểm soát, kiểm tra nó có hiệu lực và kiểm thử hành vi phù hợp trên môi trường cách ly. Đừng tạo syscall khai thác thật hoặc probe host kernel không cần thiết cho bài học.

### 6.3. AppArmor/SELinux: kiểm soát bổ sung ở host

Tùy hệ điều hành, Docker có thể hoạt động cùng AppArmor hoặc SELinux. Chúng thuộc lớp MAC và có khả năng chặn các thao tác dù UID/GID và capabilities trông hợp lệ.

Trên một số hệ thống Linux:

```bash
cat /proc/1/attr/current
```

Kết quả có thể mang tên AppArmor profile như `docker-default (enforce)`, một SELinux security context hoặc giá trị khác; file có thể không tồn tại/không đọc được tùy kernel/LSM/container setup. Cũng có thể dùng thông tin security options từ Docker Engine:

```bash
docker info --format '{{json .SecurityOptions}}'
```

Đây là **thông tin năng lực/chế độ của daemon**, không đồng nghĩa tất cả containers có cùng policy hay một profile đang enforce mọi quyền cần thiết. Muốn xem SELinux labels của host mounts/process có thể cần công cụ có sẵn trên host và quyền phù hợp; không cấp `--privileged` để đọc thông tin nếu không được phép.

### 6.4. Read-only rootfs, mount permissions và `nosuid`

`read_only: true` của Compose đặt root filesystem container ở chế độ read-only theo khả năng runtime. Tuy nhiên, một bind/named volume được mount **writable** vẫn có thể ghi nếu UID/GID/ACL/LSM cho phép.

```yaml
services:
  app:
    image: example/app:1.0
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - type: volume
        source: app-data
        target: /var/lib/app
        read_only: false

volumes:
  app-data:
```

Ý định: code/rootfs không bị sửa qua filesystem bình thường; `/tmp` dành cho scratch; `/var/lib/app` là state bền vững. **Không suy** “read-only rootfs” đồng nghĩa container không ghi được ở đâu hoặc không thể dùng network. Mount flags như `nosuid`, `noexec`, `nodev` và các quyền của volume phụ thuộc chính sách host/runtime/mount type; cần kiểm tra đúng điểm mount và các đường ghi.

Ngược lại, nếu app cần ghi log/temporary files nhưng bạn không cấp vị trí phù hợp, nó có thể lỗi `EROFS`, `Permission denied` hoặc không khởi động. Giải pháp là **tách dữ liệu tạm và state** khỏi source, không phải bỏ hết read-only controls.

### 6.5. Quyền network và devices không được suy chỉ từ UID

Một process non-root đôi khi vẫn có thể gửi request ra mạng, listen trên port cao, truy cập UNIX sockets hoặc giao tiếp với services nội bộ. `cap_drop: [ALL]` không tự ngắt kết nối network. Muốn kiểm soát egress/ingress cần network topology, DNS, firewall và policies phù hợp.

Device access phụ thuộc `devices`, device cgroup và capabilities/LSM. Container `privileged` có thể có mức tiếp cận devices/kernel rộng hơn hẳn; phải tránh nếu ứng dụng không có nhu cầu đặc biệt và có policy phê duyệt riêng khi thực sự cần.

## 7. User namespaces, rootless Docker và host boundary

### 7.1. Vì sao `id -u = 0` chưa xác định được host UID?

Một process thấy UID 0 **bên trong user namespace** nhưng có thể được ánh xạ thành một UID không đặc quyền ngoài namespace. Ví dụ trên một host có user namespace mapping, `/proc/1/uid_map` có thể biểu diễn quan hệ:

```text
# CHỈ MINH HỌA; số và dải thực tế phụ thuộc host.
         0     100000      65536
```

Có nghĩa container UID 0 trong namespace đó ánh xạ sang host-side UID khác 0 theo mapping được áp dụng. Trên host khác có thể thấy identity mapping. **Không copy giá trị minh họa này để cấu hình userns.**

Đọc trong container:

```bash
cat /proc/1/uid_map
cat /proc/1/gid_map
readlink /proc/1/ns/user
```

Để hiểu security boundary cần biết **namespace nào** process đang thuộc, daemon chạy rootful/rootless và cách volumes/devices được ánh xạ.

### 7.2. Rootless Docker không đồng nghĩa rootless process

**Rootless Docker** nói về cách Docker daemon/container runtime được vận hành trong user namespace của tài khoản không có quyền root host. Một container chạy dưới rootless daemon vẫn có thể nhìn thấy UID 0 **bên trong namespace của nó**, hoặc chạy UID 10001 theo `USER`. Đây là hai lớp khác nhau:

- Quyền của **Docker daemon trên host**.
- Credentials của **process ứng dụng trong container**.

Rootless giúp giảm một số rủi ro từ daemon/runtime trên host, nhưng không loại bỏ nhu cầu hạn chế mounts, secrets, network, capabilities và quyền của tài khoản host. Một socket điều khiển rootless daemon vẫn cho phép tạo/sửa containers và thao tác tài nguyên mà tài khoản đó kiểm soát. Đừng coi nó là tài nguyên công khai an toàn.

### 7.3. Userns-remap, ownership và bind mount

Nếu host file được sở hữu bởi UID 1000 nhưng process trong container ánh xạ UID khác, bind mount có thể báo permission denied dù `USER app` trông đúng. Cần xác định:

1. Process UID/GID tại namespace đang dùng.
2. Mapping host/container qua `uid_map`/`gid_map`.
3. Owner, group, ACL, SELinux labels và mount mode của **file trên Docker host**.
4. Docker rootless/userns-remap policy và khả năng idmapped mounts của platform nếu dùng.

Không nên sửa bằng `chmod 777`, cấp `privileged` hoặc tắt user namespaces ngay khi gặp quyền truy cập file. Với dev bind mounts, bố trí UID/GID và ownership đúng; với deploy, chuẩn bị ownership của named volume trong image/init workflow đã được review.

### 7.4. Các namespace và host sharing có thể phá kỳ vọng cách ly

Một container có `network_mode: host`, `pid: host` hoặc mounts host nhạy cảm không còn mức cách ly giống Docker bridge/PID namespace mặc định. Quyền thực tế phải xét **cả host namespace exposure**:

| Cấu hình | Cần chú ý |
| --- | --- |
| `network_mode: host` | Dùng host networking theo OS/runtime support; ingress/egress boundary khác bridge |
| `pid: host` / `--pid=host` | Có thể nhìn namespace process host; kết hợp capabilities/debug quyền cao rất rủi ro |
| `privileged: true` | Mở rộng capabilities/devices và có thể làm suy yếu nhiều sandbox controls |
| `devices:` | Cấp thiết bị cụ thể; phải xác minh path, quyền và device cgroup |
| Bind mount `/`, `/etc`, `/var/run` | Có thể expose dữ liệu hoặc socket nhạy cảm trên host |
| Bind Docker socket | Process có thể điều khiển Docker daemon qua API, rủi ro vượt xa UID hiện tại |

Thực hành container security phải luôn hỏi: **UID/capabilities cho phép thao tác gì trên những tài nguyên thực sự được gắn vào container và những namespaces nó tham gia?** Không chỉ hỏi “có root không?”.

## 8. Xây ma trận quyền và bằng chứng trước khi chọn lệnh kiểm tra

Đối với HTTP service chỉ phục vụ port 8080, tạo bảng mục tiêu:

| Yêu cầu | Khai báo kỳ vọng | Bằng chứng kiểm tra | Negative test an toàn |
| --- | --- | --- | --- |
| Process chính non-root | Dockerfile `USER` và Compose `user` | `/proc/1/status` UID/GID | So không có effective UID 0 |
| Không cần extra capabilities | `cap_drop: [ALL]` | `CapEff/CapPrm/CapBnd/CapAmb` | Không chạy thử khai thác capability |
| Không nhận thêm quyền từ exec | `no-new-privileges:true` | `NoNewPrivs: 1` | Kiểm tra flags, không thực thi setuid exploit |
| Syscall sandbox phù hợp | Docker default/custom seccomp | `Seccomp` process, policy runtime | Chỉ test syscall được phép trong lab nếu cần |
| LSM đang enforce | Host AppArmor/SELinux policy | `/proc/1/attr/current`, host telemetry | Không disable LSM để “thử” |
| Rootfs không ghi được | `read_only: true` | `HostConfig.ReadonlyRootfs` | Thử `touch /app/probe` trên path lab |
| Scratch ghi được | `tmpfs: [/tmp]` | Mount config + thao tác ghi | Thử `touch /tmp/probe` rồi xóa |
| Không có host source bind | Không khai báo source host mounts | `docker inspect .Mounts` | Quan sát danh sách mounts |
| Không có host network | `network_mode: none` trong lab | `HostConfig.NetworkMode` | Không thử scan host |
| Không privileged | `privileged: false` | `HostConfig.Privileged=false` | So cấu hình và devices, không chạy privileged |
| Giới hạn process | `pids_limit: 32` | `HostConfig.PidsLimit`/cgroup | Không fork bomb; chỉ đọc giới hạn |
| Không mount Docker socket | Không cấp `/var/run/docker.sock` | `docker inspect .Mounts` | Chỉ đối chiếu đường dẫn, không kết nối socket |

**Pass/fail không chỉ là tick hộp:** Nếu service cần ghi data mà rootfs read-only làm nó chết, phải cấp **một data volume đúng chỗ** thay vì đơn giản tuyên bố bảo mật tốt. Nếu server cần kết nối database, `network_mode: none` của lab **không phù hợp với deployment thật**; phải dùng network policy đủ chặt nhưng cho phép luồng nghiệp vụ cần thiết.

### 8.1. Cấu hình được yêu cầu có hiệu lực hay không?

Phân biệt:

1. `Dockerfile`/Compose **mong muốn** kiểm soát gì?
2. Docker Engine **lưu cấu hình** gì trong `HostConfig`?
3. Process kernel **đang có** UID/GID/capability/security state gì?
4. Một **hành vi vô hại** cho thấy quyền cho phép/chặn đúng phạm vi chưa?
5. Bằng chứng có gắn với **container ID, image digest, config revision và timestamp** không?

Nếu câu trả lời ở bước 3 hoặc 4 không như kỳ vọng, bài kiểm thử nên **FAIL hoặc cần điều tra**, ngay cả khi Dockerfile trông đẹp.

## 9. Lab: một container tối thiểu, không cần internet hay quyền host đặc biệt

Bài thực hành này dùng Alpine và `sleep` để có **PID 1 rõ ràng**, không cần cài security scanner hay tải scripts từ mạng. Mọi lệnh thực thi chỉ tác động **container lab**; Docker image có thể cần được pull lần đầu từ registry theo policy.

### 9.1. Chuẩn bị file

Trong một thư mục lab mới trên host được phép:

```text
effective-rights-lab/
├── Dockerfile
└── compose.yaml
```

Ví dụ tạo thư mục trên POSIX shell:

```bash
mkdir effective-rights-lab
cd effective-rights-lab
```

Nếu trùng tên thư mục hiện có, chọn tên khác; không ghi đè dữ liệu người dùng. Hai file dưới đây là **nội dung mẫu** để người học tự tạo.

### 9.2. Dockerfile: tạo user và cấp ownership phù hợp

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app \
    && mkdir -p /app \
    && chown 10001:10001 /app

WORKDIR /app
USER 10001:10001

CMD ["sleep", "3600"]
```

Trong lab:

- Alpine có `sh`, `id`, `grep`, `cat`, `touch` để kiểm tra; image distroless có thể không có các tools này.
- `USER 10001:10001` chỉ là mặc định của image; sẽ xác minh lại runtime.
- `/app` được sở hữu bởi UID/GID 10001, cố tình chuẩn bị directory **mà user có thể ghi nếu filesystem writable**. Điều này giúp bài negative test phân biệt dễ hơn việc thất bại chỉ vì DAC owner khác.
- `CMD ["sleep","3600"]` để PID 1 là process `sleep` trong PID namespace thông thường, thay vì shell wrapper.
- Không chứa secrets, Docker socket, network service hoặc lệnh tác động host.

### 9.3. Compose: áp dụng controls ở runtime

```yaml
name: effective-rights-lab

services:
  locked:
    build:
      context: .
      dockerfile: Dockerfile
    image: local/effective-rights-lab:1.0

    user: "10001:10001"
    command: ["sleep", "3600"]

    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"

    read_only: true
    tmpfs:
      - /tmp

    pids_limit: 32
    network_mode: "none"
```

Các mục đích an toàn:

- `user` là ràng buộc trong service config; nếu Dockerfile thay user mặc định, Compose vẫn yêu cầu UID/GID này.
- `cap_drop: [ALL]` yêu cầu bỏ các capabilities mặc định được cấp cho container.
- `security_opt` bật no-new-privileges để giới hạn cơ chế nhận thêm quyền.
- `read_only: true` làm rootfs read-only; `tmpfs: /tmp` tạo vùng scratch khi cần.
- `pids_limit` hạn chế số tasks theo khả năng kernel/cgroup.
- `network_mode: none` không tạo kết nối network thông thường cho lab; vì service chỉ `sleep` nên không cần giao tiếp bên ngoài.
- Không có `ports`, `devices`, host PID namespace hay source bind mounts.
- `privileged: false` được ghi tường minh để thể hiện intent, **không tự thay thế** việc inspect runtime.

**Không copy nguyên file này sang HTTP production:** Một ứng dụng cần DB/network hoặc writable data volume sẽ không hoạt động với `network_mode:none` và chỉ có `/tmp` writable. Least privilege là **đủ quyền theo nghiệp vụ**, không phải khóa mọi thứ rồi mặc kệ service hỏng.

### 9.4. Build và start lab

```bash
docker compose version
docker compose config
docker compose up -d --build
docker compose ps
```

Đọc logs có thể trống do `sleep` không ghi stdout; đây không phải lỗi nếu `ps` cho thấy container đang running. Nếu image không pull được, cần policy registry hợp lệ; không đổi sang unverified image chỉ để chạy được.

Nếu có lỗi `no-new-privileges`, `tmpfs` hoặc `pids_limit` unsupported, cần kiểm tra Docker/Compose/OS/rootless support. **Không lặng lẽ xóa control** rồi báo bài test PASS; phải ghi rõ cấu hình nào chưa enforce.

### 9.5. Nhận diện container ID của service

```bash
docker compose ps -q locked
```

Đặt kết quả vào chỗ `TEN_CONTAINER_ID` ở các lệnh sau; không dùng literal placeholder. Mỗi lần `up --force-recreate` có thể tạo container ID mới, nên đừng lưu cứng ID cũ.

## 10. Lab xác minh: đối chiếu Docker inspect với kernel process state

### 10.1. Image nói gì về user?

```bash
docker image inspect --format \
  'image_default_user={{.Config.User}} image_id={{.Id}}' \
  local/effective-rights-lab:1.0
```

Mong đợi `image_default_user=10001:10001`. Nhưng đây **chỉ là image default**: chưa chứng minh process hiện tại không bị runtime override.

### 10.2. Docker Engine ghi nhận runtime controls nào?

```bash
docker inspect --format \
  'user={{.Config.User}} privileged={{.HostConfig.Privileged}} readonly={{.HostConfig.ReadonlyRootfs}} pids={{.HostConfig.PidsLimit}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'cap_add={{json .HostConfig.CapAdd}} cap_drop={{json .HostConfig.CapDrop}} security_opt={{json .HostConfig.SecurityOpt}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'network_mode={{.HostConfig.NetworkMode}} mounts={{json .Mounts}}' \
  TEN_CONTAINER_ID
```

Kỳ vọng theo cấu hình: UID/GID `10001:10001`, `privileged=false`, rootfs read-only, pids limit 32, cap drop ALL, security option no-new-privileges, network mode none và tmpfs `/tmp`. `.Mounts`/`HostConfig.Tmpfs` hiển thị mount tùy kiểu runtime; nếu cần, kiểm tra thêm:

```bash
docker inspect --format \
  'tmpfs={{json .HostConfig.Tmpfs}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  TEN_CONTAINER_ID
```

`HostConfig` là **cấu hình Engine lưu**, không phải bằng chứng tuyệt đối rằng mọi OS/kernel đang enforce đúng như bạn kỳ vọng; vì vậy tiếp tục xem credentials trong `/proc`.

### 10.3. Kiểm tra PID 1, không chỉ shell `docker exec`

```bash
docker compose exec locked sh -c '
  echo "=== shell credentials ==="
  id
  echo "=== PID 1 credentials and confinement ==="
  grep -E "^(Name|Pid|Uid|Gid|Groups|CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs|Seccomp|Seccomp_filters):" /proc/1/status
'
```

Vì `locked` chạy `sleep` như PID 1, dòng `Name: sleep` là một tín hiệu bạn đang kiểm tra process chính. Trong lab bình thường, `Uid` và `Gid` của PID 1 có bốn giá trị 10001, `CapEff/CapBnd` được mong đợi là 0 khi drop ALL, `NoNewPrivs: 1` nếu control được thực thi. `Seccomp` có thể cho thấy filter mode trên Linux Docker Engine có default seccomp; **không ép một giá trị Seccomp cho mọi host**.

Nếu `id` của shell debug có cùng user, điều đó hữu ích nhưng **bằng chứng cần lưu là `/proc/1/status` của process chính**. Nếu về sau thay `CMD` thành một wrapper tạo workers, phải tìm và đọc thêm `/proc/<worker_pid>/status`.

### 10.4. Xem user namespace, LSM và mount config

```bash
docker compose exec locked sh -c '
  echo "=== UID/GID namespace mappings ==="
  cat /proc/1/uid_map
  cat /proc/1/gid_map
  echo "=== LSM label if supported ==="
  cat /proc/1/attr/current 2>/dev/null || true
'
```

Kết quả user mapping/LSM khác nhau giữa Linux native, Docker Desktop, rootless, userns-remap, AppArmor/SELinux settings. Nếu `/proc/1/attr/current` báo lỗi, **không tự coi kiểm tra bảo mật PASS hay FAIL**: ghi trạng thái `NOT_OBSERVABLE` và xem các bằng chứng từ host/daemon được phê duyệt.

### 10.5. Negative test vô hại: rootfs không ghi được, tmpfs ghi được

```bash
docker compose exec locked sh -c '
  if touch /app/probe 2>/dev/null; then
    echo "FAIL: /app unexpectedly writable"
    rm -f /app/probe
  else
    echo "PASS: /app is not writable"
  fi

  if touch /tmp/probe; then
    echo "PASS: /tmp is writable"
    rm -f /tmp/probe
  else
    echo "FAIL: /tmp is not writable"
  fi
'
```

Ở Dockerfile lab, `/app` thuộc user 10001, nên khi rootfs read-only thao tác tạo file bị chặn ngay cả với owner bình thường. `/tmp` là tmpfs riêng, cho phép file tạm theo permissions runtime. Bài test chỉ dùng hai file tên `probe` trong container lab và xóa file nếu được tạo.

Nếu kết quả khác, kiểm tra `HostConfig.ReadonlyRootfs`, mounts, uid/gid và lỗi stderr (test đã ẩn stderr của phép ghi `/app` để in dòng PASS/FAIL rõ). Không vội cấp root hoặc privileged để “sửa”.

### 10.6. Vì sao không kết luận mọi quyền từ một negative test?

Thao tác `touch /app/probe` thất bại có thể do rootfs read-only, permissions, ACL, LSM hoặc mount options. Lab đã chuẩn bị `/app` owner 10001 để giảm một yếu tố nhiễu, nhưng trên host khác vẫn có thể có policy khác. Để kết luận **đúng control**, phải kết hợp cấu hình, kernel/mount status và hành vi.

Tương tự, `CapEff=0` không có nghĩa app không thể đọc secrets bị mount nhầm; `network_mode:none` chỉ dành cho lab offline và không chứng minh network policy production an toàn; `NoNewPrivs=1` không chứng minh seccomp đang enforce. **Mỗi yêu cầu bảo mật cần bằng chứng của chính nó**.

### 10.7. Dọn container lab an toàn

Sau khi ghi nhận kết quả:

```bash
docker compose down
```

Chạy từ **đúng thư mục/project lab**. Lệnh này dừng/xóa container/network thuộc project; lab không cần named volume. Không dùng `docker system prune`/`docker volume prune` hoặc `down -v` chỉ để dọn bài. Nếu muốn xóa image local, kiểm tra trước rằng không có container khác sử dụng nó.

## 11. Runtime overrides và process phụ: Dockerfile không phải quyền bất biến

### 11.1. Chứng minh `USER` là mặc định, không phải enforcement boundary

Trong lab, Dockerfile và Compose đều yêu cầu user 10001. Một người **có quyền truy cập Docker API phù hợp** vẫn có thể tạo process exec mới với identity khác. Ví dụ **chỉ trên container lab**:

```bash
# Môi trường user mặc định của exec process.
docker compose exec locked id

# Credentials của PID 1 thực sự đang chạy.
docker compose exec locked \
  sh -c 'grep -E "^(Name|Uid|Gid|CapEff|CapBnd|NoNewPrivs):" /proc/1/status'

# Minh họa quyền của người vận hành được phép:
# Process exec mới UID 0, KHÔNG thay đổi credentials của PID 1.
docker compose exec --user 0 locked id
```

Lệnh cuối không phải khuyến nghị dùng root để debug production; nó minh họa **bề mặt quyền của Docker API**. Process `sleep` PID 1 tiếp tục có UID 10001, nhưng một exec process khác trong cùng container có thể hiện UID 0. Root bên trong một namespace không tự có toàn bộ quyền host do capability drops/userns/LSM/mounts, song việc người dùng Docker API có thể ghi đè identity phải được quản trị.

**Kết luận:** `docker exec id` trả 10001 cho shell debug không chứng minh mọi process của service non-root. Đọc `/proc/<PID thực tế>/status` của process phục vụ nghiệp vụ; nếu image có supervisor, liệt kê workers/helpers cần kiểm tra.

### 11.2. Startup root rồi drop quyền: phải xem cả quá trình

Một số entrypoints chạy dưới UID 0 trong pha khởi tạo để tạo directory/chown volume rồi dùng `gosu`, `su-exec` hoặc `setpriv` chạy app non-root. Ngược lại, một worker hoặc helper có setuid bit/file capability có thể nhận credentials khác khi thực thi.

Cần hỏi:

- PID 1 là app, init hay shell wrapper?
- Trong startup có pha process chạy root không, nó thao tác filesystem nào?
- App runtime chính có dropped quyền **thực sự** chưa?
- Các child workers có cùng effective/fs UID/GID và `CapEff/CapBnd` không?
- Có supplementary groups hoặc writable host mounts cho quyền ngoài dự kiến không?
- Các helper setuid/file capabilities có cần tồn tại trong image runtime không?

Nếu phải cấp quyền một lần khi chuẩn bị volume, có thể thực hiện trong build/provisioning hoặc một bước init được phê duyệt, sau đó chạy app với UID thấp. Không để HTTP process giữ root/capabilities chỉ vì việc tạo data directory ở startup.

### 11.3. `docker exec`, `docker run`, `docker compose run` là process khác

| Công cụ | Đối tượng được tạo | Giới hạn của bằng chứng |
| --- | --- | --- |
| `docker exec ... id` | Process mới trong container hiện có | Không tự mô tả credentials worker đã chạy trước đó |
| `docker exec --user 0 ... id` | Process exec mới UID 0 nếu runtime cho phép | Không làm PID 1 đổi UID |
| `docker run --user ... IMAGE` | Container mới với user runtime được chọn | Không đại diện cho Compose container đã deploy |
| `docker compose run --user ... SERVICE` | Container one-off từ service config với runtime override | Không nhất thiết có port bindings/lifecycle như `compose up` |
| `cat /proc/1/status` | Metadata PID 1 trong namespace được quan sát | Không chứng minh credentials mọi workers |
| `cat /proc/<pid>/status` | Metadata process đích | Chỉ là snapshot, không thay behavioral tests |

Không ghi vào report “image non-root nên workload production non-root” nếu chưa kiểm chứng **đúng container ID, PID và thời điểm**. Một process có thể thay UID giữa các pha lifecycle; audit cần kiểm tra những thời điểm có ý nghĩa.

## 12. Chuyển kiểm chứng thủ công thành security assurance trong CI/CD

### 12.1. Các gate khác nhau giải quyết rủi ro khác nhau

| Gate | Bằng chứng | Không tự chứng minh |
| --- | --- | --- |
| Dockerfile/image review | `USER`, files ownership, base image scan, no secrets | Runtime overrides, capabilities, host mounts |
| Compose/config review | `user`, `cap_drop`, `security_opt`, `read_only`, network | Kernel có enforce với process không |
| Container inspect | `Config.User`, `HostConfig`, mounts, devices, namespaces | Credentials thực của mọi process |
| Kernel process check | UID/GID, `CapEff/CapBnd`, NNP, seccomp, userns mapping | Mọi file-access/LSM control và business permission |
| Behavioral verification | Allow/deny tests, startup và healthchecks | Bảo đảm không có lỗ hổng app/kernel |
| Ongoing monitoring | Runtime changes, privileged/host-mount drift, audit events | Tự thay thế điều tra root cause |

Một chương trình security assurance nên nối **yêu cầu → cấu hình → bằng chứng kernel → phép thử hành vi → quyết định**. PASS lint Dockerfile chỉ là một bước.

### 12.2. Ma trận kết quả mẫu

Các dòng sau là **kết quả giả định** minh họa cách báo cáo, không phải output đã thu từ Docker host:

| Control | Yêu cầu | Bằng chứng bắt buộc | Trạng thái ví dụ |
| --- | --- | --- | --- |
| USER | App non-root | `/proc/<app_pid>/status` Uid/Gid 10001 | PASS |
| CAPS | Không capabilities | `CapEff=0`, `CapBnd=0` + `CapDrop=ALL` | PASS |
| NNP | Không tăng quyền qua exec | `NoNewPrivs: 1` | PASS |
| SECCOMP | Filter mode đúng policy | `Seccomp: 2` và profile đã kiểm chứng | PASS có điều kiện |
| LSM | Profile mong đợi đang enforce | LSM label và host policy evidence | NOT_OBSERVABLE nếu không đọc được |
| ROOTFS | Rootfs read-only | HostConfig + `touch /app/probe` thất bại | PASS |
| TMPFS | Scratch writable | Tmpfs config + `touch /tmp/probe` thành công | PASS |
| MOUNTS | Không host mounts nhạy cảm | `.Mounts` so với allowlist | PASS |
| PRIVILEGED | Không privileged/devices tùy ý | HostConfig + policy review | PASS |
| AVAILABILITY | App vẫn hoạt động | Startup/health/functional smoke test | PASS |

Nếu một control không thể quan sát, dùng `NOT_OBSERVABLE`, `NOT_APPLICABLE` hoặc `NEEDS_REVIEW` **có giải thích**, không tự gán PASS. Một container bị khóa tới mức ứng dụng không phục vụ nghiệp vụ cũng không đạt deployment acceptance.

### 12.3. Metadata làm bằng chứng có thể tái lập

Lưu tối thiểu:

- Source commit, Dockerfile/Compose revision và image registry digest.
- Docker Engine/Compose version, host/kernel, rootless/userns/LSM nếu quan trọng.
- Docker context, project/service/container ID, đúng process PID, thời điểm có timezone.
- Image `Config.User` và container `HostConfig` về user, caps, privileged, security options, namespaces, mounts.
- Kernel fields `Uid`, `Gid`, `Groups`, `CapEff`, `CapBnd`, `NoNewPrivs`, `Seccomp`.
- Kết quả positive/negative test và logs **đã che dữ liệu nhạy cảm**.
- Các ngoại lệ/skip, người review, hành động remediation và lần xác minh tiếp theo.

Container ID thay sau recreate và image tag có thể di chuyển; không chỉ chụp một ảnh màn hình `id` mà không có timestamp/instance identity.

### 12.4. Quy trình release gate

```mermaid
flowchart TD
    Build["Source commit / build image"] --> Static["Review Dockerfile + scan"]
    Static --> Config["Review Compose/runtime config"]
    Config --> Start["Run isolated test container"]
    Start --> Proc["Inspect actual PID credentials\ncaps, NNP, seccomp, userns"]
    Proc --> Test["Functional positive tests\n+ harmless negative tests"]
    Test --> Gate{"Controls + app behavior PASS?"}
    Gate -->|Không| Fix["Fix and retest"]
    Fix --> Config
    Gate -->|Có| Evidence["Store evidence + exceptions"]
    Evidence --> Deploy["Controlled rollout"]
    Deploy --> Monitor["Audit/monitor runtime drift"]
```

Trong production cần chính sách kiểm soát **khả năng override**: ai có quyền Docker API, Compose config nào được duyệt, có cấm `privileged`, host PID/network, Docker socket, `CAP_SYS_ADMIN` và sensitive bind mounts hay không. Không nghĩ một image lint PASS có thể ngăn người có quyền host tạo container mới với flags khác.

### 12.5. Phát hiện drift sau deployment

Một container PASS ở staging có thể khác ở production vì Compose override, image version, userns/rootless mode, LSM policy, mounts hoặc một helper được thêm vào entrypoint. Một người debug còn có thể tạo exec process với UID khác.

Các dấu hiệu cần audit:

- Container mới chạy `Config.User=0` dù policy yêu cầu non-root.
- `HostConfig.Privileged=true`, `CapAdd` có capability nhạy cảm.
- Host-sensitive mounts hoặc `/var/run/docker.sock` xuất hiện.
- `SecurityOpt` bị bỏ hoặc vô hiệu hóa seccomp/LSM theo policy.
- Rootfs đổi từ read-only thành writable.
- Container dùng host network/PID mode ngoài ngoại lệ đã được duyệt.
- Image digest khác release đã phê duyệt.
- App worker hiện `CapEff`/UID khác baseline.

Cần kết hợp Docker events/audit records và kiểm tra container instances mới; **snapshot cũ không đại diện cho container mới**. Khi môi trường hỗ trợ admission/policy engine, enforce cấm cấu hình nguy hiểm trước khi workload được tạo.

### 12.6. Đối với quyền đặc biệt, dùng ngoại lệ có phạm vi

Nếu một agent hoặc network appliance thật sự cần capability/device, phải ghi: owner, lý do nghiệp vụ, quyền cụ thể, thời gian áp dụng, host/network phạm vi, controls bù trừ và ngày review. Đừng dùng `privileged: true` như lựa chọn mặc định khi có lỗi `Operation not permitted`.

## 13. Tình huống vận hành và cách kết luận theo chứng cứ

### 13.1. Dockerfile non-root nhưng Compose yêu cầu UID 0

```yaml
services:
  api:
    image: example/api:1.0
    user: "0:0"
```

**Kết luận:** Runtime ghi đè image default. Kiểm tra `docker inspect .Config.User` và `/proc/<app_pid>/status`, xem ai/điều gì yêu cầu UID 0. Sửa runtime policy hoặc ứng dụng để non-root nếu phù hợp. Image là placeholder.

### 13.2. Non-root nhưng ghi được file host nhạy cảm

App UID 10001 có supplementary group quyền ghi vào thư mục bind `/srv/shared`. **Kết luận:** DAC/ACL/group và mount permissions cho phép thao tác ngoài mong đợi. Kiểm tra `Groups`, host owner/ACL và `.Mounts`; thu hẹp bind source/rights. Không xem non-root là bằng chứng an toàn đủ.

### 13.3. `CapEff=0` nhưng container có Docker socket

Container không có effective capabilities nhưng mount `/var/run/docker.sock` và có quyền kết nối Docker daemon. **Kết luận:** Docker API access là đường quản trị tài nguyên có rủi ro cao, không phụ thuộc đơn giản vào `CapEff`. Loại socket không cần, kiểm soát daemon permissions và dùng API/collector ít quyền.

### 13.4. App không bind được port 80

App non-root báo permission denied khi listen container port 80 trên host/network setup có low-port restriction. **Kết luận:** Trước khi cấp `NET_BIND_SERVICE`, cân nhắc dùng container port 8080 và host mapping 80→8080; kiểm tra `net.ipv4.ip_unprivileged_port_start`, caps hiện tại và policy. Không thêm `NET_ADMIN`/`privileged` vì lỗi một port.

### 13.5. Rootfs read-only làm ứng dụng lỗi

App ghi cache vào `/app/cache` và gặp `EROFS`. **Kết luận:** Tách scratch sang tmpfs hoặc volume phù hợp; cấp write path tối thiểu thay vì bỏ rootfs read-only. Kiểm chứng lại startup/health và dữ liệu bền vững.

### 13.6. `Seccomp: 2` nhưng syscall báo EPERM

**Kết luận:** Seccomp filter mode đang có, nhưng `EPERM` có thể do capability/LSM/DAC/seccomp. Cần xác định syscall và profile được phê duyệt; không tắt seccomp hoặc dùng privileged để che lỗi.

### 13.7. UID 0 trong container của rootless daemon

**Kết luận:** `uid_map` và daemon mode quyết định cách UID 0 ánh xạ ra host; nó không tự tương đương host root. Nhưng vẫn cần least privilege cho application, mounts và bảo vệ socket rootless.

### 13.8. `docker exec id` non-root nhưng helper process có UID khác

**Kết luận:** Shell debug không đại diện cho helper; phải lấy PID helper và đọc `/proc/<pid>/status`, kiểm tra startup/identity transitions.

### 13.9. Dockerfile scan PASS nhưng Compose dùng `privileged`

**Kết luận:** Static image scan không chứng minh runtime đúng. `HostConfig.Privileged`/`Mounts`/caps policy có thể FAIL ngay cả khi Dockerfile hoàn hảo; cần admission review và audit release.

### 13.10. Hai container cùng `USER 10001` nhưng quyền khác nhau

Container A dùng `cap_drop ALL`/rootfs read-only/no host mounts; container B có `CAP_SYS_ADMIN` và writable host bind. **Kết luận:** Cùng UID **không đồng nghĩa cùng effective privileges**. So `CapEff/CapBnd`, mounts, userns, LSM/seccomp, network và hành vi.

## 14. Xử lý lỗi: kiểm tra control nào chặn hành vi nào

### 14.1. Bảng triệu chứng, giả thuyết và bằng chứng

| Triệu chứng | Giả thuyết khả dĩ | Cách xác minh đúng |
| --- | --- | --- |
| Dockerfile có `USER app` nhưng `Uid: 0 ...` | Compose/CLI `user` override, entrypoint đổi UID, xem nhầm PID | `docker inspect .Config.User`, `/proc/<app_pid>/status`, process tree |
| `docker exec id` non-root, HTTP worker vẫn có quyền cao | Shell exec khác worker, worker dùng credentials khác | Đọc status của **worker PID**; xem CapEff/Groups |
| `CapEff=0` nhưng process vẫn sửa file host | Writable bind mount và DAC/ACL cho phép, không cần capability | `.Mounts`, UID/GID/Groups, ACL, behavioral test |
| `NoNewPrivs: 0` dù Compose khai báo NNP | Security option không áp dụng, container cũ, phiên bản/runtime không hỗ trợ | `docker compose config`, HostConfig, recreate hợp lệ, `/proc/PID/status` |
| `Seccomp: 0` | Runtime chưa áp filter, policy opt-out hoặc platform khác | Daemon security options, container config và host/kernel support |
| `Seccomp: 2` nhưng một thao tác bị chặn | Seccomp, capabilities, DAC hoặc LSM | Xác định syscall/action, profile và audit logs; không tắt filter bừa |
| `/proc/1/attr/current` không tồn tại | Host/LSM/procfs khác hoặc thiếu quyền quan sát | Ghi NOT_OBSERVABLE; xem host LSM policy bằng công cụ được phép |
| `/app` không ghi được dù user sở hữu | Read-only rootfs, LSM, permissions hoặc mount flags | `ReadonlyRootfs`, mount mode, `ls -ld`, test path lab |
| `/tmp` không ghi được sau khi bật rootfs RO | Thiếu tmpfs hoặc permissions/mode/size không phù hợp | `HostConfig.Tmpfs`, `Mounts`, UID/GID và error stderr |
| `Permission denied` với named volume | UID/GID host/container mismatch, ACL, SELinux, read-only mount | `uid_map/gid_map`, owner/mode/LSM label, mount RW |
| App listen port 80 bị lỗi, port 8080 được | Low port permission hoặc syscall policy | `CapEff`, `net.ipv4.ip_unprivileged_port_start`, bind requirement |
| `CAP_NET_ADMIN` được cấp nhưng network thao tác vẫn thất bại | Seccomp/LSM, userns hoặc network mode còn giới hạn | Process caps + daemon policy + đúng namespace |
| Container rootless vẫn ghi được file người dùng host | Bind mounts nằm trong quyền của tài khoản chạy daemon | Kiểm tra host user, path permissions và daemon socket policy |
| Container có `privileged: true` ngoài ý định | Compose override, operator flags, admission thiếu | `HostConfig.Privileged`, config source, change records |
| `docker image inspect .Config.User` khác container `.Config.User` | Runtime override | So image ID, container ID, Compose resolved config |
| Container mới FAIL trong khi staging PASS | Khác LSM, rootless/userns, mounts, image digest hoặc Compose settings | So runtime evidence, host characteristics, policy exceptions |
| `docker compose config` PASS nhưng app không chạy | YAML hợp lệ, app cần quyền/paths/network chưa cấp | Logs, `State.ExitCode`, positive smoke test và negative test |
| App không cần capabilities nhưng `CapBnd` vẫn có bit | Chưa drop ALL hoặc process có different bounding set | `CapBnd` process + `HostConfig.CapDrop`, policy review |
| Một helper có UID 0 dù PID 1 UID 10001 | Setuid/helper/supervisor, process privilege transitions | Inventory process IDs, status từng PID, startup policy |
| Rootfs RO nhưng app vẫn ghi /data | Writable volume được mount đúng policy | `.Mounts` RW và target; kiểm tra chủ đích data |
| Không thấy Docker socket trong image nhưng có ở runtime | Runtime bind mount cung cấp socket | `docker inspect .Mounts`, security admission policy |

Không nên quy lỗi `EPERM` về một control duy nhất chỉ dựa vào một dòng log: cùng một hành vi có thể bị từ chối bởi DAC, capability checks, seccomp, AppArmor, SELinux, mount flags hoặc namespace restrictions. Để sửa, xác định **nhu cầu nghiệp vụ** và **control cụ thể** đang chặn; chỉ nới lỏng phần cần thiết, có review và kiểm thử lại.

### 14.2. Runbook khi ứng dụng không chạy sau hardening

**Bước 1 — Kiểm tra đúng Docker daemon/project/container.**

```bash
docker context ls
docker compose version
docker compose config
docker compose ps --all
```

Nếu service đã exited, `docker compose exec` không còn làm việc được. Cần đọc logs, exit code và HostConfig **trước khi** recreate; không tự sửa file khác hoặc bật privileged để “test nhanh”.

**Bước 2 — Đọc lỗi ứng dụng và status.**

```bash
docker compose logs --tail=100 locked

docker compose ps --all
```

Đây là ví dụ service lab `locked`. Với workload thật, thay bằng service tương ứng và kiểm tra timeline trong logs; đừng coi log rỗng là chứng cứ app đang khỏe (lab `sleep` không tạo logs).

**Bước 3 — So khai báo và cấu hình hiện tại.**

```bash
docker compose config

docker inspect --format \
  'user={{.Config.User}} privileged={{.HostConfig.Privileged}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'cap_add={{json .HostConfig.CapAdd}} cap_drop={{json .HostConfig.CapDrop}} security_opt={{json .HostConfig.SecurityOpt}}' \
  TEN_CONTAINER_ID
```

Nếu Compose config đã thay nhưng container chưa được recreate, status/HostConfig có thể vẫn là cấu hình cũ. **Không** nhầm `docker compose restart` với apply config mới. Áp dụng theo quy trình `up -d`/recreate khi đã hiểu ảnh hưởng.

**Bước 4 — Kiểm tra process có đang chạy không.** Nếu còn running, đọc `/proc/<pid>/status` cho đúng process, không chỉ shell exec. Nếu app cần ghi file, xác định path đó thuộc image rootfs, tmpfs, named volume hay bind mount. Nếu app cần network, kiểm tra `network_mode` và endpoint cần thiết.

**Bước 5 — Điều chỉnh từng control có lý do.** Ví dụ app chỉ cần scratch: thêm tmpfs đúng path. App cần database: dùng network được cấp thay vì `network_mode:none`. App cần port 80: ưu tiên bind port 8080 và publish ở host. App cần ghi state: mount volume có ownership đúng. **Không** giải quyết bằng tắt đồng thời seccomp, LSM, NNP, read-only rootfs và capabilities.

**Bước 6 — Test lại cả an ninh lẫn chức năng.** Lưu hai phần: negative test cho path/hành vi phải bị chặn, và positive test cho chức năng nghiệp vụ phải được phép. Đọc lại process credentials sau khi app đã start và có worker thực tế.

### 14.3. Đừng “chữa” một lỗi vận hành bằng thay đổi rủi ro cao

Không nên:

- Bật `privileged: true` để sửa lỗi permission không rõ nguồn.
- Dùng `--security-opt seccomp=unconfined` hoặc tắt LSM mà không phân tích/duyệt policy.
- Mount `/var/run/docker.sock` chỉ để lấy một số liệu mà không có phương pháp least-privilege.
- Bind toàn bộ host `/`, `/etc`, `/proc` hoặc thư mục cá nhân để “dễ debug”.
- Chạy `docker exec --user 0` trên production như một thao tác mặc định.
- Gọi `chmod -R 777` hoặc chown diện rộng trên volume có dữ liệu quan trọng.
- Tăng capabilities theo danh sách dài hơn app thực sự cần.
- Bỏ qua userns/rootless mapping khi sửa quyền host file.
- Đọc/dump `.Config.Env`, process `cmdline` hoặc file secrets vào ticket công khai.
- Khẳng định một `CapEff=0` là đủ chứng nhận container an toàn trước mọi attack.

## 15. Bài tập, câu hỏi tự kiểm tra và checklist security assurance

### 15.1. Bài tập 1 — Phân loại bằng chứng

Được cung cấp bốn kết quả giả định:

```text
Dockerfile:        USER 10001:10001
docker inspect:    Config.User=0:0
/proc/1/status:    Uid: 0 0 0 0
docker exec id:    uid=10001 gid=10001
```

**Câu hỏi:** Có thể có những nguyên nhân nào khiến output `docker exec id` khác PID 1? Dòng nào chứng minh user runtime **hiện tại** của process chính? Trạng thái security PASS hay FAIL nếu policy yêu cầu PID 1 non-root?

### 15.2. Bài tập 2 — Chọn capability tối thiểu

Một ứng dụng chỉ phục vụ HTTP trên container port 8080, không dùng network raw sockets và không quản lý host network. Compose hiện cấp `NET_ADMIN` và `SYS_ADMIN`.

**Yêu cầu:** Đề xuất `cap_drop: [ALL]`, thử positive HTTP request rồi đọc `CapEff`/`CapBnd`. Vì sao nên bỏ quyền không cần thay vì giả định chúng vô hại vì `USER 10001`?

### 15.3. Bài tập 3 — Rootfs chỉ đọc nhưng data volume vẫn writable

App cần lưu file upload vào `/var/lib/app` và cache tạm vào `/tmp`. Không cần thay source code runtime.

**Yêu cầu:** Thiết kế `read_only: true` + `tmpfs: [/tmp]` + named volume ở `/var/lib/app`. Nêu positive test tại hai paths được phép và negative test tại `/app`; giải thích vì sao “rootfs read-only” không có nghĩa container không ghi được ở mọi nơi.

### 15.4. Bài tập 4 — Seccomp/LSM có thực sự enforce?

Process có `NoNewPrivs: 1` và `Seccomp: 2`; `/proc/1/attr/current` trả `Permission denied`. Docker daemon dùng kernel/rootless mode khác staging.

**Yêu cầu:** Báo cáo control nào có thể coi đã quan sát, control nào là `NOT_OBSERVABLE` và cần bổ sung nguồn chứng cứ nào. Vì sao không suy từ một giá trị seccomp rằng mọi syscalls nhạy cảm đều đã chặn?

### 15.5. Bài tập 5 — Docker socket phá giả định non-root

Container chạy UID 10001, `CapEff=0` nhưng group membership cho phép kết nối socket Docker được bind vào `/var/run/docker.sock`.

**Yêu cầu:** Đánh giá phạm vi rủi ro qua Docker API, không cần khai thác socket. Nêu cách hạn chế quyền điều khiển daemon, loại mount và cung cấp telemetry qua collector/API ít quyền.

### 15.6. Bài tập 6 — Rootless và user namespaces

Một process báo `id -u=0` bên trong container; `uid_map` ánh xạ UID container tới UID không đặc quyền trên host.

**Yêu cầu:** Vì sao hai phép quan sát không mâu thuẫn? Cần kiểm tra thêm quyền mount, capabilities, host account/socket và kernel/LSM để xác định mức rủi ro thực tế?

### 15.7. Bài tập 7 — Runtime override làm mất hiệu lực review image

Security scan xác nhận Dockerfile có `USER app`. Deployment bị tạo với `user: "0:0"` và `privileged: true` do một Compose override không được review.

**Yêu cầu:** Nêu control nào đang FAIL, cần inspect những trường gì, kiểm tra `/proc/PID/status` ra sao và cách thiết kế gate chặn override nguy hiểm trước khi rollout.

### 15.8. Bài tập 8 — Lệnh debug không đại diện application process

Một container có supervisor PID 1 và bốn worker PIDs. `docker exec id` trả UID 10001, nhưng worker ghi file nhạy cảm ngoài dự kiến.

**Yêu cầu:** Xác định cách inventory process, xem `/proc/<worker_pid>/status`, supplementary groups, fsuid, CapEff và bind mounts; tránh kết luận từ shell debug.

### 15.9. Câu hỏi tự kiểm tra

1. Vì sao `USER app` trong Dockerfile **không** chứng minh PID 1 luôn chạy non-root?
2. `docker image inspect .Config.User` khác `docker inspect .Config.User` ở đối tượng nào?
3. Cú pháp Compose nào có thể override image user khi tạo container?
4. Tại sao `docker exec id` không đủ chứng minh credentials của HTTP worker?
5. `Uid:` trong `/proc/<pid>/status` có bốn giá trị theo thứ tự nào?
6. Effective UID và filesystem UID khác nhau trong những tình huống nào?
7. `Groups:` và filesystem ACL có thể làm non-root process ghi file host như thế nào?
8. `CapEff`, `CapPrm`, `CapBnd`, `CapInh`, `CapAmb` khác nhau thế nào?
9. Vì sao `CapEff=0` chưa đủ để kết luận process không thể nhận quyền về sau hoặc không có đường truy cập nhạy cảm?
10. `cap_drop: [ALL]` và `cap_add: [NET_BIND_SERVICE]` có vai trò gì?
11. Một app dùng port 8080 có thường cần `CAP_NET_BIND_SERVICE` không?
12. `NoNewPrivs: 1` giới hạn cơ chế nào và không thay thế những controls nào?
13. `Seccomp: 2` cho biết điều gì, không cho biết điều gì?
14. `/proc/<pid>/attr/current` có thể giúp quan sát lớp kiểm soát nào?
15. Vì sao một `EPERM` có thể đến từ DAC, capabilities, seccomp hoặc LSM?
16. `read_only: true` ở service khác với `volumes[].read_only` ở mức mount ra sao?
17. Vì sao một rootfs read-only vẫn có thể ghi vào tmpfs hoặc named volume?
18. `/proc/1/uid_map` giúp hiểu khía cạnh nào của user namespaces?
19. Rootless Docker có tự buộc mọi app process non-root trong container không?
20. Vì sao bind Docker socket vào container non-root vẫn có thể rủi ro?
21. `network_mode: host` và `pid: host` làm thay đổi những ranh giới cách ly nào?
22. Làm sao xác minh `privileged` đã bị tắt thực tế trên container?
23. Tại sao container có cùng user ID vẫn có thể có khả năng tác động host khác nhau?
24. Vì sao phải kiểm tra cả **negative test** và **positive application smoke test**?
25. Khi container bị recreate, container ID và evidence snapshot cũ còn đại diện instance mới không?
26. Khi một control không quan sát được, nên dùng `PASS` hay `NOT_OBSERVABLE`?
27. Quyền nào thường cần kiểm soát ở cấp Docker daemon/admission thay vì chỉ Dockerfile?
28. Những metadata nào cần ghi để một kết quả kiểm tra quyền có thể tái lập?
29. Vì sao nên tách quyền khởi tạo volume và quyền phục vụ HTTP của app?
30. Vì sao security hardening không thể chỉ dựa vào một checklist tĩnh?

### 15.10. Checklist trước khi chấp nhận quyền runtime của container

**Định danh và cấu hình**

- [ ] Đúng Docker context/daemon, project/service và container ID.
- [ ] Ghi image source digest, Dockerfile/Compose revision, thời điểm và host environment.
- [ ] Kiểm tra image `Config.User` **và** container `Config.User` sau runtime override.
- [ ] Kiểm tra `HostConfig.Privileged`, `CapAdd`, `CapDrop`, `SecurityOpt`, `ReadonlyRootfs` và `PidsLimit`.
- [ ] Xem network/PID/user namespace mode và userns/rootless mapping.
- [ ] Inspect mounts/devices: không có Docker socket, host-sensitive paths hoặc thiết bị không được cấp phép.
- [ ] Có chính sách ngăn overrides trái phép của operator/CI/orchestrator.

**Tiến trình và kernel enforcement**

- [ ] Xác định PID 1 có thực sự là app không; liệt kê workers/helpers khi có.
- [ ] Đọc `Uid/Gid/Groups` cho **đúng PID**, không chỉ `docker exec id`.
- [ ] So effective/fs UID/GID với file ownership/ACL trên các mount.
- [ ] Đọc `CapEff/CapPrm/CapBnd/CapInh/CapAmb` và đối chiếu capability allowlist.
- [ ] Xác minh `NoNewPrivs`, seccomp và LSM theo mức observability cho phép.
- [ ] Không tự gán PASS cho control chỉ vì một trường cấu hình tồn tại.
- [ ] Kiểm tra worker/child process và privilege transitions có yêu cầu nghiệp vụ đặc biệt.

**Hành vi được phép và bị chặn**

- [ ] Positive test: process start, phục vụ request/task và truy cập paths được phép.
- [ ] Negative test an toàn: writable source/rootfs paths không cần thiết bị chặn.
- [ ] Ghi vào tmpfs/data volume đúng mục đích, không dùng rootfs để lưu state.
- [ ] Network access chỉ đúng endpoints/ports cần thiết.
- [ ] Không tăng quyền bằng `privileged`/capabilities/host mounts để vượt lỗi chưa phân tích.
- [ ] Kiểm tra health/logs, exit code và errors sau khi áp hardening.

**Quản trị lâu dài**

- [ ] Kết quả pass/fail và exceptions có evidence, owner, timestamp, retention.
- [ ] Có CI/admission policy chặn cấu hình có quyền cao ngoài danh sách duyệt.
- [ ] Có audit và phát hiện drift khi image/config/host/runtime đổi.
- [ ] Logs/inspect outputs được redaction, không lộ secrets hoặc dữ liệu người dùng.
- [ ] Có quy trình rollback và kiểm thử lại sau mỗi thay đổi security context.
- [ ] Quyền Docker API và socket được quản lý riêng, theo least privilege.

### 15.11. Quy tắc kết luận ngắn gọn

| Khẳng định | Cần có bằng chứng |
| --- | --- |
| “Image mặc định non-root” | Dockerfile và image `Config.User` |
| “Container được cấu hình non-root” | Container `Config.User`/Compose config |
| “App process thực sự non-root” | `/proc/<app_pid>/status` UID/GID ở đúng thời điểm |
| “Process hiện không giữ capability” | `CapEff`, `CapPrm` và các sets liên quan |
| “Không dễ nhận thêm capability qua exec” | `CapBnd`/`NoNewPrivs` + policy thực tế |
| “Container không sửa được source/rootfs” | Mount/readonly settings + negative test |
| “Không có host admin channel ngoài ý định” | Mounts/devices/socket/network review |
| “Đủ an toàn để triển khai” | Tất cả controls liên quan **và** ứng dụng vẫn đạt yêu cầu nghiệp vụ/SLO |

**Ghi nhớ:** Dockerfile cho biết **quyền mặc định mong muốn của image**, không chứng minh **quyền thật của tiến trình**. Khi đánh giá container security, phải kết hợp `docker inspect`, `/proc/<pid>/status`, Linux capabilities, `NoNewPrivs`, seccomp, LSM, user namespaces, mounts và behavioral tests. Quan trọng nhất là kiểm tra **đúng process xử lý nghiệp vụ, đúng container instance, đúng thời điểm**, rồi xác nhận cả những việc được phép lẫn những việc phải bị từ chối. Chỉ khi đó cấu hình least privilege mới có bằng chứng đủ rõ để review, triển khai và tiếp tục giám sát.
