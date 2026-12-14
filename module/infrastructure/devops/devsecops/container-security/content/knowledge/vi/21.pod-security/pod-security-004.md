# ReadOnlyRootFilesystem và volume phục vụ thư mục tạm

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Bảo vệ Pod  
> **Trọng tâm:** Cấu hình root filesystem container chỉ đọc bằng `readOnlyRootFilesystem: true`, cung cấp riêng các đường dẫn ghi hợp lệ qua volume tạm như `emptyDir`, hiểu quyền truy cập, tài nguyên, vòng đời dữ liệu và xác minh hiệu lực trên Docker/Kubernetes.

## 1. Mục tiêu học tập và tình huống mở đầu

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **image layer**, **container writable layer**, **root filesystem chỉ đọc** và các **volume mount**.
2. Chỉ ra ý nghĩa chính xác của `securityContext.readOnlyRootFilesystem: true` trong Kubernetes và `docker run --read-only` trong Docker.
3. Phân tích ứng dụng cần ghi gì vào `/tmp`, `/var/tmp`, `/run`, cache, PID socket, upload staging hoặc log, rồi thiết kế **volume ghi hẹp theo mục đích** thay vì tắt read-only rootfs.
4. Phân biệt `emptyDir` disk-backed và memory-backed `emptyDir.medium: Memory`; giải thích khi nào file còn sau **container restart**, khi nào biến mất sau **Pod bị xóa/thay thế**.
5. Thiết lập UID/GID, `fsGroup`, `volumeMounts`, `sizeLimit` và resource requests/limits tương ứng; không sửa lỗi bằng `chmod -R 777` hoặc `privileged`.
6. Kiểm tra được **negative test**: không ghi được vào rootfs; **positive test**: ghi được vào đúng volume tạm; phân biệt cấu hình và hành vi runtime.
7. Xác định các giới hạn của read-only rootfs: dữ liệu nhạy cảm vẫn có thể đọc, volume RW vẫn có thể sửa, memory/tmpfs không đồng nghĩa mã hóa/không rò, và ứng dụng có thể bị khai thác qua thư mục tạm.
8. Hoàn thành lab Docker và Kubernetes trên môi trường riêng, xử lý tình huống thực tế, checklist rollout và quy trình ứng phó sự cố.

**Tình huống:** Dịch vụ `pdf-preview` trong Kubernetes bắt đầu báo `Permission denied` sau khi nhóm bảo mật yêu cầu `readOnlyRootFilesystem: true`. Developer phản ứng bằng cách bỏ kiểm soát này để ứng dụng ghi vào `/tmp` và `/var/cache/pdf` như trước. Kết quả là ứng dụng hoạt động, nhưng rootfs lại có thể bị sửa trong runtime, tăng nguy cơ khi một lỗi ứng dụng cho phép tiến trình ghi file ngoài ý muốn.

Thiết kế tốt hơn: giữ **rootfs chỉ đọc**, xác định chính xác các thư mục ứng dụng cần ghi, mount `emptyDir` hoặc `tmpfs` vào **đúng vị trí**, giới hạn dung lượng, dùng UID/GID thích hợp, rồi kiểm thử rằng không còn đường ghi ngoài phạm vi đã phê duyệt.

Điểm cần ghi nhớ ngay từ đầu: **read-only root filesystem là một lớp giảm tác động (hardening), không phải cơ chế sandbox hoàn chỉnh hay giải pháp bảo mật dữ liệu.** Bài học gắn với module DevSecOps container security: build image, secrets, runtime privileges, Pod policy, CNI, CSI, giám sát và incident response.

## 2. Ba bề mặt filesystem khác nhau

### 2.1. Image, writable layer và volume

```mermaid
flowchart TD
    IMG["OCI image: các layer bất biến theo digest"] --> ROOT["Root filesystem nhìn thấy trong container"]
    RW["Container writable layer (khi được cho phép)"] --> ROOT
    ROOT --> APP["Tiến trình ứng dụng"]
    TMP["emptyDir disk/memory: mount vào /tmp"] --> APP
    RUN["emptyDir riêng: mount vào /run/app"] --> APP
    PV["PVC / hostPath: mount dữ liệu khác"] --> APP
    SC["securityContext.readOnlyRootFilesystem = true"] --> ROOT
    SC -. "Không tự đặt các volume thành RO" .-> TMP
    SC -. "Không tự đặt các volume thành RO" .-> PV
```

- **Image layers:** artifact được build, scan, ký, phân phối qua registry; digest xác định nội dung image.
- **Container writable layer:** lớp ghi mà runtime thường cung cấp trên rootfs; thay đổi vào đây không làm đổi image digest và thường mất theo vòng đời container.
- **Volume mount:** filesystem hoặc storage được gắn tại một đường dẫn của container, có chế độ mount và lifecycle **riêng**. Volume có thể được ghi dù rootfs đã chỉ đọc.

Ví dụ:

```text
Root filesystem ứng dụng:     /usr /etc /opt/app ...  -> chỉ đọc
Đường dẫn tạm của ứng dụng:   /tmp                 -> emptyDir RW
PID / Unix socket ứng dụng:  /run/app             -> emptyDir RW
Dữ liệu input:                /data/input          -> PVC/ConfigMap/Secret RO
Dữ liệu output bền vững:     /data/output         -> PVC theo yêu cầu
```

Bật `readOnlyRootFilesystem: true` **không** khiến mọi đường dẫn của container trở thành bất khả ghi: những mount riêng biệt (ví dụ `emptyDir`, PVC RW, `/dev/shm` hoặc mount hệ thống do runtime quản lý tùy nền tảng) có đặc tính riêng. Vì vậy phải kiểm tra **toàn bộ mount table**, không chỉ một flag.

### 2.2. Đọc/ghi không giống quyền truy cập

Một mount `rw` không tự cấp quyền Linux để ghi. Nếu Pod chạy UID 10001 còn thư mục chỉ cho root ghi, app vẫn gặp `Permission denied`. Ngược lại, `ro` cấm ghi qua đường mount đó **kể cả khi mode file là 0777**. Cần xem kết hợp:

| Điều kiện | Vai trò |
|---|---|
| `readOnlyRootFilesystem` | Cấm ghi vào rootfs của container |
| `volumeMounts[].readOnly` | Giới hạn riêng từng mount trong từng container |
| UID/GID, supplementary groups | Xác định identity process để kiểm tra permission |
| POSIX mode/ACL | Cho phép hay từ chối quyền đọc/ghi theo file/directory |
| SELinux/AppArmor và policy host | Có thể tiếp tục hạn chế dù POSIX mode cho phép |
| Volume plugin/filesystem | Quyết định khả năng mount, ownership, resize, backing store |
| Resource limits và node pressure | Giới hạn hoặc gây eviction/OOM khi ghi dữ liệu |

### 2.3. Thư mục có sẵn trong image không tự thành nơi ghi

Nhiều base image tạo sẵn `/tmp` (thường với mode `1777`), `/var/tmp` và `/var/cache`. Khi rootfs chuyển RO, mode `1777` **không thắng được mount read-only**. Nếu không có volume mount vào `/tmp`, thao tác ghi có thể trả `Read-only file system`.

Tương tự, nếu image **không có** thư mục `/run/app`, chỉ ghi `mkdir /run/app` lúc startup sẽ thất bại nếu parent nằm trên rootfs RO và quyền ghi không được cung cấp. Cần chuẩn bị đường dẫn image/mount trong thiết kế, hoặc mount volume tại đường dẫn mà runtime cho phép và app cần, rồi kiểm chứng trong môi trường thật.

## 3. Kubernetes readOnlyRootFilesystem: chính xác ở vị trí nào?

### 3.1. Đặt dưới container securityContext

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-concept
  namespace: app-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
```

Đây là **đoạn minh họa tối thiểu**, không phải Pod hardening hoàn chỉnh. Trường `readOnlyRootFilesystem` nằm dưới **`spec.containers[].securityContext`**, không phải `spec.securityContext` cấp Pod. Mỗi init container, sidecar và ephemeral container có securityContext riêng phải được kiểm tra.

Không khai báo trường này thường đồng nghĩa **không yêu cầu rootfs chỉ đọc** từ thuộc tính đó; đừng coi default image hoặc một policy khác là bằng chứng field đã được thực thi.

### 3.2. Mẫu Pod giảm đặc quyền đầy đủ hơn

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-reference
  namespace: app-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: temporary
          mountPath: /tmp
          readOnly: false
  volumes:
    - name: temporary
      emptyDir:
        sizeLimit: 32Mi
```

**Điểm cần xem:**

- `runAsUser/runAsGroup/runAsNonRoot`: tiến trình không chạy với UID0; chỉ có tác dụng nếu app và image hỗ trợ.
- `fsGroup`: có thể giúp cấp quyền group cho các loại volume được hỗ trợ, trong đó có emptyDir ở nhiều triển khai; **phải kiểm chứng owner/mode thực tế**, đặc biệt khi dùng CSI khác.
- `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false` và drop ALL capabilities là các lớp hardening khác.
- `readOnlyRootFilesystem: true`: rootfs image-only, không tự chặn ghi vào `/tmp` đã có volume.
- `emptyDir.sizeLimit`: ngân sách dữ liệu tạm của volume trong phạm vi cơ chế hỗ trợ/giám sát của node, không nên xem như quota bảo đảm tuyệt đối độc lập với filesystem.
- `automountServiceAccountToken: false`: phù hợp nếu app không cần Kubernetes API; không tự tắt cloud workload identity khác.

