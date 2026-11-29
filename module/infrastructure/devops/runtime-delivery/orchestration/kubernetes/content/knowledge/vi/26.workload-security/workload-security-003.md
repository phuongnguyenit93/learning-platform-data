# ReadOnlyRootFilesystem, allowPrivilegeEscalation và Linux capabilities

## 1. Vấn đề thực tế: container hoạt động nhưng có nhiều đặc quyền hơn mức cần thiết

Một ứng dụng web chạy trong `Deployment` và phục vụ HTTP ở cổng 8080. Để “chữa nhanh” lỗi khởi động, nhóm phát triển cho container chạy root, bật `privileged: true` và để mặc định filesystem có thể ghi. Ứng dụng hoạt động, nhưng khi một lỗ hổng thực thi mã từ xa xuất hiện, tiến trình bị chiếm quyền có thể sửa các file trong lớp filesystem của container, lợi dụng Linux capabilities được cấp sẵn và tìm cơ hội leo đặc quyền.

Ba cấu hình Kubernetes giúp giảm một số rủi ro này:

- `readOnlyRootFilesystem: true`: mount **root filesystem của container ở chế độ chỉ đọc**.
- `allowPrivilegeEscalation: false`: yêu cầu runtime Linux thiết lập cơ chế ngăn tiến trình tăng quyền qua `exec`, thông thường dựa trên cờ kernel `no_new_privs`.
- `capabilities: {drop: ["ALL"]}`: bỏ các Linux capabilities mặc định của container; chỉ `add` lại capability tối thiểu nếu ứng dụng thực sự cần.

**Ba cơ chế này không tương đương nhau, không thay thế nhau và không tạo ranh giới bảo mật tuyệt đối.** Một container không có quyền root vẫn có thể làm lộ dữ liệu mà UID của nó được phép đọc, gọi API bằng token sẵn có, gửi lưu lượng qua mạng hoặc gây lỗi ứng dụng. Một container root filesystem chỉ đọc vẫn có thể ghi vào volume được mount riêng nếu có quyền.

Bài học thuộc chương **Bảo mật workload** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trọng tâm là áp dụng cấu hình bảo mật cho Pod/Deployment, kiểm chứng hành vi runtime, kết hợp với ServiceAccount, RBAC, networking, storage, scheduling và cách vận hành workload an toàn theo trạng thái mong muốn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác `readOnlyRootFilesystem` bảo vệ phần nào và phần nào **vẫn ghi được**.
2. Mô tả vai trò của `allowPrivilegeEscalation: false` và giới hạn của Linux `no_new_privs`.
3. Phân biệt **root UID**, `privileged` và **Linux capabilities**, không nhầm ba khái niệm này.
4. Dùng `capabilities.drop: ["ALL"]` và chỉ thêm capability có lý do rõ như `NET_BIND_SERVICE`.
5. Đặt đúng các trường ở `containers[].securityContext`, `initContainers[].securityContext` và `Pod.spec.securityContext`.
6. Giải thích quan hệ với Pod Security Standards **Baseline/Restricted**, `runAsNonRoot` và `seccompProfile: RuntimeDefault`.
7. Sửa ứng dụng có yêu cầu ghi `/tmp`, cache hoặc PID file bằng writable volume tối thiểu, **không** tắt toàn bộ cơ chế hardening.
8. Kiểm tra một Deployment HTTP non-root trên cổng 8080 với root filesystem chỉ đọc, không tăng quyền và không capabilities.
9. Phân biệt thất bại do Pod Security admission, filesystem read-only, Linux permissions, thiếu capability, seccomp hoặc application configuration.
10. Thiết kế quy trình rollout, kiểm thử đối chứng, audit, rollback và cleanup an toàn.

> **Phạm vi thực hành:** Chỉ tạo resource trong namespace **`workload-security-lab`** dành riêng cho học tập. Không tạo Pod privileged, hostNetwork hay hostPath để kiểm tra “leo quyền”, không chạy exploit, không yêu cầu root trên node, không sửa admission policy/Pod Security labels của namespace dùng chung. Các ví dụ cấu hình không an toàn ở phần lý thuyết **không được áp dụng lên cluster**.

## 2. Ba lớp bảo vệ khác nhau trong một Pod

### 2.1. Bảng đối chiếu

| Cơ chế | Giới hạn chính | Không bảo đảm |
| --- | --- | --- |
| `readOnlyRootFilesystem: true` | Không ghi thay đổi vào **root filesystem container** | Không chặn ghi vào `emptyDir` hoặc PVC **được mount writable** khi UID/GID có quyền; ConfigMap/Secret volume thông thường chỉ đọc và không bị biến thành writable; không chặn network |
| `allowPrivilegeEscalation: false` | Ngăn việc tăng quyền qua thực thi chương trình đặc quyền/setuid/file capabilities trong Linux theo `no_new_privs` | Không xóa quyền sẵn có, không làm một tiến trình đang root thành non-root |
| `capabilities.drop: ["ALL"]` | Bỏ các capability Linux mà runtime có thể cấp cho container | Không thay user/group UID, không biến filesystem thành read-only, không ngăn dùng token/API |
| `runAsNonRoot: true` | Yêu cầu process không chạy với UID root | Không tự drop capabilities hay tắt mọi quyền truy cập |
| `runAsUser: 10001` | Chọn UID cụ thể trong container | Không bảo đảm UID có quyền đọc/ghi mount hoặc image |
| `privileged: false` | Không bật chế độ container privileged | Không bảo đảm các capability khác đã drop |
| `seccompProfile: RuntimeDefault` | Dùng seccomp profile mặc định của container runtime | Không thay RBAC, Linux capabilities hoặc file permissions |
| `automountServiceAccountToken: false` | Không tự mount token API tiêu chuẩn | Không thay quyền RBAC đã cấp hoặc xóa mọi credential khác |
| NetworkPolicy / RBAC | Hạn chế lưu lượng Pod / quyền Kubernetes API | Không trực tiếp thay Linux security context |

Những lớp này áp dụng ở **các bề mặt tấn công khác nhau**. Thiết kế tốt là kết hợp chúng theo quyền tối thiểu, rồi chạy kiểm thử chức năng để đảm bảo ứng dụng vẫn hoạt động.

### 2.2. Sơ đồ phòng vệ

```mermaid
flowchart TB
    APP["Application process trong container"] --> UID["Non-root UID/GID"]
    APP --> NNP["NoNewPrivs: không tự tăng đặc quyền"]
    APP --> CAPS["Drop ALL Linux capabilities"]
    APP --> FS["Read-only container rootfs"]
    FS --> VOL["Volume ghi được có chủ đích: /tmp"]
    APP --> SECCOMP["Seccomp RuntimeDefault"]
    APP --> TOKEN["Không mount token API nếu không cần"]
    APP --> NET["NetworkPolicy / app auth"]
    POLICY["Admission + Pod Security"] -. "kiểm tra cấu hình" .-> APP
```

**Câu hỏi thiết kế:** Với mỗi quyền đang tồn tại, hãy hỏi ứng dụng **cần gì để hoàn thành nhiệm vụ**. Một HTTP server thường không cần `CAP_SYS_ADMIN`, không cần chạy root và không cần ghi lên `/etc`. Nhưng một ứng dụng tạo temporary files có thể cần một thư mục ghi được, và thư mục đó nên được cấp riêng.

## 3. `readOnlyRootFilesystem`: root filesystem chỉ đọc là gì?

### 3.1. Root filesystem thuộc container, không phải toàn bộ Pod

Container image gồm các lớp filesystem. Khi container chạy thông thường, runtime cung cấp một lớp ghi để chương trình có thể tạo/sửa file bên trong root filesystem theo quyền Linux. Với:

```yaml
securityContext:
  readOnlyRootFilesystem: true
```

root filesystem container được mount read-only. Lệnh ghi vào một đường dẫn trên rootfs (không có volume mount ghi đè) thường thất bại với lỗi `Read-only file system`, bất kể process là root hay non-root.

**Đây là thuộc tính của mỗi container**, không phải trường được đặt một lần dưới `Pod.spec.securityContext`. Nếu Pod có app container, sidecar, init container, cần đánh giá từng container tương ứng.

### 3.2. Những vị trí nào thường nằm trên rootfs?

Ví dụ ứng dụng có thể cố ghi:

| Đường dẫn / hành vi | Nguyên nhân thường gặp | Điều gì xảy ra với rootfs RO? |
| --- | --- | --- |
| `/tmp/app.tmp` | Temporary files, upload, unzip | Không ghi nếu `/tmp` nằm trên rootfs |
| `/var/log/app.log` | File-based logging | Không tạo/sửa file nếu không có writable mount |
| `/var/cache/nginx` | HTTP proxy cache, nginx temp files | Có thể fail startup/request |
| `/run/app.pid` hoặc `/var/run` | PID file, Unix socket | Có thể fail nếu directory trên rootfs |
| `/etc/app/config.yml` | Tự sửa cấu hình lúc boot | Không ghi; nên tách cấu hình và data |
| `/usr/local/lib/...` | Installer/runtime cập nhật package | Không ghi; image nên được build sẵn |
| `/home/app/.cache` | Cache thư viện hoặc SDK | Không ghi nếu không có writable mount |
| `/opt/app/uploads` | Uploads/data nghiệp vụ | Cần volume và chiến lược retention phù hợp |

Không nên kết luận “ứng dụng cần chạy privileged” chỉ vì log báo `EROFS` hoặc `Permission denied`. Trước tiên phân biệt **filesystem đang RO** với **UID/GID không được quyền ghi**.

