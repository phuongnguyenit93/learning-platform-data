# CRI, containerd, CRI-O và trách nhiệm vận hành

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Ranh giới Kubernetes  
> **Trọng tâm:** Phân định rõ Kubernetes, kubelet, Container Runtime Interface (CRI), containerd, CRI-O, OCI runtime, CNI/CSI và trách nhiệm bảo mật trong vận hành node/container.

## 1. Mục tiêu học tập và tình huống mở đầu

Sau khi hoàn thành bài, người học có thể:

1. Giải thích **CRI là một giao diện**, không phải một daemon runtime; chỉ ra các thành phần thực hiện thao tác tạo Pod sandbox, quản lý image và khởi chạy container.
2. Mô tả luồng **Kubernetes API → kubelet → CRI → containerd/CRI-O → OCI runtime → Linux kernel**, đồng thời phân biệt CNI (mạng) và CSI (lưu trữ).
3. So sánh containerd và CRI-O theo mục đích, phạm vi tích hợp, công cụ vận hành, logging, image store và giới hạn trách nhiệm.
4. Đọc các dấu hiệu thực tế từ `Node.status.nodeInfo.containerRuntimeVersion`, Pod status, Kubernetes Events và công cụ CRI mà không suy đoán runtime từ Docker CLI.
5. Nhận diện nguy cơ rò quyền từ **CRI/runtime socket**, Pod privileged/hostPath, cấu hình sandbox, image cache, seccomp, user namespaces và host-level service.
6. Lập runbook cho lỗi image pull, sandbox creation, runtime not ready, networking và disk pressure; phân loại tác động của lỗi runtime khác lỗi ứng dụng.
7. Thực hành kiểm tra **chỉ đọc** tại cluster lab, kiểm tra runtime từ node được cấp quyền và diễn tập bảo trì hoặc sự cố runtime; lập checklist vận hành.

**Tình huống:** Một Deployment trước đó chạy ổn định bỗng xuất hiện các Pod ở trạng thái `ContainerCreating`; vài Pod khác báo `FailedCreatePodSandBox`, trong khi image đã có trên registry và chữ ký image hợp lệ. Một nhóm lập tức nghi Docker bị lỗi và chạy `docker ps` trên node. Nhưng node thực tế báo `containerd://...`, kubelet sử dụng CRI endpoint của containerd. Nếu không hiểu ranh giới, nhóm có thể can thiệp sai daemon, xóa image cache hoặc restart runtime làm tăng phạm vi sự cố.

Bài học này tập trung vào **ai chịu trách nhiệm ở mỗi lớp**, cách thu bằng chứng và cách thay đổi có kiểm soát. Nội dung gắn với mục tiêu của module: bảo vệ image, registry, secrets, Pod policy, quyền Linux, runtime monitoring và ứng phó sự cố.

## 2. Bức tranh tổng thể: Kubernetes không trực tiếp chạy lệnh runc

### 2.1. Luồng điều khiển và luồng thực thi

```mermaid
flowchart TD
    DEV["Người triển khai / GitOps"] --> API["Kubernetes API server"]
    API --> SCH["Scheduler / Controllers"]
    API --> KUB["Kubelet trên từng node"]
    SCH --> API
    KUB -->|"CRI gRPC: RuntimeService + ImageService"| CRI["CRI implementation"]
    CRI --> CON["containerd hoặc CRI-O"]
    CON -->|"OCI runtime spec"| LOW["runc / crun / runtime handler khác"]
    LOW --> KER["Linux kernel: namespaces / cgroups / LSM"]
    CON --> CNI["CNI plugin + network setup"]
    CNI --> NET["Pod networking"]
    CON --> STORE["Image content + snapshots / storage backend"]
    API --> CSI["CSI controllers / node plugin"]
    CSI --> VOL["Persistent volumes"]
    KUB --> LOG["Container log handling + Pod status"]
```

Sơ đồ là **mô hình trách nhiệm**, không khẳng định mọi lời gọi phải đi qua đúng một tiến trình riêng. Ví dụ containerd triển khai CRI thông qua thành phần/plugin tích hợp; CRI-O được thiết kế chuyên cung cấp CRI; chi tiết shim, runtime handler, CNI invocation và sandbox khác nhau theo phiên bản/distro.

**Hai con đường riêng biệt:**

- **Control plane:** API server nhận trạng thái mong muốn; scheduler chọn node; kubelet quan sát các Pod được giao và chủ động làm cho runtime gần trạng thái đó.
- **Execution plane:** kubelet gọi CRI trên node, runtime chuẩn bị image, sandbox, network namespace và các container thông qua OCI runtime/kernel.

Kubernetes không cần trực tiếp gọi `runc create` hay biết chi tiết cách runtime bố trí snapshotter cho từng image.

### 2.2. Đừng trộn API, interface và implementation

| Thành phần | Bản chất | Chức năng chính | Không phải |
|---|---|---|---|
| **Kubernetes API server** | API/control plane | Lưu nhận/cho phép khai báo Pod và resource | Công cụ trực tiếp gọi OCI runtime trên node |
| **Scheduler** | Bộ phân lịch | Chọn node thích hợp cho Pod chưa được gán | Runtime tạo container |
| **Kubelet** | Node agent | Đồng bộ trạng thái Pod; gọi CRI, theo dõi health, volume/network lifecycle | OCI runtime độc lập |
| **CRI** | **gRPC API contract** | Giao diện Kubernetes ↔ runtime cho image, Pod sandbox và container | Một daemon kiểu Docker |
| **containerd** | Container runtime cấp cao | Quản lý image, content, container tasks/shims; hỗ trợ CRI khi được cấu hình | Chỉ dành cho Kubernetes |
| **CRI-O** | CRI-oriented runtime daemon | Triển khai CRI cho Kubernetes, quản lý image/containers/sandbox | Docker Engine |
| **OCI runtime** | Thành phần thực thi container | Tạo/khởi chạy process theo OCI Runtime Specification | Registry hoặc Kubernetes API |
| **CNI** | Plugin API/triển khai mạng | Thiết lập Pod network và IP/routes theo CNI stack | CRI hoặc CSI |
| **CSI** | Interface/storage driver | Tích hợp persistent storage cho Kubernetes | OCI image store |
| **Registry** | OCI Distribution service | Phân phối manifests/layers/signature artifacts | Scheduler hoặc Pod sandbox |

Một hệ thống **có thể** dùng containerd cho Kubernetes và đồng thời chạy workloads khác qua các API khác. Một hệ thống **cũng có thể** dùng CRI-O vì muốn phạm vi runtime chuyên biệt cho Kubernetes. Không suy “cùng một cluster phải có cả hai runtime”.

## 3. CRI thực sự là gì?

### 3.1. Giao diện gRPC giữa kubelet và runtime

**Container Runtime Interface (CRI)** là bộ giao diện được định nghĩa trong Kubernetes, cho phép kubelet gọi runtime mà không phụ thuộc một sản phẩm runtime duy nhất. Giao diện thường gồm:

- **RuntimeService:** thao tác Pod sandbox và container (tạo, khởi động, dừng, xóa, đọc status, liệt kê, runtime configuration, exec/attach/port-forward qua cơ chế hỗ trợ).
- **ImageService:** lấy image, liệt kê, kiểm tra trạng thái image và xóa image theo phạm vi API.

Ví dụ các lời gọi mang tính khái niệm:

```text
Kubelet                        CRI Runtime
   | -- PullImage(image) ---------> |
   | <- image reference/status --- |
   | -- RunPodSandbox(config) ----> |
   | <- sandbox ID -------------- |
   | -- CreateContainer(...) ----> |
   | <- container ID ----------- |
   | -- StartContainer(ID) -----> |
   | -- ContainerStatus(ID) ----> |
   | <- status ----------------- |
```

Đây không phải lệnh có thể dán trực tiếp vào terminal; chúng mô tả phương thức trong CRI. Version negotiation, thông tin runtime handler và cấu trúc protobuf tùy Kubernetes/CRI version được hỗ trợ.

**Điểm kiểm soát:** Kubelet dùng **runtime endpoint trên node** (thường là Unix socket). Ai có quyền điều khiển runtime socket có thể có khả năng thực hiện hành động quản lý container với phạm vi đặc quyền rất lớn. Đó không phải “socket chỉ đọc log”.

### 3.2. Pod sandbox là gì?

Kubelet thông qua CRI yêu cầu một **Pod sandbox** để duy trì môi trường chia sẻ cho Pod, đặc biệt là mạng. Trong nhiều triển khai Linux phổ biến, sandbox liên quan tới một **pause/infra container** giữ network namespace (và các namespace chia sẻ theo cấu hình). Kubelet sau đó tạo các ứng dụng container gắn với sandbox.

