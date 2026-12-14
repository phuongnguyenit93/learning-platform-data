# Kiểm chứng syscall, thiết bị và khả năng quan sát trong sandbox

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Cách ly nâng cao  
> **Trọng tâm:** Kiểm chứng **ranh giới syscall**, **quyền truy cập thiết bị** và **mức độ quan sát thực tế** của workload chạy dưới container runtime thông thường hoặc sandbox runtime (ví dụ gVisor/Kata), từ cấu hình Pod đến hành vi và bằng chứng trên host/guest.

## 1. Mục tiêu học tập và tình huống mở đầu

Sau bài học, người học có thể:

1. Phân biệt ranh giới cách ly **namespace/cgroup/seccomp/LSM của Linux host** với **user-space kernel** và **VM-backed sandbox**.
2. Theo dõi vòng đời một lệnh gọi hệ thống (*syscall*) như `openat`, `read`, `write`, `getpid`, `uname`, `futex` từ tiến trình ứng dụng qua runtime và ranh giới sandbox.
3. Giải thích chính xác ý nghĩa và giới hạn của `seccompProfile: RuntimeDefault`, `Seccomp: 2` trong `/proc/self/status`, lỗi `EPERM`/`ENOSYS` và các công cụ như `strace`, eBPF, auditd.
4. Phân biệt **thiết bị được nhìn thấy trong `/dev`**, **thiết bị mở được**, **thiết bị thực sự được chuyển tiếp/passthrough** và **thiết bị mà workload có thể điều khiển với quyền nguy hiểm**.
5. Xem xét rủi ro của `/dev/kvm`, `/dev/fuse`, GPU/device plugin/CDI, thiết bị network, hostPath và container runtime sockets mà không thử tương tác gây hại trên node thật.
6. Kiểm tra một Pod có thực sự dùng sandbox runtime mong muốn bằng chuỗi chứng cứ **RuntimeClass → handler trên node → Pod runtime → kết quả isolation/observability**, không kết luận chỉ từ YAML.
7. Thiết kế các bài test an toàn: syscall **lành tính**, liệt kê mount/device chỉ đọc, kiểm admission bằng dry-run, so sánh dữ liệu quan sát từ bên trong Pod và bên ngoài node.
8. Đánh giá *blind spots* của host eBPF/EDR, guest-level telemetry và log khi workload ở sandbox; thiết kế pipeline giám sát không tuyên bố mức bao phủ chưa được kiểm thử.
9. Xây tiêu chí PASS/FAIL, ma trận bằng chứng, checklist rollout và quy trình ứng phó sự cố cho workload cần cách ly nâng cao.

**Tình huống:** một nhóm chuyển dịch vụ xử lý tài liệu không tin cậy sang `RuntimeClass` của sandbox. Họ thấy Pod `Running`, bên trong chạy được `uname -a`, một agent host eBPF không ghi lại tên tiến trình của ứng dụng, và `/dev/null` vẫn xuất hiện. Có ba kết luận vội vàng: “sandbox không có tác dụng vì syscall vẫn chạy”, “host agent không phát hiện gì nghĩa tiến trình an toàn”, và “có `/dev` nghĩa có thể điều khiển thiết bị host”. Cả ba đều không đủ căn cứ.

Trong Kubernetes, syscall có thể được **runtime user-space xử lý/giả lập**, được **guest kernel của VM xử lý**, hoặc thực hiện trên **kernel host với bộ lọc**. Thiết bị có thể là node ảo, file thiết bị hạn quyền hoặc thiết bị được cấp riêng qua integration. Cảm biến host có thể thấy VMM hoặc runtime proxy thay vì toàn bộ syscall ứng dụng. Cần **đo từ đúng vị trí, với test đối chứng, và kết luận trong phạm vi bằng chứng**.

Bài này thuộc chương *Cách ly nâng cao* của `DEVSECOPS_CONTAINER_SECURITY`, kết nối các lớp image trust, Pod hardening, seccomp, Linux privilege, RuntimeClass, device isolation, node security, telemetry và incident response.

## 2. Mô hình đe dọa: ta đang ngăn ai truy cập lớp nào?

### 2.1. Ba tài sản cần bảo vệ

| Tài sản | Ví dụ | Điều cần giảm |
|---|---|---|
| **Kernel và thiết bị host** | kernel interfaces, block/network devices, runtime daemon, host filesystem | Syscall/IOCTL nguy hiểm, device escape, runtime socket misuse |
| **Workload khác và dữ liệu đa tenant** | Pod của nhóm khác, volumes, IAM tokens, node credentials | Cross-Pod tampering, lateral movement, credential theft |
| **Tính đúng đắn và khả năng quan sát** | log, syscall telemetry, alert, forensic evidence | Blind spots, sai gán tên process, audit gaps, mất dữ liệu chứng cứ |

### 2.2. Đối tượng và giả định ban đầu

- **Ứng dụng bị lỗi hoặc input không tin cậy:** có thể kiểm soát request hoặc file xử lý, có thể dẫn tới code execution trong container.
- **Container process đã bị chiếm quyền:** có thể gọi syscall, mở file/thiết bị hiện được cấp, dùng IAM/network trong phạm vi process.
- **Container runtime hoặc sandbox bị lỗi:** một lỗi ở layer này có thể ảnh hưởng host/node/guest; isolation chỉ là biện pháp giảm phạm vi tấn công, không phải bảo đảm không có CVE.
- **Người có quyền thay Pod/RuntimeClass/node:** nếu đã có cluster-admin hoặc host-root, họ có thể thay đổi/bỏ qua nhiều lớp enforcement; cần RBAC và audit riêng.
- **Cảm biến/agent giám sát:** chỉ nhìn thấy phần mà hook/namespace/guest integration cho phép; absence of logs không chứng minh không có syscall.

**Giới hạn kiểm thử:** bài lab không thực hiện container escape, không gọi IOCTL nguy hiểm, không truy cập raw block device, không mở runtime socket, không thử khai thác kernel, không sử dụng privileged Pod. Mọi test có thể tự xác minh qua lệnh read-only hoặc workload vô hại trong môi trường lab riêng.

## 3. Ba kiểu ranh giới cách ly cần phân biệt

### 3.1. Container runtime thông thường (Linux host kernel)

```mermaid
flowchart TD
  A["Ứng dụng trong container"] --> B["glibc / musl / Go runtime"]
  B --> C["Linux syscall vào kernel host"]
  C --> D["seccomp filter / LSM / namespaces / cgroups"]
  D --> E["Host kernel + devices / filesystems"]
  E --> F["Host audit/eBPF nếu hooks áp đúng"]
```

Ví dụ thường gặp: OCI runtime như `runc` hoặc `crun` (qua `containerd`/`CRI-O`) tạo Linux containers sử dụng **cùng kernel host**. Namespace, capabilities, seccomp, LSM và cgroups hạn chế truy cập. Điều này không có nghĩa runc tự là một *guest kernel* khác.

### 3.2. User-space kernel / syscall interception sandbox

```mermaid
flowchart TD
  APP["Ứng dụng trong sandbox"] --> INT["Cơ chế intercept syscall"]
  INT --> SENTRY["User-space kernel / Sentry xử lý syscall"]
  SENTRY --> GOFER["Runtime helper / filesystem-network integration"]
  GOFER --> HOST["Host kernel với quyền được giới hạn"]
  HOST --> HOBS["Host eBPF nhìn syscall của runtime/helper"]
  SENTRY --> SOBS["Sandbox-native tracing nếu runtime hỗ trợ"]
```

**gVisor** là ví dụ tiêu biểu: nhiều Linux syscalls của ứng dụng được **Sentry** thực thi trong user space, qua cơ chế syscall interception tùy platform/version và sự hỗ trợ trên host; một số operations nhờ helper tương tác host. Vì vậy một syscall “thành công” ở ứng dụng **không nhất thiết là cùng syscall đó đã đi vào kernel host từ process của ứng dụng**. Kết quả có thể được xử lý/giả lập ở lớp sandbox, hoặc chuyển thành hoạt động host khác.

**Không khái quát mọi phiên bản gVisor đều dùng đúng một cơ chế:** cách intercept, backend networking/filesystem và tính năng trace thay đổi theo platform, cấu hình/runtime version.

### 3.3. VM-backed sandbox (guest kernel)

```mermaid
flowchart TD
  APP["Ứng dụng / process trong guest"] --> GK["Guest kernel xử lý syscall"]
  GK --> VDEV["Virtio / virtual devices"]
  VDEV --> VMM["VMM / hypervisor boundary"]
  VMM --> HK["Host kernel + device backend"]
  GK --> GOBS["Guest telemetry (nếu được triển khai)"]
  HK --> HOBS["Host telemetry nhìn VMM / backends"]
```

**Kata Containers** là ví dụ kiến trúc runtime sử dụng **máy ảo nhẹ** để cách ly Pod/workload với host kernel. Syscall từ ứng dụng thường đi vào **guest kernel** trước; host quan sát các hoạt động của VMM, backend và những đường passthrough, chứ không tự thấy từng syscall guest dưới đúng process name.

Một số sandbox/VM tích hợp thiết bị, networking và filesystem qua các đường riêng (virtio, passthrough, vhost, CSI, shared filesystems...), tùy runtime/hypervisor. **VM-backed không đồng nghĩa không bao giờ truy cập tài nguyên host**: integration được cấp vẫn là bề mặt tấn công.

### 3.4. Bảng phân loại nhanh

| Thuộc tính | Container host-kernel | User-space kernel sandbox | VM-backed sandbox |
|---|---|---|---|
| Kernel xử lý syscall ứng dụng | Kernel host (bị lọc/hạn quyền) | Nhiều syscall ở user-space kernel; host chỉ xử lý phần hỗ trợ | Guest kernel; host xử lý VMM/device backend |
| Host `strace` process app | Có thể nếu đủ quyền/namespace/LSM | Không mặc nhiên tương đương syscall logic của app | Host `strace` VMM không thay guest syscall tracing |
| Host eBPF | Có thể quan sát host syscall events | Có thể thấy runtime/helper hơn là syscall app | Thường thấy VMM/host, không tự giải mã guest syscalls |
| Guest/sandbox tracing | Host runtime tools | Runtime-native tracing khi có hỗ trợ | Guest agent/tracing khi có hỗ trợ |
| `/proc` trong workload | Có thể là procfs namespaced | Có thể ảo hóa/giả lập theo runtime | Procfs của guest |
| Thiết bị `/dev` | Device nodes được runtime cung cấp/hạn quyền | Device nodes có thể emulated/filtered | Guest virtual devices, passthrough theo cấu hình |
| Chi phí/tương thích | Thường thấp/đủ syscall support theo host | Phụ thuộc syscall coverage và implementation | Chi phí memory/boot/virtualization, compatibility theo guest |
| Kernel/engine cần cập nhật | Host kernel/CRI/OCI runtime | Host kernel + sandbox runtime/helpers | Guest kernel + VMM/hypervisor + host/kernel |

**Cảnh báo:** đây là so sánh mô hình, không phải cam kết performance hay security tuyệt đối. Ví dụ một host-side detector vẫn có thể có integration chuyên biệt với sandbox; một container host-kernel vẫn có thể bị chặn tracing bởi seccomp/LSM/RBAC. **Phải ghi nhận phiên bản/config thực**, không dựa vào tên RuntimeClass.

## 4. Syscall là gì, và tại sao syscall test phải có đối chứng?

### 4.1. Từ API thư viện đến kernel operation

Ứng dụng có thể gọi `os.getpid()`, `uname()` hoặc `open()` qua ngôn ngữ/runtime, nhưng thư viện có thể:

- Gọi trực tiếp syscall (ví dụ `getpid` trong nhiều môi trường).
- Dùng cơ chế người dùng như **vDSO** cho một số thao tác thời gian.
- Cache kết quả hoặc dùng lệnh/hàm khác.
- Bị sandbox runtime xử lý trước host kernel.
- Gọi nhiều syscalls bên dưới cho một API cao cấp.

Vì vậy “một lệnh không xuất hiện trong `strace`” có thể do library optimization, filter tracer, runtime architecture hoặc thiếu quyền quan sát — **không phải tự động được sandbox chặn**.

### 4.2. Những syscall lành tính phù hợp để học

| Hành vi thử | Syscall liên quan (có thể thay đổi theo libc/kernel) | Mục tiêu |
|---|---|---|
| Lấy PID của process | `getpid` | Phân biệt PID namespace và việc syscall có kết quả |
| Đọc tên kernel | `uname` | Xem giá trị kernel được trình bày với process |
| Đọc file vô hại | `openat/read/close` | Kiểm khả năng truy cập filesystem được cấp |
| Ghi vào stdout | `write` | Kiểm logging đơn giản |
| Đọc thời gian | `clock_gettime` hoặc vDSO | Hiểu vì sao không phải mọi API gọi syscall host |
| Chờ luồng | `futex` | Tìm hiểu runtime threading, tránh phân tích sai khi không thấy event |
| Sinh số ngẫu nhiên | `getrandom` hoặc thư viện | Quan sát API ngẫu nhiên được runtime hỗ trợ |

