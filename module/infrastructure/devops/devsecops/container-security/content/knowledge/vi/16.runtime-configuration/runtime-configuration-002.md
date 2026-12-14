# Root filesystem chỉ đọc và thư mục ghi cần thiết

> **Chương:** Cấu hình runtime  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Bảo mật container phải xuyên suốt từ thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry và xác thực image đến quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Một image đã được kiểm tra vẫn có thể bị thay đổi **trong lúc chạy** nếu tiến trình ghi được lên lớp filesystem của container. Cấu hình root filesystem chỉ đọc giúp thu hẹp bề mặt thay đổi, đồng thời phải cấp đúng những nơi ứng dụng **thực sự cần ghi**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cấu trúc các lớp image và lớp ghi của container, ý nghĩa của **read-only root filesystem**, và giới hạn của cơ chế này.
2. Dùng Docker `--read-only` và Kubernetes `securityContext.readOnlyRootFilesystem: true`; phân biệt filesystem gốc với `tmpfs`, `emptyDir`, PVC và các volume mount khác.
3. Kiểm kê đường ghi của ứng dụng (file tạm, cache, PID/socket, log, upload, dữ liệu bền vững), chọn nơi lưu có vòng đời/quota phù hợp và tránh mount ghi rộng.
4. Kết hợp root filesystem chỉ đọc với non-root UID, `allowPrivilegeEscalation: false`, drop capabilities, seccomp, giới hạn bộ nhớ/dung lượng và quyền truy cập volume.
5. Thực hành lab Docker và Kubernetes: quan sát lỗi `Read-only file system`, cấp một thư mục ghi tối thiểu, kiểm tra mount/UID/quota và xác minh Pod thực tế.
6. Xây checklist, quy trình chuyển đổi ứng dụng và các kiểm tra CI/admission để phát hiện cấu hình không đáp ứng yêu cầu.

**Giới hạn bài học:** Read-only root filesystem là một lớp **defense in depth** cho container Linux; nó **không** làm image an toàn tuyệt đối, không chặn kẻ tấn công đọc secrets, truy cập mạng, thực thi mã trong RAM hoặc sửa những volume vẫn được mount ghi. Không nhầm nó với tag bất biến trong registry hoặc việc pin image theo digest.

## 1. Vì sao nên làm root filesystem chỉ đọc?

Thông thường một container chạy trên image với các lớp gốc chỉ đọc nhưng được thêm **một lớp ghi ở trên cùng**. Tiến trình trong container có thể tạo/sửa/xóa file trong filesystem hợp nhất (trong phạm vi quyền Linux và cấu hình mount). Một lỗ hổng RCE có thể bị lợi dụng để ghi script, sửa cấu hình, cài tool, cấy file thực thi hoặc làm hỏng nội dung runtime ở các đường ghi được.

Khi khóa root filesystem, phần filesystem gốc của container được mount **chỉ đọc**. Các thao tác cố ghi vào đường không có volume ghi riêng sẽ thất bại; ứng dụng phải chủ động sử dụng vùng ghi được cấp đúng nhu cầu.

~~~mermaid
flowchart TD
    IMG["Image đã build<br/>các layer chỉ đọc"] --> ROOT["Root filesystem runtime<br/>read-only"]
    ROOT --> APP["Tiến trình ứng dụng<br/>non-root"]
    APP --> E1["/etc /usr /app<br/>không sửa được"]
    APP --> TMP["/tmp<br/>tmpfs / emptyDir"]
    APP --> RUN["/run/app<br/>PID hoặc UNIX socket"]
    APP --> STATE["/data<br/>PVC chỉ khi cần dữ liệu bền vững"]
    APP --> LOG["stdout/stderr<br/>logging runtime"]
    TMP -. "Writable mount" .-> W["Chỉ cấp quyền ghi<br/>cho đường thật sự cần"]
    RUN -. "Writable mount" .-> W
    STATE -. "Writability cần kiểm soát" .-> W
~~~

**Tác dụng thực tế:**

- Làm khó hoặc ngăn **thay đổi file trên rootfs** sau khi image được phát hành; giúp môi trường chạy ít khác biệt so với image đã kiểm tra.
- Giảm một số cơ hội lưu file độc hại, ghi đè binary/config hoặc che dấu vết bằng sửa nội dung trên rootfs.
- Buộc nhóm phát triển tìm và phân loại đường ghi: cache, tệp tạm, state và secrets không còn bị lẫn trong lớp ghi của container.
- Tăng khả năng phát hiện cấu hình sai: một thao tác bất ngờ ghi vào `/usr` hoặc `/etc` thất bại thay vì âm thầm biến đổi artifact.

**Không bảo đảm:** Kẻ tấn công vẫn có thể thao tác với các volume writable, file descriptor đã mở, bộ nhớ tiến trình, API, network và credentials được cấp. Container có quyền cao (`privileged`, capabilities, host mounts) có những cách tấn công khác vượt ngoài phạm vi rootfs; vì vậy cần ràng buộc quyền song song.

## 2. Phân biệt các lớp filesystem và đối tượng lưu trữ

### 2.1. Image layer, writable layer và rootfs runtime

Trong mô hình image OCI, image chứa config và các layer nội dung; khi container khởi chạy, runtime phối hợp lớp image để tạo filesystem nhìn thấy tại `/`. Nếu không bật read-only, nhiều runtime có thêm lớp ghi riêng cho container. Hành động sửa file ở rootfs có thể dùng cơ chế copy-on-write, **không làm thay đổi image digest đã lưu trong registry**.

Vì vậy có hai khái niệm khác nhau:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Image digest** | Hash của manifest/index xác định artifact được pull | `repo/app@sha256:...` |
| **Writable container layer** | Phần ghi phát sinh trong container runtime bình thường | File ghi vào `/var/tmp` khi rootfs còn writable |
| **Read-only root filesystem** | Cấm thay đổi filesystem gốc của container trong phạm vi mount thực thi | Docker `--read-only` / Kubernetes `readOnlyRootFilesystem` |
| **Writable volume mount** | Vùng storage riêng gắn vào một mount path, có thể ghi dù rootfs chỉ đọc | `/tmp` tmpfs, `/work` emptyDir, `/data` PVC |
| **Readonly volume mount** | Volume được đưa vào container nhưng process chỉ đọc | ConfigMap/Secret/projected volume, hoặc `volumeMounts[].readOnly: true` |

**Thứ tự hiệu lực:** `readOnlyRootFilesystem: true` khóa rootfs, **không tự đặt mọi mount thành read-only**. Nếu mount một volume writable tại `/app`, nội dung tại đường đó vẫn có thể bị thay đổi; đồng thời mount có thể che khuất file vốn nằm trong image tại cùng đường.

### 2.2. Những filesystem đặc biệt

Các đường như `/proc`, `/sys`, `/dev` và một số mount do runtime quản lý có đặc tính riêng; không coi chúng là bản sao đơn giản của image rootfs. Việc rootfs chỉ đọc không tự đồng nghĩa mọi thao tác liên quan kernel đều bị từ chối. Hạn chế device access, mount propagation, privileged mode, Linux capabilities, seccomp và namespace vẫn quan trọng.

### 2.3. Docker và Kubernetes đặt cấu hình ở đâu?

