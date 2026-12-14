# Sandbox runtime và mô hình cách ly của gVisor

## 1. Vì sao cần sandbox runtime ngoài container thông thường?

Container Linux cung cấp môi trường chạy ứng dụng nhẹ nhờ **namespaces**, **cgroups**, filesystem mounts, Linux capabilities, seccomp và các cơ chế kiểm soát truy cập như AppArmor hoặc SELinux. Container thường không khởi động một kernel riêng: ứng dụng trong container vẫn gọi **Linux kernel của host**. Điều này có lợi cho hiệu suất nhưng cũng đặt một phần đáng kể bề mặt syscall của host vào ranh giới đối diện với code đang chạy trong container.

Ví dụ, một nền tảng cho khách hàng gửi mã xử lý ảnh hoặc thực thi job phân tích dữ liệu có thể không hoàn toàn tin tưởng mã bên trong Pod. Dù image đã được ký, quét CVE, tạo SBOM và Pod sử dụng UID khác root, một lỗ hổng trong kernel hoặc một đường host mount không được kiểm soát vẫn có thể dẫn tới hậu quả lớn. **Sandbox runtime** tạo thêm ranh giới giữa code trong container với hệ điều hành host để giảm tác động khi một tiến trình bị khai thác.

**gVisor** là một công nghệ sandbox container mã nguồn mở. Nó triển khai phần đáng kể giao diện syscall Linux trong một **application kernel chạy ở user space**, tên là **Sentry**, và tích hợp với môi trường OCI/Kubernetes thông qua runtime **runsc**. Thay vì để hầu hết syscall của ứng dụng đi trực tiếp tới Linux kernel host như container thông thường, gVisor xử lý nhiều syscall trong Sentry và chỉ dùng các giao diện host cần thiết. Điều này **giảm bề mặt kernel host phải tiếp xúc trực tiếp với workload**, nhưng không bảo đảm tuyệt đối không thể escape.

Bài **“Sandbox runtime và mô hình cách ly của gVisor”** thuộc chương **Cách ly nâng cao** của module **DEVSECOPS_CONTAINER_SECURITY**, kết nối trực tiếp với bảo vệ image từ build/registry, Pod Security, Linux capabilities, secrets, Kubernetes RBAC, RuntimeClass, quan sát runtime và ứng phó sự cố.

### Kết quả học tập

Sau khi hoàn thành, người học có thể:

1. Mô tả đường xử lý syscall ở container thông thường và ở sandbox gVisor.
2. Giải thích vai trò của **runsc**, **Sentry**, **Gofer**, host Linux kernel và các backend thực thi như **systrap** hoặc **KVM**.
3. Phân biệt gVisor với **runc**, seccomp/AppArmor/SELinux, user namespaces và mô hình sandbox dựa trên VM như Kata Containers.
4. Xác định workload phù hợp gVisor, workload có nguy cơ tương thích hoặc hiệu suất cần kiểm chứng.
5. Tích hợp gVisor với Docker/OCI và Kubernetes **RuntimeClass**, phân biệt khai báo runtime với xác minh runtime thực tế.
6. Thực hiện hai lab an toàn với positive/negative tests, không thử khai thác host hoặc dùng tài nguyên production.
7. Thiết kế chính sách admission, node placement, quan sát, rollback và ứng phó sự cố cho workload sandbox.
8. Giải thích chính xác vì sao sandbox không thay thế image signing/provenance, RBAC, Secrets, network policy và host hardening.

**Phạm vi an toàn:** Các hướng dẫn sửa cấu hình Docker, containerd hoặc cài runtime chỉ mang tính định hướng cho **platform admin có quyền trên node test**. Không đổi runtime mặc định của cluster, không khởi động Pod privileged và không thử syscall nguy hiểm trên node production để “chứng minh” sandbox có thể bị phá.

## 2. Ranh giới bảo mật: từ ứng dụng đến kernel host

### 2.1. Container Linux thông thường

~~~mermaid
flowchart TD
    APP["Ứng dụng bên trong container"] --> SYS["Linux syscall ABI"]
    SYS --> HOST["Linux kernel host"]
    HOST --> VFS["Filesystem / network / process / devices"]
    OCI["OCI runtime như runc"] --> NS["Namespaces, cgroups, mounts, capabilities"]
    NS --> HOST
    PSS["Seccomp / AppArmor / SELinux / Pod Security"] --> HOST
~~~

Container thường dùng cùng kernel host nhưng có các cơ chế cô lập:

- **Namespaces**: tạo góc nhìn riêng cho tiến trình, network, mount, PID, user, IPC và các tài nguyên có hỗ trợ.
- **Cgroups**: quản lý và giới hạn CPU, memory, PID hoặc tài nguyên khác.
- **Linux capabilities**: chia đặc quyền root thành các nhóm quyền nhỏ hơn.
- **Seccomp**: lọc syscall theo chính sách cho phép/từ chối/trap tùy cấu hình.
- **LSM**: AppArmor/SELinux có thể hạn chế quyền đọc/ghi, socket và hành động khác tùy policy.
- **Filesystem mounts**: giới hạn đường dẫn mà container thấy và quyền ghi.
- **OCI runtime**: cấu hình môi trường thực thi theo OCI Runtime Specification.

Những lớp này quan trọng và phải được tiếp tục sử dụng. Tuy nhiên, một syscall được phép vẫn có thể kích hoạt code trong kernel host. Sandbox gVisor giảm phần syscall API từ ứng dụng phải được kernel host xử lý trực tiếp.

### 2.2. Ranh giới bổ sung của gVisor

~~~mermaid
flowchart TD
    APP["Ứng dụng trong sandbox"] --> ABI["Linux syscall ABI nhìn từ ứng dụng"]
    ABI --> SENTRY["gVisor Sentry — application kernel trong user space"]
    SENTRY --> NET["Network stack và tài nguyên được ảo hóa"]
    SENTRY --> GOFER["Gofer / filesystem access mediation"]
    SENTRY --> PLATFORM["Platform backend: systrap / KVM / loại hỗ trợ khác"]
    GOFER --> HOST["Linux kernel host"]
    PLATFORM --> HOST
    NET --> HOST
    RUNSC["runsc — OCI runtime và quản lý sandbox"] --> SENTRY
    CRI["Docker / containerd / CRI"] --> RUNSC
    PSS["Pod Security, seccomp, LSM, capabilities, RBAC"] --> CRI
~~~

**Đọc sơ đồ đúng cách:**

1. Ứng dụng bên trong gVisor vẫn thấy một giao diện **giống Linux** và chạy như một process/container workload bình thường ở mức ứng dụng.
2. **Sentry** triển khai/ảo hóa phần lớn hành vi kernel mà ứng dụng cần. Nó không phải một Linux kernel riêng chạy như guest OS thông thường.
3. **Gofer** hỗ trợ trung gian truy cập filesystem của host theo mô hình và cấu hình gVisor; đường triển khai filesystem có thể thay đổi theo phiên bản/backend.
4. **Platform backend** là cách Sentry cô lập và chặn/chuyển tiếp các hoạt động của workload tới Sentry, đồng thời điều phối việc tiếp xúc với kernel host.
5. gVisor vẫn phải dùng một tập syscall và tài nguyên của host để hoạt động. Nếu host kernel, hypervisor, runtime hoặc chính Sentry/Gofer có lỗ hổng, ranh giới này vẫn có thể bị xâm phạm.
6. Các lựa chọn của Docker/Kubernetes, network/volume và PodSpec quyết định những gì sandbox được tiếp cận ngay từ đầu.

**Không nên diễn giải** “gVisor giả lập Linux syscall” thành “mọi syscall đều bị chặn” hoặc “ứng dụng không còn liên hệ gì với kernel host”. gVisor là **một lớp cách ly bổ sung**, không phải một chứng minh bảo mật tuyệt đối.

## 3. Các thành phần quan trọng của gVisor

### 3.1. runsc — OCI runtime

**runsc** là runtime triển khai giao diện OCI cho gVisor. Trong môi trường phù hợp, Docker/containerd có thể chọn runsc thay cho OCI runtime mặc định khi tạo container hoặc sandbox.

Vai trò thường gặp:

- Nhận cấu hình bundle/container từ container engine và tạo sandbox.
- Chuẩn bị tiến trình Sentry và các thành phần liên quan.
- Quản lý lifecycle start/stop, console/logs, tài nguyên sandbox theo khả năng runtime.
- Kết nối với hệ thống host cho network, filesystem và resource constraints.
- Tích hợp với container engine qua cơ chế runtime/shim đã được hỗ trợ.

**runsc không tự trở thành Kubernetes RuntimeClass** sau khi cài binary. Node container runtime/CRI phải được cấu hình với một **handler** thích hợp, rồi cluster phải có RuntimeClass tham chiếu handler đó.

### 3.2. Sentry — application kernel trong user space

**Sentry** là trung tâm của gVisor:

- Nhận và xử lý nhiều syscall từ ứng dụng trong sandbox.
- Cung cấp các khái niệm kernel như process, filesystem interfaces, signals, sockets và scheduling theo phạm vi gVisor hỗ trợ.
- Kiểm soát góc nhìn của tiến trình đối với các interface như một số phần của **/proc** và resource ảo hóa.
- Giảm nhu cầu đưa syscall ứng dụng trực tiếp tới kernel host.
- Chuyển các hoạt động thật cần thiết tới thành phần host thông qua những đường được điều khiển.

Sentry không thể được coi là một triển khai đầy đủ, tương đương mọi phiên bản Linux kernel: syscall, flag, device, ioctl, BPF, ptrace, performance counter và các đặc tính kernel đặc thù có thể **không có**, **khác hành vi**, hoặc có giới hạn hiệu suất. Phải kiểm tra phiên bản gVisor và workload cụ thể.

### 3.3. Gofer — trung gian truy cập filesystem

Ứng dụng có thể đọc image rootfs, ghi volume dữ liệu hoặc mở đường dẫn khác. gVisor dùng cơ chế **Gofer** và các đường filesystem được cấu hình để giới hạn cách Sentry tiếp xúc với host filesystem.

- Gofer có thể xử lý yêu cầu truy cập tệp theo giao diện được Sentry sử dụng.
- Thực thi filesystem và cơ chế chia sẻ/mount phụ thuộc release/runtime options; không mọi đường tệp đều phải đi qua một giao thức cố định.
- Các cấu hình tối ưu như đường truy cập file trực tiếp có thể thay đổi đặc tính performance và security; phải review đúng phiên bản.
- Bảo vệ bằng mount permissions, read-only mounts, owner/group, SELinux/AppArmor và ranh giới volume vẫn quan trọng.