Luồng chuẩn một Pod thường có:

1. PodSpec đã được scheduler gán node.
2. Kubelet đảm bảo volume/network và yêu cầu runtime chuẩn bị sandbox.
3. Runtime phối hợp thiết lập mạng thông qua CNI stack và sandbox.
4. Runtime chuẩn bị image và tạo container theo cấu hình OCI.
5. OCI runtime khởi chạy process; container shim/runtime theo dõi vòng đời.
6. Kubelet thu status, xử lý probes/restarts và gửi tình trạng về API server.

**Chú ý:** Thứ tự chính xác của các bước network, volume và image pull có thể xen kẽ, phụ thuộc runtime, kubelet và plugin. Không suy rằng mọi lỗi `ContainerCreating` đều do CNI hoặc pause image.

### 3.3. CRI không đảm bảo các tính năng ứng dụng

CRI chuẩn hóa các thao tác lifecycle, **không tự bảo đảm**:

- Registry có image đã được ký, SBOM và provenance phù hợp.
- Image đạt chính sách lỗ hổng hoặc không chứa secrets.
- Pod có Linux capabilities tối thiểu, seccomp/SELinux/AppArmor đúng.
- CNI đang enforce NetworkPolicy hoặc mọi địa chỉ metadata bị chặn.
- Persistent volumes đã được mã hóa, backup hoặc có CSI driver an toàn.
- Audit/telemetry đủ để xác định ai đã thay đổi ứng dụng.

Những việc đó đòi hỏi **admission policy, image verification, IAM, runtime configuration, cloud/storage/network controls và giám sát**. Runtime thực thi cấu hình trong phạm vi khả năng của nó; quyền cho phép cấu hình đó xuất phát từ nhiều lớp phía trên.

## 4. containerd: chức năng và phạm vi tích hợp

### 4.1. Các thành phần của containerd

containerd là runtime cấp cao dùng để quản lý image, content, snapshots và container tasks. Trên node Kubernetes có containerd CRI support:

- **CRI implementation/integration:** nhận các lời gọi từ kubelet.
- **Content store/image metadata:** lưu manifests, configs, layers và các tham chiếu liên quan.
- **Snapshotter:** chuẩn bị filesystem cho container (ví dụ overlayfs; driver khác tùy host).
- **Containerd shim:** theo dõi tác vụ container và cách tương tác với OCI runtime; thiết kế giúp tách một số vòng đời process khỏi daemon.
- **OCI runtime:** thường `runc`, cũng có thể `crun` hoặc handler khác nếu cấu hình hỗ trợ.
- **CNI plugin/config:** thiết lập networking Pod theo tích hợp CRI/runtime với CNI ở node.

```mermaid
flowchart LR
    K["kubelet CRI client"] --> S["containerd CRI integration"]
    S --> I["Image/content store"]
    S --> SN["Snapshotter"]
    S --> SH["containerd shim"]
    SH --> R["OCI runtime: runc/crun"]
    R --> P["Container process"]
    S --> N["CNI plugin / Pod sandbox"]
```

Chi tiết plugin, namespace, config và API có thể thay đổi đáng kể giữa containerd major releases. **Không copy nguyên cấu hình một phiên bản sang phiên bản khác** mà không xem tài liệu/runtime vendor tương ứng.

### 4.2. Cần phân biệt công cụ

| Công cụ | Mục đích | Khuyến nghị |
|---|---|---|
| `crictl` | Công cụ client cho **CRI**, phù hợp điều tra kubelet-facing behavior | Ưu tiên khi điều tra Kubernetes runtime từ node lab |
| `ctr` | Công cụ quản trị/debug **containerd API** ở cấp thấp | Chỉ dùng khi hiểu containerd; không thay việc vận hành Pod qua Kubernetes |
| `nerdctl` | CLI phong cách Docker cho containerd, hỗ trợ namespaces và CNI theo cách của công cụ | Dùng cho môi trường đã được thiết kế, không điều khiển Pod production tùy tiện |
| `kubectl` | Quản lý Kubernetes API và trạng thái Pod/Node | Nguồn quan sát đầu tiên cho đa số sự cố K8s |
| `docker` | CLI cho Docker Engine | Không phải client CRI mặc định của node containerd |

Trong containerd, các đối tượng Kubernetes thường nằm trong namespace containerd có tên `k8s.io`, nhưng đây là **namespace của containerd**, **không phải Kubernetes namespace** trong Pod metadata. `ctr -n k8s.io ...` vẫn không tương đương thao tác qua kubelet/Kubernetes, và không nên dùng để xóa container/image của Pod đang chạy.

### 4.3. Đường socket và file cấu hình (chỉ là ví dụ)

Một triển khai Linux có thể dùng CRI endpoint dạng:

```text
unix:///run/containerd/containerd.sock
```

Cấu hình thường nằm trong khu vực như `/etc/containerd/`, service quản lý qua systemd tên `containerd`, dữ liệu runtime/snapshot nằm dưới vị trí do distribution cấu hình. **Những đường dẫn này không phải hợp đồng cố định**: Kubernetes distro, phiên bản containerd, rootless/runtime bundle và managed node có thể dùng đường dẫn khác.

Không kết luận một socket tồn tại nghĩa kubelet đang sử dụng nó; kiểm tra **Node.status**, cấu hình kubelet được quản lý và runtime endpoint thực tế từ tài liệu hạ tầng.

## 5. CRI-O: runtime chuyên biệt cho Kubernetes

### 5.1. Vị trí trong kiến trúc

**CRI-O** được phát triển với phạm vi tập trung vào Kubernetes và CRI. Nó nhận yêu cầu từ kubelet, quản lý image/container và sử dụng các công nghệ OCI runtime và thư viện storage/network phù hợp với bản phân phối.

Sơ đồ đơn giản:

```text
Kubelet
   -> CRI gRPC
      -> CRI-O daemon
         -> OCI runtime (runc/crun/handler hỗ trợ)
         -> Container/storage/image management
         -> CNI network setup
         -> Container process trên Linux kernel
```

CRI-O không phải “phiên bản Docker nhẹ”, cũng không phải bản thân `runc`. Một số cluster chọn CRI-O để tích hợp hệ sinh thái và vòng đời Kubernetes theo bản phân phối.

### 5.2. Ví dụ đường dẫn và công cụ

CRI-O thường dùng socket dạng:

```text
unix:///run/crio/crio.sock
```

Service tên `crio` thường xuất hiện trong systemd. Nhưng đường dẫn, file cấu hình, storage driver, image policy và cài đặt hệ điều hành **phụ thuộc distribution và cách cluster được quản trị**. Với node managed, kiểm tra cách nhà cung cấp expose runtime và quyền bảo trì; không tùy tiện sửa file service.

Công cụ `crictl` làm việc qua CRI với cả containerd lẫn CRI-O, giúp operator giữ một quy trình chẩn đoán thống nhất. Với CRI-O, `ctr` không phải công cụ quản trị của daemon đó.

### 5.3. So sánh containerd và CRI-O

| Khía cạnh | containerd | CRI-O |
|---|---|---|
| Phạm vi | Runtime cấp cao đa mục đích, có tích hợp CRI | Thiết kế trọng tâm CRI/Kubernetes |
| Giao tiếp kubelet | CRI implementation được cấu hình | CRI là giao diện chính |
| OCI runtime | runc/crun hoặc handler hỗ trợ | runc/crun hoặc handler hỗ trợ |
| Image/snapshot/storage | Content store và snapshotter của containerd | Image/storage stack phù hợp CRI-O |
| Công cụ cơ bản trên node | `crictl`, và `ctr` cho debug containerd có kiểm soát | `crictl`; công cụ host/distribution khác tùy cài đặt |
| Mạng Pod | CNI stack, phụ thuộc tích hợp/version | CNI stack, phụ thuộc tích hợp/version |
| Bảo mật Linux | Namespace, cgroups, seccomp, LSM, capabilities theo cấu hình | Cùng nền tảng kernel/OCI, khác khả năng triển khai cụ thể |
| Cập nhật | Phụ thuộc node image, containerd version và compatibility | Phụ thuộc release CRI-O phù hợp Kubernetes/distro |
| Tự động ký/scan image? | **Không mặc nhiên** | **Không mặc nhiên** |

Không có kết luận “CRI-O an toàn hơn containerd” hoặc ngược lại chỉ dựa trên tên runtime. Cần đánh giá **cấu hình, patch level, image policy, host kernel, network/storage stack, IAM và vận hành**.

## 6. Docker Engine, dockershim và CRI

### 6.1. Vì sao Docker CLI không chứng minh runtime K8s?

