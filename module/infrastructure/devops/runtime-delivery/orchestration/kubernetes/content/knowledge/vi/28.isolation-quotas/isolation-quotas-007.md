# Quản lý tài nguyên toàn cụm mà namespace không bao phủ

Giả sử một cluster Kubernetes phục vụ ba nhóm **checkout**, **analytics** và **internal-tools**. Mỗi nhóm có namespace riêng, ResourceQuota giới hạn CPU/memory requests, và LimitRange buộc container khai báo tài nguyên hợp lý. Cả ba nhóm đều tuân thủ quota. Tuy nhiên, một đợt chạy batch lớn có thể làm tất cả Nodes không còn đủ **allocatable**, một StorageClass cấu hình sai có thể ảnh hưởng những PersistentVolumeClaims từ nhiều namespaces, hoặc một người có quyền sửa ClusterRoleBinding có thể cấp đặc quyền xuyên namespace.

Vấn đề không phải ResourceQuota không hoạt động. Nó chỉ làm đúng công việc của mình **bên trong một namespace**. Kubernetes còn có nhiều đối tượng và giới hạn nằm **ngoài ranh giới namespace**, cùng các hệ thống hạ tầng cloud, network, storage và bảo mật dùng chung. Muốn quản lý cluster đa nhóm an toàn, cần hiểu rõ **namespace bảo vệ được điều gì, không bảo vệ được điều gì, và cơ chế nào phụ trách phần còn lại**.

Bài thuộc chương **Cách ly và hạn mức** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu học tập xuyên suốt là triển khai, cập nhật, quan sát và khắc phục sự cố các workloads bằng cơ chế **desired state** mà không phá khả năng scheduling, storage, network, RBAC hoặc autoscaling toàn cluster.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **namespaced resource** và **cluster-scoped resource** theo API discovery, thay vì suy từ Kind hoặc tên file YAML.
- Giải thích vì sao **Namespace**, **Node**, **PersistentVolume**, **StorageClass**, **ClusterRole**, **ClusterRoleBinding**, **CustomResourceDefinition** và nhiều loại hạ tầng khác không nằm trong quota của một namespace.
- Phân biệt **ResourceQuota**, **LimitRange**, **Node Allocatable**, **scheduler**, **node autoscaling**, **cloud quota** và **billing budget**.
- Nhận diện trường hợp một tài nguyên namespaced như **Service type LoadBalancer** hoặc **PersistentVolumeClaim** kích hoạt việc tạo **tài nguyên ngoài cluster/cluster-wide**.
- Phân biệt **PersistentVolumeClaim (namespaced)** với **PersistentVolume (cluster-scoped)**, **StorageClass (cluster-scoped)** và provider disk thật.
- Hiểu **NetworkPolicy** giới hạn lưu lượng theo các Pod/namespace được chọn nhưng không tự tạo isolation toàn bộ API hoặc hạ tầng node.
- Thiết kế phân quyền **Role/RoleBinding** đối với resources namespaced và **ClusterRole/ClusterRoleBinding** khi thật sự cần cluster-scoped API.
- Giải thích vì sao CRD là cluster-scoped nhưng custom resources do CRD định nghĩa có thể **Namespaced hoặc Cluster**.
- Quản lý các cấu hình chia sẻ như **PriorityClass**, **RuntimeClass**, **IngressClass/GatewayClass**, admission webhooks và CSI resources.
- Nhận diện rủi ro **tenant-created workloads** ảnh hưởng hạ tầng dùng chung dù tenant không trực tiếp sửa Node hay StorageClass.
- Xây dựng lớp governance: RBAC, admission policy, quotas, limits, node pools, placement, cloud IAM, cost budgets và audit.
- Sử dụng các lệnh **kubectl api-resources --namespaced=false**, **kubectl auth can-i**, **kubectl describe quota**, **kubectl describe node** đúng phạm vi.
- Thực hành lab **quan sát trước**, tùy chọn một namespace có ResourceQuota nhỏ; không sửa bất cứ tài nguyên cluster-scoped nào.
- Chẩn đoán Pod Pending, PVC Pending, Service LoadBalancer chậm, quyền Forbidden và autoscaler không cấp thêm capacity mà không nới quota bừa bãi.
- Thiết lập checklist và runbook khi tổ chức triển khai multi-tenancy hoặc tách workloads thành nhiều namespaces.

## 2. Hiểu ranh giới namespace qua sơ đồ

~~~mermaid
flowchart TD
    C["Kubernetes Cluster"] --> N1["Namespace checkout"]
    C --> N2["Namespace analytics"]
    C --> N3["Namespace internal-tools"]
    C --> GLOBAL["Cluster-scoped resources và infrastructure"]
    N1 --> P1["Pods, Deployments, Services, PVCs"]
    N2 --> P2["Pods, Jobs, ConfigMaps, Secrets"]
    N3 --> P3["Pods, Ingresses, NetworkPolicies"]
    GLOBAL --> NODE["Nodes / node pools / Capacity"]
    GLOBAL --> ST["PersistentVolumes / StorageClasses / CSI"]
    GLOBAL --> RBAC["ClusterRoles / ClusterRoleBindings"]
    GLOBAL --> API["CRDs / Admission / PriorityClasses"]
    P1 -. "cùng dùng" .-> NODE
    P2 -. "cùng dùng" .-> NODE
    P3 -. "cùng dùng" .-> NODE
    P1 -. "phụ thuộc" .-> ST
    P2 -. "phụ thuộc" .-> ST
~~~

Namespace cung cấp **phạm vi tên**, đơn vị để gắn **RBAC namespaced, ResourceQuota, LimitRange, NetworkPolicy** và nhiều workflows quản trị. Nó **không phải một cluster con có Nodes, kube-apiserver, storage backend và cloud account riêng**.

### 2.1. Một namespace không là máy chủ hoặc hàng rào vật lý

Hai Pods ở hai namespaces khác nhau có thể:

- Chạy trên **cùng một Node**.
- Cùng sử dụng CNI, kube-proxy/dataplane và DNS.
- Cùng đi qua một Ingress/Gateway controller.
- Sử dụng các PersistentVolumes khác nhau nhưng trên một storage backend.
- Phụ thuộc cùng kube-apiserver/admission webhooks.
- Tạo nhu cầu làm tăng cùng một cloud node pool nếu autoscaler được bật.

Vì vậy **tách namespace không tự cách ly CPU usage thực tế, lỗi Node, kernel, network, I/O storage hay mức độ chi phí cloud**.

### 2.2. API object scope khác phạm vi ảnh hưởng

**Scope** của object trả lời câu hỏi **“object này được định danh trong namespace hay toàn cluster?”**. **Blast radius** trả lời câu hỏi **“thay đổi object có thể ảnh hưởng tới những ai?”**.

Ví dụ:

- Service type **LoadBalancer** là namespaced, nhưng có thể tạo một cloud load balancer, public IP hoặc firewall rule có chi phí/ảnh hưởng mạng lớn.
- PVC là namespaced, nhưng có thể khiến CSI provision một PV cluster-scoped và disk cloud.
- Deployment là namespaced, nhưng tăng replicas có thể khiến node autoscaler tạo thêm instances.
- NetworkPolicy là namespaced, nhưng một egress rule sai có thể làm ứng dụng không gọi được DNS, shared database hay gateway.
- StorageClass là cluster-scoped; một thay đổi default StorageClass có thể ảnh hưởng PVC được tạo sau đó ở nhiều namespaces.

**Phạm vi object không bảo đảm phạm vi tác động giới hạn trong object đó.**

## 3. Tra cứu một resource có namespace hay không

Kubernetes API discovery là nguồn đáng tin hơn việc đoán từ tên resource:

~~~bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources --api-group=storage.k8s.io
kubectl api-resources --api-group=rbac.authorization.k8s.io
~~~

Ví dụ các cột thường gặp:

~~~text
NAME                     APIVERSION                          NAMESPACED   KIND
pods                     v1                                  true         Pod
persistentvolumeclaims   v1                                  true         PersistentVolumeClaim
nodes                    v1                                  false        Node
persistentvolumes        v1                                  false        PersistentVolume
storageclasses           storage.k8s.io/v1                   false        StorageClass
clusterroles             rbac.authorization.k8s.io/v1       false        ClusterRole
~~~

**Đây là đầu ra rút gọn minh họa**, không phải kết quả từ một cluster đã truy cập. Danh sách thực tế phụ thuộc Kubernetes version và CRDs đã cài.

### 3.1. Dùng --namespace không biến resource cluster-scoped thành namespaced

~~~bash
kubectl -n checkout get pods
kubectl get nodes
kubectl get storageclasses
kubectl get clusterroles
~~~

**Pods** có namespace; **Nodes**, **StorageClasses** và **ClusterRoles** không. Việc một phiên bản kubectl chấp nhận cờ **-n** kèm truy vấn cluster-scoped không thay đổi scope thực của API resource.

Để quản lý cluster-scoped resources phải có **quyền cluster-scoped** và quy trình platform được phê duyệt.

### 3.2. Không đoán scope theo nhóm API

Một nhóm API có thể chứa nhiều loại scope:

- Core group **""** có **pods**, **services**, **configmaps** namespaced, nhưng cũng có **nodes**, **persistentvolumes**, **namespaces** cluster-scoped.
- **rbac.authorization.k8s.io** có **roles**, **rolebindings** namespaced và **clusterroles**, **clusterrolebindings** cluster-scoped.
- **storage.k8s.io** có **storageclasses**, **csidrivers**, **csinodes**, **volumeattachments** cluster-scoped.
- **gateway.networking.k8s.io** có những resources như **Gateway**, **HTTPRoute** namespaced và **GatewayClass** cluster-scoped khi CRDs tương ứng được cài.
- Một CRD định nghĩa scope riêng: custom resource có thể Namespaced hoặc Cluster tùy **spec.scope**.

### 3.3. Bảng tham khảo: namespaced và cluster-scoped

| Lĩnh vực | Namespaced API resources | Cluster-scoped API resources |
| --- | --- | --- |
| Workload | Pods, Deployments, StatefulSets, DaemonSets, Jobs, CronJobs | Nodes, PriorityClasses, RuntimeClasses |
| Networking | Services, Endpoints/EndpointSlices, Ingresses, NetworkPolicies | IngressClasses; GatewayClasses nếu Gateway API được cài |
| Storage | PersistentVolumeClaims, VolumeSnapshots nếu snapshot CRDs được cài | PersistentVolumes, StorageClasses, CSIDrivers, CSINodes, VolumeAttachments; VolumeSnapshotContents và VolumeSnapshotClasses nếu snapshot CRDs có cài |
| RBAC | Roles, RoleBindings, ServiceAccounts | ClusterRoles, ClusterRoleBindings |
| API extension | Custom resources có CRD scope Namespaced | CustomResourceDefinitions; custom resources có CRD scope Cluster; APIServices |
| Admission | ResourceQuotas, LimitRanges | ValidatingWebhookConfigurations, MutatingWebhookConfigurations, ValidatingAdmissionPolicies, ValidatingAdmissionPolicyBindings |
| Cluster tenancy | Pods/ConfigMaps/Secrets trong namespace | Namespace objects, Nodes, cluster-level identity/provider controls |

**Không phải mọi loại liệt kê đều tồn tại sẵn trong mọi cluster.** Một số loại là CRDs/extension hoặc phụ thuộc Kubernetes version và platform, đặc biệt Gateway API, snapshot APIs và policy APIs. Hãy kiểm tra discovery trước khi viết RBAC hoặc controller.

## 4. Namespace-scoped ResourceQuota kiểm soát điều gì?

**ResourceQuota** là một object **namespaced**, được admission dùng để giới hạn tổng số lượng objects hoặc tổng resource requests/limits **trong namespace đó** theo các hard quotas đã khai báo.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: checkout
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "20"
    count/configmaps: "30"
    persistentvolumeclaims: "5"
    requests.storage: 100Gi
~~~

**Đây là ví dụ để giải thích, không phải manifest nên apply vào namespace checkout production.** Các hạn mức phải được quyết định theo nhu cầu, quota hiện tại và khả năng cluster; một số giá trị có đơn vị khác nhau.

### 4.1. Ý nghĩa quota fields

| Hard key | Đơn vị/ý nghĩa thường gặp |
| --- | --- |
| **requests.cpu** | Tổng CPU requests được khai báo bởi Pods/containers theo cơ chế tính quota |
| **requests.memory** | Tổng memory requests |
| **limits.cpu** | Tổng CPU limits |
| **limits.memory** | Tổng memory limits |
| **pods** | Số lượng Pods được tính theo ResourceQuota |
| **count/configmaps** | Số object ConfigMap |
| **count/secrets** | Số object Secret |
| **count/deployments.apps** | Số object Deployment, nếu được API/quota hỗ trợ |
| **services** | Số Service objects |
| **services.loadbalancers** | Số Service type LoadBalancer theo quota hỗ trợ |
| **services.nodeports** | Số Service dùng NodePort theo quota hỗ trợ |
| **persistentvolumeclaims** | Số PVCs |
| **requests.storage** | Tổng dung lượng được yêu cầu bởi PVCs |
| **requests.ephemeral-storage** | Tổng ephemeral-storage requests nếu được cấu hình và hỗ trợ |

