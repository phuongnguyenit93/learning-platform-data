# Thêm, thay thế hoặc loại bỏ node cùng quản lý vòng đời máy bên dưới

Trong Kubernetes, một **Node** là tài nguyên API đại diện cho một máy có thể chạy Pod, còn máy thật có thể là VM, instance trên cloud, máy vật lý hoặc một thực thể do hệ thống quản lý hạ tầng tạo ra. **Thêm hoặc xóa object Node không đồng nghĩa tạo hoặc hủy máy**. Kubelet trên máy đăng ký Node và báo trạng thái về control plane; hệ thống cấp phát hạ tầng (cloud node pool, autoscaler, Machine controller, Terraform hoặc quy trình quản trị máy vật lý) mới chịu trách nhiệm về vòng đời compute. Nếu nhầm hai lớp này, người vận hành có thể xóa sai tài nguyên, làm Pod mất kết nối, hoặc khiến workload stateful cùng lúc có hai tiến trình ghi vào một volume.

Bài thuộc chương **Vận hành node** của module điều phối Kubernetes. Sau bài này, người học có thể lập kế hoạch thêm node, thay thế node lỗi/cũ và loại bỏ node an toàn; phân biệt các trạng thái `Ready`, `NotReady`, `SchedulingDisabled`; hiểu `cordon`, `drain`, `uncordon`, PodDisruptionBudget (PDB), DaemonSet, PVC và các giới hạn của autoscaler; đồng thời kiểm chứng rằng **máy bên dưới, object Node và workload** đã đi tới trạng thái mong muốn.

> **Quy ước môi trường:** các ví dụ dùng cluster thử nghiệm, node `worker-2`, namespace `app` và Deployment `web`. Phần lớn lệnh đầu bài chỉ đọc; các lệnh thay đổi như `cordon`, `drain`, `uncordon`, xóa Node hoặc thao tác hạ tầng đều được đánh dấu rõ. Thay đúng tên tài nguyên, xác nhận quyền và runbook trước khi thực hiện trên production.

## 1. Hai vòng đời cần phối hợp: Node của Kubernetes và máy thực tế

### 1.1. Đường đi từ một máy mới tới một Pod chạy được

```mermaid
flowchart TD
    I["IaC / Node pool / Autoscaler / Quản trị máy"] --> M["Tạo VM / Instance / máy vật lý"]
    M --> B["Chuẩn bị OS, runtime, kubelet, mạng, định danh"]
    B --> J["Kubelet khởi động và đăng ký Node vào API server"]
    J --> N["Node object: labels, taints, capacity, conditions"]
    N --> R{"Node Ready và đủ điều kiện scheduling?"}
    R -->|Chưa| X["Kiểm tra kubelet, CNI, runtime, taint, capacity"]
    R -->|Có| S["Scheduler có thể chọn Node cho Pod phù hợp"]
    S --> P["Kubelet tạo Pod qua runtime, CNI và CSI"]
    P --> W["Ứng dụng Ready và nhận traffic"]
    N -.-> O["Node controller / cloud-controller-manager"]
    O -.-> N
```

Hệ thống hạ tầng cung cấp **compute**; kubelet cung cấp **khả năng tham gia cluster**; scheduler quyết định Pod nào được đặt lên Node; CNI và CSI cho phép Pod có mạng và storage. Trong cụm tự quản lý, đội vận hành thực hiện bootstrap và join; trong cụm managed, node pool hoặc controller nhà cung cấp thường tự động hóa nhiều bước.

Một Node có thể đã tạo được trong API nhưng vẫn không chạy Pod vì kubelet chưa khỏe, container runtime lỗi, CNI chưa sẵn sàng, taint chưa được gỡ, hoặc Pod yêu cầu tài nguyên/topology không phù hợp. Ngược lại, một VM đang chạy ngoài cloud **chưa chắc** đã đăng ký thành Node.

### 1.2. Phân biệt các thực thể

| Thực thể | Ai thường quản lý? | Xóa/thay đổi ảnh hưởng gì? |
| --- | --- | --- |
| **Object `Node`** trong Kubernetes API | Kubelet đăng ký; control plane/controllers cập nhật các phần trạng thái được phép | Xóa object chỉ thay đổi bản ghi API; **không bảo đảm** VM/instance bị tắt |
| **Kubelet** trên máy | Agent/runtime của node, hệ thống cấu hình máy hoặc node image | Ngừng kubelet làm mất heartbeat và điều phối Pod; process ứng dụng có thể vẫn chạy |
| **VM, cloud instance, máy vật lý** | Cloud provider, node group, autoscaler, Machine API hoặc quản trị hạ tầng | Tắt/hủy máy làm mất compute và có thể mất dữ liệu local |
| **Node group / pool / MachineSet** | Hệ thống cấp phát máy, IaC và autoscaler tùy cụm | Điều chỉnh số lượng, image/version, zone, cấu hình máy; có thể tạo/hủy nhiều node |
| **Pod trên Node** | Scheduler, kubelet và workload controller (Deployment, StatefulSet, Job...) | Khi node rời cluster, Pod thường phải bị chấm dứt/tạo lại tùy controller và trạng thái |
| **PV/PVC, backend storage** | CSI, storage controller và backend | Dữ liệu có vòng đời riêng; loại bỏ node không tự bảo đảm detach, fencing hoặc di chuyển dữ liệu |

Với Cluster API, có thể có CRD `Machine` / `MachineDeployment` quản lý các máy. Với cluster managed, tên resource tương đương có thể là *node pool*, *managed node group*, *autoscaling group* hay cấu trúc riêng. **Không giả định cluster nào cũng cài Cluster API hoặc một autoscaler cụ thể.**

### 1.3. Worker node khác control-plane node

Bài này chủ yếu nói về **worker node**. Thay control-plane node có thể liên quan tới etcd quorum, certificate, API server endpoint và cơ chế HA; quy trình riêng của nền tảng phải được tuân thủ. Không dùng runbook xóa worker để tự ý loại bỏ control-plane node, đặc biệt với cụm tự quản lý.

Trong cụm managed, node control plane thường do nhà cung cấp vận hành và người dùng chỉ quản lý worker pool theo giao diện được hỗ trợ. Với cụm tự quản lý, cả worker và control plane có thể thuộc trách nhiệm đội platform, nhưng tiêu chí backup/quorum và thứ tự thay máy hoàn toàn khác.

## 2. Đọc sức khỏe và khả năng nhận workload của Node

### 2.1. Node không có “phase” giống Pod

