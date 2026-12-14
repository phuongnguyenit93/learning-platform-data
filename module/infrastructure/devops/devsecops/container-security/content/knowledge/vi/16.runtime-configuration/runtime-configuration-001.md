# Chạy bằng UID, GID cụ thể và kiểm tra quyền thực tế

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Cấu hình runtime  
> **Trọng tâm:** Xác định danh tính Linux của tiến trình container bằng UID/GID, quản lý quyền trên image/volume và xác minh **quyền thực sự tại runtime**, thay vì chỉ nhìn Dockerfile hoặc Kubernetes YAML.

## 1. Mục tiêu học tập và bài toán thực tế

Sau bài học, bạn có thể:

1. Giải thích UID, GID, primary group, supplementary groups, real/effective/filesystem ID, Linux capabilities và quyền truy cập file.
2. Phân biệt `USER` trong Dockerfile, `docker run --user`, các trường `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup` và `supplementalGroups` của Kubernetes.
3. Thiết kế image và Pod chạy bằng **UID/GID số cụ thể, không phải 0**, đồng thời cấp đúng quyền ghi cho các đường dẫn ứng dụng cần.
4. Kiểm tra **tiến trình đang chạy** với `id`, `/proc/<pid>/status` và quyền file/volume; phân biệt cấu hình mong muốn với hiệu lực thực tế.
5. Phân tích lỗi `Permission denied` do owner, group, mode, mount, read-only filesystem, ACL, SELinux/AppArmor hoặc policy.
6. Thực hành Docker và Kubernetes bằng tài nguyên lab, kiểm thử cả trường hợp đúng và sai, ghi bằng chứng trước khi đưa vào production.

**Tình huống:** Một nhóm có Dockerfile với `USER app` và Deployment có `runAsNonRoot: true`. Họ cho rằng container đã an toàn. Khi chạy Kubernetes, tiến trình báo không ghi được `/var/lib/app`; đội vận hành tạm chuyển `runAsUser: 0` và `chmod -R 777` lên volume. Ứng dụng chạy lại, nhưng đã tăng đặc quyền và mở rộng quyền ghi không cần thiết. Đồng thời một sidecar vẫn dùng UID 0 vì có `securityContext` riêng.

Giải pháp đúng cần trả lời đồng thời:

- **Ai thực sự chạy?** Real/effective UID, primary GID và supplementary groups của từng tiến trình.
- **Được phép làm gì?** File/directory owner, group, mode, ACL, capabilities, read-only root filesystem, mount options.
- **Áp dụng ở đâu?** Image layer, bind mount Docker, PVC/CSI, `emptyDir`, init container và sidecar.
- **Ai có quyền đổi cấu hình?** CI/CD, admission policy, RBAC và người vận hành.

Chạy non-root là một lớp **giảm đặc quyền**. Nó không thay thế quét image, SBOM, ký image, kiểm soát secrets, seccomp hay phát hiện bất thường runtime.

## 2. UID, GID và quyền truy cập file trong Linux

### 2.1. Danh tính tiến trình được biểu diễn bằng số

Linux dùng **UID (user ID)** để nhận diện user và **GID (group ID)** để nhận diện nhóm. Tên như `app` hoặc `www-data` chỉ là ánh xạ thân thiện qua `/etc/passwd` và `/etc/group` hoặc dịch vụ NSS. Kernel quyết định quyền theo **ID số**, không theo chuỗi tên.

Ví dụ:

```text
uid=10001(app) gid=10001(app) groups=10001(app),2000(data-readers)
```

Ý nghĩa:

- `10001` là UID của tiến trình.
- `10001` sau `gid` là GID chính.
- `2000` là nhóm bổ sung giúp tiếp cận tài nguyên nhóm nếu mode/ACL cho phép.
- UID `0` thường được gọi là root trong user namespace hiện tại, nhưng quyền hiệu lực còn phụ thuộc capabilities và namespace.

**Không có quy tắc bắt buộc mọi container phải dùng đúng UID 10001.** Đây là giá trị minh họa. Tổ chức nên chọn dải UID/GID không trùng với quyền có ý nghĩa trong môi trường, tránh xung đột với volume dùng chung và phù hợp chính sách nền tảng.

### 2.2. Real, effective, saved và filesystem IDs

Trong `/proc/<pid>/status`, bốn số tại dòng `Uid:` thường lần lượt là **real UID, effective UID, saved set-user-ID, filesystem UID**. Dòng `Gid:` tương tự.

```text
Name:   app
Uid:    10001   10001   10001   10001
Gid:    10001   10001   10001   10001
Groups: 10001 2000
CapEff: 0000000000000000
NoNewPrivs: 1
```

- **Real UID:** danh tính thông thường của tiến trình.
- **Effective UID (EUID):** thường quyết định kiểm tra đặc quyền của nhiều thao tác.
- **Filesystem UID (FSUID):** danh tính dùng trong kiểm tra quyền filesystem Linux; thông thường trùng EUID.
- **Saved UID:** có thể liên quan đến chuyển đổi danh tính của chương trình setuid.
- **Groups:** nhóm bổ sung của tiến trình.
- **CapEff:** bitmap các Linux capabilities hiệu lực; UID khác 0 không đủ chứng minh không có capability nguy hiểm.
- **NoNewPrivs:** cờ ngăn tiến trình thu được đặc quyền mới qua `execve` theo cơ chế kernel.

Nếu chỉ chạy `whoami` hoặc đọc `/etc/passwd`, bạn chưa xác nhận các giá trị này. Một ứng dụng có thể khởi động với UID 0 rồi drop xuống UID khác; hoặc entrypoint chạy khác danh tính với process chính. Khi điều tra, **kiểm tra đúng PID của ứng dụng**, không mặc nhiên chỉ nhìn shell `docker exec`.

### 2.3. Quyền file và directory

Quyền Unix truyền thống gồm **owner (u), group (g), other (o)**; các bit `r`, `w`, `x` áp dụng khác nhau cho file và thư mục.

| Quyền | Trên file | Trên directory |
|---|---|---|
| `r` | Đọc nội dung | Liệt kê tên mục (khi có quyền phù hợp) |
| `w` | Sửa nội dung | Tạo, xóa hoặc đổi tên mục bên trong, thường cần `x` |
| `x` | Thực thi file | Traverse/search, truy cập mục theo tên |
| `u/g/o` | Chủ sở hữu/nhóm/người khác | Cùng nguyên tắc với directory |

Ví dụ:

```text
drwxr-x---  app  app   /srv/app
drwxrwx---  root shared /data/shared
-rw-r-----  app  app   /srv/app/config.yaml
```

Một tiến trình UID `10001`, primary GID `10001` có thể ghi vào `/srv/app` khi owner phù hợp, nhưng không tự động ghi được `/data/shared` nếu không thuộc GID của `shared`. Nếu chỉ biết `chmod 770` mà không biết owner/group là ai, bạn chưa thể kết luận quyền ghi.

**Ngoại lệ thực tế:** ACL, SELinux/AppArmor, mount chỉ đọc, capabilities, user namespace, NFS root squash và chính sách storage có thể làm kết quả khác dự đoán từ ba bộ bit mode truyền thống.

## 3. Danh tính non-root thực sự giảm rủi ro gì?

Chạy tiến trình dưới UID không phải 0 giúp:

- Giảm khả năng sửa file root-owned trong image và các đường dẫn không cấp quyền.
- Giới hạn tác động của lỗi đọc/ghi nhầm file nếu quyền file và volume được cấu hình đúng.
- Tránh mặc định có các quyền thường gắn với root trong container.
- Tạo cơ sở để áp các chính sách `runAsNonRoot`, Pod Security Standards và admission control.

Tuy nhiên, **UID 10001 không tự động đồng nghĩa sandbox an toàn**:

1. Tiến trình non-root vẫn có thể bị khai thác và đọc/ghi mọi file mà UID/GID/ACL cho phép.
2. Linux capabilities được cấp thêm có thể cho phép hành động đặc biệt ngay cả khi UID khác 0.
3. Container `privileged`, host namespaces, socket container runtime hoặc hostPath nhạy cảm có thể vượt mục tiêu giảm đặc quyền.
4. Một thư mục world-writable hoặc Secret có mode quá rộng vẫn bị truy cập dù tiến trình không phải root.
5. Kernel, runtime và cấu hình host vẫn là một phần ranh giới bảo mật.

### 3.1. Container root, host root, rootless và user namespace

Cần phân biệt:

| Khái niệm | Nghĩa | Có thể suy ra điều gì? |
|---|---|---|
| **UID 0 trong container** | Tiến trình là root trong user namespace của container | Có thể mang nhiều quyền; không nên mặc định an toàn |
| **Non-root UID trong container** | EUID khác 0 | Giảm quyền cơ bản nhưng phải xem capabilities/mounts |
| **Rootless Docker/Podman** | Daemon/runtime được thiết kế vận hành không cần root host | Bảo vệ phía host; không tự đảm bảo app container dùng UID mong muốn |
| **User namespace remapping** | Ánh xạ UID/GID giữa container và host | UID 0 trong container có thể map sang UID không phải 0 trên host |
| **Kubernetes `runAsUser`** | Chọn UID cho tiến trình container | Không tự cấp ownership cho volume hoặc xóa capabilities |

Chạy container với UID 0 trong user namespace vẫn cần đánh giá riêng; không coi remapping là lý do bỏ `runAsNonRoot`. Ngược lại, UID số của tiến trình trong container có thể không trùng với ownership nhìn thấy trên host nếu có mapping. **Không suy từ một màn hình `ls -l` trên host sang toàn bộ quyền bên trong container.**

## 4. Cấu hình UID/GID ngay trong Dockerfile

### 4.1. Dùng lệnh USER số và chuẩn bị đường dẫn ghi

Dockerfile minh họa:

```dockerfile
# Chỉ là ví dụ lab. Production phải chọn base image còn hỗ trợ và pin digest.
FROM alpine:3.23

# Thao tác sở hữu file diễn ra lúc build bằng user mặc định của base.
RUN mkdir -p /opt/app /var/lib/app \
    && chown -R 10001:10001 /opt/app /var/lib/app \
    && chmod 0750 /opt/app \
    && chmod 0750 /var/lib/app

# UID/GID số giúp định danh rõ dù /etc/passwd không có tên app.
USER 10001:10001
WORKDIR /opt/app

CMD ["/bin/sh", "-c", "id; exec sleep 3600"]
```

**Lưu ý:**

- `USER 10001:10001` chọn danh tính mặc định khi container chạy và cho các bước Dockerfile tiếp theo có liên quan. Nó **không ép mọi runtime dùng ID đó**: người vận hành có thể override với `docker run --user` hoặc Kubernetes `securityContext`.
- `chown` ở build chỉ sửa ownership của file **nằm trong image layer tại thời điểm đó**; bind mount/PVC gắn đè lên đường dẫn sẽ sử dụng quyền của filesystem được mount.
- Dùng `USER 10001` **không nhất thiết** chọn primary GID 10001 theo mong muốn. Ghi `USER 10001:10001` để rõ cả hai.
- Dùng UID/GID số không bắt buộc phải tạo user trong `/etc/passwd`. Tuy vậy, một số thư viện/lệnh cần tên user, home directory hoặc NSS; lúc đó hãy tạo bản ghi phù hợp.
- Nên thêm `COPY --chown=10001:10001 ...` với file ứng dụng cần thuộc user này; đừng dùng `chmod 777` cho toàn filesystem.

### 4.2. Khi ứng dụng cần tên user và thư mục home

Một cách khác là tạo group/user trong image (cú pháp phụ thuộc distro):

```dockerfile
FROM alpine:3.23

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && mkdir -p /opt/app /var/lib/app \
    && chown -R 10001:10001 /opt/app /var/lib/app

USER 10001:10001
WORKDIR /opt/app
CMD ["/bin/sh", "-c", "id; exec sleep 3600"]
```

Tên group/user trong `adduser` chỉ hỗ trợ tra cứu tên. **Quyền filesystem vẫn quyết định bằng ID số và group membership**. Một image distroless/minimal có thể không có shell hoặc package manager, nên lệnh `sh`/`id` không phải lúc nào cũng chạy được trong production container; lúc đó dùng container debug được phép hoặc telemetry của runtime thay vì cài công cụ debug vào production image.

### 4.3. Kiểm soát multi-stage và final image

Nếu Dockerfile nhiều stage, `USER` của **build stage** không tự động chuyển sang **final stage**. Phải kiểm tra `USER`, owner file và các runtime capabilities của stage cuối được phát hành.

Ví dụ:

```dockerfile
FROM alpine:3.23 AS build
WORKDIR /src
# Lệnh build ứng dụng tại đây.

FROM alpine:3.23
COPY --from=build --chown=10001:10001 /src/app /opt/app
USER 10001:10001
ENTRYPOINT ["/opt/app"]
```

Đây là sơ đồ để diễn giải ownership; image thực tế cần đảm bảo `/src/app` có tồn tại, executable và các dependency tương thích. Không dùng nguyên bản này khi chưa chuẩn bị binary. **Không kết luận final image non-root chỉ vì stage build đã dùng non-root.**

## 5. Chạy Docker với UID/GID chỉ định và override

### 5.1. Cú pháp cơ bản

```bash
docker run --rm --user 10001:10001 alpine:3.23 id
```

Kỳ vọng hiển thị UID/GID số tương ứng, nếu container image có lệnh `id`. Có thể chỉ định `--user 10001`, nhưng khi đó GID chính có thể không như mong muốn; hãy dùng cú pháp cặp số và kiểm tra kết quả.

```bash
docker run --rm --user 10001:10001 \
  alpine:3.23 sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/self/status'
```

Dòng `Uid` trong trường hợp này phải có EUID 10001; `Gid` phải có EGID 10001. Nếu `NoNewPrivs` chưa phải 1 thì chỉ định UID/GID **không tương đương** với cấu hình no-new-privileges.

### 5.2. Image USER có thể bị override

```bash
docker image inspect alpine:3.23 \
  --format 'Image USER={{.Config.User}}'

docker run --rm --user 10001:10001 alpine:3.23 id
docker run --rm --user 0:0 alpine:3.23 id
```

Lệnh thứ ba chứng minh người có quyền điều khiển Docker daemon có thể tạo tiến trình UID 0 trong container mặc dù một quy trình build khác đã định danh non-root. **Quyền truy cập Docker daemon thường là quyền nhạy cảm đối với host**; phải giới hạn ai có quyền chạy override và sử dụng chính sách vận hành/admission phù hợp.

Không chạy image của bên không tin cậy trên host production chỉ để thử nghiệm identity. Với Docker, giới hạn socket/API, chạy rootless nếu phù hợp và kết hợp user namespace, seccomp, capabilities, read-only filesystem.

