# Quản lý addon và tương thích phiên bản cluster

Một cụm **Container Service for Kubernetes (ACK)** không chỉ gồm `kube-apiserver`, `kubelet` và các Pod ứng dụng. Để cấp IP cho Pod, tạo volume từ ESSD/NAS, phân giải DNS, mở Ingress, thu thập log, cung cấp metrics cho HPA hay kiểm tra bảo mật, cluster còn phụ thuộc vào nhiều **add-on**. Một thay đổi phiên bản **Kubernetes control plane** có thể khiến component cũ không còn tương thích với API mới; ngược lại, một add-on vừa nâng cấp có thể ngừng hoạt động nếu node, container runtime, CRD hoặc RAM permissions chưa đáp ứng yêu cầu.

Trong **Alibaba Cloud ACK**, công việc quản trị add-on bao gồm **kiểm kê**, xác định **chủ sở hữu và chế độ quản lý**, đối chiếu **ma trận tương thích**, kiểm tra **phụ thuộc**, lập kế hoạch **cài đặt/nâng cấp**, theo dõi health, có đường **khôi phục**, kiểm soát chi phí và ghi nhận thay đổi. Đây không phải thao tác bấm nút Upgrade rồi mặc định mọi thứ sẽ ổn.

Bài thuộc chương **Nền tảng container ACK** của module **CLOUD_PROVIDERS_ALIBABA**. Người học tìm hiểu cách xây dựng, bảo mật và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Bài này tập trung thực hành quản lý thành phần trong **ACK managed clusters**; những giới hạn khác biệt của **ACK Serverless, ACK Edge, ACK Lingjun** và cluster chuyên dụng được nêu rõ khi cần.

> **Lưu ý phiên bản:** thông tin minh họa dựa trên tài liệu Alibaba Cloud công bố đến **tháng 11/2026**. Phạm vi hỗ trợ, phiên bản, hình thức managed/unmanaged, API, giới hạn region và trình tự nâng cấp có thể đổi. **ACK Console, báo cáo pre-check, release notes của Kubernetes mục tiêu và changelog chính component** mới là căn cứ quyết định cho một cluster cụ thể. Các lệnh thí nghiệm bên dưới chủ yếu chỉ đọc.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích khác nhau giữa **system component**, **ACK add-on**, **Helm chart tự quản**, operator/CRD và workload thông thường.
2. Kiểm kê cluster version, node/kubelet/container runtime, các component đang cài, phiên bản và trạng thái bằng **ACK Console**, `kubectl` và `helm`.
3. Xây dựng **compatibility matrix** giữa **Kubernetes API/control plane**, **kubelet**, **CNI**, **CSI**, **DNS**, **Ingress**, observability và extensions.
4. Trình bày quy trình **pre-check → đánh giá rủi ro → canary/staging → upgrade → kiểm chứng → hoàn tất hoặc khôi phục**, tách rollback của add-on khỏi nâng cấp control plane không thể rollback.
5. Xác định đúng rủi ro từ **deprecated APIs**, CRD version/conversion webhook, admission webhook, node OS/containerd, RAM role và quyền truy cập cloud resources.
6. Lập lịch nâng cấp nhóm mạng/lưu trữ có phụ thuộc, không tháo nhầm thành phần đang phục vụ cluster.
7. Theo dõi **DNS, Pod networking, PVC/CSI, Ingress, HPA và log/metrics** sau nâng cấp bằng phép thử end-to-end.
8. Tính ảnh hưởng đến **SLO, chi phí ALB/CLB, SLS/ARMS/Prometheus**, khả dụng và rủi ro backup/DR.
9. Hoàn thành lab audit tương thích và đề xuất thay đổi **mà không sửa tài nguyên production**.

## 2. ACK cluster gồm những tầng nào?

Trong một ACK managed cluster, **Alibaba Cloud quản lý control plane** theo edition/gói dịch vụ. Các node ECS, CNI, CSI và nhiều add-on khác có thể hoạt động trong cluster hoặc được ACK quản lý như dịch vụ nền tảng. Mô hình chia sẻ trách nhiệm phụ thuộc chế độ cài đặt từng component.

~~~mermaid
flowchart TB
  U["Operator / GitOps / ACK Console"] --> API["Kubernetes API server do ACK quản lý"]
  API --> CTRL["Control plane: scheduler / controller manager"]
  API --> ADD["Add-ons / extensions"]
  subgraph NODE["ECS node pools"]
    K["kubelet + containerd"]
    NET["Terway hoặc Flannel CNI"]
    CSI["CSI node plugin"]
    APP["Application Pods"]
    K --> APP
    NET --> APP
    CSI --> APP
  end
  ADD --> DNS["CoreDNS / metrics-server"]
  ADD --> ING["ALB / NGINX / MSE Ingress"]
  ADD --> STORE["csi-provisioner / storage-operator"]
  ADD --> LOG["Logtail / Managed Prometheus"]
  API --> K
  ING --> ALB["Alibaba Cloud ALB / CLB / MSE"]
  STORE --> EBS["ESSD / NAS / OSS"]
~~~

**Một add-on thường có nhiều thành phần**: Deployment/DaemonSet, ServiceAccount, ClusterRole, CRD, webhook, ConfigMap, Secret, Service và đôi khi tài nguyên **Alibaba Cloud bên ngoài cluster**. Việc xóa Deployment không đồng nghĩa xóa đúng add-on; việc uninstall add-on sai thứ tự có thể để lại ALB, CLB, EIP, disk, PV hoặc CRD và tiếp tục phát sinh phí.

### Những thuật ngữ cần phân biệt

| Thuật ngữ | Nội dung | Ai nên thao tác? |
|---|---|---|
| **System component** | Thành phần nền tảng ACK, thường được cài mặc định | Theo đường hỗ trợ của ACK |
| **ACK add-on** | Thành phần có card quản lý trên trang Add-ons, có install/upgrade/uninstall/configure theo loại | Platform operator thông qua Console/API được hỗ trợ |
| **Managed component** | ACK chịu trách nhiệm triển khai/duy trì một số Pod hoặc control-plane logic | Không tự ý `kubectl edit` tài nguyên do ACK quản lý |
| **Unmanaged/self-managed add-on** | Pod/config thường nằm trong cluster, tổ chức tham gia O&M | Platform team quản lý nhưng cần giữ tương thích với ACK |
| **Helm release bên thứ ba** | Chart tự triển khai, không nhất thiết xuất hiện ở ACK Add-ons | Chủ release/ GitOps team |
| **Operator** | Controller mở rộng Kubernetes qua CRD/reconciliation | Chủ operator, theo version API/CRD |
| **CRD và webhook** | Định nghĩa resource mở rộng và admission/conversion API | Chủ operator; thay đổi có thể ảnh hưởng cả cluster |

**Không mặc định card Add-ons và kết quả `helm list -A` là cùng một inventory**. Managed component có thể không xuất hiện trong `kube-system` hoặc Helm; Helm chart cài tay có thể không hiện trong Console Add-ons. Cần hợp nhất nhiều nguồn.

## 3. Các nhóm add-on thường gặp trên ACK

Theo danh mục ACK managed cluster, component được chia thành các nhóm mạng, lưu trữ, bảo mật, observability, ứng dụng và mở rộng tài nguyên.

| Nhóm | Component thường thấy | Vai trò | Ảnh hưởng nếu lỗi |
|---|---|---|---|
| **DNS** | `coredns`, `node-local-dns` | Resolve Service và hostname nội bộ/ngoài | Pod không tìm được RDS/Redis/Service |
| **CNI** | `terway` hoặc `flannel` | Pod IP/networking và route | Pod không có IP, request timeout |
| **Cloud integration** | `cloud-controller-manager` | Đồng bộ LoadBalancer, node và tài nguyên cloud | Service type LoadBalancer không reconcile |
| **Storage CSI** | `storage-operator`, `csi-plugin`, `csi-provisioner` | Provision/mount/detach ESSD, NAS, OSS volume | PVC Pending, Pod ContainerCreating |
| **Ingress** | `alb-ingress-controller`, `nginx-ingress-controller`, MSE Ingress | Route HTTP/HTTPS, chứng chỉ, backend | 404/502, mất traffic công khai |
| **Monitoring** | `metrics-server`, `ack-arms-prometheus`, `ack-onepilot` | HPA, metrics và tracing | HPA không lấy metric, mất cảnh báo |
| **Logging** | `logtail-ds` / SLS integrations | Log container/pod/node | Mất truy vết sự cố |
| **Security/IAM** | `ack-pod-identity-webhook`, `ack-ram-authenticator`, `gatekeeper` | RRSA, authentication, policy | Pod thiếu credential hoặc admission bị chặn |
| **Scaling/scheduling** | CronHPA, Vertical Pod Autoscaler, ACK virtual node | Thay đổi replicas/resources/compute | Không scale hoặc scheduling failure |
| **App management** | `ack-kruise`, migrate-controller | Advanced rollout/backup/migration | Deploy/migrate sai trạng thái |