`kubectl get nodes` thường hiển thị `Ready`, `NotReady` hoặc `Ready,SchedulingDisabled`. Đây là **tóm tắt condition và cờ scheduling**, không phải một phase duy nhất phản ánh mọi vấn đề.

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node worker-2
kubectl get node worker-2 -o yaml
```

Những trường then chốt:

| Trường | Ý nghĩa |
| --- | --- |
| `metadata.name` | Danh tính Node trong Kubernetes; cần đối chiếu máy thực tế trước mọi thao tác |
| `metadata.uid` | UID của object Node; giúp phát hiện object đã bị xóa rồi đăng ký lại cùng tên |
| `spec.providerID` | Định danh instance do cloud provider/cloud-controller-manager cung cấp nếu có |
| `status.addresses` | Các địa chỉ Node mà Kubernetes biết, như InternalIP/Hostname |
| `status.nodeInfo` | Phiên bản kubelet, container runtime, OS image, kernel và kiến trúc CPU |
| `status.conditions` | Các đánh giá như `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure` |
| `status.capacity` | Tài nguyên tổng thể Node báo cáo |
| `status.allocatable` | Tài nguyên có thể phân phối cho Pod sau phần dành riêng/overhead liên quan |
| `spec.unschedulable` | `true` khi Node bị cordon, scheduler không đặt Pod thông thường mới vào đó |
| `metadata.labels`, `spec.taints` | Nhãn và ràng buộc quyết định loại Pod nào có thể chạy |
| `status.volumesAttached` / `volumesInUse` | Gợi ý volume đang được Node sử dụng, khi plugin cung cấp thông tin |

Kubelet báo heartbeat/thông tin trạng thái; trong nhiều cụm còn có `Lease` ở namespace `kube-node-lease` để cập nhật nhịp tim hiệu quả hơn. Nếu được phép:

```bash
kubectl -n kube-node-lease get lease worker-2 -o yaml
kubectl get node worker-2 -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}{"\n"}'
kubectl get node worker-2 -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get node worker-2 -o jsonpath='{.spec.providerID}{"\n"}'
```

`Ready=Unknown` thường cho thấy control plane không còn nhận thông tin đủ tin cậy từ Node, **không chứng minh máy đã tắt**. Node bị mất kết nối API server có thể vẫn chạy process và ghi vào storage. `Ready=False` có thể phản ánh sự cố runtime, mạng hoặc điều kiện cụ thể; cần xem `reason`, `message`, Event và log kubelet khi có quyền.

Các condition áp lực cũng cần đọc đúng dấu: `DiskPressure=False` là **không** phát hiện áp lực đĩa; `MemoryPressure=True` mới là dấu hiệu áp lực bộ nhớ. Các taint tự động như `node.kubernetes.io/not-ready`, `unreachable` có thể ảnh hưởng scheduling và eviction; taint có vai trò, ngữ nghĩa và thời gian xử lý khác nhau.

### 2.2. Node `Ready` chưa chắc đủ khả năng chạy Pod mới

Một Node `Ready=True` có thể không được scheduler chọn vì:

- `spec.unschedulable=true` do `cordon`;
- taint `NoSchedule`/`NoExecute` không được Pod toleration;
- `requests.cpu` hoặc `requests.memory` của Pod vượt tài nguyên `allocatable` còn phù hợp;
- số Pod/IP cấp cho Node đã chạm ngưỡng hoặc CNI/IPAM hết địa chỉ;
- `nodeSelector`, node affinity, topology spread hoặc pod anti-affinity không thỏa;
- PV có `nodeAffinity` giới hạn vào một Node/zone khác;
- PodSecurity/admission, quota hoặc các giới hạn khác khiến Pod không được tạo/đặt.

```bash
kubectl describe node worker-2
kubectl get nodes --show-labels
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl -n app get pods -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

`Allocatable` **không phải tài nguyên còn trống tại thời điểm đọc**; scheduler xét yêu cầu resources đã đặt, và trạng thái `kubectl top node` (nếu Metrics Server hoạt động) chỉ cho biết mức dùng gần hiện tại. Một Node CPU thấp nhưng đã nhận nhiều CPU requests vẫn có thể không đặt thêm Pod.

### 2.3. Xác định quyền trước khi thay đổi

```bash
kubectl auth can-i get nodes
kubectl auth can-i patch nodes
kubectl auth can-i delete nodes
kubectl auth can-i list pods --all-namespaces
kubectl auth can-i create pods/eviction -n app
kubectl auth can-i get poddisruptionbudgets -n app
```

Các lệnh kiểm tra quyền Kubernetes API **không chứng minh quyền thao tác máy** trong AWS/GCP/Azure, hệ thống ảo hóa hoặc phần cứng. Quyền cordon/drain và quyền xóa instance thường thuộc các vai trò khác nhau. Nếu được cung cấp qua GitOps/IaC, nguồn cấu hình node pool cũng là đối tượng phải cập nhật, nếu không máy có thể được tự động dựng lại.

## 3. Lập kế hoạch trước khi thêm hoặc thay thế Node

### 3.1. Đặt mục tiêu và tiêu chí chấp nhận

Các lý do thường gặp gồm tăng capacity, thay máy lỗi, nâng OS/kernel/runtime/kubelet, luân chuyển image/certificate, chuyển vùng sẵn có, giảm chi phí hoặc loại bỏ instance không còn được hỗ trợ. Mỗi mục tiêu cần tiêu chí rõ ràng:

- **Capacity:** thêm đủ `allocatable`, giới hạn số Pod/IP, CPU/memory, ephemeral storage, số volume attach.
- **Topology:** chọn đúng region/zone, pool, CPU architecture, architecture-specific image, topology labels và PV locality.
- **Khả dụng:** giữ số Pod Ready, kết nối và request quan trọng trong khi chuyển máy; không làm mất quorum.
- **Phiên bản:** kubelet/container runtime/CNI/CSI và OS image phải nằm trong ma trận tương thích với control plane và addon đang chạy.
- **Bảo mật:** máy được cấp định danh bootstrap hợp lệ, quyền IAM/workload identity tối thiểu, patch và disk encryption theo quy định.
- **Quan sát:** node metrics, logs, runtime và Event khả dụng ngay sau khi đăng ký.
- **Hoàn nguyên:** khi Node mới không đạt Ready hoặc Pod thất bại, có cách ngừng rollout, giữ Node cũ và sửa pool/image.

Không nên thêm Node chỉ để giải quyết Pod `Pending` mà chưa đọc Event: nếu Pod bị `FailedScheduling` do affinity sai hoặc PVC không bind, thêm một máy cùng cấu hình có thể không thay đổi kết quả.

### 3.2. Kiểm tra yêu cầu scheduling và dung lượng thật