**Không cấp một hostPath tới /var/lib/kubelet, /run/containerd hoặc /etc/kubernetes rồi cho rằng Gofer tự động làm nó an toàn.** Dù thông qua sandbox, dữ liệu được cấp quyền truy cập vẫn có nguy cơ rò rỉ hoặc bị sửa theo quyền cho phép.

### 3.4. Network stack

gVisor có thể cung cấp **userspace network stack (Netstack)** hoặc đường networking thích hợp với cấu hình runtime. Ứng dụng vẫn mở socket và dùng TCP/UDP theo giao diện Linux hỗ trợ, nhưng việc xử lý packet, routing, host networking và kết hợp CNI có thể khác container thông thường.

Điểm cần kiểm tra:

- Pod-to-Pod/Service, DNS, localhost và sidecar nếu có.
- NetworkPolicy/CNI và proxy DNAT/SNAT trên dataplane thật.
- Throughput, latency, số lượng kết nối, UDP/TCP và connection tracking.
- Network monitoring eBPF: công cụ theo dõi trực tiếp syscall trong kernel host có thể thấy **khác** so với hành vi trong Sentry.
- Dịch vụ hostNetwork/node-local và các đường đặc quyền cần được hạn chế độc lập.

**gVisor không phải network firewall.** Nó không tự biến một Pod được phép egress toàn Internet thành Pod có egress allowlist.

### 3.5. Systrap và KVM là backend, không phải các mức bảo đảm tuyệt đối

gVisor hỗ trợ những phương thức thực thi/cách ly khác nhau tùy bản phát hành và cấu hình:

| Backend/platform | Ý tưởng chính | Điều cần đánh giá |
| --- | --- | --- |
| **systrap** | Chuyển trap syscall từ ứng dụng tới Sentry bằng cơ chế Linux được backend hỗ trợ, thay vì để syscall ứng dụng đi thẳng đến kernel host như container truyền thống | Host kernel support, overhead syscall, isolation characteristics và version |
| **KVM** | Sử dụng cơ chế ảo hóa phần cứng/KVM của host để cung cấp một phương thức chạy sandbox khác | Host có **/dev/kvm** và chính sách cấp quyền đúng, overhead, nested virtualization |
| **Các backend cũ/khác** | Có thể tồn tại ở một số phiên bản hoặc trạng thái bảo trì khác nhau | Chỉ dùng theo tài liệu và support matrix của release thực tế |

**Lưu ý thuật ngữ:** KVM backend của gVisor **không đồng nghĩa** tự động triển khai một full Linux guest VM như mô hình Kata Containers. Cả hai có thể sử dụng cơ chế ảo hóa, nhưng kiến trúc, guest components và đường syscall/FS khác nhau. Một backend được chọn vì hiệu năng không tự tạo ra policy mạnh hơn nếu container vẫn được cấp quyền hostPath/Secrets rộng.

Không khẳng định systrap luôn nhanh hơn KVM hoặc ngược lại trên mọi workload. Độ trễ syscall, tỷ lệ I/O, cache, host kernel/CPU và topology quyết định kết quả thực tế.

## 4. Đường xử lý một syscall: khác nhau ở đâu?

Giả sử ứng dụng trong Pod cần mở tệp cấu hình và gửi một TCP request.

### 4.1. Với container sử dụng runc thông thường

~~~mermaid
sequenceDiagram
    participant A as App process
    participant K as Host Linux kernel
    participant FS as Host/container filesystem
    participant N as Network dataplane
    A->>K: openat/read
    K->>FS: Thao tác filesystem theo namespaces/LSM
    FS-->>K: Kết quả
    K-->>A: File descriptor/data
    A->>K: socket/connect/send
    K->>N: Networking theo netns, policy, route
    N-->>K: Kết quả
    K-->>A: Return
~~~

Host kernel phải triển khai syscall được ứng dụng gửi, dù namespaces, seccomp và LSM có thể hạn phạm vi hành động.

### 4.2. Với gVisor

~~~mermaid
sequenceDiagram
    participant A as App trong sandbox
    participant S as Sentry
    participant G as Gofer / host mediation
    participant K as Host Linux kernel
    participant N as Network / storage
    A->>S: openat/read qua giao diện syscall sandbox
    S->>G: Yêu cầu dữ liệu theo quyền sandbox
    G->>K: Host operations cần thiết
    K->>N: Truy cập tài nguyên thật
    N-->>G: Kết quả
    G-->>S: Kết quả đã trung gian
    S-->>A: Linux-compatible result
    A->>S: socket/connect/send
    S->>K: Những host operations cần thiết theo backend
    K-->>S: Kết quả
    S-->>A: Return
~~~

Sơ đồ **rút gọn**: gVisor có nhiều đường tối ưu; không nên suy rằng mọi syscall đi theo đúng từng bước trên mọi phiên bản. Ý nghĩa bảo mật là ứng dụng **không trực tiếp điều khiển toàn bộ bề mặt syscall kernel host** như trong mô hình container thông thường.

### 4.3. Chuyển bề mặt tin cậy, không loại bỏ nó

Với gVisor, attacker có thể tập trung vào:

- Lỗ hổng hoặc logic không đúng trong syscall implementation của Sentry.
- Giao thức/đường trao đổi giữa Sentry và Gofer.
- Host operations do sandbox thực hiện, host kernel hoặc cơ chế ảo hóa.
- Lỗi runtime/containerd/CRI khi tạo sandbox hay mount volume.
- Cấu hình Pod cấp host namespace/volume/device không phù hợp.
- ServiceAccount tokens, cloud IAM hoặc dữ liệu mà ứng dụng **được phép** đọc.

**Giảm attack surface** không tương đương **giảm mọi rủi ro xuống bằng 0**. Cần cập nhật gVisor/runc/containerd/host kernel, phân quyền người quản trị và bảo vệ đường phân phối image.

## 5. So sánh gVisor với runc, VM sandbox và các cơ chế hardening

| Tiêu chí | Container Linux thông thường (runc) | gVisor (runsc) | Sandbox dựa trên VM, ví dụ Kata Containers |
| --- | --- | --- | --- |
| Mô hình chính | Process cô lập bằng namespaces/cgroups, chia sẻ kernel host | Sentry cung cấp syscall kernel-like trong user space, trung gian host operations | Guest kernel/VM được tách khỏi host qua hypervisor |
| Syscall ứng dụng | Nhiều syscall vào kernel host trực tiếp | Nhiều syscall được xử lý qua Sentry | Syscall xử lý bởi guest kernel, hypervisor phân ranh với host |
| Bề mặt host kernel | Phụ thuộc namespace/seccomp/LSM và syscall được phép | Giảm tiếp xúc trực tiếp qua lớp application kernel | Phụ thuộc hypervisor, guest/host integration và virtual devices |
| Tương thích Linux | Thường gần host kernel nhất | Có khác biệt với một số syscall/device/kernel features | Có guest kernel tương đối đầy đủ nhưng vẫn phụ thuộc VM/device support |
| Startup/footprint | Thường thấp | Thêm overhead sandbox, tùy workload | Thêm boot/memory/guest overhead, tùy technology |
| I/O/syscall overhead | Thường thấp trên syscall host | Có thể cao hơn với workload nhiều syscall/file I/O | Tùy guest/host interface, virtio, filesystem sharing |
| Network observability | Host eBPF/syscall tools thường thấy nhiều hoạt động kernel | Nội bộ Sentry có thể không hiển thị như syscall host truyền thống | Host sees guest boundary; cần guest/VM-aware telemetry |
| Bảo vệ mặc định | Chỉ mạnh bằng cấu hình runtime/host | Thêm ranh giới sandbox, vẫn cần policy/permissions | Thêm ranh giới VM, vẫn cần policy/permissions |
| Chọn cho workload | Ứng dụng tiêu chuẩn đã được tin và harden | Mã kém tin cậy, multi-tenant, job runtime theo compatibility | Cần ranh giới kernel/VM riêng và compatibility theo guest |

**Không xếp hạng “gVisor luôn an toàn hơn Kata” hay “VM luôn tốt hơn mọi trường hợp”.** Chọn dựa trên threat model, khả năng hỗ trợ kernel interface, yêu cầu tuân thủ, performance, cách vận hành, workload identity và đo thực tế.

### 5.1. gVisor không thay thế seccomp, AppArmor hoặc SELinux

- **Seccomp:** Giới hạn syscall được process có thể dùng ở lớp kernel/khả năng sandbox; chính sách nào có hiệu lực phụ thuộc runtime. Dùng seccomp đúng cho workload và runtime, thử tương thích.
- **AppArmor/SELinux:** Hạn quyền filesystem/process theo security labels/profile hỗ trợ; có thể bảo vệ tiến trình runtime/gofer/host. Cần cấu hình phù hợp với cách gVisor chạy.
- **Linux capabilities:** Giảm quyền của process; sandbox không tự cho phép một container có **SYS_ADMIN** hoặc **privileged** trở nên ít rủi ro.
- **User namespaces/rootless:** Có thể chuyển ánh xạ UID hoặc giới hạn quyền host; khác với việc Sentry xử lý syscall.
- **Pod Security Standards:** Hạn các PodSpec gây mất cách ly; gVisor không thay Pod Security Admission.

Một tổ chức có thể kết hợp nhiều lớp, nhưng phải **đo hiệu lực thực tế**. Không copy seccomp profile một cách mù quáng nếu runtime cần host operations khác biệt.

### 5.2. Khi nào nên xem xét gVisor?

Ví dụ sử dụng có lý:

1. Nền tảng chạy mã do nhiều khách hàng gửi, nhưng vẫn yêu cầu ranh giới quyền chặt và resource limits.
2. CI/test runner xử lý mã chưa được tin cậy (vẫn cần cô lập secret signing/deploy).
3. Batch jobs xử lý plugin hoặc script của bên ngoài với giới hạn thời gian và mạng.
4. Một số workload nhiều tenant cần giảm syscall attack surface của host.
5. Dịch vụ web có dependency native rủi ro hoặc data-plane mở rộng, sau khi test compatibility.

Ví dụ cần **đánh giá sâu**, không bật mặc định:

- Ứng dụng yêu cầu eBPF, ptrace/debug kernel-level, perf tracing hoặc module kernel.
- GPU/accelerator/device passthrough, ioctl đặc thù hoặc driver userspace phụ thuộc kernel.
- High-performance packet processing, DPDK, SR-IOV hoặc networking đặc biệt.
- Filesystem/FUSE, inotify/fanotify, mmap, lock semantics hoặc volume backend có yêu cầu chính xác.
- Database nhiều fsync, latency-sensitive storage, throughput cao hoặc workload yêu cầu syscall hiếm.
- Service mesh hoặc sidecar có yêu cầu iptables/NET_ADMIN, hostNetwork/hostPID.
- Agent bảo mật/cấu trúc hạ tầng cố ý giám sát host kernel hoặc sử dụng privileged mounts.

