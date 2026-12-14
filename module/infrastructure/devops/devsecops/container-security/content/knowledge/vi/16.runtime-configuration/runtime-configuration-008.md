# Tránh mount Docker socket và thư mục nhạy cảm của host

## Mục tiêu học tập và bối cảnh

Trong chương **Cấu hình runtime** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này trả lời một câu hỏi quan trọng: **vì sao chỉ thêm một volume mount sai chỗ có thể xóa bỏ phần lớn ranh giới bảo mật giữa container và máy chủ?** Một ứng dụng chạy với `USER 10001`, đã drop Linux capabilities và sử dụng seccomp vẫn có thể gây hậu quả rất nghiêm trọng nếu được cấp **socket quản trị Docker daemon** hoặc **đường dẫn host chứa khóa, credential, cấu hình node hay dữ liệu nhạy cảm**.

Nội dung tập trung vào hai dạng cấp quyền dễ bị nhầm:

1. **Mount control-plane socket** như `/var/run/docker.sock`: đây thường là quyền gửi yêu cầu tới API điều khiển container engine, **không đơn thuần là một file để đọc**. Với daemon rootful mặc định, khả năng truy cập socket của Docker Engine về bản chất là quyền quản trị có tác động gần tương đương root trên máy chạy daemon.
2. **Bind mount / Kubernetes `hostPath` tới host filesystem:** trao quyền đọc và/hoặc sửa một phần tài nguyên **máy host** từ trong container. Ngay cả `readOnly` có thể làm lộ mật khẩu, private keys, API tokens và metadata; mount ghi có thể thay đổi cấu hình host, dữ liệu hoặc tập tin phục vụ container runtime.

Đây là **bài học phòng thủ**, không hướng dẫn thực hiện container escape hoặc khai thác Docker API. Các ví dụ nguy hiểm được đánh dấu **KHÔNG CHẠY**, không dùng lệnh tạo privileged container, ghi file host, truy xuất secret thật hoặc gọi Docker daemon để phá vỡ isolation. Phần lab chỉ thao tác với **file thử nghiệm vô hại, manifest cố ý bị admission từ chối và các lệnh audit chỉ đọc** trên máy/namespace được phép.

Sau bài học, người học có thể:

- Giải thích ranh giới **container process → UNIX socket → Docker daemon → host/containers khác** và vì sao `:ro`, UID non-root hay `privileged: false` không đủ khi process vẫn có quyền gọi API quản trị.
- Phân biệt bind mount thông thường, named volume, `tmpfs`/`emptyDir`, PVC, projected Secrets/ConfigMaps và Kubernetes `hostPath`; hiểu các ngoại lệ/rủi ro của mount `readOnly`.
- Nhận diện các đường dẫn nguy hiểm như **Docker/containerd/CRI-O sockets, `/etc/kubernetes`, `/var/lib/kubelet`, `/etc/shadow`, `/root/.ssh`, `/home/*/.aws`, `/proc`, `/sys`, `/dev` và các credential stores** theo hệ thống thực tế.
- Phát hiện Docker Compose, `docker run`, Deployment, DaemonSet và Pod có socket/hostPath/host-level namespaces hoặc mount propagation không phù hợp.
- Thiết kế phương án thay thế cho CI build, log collection, configuration, storage và diagnostics **không phải mount host socket vào workload ứng dụng**.
- Áp dụng Pod Security Admission `restricted`, admission policy kiểm `hostPath`, bảo mật Docker daemon, least-privilege identity, seccomp và quản lý secrets theo threat model.
- Kiểm chứng cả **điều được cho phép** và **điều phải bị từ chối**, xây inventory/CI gate/incident response khi phát hiện host socket đã được chia sẻ trái phép.

> **Nguyên tắc cốt lõi:** Một volume mount là **capability**. Đối với UNIX socket quản trị, capability nằm ở **API calls** mà process có thể gửi; đối với thư mục host, capability nằm ở **những bytes/đường dẫn có thể đọc, ghi hoặc thao tác**. Không đánh giá mức an toàn chỉ từ tên mount, `readOnly` hoặc việc process chạy non-root.

## 1. Ranh giới bảo mật: container filesystem không phải host filesystem

### 1.1. Mount làm thay đổi tập tài nguyên mà process nhìn thấy

Một container Linux thường chạy trong các namespace riêng, có root filesystem dựng từ OCI image layers và writable layer. Nhưng Docker/Kubernetes có thể **gắn đường dẫn bên ngoài container** vào namespace filesystem của process. Đường dẫn mount có thể là một thư mục host, Docker-managed named volume, block/PVC storage, projected Secret, socket hoặc một mount từ filesystem ảo. Quyền truy cập cuối cùng phụ thuộc **runtime, UID/GID, user namespaces, mount flags, Linux DAC/ACL, LSM, capabilities và thực tế của backend filesystem**.

```mermaid
flowchart LR
    HOST[Host node filesystem and services]
    IMG[OCI image rootfs]
    P[Container process UID 10001]
    IMG --> P
    HOST -->|bind mount /host/data| DATA[Mounted directory in container]
    HOST -->|bind mount /var/run/docker.sock| SOCK[Docker control socket in container]
    DATA --> P
    SOCK --> P
    P -. possible API access if socket permissions permit .-> D[Docker daemon]
    D -->|rootful host management authority| HOST
```

Hai container có cùng image digest nhưng khác `volumes`, `securityContext` hoặc quyền của node **có security posture khác nhau**. Kiểm image bằng Trivy/SBOM hoặc ký image bằng Cosign **không tự cho thấy mọi runtime host mount** vì chúng thường được chỉ định ở Compose/Pod manifests hoặc tạo bởi orchestrator.

### 1.2. Các loại volume không tương đương nhau

| Loại | Nguồn chính | Phạm vi và điểm cần kiểm |
| --- | --- | --- |
| **Docker bind mount** | Path trên **máy chạy Docker daemon** | Có thể truy file/socket host; mặc định có quyền ghi nếu không đặt read-only; phụ thuộc host |
| **Docker named volume** | Storage do Docker quản lý, plugin/driver tùy cấu hình | Thường thuận tiện cho dữ liệu ứng dụng, nhưng không tự mã hóa, không tự hạn quyền tenant, driver có thể map remote/host storage |
| **Docker `tmpfs`** | Memory-backed mount trong container theo runtime | Dùng dữ liệu tạm, không bền; vẫn cần quyền, capacity, secret lifecycle và memory limits |
| **Kubernetes `emptyDir`** | Storage tạm theo vòng đời Pod trên node; `medium: Memory` khi cấu hình | Không phải hostPath tùy chọn của ứng dụng; vẫn writable, có thể dùng ephemeral storage của node và cần size/quotas |
| **Kubernetes `persistentVolumeClaim` (PVC)** | PV/CSI driver đã được provision | Tách chọn host path trực tiếp khỏi manifest app; **không tự đảm bảo** backend storage an toàn, encryption/ACL/namespace separation |
| **ConfigMap volume** | Kubernetes API ConfigMap | Dữ liệu cấu hình **không bí mật**, được mount read-only; không thay secret manager |
| **Secret/projected volume** | Secret/ServiceAccount token/CA/Downward API được cấp | Chỉ chứa những dữ liệu/identity workload thực sự cần, có RBAC/audit/TTL; process bị chiếm vẫn có thể đọc secret được mount |
| **Kubernetes `hostPath`** | Path trên node **nơi Pod được schedule** | Trực tiếp phơi tài nguyên node; rủi ro lộ credentials, runtime sockets, chỉnh sửa host, phụ thuộc node |

**Không tuyệt đối hóa:** PVC dùng local storage có thể có PV plugin chứa host path do admin cấu hình; volume driver đặc quyền có thể truy host qua backend. Vì vậy **“không thấy `hostPath` trong Pod” là bước cần thiết nhưng chưa đủ** để đánh giá toàn bộ storage supply chain.

### 1.3. `:ro` giúp giảm khả năng ghi, không biến dữ liệu nhạy cảm thành vô hại

Khi mount thư mục chứa private key, credentials hoặc service account token dưới dạng **read-only**, process có thể vẫn **đọc và sử dụng** dữ liệu nếu permissions cho phép. Đó là vấn đề **confidentiality** dù không có quyền sửa file. Với mount một UNIX socket dưới filesystem read-only, một socket vẫn có thể được mở **để trao đổi thông điệp** nếu filesystem permissions/LSM cho phép; đặt `:ro` **không phải bộ lọc phương thức Docker API** và không chứng minh socket chỉ cho phép “GET”.

Docker cũng lưu ý read-only **recursive submounts** phụ thuộc kernel/runtime options; một bind mount chỉ `ro` ở cấp ngoài không phải lúc nào cũng bảo đảm tất cả submounts đều read-only trong mọi môi trường. Với Kubernetes, `readOnly: true` giảm phạm vi ghi của volume mount, nhưng vẫn cần kiểm hostPath type, permissions, LSM, mount propagation và dữ liệu được phơi lộ.

### 1.4. Host path luôn thuộc về máy chạy daemon/node, không nhất thiết là laptop người dùng

Trong Docker có remote context, bind mount `source=/var/log/...` tham chiếu tới **filesystem trên Docker daemon host**, không phải máy chạy Docker CLI. Trong Docker Desktop, daemon thường chạy trong **Linux VM** và có cơ chế chia sẻ filesystem của máy host. Trong Kubernetes, `hostPath` được resolve theo **node nơi Pod chạy**. Đây là nguồn lỗi và rủi ro phổ biến: một mẫu manifest chạy được ở một node nhưng trên node khác lại mount dữ liệu/khoá khác, hoặc lộ thông tin ngoài dự kiến.

### 1.5. Tư duy kiểm chứng theo ba lớp

Một quyết định “mount này an toàn” cần trả lời:

1. **Source thực tế:** đang mount **file, thư mục hay socket API** nào, nằm trên daemon host/node nào, có symlinks/submounts/permissions gì?
2. **Consumer authority:** process nào, UID/GID, groups, namespaces, seccomp/LSM, Kubernetes ServiceAccount và network nào có thể truy tài nguyên đó?
3. **Operations reachable:** có thể đọc secret, ghi host files, gọi Docker API, mở socket, gọi container runtime hoặc kích hoạt side effects ngoài Pod không?

Nếu chưa chứng minh được một trong các câu trên, ghi `NOT_VERIFIED`, không mặc định `SAFE` vì volumeMount có `readOnly` hoặc image đã được ký.

## 2. Docker socket là control-plane API, không phải một “file log”

### 2.1. Docker CLI thường kết nối tới daemon qua UNIX socket

Trên Linux với Docker Engine rootful mặc định, CLI thường kết nối `unix:///var/run/docker.sock` (tùy cài đặt có thể là `/run/docker.sock`, đường dẫn khác hoặc remote endpoint). Socket thường do `root` sở hữu, có thể cấp truy cập cho nhóm `docker`. **Thành viên nhóm `docker` có quyền rất cao** trên daemon rootful: Docker chính thức cảnh báo khả năng tương đương quyền root, dù user không chạy `sudo docker`.

```text
Host:
  Docker CLI / API client
          |
          | UNIX-domain socket /var/run/docker.sock
          v
  dockerd (rootful by default)
          |
          +-- create/remove/inspect containers
          +-- configure mounts, namespaces, network, credentials
          +-- manage images/volumes/resources under daemon authority

Container:
  App process --[socket bind-mount + usable permissions]--> SAME dockerd API
```

Tổ chức không nên cho app thông thường **trực tiếp giao tiếp với control plane** mà daemon dùng để quản trị host/containers. Đó là vượt ranh giới tin cậy, không phải quyền truy cập nhỏ như một thư mục chứa logs.

### 2.2. Vì sao quyền socket rootful có tác động gần root trên host?

Docker daemon rootful có thể **tạo container mới, cấu hình mount của host, namespace và các quyền mà app hiện tại không được phép tự có**. Nếu một process không đáng tin gửi được Docker API requests tới daemon với đủ quyền, daemon có thể thực hiện hành động **bằng authority của chính daemon**, không còn bị giới hạn chỉ bởi `USER` của process gọi. Đó là một **confused-deputy/capability boundary** điển hình.

Không cần và **không nên thực hiện thử nghiệm container escape** để chứng minh nguyên lý: chỉ cần xem Docker API permission model, socket permissions, security docs và thử nghiệm **admission denial** đối với cấu hình mount. Hãy coi quyền dùng rootful Docker socket như **quyền quản trị host** trong threat model và thiết kế role/identity phù hợp.

### 2.3. `:ro` trên socket không phải quyền API chỉ đọc

Một anti-pattern thường được diễn giải sai:

```yaml
# KHÔNG CHẠY — Compose anti-pattern để phân tích, không phải mẫu triển khai.
services:
  web:
    image: registry.example.invalid/lab/web@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

**Tại sao vẫn nguy hiểm:** mount `:ro` làm read-only với mount filesystem, **không giới hạn Docker HTTP API verbs**, ví dụ create/update/delete trên daemon. Nếu process có UNIX socket permissions để kết nối, tính năng điều khiển daemon vẫn có thể hoạt động. Nếu process không có quyền kết nối do DAC/ACL/LSM thì **hiện tại** có thể bị từ chối, nhưng đó không phải design đáng tin để phân quyền API: thay group membership, image UID hoặc permission host trong tương lai có thể mở lại đường truy cập.

**Không dùng bài tập “thử gọi socket để tạo privileged container”** để xác nhận rủi ro. Kiểm **cấu hình và quyền** là đủ cho mục đích đào tạo, và bảo vệ hệ thống thật không được phụ thuộc vào việc attacker không biết cách dùng API.

### 2.4. `privileged: false`, non-root và seccomp không sửa việc cấp quyền socket

| Cấu hình trên app container | Có thể giảm | Không khắc phục nếu Docker API đã khả dụng |
| --- | --- | --- |
| `USER 10001` | Hạn thao tác file/capabilities trong process ban đầu | Daemon vẫn thực thi những yêu cầu hợp lệ bằng authority của daemon |
| `readOnlyRootFilesystem` | Hạn sửa rootfs của container hiện tại | Không biến Docker daemon thành read-only service |
| `capabilities.drop: [ALL]` | Hạn Linux capabilities process đang chạy | Không thu hồi Docker API permissions của identity có socket access |
| `seccomp: RuntimeDefault` | Hạn một số syscalls process theo profile | Socket operations cần thiết có thể vẫn hợp lệ; daemon ngoài sandbox |
| `allowPrivilegeEscalation: false` | Hạn setuid/setgid/no-new-privs escalations trong process | Không giới hạn hành động của daemon từ một API client đã được phép |
| `:ro` socket mount | Hạn write vào **filesystem mount** | Không có API authorization dựa vào chữ `ro` đó |
| Restrictive RBAC của Kubernetes SA | Giới hạn Kubernetes API calls của SA | Không tự phân quyền Docker Engine API trên node |

**Kết luận bảo mật:** loại bỏ socket khỏi app container là ranh giới chính. Defense-in-depth có giá trị nhưng **không thay** việc thu hồi control-plane capability khỏi principal không cần nó.

### 2.5. Docker daemon có thể được phơi qua TCP/SSH/TLS hoặc proxy

Đừng chỉ tìm string `/var/run/docker.sock`. Docker client có thể dùng `DOCKER_HOST=tcp://...`, context `ssh://...`, mTLS endpoint, docker-socket-proxy hoặc sidecar forward tới UNIX socket. Theo Docker Docs, **SSH và mTLS bảo vệ đường kết nối/khách hàng**, nhưng một client credential có toàn quyền với daemon rootful vẫn có authority cao. Kết nối **không được xác thực** tới daemon là rủi ro nghiêm trọng; Docker cảnh báo exposed HTTP/TCP endpoint có thể dẫn tới truy cập root host.

Đánh giá API authority cần hỏi **ai sở hữu private client certificates/SSH keys, chính sách authorization plugin/proxy là gì, endpoint nào có thể gọi và các API methods nào được phép**. Chỉ đổi từ UNIX socket sang TCP+mTLS **không tự giải quyết** việc một app không đáng tin có quyền quản trị daemon.

### 2.6. Rootless Docker làm giảm blast radius, không làm socket thành công khai an toàn

Rootless Docker chạy daemon/container bên trong user namespace với daemon **không chạy root host**; socket mặc định thường ở `$XDG_RUNTIME_DIR/docker.sock` (chẳng hạn `/run/user/1001/docker.sock`). Nó giảm một số rủi ro rootful host compromise, nhưng ai có quyền gọi rootless daemon vẫn có thể quản lý **tất cả containers/volumes/data và các tài nguyên mà user chạy daemon được phép truy**. Vì vậy không mount rootless socket vào **app/PR job không đáng tin**; chỉ coi nó là một tầng giảm tác động trong kiến trúc builder chuyên dụng.

Rootless Docker khác `userns-remap`: `userns-remap` có thể chạy containers với UID mappings hạn chế nhưng **dockerd vẫn chạy root**; không lấy `userns-remap` làm chứng cứ rằng rootful control socket đã an toàn. Cần đọc context thực của daemon, credentials và OS policy, thay vì chỉ đo quyền process ở một Pod.

## 3. Các đường dẫn host nhạy cảm: phân loại theo loại tài sản

### 3.1. Nguy cơ của host mount nằm ở quyền **đọc**, **ghi** và **API access**

Rủi ro không chỉ là mount toàn bộ `/` vào container. Một đường dẫn hẹp nhưng chứa **token có quyền cao, UNIX socket của kubelet/runtime hoặc SSH private key** có thể đáng lo hơn cả một thư mục log lớn. Phân loại theo tài sản và effect:

| Path/loại tài nguyên trên Linux host (có thể khác theo distro) | Dữ liệu/authority có thể lộ | Tác động khi app không đáng tin truy được |
| --- | --- | --- |
| `/var/run/docker.sock`, `/run/docker.sock` | Docker daemon control API | Quản trị containers/images/mounts/host trong phạm vi daemon, đặc biệt nghiêm trọng với rootful |
| `/run/containerd/containerd.sock` | Containerd API control socket | Nguy cơ điều khiển runtime/namespaces theo permission/API/service config; không mặc định giống Docker API nhưng rất nhạy cảm |
| `/var/run/crio/crio.sock` hoặc runtime CRI endpoint khác | CRI runtime service API | Có thể quản trị sandbox/container qua API nếu quyền/protocol cho phép |
| `/var/lib/kubelet/`, `/etc/kubernetes/`, kubelet PKI/credentials | Node agent state, certificates, config, Pod resources, token traces tùy node | Lộ identity/cert node, dữ liệu workload và rủi ro cluster-level API access |
| `/etc/shadow`, `/etc/gshadow`, `/etc/sudoers*` | Password hashes, group/sudo policy | Tiết lộ nhạy cảm nếu đọc được; sửa host auth nếu mount RW và quyền cho phép |
| `/root/.ssh/`, `/home/*/.ssh/`, SSH agents | Private keys, authorized_keys, control sockets | Dùng identity SSH, truy host/repository hoặc giả mạo người dùng nếu quyền đủ |
| `/root/.docker/config.json`, `/home/*/.docker/` | Registry auth, credential helper config | Có thể dùng registry credentials; file config có thể tham chiếu helper thay vì chứa token plaintext |
| `/root/.aws/`, `/home/*/.aws/`, `~/.config/gcloud/`, `~/.azure/` | Cloud CLI profiles/tokens/refresh credentials | Cloud API misuse theo scope credentials, không chỉ ảnh hưởng node |
| `/etc/ssl/private/`, PKI roots/keys, `/etc/pki/` | TLS private keys, trust/CA material | Impersonation hoặc phá TLS trust nếu đọc/ghi được đúng dữ liệu |
| `/etc/systemd/`, `/usr/lib/systemd/`, `/etc/cron*` | Service startup/persistence configuration | Nguy cơ thay đổi startup/persistence trên host nếu writable và quyền đủ |
| `/proc`, `/sys`, `/dev`, block devices | Kernel/process/device interfaces | Có thể lộ host/process metadata hoặc gây side effects khi ghép namespaces/capabilities/mounts không đúng |
| `/var/lib/docker/`, `/var/lib/containerd/` | Image layers, runtime metadata, volumes, container state | Lộ nội dung từ containers khác, corruption host/runtime khi writable |
| `/var/log/`, system journal paths | Log của apps/nodes có thể chứa identifiers/secrets | Lộ dữ liệu, thay/hủy log nếu writable, làm gián đoạn forensic |
| `/var/run/secrets/`, custom host credential dirs | Token/runtime-mounted credentials tùy hệ | Secret reuse và privilege escalation theo scope |
| `/srv/data/`, `/mnt/backup/`, host database data directories | Business data, backups, stateful application files | Đọc/xóa/sửa dữ liệu, ransomware-style impact hoặc phá consistency khi mount RW |