```bash
kubectl get nodes -o wide
kubectl describe node worker-2
kubectl -n app describe pod <pending-pod>
kubectl -n app get deployments,statefulsets
kubectl get storageclasses
kubectl get pv
```

Các placeholder như `<pending-pod>` phải thay bằng tên Pod đang có thật. Lệnh `kubectl get pv` là cluster-scoped, có thể bị RBAC từ chối. Nếu vấn đề là `0/5 nodes available: insufficient cpu`, hãy đối chiếu tổng CPU request đang đặt và tài nguyên Node mới sẽ có. Nếu là `node(s) had volume node affinity conflict`, cần xem zone/locality của PV. Nếu do taint riêng cho GPU, Node mới cần đúng tài nguyên, label và taint, không chỉ tăng số máy.

**Headroom và failure domain:** ba replicas trên cùng một Node không giúp chịu được khi Node đó bị mất. Khi thay Node, cần dự phòng capacity cho Pod chuyển đi và xét phân tán theo Node/zone. `topologySpreadConstraints`, affinity và PDB giúp biểu đạt mục tiêu, nhưng phải thử khả năng scheduling khi một Node rời cụm.

### 3.3. Chuẩn hóa image và cấu hình máy

Một máy mới đủ điều kiện tham gia thường cần:

1. OS/kernel được hỗ trợ, đồng bộ thời gian, DNS và route cần thiết.
2. Container runtime như containerd và kubelet cấu hình cgroup/CRI tương thích.
3. CNI tương ứng với cluster; IPAM, Pod CIDR, MTU và policy phù hợp.
4. CSI node plugin và quyền truy cập backend nếu có workload dùng volume.
5. Cấu hình kubelet, certificate/bootstrap identity và kết nối an toàn tới API server.
6. Label, taint, `providerID`/instance identity và topology đúng như thiết kế.
7. Node metrics, logging, endpoint hardening và firewall theo tiêu chuẩn.

Tránh tạo một máy “giống Node cũ” bằng cách sao chép nguyên certificate riêng, khóa riêng hoặc danh tính máy; định danh kubelet và trust bootstrap phải theo quy trình cấp phát được hỗ trợ. Không lưu bootstrap token hoặc kubeconfig chứa credential trong ví dụ công khai/ticket.

## 4. Thêm Node: thao tác ở tầng hạ tầng trước, kiểm chứng ở Kubernetes sau

### 4.1. Với cụm managed có node pool

Hướng thao tác thông thường:

1. Kiểm tra cấu hình mong muốn của node pool: machine type, zone, image, labels, taints, autoscaling bounds và số lượng máy.
2. Sửa cấu hình qua **IaC hoặc API node pool được tổ chức dùng**; nếu autoscaler quản lý kích thước, tránh chỉnh tay đối nghịch với cơ chế tự động.
3. Theo dõi máy được provision, bootstrap và đăng ký tới API server.
4. Kiểm tra Node `Ready`, `providerID`/IP đúng, CNI/CSI DaemonSet hoạt động.
5. Xác minh Pod phù hợp được scheduling, networking và storage thực sự hoạt động.
6. Ghi cập nhật vào change/incident và cân nhắc hoàn nguyên nếu Node mới lỗi.

Tên thành phần khác nhau giữa EKS, GKE, AKS và hệ thống khác; ví dụ có thể là managed node group, node pool, autoscaling group hoặc NodePool của provisioning controller. **Không có một lệnh `kubectl create node` chung để tạo VM.** Cụm có Cluster API có thể dùng custom resource `Machine`; chỉ xem/tác động nếu CRD đó thực sự được cài và nằm trong quyền quản lý được giao.

### 4.2. Với cụm tự quản lý

Ở cụm dùng `kubeadm`, việc thêm worker thường gồm provision máy, cài runtime/kubelet phiên bản phù hợp, chuẩn bị mạng, rồi chạy lệnh `kubeadm join` **được cấp bởi quản trị viên cluster** với endpoint và token/discovery certificate hash hợp lệ. Lệnh cụ thể phụ thuộc cluster, phiên bản và phương án bootstrap; không đưa token/certificate thật vào tài liệu.

Ví dụ hình dạng chung, **không thể chạy nguyên văn**:

```text
# Thao tác trên máy worker mới, theo tài liệu bootstrap của cluster:
kubeadm join <api-endpoint> --token <short-lived-bootstrap-token> \
  --discovery-token-ca-cert-hash sha256:<trusted-ca-hash>
```

Sau khi join, đừng chỉ xác nhận Node có tên trong API. Cần chứng minh kubelet, container runtime, CNI, CSI, DNS, firewall và workload thực tế chạy đúng. Việc xóa hoặc reset cấu hình `kubeadm` là một quy trình khác với xóa Node API và phải dùng runbook tương ứng khi **loại bỏ** máy.

### 4.3. Kiểm chứng Node mới

```bash
kubectl get nodes -o wide
kubectl describe node <new-node>
kubectl get node <new-node> -o yaml
kubectl get pods -A --field-selector spec.nodeName=<new-node> -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Cần xem:

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Identity | Node name, UID, InternalIP, `providerID` khớp đúng instance/máy |
| Kubelet và runtime | `Ready=True` ổn định, phiên bản và runtime tương thích |
| Labels/taints | Đúng node pool, zone, architecture, role; taint khởi tạo được gỡ đúng quy trình |
| Network | CNI Pod trên Node khỏe; Pod có mạng/DNS/Service connectivity phù hợp |
| Storage | CSI node plugin đăng ký nếu cần, Pod có thể mount PVC tương thích |
| Capacity | `allocatable` và giới hạn Pod/IP/volume phù hợp với tính toán |
| Scheduling | Một Pod thử nghiệm/Pod workload được phép có thể chạy và Ready |
| Observability | Log, metric, Node condition và cảnh báo đang ghi nhận được |

Node mới `Ready` nhưng pod sandbox lỗi `FailedCreatePodSandBox` có thể do CNI/IPAM. Pod `ContainerCreating` kẹt `FailedMount` có thể do CSI. Những vấn đề này phải xử lý trước khi chuyển workload quan trọng khỏi Node cũ.

## 5. Thay Node: nguyên tắc “dự phòng → chuyển tải → thu hồi máy cũ”

Thay Node xảy ra khi cần đổi image/version, thay VM lỗi hoặc đưa một instance không còn đạt chuẩn ra khỏi cụm. Trong một cụm phục vụ production, **chuỗi an toàn** thường là có đủ capacity thay thế, kiểm soát scheduling mới trên Node cũ, thực hiện eviction hợp lệ, xác nhận workload ổn định, rồi mới loại bỏ compute.

```mermaid
flowchart TD
    A["Đánh giá Node cũ: owner, pods, volumes, PDB"] --> B["Chuẩn bị Node/capacity thay thế"]
    B --> C{"Node mới Ready và đáp ứng workload?"}
    C -->|Không| D["Dừng thay thế, sửa bootstrap/CNI/CSI/capacity"]
    C -->|Có| E["Cordon Node cũ"]
    E --> F["Drain có kiểm soát bằng Eviction API khi áp dụng"]
    F --> G{"Pod đã chuyển đi và dịch vụ khỏe?"}
    G -->|Chưa| H["Xử lý PDB, shutdown, local data, storage, quorum"]
    H --> F
    G -->|Có| I["Xác minh process cũ, PVC/detach, traffic, state"]
    I --> J{"Có thể hủy máy an toàn?"}
    J -->|Không| K["Dừng và chuyển tuyến hạ tầng/storage"]
    J -->|Có| L["Đưa máy cũ ra khỏi node pool / terminate theo runbook"]
    L --> M["Dọn Node API nếu cần, xác nhận không còn tài nguyên mồ côi"]
