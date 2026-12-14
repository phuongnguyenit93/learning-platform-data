# MicroVM và mô hình cách ly của Kata Containers

## 1. Vì sao container thông thường chưa đủ cho mọi workload?

Một nền tảng xử lý tài liệu cho nhiều khách hàng triển khai hàng trăm Pod trên cùng cụm Kubernetes. Mỗi Pod chạy không phải root, có `seccompProfile: RuntimeDefault`, giới hạn Linux capabilities, image được quét và ký. Nhưng hệ thống cho phép nhiều bên không có cùng mức tin cậy tải mã hoặc dữ liệu phức tạp vào ứng dụng. Đội bảo mật đặt câu hỏi: **nếu container bị thực thi mã tùy ý, tiến trình đó đang chia sẻ kernel nào với những Pod khác?**

Với container Linux thông thường sử dụng OCI runtime như `runc`, tiến trình của container vẫn thực thi **syscalls trên kernel của host node**, dù được tách namespaces, cgroups, seccomp và Linux Security Modules (LSM). Việc cách ly mạnh hơn có thể giảm diện tấn công trực tiếp vào host kernel bằng cách đặt workload trong **máy ảo nhẹ (microVM)** có **guest kernel riêng**.

**Kata Containers** là dự án mã nguồn mở cho phép chạy các container theo giao diện quen thuộc của hệ sinh thái OCI/CRI nhưng thực thi chúng trong một môi trường máy ảo nhẹ, sử dụng công nghệ ảo hóa phần cứng/hypervisor. Mục đích là kết hợp trải nghiệm quản lý container với một ranh giới cách ly bổ sung giữa ứng dụng và host.

Điều cần hiểu ngay: **microVM không đồng nghĩa bất khả xâm phạm**. Guest kernel, VMM/hypervisor, kernel host/KVM, thiết bị ảo, đường truyền host–guest, guest agent và lớp tích hợp storage/network đều có thể chứa lỗi hoặc bị cấu hình quá quyền. Kata giúp thay đổi **mô hình rủi ro** và ranh giới tin cậy; nó không thay thế image scanning, Pod Security Admission, RBAC, secrets, network controls hoặc incident response.

Bài thuộc chương **Cách ly nâng cao** của module **DEVSECOPS_CONTAINER_SECURITY**: xây dựng bảo mật xuyên suốt quá trình build, phân phối và chạy container, từ image/SBOM/CVE/registry đến quyền Linux, chính sách Pod, giám sát runtime và ứng phó sự cố. Bài này chỉ tập trung **“MicroVM và mô hình cách ly của Kata Containers”**, với ví dụ Kubernetes, lab không gây nguy hiểm, xác minh thực tế và các giới hạn cần công bố.

> **Nguyên tắc:** Đừng coi `runtimeClassName: kata` là bằng chứng tự thân về cách ly phần cứng. Cần chứng minh cấu hình CRI handler, VMM được dùng, khả năng KVM của node, VM sandbox được tạo, security policy của guest/host và những đường chia sẻ tài nguyên thực sự tồn tại.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. So sánh ranh giới bảo mật của container chia sẻ host kernel, Kata microVM và các hướng sandbox khác.
2. Mô tả các thành phần Kata: container runtime/CRI shim, VMM/hypervisor, guest kernel/rootfs, guest agent, transport và sandbox.
3. Giải thích cách Pod sandbox và nhiều container của một Pod được đưa vào guest VM, đồng thời phân biệt boundary **Pod–Pod** với **container–container** trong Pod.
4. Phân tích những đường tương tác vẫn đi từ guest đến host: KVM, device virtualization, storage sharing, CNI/network, vsock và management interfaces.
5. Thiết kế `RuntimeClass`/CRI handler, scheduling và PodSpec ở cấp Kubernetes mà không coi template là cấu hình hoạt động sẵn.
6. Đánh giá tác động đối với seccomp, AppArmor/SELinux, ServiceAccount tokens, PVC/CSI, hostPath, device plugins và network policy.
7. So sánh bảo mật và chi phí vận hành: cold start, CPU/memory overhead, bin packing, quan sát metrics, image lifecycle, cập nhật guest kernel/VMM.
8. Phân biệt Kata isolation thông thường với **confidential containers/attestation**, không gán tính năng mã hóa bộ nhớ tự động.
9. Làm các lab an toàn với dữ liệu giả, cấu hình mẫu, Kubernetes metadata read-only và server-side dry-run trong namespace được phép.
10. Tạo checklist đánh giá lựa chọn workload, runbook phân loại lỗi và phương án triển khai/rollback có kiểm soát.

## 2. Ba đối tượng cần phân biệt: container, sandbox và microVM

### 2.1. Linux container

Container là tập các tiến trình trên Linux được tổ chức bằng namespaces, cgroups, file system/mounts và các chính sách kernel. Image được đóng gói theo OCI format; runtime OCI như `runc` có thể tạo container từ cấu hình tương ứng.

**Container không phải một máy ảo đầy đủ:** process bình thường vẫn giao tiếp với host kernel qua Linux syscalls. Non-root, seccomp, LSM, user namespaces và giảm capabilities vẫn là các lớp kiểm soát cốt yếu.

### 2.2. Sandbox trong Kubernetes/CRI

Trong Kubernetes, **Pod** là đơn vị lập lịch bao gồm một hoặc nhiều containers cùng chia sẻ các tài nguyên theo Pod semantics. CRI có khái niệm **Pod sandbox** phục vụ namespace/network và quản lý lifecycle container của Pod.

Pod sandbox không nhất thiết là VM. Với runtime thông thường, sandbox có thể là cấu trúc dựa trên namespaces và một container tạm (pause). Với Kata, **sandbox có thể được hiện thực bằng một VM** chứa các containers của Pod theo thiết kế/runtime configuration.

### 2.3. MicroVM

MicroVM là VM có cấu hình thiết bị/chức năng gọn, được tối ưu cho workload cloud-native, có **guest kernel riêng**, quản lý CPU/memory theo ảo hóa và interfaces tới host. Thuật ngữ “micro” không bảo đảm footprint cố định hay hypervisor nhất định: mức tối giản phụ thuộc VMM, guest image, thiết bị ảo, cấu hình, phiên bản và workload.

### 2.4. Mối quan hệ với Kata

Kata Containers cung cấp các thành phần để triển khai OCI/CRI-managed workloads **bên trong VM sandbox**, thay vì yêu cầu người vận hành trực tiếp quản lý từng VM như máy chủ truyền thống. Nó không phải một hypervisor duy nhất. Nhiều VMM backend có thể được hỗ trợ tùy Kata release, ví dụ QEMU hoặc Cloud Hypervisor; Firecracker và những lựa chọn khác cần kiểm tra **support matrix của bản phân phối/phiên bản đang dùng**, không được mặc định.

## 3. So sánh trực quan các ranh giới

~~~mermaid
flowchart LR
  subgraph NODE["Node vật lý / VM worker"]
    HK["Host Linux kernel"]
    R["runc: process container → host syscalls"]
    V["Kata: VMM / KVM"]
    GK["Guest Linux kernel"]
    C["Ứng dụng bên trong guest"]
    R --> HK
    C --> GK
    GK --> V
    V --> HK
  end
~~~

Sơ đồ khái niệm, không biểu diễn đầy đủ vị trí mọi syscalls/threads/device models. Với container thường, một lỗi kernel host có thể bị tiếp cận trực tiếp qua kernel interfaces từ container được sandbox theo Linux. Với Kata, workload chủ yếu gọi **guest kernel**; tấn công từ guest lên host cần vượt tiếp lớp **ảo hóa/thiết bị/management interface** nếu không có đường truy cập host khác.

### 3.1. So sánh rủi ro

| Thuộc tính | Container `runc` thường | Kata microVM |
|---|---|---|
| Kernel ứng dụng gọi syscall | Host kernel | Guest kernel trong VM |
| Boundary giữa các Pods | Namespaces/cgroups/kernel policies | Thường có VM sandbox riêng giữa các Pods cộng các policies |
| Trong cùng một Pod | Containers chia sẻ Pod-level resources | Containers thường chia sẻ cùng guest/sandbox VM, tùy runtime |
| Tầng cách ly bổ sung | Không có guest kernel/VMM layer | Có hypervisor/VMM và guest kernel |
| Khả năng host-kernel exploit trực tiếp từ ứng dụng | Phụ thuộc seccomp/LSM/capabilities và kernel bugs | Thường giảm vì app gọi guest kernel, nhưng vẫn có VMM/KVM/host interfaces |
| Chi phí khởi tạo | Thường thấp hơn | Boot/init VM và guest-agent overhead, tùy công nghệ |
| Memory footprint | Không cần guest kernel cho mỗi Pod | Có guest memory/kernel/agent và VMM footprint |
| Tích hợp kubelet/CRI | Phổ biến mặc định | Cần RuntimeClass handler và node/runtime provisioning |
| Compatibility | Phần lớn Linux container workloads | Phụ thuộc guest kernel, filesystem, network, device support |
| Bảo mật image/secrets | Vẫn bắt buộc | Vẫn bắt buộc |

### 3.2. Không đồng nhất “mạnh hơn” với “không có escape”

Ranh giới guest–host có thể giảm khả năng một process trong Pod tác động trực tiếp lên host kernel, nhưng hypervisor escape, lỗi KVM/virtio/virtiofs, lỗ hổng guest agent, host filesystem mounts và device passthrough đều là đối tượng của threat model.

### 3.3. Coi Pod là trust domain quan trọng

Một Pod Kata có hai containers không mặc nhiên tạo **hai VM**. Nếu một sidecar kém tin cậy chạy cùng Pod, chia sẻ network namespace, volumes hoặc guest kernel, nó vẫn có thể gây ảnh hưởng tới container bên cạnh. Muốn tách các tenants không tin nhau, cân nhắc **Pods khác nhau, VM sandboxes khác nhau và policies riêng**.

## 4. Kata Containers giải quyết vấn đề nào và không giải quyết gì?

### 4.1. Những lợi ích có điều kiện

- Tạo thêm lớp cách ly phần cứng/hypervisor so với containers dùng chung host kernel.
- Giảm mức độ ứng dụng phải giao tiếp trực tiếp với host kernel interfaces.
- Giúp phân loại và cô lập workloads có độ tin cậy thấp hơn trên cùng nền tảng quản trị Kubernetes.
- Tương thích với quy trình xây container image và API Kubernetes ở mức được bản Kata/runtime hỗ trợ.
- Cho phép đặt policies riêng theo node pool và RuntimeClass thay vì tự vận hành từng VM.

### 4.2. Không tự cung cấp

- Confidential computing/memory encryption hoặc hardware attestation mặc định.
- NetworkPolicy, authorization của API hoặc bảo vệ dữ liệu mà ứng dụng được phép đọc.
- Chữ ký image, SBOM, quét CVE, secret scanning hoặc immutable deployment.
- Tự động vá guest kernel/hypervisor/firmware.
- Bảo đảm hostPath/PCI passthrough/vsock/virtiofs không có attack surface.
- Khả năng chạy mọi Linux driver, privileged workload hay kernel module của host bên trong guest.
- Ranh giới container–container trong **cùng một guest Pod** tương đương hai microVM riêng.
- Miễn trừ RBAC, PSA/PSS, quotas và Pod ownership.

### 4.3. Câu hỏi quyết định trước khi chọn Kata

“Đối thủ là ai, tài sản nào đang được bảo vệ, đường tấn công nào cần cắt, workload nào cần tương thích, và giới hạn chi phí/latency nào chấp nhận được?” Nếu không có threat model rõ, việc đổi RuntimeClass có thể tạo overhead và phức tạp vận hành nhưng không bảo vệ tài sản cần thiết.

## 5. Các thành phần trong kiến trúc Kata

### 5.1. Tổng quan

~~~mermaid
flowchart TD
  K["Kubelet / CRI RuntimeService"] --> CRI["containerd hoặc CRI-O: runtime handler 'kata'"]
  CRI --> SHIM["Kata shim/runtime (vd. containerd-shim-kata-v2)"]
  SHIM --> VMM["VMM / hypervisor (vd. QEMU, Cloud Hypervisor)"]
  VMM --> HV["Host KVM / hardware virtualization"]
  VMM --> G["Guest Linux kernel + guest rootfs/init"]
  G --> AG["kata-agent trong guest"]
  SHIM <-->|"Management channel (vd. vsock)"| AG
  AG --> PROC["OCI container processes trong Pod sandbox"]
  CRI --> CNI["CNI/network setup ở host theo tích hợp"]
  SHIM --> IO["Storage/network/virtio/virtiofs integrations"]
  IO --> G
~~~

Sơ đồ **mang tính khái niệm**: tên process, cách quản lý VM/agent, đường image pull, snapshotter, networking và transport thay đổi theo bản Kata, VMM, CRI và cấu hình. Không dùng sơ đồ để suy mọi triển khai đều có một file/process giống nhau.

### 5.2. Các thành phần và trách nhiệm

| Thành phần | Vai trò | Điều cần bảo vệ |
|---|---|---|
| kubelet / CRI | Yêu cầu tạo Pod sandbox, container lifecycle | Authentication, RBAC, node config và API access |
| Runtime handler | Chọn runtime implementation cho Pod | Ngăn handler spoofing, policy và node readiness |
| Kata shim/runtime | Dịch CRI/OCI operations sang VM/agent actions | Permissions, process isolation, logging, upgrade |
| VMM | Tạo/chạy VM với CPU/memory/virtual devices | Device models, vulnerabilities, configs |
| KVM/hardware virtualization | Ảo hóa CPU/memory ở host | Kernel/CPU microcode/hypervisor security |
| Guest kernel/rootfs | Cung cấp môi trường Linux trong VM | Patch level, modules, image integrity, boot config |
| Kata agent | Quản lý container processes trong guest | Guest management endpoint, protocol, permissions |
| Host–guest transport | Truyền lệnh/metadata qua vsock hoặc kênh khác | Authentication/authorization và attack surface |
| Virtio/network/storage path | Liên kết filesystem/packets/devices giữa host và guest | Sharing scope, filtering, MAC/permissions |

### 5.3. Điểm tin cậy không biến mất

Host vẫn quản lý VM, resources, network plumbing và một số thao tác storage. Một host/root control plane bị compromise có thể có nhiều khả năng tác động tới guest ngay cả khi guest là VM riêng. Kata sandbox **không phải** lời hứa chống lại một host administrator hoàn toàn độc hại theo mặc định.

## 6. Luồng tạo Pod từ Kubernetes đến VM guest

### 6.1. Luồng điển hình

1. Developer/GitOps gửi Pod/Deployment tới kube-apiserver.
2. Kubernetes admission (RBAC, PSA và policy khác) đánh giá PodSpec.
3. Scheduler chọn node thỏa resource, affinity và RuntimeClass scheduling constraints.
4. Kubelet yêu cầu CRI runtime tạo **Pod sandbox** với runtime handler được chỉ định.
5. Handler Kata/shim khởi tạo sandbox VM qua VMM/virtualization.
6. Guest kernel/rootfs và Kata agent hoạt động trong VM.
7. Host/CRI/runtime chuẩn bị network/volumes/image/filesystem tùy tích hợp.
8. Kata agent tạo/điều khiển các container processes trong guest.
9. Kubelet tiếp tục quản lý lifecycle/probes/restarts/teardown qua CRI.

### 6.2. Không phải một hộp đen “Kata tự làm tất cả”

Các bước networking, image pulling, guest rootfs, file sharing và OCI mounts thay đổi theo cấu hình. Một số kiến trúc tải image/snapshot ở host rồi expose vào guest, giải pháp khác có thể dùng agent/pulling trong guest theo tính năng/version. Khi kiểm soát secrets/image confidentiality, phải **xác định nơi bytes được giải mã, cache và chia sẻ** thay vì đoán.

### 6.3. Kubelet và VM lifecycle