**Bảng này là chỉ dẫn đánh giá, không phải khẳng định mọi máy đều có các path hoặc container nào mount chúng là có thể đọc toàn bộ.** Cần kiểm realpath, file ownership/mode/ACL, user namespace mappings, LSM, chroot/namespace, SELinux labels, mount modes và các credentials thực tế; tránh giả định `/root/.aws` luôn chứa secret. Không làm bài lab bằng cách mở/hiển thị nội dung private key, service account token hay `/etc/shadow`.

### 3.2. HostPath `readOnly: true` vẫn có thể làm lộ credential

Một security agent cần đọc log hệ thống có thể xin mount `/var/log` ở chế độ read-only. Điều đó hạn một phần **integrity damage**, nhưng log file có thể chứa thông tin nhạy cảm/secret đã vô tình bị ghi. Nếu mount cả `/var/lib/kubelet/` read-only, khả năng đọc **node credentials, Pod state và các dữ liệu nhạy cảm** vẫn đáng quan tâm dù không sửa được host. Do đó phải ưu tiên **API log stream/sidecar/OTel collector hoặc curated logs**, không mount toàn thư mục nhạy cảm chỉ để lấy một file.

### 3.3. Path alias, symlink, bind propagation và mounts con

Kiểm chuỗi path bằng `startsWith('/var/log')` có thể bị lừa trong một số bối cảnh: `/var/logsensitive` không nằm dưới `/var/log/`; symlink, các bind mounts trên node, mounts lồng nhau và volume plugins có thể làm **path hiệu dụng khác path người review hình dung**. Admission-time prefix policy nên được thiết kế hết sức thận trọng, có canonicalization trên host ở tầng thích hợp; **hostPath exact allowlist** cho một node agent đáng tin không thể đảm bảo an toàn chỉ bằng regex trong Pod YAML.

Với mount propagation `HostToContainer`, `Bidirectional` hoặc Docker bind propagation `rshared`/`rslave`, process có thể quan sát mounts động theo quan hệ host/container. Bidirectional propagation có thể ảnh hưởng **cả node** và thường gắn với privileged workloads; không bật chỉ vì ứng dụng cần nhìn thấy file sau khi đổi mount. Mọi exception cần threat model và test riêng.

### 3.4. `DirectoryOrCreate`/`FileOrCreate` có thể thay đổi host

Kubernetes `hostPath.type` hỗ trợ các loại như `Directory`, `DirectoryOrCreate`, `File`, `FileOrCreate`, `Socket`, `CharDevice`, `BlockDevice`. Các dạng `OrCreate` cho phép kubelet **tạo path trên node nếu chưa tồn tại** (với ngữ nghĩa/quyền mặc định liên quan), nên không phải kiểm tra đọc thuần túy. Nếu Pod spec mang một path mà team không mong đợi, quá trình Pod setup có thể gây side effect host trước khi app bắt đầu chạy. Cấm `hostPath` đối với ứng dụng thông thường sẽ loại cả nhóm rủi ro này; đừng cho phép ngoại lệ chỉ dựa trên việc type là `Directory` hoặc volumeMount `readOnly`.

### 3.5. `subPath` không phải cơ chế xác thực nguồn dữ liệu

`subPath` cho phép mount một phần của volume vào vị trí khác trong container, phục vụ tổ chức dữ liệu. Nhưng bản thân `subPath` **không xóa sự nhạy cảm** của volume gốc hoặc thay thế kiểm file access; từng có các vấn đề security liên quan symlink/path traversal được vá ở các phiên bản Kubernetes khác nhau. Cần dùng Kubernetes/node runtime đã vá, tránh dùng `subPath` như giải pháp “hạ quyền” cho một hostPath rộng đã không cần thiết từ đầu.

### 3.6. Read-only host logs có thể phù hợp với agent chuyên dụng, không phải app đại trà

Một DaemonSet từ đội platform có thể cần read-only access tới **thư mục log host giới hạn** để thu thập thông tin node. Trường hợp này vẫn phải có **đúng owner/image digest/signer, node affinity, SA/RBAC riêng, host mount allowlist, no registry push key, audit egress và retention**. Không áp dụng exception DaemonSet agent đó cho toàn namespace, và không copy manifest agent vào service xử lý request Internet. Nếu platform hỗ trợ API/OTLP logs an toàn thì ưu tiên **không mount hostPath**.

## 4. Threat model: từ một mount sai đến tác động lên node và cluster

### 4.1. T0 (quyền ban đầu) quyết định mức nghiêm trọng

Một parser public endpoint bị RCE trong Pod có rootful Docker socket khả dụng có khả năng gây **host-level damage** cao hơn nhiều so với một process chỉ có `emptyDir` tạm và một API credential read-only theo tenant. Nhưng không phải cứ thấy socket path là kết luận exploit đã xảy ra: cần kiểm Pod thực sự có mount, process được quyền connect, daemon mode/authorization, network policy và evidence runtime. Hãy phân biệt **exposure**, **capability** và **observed abuse**.

| Thuộc tính | Ví dụ an toàn hơn | Ví dụ rủi ro |
| --- | --- | --- |
| **Actor/T0** | Authenticated service caller, input schema validated | Public upload/webhook không giới hạn dữ liệu |
| **Container runtime config** | Non-root, dropped caps, no host mount | Rootful Docker socket + writable host root path |
| **Host API authority** | Không có runtime socket / privileged APIs | Docker/containerd socket reachable |
| **Host secrets** | Không mount host credentials, dùng scoped projected identity | Host cloud profiles, kubelet PKI, signing key dirs |
| **Cluster identity** | SA không tự mount nếu không cần; least RBAC | `cluster-admin` SA, kubeconfig admin mount |
| **Filesystem scope** | `emptyDir`/PVC theo nhu cầu, ro config | Bind mount `/`, `/var/lib/kubelet`, `/etc` hoặc writable backups |
| **Egress/network** | Service-specific allowlist + telemetry | Full egress từ compromised process/agent |
| **Observability** | Audit mounts/policy/identities/events | Không log ai cấp hostPath hoặc socket |

### 4.2. Dòng tấn công tiềm năng và điểm cắt

```mermaid
flowchart LR
    IN[Untrusted HTTP/file/queue input] --> APP[Compromised container process]
    APP -->|mounted docker.sock + permission| API[Docker daemon control API]
    API --> HOST[Host resources / other workloads]
    APP -->|sensitive read-only mount| SECRET[Host keys and tokens]
    SECRET --> CLOUD[Cloud/cluster API misuse]
    APP -->|writable hostPath| FILES[Host config/data integrity]
    P1[No daemon socket or privileged API] -. blocks path .-> API
    P2[No host sensitive mounts, scoped secrets] -. blocks/reduces path .-> SECRET
    P3[No hostPath, trusted storage provisioning] -. blocks path .-> FILES
    P4[Runtime monitor + audit + IR] -. detect and contain .-> HOST
```

**Đây là mô hình đe dọa khái niệm**, không có payload hay lệnh vượt sandbox. Các đường có thật phụ thuộc permission/mount/backend và host policies; chặn trực tiếp capability nguy hiểm **đáng tin hơn** giả định RCE không bao giờ xảy ra.

### 4.3. Ba nhóm hậu quả khác nhau

1. **Confidentiality:** đọc private keys, cloud/registry credentials, tenant data, container logs, backups hoặc node certs. `readOnly` không ngăn nhóm này.
2. **Integrity:** sửa host files, daemon/container state, workload image/config, log files, persistence hoặc xóa dữ liệu. Mount RW hay quyền Docker API làm tăng rủi ro.
3. **Availability:** thay/xóa containers, corrupt runtime state, làm cạn disk của node bằng hostPath, thay hệ thống giám sát/khả năng recovery, gián đoạn service và egress policy.

Một kiểm soát chỉ giảm **một** loại tác động, ví dụ `:ro` giảm việc sửa file nhưng **không** ngăn exfiltration; `no-new-privileges` giảm setuid escalation trong process nhưng **không** thu hồi quyền gọi daemon; network egress hạn destinations nhưng host socket thường là IPC trên UNIX socket không đi qua NetworkPolicy như TCP egress. Vì thế cần chọn đúng layer.

### 4.4. Vùng rủi ro của build agents khác production app, nhưng vẫn nguy hiểm

CI container thường cần build image, nên nhiều cấu hình cũ mount Docker daemon socket vào runner. Nếu job chạy **untrusted pull-request code**, khả năng gửi Docker API requests có thể khiến untrusted source tác động lên **cả daemon host, các build khác, cached credentials, artefacts và logs**. Chỉ vì tên container là “CI runner” không biến mount thành an toàn. Thiết kế chuẩn là **ephemeral trusted build runner được phân vùng**, không chia daemon/rootful socket với untrusted PRs; tốt hơn là builder rootless/isolated có giới hạn authority và registry credentials scoped.

### 4.5. Host-level networking/namespace cũng có thể vượt ranh giới mount

Ngay cả khi không hostPath, một Pod có `hostPID: true`, `hostIPC: true`, `hostNetwork: true` hoặc `privileged: true` có thể tăng bề mặt tương tác node và các tiến trình/dịch vụ. Khi phát hiện host socket/hostPath, kiểm **đồng thời** các trường đó, Linux capabilities, `allowPrivilegeEscalation`, `runAsUser`, SA/RBAC và seccomp/LSM. Tuy nhiên **không mặc định** một Pod thỏa PSA Restricted sẽ loại mọi rủi ro application secrets/network API; vẫn cần review runtime identity.

## 5. Docker và Compose: tránh anti-pattern và thiết kế mount tối thiểu

### 5.1. Docker Compose anti-pattern để **nhận diện, không triển khai**

```yaml
# KHÔNG CHẠY — minh họa những mount bị cấm trong workload ứng dụng.
# App có thể chạy non-root nhưng vẫn được phơi host control/data resources.
services:
  invoice-api:
    image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro   # CRITICAL: daemon API
      - /root/.ssh:/host-ssh:ro                         # credential exposure
      - /var/lib/kubelet:/host-kubelet:ro               # node identity/state exposure
      - /srv/production-data:/app/data:rw              # host data integrity risk
```

Ở đây `user`, `read_only`, `no-new-privileges`, `cap_drop` vẫn hữu ích nhưng **không xóa đặc quyền** mà socket hoặc host-path mounts cấp thêm nếu filesystem/permissions cho phép. Không dùng các dòng volume trên để kiểm thử production. Với Docker socket, đổi `:rw` thành `:ro` không biến daemon API thành read-only. Với SSH/kubelet credential, `:ro` không ngăn đọc.

### 5.2. Cấu hình Compose an toàn hơn cho một API thông thường

Ứng dụng giả định chỉ cần đọc file config, ghi một thư mục tạm và lưu application data trong volume được quản trị. Không cần biết containers khác đang chạy trên host hoặc cấu hình node.

```yaml
# MẪU THAM KHẢO — cần thay image digest và app entrypoint thực tế.
services:
  invoice-api:
    image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 128
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=64m
    volumes:
      - type: volume
        source: invoice-data
        target: /app/data
      - type: bind
        source: ./lab-config/app.conf
        target: /etc/invoice/app.conf
        read_only: true
    networks:
      - app-net

volumes:
  invoice-data:

networks:
  app-net:
```

**Điều phải hoàn thiện trước deploy:** image digest placeholder và file `./lab-config/app.conf` chưa tồn tại; file config phải **không chứa secret**. Named volume có thể tạo với owner/root và app UID 10001 không ghi được ngay; cần provision **quyền volume ownership đúng** hoặc CSI/storage mechanism phù hợp, không chuyển app sang root hoặc `chmod -R 777`. `tmpfs` không bảo đảm dữ liệu không thể lộ trong process memory/swap/host capture; giới hạn size/retention và quyền vẫn cần. Network tên `app-net` không tự là egress firewall hay user-level ACL.

### 5.3. Đọc file config từ build/image/ConfigMap thay vì mount `/etc` của host

Nếu app cần `app.conf`, có các lựa chọn theo vòng đời:

| Nhu cầu | Lựa chọn phù hợp | Lưu ý |
| --- | --- | --- |
| Config không bí mật, thay cùng release | `COPY` file config vào image đã review | Rebuild/redeploy khi đổi; không bake secrets |
| Config không bí mật, thay theo môi trường | Read-only ConfigMap / curated bind file từ repo lab | ConfigMap không phải Secret, cần naming/versioning |
| Dữ liệu bí mật | Kubernetes Secret/external secret manager/projected identity | Namespace/RBAC/secret lifecycle, app vẫn đọc được secret được cấp |
| File cấu hình host của agent | API log/metrics, owner-provisioned curated single file nếu bất khả kháng | Tránh mount toàn `/etc`/`/root`, cần exception theo node owner |

**Không truyền mật khẩu qua Dockerfile `ARG` hoặc `ENV`** rồi cho rằng đã tránh host mount: secrets có thể nằm trong image history/layers, process environment hoặc CI logs. Với build-time credentials, Docker BuildKit có **secret mounts/SSH mounts** phù hợp lifecycle; với runtime secrets, dùng manager/identity chuyên dụng, không copy toàn bộ `~/.ssh` hay `~/.aws` vào container.

### 5.4. Bind mount chỉ khi có lý do; giới hạn path và quyền

Một container development/test có thể cần đọc một thư mục source **vô hại**. Khi cần bind mount hợp lệ, ưu tiên `--mount type=bind` với source cụ thể, tồn tại sẵn, target cụ thể và `readonly`. Ví dụ **an toàn để thực hành trên thư mục lab tự tạo**:

```bash
# CHỈ trên laptop/sandbox lab mà người học sở hữu.
# Tạo dữ liệu giả, KHÔNG dùng home, root, /etc, /var/lib, /var/run.
mkdir -p ./safe-lab-data
printf 'public-demo-data\n' > ./safe-lab-data/readme.txt

# Image lab được phép pull; chỉ đọc dữ liệu từ path test cụ thể.
# Shell bên trong container không có quyền truy Docker socket.
docker run --rm --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --mount "type=bind,src=$(pwd)/safe-lab-data,dst=/input,readonly" \
  alpine:3.21 \
  cat /input/readme.txt
```

Expected: container hiển thị **nội dung public-demo-data** và thoát. Lệnh này **chỉ là chứng minh mount đọc file lab, không đánh giá đầy đủ security controls**; Docker image tag có thể đổi theo thời gian và máy Docker có thể khác OS. Nếu tổ chức cần reproducibility, pin Alpine image digest được duyệt; nếu host là Windows PowerShell, `$(pwd)` và quoting khác Bash, phải dùng cú pháp tương ứng. Dù mount lab `ro`, **không dùng nó làm tiền lệ** để mount `/root/.ssh` read-only trong app.

### 5.5. Tránh nhầm source path khi dùng `-v` và `--mount`

Theo Docker Docs, `docker run -v <source>:<target>` có thể **tạo một thư mục source mới** trên daemon host khi không tồn tại (tùy ngữ cảnh), còn `--mount type=bind,src=...,dst=...` thường báo lỗi nếu source không có. Điều này quan trọng khi cấu hình bị typo: một mount dự kiến tới file config có thể thành thư mục, gây lỗi app hoặc làm chủ quan về source đã được kiểm. Với production templates, dùng source paths được provision/validate trước, không để PR input tự quyết định absolute host path.

### 5.6. Mount cho phép ghi có thể làm hỏng host hoặc dữ liệu ngoài container

Khi Docker bind mount một thư mục host theo mode mặc định writable, process có quyền filesystem tương ứng có thể sửa nội dung host. Không nhất thiết process phải có UID root nếu file có owner/ACL cho phép. Ngược lại, nếu path không writable với UID mapping hiện tại, lệnh sẽ bị từ chối, nhưng thay đổi `fsGroup`, userns mapping, permissions hoặc container user sau này có thể mở lại. Do đó **một mount không cần thiết phải xóa khỏi cấu hình**, không chỉ dựa vào permission hiện tại làm rào chắn duy nhất.

### 5.7. Không dùng cả thư mục Docker data root như một “cache đơn giản”

Các tool build thường muốn cache layers. Nhưng mount `/var/lib/docker` vào runner/app container có thể làm lộ state/images/volumes và gây corruption khi hai engine cùng sử dụng. Ưu tiên **BuildKit registry cache, dedicated builder cache, named volume được giới hạn hoặc CI workspace riêng**, không chia trực tiếp Docker daemon data root. Tương tự, một containerized application không nên mount host containerd state chỉ để đọc image metadata; dùng **registry read-only API/SBOM inventory service** với identity riêng.

### 5.8. Không dùng `network_mode: host` hoặc `privileged` như cách sửa lỗi mount

Khi bỏ socket, một app có thể mất khả năng gọi `docker ps` hoặc một diagnostic script. Đừng giải quyết bằng `privileged: true`, host network, host PID namespace hoặc bind mount `/`/`/proc` chỉ để tiếp tục script cũ. Cần xác định **nhiệm vụ nghiệp vụ thật sự** (health check, phát hành image, lấy logs, discovery, debugging) rồi chuyển nó tới **hạ tầng quản lý có API/identity hạn quyền**, không trao toàn bộ daemon quyền cho một process nhận input không tin cậy.

## 6. Kubernetes `hostPath`: kiểm soát ngay từ admission, không chỉ ở code review

### 6.1. `hostPath` là mount path trên node được kubelet quản lý

Pod manifest có thể khai báo `spec.volumes[].hostPath.path` và `volumeMounts` tới một path trong container. Kubernetes docs cảnh báo **`hostPath` có nhiều rủi ro**, bao gồm lộ node credentials và runtime sockets, node-dependent behavior, lấp đầy disk mà resource accounting không tính như ephemeral storage thông thường. `hostPath` là escape hatch cho các tác vụ node-level được tin cậy, **không phải volume mặc định cho một web API**.

### 6.2. Anti-pattern `hostPath` Docker socket — KHÔNG APPLY

```yaml
# KHÔNG APPLY — chỉ dùng để review static anti-pattern.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-socket-demo
  namespace: security-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/demo/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: docker-api
          mountPath: /var/run/docker.sock
          readOnly: true
  volumes:
    - name: docker-api
      hostPath:
        path: /var/run/docker.sock
        type: Socket
```