```

Sơ đồ thể hiện quyết định, không phải lệnh tự động. Bước “Dừng thay thế” đặc biệt quan trọng với StatefulSet, Node mất liên lạc hoặc volume cũ chưa được fencing.

### 5.1. Lấy danh sách Pod thực sự nằm trên Node

```bash
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl describe node worker-2
kubectl get pdb -A
kubectl get pv
kubectl get volumeattachments.storage.k8s.io
```

Không dựa vào mỗi `kubectl get pods -n app`; Node có thể chạy Pod của nhiều namespace, DaemonSet hệ thống, StatefulSet, Job, agent logging, storage plugin và Pod không có controller.

Phân loại ảnh hưởng:

| Loại Pod trên Node | Cần làm gì trước drain? |
| --- | --- |
| **Deployment/ReplicaSet** | Kiểm tra replicas Ready, capacity thay thế, rolling update và readiness |
| **StatefulSet** | Kiểm tra ordinal, PDB, quorum/leader, PVC/CSI, an toàn writer cũ và thời gian detach |
| **Job/CronJob** | Kiểm tra tác vụ in-flight, checkpoint, retry/ack và tính idempotent |
| **DaemonSet** | Chấp nhận agent sẽ ngừng khi máy hủy; `drain --ignore-daemonsets` không xóa các Pod DaemonSet |
| **Static Pod/mirror Pod** | Không xử lý bằng drain thông thường như Pod do controller; phải dùng runbook của thành phần sở hữu |
| **Pod không có controller** | Sau khi xóa không tự được tạo lại; cần kế hoạch thay thế riêng |
| **Pod dùng `emptyDir` / local volume** | Có thể mất dữ liệu node-local; xác minh có thể bỏ hoặc đã migrate |
| **Pod có PVC/PV** | Kiểm tra access mode, topology, VolumeAttachment và thao tác shutdown ứng dụng |

Với Node có GPU, local disk, network attachment hoặc topology đặc thù, việc chuyển Pod sang một Node “Ready” khác vẫn có thể không xảy ra do yêu cầu scheduling khác nhau.

### 5.2. Cordon: ngăn Pod thông thường mới được đặt lên Node

**Lệnh thay đổi cluster, chỉ dùng khi đã được phép:**

```bash
kubectl cordon worker-2
```

Cordon thiết lập `spec.unschedulable=true`. Điều này ngăn scheduler đặt Pod thông thường mới lên Node; **không dừng Pod đang chạy** và không tương đương chặn mọi cơ chế tạo Pod (chẳng hạn DaemonSet hoặc Pod có cơ chế binding đặc biệt).

Xác minh:

```bash
kubectl get node worker-2
kubectl get node worker-2 -o jsonpath='{.spec.unschedulable}{"\n"}'
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
```

Nếu thao tác thay Node bị hủy và Node cũ đã được xác minh khỏe, có thể mở lại scheduling:

```bash
# Lệnh thay đổi: chỉ uncordon khi Node đủ điều kiện nhận workload.
kubectl uncordon worker-2
```

Không uncordon một Node đang lỗi kubelet, network, storage hoặc vừa bị cô lập vì lý do bảo mật.

### 5.3. Drain: yêu cầu di chuyển hoặc dừng Pod có kiểm soát

**Lệnh thay đổi cluster, chỉ chạy theo lịch bảo trì/runbook được duyệt:**

```bash
kubectl drain worker-2 --ignore-daemonsets --timeout=15m
```

Lệnh `kubectl drain` thường cordon Node trước rồi sử dụng **Eviction API** đối với Pod phù hợp, nhờ đó PDB có thể điều tiết các gián đoạn tự nguyện. Nó chờ các Pod thuộc phạm vi drain rời khỏi Node cho tới timeout/điều kiện kết thúc; một lệnh drain báo thành công không thay thế kiểm tra ứng dụng hoặc storage.

Những tùy chọn cần hiểu đúng:

| Tùy chọn | Ý nghĩa | Lưu ý vận hành |
| --- | --- | --- |
| `--ignore-daemonsets` | Bỏ qua Pod do DaemonSet quản lý trong quá trình drain | **Không xóa** Pod DaemonSet; agent sẽ mất khi máy tắt |
| `--delete-emptydir-data` | Cho phép drain các Pod có dữ liệu `emptyDir` | Chấp nhận **mất dữ liệu `emptyDir`**; chỉ dùng khi đã xác minh an toàn |
| `--force` | Cho phép drain tiếp với Pod không có controller quản lý | **Không giống** `kubectl delete pod --force --grace-period=0`; không bảo đảm Pod được tạo lại |
| `--disable-eviction` | Dùng delete thay Eviction API | Có thể **bỏ qua bảo vệ PDB**; không dùng để vượt PDB thông thường |
| `--grace-period` | Override thời gian graceful termination cho Pod được drain (nếu dùng) | Đừng rút ngắn tùy tiện đối với ứng dụng đang có giao dịch |
| `--timeout` | Giới hạn thời gian client chờ drain | Timeout không chứng minh tất cả Pod đã dừng hoặc node đã an toàn |
| `--pod-selector` | Lọc Pod mục tiêu | Có thể bỏ sót Pod; không dùng làm bằng chứng Node đã rỗng |

Vì Pod có `emptyDir`, Pod unmanaged hoặc PDB chặn, lệnh drain có thể dừng với cảnh báo. Đó là tín hiệu cần **đánh giá nguyên nhân**, không phải yêu cầu thêm mọi cờ force cùng lúc.

Ví dụ chỉ khi ứng dụng xác nhận dữ liệu `emptyDir` là cache tái tạo được:

```bash
# Chỉ dành cho lần drain đã được xét và chấp nhận mất emptyDir.
kubectl drain worker-2 --ignore-daemonsets --delete-emptydir-data --timeout=15m
```

Tránh tự động thêm `--force` và `--disable-eviction` để “cho qua” mọi lỗi. Chúng có thể làm mất workload hoặc vi phạm mục tiêu khả dụng.

### 5.4. PodDisruptionBudget (PDB) và khoảng dự phòng

PDB giúp giới hạn một số gián đoạn **tự nguyện** khi thành phần dùng Eviction API. Ví dụ, ứng dụng 3 replica có PDB `minAvailable: 2`, nếu hiện chỉ có 2 Pod khỏe thì `disruptionsAllowed` thường là 0; yêu cầu drain một Pod thuộc PDB có thể bị từ chối/chờ.

```bash
kubectl get pdb -A
kubectl -n app describe pdb web-pdb
kubectl -n app get deployment web -o wide
kubectl -n app get pods -o wide
```

Đọc `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` và selector của PDB; xác nhận PDB thực sự chọn Pod cần di chuyển. **PDB không bảo vệ trước Node chết, container crash hay lệnh xóa Pod trực tiếp không qua eviction.** Nó cũng không tự tạo thêm capacity hoặc thay chính sách `RollingUpdate`.

Khi drain kẹt PDB:

1. Kiểm tra Pod đang Ready và nguyên nhân replica thiếu khỏe.
2. Xác định Node mới/zone mới đủ capacity, tình trạng quota và scheduling.
3. Kiểm tra readiness/probe, service endpoint và dependencies.
4. Xem PDB có phản ánh mục tiêu khả dụng thực hay quá chặt so với số replica hiện hữu.
5. Sửa nguyên nhân/cấu hình qua chủ sở hữu ứng dụng và quy trình thay đổi; thử lại evacuation khi `disruptionsAllowed` phù hợp.

Không xóa PDB hoặc tắt Eviction API chỉ vì muốn hoàn tất bảo trì đúng giờ. Với database có quorum, **PDB không thay thế cơ chế consensus/leader election**.

### 5.5. Kubelet shutdown, finalizer và Pod đang Terminating

Khi Pod bị yêu cầu xóa, API server có thể ghi `metadata.deletionTimestamp`, sau đó kubelet gửi tín hiệu dừng và dọn container/volume. `Terminating` trên `kubectl get pods` thường là trạng thái hiển thị, không phải `status.phase` độc lập. Một Pod dừng lâu có thể vì ứng dụng drain request, `preStop`, finalizer, lỗi container runtime hoặc Node không phản hồi.

```bash
kubectl -n app get pod <pod-name> -o yaml
kubectl -n app describe pod <pod-name>
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Trước khi force delete một Pod kẹt trên Node không liên lạc được, phải xác minh **process cũ có còn sống** và có đang truy cập dữ liệu hay không. `kubectl delete pod --force --grace-period=0` có thể xóa object API mà **không đợi xác nhận** process trên Node đã dừng. Với StatefulSet/PVC, việc tạo Pod mới cùng danh tính trong khi writer cũ còn sống là rủi ro hỏng dữ liệu.