### 5.3. Bổ sung phòng vệ runtime

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  alpine:3.23 \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/self/status; touch /tmp/probe'
```

Ý nghĩa:

- `--cap-drop=ALL` bỏ capability được cấp theo cách thông thường; xác minh `CapEff` để biết hiệu lực.
- `no-new-privileges` ngăn tiến trình nhận thêm đặc quyền qua exec; không chặn mọi kiểu khai thác kernel.
- `--read-only` làm root filesystem trong image không ghi được, nhưng mount/tmpfs riêng có thể cho phép ghi.
- `--tmpfs` cung cấp vùng ghi tối thiểu cho ứng dụng cần file tạm. Lựa chọn `noexec` chỉ hợp lý khi ứng dụng không cần chạy file từ đó.
- Một số daemon/platform có khác biệt về tùy chọn; kiểm tra Docker phiên bản và chính sách host trước khi đưa vào production.

**Kết luận:** chọn UID/GID là điểm bắt đầu, không phải cấu hình runtime hoàn chỉnh.

## 6. Kiểm tra quyền thực tế: quá trình, file và mount

### 6.1. Ba nguồn quan sát bổ sung cho nhau

| Nguồn | Lệnh / dữ liệu | Trả lời |
|---|---|---|
| **Image configuration** | `docker image inspect ... .Config.User` | Image dự kiến chọn user nào? |
| **Container/Pod configuration** | `docker inspect ... .HostConfig.User`, Kubernetes `securityContext` | Runtime đã được yêu cầu chạy với ID nào? |
| **Process reality** | `id`, `/proc/<pid>/status` | PID cụ thể đang có UID/GID, groups, caps nào? |

Nếu ứng dụng tự đổi identity bằng `setuid()`, `setgid()`, setuid executable hoặc entrypoint chuyển sang một process khác, ID của PID chính có thể khác cấu hình ban đầu. Cần quan sát **process đang thực hiện thao tác nhạy cảm**.

### 6.2. Kiểm tra chủ sở hữu và mode

```bash
id
stat -c '%A %a %u:%g %n' /opt/app /var/lib/app
ls -ldn /opt/app /var/lib/app
grep -E '^(Uid|Gid|Groups|CapEff|NoNewPrivs):' /proc/self/status
```

Lệnh `stat -c` và `grep` trong ví dụ phù hợp nhiều môi trường GNU/BusyBox; một image tối giản có thể không chứa chúng. Chạy trong container lab có các công cụ đó, hoặc thu thập thông tin từ runtime/host theo quy trình debug được phép.

**Không chỉ nhìn `test -w /dir`:** kết quả có thể chịu ảnh hưởng của quyền process hiện tại, ACL và mount; để chứng minh ứng dụng có thể ghi, hãy thử tạo file an toàn trong đúng directory lab hoặc staging, sau đó dọn đúng file thử.

### 6.3. Đối chiếu permission lỗi thực tế

Giả sử:

```text
$ id
uid=10001 gid=10001 groups=10001

$ stat -c '%a %u:%g %n' /data
750 0:0 /data

$ touch /data/result
touch: /data/result: Permission denied
```

Nguyên nhân sơ bộ: UID 10001 không phải owner 0, GID 10001 không thuộc group 0, `other` không có write/search phù hợp. Nhưng trước khi kết luận cuối, vẫn phải kiểm tra mount read-only, ACL và policy MAC.

Cách sửa phù hợp phụ thuộc nguồn dữ liệu:

- Directory được tạo trong image: sửa ownership lúc build.
- `emptyDir`/PVC hỗ trợ `fsGroup`: cấu hình group truy cập và kiểm chứng behavior của driver.
- Bind mount trên host: quản trị ownership/ACL của host theo quyền được phê duyệt; Dockerfile `chown` không đổi quyền của host bind mount.
- Volume read-only hoặc ConfigMap/Secret: **không ép ghi**; chuyển dữ liệu ghi sang volume riêng.
- SELinux/AppArmor từ chối: dùng policy/label phù hợp; không vô hiệu hóa bảo vệ toàn cục.

## 7. Quyền của bind mount, named volume và filesystem trong image

### 7.1. Cùng một đường dẫn có thể có ownership khác

| Nơi chứa dữ liệu | Ai quyết định owner/mode? | Lỗi thường gặp |
|---|---|---|
| **Image layer** | Dockerfile `COPY --chown`, `RUN chown`, file metadata | App non-root không ghi vào đường dẫn root-owned |
| **Docker bind mount** | Filesystem host, ID mapping/userns, daemon/platform | Container UID không khớp UID host |
| **Docker named volume** | Metadata volume và hành vi khởi tạo/mount của runtime | Dữ liệu tồn tại từ phiên trước có owner khác |
| **Kubernetes `emptyDir`** | Kubelet và securityContext/volume setup | Group ownership/permissions chưa khớp |
| **Kubernetes PVC/CSI/NFS** | Storage provisioner/CSI, mount options, server ACL | `fsGroup` có thể không được thực thi như kỳ vọng |
| **ConfigMap/Secret/projected** | Kubelet, `defaultMode`, read-only behavior | App cố sửa file được mount dạng cấu hình |
| **HostPath** | Host filesystem, SELinux/ACL và policy node | Nguy cơ host exposure, không tự động sửa với `fsGroup` |

### 7.2. Quy tắc thực tế về `chmod`, `chown` và `umask`

- `chown 10001:10001 /path` thay đổi owner/group **trên filesystem mà lệnh thực sự chạy**. Trên đường dẫn đã được bind mount, thao tác có thể tác động vào host, hoặc thất bại do mapping/quyền.
- `chmod 0777` không phải cách xử lý chuẩn cho lỗi ghi. Nó cho phép nhiều chủ thể sửa nội dung; với volume chứa dữ liệu nhạy cảm, đây là rủi ro.
- Group-writable với mode `0770` hoặc `02770` (setgid directory) có thể phù hợp cho nhóm chia sẻ **khi group membership đã được kiểm chứng**; cần xem xét `umask` để file mới không vô tình quá mở.
- Không yêu cầu tất cả file phải thuộc user ứng dụng; file cấu hình read-only có thể thuộc root và được phép đọc có kiểm soát.
- Với file chứa secret, hạn chế quyền đọc hơn file cấu hình thông thường, cân nhắc Secret store và mount phù hợp.

### 7.3. Cẩn trọng khi dùng ID trên host

Các UID/GID là **số trong namespace**, không phải tên người. Nếu mount host chứa thư mục mà UID 10001 trùng với một tài khoản host có quyền rộng, nguy cơ ghi/đọc chéo tăng. Với user namespaces, số nhìn thấy bên trong/ngoài container có thể khác; khi điều tra hãy xác định có mapping hay không trước khi chạy `chown -R` trên host.

## 8. Kubernetes securityContext: khác biệt giữa các trường

### 8.1. Bảng ý nghĩa và phạm vi

| Trường | Vị trí thường dùng | Tác dụng | Điều KHÔNG làm |
|---|---|---|---|
| `runAsUser: 10001` | Pod/container securityContext | Yêu cầu tiến trình chạy với UID 10001 | Không đổi owner image/volume |
| `runAsGroup: 10001` | Pod/container securityContext | Yêu cầu primary GID 10001 | Không tự cấp quyền ghi mọi volume |
| `runAsNonRoot: true` | Pod/container securityContext | Yêu cầu tránh chạy bằng root; runtime/kubelet kiểm tra | Không quyết định UID cụ thể nếu không khai báo |
| `fsGroup: 10001` | **Pod-level** securityContext | Bổ sung nhóm để truy cập volume; với loại volume hỗ trợ có thể tác động ownership/permissions | Không thay primary GID hoặc chmod toàn bộ image |
| `supplementalGroups` | **Pod-level** securityContext | Thêm GID bổ sung cho tiến trình container | Không thay owner file; membership thêm có thể tăng quyền |
| `fsGroupChangePolicy` | Pod securityContext | Điều chỉnh điều kiện xử lý ownership volume cho driver hỗ trợ | Không có hiệu lực giống nhau với mọi CSI/volume |
| `allowPrivilegeEscalation: false` | **Container-level** securityContext | Đặt no-new-privileges trong điều kiện được hỗ trợ | Không tự thay UID/GID hoặc xóa capability đang có |
| `capabilities.drop: ["ALL"]` | Container securityContext | Loại bỏ capabilities được cấp | Không đổi quyền Unix file hiện tại |
| `readOnlyRootFilesystem: true` | Container securityContext | Đặt root filesystem read-only | Không ngăn ghi vào volume/tmpfs được mount riêng |
| `seccompProfile: RuntimeDefault` | Pod/container securityContext | Áp syscall filtering profile của runtime | Không tự thay file owner, GID hoặc AppArmor policy |

**Thứ tự áp dụng:** giá trị ở container-level `securityContext` có thể override tương ứng Pod-level cho chính container đó; vì vậy chỉ nhìn Pod-level chưa đủ. Kiểm tra tất cả containers, initContainers và ephemeralContainers.

### 8.2. Pod mẫu với UID/GID rõ ràng

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: uid-gid-demo
  namespace: uid-gid-lab
  labels:
    app: uid-gid-demo
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.23
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          echo "=== identity ==="
          id
          echo "=== mounted volume ==="
          stat -c '%u:%g %a %n' /data
          touch /data/probe
          echo "write to /data succeeded"
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      emptyDir: {}
```

