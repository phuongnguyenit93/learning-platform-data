# Đánh đổi giữa cách ly, hiệu năng và tương thích

> **Chương:** Cách ly nâng cao  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Bảo mật container không dừng ở thiết kế image, SBOM, quét lỗ hổng, chữ ký hay registry. Khi chạy workload trên Docker/Kubernetes, kiến trúc sư còn phải quyết định **độ cách ly runtime nào là đủ cho threat model** mà vẫn đáp ứng latency, mật độ tài nguyên, I/O, nhu cầu syscall, công cụ vận hành và khả năng tương thích ứng dụng. Bài học tập trung vào cách đưa ra quyết định có bằng chứng, thay vì mặc định “sandbox mạnh nhất luôn tốt nhất”.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **isolation boundary**, threat model, trust domain và mức đảm bảo của container thông thường, user namespace/rootless, sandbox syscall, microVM, VM/cluster riêng.
2. Phân tích trade-off giữa **cách ly**, **hiệu năng** (startup, CPU, bộ nhớ, syscall, I/O, network, density) và **tương thích** (kernel features, device, CSI, eBPF, ptrace, GPU, architecture, runtime tools).
3. Giải thích vai trò của Linux namespaces/cgroups, capabilities, seccomp, AppArmor/SELinux, userns-remap và các runtime như **gVisor** và **Kata Containers** mà không mô tả chúng như biện pháp bảo đảm tuyệt đối.
4. Sử dụng Kubernetes `RuntimeClass` đúng nghĩa: ánh xạ tới CRI runtime handler đã được cài trên node, scheduling và Pod overhead; biết rằng tạo object RuntimeClass **không tự cài sandbox**.
5. Lập ma trận lựa chọn runtime cho front-end, CI chạy mã chưa tin cậy, xử lý dữ liệu nhạy cảm, GPU inference, node agents và multi-tenant workloads.
6. Đo và đối chiếu **positive/negative security tests, functional compatibility, p50/p95/p99, cold start, steady-state CPU/memory/I/O, chi phí và khả năng vận hành** bằng phương pháp lặp lại có kiểm soát.
7. Thực hành với Docker/Kubernetes sandbox, chứng minh giới hạn của kiểm tra cấu hình và handler không tồn tại, đồng thời tránh truy cập host resources/credentials thật.
8. Xây checklist và rollout plan có canary, rollback, monitoring và response khi sandbox không đáp ứng SLO hoặc bị nghi phá vỡ cách ly.

**Giới hạn an toàn:** Tất cả thao tác tạo/xóa cluster chỉ áp dụng cho `kind` do chính người học tạo. Các bài kiểm trên cluster có sẵn là **đọc-only** nếu chưa được platform team phê duyệt. Không bật `privileged`, mount Docker/containerd socket, hostPath chứa dữ liệu thật, cài runtime/kernel module hoặc sửa node production để thử. Bài không hướng dẫn khai thác lỗ hổng escape; đánh giá bảo mật dùng kiểm cấu hình và negative tests vô hại.

## 1. Cách ly nâng cao là quyết định thiết kế theo đối thủ

Container Linux thường chia sẻ kernel của node. Namespaces cô lập các không gian nhìn thấy như mount, PID, network, IPC và UTS; cgroups giới hạn/đo tài nguyên; capabilities, seccomp và Linux Security Modules (LSM) giới hạn đặc quyền và thao tác. Chúng mang lại isolation quan trọng nhưng **không biến container thành VM có kernel riêng**.

Khi một Pod bị chiếm qua RCE, attacker có thể tìm đường đến:

- API server qua ServiceAccount token bị lộ, hoặc cloud APIs qua node metadata/credentials.
- Dữ liệu cùng Pod hoặc volume được mount, dù runtime đã được sandbox.
- Node kernel, runtime, kubelet, CNI/CSI/host APIs nếu có lỗ hổng hoặc quyền dư thừa.
- Pod khác đồng trú hoặc cùng trust domain thông qua network/backend storage.

Giải pháp nâng cao có thể làm tăng khoảng cách giữa process của workload và host kernel, ví dụ **intercept/emulate system calls** hoặc **đưa guest workload vào kernel/VM riêng**. Tuy nhiên, node, control plane, scheduler, cloud IAM, storage và vận hành vẫn tạo những bề mặt dùng chung.

### 1.1. Threat model cần trả lời trước khi so sánh sản phẩm

| Câu hỏi | Ví dụ | Quyết định bị tác động |
| --- | --- | --- |
| **Đối thủ là ai?** | External attacker sau RCE; tenant chủ động chạy code lạ; insider; cluster-admin | Có cần tách kernel, node hay control plane? |
| **Tài sản bảo vệ?** | Secrets, signing key, PII, host kernel, workload cùng node | Cần hạn IAM, storage mounts, kernel attack surface thế nào? |
| **Điểm vào?** | Web upload, untrusted CI/PR, notebook, plugin, dependency | Runtime boundary được chọn theo mức chủ động của attacker |
| **Quyền hiện có?** | Non-root app, Pod with capabilities, hostPath, Kubernetes create pods | Runtime có bị bypass bởi quyền host/cloud quá rộng không? |
| **Rủi ro chấp nhận?** | Escape giữa tenant, mất dữ liệu, downtime, latency spike | Mức isolation và mức đầu tư phù hợp |
| **Yêu cầu vận hành?** | Scale-to-zero, GPU, I/O cao, trace/eBPF, debugging | Runtime nào tương thích, hỗ trợ và quan sát được? |

**Ví dụ:** Một backend xử lý dữ liệu nội bộ chỉ nhận input từ các API đã xác thực có threat model khác với một CI runner thực thi code từ pull request chưa được review. Mục tiêu không phải “đặt cả hai lên Kata mặc định” mà là thiết kế **nhiều tầng bảo vệ phù hợp rủi ro**.

### 1.2. Các ranh giới không được đánh đồng

~~~mermaid
flowchart TB
    TENANT["User / tenant / untrusted code"] --> APP["Process ứng dụng"]
    APP --> C["Container<br/>namespaces + cgroups + seccomp/LSM"]
    C -->|runtime thường| HK["Host Linux kernel"]
    C -->|gVisor theo cấu hình| S["Sandbox syscall interception<br/>user-space kernel components"]
    C -->|Kata theo cấu hình| V["Guest VM + guest kernel<br/>VMM / hypervisor boundary"]
    S --> HK
    V --> HK
    HK --> NODE["Node kubelet / CNI / CSI / cloud IAM"]
    NODE --> K8S["Kubernetes cluster / control plane"]
~~~

Sơ đồ **khái niệm**, không phải hình vẽ các đường syscall chính xác của mọi phiên bản gVisor/Kata. Cấu hình network, filesystem, VMM và sandbox có thể khác nhau. Ở mức cluster, Node IAM, storage và control plane vẫn phải được quản lý riêng.

## 2. Các lựa chọn runtime và mức chia sẻ kernel

### 2.1. OCI container dùng runtime Linux thông thường

Với Docker/containerd/CRI-O theo cấu hình thông dụng, container chạy bằng process trên **host kernel**. Ví dụ `runc` là OCI runtime phổ biến. Tạo Pod/container thường có đường khởi động trực tiếp và tích hợp tốt với nhiều loại filesystem, network, profiler và driver.

**Ưu điểm:** tương thích rộng với Linux apps; overhead runtime bổ sung tương đối thấp; tooling quen thuộc; mật độ Pod thường tốt.

**Giới hạn:** guest process vẫn gần host kernel hơn so với một guest VM độc lập; kernel vulnerabilities, host privileged settings, runtime socket hoặc hostPath làm tăng rủi ro. Không chỉ dựa vào namespace/cgroup để tách tenant đối kháng.

### 2.2. User namespaces và rootless container

**User namespaces** ánh xạ UID/GID bên trong namespace sang UID/GID khác ở host; UID 0 trong namespace không nhất thiết là host UID 0. **Rootless runtime** chạy daemon/runtime bằng user không có quyền root host trong cấu hình được hỗ trợ. Hai khái niệm có quan hệ nhưng **không đồng nghĩa**:

- Rootless có thể dùng user namespaces và các thành phần network/storage bổ trợ.
- `userns-remap` trên Docker daemon vẫn có thể có daemon host root, trong khi container UID được remap.
- Kubernetes Pod user namespaces (nếu phiên bản/runtime/cluster hỗ trợ) có cấu hình, yêu cầu và giới hạn riêng.
- Phải xác minh `uid_map`, mount ownership, subordinate UID/GID ranges, kernel, volume driver và toolchain.

**Lợi ích:** giảm tác động của nhiều trường hợp container UID 0 với host, hỗ trợ least privilege.

**Không đủ khi:** đối thủ khai thác lỗi kernel, runtime có quyền host, mounts có quyền vượt phạm vi hoặc cần boundary giữa tenant chủ động độc hại. User namespace **không tạo kernel riêng**.

### 2.3. gVisor: lớp intercept syscall

`gVisor` cung cấp sandbox runtime (ví dụ `runsc`) với lớp xử lý syscall/kernel interfaces trong user space để giảm phần trực tiếp của ứng dụng tới host kernel. Nó thường có thể tích hợp với Docker/containerd/Kubernetes nếu node được cài đặt và CRI runtime handler được cấu hình đúng.

**Điểm mạnh:** tăng cách ly với nhiều syscall/kernel interactions so với Linux containers mặc định; có thể phù hợp khi thực thi code ít tin cậy trong môi trường đã kiểm thử.

**Đánh đổi:** những syscall, filesystem behavior, network features, tracing/debugging hoặc I/O patterns có thể khác; overhead phụ thuộc workload, runtime implementation, platform và phiên bản. **Không** kết luận gVisor chậm hơn ở mọi phép đo hoặc tương thích với mọi app Linux.

### 2.4. Kata Containers / microVM: guest kernel tách biệt

`Kata Containers` kết hợp giao diện container/Kubernetes với guest sandbox thường chạy qua VM/hypervisor boundary và guest kernel; host không trực tiếp phục vụ toàn bộ syscall của ứng dụng như container runtime thường. Cách triển khai có thể dùng hypervisor và thiết kế VM khác nhau theo phiên bản/platform.

**Điểm mạnh:** ranh giới kernel/VM có thể phù hợp với đa tenant ít tin cậy hoặc yêu cầu isolation cao hơn khi chia sẻ node. Pod có thể được đóng gói trong sandbox/VM theo runtime config, nên cần xác minh granularity isolation của deployment.

**Đánh đổi:** boot/guest memory baseline, virtualization support, VMM lifecycle, networking/storage/virtio/CSI integration, monitoring, device passthrough và khả năng debug có thể phức tạp hơn. **Không** coi microVM là không thể escape hoặc không cần cập nhật guest kernel/VMM.

### 2.5. Full VM, node riêng, cluster/account riêng

Một VM độc lập thường có guest kernel và hypervisor boundary, cùng khả năng chọn OS/kernel theo máy. Khi yêu cầu tách admin/control plane/cloud identity, **cluster/account/project riêng** có thể giảm blast radius tốt hơn chỉ đổi RuntimeClass trong một cluster.

**Không nên đánh đồng:** node pool riêng vẫn có thể chung Kubernetes control plane, CSI, CNI, registry, IAM và platform admins; VM riêng có thể vẫn dùng chung cloud account/keys; cả hai cần identity, network, storage, audit và patching.

### 2.6. Confidential computing và TEE

Confidential Containers/TEE có thể hướng tới bảo vệ dữ liệu **đang xử lý** khỏi một số tầng hạ tầng theo threat model/attestation, nhưng không tự đảm bảo ứng dụng không có lỗ hổng, không leak secrets qua API hoặc không bị ảnh hưởng bởi cấu hình workload. Khả năng thiết bị, attestation, key release, trust chain và threat model khác rất lớn giữa providers.