Với lỗi Node nghiêm trọng, nhóm hạ tầng có thể cần fencing máy cũ theo runbook (chặn khả năng truy cập storage/mạng hoặc xác minh instance đã tắt), rồi mới cho phép Pod thay thế ghi dữ liệu. Không coi `Node NotReady` là bằng chứng fencing.

### 5.6. Kiểm tra workload đã thực sự chuyển đi

```bash
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl -n app get deployment web -o wide
kubectl -n app rollout status deployment/web --timeout=120s
kubectl -n app get endpointslices -l kubernetes.io/service-name=web -o yaml
kubectl get volumeattachments.storage.k8s.io
```

Lệnh `rollout status` chỉ thích hợp nếu Deployment `web` thực sự tồn tại và nằm trong phạm vi ứng dụng quan sát. Pod DaemonSet có thể vẫn còn trên Node sau drain. Với StatefulSet, kiểm tra `readyReplicas`, Pod ordinal, PVC attach và trạng thái ứng dụng riêng; không đánh giá bằng Deployment rollout.

Dấu hiệu thành công không chỉ là “Node không còn Pod thuộc Deployment”: còn phải xem Ready replicas, traffic, lỗi 5xx, latency, queue backlog, job chưa hoàn thành, database quorum, volume detach/reattach và Pod mới không liên tục restart.

## 6. Loại bỏ Node: thứ tự tháo máy và cập nhật API

### 6.1. Đưa máy khỏi hệ thống quản lý đã tạo nó

Sau khi drain và xác nhận rủi ro dữ liệu được xử lý, cần cập nhật **nguồn cấu hình mong muốn của hạ tầng**:

- Với managed node pool: giảm/đổi thành viên theo node pool, thay machine image hoặc loại máy thông qua API/console/IaC được hỗ trợ; theo dõi quy trình thay node của nhà cung cấp.
- Với Cluster API: thay đổi/delete resource `Machine` hoặc replica ở controller thích hợp nếu hệ thống đó thực sự quản lý node.
- Với autoscaler: chọn cơ chế scale-down/consolidation và cấu hình bảo vệ Pod đúng chuẩn, tránh hai công cụ cùng điều chỉnh một node group.
- Với máy vật lý/tự quản: đưa Node ra khỏi pool vận hành, kiểm tra workload/volume, dừng kubelet và reset bootstrap thông tin khi thích hợp, sau đó thu hồi hoặc cấp lại máy theo chính sách bảo mật.

**Lệnh `kubectl delete node worker-2` chỉ xóa Node object khỏi Kubernetes API.** Nó không mặc nhiên xóa VM, xóa đĩa, detach volume hay hủy thông tin định danh đã được phát hành. Nếu kubelet trên máy cũ còn chạy và có quyền đăng ký, Node cùng tên có thể xuất hiện lại. Ngược lại, xóa VM trước khi drain có thể gây gián đoạn và khiến Pod chờ eviction/reconciliation.

Sau khi máy cũ đã thực sự được thu hồi và không còn cơ chế quản lý tự động cần Node object, có thể cần dọn object Node còn sót theo quy trình:

```bash
# Lệnh thay đổi, chỉ sau khi xác minh máy cũ đã ngừng/thu hồi an toàn:
kubectl delete node worker-2
```

Một số nền tảng tự xóa object Node khi node pool/instance bị loại bỏ; không nhất thiết cần lệnh thủ công. Điều quan trọng là không tạo ra hai hệ thống “sở hữu” vòng đời khác nhau: không sửa instance bằng tay nếu IaC/node group ngay sau đó sẽ tái tạo nó ngoài dự định.