- **Docker CLI:** `docker run --read-only` áp dụng cho container được tạo; có thể bổ sung các mount `--tmpfs` / `--mount` rõ ràng.
- **Docker Compose:** `services.<name>.read_only: true`, khai báo `tmpfs` và `volumes` có chủ đích.
- **Kubernetes:** `spec.containers[].securityContext.readOnlyRootFilesystem: true` áp dụng **cho từng container**, không phải một cờ chung được kế thừa từ Pod securityContext. Container chính, init container và sidecar cần được kiểm tra riêng.
- **Windows containers:** Hỗ trợ tùy runtime/OS và không thể mặc nhiên áp dụng toàn bộ ví dụ Linux. Lab bên dưới giả định Linux container runtime.

## 3. Kiểm kê đường ghi — bước phải làm trước khi khóa rootfs

Không nên bật `readOnlyRootFilesystem` rồi thêm `emptyDir` cho toàn bộ `/var` hoặc `/app` để sửa lỗi nhanh. Cách đó có thể tạo vùng writable rộng, che file image và làm mất ý nghĩa kiểm soát.

### 3.1. Bảng phân loại đường ghi phổ biến

| Nhu cầu | Đường dẫn thường gặp | Nơi lưu khuyến nghị | Vòng đời / rủi ro |
| --- | --- | --- | --- |
| File tạm của app | `/tmp`, `/var/tmp`, `TMPDIR` | tmpfs hoặc `emptyDir` có quota, quyền hạn phù hợp | Dữ liệu tạm; phải hạn size và chấp nhận mất khi Pod bị thay |
| PID file, UNIX socket | `/run`, `/var/run/app` | tmpfs/emptyDir chỉ ở đúng thư mục cần | Không lưu trạng thái kinh doanh; quyền socket phải chặt |
| Cache có thể tái tạo | `/var/cache/app`, `XDG_CACHE_HOME` | tmpfs hoặc emptyDir disk, tách khỏi binary/config | Giới hạn dung lượng, chống DoS khi cache phình |
| Bytecode/cache ngôn ngữ | `__pycache__`, package caches, temp compilation | Ưu tiên build sẵn hoặc tắt ghi; nếu bắt buộc thì chuyển cache đến thư mục riêng | Tránh ghi trong source/code rootfs |
| Log ứng dụng | `/var/log/app` | Ưu tiên **stdout/stderr** và thu thập qua runtime/agent | Log file writable có thể mất, đầy disk và bị sửa |
| Upload tạm / xử lý file | `/work/uploads` | Thư mục riêng có quota; validate dữ liệu, xóa sau xử lý | Input không tin cậy, nguy cơ ghi đầy hoặc bị lợi dụng |
| Dữ liệu cần tồn tại lâu dài | `/data`, `/var/lib/app` | PVC/CSI hoặc dịch vụ storage phù hợp | Backup, quyền, encryption, consistency và lifecycle riêng |
| Secrets/CA cấu hình | `/etc/secrets`, `/etc/ssl` | Secret/projected volume **read-only**; quản lý rotation | Tuyệt đối không cho app sửa secret tùy ý |
| Application code/config | `/app`, `/usr/local/bin`, `/etc/app` | Giữ trong image hoặc config read-only | Không dùng volume writable để sửa binary/code lúc chạy |

**Đọc/ghi phải tách riêng:** Một ứng dụng đọc chứng thư TLS ở `/etc/ssl/certs` không có nghĩa nó cần ghi vào đó. Nhiều thư viện thực ra chỉ ghi cache phiên làm việc ở `/tmp` hoặc `$HOME/.cache`.

### 3.2. Cách lập danh mục đường ghi

1. Đọc tài liệu ứng dụng/framework và xác định tệp được tạo khi **khởi động**, xử lý request, log/trace, rotate cert, chạy cron và khi xảy ra exception.
2. Kiểm thử trong môi trường sandbox với rootfs chỉ đọc, bắt lỗi có mã `EROFS` (read-only filesystem), `EACCES` (permissions), `ENOSPC` (hết dung lượng) và `ENOMEM`/OOM.
3. Phân biệt ghi **tạm** và ghi **bền vững**; xác định maximum size, retention, ai được đọc và dữ liệu có nhạy cảm không.
4. Nếu cần file tạm, cấu hình `TMPDIR` hoặc biến tương ứng của runtime, chỉ cấp mount đủ hẹp và thử chức năng.
5. Xem dependency/sidecar/init container có dùng cùng mount không; ứng dụng chính có thể không ghi nhưng agent/sidecar cần cache/socket.
6. Sau khi thay đổi, chạy integration test và thử các tình huống cao tải/đầy dung lượng; không kết luận chỉ dựa trên việc Pod chuyển sang `Running`.

### 3.3. Ví dụ các runtime phổ biến

| Runtime/phần mềm | Đường ghi dễ quên | Cách tiếp cận |
| --- | --- | --- |
| **Python** | `__pycache__`, `tempfile`, `$HOME/.cache` | Build sẵn dependencies, `PYTHONDONTWRITEBYTECODE=1`, `TMPDIR=/tmp`; chuyển cache sang mount riêng |
| **Java/JVM** | `java.io.tmpdir`, heap dump/crash logs, agent temp | `-Djava.io.tmpdir=/tmp`; chủ động thiết kế dump storage và quota; không bật dump lớn lên tmpfs nhỏ |
| **Node.js** | package-manager cache, transpilation cache, temp downloads | Đóng gói build artifacts sẵn; `XDG_CACHE_HOME` hoặc package-manager cache đến vùng ghi riêng |
| **Nginx** | PID file, proxy/temp/cache paths, file logs | Cấu hình PID/cache/temp ở `/run`/`/var/cache/nginx` có mount phù hợp; log ra stdout/stderr; non-root port |
| **Go binary tối giản** | OS temp, upload temp, application cache | Dùng `os.TempDir()` với `TMPDIR`, giới hạn scratch; không cần shell trong image |
| **Database** | WAL/data files, transaction logs, lock files | Dùng PVC/storage phù hợp với fsync/backup; **không** đặt dữ liệu chính vào tmpfs hoặc emptyDir mất khi Pod bị xóa |

## 4. Docker: bật rootfs chỉ đọc nhưng cấp quyền ghi tối thiểu

### 4.1. Cấu hình cơ bản

~~~bash
# Ví dụ trên Linux Docker Engine / Docker Desktop Linux containers:
docker run --rm --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777,size=16m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  busybox:1.36 sh -c '
    echo "ghi duoc /tmp" >/tmp/result.txt
    cat /tmp/result.txt
  '
~~~

**Ý nghĩa các lựa chọn:**

- `--read-only`: mount rootfs chỉ đọc; không cấp thêm volume writable nào ngoài các mount đã khai báo hoặc do runtime quản lý.
- `--tmpfs /tmp:...`: thêm vùng ghi tạm trong RAM tại `/tmp`. `size=16m` hạn dung lượng mount; `mode=1777` tạo quyền thư mục tạm thông dụng (sticky bit).
- `nosuid,nodev,noexec`: giảm khả năng sử dụng một số file nguy hiểm từ vùng tạm **nếu ứng dụng không cần thực thi từ đó**. Nếu app cần chạy file tạm, `noexec` sẽ khiến nó lỗi; hãy sửa thiết kế hoặc quyết định ngoại lệ có kiểm chứng thay vì bỏ hardening âm thầm.
- `--user 10001:10001`: chạy tiến trình không phải root. Chỉ bật `--read-only` không tự động thay UID.
- `--cap-drop ALL` và `no-new-privileges`: giảm khả năng leo thang quyền ngoài phạm vi file.

