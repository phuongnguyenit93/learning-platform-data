# Tiêu chí lựa chọn ranh giới container, máy ảo hoặc host riêng

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Cách ly nâng cao  
> **Bài học:** Tiêu chí lựa chọn ranh giới container, máy ảo hoặc host riêng  
> **Phạm vi:** Linux/container runtime, OCI, Kubernetes, sandbox runtime, máy ảo, máy chủ vật lý dành riêng, mô hình tin cậy, ra quyết định và xác minh kiểm soát.
>
> **Thông điệp cốt lõi:** Không có một kiểu cách ly luôn tốt nhất. Cần chọn ranh giới theo **ai có thể thực thi mã**, **mã có độ tin cậy đến đâu**, **tài sản phải bảo vệ nằm ở đâu**, **kẻ tấn công có thể làm gì nếu workload bị chiếm**, và **lớp nào thực sự ngăn được bước leo thang tiếp theo**. Container, Pod, VM và host riêng nằm ở những lớp khác nhau; triển khai một lớp không tự loại bỏ rủi ro ở các lớp khác.

## 1. Mục tiêu học tập, quy tắc lab và ngữ cảnh

Trong module **DEVSECOPS_CONTAINER_SECURITY**, người học đã tiếp cận image design, SBOM, quét lỗ hổng, ký image, registry, least privilege Linux, Pod/Kubernetes policy, secrets và runtime monitoring. Bài này kết nối các kiểm soát đó với **quyết định kiến trúc cách ly**: một workload nên được chạy trong container trên node dùng chung, container có runtime sandbox, VM, node/cluster tách riêng hay host vật lý dành riêng?

Sau khi học, bạn có thể:

1. Mô tả chính xác những gì một container chia sẻ với kernel/host và những gì VM thực sự tách được.
2. Phân biệt **Kubernetes Namespace, Pod, node, guest VM, máy chủ vật lý, cluster và tài khoản cloud**.
3. Phân biệt **container hardening**, sandbox syscall boundary, hardware-assisted virtualization, dedicated tenancy và physical isolation.
4. Lập threat model cho các workload có độ tin cậy khác nhau, kể cả mã khách hàng cung cấp, CI runners, plugins, ứng dụng tài chính, ML training và hệ thống nhạy cảm.
5. Sử dụng ma trận quyết định gồm **mức độ tin cậy, đặc quyền kernel, khả năng escape, dữ liệu, lateral movement, quy mô blast radius, latency, chi phí, vận hành, compliance và khả năng kiểm chứng**.
6. Chọn container, sandboxed container, VM hoặc host riêng có **giải trình, giả định và rủi ro tồn dư**, không theo khẩu hiệu.
7. Biết gVisor, Kata Containers, microVM và RuntimeClass giải quyết những khía cạnh nào, không đồng nhất chúng.
8. Thiết kế policy để workload không tự chuyển từ pool sandbox sang pool thường hoặc yêu cầu privileged/hostPath.
9. Xác minh lớp cách ly **thực** bằng metadata/runtime/config/audit thay vì chỉ đọc manifest.
10. Dùng 8 lab/tabletop an toàn để thực hành phân loại, lựa chọn, kiểm chứng và xử lý sự cố.
11. Thiết kế kế hoạch migration, canary/rollback, chi phí, DR và kiểm soát exceptions.
12. Nêu bằng chứng cần bổ sung khi không thể khẳng định một boundary đã được thực thi.

**Quy tắc an toàn chung:** Lab ưu tiên phân tích tình huống và lệnh **read-only** trên cluster/laptop sandbox được cấp quyền. Không yêu cầu tấn công kernel/hypervisor, chạy privileged Pod, truy cập host root filesystem, thao tác host socket, đọc Secret values, scan tenant khác, kiểm tra escape hay thay cấu hình node production. Mọi manifest chứa `registry.example.invalid` hoặc `sha256:<DIGEST>` chỉ phục vụ review; **không áp dụng trực tiếp**.

### 1.1. Mục tiêu không phải chứng minh "container không an toàn"

Container rất phù hợp cho code đáng tin cậy, workloads ngắn, microservices và hệ thống nội bộ khi hardening đúng. VM cũng không có bảo đảm tuyệt đối: hypervisor/firmware/shared control plane, guest credentials và network vẫn tạo đường tấn công. Host riêng có thể giảm đồng cư trú vật lý nhưng vẫn phụ thuộc nhà cung cấp cloud, firmware, IAM, remote management, backups và quy trình vận hành.

### 1.2. Bài tập đầu vào: ba ứng dụng khác nhau

- **A — Inventory API:** code của một team nội bộ, được review, chạy non-root, cần phục vụ TCP nhanh.
- **B — Code playground:** chạy code người dùng gửi, không được tin cậy, có thể thực thi syscall hoặc chạy chương trình mới.
- **C — Critical HSM-adjacent worker:** xử lý dữ liệu/keys rất nhạy cảm, có requirement về physical tenancy và audit.

Nếu chỉ nói “cả ba dùng Docker” hoặc “cả ba dùng VM vì VM an toàn hơn”, quyết định chưa đầy đủ. Phải chỉ ra nguồn threat, yêu cầu, ranh giới mục tiêu và rủi ro tồn dư của **từng** ứng dụng.

## 2. Bản đồ các ranh giới: từ process tới tài khoản cloud

### 2.1. Phân loại theo tầng

| Phạm vi | Đối tượng được tách | Thành phần vẫn có thể dùng chung |
|---|---|---|
| Linux process/UID | Danh tính UNIX, DAC, một phần view của process | Kernel và các hệ thống IPC được cấp |
| Linux namespaces/cgroups | Mount/PID/network/IPC/UTS/user views, giới hạn tài nguyên | **Kernel host**, kernel attack surface |
| OCI container | Process + rootfs + namespaces/cgroups/caps/LSM | Kernel host; node runtime/kubelet |
| Kubernetes Pod | Scheduling/network identity, tập containers | Containers trong Pod thường chia sẻ IP/localhost/IPC; mounted volumes có thể dùng chung |
| Kubernetes Namespace | Namespaced API objects và policy scoping | API server, cluster roles/controllers, nodes, kernel nếu cùng node |
| Dedicated Kubernetes node | Workload placement vào node riêng | Nếu node là cloud VM, physical host/hypervisor vẫn có thể chia sẻ |
| Sandboxed container | Thêm syscall mediation hoặc lightweight guest boundary | Tùy runtime, host kernel/hypervisor/VMM/control plane vẫn quan trọng |
| VM riêng | Guest kernel và bộ tài nguyên ảo hóa | Hypervisor, physical host, virtual networking, shared storage, cloud IAM |
| Dedicated physical host | Physical CPU/RAM/chipset/storage domain được cấp riêng theo contract | Provider management plane, BMC/firmware, network/backup, human admins |
| Dedicated cluster/cloud account | Kubernetes API/control-plane/IAM/resources theo scope | Có thể vẫn dùng chung provider, physical hosts, global services |
| Physically isolated environment | Không chia sẻ host vật lý theo yêu cầu cụ thể | Chuỗi cung ứng phần cứng, con người, network interconnect, updates |

Cột "vẫn chia sẻ" là **câu hỏi kiểm chứng** chứ không phải lỗ hổng đã được khai thác. Khi nói “một node riêng”, phải làm rõ node đó là bare metal, VM trên hypervisor shared hay VM được đặt trên dedicated host.

### 2.2. Sơ đồ tầng cách ly

```mermaid
flowchart TB
    APP["Application / untrusted code"] --> CONT["OCI container: namespaces, cgroups, caps, LSM"]
    CONT --> POD["Pod: shared localhost/volumes/SA identity"]
    POD --> RUNTIME{"Runtime isolation mode"}
    RUNTIME -->|"Standard runc"| KERNEL["Shared host kernel"]
    RUNTIME -->|"User-space sandbox e.g. gVisor"| SANDBOX["System-call mediation/user-space kernel"]
    RUNTIME -->|"VM-backed sandbox e.g. Kata"| GUEST["Guest kernel inside lightweight VM"]
    GUEST --> HYP["VMM/hypervisor/hardware virtualization"]
    SANDBOX --> HOST["Host kernel and sandbox runtime"]
    KERNEL --> HOST
    HYP --> HOST
    HOST --> PHYS["Physical host / BMC / firmware"]
    PHYS --> CLOUD["Cloud provider management / IAM / networking"]
```

Sơ đồ gộp các kiến trúc để so sánh, **không có nghĩa** mọi sandbox đều chạy nested trên cùng node hoặc gVisor luôn dùng một backend cố định. Cấu trúc thật phải đối chiếu với runtime/version/platform.

### 2.3. Câu hỏi phạm vi

Hãy hoàn thành câu: “Tenant A và tenant B **không chia sẻ** [kernel/guest kernel/hypervisor/host vật lý/API server/registry/cloud IAM/storage controllers], bởi vì [bằng chứng].” Nếu không điền được phần cuối, đừng gọi boundary đó đã được chứng minh.

## 3. Những khái niệm thường bị dùng thay cho nhau

### 3.1. Container không phải VM rút gọn

Một OCI container thông thường là tập process Linux có các hạn chế theo namespaces/cgroups/credentials/security profiles, **không có kernel riêng**. Docker/containerd/CRI-O thực hiện lifecycle, không làm process có host kernel riêng. Nếu workload chiếm kernel qua lỗ hổng hoặc được cấp `privileged`/hostPath/runtime socket, ranh giới có thể bị vượt qua.

### 3.2. VM có guest kernel riêng nhưng không tách mọi tài sản

Một VM thường chạy guest kernel riêng, dùng virtual CPUs/memory/devices do hypervisor/VMM cung cấp. Lỗi trong guest kernel không mặc nhiên là lỗi host kernel, nhưng VMM/device emulation, hypervisor, passthrough devices và management plane vẫn là attack surfaces.

### 3.3. Dedicated node không tự nghĩa dedicated host

Trong Kubernetes, `Node` có thể là một VM. Tách hai workload lên hai Kubernetes nodes cùng cloud account/availability zone **chưa chứng minh** chúng không chia sẻ underlying hardware. `nodeSelector` và `taints` là scheduling primitives, không phải cryptographic physical isolation.

### 3.4. Cluster riêng không tự đồng nghĩa host riêng

Hai Kubernetes clusters có thể chạy trên VM instances cùng physical fleet, chia sẻ registry, KMS root, VPC, GitOps controller hoặc organization admins. Một cluster riêng giúp tách API/etcd/controller blast radius nếu cấu hình độc lập, nhưng không tự chứng minh requirement "không đồng cư trú vật lý" đã đạt.

### 3.5. Bare metal cũng không đồng nghĩa air-gap

Dedicated bare-metal host có thể có IPMI/BMC, remote provisioning, firmware update agent, shared top-of-rack network, centralized monitoring và backup. Chạy trên bare metal không bảo đảm isolated control-plane/administration hoặc chặn supply chain compromise.

### 3.6. Sandboxed runtime không đồng nghĩa một mức bảo vệ duy nhất

Ví dụ gVisor triển khai cơ chế xử lý system calls và cô lập bằng user-space kernel, có các platform backends; Kata Containers chạy containers bên trong lightweight VMs với guest kernel. Tính năng và mức tách kernel khác nhau, nên chỉ nói “chạy sandbox” là thiếu chứng cứ.

## 4. Đặt mục tiêu an ninh trước khi chọn công nghệ

### 4.1. Mô hình threat actor theo quyền

| Actor | Quyền khởi đầu | Điều cần chặn |
|---|---|---|
| Untrusted input | Gửi HTTP/file/data | Từ data injection thành code execution |
| Compromised app process | Chạy code trong process | Đọc Secret không cần, lateral move, kernel escape |
| Untrusted plugin/job | Chạy arbitrary code trong workspace | Truy cập host/kernel/other tenants |
| Compromised sidecar | Gọi localhost và đọc mounted data | Ảnh hưởng main app/SA token |
| Compromised Pod SA | Kubernetes API verbs được grant | Cross-namespace/cluster privilege escalation |
| Node-privileged agent | Host kernel/filesystem/runtime access | Ảnh hưởng Pods cùng node, node IAM |
| Malicious co-tenant VM | Guest code ở VM khác | Hypervisor escape/side channels/shared devices |
| Registry/CI attacker | Đẩy/ký/phê duyệt artifact trái phép | Supply-chain compromise trên nhiều boundaries |
| Cloud/IAM administrator bị chiếm | Control-plane provisioning/keys | Host/VM/cluster/data compromise |
| Insider/physical attacker | BMC/console/storage access tùy scope | Firmware/physical data access |

Một threat model tốt gắn **khả năng** và **tài sản**, không mô tả attacker với mọi quyền rồi tuyên bố không công nghệ nào giúp ích.

### 4.2. Mục tiêu cách ly cần đo

- **Confidentiality:** workload B không đọc RAM/files/Secret/data của A hoặc host.
- **Integrity:** B không sửa image/processes/volumes/host policy của A.
- **Availability:** B không làm A mất CPU/memory/disk/network/storage/control-plane do resource abuse.
- **Privilege isolation:** B không nhận host root, kubelet, cloud IAM hoặc hypervisor privileges.
- **Tenant separateness:** B không ảnh hưởng blast radius được cam kết.
- **Auditability:** có bằng chứng chắc chắn image, runtime, kernel, VM placement và identity.
- **Recoverability:** nếu B bị chiếm, có cách replace/rebuild/contain mà không phá A.
- **Compliance:** boundary đáp ứng các yêu cầu được định nghĩa cụ thể, không chỉ từ vendor brochure.

### 4.3. Một câu security claim không đủ kiểm chứng

“Dịch vụ đã được containerized nên dữ liệu tenant tách biệt” là claim thiếu kiểm chứng. Phiên bản kiểm được:

> Tenant B chỉ có thể chạy workload trong sandbox runtime S trên node pool P; admission deny privileged/host namespaces và pin RuntimeClass, network policy deny access tới tenant A, cloud workload identity tách quyền, node/CRI evidence xác nhận mode S, và các negative tests đã được run ở T.

Nếu node pool P là shared VM fleet, claim **không** nên nói “host vật lý riêng”.

## 5. Kernel là ranh giới quan trọng nhất với container thông thường

### 5.1. Vì sao shared kernel có ý nghĩa?

Container Linux thường gọi cùng host kernel qua system calls. Nhiều khai thác kernel liên quan filesystem, networking, namespaces, eBPF, io_uring, keyrings, device drivers hoặc memory management; mức thực tế phụ thuộc kernel version/config, capabilities, seccomp/LSM và patches. Nếu attacker chiếm kernel, boundaries dựa trên kernel cũng có thể mất.

### 5.2. Defense-in-depth để giữ container an toàn hơn

- **User namespaces/rootless:** map container UID sang host unprivileged UID khi được hỗ trợ; giảm hậu quả container-root trong một số trường hợp, không sửa mọi kernel bug.
- **Drop Linux capabilities:** đặc biệt tránh `CAP_SYS_ADMIN`, `CAP_SYS_MODULE`, `CAP_BPF` khi không cần; review capability sets thực.
- **`allowPrivilegeEscalation: false`/NoNewPrivs:** chặn một số đường leo thang qua setuid/file capabilities.
- **Seccomp:** giảm bề mặt syscalls, dùng `RuntimeDefault`/profile có kiểm thực theo app.
- **AppArmor/SELinux:** Mandatory Access Control để giới hạn files/process/domain transitions.
- **Non-root UID/GID, readOnlyRootFilesystem, mount options:** giảm quyền sửa dữ liệu.
- **Cgroups/ResourceQuota/PID limits:** giới hạn một số đường DoS, nhưng không bảo đảm chống mọi noisy-neighbor.
- **Không privileged/hostPID/hostNetwork/hostPath:** tránh nối lại host namespaces.
- **Node patching/kernel LTS:** giảm exploit window, theo workload/kernel version.
- **Container runtime/kubelet/CRI credentials:** giảm đường chiếm host từ socket và management access.

### 5.3. Ví dụ Pod hardening để đọc

```yaml
# Snippet mang tính thiết kế, chưa triển khai được vì digest placeholder.
apiVersion: v1
kind: Pod
metadata:
  name: hardened-review
  namespace: sandbox-lab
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
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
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
```

Không dựa vào securityContext trên giấy để nói kernel thực sự đã enforce: phải xác định runtime hỗ trợ seccomp/LSM, image chạy non-root được và Pod có enforcement hiệu quả.

### 5.4. Giới hạn không thể che bằng YAML

Một zero-day kernel đặc thù bị khai thác từ một syscall vẫn có thể đe dọa host dù process non-root. Nếu threat model **cho phép chạy arbitrary adversarial code**, shared host kernel thường không là boundary đủ mạnh để đặt data rất nhạy cảm của tenant khác cạnh đó, dù hardening vẫn cần thiết.

## 6. VM: ranh giới guest kernel và phần còn chia sẻ

### 6.1. Đường từ guest tới host

Một guest VM có kernel riêng. Để tác động host hoặc VM khác, attacker có thể cần lỗi hypervisor/VMM, virtual devices, host services, shared storage/network, management plane hoặc quyền credentials. Đây là một boundary **khác loại** với kernel namespaces, nhưng không làm rủi ro bằng 0.

```mermaid
flowchart TD
    CODE["Untrusted code inside VM"] --> GUEST["Guest kernel / userspace"]
    GUEST --> VDEV["Virtual devices, virtio, device emulation"]
    VDEV --> HYP["VMM / hypervisor"]
    HYP --> PHYS["Physical CPU / memory / I/O"]
    HYP --> OTHER["Other tenant VMs if shared host"]
    GUEST --> CLOUD["VM credentials / metadata / cloud APIs"]
    CLOUD --> DATA["External storage/IAM resources"]
```

Một VM có guest kernel riêng nhưng credentials cloud quá rộng vẫn có thể lấy dữ liệu từ VM khác **qua API**, không cần hypervisor escape.

### 6.2. Lợi ích rõ nhất

- Giảm việc chia sẻ host kernel trực tiếp với mã khách hàng.
- Hỗ trợ guest kernel/OS khác và kernel-level isolation policy bên trong guest.
- Dễ phân chia theo VM identity/network/firewall/storage volumes.
- Cho phép snapshot/rebuild/replace guest phù hợp state management.
- Có thể dùng memory encryption/confidential computing theo platform khi threat model cần, nhưng đó là **cơ chế riêng** cần attestation và giới hạn rõ.