### 6.2. Cẩn thận với Node name và identity bị dùng lại

Khi một máy mới dùng lại hostname/Node name cũ, cần đối chiếu `metadata.uid` của Node API, `spec.providerID`, InternalIP và instance ID. Tránh nhầm Pod/volume cũ trên Node cũ với Pod mới trên Node đã đăng ký lại. Với cloud-controller-manager, `providerID` có thể được bổ sung sau registration; nếu identity vẫn trống, cần hiểu mô hình cluster trước khi kết luận.

Kubelet certificate hoặc bootstrap identity phải được thu hồi/luân chuyển theo chính sách. Không chỉ xóa object Node rồi xem như đã hoàn tất thu hồi quyền truy cập máy cũ.

### 6.3. Hệ quả của scale-down tự động

Cluster Autoscaler, Karpenter hoặc cơ chế tương đương có thể loại Node khi thiếu nhu cầu sử dụng hay tối ưu chi phí. Điều này liên quan đến requests, Pod không thể di chuyển, PDB, DaemonSet, Node labels/taints, PV topology và giới hạn nhóm. Một số cơ chế có chú thích/chính sách tránh disruption; cú pháp và hành vi phụ thuộc giải pháp, phiên bản và cấu hình.

Không gán Node `unschedulable` vĩnh viễn hoặc tạo PDB quá nghiêm khiến autoscaler không thể hoàn tất scale-down. Ngược lại, không để autoscaler tự thu hồi Node đang giữ writer dữ liệu mà ứng dụng chưa có cơ chế đảm bảo an toàn. Cần kiểm tra chính sách node disruption của nền tảng và áp dụng một nguồn quản lý mong muốn nhất quán.

## 7. Nâng cấp node, cập nhật OS và xoay vòng image

Một cách phổ biến để cập nhật Node là **thay thế bằng máy mới dùng image/version đã chuẩn hóa** (rolling replacement), thay vì chỉnh sửa trực tiếp từng máy rồi không thể tái tạo cấu hình. Tuy vậy, khi chạy cụm tự quản, đôi khi runbook nâng kubelet/runtime hoặc kernel tại chỗ được sử dụng. Chọn theo hỗ trợ nền tảng và khả năng rollback.

### 7.1. Điều kiện trước nâng cấp

- Kiểm tra khả năng tương thích kubelet với API server theo chính sách version skew hiện hành của cluster; không tùy ý để kubelet đi trước control plane ngoài phạm vi hỗ trợ.
- Kiểm tra container runtime/CRI, cgroup driver, OS/kernel, CNI, kube-proxy, CSI và addon node-level.
- Kiểm tra Pod yêu cầu architecture, kernel feature, hostPath, GPU driver, local disk hoặc device plugin.
- Xác nhận image có bootstrap script, credential provisioning và logging/metrics được kiểm thử.
- Kiểm tra PDB, capacity dư, lịch bảo trì và khả năng rollback node pool/image.
- Giữ tỷ lệ thay thế nhỏ lúc đầu (canary) và tăng dần sau khi đo đủ thời gian.

### 7.2. Một chu kỳ canary

1. Tạo một Node mới với image mục tiêu và để nó gia nhập cluster.
2. Xác minh Node Ready, CNI/CSI, metrics và workload thử nghiệm có giao tiếp Service/volume được.
3. Chọn một Node cũ có Pod ít rủi ro, cordon/drain theo điều kiện của `kubectl drain`.
4. Theo dõi Pod mới Ready, traffic, error rate, storage và độ trễ.
5. Khi đạt, đưa Node cũ ra khỏi node pool và tiếp tục batch nhỏ kế tiếp.
6. Khi thất bại, tạm dừng kế hoạch, giữ capacity dự phòng và rollback qua node image/pool cũ theo runbook.

Không dựa vào duy nhất `kubectl get nodes` hiển thị version mới để kết luận nâng cấp hoàn thành; runtime, network, storage và khối lượng công việc thực tế mới quyết định tính tương thích.

## 8. Sự cố thường gặp khi thêm/thay/xóa Node

### 8.1. Máy đã provision nhưng Node không xuất hiện

**Dấu hiệu:** cloud console báo instance `running`; `kubectl get nodes` chưa có Node mới.

**Nhánh điều tra:** kiểm tra kubelet/service bootstrap, container runtime, DNS/route tới API endpoint, chứng thực kubelet, cấu hình CA, firewall, cloud identity và Node register permission. Với node pool managed, tra log bootstrap của provider/node group và lỗi provisioning. Đừng tạo Node object thủ công như cách sửa khi kubelet chưa đăng ký thành công.

**Bằng chứng:** instance ID, launch template/image version, kubelet logs, thời gian instance tạo, API endpoint, lỗi TLS/authentication đã lọc token.

### 8.2. Node xuất hiện nhưng NotReady

**Dấu hiệu:** Node mới có tên trong API nhưng `Ready=False` hoặc `Unknown`, Pod hệ thống/CNI trên Node không khỏe.

**Nhánh điều tra:** `kubectl describe node`, Node conditions, Lease heartbeat, Event kubelet, CNI plugin, runtime, cgroup config, disk/network. Kiểm tra DaemonSet cho CNI và CSI node plugin có đủ toleration, resource và quyền. Không chuyển workload production sang Node này chỉ vì object đã tồn tại.

### 8.3. Node Ready nhưng Pod Pending

**Dấu hiệu:** Node Ready, nhưng scheduler vẫn báo `0/N nodes available` hoặc `FailedScheduling`.

**Nhánh điều tra:** resource requests so với allocatable/đã cấp phát, taints/tolerations, nodeSelector, affinity, topology spread, giới hạn Pod/IP, PV node affinity, architecture, quota. Nếu pending do `Insufficient cpu`, số CPU “đang rảnh” từ `top` có thể không liên quan vì scheduler dùng requests.

### 8.4. Drain kẹt vì PDB hoặc Pod không thể di chuyển

**Dấu hiệu:** `kubectl drain` lặp thông báo eviction bị từ chối hoặc cảnh báo Pod do DaemonSet, `emptyDir`, unmanaged Pod.

**Nhánh điều tra:** `kubectl get/describe pdb -A`, readiness và số replica, Pod owner, dữ liệu `emptyDir`, Job đang xử lý, local PV, quorum. Hãy phục hồi availability hoặc lập phương án xử lý đúng cho Pod, không thêm `--disable-eviction --force` mặc định.

### 8.5. Pod mới bị Multi-Attach hoặc FailedMount

**Dấu hiệu:** Pod của StatefulSet được thay sang Node khác, PVC vẫn Bound, Event báo `Multi-Attach error` hoặc `FailedMount`.

