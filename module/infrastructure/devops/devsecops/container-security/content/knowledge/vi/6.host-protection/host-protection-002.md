# Cập nhật kernel, container runtime và thành phần phụ thuộc

> **Chương:** Bảo vệ host  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Phạm vi:** Linux container host, runtime OCI/CRI, Kubernetes node và các phụ thuộc phục vụ build, phân phối, chạy workload.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **vì sao cập nhật image ứng dụng chưa đủ** để xử lý lỗ hổng nằm ở Linux kernel, container runtime, kubelet hay thư viện liên quan.
2. Vẽ được **chuỗi phụ thuộc từ workload đến host** và chỉ ra chủ sở hữu, vòng đời, vùng ảnh hưởng của mỗi thành phần.
3. Kiểm kê **phiên bản được cài đặt** khác với **phiên bản đang chạy**, nguồn gói, bản vá bảo mật đã được backport và trạng thái node thực tế.
4. Đọc thông báo bảo mật/CVE theo **điều kiện ảnh hưởng, đường khai thác, phiên bản hoặc gói đã khắc phục, phương án giảm thiểu**, không đánh giá chỉ bằng số phiên bản hay điểm CVSS.
5. Thiết kế cập nhật theo lô nhỏ: xác định ràng buộc tương thích, thử nghiệm staging/canary, kiểm soát gián đoạn, **cordon/drain/replace/reboot** khi phù hợp, xác minh sau thay đổi và rollback.
6. Thiết lập checklist, bằng chứng và trách nhiệm DevSecOps cho kernel, containerd/CRI-O, runc, kubelet, CNI, libseccomp, systemd, container image, build/registry và thành phần phụ thuộc.

## 1. Vì sao cần bảo vệ cả host?

Container giúp đóng gói ứng dụng và giới hạn môi trường chạy, nhưng **các Linux container trên cùng node thường sử dụng chung một kernel**. Runtime, network plugin, kubelet và các dịch vụ host quyết định cách một workload nhận tài nguyên, network, filesystem, danh tính và giới hạn bảo mật. Một lỗ hổng trong thành phần này có thể ảnh hưởng **nhiều Pod/container**, kể cả khi image ứng dụng đã quét và không có CVE nghiêm trọng.

Ví dụ một ứng dụng:

- Được build từ base image mới, có SBOM và chữ ký hợp lệ.
- Chạy non-root, drop capabilities, dùng seccomp `RuntimeDefault` và giới hạn cgroups.
- Có Kubernetes NetworkPolicy và RBAC tối thiểu.

Các biện pháp trên vẫn **không tự cập nhật kernel** mà tiến trình gọi syscall vào. Nếu kernel hoặc runtime có lỗ hổng thỏa điều kiện khai thác, ranh giới container có thể bị đe dọa. Do đó, an toàn container phải được quản lý theo **toàn bộ stack**, không chỉ theo image.

### 1.1. Mô hình lớp bảo vệ

```mermaid
flowchart TB
  DEV["Source code, dependencies, CI/CD"]
  IMG["Image / SBOM / chữ ký / registry"]
  APP["Container workload: application + libraries"]
  OCI["OCI runtime: runc / crun"]
  CRI["CRI runtime: containerd / CRI-O"]
  NODE["Kubelet, CNI, CSI, systemd, node agents"]
  KERNEL["Linux kernel: namespaces, cgroups, seccomp, network, filesystem"]
  HW["Host OS / hypervisor / hardware"]
  DEV --> IMG --> APP
  APP --> OCI
  OCI --> CRI
  CRI --> NODE
  NODE --> KERNEL
  KERNEL --> HW
```

Sơ đồ thể hiện **các tầng phụ thuộc**, không phải mọi syscall đều đi qua tất cả thành phần theo thứ tự đó. Khi container đã chạy, tiến trình ứng dụng thường gọi trực tiếp tới kernel; containerd/runc chủ yếu tham gia tạo, quản lý và giám sát vòng đời container. Kubelet giao tiếp với CRI và điều phối Pod. CNI/CSI tạo đường mạng và mount volume theo cách triển khai.

### 1.2. “Cập nhật container” có thể có nhiều nghĩa

| Thao tác | Thay đổi cái gì? | Điều **không** tự được vá |
|---|---|---|
| Rebuild image từ base image mới | Thư viện và công cụ **trong image**, nếu Dockerfile thực sự lấy bản mới | Kernel host, runc/containerd của node |
| Pull/push image lên registry | Artifact được lưu và phân phối; có thể kèm chữ ký/SBOM | Những workload đang chạy vẫn dùng image cũ cho đến khi được thay |
| Rollout Deployment sang image digest mới | Pod mới sử dụng image được chỉ định | Kernel và runtime của node vẫn giữ phiên bản cũ |
| Cập nhật `containerd` hoặc `CRI-O` | Dịch vụ runtime/CRI trên node | Kernel chưa được vá; OCI runtime binary có thể là gói riêng |
| Cập nhật `runc`/`crun` | Thành phần tạo/quản lý container theo OCI | Không tự thay thế container đang chạy hoặc vá kernel |
| Cập nhật Linux kernel | Kernel được **cài trên hệ thống** | Kernel đang chạy chưa chắc thay đổi cho đến khi reboot hoặc cơ chế livepatch áp dụng |
| Cập nhật kubelet | Agent điều khiển node Kubernetes | Không tự vá image, kernel, CNI hoặc tất cả runtime |
| Thay node bằng image OS đã vá | Có thể đồng thời cập nhật kernel/OS/runtime/agent theo node image | Chưa chắc sửa dependency nằm **bên trong image ứng dụng** |

**Nguyên tắc:** Mỗi thay đổi phải ghi rõ **đối tượng đã cập nhật, bằng chứng phiên bản đang chạy, điều kiện khắc phục CVE và owner xác nhận**. Không dùng câu “cluster đã update” khi thực tế mới cập nhật ứng dụng.

## 2. Các thành phần cần quản lý vòng đời

### 2.1. Phân loại theo nơi chạy

| Thành phần | Vai trò chính | Ví dụ rủi ro và chủ sở hữu điển hình |
|---|---|---|
| **Linux kernel** | Thực thi syscall, namespaces, cgroups, mạng, filesystem, LSM | Lỗi kernel có thể tác động nhiều workload; đội OS/nền tảng hoặc nhà cung cấp node |
| **Host OS packages** | libc, OpenSSL host, systemd, iptables/nftables, OpenSSH, kernel modules… | Lỗi dịch vụ host/daemon; đội quản trị OS |
| **OCI low-level runtime** | `runc` hoặc `crun` tạo container theo OCI, phối hợp namespaces, mount và chính sách | Rủi ro lúc tạo container/host boundary; đội nền tảng/runtime |
| **CRI runtime** | `containerd`, `CRI-O` giao tiếp với kubelet, quản lý image/container | Lỗi quản lý workload, image, sandbox; đội cluster/node |
| **Kubelet** | Agent điều khiển Pod, volume, runtime và trạng thái node | Lỗi agent hoặc khác biệt phiên bản; đội Kubernetes |
| **CNI/plugin và dataplane** | Pod networking, IP, route, policy, eBPF hoặc iptables | Sai policy, lỗi mạng và mở rộng bề mặt host; đội network/platform |
| **CSI driver/node plugin** | Mount/provision storage, token và quyền truy cập volume | Rủi ro thao tác với host filesystem/storage; đội storage |
| **DNS, ingress/gateway, registry, node agents** | Hỗ trợ service discovery, traffic, image distribution, log/telemetry | Có thể là workload đặc quyền hoặc đường cung ứng quan trọng |
| **Image base/runtime của app** | libc trong image, JVM, Node.js, Python, Go runtime, dependency | Lỗ hổng nằm trong image/app; đội ứng dụng và build |
| **CI runner/build tools** | BuildKit, Docker Build, builder VM, package manager, scanner | Có thể xử lý mã chưa tin cậy và có registry credential; đội DevSecOps |

Một “lỗ hổng ở OpenSSL” phải được gắn với **bản OpenSSL thực sự được sử dụng ở đâu**: host daemon, container image, ứng dụng liên kết tĩnh hoặc công cụ CI. Cập nhật package OpenSSL trên host không tự đổi bản OpenSSL được đóng gói trong image; rebuild image cũng không tự vá daemon host.

### 2.2. Đường phụ thuộc và chủ sở hữu

```mermaid
flowchart LR
  TEAMAPP["Đội ứng dụng"]
  TEAMPLAT["Đội nền tảng / SRE"]
  TEAMSEC["Bảo mật / SOC"]
  APPIMG["Base image, dependency, artifact"]
  NODEIMG["Node OS, kernel, kubelet, runtime"]
  ADDONS["CNI, CSI, agent, ingress, registry"]
  EVIDENCE["Inventory + advisory + test + rollout evidence"]
  TEAMAPP --> APPIMG
  TEAMPLAT --> NODEIMG
  TEAMPLAT --> ADDONS
  TEAMSEC --> EVIDENCE
  APPIMG --> EVIDENCE
  NODEIMG --> EVIDENCE
  ADDONS --> EVIDENCE
```

Đội bảo mật thường **đánh giá nguy cơ và tiêu chí**, nhưng đội sở hữu thành phần mới là nơi có thể thực hiện nâng cấp an toàn. Việc “giao hết cho security” mà không có owner cho kernel/runtime thường tạo ra các CVE tồn đọng.

## 3. Kiểm kê: phiên bản cài đặt khác với phiên bản đang chạy