Mẫu này vẫn cần chính sách network, image digest/signature, probes, secret delivery và resource sizing cho một workload production. Với image BusyBox thật, `/tmp` có sẵn; việc mount emptyDir che khuất nội dung image bên dưới tại đường dẫn mount đó.

### 3.3. Một Pod có nhiều container: RO là **theo container**

```yaml
# Trích đoạn PodSpec minh họa hai container cùng mount một volume.
spec:
  containers:
    - name: api
      image: registry.example.invalid/api@sha256:<approved-digest>
      securityContext:
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
    - name: helper
      image: registry.example.invalid/helper@sha256:<approved-digest>
      securityContext:
        readOnlyRootFilesystem: false
      volumeMounts:
        - name: scratch
          mountPath: /scratch
          readOnly: false
  volumes:
    - name: scratch
      emptyDir: {}
```

Mẫu trên **cố ý chứa sai lệch chính sách** ở container `helper`. Dù `api` có rootfs RO, helper vẫn có rootfs riêng RW. Hơn nữa, cả hai có thể ghi cùng `scratch` qua emptyDir. Nếu helper bị xâm nhập, nó có thể sửa file mà app chính sẽ đọc. Chính sách phải xem **từng container và tất cả volume mounts**, kể cả init và ephemeral containers.

### 3.4. PSA Restricted có bắt buộc rootfs RO không?

**Không nên tuyên bố Pod Security Standards mức Restricted mặc định bắt buộc `readOnlyRootFilesystem: true`.** Restricted yêu cầu nhiều kiểm soát như non-root, seccomp, privilege escalation và capabilities theo phiên bản, nhưng thuộc tính rootfs RO **không phải điều kiện bắt buộc được chuẩn hóa như một yêu cầu chung của Restricted**.

Nếu doanh nghiệp yêu cầu mọi application container có rootfs RO, cần thiết lập **chính sách bổ sung** qua policy engine/admission hoặc CI/GitOps validation; phải tính các workload system cần ngoại lệ và negative tests. Chế độ PSA `warn`/`audit` không tự chặn Pod; chỉ `enforce` có tác dụng từ chối theo policy tương ứng.

## 4. Điều tra ứng dụng đang ghi vào đâu

### 4.1. Phân nhóm đường dẫn tạm

| Đường dẫn / loại dữ liệu | Ví dụ thực tế | Thiết kế gợi ý |
|---|---|---|
| `/tmp` | File tạm khi xử lý ảnh/PDF, unzip, compiler temp | `emptyDir` hoặc `tmpfs` với quota và quyền phù hợp |
| `/var/tmp` | File tạm tồn tại lâu hơn một tiến trình | Volume riêng nếu app thực sự cần; retention rõ |
| `/run` hoặc `/run/app` | PID file, Unix domain socket, runtime lock | Volume nhỏ, thường `emptyDir`, không gắn cả host `/run` |
| `/var/cache/myapp` | Cache HTTP, ML model/shader hoặc thumbnail | EmptyDir giới hạn nếu có thể tái tạo; PVC nếu cần bền |
| `/var/log/myapp` | File log do app ghi | Ưu tiên stdout/stderr; nếu bắt buộc file log, volume riêng và rotation |
| `/data/input` | Nguồn dữ liệu do dịch vụ khác cung cấp | Read-only PVC, ConfigMap/Secret nếu thích hợp |
| `/data/output` | Kết quả cần bền vững | PVC/object storage, không dùng emptyDir cho dữ liệu quan trọng |
| `$HOME`, `~/.cache` | Cache runtime của Python/Java/Node/npm, thư mục người dùng | Đặt `HOME`/cache path được phép; volume nếu có nhu cầu |
| `/etc` hoặc `/usr` | App cố sửa cấu hình/binary của image khi chạy | **Sửa thiết kế image/app**, không cấp volume RW rộng |

### 4.2. Làm inventory trước khi đổi cấu hình

Từ code, Dockerfile và log staging, xác định:

1. Những lệnh startup nào tạo file? PID, lock, cache, tmp, log, download.
2. Thư viện/runtime mặc định dùng biến môi trường nào? `TMPDIR`, `HOME`, `XDG_CACHE_HOME`, Java temp dir, Python `tempfile.gettempdir()`.
3. Startup có chạy migration, `chmod`, `chown`, download binary hoặc ghi cấu hình vào `/etc` không?
4. File nào bắt buộc tồn tại sau **container restart**, sau **Pod recreation**, và sau **node loss**?
5. Dung lượng tối đa, số file, thời gian lưu và số container nào cần cùng đọc/ghi?
6. Có secret, dữ liệu cá nhân hoặc output nhạy cảm bị đưa vào temp/cache/log không?
7. Có thư mục writable nằm trong `PATH`, plugin search path hoặc nơi ứng dụng load executable/code không?

**Kết quả inventory:** bảng `path → purpose → producer/consumer → required lifetime → volume type → mode/owner → max size → cleanup/monitoring`. Không thêm volume cho mọi path “có thể ghi” khi chỉ vài path có nhu cầu thực.

### 4.3. Dấu hiệu khi bật RO quá sớm

- `Read-only file system` khi tạo file tạm.
- `Permission denied` khi mount mới có quyền sở hữu chưa phù hợp, dù volume ở chế độ RW.
- `No such file or directory` nếu runtime không tạo được parent dir hoặc app giả định path tồn tại.
- App báo không tạo được PID/socket trong `/run`.
- JVM, Python, Node.js hoặc thư viện render không tạo được cache/temp.
- Sidecar log agent hoặc init container crash dù container app chính hoạt động.
- Readiness probe không đạt do app chưa khởi động, không nhất thiết kubelet/CRI lỗi.

**Không áp ngay giải pháp `readOnlyRootFilesystem: false` hoặc `chmod 777`.** Cần xác định path, type của lỗi (RO mount hay POSIX permission), UID/GID và volume mount thực.

## 5. emptyDir: storage tạm theo vòng đời Pod

### 5.1. emptyDir disk-backed mặc định

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 128Mi
```

Khi dùng `emptyDir: {}` hoặc không chọn medium, Kubernetes thường cung cấp emptyDir từ **local ephemeral storage** của node. Nội dung có thể tồn tại qua **container crash/restart trong cùng một Pod**, nhưng bị dọn khi **Pod bị loại bỏ khỏi node**. Tạo lại Deployment/Pod mới không khôi phục nội dung cũ; restart của container khác với recreate Pod.

Tác động bảo mật/vận hành:

- Dữ liệu local có thể nằm trên storage node; không tự được mã hóa chỉ vì là emptyDir.
- Nếu có dữ liệu nhạy cảm, cần mã hóa/giảm retention theo threat model; đừng coi tmp là secret store.
- Disk-backed emptyDir cạnh tranh tài nguyên với image layers, logs và những Pod khác trên node.
- Khi đạt giới hạn/điều kiện node pressure, Pod có thể bị **evict** hoặc ghi thất bại; outcome phụ thuộc kubelet measurement/quota, filesystem và cấu hình node.
- EmptyDir không là backup; dùng PVC/object storage cho dữ liệu cần bền.

### 5.2. emptyDir memory-backed: `medium: Memory`

```yaml
volumes:
  - name: fast-temporary
    emptyDir:
      medium: Memory
      sizeLimit: 32Mi
```

Với `medium: Memory`, kubelet dựng vùng tmpfs memory-backed. Bản chất **tạm theo Pod**, không phải ổ đĩa bền. Dữ liệu viết vào tmpfs tiêu thụ **bộ nhớ**, có thể bị tính vào memory usage/limits của container viết dữ liệu và góp phần gây OOM/pressure. Không đồng nhất `sizeLimit` với giới hạn RSS của app hay mức bảo đảm tuyệt đối “không xảy ra OOM”.

| Tiêu chí | Disk-backed `emptyDir` | `medium: Memory` |
|---|---|---|
| Nơi lưu chính | Local ephemeral storage của node | tmpfs/memory |
| Vòng đời | Theo Pod | Theo Pod |
| Còn sau container restart cùng Pod | Thường có | Thường có |
| Còn sau Pod bị xóa/thay thế | Không | Không |
| Tài nguyên chính cần quản | Ephemeral-storage, disk/inodes, node pressure | Memory limit, OOM/pressure, tmpfs size |
| Thích hợp | Cache/lab/file tạm có giới hạn, không yêu cầu cực nhanh | File tạm nhỏ, tốc độ cao, một số dữ liệu nhạy cảm theo threat model |
| Không nên dùng | Dữ liệu cần durability | Cache lớn không kiểm soát, coi tmpfs là secret store |
| Cần giám sát | Disk usage, inode, eviction | Memory RSS/working set, tmpfs usage, OOM |

**Không được khẳng định memory-backed emptyDir luôn không bao giờ swap, không thể bị dump hoặc an toàn tuyệt đối cho secret.** Tác động swap, core dump, node policies và runtime phụ thuộc OS/Kubernetes configuration. Khi chứa secret, vẫn cần phân quyền, không ghi log, cleanup và quản trị node.

### 5.3. sizeLimit và ephemeral-storage quota là hai lớp khác nhau

Có ba giới hạn thường bị trộn:

1. `emptyDir.sizeLimit` — ngân sách cho **một emptyDir volume**, khả năng enforcement phụ thuộc môi trường.
2. `resources.requests/limits.ephemeral-storage` — tài nguyên **local ephemeral storage** mà scheduler/kubelet quản lý cho container/Pod trên node khi measurement/enforcement được bật và node filesystem được hỗ trợ.
3. `resources.requests/limits.memory` — ngân sách bộ nhớ, có liên quan đặc biệt đến `emptyDir.medium: Memory`.

Ví dụ:

```yaml
resources:
  requests:
    cpu: 50m
    memory: 64Mi
    ephemeral-storage: 64Mi
  limits:
    cpu: 250m
    memory: 192Mi
    ephemeral-storage: 256Mi
