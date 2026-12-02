# Chọn phiên bản Kubernetes và kiểm tra tương thích runtime, CNI, CSI

Trong chương **Thiết lập cụm**, quyết định quan trọng trước khi tạo hoặc nâng cấp cluster là chọn một **tổ hợp phiên bản có thể vận hành cùng nhau**, chứ không chỉ chọn phiên bản Kubernetes mới nhất. Kubernetes điều phối Pod, Deployment và Service dựa trên trạng thái mong muốn; nhưng việc tạo Pod, nối mạng và gắn volume còn phụ thuộc hệ điều hành node, container runtime, CNI, CSI và các add-on trong cluster. Một thành phần không tương thích có thể khiến Deployment tồn tại trong API nhưng Pod luôn `Pending`, `ContainerCreating` hoặc không thể lưu dữ liệu.

Mục tiêu của bài:

- Xác định cách chọn bản phát hành Kubernetes phù hợp theo vòng đời hỗ trợ, chính sách chênh lệch phiên bản và yêu cầu ứng dụng.
- Phân biệt trách nhiệm **CRI/runtime**, **CNI/networking** và **CSI/storage**; nhận ra các lớp phụ thuộc khi chúng tương tác với kubelet.
- Lập và kiểm tra **ma trận tương thích** trước khi cài mới, nâng cấp hoặc mở rộng node.
- Thực hiện kiểm tra trước triển khai, kiểm tra sau triển khai và xử lý sự cố thực tế bằng `kubectl`, `kubeadm`, `crictl` và tài nguyên Kubernetes.
- Đưa ra quyết định `GO` / `NO-GO` có chứng cứ và kế hoạch khôi phục an toàn.

> **Nguyên tắc:** Version tương thích là một quan hệ giữa **nhiều thành phần và cấu hình cụ thể**. Một thành phần có thể hoạt động khi cài riêng nhưng vẫn không tương thích với kernel, API, tính năng hoặc cơ chế bảo mật của cluster đích.

## 1. Bản đồ phụ thuộc: Kubernetes, CRI, CNI và CSI

Kubernetes không trực tiếp thực hiện tất cả công việc cấp thấp. Kubelet cần runtime để tạo container, mạng Pod cần cơ chế triển khai networking và workload sử dụng storage cần hệ thống gắn/mount volume.

~~~mermaid
flowchart TB
    USER["Người vận hành / CI-CD"] --> API["kube-apiserver"]
    API --> SCH["kube-scheduler"]
    API --> CTRL["Các controller"]
    API --> KUBELET["kubelet trên node"]
    KUBELET -->|"CRI (gRPC)"| RUNTIME["containerd / CRI-O"]
    RUNTIME -->|"Tạo sandbox và container"| CONTAINER["Pod sandbox + container"]
    RUNTIME -->|"CNI plugin theo cấu hình runtime"| CNI["CNI / dataplane mạng Pod"]
    KUBELET -->|"CSI node API"| CSI_NODE["CSI node plugin"]
    CTRL --> CSI_CTRL["CSI controller / external sidecars"]
    CSI_CTRL --> BACKEND["Hệ lưu trữ / cloud API"]
    CSI_NODE --> BACKEND
    CONTAINER -->|"Dùng giao diện mạng và volume"| APP["Workload đang chạy"]
    CNI --> APP
    CSI_NODE --> APP
~~~

Sơ đồ là luồng **khái niệm**. Trong nhiều runtime CRI, runtime hoặc thành phần tích hợp networking gọi CNI để thiết lập mạng cho Pod sandbox. CSI có các thành phần controller và node riêng; các sidecar giao tiếp với Kubernetes API và driver. Kiến trúc chi tiết thay đổi theo bản phân phối và plugin.

| Thành phần | Hợp đồng tích hợp chính | Phần cần xác nhận |
| --- | --- | --- |
| **Kubernetes control plane** | API và chính sách tương thích giữa `kube-apiserver`, `kube-controller-manager`, `kube-scheduler` | Minor/patch, API bị loại bỏ, hành vi admission, etcd, add-on |
| **kubelet** | Giao tiếp với API server, CRI và CSI node plugin | Version skew với API, cgroup, node OS/kernel, volume support |
| **CRI runtime** | Kubernetes Container Runtime Interface; dùng OCI runtime bên dưới | CRI v1, socket, containerd/CRI-O release, cgroup driver, registry/image |
| **CNI** | Giao diện plugin networking cho Pod sandbox | Kubernetes được hỗ trợ, runtime/CNI spec, kernel, Pod CIDR, Service routing, NetworkPolicy |
| **CSI** | Container Storage Interface giữa CO, driver và các sidecar | Driver version, sidecar versions, Kubernetes API, backend, StorageClass, topology |
| **Add-on khác** | API Kubernetes, CRD, webhook và quyền RBAC | CoreDNS, metrics-server, ingress controller, GitOps, observability, operators |

**CRI, CNI và CSI không thay thế nhau.** CRI tạo/điều khiển container; CNI cấp kết nối mạng cho Pod; CSI gắn và quản lý vòng đời storage. Lỗi ở một lớp có thể chặn tiến trình tạo Pod dù các lớp khác vẫn bình thường.

## 2. Chọn phiên bản Kubernetes: bắt đầu từ yêu cầu, không từ con số mới nhất

### 2.1. Phân biệt major, minor và patch

Phiên bản Kubernetes thường có dạng `v1.MINOR.PATCH`:

- **Major:** thế hệ API lớn; Kubernetes hiện đại thuộc dòng `v1`, nhưng không nên tự suy luận quy tắc tương lai.
- **Minor:** bản phát hành tính năng; có thể thay đổi tính năng, ngừng hỗ trợ API cũ hoặc đổi điều kiện tương thích add-on.
- **Patch:** tập trung sửa lỗi và bảo mật trong một minor; vẫn cần đọc release notes để biết thay đổi có ảnh hưởng triển khai cụ thể hay không.

**Chọn một phiên bản patch cụ thể đã phát hành** và ghi vào tài liệu triển khai, image, automation, node pool và kế hoạch nâng cấp. Không dùng dạng mơ hồ như “bản ổn định mới nhất” trong production IaC, vì cùng một manifest có thể tạo ra các cluster khác nhau ở hai thời điểm.

