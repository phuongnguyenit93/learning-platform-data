# Bảo mật runtime và giảm quyền của container

## Phân biệt root bên trong container với quyền trên host

Một tiến trình có thể hiển thị `uid=0(root)` khi chạy trong container, nhưng điều đó không có nghĩa nó có toàn bộ quyền quản trị trên Docker host. Container sử dụng chung kernel với host, đồng thời được giới hạn bởi user namespace (nếu được bật), các namespace khác, Linux capabilities, seccomp, AppArmor/SELinux và cấu hình runtime. Mức quyền thực tế phụ thuộc cách container được tạo và các tài nguyên host mà nó được phép truy cập.

Ở cấu hình Docker thông thường không bật user namespace, UID 0 trong container có thể ánh xạ trực tiếp tới UID 0 trên host. Tuy vậy, Docker thường loại bỏ nhiều Linux capabilities và áp dụng các lớp cô lập khác, nên root trong container không tự động có toàn bộ quyền của root host. Nếu bật userns-remap hoặc chạy Docker rootless, UID 0 trong container được ánh xạ sang một UID không đặc quyền trên host, tạo thêm một ranh giới bảo vệ quan trọng.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Phân biệt danh tính root bên trong container với quyền trên host giúp thiết kế user, capability, mount và runtime policy phù hợp, giảm tác động khi ứng dụng bị xâm nhập.

### 1. UID 0 chỉ có nghĩa là root trong phạm vi user namespace

Trên Linux, danh tính tiến trình được biểu diễn bằng UID và GID. Trong một user namespace, UID 0 được xem là root đối với các thao tác mà namespace và kernel cho phép. Nhưng user namespace có thể ánh xạ UID bên trong sang UID khác ở namespace cha.

Ví dụ, tiến trình trong container nhìn thấy:

```bash
id
```

```text
uid=0(root) gid=0(root) groups=0(root)
```

Kết quả này chỉ mô tả danh tính mà tiến trình nhìn thấy bên trong container. Muốn biết UID tương ứng trên host, cần xem UID mapping và cấu hình user namespace. Không thể suy ra quyền host chỉ từ dòng `uid=0(root)`.

Linux có nhiều phạm vi cô lập khác nhau:

- **User namespace:** cô lập và ánh xạ UID/GID, đồng thời xác định phạm vi của các capability.
- **Mount namespace:** cung cấp góc nhìn riêng về cây mount và filesystem.
- **PID namespace:** cung cấp không gian PID riêng cho tiến trình trong container.
- **Network namespace:** cô lập interface, route, firewall và socket network.
- **IPC namespace:** cô lập một số cơ chế giao tiếp liên tiến trình.
- **UTS namespace:** cô lập hostname và domain name.
- **Cgroup namespace:** cung cấp góc nhìn riêng về hierarchy cgroup.

Các namespace tạo ra góc nhìn và phạm vi tài nguyên riêng, nhưng không tạo kernel riêng như máy ảo. Quyền truy cập cuối cùng vẫn do kernel host kiểm tra.

### 2. Root trong container mặc định và root trên host

Trong Docker rootful thông thường, nếu không bật user namespace remapping, UID 0 của container thường ánh xạ thành UID 0 trên host. Vì vậy, không nên diễn giải rằng root trong container luôn là một UID host không đặc quyền.

Tuy nhiên, tiến trình container thường bị giới hạn bởi:

- Bộ Linux capabilities mặc định đã được giảm bớt.
- Seccomp profile giới hạn một số system call.
- AppArmor hoặc SELinux policy nếu host đã bật và runtime áp dụng.
- Các namespace tách PID, mount, network, IPC và UTS.
- Cgroup giới hạn tài nguyên CPU, memory, PID và các controller khác.
- Filesystem, device và socket chỉ được truy cập nếu được mount/cấp quyền.

Root trên host chạy trong initial user namespace và thường có quyền quản trị toàn hệ thống: quản lý process của host, mount filesystem, thay đổi network, nạp module kernel, quản lý thiết bị và cấu hình bảo mật. Root trong container không mặc nhiên có các quyền đó, dù UID số học có thể là 0 ở cả hai phía.