**Vấn đề:** path `hostPath` trỏ Docker daemon socket trên node; `readOnly: true` không tạo API method-level authorization. Nếu node **không chạy Docker Engine** (nhiều Kubernetes nodes dùng containerd/CRI-O), path này có thể không tồn tại; đó là lỗi hoặc thiếu khả dụng, **không phải cơ chế bảo mật chủ động**. Một manifest khác có thể mount containerd/CRI socket thay Docker; policy phải bao phủ **tất cả hostPath/CRI sockets**, không chỉ chuỗi `docker.sock`.

### 6.3. Pod Security Standards: Baseline/Restricted cấm hostPath

Kubernetes **Pod Security Standards (PSS)** gồm `Privileged`, `Baseline`, `Restricted`. Theo tài liệu, **Baseline và Restricted không cho phép `spec.volumes[*].hostPath`**, và Restricted thêm các yêu cầu như run non-root, seccomp phù hợp, không privilege escalation, capabilities drop và giới hạn loại volume. **Pod Security Admission (PSA)** có thể áp dụng mức này ở namespace bằng `enforce`, `audit`, `warn`. `enforce` dùng để từ chối Pod vi phạm, còn `audit`/`warn` **không phải chặn triển khai**.

Ví dụ thao tác **chỉ trong namespace lab được cho phép quản lý**:

```bash
# Kiểm current context trước khi thay namespace labels.
kubectl config current-context
kubectl get namespace security-lab --show-labels

# Chỉ được thay nhãn nếu được platform owner cho phép.
# Lệnh này có thể làm Pods mới không được admit nếu chưa đáp ứng Restricted.
kubectl label namespace security-lab \
  pod-security.kubernetes.io/enforce=restricted --overwrite

kubectl get namespace security-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
```

**Không áp trên production namespace** chỉ để thử; bật `enforce` có thể làm các Pods mới/updates bị chặn nếu securityContexts hiện tại không phù hợp. PSA áp trên request/admission; Pods đang chạy trước đó **không tự bị xoá**. Kiểm policy coverage cho namespaces opt-out, version pin và chủ sở hữu DaemonSet ngoại lệ.

### 6.4. Một Deployment không hostPath, dùng volume đúng mục đích

```yaml
# MẪU THAM KHẢO — image digest và ConfigMap/PVC phải provision trước.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/finance/invoice-api@sha256:REPLACE_WITH_VALID_DIGEST
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
            - name: app-config
              mountPath: /etc/invoice-config
              readOnly: true
            - name: app-data
              mountPath: /app/data
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
        - name: app-config
          configMap:
            name: invoice-config
        - name: app-data
          persistentVolumeClaim:
            claimName: invoice-data
```

Không có `hostPath`, Docker socket hay rootful runtime API. Tuy nhiên **đây chưa phải bản triển khai dùng được**: cần image digest có thật, ConfigMap `invoice-config`, PVC `invoice-data`, quyền filesystem của UID 10001, readiness/liveness probes, Service, DB/secret access và network policy phù hợp. PVC không tự cho app quyền đọc/ghi ngoài dữ liệu cần; review StorageClass/CSI encryption, sharing modes, backup và tenant isolation. Hạn chế quyền SA vẫn cần: `automountServiceAccountToken: false` chỉ bỏ một đường token tự mount, không chứng minh ứng dụng không còn credentials nào khác.

### 6.5. Không được nhầm mountPath **bên trong** với hostPath **bên ngoài**

`volumeMounts[].mountPath: /var/run/docker.sock` có thể là một path trùng tên nhưng **nguồn volume** không phải Docker socket (ví dụ một `emptyDir` file trong lab). Ngược lại Docker runtime socket có thể được mount vào `/host-api/control.sock`, nên chỉ kiểm container target path là chưa đủ. Policy phải xem **`spec.volumes[].hostPath` và toàn bộ `volumeMounts` map theo `name`**, cùng những API endpoints qua env/network. Chỉ một regex kiểm `mountPath == '/var/run/docker.sock'` là dễ bỏ sót.

### 6.6. Image signature và SBOM không xác nhận cấu hình host mount

CI có thể ký một OCI image có `USER 10001` và scan sạch CVEs, nhưng khi Deployment tạo `hostPath` socket, **quyền runtime khác hoàn toàn**. Cần scan/validate manifest/admission policy cùng với image signature, SBOM/CVE scan và cluster RBAC. Tình trạng “image trusted” là điều kiện cần cho supply chain, **không tự là “Pod trusted”**.

## 7. Chính sách admission để chặn `hostPath` từ trước khi Pod chạy

### 7.1. Ưu tiên Pod Security Admission trước khi tự viết nhiều rule

Nếu namespace chứa workload ứng dụng thông thường, **PSA `restricted` ở mode `enforce`** đã cung cấp cơ chế nền tảng để từ chối hostPath, privileged containers, host namespaces và các cấu hình khác bị PSS cấm. **Không nên tạo thêm hàng chục regex policy riêng** rồi vô tình cho phép `hostPath` vì một trường alias không được kiểm. Dù vậy PSA namespace-based có thể có **exemptions**, một số workload node-level phải ở namespace tách biệt, và mỗi tổ chức cần đánh giá mode (`enforce`/`warn`/`audit`) cùng chính sách cụ thể.

### 7.2. ValidatingAdmissionPolicy CEL bổ sung ở cluster được hỗ trợ

Kubernetes **ValidatingAdmissionPolicy (VAP)** có thể kiểm admission với **Common Expression Language (CEL)**; API v1 có trên các phiên bản Kubernetes hiện đại có tính năng tương ứng. Một chính sách **minh họa** chặn mọi `spec.volumes[*].hostPath` ở Pod `CREATE/UPDATE`:

```yaml
# CHỈ minh họa; kiểm Kubernetes version và quyền trước khi áp.
# Policy phải được Binding thì mới enforce cho requests match.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: deny-hostpath-app-pods.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: '!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))'
      message: 'hostPath volumes are not allowed for application Pods'
```

Gắn Binding chỉ cho namespace lab có label đã được quản trị:

```yaml
# CHỈ minh họa; namespace phải gắn label do platform owner duyệt.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: deny-hostpath-app-pods-lab.example.com
spec:
  policyName: deny-hostpath-app-pods.example.com
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/no-hostpath: "enforced"
```

**Điều kiện quan trọng:**

- Không có `Binding` phù hợp thì policy không enforce cho Pod; chỉ tạo Policy YAML trong Git chưa đủ.
- Scope này kiểm **Pod CREATE/UPDATE** chứ không tự validate mỗi nested `Deployment.spec.template` khi Deployment được lưu; controller sẽ gặp lỗi tạo Pod nếu template có hostPath. Tổ chức có thể dùng thêm policy cho templates/Helm/Kustomize trong CI để báo sớm.
- Namespace label và binding có thể bị người có quyền cao sửa; cần **RBAC bảo vệ labels, VAP/Binding và policy repo**, tránh app developer tự gỡ protection.
- `failurePolicy: Fail` hướng tới fail-closed khi biểu thức/policy evaluation lỗi; vẫn cần test admission behavior theo API version, apiserver rollout và exclusions.
- Policy cấm **mọi** hostPath, không chỉ Docker socket, nên rất phù hợp application namespaces. Nếu có daemon agents cần hostPath, đặt chúng ở **namespace/node pool/role được quản trị riêng**, không tạo exception broad cho toàn cluster.
- VAP không tự kiểm **Docker socket qua TCP, ConfigMap bí mật, remote API credentials hoặc CSI volume driver backend**; cần các controls khác.

### 7.3. Không chỉ chặn một literal `docker.sock` path

Một rule như `deny path == '/var/run/docker.sock'` bỏ sót `/run/docker.sock`, containerd/CRI-O sockets, host root path, symlinks, socket được mount tới target khác hoặc Docker remote TCP endpoint. Vì vậy policy ứng dụng tốt hơn là **deny toàn bộ `hostPath` theo `spec.volumes`**, đồng thời giới hạn privileged/host namespace/capabilities, image registry trusted và egress/credentials. Chỉ có các **exception được duyệt với exact node agent scope** mới cần policy bổ sung dạng allowlist cho path, mode, mount propagation và service identity.

### 7.4. PSS Restricted khác policy kiểm Docker socket thực tế

| Kiểm soát | Có thể chặn | Giới hạn |
| --- | --- | --- |
| PSS Baseline `hostPath` prohibition | Pod khai `spec.volumes.hostPath` | Không biết Docker daemon có remote TCP API/credential riêng |
| PSS Restricted | Thêm hạn privilege, UID/capabilities/seccomp/volume types | Không kiểm nội dung Secret/configMap hoặc image vulnerabilities |
| VAP CEL deny hostPath | Pod CREATE/UPDATE match Binding | Không tự chặn Pod đã tồn tại trước policy |
| Kyverno/Gatekeeper templates | Có thể kiểm Pod/controller template, image/policy theo cấu hình | CRD/schema/version/exemptions khác, cần QA riêng |
| CI IaC static check | Phát hiện YAML/Helm render chứa hostPath trước deploy | Có thể bỏ sót manifest do controller/operator tạo runtime |
| Runtime inventory/alerts | Phát hiện Pod thực tế đang có mount/socket | Không ngăn exploit nếu chỉ cảnh báo sau khi đã chạy |

### 7.5. Admission webhook và `failurePolicy` có rủi ro vận hành

Nếu một policy engine phụ thuộc mạng/registry/CA hoặc webhook đang down, `failurePolicy: Ignore` có thể cho Pods không được xác thực chạy; `Fail` có thể làm rollout gián đoạn. Cần **quan sát apiserver/admission latency, HA policy service, caches có TTL, rollback và IR runbook**. Không dùng availability như lý do để tắt toàn bộ check hostPath vĩnh viễn; có thể có emergency exception **đúng workload, owner, thời hạn và compensating controls**.

### 7.6. Admission dry-run không thay thế runtime test

`kubectl apply --dry-run=server` có thể kích hoạt **một phần các kiểm tra admission** tùy admission controllers và side-effect declarations; nó không tạo Pod chạy thật hoặc chứng minh mọi policy runtime đã enforce. Với `hostPath` bị cấm bởi PSA/VAP, dry-run nên trả lỗi tương ứng khi policy được áp; nếu request không match namespace/labels, có thể qua dù policy vẫn hoạt động đúng cho namespace khác. **Không kết luận cluster an toàn** chỉ từ một lần `dry-run=server` pass trên manifest lành tính.

### 7.7. Regression policy khi cluster version thay đổi

Hãy dùng fixtures với `hostPath` socket, `/etc`, `/var/lib/kubelet`, một volume `emptyDir` hợp lệ, PVC, ConfigMap và Secret; test mỗi phiên bản Kubernetes/admission plugin được triển khai. Kiểm nếu Pod Security `restricted` đổi các trường allowed/requirements theo version và audit những namespace exempt. **Existing Pods và controller-generated Pods** phải được đánh giá riêng, nhất là DaemonSets/Operators tạo Pod với securityContext/mount khác mong đợi.

## 8. Điều tra/audit an toàn bằng Docker và Kubernetes metadata

### 8.1. Audit Docker containers đang chạy — **không chạm API tạo container**

Trên host Docker **do đội quản trị sở hữu**, có thể dùng read-only metadata inspection. Nhớ rằng bản thân người chạy `docker` có daemon permissions rất cao; chỉ cho **nhân sự được ủy quyền** thực hiện. Không cấp socket vào app chỉ để chạy lệnh audit sau:

```bash
# CHỈ dành cho admin/trusted inventory job trên host/CI phù hợp.
# Lệnh liệt kê local Docker containers; KHÔNG ghi hoặc tạo containers.
docker ps --format '{{.ID}} {{.Names}} {{.Image}}'

# Chọn một CONTAINER_ID đã được phân quyền xem.
docker container inspect "$CONTAINER_ID" \
  --format '{{json .Mounts}}' \
  | jq '.[] | {Type, Source, Destination, RW, Propagation}'
```

Ở đây `.Mounts` là metadata mount thực tế Docker biết; `RW: false` chỉ nói mount không cho ghi theo mode đó, **không chứng minh** nội dung có thể đọc là không nhạy cảm hoặc socket API bị hạn verbs. Nếu xuất toàn bộ `docker inspect` có thể chứa môi trường, labels, networking và config paths nhạy cảm; chọn **những trường cần thiết** và áp access control cho kết quả.

### 8.2. Đọc Compose config hiệu dụng thay vì chỉ một fragment

Docker Compose có thể combine nhiều files, environment interpolation và overrides. Một `compose.yaml` có vẻ không mount socket nhưng `compose.override.yaml` được load trong CI có thể thêm volumes. Trên **repo/workspace được phép đọc**, dùng `docker compose config` để xem cấu hình được merge:

```bash
# CHỈ chạy trong repo lab/được phép; có thể biểu diễn env-substituted values.
# Không post toàn output ra public CI logs nếu có environment secrets.
docker compose config --format json \
  | jq -r '
      .services | to_entries[]
      | .key as $service
      | (.value.volumes // [])[]
      | [ $service,
          (.type // "unknown"),
          (.source // ""),
          (.target // ""),
          (.read_only // false) ]
      | @tsv
    '
```

Shape của JSON volumes có thể khác giữa Compose versions/normalization; unit test adapter với **đúng Docker Compose version** của pipeline. Nếu lệnh parse lỗi hoặc volumes output rỗng vì schema thay đổi, **không tự báo zero unsafe mounts**. Kết hợp với metadata thực tế từ `docker inspect` và các runtime CLI options được runner sử dụng.

### 8.3. Inventory Kubernetes Pods dùng `hostPath`

Trên cluster được cấp quyền list Pods (không đọc Secret values), một command bằng `kubectl`/`jq`:

```bash
# READ-ONLY metadata; yêu cầu quyền list Pods toàn cluster.
# Nếu không có quyền, chỉ list namespace được phép bằng -n.
kubectl get pods -A -o json \
  | jq -r '
      .items[] as $pod
      | ($pod.spec.volumes // [])[]
      | select(.hostPath != null)
      | [ $pod.metadata.namespace,
          $pod.metadata.name,
          .name,
          (.hostPath.path // ""),
          (.hostPath.type // "UNSPECIFIED") ]
      | @tsv
    '
```

Đây là inventory **Pod đã được tạo**, không bao phủ mọi Deployments/DaemonSets/CronJobs đang có templates nhưng chưa tạo Pod. Kết quả có thể bao gồm **trusted node agents** đã có exception; không tự xoá chúng. **Path listing có thể nhạy cảm** (ví dụ tên thư mục khách hàng), chỉ đưa vào artifact/CMDB được cấp quyền; không dump ra public CI output.

### 8.4. Map volume name với `volumeMounts` và đọc mode/propagation

Để đánh giá một Pod, cần nối `spec.volumes[].name` với `spec.containers[].volumeMounts[].name` (và init/ephemeral containers khi có). Ví dụ chỉ đọc từ một Pod đã được phép kiểm:

```bash
kubectl -n security-lab get pod "$POD_NAME" -o json \
  | jq '{pod: .metadata.name,
         volumes: [(.spec.volumes // [])[] |
                   {name, hostPath: (.hostPath // null)}],
         containers: [(.spec.containers // [])[] |
                      {name,
                       mounts: [(.volumeMounts // [])[] |
                                {name, mountPath, readOnly, mountPropagation}]}]}'
```

`readOnly` có thể **không được ghi** và default thường là `false`; trong jq output `null` không phải `true`. Với `hostPath`, cần xem **trên node nào Pod chạy** (`spec.nodeName`) và policy exception của node pool. Một volume có thể được mount bởi nhiều containers với modes khác nhau; đánh giá **từng consumer**, không chỉ `volumes` object.

### 8.5. Kiểm running container imageIDs và identity song song

Một Pod có hostPath nhạy cảm còn có thể chạy image **chưa được ký/scan**, UID 0, SA quá quyền hoặc privileged. Audit tối thiểu nên nối `namespace`, `pod`, `node`, image refs/digests, `serviceAccountName`, `hostPID/IPC/Network`, `securityContext`, volume names, mount paths, read-only, LSM/seccomp và exception ID. **Không coi một digest image trusted là chứng cứ mount an toàn**; build supply-chain và runtime authorization là hai layers.

### 8.6. Không gọi những lệnh audit từ bên trong chính app Pod

Nếu app không cần Docker/CRI API, cách tốt nhất là **không có socket trong Pod**. Việc cho app chạy `docker ps` để “inventory” biến ứng dụng thành một principal có host management authority; thay bằng trusted inventory agent **được platform owner quản trị**, có output tối thiểu và **không exposé raw daemon credentials tới app**.

### 8.7. Detect paths bằng semantics, không chỉ string search

Static `grep docker.sock` trong Git là kiểm tra nhanh nhưng không thấy: socket containerd/CRI-O, remote Docker endpoint, symlinks, OCI runtime sidecar proxy, Helm templating, Kubernetes operators, container `/var/run/` mount alias hoặc daemon data-root path. Cần phối hợp **manifest rendering, schema-aware policy, cluster inventory và host/network API audit**. Đừng tự khai “0 unsafe host mounts” khi scanner không đọc hết clusters/namespaces/templates.

## 9. Không mount Docker socket để build image trong CI: các kiến trúc thay thế

### 9.1. Đầu tiên xác định CI job cần **build** hay cần **quản trị host**?

Một ứng dụng có thể yêu cầu chức năng như “build OCI image”, “đẩy lên registry”, “kiểm tra image signature” hoặc “khởi tạo test services”. Những nhu cầu đó **không nhất thiết đòi quyền gọi rootful Docker daemon của host chạy nhiều công việc khác**. Phân tách:

| Nhiệm vụ | Có nhất thiết cần host Docker socket? | Hướng thiết kế an toàn hơn |
| --- | --- | --- |
| Build Dockerfile thành OCI image | **Không** | Isolated BuildKit (rootless nếu phù hợp), managed builder hoặc daemonless/remote builder có authority hạn chế |
| Scan vulnerability/SBOM image | **Không** | Registry read-only Trivy/Grype/Syft, scan OCI archive theo tool support |
| Push image lên registry | **Không** | Registry client/API với token **chỉ push đúng repo**, artifact provenance/signing gates |
| Pull/verify signature, SBOM, provenance | **Không** | Cosign/Notation/registry API read-only, signer identity policy |
| Run integration tests có containers | Không nhất thiết host-shared socket | Ephemeral isolated runner/VM, per-job rootless Docker/Podman khi được duyệt, managed test environment |
| Liệt kê trạng thái workload Kubernetes | **Không** | Kubernetes API với ServiceAccount/RBAC read-only theo namespace |
| Thu Docker daemon events | Có thể dùng trusted host agent | Agent riêng với authorization/host owner và cơ chế output tối thiểu, không cấp cho app |
| Thay đổi host container runtime | Đây là thao tác platform admin | Tách service quản trị với authentication/authorization/audit; không tích hợp trong web app |

**Một lệnh `docker build` dùng Docker CLI trên CI runner host** có thể được platform quản trị như một privileged operation, nhưng điều đó **khác** với mount **cùng rootful socket** vào một container chạy untrusted PR/app. Mục tiêu là **không trao quyền host daemon tới principal không tin** và tách build from deploy.

### 9.2. BuildKit có thể chạy như builder riêng, không dùng host Docker socket của app