```

**Giải thích:** với disk-backed emptyDir, tổng sử dụng local ephemeral storage có thể tính từ writable layer, container logs và disk-backed emptyDir (theo cơ chế đo đạc của kubelet). **Memory-backed emptyDir không được tính tương tự như disk-backed vào ephemeral-storage quota**; nó tiêu thụ memory. Đừng chọn `emptyDir.sizeLimit: 128Mi` rồi cho rằng `limits.ephemeral-storage: 64Mi` bảo đảm Pod luôn chứa đủ 128Mi; các giới hạn có thể cắt nhau và gây eviction/failure sớm hơn.

Node filesystem layout, quota support, disk scanning và open-but-deleted files có thể khiến số đo/thực thi khác kỳ vọng. Cần **monitoring/negative test trên node pool thật**, không dùng một YAML field để cam kết không có disk pressure.

### 5.4. Quan hệ giữa mount và data lifecycle

```text
Pod A được tạo
  ├── container #1 start -> ghi /tmp/result
  ├── container #1 crash -> restart trong chính Pod A
  │      └── /tmp/result vẫn có thể còn trong emptyDir
  ├── container #2 trong Pod A mount cùng volume -> nhìn thấy result
  └── Pod A bị xóa/evicted/thay thế
         └── emptyDir được dọn, Pod B không nhận result của Pod A
```

**Ứng dụng phải giả định file tạm có thể không tồn tại** khi Pod mới chạy. Nếu một bước pipeline cần truyền file qua các Pod, dùng object storage, PVC/CSI hoặc cơ chế durable phù hợp, không sử dụng emptyDir như queue/bucket lâu dài.

## 6. Phân quyền cho volume tạm

### 6.1. UID/GID không phải tên user

Trong Linux, kernel kiểm tra UID/GID số, supplementary groups, ACL, mode bits và LSM. Với Pod non-root:

```yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
```

- `runAsUser` và `runAsGroup` đặt danh tính cho process theo scope được khai báo.
- `fsGroup` bổ sung nhóm và có thể ảnh hưởng ownership/permissions cho các volume mà plugin/runtime hỗ trợ; với emptyDir thường dùng để cấp quyền group.
- `fsGroup` **không đảm bảo mọi CSI driver, hostPath, NFS hoặc file trong mount sẽ được chown chính xác theo ý bạn**. Cần đọc tài liệu driver và kiểm tra.
- Mount `readOnly: false` không cấp quyền nếu directory thiếu group write hoặc process không thuộc nhóm phù hợp.
- Một biến môi trường `HOME=/tmp` giúp runtime tìm chỗ ghi nhưng không tự sửa mode/ownership của `/tmp`.

### 6.2. Lỗi Permission denied và Read-only file system cần xử lý khác nhau

| Dấu hiệu | Có thể là | Cách kiểm |
|---|---|---|
| `Read-only file system` | Mount RO hoặc rootfs RO | `/proc/self/mountinfo`, PodSpec volumeMounts/readOnly |
| `Permission denied` | UID/GID, mode/ACL, LSM, parent dir | `id`, `stat`, `ls -ld`, SELinux/AppArmor logs |
| `No space left on device` | Disk/inodes/quota hoặc tmpfs full | Node ephemeral-storage, df, inode, emptyDir.sizeLimit |
| `Killed (OOM)` | Process/memory-backed emptyDir vượt ngân sách | Pod terminated.reason, memory metrics |
| `No such file or directory` | MountPath sai, parent hoặc config thiếu | `ls`/PodSpec/image layout, correct mount |
| File sau restart biến mất | Pod mới tạo hoặc mount sai | Pod UID, volume type, rollout/eviction events |
| File shared temp bị sửa lẫn | Multi-container cùng volume RW | Mọi volumeMount, ownership, per-app directories |

**Không dùng `chmod -R 777`, `chown -R /` hoặc privileged init container như phản xạ.** Chọn path hẹp, UID/GID/group phù hợp và quan sát state. Rootfs RO vẫn nên giữ bật trong lúc xử lý permission.

### 6.3. Sticky bit, `umask` và file tạm an toàn

- Với thư mục chung kiểu `/tmp`, mode `1777` có sticky bit giúp hạn chế việc user khác xóa/đổi tên file không thuộc họ trong nhiều tình huống POSIX; không làm nội dung file tự mã hóa.
- Dùng `mktemp` hoặc thư viện tạo temp file an toàn, tránh tên file cố định có thể bị symlink/race.
- Thiết lập `umask 077` khi tạo temp chứa thông tin nhạy cảm; không dùng `0666`/`0777` rộng cho mọi file.
- Nếu nhiều container cùng mount emptyDir và cùng UID/GID, chúng có thể đọc/ghi dữ liệu của nhau; **đừng coi thư mục chung là ranh giới bảo mật giữa các container**.
- Dọn file tạm định kỳ theo ứng dụng, giới hạn TTL, không để dữ liệu lưu quá lâu sau job.

### 6.4. Khi nào dùng nhiều volume thay vì một `/tmp` chung?

Ví dụ `pdf-preview` có ba loại file:

1. File tải về từ người dùng, không tin cậy → `/tmp/uploads`.
2. File cache nội bộ, có thể tái tạo → `/var/cache/pdf`.
3. PID/socket của process → `/run/pdf`.

Có thể tạo volume riêng cho từng path, với giới hạn, UID/GID, retention và quyền mount **khác nhau**. Nếu để chung, một lỗi path traversal hoặc cache poisoning có thể sửa file của thành phần khác. Nhưng volume riêng vẫn không cách ly hoàn toàn nếu cùng container/process có quyền ghi cả ba; cần kiểm soát ở application layer.

## 7. Hardening nhiều lớp và các giới hạn

### 7.1. Rootfs RO giúp gì?

- Giảm khả năng sửa binary/config/package nằm trong image rootfs.
- Làm một số dạng persistence hoặc download-then-execute trên rootfs khó hơn.
- Dễ phát hiện ứng dụng có hành vi ghi file bất ngờ trong staging.
- Buộc nhóm triển khai quản lý write paths rõ ràng, giảm drift giữa các Pod.

**Không** có nghĩa:

- Một tiến trình không thể ghi file ở mọi nơi (volume tmp RW vẫn có).
- Không thể tải script vào `/tmp` rồi thực thi nếu mount và policy còn cho phép; read-only không đồng nghĩa `noexec`.
- Không thể đọc secret hoặc thực hiện network exfiltration; bảo vệ confidential data cần control riêng.
- Không thể chạy process nguy hiểm, dùng capability, truy cập runtime socket hoặc lạm dụng cloud IAM.
- Mọi Pod có rootfs RO đều đạt Pod Security Restricted / image trust / CNI policy.

### 7.2. Rủi ro của thư mục tạm có quyền ghi

| Nguy cơ | Bối cảnh | Kiểm soát |
|---|---|---|
| Temp-file symlink/race | App dùng tên file đoán được trong `/tmp` | `mktemp`, open flags an toàn, directory riêng |
| Cache poisoning | Sidecar hoặc dữ liệu không tin cậy sửa cache | Không share cache với trust zone khác, checksum/integrity |
| Execution từ temp | Script/binary nằm trong writable volume | Không chạy code từ temp, giới hạn exec path, runtime policies |
| DoS disk/inodes | Upload/decompression vô hạn | Quota, size limit, rate limit, file count/TTL |
| OOM tmpfs | Volume memory-backed tăng nhanh | Memory limits, sizeLimit, metrics |
| Rò dữ liệu | Temp có PII/token, file mode quá rộng | Permission hẹp, encryption ở tầng dữ liệu khi cần, cleanup |
| Cross-container tampering | Cùng emptyDir RW trong Pod | Hạn quyền từng mount, tránh sharing không cần |
| HostPath lộ host data | Thay emptyDir bằng mount `/tmp` của node | **Không mount host path** nếu chỉ cần temporary storage |

### 7.3. Pod Security, image và network vẫn cần thiết

Một triển khai production cần phối hợp:

- **Image:** build từ base tin cậy, quét CVE, SBOM, ký và deploy bằng digest.
- **Process:** `runAsNonRoot`, `allowPrivilegeEscalation: false`, drop capabilities, seccomp RuntimeDefault.
- **Filesystem:** rootfs RO, chỉ một số volume RW, không hostPath/runtime socket, quyền temp chặt.
- **Network:** NetworkPolicy/egress gateway thực sự được CNI enforce; hạn chế SSRF.
- **Identity:** ServiceAccount RBAC/IAM tối thiểu, secrets được cấp qua đường an toàn.
- **Node:** kubelet/CRI/OCI runtime/kernel/CSI/CNI patch và host file security.
- **Detection:** log lỗi ghi filesystem, tmpfs/disk usage, OOM/eviction và file integrity khi phù hợp.

**Kết luận kỹ thuật:** rootfs RO là một lớp enforcement quan trọng nhưng không đủ một mình; toàn bộ Pod vẫn dùng chung kernel/node và các chính sách hạ tầng.

## 8. Docker: mô phỏng rootfs chỉ đọc và tmpfs

### 8.1. Bật `--read-only`

```bash
# Chỉ dùng trên Docker daemon/máy lab bạn sở hữu.
docker run --rm --read-only \
  alpine:3.23 \
  sh -c 'cat /etc/os-release >/dev/null; id'
