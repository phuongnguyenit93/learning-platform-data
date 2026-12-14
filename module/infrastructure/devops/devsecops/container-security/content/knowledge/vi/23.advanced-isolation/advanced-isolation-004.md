# RuntimeClass và lựa chọn runtime cho workload

> **Chương:** Cách ly nâng cao  
> **Bài học:** RuntimeClass và lựa chọn runtime cho workload  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container từ build, kiểm tra image/CVE/SBOM và registry đến giới hạn quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này đặt câu hỏi: **workload nào nên dùng runtime mặc định, workload nào cần sandbox với ranh giới cách ly bổ sung, và làm sao chứng minh sự lựa chọn ấy có hiệu lực?**

## 1. Tình huống: hai workload không cùng mức tin cậy

Một cụm Kubernetes chạy cả `orders-api` (mã ứng dụng do tổ chức xây dựng, được review và ký image) và `code-runner` (nhận code do người dùng bên ngoài gửi). Nếu cả hai chạy bằng OCI runtime thông thường dựa trên Linux namespaces/cgroups và cùng chia sẻ host kernel, hậu quả của một lỗi kernel/runtime có thể lớn hơn mức nhóm bảo mật chấp nhận đối với `code-runner`.

Nhóm hạ tầng xem xét gVisor hoặc Kata Containers để tạo một **ranh giới cách ly bổ sung** cho các Pod chạy code không đáng tin. Họ tạo một đối tượng Kubernetes tên `RuntimeClass` và cho rằng từ thời điểm đó mọi Pod dùng tên này đã được bảo vệ. Đây là suy luận nguy hiểm: **RuntimeClass là cơ chế chọn một runtime handler; nó không cài runtime, không vá node và không thay thế Pod Security/RBAC.**

Muốn bảo vệ thực sự phải có một chuỗi liên tục:

1. CRI implementation trên **đúng node** được cấu hình handler tương ứng với sandbox runtime.
2. RuntimeClass trong API có `handler` đúng, cùng ràng buộc scheduling đến node có handler.
3. PodSpec thật chứa `runtimeClassName` cần thiết; admission không cho workload nhạy cảm né tránh.
4. Kubelet tạo Pod sandbox bằng handler đã khai báo và runtime thực tế đủ khỏe, tương thích workload.
5. Pod vẫn áp least privilege, network isolation, Secret controls, image trust và runtime monitoring.

**Kết luận đầu tiên:** “Có RuntimeClass object” là bằng chứng cấu hình ở API, **chưa phải bằng chứng** workload đang chạy trong VM sandbox hoặc user-space-kernel sandbox.

### Mục tiêu học tập

Sau bài, người học có thể:

- Phân biệt Kubernetes RuntimeClass, CRI runtime handler, OCI runtime, containerd/CRI-O, kubelet và Linux kernel.
- So sánh runtime thông thường (ví dụ runc), user-space-kernel sandbox (gVisor/runsc) và VM-backed sandbox (Kata Containers) theo ranh giới bảo vệ và chi phí vận hành.
- Giải thích cách `spec.runtimeClassName` chọn runtime ở mức **Pod**, không phải ở mỗi container.
- Đọc và thiết kế các trường `handler`, `scheduling.nodeSelector`, `tolerations` và `overhead.podFixed`.
- Phân biệt cấu hình một RuntimeClass với việc cài đặt/kiểm chứng runtime trên từng node.
- Thiết kế policy buộc nhóm workload có rủi ro cao dùng runtime thích hợp, chặn bypass và runtime fallback ngoài ý muốn.
- Thực hành inventory RuntimeClass/nodes, tạo Pod mặc định an toàn và kiểm tra hành vi Kubernetes bằng các phép thử dương/âm.
- Chuẩn bị một bài thử sandbox **tùy chọn** trên cluster lab đã có runtime được phê duyệt, không cài runtime hoặc sửa cấu hình node trong bài học.
- Tính tác động của Pod overhead và kiểm tra khả năng tương thích filesystem, network, CNI, CSI, eBPF, monitoring và debug.
- Lập quy trình rollout, canary, incident response và rollback khi sandbox gây lỗi hoặc thiếu lớp cô lập kỳ vọng.

**Điều kiện:** biết Kubernetes Pods, namespaces, ServiceAccounts, securityContext, containers và khái niệm Linux namespaces. Có `kubectl` và một cluster **thử nghiệm**; lab mặc định không cần cài gVisor/Kata. Phần quan sát CRI/node hoặc chạy runtime thay thế chỉ dành cho operator đã được phê duyệt.

## 2. Runtime là gì và có bao nhiêu tầng?

Từ “runtime” thường chỉ nhiều thành phần khác nhau. Sơ đồ sau thể hiện luồng quyết định khi Kubernetes tạo Pod:

```mermaid
flowchart TD
    M["Pod manifest: runtimeClassName"] --> A["kube-apiserver: authn/authz/admission"]
    RC["RuntimeClass cluster-scoped: handler + scheduling + overhead"] --> A
    A --> S["kube-scheduler: chọn node hỗ trợ handler"]
    S --> K["kubelet trên node được chọn"]
    K -->|"CRI RuntimeHandler"| C["CRI implementation: containerd hoặc CRI-O"]
    C --> H{"Runtime handler đã cấu hình?"}
    H -->|"Runtime Linux thông thường"| O["OCI runtime như runc"]
    H -->|"User-space kernel sandbox"| G["gVisor/runsc + Sentry"]
    H -->|"VM-backed sandbox"| V["Kata + VMM + guest kernel"]
    O --> N["Process dùng host kernel"]
    G --> N
    V --> B["Process dùng guest kernel; host bảo vệ VM"]
```

**Các thuật ngữ:**

| Tầng | Chức năng | Có phải runtimeClassName? |
| --- | --- | --- |
| Kubernetes API `RuntimeClass` | Tên và metadata của cấu hình runtime có thể chọn | **Không**; RuntimeClass là object |
| Pod field `spec.runtimeClassName` | Tham chiếu đến một RuntimeClass | **Có**; trường của Pod |
| Runtime handler | Tên runtime configuration mà kubelet truyền qua CRI | Không; nằm trong `RuntimeClass.handler` |
| CRI | Giao diện kubelet với container runtime trên node | Không; ví dụ containerd CRI/CRI-O |
| OCI runtime | Công cụ thực thi lifecycle container theo OCI | Không; ví dụ runc/runsc/Kata runtime integration |
| Sandbox implementation | Namespaces, user-space kernel hoặc VM | Không; là ranh giới cô lập thực tế |
| Kubelet/node OS | Quản lý Pod trên node và gọi CRI | Không; thành phần có quyền cao |
| CNI/CSI | Network/storage integration | Không; vẫn phải tương thích runtime được chọn |

**Một Pod có thể có nhiều containers nhưng chia sẻ một lựa chọn runtimeClassName.** Nếu cần runtime cách ly khác cho từng thành phần có mức tin cậy khác nhau, cần cân nhắc tách thành nhiều Pod/service với chính sách networking và identity độc lập.

## 3. Điều RuntimeClass làm được và không làm được

RuntimeClass là API resource thuộc `node.k8s.io/v1`, **cluster-scoped**, không nằm trong namespace.

Nó cung cấp ba nhóm thông tin chính:

1. `handler`: tên runtime configuration đã được CRI hỗ trợ trên node.
2. `scheduling`: tùy chọn bổ sung `nodeSelector` và `tolerations` để scheduler đưa Pod đến các node thích hợp.
3. `overhead`: tùy chọn định lượng overhead cố định của môi trường chạy Pod.

### 3.1. RuntimeClass **không** tự thực hiện

- Không cài `runsc`, Kata runtime, VMM, kernel guest hay cấu hình containerd/CRI-O.
- Không bật hardware virtualization hoặc tạo pool node VM sandbox.
- Không tự bắt mọi Pod dùng sandbox runtime; Pod không có `runtimeClassName` thường dùng default runtime handler.
- Không thay RBAC, Pod Security Admission, seccomp, Linux capabilities, Secret/reference policy hoặc NetworkPolicy.
- Không bảo đảm runtime được chọn tương thích image, syscalls, storage/network drivers hoặc sidecars.
- Không chứng minh đã dùng đúng handler ở node chỉ vì API nhận `runtimeClassName`.
- Không bảo đảm sandbox không có lỗ hổng, không lộ credentials hoặc chặn mọi side-channel attack.

RuntimeClass phù hợp với **runtime selection**, nhưng chính sách bảo mật phải quyết định **ai được chọn class nào, ở đâu, và kết quả nào được cho phép lên production**.

## 4. Cú pháp RuntimeClass tối thiểu

Ví dụ định nghĩa **chỉ để đọc**, không áp dụng vào cluster nếu chưa cài handler:

```yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandbox-lab
handler: sandbox-runtime
```

Trong đó:

- `metadata.name: sandbox-lab` là tên mà Pod tham chiếu ở `spec.runtimeClassName`.
- `handler: sandbox-runtime` là tên runtime handler **đã được cấu hình ở CRI trên node**.
- Tên RuntimeClass và handler **không buộc trùng nhau**, nhưng nên đặt rõ ràng để tránh nhầm.
- `handler` là tên configuration, không phải địa chỉ registry và không phải tên Pod/namespace.
- Người tạo/sửa/xóa RuntimeClass cần quyền quản trị cluster và quy trình change control.

Từ phía Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sample-sandbox
  namespace: isolated-workloads