**Giới hạn:** Tùy runtime/kernel, chi tiết mount và cờ có thể khác; kiểm tra `docker inspect` cùng behavior thực tế, không tin duy nhất vào việc lệnh khởi động exit 0.

### 4.2. Volume writable vẫn ghi được

~~~bash
# Chỉ là ví dụ lab: thêm /work trên tmpfs, KHÔNG phải ghi lên rootfs.
docker run --rm --read-only \
  --tmpfs /work:rw,nosuid,nodev,noexec,mode=0700,uid=10001,gid=10001,size=8m \
  --user 10001:10001 \
  busybox:1.36 sh -c '
    echo "ephemeral" >/work/state.txt
    cat /work/state.txt
  '
~~~

Nếu mount volume/bind mount writable tới `/app` hoặc `/etc`, tiến trình có thể sửa nội dung ở đường đó dù rootfs là read-only. **Vị trí và quyền mount quan trọng không kém cờ read-only.** Với bind mount host, còn phải xét host file ownership, Linux SELinux/AppArmor, Docker Desktop file sharing và nguy cơ ghi nhầm file thật trên máy chủ.

### 4.3. Docker Compose minh họa

~~~yaml
services:
  app:
    image: registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,mode=1777,size=16777216
    environment:
      TMPDIR: /tmp
      HOME: /tmp
~~~

Tham chiếu image chứa placeholder, **không deploy được nguyên xi**. Trong production phải thay bằng digest root/manifest thực tế đã xác minh, định nghĩa network/port/secrets/volumes và resource limits phù hợp, tránh đưa credential dưới dạng biến môi trường hiển thị qua `docker inspect` khi có cơ chế secrets an toàn hơn.

## 5. Kubernetes: cấu hình từng container và từng vùng ghi

### 5.1. Đặt `readOnlyRootFilesystem` đúng cấp

Trong Kubernetes, field nằm tại:

~~~yaml
spec:
  containers:
    - name: app
      securityContext:
        readOnlyRootFilesystem: true
~~~

**Không** đặt `readOnlyRootFilesystem` ở `spec.securityContext` rồi mong mọi container kế thừa; đây là trường của **Container.securityContext**. Nếu Pod có nhiều containers, init containers hoặc ephemeral containers dùng để debug, phải kiểm riêng cấu hình/exception.

### 5.2. Những kiểu volume cần chọn

| Cơ chế | Tồn tại bao lâu? | Dùng cho | Cảnh báo |
| --- | --- | --- | --- |
| `emptyDir: {medium: Memory}` | Cùng Pod; mất khi Pod bị xóa | File tạm nhỏ, PID/socket, cache cần tốc độ cao | Dùng RAM; tính vào tiêu thụ memory; OOM/pressure nếu quá lớn |
| `emptyDir: {}` | Cùng Pod; mất khi Pod bị xóa | Cache hoặc scratch tái tạo có kích thước vừa | Dùng ephemeral storage của node; cần quota, theo dõi eviction |
| PVC / CSI | Tùy StorageClass/PV và chính sách giữ lại | Dữ liệu cần bền vững, shared state có kiểm soát | IAM/ACL/encryption/backup, concurrency và permissions riêng |
| ConfigMap / Secret / projected | Quản lý bởi Kubernetes; mount thường chỉ đọc | Configuration, certificate/secret được phép đọc | Không dùng như thư mục ghi cache; secret vẫn cần RBAC và rotation |
| `hostPath` / writable host mount | Gắn trực tiếp tài nguyên host | Trường hợp đặc biệt cần quyền cao, phê duyệt | Nguy cơ escape/ghi hỏng host; tránh ở app bình thường |

**Điểm cần nhớ:** `emptyDir` tồn tại qua **lần restart container trong cùng Pod**, nhưng bị xóa khi **Pod bị xóa hoặc thay thế**; không được dùng cho dữ liệu doanh nghiệp cần phục hồi. `emptyDir.medium: Memory` dùng tmpfs và phần dữ liệu có thể tính vào memory usage, không chỉ dựa vào giới hạn `ephemeral-storage`. Khi dùng emptyDir backing disk, `ephemeral-storage` và chính sách eviction có tác dụng nhưng phụ thuộc cách node đo storage.

### 5.3. Ví dụ Pod tối thiểu đáp ứng nguyên tắc

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rofs-demo
  labels:
    app: rofs-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "tmp-ok" > /tmp/output.txt
          echo "work-ok" > /work/state.txt
          cat /tmp/output.txt /work/state.txt
          sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 96Mi
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: temp
          mountPath: /tmp
        - name: scratch
          mountPath: /work
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
~~~

Ở đây **chỉ** `/tmp` và `/work` được cấp volume ghi. Rootfs vẫn chỉ đọc. `fsGroup` thường giúp kubelet cấp group ownership/permissions phù hợp cho các volume hỗ trợ, trong đó có `emptyDir`; **không** mặc định mọi CSI volume đều áp dụng giống nhau. Nếu thấy `Permission denied`, phải kiểm `UID/GID`, owner/mode của volume, `fsGroup`, SELinux và driver thay vì đổi container thành root.

Các giá trị quota/resource chỉ phục vụ lab; chọn theo telemetry và dung lượng ứng dụng. `busybox:1.36` là tag để minh họa, ở release thật hãy dùng image digest đã quét/ký và chốt platform.

## 6. Thiết kế image và app để hoạt động trên rootfs chỉ đọc

### 6.1. Dockerfile: chuẩn bị từ build, không sửa khi chạy

~~~dockerfile
# syntax=docker/dockerfile:1
# Build nên dùng digest đã phê duyệt trong CI production.
FROM alpine:3.21

# Tạo user không phải root khi build, và đường chạy code trong image.
RUN addgroup -S appgroup && \
    adduser -S -G appgroup -u 10001 appuser && \
    mkdir -p /opt/app && \
    chown appuser:appgroup /opt/app

WORKDIR /opt/app
COPY --chown=appuser:appgroup app/ /opt/app/

# Dữ liệu ghi runtime chuyển ra mount đã cấp ở Pod/Compose.
ENV TMPDIR=/tmp
USER 10001:10001

# Đặt entrypoint thực khi xây ứng dụng của bạn.
CMD ["/bin/sh", "-c", "echo 'demo image'; sleep 3600"]
~~~

**Giải thích:** Image phải chứa binary và cấu hình **hoàn chỉnh** lúc build. `RUN` trong Dockerfile vẫn sửa filesystem **ở giai đoạn build**, còn read-only chỉ áp dụng **lúc runtime**. Việc tạo thư mục và đổi owner trong build có ích nhưng không làm thư mục ấy writable khi rootfs khóa; nếu app cần ghi, vẫn phải mount volume đúng path.

Không dùng `chmod -R 777 /app` hoặc chạy container `privileged` để khắc phục read-only errors. Quyền file rộng không vượt qua mount rootfs chỉ đọc, nhưng làm tăng rủi ro cho các volume còn writable.