**CNI không phải add-on có thể tháo bất kỳ lúc nào.** Một cluster được tạo bằng **Terway** hoặc **Flannel** có các ràng buộc network mode, vSwitch, policy và cách cấp IP riêng. Không uninstall CNI đang chạy rồi cài plugin khác như thử đổi theme; migration mạng cần một kế hoạch được sản phẩm hỗ trợ.

### Managed vs unmanaged trong thực tế

Một ví dụ là `csi-provisioner`: tài liệu CSI năm 2026 cho biết **các cluster mới mặc định sử dụng managed mode**; Pod của provisioner có thể **không xuất hiện ở `kube-system`**, trong khi bản unmanaged từng chạy như Deployment. Khi audit, **không kết luận component thiếu** chỉ vì `kubectl get deploy -n kube-system` không thấy tên mong đợi; xem phiên bản/card ở Console và chế độ cài đặt.

Tương tự, CoreDNS có managed và unmanaged edition; mức độ tùy chỉnh và ai chịu trách nhiệm availability khác nhau. Trước khi viết lệnh đổi ConfigMap/Deployment, xác định edition chính xác.

## 4. Tương thích phiên bản không chỉ là Kubernetes minor

### 4.1. Các trục version phải xem cùng nhau

~~~mermaid
flowchart LR
  K8S["Kubernetes control plane version"] --> API["API versions / feature gates"]
  K8S --> KUBE["kubelet versions"]
  KUBE --> CRI["containerd / OS image / kernel"]
  API --> CNI["CNI: Terway / Flannel"]
  API --> CSI["CSI / Storage operator"]
  API --> DNS["CoreDNS / metrics-server"]
  API --> ING["Ingress controller + CRDs"]
  CRI --> CNI
  CRI --> CSI
  ING --> WEB["Admission webhook / Gateway API"]
  CSI --> PV["PV/PVC/StorageClass"]
~~~

Một component có thể tương thích với Kubernetes API 1.35 nhưng không tương thích với **node OS**, **containerd**, phiên bản **CRD**, tính năng **admission webhook** hoặc chính sách **RAM** hiện có. Vì vậy ma trận tối thiểu phải gồm:

| Trục | Câu hỏi cần xác minh |
|---|---|
| Control plane | Kubernetes version là gì? Bản ACK patch là gì? |
| Nodes | Kubelet phiên bản nào? Node pools đang đồng nhất hay lệch minor? |
| Runtime | `containerd` version có được ACK và add-on hỗ trợ? |
| Node OS/CPU | Alibaba Cloud Linux/ContainerOS, amd64/arm64, kernel/eBPF/NVMe hợp lệ? |
| Component version | Installed và target version, changelog, supported K8s range |
| Cloud integration | Có dùng CLB/ALB/OSS/ESSD/ENI resource type được hỗ trợ? |
| API/CRD | Đã dùng removed API hoặc CRD schema cũ? Webhook còn hoạt động? |
| IAM | RAM role, OIDC/RRSA, image registry, API permissions có phù hợp? |
| Topology | VPC/vSwitch/zone, IPv4/IPv6, ENI quota, DNS và service CIDR |
| Operations | Có canary, rollback window, PDB, quota, monitoring và owner không? |

Một số addon có image version dạng `v1.17.6`, số khác dạng `v1.14.5-release.1` hoặc hash build. **Không so sánh lexicographic một phần version string của component này với component khác**; chỉ đối chiếu **component-specific changelog**.

### 4.2. Phiên bản Kubernetes ACK và vòng đời hỗ trợ

Theo bảng hỗ trợ ACK managed clusters cập nhật **15/09/2026**:

| Minor | ACK release | End of support theo bảng công bố | Ý nghĩa tại 29/11/2026 |
|---|---|---|---|
| **1.36** | 05/2026 | **30/05/2027** | Trong giai đoạn được hỗ trợ theo bảng |
| **1.35** | 02/2026 | **28/02/2027** | Trong giai đoạn được hỗ trợ theo bảng |
| **1.34** | 09/2025 | **30/09/2026** | Đã quá mốc hỗ trợ trong bảng |

Đây là **snapshot tài liệu**, không phải danh sách bất biến; khi mở bài này ở thời điểm khác phải xem **Kubernetes versions supported by ACK** trong tài liệu và Console. ACK thường cho phép tạo cluster ở **ba minor gần nhất**, nhưng danh sách eligible thay đổi theo release/region và cluster type.

ACK version có định dạng như `1.36.2-aliyun.1`: phần Kubernetes semver và patch build của ACK là các tầng thông tin khác nhau. **Hết hỗ trợ** có thể dẫn đến rủi ro security, thiếu hỗ trợ kỹ thuật và thông báo nâng cấp bắt buộc theo policy.

### 4.3. Kubelet và container runtime skew

ACK nâng cấp cluster theo thứ tự **control plane** rồi **node pools**, nhưng cần bảo đảm node version tuân thủ giới hạn skew của ACK. Tài liệu 10/2026 cho biết đối với cluster chạy **Kubernetes 1.30 trở lên**, control plane có thể cao hơn phiên bản kubelet thấp nhất nhiều nhất **hai minor versions** trong điều kiện quy định; đừng mặc định toàn bộ tổ hợp lùi 2 minor đều được cho mọi add-on.

Kubernetes **1.24+** không còn Docker là **built-in container runtime** trong ACK; node cần dùng **containerd** theo quy trình migration. Plugin như CNI/CSI hoặc runtime security agent có thể phụ thuộc kernel, metadata API và runtime socket. Nếu cluster còn node Docker cũ, phải xử lý runtime trước khi nhảy minor không tương thích.

### 4.4. Cần xem release notes đúng phiên bản mục tiêu

Ví dụ **ACK Kubernetes 1.36 release notes** liệt kê các component core và khuyến nghị CSI theo phiên bản phù hợp; Terway cần đáp ứng version tối thiểu theo tài liệu release và loại cluster. Khi target là 1.36, đừng lấy một chart Terway cũ chỉ vì nó đã chạy trên 1.31.

**Chính sách:** không chọn target bằng trực giác “component mới nhất trên GitHub”. ACK có bản build và patch được kiểm thử riêng; cần ưu tiên **version do ACK Add-ons đề xuất và release notes của ACK**.

## 5. Kiểm kê trạng thái trước khi quyết định nâng cấp

### 5.1. Kiểm kê từ ACK Console

Trên **ACK Console**:

1. Chọn account/region đúng môi trường và vào **Clusters**.
2. Mở cluster; ghi **Cluster ID**, **type/edition**, **Kubernetes version**, **region**, **node pools**, số node.
3. Vào **Add-ons** (một số UI ghi **Components and Add-ons**).
4. Theo các thẻ **Networking, Volumes/Storage, Security, Logs and Monitoring...**, ghi component name, installed version, available version, trạng thái và loại managed.
5. Bấm xem changelog/upgrade notes cho từng component có thể nâng cấp; **chưa bấm Upgrade**.
6. Mở **Inspections and Diagnostics → Cluster Check** để xem các pre-check phù hợp (đường dẫn có thể thay đổi theo edition).

**ACK quản lý nhiều component qua Console.** Không dùng trực tiếp Helm để nâng cấp release mà ACK đang quản lý nếu tài liệu sản phẩm không hướng dẫn cách này, vì ACK có thể ghi đè hoặc từ chối cấu hình ngoài ý muốn.

### 5.2. Các lệnh chỉ đọc qua kubectl

Sử dụng kubeconfig đúng cluster và quyền RAM/RBAC **chỉ đọc** được cấp hợp lệ. Trước khi thao tác, xác minh context:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl version --client

# Thông tin server do client truy vấn theo khả năng và quyền đang có.
kubectl version

# Node pools, OS image và kubelet version.
kubectl get nodes -o wide
kubectl get nodes -o custom-columns=\
NAME:.metadata.name,\
KUBELET:.status.nodeInfo.kubeletVersion,\
RUNTIME:.status.nodeInfo.containerRuntimeVersion,\
OS:.status.nodeInfo.osImage

# Tình trạng các workload hệ thống có thể nhìn thấy qua API.
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets,statefulsets -n kube-system

# Các extension API và tài nguyên cần quản lý tương thích.
kubectl get apiservices
kubectl get crds
kubectl get ingressclasses
kubectl get storageclasses
~~~

Các lệnh trên **không thay cấu hình**. Một số đối tượng không xuất hiện vì **managed mode** hoặc không đủ quyền RBAC; phân biệt kết quả `Forbidden` với `NotFound` hay một danh sách thực sự rỗng.

### 5.3. Inventory Helm và trạng thái GitOps

Nếu có quyền xem release của team:

~~~bash
# Chỉ liệt kê Helm releases đang tồn tại.
helm list -A

# Chỉ đọc metadata lịch sử của một release do team quản lý.
helm history demo-controller -n platform-system

# Kiểm tra workload theo namespace của controller đã biết.
kubectl get pods -n platform-system
~~~