BuildKit là toolkit build OCI images với `buildkitd` và `buildctl`. Rootless mode có thể vận hành daemon dưới **user không có quyền root host** trong user namespace, tùy kernel, storage driver và RootlessKit prerequisites. Một ví dụ minh họa qua builder đã được **platform owner provision**, không yêu cầu mount `/var/run/docker.sock` vào application workload:

```bash
# Chỉ trên builder LAB được cấp quyền đã provision/rootless setup sẵn.
# BUILDKIT_HOST trỏ tới socket của buildkitd riêng, KHÔNG phải Docker daemon host.
export BUILDKIT_HOST='unix:///run/user/1001/buildkit/buildkitd.sock'

# Inspect builder availability bằng buildctl version/help trước khi build.
buildctl --version

# Build Dockerfile từ context hiện tại; xuất OCI artifact archive trong lab.
# Tham số archive output cần kiểm version/buildkit setup của runner.
buildctl build \
  --frontend dockerfile.v0 \
  --local context=. \
  --local dockerfile=. \
  --output type=oci,dest=./lab-image.oci.tar
```

Điều kiện: `buildkitd` phải thực sự chạy và socket thuộc **builder identity được cấp quyền**, source directory của job là sandbox không chứa secrets, output path được phép và có đủ disk. Có thể chọn **registry output** thay archive để giảm artifact I/O, nhưng push credentials phải scoped và không lộ trong CLI/logs. Không mô tả `--output type=oci` như bằng chứng vulnerability scan/signature; sau build phải **scan/SBOM/verify/push/sign** đúng policy và ghi digest/arch.

**Cảnh báo rootless:** Rootless BuildKit vẫn cần một số kernel/userns/filesystem/network capabilities; các ví dụ `moby/buildkit:rootless` trong tài liệu upstream có thể gợi ý `seccomp=unconfined`/AppArmor tweaks hoặc `--privileged` cho một số môi trường. **Không copy nguyên flags bỏ sandbox** vào untrusted multitenant CI; cần review kernel/runtime version, userns restrictions, node isolation và target security requirements. Một builder **chuyên dụng/ephemeral VM** có thể phù hợp hơn một rootless builder phải bỏ nhiều controls trên shared node.

### 9.3. Buildah/Podman rootless là phương án, nhưng cần đánh giá môi trường

Các hệ công cụ như **Buildah/Podman** có thể build/run OCI artefacts theo rootless user namespace mà không dựa trên **shared rootful Docker daemon socket**. Tuy nhiên chúng vẫn thao tác filesystem, namespaces, registry credentials và cache dưới user/runner identity, nên không mặc định vô rủi ro. Các điều kiện cần kiểm: subordinate UID/GID mappings, storage driver, kernel, seccomp/SELinux, build cache isolation, CI PR trust, network egress và credential scope. Không chọn công cụ chỉ dựa vào quảng cáo “daemonless = sandbox tuyệt đối”.

### 9.4. Docker-in-Docker (DinD) không đồng nghĩa tách biệt hoàn toàn

Một số CI dùng Docker daemon **bên trong một service container** thay vì bind host Docker socket. Kiểu này có thể cô lập **API daemon khỏi host daemon** ở một số kiến trúc, nhưng DinD thường đòi privileged hoặc quyền/kernel features đặc biệt, và có thể tạo rủi ro **node-level kernel/shared host**. Nếu DinD dùng `privileged: true` trên node shared chạy untrusted jobs, **rủi ro vẫn cao**. Điều cần thiết là **ephemeral VM/node isolation, rootless constraints nếu khả thi, không giữ sensitive host mounts/credentials** và security review.

| Mô hình CI | Điểm mạnh | Rủi ro còn lại cần kiểm |
| --- | --- | --- |
| Host rootful Docker socket bind vào job | Thuận tiện, nhanh | **Không phù hợp untrusted jobs**, host-level daemon authority |
| DinD privileged trong shared Kubernetes node | API daemon riêng cho job | Privileged node attack surface, kernel sharing, credentials/mounts |
| Dedicated ephemeral VM + Docker daemon | Ranh giới VM, dễ reset state | Host/VM breakout, network permissions, VM image hardening, secrets |
| Rootless BuildKit trên dedicated builder | Không cần rootful Docker socket, user namespace isolation | Kernel/userns limitations, build source escape, cache/registry auth |
| Managed trusted build service | Tách build runtime khỏi app/Kubernetes nodes | Vendor IAM, provenance quality, builder trust, network/data exposure |
| Registry-based scanner job | Không cần container engine host API cho SCA | Registry credentials, scanner supply chain và DB freshness |

### 9.5. Giới hạn CI PR trust và release authority

Một pull request từ fork có thể chứa **Dockerfile, build scripts hoặc test code** do attacker điều khiển. Kể cả không mount Docker socket, nếu runner được cấp production registry push credential, signing key, cloud token hoặc full egress tới internal services thì rủi ro vẫn lớn. Thiết kế:

1. **Untrusted PR job** chỉ build/test trong isolated ephemeral environment, không có production signing/push credentials.
2. **Protected release job** có branch/tag approvals và identity được tin, dùng scoped registry token/KMS permissions, pin base/dependencies và tạo SBOM/provenance.
3. Chỉ promotion **digest đã được approve**, CI/workflow identity có thể xác minh độc lập; không cho PR sửa policy/secret mount rules rồi tự approve.
4. Build cache không dùng chung writable giữa trusted release và untrusted PR nếu có thể bị cache poisoning; bật content validation và cache ownership/versioning.
5. Scan **final image digest** và run integration/security regression, không chuyển thẳng kết quả build trong PR thành release.

### 9.6. Build-time secret mount khác runtime socket mount

Dockerfile BuildKit hỗ trợ `RUN --mount=type=secret`/`type=ssh` để sử dụng secret/SSH agent **trong một bước build cụ thể** mà không bake secret vào image layer theo thiết kế thông thường. Đó là công cụ **quản trị secret trong build**, không phải lý do mount private host dirs hoặc `/var/run/docker.sock` vào runtime app. Ví dụ Dockerfile có cú pháp minh họa:

```dockerfile
# syntax=docker/dockerfile:1
# Demo concept: chỉ trong trusted builder, secret ID được provision bên ngoài.
FROM alpine:3.21

# Dữ liệu bí mật có thể được đọc trong đúng RUN step, không để lại
# literal key trong Dockerfile và không COPY nó vào final layer.
# KHÔNG in nội dung secret vào logs hoặc generated artifacts.
RUN --mount=type=secret,id=package_token,target=/run/secrets/package_token \
    test -r /run/secrets/package_token

CMD ["/bin/sh", "-c", "echo 'lab-only image'; sleep 1"]
```

**Không dùng ví dụ này cho production Dockerfile** vì base tag chưa pin digest và lệnh chỉ là kiểm thử file secret tồn tại; build system phải cung cấp secret qua cơ chế đã duyệt và đảm bảo process/build steps không log/ghi tràn secret vào output/cache. Private key ký image nên được quản lý bởi KMS/CI signing service sau build, không copy vào Dockerfile/OCI image.

### 9.7. Docker CLI qua SSH/mTLS: dùng đúng chỗ, không làm app thành admin

Trong một **trusted operations workstation**, Docker có thể dùng remote SSH context hoặc mTLS daemon endpoint. Đây là cách bảo vệ **transport/authentication** của operator hợp lệ, **không phải cách phân quyền app untrusted**. Nếu app Pod có private client certificate được daemon tin toàn quyền, quyền host-level vẫn có thể được trao qua mạng. Vì vậy cần giới hạn **identity, endpoint reachability, authorization plugin/proxy API allowlist, audit và release scopes**.

Lệnh tham khảo **chỉ kiểm context trong môi trường được phép** (không cần mount socket vào app):

```bash
# Trên máy của operator được cấp quyền, CHỈ xem metadata context.
docker context ls
docker context show

# Không chia sẻ DOCKER_HOST/SSH client private key/mTLS cert với app Pod.
# Tránh in những biến môi trường chứa token khi debug.
```

### 9.8. Kết luận kiến trúc CI

**Không phải mọi builder đều an toàn**; nhưng việc build image **không yêu cầu** trao rootful Docker control socket cho untrusted app/runner. Sự thay thế tốt nhất tùy threat model và platform: **CI managed/isolated builder, rootless BuildKit/Buildah nếu đáp ứng policy, dedicated ephemeral VM hoặc build service bên ngoài cluster**. Mọi lựa chọn vẫn cần kiểm builder image, network, container privileges, secrets, cache, signer identity, registry roles và runtime Pod policy.

## 10. Thu thập log và observability mà không cấp quyền Docker daemon cho app

### 10.1. “Chỉ để xem logs” là lý do chưa đủ cho mount socket

Một ứng dụng muốn đọc logs containers khác có thể được thiết kế sai thành sidecar `docker logs` qua `/var/run/docker.sock`. Đây là **quyền quản trị daemon vượt mức** so với nhu cầu đọc một log stream. Tùy platform, có thể dùng Kubernetes **Pod logs API** với RBAC hẹp, stdout/stderr collector, OpenTelemetry, metrics endpoints, journal forwarding hoặc platform-managed logging agents. Không nhất thiết cho code ứng dụng truy Docker API.

### 10.2. So sánh các lựa chọn thu log

| Mục tiêu | Cách triển khai phù hợp hơn | Rủi ro/điều kiện |
| --- | --- | --- |
| App ghi logs cho chính nó | Ghi stdout/stderr; orchestrator log pipeline xử lý | Không ghi secrets, retention/quota, đúng app context |
| Xem logs một Pod/namespace | Kubernetes logs API với RBAC `pods/log` đúng scope | API tokens/permission không vượt mức, audit reads |
| Thu logs từ node | Platform-managed DaemonSet log agent có read-only curated path khi bất khả kháng | Exception hostPath, restricted node/service identity, monitor exfil |
| Thu structured traces/metrics | OTLP/OTel collector hoặc managed telemetry gateway | Authn/TLS, egress allowlist, cardinality/PII control |
| Dùng Docker events từ host Engine | Trusted node agent trên host với minimum API authorization | Socket/API rất nhạy cảm; không chạy trong app container |
| Kiểm scanner/SBOM của images | Registry API read-only + signatures/scan tools | Không cần Docker socket; credential scope và DB trust |

### 10.3. Kubernetes `pods/log` RBAC không tự là quyền đọc tất cả logs

Một ServiceAccount có thể được cấp `get` trên `pods/log` tại **namespace cụ thể** nếu thực sự cần; không cần `cluster-admin`. Nhưng log có thể chứa **PII/API tokens** do ứng dụng ghi nhầm, nên quyền đọc logs vẫn nhạy cảm. Với một frontend web app thông thường, **không nhất thiết cấp Kubernetes API token** để app tự xem logs; tốt hơn là telemetry pipeline chung với owner/audit riêng.

Ví dụ Role **mang tính khung để hiểu resource**, chưa phải bản thiết kế RBAC hoàn chỉnh:

```yaml
# Lab example; chỉ áp nếu có service account và nhu cầu được duyệt.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-logs-reader
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

Role này chỉ có hiệu lực nếu có **RoleBinding** tới identity cụ thể, và quyền trên `pods/log` có nuances theo API resourceNames/pods; test bằng `kubectl auth can-i`/negative cases đúng principal mà **không đọc secrets**. Đừng cấp RoleBinding cho service account của mọi Pods trong namespace; service ứng dụng không đọc log của workloads khác trừ khi business requirement rõ.

### 10.4. DaemonSet hostPath ngoại lệ phải được review như một trusted node agent

Một log agent thường cần read-only host logs hoặc journald socket; nhưng **không có lý do mặc định** để nó nhận luôn Docker/containerd control socket, kubelet PKI, `/etc/shadow`, full host root hoặc quyền registry push. Nếu vẫn cần một hostPath cụ thể:

- **Namespace và service account riêng**, admission exemption hẹp, node selectors/tolerations đúng node agents.
- Exact path allowlist, read-only mount cho **dữ liệu chỉ đọc**, không dùng API socket nếu có phương án không cần.
- UID/GID/caps/seccomp/LSM tối thiểu theo runtime requirements; không bật privileged hàng loạt.
- Output logs qua TLS/identity đã duyệt, redact/token/PII controls và retention.
- Agent image digest signed/scanned, provenance và update cadence rõ; không để source image `:latest` bất kỳ.
- Audit config/mount paths và trường hợp drift, định kỳ review exception/expiry.

**Exception đáng tin** là trường hợp cần thiết được bảo vệ và kiểm chứng, không phải “DaemonSet thì miễn khỏi mọi chính sách”.

### 10.5. Kubernetes Pod logs khác Docker daemon API

`kubectl logs` gọi Kubernetes API/kubelet flow theo permissions, không yêu cầu người dùng truy cập host Docker socket. Nhưng cũng không có nghĩa Kubernetes API token vô hại; token có thể cấp quyền đọc logs hoặc nhiều resources khác nếu RBAC rộng. Đánh giá **cả hai loại control planes** theo principle of least authority và không mount credentials của một control plane vào app chỉ để lấy convenience.

### 10.6. Audit host access bằng telemetry không cấp Docker socket cho workload

Các hệ như eBPF/LSM audit, CNI flow logs hoặc node security agents có thể báo **quá trình nào mở UNIX socket, access hostPath, tạo container hoặc chạy privileged Pods**, theo capabilities và privacy policy của platform. Triển khai **node agent do platform quản trị**, với image/CI signer đáng tin và quyền hẹp trong khả năng runtime; nếu eBPF agent cần kernel capabilities/root, đó là **exception có mức độ nhạy cảm cao** và phải được review. Không coi “có runtime security agent” là lý do để app Pod tự mount `/proc` host hoặc `/var/run/docker.sock`.

## 11. Lab A — Docker bind mount **chỉ với dữ liệu giả** và kiểm chứng read-only

### 11.1. Điều kiện an toàn trước khi thực hành

Lab này nhằm cho thấy một bind mount **là nguồn quyền thật** và `readonly` có tác dụng với **file** trong phạm vi mount, không phải test Docker socket. Cần một máy Docker lab được phép sử dụng; người học có quyền chạy Docker trên máy đó nhưng **không gắn socket vào container**. Không làm trên production node/CI runner hay thư mục chứa credentials. Nếu user không được cấp Docker access, chỉ thực hiện **review trên giấy** và ghi `NOT_RUN`.

Tất cả path ví dụ dùng thư mục **`./safe-lab-data`** tại working directory đang kiểm soát; không dùng `/etc`, `/root`, `/var/lib`, `/var/run`, home credentials hoặc shared business data. Trước khi bắt đầu, kiểm người dùng đang ở đúng thư mục test, Docker context chỉ tới lab daemon, không tới remote prod:

```bash
# Bash/Linux trong thư mục lab không chứa dữ liệu thật.
pwd
docker context show
docker version --format '{{.Client.Version}}'

# Nếu context không được nhận diện là LAB, DỪNG, không chạy docker run.
mkdir -p ./safe-lab-data
printf 'public-demo-data\n' > ./safe-lab-data/readme.txt
```

`docker context show` chỉ in tên context, **không chứng minh** endpoint bên dưới chắc chắn là lab; kiểm ownership/endpoint theo quy trình của team. Tránh in toàn bộ `docker info` hoặc `docker context inspect` vào public log nếu có thông tin mạng/identifiers nhạy cảm.

### 11.2. Positive test: chỉ đọc file giả đã cho phép

```bash
# Không mount control sockets hoặc thư mục host nhạy cảm.
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount "type=bind,src=$(pwd)/safe-lab-data,dst=/input,readonly" \
  alpine:3.21 \
  cat /input/readme.txt
```

Kỳ vọng nội dung `public-demo-data` xuất hiện và process kết thúc. Không có Docker API socket được mount. **Đây không phải security scan cho image alpine**: cần pin digest/scan/verify signer theo release policy nếu đưa image vào môi trường nhạy cảm. Quyền uid/gid của thư mục test phải cho phép đọc file, nếu không `Permission denied` là lỗi quyền dữ liệu, không chứng minh sandbox tự an toàn.

### 11.3. Negative test an toàn: không thể ghi vào read-only test bind mount

```bash
# Chỉ cố ghi file mới vào THƯ MỤC TEST giả, không phải host sensitive path.
# Nếu lệnh trong nhánh if ghi thành công, negative test phải FAIL.
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount "type=bind,src=$(pwd)/safe-lab-data,dst=/input,readonly" \
  alpine:3.21 \
  sh -c 'if printf test > /input/should-not-exist.txt 2>/dev/null; then echo UNEXPECTED_WRITE; exit 1; else echo WRITE_DENIED_AS_EXPECTED; fi'
```

Expected: `WRITE_DENIED_AS_EXPECTED` và không xuất hiện file `should-not-exist.txt` trong thư mục lab. **Kiểm tiếp ở host** rằng file không tồn tại, nhưng không dùng bài test này làm bằng chứng mọi submount/special sockets đều bị vô hiệu hóa. `readOnly` có ý nghĩa đối với **filesystem write**; **không** giải quyết **data exfiltration** từ các file được đọc hoặc **API calls** qua socket nếu được phép.

### 11.4. Tại sao không làm cùng test với Docker socket?

Một thao tác “negative test” như cố gọi Docker API qua mounted socket hoặc tạo container mới có thể làm thay đổi **host daemon** ngoài ý định nếu permissions cho phép. Không cần tạo tình huống nguy hiểm đó để học: review Docker docs, manifest/Compose mounts và socket permissions ở môi trường **chỉ kiểm metadata** đủ để kết luận **không được cấp socket cho app**. Bài tập nên chặn ở **policy/admission** chứ không chứng minh khả năng tấn công host.

### 11.5. Đọc metadata mount trên container lab khác (nếu có)

Với container do team lab provision và cho phép inspect:

```bash
# CONTAINER_ID được chọn từ container LAB đang tồn tại; không truy production.
docker container inspect "$CONTAINER_ID" \
  --format '{{json .Mounts}}' \
  | jq '.[] | {Type, Source, Destination, RW}'
```

Nếu container từ bước `docker run --rm` đã tự kết thúc, **không còn metadata để inspect**; đó là expected lifecycle, không phải lỗi audit. Trong bài lab có thể dùng một container test được platform provision giữ chạy ngắn hạn, nhưng không yêu cầu sinh container daemon/rootful có quyền đặc biệt chỉ để inspect.

### 11.6. Mẫu evidence Lab A

```yaml
# Worksheet nội bộ, không phải Docker Compose/Kubernetes manifest.
exercise_id: DOCKER-MOUNT-LAB-A
docker_context_approved: NOT_VERIFIED
host_is_lab: NOT_VERIFIED
image_ref: alpine:3.21
image_digest: NOT_VERIFIED
source_path: ./safe-lab-data
source_contains_real_secrets: false
mount_mode: readonly
container_user: 10001:10001
positive_read_test: NOT_RUN
negative_write_test: NOT_RUN
host_file_absence_verified: NOT_RUN
socket_mount_present: NOT_CHECKED
expected_security_conclusion: FILESYSTEM_READ_ONLY_FOR_THIS_TEST_BIND
result: INCONCLUSIVE
```

Chỉ chuyển `NOT_RUN` thành PASS khi có output thật và kiểm đúng context. `source_contains_real_secrets: false` trong worksheet là **giả định của lab đã chuẩn bị**, không tự có giá trị chứng minh nếu người học trỏ tới thư mục khác.

## 12. Lab B — chặn `hostPath` bằng Kubernetes admission, **không tạo host mount**

### 12.1. Điều kiện lab

Cần một cluster/namespace `security-lab` thuộc quyền lab, Kubernetes phiên bản có PSA hoặc VAP đã được platform owner thiết lập và **namespace thuộc phạm vi `enforce`**. Người học không tự bật/mở policy của production namespace. Nếu cluster không có permission làm dry-run hoặc admission chưa được cấu hình, ghi `NOT_RUN`/`POLICY_NOT_ENFORCED`, không gán FAIL cho các controls chưa tồn tại.

Trước khi thử:

```bash
# Chỉ đọc context/namespaces/policy labels trong cluster LAB.
kubectl config current-context
kubectl get namespace security-lab --show-labels