### 3.3. Read-only rootfs **không** làm mọi filesystem trong Pod chỉ đọc

Kubernetes mount volumes độc lập với root filesystem. Ví dụ:

```yaml
# Trích đoạn Container spec
volumeMounts:
  - name: tmp
    mountPath: /tmp
  - name: data
    mountPath: /data
  - name: config
    mountPath: /etc/app/config
    readOnly: true
```

Nếu `tmp` là `emptyDir` ghi được và `data` là PVC ghi được, tiến trình vẫn có thể ghi vào chúng theo filesystem permissions, ngay cả khi container bật `readOnlyRootFilesystem: true`.

**Đừng nhầm**:

- `readOnlyRootFilesystem: true`: thuộc container `securityContext`.
- `volumeMounts[].readOnly: true`: thuộc **một mount** của volume.
- `PersistentVolumeClaim.accessModes` như `ReadWriteOnce`: chỉ mô tả khả năng sử dụng volume theo topology/driver, không tương đương với mount flag read-only.
- `imagePullPolicy`: cơ chế kéo image, không liên quan quyền ghi rootfs.

### 3.4. Volume đúng loại cho dữ liệu đúng vòng đời

| Nhu cầu | Khả năng phù hợp | Cẩn trọng |
| --- | --- | --- |
| File tạm, cache có thể bỏ | `emptyDir` giới hạn dung lượng | Bị xóa khi Pod kết thúc; dùng ephemeral storage budget |
| Temporary files không ghi lên disk node | `emptyDir.medium: Memory` | Dùng tmpfs; tính vào tiêu thụ memory, cần `sizeLimit` và memory limits |
| Dữ liệu cần giữ sau Pod recreation | PVC/PV | Cần reclaim, backup, access modes, node/zone topology |
| App config không nhạy cảm | ConfigMap mount read-only | Không dùng ConfigMap như storage ghi runtime |
| Thông tin bí mật | Secret mount/secret manager | Giảm exposure, không chép Secret vào writable rootfs |
| Logs | stdout/stderr | Collector/runtime giữ và gửi logs, hạn chế file log tự quản |

Mục tiêu là **chỉ mở đúng mount path có nhu cầu ghi**, không tháo `readOnlyRootFilesystem` của toàn container.

### 3.5. Quyền ghi vào volume vẫn chịu UID/GID

Một `emptyDir` được mount read-write không đồng nghĩa user `10001` có thể tạo file ở đó. Ownership/mode của thư mục, `fsGroup`, securityContext của Pod, volume plugin và policy nền tảng đều ảnh hưởng.

Ví dụ Pod:

```yaml
# Trích đoạn Pod.spec
securityContext:
  runAsUser: 10001
  runAsGroup: 10001
  fsGroup: 10001
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: 16Mi
```

`fsGroup` có thể khiến volume hỗ trợ thuộc nhóm cho phép container ghi theo chính sách của kubelet/plugin. Không giả định `fsGroup` có cùng hành vi cho mọi CSI/PVC; cần kiểm tra mount ownership thực tế. **Không dùng privileged initContainer để `chmod 777` mọi đường dẫn** chỉ vì không hiểu UID/GID.

### 3.6. Những thứ rootfs RO **không** giải quyết

- Data ở mount PVC ghi được vẫn có thể bị sửa/xóa bởi process có quyền.
- Secrets có thể bị đọc nếu mount hoặc environment cho phép.
- API token đã mount vẫn có thể được dùng theo RBAC.
- Network egress vẫn có thể ra ngoài nếu không bị policy/firewall hạn chế.
- Lỗ hổng kernel/runtime không tự bị xóa đi.
- Một tiến trình có đặc quyền, hostPath mount hoặc device access vẫn có rủi ro riêng.
- Read-only rootfs không thay thế signature/SBOM/image vulnerability scanning.

## 4. `allowPrivilegeEscalation: false` và Linux `no_new_privs`

### 4.1. Ý nghĩa theo Linux

Ví dụ:

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

Trên Linux, cấu hình này yêu cầu runtime ngăn tiến trình trong container **giành thêm đặc quyền qua việc thực thi một binary** theo cơ chế kernel `no_new_privs`.

Ví dụ cổ điển ở Linux là executable có `setuid` bit hoặc file capabilities. Nếu process non-root chạy binary mà bình thường có thể khiến quyền tăng nhờ metadata executable, `no_new_privs` giới hạn sự tăng quyền đó theo ngữ nghĩa kernel.

Không cần tạo file `setuid` hay thử exploit trên cluster để học cơ chế này. Chỉ cần hiểu vì sao một process có thể được “tặng” thêm quyền khi `exec` một chương trình, và vì sao tắt escalation làm giảm bề mặt đó.

### 4.2. `no_new_privs` không có nghĩa “không có quyền”

Nếu process vốn chạy UID 0 hoặc đã được runtime cấp capability, `allowPrivilegeEscalation: false` **không tự xóa những quyền đang có**. Nó không tự:

- Đổi UID root thành UID 10001.
- Thu hồi quyền đọc Secret/ConfigMap được mount.
- Xóa Linux capabilities mà container đã có.
- Chặn kết nối mạng hay các Kubernetes API requests.
- Biến container privileged thành một sandbox an toàn.
- Sửa lỗi CVE của image, kernel hoặc runtime.

Vì vậy nó cần kết hợp với `runAsNonRoot`, `capabilities.drop`, `seccomp` và giới hạn mounts/token.

### 4.3. Quan hệ với `privileged` và `CAP_SYS_ADMIN`

Theo ngữ nghĩa Kubernetes, `allowPrivilegeEscalation` **luôn có hiệu lực true** khi container chạy `privileged: true` hoặc có capability `CAP_SYS_ADMIN`. Các cấu hình này xung đột với mục tiêu không tăng quyền.

Ví dụ **anti-pattern để nhận diện, không áp dụng**:

```yaml
# Chỉ đọc: không đưa vào workload
securityContext:
  privileged: true
  allowPrivilegeEscalation: false
  capabilities:
    add: ["SYS_ADMIN"]
```

Đừng nghĩ field `allowPrivilegeEscalation: false` ở đây tạo bảo vệ đầy đủ. `privileged` và `SYS_ADMIN` có ảnh hưởng đặc quyền rất lớn; Pod Security admission có thể từ chối cấu hình này.

### 4.4. Quan sát `NoNewPrivs` an toàn

Trên Linux, `/proc/self/status` thường có trường `NoNewPrivs`:

```text
NoNewPrivs:   1
```

Có thể đọc trường đó trong Pod lab bằng `kubectl exec`/`grep`. Giá trị `1` là **một bằng chứng cấu hình runtime**; nó không chứng minh mọi ranh giới kernel, admission, RBAC hoặc networking đều an toàn.

Nếu runtime/OS không cho đọc `/proc` hoặc tên trường khác nhau, dùng Pod spec/admission và tài liệu runtime. Không cần chạy binary setuid hay thiết bị kernel để xác minh.

### 4.5. Windows containers khác Linux

`allowPrivilegeEscalation` và Linux capabilities là khái niệm **Linux-specific**. Windows containers có mô hình token/privilege và Windows-specific security options khác. Không áp nguyên xi các ví dụ Linux `runAsUser: 10001`, `capabilities.drop` hoặc `seccompProfile` lên Windows workloads.

Khi manifest dùng `spec.os.name: windows` hoặc được schedule trên Windows nodes, kiểm tra Pod Security Standards và schema tương thích theo phiên bản Kubernetes; không coi một field Linux bị bỏ qua là bảo vệ đã được thực thi.

## 5. Linux capabilities: root không còn là một công tắc duy nhất

### 5.1. Capabilities dùng để làm gì?

Linux tách nhiều khả năng đặc quyền truyền thống của root thành các **capabilities**. Thay vì “có toàn bộ quyền root hoặc không có”, tiến trình có các tập capability khác nhau. Container runtime có thể cung cấp một tập capability mặc định.

Một số ví dụ:

| Capability (không có tiền tố `CAP_` trong YAML) | Khả năng điển hình | Tại sao cần review |
| --- | --- | --- |
| `NET_BIND_SERVICE` | Bind vào các cổng Internet “privileged” theo cấu hình Linux | Web app nên ưu tiên cổng cao 8080 khi có thể |
| `NET_RAW` | Raw/packet sockets | Hiếm khi cần cho web app; có thể hỗ trợ một số kỹ thuật mạng nhạy cảm |
| `NET_ADMIN` | Thay đổi cấu hình mạng, route/firewall tùy namespace | Rủi ro lớn, không cấp để chữa lỗi DNS |
| `SYS_ADMIN` | Tập thao tác quản trị rất rộng | Cực kỳ nhạy cảm, tránh cấp cho ứng dụng |
| `SYS_PTRACE` | Trace/debug process khác theo điều kiện kernel | Có thể tăng rủi ro đọc memory |
| `DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền file DAC | Giảm ý nghĩa của file permissions |
| `SETUID` / `SETGID` | Điều khiển UID/GID theo quy tắc kernel | Không cần cho hầu hết HTTP services |
| `CHOWN` | Thay owner của file theo điều kiện kernel | Không nên cấp chỉ để sửa ownership app ngẫu nhiên |
| `MKNOD` | Tạo device special files theo điều kiện kernel | Không cần cho đa số workloads |
| `KILL` | Signal processes vượt quyền bình thường | Hạn chế khi không có nhu cầu |

Tên trong Kubernetes `securityContext.capabilities` **không có tiền tố `CAP_`**: dùng `NET_BIND_SERVICE` chứ không phải `CAP_NET_BIND_SERVICE`. Trong tài liệu kernel hoặc `/proc` có thể xuất hiện tên dạng `CAP_NET_BIND_SERVICE`.

### 5.2. Các tập capability trong Linux

Khi đọc kernel/process status, bạn có thể gặp:

- **Permitted**: tập quyền process có thể bật thành effective theo quy tắc.
- **Effective**: capabilities đang có hiệu lực để kiểm tra quyền kernel.
- **Inheritable**: khả năng đi qua `exec` theo các điều kiện.
- **Bounding**: giới hạn trần khả năng nhận capability qua exec.
- **Ambient**: cơ chế giữ một số capability khi exec executable thường theo quy tắc Linux.

Trong `/proc/self/status`, các bitmask tương ứng có tên như `CapPrm`, `CapEff`, `CapBnd`, `CapInh`, `CapAmb`. Đọc hex bitmask **không tự chứng minh** app đã được harden toàn diện; cần đối chiếu runtime và luật kernel cụ thể.

### 5.3. Bỏ tất cả capabilities trong container

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

Đây là baseline thích hợp cho nhiều ứng dụng web, API, queue consumer và batch jobs không cần thao tác kernel đặc biệt.

**Đừng nhầm `drop: ["ALL"]` với `privileged: false`.** `privileged: false` không có nghĩa runtime không cấp capability mặc định; `drop ALL` yêu cầu loại bỏ những capability đó.

### 5.4. Chỉ thêm lại khi có yêu cầu được xác nhận

Nếu một process thực sự cần bind cổng thấp (dưới ngưỡng `net.ipv4.ip_unprivileged_port_start` của network namespace), có thể cần:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

Tuy nhiên:

- Một số runtime/node/network namespace có `net.ipv4.ip_unprivileged_port_start` khác mặc định truyền thống **1024**, thậm chí cho phép non-root bind cổng 80 mà không cần capability.
- Nên ưu tiên cho app nghe **8080** rồi dùng `Service.port: 80`, `targetPort: 8080`. Kubernetes Service định tuyến được hai số cổng khác nhau.
- Nếu cần thêm `NET_BIND_SERVICE`, phải chứng minh bằng test chức năng và review.
- Không thêm `SYS_ADMIN`, `NET_ADMIN`, `DAC_OVERRIDE` theo kiểu “thử cho hết lỗi”.

**Pod Security Restricted** trên Linux cho phép `drop: ["ALL"]` và một số ngoại lệ như chỉ bổ sung `NET_BIND_SERVICE`; nó không cho tùy ý `add` các capability nguy hiểm.

### 5.5. Capability không thay root filesystem và UID

Một process chạy UID 10001 có `NET_BIND_SERVICE` vẫn là non-root; process UID 0 nhưng drop ALL có thể còn quyền file theo DAC của UID 0 ở một số tình huống nhưng thiếu capability đặc biệt. Quyền file, namespace, kernel syscalls và capability kiểm tra khác nhau.

Đừng suy ra “đã drop ALL nên root an toàn” hoặc “đã runAsNonRoot nên không cần drop ALL”. Chọn cả hai trừ khi có yêu cầu cụ thể được chấp thuận.

## 6. Trường nào ở Pod, trường nào ở Container?

### 6.1. Cấu trúc YAML đúng

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-example
  namespace: workload-security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: python:3.12-alpine
      command: ["python", "-B", "-m", "http.server", "8080"]
      securityContext:
        privileged: false
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Đây là ví dụ cấu trúc để hiểu field placement; lab đầy đủ ở phần sau có volume, readiness và resources.

- `spec.securityContext` tại **Pod** đặt defaults dùng được bởi container như UID/GID, `fsGroup` và seccomp profile.
- `spec.containers[].securityContext` đặt `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, `capabilities`, `privileged`.
- Container-level setting có thể **override** Pod-level setting nếu cùng trường được hỗ trợ ở cả hai cấp.
- Ba hardening fields trọng tâm **không có trường tương đương tại `Pod.spec.securityContext`** để áp toàn Pod.

### 6.2. Sidecar, init container và ephemeral container

Một Pod có thể chứa:

- `containers[]`: app và sidecars thường.
- `initContainers[]`: init containers, trong đó có thể có init sidecars theo cơ chế hỗ trợ.
- `ephemeralContainers[]`: container debug được thêm qua API đặc thù nếu cluster cho phép.

Đừng chỉ kiểm tra container `app` rồi bỏ sót init container chạy root, capability nguy hiểm hoặc writable rootfs. Với Kubernetes Pod Security Standards, validation được áp theo phạm vi container fields được chuẩn định nghĩa, bao gồm init/ephemeral containers ở các trường liên quan.

Một initContainer privileged có thể làm thay đổi ownership/permission của volume, tạo điều kiện không mong muốn cho app sau đó. Không dùng cách này trong lab chỉ để `chmod 777` một directory.

### 6.3. Field trên Deployment/StatefulSet/Job nằm ở Pod template

Với Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: example
  namespace: workload-security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: example
  template:
    metadata:
      labels:
        app: example
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
      containers:
        - name: app
          image: python:3.12-alpine
          securityContext:
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
```

Trong bài thực hành, xem đây là mẫu field placement. Với controller, thay `spec.template.spec` sẽ tạo **rollout Pod mới**; không cố patch securityContext trên Pod đã tạo như thay một ConfigMap.

### 6.4. Vì sao container-level và Pod-level phải được review cùng nhau?

Ví dụ Pod `runAsNonRoot: true` nhưng một container override `runAsUser: 0` sẽ có vấn đề validation/startup theo runtime/admission. Hoặc Pod seccomp RuntimeDefault nhưng container override seccomp Unconfined có thể vi phạm chính sách Restricted.

Để kiểm tra cấu hình cuối cùng, xem **Pod object đã được admission chấp nhận**, không chỉ Helm values hay manifest nguồn; admission webhook có thể mutate/default fields. Khi gặp xung đột, kiểm tra Pod Events và policy tổ chức.

## 7. Pod Security Standards: Baseline khác Restricted

### 7.1. Pod Security Standards là tiêu chuẩn chính sách

Kubernetes định nghĩa các profile khái quát:

- **Privileged**: gần như không hạn chế Pod security fields theo PSS.
- **Baseline**: chặn các kiểu cấu hình đặc quyền phổ biến, như privileged containers và nhiều capability nguy hiểm.
- **Restricted**: chặt hơn, hướng tới non-root, không tăng đặc quyền, drop capabilities và seccomp an toàn trên Linux.

Việc một cluster có Pod Security Standards trong tài liệu **không có nghĩa Pod Security Admission đang enforce**. Phải đọc chính sách namespace và các admission controllers thực tế (PSA, Gatekeeper, Kyverno hoặc sản phẩm khác).

### 7.2. Các yêu cầu Linux quan trọng ở Restricted

Tùy phiên bản Kubernetes và Pod Security Standards áp dụng:

| Field / khả năng | Baseline | Restricted trên Linux |
| --- | --- | --- |
| `privileged: true` | Không cho | Không cho |
| `allowPrivilegeEscalation` | Có thể không bị yêu cầu false chỉ bởi Baseline | Yêu cầu false ở Linux theo chuẩn |
| `capabilities.drop` | Không nhất thiết drop ALL | Yêu cầu có `ALL` |
| `capabilities.add` | Chỉ cho subset an toàn theo Baseline | Chỉ cho `NET_BIND_SERVICE` nếu cần |
| `runAsNonRoot` / `runAsUser` | Không nhất thiết non-root theo Baseline | Yêu cầu cấu hình non-root phù hợp |
| `seccompProfile` | Cấm Unconfined tường minh theo điều kiện chuẩn | Yêu cầu RuntimeDefault hoặc Localhost hợp lệ |
| Host namespaces, hostPath, host ports | Nhiều hạn chế | Nghiêm ngặt hơn hoặc tương ứng |
| `readOnlyRootFilesystem` | **Không phải yêu cầu mặc định** | **Cũng không bắt buộc theo PSS Restricted** |

**Chi tiết thường bị hiểu sai:** `readOnlyRootFilesystem: true` là hardening tốt, nhưng **không phải một trong các điều kiện bắt buộc mặc định của Pod Security Restricted**. Nếu tổ chức yêu cầu rootfs RO, đó có thể là policy bổ sung của Kyverno/Gatekeeper/admission hoặc security baseline riêng.

### 7.3. PSA enforce, warn và audit khác nhau

Namespace có thể mang các nhãn cấu hình Pod Security Admission:

```yaml
# Metadata minh họa để đọc, KHÔNG áp lên namespace dùng chung
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

- `enforce`: chặn Pod không đạt policy ở admission.
- `warn`: trả cảnh báo cho người tạo Pod nhưng không tự chặn theo cơ chế warn.
- `audit`: ghi chú sự kiện audit cho request vi phạm theo cấu hình.
- `*-version`: pin phiên bản tiêu chuẩn hoặc dùng lựa chọn tương ứng.

**Đừng tự đặt `enforce: restricted` trên namespace production**: có thể chặn rollout/Job mới của workload hiện hữu. Lab chỉ đọc labels/admission hiện có, không thay chúng.

### 7.4. Một Pod được PSA chấp nhận chưa chắc đã “an toàn”

PSA kiểm tra cấu hình Pod theo chuẩn áp dụng, không chạy vulnerability scanner, không xác thực app auth logic, không đảm bảo Secret được dùng đúng cách, không bảo vệ mọi network path và không tự phát hiện application RCE.