### 6.2. Thay đổi ứng dụng thường cần thiết

- **Ghi log ra stdout/stderr:** để container runtime và log pipeline thu thập; tránh tự rotate file ở `/var/log`.
- **Build assets trước:** compile/translate/transpile, bytecode và dependency caches ở CI; đừng đòi `npm install`, `pip install`, apt/apk upgrade lúc khởi động Pod.
- **Chuyển đường tạm có chủ ý:** cấu hình `TMPDIR=/tmp`, `XDG_CACHE_HOME=/tmp/app-cache` hoặc tương đương của framework. Kiểm quyền tạo thư mục.
- **Tách data bền vững:** file upload thành phẩm, SQLite, database WAL hay checkpoint quan trọng chuyển tới PVC/object storage/service database, không chỉ emptyDir.
- **Khởi động không cần root:** dùng port không đặc quyền nếu phù hợp, giảm capabilities, sửa quyền volume đúng GID thay vì cấp root mọi nơi.
- **Thử error path:** crash dump, certificate reload, log rotation, traffic spikes, container restart, disk/memory pressure. Một workload có thể chạy ổn lúc start nhưng thất bại sau hàng giờ.

### 6.3. Ví dụ Python và đường cache

Một dịch vụ Python có thể hoạt động với `PYTHONDONTWRITEBYTECODE=1` để hạn chế ghi file `.pyc` cạnh source. Tệp tạm của `tempfile` thường dùng `TMPDIR`:

~~~yaml
env:
  - name: PYTHONDONTWRITEBYTECODE
    value: "1"
  - name: PYTHONUNBUFFERED
    value: "1"
  - name: TMPDIR
    value: /tmp
  - name: XDG_CACHE_HOME
    value: /tmp/app-cache
~~~

Đây là **đoạn cấu hình container** chứ không phải Pod YAML hoàn chỉnh. Nếu ứng dụng dùng thư viện cần cache riêng, kiểm tài liệu của thư viện và test. Không phải mọi Python package đều tuân theo `XDG_CACHE_HOME`.

## 7. Ranh giới bảo mật: những gì rootfs chỉ đọc **không** chặn

| Mối đe dọa / tình huống | Có bị read-only rootfs ngăn không? | Kiểm soát bổ sung |
| --- | --- | --- |
| Ghi binary/script vào `/usr/bin` hoặc sửa `/etc/app.conf` trên rootfs | **Có**, nếu không bị writable mount che phủ và runtime áp dụng đúng | Kiểm mount và không cho ghi rộng |
| Ghi file vào `/tmp` tmpfs đã cấp | **Không** | Giới hạn quota, quyền, `noexec`/`nosuid`/`nodev` nếu phù hợp |
| Ghi vào PVC `/data` | **Không** | File permissions, RBAC/CSI, backup, encryption, tách quyền app |
| Đọc Secret được mount và gửi qua network | **Không** | Secret scope, RBAC, network egress, rotation và quan sát runtime |
| Thực thi payload đã có trong bộ nhớ | **Không trực tiếp** | Seccomp, non-root, capabilities, AppArmor/SELinux, runtime monitoring |
| Thao tác với host qua privileged/hostPath/docker socket | **Không bảo đảm** | Cấm privileged, host mounts, socket và hạn Linux capabilities |
| Ghi đầy `emptyDir`/tmpfs | **Không** | `sizeLimit`, memory/ephemeral-storage limits, quotas, alerts |
| Chỉnh sửa image tag trong registry | **Không liên quan** | Tag immutability, digest pinning, signatures và IAM |
| Thay config qua API/service bên ngoài | **Không** | AuthN/AuthZ, network policy, secrets, kiểm soát thay đổi |

**Hiểu chính xác:** Read-only rootfs thu hẹp **một lớp của bề mặt ghi file** chứ không phải cơ chế sandbox toàn diện. Cần xem xét quyền Linux và các volumes có thể writable; mount từ host hoặc quyền `CAP_SYS_ADMIN`/privileged đặc biệt nguy hiểm.

## 8. Lab A — Docker: chứng minh read-only và cấp `/tmp` tối thiểu

**Mục tiêu:** Quan sát rootfs không ghi được ngay cả khi tiến trình chạy bằng UID 0; sau đó cho chạy non-root với **một** vùng tmpfs có quota và xác nhận các file khác vẫn không thể ghi.

**Điều kiện:** Docker Engine ở chế độ Linux containers, shell Bash/WSL/Linux/macOS, được phép pull `busybox:1.36`. Chỉ thao tác trên Docker lab của chính bạn, không chạy trên máy production. Không dùng secret hoặc volume host.

### Bước 1. Xem trạng thái mặc định và kết quả read-only

~~~bash
# Khi không dùng --read-only, root có thể tạo file tạm trong
# writable container layer (trên image test này).
docker run --rm --user 0 busybox:1.36 \
  sh -ec 'touch /tmp/probe-default && echo DEFAULT_WRITABLE'

# Khi bật --read-only, rootfs bị khóa ngay cả với UID 0.
docker run --rm --user 0 --read-only busybox:1.36 sh -ec '
  if touch /tmp/probe-blocked 2>/dev/null; then
    echo "FAIL: rootfs unexpectedly writable" >&2
    exit 1
  else
    echo "PASS: rootfs denied write without writable mount"
  fi
'
~~~

**Kỳ vọng:** `DEFAULT_WRITABLE` rồi `PASS: rootfs denied write without writable mount`. Dùng UID 0 ở bước này **chỉ để chứng minh nguyên nhân từ cờ read-only**, không phải cấu hình ứng dụng an toàn. Nếu image/runtime tự thêm mount writable tại `/tmp`, hãy kiểm mount và điều chỉnh môi trường lab; đừng suy luận từ kết quả không mong đợi.

### Bước 2. Chạy non-root với `/tmp` được phép ghi

~~~bash
docker run -d --rm \
  --name rofs-lab \
  --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777,size=16m \
  --memory 128m \
  busybox:1.36 sh -c 'sleep 600'

docker exec rofs-lab sh -ec '
  id
  echo "safe-temporary-data" > /tmp/ok.txt
  test -s /tmp/ok.txt

  if touch /etc/rootfs-test 2>/dev/null; then
    echo "FAIL: unexpected write to /etc" >&2
    exit 1
  else
    echo "PASS: /etc is not writable"
  fi

  echo "PASS: /tmp is writable via bounded tmpfs"
'
~~~

**Kết quả mong đợi:** Có hai dòng `PASS`, `id` hiển thị UID 10001, và file `/tmp/ok.txt` tồn tại. Việc `/etc` không ghi được khi non-root có thể còn do quyền UNIX; để xác nhận tính read-only độc lập, dùng thêm kết quả UID 0 của Bước 1 và `docker inspect` ở bước kế tiếp.

### Bước 3. Kiểm bằng chứng cấu hình thực tế

~~~bash
docker inspect rofs-lab \
  --format 'ReadOnlyRootFS={{.HostConfig.ReadonlyRootfs}} User={{.Config.User}}'

docker inspect rofs-lab \
  --format '{{json .HostConfig.Tmpfs}}'

docker exec rofs-lab sh -c '
  awk '\''$5 == "/" {print "rootfs_mount_options=" $6}'\'' \
    /proc/self/mountinfo