# Có thể xem VAP/VAP bindings nếu được platform owner cấp quyền list.
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

Một namespace có `pod-security.kubernetes.io/warn=restricted` **không** có nghĩa `enforce=restricted`: policy chỉ cảnh báo có thể cho manifest hostPath qua. Nếu platform dùng custom VAP với selector namespace, cần kiểm namespace có label match và Binding `validationActions` chứa `Deny`.

### 12.2. Fixture âm: Pod dùng hostPath vào **path giả không nhạy cảm**

```yaml
# NEGATIVE FIXTURE: không apply thật; chỉ server dry-run hoặc policy unit test.
# Path không nhạy cảm, type Directory (KHÔNG DirectoryOrCreate).
apiVersion: v1
kind: Pod
metadata:
  name: deny-hostpath-fixture
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: noop
      image: alpine:3.21
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: forbidden-hostpath
          mountPath: /input
          readOnly: true
  volumes:
    - name: forbidden-hostpath
      hostPath:
        path: /tmp/lab-forbidden-hostpath-only
        type: Directory
```

Fixture dùng một path giả để kiểm **bất kỳ** `hostPath` bị từ chối. Không dùng Docker socket thật; không dùng `DirectoryOrCreate` vì có thể tạo path nếu một Pod thật được chấp nhận. **Không chạy `kubectl apply` không có dry-run**: một policy thiếu hoặc đặt audit-only có thể cho Pod chạy; mục tiêu bài là test admission, không cần kubelet mount host filesystem.

Trong môi trường lab, lưu fixture vào file tạm **do học viên tạo trong môi trường thử nghiệm**, rồi chạy:

```bash
# Server dry-run: request đi qua API/admission trong khả năng hỗ trợ.
kubectl apply --dry-run=server -f ./deny-hostpath-fixture.yaml
```

**Expected khi có PSA/VAP enforce:** yêu cầu bị từ chối vì chứa `hostPath`, kèm thông báo Pod Security restricted hoặc VAP validation rule. Nếu CLI trả success, có thể policy scope sai, namespace không có `enforce`, Binding không match, dry-run bị bypass bởi controller behavior hoặc policy engine chưa thực sự hoạt động. **Không tiếp tục apply thật** để “xem nó chạy ra sao”. Hãy kiểm policy/cluster version với platform owner.

### 12.3. Positive fixture: Pod không hostPath vẫn đáp ứng securityContext

```yaml
# POSITIVE FIXTURE cho policy unit test/server dry-run, không có host mount.
apiVersion: v1
kind: Pod
metadata:
  name: allow-emptydir-fixture
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: noop
      image: alpine:3.21
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: workspace
          mountPath: /workspace
  volumes:
    - name: workspace
      emptyDir:
        sizeLimit: 16Mi
```

```bash
# Dùng trong lab sau khi lưu positive fixture vào file tương ứng.
kubectl apply --dry-run=server -f ./allow-emptydir-fixture.yaml
```

Expected: policy về **hostPath** cho qua vì không có `hostPath`; PSA Restricted cũng có thể cho qua với securityContext như mẫu **nếu không có policy khác**, nhưng container runtime/image availability không được kiểm bởi dry-run. Nếu bị từ chối do quota/image policy/namespace constraints khác, cần phân loại **đúng policy gây lỗi**; không tắt tất cả gates để ép PASS. **Không dùng việc positive fixture qua admission để chứng minh image Alpine an toàn CVE** hoặc app functionality đã chạy.

### 12.4. Test bổ sung: mount alias và các controller types

Vì policy phải chặn **nguồn hostPath** chứ không chỉ target `/var/run/docker.sock`, thêm fixtures với `hostPath.path: /tmp/lab...` nhưng `mountPath: /random-alias` để xác nhận vẫn bị deny. Kiểm template Deployment/DaemonSet qua pipeline render/lint và Pod admission; kiểm init containers/ephemeral containers khi có. Một Deployment template có hostPath có thể được API chấp nhận rồi controller **không tạo được Pods** nếu chỉ có VAP trên Pods; CI nên phát hiện trước để tránh rollout thất bại âm thầm.

### 12.5. Quan sát mà không tạo Pod không an toàn

Kiểm response của `kubectl apply --dry-run=server`, cluster admission event/audit (nếu có quyền), namespace PSA labels, VAP bindings/versions và expected failures. Không cần `kubectl exec` hay chạy privileged container để xác minh path trên node. Nếu dry-run của environment không kích hoạt một webhook do sideEffects config, dùng **policy unit test** hoặc cơ chế validation tương ứng; không thay bằng real hostPath mount.

### 12.6. Bảng kết quả Lab B

| Test | Expected với policy enforce | Observed |
| --- | --- | --- |
| `K8S-01`: hostPath giả `/tmp/lab-forbidden...` | **DENY** | `NOT_RUN` |
| `K8S-02`: hostPath giả mount tới alias khác | **DENY** | `NOT_RUN` |
| `K8S-03`: positive `emptyDir` | **ALLOW** bởi no-hostPath gate, nếu policy khác không chặn | `NOT_RUN` |
| `K8S-04`: `hostPath` trong Deployment template render | CI/static check phát hiện; Pod admission deny nếu được tạo | `NOT_RUN` |
| `K8S-05`: namespace chỉ `warn` | Có thể warning chứ không chặn | `NOT_RUN` |
| `K8S-06`: VAP Binding không match namespace | Không enforce từ VAP đó; phải phát hiện coverage gap | `NOT_RUN` |
| `K8S-07`: existing Pod từ trước policy | Vẫn cần inventory/cleanup; không tự biến mất | `NOT_RUN` |

Kết quả đánh giá thành công là **hiểu đúng ranh giới và scope** của admission, không phải tạo thêm containers để thử host escape. Báo cáo lab phải lưu **namespace, Kubernetes version, policy/Binding revision, kiểm tra mode enforce, test fixture và outcome**, không lưu credentials/Secret values.

## 13. CI/GitOps: chặn socket và hostPath từ lúc review đến runtime

### 13.1. Cần nhiều tầng enforcement vì manifest thay đổi ở nhiều nơi

Một ứng dụng triển khai qua Helm/Kustomize có thể sử dụng `values.yaml` để bật `extraVolumes`; một operator có thể tạo DaemonSet từ custom resource; một Pod có thể được tạo trực tiếp bởi người có quyền thay vì GitOps. Vì vậy việc `grep` repo và merge PR chưa đủ. Thiết kế tốt có **tầng shift-left + admission + runtime inventory + audit**:

```mermaid
flowchart TD
    PR[Dockerfile / Compose / Helm / Kustomize PR] --> RENDER[Render effective configuration]
    RENDER --> STATIC[Policy-as-code: no hostPath/socket and risky mounts]
    STATIC --> REVIEW{Codeowner/security approval?}
    REVIEW -->|No| DENY[Block merge/release]
    REVIEW -->|Yes| DEPLOY[GitOps promotion]
    DEPLOY --> ADMIT[PSA Restricted / admission deny hostPath]
    ADMIT -->|Denied| DENY
    ADMIT -->|Allowed| POD[Scheduled Pods + runtime metadata]
    POD --> INV[Periodic drift/volume/host-identity inventory]
    INV --> ALERT[Alert and owner remediation]
    POLICY[Scoped exceptions + policy revision] --> STATIC
    POLICY --> ADMIT
```

Một policy **chỉ chạy trong PR CI** có thể bị bypass bởi user có kubectl quyền cao; admission giúp chặn ở API boundary. Nhưng admission **không retroactively xóa Pods cũ**, nên runtime inventory cần tiếp tục. Người dùng có quyền sửa namespace labels, policy bindings hoặc controller deployments có thể phá enforcement; bảo vệ chính những quyền đó bằng RBAC/audit.

### 13.2. Contract kiểm mount trên Compose/manifests

```yaml
# Policy contract minh họa, KHÔNG phải schema trực tiếp của Kyverno/OPA.
policy_id: runtime-no-host-controlplane-v1
scope:
  - application_namespaces
  - application_docker_compose_services
default_rules:
  deny_kubernetes_hostPath: true
  deny_rootful_docker_socket_mount: true
  deny_container_runtime_control_sockets: true
  deny_sensitive_host_directories: true
  deny_privileged_for_application: true
  deny_hostPID_IPC_network_by_default: true
  require_explicit_mounted_secrets_inventory: true
  require_nonroot_no_privilege_escalation: true
  require_trusted_image_digest: true
exceptions:
  require_platform_owner: true
  require_security_approver: true
  require_exact_namespace_workload_node_scope: true
  require_path_or_api_scope: true
  require_expiration_and_revalidation: true
failure_behavior:
  unknown_volume_type: REVIEW_OR_DENY
  policy_parser_error: FAIL_CLOSED
  admission_unavailable: FAIL_CLOSED_BY_ORG_POLICY
```

Một YAML ghi `deny_kubernetes_hostPath: true` **không tự cấu hình Kubernetes**. Phải implement bằng PSA/VAP/Kyverno/Gatekeeper/admission phù hợp, đánh giá scope/versions/canonicalization rồi test các fixtures. Không nên normalize không đọc được `volumes` thành `[]` rồi gọi là compliant.

### 13.3. Static checks phải đọc cấu hình được render hiệu dụng

- **Docker Compose:** `docker compose config` với đúng compose files/profiles/env; rà `services[*].volumes` theo object `type`, `source`, `target`, `read_only` và cả remote daemon URLs/credentials nếu có.
- **Helm:** `helm template` ở CI dùng đúng chart version/values môi trường; rà Pods/Deployments/DaemonSets/Jobs/CronJobs sau render. Kiểm cả hooks/manifests operator khi có.
- **Kustomize:** render overlay production, không chỉ đọc `base` và bỏ các patches bổ sung hostPath.
- **Raw YAML:** schema-aware parse Pod và các controller Pod templates; liệt kê volume source, mount modes, user/namespace settings.
- **IaC:** xem Terraform/cloud runner setup có cung cấp rootful Docker socket, remote Docker API TCP hoặc privileged daemon service.

Nếu một trong các đường phát hành khác nhau thiếu coverage, policy phải ghi **`COVERAGE_GAP`**, không hiển thị “0 unsafe mounts” chỉ vì scanner đọc một file.

### 13.4. Các trạng thái CI phải phân biệt

| Kết quả | Ý nghĩa | Quyết định |
| --- | --- | --- |
| `PASS_NO_HOST_MOUNT` | Rendered/effective config không có mount cấm trong scope test | Có thể tiếp tục các quality gates khác |
| `BLOCK_HOST_CONTROL_SOCKET` | Có Docker/containerd/CRI socket hoặc API authority cấp vào app | Block release, yêu cầu redesign |
| `BLOCK_HOSTPATH` | Pod volume dùng `hostPath` ngoài exception được duyệt | Block hoặc route change cho node-agent workflow riêng |
| `BLOCK_SENSITIVE_PATH` | Compose bind mount credential/host config/daemon data root | Block và review secret/data migration |
| `BLOCK_PRIVILEGED_HOST_NAMESPACE` | Privileged/hostPID/hostIPC/hostNetwork bất thường | Block/review theo threat model; riêng hostNetwork không phải hostPath nhưng tăng risk |
| `APPROVED_EXCEPTION` | Agent thật cần path hẹp, được audit, có owner/expiry | Có thể deploy trong scope và monitor |
| `INCONCLUSIVE_PARSER_ERROR` | Render/config parse không thành công | Fail closed, sửa pipeline, không báo clean |
| `INCONCLUSIVE_SCOPE_GAP` | CI chưa đọc controller/namespace/daemon contexts quan trọng | Bổ sung evidence hoặc manual review, không tự PASS |

### 13.5. Test âm bắt buộc để bảo vệ pipeline khỏi false PASS

Trước khi bật gate, chạy unit fixtures gồm:

1. Mount `docker.sock` với `:ro` (vẫn **DENY**).
2. Mount runtime socket từ containerd/CRI-O (DENY theo host control-plane category).
3. Mount `/etc/shadow`, `/root/.ssh`, `/var/lib/kubelet` read-only (DENY ở app scope vì data exposure).
4. Mount host root dưới target alias không chứa chữ `host` (DENY nếu `hostPath`/bind source đáng cấm).
5. Một Pod dùng `emptyDir` và ConfigMap/PVC hợp lệ (PASS **no-hostPath gate**).
6. Compose file base không host mounts nhưng override thêm socket (DENY effective config).
7. Admission policy không match namespace hoặc ở `warn` mode (phát hiện **not enforced**, không PASS).
8. Build job gọi remote Docker API qua `DOCKER_HOST=tcp://...` (review credentials/network, không chỉ mount scan).
9. Unknown/unsupported manifest API type, broken JSON/YAML và parser crash (fail closed/coverage gap).
10. Trusted node agent có **exception hợp lệ** và vẫn được giới hạn exact namespace/identity/node/path (ALLOW khi đúng scope; DENY với app khác).

**Không phải chạy Pod hostPath để thực hiện test số 1–4**. Các fixtures là **input cho static policy engine hoặc server-side admission dry-run** trên cluster lab, không thực hiện Docker daemon commands từ bên trong container.

### 13.6. Metadata cần gắn vào verification artifact

```yaml
# Handoff record minh họa, không phải CI/GitOps tool output.
service: invoice-api
git_commit: REPLACE_WITH_REAL_COMMIT
ci_run_id: REPLACE_WITH_APPROVED_RUN
manifest_renderer_version: NOT_VERIFIED
compose_or_helm_inputs: []
admission_policy_revision: NOT_VERIFIED
cluster_and_namespace: security-lab
image_digest: NOT_VERIFIED
host_control_socket_mounts_found: NOT_EVALUATED
hostPath_mounts_found: NOT_EVALUATED
sensitive_host_bind_mounts_found: NOT_EVALUATED
render_coverage: INCOMPLETE
runtime_pod_inventory_timestamp: NOT_RUN
exceptions_used: []
policy_result: INCONCLUSIVE
owner: security-platform
```

Không đặt `hostPath_mounts_found: 0` nếu scanner chưa chạy hoặc API không cho đọc namespace; `0` là **kết quả đo được**, không phải giá trị default khi dữ liệu thiếu. Hạn quyền artifact store và sanitize absolute host paths nếu chúng tiết lộ cấu trúc/tenant IDs nhạy cảm.

## 14. Migrating workloads: bỏ host mount mà không làm hỏng ứng dụng

### 14.1. Inventory nhu cầu thật trước khi sửa config

Một ứng dụng cũ có thể mount `/srv/prod` vì “đọc một tệp settings”, mount Docker socket để “kiểm tra container status”, hoặc mount `/var/log` để “gửi log lên dashboard”. Nếu xóa mount không có phương án thay, ứng dụng có thể mất chức năng. Cần xác định **file/API nào được sử dụng, tần suất, owner, read/write behavior, data classification, update cadence và quyền cần thiết**; tách nhu cầu đó khỏi toàn bộ capability host đang bị cấp thừa.

### 14.2. Ma trận thay thế theo nhu cầu

| Mount cũ / nhu cầu | Thay thế được khuyến nghị | Kiểm chứng migrate |
| --- | --- | --- |
| `/var/run/docker.sock` để app liệt kê containers | Platform inventory API hoặc Kubernetes read-only API/logs, service riêng | App không còn socket, chỉ thấy resources được ủy quyền |
| Rootful Docker socket để PR job build image | Isolated trusted builder, rootless BuildKit/Buildah, dedicated ephemeral VM/managed build | Untrusted job không thể điều khiển host daemon, vẫn build/push theo quyền riêng |
| `/etc/hosts`, `/etc/resolv.conf` host | DNS/service discovery của platform; Pod DNS config khi được duyệt | DNS/TLS requests hợp lệ, không phụ thuộc node filesystem |
| `/etc` host chỉ để đọc config | ConfigMap/curated config file trong image hoặc read-only volume từ policy | Không mount toàn `/etc`, config version rõ |
| `/root/.ssh` để app gọi Git/API | Dedicated deploy key/short-lived workload identity/credential helper | Không lộ toàn bộ SSH keychain, access hẹp/TTL |
| `~/.aws`/cloud CLI config host | Workload identity federation hoặc scoped Secret manager | Chỉ đúng cloud roles/actions, refresh và revoke hoạt động |
| `/var/lib/kubelet` để agent đọc Pod metadata | Kubernetes API/downwardAPI/metrics/log API | Không đọc kubelet certs/tokens, inventory đúng Pods |
| Host `/var/log` cho app telemetry | App stdout/OTLP; platform-managed collector | Logs/traces đủ, no secret leakage |
| `/srv/app-data` RW host path cho business files | PVC/managed storage/object storage/API | File ownership, persistence, backup, tenancy và latency |
| Host `/tmp` làm workspace | Container `tmpfs` hoặc Pod `emptyDir` được giới hạn | Paths writable, cleanup/size bounds, không lộ host |
| Docker data root làm cache | BuildKit registry cache/dedicated cache, scoped named volume | Cache efficacy và isolation, không đụng daemon state |
| Containerd/CRI socket để lấy runtime stats | Node metrics/OTel/eBPF agent do platform quản trị | App không có container management authority |

### 14.3. Quy trình thay đổi theo giai đoạn

1. **Discover** tất cả effective mounts/remote Docker API credentials trong Compose/Pod templates/cluster runtime; xác định **path thật** và consumers.
2. **Classify** các mount theo `control-plane socket`, `host secret`, `host mutable system path`, `business data`, `curated public config`, `ephemeral data`.
3. **Design** alternative có authority hẹp; không biến một socket thành **remote Docker TCP credentials có toàn quyền** như “thay thế”.
4. **Provision** ConfigMap/PVC/identity/telemetry/build service và chuyển quyền đọc/ghi theo owner; giữ rollback plan.
5. **Functional tests**: startup, file permissions, DNS/TLS, DB/queue, uploads, logs, rolling restart, persistent data integrity.
6. **Negative tests**: không có Docker/CRI socket hoặc sensitive hostPath, không đọc resources ngoài scope, SA/RBAC không tăng.
7. **Canary** với error budgets và alerting; rollout từng nhóm, kiểm actual Pod manifests/volumes sau update.
8. **Remove** mounts/credentials cũ; thu hồi host permissions/extra groups (`docker`), registry tokens và namespace exceptions không còn dùng.
9. **Document** new trust boundaries, SBOM/image verification, ongoing policy gates và risk-owner approvals.

### 14.4. Dữ liệu có thể cần migration và backup, không chỉ đổi `volumeMount`

Chuyển host directory lưu business data sang PVC/object storage có thể cần **copy dữ liệu có kiểm soát, snapshot/backup, consistency locks, permission mapping, checksums, integration tests và rollback**. Không `rm -rf` host directory cũ ngay khi app mới start; cần xác nhận data integrity và restore/recovery. PVC backend có thể có `ReadWriteOnce`/`ReadWriteMany` khác nhau theo CSI driver, nên việc chuyển stateful app sang multi-replica Deployment cần kiểm access modes/locking/volume expansion và business guarantees.

