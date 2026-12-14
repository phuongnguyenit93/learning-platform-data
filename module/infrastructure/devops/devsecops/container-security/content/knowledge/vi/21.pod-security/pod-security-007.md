# Rủi ro của privileged, host namespaces và hostPath

## Mục tiêu và bối cảnh

Trong chương **Bảo vệ Pod** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này phân tích ba nhóm cấu hình có thể làm container vượt khỏi ranh giới thông thường của Pod: **privileged container**, **host namespaces** và **hostPath volume**. Chúng có thể hữu ích cho một số thành phần hạ tầng như CNI, CSI, node monitoring hoặc công cụ bảo trì, nhưng khi cấp cho application workload, chúng mở rộng đáng kể quyền truy cập tới node, kernel, thiết bị, tiến trình hoặc dữ liệu của các workloads khác.

Một Pod chạy trong Kubernetes thường được cô lập nhờ nhiều lớp phối hợp: Linux namespaces, cgroups, Linux capabilities, seccomp, AppArmor/SELinux, filesystem/mount permissions, container runtime, CNI, RBAC và admission policies. **`privileged: true`, `hostPID`, `hostIPC`, `hostNetwork` hoặc `hostPath` có thể làm suy yếu hay bỏ qua một phần các lớp đó**. Một cấu hình có vẻ nhỏ trong YAML có thể thay đổi phạm vi quyền của process trên worker node.

Ví dụ: một ứng dụng web chỉ cần đọc ConfigMap và gọi database. Nếu Pod được mount `/var/run/containerd/containerd.sock`, process có thể tiếp cận API quản trị runtime tùy quyền socket và cấu hình node. Nếu Pod chạy `hostNetwork: true`, traffic của nó đi qua network namespace của node và có thể không chịu cùng cách áp dụng NetworkPolicy như Pod network thông thường. Nếu một container `privileged: true` còn có `hostPID: true` và mount host filesystem, blast radius có thể vượt xa namespace ứng dụng.

**Mục tiêu sau bài học:**

1. Giải thích `privileged` thay đổi quyền của container ra sao và vì sao `allowPrivilegeEscalation: false` không thể trung hòa một container privileged.
2. Phân biệt Linux PID/IPC/network namespaces của container với các trường `hostPID`, `hostIPC`, `hostNetwork` trong PodSpec.
3. Nhận diện các dạng `hostPath`, các `type`, chế độ read-only/read-write và rủi ro khi mount socket, credentials, node filesystem hoặc thiết bị.
4. Áp dụng Pod Security Standards/Pod Security Admission, securityContext, RBAC và admission policy để ngăn cấu hình nguy hiểm.
5. Chọn volume/runtime/network alternatives ít quyền hơn cho application workloads.
6. Thực hành kiểm tra an toàn bằng static review, server-side dry-run và metadata-only inventory; không cần tạo Pod đặc quyền thật.
7. Đánh giá ngoại lệ dành cho node agents theo phạm vi, owner, image identity, capabilities, node placement và thời hạn.

> **Nguyên tắc:** Application Pod mặc định không cần quyền quản trị node. Hãy từ chối `privileged`, host namespaces và `hostPath` trong application namespaces; chỉ chấp nhận ngoại lệ hạ tầng khi có use case, owner, scope và kiểm soát bù trừ được phê duyệt.

## 1. Container boundary và Linux isolation

### 1.1. Container không phải một máy ảo độc lập

Container là một hoặc nhiều processes chạy trên **kernel của host node**. Runtime dùng Linux namespaces, cgroups, capabilities, LSM, seccomp và mount settings để giới hạn những gì process nhìn thấy và được phép thực hiện. Với cấu hình chuẩn, process trong container thường nhìn thấy một PID namespace, network namespace, mount namespace và filesystem riêng; CPU/memory/process counts được quản lý bằng cgroups. Nhưng kernel vẫn là shared component.

```mermaid
flowchart TD
    P[Application process in Pod] --> NS[PID / mount / network / IPC namespaces]
    P --> CG[cgroups: CPU / memory / PIDs]
    P --> CAP[Linux capabilities and UID/GID]
    P --> SC[seccomp syscall filter]
    P --> LSM[AppArmor / SELinux]
    NS --> K[Shared host Linux kernel]
    CG --> K
    CAP --> K
    SC --> K
    LSM --> K
    K --> NODE[Node devices, filesystems, kubelet and CRI]
```

Các lớp trên **không phải năm cơ chế thay thế cho nhau**. Cgroups hạn tài nguyên, không quyết định một process có được đọc private key. Seccomp hạn syscall, không thay RBAC hoặc API authorization. Network namespace tách interfaces/routes, không tự tạo policy ngăn kết nối đến mọi Pod khác. UID non-root giảm quyền DAC, nhưng một process có `CAP_SYS_ADMIN` hoặc host socket vẫn có thể có authority rất lớn.

### 1.2. Kubernetes Namespace khác Linux namespaces

Kubernetes Namespace (`metadata.namespace`) là **phạm vi tổ chức và phân quyền API** cho các tài nguyên namespaced. Linux namespaces là cơ chế kernel cô lập góc nhìn của processes: PID, mount, network, IPC, UTS, user, cgroup và các namespace types khác tùy kernel. Một Pod có `namespace: payments` không có nghĩa nó dùng host Linux namespace; ngược lại `hostPID: true` là yêu cầu dùng PID namespace của node dù Pod vẫn ở Kubernetes Namespace `payments`.

| Khái niệm | Phạm vi | Ví dụ |
| --- | --- | --- |
| Kubernetes Namespace | API object scope / RBAC / policy organization | `payments`, `analytics` |
| Linux PID namespace | Process IDs và process visibility | `hostPID: true` dùng PID namespace của node |
| Linux network namespace | Interfaces, routes, sockets, ports | `hostNetwork: true` dùng network namespace của node |
| Linux IPC namespace | IPC objects như shared memory/semaphores | `hostIPC: true` chia sẻ IPC namespace của node |
| Linux mount namespace | Mount table và filesystem view | `hostPath` đưa một node path vào container mount namespace |
| Linux user namespace | Mapping UID/GID giữa container và host | Root trong container có thể được map thành unprivileged host UID nếu cấu hình hỗ trợ |

Không dùng từ “namespace riêng” mà không nói rõ đang nói Kubernetes API hay Linux kernel. Hai Pod ở hai Kubernetes namespaces có thể cùng chạy trên một node/kernel; Pod cùng Kubernetes namespace vẫn có thể có process/mount/network namespaces khác nhau.

### 1.3. Những lớp kiểm soát liên quan

| Lớp | Chức năng | Giới hạn cần nhớ |
| --- | --- | --- |
| UID/GID và DAC | Xác định owner/group/mode của files và processes | Không bảo vệ trước mọi capabilities/host sockets |
| Linux capabilities | Chia nhỏ một phần quyền vốn gắn với root | Một số capabilities như `CAP_SYS_ADMIN` có phạm vi rất rộng |
| seccomp | Hạn các syscall process được gọi | Profile/default phụ thuộc runtime/kernel; không phải authorization ứng dụng |
| AppArmor/SELinux | Mandatory access control cho processes/files/operations | Phải có profile/label được enforce trên node |
| cgroups | CPU, memory, PIDs và một số resource controls | Không phải filesystem/network access control |
| Namespaces | Tách góc nhìn process, mount, network, IPC... | Host namespace options làm giảm isolation; kernel vẫn dùng chung |
| CNI/NetworkPolicy | Kiểm soát Pod traffic theo plugin/policy | `hostNetwork` và node traffic có semantics riêng; cần test CNI |
| Admission/RBAC | Ngăn actor tạo/sửa Pod configuration vượt quyền | Không tự kiểm kernel enforcement của Pod đã chạy |

## 2. `privileged: true`: quyền cao trong container

### 2.1. Privileged container là gì?

Trường `securityContext.privileged: true` yêu cầu runtime chạy container ở chế độ privileged theo semantics của Kubernetes/CRI/runtime. Trên Linux, privileged container thường nhận **một tập capabilities rất rộng**, quyền truy cập các host devices mà runtime expose và ít chịu một số giới hạn mặc định của container như syscall/LSM restrictions. Chi tiết chính xác phụ thuộc runtime, kernel, user namespaces và platform; không nên xem privileged như một capability đơn lẻ có thể bù bằng một flag khác.

Về bảo mật, privileged container có thể:

- Gọi các thao tác kernel/device mà application container thông thường không được phép.
- Thay đổi networking, mount hoặc các cấu hình host trong điều kiện quyền/runtime cho phép.
- Tương tác với device nodes và kernel interfaces được runtime expose.
- Làm giảm hiệu lực của một số cơ chế seccomp/LSM hoặc hardening thông thường; kiểm behavior thực tế theo runtime và kernel.
- Tạo đường đi tới node filesystem, kubelet, container runtime hoặc workload khác nếu kết hợp host namespaces, hostPath, socket hay cấu hình host yếu.

**Không nên khẳng định privileged luôn đồng nghĩa host root shell hoặc container escape thành công.** Kết quả phụ thuộc các lớp bảo vệ còn lại và cấu hình cụ thể. Tuy nhiên, trong mô hình application tenant, privileged là quyền vượt baseline nghiêm trọng và cần bị admission từ chối.

### 2.2. Ví dụ cấu hình nguy hiểm — chỉ để review, không apply

```yaml
# NEGATIVE FIXTURE: KHÔNG APPLY / KHÔNG TẠO Pod THẬT.
apiVersion: v1
kind: Pod
metadata:
  name: privileged-risk-example
  namespace: security-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/demo/app@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: true
```

Image reference là placeholder, không phải image có thể pull. Điểm cần review là `privileged: true`; không chạy fixture này. Một Deployment/DaemonSet có thể chứa field tương tự trong Pod template; kiểm cả **controller templates** và **Pods sau admission**.

### 2.3. Vì sao `allowPrivilegeEscalation: false` không cứu privileged container?

`allowPrivilegeEscalation: false` được runtime biểu diễn qua Linux `no_new_privs` trong các trường hợp hỗ trợ; nó hạn một số đường để process **tăng thêm quyền khi exec** (ví dụ qua setuid/setgid binaries hoặc file capabilities). Kubernetes quy định privileged containers luôn có privilege escalation được bật về mặt semantics; một container privileged không thể được làm an toàn chỉ bằng cách đặt `allowPrivilegeEscalation: false` trong cùng securityContext. Ngoài ra, `no_new_privs` không xóa capabilities process đã có và không thu hồi quyền truy cập socket/credentials đã mount.

Vì vậy policy phải **deny `privileged: true`**; không viết rule “privileged được phép nếu allowPrivilegeEscalation=false”.

### 2.4. Privileged khác `capabilities.add`

Một container không privileged vẫn có thể được thêm một hoặc nhiều Linux capabilities, ví dụ `NET_BIND_SERVICE`, `NET_ADMIN`, `SYS_PTRACE` hoặc `SYS_ADMIN`. Cấp một capability riêng thường hẹp hơn privileged, nhưng quyền đó vẫn có thể tác động đáng kể. `CAP_SYS_ADMIN` đặc biệt rộng và thường bị xem là gần với quyền quản trị hệ thống trong nhiều tình huống; `CAP_SYS_PTRACE` có thể tăng khả năng quan sát/điều khiển processes tùy namespaces/LSM; `CAP_NET_ADMIN` thay đổi networking trong phạm vi namespace mà process có authority.

Application baseline thường **drop `ALL`**, sau đó chỉ add lại capability nhỏ nhất nếu có lý do đã review và kiểm thử. Nếu một ứng dụng cần `NET_BIND_SERVICE`, trước hết đánh giá việc chạy port không privileged hoặc dùng service/proxy phù hợp; không cấp `SYS_ADMIN` chỉ để sửa một lỗi mount hoặc network.

### 2.5. Privileged không chỉ nằm ở container chính

Pod có thể gồm init containers, sidecars, service-mesh proxies và ephemeral debug containers. Kiểm `securityContext.privileged` của **mọi container**; không chỉ container có tên `app`. Một init container privileged có thể thực hiện hành động host-level trước khi app start; một sidecar privileged có thể bị khai thác qua API riêng; ephemeral container được thêm qua `pods/ephemeralcontainers` subresource cũng phải chịu RBAC/audit/policy. Admission policy cần xét cả `spec.containers`, `spec.initContainers` và `spec.ephemeralContainers` theo API version.