Quota CPU/memory là **yêu cầu đã khai báo và được admission tính**, không phải tổng CPU usage theo thời gian. Quota không theo dõi hóa đơn cloud để tự tăng giảm hard limits.

### 4.2. Một namespace có quota không hạn chế namespace khác

Giả sử:

~~~text
Namespace checkout: requests.cpu <= 2 CPU
Namespace analytics: requests.cpu <= 4 CPU
Namespace internal-tools: requests.cpu <= 2 CPU

Tổng mức hard quota giả định: 8 CPU
Cluster allocatable thực tế: 6 CPU
~~~

Ba namespaces **đều có thể ở dưới quota của chính mình**, nhưng khi đồng thời yêu cầu nhiều Pods có thể không đủ node capacity để schedule mọi Pod. Quota admission cho phép tạo Pod hợp lệ, còn scheduler đánh giá allocatable/constraints ở từng Node.

Ngược lại, cluster có CPU trống **không làm một namespace tự vượt hard quota**: nếu checkout đã dùng hết requests.cpu=2, Pod mới có thể bị quota admission từ chối, dù nodes còn nhiều CPU.

### 4.3. ResourceQuota không đặt giới hạn trên Nodes hoặc cloud instances

ResourceQuota trong checkout không có quyền kiểm soát:

- Tổng số Nodes trên cluster.
- Instance shape/type hoặc Auto Scaling Group size.
- Số Namespaces được tạo trên cluster.
- Số ClusterRoles/ClusterRoleBindings ở phạm vi cluster.
- Số StorageClasses/PVs do admin hay provisioner tạo ở cấp cluster.
- Tổng chi phí cloud CPU/disk/LB/network xuyên nhiều namespaces.
- Global API Server QPS/etcd resources của cả cluster.

Muốn đặt cluster-wide capacity/cost guardrails cần **node pool limits, cloud quotas/budgets, RBAC/admission, provisioning policies, platform governance** chứ không phải thêm một ResourceQuota vào một namespace tùy ý.

### 4.4. Quota có thể chặn Pod dù HPA đã tăng replicas

Một Deployment/HPA có thể thay **spec.replicas** trong namespace, nhưng ReplicaSet tạo Pod tiếp theo phải vượt quota admission:

~~~text
HPA desired replicas: 10
Namespace quota pods: 5
Pods đã tính quota: 5
ReplicaSet cố tạo Pod thứ 6 -> admission reject
Deployment chưa đủ replicas Ready
~~~

Không nên tăng node autoscaling limits để sửa lỗi này. Xem **ResourceQuota used/hard**, Deployment/ReplicaSet Events và kế hoạch phân bổ ngân sách namespace.

### 4.5. Quota count và tài nguyên thực có thể lệch nhau

**count/configmaps** kiểm soát số ConfigMap objects; nó không đo tổng bytes của object như một chính sách kích thước tùy biến. Giới hạn kích thước API object và admission policies khác có thể áp dụng riêng.

Tương tự **requests.storage** thường tính requested capacity của PVCs, không đo toàn bộ disk snapshots, IOPS, throughput, physical overprovisioning hoặc khoản phí provider ngoài Kubernetes. **Quotas không thay thế resource-specific guardrails.**

## 5. LimitRange có nhiệm vụ khác ResourceQuota

**LimitRange** trong namespace đặt default/min/max hoặc tỉ lệ request/limit cho Pods/containers/PVCs theo những resource types nó hỗ trợ. Nó giải quyết chuyện **mỗi object/container có cấu hình hợp lý**.

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-limits
  namespace: checkout
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      min:
        cpu: 25m
        memory: 32Mi
      max:
        cpu: "1"
        memory: 1Gi
~~~

**Không apply mẫu này vào production ngay**: defaults, max/min phải phù hợp workloads và không tạo conflict giữa requests, limits và ResourceQuota.

| Cơ chế | Câu hỏi chính | Không giải quyết |
| --- | --- | --- |
| **LimitRange** | Từng container/PVC hợp lệ trong namespace không? | Tổng cluster capacity, quyền sửa Node |
| **ResourceQuota** | Tổng usage/requested resources của namespace đã vượt hard limit chưa? | Giới hạn toàn bộ namespaces, cloud spend |
| **Scheduler** | Pod có thể nằm ở Node cụ thể theo requests/affinity/taints? | Billing và ResourceQuota đã cấp |
| **Kubelet/runtime** | Container có tuân CPU/memory limits lúc chạy? | Quyết định cluster-wide allocation |
| **Node autoscaler** | Có cần/có thể tạo thêm Node theo policy/provider? | Tạo thêm quota namespace tự động |
| **Cloud quota/budget** | Provider có cấp được instance/disk/IP và chi phí trong ngưỡng? | Kiểm tra chi tiết từng PodSpec |

### 5.1. Nếu quota yêu cầu requests nhưng Pod thiếu requests

Khi namespace áp ResourceQuota **requests.cpu** hoặc **requests.memory**, Pod thiếu resource requests cần thiết có thể bị admission từ chối. **LimitRange** có thể cung cấp default requests/limits trước khi quota đánh giá trong admission chain được cấu hình, giúp workloads tuân thủ.

Tuy nhiên:

- Default requests quá cao có thể làm Pod khó schedule và lãng phí capacity.
- Default quá thấp làm scheduler xếp Pods dày, gây contention/OOM.
- Quota used có thể thay đổi theo defaulting policy/Pod specs, nên cần kiểm tra object thực sau admission.
- LimitRange không tự biết mỗi Java app cần bao nhiêu heap hoặc memory native.

### 5.2. Không coi limits là reservation trên Node

Scheduler chủ yếu sử dụng **requests** khi quyết định Pod có vừa allocatable, còn CPU/memory limits tác động runtime. Một Node có CPU usage thấp có thể vẫn bị scheduler xem là hết chỗ cho request mới.

Ví dụ:

~~~text
Node allocatable CPU: 2000m
Pods đang có tổng CPU requests: 1900m
CPU usage thực tế: 250m
Pod mới request: 200m
=> Scheduler có thể báo Insufficient cpu, dù top đang thấp.
~~~

Hạn mức namespace không thể tự chuyển reservation sang một Node khác hoặc “nhường CPU” giữa nodes.

## 6. Nodes, capacity, scheduler và autoscaling đều là bài toán toàn cluster

**Node** là resource **cluster-scoped**. Pod trong bất kỳ namespace nào cũng có thể được scheduler xem xét đặt lên một Node nếu đáp ứng scheduling constraints, trừ khi chính sách isolation/placement khác hạn chế.

### 6.1. Node Capacity và Allocatable

Các đại lượng quan trọng:

- **Capacity**: CPU, memory, Pods và extended resources mà Node báo có.
- **Allocatable**: phần có thể cấp cho Pods theo định nghĩa kubelet sau những khoản reserved tương ứng.
- **Allocated requests**: các requests của Pods đã được scheduler xếp lên Node.
- **Actual usage**: tài nguyên được sử dụng tại một thời điểm, có thể lấy qua metrics nếu có.
- **Limits**: giới hạn runtime của containers; không đồng nghĩa scheduling reservation.

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl top nodes
~~~

Lệnh **kubectl top nodes** cần metrics pipeline thích hợp và quyền RBAC; nếu không có metrics API thì lỗi không chứng minh Node thiếu capacity.

### 6.2. Quota không bảo đảm capacity reservation chuyên dụng

Ví dụ namespace analytics được quota **requests.cpu: 8**, nhưng cluster chỉ có 4 CPU allocatable chưa được Pods khác request. Quota=8 nghĩa **tenant được phép khai báo tối đa 8 CPU requests theo namespace quota**, không phải platform đã đặt sẵn 8 CPU node resource cho tenant.

Nếu muốn bảo đảm mức capacity, cần thiết kế thêm:

- Node pools/node groups chuyên dụng hoặc headroom chung đã được tính toán.
- NodeSelector, affinity, taints/tolerations và policy tương ứng.
- Resource allocation/billing governance ở provider.
- Scheduler priority/preemption strategy có kiểm soát.
- PodDisruptionBudget và topology spread để duy trì availability.
- Cost/quotas gắn với capacity thực.

Không gán tenant “guaranteed 8 CPU” chỉ vì một YAML ResourceQuota ghi 8.

### 6.3. Node autoscaler không chịu hạn mức namespace kiểu tổng chi phí

**Cluster Autoscaler** thường điều chỉnh kích thước những node groups đã cấu hình; **Karpenter** trên các nền tảng được hỗ trợ có thể provision NodeClaims theo NodePool/NodeClass constraints. Cả hai phản ứng với nhu cầu scheduling và các policies hạ tầng, không đơn giản là cộng hard limits của ResourceQuota.

Một Pod bị quota admission từ chối sẽ **không trở thành một Pod Unschedulable hợp lệ** để autoscaler xem và cấp Node. Một Pod được quota chấp nhận nhưng Pending do thiếu CPU có thể kích hoạt node autoscaling nếu group/pool/quotas/offerings cho phép.

### 6.4. Node group/NodePool giới hạn ở cấp hạ tầng

Các giới hạn toàn cluster hoặc theo pool có thể gồm:

- Min/max size của node group/managed node pool.
- Limits CPU/memory/instance types, zones, capacity type ở NodePool/provider.
- Cloud VM/vCPU quotas và khả năng cung ứng.
- Subnet IPs và CNI pod IP/maxPods capacity.
- DaemonSet overhead, kubeReserved/systemReserved, disk pressure.
- Storage attach limits, topology và CNI/CSI readiness.
- Pod resource requests/affinity/taints.
- Budget/approval cho scale-up.

**Không có một ResourceQuota namespace nào tự thay thế toàn bộ các giới hạn đó.** Hơn nữa, việc thay min/max/NodePool có thể tác động tất cả tenants, nên phải thuộc platform owner.

### 6.5. Không dùng các controls nguy hiểm để chữa Pending

Khi thấy Pod Pending, đừng tự:

- Xóa Node taints cô lập workloads.
- Giảm CPU/memory requests thiếu căn cứ.
- Đặt tất cả Pods thành system-cluster-critical.
- Tăng node pool max size không qua cost review.
- Xóa Pods của namespace khác để lấy chỗ.
- Sửa ClusterRole để có quyền drain Nodes.
- Thay StorageClass/zone để cố mount một PVC.

Hãy đọc **FailedScheduling Events**, so Node Allocatable và Pod requirements, rồi trao đổi với platform owner nếu bottleneck nằm ở cluster-scoped capacity.

## 7. Storage: PVC có namespace nhưng PV và StorageClass không

Một ví dụ quan trọng nhất về **namespaced request với cluster-scoped impact** là persistent storage.

~~~mermaid
flowchart LR
    PVC["PVC: checkout/data"] --> SC["StorageClass: fast-ssd"]
    SC --> CSI["CSI provisioner / cloud API"]
    CSI --> DISK["Disk / storage backend"]
    CSI --> PV["PersistentVolume cluster-scoped"]
    PV --> PVC
    PVC --> POD["Pod sử dụng PVC"]
~~~

### 7.1. PersistentVolumeClaim là yêu cầu của namespace

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: checkout
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 10Gi
~~~

**PVC checkout/app-data** là namespaced. ResourceQuota checkout có thể giới hạn:

- **persistentvolumeclaims**: số claim.
- **requests.storage**: tổng dung lượng requests.
- Những storage-class-specific quota keys được hỗ trợ, ví dụ **fast-ssd.storageclass.storage.k8s.io/requests.storage** và **fast-ssd.storageclass.storage.k8s.io/persistentvolumeclaims** để tính riêng PVC dùng StorageClass đó.

Nhưng **PVC không chứa bản thân đĩa vật lý** và quota không đảm bảo disk/volume được tạo thành công.

### 7.2. PersistentVolume là cluster-scoped

Sau khi provision/bind, Kubernetes có một **PV** đại diện storage resource được chia sẻ quản trị ở cấp cluster. PV chứa thông tin như:

- Capacity/accessModes.
- StorageClass và driver.
- Reclaim policy.
- Node affinity/topology nếu có.
- ClaimRef khi PV Bound.
- CSI volume handle và các thuộc tính tích hợp backend.

**PV cluster-scoped không có metadata.namespace**, dù nó có thể Bound vào một PVC của namespace checkout. Không dùng **kubectl -n checkout get pv** như thể PV thuộc namespace đó.

Ví dụ lệnh chỉ đọc:

~~~bash
kubectl -n checkout get pvc app-data -o wide
kubectl get pv
kubectl get storageclass
~~~

### 7.3. StorageClass là quyết định nền tảng, không phải cấu hình tenant vô hại