### 6.3. Chi phí và độ phức tạp

- Guest kernel/OS footprint và update cadence.
- Boot/cold-start thường lớn hơn process container, tùy VM/microVM/optimization.
- Resource overhead, overcommit decisions và noisy-neighbor hypervisor risks.
- Virtual networking, storage devices, snapshots, guest agents/metadata service.
- Phải patch guest **và** host hypervisor/VMM.
- Observability/incident response qua guest và host cần phối hợp.
- VM sprawl, image templates, golden images và license/platform support.

### 6.4. Khi nào VM hợp lý?

Khi người dùng/chủ thể được phép thực thi code nhưng không được tin với kernel host; khi cần guest OS/kernel riêng; khi blast radius tenant kernel phải tách; khi cần quản lý guest lifecycle/snapshot; hoặc khi organization yêu cầu guest-level isolation được chứng minh.

### 6.5. VM không tự bằng physical separation

Hai VMs được cấp riêng có thể chạy chung physical host theo scheduler của cloud. Nếu yêu cầu không đồng cư trú vật lý, phải dùng dedicated host/tenancy **được nhà cung cấp cam kết và có evidence**, không suy từ việc có hai VM instance IDs.

## 7. Dedicated physical host: có gì mạnh hơn và có gì chưa?

### 7.1. Dedicated host có thể giúp gì?

- Giảm/loại bỏ co-tenancy trên cùng server vật lý theo hợp đồng/implementation cụ thể.
- Đáp ứng một số yêu cầu về licensing, residency, key isolation hoặc hardware ownership.
- Có thể kiểm soát firmware/BIOS/BMC/TPM configuration ở mức cao hơn nếu bare-metal do tổ chức quản lý.
- Giảm một số shared-hypervisor/shared-cache co-tenant scenarios khi không có khách hàng khác trên host.
- Tăng tính kiểm chứng hardware inventory và eviction/retention policy.

### 7.2. Nhưng dedicated host không là đáp án mọi rủi ro

- Nếu chạy nhiều containers/VMs tenant khác nhau **trên cùng dedicated host**, nguy cơ giữa chính các workloads đó vẫn tồn tại.
- BMC/IPMI/firmware có privileges rất cao; vulnerability vẫn có thể xuất hiện.
- Shared cloud control plane, remote admin, VPC, DNS, KMS, registry, CI và backup vẫn là attack paths.
- GPU/NIC/SSD/accelerator có firmware/IOMMU/driver/device-level isolation riêng.
- Khi deprovision/reassign host, storage/RAM persistence, disk encryption/secure erase và asset lifecycle phải kiểm.
- Dedicated physical server không ngăn insider hoặc credentials của provider bị lạm dụng.
- HA/DR khó hơn nếu không có pool spare hoặc single-host failover design.

### 7.3. Không nhầm dedicated host với dedicated Kubernetes node

Một dedicated Kubernetes node thường đơn giản là **node pool chỉ dành cho workload**. Nếu node là VM trên shared cloud fleet, đó là **node-level workload placement isolation**, không phải physical tenancy. Kiểm cloud tenancy policy, hardware allocation/affinity, reservation IDs và nhà cung cấp.

### 7.4. Khi nào trả chi phí cho host riêng?

Khi threat model có hostile co-tenants ở physical/hypervisor level, yêu cầu compliance có văn bản cụ thể, workload cần full hardware/software/firmware control, proprietary acceleration/passthrough không an toàn để chia sẻ, hoặc contractual isolation. Đề xuất phải kèm **bằng chứng host allocation** và phương án vận hành dài hạn, không chỉ ghi “bare metal”.

## 8. Thứ tự mạnh/yếu không là đường thẳng

### 8.1. Không có “VM luôn an toàn hơn dedicated host” chung chung

Một container non-root trong một VM do team quản lý có thể phù hợp hơn VM guest chạy root với metadata IAM quá rộng; host riêng có thể thua về patch hygiene so với shared cloud VMs managed tốt. Rủi ro là **đa chiều**.

### 8.2. Một số trường hợp đối sánh

| Workload | Boundary có thể phù hợp | Điều khiến lựa chọn không hợp lệ |
|---|---|---|
| Stateless internal API, trusted code | Hardened containers on shared nodes | Pod privileged, external code execution không kiểm |
| Customer code runner | VM-backed sandbox, ephemeral VM per job | VM reuse không sanitize, broad cloud IAM |
| Logging sidecar trusted | App/native sidecar cùng Pod | Sidecar vendor không đáng tin hoặc cần hostPath/root |
| Container build CI runner nhiều tenants | Per-job VM/microVM và isolated credentials | Share Docker socket host giữa jobs |
| ML inference trusted model | Hardened container, dedicated pool tùy data/perf | Device passthrough/shared GPU risk chưa đánh giá |
| ML training user-provided code | VM/dedicated GPU pool, IAM isolation | Cross-tenant data, GPU reset không được chứng minh |
| Critical keys/HSM operations | HSM + VM/host dedicated tùy threat model | Secret xuất hiện trong process/logs, shared admin keys |
| Licensed proprietary software | Dedicated host/VM theo license | Chi phí/licensing claim không được kiểm |
| Kubernetes system agent | Dedicated managed node agent/pool | Tenant được tùy ý tạo privileged/hostPath Pods |

Bảng là **điểm khởi đầu**, không là chuẩn tối thiểu do vendor/luật tự quy định. Cần đo workload thật, risk acceptance và technical validation.

## 9. Sandboxed containers: giảm bề mặt host-kernel mà không đổi API của ứng dụng quá nhiều

### 9.1. Khái niệm chung

“Sandboxed container” thường chỉ việc chạy OCI container qua một runtime bổ sung lớp bảo vệ giữa process và host, ví dụ xử lý system calls bằng user-space kernel hoặc chạy process trong lightweight VM. Nó không phải một chuẩn bảo mật duy nhất. Một sandbox có thể tương thích `containerd`/Kubernetes nhưng khác nhau về:

- Host kernel syscall exposure.
- Guest kernel tồn tại hay không.
- Hỗ trợ cgroups/seccomp/AppArmor/SELinux/namespaces.
- Filesystem mount/volume semantics và performance.
- Network stack/ports/DNS và Service mesh integration.
- Tính khả dụng của GPUs, FUSE, eBPF, ptrace, `io_uring` và drivers.
- Security update lifecycle và khả năng chứng minh runtime thực chạy.

### 9.2. gVisor

gVisor (runtime thường dùng `runsc`) thực hiện một phần lớn Linux syscall interface trong một **user-space kernel** gọi là Sentry, cung cấp lớp trung gian giữa ứng dụng và host. Nó có các backends/platform implementations khác nhau, có thể dùng cơ chế kernel-assisted, nên **không mô tả chung gVisor là “một VM guest kernel Linux riêng”**.

Ưu điểm tiềm năng:
- Giảm diện tiếp xúc trực tiếp giữa app syscalls và host kernel.
- Tương thích các hệ thống container workflows cho nhiều Linux apps.
- Phù hợp workloads thực thi code không tin cậy khi tương thích đã kiểm.
- Có mô hình update/cô lập riêng cho Sentry/Gofer/host interactions.

Giới hạn:
- Một số syscalls/features/performance khác standard runc.
- Host, container runtime, sandbox Sentry và filesystem/network interfaces vẫn cần patch.
- Không tự cấp dedicated physical host hoặc cloud IAM isolation.
- Debugging/performance profiling/network behavior cần test lại.
- Không được hứa mọi loại GPU/eBPF/kernel module/ptrace đều hoạt động.

### 9.3. Kata Containers

Kata Containers triển khai containers trong **lightweight virtual machines** với guest kernel riêng và hypervisor/VMM backend. Nó giữ hướng tiếp cận OCI/container workflow nhưng đường tách host kernel khác standard container. Kata thích hợp khi muốn có hardware-assisted virtualization boundary trong nền tảng container; tradeoffs gồm guest kernel, image/VM runtime, storage/network integration và operational footprint.

### 9.4. Đừng lấy cùng tên “sandbox” để thay đổi requirement

| Yêu cầu | Sandboxed runtime user-space syscall mediation | VM-backed sandbox |
|---|---|---|
| Cách xử lý syscalls | Phần lớn được Sentry/userspace layer trung gian | Guest kernel xử lý trong VM |
| Guest Linux kernel riêng | Không theo mô hình gVisor thông thường | Có |
| Host-kernel exposure | Giảm thông qua interface trung gian | Giảm nhờ VM/hypervisor boundary |
| Hypervisor/device attack surface | Tùy backend/runtime | Có VMM/virtual device paths |
| Compatibility | Test syscalls/filesystem/network | Test kernel/VM/virtio/network/storage |
| Overhead | Không mặc định bằng VM | Boot/memory/VM boundary overhead |
| K8s integration | Runtime handler/RuntimeClass khi được cấu hình | Runtime handler/RuntimeClass khi được cấu hình |
| Security proof | Runtime handler, actual sandbox process/version, policy | Runtime handler, guest/VMM/VM identity, policy |

Không xếp gVisor và Kata bằng một cấp điểm "security 4/5" chung cho mọi threat. Cả hai đều có attack surfaces phải đánh giá theo code/workload cụ thể.

## 10. MicroVM: tối ưu hóa virtualization cho workloads ngắn hạn

### 10.1. MicroVM khác gì full VM?

MicroVM thường thiết kế guest footprint nhỏ, device model tối giản, boot nhanh và phù hợp high-density/ephemeral workloads. Ví dụ Firecracker sử dụng KVM trên Linux host để chạy microVM với VMM/device model tối giản. Nó **vẫn là virtualization boundary**, không phải Linux namespace mở rộng.

### 10.2. Use cases

- Multi-tenant functions-as-a-service hoặc per-request/per-job sandbox khi workload trust thấp.
- CI runners chạy arbitrary builds với credential isolation.
- Preview environments hoặc tasks cần guest kernel riêng nhưng khởi chạy nhiều lần.
- Untrusted user code execution với short-lived root filesystem.
- Một số workloads cần per-tenant state isolation tốt hơn containers shared kernel.

### 10.3. Chi phí thực tế cần đo

- Boot từ cold start; snapshot/restore (nếu có) cần bảo đảm freshness/isolation.
- Guest RAM baseline và overcommit pressure.
- I/O virtualization/overlay volumes và network setup latency.
- Image distribution/rootfs caching, per-job orchestration.
- Snapshot chứa memory secrets? Có yêu cầu wipe/encrypt/version/expiry.
- Guest kernel vulnerability remediation/patch.
- Network and storage tenancy per microVM.
- Maximum guests per host và saturation under load.
- VMM/hypervisor version support và incident debugging.

### 10.4. MicroVM không tự “chặn exfiltration”

Nếu untrusted code có quyền cloud metadata endpoint hoặc secret token và public egress, microVM isolation kernel **không ngăn** data exfiltration theo các quyền đó. Cần cloud IAM tối thiểu, deny default egress, metadata service restrictions, mount minimization và rate limiting.

## 11. So sánh lợi ích, rủi ro tồn dư và tín hiệu chọn

| Giải pháp | Mục tiêu phù hợp | Rủi ro còn lại | Lưu ý |
|---|---|---|---|
| Standard hardened OCI container | Trusted app, latency thấp, high-density | Shared kernel, node runtime, Pod credentials | Rất tốt với workload đáng tin và hardening đầy đủ |
| Rootless/user-namespaced container | Giảm host UID/root privileges | Kernel vẫn shared; driver support | Không thay user-space malicious code sandbox |
| User-space sandbox (gVisor) | Reduced host syscall exposure, untrusted code khi compatible | Sandbox implementation, host/network/shared API | Test syscall/network/filesystem compatibility |
| VM-backed sandbox (Kata) | Guest-kernel isolation trong container workflow | VMM, guest kernel, storage/network, host | Cần runtime handler/guest attestation evidence |
| Dedicated VM per tenant/job | Guest kernel + lifecycle/isolation | Hypervisor/cloud IAM/storage/shared host | Patch guest + host, delete/restore hygiene |
| Dedicated K8s node pool | Separate kubelet/kernel per node; scheduling | Shared cluster/controllers/network; underlying physical placement | Khóa node placement qua admission |
| Dedicated cluster | Tách API/etcd/cluster RBAC/controller blast radius | Shared cloud/account/network/hosts có thể còn | Tăng control-plane/upgrade/operations cost |
| Dedicated physical host | Physical co-tenancy isolation theo contract | BMC/firmware/provider IAM/ops/DR | Chứng minh actual hardware tenancy và erasure |
| Dedicated cloud account + host/cluster | Stronger IAM/billing/control plane segmentation | Provider/global services/humans/supply chain | Requires org governance & cross-account network controls |

### 11.1. Không so sánh nhầm cái khác tầng

Một **dedicated node** thường chứa **containers hoặc VMs**. Một **dedicated physical host** cũng có thể chạy **VMs**. Một **dedicated cluster** có thể nằm trên **shared VMs**. Do đó decision không phải “chọn một trong đúng ba nút”; đúng hơn là tổ hợp:

```text
Workload boundary:
  standard container / sandbox / VM

Placement:
  shared node / dedicated node pool / dedicated physical host

Control-plane boundary:
  shared cluster / isolated cluster

Identity/data boundary:
  shared account with restricted IAM / dedicated account + storage/keys
```

Tổ hợp này giúp tránh tình huống đầu tư physical host nhưng vẫn chia sẻ cloud admin credentials giữa các tenants.

## 12. Tiêu chí ra quyết định: tách hard requirements và optimization

### 12.1. Nhóm hard gates

Trước khi so performance/cost, hỏi các điều kiện **không được thương lượng**:

1. Có requirement bằng hợp đồng phải **không đồng cư trú vật lý** với tenant khác không?
2. Có requirement về **guest kernel isolation**, hoặc cấm shared host kernel không?
3. Có arbitrary customer code, attacker-controlled container image, plugin native code, build scripts hay shell execution không?
4. Có driver/kernel module/privileged access, GPU/DMA/pass-through, eBPF hoặc host integrations không?
5. Dữ liệu có mức impact nào nếu node/cluster/cloud admin bị compromise?
6. Có yêu cầu pháp lý/điều khoản chỉ được dùng tài nguyên tại region/host/site cụ thể?
7. Workload có bắt buộc chạy guest OS/kernel khác Linux host không?
8. Có bằng chứng độc lập chứng minh physical allocation, guest boundary hoặc hardware attestation theo yêu cầu không?

Nếu requirement vật lý rõ ràng yêu cầu dedicated host, một container Sandbox không thể thay **bằng chứng physical allocation**. Nếu requirement guest kernel riêng, rootless container vẫn dùng host kernel và không đủ.

### 12.2. Nhóm soft criteria cần cân bằng

- Latency và cold-start p50/p95/p99.
- CPU utilization, context-switch/syscall cost, per-workload memory baseline.
- Network throughput/packets per second và storage IOPS.
- Density, scheduling elasticity, noisy-neighbor performance.
- Số lượng workload và tỷ lệ churn.
- Chi phí infra + con người + patches + CI + monitoring + DR.
- Hỗ trợ GPU/accelerators, kernel features, eBPF/ptrace/sidecars.
- Operational complexity và upgrade risk.
- Forensics/observability support, compliance auditability.
- Recovery/rollback strategy và availability SLO.

**Không tính điểm chi phí trước hard gates.** Giải pháp rẻ nhưng không đáp ứng requirement về khách hàng/attacker/code trust phải loại trước.

### 12.3. Ma trận câu hỏi theo threat

| Câu hỏi | Nếu “có” | Hướng cần xét |
|---|---|---|
| Người khác có thể nộp arbitrary code? | Assume malicious guest process | Sandbox/VM per tenant/job |
| Mã được review, signed, không dynamic exec? | Trust cao hơn nhưng RCE vẫn có | Hardened container có thể đủ |
| Có nhiều tenants trên cùng node kernel? | Escape blast radius lớn | Separate nodes/VM-backed sandbox |
| Bắt buộc không share hardware với đối thủ? | Physical co-tenancy prohibited | Dedicated physical host/contract |
| Workload cần custom kernel/module? | Conflict với restricted containers | VM hoặc host managed riêng |
| App cần bare-metal GPU/RDMA? | Device pass-through tradeoffs | Dedicated pool/host, IOMMU review |
| Cloud IAM access cross tenants? | Boundary phá qua API | Separate IAM/account independent |
| Very tight cold-start budget? | VM overhead có thể đắt | Container/sandbox optimization, đo thật |
| High compliance evidence needed? | Claims phải audit được | Hosted/dedicated solution với proofs |
| Data residency/hardware chain constraints? | Provider/site constraints | Region + tenancy + storage controls |

## 13. Risk tiers và quyết định sơ bộ

### 13.1. Thang bốn nhóm workload mang tính định hướng

| Tier | Mã và đầu vào | Blast-radius expectation | Candidate boundary |
|---|---|---|---|
| T0 — Trusted internal | Code được review, không arbitrary user native code | Workload-level least privilege | Hardened container shared node |
| T1 — Semi-trusted | Third-party SDK, plugin constrained, moderate data | Limit kernel exposure and cross-service paths | Hardened container + sandbox khi phù hợp |
| T2 — Untrusted executable | User scripts/builds/code evaluation | Assume guest process compromised from start | VM-backed sandbox hoặc per-job VM; segregated identities |
| T3 — High-assurance isolated | Hostile tenants, extreme data sensitivity hoặc physical mandate | Strong independence + evidence | Dedicated tenant VM/cluster/host/account as specified |

Tier do organization định nghĩa từ threat model, **không là tiêu chuẩn pháp luật hoặc chứng nhận**. Một T0 API có quyền production cloud-admin là thiết kế rủi ro cao dù code đáng tin. Một T2 sandbox với shared SaaS control-plane credentials vẫn thiếu isolation.

### 13.2. Các câu hỏi bắt buộc khi chuyển tier

- Chứng cứ về nguồn code/trust đã thay đổi chưa?
- Có thêm runtime code loading hoặc `exec` theo input người dùng không?
- Có app-to-app trust assumptions qua localhost/volumes không?
- Có mới hostPath, Docker socket, `privileged` hay external IAM role?
- Có khách hàng/region/hardware tenancy requirements mới?
- Scan/image signer/provenance đã qua kiểm tra mới chưa?
- Performance/latency phù hợp candidate isolation đã đo trên workload representative chưa?

### 13.3. Quy tắc bảo vệ khi không đủ dữ kiện

