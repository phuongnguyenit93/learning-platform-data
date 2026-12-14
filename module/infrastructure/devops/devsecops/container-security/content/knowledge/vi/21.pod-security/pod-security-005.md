# SeccompProfile và tích hợp AppArmor hoặc SELinux

## 1. Tình huống mở đầu: có `securityContext` nhưng Pod vẫn gặp rủi ro

Một API xử lý tài liệu chạy trong Kubernetes. Đội DevSecOps đã triển khai image không có lỗ hổng nghiêm trọng đã biết, chạy tiến trình bằng UID không phải root, tắt privilege escalation và đặt root filesystem ở chế độ chỉ đọc. Tuy nhiên, sau khi ứng dụng bị khai thác qua một lỗ hổng xử lý file, tiến trình vẫn cố thực hiện các thao tác không thuộc nhu cầu nghiệp vụ, như truy cập đường dẫn nhạy cảm hoặc gọi những system call có khả năng thay đổi cấu hình môi trường thực thi.

Đội vận hành đặt câu hỏi: **“Nếu container đã non-root, cần thêm Seccomp, AppArmor hoặc SELinux để làm gì?”**. Câu trả lời nằm ở các lớp kiểm soát khác nhau:

- **Seccomp** giới hạn các *system calls* mà tiến trình được phép yêu cầu từ Linux kernel.
- **AppArmor** là Linux Security Module (LSM), áp chính sách Mandatory Access Control (MAC) lên hoạt động của tiến trình theo profile, thường dựa trên đường dẫn và nhiều loại thao tác.
- **SELinux** là LSM áp chính sách MAC dựa trên **security labels, domain/type, role/user và MCS/MLS** cho các chủ thể và đối tượng.
- **UID/GID, capabilities, namespaces, cgroups và read-only mounts** giải quyết các khía cạnh khác, không thay được hai nhóm kiểm soát trên.

Đặt `seccompProfile: RuntimeDefault` trong PodSpec là bước rất hữu ích, nhưng nó không tự bảo đảm mọi node có cùng profile hay đủ khả năng chống truy cập file trái phép. Một container có SELinux label phù hợp cũng không tự chặn mọi syscall nguy hiểm. Các lớp phải được **kết hợp, kiểm thử và quan sát** trong đúng runtime thực tế.

Bài học này thuộc chương **Bảo vệ Pod** của module **DEVSECOPS_CONTAINER_SECURITY**: bảo vệ container xuyên suốt build, phân phối và chạy workload, từ thiết kế image, SBOM/CVE đến Linux privileges, secrets, chính sách Kubernetes và giám sát runtime. Trọng tâm là thiết kế và xác minh **SeccompProfile kết hợp AppArmor hoặc SELinux**, với thực hành an toàn không yêu cầu thực hiện hành vi khai thác trên host hoặc cluster production.

> **Nguyên tắc:** PodSpec thể hiện cấu hình mong muốn. Bằng chứng bảo vệ hiệu lực phải bao gồm **node/kernel/CRI hỗ trợ**, admission policy, runtime process state và kết quả kiểm thử hành vi. “YAML có trường securityContext” chưa đồng nghĩa với “mọi syscall/file access đều đã bị chặn”.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt Seccomp syscall filtering với AppArmor/SELinux mandatory access controls.
2. Đọc và viết `securityContext.seccompProfile` với `RuntimeDefault`, `Localhost` và `Unconfined` đúng ngữ nghĩa.
3. Giải thích giới hạn của `SeccompDefault`, profile runtime default và custom OCI JSON profiles.
4. Thiết kế `appArmorProfile` trên Pod/container, hiểu `Localhost` profile đã được nạp trên node và sự khác nhau giữa AppArmor enforce/complain mode.
5. Giải thích SELinux domain/type, MCS level, file labels, volume relabeling và `seLinuxOptions` trong Kubernetes.
6. Tích hợp các chính sách với non-root, capabilities, `allowPrivilegeEscalation`, read-only rootfs, mounts, network và Pod Security Admission.
7. Kiểm tra PodSpec hiệu lực và runtime state mà không vô hiệu hóa bảo vệ hay chạy privileged Pod.
8. Phân loại lỗi `EPERM`/`EACCES`/`SIGSYS`/AVC/AppArmor denial theo evidence thay vì đoán.
9. Hoàn thành các lab dùng fixture, kiểm tra metadata read-only và diễn tập canary/incident.
10. Lập checklist triển khai và runbook rollback an toàn có điều kiện.

## 2. Threat model: lớp nào bảo vệ ranh giới nào?

### 2.1. Tác nhân và tài sản

| Tác nhân hoặc tình huống | Mối đe dọa | Cần bảo vệ |
|---|---|---|
| Ứng dụng bị RCE | Gọi syscall ngoài nhu cầu, đọc/ghi file trái phép | Kernel attack surface, dữ liệu trong container/node |
| Thư viện/parser có bug | Thực hiện hành vi bất thường khi xử lý input | Tính toàn vẹn và availability |
| Container có quyền quá rộng | Khai thác capabilities/mounts/host namespaces | Node, các Pods cùng node |
| Writable volume dùng chung | Đọc/ghi file giữa trust domains | PVC/data/secrets |
| Lỗi cấu hình node | Profile vắng mặt hoặc runtime không thực thi | Tính nhất quán của security baseline |
| Ops thay policy để chữa lỗi | Bỏ `seccomp`, `AppArmor` hoặc SELinux enforcement | Blast radius của compromise |
| Cấu hình CI khác runtime | Test pass nhưng Pod chạy trên OS/CRI khác | Khả năng triển khai và compliance |

Một syscall đã được cho phép vẫn có thể thao tác lên file không được phép; một operation file bị AppArmor/SELinux chặn không có nghĩa mọi syscall kernel khác đã được hạn chế.

### 2.2. Ma trận ngắn

| Kiểm soát | Câu hỏi nó giải quyết | Không tự giải quyết |
|---|---|---|
| **Seccomp** | Process có thể gọi syscall nào với tham số mà bộ lọc xét được? | Ý nghĩa file path, HTTP authorization, CVE trong image |
| **AppArmor** | Profile có cho phép process truy cập path/capability/network operation này? | Mọi syscall rủi ro của kernel, mọi path race |
| **SELinux** | Domain/type/MCS labels có cho phép subject tác động lên object không? | Mọi syscall nguy hiểm, business authorization |
| Linux capabilities | Process được cấp tập quyền kernel nào? | Phạm vi tất cả file và tất cả syscall |
| UID/GID/DAC/ACL | User/group có quyền read/write/search file? | MAC policies và kernel syscall surface |
| Namespaces | Process nhìn thấy PID/mount/network/user namespace nào? | Khả năng truy cập khi mounts/capabilities quá rộng |
| Cgroups | Tài nguyên CPU/memory/PIDs được giới hạn ra sao? | Quyền đọc dữ liệu |
| NetworkPolicy | Pod có thể giao tiếp tới đâu theo CNI? | Quyền syscalls và file labels |
| Image signature/SBOM | Artifact có nguồn/phần mềm gì? | Runtime đang bị lạm dụng như thế nào |

### 2.3. Defense-in-depth

~~~mermaid
flowchart TD
  INPUT["Input không tin cậy"] --> APP["Ứng dụng và thư viện trong Pod"]
  APP --> UID["UID/GID + DAC/ACL + no_new_privs"]
  UID --> SC["Seccomp: syscall filter"]
  SC --> MAC["LSM: AppArmor hoặc SELinux policy"]
  MAC --> NS["Namespaces, capabilities, mount flags"]
  NS --> KERNEL["Linux kernel, storage, network"]
  PSA["Admission + Pod Security policy"] --> APP
  NODE["Node/kernel/CRI profile readiness"] --> SC
  NODE --> MAC
  OBS["Events, audit logs, runtime metrics"] --> SC
  OBS --> MAC
~~~

Sơ đồ là mô hình học thuật, không mô tả thứ tự chính xác kernel thực hiện mọi hook: kiểm soát kernel có thể được đánh giá ở những thời điểm/hook khác nhau.

### 2.4. Không xem MAC là sandbox tuyệt đối

Seccomp/AppArmor/SELinux làm giảm attack surface và hạn chế hậu quả khi ứng dụng bị tấn công; chúng không xóa hết lỗ hổng kernel, không ngăn mọi data exfiltration từ file mà app có quyền đọc, và không thay application authorization. Một Pod được cấp `privileged`, host PID/network, hostPath nhạy cảm hoặc container runtime socket có thể làm suy yếu nhiều lớp isolation.

## 3. Seccomp: bộ lọc system calls của Linux

### 3.1. Một system call là gì?

Ứng dụng userspace dùng system calls để yêu cầu kernel mở file, tạo process/thread, map memory, thiết lập socket, quản lý namespace... Seccomp (Secure Computing Mode) cho phép áp một policy ở mức syscall và một số tham số có thể biểu diễn trong bộ lọc, thường qua **seccomp-BPF**.

~~~text
Ứng dụng gọi syscall
       ↓
Seccomp filter kiểm tra syscall number/arguments
       ↓
ALLOW / ERRNO / KILL / TRAP / TRACE / LOG / USER_NOTIF...
       ↓
Nếu được đi tiếp: kernel tiếp tục kiểm tra permissions, LSM...
~~~

Seccomp không hiểu nội dung chuỗi pathname mà syscall truyền qua con trỏ userspace theo cách một file policy đầy đủ hiểu path. Một filter chỉ biết `openat` được gọi không tự biết file đang là `/run/secrets/token` hay `/tmp/notes.txt`.

### 3.2. Kết quả kiểm soát thường gặp

| Action ở Linux seccomp | Khái quát | Điểm lưu ý |
|---|---|---|
| `SCMP_ACT_ALLOW` | Cho syscall tiếp tục | MAC/DAC/capabilities vẫn có thể chặn sau đó |
| `SCMP_ACT_ERRNO` | Trả về một errno (thường `EPERM` nếu cấu hình) | App thường thấy `Operation not permitted` |
| `SCMP_ACT_KILL_PROCESS` / `KILL_THREAD` | Kết thúc process/thread theo policy | Có thể ghi nhận `SIGSYS` hoặc signal-related status tùy action |
| `SCMP_ACT_TRAP` | Phát `SIGSYS` để xử lý theo cơ chế trap | Dùng sai có thể khiến app crash |
| `SCMP_ACT_LOG` | Ghi nhận theo cấu hình hỗ trợ | Không dùng LOG đồng nghĩa block |
| `SCMP_ACT_TRACE` / `USER_NOTIF` | Hành vi tracing/notification nâng cao | Cần hiểu thiết kế đặc quyền/monitor; không mặc định bảo vệ toàn diện |

Không viết tài liệu production hứa rằng **mọi** syscall bị từ chối đều cho exit code 159 hoặc `SIGSYS`. Với `ERRNO`, syscall có thể trả `-1, errno=EPERM` và app vẫn sống; với kill/trap thì kết quả khác.

### 3.3. Syscall filter không kiểm tra business operation

Nếu process được phép dùng `read`/`write` để phục vụ API, nó cũng có thể đọc/ghi dữ liệu mà file descriptor đã được cấp quyền mở. Phải phối hợp file access policies (AppArmor/SELinux), file ownership và hạn chế API/authorization.

## 4. Kubernetes `seccompProfile`: ba lựa chọn

### 4.1. Cú pháp

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

`seccompProfile` có thể nằm ở `spec.securityContext` (Pod-level) hoặc `spec.containers[*].securityContext` / `initContainers[*]`; container-level field ghi đè giá trị Pod-level của chính container đó. Ephemeral containers có securityContext riêng theo API.

### 4.2. Ý nghĩa từng `type`

| Type | Hành vi | Chính sách đề xuất |
|---|---|---|
| `RuntimeDefault` | Dùng default seccomp profile của container runtime trên node | Baseline ưu tiên cho workload Linux thông thường |
| `Localhost` | Dùng JSON profile có sẵn trên **node**, được kubelet/CRI truy cập theo path cấu hình | Dùng khi runtime default không đáp ứng yêu cầu và đã audit/deploy canary |
| `Unconfined` | Không áp seccomp filter cho container | Không dùng trong baseline; ngoại lệ chỉ sau risk approval |

Với `Localhost`, cung cấp thêm `localhostProfile` là đường dẫn **tương đối** dưới root seccomp profile của kubelet (thường `<kubelet-root-dir>/seccomp`). Không đặt một path host tùy ý hoặc HTTP URL vào field này. Với `RuntimeDefault`/`Unconfined`, không khai báo `localhostProfile`.

### 4.3. Ưu tiên Pod và container

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-seccomp-precedence
  namespace: training
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
      securityContext:
        seccompProfile:
          type: RuntimeDefault
~~~

Image reference là placeholder, mẫu này không chạy khi chưa thay digest. Container `api` nêu rõ type, dù có thể kế thừa từ Pod. Khi nhiều container, cần kiểm tra **tất cả regular/init/ephemeral containers**, không chỉ app chính.

### 4.4. Default vắng mặt không đồng nghĩa RuntimeDefault mọi node

Nếu Pod không chỉ rõ seccomp profile, kubelet có thể dùng `Unconfined` khi chưa bật **SeccompDefault**; khi kubelet `seccompDefault` được bật, kubelet có thể áp `RuntimeDefault` cho workloads không khai báo loại khác. Tính năng defaulting ổn định từ Kubernetes v1.27 nhưng phải được **bật/cấu hình trên node tương ứng**; không suy cluster version tự động bật trên mọi worker. `RuntimeDefault` không đồng nhất giữa containerd/CRI-O và các runtime versions.

### 4.5. `privileged` và seccomp

Kubernetes tài liệu nêu container `privileged: true` không thể được áp seccomp như workload thông thường; privileged containers chạy `Unconfined` theo runtime semantics. Không chọn `privileged` làm workaround khi seccomp khiến app lỗi.

## 5. `SeccompDefault` và tính nhất quán của node

### 5.1. Mục đích

`SeccompDefault` là khả năng kubelet dùng runtime's default seccomp profile khi PodSpec không chỉ rõ profile khác, thay vì bỏ lọc. Nhưng:

- Node A bật, node B không bật → cùng YAML có thể thực thi khác nhau.
- CRI/runtime upgrades có thể đổi default syscall allowlist.
- Một app hợp lệ có thể fail khi profile mới chặn syscall nó cần.
- PSA/admission vẫn phải quy định profile được phép; không nhầm kubelet default với field explicit trong spec.

### 5.2. Kiểm tra node trước rollout

Platform cần inventory:

~~~text
Node pool / OS / kernel:
Kubernetes / kubelet version:
CRI runtime and version:
Seccomp kernel support:
Kubelet SeccompDefault setting:
AppArmor/SELinux availability:
Localhost profile presence/version:
Pod Security Admission labels:
Monitoring/audit access:
~~~

Không thay cấu hình kubelet hoặc restart daemon trên node production chỉ để thực hiện lab bài học.

### 5.3. Triển khai theo canary

Quy trình phù hợp:

1. Đọc syscall requirements của ứng dụng (và init/sidecars).
2. Chạy integration tests với explicit `RuntimeDefault` trong môi trường tương đương node production.
3. Canary một số Pods/nodes, so sánh error rate, restarts và seccomp denials.
4. Nếu cần custom profile, audit syscall thật, minimal permission, cung cấp trên **tất cả target nodes**.
5. Đánh giá rollout/rollback, không dùng `Unconfined` như phản xạ đầu tiên.

## 6. Custom seccomp `Localhost`: thiết kế, phân phối và giới hạn

### 6.1. OCI seccomp JSON

Một profile tùy chỉnh thường theo cấu trúc OCI Linux seccomp với `defaultAction`, `architectures` và danh sách `syscalls`/actions. Ví dụ **schema minh họa, không chạy**:

~~~json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {"names": ["read", "write", "exit", "exit_group"], "action": "SCMP_ACT_ALLOW"}
  ]
}
~~~