Chỉ chọn công nghệ này khi cần bảo vệ dữ liệu khỏi actor/hạ tầng được xác định, có **attestation + key management + lifecycle** được đánh giá. Nó không phải thay thế chung cho Pod Security Admission hoặc runtime sandbox.

## 3. Bảng so sánh định tính: không có runtime “thắng mọi mặt”

| Mô hình | Bề mặt kernel chia sẻ với workload | Chi phí startup/nhớ | Tương thích & tooling | Khi phù hợp |
| --- | --- | --- | --- | --- |
| Linux container + hardening | Process dùng host kernel; seccomp/LSM hạn hành vi | Thường ít overhead bổ sung | Thường rất rộng | Workloads cùng trust domain đã harden |
| Userns/rootless | Vẫn host kernel; quyền identity host được remap/giảm | Thường vừa phải, phụ thuộc storage/network | Có thể vướng privileged ports, file owner, overlay/volume | Giảm quyền container build/runtime |
| gVisor-like sandbox | Nhiều syscall qua sandbox layer trước host | Phụ thuộc syscall/I/O và version | Cần smoke/compat tests, debugger/metrics khác | Code không tin cậy với tương thích đã xác nhận |
| Kata/microVM-like | Guest kernel + hypervisor boundary khi cấu hình đúng | Guest startup/nhớ và I/O có thể tăng | Phụ thuộc KVM/virtualization, guest/virtio, CSI, device | Multi-tenant untrusted jobs, cần kernel separation |
| VM riêng | Guest kernel riêng theo từng VM | Phụ thuộc image/VM startup, mật độ và autoscaling | Kernel/OS linh hoạt, quản lý phức tạp hơn | Isolation/OS khác biệt hoặc trust cao |
| Cluster/account riêng | Không nhất thiết đổi runtime, nhưng giảm chia sẻ control plane/IAM | Overhead vận hành cao hơn | Công cụ orchestration quen thuộc nhưng nhiều clusters | Trust domain/admin/compliance cần tách |

Đây là **so sánh xu hướng, không phải benchmark số học**. “Kata luôn chậm gấp X”, “gVisor luôn nhanh hơn microVM”, “microVM luôn an toàn hơn bất kỳ cấu hình khác” đều là khẳng định thiếu điều kiện. Kết quả thay đổi mạnh theo CPU architecture, kernel, storage, network, runtime release, workload profile và chính sách security.

### 3.1. Tách ba mục tiêu đánh giá

- **Isolation/security:** Đối thủ bị chặn ở boundary nào; runtime có host syscall/kernel exposure, identity/credential access và host mount gì?
- **Performance:** Có đáp ứng SLO p95/p99, startup SLO, throughput, CPU/memory/IO/density trong tải đúng không?
- **Compatibility/operations:** Workload có chạy đúng, observable/debuggable, nâng cấp được, có CSI/CNI/GPU/arch support và khả năng xử lý sự cố?

Thiết kế chỉ tối ưu một trục thường thất bại ở hai trục còn lại.

## 4. Đánh đổi về hiệu năng: đo workload thực thay vì đo tên runtime

### 4.1. Cold start và warm start

Startup có thể gồm các bước image pull, unpack, sandbox creation, guest boot, network provisioning, filesystem setup, app init và readiness. Vì vậy phải tách:

~~~text
Pod creation request
    → scheduler placement
    → image pull / image cache
    → runtime sandbox creation
    → container process start
    → app ready
    → first successful request
~~~

Nếu so một Pod mặc định đã có image cache với một Pod sandbox phải pull image mới, phép đo đó **không thể quy toàn bộ chênh lệch cho runtime**. Với autoscaling/scale-to-zero, **p95/p99 cold start** có thể quan trọng hơn thời gian chạy steady state.

### 4.2. CPU, memory và syscall-heavy workload

- **CPU-bound compute:** đo số request/job mỗi giây và CPU time; overhead có thể khác theo phần syscall vs user-space compute.
- **Syscall-heavy:** đo thao tác metadata, process creation, small file I/O, socket operations; lớp intercept/syscall emulation có thể tạo overhead khác đáng kể so với compute-bound.
- **Memory:** đo RSS/working set của app, guest kernel/VMM overhead, shared page cache, memory pressure và OOM; chú ý Pod overhead/scheduler accounting.
- **Density:** số Pod/tenant có thể chạy dưới p95 latency, memory, CPU và chính sách resource limits, không chỉ “Pod Running”.
- **Network:** đo TCP throughput, request latency, DNS/service discovery, connection churn, CNI path, overlay/encryption và egress controls.
- **Storage:** kiểm read/write bandwidth, fsync, small random I/O, volumes CSI/PVC, inode metadata, tmpfs, overlay filesystem, SELinux labels.

### 4.3. Kết luận cần điều kiện đo

Một kết quả có thể hợp lệ:

> “Trên node class X, kernel Y, containerd/runtime phiên bản Z, 8 replicas, image cache nóng, test 30 phút, phiên bản sandbox A có p95 response latency cao hơn baseline trong workload nhiều open/stat, nhưng đạt SLO 200 ms.”

Một kết luận không đủ bằng chứng:

> “Sandbox A chậm hơn Linux containers 20% trong mọi trường hợp.”

Đừng gắn số phần trăm benchmark của bài blog hoặc lab khác cho workload production nếu không lặp lại điều kiện và phương pháp.

## 5. Ma trận tương thích: không chỉ là ứng dụng “chạy được”

Một container start thành công không chứng minh nó hoạt động đúng trong môi trường sandbox. Cần kiểm **toàn bộ lifecycle**, kể cả khi scale, restart, debug, mount persistent data và nâng cấp kernel/runtime.

| Khả năng | Câu hỏi kiểm thử | Vì sao quan trọng |
| --- | --- | --- |
| Linux syscall/ABI | Những syscall, flags và kernel interfaces nào ứng dụng thực dùng? | Sandbox user-space kernel có thể hỗ trợ một tập semantics khác |
| Fork/exec/process | Có tạo nhiều process, signal, shared memory, IPC, `ptrace`? | CI/compilers/debuggers có profile đặc thù |
| Filesystem | Có `overlayfs`, mmap, symlink, lock, `inotify`, xattrs, sparse files? | Build systems và DB phụ thuộc semantics |
| Volume/CSI | PVC RWX/RWO, `fsGroup`, readOnly mounts, NFS/FUSE có được hỗ trợ? | I/O và quyền truy cập data cần đúng |
| Networking | TCP/UDP, DNS, IPv6, Service mesh, NetworkPolicy, hostNetwork, MTU? | Sandbox có đường network/stack riêng theo runtime |
| Kernel tools | eBPF, perf, `ptrace`, `strace`, procfs/sysfs có dùng được? | Tracing/monitoring có thể bị hạn |
| Devices | GPU/NVIDIA, VFIO, RDMA, USB, accelerators có được pass-through? | Workload AI/HPC có thể không tương thích |
| Image/OS | OCI image layers, architecture amd64/arm64, libc glibc/musl, rootfs? | Một guest kernel/sandbox có giới hạn riêng |
| SecurityContext | Seccomp, AppArmor, SELinux, privileged, capabilities, userns? | Các setting có ý nghĩa/hiệu lực khác theo sandbox |
| Identity | ServiceAccount token, cloud metadata, workload federation, attestation? | Runtime isolation không thay IAM |
| Observability | CPU/memory attribution, logs, audit, eBPF/EDR visibility? | Guest/VMM metrics có thể khác app container metrics |
| Lifecycle | Startup/shutdown, graceful termination, probes, upgrade, drain? | Một lỗi lifecycle làm hỏng rollout/HA |
| Operations | Core dumps, live debug, profiler, exec, snapshot, incident forensics? | SRE cần điều tra được khi incident |

### 5.1. Những workload cần smoke test đặc biệt

**Build/CI:** Container build bên trong sandbox, namespaces/mount, `fuse-overlayfs`, file xattrs, large cache, tar/unpack, compiler subprocess và artifact permissions. Không mount host Docker socket để khắc phục thiếu tính năng.

**Database và stateful service:** fsync/durability, page cache, file locking, CSI/NFS latency, recovery sau OOM/node loss, PVC attach/detach, permissions và backup. Kết quả throughput cao chưa đủ nếu semantics ghi bền không đúng.

**GPU/ML:** device passthrough, NVIDIA runtime/driver stack, `/dev` nodes, CUDA dependencies, host driver versions, memory accounting và device isolation; microVM có thể yêu cầu cơ chế passthrough/virtio đặc biệt hoặc chưa hỗ trợ ở platform hiện tại.

**Observability/security agents:** agent cần eBPF, perf, hostPID, hostPath, kernel probes hoặc socket; không được tự cấp chúng trong app pool. Thường nên chạy node agent tách quyền có admission exemption được kiểm duyệt, không cố sandbox hóa rồi bỏ bảo vệ để agent hoạt động.

**Service mesh:** sidecar injection, iptables/eBPF/CNI hooks, mTLS, DNS, liveness/readiness và network loopback. Cần đo latency end-to-end vì mỗi request có thể qua proxy và runtime network path.

### 5.2. Mismatch giữa kernel ABI và “Linux compatibility”

Một ứng dụng được build cho Linux không chắc hoạt động giống nhau ở mọi runtime. Kernel ABI gồm chi tiết semantics của syscall, procfs, socket options và file behaviors; các sandbox cố gắng tương thích nhưng không nhất thiết mô phỏng mọi tính năng hoặc extension. Ghi rõ:

1. API/syscall nào cần và có workaround ít đặc quyền không.
2. Chức năng nào phải chạy trên host kernel/VM đặc thù.
3. Thay đổi đó có được bảo đảm sau upgrade không.
4. Nếu phải bật privileged/hostPath để sửa incompatibility, liệu quyết định **sandbox** có còn đạt threat model không.

### 5.3. “Không tương thích” có thể là kết quả đúng

Không hạ seccomp, disable AppArmor, thêm `CAP_SYS_ADMIN` hoặc mount runtime socket chỉ để một benchmark PASS. Nếu workaround phá lớp bảo vệ dự kiến, lựa chọn hợp lệ là **đổi công cụ, tách workload, dùng một runtime khác hoặc chọn node/cluster riêng**, sau đó cập nhật quyết định bảo mật.

## 6. Kubernetes RuntimeClass: chọn runtime đúng cách

`RuntimeClass` là tài nguyên Kubernetes **cluster-scoped**. Pod có thể đặt `spec.runtimeClassName` để chọn handler CRI tương ứng với runtime được cấu hình trên các node hỗ trợ.

~~~mermaid
flowchart LR
    P["Pod: runtimeClassName"] --> RC["RuntimeClass object"]
    RC --> H["handler: CRI runtime handler"]
    H --> N{"Node có handler được cài?"}
    N -->|Có và compatible| S["Create sandbox / start Pod"]
    N -->|Không| E["Sandbox creation fails<br/>Pod không Ready"]
    RC --> SCH["scheduling nodeSelector<br/>+ tolerations"]
    SCH --> N
~~~

**Điểm cần nhớ:**

- `RuntimeClass` chỉ **tham chiếu** handler; tạo RuntimeClass **không** cài gVisor, Kata, KVM hay sửa containerd/CRI-O.
- `metadata.name` là tên Pod sử dụng; `handler` phải khớp tên runtime handler đã cấu hình trong CRI trên node.
- `scheduling.nodeSelector` và `scheduling.tolerations` giúp chọn các node đã chuẩn bị đúng; không xác thực độc lập mức bảo đảm của node.
- `overhead.podFixed` cho phép khai tài nguyên overhead ước tính cho lớp sandbox để scheduler/resource accounting xem xét theo cơ chế Kubernetes hỗ trợ. **Giá trị phải được đo theo runtime/node class thực**, không dùng số ví dụ như benchmark thật.
- Một Pod không khai `runtimeClassName` dùng handler mặc định theo cấu hình cluster; đừng mặc định “vắng runtimeClassName” đồng nghĩa sandbox mạnh.