**Không dùng** `mount`, `setns`, `bpf`, raw socket, device IOCTL, kernel module loading hoặc thao tác namespace đặc quyền làm test trên production chỉ để “xem sandbox chặn không”. Những operations này liên quan permission/host attack surface, cần lab chuyên biệt và phê duyệt nếu đánh giá sâu.

### 4.3. Kết quả trả về không luôn chỉ ra nguyên nhân

| Kết quả | Có thể chỉ ra | Không đủ chứng minh |
|---|---|---|
| Thành công | API/syscall được phép trong abstraction hiện tại | Nó đã vào host kernel theo đường kỳ vọng |
| `EPERM` | Thiếu capability, seccomp errno, LSM, runtime policy | Chắc chắn bị seccomp chặn |
| `EACCES` | DAC/ACL, LSM, path permission | Chắc chắn sandbox runtime không hỗ trợ syscall |
| `ENOSYS` | Chưa được triển khai/không hỗ trợ hoặc policy trả mã này | Chắc chắn kernel host quá cũ |
| `EINVAL` | Tham số/tùy chọn không hỗ trợ hoặc sai | Có lỗ hổng bảo mật |
| Timeout/hang | Scheduler, IO, network, interception overhead | Chắc chắn sandbox bị escape |

Một syscall được sandbox user-space kernel **giả lập thành công** vẫn phù hợp với sandbox isolation. Một syscall trả `EPERM` có thể bị chặn ở **nhiều lớp**; cần evidence từ policy/runtime logs để attribution.

## 5. Seccomp, LSM và khả năng kiểm chứng enforcement

### 5.1. Seccomp trong Kubernetes

```yaml
securityContext:
  runAsNonRoot: true
  seccompProfile:
    type: RuntimeDefault
```

Đây là **Pod-level securityContext fragment** hợp lệ cho `runAsNonRoot` và `seccompProfile`. Container có thể khai báo seccomp riêng theo các ràng buộc API. Với production, nên cân nhắc kết hợp:

```yaml
# Đoạn trong container.securityContext:
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: ["ALL"]
```

**Chính xác về giới hạn:**

- `RuntimeDefault` yêu cầu profile mặc định do container runtime cung cấp; **không có một danh sách syscall cố định áp dụng mọi runtime/version**.
- `Localhost` profile tham chiếu profile trên node do Platform phân phối, không phải một ConfigMap tự có hiệu lực chỉ vì được mount.
- `Unconfined` tắt ràng buộc seccomp ở lớp đó và thường không phù hợp workload không tin cậy; không dùng để sửa lỗi tương thích mà không risk review.
- `seccomp` giảm syscall surface; không quyết định hiệu lực của **NetworkPolicy**, RBAC, PVC encryption hoặc tất cả thiết bị.
- Trong sandbox runtime, seccomp ở lớp guest/user-space kernel và các filter host/runtime có thể khác nhau; xem tài liệu implementation và evidence riêng.

### 5.2. Đọc `/proc/self/status` đúng cách

Trong môi trường Linux hỗ trợ:

```bash
grep -E '^(Name|Pid|PPid|NSpid|Uid|Gid|CapEff|NoNewPrivs|Seccomp|Seccomp_filters):' \
  /proc/self/status
```

Một số giá trị gợi ý:

- `Seccomp: 0` — process hiện tại không có seccomp filter trong góc nhìn kernel/procfs **đang trình bày**.
- `Seccomp: 2` — process ở chế độ filter; **không nói rõ profile chứa rules nào**.
- `Seccomp_filters` — số filter theo góc nhìn procfs/kernel, nếu field hỗ trợ.
- `NoNewPrivs: 1` — cờ no-new-privileges có hiệu lực cho process đó.
- `CapEff` — bitmap Linux capabilities hiệu lực, cần giải mã theo kernel/capability set.
- `NSpid` — có thể hỗ trợ hiểu PID namespace; không tự chứng minh VM/guest isolation.

**Cực kỳ quan trọng:** gVisor/sandbox runtime có thể **trình bày procfs ảo hóa**; VM-backed runtime trình bày procfs của **guest kernel**. Do đó đọc `Seccomp: 2` *bên trong* không nhất thiết phản ánh **host kernel seccomp filter cho sandbox runtime process**. Cần phân biệt **nguồn quan sát** và đối chiếu với runtime logs/config hoặc node evidence do Platform cung cấp.

### 5.3. Seccomp không thay LSM và Linux capabilities

| Cơ chế | Loại rào cản | Điểm phải kiểm |
|---|---|---|
| Seccomp | Lọc/định tuyến syscall theo profile | Syscall/action, kernel support, runtime config |
| AppArmor/SELinux | Mandatory Access Control với process/file/network theo profile | Host policy/profile state, namespaces, audit denies |
| Linux capabilities | Quyền đặc quyền được chia nhỏ | CapEff/CapBnd và container securityContext |
| `allowPrivilegeEscalation: false` | Hạn tăng đặc quyền thông qua no-new-privileges theo ngữ nghĩa runtime | `NoNewPrivs`, compatibility với app |
| Namespace | Tách PID/mount/net/user/IPC/UTS... | Những namespace thực tồn tại, host* exceptions |
| Cgroup | Giới hạn/đo CPU/memory/IO và một số thiết bị tùy cơ chế | Effective constraints, node pressure, runtime support |
| Sandbox user-space kernel/VM | Thêm lớp ranh giới syscall/kernel | Handler thực, guest/user-space kernel implementation |

**Một Pod khai `runAsNonRoot` không tự chứng minh nó không thể mở một thiết bị được cấp**, và một syscall bị seccomp lọc không bảo đảm host path không bị đọc qua volume mount khác.

## 6. RuntimeClass: yêu cầu sandbox, chưa phải bằng chứng chạy sandbox

### 6.1. RuntimeClass liên kết Pod và runtime handler

Kubernetes cho phép đặt:

```yaml
spec:
  runtimeClassName: sandbox-lab
```

Tên `sandbox-lab` **chỉ là ví dụ**, không phải handler chuẩn. Cluster admin phải có `RuntimeClass` object tên đó và cấu hình **CRI handler tương ứng trên nodes** (ví dụ do installation gVisor/Kata quản lý). RuntimeClass có thể chứa `handler`, `scheduling` và `overhead`; workload phải tương thích node/Kubernetes/runtime.

### 6.2. Kiểm tra read-only

```bash
# Phải có quyền RBAC đọc RuntimeClass/node. Không sửa cluster.
kubectl get runtimeclass
kubectl get runtimeclass sandbox-lab -o yaml
kubectl get nodes \
  -o custom-columns='NAME:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion'
```

**Không suy từ `nodeInfo.containerRuntimeVersion` rằng Pod đã dùng handler gVisor/Kata.** Field đó thường báo CRI service chung như containerd/CRI-O, không định danh per-Pod sandbox handler.

### 6.3. Bốn lớp chứng cứ thực thi

1. **API intent:** PodSpec ghi `runtimeClassName: sandbox-lab`.
2. **Kubernetes object:** RuntimeClass object tồn tại và có `handler` đúng policy/platform mapping.
3. **Node runtime reality:** kubelet/CRI node mục tiêu có handler được triển khai; inspect runtime/process/VM/Sentry theo công cụ được Platform cấp quyền.
4. **Behavioral tests:** Pod chạy, các syscall lành tính, /dev, mount, network, log, metrics và giới hạn tài nguyên hoạt động theo threat model.

Chỉ có bước 1+2 chưa chứng minh handler được thực thi: Pod có thể Pending/FailedCreate vì handler không tồn tại ở node, CSI/CNI thiếu tương thích hoặc image không được runtime hỗ trợ.

### 6.4. Đặc trưng vận hành khác container mặc định

- **Sandbox overhead** có thể làm tăng yêu cầu CPU/memory/boot latency; Platform nên cấu hình RuntimeClass overhead nếu triển khai hỗ trợ và đo bằng workload thật.
- **Scheduling/taints/affinity:** không đảm bảo mọi node đều có handler; đưa Pod vào đúng node pool.
- **Guest/kernel differences:** `uname` có thể trình bày kernel guest hoặc một abstraction; không dùng tên kernel làm chứng cứ duy nhất.
- **Storage/network integration:** CSI, CNI, syscalls đặc thù, eBPF hoặc privileged devices có thể không hoạt động giống runc; cần compatibility matrix.
- **Observability:** host sensor có thể thiếu visibility guest hoặc thấy process khác, cần runtime-native/guest telemetry.

## 7. Thiết bị trong `/dev`: xuất hiện không đồng nghĩa được điều khiển

### 7.1. Ba câu hỏi tách biệt

1. **Name visible?** Đường dẫn như `/dev/null`, `/dev/urandom`, `/dev/kvm` có tồn tại không?
2. **Permission to open?** UID/GID, DAC/ACL, LSM, device cgroup/runtime policy có cho process mở node đó không?
3. **Meaningful host device access?** Node đó là **virtual/emulated device**, device passthrough hay một endpoint thực sự có quyền nhạy cảm? Có IOCTL/API cho phép hành động nguy hiểm không?

Một lệnh `ls -l /dev` chỉ trả lời chủ yếu câu **số 1 và một phần mode metadata**, không chứng minh số 2/3. Không thử `open/ioctl` raw device trên production chỉ để xác nhận “có quyền”.

### 7.2. Phân loại thiết bị thường thấy

| Đường dẫn/nhóm | Vai trò | Cách kiểm an toàn |
|---|---|---|
| `/dev/null` | Sink chuẩn, thường được virtual/container runtime cung cấp | Xem metadata, thử ghi dữ liệu vô hại nếu cần |
| `/dev/zero` | Source byte 0, có thể được ảo hóa | Chỉ kiểm path; không đọc vô hạn gây DoS |
| `/dev/urandom` | Random bytes theo runtime/kernel | Không ghi/đọc khối lớn; không suy entropy host từ path |
| `/dev/shm` | Shared memory (thường tmpfs) | Kiểm mount và quota/permissions; không nhầm raw hardware device |
| `/dev/tty` | Terminal device khi có TTY | Có thể không tồn tại/không mở trong non-interactive Pod |
| `/dev/kvm` | Giao diện KVM virtualization host/guest tùy cấu hình | **Không mở/IOCTL**, chỉ kiểm PodSpec/device mounts với Platform |
| `/dev/fuse` | FUSE filesystem endpoint | Chỉ kiểm path/config; mount FUSE cần đánh giá riêng |
| GPU/accelerator devices | Có thể qua device plugin/CDI/vendor runtime | Xem device requests/allocations và driver policy |
| `/dev/net/tun` | TUN/TAP networking interface | Không cấu hình network/NET_ADMIN trong production để thử |
| Block devices như `/dev/sd*` | Dữ liệu đĩa/host node | **Không bao giờ đọc/ghi raw device trong bài lab** |

Đặc biệt tránh mount `/dev` của host nguyên thư mục vào container, kể cả khi RootFS chỉ đọc. Việc **pass-through một thiết bị** có thể mở rộng bề mặt tấn công kernel/driver/VMM dù app đã có seccomp.

### 7.3. Device cgroup, LSM, privileged và sandbox

- Linux có cơ chế device access mediation qua **cgroups**, cùng permission file/LSM/capabilities; chi tiết khác nhau giữa cgroup v1/v2 và runtime.
- `privileged: true` thường mở rộng rất nhiều device/capability/mount privileges, **không phải chế độ cần dùng để khám phá /dev**.
- Sandbox runtime có thể tạo device nodes ảo cho compatibility; **đừng kết luận thiết bị vật lý host đã được pass-through** chỉ vì thấy major/minor number.
- Hardware passthrough/virtualized device access có thể vượt qua một số abstraction user-space kernel/VM. Cần khảo sát driver, IOMMU/VFIO/mediated device và nền tảng cụ thể nếu workload GPU/network accelerator được cấp.
- Admission ngăn privileged/hostPath thừa, nhưng **device plugin/CDI and runtime handler integration** cũng cần kiểm chứng độc lập.

## 8. Device plugins/CDI và resource requests

### 8.1. Kubernetes device allocation ở lớp nào?

Kubernetes **device plugins** quảng bá resource mở rộng (ví dụ GPU do vendor cung cấp) cho scheduler/kubelet. Một Pod có thể yêu cầu qua `resources.limits`:

```yaml
# Ví dụ fragment, không apply; resource name phụ thuộc plugin thực tế.
resources:
  limits:
    vendor.example/gpu: 1
```

Khi Pod yêu cầu resource, plugin/runtime có thể cấu hình device nodes, mounts, env hoặc container device injection theo cơ chế version/vendor. **CDI (Container Device Interface)** là một tiêu chuẩn mô tả cách runtime inject devices/metadata; việc có CDI không tự chứng minh node đã hạn quyền đúng.

### 8.2. Trước khi cấp thiết bị cho sandbox