**Đánh giá theo loại workload và phiên bản runtime**, không kết luận chỉ từ việc ứng dụng “có thể start”.

## 6. Thiết kế threat model cho sandbox

### 6.1. Tài sản cần bảo vệ

| Tài sản | Hậu quả nếu lộ | Kiểm soát ngoài gVisor |
| --- | --- | --- |
| Host kernel/node OS | Ảnh hưởng nhiều Pod, credential node | Patch, host firewall, LSM, node hardening, monitoring |
| Container runtime socket | Có thể quản lý container hoặc mount host | Không đưa socket vào Pod, quyền host |
| Kubelet kubeconfig và node certificates | Mạo danh node hoặc truy cập tài nguyên được node phép | Không hostPath nhạy cảm, credential rotation |
| Kubernetes ServiceAccount token | API access theo RBAC của Pod | automount false khi không cần, token ngắn hạn, RBAC |
| Cloud metadata/node IAM | Truy cập tài nguyên cloud không thuộc workload | Workload identity, metadata hardening, IAM least privilege |
| PVC/Secret mount của Pod | Rò dữ liệu nghiệp vụ | Volume scope, ACL, encryption, secret rotation |
| Network access từ Pod | Lateral movement/egress exfiltration | Default-deny NetworkPolicy, DNS/egress controls, app auth |
| CI signing keys và registry credentials | Supply-chain compromise | KMS, signed image/provenance, phân tách pipeline |

### 6.2. Những câu hỏi threat model phải trả lời

1. Attacker có thể thực thi code tùy ý **bên trong** container không?
2. Attacker có thể tạo/sửa PodSpec, image, volumes hoặc ServiceAccountName không?
3. Dữ liệu nào cùng nằm trên một host/Pod/volume và có yêu cầu tenant isolation?
4. Runtime có syscall, device, mount hoặc network escape surfaces nào không được gVisor hỗ trợ hoặc bảo vệ?
5. Node có được dedicated cho untrusted workload không? Nếu node cũng chứa control-plane agent với quyền cao, hậu quả thay đổi thế nào?
6. Có yêu cầu bảo vệ giữa tenants vượt khỏi khả năng của một node shared-kernel không?
7. Nếu runtime bị lỗi hoặc crash, điều gì xảy ra với Pod, PVC, retry, message processing và availability?
8. Có thể quan sát hoạt động ở Sentry/Gofer và đối chiếu với host telemetry khi điều tra không?
9. RuntimeClass có được thực thi bởi admission hay tenant có thể chọn runtime kém cách ly?
10. Khi runtime image hoặc containerd shim bị cập nhật, có canary/rollback không?

**Đầu ra:** Một bản permission matrix, compatibility matrix, danh sách trusted nodes, rule admission, test cases, logging sources và runbook. Chỉ gắn runtimeClassName mà không trả lời các câu hỏi này chưa tạo ra bảo đảm đa tenant hoàn chỉnh.

## 7. Gắn gVisor vào Docker/OCI: vận hành và rủi ro cấu hình

### 7.1. Các tầng cài đặt

~~~mermaid
flowchart TD
    CLI["docker run --runtime=runsc"] --> ENG["Docker Engine"]
    ENG --> CONFIG["Runtime registration do platform admin quản lý"]
    CONFIG --> RUNSC["runsc binary / OCI runtime"]
    RUNSC --> SENTRY["Sentry sandbox"]
    SENTRY --> HOST["Host kernel / filesystems / network"]
~~~

**Cần có cả ba điều kiện:**

1. Host đã cài một bản **runsc** phù hợp, đáng tin cậy, đã kiểm nguồn/version.
2. Docker daemon được platform admin đăng ký runtime tên **runsc** hoặc tên khác đã thống nhất.
3. Người chạy container **chỉ định đúng runtime**, hoặc chính sách nền tảng chọn mặc định theo workload.

**Có runsc binary trên disk không tự chứng minh Docker hoặc Kubernetes đang sử dụng gVisor.** Nếu Docker báo **unknown or invalid runtime name**, phải điều tra runtime registration; không mở quyền Docker socket cho Pod để tự sửa.

### 7.2. Mẫu cấu hình Docker mang tính mô tả

Ví dụ logic (không phải quy trình thay file trực tiếp trên production):

~~~json
{
  "runtimes": {
    "runsc": {
      "path": "/usr/local/bin/runsc"
    }
  }
}
~~~

Đường path là **ví dụ**. Docker configuration, CLI binary, platform flags và cách đăng ký runtime phụ thuộc OS/distribution/version; cấu hình daemon thực tế có thể chứa nhiều trường khác. **Không ghi đè daemon.json** chỉ bằng fragment này, vì có thể làm Docker không khởi động hoặc mất runtime config hiện hành.

Quy trình platform team cần:

1. Xác định source of truth của daemon config.
2. Pin và xác minh gVisor/runsc release được phê duyệt.
3. Triển khai trên máy test hoặc node pool riêng, có rollback.
4. Kiểm tra runtime xuất hiện trong **docker info**.
5. Chạy workload không có host privileges, xác minh runtime selection và hoạt động.
6. Kiểm tra logs, metric, resource utilization và compatibility.
7. Sau đó mới xét rollout production.

### 7.3. Vì sao không đổi default runtime toàn host ngay?

Docker/containerd host có thể đồng thời chạy monitoring agent, build jobs, CI, container privileged hoặc hệ thống khác. Đổi default runtime có thể làm những workload chưa tương thích gVisor khởi động lỗi hoặc hoạt động sai. Cách triển khai thận trọng:

- Dùng **explicit runtime selection** cho những workload đã được review.
- Dùng pool node/test runner riêng khi có nhiều mã không tin cậy.
- Giữ đường quay lại runtime tiêu chuẩn cho workload thuộc phạm vi được phép, có owner.
- Không cho chính attacker chọn quay về runtime yếu hơn nếu workload có chính sách bắt buộc sandbox.

**Lưu ý quản trị:** Quyền truy cập Docker socket thường tương đương quyền quản lý container rất rộng trên host. Mọi thao tác lab Docker cần môi trường test và người có quyền được phê duyệt.

## 8. Kubernetes RuntimeClass và CRI sandbox: đường tích hợp thực tế

### 8.1. RuntimeClass không tự cài runtime

Kubernetes sử dụng **RuntimeClass** để chọn runtime handler cho Pod. RuntimeClass là object **cluster-scoped**:

~~~yaml
# Ví dụ cấu trúc do PLATFORM ADMIN chuẩn bị; KHÔNG tự apply nếu cluster chưa hỗ trợ.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: runsc
handler: runsc
~~~

Field **handler: runsc** phải khớp tên handler mà **container runtime/CRI của node** đã cấu hình. **Không có bảo đảm chung** rằng mọi cluster có handler này, hoặc gVisor luôn mang tên **runsc**. Tùy distro có thể dùng tên **gvisor**, tên riêng hoặc shim/config khác.

Nếu Pod đặt **runtimeClassName: runsc** mà scheduler đưa tới node không có handler tương ứng, Pod có thể không tạo được sandbox/container và báo lỗi ở Events. **kubectl apply thành công không chứng minh đã chạy bằng Sentry.**

### 8.2. Quy trình chọn RuntimeClass

~~~mermaid
sequenceDiagram
    participant U as Admin/CI
    participant API as Kubernetes API server
    participant RC as RuntimeClass policy
    participant SCH as Scheduler
    participant N as Node kubelet + CRI
    participant R as runsc/gVisor
    U->>API: Create Pod spec.runtimeClassName=runsc
    API->>RC: Admission/defaulting/checks
    API-->>U: Accepted nếu API/policy cho phép
    API->>SCH: Pod chờ scheduling
    SCH->>N: Chọn node phù hợp
    N->>N: Lookup runtime handler runsc
    N->>R: Tạo sandbox bằng runtime đã cấu hình
    R-->>N: Container/sandbox status
    N-->>API: Pod conditions, container statuses
~~~

Một số cluster cấu hình thêm **scheduling.nodeSelector/tolerations** trong RuntimeClass để chỉ dùng các node hỗ trợ sandbox. Cấu hình **overhead** cũng có thể phản ánh chi phí pod sandbox cho scheduler/quota khi phù hợp. Đây là phần trách nhiệm của platform, không nên để người dùng tự giả định mọi node có gVisor.

### 8.3. Node scheduling có thể phụ thuộc RuntimeClass

Ví dụ khi platform đã gắn một nhãn đáng tin cho node pool gVisor:

~~~yaml
# Ví dụ RuntimeClass do platform admin duy trì.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: runsc
handler: runsc
scheduling:
  nodeSelector:
    sandbox-runtime: gvisor
~~~

Node phải được **platform admin gắn nhãn đúng** và có handler gVisor. Nếu tổ chức dùng cơ chế bảo vệ label theo NodeRestriction, cần thiết kế nhãn/namespace dành riêng cho admin; **không tin label do một kubelet không tin cậy có thể tự tạo**.

Phạm vi tài nguyên có thể bị ảnh hưởng bởi pod scheduling:

- Node pool có label/toleration đúng nhưng chưa cài runsc → Pod sandbox creation fail.
- Node có runsc nhưng RuntimeClass nodeSelector không match → Pending/Unschedulable.
- Node vừa nâng cấp shim gVisor gây lỗi compatibility → chỉ các Pod bị chọn runtime đó bị ảnh hưởng nếu phân tách pool tốt.
- RuntimeClass được sửa hoặc xóa → rollout/recreation có hành vi khác; cần RBAC/audit.

### 8.4. Ai được phép chọn hoặc né runtime?

Một tenant có quyền **create pods** thường có khả năng chỉ định **runtimeClassName** trong PodSpec nếu admission không kiểm soát. Kubernetes RBAC thông thường **không cung cấp một quyền “use runtimeClass X” riêng chung cho mọi phiên bản** để mặc định ràng buộc việc lựa chọn đó.

Nếu workload **bắt buộc** chạy gVisor, admission policy phải:

1. Xác định namespace/ServiceAccount/label hoặc danh tính workload nào thuộc nhóm bắt buộc sandbox.
2. Yêu cầu **runtimeClassName** đúng; không cho thiếu hoặc đổi sang runtime kém cách ly.
3. Bảo vệ quyền thay PodSpec/namespace labels/admission policy.
4. Hạn privileged/hostPath/host namespace và capability nguy hiểm.
5. Ghi audit khi request không tuân thủ hoặc RuntimeClass bị sửa.