Giải thích:

- UID/GID ứng dụng là 10001; `runAsNonRoot` giúp fail nếu cấu hình thực tế muốn chạy root.
- `fsGroup: 10001` hỗ trợ truy cập group cho `emptyDir`; cần kiểm tra quyền thực tế sau mount.
- Root filesystem của image là read-only; chỉ `/data` (volume) mới là đường ghi trong lab.
- `allowPrivilegeEscalation: false`, `drop: ALL` và seccomp giảm quyền theo nhiều lớp.
- Image `alpine:3.23` ở đây dùng để thực hành, không phải bản phát hành ứng dụng thực; production cần image digest, chữ ký/SBOM và policy của tổ chức.

### 8.3. Vì sao nên đặt cả UID và GID?

Nếu chỉ ghi:

```yaml
securityContext:
  runAsUser: 10001
```

bạn có thể nhận EUID 10001 nhưng primary GID không phải giá trị mong muốn, thậm chí là GID 0 tùy cấu hình image/runtime. Chỉ cần quyền trên một directory root-group-writable là đủ phát sinh rủi ro. Ghi `runAsGroup: 10001`, kiểm tra `id -g` và danh sách `id -G`.

**Cần lưu ý bổ sung group:** Kubernetes có thể trộn nhóm từ `/etc/group` trong image vào danh sách supplementary groups tùy runtime và cấu hình. Một số phiên bản hỗ trợ `supplementalGroupsPolicy: Strict` để hạn chế implicit group merging; tính năng có điều kiện hỗ trợ/feature gate và node capability, nên **phải kiểm tra phiên bản cluster/kubelet trước khi áp dụng**. Không dán trường này vào manifest production nếu chưa xác minh hỗ trợ.

## 9. fsGroup: cấp quyền volume nhưng không phải “chown tất cả”

### 9.1. Mô hình hoạt động

Khi `fsGroup` được khai báo, Kubernetes đưa group đó vào danh sách nhóm của container và **có thể** điều chỉnh group ownership/quyền của volume được mount nếu loại volume/driver hỗ trợ.

Ví dụ:

```text
Pod user: uid=10001, gid=10001, groups=10001,2000
Volume:   /data owner=0 group=2000 mode=2770

=> Tiến trình có thể truy cập/ghi /data nhờ supplementary GID 2000,
   nếu ACL, mount, SELinux và policy storage không cản trở.
```

Điều này **không có nghĩa** `fsGroup` làm mọi file của image thành group 2000, và cũng không bảo đảm tất cả PVC trên mọi CSI driver đều được sửa owner theo cùng một cách.

### 9.2. CSI và `fsGroupChangePolicy`

- Với một số volume type, kubelet có thể áp ownership/permission; thao tác này có thể tốn thời gian trên volume rất lớn.
- `fsGroupChangePolicy: OnRootMismatch` có thể giảm việc quét đệ quy trong các trường hợp được hỗ trợ; nếu quyền root directory không khớp, kubelet sẽ áp lại.
- Khi CSI driver hỗ trợ cơ chế giao quyền mount group (chẳng hạn CSI `VOLUME_MOUNT_GROUP`), cách áp group có thể được driver thực hiện thay vì kubelet, và `fsGroupChangePolicy` có thể không có tác dụng mong đợi.
- Với NFS, SMB, hostPath, read-only volume, ConfigMap/Secret hoặc CSI tùy chỉnh, behavior khác nhau. Một số backend sử dụng ACL hoặc mapping phía server thay vì `chown`.

**Không nên sửa lỗi PVC bằng cách tùy tiện chạy init container UID 0 và `chown -R` toàn bộ dữ liệu**, nhất là volume dùng chung hoặc dung lượng lớn. Nếu cần migration quyền có kiểm soát, phải kiểm tra policy bảo mật cluster, thời gian thao tác, snapshot/backup và tác động đến các workload khác.

### 9.3. Rủi ro chia sẻ GID giữa nhiều Pod

Nếu hai ứng dụng cùng gắn vào PVC và dùng `fsGroup: 2000`, cả hai có thể đọc/ghi phần dữ liệu có quyền group. Khi muốn tách tenant, cần tách PVC hoặc ACL/identity; không chỉ dựa vào namespace hoặc tên ServiceAccount. Kubernetes RBAC **không trực tiếp quyết định** quyền Unix của tiến trình đọc file trong volume.

## 10. Kiểm tra runtime trong Kubernetes

### 10.1. Xem cấu hình dự kiến

```bash
# Môi trường lab, dùng namespace cụ thể.
kubectl -n uid-gid-lab get pod uid-gid-demo \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl -n uid-gid-lab get pod uid-gid-demo \
  -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'
```

Đối với Deployment, kiểm tra cả template `.spec.template.spec.securityContext` và các `containers[*].securityContext`. Nhưng cấu hình API chỉ thể hiện **mong muốn**, không đủ để xác nhận từng tiến trình thực thi.

### 10.2. Kiểm tra process hiện tại

```bash
kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/1/status'

kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
  sh -c 'stat -c "%a %u:%g %n" /data; touch /data/runtime-check; ls -ln /data/runtime-check'
```

- `id` của shell `kubectl exec` cho biết ID của shell được chạy qua container runtime.
- `/proc/1/status` giúp kiểm tra PID 1 của container. Nếu PID 1 chỉ là wrapper/launcher, tìm PID ứng dụng chính để kiểm tra.
- `CapEff` và `NoNewPrivs` bổ sung thông tin về quyền Linux. Chỉ UID/GID không đủ.
- Thử `touch` ở `/data` kiểm tra quyền ghi thực tế, nhưng phải biết đây là volume lab an toàn và không có dữ liệu nhạy cảm.
- Nếu image không có shell, có thể sử dụng các cơ chế debug/observability được phép; không tự nâng quyền container hoặc cài tool vào image production chỉ để lấy kết quả.

### 10.3. Kiểm tra mọi container trong Pod

Một Pod có app, sidecar, init container và ephemeral container. Mỗi container có thể có securityContext riêng và tiến trình khác UID/GID.

```bash
kubectl -n uid-gid-lab get pod uid-gid-demo -o json \
  | jq '{
      podSecurityContext: .spec.securityContext,
      containers: [.spec.containers[] | {name, securityContext}],
      initContainers: [(.spec.initContainers // [])[] | {name, securityContext}],
      ephemeralContainers: [(.spec.ephemeralContainers // [])[] | {name, securityContext}]
    }'
```

Lệnh dùng `jq` ở máy quản trị, không chạy bên trong image. Một bước kiểm tra chính sách CI/admission nên duyệt tất cả container entries và xác định container-level override. Trường `securityContext` vắng không nhất thiết bằng root: runtime còn có thể dùng `USER` image; nhưng khi yêu cầu chắc chắn, nên đặt chính sách rõ ràng.

### 10.4. Bằng chứng tối thiểu khi kết luận

| Bằng chứng | Ví dụ | Đủ chưa? |
|---|---|---|
| Dockerfile `USER 10001:10001` | Source được review | Chưa: runtime có thể override |
| Pod YAML `runAsUser/runAsGroup` | `10001/10001` | Chưa: app có thể đổi UID hoặc có nhóm khác |
| `id` và `/proc/<pid>/status` | EUID/EGID, Groups, CapEff | Đủ để xác minh ID/caps của đúng PID ở thời điểm đo |
| `stat` và thử ghi đường dẫn | `/data` writable, `/etc` denied | Thể hiện quyền filesystem trong phạm vi thử |
| Admission policy và audit | Không cho UID 0, privileged, quyền vượt giới hạn | Tăng bảo đảm áp dụng đồng nhất |
| Runtime monitoring | Báo thay process UID, cap, mount bất thường | Theo dõi sau kiểm tra ban đầu |