Kubelet nhìn workload qua CRI và các đối tượng Kubernetes quen thuộc, nhưng dưới lớp runtime có VM lifecycle. Restart một container trong Pod **không nhất thiết** đồng nghĩa tạo VM mới; Pod teardown mới gắn với sandbox lifetime, tùy behavior/version.

### 6.4. Crash boundaries

- App process crash: guest agent/runtime có thể restart container theo Pod policy.
- Guest kernel panic: có thể ảnh hưởng toàn VM sandbox/Pod.
- VMM crash: có thể làm Pod sandbox mất khả năng hoạt động.
- Node/hypervisor failure: ảnh hưởng nhiều VM sandboxes cùng node.
- CRI/shim failure: có thể ảnh hưởng lifecycle/observability của sandbox ngay cả khi guest process còn hoạt động trong một số tình huống.

Vì thế runtime metrics và failure triage cần nhìn cả **app, guest, VMM, shim, CRI và node**, không chỉ trạng thái `Pod Running`.

## 7. Những phiên bản Kata/VMM không được đánh đồng

### 7.1. “Kata” là family triển khai, không phải một thông số hiệu năng

Tên Kata Containers có thể chỉ dự án, binaries, runtime handler hoặc một bản phân phối đã tích hợp vào Kubernetes. Bản Kata, VMM, CRI, guest kernel image, snapshotter và node OS đều ảnh hưởng hành vi. Không copy con số “boot X ms” hoặc “overhead Y MiB” từ một bài benchmark để cam kết cho toàn cụm.

### 7.2. Hypervisor backends

QEMU và Cloud Hypervisor là các tên thường gặp trong hệ sinh thái Kata. Một số tích hợp/phiên bản nhắc đến Firecracker, Dragonball hoặc các backends khác; **không thể suy mọi backend đều được hỗ trợ/bảo trì như nhau trong bản phát hành đang chạy**. Cần kiểm tra release notes và distro support matrix của chính môi trường.

### 7.3. Guest image và kernel

Guest kernel không phải host kernel. Guest filesystem/image có thể tối giản và có những lựa chọn build khác nhau. Nếu host kernel đã vá nhưng guest kernel vẫn chứa CVE quan trọng, rủi ro trong guest chưa được giải quyết. Ngược lại, vá guest kernel không thay vá VMM/KVM/host kernel.

### 7.4. Trạng thái hỗ trợ cần được ghi lại

~~~text
Kata Containers release/build:
CRI and shim version:
Runtime handler name:
Selected VMM/backend and version:
Guest kernel version / image digest:
Host kernel / KVM support:
Guest rootfs and image handling mode:
Filesystem sharing and network mode:
Supported architecture(s):
RuntimeClass and node pool readiness:
Known feature limitations and bugfix channels:
~~~

Không dùng tên handler `kata` một mình làm nguồn sự thật cho toàn bộ bảng trên.

## 8. Ranh giới thực: host, VMM, guest và process

### 8.1. Những lớp cần giữ tách biệt

~~~text
Trust domain A: Kubernetes control plane / API / RBAC / admission
Trust domain B: host node OS / kubelet / CRI / shim / KVM / VMM
Trust domain C: guest VM kernel / guest rootfs / kata-agent
Trust domain D: application processes / libraries / container filesystem
Trust domain E: shared services (registry, CSI, CNI, secrets, logging)
~~~

Ranh giới giữa B và C là một trọng tâm của Kata; nhưng B vẫn có quyền tạo, dừng, quan sát tài nguyên VM và quản lý một số I/O paths. Ranh giới C–D phụ thuộc namespaces, capabilities, syscall policies và cách guest agent tạo containers. Nếu process trong guest bị RCE, nó không tự nhiên trở thành host root, nhưng vẫn có thể **khai thác guest kernel, đọc tài nguyên được mount vào guest hoặc tương tác với virtual devices**.

### 8.2. Lợi ích trước lỗi guest kernel

Một bug trong guest kernel có thể dẫn tới guest-level compromise. Nếu hypervisor/KVM boundary giữ vững, phạm vi ảnh hưởng có thể vẫn ở trong VM đó. Nhưng mọi container cùng VM sandbox có thể bị ảnh hưởng; vì vậy không gom các workloads không tin nhau vào cùng Pod để tiết kiệm overhead.

### 8.3. Host/root vẫn là trust anchor theo mô hình cơ bản

Quản trị viên host hoặc attacker đã có host root có thể quan sát/thay đổi host-mounted assets, tương tác với VMM, VM disks, memory management và management channels tùy thiết kế. Không tuyên bố Kata mặc định bảo mật dữ liệu chống lại host owner. Nếu đối thủ là host operator hoặc cloud infrastructure, cần đánh giá **confidential computing/attestation/secret release** riêng.

### 8.4. Host–guest shared components

Đường tương tác điển hình:

| Đường tương tác | Mục đích hợp lệ | Rủi ro cần kiểm |
|---|---|---|
| KVM/VMM ioctls và CPU virtualization | Chạy guest VM | Host kernel/VMM bugs, configuration |
| Virtio devices / virtio-net | Block/network I/O | Device emulation và attack surface |
| Virtiofs hoặc phương thức chia sẻ file khác | Expose container/rootfs/volumes | Host–guest filesystem boundary, permissions |
| Vsock hoặc management channel | Kata agent/shim giao tiếp | Agent protocol, authentication, access control |
| CNI network host side | Kết nối Pod tới cluster | Network policy, routing, egress/ingress |
| CSI/PVC/cloud disk | Persistent volumes | Mount sharing, encryption, driver privileges |
| Images/snapshotter/cache | Artifact delivery | Registry trust, signature, host/guest image exposure |
| Logs/metrics/exec stream | Observability và lifecycle | Rò tokens, unauthorized exec, sensitive data |

Không có một cơ chế đơn lẻ che phủ toàn bộ các đường này.

## 9. Pod sandbox và nhiều containers: cách ly ở cấp nào?

### 9.1. Một VM sandbox cho một Pod là cách hiểu thực hành phổ biến

Trong nhiều kiến trúc Kata Kubernetes, một Pod sandbox được gắn với một VM; các containers trong Pod chạy bên trong VM đó. Đây là điểm rất khác so với nghĩ “mỗi container luôn được cấp một microVM”. Một số tính năng VM pooling hay kiến trúc khác có thể tồn tại theo backend/version; phải dựa trên implementation đang dùng.

### 9.2. Pod-level sharing vẫn còn

Kubernetes cho phép containers cùng Pod chia sẻ network namespace, volumes, lifecycle quan hệ và **cùng ServiceAccount identity ở cấp Pod** theo cơ chế thông thường. Kata thay đổi lớp thực thi bên dưới, **không xóa semantics của Pod**. Sidecar có volume secret mount vẫn có thể đọc secret mà nó được phép đọc theo quyền filesystem, bất kể có VM boundary.

### 9.3. Một tenant trong một Pod?

Nếu mục đích là cô lập tenants không tin nhau, nên xem xét một tenant/job/trust domain mỗi Pod sandbox, kiểm tra mọi thứ khác (ServiceAccount, volumes, egress, owner, guest/host policy). Không dùng **một Pod nhiều containers của nhiều tenants** rồi tuyên bố chúng hoàn toàn độc lập vì Kata.

### 9.4. VM sandbox không thay multi-tenant authorization

Một app trong guest vẫn có thể gọi service backend và đọc dữ liệu của tenant khác nếu API authorization sai. Isolation boundary ở hypervisor không sửa business logic IDOR, SQL injection, SSRF hay credential misuse.

## 10. Node preflight: KVM, CPU, kernel và runtime

### 10.1. Yêu cầu cơ bản

Kata VM workload trên Linux thường yêu cầu khả năng hardware virtualization mà node runtime/VMM sử dụng, chẳng hạn Intel VT-x, AMD-V và host KVM; support chi tiết phụ thuộc CPU architecture, cloud provider, VMM và deployment mode. Nếu Kubernetes worker bản thân là VM, **nested virtualization** có thể cần và có thể bị cloud provider hạn chế.

Không suy một node có `/dev/kvm` là đã bảo đảm **Kata handler, VMM, guest image, kernel modules, permission và nested virtualization** đều hoạt động đúng.

### 10.2. Checklist Node readiness

~~~text
Node name / trust domain / architecture:
Host Linux distro/kernel:
CPU virtualization support and provider constraints:
KVM and /dev/kvm availability/permissions:
Nested virtualization (nếu host là VM):
Container runtime and CRI version:
Kata runtime / shim installation:
VMM backend + guest kernel/rootfs versions:
Storage/network acceleration features:
Node SELinux/AppArmor/seccomp configuration:
Node scheduler labels/taints and ownership:
Operational health/readiness evidence:
~~~

Các thông tin này do **Platform/SRE** cung cấp; bài học không yêu cầu học viên dùng quyền root, sửa KVM hoặc cấu hình BIOS của host production.

### 10.3. Các mức lỗi khác nhau

| Triệu chứng | Tầng nghi vấn | Không được suy |
|---|---|---|
| RuntimeClass không tồn tại | Kubernetes API object | Kernel bị lỗi |
| Handler `kata` không được CRI nhận | Node/container runtime config | PodSpec image sai |
| Không dùng được KVM | Hardware/provider/kernel/permission | Bật privileged Pod là giải pháp |
| VMM không boot guest | VM image/kernel/VMM | PSA tự chặn |
| Guest agent không trả lời | Guest boot/transport/agent | Tất cả container images đều lỗi |
| Container không khởi tạo trong guest | Image/rootfs/mount/syscall/guest agent | VM boundary bị vượt |
| Pod Ready nhưng memory pressure | VM overhead/resource planning | App chỉ cần limit như runc |

### 10.4. Nodes không phù hợp phải được phân loại

Không schedule Kata workload tới nodes chưa đáp ứng preflight chỉ vì PodSpec có `runtimeClassName`. Platform nên quản lý node pools, taints/affinity và RuntimeClass scheduling constraints có điều kiện; labels là **tín hiệu cấu hình**, cần đối chiếu với trạng thái runtime thật.

## 11. CRI handler và RuntimeClass: lựa chọn runtime ở cấp Pod

### 11.1. RuntimeClass là gì?

Kubernetes `RuntimeClass` là resource cluster-scoped chỉ định một `handler` mà CRI runtime phải hỗ trợ. Pod `spec.runtimeClassName` tham chiếu RuntimeClass object. Handler string **không tự cài Kata**, không tự khởi tạo VM, và không có ý nghĩa bảo mật nếu node runtime không cấu hình tương ứng.

### 11.2. Ví dụ RuntimeClass dạng tham khảo

~~~yaml
# TEMPLATE — chỉ Platform owner tạo/sửa sau khi CRI 'kata' đã cấu hình.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: kata
handler: kata
scheduling:
  nodeSelector:
    security.example.invalid/kata-ready: "true"
  tolerations: []
~~~

`handler: kata` là tên **ví dụ**; ở bản phân phối khác handler có thể là `kata-qemu`, `kata-clh` hoặc tên platform-defined. Node label `security.example.invalid/kata-ready` là giả và không tự chứng minh KVM/VMM readiness. Nếu ứng dụng có quyền tự gắn Node label hoặc sửa RuntimeClass, cần kiểm soát RBAC.

### 11.3. RuntimeClass overhead

Kubernetes hỗ trợ `RuntimeClass.overhead.podFixed` để mô tả overhead runtime dự kiến theo Pod; giá trị này giúp scheduler/resource accounting trong các phiên bản/hệ triển khai hỗ trợ. Ví dụ **chỉ để hiểu schema**:

~~~yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: kata-measured
handler: kata
overhead:
  podFixed:
    cpu: "100m"
    memory: "160Mi"
~~~

`100m` và `160Mi` là **số giả, không phải overhead của Kata được cam kết**. Phải benchmark theo VMM, guest size và workload thực. Platform cần kiểm tra overhead accounting cùng cgroups/CRI/VM lifecycle; đừng đặt tùy tiện để làm scheduler “fit” nhiều Pods hơn.

### 11.4. Không coi Pod request là toàn VM cost

Một Pod request memory 256Mi nhưng sandbox VM có thêm guest kernel, agent và VMM overhead sẽ chiếm footprint khác container thuần. Điều kiện scheduling/pod overhead phải được đo cùng real node usage. Thiếu resource accounting dẫn đến bin packing quá mức, eviction và tail latency.

## 12. PodSpec ví dụ dùng `runtimeClassName`

### 12.1. Workload an toàn về nguyên tắc

~~~yaml
# TEMPLATE: image/digest là placeholder; chỉ review, KHÔNG apply nguyên mẫu.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-parser-kata
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-parser-kata
  template:
    metadata:
      labels:
        app: document-parser-kata
    spec:
      runtimeClassName: kata
      serviceAccountName: parser-reader
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: parser
          image: registry.example.invalid/security/parser@sha256:VERIFIED_DIGEST
          args: ["--listen", ":8080"]
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: scratch
              mountPath: /work
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
~~~

### 12.2. Giới hạn template

`registry.example.invalid` và digest `VERIFIED_DIGEST` chỉ là placeholders; ServiceAccount, namespace, RuntimeClass, image CMD, compatibility và network/PSA cũng chưa được xác minh. Không chạy `kubectl apply` trên production với mẫu này. Nếu ứng dụng cần API token, phải thiết kế projected audience/RBAC thay vì giữ `automountServiceAccountToken: false` một cách máy móc.

### 12.3. Điều RuntimeClass **không** làm tự động

Khi Pod chọn `kata`, Kubernetes không tự:

- Xác minh signer/SBOM/CVE của image.
- Cấp GPU/VF hoặc device plugin access một cách an toàn.
- Tạo NetworkPolicy hoặc mTLS.
- Chặn hostPath/privileged nếu PSA/admission không cấm.
- Bảo đảm kernel seccomp policy trong guest đang enforce.
- Bảo đảm guest rootfs/kernel image được cập nhật.
- Bảo vệ app khỏi credential theft hoặc bugs logic.

### 12.4. Lưu ý `seccompProfile` trong Kata

`seccompProfile: RuntimeDefault` là ý định Kubernetes cho container; **cách seccomp được áp vào process trong guest** và những filters riêng cho shim/VMM trên host phụ thuộc Kata release/CRI/guest-agent behavior. Không tuyên bố chỉ nhìn field đó là host process VMM đã có cùng seccomp profile; phải kiểm guest/host runtime evidence.

## 13. Scheduling và tránh vô tình chuyển về runtime mặc định

### 13.1. Vấn đề node pool hỗn hợp

Một cluster có nodes hỗ trợ Kata và nodes chỉ chạy `runc`. Nếu không có scheduling/routing rõ ràng, workload cần isolation có thể:

- Pending hoặc fail khi CRI handler không tồn tại ở node được chọn.
- Chạy với handler khác ngoài dự kiến nếu platform có mutation/fallback riêng.
- Gây availability incidents khi autoscaler thay nodes mà bootstrap thiếu Kata.

Không thiết kế “nếu Kata lỗi thì tự động dùng `runc`” cho workload dựa vào VM boundary mà không có **approved security downgrade policy**.

### 13.2. Node selectors, taints, RuntimeClass scheduling

`RuntimeClass.scheduling.nodeSelector` và tolerations giúp đưa Pod tới nodes có nhãn phù hợp. Tuy nhiên node labels phải do platform tin cậy kiểm soát, không dựa vào tự khai. Theo version, RuntimeClass scheduling constraints kết hợp với Pod scheduling requirements và có thể tạo conflicts; phải test.

### 13.3. Autoscaling và HPA

HPA tăng replicas hoặc node autoscaler tạo nodes mới làm xuất hiện sandbox VM mới. Điều đó tăng memory/CPU overhead, boot concurrency và nguy cơ thiếu VMM/image caches. Đánh giá:

- Giới hạn số sandbox VM có thể boot song song.
- Tốc độ node provisioning với KVM/guest image đầy đủ.
- Memory headroom cho guest/VMM/host services.
- Thời gian cold start trước khi app Ready.
- PodDisruptionBudget, rolling update strategy và khả năng rollback.

### 13.4. Metadata không tự là bằng chứng

`kubectl get pod -o jsonpath='{.spec.runtimeClassName}'` xác nhận Pod **yêu cầu** RuntimeClass. Để xác nhận guest VM thực sự được tạo, cần CRI/Kata runtime metrics/logs/VM inventory do Platform cung cấp theo phân quyền.

## 14. Guest kernel, image và vòng đời bản vá

### 14.1. Hai kernel, hai trách nhiệm

Với Kata dựa trên guest VM, **host kernel** điều khiển node/KVM/VMM interfaces, **guest kernel** phục vụ syscalls của ứng dụng bên trong VM. Cần quản trị vulnerability của **cả hai**. Một guest kernel cũ có thể bị guest exploit dù host kernel đã mới.

### 14.2. Guest image/rootfs không giống container image

Trong nhiều triển khai, Kata có guest kernel image và guest init/rootfs được chuẩn bị như những runtime artifacts riêng, ngoài OCI application image. Không chỉ scan OCI image rồi kết luận đã bao phủ guest kernel/agent. Cần có SBOM, phiên bản và patch process phù hợp cho runtime artifacts.

### 14.3. Patch không nhất thiết thay guest kernel đang chạy

Khi cập nhật VM kernel image trên node, những sandbox VM hiện hữu có thể vẫn dùng guest kernel đã boot trước đó đến khi Pod/VM sandbox được tạo mới. Cần canary rollout và lifecycle strategy, không tự tin rằng “file đã thay trên node” đồng nghĩa mọi Pods đã dùng patch.

### 14.4. Runtime version drift

Một node pool có VMM A version X, pool khác dùng version Y; cùng PodSpec `runtimeClassName: kata` có thể khác attack surface và performance. Duy trì inventory theo node, pin release channels khi có thể, kiểm smoke tests sau nâng node/CRI/Kata và ưu tiên rollback artifact đã được duyệt.

## 15. VM escape và những giới hạn cách ly

### 15.1. Các lớp tấn công phải quan tâm

1. **Guest application → guest kernel:** lỗi syscall, device driver hoặc guest configuration.
2. **Guest kernel → VMM/host:** virtual-device emulation, KVM ioctls, shared-memory/virtio/vsock path.
3. **Guest process → host-mounted data:** dữ liệu được chia sẻ thông qua volume/file-sharing; không cần “escape” nếu host path đã mount hợp lệ.
4. **Guest agent/management channel:** protocol/parser/authorization bugs.
5. **Host runtime/CRI/shim:** process và credentials trên node có quyền quản trị sandbox.
6. **Network/identity:** token hợp lệ được gắn cho Pod; app compromise có thể dùng đúng quyền đó.

### 15.2. Threat model không chỉ là CVE của VMM

Rủi ro thực tế cũng đến từ **cấu hình**:

- Cho workload kém tin cậy mount hostPath chứa secrets.
- Dùng cùng ServiceAccount có quyền rộng cho nhiều tenants.
- Không giới hạn egress, cho SSRF tới internal services.
- Device passthrough mà chưa đánh giá isolation/IOMMU/driver.
- Không xác minh guest image signature/patch level.
- Cho user tự thay `RuntimeClass` để hạ isolation.

### 15.3. VM boundary và malicious host

Trong mô hình Kata thông thường, **host node là thành phần được tin cậy**. Muốn bảo vệ dữ liệu guest khỏi một host/operator không đáng tin cần đánh giá khả năng confidential VM, measurement/attestation, key release policy, host–guest I/O encryption và mô hình quản trị phù hợp; đây là một nhánh thiết kế riêng, không phải thuộc tính hiển nhiên của Kata microVM.

## 16. Filesystem và đường chia sẻ host–guest

### 16.1. Tại sao phải chia sẻ file?

Container image layers, writable rootfs, projected volumes, ConfigMaps, Secrets, PVC mounts và files cho workload phải được guest nhìn thấy theo cơ chế thích hợp. Một số Kata deployments sử dụng **virtiofs** hoặc các phương pháp khác để chia sẻ dữ liệu giữa host và guest. Legacy architectures có thể có `9p`; storage implementations thay đổi theo backend/Kata version.

### 16.2. Boundary trong đường file

~~~mermaid
flowchart LR
  STORE["Host snapshotter / CSI / volume content"] --> FS["Filesystem sharing mechanism"]
  FS --> MOUNT["Guest mount namespace / guest rootfs"]
  MOUNT --> PROC["Application process"]
  PROT["Host DAC/LSM + guest permissions"] --> FS
~~~

Sơ đồ không có nghĩa mọi byte image/volume luôn đi qua host snapshotter hoặc virtiofs: giải pháp có thể hỗ trợ guest-pull và các chế độ block device riêng. Cần inventory **đường dữ liệu thực tế** trong hệ triển khai.

### 16.3. Một VM riêng không bảo vệ hostPath được mount sẵn

Nếu một volume expose thư mục chứa dữ liệu nhạy cảm của host vào guest (khi runtime/storage plugin thực hiện được), process guest có thể đọc nó theo permissions dù không phá hypervisor. Khi security posture yêu cầu cô lập tenants, **chặn hostPath**, privileged mounts và runtime sockets bằng PSA/admission hoặc policy engine là bước thiết yếu.

### 16.4. File sharing và attack surface

Host–guest filesystem protocol có thể có bugs hoặc logic phức tạp về inode, symlink, permissions, cache, inode ownership và file operations. Cần:

- Chỉ share các paths cần thiết.
- Giới hạn read/write theo use case.
- Bảo vệ underlying host filesystem và device daemons.
- Quản lý phiên bản virtiofsd/VMM/guest drivers.
- Test symlink traversal/rename/race logic trong application **không sử dụng dữ liệu thật**.
- Theo dõi I/O latency, mount errors và file synchronization behavior.

### 16.5. Image signature không bảo đảm runtime sharing an toàn

Một container image có chữ ký hợp lệ chỉ chứng minh một artifact/trust policy cụ thể. Nó không chứng minh rằng filesystem sharing daemon không có CVE, volume mount không quá rộng, guest kernel đã vá hoặc runtimeClass handler tương ứng với một VM thực.

## 17. PVC, CSI, ephemeral storage và secrets

### 17.1. Khác biệt giữa các loại volume

| Nguồn volume | Nhu cầu | Câu hỏi khi chạy Kata |
|---|---|---|
| `emptyDir` | Scratch data trong Pod | Storage trên host hay guest, quotas, cleanup và I/O? |
| `configMap` | Mount config | Projection/updates đi vào guest ra sao? |
| `secret` | Mount credentials | Bytes có bị cache/expose ở host sharing layer không? |
| `projected` ServiceAccount token | Workload identity | Kubelet rotation có đến guest/app đúng lúc? |
| `persistentVolumeClaim` | Dữ liệu bền | CSI driver có hỗ trợ Kata path, fsGroup, SELinux, performance? |
| `csi` inline | Secrets/device/volume extension | CSI semantics, node agents, attestation nếu cần? |
| `hostPath` | Truy cập host data | Thường là risk cao, PSS Restricted/Baseline hạn chế |

**Không coi bảng như support matrix của Kata.** Hỗ trợ thực tế phụ thuộc Kata release, CRI, guest agent, driver, filesystem mode và node; phải kiểm bằng staging/đọc docs tương ứng.

### 17.2. ServiceAccount token vẫn là bearer credential

Kata không thay issuer, audience, expiration hay Kubernetes RBAC của projected ServiceAccount token. Nếu token được expose cho app trong guest và app bị RCE, attacker vẫn có thể sử dụng token trong phạm vi được cấp. Đặt `automountServiceAccountToken: false` khi không cần Kubernetes API hoặc project token đúng audience/TTL theo use case.

### 17.3. Rotation cần được test trong guest

Trong Kubernetes, projected tokens/Secrets có thể được kubelet cập nhật. Khi chúng được map tới guest qua một sharing mechanism, ứng dụng trong guest còn phải **re-open đường dẫn** hoặc dùng client library hỗ trợ token reload; mount qua `subPath` có thể ảnh hưởng update behavior. Phải test end-to-end thời điểm file mới đến guest và app có dùng bản mới không; không lấy kết quả trên `runc` làm bảo đảm cho mọi Kata setup.

### 17.4. Mã hóa dữ liệu

MicroVM thông thường **không tự** mã hóa dữ liệu trong PVC, trên mạng hoặc image cache. Cần data-at-rest encryption, TLS/mTLS, KMS, storage policy và backup encryption riêng. Nếu threat model có host operator không đáng tin, đánh giá confidential computing và secret provisioning qua attestation, không coi read-only mounts đủ.

### 17.5. Storage performance

File sharing/virtio, copy paths và guest page cache có thể tạo overhead hoặc semantics khác với host runc. Test workloads có rất nhiều small files, SQLite/fsync, mmap, rename/symlink, large sequential I/O, PVC reconnection và startup cold cache. Kết quả mỗi use case khác nhau, không hứa “Kata nhanh/chậm bao nhiêu phần trăm” nếu chưa đo.

## 18. Network, CNI và policy trong môi trường VM

### 18.1. Pod IP vẫn phải phục vụ Kubernetes networking

Kata tích hợp Kubernetes/CRI nên Pod thường vẫn có Pod IP, Kubernetes Service discovery và routing theo CNI. Tuy nhiên đường packet từ process trong guest qua guest NIC/virtio/veth/tap hoặc các cơ chế khác tới host network có thể khác `runc`. VMM/network backend và CNI compatibility cần được xác minh.

~~~mermaid
flowchart LR
  APP["Guest application"] --> GNET["Guest network stack"]
  GNET --> VIRT["Virtual NIC / virtio path"]
  VIRT --> HOST["Host/CNI-managed network path"]
  HOST --> SERVICE["Kubernetes Service / external endpoint"]
  POLICY["CNI NetworkPolicy enforcement"] --> HOST
~~~

Đây là sơ đồ **một cách tích hợp thường gặp**, không phải mạng Kata luôn gồm đúng các thiết bị đã vẽ. Với passthrough/SR-IOV và các cấu hình đặc biệt, enforcement và isolation cần review riêng.

### 18.2. NetworkPolicy không tự xuất hiện vì có VM

Nếu CNI hỗ trợ NetworkPolicy và policy được áp đúng, có thể hạn chế traffic của Pod; microVM không tự tạo ingress/egress allowlists. Một process bị chiếm quyền vẫn có thể gửi dữ liệu qua những endpoint được phép, nên authentication, application authorization, egress restrictions và rate limits tiếp tục quan trọng.

### 18.3. Không tự coi every packet is protected

TLS giữa app/backend không được thay bằng “VM sandbox”. Encryption in transit và workload identity (ServiceAccount, service mesh, mTLS) vẫn là các tầng tách biệt. VMM network devices/bridges không bảo đảm toàn bộ traffic đã mã hóa.

### 18.4. Cảnh báo device passthrough

Nếu Kata workload cần GPU, VFIO/SR-IOV hay thiết bị thật, phải xem isolation của IOMMU, driver, firmware, guest/device memory mapping và support của runtime. Không hứa mọi device passthrough vẫn đạt cùng blast radius như virtio network cơ bản. Không thực hành passthrough trên host production để “thử khả năng escape”.

## 19. Pod Security Admission và quyền truy cập RuntimeClass

### 19.1. PSA áp lên manifest, không chứng thực VM isolation

Pod Security Standards Baseline/Restricted vẫn có giá trị với Kata: tránh privileged, host namespaces, hostPath, tăng quyền và các Linux securityContext unsafe values. PSA đánh giá cấu hình Pod theo PSS; **PSA không xác minh** VMM backend, guest kernel, KVM readiness hay syscall policy trong guest.

### 19.2. RuntimeClass có thể là security boundary selector

Nếu workloads nhạy cảm được yêu cầu chạy Kata để tách host kernel, việc ai có thể **chọn hoặc sửa RuntimeClass** trở thành vấn đề governance:

- `runtimeClassName` là Pod field; người có quyền tạo Pod có thể chọn một class tồn tại nếu policy không hạn chế.
- Người có quyền cập nhật RuntimeClass object có thể thay `handler`/scheduling constraints theo API semantics và quyền.
- Node/runtime handler config và labels thuộc domain quản trị của Platform.
- Admission policy bổ sung có thể yêu cầu Kata cho một namespace/workload class và từ chối dùng `runc` default nếu cần isolation.
- Không coi `runtimeClassName: kata` string do client tự khai là security proof.

### 19.3. Không exempt nhầm workload

Trong PSA, exemptions theo RuntimeClass có thể cho requests chọn một RuntimeClass **bỏ qua enforce/audit/warn** nếu control plane cấu hình như vậy. Nếu RuntimeClass `kata` vô tình được exempt, người được quyền chọn nó có thể lách PSA; Kata isolation không phải lý do mặc nhiên miễn Pod security rules.

### 19.4. Mô hình tối thiểu

~~~text
Namespace: isolated-jobs
Expected RuntimeClass: platform-approved Kata handler
Pod policy: Baseline/Restricted phù hợp use case
SA/RBAC: một job, quyền tối thiểu
Volumes: không hostPath, credential scope đúng
Network: deny/allow egress theo nhu cầu
Admission: kiểm runtimeClassName + image digest/signer + PSS
Runtime verification: VM sandbox created, VMM/guest image approved
Monitoring: guest/host process, network, storage, resource usage
~~~

Một namespace không nên được phép tạo *bất kỳ* Pod `runc` chỉ vì “dev có quyền create deployments” nếu threat model của namespace yêu cầu VM boundary.

## 20. Seccomp, AppArmor và SELinux: không tự suy từ PodSpec

### 20.1. Guest process so với host processes

Kata tạo ít nhất hai ngữ cảnh thực thi cần phân biệt:

- **Guest container process:** có guest Linux kernel; các `securityContext`/OCI restrictions phải được áp đúng trong guest theo support của Kata/agent.
- **Host VMM/shim/virtiofsd processes:** chạy trong host context và chịu host-level UID, seccomp, AppArmor/SELinux, capabilities và runtime service policies riêng.

Không có nghĩa một Pod có `seccompProfile: RuntimeDefault` thì VMM process trên host cũng đã bị chặn bằng đúng bộ lọc syscall của container.

### 20.2. `RuntimeDefault` không đồng nghĩa cùng profile ở hai kernels

RuntimeDefault ở Kubernetes thường được truyền tới container runtime; cách thực thi trong Kata guest và sự hỗ trợ field cụ thể phụ thuộc version/CRI. Với môi trường yêu cầu Restricted, cần:

1. Kiểm manifest hợp PSS.
2. Kiểm CRI/Kata version hỗ trợ các securityContext fields được yêu cầu.
3. Xác minh guest process effective UID/capabilities/seccomp theo quyền.
4. Xác minh host VMM/shim hardening và node policy riêng.
5. Test rằng một action bị cấm thực sự bị chặn **trong lab cô lập** bằng phương pháp an toàn, không chạy exploit.

### 20.3. AppArmor/SELinux trên host và guest

LSM/AppArmor/SELinux của host có thể bảo vệ host processes/virtual-device daemons. Guest có kernel và security policy riêng; không tự suy từ host SELinux enforcing rằng guest process chạy với cùng SELinux policy. Kiểm hỗ trợ/labels của guest image và host filesystem/CSI integrations, đặc biệt khi dùng custom securityContext.

### 20.4. Non-root vẫn quan trọng

Guest process chạy UID 0 không tự trở thành host UID 0, nhưng guest root có thể có quyền rộng hơn bên trong VM và tăng khả năng phá guest isolation/agent. Tiếp tục chạy non-root, drop capabilities, tránh privilege escalation, read-only rootfs và hạn chế mounts.