Chọn runtime là **policy trust boundary**, không chỉ là tùy chọn performance. Tên RuntimeClass trong YAML chỉ mô tả yêu cầu gửi tới API; cần bằng chứng CRI handler thật đang được chạy.

### 8.5. PodSpec không tự bảo đảm mọi trường tương thích

Ví dụ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandboxed-example
  namespace: app-lab
spec:
  runtimeClassName: runsc
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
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
~~~

**Đây là ví dụ minh họa, không chạy được nếu RuntimeClass và namespace chưa được chuẩn bị.** Production phải pin image digest đã scan/ký, xác minh supply-chain provenance, xác thực registry, chọn đúng StorageClass/NetworkPolicy và đo memory/CPU overhead của sandbox. Bản thân gVisor không tự tạo resource requests/limits, seccomp, ServiceAccount least privilege hoặc network isolation.

## 9. Ranh giới filesystem, secrets, process và network khi dùng gVisor

### 9.1. Filesystem và volume

Một Pod gVisor có thể được cấp filesystem root từ image, **emptyDir**, PVC, ConfigMap, Secret hoặc volume khác tùy runtime/kubelet/driver support. Những volume này có quyền truy cập riêng:

- **readOnlyRootFilesystem: true** giúp ngăn ghi rootfs, nhưng không tự ngăn ghi **emptyDir/PVC** mounted.
- **fsGroup/runAsUser/runAsGroup** vẫn liên quan đến quyền tệp, dù cơ chế mount/Gofer có thể làm behavior khác cần thử.
- **hostPath** nhạy cảm không được đưa vào ứng dụng chỉ vì Pod chạy gVisor.
- **CSI volume**, Unix file locking, inotify, mmap, chmod/chown, symlink và performance cần được thử nếu workload phụ thuộc sâu.
- **Secret projection** vào Pod vẫn là dữ liệu mà process có thể đọc theo permission. Nếu bị compromise, attacker có thể lấy credential được mount.
- Với nhiều containers cùng Pod, chia sẻ IPC/network/volume tùy cấu hình Pod; đừng xem gVisor tạo ranh giới tenant mạnh giữa các containers **trong cùng một Pod**.

### 9.2. Process và Linux syscall semantics

gVisor cố mô phỏng các hành vi Linux cần thiết, nhưng một số syscalls có thể:

- Hoạt động với semantics khác host kernel.
- Trả **ENOSYS**, **EPERM** hoặc lỗi khác nếu chưa hỗ trợ/bị policy từ chối.
- Có overhead đáng kể khi workload nhiều context switches hoặc filesystem operations.
- Hoạt động khác giữa systrap/KVM, phiên bản runsc và kernel host.
- Tương tác khác với debugger, profiler hoặc security agent.

**Không chữa mọi lỗi EPERM bằng privileged/capabilities**. Cần phân biệt syscall chưa hỗ trợ, quyền file, seccomp/LSM, Pod Security, thiếu device và các lỗi ứng dụng. Phương án có thể là cập nhật gVisor phiên bản đã thử, thay thư viện, sửa feature usage hoặc chuyển một workload đã được phân loại sang node/runtime khác.

### 9.3. Networking, DNS và chính sách egress

gVisor có thể cung cấp networking phù hợp với ứng dụng nhưng **Kubernetes NetworkPolicy vẫn là lớp riêng**. Trong production:

- Mặc định chặn ingress/egress đối với Pod được phân loại, rồi mở DNS/Service cần thiết.
- Xác minh CNI enforce policy cho Pod gVisor; không chỉ thử với Pod runc.
- Đo DNS, TCP/UDP, gRPC, TLS handshakes, keepalive, HTTP/2, timeouts và network proxy.
- Hạn node-local DNS, cloud metadata và các endpoint host bằng host firewall/CNI host policy theo nền tảng.
- Không cho worker sandbox egress Internet tùy ý để tải script/execute code không kiểm soát.
- Không tắt TLS verification khi service networking gặp vấn đề.

### 9.4. Kubernetes identity không thay đổi theo runtime

ServiceAccount identity và Kubernetes RBAC của Pod **không tự thay đổi** khi gắn RuntimeClass runsc. Một token của ServiceAccount được cấp quyền **get secrets** hoặc **nodes/proxy** vẫn rất nhạy cảm dù app chạy trong gVisor. Nếu app không cần Kubernetes API, dùng:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

Đây chỉ là fragment PodSpec. Một Pod có thể chủ động khai báo projected token volume hoặc nhận cloud identity qua phương thức khác nếu người tạo Pod có quyền; admission và workload identity policy phải được kiểm soát độc lập.

### 9.5. Device và host integration

Các device như GPU, FUSE, block devices hoặc đặc trưng ioctl có thể yêu cầu hỗ trợ riêng hoặc không tương thích gVisor. **Không cấp /dev/kvm, /dev/fuse, /dev/net/tun hoặc /dev toàn bộ vào Pod ứng dụng như biện pháp sửa lỗi mặc định**. Quyền của node runtime/host để dùng KVM backend cũng khác với việc cho workload bên trong sandbox truy cập trực tiếp thiết bị đó.

## 10. Lab A — Docker chạy BusyBox qua runsc và kiểm chứng runtime

### 10.1. Mục tiêu, giới hạn và điều kiện

Lab này không cài gVisor. Nó chỉ chạy **nếu** một host Docker test đã được platform admin cài và đăng ký runtime **runsc**. Các bước:

1. Kiểm tra runtime có được công bố qua Docker không.
2. Chạy container BusyBox với **--runtime=runsc** và security options giảm đặc quyền.
3. Đọc Docker metadata để xác nhận **runtime selection**.
4. Kiểm tra UID/GID, filesystem read-only và writable tmpfs.
5. Kiểm tra âm: ứng dụng không ghi được đường hệ thống theo quyền đã cấp.
6. So sánh cùng bài test với runtime mặc định, giải thích giới hạn của kết quả.

**Không dùng lab để kiểm tra container escape, kernel exploit, host mounts, network scan hoặc rò secrets.** Lệnh chỉ áp dụng trên host test mà bạn có quyền thao tác Docker và có dung lượng phù hợp. Người dùng Docker socket cần được coi là principal quản trị host với đặc quyền đáng kể.

**Các tên tài nguyên** **gvisor-lab-002** chỉ dành riêng cho bài này; nếu tên đã tồn tại thuộc người khác, không xóa hoặc ghi đè.

### 10.2. Preflight read-only

~~~bash
# Trên host Docker test được quyền quản trị.
docker version
docker info --format '{{json .Runtimes}}'

# Nếu runsc binary nằm trong PATH, chỉ xem version.
runsc --version
~~~

**Kỳ vọng:** Trong **docker info**, danh sách runtimes có tên **runsc** hoặc tên platform đã thông báo. Lệnh **runsc --version** có thể không nằm trong PATH dù daemon đã đăng ký bằng đường tuyệt đối; không chỉ dựa vào lệnh này. Nếu runtime chưa cài/đăng ký hoặc tên khác, **dừng lab và ghi BLOCKED: RUNTIME_NOT_AVAILABLE**, không sửa daemon config production.

### 10.3. Tạo container test dưới gVisor

~~~bash
docker run -d \
  --name gvisor-lab-002 \
  --runtime=runsc \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  busybox:1.36 sh -ec '
    echo "gVisor isolated workload demo"
    id
    sleep 3600
  '
~~~

Các thuộc tính có mục đích:

- **--runtime=runsc** yêu cầu Docker chọn runtime đã đăng ký tên runsc.
- **--network none** ngăn traffic ngoài để bài kiểm UID/FS không tiếp xúc hệ thống khác.
- **--user 10001:10001** tránh root process.
- **--cap-drop ALL** và **no-new-privileges** giảm quyền Linux.
- **--read-only** làm filesystem root không ghi được.
- **--tmpfs /tmp** cấp đường ghi tạm đúng phạm vi, không mount hostPath.
- **busybox:1.36** chỉ là image demo; production cần pin digest/signed image.

Nếu lệnh báo **unknown runtime**, **container creation failed** hoặc sandbox không chạy, đọc lỗi và kiểm platform support; không tự đổi runtime mặc định, mở privileged hoặc mount socket để chữa lỗi.

### 10.4. Kiểm chứng Docker đã chọn runsc

~~~bash
docker inspect gvisor-lab-002 \
  --format 'Configured runtime={{.HostConfig.Runtime}}'

docker inspect gvisor-lab-002 \
  --format 'Running={{.State.Running}} Status={{.State.Status}}'

docker logs gvisor-lab-002
~~~

**Kỳ vọng:** **Configured runtime=runsc**, **Running=true** và log xuất hiện UID/GID 10001. Lưu ý: **Docker HostConfig.Runtime** cho biết runtime được yêu cầu/chọn ở Docker, không phải một báo cáo độc lập kiểm mọi thành phần của Sentry/Gofer. Để xác minh sâu ở node, dùng telemetry/log/version của gVisor và container runtime do platform quản lý.

### 10.5. Positive test: quyền ghi đúng nơi

~~~bash
docker exec gvisor-lab-002 sh -ec '
  test "$(id -u)" = "10001"
  test "$(id -g)" = "10001"

  printf "hello sandbox\n" > /tmp/marker
  test "$(cat /tmp/marker)" = "hello sandbox"

  echo "PASS: non-root UID/GID and approved tmpfs"
'
~~~

**Kỳ vọng:** Test PASS. Điều này chứng minh process UID/GID và quyền tmpfs trong container đã được cấp hợp lý; **nó không tự chứng minh không thể escape sandbox**.

### 10.6. Negative test: không ghi được vào root filesystem

~~~bash
docker exec gvisor-lab-002 sh -ec '
  if touch /etc/should-not-be-writable 2>/dev/null; then
    echo "FAIL: unexpected write to protected rootfs"
    exit 1
  else
    echo "PASS: rootfs write denied as configured"
  fi
'
~~~

**Kỳ vọng:** PASS vì hành động **touch** bị từ chối. Kết quả này chủ yếu kiểm **read-only rootfs và non-root permissions**, không phải tính đúng của syscall mediation. Cùng phép thử trên runc với cấu hình tương đương cũng có thể PASS; đừng dùng nó để tuyên bố gVisor có mức an toàn được đo bằng exploit resistance.

### 10.7. So sánh runtime mặc định có kiểm soát

~~~bash
docker run --rm \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  busybox:1.36 sh -ec '
    id
    printf "baseline\n" > /tmp/marker
    test "$(cat /tmp/marker)" = "baseline"
    echo "PASS: baseline workload functionality"
  '
~~~