## 11. Kết hợp với các lớp hardening runtime khác

### 11.1. Docker và Kubernetes: cấu hình tương ứng

| Mục tiêu | Docker | Kubernetes |
|---|---|---|
| Chạy UID/GID số | `--user 10001:10001` / Dockerfile `USER` | `runAsUser` + `runAsGroup` |
| Bảo đảm không root | Dockerfile/host policy và kiểm tra process | `runAsNonRoot: true`, admission |
| Giảm capability | `--cap-drop=ALL` | `capabilities.drop: ["ALL"]` |
| Hạn chế tăng đặc quyền | `--security-opt no-new-privileges` | `allowPrivilegeEscalation: false` |
| Root FS chỉ đọc | `--read-only` | `readOnlyRootFilesystem: true` |
| Cấp đường dẫn ghi | `--tmpfs` hoặc volume có ACL phù hợp | `emptyDir`/PVC theo `fsGroup`/CSI |
| Seccomp | Profile được cấu hình trên Docker daemon/container | `seccompProfile.type: RuntimeDefault` |
| Chính sách admission | Docker host/orchestrator policy | Pod Security Admission/Kyverno/Gatekeeper tùy hệ |

### 11.2. Một số hiểu lầm về port và user

Theo truyền thống, bind vào các port thấp (dưới 1024) yêu cầu đặc quyền nhất định. Nhưng trong container, sysctl `net.ipv4.ip_unprivileged_port_start` và cấu hình runtime có thể thay đổi quy tắc. **Không mặc định non-root luôn không thể dùng port 80**, cũng không cấp thêm capability `NET_BIND_SERVICE` trước khi xác định thật sự cần.

Thiết kế đơn giản: ứng dụng lắng nghe port cao, ví dụ 8080, và dùng Kubernetes Service/Ingress để công bố cổng 80/443 nếu phù hợp. Nếu cần port đặc quyền, phải cân nhắc capability tối thiểu và kiểm chứng theo môi trường.

### 11.3. Bảo mật secret theo UID/GID

Khi mount secret:

- Xác nhận file mode, owner/group và quyền nhóm thực sự; không đặt `defaultMode: 0777` để mọi process đọc.
- Với Secret/ConfigMap projected volume, dữ liệu thường được mount theo cơ chế riêng và không nên sửa trực tiếp; ứng dụng cần ghi cache/config động hãy dùng volume khác.
- Không đưa password vào lệnh `id`/`ps`/log debug. Kiểm tra mode bằng `stat` thay vì in nội dung secret.
- Một tiến trình non-root có quyền đọc Secret vẫn có thể làm lộ nội dung nếu bị xâm nhập; non-root không thay chính sách cấp secret tối thiểu.

## 12. Runbook xử lý `Permission denied` không nâng lên root

### 12.1. Lưu đồ chẩn đoán

```mermaid
flowchart TD
    A["Ứng dụng báo Permission denied"] --> B["Xác định PID và đường dẫn / syscall thất bại"]
    B --> C["Kiểm tra UID/EUID, GID, groups, CapEff"]
    C --> D["stat owner/mode + mount read-only + ACL/MAC"]
    D --> E{"Nguồn đường dẫn?"}
    E -- "Image filesystem" --> F["Sửa COPY --chown / Dockerfile permissions"]
    E -- "emptyDir hoặc PVC" --> G["Kiểm tra fsGroup, CSI, ACL và storage policy"]
    E -- "Bind mount / hostPath" --> H["Kiểm tra host ownership và ID mapping"]
    E -- "ConfigMap / Secret" --> I["Giữ read-only, chuyển dữ liệu cần ghi ra volume khác"]
    F --> J["Rebuild/redeploy dưới UID/GID non-root"]
    G --> J
    H --> J
    I --> J
    J --> K{"Kiểm tra lại quyền với PID và write test"}
    K -- "Fail" --> B
    K -- "Pass" --> L["Ghi evidence và policy test"]
```

### 12.2. Quy trình 8 bước

1. Ghi lỗi đầy đủ nhưng redact secret, xác định process/PID, đường dẫn chính xác và hoạt động thất bại.
2. Ghi UID/GID/Groups/CapEff/NoNewPrivs của process đó, không suy đoán từ tài khoản SSH hoặc Dockerfile.
3. Kiểm tra đường dẫn có phải mount đè lên file trong image không; xác định owner/mode, ACL và read-only.
4. Đánh giá SELinux/AppArmor, CSI/NFS mapping nếu mode có vẻ đúng mà vẫn bị từ chối.
5. Chọn cách cấp quyền **hẹp nhất**: chown tại build, cấp group trên volume hỗ trợ, điều chỉnh ACL hoặc sửa vị trí ghi.
6. Rebuild image hoặc cập nhật manifest qua GitOps/change control; không sửa âm thầm container đang chạy.
7. Chạy regression test, thử đọc/ghi chính xác tài nguyên dự kiến và xác nhận nơi khác vẫn không ghi được.
8. Lưu kết quả kiểm tra cùng image digest, Pod/container ID, policy version và người duyệt.

### 12.3. Bảng lỗi và cách tránh

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra/sửa |
|---|---|---|
| App không ghi được `/app/logs` | Root-owned image directory | `COPY --chown` hoặc chown lúc build, ưu tiên stdout cho logs |
| App không ghi PVC | Group/ACL/CSI không phù hợp | Kiểm tra `fsGroup` và driver; kế hoạch sửa quyền |
| App không đọc Secret | Mode/group của projected volume không cho phép | Kiểm tra mode, UID/GID, group membership; không mở quyền bừa bãi |
| App báo thiếu home | UID số không có passwd/home | Tạo user/home phù hợp hoặc cấu hình HOME an toàn |
| App không ghi `/tmp` | Root FS read-only, chưa mount tmp | Thêm `emptyDir`/tmpfs giới hạn riêng |
| `runAsNonRoot` gây lỗi create | USER image là 0 hoặc tên không xác minh được non-root | Đặt UID số rõ và kiểm tra final image |
| Pod start được nhưng process EUID=0 | Có container-level override hoặc app tự nâng quyền | Kiểm tra process/PID, policy và entrypoint |
| `fsGroup` không đổi owner PVC | CSI driver/NFS volume không xử lý như dự kiến | Kiểm tra driver/docs và filesystem phía server |
| Khác biệt host/container owner | Userns mapping/rootless/container runtime | Kiểm tra UID mapping trước khi chown |
| Người dùng sửa bằng `chmod -R 777` | Tạm giải quyết nhưng mở quyền rộng | Rollback permission quá rộng, thiết kế user/group ACL |

**Không dùng “chạy thử bằng root” như giải pháp triển khai mặc định.** Trong môi trường điều tra được phê duyệt, việc chạy debug có đặc quyền phải có phạm vi, log và thời hạn; nên ưu tiên quan sát không nâng quyền.

## 13. Thực hành A — Build và chạy Docker image với UID/GID số

**Mục tiêu:** tạo một image lab có `USER 10001:10001`, kiểm tra UID/GID thực tế, ownership trong image và chứng minh directory không có quyền sẽ bị từ chối.

**Điều kiện:** Docker Engine/CLI hoạt động, pull image public được cho phép, shell Bash/WSL hoặc môi trường tương đương. Dùng máy/lab riêng; không dùng image không tin cậy hoặc container production.

### 13.1. Tạo tệp Dockerfile trong thư mục lab

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
cd "$lab_dir"

cat > Dockerfile <<'EOF'
FROM alpine:3.23
RUN mkdir -p /opt/app /var/lib/app /restricted \
    && chown -R 10001:10001 /opt/app /var/lib/app \
    && chmod 0750 /opt/app /var/lib/app \
    && chmod 0700 /restricted