### 14.5. Migration một ứng dụng không nên tăng risk ở lớp khác

Nếu bỏ hostPath nhưng cấp ServiceAccount `cluster-admin`, mở NetworkPolicy `0.0.0.0/0` hoặc bake cloud secret vào image để app vẫn chạy, **chưa thể coi remediation hoàn tất**. Có thể thay một đường leo thang trực tiếp bằng đường mới qua credentials/network. Review lại **least privilege, secret manager, KMS, CI identity, Docker daemon API access và runtime telemetry**.

### 14.6. Phân biệt `MOUNT_REMOVED` với `RISK_MITIGATED`

| Trạng thái | Ý nghĩa | Điều kiện đóng ticket |
| --- | --- | --- |
| `CONFIG_UPDATED` | Manifest/Compose đã xóa dòng mount | Chưa đủ, chưa biết runtime deployed |
| `BUILD_OR_DEPLOY_PENDING` | PR đã merge nhưng Pods/containers cũ còn chạy | Theo dõi rollout/imageID/controller revisions |
| `MOUNT_REMOVED_IN_RUNTIME` | Runtime metadata xác nhận không có socket/hostPath cấm ở Pods mới | Kiểm exceptions, app functionality, alternative authority |
| `OLD_CAPABILITY_REVOKED` | Docker group/daemon creds/registry tokens/kubelet access cũ được thu hồi nếu áp dụng | Ngăn side path tiếp tục truy control plane |
| `RISK_MITIGATED_VERIFIED` | Policy enforce, tests PASS, data/identity integrity bảo đảm, evidence đầy đủ | Có thể đóng remediation sau approval |
| `INCONCLUSIVE` | Không có đủ inventory/RBAC/cluster access hoặc test chưa chạy | Không tự đóng theo status xanh trong Git |

### 14.7. Sự phụ thuộc khác node/daemon cần đưa vào kiểm thử

Trên Kubernetes, một hostPath có thể trỏ tới các files khác nhau theo node; việc xóa mount trên một node không bảo đảm **mọi replicas/node pools** đã chuyển. Trên Docker remote context, source bind mount nằm ở **daemon host**, nên script migrate chạy trên laptop có thể nhầm nguồn; cần owner xác nhận điểm chứa dữ liệu cũ/mới. Với Docker Desktop/WSL2, file sharing có mapping riêng; kiểm đúng daemon context và paths có thực, không suy nguy cơ từ path string đơn giản.

## 15. Ngoại lệ node-level, daemon rootless/remote và các nền tảng khác

### 15.1. Mọi quy tắc đều cần định nghĩa ai được phép phá lệ

Trong cluster, một số tác vụ **thực sự hoạt động ở node level**: CSI drivers, CNI plugins, runtime/network security agents, hardware device plugins, host log collectors hoặc backup agents. Chúng có thể cần `hostPath`, host namespaces hoặc quyền kernel đặc biệt để hoàn thành chức năng. Tuy nhiên “cần” phải được chứng minh bằng **tài liệu kỹ thuật, vendor support, threat model và kiểm chứng runtime**, không được miễn trừ chỉ vì Pod có chữ `agent` trong tên.

| Thuộc tính exception | Yêu cầu tối thiểu |
| --- | --- |
| **Owner** | Platform/security team được chỉ định, escalation contact |
| **Workload** | Exact namespace, ServiceAccount, controller name, image digest/signer, nodeSelector/tolerations |
| **Purpose** | API/file/host behavior thực sự cần; tại sao không thay bằng Kubernetes/registry APIs |
| **Scope** | Exact hostPath source/volume type/mode/propagation, mount target, users/nodes cần thiết |
| **Trust** | Verified publisher/image provenance/SBOM, protected config repo, approved CI release |
| **Least privilege** | Non-root/caps/seccomp/LSM/SA/RBAC/network nếu phù hợp, ưu tiên readonly cho data files |
| **Audit** | Monitor mounts/API calls/access, incidents, host/path drift và unexpected modification |
| **Lifecycle** | Exception ID, approver, expiry/review date, alternative plan, rollback/runbook |

**Một exception cho log collector mount `/var/log` read-only không nên vô tình bao gồm `docker.sock`, `/var/lib/kubelet` hoặc host root.** Đừng dùng `privileged namespace` chung cho ứng dụng vì node agent thật cần đặc quyền riêng.

### 15.2. Khi chỉ cần một API action, không cho toàn bộ Docker control-plane API

Một app có thể yêu cầu “tạo job container để chạy task”, không phải quản trị mọi containers. Thay vì mount socket, cân nhắc một **narrow orchestration service** do platform owner quản trị, với authenticated request, schema validation, image allowlist, resource budgets, network/volume restrictions và audit trail; service chỉ thực hiện **hành động nghiệp vụ đã thiết kế**, không forward Docker API tùy ý.

Một `docker-socket-proxy` có thể giảm rủi ro **nếu được cấu hình deny-by-default theo routes/methods và không cho phép những endpoints tạo/exec/đổi mounts**, nhưng đó là **thành phần trusted control-plane** cần review. Nhiều Docker API endpoints có side effects, authorization semantics không đơn giản theo HTTP verb; một proxy gắn raw socket và expose rộng chỉ **chuyển nguy cơ** từ UNIX sang TCP. Nên ưu tiên **Kubernetes Jobs API RBAC hẹp** hoặc service-level API có hợp đồng rõ, thay vì tự tạo một proxy toàn quyền.

### 15.3. Docker rootless khác rootful socket nhưng vẫn là quyền quản trị

Docker Docs nêu rootless socket thường là `$XDG_RUNTIME_DIR/docker.sock`, ví dụ `/run/user/<uid>/docker.sock`, thay vì `/var/run/docker.sock`. Đừng chỉ chặn duy nhất tên hostPath rootful; **mọi runtime control-plane socket** đều cần review. Nếu một compromised app có thể truy rootless socket của user builder, nó có thể quản lý user-owned containers/volumes/registry credentials/cache và can thiệp CI artefacts theo quyền user đó, dù khả năng ghi root-owned host files bị hạn so với rootful.

Trong hệ thống multi-tenant, rootless builder **không nên dùng chung user identity/cache/credential store** giữa untrusted PR và trusted production release. Rootless có thể dùng user namespaces, nhưng vẫn dùng kernel host và có limitations về resource controls, networking và storage snapshots; cần actual tests và isolation/ACL.

### 15.4. `userns-remap` không thay đổi việc daemon rootful nắm quyền

Với Docker `userns-remap`, container UID 0 được map sang subordinate UID trên host, giảm rủi ro thao tác host files trực tiếp. Nhưng **dockerd thường vẫn chạy root**. Do đó một app được cấp rootful daemon socket vẫn vượt qua ranh giới “process container UID remap” bằng API authority của daemon. Không đánh giá socket safe chỉ vì `/proc/self/uid_map` của app có subordinate IDs; kiểm Docker daemon mode và API endpoint thực.

### 15.5. Docker Desktop, WSL2 và Windows containers

Ở Windows/Docker Desktop, Docker Engine có thể giao tiếp qua **named pipe** (chẳng hạn `//./pipe/docker_engine`) hoặc qua môi trường WSL/Linux VM với UNIX sockets; cơ chế bind mounts từ native host thường đi qua file sharing vào VM. Không chỉ tìm `/var/run/docker.sock` trên Linux rồi cho rằng Windows không có rủi ro. Một service container có quyền truy **Docker Desktop engine named pipe** hoặc elevated Windows container management API có thể gây tác động theo quyền daemon/Windows service; threat model phải xét **platform/OS isolation, ACLs của named pipe, Docker Desktop VM boundary, WSL integration và người dùng host**.

| Môi trường | API/mount thường gặp | Câu hỏi cần hỏi |
| --- | --- | --- |
| Native Linux rootful Docker | UNIX socket `/var/run/docker.sock` | Socket permissions, daemon root, nhóm `docker`, bind path trên host |
| Linux rootless Docker | `$XDG_RUNTIME_DIR/docker.sock` | Userns/daemon owner, local user files, build cache/credentials |
| Remote Docker context | `ssh://...` hoặc TLS TCP endpoint | Client identity, authority, API ACL, daemon host path source |
| Docker Desktop trên Windows/macOS | VM/WSL backend, file-sharing bridges, Windows named pipe | Desktop settings, integration exposure, VM/host filesystem mapping |
| Kubernetes containerd/CRI-O nodes | `containerd.sock`/CRI socket, kubelet state | Runtime API authority, node hostPath, admission/agent exceptions |

### 15.6. Rootless/remote tools không tự là “một cách thoát container”

Không phải mọi socket đều cho phép root host; mức privilege phụ thuộc **daemon mode, runtime APIs, authorization rules, OS user permissions và isolation domain**. Trong report, nên ghi `HIGH_RISK_CONTROL_API_EXPOSURE` hoặc `ROOTFUL_HOST_ADMIN_EQUIVALENT` **khi có căn cứ** về daemon rootful. Tránh khẳng định mọi mount read-only socket chắc chắn root escape mà không kiểm quyền thực, nhưng **đừng chấp nhận** mount trong untrusted app chỉ vì hiện tại file mode ngăn connect.

### 15.7. Chính sách phân vùng node pool và exception namespace

Trong cluster có node agents hợp lệ, có thể dùng **node pools tách biệt, tolerations/node affinity, dedicated namespaces với ít quyền cấp sửa workloads, admission policies theo service accounts, audit và CNI/IAM boundaries**. Nhưng taints/tolerations không phải security boundary đầy đủ nếu người không tin có quyền thêm toleration/affinity hoặc scheduler/admission config cho phép. Phải bảo vệ **RBAC permission thay PodSpec/node labels** và enforce policy ở API/admission; đừng coi một label `trusted-node=true` do app tự gắn là security proof.

### 15.8. Agent cần mount host logs có thể dùng `readOnly`, nhưng không cho phép ngoài phạm vi

Một `hostPath` đọc `/var/log` có thể được đánh giá chấp nhận cho log agent, nhưng phải kiểm **những loại logs chứa secrets, UID/group, SELinux label và submounts**, không chỉ nhìn `readOnly: true`. Hạn logs theo files/dirs cần, cung cấp data loss prevention/retention và audit. Nếu phải mount journald UNIX socket, đó là một **service API**, nên review socket semantics/permissions giống các control sockets khác; không tự coi mọi socket là text file.

## 16. Secrets và filesystem permissions: loại bỏ đường vòng tới host control-plane

### 16.1. Có thể “không mount socket” nhưng vẫn phát quyền Docker/host qua credential

Một service không có `hostPath` vẫn có thể nhận **Docker mTLS client key, SSH private key của host admin, cloud VM management token hoặc Kubeconfig cluster-admin** trong environment/Secret. Nếu credential đó cho phép **truy daemon API từ xa** hay tạo privileged workloads trên node, rủi ro authority tương đương vẫn có thể xảy ra. Nên đánh giá **mọi đường đạt tới privileged operations**, bao gồm filesystem mounts, named pipes, environment variables, mounted/projected secrets, network API endpoints và cloud IAM roles.

### 16.2. Secrets trên host khác Secrets trong Pod

| Nguồn secret | Rủi ro | Thiết kế phù hợp hơn |
| --- | --- | --- |
| Host `/root/.aws` bind read-only | Lộ nhiều profiles/refresh tokens ngoài phạm vi app | Workload identity theo service/role, cloud IAM least privilege |
| Host SSH key directory bind read-only | Lộ host/admin key và credential khác trong dir | Deploy key chỉ cho repo/action cụ thể, short-lived identity, SSH agent service có policy |
| Kubelet PKI/config bind read-only | Có thể lộ node identity/cert/client configs tùy filesystem | Kubernetes API read-only scoped SA, không mount kubelet state |
| Docker mTLS client cert/key trong app Pod | App có thể quản lý remote daemon theo quyền cert | Trusted admin/release service, hạn API roles và credentials riêng |
| Kubernetes Secret volume phù hợp | App vẫn đọc được secret được cấp, có nguy cơ lộ khi RCE | Chỉ mount secret cần, file permission, expiry/rotation, RBAC/review |
| App credentials bake vào OCI layers | Secret tồn tại trong image/registry cache/history | Secret manager, workload identity, BuildKit secret mount chỉ build-time |

### 16.3. Read-only Secret/ConfigMap không có nghĩa process không thể đọc

Trong Kubernetes, ConfigMap thường là cấu hình không bí mật; Secret/ServiceAccount projected token chứa identity sensitive. Một volume `readOnly: true` chỉ ngăn **sửa qua mount** theo semantics, không ngăn process có quyền đọc. Nếu ứng dụng bị RCE, attacker có thể sử dụng **credential đã được cấp hợp lệ** trong phạm vi role đó. Vì vậy cần **least privilege trên service backend/IAM, token audience/TTL, audit, separation of duties** thay vì coi read-only là bảo vệ confidentiality.

### 16.4. Đừng in env, token hoặc `docker inspect` đầy đủ để điều tra mount

Một số lệnh debug như `env`, `docker inspect` toàn object, `kubectl get pod -o yaml` hoặc bật `set -x` có thể ghi **registry URLs có credentials, service tokens, cloud auth hints, file paths hoặc sensitive annotations** ra CI logs. Khi audit vấn đề host mount, chỉ xuất **Mounts Source/Destination/Mode, volume type, Pod/namespace/node, image digest và policy status**. Nếu cần đối chiếu quyền, dùng **identity names/scopes**, không xuất raw token/private keys.

### 16.5. Thu hồi group membership và endpoint credentials sau migration

Khi bỏ Docker socket mount khỏi app/containerized CI, vẫn cần kiểm **các quyền còn sót**: user runner thuộc nhóm `docker`, Docker daemon remote mTLS cert trong secret store, SSH admin key, cloud IAM role tạo host/rootful instances hoặc API proxy rộng. Nếu còn những đường truy cập thay thế, rủi ro chỉ đổi chỗ. Quy trình remediation nên **revoke/rotate credentials**, tách trusted/untrusted identities, hạn daemon exposure, audit changes và test các hành động không được phép thực sự bị từ chối.

### 16.6. Hạn privilege không chỉ file mode của socket

Một socket trên Linux có owner/group/mode/ACL, nhưng file mode có thể đổi sau package update, daemon restart, group membership change, shared mount namespace hoặc backup restore. Ngay cả khi hiện tại app UID 10001 không thuộc nhóm `docker`, việc cấp socket **không cần thiết** vẫn để lại một risk pathway có thể bật lên khi cấu hình đổi. Security by design là **không mount endpoint**; ACL/LSM là lớp bổ sung cho những principal đã được phép làm admin.

### 16.7. Chứng minh việc hạn authority thay vì tự đo nội dung secrets

Không cần mở `/root/.ssh/id_rsa` hoặc `/var/lib/kubelet/pki` trong lab để đánh giá nguy cơ. Có thể dùng **metadata-only inventory, policy parser, fixture key giả, namespace admission và IAM scope review**. Khi cần chứng minh service không đọc host data, cách tốt nhất là **không có mount/API capability** được cấp từ đầu; không thử truy cập secret thật để chụp màn hình “Access denied”.

## 17. Ứng phó sự cố khi phát hiện Docker socket hoặc host credentials đã bị phơi lộ

### 17.1. `HOST_SOCKET_EXPOSED` khác `HOST_COMPROMISED`

Khi inventory phát hiện một app Pod/container có mount Docker rootful socket, đây là **vulnerability in configuration** hoặc exposure nghiêm trọng, nhưng **không tự chứng minh** actor đã truy Docker API hoặc đã chiếm host. Phân loại ít nhất ba mức:

| Mức | Tình huống | Kết luận/hành động |
| --- | --- | --- |
| **Configuration exposure** | Socket/hostPath tồn tại, chưa có evidence truy cập trái phép | P0/P1 triage tùy exposure, immediate containment/change control, đánh giá lịch sử |
| **Suspected misuse** | Unexpected Docker/container runtime requests, container creation ngoài CI, unauthorized image/tag ops, host file anomalies | Kích hoạt IR điều tra, scope identities/nodes, preserve evidence |
| **Confirmed host/cluster compromise** | Được xác nhận actor sử dụng daemon authority/host credentials hoặc persistence/data abuse | Host/node containment, credentials rotation, clean rebuild/recovery và data integrity review |

**Không dùng “chưa thấy alert” để kết luận không bị lạm dụng**: Docker daemon/audit plugin có thể không log chi tiết mọi API action, eBPF/security telemetry có thể thiếu, và một actor có thể dùng host credentials qua đường khác.

### 17.2. Playbook theo giai đoạn

| Pha | Hành động | Chứng cứ quan trọng |
| --- | --- | --- |
| **1. Phát hiện** | Alert từ policy/admission, GitOps diff, Docker/Kubernetes volume inventory, node security agent | Namespace/Pod/container/node, source/target path, API type, policy revision, first-seen |
| **2. Scoping** | Map image digests, SA/RBAC, CI identity, mounted host paths, runtime sockets và các workloads khác trên node | Pod status/manifest, Docker inspect Mounts, node pool, ownership |
| **3. Containment** | Hạn input/traffic tới app bị ảnh hưởng, ngăn rollout mới của config có socket, revoke credentials cần thiết | Change approval, admission deny, network/IAM effects, availability |
| **4. Preserve evidence** | Lưu audit logs, runtime/process/flow events, CI/SCM changes, registry events, node/daemon config và bản ghi thời điểm | Evidence store có access control, chain of custody, không dump secrets |
| **5. Assess misuse** | Tìm unauthorized container/volume/image changes, host file integrity, privileged workloads, cloud/API identity use | Những hoạt động không khớp release/ops timeline và cơ chế tấn công |
| **6. Remediate** | Xóa socket/hostPath khỏi deployment, deploy alternative, thu hồi Docker group/client cert/SSH/admin keys | Revised Compose/Pod + CI/admission PASS, revoked old capability |
| **7. Recover** | Nếu có compromise, thay node/runner bằng image trusted, kiểm data/volume/PVC/backups và credentials | Clean host attestation, app/DB functionality, actual Pod imageIDs |
| **8. Follow-up** | Root cause, exceptions review, negative tests, runtime alerts và onboarding policy | Owner/deadline, kiểm lại CI và admission coverage |

**Không thực hiện mass deletion hoặc force-delete stateful Pods theo phản xạ.** Nếu node/host đang có dữ liệu nghiệp vụ hoặc forensics chưa thu thập, việc xoá/rebuild vội có thể làm mất evidence và làm hỏng dữ liệu/lease/queue. Cần IR/SRE owner phối hợp containment, backup/restore và availability.

### 17.3. Cách xem tác động khi Docker daemon rootful đã được truy trái phép

Nếu có bằng chứng attacker đã sử dụng rootful Docker API, giả định **host daemon và các tài nguyên host trong authority của nó** có thể bị ảnh hưởng, không chỉ container ban đầu. Kiểm:

- Container mới được tạo ngoài CI/release approval, mounts tới host paths bất thường, containers chạy với privilege/host namespaces khác baseline.
- Image/tag/volume/network changes và sự tồn tại của containers không thuộc inventory; đối chiếu với registry/CI/Kubernetes events.
- Host process/file/service integrity, cấu hình startup persistence, SSH/registry/cloud credentials có thể bị đọc hoặc sửa.
- Kubernetes node identity/kubelet PKI/API actions nếu host có quyền tương ứng; đánh giá cluster blast radius.
- Logs/telemetry bị xóa/sửa hoặc thiếu sau thời điểm nghi compromise; không dùng thiếu dữ liệu làm proof vô tội.
- Business data/backup integrity trên mounts và remote storage; credential/client certificate misuse sau sự cố.