### 2.2. Các tiêu chí chọn phiên bản

1. **Vòng đời hỗ trợ:** kiểm tra minor còn được Kubernetes upstream vá bảo mật hay không; nếu dùng managed Kubernetes, kiểm tra riêng ngày kết thúc hỗ trợ và các phiên bản nhà cung cấp cho phép.
2. **Phiên bản thực sự có sẵn:** xác nhận công cụ tạo cluster, image control plane, node image/AMI hoặc gói hệ điều hành có bản patch mục tiêu.
3. **Application/API:** liệt kê các API version, CRD, admission webhook, controller/operator và feature gate mà ứng dụng hiện dùng. Tránh chọn bản làm mất một API chưa được migrate.
4. **Node OS và CPU architecture:** kernel, cgroup, container runtime, SELinux/AppArmor, kiến trúc `amd64`/`arm64`, Windows node nếu có.
5. **Networking:** phiên bản CNI/agent/operator hỗ trợ Kubernetes target, chế độ kube-proxy, dual-stack, NetworkPolicy, encryption và các yêu cầu kernel/eBPF.
6. **Storage:** CSI driver, sidecar, storage backend, topology vùng khả dụng, mount options, snapshot/resize và hỗ trợ upgrade.
7. **Lộ trình nâng cấp:** khoảng cách từ phiên bản hiện tại, phương án nâng cấp tuần tự, khả năng rollback hoặc khôi phục từ backup và cửa sổ bảo trì.

Nếu dùng dịch vụ managed, **tài liệu compatibility của nhà cung cấp có thể chặt hơn upstream**. Ví dụ, một CNI phiên bản nhất định có thể hỗ trợ upstream Kubernetes nhưng chưa được chứng nhận cho phiên bản cluster hoặc loại node image của dịch vụ managed.

### 2.3. Chính sách version skew giữa các thành phần Kubernetes

Version skew là mức chênh lệch phiên bản được Kubernetes chính thức hỗ trợ giữa các binary. Không thể xem tất cả thành phần Kubernetes như một gói có thể cập nhật tùy ý.

| Cặp thành phần | Quy tắc thực hành | Điều phải tra trước khi triển khai |
| --- | --- | --- |
| API server ↔ API server (HA) | Giữ chênh lệch nhỏ và theo đúng trình tự nâng cấp | Mức lệch minor cho phép khi rolling upgrade control plane |
| `kube-apiserver` ↔ `kube-controller-manager` / `kube-scheduler` | Ưu tiên cùng minor/patch được bản phân phối khuyến nghị | Phạm vi skew chính thức cho version mục tiêu |
| `kube-apiserver` ↔ `kubelet` | Không tự ý nâng kubelet vượt quá API server; hỗ trợ kubelet cũ giới hạn theo version | **Bảng skew hiện hành** và thứ tự nâng cấp node |
| `kubectl` ↔ `kube-apiserver` | CLI thường hỗ trợ chênh tối đa **một minor** so với API server | Version của cả client lẫn server |
| `kubeadm` ↔ thành phần cluster | Kubeadm có chính sách skew và workflow upgrade riêng | Version kubeadm và các bước `kubeadm upgrade` được hỗ trợ |
| Control plane ↔ etcd | Etcd phải là phiên bản được bộ cài/nhà cung cấp hỗ trợ | Matrix etcd, khả năng snapshot/restore, TLS |

**Không ghi nhớ một con số skew chung cho mọi minor.** Phạm vi chấp nhận giữa API server và kubelet đã thay đổi theo thời gian; các trường hợp HA với nhiều API server ở các minor khác nhau còn ràng buộc phạm vi thực tế của kubelet. Hãy dùng bảng chính thức tại [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) **cho chính phiên bản đang nâng cấp**, thay vì suy đoán từ một bài hướng dẫn cũ.

Trong phần lớn quy trình nâng cấp thông thường, **control plane được nâng trước, node/kubelet nâng sau**. Nâng lần lượt từng minor theo workflow công cụ/bản phân phối hỗ trợ; đừng coi việc bỏ qua nhiều minor là an toàn chỉ vì các binary vẫn khởi động được.

### 2.4. Chốt version làm nguồn sự thật

Một hồ sơ quyết định nên có:

~~~yaml
# Ví dụ cấu trúc hồ sơ; giá trị minh họa, KHÔNG phải phiên bản đề xuất
cluster:
  name: sample-production
  kubernetesVersion: "<v1.MINOR.PATCH-da-xac-minh>"
  distribution: "<kubeadm-hoac-nha-cung-cap>"
nodes:
  operatingSystem: "<distro-va-version>"
  kernel: "<kernel-da-kiem-tra>"
  architectures: ["amd64"]
  runtime:
    name: containerd
    version: "<ban-duoc-ho-tro>"
    criSocket: "unix:///run/containerd/containerd.sock"
network:
  cni: "<ten-va-version-plugin>"
  podCIDR: "<CIDR-hop-le>"
  serviceCIDR: "<CIDR-hop-le>"
storage:
  csi: "<ten-driver-va-version>"
  storageClass: "<storage-class>"
validation:
  owner: "<nguoi-phu-trach>"
  verifiedOn: "<ngay-kiem-tra>"
  reference: "<URL-matrix-va-release-notes>"
~~~

Tệp này chỉ minh họa **những quyết định phải được ghi lại**; không dùng trực tiếp làm cấu hình `kubeadm` vì trường và schema khác nhau.

## 3. Kiểm tra container runtime và giao diện CRI

### 3.1. CRI đứng giữa kubelet và container runtime

Kubelet trao đổi với container runtime qua **Container Runtime Interface (CRI)**. Runtime chịu trách nhiệm quản lý container và Pod sandbox; phía dưới có thể dùng `runc` hoặc OCI runtime khác. Hai runtime Kubernetes phổ biến là **containerd** và **CRI-O**.

Các khái niệm dễ nhầm:

- **CRI** là API giao tiếp của Kubernetes với container runtime.
- **OCI** quy định tiêu chuẩn image và runtime container ở lớp thấp hơn; “hỗ trợ OCI” chưa đủ để khẳng định runtime nói được CRI.
- **Docker Engine** không còn tích hợp trực tiếp qua `dockershim` trong kubelet kể từ Kubernetes `v1.24`. Nếu muốn dùng Docker Engine làm backend cần một adapter CRI thích hợp như `cri-dockerd` với phiên bản được hỗ trợ; Docker CLI có trên node không chứng minh kubelet đang dùng Docker.
- Từ Kubernetes `v1.26`, kubelet yêu cầu runtime hỗ trợ **CRI v1**. Bản runtime chỉ hỗ trợ CRI API cũ có thể làm node không đăng ký được hoặc kubelet không khởi động được.

### 3.2. Checklist tương thích runtime

| Hạng mục | Câu hỏi cần trả lời | Cách xác minh |
| --- | --- | --- |
| Runtime và phiên bản | Bản containerd/CRI-O có hỗ trợ Kubernetes mục tiêu không? | Release notes của runtime và bảng tương thích distro |
| CRI API | Runtime expose CRI v1 và plugin CRI có được bật không? | `crictl version` và `crictl info` qua đúng socket |
| Socket | Kubelet được cấu hình nối đến socket đang tồn tại? | Kiểm tra kubelet flags/config và socket |
| Cgroup driver | Runtime và kubelet có dùng **cùng** cgroup driver? | Đối chiếu config runtime và `KubeletConfiguration` |
| Cgroup v2 | Kernel, systemd, runtime, kubelet và workload có phù hợp không? | Kiểm tra host và thông tin cgroup khi vận hành |
| Kernel/runtime modules | Overlay filesystem, networking prerequisites, sandbox options có sẵn? | Đối chiếu hướng dẫn runtime/CNI cho OS đích |
| Image/registry | Node pull được image từ registry, có CA, proxy, credentials phù hợp? | Pull image thử qua CRI và xem kubelet events |
| Bảo mật node | SELinux, seccomp, AppArmor, rootless/user namespaces có được tổ hợp hỗ trợ? | Phạm vi hỗ trợ của runtime, kubelet và OS |

Trên Linux dùng systemd, **`systemd` cgroup driver thường là lựa chọn phù hợp**, đặc biệt với cgroup v2. Tuy nhiên, điều quan trọng là kubelet và runtime **khớp nhau**. Đừng sao chép vị trí khóa cấu hình `SystemdCgroup` từ tài liệu containerd phiên bản cũ sang containerd phiên bản khác: cấu trúc file config thay đổi giữa các dòng phát hành.

Đường dẫn CRI socket thường gặp trên Linux:

~~~text
containerd: unix:///run/containerd/containerd.sock
CRI-O:      unix:///var/run/crio/crio.sock
~~~

Đây là các **giá trị thường dùng**, không phải cam kết socket sẽ giống nhau trên mọi hệ điều hành, distro hay bản cài. Với cụm có nhiều runtime, nên khai báo `--cri-socket` tường minh trong công cụ cài đặt/upgrade.

### 3.3. Lệnh kiểm tra runtime trên node

Các lệnh sau chạy **trên node Linux** và có thể cần quyền quản trị. Dùng shell phù hợp và thay đúng endpoint thực tế:

~~~bash
kubelet --version
crictl --runtime-endpoint unix:///run/containerd/containerd.sock version
crictl --runtime-endpoint unix:///run/containerd/containerd.sock info
crictl --runtime-endpoint unix:///run/containerd/containerd.sock pods
~~~

Nếu `crictl version` thất bại với lỗi socket/CRI API, kiểm tra runtime service, socket đã cấu hình, phiên bản CRI và quyền truy cập. `ctr` là công cụ native của containerd; việc `ctr` chạy được **không đồng nghĩa** CRI plugin của containerd hoạt động đúng.

Trong cluster, xác minh kubelet thực sự báo runtime nào:

~~~bash
kubectl get nodes -o wide
kubectl get nodes -o custom-columns='NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.osImage,KERNEL:.status.nodeInfo.kernelVersion,ARCH:.status.nodeInfo.architecture'
~~~

Chỉ số `containerRuntimeVersion` giúp xác định runtime được node báo lên; nó chưa chứng minh CNI/CSI đầy đủ tính năng. Một node `Ready` là tín hiệu tích cực nhưng không thay thế kiểm tra workload networking và storage.

## 4. Kiểm tra CNI: mạng Pod, Service và các tính năng liên quan

### 4.1. Tương thích CNI gồm nhiều lớp

**CNI (Container Network Interface)** là hệ plugin được runtime dùng để thiết lập mạng cho sandbox/container. Trong cluster Kubernetes, giải pháp networking còn có controller/operator, agent chạy trên node, cơ chế cung cấp IP, route/tunnel, policy và đôi khi cả dataplane Service.

Một CNI “cài thành công” chưa đủ. Cần trả lời:

1. **Release CNI có tuyên bố hỗ trợ Kubernetes minor mục tiêu không?** Chú ý cả operator/Helm chart và CRD đi kèm, không chỉ image node agent.
2. **OS/kernel hỗ trợ dataplane không?** CNI dùng eBPF có ràng buộc kernel, mount và capability riêng; CNI dựa trên iptables/nftables cũng có yêu cầu rõ ràng.
3. **Pod CIDR, Service CIDR, node network, VPN/on-prem và VPC có chồng lấn?** Trùng địa chỉ có thể làm traffic không định tuyến được.
4. **IPAM, MTU, routing, encapsulation/direct routing** đã hợp với hạ tầng và firewall chưa?
5. **Dual-stack IPv4/IPv6, NetworkPolicy, encryption hoặc egress policy** có thực sự được phiên bản plugin và cấu hình hiện tại hỗ trợ không?
6. **Service routing** dựa vào kube-proxy hay cơ chế thay thế? Nếu bật kube-proxy replacement, cần kiểm tra hỗ trợ của plugin và workflow chuyển đổi.
7. **Pod Security/RBAC:** agent CNI thường cần quyền và capability cấp node; admission policy quá chặt có thể ngăn DaemonSet CNI chạy.