Không kết luận mọi resource Helm release tạo đều chỉ thuộc một namespace; chart có thể có **ClusterRole, CRD và webhook** phạm vi cluster. Inventory còn cần danh sách app owner, chart source, digest/version, Git commit và phương thức quản lý (ACK Console, Helm, Argo CD, Flux hoặc operator).

### 5.4. Bảng mẫu inventory

| Component | Installed | Chủ sở hữu | Loại | Rủi ro | Trạng thái kiểm tra |
|---|---|---|---|---|---|
| Terway | Ghi từ Console | ACK/network team | CNI | Không cấp Pod IP | ... |
| CoreDNS | Ghi từ Console | ACK/platform | DNS | Service resolution lỗi | ... |
| csi-plugin | Ghi từ Console | ACK/storage | CSI DaemonSet | PV không mount | ... |
| csi-provisioner | Ghi từ Console | ACK/storage | CSI controller | PVC không provision | ... |
| ALB Ingress Controller | Ghi từ Console | Platform/edge | Ingress | HTTP/HTTPS gián đoạn | ... |
| ack-arms-prometheus | Ghi từ Console | Observability | Metrics | Mất alert | ... |
| Operator của team | Chart + Git commit | App team | Self-managed | CRD/conversion lỗi | ... |

## 6. Quy trình cài, cấu hình, nâng và gỡ add-on

### 6.1. Vào đúng trang quản lý

Theo hướng dẫn chính thức của ACK managed clusters:

1. **ACK Console → Clusters → cluster → Add-ons**.
2. Tìm component card theo nhóm.
3. Nếu chưa cài: **Install** theo prerequisite.
4. Nếu đang có phiên bản cũ được phép nâng: **Upgrade** (khi có nút).
5. Với loại hỗ trợ: **Configure** parameters.
6. Chỉ **Uninstall** nếu đã xác minh không còn workload/tài nguyên phụ thuộc.

Các thao tác trong Console thường có pre-check và log/progress riêng. **Không coi nút Upgrade xuất hiện là phê duyệt triển khai production**; phải có change plan, khoảng bảo trì và xác định rollback.

### 6.2. Checklist trước khi Install

| Kiểm tra | Ví dụ cần xác nhận |
|---|---|
| Cluster type | Add-on có hỗ trợ ACK managed/Serverless/Edge/Lingjun? |
| Kubernetes | Target version có tương thích không? |
| Node platform | OS/kernel/amd64-arm64/CRI/ENI, node capacity |
| Dependencies | CRD, storage-operator, CNI, external ALB/CLB/OSS |
| Network | VPC/vSwitch/IP quota, image registry, DNS endpoint |
| RAM/RBAC | ServiceAccount/RRSA/managed role có quyền phù hợp |
| Helm/CRD collision | Đã có release khác dùng cùng resource name/CRD không? |
| Security | Admission webhooks, policy, secrets, network policies |
| Availability | Số replica, readiness, anti-affinity, PDB |
| Cost | ALB/CLB/EIP, logs, Prometheus, storage ngoài cluster |

Ví dụ, cài ALB Ingress Controller có thể tạo hoặc quản lý **ALB instance**; nếu tạo AlbConfig theo cấu hình mà không dọn khi gỡ, ALB có thể còn tồn tại và phát sinh chi phí.

### 6.3. Cẩn thận với Configure/Uninstall

- **Configure** có thể làm controller restart hoặc rollout; readme/changelog cần chỉ ra tham số nào được phép sửa. Không sửa trực tiếp managed Pod template mà không có hướng dẫn.
- **Uninstall CSI/CNI/DNS** có thể làm Pod mất mạng/volume/DNS; cấm coi là thao tác dọn cache.
- **Xóa CRD** có nguy cơ xóa toàn bộ Custom Resources tương ứng, bao gồm đối tượng cấu hình routing hoặc policy. Không xóa CRD chỉ để thử cài lại.
- **Xóa StorageClass, PV hoặc PVC** không an toàn nếu không hiểu reclaim policy và trạng thái dữ liệu.
- **Gỡ Ingress controller** có thể để lại cloud Load Balancer, rule, certificate hoặc endpoint DNS có phí.

## 7. Cluster pre-check và component pre-check

ACK cung cấp **cluster check** cho upgrade, migration, addon install/upgrade và node pools. Các bài kiểm tra bắt lỗi thông thường **trước khi hệ thống bị thay đổi**, nhưng không bao quát mọi tùy biến và API của application.

### 7.1. Các nhóm check

| Pre-check | Phát hiện điển hình |
|---|---|
| **Cluster resources** | ECS, VPC, SLB, disk, quota, cluster/node state |
| **Components** | Controller unhealthy, version mismatch, config tùy chỉnh trái kỳ vọng |
| **Deprecated API** | Manifest hoặc CRD còn dùng API bị loại ở Kubernetes target |
| **CSI** | Node NotReady, annotations/CSI driver/StorageClass mismatch |
| **CCM** | Nâng cấp có thể ảnh hưởng SLB hoặc bản CCM bị chặn |
| **Ingress** | Controller Deployment, ConfigMap, LB Service, ingress rules không phù hợp |
| **Monitoring/IAM** | RAM role thiếu quyền hoặc agent không khởi tạo được |

Kết quả **Normal/Warning/Abnormal** phải được giải thích theo ảnh hưởng và khuyến nghị. Đừng tự xử lý **Abnormal** bằng cách sửa core resource hoặc xóa add-on chỉ để check “xanh”.

### 7.2. Pre-check PASS không chứng minh application compatibility

ACK có thể báo các component đáp ứng điều kiện nâng cấp, nhưng không thể tự kiểm tra mọi:

- Endpoint API/HTTP logic của ứng dụng.
- Scheduler plugin hoặc operator do team tự triển khai.
- Client dùng API Kubernetes bị xóa.
- Custom admission webhook hoặc conversion webhook.
- Runtime dependencies, `HostPath` và native libraries.
- Ảnh hưởng đến TLS, DNS caching, network policies hoặc database sessions.

Cần chạy **staging/canary + test nghiệp vụ** cùng pre-check. Pre-check chỉ là **điều kiện cần**, không phải bằng chứng SLA.

### 7.3. Ví dụ diễn giải kết quả

~~~text
Cluster: ack-orders-prod (ví dụ)
Current: Kubernetes 1.35.x-aliyun.y
Target: 1.36.x-aliyun.z

Check A - deprecated APIs: WARNING
  Ingress controller của nhóm ứng dụng dùng API bị loại.
  Action: sửa manifest/changelog, triển khai staging, scan lại.

Check B - CSI plugin: ABNORMAL
  Có node NotReady.
  Action: khôi phục node, kiểm tra CSI và PV trước upgrade.

Check C - ALB: NORMAL
  Action: vẫn cần thử HTTPS routing, không kết luận toàn app đã PASS.
~~~

Đây là **dữ liệu mô phỏng**. Không dùng trạng thái trong ví dụ để quyết định nâng cấp cluster thật.

## 8. Deprecated APIs, CRDs và admission webhooks

Kubernetes thường **ngừng phục vụ API version cũ** sau các chu kỳ deprecation. Một add-on viết cho API cũ có thể tạo Custom Resources, watch/list hoặc gọi admission endpoint qua version không còn tồn tại khi control plane lên phiên bản mới.

### 8.1. Các ví dụ phổ biến

| Loại | API nên dùng trong hệ thống hiện đại | Đường lỗi thường gặp |
|---|---|---|
| Ingress | `networking.k8s.io/v1` | Manifest dùng `extensions/v1beta1` hoặc `networking.k8s.io/v1beta1` |
| PodDisruptionBudget | `policy/v1` | Manifest/chart cũ dùng `policy/v1beta1` |
| CronJob | `batch/v1` | Manifest dùng `batch/v1beta1` |
| HPA | `autoscaling/v2` | Chart/operator dùng version cũ hoặc metric schema khác |
| CRD | `apiextensions.k8s.io/v1` | CRD v1beta1 không hợp lệ ở cluster mới |

Đây là các ví dụ về **chuyển API cũ sang API được hỗ trợ**, không phải bảng đầy đủ của target version. Để biết chính xác, đọc release notes Kubernetes/ACK và báo cáo deprecated API của cluster.

### 8.2. Ví dụ Ingress v1 hợp lệ

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-ingress
  namespace: orders
spec:
  ingressClassName: alb
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
~~~

**IngressClass `alb` chỉ là ví dụ.** Trong ACK cluster thật, phải xác minh `kubectl get ingressclass` và controller/AlbConfig. Manifest `api.example.com` không tự cấp certificate hoặc tạo ALB mà không có hạ tầng đã cấu hình.

### 8.3. CRD conversion và webhook

Khi upgrade operator, cần kiểm tra:

1. CRD có version `served`/`storage` gì? Có conversion webhook không?
2. Webhook Service endpoint và TLS certificate còn hợp lệ không?
3. Controller target có hiểu các đối tượng CRD hiện tại không?
4. Nếu CRD schema thay đổi, **backup Custom Resources** và lập kế hoạch migration.
5. Webhook `failurePolicy: Fail` nếu lỗi có thể **chặn tạo/đổi nhiều workload**.
6. Helm uninstall/upgrade có xóa CRD, finalizer hoặc resource không?