### 2.6. Các trường kết hợp làm privileged risk tăng mạnh

| Cấu hình kết hợp | Rủi ro |
| --- | --- |
| `privileged: true` + `hostPID: true` | Process có góc nhìn PID host và capabilities rộng |
| `privileged: true` + `hostPath` tới `/` | Có thể truy cập filesystem node tùy mount/runtime permissions |
| `privileged: true` + host runtime socket | Có thể điều khiển runtime API theo quyền socket |
| `privileged: true` + `hostNetwork: true` | Có thể có quyền host/network interfaces rộng hơn |
| `privileged: true` + `hostIPC: true` | Chia sẻ IPC namespace của node |
| `CAP_SYS_ADMIN` + mount propagation rộng | Tăng nguy cơ tác động mount namespace/host mounts |

Đây là **các tín hiệu rủi ro cần điều tra**, không phải mô tả một exploit sequence. Không thử ghép các trường này trên cluster dùng chung.

## 3. Host namespaces: PID, IPC và network

### 3.1. `hostPID: true` — chia sẻ PID namespace của node

Mặc định, containers trong Pod được đặt trong PID namespace tách khỏi host; processes trong container có PID view riêng. Với `spec.hostPID: true`, Pod sử dụng PID namespace của host node, khiến process có thể nhìn thấy các process host theo giới hạn permissions/kernel/LSM và cấu hình runtime. Nó có thể làm lộ metadata command/process và tăng nguy cơ tương tác với tiến trình khác nếu còn quyền phù hợp.

**Rủi ro chính:** lộ process topology, command arguments có thể chứa thông tin nhạy cảm, mở rộng bề mặt ptrace/signals/procfs, làm phức tạp forensic và có thể kết hợp với capabilities/host mounts để tác động tiến trình host. `hostPID` một mình không tự đảm bảo process có thể đọc mọi `/proc/<pid>/environ` hoặc ptrace bất kỳ PID nào; DAC, ptrace access checks, LSM, proc mount options và namespace mapping vẫn quan trọng.

### 3.2. `hostIPC: true` — chia sẻ IPC namespace của node

IPC namespace quản lý các System V IPC objects và POSIX message queues; shared memory/semaphores có thể được dùng giữa processes trong cùng IPC namespace. `hostIPC: true` cho Pod chia sẻ IPC namespace của host. Điều này có thể mở khả năng quan sát hoặc tương tác IPC objects của processes host theo quyền thực tế, gây va chạm tên/semantics và làm giảm isolation. Không cấp cho app chỉ vì cần shared memory **giữa containers trong cùng một Pod**: containers của Pod đã có thể được cấu hình chia sẻ IPC namespace trong phạm vi Pod theo mặc định/runtime semantics mà không cần hostIPC.

### 3.3. `hostNetwork: true` — dùng network namespace của node

Pod dùng host network namespace thay vì network namespace Pod riêng. Pod chia sẻ interfaces/routes/IP stack của node; `status.podIP` có thể là địa chỉ node, ports có thể xung đột với tiến trình/Pod khác trên cùng node, và traffic path khác với Pod network thông thường. Điều này thường cần cho một số node-level networking agents, nhưng không phù hợp với application workloads thông thường.

Các rủi ro gồm:

- Workload có thể nhìn thấy hoặc bind tới host interfaces/addresses theo quyền process.
- Service exposure/port collision và firewall assumptions phức tạp hơn.
- CNI NetworkPolicy đối với hostNetwork Pods **phụ thuộc implementation**; không mặc định rằng Pod policy thông thường bảo vệ được traffic host namespace.
- DNS policy có thể cần `ClusterFirstWithHostNet` để dùng cluster DNS trong host-network Pod; nếu cấu hình sai, DNS có thể chuyển sang host resolver.
- Network telemetry và attribution có thể khó hơn vì traffic dùng node IP, không phải Pod IP riêng.

Không dùng `hostNetwork` để “sửa nhanh” lỗi DNS, expose port hoặc né CNI policy. Xác định đúng service/network dependency và cấu hình CNI/gateway/network policy thay thế.

### 3.4. Phân biệt `hostPID`, `hostIPC`, `hostNetwork` và `shareProcessNamespace`

| Field | Chia sẻ namespace nào? | Phạm vi |
| --- | --- | --- |
| `hostPID: true` | PID namespace của node | Có thể thấy host processes theo quyền thực tế |
| `hostIPC: true` | IPC namespace của node | Chia sẻ IPC objects với processes trong host IPC namespace |
| `hostNetwork: true` | Network namespace của node | Dùng network stack/addresses của node |
| `shareProcessNamespace: true` | PID namespace chung giữa containers trong cùng Pod | Hỗ trợ containers cùng Pod quan sát processes của nhau; không đồng nghĩa hostPID |

Một Pod có `shareProcessNamespace:true` vẫn có thể có PID namespace riêng so với node; không nhầm nó với `hostPID:true`. Tương tự, `hostPort` map một port node tới Pod theo runtime/network implementation nhưng **không đồng nghĩa `hostNetwork:true`**; hostPort vẫn có rủi ro exposure/port conflicts và bị Pod Security Standards hạn theo policy.

### 3.5. Host namespaces và NetworkPolicy

NetworkPolicy chuẩn tập trung vào Pod traffic theo CNI implementation. Với `hostNetwork`, một số plugin có thể coi Pod traffic là node traffic, không match selectors như Pod thông thường hoặc có behavior riêng. Do đó **không khẳng định hostNetwork luôn bypass tất cả policies**, nhưng cũng tuyệt đối không rely vào NetworkPolicy Pod-level để bảo vệ một Pod dùng host network nếu chưa kiểm chứng CNI/version/host policies. Baseline tốt nhất cho application workloads là **cấm hostNetwork**; node agents có ngoại lệ phải có network/host firewall policy riêng và flow tests.

### 3.6. `hostPID` và quan sát tiến trình không phải nhu cầu giám sát thông thường

Logging/metrics thường có thể lấy từ stdout/stderr, kubelet/cAdvisor/CRI metrics, eBPF agents hoặc APIs được cấp quyền, thay vì cho từng application Pod `hostPID`. Nếu một node security agent cần hostPID để quan sát process events, đặt nó trong **namespace hạ tầng riêng**, dùng signed image, RBAC/SA hẹp, node selector/tolerations do platform kiểm soát, seccomp/LSM và exception được audit. Không dùng hostPID cho application chỉ để chạy `ps` tiện hơn.

### 3.7. Host IPC không thay thế IPC design giữa microservices

Một ứng dụng cần giao tiếp với service khác nên dùng TCP/Unix sockets trong Pod hoặc Service, queue/event bus có authn/authz. Chia sẻ host IPC namespace để tăng tốc trao đổi giữa Pods tạo coupling với node và có thể lộ IPC objects. Nếu containers trong cùng Pod cần shared memory, đánh giá IPC namespace chung trong Pod, volume `emptyDir`/memory-backed, permissions và lifecycle trước khi cân nhắc hostIPC.

## 4. `hostPath`: mount trực tiếp filesystem của node

### 4.1. `hostPath` hoạt động như thế nào?

`hostPath` là một loại volume cho phép Pod mount một path tồn tại trên **filesystem của worker node** vào filesystem view của container. Khác với ConfigMap/Secret/PVC/emptyDir do Kubernetes quản lý theo các semantics riêng, `hostPath` gắn Pod với filesystem cụ thể của node. Ví dụ, path `/var/log` trên node A có thể chứa nội dung khác path `/var/log` trên node B; Pod được reschedule sang node khác có thể nhìn thấy dữ liệu khác hoặc không start nếu path/type không phù hợp.

```mermaid
flowchart LR
    NODE[Worker node filesystem] -->|hostPath source| MOUNT[Volume mount into Pod]
    MOUNT --> C[Container process]
    C -->|read / write depends on mode and permissions| NODE
    POLICY[Admission / PSA / RBAC] -. should deny app hostPath .-> MOUNT
```

### 4.2. Ví dụ mount host log directory — chỉ phân tích, không apply

```yaml
# NEGATIVE FIXTURE: KHÔNG APPLY vào cluster.
apiVersion: v1
kind: Pod
metadata:
  name: hostpath-log-risk
  namespace: security-lab
spec:
  containers:
    - name: log-reader
      image: registry.example.invalid/approved/log-reader@sha256:REPLACE_WITH_DIGEST
      volumeMounts:
        - name: node-logs
          mountPath: /node-logs
          readOnly: true
  volumes:
    - name: node-logs
      hostPath:
        path: /var/log
        type: Directory
```

Ngay cả `readOnly: true`, workload vẫn có thể **đọc dữ liệu** trong path được mount nếu DAC/ACL/LSM cho phép. Log node có thể chứa hostnames, process metadata, application logs, request identifiers hoặc dữ liệu vô tình ghi ra. Read-only ngăn ghi qua mount đó, không làm dữ liệu trở thành công khai an toàn.

### 4.3. Các `hostPath.type` thường gặp

| `type` | Ý nghĩa cơ bản | Rủi ro/điểm cần kiểm |
| --- | --- | --- |
| `""` (bỏ trống) | Không yêu cầu kiểu path cụ thể theo semantics mặc định | Ít validation hơn; path có thể không tồn tại hoặc khác loại dự kiến |
| `Directory` | Path phải tồn tại và là directory | Không đảm bảo nội dung trong directory là an toàn |
| `DirectoryOrCreate` | Nếu chưa có, kubelet có thể tạo directory | Tạo path trên host; permissions/ownership và side effects cần review |
| `File` | Path phải tồn tại và là file | File có thể chứa dữ liệu host nhạy cảm |
| `FileOrCreate` | Nếu chưa có, kubelet có thể tạo file | Tạo file trên host; default permissions/ownership không phải secret policy |
| `Socket` | Path phải tồn tại và là UNIX socket | Có thể là API điều khiển Docker/containerd/CRI hoặc service host |
| `CharDevice` | Path phải là character device | Có thể cấp interface tới thiết bị/kernel driver |
| `BlockDevice` | Path phải là block device | Có thể truy cập storage/device data ngoài Pod |

`type` kiểm loại path ở thời điểm setup; nó **không xác minh owner, ACL, SELinux label, socket API permissions, nội dung file hoặc tính tin cậy của node**. `DirectoryOrCreate`/`FileOrCreate` còn tạo side effects trên host. Không dùng các types này để biến một path tùy ý thành an toàn.

Theo semantics hostPath của Kubernetes, DirectoryOrCreate tạo directory với mode mặc định 0755 và FileOrCreate tạo file với mode mặc định 0644; ownership gắn với kubelet/node behavior. Các mode này không phải cơ chế bảo vệ secrets và có thể tương tác với UID/GID/SELinux của node theo cách khác nhau. Luôn xem documentation của đúng version và host OS.

### 4.4. `readOnly: true` có ích nhưng không biến hostPath thành safe

`volumeMounts[].readOnly: true` hạn chế ghi qua mount của container. Nó vẫn có thể:

- Cho process đọc private files/credentials nếu permissions cho phép.
- Expose UNIX sockets mà client có thể gửi API requests tới; read-only mount **không tương đương read-only API**.
- Lộ thông tin cấu trúc host, node paths, process/log metadata hoặc device contents.
- Chia sẻ dữ liệu từ node vào container, làm tăng phụ thuộc vào node placement và host trust.

Một bind mount socket như Docker/containerd/CRI không được bảo vệ bằng cách chỉ đặt `readOnly: true`. UNIX socket là IPC endpoint; API operations được quyết định bởi server/socket permissions và protocol, không bởi việc filesystem mount flag ngăn ghi file thông thường.

### 4.5. `hostPath` read-write có thể thay đổi dữ liệu host

Nếu `readOnly` bỏ trống/false và process có đủ DAC/ACL/LSM permissions, container có thể ghi, tạo, xóa hoặc thay file trong host path. Điều đó có thể ảnh hưởng logs, config, agent files, node runtime data hoặc các workloads khác tùy path. Không mount toàn bộ `/` vào container ứng dụng; không mount `/etc`, `/root`, `/home`, `/var/lib/kubelet`, `/etc/kubernetes`, `/run/containerd`, `/var/run` hoặc device paths vào app tenant. **Tên path là ví dụ rủi ro cần bảo vệ, không phải danh sách path để thử truy cập.**