**Đừng chạy các thao tác thay đổi daemon state để “thử xem attacker có thể làm gì”** trong live incident. Dùng audit metadata/forensic tooling do IR duyệt; nếu host đã compromise, các đầu ra lấy trực tiếp từ host đó có thể không còn đáng tin hoàn toàn, nên đối chiếu external audit/registry/cloud logs.

### 17.4. Rootless daemon exposure có thể vẫn là incident nghiêm trọng

Nếu app được mount socket của rootless daemon, ảnh hưởng có thể không tương đương rootful host root, nhưng attacker vẫn có thể kiểm **user-owned build containers/volumes, registry push tokens và CI artefacts**. Một rootless builder có quyền ký/release image production có thể gây **supply-chain compromise** dù không sửa được `/etc/shadow`. Vì vậy IR phải đánh giá **quyền user/builder/registry**, không chỉ tập trung privilege escalation tới UID 0 của host.

### 17.5. Host secret read exposure phải xem cả exfiltration

Một Pod mount `/root/.ssh` hoặc `/var/lib/kubelet` read-only nhưng không có socket vẫn có rủi ro credential theft. Nếu có evidence file read/egress, cần xác định **key/token type, lifetime, audience/scope và hệ thống nhận**. Thu hồi/rotate những identity có khả năng bị lộ theo IR approval, xem hoạt động bất thường tại registry/cloud/Kubernetes/SSH servers. Không ghi private key contents vào incident ticket để “đính kèm evidence”.

### 17.6. Kubernetes rollback và node replacement

Nếu phát hiện Pod có hostPath trái phép, remediation thông thường là **sửa manifest, đưa image/policy mới qua GitOps và rollout**. Nhưng nếu đã có confirmed host compromise, **chỉ restart Pod không bảo đảm node sạch**: attacker có thể đã thay đổi host services/data hoặc đọc node credentials. Cần cân nhắc cordon/drain/node replacement/immutable node image re-provision theo IR/SRE runbook và stateful workload impact, audit cloud control plane, rotate impacted credentials. Một thao tác drain/recreate không tự thu hồi registry/Kubernetes keys đã bị sao chép.

### 17.7. Mẫu incident record — cố ý không kết luận thay evidence

```yaml
# Security case worksheet, không phải record chứng minh sự cố đã xảy ra.
incident_id: HOST-MOUNT-DEMO-001
trigger: UNEXPECTED_RUNTIME_SOCKET_MOUNT
cluster_or_docker_context: NOT_VERIFIED
namespace: security-lab
workload: invoice-api
image_digest: NOT_VERIFIED
node: NOT_VERIFIED
mount_source: /var/run/docker.sock
mount_target: /var/run/docker.sock
mount_mode: readonly
daemon_mode: UNKNOWN_ROOTFUL_OR_ROOTLESS
socket_accessible_to_process: NOT_TESTED
host_credentials_present: NOT_REVIEWED
first_observed_at: NOT_VERIFIED
api_misuse_evidence: UNKNOWN
host_integrity_review: NOT_RUN
cloud_or_registry_identity_review: NOT_RUN
data_integrity_review: NOT_RUN
containment_status: NOT_DECIDED
old_capabilities_revoked: NOT_RUN
alternative_implemented: NOT_RUN
policy_enforced: NOT_RUN
incident_owner: NOT_ASSIGNED
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
decision: INCONCLUSIVE
```

File chỉ là **template lab**; có thể dùng để thực hành review mà không mount socket thật. `mount_mode: readonly` không hạ risk Docker API. `api_misuse_evidence: UNKNOWN` **không có nghĩa** `NO_MISUSE`; nếu telemetry thiếu, ghi rõ khoảng thời gian không có coverage.

### 17.8. Fix configuration và ứng phó compromise là hai công việc song song

Xóa socket khỏi Deployment giải quyết **đường truy cập tương lai của Pod mới**, nhưng không tự làm sạch host/node đã bị chiếm, không thu hồi tokens đã lộ và không xác minh dữ liệu chưa bị sửa. Khi IR xác nhận compromise, cần **recovery của host/supply chain/identities/data**. Ngược lại nếu chỉ phát hiện anti-pattern trong PR chưa deploy, nên xử lý bằng **block merge, static check và education**, không tuyên bố có incident production đã xảy ra.

## 18. Bài thực hành tổng hợp: kiểm soát mount trong `invoice-api`

### 18.1. Bối cảnh giả lập và điều kiện an toàn

Trong một môi trường DevSecOps, `invoice-api` được đóng gói OCI image non-root, nhưng một template Compose cũ và một Deployment Kubernetes có thêm mount Docker socket cho script giám sát. Team muốn **loại mount**, chuyển chức năng logs/inventory tới service được quản trị và tạo policy ngăn tái diễn. Bài lab không yêu cầu chạy socket API hoặc đọc bất kỳ path nhạy cảm thực nào.

| Thành phần giả | Dữ liệu/chức năng | Ràng buộc |
| --- | --- | --- |
| `invoice-api` | Web API nhận requests và ghi data | Không được có host mount hoặc Docker/CRI credentials |
| `invoice-config` | ConfigMap không bí mật | Mounted read-only, không chứa password/token |
| `invoice-data` | PVC theo storage driver lab | Không tham chiếu hostPath trực tiếp trong Pod |
| Log pipeline | stdout/stderr + platform-managed collector | Không cấp `docker.sock` cho app |
| CI build | Trusted builder riêng hoặc rootless/managed build | Untrusted PR không được host daemon socket |
| Admission | PSA Restricted và/hoặc VAP deny hostPath | `enforce` ở namespace lab, không chỉ `warn` |
| User credentials | SA/IAM hẹp theo chức năng | `automountServiceAccountToken: false` khi app không gọi K8s API |
| Test host filesystem | `./safe-lab-data` chứa nội dung công khai | Không mount `/var/run`, `/etc`, `/root`, `/var/lib` |

### 18.2. Bước 1 — nhận diện cấu hình nguy hiểm trong review

Học viên đọc **manifest anti-pattern** ở các mục 5.1/6.2 và ghi mỗi mount theo category:

| Source | Phân loại | Hành động |
| --- | --- | --- |
| `/var/run/docker.sock` | Host control-plane API, rootful tương đương admin khi truy cập được | **DENY** app workload; remove, chuyển nghiệp vụ sang trusted service |
| `/root/.ssh` | Host identity private keys, confidentiality risk | **DENY**, thay identity scoped |
| `/var/lib/kubelet` | Node state/credentials, cluster impact | **DENY**, Kubernetes API/downwardAPI phù hợp |
| `/srv/production-data` | Mutable business data trên host | Chuyển PVC/storage/backup có test, không xoá dữ liệu |
| `/tmp/lab-forbidden-hostpath-only` | HostPath test fixture | **DENY** bởi policy dù path không nhạy cảm |
| `emptyDir`, curated ConfigMap/PVC | No direct hostPath in Pod | **Có thể ALLOW**, vẫn cần storage/identity review |

**Cấm dùng public production node** để kiểm xem Docker socket có bị lợi dụng thật không; nhận diện rủi ro qua **metadata/policy** và thiết kế lại.

### 18.3. Bước 2 — inventory runtime hiện có và ghi scope

Trên cluster lab có quyền phù hợp:

```bash
kubectl config current-context
kubectl -n security-lab get pods -l app=invoice-api -o wide

# Chỉ liệt kê source path của hostPath, không đọc file contents.
kubectl -n security-lab get pods -o json \
  | jq -r '
      .items[] as $pod
      | ($pod.spec.volumes // [])[]
      | select(.hostPath != null)
      | [$pod.metadata.name, .name, .hostPath.path]
      | @tsv'
```

Nếu output rỗng, có thể không có hostPath ở Pods hiện tại **trong namespace đã đọc**, nhưng vẫn cần kiểm Deployments/DaemonSets templates, container runtimes/remote Docker API credentials, other namespaces và metadata access coverage. Không tuyên bố “toàn cluster không có host mounts” khi chỉ quét `security-lab`.

### 18.4. Bước 3 — chuẩn bị thiết kế thay thế trước khi xóa mount

- Thay script `docker ps` trong app bằng **platform inventory API** hoặc Kubernetes read-only metrics/logging service do platform sở hữu, nếu nghiệp vụ thật cần.
- Thay data host bind path bằng PVC/object storage với kiểm ownership/backup/consistency.
- Thay config host bằng ConfigMap hoặc file non-secret trong image.
- Thay cloud/SSH credentials host bằng workload identity/credential service scope hẹp; **không copy host private keys**.
- Dùng trusted build service/isolated builder cho CI, không mount runtime socket trong app Pod.
- Bổ sung negative tests cho `hostPath` ở cả CI rendered manifests và admission.

Không gỡ một hostPath đang lưu **database production** chỉ bằng đổi YAML mà chưa có migration/rollback; data loss là rủi ro nghiêm trọng khác với host escape.

### 18.5. Bước 4 — chứng minh policy từ chối cấu hình sai

Sử dụng **hai fixtures** ở Lab B trong namespace được phép và chạy **server dry-run**; expected `deny-hostpath-fixture` bị từ chối, còn `allow-emptydir-fixture` không bị gate hostPath từ chối. Nếu admission policy chưa áp, chỉ thực hiện **static policy unit test**, không tạo Pod hostPath thật. Ghi:

```yaml
# Verification worksheet — chưa có kết quả thật.
namespace: security-lab
cluster_version: NOT_VERIFIED
psa_enforce_level: NOT_VERIFIED
vap_policy_and_binding: NOT_VERIFIED
negative_hostpath_dry_run: NOT_RUN
positive_emptydir_dry_run: NOT_RUN
existing_hostpath_pods_inventory: NOT_RUN
template_render_check: NOT_RUN
```

Một `kubectl apply --dry-run=server` trả `DENY` không chứng minh **không còn Pod hostPath cũ**; cần runtime inventory/rollout kiểm tra. Một positive fixture có thể bị một policy khác chặn vì image unsigned/quota; phân loại đúng cause thay vì disable policy toàn bộ.

### 18.6. Bước 5 — migrate, canary và verify new runtime state

1. Review Compose/Deployment mới **không có socket/hostPath**, và data/config volumes đã provision.
2. Build/scan image bằng pipeline có signer/digest/registry trust theo module; không nới app permissions để thay socket.
3. Chạy functional tests: startup, readiness, DB writes, temp files, config read, queue/logs, API authn/authz và graceful shutdown.
4. Canary/rollout tới namespace được phép, monitor error rates/resource metrics/Policy deny events.
5. Đọc Pod `imageID`, volume specs và runtime effective mounts; đối chiếu **all replicas/node pools**.
6. Review Docker/CRI/SSH/mTLS/cloud credentials/SA/RBAC còn sót và revoke nếu không dùng.
7. Ghi **residual risk** (PVC backend/identity/logging agent exceptions) và next review date.

### 18.7. Bước 6 — security failure scenarios

| Scenario | Expected decision | Lý do |
| --- | --- | --- |
| App không có `hostPath`, chỉ `emptyDir`/PVC/ConfigMap | **PASS no-hostPath check** nếu scan coverage đủ | Cần các checks khác cho PVC/secrets/RBAC |
| App khai Docker socket mount read-only | **DENY** | `readOnly` không giới hạn Docker API |
| App khai containerd/CRI socket thay docker.sock | **DENY** | Vẫn là host runtime control plane |
| Docker context remote được app cấp mTLS admin key | **DENY/REDESIGN** | Đổi transport không thu hồi authority |
| CI PR job muốn mount rootful Docker socket | **DENY untrusted job** | Isolated/managed builder phù hợp hơn |
| Pod Security namespace chỉ warn mà không enforce | **POLICY_NOT_ENFORCED** | Cần enforce/admission scope và audit |
| App bị từ chối vì thiếu PVC/file permissions | **NOT READY**, sửa storage/ownership | Không tắt policy hostPath để app chạy tạm |
| DaemonSet node log agent có hostPath exception cụ thể | **MANUAL/APPROVED_EXCEPTION** | Owner, exact path/mode, node identity, expiry, audit |
| Policy parser lỗi, không truy API được | **INCONCLUSIVE/FAIL_CLOSED** | Không báo 0 mounts khi không có dữ liệu |
| Pod đã xóa socket nhưng node có evidence bị compromise | **IR CONTINUES** | Remove mount không làm sạch host/credentials |

### 18.8. Rubric chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| **Root cause** | Giải thích được vì sao Docker socket rootful là quyền daemon host, không phải file log |
| **Sensitive mounts** | Nhận diện đúng API socket vs host credential/data vs curated app config |
| **Semantics** | Không coi `:ro`, non-root, seccomp hay `privileged:false` là thay thế xóa socket |
| **Alternative** | CI build/logging/app data sử dụng builder/API/PVC/ConfigMap/Secret hợp phạm vi |
| **Policy** | PSA/VAP đúng namespace/mode/Binding, test với cả fixture bị deny và fixture hợp lệ |
| **Runtime** | Inventory Pods/Compose effective mounts và actual node/daemon scope; không chỉ YAML PR |
| **Regression** | App hoạt động, storage consistency, non-root và network/identity không bị nới rộng |
| **Incident readiness** | Có playbook credential rotation/node IR, không dùng exploit để test |
| **Governance** | Exception có owner/scope/expiry và monitoring; scanner errors không bị PASS giả |

### 18.9. Gherkin acceptance tests

```gherkin
Feature: Application runtime does not expose host control-plane mounts

Scenario: A regular application Pod cannot request hostPath
  Given Pod Security Restricted or equivalent admission policy is enforced
  And the namespace and policy binding cover the application
  When a Pod manifest contains any hostPath volume
  Then admission denies the request
  And an audit record identifies the denied workload and reason

Scenario: Read-only Docker socket is still forbidden
  Given a Docker or Compose service mounts /var/run/docker.sock read-only
  When the configuration is evaluated for an untrusted application
  Then the security policy blocks the configuration
  And the service owner must select an alternative to daemon API access

Scenario: Safe data mounts remain functional
  Given a test-only directory contains no secrets
  And it is bind-mounted into a container with read-only semantics
  When the container reads the expected fixture file
  Then the read succeeds
  And writing to the read-only test mount is denied

Scenario: Application migration removes effective host mounts
  Given an existing app has an unauthorized hostPath in its template
  When a reviewed configuration replaces the mount with scoped volumes
  And CI and admission checks pass
  Then runtime inventory confirms no forbidden hostPath in new Pods
  And application functionality and data integrity tests pass

Scenario: Scanner failure does not mean no unsafe mounts
  Given cluster inventory cannot list a required namespace
  When the runtime mount audit runs
  Then the result is incomplete or inconclusive
  And the release report does not claim zero unsafe mounts
```

Gherkin chỉ là **test specification**, không phải kết quả đã chạy trên cluster. Các outcomes cần có timestamp, target namespace/daemon context, engine/version, policy revision, observed events và reviewer; không điền PASS nếu thiếu evidence.

## 19. Những nhầm lẫn phổ biến khi mount socket và thư mục host