Một **StorageClass** có thể định nghĩa:

- CSI provisioner.
- Parameters của disk type, encryption và provider.
- **reclaimPolicy** mặc định cho PV provision mới.
- **volumeBindingMode** như **WaitForFirstConsumer** hoặc **Immediate**.
- **allowVolumeExpansion**.
- Allowed topologies theo provider.

Sai sót StorageClass/default StorageClass có thể ảnh hưởng PVC được tạo ở **nhiều namespaces**, gây disk type/cost sai, PVC Pending, storage topology conflict, hoặc retention không mong muốn.

**Không trao quyền create/patch StorageClasses cho tenant chỉ cần dùng PVC**. Cho team chọn từ danh sách StorageClasses đã được platform phê duyệt.

### 7.4. ResourceQuota về storage không giới hạn toàn bộ storage bills

Ngay cả khi namespace có **requests.storage: 100Gi**, những nguồn chi phí/rủi ro khác vẫn tồn tại:

- Snapshot và backup data size theo backend.
- Provider disk minimum size và IOPS/throughput.
- Volumes bị orphan/retained ngoài quá trình xóa PVC.
- Existing static PVs chưa có PVC.
- Storage replication, cross-zone/cross-region transfer.
- VolumeSnapshotContents hoặc custom storage CRDs ở cấp cluster.
- Backend quotas theo account, project, region, zone.

**Quota request không đồng nghĩa hóa đơn storage tối đa 100 GiB.** Cần lifecycle và cost monitoring ở provider, cùng policy tạo snapshot, reclaim và orphan detection.

### 7.5. Reclaim policy: Delete và Retain

Một PV có **persistentVolumeReclaimPolicy: Delete** thường được controller/driver xử lý xóa volume backend khi claim giải phóng theo các điều kiện hệ thống; **Retain** giữ PV/backend cho quản trị thủ công.

Đừng sửa reclaim policy hoặc xóa PV/PVC để “giải phóng quota” mà không hiểu dữ liệu:

- **Xóa PVC** có thể dẫn tới xóa disk nếu chính sách Delete.
- **Retain** có thể giữ disk và chi phí dù ResourceQuota của namespace giảm.
- **PVC protection/PV protection/finalizers** có mục đích tránh data loss trong các lifecycle nhất định.
- **Không force delete finalizers** chỉ để làm object biến mất.
- CSI/PV may need storage admin to reclaim volume safely.

### 7.6. Topology còn ảnh hưởng scheduling

Một PVC **Bound** vào volume ở **zone-a** có thể yêu cầu Pod ở node tương thích zone-a. Một NodePool chỉ provision được zone-b không giải quyết Pod Pending đó.

**WaitForFirstConsumer** hỗ trợ chọn binding topology khi consumer Pod được scheduling trong những cấu hình phù hợp, nhưng **không phải chức năng tự động chuyển một PV đã Bound sang zone khác**.

### 7.7. VolumeSnapshots: phân biệt object levels

Nếu snapshot CRDs được cài:

- **VolumeSnapshot** là namespaced và liên kết PVC.
- **VolumeSnapshotContent** thường cluster-scoped, đại diện snapshot content/backend identity.
- **VolumeSnapshotClass** cluster-scoped, chọn driver/policy.
- Snapshot CRD/CSI implementation có lifecycle/quota/policy riêng.

**Không dựa duy nhất vào requests.storage của PVC** để cho rằng mọi snapshot đã được kiểm soát. API snapshot quotas, cloud snapshot inventory, retention/backup controls phụ thuộc hạ tầng và các policies được cài.

## 8. Network: Namespace không phải một firewall tự động

Mặc định Kubernetes networking model cho phép Pods giao tiếp qua network theo khả năng CNI, trừ khi có network/security policies chặn. **Chỉ tạo namespaces riêng không tự chặn Pod A ở checkout gọi Pod B ở analytics**.

### 8.1. NetworkPolicy là namespaced và có scope theo Pods

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-ingress
  namespace: checkout
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

Mẫu này áp cho **mọi Pods trong namespace checkout** và chọn policy ingress có danh sách ingress rules rỗng, nhằm default-deny ingress theo semantics NetworkPolicy khi CNI hỗ trợ.

**Không apply vào namespace đang chạy dịch vụ thật nếu chưa có kế hoạch ingress/DNS/health checks**. Nó có thể làm traffic hợp lệ bị chặn.

NetworkPolicy:

- Có namespace.
- Chọn Pods tại namespace của policy.
- Có thể cho phép từ namespaceSelector/podSelector, CIDR, ports theo syntax.
- Cần CNI plugin thực thi; object tồn tại không tự bảo đảm dataplane chặn traffic.
- Không trực tiếp giới hạn quyền gọi Kubernetes API hay ai được sửa Node/StorageClass.
- Không tự bảo đảm mọi hostNetwork/node-local traffic được kiểm soát như Pod traffic thông thường.

### 8.2. Network isolation và admission/RBAC phải đi cùng nhau

Nếu người dùng có quyền **create/patch NetworkPolicies** trong một namespace, họ có thể mở/chặn traffic theo các policies của namespace đó trong giới hạn provider. Nếu người dùng có quyền sửa **Namespace labels** được network policy selectors tin cậy, họ có thể ảnh hưởng nhiều chính sách liên namespace.

**Bảo vệ labels làm security boundaries** bằng RBAC/admission; không dùng tên namespace hoặc nhãn do tenant tự thay làm bằng chứng đáng tin.

### 8.3. Services và Ingress/Gateway có thể gây tác động ngoài namespace

Một Service namespaced:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: public-api
  namespace: checkout
spec:
  type: LoadBalancer
  selector:
    app: checkout
  ports:
    - port: 443
      targetPort: 8443
~~~

có thể kích hoạt cloud controller tạo load balancer, IP và network rules. **Đây là ví dụ minh họa, không apply**. Một Service type LoadBalancer cần policy kiểm soát exposure, annotations, cost và provider quotas.

ResourceQuota có thể hạn chế số Service LoadBalancer theo khóa **services.loadbalancers**, nhưng:

- Không xác minh mọi Service có private/public exposure đúng policy.
- Không kiểm soát mọi chi phí cloud LB hoặc egress.
- Không thay cloud IAM/firewall.
- Không quyết định TLS, WAF, DNS hoặc Ingress/Gateway routes.
- Không đảm bảo LB controller hoạt động.

### 8.4. GatewayClass/IngressClass ở cấp cluster

**IngressClass** và **GatewayClass** (nếu Gateway API có cài) là cluster-scoped, định nghĩa lớp controller/parameters hoặc cơ chế chọn hạ tầng chung.

Một **Ingress/HTTPRoute** có thể là namespaced nhưng tham chiếu hoặc phụ thuộc vào class/controllers dùng chung. Do đó:

- Application team có thể tạo routes theo quyền được cấp.
- Platform quản lý class/controllers và những giới hạn cross-namespace/reference grants tương ứng.
- Cross-namespace routing của Gateway API có các điều kiện cho phép riêng; không giả định route từ namespace bất kỳ được attach vào mọi Gateway.
- Chuyển default IngressClass/GatewayClass là quyết định ảnh hưởng nhiều tenants.

**Namespace quota không phải traffic shaping hoặc load balancer cost cap.** Cần network governance, cloud quotas/budgets và observability riêng.

## 9. Cluster-scoped RBAC: ranh giới quan trọng của multi-tenancy

RBAC có hai mức quyền thường dùng:

- **Role**: định nghĩa quyền namespaced.
- **RoleBinding**: gắn Role hoặc ClusterRole với subject trong **namespace của Binding**.
- **ClusterRole**: định nghĩa quyền tái sử dụng, có thể gồm namespaced hoặc cluster-scoped resource rules.
- **ClusterRoleBinding**: gắn ClusterRole ở **phạm vi cluster**, cấp quyền theo scope resource.

### 9.1. RoleBinding tới ClusterRole không tự mở toàn cluster

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: read-pod-metadata-example
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-pods-checkout
  namespace: checkout
subjects:
  - kind: ServiceAccount
    name: support-bot
    namespace: checkout
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: read-pod-metadata-example
~~~

Binding này cấp quyền **Pods trong checkout** cho ServiceAccount tương ứng; **không tự cấp quyền read Pods analytics**.

**Đây là một ví dụ toàn cảnh, không apply**: nó có tạo ClusterRole toàn cluster, nên quyền triển khai thuộc platform owner. Để tránh cluster-scoped changes trong lab, dùng Role trong namespace thử nghiệm thay thế.

### 9.2. RoleBinding không cấp quyền Nodes cluster-scoped

Nếu ClusterRole chứa **resources: ["nodes"]** và chỉ được bind bằng RoleBinding ở checkout, binding namespaced đó **không cấp quyền get Nodes** cluster-scoped. Muốn get Nodes cần cơ chế cluster-scoped authorization phù hợp, thường ClusterRoleBinding.

Không dùng RoleBinding với kỳ vọng “đọc một Node trong namespace checkout”: **Node không có namespace checkout**.

### 9.3. Các đặc quyền nguy hiểm cần bảo vệ

- **create/patch nodes**, **node/proxy** hoặc quyền node control khác.
- **create/update namespaces**: có thể ảnh hưởng tenancy/policy selectors.
- **create/patch clusterroles**, **clusterrolebindings**.
- **bind**, **escalate**, **impersonate** RBAC verbs.
- **create/patch storageclasses** hoặc **persistentvolumes**.
- **create/patch validatingwebhookconfigurations**, **mutatingwebhookconfigurations**.
- **create/patch customresourcedefinitions** (mở/đổi API toàn cluster).
- **create/patch priorityclasses**, **runtimeclasses**.
- **create/patch nodepools/nodeclaims** theo autoscaler/provider đã cài.
- Quyền cloud IAM/node pool APIs nằm ngoài RBAC Kubernetes.

Một namespace admin không nên mặc nhiên có toàn bộ các quyền này. Ngoài ra, **create Pods, Deployments, Secrets hoặc ServiceAccounts/token trong namespace** cũng có thể là quyền mạnh, tạo đường truy cập dữ liệu/credential, nên cần least privilege.

### 9.4. Không lạm dụng ClusterRoleBinding

Để cho một CI pipeline triển khai Deployment trong checkout, thường cần **Role/RoleBinding ở checkout**, không cần một ClusterRoleBinding cho phép patch Deployments mọi namespace.

Các controllers thật sự cần watch nodes/all namespaces phải được xét:

- Các resources/verbs tối thiểu.
- Nhóm namespaces được phép quan sát, nếu có thể giảm scope.
- ServiceAccount và token lifecycle.
- Admission/OPA/Kyverno constraints.
- Audit log và rotation.
- Không cấp cluster-admin chỉ vì controller thiếu một quyền không liên quan.

### 9.5. Hạn chế quyền cluster-scoped không chỉ bằng namespace isolation

**Namespace không giới hạn một identity đã được cấp ClusterRoleBinding rộng**. Một người có quyền all namespaces vẫn có thể thao tác nhiều namespaces bất kể chúng có ResourceQuota riêng.

Mỗi tenant cần được bảo vệ bằng **RBAC tổng hợp từ mọi bindings**, admission governance, audit và provider controls. Không dùng ResourceQuota như một cơ chế kiểm soát ai được sửa RBAC.

## 10. Namespace chính nó là cluster-scoped resource

**Namespace object không nằm trong một namespace khác**, nên không thể tạo ResourceQuota “cho namespace cha” để giới hạn số namespaces con như một cây thư mục.

~~~bash
kubectl api-resources --namespaced=false
kubectl auth can-i create namespaces
kubectl auth can-i patch namespaces
kubectl auth can-i delete namespaces
~~~

Các lệnh **auth can-i** kiểm tra quyền, không tạo/sửa/xóa namespace. Không tự cấp các quyền trên trong lab.

### 10.1. Vì sao quyền create namespaces nhạy cảm?

Người có quyền tạo namespaces có thể:

- Tạo nhiều tenancy scopes mới.
- Né những ResourceQuota/LimitRange/NetworkPolicy mà platform chỉ cài ở namespaces hiện hữu, nếu không có policy bootstrap tự động.
- Gây chi phí API objects, controller watches, admission và quản trị.
- Tạo namespaces với labels ảnh hưởng admission/webhook/network policies.
- Đưa workload vào namespace mới chưa được quản trị đúng nếu có quyền tạo Pods tại đó.

Tuy nhiên **create namespace không tự cấp quyền tạo Pod hoặc ClusterRoleBinding** cho user đó. RBAC permissions vẫn được kiểm tra riêng. Rủi ro nằm ở việc tổ hợp quyền và quá trình bootstrap governance.

### 10.2. Cần namespace provisioning workflow thay vì tự do tạo

Một mô hình an toàn có thể dùng:

1. Tenant gửi yêu cầu namespace và mục đích/SLO/budget.
2. Platform kiểm tra owner, isolation requirements, data classification.
3. Controller/GitOps tạo Namespace.
4. Gắn ResourceQuota, LimitRange, PSA labels, NetworkPolicy defaults.
5. Tạo ServiceAccounts, RoleBindings, image/admission rules.
6. Gắn cost allocation labels và workload monitoring.
7. Kiểm tra policy compliance và alerts trước khi tenant triển khai workload.
8. Có vòng đời review, cleanup namespaces không dùng và orphaned resources.

Đây là **onboarding tự động hóa**, không phải tạo Namespace rồi phó mặc mặc định để tenant tự cài mọi chính sách.

### 10.3. Namespace deletion là thao tác có blast radius lớn

Xóa namespace sẽ yêu cầu xóa hàng loạt namespaced resources của namespace đó. Nó có thể dẫn đến:

- Pods/Jobs/Deployments bị xóa.
- Services/Ingress/NetworkPolicies mất đi.
- PVCs bị xóa và có thể tác động disks theo reclaim policy.
- GitOps controllers có thể tạo lại object hoặc gặp lỗi.
- Finalizers/CSI có thể khiến Namespace ở Terminating.

Không dùng **kubectl delete namespace production** để “giải phóng quota”. Trước xóa cần backup, xác minh storage retention, phụ thuộc liên namespace, cloud resources và owner approval.

## 11. CRD là cluster-scoped, nhưng custom resources có thể namespaced

**CustomResourceDefinition (CRD)** là API resource **cluster-scoped**, vì nó đăng ký một loại API/resource cho toàn cluster. Tuy nhiên những **custom resource objects** được tạo dựa trên CRD có thể có scope là **Namespaced** hoặc **Cluster**.

Ví dụ rút gọn từ một CRD giả định:

~~~yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: workloadpolicies.example.platform.io
spec:
  group: example.platform.io
  scope: Namespaced
  names:
    plural: workloadpolicies
    singular: workloadpolicy
    kind: WorkloadPolicy
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                mode:
                  type: string
~~~

**Đây chỉ là cấu trúc minh họa**, không phải CRD nên cài trong lab. CRDs làm thay đổi API surface của cả cluster; cần validation schema, API review, conversion/upgrade strategy và controller owner.

Nếu **spec.scope: Namespaced**, một object custom resource có thể tồn tại dưới **namespace checkout** và, khi tính năng quota tương ứng được cấu hình, có thể chịu object-count ResourceQuota của namespace. Nhưng **CRD definition vẫn không thuộc ResourceQuota checkout**.

### 11.1. Nếu CRD scope là Cluster?

Ví dụ một resource **NodePool** hoặc object cloud capacity của extension có thể là cluster-scoped theo CRD implementation. Nó không có namespace và tenant quota trong namespace không trực tiếp giới hạn số objects hoặc hiệu ứng của resource đó.

Để xác minh:

~~~bash
kubectl api-resources --api-group=example.platform.io
kubectl api-resources --namespaced=false
~~~

Thay API group giả định bằng group thật mà platform xác nhận, không đoán dựa vào tên **NodePool**. Các CRDs/versions có thể thay đổi và không cài sẵn.

### 11.2. CRD có thể tạo bề mặt quyền mới

Khi admin cài CRD:

- API Server có thêm resource group/plural và đôi khi subresources.
- Những ClusterRoles có **wildcard apiGroups/resources/verbs** có thể bất ngờ bao phủ resource mới.
- Controllers có thể watch/all namespaces hoặc tạo objects khác.
- Storage/etcd objects và admission performance có thể tăng.
- Quota dựa trên resource count chỉ hoạt động với những types/scope và policy được cấu hình, không thay quản trị extension.

**Cài CRD là thay đổi cấp cluster**, không phải tùy chỉnh riêng namespace. Cần bảo vệ quyền **create/patch customresourcedefinitions**.

### 11.3. Hạn mức với namespaced custom resources

Kubernetes hỗ trợ những trường hợp **object count quotas** cho namespaced resources, bao gồm custom resources theo cú pháp resource count dạng:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: custom-object-budget
  namespace: checkout
spec:
  hard:
    count/workloadpolicies.example.platform.io: "10"
~~~

Điều kiện: CRD **workloadpolicies.example.platform.io** phải tồn tại và là namespaced resource, cùng tính năng quota count được API server hỗ trợ. **Không apply** đoạn này khi chưa xác nhận CRD và cách quota ghi nhận used/hard ở cluster.

**Object count quota không giới hạn toàn bộ tác động của controller**: một custom resource có thể yêu cầu controller tạo nhiều Deployments, Nodes, cloud disks hoặc network entities. Phải quản lý **hợp đồng controller**, field-level admission, cấp quyền, resource limits và provider quota.

## 12. PriorityClass và preemption: chính sách scheduling dùng chung

**PriorityClass** là một resource cluster-scoped, dù Pods sử dụng PriorityClass đều thuộc namespace.

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: batch-low-priority-example
value: 1000
globalDefault: false
description: "Mức ưu tiên thấp minh họa; không cài vào cluster dùng chung"
~~~

Đây là **ví dụ kiến thức, không apply**. PriorityClass phải được platform quản lý để tránh ảnh hưởng thứ tự scheduling và preemption của nhiều workloads.

### 12.1. Khi Pod sử dụng PriorityClass

~~~yaml
spec:
  priorityClassName: batch-low-priority-example
~~~

Pod dùng một class được định nghĩa cấp cluster. Người dùng namespace không cần quyền **create PriorityClasses** để sử dụng class đã được chấp nhận, nhưng họ có thể cần được hạn chế **quyền dùng class cao** thông qua policy phù hợp.

Một PriorityClass có độ ưu tiên quá cao có thể làm Pods khác bị **preempt** trong điều kiện scheduler hỗ trợ và cấu hình cho phép. Quota CPU/memory vẫn không tự bảo vệ mọi tenant khỏi áp lực priority.

### 12.2. Quota phân loại theo priority là một cơ chế bổ trợ

Kubernetes ResourceQuota có **scopeSelector** hỗ trợ những scope expressions nhất định, trong đó có khả năng phân tách theo **PriorityClass** ở các phiên bản hỗ trợ:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: critical-pod-budget
  namespace: checkout
spec:
  hard:
    pods: "3"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values: ["critical-approved"]
~~~

**Đây là ví dụ quota namespaced và policy class giả định**. Nó chỉ giới hạn những resources thuộc quota scope trong namespace checkout, không tạo một class và không giới hạn tổng số high-priority Pods trên mọi namespaces.

Tính đúng đắn phụ thuộc loại resource quota/scope được hỗ trợ và constraints của Kubernetes version. Cần kiểm tra schema và các quy tắc scope phù hợp trước khi áp vào cluster thật.

### 12.3. Không cho tenant tự tạo PriorityClass

Một tenant muốn workload luôn được schedule trước không nên được tự tạo **cluster-scoped PriorityClass** hoặc dùng mức ưu tiên hệ thống. Platform cần:

- Danh sách approved PriorityClasses.
- Admission policy hạn chế quyền sử dụng các classes nhạy cảm.
- Quotas/limits cho những workload ưu tiên cao.
- PDB, topology/availability planning.
- Audit những thay đổi class hoặc priorityClassName.

**Priority là công cụ lập lịch và preemption, không phải cơ chế bảo đảm tuyệt đối một Pod sẽ luôn chạy** nếu cluster mất toàn bộ nodes/capacity.

## 13. Admission, RuntimeClass và cấu hình hệ thống khác

Có nhiều cluster-scoped objects mà một application tenant ít khi cần sửa trực tiếp:

| Resource | Vai trò | Vì sao cần platform governance |
| --- | --- | --- |
| **RuntimeClass** | Chọn container runtime handler/scheduling overhead theo cấu hình | Có thể ảnh hưởng isolation/runtime assumptions và node compatibility |
| **PriorityClass** | Mức scheduling priority/preemption | Tác động công bằng giữa namespaces |
| **MutatingWebhookConfiguration** | Đăng ký webhook có thể mutate requests | Có thể thêm sidecar/fields, trở thành dependency của mọi API writes |
| **ValidatingWebhookConfiguration** | Đăng ký webhook validate requests | Có thể chặn Deployments/Pods nhiều namespaces |
| **ValidatingAdmissionPolicy** | Policy CEL tại API server theo version hỗ trợ | Cluster-wide policy surface |
| **ValidatingAdmissionPolicyBinding** | Kết nối policy với scope/actions | Có thể gây Deny/Warn/Audit trên nhiều namespaces |
| **CustomResourceDefinition** | Mở rộng schema/API | Có thể thêm resource mới và ảnh hưởng RBAC wildcard |
| **APIService** | Đăng ký aggregated API | Có thể ảnh hưởng discovery và APIs được aggregate |
| **StorageClass** | Chọn storage provisioning parameters | Cost, reclaim, encryption, topology |
| **CSIDriver/CSINode/VolumeAttachment** | Cơ chế CSI thông báo/attachment | Storage availability trên nhiều Nodes |
| **IngressClass/GatewayClass** | Lớp controller cho network entry | Exposure/traffic routing dùng chung |
| **Node/Namespace** | Runtime capacity và tenancy scope | Scheduling, boundaries, lifecycle |

**Không dùng namespace ResourceQuota để quản lý trực tiếp những resources này.** Hãy dùng RBAC, admission policy, GitOps ownership và các guardrails chuyên biệt.

### 13.1. Một admission policy sai có thể gây outage toàn cluster

Giả sử ValidatingWebhookConfiguration match Pod CREATE trong mọi namespaces, **failurePolicy: Fail**, nhưng webhook Service không có endpoints. Kết quả có thể là nhiều controllers không tạo Pods mới được — bất kể quota của namespace của họ còn bao nhiêu.

Cần:

- Narrow rules/selectors.
- Exclude self-owned webhook bootstrap resources theo policy.
- HA backend, TLS cert rotation, monitoring.
- Server dry-run và canary trước khi mở rộng enforcement.
- Break-glass path đã được phê duyệt.

**Namespace quota không bảo vệ cluster khỏi admission webhook tự gây bế tắc.**

### 13.2. RuntimeClass và workload isolation

RuntimeClass có thể đưa Pods tới runtime sandbox hoặc cấu hình node tương thích. Nhưng nó là **cluster-scoped**, trong khi Pod chỉ tham chiếu bằng tên:

~~~yaml
spec:
  runtimeClassName: sandboxed-example
~~~

Đoạn là ví dụ, không tự bảo đảm RuntimeClass tồn tại. RuntimeClass có thể tác động resource overhead/scheduling theo cấu hình. Không cho tenant tự tạo/sửa RuntimeClass và giả định mọi runtime đều có cùng mức isolation.

### 13.3. Admission policy không biến một resource cluster-scoped thành namespaced

Một policy có thể hạn chế **ai được tạo StorageClass** hoặc validate các fields trong StorageClass, nhưng object StorageClass vẫn ở cluster scope. Admission là **lớp kiểm soát**, không thay đổi bản chất namespace của Kubernetes API.

Tương tự, một policy chặn **create Namespace** khi thiếu owner labels không biến Namespace thành con của namespace quản trị.

## 14. Thiết kế multi-tenancy nhiều lớp thay vì chỉ dựa quota

Có thể hình dung isolation như các vòng bảo vệ bổ trợ:

~~~mermaid
flowchart TD
    TEAM["Team / Tenant"] --> NS["Namespace + labels + ownership"]
    NS --> RB["RBAC roles/bindings + ServiceAccounts"]
    NS --> Q["ResourceQuota + LimitRange"]
    NS --> PS["Pod Security Admission / Admission policies"]
    NS --> NP["NetworkPolicy + CNI implementation"]
    RB --> PL["Platform governance"]
    Q --> PL
    PS --> PL
    NP --> PL
    PL --> NODE["Node pools, autoscaler, taints, placement"]
    PL --> STORE["StorageClass/PV/CSI + cost/backup"]
    PL --> NET["Ingress/Gateway/LB/firewall/DNS"]
    PL --> CLOUD["Cloud IAM, quotas, budgets, audit"]
~~~

### 14.1. Tầng namespace ownership

Mỗi namespace nên có:

- Chủ sở hữu rõ: team, cost center, environment.
- Labels/annotations do platform kiểm soát khi dùng làm security boundary.
- Danh mục workload types được phép.
- ResourceQuota tổng theo team.
- LimitRange defaults/min/max.
- RBAC/ServiceAccounts riêng.
- Pod Security Standards/admission policy phù hợp.
- NetworkPolicy baseline với exceptions rõ.
- Retention/lifecycle và cleanup plan.

### 14.2. Tầng platform shared resources

Platform team chịu trách nhiệm:

- Node pools/capacity distribution và upgrade.
- Admission webhooks, CRDs/controllers và API extensions.
- Approved StorageClasses, CSI, backup/snapshot policies.
- IngressClasses/GatewayClasses, public exposure controls.
- PriorityClasses/RuntimeClasses và scheduling policy.
- DNS/CNI/CSI health, cluster monitoring và audit.
- Cloud IAM/resource quotas/budgets.
- Incident recovery khi shared dependencies bị lỗi.