Docker Engine thường sử dụng containerd ở các lớp bên dưới trong kiến trúc hiện đại, nhưng **Docker Engine API không phải CRI**. Kubernetes từng có thành phần dockershim trong kubelet để tích hợp Docker Engine. Từ Kubernetes **v1.24**, dockershim tích hợp đã bị loại bỏ.

Nếu cần Docker Engine làm runtime cho Kubernetes hiện đại, có giải pháp adapter **cri-dockerd** ở ngoài kubelet; đó là một sự lựa chọn tích hợp đặc thù, không phải mặc định chung.

Vì vậy:

- Node báo `containerd://...`: trước tiên kiểm tra kubelet ↔ containerd CRI.
- Node báo `cri-o://...`: trước tiên kiểm tra kubelet ↔ CRI-O.
- Không lấy kết quả `docker ps` để kết luận chắc chắn Kubernetes Pod không tồn tại.
- Việc laptop developer chạy Docker Desktop **không** cho biết production node chạy runtime nào.
- Có thể build image bằng Docker/BuildKit rồi chạy trên CRI-O/containerd nếu image format và policy tương thích; **builder không quyết định runtime của node**.

### 6.2. Điều không nên làm khi đổi runtime

Không thay runtime bằng cách chỉ cài daemon mới rồi restart kubelet. Phải xem:

1. CRI API version và compatibility với kubelet/Kubernetes.
2. Image format, storage backend, runtime handler và registry trust/config.
3. CNI plugins, Pod sandbox image, network teardown/recreate.
4. cgroup driver và cgroup v1/v2 support; tương thích systemd/kernel.
5. Seccomp/SELinux/AppArmor, capabilities và RuntimeClass handlers.
6. Node bootstrap/service flags, monitoring, log paths, disk quotas.
7. Upgrade/drain/rollback, workload state và PDB/DaemonSet.
8. Ranh giới IAM, root privileges và quản trị socket.

Chuyển runtime **không phải** một thay đổi vô hại tương đương đổi binary client.

## 7. OCI runtime: runc/crun và khác biệt với CRI

### 7.1. OCI Runtime Specification

OCI Runtime Specification mô tả cách khởi tạo và quản lý container process từ một **OCI runtime bundle/configuration**. `runc` và `crun` là những triển khai phổ biến của tầng thấp; chúng phối hợp với kernel Linux để thiết lập namespaces, cgroups, root filesystem, capabilities, security profiles và tiến trình.

Các lớp:

```text
Kubernetes PodSpec
    ↓  kubelet dịch yêu cầu thành CRI
CRI CreateContainer / StartContainer
    ↓  containerd hoặc CRI-O xử lý
OCI config / runtime handler
    ↓  runc hoặc crun
Linux process trong namespaces/cgroups
```

**Không phải tất cả thuộc tính PodSpec map một-một vào OCI config**, vì một số thuộc về networking/volumes/admission hoặc chính sách riêng Kubernetes. Runtime triển khai việc áp cấu hình theo kernel/platform hỗ trợ.

### 7.2. RuntimeClass và lựa chọn handler

Kubernetes có đối tượng `RuntimeClass` để Pod chọn một **runtime handler** đã được cấu hình tương ứng trên node. Handler có thể trỏ tới cách sandbox/OCI runtime khác, ví dụ triển khai có cách cách ly riêng, nhưng:

- Tên RuntimeClass không tự cài runtime vào node.
- Mọi node được scheduler chọn phải hỗ trợ handler đó hoặc có scheduling/overhead phù hợp.
- RuntimeClass **không tự làm Pod an toàn**; vẫn cần Pod policy, IAM, egress, storage và image trust.
- Sandbox đặc biệt như gVisor/Kata Containers có mô hình và giới hạn tương thích khác; không suy rằng chúng luôn là `runc` được đổi tên.
- Khi dùng runtime đặc biệt, cần kiểm thử syscall, network, storage, logs, performance và observability.

Ví dụ manifest logic:

```yaml
# Chỉ là cấu trúc tham chiếu: handler phải tồn tại trên node lab.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: restricted-sandbox-example
handler: sandbox-handler-provided-by-platform
```

Không triển khai nguyên bản vì handler này là placeholder. RuntimeClass và CRI handler yêu cầu cấu hình operator/vendor phù hợp.

## 8. Pod lifecycle: trách nhiệm của kubelet so với runtime

### 8.1. Phân vai theo từng bước

| Bước | Thành phần chịu trách nhiệm chính | Kiểm tra an toàn |
|---|---|---|
| Nhận PodSpec và admission | API server/admission controllers | Chính sách namespace, Pod Security, image policy |
| Chọn node | Scheduler | Node selectors/affinity, taints, tài nguyên và trust zone |
| Duy trì Pod trên node | Kubelet | Trạng thái mong muốn, probes, lifecycle và node reporting |
| Lấy image | Kubelet qua CRI/ImageService, runtime/registry | Image reference, registry auth, certificate/trust |
| Tạo sandbox | Kubelet qua CRI/RuntimeService | Sandbox, namespace, CNI, pause image khi áp dụng |
| Tạo container | Runtime + OCI runtime | UID/GID, caps, seccomp, mount, cgroups |
| Cấp mạng Pod | Runtime/CNI stack và node networking | Routes, NetworkPolicy enforcement, egress |
| Cấp volume | Kubelet + volume plugins/CSI node driver + runtime mount | HostPath/PVC/Secret, access mode, permissions |
| Log application stdout/stderr | Container runtime ghi log theo CRI convention; kubelet expose và quản lý lifecycle/rotation | Bảo vệ dữ liệu log, retention, disk |
| Trạng thái container và restarts | Kubelet quan sát runtime và áp policy restart | Phân biệt crash app với lỗi runtime |
| Xóa/GC tài nguyên | Kubelet policies + runtime execution | Disk quota, retention và tránh xóa thủ công trái phép |

### 8.2. CNI và CSI là các trục riêng

**CNI:** cho phép cấu hình interface/IP/routes/network của Pod, thường thông qua CNI plugin trong node stack. CNI plugin có thể bị lỗi dù CRI/runtime vẫn trả lời API. Mặt khác, `NetworkPolicy` chỉ được enforce khi network plugin hỗ trợ. CRI **không tự chặn mọi egress hay SSRF**.

**CSI:** hỗ trợ provisioning/attach/mount persistent volumes. Một Pod có PVC mount lỗi có thể kẹt tạo container dù containerd/CRI-O hoạt động. Với `hostPath`, quyền filesystem của node còn được kiểm tra riêng; runtime không tự biến mount RW thành RO.

Không trộn: **CRI để quản lý container/sandbox, CNI để tích hợp mạng, CSI để tích hợp storage**.

### 8.3. Image pull và provenance

Trước khi chạy, kubelet/runtime phải có image tương ứng. Registry credentials có thể được truyền qua CRI ImageService khi pull, và runtime có thể cache image. Tuy nhiên:

- Registry có thể kiểm tra quyền pull nhưng không tự quyết định image được phép deploy vào namespace.
- Image đã ký vẫn có thể chứa CVE, secrets, mã độc hoặc cấu hình runtime quá quyền.
- Container runtime mặc định không thay thế **Sigstore/Cosign verification, SBOM/vulnerability policy hoặc admission controller**.
- Tag có thể đổi; cần ghi nhận digest đã chạy, nhất là với multi-platform index và manifest digest.
- Mất registry network, TLS trust, rate limits hoặc auth là lỗi khác với runtime process crash.

Kubernetes Pod status `imageID` giúp đối chiếu image thực chạy nhưng định dạng/cấp digest có thể khác OCI index digest; so sánh đúng index/platform.

## 9. Giới hạn bảo mật: PodSpec không đồng nghĩa quyền kernel thực tế

### 9.1. Các cấu hình nhiều lớp

| Kiểm soát | Nơi khai báo hoặc thực thi | Cần quan sát thực tế |
|---|---|---|
| `runAsUser/runAsGroup/runAsNonRoot` | Pod/container securityContext; kubelet/runtime thực hiện | UID/GID process và supplementary groups |
| `allowPrivilegeEscalation: false` | Container securityContext → no-new-privileges khi hỗ trợ | `NoNewPrivs` và đường đặc quyền |
| `capabilities.drop: ["ALL"]` | Container securityContext → OCI process config | `CapEff`, caps bổ sung |
| `seccompProfile.type: RuntimeDefault` | Pod/container securityContext → runtime/kernel profile | Profile thực được áp, syscall behavior |
| AppArmor/SELinux | Policy host + Pod/runtime config | LSM labels, audit denials |
| `readOnlyRootFilesystem: true` | Container runtime rootfs mount | Khả năng ghi rootfs và các volume mount riêng |
| `hostPath` readOnly | Kubernetes volumeMount + runtime mounts | Mount flags và quyền đọc/ghi host |
| NetworkPolicy | Kubernetes API + CNI plugin | L3/L4 enforcement thực tế |
| Registry signature/provenance | CI/release/admission | Quyết định policy cho image digest |
| RuntimeClass | PodSpec + node CRI handler | Handler tồn tại và Pod thực dùng đúng |