Một Pod đạt Restricted vẫn nên có:

- Image cập nhật và pin digest trong production.
- Rootfs RO nếu app hỗ trợ.
- API token không auto-mount nếu không cần.
- RBAC tối thiểu, Pod/Namespace labels có governance.
- NetworkPolicy và app auth/TLS.
- Resource requests/limits, probes, logging và backup phù hợp.

## 8. Thiết kế manifest hợp lý cho web app non-root

### 8.1. Cấu hình cơ sở an toàn

Ứng dụng demo dùng **Python standard library HTTP server** để tránh phụ thuộc Nginx cần ghi `/var/cache/nginx` hay PID file. Nó nghe TCP **8080**, phục vụ một trang `index.html` từ ConfigMap chỉ đọc và không cần ghi filesystem lúc chạy.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: secure-http-content
  namespace: workload-security-lab
data:
  index.html: |
    HARDENED WEB OK
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-http
  namespace: workload-security-lab
  labels:
    app: secure-http
spec:
  replicas: 1
  revisionHistoryLimit: 2
  selector:
    matchLabels:
      app: secure-http
  template:
    metadata:
      labels:
        app: secure-http
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: python:3.12-alpine
          command: ["python"]
          args:
            - "-B"
            - "-m"
            - "http.server"
            - "8080"
            - "--bind"
            - "0.0.0.0"
            - "--directory"
            - "/www"
          securityContext:
            privileged: false
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 3
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: content
              mountPath: /www
              readOnly: true
      volumes:
        - name: content
          configMap:
            name: secure-http-content
---
apiVersion: v1
kind: Service
metadata:
  name: secure-http
  namespace: workload-security-lab
spec:
  type: ClusterIP
  selector:
    app: secure-http
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Tại sao cấu hình này phù hợp làm lab?**

1. `runAsUser: 10001` và `runAsNonRoot: true` tránh UID 0.
2. `readOnlyRootFilesystem: true` chặn ghi vào rootfs.
3. `allowPrivilegeEscalation: false` hạn chế tăng đặc quyền qua exec.
4. `capabilities.drop: ["ALL"]` không cấp capability không cần thiết.
5. `seccompProfile: RuntimeDefault` sử dụng seccomp runtime profile.
6. `automountServiceAccountToken: false` vì HTTP server không cần Kubernetes API.
7. `python -B` không cố ghi bytecode cache `__pycache__` trong lúc import.
8. `http.server` không tự tạo PID file hoặc log file; logs đi qua stdout/stderr.
9. ConfigMap chỉ đọc; không có mount hostPath/PVC hay đặc quyền node.
10. App nghe 8080 nhưng Service có thể nhận TCP 80 và chuyển tới 8080.
11. Readiness/liveness probe, requests/limits giúp xác minh startup và vận hành.
12. Không có public Ingress/NodePort/LoadBalancer; Service chỉ là ClusterIP.

### 8.2. Đây là lab, không phải HTTP server production

`python -m http.server` phù hợp cho **nội dung tĩnh thử nghiệm**, không phải máy chủ ứng dụng production với authentication/TLS/hardening đầy đủ. Trong hệ thống thật, dùng framework/server được bảo trì, có graceful shutdown, logging, config và kiểm soát security được kiểm chứng.

Image `python:3.12-alpine` trong lab là tag minh họa. Trong production, pin image **digest bất biến**, scan CVEs/SBOM, dùng registry được kiểm soát và xác minh nguồn image. Không bật `imagePullPolicy: Always` để thay thế image provenance.

### 8.3. Lợi ích của cổng ứng dụng 8080

Một ứng dụng cần phục vụ người dùng qua HTTP 80 **không nhất thiết** phải bind cổng 80 **bên trong container**:

```yaml
# Trích đoạn Service.spec và container port
spec:
  ports:
    - port: 80
      targetPort: 8080
```

HTTP server nghe 8080 nên không cần `NET_BIND_SERVICE` trong phần lớn môi trường. Service, Gateway/Ingress (nếu có) xử lý định tuyến từ cổng frontend tới backend. Đây là một cách giảm nhu cầu thêm capability thay vì giữ process root.

## 9. Lab A — Preflight và kiểm tra security context hiện trạng (chỉ đọc)

### 9.1. Điều kiện thực hành

- Cluster **dev/lab** đã được tổ chức cho phép; tuyệt đối không chuyển sang production để thử nếu lab thiếu quyền.
- Có `kubectl` và context được xác nhận rõ.
- Có quyền đọc namespace, Pod/Deployment hoặc được đội nền tảng cung cấp output cần thiết.
- Image Python có thể pull trong Lab B/C; nếu cluster chặn public registry, dùng **image tương đương do platform phê duyệt** và thử trước.
- Lab không yêu cầu thay admission, sửa runtime/node hay cài công cụ đặc quyền.

Các lệnh dùng tên context **`kind-lab-k8s`** làm ví dụ; **thay bằng context thật** sau khi xác nhận.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get namespace workload-security-lab
```

Lệnh cuối kỳ vọng `NotFound` nếu namespace riêng chưa tồn tại. **Nếu namespace đã tồn tại, dừng và kiểm tra owner/resources** thay vì tạo chồng hoặc xóa.

### 9.2. Kiểm tra quyền và admission labels

```bash
kubectl --context=kind-lab-k8s auth can-i create namespaces
kubectl --context=kind-lab-k8s \
  get namespace default --show-labels
kubectl --context=kind-lab-k8s \
  api-resources --namespaced=true
```

`get namespace default --show-labels` chỉ để **đọc**, không dùng làm căn cứ namespace lab chắc chắn có cùng admission mode. Nếu cluster có PSA/Gatekeeper/Kyverno, đọc tài liệu policy thực tế; server dry-run của Lab B có thể báo lỗi nếu cấu hình vượt chính sách.

### 9.3. Quan sát một Pod đã được phép đọc

```bash
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pod POD_NAME -o yaml
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get deployment DEPLOYMENT_NAME -o yaml
```

Chỉ thay `APP_NAMESPACE`, `POD_NAME`, `DEPLOYMENT_NAME` bằng object được phép xem, **không đọc Secrets**. Tìm:

- `Pod.spec.securityContext.runAsNonRoot`, `runAsUser`, `runAsGroup` và `seccompProfile`.
- `Pod.spec.containers[].securityContext.readOnlyRootFilesystem`.
- `allowPrivilegeEscalation`.
- `capabilities.drop/add` và `privileged`.
- Các `initContainers[]` và sidecars, vì app container an toàn không bù cho sidecar có quyền quá mức.
- `automountServiceAccountToken` và `volumes/volumeMounts`.

**Field không có không tương đương false/true một cách tổng quát.** Cần hiểu default runtime và admission policy của cluster. Đặc biệt, `readOnlyRootFilesystem` thường default là false nếu không khai báo, còn capability set có thể do runtime mặc định cung cấp.

### 9.4. Bảng ghi nhận

| Container | UID/GID | Rootfs RO? | Escalation? | Drop capabilities? | Seccomp | Writable mounts |
| --- | --- | --- | --- | --- | --- | --- |
| `app` | Theo manifest/runtime | Có/không | Có/không | ALL/khác | Profile | Đường dẫn đã xác minh |
| `sidecar` | ... | ... | ... | ... | ... | ... |
| `init` | ... | ... | ... | ... | ... | ... |

**Lab A hoàn tất** khi bạn chỉ ra được rủi ro và phạm vi của **từng container**, không chỉ kết luận “Pod có securityContext là an toàn”.

## 10. Lab B — Triển khai HTTP server đã harden và thử dương/âm

### 10.1. Tạo namespace riêng

Trước khi tạo, xác minh context và namespace chưa bị sở hữu:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace workload-security-lab
kubectl --context=kind-lab-k8s create namespace workload-security-lab
kubectl --context=kind-lab-k8s -n workload-security-lab \
  auth can-i create configmaps
kubectl --context=kind-lab-k8s -n workload-security-lab \
  auth can-i create deployments.apps
kubectl --context=kind-lab-k8s -n workload-security-lab \
  auth can-i create services
```

Nếu `get namespace` trả object có sẵn, **dừng**. Nếu không có quyền tạo namespace, chuyển về lab đọc, không tái sử dụng namespace production.

### 10.2. Lưu và áp manifest

Lưu toàn bộ YAML ở mục **8.1** thành `secure-http.yaml`. Thực hiện validation trước:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f secure-http.yaml
```

Server dry-run sẽ kiểm tra API/admission (nếu admission có hỗ trợ dry-run theo hành vi cluster) nhưng **không khởi chạy container**, nên không chứng minh ứng dụng có thể đọc ConfigMap hay phục vụ HTTP.

Nếu server dry-run chấp nhận và quyền phù hợp, mới apply:

```bash
kubectl --context=kind-lab-k8s apply -f secure-http.yaml
kubectl --context=kind-lab-k8s -n workload-security-lab \
  rollout status deployment/secure-http --timeout=180s
kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deploy,pods,service -o wide
kubectl --context=kind-lab-k8s -n workload-security-lab \
  describe deployment secure-http
```

**Dừng khi rollout không đạt**. Đọc Events, image pull, scheduling, SecurityContext constraints và startup logs; không tự thêm privileged/capabilities để “sửa cho chạy”.

### 10.3. Positive test: ứng dụng vẫn phục vụ HTTP

Sử dụng Python có sẵn **bên trong container** để request tới loopback, không tạo Pod test khác:

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- \
  python -B -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/", timeout=5).read().decode().strip())'
```

Kỳ vọng:

```text
HARDENED WEB OK
```

