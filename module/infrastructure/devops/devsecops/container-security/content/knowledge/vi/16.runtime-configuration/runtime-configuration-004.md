# Áp dụng hồ sơ seccomp và chính sách truy cập bắt buộc

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Cấu hình runtime  
> **Chủ đề:** Áp dụng hồ sơ seccomp và chính sách truy cập bắt buộc  
>
> **Tình huống trọng tâm:** Một service chạy dưới UID không phải root, đã drop Linux capabilities và dùng image tối giản. Một lỗ hổng trong thư viện xử lý tài liệu vẫn cho phép attacker điều khiển một phần process. Làm thế nào **seccomp** giới hạn system calls có thể bị lạm dụng, còn **AppArmor/SELinux** hạn chế những file, process và tài nguyên được truy cập? Làm sao chứng minh các chính sách ấy **thực sự được kernel áp dụng** trong Docker/Kubernetes, không chỉ xuất hiện dưới dạng YAML đẹp?

## 1. Mục tiêu và phạm vi học tập

Trong mô hình Linux container, các tiến trình chia sẻ **kernel của node**; image và namespaces không tạo ra kernel độc lập. Khi một ứng dụng gặp RCE hoặc logic bug, giới hạn syscall và cơ chế **Mandatory Access Control (MAC)** là hai lớp quan trọng để hạn chế hành động hậu khai thác. Chúng bổ sung chứ không thay cho image security, non-root UID, capability dropping, secrets, network policy và patching.

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **DAC** (UID/GID, file mode bits), **capabilities**, **seccomp**, **AppArmor**, **SELinux**, namespaces, cgroups và read-only filesystem.
2. Nêu điều kiện cần để Linux seccomp hoạt động: kernel/runtime hỗ trợ, bộ lọc gắn vào tiến trình và con cháu, syscall/architecture thực tế phù hợp.
3. Đọc cấu trúc JSON seccomp (OCI/runtime-compatible) với `defaultAction`, `architectures`, `syscalls`, `action` và lọc đối số khi có.
4. Phân biệt `SCMP_ACT_ALLOW`, `SCMP_ACT_ERRNO`, `SCMP_ACT_KILL_PROCESS`, `SCMP_ACT_LOG`, `SCMP_ACT_TRACE` và `SCMP_ACT_NOTIFY` với rủi ro của mỗi cách dùng.
5. Áp dụng `RuntimeDefault` hoặc `Localhost` cho Pod/container; hiểu `Unconfined` và khác biệt khi kubelet `seccompDefault` được bật/tắt.
6. Đọc profile AppArmor, so sánh `enforce` với `complain`, dùng `RuntimeDefault`/`Localhost` trong Kubernetes khi node có AppArmor.
7. Hiểu SELinux security contexts `user:role:type:level`, type enforcement, MCS isolation và vì sao volume labeling là một phần không thể bỏ qua.
8. Giải thích vì sao **seccomp không phải path-based firewall** và SELinux/AppArmor không thay chức năng lọc syscall.
9. Xây ma trận privilege + seccomp + MAC + volumes + runtime type cho Docker, containerd/CRI-O, Podman và Kubernetes.
10. Kiểm tra bằng chứng từ `/proc/<pid>/status`, `/proc/<pid>/attr/current`, AppArmor status, `ls -Z`/`ps -Z`, audit logs và Pod spec với quyền phù hợp.
11. Thiết kế hồ sơ theo **least privilege**, thử nghiệm tương thích theo architecture/runtime version, tránh sao chép blind allowlist từ workload khác.
12. Phân loại `EPERM`/`EACCES`/`SIGSYS`, AppArmor `DENIED`, SELinux AVC, container startup failure, policy missing và scheduler/node mismatch.
13. Thiết kế CI/CD admission gates, profile distribution, profile versioning, canary, rollback và runtime drift monitoring.
14. Thực hiện 8 labs an toàn — có lựa chọn tabletop không cần root và bước tùy chọn chỉ trong VM/cluster lab được phép.

Bài nằm trong **DEVSECOPS_CONTAINER_SECURITY**, kết nối bảo mật container từ build/SBOM/registry/image signing đến giảm đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Không yêu cầu chạy mã khai thác, sửa kernel của máy người dùng hoặc thay đổi bảo mật production.

**Quy ước an toàn:** Phần lớn lệnh bên dưới chỉ đọc. Những lệnh **tạo container, load profile AppArmor hoặc relabel SELinux** là tác vụ có side effects và được ghi rõ **LAB-ONLY**; chỉ thực hiện trên VM/nodes và namespaces dành riêng được cấp phép, có snapshot/backup và kế hoạch hoàn nguyên. Không chạy các profile thử nghiệm `defaultAction: SCMP_ACT_ALLOW` hoặc policy `Unconfined` trong production.

## 2. Mô hình phòng thủ: vì sao cần cả seccomp và MAC?

### 2.1. Ranh giới quyền trong Linux container

Một container không mặc nhiên là sandbox tuyệt đối: kernel vẫn xử lý syscalls đến từ các tiến trình bên trong. Attack surface gồm kernel APIs, filesystem mounts, IPC, device nodes, process interaction, kernel keyring, namespaces và resource controls.

```mermaid
flowchart TD
    INPUT["Untrusted input / compromised app"] --> PROCESS["Container process"]
    PROCESS --> USER["UID/GID + DAC checks"]
    PROCESS --> CAP["Capabilities + no-new-privileges"]
    PROCESS --> SECCOMP["seccomp-BPF: lọc syscall & arguments"]
    PROCESS --> MAC["AppArmor / SELinux: MAC policy"]
    PROCESS --> NS["Namespaces / cgroups / mount isolation"]
    USER --> KERNEL["Shared Linux kernel"]
    CAP --> KERNEL
    SECCOMP --> KERNEL
    MAC --> KERNEL
    NS --> KERNEL
    KERNEL --> RESOURCE["Host resources, devices, files, processes"]
```

Sơ đồ chỉ thể hiện **các lớp kiểm soát**, không khẳng định kernel xử lý chúng theo thứ tự đơn giản từng bước hoặc mọi yêu cầu luôn đi qua tất cả lớp như một chuỗi.

### 2.2. Bảng trách nhiệm

| Cơ chế | Kiểm soát chủ yếu | Điểm mạnh | Không thay thế |
|---|---|---|---|
| **Namespaces** | Tầm nhìn PID, mount, network, user, IPC... | Cô lập tên/tài nguyên | Không ngăn mọi syscall hợp lệ tới kernel |
| **Cgroups** | CPU, memory, process/resource accounting | Giảm DoS tài nguyên | Không quyết định file path được đọc |
| **DAC/UID/GID** | Owner/group/mode và ACL | Quyền file cơ bản | Privileged account hoặc vulnerability có thể vượt trong một số điều kiện |
| **Linux capabilities** | Chia nhỏ quyền root | Drop `CAP_SYS_ADMIN`, `CAP_NET_RAW`... | Không giới hạn mọi syscall/path |
| **`no_new_privs`** | Không tăng privilege qua exec | Chặn một số đường setuid/file capabilities escalation | Không kiểm soát ứng dụng đang có quyền gì |
| **seccomp** | Syscall number/arguments | Thu hẹp kernel API surface | Không xem tên file/path nội dung một cách tổng quát |
| **AppArmor** | Profile chủ yếu theo path, file operations, capabilities/network và rules | Dễ mô tả policy theo đường dẫn ứng dụng | Không phải bộ lọc syscall tổng quát |
| **SELinux** | Label/type-based MAC (TE, roles, MCS) | Bảo vệ theo subject/object security contexts | Không tự thay seccomp hay patching |
| **Read-only rootfs** | Chặn ghi vào rootfs mount | Giảm thay đổi file image | Writable volumes vẫn có thể nhận writes |
| **NetworkPolicy** | Kết nối mạng Pod theo policy/CNI | Giảm network exposure | Không chặn truy cập host files qua mount |

### 2.3. Ví dụ RCE và ba lớp hạn chế

Giả sử parser bị RCE nhưng process đã chạy trong container có:

- Không phải UID 0, `allowPrivilegeEscalation: false`.
- Capabilities `drop: ["ALL"]`.
- `seccompProfile: RuntimeDefault`.
- AppArmor profile tùy chỉnh chỉ cho ghi `/var/cache/app/**`, không cho đọc `/run/secrets/**` ngoài nhu cầu, hoặc SELinux type/volume labels tương ứng.

Kẻ tấn công có thể chạy **một số syscalls được phép** và thao tác files trong phạm vi process; nhưng một số syscalls nhạy cảm bị deny, và một số truy cập file được MAC deny. **Không kết luận chắc RCE đã bị vô hiệu hóa**: nếu ứng dụng vẫn có API token trong memory hoặc mount, attacker vẫn có thể làm điều hợp lệ trong privileges đó. Các lớp trên là **risk reduction**, không phải chứng minh không thể bị tấn công.

### 2.4. Chính sách không hiệu lực chỉ vì có file

Một file `seccomp.json` trong Git **chưa bảo vệ** container nào nếu runtime không load nó. Một profile AppArmor trong `/etc/apparmor.d` chưa chắc được kernel load và gắn đúng process. Một SELinux label đúng trong YAML không đảm bảo host bật SELinux enforcing hoặc storage driver hỗ trợ label.

Phải kiểm **cấu hình → runtime effective state → negative test → audit evidence**.

## 3. Seccomp là gì và giới hạn thế nào?

### 3.1. BPF syscall filtering

**Secure Computing (seccomp)** là tính năng kernel Linux cho phép giới hạn system calls mà một tiến trình được thực hiện. Trong chế độ filter (seccomp-BPF), một bộ lọc quyết định dựa vào:

- Syscall number.
- CPU architecture và ABI.
- Một số **giá trị đối số syscall**.
- Action/errno theo các rules đã khai báo.
- Những điều kiện kernel/libseccomp hỗ trợ.

Bộ lọc chạy tại điểm vào syscall. Nó giúp giảm cơ hội tương tác với các APIs kernel không cần thiết.

### 3.2. Seccomp không hiểu file paths theo nghĩa filesystem policy

Với `openat(dirfd, pathname_ptr, flags, mode)`, BPF chỉ thấy các số/địa chỉ con trỏ; nó **không phải engine có thể đọc an toàn tên file mà con trỏ trỏ tới**. Vì vậy không xây một chính sách seccomp “chỉ cho đọc `/etc/ca-certificates/**`” theo cách AppArmor/SELinux làm.

Muốn kiểm path/label/file access:

- Dùng AppArmor rules hoặc SELinux policy.
- Dùng mount namespaces, read-only rootfs, mounts thích hợp.
- Dùng DAC/UID/GID và volume permissions.
- Dùng application authorization khi cần kiểm nội dung/operation semantics.

### 3.3. Bộ lọc áp lên process, không chỉ file trong image

Một seccomp profile được áp khi container runtime tạo process. Nó được inherited theo Linux seccomp semantics khi tạo process con, tùy trường hợp thao tác. Đổi JSON trên đĩa sau khi container đã chạy **không tự thay bộ lọc đang gắn vào process**. Thường cần rollout/restart với profile mới.

### 3.4. Seccomp không phải “block kernel exploits”

Một syscall được allow vẫn có thể chứa bug; seccomp cũng không loại bỏ mọi kernel attack paths. Việc chọn allowlist/denylist phải dựa trên behavior/ABI thực và cập nhật khi kernel/runtime/ứng dụng thay đổi.

## 4. Các action seccomp và cách diễn giải

### 4.1. Các action cơ bản

| Action | Hiệu quả | Giá trị vận hành |
|---|---|---|
| `SCMP_ACT_ALLOW` | Cho syscall đi qua filter tới kiểm soát kernel khác | Cần cho syscalls ứng dụng sử dụng |
| `SCMP_ACT_ERRNO` | Syscall không được thực thi, trả errno được cấu hình (ví dụ EPERM) | Thích hợp deny có kiểm soát |
| `SCMP_ACT_KILL_PROCESS` | Kết thúc process/thread group theo kernel semantics | Cứng rắn, dễ gây outage nếu cấu hình sai |
| `SCMP_ACT_KILL_THREAD` / `SCMP_ACT_KILL` | Kết thúc thread gọi syscall (legacy/variant) | Có thể tạo trạng thái process khó debug |
| `SCMP_ACT_TRAP` | Gửi `SIGSYS`, cho signal handler cơ hội xử lý | Debug/test nâng cao, không mặc định khuyến nghị |
| `SCMP_ACT_LOG` | Log khi action áp dụng, nhưng syscall vẫn có thể chạy | Phù hợp quan sát, **không phải deny** |
| `SCMP_ACT_TRACE` | Cho tracer tương tác theo kernel semantics | Phụ thuộc ptrace/kernel, không phải chế độ audit an toàn mặc định |
| `SCMP_ACT_NOTIFY` | Forward tới supervisor userspace quyết định | Phức tạp, ranh giới trust/TOCTOU, phải thiết kế riêng |

Hỗ trợ actions có thể phụ thuộc kernel, libseccomp, runc/containerd/CRI-O và config. Không chọn `SCMP_ACT_NOTIFY` vì nghe có vẻ “mạnh hơn” nếu chưa hiểu supervisor permissions và fail behavior.

### 4.2. `EPERM` và `EACCES` không đủ để gán thủ phạm

`Operation not permitted` có thể đến từ seccomp `ERRNO`, thiếu capability, DAC/MAC deny hoặc một policy khác. `Permission denied` cũng có thể đến từ nhiều nguồn. Phải đối chiếu audit logs, effective profile và test context.

### 4.3. Thử nghiệm `LOG` trước khi `ERRNO`

Một chiến lược học least privilege:

1. Thu actual syscalls từ workload lab/test đủ scope.
2. Ghi các syscalls nghiêm trọng/có thể disable.
3. Dùng logging/observability trong môi trường an toàn khi có hỗ trợ.
4. Tạo profile không chặn workload hợp lệ.
5. Negative-test các syscalls không cần.
6. Dùng `ERRNO` hoặc `KILL` chỉ khi risk và behavior đã hiểu.
7. Canary, monitor, rollback và version profile.

**Lưu ý:** `SCMP_ACT_LOG` không tự bao phủ mọi syscall audit trên mọi kernel; cần kiểm audit/seccomp log configuration, rate limits và collector coverage.

### 4.4. Hành vi khi quy tắc chồng lấn

Linux seccomp có action precedence và multiple filters semantics; rules không luôn là “first match wins” theo thứ tự JSON mà người viết tưởng. Với một syscall, kernel/libseccomp có logic action precedence riêng. Tránh profile có nhiều action mâu thuẫn rồi đoán kết quả. Kiểm bằng test trên kernel/runtime đích.

## 5. Docker default seccomp profile

### 5.1. Default là baseline, không phải “mọi syscalls đều được phép”

Docker Engine thường áp một seccomp default profile khi môi trường hỗ trợ. Theo tài liệu Docker, profile mặc định theo hướng **deny by default** bằng `SCMP_ACT_ERRNO` và allow nhiều syscalls phổ biến, kèm các rules cho architecture/arguments; nó hạn chế các calls nhạy cảm. Nội dung chính xác thay theo phiên bản.

Ví dụ syscall thường bị hạn chế hoặc có điều kiện:

- `bpf` (tương tác với eBPF kernel APIs).
- `keyctl`/`add_key` (kernel keyring).
- `unshare` và các biến thể namespace creation.
- `mount`, `umount2`.
- `init_module`/`finit_module` (kernel modules).
- `ptrace` trong một số điều kiện profile.
- `socket` với một số address families bị hạn chế tùy phiên bản.

**Không viết một danh sách cố định “Docker luôn block chính xác X syscalls”** vì default profile phát triển theo kernel/CVE/engine release; xem chính sách thực sự đang dùng.

### 5.2. Docker options