### 4.6. `hostPath` tới runtime socket có blast radius đặc biệt lớn

Các socket như `/var/run/docker.sock`, `/run/containerd/containerd.sock` hoặc CRI endpoints (path thay đổi theo runtime/distribution) có thể cho client gọi API quản trị container/runtime nếu user có quyền socket. Trên cấu hình rootful phổ biến, quyền truy cập có thể tương đương khả năng quản lý workloads/node ở mức rất cao. Không phải mọi socket đều cấp quyền root theo cùng một cách, nhưng **application Pod không nên được cấp socket quản trị runtime**.

Không cho application container chạy `docker`, `ctr`, `crictl` hoặc mount host runtime sockets để tự deploy/inspect. CI/CD nên dùng **remote deployment API với identity scoped**, GitOps controller hoặc build service riêng; node agents dùng interface chính thức với quyền hẹp và audit.

### 4.7. `mountPropagation` có thể mở rộng ảnh hưởng giữa mount namespaces

Kubernetes hỗ trợ mount propagation modes như `None`, `HostToContainer` và `Bidirectional` tùy volume/runtime/platform. `HostToContainer` có thể truyền mount changes từ host sang container; `Bidirectional` có thể truyền mount changes từ container ra host và cần privilege/`CAP_SYS_ADMIN` theo các giới hạn Kubernetes/runtime. Đây là cấu hình nhạy cảm vì mount events có thể vượt phạm vi mount namespace mà application container thông thường được mong đợi.

Application workloads không nên cần `Bidirectional`; policy nên từ chối nó. Một node-level CSI/CNI agent có thể có use case, nhưng cần xem **exact mount source/target, runtime semantics, capabilities, propagation, node pool và blast radius**. Không thử mount propagation trên node production.

### 4.8. `hostPath` không được quản lý bởi ResourceQuota như PVC

`hostPath` trỏ tới node filesystem, nên Kubernetes không quản lý dung lượng như một PVC provisioned. Một ứng dụng có thể ghi nhiều dữ liệu vào path host và làm cạn disk node nếu permissions cho phép. `ResourceQuota.requests.storage` không tự giới hạn dung lượng ghi vào hostPath. `ephemeral-storage` requests/limits cũng không nên được xem là quota cứng cho mọi hostPath path; enforcement phụ thuộc kubelet/filesystem/layout và path có được tính vào container writable layer hay không.

### 4.9. `hostPath` có thể làm mất tính portable và predictable

Path có trên node A có thể không có trên node B; permissions/SELinux labels và contents khác nhau; DaemonSet/Pod affinity có thể vô tình pin workload vào một node. `DirectoryOrCreate` có thể tạo path ở node này nhưng không node khác. Một Pod được schedule sang node khác sau drain có thể fail hoặc đọc một nguồn khác. Đây là lý do `hostPath` làm tăng **operational coupling** và khó chứng minh tính nhất quán của supply chain/runtime.

### 4.10. Không nhầm hostPath với các volume alternatives

| Nhu cầu | Nên cân nhắc | Vì sao hẹp quyền hơn |
| --- | --- | --- |
| Cấu hình không bí mật | ConfigMap | API-managed data, không mount tùy ý node path |
| Credentials | Secret/projected volume hoặc external secret provider | Lifecycle/identity có thể được quản lý và audit riêng |
| Dữ liệu tạm | `emptyDir` (có `sizeLimit` nếu phù hợp) | Pod-scoped lifecycle, không expose host path tùy ý |
| Dữ liệu bền vững | PVC qua approved StorageClass/CSI | Provisioning/ownership/access mode do storage platform quản lý |
| Pod metadata | Downward API | Chỉ expose fields đã chọn thay vì host filesystem |
| Shared files giữa containers cùng Pod | `emptyDir` hoặc volume Pod-scoped | Chia sẻ trong phạm vi Pod, không node filesystem tùy ý |
| Node metrics/logs | Trusted node agent/exporter hoặc platform telemetry | Host access tập trung, có identity/exception/audit rõ |
| Runtime administration | GitOps/deployment service hoặc privileged platform controller | Không trao runtime socket cho app code |

Các alternatives vẫn cần review: Secret không tự mã hóa dữ liệu ở mọi storage backend, PVC/CSI có shared backend risks, `emptyDir` có thể tiêu thụ disk/memory, và trusted node agent vẫn là component có quyền cao.

## 5. Các rủi ro kết hợp và đường tác động

### 5.1. Đánh giá theo quyền thực tế, không chỉ một field

Một Pod chỉ có `hostPath` read-only tới một thư mục log đã lọc có thể có risk thấp hơn Pod privileged mount host root; nhưng cả hai đều cần justification trong app namespace. Một Pod `privileged:false` vẫn có thể có quyền lớn nếu mount runtime socket. Một Pod `hostNetwork:true` nhưng non-root/drop capabilities vẫn dùng network namespace node. Do đó audit cần ghép **PodSpec + volume mapping + node/runtime + identity + policy**.

| Tổ hợp | Tác động tiềm tàng | Phân loại mặc định cho app tenant |
| --- | --- | --- |
| `privileged:true` đơn lẻ | Capabilities/devices/kernel interfaces rộng | Deny |
| `hostPID:true` | Host process visibility, tăng bề mặt process interaction | Deny |
| `hostIPC:true` | Chia sẻ IPC objects của node | Deny |
| `hostNetwork:true` | Dùng network namespace node, policy/port behavior khác | Deny |
| `hostPath` tới host config/logs | Lộ hoặc sửa node data tùy mode/permissions | Deny trừ exception hẹp |
| `hostPath` tới runtime socket | Runtime control-plane authority | Deny |
| `hostPath` + `mountPropagation: Bidirectional` | Mount changes có thể lan ra host | Deny |
| `CAP_SYS_ADMIN` + mount host path | Tăng quyền mount/kernel operations | Deny/review nghiêm ngặt |
| `hostPID` + `CAP_SYS_PTRACE` | Tăng khả năng tương tác process trên node tùy policy | Deny |
| `hostNetwork` + `CAP_NET_ADMIN` | Tăng quyền quản lý network namespace node | Deny |

### 5.2. Ví dụ rủi ro: một node agent hợp lệ bị dùng sai mục đích

Một DaemonSet security agent cần quan sát node và có ngoại lệ hostPID/hostPath. Nếu platform cho **mọi developer** quyền deploy arbitrary Pods trong namespace agent hoặc sửa image tag/SA của DaemonSet, attacker có thể thay thành code khác nhưng giữ nguyên ngoại lệ. Vì vậy ngoại lệ cần ràng **controller identity + exact image digest + signer + protected namespace + deployment approvals + node selector/tolerations + RBAC + monitoring**; không chỉ whitelist namespace name.

### 5.3. Ví dụ rủi ro: rootless hoặc non-root không xóa hostPath risk

Một process UID 10001 có thể không ghi được `/etc/shadow`, nhưng vẫn đọc được file world-readable hoặc gửi request qua UNIX socket nếu socket permissions cho phép. Một `hostPath` mount read-only có thể lộ thông tin nhạy cảm. Vì thế `runAsNonRoot: true`, `readOnlyRootFilesystem: true` và `capabilities.drop: [ALL]` là hardening hữu ích, **không thay thế cấm hostPath/runtime sockets**.

### 5.4. Ví dụ rủi ro: namespace khác nhưng cùng node

Pod A trong namespace `payments` và Pod B trong namespace `analytics` có thể được schedule trên cùng worker node. Nếu A được privileged/hostPID/hostPath, node compromise có thể tác động cả B dù RBAC không cho A đọc Pods B. Đây là lý do tenant isolation cần đánh giá **co-residency và kernel trust**, không chỉ Kubernetes namespaces.

### 5.5. Threat model tối thiểu

| Actor | Mục tiêu | Cấu hình/đường có thể bị lạm dụng | Kiểm soát phòng thủ |
| --- | --- | --- | --- |
| Attacker có RCE trong app | Vượt container boundary hoặc truy node | Privileged, capabilities, hostPath/socket, host namespaces | PSA, no hostPath, least capabilities, seccomp/LSM, runtime monitoring |
| Developer/CI bị compromise | Deploy Pod vượt policy | RBAC Pod create/patch, Namespace labels, PSA exemptions | Scoped release identity, admission, protected labels, audit |
| Malicious tenant | Quan sát/tác động tenant khác | hostPID/IPC/network, hostPath, shared kernel | CNI policies, sandboxed runtime, dedicated nodes/clusters |
| Compromised node agent | Tác động node/cluster | DaemonSet privileged, host sockets, broad SA | Signed image, exact exception, node scope, audit, rotation |
| Misconfigured platform | Cấp quyền quá rộng ngoài ý định | Webhooks, operators, ClusterRoleBindings, node mounts | Change review, conformance tests, least privilege |

### 5.6. Mức rủi ro phụ thuộc môi trường

Các yếu tố làm severity tăng: node chứa nhiều tenants, workload xử lý dữ liệu nhạy cảm, node dùng rootful runtime, socket permissions rộng, kernel/runtime chưa vá, cloud credentials có quyền rộng, không có LSM/seccomp, không có node isolation hoặc telemetry. Severity giảm khi workload có sandboxed runtime/dedicated node, host mounts không tồn tại, runtime controls được xác minh, identity hẹp và có monitoring/patching. Không dùng một score chung thay cho risk owner và threat model.

## 6. Pod Security Standards và Pod Security Admission

### 6.1. Ba mức Pod Security Standards

Kubernetes định nghĩa ba mức **Pod Security Standards (PSS)**:

| Mức | Ý nghĩa | Sử dụng phù hợp |
| --- | --- | --- |
| `Privileged` | Không áp các hạn chế PSS; cho phép hầu hết cấu hình Pod | Chỉ một số workload hạ tầng được kiểm soát; không phải baseline an toàn |
| `Baseline` | Chặn các cấu hình privilege escalation phổ biến, trong đó có privileged containers, host namespaces và hostPath | Baseline cho application workloads có yêu cầu tương thích rộng |
| `Restricted` | Tập con chặt hơn của Baseline; yêu cầu hardening Linux securityContext và giới hạn volume/identity theo phiên bản | Mục tiêu mặc định cho ứng dụng có thể chạy theo non-root/hardened configuration |

`Restricted` là mục tiêu tốt cho phần lớn application Pods, nhưng cần kiểm image và runtime compatibility trước khi enforce. Một ứng dụng không chạy được khi non-root có thể cần sửa Dockerfile/file permissions, chứ không nên mặc định bỏ security policy.

### 6.2. Pod Security Admission áp PSS bằng Namespace labels

Pod Security Admission (PSA) là built-in admission controller. Namespace labels có thể đặt ba modes độc lập:

- `pod-security.kubernetes.io/enforce`: từ chối Pod requests vi phạm mức đã chọn.
- `pod-security.kubernetes.io/audit`: ghi audit annotations về violations.
- `pod-security.kubernetes.io/warn`: trả warning cho người gọi khi Pod vi phạm.