Muốn vá đúng, phải xác định **tài sản nào, chạy ở đâu, phiên bản nào, được cài từ nguồn nào**. Bảng dữ liệu nên có node/pool, OS, kernel, runtime và kiến trúc CPU, cũng như liên kết tới Pod/workload bị ảnh hưởng.

### 3.1. Kiểm tra đọc-only trên một Linux host được phép

Các lệnh sau dành cho **VM lab hoặc host mà bạn có quyền quản trị**; chỉ quan sát và **không thay hệ thống**:

```bash
# Kernel thực sự đang chạy và kiến trúc hiện tại.
uname -r
uname -m
cat /proc/version

# Phân phối Linux và phiên bản OS.
cat /etc/os-release

# Runtime hoặc công cụ có mặt tùy node.
containerd --version
runc --version
crun --version
crio --version

# Dịch vụ quản lý runtime khi host dùng systemd.
systemctl status containerd --no-pager
systemctl status crio --no-pager
```

**Không phải node nào cũng cài mọi runtime**; lệnh báo “command not found” là bình thường nếu component vắng mặt hoặc chỉ có binary trong vị trí khác. Một host có thể dùng containerd + runc nhưng không dùng CRI-O/crun. Với môi trường được quản lý, node image có thể không cho phép đăng nhập hoặc cài package trực tiếp; khi đó dùng inventory/API được nhà cung cấp hỗ trợ.

**Điểm kỹ thuật:** `uname -r` cho biết kernel **đang chạy**. Package manager có thể hiển thị một kernel **mới hơn đã được cài** nhưng chưa được boot. Sau khi cập nhật kernel, không thể chỉ dựa vào “gói được cài thành công” để kết luận lỗ hổng kernel hiện tại đã được khắc phục.

### 3.2. Quan sát gói đã cài và nguồn bản vá

Ví dụ với hai họ hệ thống thường gặp, chỉ cần dùng lệnh phù hợp với distro:

```bash
# Debian/Ubuntu: danh sách một số gói được cài (không sửa hệ thống).
dpkg-query -W 'linux-image*' 'containerd*' 'runc' 'libseccomp*' 2>/dev/null

# Trên hệ dùng RPM: chỉ kiểm tra package hiện diện.
rpm -qa | grep -Ei '^(kernel|containerd|runc|crun|cri-o|libseccomp)'
```

**Đừng so thô** `uname -r` với chuỗi `rpm -qa` hay `dpkg-query` rồi suy ra đã vá. Distro có thể **backport bản vá bảo mật** vào nhánh phiên bản ổn định, giữ upstream version cũ nhưng tăng package release. Cần kiểm tra advisory chính thức của distro, build ID và tình trạng CVE cụ thể.

Ví dụ minh họa:

| Hiển thị | Cách đọc đúng |
|---|---|
| Kernel upstream có phiên bản cao hơn node | Là tín hiệu cần điều tra, **không tự chứng minh node có CVE** |
| Distro ghi “fixed in package A-B” | So sánh **package release đầy đủ**, kho và OS release tương ứng |
| Kernel đã cài bản mới | Cần xác minh kernel đang chạy hoặc livepatch có hiệu lực cho CVE đó |
| Containerd service đang chạy phiên bản cũ | Có thể cần restart dịch vụ **theo quy trình nhà cung cấp** hoặc thay node |
| Node được quản lý có image ID mới | Cần xác nhận node thực sự được thay/boot từ image đó |

### 3.3. Kiểm tra trên Kubernetes

Lệnh quan sát dành cho người có quyền read đối với cluster:

```bash
# Tổng quan Kubernetes version và node.
kubectl version
kubectl get nodes -o wide

# Xem thông tin node: OS image, kernel, container runtime version.
kubectl get node NODE_NAME -o yaml
kubectl describe node NODE_NAME

# Liệt kê Pod đang chạy trên node cụ thể.
kubectl get pods -A --field-selector spec.nodeName=NODE_NAME -o wide
```

Trong `status.nodeInfo` của Node thường có các trường:

```yaml
# Đây là trích đoạn minh họa, không phải manifest Node để apply.
status:
  nodeInfo:
    architecture: amd64
    operatingSystem: linux
    osImage: "Example Linux Distribution"
    kernelVersion: "example-kernel-release"
    containerRuntimeVersion: "containerd://example-version"
    kubeletVersion: "example-kubelet-version"
    kubeProxyVersion: "example-kube-proxy-version"
```

Đây là thông tin **do node/kubelet báo về API**, hữu ích cho inventory nhưng không tự là nguồn duy nhất để chứng minh CVE đã khắc phục. Kubelet/node status có thể cập nhật chậm, thiếu chi tiết package release và không cho biết mọi thư viện của host. Một số trường có thể thay đổi/không được điền tùy phiên bản Kubernetes.

### 3.4. Phân biệt bốn dạng version evidence

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| **Requested/desired** | IaC hoặc node pool manifest chỉ định image version | Trạng thái **mong muốn**, chưa chắc node đã chạy |
| **Installed** | Package manager báo đã cài gói kernel/runtime | Trạng thái **trên đĩa**, không đồng nghĩa process/kernel đang dùng |
| **Active/running** | `uname -r`, runtime version, process start/version, Node status | Những thành phần thực tế đang chạy, nhưng cần nguồn đáng tin và đúng node |
| **Security fixed** | Advisory chính thức cho distro/build/package + xác minh điều kiện CVE | Bằng chứng phiên bản đó **đã xử lý lỗ hổng cụ thể** |

Một báo cáo chuẩn nên có **cả bốn**. Nếu chỉ có scanner báo “fixed version”, nhưng không kiểm tra distro backport, có thể tạo false positive hoặc false negative.

## 4. Đánh giá một CVE: từ thông báo đến quyết định cập nhật

### 4.1. Các bước đánh giá

1. **Định danh:** CVE/GHSA/advisory cụ thể ảnh hưởng tới kernel, OCI runtime, CRI runtime, libseccomp, CNI, thư viện hay image nào?
2. **Nguồn:** kiểm tra thông báo từ nhà cung cấp/distro và upstream project; xác định ngày công bố, bản sửa, môi trường ảnh hưởng.
3. **Điều kiện khai thác:** có cần quyền local, một thao tác `exec`/attach, mount đặc biệt, tính năng kernel, capability, user namespace hay loại image nhất định không?
4. **Tài sản hiện có:** node/pool, kiến trúc, kernel/runtime build, loại workload, cấu hình đặc quyền và khả năng attacker tiếp cận.
5. **Tác động:** khả năng thoát container, thực thi trên host, lộ credential, lateral movement, từ chối dịch vụ hay lỗi tính toàn vẹn?
6. **Biện pháp tạm thời:** có cách giảm khả năng khai thác mà không mở thêm rủi ro, ví dụ hạn chế exec/attach, giảm quyền Pod, vô hiệu hóa tính năng không sử dụng?
7. **Bản sửa:** gói từ distro, node image, bản runtime patch, hoặc hướng dẫn chính thức; xác nhận phạm vi và ràng buộc compatibility.
8. **Ưu tiên và hạn hoàn tất:** xét mức phơi nhiễm thực tế, độ tin cậy advisory, hoạt động khai thác, độ nghiêm trọng và khả năng cập nhật an toàn.

**Không lấy điểm CVSS làm quyết định duy nhất.** Hai CVE cùng CVSS có thể có ưu tiên rất khác nếu một CVE cần một tính năng không bật, còn CVE khác có đường khai thác tương ứng với workload không tin cậy đang chạy trong cluster.

### 4.2. Phân loại đường tấn công

| Nhóm lỗi | Câu hỏi về điều kiện | Ví dụ ảnh hưởng cần kiểm tra |
|---|---|---|
| Kernel local privilege escalation | Workload có thể đạt đến syscall/tính năng bị lỗi không? User namespace/capabilities ra sao? | Có thể ảnh hưởng host và workload khác |
| OCI runtime container escape | Có đường từ image/container lúc tạo, exec/attach hay file/mount đặc biệt không? | Thao tác runtime có thể vượt ranh giới container |
| CRI daemon/API | Ai có thể truy cập socket runtime hoặc API của node? | Một socket/daemon có quyền cao có thể điều khiển workload |
| CNI/dataplane | Có dùng tính năng/plugin/phiên bản bị ảnh hưởng không? | Network isolation, policy enforcement, availability |
| CSI/storage/host mount | Node plugin có quyền và mount nào? | Đọc/ghi dữ liệu, host filesystem, secret |
| Package host | Daemon nào liên kết tới thư viện bị lỗi và có mở endpoint không? | Ảnh hưởng khác nhau theo daemon sử dụng |
| Base image/application | Library nào được đóng gói/thực thi trong image? | Một hoặc nhiều dịch vụ tùy deployment |

### 4.3. Ví dụ đánh giá tình huống giả định

Một advisory giả định nêu lỗi trong OCI runtime xảy ra khi **tạo hoặc thực thi một tiến trình mới trong container** dưới một nhóm điều kiện cấu hình. Cluster có ba nhóm:

- **Pool A:** chạy ứng dụng nội bộ, không cho phép người dùng tạo Pod tùy ý; có quyền `kubectl exec` bị kiểm soát chặt.
- **Pool B:** chạy pipeline CI cho code từ nhiều team; job có thể tạo image/container mới, build tool dùng quyền rộng.
- **Pool C:** chạy ứng dụng khách hàng, admission cho phép custom image nhưng chặn đặc quyền cao.