Các ví dụ như **Calico**, **Cilium** và **Flannel** có thiết kế và phạm vi tính năng khác nhau. Không mặc định mọi CNI hỗ trợ NetworkPolicy, cùng một kiểu dataplane hoặc cùng yêu cầu kernel. Chỉ khai báo NetworkPolicy trong API **không bảo đảm policy được enforce** nếu CNI không triển khai tính năng đó.

### 4.2. Những phụ thuộc khi cài cluster bằng kubeadm

Với `kubeadm`, sau khi khởi tạo control plane cần triển khai CNI phù hợp. Các Pod hạ tầng phụ thuộc Pod network có thể ở trạng thái chưa Ready trước khi CNI sẵn sàng. Cần bảo đảm **Pod CIDR do cluster chọn phù hợp với yêu cầu IPAM/routing của CNI**, đồng thời không chồng lấn Service CIDR và mạng sẵn có.

~~~mermaid
flowchart TD
    K["kubelet yêu cầu tạo Pod sandbox"] --> R["CRI runtime"]
    R --> CN["CNI thiết lập IP / route / interface"]
    CN --> OK{"Tạo mạng thành công?"}
    OK -->|Có| P["Pod có mạng, tiếp tục khởi chạy container"]
    OK -->|Không| E["Pod chờ / FailedCreatePodSandBox"]
    P --> S["DNS, Service routing và NetworkPolicy được kiểm tra riêng"]
~~~

Runtime và plugin phải phối hợp đúng lúc khởi tạo sandbox. Đường dẫn thường gặp trên Linux là `/etc/cni/net.d` (cấu hình) và `/opt/cni/bin` (binary plugin); **không nên giả định** chúng cố định ở mọi hệ thống managed hoặc distro.

### 4.3. Kiểm tra trạng thái CNI bằng Kubernetes API

~~~bash
kubectl get nodes -o wide
kubectl -n kube-system get daemonsets,deployments,pods -o wide
kubectl -n kube-system get pods
kubectl get events -A --sort-by=.lastTimestamp
~~~

Xác định **đúng tên DaemonSet, Deployment và namespace** theo tài liệu CNI bạn đã cài; không đoán tên như `cilium` hoặc `calico-node` nếu hệ thống dùng plugin khác. Kiểm tra các Pod/DaemonSet CNI đã Ready và có mặt trên node đủ điều kiện, không chỉ tồn tại ở API.

Khi một Pod không tạo được mạng:

~~~bash
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl describe node <NODE_NAME>
~~~

Nếu events có `FailedCreatePodSandBox`, lỗi IPAM, lỗi gọi CNI, thiếu network config hoặc không chạy được plugin, hãy xem log runtime/kubelet và agent CNI trên node tương ứng. Nếu Pod đã có IP nhưng không kết nối được Service, tiếp tục phân biệt lỗi **DNS**, **routing**, **policy**, **endpoint không Ready** và **dataplane Service**.

## 5. Kiểm tra CSI: tạo, gắn, mount và duy trì volume

### 5.1. CSI driver không phải một plugin duy nhất

**CSI (Container Storage Interface)** định nghĩa giao diện giữa container orchestrator và hệ thống lưu trữ. Một bản triển khai CSI thường có:

- **CSI controller component:** xử lý các yêu cầu quản lý volume như tạo/xóa, attach/detach hoặc snapshot tùy khả năng driver.
- **CSI node plugin:** chạy trên node để thực hiện stage/publish/unpublish volume theo giao thức CSI và hỗ trợ kubelet mount volume.
- **External sidecars:** ví dụ `external-provisioner`, `external-attacher`, `external-resizer`, `external-snapshotter`; mỗi sidecar có lịch phát hành và phạm vi tương thích Kubernetes/CSI riêng.
- **Storage backend:** block/file/object-backed storage có API, quyền truy cập, zone/topology và semantics riêng. Object storage không tự nhiên có hành vi như filesystem POSIX.

~~~mermaid
flowchart TD
    PVC["PersistentVolumeClaim"] --> SC["StorageClass / provisioner"]
    SC --> PROV["CSI external-provisioner + controller plugin"]
    PROV --> B["Storage backend tạo volume"]
    B --> PV["PV bind với PVC"]
    PV --> POD["Pod dùng PVC"]
    POD --> SCH["Scheduler xét topology / binding"]
    SCH --> NODE["kubelet + CSI node plugin"]
    NODE --> MOUNT["Mount volume vào Pod"]
~~~

Luồng này minh họa trường hợp **dynamic provisioning**. Với PV cấp sẵn (static provisioning), những bước tạo volume có thể khác. Chế độ attach có thể có hoặc không tùy driver/loại volume.

### 5.2. Ma trận tương thích storage

| Hạng mục | Cần xác minh | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| CSI driver version | Phạm vi hỗ trợ Kubernetes, node OS và backend | Driver không đăng ký hoặc volume operations thất bại |
| Sidecar versions | Tương thích với driver CSI, Kubernetes API và CRD | Provisioning, resize, attach, snapshot không hoạt động |
| `StorageClass` | `provisioner`, parameters, `volumeBindingMode`, `reclaimPolicy`, mặc định phù hợp | PVC Pending hoặc volume bị xóa trái ý khi dọn |
| Access mode | `ReadWriteOnce`, `ReadWriteMany`, `ReadWriteOncePod` được driver và backend hỗ trợ | Không mount được theo mô hình đa node/đa Pod |
| Topology | Zone/rack/node constraints, `allowedTopologies`, `WaitForFirstConsumer` | Volume tạo ở zone khác node được schedule |
| Expansion | `allowVolumeExpansion` và driver hỗ trợ resize / filesystem resize | PVC resize thất bại hoặc resize chưa có hiệu lực |
| Snapshot/restore | CSI snapshot capability, VolumeSnapshot CRD/controller, sidecar tương thích | Không có backup/restore như kỳ vọng |
| Permission/security | `fsGroup`, mount options, SELinux, cloud IAM/credentials | Pod bị lỗi truy cập file hoặc driver bị từ chối API |
| Migrate/upgrade | CSI migration của driver cũ, quy trình thay driver, giữ nguyên data | PVC/PV còn nhưng không attach được hoặc dữ liệu gặp rủi ro |