**Namespace team không nên phải có quyền sửa những tài nguyên này** chỉ để triển khai ứng dụng Java hoặc Service của họ.

### 14.3. Resource fairness không tự xuất hiện khi quotas bằng nhau

Một namespace có quota CPU=4 không bảo đảm “mỗi tenant được 4 CPU vật lý”, vì:

- Scheduling phụ thuộc requests, node allocatable và topology.
- Autoscaler có startup delay/capacity shortage.
- ResourceQuota không trực tiếp cắt CPU runtime của cả namespace thành một cgroup chung.
- CPU limits áp theo containers; workloads có thể tranh network, disk, cache, kernel memory.
- Pods có độ ưu tiên và placement khác nhau.
- Stateful PVC/locality có thể buộc một số workloads về nodes nhất định.

Muốn công bằng, cần **capacity planning, requests chính xác, limits hợp lý, node pools/isolation, priority governance và SLO monitoring**.

### 14.4. Soft multi-tenancy và hard multi-tenancy

**Soft multi-tenancy**: các teams tương đối tin cậy chia sẻ cluster, tách namespaces bằng RBAC/quota/policies và có platform operator chung.

**Hard multi-tenancy**: tenants ít tin cậy cần isolation mạnh hơn. Namespace có thể chưa đủ cho các rủi ro **shared kernel, node privilege, API access, side channels, storage/network boundaries**. Tùy yêu cầu, xem xét:

- Dedicated node pools kết hợp runtime sandbox.
- Stronger admission restrictions/Policy-as-Code.
- Separate clusters/control planes/cloud accounts khi blast radius cần cô lập thực.
- Provider IAM/network separation và data classification.
- Multi-cluster governance và backup/DR.

**Không tuyên bố namespaces cung cấp isolation bảo mật ngang với một cluster hoặc VM độc lập.**

## 15. Cloud quota và hóa đơn: ranh giới ngoài Kubernetes API

Một cloud provider thường có quota theo **account/project/region/zone/resource type**, không theo namespace Kubernetes. Ví dụ:

- Tổng số vCPUs/VMs có thể provision.
- Instance family quotas và Spot availability.
- Subnet/IP address capacity.
- Disk count/capacity/IOPS limits, snapshot quota.
- Load balancer/public IP limits.
- Cloud API rate limits.
- IAM policies và budget alerts.

**Kubernetes ResourceQuota không tự đồng bộ các cloud quotas này**.

### 15.1. Một namespace tạo cloud resources như thế nào?

~~~mermaid
flowchart LR
    TEN["Tenant tạo resource namespaced"] --> KAPI["Kubernetes API + Admission"]
    KAPI --> CONT["Kubernetes Controller/CSI/Cloud Controller"]
    CONT --> CLOUD["Cloud API"]
    CLOUD --> INF["VM/Disk/LoadBalancer/IP"]
    INF --> COST["Billing, quotas, service limits"]
~~~

Ví dụ:

- Service type LoadBalancer → cloud load balancer.
- PVC → cloud disk từ dynamic provisioner.
- Deployment tạo nhiều Pending Pods → node autoscaler tạo VMs nếu policy cho phép.
- Ingress/HTTPRoute → ingress/gateway controller có thể cập nhật shared load balancer.
- VolumeSnapshot → backend snapshot nếu snapshot implementation hỗ trợ.

**Một resource namespaced nhỏ có thể kích hoạt chi phí lớn** tùy controller/parameters. Kiểm soát phải xét cả **controller permissions** và **cloud account boundaries**.

### 15.2. Cost attribution không phải cost prevention

Labels như:

~~~yaml
metadata:
  labels:
    app.kubernetes.io/part-of: checkout
    cost-center: checkout-team
~~~

giúp phân bổ chi phí và báo cáo, nhưng **không tự giới hạn billing**. Người có quyền sửa labels có thể gây dữ liệu chargeback không chính xác nếu không có governance.

Cần phối hợp:

- Cloud/provider budgets và alerts.
- Node group/NodePool limits.
- Approved instance classes và storage classes.
- ResourceQuota/LimitRange ở namespaces.
- Admission policies cho Service type LoadBalancer, external IPs, PVC sizes, resource requests/limits.
- Periodic orphaned resources/snapshot/PV inventory.
- Cost allocation tags/labels đáng tin.
- Change approval cho các thao tác tăng giới hạn hạ tầng.

### 15.3. Không coi hard quota là cam kết hóa đơn tối đa

Một Pod với requests.cpu 500m có thể kích hoạt provision một instance mới có cả CPU/memory/daemon overhead và minimum billing; PVC requests.storage 10Gi có thể tạo disk class có chi phí khác nhau; Service LB có phí theo thời gian và traffic.

**Hard quota giới hạn những API-accounting dimensions đã cấu hình**, không tính toàn bộ giá thành provider. Muốn đặt ngân sách, cần cloud billing/budget controls và dự báo theo usage, capacity types và idle resources.

### 15.4. Có một số giới hạn toàn cluster do provider quản lý

Các dịch vụ Kubernetes managed có thể thêm resource limits, project-level policies, quotas hoặc namespace provisioning controls riêng. **Không giả định mọi cloud/provider có cùng API hoặc thuật ngữ.** Cần xác minh từ platform owner và phiên bản dịch vụ đang dùng, thay vì copy thông số AWS/GKE/AKS sang nhau.

## 16. Kiểm soát tài nguyên cluster-scoped theo vòng đời

Đọc một resource và được sửa nó là hai cấp đặc quyền rất khác nhau. Resource cluster-scoped thường cần **owner toàn cụm**, chính sách thay đổi và audit; application team có thể được cung cấp thông tin quan sát phù hợp mà không cần quyền patch/delete.

### 16.1. Ma trận ownership

| Nhóm | Chủ thể chủ yếu | Kiểm soát phù hợp |
| --- | --- | --- |
| Nodes và node pools | Platform/infrastructure | IAM, RBAC, taints, autoscaler policies |
| Namespaces | Tenant onboarding/platform | Namespace lifecycle, admission, ownership |
| PVs và StorageClasses | Storage/CSI platform | RBAC, storage class catalog, reclaim policy |
| ClusterRoles/ClusterRoleBindings | Security/platform | RBAC anti-escalation, audit |
| CRDs và API extensions | API/operator owner | API lifecycle, schema, compatibility |
| PriorityClasses/RuntimeClasses | Scheduling/runtime owner | Admission allowlist, quotas, placement |
| IngressClasses/GatewayClasses | Network platform | Gateway controller, network exposure policy |
| Admission registrations | Security/platform | GitOps, webhook HA, rollback |
| Cloud quotas/budgets | Cloud platform/FinOps | Provider quotas, budgets, alerts |

Một đội platform có thể kiêm nhiều vai trò. Điều quan trọng là xác định **ai được thay đổi**, **ai phê duyệt** và **ai chịu trách nhiệm khi tác động lan sang nhiều namespaces**.

### 16.2. Quyền đọc cluster metadata cũng cần cân nhắc

Thông tin Node, PV, StorageClass hoặc ClusterRoleBinding đôi khi làm lộ topology, internal IPs, storage volume IDs và identities. Không cần cấp **get/list/watch mọi resource toàn cluster** cho người chỉ xử lý một Pod. Có thể cung cấp dashboards đã giảm dữ liệu nhạy cảm hoặc nhờ platform hỗ trợ.

### 16.3. Quy trình thay đổi shared resource

1. Ghi rõ thay đổi và namespaces chịu ảnh hưởng.
2. Review security, network, storage, chi phí tùy resource.
3. Kiểm thử staging/canary.
4. Áp dụng bằng GitOps/IaC/controller được phê duyệt.
5. Theo dõi readiness, SLO và quota/cost.
6. Có rollback và data recovery plan nếu stateful.
7. Ghi lại change record và owner.

**Không patch StorageClass, ClusterRoleBinding hoặc admission webhook trên production để chữa một Pod Pending** mà chưa xác định root cause và blast radius.

## 17. Lab quan sát-first: ranh giới quota namespace

Lab gồm:

- **Cấp A — read-only**: tra API discovery, RBAC, quota và Node/StorageClass metadata nếu được phép.
- **Cấp B — tùy chọn**: một namespace riêng **quota-lab-007 đã được platform tạo sẵn và cấp quyền**, cấu hình ResourceQuota/LimitRange nhỏ, dùng server-side dry-run để quan sát allow/deny. Pod an toàn có thể được tạo thật nếu staging và budget cho phép.

**Không tự tạo hoặc sửa bất kỳ cluster-scoped resource nào** trong lab này. Không đổi Node, Namespace labels, PV, StorageClass, ClusterRole, PriorityClass, NodePool, webhook configuration hay cloud resources.

### 17.1. Điều kiện an toàn

- Cluster **dev/staging/lab**, không phải production.
- Đã xác nhận đúng kubectl context.
- Namespace **quota-lab-007** đã được cấp sẵn, thuộc quyền nhóm học tập và không có workloads của người khác.
- Không có ResourceQuota/LimitRange đang phục vụ hệ thống chung bị ghi đè.
- Có quyền create/get/delete namespaced quotas, limitranges và Pods khi làm Cấp B; không tự tăng RBAC.
- Không tạo PVC, LoadBalancer, Ingress public, Secret thật hoặc hostPath.
- Nếu thực sự chạy Pod, image BusyBox và Linux node được platform cho phép.
- Không cần quyền cluster-admin.
- Nếu thiếu bất kỳ điều kiện nào, dừng ở Cấp A hoặc phân tích YAML mà không apply.

### 17.2. Bước A1 — Xác minh context và scope API

~~~bash
kubectl config current-context

kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources --api-group=storage.k8s.io
kubectl api-resources --api-group=rbac.authorization.k8s.io
~~~

Từ kết quả discovery, đối chiếu:

~~~text
pods:                       namespaced=true
persistentvolumeclaims:     namespaced=true
resourcequotas:             namespaced=true
nodes:                      namespaced=false
persistentvolumes:          namespaced=false
storageclasses:             namespaced=false
clusterrolebindings:        namespaced=false
~~~

Đây là kết quả dự kiến, không phải log đã chạy. Một số extension APIs có thể không có trong cluster; không tự cài CRD để làm bài.

### 17.3. Bước A2 — Hỏi quyền mà không thực thi quyền

~~~bash
kubectl auth can-i list pods -n quota-lab-007
kubectl auth can-i list resourcequotas -n quota-lab-007

kubectl auth can-i list nodes
kubectl auth can-i list persistentvolumes
kubectl auth can-i list storageclasses.storage.k8s.io
kubectl auth can-i create clusterroles.rbac.authorization.k8s.io
kubectl auth can-i create namespaces
~~~

Các lệnh **kubectl auth can-i** chỉ kiểm tra authorization, không tạo Nodes, Namespaces hoặc ClusterRoles. Trên một account least privilege, những phép hỏi quyền create cluster-scoped resources thường trả lời **no**, nhưng kết quả phải theo binding thực tế.

**Get/list/watch và create/patch/delete là những quyền tách biệt**. Có quyền xem Node không đồng nghĩa có quyền thay Node.

### 17.4. Bước A3 — Đọc hạn mức namespace và capacity nếu được phép

~~~bash
kubectl -n quota-lab-007 get resourcequotas,limitranges
kubectl -n quota-lab-007 describe resourcequota
kubectl -n quota-lab-007 get pods,deployments,persistentvolumeclaims

kubectl get nodes -o wide
kubectl get storageclasses
kubectl get persistentvolumes
~~~

Các lệnh cluster-scoped có thể bị RBAC từ chối. Khi đó ghi nhận **thiếu quyền đọc**, không kết luận resource không tồn tại. Nhờ platform cung cấp thông tin capacity đã làm sạch thay vì xin cluster-admin.

Namespace không có quota không có nghĩa tenant được bảo đảm capacity vô hạn. Nó chỉ có nghĩa **không có ResourceQuota object tương ứng được nhìn thấy trong phạm vi truy vấn**, trong khi admission, scheduling và cloud constraints vẫn hoạt động.

**Cấp A không thay đổi trạng thái của bất kỳ object nào.**

### 17.5. Bước B1 — Preflight namespace được cấp riêng

~~~bash
kubectl get namespace quota-lab-007 --show-labels
kubectl -n quota-lab-007 get all,resourcequotas,limitranges,configmaps

kubectl auth can-i create resourcequotas -n quota-lab-007
kubectl auth can-i create limitranges -n quota-lab-007
kubectl auth can-i create pods -n quota-lab-007
kubectl auth can-i delete pods -n quota-lab-007
~~~

**Dừng** nếu namespace không phải của bạn, có workloads do người khác sở hữu hoặc có quota/LimitRange không rõ nguồn gốc. Một namespace có thể chứa ConfigMap do platform tự tạo như **kube-root-ca.crt**; vì vậy không mặc định count/configmaps used bằng 0.