Kết quả này chứng minh server đang trả nội dung tĩnh qua loopback **trong Pod hiện tại**. Nó không tự chứng minh Service/Gateway routing hoặc NetworkPolicy, nên dùng thêm readiness và Service endpoint nếu muốn kiểm chứng đường mạng đầy đủ.

### 10.4. Kiểm tra danh tính non-root và mount metadata

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- id

kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- \
  sh -c 'grep -E "^(NoNewPrivs|CapEff|CapPrm|CapBnd):" /proc/self/status'

kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- \
  sh -c 'grep " / " /proc/self/mountinfo'
```

Kỳ vọng tổng quát:

- UID/GID là `10001`, không phải `0`.
- `NoNewPrivs: 1` theo runtime Linux khi `allowPrivilegeEscalation: false` được thực thi.
- Capability effective/permitted/bounding của process lab bị drop theo spec; các hex bitmask cần giải thích đúng trước khi kết luận.
- Root mount có chế độ read-only theo runtime; đọc mountinfo có thể dài và khác giữa containerd/CRI-O/OS.

**Không coi một chuỗi grep là chứng nhận bảo mật toàn diện.** Đây là quan sát hỗ trợ manifest và behavior test; không thử syscall đặc quyền hoặc exploit.

### 10.5. Negative test: không ghi được vào rootfs

Chọn `/tmp` vốn thường là một thư mục world-writable trong image Linux, **nhưng không mount writable volume vào `/tmp`** ở manifest Lab B.

Kiểm tra precondition:

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- true

kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http -c web -- ls -ld /tmp
```

Nếu `/tmp` không tồn tại hoặc không có quyền ghi theo mode/UID, đó **không phải** vị trí tốt để chứng minh khác biệt giữa RO mount và Linux file permissions. Có thể xem mountinfo thay thế hoặc dùng image được phê duyệt có `/tmp` world-writable đúng như dự kiến.

Thử tạo một file tạm riêng:

```bash
if kubectl --context=kind-lab-k8s -n workload-security-lab \
     exec deploy/secure-http -c web -- \
     sh -c 'touch /tmp/rootfs-probe-003'; then
  echo "UNEXPECTED: write succeeded; inspect mounts and securityContext"
else
  echo "Write denied candidate: check mountinfo + Pod health before PASS"
fi
```

Vì rootfs read-only và không mount volume tại `/tmp`, kỳ vọng `touch` không thành công (thường `Read-only file system`). **Nhánh else không tự là PASS**: `kubectl exec` lỗi vì Pod không Running cũng vào else. Cần positive HTTP test, `exec -- true`, mode `/tmp` và mountinfo để xác định nguyên nhân.

### 10.6. Kiểm tra securityContext được admission lưu

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deployment secure-http -o yaml

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get pods -l app=secure-http -o yaml
```

Đối chiếu field trong **Pod spec sau admission** với Deployment template. Nếu admission webhook thay đổi một field, phải đọc chính sách tổ chức, không khắc phục bằng patch Pod đang chạy. Các Pod mới do Deployment tạo sẽ nhận securityContext từ template đã được chấp nhận.

### 10.7. Điều kiện đánh dấu Lab B PASS

Chỉ đánh dấu kiểm chứng bảo mật trong **phạm vi lab** khi:

1. Pod được schedule, container Ready; HTTP loopback trả đúng body.
2. Process chạy UID/GID 10001 (non-root).
3. Pod/Container spec có `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false` và `drop: ["ALL"]`.
4. `/tmp` được xác nhận là đường dẫn rootfs không có volume ghi riêng; phép thử tạo file không thành công vì RO mount.
5. Runtime metadata `NoNewPrivs`/capabilities phù hợp nếu OS cho quan sát.
6. Không có token API tự động mount theo cấu hình.
7. Không cần thêm privileged, SYS_ADMIN, hostPath hoặc sửa node security policy.
8. Không có ảnh hưởng ngoài namespace lab.

Nếu bất kỳ điều kiện nào không rõ, ghi **INCONCLUSIVE** và lý do thay vì tự tuyên bố mọi lớp bảo vệ đều chạy đúng.

## 11. Lab C — Giữ rootfs RO nhưng cho ghi một thư mục `/tmp`

### 11.1. Khi ứng dụng cần temporary files

Không phải ứng dụng nào cũng chạy không cần file tạm. Một số thư viện xử lý upload/zip, cryptography hoặc cache cần `/tmp`. Thay vì chuyển `readOnlyRootFilesystem` về false, hãy mount một volume **được giới hạn phạm vi** tại `/tmp`.

Mô hình:

```mermaid
flowchart LR
    APP["Process UID 10001"] --> ROOT["Container rootfs: read-only"]
    APP --> TMP["/tmp: writable emptyDir, 16Mi"]
    APP --> CONTENT["/www: ConfigMap read-only"]
    ROOT -. "không ghi" .-> NO["/etc, /usr, /var trên rootfs"]
```

### 11.2. Manifest Deployment có writable `/tmp`

Lưu `secure-http-tmp.yaml`. Nó dùng lại ConfigMap `secure-http-content` đã tạo ở Lab B:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-http-tmp
  namespace: workload-security-lab
  labels:
    app: secure-http-tmp
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secure-http-tmp
  template:
    metadata:
      labels:
        app: secure-http-tmp
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: python:3.12-alpine
          command: ["python"]
          args:
            - "-B"
            - "-m"
            - "http.server"
            - "8080"
            - "--bind"
            - "0.0.0.0"
            - "--directory"
            - "/www"
          securityContext:
            privileged: false
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: 8080
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "128Mi"
          volumeMounts:
            - name: content
              mountPath: /www
              readOnly: true
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: content
          configMap:
            name: secure-http-content
        - name: scratch
          emptyDir:
            medium: Memory
            sizeLimit: 16Mi
```

**Giải thích:**

- `readOnlyRootFilesystem: true` **không đổi**.
- `/www` vẫn là ConfigMap chỉ đọc.
- `/tmp` trở thành mount của `emptyDir` trên RAM với giới hạn dung lượng.
- `fsGroup: 10001` hỗ trợ quyền nhóm khi volume plugin/kubelet xử lý ownership; phải xác minh runtime thật.
- Không dùng privileged init container hoặc `chmod 777`.
- Volume `emptyDir` không giữ dữ liệu sau khi Pod kết thúc; với `medium: Memory` nó dùng RAM, cần đánh giá memory limits và sizeLimit.

### 11.3. Áp và xác minh Pod Ready

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f secure-http-tmp.yaml
kubectl --context=kind-lab-k8s apply \
  -f secure-http-tmp.yaml

kubectl --context=kind-lab-k8s -n workload-security-lab \
  rollout status deployment/secure-http-tmp --timeout=180s

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deploy,pods -o wide
```

Nếu Pod không Ready, kiểm tra Events và quyền mount; không mở đặc quyền rộng để chữa một vấn đề ownership. Một số storage drivers xử lý `fsGroup` khác nhau; `emptyDir` thường phù hợp cho lab, nhưng vẫn cần kiểm tra directory mode thực tế.

### 11.4. Positive test: ghi được vào volume được phép

```bash
kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http-tmp -c web -- \
  sh -c 'id; ls -ld /tmp; touch /tmp/allowed-probe-003 && echo "TMP_WRITE_PASS"'

kubectl --context=kind-lab-k8s -n workload-security-lab \
  exec deploy/secure-http-tmp -c web -- \
  python -B -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/", timeout=5).read().decode().strip())'