Nếu người dùng có quyền nộp native executable mà bạn không biết mức sandbox thật đang chạy, **không đặt họ cạnh sensitive tenants trên shared kernel chỉ vì chi phí rẻ**. Tạm dùng placement an toàn hơn hoặc deny job cho đến khi có evidence; không cần thử container escape thực để biết threat model thiếu.

## 14. Ma trận scoring có trọng số: hỗ trợ, không thay hard gates

### 14.1. Cách dùng

Sau khi loại các giải pháp không đáp ứng hard requirements, chấm các candidate còn lại theo tiêu chí **có số đo**. Đây là mô hình ra quyết định nội bộ minh họa, không là chuẩn chứng nhận. Chọn điểm 1–5 (5 tốt hơn) cùng trọng số tổng 100%.

| Tiêu chí | Trọng số ví dụ | Container | Sandboxed container | VM | Dedicated host |
|---|---:|---:|---:|---:|---:|
| Giảm blast radius cho untrusted code | 30% | 1 | 3 | 4 | 4 |
| Hiệu năng/latency | 20% | 5 | 3 | 3 | 4 |
| Tốc độ provision và elastic scaling | 15% | 5 | 4 | 3 | 2 |
| Khả năng tương thích app/kernel | 10% | 5 | 3 | 4 | 5 |
| Chi phí vận hành | 10% | 5 | 3 | 3 | 1 |
| Forensics/audit evidence | 10% | 3 | 3 | 4 | 4 |
| Recoverability/DR | 5% | 5 | 4 | 4 | 2 |

**Giả định:** mọi candidate đều đáp ứng hard gates (nếu không, loại trước), bare-metal host chạy workload tenant riêng, không dùng chung giữa tenants. Điểm ví dụ không đo sản phẩm/thời điểm thực, chỉ cho thấy cách bàn luận.

### 14.2. Tính điểm minh họa

```text
Container:   0.30*1 + 0.20*5 + 0.15*5 + 0.10*5 + 0.10*5 + 0.10*3 + 0.05*5 = 3.60
Sandbox:     0.30*3 + 0.20*3 + 0.15*4 + 0.10*3 + 0.10*3 + 0.10*3 + 0.05*4 = 3.20
VM:          0.30*4 + 0.20*3 + 0.15*3 + 0.10*4 + 0.10*3 + 0.10*4 + 0.05*4 = 3.55
Dedicated:   0.30*4 + 0.20*4 + 0.15*2 + 0.10*5 + 0.10*1 + 0.10*4 + 0.05*2 = 3.40
```

Các con số là **điểm giả định để tập tính**, không chứng minh standard container bảo mật hơn VM vì điểm tổng cao. Với T2 arbitrary code, standard container có thể **không vượt hard gate guest/kernel isolation** nên phải loại, dù điểm weighted của nó đẹp. Với physical mandate, dedicated host phải pass binding hardware allocation/tenancy proofs trước khi cân điểm.

### 14.3. Cách tránh “điểm số hóa” cảm giác an toàn

- Chỉ chấm criteria có evidence: benchmark report, incident history, audit docs, cost model.
- Ghi owner/data timestamp cho từng điểm.
- Cho khoảng bất định (ví dụ compatibility chưa test = unknown), không tự gán 3/5.
- Không dùng weighted sum để bù một non-negotiable requirement.
- Thực hiện sensitivity analysis: thay đổi trust weight và cost weight, quyết định có đổi không?
- Mọi kiến trúc đều cần threat-model sign-off, không chỉ score.

## 15. Hiệu năng và chi phí: phải benchmark theo workload thật

### 15.1. Các chỉ số nên đo

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Cold start | p50/p95/p99 từ request tới app ready | Phù hợp serverless/short jobs |
| Compute | CPU-sec per task, syscall-heavy time | Sandbox syscall/VMM overhead |
| Memory | Idle/RSS/PSS per sandbox/VM | Density, node capacity |
| Network | p99 latency, throughput, conn/s | Proxy/virtual network costs |
| Filesystem | read/write ops, fsync latency | Shared volume/virtio/overlay |
| Acceleration | GPU utilization, DMA/passthrough metrics | Device support/security |
| Scaling | maximum safe concurrent workloads | Capacity/queue/storm control |
| Isolation | measured deny/allow tests and runtime evidence | Security acceptance gate |
| Operations | patch frequency, MTTR/restore time | SRE sustainability |
| Cost | infra + licensing + ops + DR per job/tenant | Total cost of ownership |

### 15.2. Benchmark không làm rò dữ liệu production

Chạy benchmark với synthetic data và images từ registry lab; không cấp production tokens hoặc private customer datasets. Dùng cùng workload code/inputs, vùng địa lý, node classes và resource reservations; ghi versions của kernel/VMM/guest, gVisor/Kata/CRI, CNI/CSI, image digest và sampling periods.

### 15.3. Đừng đánh đồng throughput với isolation

Một container standard có p99 latency tốt hơn VM trong benchmark giả không nói gì về độ an toàn của guest kernel. Ngược lại, một dedicated host có hiệu năng tốt nhưng không có failover capacity/DR có thể giảm availability mạnh.

### 15.4. Chi phí ẩn cần tính

- Cluster/node pool quản lý riêng và admission policies.
- Patch/upgrade kernel, guest OS, VMM, firmware, BMC.
- VM image management, snapshot encryption, secure deletion.
- Debug/observability cross-boundary và staff training.
- Sử dụng tài nguyên thấp vì dedicated capacity.
- HA/DR spare hardware hoặc reserved quotas.
- Security incident cost, compliance audits, licensing/support costs.

## 16. Confidentiality, compliance và tenant contractual isolation

### 16.1. Compliance là yêu cầu cụ thể, không là tên công nghệ

Một hợp đồng có thể yêu cầu "dedicated physical host", "separate VM", "separate encryption key", "EU region", "separate cloud account" hoặc "logical tenant isolation". Chúng **khác nhau**. Việc ứng dụng dùng VM không tự đạt mọi yêu cầu PCI DSS, HIPAA, GDPR hoặc quy định nội bộ. Xác định phiên bản chuẩn/điều khoản, trách nhiệm shared-responsibility và evidence cần có.

### 16.2. Câu hỏi pháp lý/khách hàng nên chuyển thành kiểm chứng kỹ thuật

| Điều khoản | Bằng chứng cần chứng minh |
|---|---|
| Không đồng cư trú physical với tenant khác | Provider dedicated host allocation, instance placement/tenancy details |
| Dữ liệu không rời region | Storage/network/backup/replication locality, cloud service geography |
| Isolated encryption keys | KMS key policy/ownership, separation of duties, rotation |
| Independent administrative control | Dedicated account/roles, break-glass logs, SSO/MFA |
| Isolated Kubernetes control plane | Dedicated cluster API/etcd/controllers, not namespace only |
| Independent incident blast radius | Role mappings, network and storage isolation, exercised IR |
| Workload must run confidentially from host operator | Specific confidential computing feature + measured attestation and threat limits |
| Hardware wipe before reallocation | Lifecycle policy, secure erase cryptographic evidence and asset logs |

### 16.3. Confidential computing không là từ đồng nghĩa VM

Confidential VM/TEE technologies có thể bảo vệ một phần memory/code trong runtime trước một số cấp host/provider threats, tùy CPU và implementation. Chúng thường cần attestation, verified boot measurement, key release policy và threat-model constraints. Không suy rằng "VM encrypted RAM" mặc nhiên bảo vệ trước mọi malicious admin, DMA/device side channel hoặc compromised guest.

### 16.4. Data classification và blast radius

Nếu dữ liệu có độ nhạy cao nhưng service không cần arbitrary code, hardened container trong dedicated VM có thể là lựa chọn tốt với IAM/data controls; nếu có arbitrary code và high-value secrets, thêm sandbox/VM hoặc tách host/keys theo policy. **Tài sản nào nằm cùng trust boundary mới là điều quan trọng**, không chỉ label “Confidential”.

## 17. Kernel, driver, eBPF và yêu cầu privileged: khi nào container thường không phù hợp?

### 17.1. Nhiệm vụ liên quan host kernel

Một số ứng dụng yêu cầu load kernel modules, thay host networking, quan sát syscalls toàn node, dùng eBPF hooks hoặc điều khiển block devices. Nếu chạy chúng trong container thường với `privileged: true`, mount `/lib/modules`, `/sys`, `/proc`, `/var/run/containerd/containerd.sock` hay Docker socket, bạn đã cho ứng dụng nối tới host boundary.

### 17.2. Quy trình xem xét

1. Xác định **tính năng kernel** thực sự cần: driver, eBPF map, packet capture hay system management?
2. Có thể dời hoạt động đó sang **platform-managed node agent** với approvals và quyền rất hẹp không?
3. Workload là trusted code của platform hay code do tenant đưa vào?
4. Nếu cần guest kernel tùy chỉnh, VM/VM-backed sandbox có hỗ trợ driver đó không?
5. Nếu cần host hardware passthrough, tách node/host nào để giảm blast radius?
6. Có thể dùng managed API thay vì host privileges không?
7. Có đủ kernel patch/reboot/forensic capability không?
8. Nếu Pod policy phải exempt Restricted, owner và TTL được duyệt thế nào?

### 17.3. Không dùng rootful/privileged như sửa lỗi nhanh

`CAP_SYS_ADMIN` thường mở rất nhiều thao tác đặc quyền; `privileged` không chỉ là “cho container chạy lệnh root”. Nếu thiếu quyền mount một directory, hãy sửa ownership/volume semantics hoặc thiết kế runtime trước; không chuyển workload lên shared host với privileged chỉ để vượt permission denied.

### 17.4. Khi phải dùng node agent

Node agents như CNI/CSI/monitoring có thể yêu cầu quyền host. Hãy:
- Đặt agents thuộc trusted platform pool.
- Dùng image digest signer/repo được phê duyệt.
- Giảm capabilities/host mounts từng mục.
- Giới hạn Node/ServiceAccount/cloud IAM.
- Bảo vệ taints/node selectors và admission.
- Audit node/agent updates và thay agent bằng canary.
- Không cho tenant tự deploy một bản agent vào `kube-system`.

## 18. GPU, accelerators và thiết bị I/O: boundary không chỉ ở CPU

### 18.1. GPU có thể phá giả định tách RAM

GPU/NPU/FPGA thường có driver và firmware riêng, device memory, DMA, shared queues, cache hoặc vendor virtualization features. Dùng một GPU cho nhiều tenants có thể mở risk về side channels/data remnants, driver vulnerabilities hoặc resource interference; mức rủi ro phụ thuộc phần cứng/driver/isolation mechanism được chứng minh.

### 18.2. Thiết kế lựa chọn

| Scenario | Boundary nên đánh giá | Evidence bắt buộc |
|---|---|---|
| Trusted inference models cùng team | Shared GPU pool + hardening | GPU reset/isolation behavior, workload IAM |
| Untrusted model code | VM/dedicated GPU pool hoặc host | Guest/driver compatibility, DMA/IOMMU |
| Multi-tenant GPU partitioning | Vendor-supported partition/vGPU | Memory isolation, firmware versions, tenancy guarantees |
| PCIe passthrough | VM/host isolation, IOMMU config | Device ownership, host/guest drivers, reset lifecycle |
| Sensitive regulated training | Dedicated host/account/keys tùy contract | Physical tenancy, storage wipe and audit |
| CPU-only untrusted code | VM-backed sandbox có thể đơn giản hơn | Kernel/VM runtime and network policy |

### 18.3. Những điều không nên mặc định

- Kubernetes device plugin cấp GPU không tự tạo physical isolation.
- MIG/vGPU feature names không thay threat-model review.
- VM passthrough thiết bị vẫn có IOMMU/driver/firmware attack surfaces.
- GPU memory có thể yêu cầu explicit reset/secure teardown giữa tenants.
- Scheduler taint/label không chứng minh tenant không sửa placement.
- Dedicated GPU node là node-level separation; không mặc nhiên dedicated physical server nếu node chạy VM.

### 18.4. Bằng chứng sau Job

Ghi GPU model, driver/kernel versions, partition/tenant assignment, node identity, runtime handler, device reset/scrub status và cloud provider allocation policy — **không** dump model weights hoặc training data nhạy cảm vào ticket.

## 19. Kubernetes: RuntimeClass giúp chọn runtime, không tự bảo vệ quyền chọn

### 19.1. RuntimeClass là gì?

Kubernetes `RuntimeClass` cho phép Pod khai `runtimeClassName` để chọn container runtime handler được cấu hình bởi CRI/node. Handler đó có thể dẫn tới OCI runtime standard, gVisor, Kata hoặc implementation khác. Nó cũng có thể mang `scheduling` constraints và `overhead` khi nền tảng cấu hình phù hợp.

**RuntimeClass không tự cài sandbox runtime**, không tự xác minh kernel/VM đã tạo và không tự bảo đảm tenant chỉ chọn class được phép. Node runtime configuration và admission RBAC mới là nơi quyết định khả năng thực.

### 19.2. Mẫu Pod mang tính review

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-job-review
  namespace: sandbox-lab
  labels:
    security-tier: untrusted
spec:
  runtimeClassName: kata-isolated
  automountServiceAccountToken: false
  serviceAccountName: untrusted-job
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: task
      image: registry.example.invalid/lab/task@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

Đây là dữ liệu **tabletop**; class `kata-isolated` có thể không tồn tại, node/CRI có thể chưa cài Kata, và image/UID thật chưa kiểm. **Không triển khai nguyên văn.**

### 19.3. Ví dụ RuntimeClass operator phải review

```yaml
# Review-only cluster-scoped object; không tạo nếu không có quyền platform operator.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: kata-isolated
handler: kata
overhead:
  podFixed:
    memory: "160Mi"
    cpu: "100m"
scheduling:
  nodeSelector:
    isolation-tier: vm-sandbox
  tolerations:
    - key: isolation-tier
      operator: Equal
      value: vm-sandbox
      effect: NoSchedule
```

`overhead` ở đây là **con số giả định cho minh họa**, không phải overhead chuẩn của Kata hoặc một VMM cụ thể. Phải đo và cấu hình theo deployment thật. RuntimeClass handler `kata` phải tồn tại/configured trên mọi node phù hợp; chỉ có metadata object không khởi tạo được VM.

### 19.4. Rủi ro policy downgrade

Nếu attacker có quyền tạo Pod có `runtimeClassName: runc` hoặc bỏ `runtimeClassName` trong namespace sandbox, workload untrusted có thể chạy standard runtime, phá thiết kế. Admission policy phải **bắt buộc đúng class** theo namespace/tenant/workload, ngăn khai `hostNetwork`/`privileged`/`hostPath` và ghi audit.

### 19.5. RuntimeClass và Node labels không bảo vệ nhau tự động

Người có quyền patch Nodes có thể đổi label `isolation-tier=vm-sandbox`; người có quyền tạo Pods có thể set `nodeName`/tolerations theo cơ chế nếu admission thiếu coverage. Bảo vệ cả Node/Namespace labels, admission workload fields, scheduling permissions và runtime handler actual setup. Không coi taint là security boundary tự thân.

## 20. Tách tenant: scheduling, ServiceAccount, network và storage

### 20.1. Tenant isolation không kết thúc ở RuntimeClass

Một code runner trong VM-backed sandbox vẫn có thể:
- Dùng Pod ServiceAccount token nếu được mount.
- Gọi external cloud metadata APIs theo network permissions.
- Truy cập object storage bị IAM grant quá rộng.
- Gửi traffic tới các Services khác nếu CNI cho phép.
- Ghi/shared PVC theo mount permissions.
- Tấn công admission/control-plane qua API có grants.
- Làm nghẽn network/DNS/control-plane qua traffic nếu thiếu quotas/rate limits.

Cần model host-kernel boundary **và** API/data-plane access boundaries.

### 20.2. Architecture nhiều lớp cho untrusted jobs

```mermaid
flowchart TD
    REQUEST["User submits untrusted code"] --> FRONT["Authenticated job API + rate limits"]
    FRONT --> SCHED["Job controller with narrow SA"]
    SCHED --> POLICY["Admission: pinned image, RuntimeClass, PSA Restricted"]
    POLICY --> VM["Per-job sandbox/VM on isolated node pool"]
    VM --> NETWORK["Default-deny egress, explicit artifact endpoint"]
    VM --> STORE["Scoped job storage + per-job keys"]
    VM --> AUDIT["No cloud-admin token, time budget, logs/telemetry"]
    VM --> CLEAN["Terminate, wipe/reset, revoke tokens"]
    NETWORK --> MON["Traffic/audit metrics"]
    STORE --> MON
    AUDIT --> MON
    CLEAN --> MON
```

### 20.3. Số lượng controls cần xác minh

| Plane | Câu hỏi | Control |
|---|---|---|
| Build/supply chain | Chạy image nào? | Digest/signature/provenance/registry |
| Scheduling | Chạy ở node/class nào? | RuntimeClass + protected labels/admission |
| Process/syscall | Chạm kernel nào? | VM-backed runtime/gVisor/LSM/seccomp/caps |
| Kubernetes API | ServiceAccount có quyền gì? | Dedicated SA, RBAC, no automount khi không cần |
| Network | Job có thể gọi gì? | CNI NetworkPolicy, proxy/egress gateways, DNS |
| Data | Có đọc volumes/Secret tenant khác? | Namespaced PVC, IAM/data tenancy, encryption |
| Device | Có dùng GPU/NIC/accelerator shared? | Passthrough/virtualization/IOMMU/reset |
| Lifecycle | Có để lại artifact/traces giữa jobs? | Wipe, ephemeral creds, TTL, logs retention |
| Admin/ops | Ai sửa policy/labels/sandbox runtime? | Privileged roles, audit, two-person change |
| Compliance | Có chứng minh physical/region/data separation? | Cloud allocation and evidence reports |

## 21. Network isolation: VM không tự chặn đường API

### 21.1. Cấu hình có thể an toàn ở kernel nhưng rủi ro ở mạng

Một VM chứa untrusted code có thể bị giới hạn syscalls host nhưng được route vào production database qua VPC security group rộng hoặc Kubernetes Service không auth. VM boundary **không phải** firewall hay authorization layer.

### 21.2. Những tầng cần xét