### 17.6. Bước B2 — Lưu quota-lab.yaml

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lesson-quota-007
  namespace: quota-lab-007
spec:
  hard:
    pods: "2"
    requests.cpu: 250m
    requests.memory: 256Mi
    limits.cpu: "2"
    limits.memory: 1Gi
    count/configmaps: "10"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: lesson-limits-007
  namespace: quota-lab-007
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 25m
        memory: 32Mi
      default:
        cpu: 100m
        memory: 128Mi
      min:
        cpu: 10m
        memory: 16Mi
      max:
        cpu: "1"
        memory: 512Mi
~~~

Đây là quota **nhỏ, chỉ áp dụng namespace học tập**, không phải cấu hình tiêu chuẩn cho production.

- Tổng requests.cpu tối đa **250m** trong namespace.
- Tổng requests.memory tối đa **256Mi**.
- Tổng limits.cpu/memory và số Pods/ConfigMaps bị giới hạn theo hard values.
- LimitRange cung cấp defaults và giới hạn tối thiểu/tối đa ở **cấp container**.

**Quota này không tạo giới hạn cho toàn cluster, Nodes, PVs, StorageClasses hoặc Cloud VMs.**

Nếu đã được phép:

~~~bash
kubectl apply --dry-run=server -f quota-lab.yaml
kubectl apply -f quota-lab.yaml

kubectl -n quota-lab-007 get resourcequotas,limitranges
kubectl -n quota-lab-007 describe resourcequota lesson-quota-007
kubectl -n quota-lab-007 describe limitrange lesson-limits-007
~~~

Nếu một policy khác từ chối, xem đúng lỗi và báo platform owner; không sửa admission cluster-wide để làm lab.

### 17.7. Bước B3 — Pod có yêu cầu rất nhỏ

Lưu **quota-safe.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: quota-safe-007
  namespace: quota-lab-007
  labels:
    app.kubernetes.io/part-of: quota-training
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Safe Pod with small explicit requests"
          while true; do sleep 30; done
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

Pod không có PVC, Secret, LoadBalancer, external Service hay token mount. Resource requests thấp; container chạy non-root trên Linux theo các cấu hình restricted phổ biến.

Chỉ chạy **server-side dry-run** trước:

~~~bash
kubectl create --dry-run=server -f quota-safe.yaml
~~~

Dry-run thành công có nghĩa request hiện tại được API admission chấp nhận, **không chứng minh image sẽ Running/Ready hoặc scheduler có đủ Node capacity**.

### 17.8. Bước B4 — Pod vượt namespace CPU quota có chủ đích

Lưu **quota-too-large.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: quota-too-large-007
  namespace: quota-lab-007
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 500m
          memory: 64Mi
        limits:
          cpu: 600m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Tuyệt đối không tạo Pod này thật.** Nó yêu cầu 500m CPU, cao hơn hard quota namespace **250m**. LimitRange per-container max CPU là 1 CPU, nên request và limit của container này **nằm trong giới hạn per-container**, cho phép ta phân biệt lỗi quota tổng với giới hạn từng container.

~~~bash
kubectl create --dry-run=server -f quota-too-large.yaml
~~~

Kỳ vọng khi ResourceQuota đang hoạt động:

~~~text
Error from server (Forbidden):
exceeded quota: lesson-quota-007,
requested: requests.cpu=500m,
used: requests.cpu=...,
limited: requests.cpu=250m
~~~

Đây là **minh họa**, không phải log đã chạy; tên field/thông điệp có thể khác. Các admission policies khác cũng có thể từ chối trước. Nếu dry-run không trả quota rejection, kiểm tra namespace, ResourceQuota status, quota controller và API request thực; **không apply thật** để thử ép lỗi.

### 17.9. Bước B5 — Tùy chọn tạo Pod nhỏ và xem quota accounting

Chỉ nếu cluster staging có chấp thuận capacity/chi phí:

~~~bash
kubectl create -f quota-safe.yaml

kubectl -n quota-lab-007 get pod quota-safe-007 -o wide
kubectl -n quota-lab-007 describe pod quota-safe-007
kubectl -n quota-lab-007 describe resourcequota lesson-quota-007
~~~

Lưu ý:

- API admission thành công khác scheduling thành công.
- ResourceQuota status.used có thể được cập nhật theo cơ chế accounting; quan sát lại nếu số chưa phản ánh ngay.
- Một Pod nhỏ thường được xếp lên node sẵn có, không cần autoscaler tạo node.
- Nếu ImagePullBackOff hoặc FailedScheduling, phải xử lý registry/requests/topology chứ không giảm bảo mật hoặc tăng cloud quota bừa bãi.
- Không tạo PV/PVC/LoadBalancer chỉ để chứng minh ResourceQuota không giới hạn hạ tầng cloud.

### 17.10. Bước B6 — Cleanup đúng phạm vi

~~~bash
kubectl -n quota-lab-007 delete pod \
  quota-safe-007 --ignore-not-found

kubectl -n quota-lab-007 delete resourcequota \
  lesson-quota-007 --ignore-not-found

kubectl -n quota-lab-007 delete limitrange \
  lesson-limits-007 --ignore-not-found
~~~

Không xóa namespaces do platform cấp sẵn, hoặc tài nguyên do người khác tạo. Nếu dùng GitOps, gỡ các manifests ở source of truth để controller không tái tạo objects sau cleanup.

**Bài thực hành không sửa Node, PV, StorageClass, ClusterRole, namespace metadata hoặc cloud resources nào.**

### 17.11. Kết luận quan sát

| Quan sát | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| Node NAMESPACED=false | Node là resource cấp cluster | Người xem có quyền sửa Node |
| ResourceQuota nằm trong quota-lab-007 | Quota chỉ áp dụng namespace đó | Toàn cluster có giới hạn CPU 250m |
| Pod nhỏ dry-run thành công | Request qua admission hiện tại | Pod có node và image chạy thành công |
| Pod 500m dry-run bị quota từ chối | Quota giới hạn declared requests | Node CPU đang cạn |
| Pod nhỏ thật được tạo | Namespace đang dùng quota để accounting | Cloud bill tương ứng đúng CPU requests |
| Không có PV/Node mới | Lab không chủ động provision hạ tầng | Cluster không có CSI/autoscaler |
| Get StorageClass trả Forbidden | Identity thiếu quyền đọc | StorageClass không tồn tại |
| Cleanup quota-lab objects | Objects riêng đã được xóa | Storage/cloud resources khác đã dọn hết |

**Phân biệt rõ quota admission với scheduling, runtime và infrastructure lifecycle là kết quả chính của lab.**

## 18. Case study: cả ba namespaces đều dưới quota nhưng Pods vẫn Pending

Giả sử cluster có hai Nodes:

~~~text
Node-A allocatable CPU: 2000m
Node-B allocatable CPU: 2000m
Tổng CPU allocatable:    4000m

Namespace checkout:    quota requests.cpu=2000m, used=1800m
Namespace analytics:   quota requests.cpu=2500m, used=1600m
Namespace tools:       quota requests.cpu=1000m, used=700m

Tổng requests đã được namespace accounting: 4100m
~~~

Các số là **mô phỏng đơn giản**. Tổng quota used có thể bao gồm Pods chưa schedule và không map trực tiếp tổng reservations của từng Node. Dùng nó để hiểu tại sao **namespace quota và node capacity là hai phép tính khác nhau**.

### 18.1. Cùng dưới quota không có nghĩa đều schedule được

Một Pod analytics request 400m CPU:

- Vẫn dưới namespace quota nếu used hiện 1600m, hard 2500m.
- Có thể tạo Pod object vì ResourceQuota cho phép.
- Scheduler tìm Node phù hợp; nếu các Nodes đã được Pods khác reserve đủ CPU hoặc bị node affinity/taints cản, Pod có thể Pending.
- Cluster Autoscaler/Karpenter chỉ giúp nếu có node group/pool và cloud capacity tương thích, vẫn nằm trong giới hạn platform.

### 18.2. Phương pháp điều tra

~~~bash
kubectl -n analytics describe resourcequota
kubectl -n analytics get pods -o wide
kubectl -n analytics describe pod <pending-pod-name>
kubectl get nodes -o wide
kubectl describe node <candidate-node-name>
~~~

Tập trung vào **FailedScheduling Events** và **Allocated resources** tại Node, không chỉ đo CPU usage theo top.

Nếu node autoscaler không tạo Node, hỏi thêm về:

- Group/pool maxSize hoặc NodePool limits.
- Cloud vCPU quota, subnet IPs và instance offerings.
- NodeSelector/affinity/taints/tolerations.
- DaemonSet overhead và maxPods.
- PVC topology/CSI attach.
- Pod PriorityClass và preemption constraints.

**Không tăng quota namespace nếu scheduler đang báo thiếu Node capacity.** Điều đó có thể chỉ tạo nhiều Pods Pending hơn.

### 18.3. Quota bị từ chối thì sao?

Nếu thông điệp là:

~~~text
Error creating: pods "...": exceeded quota ...
~~~

đây là **admission/accounting cấp namespace**, không phải FailedScheduling. Khi đó:

1. Kiểm tra hard/used và resource request hiệu dụng.
2. Xác định Pods/Jobs cũ không còn cần thiết nhưng vẫn đang được tính quota.
3. Tối ưu requests dựa trên metrics/load test thực, không hạ xuống vô lý.
4. Tăng quota qua platform approval nếu có capacity/budget.
5. Đảm bảo HPA maxReplicas phù hợp hard quota và capacity kế hoạch.

## 19. Case study: PVC còn quota nhưng vẫn Pending hoặc tạo ra chi phí

Một team có quota:

~~~yaml
hard:
  persistentvolumeclaims: "8"
  requests.storage: 200Gi
~~~

Họ tạo PVC mới 40Gi trong khi mới dùng 100Gi. Quota còn đủ nhưng PVC vẫn Pending.

### 19.1. Vì sao PVC có thể Pending?

Một số nguyên nhân độc lập với ResourceQuota:

- StorageClass **fast-ssd** không tồn tại hoặc provisioner chưa hoạt động.
- CSI controller không có cloud IAM hoặc API quota.
- Backend storage không còn disk capacity/IOPS.
- Zone/topology không tương thích consumer Pod.
- StorageClass dùng **WaitForFirstConsumer**, nên PVC có thể đợi Pod scheduling theo đúng thiết kế.
- StorageClass parameters hoặc VolumeBinding policy không phù hợp.
- PV static chưa có matching accessModes/capacity/storageClass.
- Quota/snapshot limits ở cloud provider đã đạt.

### 19.2. Lệnh kiểm tra đúng tầng

~~~bash
kubectl -n checkout get pvc <pvc-name> -o wide
kubectl -n checkout describe pvc <pvc-name>
kubectl get storageclass <storageclass-name> -o yaml
kubectl get persistentvolume
~~~

Nếu không có quyền đọc cluster-scoped StorageClass/PV, nhờ platform/storage team cung cấp phân tích. **Không xin quyền patch StorageClass để một app team tự sửa driver/backend**.

### 19.3. Xóa PVC có thể ảnh hưởng dữ liệu

Một PVC bị xóa sau khi quota đã dùng có thể:

- Giải phóng requests.storage/accounted count.
- Khi PV có reclaimPolicy **Delete**, kích hoạt xóa backend volume trong quy trình controller/CSI.
- Khi reclaimPolicy **Retain**, để lại volume/PV cần xử lý và có thể vẫn tốn phí.
- Tác động backup, snapshots và replication độc lập.

Đừng xóa PVC để tiết kiệm quota mà chưa rõ **dữ liệu nào vẫn còn cần thiết**. Kế hoạch vận hành stateful phải có backup/restore, ownership và audit.

## 20. Case study: quyền namespaced đúng nhưng ClusterRoleBinding sai

Một nhóm support chỉ cần đọc Pods của namespace **checkout**. Platform vô tình tạo:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: broad-pod-reader-example
subjects:
  - kind: ServiceAccount
    name: support-bot
    namespace: checkout
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: broad-pod-reader
~~~

Đây là **binding minh họa, không apply**. Nếu ClusterRole broad-pod-reader cho get/list/watch Pods, thì **ClusterRoleBinding có thể cấp quyền trên Pods của tất cả namespaces**, không chỉ checkout.

### 20.1. ResourceQuota không thu hẹp quyền đã cấp

Một ResourceQuota checkout giới hạn CPU/PVC hoàn toàn **không làm ClusterRoleBinding này bớt hiệu lực**. Cần sửa **binding scope** theo security review.

Thường lựa chọn phù hợp hơn là:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-checkout
  namespace: checkout
subjects:
  - kind: ServiceAccount
    name: support-bot
    namespace: checkout
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: broad-pod-reader
~~~

RoleBinding giới hạn quyền namespaced vào checkout. **Không có nghĩa ClusterRole được xóa hoặc tự trở thành Role**; nó chỉ được tham chiếu trong phạm vi RoleBinding đó.