### 6.1. Mẫu cấu hình production mang tính minh họa

~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed-isolation
handler: kata-qemu
overhead:
  podFixed:
    cpu: "100m"
    memory: "128Mi"
scheduling:
  nodeSelector:
    isolation.example.com/runtime-handler: kata-qemu
  tolerations:
    - key: isolation
      operator: Equal
      value: kata
      effect: NoSchedule
~~~

**Không apply mẫu này lên cluster thật.** `kata-qemu` là **tên handler minh họa**, chỉ có tác dụng nếu CRI thực sự cấu hình đúng handler đó. Label và taint `isolation.example.com/...` là tùy tổ chức, chưa được bảo vệ tự động. `100m/128Mi` chỉ là **placeholder định lượng cho học cú pháp**, phải thay bằng số liệu đo được; không áp mặc định.

Pod sử dụng RuntimeClass:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example-sandboxed-worker
  namespace: approved-sandbox
spec:
  runtimeClassName: sandboxed-isolation
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 128Mi
~~~

**Không phải lệnh triển khai hoàn chỉnh:** namespace phải tồn tại; handler/node phải được cài/sẵn sàng; image tag phải pin digest theo chính sách sản xuất; tính Pod overhead, resource requests, quota và admission có thể khác theo cấu hình. `RuntimeClass` không tự quyết định trust tier cho mỗi tenant; cần **admission governance**.

### 6.2. Tại sao RuntimeClass không phải authorization policy?

Nếu mọi actor có quyền tạo Pod có thể chọn `runtimeClassName` tùy ý, một người dùng có thể tránh sandbox nếu lớp mặc định là `runc`, hoặc yêu cầu runtime không được duyệt. Kubernetes không mặc nhiên biết business trust tier từ tên Pod/namespace; cần admission cho phép/cấm lựa chọn theo namespace, workload identity, image provenance và taint/node pool policy.

Ví dụ logic chính sách, **không phải CEL có thể apply ngay**:

~~~text
IF workload.classification == "untrusted":
  REQUIRE spec.runtimeClassName in approvedSandboxRuntimeClasses
  REQUIRE node pool meets sandbox provenance and patch requirements
  DENY privileged, hostPID, hostIPC, hostNetwork, hostPath, device/socket mounts
  DENY unapproved changes to runtimeClassName or scheduler selection
ELSE:
  APPLY namespace/container hardening baseline

REQUIRE runtime class and handler availability before rollout
REQUIRE negative test for forbidden runtimeClassName omission
AUDIT runtimeClass/node/CRI changes
~~~

### 6.3. Node scheduling và pool trust là hai lớp khác nhau

RuntimeClass scheduling giúp Pod chọn node có label/taint phù hợp, nhưng:

- Node labels thông thường có thể bị sửa bởi một actor đủ quyền; với label trust cần kiểm Node authorizer/NodeRestriction và nguồn cấp label được bảo vệ.
- `nodeSelector`, hard nodeAffinity và tolerations có **vai trò khác nhau**: selector buộc vị trí; toleration chỉ cho phép vượt taint.
- Chọn đúng node không chứng minh guest/VMM binary đã được verify, kernel patch hoặc attestation thành công.
- Nếu RuntimeClass đang chọn sandbox chỉ có ở vài node, autoscaler phải provision node **cùng handler và mức bảo đảm**.
- Nếu thiếu node đúng cấu hình, workload nhạy cảm nên **Pending/fail closed** thay vì tự chuyển sang handler mặc định thấp hơn.

## 7. Isolation không thay Kubernetes và cloud controls

Sandbox runtime vẫn nhận dữ liệu và credential qua các API/volumes được platform cấp:

| Lớp còn phải kiểm | Vì sao sandbox chưa đủ? |
| --- | --- |
| ServiceAccount/RBAC | Một Pod bị RCE vẫn có thể dùng token hợp lệ gọi API mà RBAC cho phép |
| Cloud workload identity | App vẫn có thể assume role và gọi KMS/storage theo policy của nó |
| Node cloud IAM/metadata | Metadata endpoint hoặc node creds có thể tạo đường leo thang nếu chưa cô lập |
| Secret/CSI volumes | Dữ liệu đã mount hợp lệ có thể bị đọc và gửi ra ngoài |
| NetworkPolicy | Sandbox không thay yêu cầu egress/ingress, DNS và mTLS/app authorization |
| Image signing/SBOM | Sandbox không chứng minh image không bị thay, không có lỗ hổng hoặc nguồn build đáng tin |
| Pod Security Admission | Privileged/host access không nên bật tùy ý dù runtime có sandbox |
| Node/kernel/VMM patching | Host, guest kernel, VMM, CRI, CNI/CSI đều có lifecycle CVE |
| Audit/incident response | Runtime isolation không tự lưu bằng chứng ở API/cloud/host đầy đủ |

### 7.1. Không nhầm image isolation với runtime isolation

Container image là tập filesystem/configuration được phân phối; VM image/guest kernel và sandbox runtime là các thành phần **khác** cần provenance và patch policy. Kiểm chữ ký OCI image không tự xác minh VMM binary, guest kernel hoặc node OS. Một workload trong microVM có thể vẫn chạy image độc hại *bên trong* microVM.

### 7.2. Không nhầm tenant isolation với dữ liệu authorization

Ngay cả khi hai tenants chạy trên các microVM riêng, họ vẫn có thể cùng truy cập một bucket, PVC, database hoặc IAM role do cấu hình sai. Ranh giới compute không thay thế data ownership và authorization. Ngược lại, dữ liệu có quyền tách biệt chưa bảo đảm shared kernel không thể bị tấn công.

### 7.3. Sidecar và container cùng Pod cần xem theo granularity

Ở một số triển khai sandbox, nhiều container của **cùng Pod** nằm trong **cùng sandbox/VM** để hỗ trợ Pod-level network/storage. Vì vậy không được coi mỗi container trong cùng Pod luôn có guest kernel riêng. Với tenants đối kháng, tránh đặt các workload không tin nhau trong cùng Pod hoặc chia sẻ credential/volume không cần thiết.

## 8. Quy tắc chọn mức cách ly theo lớp workload

| Loại workload | Rủi ro chính | Phương án khởi đầu | Khi nào nâng lớp cách ly |
| --- | --- | --- | --- |
| Frontend/API thông thường | RCE từ Internet, API tokens | Linux container hardened, PSA Restricted, egress control | Có tenant code, public plugin thực thi code, secrets đặc biệt |
| Batch data job nội bộ | Data access, CSI/storage credentials | Hardened container + identity riêng | Dữ liệu nhiều tenant, code lạ hoặc phạm vi ảnh hưởng không chấp nhận |
| CI chạy pull request chưa review | Arbitrary code, build cache/registry, metadata access | Dedicated untrusted pool; sandbox runtime đã test | Cần microVM/cluster riêng nếu tenant chủ động đối kháng |
| User-uploaded code/notebook | Adversarial execution, resource abuse | Sandbox/microVM + quotas, IAM tối thiểu, network deny | Tenant không tin nhau và yêu cầu host kernel separation cao |
| Signing/release service | Ký artifact độc hại, mất key | Tách identity/KMS/node/cluster theo threat model | Admin/control plane cùng trust domain không được chấp nhận |
| GPU inference/training | Device access, driver/host interaction, dữ liệu mô hình | Runtime/node class đã kiểm GPU support, dedicated pool khi cần | Sandbox hỗ trợ device/latency và threat model yêu cầu |
| Observability/CNI/CSI agent | Quyền host/kernel/daemon | Node agent chuyên dụng với exception hẹp | Không cố ép app sandbox rồi mở rộng privileged để workaround |
| Multi-tenant SaaS workloads | Lateral movement, shared kernel | Tách node/pool, sandbox và identities theo tenant | Cluster/account riêng nếu đối thủ hoặc yêu cầu compliance mạnh |

**Thứ tự quyết định thực tế:**

1. Bảo đảm baseline trước: signed/pinned images, non-root, drop capabilities, no hostPath, seccomp, PSA, NetworkPolicy, IAM.
2. Phân loại đối thủ và dữ liệu; chọn ranh giới cần tăng: process→kernel, tenant→node, node→cluster, admin→account.
3. Loại runtime không đáp ứng tính năng bắt buộc (GPU, kernel ABI, CSI, observability) hoặc SLO hard constraint.
4. Đo overhead với workload đại diện và negative security/compatibility tests.
5. Chỉ rollout runtime có owner, upgrade/rollback path, admission restrictions và monitoring.

## 9. Phương pháp benchmark: so sánh công bằng và tái lập được

### 9.1. Cố định điều kiện và tách biến độc lập

Khi so container runtime mặc định với sandbox:

| Nhóm điều kiện | Cần giữ giống nhau hoặc ghi rõ |
| --- | --- |
| Host | Node instance type, CPU architecture, NUMA, kernel version, CPU governor, cgroup v2, patch state |
| Container image | **Cùng image digest**, dependency, application config, startup command |
| Resource policy | Cùng CPU/memory requests/limits, QoS class, number of replicas, quotas |
| Node contention | Số tenants, pod density, background jobs, CPU throttling, memory pressure |
| Network | Cùng CNI, encryption, MTU, DNS, Service, load balancer, ingress path |
| Storage | Cùng CSI/StorageClass, volume mode, cache state, I/O pattern và dataset |
| Traffic | Cùng request mix, payload sizes, concurrency, warmup và test duration |
| Runtime | Handler, gVisor/Kata/VMM versions, guest kernel, seccomp/LSM, userns features |
| Monitoring | Metrics nguồn app và host/VMM, sampling, timestamp sync |

Thay đồng thời instance type, image, CNI và runtime thì không thể gán chênh lệch p95 cho runtime. Với node pool khác loại phần cứng, dùng **matched hardware pools** hoặc ghi rõ đây là phép so “toàn bộ platform option”, không phải isolate runtime overhead.

### 9.2. Tách các chỉ số để không tối ưu sai

| Chỉ số | Cách đo | Quyết định tác động |
| --- | --- | --- |
| Time-to-Ready, first successful request | Pod create tới readiness và request thật | Autoscaling, scale-to-zero |
| Cold sandbox startup với image cache nóng | Runtime create/start nhiều lần, image đã pull | Runtime overhead không gồm image pull |
| Image cold pull | Pull duration và checksum/cache state | Registry, image size; **không** phải riêng runtime |
| p50/p95/p99 request latency | Load generator, cùng concurrency, warmup và duration | User-visible SLO và tail latency |
| Throughput dưới latency SLO | Request/giây khi p95 đạt mục tiêu | Capacity planning |
| CPU throttling, memory/guest overhead | App + guest/VMM/host metrics, throttled periods, OOM | Resource requests, cost/density |
| Block I/O + fsync | Dataset thật, metadata, sequential/random, sync | Data-intensive workloads |
| Network loss/jitter | CNI overlay, DNS, egress/mTLS, request failures | Reliability |
| Compatibility pass rate | Tổng smoke/integration tests pass / tests có ý nghĩa | Khả năng deploy/rollback |
| Security negative tests | Privilege/mount/network violations bị chặn đúng lý do | Trust boundary và least privilege |

**Không chỉ đo giá trị trung bình.** Một sandbox có startup trung bình tốt nhưng p99 kém có thể thất bại với latency SLO; ngược lại overhead memory cao hơn nhưng chấp nhận được với untrusted batch job nếu đổi lại giảm rủi ro cross-tenant.

### 9.3. Thực hiện thử nghiệm có chứng cứ