- Pod có thật cần thiết bị vật lý hay có thể xử lý CPU/remote service?
- Sandbox runtime đang chọn có hỗ trợ device đó và driver/guest kernel tương thích không?
- Có passthrough sang guest/VM? Hạn chế IOMMU và attack surface là gì?
- Thiết bị chia sẻ với tenant khác hay được cấp dedicated? Có GPU memory isolation và cleanup được bảo đảm ở mức nào?
- IAM, NetworkPolicy, node labels/taints và Pod Security có phù hợp không?
- Sensor có theo dõi device activity/IOCTL trong guest/host đủ không?
- Nếu device allocation thất bại, scheduler/runtime báo trạng thái nào và on-call nào chịu trách nhiệm?

**Không coi request `vendor.example/gpu: 1` là bằng chứng ứng dụng được sandbox cách ly thiết bị một cách tuyệt đối.** Cần vendor/platform security documentation và test thiết bị được cấp trong môi trường lab riêng.

## 9. Khả năng quan sát: một sự kiện, nhiều điểm nhìn

### 9.1. Ma trận coverage

| Vantage point | Nhìn thấy gì? | Blind spot thường gặp | Bằng chứng bổ sung |
|---|---|---|---|
| App logs/traces | Logic nghiệp vụ, request ID, error | Không ghi syscall/IOCTL đầy đủ; có thể bị ứng dụng thao túng | Signed release, host/runtime audit |
| `strace` trong container | Một phần syscall mà tracer được phép attach/capture trong namespace | Sandbox interception, vDSO, ptrace policy, missing binary | Sandbox-native tracing và controlled host evidence |
| `/proc/self/status` trong container | UID/caps/seccomp theo procfs trình bày | Procfs emulated hoặc guest-only; không cho host filters | Node runtime config/process evidence |
| Host eBPF/auditd | Host kernel events của processes thấy được | Guest syscalls/semantic identity; user-space kernel emulation | Guest or sandbox-native telemetry |
| gVisor runtime/Sentry traces | Syscall logic mà runtime instrument được | Host network/CSI/kernel activity ngoài runtime trace | Node/host logging and network storage telemetry |
| Kata guest telemetry | Guest processes/syscalls/guest kernel | Host VMM/device backend; guest agent có thể chưa cài | Host VMM tracing, CNI/CSI logs |
| Kubelet/CRI events | Lifecycle, image pull, sandbox creation, handler errors | Không nhất thiết thấy application syscalls | App/sandbox/node traces |
| CNI/network flow logs | Lưu lượng egress/ingress, policy verdict | Loopback, hostNetwork, encrypted payload, policy blind spots | Guest/app network logs, mock tests |
| CSI/storage audit | Mount/provision, host storage activity | File operations nội bộ guest hoặc app cache | App audit/file integrity tests |
| Cloud IAM audit | Workload/cloud API access | Raw syscall/device access | Pod UID/identity correlation |

**Không có một cảm biến duy nhất bao phủ mọi lớp.** Ví dụ host eBPF có thể quan sát hoạt động của `runsc`, VMM hoặc helper chứ không tự nhìn tên process ứng dụng bên trong guest/sentry; tùy vendor integration, một số sensor vẫn hỗ trợ gán Pod/container metadata. Khi chọn runtime mới, **phải tái kiểm toàn bộ detection coverage**.

### 9.2. “Không thấy syscall” không đồng nghĩa “syscall không xảy ra”

Một lệnh `uname -s` chạy thành công nhưng host eBPF không có event `uname` cho PID app có thể do:

1. Syscall được xử lý/giả lập trong user-space kernel sandbox.
2. Guest kernel xử lý syscall và host chỉ thấy VMM/device backend.
3. Cảm biến host không attach đúng kernel hook, PID namespace hoặc cgroup.
4. Cảm biến bị drop event do load, sampling, lọc, rate limit.
5. Library không gọi syscall như dự đoán.
6. Thời gian/đồng hồ giữa guest-host lệch hoặc event attribution không đúng.

**Kết luận đúng** là “chưa quan sát được từ điểm X dưới điều kiện test Y” cho tới khi có thêm bằng chứng; không ghi “sandbox ngăn hoàn toàn syscall này”.

### 9.3. Dữ kiện giúp liên kết log xuyên lớp

Nên tương quan:

- Cluster, namespace, workload/controller, Pod name và **Pod UID**.
- Container name, runtime container ID, image digest/imageID.
- Node name, RuntimeClass name, handler, sandbox ID/VM ID (nếu platform cung cấp).
- Process ID/namespace PID/guest PID/host process ID **kèm góc nhìn**.
- UTC timestamp, time synchronization và request/test ID duy nhất.
- Syscall name/number, return value/errno và nguồn log.
- Device name/major:minor, source virtual/host, mount type/path nếu an toàn để chia sẻ.
- Sensor location/version, rule/policy version, sampling và event loss metrics.
- Incident ID, owner, test scope, lệnh lành tính thực chạy.

Không in toàn bộ environment/Secret/token; nếu trích strace chứa paths/payload, phải **redact** theo chính sách dữ liệu. Syscall telemetry có thể chứa thông tin nhạy cảm như tên tệp, arguments và endpoint addresses.

## 10. Baseline Pod template: một runtime class chỉ là yêu cầu

Mẫu dưới đây dùng BusyBox chạy non-root, rootfs RO, volume tạm và seccomp RuntimeDefault để làm điểm xuất phát. **Tên RuntimeClass `sandbox-lab` và namespace `sandbox-lab` là placeholder; image BusyBox tag chỉ dùng cho lab được phép**, production cần digest/signature approved. Không apply nếu RuntimeClass handler chưa được Platform xác nhận.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-observe
  namespace: sandbox-lab
  labels:
    app: sandbox-observe
spec:
  runtimeClassName: sandbox-lab
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'PROBE_START\n'
          id
          uname -s || true
          printf 'PID_FROM_SHELL=%s\n' "$$"
          cat /proc/self/status | grep -E '^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):' || true
          ls -l /dev
          printf 'PROBE_DONE\n'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
```

### 10.1. Những gì mẫu này **không** chứng minh

- `runtimeClassName` không tự bảo đảm node có handler và runtime đã tạo sandbox đúng loại.
- `seccompProfile: RuntimeDefault` không công bố danh sách syscall hoặc đảm bảo mọi host-side filter.
- `uname -s` thành công không phủ định syscall interception/guest kernel; kết quả có thể là sandbox/guest abstraction.
- `ls -l /dev` chỉ cho thấy device nodes mà process nhìn thấy, không phải quyền host device access.
- `NoNewPrivs`/`Seccomp` đọc trong Pod có thể là guest/procfs emulation, cần đối chiếu host/RuntimeClass.
- `restartPolicy: Never` và command kết thúc khiến Pod có thể chuyển sang `Succeeded`; không chờ condition Ready một cách máy móc.
- CNI, CSI, IAM, image provenance, host logs và runtime monitoring vẫn phải được nghiệm thu riêng.

### 10.2. Chuẩn nghiệm thu tối thiểu

Trên cluster lab có sandbox handler, người học phải lưu:

1. PodSpec đã được API nhận.
2. RuntimeClass object và config node/handler mà Platform xác nhận.
3. Pod UID/node/imageID, Events và `PROBE_START/PROBE_DONE` logs.
4. Syscall/lệnh test lành tính và kết quả/errno.
5. /dev inventory *và* kết luận đúng về giới hạn của inventory.
6. Điểm nhìn host/sandbox/guest telemetry cùng khoảng thời gian và event attribution.
7. SecurityContext/volume mounts thực và absence of privileged/hostPath.
8. Những điểm **UNKNOWN** còn cần sensor/agent/version support.

## 11. Thực hành A — Preflight an toàn: xác định sandbox runtime được cấp

**Mục tiêu:** không tạo Pod và không thay cluster, chỉ xác minh RuntimeClass/handler đã được khai báo và đội nào chịu trách nhiệm node support. Đây là **bước bắt buộc** trước các bài lab tạo workload.

**Điều kiện:** tài khoản Kubernetes có quyền `get/list runtimeclasses` và, nếu có, quyền `get/list nodes/pods` trên cluster **lab hoặc staging được ủy quyền**. Nếu RBAC không cho, ghi UNKNOWN và yêu cầu Platform cung cấp bằng chứng; **không xin cluster-admin chỉ để thử lệnh**.

### 11.1. Xác định cluster và runtime class

```bash
# Các lệnh chỉ đọc, không thay cluster.
kubectl config current-context

kubectl get runtimeclass \
  -o custom-columns='NAME:.metadata.name,HANDLER:.handler'