Đừng suy tất cả có rủi ro bằng nhau. Pool B có thể có **đường phơi nhiễm cao hơn** vì xử lý code chưa tin cậy và tạo container thường xuyên; Pool C cũng cần xem quyền kiểm soát image của tenant. Pool A không được bỏ qua, vì lỗ hổng có thể còn những đường gọi khác và credential/runtime socket có thể bị lộ.

**Việc cần làm:** đọc advisory thật, xác định điều kiện và phiên bản sửa, đánh giá từng pool, lập lịch khắc phục và đặt kiểm soát giảm thiểu có owner. Không trình bày tình huống giả định này như một CVE cụ thể đã được xác nhận.

### 4.4. Backport và rủi ro nâng cấp “nhảy phiên bản”

Nhà cung cấp distro có thể giữ kernel hoặc OpenSSL ở nhánh dài hạn và backport sửa lỗi; **phiên bản upstream cao hơn** không nhất thiết là cách vá được distro khuyến nghị. Ngược lại, có package phiên bản thấp nhưng được đánh dấu “fixed” không có nghĩa node thực tế đang dùng package đó.

Quy tắc đánh giá:

- Ưu tiên advisory của **nhà cung cấp gói đang cài** và security tracker tương ứng.
- So đầy đủ **package version + release + OS distribution + kiến trúc**.
- Nếu dùng node image bất biến, tham chiếu **node image ID/release** và danh sách vá từ nhà cung cấp.
- Nếu dùng custom kernel, quản lý build/provenance và bằng chứng patch riêng, không giả định áp dụng trực tiếp advisory distro.
- Nếu package liên kết tĩnh vào executable/container image, cập nhật package host chưa đủ; cần rebuild artifact.

## 5. Ma trận tương thích trước khi thay đổi node

Một bản vá **đúng về bảo mật** vẫn có thể gây downtime nếu phá vỡ giao diện giữa kubelet, CRI, OCI runtime, CNI hoặc driver kernel.

| Cặp thành phần | Ràng buộc cần kiểm tra | Cách xác minh |
|---|---|---|
| Kubernetes control plane ↔ kubelet | **Version skew policy** của Kubernetes và trình tự upgrade được hỗ trợ | Tài liệu phiên bản cluster cụ thể, test join/NodeReady |
| Kubelet ↔ containerd/CRI-O | CRI API, socket endpoint, version được hỗ trợ | Kubelet logs, CRI handshake, tạo Pod thử |
| CRI runtime ↔ runc/crun | Phiên bản OCI runtime, hành vi exec/start, dependency systemd/cgroups | Test start/stop/exec/restart container |
| Kernel ↔ cgroup v1/v2 | Driver systemd, cgroup layout, áp CPU/memory/PIDs | Đọc cgroup và giới hạn thật sau reboot |
| Kernel ↔ seccomp/libseccomp | Kernel syscall support, seccomp rules/actions, syscall mới | Test RuntimeDefault/custom profile, syscall fallback |
| Kernel ↔ CNI/eBPF | Tính năng BPF, netfilter, module, chương trình và driver | Connectivity, policy egress/ingress, logs |
| CNI ↔ Kubernetes/kube-proxy | Service routing, IPAM, policy, dataplane | Pod-to-Pod, Pod-to-Service, DNS, NetworkPolicy |
| Kernel ↔ CSI/storage | Filesystem, overlayfs, mount namespace, thiết bị và storage driver | Mount/RW, fs permissions, volume reattach |
| Kernel/OS ↔ GPU/NIC/third-party modules | ABI, module signing, DKMS/driver/vendor support | Module load, accelerator/NIC health |
| Runtime ↔ image | OCI image formats, overlay snapshotter, multi-arch, security profile | Pull/create/start image theo digest |
| Monitoring ↔ node | eBPF agents, audit, log sources, metrics endpoints | Alert và telemetry vẫn hoạt động |

Không dựa vào lời khuyên “nâng cấp mọi thứ lên bản mới nhất” cho production. Phải lựa chọn **tập phiên bản được hỗ trợ lẫn nhau** theo tài liệu của nhà cung cấp, kế hoạch Kubernetes và đặc thù workload.

### 5.1. Kernel mới không đồng nghĩa mọi lớp tự an toàn

Sau khi boot kernel mới:

- Một module/driver cũ có thể chưa tương thích, khiến node mất NIC/storage/GPU.
- CNI dùng eBPF có thể cần bản phù hợp với BTF/feature set.
- Runtime và systemd có thể thay đổi cách vận hành cgroup, seccomp, rootless mode.
- SELinux/AppArmor, audit và firewall có thể thay đổi hành vi giữa các bản phân phối.
- Một số CVE khác trong daemon/runtime vẫn chưa được vá.

Ngược lại, bản nâng cấp runtime không tự khắc phục lỗ hổng kernel nằm ở đường syscall mà workload vẫn có thể gọi.

### 5.2. Cần test cả đường ít dùng

Một checklist tương thích tối thiểu:

- Pull image đã pin digest từ registry; kiểm tra chữ ký/phân quyền.
- Start, stop, restart, exec theo **quyền được cấp** và xử lý exit code.
- Tạo Pod có init container, sidecar, ConfigMap/Secret và volume.
- Chạy non-root, drop capabilities, seccomp RuntimeDefault và policy Localhost nếu dùng.
- Thử NetworkPolicy cả **luồng được phép** và **luồng bị chặn**, DNS và Service.
- Thử mount CSI, read-only filesystem, host storage policy và file permissions.
- Kiểm tra CPU quota/throttling, memory limit/OOM, PIDs limit ở cgroup.
- Thử liveness/readiness/startup probe và graceful termination.
- Test workload nhiều kiến trúc, GPU/hugepages/DPDK nếu thật sự sử dụng.
- So sánh latency, throughput và tỷ lệ lỗi trước/sau, không chỉ xem Pod `Running`.

## 6. Nguyên tắc cập nhật an toàn và nhất quán

### 6.1. Không “vá nóng” một node đang chở tải mà thiếu kế hoạch

Đối với workload Kubernetes, node là đơn vị có thể phục vụ nhiều Pod. Một lần reboot hoặc restart runtime có thể tác động những dịch vụ khác nhau. Đặc biệt:

- **Cập nhật kernel bằng package** thường cần **reboot** để kernel mới thực sự chạy, trừ trường hợp một livepatch tương ứng được áp thành công.
- **Restart container runtime** có thể ảnh hưởng đến hoạt động tạo/giám sát container và một số container chạy hiện tại tùy runtime/config; không coi nó là “không gián đoạn” mặc định.
- **Restart kubelet** không đồng nghĩa mọi container đang chạy sẽ lập tức bị dừng, nhưng có thể tạm ảnh hưởng quản lý Pod/health/scheduling và phụ thuộc cấu hình node.
- **Thay node image** có thể buộc di chuyển Pod, xử lý local state, volume, PDB và network.
- **Driver/CNI/CSI upgrade** đôi khi tác động toàn mạng hoặc storage hơn một Pod.

Đánh giá ảnh hưởng từ từng component, đọc hướng dẫn version cụ thể và thử trong môi trường tương đương.

### 6.2. Trình tự chuẩn

```mermaid
flowchart TB
  A["Inventory + advisory + mức phơi nhiễm"]
  B["Chọn bản vá được nhà cung cấp hỗ trợ"]
  C["Compatibility matrix + backup/rollback"]
  D["Lab/Staging test và kiểm chứng an toàn"]
  E["Canary một node/pool ít rủi ro"]
  F{"SLO, security, workload OK?"}
  G["Dừng rollout, chẩn đoán, rollback"]
  H["Rolling update theo batch có giới hạn"]
  I["Đo phiên bản active + chức năng + policy"]
  J["Ghi chứng cứ, đóng CVE, theo dõi"]
  A --> B --> C --> D --> E --> F
  F -->|"Không"| G
  F -->|"Có"| H --> I --> J
```

Không bỏ kiểm thử bảo mật sau rollout; một node mới `Ready` chưa chứng minh NetworkPolicy và seccomp đang hoạt động đúng.

### 6.3. Định nghĩa vùng ảnh hưởng và rollback ngay từ đầu

| Loại cập nhật | Vùng ảnh hưởng thường gặp | Phương án khôi phục cần chuẩn bị |
|---|---|---|
| Kernel package trên VM | Một node và workload trên node đó | Boot kernel đã được xác nhận tương thích, snapshot/backup khi thích hợp; không coi downgrade luôn an toàn |
| Immutable node image | Node/pool được thay | Tái tạo node từ image đã phê duyệt trước đó, vẫn phải xét dữ liệu local và drain |
| containerd/CRI-O/runc | Container đang/chuẩn bị khởi tạo và dịch vụ quản lý node | Rollback package/node image theo vendor, đối chiếu cấu hình/snapshotter |
| Kubelet/Kubernetes node upgrade | Khả năng kubelet tham gia cluster, điều phối Pod | Tuân version skew/support; một số nâng cấp không có downgrade trực tiếp được hỗ trợ |
| CNI/CSI addon | Network/storage toàn cluster hoặc node subset | Manifest/version cũ đã lưu, hướng dẫn rollback của vendor, test dataplane |
| Image ứng dụng | Replica/Deployment/Job liên quan | Image digest trước đó; rollback ứng dụng **không** khôi phục kernel |

**Bất biến không có nghĩa “xóa node bất kỳ lúc nào”.** Trước khi replace, phải giải quyết PodDisruptionBudget, lưu trữ cục bộ, Pod không thể tái tạo, node affinity, taints/tolerations, quota tài nguyên và dung lượng node pool dự phòng.