1. Chốt threat model và SLO/compatibility gates **trước** khi chạy benchmark.
2. Cố định image digest, node class, runtime versions và cấu hình bảo mật.
3. Chạy warmup rồi nhiều lần đo; kiểm outliers, CPU pressure, caching và thời điểm noisy neighbor.
4. Đo cold start riêng với warm-image và cold-image scenarios; ghi rõ trường hợp.
5. Dùng workload thật hoặc synthetic test phản ánh syscall/I/O/network mix đã đo từ hệ thống.
6. Dùng **positive functional tests** và **negative security tests**; không so runtime chỉ qua benchmark CPU.
7. Tính median/p95/p99 và biên dao động; không đưa vào production số liệu mà node guest/VMM memory chưa được hạch toán.
8. Thử failover, upgrade, debug và rollback; trình bày giới hạn và quyết định go/no-go.

## 10. Lab A — Docker sandbox: đo baseline an toàn và nhận diện giới hạn benchmark

**Mục tiêu:** Chạy một Linux container hardened, quan sát process identity, seccomp/capability/no-new-privileges và đo **thời gian tạo container mới với image đã cache** trên máy lab. Nếu Docker daemon đã có sandbox runtime được cấu hình sẵn và được phép dùng, có thể dùng cùng script để so sánh. **Không cài runtime và không mount host path** trong bài.

**Điều kiện:** Bash/GNU coreutils trên Linux hoặc WSL, Docker CLI nối tới **daemon local/lab được phê duyệt**, quyền pull image `busybox:1.36`, và quyền tạo container không privileged. Kiểm `docker context show` để không vô tình chạy trên remote production daemon.

### Bước 1. Preflight chỉ đọc

~~~bash
docker context show
docker version

# Hiển thị runtime đã được daemon cung cấp; không cài thêm.
docker info --format 'Runtimes={{json .Runtimes}}'
docker info --format 'SecurityOptions={{json .SecurityOptions}}'

# Chỉ dùng daemon được bạn sở hữu hoặc đã được cho phép.
docker pull busybox:1.36
~~~

**Không** dựa vào tên runtime `runsc` hoặc `kata` có trong danh sách để kết luận sandbox được triển khai an toàn. Cần kiểm phiên bản, node provisioning, runtime binary, CRI/containerd (nếu dùng Kubernetes), guest/VMM và policy attestation theo hệ thống thực.

### Bước 2. Chạy container ít quyền với positive/negative tests

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1770,uid=10001,gid=10001,size=16m \
  busybox:1.36 sh -ec '
    echo "UID/GID:"
    id
    test "$(id -u)" = "10001"
    echo "Kernel process flags:"
    grep -E "^(Uid|Gid|CapEff|NoNewPrivs|Seccomp):" /proc/self/status
    echo "Allowed scratch write:"
    printf "ok\n" > /tmp/allowed.txt
    test -s /tmp/allowed.txt
    echo "Denied root filesystem write:"
    if touch /etc/forbidden-write 2>/dev/null; then
      echo "FAIL: unexpected rootfs write" >&2
      exit 1
    fi
    echo "PASS: non-root, scratch RW, rootfs RO"
  '
~~~

**Kỳ vọng:** UID là 10001, `CapEff` không cấp thêm capabilities, `NoNewPrivs` bật, `Seccomp` phản ánh chính sách runtime đang dùng; ghi vào `/tmp` thành công và ghi `/etc` bị từ chối. **Không** diễn giải chỉ một cờ `Seccomp: 2` thành bằng chứng không thể escape; nó cho biết chế độ seccomp của process, không chứng minh toàn bộ policy/kernel sạch lỗi.

Nếu `docker run` fail vì daemon, cgroups, image pull, tmpfs permission hoặc runtime không tương thích, phân biệt lỗi đó với negative test chặn quyền. Không bật privileged để làm bài pass.

### Bước 3. Đo startup với image cache nóng (không đo image pull)

~~~bash
set -euo pipefail

ITERATIONS=20
OUT_DIR="$(mktemp -d /tmp/isolation-bench.XXXXXX)"
CSV="$OUT_DIR/startup-ms.csv"
printf 'runtime,iteration,milliseconds\n' > "$CSV"

for i in $(seq 1 "$ITERATIONS"); do
  start_ns="$(date +%s%N)"
  docker run --rm \
    --network none \
    --read-only \
    --user 10001:10001 \
    --cap-drop ALL \
    --security-opt no-new-privileges=true \
    busybox:1.36 true >/dev/null
  end_ns="$(date +%s%N)"
  elapsed_ms=$(( (end_ns - start_ns) / 1000000 ))
  printf 'default,%s,%s\n' "$i" "$elapsed_ms" >> "$CSV"
done

printf 'Results saved under %s\n' "$OUT_DIR"
cat "$CSV"
~~~

**Diễn giải chính xác:** Đây là đo thời gian **Docker CLI roundtrip + container create/start/exit/cleanup** với image đã pull trên cùng daemon. Nó **không phải** Kubernetes Pod Time-to-Ready, không tách phần CLI/daemon, không phản ánh CPU/IO steady-state và có sai số khi host tải cao.

Chạy script nhiều lần, tách warmup, kiểm outliers. Không mặc định `date +%s%N` có sẵn trên macOS BSD userland; dùng Bash trên Linux/WSL hoặc một timer monotonic tương đương nếu cần.

### Bước 4. Tùy chọn: so với sandbox runtime đã được cấu hình sẵn

Chỉ khi Docker daemon **đã** có runtime sandbox được người quản trị xác nhận và cho phép sử dụng, tự đặt `APPROVED_RUNTIME` bằng đúng tên runtime đó (ví dụ tên trong `docker info`); **không đoán** mọi máy đều có `runsc`.

~~~bash
# Để rỗng sẽ SKIP thay vì tự cài runtime.
APPROVED_RUNTIME=""

if [ -n "$APPROVED_RUNTIME" ]; then
  for i in $(seq 1 "$ITERATIONS"); do
    start_ns="$(date +%s%N)"
    docker run --rm \
      --runtime "$APPROVED_RUNTIME" \
      --network none \
      --read-only \
      --user 10001:10001 \
      --cap-drop ALL \
      --security-opt no-new-privileges=true \
      busybox:1.36 true >/dev/null
    end_ns="$(date +%s%N)"
    elapsed_ms=$(( (end_ns - start_ns) / 1000000 ))
    printf 'candidate,%s,%s\n' "$i" "$elapsed_ms" >> "$CSV"
  done
else
  echo "SKIP: no approved sandbox runtime on this daemon"
fi
~~~

**Quan trọng:** Đây chỉ là phép đo **startup**. Nếu runtime thêm VMM/guest memory, chỉ số Docker CLI thời gian và `docker stats` có thể **không** hạch toán đầy đủ tài nguyên host/guest. Để đo chi phí thực, cần host metrics, VMM metrics và tải đại diện được platform phê duyệt.

### Bước 5. Tổng hợp percentiles theo dữ liệu thực

~~~bash
# Chạy cùng shell nơi CSV và OUT_DIR đã được tạo.
for label in default candidate; do
  awk -F, -v label="$label" 'NR>1 && $1==label {print $3}' "$CSV" |
    sort -n |
    awk -v label="$label" '
      {a[NR]=$1}
      END {
        n=NR
        if (n==0) {
          print label ": SKIPPED (no samples)"
          exit
        }
        p50=int((n*0.50)+0.999999)
        p95=int((n*0.95)+0.999999)
        p99=int((n*0.99)+0.999999)
        printf "%s samples=%d p50=%sms p95=%sms p99=%sms\n",
          label,n,a[p50],a[p95],a[p99]
      }'
done
~~~

Đây là nearest-rank percentiles trên một mẫu nhỏ 20 lần; `p99` với 20 mẫu gần như phản ánh cực đại, **chưa đủ** để kết luận SLO tail latency ở production. Ghi rõ sample size, host load, warm image, engine/runtime version và outliers.

### Bước 6. Dọn dữ liệu lab đúng phạm vi

Không có container chạy dai dẳng do dùng `--rm`. Kết quả nằm trong thư mục tạm `OUT_DIR`; sau khi lưu bản số liệu không nhạy cảm cần thiết, có thể xóa **chính đường dẫn do `mktemp` tạo**. Không dùng `docker system prune`, không xóa images/volumes khác và không sửa cấu hình Docker daemon.

## 11. Lab B — kind: chứng minh RuntimeClass không tự cài sandbox handler

**Mục tiêu:** Tạo một cluster `kind` cục bộ, thử một Pod Linux mặc định (positive case) và một Pod có `RuntimeClass` trỏ tới **handler cố ý không tồn tại** (negative case). Quan sát sự khác nhau giữa **API object được chấp nhận** và **kubelet/CRI thực sự tạo được sandbox**.

**Quan trọng:** Lab này **không cài gVisor/Kata** và không đo hiệu năng của sandbox. Nó chỉ chứng minh điều kiện **runtime handler phải được provisioned thực** trên node. Không đổi CRI handler hoặc install KVM/guest kernel trên máy thật trong bài.

**Điều kiện:** Docker/container engine hỗ trợ `kind`, `kubectl`, `kind`, Bash/WSL/Linux/macOS và quyền tải Kubernetes node image/BusyBox image. Máy cần đủ RAM/CPU cho một control-plane node. Các lệnh Kubernetes dùng `--context` tường minh.

### Bước 1. Preflight và tạo cluster duy nhất

~~~bash
set -euo pipefail
LAB_NAME="runtime-isolation-lab"
CTX="kind-$LAB_NAME"

if kind get clusters | grep -Fxq "$LAB_NAME"; then
  echo "STOP: cluster name already exists; choose another name" >&2
  exit 1
fi

kind create cluster --name "$LAB_NAME"
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" get runtimeclass
~~~

**Kỳ vọng:** Một Node Ready trong `kind-runtime-isolation-lab`. Đọc danh sách RuntimeClass để hiểu trạng thái, nhưng không suy rằng một RuntimeClass có tên `gvisor`/`kata` là bằng chứng handler đó đã cài đúng trong mọi node.

Nếu `kubectl get nodes` không thể dùng context vừa tạo, **dừng** thay vì bỏ `--context` hoặc chạy lệnh ở cluster khác. `kind create cluster` có thể thay `current-context`; mục đích mọi lệnh sau phải chỉ rõ context.

### Bước 2. Tạo namespace lab và policy Restricted

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: runtime-lab
  labels:
    owner: runtime-isolation-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace runtime-lab --show-labels
~~~

PSA Restricted cho lab giảm rủi ro khi tạo Pod, dù bản thân RuntimeClass chưa làm được điều đó. Không đổi `enforce` thành `privileged` để chữa bất kỳ lỗi startup nào.

### Bước 3. Khai RuntimeClass trỏ tới handler **không được cài**

~~~bash
cat > missing-handler-runtimeclass.yaml <<'YAML'
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: lab-handler-not-installed
handler: lab-handler-not-installed
YAML

kubectl --context "$CTX" apply --dry-run=server \
  -f missing-handler-runtimeclass.yaml
kubectl --context "$CTX" apply -f missing-handler-runtimeclass.yaml
kubectl --context "$CTX" get runtimeclass lab-handler-not-installed -o yaml
~~~

**Quan sát:** API server có thể chấp nhận object `RuntimeClass` hợp schema. Nó **không** tải binary sandbox, không sửa containerd config và không cung cấp guest kernel. Kubelet/CRI sẽ quyết định handler có khả dụng khi tạo Pod sandbox.

### Bước 4. Tạo hai Pod có cấu hình bảo mật như nhau

~~~bash
cat > pods.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: baseline
  namespace: runtime-lab
  labels:
    experiment: runtime-handler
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
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: missing-handler
  namespace: runtime-lab
  labels:
    experiment: runtime-handler
spec:
  runtimeClassName: lab-handler-not-installed
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply --dry-run=server -f pods.yaml
kubectl --context "$CTX" apply -f pods.yaml
kubectl --context "$CTX" -n runtime-lab wait \
  --for=condition=Ready pod/baseline --timeout=180s
~~~