Nếu host Docker mặc định dùng runc thì đây là đối chứng runc; **kiểm tra runtime mặc định thực tế**, không tự suy luận. Mục đích là so sánh **tính tương thích thao tác cơ bản**, không phải benchmark bảo mật. Hai kết quả PASS không chứng minh hai runtime giống nhau về attack surface.

### 10.8. Cleanup đúng tài nguyên lab

~~~bash
docker rm -f gvisor-lab-002
~~~

Chỉ xóa container do lab tạo. Không dùng **docker system prune**, **docker volume prune**, không sửa runtime registration, không xóa container của người khác. Nếu Pod/container test không chạy, ghi lại thông báo lỗi (loại bỏ token/đường dẫn nhạy cảm) làm bằng chứng tương thích.

## 11. Lab B — Kubernetes RuntimeClass: Pod sandbox và Pod đối chứng

### 11.1. Điều kiện tiên quyết

Lab Kubernetes chỉ nên thực hiện nếu:

- Cluster test/staging đã có **runsc** được cấu hình trên node thông qua CRI.
- Platform team đã tạo RuntimeClass (ví dụ tên **runsc**) và xác nhận node pool nào hỗ trợ.
- Người học được quyền tạo namespace/Pod và **kubectl exec/logs** trên namespace lab; **không có quyền sửa runtime handler cluster** là bình thường.
- CNI/DNS và image registry test hoạt động; **busybox:1.36** được duyệt hoặc có sẵn.
- Các chính sách Pod Security Admission, node labels và runtime selection được platform team thông báo.
- Namespace tên **gvisor-isolation-lab-002** chưa tồn tại hoặc thuộc riêng người học. Nếu tên trùng tài nguyên khác, chọn tên mới và thay tất cả manifest/lệnh nhất quán.

**Nếu một trong các điều kiện bắt buộc không đạt, dừng ở preflight và báo BLOCKED thay vì tự cài runsc trên production node.**

### 11.2. Preflight không sửa cluster

~~~bash
# Quyền xem RuntimeClass là cluster-scoped; nếu Forbidden, hỏi platform admin.
kubectl get runtimeclass
kubectl get runtimeclass runsc -o yaml

# Nếu platform đã xác nhận node pool, chỉ xem node labels/status được phép.
kubectl get nodes --show-labels

# Xem quyền hiện tại với namespace test (nếu đã tồn tại).
kubectl auth can-i create pods --namespace=gvisor-isolation-lab-002
~~~

**Giá trị handler và RuntimeClass name phải đúng theo cluster thật.** Nếu RuntimeClass có tên khác, sửa **runtimeClassName** trong manifest bên dưới. Nếu RuntimeClass không tồn tại, không mặc định tự tạo vì nó chỉ có ý nghĩa khi CRI của node đã hỗ trợ.

Khi platform cấp lệnh quan sát thích hợp, ghi nhận node handler, phiên bản runsc, backend và RuntimeClass scheduling. Không dùng một kết quả **kubectl get runtimeclass** để khẳng định mọi node hỗ trợ gVisor.

### 11.3. Namespace test với Pod Security Restricted

Lưu manifest vào **namespace-gvisor-lab-002.yaml** trong thư mục lab riêng, không ghi vào repository bài học:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gvisor-isolation-lab-002
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

~~~bash
# Chỉ dùng khi namespace chưa tồn tại và bạn được phép tạo namespace.
kubectl apply -f namespace-gvisor-lab-002.yaml

kubectl get namespace gvisor-isolation-lab-002 --show-labels
~~~

**Cảnh báo:** Không áp manifest lên namespace có tài nguyên của người khác để thay đổi labels Pod Security. Có cluster managed đã có policy tương đương hoặc policy mạnh hơn; khi đó dùng điều kiện môi trường do platform phê duyệt, không tắt policy.

### 11.4. Pod gVisor với baseline bảo mật

Lưu thành **pod-gvisor-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-app
  namespace: gvisor-isolation-lab-002
  labels:
    app: sandbox-demo
spec:
  runtimeClassName: runsc
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "Sandbox pod started"
          id
          sleep 3600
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
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
~~~

**Lưu ý về memory limits:** gVisor có thể có sandbox overhead so với workload native. Con số trong manifest chỉ phục vụ demo nhẹ; nếu process/Sentry tạo sandbox bị OOM hoặc thiếu tài nguyên, đừng nới limit bừa bãi. Platform cần đo và cấu hình request/limit và RuntimeClass overhead đúng workload thật.

### 11.5. Pod đối chứng runtime mặc định

Lưu thành **pod-default-002.yaml**, với **không có runtimeClassName**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: default-app
  namespace: gvisor-isolation-lab-002
  labels:
    app: default-demo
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
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "Default runtime pod started"
          id
          sleep 3600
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
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
~~~

Đối chứng **không tự bảo đảm dùng runc** vì runtime mặc định của node có thể là một loại sandbox khác hoặc có cấu hình riêng. Khi so sánh, platform team phải xác nhận handler thực từ CRI; không suy đoán dựa vào việc thiếu runtimeClassName.

### 11.6. Kiểm tra manifest trước khi tạo Pod

~~~bash
kubectl apply --dry-run=client -f pod-gvisor-002.yaml
kubectl apply --dry-run=client -f pod-default-002.yaml

# Khi cluster hỗ trợ server-side dry-run và namespace đã tồn tại:
kubectl apply --dry-run=server -f pod-gvisor-002.yaml
kubectl apply --dry-run=server -f pod-default-002.yaml
~~~

**Diễn giải:** Dry-run client chỉ kiểm tra khả năng parse/định dạng theo client. Dry-run server có thể kiểm admission/validation tại API server; **không tạo sandbox**, không kiểm node runsc đã sẵn sàng và không tự chứng minh syscall được Sentry xử lý. Nếu server dry-run PASS mà Pod sau đó stuck Pending/ContainerCreating, đó là lỗi ở scheduling/kubelet/CRI/runtime cần điều tra riêng.

### 11.7. Tạo Pod và xem trạng thái

~~~bash
kubectl apply -f pod-gvisor-002.yaml
kubectl apply -f pod-default-002.yaml

kubectl -n gvisor-isolation-lab-002 get pods -o wide

kubectl -n gvisor-isolation-lab-002 wait \
  --for=condition=Ready pod/sandbox-app --timeout=120s

kubectl -n gvisor-isolation-lab-002 wait \
  --for=condition=Ready pod/default-app --timeout=120s
~~~

**Kỳ vọng:** Cả hai Pod Ready khi cluster/handler/limits tương thích. **Nếu sandbox-app không Ready, không ép workload chạy mặc định** nếu mục tiêu bảo mật bắt buộc gVisor. Xem **describe**, Events, runtime handler availability và version compatibility. Với production, workload yêu cầu sandbox phải **fail closed** khi runtime không khả dụng.

### 11.8. Positive test: chức năng cơ bản và writable scratch

~~~bash
kubectl -n gvisor-isolation-lab-002 logs pod/sandbox-app
kubectl -n gvisor-isolation-lab-002 logs pod/default-app

kubectl -n gvisor-isolation-lab-002 exec sandbox-app -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    printf "safe scratch\n" > /scratch/marker
    test "$(cat /scratch/marker)" = "safe scratch"
    echo "PASS: sandbox app identity and scratch"
  '

kubectl -n gvisor-isolation-lab-002 exec default-app -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    printf "safe scratch\n" > /scratch/marker
    test "$(cat /scratch/marker)" = "safe scratch"
    echo "PASS: default app identity and scratch"
  '
~~~

Đây là **functional compatibility tests**, không phải exploit resistance tests. Hai Pod PASS cho biết applet BusyBox, process identity và emptyDir hoạt động trong cả hai môi trường.

### 11.9. Negative test: không thể ghi root filesystem

~~~bash
kubectl -n gvisor-isolation-lab-002 exec sandbox-app -- \
  sh -ec '
    if touch /etc/forbidden-002 2>/dev/null; then
      echo "FAIL: root filesystem unexpectedly writable"
      exit 1
    fi
    echo "PASS: write to root filesystem denied"
  '
~~~

**Kỳ vọng:** PASS ở nghĩa hành vi ghi bị chặn bởi read-only rootfs và file permissions. Không thử các đường host như **/var/lib/kubelet**, runtime socket hay device nodes. Không sửa Pod thành privileged để kiểm điều gì xảy ra.

### 11.10. Negative test admission: Pod privileged bị Restricted từ chối

Một phần quan trọng của defense-in-depth là **gVisor không làm privileged container trở nên mặc nhiên hợp lệ**. Chỉ thử **server-side dry-run**, không tạo Pod privileged.

Lưu thành **pod-privileged-deny-002.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: gvisor-isolation-lab-002
spec:
  runtimeClassName: runsc
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl apply --dry-run=server -f pod-privileged-deny-002.yaml
~~~

**Kỳ vọng trên namespace có Pod Security Admission Restricted hoạt động:** Server từ chối yêu cầu do **privileged: true** (có thể kèm các vi phạm khác tùy bản phân phối). Nếu request được nhận, đó là vấn đề **admission/PSS enforcement hoặc scope**, không phải chứng minh gVisor cho phép privileged an toàn. Không áp manifest này thật.

**Giới hạn:** Negative test này chứng minh admission từ chối cấu hình không đạt Pod Security, **không** tự đo được sức mạnh của lớp Sentry syscall mediation.

### 11.11. Xác minh RuntimeClass trong PodSpec và xác minh ở node là hai bước

~~~bash
kubectl -n gvisor-isolation-lab-002 get pod sandbox-app \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}'

kubectl -n gvisor-isolation-lab-002 get pod sandbox-app \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl -n gvisor-isolation-lab-002 describe pod sandbox-app

kubectl -n gvisor-isolation-lab-002 get pod sandbox-app \
  -o jsonpath='{.status.containerStatuses[0].containerID}{"\n"}'
~~~

Kết quả **spec.runtimeClassName=runsc** là **bằng chứng ý định cấu hình**. Để kết luận sandbox thật sự được tạo bởi runsc, platform team cần kiểm:

- Container runtime/CRI handler config trên **node được scheduler chọn**.
- Runtime/sandbox metadata và logs phía CRI/containerd/kubelet có liên kết tới Pod UID.
- Logs/version và health của runsc/gVisor khi có khả năng quan sát.
- Pod statuses, imageID/digest và thay đổi runtime nếu node được nâng cấp.

Lệnh chi tiết trên node phụ thuộc CRI/distribution; platform có thể dùng **crictl pods**, **crictl inspectp** với sandbox ID hợp lệ và hệ thống logging của runtime. **Không coi nội dung một trường containerID hay tên RuntimeClass tự đủ chứng minh host process đang chạy trong gVisor.** Không truy cập socket CRI từ Pod ứng dụng hoặc in credential node vào báo cáo.