**Nguyên tắc:** audit cấu hình là điều kiện cần, không đủ. Kết luận “container đã bị cô lập” phải dựa trên **PodSpec, runtime/node configuration, process/host telemetry và negative tests** tại môi trường được phép.

### 9.2. Cgroup driver và tài nguyên

Kubernetes/kubelet và runtime cần có cấu hình cgroups tương thích. Khi cấu hình driver lệch hoặc nâng cấp không phối hợp, Pod có thể khởi động lỗi, cgroup management sai hoặc node không ổn định.

- Trên Linux dùng systemd, nhiều triển khai ưu tiên **systemd cgroup driver** theo tài liệu Kubernetes/runtime.
- Cgroup v1/v2 và kernel/systemd phải nằm trong ma trận tương thích của bản phân phối.
- CPU/memory limits ở PodSpec có hiệu lực thông qua kubelet/runtime/kernel; OOM có thể do giới hạn container hoặc áp lực node.
- Không sửa cgroup driver production qua config file rồi restart toàn bộ node nếu chưa có thử nghiệm, drain và rollback.

### 9.3. Runtime socket là tài sản nhạy cảm

Ví dụ endpoint trên Linux có thể là `/run/containerd/containerd.sock` hoặc `/run/crio/crio.sock`. Nếu Pod mount socket hoặc người dùng không được ủy quyền có quyền gửi lệnh tới nó, họ có thể quản lý container/images và có thể tác động lớn tới host/node.

**Sai lầm:** cho ứng dụng một runtime socket chỉ đọc qua `hostPath.readOnly: true` rồi cho rằng nó chỉ có quyền inspect. Unix socket nhận request API; mount RO không áp **read-only semantic** lên các phương thức API.

Kiểm soát:

- Không mount runtime socket vào workload ứng dụng.
- Chỉ cấp quyền node/root cho quản trị viên/agent được phê duyệt, có audit và lifecycle.
- Tách API quản trị hẹp qua proxy/agent nếu cần thu thập telemetry; không cấp toàn bộ socket.
- Giữ kubelet/runtime services được patch, quản lý SELinux/AppArmor và host filesystem permission.
- Bảo vệ cấu hình registry credentials, node certificates và image cache.
- Không chạy `crictl rm/rmp/rmi` trên node production để “dọn nhanh” khi chưa hiểu kubelet reconciliation.

## 10. Log, metrics và bằng chứng khi gặp lỗi runtime

### 10.1. Các nguồn log khác nhau

| Nguồn | Có thể trả lời | Giới hạn |
|---|---|---|
| Kubernetes Events | Pod pull, sandbox create, mount hoặc scheduling failed? | Events có retention ngắn; lý do có thể tổng quát |
| `kubectl describe pod` | Image, trạng thái, events, probes, node | Không phải log daemon runtime đầy đủ |
| `kubectl logs` | Stdout/stderr ứng dụng được runtime ghi và kubelet expose | App chưa start có thể không có log |
| Kubelet service log | Kubelet gọi CRI, image/mount/Pod reconciliation | Có thể chứa metadata nhạy cảm |
| containerd/CRI-O service log | CRI request errors, image/snapshot/runtime issues | Cần quyền node và log redaction |
| CNI log | Sandbox network setup/IP allocation errors | Log riêng plugin; không nằm hết trong CRI log |
| CSI log | Mount/provision/attach volume errors | Lỗi storage khác runtime |
| Host kernel/audit log | OOM, cgroups, SELinux/AppArmor, filesystem | Cần tương quan PID/container/Pod |
| Kubernetes API audit | Ai thay PodSpec/permission | Không ghi từng CRI call hoặc container syscall |

**Ranh giới dữ liệu:** log CRI/runtime và kết quả `inspect` có thể lộ imagePullSecrets references, container env, host paths, registry endpoints hoặc thông tin nội bộ. Không sao chép nguyên output node vào ticket công khai. Redact trước khi chia sẻ.

### 10.2. CRI logging và rotation

Kubernetes thường dùng định dạng log container theo CRI convention cho stdout/stderr (timestamp, stream, flag và nội dung dòng). Kubelet expose log qua Kubernetes API và có cấu hình liên quan rotation, số file/dung lượng theo phiên bản/distro. Node có thể tạo đường dẫn như:

```text
/var/log/pods/<pod-uid>/...
/var/log/containers/<pod>-<namespace>-<container>...
```

Đường dẫn/symlink thực tế phụ thuộc distro, runtime và node configuration. Logging agent thường đọc các path này, nhưng phải mount **read-only và tối thiểu** nếu cần hostPath; không gắn runtime socket chỉ vì muốn đọc log.

Một log pipeline có thể mất dữ liệu khi disk đầy hoặc kubelet không rotation như kỳ vọng; bảo vệ log và storage capacity là **trách nhiệm node operations**, không phải chỉ của app developer.

## 11. Ma trận trách nhiệm bảo mật và vận hành

| Việc | Developer / Release | Platform / Node SRE | Security / IAM | Cloud / Managed vendor |
|---|---|---|---|---|
| Dockerfile/base image và dependencies | **Chính** | Hỗ trợ chuẩn build | Chính sách scan/SBOM | Cập nhật base platform nếu cung cấp |
| Chữ ký/provenance cho image | **Phát hành** | Admission integration | **Trust policy** | Registry/signing service availability tùy dịch vụ |
| PodSpec và Resource/Probes | **Chính** | Templates/quota/policy | Review rủi ro | Không thay trách nhiệm app |
| Cài đặt/nâng cấp containerd hoặc CRI-O | Phối hợp test | **Chính** trên self-managed | Hardening/risk review | **Chính hoặc chia sẻ** với managed node |
| Kubelet ↔ CRI endpoint/cgroup | Phát hiện lỗi app-facing | **Chính** | Host baseline | Theo hợp đồng managed service |
| CNI/NetworkPolicy | Khai báo nhu cầu egress | **Enforcement và node integration** | Segmentation policy | Một phần provider CNI/managed platform |
| CSI/hostPath/PVC | Nhu cầu storage | **Storage driver, mount, backup** | Data protection/ACL | Theo dịch vụ storage |
| CRI/runtime socket, node root | Không sử dụng trừ ủy quyền | **Ownership và access control** | Threat model/audit | Node access control của provider |
| Workload IAM/Pod identity | Scope ứng dụng | ServiceAccount integration | **Least privilege, review** | IAM service cung cấp |
| Monitoring/incident | Logs app và triage | Runtime/node logs, recovery | Correlation/IR | Managed-node diagnostics |
| Rollout/rollback version | Test regression | **Drain/upgrade/rollback** | Approve security gates | Support/compatibility matrix |

**Managed Kubernetes không có nghĩa nhà cung cấp chịu mọi trách nhiệm.** Ví dụ EKS/GKE/AKS hoặc distribution quản lý node có thể thay mặt người dùng cập nhật runtime, nhưng nhóm sở hữu cluster vẫn phải cấu hình workloads, IAM, Pod security, registry policy và quan sát theo mô hình shared responsibility cụ thể của dịch vụ.

**Trách nhiệm không đồng nghĩa quyền vận hành tùy tiện:** developer có thể nhìn thấy Pod lỗi nhưng không vì thế được cấp quyền root/node socket; platform có thể điều tra node nhưng không tự đổi source code hoặc policy release mà không có change control.

## 12. Runbook chẩn đoán: lỗi Pod, CRI, CNI hay CSI?

### 12.1. Không suy từ một trạng thái Pod ra nguyên nhân duy nhất

| Triệu chứng | Có thể nằm ở lớp nào? | Bằng chứng ưu tiên |
|---|---|---|
| `Pending`, chưa được gán node | Scheduler, quota, taint/toleration, PVC binding | Pod Events, scheduler constraints, PVC |
| `ContainerCreating` lâu | Image pull, CNI sandbox, volume, runtime, node | Describe Pod, node status, kubelet/CRI/CNI/CSI logs |
| `ErrImagePull` / `ImagePullBackOff` | Registry auth, TLS/DNS, image ref, pull policy, runtime image path | Pod Events, registry/audit, kubelet/runtime logs |
| `FailedCreatePodSandBox` | Runtime sandbox, CNI plugin, pause image, node resources | Event message, kubelet + CRI + CNI logs |
| `CreateContainerError` | OCI config, filesystem/mount, securityContext, runtime handler | Events và runtime diagnostics |
| `CrashLoopBackOff` | Process ứng dụng thoát, config/probe, OOM hoặc lỗi runtime liên quan | `kubectl logs --previous`, exit code, probes, status |
| `OOMKilled` | Container memory limit hoặc áp lực bộ nhớ | Pod terminated reason, node OOM logs, metrics |
| `NodeNotReady` / runtime not ready | Kubelet, CRI endpoint, CNI, disk/memory/pressure | Node Conditions, kubelet service, runtime status |
| `FailedMount` / `FailedAttachVolume` | CSI, access rights, storage backend, volume config | PVC/PV, CSI controller/node logs, Pod Events |
| Network namespace có nhưng Pod không kết nối | CNI, DNS, NetworkPolicy, proxy/service mesh | CNI logs, IP/routes, DNS và L3/L4 tests |
| Runtime socket bị lộ cho Pod | HostPath/privilege config, admission gaps | PodSpec, runtime socket permissions, audit |