| Thuộc tính | Root trong container Docker mặc định | Root trên host |
|---|---|---|
| UID hiển thị | Thường là `0` | `0` |
| User namespace | Thường dùng initial user namespace nếu không bật remap/rootless | Initial user namespace |
| Capabilities | Thường chỉ có tập mặc định đã giảm | Có thể có đầy đủ quyền quản trị |
| PID visibility | Thường chỉ thấy PID trong PID namespace container | Có thể thấy process host theo quyền truy cập |
| Mount view | Mount namespace riêng, với các mount được cấp | Quản lý mount namespace của host |
| Network | Network namespace riêng theo mặc định | Quản lý network stack của host |
| Device access | Chỉ thiết bị được runtime cho phép | Có thể quản lý thiết bị host |
| Tác động | Thường giới hạn vào container và tài nguyên được cấp, nhưng vẫn có rủi ro host | Có thể tác động toàn hệ thống |

Đây là so sánh khái quát. Container dùng `--privileged`, host namespace, bind mount nhạy cảm hoặc Docker socket có thể làm ranh giới yếu đi đáng kể.

### 3. User namespace và UID/GID mapping

User namespace cho phép UID/GID bên trong namespace ánh xạ sang một dải ID khác ở namespace cha. Ví dụ mapping minh họa:

| UID trong container | UID trên host | Ý nghĩa |
|---:|---:|---|
| `0` | `231072` | Root trong container được ánh xạ thành UID không đặc quyền trên host |
| `1` | `231073` | UID 1 trong container ánh xạ sang UID kế tiếp |
| `2` | `231074` | UID 2 trong container ánh xạ sang UID kế tiếp |
| ... | ... | ... |
| `65535` | `296607` | ID cuối trong dải minh họa 65.536 UID |

Mapping thực tế do runtime và cấu hình subordinate UID/GID quyết định. Các số trên chỉ là ví dụ, không phải giá trị mặc định cố định cho mọi Docker host.

Trong `/proc/self/uid_map`, mỗi dòng có ba cột:

```text
         inside-UID   outside-UID   length
```

Ví dụ:

```text
0 231072 65536
```

Nghĩa là UID từ `0` đến `65535` trong user namespace được ánh xạ thành UID từ `231072` đến `296607` trong namespace cha. GID được ánh xạ tương tự qua `/proc/self/gid_map`.

Kiểm tra trong container:

```bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
```

Khi user namespace mapping được bật, tiến trình có thể là root bên trong container nhưng không sở hữu quyền root tương ứng trên host. File bind mount có thể hiển thị UID/GID số khác với kỳ vọng; cần tính đến mapping khi thiết kế quyền sở hữu file và thư mục.

### 4. Docker userns-remap

Docker Engine rootful có thể dùng `userns-remap` để chạy container trong user namespace được ánh xạ sang subordinate UID/GID trên host. Cấu hình thường dùng tài khoản `dockremap` hoặc tài khoản được chỉ định, với dải ID khai báo trong `/etc/subuid` và `/etc/subgid`.

Ví dụ cấu hình minh họa trong `/etc/docker/daemon.json`:

```json
{
  "userns-remap": "default"
}
```

Docker dùng dải subordinate ID phù hợp với cấu hình hệ thống. Cần kiểm tra file `/etc/subuid`, `/etc/subgid` và tài liệu phiên bản Docker đang chạy để biết mapping thực tế.

Một số hệ quả khi bật remapping:

- UID 0 trong container ánh xạ sang UID subordinate không đặc quyền trên host.
- Container khó truy cập trực tiếp file host thuộc root hoặc user khác nếu mapping không có quyền.
- Dữ liệu trong Docker data-root có thể được lưu với ownership đã remap.
- Bind mount cần điều chỉnh owner/permission phù hợp với UID/GID sau mapping.
- Một số workload cần truy cập thiết bị, filesystem đặc biệt hoặc mount host có thể cần cấu hình bổ sung hoặc không tương thích.

Không nên tự `chown -R` toàn bộ thư mục Docker data-root để xử lý lỗi permission. Thay đổi ownership không đúng có thể làm Docker daemon không khởi động hoặc gây hỏng dữ liệu. Hãy xác định mapping, loại mount và đường dẫn cụ thể trước khi điều chỉnh.