```bash
# Chỉ là ví dụ CLI, trên Docker LAB được cấp phép.
docker run --rm --security-opt seccomp=/path/to/profile.json \
  busybox:1.36 echo "hello"

# Đối chứng không bảo vệ - KHÔNG chạy trong production.
# docker run --rm --security-opt seccomp=unconfined ...
```

Docker CLI có thể đọc profile JSON từ **client host** và chuyển profile tới daemon. Với remote daemon, **đường dẫn profile ở client CLI** là điều cần kiểm, không suy rằng daemon tự có cùng path (xem hướng dẫn Docker version tương ứng).

### 5.3. Docker default không bằng Kubernetes RuntimeDefault trên mọi node

Trong Kubernetes, `RuntimeDefault` lấy default từ **container runtime của node**, có thể là containerd hoặc CRI-O; chúng có thể khác Docker Engine default và thay theo version/distribution. Vì vậy:

- Test image trên Docker Desktop không chứng minh Pod chạy với cùng syscall allowlist.
- Runtimes có thể có các defaults riêng.
- Cluster nodes có kernel, libseccomp, OS architecture khác.
- Seccomp profile nào được áp còn phụ thuộc kubelet defaulting và Pod securityContext.

### 5.4. Khi nào nên không tự viết allowlist?

Với phần lớn application containers, bắt đầu bằng **RuntimeDefault** được hỗ trợ và kiểm tương thích; custom allowlist cần evidence rõ về syscall usage, version và exception. Việc tự viết allowlist quá hẹp có thể làm glibc, DNS, threading, JVM, Go runtime hoặc native plugins lỗi khó chẩn đoán.

## 6. Cấu trúc JSON seccomp và cách đọc rule

### 6.1. Schema khái niệm

Một profile seccomp theo định dạng Docker/OCI có thể có:

```json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["read", "write", "exit", "exit_group", "rt_sigreturn"],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
```

**Đây là profile tối giản chỉ để đọc, không phải hồ sơ chạy webserver.** Nó sẽ chặn rất nhiều syscalls cần cho process startup, memory allocation, filesystem access, threads và DNS. Không dùng làm production policy hay thử trên service thật.

### 6.2. Các trường thường gặp

| Trường | Ý nghĩa | Rủi ro |
|---|---|---|
| `defaultAction` | Action nếu không có rule allow/deny thích hợp | Chọn `ALLOW` mặc định làm mở rộng đáng kể attack surface |
| `architectures` | ABIs/architecture set | Không test compat 32-bit hoặc arm64 có thể làm lỗi |
| `syscalls[].names` | Tên syscalls áp rule | Kernel/libseccomp có differences/version aliases |
| `syscalls[].action` | Cho/deny/log/kill... | `KILL` dễ làm process outage |
| `syscalls[].args` | Conditions theo giá trị đối số | Nếu hiểu sai bitmasks/ABI có thể bypass/false deny |
| `errnoRet` | Giá trị errno cho `ERRNO` trong schema hỗ trợ | App có thể xử lý lỗi khác dự đoán |
| `includes`/`excludes` | Điều kiện theo capabilities/architecture trong một số schema | Không phải mọi parser/OCI version hỗ trợ giống nhau |

Không copy profile JSON từ một runtime/tool vào runtime khác nếu chưa validate schema, libseccomp/kernel support và semantics của từng trường.

### 6.3. Seccomp là filter, không phải filesystem ACL

Ví dụ người học đề xuất:

```text
Cho syscall openat nếu path bắt đầu /app/data;
chặn openat nếu path bắt đầu /run/secrets.
```

Không thể diễn tả ổn định chính sách này chỉ bằng seccomp-BPF argument checks vì `pathname` là pointer vào user memory. Dùng AppArmor path policy hoặc SELinux label/type enforcement; kernel DAC/mount permissions và secrets management vẫn cần.

### 6.4. Tạo profile thử nghiệm “deny uname” chỉ trong lab

Một profile **minh họa tạo tương phản**:

```json
{
  "defaultAction": "SCMP_ACT_ALLOW",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["uname"],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": 1
    }
  ]
}
```

Nếu áp vào process x86_64 có hỗ trợ syscall `uname`, lệnh `uname -a` thường trả `Operation not permitted`. Tuy nhiên **default ALLOW kém an toàn hơn Docker RuntimeDefault**: chỉ dùng trong VM/Docker lab cô lập để dạy cơ chế. Không dùng trong production hay coi đó là hardening profile. Test này không tự hoạt động trên ARM64 vì trường `architectures` đang giới hạn x86_64; cần phiên bản tương ứng và validation.

## 7. Thiết kế hồ sơ seccomp theo hành vi thật

### 7.1. Đầu vào bắt buộc

- App language/runtime: glibc/musl, Go/Rust/JVM/Python/Node.
- Distro/base image, CPU architecture, binary ABI.
- Syscall usage theo startup, request, shutdown, error paths.
- Thread/process behavior, filesystem/network access.
- Feature flags, plugins/JIT, monitoring/profiling agents.
- Kernel/runtime/libseccomp version và container privilege/capabilities.
- Existing default profile và known CVE mitigation constraints.

### 7.2. Hướng đi phù hợp

**Baseline:** dùng `RuntimeDefault`, drop capabilities, non-root, no-new-privileges, read-only rootfs khi khả thi.

**Hardening bổ sung:** xác định syscall groups không cần thiết, ví dụ module management, mount, kernel keyring; kiểm default đã deny chưa; chỉ thêm custom rules khi có benefit thực và test đầy đủ.

**Exception hẹp:** nếu app cần syscall thường bị block, đánh giá bảo mật lý do và alternatives thay vì đổi toàn workload sang `Unconfined`.

### 7.3. Không học profile từ chỉ một healthcheck

Một trace `/healthz` có thể không kích hoạt:

- TLS handshake, DNS error retries.
- File descriptor limits và log rotation.
- App startup migrations.
- Background jobs/schedulers.
- Signals/shutdown hooks.
- Native/JIT/FFI calls.
- Error-handling paths, OOM/load spikes.
- Plugins theo tenant/config/platform.

Profile tạo ra từ trace quá hẹp có thể làm production crash khi gặp load thật. Dùng test matrix và canary trên môi trường tương đồng với production.

### 7.4. Mức thay đổi càng chặt càng khó rollback

Một profile chỉ block `uname` có thể làm một utility fail mà app vẫn hoạt động. Một profile `KILL_PROCESS` cho syscall xuất hiện ở shutdown có thể làm process chết bất ngờ và ảnh hưởng dữ liệu. Mọi thay đổi phải có policy version, negative tests và rollback plan.

## 8. Kubernetes seccompProfile: RuntimeDefault, Localhost, Unconfined