**`StorageClass` chỉ là một cấu hình yêu cầu cấp phát storage.** Nó không tự tạo đĩa nếu không có driver tương ứng và quyền truy cập backend. Tương tự, `PersistentVolumeClaim` ở trạng thái `Bound` chưa chứng minh Pod đã mount được volume.

### 5.3. Các lệnh kiểm tra CSI

~~~bash
kubectl get csidrivers
kubectl get csinodes
kubectl get storageclasses
kubectl get pvc -A
kubectl get pv
kubectl -n <NAMESPACE> describe pvc <PVC_NAME>
kubectl -n <NAMESPACE> describe pod <POD_NAME>
~~~

Các phiên bản/plugin có thể đăng ký nhiều loại thông tin khác nhau; **không có CSIDriver** là dấu hiệu cần kiểm tra, nhưng nguyên nhân và mức độ phụ thuộc vào kiến trúc storage đang dùng. Với snapshot, chỉ kiểm tra `VolumeSnapshotClass` sau khi xác nhận cluster đã cài các CRD và controller của snapshot API.

Nếu PVC `Pending`, kiểm tra StorageClass, default class, sự kiện provisioning, quyền backend và chế độ binding. Với `WaitForFirstConsumer`, PVC có thể **chủ ý chờ Pod cần volume** để scheduler chọn topology phù hợp; không kết luận storage hỏng chỉ vì PVC chưa Bound khi chưa có Pod consumer.

Nếu Pod có `FailedMount` hoặc `FailedAttachVolume`, xác định node đích, CSI node plugin, controller/attacher, backend, quyền mount và access mode. Tránh xóa PV/PVC hoặc tháo volume cưỡng bức khi chưa xác định chính sách lưu dữ liệu.

## 6. Xây ma trận tương thích trước khi cài hoặc nâng cấp

Không nên ghi kết luận “tương thích” khi chỉ mới so khớp số phiên bản. Với mỗi hàng trong ma trận, cần có **bằng chứng** (release notes, support matrix, lệnh kiểm tra hoặc thử nghiệm) và người chịu trách nhiệm.

| Thành phần | Phiên bản/cấu hình cần chốt | Nguồn xác minh nên dùng | Cổng chấp nhận |
| --- | --- | --- | --- |
| Kubernetes | Bản patch mục tiêu, flavor/distro | Kubernetes releases, provider support matrix | Còn hỗ trợ, có đường nâng cấp |
| Control plane / kubelet / kubeadm | Bản từng binary | Version Skew Policy + upgrade docs | Trong phạm vi skew hỗ trợ |
| OS/kernel/architecture | OS image, kernel, CPU arch, cgroup | Support matrix distro/runtime/CNI/CSI | Đủ capability và packages |
| Runtime | containerd/CRI-O, CRI socket, cgroup driver | Runtime release notes và `crictl` | CRI v1 và kubelet dùng được |
| CNI | Plugin/operator/chart, Pod/Service CIDR, dataplane | CNI version compatibility + cluster network test | Pod-to-Pod, DNS/Service, policy cần dùng hoạt động |
| CSI | Driver, sidecar, backend, StorageClass | CSI driver matrix + PVC/Pod test | Provision/attach/mount/restore theo nhu cầu |
| Add-ons/API | CoreDNS, ingress, metrics, operators, CRD | Compatibility của từng add-on + API deprecation docs | Không còn API bắt buộc bị loại bỏ |
| Vận hành | Backup, HA, monitoring, SLO, rollback | Runbook + kết quả diễn tập | Có thể quan sát và phục hồi |

Mẫu **biên bản xác nhận** cho mỗi hàng:

~~~text
Component: <ten>
Target version / config: <gia-tri>
Kubernetes target: <v1.MINOR.PATCH>
Supported by vendor/upstream: YES / NO / UNKNOWN
Reference URL and document revision/date: <link + ngay>
Observed test and result: <lenh/ket qua>
Owner: <nguoi phu trach>
Decision: PASS / FAIL / BLOCKED
Follow-up: <viec can xu ly>
~~~

**NO-GO** nếu còn một điều kiện bắt buộc `UNKNOWN` hoặc `FAIL`, ví dụ runtime chưa hỗ trợ CRI v1, CNI không hỗ trợ target minor, CSI không có driver phù hợp, hoặc không có đường backup/restore khả thi cho workload giữ dữ liệu. Có thể thử nghiệm trong lab để thu thập bằng chứng, nhưng chưa coi phiên bản là sẵn sàng production.

### Thí dụ về xung đột giữa các lớp

Một nhóm muốn nâng Kubernetes lên minor mới. Runtime đã hỗ trợ CRI v1, nên việc kiểm tra kubelet–runtime đạt. Tuy nhiên phiên bản CNI cũ không có phạm vi hỗ trợ minor mới, còn CSI snapshot sidecar phụ thuộc API chưa được kiểm tra. **Kết luận phải là BLOCKED**, kể cả node `Ready` và Pod stateless chạy được. Cần nâng hoặc thay add-on theo hướng dẫn chính thức, sau đó kiểm tra lại networking và đường khôi phục volume.

## 7. Quy trình kiểm tra trước khi thiết lập cluster

### Bước 1 — Chốt phạm vi triển khai

Ghi lại: cài mới hay nâng cấp; kubeadm hay managed; số control plane/node; Linux/Windows; single-stack hay dual-stack; yêu cầu NetworkPolicy; stateful workloads; AZ/topology; RPO/RTO; các API ứng dụng sử dụng.

Với **cài mới**, chọn bộ phiên bản từ một compatibility matrix nhất quán. Với **nâng cấp**, ngoài matrix mới còn phải xác minh **đường di chuyển từ trạng thái đang chạy**: minor hiện tại, phiên bản add-on có thể nâng tuần tự, API sắp bị loại bỏ, storage migration và backup data.

### Bước 2 — Kiểm tra Kubernetes và node hiện tại

Trên máy quản trị có kubeconfig hợp lệ:

~~~bash
kubectl version
kubectl get nodes -o wide
kubectl get nodes -o custom-columns='NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,CRI:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.osImage,KERNEL:.status.nodeInfo.kernelVersion'
kubectl api-resources
kubectl get --raw /version
~~~