spec:
  runtimeClassName: sandbox-lab
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_DIGEST
```

Đoạn Pod này chưa đầy đủ để triển khai: namespace/image phải tồn tại, thiếu hardening/resource settings. **Không áp dụng trực tiếp** nếu class không có handler được cài thật. RuntimeClass không tạo sandbox runtime chỉ bằng YAML.

## 5. RuntimeClass và các runtime phổ biến

Ba hướng cần phân biệt:

| Hướng | Ví dụ | Ranh giới chính | Đổi lại |
| --- | --- | --- | --- |
| **Host-kernel containers** | runc qua containerd/CRI-O | Linux namespaces, cgroups, capabilities, seccomp, LSM; containers chia sẻ host kernel | Nhanh, tương thích rộng, footprint nhỏ; phụ thuộc kernel isolation |
| **User-space-kernel sandbox** | gVisor với runsc/Sentry | Phần lớn syscall/app-kernel interactions được xử lý bởi application kernel trong userspace; host boundary giảm trực tiếp tiếp xúc syscall | Có thể phát sinh thiếu tương thích syscall/proc/sys, I/O và network overhead |
| **VM-backed sandbox** | Kata Containers | KVM/hypervisor/VMM và guest kernel tách workload khỏi host kernel | Guest/VM overhead, startup/resources, networking/storage/VMM complexity |

**Không có runtime tốt nhất cho mọi workload.** Với code nội bộ đã được kiểm soát và độ trễ cực nhạy, runc + hardening tốt có thể phù hợp. Với code do bên ngoài cung cấp và multi-tenancy không tin cậy, sandbox bổ sung có thể hợp lý. Với phần mềm yêu cầu host devices, eBPF, FUSE, kernel extensions hoặc GPU, cần xác thực tương thích rất kỹ trước khi chuyển sang gVisor/Kata.

### 5.1. Phân biệt containerd/CRI-O và runc/runsc

Containerd hoặc CRI-O là CRI implementation/lifecycle manager tương tác với kubelet. runc/runsc/Kata là các runtime implementations được gọi hoặc tích hợp qua runtime handlers thích hợp.

Không nói “chuyển Kubernetes từ containerd sang Kata” như thể Kata nhất thiết thay thế toàn bộ CRI: một node có thể vẫn chạy containerd nhưng hỗ trợ thêm handler Kata hoặc gVisor. Danh sách handler và cách cài phụ thuộc **CRI version, distribution, runtime version**.

## 6. Host-kernel runtime thông thường: ưu điểm và giới hạn

Trong mô hình mặc định với runc, process container chạy dựa trên host Linux kernel, được giới hạn bằng namespaces, cgroups, capabilities, seccomp/LSM và mount/network permissions.

**Lợi ích:**

- Thời gian khởi động và overhead thường thấp.
- Khả năng tương thích syscall và Linux tooling rộng.
- Dễ tích hợp logging, CNI/CSI, monitoring, debug và network services.
- Hoạt động với nhiều workload được hỗ trợ bởi distribution.

**Rủi ro chính:**

- Container chia sẻ host kernel; lỗi kernel/runtime hoặc cấu hình sai quyền host có thể ảnh hưởng tới các workloads khác.
- Privileged containers, hostPath, hostPID/hostNetwork, runtime sockets và các capabilities nguy hiểm làm yếu ranh giới.
- Việc dùng UID 0 trong container không nhất thiết là host root, nhưng vẫn là một quyền nhạy cảm trong threat model.
- Nếu root trên node/CRI credentials bị chiếm, runtime class của app không được coi là ranh giới bảo vệ mọi bí mật trên node.

**Baseline hợp lý:** non-root, `allowPrivilegeEscalation: false`, drop ALL capabilities, seccomp RuntimeDefault, LSM, read-only rootfs khi phù hợp, Secret access và egress policy hẹp, image digest đáng tin.

## 7. gVisor: user-space application kernel

gVisor sử dụng thành phần **Sentry** để triển khai nhiều cơ chế kernel/API Linux trong userspace, giới hạn việc application directly điều khiển host kernel. gVisor cũng có các thành phần hỗ trợ như Gofer để trung gian truy cập filesystem trong một số mô hình. gVisor **không phải** một hypervisor VM đầy đủ chỉ vì nó được gọi là sandbox runtime.

Điều cần đánh giá:

- Hỗ trợ syscalls, `/proc`, `/sys`, ptrace, network features và filesystem behavior mà ứng dụng thật sự cần.
- Hiệu suất syscall-heavy, filesystem I/O và networking theo workload.
- Tích hợp với containerd/CRI-O handler và image/runtime platform.
- Logging, tracing, memory accounting, metrics và khả năng debug qua công cụ được hỗ trợ.
- Tác động tới workload cần eBPF, đặc tính kernel riêng, FUSE hoặc device access.

**Một runtime không hỗ trợ syscall không phải vì thế “không an toàn”;** đó có thể là một điểm bất tương thích phải xử lý ở cấp kiến trúc. Không vô hiệu hóa sandbox chỉ để bỏ qua `ENOSYS`/`EPERM` mà không đánh giá rủi ro.

### 7.1. Ranh giới không tuyệt đối

- gVisor bản thân vẫn là software và có thể có lỗi bảo mật.
- Host runtime, containerd/CRI, kubelet và node control plane vẫn là trust dependencies.
- Các đường host mounts/devices/network được phơi bày có thể mở lối tới dữ liệu không nên cấp.
- Sandbox không chặn mã độc **đã được cấp credential hợp lệ** gọi API ngoài qua network.
- gVisor có thể có chế độ/platform/config khác nhau; không suy từ tên RuntimeClass rằng mọi sandbox instance có cùng mức bảo vệ.

**Không coi runsc như thay thế cho validation của user code, giới hạn resource, network egress và credential issuance.**

## 8. Kata Containers: sandbox dựa trên máy ảo nhẹ

Kata Containers thường sử dụng hypervisor/VMM và **guest Linux kernel** để chạy workloads trong một sandbox VM ở mức Pod khi tích hợp qua Kubernetes. Nó thêm một lớp bảo vệ giữa process guest với host kernel, bên cạnh các Linux controls.

```mermaid
flowchart LR
    K["kubelet"] --> C["containerd / CRI-O"]
    C --> S["Kata shim / runtime handler"]
    S --> V["VMM / lightweight VM"]
    V --> G["Guest Linux kernel"]
    G --> P["App + sidecars trong Pod sandbox"]
    C -. "Host resources/control" .-> H["Host kernel / node"]
    V --> H