**Không xóa ValidatingWebhookConfiguration/MutatingWebhookConfiguration tùy tiện để "qua pre-check"**: có thể vô hiệu hóa kiểm soát bảo mật. Hãy tìm owner của webhook và nâng cấp controller/CA đúng cách.

## 9. CNI: Terway, Flannel và rủi ro cập nhật mạng

### 9.1. Hai mô hình network cần phân biệt

**Terway** gắn với Alibaba Cloud ENI/IPAM, hỗ trợ các chế độ networking như ENI/trunk và eBPF theo version. **Flannel** cung cấp networking theo CNI mode được ACK hỗ trợ. Một CNI gắn sâu với cách Pod nhận IP và đi qua VPC; không thể thay như chart frontend.

| Vấn đề | Điều cần đánh giá |
|---|---|
| Pod IP / ENI | IP còn đủ trong vSwitch? ENI/secondary IP quota đủ? |
| CNI version | Tương thích target Kubernetes, node OS/kernel, container runtime? |
| NetworkPolicy | Policy có hoạt động sau update? Có dependency eBPF/iptables? |
| IPv6 | Chế độ dual-stack, prefix management, kernel phù hợp? |
| DNS | Pod vẫn query được CoreDNS/NodeLocal DNSCache? |
| Node replacement | CNI daemon tạo route/ENI đúng trên node mới? |
| Cross-node traffic | Có packet loss/timeout bất thường sau rollout? |

### 9.2. Release notes Terway là nguồn quyết định

Theo tài liệu **Terway release notes** được cập nhật tháng 8/2026, dòng Terway `v1.10+` hỗ trợ Kubernetes `1.31+` và Terway `v1.9` hỗ trợ `1.30+` ở phạm vi được nêu; release notes Kubernetes 1.36 còn có điều kiện **Terway/TerwayControlplane phiên bản tối thiểu riêng**. Điều đó minh họa tại sao **một dòng “>= x” chung không thay thế matrix của Kubernetes minor mục tiêu**.

Không tự chọn image Terway mới nhất trong registry rồi thay trực tiếp image của DaemonSet; dùng **ACK component upgrade path** và xem impact/reboot/rollout theo changelog.

### 9.3. Kiểm tra sau nâng cấp CNI

~~~bash
# Quan sát (read-only) tình trạng node và Pod.
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Chỉ sử dụng nếu daemonset/component tồn tại và RBAC cho phép.
kubectl -n kube-system get daemonsets

# Xem event lỗi tạo sandbox, cấp IP, scheduling.
kubectl get events -A --sort-by=.lastTimestamp
~~~

**Không lấy tình trạng Pod `Running` làm bằng chứng đủ**: cần thử truy cập Service trong cluster, tới RDS/OSS qua mạng nội bộ, network policy allow/deny, DNS resolution và connectivity giữa các zone theo topology.

## 10. CSI: csi-plugin, csi-provisioner và storage-operator

CSI quản lý vòng đời PersistentVolumes/PVC liên kết với **ESSD cloud disks, NAS và OSS**. Một lỗi tương thích CSI có thể gây Pod `ContainerCreating`, PVC `Pending` hoặc lỗi detach/attach và mất khả năng tạo volume mới.

### 10.1. Vai trò từng component

| Component | Vai trò | Hậu quả nếu lỗi |
|---|---|---|
| **storage-operator** | Quản lý lifecycle và capability của các thành phần storage | Config/reconcile hệ lưu trữ không còn thống nhất |
| **csi-plugin** | Driver ở node: mount, unmount, node-level volume ops | Pod không mount được PV |
| **csi-provisioner** | Controller: cấp phát/xóa/resize/snapshot theo chức năng | PVC mới không được bind/volume không tạo |
| **csi-compatible-controller** | Hỗ trợ giai đoạn migration FlexVolume → CSI | Có dependency/legacy migration cần giải quyết |

**Managed mode của csi-provisioner** có thể không hiển thị controller Pod trong kube-system. Tránh khắc phục nhầm bằng cách tự tạo thêm một Deployment csi-provisioner không được ACK quản lý.

### 10.2. Thứ tự nâng cấp: kiểm tra tài liệu đúng thao tác

Các tài liệu Alibaba Cloud năm 2026 có một **điểm khác biệt cần xác minh**:

- Trang **Upgrade clusters** cập nhật **30/10/2026** ghi **`storage-operator → csi-plugin → csi-provisioner`**.
- Trang **Manage the csi-plugin and csi-provisioner components** cập nhật **21/09/2026** ghi **`storage-operator → csi-provisioner → csi-plugin`**.

Vì thứ tự phụ thuộc component/phiên bản và tài liệu công bố chưa thống nhất, **không tự tuyên bố một thứ tự duy nhất luôn đúng**. Trước khi nâng cấp storage trên cluster thật:

1. Xác định cluster ID, Kubernetes version, component version, managed mode và FlexVolume migration.
2. Chạy **component pre-check** trong Console.
3. Đọc **changelog của bản target và hướng dẫn CSI chính xác trong Console**.
4. Xác nhận thứ tự được ACK đề xuất cho bản đó; nếu có mâu thuẫn như trên, **yêu cầu Alibaba Cloud Support làm rõ trước khi triển khai production**.
5. Nâng từng thành phần, kiểm tra PVC/Pod và dừng khi phát hiện bất thường.

Không dùng thứ tự “nhớ từ bài học” để sửa hệ storage production. Đây là minh họa thực tế cho việc **lifecycle management cần nguồn đúng phiên bản**.

### 10.3. Kiểm tra trước và sau nâng cấp CSI

~~~bash
# Các lệnh đọc trạng thái, không tạo/xóa PV.
kubectl get storageclasses
kubectl get pv
kubectl get pvc -A
kubectl get volumeattachments
kubectl get csidrivers

# Kiểm tra pod có sự cố mount.
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

Theo tài liệu CSI, upgrade có thể bị chặn khi:

- Node `NotReady`.
- FlexVolume và CSI còn coexist/migration chưa hoàn tất.
- Các **default StorageClass** do ACK tạo đã bị sửa `provisioner/parameters`.
- Driver không truy cập được **instance metadata service** do security hardening.
- RAM permissions hoặc số node Ready chưa đủ cho managed controller.

**Không xóa default StorageClass hoặc FlexVolume trong production chỉ vì thấy thủ thuật trên một trang FAQ.** Phải đối chiếu PV/PVC và theo kịch bản remediation được duyệt; những thao tác này có thể ảnh hưởng dữ liệu và ứng dụng.

### 10.4. Test dữ liệu thật nhưng không phá dữ liệu

Sau upgrade, kiểm tra ít nhất:

- Một Pod hiện tại vẫn mount PV và đọc file.
- Một PVC **lab** được provision thành công (khi cho phép tạo), Pod ghi/đọc file sample, rồi cleanup có review.
- Với ESSD zonal PV, Pod được schedule đúng zone.
- Với NAS/OSS, mount credentials/RRSA và network vẫn phù hợp.
- Snapshot/backup và reclaim policy không thay đổi ngoài ý muốn.

Chỉ có trạng thái `csi-plugin Ready` chưa đủ để đảm bảo ứng dụng StatefulSet không gặp I/O error sau rolling upgrade.

## 11. CoreDNS, NodeLocal DNSCache và metrics-server

### 11.1. CoreDNS có tầm ảnh hưởng toàn cluster

Hầu hết Pod gọi các tên như `orders-api.orders.svc.cluster.local`, `mysql.private.example` hoặc endpoint OSS/RDS cần DNS. Nếu CoreDNS rollout lỗi, nhiều workload đang chạy vẫn có thể `Running` nhưng request bắt đầu timeout.

Với **unmanaged CoreDNS**, tài liệu ACK yêu cầu đọc upgrade notes và **backup ConfigMap `kube-system/coredns`** trước nâng cấp. Với **managed CoreDNS**, availability và điểm điều chỉnh theo giới hạn ACK; không tự sửa Pod YAML.

### 11.2. Kiểm tra DNS sau upgrade

~~~bash
# Chỉ đọc thông tin CoreDNS hiện có.
kubectl -n kube-system get svc
kubectl -n kube-system get configmap coredns -o yaml

# Quan sát CoreDNS Pods (nếu edition cho phép nhìn thấy).
kubectl -n kube-system get pods -o wide

# Kiểm tra DNS config của một Pod test có sẵn, nếu đã được phép:
kubectl -n orders get pod
~~~

**Không chạy `kubectl delete pod coredns-...` để “reload DNS”** trên production; thao tác này có thể gây gián đoạn DNS. Nếu cần restart phải dùng đường quản lý ACK/Deployment đúng edition, có change window.

### 11.3. metrics-server và HPA

`metrics-server` cung cấp Kubernetes **Metrics API** để HPA lấy CPU/memory utilization khi cấu hình đúng. Một lần upgrade metrics-server lỗi có thể làm HPA hiện tình trạng `unknown` hoặc không điều chỉnh replica.