```

Command đọc file, không cần ghi. Nếu app cần tạo temp, phải cung cấp filesystem khác tại đúng đích.

### 8.2. Cấp vùng `/tmp` memory-backed bằng `--tmpfs`

```bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  alpine:3.23 \
  sh -ec '
    id
    touch /tmp/demo
    printf "TEMP_OK\n" > /tmp/demo
    cat /tmp/demo
    grep " /tmp " /proc/self/mountinfo
  '
```

**Kỳ vọng:** file `/tmp/demo` được tạo và đọc dù rootfs RO. `--tmpfs` ở đây thuộc Docker, khác object Kubernetes `emptyDir`, nhưng có cùng mục tiêu cung cấp writable temporary mount.

Tùy Docker platform/version và rootless settings, tùy chọn tmpfs/mount options có thể khác. Không bật `--privileged` để buộc lab PASS. Nếu app cần thư mục khác, phải mount thêm đúng path thay vì tắt rootfs RO.

### 8.3. Docker Compose: `read_only` và `tmpfs`

```yaml
# Ví dụ tham khảo, không phải app/image có sẵn.
services:
  worker:
    image: registry.example.invalid/worker@sha256:<approved-digest>
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m,mode=1777
```

Image digest là placeholder; phải thay bằng artifact đã phê duyệt. Compose `read_only` bảo vệ root filesystem nhưng mount khác vẫn có quyền riêng. Nếu cần persistent output, dùng volume chuyên biệt; không lưu output cần bền trong tmpfs.

## 9. Kubernetes: thiết kế Pod có write paths tối thiểu

### 9.1. Cấu hình mẫu cho dịch vụ xử lý tài liệu

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pdf-preview
  namespace: app-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: pdf-preview
  template:
    metadata:
      labels:
        app: pdf-preview
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/pdf-preview@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          env:
            - name: TMPDIR
              value: /tmp
            - name: XDG_CACHE_HOME
              value: /var/cache/pdf
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
              ephemeral-storage: 64Mi
            limits:
              cpu: 500m
              memory: 384Mi
              ephemeral-storage: 256Mi
          volumeMounts:
            - name: temp-files
              mountPath: /tmp
              readOnly: false
            - name: app-cache
              mountPath: /var/cache/pdf
              readOnly: false
            - name: app-run
              mountPath: /run/pdf
              readOnly: false
      volumes:
        - name: temp-files
          emptyDir:
            sizeLimit: 64Mi
        - name: app-cache
          emptyDir:
            sizeLimit: 64Mi
        - name: app-run
          emptyDir:
            medium: Memory
            sizeLimit: 8Mi
```

**Mẫu triển khai để review, không áp nguyên bản:** registry/digest giả, namespace chưa chắc tồn tại, ứng dụng có thể yêu cầu khác về filesystem/permission, logging, probes, ports và IAM. Tổng ngân sách disk-backed emptyDir (64Mi + 64Mi) và ephemeral-storage limit (256Mi) chưa bao gồm mọi biến động logs/writable layers; phải dự toán theo workload. `/run/pdf` memory-backed tiêu thụ memory, không thay yêu cầu về memory limit.

### 9.2. Vì sao không mount một PVC lớn làm “/tmp chung”?

Nếu dữ liệu chỉ cần tạm thời, dùng PVC bền vững để chia sẻ `/tmp` có thể khiến dữ liệu nhạy cảm hoặc cache tồn tại ngoài vòng đời Pod, đồng thời tăng nguy cơ giao thoa tenant/replica. EmptyDir phù hợp khi:

- File có thể tái tạo và chỉ cần trong một Pod.
- Mất file khi Pod bị thay thế là chấp nhận được.
- Dung lượng được ước tính và giám sát.

PVC/object storage cần thiết khi dữ liệu **phải bền hoặc chuyển qua Pod**, nhưng quyền dữ liệu và trách nhiệm backup/restore phải thiết kế riêng. Tuyệt đối tránh `hostPath: /tmp` của node chỉ để “sửa Permission denied”.

### 9.3. Init container và sidecar cần được xem như workload thật

Với nhiều container:

- Đặt rootfs RO cho **mỗi** container phù hợp, bao gồm init containers và sidecars.
- Nếu init container phải ghi tạo file trước cho app, kiểm soát owner/mode và volume chung, không yêu cầu root/privileged vô cớ.
- Có thể mount cùng emptyDir vào các path khác nhau và đặt `volumeMounts[].readOnly: true` cho consumer không cần ghi.
- Không dùng chung temp volume cho container thuộc các mức tin cậy khác nhau nếu tránh được.
- Nếu một sidecar vẫn rootfs RW, không tuyên bố “toàn Pod read-only” chỉ vì container chính có flag RO.

### 9.4. Cẩn trọng với runtime/tooling tự ghi file

Các runtime hoặc công cụ có thể mặc định ghi ở vị trí khác nhau:

| Runtime/tool | Đường dẫn thường gặp | Điều chỉnh phù hợp |
|---|---|---|
| Python tempfile | `/tmp` hoặc `TMPDIR` | Mount /tmp, đặt TMPDIR nếu cần |
| Java/JVM | `java.io.tmpdir`, tùy thư viện | Đặt `-Djava.io.tmpdir=/tmp` trong cấu hình Java được kiểm thử |
| Node.js/npm | `$HOME/.npm` hoặc `$HOME/.cache` | Chuyển cache về volume riêng, tránh npm install khi startup |
| Chromium/headless browser | Profile/cache/temp dirs | Các flag profile/cache và volume tạm riêng, kiểm memory |
| Nginx/web server | PID/client body/cache/log paths | Dùng image/cấu hình non-root có write paths rõ; ưu tiên stdout/stderr |
| Python/pip | `__pycache__` và cache | Build trước, tránh `pip install` startup; `PYTHONDONTWRITEBYTECODE=1` nếu thích hợp |
| Database | WAL/data files | **Không** dùng emptyDir nếu cần durability; PVC/storage phù hợp |

Đừng “sửa” bằng cách cho app ghi vào `/usr/local`, mount toàn bộ rootfs RW hoặc chạy container root; cần thay build/startup design để immutable at runtime.

## 10. Thực hành A — Docker rootfs RO: negative và positive test

**Mục tiêu:** tự quan sát việc rootfs RO từ chối ghi vào `/tmp` khi chưa có volume, sau đó tạo được file trong tmpfs khi cấp đúng mount. Không mount bất kỳ thư mục host, runtime socket hay dữ liệu thật nào.

**Điều kiện:** máy lab có Docker Engine và image Alpine được phép pull. Các container đều dùng `--rm`, không ảnh hưởng ứng dụng production. Chỉ chạy trên daemon/máy bạn sở hữu; không thực hiện trên shared production daemon.

### 10.1. Negative test: không có volume

```bash
docker run --rm \
  --read-only \
  alpine:3.23 \
  sh -ec '
    ls -ld /tmp
    if touch /tmp/should-not-exist 2>/dev/null; then
      echo "FAIL: /tmp unexpectedly writable"
      exit 1
    else
      echo "PASS: /tmp cannot be written without a writable mount"
    fi
  '
```

Ở bước này chủ ý dùng image Alpine mặc định (không dùng `--user`) để loại bớt lý do UID non-root; ngay cả root trong container cũng không thể ghi qua mount rootfs RO bằng thao tác file thông thường. **Đây không phải mẫu triển khai app production**: trong production phải giảm đặc quyền, dùng non-root/capabilities/LSM, không chỉ RO flag.

Kỳ vọng: `PASS`. Nếu không, kiểm tra Docker version, image và lệnh; không coi một thao tác `touch` thất bại do path không tồn tại là bằng chứng đủ, hãy xem `ls -ld /tmp` và mount flags ở bước sau.