```

Kata có thể hỗ trợ nhiều VMM/hypervisor/guest modes theo phiên bản/triển khai; một tên class chung không nói chính xác hypervisor nào được sử dụng. Bản thân Kata cũng phải được bảo trì, vá và cấu hình guest image, VMM, shim, agent, memory, vCPU cùng device/network integration.

### 8.1. Mức tin cậy của VM-backed sandbox

VM boundary có thể phù hợp với các workloads không đáng tin hoặc yêu cầu tách kernel. Nhưng **không đồng nghĩa confidential computing** hoặc bảo mật tuyệt đối:

- VM isolation không tự mã hóa dữ liệu trong memory khỏi host admin.
- Không có remote attestation/confidential computing nếu platform không cung cấp/không cấu hình phù hợp.
- Host hypervisor/VMM, guest agent, image/firmware, virtio devices và CI/K8s control plane vẫn thuộc trust model.
- Nếu ứng dụng có quyền đọc Secret được mount vào guest, Secret vẫn có thể bị exfiltrate.
- Các host mounts hoặc passthrough devices có thể làm suy yếu mô hình cách ly.

**Kết luận:** Kata là một lựa chọn mạnh để tách guest/host kernel, không phải lý do để bỏ Pod securityContext, image signing, network/Secret policies hoặc node hardening.

## 9. Chọn runtime theo threat model, không theo “nhãn an toàn”

Bắt đầu từ tài sản và khả năng tấn công:

1. Ai cung cấp image/code? Dev team, vendor, khách hàng, cộng đồng, CI sinh động?
2. Nếu process bị RCE, những Secrets/data/network endpoints nào có thể bị truy cập?
3. Các tenants có tin cậy nhau không; cần cách ly kernel hoặc node/cluster riêng?
4. Người quản trị cluster/node có nằm trong trust boundary được chấp nhận không?
5. Workload cần syscalls, GPU, privileged driver, FUSE/eBPF, network/storage features gì?
6. Startup latency, CPU/memory overhead, throughput và density có giới hạn nào?
7. Khi runtime hỏng, có được fallback sang runtime kém cách ly hơn không?
8. Có khả năng audit, monitoring, patch và rollback runtime không?

### 9.1. Ma trận chọn runtime minh họa

| Workload | Nguy cơ nổi bật | Điểm khởi đầu hợp lý | Điều phải kiểm chứng |
| --- | --- | --- | --- |
| API nội bộ đã ký image, mã được review | Bug ứng dụng, credential leak | Runtime mặc định đã harden | PSS Restricted, RBAC/egress, image trust |
| Chạy code khách hàng/chưa tin cậy | RCE, kernel attack surface, noisy neighbors | gVisor hoặc Kata; cân nhắc node/cluster riêng | Sandbox tương thích, không fallback, quotas và network egress |
| Job giải mã dữ liệu nhạy cảm | Exfiltration, shared node, key management | Sandbox VM/cluster riêng theo risk | Key issuance, guest/host trust, storage encryption |
| Build/test plugin bên thứ ba | Untrusted dependencies, build scripts | Sandbox + builder isolation | Network/registry scopes, cache isolation, file mounts |
| Agent quan sát node | Host privileges, kernel instrumentation | Runtime/node plugin đã review; thường không phù hợp với general-purpose sandbox | Admission exception rất hẹp, node pool riêng |
| Database đòi hỏi storage/kernel features đặc biệt | Latency, I/O, filesystem semantics | Runtime tương thích đã harden | CSI/PV, syscall support, benchmark, disaster recovery |
| GPU/accelerator worker | Device passthrough, driver/kernel | Runtime + VMM hỗ trợ hardware cụ thể | Guest drivers, IOMMU, security tradeoffs |
| Giao dịch latency-sensitive | Startup/tail latency và throughput | Benchmark runc/gVisor/Kata trên workload thật | SLO, scale, overhead, isolation requirements |

**Đây là khung quyết định, không phải bảng xếp hạng bảo mật bất biến.** Một cấu hình VM lỗi thời có thể rủi ro hơn một cấu hình Linux runtime được vá và harden tốt; việc chọn class luôn gắn với version, cấu hình và vận hành.

## 10. So sánh ba ranh giới bảo vệ

| Tiêu chí | Host kernel (runc) | gVisor (runsc) | Kata (VM-backed) |
| --- | --- | --- | --- |
| Kernel xử lý syscall ứng dụng | Host Linux kernel | Application kernel Sentry; host interactions có trung gian | Guest Linux kernel |
| Cách ly khỏi host kernel | Namespaces/LSM/seccomp và kernel mechanisms | Giảm trực tiếp host syscall surface | Ranh giới VM/hypervisor |
| Guest kernel riêng | Không | Không phải VM Linux guest truyền thống | Có |
| Hardware virtualization bắt buộc | Không | Không nhất thiết | Thường cần theo hypervisor/VMM |
| Chi phí startup/memory | Thường thấp | Phụ thuộc workload/platform | Có thể cao hơn do VM/guest |
| Khả năng tương thích syscalls | Rộng nhất trên host | Cần test vì application kernel không implement mọi thứ | Cần test guest/device/network/storage |
| Pod/CRI integration | Phổ biến | Phụ thuộc handler/plugin | Phụ thuộc handler/VMM/guest config |
| Chống đọc Secret đã mount | **Không** | **Không** | **Không** |
| Thay RBAC/PSS | Không | Không | Không |
| Cần quản lý patch | Host kernel + runtime | Host + gVisor + CRI | Host/VMM + guest kernel + Kata + CRI |

**Hãy đánh giá đường tấn công cụ thể**, thay vì diễn dịch “sandbox = không thể trốn container”.

## 11. Handler được cài ở node nào?

RuntimeClass resource được lưu ở Kubernetes API, nhưng runtime handler thường được **cấu hình riêng trên từng node**:

- Trên containerd, runtime configurations được khai báo theo version/tổ chức file cấu hình containerd thực tế.
- Trên CRI-O, runtime handlers tương ứng nằm trong cấu hình CRI-O.
- gVisor thường cần `runsc`/shim hoặc integration tương ứng.
- Kata cần các thành phần runtime/shim, VMM, kernel/guest image và thiết lập phần cứng phù hợp.

**Không dùng một đoạn config từ tutorial containerd 1.x để ghi đè node containerd 2.x.** Cấu trúc plugin/config và runtime packaging thay đổi theo phiên bản và distribution. Đây là trách nhiệm của node/platform operator và cần quy trình bảo trì/rollback.

### 11.1. Quy trình setup ở mức thiết kế

1. Kiểm tra CRI version, kernel, architecture, virtualization support và policies của node pool.
2. Cài runtime/handler trên **node thử nghiệm riêng** theo tài liệu version chính xác.
3. Kiểm tra runtime binary/shim, CRI configuration, permissions, service health, sandbox creation.
4. Gán nhãn node **bằng tài khoản quản trị**, không tự để tenant/kubelet tùy sửa nhãn tin cậy.
5. Chỉ sau khi handler hoạt động mới tạo RuntimeClass trỏ tới handler đó.
6. Tạo Pod canary và đối chiếu API state, CRI sandbox, node identity, runtime process/guest evidence.
7. Canary network/storage/Secret/security/performance workloads; có rollback.
8. Bật policy để buộc workload nhạy cảm chỉ dùng handler đã xác minh.

Bài học không cài runtime lên node hay thay file cấu hình hệ thống; lab chỉ đọc trạng thái và dùng RuntimeClass **nếu đã được cài hợp lệ**.

## 12. RuntimeClass scheduling: đảm bảo Pod đến đúng node

Nếu cluster có node pools khác nhau, không thể giả định mọi node có cùng runtime handler. RuntimeClass hỗ trợ:

- `scheduling.nodeSelector`: yêu cầu node mang labels mô tả khả năng chạy class.
- `scheduling.tolerations`: cho phép Pod chịu các taints tương ứng; **toleration không tự buộc Pod chọn node đó**.
- Scheduling constraints của RuntimeClass được kết hợp với các constraints Pod theo cơ chế admission/scheduler.

Ví dụ operator-only:

```yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandbox-vm
handler: sandbox-vm
scheduling:
  nodeSelector:
    security.example.com/runtime-handler: sandbox-vm
  tolerations:
    - key: sandbox-runtime
      operator: Equal
      value: sandbox-vm
      effect: NoSchedule
```

**Ý nghĩa:** Pod tham chiếu `runtimeClassName: sandbox-vm` chỉ có thể được scheduler đặt lên node phù hợp label yêu cầu; toleration giúp Pod đủ điều kiện chạy trên node pool có taint `sandbox-runtime=sandbox-vm:NoSchedule`.

**Điểm an ninh quan trọng:**

- Node label không tự chứng minh handler tồn tại hoặc đã được cài đúng.
- Người được phép sửa labels có thể gây spoofing/misplacement; quản lý trust của labels theo chính sách node registration/NodeRestriction.
- Một toleration chỉ mở rộng các node có thể chấp nhận Pod; nó không bảo đảm node thật sự hỗ trợ sandbox nếu không có selector đúng.
- Pod `nodeName` trực tiếp có thể vượt qua scheduler thông thường; admission policy cần hạn chế thao tác bypass quan trọng trong môi trường đa tenant.
- Nếu Pod có nodeSelector mâu thuẫn với RuntimeClass nodeSelector, admission có thể từ chối; không coi Pending lúc nào cũng là lỗi handler.
- Taints `NoSchedule` không tự trục xuất Pods đã chạy; kiểm soát placement cần xem cả lifecycle.

### 12.1. Thiết kế node pool nhạy cảm

Với workloads không tin cậy, có thể xây node pool riêng cho sandbox, hạn chế runtime handlers được cài, taint node và gắn label do admin kiểm soát. Đừng đặt worker chứa credentials cực kỳ nhạy cảm cạnh workloads không tin cậy chỉ vì mỗi Pod đã dùng RuntimeClass khác.

**Bảo vệ node vẫn thiết yếu**: kubelet, CRI socket, host filesystem, kernel, hypervisor và image cache có mức tin cậy cao hơn process Pod.

## 13. Pod Overhead: tính tài nguyên của sandbox

Một sandbox có chi phí ngoài requests của các container: VMM, guest kernel, shim/sandbox processes hoặc metadata của Pod. Kubernetes có thể dùng:

```yaml
overhead:
  podFixed:
    cpu: "150m"
    memory: "128Mi"
```

Đây là **số minh họa**, không phải overhead mặc định hay benchmark cho Kata/gVisor. Đặt trị số dựa trên đo đạc của runtime, version, workload và node pool.

### 13.1. Công thức đơn giản

Với Pod chỉ có hai app containers chạy đồng thời:

- Container A requests: 100m CPU, 64Mi memory.
- Container B requests: 100m CPU, 64Mi memory.
- RuntimeClass podFixed overhead: 150m CPU, 128Mi memory.

Scheduler tính tổng tương đương:

```text
CPU request for placement = 100m + 100m + 150m = 350m
Memory request for placement = 64Mi + 64Mi + 128Mi = 256Mi
```

Đối với init containers, resource accounting **không phải** chỉ cộng mọi request; Kubernetes có các quy tắc resource sharing và effective requests riêng. Không áp công thức hai-app-container này để tính mọi loại Pod.

### 13.2. Overhead ảnh hưởng gì?

- Scheduling capacity: Pod cần đủ resources cho application requests **và** overhead.
- ResourceQuota: quota có thể tính cả overhead phù hợp cơ chế Kubernetes.
- Pod cgroup/eviction accounting: kubelet xét overhead trong các phép tính tương ứng.
- Bin packing và số Pod trên mỗi node: underestimate overhead có thể gây pressure/OOM/eviction; overestimate gây lãng phí.
- Scaling và SLO: memory/CPU startup, cold start, jitter và resource pressure của VM cần đo.

**Overhead không phải một hard security boundary** và không tạo tài nguyên thực. Cấu hình value lớn hoặc nhỏ không làm VMM sử dụng đúng lượng đó; nó là metadata accounting cần được đo và xem lại.

## 14. RuntimeClass minh họa đầy đủ: chỉ dùng khi operator đã chuẩn bị runtime

```yaml
# CHỈ ĐỂ REVIEW. KHÔNG kubectl apply nếu CRI handler chưa sẵn sàng.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandbox-vm
  labels:
    security.example.com/isolation-tier: sandbox
handler: sandbox-vm
overhead:
  podFixed:
    cpu: "150m"
    memory: "128Mi"
scheduling:
  nodeSelector:
    security.example.com/runtime-handler: sandbox-vm
  tolerations:
    - key: sandbox-runtime
      operator: Equal
      value: sandbox-vm
      effect: NoSchedule