## 7. Quy trình chuẩn cập nhật kernel trên Linux host

### 7.1. Khảo sát trước thay đổi

Với máy ảo lab hoặc node mà đội OS có quyền quản lý, thu thập ít nhất:

- Distro/phiên bản/kiến trúc, kernel đang chạy (`uname -r`), kernel packages đã cài, nguồn repository.
- Advisory và **phiên bản gói đã khắc phục CVE** dành cho distro này.
- Driver/module ngoài kernel (storage, NIC, GPU), cơ chế Secure Boot/module signing, tình trạng filesystem.
- Các container, workload stateful, volume và agent quan trọng trên host.
- Phương án bảo toàn dữ liệu, snapshot nếu phù hợp và phương án boot/replace khi kernel mới không khởi động.
- Lịch maintenance, cửa sổ gián đoạn, người chịu trách nhiệm và ngưỡng rollback.

**Không chạy `apt upgrade`/`dnf upgrade` lên node sản xuất chỉ vì scanner cảnh báo** mà không kiểm tra policy, tương thích và kế hoạch workload. Đối với Kubernetes-managed OS, nhà cung cấp có thể yêu cầu thay node image thay vì cập nhật gói trực tiếp.

### 7.2. Quan sát trước thay đổi bằng lệnh read-only

```bash
# Các lệnh sau không cập nhật hoặc reboot.
uname -r
uname -m
cat /etc/os-release

# Chỉ dùng một trong hai theo loại distro:
dpkg-query -W 'linux-image*' 'linux-headers*' 2>/dev/null
rpm -qa | grep '^kernel'

# Kiểm tra trạng thái node khi được phép (host dùng systemd).
systemctl is-system-running
```

Đầu ra `systemctl is-system-running` có thể là `running`, `degraded` hoặc trạng thái khác tùy dịch vụ; cần đối chiếu log và tiêu chí health của host. Distro có thể không cung cấp package kernel qua tên trên, nhất là OS bất biến hoặc custom image.

Với hệ thống dùng package manager, đội quản trị có thể **xem mô phỏng kế hoạch thay đổi**:

```bash
# Debian/Ubuntu VM lab: chỉ mô phỏng, KHÔNG thực hiện upgrade.
sudo apt-get -s upgrade

# DNF-based VM lab: minh họa lệnh đọc danh sách update phù hợp.
dnf check-update
```

Hai lệnh không tương đương nhau: `apt-get -s upgrade` tính thử một kế hoạch theo metadata sẵn có; `dnf check-update` hiển thị gói cập nhật và có thể trả exit status khác 0 khi có bản mới. Kết quả phụ thuộc metadata repository; nó **không** chứng minh bản vá đã được cài. Kiểm tra điều kiện kết nối và chính sách repository trước khi cập nhật metadata trong môi trường giới hạn mạng.

### 7.3. Thay đổi và khởi động lại theo runbook

Với **VM lab tự quản**:

1. Xác nhận backup/restore và quyền console khi máy không boot được.
2. Từ advisory của distro, xác định gói kernel cụ thể, dependency và khả năng reboot.
3. Dùng package manager **theo runbook của distro**, không lấy một câu lệnh generic cho mọi OS.
4. Trước reboot, kiểm tra bootloader/default kernel và module quan trọng.
5. Reboot trong cửa sổ được duyệt, hoặc thay VM bằng image đã vá.
6. Đọc lại `uname -r`, driver, network/storage và health; xác nhận advisory “fixed”.
7. Chạy smoke test container, cgroups, seccomp, DNS, routing, workload, log/telemetry.
8. Nếu lỗi, thực hiện recovery theo cơ chế vendor/snapshot/node replacement được chuẩn bị trước.

**Không biến tùy chọn livepatch thành giả định “không cần reboot mãi mãi”.** Livepatch thường chỉ xử lý những phần lỗ hổng được nhà cung cấp bao phủ và không thay đổi toàn bộ kernel feature set hoặc driver; cần kiểm tra patch thực sự active, coverage theo CVE và yêu cầu reboot cuối cùng.

### 7.4. Cập nhật kernel ảnh hưởng runtime như thế nào?

Sau kernel update, những thay đổi có thể xảy ra:

- Cgroup v2 và systemd driver tiếp tục áp quota/limit đúng không?
- Các `seccompProfile` RuntimeDefault/Localhost có chặn đúng syscall mà vẫn cho phép chức năng?
- Filesystem như overlayfs và volume mounting có hoạt động ổn không?
- CNI/eBPF/iptables/nftables vẫn tạo luồng Pod/network và enforcement policy?
- BPF agent, audit collector, endpoint security agent còn tương thích?
- Container image đa kiến trúc có load được trên node/driver mới?

Một node trở lại `Ready` là **điều kiện cần nhưng chưa đủ**. Phải kiểm tra ít nhất một ứng dụng thật đại diện cho những chức năng trên.

## 8. Cập nhật container runtime, OCI runtime và phụ thuộc hệ thống

### 8.1. Phân biệt containerd, CRI-O và runc

**Containerd** là một container runtime daemon được nhiều nền tảng sử dụng; trên Kubernetes nó thường phục vụ CRI qua plugin tương ứng và dùng OCI runtime (ví dụ runc) để tạo container. **CRI-O** là một triển khai CRI tập trung vào Kubernetes, cũng phối hợp với OCI runtime. **runc/crun** là thành phần OCI thấp hơn dùng khi tạo/quản lý container theo cấu hình.

Chuỗi khái niệm:

```mermaid
flowchart LR
  K["kubelet"]
  CRI["CRI gRPC API"]
  R["containerd hoặc CRI-O"]
  OCI["runc / crun"]
  L["Linux kernel: namespaces, cgroups, seccomp"]
  K --> CRI --> R --> OCI --> L
```

Đây là **đường điều phối khởi tạo**, không có nghĩa mọi syscall của ứng dụng đang chạy phải đi tuần tự qua các daemon này.

### 8.2. Kiểm tra version từ đúng nguồn

Nếu có quyền trên host Linux tự quản:

```bash
containerd --version
runc --version
crun --version
crio --version

# Nếu có công cụ crictl và cấu hình endpoint cho phép:
crictl version
crictl info
```

`crictl` là công cụ chẩn đoán CRI; phải dùng **endpoint do node thực sự cấu hình**, không thử lần lượt các socket không biết nguồn trên production. API/socket CRI có thể có quyền mạnh, vì thế chỉ truy cập với quyền được phê duyệt, tránh công khai output chứa địa chỉ, credential hoặc metadata nhạy cảm.

Giữa **gói runc đã cài** và **binary runc runtime đang gọi** có thể có khác biệt, ví dụ node image mang bản đóng gói riêng hoặc runtime được cấu hình chỉ đến một binary path khác. Xác minh qua cấu hình runtime/service và bằng chứng từ node image/vendor khi cần.

### 8.3. Cập nhật daemon không luôn giết container đang chạy

Trong một số cấu hình containerd, các container đang chạy có thể tiếp tục tồn tại khi containerd daemon được restart nhờ cơ chế shim và runtime. Tuy nhiên:

- Các thao tác tạo/attach/exec/stop và quan sát container có thể gián đoạn.
- Thiếu tương thích với shim/snapshotter/plugin có thể gây lỗi.
- Các bước restart khác nhau giữa distro, phiên bản và cấu hình dịch vụ.
- Nếu node bị reboot hoặc thay thế, Pod vẫn chịu quá trình gián đoạn/dời chỗ.

Do đó, **không nên xem restart containerd là zero downtime theo mặc định**. Với cụm nhiều workload quan trọng, ưu tiên thay node theo batch hoặc bảo trì theo tài liệu nhà cung cấp. Ghi bằng chứng rằng Pod lifecycle và monitoring khôi phục đầy đủ.

### 8.4. Khi vá runc có cần khởi tạo lại container không?

Không có một câu trả lời duy nhất cho mọi CVE. Một lỗi nằm trong **đường chạy runc khi khởi tạo hoặc exec container** có thể được khắc phục cho những lần gọi binary sau khi package được thay; nhưng:

- Container **đang chạy** có thể vẫn bị ảnh hưởng bởi trạng thái/cấu hình đã tạo trước đó.
- Advisory có thể yêu cầu restart daemon, tạo lại Pod hoặc reboot node để khắc phục đầy đủ.
- Nếu runtime có nhiều binary/path hoặc shim phiên bản khác nhau, package update riêng chưa chắc áp dụng ngay.

**Quy tắc:** Làm đúng các bước remediation trong advisory của dự án/runtime/distro cụ thể; xác minh phiên bản binary được gọi và các bước restart/recreate cần thiết. Không tự suy “đã vá vì file trên đĩa mới hơn”.

### 8.5. Phụ thuộc của container runtime

Các nhóm phụ thuộc cần inventory và nâng cấp theo advisory:

| Thành phần | Vai trò | Điểm cần kiểm tra |
|---|---|---|
| `libseccomp` | Biên dịch/áp quy tắc lọc syscall của seccomp theo runtime | Kiến trúc, syscall mới, errno fallback, tương thích profile |
| `systemd` | Quản lý service, cgroup driver và một số quyền host | Service restart, cgroup layout, delegation, boot |
| `iptables/nftables` | Quản lý dataplane/packet filtering tùy CNI | Service routing và NetworkPolicy enforcement |
| `libc/OpenSSL` của host | Dùng bởi daemon hoặc tool host khi có liên kết | Xác định daemon nào cần restart/relink |
| Overlay/snapshotter | Truy cập và snapshot container filesystem | Phụ thuộc kernel/filesystem/CRI runtime |
| Network/storage kernel modules | NIC, GPU, block device, filesystem | Module compatibility, signing, boot/initramfs |
| eBPF/observability agent | Kiểm tra runtime, networking và telemetry | Kernel API/BTF, agent compatibility, nguồn log |
| Kubelet/device plugin | Kết nối node và thiết bị với Pod | Phiên bản hỗ trợ, node allocatable, health |

Một dependency có thể là package host, thư viện nhúng trong binary hoặc image riêng của agent. Phải cập nhật **đúng nơi thực thi**, không lấy SBOM của một image duy nhất đại diện cho cả node.

## 9. Kubernetes node maintenance: cordon, drain, update, verify

Đây là quy trình **khái niệm có ví dụ lệnh**, không phải script tự động áp dụng production. Trước khi thao tác phải có change approval, owner, kế hoạch dữ liệu, danh sách Pod và **dung lượng trống ở các node khác**.

### 9.1. Chuẩn bị trước bảo trì

1. **Xác định node/pool:** labels, taints, zone, kiến trúc, image ID, kernel/runtime/kubelet.
2. **Liệt kê Pod:** xác định Deployment, StatefulSet, DaemonSet, static Pod, Job và Pod do người dùng tạo trực tiếp.
3. **Kiểm tra PDB:** nó có thể hạn chế số Pod sẵn sàng để bị tự nguyện gián đoạn; không nên bypass để đẩy tiến độ mà chưa đánh giá availability.
4. **Đánh giá local state:** `emptyDir`, `hostPath`, local PersistentVolume, ứng dụng lưu trạng thái trên node, volume attachment.
5. **Capacity/headroom:** node còn lại phải nhận được request CPU/memory/PIDs, IP Pod, volume attach và topology cần thiết.
6. **Network/storage control plane:** có agent CNI/CSI, DNS, telemetry và readiness/health sau khi thay node.
7. **Rollback:** xác định version/image trước đó, có thể tái tạo node và bảo toàn dữ liệu đến đâu.

Nếu node chỉ có một replica của dịch vụ quan trọng, cần tăng khả năng chịu lỗi **trước** khi drain, không giả định Kubernetes sẽ tự duy trì tính sẵn sàng cho một Pod duy nhất.

### 9.2. Quan sát node và PodDisruptionBudget

```bash
# Chỉ đọc:
kubectl get nodes -o wide
kubectl get pods -A --field-selector spec.nodeName=NODE_NAME -o wide
kubectl get pdb -A
kubectl describe node NODE_NAME
```

`kubectl get pdb -A` hiển thị các PDB, nhưng muốn biết chính xác một eviction có được phép không cần xem selector, allowed disruptions và tình trạng các Pod khớp policy. Một PDB không bảo vệ tất cả loại gián đoạn: lỗi node/host có thể xảy ra ngoài cơ chế voluntary eviction.

### 9.3. Cordon và drain theo quyền được cấp

Trong **cluster lab được phép thao tác**, đội quản trị có thể dùng quy trình:

```bash
# Chặn scheduler đặt Pod mới thông thường lên node.
kubectl cordon NODE_NAME

# Chỉ chạy sau khi xác minh PDB, dữ liệu local và khả năng tái lập Pod.
# KHÔNG thêm --force, --disable-eviction hoặc --delete-emptydir-data tùy tiện.
kubectl drain NODE_NAME --ignore-daemonsets --timeout=10m
```

Lưu ý về từng lệnh:

- `cordon` đánh dấu node **unschedulable** cho scheduling thông thường; nó **không** tự đuổi Pod đang chạy.
- `drain` sử dụng cơ chế eviction thích hợp cho Pod khi có thể; **PDB và các điều kiện khác có thể làm thao tác dừng/thất bại**, và đây là tín hiệu cần xử lý, không tự động là lỗi của Kubernetes.
- `--ignore-daemonsets` cho phép drain tiếp tục khi có DaemonSet Pod, nhưng không “chuyển” DaemonSet giống Deployment. Pod của DaemonSet có thể vẫn hiện diện cho tới khi node bị dừng/thay.
- Pod dùng `emptyDir` hoặc dữ liệu cục bộ có thể chặn drain; tùy chọn `--delete-emptydir-data` có nguy cơ **mất dữ liệu trong emptyDir**, không được bật trước khi đánh giá.
- Pod không được controller quản lý có thể yêu cầu quyết định riêng; không thêm `--force` chỉ để đi qua bảo vệ này.
- Tránh `--disable-eviction` vì có thể bỏ qua PDB theo đường xóa Pod, làm tăng nguy cơ gián đoạn.

**Quan trọng:** Kết thúc drain không đồng nghĩa dữ liệu ứng dụng đã được sao lưu hay dịch vụ vẫn sẵn sàng. Các bài kiểm thử availability và trạng thái rollout phải được kiểm chứng độc lập.

### 9.4. Thực hiện thay đổi theo phương pháp cluster đang dùng

**Lựa chọn 1 — Managed Kubernetes/immutable node pool:**

- Dùng công cụ/quy trình nâng node pool hoặc thay image của nhà cung cấp.
- Kiểm soát surge/unavailable batch, zone, workload disruption và PDB.
- Xác nhận node mới chạy đúng OS image, kernel, runtime và agent.
- Không cài package bằng tay trên node bất biến rồi coi cấu hình sẽ tồn tại khi scale/replace.

**Lựa chọn 2 — Cluster tự quản:**

- Tuân thủ thứ tự upgrade control plane/kubelet theo **version-skew policy** của Kubernetes và hướng dẫn công cụ triển khai.
- Dùng package manager/vendor runbook cho kernel và CRI runtime, ghi rõ bước restart/reboot cần thiết.
- Nếu cluster do `kubeadm` triển khai, chỉ dùng quy trình kubeadm theo version hỗ trợ; không áp lệnh kubeadm vào cluster được nhà cung cấp quản lý bằng cơ chế riêng.
- Nếu cập nhật runtime/Kubernetes làm thay CRI socket hoặc cgroup driver, kiểm tra kubelet vẫn kết nối đúng.

Không trình bày một chuỗi `apt upgrade; systemctl restart; reboot` là chuẩn áp dụng cho tất cả node, vì điều này bỏ qua khả năng tương thích và cơ chế quản lý riêng.

### 9.5. Xác minh và đưa node trở lại phục vụ

Sau reboot hoặc thay node:

```bash
# Xem phiên bản và điều kiện node mới.
kubectl get nodes -o wide
kubectl describe node NODE_NAME

# Xem Pod và trạng thái phục hồi của hệ thống.
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
```

Với node **được bảo trì tại chỗ**, chỉ sau khi phiên bản, health và test đạt yêu cầu mới xem xét:

```bash
# Chỉ dùng trong cluster lab/maintenance đã phê duyệt.
kubectl uncordon NODE_NAME
```

Nếu node **đã bị thay thế** bằng node mới, không uncordon “node cũ” như một bước mặc định; kiểm tra node mới được đăng ký đúng, node cũ được loại bỏ qua quy trình nhà cung cấp. Với workload đặc biệt, kiểm tra scheduling/affinity và distribution theo zone.

### 9.6. Bộ test sau thay node

| Lớp | Test tối thiểu | Bằng chứng |
|---|---|---|
| Kernel | `uname -r` hoặc inventory node cho biết kernel **active** đã sửa CVE | Kernel release + distro advisory/node image |
| Runtime | CRI có thể tạo/stop/exec Pod thử đúng quyền | Kubelet/CRI health, Pod lifecycle |
| Workload | Readiness, application SLO và request thực tế | Latency, error rate, log, synthetic checks |
| Network | DNS, Pod-to-Pod, Service, egress và policy deny | Kết quả kết nối được phép/bị chặn |
| Storage | Volume mount, đọc/ghi hợp lệ, detach/attach khi dời Pod | App/CSI events |
| Kernel security | Seccomp, capabilities, LSM và cgroups còn áp dụng | Pod securityContext, `/proc`/metrics khi có |
| Host protection | Audit/telemetry/EDR/eBPF agent hoạt động | Agent health, alerts |
| Resilience | Replica phân bố đủ, PDB trở lại mức cho phép | PDB/Deployment/StatefulSet status |

Không làm bài test bảo mật bằng cách thử exploit CVE thật trên production. Dùng chứng cứ phiên bản/patch từ nhà cung cấp, thử các cơ chế bảo vệ vô hại và kết quả chức năng có kiểm soát.

## 10. Điều kiện rollback và giới hạn an toàn

### 10.1. Khi nào phải dừng rollout?

Xác định trước các ngưỡng dừng, ví dụ:

- Node mới không `Ready` trong cửa sổ dự kiến hoặc kubelet mất kết nối CRI.
- Pod không tạo được do seccomp, runtime, storage hay image pull.
- Một luồng **bị chặn** trong NetworkPolicy lại **được phép**, hoặc ngược lại.
- Volume không mount lại, mất tính nhất quán của dữ liệu hoặc thời gian attach vượt ngân sách.
- Error rate, latency hoặc restart cao hơn baseline vượt ngưỡng SLO đã định.
- Audit/monitoring agent ngừng gửi tín hiệu quan trọng.
- Kết quả kernel/daemon version **không đúng bản vá đã phê duyệt**.