### 11.12. Ghi nhận kết quả và cleanup

| Kiểm tra | Kỳ vọng khi môi trường đủ điều kiện | Cần lưu |
| --- | --- | --- |
| RuntimeClass tồn tại, handler đúng | PASS | RuntimeClass YAML và node CRI config đã xác minh |
| Pod sandbox được schedule đúng node | PASS | Pod nodeName/Events |
| Pod sandbox chạy Ready | PASS | Conditions và logs |
| Process UID/GID | 10001/10001 | Kết quả **id** |
| Scratch volume write | PASS | Nội dung marker mẫu |
| Root filesystem write | FAIL với hành động ghi | Negative test output |
| Privileged server-side dry-run | DENY bởi PSS Restricted | Admission reason |
| Node CRI xác nhận handler | PASS | Ghi nhận từ platform audit |
| App vẫn dùng đúng image digest/policy | PASS khi có evidence | ImageID/signature/provenance gate |

~~~bash
# Chỉ khi cả namespace do bạn tạo và không có tài nguyên người khác.
kubectl -n gvisor-isolation-lab-002 get pod,configmap,networkpolicy

kubectl delete namespace gvisor-isolation-lab-002
~~~

Cleanup không xóa RuntimeClass hoặc sửa node config vì chúng thuộc platform. Không thay Pod sang runtime mặc định chỉ để làm demo “PASS”; nếu không có gVisor, kết quả là **BLOCKED: RUNTIME_NOT_AVAILABLE**.

## 12. Đo tương thích và hiệu năng có kiểm soát

### 12.1. Chỉ test “Pod Ready” là chưa đủ

Một ứng dụng có thể khởi động thành công trong Sentry nhưng lỗi sau vài giờ vì:

- Syscall hiếm chỉ được gọi khi xử lý dạng dữ liệu đặc biệt.
- Filesystem lock/rename/fsync hoặc large file operations khác hành vi.
- Sidecar cần kernel feature, ptrace, /proc hay network hooks không có.
- Network stack khác về latency khi nhiều TCP connections.
- Process tăng memory/CPU do sandbox overhead, làm vượt quota.
- Logger/tracer không nhìn thấy syscall nội bộ nên mất tín hiệu phát hiện.
- Persistent volume hoặc CSI backend chưa được thử đủ với workload.

Phải dùng **workload test representative**, không chỉ test BusyBox/sleep.

### 12.2. Bộ thử nghiệm compatibility

| Nhóm | Positive test | Negative/failure test |
| --- | --- | --- |
| Startup | Pod Ready và app health endpoint PASS | Missing runtime handler phải fail closed |
| Filesystem | Read-only image, ghi đúng PVC/emptyDir, rename/fsync theo nhu cầu | Ghi outside allowed path bị từ chối |
| Network | DNS, TCP/UDP, TLS, Service, ingress/egress cần thiết | Kết nối ngoài NetworkPolicy bị từ chối |
| Process | Thread/fork/signals và shutdown graceful hoạt động | Unsupported syscall được phát hiện và phân loại |
| Sidecar | Mesh/logging/proxy hoạt động đúng | Không cấp NET_ADMIN/privileged để che incompatibility |
| Secrets | Chỉ mount secret cần, rotate đúng | Pod khác/SA khác không đọc Secret |
| Resource | CPU/memory/latency ổn trong SLO | OOM/timeout, pressure và retry được giám sát |
| Observability | Traces/logs/flow metrics đủ điều tra | Có phương án khi host eBPF không thấy Sentry syscalls |
| Security | RuntimeClass/admission/Pod Security enforce | RuntimeClass bị bỏ trống/sai phải DENY theo policy |

**Không chủ động gây OOM/DoS trên node chung** để làm negative test. Dùng giới hạn tải và quota được phê duyệt trong staging hoặc công cụ mô phỏng có kiểm soát.

### 12.3. So sánh công bằng với runtime mặc định

Giữ cố định:

1. **Cùng image digest**, không chỉ cùng tag.
2. Cùng PodSpec ngoại trừ RuntimeClass và phần bắt buộc để tương thích.
3. Cùng node class, CPU/memory/storage/network conditions ở mức có thể.
4. Cùng dataset, concurrency, warm-up, request pattern và thời điểm đo.
5. Cùng resource requests/limits; theo dõi overhead được RuntimeClass khai báo.
6. Đo ít nhất startup time, latency p50/p95/p99, throughput, CPU, RSS/memory, storage IOPS và failure rate.
7. So sánh những feature không được hỗ trợ bằng chứng cứ runtime/log, không quy mọi khác biệt về bảo mật.

**Không có một hệ số overhead gVisor chung đúng cho mọi workload.** Workload compute-heavy, syscall-heavy và filesystem-heavy có thể có kết quả rất khác nhau.

### 12.4. Chọn runtime theo profile, không theo cảm tính

- **Ưu tiên sandbox:** Jobs đa tenant, code không đáng tin, plugin execution, workloads tương thích và có attack surface lớn.
- **Cân nhắc sandbox:** API web không yêu cầu kernel features đặc thù, jobs batch I/O vừa phải, worker xử lý dữ liệu nhạy cảm.
- **Cần benchmark/ngoại lệ:** Database fsync-heavy, HPC, GPU, eBPF/host agents, low-latency packet processing, FUSE/driver đặc thù.
- **Không sử dụng một cách mù quáng:** Control-plane/CSI/CNI/system DaemonSets cần khả năng kernel host hoặc device mà gVisor chưa hỗ trợ.

Nếu cần runtime khác, đó phải là **quyết định trust/compatibility được phê duyệt**, không phải cho app tự bỏ RuntimeClass để vượt policy.

## 13. Observability: giới hạn của host eBPF và cách bổ sung

### 13.1. Vì sao host syscall trace không giống native container?

Host eBPF/syscall tracer thường quan sát syscalls diễn ra trong kernel host. Với gVisor, nhiều syscall Linux logic của ứng dụng được xử lý trong **Sentry user-space**, nên host tracer có thể thấy các syscalls do Sentry/Gofer thực hiện chứ **không** thấy đầy đủ từng syscall logic của ứng dụng như container dùng runc.

Điều này không có nghĩa Sentry “ẩn toàn bộ” khỏi quan sát. Những nguồn dữ liệu khác vẫn có thể gồm:

- Kubernetes API audit, Pod metadata, admission decisions.
- Application logs, structured traces/OpenTelemetry.
- NetworkPolicy/CNI flow logs và DNS logs theo packet path.
- runsc/Sentry/Gofer logs/metrics/tracing do platform hỗ trợ.
- Kubelet/containerd/CRI lifecycle và node audit.
- Host monitoring về Sentry/Gofer/CPU/memory và các syscall host thật.

**Kiểm tra khả năng observability của chính phiên bản gVisor**; không mặc định công cụ Falco/eBPF hoặc các detector syscall viết cho runc sẽ báo đúng từng hành vi bên trong Sentry.

### 13.2. Cảnh báo nên thiết kế

| Tín hiệu | Rủi ro | Hành động |
| --- | --- | --- |
| Pod yêu cầu sandbox nhưng thiếu runtimeClassName | Bypass policy | Admission DENY, kiểm change record |
| RuntimeClass bị sửa/xóa hoặc handler trên node đổi | Runtime selection drift | Review cluster RBAC/config và rollout |
| gVisor Sentry/Gofer crash hoặc restart bất thường | Availability/possible exploit attempt | Giữ logs, đối chiếu workload/image/node |
| Unsupported syscall tăng sau release | Compatibility regression | So image/driver/runsc versions, test staging |
| Node thiếu handler làm Pod Pending/ContainerCreating | Scheduling/runtime mismatch | Kiểm node pool và RuntimeClass scheduling |
| Unexpected egress từ sandbox worker | Exfiltration/lateral movement | CNI/DNS logs, cô lập Pod, rà secrets |
| Privileged/hostPath/hostNetwork mới xuất hiện | Mất defense-in-depth | Admission/audit, thu hồi ngoại lệ |
| Container image digest không khớp release | Supply-chain/runtime drift | Image verification, admission, IR |
| CPU/memory overhead tăng mạnh | Resource exhaustion | Scale/limit tuning theo benchmark, kiểm leak |
| Host kernel/CRI/gVisor CVE nghiêm trọng | Sandbox escape exposure | Patch cadence, isolate node pool |

Một cảnh báo hữu ích cần metadata: **Pod UID, namespace, node, runtimeClassName, image digest, CRI handler, gVisor version, timestamp và policy version**. Không log private keys, token hoặc toàn bộ Secret.

### 13.3. Đối chiếu giữa ba tầng

~~~text
Layer A — Kubernetes API:
  PodSpec, RuntimeClass, ServiceAccount, Pod Security, NetworkPolicy

Layer B — Node/CRI/gVisor:
  Handler, runsc/Sentry health, sandbox ID, host mounts, logs, resource usage

Layer C — Application:
  Functional checks, DNS/TLS, filesystem behavior, app logs, performance

Conclusion:
  PASS chỉ khi yêu cầu bảo mật + functional compatibility + runtime evidence đều đạt.
~~~

Nếu chỉ lớp A PASS mà node không tạo được sandbox, không coi ứng dụng đã được bảo vệ. Nếu lớp B PASS nhưng Pod có cloud IAM rộng và hostPath nhạy cảm, vẫn phải xử lý các rủi ro đó.

## 14. Vận hành production và chính sách admission

### 14.1. Thiết kế node pool và RuntimeClass có chủ sở hữu

Quy trình vận hành tham khảo:

1. Platform team chọn bản gVisor/runsc được hỗ trợ và xác minh artifact.
2. Cài trên node pool staging bằng image/config management, không sửa thủ công từng node.
3. Đăng ký handler CRI, kiểm RuntimeClass và scheduling.
4. Áp node labels/tolerations được quản trị, tránh workload không tương thích bị schedule vào pool.
5. Thiết lập Pod Security Restricted hoặc policy tương đương cho tenant workloads.
6. Áp admission bắt buộc sandbox cho namespaces/trust classes thuộc phạm vi.
7. Chặn đường bypass bằng RBAC trên PodSpec, namespace labels và RuntimeClass/admission config.
8. Kiểm positive/negative tests trước rollout thực.
9. Canary theo node pool/workload, quan sát errors/latency, lập rollback.
10. Định kỳ cập nhật runtime, containerd, kernel và trust roots, kiểm security advisories.

### 14.2. Admission policy minh họa theo nguyên tắc