### 10.2. Positive test: tmpfs chỉ cho `/tmp`

```bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  alpine:3.23 \
  sh -ec '
    id
    printf "TEMP_OK\n" > /tmp/check.txt
    cat /tmp/check.txt
    grep " /tmp " /proc/self/mountinfo || true
  '
```

Kỳ vọng có `TEMP_OK`, tiến trình UID 10001 và dòng mount `/tmp` riêng. Nếu test thất bại vì daemon/rootless/OS semantics hoặc flags tmpfs khác, ghi nhận môi trường, không bật `--privileged` hay mở quyền host để “sửa”.

### 10.3. Đối chiếu cấu hình Docker qua inspect mà không chạy workload

```bash
# Chỉ chạy nếu tên này chưa thuộc container của người khác.
docker create \
  --name rofs-lab-inspect \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  alpine:3.23 sleep 30

docker inspect rofs-lab-inspect \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} Tmpfs={{json .HostConfig.Tmpfs}}'

docker rm rofs-lab-inspect
```

Kỳ vọng `ReadonlyRootfs=true` và có mount tmpfs. `docker create` không start process; kiểm cấu hình không thay thế test runtime ở bước 10.2.

### 10.4. Tiêu chí hoàn thành

| Bước | Kết quả PASS | Ý nghĩa |
|---|---|---|
| Không có tmpfs | Không tạo được file dưới `/tmp` trên rootfs RO | Rootfs ngăn ghi |
| Có tmpfs | Ghi và đọc file tạm thành công | Writable exception có scope hẹp |
| Non-root | `id` hiển thị UID/GID 10001 | Tách quyền Linux khỏi RO flag |
| Runtime mount | Có mount riêng ở `/tmp` | Không đoán từ image contents |
| Cleanup | Container của lab được xóa | Không bỏ lại container cấu hình thử |

## 11. Thực hành B — Kubernetes negative test với rootfs chỉ đọc

**Mục tiêu:** trước khi cấp `emptyDir`, chứng minh một Pod **không thể ghi vào `/tmp` của image rootfs**, đồng thời không làm thay đổi Pod/namespace khác.

**Điều kiện:** cluster kind hoặc Kubernetes lab riêng có CNI/runtime hỗ trợ Pod securityContext, quyền tạo namespace/Pod. Nếu cluster có policy riêng cấm image tag hoặc đòi digest/signer, hãy sử dụng image đã được tổ chức phê duyệt; **không tắt policy**.

### 11.1. Tạo namespace kiểm thử

```bash
kubectl create namespace rofs-lab
kubectl label namespace rofs-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  --overwrite
```

Chỉ thực hiện trong cluster lab do bạn sở hữu. Nếu namespace đã có, **không ghi đè** nhãn của người khác; chọn tên namespace lab khác và sửa lại toàn bộ lệnh/manifest. Ở production, cần đánh giá pin phiên bản Pod Security Standards được kiểm thử thay vì luôn dùng `latest`.

### 11.2. Pod negative test không mount `/tmp`

Lưu thành `pod-rofs-negative.yaml` trong thư mục lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rofs-negative
  namespace: rofs-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Check /tmp permissions:"
          ls -ld /tmp
          echo "Try write /tmp/negative.txt:"
          if touch /tmp/negative.txt; then
            echo "FAIL: rootfs /tmp unexpectedly writable"
            exit 1
          else
            echo "PASS: write to rootfs /tmp denied"
          fi
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 100m
          memory: 32Mi
```

Thực hiện dry-run trước rồi mới apply trên cluster lab:

```bash
kubectl apply --dry-run=server -f pod-rofs-negative.yaml
kubectl apply -f pod-rofs-negative.yaml

kubectl -n rofs-lab get pod rofs-negative -o wide
kubectl -n rofs-lab logs pod/rofs-negative -c test
```

**Kỳ vọng trong log:** thông điệp lỗi `Read-only file system` khi cố ghi `/tmp/negative.txt`, sau đó in `PASS`. Vì container chủ động trả exit code 0 sau một **thất bại được kỳ vọng**, Pod có thể ở trạng thái `Succeeded` chứ không phải `Ready`.

Nếu log cho thấy `Permission denied` hoặc `No such file or directory`, phân biệt nguyên nhân: quyền/file layout có thể khác, không vội kết luận rootfs RO đã được chứng minh. Nếu image không có `/tmp`, chọn image lab hợp lệ có path temp chuẩn, hoặc kiểm tra mount table bổ sung.

### 11.3. Cleanup

```bash
kubectl -n rofs-lab delete pod rofs-negative --ignore-not-found
```

Không xóa namespace ngay nếu còn các bước thực hành tiếp theo.

## 12. Thực hành C — Kubernetes emptyDir cho `/tmp` và `/run/app`

**Mục tiêu:** trên **cùng Pod** chứng minh rootfs vẫn RO nhưng ứng dụng UID 10001 ghi được vào đúng hai volume tạm; quan sát emptyDir disk-backed và memory-backed.

### 12.1. Manifest positive test

Lưu thành `pod-rofs-positive.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rofs-positive
  namespace: rofs-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          id
          printf 'TEMP_OK\n' > /tmp/check.txt
          printf '%s\n' "$$" > /run/app/worker.pid
          cat /tmp/check.txt
          cat /run/app/worker.pid
          echo 'READY_FOR_INSPECTION'
          exec sleep 3600
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
        - name: runtime-files
          mountPath: /run/app
          readOnly: false
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
    - name: runtime-files
      emptyDir:
        medium: Memory
        sizeLimit: 8Mi
```

Lưu ý: `fsGroup` hỗ trợ group ownership/permissions cho emptyDir theo node setup. Nếu permissions không đạt, kiểm tra `id`, `stat` và mount mode; không chuyển app sang root hoặc `chmod 777`. Tùy cluster có policy riêng về image signature, chọn artifact phù hợp thay vì nới policy.

### 12.2. Apply và quan sát

```bash
kubectl apply --dry-run=server -f pod-rofs-positive.yaml
kubectl apply -f pod-rofs-positive.yaml

kubectl -n rofs-lab wait \
  --for=condition=Ready pod/rofs-positive --timeout=120s

kubectl -n rofs-lab logs pod/rofs-positive -c app
```

Kỳ vọng có `TEMP_OK` và `READY_FOR_INSPECTION`. Nếu Pod không Ready, xem Events và logs trước khi quy nguyên nhân cho readOnlyRootFilesystem:

```bash
kubectl -n rofs-lab describe pod rofs-positive
kubectl -n rofs-lab get events --sort-by=.lastTimestamp
```

### 12.3. Kiểm tra UID/GID, quyền thư mục và mount

```bash
kubectl -n rofs-lab exec rofs-positive -c app -- \
  sh -c '
    id
    ls -ld /tmp /run/app
    cat /tmp/check.txt
    cat /run/app/worker.pid
    grep -E " /tmp | /run/app " /proc/self/mountinfo
  '
```

Thêm bước kiểm tra rootfs mà không tạo file thật:

```bash
kubectl -n rofs-lab get pod rofs-positive -o json | jq '
  .spec.containers[]
  | {name, readOnlyRootFilesystem: .securityContext.readOnlyRootFilesystem,
     volumeMounts}
'
```

**Kết luận đúng:** PodSpec yêu cầu rootfs RO, `/tmp` là disk-backed emptyDir RW, `/run/app` là memory-backed emptyDir RW; ứng dụng có thể ghi vào hai path đó. Để **đo enforcement** rootfs ngoài `/tmp`, dựa thêm negative test bước 11 hoặc đọc mount flags thật; không lấy một `touch` ở root directory do UID non-root làm bằng chứng duy nhất vì nó cũng có thể lỗi do mode file.

### 12.4. Giám sát tiêu thụ tài nguyên

```bash
kubectl -n rofs-lab describe pod rofs-positive
kubectl -n rofs-lab exec rofs-positive -- \
  sh -c 'df -h /tmp /run/app; du -sh /tmp /run/app'