### 5. Docker rootless khác với userns-remap

Hai chế độ đều sử dụng user namespace nhưng ranh giới bảo vệ khác nhau:

| Đặc điểm | Userns-remap | Rootless Docker |
|---|---|---|
| Docker daemon | Thường vẫn chạy với quyền root trên host | Chạy dưới tài khoản user không đặc quyền |
| Container UID 0 | Ánh xạ sang subordinate UID/GID | Ánh xạ trong user namespace thuộc tiến trình rootless daemon |
| Phạm vi giảm quyền | Giảm quyền container so với host | Giảm quyền cả daemon và container so với host |
| Cấu hình | `userns-remap` và subordinate ID | Rootless setup, user namespace và runtime/network helper tương ứng |
| Tác động khi daemon bị xâm nhập | Daemon root vẫn là rủi ro lớn trên host | Daemon bị giới hạn trong quyền của user chạy daemon, dù vẫn có thể gây thiệt hại cho dữ liệu user đó |

Rootless không có nghĩa container không thể chạy tiến trình với UID 0 bên trong namespace. Nó có nghĩa UID 0 đó được ánh xạ sang danh tính không đặc quyền trên host, và Docker daemon cũng không cần quyền root toàn hệ thống.

Kiểm tra Docker rootless:

```bash
docker info --format '{{json .SecurityOptions}}'
docker info | grep -i rootless
```

Rootless có một số giới hạn phụ thuộc kernel, cgroup delegation, network driver và cấu hình host. Ví dụ, việc bind port thấp hơn 1024, truy cập thiết bị hoặc quản lý một số loại network có thể cần cấu hình bổ sung. Cần đánh giá workload thực tế trước khi chuyển môi trường.

### 6. Linux capabilities: root không đồng nghĩa có mọi quyền

Linux capabilities chia quyền quản trị truyền thống thành các nhóm nhỏ. Một tiến trình có UID 0 nhưng không có capability tương ứng vẫn có thể bị từ chối một thao tác. Docker mặc định thường loại bỏ nhiều capability nguy hiểm và giữ lại một tập giới hạn để ứng dụng thông thường hoạt động.

Một số capability đáng chú ý:

| Capability | Khả năng tiêu biểu | Rủi ro nếu cấp rộng |
|---|---|---|
| `CAP_SYS_ADMIN` | Nhiều thao tác quản trị kernel, mount và namespace | Rất rộng, có thể làm suy yếu mạnh ranh giới container |
| `CAP_SYS_MODULE` | Nạp/gỡ kernel module trong phạm vi được phép | Có thể tác động kernel host |
| `CAP_SYS_PTRACE` | Trace/inspect process theo phạm vi quyền | Có thể đọc hoặc điều khiển process khác nếu các kiểm tra cho phép |
| `CAP_NET_ADMIN` | Thay đổi cấu hình network | Có thể thay đổi network namespace hoặc cấu hình host nếu dùng chung namespace |
| `CAP_NET_RAW` | Tạo raw/packet socket | Cho phép một số thao tác mạng mức thấp |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền truy cập file DAC | Có thể đọc/ghi file mà UID/GID thông thường không được phép |
| `CAP_CHOWN` | Thay đổi owner/group của file | Có thể thay ownership trên filesystem được mount và có quyền ghi |
| `CAP_MKNOD` | Tạo special file | Kết hợp device access có thể mở rộng bề mặt tấn công |
| `CAP_SYS_CHROOT` | Thay đổi root directory của process | Có thể hỗ trợ một số thao tác filesystem nhạy cảm |

Kiểm tra capability của process:

```bash
grep '^Cap' /proc/self/status
```

Các trường như `CapInh`, `CapPrm`, `CapEff`, `CapBnd` và `CapAmb` biểu diễn các tập capability theo trạng thái tiến trình. Có thể dùng `capsh --decode` trên hệ thống có cài công cụ để giải mã bitmask.