~~~yaml
# PSEUDOCODE, KHÔNG PHẢI Kubernetes ValidatingAdmissionPolicy hoàn chỉnh.
policy:
  scope:
    namespaces:
      - untrusted-jobs
      - customer-code
  podRequirements:
    runtimeClassName: runsc
    allowPrivileged: false
    allowHostNetwork: false
    allowHostPID: false
    allowHostIPC: false
    denyHostPath: true
    requireRunAsNonRoot: true
    requireSeccomp: RuntimeDefault
    dropCapabilities: [ALL]
    requireServiceAccountLeastPrivilege: true
  images:
    requireDigestPin: true
    requireTrustedSignatureAndProvenance: true
  failure:
    missingRuntimeClass: DENY
    invalidPolicy: DENY
  exception:
    requireOwner: true
    requireTicket: true
    requireExpiry: true
    scopeByWorkload: true
~~~

Đây **chỉ là đặc tả thiết kế**. Các field như **requireServiceAccountLeastPrivilege** và **requireTrustedSignatureAndProvenance** không phải thuộc tính built-in của một policy Kubernetes đơn lẻ. Thực thi bằng Pod Security Admission, ValidatingAdmissionPolicy, Kyverno/Gatekeeper/Sigstore policy controller hoặc giải pháp nền tảng phù hợp, kiểm tất cả resource paths và test enforcement.

### 14.3. Phòng trường hợp bỏ chọn sandbox

Nếu một tenant có quyền tạo Pod ở namespace **untrusted-jobs**, họ có thể thử:

- Bỏ **runtimeClassName**.
- Đặt RuntimeClass khác, mặc dù Pod label vẫn là **sandboxed=true**.
- Tạo Deployment/Job để controller tạo Pod mà policy bỏ sót.
- Thay namespace label để thoát policy.
- Chạy container privileged hoặc mount runtime socket nếu admission không chặn.
- Dùng ServiceAccount/token có quyền gọi API server/Cloud IAM rộng.

Chính sách phải dựa trên **identity và scope được bảo vệ**, bao phủ Pod create/updates và controller paths, không tin annotation do attacker tự đặt. **Runsc không thay quyền admin/CI security**.

### 14.4. Quản lý ngoại lệ

Ngoại lệ cho workload không tương thích cần:

- ID, owner, lý do có bằng chứng (syscall/device/performance).
- Namespace/workload/image digest cụ thể.
- Runtime thay thế và node pool được phép.
- Quyền bù: Pod Security, RBAC, network policy, signed image, host hardening.
- Ngày hết hạn và review định kỳ.
- Metrics/audit và rollback/incident plan.

**Không** chuyển toàn cluster về runtime mặc định vì một DaemonSet không tương thích. Bảo vệ tenant workloads bằng policy riêng và cô lập những thành phần cần quyền host cao.

## 15. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra an toàn |
| --- | --- | --- |
| Docker báo **unknown runtime runsc** | runsc chưa đăng ký trong Docker daemon | Xem **docker info** và cấu hình được platform quản trị |
| Docker tạo container fail dù có runsc | Phiên bản runtime/host kernel/flags hoặc image không tương thích | Runtime logs, supported platforms, image config |
| Pod Pending với runtimeClassName runsc | Không có node phù hợp theo scheduling/taints | Describe Pod, RuntimeClass scheduling, node pool |
| Pod ContainerCreating bị lỗi sandbox | CRI handler thiếu hoặc gVisor startup lỗi | Kubelet/CRI logs trên node được phép quản trị |
| Pod được tạo nhưng không chạy | API admission PASS không bảo đảm runtime available | Events và actual handler config |
| App trả ENOSYS/EPERM | Syscall không hỗ trợ hoặc policy Linux/Pod chặn | Phân biệt compatibility với permission, kiểm release notes |
| PVC/emptyDir bị Permission denied | fsGroup/UID/GID/Gofer/CSI/path mode khác | id, stat, volume backend, driver support |
| App ghi /tmp thất bại | readOnlyRootFilesystem true nhưng không có writable mount | Khai báo emptyDir/tmpfs đúng chỗ; không bật root |
| Network request timeout | Netstack/CNI/NetworkPolicy/DNS/Service NAT | Test DNS và Pod IP, CNI flows, network policy |
| UDP/TCP hoặc proxy behavior khác | gVisor networking khác path native | Kiểm backend và compatibility dưới tải |
| Agent eBPF không thấy syscall app | Syscalls đã được xử lý trong Sentry | Bổ sung runtime/application logs/traces |
| Mức memory cao hơn | Sentry/Gofer sandbox overhead, baseline thiếu | RuntimeClass overhead, requests/limits, benchmark |
| Pod không dùng runtime mong muốn | runtimeClassName thiếu, sai policy hoặc handler | Đối chiếu PodSpec và CRI runtime metadata |
| Privileged Pod bị PSA từ chối | Admission bảo vệ đúng | Không tắt PSA; sửa nhu cầu hoặc ngoại lệ có review |
| Init/sidecar có syscall/device khác | Workload multi-container chưa thử đầy đủ | Test từng container, volume/network interactions |
| Docker runsc hoạt động, K8s không | Containerd/CRI RuntimeClass handler thiếu | Phân biệt Docker daemon với K8s node runtime |

### 15.1. Quy trình troubleshooting chuẩn

1. **Scope:** Xác định Pod/namespace/node, image digest và RuntimeClass đã yêu cầu.
2. **API:** Đọc **kubectl describe/get** để phân biệt admission reject, scheduling Pending và runtime failure.
3. **Node:** Kiểm handler CRI/runsc, platform backend và logs theo node thực đã được chọn.
4. **Ứng dụng:** Thu exit code, application logs, syscall/FS/network operation bị lỗi.
5. **Permissions:** Rà UID/GID, fsGroup, mounts, caps, seccomp, PSA, RBAC và secret projection.
6. **Compatibility:** Kiểm runtime version/backend, release notes, feature support cho thiết bị/syscall.
7. **Performance:** So baseline native và sandbox với image digest/dataset tương đồng.
8. **Remediation:** Cập nhật runtime/libraries/cấu hình trong staging; không bật privileged hoặc tắt sandbox như phản xạ.
9. **Validation:** Chạy lại functional + negative tests, xác minh handler thật, quan sát và rollback plan.
10. **Hậu kiểm:** Bổ sung CI tests và compatibility matrix cho workload.

### 15.2. Lệnh quan sát thường dùng

~~~bash
# Chỉ trong namespace Pod đã được phép quan sát.
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o wide
kubectl -n YOUR_NAMESPACE describe pod YOUR_POD
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o yaml

# Chỉ khi được phép và container đã chạy:
kubectl -n YOUR_NAMESPACE logs pod/YOUR_POD
kubectl -n YOUR_NAMESPACE exec YOUR_POD -- id

# Cluster-scoped read, cần quyền platform phù hợp:
kubectl get runtimeclass
~~~

Thay **YOUR_NAMESPACE/YOUR_POD** bằng tài nguyên được phép kiểm tra. Không lấy private key hoặc bearer token từ **/var/lib/kubelet** làm log debug. Nếu image distroless không có shell/id, dùng test harness được phê duyệt hoặc metadata/telemetry thay vì cấp đặc quyền cho container.

## 16. Runbook khi nghi sự cố sandbox hoặc node bị xâm nhập

**Tình huống:** Một worker chạy mã do khách hàng gửi trong gVisor đột nhiên có lỗi Sentry, tăng kết nối tới endpoint bất thường hoặc xuất hiện hoạt động host không phù hợp baseline.

### 16.1. Tiếp nhận và phân loại

1. Ghi **thời điểm, Pod UID, namespace, node, sandbox ID, runtime handler, runsc version/backend, image digest và ServiceAccount**.
2. Phân biệt lỗi availability/compatibility với dấu hiệu security: Sentry crash không mặc nhiên chứng minh sandbox escape, nhưng cần điều tra.
3. Thu Kubernetes audit, runtime logs, CNI flow/DNS, ứng dụng và host telemetry theo quy trình bằng chứng. Không thu thập nội dung Secret/private key vào báo cáo công khai.
4. Xác định host bị ảnh hưởng có chạy workload tenant khác hay thành phần hệ thống nhạy cảm không.
5. Đối chiếu thay đổi phiên bản gVisor/containerd/kernel, Pod manifests, admission, image signature và node config gần thời điểm sự cố.

### 16.2. Khoanh vùng và cắt đường tấn công

- Cô lập network của workload nghi ngờ, tạm dừng job scheduling/retry nếu có thể.
- Nếu nghi node compromise, phối hợp platform/IR để cordon/drain hoặc cô lập node theo runbook, giữ chứng cứ trước khi reprovision.
- Kiểm ServiceAccount tokens, Secret mounts, cloud IAM, hostPath và runtime socket có khả năng bị lộ.
- Không tự xóa toàn bộ Pod/node log ngay khi có cảnh báo; cân đối bảo toàn chứng cứ và ngăn tiếp tục tấn công.
- Nếu phát hiện runtime escape, đánh giá mọi workload trên node, node credentials và hệ thống downstream có thể bị tác động.

### 16.3. Khôi phục và xác minh

1. Vá nguyên nhân (phiên bản runsc/CRI/kernel, image, PodSpec, admission rule).
2. Rebuild/rollout workload từ image digest được xác minh provenance/signature.
3. Với node bị nghi root compromise, reprovision node bằng image đáng tin thay vì tái sử dụng nguyên trạng.
4. Rotate/revoke credentials và Secrets có khả năng lộ theo kết quả điều tra.
5. Xác minh lại RuntimeClass enforcement, node handler, Pod Security, RBAC, NetworkPolicy và runtime logs.
6. Thực hiện canary với positive/negative tests và quan sát SLO.
7. Bổ sung incident detection, capability/compatibility regression tests và owner.

**Không chỉ đổi RuntimeClass từ runsc sang runc rồi coi sự cố được xử lý.** Nếu tác nhân tấn công đang khai thác mã trong worker, việc bỏ lớp sandbox có thể làm rủi ro tăng; phải cô lập và sửa nguồn tấn công.

### 16.4. Runbook khi gVisor unavailable

Khi node gVisor lỗi hoặc thiếu handler, workload thuộc nhóm **bắt buộc sandbox** phải được xử lý:

- **Không fail-open** sang runtime mặc định trên node production.
- Cảnh báo platform và ngừng scheduling vào node pool lỗi.
- Kiểm version/config/health, áp rollback/canary trên node.
- Chỉ chuyển sang runtime khác nếu có exception đủ điều kiện, node cô lập, owner và expiry.
- Kiểm lại Node readiness, Pod availability, request handling và audit runtime selection.

## 17. Checklist đánh giá gVisor trước khi production

### Kiến trúc và threat model