`kubectl version` trả thông tin client và server (tùy version và cách hiển thị). `kubectl api-resources` cho biết loại tài nguyên API được server phục vụ, **không tự đảm bảo** manifest của ứng dụng không sử dụng API cũ. Với nâng cấp, cần inventory manifests, CRD, chart và kiểm tra deprecation theo release notes.

Với kubeadm trên host cài đặt, có thể xem:

~~~bash
kubeadm version -o short
kubeadm config images list
~~~

Lệnh liệt kê image sử dụng cấu hình/phiên bản mặc định của kubeadm đang chạy. Nếu muốn kiểm tra cho target version, xem tham số và config đúng của phiên bản kubeadm rồi truyền target một cách tường minh; không được suy luận từ lệnh chạy mặc định.

### Bước 3 — Kiểm tra lớp host và runtime

Trên từng **loại node image** dự kiến:

~~~bash
uname -r
uname -m
cat /etc/os-release
stat -fc %T /sys/fs/cgroup
systemctl status containerd
crictl --runtime-endpoint unix:///run/containerd/containerd.sock version
~~~

Các lệnh mẫu giả định Linux có systemd và containerd; thay theo môi trường thực tế. Chuỗi `cgroup2fs` từ lệnh `stat` thường cho biết host dùng cgroup v2. Kiểm tra chính xác cgroup driver của kubelet/runtime và những yêu cầu kernel của CNI trước khi tiếp tục.

### Bước 4 — Kiểm tra CNI và CIDR

Đối chiếu tài liệu CNI với: Kubernetes target, kernel/architecture, plugin binary/runtime integration, Pod CIDR, Service CIDR, MTU, route và firewall. Nếu dùng eBPF hoặc kube-proxy replacement, lập riêng kế hoạch nghiệm thu DNS, Service, ingress/egress và NetworkPolicy.

**Chú ý mạng ngoài cluster:** địa chỉ Pod/Service không được chọn chỉ dựa vào “trông có vẻ chưa dùng”; phải xác nhận không xung đột các VPC/VNet, mạng nội bộ, VPN và mạng on-prem cần định tuyến liên thông.

### Bước 5 — Kiểm tra CSI và dữ liệu

Chốt driver/sidecar version; đọc năng lực driver cho access mode, filesystem/block, snapshot, resize, topology và volume cloning nếu ứng dụng cần. Quyết định StorageClass, `reclaimPolicy`, mã hóa, backup/restore và xử lý volume khi node hỏng.

### Bước 6 — Triển khai thử và ghi lại kết quả

Triển khai cluster lab có cấu hình gần production; ít nhất thử scheduling, CRI, Pod-to-Pod, DNS, Service, NetworkPolicy (nếu được yêu cầu), PVC và thao tác với dữ liệu. Với cluster đa node/đa zone, xác nhận đúng kịch bản đó; một test một node không chứng minh CNI/CSI hoạt động xuyên node/zone.

## 8. Bài thực hành tích hợp: xác nhận runtime, mạng và volume

**Phạm vi:** cluster lab đã cài CNI và CSI hợp lệ, có quyền tạo namespace, Deployment, Service, PVC, Pod; có **StorageClass** hỗ trợ cấp volume. Thực hành này là smoke test, không phải chứng nhận toàn bộ năng lực hoặc hiệu năng.

### 8.1. Chuẩn bị namespace và StorageClass

~~~bash
kubectl get nodes -o wide
kubectl get storageclass
kubectl create namespace compatibility-lab
~~~

Chọn một StorageClass cụ thể đã được xác nhận phù hợp. Trong ví dụ manifest dưới đây, thay **`<STORAGE_CLASS_NAME>`** bằng tên thật; nếu hệ thống không có StorageClass, phần CSI test phải được đánh dấu **BLOCKED** và kiểm tra driver/provisioner trước.

Lưu manifest sau thành `compatibility-lab.yaml` tại máy quản trị:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: compatibility-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: compatibility-web
  template:
    metadata:
      labels:
        app: compatibility-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: compatibility-lab
spec:
  selector:
    app: compatibility-web
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data
  namespace: compatibility-lab
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: <STORAGE_CLASS_NAME>
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: storage-check
  namespace: compatibility-lab
spec:
  containers:
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: data
~~~

Mục tiêu hình thành:

- Runtime và kubelet phải tạo/khởi chạy Pod; scheduler gán được node.
- CNI phải thiết lập mạng cho Pod; DNS/Service phải đi được tới nginx.
- CSI phải cấp phát và mount volume có thể ghi cho `storage-check`.

Các tag image ở đây dùng để minh họa lab. Với hệ thống quan trọng, hãy pin image bằng digest và xác minh khả năng pull từ registry nội bộ trước khi chạy.

### 8.2. Xác nhận Pod và đường mạng Service

~~~bash
kubectl apply -f compatibility-lab.yaml
kubectl -n compatibility-lab rollout status deployment/web
kubectl -n compatibility-lab get pods -o wide
kubectl -n compatibility-lab get service web
kubectl -n compatibility-lab get endpointslices -l kubernetes.io/service-name=web
~~~

Tạo Pod kiểm tra mạng trong **cùng namespace**:

~~~bash
kubectl -n compatibility-lab run net-check --image=busybox:1.36 --restart=Never --command -- sh -c 'nslookup web && wget -qO- http://web | head -c 120'
kubectl -n compatibility-lab logs net-check
kubectl -n compatibility-lab get pod net-check
~~~

Kỳ vọng: `nslookup` phân giải được Service `web`, và `wget` nhận nội dung HTTP từ nginx. Pod `net-check` có thể ở phase `Succeeded` sau khi hoàn tất lệnh; đó là **thành công của Pod một lần**, không phải lỗi readiness. Nếu mạng thất bại, phân biệt DNS, endpoint không Ready, NetworkPolicy và CNI dataplane theo từng bước.

**Giới hạn:** hai Pod nginx có thể cùng node và `net-check` cũng có thể cùng node. Kết quả này không chứng minh kết nối cross-node hoặc failover; muốn nghiệm thu các đặc tính đó cần bố trí Pod ở các node/zone khác nhau và thêm test phù hợp.