USER 10001:10001
WORKDIR /opt/app
CMD ["/bin/sh", "-c", "id; exec sleep 3600"]
EOF
```

**Giải thích:** `/opt/app` và `/var/lib/app` thuộc 10001:10001; `/restricted` vẫn root-owned mode 0700. Không tạo tài khoản user theo tên để thấy kernel vẫn có thể chạy UID số; cần `id` để kiểm chứng.

### 13.2. Build và kiểm tra metadata

```bash
docker build --pull --no-cache \
  -t local/uid-gid-lab:v1 "$lab_dir"

docker image inspect local/uid-gid-lab:v1 \
  --format 'Image configured USER={{.Config.User}}'
```

Kỳ vọng `Image configured USER=10001:10001`. Đây mới là **image config**, chưa phải bằng chứng runtime.

### 13.3. Chạy container và kiểm tra tiến trình

```bash
docker run -d --name uid-gid-lab-app \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  local/uid-gid-lab:v1

docker exec uid-gid-lab-app \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/1/status'

docker exec uid-gid-lab-app \
  sh -c 'stat -c "%u:%g %a %n" /opt/app /var/lib/app /restricted'
```

Kỳ vọng: UID/GID thực tế là `10001:10001`, `CapEff` bằng 0 trong cấu hình lab, `NoNewPrivs` là 1; `/restricted` owner 0:0 mode 700. Nếu `docker exec` không hỗ trợ shell/grep trong image khác, cần đổi phương pháp kiểm tra; bài lab dùng Alpine có công cụ cơ bản.

### 13.4. Kiểm tra quyền ghi dự kiến và quyền bị từ chối

```bash
# Root filesystem read-only nên bước này sẽ fail dù owner đúng:
if docker exec uid-gid-lab-app sh -c 'touch /var/lib/app/probe'; then
  echo 'UNEXPECTED: write to read-only root filesystem succeeded'
else
  echo 'PASS: root filesystem is read-only'
fi

# /tmp là tmpfs riêng nên có thể ghi:
docker exec uid-gid-lab-app sh -c 'touch /tmp/probe && ls -ln /tmp/probe'

# Directory /restricted không có quyền truy cập cho UID 10001:
if docker exec uid-gid-lab-app sh -c 'touch /restricted/probe'; then
  echo 'UNEXPECTED: restricted directory was writable'
else
  echo 'PASS: restricted directory denied write'
fi
```

**Điểm học quan trọng:** ownership đúng **không vượt qua** read-only mount. `/var/lib/app` thuộc UID 10001 nhưng root filesystem vẫn bị chặn ghi. Nếu ứng dụng thật cần ghi vào đó, phải mount volume có quyền phù hợp hoặc thay thiết kế vị trí lưu, không tắt read-only mặc định chỉ để lệnh `touch` chạy.

### 13.5. Dọn tài nguyên đúng tên

```bash
docker rm -f uid-gid-lab-app
docker image rm local/uid-gid-lab:v1
cd /
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Chỉ xóa container/image và thư mục lab đã tạo. Không chạy `docker system prune` hoặc xóa volume/host directory không thuộc phạm vi bài lab.

### 13.6. Tiêu chí hoàn thành lab A

| Tiêu chí | PASS khi |
|---|---|
| Image config | `.Config.User` là `10001:10001` |
| Runtime UID/GID | `/proc/1/status` có effective UID/GID 10001 |
| Capabilities | Không có `CapEff` không mong muốn; NNP như cấu hình |
| Image filesystem | `/restricted` root-owned 0700 |
| Read-only root FS | `touch /var/lib/app/probe` bị từ chối |
| Temp area | `touch /tmp/probe` thành công |
| Quyền bị từ chối | `touch /restricted/probe` bị từ chối |
| Dọn dẹp | Không còn container `uid-gid-lab-app` |

## 14. Thực hành B — Bind mount: UID trong container và quyền host

**Mục tiêu:** hiểu vì sao `USER`/`chown` trong image không sửa ownership của bind mount host. Lab chỉ thao tác một thư mục tạm trên host đã tạo cho bài tập.

**Điều kiện:** Docker trên Linux/WSL với bind mount giữ semantics UID/GID POSIX. Docker Desktop macOS/Windows, rootless daemon và user namespace remapping có thể ánh xạ quyền khác; khi kết quả không như kỳ vọng, xem mapping và backend mount trước khi kết luận.

### 14.1. Tạo thư mục host có quyền hẹp

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
mkdir -p "$lab_dir/host-data"
chmod 0700 "$lab_dir/host-data"

stat -c '%a %u:%g %n' "$lab_dir/host-data"
id
```

Với host user thường là UID 1000, directory là 1000:1000 mode 0700. Một tiến trình UID 10001 trong container khác UID host sẽ không có quyền ghi theo POSIX nếu không có mapping/ACL đặc biệt.

### 14.2. Thử ghi bằng UID không khớp

```bash
if docker run --rm \
  --user 10001:10001 \
  --mount "type=bind,src=$lab_dir/host-data,dst=/data" \
  alpine:3.23 \
  sh -c 'id; touch /data/by-10001'; then
  echo 'OBSERVE: write succeeded; inspect UID mapping / host ownership'
else
  echo 'EXPECTED: UID 10001 lacks write access to the host directory'
fi
```

Nếu host UID của bạn tình cờ là 10001, kết quả có thể thành công vì owner đã khớp. **Không được gọi đó là lỗi bảo mật khi chưa kiểm tra UID thực tế.** Dùng một UID lab không trùng hoặc điều chỉnh test trên môi trường được phép.

### 14.3. Thử ghi bằng UID/GID chủ sở hữu host

```bash
host_uid="$(id -u)"
host_gid="$(id -g)"

docker run --rm \
  --user "$host_uid:$host_gid" \
  --mount "type=bind,src=$lab_dir/host-data,dst=/data" \
  alpine:3.23 \
  sh -c 'id; touch /data/by-owner; ls -ln /data/by-owner'

stat -c '%a %u:%g %n' "$lab_dir/host-data/by-owner"
```

Trong Linux thông thường, bản ghi được tạo thành công khi UID/GID map đúng và mount không read-only. Nếu không thành công, xem permission parent, userns, ACL, SELinux, mount flags và chia sẻ file Docker Desktop. **Không dùng `sudo chown -R 10001` trên thư mục dữ liệu production** như giải pháp chung; sửa owner host cần đánh giá tác động tới các process khác.

### 14.4. Dọn lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Chỉ xóa thư mục vừa tạo và các file thử bên trong. Bài lab không thay đổi cấu hình registry, namespace hay user của hệ thống.

## 15. Thực hành C — Pod Kubernetes non-root với volume ghi được

**Mục tiêu:** áp dụng `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, read-only root filesystem và kiểm tra runtime ID/permission.

**Điều kiện:** cluster **lab** hoặc namespace thử nghiệm được cấp quyền, `kubectl`/`jq` nếu cần, có quyền tạo namespace/Pod và kết nối tới registry image public. Không chạy trên namespace production không được phê duyệt.

### 15.1. Tạo namespace riêng và manifest

```bash
kubectl create namespace uid-gid-lab

cat > uid-gid-pod.yaml <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: uid-gid-demo
  namespace: uid-gid-lab
  labels:
    app: uid-gid-demo
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.23
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          id
          stat -c '%u:%g %a %n' /data
          touch /data/probe
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      emptyDir: {}
EOF
```

Không cần Service/Ingress; Pod này chỉ dùng kiểm chứng identity. Nếu namespace đã tồn tại vì bài lab trước, không tự xóa/tái tạo để tránh ảnh hưởng resource của người khác; dùng một namespace lab riêng phù hợp.

### 15.2. Dry-run, triển khai và kiểm tra sự kiện

```bash
kubectl apply --dry-run=client -f uid-gid-pod.yaml
kubectl apply -f uid-gid-pod.yaml

kubectl -n uid-gid-lab wait \
  --for=condition=Ready pod/uid-gid-demo \
  --timeout=120s

kubectl -n uid-gid-lab logs uid-gid-demo -c app
```