```

**Kiểm tra trước khi triển khai bởi operator:**

- Tên handler chính xác có tồn tại trong cấu hình CRI của mọi node được chọn?
- Mức overhead có cơ sở đo đạc?
- Node label do ai cấp, ai có quyền sửa, có được hạn chế bởi NodeRestriction/policy không?
- Toleration có mở quyền chạy ở node khác hay không?
- Namespace/ServiceAccount nào được dùng RuntimeClass này theo admission rules?
- Có policy chặn đổi runtimeClassName sang default trong Deployment?
- Sidecars, PVC/CSI, CNI, logging, runtime monitoring có tương thích sandbox không?
- Có kế hoạch canary và rollback không hạ security tier của workload không tin cậy?

## 15. Pod dùng RuntimeClass và Pod hardening phải đi cùng nhau

Mẫu Pod **hợp lệ về cấu trúc** nhưng chỉ chạy được khi class, namespace, image và node đã được chuẩn bị:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-demo
  namespace: runtimeclass-lab
  labels:
    app: sandbox-demo
spec:
  runtimeClassName: sandbox-vm
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo 'sandbox demo started'; sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Đừng ghi trực tiếp `spec.overhead` vào Pod manifest này** khi RuntimeClass admission đang quản lý overhead; Kubernetes có thể tự điền overhead từ RuntimeClass và từ chối Pod nếu người gửi đã đặt trường theo cách không được hỗ trợ.

Các trường hardening vẫn cần vì VM/gVisor sandbox **không ngăn app đọc credentials do chính workload sở hữu**, không phân quyền ServiceAccount, không giới hạn egress và không bảo đảm image sạch CVE.

## 16. Bảo vệ việc lựa chọn runtime bằng admission policy

Một nguy cơ quan trọng: class sandbox đã cài nhưng developer có thể xóa `runtimeClassName` và vô tình/được phép chạy code untrusted trên default runtime.

Giải pháp không phải “yêu cầu mọi người nhớ ghi class”, mà là **enforce policy** trên các workloads/namespace nhạy cảm:

- Namespace `untrusted-code` bắt buộc dùng một tập RuntimeClass đã được phê duyệt.
- Mọi Pod được tạo bởi Deployment, Job, CronJob, ReplicaSet và automation phải đạt rule khi admission Pod.
- Chỉ nhóm platform admin được sửa RuntimeClass, handler mappings, node pool labels và policy exceptions.
- Không cấp quyền thay namespace labels, webhook bindings hoặc admission policy cho CI/user thường.
- Ngăn bypass qua Pod trực tiếp, controller tạo Pod, privileged debug, hostPath/runtime sockets và nodeName nếu threat model yêu cầu.
- Dùng deny/fail-closed behavior phù hợp với HA và recovery plan; quan sát runtime class mismatch.
- Review các workload không thể chạy trong sandbox và cách ly ở cluster/node khác thay vì tự fallback.

### 16.1. Ví dụ policy khái niệm

```yaml
# KHÁI NIỆM, không phải Kubernetes API object triển khai trực tiếp.
scope:
  namespace: untrusted-code
  podLabels:
    security.example.com/trust-tier: untrusted
allowRuntimeClasses:
  - sandbox-vm
  - sandbox-userspace
deny:
  - runtimeClassNameMissing: true
  - runtimeClassNameNotApproved: true
  - hostPID: true
  - hostNetwork: true
  - privileged: true
  - runtimeSocketMount: true
exception:
  approvers: ["platform-security"]
  requiresTicket: true
  expires: true
```

Chỉ dựa vào **label do chính tenant có thể đặt hoặc bỏ** là yếu: người tạo Pod có thể tự gỡ `trust-tier=untrusted`. Dùng namespace/ServiceAccount/owner trust được kiểm soát cùng policy, và kiểm tra cả các container khác nhau/mutation.

### 16.2. Pod Security Admission không chọn runtime thay bạn

PSS Baseline/Restricted giới hạn các đặc quyền container. PSS **không** buộc Pod dùng gVisor hay Kata. Cần cơ chế admission riêng (ví dụ ValidatingAdmissionPolicy/CEL, Kyverno, Gatekeeper hoặc webhook) nếu runtime selection là yêu cầu bảo mật.

**Không coi RuntimeClass label như một chứng chỉ an ninh**. Kiểm tra handler thực tế, runtime version và policy binding.

## 17. RuntimeClass là lựa chọn ở mức Pod, không phải per-container

Trong Pod có app, initContainer, sidecar và ephemeral debug container, toàn bộ Pod gắn với một sandbox runtime selection. Điều này có hai hệ quả:

1. Một sidecar có yêu cầu kernel/syscall đặc biệt có thể khiến cả Pod không chạy được trên runtime mới.
2. Nếu app không tin cậy nhưng sidecar có nhiều credentials, đặt chúng cùng Pod có thể làm giảm hiệu quả ranh giới dữ liệu, dù runtime bảo vệ tốt hơn khỏi host.

**Tách theo trust boundary:** nếu một thành phần phải có access tới Secrets và thành phần khác xử lý untrusted code, cân nhắc tách Pods, dùng network/mTLS/identity authorization. VM sandbox không chia quyền filesystem giữa containers theo ý muốn nếu bạn mount chung volume.

### 17.1. Init/ephemeral/sidecar lifecycle

Khi thử compatibility:

- Init containers cần chạy thành công trước app.
- Native sidecars (được biểu diễn qua initContainers với restartPolicy phù hợp ở phiên bản hỗ trợ) phải được test.
- Ephemeral debug containers có thể không tương thích cách sandbox xử lý namespaces/process visibility.
- Service mesh sidecars cần kiểm tra iptables, eBPF/TPROXY, redirecting traffic và mTLS handshake trên runtime mới.
- Logging/tracing agents bên trong Pod hoặc node có thể thay đổi dữ liệu quan sát được qua sandbox boundary.

Không mặc định mọi lệnh `kubectl exec`/`debug` có cùng behavior như runc; ghi rõ khả năng và giới hạn hỗ trợ của runtime.

## 18. Compatibility checklist trước khi chuyển workload

| Hạng mục | Kiểm thử tối thiểu | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Syscalls/ABI | Start, làm việc thực, negative syscall tests nếu phù hợp | App lỗi ENOSYS/EPERM |
| CPU/memory | Startup, steady state, peak, OOM, p95/p99 latency | Capacity tính thiếu, SLO fail |
| DNS/network | ClusterIP, egress, mTLS, NetworkPolicy, IPv4/IPv6 | Timeouts, DNS failure hoặc policy bypass |
| CNI/service mesh | Sidecar init, redirect, proxy health, traffic policy | Interception/egress sai |
| Storage | emptyDir, Secret/ConfigMap projection, CSI/PVC mount, fsync | Data loss, permission lỗi, throughput kém |
| SecurityContext | non-root, drop ALL, APE=false, seccomp/LSM | Runtime không enforce giống kỳ vọng |
| Secrets/workload identity | SA token projection, KMS/CSI, credential TTL | Credential leak hoặc app không auth |
| Logs/metrics/tracing | stdout, events, metrics, debug/tracing | Blind spots khi xảy ra sự cố |
| Graceful termination | SIGTERM, preStop, drain, restart | Data corruption, request loss |
| Node failure | Node reboot, CRI restart, sandbox teardown | Stuck Pods/orphans hoặc mất phục hồi |
| Image formats | Registry pull, multi-arch layers, image digests | Pull/execute mismatch |
| Host devices | GPU, FUSE, PCI, eBPF, ptrace, sysfs, /dev | Incompatibility hoặc giảm isolation |
| Backup/restore | PVC consistency, app restart, disaster recovery | Dữ liệu không khôi phục được |
| Audit/forensics | Runtime handler evidence, logs, events | Không xác minh được ranh giới thực |

Một Pod `Ready` chỉ chứng minh readiness probe/condition ở mức thiết kế ứng dụng; nó **không** chứng minh tất cả bảo đảm bảo mật hoặc performance.

## 19. Lab A — Inventory runtime trên cluster: chỉ đọc

**Mục tiêu:** phân biệt RuntimeClass objects với node runtime reality, xác định class nào đã có và trường scheduling/overhead nào được khai báo.

**Điều kiện:** dùng cluster lab hoặc quyền chỉ đọc đã được cấp. Không cần tạo/sửa RuntimeClass hay node. Một số lệnh cần quyền `get/list runtimeclasses` hoặc `get nodes`; nếu bị từ chối, ghi `NOT_RUN: insufficient read permissions`, không xin cluster-admin chỉ để làm lab.

### Bước 1 — Kiểm tra context và RuntimeClasses hiện có

```bash
kubectl config current-context
kubectl cluster-info

kubectl get runtimeclasses

kubectl get runtimeclasses \
  -o custom-columns=NAME:.metadata.name,HANDLER:.handler,CPU:.overhead.podFixed.cpu,MEMORY:.overhead.podFixed.memory
```

**Kỳ vọng:** lệnh có thể trả danh sách trống. Điều đó **không có nghĩa** cluster không chạy container — Pod không có `runtimeClassName` dùng default runtime handler. Một danh sách có class `sandbox-*` cũng chưa chứng minh handler đã cài trên mọi node.

### Bước 2 — Xem metadata của một class đã tồn tại

Chỉ thực hiện khi operator cho phép xem class, thay `EXISTING_CLASS` bằng tên thực từ lệnh trước:

```bash
kubectl get runtimeclass EXISTING_CLASS -o yaml
```

Đọc:

- `handler` đã được khai báo.
- `scheduling.nodeSelector` và `tolerations` (nếu có).
- `overhead.podFixed` và đơn vị tài nguyên.
- Người sửa/cập nhật object theo audit hoặc GitOps metadata (nếu có).

**Không** in Secret hoặc chạy command trên node để có được output này.

### Bước 3 — Quan sát trạng thái node

```bash
kubectl get nodes -o wide