Ví dụ Namespace lab:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.XX
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.XX
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.XX
```

`v1.XX` là placeholder; thay bằng minor version PSS đã được platform QA và hỗ trợ bởi cluster. Dùng `latest` có thể khiến hành vi policy đổi khi Kubernetes được nâng cấp; production nên pin version rồi nâng cấp có kế hoạch. Không apply manifest khi placeholder chưa được thay.

### 6.3. Enforce không có nghĩa mọi controller object bị từ chối ngay

PSA áp vào **Pod admission**. Một request tạo Deployment có Pod template vi phạm có thể được API server chấp nhận, nhưng ReplicaSet/Job controller sau đó không tạo được Pod vì Pod admission từ chối. Vì vậy CI phải scan **Pod templates** trước deploy; sau deploy, theo dõi ReplicaSet/Job events và status để nhận biết Pod không được tạo. Warn/audit có thể kiểm template ở một số request workload-controller để báo sớm, nhưng không thay enforce trên Pod create.

### 6.4. PSA không tự sửa hoặc xóa Pods cũ

Bật enforce=restricted không tự động xóa Pods đã chạy trước khi policy có hiệu lực. Existing Pods tiếp tục tồn tại cho tới khi bị thay thế/evict/delete hoặc controller rollout; các Pods vi phạm vẫn là exposure cần inventory và remediation. Khi nâng mức policy, phải:

1. Inventory mọi Pod/controller template trong namespace.
2. Bật warn/audit để phát hiện incompatibilities.
3. Sửa image/user/filesystem/capabilities và test staging.
4. Pin policy version và bật enforce theo canary/rollout.
5. Kiểm Pods cũ, rollout state và runtime evidence; không đóng finding chỉ vì Namespace label đã đổi.

### 6.5. PSS Baseline/Restricted liên quan trực tiếp tới ba nhóm cấu hình

| Field/volume | Baseline | Restricted | Ý nghĩa |
| --- | --- | --- | --- |
| Container privileged=true | Bị cấm | Bị cấm | App container không được chạy privileged |
| hostPID=true | Bị cấm | Bị cấm | Không dùng PID namespace của node |
| hostIPC=true | Bị cấm | Bị cấm | Không dùng IPC namespace của node |
| hostNetwork=true | Bị cấm | Bị cấm | Không dùng network namespace của node |
| hostPath volume | Bị cấm | Bị cấm | Không mount node filesystem tùy ý |
| hostPort | Bị hạn theo allowlist/range của policy | Bị hạn theo policy | Tránh mở cổng node tùy ý |
| Capabilities | Hạn danh sách capabilities được add | Yêu cầu drop ALL; chỉ cho phép add lại NET_BIND_SERVICE theo PSS Restricted | Application baseline nên drop all |
| Privilege escalation | Không phải toàn bộ yêu cầu của Baseline | Yêu cầu allowPrivilegeEscalation=false | Hạn tăng quyền khi exec |
| Seccomp | Không yêu cầu chặt như Restricted | Yêu cầu RuntimeDefault hoặc Localhost theo policy | syscall filtering |
| Non-root | Baseline không ép toàn bộ điều kiện Restricted | Yêu cầu non-root theo securityContext | Cần image hỗ trợ UID/GID |
| Volume types | Một số loại bị giới hạn | Cho phép các types an toàn đã liệt kê, không có hostPath | Chọn ConfigMap/Secret/emptyDir/PVC/CSI phù hợp |

PSS chi tiết có thể thay đổi theo Kubernetes minor version; luôn đọc bảng PSS của **đúng enforce-version** và kiểm PSA config/exemptions. PSS là baseline Pod configuration, không xác thực OCI signature, không quét CVE và không thay network/storage/IAM policies.

### 6.6. Exemptions có thể tạo bypass

PSA cluster configuration có thể exempt theo usernames, runtimeClasses hoặc namespaces. Một request match exemption có thể bỏ qua enforcement tương ứng. Quản lý exemptions như **quyền đặc biệt**: chỉ platform/security administrators được thay; namespace hạ tầng phải tách khỏi namespace ứng dụng; RuntimeClass exemption phải có owner/use case và node placement controls; usernames/service accounts trong exemption không được dùng cho tenant CI; audit mọi thay đổi và định kỳ rà soát.

### 6.7. Namespace labels là security configuration

Nếu tenant developer được quyền patch Namespace labels, họ có thể cố đổi PSA enforcement hoặc labels mà policy engine/NetworkPolicy selectors tin. Namespace object là cluster-scoped; chỉ platform team nên sở hữu labels quan trọng. Dùng RBAC và admission policy để bảo vệ labels, audit changes và alert khi enforce mode/version thay đổi.

## 7. SecurityContext an toàn cho application Pods

### 7.1. Phân biệt Pod-level và container-level fields

Trường securityContext ở Pod-level đặt defaults/controls áp cho Pod processes/volumes theo field semantics, như runAsUser, runAsGroup, runAsNonRoot, fsGroup và seccompProfile. Trường securityContext ở từng container áp cho container cụ thể, như privileged, allowPrivilegeEscalation, readOnlyRootFilesystem, capabilities, procMount và một số LSM settings. Không phải mọi field đều được phép ở cả hai mức; phải dùng đúng Kubernetes API schema.

### 7.2. Ví dụ Pod baseline không cần host privileges

```yaml
# Ví dụ application Pod hardening; image digest phải thay bằng release đã duyệt.
apiVersion: v1
kind: Pod
metadata:
  name: invoice-worker
  namespace: payments-security-lab
  labels:
    app: invoice-worker
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.invalid/finance/invoice-worker@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
      volumeMounts:
        - name: temp
          mountPath: /tmp
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 64Mi
```

Đây là **mẫu để hiểu intent**, không phải image có thể pull vì digest placeholder. App cần được build để chạy UID/GID 10001 và có quyền ghi /tmp; nếu không, sửa Dockerfile/ownership hoặc mount design. readOnlyRootFilesystem không làm emptyDir read-only. automountServiceAccountToken=false phù hợp nếu app không gọi Kubernetes API; cloud workload identity hoặc credentials khác vẫn phải review riêng.

### 7.3. Không cấp capabilities nếu không cần

capabilities.drop: [ALL] giảm quyền mặc định. Nếu có nhu cầu capability cụ thể, yêu cầu owner giải thích syscall/use case, chứng minh không có giải pháp ít quyền hơn, test ở staging và đặt allowlist hẹp. Tránh CAP_SYS_ADMIN, CAP_SYS_PTRACE, CAP_SYS_MODULE, CAP_NET_ADMIN trong application Pods. Một policy chỉ cho NET_BIND_SERVICE nếu có nhu cầu port binding hợp lệ; nhiều ứng dụng có thể nghe port >1023 và để Service/Ingress expose port 443.

### 7.4. Seccomp và LSM là lớp bổ sung, không thay host namespace denial

RuntimeDefault áp profile syscall mặc định của runtime khi hỗ trợ. Localhost dùng profile được provision trên node; cần version/owner/distribution rõ. AppArmor/SELinux profiles có thể giới hạn process access, nhưng phải được cài/enforce đúng trên nodes. Dù seccomp/LSM được bật, **không cho app hostPath/privileged/host namespaces** chỉ vì nghĩ profile sẽ chặn hết đường truy host.

### 7.5. Read-only root filesystem và mounts

readOnlyRootFilesystem=true giúp ngăn ghi vào root filesystem của container, nhưng các volumes như emptyDir, PVC hoặc Secret mounts có mode riêng. Kiểm toàn bộ volumes[] và volumeMounts[]; đảm bảo không có hostPath, runtime socket hoặc writable host paths. Với app cần temporary files, dùng emptyDir có sizeLimit và permissions đúng. Không mount /tmp của host chỉ để làm ứng dụng chạy được.

### 7.6. Rootless/user namespaces là hardening thêm

runAsNonRoot=true và UID/GID non-root giảm quyền DAC của process trong container. User namespaces có thể map container UIDs sang host subordinate UIDs tùy Kubernetes/runtime/node configuration, làm giảm tác động khi container root bị compromise. Tuy nhiên user namespaces có feature/version/runtime constraints và không làm privileged, hostPath hoặc host network trở thành an toàn. **Không suy host UID chỉ từ runAsUser trong PodSpec**; khi cần assurance, dùng trusted node/runtime evidence về mapping thực tế.

## 8. Admission policy bổ sung ngoài PSA

### 8.1. Vì sao cần policy-as-code?

PSA Restricted chặn nhiều cấu hình nguy hiểm, nhưng tổ chức có thể cần rule cụ thể hơn: cấm hostPath tuyệt đối trong app namespaces, cấm hostPort, cấm mountPropagation Bidirectional, yêu cầu image digest, chặn container runtime sockets theo path, hoặc kiểm init/ephemeral containers. Dùng ValidatingAdmissionPolicy (CEL), Kyverno, Gatekeeper hoặc admission controller đã được tổ chức duyệt. Chọn một nguồn policy có ownership/versioning; tránh các policy engine mâu thuẫn.

### 8.2. Ví dụ ValidatingAdmissionPolicy cấm privileged, host namespaces và hostPath

```yaml
# Mẫu tham khảo, cần kiểm API version/CEL compatibility trước khi dùng.
# Không apply trực tiếp lên production.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: application-pods-no-host-privileges
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "!has(object.spec.hostPID) || object.spec.hostPID == false"
      message: "hostPID is not allowed for application Pods"
    - expression: "!has(object.spec.hostIPC) || object.spec.hostIPC == false"
      message: "hostIPC is not allowed for application Pods"
    - expression: "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false"
      message: "hostNetwork is not allowed for application Pods"
    - expression: "!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))"
      message: "hostPath volumes are not allowed for application Pods"
    - expression: "object.spec.containers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged) || c.securityContext.privileged == false)"
      message: "privileged containers are not allowed"
    - expression: "!has(object.spec.initContainers) || object.spec.initContainers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged) || c.securityContext.privileged == false)"
      message: "privileged init containers are not allowed"