- Kubernetes NetworkPolicy/CNI cho Pod traffic.
- VM guest firewall, virtual switch, hypervisor networking.
- Cloud VPC security groups/NACL/firewall policies.
- Service mesh identity/TLS/mTLS, API auth.
- Egress proxy, metadata endpoint restrictions.
- DNS resolution, NodePort/Ingress/Gateway paths.
- Admission permission cho `hostNetwork`/ServiceAccount.
- Logging, traffic analytics, network DoS budgets.

### 21.3. Positive/negative controls

Một timeout từ sandbox tới database không đủ chứng minh network deny; có thể do database down hoặc DNS lỗi. Cần:
1. **Positive control:** sandbox có thể gọi approved dummy endpoint.
2. **Negative control:** sandbox không thể gọi forbidden dummy endpoint (với endpoint chắc chắn healthy).
3. **Audit:** policy routes/CNI enforcement logs.
4. **Identity:** requester/workload identity, not just source IP.
5. **Exception:** không mở toàn CIDR production cho một debug job.

### 21.4. Khi nào mạng là ranh giới quan trọng hơn kernel?

Nếu attacker có valid cloud IAM token với quyền đọc bucket của tenant khác, sandbox VM không ngăn cloud API call. Thu hồi IAM/token scopes và tách network/storage/account có thể đem lại giảm rủi ro lớn hơn thay runtime kernel. **Đầu tư VM mà bỏ API identity có thể là sai ưu tiên.**

## 22. Storage, snapshots, memory và teardown giữa tenants

### 22.1. Những dữ liệu dễ bị bỏ lại

- `emptyDir`/scratch disk/cache.
- PVC/PV volumes, snapshots/backups.
- Container image layers và build caches.
- VM disk/snapshot và memory dump.
- Container/runtime overlay filesystem.
- GPU/accelerator memory, device buffer.
- Kernel page cache/SSD remanence tùy platform.
- Logs/audit/traces/telemetry chứa PII, tokens.
- External object storage keys/temporary URLs.

### 22.2. VM-per-job nhưng reuse thiếu wipe có thể nguy hiểm

Giả định T2 job A chạy trong VM, sau đó VM không reset được bộ nhớ/disk và được trao cho job B. Kernel boundary không ngăn B đọc remnants nếu guest state không được sanitize. Quy trình an toàn cần:
- Terminate/reset VM với image snapshot **clean and trusted**.
- Revoke job credentials/STS session.
- Clear temporary disks or use per-job encrypted ephemeral volumes.
- Scrub GPU/accelerator according to vendor capability.
- Remove mounts/snapshots/metadata references.
- Keep sanitized audit trail.
- Verify no inherited authorized network or cloud principal.
- Exercise negative tests with dummy markers, không dữ liệu khách hàng.

### 22.3. Host riêng tái phân bổ cũng cần wipe

Khi cloud dedicated host/bare-metal được reassigned, crypto erase/disk sanitize/firmware state/device memory và provisioning chain là một phần của trust boundary. Nếu vendor cam kết không đồng cư trú vật lý nhưng không cung cấp data-lifecycle guarantees, cần evidence/compensating controls.

### 22.4. Access mode của PVC không phải ACL tenant

`ReadWriteOnce` là storage attach semantics (thường node-scoped), không phải per-tenant authorization. `ReadWriteOncePod` có semantics khác trong supported CSI setup; cả hai không thay Kubernetes RBAC, storage IAM, encryption keys, namespace isolation hoặc snapshot policies.

## 23. Control plane, identities và mức tách cloud account

### 23.1. Những ranh giới thường bị quên

Ngay cả khi workload tách bằng VM/dedicated host, một compromised:
- GitOps controller được quyền cluster-admin,
- node cloud IAM role có storage write permissions,
- registry signing key,
- Terraform cloud credentials,
- shared CI runner,
- KMS admin principal,
- snapshot/backup operator,
có thể tác động nhiều tenants qua **management plane**.

### 23.2. Tách cluster/account khi nào?

Cân nhắc dedicated cluster/account khi yêu cầu độc lập về:
- Kubernetes API/etcd/audit/controller identities.
- Network VPC/security groups/gateway/egress.
- Cloud KMS key hierarchies và org roles.
- Secrets management/storage/snapshots.
- CI/CD pipelines và artifact promotion.
- Billing/quotas/quarantine/blast radius.
- DR/change windows và incident response ownership.

Tách account không tự tách physical machines; tách host không tự tách IAM. Hai loại evidence khác nhau.

### 23.3. Role design

| Actor | Được phép | Không được mặc định |
|---|---|---|
| Tenant developer | Deploy approved images to own namespace | Patch node labels/RuntimeClass policies |
| Job scheduler | Create jobs under approved sandbox class | Create privileged/host network jobs |
| CI signer | Sign attestations for protected build identity | Modify cluster policy/trust roots |
| Platform node admin | Patch kernel/CRI/VMM via change control | Read tenant secrets không audit |
| Cloud IAM admin | Scoped approved IAM operations | Unlogged wildcard access across tenants |
| Incident responder | Timeboxed quarantine/revoke actions | Delete all Pod evidence/disable audit |
| Tenant app SA | Required business API only | List Secrets/Nodes/ClusterRoleBindings |
| Admission policy controller | Validate and deny unapproved workload | Self-approve arbitrary exceptions |

### 23.4. Khi nào dedicated host vẫn không đủ?

Nếu threat model bao gồm malicious organization-wide cloud admin, dedicated host trong **cùng account** không tạo independent authority. Có thể cần separate accounts, dedicated KMS/hardware keys, strong attestation và governance (dual control); nếu threat model là provider/hardware operator, thậm chí cloud account isolation cũng chưa đủ. Cần định nghĩa attacker trước khi quyết định.

## 24. Availability, noisy neighbor và resilience khi cách ly mạnh hơn

### 24.1. Cách ly nhằm bảo vệ A nhưng có thể làm A yếu hơn

Một dedicated host duy nhất không có spare capacity có thể tạo single point of failure cho service, dù tránh co-tenancy. Trong khi đó multi-zone container cluster có nhiều nodes có thể recover nhanh nhưng shared kernel blast radius rộng hơn. Security architecture phải cân bằng CIA triad.

### 24.2. Thiết kế HA theo boundary

| Boundary | Failure modes | Phương án cần xét |
|---|---|---|
| Shared container node | Kernel crash, kubelet/CRI failure, noisy tenant | Resource limits, pool isolation, more nodes, Pod disruption |
| User-space sandbox | Sandbox runtime bug, syscall incompatibility | Canary version, fallback policy approved, health metrics |
| VM-backed sandbox | VMM/guest boot failure, guest storage/network | VM pools/snapshots, capacity spare, guest patch |
| Dedicated VM | Guest crash/hypervisor host failure | Availability zones, VM replacement, backup/DR |
| Dedicated physical host | Hardware failure, firmware update, long repair | Spares/replication across hosts/sites |
| Dedicated cluster | Control-plane outage/upgrade | API HA, backup, independent DR |
| Dedicated cloud account | IAM lockout, quotas, region outage | Break-glass, account recovery, cross-account DR |

### 24.3. Quota là defense-in-depth, không là kernel isolation

CPU/memory/PID limits, ResourceQuota, LimitRange, request fairness giúp giảm noisy neighbor nhưng không chặn mọi disk/network/control-plane DoS. Sandbox/VM cũng có thể tạo large-scale cost/queue DoS; có rate limits, tenancy quotas, job deadlines và shutdown cleanup.

### 24.4. Recovery phải test với dữ liệu giả

Không thử “tắt node” hoặc gây kernel panic trên production để kiểm blast radius. Dùng staging/simulation, có synthetic jobs, controlled failover, backup restore test và log các chỉ số **RTO/RPO/MTTR** được đo. Nếu còn unknown, ghi rõ chưa thử chứ không cam kết SLA.

## 25. Ra quyết định có thể kiểm toán: từ threat model đến ADR

### 25.1. Architecture Decision Record (ADR) không chỉ ghi tên runtime

Một quyết định chọn container/VM/host riêng phải lưu **tại sao**, **điều kiện hiệu lực** và **bằng chứng**. Mẫu:

```text
Decision ID: ADR-SEC-ISOLATION-<ID>
Service and owner:
Date, reviewer, threat model version:
Data classification:
Who controls executable code? (trusted CI / tenant / customer / plugin)
Attacker initial privileges and realistic escalation paths:
Assets sharing kernel, physical host, cluster and IAM:
Non-negotiable requirements:
Candidate boundaries:
   - standard container
   - user-space sandbox
   - VM-backed sandbox / full VM
   - dedicated node / cluster / physical host
Hard-gate pass/fail with evidence:
Operational metrics: p95 latency, CPU/memory, boot and DR:
Selected combination:
Compensating controls:
Residual risks / limitations:
Positive/negative test plan:
Risk approver and review date:
Fallback/rollback conditions:
```

### 25.2. Hard gate failures phải rõ ràng

Nếu requirement ghi **separate physical hardware**, standard VM on shared hypervisor FAIL dù guest kernel riêng. Nếu requirement ghi **no shared host kernel with adversarial code**, standard container on shared node FAIL dù `seccomp RuntimeDefault`. Nếu workload cần GPU direct passthrough nhưng sandbox không hỗ trợ, sandbox đó FAIL compatibility; có thể chọn VM/host khác với IOMMU và policy.

### 25.3. Quyết định phải có expiry

Một kiến trúc được duyệt với trusted library inputs có thể trở nên T2 khi team bổ sung user-uploaded Python plugins. Thay đổi source trust, Pod privilege, RuntimeClass, Cloud IAM scope, tenant population, data classification hoặc vulnerability severity là trigger review ADR.

### 25.4. Kết quả cần gắn controls vào owners

- Runtime handler/node pool: Platform SRE.
- ServiceAccount/IAM/secrets: Platform Security.
- Image signing/SBOM/CVE: DevSecOps supply chain.
- NetworkPolicy/egress: Network Security.
- Storage cleanup/snapshots: Data Platform.
- Physical tenancy/contract: Cloud governance/vendor.
- Incident monitoring: SOC/SRE.
- Business risk and compliance: Product/Compliance owner.

## 26. Quy trình chọn boundary 10 bước

### 26.1. Decision algorithm

```mermaid
flowchart TD
    START["Describe code trust, tenant and data"] --> HARD{"Physical separation contract?"}
    HARD -->|"Yes"| PHYS["Dedicated physical host option + proofs"]
    HARD -->|"No"| CODE{"Untrusted executable code?"}
    CODE -->|"No"| CONT["Evaluate hardened containers"]
    CODE -->|"Yes"| KERNEL{"Must isolate guest from host kernel?"}
    KERNEL -->|"Yes"| VM["VM-backed sandbox / per-job VM"]
    KERNEL -->|"Not absolute"| SBOX["Evaluate user-space sandbox and VM"]
    CONT --> FEAT{"Needs host kernel/module/passthrough?"}
    FEAT -->|"Yes"| DEDIC["Managed node pool / VM / host, restrict privileges"]
    FEAT -->|"No"| EVAL["Evaluate cost/performance and other hard gates"]
    PHYS --> EVAL
    VM --> EVAL
    SBOX --> EVAL
    DEDIC --> EVAL
    EVAL --> IAM["Assess IAM, network, storage, control plane"]
    IAM --> VERIFY["Define observable proofs + safe ALLOW/DENY tests"]
    VERIFY --> ADR["Approve architecture, residual risk and review date"]
```

Sơ đồ cố tình đơn giản hóa: “untrusted code” không phải điều kiện duy nhất đòi VM, và “physical separate” có thể vẫn cần guest VM, IAM/storage separation và controls khác.

### 26.2. 10 bước thao tác

1. **Inventory:** workload code source, containers, runtimes, images, dependencies, secrets, devices.
2. **Classify:** trust tier, tenants, data sensitivity, availability, compliance.
3. **Define attacker:** starting code/rights and intended attacker capabilities.
4. **Define hard gates:** shared kernel allowed? physical co-tenancy allowed? custom kernel/device required?
5. **Enumerate candidates:** container, rootless, gVisor, Kata, VM, dedicated pool, host/cluster/account.
6. **Eliminate impossible options:** hard gates and compatibility before cost.
7. **Model residual risks:** kernel/VMM/device/API/IAM/network/storage/management.
8. **Benchmark survivors:** p95/p99 latency, cold-start, memory, throughput, cost, SRE complexity/DR.
9. **Verify enforcement:** actual runtime handler/VM/physical allocation plus negative tests.
10. **Approve and revisit:** ADR, controls, owners, expiry, incidents/change triggers.

### 26.3. Policy posture ở mỗi cấp

| Cấp | Minimum guardrails dù có boundary khác |
|---|---|
| Standard container | Signed images, nonroot, seccomp/LSM/caps, SA/NetworkPolicy, quotas |
| Sandboxed container | Các controls container + attested RuntimeClass handler, node/CRI support |
| VM-backed sandbox / VM | Image/guest kernel trust, VMM patch, guest IAM/network/storage and teardown |
| Dedicated node | Enforced placement/admission, kernel patches, no tenant host access |
| Dedicated cluster | Cluster admin/IAM separation, backup/DR, secrets/key scopes |
| Dedicated physical host | Hardware tenancy evidence, BMC/firmware/erase/DR, independent keys |
| Separate cloud account | Cross-account trust restrictions, central admins, networking/logging keys |

## 27. Kubernetes thiết kế chính sách chống “downgrade” runtime và placement

### 27.1. Mẫu ràng buộc cho namespaces nguy cơ cao

Ví dụ một cluster phục vụ `sandbox-lab` và `untrusted-prod`. Policy bắt buộc:

- `runtimeClassName` phải là class đã được platform xác thực, ví dụ `kata-isolated`.
- `privileged/hostPID/hostNetwork/hostIPC/hostPath` denied theo PSS.
- `automountServiceAccountToken: false` trừ signed exception.
- OCI image digest và trusted registry/signer enforced.
- Scheduling chỉ tới nodes có handler và labels protected.
- Container resources/jobs TTL/activeDeadlineSeconds/egress budgets được giới hạn.
- Tenant không được patch RuntimeClass, Namespace label policy, Node labels hoặc cluster admission bindings.
- Node agent có scope minimal, không cùng tenant job với secrets production.
- `RuntimeClass.scheduling`/overhead được đo/test; no silent fallback to runc.

### 27.2. Pseudocode policy expression

```text
IF namespace == "untrusted-prod":
    require pod.spec.runtimeClassName == "kata-isolated"
    require pod.spec.automountServiceAccountToken == false
    reject hostPID, hostIPC, hostNetwork
    reject privileged, allowPrivilegeEscalation, hostPath
    reject unsafe capabilities and unconfined seccomp
    require image digest/signature/release approval
    require namespace/pod/SA/node label guards
    reject direct nodeName manipulation unless platform-approved
    apply network and storage constraints via independent controls
ELSE:
    apply baseline tenant security and release controls
```

Đây là logic để review, không phải manifest Kyverno/Gatekeeper/VAP hoàn chỉnh. Một triển khai thực phải xử lý missing fields, namespace selectors, Pod level vs container level, ephemeral containers, controllers, admission order, mutation và các ngoại lệ đã xác nhận.

### 27.3. Node taints là scheduling primitive

Một `NoSchedule` taint có thể ngăn Pod không có toleration được schedule bình thường. Tuy nhiên người có quyền tạo Pods có thể yêu cầu toleration nếu policy không chặn; `nodeName` có thể bypass scheduler trong những tình huống nhất định và cần admission guard. NodeRestriction/admission/server-side governance phải bảo vệ labels đặc quyền; các label tự thêm không phải bằng chứng trusted hardware.

### 27.4. Tách hai nhóm workload

```mermaid
flowchart LR
    TRUSTED["Trusted internal apps"] --> APPPOL["PSS Restricted + RBAC + signed images"]
    APPPOL --> GENERAL["General-purpose node pool"]
    UNTRUST["Untrusted jobs"] --> UNTPOL["VM RuntimeClass + extra admission"]
    UNTPOL --> ISOL["Dedicated sandbox-capable node pool"]
    ISOL --> VM["Per-job sandbox/guest kernel"]
    VM --> EG["Restricted egress + SA + ephemeral storage"]
    GENERAL -.-> SHARED["Shared Kubernetes control-plane"]
    ISOL -.-> SHARED
    SHARED --> GOVERN["Cluster IAM/admission/controllers must be secured"]
```

Tách pool làm giảm co-resident kernel exposure nhưng **cluster control plane vẫn shared**, nên RBAC, admission, identity và network cần kiểm cho cả hai.

### 27.5. Không tạo class “runc” như fallback không kiểm soát

Một Pod `kata-isolated` không schedule do thiếu handler là **fail to run**, không được scheduler tự đổi sang `runc` nếu security requirement buộc guest-kernel boundary. Nếu platform muốn degrade to another runtime, nó phải nằm trong approved fallback architecture với equivalent hard-gate guarantees và audit.

## 28. Kiểm chứng ranh giới thực: từ declarative intent tới evidence

### 28.1. Bốn loại bằng chứng

1. **Intent:** manifests, RuntimeClass, node selectors, signed ADR, cloud resource request.
2. **Admission:** webhook/policy decision, RBAC, cluster policy/Namespace labels, allowed PodSpec.
3. **Runtime state:** actual handler, guest VM identity/process, kernel/CRI/VMM versions, cloud host allocation.
4. **Behavioral test:** positive/negative test đã được phê duyệt, log và timestamps.

Không dùng chỉ một loại chứng cứ để tuyên bố “host isolation PASS”.

### 28.2. Read-only Kubernetes commands

```bash
# Chỉ trên cluster context/namespace được cấp quyền.
kubectl config current-context
kubectl -n sandbox-lab get pod untrusted-job-review -o wide
kubectl -n sandbox-lab get pod untrusted-job-review \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}{.spec.nodeName}{"\n"}'
kubectl -n sandbox-lab get pod untrusted-job-review \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'
kubectl -n sandbox-lab auth can-i patch nodes
kubectl -n sandbox-lab auth can-i create pods
```

`kubectl get runtimeclass`, `kubectl get node -o yaml` hoặc cloud provider host metadata có thể yêu cầu quyền khác; không xin `cluster-admin` chỉ để làm lab. Không dùng `kubectl debug node` để điều tra kernel trên production.

### 28.3. Chỉ nhìn Pod RuntimeClass không đủ

`runtimeClassName: kata-isolated` là **intent**. Cần kiểm actual RuntimeClass.handler, CRI handler trên node, sandbox/VM creation logs hoặc platform runtime inventory. Một operator không thể xuất trình runtime evidence nên ghi “RuntimeClass configured; actual VM boundary not independently verified” thay vì PASS.