## 21. Device, management channel và trust giữa shim–agent

### 21.1. Kata agent không phải API công cộng

Kata agent là thành phần trong guest để thực thi các lifecycle/exec/mount/process operations theo yêu cầu của host-side runtime. Kênh shim–agent (ví dụ vsock tùy backend) cần được bảo vệ và không exposure trực tiếp cho untrusted applications.

### 21.2. Rủi ro management plane

Nếu một thành phần có thể giả mạo lệnh privileged management của agent hoặc chạm tới host-side VMM APIs, nó có thể vượt quyền của container application. Cần kiểm:

- Quyền truy cập Unix sockets/vsock interfaces.
- Phân tách control-plane/runtime credentials.
- Protocol parser và message handling vulnerabilities.
- Guest agent version/patch provenance.
- Host process ownership và LSM/seccomp policies.
- Traces/metrics không lộ secrets trong exec commands.

### 21.3. Exec/debug là quyền nhạy cảm

`kubectl exec` vào một Kata Pod vẫn có thể truy cập application files/credentials bên trong guest theo container context. RBAC `pods/exec` là quyền nhạy cảm; không vì app có VM boundary mà mở quyền debug cho mọi developer hoặc support agent.

### 21.4. VMM APIs không được public

Control interfaces của hypervisor/VMM nên chỉ accessible bởi các host runtime principals cần thiết. Mở VMM API sockets hoặc shared devices vào guest/container để “debug dễ hơn” làm tăng blast radius và phá threat model.

## 22. Kata so với `runc`, gVisor và VM truyền thống

### 22.1. So sánh mô hình

| Mô hình | Kernel/mediation | Mục tiêu chính | Tradeoff |
|---|---|---|---|
| `runc` + Linux namespaces/LSM | Process dùng host kernel, giới hạn bằng kernel policies | Hiệu năng/compatibility container thông thường | Host kernel shared attack surface |
| Kata Containers + VM sandbox | Guest kernel + VMM/KVM boundary | Hardware virtualization isolation trong container workflows | Guest/VMM overhead, compatibility, node readiness |
| gVisor (mô hình sandbox userspace) | Userspace kernel/sentry xử lý nhiều syscalls, hạn host kernel interface | Giảm host syscall surface bằng syscall interception/implementation | Compatibility/performance theo workload và platform |
| VM truyền thống | Guest OS/kernel riêng | Isolation/OS management và nhiều use cases tổng quát | Provisioning/lifecycle thường nặng hơn container workflows |

So sánh là **khái quát kiến trúc**, không phải tuyên bố hệ nào luôn “an toàn hơn”. Cả ba có CVEs, đường I/O, versions và assumptions riêng. Một số công nghệ có nhiều mode khác nhau; benchmark và threat model quyết định lựa chọn.

### 22.2. Vấn đề vận hành

Kata hướng tới trải nghiệm container/Pod, nhưng vẫn mang nhiều đặc điểm VM: guest boot, memory, VMM processes và patch windows. VM truyền thống có thể có tooling OS management độc lập; gVisor xử lý Linux syscall behavior bằng kiến trúc khác; `runc` rất phù hợp với workloads tin cậy và mức cách ly được quản trị tốt.

### 22.3. Không gán “rootless” đồng nghĩa microVM

Rootless container giúp giảm quyền runtime/process trên host theo user namespaces, còn microVM đặt guest kernel sau một hypervisor boundary. Chúng không đồng nhất; hỗ trợ kết hợp phụ thuộc node, CRI/runtime và use case. Không tự giả định Pod dùng Kata đã “rootless” hoặc container root đã bị chuyển UID như user namespace.

## 23. Confidential Containers khác Kata microVM thông thường

### 23.1. Khác nhau về mối đe dọa

**Kata isolation thông thường:** tập trung giảm tiếp xúc host kernel và cô lập workloads qua guest VM boundary, trong mô hình tin cậy host/VMM nhất định.

**Confidential computing / Confidential Containers:** có thể kết hợp trusted execution environments như AMD SEV-SNP hoặc Intel TDX theo nền tảng được hỗ trợ, bảo vệ memory state và dùng **attestation** để bên ngoài kiểm tra measurement/trust trước khi cấp secret. Khả năng thực tế phụ thuộc hardware, firmware, hypervisor, guest image, attestation service và giải pháp vận hành.

### 23.2. Phải phân biệt ba tuyên bố

| Tuyên bố | Có tự đúng khi `runtimeClassName: kata`? |
|---|---|
| Workload đã chạy trong guest VM sandbox | **Chưa chứng minh** cho đến khi kiểm runtime thực |
| Guest memory được bảo vệ khỏi host bằng phần cứng chuyên dụng | **Không tự động** |
| Remote attestation đã xác minh image/kernel và secret release policy | **Không tự động** |

### 23.3. Các lỗ hổng vẫn còn

Ngay cả khi dùng confidential VM, workload có thể lộ dữ liệu qua output, network hoặc API nếu app xử lý sai; side-channel, malicious I/O, rollback, compromised trusted guest components và supply chain là những vấn đề riêng. Không dùng thuật ngữ confidential để bỏ qua secrets, mTLS, identity và logging redaction.

### 23.4. Mẫu câu hỏi khi kiến trúc sư đề xuất

~~~text
What exact threat actor is excluded by hardware memory protection?
What is measured and included in attestation report?
Who verifies the report and supplies trust roots?
Who releases secrets, under which policies and measurement?
Which I/O/storage paths remain controlled by host?
What happens after guest image/kernel upgrades?
How are revoked/compromised measurements denied?
~~~

Không cần xây hệ confidential containers để học Kata microVM, nhưng không được dùng hai thuật ngữ thay thế cho nhau.

## 24. Chi phí vận hành: khởi động, memory và CPU

### 24.1. Khởi động cold vs warm

Tạo Pod với Kata có thể yêu cầu tạo VMM process, khởi động guest kernel, thiết lập guest agent, mount rootfs, cấu hình network và volumes. Thời gian từ API create đến Ready phụ thuộc:

- VMM backend và Kata release.
- Guest kernel/rootfs/image sizes và cache.
- KVM/CPU/storage/network node.
- Concurrent VM boot load.
- Container image pulling/snapshotter và CSI volume setup.
- Application startup/probes.

Không gộp **API admission latency**, **scheduler queue time**, **VM boot time**, **container init time** và **app readiness** thành một số “Kata latency” không rõ nghĩa.

### 24.2. Chi phí bộ nhớ

Một guest VM có kernel/agent/page cache và VMM process metadata. Một số giải pháp có memory hotplug/ballooning/optimization tùy backend; những cơ chế đó **không xóa** chi phí baseline hay làm memory accounting tự động đúng. Số MiB thực tế phải đo theo node/VM under load.

### 24.3. CPU và I/O

CPU virtualization thường tương đối hiệu quả ở các đường chạy phù hợp, nhưng VM exits, virtio/network/filesystem sharing, guest scheduling, I/O amplification và tracing có thể tạo overhead. Workload compute-bound khác workload small-file I/O hoặc low-latency networking.

### 24.4. Benchmark có kiểm soát

Đánh giá 2 nhóm đối chứng `runc` và Kata trong **cùng node class**, image digest, workload, traffic, PSS/NetworkPolicy tương đương. Đo p50/p95/p99, boot-to-ready, RSS/node memory, CPU, I/O throughput, error rate và container/VM startup failures. Ghi rõ khác biệt thực nghiệm; không công bố phần trăm tổng quát từ một phép đo nhỏ.

## 25. Resource accounting và khả năng mở rộng

### 25.1. Pod requests/limits vs VM overhead

Pod memory requests và limits dành cho containers không mô tả toàn bộ host RSS của VM sandbox/shim. RuntimeClass `overhead.podFixed` giúp scheduler dự trù một số chi phí, nhưng estimate phải được đo; thực tế còn guest memory ballooning, page cache, page tables, vCPU scheduling và node daemon overhead.

### 25.2. Ví dụ capacity planning **giả**

~~~text
Node allocatable memory:       16 GiB
Memory reserve for host:        2 GiB
Available test capacity:       14 GiB
Application request per Pod:  256 MiB
Measured sandbox overhead:    180 MiB  (EXAMPLE, NOT KATA DEFAULT)
Estimated total per Pod:      436 MiB
Theoretical limit by memory:  floor(14336 / 436) = 32 Pods
~~~

Đây chỉ là arithmetic illustration, không phải kết quả đo. Dung lượng thực còn CPU, maximum Pods per node, scheduling fragmentation, kubelet/CSI/CNI, page cache và safety headroom. Không sử dụng 32 như hard cap production.

### 25.3. Overcommit và noisy neighbor

MicroVM boundary có thể cải thiện một loại isolation, nhưng CPU scheduling, I/O bandwidth, network queue, host disk và node memory pressure vẫn là **tài nguyên chia sẻ**. Một tenant gửi lưu lượng lớn hoặc kích hoạt hàng nghìn Pod boots có thể làm ảnh hưởng tenants khác nếu không có quotas, rate limits và autoscaling safeguards.

### 25.4. Chính sách giới hạn

- ResourceQuota và LimitRange ở namespace.
- Requests/limits có dữ liệu đo thực, không đoán.
- Pod admission/capacity guardrails cho burst VM creation.
- Node pools tách theo trust/performance tiers khi phù hợp.
- Scaling tests và reservations cho host/system processes.
- Đánh giá PodDisruptionBudget và node replacement.

### 25.5. Đừng “đánh đổi” isolation để cứu latency mà không phê duyệt

Khi cold start không đạt SLO, cần tối ưu image/guest boot/network/storage, pre-warm strategy nếu nền tảng hỗ trợ hoặc chọn workload khác để dùng Kata. Chuyển đột ngột về `runc` là **thay đổi mức bảo mật**, phải gắn với threat model, owner và risk decision.

## 26. Lựa chọn workload phù hợp

### 26.1. Các ứng viên cần xem xét

| Workload | Lý do xem xét Kata | Điều cần xác minh |
|---|---|---|
| Parser xử lý file không tin cậy | Giảm đường trực tiếp vào host kernel nếu RCE | Shared volumes, cold start, file I/O |
| Multi-tenant code execution | Boundary giữa các tenant sandboxes | Tenant-per-Pod, credentials/egress, rate limits |
| CI job runner chạy mã từ PR | Cô lập code có mức tin cậy thấp | Registry/secrets/cache sharing, VM cleanup |
| Serverless sandbox | Short-lived isolated process | VM boot, concurrency, cost, log/metric lifecycle |
| Security-sensitive batch ETL | Isolate complex/untrusted dependencies | PVC/CSI support, encryption, data authZ |
| Image builder trong Pod | Giảm tiếp xúc host kernel so với builder quá quyền | Privileged/kernel/device requirements, BuildKit/rootless support |

Kata không tự làm những workloads này an toàn. Đặc biệt code execution service cần sandbox lifecycle, secrets hạn chế, egress policy, artifact allowlist và anti-abuse/rate limits.

### 26.2. Workloads có thể không phù hợp

- Yêu cầu host kernel modules/host namespace/device access không tương thích guest.
- Cần rất thấp latency cold start nhưng chưa có giải pháp đo/giảm overhead.
- Workload phụ thuộc device/CSI/CNI feature mà runtime chưa hỗ trợ đầy đủ.
- Node cloud không cung cấp KVM/nested virtualization cần thiết.
- Runtime debugging/observability không có tooling tương thích và operational readiness.
- Workload cực tin cậy với nhu cầu cách ly đã được đáp ứng và chi phí không hợp lý.

### 26.3. Không cần “Kata cho tất cả”

Một chiến lược tốt có thể dùng node pools/runtime classes theo workload risk tier, với namespace labels, admission và scheduling. Mục tiêu là **bảo vệ tài sản đúng rủi ro**, không tối đa số Pod gắn `runtimeClassName: kata` trên dashboard.

### 26.4. Bảng quyết định ngắn

~~~text
Threat model yêu cầu tách host kernel?           YES / NO / UNKNOWN
App có code/data từ nguồn không tin?              YES / NO / UNKNOWN
Kata version/backend hỗ trợ use case?             YES / NO / UNKNOWN
KVM/nested virtualization đã xác minh?            YES / NO / UNKNOWN
CSI/CNI/guest policy tương thích?                 YES / NO / UNKNOWN
Image/guest kernel supply chain đã quản lý?       YES / NO / UNKNOWN
Cold-start/memory/SLO được đo?                    YES / NO / UNKNOWN
RuntimeClass downgrade được admission kiểm soát? YES / NO / UNKNOWN
IR/rollback và owners sẵn sàng?                   YES / NO / UNKNOWN
~~~

Không đưa một workload nhạy cảm vào production chỉ vì có 2–3 câu trả lời YES khi các điều kiện cốt lõi vẫn UNKNOWN.

## 27. Bằng chứng và telemetry: đo isolation thay vì đo tên

### 27.1. Bốn lớp bằng chứng

| Lớp | Ví dụ evidence | Giới hạn |
|---|---|---|
| Kubernetes API | Pod `runtimeClassName`, RuntimeClass `handler`, admission results | Chỉ cấu hình mong muốn |
| Node/CRI | Handler config, Kata shim/VMM runtime identification, KVM availability | Cần quyền platform; có thể thay theo node |
| Guest | Guest kernel identity, guest agent, process UID/capabilities/seccomp | Không tự chứng minh host/hypervisor không lỗi |
| Workload behavior | Pods Ready, volume/network functionality, failover/cold-start | Chạy đúng chức năng không chứng minh không thể escape |

### 27.2. Metrics đề xuất

- `pod_sandbox_create_duration` / API-to-Ready latency theo RuntimeClass nếu platform thu thập.
- Sandbox/VM count theo node và status (starting/running/stopping/failed).
- Host VMM/shim RSS/CPU và guest memory usage.
- Guest boot/agent health failures, VMM crash/panic events.
- Image/guest kernel/VMM version drift.
- Virtiofs/storage mount errors, I/O latency, PVC availability.
- Network packet drops/latency, CNI policy denials.
- Pod scheduled but handler unavailable / CreatePodSandbox failures.
- Unexpected `runtimeClassName` downgrade hoặc missing RuntimeClass.
- Credential access/anomalies và container lifecycle audit.

Tên trên **là ví dụ về loại tín hiệu**, không khẳng định Prometheus có sẵn các metrics tên y hệt. Sử dụng metrics thực do CRI/Kata/runtime exporter cung cấp và tài liệu hóa labels/cardinality.

### 27.3. Không in bí mật để chẩn đoán

Shim/agent logs có thể chứa command arguments, filesystem paths, image references và metadata nhạy cảm; API audit có thể chứa owner/namespace. Dùng request ID, Pod UID, sandbox ID đã được phân quyền, VMM/guest build version, error class và time correlation. Không log raw ServiceAccount JWT, cloud credentials hoặc PVC contents.

### 27.4. Hai dashboard cần song song

**Security posture:** VM sandbox coverage, guest/host kernel/VMM patch levels, RuntimeClass policy drift, privileged/hostPath exceptions, tenant isolation mapping, unexpected host–guest sharing.

**Service reliability:** VM boot time, container startup/probes, Ready replicas, CPU/memory/IO, eviction, network errors, guest panic/VMM crashes và cost per Pod.

Kết quả security KPI không được “đạt” bằng cách bỏ hết workloads khó tương thích mà không ghi rõ những workloads đã downgrade.

## 28. Chẩn đoán lỗi theo lớp thay vì đổ cho “VM”

### 28.1. Triệu chứng điển hình