~~~bash
kubectl top nodes
kubectl top pods -A
kubectl get hpa -A
kubectl get apiservice v1beta1.metrics.k8s.io
~~~

Nếu `kubectl top` trả lỗi, đừng tự tăng replica của mọi ứng dụng. Kiểm tra Metrics API, metrics-server edition, RBAC/TLS giữa apiserver và kubelet, resource requests của Pod và monitoring stack.

## 12. Ingress: ALB, NGINX và MSE khác nhau

### 12.1. Chọn Ingress theo kiến trúc

| Controller | Đường dữ liệu | Điều cần kiểm tra |
|---|---|---|
| **ALB Ingress Controller** | Quản lý **Alibaba Cloud ALB** cho Layer 7 | AlbConfig, IngressClass, backend/HTTPS listener, RAM role và ALB phí |
| **NGINX Ingress Controller** | Controller và NGINX data plane thường là Pod trong cluster, trước đó là SLB | ConfigMap/annotation, version path semantics, LB Service, rollout |
| **MSE Ingress Controller** | Quản lý cloud-native gateway theo sản phẩm MSE | Edition, gateway rules, cert, account/region và phí |
| **Gateway API** | Tập Kubernetes APIs/controller tương ứng | CRDs GatewayClass/Gateway/HTTPRoute, version và implementation support |

Không mặc định **Ingress resource chuẩn** có cùng ý nghĩa với **AlbConfig**, **ALB Ingress**, **MSE Ingress** hoặc **Gateway API HTTPRoute**; mỗi controller có feature matrix và annotation/CRD riêng.

### 12.2. NGINX Ingress năm 2026: rủi ro vòng đời

Theo thông báo ACK và tài liệu nâng cấp NGINX Ingress cập nhật **02/11/2026**, dự án **community ingress-nginx đã ngừng bảo trì sau tháng 03/2026**, và ACK có thông báo ngừng duy trì component này. Vì vậy với hệ thống mới nên **đánh giá ALB Ingress hoặc MSE Ingress** theo nhu cầu thay vì xây dependency dài hạn lên NGINX chưa có kế hoạch thay thế.

Với hệ thống đang dùng NGINX:

- Đọc compatibility matrix giữa **controller version** và **Kubernetes minor**.
- Đọc release notes của bản cụ thể; một số bản cũ có khác biệt **path prefix match, annotation, webhook**.
- Theo tài liệu upgrade, ACK hỗ trợ **phased upgrade** cho NGINX: **pre-check → verification/canary Pod → release/rolling → confirm**.
- **Rollback có thể được hỗ trợ khi tiến trình còn ở các pha tạm dừng**, nhưng **sau khi upgrade hoàn tất không thể mặc định downgrade về bản cũ**.
- Có thể cần xóa **HPA của chính NGINX controller** trước upgrade theo hướng dẫn và tạo lại sau đó; không tùy tiện xóa HPA của business workload.
- Kiểm tra còn đủ node để schedule **canary Pod** của controller.

**Đừng diễn giải “rollback NGINX addon trong tiến trình” thành “rollback Kubernetes control plane”.** Đây là hai cơ chế khác nhau.

### 12.3. ALB Ingress và vòng đời cloud resources

Nếu dùng ALB Ingress Controller, ACK có tài liệu cài/nâng/gỡ cụ thể. Đặc biệt, **gỡ controller khi `AlbConfig` vẫn tồn tại có thể khiến ALB instance không được giải phóng**, tiếp tục tính phí. Quy trình thường yêu cầu **xóa AlbConfig theo hướng dẫn trước khi uninstall controller**, nhưng đây là thao tác hủy tài nguyên network và phải có kế hoạch chuyển traffic/DNS.

Nếu controller chưa tương thích một target Kubernetes, không nên gỡ nó để “qua check”; nên đánh giá **upgrade controller** hoặc migration sang IngressClass khác trong staging.

### 12.4. Kiểm tra Ingress sau upgrade

~~~bash
kubectl get ingressclass
kubectl get ingress -A
kubectl get services -A
kubectl get endpointslices -A

# Chỉ đọc các nguồn đặc thù khi CRD đã cài và được cấp quyền:
kubectl get albconfigs -A
~~~

Dùng client ngoài cluster thử **HTTPS hostname, SNI/certificate, 2xx/3xx, path routing, login/API, WebSocket nếu có**, rồi đối chiếu ALB metrics/log và controller logs. Không kết luận route OK chỉ vì Deployment controller có Pod Ready.

## 13. Observability, logging, security và tính tương thích

### 13.1. Monitoring add-on cũng cần nâng cấp

`ack-arms-prometheus` tích hợp với **Managed Service for Prometheus**; `logtail-ds` gửi container logs tới **SLS**; `ack-onepilot` hỗ trợ application instrumentation. Khi upgrade cluster:

- Kiểm tra add-on tương thích với target K8s API, node runtime, RBAC và CRD.
- Kiểm tra **metrics vẫn có dữ liệu mới**, label/cardinality không thay đổi đáng kể.
- Kiểm tra **HPA không mất metrics**.
- Kiểm tra SLS ingestion, parsing, log fields và retention.
- Dự toán phí Prometheus/SLS/ARMS nếu bật collector mới hoặc tăng scrape targets.

Một add-on monitoring bị uninstall có thể làm hệ thống **vừa mất metric vừa mất chứng cứ sự cố**. Không tắt mọi collector trong lúc nâng cấp production chỉ để giảm resource sử dụng.

### 13.2. Security add-ons và IAM

Ví dụ `ack-pod-identity-webhook` liên quan **RRSA/OIDC**, `ack-ram-authenticator` liên quan mapping **RAM ↔ Kubernetes RBAC**, `gatekeeper` áp dụng policy, `aliyun-acr-credential-helper` hỗ trợ pull image theo quyền.

Các rủi ro điển hình:

| Rủi ro | Biểu hiện |
|---|---|
| RAM role thiếu permission sau nâng cấp | Controller gọi OpenAPI Alibaba Cloud bị `403` |
| RRSA/OIDC token mapping sai | Pod không lấy temporary credentials, OSS/RDS access lỗi |
| Registry helper cấu hình sai | `ImagePullBackOff` trên node mới |
| Gatekeeper webhook fail-closed | Tạo Deployment/Pod/PVC bị chặn |
| Certificate webhook hết hạn | Admission/CRD conversion trả x509 error |
| NetworkPolicy mới nghiêm hơn | Collector không scrape, CSI không gọi metadata service |

**Quyền cluster-admin không tự giải quyết IAM OpenAPI** và ngược lại. Phải phân biệt quyền **Kubernetes RBAC**, **RAM cloud API**, **ServiceAccount identity** và **network policy**.

### 13.3. Bảo vệ nguồn image và supply chain

Khi cài Helm chart/third-party add-on:

1. Pin **chart version** và image digest khi pipeline có hỗ trợ.
2. Đối chiếu changelog, repository, image signing/vulnerability scans.
3. Không dùng tag `latest` trên production.
4. Hạn chế HostPath, privileged container, hostNetwork và quyền cluster-wide.
5. Review CRDs, admission webhooks và init containers.
6. Dùng GitOps review thay vì `helm upgrade` thủ công trên cluster production nếu tổ chức đã có GitOps controller.

ACK Console và GitOps **không nên đồng thời tự ý điều khiển cùng một resource set** nếu thiếu phân định ownership: hai reconciler có thể liên tục ghi đè nhau.

## 14. Lập kế hoạch nâng cấp cluster và add-on

### 14.1. Tại sao không “upgrade Kubernetes trước, addon tính sau”?

ACK nâng cấp một số core components như kube-apiserver/scheduler/controller-manager cùng control plane. Nhưng **đa số add-on khác không được tự động nâng khi nâng cấp Kubernetes cluster**. Theo hướng dẫn 30/10/2026, nếu pre-check cảnh báo component version quá thấp, vào **Add-ons** và nâng component phù hợp trước; sau upgrade cluster kiểm tra lại các addon đã cần update.

**Control plane Kubernetes upgrade không hỗ trợ rollback** theo tài liệu ACK. Vì vậy trước khi nâng minor phải có staging/backup, kế hoạch tương thích và chuyển traffic nếu cần; không dựa vào lệnh downgrade cluster khi production bị lỗi.

### 14.2. Quy trình thay đổi tiêu chuẩn

~~~mermaid
flowchart TD
  A["Inventory cluster/add-on và versions"] --> B["Đọc release notes + compatibility matrix"]
  B --> C{"Pre-check và staging PASS?"}
  C -->|"Chưa"| FIX["Sửa API/CRD/permission, chạy lại check"]
  FIX --> C
  C -->|"Có"| D["Backup manifests/critical data + change approval"]
  D --> E["Nâng từng add-on có prerequisite"]
  E --> F["Kiểm tra DNS/CNI/CSI/Ingress/metrics"]
  F --> G{"Health / SLO đạt?"}
  G -->|"Không"| R["Dừng rollout, rollback nếu loại add-on hỗ trợ; khôi phục theo runbook"]
  G -->|"Có"| H["Cluster control plane upgrade (nếu được lên lịch)"]
  H --> I["Node pool upgrade theo batch/PDB"]
  I --> J["Regression test + cost/audit"]