Không nên cấp `CAP_SYS_ADMIN` chỉ để một lệnh trong container chạy được. Hãy xác định system call hoặc thao tác cụ thể cần quyền gì, rồi cấp capability hẹp nhất nếu thực sự cần.

### 7. `--privileged` làm thay đổi ranh giới bảo mật

Chạy container với:

```bash
docker run --privileged image:tag
```

trao cho container quyền rộng hơn nhiều so với cấu hình mặc định. Tùy runtime và nền tảng, chế độ privileged có thể cấp gần như toàn bộ Linux capabilities, nới lỏng device cgroup, cho phép truy cập nhiều thiết bị host và thay đổi một số ràng buộc bảo mật như seccomp hoặc LSM profile.

Container privileged vẫn chạy trong một số namespace riêng theo cấu hình, nhưng các giới hạn đã được nới đáng kể. Không nên coi nó là container “an toàn vì vẫn có container ID”. Một lỗ hổng trong tiến trình privileged có thể tạo đường tác động tới kernel, thiết bị hoặc tài nguyên host.

Nếu workload cần một khả năng đặc biệt, hãy ưu tiên:

1. Xác định đúng thao tác cần thực hiện.
2. Cấp capability cụ thể bằng `--cap-add` thay vì `--privileged`.
3. Chỉ map đúng device cần dùng bằng `--device`.
4. Giữ seccomp và AppArmor/SELinux policy nếu tương thích.
5. Không dùng host PID/network namespace trừ khi có yêu cầu rõ ràng.
6. Chạy với UID/GID không đặc quyền nếu ứng dụng hỗ trợ.

### 8. Namespace tách góc nhìn, không thay thế kiểm soát quyền

Namespace làm cho process trong container có góc nhìn riêng về một số tài nguyên, nhưng không phải mọi thao tác trong namespace đều vô hại với host. Mức cô lập phụ thuộc namespace nào được tạo, capability nào được giữ và tài nguyên host nào được đưa vào container.

Ví dụ:

- PID namespace riêng giúp process trong container không mặc định nhìn thấy toàn bộ process host.
- `--pid=host` chia sẻ PID namespace host, làm container nhìn thấy process host theo quyền và các kiểm soát khác.
- Network namespace riêng tách interface và route; `--network=host` dùng network namespace host, nên thao tác có capability network phù hợp có thể tác động network host.
- Mount namespace riêng tách mount view; bind mount `/` của host vào container lại đưa cây filesystem host vào phạm vi truy cập.
- IPC namespace riêng tách một số IPC object; `--ipc=host` chia sẻ IPC namespace host.

Các tùy chọn host namespace cần được xem là mở rộng quyền truy cập, không phải chỉ là tối ưu hiệu năng. Chỉ bật từng namespace sharing khi workload thực sự cần và đã đánh giá rủi ro.

### 9. Bind mount và Docker socket có thể trao quyền host rất lớn

Ngay cả khi container chạy với UID không phải 0, một bind mount có quyền ghi vào thư mục nhạy cảm trên host có thể cho phép sửa dữ liệu host trong phạm vi quyền của mount. Ví dụ mount `/etc`, thư mục SSH, Docker data-root hoặc thư mục hệ thống vào container có thể làm lộ hoặc thay đổi cấu hình host.

Đặc biệt nguy hiểm là mount Docker socket:

```bash
docker run -v /var/run/docker.sock:/var/run/docker.sock image:tag
```

Docker daemon rootful thường có quyền rất cao trên host. Người có thể gọi API qua socket có thể tạo container mới với privileged mode, mount filesystem host hoặc điều khiển workload khác. Vì vậy, quyền truy cập Docker socket thường gần tương đương quyền quản trị host, dù process gọi socket không có UID 0.

Nguyên tắc:

- Không mount Docker socket vào ứng dụng thông thường.
- Nếu automation cần điều khiển Docker, dùng một cơ chế có authorization/proxy và scope hành động giới hạn; không giả định socket Unix tự cung cấp RBAC.
- Không mount thư mục host nhạy cảm nếu chỉ cần một file cấu hình; mount read-only khi có thể.
- Kiểm tra source và target của mọi bind mount trong Compose/`docker run`.
- Tách quyền truy cập daemon khỏi quyền pull/push image trong registry.