| Triệu chứng | Tầng nghi vấn | Hướng kiểm tra an toàn |
|---|---|---|
| `runtimeClassName` bị NotFound | RuntimeClass API | `kubectl get runtimeclass`, policy |
| Handler không được CRI biết | Node CRI/runtime config | Platform inventory/CRI errors |
| `CreatePodSandbox` fail với KVM | CPU/KVM/provider/permissions | Node preflight từ Platform |
| VMM không start | VMM binaries/config/guest kernel | Versioned runtime logs (redacted) |
| Guest agent unavailable | Guest boot/transport/agent | VMM/guest agent metrics/log correlation |
| Pod Pending | Scheduler/node affinity/resources | Pod events/conditions |
| PVC mount fail | CSI/storage integration/labels/virtiofs | CSI event/driver support matrix |
| Pod có IP nhưng không connect | CNI/network/VMM guest NIC/NetworkPolicy | L3 test trong lab, CNI logs |
| Container permission denied | Guest UID/DAC, seccomp, mounts, guest LSM | Guest runtime evidence và audit |
| App Ready nhưng high latency | CPU/memory/I/O/network overhead | Comparative workload benchmarks |
| Node memory pressure tăng | VM overhead, request mismatch | Host+guest RSS/cgroup evidence |
| Pod khởi tạo nhưng không chạy VM | Incorrect handler mapping/fallback | CRI/Kata proof, policy enforcement |
| Guest kernel panic | Guest kernel/driver bug | Guest crash evidence, safe isolation |

### 28.2. Mẫu triage

~~~text
Incident / timestamp:
Cluster/namespace/Pod UID/RuntimeClass:
Pod request status and node:
CRI handler and shim version:
Kata release/VMM backend:
Guest kernel/image version:
Host kernel/KVM/provider configuration:
Image digest/platform:
Network mode/CNI, storage mode/CSI:
Error layer: admission / scheduler / CRI / VMM / guest / app:
Redacted logs/events correlation:
Security downgrade requested? approver?:
Mitigation, test and rollback:
~~~

### 28.3. Không chữa bằng privileged Pod

Kata thường cần host KVM access **qua Platform-configured runtime**, không phải bằng cách cho ứng dụng `privileged: true` hoặc hostPath `/dev/kvm` tùy tiện. Làm vậy có thể mở host interface cho untrusted app và phá boundary mà ta đang cố bảo vệ.

### 28.4. Debug tools cũng có quyền

Sử dụng `kubectl exec`, CRI inspect hoặc VMM/host process logs phải theo RBAC/host permission. Nếu không có quyền, yêu cầu Platform cung cấp evidence redacted; không tạo privileged debug DaemonSet hoặc mở root SSH chỉ để làm bài học.

## 29. Build, distribution và guest runtime supply chain

### 29.1. Có nhiều artifacts cần kiểm

Kata deployment kéo theo:

- OCI application image.
- Kata runtime/shim binaries.
- VMM/hypervisor binaries.
- Guest Linux kernel và guest filesystem/rootfs.
- Storage/network helpers và drivers.
- Node OS/kernel/KVM/microcode/firmware.
- Policy/configuration artifacts (CRI handler, RuntimeClass, admission, guest profiles).

Image signature của OCI app **không tự** xác minh integrity của tất cả các thành phần còn lại.

### 29.2. Provenance và cập nhật

Cần định nghĩa ai build/ký/cung cấp runtime artifacts, registry/repository nào được tin, version pinning, SBOM/CVE policy, thời gian patch/rollback và ownership của guest kernel images. Với managed distribution, xem vendor security advisories và deployment process.

### 29.3. Admission để chống downgrade

Một policy có thể yêu cầu namespaces chạy untrusted workloads phải có `runtimeClassName` được phê duyệt, image thuộc registry/signer allowlist và không dùng hostPath/privileged; **PSA không có quy tắc bắt buộc Kata handler** mặc định. Dùng ValidatingAdmissionPolicy, Kyverno/OPA/Gatekeeper hoặc equivalent nếu cần, với tests và exceptions.

### 29.4. Golden node image không tự bao phủ guest

Quét và harden host OS giúp bảo vệ node, nhưng guest kernel/rootfs patch thuộc lifecycle riêng. Khi roll node image/guest image, theo dõi running sandboxes còn dùng versions cũ và thực hiện rollout có kiểm soát, không xóa Pods hàng loạt.

## 30. Runbook an ninh khi nghi escape hoặc sandbox compromise

### 30.1. Điều gì cấu thành incident?

Các signals: VMM/guest agent bị crash bất thường gắn với untrusted input, guest kernel panic có exploit indicators, unexpected host process/file access, privileged sockets exposure, unauthorized exec, cryptographic credential use hoặc NetworkPolicy violations. Một VM crash đơn lẻ **không chứng minh** đã escape; cần correlation và forensic evidence.

### 30.2. Các bước an toàn theo mức độ

1. Ghi Pod UID, sandbox/VM ID, node, VMM/guest versions, time và affected tenant.
2. Phân loại scope: app process, guest kernel, VMM process, host kernel/node hoặc shared services.
3. Bảo toàn logs/snapshots/metrics theo incident process, **không sao chép secrets**.
4. Khoanh vùng workload/network và hạn rủi ro lan rộng; cân nhắc availability và pháp lý/forensic preservation.
5. Nếu nghi host compromise, **quarantine node** theo SRE/IR procedure, rà những Pods khác trên node; không chỉ restart một Pod.
6. Rotate/revoke credentials và backend sessions bị ảnh hưởng; Kata không làm ServiceAccount token bất khả đánh cắp.
7. Vá image, guest kernel, VMM/KVM, helper daemons hoặc misconfig theo root cause.
8. Triển khai canary fixes, xác minh guest/host boundary và service SLO.
9. Review node/runtime class isolation policy, admissions, tenant placement và logging gaps.

### 30.3. Không “rollback” bằng đổi Kata sang `runc` vô điều kiện

Khi Kata handler bị lỗi, thay Pod `runtimeClassName` về mặc định có thể giúp nó chạy nhưng **hạ threat boundary**. Nếu workload xử lý mã bên ngoài, đây là thay đổi bảo mật nghiêm trọng; cần security owner approve hoặc trì hoãn workload, chứ không tự động fallback.

### 30.4. Đóng sự cố

Chỉ đóng sau khi biết ảnh hưởng, evidence và root-cause confidence, patched/reconciled artifacts, credentials state, không còn unauthorized host access, admission policy chống downgrade và các lỗi recovery đã được test.

## 31. Quy tắc lab: bảo vệ node và dữ liệu thật

### 31.1. Phạm vi thực hành

Labs A–G được thiết kế dùng **Python standard library và dữ liệu giả**, không gọi KVM, không tạo VM và không cần Docker. Lab H xem Kubernetes metadata **chỉ đọc** nếu có quyền trong namespace test. Lab I server-side dry-run **có điều kiện**, Lab J là tabletop. Không có lab nào yêu cầu exploit kernel, escape, hostPath mounts hay chạy một privileged Pod.

### 31.2. Không được làm

- Không bật/tắt virtualization features, kernel modules hoặc nested virtualization trên node production.
- Không dùng `--privileged`/hostPID/hostNetwork/hostPath `/dev/kvm` cho untrusted Pod.
- Không gắn VMM control socket/CRI runtime socket vào ứng dụng chỉ để debug.
- Không cố phá guest–host isolation hoặc khai thác hypervisor/device CVEs.
- Không chạy benchmark gây cạn memory/disk/network của cluster production.
- Không copy raw ServiceAccount tokens, TLS private keys hoặc PVC data để đối chiếu.
- Không tự sửa RuntimeClass, cluster node labels, CRI handler hoặc quotas ngoài phạm vi được giao.
- Không tuyên bố đã thấy VM sandbox chỉ từ `runtimeClassName`.

### 31.3. Cách báo cáo

Mỗi lab: `PASS` / `FAIL` / `NOT_EXECUTED`, môi trường dùng, evidence nào được xác minh và giới hạn của fixture. Các lệnh Kubernetes tùy chọn phải chạy trên context/namespace lab được phép; không có quyền thì ghi `NOT_EXECUTED`, không xin cluster-admin.

## 32. Lab A — Vẽ trust boundaries bằng dữ liệu giả

### 32.1. Mục tiêu

Làm rõ mục tiêu khi chuyển từ `runc` sang Kata. Lab này **không tạo container/VM thật**; chỉ biểu diễn sơ đồ quyền và resource sharing trong Python dictionaries.

### 32.2. Mô hình

~~~python
# PYTHON STANDARD LIBRARY ONLY: mô hình để học, không chứng minh security.
workloads = [
    {
        "name": "tenant-a",
        "pod": "pod-a",
        "sandbox": "vm-a",
        "guestKernel": "guest-a",
        "serviceAccount": "tenant-a-sa",
        "sharedVolumes": [],
    },
    {
        "name": "tenant-b",
        "pod": "pod-b",
        "sandbox": "vm-b",
        "guestKernel": "guest-b",
        "serviceAccount": "tenant-b-sa",
        "sharedVolumes": [],
    },
    {
        "name": "sidecar-a",
        "pod": "pod-a",
        "sandbox": "vm-a",
        "guestKernel": "guest-a",
        "serviceAccount": "tenant-a-sa",
        "sharedVolumes": ["logs"],
    },
]

by_name = {w["name"]: w for w in workloads}
assert by_name["tenant-a"]["sandbox"] != by_name["tenant-b"]["sandbox"]
assert by_name["tenant-a"]["guestKernel"] == by_name["sidecar-a"]["guestKernel"]
assert by_name["tenant-a"]["serviceAccount"] == by_name["sidecar-a"]["serviceAccount"]

def same_vm(first, second):
    return first["sandbox"] == second["sandbox"]

assert not same_vm(by_name["tenant-a"], by_name["tenant-b"])
assert same_vm(by_name["tenant-a"], by_name["sidecar-a"])
print("LAB_A_PASS_BOUNDARY_MODEL_ONLY")
~~~

### 32.3. Phân tích

- Tenant A/B ở hai sandbox giả khác nhau → theo model, có VM boundary tách nhau.
- App A/sidecar A ở cùng Pod/VM → chúng **không** được cách ly bằng hai hypervisors độc lập.
- Cùng SA/guest kernel có thể làm rủi ro sidecar khác rủi ro tenant B.
- Model không kiểm network, external API rights, host file sharing hay VMM vulnerabilities.

### 32.4. Câu hỏi

1. Nếu sidecar A bị RCE thì secret được mount cho sidecar có còn được bảo vệ chỉ bởi Kata không?
2. Nếu hai Pods tách VM nhưng dùng cùng shared PVC, dữ liệu có tự được phân quyền tenant đúng không?
3. Nếu host root bị compromise, VM riêng thông thường có bảo đảm confidentiality không?
4. Cần thêm evidence gì để chứng minh `vm-a`/`vm-b` là hai VM thật?

## 33. Lab B — Kiểm tra RuntimeClass và node readiness bằng fixture

### 33.1. Mục tiêu

Mô phỏng rule rằng workload cần VM boundary phải có RuntimeClass phù hợp và node có CRI handler, KVM và guest image đáp ứng. **Không** kết nối cluster hoặc thay node labels.

### 33.2. Script

~~~python
# Data giả, không thay chức năng kube-scheduler/kubelet.
runtime_classes = {
    "kata": {"handler": "kata", "nodeSelector": "kata-ready"},
    "default-runc": {"handler": "runc", "nodeSelector": None},
}
nodes = {
    "node-a": {"kata-ready": True, "kvm": True, "kataHandler": True,
               "guestImageApproved": True},
    "node-b": {"kata-ready": False, "kvm": False, "kataHandler": False,
               "guestImageApproved": False},
    "node-c": {"kata-ready": True, "kvm": True, "kataHandler": False,
               "guestImageApproved": True},
}

def kata_readiness(node):
    return (
        node.get("kata-ready") is True
        and node.get("kvm") is True
        and node.get("kataHandler") is True
        and node.get("guestImageApproved") is True
    )

assert kata_readiness(nodes["node-a"])
assert not kata_readiness(nodes["node-b"])
assert not kata_readiness(nodes["node-c"])
assert runtime_classes["kata"]["handler"] == "kata"

for name, data in nodes.items():
    print(name, "READY_FIXTURE" if kata_readiness(data) else "NOT_READY_FIXTURE")
~~~

### 33.3. Vì sao node-c quan trọng?

Node-c có label `kata-ready=true` và KVM, nhưng **không có CRI handler Kata**. Nếu scheduler chỉ tin label mà platform không kiểm chứng provisioning, Pod có thể được schedule nhưng sandbox creation fail. Đây là lý do không dùng node label client-controlled làm bằng chứng security.

### 33.4. Giới hạn

Python fixture không kiểm CPU virtualization thực, nested support, guest image signature, CRI socket hoặc VMM. Trong production, tất cả do Platform kiểm theo node pool và hỗ trợ của nhà cung cấp.

## 34. Lab C — Tính overhead capacity và ước lượng bin packing

### 34.1. Mục tiêu

Hiểu vì sao cùng một workload memory request có thể dẫn tới mật độ Pod khác khi chạy VM sandbox. Sử dụng số liệu **giả** để luyện tính, không benchmark node thật.

### 34.2. Script

~~~python
from math import floor

memory_available_mib = 14 * 1024  # giả định sau host reservation
app_request_mib = 256
kata_overhead_mib = 180  # EXAMPLE ONLY, not actual Kata default

container_only = floor(memory_available_mib / app_request_mib)
microvm_with_overhead = floor(
    memory_available_mib / (app_request_mib + kata_overhead_mib)
)

assert container_only == 56
assert microvm_with_overhead == 32
assert microvm_with_overhead < container_only
assert microvm_with_overhead * (256 + 180) <= memory_available_mib

print("CONTAINER_ONLY_THEORY:", container_only)
print("MICROVM_THEORY:", microvm_with_overhead)
print("NOT_PRODUCTION_CAPACITY")
~~~

### 34.3. Những giả định thiếu

Phép chia không xét CPU, node maximum Pods, memory limits/overcommit, guest pages, runtime-specific footprint, CNI/CSI, page cache, workload peaks và affinity constraints. `podFixed` runtimeClass overhead cũng cần đo **đúng backend**. Trong production, platform phải benchmark và đặt safety margins.

### 34.4. Bài tập

Nếu overhead đo được tăng lên 256Mi do guest features mới, số Pod lý thuyết còn bao nhiêu? Cần thay số trong script và tính lại, rồi giải thích vì sao vẫn không được dùng kết quả như hard production limit.

## 35. Lab D — Phân loại lỗi theo tầng CRI, VMM, guest và app

### 35.1. Mục tiêu

Tập đọc error messages *giả* và gắn chúng với đúng tầng cần điều tra. Không cần thực thi lỗi thật hoặc truy cập kernel.

### 35.2. Fixtures

~~~python
events = [
    {"id": "a", "msg": "RuntimeClass 'kata' not found"},
    {"id": "b", "msg": "CRI: no runtime handler registered for kata"},
    {"id": "c", "msg": "VMM: KVM initialization unavailable on node"},
    {"id": "d", "msg": "guest agent connection timeout"},
    {"id": "e", "msg": "CSI volume mount failed"},
    {"id": "f", "msg": "application health endpoint returned 503"},
    {"id": "g", "msg": "PodSecurity admission denied privileged container"},
]

def classify(message):
    m = message.lower()
    if "runtimeclass" in m:
        return "K8S_RUNTIMECLASS"
    if "runtime handler" in m:
        return "CRI_HANDLER"
    if "vmm" in m or "kvm" in m:
        return "VMM_OR_NODE"
    if "guest agent" in m:
        return "GUEST_AGENT"
    if "csi" in m:
        return "STORAGE_CSI"
    if "podsecurity" in m:
        return "ADMISSION_POLICY"
    if "health endpoint" in m:
        return "APPLICATION"
    return "UNKNOWN_REQUIRES_EVIDENCE"

results = {item["id"]: classify(item["msg"]) for item in events}
assert results == {
    "a": "K8S_RUNTIMECLASS",
    "b": "CRI_HANDLER",
    "c": "VMM_OR_NODE",
    "d": "GUEST_AGENT",
    "e": "STORAGE_CSI",
    "f": "APPLICATION",
    "g": "ADMISSION_POLICY",
}
print("LAB_D_PASS_FAKE_EVENTS", results)
~~~