### 8.1. Kubernetes API fields

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-demo
  namespace: security-lab
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
      command: ["/app/server"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Manifest là **tình huống mô phỏng**, chưa có image digest thật/requirements của app, không triển khai nguyên văn. `RuntimeDefault` chọn default profile của container runtime trên node.

### 8.2. Ba kiểu seccompProfile

| Type | Diễn giải | Cần gì? |
|---|---|---|
| `RuntimeDefault` | Profile mặc định của container runtime | Runtime và kernel có hỗ trợ, test trên node pool |
| `Localhost` | File profile đã nằm trên node | `localhostProfile` tương đối tới kubelet seccomp profile root, phân phối lên **mọi node có thể schedule** |
| `Unconfined` | Không áp seccomp restrictions | Cần được deny trong workloads production theo policy |

`localhostProfile` chỉ cung cấp với `type: Localhost`; đừng dùng absolute arbitrary host path. Đường dẫn thực phụ thuộc kubelet root và seccomp configuration, thường dưới `<kubelet-root>/seccomp`.

### 8.3. Precedence Pod và container

Kubernetes cho phép `securityContext.seccompProfile` ở **Pod** và **container**; container-level override Pod-level khi khai rõ. Init, sidecar và ephemeral containers có thể có securityContext riêng; cần kiểm toàn bộ.

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<DIGEST>
      securityContext:
        seccompProfile:
          type: Localhost
          localhostProfile: profiles/api-v3.json
    - name: metrics
      image: registry.example.invalid/lab/metrics@sha256:<DIGEST2>
      # Inherit Pod-level RuntimeDefault
```

`metrics` không có override nên dùng Pod-level; `api` chọn profile local, với điều kiện file có sẵn.

### 8.4. Kubelet `seccompDefault` và default thực tế

Kubernetes có cơ chế `SeccompDefault` (ổn định từ v1.27) và option kubelet `--seccomp-default` / `seccompDefault` tùy cách cấu hình, để dùng runtime default khi Pod không khai seccomp. **Nếu không bật cơ chế defaulting và không đặt field profile, fallback có thể là `Unconfined` theo tài liệu Kubernetes**.

Vì vậy **không** nhìn PodSpec không có `seccompProfile` rồi suy rằng RuntimeDefault đang được áp. Kiểm kubelet configuration/node runtime và process effective state.

### 8.5. Privileged làm seccomp không ràng buộc như kỳ vọng

Kubernetes documentation nêu **container có `privileged: true` luôn chạy seccomp Unconfined**, dù cấu hình ở nơi khác. `allowPrivilegeEscalation: false` cũng không tương thích với privileged hoặc CAP_SYS_ADMIN. Không dùng custom seccomp profile để “bù” cho việc chạy privileged container nếu thực tế các cơ chế bị vô hiệu hóa.

## 9. Kết hợp seccomp với SecurityContext và Pod Security

### 9.1. Một baseline ứng dụng có thể dùng

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hardened-api-review
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<REVIEWED_DIGEST>
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: cache
          mountPath: /var/cache/api
  volumes:
    - name: cache
      emptyDir:
        sizeLimit: 64Mi
```

Manifest **chỉ để review**, chưa thể deploy nguyên văn với placeholder digest. Ứng dụng phải được thiết kế chạy UID 10001, có chỗ ghi cache và không cần capabilities đã drop. `emptyDir` writable nên cần kiểm file permissions, limits, mount semantics và policy MAC phù hợp.

### 9.2. Tại sao các trường không trùng chức năng?

- `runAsNonRoot`/`runAsUser` giảm đặc quyền DAC; root trong user namespace có semantics khác host root, nhưng không vì vậy mà được bỏ kiểm soát.
- `allowPrivilegeEscalation: false` ánh xạ tới `no_new_privs` với các caveats của runtime/securityContext.
- `capabilities.drop: ["ALL"]` giảm đặc quyền mà process có thể thực hiện.
- `readOnlyRootFilesystem` giảm ghi rootfs, **không chặn ghi volume mount**.
- `seccompProfile: RuntimeDefault` giới hạn một số syscalls, không biết path cụ thể.
- AppArmor/SELinux policy trên node có thể hạn chế file/device/process operations ngoài DAC.

Không có trường nào đơn lẻ đảm bảo chống RCE hoặc container escape.

### 9.3. Pod Security Standards

Kubernetes **Restricted** Pod Security Standard yêu cầu Linux workload có seccomp profile hợp lệ `RuntimeDefault` hoặc `Localhost` và không chấp nhận `Unconfined`/thiếu khai báo trong các trường hợp được nêu theo version. Nó cũng có yêu cầu liên quan đến privilege escalation, capabilities và nhiều securityContext khác. **Không sao chép một YAML tối giản rồi khẳng định đạt Restricted**: cần validate theo Kubernetes version thực tế và cấu hình admission.

### 9.4. Profile tại Pod không mặc định bao mọi nguồn code

Một Pod có init container, native plugin trên volume hoặc sidecar được inject. Seccomp áp **process của container**; AppArmor/SELinux cũng áp theo policy/runtime contexts. Nhưng tải executable vào volume hoặc chạy process trong init container vẫn cần được điều tra theo component inventory và privilege model. Đừng dùng chữ “Pod có RuntimeDefault” để kết luận không có binary lạ hoặc không có đường tấn công qua mount.

## 10. AppArmor: chính sách truy cập bắt buộc theo profile

### 10.1. Mô hình AppArmor

**AppArmor** là Linux Security Module (LSM) liên kết process với **security profile**. Profile có thể kiểm truy cập file theo path, quyền thực thi/chuyển profile, capabilities, một số network operations, ptrace, signals và những rule classes được kernel/profile ABI hỗ trợ.

Nó **không đơn thuần thay thế file permissions**: một process có UID được DAC cho phép mở file vẫn có thể bị AppArmor deny theo profile. Ngược lại, AppArmor allow không tự cấp quyền vượt DAC.

### 10.2. Enforce, complain và unconfined

| Mode | Hành vi | Sử dụng |
|---|---|---|
| `enforce` | Block operations không được profile cho phép, ghi log khi phù hợp | Bảo vệ runtime |
| `complain` | Ghi violations nhưng thường không block thay vì enforce | Phân tích compatibility trong lab/staging, **không phải production hardening** |
| `unconfined` | Không bị ràng buộc bởi AppArmor profile cụ thể | Không làm baseline production |
| `kill` (nếu hỗ trợ theo version) | Có thể kết thúc process với rule tương ứng | Không áp dụng tùy tiện |
| `audit` rule modifier | Bổ sung audit cho operations | Không tự là deny |

**Không nhầm `complain` với seccomp `SCMP_ACT_LOG`**; là hai cơ chế khác nhau và log path/semantics khác.

### 10.3. Docker default AppArmor

Trên Docker Engine với AppArmor được bật và support đầy đủ, Docker có thể tự load profile `docker-default` cho containers. Tài liệu Docker mô tả profile mặc định này là moderately protective và tạo từ template. Nó **không phải profile của Docker daemon**.

```bash
# Chỉ đọc trạng thái tại host LAB, nếu Docker có.
docker info --format '{{json .SecurityOptions}}'

# Bên trong container LAB được phép:
cat /proc/1/attr/current
```

Một output ví dụ trên AppArmor node:

```text
docker-default (enforce)
```

Output này **không đảm bảo có trên mọi distro/kernel/runtime**, và `/proc/1/attr/current` phản ánh context của PID 1 ở PID namespace bạn đang đọc, không tự là toàn cluster.

### 10.4. AppArmor không được bảo đảm trên mọi Linux host

Kernel cần hỗ trợ LSM và AppArmor được bật trong hệ. Những node ưu tiên SELinux (ví dụ một số Enterprise Linux distributions) có thể không có AppArmor profiles như trên Ubuntu/SUSE. Một policy Kubernetes đòi `appArmorProfile: Localhost` sẽ **không hoạt động** nếu profile chưa load và node thiếu support; phải preflight theo node pool.

### 10.5. Khi nào AppArmor phù hợp?

Rất hữu ích khi muốn quy định process:

- Chỉ đọc một số directories.
- Không ghi system paths hoặc secrets.
- Không thực hiện một số operations/mounts.
- Giới hạn ptrace/signals và một số capabilities.
- Giới hạn cách thực thi/chuyển policy giữa binaries.

Tuy nhiên AppArmor path policy phải xét aliases, symlinks, mounts, overlay paths, exec transitions và path changes; **không chỉ dựa vào tên hiển thị** trong container.

## 11. Hồ sơ AppArmor minh họa và cách triển khai

### 11.1. Profile deny-write để học cơ chế

Một profile tương tự ví dụ chính thức Kubernetes:

```text
#include <tunables/global>

profile k8s-lab-deny-write flags=(attach_disconnected) {
  #include <abstractions/base>

  file,

  # Deny write operations to any file.
  deny /** w,
}
```

Đây là ví dụ **lab-only**. Khi AppArmor thực sự enforce, thao tác ghi file thông thường có thể bị deny dù DAC cho phép. Profile không có nghĩa mọi syscall ghi log/device/network đều được bảo vệ đúng mức; cần review đầy đủ policies cho production.

### 11.2. Cài đặt trên node là thao tác host có quyền cao

Để áp dụng `Localhost`, profile phải được **load vào kernel trên node thực chạy Pod**. Kubernetes documentation nêu Kubernetes **không tự có cơ chế built-in phân phối AppArmor profiles lên node**; bạn cần node configuration management, Security Profiles Operator hoặc giải pháp do hạ tầng cung cấp.

Ví dụ dành cho **VM lab có snapshot và admin được ủy quyền**:

```bash
# LAB-ONLY: cần có file profile do giảng viên chuẩn bị tại lab path.
sudo apparmor_parser -r -W /etc/apparmor.d/k8s-lab-deny-write

# READ-ONLY: xem các profiles đã load (quyền/khả năng hiển thị tùy host).
sudo aa-status
```

**Không chạy `apparmor_parser` trên production** hoặc thay profile `docker-default` khi chưa có change control. Cũng không xóa/disable AppArmor host profile chỉ vì app startup fail.

### 11.3. Kubernetes appArmorProfile API

Trong Kubernetes hiện đại (API field từ v1.30, stable ở v1.31 theo tài liệu), có thể dùng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-lab
  namespace: security-lab
spec:
  securityContext:
    appArmorProfile:
      type: Localhost
      localhostProfile: k8s-lab-deny-write
  containers:
    - name: app
      image: registry.example.invalid/lab/busybox@sha256:<DIGEST>
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
```

`localhostProfile` là **tên profile đã nạp trên node** chứ không phải arbitrary path tới file trong image. Nếu node không có profile, workload có thể không khởi chạy. Kiểm API/version chính xác trước khi áp.

### 11.4. Kế thừa và override

`appArmorProfile` ở Pod level áp mặc định cho containers (bao gồm init/sidecar/ephemeral tùy kiểu), còn field tại container có **ưu tiên cao hơn**:

```yaml
spec:
  securityContext:
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<DIGEST>
      securityContext:
        appArmorProfile:
          type: Localhost
          localhostProfile: api-restrictive-v2
```

Đừng gán `Localhost` nếu profile chưa được phân phối trên mọi node phù hợp hoặc không có node-selector/affinity để khóa vào các node có profile. Kubernetes scheduler **không mặc định biết node có profile AppArmor nào**.

### 11.5. Kiểm hiệu lực

Với Pod lab chạy trên node bật AppArmor:

```bash
# Chỉ khi có quyền exec vào Pod LAB và image có cat.
kubectl exec -n security-lab apparmor-lab -- cat /proc/1/attr/current
```

Expected output có thể là:

```text
k8s-lab-deny-write (enforce)
```

Để đánh giá denial, dùng **benign negative test** ghi file thử trong Pod lab (không đụng Secrets/host mounts) rồi kiểm AppArmor audit records. Không cố “bypass” policy bằng privileged container.

### 11.6. Annotation cũ khác field mới

Kubernetes trước v1.30 thường sử dụng `container.apparmor.security.beta.kubernetes.io/<container-name>` annotations. Trên phiên bản mới, ưu tiên `securityContext.appArmorProfile` theo API hiện hành. Khi quản lý cluster cũ, phải dùng tài liệu version-specific; đừng trộn annotation và field mà không kiểm precedence.

## 12. SELinux: Type Enforcement và Mandatory Access Control theo nhãn

### 12.1. SELinux không giống AppArmor

**Security-Enhanced Linux (SELinux)** là một LSM dùng **security labels/contexts** và policy rules để quyết định chủ thể (process domain) có thể truy cập đối tượng (file, socket, port, device...) theo class/operation nào. Trong container ecosystem, **type enforcement** và **Multi-Category Security (MCS)** quan trọng.

Điểm khác với AppArmor: SELinux policy chủ yếu dựa trên **labels/types**, không dựa vào một danh sách path làm danh tính cuối cùng. Hai files có cùng basename khác label có thể bị xử lý khác nhau; cùng file path sau relabel có thể thay quyền MAC.

### 12.2. Context bốn phần

Một SELinux context thường có dạng:

```text
system_u:system_r:container_t:s0:c123,c456
   user   role        type      MLS/MCS level
```

- **User/role:** SELinux identities/roles theo policy.
- **Type:** phần trọng tâm cho type enforcement, ví dụ domain process `container_t` và file type `container_file_t` trên hệ hỗ trợ container-selinux.
- **Level:** sensitivity/category, ví dụ `s0:c123,c456` dùng để cô lập MCS giữa containers/Pods.
- **Label thực tế:** phụ thuộc distro/policy/runtime; không mặc định mọi host dùng đúng `container_t`.

### 12.3. Điều kiện hoạt động

Một Pod có `seLinuxOptions` trong YAML không có nghĩa SELinux sẽ enforce nếu node/kernel **không có SELinux loaded/enabled**. Trên node có SELinux:

```bash
# READ-ONLY, trên host lab/hệ được phép kiểm.
getenforce
sestatus
ps -eZ
ls -Zd /srv/lab-volume
```

`getenforce` có thể trả `Enforcing`, `Permissive` hoặc `Disabled`. `Permissive` thường ghi denials nhưng không enforce như `Enforcing`; không coi nó đã bảo vệ container ngang production enforcing.

### 12.4. SELinux labels và DAC

Một file có mode `0777` không đương nhiên đọc/ghi được bởi container process nếu SELinux type/MCS deny. Ngược lại, SELinux allow không tự sửa permission `0600` cho UID không có quyền. Cả DAC và MAC cần cho phép.

### 12.5. Type Enforcement

Một policy có thể cho process domain `container_t` đọc/ghi đối tượng type `container_file_t` trong ranh giới phù hợp và deny việc truy cập `etc_t`/`shadow_t` của host theo policy. Đây là **minh họa**; các allow rules thực tế phụ thuộc distro/SELinux policy version, không dùng làm tuyên bố tuyệt đối.

## 13. SELinux MCS: cách cô lập các container và volumes

### 13.1. MCS categories không phải tag trang trí

Với runtime áp MCS, hai container có thể được cấp levels khác nhau:

```text
Container A process: container_t:s0:c11,c22
Container B process: container_t:s0:c33,c44

Volume A file: container_file_t:s0:c11,c22
Volume B file: container_file_t:s0:c33,c44
```

Dù cùng `container_t` và `container_file_t`, MCS categories khác có thể làm A không được phép truy cập B theo policy. Đây là một lớp cô lập bổ sung, không thay kube permissions và volume mount boundaries.

### 13.2. Manual MCS có rủi ro

Nếu operator gán **cùng MCS level** cho hai Pods mà trước đó cần cách ly, có thể làm mất ranh giới giữa các đối tượng được gán nhãn tương thích. Kubernetes documentation cảnh báo rằng Pods cùng MCS label có thể truy cập volume cùng label trong những điều kiện liên quan; đừng copy `s0:c123,c456` làm mặc định mọi workload.

Ưu tiên cơ chế sinh nhãn của runtime/orchestrator. Chỉ set explicit level khi có nhu cầu, hiểu storage/volume sharing và đã được review.

### 13.3. SELinux domain và MCS có ràng buộc khác nhau

Type enforcement quyết định “domain type nào được làm operation gì lên object type nào”. MCS kiểm category relation bên cạnh. Một policy exception theo type có thể mở rộng quyền nhiều workloads; một relabel volume sai MCS cũng có thể mở đường cho workload không mong muốn.

### 13.4. Kiểm file label và process label phải cùng ngữ cảnh

```bash
# READ-ONLY trong môi trường SELinux lab.
ls -Zd /srv/lab-volume
ps -eZ
```

`ls -Z` trả context của file trong filesystem view; `ps -Z` trả context của process. Cần đối chiếu **process thực** và **volume path thực**; đừng chỉ nhìn Kubernetes spec rồi kết luận nhãn đã được thực thi.

## 14. SELinux và volume labeling: nơi hay phát sinh lỗi runtime

### 14.1. Vì sao một thư mục 0777 vẫn bị deny?

Ứng dụng chạy UID 10001, mount host dir `/srv/lab-volume` vào `/data`. File modes cho phép ghi, nhưng thư mục đang mang host type mà container domain không được phép ghi. Output có thể là `Permission denied` và audit log `avc: denied`.

**Không sửa bằng `chmod 777`** hoặc đặt SELinux Permissive toàn node. Phải kiểm đúng label/type/MCS, DAC, mount mode, volume driver và SELinux policy.

### 14.2. Docker/Podman bind mount `:z` và `:Z`

Trên hosts có SELinux support, Docker volume syntax có các options:

- `:z`: chia sẻ nhãn phù hợp cho nhiều containers trong use case cho phép sharing.
- `:Z`: private/unshared labeling cho container cụ thể (MCS isolation).
- `:ro`: read-only mount; đây là **mount mode**, không phải MAC label.

Ví dụ ý tưởng:

```bash
# LAB-ONLY: có thể THAY ĐỔI SELinux label trên host path, không chạy trên host thật!
# Chỉ mount thư mục do học viên tự tạo dưới /srv/container-lab/data.
docker run --rm -v /srv/container-lab/data:/data:Z \
  registry.example.invalid/lab/app@sha256:<DIGEST>
```

**Cảnh báo nghiêm trọng:** `:z`/`:Z` có thể **relabel host files**; nếu áp vào `/home`, `/etc`, `/usr` hoặc volume shared quan trọng, host/services có thể ngừng hoạt động hoặc lộ khả năng truy cập. Không dùng trong production lab trên host path chưa được người quản trị đánh giá. Khả năng hỗ trợ khác tùy mount mode (ví dụ Docker services có caveats về `:Z`/`:z`/`:ro` trong bind mounts).

### 14.3. Khi nào nên dùng named volumes?

Named volumes có thể giảm nhu cầu thao tác host directories và giúp runtime/storage quản lý một số labeling; nhưng **không tự bảo đảm mọi driver hoặc PVC có label đúng**. Với CSI/NFS/shared storage, cần xem hỗ trợ SELinux mount options/relabeling của driver và Kubernetes version.

### 14.4. Không relabel tùy tiện bằng `chcon -R` trên production

Một lệnh `chcon -R -t container_file_t /` hoặc tương đương có thể phá hệ. Trong bài thực hành SELinux, mọi thay đổi (nếu có) phải chỉ áp lên **lab directory riêng, không thuộc host system**, được reviewer cho phép và có rollback. Không chạy lệnh system-wide `setenforce 0` để giải quyết lỗi app.

### 14.5. AVC denial là bằng chứng, không phải phiền phức

SELinux AVC records thường ghi `scontext`, `tcontext`, `tclass` và operation bị deny. Dùng chúng để kiểm liệu chính sách ngăn đúng hành động. Nhưng audit logs cũng có thể bị rate-limit/missing; không có AVC không chứng minh SELinux không có deny hoặc là mọi truy cập được phép.

## 15. SELinux trên Kubernetes: seLinuxOptions và storage

### 15.1. SecurityContext SELinux

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: selinux-review
  namespace: security-lab
spec:
  securityContext:
    seLinuxOptions:
      level: "s0:c123,c456"
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
```

**Chỉ để đọc/review.** Ví dụ level thủ công có thể gây **MCS collision**; không deploy nguyên văn. Nhiều workloads nên để runtime/orchestrator chọn MCS hoặc quản lý labels theo chính sách hạ tầng. Tránh tự set `type`/`user`/`role` đặc biệt (ví dụ unconfined type) nếu chưa có threat model và SELinux policy approval.

### 15.2. Node là nơi policy thực thi

`seLinuxOptions` chỉ có ý nghĩa khi host có SELinux loaded/enforcing và container runtime/storage phối hợp đúng. Windows nodes hoặc Linux nodes không hỗ trợ SELinux không được bảo vệ bởi field này. Không dùng một PodSpec chung để khẳng định tất cả node pools có SELinux.

### 15.3. Volume relabeling và mount context

Kubernetes có cơ chế SELinux relabeling/mount options cho volumes được hỗ trợ; phiên bản mới có tối ưu **SELinux mount option** thay vì recursive relabel trong các trường hợp nhất định. Hành vi phụ thuộc Kubernetes version, feature gates, CSI driver, volume type và node capabilities.

Hậu quả thực tiễn:

- Pod startup có thể chậm nếu cần relabel nhiều files.
- Hai Pods với SELinux context khác nhau muốn share một PVC có thể gặp conflict.
- Storage driver không hỗ trợ mount options theo kỳ vọng.
- Một MCS level dùng sai có thể làm mất isolation giữa Pods.
- Không có quyền thay labels ở NFS/external storage có thể gây deny.
- Cần kiểm actual labels/mount options và volume driver docs.

### 15.4. Vì sao không tự sao chép AppArmor rule sang SELinux?

AppArmor có thể viết `deny /etc/shadow r,` theo path. SELinux thường đòi policy dựa trên process domain, object type, file class và permissions; relabel và custom types cần quản lý trên node. Hai hệ khác nhau về **ngôn ngữ policy** và **semantics**, không chuyển đổi một-một bằng cách đổi tên file.

## 16. Seccomp so với AppArmor và SELinux: chọn lớp đúng

### 16.1. Bảng so sánh hành động

| Cần ngăn/giới hạn | Seccomp | AppArmor | SELinux |
|---|---|---|---|
| Syscall `bpf()` | Có thể deny trực tiếp | Có rule classes liên quan tùy policy, không thay syscall filter | Có thể xét access controls, không thay seccomp |
| Syscall `unshare()` | Có thể deny/lọc arguments | Có thể bổ sung controls theo profile | Có thể bổ sung controls |
| Đọc `/etc/shadow` host mount | Không kiểm path theo nội dung | Path/permission rules | Label/type MAC rules |
| Ghi `/srv/data` nhưng không ghi `/run/secrets` | Không phải path ACL | File path permissions | Object labels/types và categories |
| Process ptrace process khác | Filter `ptrace` syscall, chưa đủ context | AppArmor ptrace rules | SELinux process/domain permissions |
| Mount filesystem | Có thể deny `mount` syscall | AppArmor mount rules | SELinux mount permissions |
| Chạy executable nằm ở một path | Không kiểm path an toàn | Exec rules/profile transitions | Exec types/domain transitions |
| Tạo socket tới IP cụ thể | Seccomp không phải IP-based network policy | Network rules tùy ABI, không phải đầy đủ network firewall | Network/port labeling policy tùy setup |
| Chặn traffic tới domain A | Không | Không là giải pháp DNS/egress đầy đủ | Không là giải pháp DNS/egress đầy đủ |
| Giới hạn CPU/memory | Không | Không | Không |
| Áp cho container trên Windows node | Không (Linux-specific) | Không | Không |

### 16.2. Policy chọn theo risk, không theo sở thích công cụ

- **Kernel syscall attack surface:** seccomp.
- **Path-oriented file access controls:** AppArmor khi node support.
- **Labeled object/domains/MCS isolation:** SELinux khi node support.
- **Resource quotas:** cgroups + Kubernetes requests/limits.
- **Network egress/ingress:** Kubernetes NetworkPolicy/CNI/eBPF networking controls.
- **Host file visibility:** mount namespaces, avoid hostPath, mount ro, DAC/MAC.
- **Privileged operations:** drop capabilities và no-new-privileges.
- **Supply-chain trust:** signed digest, SBOM/CVE, provenance.

### 16.3. Có thể dùng nhiều LSM trên một kernel?

Linux có cơ chế LSM stacking trong phạm vi kernel/configuration; nhưng khả năng phối hợp AppArmor và SELinux, hooks và enforcement **phụ thuộc kernel/distro**. Đừng cấu hình Pod yêu cầu cả hai như thể mọi host đều hỗ trợ đồng thời. Một baseline **seccomp + LSM thực được host support** đáng tin hơn một bảng checklists đánh dấu cả hai nhưng không enforce.

### 16.4. Tập hợp policies vẫn có blind spots

Một attack có thể dùng syscalls được phép, đọc file app có quyền, exfiltrate qua connection được phép hoặc lợi dụng third-party plugin. Chữ ký image, seccomp và MAC không thay code patches, secrets least privilege, authentication, allowlist runtime plugins và incident response.

## 17. Kiểm tra các điều kiện thực tế của node và container runtime

### 17.1. Ba lớp yêu cầu

Để bảo vệ runtime có hiệu lực, cần xác nhận:

- **Kernel:** có seccomp-BPF và LSM phù hợp.
- **Container runtime:** Docker Engine/containerd/CRI-O/runc/crun/Podman có hỗ trợ chính sách và không bị cấu hình bỏ qua.
- **Orchestrator:** kubelet/PodSpec và admission, profile distribution và volume driver tương thích.

Một PodSpec đúng cú pháp **không tự cài seccomp/AppArmor/SELinux** vào Linux host.

### 17.2. Ma trận môi trường

| Loại node | Seccomp | MAC | Điểm cần kiểm |
|---|---|---|---|
| Ubuntu-like với containerd | Thường hỗ trợ | Thường AppArmor | LSM enabled, profile preloaded và node runtime |
| Fedora/RHEL-like với CRI-O | Thường hỗ trợ | Thường SELinux | `getenforce`, SELinux policy, volume label |
| Docker Desktop | Phụ thuộc Linux VM | Phụ thuộc VM | Không suy từ Windows/macOS host |
| Rootless Podman | Tùy kernel/runtime | Tùy distro | User namespaces, labels, capabilities và mount |
| Windows nodes | Không hỗ trợ Linux seccomp | Không hỗ trợ Linux AppArmor/SELinux | Windows-specific isolation policy |

Đây là **đặc điểm phổ biến**, không phải bảo đảm trên mọi distro/version. Kiểm node pool thực, runtime version, architecture và feature gates.

### 17.3. Docker Desktop không đại diện production Kubernetes

- `docker info` trên máy developer không nói Kubernetes node có cùng seccomp profile.
- Một cluster có thể chạy containerd mà không dùng dockerd.
- `Localhost` seccomp profile cần nằm dưới kubelet seccomp root của node, không phải filesystem laptop.
- AppArmor host profile file và loaded profile name là hai thứ khác nhau.
- SELinux policy và file label được node/storage driver quản lý, không copy nguyên từ laptop.

### 17.4. Chính sách node là security-critical artifact

Một actor có quyền sửa seccomp JSON, load AppArmor profile hoặc SELinux policy module lên host có thể thay quyền của nhiều workload. Quản lý các thao tác đó như release artifacts: reviewed, versioned, hashed, least-privileged agent, audit và rollback.

### 17.5. Phòng chống scheduler/node mismatch

- Phân loại node pools theo OS/arch/kernel/runtime/LSM.
- Phân phối profiles trước khi schedule workloads cần chúng.
- Gắn labels/taints và affinity hoặc selector nếu profile không có trên mọi nodes.
- Test trên tất cả target node classes.
- Giám sát drift khi node mới join hoặc node image upgrade.
- Không auto-fallback từ `Localhost` sang `Unconfined` chỉ để workload start.

## 18. Privileged, capabilities và no-new-privileges

### 18.1. `privileged: true` làm thay đổi ranh giới cách ly

Kubernetes documentation xác nhận **privileged containers chạy seccomp Unconfined**. AppArmor/SELinux confinement cũng có thể bị nới/bỏ qua theo runtime khi privileged. Một field `seccompProfile: RuntimeDefault` trong Pod YAML không có giá trị chứng minh kernel filter vẫn đang hoạt động khi container privileged.

Không sử dụng privileged để giải quyết một lỗi `Operation not permitted` trong ứng dụng thông thường. Nếu cần access host devices, cân nhắc device plugins/runtimeClass và cấp quyền tối thiểu.

### 18.2. `CAP_SYS_ADMIN` quá rộng

Capability `CAP_SYS_ADMIN` liên quan nhiều hoạt động mount/namespaces/kernel. `allowPrivilegeEscalation: false` không tương thích với privileged container hoặc `CAP_SYS_ADMIN` trong Kubernetes security context, theo tài liệu chính thức. Không thêm capability chỉ vì thiếu quyền truy cập volume; trước tiên xác định DAC/MAC/volume mount issue.

### 18.3. `no_new_privs` không xóa quyền hiện có

`allowPrivilegeEscalation: false` yêu cầu Linux `no_new_privs` theo runtime semantics. Nó giảm một số con đường tăng quyền qua `execve`/setuid, nhưng không làm mất các capabilities hoặc file access mà process **đang có**. Kết hợp non-root, drop ALL và seccomp/LSM.

### 18.4. Rootless không đồng nghĩa được miễn seccomp

User namespaces/rootless runtimes có thể giảm tác động UID trên host, nhưng kernel host vẫn xử lý syscalls. Seccomp/LSM có thể thêm lớp bảo vệ, với các caveats về hỗ trợ trong runtime/kernel. Một container rootless nhưng có access tới private key hoặc privileged socket vẫn có hậu quả bảo mật.

### 18.5. Kết quả cuối phụ thuộc nhiều lớp

Một file write được DAC allow vẫn có thể bị AppArmor/SELinux deny. Một syscall seccomp allow vẫn có thể bị kernel từ chối vì thiếu capability. **Lỗi `EPERM` không chỉ rõ cơ chế nào đã chặn**; phải kiểm bằng chứng theo từng lớp.

## 19. Thiết kế policy dựa trên threat model

### 19.1. Từ mối đe dọa đến control

| Đối tượng/rủi ro | Điều cần xác định | Control phù hợp |
|---|---|---|
| Kernel attack surface từ RCE | Syscalls nào thật sự cần? | Seccomp |
| Đọc host secrets qua volume | Path/label nào đang mount? | Tránh mount + AppArmor/SELinux + DAC |
| Thay binaries/config | App cần ghi file nào? | Read-only rootfs + MAC + least privilege |
| Namespace/mount manipulation | Capabilities/syscalls nào cần? | Drop caps + seccomp + LSM |
| Truy cập data tenant khác | Cross-Pod shared volume/labels | SELinux MCS + volume isolation |
| Ptrace/signal processes | PID namespaces, tracing needs | LSM + seccomp + namespaces |
| Exfil qua HTTPS | Egress path nào? | NetworkPolicy/proxy/IAM, không chỉ seccomp |
| Supply-chain malicious image | Image digest/issuer nào? | Registry admission, signature/SBOM/provenance |

### 19.2. Quy trình phát triển policy

1. Ghi baseline image digest, app, runtime, kernel, LSM và actual configuration.
2. Bắt đầu bằng `RuntimeDefault` và non-root/drop caps/no-new-privileges.
3. Thu legitimate process/syscall/file accesses trên realistic test workloads.
4. Xác định features/plugins/error paths chưa được quan sát.
5. Chọn custom seccomp/AppArmor/SELinux rule có tác dụng chặn cụ thể.
6. Review tác động đến file permissions, volumes và native library behavior.
7. Test positive path, negative denied operation và performance.
8. Canary trên node pool có cùng runtime/kernel versions.
9. Monitor denials, CrashLoop, latency và unexpected behavior.
10. Rollout có version/owner/approval, rollback về **profile đã review**, không phải Unconfined.

```mermaid
flowchart LR
    MODEL["Threat model + workload behavior"] --> BASE["RuntimeDefault + LSM baseline"]
    BASE --> CANDIDATE["Versioned custom profile"]
    CANDIDATE --> POS["Positive functional tests"]
    CANDIDATE --> NEG["Negative deny tests"]
    POS --> READY["Node profile readiness + hashes"]
    NEG --> READY
    READY --> CANARY["Canary deployment"]
    CANARY --> OUT{"Compatible and enforcing?"}
    OUT -->|Yes| RELEASE["Approved rollout + drift monitoring"]
    OUT -->|No| BACK["Fix or rollback to reviewed profile"]
    BACK --> CANDIDATE
```

### 19.3. Không dùng healthcheck làm syscall allowlist

`/healthz` thường không kích hoạt TLS negotiation, DNS retries, log rotation, migration, signal handling, worker threads, scheduled jobs, FFI/JIT hoặc plugin paths. Profile dựa trên một trace có thể gây outage sau deploy. Test matrix phải gồm startup, steady state, peak load, shutdown và failure modes.

### 19.4. Bảo vệ policy update path

File `Localhost` được sửa thủ công trên node sẽ thay confinement cho container mới mà image digest không đổi. Theo dõi profile hashes và loader state. Một policy “có trong Git” nhưng không được phân phối đúng nơi vẫn là **configuration drift**.

## 20. Phân phối custom profiles và versioning

### 20.1. Seccomp Localhost path

Kubernetes `Localhost` nhìn file relative to kubelet seccomp root, thường dạng:

```text
<kubelet-root>/seccomp/profiles/api-restrict-v3.json
```

Trong Pod:

```yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/api-restrict-v3.json
```

Kubelet `--root-dir` có thể khác giữa nodes. Không đặt một đường dẫn absolute trong `localhostProfile`; cũng không coi profile nằm trên CI runner là sẵn có ở node.

### 20.2. AppArmor Localhost là **tên profile được load**

```yaml
securityContext:
  appArmorProfile:
    type: Localhost
    localhostProfile: api-apparmor-v3
```

Tên `api-apparmor-v3` phải tồn tại như loaded profile trên kernel node, không chỉ có file trên Git hoặc ConfigMap.

### 20.3. SELinux policy distribution

SELinux có host policy modules và labels thay vì một file JSON cho mỗi Pod. Custom policy cần quy trình host admin, kiểm types/MCS và storage behavior. Không cài `semodule`, không chạy `setenforce` và không relabel host directories trong lab lý thuyết.

### 20.4. Security Profiles Operator và node management

Có thể phân phối profile bằng node image bake, config management, hoặc Security Profiles Operator theo khả năng của cluster/version. Operator/DaemonSet can thiệp node security configuration phải được review vì thường cần quyền host. Scheduler không tự biết mọi profiles đã load; có thể cần node labels/affinity và readiness checks.

### 20.5. Release record minh họa

```yaml
runtime_policy_release:
  service: checkout-api
  image_digest: "sha256:<IMAGE_DIGEST>"
  node_class: "linux-amd64-containerd"
  seccomp_profile: "profiles/checkout-v3.json"
  seccomp_profile_sha256: "<ACTUAL_HASH>"
  apparmor_profile: "checkout-v3"
  apparmor_profile_sha256: "<ACTUAL_HASH>"
  selinux_policy_package: "<HOST_POLICY_VERSION>"
  security_reviewer: "<REVIEWER>"
  canary_group: "staging"
  rollback_profile: "v2"
```

Đây là **schema nội bộ**; Kubernetes không tự kiểm các profile SHA-256 theo các fields này.

### 20.6. Cơ chế fail-safe

Nếu một node chưa có profile và Pod yêu cầu `Localhost`, nên **block/schedule vào node khác**, không tự hạ sang `Unconfined`. Nếu khẩn cấp phải có break-glass owner, TTL, audit và compensating controls.

## 21. Xác minh hiệu lực seccomp trên process

### 21.1. `/proc/self/status`

Trên Linux:

- `Seccomp: 0` — seccomp không bật.
- `Seccomp: 1` — strict mode.
- `Seccomp: 2` — filter mode.
- `Seccomp_filters` có thể cho biết số filters ở kernel hỗ trợ.

Chỉ đọc trạng thái của process chạy lệnh:

```bash
grep -E '^(Name|Pid|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status
```

**Lưu ý:** `/proc/self` ở đây là chính process `grep`. Nếu muốn xem app PID 1, cần quan sát đúng `/proc/1/status` trong PID namespace phù hợp và có quyền. Một container image distroless có thể không có shell/grep; dùng node/approved instrumentation trong lab thay vì lắp privileged debugging tool vào production.

### 21.2. `Seccomp:2` không nói filter **nào**

Một filter mode có thể là custom `defaultAction: ALLOW` quá permissive, hoặc stricter profile. Cần kết hợp PodSpec/kubelet/runtime configuration, profile file hash, negative test và audit logs. Không kết luận profile hiện tại là RuntimeDefault chỉ từ giá trị `2`.

### 21.3. `strace` cho thấy behavior nhưng có giới hạn

Trên VM lab của chính người học:

```bash
strace -f -c /bin/true
```

Lệnh quan sát một process benign, không sửa app files, nhưng cần quyền ptrace phù hợp; trace có thể bị cấm bởi seccomp/LSM. Nó ghi syscalls **đã xảy ra trong một phiên**, không chứng minh syscalls chưa thấy không bao giờ được gọi. Không gắn `strace -p` vào processes production hoặc tự thêm `SYS_PTRACE` để thu dữ liệu ngoài quyền.

### 21.4. Audit của seccomp không luôn đầy đủ

`SCMP_ACT_ERRNO` có thể trả lỗi mà không sinh log thuận tiện. `SCMP_ACT_LOG` cho phép syscall chạy (không phải deny). `SCMP_ACT_KILL_PROCESS` có thể khiến process chết và log khác `ERRNO`. Collectors có rate limits và syscall filter coverage; phải report observation limitations.

## 22. Đọc AppArmor và SELinux audit evidence

### 22.1. AppArmor: effective profile và mode

Nếu node đã bật AppArmor và có quyền xem host lab:

```bash
# READ-ONLY ở host lab, không thay cấu hình LSM.
sudo aa-status
sudo journalctl -k --since "10 minutes ago" --no-pager
```

Trong container lab, có thể đọc:

```bash
cat /proc/1/attr/current
```

Ví dụ:

```text
api-apparmor-v3 (enforce)
```

Đây là **output mô phỏng**. `cat /proc/1/attr/current` cần được giải thích theo kernel/LSM hiện hành, không tự kết luận một chuỗi khác `enforce` có nghĩa AppArmor không bật nếu host đang dùng SELinux.

### 22.2. AppArmor DENIED log

Một log minh họa:

```text
apparmor="DENIED" operation="open" profile="api-apparmor-v3"
name="/run/secrets/example" requested_mask="r" denied_mask="r"
```

Cần xác định process nào, profile nào, path nào, permission nào, UID nào và timing. Với secrets, không đọc nội dung `/run/secrets/example` chỉ để “xác minh”, mà kiểm path metadata và denial trong audit logs theo quyền cho phép.

### 22.3. SELinux AVC log

```text
avc: denied { write } for pid=123 comm="app"
scontext=system_u:system_r:container_t:s0:c11,c22
tcontext=system_u:object_r:etc_t:s0
tclass=file permissive=0
```

Dữ liệu **giả**, chỉ để đọc trường:

- `scontext`: label process gây request.
- `tcontext`: label target object.
- `tclass`: object class, ví dụ file/dir/socket.
- `{ write }`: operation bị deny.
- `permissive`: ngữ cảnh logging/enforcement theo records.

Không thể suy exact SELinux policy rule chỉ từ một dòng; cần distro policy, allow/neverallow rules và object labels thực.

### 22.4. Lệnh đọc audit trên máy lab được phép

```bash
# READ-ONLY, chỉ khi host audit tools đã sẵn có và user được cấp quyền.
sudo ausearch -m AVC,USER_AVC --start recent

# READ-ONLY kernel journal.
sudo journalctl -k --since "10 minutes ago" --no-pager
```

Nếu không được cấp quyền, báo **OBSERVABILITY_GAP**; không dùng privileged Pod, hostPID hay host mount để lách chính sách. Không tự chạy `audit2allow` rồi áp mọi allow rules được gợi ý: nó có thể mở quyền quá rộng.

### 22.5. Audit không tự chứng minh absence of attack

Logs có thể bị rate-limit, thiếu process metadata, clock drift hoặc bị tamper nếu node bị compromise. Nên thu qua approved host collector và gắn Pod UID/container ID/node/time/file labels; bảo vệ logs với ACL và retention phù hợp.

## 23. Troubleshooting khi gặp EPERM, EACCES hoặc CrashLoop

### 23.1. Một decision tree

```mermaid
flowchart TD
    FAIL["EPERM / EACCES / SIGSYS / Pod startup failure"] --> DETAILS["Ghi operation, time, PID, image/node/profile"]
    DETAILS --> DAC{"UID/GID, file modes, mount RO hay thiếu capability?"}
    DAC -->|"Có"| FIXDAC["Sửa quyền/mount hợp lệ theo least privilege"]
    DAC -->|"Không/chưa rõ"| SEC{"Syscall blocked by seccomp?"}
    SEC -->|"Có"| FIXSEC["Review syscall, errno, arch, libseccomp, profile"]
    SEC -->|"Chưa rõ"| MAC{"AppArmor DENIED hoặc SELinux AVC?"}
    MAC -->|"Có"| FIXMAC["Review process profile/label và object label/path"]
    MAC -->|"Không"| OTHER["Review storage, runtime, admission, other LSMs"]
    FIXDAC --> TEST["Regression + negative tests + canary"]
    FIXSEC --> TEST
    FIXMAC --> TEST
    OTHER --> TEST
```

Kernel kiểm nhiều lớp, nên thứ tự flowchart chỉ gợi ý chẩn đoán; một operation có thể bị hơn một chính sách chặn.

### 23.2. Crash khi app gọi syscall mới

Một runtime/libc mới có thể thử syscall `clone3`, `io_uring_setup` hoặc các interfaces khác; seccomp action/errno khiến nó fallback hoặc dừng tùy implementation. Kiểm:

- App/runtime/libc versions có thay không?
- Actual syscall và return code có evidence không?
- Architecture/kernel/libseccomp và runtime có tương thích không?
- Default profile đã thay theo Docker/containerd release không?
- Chỉ xảy ra trên một node pool hay tất cả?
- Có thiếu capability/other policy deny không?

Không tự thêm `SCMP_ACT_ALLOW` cho toàn bộ namespace syscalls để “fix”. Đánh giá syscall cụ thể, rủi ro và kế hoạch cập nhật.

### 23.3. AppArmor Localhost profile không tìm thấy

Hỏi:

- Profile đã load vào kernel trên **node scheduled** chưa?
- YAML dùng đúng profile name không?
- AppArmor LSM có bật không?
- Node mới join chưa nhận config?
- Có mismatch Kubernetes field version (annotation cũ)?
- Event từ kubelet/runtime ghi lỗi chính xác gì?

Nếu thiếu profile, **không đổi sang Unconfined**; sửa distribution hoặc node placement. Ghi log và profile hash.

### 23.4. SELinux deny trên PVC

Hỏi:

- DAC UID/GID/`fsGroup` đúng không?
- Mount có `readOnly` hoặc file immutable không?
- Process SELinux domain/MCS level là gì?
- Target file type và level là gì?
- Volume driver hỗ trợ relabel/mount context không?
- Có hai Pods với MCS khác nhau cùng share PVC không?
- Operator có `:Z`/`chcon` relabel host path ngoài ý muốn không?

Không sửa bằng `chmod 777` hay `setenforce 0`. Kiểm nguồn lỗi rồi sửa file type/volume policy dưới change control.

### 23.5. Pod runtime securityContext chưa chắc phản ánh effective state

`kubectl get pod -o yaml` chỉ cho thấy request/config. Cần kết hợp kubelet/runtime effective mode, `/proc`, AppArmor mode, SELinux process/file context, denial logs và negative tests khi được phép.

## 24. CI/CD policy-as-code và admission

### 24.1. Một release phải gắn image và runtime policy

Một workload release gồm nhiều artifacts:

```text
Source C -> signed image digest D
          + SBOM/VEX/CVE policy
          + Kubernetes manifests
          + seccomp profile version/hash
          + AppArmor profile name/hash, nếu node hỗ trợ
          + SELinux node policy + volume labels, nếu node hỗ trợ
          + runtimeClass/node pool compatibility matrix
          + positive & negative test evidence
```

Nếu chỉ ký image D nhưng thay Localhost profile trên node, **security posture có thể đổi dù D không đổi**. Vì vậy cần version và kiểm drift cho runtime profiles riêng.

### 24.2. Security gate dạng pseudocode

```text
require image_digest_is_immutable_and_approved
require image_sbom_and_scan_subjects_match_digest
require pod.privileged == false
require all_linux_containers_seccomp in {RuntimeDefault, Localhost}
require no container seccomp == Unconfined
require allowPrivilegeEscalation == false
require capabilities dropped unless reviewed exception

for each target_node_class:
  require seccomp_kernel_support
  if seccomp Localhost: require verified profile present
  if AppArmor required: require kernel AppArmor and profile loaded
  if SELinux required: require SELinux Enforcing and storage compatible

require profile versions/hashes have review and distribution plan
require positive and negative runtime tests
require expiry and owner for any exception
release canary, then full rollout if acceptance criteria met
```

Đây là **policy logic minh họa**, không phải Kubernetes API hoặc CLI script. Việc `RuntimeDefault` không được khai tường minh có thể không đạt Restricted PSA dù kubelet thực default; cần kiểm admission và API semantics của cluster version.

### 24.3. Pod Security admission

Kubernetes Restricted policy giới hạn privileged, seccomp Unconfined, disallowed capabilities và nhiều fields. Namespace labels có thể bật `enforce`/`audit`/`warn` theo Pod Security Admission version. Nhưng Pod Security **không tự phân phối custom seccomp/AppArmor files**, không kiểm SELinux volume labels thật và không chứng minh runtime effective state.

### 24.4. Kiểm toàn bộ container types

Một Pod có thể bao gồm app container, init container, sidecar, ephemeral/debug container. Đừng chỉ kiểm `spec.containers[0]`. Container-level securityContext có thể override Pod profile; policy engine phải phát hiện `Unconfined` overrides.

### 24.5. Negative test matrix

| Input | Expected production outcome |
|---|---|
| Pod `seccompProfile: Unconfined` | DENY |
| Pod RuntimeDefault nhưng container override Unconfined | DENY |
| `privileged: true` | DENY |
| AppArmor Localhost profile chưa được load trên node | BLOCK scheduling/start hoặc preflight |
| App signed nhưng seccomp file hash chưa được review | HOLD/DENY |
| SELinux disabled trên node class bắt buộc enforcing | BLOCK placement |
| HostPath nhạy cảm mount writable | DENY theo volume policy |
| `allowPrivilegeEscalation: true` | DENY theo Restricted policy |
| Non-root, RuntimeDefault, approved LSM, tests pass | Candidate PASS nếu các controls khác đạt |

## 25. Canary, compatibility và hiệu năng

### 25.1. Chi phí vận hành

Các lớp seccomp/LSM có overhead khác nhau theo kernel/rules/call patterns; trong nhiều trường hợp, **chi phí lớn hơn là compatibility và debugging**, không chỉ latency. Một custom rule quá chặt có thể gây intermittent failures ở peak load, log rotation hoặc shutdown. SELinux relabel volumes lớn có thể làm startup chậm; policy rollout cần quan sát.

### 25.2. Một canary có khả năng trả lời câu hỏi

1. Dùng node pool đại diện đúng kernel/runtime/architecture.
2. Tạo baseline metrics trước profile change.
3. Thử đầy đủ startup, health, business requests, background jobs, shutdown, error cases.
4. Áp V2 trên staging rồi canary subset Pods.
5. Monitor 4xx/5xx, latency, restart/OOM, audit denials và SELinux relabel time.
6. Xem tất cả deny events: malicious hay legitimate behavior bị bỏ sót.
7. Rollout hoặc rollback về **V1 reviewed**, không default Unconfined.
8. Ghi image digest/profile hashes/test window/owner.

### 25.3. Metrics khuyến nghị

| Metric | Ý nghĩa | Caveat |
|---|---|---|
| % Pods `Seccomp:2` | Coverage filter mode | Không nói exact profile |
| % AppArmor processes ở enforce | MAC coverage trên AppArmor hosts | Không áp cho SELinux-only hosts |
| % SELinux nodes enforcing | Node baseline | Chưa chắc container domain bị confined |
| AVC/AppArmor denied events | Policy effectiveness/compatibility | Có thể thiếu do audit settings |
| Pod start failures sau policy rollout | Compatibility signal | Có thể do registry/volume failures |
| Localhost profile hash drift | Node config integrity | Cần trusted node instrumentation |
| Unconfined/privileged exceptions | Security debt | Owner + expiry |
| Rollback time | Operational resilience | Không hạ bảo mật vô kiểm soát |

### 25.4. Log data cũng cần bảo vệ

Audit logs có thể chứa file paths, PIDs, service names, labels hoặc thông tin ứng dụng nhạy cảm. Chỉ thu trường cần thiết, kiểm quyền, retention và redaction theo chính sách. Không copy raw secrets hoặc customer data vào report để giải thích denial.

## 26. Các tình huống lựa chọn control theo workload

### 26.1. Web API tối giản

Một Go HTTP API chạy từ `scratch` nhưng vẫn gọi kernel syscalls. Baseline `RuntimeDefault` + non-root + no-new-privileges; giới hạn host mounts, dùng LSM phù hợp để hạn chế file accesses. Test DNS/TLS, signal shutdown và runtime plugins trước khi tùy chỉnh.

**Image tối giản không đồng nghĩa syscall attack surface bằng không.**

### 26.2. Batch processor ghi file

Job cần ghi `/data/out` nhưng không có lý do đụng `/etc`/`/run/secrets`. Seccomp không nhận biết path; dùng mount/DAC/AppArmor hoặc SELinux labels. Một AppArmor profile `deny /** w,` có thể làm job không chạy; viết allow/deny theo nhu cầu, xác minh negative test với benign path.

### 26.3. JVM và syscall `clone3`

JVM hoặc libc thử syscall mới có thể fallback nếu nhận ENOSYS hoặc fail nếu errno khác, tùy implementation. Không sửa bằng `seccomp=unconfined` trên prod; test behavior của JVM trên node runtime thực, profile/syscall arguments và bản nâng cấp hỗ trợ.

### 26.4. GPU hoặc FUSE workload

Native driver/device operations và container mount setup có thể cần quyền hơn web API. Thay vì chạy `privileged` toàn bộ, dùng device plugins, runtimeClass, volume policies, per-device/LSM rules và explicit reviewed syscall/capability exceptions. Test node architecture, driver versions và SELinux device labels.

### 26.5. Dynamic plugin

App tải `.so` từ PVC: seccomp hạn chế một số syscalls, AppArmor/SELinux kiểm paths/objects, nhưng **không kiểm plugin publisher và cryptographic signature**. Cần artifact digest allowlist, signed plugin, SBOM/VEX và volume write restrictions.

### 26.6. Docker socket và hostPath

Tránh mount Docker/containerd socket hoặc thư mục secrets của host vào app container. Một signed image có seccomp/AppArmor vẫn có thể gây rủi ro host compromise nếu nó được cấp runtime control socket có privilege rộng.

## 27. Incident response khi phát hiện policy bypass hoặc denial bất thường

### 27.1. Scenario

Một Pod web service phát sinh `bpf()` denied và SELinux AVC khi cố đọc host-mounted file. Có thể là profiler hợp lệ cần thêm quyền, app regression, hoặc nỗ lực khai thác. Không tự kết luận malware chỉ từ một deny record; phải triage theo context, source image, workload path và threat intelligence.

### 27.2. Runbook

```mermaid
flowchart TD
    ALERT["seccomp/MAC deny bất thường"] --> MAP["Map Pod UID/PID/node/digest/time"]
    MAP --> SAVE["Preserve audit, profile versions/hashes, securityContext"]
    SAVE --> AUTH{"Operation hợp lệ theo business context?"}
    AUTH -->|"Không / nghi compromise"| CONTAIN["Contain workload/egress/credentials per IR"]
    AUTH -->|"Có và profile sai"| CORRECT["Review minimal policy fix in lab"]
    CONTAIN --> SCOPE["Inspect kernel/host exposure and other workloads"]
    SCOPE --> PATCH["Patch/rebuild/revoke tokens if needed"]
    CORRECT --> TEST["Positive + negative tests"]
    PATCH --> TEST
    TEST --> CANARY["Canary reviewed image/profile"]
    CANARY --> MON["Monitor and document postmortem"]
```

### 27.3. Bằng chứng điều tra

- UTC timeline, node pool/kernel/runtime/LSM mode.
- Pod UID, namespace, image index/child digest và process IDs.
- Exact seccomp JSON hash, AppArmor loaded profile hash/name, SELinux policy version/labels.
- Audit syscall/errno/architecture, AppArmor `operation/denied_mask` và SELinux `scontext/tcontext/tclass`.
- DAC UID/GID/capabilities, no-new-privileges, mount modes.
- PVC/CSI/bind mount metadata, không đọc secret contents.
- CI/CD/profile approvals, image signatures/SBOM/CVE/VEX.
- Runtime egress/filesystem changes và scope của affected workloads.
- Containment/rebuild/rollout/rotation decisions và owner.

### 27.4. Không “chữa nhanh” bằng vô hiệu hóa bảo vệ

Không chạy `setenforce 0`, `aa-complain`, `seccomp=unconfined`, `privileged: true`, `chmod -R 777`, hoặc relabel host system directories chỉ để triage một application failure. Nếu bắt buộc break-glass, cần approval, TTL, narrowed scope, logging và rollback plan.

### 27.5. Các decision outcomes

| Quan sát | Cần xác minh | Quyết định |
|---|---|---|
| `bpf()` denied | Có legitimate profiler không? | Không allow bpf toàn bộ mặc định |
| AppArmor deny read secrets | App có thật cần secrets đó không? | Có thể là policy đúng đang chặn |
| SELinux AVC volume | Object/process labels và storage driver | Sửa labeling ở đúng scope |
| `Seccomp: 0` trên Pod expected confined | Privileged/kubelet defaulting/runtime drift | Treat as configuration finding |
| Localhost profile thiếu node | Distribution/scheduler gap | Fix node readiness |
| Image signed, runtime Unconfined | Hai kiểm soát khác nhau | Enforce runtime policy |

## 28. Lab 1 — Kiểm tra seccomp/MAC effective state mà không thay cấu hình

### 28.1. Mục tiêu

Phân biệt **cấu hình dự kiến** với **kernel effective state**. Bài dùng Linux VM/container lab có quyền đọc các thông tin process của chính người học, không yêu cầu quyền root hoặc truy cập Pod khác.

### 28.2. Chuẩn bị

- Một Linux lab đã được cấp phép hoặc Pod/container lab cho phép exec.
- Không dùng production host PID namespace.
- Có `cat`/`grep`/`id` nếu image cung cấp; nếu image distroless thì có thể làm tabletop với output mẫu.
- Chỉ lấy metadata; **không đọc nội dung Secrets hoặc host files nhạy cảm**.

### 28.3. Thực hành đọc trạng thái

```bash
# Chỉ đọc trạng thái process chạy lệnh grep.
grep -E '^(Name|Pid|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status

# Chỉ đọc thông tin LSM gắn với process hiện tại, nếu kernel hỗ trợ.
cat /proc/self/attr/current

# Chỉ đọc UID/GID và nhóm.
id
```

Output giả định cho một process trong container:

```text
Name:  grep
Pid:   42
NoNewPrivs:  1
Seccomp:     2
Seccomp_filters: 1

docker-default (enforce)
uid=10001(app) gid=10001(app) groups=10001(app)
```

Output **không phải kết quả đo thật**. SELinux node có thể hiển thị label dạng `system_u:system_r:container_t:s0:c...` thay vì AppArmor profile, hoặc `/proc/.../attr/current` không được phép đọc theo kernel/config.

### 28.4. Nhiệm vụ

1. Giải thích `Seccomp: 2` nghĩa là mode filter, **không nói rule list nào**.
2. Giải thích `NoNewPrivs: 1` là gì và tại sao không tự thay capabilities.
3. Kiểm process nào đang được đo (`self` vs PID 1).
4. Ghi kernel/runtime/node/architecture nếu có nguồn metadata được cấp phép.
5. Với AppArmor output, xác định tên profile và enforce/complain.
6. Với SELinux output, phân tích user/role/type/level.
7. Nêu ít nhất ba cách PodSpec trông đúng nhưng kernel vẫn không enforce như mong muốn.

### 28.5. Đáp án hướng dẫn

- `Seccomp: 0` cảnh báo nếu policy yêu cầu filter, nhưng cần xác định đó có phải đúng process không.
- AppArmor profile name `enforce` là bằng chứng mạnh hơn chỉ nhìn Pod manifest, nhưng vẫn phải test deny action.
- SELinux context hiển thị type/level; cần biết host `Enforcing` và file target labels.
- Không thấy `Seccomp_filters` không tự có nghĩa không có seccomp (kernel/version differences).
- `NoNewPrivs: 0` cần đánh giá nếu policy yêu cầu `allowPrivilegeEscalation: false`.
- Một process mới có thể được sinh dưới profile khác nếu runtime/PodSpec khác; không ngoại suy từ một process.

**Tiêu chí đạt:** nêu đúng effective state và ít nhất ba giới hạn của phép đo.

## 29. Lab 2 — Seccomp JSON deny syscall `uname` trên Docker VM cô lập

### 29.1. Mục tiêu và cảnh báo

Đây là **lab tùy chọn có side effects**: tạo một file JSON thử nghiệm và một container sống ngắn trên Docker VM lab. **Không dùng profile này trên production**, bởi `defaultAction: SCMP_ACT_ALLOW` là mô hình kém bảo vệ hơn Docker default. Nếu không có Docker lab, chỉ phân tích bằng mắt và kết quả kỳ vọng.

### 29.2. Profile lab

Tạo file `deny-uname-lab.json` trong workspace lab riêng:

```json
{
  "defaultAction": "SCMP_ACT_ALLOW",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["uname"],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": 1
    }
  ]
}
```

File áp dụng cho ví dụ **x86_64 Linux**, không coi là portable ARM64 profile. Các libc/syscalls được dùng bởi container startup khác nhau tùy image, nên kiểm behavior trên target VM.

### 29.3. Positive/negative test

Trên **Docker lab đã được phép**, sau khi tự tạo file JSON ở trên:

```bash
# Chỉ dùng image từ trusted digest trong lab; busybox:1.36 chỉ là mẫu tag.
docker run --rm --security-opt seccomp=builtin \
  busybox:1.36 uname -a

# LAB-ONLY: custom profile default ALLOW, tuyệt đối không production.
docker run --rm \
  --security-opt seccomp=deny-uname-lab.json \
  busybox:1.36 uname -a
```

Nếu Docker CLI resolve profile path relative to working directory, file phải ở đúng CWD. Lệnh thứ nhất có thể hoạt động nếu builtin default cho phép `uname`; lệnh thứ hai **thường** báo Operation not permitted, nhưng outcome cần ghi thực tế chứ không giả định khi host không hỗ trợ.

### 29.4. Câu hỏi

1. Lý do `uname` bị deny ở test hai? → Rule `SCMP_ACT_ERRNO`.
2. Tại sao profile này **không** production-safe? → `SCMP_ACT_ALLOW` mặc định; gần như tất cả syscalls khác được phép.
3. Có ngăn `cat /etc/shadow` không? → Không, nó không kiểm filename; quyền khác quyết định.
4. Nếu chạy trên ARM64 thì sao? → Architecture/rule support khác, phải dùng profile tương thích và verify, không suy test x86.
5. Có nên chuyển mọi syscall deny thành `KILL_PROCESS`? → Không; availability/compatibility cần xem.

### 29.5. Report

```text
Host architecture + kernel:
Docker version:
Profile SHA-256:
Control command exit code:
Seccomp test command exit code:
Observed error:
Expected/actual:
Security caveat about default ALLOW:
Would this be approved in prod? No.
```

**Tiêu chí đạt:** hiểu difference giữa demonstration denylist và baseline allowlist, không biến demo thành hardening proposal.

## 30. Lab 3 — Kubernetes seccomp RuntimeDefault, Localhost và precedence

### 30.1. Mục tiêu

Kiểm tra cách field Pod-level và container-level tác động nhau. Bài ưu tiên **review YAML và client-side dry-run**. Không tạo Pod/đẩy image nếu không được phép.

### 30.2. Pod manifest để đọc

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-precedence-lab
  namespace: security-lab
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: service
      image: registry.example.invalid/lab/app@sha256:<ACTUAL_DIGEST>
      securityContext:
        seccompProfile:
          type: Localhost
          localhostProfile: profiles/service-v1.json
    - name: metrics
      image: registry.example.invalid/lab/metrics@sha256:<ACTUAL_DIGEST2>
      securityContext:
        allowPrivilegeEscalation: false
  initContainers:
    - name: prepare
      image: registry.example.invalid/lab/preparer@sha256:<ACTUAL_DIGEST3>
      securityContext:
        seccompProfile:
          type: RuntimeDefault
```

Các digest placeholders khiến spec **chưa chạy được**. Nếu học viên có file YAML trong workspace lab, có thể kiểm cú pháp local với:

```bash
kubectl apply --dry-run=client -f seccomp-precedence-lab.yaml
```

`--dry-run=client` không tạo Pod; nhưng khả năng schema validation phụ thuộc kubectl/version và có thể vẫn cần cluster API discovery. Không chạy `kubectl apply` thật trên production.

### 30.3. Bảng đáp án

| Container | Seccomp effective request | Vì sao? |
|---|---|---|
| `service` | `Localhost: profiles/service-v1.json` | Container override |
| `metrics` | `RuntimeDefault` | Inherit Pod-level |
| `prepare` | `RuntimeDefault` | Explicit init-container field |
| Ephemeral container chưa có | Theo cấu hình khi được thêm | Không tự xuất hiện trong Pod create spec |

### 30.4. Negative tests trên giấy

- Thay `service` thành `Unconfined` → có thể vi phạm Restricted.
- Bỏ file `service-v1.json` khỏi một node → startup/scheduling failure nếu Pod đến đó.
- Đặt `localhostProfile` với `type: RuntimeDefault` → sai điều kiện schema.
- Cho `privileged: true` cùng mục tiêu enforce seccomp → mâu thuẫn, seccomp không ràng buộc.
- Bỏ Pod-level field mà không bật kubelet `seccompDefault` → không suy RuntimeDefault tự có.

### 30.5. Bằng chứng khi được phép chạy lab thực

- `kubectl describe pod` và Events, runtime version/node.
- `/proc/1/status` của từng container khi image có read tools.
- Seccomp profile hash/tên trên node và negative syscall test benign.
- Ghi rõ **effective** vs **requested** state.

**Tiêu chí đạt:** phân biệt kế thừa, override và node-level prerequisites, không sử dụng Unconfined như lối thoát.

## 31. Lab 4 — AppArmor Localhost và deny-write trên node lab

### 31.1. Điều kiện an toàn

Bài có một bước **đòi host admin để load profile**; chỉ chạy trong **VM/cluster lab do giảng viên cấp quyền**, có snapshot/rollback. Nếu không có AppArmor hoặc không có quyền host admin, hoàn thành tabletop với log giả; không xin privileged access lên production.

### 31.2. Profile học tập

```text
#include <tunables/global>

profile k8s-lab-deny-write flags=(attach_disconnected) {
  #include <abstractions/base>

  file,
  deny /** w,
}
```

Giải thích: `file,` cho phép một tập file operations theo profile, nhưng explicit `deny /** w,` ngăn writes, bất kể file mode bits có cho phép. Đây là **profile demo** không phải policy đầy đủ cho webserver production.

### 31.3. Load profile (chỉ VM lab)

```bash
# LAB-ONLY: giảng viên/host admin đảm bảo file profile đã được review.
sudo apparmor_parser -r -W /etc/apparmor.d/k8s-lab-deny-write

# READ-ONLY: xác minh loaded profile và mode.
sudo aa-status
```

Lệnh load có side effects lên kernel profile table của host; **không thực hiện** nếu không có sự cho phép host admin.

### 31.4. Pod YAML mẫu

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-lab
  namespace: security-lab
spec:
  securityContext:
    appArmorProfile:
      type: Localhost
      localhostProfile: k8s-lab-deny-write
  containers:
    - name: check
      image: registry.example.invalid/lab/busybox@sha256:<ACTUAL_DIGEST>
      command: ["sh", "-c", "sleep 3600"]
```

Bản mẫu cần digest thật, namespace lab, Pod Security policy phù hợp và profile đã load trên node trước khi dùng.

### 31.5. Dự kiến nếu được cấp quyền exec trong Pod lab

```bash
# LAB-ONLY: chỉ đọc mode.
kubectl exec -n security-lab apparmor-lab -- cat /proc/1/attr/current

# LAB-ONLY: tạo file vô hại để xác nhận denial, không truy cập secrets.
kubectl exec -n security-lab apparmor-lab -- touch /tmp/apparmor-check
```

Dự kiến `touch` bị Permission denied khi profile enforce; actual outcome phải được ghi rõ. Nếu Pod không start, kiểm profile loaded trên đúng node; không chạy `apparmor=unconfined` để né test.

### 31.6. Câu hỏi

1. `Complain` có chặn writes như `enforce` không? → Không theo same enforcement semantics.
2. Profile name khác filename có được không? → Có; YAML cần name loaded vào kernel.
3. UID 0 có bypass AppArmor không? → Không mặc nhiên; profile vẫn có thể deny.
4. Kubernetes tự load profile chưa? → Không theo hướng dẫn mặc định; cần node provisioning/operator.
5. Có thể dùng same policy trên SELinux-only node không? → Không, phải chuyển mục tiêu MAC sang policy tương ứng.

**Tiêu chí đạt:** trình bày được đường đi file profile → kernel loaded profile → Pod reference → runtime effective mode → denied operation.

## 32. Lab 5 — SELinux process labels, volume labels và AVC triage

### 32.1. Mục tiêu và ranh giới

Bài **chủ yếu chỉ đọc** trên một node Linux lab có SELinux. Không dùng `setenforce`, `chcon`, `restorecon` hoặc Docker `:Z` trên host thật chỉ để học. Giảng viên có thể cung cấp bộ labels giả nếu không có SELinux node.

### 32.2. Lệnh quan sát an toàn

```bash
# READ-ONLY với quyền phù hợp.
getenforce
sestatus
id -Z
ls -Zd /srv/container-lab/data
ps -eZ
```

`id -Z` thể hiện context của process hiện tại khi SELinux có hiệu lực; không nhất thiết giống Pod app. `ps -eZ` có thể cần quyền để thấy process cụ thể. `ls -Zd` kiểm file/dir label, không đọc nội dung.

### 32.3. Tình huống giả định

```text
Process: system_u:system_r:container_t:s0:c12,c34
Data directory: unconfined_u:object_r:default_t:s0
Mode bits: 0777
Observed: app write /data/report.csv -> Permission denied
AVC: denied { write } scontext=container_t tcontext=default_t
```

Câu hỏi:

1. Vì sao `0777` chưa đủ? → DAC cho phép nhưng SELinux type/MCS policy có thể deny.
2. Có nên `chmod 777` nữa không? → Không giải quyết MAC policy.
3. Có nên đặt SELinux Permissive toàn node? → Không.
4. Cần kiểm gì? → Process domain/MCS, target label/type, mount mode, driver, policy.
5. `:z` khác `:Z`? → Shared vs private SELinux relabel semantics khi Docker hỗ trợ.
6. Có nên dùng `:Z` cho `/home`/`/etc`? → **Không**, host disruption risk.

### 32.4. Thiết kế remediation (tabletop)

- Nếu volume không cần mount, bỏ mount.
- Nếu cần, phân phối đúng volume/SELinux labels bằng orchestrator/storage driver được chấp thuận.
- Kiểm tính tương thích MCS khi nhiều Pods share volume.
- Giữ read-only nếu app chỉ đọc.
- Review UID/GID/`fsGroup` riêng.
- Test dưới node SELinux Enforcing trong staging và ghi AVC/positive result.

### 32.5. Report

```text
Host SELinux mode:
App process context:
Volume path / context:
DAC permissions and mount mode:
AVC operation/source/target class:
Root cause candidate:
Safe remediation plan:
Risks of relabel:
Positive/negative verification:
```

**Tiêu chí đạt:** phân biệt DAC, MAC và label change; không sửa quyền hệ thống tùy tiện.

## 33. Lab 6 — SecurityContext tổng hợp và kiểm thử admission

### 33.1. Đề bài

Một nhóm cần triển khai `reporting-api` trong namespace `security-lab` với:

- Linux image đã được verify digest/signature/SBOM.
- Non-root UID 10001; không có `privileged`.
- `allowPrivilegeEscalation: false`.
- Drop all capabilities.
- Seccomp `RuntimeDefault`.
- AppArmor `RuntimeDefault` trên các node **thực có AppArmor**.
- SELinux policy/volume labels tương ứng trên các node dùng **SELinux**, không giả AppArmor và SELinux có đồng thời.
- Rootfs read-only, có writable cache volume tách biệt.
- Init containers/sidecars không được override sang Unconfined.

### 33.2. YAML để review (nhánh node AppArmor)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reporting-lab
  namespace: security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: reporting-lab
  template:
    metadata:
      labels:
        app: reporting-lab
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
        appArmorProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/lab/reporting@sha256:<REAL_DIGEST>
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: cache
              mountPath: /var/cache/reporting
      volumes:
        - name: cache
          emptyDir:
            sizeLimit: 128Mi
```

**Không apply nguyên văn.** Image digest là placeholder; app có thể cần writable paths, probes, resources, service account và các controls khác. `appArmorProfile` đòi Kubernetes/node support phù hợp; với SELinux-only node dùng policy SELinux tương ứng, không chuyển thẳng AppArmor field và coi enforce.

### 33.3. Phân tích positive tests

| Test | Expected |
|---|---|
| Correct Pod securityContext, supported AppArmor node | Eligible for policy validation |
| Process UID 10001 | Pass non-root requirement |
| Seccomp filter effective | `Seccomp:2` nếu tool/process và runtime hỗ trợ |
| AppArmor effective mode | Expected runtime profile `enforce` |
| App ghi cache volume | Thành công nếu DAC/LSM/mount cho phép |
| App cố ghi image rootfs | Bị deny theo read-only mount |
| Không có access tới mounted secrets không cần | Không mount; policy hạn chế |

### 33.4. Kiểm thử âm tính

- `seccompProfile.type: Unconfined` → DENY.
- Container override Pod-level profile sang Unconfined → DENY.
- `privileged: true` → DENY.
- `allowPrivilegeEscalation: true` → DENY trong Restricted policy.
- AppArmor `Localhost` name không load → block/preflight.
- Host không có AppArmor nhưng policy yêu cầu AppArmor → không schedule vào đó.
- App signed nhưng có init container privileged → DENY.
- SELinux volume context conflict → triage/deny rollout, không tắt SELinux.
- Rootfs writable khi policy yêu cầu read-only → DENY.
- HostPath Docker socket mount → DENY.

### 33.5. Báo cáo nộp

Mỗi test ghi: `PodSpec field / expected result / actual result (nếu có cluster lab) / runtime evidence / root cause / safe remediation`. Không chỉ đánh dấu PASS dựa vào YAML parse.

**Tiêu chí đạt:** phân biệt schema check, Pod Security check và **kernel effective enforcement** trên đúng node.

## 34. Lab 7 — Multi-node profile readiness và cấu hình drift

### 34.1. Mô phỏng một cluster

```text
Node A: Ubuntu-like, containerd, AppArmor loaded, seccomp Localhost v3
Node B: Ubuntu-like, containerd, AppArmor loaded, seccomp Localhost v2
Node C: Fedora-like, CRI-O, SELinux Enforcing, seccomp Localhost v3
Node D: Ubuntu-like, containerd, AppArmor disabled, seccomp Localhost file missing

Pod release R:
  image digest I
  seccomp Localhost profiles/reporting-v3.json
  AppArmor Localhost reporting-v3 (trên AppArmor nodes)
  needs /data volume writable
```

Các nodes và versions giả định. Kubernetes không tự map tên `reporting-v3` tới chính sách tương đương SELinux node C.

### 34.2. Nhiệm vụ

- Lập **node capability matrix** có LSM mode, seccomp profile hash, runtime version và storage driver.
- Chọn nhóm nodes cho Pod R và lý do.
- Giải thích Node B v2 có thể có **cùng file name nhưng khác nội dung**.
- Giải thích Node D không thể được coi an toàn chỉ vì Pod field `Localhost` đã khai.
- Với Node C, xây một **SELinux-specific admission/deployment policy** thay vì copy AppArmor profile.
- Đề xuất node labels/taints/affinity và preflight profile readiness.
- Thiết kế rollout profile v3 cho toàn node pool trước khi ứng dụng chuyển sang R.

### 34.3. Ma trận đáp án định hướng

| Node | SECcomp v3 file/hash | LSM phù hợp | Có thể schedule Pod R theo policy? |
|---|---|---|---|
| A | Có và verify | AppArmor loaded v3 | Candidate PASS |
| B | Chỉ v2 | AppArmor loaded v3 | HOLD cho tới khi seccomp v3 đủ |
| C | Có v3 | SELinux enforcing; cần variant policy | Không dùng nguyên AppArmor spec |
| D | Thiếu file | AppArmor disabled | FAIL/HOLD |

### 34.4. Negative drift cases

1. Node A thay kernel/libseccomp, profile không còn load được.
2. Node B copy file v3 nhưng không verify hash/signature.
3. Node C volume PVC labels không tương thích MCS.
4. Node D tự fallback sang Unconfined.
5. Deployment controller chuyển Pod sang node pool khác do resource pressure.
6. Sidecar injected với profile không tương thích.
7. Policy V3 được thay nhưng release record vẫn ghi V2.
8. Cluster event log thiếu, không biết vì sao Pod failed start.

### 34.5. Kết quả cần nộp

```text
Node inventory reference:
Kernel/runtime/LSM capabilities:
Profile names + hashes:
Prepared nodes:
Unprepared nodes:
Placement constraints:
Rollout order:
Canary/negative tests:
Rollback plan:
Owner and review time:
```

**Tiêu chí đạt:** không dùng tên file/node label đơn lẻ làm bằng chứng profile thực đã được load, và có kiểm tra phiên bản/hashes trên mọi target nodes.

## 35. Lab 8 — Tabletop incident: phát hiện seccomp/MAC đã bị vô hiệu hóa

### 35.1. Tình huống

Một Pod `payments-api` bản D1 được build/signed/scan, từng triển khai với:

```text
runAsNonRoot = true
allowPrivilegeEscalation = false
seccompProfile = RuntimeDefault
AppArmor Localhost = payments-v3
readOnlyRootFilesystem = true
```

Sau một emergency troubleshooting không được review:

- Một deployment patch đặt `privileged: true` cho sidecar diagnostics.
- AppArmor policy `payments-v3` trên một node được chuyển sang `complain`.
- Pod app nhận writable shared volume chứa native plugin không được phê duyệt.
- Runtime telemetry phát hiện một process mới thử `bpf()` và đọc `/run/host-config`.
- Nhiều Pods cùng image digest D1 nhưng effective policy khác nhau.

### 35.2. Câu hỏi điều tra

1. Signature D1 còn valid có nghĩa runtime posture vẫn đạt không? **Không.**
2. Privileged sidecar có thể bypass seccomp không? **Có với privileged container theo Kubernetes docs.**
3. AppArmor `complain` có enforce giống `enforce` không? **Không.**
4. Một writable volume có tự trở thành safe vì app rootfs read-only không? **Không.**
5. Vì sao cần xem cả PodSpec và effective process contexts? **Có thể mismatch do node/config/runtime drift.**
6. `bpf()` attempt luôn là malware không? **Không; có thể profiler hợp lệ hoặc malicious.**
7. Có nên dùng `setenforce 0` để xem lỗi biến mất không? **Không trên production.**
8. Có cần điều tra signer/SBOM/runtime plugin không? **Có**, nhưng scope tách biệt với MAC violation.
9. Xóa plugin file có chắc code đã ngừng chạy? **Không**, process có thể vẫn map code.
10. Một node đổi profile nhưng không đổi image digest có phải incident-worthy? **Có thể**, tùy impact/trust policy.

### 35.3. Runbook tabletop

1. Ghi UTC incident timeline, nodes, Pod UID, image/child digest, runtime/LSM states.
2. Preserve seccomp filters/profile hash và AppArmor/SELinux audit records.
3. Xác định patch actor, admission/break-glass approval và privileges được thêm.
4. So sánh effective state các Pods cùng D1 trên node pools khác nhau.
5. Contain suspicious workloads, egress và credentials theo IR policy nếu có dấu hiệu compromise.
6. Revert unauthorized privileged sidecar, restore enforce profile theo change control.
7. Quarantine/replace unsigned plugin artifact, verify source/hash và clean rollout.
8. Build profile/image release mới nếu cần; test positive/negative và node compatibility.
9. Rollout known-good securityContext/profile versions; verify `Seccomp:2`, LSM enforcing và denied-operation tests.
10. Monitor further attempts, rotate secrets nếu scope điều tra yêu cầu.
11. Document root causes: policy drift, missing approval, privilege bypass, host profile change.
12. Cập nhật admission/node readiness checks để chặn lặp lại.

### 35.4. Bằng chứng nộp bài

```text
Case ID / UTC timeline:
Image index + child digests:
Pod UID + namespaces + node pools:
Expected profiles:
Actual seccomp mode:
Actual AppArmor/SELinux context:
Profile hash drift:
Runtime denials / syscall + object:
Unauthorized config changes:
Runtime plugin artifact identity:
Containment/actions:
Known-good rollback profile/image:
Post-remediation positive/negative tests:
Remaining gaps + owner + deadline:
```

### 35.5. Tiêu chí chấm

| Điều kiện | Đạt khi nào? |
|---|---|
| Scope | Phân biệt app, sidecar, node và plugin |
| Evidence | Có Pod UID/time/image digest/profile hashes/logs |
| Root cause | Xác định privileged/complain/volume drift thay vì chỉ “app lỗi” |
| Containment | Không khuyến nghị tắt bảo vệ production |
| Recovery | Khôi phục profile enforcing và kiểm actual process state |
| Governance | Có change approval, owner, rollback và anti-drift tests |

**Tiêu chí đạt:** chứng minh profile được enforce ở runtime, không chỉ trong Git; xử lý bypass theo security incident runbook mà không xóa logs hoặc giảm bảo vệ để che lỗi.

## 36. Checklist áp dụng seccomp và MAC trong môi trường thật

### 36.1. Bối cảnh và runtime

- [ ] Đã xác định service/workload owner, risk tier và environment.
- [ ] Đã xác nhận exact image index/child manifest digest.
- [ ] Đã lưu SBOM/CVE/VEX/security review cho image.
- [ ] Đã xác nhận node OS/kernel/libseccomp/container runtime versions.
- [ ] Đã ghi host architecture và runtimeClass, nếu có.
- [ ] Đã phân loại node dùng AppArmor, SELinux hoặc LSM khác.
- [ ] Đã kiểm kernel thực hỗ trợ seccomp filter mode.
- [ ] Đã biết node pool nào có AppArmor profiles loaded.
- [ ] Đã biết SELinux host đang `Enforcing`/`Permissive`/`Disabled`.
- [ ] Đã review containers, init containers, sidecars và ephemeral containers.
- [ ] Không có workload `privileged` ngoài approved exception.
- [ ] Không có `CAP_SYS_ADMIN` hoặc capabilities rộng ngoài exception.
- [ ] Các ranh giới trust (host mounts, secrets, devices, networks) được ghi.

### 36.2. Seccomp

- [ ] Các Linux containers request `seccompProfile: RuntimeDefault` hoặc approved `Localhost`.
- [ ] Không có `Unconfined` override bị bỏ sót ở container level.
- [ ] Đã kiểm kubelet `seccompDefault` nếu dựa vào defaulting.
- [ ] Không giả định seccomp default Docker giống containerd/CRI-O.
- [ ] Custom JSON profile đã validate theo runtime/kernel/libseccomp support.
- [ ] Architecture/ABI của syscall rules đúng platforms được deploy.
- [ ] Custom `defaultAction` không vô tình mở tất cả syscalls.
- [ ] `ERRNO`/`LOG`/`KILL` effects được hiểu và test.
- [ ] Lệnh sử dụng `Localhost` trỏ đúng file dưới kubelet seccomp root.
- [ ] File profile có version/hash, owner và bảo vệ chống sửa.
- [ ] Mọi target nodes có profile trước khi schedule Pod.
- [ ] Đã test startup, normal workload, error/shutdown và native paths.
- [ ] Đã thực hiện negative syscall test benign.
- [ ] Đã kiểm effective `Seccomp` state của process đúng.
- [ ] Không coi `Seccomp:2` đủ bằng chứng đúng chính sách.
- [ ] Runtime syscall denials được thu khi khả thi, nêu audit blind spots.

### 36.3. AppArmor

- [ ] Node kernel thực bật AppArmor.
- [ ] Profile đã load và ở `enforce` nếu policy yêu cầu.
- [ ] Pod/container `appArmorProfile` khai đúng API version.
- [ ] `RuntimeDefault` và `Localhost` không bị trộn tên/path.
- [ ] `localhostProfile` là tên profile đã load trên node.
- [ ] AppArmor profile thực đã có trên mọi eligible nodes.
- [ ] Scheduler/placement không đưa Pod vào node thiếu profile.
- [ ] Quyền file/path/exec transitions có reason và test.
- [ ] Không để `complain` là production enforcement thay cho `enforce`.
- [ ] AppArmor DENIED logs được phân tích về đúng operation.
- [ ] Positive tests vẫn chạy; negative tests bị deny như dự kiến.
- [ ] Không thay `docker-default` cho mọi container bằng custom profile chưa review.

### 36.4. SELinux và volumes

- [ ] Host SELinux là `Enforcing` nếu workload dựa vào MAC layer này.
- [ ] Đã xác nhận process domain/type và file/volume object labels.
- [ ] Đã hiểu `user:role:type:level` và MCS categories.
- [ ] Không tái sử dụng MCS levels tùy tiện giữa tenants/Pods.
- [ ] Không dùng `seLinuxOptions.type` đặc biệt để bypass confinement.
- [ ] Đã review volume driver/CSI SELinux relabel/mount support.
- [ ] Shared volumes và MCS conflicts được xử lý.
- [ ] Không mount host system directories với Docker `:Z`/`:z` tùy tiện.
- [ ] Không `chmod 777` để né SELinux AVC deny.
- [ ] Không tắt SELinux bằng `setenforce 0` để chạy ứng dụng.
- [ ] Đã xem `ls -Z`/`ps -Z`/AVC evidence trên đúng node.
- [ ] Đã tách SELinux labeling issue khỏi DAC/`fsGroup` và read-only mount.
- [ ] Labeling/host policy changes có owner, approval và rollback.

### 36.5. CI/CD và runtime monitoring

- [ ] Image digest, runtime profile versions và node support matrix được liên kết.
- [ ] Pod Security/admission chặn privileged và Unconfined theo policy.
- [ ] Security profile distribution là một phần rollout/cluster provisioning.
- [ ] Localhost profile hashes/loaded modes có drift monitoring.
- [ ] Có positive/negative tests trên tất cả target architectures.
- [ ] Có baseline runtime metrics trước khi canary.
- [ ] Có owner/TTL cho exceptions, không global bypass.
- [ ] Không chấp nhận app ký image nhưng seccomp/MAC unconfined.
- [ ] Secrets access/network egress được kiểm độc lập.
- [ ] Các native/runtime plugins được quản trị source/hash/permissions riêng.
- [ ] Khi denial phát sinh, có triage runbook `EPERM`/`EACCES`/`SIGSYS`.
- [ ] Có kế hoạch rollback về profile reviewed version.
- [ ] Có inventory ràng buộc Pod UID/image digest/profile hash/node UTC.
- [ ] Không thu/log raw secret values trong diagnostics.
- [ ] Có incident process nếu phát hiện policy bypass hoặc tampering.

## 37. Những ngộ nhận phổ biến cần sửa

| Nhận định sai | Sự thật phải nhớ |
|---|---|
| “Non-root container không cần seccomp.” | Non-root vẫn có nhiều syscalls tới shared kernel. |
| “Container có namespace nên kernel độc lập.” | Linux containers chia sẻ host kernel. |
| “Seccomp kiểm được file path bắt đầu `/secrets`.” | Seccomp-BPF không là path ACL; dùng LSM/mount/DAC. |
| “`SCMP_ACT_LOG` tương đương deny.” | Nó có thể log và cho syscall tiếp tục. |
| “`SCMP_ACT_ERRNO` luôn in audit log.” | Không bảo đảm; chỉ trả errno có thể đủ. |
| “`SCMP_ACT_KILL_PROCESS` luôn tốt hơn `ERRNO`.” | Rủi ro availability/diagnostics; cần test. |
| “Custom profile có `defaultAction: ALLOW` là hardening.” | Có thể rất permissive, kém RuntimeDefault. |
| “Một JSON profile có thể dùng mọi architecture.” | Syscall numbers/ABIs/kernels khác. |
| “Default seccomp Docker luôn bằng containerd.” | Runtime defaults có thể khác theo version. |
| “`Seccomp: 2` chứng minh đang dùng đúng profile V3.” | Chỉ chứng minh filter mode, không content. |
| “Đọc `/proc/self/status` nghĩa đang đọc PID 1 app.” | `self` là tiến trình đọc lệnh, không mặc định app. |
| “Bỏ `seccompProfile` nghĩa Kubernetes tự dùng RuntimeDefault.” | Phụ thuộc kubelet `seccompDefault`/runtime policy. |
| “`Localhost` seccomp trỏ được file ở laptop.” | Path là profile ở node kubelet, không ở client. |
| “Kubernetes tự phân phối mọi AppArmor profiles.” | Cần node provisioning/operator; loaded profile chưa chắc có. |
| “AppArmor Localhost nhận path JSON.” | Nó nhận tên AppArmor profile đã load. |
| “AppArmor chỉ là chmod mở rộng.” | AppArmor là kernel MAC profile, có kiểm file/exec/caps/network tùy rule. |
| “`complain` nghĩa deny và log.” | Thường log mà không enforce như `enforce`. |
| “`docker-default` là policy cho Docker daemon.” | Đó là profile áp trên container processes, không mặc định daemon. |
| “SELinux policy chỉ quan tâm pathname.” | SELinux dựa trên security labels/types/MCS. |
| “File `0777` chắc container ghi được.” | SELinux/AppArmor/mount mode có thể deny. |
| “SELinux allow nghĩa DAC tự allow.” | DAC và MAC đều phải cho phép. |
| “SELinux `Permissive` tương đương `Enforcing`.” | Permissive thường log nhưng không enforce denials. |
| “Pod YAML có `seLinuxOptions` nghĩa mọi node enforcing.” | Node phải thực bật SELinux. |
| “Mọi container dùng `container_t` trên mọi distro.” | Context/type phụ thuộc host SELinux policy/runtime. |
| “Cùng type nghĩa có thể bỏ qua MCS.” | MCS categories có thể giới hạn isolation. |
| “Gán cùng `s0:c1,c2` cho mọi Pods là an toàn.” | Có thể phá ranh giới MCS nếu sharing conditions phù hợp. |
| “Docker `:Z` chỉ thay container path.” | Có thể relabel **host path** thật, rủi ro lớn. |
| “Có thể `:Z` mount `/home` không sao.” | Có thể làm hỏng host services/file access. |
| “Gặp AVC nên `setenforce 0` để sửa.” | Phải tìm label/policy/permission root cause. |
| “`audit2allow` output luôn là correct least-privilege rule.” | Có thể mở quyền quá rộng, phải review. |
| “Không có AVC nghĩa không có SELinux deny.” | Logs có thể thiếu, rate-limited hoặc collector lỗi. |
| “AppArmor và SELinux có thể luôn enforce cùng lúc.” | LSM stacking phụ thuộc kernel/distro. |
| “`privileged: true` cộng seccomp RuntimeDefault vẫn bị lọc.” | Kubernetes privileged container là seccomp Unconfined. |
| “`allowPrivilegeEscalation: false` tự drop quyền hiện có.” | `no_new_privs` chặn một số đường tăng quyền, không xóa capabilities. |
| “`CAP_SYS_ADMIN` là một capability nhỏ.” | Quyền rất rộng; cần tránh cho app thông thường. |
| “Read-only rootfs ngăn mọi ghi.” | Writable mounts/volumes vẫn có thể ghi. |
| “Seccomp hạn chế network destinations.” | Nó không là IP/domain network policy. |
| “Rootless container không dùng chung kernel.” | Vẫn dùng host kernel với user namespace semantics. |
| “Có seccomp thì không cần vá kernel.” | BPF filter không ngăn mọi kernel CVEs. |
| “Docker image signed chứng minh Pod MAC enforcing.” | Image signature và runtime policy độc lập. |
| “Một trace healthcheck đủ tạo allowlist.” | Thiếu startup/error/feature/native paths. |
| “Profile đặt trong ConfigMap có nghĩa kernel đã load.” | Chưa; cần loader/provisioner và effective verification. |
| “One size fits all: profile Go API và JVM giống nhau.” | Syscall/runtime dependencies khác. |
| “Kubernetes scheduler mặc định biết node nào có custom AppArmor profile.” | Không bảo đảm; phải thiết kế placement/readiness. |
| “Lỗi `EPERM` chắc chắn do seccomp.” | DAC/capabilities/AppArmor/SELinux cũng có thể gây lỗi. |
| “Lỗi `EACCES` chắc chắn do file mode.” | MAC/mount/filesystem policies cũng có thể gây. |
| “Ứng dụng lỗi thì giảm tất cả profiles về Unconfined.” | Triage trong lab và rollback về reviewed policy. |
| “Không cần log policy profile versions.” | Drift có thể xảy ra mà image digest không đổi. |
| “Runtime denial là bằng chứng chắc chắn malware.” | Có thể legitimate compatibility issue hoặc attack attempt, cần triage. |
| “Một positive test đủ chứng minh deny rule đúng.” | Cần cả negative test và effective state. |
| “Ký custom profile đảm bảo nó được áp.” | Signature bảo vệ artifact integrity, không chứng minh kernel loaded state. |

## 38. Câu hỏi ôn tập và đáp án định hướng

1. **Seccomp là gì?** Linux kernel mechanism giới hạn syscalls của process.
2. **MAC là gì?** Mandatory Access Control áp chính sách truy cập không phụ thuộc quyết định tùy ý của file owner.
3. **AppArmor khác SELinux điểm chính?** AppArmor profile thường dựa trên paths/rules; SELinux dùng security labels/types.
4. **DAC là gì?** UID/GID/mode bits/ACL permissions.
5. **Linux container có kernel riêng không?** Không, chia sẻ host kernel.
6. **Seccomp lọc những thông tin gì?** Syscall number/architecture/some numeric arguments.
7. **Seccomp có thể đọc nội dung pathname pointer an toàn không?** Không theo cơ chế filter thông thường.
8. **Muốn chặn đọc file `/run/secrets/x` dùng gì?** Tránh mount + DAC + AppArmor/SELinux + secret policy.
9. **`SCMP_ACT_ALLOW` làm gì?** Cho syscall qua filter tới các kernel checks khác.
10. **`SCMP_ACT_ERRNO` làm gì?** Không chạy syscall, trả configured errno.
11. **`SCMP_ACT_LOG` có chặn không?** Không tự chặn.
12. **`SCMP_ACT_KILL_PROCESS` có rủi ro gì?** Termination/outage khó debug nếu rule sai.
13. **`SCMP_ACT_NOTIFY` có tự an toàn không?** Không, cần supervisor trust model và kernel/runtime compatibility.
14. **`defaultAction: SCMP_ACT_ALLOW` phù hợp prod không?** Thường không là baseline hardening.
15. **Docker default seccomp profile thường dùng deny-by-default không?** Theo docs, `ERRNO` default và allow rules.
16. **Docker default có bất biến giữa versions không?** Không.
17. **Kubernetes `RuntimeDefault` lấy policy ở đâu?** Container runtime của node.
18. **`Unconfined` nghĩa gì?** Không áp seccomp restrictions theo type đó.
19. **`Localhost` seccomp profile path thuộc máy nào?** Node kubelet root.
20. **Vì sao node thiếu profile làm Pod fail?** Runtime không tìm/áp được requested profile.
21. **Container-level seccomp có ưu tiên cao hơn Pod-level không?** Có.
22. **Init container có thể có profile riêng không?** Có.
23. **Kubelet `seccompDefault` dùng để làm gì?** Default workload không khai seccomp sang RuntimeDefault.
24. **Nếu kubelet defaulting không bật, Pod không khai profile có thể chạy gì?** Unconfined fallback theo docs.
25. **Privileged có thể vô hiệu hóa seccomp không?** Kubernetes privileged chạy Unconfined.
26. **`allowPrivilegeEscalation: false` tương ứng điều gì?** `no_new_privs` theo semantics.
27. **`no_new_privs` có drop caps hiện có không?** Không.
28. **Tại sao drop `CAP_SYS_ADMIN`?** Giảm các quyền kernel/mount/namespaces rất rộng.
29. **`Seccomp:2` nói gì?** Process ở filter mode, không xác định exact profile.
30. **`/proc/self/status` là của app PID 1 không?** Không nhất thiết, là process đọc status.
31. **`strace` đủ chứng minh mọi syscalls chưa?** Không, chỉ các paths đã quan sát.
32. **AppArmor `enforce` vs `complain`?** Enforce block; complain chủ yếu log.
33. **Docker `docker-default` áp cho daemon không?** Không, container profile.
34. **AppArmor Localhost cần điều kiện gì?** Node có kernel support và profile đã load đúng tên.
35. **Kubernetes AppArmor field hiện đại tên gì?** `securityContext.appArmorProfile`.
36. **Annotation AppArmor cũ còn nên dùng mặc định không?** Không ở Kubernetes hiện đại, dùng field khi API version hỗ trợ.
37. **SELinux context có mấy phần?** User, role, type, level.
38. **`container_t` thường mô tả gì?** Container process domain trong một số container-selinux policies.
39. **`container_file_t` thường mô tả gì?** File object type cho container data trong policy hỗ trợ.
40. **MCS categories dùng để làm gì?** Bổ sung cô lập labels giữa workloads.
41. **Có được copy same MCS level cho nhiều Pods không?** Không nếu điều đó phá isolation; cần review.
42. **`getenforce` có thể trả gì?** Enforcing, Permissive, Disabled.
43. **`ls -Z` giúp gì?** Xem SELinux labels file/dir.
44. **`ps -Z` giúp gì?** Xem SELinux process contexts.
45. **SELinux AVC thường ghi fields nào?** `scontext`, `tcontext`, `tclass`, operation.
46. **AppArmor denial log thường có gì?** `profile`, operation, name/path, requested/denied mask.
47. **Docker bind mount `:z` và `:Z` khác nhau?** Shared vs private relabel semantics.
48. **Có nên dùng `:Z` cho `/etc`/`/home` không?** Không, nguy hiểm host relabel.
49. **`readOnlyRootFilesystem` chặn ghi `emptyDir` không?** Không, volume có thể writable.
50. **`EPERM` là bằng chứng chắc do seccomp không?** Không, nhiều lớp có thể từ chối.
51. **`EACCES` là bằng chứng chắc do SELinux không?** Không.
52. **Một Pod field `RuntimeDefault` đủ chứng minh effective filter?** Chưa; kiểm process/runtime.
53. **AppArmor profile file trong ConfigMap đủ để enforce?** Chưa, node phải load kernel profile.
54. **Vì sao policy thay khi image digest không đổi?** Node profile/LSM/config có thể được chỉnh độc lập.
55. **Có nên chạy `audit2allow` rồi apply ngay?** Không, review root cause và least privilege.
56. **Một profiler cần bpf có nên cho toàn app `Unconfined`?** Không mặc định, phân tích narrow exception.
57. **Signed image có thay seccomp/MAC không?** Không.
58. **Khi sidecar privileged được inject, cần làm gì?** Triage/deny theo policy, xem blast radius.
59. **Vì sao phải test trên ARM64 và AMD64?** Syscalls/ABI/native libraries và runtime differences.
60. **Bài học trọng tâm?** **Seccomp giới hạn API kernel, MAC giới hạn quyền truy cập tài nguyên; phải kiểm cả policy requested và kernel enforced state.**

## 39. Tài liệu tham khảo và kết luận

Các tài liệu dưới đây cần đối chiếu với **Kubernetes/kernel/container runtime phiên bản được triển khai thật**. Không sao chép lệnh load profile/relabel từ bài vào production; các ví dụ lab có thể thay đổi theo cấu hình host.

### 39.1. Kubernetes

- [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — `RuntimeDefault`, `Localhost`, kubelet defaulting và labs.
- [Kubernetes — Seccomp and Kubernetes](https://kubernetes.io/docs/reference/node/seccomp/) — API semantics, precedence và restrictions.
- [Kubernetes — Restrict a Container's Access to Resources with AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) — loaded profiles, `appArmorProfile`, deny-write demo và audit.
- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — seccomp, AppArmor, SELinux, capabilities, no-new-privileges, volume labeling.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Restricted/Baseline controls và phiên bản.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/audit/warn, namespace policies.
- [Kubernetes — Security Profiles Operator](https://github.com/kubernetes-sigs/security-profiles-operator) — quản trị/phân phối security profiles theo capabilities.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — mount semantics và volume lifecycle.
- [Kubernetes — SELinux volume mount integration](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#efficient-selinux-volume-relabeling) — hỗ trợ mount/relabel theo version và CSI driver.

### 39.2. Docker và Linux kernel

- [Docker — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/) — default profile, syscall blocking và custom JSON.
- [Docker — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/) — `docker-default`, profile management và logs.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — `:z`/`:Z`, `:ro` và cảnh báo relabel host.
- [Docker — Run security options](https://docs.docker.com/reference/cli/docker/container/run/) — `--security-opt`, `seccomp`, `apparmor` và no-new-privileges.
- [Linux kernel — Seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html) — filter mechanics, action priority và kernel behavior.
- [Linux manual — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — seccomp filter/strict mode, syscalls/actions.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — Linux capability model.
- [Linux manual — no_new_privs](https://docs.kernel.org/userspace-api/no_new_privs.html) — privilege escalation limits.
- [AppArmor Documentation](https://apparmor.net/) — profile language and administration.
- [AppArmor Kernel Documentation](https://docs.kernel.org/admin-guide/LSM/apparmor.html) — Linux LSM and policy.
- [SELinux Project](https://selinuxproject.org/) — type enforcement, policy components và architecture.
- [Red Hat — Using SELinux](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/index) — process/file labels, AVC investigation, policy management.
- [containers/common](https://github.com/containers/common) — container configuration/seccomp defaults trong Podman ecosystem.
- [Open Container Initiative Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI process seccomp/LSM-related config boundaries.

### 39.3. NIST và bối cảnh container security

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — threat model và defense in depth.
- [CISA — Container Security Resources](https://www.cisa.gov/resources-tools) — tham chiếu thực hành bảo mật bổ sung.
- [CNCF — Kubernetes Security](https://www.cncf.io/projects/kubernetes/) — ecosystem/container orchestration context (không phải policy specification).

### 39.4. Sơ đồ tư duy cuối bài

```mermaid
flowchart TD
    APP["Container process / compromised app"] --> HOST["Shared Linux kernel"]
    APP --> DAC["UID/GID + DAC"]
    APP --> CAPS["Drop caps + no-new-privileges"]
    APP --> SC["Seccomp: syscall number/args"]
    APP --> MAC["MAC: AppArmor profile hoặc SELinux labels"]
    APP --> MOUNT["Namespaces, cgroups, mounts"]
    SC --> SYS["Reduce syscall attack surface"]
    MAC --> OBJ["Constrain files, process interactions, labels"]
    DAC --> OBJ
    CAPS --> SYS
    MOUNT --> OBJ
    SYS --> TEST["Positive + negative tests"]
    OBJ --> TEST
    TEST --> NODE["Node-specific kernel/runtime validation"]
    NODE --> GATE["CI/admission + profile distribution"]
    GATE --> MON["Runtime telemetry, drift detection, incident response"]
```

### 39.5. Năm nguyên tắc quan trọng

**Một — Seccomp và MAC giải quyết hai lớp khác nhau.** Seccomp lọc syscalls/arguments tại kernel boundary; AppArmor/SELinux áp MAC đối với truy cập tài nguyên theo profile/path hoặc security labels/type. Không xây path-based access control thuần bằng seccomp.

**Hai — `RuntimeDefault` không phải một file rules cố định toàn thế giới.** Nó phụ thuộc runtime version, kernel, architecture và kubelet configuration. `Localhost` chỉ hiệu lực nếu profile tương ứng đã tồn tại và được loader/node runtime áp đúng.

**Ba — Chính sách phải được kiểm ở process và node.** YAML `seccompProfile: RuntimeDefault` hoặc `appArmorProfile: Localhost` là cấu hình yêu cầu; cần evidence `Seccomp` mode, AppArmor enforce profile/SELinux Enforcing context, filesystem labels và negative tests để tin policy thực được kernel áp.

**Bốn — Không vô hiệu hóa MAC/seccomp để sửa lỗi app mà chưa triage.** `EPERM`/`EACCES`/AVC/DENIED có thể là policy đang chặn hành động nguy hiểm hoặc là compatibility problem. Phải đối chiếu UID/GID, mount, capabilities, filter, LSM logs và workload behavior. Nếu cần exception, dùng scope hẹp/owner/TTL/rollback.

**Năm — Các lớp runtime không thay supply-chain controls.** Signed image, SBOM/CVE/VEX, non-root, least-privilege secrets, Pod Security, registry RBAC, network egress policy, runtime monitoring và incident response vẫn cần thiết. Tương tự, seccomp/SELinux/AppArmor không có nghĩa workload không còn code vulnerable.

**Kết luận:** **Bảo vệ Linux container không kết thúc ở việc thêm một field securityContext hoặc tải lên một file policy.** Với seccomp, cần chứng minh syscall filter được áp trên **process đúng**. Với AppArmor hoặc SELinux, cần chứng minh profile/labels thực sự **enforce quyền truy cập trên node đúng**. Một chiến lược bền vững trong DEVSECOPS_CONTAINER_SECURITY nối liền **threat model → least-privilege runtime configuration → validated profiles/labels → node distribution → positive/negative tests → admission → effective runtime verification → canary/monitoring → rollback/incident response**. Đó là cách giảm đáng kể phạm vi hành động sau khi container process bị khai thác mà không đánh đổi tính ổn định hoặc tạo cảm giác an toàn giả.