### 10. Device access và host filesystem

Container không mặc định được phép truy cập mọi thiết bị host. Docker quản lý danh sách device và device cgroup policy. Tùy chọn `--device` cấp một thiết bị cụ thể vào container; `--privileged` có thể nới rộng quyền truy cập device đáng kể.

Ví dụ cấp một thiết bị cụ thể:

```bash
docker run --rm \
  --device=/dev/video0:/dev/video0:r \
  camera-app:1.0
```

Chỉ cấp quyền đọc trong ví dụ nếu ứng dụng không cần ghi. Kiểm tra major/minor, permission và capability cần thiết. Không cấp toàn bộ `/dev` hoặc privileged chỉ vì một thiết bị không hoạt động.

Tương tự, bind mount filesystem host có thể đưa file vào container nhưng không tự động thay đổi UID mapping. Quyền đọc/ghi vẫn chịu DAC permission, ACL, mount option, LSM policy và user namespace mapping.

### 11. Seccomp, AppArmor và SELinux bổ sung cho UID/capabilities

Giảm UID và capabilities là một lớp bảo vệ; runtime còn có thể giới hạn system call và hành vi truy cập tài nguyên:

- **Seccomp:** lọc system call mà tiến trình được phép gọi. Docker thường áp dụng profile mặc định trên Linux nếu không bị vô hiệu hóa.
- **AppArmor:** gán profile kiểm soát truy cập file, capability và một số hành vi của process.
- **SELinux:** dùng label và policy mandatory access control để kiểm soát truy cập đối tượng.
- **No-new-privileges:** ngăn process có thêm privilege qua một số cơ chế như setuid/setgid executable hoặc file capability khi exec.
- **Read-only root filesystem:** giảm khả năng ghi thay đổi vào filesystem gốc của container.

Ví dụ:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  my-company/api:1.0
```

Ứng dụng cần hỗ trợ chạy với UID/GID được chỉ định và không ghi vào các đường dẫn read-only. Nếu cần ghi log/cache, mount riêng các thư mục cần thiết với quyền tối thiểu. `--cap-drop ALL` có thể làm ứng dụng hoặc entrypoint không hoạt động nếu thực sự cần capability; chỉ bổ sung capability cụ thể sau khi xác định nhu cầu.

Seccomp/LSM profile cụ thể phụ thuộc host. Không tắt tất cả lớp bảo vệ để sửa một lỗi permission mà chưa xác định nguyên nhân.

### 12. Chạy ứng dụng bằng user không phải root

Nên tạo user riêng trong image và dùng user đó để chạy ứng dụng:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app app

COPY --chown=app:app app.jar /app/app.jar
USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Với base image Alpine, lệnh tạo user/group khác, ví dụ `addgroup -S` và `adduser -S`. Cần dùng đúng package/tool có trong base image.

Chỉ thị `USER` đặt user mặc định cho các instruction `RUN` tiếp theo và process mặc định khi container chạy, trừ khi runtime override bằng `--user` hoặc cấu hình tương ứng. `USER 10001:10001` giảm quyền DAC của ứng dụng; nó không tự bật userns-remap và không thay thế capability/seccomp/LSM policy.

Kiểm tra:

```bash
docker run --rm my-company/api:1.0 id
```

Nếu ứng dụng cần ghi thư mục dữ liệu, tạo thư mục và đặt owner trong lúc build hoặc mount volume với UID/GID phù hợp. Không chạy ứng dụng root chỉ để né lỗi ownership.

### 13. Ví dụ UID mapping và quyền file bind mount

Giả sử container chạy với UID `10001`, nhưng host bind mount thư mục `/srv/app-data` vào `/app/data`. Kernel kiểm tra quyền dựa trên danh tính đã ánh xạ và quyền file ở host.

Trong cấu hình không remap, UID 10001 trong container thường tương ứng UID 10001 trên host. Với userns-remap, UID 10001 có thể ánh xạ sang một subordinate UID khác. Vì vậy, file có owner `10001:10001` trên host không nhất thiết được xem là thuộc user `10001` trong container khi mapping khác nhau.

Chẩn đoán permission:

```bash
# Trong container
id
stat -c '%u:%g %a %n' /app/data
cat /proc/self/uid_map
cat /proc/self/gid_map