kubectl get runtimeclass sandbox-lab -o yaml
```

Kết quả phải bao gồm chính xác tên RuntimeClass mà Pod sẽ yêu cầu; nếu không có `sandbox-lab`, **không tiếp tục bài lab với tên giả**. Dùng RuntimeClass có sẵn và được Platform phê duyệt, hoặc làm các bài offline. Trong một cluster, RuntimeClass object vẫn có thể tồn tại dù một số node không cài handler tương ứng.

### 11.2. Kiểm node runtime và Pod inventory

```bash
kubectl get nodes -o json | jq -r '
  .items[]
  | [
      .metadata.name,
      (.status.nodeInfo.containerRuntimeVersion // "unknown"),
      (.status.nodeInfo.kubeletVersion // "unknown"),
      ([.status.conditions[]?
        | select(.type == "Ready") | .status][0] // "Unknown")
    ]
  | @tsv
'
```

Lệnh này ghi **CRI service/version theo NodeInfo**, không tự liệt kê per-handler availability. Với runtime handler đã cấu hình, Platform cần cung cấp thông tin node pool/runtime config ở vị trí node qua kênh được ủy quyền; bài này không yêu cầu SSH node hoặc đọc file node.

```bash
# Liệt kê Pod nào đang yêu cầu RuntimeClass, không tiết lộ Secrets.
kubectl get pods -A -o json | jq -r '
  .items[]
  | [
      .metadata.namespace,
      .metadata.name,
      (.spec.runtimeClassName // "default"),
      (.spec.nodeName // "UNSCHEDULED"),
      (.status.phase // "Unknown")
    ]
  | @tsv
'
```

Nếu không có Pod sử dụng `sandbox-lab`, không thể từ riêng object RuntimeClass khẳng định integration đã hoạt động gần đây. Hãy nhờ Platform cung cấp một **canary đã được kiểm chứng** hoặc dùng lab được phê duyệt ở bước sau.

### 11.3. Bản ghi preflight

| Thuộc tính | Giá trị ghi nhận | Kết luận được phép |
|---|---|---|
| Cluster context | Tên context lab | Lệnh đang đọc đúng cluster |
| RuntimeClass name/handler | Theo API | API đã khai báo mapping |
| Node pool có handler | Bằng chứng Platform/CRI riêng | Node dự kiến có thể khởi tạo runtime |
| Sandbox type/version | Vendor/runtime inventory | Xác định mô hình user-space/VM thật |
| Image support | Test matrix/approved digest | Image được phép dùng trong lab |
| CNI/CSI/device support | Platform release matrix | Có thể cần lab compatibility |
| Observability integration | Sensor/agent configuration | Có/không có coverage guest/sandbox |
| Unknown fields | Liệt kê UNKNOWN | Không tự giả định PASS |

**PASS:** người học chỉ ra được **bước nào là intent, bước nào là runtime proof**. Không chạm một runtime socket nào.

## 12. Thực hành B — Kiểm Kubernetes admission và trạng thái Pod sandbox

**Mục tiêu:** tạo một Pod không privileged để kiểm RuntimeClass handler trong **namespace lab riêng**. Nếu cluster không có handler hoặc không đủ quyền, chỉ hoàn thành phần server-side dry-run/đọc PodSpec và kết luận chưa có runtime evidence.

### 12.1. Chuẩn bị namespace riêng

Chỉ trên cụm lab do bạn quản lý:

```bash
kubectl create namespace sandbox-lab

kubectl label namespace sandbox-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  --overwrite

kubectl get namespace sandbox-lab --show-labels
```

**Nếu namespace đã tồn tại, không dùng lại hoặc ghi đè nhãn của người khác.** Chọn tên khác, sửa `metadata.namespace` và policy tương ứng. Production nên kiểm version pin của Pod Security Standards và chính sách ngoại lệ trước nâng cấp, không mặc định dùng `latest` trên mọi môi trường.

### 12.2. Kiểm manifest trước khi tạo Pod

Lưu manifest từ mục 10 thành `sandbox-observe.yaml` tại **thư mục lab cá nhân**. Kiểm:

```bash
kubectl apply --dry-run=client -f sandbox-observe.yaml
kubectl apply --dry-run=server -f sandbox-observe.yaml
```

**Dry-run server PASS** chỉ chứng minh API schema/admission ở thời điểm gọi đã chấp nhận request dry-run, **không** xác nhận runtime handler có sẵn trên node hoặc Pod thực sự có VM/Sentry; hành vi admission webhooks tùy hỗ trợ dry-run.

Nếu API từ chối vì thiếu RuntimeClass/quota/registry policy, không bật `privileged` hoặc bỏ Pod Security Restricted để làm lab PASS. Sửa đúng phần được duyệt hoặc dừng với finding.

### 12.3. Tạo Pod (tùy chọn chỉ trên cluster lab)

```bash
# Chỉ sau khi Platform xác nhận RuntimeClass/handler và image lab hợp lệ.
kubectl apply -f sandbox-observe.yaml
kubectl -n sandbox-lab get pod sandbox-observe -o wide
kubectl -n sandbox-lab describe pod sandbox-observe

# Vì command kết thúc nhanh, Pod có thể Succeeded, không cần chờ Ready.
kubectl -n sandbox-lab logs sandbox-observe -c probe
```

Kỳ vọng nếu runtime khởi chạy thành công: log chứa `PROBE_START` và `PROBE_DONE`, `id` cho thấy UID/GID dự kiến, `/dev` được liệt kê. Không nhất thiết `uname` trong sandbox sẽ trả đúng kernel version của host hoặc giống một Pod runc.

### 12.4. Đọc lại Pod và imageID

```bash
kubectl -n sandbox-lab get pod sandbox-observe -o json | jq '
  {
    uid: .metadata.uid,
    name: .metadata.name,
    runtimeClassName: .spec.runtimeClassName,
    nodeName: .spec.nodeName,
    phase: .status.phase,
    image: [.spec.containers[]?.image],
    imageID: [.status.containerStatuses[]?.imageID],
    securityContexts: [.spec.containers[]?.securityContext],
    volumes: .spec.volumes,
    events: .status.conditions
  }
'
```

Nếu Pod Pending/FailedCreate: kiểm Events và node compatibility; **Pod không chạy được không phải bằng chứng sandbox đã chặn syscall nguy hiểm**. Nếu `Succeeded` và log PASS: đã chứng minh workload vô hại chạy được theo cấu hình Pod và runtime được scheduler/kubelet sử dụng, nhưng để kết luận đúng **VM-backed hoặc gVisor Sentry**, cần thêm node/runtime identity evidence từ Platform.

### 12.5. Cleanup

```bash
# Chỉ xóa Pod do bạn tạo ở namespace lab.
kubectl -n sandbox-lab delete pod sandbox-observe --ignore-not-found

# Chỉ xóa namespace nếu chắc chắn bạn đã tạo mới và không có tài nguyên khác:
# kubectl delete namespace sandbox-lab
```

Không xóa RuntimeClass, CRI handler, DaemonSets hay webhook chỉ vì bài lab gặp lỗi.

## 13. Thực hành C — Quan sát syscall lành tính và diễn giải errno

**Mục tiêu:** làm quen với các syscall mà không đưa các operation nhạy cảm vào node. Bài lab được chia **hai chế độ**: kiểm trong Pod bằng lệnh vô hại; tracing bằng `strace` trên **máy Linux lab riêng** nếu công cụ và quyền cho phép.

### 13.1. Thử qua lệnh người dùng bên trong container

Trên Pod lab còn đang chạy hoặc một Pod diagnostic được ủy quyền **có shell và tool phù hợp**:

```bash
# Thay tên Pod/container cho đúng trong môi trường lab đang chạy.
kubectl -n sandbox-lab exec <pod> -c <container> -- \
  sh -c '
    id
    uname -s
    printf "LOG_WRITE_OK\n"
    cat /proc/self/status | grep -E "^(Pid|Uid|Gid|CapEff|NoNewPrivs|Seccomp):" || true
  '
```

Các tên `<pod>` và `<container>` là placeholders; thay bằng object được phép truy cập. Đừng dùng với Pod đã Succeeded ở mục 12 vì `kubectl exec` yêu cầu container đang chạy. Nếu image distroless không có `sh`/`grep`, **không cài debug tooling vào image production** chỉ để theo bài; có thể dùng job lab/telemetry được phê duyệt.

### 13.2. Dùng strace trên máy Linux lab để có đối chứng

**Chỉ trên máy ảo/Linux dev box của bạn, không chạy ptrace vào process production.** Khi đã có `strace`:

```bash
# Trên máy LINUX LAB, trong thư mục tạm do bạn sở hữu:
strace -f \
  -e trace=uname,getpid,openat,read,write \
  -o syscall-probe.log \
  sh -c 'uname -s; printf "TRACE_OK\n"'

# Xem log trong thư mục lab cá nhân.
grep -E 'uname|openat|write' syscall-probe.log
```

**Kỳ vọng:** có một số syscalls trong trace và `TRACE_OK`; kết quả cụ thể tùy libc/strace/kernel. Không bắt buộc thấy mọi tên syscall liệt kê, vì code có thể không dùng chúng hoặc filter khác. Nếu `Operation not permitted` khi attach/tracing, không thêm `SYS_PTRACE`, không bật privileged hoặc nới Yama/LSM trên production; ghi `TRACING_BLOCKED_BY_ENVIRONMENT` và chuyển sang logs/app instrumentation.

### 13.3. Khi cần đối chiếu host eBPF

Host eBPF/auditd/Falco hoặc sensor vendor chỉ do **Platform/SOC** vận hành theo phê duyệt. Cung cấp request ID/test window cho họ thay vì tự cài eBPF agent vào node production. Yêu cầu:

- Có thấy syscall/process nào? Host PID/container ID/runtime helper?
- Có gắn đúng Pod UID và namespace không?
- Có biết event loss/sampling rate không?
- Với gVisor/Kata, có runtime-native hoặc guest telemetry đối chứng không?
- Một event vắng mặt là **sensor blind spot** hay **sandbox policy denial**? Chưa thể kết luận khi thiếu chứng cứ.

### 13.4. Bảng đánh giá

| Quan sát | Kết luận hợp lệ |
|---|---|
| `uname -s` in Linux | API hoạt động trong abstraction của container |
| `/proc/self/status` báo `Seccomp: 2` | Filter mode trong procfs được trình bày, chưa biết policy host |
| `strace` ở guest thấy `openat` | Guest/user-space layer thấy syscall logic, chưa nói host thấy cùng event |
| Host agent không thấy `openat` cho app PID | Có thể có visibility gap, cần so runtime/guest instrumentation |
| `EPERM` | Có thể DAC/LSM/seccomp/capabilities; cần attribution |
| `ENOSYS` | Có thể syscall unsupported hoặc policy trả ENOSYS; không phải chắc host kernel thiếu |

**PASS:** người học phân biệt được **syscall behavior** với **syscall visibility** và **syscall enforcement**.

## 14. Thực hành D — Điều tra thiết bị mà không mở thiết bị nhạy cảm

**Mục tiêu:** lập **device inventory an toàn**, không tương tác với `/dev/kvm`, `/dev/fuse`, raw disks, GPU drivers hoặc runtime sockets.

### 14.1. Thu thông tin chỉ đọc

Trong container lab đang chạy, với quyền được cấp:

```bash
kubectl -n sandbox-lab exec <pod> -c <container> -- \
  sh -c '
    printf "DEVICE_NODE_LIST\n"
    ls -l /dev
    printf "MOUNT_INFORMATION\n"
    cat /proc/self/mountinfo
    printf "NON_SENSITIVE_PATH_EXISTENCE\n"
    for p in /dev/null /dev/urandom /dev/shm /dev/kvm /dev/fuse /dev/net/tun; do
      if [ -e "$p" ]; then
        printf "%s: present\n" "$p"
      else
        printf "%s: absent\n" "$p"
      fi
    done
  '
```

Không yêu cầu root hoặc `privileged`. Kiểm **path existence** không tương đương thử `open/read/write/ioctl`. Trên một số sandbox, `/proc` và `/dev` có thể là virtualized views và định dạng mountinfo khác; so với node inventory do Platform cung cấp.

### 14.2. Kiểm PodSpec về thiết bị và hostPath

```bash
kubectl -n sandbox-lab get pods -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | select(.hostPath != null)
  | [
      $p.metadata.name, .name,
      (.hostPath.path // "-"), (.hostPath.type // "Unset")
    ]
  | @tsv
'
```

Nếu thấy `/dev` hoặc runtime socket trong hostPath, ghi finding và ngừng mở rộng lab đến khi Platform/Security review. Đừng thử `cat /dev/kmsg`, `dd if=/dev/sdX`, `ioctl /dev/kvm` hay tương tác GPU device thật để kiểm “deny”.

### 14.3. Phân loại chứng cứ

| Phát hiện | Kết luận đúng | Bước xác minh bổ sung |
|---|---|---|
| `/dev/null` tồn tại | Sandbox cung cấp thiết bị tương thích chuẩn | Không suy host device exposure |
| `/dev/kvm` vắng mặt | Không thấy node đó từ process được kiểm | Không bảo đảm backend hypervisor không dùng KVM ở host |
| `/dev/kvm` hiện diện | Có đường dẫn, **chưa chứng minh có quyền KVM** | Node/runtime configuration và security review |
| HostPath `/dev` | PodSpec yêu cầu vùng thiết bị host | Xác minh admission, mount flags, effective permissions |
| Extended GPU resource limit | Pod yêu cầu resource plugin | Vendor/plugin/guest/passthrough isolation review |
| Không có hostPath | Không có hostPath **khai báo** ở PodSpec | Runtime/CSI/CDI vẫn có thể cấp devices/mounts khác |

### 14.4. Tiêu chí đạt

Không cần mở bất kỳ device node nhạy cảm nào để PASS bài lab. Một báo cáo đầy đủ phải ghi **path visible/absent, mount source/type, PodSpec intent, RuntimeClass và trạng thái UNKNOWN**, thay vì khẳng định “device secure” bằng một lệnh `ls`.

## 15. Thực hành E — So sánh cùng một ứng dụng ở hai runtime

**Mục tiêu:** giảm sai lệch khi so sánh container host-kernel và sandbox. Chỉ sử dụng workload vô hại, cùng image/build, cùng thông số tài nguyên và node pool được chấp thuận; **không dùng exploit hoặc cố gây lỗi kernel**.

### 15.1. Hai cấu hình so sánh

Pod A: container runtime mặc định của cluster, không chỉ định `runtimeClassName`.

Pod B: cùng image và command, nhưng `runtimeClassName` trỏ tới sandbox handler do Platform cho phép.

```yaml
# Pod A: pod-default.yaml — ví dụ lab, không production.
apiVersion: v1
kind: Pod
metadata:
  name: probe-default
  namespace: sandbox-lab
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
    - name: app
      image: busybox:1.36
      command: ["sh", "-c"]
      args: ["id; uname -s; ls -l /dev; echo COMPARISON_DONE"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 20m, memory: 32Mi}
        limits: {cpu: 200m, memory: 128Mi}
---
# Pod B: pod-sandbox.yaml — cùng thông số, thêm runtimeClassName.
apiVersion: v1
kind: Pod
metadata:
  name: probe-sandbox
  namespace: sandbox-lab
spec:
  runtimeClassName: sandbox-lab
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c"]
      args: ["id; uname -s; ls -l /dev; echo COMPARISON_DONE"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 20m, memory: 32Mi}
        limits: {cpu: 200m, memory: 128Mi}
```

Lưu thành **một file YAML nhiều document** hoặc tách thành hai file như chú thích. Trong cluster có signing/registry policy, thay image bằng approved digest phù hợp **ở cả hai Pod**. Chỉ cần lệnh quan sát nếu chưa có sandbox handler.

### 15.2. Phân biệt admission và runtime

```bash
kubectl apply --dry-run=server -f pod-comparison.yaml

# TÙY CHỌN chỉ trên cluster LAB nếu handler/node support đã được xác nhận:
kubectl apply -f pod-comparison.yaml

kubectl -n sandbox-lab get pods -o wide
kubectl -n sandbox-lab logs probe-default -c app
kubectl -n sandbox-lab logs probe-sandbox -c app

# Xóa đúng hai Pod lab:
kubectl -n sandbox-lab delete pod probe-default probe-sandbox \
  --ignore-not-found
```

**Quan trọng:** hai Pod có thể được schedule sang hai node khác nhau. Nếu vậy các khác biệt về kernel/CRI/CNI/node capabilities cũng ảnh hưởng kết quả. Đừng suy “sandbox chặn được syscall X” chỉ vì hai runtime có phiên bản khác. Để kết luận mạnh cần kiểm node affinity, version, workload image digest, network/storage inputs và instrumentation tương đương.

### 15.3. Bảng so sánh nên ghi

| Trường | Pod default | Pod sandbox | Nguồn |
|---|---|---|---|
| ImageID/digest | ... | ... | Pod status/registry |
| Node / RuntimeClass | ... | ... | PodSpec + node |
| Runtime handler thực | ... | ... | Platform/CRI logs |
| `uname -s` | ... | ... | App log |
| `/proc/self/status` | ... | ... | App/guest view |
| `/dev` inventory | ... | ... | Container view |
| Host syscall events | ... | ... | Host sensor với metadata |
| Sandbox/guest syscall events | ... | ... | Native/guest tooling |
| Event loss/sampling | ... | ... | Sensor health |
| Boot/start latency | ... | ... | Kubelet Events/metrics |
| Memory/CPU overhead | ... | ... | Runtime/node metrics |

**PASS:** kết luận có điều kiện và phân biệt **khác nhau do runtime** với **khác nhau do môi trường**, không viết tắt “Pod B an toàn hơn tuyệt đối” khi chưa kiểm các lớp.

## 16. Thực hành F — Đánh giá coverage cảm biến bằng bằng chứng tổng hợp

**Mục tiêu:** học cách chấm điểm coverage mà không cần cài agent trên node. Dữ liệu dưới đây là **sự kiện giả lập**, không đại diện kết quả thực của gVisor/Kata.

### 16.1. Bốn dấu vết giả lập

| Test ID | App log | Sandbox/guest event | Host eBPF event | Đánh giá |
|---|---|---|---|---|
| T01: `uname` | SUCCESS | `uname` observed | Không thấy app PID | Guest/sandbox coverage, host attribution chưa xác minh |
| T02: `openat` file vô hại | SUCCESS | `openat` observed | Host helper `read` | Có thể host event đã được biến đổi bởi runtime |
| T03: `write` stdout | SUCCESS | `write` observed | VMM I/O event | Phân biệt virtual I/O với app syscall |
| T04: `getpid` | SUCCESS | Không có sự kiện | Không có sự kiện | Coverage UNKNOWN; không suy syscall bị chặn |

Đọc đúng các cột: có ứng dụng báo thành công mà không có event không nhất thiết là lỗi runtime isolation; có thể là **logging gap** hoặc **event loss**. “Không có sự kiện” chỉ có nghĩa cảm biến đó không ghi nhận trong khoảng quan sát.

### 16.2. Mẫu dữ liệu JSONL để phân tích offline

```json
{"id":"T01","app":"SUCCESS","sandbox":"observed","host":"missing"}
{"id":"T02","app":"SUCCESS","sandbox":"observed","host":"helper-event"}
{"id":"T03","app":"SUCCESS","sandbox":"observed","host":"vmm-event"}
{"id":"T04","app":"SUCCESS","sandbox":"missing","host":"missing"}
```

Học viên lưu bốn dòng JSON ở trên vào file **`events.jsonl` của thư mục lab cá nhân**, sau đó có thể chạy:

```bash
# Offline trên máy lab có jq, không chạm cluster.
jq -r '
  select(.app == "SUCCESS" and .sandbox == "missing")
  | [.id, .app, .sandbox, .host] | @tsv
' events.jsonl
```

Kỳ vọng: **T04**. Câu hỏi bắt buộc: T04 là missing sensor, syscall được xử lý bằng cơ chế khác, hoặc mất event vì sampling? **Không có đủ dữ liệu để kết luận**; cần test repeat, trace config, timestamp correlation và runtime version.

### 16.3. Chỉ số coverage đáng theo dõi

- **Test execution confirmation:** app báo thực sự đã chạy lệnh; lệnh có vào code path cần kiểm không?
- **Observed event ratio:** số test có event phù hợp / số test được xác nhận đã chạy — kèm lý giải sampling/drops.
- **Attribution accuracy:** event liên kết đúng Pod UID, container, guest/host PID, RuntimeClass không?
- **Latency:** chênh UTC giữa action và event của host/guest.
- **Detection rule activation:** có alert cho test đã được phê duyệt hay chỉ log raw?
- **Health:** agent process, sampling, drop counters, namespace mapping, version compatibility.

Đừng tối ưu một chỉ số bằng cách cho host sensor **đặc quyền quá mức**. Nếu cần guest instrumentation, Platform/Security phải review resource overhead, quyền và privacy/secret redaction trước khi đưa vào production.

## 17. Kiểm soát triển khai: RuntimeClass phải gắn với risk tier

### 17.1. Vì sao cần admission policy bổ sung?

Pod Security Admission (PSA) mức `Restricted` có thể ngăn nhiều cấu hình nguy hiểm như `privileged`, host namespaces, hostPath hoặc thiếu seccomp theo chuẩn/phiên bản, **nhưng không tự yêu cầu Pod phải dùng một sandbox RuntimeClass cụ thể**. Nếu tổ chức quy định workload xử lý input không tin cậy phải dùng sandbox, cần thêm một quy tắc ở **CI/GitOps và/hoặc admission**.

Một thiết kế gồm:

- Namespace/workload được gán **risk tier** theo cách người dùng không thể tự sửa để thoát policy.
- Nếu risk tier là `untrusted`, Pod phải có `runtimeClassName` thuộc allowlist sandbox approved cho node pool đó.
- Không cho privileged/hostPath/devices nhạy cảm trừ ngoại lệ hẹp.
- Cấm workload tự sửa RuntimeClass, namespace labels và admission configuration.
- Test Pod CREATE/UPDATE, controller templates (Deployment, DaemonSet, Job, CronJob) và debug paths theo loại API.
- Bổ sung **runtime readback** vì admission thấy yêu cầu, không thấy mọi chi tiết CRI handler implementation.

### 17.2. Bản mô tả policy — không phải resource Kubernetes thực thi

```yaml
# PSEUDOCODE: ý định policy tổ chức; không kubectl apply nguyên bản.
sandboxIsolation:
  scope:
    namespaceRiskLabel: "security.example.invalid/risk=untrusted"
  require:
    podSpec.runtimeClassName:
      oneOf:
        - approved-gvisor-handler
        - approved-kata-handler
    allContainers:
      privileged: false
      allowPrivilegeEscalation: false
      dropCapabilities: ["ALL"]
    pod:
      hostNetwork: false
      hostPID: false
      hostIPC: false
    volumes:
      denyHostPath: true
    devices:
      denyUnapprovedPassthrough: true
  exceptions:
    require:
      - owner
      - purpose
      - exactWorkloadIdentity
      - approvedNodePool
      - expiry
  validate:
    - podAdmissionNegativeTest
    - controllerTemplateCIReview
    - nodeHandlerRuntimeEvidence
    - deviceVisibilityAndPermissionReview
    - guestHostObservabilityTest
```

Tài liệu này không phải syntax chuẩn của Kyverno, Gatekeeper hay CEL. Để vận hành, Platform/Security phải dịch sang API của engine/version thực; review loại resource, namespace selectors, permissions và thời điểm admission. Policy dựa vào **label do chính requester có thể tùy ý chỉnh** dễ tạo bypass. Nên gắn trust labels bằng tài khoản/platform có quyền kiểm soát và audit quyền sửa namespace/Node.

### 17.3. Hai negative tests cần thiết

1. Pod ở namespace/risk tier `untrusted` nhưng **không đặt** `runtimeClassName` → bị policy của tổ chức từ chối khi admit Pod (trong **cluster lab**, server-side dry-run).
2. Pod có `runtimeClassName` approved nhưng đòi `hostPath: /dev` hoặc `privileged: true` → vẫn phải bị policy/PSA từ chối. **Sandbox không bù được cấu hình Pod cấp quyền host.**

Điểm cần chú ý: một policy chỉ nhìn literal RuntimeClass name **không chứng minh handler trên node thực sự tồn tại/được chạy**, và có thể bị phá nếu người không tin cậy có quyền sửa RuntimeClass definition. Phải bảo vệ RBAC và kiểm runtime-level configuration.

### 17.4. Admission/RBAC/drift checklist

| Đối tượng | Quyền cần hạn chế | Nguy cơ khi bị sửa |
|---|---|---|
| `runtimeclasses.node.k8s.io` | Create/update/delete RuntimeClass | Trỏ tên approved sang handler không mong đợi |
| Namespace labels và policy exemptions | Patch/update | Đưa workload ra khỏi scope admission |
| Pod/controller templates | Create/update | Bỏ `runtimeClassName`, thêm device/hostPath |
| Node labels/taints | Update Node/NodeRestriction-protected fields | Scheduling Pod vào node sai trust zone |
| Admission policies/webhooks | Update/delete | Tắt deny hoặc chuyển fail-open |
| CRI/node configuration | Host-root/Platform | Tắt/đổi handler thực mà API RuntimeClass vẫn tồn tại |

**PASS:** policy đã được thử âm/dương và các quyền sửa trust boundary được giới hạn; không xem tên RuntimeClass như “chứng chỉ an toàn” độc lập.

## 18. Thiết kế syscall verification theo ranh giới tin cậy

### 18.1. Một phép thử phải nêu bốn thứ

Để chứng minh rủi ro syscall được quản lý, phải nói rõ:

1. **Nguồn gọi:** process trong container, guest kernel hay host helper?
2. **Operation:** syscall thực được gọi, arguments và code path (không suy chỉ từ tên lệnh).
3. **Enforcement boundary:** seccomp ở host, user-space kernel sandbox, guest kernel/LSM hay IAM/volume policy?
4. **Observer:** strace trong app, guest audit, Sentry trace, host eBPF hoặc VMM events?

Ví dụ câu kết luận chính xác:

> “Trong Pod `sandbox-observe` chạy bằng handler X trên node Y, câu lệnh lành tính `uname -s` trả thành công; runtime-native log ghi một thao tác ở lớp sandbox. Host sensor Z không ghi event `uname` gắn với process app trong cùng khoảng. Kết luận: **chưa có bằng chứng host sensor bao phủ syscall logic này**; không kết luận host kernel bị bypass hoặc sandbox đã chặn syscall.”

### 18.2. Lớp nào có thể tạo cùng một `EPERM`?

```mermaid
flowchart TD
  APP["Application call: openat / ioctl / mount ..."] --> A{"App/libc/runtime parameters"}
  A --> B["Sandbox user-space kernel hoặc guest kernel"]
  B --> C["Guest seccomp / capabilities / LSM"]
  C --> D["Host-facing runtime/helper/VMM path"]
  D --> E["Host DAC / LSM / seccomp / device mediation"]
  E --> F["Result / errno quay về application"]
  F --> G["Logs phải gắn source attribution"]
```

Sơ đồ cho thấy những điểm *có thể* kiểm soát, không khẳng định mọi request qua đủ các lớp. Với gVisor, một syscall có thể được xử lý hoàn toàn trong Sentry; với Kata, guest kernel có thể trả lỗi trước khi host được chạm tới; với runc, host kernel có thể áp seccomp trực tiếp.

**Nếu app thấy `EPERM`**, cần theo thứ tự:

- Đối chiếu lệnh/call và arguments thực.
- Xem UID/GID, permissions, capabilities và volume mounts.
- Kiểm seccomp/LSM policy theo đúng runtime và version.
- Tìm các audit/trace events **đồng bộ timestamp và process identity**.
- Nếu thiếu evidence, ghi **ROOT_CAUSE_UNKNOWN** thay vì nói “seccomp đã bảo vệ”.

### 18.3. So sánh trace giữa default runtime và sandbox

| Thao tác | Pod default/host-kernel | gVisor-like sandbox | VM-backed sandbox |
|---|---|---|---|
| `getpid` | Kernel host hoặc library path | Sentry có thể xử lý PID abstraction | Guest kernel xử lý PID namespace |
| `uname` | Host kernel namespace view | Sentry có thể cung cấp giá trị ảo hóa | Guest kernel cung cấp kernel guest |
| `openat` file trong rootfs | Host VFS qua namespace/mount | Sentry/filesystem layer rồi helper khi cần | Guest VFS và virtual/shared storage |
| `write` stdout | Host kernel pipe/pty/file | Sandbox I/O abstraction + host helper | Guest virtual device → VMM/host |
| Tương tác GPU/device | Runtime/driver host theo permission | Hỗ trợ phụ thuộc runtime/devices | Passthrough/mediated virtual devices nếu được cấp |

Các cụm **“có thể”** là quan trọng: implementation/version quyết định đường thật. **Đừng dựng bản đồ syscall path của một sản phẩm chỉ từ tên sản phẩm**; dùng tài liệu platform và controlled traces để xác nhận.

## 19. Bảo vệ device passthrough và shared mounts

### 19.1. Device passthrough có thể giảm lợi ích sandbox

Một số sandbox cố giảm syscall exposure tới kernel host, nhưng workload đòi hardware acceleration có thể mở kênh trực tiếp/gián tiếp đến driver hoặc device backend. Vì vậy:

- GPU passthrough/mediated devices cần threat model driver, device firmware và tenant separation.
- SR-IOV network interfaces cần review IOMMU/PCI isolation, CNI policy limitations và network monitoring.
- FUSE, KVM, TUN/TAP cần xem runtime support, capabilities và device mounts; không cấp mặc định cho “compatibility”.
- Device plugin/CDI injection phải do Platform/vendor configuration được kiểm chứng, không dựa vào ký hiệu trong PodSpec.
- Node pool dùng cho workload untrusted nên tách khỏi node chứa secrets/tenants nhạy cảm nếu threat model yêu cầu.
- Image signed và Pod non-root **không loại bỏ** attack surface của device driver.

### 19.2. Shared filesystem là ranh giới khác syscall

Các runtime có thể dùng shared filesystem, virtio-based transport hoặc host helper để cung cấp volumes. Nếu ứng dụng được mount một directory host chứa dữ liệu nhạy cảm, việc process chạy trong VM **không biến quyền truy cập đó thành an toàn**. Các quyền vẫn phải được bảo vệ ở storage/volume layer.

| Volume | Câu hỏi bắt buộc |
|---|---|
| `emptyDir` disk/memory | Có giới hạn dung lượng/memory, UID/GID và vòng đời đúng? |
| PVC/CSI | Guest/host mount implementation, encryption/ACL, backup và isolation? |
| Secret/projected | Token scope, rotation, volume exposure và app logging? |
| hostPath | Có thật cần path node? Có đọc/ghi file host hay socket? |
| Shared cache | Có sidecar/agent thuộc trust zone khác ghi cùng cache không? |
| Device-related mount | Có mở đường device IOCTL hoặc host daemon API không? |

**Không dùng hostPath hoặc runtime socket để “sửa nhanh” một lỗi mount trong sandbox.** Điều đó có thể loại bỏ một phần ý nghĩa isolation ngay cả khi VM/Sentry vẫn tồn tại.

### 19.3. CSI/CNI và lifecycle

- RuntimeClass handler có thể yêu cầu cơ chế mount/attach khác; CSI driver phải tương thích node/guest integration.
- Network namespace của Pod, CNI plugin và guest vNIC/vhost có thể thay đổi đường traffic visibility; **kiểm NetworkPolicy thực thi**, không chỉ API object.
- Một số sandbox không hỗ trợ hoàn chỉnh certain Linux features/syscalls; app có thể bị lỗi mà không phải “sandbox phát hiện tấn công”.
- PVC/ConfigMap/Secret phải có data owner, encryption và lifecycle; guest runtime không tự tạo KMS/backup.
- Khi Pod được xóa, disk-backed emptyDir có vòng đời Pod; **không** giữ dữ liệu ứng dụng quan trọng trong emptyDir để kỳ vọng persistent storage.

## 20. Khả năng quan sát end-to-end: thiết kế pipeline nhiều nguồn

### 20.1. Thu thập đúng dữ liệu ở đúng tầng

```mermaid
flowchart LR
  A["Application logs / traces"] --> C["Correlation by Pod UID + request ID"]
  B["Guest / Sentry syscall traces"] --> C
  D["Host eBPF / audit / VMM logs"] --> C
  E["Kubelet / CRI / admission"] --> C
  F["CNI / CSI / cloud IAM"] --> C
  C --> SIEM["Detection rules / SIEM"]
  SIEM --> IR["Incident owner / runbook"]
```

Mục tiêu không phải bắt mọi sensor “ghi đúng cùng một syscall” mà là **liên kết các nguồn phù hợp với kiến trúc thực**. Với VM guest, host event của VMM có thể không thể suy trực tiếp thành syscall của process app; khi thiếu guest telemetry, báo **coverage gap**. Với Sentry, runtime-native trace có thể chứa dữ liệu syscall logic nhưng không tương đương host seccomp log.

### 20.2. Mẫu event schema để liên kết

```json
{
  "eventId": "LAB-T01",
  "timestampUtc": "2026-12-14T08:00:00Z",
  "cluster": "lab-cluster",
  "namespace": "sandbox-lab",
  "podUid": "<pod-uid>",
  "runtimeClass": "sandbox-lab",
  "node": "<node-name>",
  "imageDigest": "<approved-digest>",
  "sensor": {
    "location": "guest-or-sandbox",
    "name": "approved-sensor",
    "version": "<version>"
  },
  "observation": {
    "operation": "uname",
    "result": "SUCCESS",
    "hostKernelSyscallObserved": "UNKNOWN",
    "droppedEvents": "UNKNOWN"
  }
}
```

Dữ liệu trên là **ví dụ giả**, không phải bằng chứng. Khi dùng schema thật, lưu các IDs đã cho phép, bỏ arguments nhạy cảm và thận trọng với telemetry chứa paths, tokens, PII.

### 20.3. Kiểm chất lượng detector

| Mục kiểm | Điều kiện cần |
|---|---|
| Synthetic test | Lệnh lành tính có ID, kết quả và thời gian thực chạy |
| Coverage per runtime | Tách default, gVisor-like, Kata-like, mỗi handler/version |
| Attribution | Có Pod UID, runtime/guest/host process identity và độ tin cậy |
| Sampling | Ghi tần suất, filter, drop counters và mất events |
| Latency | Biết cửa sổ đồng bộ thời gian và ingest |
| Fallback | Khi guest sensor không có, detector host có thể nói gì và không thể nói gì |
| Privacy | Path/arguments/env được redact, retention/access đúng chính sách |
| On-call | Ai triage false positive, missing sensor và incident thực |

**Định nghĩa coverage có điều kiện:** không ghi “100% syscalls” nếu thiếu bộ sinh test bao phủ, runtime integration, version và event loss measurement. Thay vào đó, báo “10/10 test cases lành tính được quan sát tại lớp Sentry trong môi trường lab X, phiên bản Y” và để các syscall khác ở trạng thái UNKNOWN.

## 21. Ma trận tương thích trước khi chuyển workload sang sandbox

| Workload/feature | Nguy cơ tương thích | Kiểm thử cần có |
|---|---|---|
| Web API đơn giản, TCP + stdout | Networking, DNS, performance/latency | HTTP smoke, network flows, logs |
| JVM/Go/Python nhiều luồng | Futex/threading, time APIs, /proc differences | Concurrency/load, crash dumps, thread metrics |
| Browser/PDF renderer | Shared memory, syscalls, seccomp, tmp/cache | Render synthetic docs, memory/tmpfs, lifecycle |
| Database stateful | fsync, storage semantics, latency, durability | Crash/recovery, data integrity, PVC driver support |
| FUSE-based filesystem | Device/fuse support, mounts, helper | Vendor support matrix, optional isolated lab |
| GPU/ML inference | Device plugin, guest driver, passthrough | Device allocation, tenant isolation, data confidentiality |
| SR-IOV/DPDK workloads | Device/VFIO, CNI datapath, host permissions | Virtual networking isolation, policy enforcement |
| eBPF/ptrace-based agent | Kernel interface availability and namespace | Approved integration test, no privileged bypass |
| Security observability DaemonSet | Host visibility to guest/Sentry limited | Detection coverage, sensor health, attribution |
| Init/multi-container Pod | Volume ownership, shared namespace semantics | Init/sidecar lifecycle, read/write tests |
| Kubernetes projected token | Workload identity, mount delivery, token rotation | RBAC/IAM calls with mock/approved endpoints |
| CSI secrets/storage mounts | Guest/host storage integration | Mount, ACL, encryption/backup, restore drill |

**Kết luận:** không thể chỉ đem một Pod `busybox` chạy thành công rồi tuyên bố mọi ứng dụng/container runtime đều tương thích sandbox. Mỗi nhóm workload có tính năng cần kiểm và risk acceptance riêng.

## 22. Đo performance và overhead nhưng không bỏ security để lấy tốc độ

### 22.1. Các chỉ số có ý nghĩa

- **Startup latency:** từ Pod scheduled đến container started/ready; phân biệt image pull, sandbox VM boot và app startup.
- **Memory overhead:** app RSS, guest kernel/VMM/Sentry/agent footprints, memory requests/limits và RuntimeClass overhead.
- **CPU:** workload throughput, syscall-heavy overhead, runtime helper CPU, host contention.
- **IO:** file open/read/write, fsync/durability, network latency, CSI/FUSE/virtio path.
- **Telemetry overhead:** agent/sensor CPU, guest instrumentation và log volume.
- **Stability:** restarts, OOMKilled, evictions, Pod Pending/FailedCreate, device allocation failures.

### 22.2. Thiết kế benchmark có đối chứng

1. Chọn cùng image digest/app revision, cùng data set không nhạy cảm và workload profile.
2. Đo baseline host-kernel với seccomp/caps tương đương, **không dùng privileged mode**.
3. Đo sandbox với handler/guest version ghi nhận, kiểm node affinity/architecture.
4. Chạy nhiều lần, bỏ qua warmup khi thích hợp, ghi phân phối thay vì một lần chạy.
5. Tách chi phí image pull, guest boot, application initialization, I/O và load generator.
6. Kiểm sự khác biệt do CNI/CSI node pools, CPU overcommit/NUMA, memory allocation.
7. Đo hiệu quả security controls (host syscall exposure, device permissions và visibility) song song; **không đánh đổi policy không được phê duyệt để benchmark đẹp**.

### 22.3. Không suy security từ kết quả benchmark

Một sandbox chậm hơn ở syscall-heavy app không tự chứng minh an toàn hơn mọi threat model; nhanh hơn ở một benchmark cũng không chứng minh bảo vệ kém hơn. Lựa chọn cần dựa trên **threat model, isolation boundary, compatibility, telemetry, SLA và chi phí**; mỗi claim phải dẫn về evidence cụ thể.

## 23. Rollout và exception governance cho sandbox

### 23.1. Lộ trình canary

1. **Platform preflight:** cluster/node support, RuntimeClass mapping, CRI handler config, guest/sandbox version, CNI/CSI compatibility.
2. **Security baseline:** PSA Restricted, no privileged/hostPath, image provenance, RBAC/IAM và device allowlist.
3. **App testing:** smoke, harmless syscalls, temp volumes, network, storage và functional compatibility.
4. **Observability acceptance:** test host/guest/Sentry logging, event correlation/coverage, alert owner.
5. **Canary rollout:** một nhóm workload/node pool được phép, có SLO và rollback plan.
6. **Production expansion:** tăng dần khi có evidence, kiểm controller templates và sidecars.
7. **Periodic reevaluation:** node/guest kernel/VM/runtime updates, eBPF agent updates, device plugin/CSI/CNI changes.
8. **Incident rehearsal:** xử lý missing syscall event hoặc Pod handler error mà không cần tắt isolation.

### 23.2. Quản lý ngoại lệ

Một số workload thực sự cần `/dev/fuse`, GPU passthrough hoặc syscalls mà sandbox hiện tại không hỗ trợ. Ngoại lệ phải nêu:

- Workload namespace/SA/image digest hoặc identity đủ hẹp, node pool và RuntimeClass.
- Lý do kỹ thuật, phương án thay thế đã đánh giá, risk owner.
- Chính xác syscall/device/mount feature cần hỗ trợ và phạm vi cấp quyền.
- Compensating controls: dedicated nodes, network egress, IAM/secret scopes, sensor coverage.
- Ngày hết hạn và lịch review sau version upgrade.
- Negative test chứng minh workload khác **không** nhận cùng ngoại lệ.

**Không chuyển toàn namespace sang runc/Unconfined/privileged** chỉ vì một job cần một GPU driver. Tối ưu ở phạm vi workload, node pool và permission hẹp với change approval.

### 23.3. Mẫu hồ sơ ngoại lệ — không phải Kubernetes API

```yaml
# Hồ sơ quản trị minh họa, không được kubectl apply.
sandboxException:
  id: LAB-EXC-DEVICE-015
  workload: approved-ml-inference
  namespace: isolated-ml
  serviceAccount: ml-worker
  runtimeClass: kata-verified-pool
  requestedCapability: "one approved accelerator allocation"
  prohibited:
    - hostRootMount
    - runtimeSocket
    - unrestrictedPrivileged
  approvedNodePool: isolated-accelerator
  reason: "Guest driver compatibility under reviewed passthrough"
  owner: ml-platform-team
  securityApprover: security-reviewer
  expiresAt: "2027-03-01"
  evidenceRequired:
    - vendor-device-isolation-review
    - positive-functional-test
    - negative-unauthorized-device-test
    - telemetry-coverage-test
```

**Đây là dữ liệu mẫu**, không có hiệu lực trong admission nếu chưa được chuyển thành policy engine chính thức với schema/version và quyền duyệt phù hợp.

## 24. Thực hành G — Audit device allocation và quyền cấp resource (chỉ đọc)

**Mục tiêu:** nhận diện node/resource plugin nào có thể cấp thiết bị cho Pod mà **không mở một device node nào**, không chỉnh CRI và không dùng privileged container.

### 24.1. Nhìn tài nguyên mở rộng đã được node công bố

```bash
# Chỉ đọc node inventory; RBAC có thể giới hạn quyền này.
kubectl get nodes -o json | jq -r '
  .items[]
  | . as $n
  | ($n.status.allocatable // {})
  | to_entries[]
  | select(.key | contains("/"))
  | [
      $n.metadata.name,
      .key,
      (.value | tostring)
    ]
  | @tsv
'
```

Những resource có tên qualified dạng `vendor.example/gpu` hoặc `example.com/accelerator` có thể được device plugin/vendor quảng bá. **Đây không phải danh sách mọi device node** trên host; một resource name cũng không chứng minh tình trạng allocation, IOMMU hay guest isolation.

### 24.2. Kiểm workload nào yêu cầu extended resources

```bash
kubectl get pods -A -o json | jq -r '
  .items[] as $p
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
    )[] as $c
  | ($c.resources.limits // {})
  | to_entries[]
  | select(.key | contains("/"))
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      ($p.spec.runtimeClassName // "default"),
      $c.name,
      .key,
      (.value | tostring)
    ]
  | @tsv
'
```

**Diễn giải:** các hàng cho biết resource requests/limits đã khai báo; thông thường extended resources được yêu cầu ở `limits` và có ngữ nghĩa scheduler/kubelet riêng. Kết quả **không phải chứng cứ** device đã gắn thành công trong guest hoặc Pod có quyền mở device. Quan sát trạng thái Pod, events, RuntimeClass, vendor plugin logs và evidence Platform cung cấp.

### 24.3. Kết quả và phạm vi

| Dữ kiện | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Node allocatable có extended resource | Node công bố khả năng tài nguyên đó | Thiết bị đã được bảo vệ khỏi tenant khác |
| Pod limits có extended resource | Workload yêu cầu allocation | Runtime đã passthrough/attach thành công |
| Pod `Running` | Container lifecycle đã bắt đầu | Driver/IOCTL hoàn toàn an toàn |
| `/dev` trong guest có device node | Process nhìn thấy path | Host hardware exposed hay device emulated |
| Device plugin logs báo allocation | Kubelet/plugin cấp resource theo cơ chế plugin | IOMMU/firmware isolation được kiểm chứng |
| Vendor security report/negative tests PASS | Có evidence cho scope hỗ trợ cụ thể | Mọi phiên bản hoặc device khác đều an toàn |

**PASS:** bản đồ `resource → Pod UID → RuntimeClass → node pool → driver/plugin → owner` đầy đủ ở mức cho phép, không tạo bất kỳ I/O thử nghiệm nào lên thiết bị thật.

## 25. Diễn tập sự cố A — Syscall chạy nhưng host detector “im lặng”

**Dữ kiện giả định:**

- Pod `document-parser` đang chạy theo RuntimeClass sandbox được phê duyệt, image digest đúng release.
- App log xác nhận đã đọc một file test vô hại bằng đường `openat` hoặc API thư viện tương đương.
- Host eBPF sensor không phát hiện `openat` gắn với PID của app trong khoảng 30 giây.
- Sandbox-native tracing báo một file-open operation; host log có thao tác của runtime helper.
- Không có kết nối mạng hoặc file host bất thường được xác nhận.

### 25.1. Ba giả thuyết cạnh tranh

1. **Isolation hoạt động theo kiến trúc:** syscall logic được xử lý trong user-space kernel hoặc guest; host chỉ thấy helper/VMM.
2. **Detector mapping chưa hỗ trợ sandbox:** host PID không tương ứng guest/app PID, hoặc sensor thiếu mapping Pod UID/RuntimeClass.
3. **Thiếu/đánh rơi event:** sensor sampling, filter, buffer drops hoặc clock skew; app log/guest trace không đủ để suy event host.

**Không kết luận:**

- “Không thấy `openat` nghĩa syscall đã bị chặn.”
- “Sandbox cho phép `openat` nghĩa đã có escape.”
- “Không có cảnh báo host tức workload hoàn toàn an toàn.”

### 25.2. Quy trình điều tra

| Bước | Người phụ trách | Bằng chứng |
|---|---|---|
| Xác nhận test thực thi | App/SRE | Command/test ID, app log, exit status |
| Xác định loại sandbox | Platform | RuntimeClass, handler version, node evidence |
| Xác nhận guest/Sentry trace | Platform/Security | Timestamp, operation, return code |
| Xem host sensor health | SOC/Platform | Attached hooks, filters, drop counters, version |
| Correlate identities | SOC/SRE | Pod UID, guest/app PID, host runtime PID/VM ID |
| Kiểm device/network/storage activity | Platform/Network/Storage | CNI/CSI/host logs theo scope |
| Đánh giá coverage gap | Security/SOC | Detection rule test result và residual risk |
| Khắc phục | Platform/SOC | Guest sensor hoặc runtime-native telemetry, tuning có kiểm soát |

**Ngưỡng kết luận:** nếu không có guest telemetry do platform không hỗ trợ, ghi **VISIBILITY_LIMITATION** và xác định compensating controls (app telemetry, node audit, CNI/CSI/IAM, restricted device access) thay vì tăng đặc quyền sensor vô điều kiện.

## 26. Diễn tập sự cố B — Pod sandbox nhìn thấy thiết bị nhạy cảm

**Bối cảnh giả định:** một Pod `gpu-renderer` được chọn RuntimeClass VM-backed. Trong log inventory `/dev` có `/dev/kvm` và một device node vendor. Manifest không có hostPath nhưng Pod yêu cầu một resource GPU mở rộng; đội Security muốn biết host KVM có bị lộ hay không. Chưa ai thử mở thiết bị.

### 26.1. Phân tách các khả năng

- `/dev/kvm` có thể là node **của guest**, device node giả lập, hoặc thiết bị passthrough tùy topology; **không thể suy chỉ từ đường dẫn**.
- Device GPU có thể được expose qua plugin/CDI, virtio/mediated device hoặc passthrough. Quyền effective phụ thuộc runtime, driver, guest/host isolation.
- Việc không có `hostPath` trong PodSpec **không loại trừ** device injection do device plugin/runtime.
- Việc Pod chạy non-root **không tự kiểm chứng** driver attack surface hay cross-tenant GPU memory isolation.
- “Kata dùng VM” không chứng minh không có kênh guest-to-host qua I/O device backend.

### 26.2. Runbook không gây tác động

1. **Không** mở `/dev/kvm`/GPU bằng test IOCTL, không chạy benchmark chưa được duyệt.
2. Bảo tồn Pod UID, imageID, node, RuntimeClass/handler, vendor device plugin name/version, Pod resource limits.
3. Platform cung cấp device allocation path (plugin/CDI/CRI), node/guest runtime mapping và docs hỗ trợ.
4. Security xem cấu hình passthrough/virtualization, IOMMU/driver isolation, device permissions và namespace trust.
5. Nếu không thể chứng minh isolation phù hợp risk tier, chuyển workload sang node pool tách biệt hoặc tạm ngừng quyền thiết bị theo change control.
6. Kiểm lại manifest và audit xem có đường hostPath, hostNetwork, RuntimeClass mutation, unexpected device mounts.
7. Có kế hoạch test vendor-supported trong **cluster lab chuyên biệt** nếu cần đánh giá sâu hơn; không dùng production node làm thiết bị thử nghiệm.
8. Cập nhật exception/expiration, giám sát device plugin failures và node security posture.

### 26.3. Phân công trách nhiệm

- **App:** chứng minh nhu cầu accelerator, dữ liệu đầu vào/đầu ra và quyền thiết bị nhỏ nhất.
- **Platform:** cấu hình RuntimeClass, device plugin/CDI, node drivers, IOMMU/guest support và scheduler.
- **Security:** phê duyệt threat model, isolation claims và exceptions.
- **Vendor:** cung cấp compatibility/security guidance của driver, hypervisor, runtime theo phiên bản.
- **IR/SRE:** cô lập/khôi phục nếu có evidence thực về device misuse.

**Nguyên tắc:** thiết bị là **bề mặt đặc quyền khác syscall chung**; sandbox runtime và seccomp không thay đánh giá thiết bị.

## 27. Runbook chẩn đoán: test lỗi ở bước nào?

### 27.1. Decision tree

```mermaid
flowchart TD
  A["Pod sandbox có vấn đề"] --> B{"Pod đã được API admission chấp nhận?"}
  B -- "Không" --> C["RBAC, PSA, webhook, schema, quota, policy"]
  B -- "Có" --> D{"Pod được schedule và handler khởi chạy?"}
  D -- "Không" --> E["RuntimeClass, node pool, CRI handler, CNI/CSI, image pull"]
  D -- "Có" --> F{"Lệnh/app syscall lành tính chạy?"}
  F -- "Không" --> G["Errno, guest/Sentry logs, seccomp, LSM, app compatibility"]
  F -- "Có" --> H{"Thiết bị/volume/network cần thiết hoạt động?"}
  H -- "Không" --> I["Mount, permissions, device plugin, CSI/CNI, guest integration"]
  H -- "Có" --> J{"Telemetry có coverage được xác minh?"}
  J -- "Không" --> K["Host sensor mapping, guest/runtime-native telemetry, drops"]
  J -- "Có" --> L["Canary PASS theo scope và tiếp tục monitoring"]
```

### 27.2. Chẩn đoán theo thông báo lỗi

| Dấu hiệu | Tầng cần xem | Tránh giải pháp sai |
|---|---|---|
| `RuntimeClass not found` | API RuntimeClass object/RBAC | Không xóa `runtimeClassName` để chạy default khi risk tier cần sandbox |
| `failed to create sandbox` | Node CRI handler, VMM/Sentry, CNI/CSI | Không cấp privileged Pod tùy tiện |
| `Operation not permitted` | UID/GID, caps, LSM, seccomp, sandbox implementation | Không mở seccomp Unconfined toàn cluster |
| `Function not implemented` / `ENOSYS` | Syscall support vs policy return code, guest version | Không kết luận host kernel lỗi chỉ từ errno |
| `Permission denied /dev/...` | Device DAC/cgroup/LSM/runtime policy | Không chmod 666 raw device hoặc mount host /dev |
| `No such device` | Device allocation/path/driver/guest support | Không đổi sang hostPath không review |
| App chạy nhưng host event thiếu | Sensor placement/attribution/sampling | Không ghi “không có syscall” |
| Pod `OOMKilled` | Guest/VMM/Sentry overhead, tmpfs/app memory | Không tăng vô hạn memory limit |
| PVC không mount | CSI/guest integration, node storage permissions | Không gắn host root filesystem |
| NetworkPolicy không chặn | CNI datapath, guest vNIC, selectors | Không tin chỉ vào API object |
| Pod healthy nhưng data exfiltration | App/network/IAM/secret controls | Không coi VM sandbox là thay thế egress/IAM |

### 27.3. Evidence tối thiểu để đóng finding

- Symptom và reproduction method **được phép**.
- Cluster/node/Pod UID/RuntimeClass/handler/image ID.
- Guest/user-space kernel/host sensor sources, timestamp và event attribution.
- Exact config change hoặc code fix đã review.
- Positive test (feature hoạt động) và negative test (quyền không cần bị chặn/thiếu).
- Không có privileged/hostPath/device passthrough mới ngoài phạm vi duyệt.
- Canary SLO và rollback plan.
- Responsible/Accountable, evidence location và residual risk.

Không xóa Pod hoặc runtime artifacts đang cần cho forensics trước khi incident commander quyết định cách bảo tồn. Nhưng cũng không trì hoãn containment khi node hoặc credential có dấu hiệu bị chiếm quyền thực.

## 28. Checklist nghiệm thu sandbox trước production

### 28.1. Kiến trúc và policy

- [ ] Đã xác định threat model, dữ liệu/tenant cần bảo vệ và lý do dùng sandbox thay host-kernel container.
- [ ] Đã phân biệt runtime host-kernel, user-space kernel và VM-backed thay vì gọi tất cả là “VM”.
- [ ] RuntimeClass name/handler version có owner, node pool và tài liệu tương thích.
- [ ] PodSpec `runtimeClassName` được admission kiểm khi risk tier yêu cầu, không chỉ do developer tự chọn.
- [ ] Quyền sửa RuntimeClass, node labels, namespace risk labels và webhooks được giới hạn, có audit.
- [ ] Pod Security Restricted hoặc baseline tương đương được áp theo chính sách tổ chức.
- [ ] Không privileged, hostNetwork/hostPID/hostIPC, hostPath/runtime socket ngoài ngoại lệ được duyệt.
- [ ] SecurityContext đầy đủ cho regular/init/sidecar containers, seccomp và cap drop phù hợp.
- [ ] Images đều được scan, SBOM/provenance/chữ ký và pin digest theo release policy.
- [ ] ServiceAccount/RBAC/cloud IAM và secrets được giới hạn độc lập với sandbox.
- [ ] Node guest kernel/VM/Sentry/CRI/hypervisor có quy trình patch/CVE và release compatibility.
- [ ] CNI/CSI, workload identity, shared volumes và RuntimeClass overhead đã được kiểm thử.

### 28.2. Syscall và thiết bị

- [ ] Có danh sách syscall/API quan trọng của app, phân biệt call thư viện với syscall thực.
- [ ] Có test syscall lành tính và return code, không dùng exploit/kernel-escape probe.
- [ ] Đã kiểm mode seccomp trong procfs với đúng source attribution (host/guest/Sentry).
- [ ] Không dùng một `Seccomp: 2` làm bằng chứng đầy đủ profile hoặc host filter.
- [ ] Xác định được lỗi `EPERM`/`ENOSYS` cần điều tra ở nhiều lớp, không quy nguyên nhân vội.
- [ ] Device inventory `/dev` chỉ đọc; không mở raw block, KVM, FUSE, GPU device tùy tiện.
- [ ] Đã rà device plugin/CDI, extended resource requests/allocations và passthrough architecture.
- [ ] Có đánh giá IOMMU/VFIO/device mediation nếu tài nguyên vật lý được cấp cho guest.
- [ ] Không gắn toàn bộ host `/dev` hoặc socket/host root để sửa lỗi compatibility.
- [ ] Những device/syscall ngoài hỗ trợ sandbox có phương án ít quyền hoặc exception cụ thể.
- [ ] UID/GID, LSM, capabilities, volume modes và resource limits được kiểm tại runtime.
- [ ] Không đặt tính đúng đắn dữ liệu/backup lên emptyDir/PVC policy giả định chưa kiểm.

### 28.3. Observability, vận hành và IR

- [ ] Phân biệt app logs, host eBPF/audit, guest/Sentry logs, CRI/Kubelet, CNI/CSI và cloud IAM.
- [ ] Sensor host có kiểm tra khả năng gán đúng Pod UID/runtime handler/VMM-helper metadata.
- [ ] Coverage của guest/Sentry được test với thao tác lành tính có event ID, timestamp và return code.
- [ ] Có báo cáo event loss/sampling/health, không tuyên bố “100% syscall coverage” vô chứng cứ.
- [ ] Blind spots được chấp nhận bởi Security hoặc có compensating controls rõ.
- [ ] Log arguments/paths chứa dữ liệu nhạy cảm được redact và hạn chế quyền truy cập.
- [ ] Có canary performance/tương thích và rollback không hạ chính sách một cách tùy tiện.
- [ ] Có runbook xử lý failed sandbox creation, unsupported syscalls, missing device và telemetry gaps.
- [ ] Có incident owner và quy trình bảo tồn guest/host evidence trước khi xóa sandbox.
- [ ] Exceptions có workload identity, scope, thời hạn, risk owner và negative tests.
- [ ] Người nghiệm thu xác nhận Pod **thực** dùng handler và node pool theo yêu cầu, không chỉ YAML.
- [ ] Kết quả đều được phân loại PASS/FAIL/UNKNOWN/EXCEPTION theo evidence thực.

## 29. Các hiểu lầm phổ biến

**“Sandbox chạy được `uname` nghĩa syscall đã đi thẳng vào host kernel.”** Không. Sentry hoặc guest kernel có thể xử lý.

**“Có `RuntimeClassName` nghĩa Pod chắc chắn đã khởi động bằng sandbox.”** Không. Cần handler/node mapping và runtime evidence.

**“NodeInfo báo containerd nghĩa Pod không dùng gVisor/Kata.”** Không. CRI service chung có thể quản nhiều runtime handlers.

**“Host eBPF không ghi syscall nghĩa syscall không tồn tại hoặc đã bị chặn.”** Không. Có thể guest/user-space xử lý hoặc detector không nhìn thấy.

**“`strace` trong container luôn thấy các syscall của host kernel.”** Không. Tracing phụ thuộc runtime/ptrace permission, interception và namespace.

**“`Seccomp: 2` chứng minh mọi dangerous syscall đã bị chặn.”** Không. Nó không tiết lộ filter rules, đặc biệt khi procfs ảo hóa.

**“Mọi `EPERM` đều từ seccomp.”** Không. DAC/ACL, LSM, capability, sandbox runtime và device permissions cũng có thể trả lỗi.

**“`ENOSYS` luôn có nghĩa host kernel quá cũ.”** Không. Guest/user-space runtime hoặc policy có thể trả ENOSYS.

**“Thấy `/dev/kvm` trong guest nghĩa host KVM đã bị lộ.”** Không. Cần device mapping/passthrough evidence.

**“Không thấy `/dev/kvm` trong Pod nghĩa hypervisor không dùng KVM trên host.”** Không. KVM có thể do VMM host sử dụng mà không expose path cho guest.

**“Không có hostPath nghĩa không có device injection.”** Không. Device plugins/CDI/runtime có đường khác.

**“VM sandbox làm mọi device passthrough tự an toàn.”** Không. Driver/firmware/IOMMU/guest-host boundary vẫn cần threat model.

**“Sandbox thay thế seccomp, Pod Security, IAM và NetworkPolicy.”** Không. Cần các lớp riêng, tùy semantics/runtime support.

**“Pod Running là bằng chứng toàn bộ syscall và device đều tương thích.”** Không. Chỉ chứng minh lifecycle một phần; feature-specific tests mới đủ.

**“Cách sửa unsupported syscall là `privileged: true` hoặc `Unconfined`.”** Không. Cần review phiên bản runtime, chức năng, alternatives và exceptions hạn quyền.

**“File trong `/dev` có mode 0666 nghĩa luôn có quyền device thực.”** Không. Device cgroup/LSM/runtime/guest abstraction vẫn có thể hạn chế.

**“Không có log là không có tấn công.”** Không. Cần kiểm sensor health, coverage và event loss.

**“Chỉ đo throughput là đủ chọn runtime isolation.”** Không. Cần data protection, compatibility, telemetry, incident recovery và chi phí.

## 30. Câu hỏi tự kiểm tra và đáp án

1. Container Linux thông thường dùng kernel nào để xử lý syscall?  
   **Gợi ý:** Kernel host, chịu namespace/capability/seccomp/LSM/cgroup.
2. gVisor khác kernel host-kernel container ở điểm nào?  
   **Gợi ý:** Nhiều syscall được Sentry/user-space kernel xử lý, host helper làm phần tích hợp.
3. Kata Containers dùng kernel nào cho syscall của ứng dụng?  
   **Gợi ý:** Guest kernel trong VM-backed sandbox.
4. `uname -s` thành công chứng minh gì?  
   **Gợi ý:** API chức năng hoạt động trong abstraction hiện tại, không nói host syscall path.
5. Vì sao `strace` không thấy một API là chưa đủ kết luận bị chặn?  
   **Gợi ý:** vDSO/library, ptrace restrictions, interception, sampling/filter.
6. `Seccomp: 2` tiết lộ điều gì?  
   **Gợi ý:** Filter mode của procfs đang thấy, không phải danh sách rules/host filter đầy đủ.
7. Hai nguyên nhân khác seccomp có thể trả `EPERM`?  
   **Gợi ý:** Capabilities, LSM/DAC/ACL hoặc sandbox policy.
8. `ENOSYS` có thể đến từ đâu?  
   **Gợi ý:** Unsupported syscall ở guest/Sentry hoặc policy trả mã tương ứng.
9. RuntimeClass là intent hay runtime proof?  
   **Gợi ý:** Intent/mapping, cần handler/node/process evidence.
10. NodeInfo.containerRuntimeVersion có chỉ ra per-Pod gVisor/Kata không?  
    **Gợi ý:** Không.
11. Vì sao Pod Running chưa đủ chứng minh VM sandbox thực thi đúng?  
    **Gợi ý:** Cần runtime handler/guest/VMM evidence, workload compatibility và telemetry.
12. Ba điều cần phân biệt khi thấy `/dev/kvm`?  
    **Gợi ý:** Path visible, quyền mở, mapping tới thiết bị host/virtual.
13. Có nên dùng IOCTL lên /dev/kvm để kiểm quyền trên production không?  
    **Gợi ý:** Không; dùng config/metadata và lab chuyên biệt đã duyệt.
14. Device plugin/CDI cấp gì và không chứng minh gì?  
    **Gợi ý:** Injection/allocation integration, không tự chứng minh IOMMU/tenant isolation.
15. Khi host eBPF không thấy guest `openat`, nêu ba giả thuyết?  
    **Gợi ý:** Guest/Sentry processing, mapping sensor, event loss/filter.
16. Log app và host eBPF liên kết bằng những định danh nào?  
    **Gợi ý:** Pod UID, imageID, node, handler, guest/host PID với source, timestamps.
17. Một test coverage PASS cần những thành phần nào?  
    **Gợi ý:** Test ID, action confirmed, expected/observed, sensor health và event attribution.
18. PSA Restricted có mặc định bắt buộc `runtimeClassName` sandbox không?  
    **Gợi ý:** Không; cần tổ chức bổ sung admission/CI policy.
19. Vì sao một Pod ở sandbox vẫn có thể làm lộ dữ liệu host?  
    **Gợi ý:** hostPath/PVC/secret/device passthrough hoặc IAM được cấp quá quyền.
20. Vì sao cần test CNI và CSI sau đổi RuntimeClass?  
    **Gợi ý:** Guest/virtual I/O integration và policy enforcement có thể khác.
21. Dữ liệu emptyDir có bền qua Pod bị xóa không?  
    **Gợi ý:** Không; chỉ tồn tại theo vòng đời Pod.
22. Khi syscall báo EPERM, có nên đổi Unconfined ngay không?  
    **Gợi ý:** Không; điều tra owner, errno/policy/LSM và test trong lab.
23. Khi Pod sandbox không schedule/không start, đọc nguồn gì?  
    **Gợi ý:** Pod Events, RuntimeClass/handler, CRI, CNI/CSI, node support.
24. Khi device plugin inject GPU, cần thêm loại review nào?  
    **Gợi ý:** Driver, passthrough/mediated device, IOMMU, IAM, tenant isolation.
25. Tại sao không suy từ chỉ một benchmark rằng sandbox này tốt nhất?  
    **Gợi ý:** Threat model, environment, overhead, compatibility và evidence khác nhau.
26. Một exception sandbox hợp lệ cần những trường nào?  
    **Gợi ý:** Workload identity, device/syscall, owner, approval, node scope, expiry, bù trừ.
27. Khi có nghi ngờ guest attack, có nên xóa ngay Pod và mọi VM artifacts?  
    **Gợi ý:** Bảo tồn evidence theo IR nhưng xử lý containment ưu tiên đúng mức.
28. Điều kiện nào để đóng nghiệm thu isolation?  
    **Gợi ý:** Intent + runtime proof + syscall/device tests + telemetry coverage + residual risk decision.

## 31. Tài liệu tham khảo

**Kubernetes và Linux isolation**

- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — Runtime handler, scheduling, overhead.
- [Kubernetes — Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — Profile types, syscall filtering và kiểm thử.
- [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Seccomp, UID, Linux capabilities và container security settings.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted, privileged, host namespaces.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce, warn và audit.
- [Kubernetes — Device Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/) — Extended resources và device allocation.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — CNI enforcement và giới hạn.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — EmptyDir, CSI/PVC và hostPath.
- [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — Seccomp syscall filtering.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — Linux capability model.
- [Linux proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) — CapEff/NoNewPrivs/Seccomp fields.
- [strace Project](https://strace.io/) — Syscall tracing, giới hạn môi trường và tooling.

**Sandbox và OCI runtimes**

- [gVisor Documentation](https://gvisor.dev/docs/) — Architecture, Sentry, runtime/platform và observability.
- [gVisor Project](https://github.com/google/gvisor) — Source/releases, compatibility và implementation notes.
- [Kata Containers Project](https://katacontainers.io/) — VM-based containers và runtime architecture.
- [Kata Containers GitHub](https://github.com/kata-containers/kata-containers) — Runtime releases/docs, supported hypervisors và platform specifics.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Container runtime config và Linux devices.
- [Container Device Interface](https://github.com/cncf-tags/container-device-interface) — Device injection specification.

**Giám sát và bảo mật nền tảng**

- [Falco Documentation](https://falco.org/docs/) — Runtime security events và deployment considerations.
- [Cilium Documentation](https://docs.cilium.io/en/stable/) — eBPF/CNI observability (kiểm support theo version).
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Defense in depth cho cluster/Pod.

## 32. Tổng kết và nhiệm vụ áp dụng

**Năm câu hỏi cần trả lời trước khi đánh dấu workload sandbox đạt yêu cầu:**

1. **Sandbox là gì ở cluster này?** Container host-kernel, user-space Sentry hay VM-backed guest? RuntimeClass/handler/version/node nào chứng minh?
2. **Syscall đi qua đâu?** Một lệnh thành công/errno ở app phản ánh lớp nào, và observer nào có thể xác nhận?
3. **Thiết bị nào thật sự được cấp?** `/dev` inventory, device plugins/CDI, guest/host mapping, privileges và passthrough đã được duyệt chưa?
4. **Cảm biến thấy đến đâu?** Host eBPF, guest/Sentry tracing, Kubelet/CRI, CNI/CSI và cloud IAM có coverage/correlation đã thử nghiệm không?
5. **Ai chịu trách nhiệm khi một lớp không quan sát được?** Có owner, compensating controls, exception/expiry và runbook containment/rollback không?

**Bài tập cuối:** chọn một ứng dụng xử lý input giả lập trên cluster lab có RuntimeClass được duyệt. Tạo một phiếu đánh giá gồm PodSpec, image digest, RuntimeClass/handler evidence, syscall lành tính, read-only `/dev` inventory, một test telemetry correlation, bảng device risks, và kết luận **PASS/FAIL/UNKNOWN/EXCEPTION** cho từng lớp. Không thực hiện exploit, raw-device I/O, privileged Pod hoặc host-root tracing để làm bài.

**Ghi nhớ:** Sandbox là **một ranh giới thực thi và quan sát bổ sung**, không phải khẩu hiệu. **Kiểm chứng syscall phải chỉ ra kernel/lớp xử lý và nguồn đo; kiểm chứng thiết bị phải tách đường dẫn nhìn thấy khỏi quyền truy cập; kiểm chứng observability phải đo coverage và blind spots theo runtime.** Chỉ kết luận an toàn khi đã có **cấu hình đúng, handler thực, phép thử lành tính, bằng chứng nhiều tầng, và quyết định rủi ro có người chịu trách nhiệm**.