Ngưỡng nên có giá trị thực tế theo dịch vụ, thay vì viết chung chung “nếu có sự cố”. Một canary batch có ích chỉ khi có tiêu chí để **tạm dừng**.

### 10.2. Rollback khác nhau theo loại tài sản

- **Application image:** Có thể rollout lại digest cũ trong nhiều trường hợp, nhưng chú ý migration schema/database không tương thích ngược.
- **Immutable node:** Thường khôi phục bằng việc tạo node từ image đã phê duyệt trước, nhưng phải xét khả năng bootstrap, nguồn image còn tồn tại và dữ liệu local.
- **Kernel package:** Rollback có thể phải reboot vào kernel khác, cấu hình bootloader, khôi phục snapshot; không bảo đảm mọi downgrade an toàn.
- **Runtime daemon:** Quay phiên bản có thể vướng thay đổi cấu trúc dữ liệu/config/snapshotter. Chỉ làm theo đường rollback hỗ trợ bởi vendor.
- **Kubernetes component:** Một số downgrade/version skew **không được hỗ trợ**. Có khi cần “roll forward” lên bản sửa tương thích thay vì downgrade.
- **CNI/CSI:** Rollback có thể ảnh hưởng state network/storage; phải theo runbook addon và kiểm thử.

Một phương án rollback “cài lại phiên bản cũ” nhưng thiếu test cũng có thể tạo rủi ro lớn hơn bản cập nhật. Vì vậy, hãy **thử rollback trong staging**, hoặc ghi rõ giới hạn và phương án khôi phục thay thế.

### 10.3. Cấu hình cũ có CVE thì rollback thế nào?

Nếu rollback đưa hệ thống về phiên bản tồn tại CVE nghiêm trọng, cần đánh giá trade-off giữa **khả năng phục vụ** và **phơi nhiễm**. Phải:

1. Xác định rollback có được phê duyệt không, thời gian tồn tại ngoại lệ và người chịu trách nhiệm.
2. Áp kiểm soát giảm thiểu hợp lý (giảm bề mặt attack, chặn quyền exec không cần, hạn chế workload không tin cậy…).
3. Theo dõi bổ sung trong thời gian ngoại lệ.
4. Lập kế hoạch sửa lỗi tương thích/roll-forward sớm nhất có thể.

Không coi “quay về bản cũ” là kết thúc incident khi bản đó vẫn dễ bị khai thác.

## 11. Tự động hóa patching nhưng vẫn giữ kiểm soát

### 11.1. Pipeline mẫu cho node image

```mermaid
flowchart LR
  A["Advisory/CVE + asset inventory"]
  B["Chọn OS image + kernel/runtime đã vá"]
  C["Build hoặc pin node image + hash"]
  D["Quét image/gói, đối chiếu advisory"]
  E["Lab: kernel/runtime/CNI/CSI tests"]
  F["Canary node pool"]
  G["Rolling theo batch + SLO gate"]
  H["Xác minh phiên bản active + lưu chứng cứ"]
  A --> B --> C --> D --> E --> F --> G --> H
```

Một hệ thống tự động nên có khả năng:

- **Chặn phát hành** khi package/runtime nằm ngoài tập phiên bản hỗ trợ hoặc khi chưa có bằng chứng vá.
- **Ghi diff cấu hình**: kernel args, runtime socket, cgroup driver, seccomp, CNI/CSI.
- **Giới hạn rollout batch** và giữ đủ dung lượng dự phòng.
- **Dừng tự động** khi canary không đạt tiêu chí, tránh nhân rộng lỗi.
- **Gắn chứng cứ** với node image digest/release, commit IaC, thời gian và owner.
- **Tự kiểm kê lại** khi node scale out hoặc autoscaler tạo node mới từ launch template cũ.

Một cluster có thể “đã vá hết node hôm nay” nhưng **ngày mai autoscaler dựng node từ image cũ** nếu nguồn cấu hình chưa được đổi. Vì vậy patching phải cập nhật cả **desired state** lẫn node đang chạy.

### 11.2. Công cụ và giới hạn sử dụng

Tùy nền tảng, có thể sử dụng:

| Loại công cụ | Ví dụ chức năng | Điều không nên mặc định |
|---|---|---|
| IaC/GitOps | Ghi node image, pool, addon và version có review | Merge PR không chứng minh node đã chuyển phiên bản |
| Image builder | Tạo OS/VM image với package đã duyệt | Image build thành công không chứng minh boot được |
| Cluster/node upgrade controller | Rolling replace node, giới hạn số unavailable | Không bảo đảm mọi workload stateful được phục hồi |
| Scanner/SBOM | Xác định package/CVE và thành phần của artifact | Có thể hiểu sai distro backport hoặc không thấy kernel đang chạy |
| Runtime policy/admission | Chặn privileged/host access/Unconfined trái chính sách | Không tự sửa CVE trong kernel |
| Observability/SLO | Đo regression sau canary | Chỉ số green không thay thế chứng cứ lỗ hổng đã được vá |

Không tự động reboot toàn bộ node đồng thời để “chạy hết danh sách CVE”. Đối với môi trường production, phải có cơ chế batch, concurrency, PDB, checkpoint và phê duyệt phù hợp.

## 12. Ví dụ incident: kernel đã cài bản vá nhưng node vẫn báo CVE

### Tình huống A — Kernel mới chưa được boot

**Biểu hiện:** Package manager hiển thị kernel có bản sửa, nhưng kiểm kê host ghi `uname -r` là release cũ; scanner vẫn cảnh báo.

**Điều tra:**

1. So installed kernel package với active kernel.
2. Đọc advisory distro xem kernel active có nằm trong tập đã vá không.
3. Kiểm tra lịch reboot và cơ chế livepatch nếu hệ thống dùng.
4. Xác định node có đang chạy workload nhạy cảm cần drain/replace trước reboot.

**Khắc phục:** Bảo trì hoặc thay node theo quy trình. Sau đó xác minh active kernel, module/driver, CNI, seccomp, Pod health và lưu bằng chứng.

**Bài học:** Trạng thái “installed” không đồng nghĩa “effective”.

### Tình huống B — Containerd đã cập nhật nhưng kubelet báo runtime lỗi

**Biểu hiện:** Một node vừa cập nhật containerd. Node chuyển `NotReady`; Pod mới không start.

**Điều tra:**

- CRI endpoint kubelet đang dùng có khớp với socket runtime mới không?
- CRI plugin có được bật và tương thích với phiên bản Kubernetes không?
- Service containerd có chạy và log báo lỗi cấu hình/snapshotter hay không?
- Runtime binary runc/crun và thư viện liên quan có tương thích?
- Có thay đổi cgroup driver, systemd delegation hoặc quyền socket không?

**Khắc phục:** Giữ node khỏi scheduling, tránh reboot/thay toàn pool khi chưa rõ lỗi. Kiểm thử khôi phục theo runbook vendor trong canary, xác minh tạo Pod trước khi tiếp tục.

**Bài học:** Runtime upgrade phải test với kubelet và môi trường thực, không chỉ chạy `containerd --version`.

### Tình huống C — Kernel vá xong nhưng CNI eBPF bị lỗi

**Biểu hiện:** Node `Ready` nhưng một số Pod mất DNS hoặc NetworkPolicy không còn chặn egress.

**Điều tra:**

- Bản kernel mới tương thích với CNI/BPF agent và node image không?
- Log CNI/agent có lỗi load BPF, verifier, BTF, map hoặc route?
- Có khác biệt về iptables/nftables, CNI chaining, kube-proxy replacement?
- Test phân biệt Pod-to-Pod, Service, DNS, NodePort và NetworkPolicy deny có thất bại?

**Khắc phục:** Dừng batch, cô lập canary, đưa CNI/kernel về cặp version được nhà cung cấp hỗ trợ bằng đường khôi phục đã kiểm chứng. Không tuyên bố “security patch thành công” khi network isolation regression.

### Tình huống D — Cập nhật libseccomp gây lỗi startup

**Biểu hiện:** Một ứng dụng hoặc tool runtime bắt đầu thất bại syscall sau khi node được cập nhật; lỗi thể hiện `EPERM` hoặc `ENOSYS`.

**Điều tra:**

- Profile `RuntimeDefault`/`Localhost` thực sự được áp ở container nào?
- Kernel/libseccomp/runtime có thay đổi handling syscall mới không?
- Lỗi có xảy ra trên mọi node/arch không?
- Có thể tái hiện bằng image digest cũ trong staging không?

**Khắc phục:** Xác định syscall, ABI, errno và code path; chỉnh profile/binary theo khuyến nghị, test cả startup và tải. Không lập tức chọn `Unconfined` hay cấp `CAP_SYS_ADMIN`.

### Tình huống E — Autoscaler đưa node cũ trở lại

**Biểu hiện:** Đội đã thay node pool; vài ngày sau một node mới xuất hiện với kernel/runtime dễ bị ảnh hưởng.

**Điều tra:** Node được tạo bởi launch template/image ID nào? Có một node group, cấu hình pool hay IaC drift chưa cập nhật không? Node có thuộc auto-scaling group khác không?

**Khắc phục:** Cập nhật desired state ở nguồn, giới hạn image được phép, thay node sai phiên bản và thêm kiểm tra drift sau scale-out.

### Tình huống F — Scanner nhầm package do backport

**Biểu hiện:** Scanner cảnh báo một host dùng package upstream version thấp hơn fixed version, nhưng distro advisory ghi đã backport sửa lỗi.