```

Nếu cluster có metrics-server và RBAC tương ứng:

```bash
kubectl -n rofs-lab top pod rofs-positive
```

**Không kết luận memory volume miễn phí**: `/run/app` tmpfs tính vào bộ nhớ và có thể ảnh hưởng memory limits/OOM. Với `/tmp` disk-backed, cần quan sát local ephemeral-storage consumption trên node trong môi trường thật; `df -h` trong Pod không phải thay thế monitoring/kubelet eviction diagnostics.

### 12.5. Dọn Lab C

```bash
kubectl -n rofs-lab delete pod rofs-positive --ignore-not-found
```

Sau khi Pod bị loại bỏ, hai emptyDir của Pod cũng được dọn theo lifecycle. Không dùng chúng để lưu tài liệu cần bền.

### 12.6. Ma trận PASS

| Kiểm tra | Kết quả mong đợi |
|---|---|
| PSA Restricted dry-run | Manifest được duyệt theo policy lab |
| UID/GID | UID/GID 10001, không root |
| Rootfs securityContext | `readOnlyRootFilesystem: true` |
| `/tmp` volume | Disk-backed emptyDir RW, ghi được `check.txt` |
| `/run/app` volume | Memory-backed emptyDir RW, ghi được PID giả |
| Negative test | Khi thiếu mount /tmp, ghi vào rootfs /tmp bị từ chối |
| Giới hạn tài nguyên | `sizeLimit` và requests/limits được ghi nhận |
| Cleanup | Pod lab được xóa, không dùng production namespace |

## 13. Thực hành D — emptyDir chia sẻ giữa init container và app

**Mục tiêu:** hiểu đặc điểm **cùng một volume trong Pod có thể ghi bởi init container và đọc bởi app**, nhưng read-only mount của app không ngăn init container đã ghi trước đó. Bài này không dùng hostPath hay secrets thật.

### 13.1. Manifest một producer và một consumer

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rofs-shared-volume
  namespace: rofs-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: producer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'FROM_INIT\n' > /shared/from-init.txt
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
      volumeMounts:
        - name: shared-data
          mountPath: /shared
          readOnly: false
  containers:
    - name: consumer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          cat /shared/from-init.txt
          if touch /shared/should-not-exist; then
            echo 'FAIL: consumer wrote into its RO mount'
            exit 1
          else
            echo 'PASS: consumer mount is RO'
          fi
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
      volumeMounts:
        - name: shared-data
          mountPath: /shared
          readOnly: true
  volumes:
    - name: shared-data
      emptyDir:
        sizeLimit: 4Mi
```

### 13.2. Chạy trong cluster lab

Lưu thành `pod-rofs-shared.yaml` rồi:

```bash
kubectl apply --dry-run=server -f pod-rofs-shared.yaml
kubectl apply -f pod-rofs-shared.yaml

kubectl -n rofs-lab get pod rofs-shared-volume
kubectl -n rofs-lab logs rofs-shared-volume -c producer
kubectl -n rofs-lab logs rofs-shared-volume -c consumer
```

Kỳ vọng consumer in `FROM_INIT` và `PASS: consumer mount is RO`. Pod với `restartPolicy: Never` có thể thành `Succeeded`. Nếu init gặp permission issues, kiểm tra UID/GID/volume ownership, không đổi readOnlyRootFilesystem thành false để qua bài.

### 13.3. Ngộ nhận cần loại bỏ

1. **Read-only consumer không chứng minh dữ liệu nguồn bất biến.** Producer/init container trước đó có quyền ghi; với sidecar cùng lúc và mount RW, file còn có thể thay đổi.
2. **Rootfs RO cho cả hai container không chặn tạo file trong volume producer RW.**
3. **EmptyDir không duy trì dữ liệu sang Pod mới.** Nếu consumer cần file từ một Pod khác, dùng storage/API bền vững.
4. **Nguồn dữ liệu producer có thể không đáng tin.** Phải xác minh checksum/signature hoặc format nếu app sử dụng để thực thi/làm config.

Cleanup:

```bash
kubectl -n rofs-lab delete pod rofs-shared-volume --ignore-not-found

# Chỉ xóa namespace nếu chính bạn vừa tạo, không có người dùng khác.
# kubectl delete namespace rofs-lab
```

## 14. Kiểm tra cấu hình và runtime trên Pod đang chạy

### 14.1. Kiểm tra toàn bộ container securityContext

Lệnh chỉ đọc (cần `jq`):

```bash
ns="app-lab"

kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
      + ($p.spec.ephemeralContainers // [])
    )[] as $c
  | [
      $p.metadata.name,
      $c.name,
      (if ($c.securityContext // {}) | has("readOnlyRootFilesystem")
       then ($c.securityContext.readOnlyRootFilesystem | tostring)
       else "UNSET" end),
      ([($c.volumeMounts // [])[]?
        | (.name + ":" + .mountPath + ":" +
           (if has("readOnly") then (.readOnly | tostring)
            else "UNSET" end))] | join(","))
    ]
  | @tsv
'
```

Dùng `has("readOnlyRootFilesystem")` để phân biệt **false** với **unset**; biểu thức `false // "UNSET"` trong jq sẽ làm mất thông tin do `//` thay cả giá trị false.

Bảng xuất cần được review theo Pod và **từng container**. Đừng kết luận `UNSET` giống hệt `false` nếu admission mutation hoặc runtime policy có thể áp một setting khác; nhưng với tiêu chuẩn tổ chức yêu cầu field explicit true, `UNSET` sẽ phải được review/fail gate.

### 14.2. Kiểm tra volume type và backing

```bash
kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | [
      $p.metadata.name,
      .name,
      (if has("emptyDir") then "emptyDir"
       elif has("persistentVolumeClaim") then "PVC"
       elif has("hostPath") then "hostPath"
       elif has("secret") then "secret"
       elif has("configMap") then "configMap"
       else "other" end),
      (.emptyDir.medium // "node-default"),
      (.emptyDir.sizeLimit // "-")
    ]
  | @tsv
'
```

**Lưu ý:** với volume không phải emptyDir, cột `medium/sizeLimit` chỉ là placeholder. Với memory-backed emptyDir, `medium: Memory` mới là dữ kiện quan trọng cho đánh giá memory OOM; với disk-backed, cần ephemeral-storage monitoring.

### 14.3. Quan sát mount table của đúng process

Trong container lab có `sh`:

```bash
kubectl -n "$ns" exec <pod-name> -c <container-name> -- \
  sh -c 'id; cat /proc/self/mountinfo'
```

Các tên `<pod-name>` và `<container-name>` là placeholder — thay bằng đối tượng thật được phép. Output có thể dài, nên lọc theo mount path khi phân tích; `mountinfo` của shell debug có thể khác chi tiết namespace của process khác, vì vậy nếu cần audit ứng dụng, xác định đúng process/mount namespace.

### 14.4. Chứng minh read-only bằng **negative test có kiểm soát**

Một negative test đáng tin phải thỏa:

- **Path được phép thử**: directory lab/ephemeral, không phải secret hoặc file hệ thống production.
- **Kiểm soát trường hợp đối chứng**: biết path cùng mode có thể ghi khi được mount RW.
- **Phân biệt errno**: lỗi RO mount khác lỗi POSIX permission, path không tồn tại hoặc SELinux denial.
- **Không tạo dữ liệu ngoài ý định**: test `touch` phải chỉ thử file giả; dọn theo lifecycle.
- **Kiểm tra từ phía khác** nếu dùng hostPath/PVC: xác minh không sửa dữ liệu host.
- **Ghi kết quả thực**: Pod UID, imageID, securityContext, mount path, exit code/log, node và thời điểm.

Thao tác `touch /etc/test` bằng UID 10001 thất bại **chưa chứng minh** rootfs RO, vì nó cũng thất bại trên rootfs RW nếu directory `/etc` không cho user đó ghi. Bài lab B kiểm tra `/tmp` vốn thường cho user thường ghi khi rootfs RW, qua đó kiểm tra mạnh hơn.

## 15. Giám sát temp volumes, eviction và lỗi vận hành

### 15.1. Các chỉ số cần có

| Tín hiệu | Nguồn gợi ý | Diễn giải |
|---|---|---|
| `Read-only file system` | Container logs/startup errors | App cố ghi rootfs, thiếu mount được duyệt |
| `Permission denied` | App logs, UID/mode, LSM audit | Mount RW nhưng process không đủ quyền hoặc bị policy |
| Volume tmpfs sử dụng nhanh | Metrics/`df`/memory usage | Nguy cơ OOM, tmpfs size limit |
| Disk-backed emptyDir tăng | Kubelet/node ephemeral-storage metrics | Nguy cơ eviction, ảnh hưởng Pod khác |
| `Evicted`/node disk pressure | Pod Events, Node Conditions | Node storage/quotas; điều tra logs, cache và image GC |
| `OOMKilled` | Pod containerStatuses, node memory | Runtime memory consumption, kể cả tmpfs |
| Sidecar ghi vào shared emptyDir | Volume mounts, process monitoring | Trust boundary bị mở, dữ liệu app có thể bị sửa |
| File tạm có secret | DLP/secrets scan, app logs/forensics | Rò dữ liệu, cần giảm retention/ACL |
| Mount rootfs đổi về RW | PodSpec diff, admission audit | Policy drift hoặc exception sai |

Không coi absence of alerts là bằng chứng không có writable path. Một app có thể vẫn tạo file bình thường trên volume RW và không phát lỗi. Cần review định kỳ PodSpec, runtime mount table và negative tests.

### 15.2. Khi Pod bị eviction do local ephemeral-storage

Quy trình ưu tiên:

1. Xem `kubectl describe pod` và Node Conditions để xác định eviction reason.
2. Xác định disk-backed emptyDir, logs, writable layer, image cache và filesystem layout.
3. Đối chiếu `resources.requests/limits.ephemeral-storage`, `emptyDir.sizeLimit` và workload thực tế.
4. Giảm/cache-evict dữ liệu ở **ứng dụng hoặc storage lifecycle**, không tăng limit vô hạn.
5. Điều chỉnh node capacity, quotas, alerts và scheduling theo Platform/SRE.
6. Test workload dưới tải ở staging và tính tác động tới Pod khác.
7. Không xóa thủ công thư mục kubelet/CRI snapshot hay log production để “giải phóng nhanh” khi chưa có runbook.