'
~~~

**Kỳ vọng:** `ReadOnlyRootFS=true`, `User=10001:10001`; `Tmpfs` có `/tmp`, và mount option của rootfs có `ro` trong môi trường hỗ trợ. Nếu `docker inspect` đúng nhưng test ghi lại khác, rà soát mount paths/engine và quyền; **không** kết luận chỉ từ cấu hình lý thuyết.

### Bước 4. Dọn container lab

~~~bash
# rofs-lab được tạo với --rm, sẽ tự xóa sau khi dừng.
docker stop rofs-lab
~~~

Không dùng `docker system prune` hoặc xóa volume/image khác: lab không yêu cầu dọn tài sản ngoài container được tạo.

### Vì sao không mount cả `/`, `/app` hoặc `/etc` thành writable?

Vì điều này phá vỡ mục tiêu hạn chế điểm ghi, có thể che file ứng dụng/CA/config và tạo đường cho mã độc sửa tài nguyên quan trọng. Luôn chọn **đúng path nhỏ nhất** và mount với quyền phù hợp; `/tmp` là ví dụ thông dụng, không bắt buộc cho mọi workload.

## 9. Lab B — Kubernetes: Pod rootfs read-only với hai thư mục ghi có quota

**Mục tiêu:** Tạo một Pod ở **namespace sandbox đã được cho phép**, xác minh rootfs là `ro`, `/tmp`/`/work` ghi được, và kiểm volume không bị nhầm với filesystem gốc.

**Điều kiện:** Có kubeconfig chỉ tới cluster thử nghiệm, quyền tạo/đọc/xóa Pod ở namespace lab, `kubectl`, Bash và `busybox:1.36` có thể pull. **Không áp dụng resource test hoặc làm thay đổi production namespace.**

### Bước 1. Chuẩn bị file Pod chỉ trong thư mục lab

~~~bash
mkdir -p "$HOME/rofs-k8s-lab"
cd "$HOME/rofs-k8s-lab"

# Chỉ trong thư mục lab. Thay NS bằng namespace đã được cấp.
NS="security-sandbox"

cat > rofs-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: rofs-demo
  labels:
    app: rofs-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'TMP_OK\n' > /tmp/output.txt
          printf 'WORK_OK\n' > /work/state.txt
          cat /tmp/output.txt /work/state.txt
          sleep 3600
      securityContext:
        runAsNonRoot: true
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 96Mi
      volumeMounts:
        - name: temp
          mountPath: /tmp
        - name: scratch
          mountPath: /work
  volumes:
    - name: temp
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
YAML
~~~

YAML dùng tag công khai chỉ để học; pipeline thật cần pin digest, chữ ký và scan. Nếu namespace đã có Pod `rofs-demo` không phải của bạn, **không apply/overwrite/delete**; đổi tên trong manifest trước khi chạy.

### Bước 2. Kiểm tra và triển khai ở sandbox

~~~bash
# Kiểm context và quyền, không làm thay đổi tài nguyên:
kubectl config current-context
kubectl auth can-i create pods -n "$NS"
kubectl apply --dry-run=client -n "$NS" -f rofs-pod.yaml

# CHỈ chạy nếu context/namespace là sandbox đã được phê duyệt:
kubectl apply -n "$NS" -f rofs-pod.yaml
kubectl wait -n "$NS" --for=condition=Ready \
  pod/rofs-demo --timeout=90s

kubectl logs -n "$NS" rofs-demo
~~~

**Kỳ vọng:** Logs có `TMP_OK` và `WORK_OK`. Nếu Pod không Ready, `kubectl describe pod` sẽ giúp phát hiện image pull lỗi, PodSecurity/admission rule, UID/volume permissions hoặc thiếu tài nguyên. **Không** tắt admission policy để chạy bằng được lab.

### Bước 3. Kiểm chứng mount và hành vi ghi

~~~bash
kubectl exec -n "$NS" rofs-demo -c demo -- sh -ec '
  id
  test "$(cat /tmp/output.txt)" = "TMP_OK"
  test "$(cat /work/state.txt)" = "WORK_OK"

  if touch /etc/should-not-work 2>/dev/null; then
    echo "FAIL: unexpected write under /etc" >&2
    exit 1
  else
    echo "PASS: root filesystem path denies write"
  fi

  # Với Linux mountinfo, trường 6 là các mount options.
  awk '\''$5 == "/" {
    print "rootfs_mount_options=" $6
    if ($6 ~ /(^|,)ro(,|$)/) ok = 1
  } END {exit (ok ? 0 : 1)}'\'' /proc/self/mountinfo

  echo "PASS: writable /tmp and /work; rootfs mount is ro"
'
~~~

**Kỳ vọng:** `PASS`; `/tmp` và `/work` ghi được vì là volume. Kiểm tra mountinfo giúp xác định rootfs `ro`, bổ trợ cho thử `touch` (thử `touch` với non-root có thể thất bại chỉ do quyền). Nếu runtime/mountinfo khác định dạng, ghi lại quan sát thực và kiểm tra từ node/container runtime có quyền phù hợp thay vì sửa kết quả.

### Bước 4. Kiểm bằng chứng trong PodSpec