| Nhận định chưa chính xác | Vì sao sai/chưa đủ | Cách thiết kế hoặc kiểm chứng đúng |
| --- | --- | --- |
| “`docker.sock` chỉ là một file, mount read-only thì an toàn.” | UNIX socket là API endpoint; filesystem RO không hạn Docker API verbs | Không mount socket vào app; đánh giá daemon authority và identity |
| “`docker.sock:ro` chỉ cho chạy `docker ps`.” | API client có thể gửi nhiều phương thức trên kết nối socket nếu được phép | Tách inventory API có allowlist, RBAC/audit; không forward Docker API tùy ý |
| “Container `USER 10001` không thể làm gì với Docker daemon.” | Nếu socket permissions cho phép, daemon xử lý requests bằng daemon authority | Xóa mount; UID/GID/ACL là tầng phụ, không là thiết kế chính |
| “`privileged: false` chứng minh Docker socket không nguy hiểm.” | Process không privileged vẫn có thể gọi daemon quản trị privileged resources | Chặn socket/API capability ở runtime/admission |
| “`allowPrivilegeEscalation: false` vô hiệu Docker daemon API.” | No-new-privileges tác động process, không tự thay policy daemon | Bỏ socket/control credentials, hạn quyền dịch vụ quản trị riêng |
| “seccomp `RuntimeDefault` ngăn mọi hành động qua UNIX socket.” | Các syscalls mở/gửi socket thông thường có thể vẫn được phép | Kiểm ranh giới API/authorization, không dựa mỗi seccomp |
| “Drop ALL Linux capabilities nghĩa không có host-level privilege.” | Quyền Docker API/Kubernetes/cloud IAM nằm ngoài process capabilities | Review mounts/socket/SA/credentials/network cùng capabilities |
| “Thêm user vào nhóm `docker` chỉ tiện để chạy CLI.” | Với daemon rootful, nhóm `docker` có authority rất cao | Hạn group membership/host login, dùng trusted admin context |
| “Dùng rootless Docker là an toàn để chia socket cho mọi Pods.” | User-owned images/volumes/cache/credentials vẫn bị kiểm soát nếu socket bị lộ | Rootless giúp giảm impact nhưng vẫn cấm socket cho untrusted app |
| “`userns-remap` nghĩa Docker daemon không chạy root.” | `userns-remap` thường map container UID, dockerd vẫn root | Kiểm daemon mode, phân biệt rootless và userns-remap |
| “Đổi Docker socket sang TCP/mTLS là xong.” | Transport authentication không thu hẹp API authority của client hợp lệ | Authz/identity/scope, không trao admin cert cho app |
| “Một proxy socket có password làm mọi operation an toàn.” | Có thể proxy mọi endpoint, kể cả operations tạo/đổi containers | Deny-by-default API design, path/method/semantic tests và audit |
| “Không có literal `/var/run/docker.sock` nghĩa không có engine API.” | Có aliases, containerd/CRI sockets, rootless path, Windows pipe, remote Docker API | Inventory source volumes + env/context/credentials + host daemon endpoints |
| “Mount `/var/lib/docker` để dùng cache là vô hại.” | Chứa daemon state/images/volumes, có nguy cơ lộ/corruption | BuildKit registry cache, dedicated cache/runner |
| “Một `hostPath` chỉ nguy hiểm khi là `/`.” | Một socket/key file hoặc node credentials dir hẹp có thể rất nghiêm trọng | Xếp loại theo authority/secret/data, mặc định deny app hostPath |
| “Mount `/root/.ssh:ro` không làm lộ dữ liệu.” | Read-only vẫn đọc private key nếu permissions cho phép | Scoped identity/secret manager, không mount host keychain |
| “Một `hostPath` dùng type `Socket` nghĩa Kubernetes tự chặn.” | `hostPath.type` mô tả kiểu source; không là policy access restriction | PSA/VAP deny hostPath và RBAC |
| “Kubernetes không có Docker nữa nên runtime socket không đáng lo.” | Containerd/CRI-O và kubelet endpoints vẫn là node control plane | Chặn mọi hostPath/runtime control APIs, không chỉ Docker tên file |
| “PSA Restricted kiểm mọi Docker remote API và cloud token.” | PSS quản Pod security fields, không kiểm tất cả network credentials | IAM/network credential controls, API inventory, scan secrets |
| “PSA label `warn=restricted` ngăn Pods nguy hiểm chạy.” | Warn chỉ cảnh báo, enforce mới chặn trong phạm vi cấu hình | Kiểm `enforce`, exceptions, namespace coverage |
| “VAP Policy tồn tại là mọi Pod đã bị enforce.” | Cần Binding/matchResources, namespace labels, policy mode/versions | Kiểm Binding và cả negative/positive admission tests |
| “VAP chặn Pod nghĩa Deployment template sai bị API từ chối ngay.” | Policy match `pods` có thể không chặn controller object lúc create | CI render/static checks + Pod admission + events |
| “Pod đã chạy từ trước PSA/VAP sẽ tự biến mất khi bật policy.” | Admission là control lúc request, không tự reconcile Pods cũ | Runtime inventory, rollout/remediation có owner |
| “Chỉ cần dùng regex `mountPath` để detect hostPath.” | Target path có thể đổi tên, source path/type mới quyết định | Join volume names, inspect `spec.volumes[].hostPath` và all mount consumers |
| “Chỉ grep `docker.sock` trong repo là đủ.” | Overrides, Helm templates, remote endpoints và daemon proxies có thể ẩn | Effective render, schema-aware CI, runtime audit, endpoint inventory |
| “`readOnly: true` của hostPath cấm đọc secret.” | Chỉ chủ yếu hạn ghi qua mount, không hạn đọc contents | Không mount host secret path; cung cấp secret scoped/TTL |
| “Rootfs read-only đồng nghĩa không có writable host access.” | Volume mounts vẫn writable độc lập với rootfs | Review mỗi volume, source, mount mode, ACL và side effects |
| “ConfigMap thích hợp để chứa cloud password.” | ConfigMap là non-secret config, không có secret semantics | Kubernetes Secret/external secret manager/workload identity |
| “Secret volume readonly nghĩa token không thể bị lấy.” | Process bị compromise có thể đọc token nó được phép dùng | Scope/TTL/audit/rotation và tách workloads |
| “PVC luôn chắc chắn không động tới host filesystem.” | Backend CSI/local PV có thể dùng node storage và có authority riêng | Review StorageClass/PV/CSI driver, tenant ACLs và encryption |
| “`emptyDir` không cần hạn dung lượng vì tự mất khi Pod xóa.” | Có thể gây node disk pressure/OOM và lộ temp data khi Pod tồn tại | `sizeLimit`, quotas, cleanup, app security/privacy |
| “`subPath` luôn loại bỏ khả năng đọc file ngoài phạm vi.” | Vẫn phụ thuộc volume gốc, runtime version và path handling | Không dựa vào subPath để cho phép hostPath quá rộng |
| “`DirectoryOrCreate` chỉ kiểm directory có tồn tại.” | Có thể tạo path trên host node nếu thiếu | Cấm hostPath trong app; dùng PVC/ConfigMap/emptyDir |
| “`hostNetwork` và `hostPID` không liên quan khi xét mount.” | Kết hợp host namespaces làm blast radius/trust boundaries thay đổi | Review toàn bộ Pod securityContext/namespaces/mounts |
| “Node log agent cần `/var/run/docker.sock` để đọc stdout.” | Có nhiều cách lấy logs qua platform/API/collector không cấp daemon | Stdout/OTLP/API read-only, exception hẹp nếu thật cần |
| “Một DaemonSet là trusted nên được miễn mọi policy.” | Agent có thể bị chiếm và có privileged node scope | Exact image/signer/SA/node/path, expiry, monitoring |
| “Khi app lỗi, bật `privileged` là cách sửa volume permission.” | Tăng kernel/host attack surface và có thể mở đường leo thang | Fix UID/GID/FSGroup/storage ownership, test chức năng |
| “Host bind mount nguồn path là laptop chạy CLI.” | Với remote Docker, nguồn nằm trên Docker daemon host | Inspect actual daemon context/host path |
| “Docker Desktop VM nghĩa native host không thể bị ảnh hưởng.” | File-sharing bridges/named pipe/integration tạo ranh giới riêng | Đánh giá Desktop/WSL/Windows access, quyền engine/npipe |
| “Chỉ có socket Linux; Windows không có rủi ro Docker control.” | Windows Engine/desktop có named pipes/remote endpoints | Audit Windows npipe ACLs, containers, remote Docker API |
| “Image signed/SBOM sạch nghĩa Pod mount hostPath an toàn.” | Image content trust khác runtime capability được cấp | Admission + runtime config policy và image verification riêng |
| “Docker socket không bị lạm dụng vì không có runtime alert.” | Telemetry thiếu coverage hoặc attacker dùng legitimate-looking API | Phân loại exposure vs misuse, correlate daemon/host/registry events |
| “Bỏ dòng socket trong Git nghĩa đã sửa production.” | Pods/containers cũ có thể còn mount, remote creds vẫn tồn tại | Deploy/reconcile runtime, audit mounts, revoke credentials |
| “Xóa Pod là đủ nếu socket đã bị dùng trái phép.” | Host/node/credentials/data có thể đã compromise | IR host scope, rotate/revoke, node rebuild, data integrity |
| “Policy parser lỗi thì coi như 0 host mounts.” | Chưa có evidence, không phải kết quả sạch | Fail closed/`INCONCLUSIVE`, sửa coverage |
| “Negative test phải chứng minh tạo được privileged container từ socket.” | Không cần và nguy hiểm với host thật | Kiểm static/admission denial và endpoint authority qua docs/metadata |
| “Migrate data bằng cách xóa thư mục host rồi deploy PVC.” | Dễ mất dữ liệu, không có rollback/consistency | Backup/snapshot, copy/verify, canary, controlled decommission |

### 19.1. Định nghĩa một kết luận `NO_UNSAFE_HOST_MOUNTS` có thể kiểm chứng

Một kết luận như vậy chỉ có giá trị nếu đi kèm **scope rõ**: những clusters, Docker daemon contexts, namespaces, Pods/controllers, Compose files/profiles, date/time, policy versions, tool permissions và những ranh giới ngoại lệ. Không thể khẳng định “cả hệ thống không có host mounts” nếu chỉ đọc một Deployment. Nên dùng các trạng thái:

```yaml
# Các trạng thái logic minh họa cho dashboard/policy backend.
mount_evaluation_statuses:
  - PASS_IN_SCOPE
  - DENY_HOST_CONTROL_SOCKET
  - DENY_SENSITIVE_HOST_PATH
  - APPROVED_PLATFORM_EXCEPTION
  - INCONCLUSIVE_MISSING_INVENTORY
  - INCONCLUSIVE_PARSER_ERROR
  - RUNTIME_DRIFT_DETECTED
```

Mỗi trạng thái cần có **machine-readable evidence và người review**. Một phép kiểm **nhìn thấy mount** không tự xác nhận user trong container có quyền đọc/ghi/gửi socket; nhưng policy **cấm mount không cần thiết** ngay từ thiết kế để giảm nguy cơ ngay cả khi quyền file thay đổi sau này.

### 19.2. Nhiệm vụ ưu tiên theo loại finding

| Finding | Ưu tiên sơ bộ | Tác vụ |
| --- | --- | --- |
| App public đang dùng rootful Docker socket reachable | **Emergency/security review** | Hạn exposure, cắt socket, IR assessment, remediation ngay theo policy |
| Untrusted CI PR job được mount rootful socket | **High/critical supply-chain risk** | Cách ly runner, thay builder, revoke credentials và audit jobs |
| Pod có read-only kubelet PKI/host cloud credentials mount | **High confidentiality/identity risk** | Remove mount, đánh giá đã đọc/chia sẻ chưa, rotate/revoke nếu cần |
| Writable `/srv/data` bind mount cho app business | **Integrity/availability risk** | Controlled storage migration, backup, tenant isolation |
| Trusted node log agent có read-only host logs và exception đầy đủ | **Review/monitor** | Least-privilege mounts, data classification, expiration |
| App không có host mount nhưng có Docker admin mTLS credential | **Control-plane remote access risk** | Thu hồi credential, chuyển API chức năng hẹp |
| Audit cluster thiếu namespace RBAC hoặc parser lỗi | **INCONCLUSIVE** | Thu đúng quyền/evidence, không báo sạch |

Đây là phân nhóm gợi ý, không phải SLA tuyệt đối; mức ưu tiên thực tế dựa trên exposure, app input, daemon mode, host data, CI trust, node/cluster blast radius và vulnerability intelligence. Không tự kết luận compromise chỉ từ manifest.

## 20. Checklist phòng ngừa và xác minh trước khi phát hành

### 20.1. Preflight: image, Docker daemon và node

- [ ] Docker context/daemon host được xác minh, phân biệt Linux rootful, rootless, remote SSH/mTLS và Docker Desktop/Windows named pipe.
- [ ] Đã liệt kê **control-plane API endpoints**: Docker/BuildKit/containerd/CRI-O/kubelet sockets và remote endpoints có thể truy được theo principal.
- [ ] `docker` group membership/rootless daemon owner/remote client certificates có audit, chỉ trusted admin/build identities có quyền phù hợp.
- [ ] Không có untrusted app/PR runner nào được mount **rootful Docker daemon socket**, dù chỉ `:ro`, non-root hay seccomp.
- [ ] Rootless socket không chia cho untrusted app chỉ vì daemon không chạy root host; CI/cache/registry credentials vẫn được bảo vệ.
- [ ] Đã phân biệt tag/image digest, OCI image signature/SBOM với runtime mounts (image trusted **không tự nghĩa Pod trusted**).
- [ ] Các nguồn Docker bind mount được kiểm trên **daemon host**, không nhầm local CLI source path.

### 20.2. Host filesystem mounts và dữ liệu bí mật

- [ ] App workloads không mount `/`, `/etc`, `/root`, host SSH/cloud credentials, kubelet PKI/state, Docker/containerd data root hoặc `/proc`, `/sys`, `/dev` host khi không có exception cực kỳ rõ.
- [ ] Mọi `hostPath`/bind source được phân loại **socket control API / host identity secret / mutable host system / business data / nonsecret curated input**.
- [ ] `readOnly` được đánh giá đúng: hạn ghi file, **không tự hạn đọc secret hoặc socket API methods**.
- [ ] `DirectoryOrCreate`, `FileOrCreate`, symlinks, nested mounts, propagation/subPath và node-dependent paths đã được xem xét.
- [ ] Không có secrets trong ConfigMap, Dockerfile `ARG/ENV`, application logs, image layers, registry push tokens được mount vào app.
- [ ] App data dùng **PVC/managed storage/object storage** theo ownership/encryption/backup/tenant policy, không dùng writable host path tùy ý.
- [ ] Temp data dùng `emptyDir`/tmpfs/managed volumes có size/quota/permission phù hợp, không làm đầy node disk.
- [ ] Các Secret/ServiceAccount tokens app nhận thực sự cần thiết, có scope/TTL/audit/rotation; rootless/remote daemon credentials cũng được quản lý.

### 20.3. Docker/Compose controls

- [ ] `docker compose config` của đúng files/overrides/profiles/env đã được kiểm, không chỉ đọc một fragment.
- [ ] Docker effective mount inventory (`docker inspect .Mounts`) đã được kiểm với quyền trusted admin, không dump env/secrets.
- [ ] Workload app chạy non-root/no-new-privileges/caps dropped/read-only rootfs khi phù hợp, **nhưng không dựa vào các lớp đó để cho phép socket**.
- [ ] Khi cần bind mount nonsecret file, source exact, tồn tại sẵn, `readonly`, mount propagation và permissions đã review.
- [ ] Không bật `privileged`, `hostNetwork`, `hostPID` hoặc mount `/var/lib/docker` chỉ để sửa build/logging workflow.
- [ ] Các data mounts cũ được migrate có backup/consistency/test/rollback; không xóa dữ liệu host khi chưa verify.

### 20.4. Kubernetes admission và runtime verification

- [ ] Application namespaces dùng PSA Baseline/Restricted `enforce` phù hợp, không nhầm `warn` hoặc `audit` là từ chối.
- [ ] VAP/Kyverno/Gatekeeper deny `spec.volumes[*].hostPath` ở đúng namespace/Pods/controllers, có bindings/ownership/audit và fail behavior.
- [ ] Có chính sách cho init/ephemeral containers, controller Pod templates và workload tạo ngoài GitOps; không chỉ Pod chính.
- [ ] Các exception node agents có **exact path, node pool, workload identity, volume mode, owner, approver, expiry** và chứng cứ cần thiết.
- [ ] Không cho app service accounts sửa namespace PSA labels, admission policies, VAP bindings hoặc tạo privileged Pods tùy ý.
- [ ] SecurityContext đúng: non-root, caps dropped, seccomp/LSM, no privilege escalation, no unnecessary host namespaces.
- [ ] Đã chạy fixtures **negative hostPath DENY / positive emptyDir PASS** qua static policy/server dry-run khi môi trường cho phép.
- [ ] Đã inventory actual Pod specs/volumes/volumeMounts/node/imageIDs, including old Pods, sidecars, init containers và controller-generated workload.
- [ ] Nếu inventory RBAC thiếu hoặc policy controller lỗi, trạng thái **INCONCLUSIVE**, không khai 0 unsafe mounts.
- [ ] Có monitoring drift nếu manifest bị sửa để thêm socket, hostPath, privileged hoặc network/control-plane credentials.

### 20.5. CI/build/registry và logging alternatives

- [ ] Untrusted PR CI jobs không dùng shared rootful Docker daemon socket, host KMS key, prod registry push token hoặc broad cloud IAM.
- [ ] Builder replacement (isolated BuildKit/rootless/Buildah/managed/ephemeral VM) được review userns/kernel/network/privileges/cache/secret handling.
- [ ] Không dùng DinD privileged trong shared tenant node chỉ vì đã bỏ host socket; risk/exception riêng được review.
- [ ] Build-time secrets dùng BuildKit secret/SSH mounts theo policy, không bake private keys/tokens vào layers/history/logs.
- [ ] Release CI dùng signed image digest/provenance/SBOM/scans và registry credentials scoped; không được chấp nhận untrusted source build làm production release.
- [ ] App logs dùng stdout/stderr, Kubernetes logs API, OTLP hoặc platform-managed collector thay vì Docker socket direct.
- [ ] Node agents có mount exceptional chỉ được cấp quyền vừa đủ và theo dõi security/PII/egress logs.
- [ ] Remote Docker/mTLS/SSH credentials bị giới hạn đúng owner/API authority; transport encryption không bị coi như Docker API authorization.

### 20.6. Incident readiness và remediation closure

- [ ] Có runbook **socket/hostPath exposure** tách biệt với confirmed host/cluster compromise.
- [ ] Có audit cho unauthorized daemon/container changes, host file integrity, Kubernetes API/registry/cloud credential use và securityContext drift.
- [ ] Khi nghi compromised, có quy trình bảo toàn forensic evidence, containment, credential rotation/revoke, node/runner replacement và data integrity recovery.
- [ ] Không force-delete stateful Pods hoặc restart hosts gây mất evidence/data nếu chưa có SRE/IR approval.
- [ ] Đã xóa mount khỏi **effective runtime**, không chỉ PR; actual Pod specs/node placements và Docker mount metadata được kiểm lại.
- [ ] Các quyền cũ như `docker` group, SSH key/daemon mTLS, registry/cloud tokens được thu hồi nếu không còn dùng.
- [ ] Các policy exceptions hết hạn bị chặn/review, không có bypass `*` hay skip vô thời hạn.
- [ ] Có owner, timestamp, tool version, cluster/daemon context, policy revision, CI run và evidence reference trong báo cáo.
- [ ] Ticket chỉ đóng `RISK_MITIGATED_VERIFIED` khi app vẫn hoạt động, host control capability đã bị loại và incident/credential scope được đánh giá đầy đủ.

## Tài liệu kỹ thuật tham khảo

Khi áp dụng vào một phiên bản Docker/Kubernetes cụ thể, cần đối chiếu **tài liệu chính thức và trạng thái thực tế của daemon, CNI, CSI, admission controller và node OS**. Các ví dụ trong bài là **mẫu phòng thủ có placeholders**, không phải chứng cứ đã chạy trên hệ thống thật:

1. [Docker Engine — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): bảo vệ UNIX socket, SSH và mTLS; quyền của client certificate.
2. [Docker Engine — Docker daemon attack surface](https://docs.docker.com/engine/security/): mức độ nhạy cảm của daemon rootful, host bind mounts và API authority.
3. [Docker Engine — Linux post-installation: manage Docker as non-root](https://docs.docker.com/engine/install/linux-postinstall/): quyền nhóm `docker` trên rootful daemon.
4. [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/): khác rootful/userns-remap và các điều kiện hệ thống.
5. [Docker Engine — Rootless tips](https://docs.docker.com/engine/security/rootless/tips/): default `$XDG_RUNTIME_DIR/docker.sock` và runtime details.
6. [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): read-only, source path daemon host, nested mounts, propagation và Desktop.
7. [Docker Engine — Configure remote access for Docker daemon](https://docs.docker.com/engine/daemon/remote-access/): nguy cơ remote daemon endpoint, SSH/TLS.
8. [Dockerfile reference — BuildKit `RUN --mount=type=secret/ssh`](https://docs.docker.com/reference/dockerfile/): secrets trong build, không bake vào image.
9. [Moby BuildKit — Rootless BuildKit](https://github.com/moby/buildkit/blob/master/docs/rootless.md): user namespaces, limitations và builder deployment.
10. [Kubernetes — Volume types, `hostPath` security warnings](https://kubernetes.io/docs/concepts/storage/volumes/): node credentials, host filesystem, read-only và hostPath types.
11. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): `hostPath` bị cấm ở Baseline/Restricted và các control khác.
12. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): mode `enforce`, `warn`, `audit` và namespace labels.
13. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL, Binding, matchResources, failurePolicy và validation actions.
14. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `automountServiceAccountToken: false` và projected identity.
15. [Kubernetes — Configure a security context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID, capabilities, seccomp, no-privilege-escalation và volume ownership.
16. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): hạn lateral movement/egress (không thay host UNIX socket controls).

## Kết luận

**Không mount Docker socket và thư mục host nhạy cảm vào workload ứng dụng là một quyết định ranh giới quyền, không chỉ là một quy tắc làm đẹp YAML.** Với Docker Engine rootful, quyền truy `/var/run/docker.sock` có thể biến process trong container thành client quản trị host daemon, bất kể container có `USER 10001`, `read_only`, drop capabilities hay `:ro` trên socket. Với các host paths chứa keys, kubelet state, OS config và business data, chỉ **đọc** cũng có thể lộ credential; quyền **ghi** hoặc API access còn có thể ảnh hưởng trực tiếp tính toàn vẹn và khả dụng của node/cluster.

Trong `DEVSECOPS_CONTAINER_SECURITY`, giải pháp bền vững là **loại bỏ capability không cần thiết**, chuyển build/logging/config/data sang **builder/telemetry/API/ConfigMap/Secret/PVC được phân quyền đúng**, cấm `hostPath` ở application namespaces bằng PSA/VAP và kiểm **effective Compose/Kubernetes runtime mounts**, không chỉ PR. Các node agents thật sự cần host access phải có **exception exact scope, owner, thời hạn, admission/RBAC và audit**. Khi phát hiện mount sai ở production, hãy **phân biệt exposure với compromise, thu hồi quyền cũ, bảo toàn evidence và kiểm host/credentials/data theo IR**. **Thành công không phải một scanner báo “không thấy docker.sock”, mà là có bằng chứng rằng đúng workload đang chạy không thể tiếp cận host control-plane hoặc những tài nguyên host vượt quá quyền đã được phê duyệt.**