Một Pod ở trạng thái `CrashLoopBackOff` có thể khởi động thành công nhưng app thoát do thiếu cấu hình; không nên restart containerd để sửa lỗi application. Ngược lại, nhiều Pod mới trên **cùng node** đồng thời báo `FailedCreatePodSandBox` có thể hướng điều tra vào runtime/CNI node.

### 12.2. Quy trình triage ưu tiên không phá hủy

```mermaid
flowchart TD
    A["Pod/Node lỗi"] --> B["kubectl get/describe + events + node runtimeVersion"]
    B --> C{"Nhiều Pod/node cùng lỗi?"}
    C -- "Một Pod" --> D["Kiểm tra image ref, env/config, PVC, probes, policy"]
    C -- "Một node hoặc nhiều Pod" --> E["Node conditions + kubelet ↔ CRI health"]
    E --> F{"Lỗi CRI/ImageService?"}
    F -- "Có" --> G["Runtime service/socket, disk, snapshots, logs"]
    F -- "Không" --> H["CNI, CSI, registry, kernel / security profiles"]
    D --> I["Phân loại root cause có bằng chứng"]
    G --> I
    H --> I
    I --> J["Thay đổi có review trên node lab / canary"]
    J --> K["Kiểm tra Pod rollout + SLO + imageID + logs"]
```

**Các bước nền tảng:**

1. Ghi thời gian (UTC), namespace, Pod UID, node, cluster, image digest và sự kiện đầu tiên.
2. Kiểm tra Pod status/Events qua Kubernetes API; không cần quyền root trên node ngay.
3. Phân nhóm theo node, runtimeVersion, workload và thời điểm rollout.
4. Xác định lỗi **image**, **sandbox**, **network**, **volume**, **application** hay **node health** trước khi chọn công cụ.
5. Khi cần đi vào node, dùng tài khoản/bastion được cấp quyền; thu log có lọc và bảo vệ thông tin nhạy cảm.
6. Tránh xóa container/image cache, restart runtime, chỉnh cgroup/CNI hoặc drain node theo phản xạ.
7. Chỉ thực hiện remediation sau khi đã có giả thuyết, phạm vi ảnh hưởng, rollback và validation cụ thể.

### 12.3. Những thao tác không nên làm khi chưa có change control

- `crictl rm`, `crictl rmp`, `crictl rmi` hoặc `ctr ... rm` trên node production.
- Xóa thư mục snapshot/content store của containerd hoặc CRI-O trong khi kubelet đang dùng.
- Thay symlink/runtime socket rồi restart kubelet để ép “nhận runtime mới”.
- Xóa / sửa CNI config, iptables/eBPF maps hoặc CNI state thủ công.
- Chạy `docker system prune` trên node dù chưa chắc Docker là CRI.
- Chạy privileged troubleshooting Pod có hostPath tới host root hoặc CRI socket nếu không có phê duyệt.

Những thao tác này có thể làm mất bằng chứng, hỏng đồng bộ kubelet/runtime hoặc mở rộng sự cố. Khi nghi xâm nhập, ưu tiên **cô lập, bảo tồn chứng cứ và điều tra**.

## 13. Thực hành A — Kiểm kê runtime node qua Kubernetes API (chỉ đọc)

**Mục tiêu:** xác định runtime và phiên bản kubelet thực tế, không dùng Docker CLI hoặc đăng nhập node. Lab không cần root, không thay đổi cluster.

**Điều kiện:** Kubernetes lab/staging được phép quan sát Node; có `kubectl` và tùy chọn `jq` trên máy quản trị. Nếu RBAC không cho đọc Node, ghi rõ hạn chế thay vì xin cluster-admin chỉ để học.

### 13.1. Kiểm tra từng Node

```bash
kubectl get nodes \
  -o custom-columns='NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,KUBELET:.status.nodeInfo.kubeletVersion,OS:.status.nodeInfo.osImage'
```

**Ví dụ đầu ra giả định:**

```text
NODE       RUNTIME              KUBELET   OS
worker-a   containerd://2.x.y    v1.x.y    Example Linux
worker-b   cri-o://1.x.y         v1.x.y    Example Linux
```

Đây là ví dụ ký hiệu, **không phải phiên bản cụ thể được kiểm thử**. Kubernetes cluster hỗn hợp runtime có thể tồn tại trong một số kịch bản, nhưng **không nên mặc nhiên cho rằng mọi runtime/handler đều chạy cùng một workload tương thích**. Nếu có nhiều runtime, phải test workload, image, security profiles, CNI/CSI và RuntimeClass cho từng node pool.

### 13.2. Xuất danh sách theo định dạng JSON

```bash
kubectl get nodes -o json | jq -r '
  .items[]
  | [
      .metadata.name,
      (.status.nodeInfo.containerRuntimeVersion // "unknown"),
      (.status.nodeInfo.kubeletVersion // "unknown"),
      ([.status.conditions[]? |
        select(.type == "Ready") | .status][0] // "Unknown")
    ]
  | @tsv
'
```

Đầu ra gồm tên node, runtime version, kubelet version và điều kiện Ready. `Node.status.nodeInfo.containerRuntimeVersion` do kubelet báo cáo, là điểm quan sát đáng tin hơn việc suy từ binary `docker` trên host. Tuy vậy, để chắc runtime endpoint **đang dùng**, operator node có thể cần đối chiếu kubelet config/service và CRI health.

### 13.3. Quan sát Node Conditions và Events

```bash
kubectl get nodes -o wide
kubectl describe node worker-a
kubectl get events -A --sort-by=.lastTimestamp
```

Thay `worker-a` bằng node của cluster lab. `describe node` có thể chứa host paths, taints và thông tin hệ thống; không đăng công khai nguyên output. Events có thể trôi theo thời gian hoặc được gộp, nên vắng Event không chứng minh runtime không có lỗi.

### 13.4. Câu hỏi nghiệm thu

- Kubelet đang báo `containerd://`, `cri-o://` hay runtime khác?
- Vì sao không dùng `docker ps` làm kiểm tra chính?
- Node `Ready=True` đã đủ chứng minh mọi Pod tạo mới được không? **Không.** Có thể vẫn gặp registry auth, CNI/CSI hoặc admission lỗi.
- Thông tin nào có thể thu qua Kubernetes API mà không cần node-root?
- Nếu một node báo runtimeVersion khác đột ngột, cần đối chiếu rollout/upgrade node image nào?

## 14. Thực hành B — Đối chiếu Pod image, status và runtime từ API

**Mục tiêu:** hiểu ranh giới giữa cấu hình Pod và container đã chạy; lấy bằng chứng mà không truy vấn secrets hoặc gửi lệnh CRI trực tiếp.

**Điều kiện:** namespace lab có workload đã chạy hoặc đã thất bại; quyền `get/describe/logs` được cấp, không yêu cầu quyền ghi.

### 14.1. Liệt kê trạng thái và node của Pod

```bash
ns="default"

kubectl -n "$ns" get pods -o wide

kubectl -n "$ns" get pods -o json | jq -r '
  .items[]
  | [
      .metadata.name,
      (.metadata.uid // "-"),
      (.spec.nodeName // "UNSCHEDULED"),
      .status.phase,
      ([.status.containerStatuses[]?.name] | join(",")),
      ([.status.containerStatuses[]?.imageID] | join(","))
    ]
  | @tsv
'
```

Sử dụng namespace đã được phép quan sát. Trường `status.phase` không mô tả đầy đủ mọi trạng thái; xem `containerStatuses[].state` và `waiting.reason` để phân tích chi tiết. `imageID` có thể khác cấp index/manifest khi dùng multi-arch.

### 14.2. Lọc containers đang chờ hoặc đã kết thúc

```bash
kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | ($p.status.containerStatuses // [])[]
  | [
      $p.metadata.name,
      .name,
      (.state.waiting.reason // .state.terminated.reason // "RUNNING_OR_UNKNOWN"),
      (.restartCount | tostring),
      (.imageID // "-")
    ]
  | @tsv
'
```