kubectl get nodes \
  -o custom-columns=NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.operatingSystem,ARCH:.status.nodeInfo.architecture
```

**Giới hạn:** `containerRuntimeVersion` thường cho biết containerd/CRI-O version, **không liệt kê mọi handler** và không xác nhận một Pod đã được tạo bằng runsc/Kata. Node labels có thể gợi ý pool, nhưng không chứng minh installation.

### Bước 4 — Lập bảng evidence

| Câu hỏi | Bằng chứng API | Mức kết luận |
| --- | --- | --- |
| RuntimeClass tồn tại? | `kubectl get runtimeclass` | Có/không ở control plane |
| Tên handler là gì? | Field `handler` | Config yêu cầu CRI handler này |
| Pod có bị giới hạn node? | `scheduling.nodeSelector` | Scheduler dự kiến lọc nodes |
| Overhead có được khai báo? | `overhead.podFixed` | Scheduler dự kiến cộng overhead |
| Handler đã cài tại node? | **Cần operator kiểm tra CRI/node** | Chưa thể kết luận chỉ từ RuntimeClass |
| Pod thực chạy ở runtime nào? | PodSpec + node/CRI/sandbox evidence | Chưa thể kết luận chỉ từ tên class |

Đây là điểm cuối của lab chỉ đọc. Không có node/CRI access thì ghi **UNKNOWN**, không suy diễn.

## 20. Lab B — Pod mặc định an toàn và quan sát RuntimeClass không được đặt

**Mục tiêu:** chạy **một Pod không khai báo runtimeClassName** ở namespace Restricted, xác minh behavior mặc định và hardening. Lab này không cần alternative runtime.

**Giới hạn an toàn:** chỉ tạo tài nguyên trên cluster lab với namespace do mình sở hữu. Không sửa namespace người khác, không tạo privileged Pod, không mount runtime socket hay hostPath. Image BusyBox chỉ là image demo; production cần pin digest và image trust.

### Bước 1 — Tạo namespace riêng

```bash
kubectl create namespace runtimeclass-lab

kubectl label namespace runtimeclass-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create pods -n runtimeclass-lab
kubectl get namespace runtimeclass-lab --show-labels
```

**Kỳ vọng:** user có quyền tạo Pod trong namespace riêng. Nếu không, dừng bài test tạo Pod; `Forbidden` do RBAC không phải bằng chứng sandbox policy. Nếu namespace đã tồn tại/thuộc team khác, không gắn labels; chọn tên khác và thay đồng bộ.

### Bước 2 — Tạo manifest Pod không dùng runtimeClassName

Lưu file `default-runtime-pod.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: default-runtime-demo
  namespace: runtimeclass-lab
  labels:
    app: default-runtime-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo 'default runtime demo'; sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Không có `runtimeClassName`: Kubernetes sẽ dùng default RuntimeHandler phù hợp với node/CRI configuration, **không phải luôn mặc định chính xác runc trên mọi distribution**.

### Bước 3 — Server-side dry-run rồi chạy thật trên cluster lab

```bash
kubectl apply --dry-run=server -f default-runtime-pod.yaml
kubectl apply -f default-runtime-pod.yaml

kubectl -n runtimeclass-lab wait \
  --for=condition=Ready pod/default-runtime-demo --timeout=120s

kubectl -n runtimeclass-lab get pod default-runtime-demo -o wide
```

Nếu Pod không Ready, kiểm tra scheduling, image pull, admission, node/CRI health và namespace policies khác. Không cấp privileged hoặc tắt seccomp để ép chạy.

### Bước 4 — Đọc PodSpec cuối và tiến trình

```bash
kubectl -n runtimeclass-lab get pod default-runtime-demo \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}{.spec.nodeName}{"\n"}{.spec.overhead}{"\n"}'

kubectl -n runtimeclass-lab exec default-runtime-demo -c app -- sh -c '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status
'
```

**Kỳ vọng:** runtimeClassName rỗng (nếu không có mutating policy tự đặt class), tên node có giá trị, `NoNewPrivs: 1`, effective capabilities phù hợp drop ALL. Nếu runtimeClassName khác rỗng, có thể cluster đã inject/chọn class qua admission; phải review policy thực tế.

**Không nên kết luận “Pod đang dùng runc” chỉ vì field rỗng.** Muốn biết runtime cụ thể, phải đối chiếu node/CRI evidence; một số distributions định nghĩa default runtime không giống nhau.

### Bước 5 — Negative test độc lập: Restricted vẫn chặn privileged

Tạo file `bad-privileged-dry-run.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: blocked-privileged
  namespace: runtimeclass-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Chỉ dry-run, tuyệt đối không tạo Pod privileged thật:**

```bash
kubectl apply --dry-run=server -f bad-privileged-dry-run.yaml
```

**Kỳ vọng:** nếu Pod Security Admission `enforce=restricted` có hiệu lực, server từ chối do `privileged: true`. Nếu lỗi chỉ vì không đủ quyền tạo Pod, YAML sai hoặc webhook timeout, kết quả **INCONCLUSIVE**, không phải policy PASS.

**Bài học:** RuntimeClass selection và Pod Security Admission là hai kiểm soát **bổ sung**, không thay nhau.

### Bước 6 — Dọn Pod lab sau khi kiểm tra

```bash
kubectl -n runtimeclass-lab delete pod default-runtime-demo \
  --ignore-not-found

# Không xóa namespace nếu còn dùng cho lab sandbox tùy chọn.
# Chỉ xóa namespace khi chính bạn tạo và không có tài nguyên khác:
# kubectl delete namespace runtimeclass-lab
```

Không xóa Pods/Namespaces của người khác hoặc chạy `kubectl delete pods --all`.

## 21. Lab C — Sandbox RuntimeClass đã có sẵn (tùy chọn, operator-approved)

**Mục tiêu:** so sánh default Pod với Pod dùng một RuntimeClass sandbox **đã được cài và xác minh bởi operator**. Nếu cluster không có runtime sandbox đã hỗ trợ, đánh dấu **SKIPPED: handler not available**, **không tự tạo RuntimeClass giả rồi chạy Pod**.

### 21.1. Tiền điều kiện bắt buộc

- Platform operator đã cài handler trên node pool, kiểm tra guest/runtime stack và CRI health.
- RuntimeClass tên `sandbox-vm` trong ví dụ **phải thực sự tồn tại**; nếu cluster có tên khác, thay nhất quán trong manifest.
- Node labels/scheduling/taints được kiểm tra để Pod có khả năng được đặt lên node đúng.
- RuntimeClass overhead được khai báo/đo đạc theo pool.
- Có permission trong namespace lab, network policy phù hợp và rollback plan.
- Đã xác nhận image BusyBox, seccomp, logging và namespace Restricted tương thích sandbox đó.

### Bước 1 — Kiểm tra class và scheduling

```bash
kubectl get runtimeclass sandbox-vm -o yaml

kubectl get nodes \
  -l security.example.com/runtime-handler=sandbox-vm -o wide
```

**Không được chạy các lệnh tiếp theo** nếu class không tồn tại hoặc node selector không có node đã verified. Tên/label ở đây chỉ là **quy ước ví dụ**, không phải tên Kubernetes tiêu chuẩn.

### Bước 2 — Tạo manifest sandbox trên cơ sở Pod harden

Sử dụng file `sandbox-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-runtime-demo
  namespace: runtimeclass-lab
  labels:
    app: sandbox-runtime-demo
spec:
  runtimeClassName: sandbox-vm
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo 'sandbox runtime demo'; sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Chỉ khi tất cả tiền điều kiện đạt:

```bash
kubectl apply --dry-run=server -f sandbox-pod.yaml
kubectl apply -f sandbox-pod.yaml

kubectl -n runtimeclass-lab wait \
  --for=condition=Ready pod/sandbox-runtime-demo --timeout=180s

kubectl -n runtimeclass-lab get pod sandbox-runtime-demo -o wide
```

Pod sandbox có thể cần thời gian start khác mặc định; đây là giới hạn test, không phải SLA hay chỉ số hiệu năng được suy ra từ tutorial.

### Bước 3 — Xác minh API state

```bash
kubectl -n runtimeclass-lab get pod sandbox-runtime-demo \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}{.spec.nodeName}{"\n"}{.spec.overhead}{"\n"}'

kubectl -n runtimeclass-lab describe pod sandbox-runtime-demo
```

**Kỳ vọng:** field `runtimeClassName` bằng class đã chọn; node thuộc pool hỗ trợ; overhead khớp RuntimeClass nếu được khai báo; Pod Ready. Nhưng các dấu hiệu trên **chưa đủ chứng minh** VMM/guest hay gVisor Sentry thật sự khởi chạy.

### Bước 4 — Node/CRI verification bởi operator (không bắt buộc cho học viên)

Operator dùng một **kênh quản trị node được phê duyệt**, không `kubectl debug node --privileged` tùy tiện:

```bash
# CÁC LỆNH THAM KHẢO read-only TẠI NODE LAB, OPERATOR-ONLY.
sudo crictl info
sudo crictl pods
# Sau khi xác định đúng sandbox ID từ Pod UID/name/namespace:
sudo crictl inspectp SANDBOX_ID
```

Kiểm tra CRI handler/runtime selected theo schema/version của CRI, runtime shim/VMM/Sentry/guest metadata/logs được phép. Tùy implementation, một lệnh `crictl inspectp` có thể **không hiển thị đủ** chi tiết để chứng minh mọi boundary; kết hợp thông tin node config, process/service metrics và runtime-specific observability.

**Không dùng `crictl rm/rmp/stopp` hoặc chỉnh containerd config khi đang kiểm thử production.**