**Nhánh điều tra:** Pod cũ đã thật sự kết thúc chưa, Node cũ còn hoạt động không, VolumeAttachment có trỏ Node cũ không, CSI/volume backend có detach được không. `ReadWriteOnce` là điều kiện truy cập theo Node trong nhiều driver, không phải khóa giao dịch. Không xóa VolumeAttachment, PVC/PV hoặc force detach khi chưa xác minh writer cũ và quy trình fencing.

### 8.6. Node bị xóa khỏi API nhưng VM vẫn chạy

**Dấu hiệu:** `kubectl get node` trả NotFound, trong khi instance còn ở cloud; sau đó Node cùng tên có thể đăng ký lại.

**Nhánh điều tra:** ai đang quản lý instance, kubelet vẫn chạy không, node pool có desired count ra sao, IaC/GitOps có drift không, credential kubelet còn hợp lệ không. Xác nhận lifecycle máy qua nguồn quản lý hạ tầng rồi xử lý trong hệ thống đó; không coi object biến mất là thu hồi máy thành công.

### 8.7. Node bị thay xong nhưng lưu lượng tăng lỗi

**Dấu hiệu:** Deployment replica Ready giảm trong quá trình drain, HTTP 5xx/connection reset tăng, có request đang xử lý bị ngắt.

**Nhánh điều tra:** readiness, startup/liveness probes, graceful SIGTERM và `preStop`, `terminationGracePeriodSeconds`, EndpointSlice terminating endpoints, PDB, capacity của Pod còn lại, retry/idempotency phía client. Một Pod bị drain an toàn theo Kubernetes chưa đủ đảm bảo logic request hoàn thành đúng ở tầng ứng dụng.

## 9. Trình tự thao tác chuẩn cho một đợt loại Node trong lab

Bài thực hành dùng **worker node thử nghiệm không chứa dữ liệu quan trọng**, có Node hoặc capacity dự phòng. Lệnh thay đổi ở phần này **chỉ dùng khi được phép**.

### Bước 1: Ghi baseline

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl describe node worker-2
kubectl get pdb -A
kubectl -n app get deployment web -o wide
kubectl -n app get endpointslices -l kubernetes.io/service-name=web -o yaml
```

Trước khi sửa, ghi thêm Node UID/providerID, Pod list, PVC/local storage, số replicas và metric error/latency. Nếu có Pod stateful, static Pod, local PV hoặc chưa thể xác nhận process/volume, **dừng thực hành** và chọn Node khác.

### Bước 2: Chuẩn bị Node thay thế

Dùng công cụ quản lý node pool/IaC của môi trường lab để bổ sung capacity hoặc chọn một Node khỏe còn trống. Sau đó kiểm tra:

```bash
kubectl get nodes -o wide
kubectl describe node <replacement-node>
kubectl get pods -A --field-selector spec.nodeName=<replacement-node> -o wide
```

Xem condition Ready, labels, taints, network/CSI và scheduling. Không tiến hành drain nếu Pod thay thế không thể chạy vì thiếu CPU, topology hoặc storage.

### Bước 3: Cordon và drain có kiểm soát

```bash
# Hai lệnh sau thay đổi cluster, chỉ trong lab hoặc theo change được phê duyệt.
kubectl cordon worker-2
kubectl drain worker-2 --ignore-daemonsets --timeout=15m
```

Nếu drain báo PDB/`emptyDir`/unmanaged Pod, **đọc message và xử lý đúng nhóm nguyên nhân**. Không tự thêm các cờ bỏ qua bảo vệ. Nếu quyết định chưa an toàn, giữ Node đã cordon để điều tra; khi bỏ kế hoạch và Node còn khỏe, có thể `kubectl uncordon worker-2` có kiểm soát.

### Bước 4: Kiểm chứng workload

```bash
kubectl get pods -A --field-selector spec.nodeName=worker-2 -o wide
kubectl -n app get pods -o wide
kubectl -n app rollout status deployment/web --timeout=120s
kubectl -n app get endpointslices -l kubernetes.io/service-name=web -o yaml
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Tiêu chí: Pod thuộc workload đã chuyển hoặc kết thúc như dự kiến; Ready replicas đủ; traffic và hoạt động nghiệp vụ còn đúng; không còn volume attach vào Node cũ nếu chuẩn bị tháo máy. DaemonSet Pod có thể vẫn hiện, vì drain thường bỏ qua chúng.

### Bước 5: Thu hồi compute qua nguồn quản lý

Theo runbook lab, đưa instance `worker-2` ra khỏi node pool hoặc shutdown/terminate VM bằng **cơ chế quản lý hạ tầng đang sở hữu nó**. Sau đó kiểm tra Node API đã tự biến mất chưa; nếu còn object cũ và chắc chắn máy đã thu hồi an toàn, xử lý cleanup Node theo quy trình. Tránh xóa object trước khi xác định trạng thái máy và writer.

### Bước 6: Kiểm chứng cuối và ghi kết quả

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl -n app get deployment web -o wide
```

Kiểm tra cả node group desired/actual count, instance inventory, volume attachment, workload metrics và rollback readiness. Nếu `worker-2` tự xuất hiện lại, điều tra hệ thống nào đã tái tạo/đăng ký lại thay vì tiếp tục xóa không có nguyên nhân.

## 10. Quyết định an toàn khi Node bị lỗi đột ngột

Quy trình **thay Node khỏe có thể drain** khác với **Node bất ngờ NotReady/Unknown**. Trong trường hợp Node mất liên lạc, không thể giả định kubelet đã nhận lệnh dừng Pod. Máy có thể vẫn có đường mạng tới database hoặc storage dù không liên lạc được với API server.

```mermaid
flowchart TD
    A["Node NotReady / Unknown"] --> B["Thu thập Node condition, Lease, instance, Pod/PVC"]
    B --> C{"Máy cũ chắc chắn đã ngừng hoạt động?"}
    C -->|Chưa biết| D["Điều tra hạ tầng, process, network, storage"]
    D --> E{"Có workload stateful / writer?"}
    E -->|Có| F["Fencing, quorum/lease và xác nhận data safety"]
    E -->|Không| G["Đánh giá tác động Pod/retry và khả năng thay thế"]
    C -->|Đã ngừng| G
    F --> G
    G --> H{"Điều kiện an toàn đạt?"}
    H -->|Không| I["Dừng thao tác gây thay writer, chuyển tuyến"]
    H -->|Có| J["Cho phép node group/controller phục hồi theo runbook"]
    J --> K["Kiểm tra Pod mới, storage, traffic và object Node cũ"]