Nếu thấy `ImagePullBackOff`, xem Events và registry connectivity; nếu `CrashLoopBackOff`, đọc logs ứng dụng/probe; nếu nhiều Pod cùng node bị sandbox errors, phân loại runtime/CNI.

### 14.3. Đọc Events, logs của đúng Pod khi được phép

```bash
pod="example-app-pod"
kubectl -n "$ns" describe pod "$pod"
kubectl -n "$ns" logs "$pod" -c app --tail=100
```

Tên Pod/container chỉ là placeholder. Nếu container chưa start, `logs` có thể không tồn tại; đó không phải bằng chứng ứng dụng chạy tốt hay lỗi CRI. Không dùng `--previous` nếu không có container instance cũ để đọc. Tránh hiển thị nội dung env/Secrets trong ticket; logs có thể chứa credential bị ghi nhầm.

### 14.4. Bài tập phân loại

| Quan sát | Hướng điều tra ưu tiên |
|---|---|
| Không có `spec.nodeName` và Event unschedulable | Scheduler/resources/PVC |
| Pull 401/403 từ registry | ImagePullSecret, registry permission, auth |
| `FailedCreatePodSandBox` + CNI config missing | CNI/network setup |
| Lỗi permission khi mount PVC | CSI/ACL/UID/GID |
| Container start rồi exit 1 liên tục | Application configuration/log |
| Node `Ready=False`, runtime network not ready | Kubelet ↔ CRI, node health và CNI |

Đừng chữa toàn bộ vấn đề bằng “restart containerd” nếu dữ kiện chỉ ra registry permission hoặc application exit.

## 15. Thực hành C — Quan sát CRI từ node lab được ủy quyền

**Mục tiêu:** đối chiếu Kubernetes API với trạng thái mà kubelet thấy qua CRI bằng `crictl`. Tất cả ví dụ ở bài này là **lệnh chỉ đọc**, dành cho **node Linux lab do bạn sở hữu** hoặc môi trường được nhà quản trị cho phép. Không áp dụng trực tiếp trên managed production node.

### 15.1. Xác nhận endpoint

Từ Node inventory và tài liệu phân phối cluster, xác nhận runtime rồi đặt:

```bash
# Chọn đúng MỘT endpoint đã được kiểm chứng trên node LAB.
# Nếu node chạy containerd, ví dụ:
CRI_ENDPOINT='unix:///run/containerd/containerd.sock'

# Nếu node chạy CRI-O, thay thành:
# CRI_ENDPOINT='unix:///run/crio/crio.sock'

test -n "$CRI_ENDPOINT"
```

**Không chọn endpoint bằng đoán mò** hoặc chuyển kubelet sang socket khác để thử. Việc đọc CRI socket cũng cần quyền node và có thể tiết lộ cấu hình nhạy cảm; luôn theo quy trình bastion/JIT đã được duyệt.

### 15.2. Xem Pod sandboxes và containers

```bash
sudo crictl --runtime-endpoint "$CRI_ENDPOINT" pods
sudo crictl --runtime-endpoint "$CRI_ENDPOINT" ps -a
sudo crictl --runtime-endpoint "$CRI_ENDPOINT" images
```

`crictl pods` hiển thị sandbox qua CRI; `crictl ps -a` hiển thị containers, bao gồm những container đã dừng mà runtime còn giữ metadata. **Pod sandbox ID khác container ID** và không nhất thiết có quan hệ một-một với số container ứng dụng khi Pod có init/sidecars.

Không dùng `crictl rm/rmp/rmi` hoặc `crictl stop` trong bài thực hành. Ngay cả khi kubelet có thể tạo lại container, thao tác trực tiếp qua CRI có thể gây gián đoạn hoặc mất chứng cứ.

### 15.3. Kiểm tra thông tin trạng thái cơ bản dưới dạng JSON

```bash
sudo crictl --runtime-endpoint "$CRI_ENDPOINT" ps -a -o json |
  jq -r '
    .containers[]?
    | [
        (.id // "-"),
        (.metadata.name // "-"),
        (.state // "UNKNOWN"),
        (.podSandboxId // "-")
      ]
    | @tsv
  '
```

Mục tiêu là xem **mapping giữa container và sandbox**, không tìm token hay cấu hình môi trường. Lệnh `crictl inspect` hoặc `info` có thể chứa tham số/nội dung nhạy cảm; nếu cần, chỉ xuất các trường tối thiểu đã được lọc và lưu theo quy trình bảo vệ evidence, **không paste raw JSON vào ticket**.

### 15.4. Xác định service health và logs trên node lab

```bash
# Với node containerd đã được kiểm chứng:
sudo systemctl is-active kubelet containerd
sudo journalctl -u kubelet --since '30 minutes ago' --no-pager
sudo journalctl -u containerd --since '30 minutes ago' --no-pager

# Với node CRI-O: thay dịch vụ containerd thành crio nếu phù hợp.
# sudo systemctl is-active kubelet crio
# sudo journalctl -u crio --since '30 minutes ago' --no-pager
```

Các hệ thống không dùng systemd hoặc managed node có phương pháp khác; không mặc nhiên thiếu unit là runtime hỏng. Lọc log theo cửa sổ phù hợp và **redact** đường dẫn/registry credentials/metadata nhạy cảm trước khi chia sẻ.

### 15.5. Đối chiếu với kubectl

- Từ `kubectl get pod` lấy Pod UID và node name.
- Từ CRI `pods` lấy Pod sandbox metadata/namespace tương ứng.
- Từ CRI `ps` xem container thực tế đang chạy hay đã thoát.
- Đối chiếu với `Node.status.nodeInfo.containerRuntimeVersion`, kubelet logs và tình trạng application.
- Ghi trạng thái image/cache, nhưng **không sửa/xóa content store** để “cố tái hiện” lỗi.

**PASS:** có thể giải thích mối quan hệ Pod → sandbox → container và phân biệt API/runtime evidence mà không dùng lệnh phá hủy.

## 16. Thực hành D — Phân loại lỗi bằng dữ liệu giả lập

**Mục tiêu:** luyện cách chọn owner/hướng điều tra trước khi SSH node. Lab chỉ xử lý JSON giả; không cần kết nối Kubernetes hoặc root.

**Điều kiện:** Bash và `jq`. Tạo file trong thư mục riêng.

### 16.1. Tạo tập dữ liệu sự kiện mô phỏng

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"

cat > "$lab_dir/pod-events.jsonl" <<'EOF'
{"pod":"api-a","node":"worker-a","reason":"ErrImagePull","message":"registry auth denied","component":"image"}
{"pod":"api-b","node":"worker-a","reason":"FailedCreatePodSandBox","message":"CNI setup failed","component":"network"}
{"pod":"api-c","node":"worker-b","reason":"FailedMount","message":"CSI mount timeout","component":"storage"}
{"pod":"api-d","node":"worker-b","reason":"CrashLoopBackOff","message":"application exited 1","component":"application"}
{"pod":"api-e","node":"worker-c","reason":"FailedCreatePodSandBox","message":"CRI endpoint unavailable","component":"runtime"}
EOF

wc -l "$lab_dir/pod-events.jsonl"
```

Kỳ vọng: 5 sự kiện. Mọi message và node đều **giả định để học**, không phản ánh một cluster thật.

### 16.2. Nhóm lỗi theo tầng

```bash
jq -sr '
  group_by(.component)
  | .[]
  | [
      .[0].component,
      (length | tostring),
      (map(.pod) | join(","))
    ]
  | @tsv