### 35.3. Không kết luận chỉ từ substring

Logs thật có thể không dùng các chuỗi như trên; có thể nhiều tầng lỗi cùng lúc. Cần correlation time, Pod UID, sandbox ID, node, image/guest version và platform logs. Một application 503 có thể do guest network, backend auth hoặc thiếu tài nguyên chứ không chỉ “app bug”.

### 35.4. Câu hỏi

Nếu Pod bị `CreatePodSandbox` fail và không có Pod IP, nên bắt đầu từ app logs hay CRI/VMM/guest events? Tại sao việc đổi RuntimeClass về mặc định không là rollback security mặc định?

## 36. Lab E — Phân tích dữ liệu chia sẻ vượt VM boundary

### 36.1. Mục tiêu

Mô phỏng hai tenant Pods ở hai microVM nhưng có thể vô tình sử dụng cùng một data source. Lab nhấn mạnh **VM isolation và data authorization không đồng nghĩa**. Không mount filesystem thật.

### 36.2. Script

~~~python
# Synthetic Pod security inventory; no filesystem operations.
pods = [
    {
        "name": "tenant-a-pod",
        "sandbox": "vm-a",
        "tenant": "a",
        "pvc": "team-shared-pvc",
        "serviceAccount": "shared-reader",
        "egress": "any",
    },
    {
        "name": "tenant-b-pod",
        "sandbox": "vm-b",
        "tenant": "b",
        "pvc": "team-shared-pvc",
        "serviceAccount": "shared-reader",
        "egress": "any",
    },
]

def findings(first, second):
    found = []
    if first["sandbox"] == second["sandbox"]:
        found.append("SAME_VM")
    if first["tenant"] != second["tenant"]:
        if first["pvc"] == second["pvc"]:
            found.append("CROSS_TENANT_SHARED_STORAGE")
        if first["serviceAccount"] == second["serviceAccount"]:
            found.append("CROSS_TENANT_SHARED_IDENTITY")
    if first["egress"] == "any" or second["egress"] == "any":
        found.append("BROAD_EGRESS_REVIEW")
    return found

observed = findings(pods[0], pods[1])
assert "SAME_VM" not in observed
assert "CROSS_TENANT_SHARED_STORAGE" in observed
assert "CROSS_TENANT_SHARED_IDENTITY" in observed
assert "BROAD_EGRESS_REVIEW" in observed
print("LAB_E_PASS_SEPARATE_VM_NOT_SEPARATE_DATA", observed)
~~~

### 36.3. Giải thích

Hai Pods có `sandbox !=` nhau nhưng cùng PVC/SA/egress có thể chia sẻ credentials, files hoặc truy cập dữ liệu qua backend. Không có hypervisor escape vẫn có thể xảy ra leak nếu ứng dụng hoặc platform cho quyền sai. Cách sửa: tách SA/roles/volumes, dùng tenant-aware authorization, egress constraints và secrets đúng scope.

### 36.4. Một điều không thể suy

Hai Pods cùng tên PVC trong các **namespaces khác nhau** chưa chắc tham chiếu cùng Kubernetes PVC object. Fixture giản lược không có namespace/PV binding details, vì vậy ngoài thực tế phải đối chiếu Namespace+PVC UID/PV/CSI backend, không chỉ so strings.

## 37. Lab F — Phân biệt guest confinement và host runtime protection

### 37.1. Mục tiêu

Ngăn lỗi review chỉ kiểm `seccompProfile` trong PodSpec rồi khẳng định cả guest process và host VMM đều có cùng profile. Lab dùng data giả để lập risk findings.

### 37.2. Script

~~~python
controls = {
    "podSecurityContext": {
        "seccompProfile": "RuntimeDefault",
        "runAsNonRoot": True,
        "dropAllCapabilities": True,
    },
    "guestRuntimeEvidence": {
        "guestSeccomp": "UNKNOWN",
        "guestUID": 10001,
    },
    "hostRuntimeEvidence": {
        "vmmSeccomp": "UNKNOWN",
        "vmmLSM": "UNKNOWN",
        "shimUID": "UNKNOWN",
    },
}

def evidence_gaps(c):
    result = []
    guest = c["guestRuntimeEvidence"]
    host = c["hostRuntimeEvidence"]
    if guest["guestSeccomp"] == "UNKNOWN":
        result.append("VERIFY_GUEST_SECCOMP")
    if host["vmmSeccomp"] == "UNKNOWN":
        result.append("VERIFY_HOST_VMM_SECCOMP")
    if host["vmmLSM"] == "UNKNOWN":
        result.append("VERIFY_HOST_LSM")
    if host["shimUID"] == "UNKNOWN":
        result.append("VERIFY_HOST_SHIM_IDENTITY")
    return result

gaps = evidence_gaps(controls)
assert gaps == [
    "VERIFY_GUEST_SECCOMP",
    "VERIFY_HOST_VMM_SECCOMP",
    "VERIFY_HOST_LSM",
    "VERIFY_HOST_SHIM_IDENTITY",
]
print("LAB_F_PASS_EVIDENCE_GAPS", gaps)
~~~

### 37.3. Đáp án

PodSpec diễn đạt security policy yêu cầu. Nó chưa nói VMM process trên host chạy UID nào hoặc host AppArmor/SELinux policy nào; để chứng minh phải lấy runtime/host evidence từ Platform và kiểm khả năng áp `seccompProfile` trong guest theo phiên bản Kata.

### 37.4. Các câu hỏi khi review

1. Nếu guest container process có `Seccomp: 2`, host VMM có chắc bị lọc không?
2. Nếu host SELinux enforcing, guest app có chắc dùng cùng SELinux domain không?
3. Một hostPath mount nhạy cảm có thể làm giảm isolation dù guest kernel riêng không?
4. Có nên mở quyền đọc VMM/CRI sockets cho developer không?

## 38. Lab G — Mô phỏng admission chống downgrade runtime

### 38.1. Mục tiêu

Thiết kế rule để namespace chứa jobs không tin cậy không bị đổi từ Kata sang default `runc` khi Kata gặp lỗi. Đây chỉ là **policy fixture**; trong production phải dùng admission engine phù hợp và review exemptions.

### 38.2. Script

~~~python
approved_classes = {"kata-isolated"}
protected_namespaces = {"untrusted-jobs", "external-builds"}

requests = [
    {"ns": "untrusted-jobs", "runtimeClassName": "kata-isolated"},
    {"ns": "untrusted-jobs", "runtimeClassName": None},
    {"ns": "external-builds", "runtimeClassName": "runc"},
    {"ns": "trusted-internal", "runtimeClassName": None},
]

def simulated_admission(request):
    if request["ns"] in protected_namespaces:
        if request["runtimeClassName"] not in approved_classes:
            return "BLOCK_RUNTIME_DOWNGRADE_FIXTURE"
    return "PASS_CLASS_SELECTION_FIXTURE"

results = [simulated_admission(value) for value in requests]
assert results == [
    "PASS_CLASS_SELECTION_FIXTURE",
    "BLOCK_RUNTIME_DOWNGRADE_FIXTURE",
    "BLOCK_RUNTIME_DOWNGRADE_FIXTURE",
    "PASS_CLASS_SELECTION_FIXTURE",
]
print("LAB_G_PASS_ADMISSION_REASONING", results)
~~~

### 38.3. Giới hạn

Tên `kata-isolated` là giả; một RuntimeClass có tên đó có thể ánh xạ tới handler không phải Kata nếu Platform cấu hình sai. Policy thật phải kiểm **RuntimeClass mapping + node/CRI readiness**, không chỉ chuỗi input. Client có thể khai bất cứ RuntimeClass nào được Kubernetes cho phép nếu không có admission restriction.

### 38.4. Thêm kiểm tra khác

Protected namespace cũng cần image digest/signer, no hostPath, non-root, RBAC/SA riêng, NetworkPolicy, quotas và storage isolation. Kata không bù cho cấu hình container `privileged` hoặc credential quá quyền.

## 39. Lab H — Kubernetes read-only: kiểm tra RuntimeClass và Pod request

### 39.1. Điều kiện

Chỉ dùng **Kubernetes namespace/cluster test do bạn được cấp quyền xem**. Lệnh dưới đây không sửa objects và không đòi truy cập node/KVM. Nếu chưa có cluster, ghi `NOT_EXECUTED` và sử dụng manifests ở mục 11–12 để phân tích tĩnh.

### 39.2. Nhận diện context và RuntimeClass

~~~bash
# Read-only; chỉ thực hiện trong context đã xác minh là môi trường lab.
kubectl config current-context
kubectl version --client

# RuntimeClass là resource cluster-scoped; cần quyền get/list được cấp.
kubectl get runtimeclass

# Nếu Platform xác nhận tên object 'kata':
kubectl get runtimeclass kata \
  -o jsonpath='{.metadata.name}{" handler="}{.handler}{"\n"}'
kubectl get runtimeclass kata \
  -o jsonpath='{.scheduling.nodeSelector}{"\n"}'
kubectl get runtimeclass kata \
  -o jsonpath='{.overhead.podFixed}{"\n"}'
~~~

Nếu object không tồn tại hoặc RBAC từ chối, ghi `NOT_EXECUTED`/`FAIL` theo evidence; không xin quyền cluster-admin. Một handler tên `kata` có thể không khớp cấu hình node; không khẳng định đây là VMM thật chỉ từ output.

### 39.3. Đọc Pod và controllers

~~~bash
# Chỉ namespace training và Pods được phép quan sát.
kubectl -n training get pods -o wide
kubectl -n training get deployments,replicasets,jobs

# Với Pod đã được Platform chỉ định:
kubectl -n training get pod POD_NAME \
  -o jsonpath='{.metadata.uid}{" runtimeClass="}{.spec.runtimeClassName}{" node="}{.spec.nodeName}{"\n"}'

kubectl -n training get pod POD_NAME \
  -o jsonpath='{.status.phase}{"\n"}'
~~~

Pod `Running` cùng `runtimeClassName: kata` là **evidence về Kubernetes-level intent và lifecycle**, không đủ chứng minh exact guest kernel/VMM. Nếu cần host-level VMM/CRI details, nhờ Platform cung cấp báo cáo đã redacted và được phê duyệt.

### 39.4. Đọc events theo quyền

~~~bash
# Events có thể chứa thông tin hạ tầng; redaction khi chia sẻ.
kubectl -n training get events --sort-by=.lastTimestamp
~~~

Nếu có `FailedCreatePodSandbox`, xác định nó liên quan RuntimeClass handler, KVM, guest agent, storage hay network trước khi sửa policy. Một số thông điệp chưa đủ để kết luận root cause.

### 39.5. Phiếu đánh giá

| Câu hỏi | Evidence | Còn thiếu |
|---|---|---|
| RuntimeClass name/handler? | `get runtimeclass` | CRI handler implementation trên node |
| Pod đã request class? | `spec.runtimeClassName` | VM sandbox thực |
| Scheduler chọn node nào? | `spec.nodeName` | Node/KVM readiness |
| RuntimeClass nodeSelector/overhead? | RuntimeClass object | Labels thật, measured overhead |
| App container đã Running? | Pod status | Guest kernel/VMM version, security enforcement |
| Có error? | Events | CRI/guest logs correlation |

### 39.6. Kết luận lab

Chỉ chấm **PASS Kubernetes metadata readback** khi có evidence đúng; không báo “hardware VM isolation verified” trừ khi Platform thực sự chứng thực bằng runtime/VM inventory và policy tương ứng.

## 40. Lab I — Server-side dry-run cho Pod yêu cầu Kata

### 40.1. Điều kiện

Lab **tùy chọn**, chỉ khi có namespace test, RuntimeClass được Platform cấu hình sẵn và quyền tạo Pod (dry-run) được cấp. `--dry-run=server` thực hiện validation/admission ở API server nhưng không lưu Pod, không tạo microVM hoặc kéo image. Đừng dùng lệnh ở namespace production.

### 40.2. Pod không được tạo thật

~~~bash
# Kiểm context trước. Lệnh bên dưới CHỈ tạo dry-run request.
kubectl config current-context

kubectl -n training create --dry-run=server -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: kata-dryrun-check
spec:
  runtimeClassName: kata
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML
~~~

Lệnh server dry-run có thể bị chặn bởi RBAC, PSA, image policy hoặc admission webhook; đó là evidence của **admission**, không có nghĩa Kata guest kernel đã boot. Có thể có warning từ policy nếu namespace yêu cầu điều khác theo PSS version.

### 40.3. Không hiểu nhầm kết quả

| Kết quả | Điều có thể nói | Điều không được nói |
|---|---|---|
| `created (server dry run)` | API request được server nhận theo admission rules hiện hành | MicroVM đã chạy |
| `Forbidden: violates PodSecurity` | Pod spec không đạt PSS enforce | Runtime/KVM đã lỗi |
| `Forbidden` do RBAC | Principal chưa được phép tạo Pod | Kata không được hỗ trợ |
| RuntimeClass missing/rejected | API/runtime policy cần kiểm | Guest kernel đã bị compromise |
| Pod manifest pass server dry-run | PodSpec có khả năng được nhận | VMM boot/network/CSI/RSS/SLO đã PASS |

### 40.4. Giới hạn của dry-run

Dry-run có thể gọi admission webhooks theo cấu hình hỗ trợ dry-run và `sideEffects` đúng schema. Chỉ làm trên cluster được quản trị; không giả định mọi integration thiếu side effects hoàn toàn. `--dry-run=client` không thay server admission. Không thay cấu hình RuntimeClass, CRI/KVM trên host để làm lab pass.

### 40.5. Hậu kiểm

Do không tạo Pod thật, không cần `kubectl delete pod kata-dryrun-check`. Nếu cần xác minh sandbox VM thực, cần **integration test trên node pool đã được cấp phép** do Platform owner điều phối và đo guest/VMM evidence riêng.

## 41. Lab J — Diễn tập sự cố: VM sandbox lỗi và đề xuất “fallback về runc”

### 41.1. Kịch bản giả

~~~text
INCIDENT-KATA-LAB-003
08:00  Namespace untrusted-jobs buộc runtimeClassName=kata.
08:20  Platform nâng Kata shim và VMM trên 20% node pool (canary).
08:30  Một số Pods thất bại CreatePodSandbox trên canary nodes.
08:35  Runtime log cho thấy guest agent timeout và VM boot delay.
08:40  Autoscaler mở thêm node mới không có guest image release đúng.
08:45  SRE đề xuất bỏ runtimeClassName để Pods dùng default runc.
09:00  Security phát hiện workload đang chạy untrusted PR code.
~~~

Đây là diễn tập **hoàn toàn giả**, không nâng cấp node thật hoặc chạy untrusted code.

### 41.2. Phân công

| Vai | Quyết định cần làm |
|---|---|
| Incident lead | Mức độ ảnh hưởng, đối tượng sử dụng và thông tin liên lạc |
| Platform/SRE | Tách lỗi handler/KVM, guest image, VMM, agent, scheduling |
| Application owner | Workload SLO, retry/idempotency, nhu cầu runtime |
| Security | Có cho phép isolation downgrade hay không, rủi ro untrusted code |
| Release owner | Rollback versioned Kata node image/handler và canary |
| Observability owner | Evidence, correlation IDs, metrics và audit |

### 41.3. Hướng xử lý