### 15.3. Khi tmpfs gây OOM

- Xem `status.containerStatuses[].lastState.terminated.reason` và memory metrics.
- So kích thước tmpfs, dữ liệu ghi và memory limit của container.
- Chuyển dữ liệu không nhạy cảm/lớn sang disk-backed emptyDir nếu hợp lý, hoặc tăng tài nguyên có kiểm soát sau sizing.
- Điều chỉnh streaming/thư viện để giảm peak memory; không nhất thiết mọi file cần nằm trong RAM.
- Không giả định `emptyDir.sizeLimit` làm phát sinh memory reservation hoặc memory limit tự động.

### 15.4. Logging nên đi đâu?

Ứng dụng container thường nên ghi stdout/stderr để runtime/kubelet/log agent thu thập. Ghi log tạm trên `/tmp` rồi mất khi Pod bị xóa có thể gây mất bằng chứng sự cố. Nếu bắt buộc log file:

- Dùng đường dẫn volume riêng, có rotation, quota và retention.
- Thu thập log tới hệ thống được bảo vệ theo cách ít quyền.
- Không mount toàn bộ `/var/log` của host hoặc runtime socket chỉ để app có chỗ ghi log.
- Tránh ghi token/private key/PII vào log hoặc temp; redaction không chữa được file secret đã được tạo.

## 16. Policy-as-code: bắt buộc rootfs RO nhưng không tạo đường vòng nguy hiểm

### 16.1. Vì sao cần chính sách bổ sung?

**Pod Security Standards mức Restricted không bắt buộc mọi container phải đặt `readOnlyRootFilesystem: true`.** Để áp tiêu chuẩn riêng của doanh nghiệp, nhóm Platform/Security cần một policy engine/admission hoặc CI validation bổ sung. Không suy “namespace đã bật Restricted” nghĩa toàn bộ rootfs đã RO.

Policy phải kiểm:

- `containers`, `initContainers` và `ephemeralContainers` theo khả năng API/policy engine.
- Pod trực tiếp và Pod templates trong Deployment, StatefulSet, DaemonSet, Job, CronJob.
- Field RO ở **container.securityContext**, không phải một trường tự thêm vào Pod-level securityContext.
- Từng mount RW: source, destination, volume type, kích thước và mức tin cậy của consumer.
- Quyền của service account, privileged, hostPath và runtime socket để tránh “bật RO rồi mở volume nguy hiểm”.
- Ngoại lệ có owner, lý do, thời hạn, compensating controls và negative tests.

### 16.2. Pseudocode chính sách

```yaml
# POLICY PSEUDOCODE — không phải manifest Kyverno/Gatekeeper chạy được.
workloadFilesystemPolicy:
  appliesTo: [Pod, Deployment, StatefulSet, DaemonSet, Job, CronJob]
  allContainers:
    require:
      readOnlyRootFilesystem: true
      allowPrivilegeEscalation: false
      capabilitiesDrop: [ALL]
  writableMounts:
    allowed:
      - {type: emptyDir, path: /tmp, bounded: true}
      - {type: emptyDir, path: /run/app, bounded: true}
      - {type: approvedPVC, path: /data/output, reviewed: true}
    forbidden:
      - unapprovedHostPath
      - containerRuntimeSocket
      - hostRootFilesystem
  exceptions:
    require: [owner, approval, reason, expiry, compensatingControls]
  enforcement:
    - CIValidation
    - AdmissionDeny
    - RuntimeAudit
```

Đây là mô tả logic, **không phải resource Kubernetes có thể apply**. Khi triển khai phải dùng schema của engine được hỗ trợ và test với phiên bản cluster thực tế. CI gate kiểm trước release, admission deny kiểm khi tạo Pod, runtime verification kiểm **hiệu lực trên node**.

### 16.3. Negative tests cho policy

| Manifest/tình huống | Kỳ vọng khi policy rootfs RO enforce |
|---|---|
| App RO, emptyDir hạn mức ở `/tmp` | Cho phép nếu đáp ứng các điều kiện khác |
| App thiếu field readOnlyRootFilesystem | Từ chối nếu tổ chức yêu cầu explicit true |
| App đặt `readOnlyRootFilesystem: false` | Từ chối nếu không có ngoại lệ được duyệt |
| App RO nhưng sidecar RW | Từ chối hoặc yêu cầu ngoại lệ riêng |
| Init container RW rootfs trái baseline | Từ chối hoặc review nhu cầu cụ thể |
| HostPath tới node root hoặc runtime socket | Từ chối theo chính sách hostPath/socket riêng |
| PVC RW với mục đích bền vững đã review | Cho phép theo scope và IAM/storage controls |
| EmptyDir memory quá lớn so với memory budget | Từ chối hoặc cảnh báo theo resource policy |
| Exception hết hạn hoặc sai ServiceAccount | Từ chối, cảnh báo và yêu cầu review lại |

Với ứng dụng legacy chưa chuyển RO được, lập kế hoạch inventory write paths và sửa image/startup. **Không chuyển toàn namespace production sang `warn` để né một Pod lỗi.**

## 17. Tình huống thực tế — PDF renderer báo lỗi khi bật RO

Một service `pdf-preview` chạy UID 10001 với rootfs RO, emptyDir disk-backed ở `/tmp` (128Mi), tmpfs ở `/run/app` (16Mi), memory limit 256Mi và ephemeral-storage limit 256Mi. Khi tải tăng, một số request thất bại.

| Triệu chứng | Nguyên nhân cần kiểm | Hướng xử lý |
|---|---|---|
| `Read-only file system: /var/cache/fontconfig` | Cache font không có mount riêng | Chuyển cache sang path được cấp volume |
| `Permission denied: /tmp/report.pdf` | Ownership/group/ACL của volume | Kiểm `id`, `stat`, `fsGroup` và mount flags |
| `No space left on device` | emptyDir.sizeLimit, node disk/inodes hoặc quota | Kiểm dung lượng, giảm file và concurrency |
| `OOMKilled` | JVM/Chromium dùng memory, tmpfs tăng | Giám sát memory, giới hạn temp/concurrency |
| File vẫn còn sau container restart | EmptyDir thuộc Pod | Cleanup tránh đọc nhầm file của request cũ |
| File mất sau Pod rollout | Pod mới không giữ emptyDir cũ | Không dùng emptyDir để lưu dữ liệu cần bền |
| File bị sửa từ sidecar | Cùng volume RW và không tách trust | Tách volume/permissions, kiểm cache integrity |

**Hướng khắc phục:** thu log/Events, phân loại lỗi, lập danh sách thư mục app ghi, chọn volume phù hợp, giảm parallelism/size, kiểm lại rootfs RO và các resource limits. Đừng giải quyết bằng cách cấp privileged hoặc sửa toàn bộ rootfs RW.

## 18. Incident tabletop — Tệp nguy hiểm xuất hiện trong thư mục tạm

**Bối cảnh giả định:** một Pod có rootfs RO nhưng app và sidecar cùng mount `emptyDir` RW tại `/tmp`. Sidecar nhận input bên ngoài và tạo temp file theo tên có thể đoán được. Runtime monitor thấy một file thực thi lạ trong `/tmp`. Chưa có bằng chứng nó đã được thực thi hoặc credential bị lộ.

### 18.1. Phân loại trước khi hành động

1. **Rootfs RO không chặn file xuất hiện trong emptyDir RW**; cần xác định process nào đã ghi và Pod nào sở hữu volume.
2. Có file chứa secret/PII, script, config hoặc dữ liệu cần cho forensics không?
3. Process ứng dụng có thực thi code, tải plugin hoặc đọc config từ `/tmp` không?
4. Có API/network/credential activity bất thường tương ứng timestamp không?
5. Đã có evidence compromise hay mới là suspicious file creation?
6. Nếu xóa Pod, **emptyDir bị dọn**, có thể mất bằng chứng. Cần lưu an toàn theo runbook trước khi cleanup.

### 18.2. Runbook gợi ý

| Giai đoạn | Việc cần làm |
|---|---|
| Triage | Ghi Pod UID, image digest, node, init/sidecar specs, thời điểm và file metadata |
| Containment | Cô lập luồng input/Pod có kiểm soát; hạn chế ghi thêm và bảo vệ dữ liệu |
| Evidence | Lưu hash, logs, mount flags, file metadata và process/network events ở kho hạn quyền |
| Scope | Đối chiếu file lạ với exec, IAM access, DNS/egress, logs và secret exposure |
| Remediation | Dùng temp-file API an toàn, tách volume giữa trust zones, giảm quyền runtime |
| Release | Build/test/scan/ký image mới; deploy theo digest và kiểm Pod imageID |
| Validation | Chạy negative test RO, positive test volume và test chống cross-container tampering |
| Follow-up | Cập nhật detection, TTL, memory/disk quotas và incident runbook |