### 8.3. Xác nhận cấp phát, mount và giữ dữ liệu

~~~bash
kubectl -n compatibility-lab get pvc data
kubectl -n compatibility-lab describe pvc data
kubectl -n compatibility-lab get pod storage-check -o wide
kubectl -n compatibility-lab exec storage-check -- sh -c 'echo csi-ok > /data/probe.txt'
kubectl -n compatibility-lab exec storage-check -- cat /data/probe.txt
~~~

Kỳ vọng: PVC trở thành `Bound` khi có consumer phù hợp, Pod có thể chạy, ghi/đọc được `csi-ok` từ volume. Để thử persistence **qua vòng đời Pod**, giữ nguyên PVC rồi xóa Pod đã ngừng dùng volume:

~~~bash
kubectl -n compatibility-lab delete pod storage-check --wait=true
kubectl apply -f compatibility-lab.yaml
kubectl -n compatibility-lab wait --for=condition=Ready pod/storage-check --timeout=180s
kubectl -n compatibility-lab exec storage-check -- cat /data/probe.txt
~~~

Nếu sau khi tạo lại Pod với cùng PVC vẫn đọc được `csi-ok`, test chứng minh dữ liệu tồn tại qua một lần thay Pod. Với `ReadWriteOnce`, không giả định volume có thể mount ghi đồng thời trên nhiều node. Để đánh giá multi-zone failover/restore cần bài kiểm tra riêng phù hợp với backend.

Nếu Pod chờ trong `ContainerCreating` hoặc PVC vẫn `Pending`, kiểm tra events trước khi thử lại. Đặc biệt với `WaitForFirstConsumer`, quá trình bind phụ thuộc Pod/scheduling; không thay đổi StorageClass tùy tiện chỉ để chuyển PVC sang Bound.

### 8.4. Thu thập bằng chứng và dọn lab

~~~bash
kubectl -n compatibility-lab get pods,deployments,services,pvc -o wide
kubectl -n compatibility-lab get events --sort-by=.lastTimestamp
kubectl get pv
~~~

Trước khi dọn, **xác nhận chính sách `reclaimPolicy` của PV được tạo**. Xóa PVC có thể khiến volume backend bị xóa nếu PV có chính sách `Delete`. Chỉ xóa namespace lab sau khi xác nhận dữ liệu thử nghiệm không cần giữ:

~~~bash
kubectl delete namespace compatibility-lab
~~~

Không dùng lệnh dọn này trong namespace chứa dữ liệu thật. Khi diễn tập production, nên kiểm tra quá trình backup, restore và xử lý PV theo chính sách doanh nghiệp.

## 9. Kịch bản nâng cấp: kiểm tra tương thích theo từng giai đoạn

Một workflow an toàn cần các mốc đánh giá rõ ràng, nhất là khi cluster đang phục vụ workload.

~~~mermaid
flowchart TD
    A["Inventory: cluster, API, workloads, runtime, CNI, CSI"] --> B["Chọn target + kiểm tra version skew và release notes"]
    B --> C{"Compatibility matrix đủ PASS?"}
    C -->|Không| X["BLOCKED: nâng add-on / sửa cấu hình / thử trong lab"]
    X --> B
    C -->|Có| D["Backup + diễn tập restore + kiểm tra capacity / HA"]
    D --> E["Upgrade thử trên staging"]
    E --> F{"Smoke test CRI, CNI, CSI và app đạt?"}
    F -->|Không| Y["Dừng, điều tra; áp dụng recovery plan"]
    F -->|Có| G["Thực hiện upgrade production theo runbook"]
    G --> H["Quan sát rollout, network, storage, SLO"]
~~~

### Trước nâng cấp

- Khóa version cụ thể của Kubernetes, node images, runtime, CNI operator/agent và CSI driver/sidecar; đọc release notes từng thành phần.
- Xác định API bị deprecated/removed: `Ingress`, `CronJob`, webhook, CRD hoặc các API khác **theo target version thực tế**; chuyển manifest và operator sang API được hỗ trợ.
- Kiểm tra node pool/HA, PodDisruptionBudget, surge capacity, resource requests, topology và backup/restore `etcd` hoặc cơ chế phục hồi của nhà cung cấp.
- Thử nghiệm với workload có tính năng networking/storage giống production. Xác nhận chính sách snapshot/PV reclaim và khóa dữ liệu.
- Có tiêu chí dừng: mất quorum control plane, API lỗi, Pod sandbox tạo thất bại, mạng cross-node đứt, CSI không attach/mount, tỉ lệ request lỗi vượt ngưỡng.

### Trong nâng cấp

Với **kubeadm**, thực hiện theo hướng dẫn đúng minor, thường nâng control plane theo thứ tự hướng dẫn rồi lần lượt nâng các worker node; tôn trọng cordon/drain, PodDisruptionBudget và hoàn trả scheduling. Với **managed Kubernetes**, theo quy trình và ma trận do nhà cung cấp công bố. Không tự đặt một thứ tự cố định cho việc nâng CNI, CSI và các add-on khi vendor có dependency riêng.

**Rollback một nâng cấp Kubernetes không đơn giản là cài lại binary cũ.** Thay đổi API/storage schema, etcd data, PV metadata, CNI state hoặc CSI sidecar có thể không đảo ngược được theo cách ấy. Runbook cần phương án recovery được hỗ trợ, bản backup kiểm chứng được và tiêu chí tạm dừng trước khi thay đổi dữ liệu quan trọng.

### Sau nâng cấp

Đối chiếu version toàn cluster; xem node Ready, điều kiện của Pod, endpoints, CoreDNS, network policy, PVC/PV và CSI logs. Kiểm tra workload mẫu qua rollout, TCP/HTTP, DNS, volume attach/mount và đọc dữ liệu. Theo dõi event, latency, error rate, restart count và các SLO thực tế đủ lâu theo kế hoạch vận hành.

## 10. Chẩn đoán lỗi theo lớp tương thích