1. Tạm dừng rollout runtime/guest/VMM mới và giới hạn tạo thêm jobs trên node lỗi.
2. Giữ evidence: node ID, KVM/handler status, Kata/VMM/guest versions, Pod UID, sandbox IDs và error timestamps.
3. Phân biệt lỗi node autoscaling bootstrap với lỗi guest agent timeout trên canary.
4. Rollback về **Kata release/node image đã hoạt động và được phê duyệt** nếu phù hợp; kiểm khả năng scheduling lên known-good Kata nodes.
5. Nếu không có capacity an toàn, cân nhắc trì hoãn untrusted workloads thay vì tự chạy trên `runc`.
6. Chỉ fallback sang runtime yếu hơn khi có threat assessment, authorized exception, compensating controls và expiry rõ ràng; với untrusted code nhiều khả năng **không chấp nhận**.
7. Sau sửa, kiểm smoke test Pod VM startup, guest kernel version, agent health, image/storage/network, memory overhead và job completion.
8. Cập nhật node bootstrap checks, admission chống RuntimeClass downgrade, upgrade/canary policy và incident runbook.

### 41.4. Bài nộp

Lập bảng: timeline, error layer, affected workloads, tenant risk, node/CRI/guest versions, mitigation options, approve/deny fallback, user impact, verification và action items. Không thêm raw credentials/guest memory snapshots vào tài liệu học.

### 41.5. Câu hỏi đánh giá

1. Vì sao “Pod chạy được bằng runc” không là một rollback tương đương bảo mật?
2. Node mới có label `kata-ready` nhưng thiếu guest image; label có đủ làm evidence không?
3. Nếu guest agent timeout, bạn cần log từ guest/kernel hay AppSec CVE scan trước?
4. Nếu workload chỉ là một API tin cậy thông thường, quyết định fallback có khác workload chạy untrusted PR code không?
5. Nếu vừa nâng VMM vừa nâng guest kernel, làm sao xác định chính xác root cause và rollback?

## 42. Checklist thiết kế và triển khai Kata Containers microVM

### A. Threat model và quyết định workload

- [ ] Đã nêu đối thủ: untrusted app/tenant code, malicious library, compromised host hay external network?
- [ ] Đã xác định mục tiêu: giảm host syscall attack surface, tách tenants, bảo vệ credentials hay bảo vệ data khỏi host?
- [ ] Phân biệt mục tiêu Kata thường với confidential computing/attestation; không tuyên bố bảo vệ khỏi malicious host nếu chưa có công nghệ khác.
- [ ] Đã chọn unit isolation: workload/tenant/job/Pod, không gom nhiều tenants vào cùng VM sandbox ngoài ý muốn.
- [ ] Có data ownership, authentication/authorization, network/egress và storage isolation riêng.
- [ ] Đã xem alternatives (`runc` với hardening, gVisor, VM độc lập) theo threat model và benchmarks.
- [ ] Có owner và decision record cho việc chấp nhận overhead.

### B. Host/KVM/VMM và node readiness

- [ ] Host OS/kernel/CPU kiến trúc tương thích Kata/VMM release được chọn.
- [ ] KVM/hardware virtualization được Platform xác minh; nếu worker chạy trong cloud VM, nested support đã được xác nhận.
- [ ] CRI (containerd/CRI-O tùy distribution) đã cấu hình đúng Kata runtime handler.
- [ ] Kata shim/runtime, VMM binaries, guest kernel/rootfs và kata-agent có version/digest được duyệt.
- [ ] VMM/guest patch lifecycle, CVE monitoring và vulnerability remediation có owner.
- [ ] Node SELinux/AppArmor/seccomp, host process permissions và runtime sockets được harden.
- [ ] Node pool có label/taint/affinity governance; không tin nhãn tự khai từ application.
- [ ] Autoscaled/replaced nodes được bootstrap đầy đủ Kata/guest image trước khi nhận workload.
- [ ] Có metrics về VMM/agent/guest start failures và cluster capacity.
- [ ] Không yêu cầu app Pods chạy privileged hay mount `/dev/kvm` để có Kata.

### C. Kubernetes RuntimeClass/admission

- [ ] RuntimeClass `handler` khớp CRI mapping trên mọi eligible nodes.
- [ ] `runtimeClassName` ở Pod/Deployment template được kiểm qua effective PodSpec.
- [ ] `RuntimeClass.scheduling.nodeSelector`/tolerations khớp node pools có KVM/support thực.
- [ ] `RuntimeClass.overhead.podFixed` có số đo thực, review sau backend/version change.
- [ ] Namespace untrusted workload bị admission chặn RuntimeClass downgrade khi threat model yêu cầu.
- [ ] Pod Security Admission (Baseline/Restricted) áp đúng namespace, OS và policy version.
- [ ] Không exempt RuntimeClass Kata khỏi PSA chỉ vì nó sử dụng VM.
- [ ] Image digest/signer, namespace owner, SA/RBAC, quotas và non-root controls được kiểm độc lập.
- [ ] Có break-glass exception process với approver, scope và expiry.

### D. Guest security và host–guest boundary

- [ ] Guest kernel patch/version và image integrity được xác minh, không chỉ host kernel.
- [ ] Guest agent/management protocol/vsock được harden và không public exposure.
- [ ] Guest process UID/capabilities/seccomp/LSM behavior được kiểm theo Kata release, không suy từ YAML alone.
- [ ] Host shim/VMM/virtiofsd process permissions và seccomp/LSM policies có evidence độc lập.
- [ ] Không có unapproved hostPath, runtime sockets hoặc unsafe device passthrough.
- [ ] VM/Pod teardown xóa ephemeral secrets/state theo chính sách; các caches/backups có lifecycle riêng.
- [ ] Có kế hoạch patch/reboot/recreate guest VM sandboxes khi kernel/agent version thay.
- [ ] Có mô hình isolation cụ thể cho containers bên trong cùng một Pod/guest.

### E. Storage, networking và secrets

- [ ] Image pull/snapshotter/file sharing mode được inventory theo deployment.
- [ ] Host–guest filesystem paths/virtiofs/CSI data sharing được review về read/write scopes và attack surface.
- [ ] PVC/CSI drivers hỗ trợ workload Kata với mode/version đã chọn.
- [ ] Projected ServiceAccount tokens có đúng issuer/audience/TTL và được kiểm rotation trong guest.
- [ ] Không đưa secrets vào app image, logs, VMM/agent command arguments hoặc debug artifacts.
- [ ] TLS/mTLS và storage encryption/KMS được dùng theo threat model.
- [ ] CNI Pod networking và NetworkPolicy egress/ingress enforcement được test với Kata network backend.
- [ ] Shared volumes, identity/SA và allowed egress không vô tình nối trust domains giữa tenants.
- [ ] Device passthrough/IOMMU/network acceleration được security approve nếu dùng.

### F. Resource/SLO và lifecycle

- [ ] Có benchmark cold start/API-to-Ready, p95/p99 và error rates so với baseline `runc`.
- [ ] Measured host/guest RSS, CPU, I/O, page cache và concurrency, không dùng số “chuẩn Kata” chung.
- [ ] Node capacity tính cả VM/runtime overhead, CPU headroom và max Pods.
- [ ] Có scaling tests cho HPA, burst jobs và node autoscaler bootstrapping.
- [ ] Có PodDisruptionBudget/rolling update/rollback và disaster recovery plan.
- [ ] Có phân loại lỗi admission, CRI handler, KVM/VMM, guest agent, storage, network, application.
- [ ] Có known-good RuntimeClass/CRI/VMM/guest image release và canary pools.
- [ ] Runtime fallback về `runc` được chặn hoặc được phê duyệt như security downgrade.
- [ ] Guest panic/VMM crashes được monitor cùng incident owner.

### G. Evidence và ứng phó

- [ ] Đã xác minh từ Kubernetes RuntimeClass tới CRI handler và VM sandbox thật, không chỉ metadata.
- [ ] Guest kernel/rootfs/VMM/agent versions và Node KVM readiness có evidence từ Platform.
- [ ] Pod image/RuntimeClass mappings, host–guest I/O paths và tenant placements được audit.
- [ ] Log/metrics được redacted và có access controls; không xuất raw ServiceAccount tokens.
- [ ] Có runbook xử lý host compromise, guest compromise, VMM escape suspicion và secret exposure.
- [ ] Có kế hoạch quarantine node/VM và rotate downstream credentials theo incident scope.
- [ ] CI/admission kiểm runtime choice và image integrity, không cho workload tự downgrade ngoài policy.
- [ ] Labs và integration evidence ghi PASS/FAIL/NOT_EXECUTED đúng thực tế, không bịa benchmark.
- [ ] Đã cập nhật cost/risk decision khi Kata/VMM/guest kernel version đổi.

## 43. Rubric đánh giá kiến thức và bằng chứng thực hành

### 43.1. Các tiêu chí

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| Threat model | Nêu chính xác ai bị cô lập khỏi host/tenant nào | Khẳng định mọi workload an toàn chỉ vì Kata |
| Kernel boundary | Phân biệt host kernel và guest kernel | Coi Kata giống `runc` chỉ đổi namespaces |
| Pod sandbox | Hiểu nhiều containers trong một Pod thường chia sẻ VM sandbox | Nghĩ mỗi container luôn có riêng VM |
| Hypervisor | Nhận diện VMM/KVM boundary và virtual-device attack surface | Tin hypervisor không thể có CVE |
| Kata architecture | Giải thích CRI handler, shim, VMM, agent, guest kernel | Chỉ nêu `runtimeClassName` |
| Version awareness | Biết VMM/backends tùy Kata release/distribution | Hứa Firecracker/QEMU/CLH đồng đều trong mọi version |
| KVM readiness | Nêu CPU/kernel/node/nested virtualization requirements | Suy thấy `/dev/kvm` thì production ready |
| RuntimeClass | Handler, scheduling, overhead, RBAC và downgrade governance | Tin string `kata` là bằng chứng VM |
| Data boundary | Đánh giá virtiofs, CSI/PVC, projected tokens, hostPath | Tin VM tự mã hóa/ẩn mọi shared file |
| Network/identity | Tách CNI/NetworkPolicy, ServiceAccount/RBAC và runtime | Coi Kata tự tạo firewall |
| Guest vs host security | Kiểm seccomp/LSM guest và VMM/shim host riêng | Áp một Pod securityContext suy ra tất cả |
| Confidential computing | Phân biệt Kata bình thường và TEE/attestation | Tuyên bố Kata luôn bảo vệ khỏi malicious host |
| Supply chain | Kiểm OCI image + guest kernel + VMM/shim artifacts | Chỉ quét một image |
| Capacity | Đo overhead và cold start trên node thật | Bịa số RAM hoặc latency chuẩn |
| Incident response | Quarantine/rollback/credential scope, không auto downgrade | Đổi về `runc` để “cho chạy” |
| Lab A/B | Boundary mapping và node readiness fixture có caveats | Bảo fixture là VM thật |
| Lab C/D | Overhead arithmetic và triage layer chính xác | Gán mọi 503 cho VMM |
| Lab E/F | Phân tích shared PVC/identity và guest/host controls | Cho rằng VM giải quyết data access |
| Lab G | Anti-downgrade rule và limitations rõ | Dựa duy nhất vào RuntimeClass string |
| Lab H | Read-only Kubernetes inspection, không leo quyền | Tự truy cập host VMM socket |
| Lab I | Hiểu server dry-run chỉ là admission | Báo VM đã boot từ dry-run PASS |
| Lab J | Có tabletop incident và risk decision | Default fallback về `runc` |
| Evidence honesty | PASS/FAIL/NOT_EXECUTED và giới hạn ghi rõ | Báo production isolation PASS khi chỉ chạy Python |

### 43.2. Phiếu nộp

~~~text
Lesson: advanced-isolation-003
Module: DEVSECOPS_CONTAINER_SECURITY
Topic: MicroVM và mô hình cách ly của Kata Containers
Scope: local synthetic fixtures / authorized Kubernetes lab
No production node or runtime changes: YES / NO

Workload decision:
  tenant/trust boundaries:
  attacker model:
  protected assets:
  why Kata rather than runc/gVisor/VM:
  residual guest-host/shared-data risks:

Platform inventory:
  cluster/version and namespace:
  RuntimeClass name / CRI handler:
  Kata shim/runtime release:
  VMM backend and version:
  guest kernel/rootfs and patch version:
  host kernel/KVM/nested virtualization support:
  CSI/CNI/guest filesystem integration:
  RuntimeClass scheduling/overhead evidence:

Pod and data:
  Pod UID / tenant ownership:
  serviceAccountName / RBAC scope:
  seccomp/LSM and non-root controls:
  PVC/CSI/hostPath/Secrets projection exposure:
  egress policy and external auth:
  image digest/signature/SBOM:

Capacity:
  app requests and limits:
  measured or UNKNOWN VM overhead:
  cold start p50/p95/p99 or NOT_MEASURED:
  node headroom / bootstrap readiness:
  acceptable error rate / availability SLO:

Labs:
  A trust boundary fixture: PASS / FAIL / NOT_EXECUTED
  B node readiness fixture: PASS / FAIL / NOT_EXECUTED
  C overhead arithmetic: PASS / FAIL / NOT_EXECUTED
  D error layer classification: PASS / FAIL / NOT_EXECUTED
  E shared-data and identity review: PASS / FAIL / NOT_EXECUTED
  F guest-host security evidence gaps: PASS / FAIL / NOT_EXECUTED
  G runtime downgrade policy fixture: PASS / FAIL / NOT_EXECUTED
  H Kubernetes read-only inspection: PASS / FAIL / NOT_EXECUTED
  I optional server-side dry-run: PASS / FAIL / NOT_EXECUTED
  J incident tabletop: PASS / FAIL / NOT_EXECUTED

Remediation and follow-up:
  confirmed findings vs hypotheses:
  security approval for any exception:
  required integration/guest evidence:
  rollback plan:
  owner and deadline:
  items not verified:
~~~

### 43.3. Điểm thưởng cho lập luận chính xác

Một bài làm tốt không cần quyền root trên node. Người học nêu rõ “RuntimeClass đã xác minh, nhưng chưa có CRI/VMM evidence nên VM boundary chưa được chứng minh” là **đúng chuẩn**; một bài nói “Kata bảo mật tuyệt đối, không cần kiểm secrets” là sai dù có nhiều lệnh thực thi.

### 43.4. Cleanup

Labs A–G dùng dữ liệu Python in memory, không tạo VM/container. Lab H chỉ đọc metadata. Lab I là `--dry-run=server`, không lưu Pod khi server hỗ trợ đúng. Lab J là tabletop. **Không** cleanup bằng `kubectl delete pods --all`, xóa `/dev/kvm`, xóa host VMM binaries, thay RuntimeClass trên cluster thật hay thay đổi KVM kernel modules.

## 44. Tình huống thực tế và đáp án phân tích

### Tình huống 1 — “Kata container không dùng host kernel”

Developer nói guest dùng kernel riêng nên host kernel hoàn toàn không liên quan. **Phân tích:** guest app syscalls chủ yếu vào guest kernel, nhưng VMM/KVM, device models và host runtime vẫn phụ thuộc host kernel; host kernel vẫn thuộc trust base.

### Tình huống 2 — Hai containers cùng Pod dùng Kata

Team chạy hai tenants trong hai containers của một Pod, gắn `runtimeClassName: kata`. **Phân tích:** trong kiến trúc phổ biến, hai containers chia sẻ sandbox VM/guest kernel/Pod-level resources; không có hai VM boundaries riêng. Tách tenants thành Pods/trust domains khác.

### Tình huống 3 — Có RuntimeClass nhưng VMM không boot

`kubectl get runtimeclass kata` trả đúng object, Pod không tạo sandbox. **Phân tích:** RuntimeClass là API mapping; kiểm CRI handler, KVM/node readiness, VMM/guest image. Không khẳng định Kata được cài chỉ từ object.

### Tình huống 4 — Node label giả

Một node có `kata-ready=true` nhưng thiếu handler hoặc guest kernel artifact. **Phân tích:** label không tự chứng minh provisioning; cần verified node bootstrap/readiness và inventory.

### Tình huống 5 — Container `privileged` trong Kata

Team nói VM boundary đủ nên cho mọi untrusted job `privileged: true`. **Phân tích:** privileged có thể tạo quyền rộng trong guest, tăng attack surface và vi phạm PSS. Không dùng VM để bỏ hardening Pod.