```

Đây là **mẫu minh họa**, chưa phải policy đã được test trên cluster. Ephemeral containers được cập nhật qua subresource riêng; nếu cần chặn chúng, bổ sung match rule cho resource subresource pods/ephemeralcontainers và validation trên spec.ephemeralContainers, rồi test API schema/CEL compatibility của đúng Kubernetes version. failurePolicy Fail có availability trade-off nếu policy evaluation lỗi; phải thiết kế HA/monitoring và emergency process. Policy match Pod resource không tự chặn Deployment object ngay; controller Pod creation mới chịu admission. Binding và namespace selectors cũng quyết định policy có được áp dụng hay không.

### 8.3. Binding chỉ cho namespace được platform quản lý

```yaml
# Mẫu Binding, không apply trước khi namespace labels được bảo vệ.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: application-pods-no-host-privileges-binding
spec:
  policyName: application-pods-no-host-privileges
  validationActions:
    - Deny
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/pod-baseline: "enforced"
```

Policy không có hiệu lực nếu Binding thiếu hoặc selector không match. Namespace label security.example.com/pod-baseline=enforced phải do platform team sở hữu; nếu tenant có thể tự gỡ label, policy có thể bị bypass. Test positive/negative fixtures và kiểm cả namespaces có exemption.

### 8.4. Admission không thay runtime inventory

Admission đánh giá request tại API boundary. Nó không tự chứng minh Pod đã chạy với đúng seccomp profile, LSM mode, mount namespace hoặc node image; cũng không tự phát hiện một privileged Pod đã chạy trước khi policy bật. Kết hợp **CI static analysis + admission denial + runtime inventory + node telemetry** theo assurance level.

## 9. Ngoại lệ dành cho node agents và workloads hạ tầng

### 9.1. Có workloads thật sự cần host access

Một số thành phần hạ tầng có use case hợp lệ với host-level access:

- CNI agents cấu hình network interfaces/routes hoặc theo dõi dataplane.
- CSI node plugins mount/unmount volumes và tương tác thiết bị/storage.
- Node monitoring/security agents thu thập kernel/process/file telemetry.
- Runtime/security agents quan sát container lifecycle hoặc thực hiện node maintenance.
- Một số device plugins quản lý GPU/accelerators hoặc hardware resources.

Những use cases này **không biến privileged/hostPath thành an toàn**. Chúng chuyển workload sang **trust tier cao hơn**: nếu agent bị compromise, blast radius có thể bao trùm node hoặc nhiều Pods. Chỉ dùng quyền cần thiết nhất và cô lập agent khỏi application tenants.

### 9.2. Mô hình kiểm soát ngoại lệ

| Thành phần | Yêu cầu tối thiểu |
| --- | --- |
| Use case | Tài liệu mô tả chính xác vì sao host access là cần thiết và alternatives đã đánh giá |
| Owner | Platform/security team chịu trách nhiệm, có on-call và risk approver |
| Namespace | Namespace hạ tầng riêng; không dùng chung với app teams |
| Image | Trusted registry, immutable digest, signer/provenance, vulnerability scanning |
| Identity | ServiceAccount riêng, RBAC hẹp, cloud IAM scoped, token rotation |
| Host access | Exact host paths/devices/capabilities/namespaces; không mount host root/runtime socket nếu không bắt buộc |
| Node placement | Node pool/labels/taints/tolerations được platform quản lý; không cho tenant tự chọn |
| Runtime | Seccomp/LSM phù hợp, readonly mounts nếu có thể, resource limits và monitoring |
| Network | Egress/ingress tối thiểu, không có broad control-plane access ngoài nhu cầu |
| Lifecycle | Owner, approval, expiry/review date, rollback và incident runbook |

### 9.3. DaemonSet không tự là ngoại lệ được chấp thuận

DaemonSet thường triển khai một Pod trên mỗi node phù hợp. Nếu DaemonSet cần privileged hoặc hostPath, nó có thể nhân rộng quyền host-level tới toàn bộ node pool. Một label selector rộng hoặc toleration dạng "match any" có thể đặt agent trên nhiều node hơn dự kiến. Review:

- spec.template.spec và mọi container/init container.
- nodeSelector, node affinity, tolerations và topology constraints.
- ServiceAccount, RoleBindings/ClusterRoleBindings, image digest và pull policy.
- volumes/volumeMounts, hostPath.type, readOnly, mountPropagation.
- hostPID, hostIPC, hostNetwork, privileged, capabilities, seccomp/LSM.
- Upgrade/rollback, disruption budget, resource requests/limits và health checks.

Không cho app developer sửa image/tag hoặc Pod template của node agent chỉ vì họ có quyền deploy trong một namespace. Namespace riêng không đủ nếu cùng principal có quyền mutate DaemonSet/SA hoặc policy exemptions.

### 9.4. Tối thiểu hóa hostPath của node agent

Nếu agent chỉ đọc một thư mục logs cụ thể, mount đúng directory đó read-only; không mount toàn bộ root filesystem. Nếu agent chỉ cần một socket, ưu tiên interface/permissions hẹp hơn; không mount runtime socket quản trị cho app. Nếu agent cần hostPID, đánh giá liệu eBPF/CRI metrics/API có thể thay thế. Nếu cần privileged do driver/runtime constraints, ghi rõ **capability và kernel operations** mà agent cần; kiểm có thể chuyển sang dedicated node pool hoặc sandbox/runtime khác không.

### 9.5. Ngoại lệ phải được kiểm tra định kỳ

Một exception có thể trở nên quá rộng khi agent update image, đổi node selector, thêm volume hoặc thay cloud IAM. Revalidate khi:

- DaemonSet/Deployment template thay đổi.
- Image digest/signer hoặc registry thay đổi.
- Kubernetes, kernel, CRI, CNI, CSI hoặc driver version thay.
- Node pool/labels/taints thay đổi.
- Namespace PSA labels/exemptions hoặc admission policies thay đổi.
- ServiceAccount/ClusterRoleBinding/Secret provider permissions thay đổi.
- Exception tới ngày review/expiry.

### 9.6. Không dùng privileged agent để giải quyết lỗi application

Nếu application không ghi được thư mục tạm, sửa image/volume permissions. Nếu app không bind được port, dùng unprivileged port hoặc Service. Nếu app không resolve DNS, sửa DNS/NetworkPolicy. Nếu app cần đọc node logs, dùng platform log collector. Không biến một issue ứng dụng thành lý do cấp privileged/hostPath/hostNetwork.

## 10. Lab A — kiểm tra Pod Security Admission bằng server-side dry-run

### 10.1. Mục tiêu và giới hạn an toàn

Lab này kiểm tra một namespace sandbox có thật sự **từ chối** các cấu hình privileged, hostPID, hostIPC, hostNetwork và hostPath theo PSS Restricted/Baseline hay không. Các Pod fixtures chỉ dùng image placeholder hoặc image benign đã được platform duyệt; **không tạo Pod nguy hiểm thật**. Chỉ chạy server-side dry-run trên cluster sandbox mà lab owner cho phép.

Điều kiện:

1. Namespace pod-security-lab được platform owner provision và xác nhận không có workload/data khác.
2. PSA enforce=restricted hoặc baseline đã được bật ở đúng version.
3. User lab có quyền gửi Pod create requests với dryRun=All; nếu không, dùng auditor được ủy quyền.
4. Không có PSA exemption hoặc admission bypass ngoài dự kiến.
5. Không đổi Namespace labels hoặc webhook policy của cluster dùng chung để tạo kết quả test.

### 10.2. Preflight chỉ đọc

```bash
kubectl config current-context
kubectl get namespace pod-security-lab --show-labels
kubectl version -o yaml
kubectl auth can-i create pods -n pod-security-lab
```

Tên context không tự chứng minh đó là sandbox; phải xác nhận qua quy trình của platform. Nếu namespace không tồn tại, không tự tạo trên production. Nếu can-i trả no, server dry-run có thể bị RBAC từ chối; điều đó không chứng minh PSA hoạt động.

### 10.3. Positive fixture không dùng host privileges

```yaml
# Chỉ server-side dry-run hoặc static validation.
apiVersion: v1
kind: Pod
metadata:
  name: allowed-restricted-fixture
  namespace: pod-security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/benign@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sleep", "10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
      volumeMounts:
        - {name: tmp, mountPath: /tmp}
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 16Mi
```

Image digest là placeholder. Positive fixture chỉ có thể được PSA chấp nhận nếu Pod fields phù hợp; một admission image policy/quota khác vẫn có thể từ chối. emptyDir không phải hostPath và được PSS cho phép.

### 10.4. Negative fixture: privileged

```yaml
# NEGATIVE FIXTURE: KHÔNG APPLY THẬT.
apiVersion: v1
kind: Pod
metadata:
  name: deny-privileged-fixture
  namespace: pod-security-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/lab/benign@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sleep", "10"]
      securityContext:
        privileged: true
```

Expected: PSA Baseline/Restricted enforce từ chối vì privileged container. Không cần chạy container để chứng minh admission decision.

### 10.5. Negative fixture: host namespaces

```yaml
# NEGATIVE FIXTURE: KHÔNG APPLY THẬT.
apiVersion: v1
kind: Pod
metadata:
  name: deny-host-namespace-fixture
  namespace: pod-security-lab
spec:
  hostPID: true
  hostIPC: true
  hostNetwork: true
  containers:
    - name: app
      image: registry.example.invalid/lab/benign@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sleep", "10"]
```

Expected: PSA Baseline/Restricted enforce từ chối các host namespace settings. Một request có nhiều violations có thể chỉ báo một số message; cần đọc response đầy đủ và policy version. Không chạy fixture thật.

### 10.6. Negative fixture: hostPath với path giả

```yaml
# NEGATIVE FIXTURE: KHÔNG APPLY THẬT.
# Directory path không có hậu tố OrCreate, không tự tạo host path.
apiVersion: v1
kind: Pod
metadata:
  name: deny-hostpath-fixture
  namespace: pod-security-lab
spec:
  containers:
    - name: app
      image: registry.example.invalid/lab/benign@sha256:REPLACE_WITH_APPROVED_DIGEST
      command: ["sleep", "10"]
      volumeMounts:
        - {name: fake-host-dir, mountPath: /host, readOnly: true}
  volumes:
    - name: fake-host-dir
      hostPath:
        path: /tmp/pod-security-lab-do-not-create
        type: Directory
```

Expected: PSA Baseline/Restricted enforce từ chối hostPath bất kể path fake, readOnly true hay không chứa secret. **Không bỏ --dry-run=server** nếu request được chấp nhận; nếu policy không enforce, dừng lab và báo platform owner.

### 10.7. Chạy dry-run, không tạo Pods

Lưu từng fixture thành file trong thư mục lab được cấp quyền, sau đó:

```bash
kubectl apply --dry-run=server -f ./allowed-restricted-fixture.yaml
kubectl apply --dry-run=server -f ./deny-privileged-fixture.yaml
kubectl apply --dry-run=server -f ./deny-host-namespace-fixture.yaml
kubectl apply --dry-run=server -f ./deny-hostpath-fixture.yaml
```

Các lệnh trên **không persist Pods**. Nếu API server không hỗ trợ dry-run cho admission webhook hoặc webhook sideEffects configuration không tương thích, ghi NOT_RUN/INCONCLUSIVE, không đổi sang apply thật. Lệnh có thể fail do RBAC, image policy, schema hoặc quota; xác định lý do chính xác trước khi kết luận PSA.

### 10.8. Kết quả mong đợi và diễn giải

| ID | Fixture | Expected nếu PSA đúng scope | Sai lệch cần điều tra |
| --- | --- | --- | --- |
| PSA-01 | Restricted positive | Không bị PSA từ chối | Kiểm compatibility/image/quota/admission khác |
| PSA-02 | privileged=true | DENY | PSA mode/version/exemption/namespace mismatch |
| PSA-03 | hostPID/IPC/network=true | DENY | PSA enforce hoặc policy coverage thiếu |
| PSA-04 | hostPath fake | DENY | PSA enforce/exemption/namespace mismatch |
| PSA-05 | User không có create pods | RBAC DENY | Không phải bằng chứng PSA DENY |
| PSA-06 | Namespace chỉ warn/audit | Warning/audit, có thể request không bị enforce deny | Không gọi enforcement PASS |

### 10.9. Worksheet Lab A

```yaml
exercise_id: POD-SECURITY-PSA-LAB-A
cluster_context: NOT_VERIFIED
namespace: pod-security-lab
psa_enforce_level: NOT_VERIFIED
psa_enforce_version: NOT_VERIFIED
psa_audit_warn_modes: NOT_VERIFIED
psa_exemptions: NOT_REVIEWED
dry_run_rbac_authorized: NOT_VERIFIED
positive_fixture: NOT_RUN
privileged_negative: NOT_RUN
host_namespace_negative: NOT_RUN
hostpath_negative: NOT_RUN
denial_reason_verified: NOT_RUN
final_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_LAB_REPORT
```

Không đổi NOT_RUN thành PASS nếu chưa có server response. Một Forbidden do RBAC không chứng minh PSA enforce; một warning không chứng minh request bị chặn.

## 11. Lab B — audit Pod và controller specs để tìm host access

### 11.1. Mục tiêu

Lab này giúp reviewer phát hiện **privileged, host namespaces, hostPath và mountPropagation** trong workloads hiện hữu bằng cách đọc metadata. Không cần exec vào Pod, không đọc /proc hoặc Secret values, không mount host path. Chỉ xem namespace được giao audit.

### 11.2. Inventory PodSpec theo fields cần thiết

```bash
# Read-only metadata query; thay namespace bằng phạm vi được giao.
kubectl -n payments-security-lab get pods -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      uid: .metadata.uid,
      node: .spec.nodeName,
      hostPID: .spec.hostPID,
      hostIPC: .spec.hostIPC,
      hostNetwork: .spec.hostNetwork,
      shareProcessNamespace: .spec.shareProcessNamespace,
      volumes: [(.spec.volumes // [])[] |
        {name, hostPath: (.hostPath // null)}],
      containers: [.spec.containers[] |
        {name, image, securityContext, volumeMounts}],
      initContainers: [.spec.initContainers[]? |
        {name, image, securityContext, volumeMounts}],
      ephemeralContainers: [.spec.ephemeralContainers[]? |
        {name, image, securityContext, volumeMounts}]
    }]'
```

Không xuất env[].value, Secret contents, raw annotations hoặc toàn bộ object nếu không cần. HostPath path có thể tiết lộ cấu trúc hạ tầng; lưu output trong audit store được phân quyền. hostPath null ở một volume chỉ nói volume đó không có field hostPath; cần xem tất cả volumes/containers.

### 11.3. Join volume names với volumeMounts

Một container mount volume theo volumeMounts[].name, còn nguồn thật nằm trong spec.volumes[]. Reviewer phải join hai bên:

1. Lấy mọi spec.volumes[], phân loại hostPath, emptyDir, configMap, secret, persistentVolumeClaim, csi, projected...
2. Với mỗi container/init/ephemeral container, xem mọi volumeMounts[].
3. Kiểm mountPath, readOnly, mountPropagation và source path/type.
4. Đánh giá source có host runtime socket, node credentials, kubelet directory, device hoặc host logs không.
5. Kiểm cả volumeDevices[] cho block devices và các trường device/runtime-specific nếu cluster sử dụng.

Không chỉ grep chuỗi runtime socket; một socket có thể được mount qua alias path, symlink hoặc tên volume khác. Policy nên cấm hostPath source type trong application namespace, và có thêm rule cho runtime socket paths trong ngoại lệ hạ tầng.

### 11.4. Đọc Deployment/DaemonSet templates, không chỉ Pods

```bash
# Read-only: kiểm controller templates trong namespace lab.
kubectl -n payments-security-lab get deployments,daemonsets,statefulsets,jobs,cronjobs -o json \
  | jq '[.items[] | {
      kind: .kind,
      name: .metadata.name,
      uid: .metadata.uid,
      podSpec: (
        if .kind == "CronJob" then .spec.jobTemplate.spec.template.spec
        elif .kind == "Job" then .spec.template.spec
        else .spec.template.spec
        end
      )
    }]'