Ví dụ này **quá chặt để chạy một ứng dụng thực**, thiếu hàng loạt syscalls cho loader, memory, threads, socket và runtime. Mục đích chỉ để nhận diện cấu trúc JSON, không cài làm default cluster profile.

### 6.2. Vì sao không bắt đầu bằng profile ví dụ

Một executable bình thường có thể cần `mmap`, `mprotect`, `futex`, `rt_sigaction`, `openat`, `newfstatat`, `clock_gettime`, `epoll_wait`... Khi chặn nhầm, app có thể crash trước khi in log. Syscall names/architectures và arguments cần được xem theo kernel/architecture/runtime thật, không sao chép danh sách từ một ví dụ web.

### 6.3. Tham chiếu profile node

~~~yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/approved-api-v3.json
~~~

Ở mô hình root dir mặc định, file node thường nằm dưới `/var/lib/kubelet/seccomp/profiles/approved-api-v3.json`; **đường dẫn chính xác phụ thuộc kubelet `--root-dir` và cấu hình node**. Không dựa vào đường dẫn này để mount host filesystem vào Pod; profile phải được node platform phân phối qua quy trình quản trị hợp lệ.

### 6.4. Những điều phải kiểm soát

- Profile được review, versioned, integrity-checked và phân phối đồng đều.
- Xác minh architecture (amd64/arm64) và syscall differences.
- Thử cho ứng dụng, init containers, sidecars, Job/cron và startup probes.
- Kiểm tra lifecycle sau runtime/OS upgrade.
- Không dùng `SCMP_ACT_ALLOW` mặc định rộng nếu policy yêu cầu denylist/allowlist nghiêm ngặt.
- Dùng `ERRNO`/LOG mode trong thử nghiệm có kiểm soát để thu tín hiệu, tránh kill hàng loạt do policy lỗi.
- Có rollback ưu tiên **profile đã duyệt trước**, không bật Unconfined tùy tiện.

## 7. Quan sát và xây dựng syscall policy không gây nguy hiểm

### 7.1. Syscall discovery trong môi trường cô lập

Trong một cluster lab hoặc container dev được phê duyệt, đội nền tảng có thể dùng telemetry từ runtime, tracing và `strace` hoặc eBPF/audit tool được quản lý để hiểu syscall usage. **Không** chạy công cụ tracing đặc quyền trên node người khác hoặc gắn PID production để làm bài học.

Chỉ ghi tên syscall, process/workload identity, errno và thời điểm theo mức tối thiểu. Arguments có thể chứa đường dẫn nhạy cảm, socket endpoints hoặc dữ liệu mang tính cá nhân. Cần redaction và quyền truy cập audit.

### 7.2. Quan sát không đồng nghĩa allowlist đầy đủ

Một tập trace ngắn không quan sát thấy `clone3`, `io_uring_setup` hoặc syscall hiếm không chứng minh ứng dụng sẽ không bao giờ cần nó. Code paths khác, tải cao, GC, TLS, DNS, signal handlers, runtime upgrades hay kiến trúc khác đều có thể kích hoạt syscall mới.

Nên kết hợp:

1. Runtime default baseline.
2. Threat modeling về syscalls thực sự rủi ro.
3. Test suite chức năng, hiệu năng và failure paths.
4. Tracing/telemetry có giới hạn và dữ liệu đại diện.
5. Staged deny policy/canary với rollback.

### 7.3. Chú ý tập syscall theo kiến trúc

Syscall numbers thay đổi giữa `x86_64`, `aarch64` và các ABI. OCI seccomp có `architectures`; không tin rằng profile test trên laptop amd64 sẽ chạy giống hệt trên ARM nodes. Kiểm tra cả binary image manifest platform và scheduler/node placement.

### 7.4. Không thử syscall nguy hiểm trên host production

Các syscalls có thể ảnh hưởng namespaces, mounts, kernel interfaces hoặc process tracing không nên được gọi cố ý để chứng minh “đã bị chặn” trong production. Dùng test fixture, audit log tổng hợp hoặc sandbox lab được cấp phép; không dùng `--privileged` hay `CAP_SYS_ADMIN` để chạy “bản đối chứng”.

## 8. AppArmor: policy theo chương trình và đường dẫn

### 8.1. AppArmor là gì?

AppArmor là Linux Security Module cung cấp Mandatory Access Control theo **profile** gắn với chương trình/process context. Chính sách có thể giới hạn truy cập file/path, capability, IPC, network và một số hoạt động khác theo kernel/AppArmor features và profile syntax. AppArmor không thay seccomp syscall allowlist.

~~~text
Process app:
  seccomp → syscall nào được gọi?
  AppArmor → thao tác/path/capability nào trong profile được phép?
  DAC/ACL → user/group hiện tại có quyền file không?
~~~

### 8.2. AppArmor modes

| Mode | Ý nghĩa | Lưu ý |
|---|---|---|
| Enforce | Chặn operations không được phép theo profile và có thể log denial | Dùng cho policy đã thử/được duyệt |
| Complain | Ghi nhận policy violations thay vì chặn một số loại violations | Phù hợp giai đoạn học policy; không là bảo vệ tương đương enforce |
| Unconfined | Không áp AppArmor profile hạn chế cho process theo cấu hình này | Không dùng mặc định cho Pod cần confinement |

Tên/profile mode thường được xem qua `/proc/<pid>/attr/current` hoặc công cụ AppArmor trên node khi có quyền. Một profile có thể được thiết kế `complain` trong lúc CI test; **không thể gọi “enforce” chỉ vì PodSpec ghi Localhost** nếu node đã load profile ở complain mode.

### 8.3. Đường dẫn có ngữ cảnh

Một profile cho phép read ở `/etc/app/**` có thể vẫn chặn file ở `/run/credentials/**` dù process UID có DAC permission. Ngược lại, một profile cho phép path nhất định **không** khiến file tự readable nếu DAC/ACL/SELinux khác chặn.

Path-based restrictions cần review symlinks, mount namespace, bind mounts và file operations. Không dùng AppArmor thay authorization theo tenant/object ID.

### 8.4. Phụ thuộc nền tảng

AppArmor phải được hỗ trợ và bật ở kernel/LSM trên node. Các container runtimes cũng phải hỗ trợ gắn profile đúng. Một cluster chỉ có Windows workers hoặc Linux nodes không bật AppArmor không thể áp một AppArmor policy theo cách tương tự; phải thiết kế node pool và admission behavior theo thực tế.

## 9. Kubernetes `appArmorProfile`: RuntimeDefault và Localhost

### 9.1. Field hiện hành

Kubernetes hỗ trợ cấu hình:

~~~yaml
securityContext:
  appArmorProfile:
    type: RuntimeDefault
~~~

Trên các Kubernetes phiên bản mới, `appArmorProfile` có thể đặt ở Pod-level `spec.securityContext` và container-level `securityContext`. Giá trị container-level ghi đè cấu hình Pod-level. API này thay thế việc phụ thuộc vào **legacy beta annotations** ở các phiên bản cũ (trước Kubernetes v1.30). Với clusters cũ, cần đọc tài liệu của phiên bản đó, không trộn hai cơ chế mù quáng.

### 9.2. Các loại

| Type | Mô tả | Điều kiện |
|---|---|---|
| `RuntimeDefault` | AppArmor default profile của runtime/node | Kernel AppArmor và runtime support; explicit setting có thể khiến Pod không được chạy khi node không hỗ trợ |
| `Localhost` | AppArmor profile được **nạp sẵn** trên host/node | `localhostProfile` chính là tên profile, không phải path OCI JSON |
| `Unconfined` | Không áp AppArmor confinement | Tránh trong Baseline/Restricted security policy |

**Điểm khác với seccomp:** `seccompProfile.Localhost.localhostProfile` là **đường dẫn tương đối của JSON profile** trong kubelet seccomp root; `appArmorProfile.Localhost.localhostProfile` là **tên AppArmor profile đã load trên node**. Không thể thay đổi hai giá trị này cho nhau.

### 9.3. Ví dụ explicit AppArmor RuntimeDefault

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-baseline
  namespace: training
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: registry.example.invalid/training/web@sha256:VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Không apply nguyên mẫu** vì image digest giả và môi trường chưa được xác minh. Trên node không hỗ trợ AppArmor, việc chỉ rõ AppArmor `RuntimeDefault` có thể làm Pod không được admit/chạy; không nên âm thầm đổi `Unconfined` để “cứ chạy được”.

### 9.4. Ví dụ Localhost

~~~yaml
spec:
  securityContext:
    appArmorProfile:
      type: Localhost
      localhostProfile: approved-api-v2
~~~

`approved-api-v2` là tên giả; muốn chạy thật, profile phải được platform nạp vào kernel trên **mọi node có thể schedule Pod**. Không được kỳ vọng kubelet tự tải profile từ một registry chỉ vì tên xuất hiện trong PodSpec.

### 9.5. Kiểm tra profile áp dụng

Trong Pod lab có tiện ích `cat` và quyền exec phù hợp:

~~~bash
# READ-ONLY; chỉ với Pod lab được sở hữu/cấp quyền.
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  cat /proc/1/attr/current
~~~

Output có thể hiển thị tên profile và mode, ví dụ `cri-containerd.apparmor.d (enforce)`. **Tên thực tế khác nhau** theo runtime. Nếu `/proc/1/attr/current` không khả dụng, ghi `NOT_EXECUTED` và kiểm tra qua node-level observability được platform cung cấp; không cài privileged debug container.

## 10. AppArmor custom profile: phân phối và vòng đời

### 10.1. Mẫu policy dùng để đọc hiểu