**Kỳ vọng:** Pod `baseline` được tạo bằng handler mặc định và Ready nếu image/network/node bình thường. Pod `missing-handler` được API server nhận nhưng **không Ready** vì CRI không có runtime handler tương ứng. Trạng thái Pod có thể là Pending/ContainerCreating tùy giai đoạn; kết luận phải dựa trên Events.

### Bước 5. Negative check: đúng lỗi handler, không phải lỗi image

~~~bash
CTX="kind-runtime-isolation-lab"

kubectl --context "$CTX" -n runtime-lab get pods -o wide

# Lệnh này CỐ Ý có thể hết thời gian; không dùng exit code đơn lẻ
# làm bằng chứng security PASS.
if kubectl --context "$CTX" -n runtime-lab wait \
  --for=condition=Ready pod/missing-handler --timeout=20s; then
  echo "UNEXPECTED: missing-handler Pod became Ready" >&2
  echo "Inspect CRI handler configuration; do not assume isolation." >&2
else
  echo "Pod not Ready; inspect Events for the actual reason"
fi

kubectl --context "$CTX" -n runtime-lab describe pod missing-handler
kubectl --context "$CTX" -n runtime-lab get events \
  --sort-by=.lastTimestamp
~~~

**Điều kiện được phép kết luận:** Pod `baseline` Ready và trong Events của `missing-handler` có lỗi **failed to create pod sandbox / unknown runtime handler / no configured runtime for handler** hoặc thông điệp tương đương theo containerd/CRI phiên bản. Nếu lỗi là `ImagePullBackOff`, thiếu resource, PodSecurity hoặc network, thì **lab chưa chứng minh handler missing**.

**Ý nghĩa bảo mật:** Admission nhận `RuntimeClass` không bảo đảm sandbox được thực thi. Với workload untrusted, thiếu handler nên **fail closed**, không tự bỏ `runtimeClassName` để “chạy tạm” trên handler mặc định.

### Bước 6. Phân biệt lỗi scheduler với lỗi runtime

Thử nghiệm tùy chọn sau chỉ trên kind: Một Pod yêu cầu label node không tồn tại sẽ chưa được **scheduler** gán node, khác với Pod `missing-handler` đã được scheduler gán node nhưng sandbox creation fail.

~~~bash
cat > unschedulable.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: no-matching-node
  namespace: runtime-lab
spec:
  nodeSelector:
    isolation.example.com/node-class: unavailable-in-this-lab
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply --dry-run=server -f unschedulable.yaml
kubectl --context "$CTX" apply -f unschedulable.yaml
kubectl --context "$CTX" -n runtime-lab get pods -o wide
kubectl --context "$CTX" -n runtime-lab describe pod no-matching-node
~~~

**Kỳ vọng:** `no-matching-node` có `spec.nodeName` rỗng và Events kiểu `FailedScheduling` (không có node match), khác `missing-handler` thường đã được bind node nhưng CRI fail. Không gỡ selector trên Pod nhạy cảm chỉ để có Running.

### Bước 7. Dọn riêng cluster lab

~~~bash
# Chỉ xóa cluster kind mà chính Bước 1 đã tạo.
kind delete cluster --name runtime-isolation-lab
~~~

Không dùng `kubectl delete runtimeclasses --all` hoặc `kubectl delete nodes` để dọn, vì đó là thao tác cluster-scoped nguy hiểm ngoài phạm vi bài. Việc xóa cluster kind local sẽ xóa tất cả tài nguyên lab trong cluster đó.

### 11.1. Kết luận sau lab

| Quan sát | Nó xác minh điều gì? | Nó **không** chứng minh điều gì? |
| --- | --- | --- |
| Pod baseline Ready | CRI default handler và PodSpec cơ bản hoạt động trên kind | Sandbox đặc biệt có mặt hoặc an toàn |
| RuntimeClass tạo được | Object hợp API schema | Handler binary/VMM/kernel/CRI config thực đã được cài |
| Pod handler thiếu bị lỗi | Kubelet/CRI không tạo được sandbox với handler yêu cầu | Tính năng của gVisor/Kata hoặc performance của chúng |
| Pod selector không match Pending | Scheduler hard node selector được áp dụng | CRI đã kiểm runtime handler/guest isolation |

## 12. Lab C — kiểm toán RuntimeClass và placement bằng lệnh chỉ đọc

**Mục tiêu:** Tìm ra workload nào đang yêu cầu sandbox, runtime handlers nào được khai báo và liệu Pod có được gán node đúng hay không — **không** khởi tạo runtime mới, không đụng node OS hay đọc token.

**Điều kiện:** `kubectl` có quyền read-only đối với RuntimeClass và các Pod trong namespace/cluster được phép, `jq` nếu muốn bảng JSON. Trên production chỉ dùng các lệnh này sau khi xác nhận context và phạm vi. Không xin cluster-admin chỉ để lập inventory.

### Bước 1. Xác nhận bối cảnh và quyền

~~~bash
kubectl config current-context
kubectl auth can-i list runtimeclasses.node.k8s.io
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i list nodes
~~~

Nếu quyền `list pods --all-namespaces` là `no`, thu hẹp phạm vi sang namespace được phê duyệt:

~~~bash
NS="APPROVED_NAMESPACE"
kubectl auth can-i list pods -n "$NS"
kubectl get pods -n "$NS" -o wide
~~~

Ghi rõ trong báo cáo rằng bạn chỉ có coverage một namespace, không suy kết quả về toàn cluster.

### Bước 2. Liệt kê các RuntimeClass đã đăng ký

~~~bash
kubectl get runtimeclasses