### 20.2. Ngoài binding mới còn binding khác

RBAC additive allow: nếu identity vẫn có **ClusterRoleBinding cũ**, thêm RoleBinding hẹp **không gỡ quyền rộng**. Phải thu hồi/chỉnh binding rộng thông qua owner/approval.

Kiểm tra quyền hiệu dụng bằng access reviews có thẩm quyền, không chỉ xem một Role:

~~~bash
kubectl auth can-i list pods -n checkout
kubectl auth can-i list pods -n analytics
kubectl auth can-i list nodes
~~~

Lệnh trên kiểm tra identity hiện tại của kubectl; muốn kiểm tra ServiceAccount khác cần impersonation permission hoặc security admin thực hiện SubjectAccessReview. Không tự cấp quyền impersonate để test.

### 20.3. Cluster-scoped RBAC có thể ảnh hưởng nhiều hơn Pod metadata

Đặc biệt nguy hiểm là quyền:

- get/list Secrets ở mọi namespaces.
- create/patch ClusterRoleBindings.
- bind/escalate/impersonate.
- create Pods/Deployments ở mọi namespaces.
- read/write Nodes, StorageClasses, PVs, admission webhooks.

Một tổ hợp các quyền này có thể phá tenancy isolation dù mọi namespace đều có quota chặt.

## 21. Case study: Service namespaced gây chi phí hạ tầng mới

Một tenant có quyền tạo Service trong namespace của mình. Họ triển khai 12 Services type LoadBalancer phục vụ cùng một backend. Mỗi Service là namespaced, nhưng provider có thể tạo một hoặc nhiều load balancer/public IP resources.

### 21.1. Vì sao quota CPU không giúp?

ResourceQuota:

~~~yaml
hard:
  requests.cpu: "2"
  pods: "20"
~~~

không hạn chế riêng **số LoadBalancer Services**. Nếu tổ chức muốn hạn chế theo số lượng, có thể cân nhắc:

~~~yaml
hard:
  services.loadbalancers: "2"
  services.nodeports: "4"
  count/services: "10"
~~~

**Đây là fragment quota tham khảo**; phải ghép vào ResourceQuota namespaced hợp lệ với các keys được API server hỗ trợ. Quota về số lượng **không thay thế** cost cap, network policy, service exposure approval hoặc provider quotas.

### 21.2. Rủi ro ngoài chi phí

- Public exposure không được phê duyệt.
- LB quota của cloud account/region bị dùng hết, tác động tenants khác.
- Firewall rules và DNS configuration tạo attack surface.
- Ingress/Gateway controller bị thay đổi capacity hoặc certificates.
- Services Pending external IP vì provider permissions/quota lỗi.

Giải pháp: approved Ingress/Gateway/shared LB patterns, admission restrictions cho Service type/annotations, quotas phù hợp, cloud IAM/network controls và FinOps monitoring.

### 21.3. Không chỉ xóa LB để giảm hóa đơn

Một cloud LB được tạo bởi controller cần được quản lý qua Kubernetes resource/source-of-truth tương ứng. Xóa cloud LB trực tiếp có thể khiến controller tái tạo nó hoặc tạo trạng thái lệch giữa Kubernetes và provider.

Nếu cần dọn, phối hợp application owner, controller/provider owner và GitOps, xác minh DNS/drain/traffic trước khi loại bỏ hạ tầng.

## 22. Runbook: sự cố của namespace hay tài nguyên toàn cluster?

~~~mermaid
flowchart TD
    A["Workload / API lỗi"] --> B{"API create bị Forbidden?"}
    B -->|Có| C{"Lỗi quota hay RBAC/admission?"}
    C -->|Quota| D["ResourceQuota hard/used trong namespace"]
    C -->|RBAC| E["Identity, RoleBinding/ClusterRoleBinding"]
    C -->|Admission| F["PSA / webhook / policy scope"]
    B -->|Không| G{"Pod object có tồn tại?"}
    G -->|Có, Pending| H["Scheduler, Node Allocatable, taints, topology"]
    G -->|Có, Running lỗi| I["Kubelet/CNI/CSI/app readiness"]
    G -->|Không| J["Controller Events / Pod FailedCreate"]
    H --> K{"Thiếu capacity cluster-scoped?"}
    K -->|Có| L["NodePool/group, cloud quota, IP, storage"]
    K -->|Không| M["Requests/affinity/PV topology"]
    I --> N["Storage/network/runtime owner"]
~~~

### 22.1. Thu thập dữ kiện ở namespace trước

~~~bash
kubectl config current-context

kubectl -n <namespace> get deployments,pods,services,persistentvolumeclaims -o wide
kubectl -n <namespace> get resourcequotas,limitranges
kubectl -n <namespace> get events --sort-by=.metadata.creationTimestamp
~~~

Các thông tin cần ghi:

- Namespace, owner, labels/env.
- Pod/Deployment/Job và time lỗi.
- Lỗi xuất hiện khi API admission hay sau khi Pod tạo.
- Quota hard/used, requests/limits của workload.
- Pod nodeName, Phase/Conditions, FailedScheduling/FailedMount Events.
- PVC/StorageClass, NodeSelector/topology.
- Điều gì thay đổi gần đây: chart, quota, node pool, StorageClass, webhook, cloud limits.

### 22.2. Khi nào cần escalation cấp cluster?

Khi vấn đề nằm ở:

- Node Allocatable/NotReady/pressure.
- Node group/NodePool hết giới hạn.
- StorageClass/CSI/provisioner/VolumeAttachment.
- PV reclaim/finalizers/data integrity.
- CNI/subnet IPs, IngressClass/GatewayClass/shared LB.
- ClusterRoleBinding hoặc admission webhook.
- Cloud provider quotas, IAM, billing.
- Control plane/API Server latency.

Hãy báo platform owner bằng **evidence**, thay vì tự cấp quyền rộng để sửa.

### 22.3. Mẫu escalation

~~~text
Cluster / environment:
Namespace / tenant owner:
Affected workload and first error timestamp:
ResourceQuota hard / used:
Pod events / admission message:
Node requests / allocatable evidence:
PVC / StorageClass / PV topology if relevant:
Shared controller or cluster-scoped resource implicated:
Cloud API/quota/cost symptoms (if available):
SLO/user impact:
Actions already performed:
Proposed safe next action and owner:
~~~

Không chia private credentials, cloud IAM keys, Secret data hoặc thông tin nội bộ nhạy cảm lên kênh không được phê duyệt.

### 22.4. Không chữa sai tầng

| Triệu chứng | Tầng cần xem | Hành động không phù hợp |
| --- | --- | --- |
| exceeded quota: requests.cpu | Namespace ResourceQuota | Tạo thêm Node trước khi xem quota |
| FailedScheduling Insufficient cpu | Scheduler/Nodes/autoscaler | Chỉ tăng ResourceQuota |
| StorageClass not found | Cluster-scoped StorageClass/catalog | Force delete PVC |
| PVC provisioning failed: quota cloud | Cloud/CSI provider | Tăng CPU quota namespace |
| LB external IP pending | LB controller/provider | Chuyển Service thành NodePort bừa bãi |
| User cannot list nodes | Cluster-scoped RBAC | Cấp cluster-admin để xem Nodes |
| Pods không tạo do webhook unavailable | Admission infrastructure | Giảm Pod memory requests |
| ClusterRoleBinding cấp quyền quá rộng | Security/RBAC owner | Thêm một RoleBinding hẹp nhưng giữ binding cũ |
| Namespace deletion kẹt finalizer | Resources/CSI/controller lifecycle | Force remove finalizers không backup |
| NodePool tạo nodes không đúng zone | Infrastructure/placement | Sửa PV nodeAffinity bằng tay |

## 23. Checklist triển khai isolation và quota đa namespace

### 23.1. Khảo sát cluster scope và ownership

- [ ] Đã liệt kê namespaced/cluster-scoped resources bằng **kubectl api-resources**?
- [ ] Mỗi shared resource có owner rõ ràng, source-of-truth và runbook?
- [ ] Quyền **create namespaces** có bị giới hạn đúng nhóm?
- [ ] Quyền **patch/delete namespaces** được review và audit?
- [ ] Có quy trình onboarding Namespace mới với quota/limit/security/network defaults?
- [ ] Có danh mục StorageClasses, IngressClasses/GatewayClasses và PriorityClasses được duyệt?
- [ ] CRDs/APIService/extensions được quản lý theo lifecycle và version?
- [ ] ClusterRoles/ClusterRoleBindings được kiểm tra định kỳ, không có wildcard không cần thiết?
- [ ] Có policy quản trị admission webhook và ValidatingAdmissionPolicy phù hợp?
- [ ] Có inventory shared Nodes, CSI, CNI và cloud capacity?
- [ ] Các cluster-scoped resources có kế hoạch nâng cấp/rollback và blast-radius analysis?

### 23.2. ResourceQuota và LimitRange

- [ ] Mỗi tenant namespace có hard quotas phù hợp nhu cầu thật?
- [ ] Quota CPU/memory requests được tính từ workload measurements, không chỉ ước lượng?
- [ ] Có LimitRange defaultRequest/default/min/max tương thích các workloads?
- [ ] Requests có phù hợp image Java heap/native memory và peak traffic?
- [ ] Có quotas object counts cho Pods/ConfigMaps/Secrets/Services nếu cần?
- [ ] Có quotas PVC count và requested storage?
- [ ] Có xét StorageClass-specific PVC quota keys khi multi-tier storage?
- [ ] Có hạn chế services.loadbalancers và services.nodeports theo policy?
- [ ] Có quota/admission guardrails cho CRD namespaced resources cần thiết?
- [ ] HPA maxReplicas/Job parallelism có phù hợp tổng quota và capacity?
- [ ] Có cảnh báo namespace quota used/hard gần giới hạn?
- [ ] Có runbook phân biệt quota admission reject với FailedScheduling?

### 23.3. Scheduling và capacity toàn cluster

- [ ] Có số liệu Node Capacity/Allocatable/Allocated requests và usage?
- [ ] Có bảo đảm headroom cho workloads critical theo SLO?
- [ ] NodeSelector, taints/tolerations, affinity, topology spread có phù hợp node pools?
- [ ] DaemonSet overhead, maxPods và CNI IP capacity đã được tính?
- [ ] Node autoscaler group/pool limits, min/max và cloud quotas đã được kiểm tra?
- [ ] Không coi ResourceQuota như reservation vật lý cho tenant?
- [ ] PriorityClasses không cho tenants tự tạo/gắn class quá cao?
- [ ] Preemption/PDB ảnh hưởng availability đã được đánh giá?
- [ ] Có cách ngăn một nhóm tạo request lớn gây chi phí bất ngờ?
- [ ] Node upgrade/drain và zone failure có runbook không?
- [ ] Các node pools có security/network isolation phù hợp mức độ tin cậy của tenants?

### 23.4. Storage, network và hạ tầng bên ngoài

- [ ] PVCs dùng StorageClass đã duyệt, đúng encryption/topology/reclaim policy?
- [ ] Có audit PVs/Volumes/Snapshots orphaned và backend cost?
- [ ] Backup/restore được thử trước khi xóa PVC/PV hoặc đổi reclaim policy?
- [ ] RWO/RWOP attach/detach và fencing được xét với stateful workloads?
- [ ] Có policy/quotas cho VolumeSnapshots nếu extension hỗ trợ?
- [ ] NetworkPolicy baseline được áp và CNI thật sự thực thi?
- [ ] Có bảo vệ namespace labels dùng trong NetworkPolicy selectors?
- [ ] Services type LoadBalancer/NodePort được hạn chế theo exposure/cost?
- [ ] IngressClass/GatewayClass, Gateway routes và TLS do owner phù hợp quản lý?
- [ ] Cloud IAM/firewall/IP quota, disk quota và LB quotas được giám sát?
- [ ] Có phân bổ billing theo namespace/team nhưng không nhầm labels là giới hạn chi phí?

### 23.5. Security governance và vận hành

- [ ] Identity của ứng dụng chỉ có RoleBinding namespaced khi đủ?
- [ ] Không có ClusterRoleBinding rộng do nhầm vai trò admin namespace?
- [ ] Cấp quyền bind/escalate/impersonate chỉ cho chủ thể được ủy quyền?
- [ ] Có audit quyền tạo Pods/Deployments và khả năng đọc Secrets gián tiếp?
- [ ] Pod Security Admission/admission policies áp dụng phù hợp từng tenant?
- [ ] Có namespace riêng cho system components cần quyền đặc biệt?
- [ ] Có review quyền cluster-scoped khi thêm CRDs hoặc controllers?
- [ ] Có canary và recovery path khi admission webhook lỗi?
- [ ] Có source-of-truth GitOps cho namespaces và policies?
- [ ] Có ghi nhận ai chịu trách nhiệm khi nhiều namespaces đồng thời bị ảnh hưởng?
- [ ] Cleanup chỉ xóa objects do team sở hữu, không force delete finalizers?
- [ ] Break-glass có phê duyệt, thời hạn, audit và kiểm tra khôi phục trạng thái?