' "$lab_dir/pod-events.jsonl"
```

Kỳ vọng xuất hiện các tầng `application`, `image`, `network`, `runtime`, `storage`, mỗi tầng một Pod. Trong production, trường `component` **không có sẵn như một chân lý**: nó phải được suy ra qua tương quan Events, kubelet/CRI/CNI/CSI logs và bằng chứng node.

### 16.3. Tạo bảng quyết định xử lý

| Pod | Triệu chứng | Owner đầu tiên | Không nên làm |
|---|---|---|---|
| api-a | Registry auth denied | App/release + registry IAM owner | Xóa image store |
| api-b | CNI setup failed | Platform/CNI owner | Chỉnh image tag |
| api-c | CSI mount timeout | Storage/CSI owner | Restart toàn cluster |
| api-d | Process exit code 1 | App owner, platform hỗ trợ | Xóa sandbox hàng loạt |
| api-e | CRI endpoint unavailable | Node runtime SRE | Cấp privileged Pod để “chữa” |

Một operator giỏi phân biệt **symptom** và **root cause**, lựa chọn người phụ trách đúng và xác minh sau sửa.

### 16.4. Dọn lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

## 17. Nâng cấp container runtime có kiểm soát

### 17.1. Vì sao không cập nhật runtime đơn lẻ?

CRI-O/containerd, kubelet, Linux kernel, runc/crun, systemd/cgroups, CNI/CSI và node image có **ma trận tương thích**. Một nâng cấp runtime có thể ảnh hưởng:

- CRI API version và runtime configuration endpoint.
- Pause/sandbox image, runtime handlers, cgroup driver.
- Snapshotter/storage migration, image cache, disk usage và garbage collection.
- Seccomp/SELinux/AppArmor, user namespace và capabilities.
- CNI plugin execution và Pod network cleanup.
- Log location, logging semantics, diagnostics/telemetry.
- Pod startup latency, graceful termination và compatibility với runtime đặc biệt.

**Thay đổi runtime không nên được coi là deploy ứng dụng thông thường.**

### 17.2. Checklist trước change

| Bước | Phải có |
|---|---|
| Kiểm kê | Kubelet/K8s, runtime, OCI runtime, CNI/CSI, OS/kernel, node pool |
| Compatibility | Tài liệu release và ma trận hỗ trợ của Kubernetes/distro/runtime |
| Kiểm thử | Cluster lab/canary tương đương production; image pulling, Pod sandbox, DNS, PVC, RuntimeClass, securityContext |
| Hiện trạng | SLO, node health, disk, PDB, DaemonSet, workloads stateful |
| Bảo tồn | Backup config liên quan và ảnh/node image theo quy trình; audit log |
| Đường thay đổi | Maintenance window, approvers, owner, rollout từng node pool |
| Khả năng phục hồi | Recreate/reprovision node hoặc rollback node image được hỗ trợ |
| Theo dõi | CRI Ready, node conditions, Pod create success, image pull, CNI/CSI errors |

### 17.3. Quy trình mức cao cho canary node

```mermaid
flowchart TD
    A["Kiểm kê version + matrix hỗ trợ"] --> B["Test nâng cấp trên node lab"]
    B --> C{"Test image, sandbox, network, storage, security đạt?"}
    C -- "Không" --> D["Dừng rollout, sửa hoặc rollback trên lab"]
    C -- "Có" --> E["Phê duyệt maintenance/canary"]
    E --> F["Bảo vệ workloads, PDB và scheduling"]
    F --> G["Cập nhật/reprovision canary node theo distro"]
    G --> H["Node Ready + CRI health + Pod tests"]
    H --> I{"SLO và negative security tests đạt?"}
    I -- "Không" --> J["Cô lập canary + rollback theo kế hoạch"]
    I -- "Có" --> K["Mở rộng từng node pool có giám sát"]