```

Kỳ vọng: `TMP_WRITE_PASS` và `HARDENED WEB OK`. Nếu `touch` lỗi `Permission denied` dù volume writable, kiểm tra `ls -ld /tmp`, UID/GID/fsGroup và Pod Events. Không suy đó là thất bại của `readOnlyRootFilesystem`.

### 11.5. Negative test: rootfs không thành writable toàn cục

Kiểm tra `readOnlyRootFilesystem: true` vẫn nằm trong Pod spec; đọc `/proc/self/mountinfo` cho root mount và mount `/tmp` nếu được phép. Có thể thử ghi vào **một đường dẫn trên rootfs vốn có quyền ghi đối với user** ngoài `/tmp` nếu image cung cấp rõ ràng; không sử dụng một path mà UID 10001 vốn không có quyền ghi để chứng minh RO.

Một kiểm tra an toàn là so trực tiếp hai manifest:

| Bài thử | Lab B | Lab C |
| --- | --- | --- |
| Rootfs read-only? | Có | Có |
| `/tmp` mount `emptyDir` riêng? | Không | Có |
| `touch /tmp/...` | Kỳ vọng bị chặn nếu `/tmp` world-writable trên rootfs RO | Kỳ vọng thành công khi mount/group permissions đúng |
| HTTP server Ready? | Có | Có |
| UID non-root, escalation false, drop ALL? | Có | Có |
| Token Kubernetes API tự mount? | Không | Không |

**Bài học chính:** Một writable subdirectory cần thiết có thể được hỗ trợ mà **không** xóa cơ chế rootfs RO cho toàn container.

### 11.6. Giới hạn của `emptyDir.medium: Memory`

Khi dùng tmpfs:

- File tạm tiêu thụ memory; không cho phép ứng dụng ghi vô hạn.
- `sizeLimit` đặt trần cho volume, nhưng còn cần container memory limit, Pod scheduling và theo dõi usage.
- Pod bị xóa thì dữ liệu `emptyDir` mất theo vòng đời Pod.
- Không chứa Secrets thô hoặc dữ liệu nghiệp vụ cần bền vững trừ khi threat model và policy cho phép.
- Nếu app ghi nhiều uploads/large temp files, thiết kế data path và capacity riêng thay vì dùng 16Mi mẫu.

## 12. Anti-pattern và các cách sửa đúng

### 12.1. “Ứng dụng không ghi được `/var/log`, bật root”

**Sai:** chạy `runAsUser: 0` hoặc `privileged: true` để tạo file log.

**Đúng hơn:** đổi ứng dụng ghi logs ra `stdout/stderr`. Nếu thực sự cần file logs (ít ưu tiên), dùng mount riêng với owner/mode phù hợp, có giới hạn và log rotation, không bật quyền kernel thừa.

### 12.2. “Nginx cần cache/temp/PID, tắt rootfs RO”

Trước khi tắt `readOnlyRootFilesystem`, phân tích log Nginx/process:

- Có cố ghi `/var/cache/nginx` không?
- Có ghi PID file dưới `/run` hoặc `/var/run` không?
- Có sử dụng root-level entrypoint để sửa `/etc/nginx/conf.d` không?
- Có thể build image có config hoàn chỉnh từ trước không?
- Có thể đặt temp/PID path trong `/tmp` hoặc một `emptyDir` riêng không?
- Có thể chạy non-root và lắng nghe 8080 thay 80 không?

Cấp một hoặc vài volume ghi tối thiểu và test lại. Không mount `/etc` hoặc toàn `/var` writable một cách mù quáng, vì có thể cho phép thay file cấu hình, script hoặc nội dung nhạy cảm.

### 12.3. “Ứng dụng bind port 80 lỗi, thêm SYS_ADMIN”

**Sai:** `SYS_ADMIN` hoặc `privileged` chỉ để mở HTTP port.

**Đúng hơn:** cho ứng dụng nghe cổng **8080** và Service map `80 → 8080`. Nếu buộc phải bind cổng thấp và kernel policy không cho non-root, đánh giá `NET_BIND_SERVICE` hoặc cơ chế platform được duyệt, chứ không cấp capability rộng.

### 12.4. “Ứng dụng cần chmod volume, dùng privileged initContainer”

**Sai:** cấp quyền root/privileged, `chmod -R 777` lên volume chứa dữ liệu có giá trị.

**Đúng hơn:** xác định UID/GID/ownership, `fsGroup` khi volume hỗ trợ, chuẩn bị ownership ngay trong image/storage provisioning, hoặc một init workflow được security team review và phạm vi tối thiểu.

Đừng giả định `fsGroup` hoạt động đồng nhất với mọi CSI driver; đọc volume driver docs và Pod Events.

### 12.5. “Có `allowPrivilegeEscalation: false` nên không cần drop caps”

Sai vì flag ngăn **tăng quyền qua exec** chứ không loại bỏ tất cả capabilities đã có. Một process có quyền effective trước exec vẫn có thể sử dụng các syscall tương ứng. Drop ALL và chỉ add cái thực cần vẫn là bước riêng.

### 12.6. “Có drop ALL nên cho rootfs writable cũng không sao”

Không đúng. RCE dưới UID của process vẫn có thể sửa application scripts, temporary files hoặc data nếu filesystem cho ghi. Rootfs RO giảm khả năng chỉnh sửa trong filesystem container, dù không ngăn ghi vào mounts hoặc memory.

### 12.7. “Pod đạt PSS Restricted thì chắc chắn rootfs RO”

Sai: chuẩn **Restricted** có một số yêu cầu về Linux capabilities, no-privilege-escalation, non-root và seccomp, nhưng **không bắt buộc** `readOnlyRootFilesystem: true` theo định nghĩa mặc định. Nếu tổ chức có policy bổ sung để yêu cầu trường này, phải biết rõ enforcement đó là policy nào.

### 12.8. “Bỏ mọi Linux capabilities sẽ khiến mọi ứng dụng ngừng hoạt động”

Nhiều web/worker apps chạy tốt với `drop ALL` trên cổng cao. Những ứng dụng như network agents, storage drivers hoặc hệ thống cần kernel-specific operations có thể yêu cầu capability đặc biệt, nhưng đó là **ngoại lệ có review**, không phải lý do mở rộng quyền cho ứng dụng thông thường.

## 13. Kiểm tra admission mà không khởi chạy cấu hình đặc quyền

### 13.1. Server dry-run kiểm tra gì?

`kubectl apply --dry-run=server -f ...` gửi request đến API server để kiểm tra schema/admission theo khả năng hỗ trợ dry-run. Nó **không khởi tạo Pod** nên không thể chứng minh runtime security behavior hay app readiness.

Dùng với manifest **hardened** của Lab B/C trước khi apply thật. Nếu admission báo `violates PodSecurity "restricted"`, xem tên field và tất cả containers được kiểm tra.

### 13.2. Đọc một mẫu anti-pattern — KHÔNG APPLY

```yaml
# KHÔNG APPLY: đây là đoạn phân tích cấu hình không an toàn
securityContext:
  privileged: true
  readOnlyRootFilesystem: false
  allowPrivilegeEscalation: true
  capabilities:
    add:
      - SYS_ADMIN
      - NET_ADMIN
```

Các dấu hiệu:

- `privileged: true` phá ranh giới thông thường của container.
- `readOnlyRootFilesystem: false` để rootfs writable.
- `allowPrivilegeEscalation: true` cho phép các đường tăng quyền theo runtime.
- `SYS_ADMIN`/`NET_ADMIN` rất rộng và không phù hợp web app.
- Không có `drop ALL`.

Không dựng Pod này “để xem PSA có chặn không”, vì nếu admission không enforce, bạn có thể tạo một container đặc quyền thật. Hãy dùng YAML review, chính sách dự án và **một manifest tốt** để kiểm tra admission.

### 13.3. Vì sao admission PASS chưa đủ?

Có thể gặp:

- Namespace chỉ bật `warn/audit` chứ chưa bật `enforce`.
- Admission không kiểm tra `readOnlyRootFilesystem` vì PSS Restricted không yêu cầu trường này.
- Kubernetes runtime/configuration không tương thích field OS cụ thể.
- Image không thể chạy non-root dù YAML được API server chấp nhận.
- App cần writable path, bị lỗi EROFS sau Pod start.
- Sidecar/init container không được cấu hình nhất quán.
- Security profile cho phép Pod nhưng NetworkPolicy/RBAC còn rộng.

**Tách ba vòng kiểm tra:** static schema/admission → runtime behavior → application/functionality.

## 14. Chẩn đoán sự cố securityContext theo triệu chứng

### 14.1. Lệnh quan sát an toàn

```bash
kubectl config current-context

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deployment secure-http -o yaml

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get pods -l app=secure-http -o wide

kubectl --context=kind-lab-k8s -n workload-security-lab \
  describe deployment secure-http

kubectl --context=kind-lab-k8s -n workload-security-lab \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context=kind-lab-k8s -n workload-security-lab \
  logs deployment/secure-http -c web
```

Không cần chạy `kubectl exec` vào Pod production với root hoặc debug privileged; trước tiên sử dụng logs, Events và Pod spec. Với cluster bị hạn chế quyền đọc, báo platform owner thay vì nâng quyền.

### 14.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `Read-only file system` khi tạo file | App cố ghi rootfs, thiếu writable mount | Chuyển log ra stdout hoặc mount `emptyDir` tại path nhỏ nhất |
| `Permission denied` dù volume writable | UID/GID, owner/mode, fsGroup/CSI | Kiểm tra `id`, `ls -ld`, volume driver; không mở privileged |
| `RunAsNonRoot` lỗi startup | Image USER=0 hoặc user name không xác minh được | Chọn numeric nonzero UID/Image phù hợp |
| `cannot bind to port 80` | Low-port restriction, thiếu `NET_BIND_SERVICE` hoặc conflict | Chuyển app sang 8080/Service targetPort |
| PodSecurity `restricted` reject | privileged, APE true, cap not dropped, seccomp/nonroot và các fields khác | So spec với PSS version; sửa toàn bộ containers |
| Pod chạy nhưng app lỗi trên `/tmp` | Rootfs RO và app cần temp | Mount `emptyDir` giới hạn và test quyền |
| `operation not permitted` ở syscall | Capability thiếu, seccomp, user namespace, LSM hoặc policy kernel | Đọc syscall/error/plugin logs; không cấp SYS_ADMIN mù |
| `NoNewPrivs: 0` ngoài dự kiến | Field không áp, container/platform khác, runtime issue | Xem Pod spec, OS, securityContext, admission/CRI |
| `CapEff` có bits ngoài dự kiến | Capability add/default/privileged khác | Review từng container và runtime |
| HTTP probe fail sau hardening | App chưa lắng nghe, cache/PID/config ghi thất bại | Đọc logs và path; giữ hardening nếu có thể |
| Volume mount fail | fsGroup/CSI, SELinux, node, PVC, permissions | Pod Events, driver docs và storage ownership |
| `kubectl exec` 403 | RBAC thiếu `pods/exec` cho người kiểm tra | Không cấp debug quyền rộng nếu chỉ cần logs |
| API request từ app 401/403 | Token automount false, SA/RBAC, API audience | Xác định app có thật cần Kubernetes API? |
| Pod không schedule được | Resource requests, taints/affinity, PVC topology | Không quy toàn bộ về securityContext |
| Sidecar khiến admission fail | Sidecar/init thiếu Linux security fields | Harden từng container hoặc theo policy |
| Image pull thất bại | Registry credentials/CA/Network | Phân biệt `ImagePullBackOff` với securityContext |
| Writable `/tmp` dùng hết RAM | `emptyDir.medium: Memory`, sizeLimit, memory limits | Giới hạn temp storage, điều chỉnh workload và cleanup |
| App bảo vệ file nhưng bị sửa qua PVC | PVC là writable mount không chịu rootfs RO | Giới hạn volume permissions và access/data policy |

### 14.3. Phân biệt `EROFS` và `EACCES`

Hai nhóm lỗi hay bị nhập làm một:

- `EROFS / Read-only file system`: filesystem/mount không cho ghi.
- `EACCES / Permission denied`: permission/ownership, policy LSM, mount flags hoặc điều kiện khác ngăn thao tác.

Một tiến trình UID 10001 cố ghi `/etc` có thể bị chặn **ngay cả khi rootfs writable**, vì user không có quyền file. Vì thế **đừng dùng `touch /etc/...` làm bằng chứng duy nhất rootfs đang RO**. Lab B dùng `/tmp` khi directory world-writable và kiểm tra mountinfo để có đối chứng tốt hơn.

### 14.4. Khi “Operation not permitted” xuất hiện

Không phải mọi lỗi `EPERM` đều do thiếu Linux capability; có thể do:

- User namespace mapping hoặc process UID.
- Seccomp syscall restriction.
- AppArmor/SELinux policy.
- Read-only mount hoặc filesystem flags.
- Container runtime/OCI settings.
- Kernel security modules hoặc feature đã tắt.
- Chạy syscall không phù hợp môi trường, ví dụ mount, ptrace hay network admin.

Ghi syscall/operation từ logs (nếu app cung cấp), kiểm tra manifest và runtime policy, rồi quyết định cần **thiết kế lại ứng dụng** hay mở đúng capability nhỏ nhất qua change review.

### 14.5. Sơ đồ troubleshooting

```mermaid
flowchart TD
  A["Pod không hoạt động sau hardening"] --> B{"API admission có chấp nhận?"}
  B -->|Không| C["Đọc PSS/admission reason và field"]
  B -->|Có| D{"Pod schedule/container start?"}
  D -->|Không| E["Đọc Events: image, nonroot, seccomp, scheduling, mount"]
  D -->|Có| F{"HTTP/app positive test PASS?"}
  F -->|Có| G["Kiểm tra runtime: uid, NoNewPrivs, CapEff, root mount"]
  F -->|Không| H["Logs: EROFS, EACCES, EPERM, port, temp, config"]
  H --> I["Sửa writable path/UID/app; giữ quyền tối thiểu"]
  G --> J["Ghi evidence, triển khai dần"]