### 28.4. Host physical allocation

Với dedicated host, evidence có thể là resource ID/tenancy attribute do provider API trả, allocation/audit record và contract terms. Không cần tự truy cập BMC/firmware trái phép; platform operator cung cấp sanitized proof. Cloud “dedicated instance” và “dedicated host” có thể có semantics khác nhau theo provider — phải đối chiếu sản phẩm/contract cụ thể.

### 28.5. Behavioral checks không cần tấn công

- Pod policy reject missing/incorrect RuntimeClass bằng **server-side admission test** trên sandbox.
- RBAC deny tenant sửa Node labels/RuntimeClass/ClusterRoleBindings.
- NetworkPolicy deny sandbox caller tới dummy forbidden Service.
- Sandbox caller vẫn gọi dummy permitted Service (positive control).
- Storage không mount PVC khác namespace, không access credentials qua projected SA.
- ResourceQuota/limits enforce synthetic overload test trong staging **không** làm nghẽn cluster production.
- VM teardown reset dummy marker/snapshot state.
- Dedicated host allocation record không trùng physical server với tenant khác theo provider guarantee.

Nếu một negative test fail vì object không tồn tại hoặc app down, đó không phải bằng chứng policy đang deny. Cần known-positive control.

## 29. Incident runbook: khi nghi container/sandbox/VM boundary bị vượt

### 29.1. Phân biệt confirmed, suspected và unknown

**Confirmed Pod RCE** khác **confirmed host kernel compromise**. **Có process trong VM bị chiếm** không tự là hypervisor escape. **Dedicated host** không tự bảo vệ dữ liệu nếu malicious IAM principal có thể đọc object storage. Chẩn đoán đúng scope để không vừa đánh giá thấp vừa thổi phồng sự cố.

### 29.2. Triage theo layer

```mermaid
flowchart TD
    ALERT["Unexpected behavior in workload"] --> ID["Pod/VM/node/tenant identity and UTC"]
    ID --> PROC["Container: process, image digest, caps/seccomp"]
    PROC --> POD["Pod: localhost, mounts, SA/RBAC/network"]
    POD --> RUNTIME{"Sandbox/VM actually used?"}
    RUNTIME -->|"No or unknown"| HOST["Assess shared host kernel exposure"]
    RUNTIME -->|"Yes"| GUEST["Assess guest, VMM/hypervisor/device paths"]
    HOST --> CLOUD["Node/cloud IAM and management plane"]
    GUEST --> CLOUD
    CLOUD --> IMPACT["Confirm accessed assets and blast radius"]
    IMPACT --> RESP["Scoped containment and evidence preservation"]
    RESP --> REC["Patch/rebuild/rotate/verify negative tests"]
```

### 29.3. Evidence danh mục

- Source code/CI provenance, image digest, SBOM/vulnerability status.
- Pod UID, Namespace, ServiceAccount, RuntimeClass, imageID, node/pool, timestamp.
- Container privileges, mounts, tokens, network policy/traffic.
- Runtime handler/CRI/VMM/guest kernel versions.
- VM instance ID/guest disk snapshots metadata, not raw sensitive dumps in shared tickets.
- Physical host allocation/tenancy information nếu relevant.
- Kubernetes API audit, cloud IAM, node/guest logs.
- Known actual accessed data and lateral moves.
- Exceptions, prior policy changes, deployer/operator identity.
- Containment decisions and business SLO.
- Residual risks needing follow-up.

### 29.4. Containment theo nguyên tắc tối thiểu

- Freeze/revoke compromised workload identity và egress paths theo IR approval.
- Preserve necessary evidence before destructive restarts/deletes khi có thể.
- Isolate VM or node khi có indicators host/device compromise; không xóa mọi Pods bừa.
- Patch/rebuild signed image/guest/VMM/kernel rồi verify.
- Rotate compromised credentials có scope dựa evidence.
- Review co-resident tenants nếu host/physical boundary có dấu hiệu bị vượt.
- Revoke temporary admissions/break-glass exceptions.
- Re-run approved ALLOW/DENY tests và monitor.
- Giữ incident timeline, owners, approvals và notification obligations.

### 29.5. Điều tuyệt đối không nên làm trong lab

Không tìm kernel exploit, container escape technique, VM escape hoặc dùng `--privileged` và `hostPID` để “thử xem có vào host không”. Các phép kiểm của bài đo **cấu hình/enforcement** và dùng tabletop; không cần khai thác lỗ hổng thật để ra quyết định threat boundary.

## 30. Sáu case study quyết định nhanh có giải trình

### 30.1. Case A — Internal REST API đáng tin

**Facts:** Team-owned code, protected CI, no customer binary execution, low-to-moderate data, p99 latency critical, deploy nhiều bản/ngày.

**Candidate:** hardened OCI containers on shared Kubernetes nodes; Pod Security Restricted, signed images/digest, no SA token nếu không dùng API, least privilege, NetworkPolicy và quotas.

**Điều kiện:** Không hostPath/privileged, code path không nhận arbitrary executable, workload owner và continuous scanning rõ.

**Residual:** Shared host kernel, node co-resident Pods, control-plane/IAM và application RCE. Nếu API bắt đầu nhận user native plugins, ADR phải được review.

### 30.2. Case B — Online code playground

**Facts:** User gửi Python/C++ executable, attackers có thể chạy mã, noisy neighbor risk, dữ liệu của nhiều users cùng cluster.

**Candidate:** per-job VM/microVM hoặc VM-backed runtime + isolated pool, ephemeral credentials, deny default egress, job quotas, storage wipe. gVisor có thể là candidate bổ sung nếu syscall support và hard gate cho phép.

**Residual:** VMM/guest vulnerabilities, shared control plane, cloud IAM, filesystem/network behavior. Test compatibility với timeout/cgroup/IO constraints và teardown.

### 30.3. Case C — Multi-tenant CI runners

**Facts:** Mỗi tenant chạy build scripts, package managers, arbitrary dependencies, muốn Docker builds.

**Candidate:** per-job VM/VM-backed sandbox, rootless build service riêng, isolated cache, ephemeral identity. **Không mount host Docker/containerd socket** cho tenant build scripts trên shared host.

**Residual:** Signing credentials/caches/CI API tokens, registry lateral movement, artifact poisoning. Token per job short-lived và provenance/approval separation.

### 30.4. Case D — GPU inference và user-supplied training code

**Facts:** Trusted inference models và không tin cậy training plugins cùng GPU cluster. GPU passthrough/driver compatibility có yêu cầu.

**Candidate:** trusted inference có thể chạy hardened container; untrusted training trên dedicated GPU node/host hoặc VM có hardware isolation supported, với IAM/storage riêng.

**Residual:** Device firmware, GPU memory remnants, IOMMU, cross-job scheduling, model/data access. Vendor evidence và reset/tear-down controls cần có.

### 30.5. Case E — Financial/regulated settlement

**Facts:** Trusted app code nhưng high-value secrets, strong audit, contractual host isolation có thể được yêu cầu.

**Candidate:** Nếu contract yêu cầu dedicated physical host, dùng host riêng được chứng minh, guest VM/container hardening, HSM/KMS, independent account/network/storage, HA trên hai hosts. Nếu contract chỉ yêu cầu logical isolation, lựa chọn có thể khác sau compliance review.

**Residual:** Admin/IAM/firmware/backup issues, patch and DR complexity. Dedicated host không thay key management controls.

### 30.6. Case F — Telemetry node agent

**Facts:** Cần host kernel telemetry/cgroups, phạm vi node-level, được platform quản lý.

**Candidate:** platform-owned DaemonSet trên managed/dedicated node pool với quyền host được review chặt, signed image/Pod policy exception, cluster RBAC hẹp; hoặc host-native agent theo security architecture.

**Residual:** Node blast radius. Không cho tenant tự chạy privileged agent hoặc dùng sandbox VM giả định thay kernel telemetry mà không kiểm compatibility.

### 30.7. Bảng quyết định của sáu case

| Case | Trust code | Hard gate chính | Lựa chọn sơ bộ | Kiểm chứng ưu tiên |
|---|---|---|---|---|
| A Internal API | Cao | Latency/SLO, low privileges | Container | PSS/CRI/nonroot/network |
| B Code playground | Thấp | No shared host kernel với hostile code | VM/microVM | Guest/VMM identity, teardown |
| C CI runner | Thấp | Tenant builds không chiếm host/socket | Per-job VM | Cache/token & isolation |
| D GPU training | Thấp với training | Device isolation/passthrough | Dedicated pool/VM/host | IOMMU/driver/reset |
| E Settlement | Code cao, data critical | Contract physical separation nếu có | Dedicated host + IAM/VM | Provider tenancy/keys/HA |
| F Node agent | Trusted platform | Host kernel telemetry | Managed node agent | Signed artifact, narrow privilege |

Không sao chép lựa chọn như policy cứng cho các tổ chức khác; mỗi case còn cần threat model và bằng chứng đo.

## 31. Lab 1 — Vẽ trust-boundary map và phát hiện các lớp vẫn chia sẻ

### 31.1. Mục tiêu

Phân biệt **Linux container**, **Pod**, **Kubernetes Namespace**, **Node**, **VM** và **physical host**, tránh suy ra mức cô lập mạnh hơn từ một tên resource. Lab có thể hoàn thành trên giấy; không cần máy chủ hoặc quyền admin.

### 31.2. Kiến trúc giả định

```text
Kubernetes cluster: cluster-shared
API server and platform services shared by all three teams.

team-a namespace:
  Pod api-a on node-1 (node-1 is a cloud VM)

team-b namespace:
  Pod ci-b on node-1 (same guest kernel as api-a)

team-c namespace:
  Pod analysis-c on node-2 (another cloud VM)

Cloud provider physical fleet:
  node-1 VM and node-2 VM MAY share physical host.
  No dedicated-host tenancy guarantee provided.

Secrets:
  team-a SA can read one ConfigMap in team-a.
  team-b CI SA has artifact registry upload rights.
  team-c SA can access one cloud bucket.
```

### 31.3. Học viên trả lời trước khi đọc đáp án

1. `api-a` và `ci-b` có cùng Kubernetes Namespace không?
2. Chúng có cùng guest kernel không?
3. `analysis-c` có cùng kernel với `api-a` không?
4. `node-1` và `node-2` có thể ở cùng physical host không?
5. Tên namespace khác có chặn TCP cross-namespace mặc định không?
6. Node khác có chứng minh riêng cluster control plane không?
7. Pod rootfs của hai containers khác nhau có tự chia sẻ không?
8. ServiceAccount của team-b có thể gây rủi ro ngoài guest kernel như thế nào?
9. Nếu team-b CI job chạy arbitrary code, blast radius lớn nhất chưa kiểm là gì?
10. Để chứng minh dedicated physical host cần evidence ở đâu?

### 31.4. Đáp án định hướng

| Câu hỏi | Kết quả | Lý do |
|---|---|---|
| #1 Namespace | Khác | Objects tên khác; API scoping khác |
| #2 Guest kernel | **Chung** | Cùng `node-1` VM kernel |
| #3 Guest kernel | Khác nếu node là VM instances độc lập | Node-2 VM có guest kernel riêng |
| #4 Physical host | **Unknown** | Provider chưa cung cấp placement/tenancy |
| #5 Network | Không | NetworkPolicy/CNI/app auth mới kiểm traffic |
| #6 Control plane | Không | Cùng cluster |
| #7 Rootfs | Không mặc định | Rootfs theo container, volumes có thể share |
| #8 IAM | Registry upload có thể làm supply-chain issue | API identity vượt kernel boundary |
| #9 CI job | Host kernel, node IAM, co-resident Pods | Code trust thấp và node sharing |
| #10 Physical proof | Provider allocation/contract resource evidence | Node tên khác không đủ |

### 31.5. Negative và positive controls

- **Positive:** Team-b CI job được quyền push **chỉ** repository `ci-artifacts/test` (dùng dummy data).
- **Negative:** Team-b không được phép đọc team-a Secrets qua API hoặc patch node labels.
- **Positive:** `analysis-c` có thể gọi approved dummy API endpoint.
- **Negative:** Không tự suy kết nối team-a bị chặn vì namespace khác; yêu cầu explicit CNI/app auth test.
- **Unknown:** Physical co-residency giữa node-1 và node-2 chưa có evidence, **không** gán PASS.

### 31.6. Kết quả nộp

```text
Actor/source:
Target asset:
Container-level scope:
Pod/SA scope:
Node/guest-kernel scope:
Physical host scope (known/unknown):
Kubernetes control-plane scope:
Cloud IAM/data plane scope:
Evidence for each claim:
Positive control:
Negative control:
Residual risk:
```

**Tiêu chí đạt:** phân biệt tối thiểu 6 loại boundary và nói “chưa biết” đúng chỗ, không tự suy host riêng từ Node ID khác nhau.

## 32. Lab 2 — Chọn boundary bằng hard gates và scoring có giải trình

### 32.1. Bài toán

Ba workloads:

**A — Live chat API:** code nội bộ, code review, không arbitrary code, p99 latency chặt, data low/medium, scaling nhanh.

**B — Code runner:** chạy chương trình tùy ý từ khách hàng, CI dependencies lạ, CPU/memory giới hạn, data tenant A tuyệt đối không được nhìn thấy.

**C — Contract isolated analytics:** xử lý dữ liệu hợp đồng ghi rõ “exclusive physical host allocation”, cần 99.9% availability và retention evidence.

Ứng viên: standard container shared node, user-space sandbox, VM-backed sandbox/per-job VM, dedicated physical host. **Chưa xét cluster/account**: hãy bổ sung nếu trust model cần.

### 32.2. Hard-gate table

| Gate | A | B | C |
|---|---|---|---|
| Arbitrary customer executable code | Không | **Có** | Không trong mô tả |
| No shared host kernel with adversarial tenant code | Không bắt buộc | **Bắt buộc theo threat model bài** | Tùy deployment |
| Exclusive physical host allocation | Không | Không | **Có** |
| Fast cold starts | Quan trọng | Có thể tối ưu | Không phải ưu tiên |
| Strong multi-tenant data plane | Có | **Có** | **Có** |
| Independent cloud IAM | Theo scope | Theo job/tenant | Theo contract/security |
| Dedicated host contract evidence | Không | Không | **Bắt buộc** |

### 32.3. Đáp án sơ bộ

- **A:** hardened container trong node pool dùng chung, nếu không chạy privileged/hostPath, có signed image, RBAC/SA least privilege, NetworkPolicy, quotas và observability.
- **B:** VM-backed sandbox hoặc per-job VM/microVM; tách node/pool tùy mức tin cậy, deny metadata/cloud IAM, xóa job state, kiểm scheduler và network.
- **C:** dedicated physical host có evidence và HA trên **ít nhất hai hosts** nếu SLO/DR yêu cầu, cùng guest VM/container hardening và independent IAM/storage/key controls.

Một lựa chọn “container thường cho B vì chi phí thấp” **FAIL hard gate** dù benchmark cho điểm cao. “VM bất kỳ cho C” **FAIL physical mandate**.

### 32.4. Bài tính và sensitivity analysis

Dùng scoring ở mục 14 sau hard gates; thay risk isolation weight từ 30% lên 50%, giảm weight cost/elasticity tương ứng, tính xem thứ tự candidate còn hợp lý không. Nếu một criterion chưa đo, đánh dấu **unknown**, không tự gán điểm trung bình.

### 32.5. Câu hỏi mở rộng

1. Nếu A bổ sung user-uploaded Python plugins, ADR phải cập nhật thế nào?
2. Nếu B cần GPU với driver không hỗ trợ sandbox, giải pháp khả thi nào?
3. Nếu C chỉ có một host vật lý, requirement 99.9% availability có đáng tin không?
4. Nếu B dùng VM nhưng guest có cloud-admin token, còn boundary nào yếu?
5. Nếu C có dedicated host nhưng dùng shared CI signing key, liệu chain of custody độc lập?
6. Trường hợp B có thể chấp nhận gVisor thay VM không? Cần threat-model gate, syscall compatibility và tested isolation evidence, không chỉ marketing.
7. Khi nào dedicated Kubernetes cluster tốt hơn dedicated node pool?
8. Làm sao chứng minh B không được tự chọn `runc` khi RuntimeClass được yêu cầu?

**Tiêu chí đạt:** chọn A/B/C có hard-gate proof và ghi ít nhất ba residual risks; không dùng điểm tổng để bỏ qua physical/kernel mandate.

## 33. Lab 3 — RuntimeClass và Pod evidence: “đã khai” khác “đang chạy”

### 33.1. Mục tiêu

Kiểm liệu manifest được yêu cầu chạy sandbox, có Node support và RBAC có giới hạn thay policy không. Mặc định dùng YAML/tabletop; khi được cấp quyền dùng các lệnh **chỉ đọc**.

### 33.2. Manifest cho trước

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-readback-lab
  namespace: sandbox-lab
spec:
  runtimeClassName: kata-isolated
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: job
      image: registry.example.invalid/lab/job@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 250m
          memory: 256Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

Chưa thể apply do digest giả, RuntimeClass giả, thiếu SA/UID/image compatibility. **Không chạy trong production**.

### 33.3. Commands khi cluster sandbox đã được phê duyệt

```bash
kubectl config current-context
kubectl -n sandbox-lab get pod sandbox-readback-lab -o wide
kubectl -n sandbox-lab get pod sandbox-readback-lab \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}{.spec.nodeName}{"\n"}'
kubectl -n sandbox-lab get pod sandbox-readback-lab \
  -o jsonpath='{.status.phase}{"\n"}'
kubectl -n sandbox-lab auth can-i patch nodes
kubectl -n sandbox-lab auth can-i update runtimeclasses.node.k8s.io
kubectl -n sandbox-lab auth can-i create pods
```

`RuntimeClass` là cluster-scoped resource; `auth can-i` command không cần `-n` cho check runtimeclasses nếu muốn scope rõ. Dữ liệu kiểm quyền này phản ánh **identity hiện tại**, không giả mạo ServiceAccount khác. Nếu không được `get Pods`, dùng dữ liệu mô phỏng.

### 33.4. Bảng test