Kỳ vọng log có `uid=10001 gid=10001` và ghi `/data/probe` thành công. Nếu Pod không Ready, kiểm tra `kubectl describe pod` và event; đừng vội thêm `runAsUser: 0`. Có thể lỗi pull image, admission policy, quota hoặc fsGroup/volume setup.

### 15.3. Kiểm tra thực tế và giới hạn quyền

```bash
kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
  sh -c 'id; grep -E "^(Uid|Gid|Groups|CapEff|NoNewPrivs):" /proc/1/status'

kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
  sh -c 'stat -c "%a %u:%g %n" /data /data/probe; touch /data/second-probe'

# Root filesystem là read-only; thử tạo file ngoài volume trong lab:
if kubectl -n uid-gid-lab exec uid-gid-demo -c app -- \
     sh -c 'touch /not-allowed-probe'; then
  echo 'UNEXPECTED: root filesystem writable'
else
  echo 'PASS: root filesystem write denied'
fi
```

Giải thích:

- `/data` là volume nên ghi được khi `fsGroup` và permission hỗ trợ.
- `/not-allowed-probe` nằm ở root filesystem read-only, phải bị từ chối.
- `id` và `/proc/1/status` xác minh danh tính tiến trình, không chỉ manifest.
- Nếu `Groups` có GID không mong đợi, xem supplementary group merging và chính sách cluster.
- Nếu `CapEff` khác zero, phân tích runtime policy/capabilities trước khi kết luận hardening đạt.

### 15.4. Dọn Pod và namespace khi chắc chắn chỉ có tài nguyên lab

```bash
kubectl -n uid-gid-lab delete pod uid-gid-demo

# Chỉ xóa namespace nếu chính bạn vừa tạo riêng và chắc chắn
# không có tài nguyên nào của người khác trong đó.
# kubectl delete namespace uid-gid-lab
```

Lệnh xóa namespace được **commented out cố ý**. Kiểm tra ownership và tài nguyên khác trước khi xóa namespace dùng chung. Không làm lab trên production.

### 15.5. Chấm kết quả

| Kiểm tra | Dự kiến |
|---|---|
| Pod spec | UID/GID 10001, runAsNonRoot true |
| Container securityContext | APE false, readOnlyRootFilesystem true, drop ALL |
| Pod seccomp | RuntimeDefault |
| Runtime process | EUID/EGID 10001; CapEff như policy |
| Volume | `/data/probe` và `/data/second-probe` tạo thành công |
| Root FS | `touch /not-allowed-probe` bị từ chối |
| Admission | Không có bypass policy hoặc UID0 bất ngờ |
| Cleanup | Pod lab được xóa, không ảnh hưởng resource khác |

## 16. Bài tập tình huống — App và sidecar chạy khác quyền

**Bối cảnh:** Một Deployment có hai container: `api` và `log-agent`. Pod-level securityContext chỉ định `runAsUser: 10001`, `runAsGroup: 10001`. Nhưng sidecar `log-agent` có container-level `runAsUser: 0` và mount `hostPath: /var/log`. App cần ghi thư mục `/data` trên PVC có owner `root:2000` mode 2770; hiện app không thuộc GID 2000. Đội vận hành định sửa bằng `chmod -R 777 /data`.

**Câu hỏi:**

1. Có thể kết luận “cả Pod chạy non-root” từ Pod-level YAML không?
2. Tại sao UID/GID 10001 không ghi được vào `/data`?
3. Có nên áp `fsGroup: 2000` và chốt luôn là fix được mọi PVC không?
4. Sidecar root + hostPath có rủi ro gì?
5. Cần những bằng chứng nào trước khi đánh dấu đã khắc phục?

**Phân tích mẫu:**

- **(1) Không.** Container-level securityContext của sidecar override UID; phải kiểm tra toàn bộ containers, init/ephemeral containers và process thực tế.
- **(2)** App không sở hữu directory, primary GID không phải 2000, cũng chưa thuộc group 2000; bit `group rwx` vì vậy không đủ.
- **(3)** `fsGroup: 2000` có thể là giải pháp đúng khi driver và access policy cho phép, nhưng cần xác nhận behavior CSI/PVC, supplementary groups, quyền server-side, thời gian sửa ownership và ảnh hưởng Pod khác. Không tự thay tất cả file permission hoặc gắn cả tenant vào GID 2000 mà không đánh giá chia sẻ dữ liệu.
- **(4)** Root trong sidecar cùng hostPath có thể truy cập/sửa log của host nếu quyền mount/namespace cho phép; cần đánh giá chính sách, thay thành volume/collector ít quyền hơn và chặn hostPath không cần thiết.
- **(5)** Cần Pod spec đã chuẩn hóa, `id`/`/proc/<pid>/status` của **hai container**, permission PVC/hostPath, thử ghi đúng chỗ, admission/audit, status rollout và image digest.

**Không nên:** `chmod -R 777` PVC, cấp `privileged: true` cho sidecar hoặc chuyển app UID0 để “làm nó chạy”. Đây là dấu hiệu chữa triệu chứng bằng tăng quyền.

## 17. Kiểm thử policy và CI/CD trước khi phát hành

### 17.1. Kiểm thử tự động nên bao gồm những gì?

| Lớp | Test | Vì sao |
|---|---|---|
| Image | Final image có `Config.User` không phải root | Phát hiện Dockerfile quên USER |
| Build | File ứng dụng/cấu hình có owner/mode phù hợp | Không phụ thuộc chmod 777 khi deploy |
| Kubernetes manifest | `runAsUser/runAsGroup/runAsNonRoot` không mâu thuẫn | Chặn Pod root/missing policy |
| Mọi container | Không có override UID0, privileged hoặc capabilities bất thường | Bịt bypass qua sidecar/init |
| Volume | Paths cần ghi là mount được phép, không write vào Secret hoặc root FS | Tránh lỗi deployment |
| Runtime | Kiểm tra EUID/EGID, Groups, CapEff và NoNewPrivs | Chứng minh hiệu lực |
| Permission denial | Test đường dẫn không được phép ghi bị từ chối | Fail-open có thể nguy hiểm |
| Storage | CSI/ACL/SELinux đáp ứng quyền tối thiểu | Khác biệt giữa cluster |
| Release | Scan, SBOM, image digest và chữ ký được kiểm tra | Identity runtime chỉ là một lớp DevSecOps |
| Drift | Giám sát policy/privilege thay đổi sau deployment | Không chỉ kiểm tra lúc build |

### 17.2. Pseudocode admission policy

```yaml
# PSEUDOCODE - không phải Pod Security Admission/Kyverno/Gatekeeper manifest thực thi.
runtimeIdentityPolicy:
  applyTo:
    - pods
    - deployments
    - daemonsets
    - statefulsets
    - jobs
    - cronjobs
  requireForAllContainers:
    runAsNonRoot: true
    runAsUser:
      allowedRange: [10000, 65535]
      denied: [0]
    runAsGroup:
      denied: [0]
    allowPrivilegeEscalation: false
    readOnlyRootFilesystem: true
    capabilities:
      drop: ["ALL"]
    seccompProfile: RuntimeDefault
  deny:
    - privileged
    - unnecessaryHostPath
    - unapprovedHostNamespaces
  verify:
    - effectiveIdentityAtRuntime
    - expectedWritableVolumes
```

Đây là mô hình yêu cầu, **không áp dụng trực tiếp vào Kubernetes**. Pod Security Admission `restricted` kiểm soát nhiều thuộc tính nhưng không bảo đảm một dải UID/GID số cụ thể cho mọi workload. Để bắt buộc một dải hoặc deny GID0 theo nghiệp vụ, cần policy engine phù hợp và kiểm thử các điểm override. Không áp dải UID 10000–65535 máy móc nếu platform dùng random UID ngoài dải đó hoặc workload cần identity chuyên biệt.

### 17.3. Chu trình kiểm chứng trên production