## 24. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Namespace là một cluster nhỏ riêng” | Nó chia scope API/tenancy, vẫn dùng chung control plane/nodes/network |
| “Tạo hai namespaces là đã cách ly network” | Cần NetworkPolicy/CNI và ranh giới network phù hợp |
| “ResourceQuota có thể giới hạn số Nodes” | Nodes là cluster-scoped, có controls khác |
| “Quota 8 CPU bảo đảm được 8 CPU vật lý” | Quota chỉ hạn chế tổng declared requests trong namespace |
| “Namespace quota cũng là cloud spending limit” | Cần provider budgets/quotas và cost controls |
| “LimitRange thay ResourceQuota” | LimitRange kiểm tra/default mỗi object; ResourceQuota tính tổng namespace |
| “requests.cpu bằng CPU usage thực tế” | Requests là scheduler/accounting reservation, usage là metrics runtime |
| “CPU top thấp nghĩa scheduler phải nhận Pod mới” | Requests/allocatable và constraints quyết định |
| “Pod được quota cho phép thì chắc chắn Running” | Sau admission còn scheduling, image, storage và runtime |
| “HPA tăng replicas thì quota sẽ tự tăng” | HPA và ResourceQuota độc lập |
| “Node autoscaler tạo Node khi Pod bị quota từ chối” | Pod không được tạo hợp lệ, không thành tín hiệu unschedulable |
| “Một namespace quota hết nghĩa cluster hết CPU” | Có thể cluster dư CPU nhưng hard quota đã đạt |
| “Mọi đối tượng trong folder namespace đều namespaced” | Phạm vi do API resource định nghĩa |
| “kubectl -n checkout get nodes làm Node thuộc checkout” | Node luôn cluster-scoped |
| “Tất cả resources trong core group đều namespaced” | Nodes/PVs/Namespaces thuộc core group nhưng cluster-scoped |
| “PVC và PV đều nằm trong namespace” | PVC namespaced, PV cluster-scoped |
| “PVC quota tự chặn mọi snapshot/backend bill” | Cần snapshot, storage lifecycle và provider controls |
| “Xóa PVC luôn an toàn vì còn PV” | Reclaim Delete có thể xóa backend data |
| “Retain PV là không còn tốn tiền sau khi xóa PVC” | Disk/backend có thể tiếp tục tồn tại và tính phí |
| “WaitForFirstConsumer chuyển được disk qua zones sau khi Bound” | Hỗ trợ topology ban đầu, không tự migrate volume đã Bound |
| “StorageClass là cấu hình riêng của team” | StorageClass cluster-scoped |
| “Tạo PVC cần quyền sửa StorageClass” | Thường chỉ cần PVC và được chọn class đã duyệt |
| “VolumeSnapshotClass/Content đều namespaced” | Những loại này thường cluster-scoped; VolumeSnapshot namespaced |
| “Quota count ConfigMap đo tổng bytes mọi config” | Count đo số objects, không phải sum bytes tùy ý |
| “Service LoadBalancer trong namespace không tạo tài nguyên ngoài cluster” | Có thể provision cloud LB/IP và phát sinh phí |
| “services.loadbalancers quota là trần hóa đơn LB” | Chỉ hạn chế số lượng Service theo accounting |
| “Ingress/HTTPRoute có namespace nên class/controller cũng có namespace” | IngressClass/GatewayClass cluster-scoped |
| “NetworkPolicy tồn tại nghĩa dataplane thực thi” | CNI phải hỗ trợ thực thi policies |
| “NetworkPolicy tự cấm mọi hostNetwork traffic” | Host/network behavior có giới hạn theo CNI/implementation |
| “ResourceQuota ngăn user patch ClusterRole” | RBAC/admission cấp cluster mới kiểm soát |
| “ClusterRole tham chiếu trong RoleBinding luôn là quyền toàn cluster” | RoleBinding chỉ cấp quyền namespaced trong namespace đó |
| “RoleBinding cho phép get Node cluster-scoped” | Cần cluster-scoped authorization phù hợp |
| “Tạo RoleBinding hẹp tự thu hồi ClusterRoleBinding rộng” | RBAC additive, binding rộng cần được thu hồi |
| “Namespace admin nên tự sửa ClusterRoleBinding” | Quyền đó ảnh hưởng nhiều tenants và cần security review |
| “CRD thuộc namespace nơi operator chạy” | CRD definition là cluster-scoped |
| “Mọi custom resources đều cluster-scoped” | CRD spec.scope có thể Namespaced hoặc Cluster |
| “Namespace quota count CRD sẽ giới hạn controller tạo Node” | Chỉ accounting objects thuộc scope, không cap hiệu ứng hạ tầng |
| “ClusterRole wildcard không tăng quyền khi cài CRD mới” | Wildcard có thể bao phủ API resources mới |
| “PriorityClass thuộc namespace” | PriorityClass cluster-scoped, Pod chỉ tham chiếu |
| “Có PriorityClass cao nghĩa Pod luôn có chỗ” | Scheduling và capacity vẫn có giới hạn |
| “Một ResourceQuota có thể giới hạn số Namespaces toàn cluster” | Namespace object cluster-scoped, cần provisioning governance khác |
| “create namespaces tự cấp quyền Pod ở namespace mới” | RBAC vẫn đánh giá riêng từng resource/verb |
| “Xóa namespace chỉ giải phóng quota” | Có thể xóa tất cả workloads, PVCs và liên quan data/lifecycle |
| “ResourceQuota tự bảo vệ cluster khỏi webhook fail-closed” | Admission infrastructure là dependency khác |
| “Có ClusterRoleBinding rộng thì ResourceQuota sẽ giới hạn quyền đó” | Quota không phải access-control mechanism |
| “Cost allocation labels là cost prevention” | Labels giúp attribution; budget/quota/provider policy mới hạn chế spend |
| “Tất cả NodePools/NodeClaims tồn tại trên mọi Kubernetes cluster” | Phụ thuộc autoscaler/provider/extensions |
| “Cloud quota và Kubernetes ResourceQuota là một thứ” | Khác API owner, phạm vi và units |
| “Namespace riêng đủ cho tenants không tin cậy hoàn toàn” | Có thể cần dedicated node pools/cluster/control plane |
| “Chỉ cần giảm requests là giảm được chi phí chắc chắn” | Có thể tạo contention/OOM và cost vẫn phụ thuộc instance/billing |
| “Không đọc được StorageClass nghĩa cluster không có StorageClass” | Có thể do RBAC |
| “Tăng quota là cách sửa mọi Pod Pending” | Phải phân biệt quota admission với scheduler/infra issues |
| “Force delete PV finalizer là cách dọn an toàn” | Có thể mất dữ liệu/vi phạm CSI lifecycle |

## 25. Câu hỏi tự kiểm tra

1. Namespace có thể giúp quản lý những loại ranh giới nào, và nó **không** cách ly những tài nguyên nào?
2. Dùng câu lệnh kubectl nào để xác định resource có namespaced hay cluster-scoped?
3. Vì sao **Node** không thuộc namespace của Pod đang chạy trên nó?
4. Vì sao cùng một Node có thể chứa Pods từ nhiều namespaces?
5. ResourceQuota và LimitRange khác nhau về mục tiêu, phạm vi và accounting như thế nào?
6. Quota CPU requests có phải cam kết cấp CPU vật lý cho namespace không? Vì sao?
7. Node Capacity, Allocatable, Requests, Limits và Usage khác nhau thế nào?
8. Nếu tổng quotas CPU của nhiều namespaces lớn hơn allocatable cluster, chuyện gì có thể xảy ra?
9. Vì sao một Pod được quota chấp nhận vẫn có thể FailedScheduling?
10. Vì sao một Pod bị ResourceQuota từ chối không phải tín hiệu bình thường để Node autoscaler tạo Node?
11. Để hạn chế scale-up cloud nodes, cần thêm những controls nào ngoài namespace ResourceQuota?
12. HPA maxReplicas liên quan resource quota và node capacity ra sao?
13. CPU usage thấp nhưng Pod Pending Insufficient cpu có thể được giải thích thế nào?
14. PVC khác PV về namespace scope và lifecycle như thế nào?
15. StorageClass ảnh hưởng nhiều namespaces bằng những cách nào?
16. Vì sao quota requests.storage không đồng nghĩa cloud disk bill tối đa?
17. ReclaimPolicy Delete/Retain ảnh hưởng data safety thế nào khi xóa PVC?
18. WaitForFirstConsumer có tự di chuyển một PV đã Bound qua zone khác không?
19. VolumeSnapshot/VolumeSnapshotContent/VolumeSnapshotClass có scope ra sao khi extension được cài?
20. Namespace khác nhau có tự chặn Pod-to-Pod traffic không?
21. NetworkPolicy áp dụng cho Pods trong namespace theo điều kiện nào?
22. Vì sao tên/nội dung labels dùng trong network selector cần được bảo vệ?
23. Service type LoadBalancer có thể kích hoạt tài nguyên cloud nào?
24. Quota services.loadbalancers giúp điều gì và chưa giúp điều gì?
25. IngressClass và GatewayClass khác Ingress/HTTPRoute về scope thế nào?
26. Role, RoleBinding, ClusterRole và ClusterRoleBinding khác nhau thế nào?
27. RoleBinding tới ClusterRole có cấp quyền Pods toàn cluster không?
28. Khi nào quyền đọc Nodes cần ClusterRoleBinding?
29. Vì sao thêm một RoleBinding hẹp không gỡ quyền đã cấp bằng ClusterRoleBinding rộng?
30. Những đặc quyền nào cho phép một identity sửa hoặc bypass ranh giới multi-tenant?
31. Vì sao **CustomResourceDefinition** luôn là cluster-scoped nhưng custom resource có thể có namespace?
32. API discovery giúp kiểm tra custom resource scope ra sao?
33. Object count quota cho namespaced CRD có giới hạn số cloud instances controller tạo không?
34. PriorityClass có scope gì và có thể gây rủi ro công bằng scheduling ra sao?
35. ScopeSelector PriorityClass của ResourceQuota có tự tạo một PriorityClass object không?
36. Namespace object có nằm trong một namespace cha không?
37. Vì sao quyền create namespaces cần provisioning workflow và policy bootstrap?
38. Kubernetes ResourceQuota có hạn chế người dùng xóa namespace không?
39. Một admission webhook bị lỗi có thể chặn nhiều namespaces dù từng namespace quota vẫn còn không?
40. Cloud IAM/vCPU quota/subnet IP limits khác namespace quotas ở những tầng nào?
41. Vì sao labels cost-center không tự giới hạn cloud spend?
42. Với hard multi-tenancy, tại sao namespace có thể chưa đủ và có thể cần separate clusters?
43. Trong lab, vì sao tài khoản thử nghiệm không được tự tạo hoặc sửa StorageClass/ClusterRole?
44. Vì sao Pod 500m bị quota 250m từ chối ngay cả khi Node có CPU trống?
45. Server-side dry-run thành công có chứng minh Pod sẽ Ready không?
46. Nếu kubectl get pv báo Forbidden, kết luận nào là đúng?
47. Khi PVC Pending mà namespace quota còn dư, bạn sẽ kiểm tra những nguồn nào?
48. Nếu một team deploy nhiều LoadBalancer Services, tác động cost/quota có thể lan sang ai?
49. Khi xử lý sự cố có dấu hiệu cluster-scoped, cần ghi những bằng chứng nào trước khi escalation?
50. Trước khi thay đổi NodePool, StorageClass, ClusterRoleBinding hoặc admission policy, cần kiểm tra blast radius và rollback như thế nào?

**Ghi nhớ:** **Namespace tổ chức và giới hạn tài nguyên có namespace, nhưng không phân chia cluster thành những hạ tầng độc lập.** **ResourceQuota** và **LimitRange** chỉ áp dụng theo phạm vi và resource accounting được cấu hình; chúng **không tự giới hạn Node, PersistentVolume, StorageClass, ClusterRoleBinding, CRD, PriorityClass, IngressClass, NodePool hoặc cloud budgets**. Một Pod/PVC/Service nằm trong namespace vẫn có thể phụ thuộc hoặc kích hoạt hạ tầng dùng chung; quotas về CPU, storage hay số object không bảo đảm scheduler capacity, data retention hoặc chi phí cloud tối đa. Phải kết hợp **RBAC/admission, namespace onboarding, NetworkPolicy/CNI, StorageClass/CSI lifecycle, node pool/autoscaling guardrails, provider IAM/quotas/budgets và monitoring**. Khi sự cố xảy ra, phân biệt **admission quota**, **scheduler/Node capacity**, **storage/network/controllers** và **quyền cluster-scoped** trước khi thay đổi chính sách, giữ source of truth và hạn chế blast radius trên nhiều tenants.