Không chạy `rm -rf /tmp` trên host, không restart cả cluster để “dọn” file tạm và không kết luận RCE từ riêng một file chưa biết nguồn gốc.

## 19. Checklist trước khi production

### 19.1. Quyền và filesystem

- [ ] Đã khai báo `readOnlyRootFilesystem: true` đúng cấp cho mỗi app/sidecar/init container phù hợp.
- [ ] Pod Security Restricted được phân biệt với chính sách rootfs RO riêng của tổ chức.
- [ ] Có negative tests cho container thiếu/false RO flag và cho hostPath/socket.
- [ ] UID/GID non-root, `allowPrivilegeEscalation: false`, capability drop, seccomp/LSM được review.
- [ ] Không dùng `privileged` hoặc root init container làm đường tắt để sửa lỗi permission.
- [ ] Đã kiểm readOnlyRootFilesystem cùng volumeMount flags tại runtime, không chỉ YAML.
- [ ] Không mount host `/tmp`/`/run` hoặc runtime socket cho mục đích temporary storage.
- [ ] File temp dùng tên an toàn, mode/`umask` hẹp; không thực thi nội dung từ temp không tin cậy.

### 19.2. Write paths và dữ liệu

- [ ] Đã lập inventory `/tmp`, `/var/tmp`, `/run`, cache, logs và `$HOME`.
- [ ] Chỉ mount writable volume vào đúng path được phê duyệt.
- [ ] Nếu nhiều container cùng dùng volume, quyền từng consumer/producer được đánh giá.
- [ ] Temporary và persistent data được phân biệt; output cần bền dùng PVC/object storage.
- [ ] Disk-backed emptyDir có sizeLimit, ephemeral-storage sizing và node disk/inode monitoring.
- [ ] Memory-backed emptyDir có sizeLimit/memory budget; biết nguy cơ OOM và ảnh hưởng cgroup.
- [ ] Không cho file chứa token/private key/PII tồn tại lâu hơn nhu cầu.
- [ ] App biết tạo lại temp sau Pod replacement, không giả định emptyDir là durable.
- [ ] Có temp cleanup, rate limiting, upload size limit và concurrency controls.
- [ ] Logs/forensics không phụ thuộc vào temp file dễ mất khi Pod bị xóa.

### 19.3. DevSecOps và vận hành

- [ ] Image từ nguồn tin cậy, có scan/SBOM và chữ ký/provenance theo release policy.
- [ ] Có admission/CI gate cho RO baseline và exception có owner/expiry.
- [ ] Kubelet/CRI/kernel/CSI/node resource metrics được Platform theo dõi.
- [ ] Monitoring phát hiện RO error, permission error, OOM, eviction và policy drift.
- [ ] CNI/NetworkPolicy, ServiceAccount RBAC/IAM và secrets có kiểm soát riêng.
- [ ] Có load tests trên staging, cân đối memory/ephemeral-storage trong node pool thật.
- [ ] Có runbook cô lập và bảo tồn evidence trước khi xóa Pod nghi ngờ xâm nhập.
- [ ] Có kiểm tra lại sau rollout, không chỉ chạy `kubectl apply` là coi PASS.

## 20. Những hiểu lầm phổ biến

**“readOnlyRootFilesystem cấm toàn bộ filesystem trong Pod ghi.”** Không. Mount riêng như emptyDir/PVC có quyền độc lập.

**“Restricted yêu cầu readOnlyRootFilesystem.”** Không phải requirement mặc định; cần policy bổ sung nếu tổ chức đặt chuẩn đó.

**“/tmp trong image đã là mode 1777 nên RO rootfs vẫn ghi được.”** Sai. Mount RO có thể từ chối bất kể mode.

**“Non-root không ghi được /tmp thì phải chuyển thành root.”** Không. Kiểm ownership, fsGroup, ACL và mount flags.

**“fsGroup bảo đảm tự chown mọi hostPath/CSI.”** Không. Phụ thuộc volume/driver và cơ chế permission.

**“emptyDir bị xóa khi một container restart.”** Không nhất thiết; emptyDir gắn với Pod, không phải một lần chạy process.

**“emptyDir giữ dữ liệu sau Pod bị xóa và tạo Pod khác.”** Không. Dùng PVC/object storage cho độ bền.

**“tmpfs không tính vào memory và không gây OOM.”** Sai. Memory-backed emptyDir tiêu thụ memory.

**“sizeLimit không bao giờ cho phép node bị disk pressure.”** Sai. Node còn logs, writable layers, inodes và giới hạn giám sát.

**“Rootfs RO ngăn chạy mã độc từ /tmp.”** Không tự động; cần hạn chế code loading/exec và kiểm soát app.

**“tmpfs là secret store an toàn tuyệt đối.”** Không. Cần kiểm quyền, swap/dump theo nền tảng, retention và truy cập giữa container.

**“Chỉ cần main container có rootfs RO.”** Không. Init/sidecar/ephemeral containers và shared volumes cũng phải được review.

**“Gặp Read-only file system thì tắt flag cho chạy.”** Không. Tìm đúng write path, cung cấp volume hẹp hoặc sửa app.

## 21. Câu hỏi ôn tập và đáp án

1. `readOnlyRootFilesystem` nằm dưới securityContext cấp nào?  
   **Đáp án:** Cấp container (kể cả init/ephemeral), không phải thuộc tính Pod securityContext chung.
2. Volume mount RW có bị RO rootfs tự chuyển thành RO không?  
   **Không.**
3. Tại sao mode 1777 của `/tmp` chưa đủ khi rootfs RO?  
   **Vì mount RO từ chối ghi.**
4. EmptyDir còn sau container restart trong cùng Pod không?  
   **Thường có**, nếu Pod chưa bị loại bỏ.
5. EmptyDir còn sau Pod recreation không?  
   **Không.**
6. EmptyDir Memory tiêu thụ tài nguyên nào?  
   **Memory**, có thể dẫn tới OOM.
7. EmptyDir disk-backed tiêu thụ gì?  
   **Local ephemeral-storage**, disk và inodes.
8. Vì sao `touch /etc/test` bằng UID10001 thất bại chưa chứng minh RO?  
   **Vì permission trên /etc vốn có thể cấm ghi khi rootfs RW.**
9. Khi nào dùng PVC thay emptyDir?  
   **Khi dữ liệu cần bền/restore hoặc chia sẻ giữa Pod.**
10. Vì sao sidecar cùng emptyDir RW có thể nguy hiểm?  
   **Vì nó có thể sửa dữ liệu app đọc.**
11. Cách tạo temp file an toàn hơn tên cố định?  
   **Dùng mktemp/API chuẩn và permission hẹp.**
12. PSA Restricted có bắt buộc RO rootfs không?  
   **Không.**
13. Vì sao fsGroup không chữa mọi quyền volume?  
   **Phụ thuộc driver/loại volume và node.**
14. Lỗi `Permission denied` khác `Read-only file system` như thế nào?  
   **POSIX/ACL/LSM vs mount RO**; xác minh mount flags và identity.
15. Rootfs RO có thay NetworkPolicy/secret/IAM không?  
   **Không.**
16. Khi Chromium muốn ghi cache, nên làm gì?  
   **Chuyển cache sang volume tạm phù hợp, giữ RO rootfs.**
17. Tại sao không dùng hostPath node `/tmp`?  
   **Nó mở quyền lên dữ liệu node ngoài phạm vi Pod.**
18. Một container có thể ghi vào temp dù rootfs RO không?  
   **Có**, qua mount RW được cấp đúng path.
19. Khi incident cần giữ file trong emptyDir, vì sao không xóa Pod ngay?  
   **Vì xóa Pod sẽ làm mất emptyDir/evidence.**
20. Điều gì cần để kết luận deployment bảo mật?  
   **Artifact, Pod policy, runtime, volume, resource, IAM, network, monitoring và negative tests đều PASS.**

## 22. Tài liệu tham khảo

- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — RO rootfs, UID/GID, fsGroup, capabilities.
- [Kubernetes — emptyDir Volumes](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir) — Vòng đời Pod, memory medium, sizeLimit.
- [Kubernetes — Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — Requests/limits và measurement.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — Memory, CPU, storage và OOM.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline và Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce, audit, warn.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Restart container và recreate Pod.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — stdout/stderr và runtime logs.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — Dữ liệu bền vững, PVC và CSI.
- [Docker — Run Reference](https://docs.docker.com/reference/cli/docker/container/run/) — `--read-only` và `--tmpfs`.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/) — Tùy chọn và giới hạn tmpfs.
- [Docker Compose — Services](https://docs.docker.com/reference/compose-file/services/#read_only) — `read_only` trong Compose.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.

**Ghi nhớ:** Đặt root filesystem container **chỉ đọc** để hạn chế sửa file từ image, sau đó cấp **writable temporary volume nhỏ, đúng đường dẫn, đúng quyền và vòng đời**. Sử dụng `emptyDir` disk-backed hoặc `medium: Memory` theo nhu cầu, kiểm quota/memory, xác minh **negative test trên rootfs** và **positive test trên temp mount**. Đừng nhầm RO rootfs với bảo vệ mọi volume, secrets, network hay identity của Pod.