### Tình huống 6 — `hostPath` mount file nhạy cảm của node

Untrusted Pod được mount host files vào guest. **Phân tích:** host–guest sharing tạo đường trực tiếp tới data nếu file readable; không cần hypervisor escape. Chặn mounts không được duyệt.

### Tình huống 7 — Pod Kata có ServiceAccount token quyền cao

App bị RCE và đọc token đã projected. **Phân tích:** credential vẫn có thể bị dùng trong audience/RBAC scope. Dùng dedicated SA, short TTL, đúng audience, hạn mounts/egress và rotate khi compromise.

### Tình huống 8 — Đổi host kernel nhưng không đổi guest kernel

Node đã vá CVE nhưng guest image vẫn cũ. **Phân tích:** guest kernel là artifact/vulnerability surface riêng; lên kế hoạch update và recreate sandboxes sau patch.

### Tình huống 9 — Đổi guest kernel nhưng VMM cũ

Đội bảo mật cho rằng chỉ guest kernel version đủ. **Phân tích:** VMM/KVM/virtiofsd/shim có riêng CVEs và patch cadence. Quét/tồn kho nhiều artifact layers.

### Tình huống 10 — Nested virtualization bị cloud provider chặn

Worker Kubernetes đang là một cloud VM, Kata Pod fail KVM initialization. **Phân tích:** kiểm provider support và node hardware virtualization path; không sửa bằng privileged Pod.

### Tình huống 11 — RuntimeClass có tên `kata` nhưng handler là `runc`

Kubernetes metadata trông “đúng”, CRI mapping sai. **Phân tích:** cần kiểm mapping thực và VMM sandbox evidence; tên tự đặt không là security primitive.

### Tình huống 12 — Tự fallback về `runc` khi Kata lỗi

Workload chạy code từ untrusted pull requests; CD tự gỡ `runtimeClassName`. **Phân tích:** security downgrade có thể vi phạm isolation requirement; chặn qua admission và require approval, hoặc tạm dừng jobs.

### Tình huống 13 — Kata với một guest process chạy root

App process UID 0 trong guest, host không phải guest. **Phân tích:** root trong guest không tự là host root nhưng vẫn có thể tạo nhiều rủi ro ở guest/agent; giữ non-root và drop capabilities.

### Tình huống 14 — Host SELinux enforcing, guest process không có SELinux policy

Team tuyên bố guest process đã được host SELinux bảo vệ giống `runc`. **Phân tích:** host LSM bảo vệ host-side VMM/daemons và shared filesystem theo cách riêng; guest kernel/LSM tách biệt. Kiểm evidence theo tầng.

### Tình huống 15 — Kata Pod với `seccompProfile: RuntimeDefault`

Reviewer coi VMM host process đã bị lọc bằng cùng syscall filter. **Phân tích:** Kubernetes field áp theo container runtime/guest support; VMM host seccomp policy cần kiểm riêng.

### Tình huống 16 — PVC dùng chung hai tenants

Hai VM khác nhau nhưng ứng dụng dùng cùng backend data và chung SA. **Phân tích:** VM boundary không thay IAM/authorization/storage permissions; tách ACL, PV, credentials và namespace mapping.

### Tình huống 17 — Virtiofs bị lỗi sau upgrade

App không đọc được nhiều small files, Pod vẫn Running. **Phân tích:** kiểm guest/host filesystem sharing version/cache/mount behavior, không quy mọi lỗi cho application image.

### Tình huống 18 — NetworkPolicy bị bỏ qua trong đường network đặc biệt

Pod có VM boundary nhưng workload vẫn gửi request tới endpoint cấm theo expected egress policy. **Phân tích:** cần kiểm CNI/network path support với Kata backend và rules được thực thi, không giả định VM tự cung cấp firewall.

### Tình huống 19 — Cold start cao bất thường

VM boot/guest agent/init làm Pod Ready chậm. **Phân tích:** tách scheduling, image pull, VMM start, guest boot, CSI/CNI, application startup; đo representative p95/p99 và tối ưu lớp đúng.

### Tình huống 20 — Memory limit chỉ tính app

Scheduler đặt quá nhiều VM Pods, node bị memory pressure. **Phân tích:** đo guest/VMM overhead, dùng RuntimeClass overhead/resource reservations và capacity policy; không tự ép overhead về 0.

### Tình huống 21 — `RuntimeClass.overhead` lấy từ blog cũ

Platform copy overhead của một backend/phiên bản khác. **Phân tích:** phải benchmark trên KVM/VMM/guest configuration thực; số cũ có thể làm scheduler kế hoạch sai.

### Tình huống 22 — Pod Kata PASS PSA Restricted nhưng VMM crash

**Phân tích:** PSA chỉ kiểm Pod spec; VM reliability/vulnerability là tầng runtime khác. Điều tra VMM/node/guest errors mà không hạ PSS tự động.

### Tình huống 23 — Guest agent channel mở cho app

Untrusted container có thể tương tác với management API không được bảo vệ. **Phân tích:** làm tăng quyền lệnh guest/host; review transport access, auth, guest mounts và agent control separation. Không expose control sockets.

### Tình huống 24 — Developer có `pods/exec` trên mọi namespace

Team nghĩ Kata ngăn developer đọc secrets trong VM. **Phân tích:** quyền `pods/exec` vẫn có thể vào container guest context và đọc dữ liệu theo user/mount rights; giới hạn RBAC và audit.

### Tình huống 25 — Dùng Kata và tuyên bố “Confidential”

Không có TEE, remote attestation hay key release policy. **Phân tích:** microVM isolation khác memory confidentiality/attestation; công bố đúng guarantee thực.

### Tình huống 26 — VMM không hỗ trợ thiết bị cần thiết

Một GPU/device plugin workload đòi driver/passthrough chưa được Kata backend kiểm thử. **Phân tích:** cần support matrix của hardware/VMM/guest/IOMMU; không bật privileged/host device mount tùy tiện.

### Tình huống 27 — Host compromise

Attacker có quyền host root, team khẳng định secrets guest vẫn an toàn. **Phân tích:** với Kata thường, host là trusted base; muốn bảo vệ khỏi malicious host cần mô hình TEE/attestation riêng và kiểm I/O/secret flow.

### Tình huống 28 — VM sandbox crash ảnh hưởng nhiều containers cùng Pod

Một container gây guest kernel panic, các containers khác cũng mất. **Phân tích:** VM là Pod-level failure domain trong triển khai phổ biến; không đặt unrelated tenants trong cùng Pod.

### Tình huống 29 — Node autoscaler không provision đủ VMM binaries

Canary đã pass nodes cũ, scaled nodes mới fail. **Phân tích:** đưa Kata/CRI/guest image vào verified node bootstrap, canary new-node testing và label readiness attestation.

### Tình huống 30 — Audit chỉ ghi RuntimeClass name

Security dashboard báo 100% Kata isolation từ `spec.runtimeClassName`. **Phân tích:** đó mới là **coverage by intent**. Cần chứng thực handler mapping và sandbox VM creation, VMM/guest versions, runtime policy và exceptions.

### Câu hỏi tự kiểm nhanh

1. Kata có một guest kernel riêng hay cùng host kernel với `runc`? **Thường có guest kernel riêng trong VM.**
2. Mỗi container trong một Pod Kata có luôn có VM riêng? **Không.**
3. RuntimeClass handler tự cài VMM? **Không.**
4. Một node có `/dev/kvm` đã sẵn sàng production Kata? **Chưa đủ bằng chứng.**
5. RuntimeClass `overhead.podFixed` có giá trị chuẩn bất biến? **Không.**
6. Guest kernel patch khác host kernel patch? **Có.**
7. Kata mặc định chống host root độc hại và mã hóa guest memory? **Không.**
8. Kata tự cấp Kubernetes RBAC/NetworkPolicy? **Không.**
9. HostPath được mount vào guest có thể lộ host data mà không cần escape? **Có.**
10. `seccompProfile: RuntimeDefault` trên Pod có chứng minh host VMM dùng cùng filter? **Không.**
11. Có thể chạy Kata trên mọi cloud VM không cần nested virtualization? **Không bảo đảm.**
12. Server dry-run tạo VM thật? **Không.**
13. VMM/guest-agent version cần theo dõi độc lập với app image? **Có.**
14. Thay Kata sang `runc` khi lỗi có thể là security downgrade? **Có.**
15. VM boundary giải quyết API authorization bug không? **Không.**
16. Vì sao CNI/CSI phải được test lại? **Host–guest I/O path và support khác.**
17. Node memory pressure có liên quan guest kernel/VMM overhead không? **Có thể có.**
18. Confidential computing có cần threat model và attestation policy riêng? **Có.**
19. Pod Ready có chứng minh hypervisor không có CVE không? **Không.**
20. Có cần bảo vệ shim/VMM control sockets không? **Có.**

## 45. Tài liệu tham khảo và nguồn kiểm chứng theo phiên bản

Các đường dẫn dưới đây phục vụ tra cứu. **Không suy tính năng của một release Kata/VMM từ trang tài liệu tổng quát**: hãy đối chiếu Git tag/release notes, distribution support matrix, node/CRI config và các bản vá thực tế của tổ chức.

1. [Kata Containers — Trang dự án](https://katacontainers.io/) — mục tiêu sandbox VM và cộng đồng dự án.
2. [Kata Containers — Mã nguồn và tài liệu](https://github.com/kata-containers/kata-containers) — architecture, runtime components, build và release information.
3. [Kata Containers — Thư mục docs](https://github.com/kata-containers/kata-containers/tree/main/docs) — tài liệu đi kèm source tree; chọn đúng release/tag khi dùng production.
4. [Kata Containers — Releases](https://github.com/kata-containers/kata-containers/releases) — release notes và version-specific changes.
5. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — `runtimeClassName`, `handler`, `scheduling`, runtime overhead.
6. [Kubernetes — Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/) — cách scheduler/accounting xử lý runtime overhead.
7. [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — giao diện kubelet–container runtime.
8. [Kubernetes — RuntimeClass API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/runtime-class-v1/) — schema các trường RuntimeClass.
9. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod conditions, sandbox/restarts và lifecycle.
10. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted và giới hạn cấu hình.
11. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/audit/warn và exemptions.
12. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, capabilities, seccomp, AppArmor và SELinux.
13. [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — volume sources và lifecycle.
14. [Kubernetes — CSI](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — driver/storage integration; xem thêm CSI provider docs.
15. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — egress/ingress policy ngoài phạm vi VM.
16. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity và projected token.
17. [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — giới hạn tenant/resource tiêu thụ.
18. [Linux kernel — KVM documentation](https://docs.kernel.org/virt/kvm/index.html) — kernel virtualization primitives.
19. [QEMU — System Emulation documentation](https://www.qemu.org/docs/master/system/) — VMM/hypervisor architecture ở backend hỗ trợ.
20. [Cloud Hypervisor](https://github.com/cloud-hypervisor/cloud-hypervisor) — VMM dành cho cloud workloads; kiểm compatibility với bản Kata đã chọn.
21. [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI runtime config, Linux containers và boundaries.
22. [containerd](https://containerd.io/) — container runtime và plugin/shim ecosystem.
23. [CRI-O](https://cri-o.io/) — CRI implementation có thể tích hợp sandbox runtime theo configuration.
24. [gVisor documentation](https://gvisor.dev/docs/) — kiến trúc sandbox userspace làm phương án so sánh.
25. [Confidential Containers](https://confidentialcontainers.org/) — confidential workloads, attestation và trust models khác VM isolation thường.
26. [CNI project](https://www.cni.dev/docs/) — container networking interfaces và plugin model.
27. [CSI specification](https://github.com/container-storage-interface/spec) — container storage interface và driver semantics.
28. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — hardening còn cần khi dùng Kata.
29. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — kiểm soát Pod/node/cluster bổ sung.
30. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — bảo vệ và quan sát control-plane events.

### 45.1. Quy tắc tra cứu khi triển khai thật

Đối với **mỗi thay đổi** Kata/guest kernel/VMM/CRI:

1. Xác định version/build/deployment method chính xác.
2. Xem release notes và supported features/limitations của đúng tag.
3. Xác nhận CPU architecture, KVM/nested support, host kernel, VMM backend và CSI/CNI.
4. Kiểm security advisories/các CVE ảnh hưởng guest kernel, VMM, shim, agent và host kernel.
5. Test canary lên node mới, không chỉ node đã cấu hình lâu ngày.
6. Ghi benchmark và residual risk theo workload class.
7. Chỉ nâng policy/rollout sau change approval và có rollback.

### 45.2. Giới hạn bài học

Các YAML với `VERIFIED_DIGEST`, `example.invalid`, label `security.example.invalid/kata-ready` và số `podFixed` là **ví dụ không thể triển khai nguyên mẫu**. Các lab Python chỉ mô phỏng. Bài không dùng sản phẩm cụ thể của cloud provider và không xác nhận một bản phát hành Kata/CRI/backend nào đang hoạt động trên hệ thống của người học.

## 46. Tổng kết: microVM tạo thêm ranh giới, không xóa các ranh giới cũ

Kata Containers đưa container workflows vào **VM sandbox có guest kernel riêng** theo một kiến trúc phối hợp giữa Kubernetes/CRI, shim, VMM/KVM, guest image và guest agent. So với container dùng host Linux kernel trực tiếp, thiết kế này có thể thêm một lớp cách ly đáng giá giữa untrusted workload và host—đặc biệt khi cần tách các Pod/tenant trust domains.

Mười nguyên tắc cốt lõi:

1. **Hiểu unit isolation.** Kata thường sử dụng VM cho Pod sandbox; nhiều containers trong cùng Pod không mặc nhiên có VM boundaries riêng.
2. **Phân biệt host kernel và guest kernel.** Ứng dụng chủ yếu syscall vào guest; host VMM/KVM/virtual devices vẫn thuộc attack surface cần quản lý.
3. **Chứng minh implementation.** `runtimeClassName` và `handler` chỉ là mapping/intent; phải kiểm CRI, VMM, KVM, guest kernel và running sandbox evidence.
4. **Không bỏ hardening Pod.** Non-root, seccomp, AppArmor/SELinux, drop capabilities, hạn mounts, PSA và RBAC vẫn quan trọng; guest và host process policies cần xem riêng.
5. **Đánh giá các đường chia sẻ.** Virtiofs/CSI/PVC/Secrets/network/vsock/device passthrough tạo các paths cần phân quyền và harden; VM không tự chặn mọi file/credential/network access.
6. **Quản lý nhiều artifacts.** Ngoài image app còn có guest kernel/rootfs, agent, shim, VMM, KVM/host kernel và config; mỗi lớp cần provenance, patching, monitoring và rollback.
7. **Không nhầm với Confidential Containers.** Memory encryption và remote attestation không được kích hoạt chỉ nhờ Kata; muốn chống malicious host phải có mô hình TEE/trust/secret release riêng.
8. **Đo chi phí trên workload thật.** Cold start, host/guest memory, I/O, node headroom và scheduling overhead thay theo backend/config; đừng sao chép một số benchmark thành SLA.
9. **Chống downgrade không phê duyệt.** Nếu workload cần VM boundary để chạy untrusted code, fallback về `runc` phải được xem là security decision, không phải retry mặc định.
10. **Đóng quyết định bằng evidence.** Dùng runtime metadata, Platform attestations, guest/host security state, read-only observations, canary benchmark, audit, incident runbook và báo cáo PASS/FAIL/NOT_EXECUTED trung thực.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi cuối cùng không phải **“Pod có chữ Kata trong YAML chưa?”** mà là **“Workload đang chạy trong VM sandbox nào với guest/VMM/host phiên bản nào, điều gì vẫn được chia sẻ với host và tenants khác, policies nào thực sự enforce, và evidence nào chứng minh isolation phù hợp với rủi ro trong khi dịch vụ vẫn đạt SLO?”**