```

**Không cung cấp lệnh `kubectl drain`/restart runtime chạy ngay** trong bài này: trên cluster dùng chung chúng có thể làm gián đoạn ứng dụng, thay đổi `emptyDir` và chịu ràng buộc PodDisruptionBudget/DaemonSet. Operator phải dùng runbook chính thức của bản phân phối và phê duyệt thay đổi; một số workload stateful cần quy trình đặc biệt.

### 17.4. Kiểm tra sau nâng cấp

- Node `Ready=True` duy trì ổn định, không xuất hiện runtime/CNI/CSI alert mới.
- Tạo Pod mới thành công từ image được ký theo digest; registry auth/pull policy đạt.
- Sandbox, DNS/Service networking, NetworkPolicy egress và PVC mount hoạt động.
- Pod áp `runAsNonRoot`, `capabilities.drop`, `seccompProfile`, `readOnlyRootFilesystem` thực thi như trước.
- RuntimeClass đặc biệt, GPU/device plugins và node agents nếu có đạt smoke tests.
- Log rotation, metrics, kernel audit và CNI/CSI telemetry đầy đủ.
- Không có drift trong kubelet endpoint, cgroup driver và runtime config.
- Có cách rollback/reprovision canary đã được thử thay vì chỉ mô tả trên giấy.

## 18. Diễn tập tình huống — Runtime socket bị đưa vào Pod

**Dữ kiện giả định:** Một DaemonSet giám sát trên node containerd được cấp quyền chạy privileged và mount `/run/containerd/containerd.sock` để “đọc danh sách container”. Sau một đợt cập nhật từ registry, một thành phần trong Pod bị nghi khai thác; các Pod ứng dụng khác trên node có trạng thái thay đổi ngoài lịch release. Nhóm ứng dụng cho rằng socket đã mount `readOnly: true` nên không có nguy cơ.

### 18.1. Câu hỏi kiểm tra

1. Bind mount socket với `readOnly: true` có chặn API mutating không?
2. Ai phải kiểm tra quyền của DaemonSet và owner của node runtime?
3. Vì sao `kubectl get pods` có thể không cho thấy tất cả hành động trực tiếp qua runtime socket?
4. Có nên chạy `crictl rm -a` hoặc restart containerd ngay để “sạch” node không?
5. Cần các chứng cứ nào để đánh giá có thao tác trái phép tới container/image trên node?
6. Nên thiết kế giám sát container thế nào nếu cần metadata mà không cấp full runtime socket?

### 18.2. Phân tích

- **(1)** Không. Filesystem read-only của socket path không tương đương giới hạn quyền của API trên socket; kẻ có quyền kết nối có thể gọi phương thức mạnh nếu daemon cho phép.
- **(2)** Platform/node SRE chủ trì, phối hợp Security/IAM và owner agent; developer app không tự quyết thay runtime.
- **(3)** Kubernetes audit ghi thao tác API Kubernetes, không ghi đầy đủ mọi lệnh gọi trực tiếp vào CRI/containerd daemon.
- **(4)** Không; có thể làm gián đoạn workloads, xóa bằng chứng và khiến kubelet reconciliation thêm phức tạp.
- **(5)** Pod UID, node name, image digest, hostPath/mount flags, identity process, runtime logs, kubelet logs, container create/delete timeline, host audit và image provenance.
- **(6)** Dùng observability API/agent có quyền hẹp, telemetry/kubelet APIs được ủy quyền, lọc metadata và tách daemon socket khỏi Pod không tin cậy; ngoại lệ phải có owner và thời hạn.

### 18.3. Gợi ý quy trình IR

| Pha | Hành động | Bằng chứng |
|---|---|---|
| Triage | Xác nhận DaemonSet, image digest, Pod UID, node và socket mount | Incident ID + asset mapping |
| Containment | Cô lập agent và quyền quản lý, bảo vệ workloads có nguy cơ theo runbook | Quyết định change và network/node controls |
| Preserve | Lưu node/runtime/container logs, kernel audit, image metadata | Timestamp, hash, chain of custody |
| Assess | Kiểm tra container operations, registry pulls, IAM và cluster API changes | Scope ảnh hưởng |
| Recover | Reprovision/restore node đáng tin khi cần, quay lại policy hạn quyền | Node image/versions, runtime health, signed images |
| Prevent | Cấm hostPath/socket cho app, đưa telemetry qua kênh ít quyền | Policy regression tests, owner/expiry |

Phục hồi node không có nghĩa chỉ xóa container đáng ngờ; nếu có nghi ngờ runtime socket bị chiếm dụng, cần đánh giá độ tin cậy của toàn node và các secret/credential có thể đọc được.

## 19. Checklist bảo mật Kubernetes runtime cho production

- [ ] Biết rõ mỗi node pool đang dùng `containerd`, `CRI-O` hay runtime/CRI adapter khác.
- [ ] Có ma trận phiên bản Kubernetes/kubelet/CRI/OCI runtime/CNI/CSI được hỗ trợ.
- [ ] Runtime endpoint kubelet sử dụng được quản lý theo code/change control; không suy đoán từ socket file.
- [ ] Runtime và kernel/OS được patch theo chu kỳ; audit version và CVE advisory.
- [ ] Không mount CRI/containerd/CRI-O/Docker socket vào workload ứng dụng.
- [ ] HostPath/privileged/host namespaces/mount propagation bị chặn theo policy; ngoại lệ có owner và scope.
- [ ] Node-level access JIT, phân quyền, audit và bảo vệ host config/storage/image cache.
- [ ] Pod Security Standards/admission áp ở chế độ enforce phù hợp; có negative test.
- [ ] Container UID/GID non-root khi phù hợp, capabilities tối thiểu, `allowPrivilegeEscalation: false`.
- [ ] Seccomp RuntimeDefault hoặc profile được review, LSM bảo vệ và cấu hình cgroup hợp lệ.
- [ ] Image pull được xác minh auth/TLS và image digest/signature/provenance theo release policy.
- [ ] Không coi runtime mặc định tự động thực thi SBOM/CVE/signature admission.
- [ ] CNI/NetworkPolicy được kiểm chứng bằng traffic tests; hiểu ngoại lệ host/node/link-local.
- [ ] CSI/PVC/hostPath permissions và backup được review, không dùng `chmod 777` làm fix.
- [ ] CRI log, kubelet log, CNI/CSI logs và kernel audit được thu thập, bảo vệ khỏi lộ secrets.
- [ ] Runtime image cache/snapshotter có quota/GC policy, không xóa thủ công khi node còn chạy.
- [ ] Node Conditions, disk/inodes, runtime health, Pod sandbox create rate, image pull latency được giám sát.
- [ ] RuntimeClass handlers đặc biệt có compatibility tests và hạn quyền node tương ứng.
- [ ] Upgrade canary có ma trận hỗ trợ, PDB/drain plan, smoke tests và phương án rollback.
- [ ] Incident runbook xác định owner phân tầng và cách bảo tồn bằng chứng, cô lập node, phục hồi theo image/node đáng tin.

## 20. Các nhầm lẫn phổ biến

**“CRI là một container daemon có thể thay bằng lệnh docker.”** Không. CRI là API contract; containerd hoặc CRI-O là implementation/runtime.

**“Có docker binary trên node nghĩa kubelet đang dùng Docker Engine.”** Không. Kiểm tra `containerRuntimeVersion` và CRI endpoint thực.

**“containerd = runc.”** Không. containerd quản lý lifecycle/content/snapshots và gọi OCI runtime như runc/crun qua các thành phần thích hợp.

**“CRI-O tự có kernel riêng hoặc không cần OCI runtime.”** Không. Nó sử dụng cơ chế Linux kernel/OCI runtime tương ứng theo cấu hình.

**“Kubernetes NetworkPolicy do CRI bảo đảm.”** Không. CNI/network plugin enforce, phải kiểm tra datapath.

**“CRI biết image đã được ký nên tự chặn image chưa ký.”** Không mặc định. Cần policy/verification layer.

**“Kubelet Ready nghĩa mọi ứng dụng trên node chắc chắn Healthy.”** Không. App vẫn có thể CrashLoop, ImagePullBackOff, PVC errors hoặc probe thất bại.

**“Container rootless luôn khiến workload Kubernetes non-root.”** Không. Rootless runtime và UID của process trong Pod là hai ranh giới khác; phải kiểm tra từng lớp.

**“Mount runtime socket read-only nghĩa chỉ inspect được.”** Sai với Unix socket API; quyền kết nối có thể tương đương đặc quyền node.

**“Xóa image/sandbox bằng crictl an toàn vì kubelet sẽ tự tạo lại.”** Không. Có nguy cơ gián đoạn/loss of evidence và lệch trạng thái; dùng runbook.

**“Sửa lỗi CSI bằng restart containerd.”** Không có cơ sở nếu chưa chứng minh vấn đề nằm ở runtime. Đọc Event/storage logs trước.

**“Đổi runtime chỉ cần cài CRI-O thay containerd.”** Không. Phải xem compatibility, node image, CNI/CSI, cgroups, RuntimeClass, rollback và security posture.

**“Managed Kubernetes gánh hết bảo mật node và workload.”** Sai. Shared responsibility thay đổi theo dịch vụ; Pod policy, IAM và ứng dụng vẫn thuộc operator theo hợp đồng.

## 21. Bộ câu hỏi ôn tập và đáp án

1. CRI là interface hay container runtime daemon?
2. RuntimeService khác ImageService ở điểm gì?
3. Vì sao Kubernetes cần Pod sandbox?
4. Khác biệt giữa containerd và CRI-O về phạm vi sản phẩm?
5. runc/crun chịu trách nhiệm ở lớp nào?
6. CNI khác CSI thế nào?
7. Vì sao một Pod `ContainerCreating` không chứng minh containerd bị lỗi?
8. Có nên dùng `ctr -n k8s.io rm` để sửa Pod lỗi khi kubelet đang quản lý không?
9. Kubernetes từ phiên bản nào đã bỏ dockershim tích hợp?
10. Image signature có được CRI mặc định đánh giá release approval không?
11. Node runtime version lấy ở trường nào của Kubernetes API?
12. `crictl pods` khác `crictl ps -a` ra sao?
13. Tại sao container runtime socket là tài sản nhạy cảm?
14. Vì sao `hostPath.readOnly` cho socket không đủ chặn API mutating?
15. Khi `FailedCreatePodSandBox` kèm CNI setup error, hướng điều tra nào ưu tiên?
16. Khi `FailedMount`, tại sao cần xem CSI thay vì chỉ logs runtime?
17. `CrashLoopBackOff` có thể do process app thoát nhưng runtime vẫn khỏe không?
18. RuntimeClass có tự cài handler và bảo đảm isolation không?
19. Bằng chứng nào cần sau khi nâng cấp containerd/CRI-O?
20. Ai chịu trách nhiệm khi managed node runtime khác self-managed node?

**Đáp án gợi ý:**

1. Interface CRI gRPC giữa kubelet và runtime.
2. RuntimeService quản lý sandbox/container; ImageService liên quan image.
3. Để chuẩn bị môi trường Pod, nhất là namespace mạng chia sẻ.
4. containerd là runtime cấp cao đa mục đích có CRI integration; CRI-O tập trung Kubernetes/CRI.
5. OCI runtime thực hiện process isolation/config trên kernel.
6. CNI cho networking; CSI cho persistent storage integration.
7. Image, network, volume, auth và runtime đều có thể khiến Pod kẹt.
8. Không; tránh thao tác phá hủy ngoài kubelet/reconciliation.
9. Kubernetes v1.24.
10. Không; cần admission/signature/provenance policy bổ sung.
11. `.status.nodeInfo.containerRuntimeVersion`.
12. `pods` hiển thị Pod sandboxes; `ps` hiển thị containers.
13. Cho phép quản lý runtime/containers và có thể ảnh hưởng host/node.
14. Read-only filesystem mount không giới hạn phương thức API trên socket.
15. Kubelet/CRI + CNI plugin/config/network setup.
16. Volume provisioning/attach/mount thuộc CSI/volume plugins và node.
17. Có; app config/probes/OOM có thể gây restart riêng.
18. Không; handler phải tồn tại, được cấu hình và kiểm thử.
19. Node Ready, Pod creation, image pull, CNI/CSI, logs, security profiles, SLO, rollback readiness.
20. Theo hợp đồng shared responsibility: vendor có thể quản lý node image/runtime, tổ chức vẫn quản Pod/IAM/policy và kiểm chứng.

## 22. Tài liệu tham khảo chính thức

- [Kubernetes — Container Runtime Interface (CRI)](https://kubernetes.io/docs/concepts/architecture/cri/) — Giao diện giữa kubelet và runtime, endpoint và tương thích.
- [Kubernetes — Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/) — Lựa chọn runtime, cgroups và cấu hình node.
- [Kubernetes — Node Status](https://kubernetes.io/docs/reference/node/node-status/) — Node Conditions và thông tin runtime.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod lifecycle và sandbox.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/) — Chọn runtime handler cho Pod.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — Container logs, kubelet và cluster-level logging.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted và yêu cầu securityContext.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Egress/ingress và vai trò network plugin.
- [Kubernetes — CSI](https://kubernetes-csi.github.io/docs/) — Storage drivers và hệ sinh thái CSI.
- [containerd — Documentation](https://containerd.io/docs/) — Kiến trúc containerd và vận hành.
- [containerd — GitHub](https://github.com/containerd/containerd) — Source, releases và tài liệu phiên bản.
- [CRI-O — Documentation](https://cri-o.io/) — CRI-O và tích hợp Kubernetes.
- [CRI-O — GitHub](https://github.com/cri-o/cri-o) — Mã nguồn, releases và cấu hình.
- [cri-tools / crictl](https://github.com/kubernetes-sigs/cri-tools) — CLI cho CRI, tương thích phiên bản.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Quy ước tạo/chạy container theo OCI.
- [Kubernetes — Dockershim Removal FAQ](https://kubernetes.io/blog/2022/02/17/dockershim-faq/) — Chuyển đổi khỏi dockershim tích hợp.

**Ghi nhớ:** Kubernetes quản lý **trạng thái mong muốn**, kubelet yêu cầu runtime thực hiện qua **CRI**, containerd hoặc CRI-O quản lý image/sandbox/container, còn OCI runtime và Linux kernel thực thi tiến trình. **CNI/CSI, policy, registry trust, node IAM và bảo vệ socket là những trách nhiệm riêng nhưng liên kết chặt.** Chẩn đoán an toàn bắt đầu bằng Pod/Node evidence, chuyển đúng owner, tránh lệnh phá hủy trên node và chỉ đánh dấu khắc phục khi trạng thái runtime **lẫn** biện pháp bảo mật đã được kiểm chứng.