| Assertion | Evidence | Expected |
|---|---|---|
| Pod yêu cầu sandbox | `spec.runtimeClassName` | `kata-isolated` |
| Handler tồn tại trên node | Platform runtime inventory / CRI config | PASS cần platform chứng minh |
| Guest VM thực được tạo | VMM/guest runtime logs và VM identity | PASS cần runtime evidence |
| User không patch RuntimeClass | `auth can-i update runtimeclasses...` | NO |
| User không patch node labels | `auth can-i patch nodes` | NO |
| Pod không dùng hostPID/privileged | PodSpec/admission | PASS |
| Node có đúng pool | Node label/placement/audit | PASS nếu signed/managed |
| User có thể đổi sang runc | Admission negative test | Expected DENY |

### 33.5. Kết luận giả định

Nếu bạn chỉ có `kubectl get pod` trả `runtimeClassName=kata-isolated` nhưng không có quyền xem CRI/VMM, ghi:

> “Yêu cầu dùng sandbox đã được khai; chưa có bằng chứng độc lập rằng VM-backed handler thực đã được khởi tạo. Chờ báo cáo platform.”

Không khẳng định “verified hardware isolation” chỉ vì Pod đang `Running`.

**Tiêu chí đạt:** chỉ ra tối thiểu ba loại evidence khác nhau (intent, admission, runtime) và hai quyền tenant phải bị DENY.

## 34. Lab 4 — Thiết kế policy chặn downgrade từ sandbox sang container thường

### 34.1. Threat model

Namespace `untrusted-prod` được dành cho customer-supplied code, phải chạy `kata-isolated` và tránh host privileges. Developer có quyền submit Jobs/Pods trong namespace nhưng **không được tự sửa** trust boundary.

### 34.2. Các manifest variations phải phân loại

| Pod mutation | Expected | Lý do |
|---|---|---|
| `runtimeClassName: kata-isolated` | Có thể ALLOW nếu các controls khác PASS | Desired class |
| Bỏ `runtimeClassName` | DENY | Không được fallback default runc |
| `runtimeClassName: runc` | DENY | Explicit downgrade |
| `privileged: true` | DENY | Host privilege escalation |
| `hostPID: true` | DENY | Host process namespace |
| `hostNetwork: true` | DENY | Host network boundary |
| HostPath mount `/var/run` | DENY | Host resources exposed |
| Add `CAP_SYS_ADMIN` | DENY | Privileged capability |
| `seccompProfile.type: Unconfined` | DENY | Disable syscall filter |
| `automountServiceAccountToken: true` không cần API | DENY theo sandbox policy | Unneeded Kubernetes credentials |
| Set `nodeName` đến untrusted class-incompatible pool | DENY | Bypass scheduling/placement |
| Add toleration for platform privileged pool | DENY trừ trusted platform owner | Cross-pool placement risk |
| Change Namespace label `isolation-mode=standard` | DENY | Policy label not tenant-owned |
| Use unsigned image tag `latest` | DENY | Separate supply-chain gate |
| Request approved RuntimeClass nhưng node lacks handler | Fail to start/schedule, not downgrade | Keep invariant |

### 34.3. Review pseudo-policy

```text
MATCH: Pod CREATE and workload templates for namespace untrusted-prod

REQUIRE:
  runtimeClassName == "kata-isolated"
  automountServiceAccountToken == false
  all containers nonroot, allowPrivilegeEscalation false
  seccomp RuntimeDefault or approved Localhost
  drop ALL capabilities
  no host namespaces, privileged or hostPath
  signed/pinned images
  Node placement only in sandbox-capable pool

DENY:
  unexpected runtimeClassName or missing class
  privileged fields including init/ephemeral containers
  untrusted users patching RuntimeClass, Node/Namespace security labels
  bypass using direct nodeName/unsupported scheduling patterns
```

Policy trên là **pseudocode**, không copy vào cluster như YAML hay OPA program. Trong engine thực, cần xử lý Pod-level vs container-level inheritance, native/ephemeral arrays, runtimeClassName defaults, CREATE/UPDATE/subresource, controller mutations và exceptions có TTL.

### 34.4. Negative test mà không tạo Pod nguy hiểm

- Dùng policy-as-code test framework với **Pod fixtures** chứa `privileged=true` hoặc `hostPath` trên máy lab; không apply.
- Nếu có authorized sandbox, dùng **server-side dry-run** cho một Pod reject case sau khi kiểm webhook sideEffects, không persist workload.
- Kiểm RBAC current actor bằng `kubectl auth can-i` read-only.
- Không thử chạy privileged Pod hay hostPath mount chỉ để quan sát kernel exposure.
- Không vô hiệu PSA/admission/RuntimeClass khi một test fail.

### 34.5. Tiêu chí đạt

Phân loại toàn bộ variations đúng; chỉ ra policy cần bảo vệ cả **người có quyền sửa policy/labels**, không chỉ yêu cầu `RuntimeClass` trong manifest. Kết luận có một negative test downgrade và một positive test approved class.

## 35. Lab 5 — VM không cứu được IAM/network/storage nếu cấp quyền sai

### 35.1. Mục tiêu và dữ liệu giả

Chứng minh guest-kernel separation không thay network/API authorization. Không kết nối hệ thống thật; dùng bảng giả và dummy identities.

```text
Tenant Alpha:
  job A in a dedicated VM
  bucket alpha-reports
  Service alpha-db
  principal alpha-job

Tenant Beta:
  job B in another VM
  bucket beta-reports
  Service beta-api
  principal beta-job

Initial mistakes:
  beta-job can GetObject(alpha-reports)
  Beta VM egress permits TCP to alpha-db:5432
  Kubernetes control-plane/shared registry used by both tenants
```

### 35.2. Phép kiểm phải phân biệt layers

| Source → target/action | Expected after remediation | Enforcement point |
|---|---|---|
| beta-job → beta-api dummy health | ALLOW | Network route + app auth |
| beta-job → beta-reports dummy object | ALLOW | Cloud IAM/data plane |
| beta-job → alpha-db:5432 | DENY | Network/App policy |
| beta-job → alpha-reports GetObject | DENY | Cloud IAM |
| beta-job → patch Alpha security group | DENY | Cloud IAM admin scope |
| alpha-job → alpha-db approved endpoint | ALLOW | Network + app identity |
| alpha-job → beta-reports object | DENY | Cloud IAM |
| both → resolver DNS | ALLOW minimally | DNS/network policy |
| Beta job → host runtime socket | DENY | VM/host/PSS/device |
| Beta job → Kubernetes SA token | Not mounted unless required | Pod identity |

### 35.3. Câu hỏi suy luận

1. Nếu B không escape VM nhưng có `GetObject alpha-reports`, dữ liệu Alpha có kín không? **Không**.
2. Nếu B có TCP route tới Alpha database, có chắc đọc được rows không? **Không**, authentication vẫn là lớp riêng.
3. Nếu database bị down, TCP timeout có chứng minh NetworkPolicy deny không? **Không**, cần positive/negative controls.
4. Nếu B có signing key của Alpha trong CI, guest kernel có chặn artifact poisoning không? **Không**.
5. Nếu B không có Kubernetes `get secrets` nhưng được cloud IAM cấp read secrets store, còn rủi ro nào? Cross-tenant external secret access.
6. Nếu CNI deny Pod egress nhưng VM có cloud metadata identity, cần xác minh gì? Actual metadata route, provider IAM, Node/VM identity.
7. Nếu B không thể mount Alpha PVC nhưng có snapshot permissions, điều gì còn thiếu? Storage IAM/snapshot governance.
8. Kết luận nào đúng? VM boundary là **một thành phần** của isolation, không thay authorization.

### 35.4. Bài nộp

```text
Actor / source VM/job:
Actual guest boundary proof:
Source and target IAM identities:
Network routing + app authentication:
Storage and snapshot permissions:
Known-positive dummy request:
Known-negative dummy request:
Unverified assumptions:
Policy remediation + owner:
```

**Tiêu chí đạt:** nêu ít nhất ba đường vượt tenant **không cần** kernel escape và xây bảng kiểm ALLOW/DENY có valid positive control.

## 36. Lab 6 — Capacity/hiệu năng và TCO dưới điều kiện hard gate

### 36.1. Mục tiêu

Tập không chọn giải pháp chỉ vì throughput tốt hoặc chi phí thấp. Dùng **số liệu synthetic** (không biểu thị hiệu năng sản phẩm thực):

| Candidate | Startup p95 | Request p99 | RAM overhead/job | Cost index | Guest kernel riêng? |
|---|---:|---:|---:|---:|---|
| Hardened OCI | 0,2s | 40ms | 40MiB | 1,0× | Không |
| User-space sandbox | 1,0s | 48ms | 80MiB | 1,3× | Không theo mô hình thông thường |
| VM-backed sandbox | 2,5s | 55ms | 160MiB | 2,0× | Có |
| Per-job full VM | 5,0s | 52ms | 320MiB | 3,0× | Có |
| Dedicated physical host | Pre-provisioned | 38ms | Tùy workload | 4,0× theo giả định | Tùy container/VM trên host |

### 36.2. Bài toán

Code runner chạy arbitrary native code, bắt buộc guest-kernel isolation, startup p95 phải nhỏ hơn hoặc bằng 3s. Theo bảng **VM-backed sandbox** là candidate duy nhất đạt cả hai điều kiện; user-space sandbox 1s có thể không đạt hard gate vì không có guest kernel. Per-job full VM 5s không đạt SLO, trừ khi tối ưu được và **đo lại**.

### 36.3. Tính memory-bound capacity

```text
Node allocatable after system overhead: 28 GiB = 28672 MiB
Application per-job memory request: 256Mi
VM-backed sandbox measured overhead: 160Mi (synthetic)
Total request: 416Mi per job
100 concurrent jobs: 41600Mi > 28672Mi
Maximum jobs by memory only: floor(28672/416) = 68
Actual safe capacity <= 68 after CPU, I/O, fragmentation, safety margin.
```

Đây không phải `RuntimeClass.overhead` chuẩn của Kata hoặc tất cả VMMs. Khi triển khai phải đo theo runtime/guest image và xác minh scheduler/node allocatable/cgroups.

### 36.4. Câu hỏi

1. Nếu workload trusted và startup SLO 0,5s, candidate nào phù hợp hơn trước hardening?
2. Nếu "feature F" cần custom kernel, user-space sandbox có thể thiếu syscall support; cần kiểm gì?
3. Nếu workload có p99 request SLO 50ms, VM-backed candidate 55ms có đạt không? **Không theo dữ liệu**, cần tuning/retest.
4. Nếu dedicated host utilization rất thấp, cost per job có giảm không? Thường không; TCO tăng.
5. CPU đủ nhưng RAM bound 68 jobs, có đặt 100 trên cùng node được không? Không theo requests.
6. Cơ chế snapshot có thể giảm cold-start VM nhưng tạo risk gì? Snapshot freshness/keys/memory leakage.
7. Một sandbox latency tốt có chắc isolation tốt không? Không.
8. Khi số liệu giả trở thành production evidence cần ghi gì? Image digest, runtime/VM versions, input size, node class, p50/p95/p99, sample count, timestamp.
9. Nếu CNI hoặc storage backend khác nhau giữa candidates, benchmark công bằng chưa? Chưa.
10. Với multi-tenant code, cần tính cost của một incident shared-host ra sao? Là risk-cost component, không dùng thay security hard gate.

### 36.5. Quy trình benchmark nếu có staging được phép

Chỉ dùng image và synthetic data approved, cùng hardware/limits, đo p99 latency/boot/cpu/memory/IO/network dưới tải không phá hoại, ghi Node/kernel/VMM/CNI/CSI versions; không dùng fork bomb, kernel crash test hay VM escape. Dùng canary, timeboxed load, stop condition rõ và owner phê duyệt.

**Tiêu chí đạt:** tính đúng capacity 68 jobs memory-only, giải thích tại sao không chọn theo điểm latency khi hard gate fail.

## 37. Lab 7 — Dedicated host: kiểm chứng physical tenancy, IAM và HA

### 37.1. Hai phương án giả

```text
Scenario A:
  Kubernetes cluster regulated-prod
  Node pool dedicated-team:
     vm-node-01, vm-node-02
  Cloud tenancy: SHARED or UNKNOWN
  No provider dedicated-host allocation ID

Scenario B:
  dedicated-host H-01, H-02 (separate failure domains if supported)
  VM nodes explicitly pinned to these physical hosts
  Provider allocation/contract: exclusive to company
  Separate KMS key policy, backup ownership, hardware retirement records
```

### 37.2. Bài tập chứng cứ

| Claim | Evidence phải có | A | B |
|---|---|---|---|
| Không chung Kubernetes worker node với tenant khác | Scheduler labels/taints/admission | Có thể | Có thể |
| Guest kernel độc lập giữa nodes | VM identity/inventory | Có | Có |
| Không đồng cư trú physical với customer khác | Provider dedicated-host allocation/contract | **Chưa chứng minh** | Theo giả định có |
| Cluster control-plane riêng | Cluster/etcd/API ownership evidence | Cùng cluster theo giả định | Cùng cluster theo giả định |
| IAM/data/KMS tách hợp lý | Roles/key policies/backup audit | Chưa đủ data | Cần audit dù có host |
| Dữ liệu được wipe khi host reassigned | Crypto erase and asset lifecycle | Unknown | Cần evidence |
| Hardware/BMC patched | Firmware/ops records | Unknown | Cần evidence |
| HA đạt SLO khi host hỏng | Failover/DR tests | Không đủ info | Có thể nếu placement/replica đúng |

### 37.3. Câu hỏi

1. Node pool `dedicated-team` của A có chứng minh exclusive physical hardware không? **Không**.
2. VMs A có guest kernel riêng không? Có nếu instances khác và virtualization đúng.
3. B có thể bị cloud IAM admin compromise không? Có.
4. B có tự đạt 99,9% uptime nếu chỉ dùng H-01 không? Không; một host có thể hỏng.
5. B có thể vẫn share VPC/CI/registry/control-plane không? Có.
6. Host được repurpose không wipe thì nguy cơ gì? Data remnants.
7. Nếu requirement "dedicated cluster" nhưng B dùng shared control plane, đã đủ chưa? Chưa.
8. Nếu requirement "dedicated host" nhưng A là cluster riêng, đã đủ chưa? Chưa.
9. Khi hai hosts ở cùng data center/rack, DR claim phải bổ sung gì? Failure-domain analysis.
10. Bare metal có tự bảo vệ KMS keys trong external cloud không? Không.

### 37.4. Kết quả nộp

Một **boundary map** của A/B, các câu “PASS / FAIL / UNKNOWN”, provider/contract evidence và kế hoạch HA trên ít nhất hai failure domains theo SLO. Không truy cập BMC hoặc physical host trái phép.

**Tiêu chí đạt:** tách physical tenancy khỏi Kubernetes node/cluster, không quên lifecycle wipe/HA/IAM.

## 38. Lab 8 — Tabletop: untrusted CI job bị lạm dụng nhưng chưa có host escape

### 38.1. Timeline giả định

```text
09:00 Tenant Beta submits untrusted build job.
09:05 Pod requested RuntimeClass kata-isolated.
09:10 Actual runtime handler mapping on Node is not independently verified.
09:12 Build runner may access artifact registry.
09:15 CI token granted write to Alpha repository by mistake.
09:20 Unauthorized registry push to Alpha repo detected.
09:25 SOC starts incident; NO host/VM escape evidence.
09:35 Operator notices broad cloud IAM permissions for job.
09:45 Incident lead considers draining all cluster nodes.
```

### 38.2. Incident investigation flow

```mermaid
flowchart TD
    ALERT["Cross-tenant registry push"] --> ID["Pod UID, tenant, job, registry identity"]
    ID --> API["Check CI token and cloud IAM permissions"]
    ID --> ISO["Requested vs actual RuntimeClass/VM evidence"]
    API --> IMPACT["Confirm repos/artifacts/data touched"]
    ISO --> ESC{"Host/kernel/VMM escape evidence?"}
    ESC -->|"None"| NOESC["Do not claim escape"]
    ESC -->|"Yes or indicators"| NODE["Escalate node/host forensic scope"]
    NOESC --> IMPACT
    NODE --> IMPACT
    IMPACT --> CONTAIN["Scoped identity/artifact/network containment"]
    CONTAIN --> FIX["Correct policy, rebuild, verify ALLOW/DENY"]
```

### 38.3. Confirmed vs unknown

| Observation | Có thể kết luận | Không thể tự kết luận |
|---|---|---|
| Registry push log ghi Beta CI identity | Credential authorization abuse | Host escape |
| PodSpec khai `kata-isolated` | Sandbox intent | VM guest thực sự được tạo |
| Handler mismatch | Runtime misconfiguration cần kiểm | VMM vulnerability exploited |
| Cloud IAM cho cross-team write | API boundary yếu | Shared kernel là nguyên nhân |
| Network egress tới registry | Egress permitted | Tất cả Secrets bị exfiltrate |
| Pod chạy image signed | Artifact được ký bởi identity | Không có malicious code |
| Chưa thấy host forensic indicators | Không có evidence confirmed host escape | Host chắc chắn sạch |
| Tenant Beta có Namespace riêng | API object scope | API/registry/cloud data luôn tách |

### 38.4. Quy trình response an toàn

1. Giữ audit UTC, Pod UID, image digest, SA, node, CI job ID.
2. Preserve registry push, commit/provenance, IAM logs, Pod status.
3. Xác nhận requested runtime và actual CRI/VMM handler với platform.
4. Thu hồi token/reg push grant bị lạm dụng theo IR approval.
5. Rà soát artifact bị thay; chặn digests chưa approve trong admission.
6. Đối chiếu access cloud IAM/storage/namespace đúng bằng metadata.
7. Kiểm co-tenants/node chỉ nếu evidence/indicators hợp lý.
8. Rotate credentials theo scope thực tế, không dump Secrets vào ticket.
9. Fix workload runtime policy/RuntimeClass downgrade checks và IAM least privilege.
10. Regression-test allow approved dummy job và deny cross-team push.
11. Rollback/rebuild signed artifacts, monitor registry/cluster.
12. Postmortem phân biệt confirmed/plausible/unknown, owners/TTL.

### 38.5. Báo cáo

```text
Incident ID, UTC time:
Source tenant/job and code trust:
Pod UID, image digest, SA and CI principal:
Requested RuntimeClass:
Actual sandbox/VMM evidence:
Node/VM/physical allocation:
Registry/API/network access confirmed:
Potential data touched:
Unproven escape paths:
Containment and evidence preservation:
Policy fixes and validation outcomes:
Residual risk, owner and due date:
```