```

## 15. Kết hợp với ServiceAccount, RBAC, NetworkPolicy và storage

### 15.1. SecurityContext chỉ kiểm soát một lớp

Một container non-root, drop ALL và rootfs RO vẫn có thể:

- Gọi `https://kubernetes.default.svc` nếu có token và đường mạng.
- Đọc Secret/ConfigMap được mount.
- Gửi dữ liệu ra ngoài nếu NetworkPolicy/firewall cho phép.
- Sửa dữ liệu trong PVC writable.
- Sử dụng các quyền ứng dụng/database có trong credential.
- Truy cập service downstream nếu application auth cho phép.

Vì vậy, workload hardening phải bao gồm **identity/access**, **network**, **data** và **runtime**.

### 15.2. Kiến trúc nhiều lớp

```mermaid
flowchart LR
    SA["Dedicated ServiceAccount"] --> RBAC["RBAC minimal"]
    NP["NetworkPolicy ingress/egress"] --> APP["Container app"]
    SEC["runAsNonRoot + seccomp + drop ALL + NNP"] --> APP
    RO["readOnlyRootFilesystem"] --> APP
    VOL["Writable volume nhỏ, có quota"] --> APP
    IMAGE["Signed/scanned immutable image"] --> APP
    OBS["Logs, Events, audit, metrics"] -. "theo dõi" .-> APP
```

Mỗi lớp cần kiểm chứng riêng. Một HTTP probe chỉ xác nhận ứng dụng sẵn sàng; nó không chứng nhận quyền Kubernetes API, capability set hoặc dữ liệu bền vững.

### 15.3. ServiceAccount token

Trong manifest Lab B:

```yaml
spec:
  automountServiceAccountToken: false
```

Đây là lựa chọn hợp lý vì web server không gọi Kubernetes API. Nếu một operator/controller thật sự cần API, không tắt credential một cách máy móc; dùng **ServiceAccount riêng, RBAC tối thiểu và projected token có rotation**, đồng thời giữ `readOnlyRootFilesystem`, `allowPrivilegeEscalation: false` và `drop ALL` khi có thể.

Tắt token automount **không** thay RBAC grant của SA và không ngăn mọi cách có credential khác; nó giảm một nguồn credential exposure mặc định.

### 15.4. Persistent data và VolumeMount

`readOnlyRootFilesystem` không bảo vệ PVC được mount writable. Đối với database hoặc stateful workload:

- Bảo đảm dữ liệu chỉ ghi ở volume được phép.
- Dùng đúng UID/GID/fsGroup theo CSI driver và filesystem.
- Phân biệt `PV/PVC Bound` với Pod mount/Ready.
- Xem `reclaimPolicy` trước khi xóa PVC.
- Có backup/snapshot, retention và recovery plan.
- Giới hạn quyền truy cập volume giữa các container/replicas.
- Không dùng `hostPath` thay cho PVC chỉ để “dễ ghi” nếu không có thiết kế security/ownership.

### 15.5. Workload scheduling và autoscaling

Khi Deployment tăng replica, **mọi Pod mới** cần đáp ứng securityContext và có writable mounts phù hợp. Nếu template thay đổi mà rollout bị PSA từ chối, HPA tăng desired replicas cũng không giúp ứng dụng scale.

Với StatefulSet, Job và CronJob, securityContext nằm trên Pod template tương ứng; sự thay đổi image/UID/volume cần tính lifecycle riêng. Không chờ Pod đã chạy tự đổi rootfs RO chỉ vì bạn sửa một template ngoài nó.

## 16. Quy trình rollout và kiểm soát thay đổi

### 16.1. Inventory trước thay đổi

Trước khi bật hardening cho production:

1. Xác định container trong từng workload, kể cả sidecar/init containers.
2. Kiểm kê UID/GID hiện tại và các capability đang sử dụng theo tài liệu runtime/app.
3. Liệt kê đường dẫn ứng dụng cần ghi: temp, cache, PID, sockets, logs, uploads, database files.
4. Tách thành **data cần bền vững** (PVC) và **scratch có thể xóa** (`emptyDir`).
5. Xác nhận app có thể chạy non-root trên cổng cao.
6. Kiểm tra Pod Security Admission, Gatekeeper/Kyverno, seccomp/AppArmor/SELinux.
7. Inventory ServiceAccount token và API calls, loại bớt khi không cần.
8. Thiết lập test chức năng, readiness, latency, error rate, memory/ephemeral storage usage.
9. Chuẩn bị rollback và owner phê duyệt.
10. Thử staging/canary trước rollout rộng.

### 16.2. Triển khai theo thứ tự có kiểm soát

Một trình tự hữu ích:

1. **Build image đúng**: không phụ thuộc runtime `apt install`/`chown` trên rootfs.
2. **Chạy non-root** và sửa permission của image, dùng UID/GID xác định.
3. **Bỏ capabilities** và dùng cổng cao nếu có thể.
4. **Tắt privilege escalation**; đảm bảo app không cần executable setuid.
5. **Bật readOnlyRootFilesystem** và sửa các writable paths cụ thể.
6. **Áp seccomp RuntimeDefault**, kiểm tra tương thích với syscall app.
7. **Tắt automount token** nếu workload không gọi Kubernetes API.
8. **Kiểm thử** Pod Ready, chức năng nghiệp vụ, security spec/runtime và negative writes.
9. **Rollout từng đợt**, giám sát 4xx/5xx, latency, OOM, restart, probe failures.
10. **Rollback từ source of truth** khi cần, thay vì cấp privileged vội trên live Pod.

Thứ tự không phải quy định cứng; ở tổ chức có policy Restricted sẵn, các fields phải được đặt đúng đồng thời để Pod qua admission. Điều quan trọng là **thử nhỏ, đo lường và không tăng đặc quyền bằng phản xạ**.

### 16.3. Review diff trong GitOps/Helm

Một số lỗi thường xảy ra khi template render:

- Field `allowPrivilegeEscalation` đặt sai dưới Pod-level `securityContext`.
- `readOnlyRootFilesystem` chỉ có ở app, thiếu sidecar.
- `capabilities.drop` bị bỏ qua vì Helm values không merge như dự định.
- `runAsUser` override giá trị image làm app mất quyền đọc file.
- VolumeMount `readOnly` bị đặt sai sang `volumes[]`.
- Một chart tạo initContainer root để sửa permissions theo mặc định.
- Một mutation webhook thay securityContext, khiến manifest cuối khác source.
- Service vẫn map `targetPort: 80` sau khi app chuyển nghe 8080.
- Job debug/ephemeral container không được review theo policy.

**Luôn xem rendered manifest và Pod spec thực sau admission**. Không review chỉ file values.yaml rồi kết luận.

### 16.4. Rollback vẫn phải có ranh giới

Nếu Pod không chạy sau khi bật rootfs RO, rollback về phiên bản đã được duyệt có thể cần thiết cho availability. Nhưng rollback **không phải giấy phép bật privileged**. Xác định path gây lỗi, sửa image/writable volume và xây rollout lại.