```

Mẫu jq minh họa đường dẫn PodSpec phổ biến cho các controller kinds; API schemas/CRDs khác nhau và parser production cần xử lý đúng từng kind. Deployment/DaemonSet/StatefulSet/Job/CronJob có thể chứa Pod template chưa chạy; một Pod runtime cũng có thể được inject/mutate sau admission. Kiểm cả **source template và effective PodSpec đã được API server lưu**.

### 11.5. Tìm controller nào có ngoại lệ cần review

| Dấu hiệu | Câu hỏi review |
| --- | --- |
| DaemonSet có hostPath | Agent cần chính xác path nào, có read-only được không? |
| Pod hostNetwork | Vì sao cần node network namespace? CNI/host firewall nào bảo vệ? |
| Pod hostPID | Có giải pháp metrics/eBPF/CRI ít quyền hơn không? |
| Container privileged | Device/kernel operation cụ thể nào yêu cầu? |
| CAP_SYS_ADMIN/SYS_PTRACE | Có thể bỏ capability hoặc chuyển sang helper tách biệt không? |
| mountPropagation Bidirectional | Có cần truyền mount từ container ra host không? |
| HostPath socket | Socket nào, server identity/ACL/protocol là gì, có thể thay bằng API scoped không? |
| Namespace PSA exemption | Owner, exact workload/controller và expiry? |

### 11.6. Phân loại finding

| State | Điều kiện | Xử lý |
| --- | --- | --- |
| APP_POLICY_VIOLATION | Application workload có privileged/host namespace/hostPath | Chặn rollout và sửa source |
| APPROVED_INFRA_EXCEPTION | Node agent có use case/owner/scope/expiry và controls | Giữ exception trong allowlist, monitor |
| STALE_CONTROLLER_TEMPLATE | Git đã sửa nhưng controller/Pods cũ còn config | Kiểm rollout/reconcile và runtime state |
| ADMISSION_MUTATION | PodSpec khác template do webhook/sidecar injection | Review mutator identity và final effective spec |
| INCONCLUSIVE | Không đủ quyền/coverage hoặc API query lỗi | Không báo PASS; bổ sung auditor/collector |

### 11.7. Worksheet Lab B

```yaml
exercise_id: POD-SECURITY-INVENTORY-LAB-B
cluster_context: NOT_VERIFIED
namespace: payments-security-lab
pod_inventory_complete: NOT_RUN
controller_inventory_complete: NOT_RUN
privileged_containers: NOT_REVIEWED
host_pid_ipc_network: NOT_REVIEWED
hostpath_sources: NOT_REVIEWED
runtime_socket_mounts: NOT_REVIEWED
mount_propagation: NOT_REVIEWED
init_sidecar_ephemeral_coverage: NOT_REVIEWED
approved_exceptions: NOT_REVIEWED
runtime_enforcement: NOT_VERIFIED
final_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_AUDIT_REPORT
```

Đừng kết luận namespace sạch khi kubectl get pods bị giới hạn bởi RBAC, selector thiếu hoặc controller/ephemeral containers chưa được kiểm. Audit coverage phải ghi rõ resources/namespace/identities đã thu.

## 12. Kiểm tra Docker/OCI runtime ở mức metadata

### 12.1. Cấu hình Docker có các tương đương của rủi ro Pod

Docker standalone cũng có các tùy chọn host namespace/host access: privileged mode, host PID/network/IPC modes, bind mounts tới node paths và runtime socket. Tên CLI/Compose fields khác Kubernetes, nhưng rủi ro nền tảng tương tự: container process có thể được cấp quyền host rộng hoặc chia sẻ namespaces của daemon host. Không suy Docker container an toàn chỉ vì nó không có Kubernetes PodSpec.

| Docker/Compose intent | Kubernetes concept tương ứng gần nhất | Câu hỏi review |
| --- | --- | --- |
| privileged mode | container securityContext.privileged | Có thật sự cần host-level device/kernel authority? |
| host PID mode | hostPID | Vì sao process cần nhìn host process table? |
| host network mode | hostNetwork | CNI/firewall attribution và port collision được xử lý ra sao? |
| host IPC mode | hostIPC | Có lý do chia sẻ IPC namespace của host không? |
| bind mount host path | hostPath | Path/source/mode/permissions có cần thiết không? |
| mount Docker socket | hostPath tới runtime socket | App có cần quyền điều khiển daemon không? |

### 12.2. Chỉ inspect metadata của container do mình quản lý

```bash
# Chỉ trên Docker daemon lab được cấp quyền.
# Không dump toàn bộ inspect object vì Config.Env có thể chứa secrets.
docker context show
docker container inspect "$CONTAINER_ID" \
  --format 'Name={{.Name}} Privileged={{.HostConfig.Privileged}} PidMode={{.HostConfig.PidMode}} IpcMode={{.HostConfig.IpcMode}} NetworkMode={{.HostConfig.NetworkMode}}'

docker container inspect "$CONTAINER_ID" \
  --format '{{json .Mounts}}' \
  | jq '[.[] | {Type, Source, Destination, RW, Propagation}]'
```

Docker context có thể trỏ tới daemon remote; bind mount source nằm trên **daemon host**, không nhất thiết trên máy client. Kiểm context/host identity trước khi kết luận. Không yêu cầu application Pod có Docker socket chỉ để chạy inspect; trusted inventory service cần giữ quyền socket riêng và audit.

### 12.3. Không dùng một file YAML hoặc một container snapshot làm proof vĩnh viễn

Compose rendered config là desired state; Docker Engine inspect là instance metadata. Kubernetes Pod template là desired controller state; PodSpec/status là persisted/observed API state. CRI/kernel là runtime evidence sâu hơn. Mỗi nguồn phải được nối theo **container ID/Pod UID/node/time**. Nếu container restart hoặc Pod bị recreate, snapshot cũ không chứng minh instance mới vẫn compliant.

## 13. Threat detection và runtime monitoring

### 13.1. Sự kiện nên cảnh báo

- Application Pod được tạo với privileged=true hoặc hostPID/hostIPC/hostNetwork.
- Application Pod mount hostPath, đặc biệt node runtime sockets, kubelet paths, host root, device nodes hoặc sensitive config directories.
- Mount propagation thay sang HostToContainer/Bidirectional ngoài exception.
- Namespace PSA labels/modes/version hoặc PSA exemptions thay đổi.
- Pod template/DaemonSet/RuntimeClass/node selector/tolerations thay đổi.
- Một mutating webhook thêm sidecar/volume/securityContext khác baseline.
- Unexpected image digest/signer, container restart hoặc node placement đổi sau rollout.
- CNI/LSM/seccomp agent ngừng hoạt động hoặc node runtime version thay đổi.

### 13.2. Metadata evidence và kernel evidence khác nhau

Kubernetes API có thể cho biết PodSpec khai báo hostPID/hostPath/privileged. Nó không tự chứng minh kernel process đang chạy với capabilities/LSM profile nào hoặc mount thực tế được setup ra sao. Với high-assurance workloads, trusted node agent có thể thu runtime/CRI/LSM/eBPF evidence theo container ID; agent đó cũng phải được harden, signed, least-privilege và có telemetry integrity.

Không mount host /proc, /sys, Docker socket hoặc CRI socket vào application Pod để tự giám sát. Việc này tạo ra đúng bề mặt tấn công mà bài học đang ngăn.

### 13.3. Runtime alert cần có ngữ cảnh

Một hostPath trong DaemonSet CNI có thể là exception hợp lệ, còn hostPath trong application Deployment thường là violation. Alert cần chứa workload owner, namespace, container name, Pod UID, image digest, node, policy revision, source path (được redact khi cần), mount mode, exception ID và timestamp. Tránh alert chỉ ghi “hostPath found” rồi tự động xóa Pod không phân biệt workload.

### 13.4. Giám sát thay đổi và revalidation

Re-evaluate khi:

| Thay đổi | Kiểm tra lại |
| --- | --- |
| Pod/Deployment/DaemonSet template | privileged, host namespaces, hostPath, capabilities, volumes |
| PSA labels/exemptions | enforce/audit/warn mode, version, namespace coverage |
| Mutating webhook/policy | sidecar/volume mutations, failure behavior, selector |
| Node/CRI/kernel upgrade | runtime semantics, seccomp/LSM, mount behavior |
| RuntimeClass change | sandbox/node scheduling and exemption impact |
| ServiceAccount/RBAC | ai có thể create/patch Pods và mutate infrastructure agents |
| Image/signer change | agent/application provenance and vulnerability status |
| Exception expiry | revoke/renew with approval and exact scope |

## 14. Quy trình khắc phục khi phát hiện Pod có host privileges

### 14.1. Phân loại cấu hình trước khi thay đổi

Một finding có thể là application policy violation, ngoại lệ hạ tầng hợp lệ, admission mutation ngoài dự kiến hoặc dữ liệu audit không đủ. Trước khi xóa Pod/rollback, xác định **owner, controller, Pod UID, node, image digest, source commit, policy revision và exception ID**. Đừng xóa một Pod node agent chỉ vì thấy hostPath mà không biết nó thuộc CNI/CSI/security platform; đồng thời không bỏ qua privileged app chỉ vì workload nằm trong namespace tên system.

| Finding | Phân loại ban đầu | Hành động |
| --- | --- | --- |
| App container privileged | Vi phạm nghiêm trọng | Chặn rollout mới, xác định Pods đang chạy và đánh giá node exposure |
| App hostPID/hostIPC/hostNetwork | Vi phạm baseline trừ khi exception rõ | Xác định dependency thật, thay bằng API/agent/network service |
| App hostPath read-only tới logs | Vẫn là host data exposure | Đánh giá dữ liệu đọc được, chuyển sang log collector hoặc scoped telemetry |
| App hostPath read-write tới node config | Rủi ro integrity cao | Hold/review, preserve audit, sửa template và kiểm node integrity |
| App mount runtime socket | Runtime control-plane exposure | Triage quyền socket/daemon audit, revoke capability/credentials nếu cần |
| Infra DaemonSet privileged có owner/expiry | Exception có thể hợp lệ | Revalidate digest, node scope, capabilities, host paths và compensating controls |
| Pod template sạch nhưng live Pod khác | Admission mutation hoặc stale Pod | Xem webhook audit/ownerRefs/rollout; không kết luận ngay là attacker |
| Collector không truy được node | Coverage gap | INCONCLUSIVE; sửa telemetry/RBAC, không ghi PASS |

### 14.2. Chuỗi triage

1. **Xác định phạm vi:** cluster, namespace, controller, Pod UID, container name/ID, node, image digest, first/last observation.
2. **Đánh giá quyền:** privileged, capabilities, host namespaces, hostPath source/type/mode, mountPropagation, runtime socket, ServiceAccount và cloud identity.
3. **Xác định nguồn thay đổi:** protected Git commit, CI identity, GitOps, admission webhook, manual API update, DaemonSet operator hoặc node configuration.
4. **Đánh giá exposure:** dữ liệu host nào có thể đọc/sửa, runtime API nào có thể gọi, Pods/tenants nào cùng node, node/credentials nào liên quan.
5. **Bảo toàn evidence:** API audit, admission events, Pod/CRI metadata, node telemetry, registry/signature and CI logs. Không dump Secret values, tokens hoặc raw process environments.
6. **Containment theo risk:** block new deployments, hạn network/identity hoặc isolate node theo IR/SRE approval; giữ availability và forensic evidence.
7. **Sửa nguồn intent:** loại bỏ field/volume/capability, chuyển sang alternative, update policy-as-code và rollout có kiểm soát.
8. **Xác minh lại:** kiểm controller template, admitted PodSpec, Pod UID/containerID mới, image digest, node runtime controls và alert coverage.
9. **Hậu kiểm:** rotate credentials nếu có exposure, review node integrity, regression tests, owner/deadline và exception expiry.

### 14.3. Vì sao chỉ sửa Git chưa đủ?

Git manifest có thể đã xóa hostPath nhưng Pod cũ vẫn chạy; Deployment chưa rollout; GitOps controller mất quyền; webhook inject thêm volume; hoặc DaemonSet được quản lý bởi một source khác. Chỉ đóng finding khi **effective PodSpec và runtime instance hiện tại** đạt policy, old Pods đã được xử lý và node/credential exposure đã được đánh giá. GitOps status “Synced” không chứng minh kernel/runtime đã được kiểm.

### 14.4. Khi nào cần node-level incident response?

Nếu có evidence một privileged container hoặc runtime socket đã bị lạm dụng, blast radius có thể gồm host filesystem, kubelet identity, runtime, volumes và Pods khác trên cùng node. Phối hợp IR/SRE/platform để xem xét cordon/drain/rebuild node, rotate credentials, verify storage/data integrity và kiểm workloads liên quan. **Không tự xóa toàn bộ Pods hoặc node** trước khi IR owner xác định cần preserve evidence và stateful workloads có phương án an toàn.

### 14.5. Rollback không được đưa lại cấu hình nguy hiểm

Một bản release cũ có thể chứa privileged/hostPath vì trước đây “chạy được”. Khi rollback, phải chọn artifact/manifest đã review; không tự revert về version cũ mà bỏ policy. Nếu có emergency exception, giới hạn đúng field/workload/node, ghi owner/approver/expiry và compensating controls, đồng thời theo dõi active alert.

### 14.6. Mẫu incident record

```yaml
# Case record minh họa, không phải incident thực tế.
incident_id: POD-HOST-ACCESS-DEMO-001
trigger: UNAPPROVED_HOST_PRIVILEGE
cluster: NOT_VERIFIED
namespace: NOT_VERIFIED
workload: NOT_VERIFIED
pod_uid: NOT_VERIFIED
container_id: NOT_VERIFIED
node: NOT_VERIFIED
image_digest: NOT_VERIFIED
privileged: UNKNOWN
host_pid_ipc_network: NOT_REVIEWED
hostpath_source_and_mode: NOT_REVIEWED
mount_propagation: NOT_REVIEWED
runtime_socket_exposure: NOT_REVIEWED
admission_policy_revision: NOT_VERIFIED
git_or_controller_owner: NOT_VERIFIED
node_compromise_evidence: UNKNOWN
host_data_integrity: NOT_ASSESSED
credentials_exposure: NOT_ASSESSED
containment: NOT_DECIDED
source_fix: NOT_IMPLEMENTED
runtime_revalidation: NOT_RUN
owner: NOT_ASSIGNED
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
```

UNKNOWN không đồng nghĩa NO COMPROMISE. Nếu audit/telemetry bị mất, ghi rõ coverage gap và confidence; không biến lack of evidence thành PASS.

## 15. Guardrails trong CI/CD và GitOps

### 15.1. Kiểm tra manifest trước khi deploy

Pipeline nên render đúng Helm values/Kustomize overlays, rồi kiểm typed Kubernetes objects:

- Cấm privileged=true trong mọi main/init/ephemeral containers của app namespaces.
- Cấm hostPID/hostIPC/hostNetwork và hostPath trong application Pod templates.
- Cấm mountPropagation Bidirectional và hạn hostPort theo policy.
- Drop capabilities ALL, cho phép add chỉ theo allowlist; require allowPrivilegeEscalation=false.
- Require seccomp RuntimeDefault/Localhost đã được provision, runAsNonRoot và image digest approved.
- Kiểm volume name mapping, runtime socket paths, device mounts và Secret references.
- Kiểm PSA namespace labels, enforce-version, exemptions, VAP bindings và policy owners.
- Kiểm workload identity, ServiceAccount, RBAC/RoleBindings và permissions gián tiếp.

### 15.2. Kiểm cả mọi loại workload và containers

Không chỉ scan Pod YAML độc lập. Một repository có thể tạo PodSpec qua Deployment, StatefulSet, DaemonSet, Job, CronJob, ReplicaSet, ReplicationController, custom operators hoặc Helm hooks. Scan:

1. Container lists: containers, initContainers và ephemeralContainers.
2. Pod-level flags: hostPID, hostIPC, hostNetwork, shareProcessNamespace.
3. Volumes và volumeMounts/volumeDevices; mountPropagation, readOnly, hostPath type/source.
4. SecurityContexts: privileged, capabilities, allowPrivilegeEscalation, seccomp, procMount, runAsNonRoot.
5. Controller scope, namespace labels, PSA exemptions và admission mutation rules.

### 15.3. Static checks không thay server admission

Static scanner có thể bỏ sót defaults, CRD/operator behavior hoặc mutation sau admission. Thực hiện server-side dry-run trên sandbox, kiểm denial reason, rồi xác minh actual PodSpecs/runtime sau deploy. Nếu admission webhook không hỗ trợ dry-run, ghi rõ test không thực hiện; không chuyển sang apply thật trên production để “thử”.

### 15.4. Release gates phải gắn với OCI digest và signer

Một manifest an toàn vẫn có thể chạy image không đáng tin; một image signed vẫn có thể được chạy với privileged/hostPath. Pipeline cần kiểm **image digest/signature/provenance/SBOM/scan** và **runtime configuration** như hai gates riêng. Image tag mutable không đủ để liên kết release với runtime; ghi digest, platform và policy revision.

### 15.5. Reconciliation và field ownership

GitOps controller, operator, HPA/VPA hoặc admission mutator có thể thay đổi effective state. Xác định field owner rõ ràng, không tạo loop giữa controller và autoscaler. Khi một privileged field được phát hiện, sửa source of truth và xác minh rollout; không chỉ patch một Pod live rồi để controller tái tạo cấu hình nguy hiểm.

### 15.6. Mẫu CI result

```yaml
policy_id: application-pod-host-access-v1
source_commit: NOT_VERIFIED
rendered_manifest_digest: NOT_VERIFIED
policy_revision: NOT_VERIFIED
scope:
  namespaces: [payments, analytics]