~~~text
# APPARMOR POLICY SKETCH — không phải file production hoàn chỉnh.
profile approved-api-v2 flags=(attach_disconnected) {
    #include <abstractions/base>
    /app/** r,
    /run/credentials/** r,
    /tmp/** rw,
}
~~~

Đây là **phác thảo cấu trúc**; syntax, includes và đường dẫn phụ thuộc AppArmor version, profiles đã load và workload thực. Chưa đủ để chạy app thật (thiếu network, libraries, procfs...), có thể chặn những operations hợp lệ hoặc tạo lỗi. Không yêu cầu copy vào `/etc/apparmor.d` hay reload profile trên host.

### 10.2. Chính sách theo service

Một batch worker chỉ cần đọc `/app/input` và ghi `/work/output` thường có nhu cầu khác HTTP server phải bind socket và đọc TLS certificate. “Một profile Localhost cho cả cluster” dễ quá rộng hoặc quá chặt. Xây policy theo threat model, workload ownership và test evidence.

### 10.3. Provisioning

Platform team thường quản lý profile bằng node image, configuration management hoặc một operator **được duyệt** có quyền phù hợp. Các bước:

1. Review profile source (diff/code-owner).
2. Kiểm tra syntax và compatibility trên node thử.
3. Load profile với tên versioned.
4. Kiểm tra enforce mode cùng profile hash/version.
5. Label/schedule Pod tới node pool đã có profile.
6. Canary rồi mở rộng rollout.
7. Retire version cũ sau khi không còn workload dùng.

**Không** để ứng dụng tự load profile bằng quyền root trong Pod, vì một workload không đáng tin không nên có quyền điều khiển LSM của host.

### 10.4. Profile không có sẵn

Một Pod yêu cầu `type: Localhost` nhưng node chưa load tên profile có thể bị từ chối chạy hoặc stuck khi container creation. Triage từ Pod events/kubelet/CRI thay vì tắt toàn bộ AppArmor trên node. Node readiness/profile inventory là điều kiện cần trước khi schedule.

### 10.5. Legacy AppArmor annotations

Trên một số Kubernetes phiên bản cũ, annotations như `container.apparmor.security.beta.kubernetes.io/<container-name>` được dùng. Trên versions hỗ trợ `appArmorProfile` field, ưu tiên API hiện hành và kiểm tra precedence/deprecation. Không tự duy trì hai nguồn cấu hình mâu thuẫn.

## 11. SELinux: Mandatory Access Control dựa trên labels

### 11.1. Thay vì path, SELinux nhìn security context

SELinux (Security-Enhanced Linux) dùng **labels/contexts** gắn với process và các objects, với các thành phần thường thấy:

~~~text
SELinux context:
  user : role : type : level
  system_u : system_r : container_t : s0:c123,c456
~~~

Trong container-enabled Linux distribution, một process thường có domain/type như `container_t` và file container/volume có thể mang label như `container_file_t`, nhưng **không coi các tên này là hằng số toàn mọi bản phân phối**. Lớp MCS có thể dùng categories để tách các containers/Pods.

### 11.2. Các kiểm tra đồng thời

Giả sử process là UID 10001 và file có mode 0644:

- DAC có thể cho phép UID đó đọc file.
- SELinux có thể **từ chối** nếu process domain không được phép truy cập object type/MCS.
- Seccomp có thể chặn syscall trước khi file access xảy ra.
- Mount read-only có thể chặn write dù SELinux cho phép.

Vì vậy, lỗi `Permission denied` không tự chứng minh nguyên nhân SELinux, cũng không tự chứng minh app thiếu `chmod 777`.

### 11.3. Enforcing, permissive và disabled

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Enforcing | SELinux thực thi policy, các denial được áp theo rules | Mục tiêu production khi hệ điều hành hỗ trợ |
| Permissive | Phần lớn violations được log thay vì chặn | Có thể hữu ích để chẩn đoán/test theo change approval |
| Disabled | SELinux enforcement không hoạt động | Không phải phương pháp chữa mọi permission lỗi |

Không đề xuất `setenforce 0`, sửa `/etc/selinux/config` hay disable SELinux trên production để chạy lab. Nếu cần kiểm thử policy, platform có thể dựng node riêng theo change-control.

### 11.4. SELinux khác AppArmor

AppArmor thường mô tả quyền dựa trên pathname/profile, còn SELinux type enforcement liên kết process domain và label của object. Do đó cùng tên đường dẫn có thể dẫn tới objects có labels khác, và một file chuyển vị trí có thể giữ label không như người vận hành dự kiến. Cần kiểm tra context bằng tooling thích hợp thay vì chỉ suy từ `ls -l`.

## 12. Kubernetes `seLinuxOptions` và label của Pod

### 12.1. Trường cấu hình

~~~yaml
spec:
  securityContext:
    seLinuxOptions:
      level: "s0:c123,c456"
~~~

Đây là **mẫu giải thích cú pháp**, không phải khuyến nghị gán MCS level `s0:c123,c456` cố định cho mọi Pod. Nếu nhiều Pods cùng sử dụng một MCS level mà hệ thống dựa vào MCS để tách dữ liệu, isolation có thể bị suy yếu. Trong môi trường container SELinux được quản lý, runtime thường chọn level/MCS phù hợp; chỉ override sau khi platform đánh giá nhu cầu và kiểm soát uniqueness.

### 12.2. Những field trong `seLinuxOptions`

| Field | Ý nghĩa | Cách dùng |
|---|---|---|
| `user` | SELinux user | Thường để runtime/OS default; PSS Baseline hạn chế custom |
| `role` | SELinux role | Thường để default, tránh tự đặt `system_r` không có lý do |
| `type` | Domain/type cho container process | Chỉ chọn type được distro và Pod Security Standards cho phép |
| `level` | SELinux MLS/MCS level | Quan trọng khi volume/Pod cần cùng context; phải được quản trị |

Pod-level `seLinuxOptions` có thể tác động tới container và volume theo khả năng Kubernetes/runtime; container-level securityContext cũng có trường riêng. Khi khác nhau giữa các containers và một shared volume, cần kiểm tra **xung đột labels/MCS** và behavior thực tế, không chỉ so hai chuỗi YAML.

### 12.3. Pod Security Standards hạn chế custom SELinux types

Pod Security Standards (PSS) quy định các loại SELinux types được phép trong Baseline/Restricted tùy phiên bản, ví dụ `container_t`, `container_init_t`, `container_kvm_t`, và `container_engine_t` ở các phiên bản hỗ trợ. Custom `user`/`role` thường không được phép ở policy tương ứng. **Danh sách chính xác phụ thuộc phiên bản PSS được cluster chọn**, nên kiểm tra với `pod-security.kubernetes.io/*-version` và documentation.

### 12.4. Không chép y nguyên context host vào Pod

Nếu `ps -eZ` trên host hiển thị một process type hoặc `ls -Z` cho thấy label của directory, điều đó không có nghĩa cần copy `user:role:type:level` vào tất cả Pods. Có thể gây:

- Từ chối admission vì type/user/role không hợp policy.
- Không mount được volume do level không khớp.
- Đưa các Pods không liên quan vào cùng MCS category.
- Mất portability khi scheduling tới node pool/OS khác.

Tốt hơn là dùng runtime/platform mặc định, chỉ khai báo những fields cần theo use case và verify bằng hiệu lực cuối cùng.

## 13. SELinux và volumes: permission không chỉ có UID/GID

### 13.1. File mode cho phép nhưng SELinux từ chối

Giả sử PVC volume có file `/data/report.json` thuộc UID 10001, mode `0640`, group của container đúng. Linux DAC có thể cho phép đọc, nhưng SELinux type/MCS label của file không tương thích với process domain, dẫn đến `EACCES` và AVC denial. Đổi `chmod 777` không giải quyết MAC mismatch.

### 13.2. Relabel behavior

Kubernetes và container runtime có thể relabel volume theo `seLinuxOptions`/storage driver hỗ trợ. Một số volumes được gán label bằng recursive relabel, trong khi các phiên bản Kubernetes mới có thể tận dụng mount options như `-o context=<label>` khi CSI/volume plugin hỗ trợ và feature configuration phù hợp.

**Không khẳng định mọi CSI driver hỗ trợ mount-based relabel.** Cần xét:

- Kubernetes/kubelet version, feature flags.
- CSI driver và `CSIDriver.spec.seLinuxMount` capability khi liên quan.
- Volume access modes và cách mount.
- Pod/container `seLinuxOptions` / MCS level.
- Thời gian attach/mount/relabel của volume chứa nhiều files.
- Scheduling vào nodes có SELinux/CRI policies tương thích.

Một thay đổi SELinux volume labeling có thể ảnh hưởng thời gian startup và chia sẻ volume. Cần thử trên staging và theo dõi sự cố concurrent mounts/label conflicts.

### 13.3. Shared PVC và MCS

Hai Pods muốn dùng cùng một PVC phải có security context tương thích với storage backend và SELinux policy. Nếu mỗi Pod có MCS category khác và backend/driver không cho phép chia sẻ phù hợp, file permission có thể fail dù POSIX mode đúng.

Đừng tự áp cùng `level` cho mọi Pod chỉ để mount chạy được: điều này có thể phá isolation. Phải xem mô hình sở hữu dữ liệu, AccessMode, SELinux mount labeling và platform-approved sharing pattern.

### 13.4. Docker bind mount `:z` và `:Z` chỉ là một tình huống riêng

Một số runtime/container CLI trên SELinux hosts hỗ trợ các mount options để relabel dữ liệu cho shared/private use, thường có cú pháp `:z` / `:Z`. Tuy nhiên chúng có thể **thay nhãn file trên host**; không chạy tùy tiện trên `/home`, `/etc` hoặc thư mục production. Ngữ nghĩa Docker/Podman và storage backend có thể khác; không sao chép trực tiếp options vào Kubernetes YAML nếu API/CSI không hỗ trợ.

### 13.5. Node chưa bật SELinux

Trường `seLinuxOptions` trong PodSpec không tự kích hoạt SELinux ở kernel. Trên node không có SELinux support/enforcement, cấu hình có thể không tạo ra MAC protection như kỳ vọng. Đó là lý do **runtime verification và phân loại node pool** quan trọng hơn kiểm tra YAML đơn lẻ.

## 14. Phối hợp Seccomp và AppArmor/SELinux: intersection of permissions

### 14.1. Ví dụ đọc secret qua filesystem

Một process đã được cấp khả năng gọi `openat` bởi seccomp profile vẫn phải qua:

- Quyền đọc file theo UID/GID/DAC/ACL.
- AppArmor path rules **hoặc** SELinux domain/type/MCS rules.
- Mount flags (read-only, noexec, nosuid...) và namespace constraints.
- Các kiểm soát khác nếu distro/kernel/cgroup/LSM hỗ trợ.

Nếu AppArmor cho phép đọc `/run/credentials/key.pem`, nhưng UID không có quyền read, thao tác vẫn fail. Nếu SELinux type không tương thích, thao tác cũng có thể fail dù DAC cho phép.

### 14.2. Ví dụ syscall bị seccomp chặn

Một process không cần `mount` syscall trong runtime container API. Nếu seccomp policy chặn syscall, AppArmor/SELinux có allow rule cũng **không tự cho phép** gọi vượt qua seccomp. Ngược lại, nếu seccomp cho `mount` đi tiếp, kernel vẫn có thể chặn vì thiếu capability hoặc vì LSM policy.

### 14.3. Permission decision không phải phép “hợp”

Các lớp thường hoạt động theo mô hình **nhiều kiểm tra phải đều cho phép**, chứ không phải “một lớp allow là đủ”. Tuy vậy không được diễn giải như một toán tử logic đơn giản trong mọi corner case: syscall semantics, LSM stacking và kernel callbacks phức tạp. Cần test operation thực tế trên môi trường được quản trị.

### 14.4. AppArmor và SELinux có thể cùng tồn tại không?

Linux Security Module stacking phụ thuộc kernel build, cấu hình LSM order và tính năng/version. Nhiều Linux distributions dùng AppArmor **hoặc** SELinux làm policy MAC chính; không giả định có thể bật cả hai đầy đủ trên mọi node. Trong thực tế triển khai:

- **Seccomp + AppArmor** trên nodes hỗ trợ AppArmor.
- **Seccomp + SELinux** trên nodes hỗ trợ SELinux.
- Thêm DAC, capabilities, namespaces, read-only filesystems, admission, network policies và monitoring.

Không bắt buộc tất cả nodes phải bật hai LSM cùng lúc để đạt defense-in-depth.

## 15. Lựa chọn stack theo node pool và OS

### 15.1. Ma trận triển khai

| Node/Runtime | Seccomp | AppArmor | SELinux | Quyết định |
|---|---|---|---|---|
| Linux có AppArmor enforce | RuntimeDefault/custom | RuntimeDefault/Localhost | Có thể không dùng | Kiểm tra cả hai profiles |
| Linux có SELinux enforcing | RuntimeDefault/custom | Có thể không dùng | Domain/type/MCS | Kiểm tra labels và AVC denials |
| Linux không bật LSM MAC cần thiết | Có thể có seccomp | Không bảo đảm | Không bảo đảm | Không schedule workload yêu cầu MAC tới node đó |
| Windows containers | Linux seccomp không áp dụng như vậy | Không | Không | Dùng Windows-specific security model |
| Mixed amd64/arm64 nodes | Syscall ABI khác | Profiles phụ thuộc node | Policies phụ thuộc distro | Pin platform/compatibility tests |
| Nodes có custom Localhost profiles | Phải có JSON files | Phải có profile đã load | Type/label policy phải tương thích | Cần provisioning/scheduling constraints |

Đừng dùng một PodSpec có `appArmorProfile: RuntimeDefault` như bằng chứng rằng node SELinux-only đã cung cấp AppArmor enforcement.

### 15.2. Scheduling và labels

Nếu một workload phụ thuộc custom AppArmor/Localhost profile, platform có thể vận hành node pool đã cài profile và thiết kế node affinity/scheduling constraints. Node labels phải thuộc miền quản trị tin cậy, tránh cho workload kém tin cậy tự gắn “profile-ready=true” qua quyền cập nhật Node objects.

Ví dụ fragment minh họa:

~~~yaml
spec:
  nodeSelector:
    security.example.invalid/apparmor-approved-v2: "true"
~~~

Label `security.example.invalid/apparmor-approved-v2` là **placeholder**, không tự xác minh profile thực sự được load. Trước release, controller/platform cần đối chiếu image/node configuration, audit profile version và node readiness. Đừng tự sửa labels trên node production khi chưa được giao quyền.

### 15.3. Khi node replacement/upgrade

Custom profiles cần được tái triển khai khi node được thay/upgrade. Hệ thống tự scale nodes nếu không có bootstrap/provisioning đảm bảo profile availability sẽ gây Pod stuck hoặc, khi policy fallback sai, làm mất bảo vệ. Test với node mới và scale-out trong staging trước.

## 16. Ví dụ Pod hardening với Seccomp + AppArmor

### 16.1. Deployment minh họa

~~~yaml
# TEMPLATE: image digest giả, chưa tạo Namespace/Service; KHÔNG apply trực tiếp.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-aa-baseline
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-aa-baseline
  template:
    metadata:
      labels:
        app: api-aa-baseline
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
        appArmorProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
            sizeLimit: 16Mi
~~~

### 16.2. Vì sao từng trường có mặt?

- `seccompProfile: RuntimeDefault` hạn chế syscall theo CRI.
- `appArmorProfile: RuntimeDefault` áp AppArmor runtime profile khi node hỗ trợ và cấu hình được thực thi.
- `runAsNonRoot` và UID/GID 10001 giảm quyền process theo DAC.
- `capabilities.drop: ["ALL"]` loại bỏ Linux capabilities không cần thiết.
- `allowPrivilegeEscalation: false` kiểm soát `no_new_privs` theo runtime semantics.
- `readOnlyRootFilesystem: true` chặn writes lên rootfs, nhưng `emptyDir` `/tmp` vẫn là writable.
- `automountServiceAccountToken: false` tránh credential API khi app không cần.

Không có trường nào thay **application authentication/authorization, TLS, data encryption, image verification, secret management và NetworkPolicy**.

### 16.3. Những tình huống cần bổ sung

Một API cần bind cổng thấp có thể cần điều chỉnh port hoặc capability `NET_BIND_SERVICE` theo policy, nhưng không cấp `CAP_SYS_ADMIN`. Một app phải ghi file tạm phải dùng volume rõ ràng thay vì bật writable rootfs. Một workload cần Kubernetes API có thể cần ServiceAccount token và RBAC riêng, không nên xóa token vô điều kiện.

## 17. Ví dụ Pod hardening với Seccomp + SELinux

### 17.1. Template an toàn về ý tưởng

~~~yaml
# TEMPLATE: SELinux runtime tự cấp nhãn thích hợp; không hardcode MCS.
apiVersion: v1
kind: Pod
metadata:
  name: api-selinux-baseline
  namespace: training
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
      image: registry.example.invalid/training/api@sha256:VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 64Mi
~~~

Mẫu cố ý **không đặt `seLinuxOptions`** vì trong nhiều triển khai SELinux-enabled, container runtime/platform gán process/file labels và MCS an toàn theo cấu hình node. Đội nền tảng phải kiểm tra SELinux đang enforcing và Pod/volume labels được áp thực sự. Đừng nghĩ “không có `seLinuxOptions` là SELinux tắt”.

### 17.2. Khi cần custom level

Với trường hợp storage policy/CSI được platform quản trị yêu cầu shared label, có thể xem xét:

~~~yaml
# CHỈ MINH HỌA field, MCS LEVEL NÀY KHÔNG phải giá trị nên sao chép.
securityContext:
  seLinuxOptions:
    level: "s0:c123,c456"
~~~

MCS level phải được quản lý tránh collisions; không đặt cùng level cho Pods khác trust domain. SELinux labels của PV/volume cần được kiểm tra trong môi trường thật và theo tài liệu CSI/OS version.

### 17.3. Điều kiện tương thích

SELinux volume relabel, CSI driver, volume sharing và node kernel policy phải phối hợp. Với CSI driver không hỗ trợ một mount labeling mode, kubelet/container runtime có thể dùng cách khác hoặc gặp lỗi. Không tự chạy `chcon -R` trên shared PVC để ép mọi Pods đọc được.

## 18. Pod Security Admission và Pod Security Standards

### 18.1. Policy levels

Kubernetes Pod Security Standards mô tả ba mức **Privileged**, **Baseline** và **Restricted**. Pod Security Admission (PSA) có thể thực thi theo namespace labels ở các chế độ `enforce`, `audit` và `warn`. PSS định nghĩa **ràng buộc API**; PSA không thay việc node thật có AppArmor/SELinux enforcement hay không.

| Level | Mục đích | Phù hợp |
|---|---|---|
| Privileged | Ít ràng buộc, dành cho workload hệ thống cần quyền đặc thù | Chỉ khi được duyệt và cô lập |
| Baseline | Chặn những cấu hình rõ ràng nguy hiểm, vẫn hỗ trợ ứng dụng phổ biến | Mức tối thiểu cho nhiều namespaces |
| Restricted | Hardening mạnh hơn cho workload ít đặc quyền | Ưu tiên cho application thông thường khi tương thích |

### 18.2. Những điểm liên quan Seccomp/AppArmor/SELinux

Theo PSS cho Linux workloads trong các phiên bản Kubernetes hiện đại:

- **Baseline:** không cho vô hiệu AppArmor bằng `Unconfined` theo các trường bị kiểm soát; hạn chế SELinux type/user/role; hạn chế profile cấu hình không an toàn.
- **Restricted:** yêu cầu Seccomp explicit `RuntimeDefault` hoặc `Localhost` (có thể đặt Pod-level hoặc đủ mọi containers) và không cho `Unconfined`.
- **Restricted:** thường yêu cầu non-root, `allowPrivilegeEscalation: false`, drop ALL capabilities, hạn chế host namespaces/volumes, theo version.
- SELinux permitted types và sysctls danh sách được cập nhật theo PSS version.

**Quan trọng:** PSA chỉ kiểm tra PodSpec theo tiêu chuẩn; custom seccomp JSON hay AppArmor profile name có thể vẫn **quá rộng** mà API fields hợp lệ. Phải kiểm tra nội dung profile và readiness trên node.

### 18.3. Namespace labels ví dụ

~~~yaml
# TEMPLATE quản trị namespace; không thay đổi production namespace để lab.
apiVersion: v1
kind: Namespace
metadata:
  name: training-restricted
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

Trong production, cân nhắc **pin PSS version** thay vì `latest` để tránh thay đổi hành vi không dự đoán khi upgrade. `latest` trong ví dụ chỉ để minh họa format; namespace governance và upgrade strategy thuộc platform team.

### 18.4. `warn/audit` không phải enforce

`warn` cung cấp cảnh báo cho người dùng khi tạo/sửa workload; `audit` ghi kết quả audit, nhưng chỉ `enforce` của PSA từ chối request không đạt theo chính sách tương ứng. Không báo “policy đã chặn” khi namespace chỉ có `warn`/`audit`. Cần admission control khác nếu tổ chức yêu cầu chặn các trường sâu hơn, như chỉ cho phép một danh sách custom profile names.

### 18.5. Windows/Linux khác nhau

Một số kiểm soát PSS liên quan Linux được áp theo `spec.os.name` từ các Kubernetes phiên bản hỗ trợ. Không áp máy móc Linux seccomp/AppArmor/SELinux lên Windows nodes. Nếu module có mixed-OS workloads, cần policy và kiểm thử riêng.

## 19. Policy governance cho `Localhost` và ngoại lệ

### 19.1. Vì sao chỉ validate `type` chưa đủ?

Một Pod khai báo:

~~~yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/allow-everything.json
~~~

có thể thỏa điều kiện enum `Localhost` nhưng nội dung file có thể cho phép gần như mọi syscall. Tương tự, AppArmor profile đặt tên `strong-profile` không bảo đảm các rules thực sự chặt hoặc ở enforce mode.

**Policy tốt** kết hợp field schema, allowlist profile identifiers, integrity/version attestation của profile bytes và node pool provisioning.

### 19.2. Kiểm soát được khuyến nghị

1. Tên profile có owner, version và source repository được review.
2. Chỉ platform role có quyền thay node-provisioned files/load AppArmor policies.
3. Admission chỉ cho phép những profile IDs đã duyệt theo workload classes.
4. Profile hash/version phải được kiểm tra trên target nodes.
5. Canary tests xác minh chức năng và denials không mong đợi.
6. Không cấp quyền Pod `privileged` hoặc `Unconfined` chỉ vì hỗ trợ một tính năng app.
7. Ngoại lệ phải có lý do, scope, compensating controls, approver và ngày hết hạn.

### 19.3. Vai trò và trách nhiệm

| Vai | Trách nhiệm |
|---|---|
| Application owner | Hiểu syscalls, file paths và behaviors app cần |
| Platform/SRE | Provision profiles trên node, kiểm tra CRI/LSM, rollout |
| Security engineer | Threat model, approve policy/exception, kiểm chứng attack surface |
| Release owner | Đảm bảo canary/rollback, version pinning |
| Incident responder | Phân loại deny events, giữ evidence và containment |
| Compliance/audit | Xác minh admission, node state, exceptions và retention |

### 19.4. Chỉ dùng audit/complain theo phạm vi được phép

AppArmor complain mode hoặc seccomp logging có thể hữu ích khi thiết kế profile; nó **không thay enforce**. Trong môi trường production cần approval riêng và bảo vệ dữ liệu trong audit logs. Với SELinux, chuyển toàn node sang permissive chỉ để chẩn đoán một container thường là lựa chọn rủi ro cao.

## 20. Bổ trợ bắt buộc: quyền, mounts và network

### 20.1. Non-root nhưng vẫn có rủi ro

`runAsNonRoot: true` giảm quyền DAC/privilege, nhưng một app UID 10001 vẫn có thể đọc mọi file mà UID đó được cấp. Nếu một bearer token có mount read-only cho app, RCE có thể đọc/exfiltrate token. Seccomp hoặc AppArmor/SELinux không tự ngăn app gửi request HTTPS tới endpoint được phép; cần egress policy và bảo mật ứng dụng.

### 20.2. Capabilities và `allowPrivilegeEscalation`

`allowPrivilegeEscalation: false` tương ứng thiết lập Linux `no_new_privs` theo runtime semantics, ngăn một số khả năng tăng quyền qua exec. Drop `ALL` capabilities trừ nhu cầu được duyệt. Nếu container `privileged` hoặc được cấp quyền rất rộng, các lợi ích của seccomp/LSM confinement có thể suy giảm hoặc bị loại bỏ.

Không mở `CAP_SYS_ADMIN` để cho app dùng một syscall bị seccomp chặn. Đó là hai lớp khác nhau và CAP_SYS_ADMIN tăng blast radius đáng kể.

### 20.3. Read-only rootfs và writable paths

`readOnlyRootFilesystem: true` chặn ghi rootfs trong container, nhưng writable PVC/`emptyDir` mounts vẫn tồn tại. Với AppArmor, một policy chặn write vào một vùng có thể bổ trợ nếu file mode/mount thay đổi; với SELinux, label giúp hạn chế object access. Không vì read-only rootfs mà quên bảo vệ writable volume, hostPath hoặc shared PVC.

### 20.4. NetworkPolicy không thay file policy

NetworkPolicy khi được CNI thực thi phù hợp có thể hạn chế egress tới credential backend hoặc Internet; nó không ngăn process gọi `openat`, tạo thread hoặc đọc file có quyền. Seccomp/AppArmor/SELinux không thay network isolation. Phải thiết kế cùng nhau.

### 20.5. Resources và denial-of-service

Một container non-root, seccomp-profiled vẫn có thể tạo hàng triệu requests hoặc ghi đầy volume nếu không có quotas/rate limits. Dùng `resources.requests/limits`, bounded tmpfs/`emptyDir`, PIDs limits theo hỗ trợ node và application rate limiting; tránh dùng liveness restart để giải quyết CPU throttling hay disk pressure.

## 21. Khi syscall trả `EPERM`: chưa chắc do seccomp

### 21.1. Những nguồn `Operation not permitted`

- Seccomp `SCMP_ACT_ERRNO` trả `EPERM`.
- Thiếu Linux capability cho syscall/operation.
- AppArmor/SELinux MAC deny.
- DAC/ACL hoặc mount flags cản operation.
- Namespace/user namespace/kernel security constraints.
- Lỗi xác thực/ủy quyền application bị ánh xạ về errno tương tự.

**Một dòng `EPERM` không xác định lớp nào từ chối.** Cần timestamp, syscall, container process, LSM audit, profile state và node/runtime config.

### 21.2. Dấu hiệu phân biệt

| Evidence | Gợi ý | Chưa đủ để kết luận |
|---|---|---|
| `Seccomp: 2` trong `/proc/1/status` | Seccomp filter mode đang bật | Filter rules cụ thể hay syscall nào bị chặn |
| `Seccomp_filters: N` | Có N filters được kernel report | Profile có đủ chặt hay không |
| `SIGSYS`/`Bad system call` | Có thể liên quan seccomp kill/trap | Cần kiểm exit/signal và kernel logs |
| AppArmor `DENIED` audit event | AppArmor policy chặn operation | Policy nào, inode/path nào, context đầy đủ |
| SELinux `avc: denied` event | SELinux MAC denial | Có đồng thời DAC/other failure không |
| `EACCES` without LSM event | Có thể DAC/ACL, hoặc MAC không được log | Cần thêm evidence |
| `Read-only file system` | Mount/rootfs flag chặn write | Không tự là AppArmor denial |
| `ContainerCreating` + profile error | Localhost profile/node provisioning vấn đề | Cần kubelet events/CRI detail |

### 21.3. Chẩn đoán theo thời gian

Trước khi kết luận, lấy:

~~~text
Cluster/namespace/Pod UID/container ID:
Node OS/kernel/kubelet/CRI version:
Image digest and architecture:
Effective Pod/Container securityContext:
Syscall/error/event timestamp:
Process PID/UID/GID/capabilities:
Seccomp runtime status/filter count:
AppArmor profile name/mode OR SELinux process/volume labels:
Node audit/LSM event (redacted):
Recent change in image/node/profile/admission:
~~~

Không dán raw command arguments chứa tokens, secret file contents hoặc user data vào ticket.

## 22. Đọc Seccomp state an toàn

### 22.1. Procfs fields

Nếu container có shell/`grep` và quyền `kubectl exec` được cấp trong **namespace lab**, đọc:

~~~bash
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  grep -E '^Seccomp:|^Seccomp_filters:' /proc/1/status
~~~

`Seccomp: 0` thường biểu thị seccomp disabled, `1` strict mode, `2` filter mode. `Seccomp_filters` có thể vắng tùy kernel và `/proc` permissions. Đây là metadata process PID 1, không là toàn bộ OCI seccomp policy dump. Không khẳng định “Seccomp: 2 nghĩa chắn mọi attack”.

### 22.2. Đọc PodSpec mà không exec

~~~bash
# READ-ONLY; chỉ resource/namespace đã được cấp phép.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.securityContext.seccompProfile.type}{"\n"}{end}'
~~~

Trường container không đặt có thể kế thừa Pod-level; nếu Pod-level cũng trống, runtime behavior có thể khác theo `SeccompDefault`/CRI. Không suy thiếu field = `RuntimeDefault`.

### 22.3. Runtime spec

Platform team có thể kiểm tra `crictl inspect`/OCI runtimeSpec `linux.seccomp` theo CRI, nhưng việc chạy công cụ này trên node thường cần quyền hệ thống. **Không dùng privileged container, hostPath Docker socket hoặc SSH vào node production chỉ để làm lab**. Yêu cầu platform cung cấp bằng chứng redacted nếu cần.

## 23. Chẩn đoán AppArmor denial và profile mode

### 23.1. Kiểm tra process attachment

~~~bash
# Pod lab có quyền exec; không in credentials.
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  cat /proc/1/attr/current
~~~

Ví dụ output `approved-api-v2 (enforce)` chỉ có ý nghĩa khi tên đó thật sự được platform load và process đang dùng. Một profile có tên “restrictive” nhưng rules rộng vẫn có thể không bảo vệ đúng mong muốn.

### 23.2. Audit logs node

Các AppArmor denial records có thể được ghi vào kernel/audit logs, với những trường dạng `apparmor="DENIED"`, `profile=...`, `operation=...`, `name=...`. Cấu trúc cụ thể khác theo distro/audit setup.

Không yêu cầu học viên chạy `dmesg`/`journalctl -k` bằng root trên production node. Có thể dùng dữ liệu giả ở lab, hoặc nhờ platform cung cấp event đã redacted theo phân quyền.

### 23.3. Khi profile không load

Nếu Pod yêu cầu `Localhost` nhưng node không có profile, events có thể chỉ ra không tìm được profile hoặc runtime không gắn được. Chẩn đoán:

1. Profile name trong PodSpec có chính xác không?
2. Node đã load đúng profile ở đúng mode không?
3. Scheduler có đặt Pod vào node pool tương thích không?
4. CRI/runtime/kernel có hỗ trợ API tương ứng không?
5. Admission/Pod Security Standards có chặn type không?

Giải pháp là provisioning/rollback/scheduling, **không tự chuyển toàn node sang AppArmor unconfined**.

## 24. Chẩn đoán SELinux AVC và volume labels

### 24.1. AVC có gì?

Một bản ghi SELinux denial có thể chứa `avc: denied`, operation/class, process `scontext`, file `tcontext`, `tclass`, `permissive` và identifiers. Đây là tín hiệu để phân tích domain/type/MCS hoặc volume label mismatch.

Ví dụ **log giả**:

~~~text
type=AVC msg=audit(FAKE): avc: denied { read } for
comm="api" name="report.dat"
scontext=system_u:system_r:container_t:s0:c5,c9
tcontext=system_u:object_r:unlabeled_t:s0
tclass=file permissive=0
~~~

Đây không phải log kernel thật hay bằng chứng production. Tránh đưa tên file nhạy cảm/IP/tokens vào bài nộp khi dùng log thực.

### 24.2. Kiểm tra labels bằng quyền đọc

Trên **node SELinux lab** nếu có công cụ, một admin được cấp quyền có thể xem `getenforce`, `ps -eZ`, `ls -Z` và `ausearch -m AVC,USER_AVC`; các lệnh này có thể cần quyền đọc audit logs. Không thay labels/policy node trong lab chỉ đọc.

### 24.3. Khi DAC đúng nhưng SELinux deny

Một process UID/GID có mode read mà vẫn gặp `EACCES` có thể do label mismatch. Đánh giá process domain/volume label/MCS, CSI mount semantics và policy; không dùng `chmod 777`, `chcon -R` hoặc `setenforce 0` để chữa nhanh trên shared storage.

### 24.4. SELinux relabeling và volumes lớn

Recursive relabel nhiều files có thể làm mount/startup chậm; mount-option labeling mới hơn có thể giảm chi phí nếu Kubernetes feature flags, driver và access mode hỗ trợ. Nếu Pod stuck khi volume attach, xem kubelet/CSI events và labeling mode chứ không đoán ứng dụng lỗi.

### 24.5. Xử lý conflict giữa Pods dùng shared volume

Hai Pods với SELinux levels khác nhau có thể không truy cập đồng nhất vào volume được label cho một Pod. Cần kiến trúc chia sẻ data được platform chấp thuận; không đặt cùng MCS level cho mọi tenant.

## 25. Phân biệt RuntimeDefault, Localhost và trạng thái hiệu lực

| Cấu hình Kubernetes | Phụ thuộc | Bằng chứng cần |
|---|---|---|
| Seccomp `RuntimeDefault` | Kernel seccomp + CRI default profile | PodSpec, runtime process mode, CRI profile |
| Seccomp `Localhost` | JSON trên kubelet node đúng path | Node file/version + runtimeSpec |
| Seccomp `Unconfined` | Không giới hạn syscall bằng seccomp | Policy exception, blast radius |
| AppArmor `RuntimeDefault` | AppArmor-enabled node + runtime profile | `/proc/1/attr/current`, node readiness |
| AppArmor `Localhost` | Profile name đã load trên node | Profile name/mode/hash và Pod attachment |
| AppArmor `Unconfined` | Không confinement bằng AppArmor | Admission exception và threat analysis |
| SELinux runtime default | SELinux-enabled/enforcing node + runtime labels | `getenforce`, process label, volume labels |
| SELinux custom `seLinuxOptions` | Distro policy + MCS/CSI support | PodSpec, AVC/label tests |

Một `PodSpec YAML` chỉ chứng minh **cấu hình được yêu cầu**, không chứng minh hiệu lực toàn đường chạy. Kết hợp admission result, node capabilities, container runtime state, application behavior và audit.

## 26. Quy tắc chung cho các lab: không dùng host/cluster production

### 26.1. Phạm vi

Các lab A–F dùng Python standard library và **dữ liệu giả**, có thể chạy trên laptop hoặc một sandbox không chứa secrets thật. Lab G chỉ xem metadata bằng quyền read-only trên namespace Kubernetes **được cấp phép**. Lab H là tabletop, không thay cluster.

Không có bước thực hành nào yêu cầu:

- Chạy một Pod `privileged`, hostPID, hostNetwork hoặc hostPath nhạy cảm.
- Mount Docker/containerd socket, `/proc` hoặc `/sys` của node để thăm dò.
- Load/replace AppArmor/SELinux node policy hoặc bật/tắt enforcement.
- Dùng `setenforce 0`, `aa-complain`/`aa-disable`, sửa kubelet config hoặc restart daemon.
- Gọi syscall nguy hiểm để xem kernel có chặn không.
- Gây kernel crash, fork bomb, memory/disk exhaustion hoặc quét security event của namespace khác.
- Đọc nội dung Secret, private key hoặc sao chép raw production logs.

### 26.2. Kết quả thực hành

Mỗi lab nêu `PASS`, `FAIL` hoặc `NOT_EXECUTED` cùng evidence. Một simulation PASS chỉ xác nhận logic fixture, **không chứng minh** kubelet/kernel/LSM trên cluster production đang enforce.

### 26.3. Nhận diện ảnh hưởng khi test thật

Nếu có một môi trường kiểm thử chính thức cho syscall denials/AppArmor/SELinux, Platform phải cô lập nodes/namespaces, đặt quyền và thời gian thử nghiệm, backup/rollback profile, quan sát restart/error-rate và có approval. Đừng biến chương trình lab mô phỏng thành bộ fuzzing kernel.

## 27. Lab A — Đọc SecurityContext và xác định profile precedence

### 27.1. Mục tiêu

Xác định container nào kế thừa `seccompProfile`/`appArmorProfile` từ Pod, container nào override và profile loại nào cần được kiểm tra. Chỉ dùng Python dictionaries đại diện PodSpec giả, không kết nối Kubernetes.

### 27.2. Fixture

~~~python
# PYTHON STANDARD LIBRARY ONLY — not actual Kubernetes admission.
pod = {
    "spec": {
        "securityContext": {
            "seccompProfile": {"type": "RuntimeDefault"},
            "appArmorProfile": {"type": "RuntimeDefault"},
        },
        "initContainers": [
            {"name": "init-config", "securityContext": {}},
        ],
        "containers": [
            {"name": "api", "securityContext": {}},
            {
                "name": "worker",
                "securityContext": {
                    "seccompProfile": {
                        "type": "Localhost",
                        "localhostProfile": "approved/worker-v2.json",
                    },
                    "appArmorProfile": {
                        "type": "Localhost",
                        "localhostProfile": "approved-worker-v2",
                    },
                },
            },
        ],
    }
}


def effective_profile(pod_spec, container, field):
    container_value = (container.get("securityContext") or {}).get(field)
    if container_value is not None:
        return container_value
    return (pod_spec.get("securityContext") or {}).get(field)


results = {}
for entry in pod["spec"]["initContainers"] + pod["spec"]["containers"]:
    results[entry["name"]] = {
        "seccomp": effective_profile(pod["spec"], entry, "seccompProfile"),
        "apparmor": effective_profile(pod["spec"], entry, "appArmorProfile"),
    }

assert results["api"]["seccomp"]["type"] == "RuntimeDefault"
assert results["init-config"]["apparmor"]["type"] == "RuntimeDefault"
assert results["worker"]["seccomp"]["type"] == "Localhost"
assert results["worker"]["seccomp"]["localhostProfile"].endswith(".json")
assert results["worker"]["apparmor"]["localhostProfile"] == "approved-worker-v2"
print("LAB_A_PASS_POD_CONTAINER_PRECEDENCE")
~~~

### 27.3. Giải thích

`api` và `init-config` kế thừa `RuntimeDefault` ở Pod-level. `worker` override cả hai profiles. Tuy nhiên:

- JSON `approved/worker-v2.json` phải nằm đúng kubelet seccomp profile root trên node.
- AppArmor profile `approved-worker-v2` phải được **load sẵn với đúng tên**.
- `RuntimeDefault` phụ thuộc runtime/node thực, không thể suy chính xác syscall rules từ dictionary.
- Fixture chưa thể hiện ephemeral containers hoặc những validations khác của Kubernetes.

### 27.4. Bài tập mở rộng

Thêm một sidecar có AppArmor `Unconfined` trong fixture và viết rule gắn cờ. Nếu Pod Security Standards ở mức Restricted không cho override đó, phải block bằng admission thật; Python fixture không thể bảo đảm kernel chặn.

## 28. Lab B — Mô phỏng seccomp syscall allow/deny

### 28.1. Mục tiêu

Hiểu lựa chọn profile theo **nhu cầu syscall**, không thực hiện một syscall nguy hiểm nào. Kịch bản giả: một HTTP API cần `read`/`write`/`futex`/`epoll_wait` nhưng không cần các syscall dùng thay đổi namespace/mounts.

### 28.2. Script giả lập

~~~python
# SIMULATION ONLY — no seccomp filter is actually installed.
needed = {"read", "write", "futex", "epoll_wait", "openat"}
disallowed_by_sample = {"mount", "unshare", "bpf", "perf_event_open"}
observed = [
    "read",
    "write",
    "futex",
    "epoll_wait",
    "openat",
    "mount",
]


def simulated_decision(syscall_name):
    if syscall_name in disallowed_by_sample:
        return "DENY_IN_FIXTURE"
    if syscall_name in needed:
        return "ALLOW_IN_FIXTURE"
    return "REQUIRES_REVIEW"


results = [(name, simulated_decision(name)) for name in observed]
print(results)
assert simulated_decision("mount") == "DENY_IN_FIXTURE"
assert simulated_decision("futex") == "ALLOW_IN_FIXTURE"
assert simulated_decision("clone3") == "REQUIRES_REVIEW"
print("LAB_B_PASS_STATIC_POLICY_REASONING")
~~~

### 28.3. Không suy từ script thành Linux profile

Đây không phải seccomp-BPF/OCI JSON profile. Danh sách `needed` không đầy đủ cho một app thực; cùng syscall có nhiều argument variants, runtime/library/kernel mới có thể cần call khác. `mount` có thể bị capability/LSM từ chối ngay cả khi seccomp cho phép; không xác minh bằng cách gọi syscall thật trên node production.

### 28.4. Câu hỏi

1. Vì sao không chỉ lấy các syscalls xuất hiện trong startup logs làm allowlist production?
2. Nếu app dùng architecture ARM64 thì syscall numbers/profile cần kiểm tra gì?
3. Nếu Seccomp trả `EPERM`, AppArmor có cần tạo audit DENIED không?
4. Nếu policy action là `KILL_PROCESS`, tại sao liveness/startup có thể bị ảnh hưởng?

## 29. Lab C — Phân loại seccomp, AppArmor, SELinux và DAC bằng events giả

### 29.1. Mục tiêu

Sử dụng **logs giả** để chẩn đoán đúng lớp kiểm soát và dữ liệu còn thiếu. Không thu thập logs node thật.

### 29.2. Event fixtures

~~~python
events = [
    {"id": "a", "message": "audit seccomp syscall=999 action=SCMP_ACT_ERRNO errno=1"},
    {"id": "b", "message": 'apparmor="DENIED" profile="approved-api" operation="open"'},
    {"id": "c", "message": "avc: denied { read } scontext=container_t tcontext=unlabeled_t"},
    {"id": "d", "message": "write failed: Read-only file system"},
    {"id": "e", "message": "open failed: Permission denied"},
    {"id": "f", "message": "container create failed: AppArmor localhost profile not loaded"},
]


def classify(message):
    lower = message.lower()
    if "seccomp" in lower:
        return "SECCOMP_EVIDENCE"
    if "apparmor" in lower and "denied" in lower:
        return "APPARMOR_DENIAL"
    if "avc: denied" in lower:
        return "SELINUX_AVC_DENIAL"
    if "apparmor" in lower and "not loaded" in lower:
        return "NODE_PROFILE_PROVISIONING"
    if "read-only file system" in lower:
        return "FILESYSTEM_MOUNT_RO"
    if "permission denied" in lower:
        return "AMBIGUOUS_PERMISSION_ERROR"
    return "UNKNOWN"


outcome = {event["id"]: classify(event["message"]) for event in events}
assert outcome == {
    "a": "SECCOMP_EVIDENCE",
    "b": "APPARMOR_DENIAL",
    "c": "SELINUX_AVC_DENIAL",
    "d": "FILESYSTEM_MOUNT_RO",
    "e": "AMBIGUOUS_PERMISSION_ERROR",
    "f": "NODE_PROFILE_PROVISIONING",
}
print(outcome)
print("LAB_C_PASS_LOG_CLASSIFICATION_FIXTURE")
~~~

### 29.3. Khi xử lý sự cố thật

Audit records thực tế không bắt buộc chứa đúng các chuỗi này; `seccomp` events có thể thiếu hoặc được thu từ nguồn khác. Cần correlate thời gian, process/container ID, syscall arguments **đã redacted**, PodSpec và node policy. Nếu chỉ thấy `Permission denied`, ghi `AMBIGUOUS` thay vì tự quy trách nhiệm cho SELinux.

### 29.4. Câu hỏi

Nếu event AppArmor báo denied `write` nhưng Pod có `readOnlyRootFilesystem: true`, có thể có **nhiều nguyên nhân cùng đúng** không? Có. Điều đó không làm event AppArmor vô nghĩa, nhưng cần xác định cơ chế nào thực sự chặn thao tác và sửa đúng layer theo evidence.

## 30. Lab D — AppArmor path policy và giới hạn của kiểm tra chuỗi

### 30.1. Mục tiêu

Mô phỏng một policy theo path cho API chỉ cần đọc `/app/config/` và ghi `/work/`. Lab minh họa sự khác nhau giữa **hợp đồng đường dẫn** và một AppArmor profile thực, không cài AppArmor, không đọc file ngoài thư mục riêng.

### 30.2. Script minh họa

~~~python
import posixpath

# KHÔNG PHẢI AppArmor parser; chỉ là kiểm tra business paths.
READ_ROOT = "/app/config"
WRITE_ROOT = "/work"


def below_directory(candidate, root):
    if not candidate.startswith("/"):
        return False
    normalized = posixpath.normpath(candidate)
    return normalized == root or normalized.startswith(root + "/")


def simulated_policy(operation, path):
    if operation == "read" and below_directory(path, READ_ROOT):
        return "ALLOW_LOGICAL_READ"
    if operation == "write" and below_directory(path, WRITE_ROOT):
        return "ALLOW_LOGICAL_WRITE"
    return "DENY_LOGICAL_POLICY"


cases = [
    ("read", "/app/config/app.yaml"),
    ("write", "/work/report.txt"),
    ("write", "/app/config/app.yaml"),
    ("read", "/run/credentials/token"),
    ("write", "/work/../etc/shadow"),
    ("read", "/app/configuration/not-config.yaml"),
]
observed = [simulated_policy(op, path) for op, path in cases]
assert observed == [
    "ALLOW_LOGICAL_READ",
    "ALLOW_LOGICAL_WRITE",
    "DENY_LOGICAL_POLICY",
    "DENY_LOGICAL_POLICY",
    "DENY_LOGICAL_POLICY",
    "DENY_LOGICAL_POLICY",
]
print("LAB_D_PASS_FIXTURE_ONLY", observed)
~~~

### 30.3. Lỗ hổng mô phỏng phải được thừa nhận

`posixpath.normpath` và string prefix check **không giải quyết symlink, bind mount, race/TOCTOU hoặc inode labels**. Script không phải AppArmor policy và không dùng làm bảo vệ filesystem trong production. Một AppArmor profile thực áp ở LSM hook, nhưng ứng dụng vẫn cần object authorization, trusted directory handling và threat model về symlink/paths.

### 30.4. Vì sao không chỉ lấy `chmod`?

Nếu AppArmor chặn write vào `/app/config`, đổi `chmod 777` của file không làm AppArmor policy cho phép. Ngược lại, nếu AppArmor cho phép path mà DAC từ chối, thao tác vẫn fail. Đó là lý do phân biệt DAC và MAC.

## 31. Lab E — SELinux domain/type/MCS bằng fixture có giới hạn

### 31.1. Mục tiêu

Thấy sự khác nhau giữa file mode `0644` và SELinux label permission. Lab giả lập `container_t`, `container_file_t` và MCS categories, không tạo/chỉnh SELinux labels trên máy thật.

### 31.2. Script

~~~python
# Đây là mô hình học thuật cực giản; không mô phỏng policy engine SELinux.
subjects = [
    {"name": "pod-A", "domain": "container_t", "mcs": "s0:c11,c12"},
    {"name": "pod-B", "domain": "container_t", "mcs": "s0:c21,c22"},
]
objects = [
    {"name": "volume-A", "type": "container_file_t", "mcs": "s0:c11,c12"},
    {"name": "volume-B", "type": "container_file_t", "mcs": "s0:c21,c22"},
    {"name": "unlabeled", "type": "unlabeled_t", "mcs": "s0"},
]


def simplified_selinux_read(subject, obj):
    if subject["domain"] != "container_t":
        return "DENY_UNKNOWN_DOMAIN"
    if obj["type"] != "container_file_t":
        return "DENY_OBJECT_TYPE"
    if subject["mcs"] != obj["mcs"]:
        return "DENY_MCS_MISMATCH"
    return "ALLOW_IN_SIMPLIFIED_FIXTURE"


results = {
    (sub["name"], obj["name"]): simplified_selinux_read(sub, obj)
    for sub in subjects for obj in objects
}
assert results[("pod-A", "volume-A")] == "ALLOW_IN_SIMPLIFIED_FIXTURE"
assert results[("pod-A", "volume-B")] == "DENY_MCS_MISMATCH"
assert results[("pod-A", "unlabeled")] == "DENY_OBJECT_TYPE"
print(results)
print("LAB_E_PASS_LABEL_MODEL_FIXTURE")
~~~

### 31.3. Giới hạn

SELinux thực có allow rules theo type/class/permission, roles/users, MLS/MCS dominance và policy distribution; việc so chuỗi `mcs` bằng nhau **không phải** thuật toán SELinux thật. Script dùng để minh họa lý do **cùng file mode nhưng Pods khác level có thể thấy permissions khác**.

### 31.4. Câu hỏi

1. Nếu file có POSIX mode `0666` nhưng SELinux từ chối, `chmod` có sửa được MAC policy không?
2. Nếu đặt cùng MCS cho tất cả tenants, rủi ro phân tách dữ liệu tăng thế nào?
3. Tại sao không nên hardcode `s0:c123,c456` cho mọi Pods?
4. CSI driver nào hỗ trợ SELinux mount options, điều kiện feature gates/version là gì?

## 32. Lab F — Kiểm tra baseline config bằng Python, không gọi Kubernetes

### 32.1. Mục tiêu

Phát hiện cấu hình `Unconfined`, `privileged`, thiếu `allowPrivilegeEscalation=false` và thiếu drop capabilities trong các Pod fixtures. Đây là **linter mô phỏng**, không thay Kubernetes Pod Security Admission hoặc admission webhooks.

### 32.2. Code

~~~python
fixtures = [
    {
        "name": "baseline-app",
        "podSeccomp": "RuntimeDefault",
        "podAppArmor": "RuntimeDefault",
        "containers": [
            {
                "name": "api",
                "privileged": False,
                "noPrivilegeEscalation": True,
                "dropAll": True,
                "seccomp": None,
                "apparmor": None,
            }
        ],
    },
    {
        "name": "dangerous-debug",
        "podSeccomp": "RuntimeDefault",
        "podAppArmor": "RuntimeDefault",
        "containers": [
            {
                "name": "debug",
                "privileged": True,
                "noPrivilegeEscalation": False,
                "dropAll": False,
                "seccomp": "Unconfined",
                "apparmor": "Unconfined",
            }
        ],
    },
    {
        "name": "partial-init",
        "podSeccomp": None,
        "podAppArmor": None,
        "containers": [
            {
                "name": "init",
                "privileged": False,
                "noPrivilegeEscalation": True,
                "dropAll": True,
                "seccomp": None,
                "apparmor": "RuntimeDefault",
            }
        ],
    },
]


def evaluate(pod):
    findings = []
    for container in pod["containers"]:
        sc = container["seccomp"] or pod["podSeccomp"]
        aa = container["apparmor"] or pod["podAppArmor"]
        if container["privileged"]:
            findings.append("PRIVILEGED:" + container["name"])
        if not container["noPrivilegeEscalation"]:
            findings.append("ESCALATION:" + container["name"])
        if not container["dropAll"]:
            findings.append("CAPABILITIES:" + container["name"])
        if sc not in {"RuntimeDefault", "Localhost"}:
            findings.append("SECCOMP:" + container["name"])
        if aa not in {"RuntimeDefault", "Localhost"}:
            findings.append("APPARMOR_UNVERIFIED:" + container["name"])
    return findings


report = {item["name"]: evaluate(item) for item in fixtures}
assert report["baseline-app"] == []
assert len(report["dangerous-debug"]) == 5
assert "SECCOMP:init" in report["partial-init"]
print(report)
~~~

### 32.3. Điều lab không khẳng định

Không có AppArmor `RuntimeDefault` trong spec chưa chắc app không có AppArmor profile trên một node hỗ trợ: runtime/node có thể áp default. Linter chọn policy **explicit AppArmor** để yêu cầu evidence nhưng không phản ánh toàn bộ luật PSS. Trên SELinux-only nodes, việc bắt buộc AppArmor không phù hợp; policy thực phải phân loại node pool và tổ chức. Với seccomp, PSS Restricted có yêu cầu explicit hơn.

### 32.4. Nâng cấp thành policy thật

Khi chuyển sang OPA/Kyverno/ValidatingAdmissionPolicy hoặc CI:

- Parse Kubernetes schema có hiệu lực, gồm regular/init/ephemeral containers.
- Phân biệt giá trị nil, Pod-level inheritance và container overrides.
- Kiểm tra version PSS, OS và supported LSM.
- Allowlist `Localhost` profile names/paths cùng platform-approved versions.
- Có ngoại lệ có hạn, review và feedback rõ lý do.
- Không dùng client-provided labels “profileVerified=true” như chứng cứ.

## 33. Lab G — Quan sát Pod thực bằng quyền đọc, không sửa profile

### 33.1. Điều kiện

Chỉ dùng **namespace lab được cấp quyền**, resource thật do team sở hữu hoặc được Platform chia sẻ với quyền `get/list` và `pods/exec` riêng nếu có. Nếu không có cluster hoặc không có quyền, phân tích PodSpec minh họa ở mục 16/17 và ghi `NOT_EXECUTED`.

### 33.2. Xem `securityContext` hiệu lực qua API

~~~bash
# Read-only API calls, replace placeholders.
kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.appArmorProfile.type}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{.spec.securityContext.seLinuxOptions.level}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{" sc="}{.securityContext.seccompProfile.type}{" aa="}{.securityContext.appArmorProfile.type}{"\n"}{end}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" sc="}{.securityContext.seccompProfile.type}{" aa="}{.securityContext.appArmorProfile.type}{"\n"}{end}'
~~~

Trường trống cần xét Pod-level inheritance, kubelet defaults/OS support; không tự điền `RuntimeDefault`. Với `appArmorProfile.Localhost`/`seccompProfile.Localhost`, lấy thêm `localhostProfile` theo JSONPath nếu có.

### 33.3. Xem process state khi được phép

~~~bash
# OPTIONAL; read-only inside a designated Linux lab container.
kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  grep -E '^Seccomp:|^Seccomp_filters:' /proc/1/status

kubectl -n training exec POD_NAME -c CONTAINER_NAME -- \
  cat /proc/1/attr/current
~~~

Lệnh `kubectl exec` cần quyền tạo remote exec session (không phải chỉ `get pods`); áp dụng cho container có `grep`/`cat`. Nếu image distroless thiếu utilities, không thay image hoặc thêm privileged sidecar để làm lab.

### 33.4. Đọc events và conditions

~~~bash
kubectl -n training get pods -o wide
kubectl -n training get events --sort-by=.lastTimestamp
~~~

Events có thể chứa node names, paths hoặc error details nên phải redacted nếu chia sẻ; tránh in toàn bộ Pod YAML/Secrets vào public logs. `get events` có thể bị từ chối bởi RBAC, không cố xin quyền cao để hoàn thành.

### 33.5. Phiếu quan sát

| Câu hỏi | Evidence |
|---|---|
| PodSpec seccomp type? | Pod/container `seccompProfile` |
| Runtime có seccomp filter? | `/proc/1/status` nếu được phép |
| AppArmor profile đang enforce? | `/proc/1/attr/current` ở node phù hợp |
| SELinux đang hoạt động? | Node/kernel/LSM + process/volume label từ Platform |
| Localhost profiles tồn tại? | Platform inventory/version trên node pool |
| Init/sidecars có chung security baseline? | PodSpec mỗi container |
| Có denial events? | Runtime audit/event theo timestamp |
| PodSecurity Admission áp gì? | Namespace PSA labels và admission result |

### 33.6. Kết luận lab

**PASS** khi đã diễn giải đúng những dữ liệu thật được thu thập, nêu rõ giới hạn của quyền đọc và không làm lộ secrets. Không báo “đã kiểm SELinux enforcement” chỉ từ `seLinuxOptions` trong YAML nếu chưa có evidence node.

## 34. Lab H — Tabletop: Localhost profile rollout gây lỗi trên node mới

### 34.1. Kịch bản giả

~~~text
09:00 Platform approve custom seccomp profile api-v2.json.
09:05 AppArmor profile approved-api-v2 được load trên 3 node pool cũ.
09:10 CI thông qua vì YAML có seccompProfile Localhost và AppArmor Localhost.
09:20 Cluster autoscaler tạo 2 node mới; bootstrap thiếu AppArmor profile.
09:25 Một Pod bị schedule lên node mới, stuck ở ContainerCreating.
09:30 Một Pod khác trên node cũ chạy được nhưng API trả EPERM
      vì seccomp allowlist mới bỏ sót syscall trên error path.
09:40 Ops đề xuất sửa tất cả Pods thành Unconfined rồi deploy ngay.
~~~

Đây là dữ liệu **giả**, không yêu cầu chạy cluster autoscaler, seccomp denials hoặc AppArmor profile load thật.

### 34.2. Phân vai

| Vai | Việc cần quyết định |
|---|---|
| Application owner | Syscall trên error path có thực cần và an toàn không? |
| Platform | Node mới có cả hai Localhost profiles đúng version không? |
| Security | Profile v2 thay đổi threat model/permissions thế nào? |
| SRE | Có thể rollback sang known-good v1 hoặc reschedule an toàn? |
| Release owner | Canaries/retries/Pod availability budgets? |
| Incident lead | Mức ảnh hưởng hiện tại và biện pháp containment? |

### 34.3. Hướng xử lý mong đợi

1. Dừng mở rộng rollout phiên bản v2 nếu error rate tăng.
2. Giữ evidence: Pod UID, node ID, events, container errors, profile names/hashes, denied syscall/time.
3. Kiểm tra node bootstrap và profile provisioning cho autoscaled node pool.
4. Nếu cần, quay về **profile v1 đã được duyệt**/image release trước và dùng scheduling phù hợp, thay vì `Unconfined`.
5. Sửa profile v2 theo syscall legitimately needed, code owner review, retest trên mọi architectures/node pools.
6. Bổ sung policy chặn schedule khi profile còn thiếu.
7. Dùng canary dưới tải và error paths, đo restart, `EPERM`/`EACCES` và application SLO.
8. Chỉ khi đạt điều kiện mới tiếp tục rollout; ghi owner và hoạt động phòng ngừa.

### 34.4. Câu hỏi

1. Tại sao CI chỉ nhìn YAML có `Localhost` chưa đủ?
2. Seccomp profile v2 JSON nằm ở đâu, AppArmor profile v2 lại nằm ở đâu?
3. Khi nào Pod bị `ContainerCreating` do node profile thiếu, khác với app runtime `EPERM`?
4. Vì sao bật `Unconfined` toàn cluster là một thay đổi security high-risk?
5. Nếu node pool chạy SELinux thay AppArmor, policy chọn công nghệ cần thay đổi thế nào?

### 34.5. Kết quả nộp

Một bảng timeline + root cause hypothesis + evidence + mitigation/rollback + change owner + canary validation. Không kết luận tất cả issues do seccomp khi thiếu audit evidence.

## 35. Chiến lược CI/CD và runtime verification

### 35.1. Gates đề xuất

~~~mermaid
flowchart TD
  SRC["Source code + Dockerfile"] --> IMG["Build approved image / SBOM / CVE scan"]
  IMG --> PLAN["Select seccomp + AppArmor/SELinux policy"]
  PLAN --> STATIC["Manifest schema + PSS + profile allowlist checks"]
  STATIC --> PROF["Review/verify custom profile bytes on nodes"]
  PROF --> TEST["Integration tests on representative kernel/CRI/LSM nodes"]
  TEST --> CAN["Canary rollout with denial/latency/restart metrics"]
  CAN --> VERIFY["Runtime process state + LSM audit evidence"]
  VERIFY --> PROM["Promote exact image and profile versions"]
  CAN -->|"Fail"| ROLLBACK["Rollback approved profile/release, investigate"]
~~~

### 35.2. Tách artifact identities

Một release cần tracking **ba thứ**:

1. Image digest/platform (chính xác bytes đã deploy).
2. Seccomp profile version/hash/runtime default identity.
3. AppArmor profile name/mode/version **hoặc** SELinux policy + process/volume labels.

Nếu chỉ pin image digest mà node seccomp/AppArmor profiles thay đổi, cùng image có thể behavior khác. Nếu profile được nâng cấp mà image version không đổi, audit vẫn phải ghi sự kiện đó.

### 35.3. Static check không tự chứng minh enforcement

CI linter có thể yêu cầu `seccompProfile.type=RuntimeDefault`, `appArmorProfile.type=RuntimeDefault` và một SELinux policy-approved node pool. Nhưng:

- Node có thể không hỗ trợ AppArmor.
- Container runtime default profile thay đổi sau update.
- `Localhost` file có thể không được phân phối.
- AppArmor Localhost profile có thể bị load ở complain mode.
- SELinux node có thể ở permissive mode.
- CSI volume labels có thể khác giả định.

Do đó runtime verification phải kiểm tra những điều này ở node pool phù hợp, không dựa hoàn toàn vào manifest.

### 35.4. Policy-as-code skeleton

~~~yaml
# MODEL ONLY, KHÔNG là native K8s admission schema.
pod_security_runtime_policy:
  linux:
    seccomp:
      require_explicit_runtime_default_or_approved_localhost: true
      forbid_unconfined: true
    lsm:
      apparmor_nodes:
        require_runtime_default_or_approved_localhost: true
        verify_enforce_mode: true
      selinux_nodes:
        require_enforcing_on_node: true
        require_approved_types_and_mcs_policy: true
        verify_volume_labeling: true
    privileges:
      forbid_unapproved_privileged: true
      require_nonroot_where_supported: true
      require_no_privilege_escalation: true
      require_drop_all_capabilities: true
    storage:
      prohibit_unapproved_hostpath_and_runtime_socket: true
      use_readonly_rootfs_where_supported: true
      limit_writable_volumes: true
    release:
      check_node_profile_inventory: true
      require_canary_verification: true
      require_incident_rollback_owner: true
~~~

Các field chỉ ghi **yêu cầu tổ chức**. Để enforce phải chuyển thành ValidatingAdmissionPolicy, Kyverno/OPA/Gatekeeper, cluster/node config và CI checks thật; cần tests cho policy exceptions và node-specific characteristics.

### 35.5. Update node và rollback

Một upgrade kernel/CRI/AppArmor/SELinux có thể thay đổi behavior mặc định. Release phải có kiểm tra compatibility, canary node pool, log/audit monitoring và rollback an toàn. Không dùng `--privileged` như cờ “rollback” vì nó có thể làm bỏ qua nhiều lớp bảo vệ.

## 36. Quan sát vận hành: logs, metrics và cảnh báo

### 36.1. Metrics hữu ích

| Metric/signal | Mục đích | Hạn chế |
|---|---|---|
| Seccomp denied syscall count | Phát hiện app hành vi bị chặn/attack | Tùy kernel/audit pipeline; không phải mọi deny đều có log |
| AppArmor DENIED events | Truy vết profile/path permission | Có thể chứa path nhạy cảm |
| SELinux AVC denials | Gắn process context và object label | Cần phân loại permissive/enforcing |
| Pod starts blocked by missing profile | Node provisioning drift | Cần events/CRI logs, không tự là syscall violation |
| Pod restarts/CrashLoopBackOff | Ảnh hưởng availability khi profile sai | Không tự chứng minh lý do seccomp |
| Application `EPERM/EACCES` errors | Lỗi operation | Nhiều lớp có thể gây cùng errno |
| Node profile hash/version drift | Sự khác nhau giữa worker nodes | Cần inventory đáng tin và update |
| SELinux relabel duration | Chậm attach/mount volume | Phụ thuộc CSI/feature gates |
| Seccomp mode/filter count | Kiểm tra process có filter | Không tiết lộ profile allowlist đầy đủ |
| Policy violations/admission denials | Chặn config không hợp baseline | Không xác minh node enforcement |

### 36.2. Không biến security log thành kênh lộ bí mật

AppArmor/SELinux audit records có thể chứa file paths, command names, process IDs, network endpoints; seccomp tracing có thể lộ arguments. Áp redaction, RBAC cho log pipeline, retention, encryption và correlation IDs. Không gửi raw node audit logs lên public chat/ticket.

### 36.3. Alert gắn hành động

- Bất thường số lượng Seccomp deny events sau rollout.
- AppArmor/SELinux denials đồng thời với tăng error rate hoặc 5xx.
- Một node pool mới thiếu `Localhost` profile khiến Pods không start.
- Có Pod chạy `Unconfined` hoặc `privileged` ngoài whitelist.
- SELinux chuyển từ enforcing sang permissive trái change approval.
- Node kernel/runtime profile/version khác baseline sau upgrade.
- PVC mount label mismatch làm nhiều Pods NotReady.
- Container runtime báo không load được security profile.

Ngưỡng cảnh báo phải dựa workload baseline và time window; một deny có thể là policy hoạt động đúng, không phải incident nghiêm trọng. Ưu tiên correlation với attack indicators và user-facing SLO.

### 36.4. Hai bảng điều khiển cần tách

**Security posture dashboard:** profile coverage, mode, privileged/unconfined exceptions, node policy drift, denied operations, default/Localhost profile versions.

**Service health dashboard:** Ready replicas, restart rates, request success/latency, volume mount times, CPU/memory, queue depth. Kết hợp để thấy policy change gây regression mà không kết luận “tắt security để phục hồi”.

## 37. Runbook khi Seccomp/AppArmor/SELinux gây lỗi hoặc phát hiện hành vi lạ

### 37.1. Phân loại nhanh

~~~mermaid
flowchart TD
  ALERT["Pod crash / EPERM / EACCES / denial alert"] --> START{"Container start được?"}
  START -->|"Không"| PROV["Admission / Localhost profile / node capability / mount labeling"]
  START -->|"Có"| ERR{"Có LSM/kernel audit evidence?"}
  ERR -->|"Seccomp"| SC["Đối chiếu syscall + profile action + runtime version"]
  ERR -->|"AppArmor"| AA["Profile name/mode + operation/path"]
  ERR -->|"SELinux"| SE["scontext/tcontext/tclass + MCS + CSI mount"]
  ERR -->|"Không rõ"| OTHER["UID/GID/DAC/capability/mount/readOnly/node"]
  PROV --> FIX["Contain, preserve evidence, approved remediation"]
  SC --> FIX
  AA --> FIX
  SE --> FIX
  OTHER --> FIX
  FIX --> CANARY["Re-test in staging/canary"]
  CANARY --> VERIFY["Check security enforcement + application SLO"]
~~~

### 37.2. Ưu tiên đầu tiên

1. Xác nhận cluster/namespace, Pod/container UID, node/architecture, image digest và thời điểm bắt đầu lỗi.
2. Xác định thay đổi gần nhất: code, image, seccomp profile, AppArmor profile, SELinux policy/CSI, kernel/CRI.
3. Đọc **events và logs đã redacted**, không chia sẻ raw tokens.
4. Chứng minh `securityContext` yêu cầu gì và node có thực thi gì.
5. Tìm audit denial gắn đúng process/time; nếu không có evidence, giữ hypothesis là chưa xác nhận.
6. Không đổi security baseline trong production khi chưa có risk approval/change control.

### 37.3. Khi container chưa khởi động

Nguyên nhân có thể:

- `Localhost` seccomp JSON không tồn tại ở kubelet profile root.
- AppArmor profile name chưa load/không enforce/không tương thích.
- Node không bật AppArmor trong khi Pod yêu cầu explicit profile.
- Policy của PSA/admission chặn `Unconfined`, `privileged` hoặc SELinux custom type.
- Runtime/CRI không hỗ trợ security context cụ thể.
- SELinux volume label/mount conflict làm volume setup fail.
- Image/entrypoint/resources lỗi độc lập với LSM.

Hành động: xác minh events, compatibility, profile provisioning và rollout history. Dùng known-good profile release và node pool đã được quản lý; không thử trực tiếp root/capabilities trên production.

### 37.4. Khi container chạy nhưng operation fail

1. Xác định operation thực: file read/write, process spawn, socket, namespace, signal...
2. Kiểm errno/signal, application stack trace đã scrubbed.
3. Tra seccomp filter action/CRI runtime profile.
4. Tra AppArmor denial hoặc SELinux AVC tương ứng.
5. Tra DAC/ACL, UID/GID, capabilities, read-only mount và namespaced constraints.
6. Thử sửa trên môi trường staging tương đương với dữ liệu giả.
7. Chỉ mở rộng quyền nhỏ nhất cần thiết sau security review.

### 37.5. Khi nghi workload bị compromise

Một deny event bất thường có thể là:

- App hợp lệ cần syscall mới sau upgrade.
- Probe/tool trong container chạy ngoài thiết kế.
- Malicious payload/RCE đang cố gọi syscall rủi ro.
- Một library hoặc init script chưa được kiểm thử.

Triage cần phối hợp AppSec/IR, preserved audit logs, image IDs, process identities và network activity. Nếu có nghi ngờ thực sự, có thể cô lập egress/traffic và rotate credentials theo runbook; **không coi seccomp đã block một syscall là bằng chứng không còn compromise**.

### 37.6. Rollback không được đồng nghĩa bỏ bảo vệ

Thứ tự ưu tiên thường hợp lý:

1. Fix app để không cần operation không an toàn.
2. Sửa cấu hình/volume labels/file ownership theo least privilege.
3. Rollback về known-good image/profile đã duyệt.
4. Tạo thay đổi profile tối thiểu, test và canary.
5. Chỉ xin ngoại lệ tạm khi thật cần, có owner, phạm vi và thời hạn.

Không kích hoạt `Unconfined` trên toàn namespace hoặc `SELinux permissive` trên toàn node như phản xạ “khôi phục availability”.

### 37.7. Đóng incident bằng kiểm chứng

Incident có thể đóng khi evidence cho thấy:

- Operation hợp lệ hoạt động theo SLO sau fix.
- Unauthorized operation vẫn bị chặn ở intended layer.
- Pod không còn crash/restart do profile mismatch.
- Seccomp/AppArmor/SELinux runtime state khớp policy.
- Node mới/auto-scaled nodes có đúng profile/version.
- CI/admission tests và rollback runbook đã cập nhật.
- Không còn secrets/credentials bị lộ qua logs hoặc incident artifacts.

## 38. Bảng chẩn đoán đối chiếu các triệu chứng

| Triệu chứng | Các giả thuyết hợp lý | Không nên làm |
|---|---|---|
| `RuntimeDefault` Pod crash ngay | Syscall needed bị default policy chặn, hoặc lỗi app khác | Tự kết luận seccomp từ restart count |
| `Localhost` container không start | Profile file/name thiếu, architecture mismatch, CRI error | Chuyển Unconfined khi chưa điều tra |
| `Seccomp: 2` nhưng app bị đọc secrets | Filter không chặn file path; app được phép syscall và data | Gọi seccomp thất bại tuyệt đối |
| AppArmor `DENIED` đọc path | Profile không cho access hoặc path mapping sai | Chmod 777 |
| SELinux `avc: denied` trên PVC | Label/MCS mismatch hoặc policy không cho operation | `setenforce 0` trên node |
| `EACCES` không có audit record | DAC, MAC logging disabled, readOnly mounts, ACL | Gán nhãn nguyên nhân chắc chắn |
| `EPERM` khi create namespace | Seccomp, capabilities, LSM, kernel/userns restrictions | Bật `CAP_SYS_ADMIN` vô điều kiện |
| `SIGSYS` sau đổi profile | Seccomp kill/trap hoặc nguyên nhân khác | Bỏ qua exit cause và app logs |
| Pod lên node A chạy, node B fail | Different CRI/LSM/kernel/profile provisioning | Pin Pod vào một node vĩnh viễn không rõ risk |
| PVC mount chậm sau SELinux policy | Relabel volume lớn hoặc CSI capability | Tắt SELinux toàn node |
| Volume có mode 0777 nhưng deny | SELinux/AppArmor MAC vẫn chặn | Đặt mode 0777 rộng hơn |
| Pod chứa `Unconfined` mà PSA Restricted chặn | Admission policy hoạt động đúng | Tắt PSA trên namespace |
| AppArmor `complain` vẫn cho operation | Complain mode là observation không enforce đầy đủ | Báo control đã ngăn lạm dụng |
| Runtime default profile đổi sau upgrade | Containerd/CRI-O/runtime version drift | Coi tag image không đổi là đủ |
| Sidecar chạy không có seccomp explicit | Pod-level inheritance/defaulting hoặc gap | Chỉ kiểm app container |
| Node SELinux-only không chạy AppArmor explicit | Node không hỗ trợ AppArmor requirement | Gắn flag AppArmor giả hoặc đổi Unconfined |
| Pod Running nhưng audit ghi deny liên tục | Policy có thể đang chặn misuse hoặc app bug | Chỉ nhìn màu xanh của Pod |
| Network request bị 403 | App/API authorization hoặc network proxy, không mặc định LSM | Sửa seccomp theo HTTP status |

## 39. Tình huống thực hành và đáp án phân tích

### Tình huống 1 — API cần `openat`

Ứng dụng đọc file cấu hình và gọi `openat`. Nhóm muốn chặn `openat` hoàn toàn để ngăn đọc secrets.

**Phân tích:** chặn syscall có thể làm app không hoạt động, trong khi vấn đề là file/authorization policy. Dùng AppArmor/SELinux/DAC, không mount secrets không cần, kiểm soát allowed paths và app logic.

### Tình huống 2 — Cùng image chạy khác nhau trên CRI-O và containerd

Pods có `RuntimeDefault`, nhưng app chỉ crash trên một node pool.

**Phân tích:** runtime default profiles có thể khác; kiểm version, OCI runtimeSpec, denied syscalls, app architecture và rollout. Không tuyên bố runtime nào “sai” chỉ từ YAML giống nhau.

### Tình huống 3 — AppArmor profile `Localhost` không được nạp

Pod yêu cầu `localhostProfile: approved-api-v2`, node mới không có profile.

**Phân tích:** node provisioning/scheduling issue; phân phối profile đúng tên/version và dùng canary. Đừng cho `Unconfined` để Pod start bằng mọi giá.

### Tình huống 4 — `Localhost` với seccomp và AppArmor bị nhầm

Engineer đặt `seccompProfile.localhostProfile: approved-api-v2` (tên AppArmor) và `appArmorProfile.localhostProfile: profiles/api.json`.

**Phân tích:** hai field có semantics khác nhau. Seccomp cần relative path tới JSON profile của kubelet; AppArmor cần tên profile đã load trên node. Sửa manifest và xác minh node inventory.

### Tình huống 5 — SELinux chặn PVC dù mode 0666

Process và file có mismatched `scontext`/`tcontext` hoặc MCS levels.

**Phân tích:** MAC denial không được sửa bằng chmod 777. Đối chiếu labels, CSI relabel behavior và policy; không disable SELinux.

### Tình huống 6 — PodSpec không có seccomp nhưng process `Seccomp: 2`

Node kubelet bật `SeccompDefault` hoặc runtime áp filter khác.

**Phân tích:** có thể có runtime defaulting. Cần xem kubelet/CRI config và actual filter, không suy spec thiếu field nghĩa không có seccomp, cũng không suy mọi nodes tương tự.

### Tình huống 7 — `Seccomp: 2` nhưng workload khai thác logic API

Attacker gọi API hợp lệ với quyền của app để lấy dữ liệu của tenant khác.

**Phân tích:** seccomp không thay multi-tenant authorization. Sửa app authZ, storage separation, audit và secret/egress protection.

### Tình huống 8 — AppArmor ở complain mode

AppArmor logs nhiều violations nhưng app vẫn ghi file thành công.

**Phân tích:** complain mode dùng để quan sát và học policy, không phải enforce tương đương. Chỉ triển khai enforce mode sau review và canary.

### Tình huống 9 — Seccomp deny nhưng không có AppArmor audit

Một syscall bị `SCMP_ACT_ERRNO` trả `EPERM` trước khi thao tác file xảy ra.

**Phân tích:** không có AppArmor denial là điều có thể xảy ra. Cần xem seccomp runtime/audit; không kết luận AppArmor không hoạt động.

### Tình huống 10 — Init container thiếu securityContext

App container được giới hạn, nhưng init container dùng privileged image để ghi config.

**Phân tích:** kiểm tất cả containers, init và ephemeral. Restricted PSS/admission và profile inheritance cần áp đúng; không coi app-only scan là đủ.

### Tình huống 11 — SELinux level bị copy cho mọi workloads

Operator sao chép `s0:c123,c456` vào tất cả Pods để tránh file permission errors.

**Phân tích:** nguy cơ giảm isolation MCS. Dùng platform-managed labels và storage sharing policy; không hardcode một level toàn cluster.

### Tình huống 12 — Pod labels khẳng định có AppArmor nhưng node không bật

Pod có annotation tự tạo `security=apparmor-enforced`, node Linux không có AppArmor LSM.

**Phân tích:** application labels không phải evidence. Kiểm AppArmor availability/node runtime và `/proc/1/attr/current` nếu được phép.

### Tình huống 13 — Custom profile chặn `futex`

Ứng dụng multithreaded liên tục crash sau khi custom seccomp allowlist chặn synchronization syscall.

**Phân tích:** custom profile thiếu needed syscall. Rollback known-good profile, review language runtime behavior, test under load; không mở toàn bộ syscalls không cần.

### Tình huống 14 — HostPath đến runtime socket

Một Pod sử dụng Docker socket với `seccompProfile: RuntimeDefault` và `appArmorProfile: RuntimeDefault`.

**Phân tích:** runtime socket có thể trao quyền điều khiển daemon lớn hơn giới hạn mong muốn. Không coi hai profile đủ bù cho mount nguy hiểm; chặn hostPath/socket theo PSS/admission.

### Tình huống 15 — AppArmor path allow nhưng file mode chặn

Profile cho đọc `/run/credentials/client.pem`, nhưng UID 10001 không có quyền đọc root-owned `0400`.

**Phân tích:** DAC vẫn chặn. Sửa cơ chế secret delivery/group/ownership theo policy; không tắt AppArmor hoặc chmod 777.

### Tình huống 16 — SELinux file label không được cập nhật sau restore

Backup/PVC restore làm file labels không khớp container domain.

**Phân tích:** kiểm storage restore semantics, CSI mount labeling, file labels và platform-approved remediation. Không tự `chcon -R` trên production shared volume.

### Tình huống 17 — NetworkPolicy không có, app bị SSRF

Workload đã có seccomp và SELinux confinement nhưng một server-side request forgery có thể gọi internal API được mạng cho phép.

**Phân tích:** defense-in-depth cần egress restrictions và app URL allowlist. SELinux/seccomp không thay NetworkPolicy hoặc SSRF controls.

### Tình huống 18 — PSS Restricted chặn Pod có `Unconfined`

CI báo policy violation đối với `seccompProfile.type: Unconfined`.

**Phân tích:** admission đang làm việc theo policy. Sửa workload hoặc xin ngoại lệ được review có thời hạn, không hạ toàn namespace từ Restricted xuống Privileged.

### Tình huống 19 — SIGSYS bị hiểu nhầm thành OOM

Container exit sau khi gọi syscall bị custom seccomp `TRAP`/`KILL_PROCESS`, logs chỉ có “Bad system call”.

**Phân tích:** kiểm signal/exit reason, seccomp action/audit, không gán OOM chỉ từ exit code. Memory OOM có kernel/cgroup evidence khác.

### Tình huống 20 — `Read-only file system` khi ghi cache

Ứng dụng không thể ghi vào `/var/cache/app` sau khi bật read-only rootfs, rồi nhóm đề xuất tắt AppArmor.

**Phân tích:** mount/rootfs mới là nguyên nhân hợp lý; chuyển cache sang bounded `emptyDir`/tmpfs với quyền đúng. Tắt AppArmor không sửa read-only mount.

### Tình huống 21 — Một node SELinux permissive

Trong node pool 10 nodes, một node vô tình chuyển sang permissive, Pod vẫn chạy và YAML không đổi.

**Phân tích:** security drift ở node. Quarantine node theo quy trình, kiểm tra lịch sử thay đổi và provisioning, khôi phục enforcing qua platform change control. PodSpec không chứng minh mode.

### Tình huống 22 — Có nhiều denial events sau code deploy

Application release mới kích hoạt feature chưa được test, AppArmor denied file writes.

**Phân tích:** xác minh operation có cần và an toàn, sửa app/write paths trước, chỉ mở rộng profile tối thiểu nếu được approve. Test feature path và canary trước rollout.

### Tình huống 23 — File AppArmor `Localhost` có đúng tên nhưng khác rules

Hai nodes đều load `approved-api-v2` nhưng hash policy khác nhau.

**Phân tích:** tên không phải integrity proof. Provisioning phải xác minh source/version/hash và enforce mode theo node; redeploy approved artifact, tránh silent config drift.

### Tình huống 24 — Người dùng đề nghị disable SELinux để test nhanh

Production đang báo AVC denial cho PVC, thời hạn sửa lỗi gấp.

**Phân tích:** không làm thao tác vô hiệu bảo vệ node. Tạo lab clone có dữ liệu giả, audit scontext/tcontext, xác minh MCS/CSI behavior, chọn remediation/rollback có phê duyệt.

### Câu hỏi tự kiểm ngắn

1. `SeccompProfile` có lọc theo pathname một cách đầy đủ không? **Không.**
2. `RuntimeDefault` có cùng allowlist trên mọi runtime không? **Không.**
3. Seccomp `Localhost` trỏ profile JSON ở đâu? **Tương đối với kubelet seccomp profile root trên node.**
4. AppArmor `Localhost` dùng path JSON hay tên profile? **Tên profile đã load.**
5. AppArmor `complain` và `enforce` có giống nhau không? **Không.**
6. SELinux dựa chủ yếu vào file path string hay labels/types? **Labels/types/MCS theo policy.**
7. POSIX mode 0777 có vượt được SELinux MAC deny không? **Không.**
8. Pod có `seLinuxOptions` có tự bật SELinux nếu node tắt không? **Không.**
9. PSS Restricted có cho `seccompProfile: Unconfined` không? **Không.**
10. `Seccomp: 2` chứng minh một syscall cụ thể sẽ bị chặn không? **Không.**
11. `EPERM` chỉ xuất hiện do seccomp không? **Không.**
12. AppArmor profile chưa nạp có được kubelet tự tải từ registry không? **Không.**
13. Cần kiểm init/sidecar/ephemeral containers không? **Có.**
14. Rootless/non-root có thay seccomp/LSM không? **Không.**
15. Pod Ready có chắc process đang ở AppArmor enforce mode không? **Không.**
16. Có thể dùng SELinux cùng seccomp để giảm rủi ro không? **Có khi node/kernel/CRI hỗ trợ.**
17. Read-only rootfs có khiến `emptyDir` tự read-only không? **Không.**
18. Log một denied syscall có chứng minh workload compromise không? **Không nhất thiết.**
19. Unconfined có phải rollback ưu tiên không? **Không.**
20. Test fixture PASS có chứng minh production enforcement PASS không? **Không.**

## 40. Checklist triển khai Seccomp + AppArmor/SELinux

### A. Threat model và phạm vi

- [ ] Mỗi workload có owner, mục đích và threat model đối với kernel/file/network.
- [ ] Xác định nguồn user input, RCE/parser paths và các operations hệ thống thật sự cần.
- [ ] Phân biệt security controls ở build, registry, admission, runtime và ứng dụng.
- [ ] Biết node pool nào hỗ trợ AppArmor, SELinux, seccomp, kernel/CRI versions nào.
- [ ] Không xem Linux Seccomp/AppArmor/SELinux là giải pháp áp dụng y hệt cho Windows Pods.
- [ ] Có giới hạn risk/exception và attack surface của hostPath/runtime sockets.

### B. Seccomp profile

- [ ] Đặt explicit `seccompProfile.type: RuntimeDefault` hoặc approved `Localhost` cho Linux workloads theo policy.
- [ ] Không dùng `Unconfined` ngoài ngoại lệ có phê duyệt.
- [ ] Hiểu `SeccompDefault` node setting, không tự cho rằng cluster version đã bật.
- [ ] Test default profile trên CRI/OS/kernel architectures đang chạy.
- [ ] Nếu `Localhost`: profile JSON tồn tại đúng kubelet root path trên tất cả target nodes.
- [ ] Custom profile có code review, owner/version/hash, test/syscall coverage.
- [ ] Biết `O_NOFOLLOW`/filesystem permissions không thuộc khả năng đầy đủ của seccomp.
- [ ] Phân biệt `SCMP_ACT_ERRNO`, `KILL`, `TRAP`, `LOG` và xử lý lỗi phù hợp.
- [ ] Không đưa debug/privileged exceptions vào production mà thiếu compensating controls.
- [ ] Kiểm tra regular/init/ephemeral containers và Pod-level inheritance.

### C. AppArmor (nếu node dùng AppArmor)

- [ ] Node/kernel có AppArmor enabled và runtime support.
- [ ] `appArmorProfile.type` được cấu hình theo version Kubernetes thích hợp.
- [ ] `RuntimeDefault`/approved `Localhost` được sử dụng, tránh `Unconfined`.
- [ ] Nếu `Localhost`: profile **name** được load trên mọi eligible node.
- [ ] AppArmor profile ở **enforce mode**, không nhầm complain với enforcement.
- [ ] Có inventory/rules/hash và provisioning khi autoscaler thêm node.
- [ ] Profile bảo vệ các paths/capabilities/network cần theo threat model.
- [ ] Không cho app tự load/replace node AppArmor policies.
- [ ] Có audit denial monitoring và redaction.
- [ ] Tránh dùng legacy annotation khi field mới đã được hỗ trợ và review precedence.

### D. SELinux (nếu node dùng SELinux)

- [ ] SELinux enabled và enforcing trên những worker nodes yêu cầu.
- [ ] Process contexts/domain types và file/volume labels được xác minh.
- [ ] Không hardcode cùng MCS level cho nhiều Pods khác trust domain.
- [ ] `seLinuxOptions` chỉ được override khi có use case và platform approval.
- [ ] SELinux types/user/role tuân PSS version và distro policy.
- [ ] Shared PVC ownership/MCS compatibility được thiết kế theo CSI semantics.
- [ ] Kiểm tra recursive relabel vs mount-option label theo feature gates/driver support.
- [ ] Không chạy `setenforce 0`, `chcon -R` trên node/shared volume tùy tiện.
- [ ] AVC denials có audit pipeline, retention và response owner.
- [ ] Restore/backup/upgrade giữ đúng labels và kiểm thử khả năng mount.

### E. Pod Security và privileges

- [ ] Áp PSA Baseline/Restricted phù hợp namespace/workload, dùng enforce khi có chủ đích.
- [ ] Biết khác nhau giữa PSA warn/audit và enforce.
- [ ] Container chạy non-root khi hỗ trợ.
- [ ] `allowPrivilegeEscalation=false` và drop ALL capabilities nếu workload tương thích.
- [ ] `readOnlyRootFilesystem=true` ở các workloads hỗ trợ; writable mounts tối thiểu.
- [ ] Không cấp hostPID/hostNetwork/privileged/hostPath ngoài policy.
- [ ] ServiceAccount token và RBAC hạn quyền; không lộ credentials qua logs/proc args.
- [ ] NetworkPolicy/egress và application-level authorization vẫn được áp.
- [ ] Resources/quotas và readiness/liveness thiết kế tránh restart storm khi policy lỗi.

### F. CI, admission và rollout

- [ ] CI kiểm image digest, SBOM/CVE/secret scan và PodSpec schema.
- [ ] Admission kiểm type, approved profile paths/names, OS/version và exceptions.
- [ ] Có tests cho syscall/path/volume use cases **hợp lệ** và negative cases an toàn.
- [ ] Mọi target node có profile artifacts đúng version/hash.
- [ ] Node auto-scaling/upgrade được kiểm tra profile readiness.
- [ ] Canary trên nhiều kernel/CRI/architecture/LSM node classes.
- [ ] Có SLO + denial/restart metrics và rollback về known-good profile.
- [ ] Runtime readback xác minh process seccomp mode và AppArmor/SELinux context.
- [ ] không coi Git YAML PASS là toàn bộ runtime enforcement PASS.

### G. Incident và evidence

- [ ] Có runbook phân loại `EPERM`/`EACCES`/`SIGSYS`/AppArmor DENIED/SELinux AVC.
- [ ] Events/logs/audit có timestamps, process/Pod/node IDs và được redacted.
- [ ] Có cách xử lý profile thiếu trên node mà không bỏ enforcement.
- [ ] Incident đã đánh giá khả năng RCE/abuse nếu denials bất thường.
- [ ] Có owner/approver cho ngoại lệ và expiry deadline.
- [ ] Hậu kiểm chứng minh chức năng và policy đều còn hiệu lực.

## 41. Rubric đánh giá kiến thức và thực hành

### 41.1. Bảng tiêu chí

| Tiêu chí | Bằng chứng đạt | Chưa đạt nếu |
|---|---|---|
| Threat model | Nêu rõ syscalls, file labels, privileges và data access risk | Chỉ liệt kê tên security controls |
| Seccomp concepts | Phân biệt syscall filter và file/path authorization | Coi seccomp là firewall filesystem |
| `RuntimeDefault` | Hiểu phụ thuộc CRI/node và SeccompDefault | Khẳng định default giống nhau toàn cluster |
| Seccomp `Localhost` | Đúng relative JSON path, versioned node provisioning | Nhầm với AppArmor profile name |
| Seccomp actions | Phân biệt ERRNO/TRAP/KILL/LOG và impact | Gọi mọi deny là SIGSYS |
| AppArmor | Hiểu profile name, enforce/complain và path policy | Tưởng profile exists từ YAML thôi |
| SELinux | Giải thích process type, file type, MCS và AVC | Chỉ chmod 777 hoặc tắt SELinux |
| Volume labeling | Phân biệt CSI support và relabel/label behavior | Dùng cùng MCS cho mọi tenant |
| Pod Security Standards | Hiểu Baseline/Restricted và enforce vs warn/audit | Tin PSS tự phân phối Localhost profile |
| Container scopes | Kiểm app/init/sidecar/ephemeral inheritance | Chỉ xét một container |
| Debugging | Dựa vào audit/timestamps/PodSpec/runtime evidence | Gán mọi EPERM cho seccomp |
| Runtime validation | Dùng `/proc/1/status`, `attr/current`, platform evidence | Chỉ dựa source Git YAML |
| Lab A/B | Precedence, static syscall reasoning đúng | Chạy syscalls nguy hiểm trên host |
| Lab C/D | Phân loại denial và giới hạn path fixture đúng | Dùng mock làm AppArmor security control |
| Lab E/F | SELinux labels và policy linter, biết giới hạn | Gọi Python fixture là kernel enforcement |
| Lab G | Kubernetes metadata-only trong namespace được phép | Lấy Secret/token hoặc nâng quyền |
| Lab H | Canary/rollback profile, node readiness/owner rõ | Đổi toàn cluster Unconfined |
| Incident remediation | Có root cause, approved fix, validation và risk | Đóng vì Pod Ready/ít audit events |
| Evidence quality | PASS/FAIL/NOT_EXECUTED và giới hạn rõ | Bịa kết quả production |

### 41.2. Báo cáo nộp bài mẫu

~~~text
Lesson: pod-security-005
Module: DEVSECOPS_CONTAINER_SECURITY
Topic: SeccompProfile và tích hợp AppArmor hoặc SELinux
Scope: synthetic fixtures / authorized Kubernetes test namespace
No privileged production changes: YES / NO

Workload and environment:
  cluster / namespace / Pod UID / container names:
  Linux distribution / kernel / node pool:
  kubelet / CRI version and architecture:
  image digest and service owner:

Seccomp assessment:
  Pod-level type and per-container overrides:
  SeccompDefault node state if known:
  RuntimeDefault/Localhost profile version/path:
  Observed Seccomp mode/filter count:
  Denied syscalls / reason / redacted evidence:

MAC assessment:
  LSM deployed: AppArmor / SELinux / OTHER / UNKNOWN
  AppArmor profile name and enforce/complain state:
  SELinux process/file labels and MCS if applicable:
  Volume/CSI relabeling assumptions and evidence:
  Node profile availability and drift:

Pod baseline:
  PSA enforce/warn/audit policy and version:
  runAsNonRoot, capabilities, no_new_privs:
  privileged/hostPath/runtime socket exposure:
  readonly rootfs and bounded writable paths:
  ServiceAccount/RBAC/network controls:

Labs:
  A profile precedence fixture: PASS / FAIL / NOT_EXECUTED
  B syscall decision fixture: PASS / FAIL / NOT_EXECUTED
  C denial classification: PASS / FAIL / NOT_EXECUTED
  D AppArmor path fixture: PASS / FAIL / NOT_EXECUTED
  E SELinux label fixture: PASS / FAIL / NOT_EXECUTED
  F Pod policy fixture: PASS / FAIL / NOT_EXECUTED
  G optional read-only Kubernetes inspection: PASS / FAIL / NOT_EXECUTED
  H rollback incident tabletop: PASS / FAIL / NOT_EXECUTED

Risk and action:
  observed finding:
  root-cause hypothesis and evidence:
  remediation + compensating controls:
  owner and approved exception expiry if any:
  canary/SLO and post-change verification:
  remaining unknowns:
~~~

### 41.3. Nguyên tắc chấm bài

Một người học có thể đạt điểm cao với lab mô phỏng đầy đủ **và nêu rõ phần nào chưa kiểm chứng được trên Kubernetes thực**. Ngược lại, một người chạy `kubectl` trên production rồi không cung cấp evidence/redaction và không biết nguyên nhân `EPERM` không được đánh giá cao chỉ vì đã thao tác cluster thật.

### 41.4. Dọn môi trường học

Các lab Python A–F chỉ dùng fixtures in memory và không tạo Kubernetes objects. Lab G không thay file/profile/PodSpec. Lab H là diễn tập trên giấy.

Nếu tổ chức xây một môi trường lab riêng ngoài phạm vi mẫu, chỉ xóa resources do chính bạn tạo và có ownership/approval. Không dùng `kubectl delete pods --all`, `docker system prune`, `rm -rf /var/lib/kubelet/seccomp` hoặc thao tác đổi SELinux mode để dọn bài.

## 42. Tài liệu tham khảo đáng tin cậy

Chính sách và API Kubernetes thay đổi theo phiên bản; thông tin trong bài phải được đối chiếu với tài liệu của **Kubernetes, kernel, container runtime và distribution** thực sự dùng. Các nguồn dưới đây bao phủ ba lớp Seccomp, AppArmor và SELinux:

1. [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — `RuntimeDefault`, `Localhost`, actions và `SeccompDefault`.
2. [Kubernetes — Seccomp and Kubernetes](https://kubernetes.io/docs/reference/node/seccomp/) — Pod/container profile precedence và node behavior.
3. [Kubernetes — Restrict a Container's Access to Resources with AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) — `appArmorProfile`, profile names và modes.
4. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — `seLinuxOptions`, UID/GID, capabilities, AppArmor/Seccomp.
5. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted controls theo phiên bản.
6. [Kubernetes — Enforce Pod Security Standards at Namespace Level](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — PSA labels.
7. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — khác biệt admission/validating/mutating.
8. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — mounts, `emptyDir` và Kubernetes volume behavior.
9. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — CSI/PVC và volume lifecycle.
10. [Kubernetes — Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/) — LSM, namespaces, capabilities và seccomp overview.
11. [Linux kernel seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html) — syscall filtering internals và actions.
12. [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — system call API, filter operations.
13. [Linux prctl(2)](https://man7.org/linux/man-pages/man2/prctl.2.html) — `PR_SET_SECCOMP` và `no_new_privs` liên quan.
14. [AppArmor documentation](https://apparmor.net/) — AppArmor policy language, enforce/complain và tooling.
15. [Ubuntu AppArmor documentation](https://documentation.ubuntu.com/server/how-to/security/apparmor/) — profiles, auditing và configuration.
16. [SELinux Project Wiki](https://selinuxproject.org/page/Main_Page) — SELinux concepts/type enforcement/MLS.
17. [Red Hat SELinux documentation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/) — type contexts, AVC logs, container policy và relabeling.
18. [OCI Runtime Specification — Linux seccomp](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md) — JSON seccomp object và runtime configuration.
19. [OCI Image Specification](https://github.com/opencontainers/image-spec) — artifact/platform/image references cho release.
20. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — recommended hardening controls.
21. [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — capabilities, filesystem, Docker socket và profiles.
22. [CNCF Kubernetes Security Best Practices Whitepaper](https://github.com/cncf/tag-security/tree/main/security-whitepaper) — threat modeling và defense-in-depth references.

### 42.1. Lưu ý về các tính năng SELinux volume mới

SELinux volume labeling và mount optimization có thay đổi theo Kubernetes releases, feature gates và CSI drivers; không sao chép một ví dụ từ phiên bản mới vào cluster cũ rồi tự kết luận feature đã GA/bật mặc định. Xem đặc biệt [Kubernetes — SELinux Volume Label Changes](https://kubernetes.io/blog/2026/04/22/breaking-changes-in-selinux-volume-labeling/) và phần `Efficient SELinux volume relabeling` trong Security Context docs theo cluster version.

## 43. Tổng kết: chặn đúng lớp, chứng minh đúng runtime

Trong DevSecOps container security, **Seccomp**, **AppArmor** và **SELinux** không phải ba tên gọi cho một tính năng. Chúng hạn chế các hành vi khác nhau: system calls, chương trình/đường dẫn và security labels. Kết hợp đúng các lớp này giúp giảm khả năng một container bị khai thác lạm dụng Linux kernel, truy cập file hoặc volumes vượt mục đích, đồng thời tránh phá ứng dụng do custom policy quá chặt.

Tám điểm cần nhớ:

1. **Seccomp giới hạn syscalls:** ưu tiên `RuntimeDefault` khi tương thích, dùng `Localhost` có kiểm soát và hiểu `Unconfined` làm tăng rủi ro. Syscall allowlist không thay file/path authorization.
2. **AppArmor giới hạn thao tác của process theo profile:** `RuntimeDefault` cần runtime/node support; `Localhost` là tên profile đã load; enforce khác complain, và profile name không tự chứng minh policy chặt.
3. **SELinux kiểm soát bằng labels/types/MCS:** process/file contexts, volume labels và CSI support phải tương thích; không tự hardcode một MCS level cho mọi tenant hay tắt SELinux để sửa `EACCES`.
4. **Phối hợp với quyền Linux:** non-root UID/GID, drop capabilities, `no_new_privs`, read-only rootfs, giới hạn mounts, ServiceAccount RBAC và network policy vẫn là các lớp không thể thiếu.
5. **Không nhầm cấu hình với thực thi:** Kubernetes `securityContext` và PSS/PSA thể hiện mong muốn/admission; cần kernel/CRI/LSM availability, node profile provisioning, process state và audit evidence.
6. **Chẩn đoán theo nguyên nhân:** `EPERM`/`EACCES` có nhiều nguồn; đọc syscall/filter, AppArmor denial, SELinux AVC, DAC/ACL, mount flags và Pod events trước khi sửa.
7. **Rollout có trách nhiệm:** versioned profiles, node bootstrap readiness, tests trên nhiều architectures, canary/SLO, rollback về approved profile và exceptions có hạn; không dùng `Unconfined`/`privileged` như phương án khắc phục mặc định.
8. **Giữ thực hành an toàn và có bằng chứng:** labs dùng fixtures hoặc Kubernetes read-only theo quyền; không chạy syscall nguy hiểm, không thay LSM host, không lộ tokens và không tự tuyên bố production PASS khi chỉ mô phỏng.

Với module **DEVSECOPS_CONTAINER_SECURITY**, mục tiêu cuối cùng của bài không phải chỉ có YAML nhìn “đúng chuẩn”, mà là trả lời được: **“Syscalls nào ứng dụng cần, AppArmor hoặc SELinux đang thực thi policy nào trên đúng node và process, những dữ liệu nào vẫn có thể bị truy cập, và bằng chứng nào chứng minh cả bảo mật lẫn khả năng phục vụ đều được giữ sau thay đổi?”**