~~~

Đây là **đề xuất trình tự**, không hàm ý mọi add-on cần nâng trước control plane. Với từng addon, changelog có thể yêu cầu **Kubernetes mới trước**, hoặc hỗ trợ cả hai version trong giai đoạn chuyển tiếp. Cần lập **dependency plan riêng** thay vì nâng đồng loạt tùy ý.

### 14.3. Bảng thay đổi và điều kiện dừng

| Giai đoạn | Bằng chứng cần có | Điều kiện dừng |
|---|---|---|
| Inventory | Versions đầy đủ, owner, target và risk class | Không biết ai sở hữu component |
| Pre-check | Cluster/component checks PASS hoặc exception được duyệt | Abnormal ảnh hưởng data/network |
| Staging | Workload/PV/Ingress test và backup hoạt động | Test nghiệp vụ lỗi |
| Canary | Replica mới Ready, traffic mẫu tốt | 5xx/DNS timeout/PV error tăng |
| Production rollout | Metrics/log đủ và số node/PDB an toàn | Không schedule đủ Pod, SLO suy giảm |
| Post-check | Pods Healthy, PVC Bound, ingress OK, HPA có metric | Data plane không khôi phục |
| Handover | Change ticket, version inventory, cost impact | Không có chủ sở hữu sau triển khai |

**Thứ tự kỹ thuật nâng cấp** và **thứ tự triển khai trong change window** phải xét phụ thuộc. Nếu csi-provisioner target không thể chạy với control plane hiện tại, không cố nâng nó ngay; có thể cần bước trung gian hoặc mở ticket hỗ trợ.

## 15. Phương án rollback và giới hạn

### 15.1. Phân biệt bốn trường hợp

| Loại thay đổi | Có thể rollback? | Cách xử lý được khuyến nghị |
|---|---|---|
| **Helm chart tự quản** | `helm rollback` có thể dùng nếu chart/CRD/schema cho phép | Restore values/chart version, kiểm tra CRD/data migrations |
| **ACK-managed add-on** | Tùy sản phẩm, phase và Console; có thể không hỗ trợ downgrade | Dừng giữa phase, dùng rollback nếu Console cung cấp, hoặc Support |
| **NGINX Ingress staged upgrade** | Có rollback trong verification/release pause theo hướng dẫn 2026 | Giữ canary metrics, chỉ Confirm sau test |
| **Kubernetes control plane/node runtime upgrade** | **Không hỗ trợ rollback phiên bản qua ACK** | Staging trước, chuyển workload/DR hoặc tạo cluster khác nếu cần |

**Helm rollback không phải universal undo.** Helm có thể phục hồi manifest của một release, nhưng không bảo đảm đảo ngược **CRD conversion**, schema database, PV data, thay đổi cloud resources hoặc controller images bên ngoài. Đặc biệt với operator, trước khi rollback phải xem compatibility cả CRD và persisted objects.

### 15.2. Kế hoạch khi không thể rollback control plane

- Dùng **cluster staging** có topology gần production và dữ liệu giả.
- Chốt **API deprecations, upgrade prerequisites** và runbook.
- Giữ **backup của application manifests/GitOps state, persistent data và secrets recovery** theo chính sách.
- Có phương án **cluster mới với Kubernetes tương thích**, chuyển traffic bằng DNS/ALB/Ingress và restore dữ liệu nếu cần.
- Đánh giá **RTO/RPO** trước khi cắt chuyển; không dựa vào snapshot node như một bản backup hoàn chỉnh của cluster state.
- Ghi rõ owner/đầu mối Alibaba Cloud Support và thời điểm quyết định rollback migration.

**Việc tạo cluster mới không tức thì di chuyển được PV zonal, Service IP, LB rules hay credentials.** Phải thử DR trước sự cố.

## 16. Kiểm thử tác động và SLO sau nâng cấp

Không chỉ nhìn trạng thái add-on. Mỗi lớp cần có một phép thử thể hiện **dịch vụ nghiệp vụ vẫn hoạt động**:

| Lớp | Test nên thực hiện | Metric/SLO |
|---|---|---|
| **Control plane** | Read-only `kubectl get`, watch/CRD API | API errors, scheduler latency |
| **CNI** | Pod-to-Service, cross-node/zone connectivity | Packet loss, Pod IP allocation errors |
| **DNS** | Resolve `*.svc.cluster.local` và external hostname | DNS query latency/failure |
| **CSI** | Mount PV đang dùng; PVC lab provision và read/write khi được phép | VolumeAttach failures, mount errors |
| **Ingress** | HTTPS/SNI, path routing, auth, WebSocket | ALB 5xx, p95 latency, connection errors |
| **HPA/metrics** | `kubectl top`, HPA target metrics | Unknown metrics, missing scrape |
| **Logging** | SLS có log mới với namespace/pod labels | Ingestion delay, dropped logs |
| **RAM/RRSA** | Workload truy cập OSS/registry theo role | 403/STS errors |
| **Stateful app** | DB transaction/readiness và restore check | Data integrity, replica health |

Đối với production, cần quan sát **trước và sau mỗi phase** trong một cửa sổ đủ dài. Nếu một release note nói “upgrade không ảnh hưởng workload”, đó là kết quả đánh giá của nhà cung cấp trong điều kiện hỗ trợ; hệ thống có custom CNI/ingress/NetworkPolicy vẫn cần test độc lập.

### Cảnh báo nên có

- CoreDNS error rate tăng / service DNS timeout.
- Terway Pod IP allocation fail hoặc Pod sandbox creation fail.
- csi-plugin mount error và số PVC Pending tăng.
- Ingress HTTP `5xx` và ALB healthy backend count giảm.
- HPA Metrics API unavailable.
- Prometheus/SLS agent mất targets và không có log/metric mới.
- Tài nguyên cloud ngoài cluster tăng bất thường sau cài addon.
- Nodes NotReady, Pod eviction/PDB unavailable và quota thiếu.

## 17. Chi phí và quản trị thay đổi

Nhiều addon không thu phí cài đặt riêng, nhưng chúng **kích hoạt dịch vụ Alibaba Cloud có phí**:

| Add-on/chức năng | Tài nguyên chi phí có thể phát sinh |
|---|---|
| ALB Ingress Controller | ALB instances/LCU, traffic, HTTPS certificates theo dịch vụ |
| NGINX Ingress Controller | Node CPU/RAM, CLB/public bandwidth, SLS |
| csi-plugin/csi-provisioner | ESSD/NAS/OSS volumes, snapshots, backups |
| ack-arms-prometheus | Managed Prometheus metrics/retention, ARMS |
| logtail-ds | SLS ingest, storage, index, query/retention |
| RRSA/security agents | KMS, image registry, dịch vụ bảo mật theo cấu hình |
| ACK virtual node/elasticity | ECI/ACS compute resources |
| Monitoring/diagnostics | CloudMonitor/SLS/các dịch vụ đo, dữ liệu lưu |

Khi uninstall, cần **truy tìm cả tài nguyên bên ngoài cluster** do addon tạo, ví dụ ALB/CLB và disk. Không xóa production resource chỉ để “hết phí” mà chưa biết tài nguyên còn phục vụ ứng dụng nào.

### Bằng chứng kiểm toán: ActionTrail và Kubernetes API audit

Để xác định **ai đã bắt đầu nâng component, đổi node pool hoặc thay cấu hình cluster**, dùng **ActionTrail** cho các thao tác **ACK OpenAPI/Console** mà dịch vụ ghi nhận. Ví dụ danh mục ACK auditable events có các sự kiện như `CancelComponentUpgrade` và `CancelClusterUpgrade`. Nếu cần xem **ai đã sửa Deployment, CRD, ConfigMap hoặc RBAC qua Kubernetes API**, bật **Cluster Auditing** của ACK và truy vấn audit events trong **SLS** theo hướng dẫn. Hai luồng audit này **không thay thế nhau**: thay đổi trong Kubernetes API không tự đồng nghĩa có ActionTrail management event tương ứng.

Trước production upgrade cần chốt **change ticket, actor/RAM role, ClusterId, component/installed/target version, UTC timestamp, request/task ID, kết quả pre-check và nguồn log audit**. Cần kiểm tra audit đã thực sự bật và đủ thời hạn lưu; cluster auditing có thể làm phát sinh phí SLS. Không đưa Secret, kubeconfig hoặc token vào ticket/screenshot. Sau triển khai, đối chiếu audit với các chỉ số SLO và lịch sử rollout để bảo đảm truy vết được biến cố.

### Ma trận trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Platform owner** | Cluster upgrade, compatibility matrix, pre-check, control-plane/node runbook |
| **Network owner** | CNI, Ingress, ALB/CLB, VPC/ENI/NetworkPolicy |
| **Storage owner** | CSI, PV/PVC, backup và dữ liệu stateful |
| **Security owner** | RAM/RBAC, webhook/policy, image scanning và audit |
| **Observability owner** | Metrics/SLS, dashboards/alerts và retention |
| **Application owner** | Business regression tests, API clients, PDB, RTO/RPO |
| **Finance/FinOps** | Theo dõi resource creation và ngân sách |