**Điều tra:** Lấy đúng distro release, package version + release và advisory mapping. Kiểm tra phần code bị ảnh hưởng có tồn tại trong bản package hay không theo xác nhận nhà cung cấp.

**Khắc phục:** Ghi bằng chứng fixed của vendor, cập nhật nguồn dữ liệu scanner hoặc suppress có điều kiện/expiry nếu cần; không tùy tiện tắt mọi cảnh báo cho cùng package/CVE.

**Bài học:** Xử lý false positive bằng chứng cụ thể, không bằng suy đoán rằng “distro chắc đã vá”.

## 13. Giám sát và chứng cứ sau cập nhật

### 13.1. Bộ chỉ số tối thiểu

| Tín hiệu | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Node OS/kernel release | Có node nào vẫn chạy kernel bị ảnh hưởng? | Active kernel, image release, advisory |
| CRI/OCI runtime versions | Có node khác phiên bản mong muốn hoặc dùng binary cũ? | Node info + runtime/daemon inventory |
| Kubelet/node readiness | Node có vào cluster ổn định? | Node conditions, events, log |
| Container start/restart failures | Có hồi quy tạo container, seccomp, snapshotter? | Pod events, kubelet/runtime log |
| CNI/CSI health | Network/storage giữ chức năng và policy? | Test allow/deny, DNS, mount, agent metrics |
| Workload SLO | Tăng lỗi, latency, restart sau thay đổi? | Dashboard trước/sau, canary report |
| Image and addon versions | Có addon hoặc image phụ thuộc chưa cập nhật? | SBOM, deployed digest, release manifest |
| Drift | Node autoscale mới có giữ image/bản sửa yêu cầu? | IaC desired vs active inventory |
| Audit/security agents | Giám sát runtime có liên tục? | Agent health, log ingestion |

Nếu node upgrade thực hiện trong nhiều ngày, cần xem dữ liệu theo **node pool, zone và thời điểm**. Một metric trung bình toàn cluster có thể che giấu 1 node canary bị lỗi hoặc một zone mất khả năng phục vụ.

### 13.2. Mẫu bản ghi cập nhật

```text
Mã thay đổi:                   HOST-PATCH-EXAMPLE-001
Môi trường:                   <staging/production>
Node pool / kiến trúc:         <ghi rõ>
Node image cũ / mới:          <release và nguồn>
Kernel active trước / sau:    <uname -r / node inventory>
CRI / OCI runtime trước / sau:<containerd/CRI-O, runc/crun, build>
Kubelet / CNI / CSI:          <cặp phiên bản tương thích>
Advisory/CVE:                 <ID + nguồn nhà cung cấp>
Điều kiện ảnh hưởng:          <mô tả ngắn>
Bản sửa và bằng chứng:        <package release / image / advisory>
Backup / dữ liệu cục bộ:      <trạng thái và owner>
Kiểm tra trước thay đổi:      <kết quả>
Canary và tiêu chí dừng:      <kết quả>
Batch + zone + PDB:           <quy mô và kiểm soát>
Security tests:               <seccomp/capabilities/policy/kernel>
Functional/SLO tests:         <kết quả>
Rollback hoặc recovery:      <hướng và test>
Approval / owner:             <người chịu trách nhiệm>
Thời điểm hoàn tất:           <mốc theo UTC hoặc timezone rõ ràng>
Drift recheck:                <ngày / trigger tiếp theo>
```

Đây là mẫu để điền, không phải dữ liệu cụm thực tế. Tránh đưa token, password, đường dẫn secret, danh sách host nhạy cảm vào tài liệu chia sẻ rộng.

## 14. Bảng kiểm cập nhật kernel và runtime theo thực tế DevSecOps

### 14.1. Trước khi quyết định vá

- [ ] Đã xác định rõ CVE/advisory và **điều kiện ảnh hưởng**; không chỉ dựa vào CVSS hoặc upstream version.
- [ ] Đã phân loại lỗ hổng ở kernel, CRI/OCI runtime, kubelet, CNI/CSI, thư viện host, CI runner hay image ứng dụng.
- [ ] Có danh sách node/pool/kiến trúc, distro build, package release và **kernel active**.
- [ ] Có nguồn package/advisory đáng tin, đã kiểm tra distro backport và phiên bản đã sửa.
- [ ] Có owner cho node image, runtime, addon và workload, cùng ngày hoàn thành dự kiến.
- [ ] Đã đánh giá phơi nhiễm của workload không tin cậy, Pod có đặc quyền, host mount và runtime socket.
- [ ] Có biện pháp giảm thiểu tạm thời và hạn hết hiệu lực khi chưa thể vá ngay.

### 14.2. Trước khi triển khai

- [ ] Đã đọc **version-skew/compatibility** theo đúng Kubernetes, runtime, kernel, CNI/CSI, driver và distro được sử dụng.
- [ ] Có node image/gói được pin theo release/ID, không phụ thuộc “latest” không xác định.
- [ ] Có backup/restore phù hợp, đã nhận diện local PV, `emptyDir` và ứng dụng stateful.
- [ ] Có PDB, replica, capacity/headroom và kế hoạch theo zone.
- [ ] Đã chạy staging lab với đúng Pod security context, cgroups, seccomp, storage và network policy.
- [ ] Có canary batch và điều kiện dừng rõ ràng theo SLO/security.
- [ ] Có rollback/roll-forward plan, bao gồm giới hạn của downgrade.
- [ ] Đã xác định reboot, daemon restart hay node replacement cần thiết theo **advisory và vendor runbook**, không đoán.

### 14.3. Trong lúc cập nhật

- [ ] Cordon/drain thực hiện có kiểm soát; không bypass PDB hoặc xóa local state khi chưa phê duyệt.
- [ ] Chỉ thay đổi số node phù hợp với ngân sách gián đoạn.
- [ ] Theo dõi scheduler capacity, pending Pod, PDB, storage attach và DNS/CNI.
- [ ] Dừng rollout khi test bảo mật/availability fail, không cố nâng cả pool.
- [ ] Không mở `privileged`, `hostPath`, `Unconfined` hoặc quyền CRI socket để “sửa nhanh” regression chưa rõ.
- [ ] Kết quả điều tra và thay đổi config được ghi trong change record.

### 14.4. Sau khi cập nhật

- [ ] Kernel **đang chạy** và runtime **đang sử dụng** đúng bản đã vá; advisory mapping được lưu.
- [ ] Node `Ready`, kubelet/CRI/CNI/CSI và monitoring agent khỏe mạnh.
- [ ] Ứng dụng có functional tests và SLO đạt, Pod/volume phục hồi.
- [ ] Seccomp, capabilities, cgroups và NetworkPolicy đã qua kiểm thử không hồi quy.
- [ ] Desired state IaC/node pool đã cập nhật để autoscaler không sinh node cũ.
- [ ] CVE được đóng bằng **bằng chứng khắc phục**, không chỉ bằng việc đã tạo ticket.
- [ ] Có lịch/trigger đánh giá lại khi xuất hiện advisory, node image hoặc dependency mới.

## 15. Bài tập thực hành và tự đánh giá

### Bài tập 1 — Phân biệt các lớp cần vá

Hệ thống có những thông tin sau:

- `inventory-api` đã rebuild từ base image mới và ký image.
- Một node vẫn chạy kernel release cũ chưa được xác nhận đã vá.
- Containerd đã được cài bản mới nhưng kubelet vẫn báo runtime version trước đó.
- Runtime scanner không phát hiện CVE trong image ứng dụng.

**Yêu cầu:**

1. Có thể kết luận host đã an toàn không? Vì sao?
2. Cần kiểm tra thêm gì để biết containerd đang chạy phiên bản nào?
3. Rebuild image có làm thay đổi kernel shared của node không?
4. Cần những loại bằng chứng nào để đóng CVE kernel?
5. Nếu kernel package đã cài bản vá nhưng `uname -r` vẫn cũ, hành động hợp lý tiếp theo là gì?

**Gợi ý:** Bằng chứng ứng dụng, runtime và kernel phải độc lập. Tình huống containerd cần xem package, service, CRI endpoint và node image; kernel cần kiểm tra bản active và yêu cầu reboot/livepatch cụ thể.

### Bài tập 2 — Xây bảng kiểm kê phiên bản

Trong một VM Kubernetes lab, hãy thu thập bằng **lệnh đọc-only**:

```bash
uname -r
uname -m
cat /etc/os-release
containerd --version
runc --version
kubectl get nodes -o wide
kubectl get node NODE_NAME -o yaml
```

Lệnh nào không có trên máy thì ghi rõ “không có” thay vì cài công cụ tùy tiện hoặc tự đoán. Không đọc file cấu hình ngoài phạm vi được cho phép nếu đây là bài kiểm tra trên hệ thống tổ chức.

**Bảng kết quả cần điền:**

| Thành phần | Desired | Installed | Active | Nguồn/advisory | Có đủ bằng chứng fixed? |
|---|---|---|---|---|---|
| Kernel | … | … | … | … | … |
| Distro/host OS | … | … | … | … | … |
| Containerd/CRI-O | … | … | … | … | … |
| runc/crun | … | … | … | … | … |
| Kubelet | … | … | … | … | … |
| CNI/CSI | … | … | … | … | … |

**Tiêu chí:** Tách được “không có dữ liệu” với “không bị ảnh hưởng”; giải thích vì sao `kubectl get node` không thay thế advisory của distro.

### Bài tập 3 — Phân tích CVE giả định