Khi `allowPrivilegeEscalation: false` làm một workflow legacy thất bại vì chương trình dùng setuid/file capabilities, nên xem lại thiết kế hoặc tách trách nhiệm đặc quyền khỏi app container. Mọi ngoại lệ cần owner, thời hạn, threat model và monitoring.

### 16.5. Ghi evidence để audit

```text
Cluster / namespace / workload / image digest:
Pod UID, container name, OS/node:
runAsUser/runAsGroup/runAsNonRoot:
readOnlyRootFilesystem:
allowPrivilegeEscalation:
capabilities.drop/add:
privileged:
seccompProfile:
automountServiceAccountToken:
Writable volumes/mount paths, fsGroup:
PSA/other admission policy observed:
Positive app test + readiness:
Negative rootfs write test + preconditions:
NoNewPrivs/CapEff/mountinfo observations (nếu có):
Logs/Events, performance, rollout result:
Rollback path, owner, approval:
Verdict: VERIFIED / FAILED / INCONCLUSIVE
```

Đừng ghi API tokens, Secrets hoặc private application data vào ticket hay CI logs chỉ để chứng minh securityContext đã được áp.

## 17. Cleanup namespace lab không làm mất dữ liệu của người khác

### 17.1. Kiểm tra lại context và ownership

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n workload-security-lab \
  get deployments,pods,services,configmaps
kubectl --context=kind-lab-k8s \
  get namespace workload-security-lab
```

Lab chỉ tạo ConfigMap, Deployment/Pods và Service ClusterIP. `emptyDir` của Lab C không bền vững; không có PVC/PV hay tài nguyên cloud storage do manifest tạo.

### 17.2. Dọn đúng namespace đã dành riêng

**Chỉ khi** `workload-security-lab` do bạn tạo riêng cho bài và không có dữ liệu/workload của người khác:

```bash
kubectl --context=kind-lab-k8s \
  delete namespace workload-security-lab
```

Xóa namespace sẽ yêu cầu xóa **tất cả resources namespaced**, không chỉ các object của bài. Nếu namespace được dùng chung, **không xóa namespace**; chỉ xóa đúng Deployment/Service/ConfigMap đã xác minh owner.

**Không xóa** Pod Security Admission policies, Kyverno/Gatekeeper resources, runtime classes, node labels, ClusterRoles hay host directories để cleanup. Không có lý do dùng cluster-admin cho bài học này.

## 18. Bài tập tự đánh giá và tình huống

### Bài 1 — Ba hardening knobs giải quyết điều gì?

Giải thích ranh giới bảo vệ của `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false` và `capabilities.drop: ["ALL"]`. Vì sao không thể dùng một trường để thay hai trường còn lại?

### Bài 2 — Root UID khác Linux capabilities

Một container chạy UID 0 nhưng drop ALL. Container khác chạy UID 10001 nhưng có `NET_ADMIN`. So sánh hai rủi ro. Vì sao “không root” chưa đủ chứng minh không có capability đặc biệt?

### Bài 3 — Lỗi EROFS khi app boot

Ứng dụng non-root ghi log ra `/var/log/app.log` và bị `Read-only file system`. Đề xuất ưu tiên stdout/stderr, nếu cần volume thì mount path nào, quyền ghi và quota ra sao; vì sao không bật `privileged: true`?

### Bài 4 — `/tmp` ghi được khi rootfs RO

Một Pod có `readOnlyRootFilesystem: true`, nhưng `touch /tmp/test` thành công. Có phải cấu hình security bị vô hiệu không? Xem `volumeMounts`, `emptyDir`, UID/GID và `/proc/self/mountinfo` để giải thích.

### Bài 5 — Permission denied không giống read-only

`touch /etc/config` thất bại khi app chạy UID 10001. Có thể kết luận rootfs RO không? Thiết kế phép kiểm tra tốt hơn từ một directory vốn writable trước khi mount RO.

### Bài 6 — NoNewPrivs và setuid

Mô tả điều gì bị hạn chế khi `allowPrivilegeEscalation: false` trên Linux. Vì sao quá trình đang root hoặc đã có capabilities không tự mất những quyền đó?

### Bài 7 — Privileged và SYS_ADMIN

Một manifest có `allowPrivilegeEscalation: false` nhưng cũng có `privileged: true` và `capabilities.add: ["SYS_ADMIN"]`. Vì sao cấu hình này mâu thuẫn mục tiêu? Restricted Pod Security Admission có thể phản hồi thế nào?

### Bài 8 — Bỏ ALL và thêm NET_BIND_SERVICE

HTTP app muốn bind port 80 nhưng chạy non-root. Nêu hai giải pháp: đổi listener sang 8080 qua Kubernetes Service, hoặc bổ sung capability tối thiểu trong trường hợp kernel yêu cầu. Khi nào `NET_BIND_SERVICE` không cần thiết?

### Bài 9 — Pod-level khác container-level

Một Deployment chỉ đặt `runAsNonRoot` và `seccompProfile` ở Pod-level, nhưng thiếu `readOnlyRootFilesystem`/`allowPrivilegeEscalation`/`capabilities` trong sidecar. Hãy chỉ ra vị trí cần sửa trong `spec.template.spec`.

### Bài 10 — PSS Restricted có bắt rootfs RO không?

Phân biệt các Linux controls bắt buộc điển hình của Restricted (non-root, APE false, drop ALL, seccomp) với `readOnlyRootFilesystem`. Khi tổ chức muốn buộc rootfs RO, cần thêm admission/validation policy nào về mặt nguyên tắc?

### Bài 11 — Nginx không start khi rootfs RO

Một Nginx container cố ghi `/var/cache/nginx`, `/run/nginx.pid` và config trong `/etc`. Hãy thiết kế image/volume/port/non-root config thay vì tắt toàn bộ hardening.

### Bài 12 — Writable tmpfs và memory

Ứng dụng xử lý uploads tạm trong `emptyDir.medium: Memory`, `sizeLimit: 16Mi`. Nếu uploads đạt 100Mi, rủi ro gì? Phân biệt sizeLimit, memory limit, Pod lifetime và persistent PVC.

### Bài 13 — Seccomp hay capabilities?

Một ứng dụng gọi syscall đặc biệt và nhận `Operation not permitted`. Nêu tối thiểu năm nguồn lỗi (UID/GID, seccomp, capability, LSM, mount/runtime) và trình tự chẩn đoán không mở SYS_ADMIN mù.

### Bài 14 — ServiceAccount token

Một web server được harden ba trường chính nhưng vẫn auto-mount Kubernetes API token có quyền đọc Secrets. Rủi ro gì còn lại? Đề xuất SA/RBAC/automount/NetworkPolicy và kiểm chứng riêng.

### Bài 15 — Review Helm/GitOps

Chart đặt đúng securityContext cho app nhưng không đặt cho initContainer root và một sidecar, đồng thời Service targetPort vẫn là 80 trong khi app đã đổi sang 8080. Liệt kê lỗi, cách kiểm tra rendered Pod template và điều kiện rollout PASS.

### Bài 16 — Thiết kế pipeline kiểm chứng

Viết pseudocode kiểm tra: cluster/context và namespace lab riêng; server dry-run; rollout Ready; HTTP positive test; UID non-root; `NoNewPrivs`/capability metadata; rootfs negative write với preconditions; writable `/tmp` exception; cleanup. Phân biệt **PASS, FAIL, INCONCLUSIVE** khi `kubectl exec` bị lỗi.

## 19. Tổng kết và tài liệu tham khảo

- **`readOnlyRootFilesystem: true` chỉ bảo vệ root filesystem container**; volumes ghi được vẫn có thể được sử dụng theo quyền. App cần file tạm thì tạo writable mount có scope nhỏ, không bỏ rootfs RO.
- **`allowPrivilegeEscalation: false`** trên Linux dùng cơ chế `no_new_privs` để hạn chế tăng quyền qua exec; nó không xóa UID root hoặc capability đã có.
- **`capabilities.drop: ["ALL"]`** là baseline tốt cho app thông thường; chỉ add lại capability được chứng minh cần thiết, như `NET_BIND_SERVICE` trong những trường hợp yêu cầu cổng thấp.
- **`privileged: false`, `runAsNonRoot`, `seccompProfile: RuntimeDefault` và token automount false** là các lớp bổ trợ, không thay thế ba cấu hình trọng tâm.
- **Đặt hardening fields ở container-level securityContext**, kiểm tra tất cả app, init và sidecar containers; một số field UID/GID/seccomp có thể đặt ở Pod-level.
- **PSS Restricted không bắt buộc `readOnlyRootFilesystem` theo mặc định**, dù khuyến khích hardening và có thể có admission policy riêng yêu cầu.
- **EROFS khác EACCES**. Đọc logs, Pod Events, mountinfo, UID/GID và volume ownership; không cấp privileged để sửa lỗi permissions.
- **Có thể dùng Service cổng 80 → Pod cổng 8080** để ứng dụng non-root không cần capability bind cổng thấp.
- **Admission chấp nhận YAML chưa chứng minh runtime/functionality**. Test app HTTP thành công, negative write theo preconditions, config runtime và rollback.
- **Vận hành an toàn:** namespace lab riêng, không tạo container đặc quyền, không thay node/runtime policies, giám sát rollout và dọn theo ownership.

### Tài liệu tham khảo chính thức

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/)
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)
- [Kubernetes — Linux Capabilities](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#set-capabilities-for-a-container)
- [Kubernetes — Volumes: emptyDir](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir)
- [Kubernetes — Managing Resources for Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Linux kernel manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html)
- [Linux kernel manual — PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html)