### Bước 5 — Kiểm tra behavior trong Pod

```bash
kubectl -n runtimeclass-lab exec sandbox-runtime-demo -c app -- sh -c '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status
  printf "sandbox workload process reachable\n"
'

kubectl -n runtimeclass-lab logs sandbox-runtime-demo -c app --tail=10
```

Kỳ vọng app process hoạt động với UID 10001, output không chứa Secret, logs hoạt động và API debug trong phạm vi được phê duyệt. Sự hiện diện của `NoNewPrivs`/CapEff hiển thị ở guest/sandbox tùy runtime; hãy xét semantics đúng với runtime thay vì mặc định host Linux behavior.

### Bước 6 — Dọn đúng Pod

```bash
kubectl -n runtimeclass-lab delete pod sandbox-runtime-demo \
  --ignore-not-found
```

Không xóa RuntimeClass hoặc node labels: chúng thuộc quyền sở hữu của platform team. Cleanup chỉ gồm Pod bạn đã tạo.

## 22. Lab D — Phân biệt selector conflict và runtime handler lỗi

**Mục tiêu:** học cách phân loại lỗi admission/scheduler/runtime, không quy mọi lỗi `Pending` hoặc `FailedCreatePodSandBox` là vấn đề bảo mật như nhau.

### 22.1. Test nodeSelector xung đột (chỉ khi class tồn tại)

Nếu RuntimeClass `sandbox-vm` có:

```yaml
scheduling:
  nodeSelector:
    security.example.com/runtime-handler: sandbox-vm
```

thử một Pod tương đương `sandbox-pod.yaml` nhưng có nodeSelector mâu thuẫn:

```yaml
spec:
  runtimeClassName: sandbox-vm
  nodeSelector:
    security.example.com/runtime-handler: nonexistent
```

**Đây chỉ là đoạn trích**, không phải manifest hoàn chỉnh. Tạo bản sao của `sandbox-pod.yaml` trong môi trường lab, thêm nodeSelector trên và chỉ gửi:

```bash
kubectl apply --dry-run=server -f sandbox-selector-conflict.yaml
```

Kỳ vọng khi RuntimeClass admission cấu hình đúng: server từ chối do RuntimeClass nodeSelector và Pod nodeSelector mâu thuẫn. Nếu class thiếu hoặc không có selector, kết quả có thể khác; **không coi một lỗi bất kỳ là PASS**.

### 22.2. RuntimeClass tên lạ: không tự suy ra rejection ở cùng tầng

Pod có `runtimeClassName` tham chiếu class không tồn tại hoặc handler không cài có thể bị từ chối tại admission hoặc thất bại khi sandbox được tạo, tùy cấu hình API/runtime và đường request. Trong Kubernetes thông thường, lỗi runtime handler có thể xuất hiện tại Pod phase/events khi kubelet không thể tạo sandbox.

**Không cần tạo Pod này thật.** Đọc các tình huống dự kiến:

| Trạng thái | Khả năng nguyên nhân | Nơi kiểm tra |
| --- | --- | --- |
| Admission `Forbidden/NotFound` | RuntimeClass reference invalid, policy hoặc RBAC | API response + policy/audit |
| Pod `Pending`, không chọn được node | Node selector, taints, quota hoặc thiếu resources | Scheduler events, RuntimeClass scheduling |
| Pod `Pending` với sandbox create errors | Handler không có trên node, shim/runtime crash, KVM/guest problem | Kubelet events, CRI logs operator-only |
| Pod `Running` nhưng app lỗi | Syscall/ABI, network, filesystem, Secret projection | App logs, runtime metrics, compatibility tests |
| Runtime `Ready` nhưng không có VM evidence | Handler mapping sai hoặc không xác minh đúng | Node CRI/VMM process/guest evidence |

Một câu “runtimeClassName đã đúng” không đủ để phân loại bốn trường hợp trên.

### 22.3. Kiểm tra events an toàn

```bash
kubectl -n runtimeclass-lab describe pod sandbox-runtime-demo

kubectl -n runtimeclass-lab get events \
  --sort-by=.lastTimestamp
```

Chỉ đọc event của namespace lab; không sửa node hoặc đăng tải output có nội dung nhạy cảm từ production.

## 23. Lab E — So sánh lựa chọn runtime trong Docker (tùy chọn)

Docker có cơ chế runtime selection riêng, không sử dụng Kubernetes RuntimeClass object.

Trên máy Docker lab:

```bash
docker info --format '{{json .Runtimes}}'
docker info --format '{{.DefaultRuntime}}'
```

**Kỳ vọng:** nhận danh sách runtimes mà Docker daemon đã đăng ký và runtime mặc định. Đây không phải danh sách CRI handlers của Kubernetes node trừ khi môi trường được cấu hình tương ứng; không được suy hai danh sách giống nhau.

Nếu **Docker daemon lab thực sự đăng ký `runsc`** và đã được operator phê duyệt:

```bash
docker run --rm \
  --runtime=runsc \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --read-only \
  alpine:3.21 sh -c '
    id
    echo "sandbox application started"
  '
```

Nếu chưa có `runsc`, **bỏ qua** test; không tự cài runtime trên host dùng chung. Đối với Kata hay runtime khác, tên Docker runtime có thể khác và cần dựa theo danh sách đã đăng ký.

**Không coi Docker `--runtime` là bằng chứng Kubernetes Pod đã được chuyển runtime.** Docker CLI, OCI runtime names và Kubernetes CRI handlers là các cấu hình chọn runtime tại những điểm tích hợp khác nhau.

## 24. Bảng positive, negative và inconclusive tests

Một chương trình kiểm thử runtime selection cần oracle rõ:

| ID | Tình huống | Kỳ vọng và bằng chứng |
| --- | --- | --- |
| RC-P-01 | Pod không đặt class trong namespace lab bình thường | Pod có thể chạy bằng default handler; không suy runc nếu chưa kiểm chứng |
| RC-P-02 | Pod có class sandbox đã verified, scheduler chọn node đúng | Pod Ready; operator xác minh sandbox handler/VMM/Sentry thực |
| RC-P-03 | Pod sandbox tuân thủ PSS Restricted | App process non-root, drop caps, NoNewPrivs theo implementation |
| RC-P-04 | Overhead được khai báo, PodSpec sau admission chứa overhead | Scheduling/quota accounting phản ánh giá trị class |
| RC-N-01 | Pod privileged trong namespace Restricted | DENY đúng bởi PSA qua server-side dry-run |
| RC-N-02 | Selector Pod xung đột selector RuntimeClass | DENY admission đúng trường, khi class có selector |
| RC-N-03 | Workload untrusted không đặt runtimeClassName | DENY nếu **policy doanh nghiệp** yêu cầu class |
| RC-N-04 | Workload yêu cầu handler không cài | Không được âm thầm fallback; báo lỗi và điều tra |
| RC-N-05 | RuntimeClass name hợp lệ nhưng node không có handler | Pod không được chạy như sandbox; phải fail/khắc phục |
| RC-B-01 | App cần syscall chưa được runtime hỗ trợ | Phân loại compatibility failure, không tắt isolation tùy tiện |
| RC-B-02 | Namespace label/policy bị thay | Phát hiện drift, chặn unauthorized change |
| RC-F-01 | KVM/VMM/CRI runtime unavailable | Fail theo policy, không chuyển runtime kém an toàn để giữ availability |
| RC-F-02 | Không có quyền `get nodes` hoặc `get runtimeclasses` | INCONCLUSIVE/NOT_RUN; không xin admin bừa bãi |
| RC-F-03 | Pod accepted by API nhưng không Ready | Chưa chứng minh runtime hoạt động; xem scheduler/kubelet/CRI |
| RC-F-04 | CRI inspect không hiển thị handler | UNKNOWN cho boundary evidence; dùng runtime-specific xác minh |
| RC-F-05 | Lab thiếu sandbox class đã cài | SKIPPED tùy chọn, không tự tạo handler giả |

**Tiêu chuẩn PASS:** không chỉ một exit code `0`; phải có bằng chứng từ **đúng tầng** và kiểm tra fallback/bypass. Với workloads không tin cậy, lớp cách ly là security requirement, không phải một “gợi ý” scheduler.

## 25. Giới hạn bảo mật của sandbox cần hiểu

Chuyển RuntimeClass không ngăn tự động:

- Workload đọc Secret volume đã được mount hợp lệ.
- ServiceAccount token/Workload Identity bị sử dụng sai do RBAC quá rộng.
- Application-level RCE đọc dữ liệu mà app có quyền xử lý.
- Egress gọi tới malicious endpoint nếu CNI/NetworkPolicy cho phép.
- Image bị thay ở registry hoặc base image chứa malware nếu thiếu signature/provenance verification.
- Node root/CRI admin điều khiển host runtime hoặc quyền quản trị cluster bị chiếm.
- Side-channel và hypervisor/VMM/guest vulnerabilities.
- HostPath, privileged device, mount/sockets được cấp sai làm suy yếu boundary.
- Lỗi ứng dụng do sai parsing, authentication hoặc unsafe deserialization.
- Data persistence/storage do CSI/PVC được chia sẻ trái phép.

**Defense in depth:** sandbox làm giảm một lớp attack surface nhưng cần ràng buộc phân quyền riêng ở API, network, storage, identity và supply chain.

## 26. RuntimeClass và phân tách người dùng không tin cậy

Một platform chạy code do khách hàng gửi có thể áp:

1. Tenant workload chạy **một Pod/sandbox** hoặc tổ chức nhóm Pod theo trust boundary rõ.
2. Default deny egress, chỉ mở endpoint cần thiết; không cấp metadata/cloud credentials mặc định.
3. ServiceAccount token tự mount tắt nếu không cần API.
4. Secret references bị hạn chế theo Pod/tenant identity; không mount credentials production vào untrusted runner.
5. CNI NetworkPolicy enforce thực, quota về CPU/memory/PIDs/ephemeral storage và thời hạn Job.
6. Node pool riêng hoặc cluster riêng khi cần giảm rủi ro cross-tenant/host.
7. RuntimeClass được enforce qua admission; không có fallback về host-kernel runtime.
8. Sandbox/guest/kernel/CRI/image được vá và cập nhật theo lịch.
9. Giám sát bất thường: egress, CPU pressure, process/syscall failure, sandbox restarts và VM escapes.
10. Incident response có khả năng cô lập node và thu hồi credentials đã tiếp xúc.

**Không dùng sandbox để bù việc chạy Kubernetes API admin token ngay trong Pod untrusted.** Nếu credential đó được mount, sandbox vẫn cho process sử dụng nó.

## 27. Triển khai an toàn: canary, rollout và rollback

### 27.1. Quy trình rollout từng bước

1. Định nghĩa threat model và baseline resource/SLO.
2. Chọn runtime candidate và node pool tách biệt; xác minh support matrix.
3. Đo benchmark ứng dụng thực trên cluster lab, cả happy path và failure/scale.
4. Cài handler bằng automation đã review trên node canary, không sửa tay ngoài change process.
5. Tạo RuntimeClass với scheduling/overhead đã xác minh.
6. Triển khai một Pod/job canary, xác minh từ PodSpec tới CRI sandbox, guest/Sentry/VMM.
7. Kiểm tra DNS, mTLS, CNI, CSI, Secret projection, container logs, termination, startup.
8. Đặt admission policies bắt runtimeClassName ở namespace target trước khi mở triển khai diện rộng.
9. Triển khai theo batch, theo dõi latency/cost/evictions/compatibility và canary rollback.
10. Quản lý exemptions/rollback mà **không hạ security tier ngoài ý muốn**.

### 27.2. Đổi class trên Deployment cần rollout Pod mới

Runtime selection nằm trong PodSpec. Không thể dựa vào việc sửa RuntimeClass object để “đổi runtime” của các process đang chạy. Với Deployment, thay đổi `spec.template.spec.runtimeClassName` tạo template mới và thường kích hoạt rollout Pods mới.

Đánh giá:

- PDB, maxUnavailable/maxSurge và capacity khi mỗi sandbox có overhead khác.
- Ảnh hưởng Pod scheduling vì nodeSelector/taints.
- Image caching, registry auth, startup time và readiness.
- Backward compatibility và data migration nếu có stateful workload.
- Có cần giữ lại node pool cũ cho rollback được phê duyệt không?

**Đừng rollback workload untrusted sang runtime mặc định chỉ để khôi phục nhanh SLO** nếu threat model bắt buộc VM/user-space sandbox. Rollback an toàn có thể là quay về runtime sandbox version trước, giảm traffic hoặc tạm dừng job.

## 28. Debugging: xử lý từng lỗi đúng tầng

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra an toàn |
| --- | --- | --- |
| `kubectl get runtimeclass` không có class mong muốn | Chưa tạo class hoặc quyền đọc bị giới hạn | Kiểm tra quản trị/platform team |
| Pod `Forbidden` khi create | RBAC, PSA, admission runtime selection policy | Đọc error reason và policy ID |
| Pod `Pending` vì node selector | Không có node phù hợp hoặc thiếu capacity | RuntimeClass scheduling, node labels, events |
| Pod `Pending` vì taint | Toleration thiếu, taint/label lệch | Taints/tolerations qua quyền đọc |
| `FailedCreatePodSandBox` | Missing handler, shim crash, guest image/KVM, CRI failure | Kubelet events, node operator CRI logs |
| Container start được rồi exit | App syscall/ABI/filesystem/network incompatibility | Container logs, runtime-specific debug |
| Pod Ready nhưng không đúng sandbox | Handler mapping sai hoặc kiểm chứng không đủ | Node/CRI/VMM/Sentry evidence |
| PVC mount lỗi | CSI/guest/virtiofs/permissions không tương thích | CSI events, safe storage test |
| Mesh sidecar fail | Network redirect, iptables/syscall assumptions | Proxy logs, CNI, mTLS handshake |
| Latency tăng | Startup overhead, guest memory, storage proxy/network stack | Benchmark p95/p99, profiling |
| Overhead không xuất hiện | Class không khai overhead/admission config khác | RuntimeClass object, PodSpec sau admission |
| OOM/eviction tăng | Overhead thấp, memory pressure, guest overhead | Node metrics, quotas/cgroups |
| `kubectl exec` lỗi | RBAC, sandbox debug limitations hoặc app image không có shell | Can-i, events; không tự chạy privileged |
| Runtime handler đứt sau node upgrade | CRI/runtime version incompatibility | Canary upgrade, operator rollback |
| Tên class bị xóa nhưng Pods đang chạy | Cluster config drift, future Pod failures | Inventory và bảo vệ lifecycle RuntimeClass |
| Security policy ép class nhưng controller không chạy | Wrong scope/mutating order/namespace | Admission audit, PolicyBindings, render Pod |

**Đừng khắc phục mặc định bằng `privileged: true`, `hostNetwork: true`, `hostPath` hoặc vô hiệu hóa seccomp**. Các thay đổi này có thể làm lớp sandbox ít có giá trị hơn.

## 29. Giám sát và bằng chứng để chứng minh runtime selection có hiệu lực

### 29.1. Ba lớp bằng chứng

- **Intent/Git:** Deployment/Pod template định dùng RuntimeClass nào, có image digest và policy gì?
- **API/scheduler:** PodSpec cuối sau admission chứa `runtimeClassName`/`overhead`/nodeName, RuntimeClass có handler/scheduling?
- **Node/CRI/runtime:** CRI thực tạo sandbox theo handler nào, phiên bản VMM/Sentry/guest nào, runtime process healthy không?

Dùng bằng chứng ở nhiều tầng; chỉ kiểm tra annotation/label `security.example.com/sandbox=true` là không đủ.

### 29.2. Alert hữu ích

- Untrusted workload không đặt hoặc đặt sai `runtimeClassName`.
- RuntimeClass `handler` bị đổi hoặc object bị xóa.
- Node bị gỡ label sandbox nhưng vẫn nhận workloads nhạy cảm.
- Pod sandbox được schedule lên node không được operator verified.
- Missing handler/FailedCreatePodSandBox tăng.
- KVM/guest/VMM/runtime shim crash, sandbox start time bất thường.
- Workload yêu cầu privileged/hostPath/hostNetwork trên sandbox pool.
- Overhead/quota mismatch và memory pressure tăng.
- Số Pod fallback sang default runtime trái policy.
- CI/CD áp Deployment template không khớp runtime policy.
- Node/CRI/runtime patches bị chậm hoặc security advisory mới chưa xử lý.

Audit logs/API events và runtime-specific metrics cần được phân quyền, có retention và tránh ghi Secret values. Monitoring agents thường có quyền node cao; chúng cũng cần review supply-chain và runtime isolation.

## 30. An toàn storage, Secret và networking khi chọn sandbox

### 30.1. Storage

Sandbox runtime có thể thêm filesystem proxy/virtiofs/guest mounts hoặc các phương thức khác. Kiểm tra:

- PVC/CSI support với volume mode/filesystem/permissions thực.
- `fsGroup`, mount ownership, readOnly flags, `subPath` và Secret rotation.
- Sync/durability/fsync cho workloads có state, không chỉ tạo file thành công.
- Backup/restore khi sandbox bị restart hoặc node reboot.
- HostPath, Unix sockets và device mounts: không mở nhầm ranh giới sandbox.
- Ephemeral storage/emptyDir accounting và cleanup sau sandbox teardown.

### 30.2. Networking

CNI và sandbox networking integration phải giữ đúng:

- DNS Service discovery, ClusterIP, TCP/UDP và network egress.
- NetworkPolicy enforcement trên dataplane thực tế, không chỉ tồn tại object API.
- Service mesh sidecar startup, iptables redirect, mTLS peer identity và health probes.
- IPv6/dual-stack, MTU, connection tracking và network performance.
- Metadata endpoint/cloud credentials isolation và egress controls.

Một gVisor netstack hoặc VM virtual NIC có thể thay đổi behavior so với host-kernel stack; cần chạy connectivity tests thực tế.

### 30.3. Identity và Secrets

- RuntimeClass không xác thực application với database/cloud provider.
- Workload Identity/ServiceAccount token phải có scopes, audience, TTL và RBAC riêng.
- Không cấp tenant workload quyền create Pod với bất kỳ Secret production trong cùng namespace.
- Ngay cả khi VM cách ly host tốt, user-code bên trong VM vẫn có thể đọc Secret đã được cấp.
- Keys/KMS, backup, logs và credentials rotation vẫn là một phần threat model.

## 31. Xử lý sự cố runtime sandbox hoặc nghi escape

Nếu nghi sandbox không đúng/không còn cách ly:

1. **Xác định phạm vi:** RuntimeClass, handler, node pools, runtime version, image digests, workload/tenant đang chạy.
2. **Dừng nguồn rủi ro:** tạm ngừng scheduling/promotions cho workloads nhạy cảm theo policy; không fallback mặc định.
3. **Giữ chứng cứ:** Kubernetes API/audit, events, node CRI/sandbox metadata, guest/VMM/Sentry logs, timeline thay đổi handler/config.
4. **Kiểm tra tenant credential exposure:** Secret mounts, projected SA tokens, cloud metadata credentials và external APIs.
5. **Cô lập node nếu cần:** cordon/drain/reprovision theo IR runbook; cân nhắc forensic preservation trước khi xóa.
6. **Vá và thay cấu hình:** runtime shim/VMM/guest kernel/host kernel/containerd cùng admission bindings, NodeRestriction/labels.
7. **Rotate credentials:** khi có khả năng token/private key bị đọc, thu hồi ở issuer/provider, không chỉ xóa Pod.
8. **Khôi phục đúng tier:** canary với sandbox version đã kiểm chứng, runtime-specific evidence, positive/negative tests.
9. **Thông báo và hậu kiểm:** risk assessment, owner/tenant impact, rollback and remediation decision.
10. **Thêm regression:** test phát hiện class mismatch, handler missing, policy bypass hoặc overhead-induced outage tái diễn.

**Không kết luận đã xử lý xong chỉ vì Pod Ready trở lại.** Cần chứng minh class và handler được thực thi thật, lớp bảo vệ hoạt động và quyền/credentials được khôi phục đúng.

## 32. Checklist triển khai RuntimeClass trong môi trường sản xuất

### Thiết kế và threat model

- [ ] Workloads được phân loại theo nguồn code, độ tin cậy, Secret/network access và multi-tenant risk.
- [ ] Có lý do chọn runc/gVisor/Kata hoặc node/cluster riêng, không dựa vào tên quảng cáo.
- [ ] Trust model gồm kubelet, CRI, host kernel, guest/VMM/Sentry, CNI/CSI, operator và cloud credentials.
- [ ] Có kế hoạch patch, SBOM/provenance/signature cho runtime components và images.

### RuntimeClass, node và scheduling

- [ ] Handler thật đã được cài/kiểm chứng trên mọi node có thể nhận workloads theo RuntimeClass.
- [ ] RuntimeClass object chỉ do platform admin quản trị; không cho tenant sửa handler.
- [ ] Node labels xác minh runtime support do bên đáng tin quản lý; node selectors nhất quán.
- [ ] Taints/tolerations dùng đúng, không nhầm toleration với placement guarantee.
- [ ] Direct `spec.nodeName`/custom scheduler bypass được kiểm soát nếu ảnh hưởng threat model.
- [ ] Overhead podFixed được đo, cập nhật và tính trong quota/capacity/scheduling.
- [ ] Không âm thầm fallback sang default handler khi runtime lỗi.

### Pod và supply chain

- [ ] PodSpec `runtimeClassName` bắt buộc cho workloads untrusted qua admission policy.
- [ ] PSS Restricted/Baseline, non-root, drop ALL, APE=false, seccomp/LSM vẫn được áp.
- [ ] Init/sidecar/ephemeral containers và Secret mounts được review cho cùng Pod sandbox.
- [ ] Registry/image digest/signature/SBOM/provenance/CVE checks áp độc lập với runtime.
- [ ] ServiceAccount, projected tokens, network egress và policy Secret references tối thiểu.
- [ ] Không mount runtime socket/hostPath nhạy cảm chỉ để workaround sandbox limitation.

### Compatibility và vận hành

- [ ] Có canary tests syscalls, filesystem, CSI/PVC, CNI/network, DNS, mesh, logs, monitoring, termination.
- [ ] Performance baseline p95/p99 latency, startup, memory, CPU, density và resource overhead được đo.
- [ ] Runtime failure events, guest/VMM/Sentry/shim health và policy drift được monitor.
- [ ] Node upgrade và rollback đã diễn tập, có capacity phù hợp.
- [ ] Operator biết thu bằng chứng API vs node/CRI và cách xử lý INCONCLUSIVE.
- [ ] Có runbook sự cố sandbox/guest/node, credential exposure và isolation downgrade.

## 33. Câu hỏi tự kiểm tra

1. RuntimeClass và `spec.runtimeClassName` khác nhau thế nào?
2. `handler` trong RuntimeClass tham chiếu đến thành phần nào?
3. RuntimeClass object được tạo có tự cài gVisor/Kata trên node không?
4. Một Pod không khai `runtimeClassName` có luôn được chạy bởi runc không?
5. gVisor bảo vệ bằng user-space application kernel hay guest Linux VM truyền thống?
6. Kata bảo vệ bằng sandbox VM có guest kernel, đúng hay sai?
7. Vì sao không thể chỉ đọc `kubectl get runtimeclass` để kết luận handler đã được cài trên mọi node?
8. `scheduling.nodeSelector` và `tolerations` có tác dụng khác nhau ra sao?
9. Node selector của RuntimeClass mâu thuẫn Pod selector thường dẫn đến điều gì?
10. Tại sao `tolerations` không đủ để bắt buộc Pod chạy ở sandbox node pool?
11. Pod overhead 150m/128Mi dùng để làm gì? Nó có tạo thêm lượng memory thật không?
12. Hai containers cần lần lượt 100m CPU, mỗi cái 64Mi; overhead 150m/128Mi. Tổng request scheduling đơn giản là bao nhiêu?
13. RuntimeClass bảo vệ Secrets đã được mount khỏi process sử dụng chúng, đúng hay sai?
14. Vì sao `runAsNonRoot`, `allowPrivilegeEscalation: false` và drop ALL vẫn cần trên gVisor/Kata?
15. Một Deployment thiếu `runtimeClassName` trong namespace untrusted có thể bị chặn bằng cơ chế nào?
16. Khi runtime handler không có trên node, có nên fallback sang default cho job chạy code không tin cậy không?
17. Một Pod `Ready` và `runtimeClassName=sandbox-vm` có đủ chứng minh VM/Kata hoạt động không?
18. CI có thể dùng những test nào để phát hiện việc bỏ `runtimeClassName`?
19. Khi sandbox khiến CSI/PVC không tương thích, giải pháp nào an toàn hơn sửa Pod thành `privileged`?
20. Đổi class trên Deployment có chuyển các container đã chạy sang runtime mới ngay lập tức không?

**Gợi ý:** (1) object cluster-scoped vs field Pod tham chiếu; (2) CRI runtime configuration trên node; (3) không; (4) không, default handler theo CRI; (5) user-space application kernel; (6) đúng trong mô hình VM-backed; (7) API metadata không chứng minh node installation; (8) lọc nodes vs cho phép chịu taint; (9) có thể bị admission từ chối; (10) tolerations không ép node placement; (11) accounting scheduling/quota/cgroups, không cung cấp tài nguyên thật; (12) 350m CPU/256Mi; (13) sai; (14) defense in depth, app vẫn có quyền trong guest/sandbox; (15) validating admission policy/webhook hoặc policy engine; (16) không khi isolation là yêu cầu; (17) không, cần node/CRI/VMM/Sentry evidence; (18) unit manifest + admission positive/negative test; (19) review storage integration/runtime support hoặc tách workload; (20) không, cần tạo Pods mới qua rollout.

## 34. Tài liệu tham khảo và tài nguyên chuẩn

Tham khảo tài liệu đúng **Kubernetes/CRI/runtime version** trước khi áp dụng production:

- [Kubernetes: RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — API, handler, scheduling và lựa chọn runtime.
- [Kubernetes: RuntimeClass API Reference](https://kubernetes.io/docs/reference/kubernetes-api/node/runtime-class-v1/) — cú pháp trường `handler`, `overhead`, `scheduling`.
- [Kubernetes: Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/) — accounting CPU/memory và admission.
- [Kubernetes: Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/) — kubelet/CRI/node runtime requirements.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — securityContext hardening vẫn cần.
- [Kubernetes: Scheduling and Node Assignment](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — nodeSelector, node labels và placement.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — kiểm tra/chuyển đổi Pod theo policy.
- [gVisor: Introduction to Security](https://gvisor.dev/docs/architecture_guide/intro/) — Sentry và ranh giới host kernel.
- [gVisor: Containerd Quick Start](https://gvisor.dev/docs/user_guide/containerd/quick_start/) — nguyên lý cấu hình handler với containerd theo phiên bản.
- [gVisor: Compatibility](https://gvisor.dev/docs/compatibility/) — kiểm tra Linux ABI/features và giới hạn.
- [Kata Containers: Virtualization Design](https://kata-containers.github.io/kata-containers/design/virtualization/) — guest VM/VMM và tích hợp CRI.
- [Kata Containers: Installation/RuntimeClass documentation](https://github.com/kata-containers/kata-containers/tree/main/docs) — đối chiếu tên runtime handler, VMM, version và prerequisites.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — mô hình runtime OCI và process isolation.

**Ghi chú:** RuntimeClass names như `sandbox-vm` và các số overhead 150m/128Mi trong bài đều là **minh họa**, không phải giá trị có sẵn trên Kubernetes hay bảo đảm hiệu năng của gVisor/Kata.

## 35. Ghi nhớ

**RuntimeClass là công tắc lựa chọn cấu hình runtime cho một Pod, không phải phép màu tự cài sandbox và không phải chứng nhận bảo mật.** Chọn runtime bằng threat model, khả năng tương thích và chi phí: runc dựa trên Linux kernel isolation, gVisor đưa một phần lớn Linux API vào application kernel userspace, Kata thường thêm VM guest kernel. Muốn dùng sandbox đúng phải chuẩn bị handler trên node, cấu hình RuntimeClass scheduling/overhead, enforce `runtimeClassName` cho workloads nhạy cảm và xác minh **từ PodSpec qua CRI đến runtime sandbox thực tế**. Cùng lúc vẫn cần Pod Security, image trust, Secret/RBAC, network policy, monitoring, canary, rollback và không fallback về lớp cô lập thấp hơn khi security requirement bị vi phạm.