**Tiêu chí đạt:** phân biệt **IAM/registry breach** với **kernel/VM escape**, điều tra theo evidence, không dùng exploit hoặc drain cluster production để xác nhận.

## 39. Checklist chọn ranh giới và xác minh trước production

### 39.1. Threat model và dữ liệu đầu vào

- [ ] Workload owner, tenant, environment và data classification đã rõ.
- [ ] Xác định ai tạo code/image/plugin, có arbitrary executable không.
- [ ] Xác định attacker có thể có quyền process, SA, admin, cloud IAM hoặc physical access.
- [ ] Liệt kê Secrets, object buckets, PVCs, snapshots, CI credentials, registry/signers.
- [ ] Xác định cluster, node/VM, hypervisor, host vật lý, region, account/KMS dùng chung.
- [ ] Tách risk về confidentiality, integrity, availability và account control.
- [ ] Nêu code trust tiers có evidence, không chỉ “trusted theo cảm nhận”.
- [ ] Có threat scenarios về kernel escape, VM/hypervisor bug, VMM devices và side channels.
- [ ] Có threat scenarios về shared API/registry/CI/SA IAM mà không cần kernel escape.
- [ ] Có threat scenarios về data remnants khi VM/host/GPU được reuse.
- [ ] Rủi ro nội bộ/supply-chain và người có quyền sửa policy đã được review.
- [ ] Xác định hard gates về shared kernel, physical tenancy, guest OS, residency và licensing.
- [ ] Nguồn requirement compliance/contract, owner và version được ghi cụ thể.
- [ ] Không biến tính năng vendor thành bảo đảm an toàn nếu thiếu evidence.

### 39.2. So sánh container, sandbox, VM và host

- [ ] Container standard dùng non-root và user namespace/rootless nếu thích hợp.
- [ ] Linux capabilities giảm tối thiểu, không mặc định privileged/hostPath/hostPID.
- [ ] `allowPrivilegeEscalation:false`, seccomp `RuntimeDefault`/approved profile được kiểm.
- [ ] AppArmor/SELinux effective enforcement được xác minh trên node tương ứng.
- [ ] ResourceQuota/cgroups/PID/disk/network limits có owner và monitoring.
- [ ] Không mount kubelet/containerd/Docker socket vào tenant workloads.
- [ ] User-space sandbox compatibility (syscalls/filesystem/network) đã test.
- [ ] Không gắn nhãn gVisor như guest-kernel VM nếu architecture không phải thế.
- [ ] VM-backed runtime/Kata guest kernel/VMM versions và patch policy đã kiểm.
- [ ] MicroVM/VMM cold start, image/rootfs teardown, memory snapshots đã review.
- [ ] VM guest-cloud credentials và metadata endpoint không vượt tenant scope.
- [ ] Guest kernel/OS patching và VMM/hypervisor patching có owners riêng.
- [ ] Dedicated node không bị xem nhầm dedicated physical host.
- [ ] Dedicated cluster không bị xem nhầm physical tenancy/isolation account.
- [ ] Dedicated physical host có provider allocation/contract evidence.
- [ ] Dedicated host có firmware/BMC/asset wipe/retirement evidence.
- [ ] Nếu chọn dedicated VM, còn xét shared host/hypervisor risks.
- [ ] Nếu chọn dedicated host, vẫn xét guest/container workload isolation trong host.
- [ ] Nếu chọn dedicated account, vẫn xét global cloud admins/registry/CI shared services.

### 39.3. Kubernetes placement và identity

- [ ] Workload có correct `RuntimeClass`/CRI handler theo policy.
- [ ] RuntimeClass object thuộc đúng handler đã cài trên eligible nodes.
- [ ] `RuntimeClass.overhead` được đo, không copy các con số giả từ tài liệu.
- [ ] RuntimeClass nodeSelector/tolerations tương thích scheduling mà không hạ boundary.
- [ ] Admission deny missing/unauthorized class trên untrusted namespace.
- [ ] Admission chặn direct nodeName/extra tolerations nhằm vượt pool policy.
- [ ] Node/Namespace labels dùng policy selector không cho tenant sửa.
- [ ] Platform SRE quản lý NodePool, RuntimeClass, webhook/policy versions.
- [ ] PSS/PSA Restricted/Baseline áp đúng ngữ cảnh và mọi container types.
- [ ] Init, sidecar và ephemeral images/privileges được kiểm, không chỉ main container.
- [ ] All images pinned digest và trusted signer/provenance/scan theo release.
- [ ] Pod ServiceAccount dedicated; `automountServiceAccountToken:false` khi không cần API.
- [ ] API RBAC/ClusterRoleBindings/impersonation rights không có wildcard không duyệt.
- [ ] Node cloud IAM roles/metadata permissions là tối thiểu.
- [ ] Cluster-wide controllers, GitOps, CNI/CSI agents có rights/audit riêng.
- [ ] Tenant không tự cấp ClusterRoleBinding, sửa webhook hoặc impersonate admin.
- [ ] Pod request/Node/VMM runtime mismatch có alert thay vì silent fallback.
- [ ] Image pull/mirror/cache và admission theo release records, không dùng tag mutable.

### 39.4. Network, storage, hardware và teardown

- [ ] CNI/NetworkPolicy thực sự enforce Pod traffic; default-deny khi cần.
- [ ] NetworkPolicy không bị dùng để giả cô lập sibling containers cùng Pod.
- [ ] Egress/cloud metadata routes/proxies/VPC firewall có deny/allow tests.
- [ ] Application auth/mTLS vẫn enforce dù VM/Pod nằm internal.
- [ ] Positive control proves approved dummy service available.
- [ ] Negative control proves cross-tenant dummy target denied.
- [ ] Secrets/PVC/PV/CSI snapshots và external object storage có IAM tenant scope.
- [ ] Persistent volumes có reclaim, sanitization, backup retention và encryption controls.
- [ ] VM images/snapshots/memory dumps có keys, access limits và cleanup TTL.
- [ ] Job credentials short-lived; revoke on teardown/reuse.
- [ ] GPU/NIC devices/IOMMU/DMA passthrough isolation được đánh giá thực.
- [ ] GPU/device memory reset/scrub lifecycle có vendor evidence khi multi-tenant.
- [ ] Host firmware/BMC/kubelet/CRI/VMM/guest patch cycles được vận hành.
- [ ] Shared cache/artifact signing/CI runners không phá tenant boundary.
- [ ] Physical co-tenancy yêu cầu provider proof, không suy từ node IDs.
- [ ] Data residency kiểm cả backups/replicas/networking ngoài primary region.

### 39.5. Performance, availability, cost và migration

- [ ] Candidate không đáp ứng hard gate đã bị loại trước khi scoring.
- [ ] Benchmarks dùng synthetic data, image digests và cùng machine/workload class.
- [ ] Ghi p50/p95/p99 cold-start, request latency, memory, CPU, IO, network.
- [ ] Đo per-VM/sandbox memory overhead và Pod requests/limits cụ thể.
- [ ] Không coi performance của một version là đặc tính sản phẩm vĩnh viễn.
- [ ] Compatibility syscalls/drivers/GPU/sidecars đã test theo app.
- [ ] Không tự động fallback từ VM-backed runtime sang standard runc.
- [ ] Cost model gồm infra, patching, operations, logging, HA/DR, spare capacity.
- [ ] Dedicated host có HA, failure-domain spread, RTO/RPO và DR procedure.
- [ ] VM/host/cluster recovery được thử với data giả, không làm gián đoạn production.
- [ ] Có canary upgrade cho kernel/VMM/RuntimeClass/CRI và rollback approvals.
- [ ] Migration có app smoke test, network/storage/identity policy test, performance gates.
- [ ] Tính resource reservations theo runtime overhead và node allocatable.
- [ ] Các rủi ro chưa test được ghi unknown và owner, không gán PASS.

### 39.6. Enforcement proof và incident response

- [ ] Có ADR ghi threat model, hard gates, chosen architecture và residual risks.
- [ ] Intent PodSpec được kiểm **riêng** với actual handler/guest/VMM runtime.
- [ ] Có audit identity/Pod UID/Node/VM/host metadata kèm UTC time.
- [ ] Runtime configuration drift, signer/scan/CVE changes có alert.
- [ ] Có positive và negative test cho RuntimeClass, scheduling, network, IAM.
- [ ] `auth can-i` được chạy đúng identity, không impersonate trái phép.
- [ ] Server-side dry-run chỉ chạy trên sandbox approved/webhook sideEffects rõ.
- [ ] Không dùng container escape/VM escape/host socket access làm lab.
- [ ] Không chạy privileged debug Pod, kernel crash/fork bomb trên production.
- [ ] Incident runbook phân biệt container/Pod/kernel/VM/hypervisor/cloud IAM scopes.
- [ ] Bằng chứng confirmed, suspected, unknown được tách rõ.
- [ ] Containment không xóa evidence, không drain toàn cluster không cần thiết.
- [ ] Có decision threshold khi nào cô lập Pod, Node, VM, physical host hay account.
- [ ] Credential rotation/secret revoke dựa scope và được audit.
- [ ] Exception/privileged node agent có owner, TTL, reviewer và removal plan.
- [ ] Policy downgrade negative tests được chạy lại sau upgrades.
- [ ] Security approval có hạn và revisit khi code trust/tenants/contract thay đổi.
- [ ] Không tuyên bố VM/host cách ly tuyệt đối, chỉ nói rõ controls và evidence.

## 40. Những ngộ nhận thường khiến chọn sai boundary

| Ngộ nhận | Thực tế cần ghi nhớ |
|---|---|
| “Container có kernel riêng như VM.” | Standard Linux container chia sẻ host kernel. |
| “Có Docker nghĩa có VM.” | Docker/OCI không tự tạo guest kernel. |
| “Container không an toàn nên mọi thứ phải chạy VM.” | Lựa chọn phụ thuộc trust/code/data/latency và hard gates. |
| “VM chống được mọi kiểu xâm nhập.” | VMM, hypervisor, guest credentials, IAM và virtual devices còn attack surface. |
| “VM riêng đồng nghĩa host vật lý riêng.” | VMs có thể chung physical host. |
| “Hai Node IDs khác nhau nghĩa hai physical servers khác nhau.” | Node có thể là cloud VM, co-residency chưa chứng minh. |
| “Dedicated Kubernetes node đồng nghĩa dedicated physical host.” | Dedicated node chỉ chứng minh placement trên một node logical. |
| “Dedicated cluster luôn chạy trên dedicated hardware.” | Cluster control plane khác physical tenancy. |
| “Dedicated cloud account tự tách GPU/host/hypervisor.” | IAM scope không là physical proof. |
| “Dedicated host bảo đảm không có lỗ hổng.” | Firmware/BMC/admin/network/storage/software vẫn có risks. |
| “Bare metal là air-gapped.” | Bare metal vẫn có management network và remote admin. |
| “Một dedicated host đủ cho HA.” | Hardware fail có thể làm toàn workload dừng. |
| “Kubernetes Namespace là hard tenant boundary.” | Namespace scope API objects, không kernel/host. |
| “Pod trong namespaces khác nhau không thể cùng node.” | Scheduler có thể đặt cùng node nếu không có policies. |
| “NetworkPolicy ngăn host kernel escape.” | NetworkPolicy là data-plane filtering, không kernel isolation. |
| “NetworkPolicy chặn localhost giữa sidecars cùng Pod.” | Containers cùng Pod thường share network namespace. |
| “RBAC chặn HTTP traffic giữa Pods.” | RBAC kiểm Kubernetes API, không tự là firewall ứng dụng. |
| “Rootless container tạo guest kernel.” | Rootless/user namespaces giảm host UID privilege nhưng kernel vẫn shared. |
| “`readOnlyRootFilesystem` làm container không thể tấn công host.” | Writable volumes/network/syscalls/credentials còn tồn tại. |
| “`allowPrivilegeEscalation:false` chặn mọi kernel exploit.” | Nó giảm một số đường leo thang, không bảo đảm chống zero-day. |
| “Drop ALL capabilities nghĩa không có đường gọi kernel.” | Process vẫn có permitted syscalls. |
| “Seccomp RuntimeDefault giống full VM hardware isolation.” | Seccomp lọc syscalls, không tạo guest kernel. |
| “AppArmor/SELinux thay được signed images.” | LSM và supply-chain integrity là các controls khác nhau. |
| “Cgroups chặn mọi noisy-neighbor DoS.” | Network/disk/control-plane/kernel paths vẫn có thể bị abuse. |
| “Có PSA Restricted thì tự chạy gVisor/Kata.” | PSA kiểm Pod fields; RuntimeClass/CRI handler phải cấu hình riêng. |
| “`runtimeClassName: kata-isolated` chứng minh VM thật đã chạy.” | Đây là intent; cần runtime handler/VMM evidence. |
| “RuntimeClass object tự cài Kata vào node.” | Handler/CRI/runtime/node setup là prerequisite. |
| “Taint là tường an ninh không thể bypass.” | Toleration/nodeName/label mutations cần admission governance. |
| “NodeSelector chứng minh physical allocation riêng.” | Nó chọn node logical theo label. |
| “Nếu Kata không start thì tự đổi sang runc cho availability.” | Silent downgrade vi phạm kernel isolation hard gate. |
| “gVisor là full VM Linux guest kernel trong mọi mode.” | gVisor thường xử lý syscalls bằng user-space Sentry, architecture khác VM guest. |
| “Kata và gVisor hoàn toàn giống nhau vì đều sandbox.” | Kata VM-backed, gVisor syscall mediation; attack surface khác. |
| “MicroVM chỉ là container nhỏ hơn.” | MicroVM dựa hardware-assisted virtualization/VMM. |
| “MicroVM luôn boot tức thì không có overhead.” | Cold start/memory/device setup phải đo theo workload. |
| “Sandbox VM bảo đảm không thể gọi cloud APIs.” | IAM/network/metadata routes độc lập kernel boundary. |
| “Signed image là đủ cho isolation.” | Provenance không thay RuntimeClass/seccomp/VM boundary. |
| “Pod đang Ready nghĩa sandbox thực sự enforce.” | Readiness là health, không proof VMM. |
| “Container RCE mặc nhiên là host compromise.” | Cần evidence host/kernel escape. |
| “VM RCE mặc nhiên là hypervisor escape.” | Guest compromise không tự đồng nghĩa host compromise. |
| “Không có log host attack thì host chắc sạch.” | Absence of evidence chưa chứng minh không có compromise. |
| “Guest kernel riêng nghĩa cloud IAM tự tách.” | API identities phải được scoped/segregated. |
| “Code runner trong VM có thể dùng cluster-admin token.” | Đó là phá control-plane boundary qua credentials. |
| “CI job cần host Docker socket để build mới được.” | Có thể dùng per-job isolated builder/rootless alternatives. |
| “GPU device plugin bảo đảm multi-tenant GPU memory isolation.” | Cần driver/firmware/device isolation evidence. |
| “IOMMU bật là giải quyết mọi GPU side channel.” | IOMMU chỉ là một control, còn firmware/cache/reset risk. |
| “MIG/vGPU tên gọi tự chứng minh đáp ứng compliance.” | Cần vendor configuration và physical/data isolation evidence. |
| “PVC ReadWriteOnce là ACL tenant.” | Nó là attach/access mode, không thay IAM/RBAC/encryption. |
| “Xóa VM là đã xóa snapshot/memory/caches.” | Cần teardown/scrub/snapshot lifecycle policy. |
| “Host riêng không cần disk secure erase khi reassigned.” | Data remnants/lifecycle vẫn là risk. |
| “Thêm dedicated host luôn tăng availability.” | Có thể giảm HA nếu capacity ít/spares thiếu. |
| “VM luôn chậm hơn container một con số cố định.” | Overhead phụ thuộc workloads, VMM, kernels, I/O, hardware và versions. |
| “Benchmark 1 lần đủ để quyết định p99.” | Cần load, sample size, percentiles và confidence. |
| “Scoring weighted có thể bù hard gate không đạt.” | Hard gates phải loại candidate trước scoring. |
| “Điểm tổng cao nghĩa có chứng nhận security.” | Score là công cụ quyết định, không là proof. |
| “Compliance yêu cầu VM tức phải dùng dedicated host.” | Đọc điều khoản cụ thể; VM và physical tenancy khác nhau. |
| “Contract dedicated physical chỉ cần Kubernetes labels.” | Cần provider allocation/contract evidence. |
| “Confidential computing là VM mặc định.” | TEE/confidential VM là tính năng riêng, cần attestation và giới hạn. |
| “Một cách ly hợp lệ hôm nay hợp lệ vĩnh viễn.” | Risk tier/tenants/feature/kernel CVEs và hợp đồng có thể đổi. |
| “Có thể test hard isolation bằng container escape thật trên production.” | Dùng review/config/authorized sandbox và evidence, không exploit. |
| “Một TCP timeout chứng minh cross-tenant deny.” | Cần positive control và healthy target. |
| “Read-only `kubectl get pod` chứng minh VM hardware isolation.” | Cần runtime/physical proof từ platform. |
| “Có thể tắt PSA để debug RuntimeClass policy.” | Không hạ guardrails; dùng fixtures/sandbox và approvals. |
| “Node/VMM evidence đủ mà bỏ qua registry/CI trust.” | Supply-chain có thể chạy malicious code dù boundary đúng. |
| “Cloud account riêng đủ để khỏi patch hypervisor/guest.” | Cả cloud IAM và execution layers phải được bảo vệ. |
| “Một incident push repo khác chứng minh attacker đã chiếm node.” | CI token/registry permission abuse có thể đủ, cần forensic scope. |

## 41. Câu hỏi ôn tập và đáp án định hướng

### 41.1. Kernel, container, Pod và VM