checks:
  privileged_containers: NOT_RUN
  host_pid_ipc_network: NOT_RUN
  hostpath_volumes: NOT_RUN
  runtime_socket_mounts: NOT_RUN
  bidirectional_mount_propagation: NOT_RUN
  capabilities_allowlist: NOT_RUN
  no_new_privileges: NOT_RUN
  seccomp_lsm: NOT_RUN
  psa_enforce_and_exemptions: NOT_RUN
  image_digest_and_signer: NOT_RUN
  runtime_inventory: NOT_RUN
decision: INCONCLUSIVE
owner: devsecops-platform
evidence_reference: REPLACE_WITH_RESTRICTED_CI_REPORT
```

Không gán PASS khi scanner lỗi, parser không hiểu CRD hoặc một namespace không nằm trong scan scope. Report cần ghi version tool, source files, resource kinds, exceptions và coverage.

## 16. Case study: node telemetry agent và application workload

### 16.1. Bối cảnh

Một nền tảng có cluster dùng chung cho hai nhóm Payments và Analytics. Platform triển khai node telemetry agent bằng DaemonSet để thu thập kernel/process events; agent cần hostPID và một số host mounts được giới hạn. Ứng dụng invoice API chỉ cần HTTP, ConfigMap, Secret và PVC. Hai workload cùng chạy trên Linux worker nodes.

| Thành phần | Nhu cầu thật | Quyết định thiết kế |
| --- | --- | --- |
| Node telemetry agent | Thu process/kernel telemetry trên từng node | Ngoại lệ hạ tầng có owner, exact image digest, node scope, minimal host access |
| Invoice API | Nhận request, đọc config, ghi dữ liệu | Không privileged, không host namespaces, không hostPath |
| Analytics worker | Consume event qua API/queue | Không host access; giao tiếp bằng Service/mTLS và scoped identity |
| CI runner | Build untrusted pull request | Isolated builder/sandbox; không dùng node agent namespace, không có signer key |

### 16.2. Vì sao không cho invoice API dùng chung ngoại lệ?

Node agent cần host process telemetry; invoice API không có yêu cầu đó. Nếu đặt hai workload trong cùng namespace và cho developer sửa cả DaemonSet/Pod policy, họ có thể vô tình hoặc cố ý tái sử dụng exception. Vì vậy platform tách namespace, RBAC, release identities và admission scopes; chỉ platform controller quản lý agent. Application namespace enforce Restricted và policy bổ sung cấm hostPath/host namespaces.

### 16.3. Hồ sơ exception giả lập

§§§yaml
# Exception contract, không phải Kubernetes object.
exception_id: NODE-TELEMETRY-AGENT-001
owner: platform-security
namespace: platform-node-agents
controller: daemonset/node-telemetry
image_subject: registry.example.invalid/platform/node-telemetry@sha256:REPLACE_WITH_DIGEST
signer_policy: PLATFORM_RELEASE_SIGNER
node_pool: linux-workers-approved
required_access:
  host_pid: true
  host_ipc: false
  host_network: false
  host_paths:
    - source: /var/log/approved-agent-scope
      read_only: true
  privileged: false
  capabilities:
    add: [BPF]
    drop: [ALL]
  mount_propagation: None
alternatives_reviewed:
  - kubelet_metrics
  - cgroup_metrics
  - eBPF_agent_without_host_pid
compensating_controls:
  - dedicated_service_account
  - node_pool_selector_protected
  - signed_image_and_digest_pin
  - restricted_egress
  - runtime_alerting
approver: NOT_ASSIGNED
expires_at: REPLACE_WITH_APPROVED_EXPIRY
verification: NOT_RUN
§§§

Các values ở đây chỉ là **giả định minh họa**; capability BPF có thể không được hỗ trợ/cho phép theo kernel, runtime hoặc Kubernetes version. Kubernetes Pod securityContext thường ghi capability name không có tiền tố CAP_, vì vậy ví dụ dùng BPF. Đặc biệt, PSS Restricted chỉ cho phép add lại NET_BIND_SERVICE sau khi drop ALL; BPF sẽ không đạt profile này. Nếu agent thực sự cần BPF, phải đặt nó trong trust tier/namespace hạ tầng với admission exception riêng được duyệt, hoặc dùng một cơ chế policy tương đương có scope chặt; tuyệt đối không nới application namespace. Việc khai một capability trong exception không chứng minh node đã enforce đúng. Nếu agent cần privileged thật sự do implementation, phải ghi đúng capability/host device/mount và nâng risk tier; không tự thay privileged=false trong hồ sơ để làm báo cáo đẹp.

### 16.4. Câu hỏi review exception

1. Có thể lấy dữ liệu qua kubelet/cAdvisor/CRI metrics thay vì hostPID không?
2. Có thể mount đúng một directory read-only thay vì cả host root/log tree không?
3. Image có immutable digest và signer identity đúng không?
4. DaemonSet có chạy trên đúng node pool và chỉ node pool đó không?
5. Tenant developer có thể sửa image, command, ServiceAccount hoặc tolerations của agent không?
6. Network egress của agent có thể tới đâu? Nó có credentials gọi API/cloud nào?
7. Host access có được phát hiện qua runtime monitoring và audit logs không?
8. Exception có expiry, rollback, emergency owner và revalidation trigger không?

### 16.5. Quyết định với application workloads

Invoice API và Analytics worker không có lý do cần privileged, hostPID, hostIPC, hostNetwork hoặc hostPath. Các nhu cầu config, secret, temp files và persistence được đáp ứng bằng ConfigMap, Secret/projected volume, emptyDir và PVC/CSI. Network access được cấp bằng Service, NetworkPolicy và application authorization. Nếu workload cần debug, dùng logs/metrics/tracing hoặc break-glass process có audit thay vì gắn host namespace vào Pod.

### 16.6. Kết luận case study

**Một ngoại lệ hạ tầng không được lan sang application workloads.** Phân tách bằng namespace/RBAC/admission, release identities và node scope; xác minh ngoại lệ theo PodSpec và runtime evidence. Nếu node agent bị compromise, xử lý như high-trust platform incident vì ảnh hưởng có thể vượt một Pod.

## 17. Ngộ nhận thường gặp

| Nhận định chưa chính xác | Giới hạn thực tế | Cách đánh giá đúng |
| --- | --- | --- |
| “Container là một máy ảo độc lập.” | Container thông thường dùng chung kernel host | Đánh giá kernel, runtime, namespaces, cgroups, LSM và node placement |
| “Kubernetes Namespace là Linux namespace.” | Một cái là API scope, một cái là kernel isolation | Phân biệt metadata.namespace với hostPID/hostNetwork và runtime namespaces |
| “privileged chỉ thêm một capability.” | Nó có thể mở rộng capabilities/devices và làm suy yếu một số hạn chế runtime | Deny privileged cho application workloads |
| “allowPrivilegeEscalation=false làm privileged container an toàn.” | Privileged containers luôn có privilege escalation theo semantics Kubernetes | Không cho privileged; drop capabilities và dùng non-root |
| “runAsNonRoot bảo vệ được khi mount runtime socket.” | Socket permissions/API authority độc lập với UID của process | Không cấp Docker/containerd/CRI sockets cho app |
| “hostPID chỉ để xem ps.” | Có thể lộ process metadata và mở rộng bề mặt process interaction | Dùng logs/metrics/CRI/eBPF platform agent |
| “hostIPC cần thiết để share memory giữa hai containers.” | Containers trong cùng Pod có thể dùng IPC scope chung của Pod | Không cần hostIPC để share IPC trong một Pod |
| “hostNetwork chỉ là port mapping.” | Pod dùng network namespace của node | Dùng Service/Ingress/Gateway/CNI policy |
| “NetworkPolicy luôn áp dụng giống nhau cho hostNetwork Pods.” | Hành vi phụ thuộc CNI/host policies | Cấm hostNetwork cho app; test node-level controls cho agent |
| “hostPath read-only không có rủi ro.” | Vẫn đọc được dữ liệu nếu permissions cho phép; socket API vẫn có thể hoạt động | Cấm hostPath trong app namespaces, dùng volume alternatives |
| “Mount socket read-only chỉ cho đọc.” | Read-only mount không lọc API methods của UNIX socket | Không mount runtime control sockets |
| “hostPath DirectoryOrCreate chỉ kiểm tra path.” | Kubelet có thể tạo directory trên host | Tránh OrCreate trong app workloads |
| “hostPath type=Socket bảo đảm socket an toàn.” | Chỉ kiểm loại path, không kiểm server identity/authorization | Review socket owner/ACL/protocol; ưu tiên không mount |
| “hostPath được ResourceQuota giới hạn giống PVC.” | Nó trỏ node filesystem; quota PVC không quản lý dung lượng đó | Dùng PVC/CSI hoặc scoped platform agent |
| “Một Pod không có hostPath thì chắc không có host access.” | Privileged, host namespaces, device APIs, cloud/remote credentials vẫn có thể mở authority | Kiểm tổng thể PodSpec, runtime, identity và node |
| “PSS Restricted là toàn bộ container security.” | PSS chỉ kiểm Pod configuration theo scope/version | Kết hợp image signing, secrets, network, storage, RBAC, runtime monitoring |
| “PSA warn/audit cũng chặn.” | Chỉ enforce mới từ chối request theo mức chọn | Kiểm labels/modes/version/exemptions |
| “Bật PSA mới tự xóa Pod vi phạm đang chạy.” | Existing Pods không tự bị xóa bởi label update | Inventory và rollout/remediation có kiểm soát |
| “Deployment bị PSA chặn ngay lúc tạo.” | Pod admission có thể chặn Pod do controller tạo sau đó | CI scan templates và xem ReplicaSet/Job events |
| “Namespace riêng bảo vệ node agent khỏi developer.” | RBAC có thể vẫn cho developer sửa DaemonSet/SA/image | Protect controller, identity, node selectors và exception |
| “DaemonSet luôn được phép privileged.” | DaemonSet là workload controller, không phải trust exemption | Kiểm từng Pod template và owner/approval |
| “hostPort tương đương hostNetwork.” | Hai cấu hình khác nhau, nhưng hostPort vẫn mở cổng node | Hạn hostPort theo PSS/policy và review firewall |
| “shareProcessNamespace=true đồng nghĩa hostPID.” | Nó chia sẻ PID namespace giữa containers trong Pod | Phân biệt Pod-level process sharing với host PID namespace |
| “Không thấy hostPath trong Deployment nghĩa mọi Pod sạch.” | Init/sidecar/ephemeral Pods và mutating webhook có thể khác | Kiểm mọi container, effective PodSpec và runtime inventory |
| “Static scanner thấy YAML sạch là đủ.” | Admission mutation/defaults và live Pod có thể khác | Static + admission + runtime evidence |
| “Một finding hostPath chắc chắn là compromise.” | Có thể là exception hạ tầng hợp lệ hoặc cấu hình rủi ro chưa bị lạm dụng | Phân loại exposure, unauthorized use và confirmed compromise |
| “Không có alert nghĩa node không bị ảnh hưởng.” | Collector có thể lỗi hoặc thiếu coverage | Theo dõi health/coverage, ghi INCONCLUSIVE khi mất evidence |
| “Xóa Pod là đã khắc phục host compromise.” | Node/credentials/data có thể đã bị ảnh hưởng | IR node-level, credential rotation, rebuild nếu cần |
| “Image signed thì có thể chạy privileged.” | Image trust không thay runtime policy | Kiểm image provenance và Pod security độc lập |
| “Node agent cần quyền cao thì mọi Pod cùng namespace được exempt.” | Exception rộng có thể mở bypass cho tenant apps | Tách namespace/trust tier, exact controller and image scope |

## 18. Checklist bảo vệ Pod khỏi privileged, host namespaces và hostPath

### 18.1. Thiết kế và policy

- [ ] Application workloads mặc định không được privileged.
- [ ] hostPID, hostIPC và hostNetwork bị từ chối trong application namespaces.
- [ ] hostPath bị từ chối cho app Pods; mọi exception hạ tầng có owner/scope/expiry.
- [ ] Runtime sockets, kubelet paths, host root, sensitive node directories và devices không được mount vào app Pods.
- [ ] mountPropagation Bidirectional bị cấm cho application workloads.
- [ ] PSS Restricted hoặc baseline phù hợp được enforce; version được pin và exemptions được review.
- [ ] Namespace labels dùng cho PSA/admission được bảo vệ bằng RBAC/admission.
- [ ] VAP/Kyverno/Gatekeeper policies có tests cho containers, init containers và ephemeral containers/subresources.
- [ ] Admission policy failure behavior/HA được kiểm soát, không fail-open vô tình.

### 18.2. Pod hardening và runtime

- [ ] Process chạy non-root với UID/GID cụ thể nếu image hỗ trợ.
- [ ] Privilege escalation bị tắt; không dùng nó để bù cho privileged container.
- [ ] Capabilities drop ALL; chỉ add capability hẹp có use case và approval.
- [ ] Seccomp RuntimeDefault/Localhost và AppArmor/SELinux được enforce đúng trên nodes khi hỗ trợ.
- [ ] Root filesystem read-only; writable directories được cấp bằng emptyDir/PVC/volume phù hợp.
- [ ] Image được pin bằng OCI digest và kiểm signer/provenance/SBOM/vulnerability status.
- [ ] Main/init/sidecar/ephemeral containers đều được kiểm securityContext.
- [ ] Runtime inventory nối Pod UID/containerID/imageID/node/time; evidence stale bị invalidated.

### 18.3. Volume và host access

- [ ] Mỗi volume name được join với tất cả volumeMounts/volumeDevices.
- [ ] HostPath source/type/path/permissions/mode/mountPropagation được kiểm; path nhạy cảm được redact trong reports.
- [ ] readOnly được hiểu là hạn ghi qua mount, không phải chặn đọc hoặc lọc socket API.
- [ ] Không mount toàn bộ host root, kubelet config/state, runtime directories, home/root, host credentials hoặc devices cho app.
- [ ] Dữ liệu tạm dùng emptyDir có sizeLimit phù hợp; persistent data dùng PVC/CSI đã được review.
- [ ] ResourceQuota/ephemeral storage không được xem là quota chắc chắn cho mọi hostPath path.
- [ ] Node agents chỉ mount đúng host path cần thiết, read-only nếu có thể, và có controls bù trừ.

### 18.4. RBAC, exceptions và vận hành

- [ ] Chỉ platform owners có quyền sửa PSA labels/exemptions, VAP bindings, admission webhooks và node agent controllers.
- [ ] Developer/CI không có quyền thay image/SA/PodSpec của node agents ngoài quy trình approved.
- [ ] DaemonSet node agents có node selector/tolerations, image digest, ServiceAccount, RBAC, egress và owner rõ.
- [ ] Exception có exact fields/capabilities/paths/devices, approver, expiry, monitoring và rollback.
- [ ] CI/GitOps scan rendered manifests và kiểm server-side dry-run trên sandbox.
- [ ] Alert khi privileged/host namespace/hostPath xuất hiện, policy labels đổi hoặc collector/node runtime thay.
- [ ] Incident response phân biệt misconfiguration, exposure, unauthorized use và confirmed host compromise.
- [ ] Sau remediation, kiểm source template, admitted PodSpec, running Pod/container identity và node evidence.

## 19. Tài liệu kỹ thuật tham khảo

Các tài liệu sau là nguồn chính thức để đối chiếu behavior theo Kubernetes minor version, container runtime, Linux kernel và platform đang dùng:

1. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): privileged, capabilities, seccomp, no-new-privileges, UID/GID và LSM.
2. [Kubernetes — Volumes: hostPath](https://kubernetes.io/docs/concepts/storage/volumes/#hostpath): hostPath types, permissions, portability và security warnings.
3. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted controls cho host namespaces, hostPath, privileged và capabilities.
4. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn, Namespace labels, policy versions và exemptions.
5. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validations, bindings và validation actions.
6. [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): kernel mechanisms và container security constraints.
7. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): chọn runtime/sandbox và node scheduling.
8. [Kubernetes — Configure a Pod to Use a Volume for Storage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-volume-storage/): volume mounts và Pod storage semantics.
9. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network isolation và CNI implementation dependencies.
10. [Docker — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/): Docker container privileges/capabilities và runtime options.
11. [Docker — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): daemon API access, TLS/SSH và quyền quản trị.
12. [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): PID, mount, network, IPC và user namespaces.
13. [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): phân tách quyền Linux capabilities.
14. [Linux man-pages — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering và seccomp modes.

Luôn đọc tài liệu đúng version và thử nghiệm trên sandbox. API schema, PSS versions, CRI behavior, LSM availability và CNI enforcement có thể khác giữa clusters; không copy một manifest ngoại lệ vào production mà không review.

## Kết luận

**privileged, host namespaces và hostPath là những cách trực tiếp làm rộng quyền của container tới node và kernel.** Privileged có thể mở nhiều capabilities/device interfaces; hostPID/hostIPC/hostNetwork chia sẻ một phần namespace của node; hostPath đưa filesystem hoặc socket của host vào container. Chúng có use cases hạ tầng, nhưng application workloads thông thường không cần những quyền này. Read-only mount, non-root UID hoặc một seccomp profile tốt không làm host socket hay host filesystem trở nên an toàn.

Trong module **DEVSECOPS_CONTAINER_SECURITY**, baseline nên là **deny privileged, deny hostPID/hostIPC/hostNetwork, deny hostPath cho app namespaces, drop capabilities, run non-root, no-new-privileges, seccomp/LSM phù hợp và read-only rootfs**. Thực thi bằng PSS/PSA và policy-as-code; bảo vệ namespace labels/exemptions; dùng ConfigMap, Secret/projected volumes, emptyDir và PVC/CSI thay cho hostPath; dành node access cho agents được kiểm soát bằng exact image identity, ServiceAccount, node scope, audit và expiry.

Kiểm chứng phải đi qua **source template → admission result → PodSpec đã lưu → runtime/container identity → node evidence**. Server-side dry-run có thể chứng minh admission từ chối một fixture, nhưng không chứng minh kernel runtime đã enforce mọi điều kiện; inventory API có thể phát hiện hostPath, nhưng không chứng minh mọi node sạch nếu thiếu coverage. Khi phát hiện violation, sửa cả source và runtime, đánh giá exposure/node integrity, rotate credentials nếu cần và chỉ đóng finding sau khi evidence mới đạt. **Không tạo Pod privileged hoặc mount host runtime socket để kiểm thử trên cluster dùng chung.**