| Triệu chứng | Nghi ngờ ưu tiên | Hướng xác minh |
| --- | --- | --- |
| Kubelet không đăng ký node; CRI lỗi | Socket sai, runtime không chạy, plugin CRI tắt, thiếu CRI v1 hoặc cgroup sai | `crictl version/info`, log kubelet/runtime, phiên bản |
| Node `NotReady` với `NetworkPluginNotReady` | CNI chưa cài, config/agent không chạy, lỗi thiết lập mạng | Kubelet events, CNI DaemonSet và runtime log |
| Pod `Pending` và event `FailedScheduling` | Scheduler/quota/taints/requests hoặc PVC topology; không nhất thiết là CNI | `kubectl describe pod`, nodes, PVC và events |
| Pod `ContainerCreating` kẹt; `FailedCreatePodSandBox` | Runtime hoặc CNI không tạo được sandbox/network | Events, CRI log, IPAM, Pod CIDR, kernel |
| Pod có IP nhưng DNS/Service không truy cập được | CoreDNS, EndpointSlice, policy, Service dataplane, route | `nslookup`, endpoint readiness, CNI logs, kube-proxy/alternative |
| NetworkPolicy khai báo nhưng traffic vẫn lọt | Plugin chưa hỗ trợ/không enforce hoặc selector sai | Capability CNI, policy selectors, test ở cả hướng ingress/egress |
| PVC `Pending` | Provisioner/StorageClass/quota/topology; hoặc đang đợi consumer hợp lệ | `describe pvc`, binding mode, CSI controller logs |
| Pod có `FailedAttachVolume` / `FailedMount` | CSI node/controller/sidecar, quyền backend, zone, access mode | Pod events, CSINode, driver logs, backend |
| Snapshot không có tài nguyên hoặc lỗi | Thiếu snapshot CRD/controller, sidecar hoặc driver capability | Kiểm tra CRD và matrix snapshot của driver |
| Upgrade API server thành công nhưng add-on CrashLoop | Image/add-on không hỗ trợ minor mới, webhook/CRD/API bị thay đổi | Logs add-on, release notes, `kubectl api-resources` |

Quy trình chung nên đi từ **spec → status → events → thành phần thực hiện → log**. Ví dụ, một Pod không Ready có thể vì image pull lỗi dù CRI/CNI/CSI hoàn toàn tương thích; cần dựa trên evidence thay vì quy chụp do nâng Kubernetes.

## 11. Câu hỏi tự kiểm tra và các quyết định nên giải thích được

**Tình huống A:** kubelet đã nâng lên minor mới trong khi API server đang ở minor cũ. Bạn cần làm gì?  
**Hướng xử lý:** tra version skew chính thức cho tổ hợp này. Nếu ngoài phạm vi hỗ trợ, dừng rollout và khôi phục về một đường nâng cấp được hỗ trợ; thông thường nâng control plane trước và node sau.

**Tình huống B:** Pod stateless chạy được, nhưng Pod có PVC luôn `ContainerCreating`. Có đủ bằng chứng để nói CNI tương thích và toàn cluster ổn không?  
**Hướng xử lý:** chưa. Test stateless chứng minh một phần scheduling/runtime/networking, không chứng minh CSI attach/mount; xem Pod events, PV/PVC, CSI node/controller và backend.

**Tình huống C:** sau khi cài CNI, node Ready và truy cập Service được, nhưng NetworkPolicy không chặn traffic. Có thể coi phiên bản CNI đạt không?  
**Hướng xử lý:** nếu NetworkPolicy là yêu cầu nghiệp vụ thì **không**. Xác minh plugin có hỗ trợ và đã bật policy enforcement, kiểm tra selector và thử nghiệm traffic thực tế.

**Tình huống D:** PVC mới ở `Pending`, StorageClass dùng `WaitForFirstConsumer`, chưa có Pod nào sử dụng PVC. Có phải CSI đã lỗi?  
**Hướng xử lý:** chưa thể kết luận. Đây có thể là trạng thái đúng thiết kế; tạo consumer phù hợp rồi theo dõi sự kiện provisioning và scheduling.

**Tình huống E:** bên cung cấp thông báo một minor Kubernetes đã sắp hết hỗ trợ, nhưng phiên bản CSI driver doanh nghiệp vẫn chưa công bố hỗ trợ minor kế tiếp. Nên chọn hướng nào?  
**Hướng xử lý:** coi đó là rủi ro **BLOCKED** cần giải quyết sớm: tìm driver/sidecar được hỗ trợ, xác minh đường migrate và thử nghiệm trên staging. Không trì hoãn đến sát ngày EOL mới phát hiện không có đường nâng cấp khả thi.

## 12. Tài liệu kiểm tra khi ra quyết định thực tế

Các tài liệu sau cung cấp **quy tắc và đầu mối cập nhật**; luôn xem trang tương ứng với phiên bản mục tiêu và bản phân phối của cluster:

- [Kubernetes Releases](https://kubernetes.io/releases/) — release, lịch hỗ trợ và tình trạng các minor.
- [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) — độ lệch được hỗ trợ giữa API server, kubelet, kubectl và các binary khác.
- [Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/) — yêu cầu host, cgroup và CRI.
- [Upgrading kubeadm Clusters](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/) — workflow upgrade cho cụm quản lý bằng kubeadm.
- [Network Plugins](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/) — cơ chế mạng Pod; đối chiếu thêm docs của CNI được chọn.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — cấp phát động, binding và reclaim policy.
- [Kubernetes CSI Documentation](https://kubernetes-csi.github.io/docs/) — mô hình CSI và sidecars; kết hợp **release/support matrix chính thức của driver và backend**.

**Kết luận học tập:** chọn phiên bản Kubernetes là quá trình khóa một **bộ phiên bản + cấu hình + bằng chứng kiểm thử**. CRI xác nhận khả năng tạo container, CNI xác nhận mạng Pod/Service và chính sách mạng cần dùng, CSI xác nhận vòng đời volume và bảo toàn dữ liệu. Chỉ khi các lớp này cùng tương thích, đáp ứng version skew và qua được smoke test phù hợp, cluster mới có nền tảng để triển khai, cập nhật, giám sát và xử lý sự cố workload theo nguyên tắc trạng thái mong muốn.