1. Review manifest, image config, security policy, CSI support và đường dẫn ghi.
2. Chạy lab với UID/GID số dự kiến, ghi kết quả fail/pass.
3. Build, quét image, tạo SBOM, ký và phát hành theo digest.
4. Deploy tới staging có security constraints giống production.
5. Dùng telemetry/debug được phép kiểm tra EUID/EGID, groups, CapEff, NoNewPrivs và thử permission.
6. Kiểm tra sidecar/init/background process, volume mounts, secrets và policy admission.
7. Rollout production theo digest, theo dõi `Permission denied`, crash loops và bất thường privilege.
8. Lưu bằng chứng và điều chỉnh policy nếu có lỗi có cơ sở; không tắt toàn cục để “đạt release”.

## 18. Checklist triển khai UID/GID và xác thực quyền

- [ ] Final Docker image chỉ định `USER` non-root, ưu tiên UID/GID số rõ ràng.
- [ ] Image runtime không phụ thuộc vào file/directory root-owned mà ứng dụng phải ghi.
- [ ] `COPY --chown`, `RUN chown` trong build chỉ áp cho file của image; volume được xử lý riêng.
- [ ] Pod/container có `runAsUser`, `runAsGroup` và `runAsNonRoot` nhất quán.
- [ ] Từng app, sidecar, init container và ephemeral container được kiểm tra override.
- [ ] Không dùng `privileged` hoặc hostPath nhạy cảm nếu không có lý do/phê duyệt.
- [ ] Capabilities được giảm tối đa, dùng `allowPrivilegeEscalation: false` và seccomp phù hợp.
- [ ] Root filesystem read-only khi ứng dụng hỗ trợ; directory cần ghi có mount riêng.
- [ ] Quyền volume được kiểm chứng theo storage driver; không mặc định `fsGroup` luôn hoạt động.
- [ ] Chỉ định supplementary groups khi thật sự cần và kiểm tra implicit group merging.
- [ ] Kiểm tra `id`, `/proc/<pid>/status` trên process thực tế và lưu bằng chứng.
- [ ] Kiểm tra owner/group/mode/ACL và thực hiện thử read/write đúng đường dẫn.
- [ ] Không dùng `chmod 777` hoặc chuyển về UID0 để che lỗi permission.
- [ ] Kiểm tra mount read-only, SELinux/AppArmor, userns mapping nếu permission nhìn đúng mà vẫn fail.
- [ ] CI/admission có positive và negative tests, policy fail-closed cho môi trường yêu cầu.
- [ ] Mọi thay đổi được phát hành lại qua image digest/config đã phê duyệt và rollout có kiểm chứng.

## 19. Các hiểu lầm phổ biến

**“USER app đã đủ để chứng minh non-root.”** Không. Tên `app` phải được ánh xạ đúng; runtime có thể override; app có thể đổi ID sau khởi động. Đọc UID/GID thực tế của PID.

**“runAsUser khác 0 thì GID tự an toàn.”** Không. `runAsGroup` và supplementary groups có thể cấp quyền ngoài mong muốn, ví dụ group sở hữu shared volume.

**“fsGroup làm mọi file trong image thuộc group đó.”** Sai. Nó liên quan tới nhóm bổ sung và xử lý một số volume hỗ trợ; không phải lệnh chown root filesystem.

**“Non-root sẽ không bao giờ có capability nguy hiểm.”** Sai. Linux capabilities có thể được cấp riêng; cần kiểm tra `CapEff` và container securityContext.

**“File chmod 755 là ghi được vì user có quyền read.”** Sai. `755` thường chỉ cho phép owner ghi; non-owner không có `w`. Directory còn cần quyền search/traverse.

**“Root filesystem read-only khiến mọi thứ không ghi được.”** Không. Volume và tmpfs vẫn có thể ghi nếu cho phép; đây là thiết kế thường mong muốn.

**“Chỉ cần docker exec id là đã biết app chính chạy thế nào.”** Không hẳn. Lệnh exec tạo process mới; nếu app đổi user/group, phải xem PID ứng dụng thực tế.

**“Kubernetes RBAC kiểm soát process có thể đọc file PVC.”** Không trực tiếp. RBAC kiểm soát thao tác Kubernetes API; quyền filesystem thuộc Linux/storage/CSI/ACL và chính sách mount.

**“Đổi toàn bộ volume thành 777 sẽ nhanh và an toàn.”** Không. Nó mở quyền cho nhiều tiến trình/tenant; cần tìm nguyên nhân và áp owner/group/mode hẹp nhất.

## 20. Câu hỏi tự kiểm tra và đáp án

1. Khác biệt giữa UID và GID là gì?
2. Trong `/proc/<pid>/status`, cột thứ hai của dòng `Uid:` là gì?
3. Vì sao một image có `USER 10001:10001` vẫn có thể chạy bằng root khi deploy?
4. `runAsNonRoot: true` có tự đặt UID bằng 10001 không?
5. Vì sao chỉ đặt `runAsUser: 10001` chưa đủ để kiểm soát group?
6. `fsGroup: 2000` khác `runAsGroup: 2000` như thế nào?
7. Dockerfile `chown /data` có sửa owner bind mount host khi container khởi động không?
8. Tại sao một tiến trình EUID 10001 vẫn có thể không ghi được directory owner 10001?
9. Vì sao cần kiểm tra CapEff và NoNewPrivs ngoài UID/GID?
10. Khi PVC không ghi được, vì sao không nên `chmod -R 777`?
11. Khi Pod có sidecar chạy root, Pod-level non-root có đủ không?
12. Khi nào `fsGroupChangePolicy: OnRootMismatch` không cho hiệu quả như mong muốn?
13. Tại sao không nên suy quyền ghi chỉ từ `test -w` hoặc `ls -l`?
14. Với image distroless không có shell, nên làm thế nào để kiểm chứng?
15. Negative test tối thiểu cho hardening runtime là gì?

**Đáp án gợi ý:** (1) UID định danh user, GID nhóm; (2) effective UID; (3) Docker/Kubernetes override hoặc tiến trình đổi ID; (4) không, đó là ràng buộc non-root chứ không chọn một UID cụ thể; (5) primary/supplementary groups có thể không mong muốn; (6) runAsGroup đặt primary GID, fsGroup phục vụ truy cập volume và nhóm bổ sung; (7) không, bind mount có metadata riêng; (8) mount read-only, ACL/MAC, quyền directory parent hoặc quyền đang dùng khác; (9) khả năng đặc quyền bổ sung không hiện ở UID; (10) mở quyền quá rộng; (11) không, kiểm tra từng container; (12) CSI/volume không hỗ trợ hoặc điều kiện xử lý ownership khác; (13) ACL, mount, namespace và EUID thực tế; (14) công cụ debug/runtime telemetry được phép, không đổi image production tùy tiện; (15) chứng minh đường dẫn/đặc quyền không được phép bị từ chối.

## 21. Tài liệu tham khảo

- [Dockerfile reference — USER](https://docs.docker.com/reference/dockerfile/#user) — USER, UID/GID và các lệnh Dockerfile.
- [Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/) — `--user`, mounts, read-only, capabilities.
- [Docker Engine Security](https://docs.docker.com/engine/security/) — Security model, capabilities, rootless và user namespaces.
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `runAsUser`, `runAsGroup`, `fsGroup`, supplementary groups.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/restricted policies.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `emptyDir`, projected volumes, hostPath và volume lifecycle.
- [Kubernetes — CSI](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — CSI volumes và các khác biệt storage.
- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html) — Process credentials và user/group IDs.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — Quyền riêng biệt ở cấp process.
- [Linux man-pages — proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) — Uid, Gid, Groups, CapEff và trạng thái tiến trình.

**Ghi nhớ:** **Non-root là thuộc tính của tiến trình đang chạy, không phải lời hứa trong Dockerfile.** Cần xác minh **EUID, EGID, supplementary groups, capabilities và quyền file/volume** của đúng tiến trình, đồng thời bảo đảm image và Kubernetes đã áp các ranh giới không tăng đặc quyền. Khắc phục lỗi quyền bằng **owner/group/mount phù hợp**, không bằng cách mở toàn bộ quyền hoặc quay lại UID 0.