# Nếu có quyền read-only cluster-scope:
kubectl get runtimeclasses -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      .handler,
      ((.overhead.podFixed // {}) | tostring),
      ((.scheduling.nodeSelector // {}) | tostring),
      ([.scheduling.tolerations[]? |
        (.key // "-") + ":" + (.effect // "-")] | join(","))
    ] | @tsv
  '
~~~

**Diễn giải:** RuntimeClass object cho biết tên, handler, overhead và scheduling constraints **được khai báo**. Nó **không** xác minh binary runtime tồn tại trên node, kernel/guest/VMM phiên bản nào đang chạy hoặc runtime đã được kiểm security. Đó là bước inventory chứ không phải attestation.

### Bước 3. Lập bảng Pod → RuntimeClass → Node

~~~bash
kubectl get pods -A -o json |
  jq -r '
    .items[] |
    [
      .metadata.namespace,
      .metadata.name,
      (.spec.runtimeClassName // "<default>"),
      (.spec.nodeName // "UNSCHEDULED"),
      (.status.phase // "-"),
      (.spec.serviceAccountName // "default")
    ] | @tsv
  '
~~~

Nếu chỉ có namespace-level rights:

~~~bash
NS="APPROVED_NAMESPACE"
kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] |
    [
      .metadata.namespace,
      .metadata.name,
      (.spec.runtimeClassName // "<default>"),
      (.spec.nodeName // "UNSCHEDULED"),
      (.status.phase // "-")
    ] | @tsv
  '
~~~

**Kiểm:** Pod được phân loại untrusted có `runtimeClassName` phù hợp bắt buộc hay không? Tên handler có được platform xác minh không? Pod đang Pending vì thiếu node/handler hay vì lý do khác? `<default>` chỉ nghĩa Pod không khai tên RuntimeClass; muốn biết thực sự dùng runtime nào phải xem **CRI node config** theo quy trình do platform team quản lý.

### Bước 4. Quan sát scheduling và Events của một Pod đã chọn

~~~bash
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"

kubectl get pod -n "$NS" "$POD" \
  -o jsonpath='{.metadata.name}{" runtime="}{.spec.runtimeClassName}{" node="}{.spec.nodeName}{" phase="}{.status.phase}{"\n"}'
kubectl describe pod -n "$NS" "$POD"

# Chỉ kiểm node label sau khi xác nhận tên Node và có quyền:
NODE="APPROVED_NODE_NAME"
kubectl get node "$NODE" --show-labels
~~~

**Bằng chứng cần phân biệt:**

- `FailedScheduling` vì `nodeSelector`/taints/CPU/memory thường xuất hiện trước node assignment.
- `FailedCreatePodSandBox` vì runtime handler/VM boot/CNI thường xuất hiện khi kubelet đã nhận Pod.
- `ImagePullBackOff` liên quan registry/network/image, không tự chứng minh sandbox tương thích.
- Pod Running không chứng minh guest kernel/VMM chưa bị compromise hoặc workload đáp ứng latency SLO.

### Bước 5. Bảng ghi nhận kết quả audit

| Trường | Nguồn | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- | --- |
| `runtimeClassName` | PodSpec | Ý định chọn handler | Handler thật đang chạy an toàn |
| `RuntimeClass.handler` | RuntimeClass object | Tên CRI handler yêu cầu | File thực thi, guest kernel, VMM đã verify |
| `scheduling.nodeSelector` | RuntimeClass + Pod | Ràng buộc scheduler | Label do nguồn tin cậy cấp |
| `spec.nodeName` | PodSpec | Node được gán | Node không bị compromise |
| Pod Events | Scheduler/kubelet | Tầng lỗi có thể xác định | Toàn bộ nguyên nhân root cause |
| Pod phase | Pod status | Tình trạng vòng đời quan sát | Security boundary, correctness và SLO |

**Tiêu chí PASS lab C:** Báo cáo rõ giới hạn RBAC, liệt kê Pod→RuntimeClass→Node trong phạm vi được cấp, và phân biệt tối thiểu **manifest assertion** với **runtime verified evidence**.

## 13. Lab D — lập bảng go/no-go trước khi migrate một workload

Lab này **không đòi cluster**. Mục tiêu là luyện cách quyết định trên dữ kiện, ghi trước các ngưỡng chặn thay vì chọn runtime vì tên sản phẩm.

### 13.1. Tình huống giả định

Một nhóm SaaS muốn chạy plugin Python do khách hàng upload. Mỗi job có tuổi thọ ngắn, cần:

- Không truy cập secrets production, node metadata hay host container runtime.
- Đọc bộ dữ liệu tạm theo tenant, chỉ egress tới API được cho phép.
- Mất tối đa một job khi node crash; không chia sẻ writable cache giữa tenants.
- p95 thời gian job hoàn tất dưới SLO do sản phẩm đặt; cold start ảnh hưởng trải nghiệm.
- Dùng Python packages thông thường, subprocess, file system và DNS; có thể không cần GPU.

Ứng viên: **A** Linux container hardened trên pool tách riêng, **B** gVisor-like sandbox, **C** Kata/microVM-like sandbox hoặc cluster/VM riêng.

### 13.2. Ghi hard gates trước

| Gate | Cách xác minh | Hành động khi FAIL |
| --- | --- | --- |
| Ranh giới đủ cho untrusted user code | Threat model review, vendor/runtime architecture, security tests | Loại phương án hoặc yêu cầu boundary mạnh hơn |
| Không cấp cloud/node credentials | IAM/metadata isolation negative tests | Loại cho đến khi sửa |
| Không hostPath/privileged/socket | PSS/admission deny tests | Loại cho đến khi sửa |
| Package/subprocess/DNS/FS semantics | Integration tests trên runtime thật | Chọn runtime tương thích hoặc sửa app |
| SLO p95/p99 và cold start | Workload representative benchmark | Điều chỉnh capacity/runtime hoặc loại |
| Guest/VMM patch/rollback | Owner, release process, monitoring | Chưa deploy production |
| Data isolation per tenant | PVC/bucket/prefix IAM và egress tests | Loại cho đến khi sửa |

**Nếu một hard gate về bảo mật hoặc tính năng cốt lõi FAIL, không dùng điểm hiệu năng để bù.** “Nhanh nhưng được phép đọc node cloud secrets” không thể trở thành lựa chọn tốt vì có average startup thấp.

### 13.3. Chỉ tính điểm các phương án đã qua hard gates

Mẫu bảng, **không chứa kết quả benchmark thực**:

| Tiêu chí | Trọng số ví dụ | A: hardened | B: syscall sandbox | C: microVM |
| --- | ---: | --- | --- | --- |
| p95 job completion đạt SLO | 25% | Chưa đo | Chưa đo | Chưa đo |
| Cold start và scale-to-zero | 20% | Chưa đo | Chưa đo | Chưa đo |
| Memory/density/cost | 20% | Chưa đo | Chưa đo | Chưa đo |
| Python/subprocess/filesystem compat | 20% | Chưa kiểm | Chưa kiểm | Chưa kiểm |
| Logging/debug/upgrade/rollback | 15% | Chưa kiểm | Chưa kiểm | Chưa kiểm |

Trọng số chỉ là ví dụ để học cấu trúc quyết định; tổ chức phải xác định theo SLO, threat model và chi phí của chính mình. Một candidate chưa được đo **không** được coi là thắng hoặc thua.

### 13.4. Bài tập tự hoàn thành

1. Viết hai test **negative** chứng minh process trong plugin không truy cập node metadata và không mount host socket.
2. Viết ba test tương thích: `subprocess`, tạo/xóa file và DNS/API request; chọn một phép thử file locking hoặc fsync nếu phù hợp.
3. Thiết kế benchmark cùng input/replicas/concurrency với warmup; quy định cách đo p95/p99 và startup.
4. Ghi owner của sandbox runtime, guest kernel, node OS, CRI, CNI/CSI và cloud IAM policy.
5. Định nghĩa rollback khi sandbox khiến job failures tăng mà **không hạ isolation**: giảm traffic, tắt tính năng untrusted jobs, hoặc chuyển sang sandbox/cluster khác đã phê duyệt.
6. Viết quyết định có điều kiện: `GO`, `GO WITH EXCEPTION` hoặc `NO-GO` cùng bằng chứng.

**Gợi ý đánh giá:** Untrusted plugin là mối đe dọa mạnh; một hardened container trên node dùng chung với workloads nhạy cảm có thể **không đạt hard security gate**. gVisor/microVM hoặc node/cluster tách biệt là các ứng viên đáng kiểm chứng. Tuy nhiên, kết luận cuối phải phụ thuộc mức độ đối kháng, tính tương thích và dữ liệu thực tế; không thể suy từ nhãn “sandbox” là đã PASS.

## 14. Những bẫy thường gặp khi đánh đổi isolation lấy hiệu năng

### 14.1. Bỏ lớp bảo vệ để tăng throughput

Một nhóm benchmark thấy syscall throughput giảm trên sandbox và đề xuất:

- Bật `privileged: true` để tránh lỗi device;
- Mount `/run/containerd/containerd.sock` vào Pod để tự build image;
- Cho phép `hostNetwork`/`hostPID` hoặc `SYS_ADMIN`;
- Bỏ seccomp/AppArmor/SELinux trên node;
- Chuyển RuntimeClass từ sandboxed sang default khi Pod Pending.

Đây không phải đơn thuần tối ưu hiệu năng: có thể **làm mất điều kiện an toàn** đã khiến tổ chức chọn sandbox từ đầu. Cần quay lại threat model và xem lại runtime/kiến trúc hoặc workload requirements.

### 14.2. Chỉ đo container process, bỏ guest/VMM và host overhead

Với microVM, app process RSS không đại diện toàn bộ RAM của guest kernel, init, VMM và shared caches; công cụ đo trong Pod có thể khác số liệu host. Với sandbox syscall, process accounting và profiler cũng có thể phản ánh nhiều thành phần khác nhau.

**Nên đo đa tầng:**

~~~text
App metrics:
  latency, throughput, error rate, resident memory, task duration

Pod / Kubernetes:
  requests, limits, PodOverhead, restart count, OOM, throttling

Node / runtime:
  runtime process, guest/VMM memory and CPU, CPU steal,
  filesystem I/O, network traffic, host pressure

Cloud / business:
  node-hour cost, density at SLO, autoscaling lag, on-call burden
~~~

Nếu không thu đủ số liệu, ghi **“overhead attribution incomplete”** thay vì kết luận một runtime dùng ít RAM chỉ vì Pod metrics nhỏ.

### 14.3. Xem isolation như một trục xếp hạng tuyệt đối

“Container → gVisor → Kata → VM → cluster riêng” **không phải** thứ tự mức an toàn toàn cục. Một cluster riêng nhưng credentials chung quá rộng vẫn có đường vượt phân tách; microVM có guest kernel/VMM không patch cũng có rủi ro. Phải xét **đối thủ, cấu hình và identity/network/storage**.

### 14.4. Lấy kết quả synthetic làm kết quả sản xuất

`busybox true` chủ yếu đo lifecycle container. Nó không phản ánh fsync database, syscall-heavy build, HTTP proxy chain hoặc GPU. Synthetic tests giúp phát hiện một số overhead nhưng cần đối chiếu với production traces, controlled load và integration tests của workload.

### 14.5. Chạy profiler/debug tools rồi tưởng sandbox không hoạt động

Một số công cụ host eBPF/ptrace có thể không nhìn thấy guest processes như Linux containers thường; trace IDs, syscall logs hoặc metrics có thể khác. Điều này không chứng minh sandbox bị tắt, cũng không bảo đảm nó đang enforce đúng. Dùng telemetry được runtime hỗ trợ và chạy compatibility test dành riêng cho observability.

## 15. Capacity planning: overhead, quotas, autoscaling và availability

### 15.1. Hiểu Pod overhead

Một runtime sandbox có thể cần tài nguyên cố định bổ sung cho guest kernel/monitor/VMM. Kubernetes `RuntimeClass.overhead.podFixed` khai báo phần overhead dùng để lập kế hoạch tài nguyên theo cơ chế được hỗ trợ; nó **không trực tiếp đo** overhead đang tiêu thụ và không phải hard memory limit cho mọi guest/VMM process.

Ví dụ chỉ để hiểu cách tính:

~~~text
Requested app CPU:       200 millicores
Illustrative podFixed:   100 millicores
Planning request:        300 millicores (nếu overhead được tính theo API)

Requested app memory:    256 MiB
Illustrative podFixed:   128 MiB
Planning request:        384 MiB (nếu overhead được tính theo API)
~~~

**Các số trên không phải kết quả đo Kata/gVisor.** Trong thực tế phải đo nhiều Pod/job sizes, guest configurations và node types; xem PodOverhead được Kubernetes tính thế nào, kiểm ResourceQuota, cluster autoscaler và OOM dưới tải.

### 15.2. Density, noisy neighbor và resource requests

Với cùng tài nguyên node, microVM/sandbox có thể làm thay đổi số Pod khả dụng hoặc profile CPU/memory. Nhưng density không chỉ là **bao nhiêu Pod đang Running**: cần giữ p95 latency, error rate, CPU throttling, memory pressure và isolation giữa tenants. Một cluster chạy rất nhiều sandbox nhưng thường xuyên OOM/evict không có capacity hữu ích.

Kế hoạch nên có:

- Node pools đủ CPU/memory/KVM/virtualization capability/guest image và runtime handler.
- Resource requests/limits và Pod overhead được đo, đặc biệt với các job nhỏ/short-lived.
- PodDisruptionBudget, topology spread, failure-domain distribution và restart/termination behavior theo dịch vụ.
- Dung lượng dự phòng trong upgrade/drain; số node tối thiểu cho từng trust tier.
- Cluster autoscaler/Karpenter hoặc managed node pool phải tạo **node đã được chuẩn hóa handler**; node mới thiếu handler không được nhận Pod sandbox.
- Không fallback sang default runtime khi hết capacity: đây là security downgrade, phải có exception được phê duyệt hoặc chấp nhận Pending/giảm dịch vụ.

### 15.3. Ảnh hưởng của guest cold start tới HPA/KEDA và scale-to-zero

HPA/KEDA và batch scaling có thể tăng tốc độ tạo Pod. Nếu sandbox khởi tạo chậm hơn trong workload cụ thể, pending/initialization backlog sẽ tăng. Các lựa chọn:

- Pre-warm node/guest sandbox nếu runtime hỗ trợ và threat model chấp nhận;
- Duy trì replicas tối thiểu khi latency yêu cầu;
- Rút ngắn image pull/unpack qua image size, registry locality, image caching;
- Tăng capacity pool đã duyệt trước workload peak;
- Thiết kế queue/timeout/backpressure và phân biệt cold start với app init.

**Không** dùng giảm SecurityContext, đổi RuntimeClass trái policy hoặc mở cloud IAM làm “tối ưu” startup.

### 15.4. Stateful workload và khôi phục

Khi runtime có guest filesystem/network khác, phải kiểm PVC attach/detach, fsync durability, WAL/recovery, backup consistency, Pod restart/eviction, signals, snapshot/restore, storage IAM và data keys. Một thử nghiệm chỉ `kubectl exec` ghi vài byte không đủ chứng minh stateful service tương thích.

## 16. Policy và bảo mật chuỗi triển khai cho RuntimeClass

### 16.1. Admission kiểm workload nào được dùng runtime nào

RuntimeClass là metadata/scheduling. Security policy cần chỉ rõ:

| Workload classification | Runtime được cho phép | Yêu cầu bổ sung |
| --- | --- | --- |
| Standard app | Handler mặc định hardened hoặc runtime được duyệt | PSA Restricted, no hostPath, image verify, IAM tối thiểu |
| Untrusted user code | Sandbox đã kiểm trên node pool riêng | Required RuntimeClass, egress hạn, quota, no privileged, no credentials |
| Sensitive signer | Runtime/node/cluster có mức đảm bảo đã phê duyệt | HSM/KMS access, release identity, provenance và audit riêng |
| Host-level CNI/CSI agent | Handler/node hạ tầng do platform quản lý | Narrow exception, protected service account, signed image |

Nếu policy bắt buộc untrusted jobs dùng `sandboxed-isolation`, phải chặn cả **field bị bỏ trống**, field trỏ tới RuntimeClass không được phê duyệt, và việc sửa Pod templates/workload controllers để tránh policy. Đồng thời kiểm node provisioning và các workload đang chạy trước khi policy mới có hiệu lực.

### 16.2. Sự khác nhau giữa CI, admission và runtime

**CI:** render Helm/Kustomize thành YAML, scan image digest/signature, SBOM và PodSpec, check `runtimeClassName` + SecurityContext + mounts/identity. CI không bảo vệ tuyệt đối khỏi actor trực tiếp tạo Pod ngoài pipeline.

**API admission:** deny Pod/template theo policy, chặn actor không có ngoại lệ đúng. RuntimeClass selection có thể enforce bằng ValidatingAdmissionPolicy/CEL hoặc policy engine phù hợp, nhưng phải dựa trên thông tin trust đáng tin. Admission **không** chứng minh handler đã cài trên Node; cần operational validation.

**Runtime:** quan sát Pod thực có guest boot, metrics, mount restrictions, actual identity, seccomp/LSM và node lifecycle. Incident response phải xác định guest/host/cluster trust boundary.

### 16.3. Bảo vệ node labels và runtime provisioning

Nếu `RuntimeClass.scheduling.nodeSelector` dựa trên label `sandbox=true` do bất kỳ kubelet/actor đủ quyền nào có thể tự đặt, scheduler có thể chọn node chưa chuẩn hóa. Với critical trust placement:

- Sử dụng node label được nguồn platform đáng tin cấp; nếu phù hợp kiểm Node authorizer + NodeRestriction protected labels.
- Hạn quyền thay Node labels/taints, RuntimeClass objects, admission policy và node-pool templates.
- Gắn nhãn node **chỉ sau** khi image, CRI handler, VMM/guest kernel, host kernel, IAM và monitoring được verify.
- Audit khi node gia nhập, node bị đổi label, runtime binary/CRI config thay đổi hoặc handler không khởi tạo được.
- Phân tách tenant có quyền tạo Pod với platform admin có quyền quản lý runtime node.

### 16.4. Image provenance và guest/VMM provenance

Chữ ký OCI image không tự xác minh:

- Node OS/kernel, host kernel module hay VMM binary an toàn;
- Guest kernel/init image không bị thay;
- Runtime handler `handler:` mapping đúng;
- Cloud IAM hoặc Secret mounts theo nguyên tắc tối thiểu;
- Attestation TEE đáp ứng key-release policy nếu có.

Lập inventory/supply-chain evidence cho **cả image container, runtime binaries, guest/VM images và node images**; giữ patch/rollback riêng cho từng thành phần.

## 17. Triển khai theo pha: từ proof of concept tới production

### 17.1. Bốn cổng nghiệm thu có thể kiểm chứng

Một RuntimeClass mới nên được coi là **chưa sẵn sàng** cho workloads nhạy cảm cho tới khi có bốn loại bằng chứng:

1. **Security boundary:** threat model, vendor/runtime architecture, node/guest kernel patch, non-root/no privileged/no hostPath, IAM/network isolation và negative tests theo chính sách.
2. **Compatibility:** tất cả core application integration tests, filesystem/CSI, networking/service mesh, graceful shutdown, observability/debugging và upgrade được test trên runtime/node class thật.
3. **Performance/capacity:** cold/warm start, p95/p99, throughput tại SLO, CPU/memory/VMM overhead, Pod density, autoscaler capacity và budget.
4. **Operations:** deployment automation, alerts, runbooks, incident ownership, rollback/fail-closed behavior, vulnerability response và release provenance của guest/VMM.

Một benchmark nhanh **không thể thay** cổng 1. Một sandbox mạnh nhưng không khôi phục được volume sau node failure **không thể bỏ qua** cổng 2/4.

### 17.2. Lộ trình rollout gợi ý

| Pha | Hành động | Exit criterion |
| --- | --- | --- |
| Inventory | Liệt kê workloads, trust tiers, syscalls/features, images, CSI/CNI/GPU | Có owners, requirements, hard gates |
| PoC trên sandbox | Node riêng, handler đã cài và được xác minh, no secrets | Tạo Pod/VM thật, functional + denial tests |
| Compatibility suite | Run app-specific integration tests và observability tests | Các tính năng bắt buộc PASS |
| Benchmark controlled | Matched hardware, image digest, traffic, multiple runs | p95/p99/density đạt SLO có đo |
| Security canary | Một nhóm workload đã được duyệt, strict admission/egress | Không có trust regression; audit đủ |
| Progressive rollout | Theo namespace/node pool/trust tier, readiness và error budgets | SLO và capacity ổn định |
| Continuous control | Patch/attest/monitor, periodic retest và rollback drills | Có chủ sở hữu, alerts và playbook |

### 17.3. Rollback phải giữ mức cách ly đã phê duyệt

Nếu runtime sandbox mới lỗi trên production:

- Có thể chuyển workload sang **phiên bản runtime sandbox đã được kiểm và còn đáp ứng threat model**.
- Có thể drain/reprovision node từ image/handler cũ đã ký và được duyệt.
- Có thể tạm dừng nhận untrusted jobs, bật queue, trả lỗi có kiểm soát hoặc dùng cluster riêng cùng trust tier.
- Không tự xóa `runtimeClassName` để mọi Pod chạy trên default runtime ít cách ly hơn.
- Không cấp privileged/hostPath/`SYS_ADMIN` chỉ để sửa compatibility.

Trong trường hợp thật sự buộc phải hạ mức bảo vệ để giữ dịch vụ, cần **security exception có phê duyệt, đánh giá tài sản/đối thủ, thời hạn, biện pháp bù và phương án khôi phục**. Không coi thay Helm values thành `runtimeClassName: ""` là sửa bug thuần túy.

### 17.4. Migrations, canary và data safety

Khi đổi RuntimeClass cho StatefulSet/Deployment, Pod thường cần được tạo mới; không phải đổi field trực tiếp trên một Pod đang chạy là runtime biến thành sandbox khác. Thử rollout strategy, pod disruption, PVC attach/detach và graceful termination; giữ image digest và data snapshot/backup hợp lệ. Không chuyển trực tiếp critical workloads khi chưa có restore drill và compatibility test.

## 18. Quan sát, chẩn đoán và ứng phó sự cố isolation

### 18.1. Phân biệt tầng lỗi thay vì quy cho “sandbox chậm”

| Triệu chứng | Tầng có thể lỗi | Cách kiểm |
| --- | --- | --- |
| Pod Pending, chưa có nodeName | Scheduler/nodeSelector/taint/capacity | Pod Events, nodes, RuntimeClass.scheduling |
| Pod có nodeName nhưng không khởi tạo sandbox | Kubelet/CRI handler, guest boot, VMM, CNI | `describe pod`, node runtime logs |
| `ImagePullBackOff` | Registry auth, network, digest/pull policy | Events, registry policy/metrics |
| Container start rồi crash | App, syscall incompatibility, rootfs/UID | Container logs, guest/runtime diagnostics |
| Permission denied khi mount PVC | fsGroup/SELinux/CSI/backend permissions | PodSpec, node CSI logs, file metadata |
| Pod Running nhưng latency tăng | CPU throttling, guest/VMM, network, storage, cache | App p95/p99, host+guest metrics, workload trace |
| Resource metrics khác nhau giữa runtime | Accounting/sampling của guest/VMM và cgroups | Metrics source inventory, host process |
| Profiler/strace không nhìn thấy process | Sandbox kernel/guest boundary hoặc tool support | Runtime observability docs và sandbox test |
| Pod dùng sai RuntimeClass | Admission/GitOps/template mutation/config drift | Live PodSpec, controller template, audit |

**Quy trình triage:** Kiểm context/namespace → Pod phase/Events → scheduler/node assignment → runtime handler/guest boot → image pull → app init/probes → network/CSI/storage → SLO metrics. Việc Pod fail ở tầng scheduler **không chứng minh** runtime sandbox bất tương thích.

### 18.2. Lệnh kiểm read-only hữu ích

~~~bash
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD_NAME"

kubectl get pod -n "$NS" "$POD" -o yaml
kubectl describe pod -n "$NS" "$POD"
kubectl get runtimeclasses
kubectl get events -n "$NS" --sort-by=.lastTimestamp

# Nếu được RBAC cho phép:
kubectl get nodes -o wide
~~~

**Không** lấy full Secret values, ServiceAccount JWT, cloud metadata credentials, guest debug dumps hoặc `kubectl config view --raw` đưa vào ticket. Một số dữ liệu runtime/host cần platform team cung cấp theo quy trình incident với quyền tối thiểu.

### 18.3. Điều tra nghi ngờ container escape hoặc sandbox compromise

Khi phát hiện dấu hiệu host/guest boundary bị vượt:

1. **Triage:** Xác định Pod, RuntimeClass, handler, Node, tenant, image digest, workload identity, guest/VMM versions, thời gian và request/traffic bất thường.
2. **Giữ bằng chứng:** API audit, runtime/kubelet/guest/host logs, VMM telemetry, image/guest provenance, mount/IAM/network inventory. Tránh làm mất dữ liệu forensics khi lập tức xóa mọi thứ.
3. **Giảm blast radius:** Cô lập workload/node hoặc node pool theo playbook và người có thẩm quyền; đánh giá Pod đồng trú, host credentials, CSI volumes và KMS keys có thể bị ảnh hưởng.
4. **Thu hồi đường truy cập:** Rotate/revoke ServiceAccount/cloud credentials, KMS grants, registry secrets; hạn egress và network flows theo mức ảnh hưởng.
5. **Xác minh ranh giới:** Dựa vào forensics để xem compromise dừng ở process sandbox, guest kernel, VMM, host kernel hay đã đến control plane; không kết luận “microVM nên không ảnh hưởng node”.
6. **Khôi phục:** Rebuild node/guest/runtime từ artifact và OS image đáng tin, patch vulnerabilities, kiểm guest/VMM/CRI, redeploy image digest đã ký và rerun policy/compatibility tests.
7. **Hậu kiểm:** Cập nhật threat model, admission/Node/IAM policies, runtime alerts, negative tests, SBOM/attestation và incident drill.

**Không chỉ gỡ nhãn `sandbox=true` rồi coi Pod cũ đã được cách ly:** scheduling requirements thường không tự evict Pod đang chạy khi Node label thay đổi. Quarantine/cordon/drain/replacement cần quy trình riêng.

### 18.4. Những tín hiệu đáng đưa vào cảnh báo

- Số Pod bị `FailedCreatePodSandBox` tăng theo runtime handler hoặc node pool.
- RuntimeClass bị sửa/xóa, admission allowlist bị nới, Pod untrusted dùng handler mặc định.
- Node mới thiếu runtime handler nhưng vẫn nhận untrusted Pods.
- VMM/guest process crash, OOM, unexpected restart, guest kernel errors.
- CPU/memory guest/VMM chênh lệch lớn với Pod metrics hoặc quota.
- Security agent không quan sát được sandbox nhưng vẫn báo “healthy”.
- Kubelet/node/CRI, CNI/CSI credentials hoặc cloud IAM xuất hiện hành vi trái baseline.
- Untrusted tenant workload có hostPath, privileged, host network hoặc egress ngoài danh sách.

## 19. Checklist lựa chọn và nghiệm thu runtime cách ly nâng cao

| Hạng mục | Câu hỏi kiểm chứng | Bằng chứng PASS |
| --- | --- | --- |
| Threat model | Ai là adversary; họ kiểm Pod, node hay admin? | Documented assumptions và review của Security |
| Trust tier | Workload có thực thi mã chủ động không tin cậy? | Data classification và workload ownership |
| Boundary | Runtime tách syscall, guest kernel, node hay control plane ở đâu? | Kiến trúc/attestation đã được xác minh |
| Kernel sharing | App dùng host kernel hay guest kernel? | Runtime/CRI + node/guest inventory |
| OCI image | Image digest, SBOM, chữ ký và provenance đạt? | Release gate evidence |
| Runtime provenance | Handler, VMM, guest kernel, OS image đã kiểm? | Versions, patches, trusted artifact records |
| Rootless/userns | Có remap UID/GID đúng, volume ownership tương thích? | `uid_map/gid_map`, node/runtime test |
| Linux hardening | Non-root, drop ALL caps, no privilege escalation, seccomp? | Effective PodSpec và runtime checks |
| Host access | Không privileged/hostPath/sockets/host network ngoài ngoại lệ? | PSA/admission negative tests |
| RuntimeClass | Đúng `runtimeClassName`, CRI handler có thật trên nodes? | Sandbox creation/guest metrics, Events |
| Scheduling | Hard placement/taint, node label nguồn tin cậy? | Node inventory, protected label policy |
| PodOverhead | Có số đo thực và hạch toán scheduler/quota? | Perf results, capacity simulations |
| Memory/CPU | Guest/VMM host cost đã được tính? | Host/VMM + Pod metrics |
| Cold start | Có đo image cache và image pull riêng? | Repeated-run percentiles |
| Tail latency | p95/p99 và throughput đạt SLO thật? | Load test, error budgets, plots |
| Syscall ABI | Các syscalls/process behaviors quan trọng chạy đúng? | Integration/compatibility reports |
| Storage/CSI | PVC, fsync, backup/restore, volume permissions đạt? | Stateful tests và CSI owner approval |
| Network/CNI | Service mesh, DNS, egress, NetworkPolicy đạt? | Network functional/denial tests |
| GPU/devices | Drivers, device isolation và passthrough có support? | Device compatibility and vendor evidence |
| Workload identity | ServiceAccount/cloud role hẹp, metadata endpoint được bảo vệ? | RBAC/IAM/negative access tests |
| Tenant separation | Không chia sẻ Pod/volumes/caches/secrets giữa adversaries? | Placement và data access review |
| Ops/forensics | Logs, guest/VMM metrics, debug và audit khả dụng? | Dashboards/runbook/drills |
| Upgrade/rollback | Guest/VMM/CRI/node patch flow và fail-closed rollback? | Canary + rollback evidence |
| Failure modes | Runtime handler thiếu, node không match, OOM, guest crash được phát hiện? | Negative tests và alert validations |
| Exception | Có phê duyệt, scope, TTL và data impact? | Change/security review record |

**Không kết luận “PASS” chỉ vì một Pod Running.** Một nghiệm thu hoàn chỉnh phải nối evidence từ **image → PodSpec → RuntimeClass → CRI/node/guest → IAM/network/storage → SLO/operational telemetry**.

### 19.1. Phân biệt user namespace với VM bằng ví dụ cấu hình

Ở những Kubernetes phiên bản/node/runtime **hỗ trợ Pod user namespaces** và đã bật theo hướng dẫn chính thức, một Pod có thể dùng `hostUsers: false` để chạy trong user namespace tách với host:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: userns-illustration
  namespace: approved-sandbox
spec:
  hostUsers: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Đây là **minh họa**, không phải lab cần apply ngay: tính năng có ràng buộc Kubernetes/CRI/kernel/userns/volume và có thể không khả dụng trên cluster của bạn. Pod user namespace **không tạo guest VM/kernel riêng** và không thay yêu cầu PVC/CSI IAM hay node hardening. Nếu cluster không hỗ trợ `hostUsers: false`, đừng bật privileged hoặc sửa kubelet production để ép nó hoạt động.

### 19.2. Mẫu biên bản lựa chọn

~~~text
Workload / owner:
Adversary / data classification:
Security hard gates:
Candidates:
Supported architectures and runtime/CRI versions:
Node/guest/VMM/image provenance:
Functional test pass rate and known exceptions:
Cold/warm startup test methodology:
p50 / p95 / p99 with sample size:
Throughput under latency SLO:
CPU / memory / PodOverhead / VMM resource accounting:
Storage/network/device compatibility:
Workload/node/cloud IAM and credentials:
Admission / RuntimeClass selection enforcement:
Runtime monitoring and incident contacts:
Upgrade and rollback path (no isolation downgrade):
Decision: GO / NO-GO / CONDITIONAL GO
Evidence links and approval dates:
~~~

Việc để trống hoặc ghi “not evaluated” là trung thực nếu chưa kiểm. Đừng thay số liệu đo bằng brochure hoặc score không có provenance.

## 20. Câu hỏi tự đánh giá

**Câu 1.** Container Linux mặc định có dùng chung host kernel không? Linux namespaces/cgroups đủ chứng minh nó có kernel độc lập không?

**Câu 2.** Rootless runtime và user namespaces có giống nhau hoàn toàn không?

**Câu 3.** Vì sao UID 0 trong user namespace không đồng nghĩa UID 0 trên host, và tại sao vẫn cần seccomp/LSM?

**Câu 4.** gVisor chủ yếu thay đổi đường syscall/kernel interactions như thế nào so với runc thường?

**Câu 5.** Kata/microVM sử dụng thêm boundary nào? Điều đó có làm nó không thể bị escape không?

**Câu 6.** Tại sao RuntimeClass có object hợp lệ chưa đủ chứng minh node đã cài handler?

**Câu 7.** Khi Pod RuntimeClass có `spec.nodeName` nhưng `FailedCreatePodSandBox`, nên điều tra scheduler hay kubelet/CRI trước?

**Câu 8.** Khi Pod không có `spec.nodeName` và có `FailedScheduling` do label, có thể kết luận sandbox runtime không tương thích không?

**Câu 9.** `RuntimeClass.overhead.podFixed` là số đo tự động của guest/VMM hay số do platform khai báo?

**Câu 10.** Vì sao benchmark chỉ đo `docker run busybox true` không phản ánh hiệu năng database hoặc GPU workload?

**Câu 11.** Nếu một candidate nhanh hơn 30% nhưng cho phép tenant truy cập node metadata credentials, có thể dùng điểm hiệu năng để bù hard security gate không?

**Câu 12.** Sandbox hỗ trợ image đã ký có tự làm nó tương thích với `ptrace`, eBPF, CSI, GPU hoặc fsync không?

**Câu 13.** Vì sao một `readOnlyRootFilesystem` không chứng minh dữ liệu tenant trên PVC không bị sửa bởi workload khác?

**Câu 14.** Nếu một Pod có RuntimeClass sandbox nhưng giữ cloud role có quyền đọc mọi KMS keys, rủi ro nào vẫn còn?

**Câu 15.** Vì sao cần đo p95/p99, cold start, guest/VMM host memory và throughput tại SLO thay vì average CPU?

**Câu 16.** Nếu gVisor không hỗ trợ một syscall ứng dụng thật sự cần, cách phản ứng nào an toàn hơn việc bật privileged và hostPath?

**Câu 17.** RuntimeClass scheduling dùng nodeSelector/tolerations có bảo đảm node labels được cấp bởi nguồn đáng tin không?

**Câu 18.** Khi autoscaler thiếu sandbox nodes, có nên bỏ `runtimeClassName` để workload untrusted lên default runtime?

**Câu 19.** Tại sao Pod Running không chứng minh guest/kernel/VMM đủ patch, đạt security isolation và SLO?

**Câu 20.** Khi phát hiện nghi sandbox escape, những thành phần nào ngoài container image cần điều tra/rotate?

**Câu 21.** Vì sao trong cùng Pod có hai containers không nhất thiết tương ứng hai guest kernels hay hai sandbox độc lập?

**Câu 22.** Confidential computing/TEE có tự thay admission, secrets IAM và network authorization không?

### Đáp án gợi ý

1. **Có**, thường dùng host kernel; namespaces/cgroups cô lập góc nhìn/tài nguyên, không tạo guest kernel.
2. **Không.** User namespaces remap UID/GID, rootless runtime có daemon/process privilege model và phụ thuộc storage/network khác nhau.
3. UID mapping giảm một số quyền trên host nhưng vẫn dùng host kernel; cần seccomp/LSM/capability restriction và host patching.
4. Thêm sandbox layer xử lý/intercept nhiều syscall/kernel interfaces, giảm một phần tương tác trực tiếp với host kernel theo implementation.
5. Guest kernel + VM/hypervisor/VMM boundary khi cấu hình đúng; **không** bảo đảm không có lỗi escape.
6. RuntimeClass chỉ khai `handler`; CRI binary/config, guest image/VMM và node support phải được provisioned/test riêng.
7. Kubelet/CRI runtime handler/guest boot/CNI path trước, vì scheduler đã gán node.
8. **Không.** Đó là node eligibility/scheduler issue; guest/runtime chưa được thử trên node.
9. Do platform khai và cần đo; Kubernetes dùng thông tin để tính overhead theo API, không tự benchmark guest.
10. Nó chủ yếu đo container lifecycle, không mô phỏng syscall/I/O/device/network mix của workloads thật.
11. **Không.** Candidate không qua hard security gate phải bị loại hoặc sửa trước khi chấm hiệu năng.
12. **Không.** Phải chạy functional/integration tests từng feature trên runtime/node đã cấu hình.
13. RO rootfs không giới hạn mọi mounted volume; backend có thể có writer khác và IAM/CSI path riêng.
14. App vẫn có thể lạm dụng cloud permission hợp lệ nếu bị RCE; sandbox không thay cloud IAM/data authorization.
15. Để thấy tail latency, startup, resource density/overhead và chi phí thật; average có thể che spikes hoặc VMM memory.
16. Điều chỉnh app/thay công cụ hoặc chọn runtime/node/cluster khác có security boundary phù hợp; không tự nới đặc quyền.
17. **Không.** Cần protected labels, Node authorizer/NodeRestriction phù hợp, nguồn cấp node đáng tin và runtime attestation khi cần.
18. **Không.** Giữ fail closed; mở rộng pool cùng tier, dùng sandbox/cluster dự phòng đã phê duyệt hoặc tạm hoãn jobs.
19. Pod Running chỉ chứng minh process/sandbox khởi tạo được đến giai đoạn đó; vẫn cần patch/provenance, negative tests và metrics.
20. Node kernel, kubelet/CRI, VMM/guest kernel, cloud/node/workload IAM, volumes/CSI, registry, CNI, other Pods và control-plane access theo phạm vi.
21. Một số runtime sandbox ở mức Pod, các containers có thể chia sẻ sandbox/guest kernel/Pod network và volumes; kiểm implementation.
22. **Không.** TEE nhắm tới threat model hạ tầng/dữ liệu nhất định và còn cần attestation/key policy, app security, IAM, admission và network controls.

## 21. Tài liệu tham khảo và hướng nghiên cứu tiếp

### Kubernetes và container isolation

- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): RuntimeClass, CRI handler, scheduling và overhead.
- [Kubernetes — Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/): tính tài nguyên bổ sung cho runtime.
- [Kubernetes — User Namespaces for Pods](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): `hostUsers`, UID/GID mapping và điều kiện hỗ trợ.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): nodeSelector, affinity và lựa chọn node.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): hạn scheduler và giới hạn của toleration.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted và hạn privileged, host access.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit và namespace labels.
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): multi-tenant trust boundaries và cluster isolation.
- [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): Node authorizer, NodeRestriction và protected node labels.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): phân đoạn egress/ingress, không thay workload identity.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Linux UID/GID, capabilities, seccomp, readOnlyRootFilesystem.

### Runtime, virtual machines và các tiêu chuẩn liên quan

- [gVisor — Documentation](https://gvisor.dev/docs/): kiến trúc sandbox runtime, syscall compatibility, triển khai và giới hạn.
- [Kata Containers — Project](https://katacontainers.io/): dự án sandbox/guest VM và hướng dẫn triển khai theo phiên bản.
- [Kata Containers — Source and documentation](https://github.com/kata-containers/kata-containers): VMM, guest kernel, device/storage/network integrations và security updates.
- [Firecracker — MicroVM](https://firecracker-microvm.github.io/): mô hình microVM/VMM và các ranh giới thiết kế.
- [Confidential Containers — Project](https://confidentialcontainers.org/): confidential container architecture và attestation theo môi trường hỗ trợ.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec): chuẩn runtime container và giới hạn phạm vi spec.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): runtime/daemon giảm đặc quyền và các điều kiện hỗ trợ.
- [Docker — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): UID/GID mapping đối với host và tác động storage.
- [Docker — Running containers](https://docs.docker.com/engine/containers/run/): `--runtime`, `--user`, capabilities, read-only và các security flags.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): cluster Kubernetes sandbox và thao tác dọn môi trường.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): threat model, runtime security và các control cho container environments.

**Cách sử dụng tài liệu:** Kiểm đúng **phiên bản Kubernetes, runtime, CRI, node OS và cloud provider** trong môi trường của bạn trước khi áp YAML. Các phiên bản gVisor/Kata có thể thay đổi syscall compatibility, guest/VMM support, security defaults và resource metrics; bản mô tả kiến trúc chung không thay thế release notes hoặc kiểm chứng runtime đã cài.

---

**Điểm cốt lõi:** Lựa chọn mức cách ly phải xuất phát từ **đối thủ, tài sản và ranh giới cần bảo vệ**, sau đó đi qua **hard security gates**, bài test tương thích và benchmark có thể tái lập. Linux containers, userns/rootless, gVisor, Kata/microVM, VM và cluster riêng giải quyết các lớp rủi ro khác nhau, không tạo một bảng xếp hạng tuyệt đối. `RuntimeClass` chỉ chọn handler đã được cấu hình; **không cài sandbox** và không thay IAM, secrets, network/storage authorization, signed images hay node hardening. Khi sandbox thiếu capacity/handler hoặc không đạt tính năng bắt buộc, **fail closed và chọn phương án cùng trust tier** thay vì lặng lẽ hạ mức cách ly để Pod chạy.