Một advisory giả định cho OCI runtime nói lỗ hổng có thể bị khai thác bởi **image được điều khiển bởi người không tin cậy** khi runtime tạo hoặc exec process mới; có bản vá ở release đã được vendor xác nhận.

Ba môi trường:

- Môi trường A: batch nội bộ, image chỉ từ registry có kiểm soát.
- Môi trường B: CI runner xử lý branch/PR chưa được tin cậy hoàn toàn.
- Môi trường C: Kubernetes multi-tenant, tenant được deploy image riêng nhưng bị admission giới hạn.

**Yêu cầu:** Lập bảng cho mỗi môi trường: điều kiện ảnh hưởng cần xác minh, đường vào, quyền Pod/host hiện tại, mức ưu tiên, biện pháp tạm thời, cách vá, phương pháp test và chủ sở hữu.

**Gợi ý:** Không tự điền mức rủi ro “cao” chỉ vì môi trường B có CI. Phải xem khả năng attacker điều khiển image, quyền runner/runtime socket, sandbox, nguồn advisory và trạng thái mitigations. Tuy nhiên đây là yếu tố cần ưu tiên điều tra.

### Bài tập 4 — Thiết kế canary và kế hoạch rollback

Cluster có **12 worker node** chia đều 3 availability zone, phục vụ hai Deployment và một StatefulSet. Mỗi Deployment có nhiều replica nhưng StatefulSet dùng volume cần attach lại. Cần cập nhật node image để khắc phục CVE kernel.

Hãy đề xuất:

1. Dữ liệu cần khảo sát trước drain: replica count, PDB, zone spread, capacity, local volume và node affinity.
2. Quy mô canary nhỏ nhất có ý nghĩa và ngưỡng dừng.
3. Thứ tự kiểm thử ở canary: kernel active, runtime, DNS, NetworkPolicy allow/deny, volume, seccomp, application SLO.
4. Điều kiện mở rộng rollout theo batch và ảnh hưởng tới từng zone.
5. Phương án khôi phục khi kernel tương thích với runtime nhưng CSI không attach được volume.
6. Cách cập nhật desired image của node pool để autoscaler không tạo lại node lỗi.

**Gợi ý:** Không đưa ra cố định “mỗi đợt ba node” khi chưa biết replica/PDB và topology. Chọn batch từ ngân sách gián đoạn thực và kiểm tra trước mỗi đợt.

### Bài tập 5 — Nhận diện câu khẳng định sai

Hãy đánh giá và giải thích từng câu:

1. “Image đã được scan sạch thì kernel của node không thể bị khai thác.”
2. “Cài kernel mới thành công là đủ, không cần kiểm tra `uname -r`.”
3. “Containerd có version mới nghĩa là runc chắc chắn mới.”
4. “Node `Ready` đồng nghĩa NetworkPolicy, CSI và seccomp còn hoạt động chính xác.”
5. “Nếu scanner báo CVE trên upstream version, mọi distro package cùng upstream version đều chưa vá.”
6. “`kubectl cordon` sẽ tự dừng các Pod đang chạy.”
7. “`kubectl drain` có thể bỏ qua PDB để nhanh hơn mà không ảnh hưởng availability.”
8. “Rollback kernel/runtime luôn có thể bằng cách cài lại package cũ.”
9. “Đã nâng tất cả node là xong, không cần cập nhật cấu hình autoscaler.”
10. “Livepatch luôn thay thế hoàn toàn việc reboot và update node image.”

**Đáp án định hướng:** Cả mười câu đều **không đúng nếu coi là khẳng định chung**. Người học cần giải thích phạm vi hiệu lực, nguồn dữ liệu và các điều kiện ngoại lệ của từng câu.

### Bài tập 6 — Incident tabletop

Sau một bản cập nhật Linux kernel, canary node `Ready` nhưng lưu lượng Pod → database tăng timeout. Một kỹ sư đề nghị tắt NetworkPolicy và nâng `CAP_NET_ADMIN` cho Pod ứng dụng để “kiểm tra nhanh”.

Hãy viết playbook gồm:

1. Quyết định **dừng batch** dựa trên SLO và test.
2. Thu thập kernel active, runtime/CNI version và log thay đổi.
3. Phân biệt DNS failure, route/service failure, NetworkPolicy deny, TLS/database refusal.
4. Kiểm thử một luồng allow và một luồng deny từ **đúng Pod/network namespace**.
5. Kiểm tra CNI/kernel compatibility, conntrack, dataplane hoặc module liên quan.
6. Khôi phục theo cặp phiên bản đã được phê duyệt; không mở quyền ứng dụng ngoài yêu cầu.
7. Ghi nguyên nhân, bằng chứng và tiêu chí tiếp tục canary.

**Gợi ý:** Không dùng việc bỏ NetworkPolicy làm giải pháp production. Cần điều tra trên node/canary hoặc môi trường staging để tránh mở rộng đường di chuyển ngang của attacker.

### Bài tập 7 — Tình huống hai loại SBOM

Một tổ chức có **SBOM image ứng dụng** nhưng không có inventory OS/node packages. Đội bảo mật thấy CVE ảnh hưởng đến `libseccomp` và một CVE khác ảnh hưởng đến thư viện nằm trong image Python.

Hãy thiết kế bảng:

| Lỗ hổng | Thành phần dùng ở đâu? | Chủ sở hữu | Bản vá nằm ở đâu? | Cần recreate/reboot? | Bằng chứng |
|---|---|---|---|---|---|
| libseccomp/runtime của node | … | … | … | … | … |
| Thư viện Python trong image | … | … | … | … | … |

**Gợi ý:** Không tự mặc định mọi libseccomp CVE đều cần reboot; phải theo advisory và cấu hình runtime cụ thể. Image Python có thể phải rebuild/redeploy ngay cả khi host không đổi.

## 16. Quy tắc ghi nhớ và tiêu chí hoàn thành

Một người học được xem là nắm bài khi có thể:

- Vẽ rõ ranh giới **container image ↔ OCI/CRI runtime ↔ host kernel**.
- Tách bản package **đã cài** khỏi binary/kernel **đang chạy**.
- Nêu được bằng chứng cần thiết để kết luận một **CVE cụ thể** đã được sửa trên distro/node image.
- Nhận diện compatibility giữa kubelet, CRI, OCI runtime, CNI/CSI, systemd, cgroups, seccomp và kernel.
- Giải thích vì sao việc cập nhật một phần có thể gây security regression ở phần khác.
- Lập kế hoạch canary với PDB, topology, volume, capacity và SLO gates.
- Thực hiện đúng các bước **quan sát read-only** mà không tùy ý cấp quyền host hay sửa cấu hình production.
- Đề xuất rollback/roll-forward theo chính sách vendor, biết rằng downgrade không phải lúc nào được hỗ trợ.
- Xác minh cả **phiên bản đã vá** và **chức năng bảo mật vẫn hoạt động**, đặc biệt network policy/LSM/seccomp.
- Quản lý desired state node pool/CI runner để lỗi không quay trở lại sau scale-out.

## Tài liệu tham khảo

- [Kubernetes — Upgrading a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/cluster-upgrade/): kế hoạch nâng cluster và node.
- [Kubernetes — Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/): giới hạn tương thích giữa các thành phần Kubernetes.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): ý nghĩa cordon, drain, eviction, DaemonSet và dữ liệu cục bộ.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruption và PodDisruptionBudget.
- [Kubernetes — Node Status](https://kubernetes.io/docs/reference/node/node-status/): Node conditions và thông tin do node báo.
- [Kubernetes — Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/): CRI, cgroup driver và yêu cầu runtime.
- [containerd — Project documentation](https://containerd.io/docs/): quản lý container runtime và các thành phần liên quan.
- [CRI-O — Project repository](https://github.com/cri-o/cri-o): runtime phục vụ Kubernetes CRI.
- [runc — OCI runtime repository](https://github.com/opencontainers/runc): OCI runtime, release và thông báo bảo mật.
- [Linux kernel — Documentation](https://docs.kernel.org/): kernel API, các cơ chế bảo mật và tài liệu vận hành.
- [Linux kernel — CVE handling](https://docs.kernel.org/process/cve.html): quy trình xử lý CVE và tra cứu thông tin từ dự án kernel; đối chiếu thêm advisory của distro đang dùng.
- [Ubuntu Security Notices](https://ubuntu.com/security/notices): ví dụ nguồn advisory cho package thuộc Ubuntu.
- [Debian Security Tracker](https://security-tracker.debian.org/tracker/): ví dụ ánh xạ CVE theo bản phân phối Debian.
- [Red Hat Security Advisories](https://access.redhat.com/security/security-updates/): ví dụ nguồn đánh giá CVE/backport trong hệ sinh thái RHEL.
- [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): tham khảo về tình trạng khai thác đã biết, cần kết hợp đánh giá phơi nhiễm thực tế.

**Thông điệp cốt lõi:** Cập nhật kernel và container runtime không phải thao tác “nâng phiên bản để hết cảnh báo”. Quy trình đáng tin cậy gồm **kiểm kê đúng nơi lỗ hổng tồn tại, chọn bản vá được nhà cung cấp xác nhận, bảo đảm compatibility, triển khai theo batch có khả năng phục hồi, kiểm tra phiên bản thực sự đang chạy và kiểm chứng các ranh giới bảo mật vẫn hiệu lực**. Khi vòng đời host và vòng đời image được quản trị song song, mô hình bảo vệ container mới có thể giảm rủi ro xuyên suốt từ build đến runtime.