**Tạo một add-on là tạo thêm nghĩa vụ vận hành:** owner, vòng đời, cập nhật CVE, logs, resource limits, monitoring, support path và cleanup plan. Không cài addon vì “có sẵn trong Console” khi chưa có trường hợp sử dụng rõ ràng.

## 18. Thực hành tổng hợp: audit tương thích trước nâng cấp ACK

**Tình huống:** cluster `ack-orders-prod` đang chạy Kubernetes `1.35.x`, có Terway, CoreDNS, CSI, ALB Ingress Controller, logtail-ds và ack-arms-prometheus. Đội dự kiến nâng lên `1.36.x` trong quý sau. Mục tiêu của lab là lập bản báo cáo **pre-upgrade** và kế hoạch thay đổi an toàn; không tạo hoặc nâng cấp cluster thật.

**Nguyên tắc lab:** dùng quyền **read-only** nếu cluster đã có; nếu chưa có quyền, dùng danh sách phiên bản và check report giả lập. **Không chạy `kubectl apply/delete`, `helm upgrade`, `helm rollback`, `aliyun cs UpgradeCluster` hoặc bấm Upgrade trên Console production**.

### Phần A — Thu thập inventory

Từ Console và `kubectl`, điền:

| Tài nguyên | Installed version | Managed mode | Target/changelog | Owner |
|---|---|---|---|---|
| Cluster control plane | ... | ACK-managed | 1.36.x (kiểm tra Console) | Platform |
| Node pool kubelet | ... | Node pool | Theo skew được hỗ trợ | Platform |
| containerd/OS | ... | Node image | Theo node compatibility | Platform |
| Terway | ... | ACK Add-ons | Changelog và target K8s | Network |
| CoreDNS | ... | Managed/Unmanaged | Changelog/CoreDNS matrix | Platform |
| storage-operator | ... | ACK Add-ons | Theo CSI dependency | Storage |
| csi-plugin | ... | ACK Add-ons | Theo CSI dependency | Storage |
| csi-provisioner | ... | Managed/Unmanaged | Theo CSI dependency | Storage |
| ALB Ingress Controller | ... | ACK Add-ons | Release notes | Network |
| logtail-ds | ... | ACK Add-ons | SLS/cluster version | Observability |
| ack-arms-prometheus | ... | ACK Add-ons | Target monitoring version | Observability |

Nếu kết quả không có `csi-provisioner` trong Pod list, kiểm tra managed mode trước khi kết luận thiếu.

### Phần B — Chạy bộ lệnh chỉ đọc

~~~bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get apiservices
kubectl get crds
kubectl get storageclasses
kubectl get pv
kubectl get pvc -A
kubectl get ingressclass
kubectl get ingress -A
kubectl get hpa -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

Điền **mốc thời gian UTC**, cluster ID/account/region, Kubernetes version, các node NotReady, PV/PVC Pending và đường Ingress đang phục vụ. Chỉ chụp/sao chép thông tin kỹ thuật được phép chia sẻ; không lộ Secret, token, kubeconfig hay địa chỉ nội bộ nhạy cảm.

### Phần C — Phân tích báo cáo pre-check giả lập

~~~text
Cluster: ack-orders-prod
Current Kubernetes: 1.35.x
Proposed: 1.36.x
Run mode: PLANNING ONLY

WARN: CRD operator còn dùng API bị loại ở target.
  Action: liên hệ owner, thử upgrade chart/operator trong staging.

ABNORMAL: csi-plugin check báo node NotReady.
  Action: sửa node/CSI, bảo đảm không lỗi PV trước thay đổi.

WARN: Ingress Controller đã cũ và có đổi annotation behavior.
  Action: kiểm tra changelog, test HTTP path & HTTPS certificate.

NORMAL: CoreDNS healthy.
  Action: vẫn phải test DNS service/external resolution sau upgrade.
~~~

Giải thích vì sao **không được nâng cấp production** khi vẫn còn lỗi blocking ở CSI/Node, và vì sao Normal CoreDNS không loại trừ lỗi ứng dụng.

### Phần D — Lập dependency graph

Điền các quan hệ:

~~~mermaid
flowchart TD
  X["ACK K8s target version"] --> T["Terway/Flannel compatibility"]
  X --> D["CoreDNS/metrics-server compatibility"]
  X --> C["CSI compatibility"]
  X --> I["Ingress compatibility"]
  C --> S["storage-operator + csi components"]
  I --> H["ALB/CLB routing test"]
  D --> N["DNS/HPA smoke tests"]
  S --> P["PV/PVC mount test"]
  T --> Z["Pod networking smoke test"]
~~~

Chỉ sau khi có **version compatibility confirmation** cho mỗi nhánh mới đề xuất thứ tự nâng cấp. Với CSI, nêu **sự khác nhau giữa hai nguồn tài liệu** và cách lấy xác nhận từ Console/Support.

### Phần E — Kế hoạch test và tiêu chí thoát

| Test | Trước | Sau mỗi phase | Exit criteria |
|---|---|---|---|
| Node Ready | ... | ... | Tất cả node thuộc phạm vi đều Ready |
| Pod DNS | ... | ... | Service và external resolve hoạt động |
| CNI connectivity | ... | ... | Pod IP và network policy đúng |
| PVC mount | ... | ... | Stateful workload không lỗi I/O |
| HTTPS API | ... | ... | p95/5xx không vượt SLO |
| HPA metrics | ... | ... | Metrics API có dữ liệu mới |
| SLS logs | ... | ... | Không đứt ingestion |
| Controller events | ... | ... | Không có warning nghiêm trọng mới |
| Cloud resource bill | ... | ... | Không có ALB/disk thừa không rõ owner |

### Phần F — Change record mẫu

~~~text
Service: CLOUD_PROVIDERS_ALIBABA
Topic: Quản lý addon và tương thích phiên bản cluster
Cluster ID / Account / Region / Type:
Current & target Kubernetes versions:
Node pool / container runtime:
Addon inventory and component owners:
Compatibility sources and dates:
Deprecated API scan:
Pre-check state and blocked items:
Dependency plan (including CSI order confirmation):
Staging/canary evidence:
Expected disruption and maintenance window:
RTO/RPO + application/volume backups:
Rollback possible for each addon?:
Control-plane fallback (not a version downgrade):
DNS/CNI/CSI/Ingress/HPA post-check:
Alert & cost review:
Approvers and audit change ticket:
~~~

**Tiêu chí đạt:** người học không cần thực hiện upgrade thật, nhưng phải có **inventory, compatibility matrix, release-note evidence, pre-check analysis, sơ đồ phụ thuộc, kiểm thử sau nâng cấp và phương án khôi phục**. Không được kết luận “an toàn” chỉ dựa trên một nút Upgrade có sẵn.

## 19. Tình huống sự cố và hướng điều tra

| Triệu chứng | Nghi vấn | Kiểm tra an toàn |
|---|---|---|
| Add-on Upgrade bị từ chối | Pre-check, component version, RAM/cluster type | Console check report và changelog |
| Pod `Pending`/`ContainerCreating` mới sau nâng K8s | CNI IP/quota, CSI mount, scheduler, node taint | Events, node Ready, daemonsets, PVC |
| Service DNS lookup fail | CoreDNS, NodeLocal DNSCache, network policy | CoreDNS health, Service endpoints và client DNS test |
| PVC mới Pending | csi-provisioner lỗi, default StorageClass bị sửa, quota disk | PVC events, StorageClass, Console CSI |
| PV cũ không mount | csi-plugin node issue, node metadata access | Node condition, volumeattachment, CSI logs |
| HTTPS trả 502 sau nâng Ingress | AlbConfig/controller, backend health, forwarding rule | ALB metrics, ingress events, pod readiness |
| HPA Unknown | metrics-server/Prometheus hoặc metrics API | `kubectl top`, `kubectl get apiservice` |
| `ImagePullBackOff` chỉ trên node mới | ACR helper, RRSA/RAM, network registry | Pod events, imagePullSecret/role policy |
| Admission timeout | Validating/Mutating webhook service lỗi | APIService/webhook configuration, logs, cert |
| CRD request `no matches for kind` | CRD không được cài hoặc API version bị loại | `kubectl get crds`, manifest/changelog |
| Terway DaemonSet không Ready | Kernel/OS/ENI quota/instance metadata | Terway logs, node image, IP pool |
| Data plane ổn nhưng bill tăng | ALB/CLB/Prometheus/SLS được tạo thêm | Billing resources theo owner/tags |

**Trình tự ưu tiên khi mất dịch vụ:** bảo vệ dữ liệu và dừng thay đổi tiếp → xác nhận blast radius → theo dõi lỗi phía client → kiểm tra network/DNS/storage/ingress → xử lý bằng runbook sản phẩm. Không thử uninstall CNI/CSI để “reset” khi chưa có phương án phục hồi.