# Trên host
stat -c '%u:%g %a %n' /srv/app-data
```

Đừng giải quyết mặc định bằng `chmod 777`. Xác định mapping, owner, group, ACL và quyền cần thiết; sau đó cấp quyền hẹp cho đúng UID/GID hoặc group. Với userns-remap, cần ánh xạ owner theo subordinate ID hoặc dùng volume do Docker quản lý phù hợp.

### 14. Kiểm tra danh tính và security options của container

Một số lệnh hữu ích:

```bash
# User trong container
docker exec app id

# UID/GID mapping và capability của process
docker exec app sh -c 'cat /proc/self/uid_map; cat /proc/self/gid_map; grep "^Cap" /proc/self/status'

# Cấu hình user, privileged, capabilities và namespace mode
docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} Userns={{.HostConfig.UsernsMode}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} PidMode={{.HostConfig.PidMode}} NetworkMode={{.HostConfig.NetworkMode}}' \
  app

# Security options daemon
docker info --format '{{json .SecurityOptions}}'
```

Trên host, lấy PID init của container và kiểm tra UID/capability của process:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' app)
grep -E '^(Uid|Gid|Cap|NoNewPrivs):' "/proc/$PID/status"
cat "/proc/$PID/uid_map"
```

Các trường trong `/proc/<pid>/status` mô tả process cụ thể. `CapEff` là effective capability bitmask; cần giải mã đúng theo Linux capability definitions. Không nên chỉ xem cấu hình Compose mà bỏ qua trạng thái container đã tạo.

### 15. Kubernetes: root trong container và securityContext

Kubernetes cho phép khai báo UID/GID và các giới hạn bảo mật trong `securityContext`. Ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: example/api:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

`runAsNonRoot` yêu cầu runtime xác minh process không chạy UID 0. `runAsUser`/`runAsGroup` đặt danh tính process; `allowPrivilegeEscalation: false` hạn chế việc tăng privilege; `capabilities.drop: ["ALL"]` loại bỏ capabilities được cấp; `readOnlyRootFilesystem` làm root filesystem read-only; `RuntimeDefault` yêu cầu seccomp profile mặc định của runtime.

Các trường này không tự động chứng minh user namespace đã được bật. User namespace support trong Kubernetes phụ thuộc phiên bản, runtime và cấu hình cluster. Cần phân biệt `runAsUser` (chọn UID trong container) với user namespace mapping (ánh xạ UID giữa namespace và host).

### 16. Những cấu hình làm yếu ranh giới container

| Cấu hình | Vì sao rủi ro | Hướng giảm thiểu |
|---|---|---|
| `--privileged` | Cấp nhiều capability/device và nới policy | Tránh dùng; cấp capability/device cụ thể |
| Mount Docker socket | Có thể điều khiển daemon rootful và tạo container quyền cao | Không mount; dùng API/proxy có authorization hẹp |
| `--pid=host` | Nhìn thấy process host và mở rộng khả năng tương tác | Dùng PID namespace riêng |
| `--network=host` | Chia sẻ network stack host | Dùng bridge hoặc network riêng |
| Bind mount `/` hoặc `/etc` | Đưa filesystem nhạy cảm của host vào container | Chỉ mount đúng path cần thiết, read-only nếu có thể |
| `CAP_SYS_ADMIN` | Capability rất rộng | Xác định thao tác cụ thể và tránh cấp nếu không bắt buộc |
| `CAP_SYS_MODULE` | Có thể tác động kernel module | Không cấp cho workload ứng dụng |
| `seccomp=unconfined` | Bỏ lọc system call mặc định | Giữ profile mặc định hoặc dùng profile tùy chỉnh tối thiểu |
| Chạy UID 0 không cần thiết | Tăng tác động của lỗi ứng dụng và quyền file | Dùng UID/GID riêng, non-root |