1. **Điểm khác biệt cốt lõi giữa standard Linux container và VM là gì?** Container chia sẻ host kernel; VM có guest kernel riêng qua hypervisor/VMM.
2. **Linux namespace có tạo guest kernel mới không?** Không, namespace giới hạn góc nhìn tài nguyên của process trong cùng kernel.
3. **Cgroups giúp cô lập yếu tố nào?** Phân bổ/giới hạn một số loại CPU, memory, PIDs và tài nguyên khác; không bảo đảm chặn mọi DoS.
4. **Seccomp RuntimeDefault có giống hardware virtualization không?** Không, nó lọc syscalls theo profile của runtime.
5. **Rootless container có loại bỏ kernel escape risk không?** Không; giảm host privileges nhưng vẫn dùng kernel chung.
6. **Một container non-root vẫn có thể bị RCE không?** Có, process non-root vẫn chạy ứng dụng có thể bị khai thác.
7. **HostPath và container runtime socket nguy hiểm vì sao?** Chúng nối workload tới host resources/daemon có quyền cao.
8. **Một Pod và một container có phải cùng boundary không?** Không, Pod có thể chứa nhiều containers cùng network/volumes.
9. **Hai Kubernetes Namespaces có mặc định chặn network nhau không?** Không, cần CNI/NetworkPolicy/application auth.
10. **Kubernetes Namespace có tạo kernel riêng cho tenant không?** Không.
11. **Node là Kubernetes resource hay luôn physical server?** Node có thể là VM hoặc bare-metal machine.
12. **Dedicated Kubernetes node có chứng minh dedicated physical host không?** Không, cần physical allocation evidence.
13. **VM guest khác host ở cấp kernel thế nào?** Guest có kernel riêng, hypervisor/VMM mediates hardware.
14. **Guest VM kernel compromise có mặc nhiên chiếm hypervisor không?** Không; cần đường khai thác/evidence riêng.
15. **VM riêng có tự ngăn mọi cloud IAM data access không?** Không, identity/network/data-plane tách biệt.

### 41.2. Sandbox runtime, host và device

16. **gVisor dùng mô hình nào để giảm host syscall exposure?** User-space Sentry/kernel-like syscall implementation, không mặc định guest Linux kernel như VM.
17. **Kata Containers khác gVisor ở đâu?** Kata chạy containers trong lightweight VMs với guest kernel, gVisor mediated syscalls theo thiết kế khác.
18. **MicroVM là container nhỏ hơn phải không?** Không, microVM là một dạng lightweight virtualization.
19. **Firecracker dựa vào công nghệ host virtualization nào?** KVM trên Linux host trong kiến trúc phổ biến.
20. **Sandboxed container có tự tách Kubernetes control plane không?** Không.
21. **RuntimeClass dùng để làm gì?** Chọn container runtime handler và có thể khai scheduling/overhead.
22. **RuntimeClass có tự cài gVisor/Kata trên node không?** Không, handler/runtime cần được cấu hình bởi platform.
23. **`runtimeClassName: kata-isolated` có chứng minh guest VM đã chạy không?** Không, đó là intent cần runtime verification.
24. **Nếu Pod bỏ runtimeClassName có thể phá sandbox policy không?** Có nếu admission không bắt buộc đúng class.
25. **Taints/labels có là security boundary tuyệt đối không?** Không, phải bảo vệ quyền sửa Node/Pod placement.
26. **Khi runtime sandbox thiếu trên node có được silently fallback sang runc không?** Không nếu guest-kernel boundary là hard gate.
27. **GPU device plugin có tự bảo đảm isolation giữa tenants không?** Không, cần vendor driver/device/memory evidence.
28. **IOMMU có giải quyết mọi rủi ro passthrough không?** Không, firmware/reset/side channels vẫn có thể có.
29. **Dedicated bare-metal host có còn BMC/firmware attack surface không?** Có.
30. **Dedicated physical host có tự tách cloud IAM và backups không?** Không.

### 41.3. Chọn kiến trúc, performance và compliance

31. **Hard gate trong bài này nghĩa là gì?** Điều kiện bắt buộc không thể bù bằng điểm cost/latency.
32. **Nếu hợp đồng yêu cầu exclusive physical host, shared VM đạt không?** Không nếu không có provider physical allocation proof.
33. **Nếu untrusted code không được share host kernel, standard container đủ không?** Không theo requirement đó.
34. **Code nội bộ được review có thể chạy trên hardened container shared nodes không?** Có nếu threat model/controls đủ.
35. **Arbitrary customer code runner nên xem xét boundary nào?** VM-backed sandbox/per-job VM và IAM/storage/network segregation.
36. **Rootless build runner mount Docker socket host có an toàn không?** Không thể giả; socket host mở quyền rất lớn, cần loại bỏ/bảo vệ.
37. **Dedicated cluster có tự dành server vật lý riêng không?** Không.
38. **Dedicated cloud account giải quyết vấn đề nào?** Tăng phân tách IAM/control/data-plane theo thiết kế, không chứng minh physical isolation.
39. **Physical host riêng có tự nâng availability không?** Không, thiếu spare/HA còn tạo SPOF.
40. **Nếu SLA 99,9% nhưng chỉ có một physical host, cần làm gì?** Thiết kế replica/DR/failure-domain với capacity dự phòng và đo RTO/RPO.
41. **Có thể dùng weighted scoring thay hard requirement không?** Không; loại ứng viên không đạt hard gates trước.
42. **Benchmark nên ghi các metric gì?** Startup p95/p99, app latency, CPU, RAM, IO, network, version và sample size.
43. **Một benchmark synthetic có chứng minh Kata/gVisor luôn chậm hơn không?** Không, kết quả phụ thuộc workload/platform.
44. **Nếu performance tốt nhưng guest-kernel isolation FAIL thì có chọn được không?** Không khi boundary đó là hard gate.
45. **Compliance ghi “separate KMS key” thì dedicated host tự đủ không?** Không, cần KMS policy/ownership/evidence riêng.

### 41.4. Cách ly dữ liệu, runtime evidence và incident

46. **VM có tự chặn cross-tenant TCP traffic không?** Không, cần network firewall/App auth/identity.
47. **NetworkPolicy DENY được chứng minh bằng một timeout không?** Không, cần healthy positive control và negative test.
48. **PVC ReadWriteOnce là tenant ACL không?** Không, đó là storage access/attach semantics.
49. **Xóa VM có chắc xóa snapshots/disk/GPU memory không?** Không, cần lifecycle wipe/keys/reset.
50. **Một CI job có cloud-admin token dù chạy VM có an toàn không?** Không, IAM rộng phá dữ liệu/control-plane boundary.
51. **Một image signed có chắc process chạy đúng RuntimeClass không?** Không, artifact trust khác runtime placement.
52. **Pod Ready=true có chứng minh actual VMM/guest isolation không?** Không, đó là workload readiness.
53. **Evidence cho physical host tenancy lấy từ đâu?** Provider allocation/contract/resource inventory theo authority.
54. **Để verify VM boundary cần chứng cứ nào ngoài PodSpec?** CRI/runtime handler, VMM/guest identity và node configuration.
55. **`kubectl auth can-i` kiểm quyền của ai nếu không dùng impersonation?** Identity đang đăng nhập.
56. **Nếu Pod RCE có tự là host kernel compromise không?** Không, cần evidence.
57. **Nếu registry bị push trái phép, nguyên nhân có thể là gì ngoài escape?** CI token/registry/IAM authorization sai.
58. **Nếu sandbox verification không có đủ evidence nên kết luận gì?** UNKNOWN/not independently verified; không đánh PASS.
59. **Khi nào cần xem lại ADR cách ly?** Khi code trust, data, tenant, IAM, runtime, devices, legal mandate hoặc vulnerability thay đổi.
60. **Quy tắc cuối cùng khi chọn container, VM hoặc host riêng là gì?** Bắt đầu từ threat model và hard gates, tách các plane, chọn candidate đáp ứng yêu cầu rồi xác minh runtime/physical/identity evidence.

## 42. Nguồn tham khảo, mẫu quyết định cuối cùng và kết luận

### 42.1. Kubernetes: Pod, RuntimeClass, scheduling và multi-tenancy

Các nguồn này giúp đối chiếu thuật ngữ và API semantics, cần kiểm theo **Kubernetes server/kernel/CRI/runtime version thực tế**. Một manifest `runtimeClassName` không đủ chứng minh VM/hardware isolation nếu thiếu platform setup và runtime evidence.

- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — RuntimeClass handler, scheduling và Pod overhead.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod identity, shared network và volumes.
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/) — namespace, cluster/node/tenant isolation và hard multi-tenancy considerations.
- [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — nodeSelector, affinity, nodeName, labels/taints.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/) — scheduling mechanics, không tự là security boundary.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted, privileged/host namespace restrictions.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce/audit/warn, namespace policy.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API permissions và cluster-level privileges.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Linux capabilities, UID/GID, seccomp, SELinux/AppArmor.
- [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Pod data-plane policies và enforcement.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests, limits, cgroup behavior.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — limits theo Namespace.
- [Kubernetes — Effective Pod Requests and Limits](https://kubernetes.io/docs/concepts/resource-management/effective-pod-requests-limits/) — init, sidecar, overhead/resource accounting.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — identity, resource và action metadata.

### 42.2. Container runtime và Linux kernel

- [Open Container Initiative — Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI runtime configuration, Linux namespaces/capabilities/seccomp hooks.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifests/index/digests.
- [Linux — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html) — Linux namespaces; không đồng nghĩa Kubernetes Namespace.
- [Linux — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — capabilities và privilege decomposition.
- [Linux — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) — syscall filtering interface.
- [Linux kernel — Landlock](https://docs.kernel.org/userspace-api/landlock.html) — một lớp optional filesystem/network mediation theo kernel/version, không thay guest kernel.
- [Rootless Containers](https://rootlesscontaine.rs/) — rootless/user namespace design và limitations.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — image/host/orchestrator security và threat landscape.

### 42.3. Sandboxed containers, VMs và microVMs

- [gVisor Documentation](https://gvisor.dev/docs/) — architecture Sentry/syscall interception, platforms và limitations.
- [gVisor — Kubernetes](https://gvisor.dev/docs/user_guide/quick_start/kubernetes/) — gVisor Kubernetes deployment/RuntimeClass, dùng đúng version.
- [Kata Containers](https://katacontainers.io/) — lightweight VM-backed container isolation.
- [Kata Containers Repository and Documentation](https://github.com/kata-containers/kata-containers) — supported hypervisors, CRI integration, operational docs.
- [Firecracker — MicroVM](https://firecracker-microvm.github.io/) — hardware virtualization using KVM, lightweight VMM, security design.
- [Firecracker GitHub](https://github.com/firecracker-microvm/firecracker) — release/security notes and device model.
- [QEMU](https://www.qemu.org/docs/master/) — VM/device emulation considerations.
- [Linux KVM Documentation](https://docs.kernel.org/virt/kvm/index.html) — Kernel-based Virtual Machine, architecture and API.
- [CNCF — Container Security Whitepaper](https://tag-security.cncf.io/) — security discussions và guidance cần đối chiếu theo nội dung hiện hành.
- [NVIDIA — Multi-Instance GPU User Guide](https://docs.nvidia.com/datacenter/tesla/mig-user-guide/) — device partitioning capabilities/limits; không coi là universal tenancy proof.

### 42.4. Compliance, cloud IAM và physical tenancy

Trong hệ thống thực, đối chiếu **provider-specific documentation** cho "dedicated host", "dedicated instance", "sole tenant", "bare metal", physical location, placement groups, confidential VM, IOMMU/GPU tenancy, host maintenance, contract and evidence. Các tên thương mại có thể mang semantics khác nhau; không thay chúng bằng một câu chung “host riêng”.

- [AWS — Dedicated Hosts](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/dedicated-hosts-overview.html) — ví dụ product-specific physical allocation/tenancy.
- [Google Cloud — Sole-tenant nodes](https://cloud.google.com/compute/docs/nodes/sole-tenant-nodes) — một hình thức provider-managed host allocation.
- [Azure — Dedicated Host](https://learn.microsoft.com/azure/virtual-machines/dedicated-hosts) — another provider-specific model.
- [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — security/privacy controls catalog (mapping phải theo actual requirements).
- [CISA — Secure by Design](https://www.cisa.gov/securebydesign) — operational defense-in-depth principles.

**Lưu ý:** URL/tên tính năng có thể thay theo vendor/version. Bài học không giả những nguồn tham khảo này là chứng nhận an toàn tự động; kiến trúc phải dùng các yêu cầu/nhận định được kiểm và hồ sơ audit thực tế.

### 42.5. Mẫu “bản án kỹ thuật” ngắn cho một kiến trúc

```text
Decision: VM-backed sandbox on platform-controlled dedicated node pool

Because:
  Customer-supplied executable code is untrusted.
  Shared host-kernel boundary is prohibited by the threat model.
  Pod workloads need Kubernetes scheduling/CI integration.
  Dedicated physical host is NOT contractually required.

Hard gates:
  Guest kernel isolation: PASS only with verified Kata/VM handler
  Untrusted Pod cannot use runc/privileged/hostPath: PASS via admission
  Tenant IAM/network/storage separation: PASS after ALLOW/DENY tests
  Kernel/module/GPU compatibility: PASS for this tested workload

Evidence:
  Exact image digest and signer:
  Kubernetes version/RuntimeClass handler:
  Node pool/CRI/VMM/guest version and runtime inventory:
  Approved input/negative test logs with UTC timestamps:
  Cloud IAM/NetworkPolicy/PVC policy:
  Performance p95/p99 and cost:
  Incident/rollback runbooks:

Residual risks:
  Hypervisor/VMM/guest vulnerabilities
  Shared Kubernetes control-plane and platform IAM
  Cloud metadata, network/data-plane misconfigurations
  Host fleet physical tenancy remains shared or unknown

No claim:
  We do NOT claim dedicated physical host isolation.
```

**Ý nghĩa:** Một quyết định tốt nêu cả **điều được chứng minh** và **điều không được cam kết**. Nó cho phép auditors, SRE, developer và incident responder hiểu vì sao chọn boundary này và khi nào phải review lại.

### 42.6. Sơ đồ tổng hợp ranh giới và chủ thể xác minh

```mermaid
flowchart TD
    INPUT["Workload: code trust, tenant, assets, SLA"] --> HARD["Hard gates: guest kernel / physical tenancy / data controls"]
    HARD --> OPTIONS["Container / gVisor / Kata-VM / dedicated host"]
    OPTIONS --> COMPAT["Compatibility and measured cost/latency"]
    COMPAT --> PLANE["IAM, network, storage, registry, control plane"]
    PLANE --> INTENT["Declarative manifest and provisioning intent"]
    INTENT --> ADMISSION["RBAC + PSA + runtime placement policy"]
    ADMISSION --> ACTUAL["Actual CRI/VMM/kernel/VM/host allocation"]
    ACTUAL --> TEST["Authorized positive/negative tests"]
    TEST --> ADR["ADR with residual risks, owner, review date"]
    ADR --> MON["Drift monitoring and incident response"]
    MON --> REVIEW{"Code/data/contract/runtime changed?"}
    REVIEW -->|"Yes"| INPUT
    REVIEW -->|"No"| MON
```

Đây là **vòng đời quyết định**, không là pipeline tự động có sẵn. Những bước đo physical host tenancy, guest attestation hoặc device reset đòi platform/provider-specific tools và quyền hạn rõ ràng.

### 42.7. Bảy nguyên tắc chốt

**Một — Tách execution boundary khỏi control-plane boundary.** OCI container, gVisor, Kata, VM và host riêng xử lý những kiểu isolation khác nhau. Một cluster/account riêng hoặc NetworkPolicy cần thiết nhưng không đồng nghĩa guest kernel/physical isolation.

**Hai — Hard gates đứng trước chi phí và benchmark.** Nếu workload chạy arbitrary code theo threat model cấm shared host kernel, standard container FAIL dù nhanh/rẻ. Nếu hợp đồng yêu cầu exclusive physical server, shared cloud VM FAIL dù có kernel riêng.

**Ba — Sandbox là một họ công nghệ, không phải một lời bảo đảm.** gVisor và Kata có kiến trúc khác nhau; chỉ chọn sau khi kiểm threat reduction, syscall/device compatibility, guest/VMM versions và actual runtime evidence.

**Bốn — Chọn đúng plane để giảm rủi ro.** Một VM không ngăn cloud IAM quá rộng hay API thiếu auth. Một dedicated host không tự thay HSM/KMS policy. Một NetworkPolicy không ngăn kernel exploit. Defense-in-depth phải khớp nơi attacker thực có thể đi qua.

**Năm — Guardrail phải chống được người dùng tự hạ cấp.** RuntimeClass, NodePool selectors, Namespace labels, taints/tolerations, admission policy, image signer và node/IAM permissions cần owners và tests. Nếu tenant tự chọn runtime runc thay Kata, kiến trúc sandbox bị mất ý nghĩa.

**Sáu — Availability và cleanup là một phần của isolation.** VM/host dedicated cần HA, capacity dự phòng, snapshots an toàn và xóa dữ liệu khi reuse. Boundary rất mạnh về confidentiality nhưng không recover được có thể không đáp ứng nhu cầu sản phẩm.

**Bảy — Chỉ khẳng định điều có bằng chứng.** PodSpec là intent; VMM/CRI/host allocation là runtime/tenancy evidence; positive-negative tests kiểm hành vi; compliance audit chứng minh yêu cầu. Unknown không đồng nghĩa PASS hoặc FAIL, mà là việc cần có owner và kiểm tiếp.

### 42.8. Kết luận bài học

**Tiêu chí lựa chọn ranh giới container, máy ảo hoặc host riêng xuất phát từ mô hình tin cậy và mục tiêu cô lập, không phải danh sách tên công nghệ.** Container standard hiệu quả và đủ mạnh cho nhiều ứng dụng nội bộ nếu giảm đặc quyền kernel, ký image, hạn chế secrets/IAM, network và giám sát runtime. Với mã không đáng tin, nên đánh giá sandbox hoặc VM có guest-kernel boundary phù hợp; với yêu cầu không đồng cư trú vật lý, cần dedicated host có hợp đồng và bằng chứng. Trong mọi trường hợp, IAM, storage, mạng, control plane, device và vòng đời dữ liệu vẫn là những trust boundaries riêng.

Trong **DEVSECOPS_CONTAINER_SECURITY**, hành trình thực hành cần giữ thứ tự: **phân loại mã/tài sản/tenant → threat model → xác định hard gates → loại các candidate không đạt → đo compatibility, hiệu năng và TCO → chọn tổ hợp execution/placement/control-plane/data boundaries → triển khai guardrails chống downgrade → kiểm runtime/physical evidence + ALLOW/DENY tests → audit/DR/incident response và review định kỳ**.

**Câu nhớ lâu:** *Đừng hỏi “container, VM hay host riêng cái nào an toàn nhất?”; hãy hỏi “attacker của tôi có quyền gì, tôi cần chặn bước leo thang nào, boundary nào thực sự ngăn được nó và bằng chứng nào chứng minh điều đó?”.*