## 20. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Nâng Kubernetes sẽ nâng tất cả add-ons.” | ACK chỉ nâng một số core components; phần lớn add-on có lifecycle riêng. |
| “Add-on mới nhất luôn chạy được ở mọi minor.” | Phải xem supported Kubernetes range, node OS/runtime và cloud dependencies. |
| “`kubectl get deploy` không thấy csi-provisioner nghĩa là bị xóa.” | Managed CSI provisioner có thể không có Pod trong kube-system. |
| “Nâng add-on và control plane đều có nút rollback.” | Control-plane upgrade không được rollback; addon tùy product/phase. |
| “Helm rollback sẽ phục hồi cả CRD và cloud resource.” | Không bảo đảm schema/data/external resources được đảo ngược. |
| “CNI chỉ là chart mạng có thể gỡ/cài lại.” | Networking/IPAM gắn sâu vào VPC và workload. |
| “CSI upgrade chỉ ảnh hưởng Pod mới.” | Có thể ảnh hưởng mount/detach/snapshot của cả stateful workloads. |
| “Pre-check PASS nghĩa mọi API của app chạy tốt.” | Pre-check không bao trùm toàn bộ custom app/webhook. |
| “Có Pod Ready thì HTTP/DNS/PVC đều tốt.” | Cần kiểm thử data plane và app SLO thực tế. |
| “HPA bị lỗi thì cứ tăng CPU request.” | Có thể Metrics API bị lỗi do metrics-server/add-on. |
| “Thay image của managed DaemonSet là cách nâng cấp chuẩn.” | Dùng ACK Add-ons và hướng dẫn được hỗ trợ. |
| “Gỡ ALB controller sẽ tự xóa mọi ALB không còn dùng.” | AlbConfig có thể giữ ALB tính phí; phải kiểm tra lifecycle. |
| “Tất cả add-ons của ACK đều giống nhau trên Serverless/Edge/Lingjun.” | Khác nhau theo cluster type, runtime, edition và region. |
| “Chạy trên node K8s mới nghĩa API không còn deprecated.” | Operator/chart/app vẫn có thể dùng API đã bị loại. |
| “Thứ tự nâng CSI tôi nhớ từ một tài liệu luôn là chuẩn.” | Cần xác minh từ target changelog/Console; các tài liệu 2026 có điểm không thống nhất. |

## 21. Câu hỏi tự đánh giá

1. Phân biệt **system component**, **ACK add-on**, **managed component** và Helm release tự quản.
2. Vì sao nâng control plane Kubernetes 1.35 → 1.36 cần kiểm tra Terway, CSI và Ingress trước?
3. Tại sao số version trong danh sách Node không đủ để xác định cluster API compatibility?
4. Kubelet có thể thấp hơn control plane bao nhiêu minor trong điều kiện được ACK hỗ trợ, và vì sao phải đọc đúng release notes?
5. Vì sao Kubernetes 1.24+ làm thay đổi yêu cầu container runtime trên node ACK?
6. Một Pod dùng PVC đang Running nhưng sau nâng CSI PVC mới Pending. Nên kiểm tra thành phần nào?
7. Vì sao `csi-provisioner` có thể không hiện trong kube-system nhưng vẫn đang hoạt động?
8. Hai trang tài liệu CSI đưa ra thứ tự nâng khác nhau: người vận hành production nên làm gì?
9. Tại sao pod network test cần thực hiện cả **cross-node/zone** và **network policy**?
10. Nếu CoreDNS unhealthy, những workload nào có thể bị ảnh hưởng dù Pod đều Running?
11. HPA không scale dù CPU thật cao. Có thể do component nào và câu lệnh đọc-only nào giúp xác minh?
12. NGINX Ingress controller sau 03/2026 có những rủi ro lifecycle nào? Khi nào cần cân nhắc ALB/MSE Ingress?
13. Tại sao NGINX upgrade hỗ trợ rollback trong một phase nhưng Kubernetes minor upgrade không?
14. Tại sao uninstall ALB Ingress Controller khi AlbConfig còn tồn tại có thể làm phát sinh phí?
15. Một CRD conversion webhook mất TLS certificate sau upgrade: tác động nào tới việc list/update custom resources?
16. Vì sao pre-check PASS chưa chứng minh được p95 latency/API SLO sau upgrade?
17. Nếu một chart tự quản bị rollback, có cần kiểm tra dữ liệu hoặc CRD schema không?
18. Khi upgrade node pool thay system disk, vì sao `HostPath` trỏ tới system disk có nguy cơ mất data?
19. Sau nâng cluster, mọi Pod Healthy nhưng SLS không còn nhận logs; cần kiểm tra gì?
20. Hãy nêu tối thiểu 5 trường phải ghi trong **compatibility matrix** trước change review.

## 22. Tài liệu Alibaba Cloud chính thức

Danh sách ưu tiên những nguồn cập nhật trong năm **2026**. Trước khi thao tác production cần đọc **phiên bản mới nhất của đúng sản phẩm/cluster type** và đối chiếu Console; link nguồn là tài liệu, **không phải lệnh thực thi**.

1. [ACK — Manage ACK cluster components](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/component-overview): phân loại system/add-on, Console install/upgrade/configure và danh mục CNI/CSI/DNS/Ingress/observability.
2. [ACK — Kubernetes versions supported](https://www.alibabacloud.com/help/en/ack/product-overview/release-notes-for-kubernetes-versions): vòng đời phiên bản, ngày kết thúc hỗ trợ và danh sách supported.
3. [ACK — Kubernetes version overview and policy](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/support-for-kubernetes-versions/): version naming, minor/skew và lộ trình nâng cấp.
4. [ACK — Upgrade clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-clusters/): upgrade control plane/node, pre-check, không rollback, phụ thuộc add-on.
5. [ACK — Cluster check items and remediation](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-check-items-and-suggestions-on-how-to-fix-cluster-issues): các hạng mục check component, node, API, storage và lỗi thường gặp.
6. [ACK — Use cluster check](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-cluster-check/): thao tác kiểm tra và đọc báo cáo.
7. [ACK — Release notes for Kubernetes 1.36](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-1-36): core components, CNI/CSI minimums và thay đổi API.
8. [ACK — Terway release notes](https://www.alibabacloud.com/help/en/ack/product-overview/terway): tương thích CNI, changelog và impact.
9. [ACK — Manage csi-plugin and csi-provisioner](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/install-and-upgrade-the-csi-plug-in): managed/unmanaged CSI, pre-check, thứ tự nâng, FlexVolume và StorageClass.
10. [ACK — CoreDNS release notes](https://www.alibabacloud.com/help/en/ack/product-overview/coredns): managed/unmanaged CoreDNS, phiên bản và sao lưu ConfigMap.
11. [ACK — Upgrade NGINX Ingress Controller](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/update-the-nginx-ingress-controller): phased/canary verification, rollback khi đang trong tiến trình, compatibility.
12. [ACK — NGINX Ingress controller release notes](https://www.alibabacloud.com/help/en/ack/product-overview/nginx-ingress-controller): support matrix và thông báo ngừng bảo trì.
13. [ACK — ALB Ingress Controller release notes](https://www.alibabacloud.com/help/en/ack/product-overview/alb-ingress-controller): cập nhật controller và Gateway API changes.
14. [ACK — Manage ALB Ingress Controller](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/manage-the-alb-ingress-controller-1): install/upgrade/uninstall và AlbConfig lifecycle.
15. [ACK — Prometheus monitoring](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-managed-service-for-prometheus-to-monitor-an-ack-cluster): quản lý version ack-arms-prometheus và kiểm tra agent.
16. [ACK — Component checks on serverless clusters](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/cluster-check-items-and-repair-scheme-1): minh họa điều kiện phụ thuộc theo cluster type.
17. [ACK — Manually upgrade an ACK cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/update-the-kubernetes-version-of-an-ack-cluster): điều kiện và các bước control plane/node upgrade.
18. [ActionTrail — Auditable events of ACK](https://www.alibabacloud.com/help/en/actiontrail/product-overview/auditable-events-of-container-service-for-kubernetes): sự kiện ACK OpenAPI/Console phục vụ audit thay đổi cluster và component.
19. [ACK — Cluster auditing](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/work-with-cluster-auditing): Kubernetes API server audit, SLS, truy vấn theo actor/resource và chi phí lưu log.

**Kết luận:** quản lý addon ACK là công việc quản lý **phụ thuộc phiên bản** và **rủi ro dữ liệu/mạng** chứ không phải cài extension tùy ý. Một kế hoạch tốt cần biết **cluster đang có gì, add-on nào do ACK quản lý, version mục tiêu hỗ trợ gì, pre-check ra sao, component nào phụ thuộc nhau, rollback có thật sự khả thi và phép thử nào chứng minh ứng dụng vẫn hoạt động**. Khi đã có bằng chứng tương thích và kế hoạch kiểm soát rủi ro, mới thực hiện nâng cấp trong change window được phê duyệt.