Một cấu hình riêng lẻ không phải lúc nào cũng tạo ra host compromise, nhưng kết hợp nhiều quyền rộng sẽ làm ranh giới khó bảo vệ hơn. Đánh giá cả capability, namespace, mount, device, daemon API và LSM policy như một tập hợp.

### 17. Nguyên tắc thiết kế least privilege

Khi triển khai container, áp dụng các nguyên tắc sau:

1. Chạy process bằng UID/GID không phải root nếu ứng dụng hỗ trợ.
2. Bật userns-remap hoặc rootless mode khi phù hợp với yêu cầu vận hành.
3. Giữ capability mặc định hoặc drop toàn bộ rồi chỉ add capability đã chứng minh cần thiết.
4. Không dùng `--privileged` như cách xử lý permission nhanh.
5. Giữ seccomp và AppArmor/SELinux policy; tránh `unconfined` nếu không có lý do.
6. Bật `no-new-privileges` để hạn chế privilege escalation qua exec.
7. Dùng read-only root filesystem và chỉ mount các thư mục ghi cần thiết.
8. Không chia sẻ host PID/network/IPC namespace trừ khi cần rõ ràng.
9. Không mount Docker socket, host root filesystem hoặc device không cần thiết.
10. Kiểm tra UID mapping, ownership và security options của container sau deploy.

### 18. Các hiểu nhầm thường gặp

| Hiểu nhầm | Thực tế |
|---|---|
| `id` hiển thị `uid=0` nghĩa là container có root host | Cần xem user namespace mapping, capability và tài nguyên được cấp |
| Container mặc định luôn ánh xạ root sang UID không đặc quyền trên host | Docker rootful không bật userns-remap thường ánh xạ UID 0 trực tiếp; rootless/remap mới thay đổi mapping |
| Chạy non-root là đủ bảo vệ container | Vẫn cần namespace, capability, seccomp, LSM, mount và daemon access policy |
| `--privileged` chỉ cho phép thêm một vài device | Nó nới nhiều ràng buộc bảo mật và trao quyền rất rộng |
| Container root có thể luôn mount host filesystem | Cần capability, namespace và các kiểm tra kernel phù hợp; policy có thể chặn |
| Docker socket chỉ là một file Unix bình thường | Quyền gọi daemon API rootful thường tương đương quyền kiểm soát host rất lớn |
| `runAsUser: 10001` bật user namespace | Đây chỉ đặt UID trong container; UID mapping là cơ chế khác |
| `--read-only` làm mọi dữ liệu container bất biến | Các volume/tmpfs mount được cấp vẫn có thể ghi nếu cấu hình cho phép |

### 19. Checklist đánh giá quyền của một container

- [ ] Xác định container chạy UID/GID nào bằng `id` và `docker inspect`.
- [ ] Kiểm tra `/proc/self/uid_map` và `/proc/self/gid_map` để biết mapping.
- [ ] Xác định Docker rootful, userns-remap hay rootless.
- [ ] Kiểm tra `Privileged`, capabilities add/drop và `NoNewPrivs`.
- [ ] Xác nhận PID, network, IPC và mount namespace có được chia sẻ với host không.
- [ ] Rà soát bind mount, Docker socket và device được cấp.
- [ ] Giữ seccomp, AppArmor/SELinux policy phù hợp.
- [ ] Chạy non-root và read-only root filesystem nếu ứng dụng hỗ trợ.
- [ ] Kiểm tra quyền sở hữu file host khi có user namespace mapping.
- [ ] Đối chiếu cấu hình khai báo với container runtime thực tế sau deploy.

Root trong container là danh tính được nhìn thấy bên trong container; quyền trên host phụ thuộc UID/GID mapping, user namespace, capability, namespace khác, security policy và tài nguyên host được mount/cấp. Với Docker rootful mặc định, UID 0 trong container có thể ánh xạ trực tiếp tới UID 0 trên host nhưng vẫn bị giới hạn bởi nhiều lớp bảo vệ. Userns-remap và rootless mode bổ sung ánh xạ sang UID không đặc quyền; chạy non-root, drop capability, giữ seccomp/LSM và tránh privileged, host namespace hoặc Docker socket giúp thu hẹp đáng kể tác động khi ứng dụng bị xâm nhập.