```

Không ép xóa Pod StatefulSet hoặc xóa VolumeAttachment chỉ vì Node hiện `Unknown`. Trong môi trường có hỗ trợ quy trình xử lý Node *out-of-service* và CSI non-graceful shutdown, có thể có taint/điều khiển đặc biệt, nhưng chỉ quản trị viên có runbook phù hợp mới dùng sau khi xác nhận máy không còn khả năng truy cập dữ liệu. Không dùng cơ chế đó như mẹo bỏ qua fencing.

Đối với workload stateless, vẫn cần đánh giá việc client bị reset kết nối, retry, hàng đợi và các side effect không idempotent. Việc controller tạo replica mới bảo đảm mục tiêu số Pod theo thời gian, **không hứa mọi request đang xử lý trên Node cũ sẽ hoàn tất**.

## 11. Checklist và các sai lầm cần tránh

### 11.1. Checklist trước và sau một thay đổi Node

| Giai đoạn | Bằng chứng cần có |
| --- | --- |
| **Preflight** | Đúng cluster, Node UID/providerID, owner node pool, mục tiêu thay máy và cách rollback |
| **Capacity** | Node dự phòng Ready, đúng zone/architecture, đủ resources/IPs/volume attachments |
| **Workload** | Danh sách Pod toàn namespace, DaemonSet, unmanaged/static Pod, Job, StatefulSet, local data |
| **Availability** | PDB, Pod Ready, quorum, topology spread, Service endpoints và SLO |
| **Storage** | PVC/PV access mode, local PV, CSI/VolumeAttachment, writer cũ, kế hoạch fencing |
| **Cordon/drain** | Node unschedulable; eviction hoàn tất; không bỏ qua PDB/emptyDir ngoài ý muốn |
| **Compute cleanup** | Instance/node pool/IaC cập nhật đúng, máy cũ không còn hoạt động, Node API không mồ côi |
| **Security** | Bootstrap identity/certificate và quyền máy cũ được xử lý theo chính sách |
| **Postcheck** | Node mới và workload Ready, traffic/latency/DB/queue ổn định, không còn lỗi attach/mount |
| **Handover** | Đã ghi change ID, UID máy/Node, mốc thời gian, command, bằng chứng và người phê duyệt |

### 11.2. Các hiểu nhầm nguy hiểm

| Nhận định | Sự thật cần nhớ |
| --- | --- |
| “`kubectl delete node` sẽ xóa VM.” | Chỉ xóa object API; VM thuộc hệ thống hạ tầng quản lý |
| “`kubectl cordon` dừng tất cả Pod.” | Chỉ chặn scheduler đặt Pod thông thường mới; Pod đang chạy vẫn chạy |
| “`kubectl drain --ignore-daemonsets` xóa cả DaemonSet.” | Bỏ qua Pod DaemonSet; các agent vẫn chạy cho đến khi Node ngừng |
| “`kubectl drain --force` giống force delete Pod.” | `--force` trong drain cho phép xử lý Pod không có controller; không cùng nghĩa với Pod force deletion |
| “Drain thành công chứng minh ứng dụng không mất request.” | Cần đo graceful shutdown, traffic, retry, state và client behavior |
| “PDB bảo vệ mọi tình huống Node chết.” | PDB chủ yếu giới hạn voluntary eviction; không chặn sự cố máy đột ngột |
| “Node Ready nghĩa là Pod chắc chắn chạy được.” | Còn taints, resource requests, topology, CNI, CSI và volume |
| “Node NotReady nghĩa là máy đã tắt.” | Có thể chỉ mất liên lạc với API server trong khi writer vẫn chạy |
| “PVC Bound nghĩa là có thể attach ở mọi Node.” | Access mode, PV nodeAffinity, zone và backend giới hạn việc di chuyển |
| “Xóa VolumeAttachment sẽ sửa Multi-Attach.” | Có thể lệch trạng thái backend, detach sai hoặc gây hai writer |
| “Thêm một node mới là đủ cho HA.” | Phải xét zone, failure domain, capacity thực, replica placement và PDB |
| “Node pool autoscaler đã bật thì cứ đổi desired count bằng tay.” | Có thể tạo drift hoặc bị tự động đảo lại; cần phối hợp nguồn điều khiển |

## 12. Câu hỏi tự kiểm tra

1. Phân biệt **Node object**, **kubelet** và **VM/instance**. Vì sao xóa một tài nguyên không bảo đảm hai tài nguyên còn lại được thu hồi?
2. Một Node hiển thị `Ready,SchedulingDisabled`. Nó có thể vẫn chạy Pod hiện hữu không? Điều gì ngăn Pod mới được scheduling?
3. Node mới `Ready=True` nhưng các Pod `Pending` vì `volume node affinity conflict`. Bạn cần đối chiếu thông tin nào của PV, Node và Pod?
4. Vì sao `kubectl drain` được thiết kế dùng Eviction API và PDB? Khi nào PDB có thể khiến drain không hoàn tất?
5. `--ignore-daemonsets`, `--delete-emptydir-data` và `--force` trong `kubectl drain` khác nhau như thế nào?
6. Trước khi loại một Node có StatefulSet dùng PVC `ReadWriteOnce`, cần xác minh gì về Pod cũ, Node cũ, volume và cơ chế fencing?
7. Nếu Node bị xóa khỏi Kubernetes API nhưng kubelet và VM vẫn hoạt động, điều gì có thể xảy ra? Bạn sẽ kiểm tra tài nguyên ở đâu?
8. Khi tăng số Node từ 3 lên 4, vì sao các Pod có thể vẫn không scheduling được dù Node mới có CPU/memory?
9. Khi nâng cấp OS image của node pool, tại sao cần kiểm tra runtime, CNI, CSI, kernel feature và workload chứ không chỉ kubelet version?
10. Những tín hiệu nào chứng minh việc thay Node thành công ở **ba tầng**: hạ tầng, Kubernetes và dịch vụ nghiệp vụ?

**Kết quả cần đạt:** người học vận hành Node bằng cách phối hợp **nguồn quản lý máy**, **Node/kubelet trong Kubernetes** và **vòng đời workload**. Quy trình thêm hoặc thay Node phải chuẩn bị capacity và kiểm tra Ready/CNI/CSI trước khi chuyển Pod; loại bỏ Node phải tôn trọng PDB, graceful termination, dữ liệu local/PVC và trạng thái writer cũ; cuối cùng xác nhận máy đã được thu hồi và ứng dụng vẫn đạt mục tiêu khả dụng. Trong hệ thống điều phối theo trạng thái mong muốn, **xóa một bản ghi Node, di chuyển Pod và hủy máy bên dưới là ba hành động khác nhau, cần bằng chứng hoàn tất cho từng hành động**.