~~~bash
kubectl get pod -n "$NS" rofs-demo -o json |
  jq -r '
    . as $pod |
    "pod=" + $pod.metadata.name,
    (
      $pod.spec.containers[] |
      "container=" + .name
      + " readOnlyRootFilesystem="
      + ((.securityContext.readOnlyRootFilesystem // false) | tostring)
    ),
    (
      $pod.spec.volumes[] |
      "volume=" + .name
      + " medium=" + (.emptyDir.medium // "disk")
      + " sizeLimit=" + (.emptyDir.sizeLimit // "unspecified")
    )
  '
~~~

**Kỳ vọng:** `readOnlyRootFilesystem=true`, volume `temp` có `medium=Memory` và `sizeLimit=16Mi`, volume `scratch` có `64Mi`. Kết quả PodSpec chỉ là bằng chứng **cấu hình được yêu cầu**; cần kết hợp logs/exec để xác thực hành vi.

### Bước 5. Dọn đúng tài nguyên đã tạo

~~~bash
# Chỉ xóa rofs-demo sau khi chắc đó là Pod lab của bạn.
kubectl delete pod -n "$NS" rofs-demo
~~~

Xóa Pod sẽ làm mất cả `emptyDir` memory và disk. Điều này minh họa vì sao file kinh doanh cần tồn tại lâu dài **không** được đặt ở hai volume này.

## 10. Lab C — mô phỏng lỗi ứng dụng và sửa đúng đường ghi

**Mục tiêu:** Không giải quyết lỗi `Read-only file system` bằng cách tắt bảo vệ, chạy root hoặc mở `/` writable. Thay vào đó xác định chính xác path và chuyển nó sang mount phù hợp.

### Tình huống 1. App ghi file PID vào `/run/app.pid`

Một ứng dụng kế thừa khởi động với:

~~~bash
printf '%s\n' "$$" > /run/app.pid
~~~

Với rootfs chỉ đọc và không có mount `/run`, thao tác thất bại. Nếu app có thể bỏ PID file vì container runtime quản lý PID, **bỏ hẳn việc ghi** là lựa chọn tốt nhất. Nếu app thực sự bắt buộc tạo PID/socket, cấp **một vùng ghi riêng**, không mount toàn bộ `/etc` hay `/app`:

~~~bash
# Docker lab: mount /run dạng tmpfs riêng.
docker run --rm --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --tmpfs /run:rw,nosuid,nodev,noexec,mode=0700,uid=10001,gid=10001,size=4m \
  busybox:1.36 sh -ec '
    echo "$$" > /run/app.pid
    test -s /run/app.pid
    echo "PASS: pid file confined to /run tmpfs"
  '
~~~

**Điểm cân nhắc:** Với Kubernetes, nếu muốn chỉ mount `/run/app`, cấu hình ứng dụng chuyển PID/socket đến đường đó và mount `emptyDir` tại đây. Nếu app không sửa được path, đánh giá rủi ro khi mount `/run`, tránh dùng quyền rộng hơn cần thiết.

### Tình huống 2. Python muốn tạo bytecode trong source

Nếu lỗi chỉ do `__pycache__`, cấu hình `PYTHONDONTWRITEBYTECODE=1` hoặc build precompile khi tạo image; không mount writable toàn bộ thư mục source `/app`. Nếu app còn cần cache, đặt `XDG_CACHE_HOME=/tmp/app-cache` và giới hạn `/tmp`.

### Tình huống 3. Upload file có thể lớn bất thường

Đừng dùng `emptyDir.medium: Memory` không giới hạn cho upload người dùng. Một request lớn có thể gây tăng memory và OOM. Chọn nơi ghi tạm có quota rõ ràng, giới hạn kích thước upload từ HTTP gateway/app, cleanup theo vòng đời và bảo đảm file không được thực thi; với dữ liệu cần bền vững, chuyển sang object store/PVC đã được phê duyệt.

### Tình huống 4. Database dùng `/var/lib/db`

Database cần file dữ liệu/WAL bền vững. Không chuyển `/var/lib/db` sang emptyDir chỉ để Pod chạy thành công. Sử dụng PVC phù hợp về durability, filesystem permission, backup, encryption và failure semantics. Rootfs của binary/config vẫn có thể read-only, nhưng mount dữ liệu phải writable theo quyền rất hẹp.

### Kết luận lab C

| Lỗi quan sát | Nguyên nhân cần xác minh | Sửa ưu tiên | Tránh |
| --- | --- | --- | --- |
| `Read-only file system` tại `/tmp` | Rootfs ro và chưa có mount | Cấp tmpfs/emptyDir có hạn dung lượng | Bỏ `readOnlyRootFilesystem` toàn bộ |
| `Permission denied` tại `/work` | UID/GID/mode/SELinux/CSI | Chỉnh ownership và group/mode thích hợp | `chmod 777` hoặc root |
| `No space left on device` | Volume đầy, ephemeral-storage limit | Tăng quota có kiểm soát, cleanup/streaming | Mount host path vô hạn |
| `OOMKilled` khi upload | Memory emptyDir hoặc RAM app tăng | Giới hạn upload, chọn disk scratch, monitor | Coi tmpfs là disk vô hạn |
| File mất khi Pod bị thay | Đặt state vào emptyDir | PVC/object storage có backup | Tin rằng emptyDir bền vững |
| Rootfs ro nhưng `/app` bị sửa | Writable volume mount phủ `/app` | Loại/đổi mount, chỉ cấp cache path | Tin rootfs ro bảo vệ mọi volume |

## 11. Quyền file và volume: nguyên nhân nhiều lỗi “bật read-only là crash”

### 11.1. Non-root UID khác với rootfs read-only

`readOnlyRootFilesystem: true` là **kiểm soát mount**, còn `runAsUser`, `runAsGroup` và file mode là **kiểm soát quyền truy cập**. Hai lớp độc lập:

- Non-root trên rootfs writable có thể vẫn sửa được file do họ sở hữu.
- Root (UID 0) trên rootfs read-only thông thường vẫn không thể ghi lên mount đó.
- Non-root trên volume writable có thể không ghi được nếu owner/GID/mode không phù hợp.
- Nếu container được cấp privileged/capabilities nguy hiểm, mô hình quyền và mount có thể bị phá vỡ theo cách khác; tránh giả định bảo đảm tuyệt đối.

### 11.2. `fsGroup` và các giới hạn

Kubernetes Pod `securityContext.fsGroup` yêu cầu một số volume được gắn với GID phù hợp để container non-root có thể ghi. Nhưng loại volume, CSI driver, quyền POSIX, SELinux, NFS và việc sử dụng `fsGroupChangePolicy` có thể ảnh hưởng kết quả. Không phải mọi driver/mount đều đổi group ownership tự động.

Khi permission error:

1. Kiểm effective UID/GID bằng `id`.
2. Kiểm `ls -ld` và `stat` (nếu image có công cụ) tại mount path.
3. Xem `mount`/`/proc/self/mountinfo`; phân biệt mount `ro` với file mode.
4. Đọc PodSpec cho `runAsUser`, `runAsGroup`, `fsGroup`, `readOnly` của volumeMount.
5. Với PVC, kiểm StorageClass/CSI, SELinux và security policy; tránh initContainer root `chown -R` mọi thứ trừ khi thực sự cần và được đánh giá rủi ro.

## 12. Quan sát, bảo trì và giới hạn tài nguyên

### 12.1. `emptyDir` Memory và disk không có cùng quota

**Memory-backed `emptyDir`** dùng RAM; dữ liệu lưu trong đó có thể tính vào memory usage của container viết, có thể dẫn tới `OOMKilled` hoặc áp lực memory trước khi `sizeLimit` phát huy theo điều kiện vận hành. Đặt `sizeLimit` và memory limits phù hợp, quan sát thực tế.

**Disk-backed `emptyDir`** dùng node ephemeral storage; có thể góp vào `ephemeral-storage` usage và node pressure, dẫn đến eviction khi vượt giới hạn. Các cơ chế đo/giới hạn có đặc điểm riêng theo kubelet/filesystem, nên cần kiểm hoạt động trên cluster thực. `sizeLimit` không phải lý do bỏ qua `ephemeral-storage` requests/limits.

### 12.2. Các chỉ số nên theo dõi

| Dấu hiệu | Ý nghĩa có thể có | Cách phản ứng |
| --- | --- | --- |
| `EROFS` tăng sau release | App/agent cố ghi ngoài vùng được cấp | Tìm path trong logs, audit và sửa cấu hình/mount |
| `EACCES` tại volume | UID/GID/mode/driver/security policy sai | Kiểm quyền file và fsGroup, không bỏ read-only |
| Pod `CrashLoopBackOff` sau hardening | Lỗi khởi động, đường PID/cache/log, hoặc readiness | Xem `kubectl describe/logs --previous`, so với build trước |
| `OOMKilled` | Memory app hoặc tmpfs vượt nhu cầu/giới hạn | Xem memory metrics, giảm cache/upload, cấu hình quota |
| Pod bị eviction do ephemeral storage | Log/temp/cache/disk emptyDir dùng nhiều | Giảm retention, giới hạn file, chỉnh storage plan |
| Dung lượng PVC đầy | Dữ liệu bền vững tăng nhanh | Capacity/retention/backup, xử lý theo chính sách dữ liệu |
| Runtime cảnh báo ghi bất thường | Có thể lỗi ứng dụng hoặc hành vi nghi vấn | Kết hợp logs, process/network và incident triage |

### 12.3. Lệnh đọc để chẩn đoán Kubernetes

~~~bash
NS="security-sandbox"
POD="rofs-demo"

kubectl describe pod -n "$NS" "$POD"
kubectl logs -n "$NS" "$POD" --all-containers=true

# Dùng khi container đã từng crash và runtime giữ log lần trước:
kubectl logs -n "$NS" "$POD" -c demo --previous

# Tổng quan tài nguyên nếu Metrics Server được cài:
kubectl top pod -n "$NS" "$POD"

# Chỉ in cấu hình ứng dụng, không in Secret value hoặc token.
kubectl get pod -n "$NS" "$POD" \
  -o jsonpath='{.spec.containers[*].securityContext.readOnlyRootFilesystem}{"\n"}'
~~~

**Ghi chú:** `--previous` có thể thất bại nếu chưa có container instance trước; `kubectl top` cần Metrics Server và quyền đọc. Chẩn đoán không đồng nghĩa phải giảm giới hạn hoặc tắt admission; cần thu thập bằng chứng trước.

## 13. Tích hợp vào CI/CD và admission policy

Rootfs chỉ đọc nên là **mặc định an toàn** trong template Deployment/Helm/Kustomize và được đo ở mức cả *desired state* lẫn workload thực.

### 13.1. Cổng kiểm tra trong CI

Với manifest Pod/Deployment được render ra JSON/YAML, kiểm:

1. Tất cả **app containers** và **init containers** phải có `readOnlyRootFilesystem: true`; exception phải có owner, lý do, thời hạn và phê duyệt.
2. Volume writable chỉ được mount ở path phù hợp; cấm mount ghi phủ đường code/config nhạy cảm như `/app` hoặc `/etc` nếu không có ngoại lệ.
3. `emptyDir` cần `sizeLimit`; memory emptyDir và disk scratch phải có memory/ephemeral-storage budgets theo policy.
4. Non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, seccomp `RuntimeDefault` và cấm privileged/hostPath nguy hiểm.
5. Bản deploy dùng image digest đã quét và ký; không bỏ qua signing/SBOM/VEX và admission controls khi thay runtime config.
6. Test chức năng với mount thật và UID production; một yaml linter không thể chứng minh app khởi động/ghi file thành công.

### 13.2. Truy tìm container chưa đặt rootfs read-only

**Lệnh đọc-only** cho namespace đã được cấp quyền:

~~~bash
NS="security-sandbox"

kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] as $pod
    | (
        ($pod.spec.containers // [])
        + ($pod.spec.initContainers // [])
      )[]
    | select(.securityContext.readOnlyRootFilesystem != true)
    | [
        $pod.metadata.name,
        .name,
        "readOnlyRootFilesystem missing/false"
      ] | @tsv
  '
~~~

**Cách đọc:** Mỗi dòng là container chưa đặt `readOnlyRootFilesystem: true` trong PodSpec đang chạy. Lệnh chưa kiểm ephemeral container hay các cơ chế chính sách khác; mở rộng audit theo policy. Không kết luận một workload an toàn chỉ vì lệnh không trả dòng nào: có thể RBAC chặn một số namespace, workload chưa có Pod, hoặc volume writable vẫn quá rộng.

### 13.3. Phác thảo chính sách admission

Trong Kubernetes có thể dùng admission controller (ví dụ Kyverno, Gatekeeper hoặc ValidatingAdmissionPolicy trên cluster hỗ trợ) để enforce. Logic tối thiểu cho mỗi Pod:

~~~text
FOR each container in spec.containers and spec.initContainers:
  REQUIRE container.securityContext.readOnlyRootFilesystem == true
  REQUIRE allowPrivilegeEscalation == false
  REQUIRE privileged != true
  REQUIRE runAsNonRoot is enforced (Pod-level or container-level)
  REQUIRE capabilities drop ALL (per chosen Pod Security policy)

FOR each writable volumeMount:
  CHECK path against approved minimal writable directories
  CHECK volume type, retention, sizeLimit and access

IF any required field missing / policy service unavailable:
  DENY under the configured fail-closed release policy
~~~

Đoạn trên là **mã giả chính sách**, không phải CEL/Kyverno YAML có thể áp dụng ngay. Thực thi phải xét các trường tùy chọn, sidecar/ephemeral containers, các namespace hệ thống cần ngoại lệ và version của admission controller. Có thể chạy ban đầu ở chế độ audit trên sandbox, xem false positives và tiến hành rollout enforcement có kiểm soát; không áp chính sách cluster-wide khi chưa kiểm ảnh hưởng đến control plane/agents.

### 13.4. Điều gì xảy ra khi cần ngoại lệ?

Ví dụ một database legacy không thể chạy rootfs read-only trong bản hiện tại dù data được mount PVC: ghi exception **có thời hạn**, chỉ cho workload/version cụ thể; mô tả đường ghi chưa sửa, mức phơi lộ, quyền và kế hoạch migration. **Không** tạo exemption wildcard cho mọi image cùng namespace. Đánh giá lại khi base image/entrypoint/agent thay đổi.

## 14. Quy trình chuyển đổi ứng dụng từ rootfs ghi được sang chỉ đọc

Một rollout an toàn thường qua các pha:

~~~mermaid
flowchart LR
    I["Kiểm kê workload<br/>và đường ghi"] --> R["Phân loại temp/cache<br/>log/state/secrets"]
    R --> C["Sửa app/config<br/>giảm nhu cầu ghi"]
    C --> M["Tạo mount tối thiểu<br/>quota, UID/GID"]
    M --> T["Test Docker/K8s<br/>startup + error paths"]
    T --> G{"Scan, QA,<br/>security gate"}
    G -->|FAIL| R
    G -->|PASS| A["Canary sandbox/staging"]
    A --> P["Promote image theo digest<br/>triển khai và theo dõi"]
~~~

**Pha 1 — Quan sát:** Tạo inventory từng container (app, init, sidecar), ghi image digest, UID, cấu hình hiện tại, dữ liệu được ghi và quyền mount. Xem logs và những lỗi file system trước đây.

**Pha 2 — Giảm ghi:** Đổi log sang stdout, build sẵn assets, bỏ PID file nếu không cần, chuyển cache ra mount và sửa các library ghi mặc định vào `$HOME`.

**Pha 3 — Cấp nơi ghi:** Dùng `/tmp` tmpfs nhỏ, `/run/app` socket, `/work` scratch disk hoặc `/data` PVC theo yêu cầu. Đặt quyền và quota; không lạm dụng `hostPath`.

**Pha 4 — Test và canary:** Bật read-only trong staging, chạy test startup, traffic, upload, exception, reload config, restart, drain và scaling. Ghi lại EROFS/EACCES/ENOSPC, OOM và tác động SLO.

**Pha 5 — Deploy có kiểm soát:** Phê duyệt image đã ký theo digest, deploy một nhóm nhỏ, theo dõi failure/latency, chỉ mở rộng khi bằng chứng PASS; có khả năng rollback đến digest đáng tin cậy.

**Pha 6 — Giám sát lâu dài:** Phát hiện Pod mới không đặt `readOnlyRootFilesystem`, volume mở rộng bất ngờ, resource pressure hoặc runtime behavioral alerts; đánh giá lại sau khi app framework/sidecar thay đổi.

## 15. Checklist trước và sau khi triển khai

| Kiểm tra | Điều kiện PASS | Minh chứng cần lưu |
| --- | --- | --- |
| Scope | App + init/sidecar containers cần bảo vệ đã được kê khai | Workload manifest/inventory |
| Rootfs | `readOnlyRootFilesystem=true` và runtime mount thực sự ro | PodSpec, inspect/mountinfo |
| UID và đặc quyền | Non-root, không privileged, drop capabilities, seccomp phù hợp | Security context và policy test |
| Paths writable | Chỉ temp/cache/runtime/data thật sự cần ghi | Write-path inventory và volumeMount review |
| Temp directory | Có quota, quyền phù hợp, cleanup, không chứa secrets kéo dài | tmpfs/emptyDir config, test giới hạn |
| Persistent data | Dữ liệu cần bền vững dùng PVC/object store phù hợp | Storage/backup design, restore test |
| Logs | Stdout/stderr, không ghi ngầm vào rootfs | Log pipeline và app config |
| Memory/disk | Limits/requests và `sizeLimit` phù hợp lượng ghi đo được | Metrics, stress tests, eviction review |
| Secrets/config | Read-only mounts, RBAC tối thiểu, không mount ghi rộng | Secret/config mounts và access policy |
| Image trust | Image pinned digest, scan CVE/SBOM và verify signature | Release report, index/platform identity |
| Negative tests | Ghi ngoài vùng cho phép thất bại; ghi trong mount đúng thành công | Lab log, integration tests |
| Runtime | Pod healthy, không còn crash/OOM/eviction, startup tốt | Rollout, logs, events, SLO |
| Admission | Policy chặn workload thiếu rootfs read-only, exception có hạn | Policy tests, audit decisions |
| Incident | Có cách điều tra thay đổi file bất thường/mount misuse | Runbook, telemetry, owner |

**Kết quả tối thiểu của bài thực hành:** Chứng minh được rootfs không thể ghi khi không có writable mount; cấp một vùng `/tmp` ghi được có giới hạn, cấu hình Kubernetes đúng cấp container, phân biệt lỗi EROFS/EACCES và trình bày được vì sao read-only rootfs vẫn cần bảo vệ volume, secrets và đặc quyền Linux.

## 16. Câu hỏi tự đánh giá

**Câu 1.** Image OCI có các layer chỉ đọc. Vì sao container bình thường vẫn có thể ghi vào `/tmp`?

**Câu 2.** Đặt `spec.securityContext.readOnlyRootFilesystem: true` trên Pod có đúng không?

**Câu 3.** Vì sao ứng dụng có `readOnlyRootFilesystem: true` vẫn ghi được vào `/data`?

**Câu 4.** Khi `touch /work/file` báo `Permission denied`, có chắc nguyên nhân là rootfs chỉ đọc không?

**Câu 5.** `emptyDir.medium: Memory` có phải nơi thích hợp lưu database WAL hoặc file upload vô hạn không?

**Câu 6.** Rootfs ro có làm secrets được mount an toàn tuyệt đối và chặn exfiltration qua network không?

**Câu 7.** Nên xử lý thế nào nếu nginx hoặc ứng dụng khác bắt buộc tạo PID file trong `/run`?

**Câu 8.** `emptyDir` có giữ dữ liệu sau khi container trong **cùng một Pod** restart không? Sau khi Pod bị xóa thì sao?

**Câu 9.** `fsGroup: 10001` có bảo đảm mọi CSI volume tự động writable với GID đó không?

**Câu 10.** Nếu log báo `Read-only file system` khi startup, nên tắt read-only trước hay tìm đường ghi chính xác?

**Câu 11.** Cần kiểm gì ngoài `readOnlyRootFilesystem: true` để bảo đảm một Pod production an toàn?

**Câu 12.** Nếu đổi image digest sau khi đã quét/ký do sửa entrypoint cho phù hợp rootfs ro, có thể dùng lại kết quả xác minh cũ không?

### Đáp án gợi ý

1. Runtime thường thêm writable container layer trên các image layer để ghi; `--read-only`/`readOnlyRootFilesystem` khóa rootfs.
2. **Không.** Đây là field của từng **container.securityContext**, không phải Pod-level field.
3. Có thể `/data` là PVC hoặc writable volumeMount; cờ rootfs không tự khóa volume.
4. **Không.** Có thể UID/GID/mode, SELinux hoặc driver; `EROFS` mới gợi ý read-only mount, cần đọc mountinfo/PodSpec.
5. **Không.** tmpfs dùng RAM và dữ liệu bị mất khi Pod xóa; chọn storage bền vững hoặc scratch có quota theo yêu cầu.
6. **Không.** Read-only không ngăn đọc secret, gọi API hoặc truyền dữ liệu qua network.
7. Nếu có thể, bỏ PID file. Nếu không, chuyển path tới `/run/app` và mount tmpfs/emptyDir nhỏ có quyền đúng; không mở toàn `/etc`/`/app`.
8. **Có**, tồn tại qua container restart khi Pod còn; **không**, mất khi Pod bị xóa/thay.
9. **Không.** Phụ thuộc volume/CSI/mode/SELinux; kiểm kết quả runtime và sửa quyền tối thiểu.
10. Tìm path và phân loại nhu cầu ghi, sửa app hoặc cấp mount nhỏ đúng loại, test lại; không tắt bảo vệ như phản xạ đầu tiên.
11. Non-root, seccomp, drop capabilities, hạn mount, secrets/RBAC, quota, image digest, signatures, logging, NetworkPolicy và admission.
12. **Không.** Digest mới là artifact mới; cần scan, SBOM và verify/signature phù hợp với đúng digest và platform.

## 17. Tài liệu tham khảo

- [Docker — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): tùy chọn `--read-only`, `--tmpfs`, user, capabilities, security options.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): tmpfs, quyền mount và vòng đời lưu trữ.
- [Docker Compose — read_only](https://docs.docker.com/reference/compose-file/services/): `read_only`, `tmpfs` và `volumes` trong dịch vụ.
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): container `readOnlyRootFilesystem`, `runAsUser`, `fsGroup`, capabilities và seccomp.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, ConfigMap, Secret và PVC.
- [Kubernetes — Local ephemeral storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage): requests/limits, measurement và eviction đối với ephemeral storage.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted và các yêu cầu container security.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): log stdout/stderr và thu thập log cho container.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): các layer image, config và manifest.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): hạn truy cập mạng, bổ trợ cho rootfs ro.

**Điểm cốt lõi:** Đặt root filesystem chỉ đọc **không có nghĩa là cấm ứng dụng ghi mọi nơi**. Hãy loại bỏ nhu cầu ghi không cần thiết, sau đó chỉ cấp **đúng thư mục, đúng loại storage, đúng quyền UID/GID và đúng giới hạn tài nguyên** cho những đường ghi bắt buộc. Xác minh đồng thời cấu hình và hành vi thực tế; kết hợp non-root, giới hạn đặc quyền, image digest đã kiểm tra, secrets, network và monitoring để biến `readOnlyRootFilesystem` thành kiểm soát runtime hữu ích thay vì chỉ một checkbox.