- [ ] Đã xác định adversary và lý do cần sandbox thay vì chỉ seccomp/Pod Security.
- [ ] Hiểu runc chia sẻ kernel host; gVisor dùng Sentry trung gian syscalls; Kata/VM có guest isolation khác.
- [ ] Xác định dữ liệu host/Pod/Secret/network còn có thể tiếp cận dù dùng gVisor.
- [ ] Không tuyên bố gVisor ngăn 100% container escapes hoặc biến workloads privileged thành an toàn.
- [ ] Xem xét rủi ro multi-tenant, node pool, blast radius và khả năng kết hợp lớp bảo vệ khác.

### Runtime và Kubernetes

- [ ] runsc được cài từ nguồn được duyệt, pin version và có patch cadence.
- [ ] Docker/CRI handler đã được đăng ký, xác minh bằng telemetry node thực.
- [ ] RuntimeClass name/handler/scheduling đúng với node pool có gVisor.
- [ ] Admission bắt buộc RuntimeClass cho workload trong phạm vi yêu cầu; không cho bypass bằng label.
- [ ] Pod Security Restricted hoặc tương đương đã enforce, tránh privileged/hostPath/host namespaces.
- [ ] Chặn quyền chỉnh RuntimeClass, admission/webhook và node labels trái phép.
- [ ] Controller/Job/CronJob, init/sidecar/ephemeral paths đều được review.
- [ ] Runtime unavailability không chuyển sang runtime kém cách ly ngoài policy.

### Tương thích và hiệu năng

- [ ] Đã thử syscall, filesystem, PVC/CSI, DNS/TCP/UDP, TLS, shutdown và workload paths.
- [ ] Có compatibility matrix theo app/image digest, gVisor version, backend và node.
- [ ] Feature không hỗ trợ (GPU, eBPF, ptrace, host integration) được phân loại có bằng chứng.
- [ ] Requests/limits và RuntimeClass overhead được tính theo test; không dùng số chung.
- [ ] Đo startup latency, memory/CPU overhead, p95/p99, throughput và failure rate.
- [ ] Có node pool canary, SLO, rollback và quy trình nâng cấp runtime.

### Identity và bảo mật nhiều tầng

- [ ] Image đã scan, có SBOM, signature/provenance và pin digest.
- [ ] ServiceAccount/RBAC tối thiểu, không mount token nếu app không cần API.
- [ ] Secret/PVC mount tối thiểu, read-only khi có thể, fsGroup/ACL phù hợp.
- [ ] CNI NetworkPolicy default-deny có kiểm chứng; node/cloud metadata được bảo vệ.
- [ ] Host kernel/containerd/kubelet được cập nhật và chỉ platform được điều khiển runtime socket.
- [ ] App authentication/TLS/egress kiểm soát độc lập, không ỷ lại vào sandbox.

### Bằng chứng kiểm chứng và ứng phó

- [ ] Docker hoặc Kubernetes test xác minh runtime selection và node CRI handler thật.
- [ ] Positive tests process/FS/network/app functionality PASS.
- [ ] Negative tests rootfs write denied, privileged Pod bị PSA từ chối hoặc điều kiện khác có chứng cứ.
- [ ] Không sử dụng exploit, host mount nhạy cảm hoặc privileged trong lab để thử “độ cứng” sandbox.
- [ ] Quan sát gVisor Sentry/Gofer, ứng dụng, Kubernetes audit và CNI flows được cấu hình.
- [ ] Đã kiểm host eBPF limitations và có nguồn telemetry bổ sung.
- [ ] Có runbook runtime outage, compatibility failure, node compromise và credential rotation.
- [ ] Nếu không chứng minh được handler thực/negative test, báo **UNKNOWN/BLOCKED**, không tự đánh dấu PASS.

## 18. Bài tập tình huống: nền tảng chạy code khách hàng

**Bối cảnh:** Một công ty cung cấp dịch vụ chạy Python jobs do khách hàng tải lên. Hiện mỗi job tạo Pod bằng RuntimeClass mặc định, một số job được cấp ServiceAccount có quyền đọc ConfigMap, tất cả nằm chung node pool với monitoring DaemonSet quyền cao. Sau một sự cố, team đề xuất triển khai gVisor. Nhưng một số job dùng eBPF/ptrace và một số cần GPU. CI đang dùng image tag mutable, NetworkPolicy chưa có default-deny, và platform không thể biết Pod nào thực sự dùng runsc trên node.

### Nhiệm vụ

1. Vẽ sơ đồ ranh giới giữa mã khách hàng, Sentry, Gofer, host kernel, CRI và node.
2. So sánh gVisor, runc và một VM-based sandbox theo yêu cầu cô lập và compatibility.
3. Lập danh sách asset cần bảo vệ: node credentials, cloud IAM, ServiceAccount token, data volumes và registry.
4. Thiết kế RuntimeClass và trusted node pool; giải thích vì sao PodSpec **runtimeClassName=runsc** chưa đủ làm bằng chứng runtime.
5. Đề xuất admission bắt buộc RuntimeClass cho namespace chạy customer code và ngăn bypass.
6. Thiết kế cách xử lý jobs cần GPU/eBPF/ptrace bằng phân loại và exception có owner/expiry.
7. Bổ sung Pod Security, runAsNonRoot, capability drop, readOnly rootfs và Secret mount policy.
8. Thiết kế default-deny egress, DNS allowlist, workload identity và cloud metadata protection.
9. Yêu cầu CI pin digest, verify signature/provenance và tách release signer khỏi untrusted PR jobs.
10. Lập suite positive tests chức năng và negative tests cho quyền filesystem/PSA/NetworkPolicy.
11. Đề xuất mô hình quan sát khi host eBPF không nhìn toàn bộ syscall logic của ứng dụng.
12. Xây runbook xử lý gVisor unavailable và nghi node compromise mà không fail-open sang runc.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng cần |
| --- | --- |
| Đúng kiến trúc | Phân biệt runsc, Sentry, Gofer, systrap/KVM và host kernel |
| So sánh runtime | Không đánh đồng gVisor với full guest VM hoặc seccomp |
| Runtime enforcement | Node handler + RuntimeClass + admission + CRI evidence |
| Compatibility | Có test syscall/device/FS/network và exception được phê duyệt |
| Functional | Workload thực chạy đúng chức năng và đạt SLO |
| Least privilege | Pod Security, RBAC, network, secrets và image verification đầy đủ |
| Negative tests | Runtime bypass bị chặn; privileged/host mounts bị từ chối |
| Observability | Có telemetry gVisor và hiểu giới hạn của host eBPF |
| Vận hành | Canary, rollback, runbook runtime outage và IR node compromise |

### Câu hỏi tự kiểm tra

1. Vì sao container Linux thông thường vẫn chia sẻ kernel host dù có namespaces/cgroups?
2. **runsc** đóng vai trò nào trong hệ thống OCI/container runtime?
3. **Sentry** là application kernel hay một tiến trình Linux kernel module?
4. **Gofer** giúp gVisor làm gì ở ranh giới filesystem?
5. Vì sao gVisor giảm tiếp xúc với kernel host nhưng không bảo đảm không thể escape?
6. KVM backend của gVisor có mặc nhiên tương đương một full Linux guest VM như Kata không?
7. Những loại ứng dụng nào có nguy cơ không tương thích gVisor và vì sao?
8. **runAsNonRoot**, seccomp, capabilities và Pod Security có còn cần khi dùng gVisor không?
9. Một Pod gVisor được mount Secret có thể đọc dữ liệu trong Secret đó theo quyền được cấp không?
10. **runtimeClassName** có tự cài runtime handler lên node không?
11. Nếu PodSpec ghi runsc nhưng CRI không hỗ trợ handler, kết quả mong muốn là gì?
12. Vì sao admission cần bảo vệ RuntimeClass cho code không đáng tin?
13. **kubectl apply --dry-run=server** có tạo gVisor sandbox để kiểm thực thi không?
14. Vì sao **kubectl exec id** và thử rootfs write không thể chứng minh khả năng chống sandbox escape?
15. NetworkPolicy egress có tự được thêm chỉ vì Pod dùng runsc không?
16. Vì sao host eBPF có thể không thấy đầy đủ syscalls logic bên trong Sentry?
17. Khi bị ENOSYS/EPERM, vì sao không nên mở privileged trước khi phân tích?
18. Nếu gVisor outage, vì sao workload phải fail closed hoặc dùng exception có kiểm soát thay vì rơi về runc?
19. Vì sao image digest/signature/provenance và gVisor giải quyết những vấn đề bảo mật khác nhau?
20. Làm sao chứng minh runtime thực tế sau khi Pod đã được scheduler gán node?

## 19. Tài liệu đối chiếu và ghi nhớ

**Nguồn chính thức cần đối chiếu với phiên bản gVisor, Kubernetes và distro đang dùng:**

- gVisor — Overview và kiến trúc: https://gvisor.dev/docs/
- gVisor — Architecture: https://gvisor.dev/docs/architecture_guide/overview/
- gVisor — User Guide: https://gvisor.dev/docs/user_guide/
- gVisor — GitHub và release notes: https://github.com/google/gvisor
- Kubernetes — Runtime Class: https://kubernetes.io/docs/concepts/containers/runtime-class/
- Kubernetes — Configure a Pod or Container Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- OCI Runtime Specification: https://github.com/opencontainers/runtime-spec
- Kata Containers — Project documentation (để so sánh VM sandbox): https://katacontainers.io/

### Ghi nhớ

- **gVisor dùng runsc để tạo sandbox; Sentry cung cấp nhiều syscall Linux trong user space; Gofer trung gian filesystem theo kiến trúc gVisor.**
- **Ranh giới syscall là điểm khác biệt chính** so với container runc thông thường; giảm host kernel attack surface nhưng không loại bỏ mọi lỗ hổng.
- **systrap/KVM là lựa chọn backend, không phải tuyên bố “cách ly tuyệt đối”.** Khả năng hỗ trợ và performance phụ thuộc runtime version, host và workload.
- **RuntimeClass chỉ là một khai báo Kubernetes.** Muốn bảo đảm workload chạy gVisor phải có handler CRI thật, node phù hợp, admission enforcement và bằng chứng runtime từ node.
- **Sandbox không thay thế Pod Security/RBAC/Secrets/NetworkPolicy và supply-chain security.** Chữ ký image nói về nguồn artifact; gVisor nói về ranh giới thực thi; cả hai cần đi cùng.
- **Lab an toàn chứng minh cấu hình và chức năng; không nên lấy các phép thử filesystem thông thường làm bằng chứng chống exploit.**
- **Tương thích, observability và fail-closed vận hành** là phần bắt buộc của một chương trình cách ly nâng cao, không phải phụ lục tùy chọn.
