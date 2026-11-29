# Node autoscaling, Cluster Autoscaler hoặc Karpenter theo nền tảng

Một dịch vụ Java có **HorizontalPodAutoscaler (HPA)** tăng Deployment từ 3 lên 12 replicas khi lưu lượng cao. Nhưng cluster chỉ có hai worker nodes; bốn Pod mới được scheduler đặt thành công, các Pod còn lại ở trạng thái **Pending** với sự kiện **FailedScheduling: Insufficient cpu**. HPA đã làm đúng công việc tạo nhu cầu Pod, còn cluster **chưa có thêm năng lực node** để đáp ứng nhu cầu đó.

**Node autoscaling** giải quyết lớp bài toán tiếp theo: dựa vào các Pod chưa thể schedule và chính sách nền tảng, hệ thống cân nhắc **bổ sung node phù hợp**; khi nhu cầu giảm, nó có thể **hợp nhất hoặc loại bỏ node ít cần thiết** bằng một quy trình có xem xét disruption, storage và chi phí. Hai phương án thường gặp là **Cluster Autoscaler** quản lý capacity theo nhóm node có sẵn và **Karpenter** cấp phát node linh hoạt theo yêu cầu Pod, nhưng không phải cluster nào cũng hỗ trợ hoặc vận hành chúng như nhau.

Bài thuộc chương **Tự động mở rộng** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung nối các nguyên tắc trạng thái mong muốn, scheduler, Pod/Deployment, networking, persistent storage, RBAC, HPA và vận hành an toàn thành một quy trình lập kế hoạch, quan sát và khắc phục sự cố capacity.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **HPA, VPA và node autoscaling**, tránh suy rằng HPA tự sinh máy worker.
- Mô tả đường đi từ **Pod Pending/Unschedulable** tới quyết định scale-up và node mới được **Ready**.
- Giải thích tại sao **resource requests, allocatable, DaemonSet overhead, pod count limits, taints, affinity, topology và PV constraints** quyết định khả năng scheduler dùng node mới.
- Trình bày cơ chế cơ bản của **Cluster Autoscaler (CA)** khi tăng/giảm số node trong **node group/Auto Scaling Group/Managed Instance Group** được provider tích hợp.
- Trình bày các thực thể của **Karpenter** như **NodePool, NodeClass theo provider và NodeClaim**, cùng cơ chế chọn capacity, provisioning, consolidation, drift và disruption theo phiên bản.
- So sánh hai hướng theo **khả năng quản lý node groups, linh hoạt instance types, ràng buộc platform, security, chi phí và vận hành**.
- Hiểu **scale-from-zero**, scheduling simulation, machine startup latency và trường hợp thêm node vẫn không sửa được Pending.
- Biết vì sao **PodDisruptionBudget (PDB), graceful termination, local storage, PVC topology và workload single-writer** có thể hạn chế scale-down.
- Phân tích tác động của **HPA + node autoscaler + Cluster/Service routing** tới độ trễ khi traffic spike.
- Đặt các giới hạn an toàn như **minimum capacity, NodePool/node group limits, disruption budgets, quotas, subnet/IP capacity và cost controls**.
- Đọc các tài nguyên, events và logs được phép để kiểm tra scale-up/scale-down mà **không chỉnh cloud infrastructure trên cluster dùng chung**.
- Thiết kế lab quan sát-first, có lựa chọn thử tăng replicas nhẹ trong namespace được cấp nếu autoscaler đã hiện hữu, và rollback đúng desired state.
- Xây dựng runbook khi Pod Pending vì Insufficient resources, node mới không Ready, scale-down kẹt hoặc chi phí tăng bất thường.

## 2. Ba tầng tự động mở rộng: HPA, VPA và node

~~~mermaid
flowchart TD
    MET["CPU / memory / custom metrics / traffic"] --> HPA["HPA quyết định replicas"]
    HPA --> DEP["Deployment / StatefulSet scale target"]
    DEP --> POD["Tạo thêm Pods"]
    POD --> SCH["Scheduler tìm node phù hợp"]
    SCH -->|Node còn allocatable| RUN["Pod Running & Ready"]
    SCH -->|Không có node phù hợp| PEND["Pod Pending / Unschedulable"]
    PEND --> NA["Node autoscaler tính capacity"]
    NA --> CLOUD["Provider / máy ảo / node pool"]
    CLOUD --> READY["Node mới đăng ký & Ready"]
    READY --> SCH
    VPA["VPA / request tuning"] --> POD
~~~

| Cơ chế | Thay đổi điều gì? | Tín hiệu chính | Điều không tự làm |
| --- | --- | --- | --- |
| **HPA** | Số replicas của workload hỗ trợ scale subresource | CPU/memory utilization, custom/external metrics tùy cấu hình | Không tự tạo EC2 VM, GCE VM hay worker node |
| **VPA** | Đề xuất/điều chỉnh CPU, memory requests của containers theo policy/mode | Lịch sử sử dụng và tín hiệu tài nguyên | Không tự tạo node; update mode có thể cần restart hoặc cơ chế in-place tùy hỗ trợ |
| **Cluster Autoscaler** | Kích thước của node groups tương thích | Pod unschedulable, khả năng đặt Pod vào node templates và cơ hội scale-down | Không tự chỉnh code, ứng dụng hoặc yêu cầu Pod |
| **Karpenter** | Node capacity qua node provisioning objects theo provider | Nhu cầu Pod unschedulable + NodePool requirements | Không bảo đảm tất cả providers/instances/CRDs hoạt động giống nhau |
| **Cloud-managed node automation** | Node capacity theo dịch vụ/nền tảng | Tùy provider/service | Không thể giả định chính là CA hoặc Karpenter tự quản |

**Một Pod Pending vì không đủ CPU** không nói HPA bị lỗi. HPA có thể tăng replicas đúng, rồi node autoscaler mới quyết định có khả năng bổ sung node nào phù hợp.

### 2.1. Những câu hỏi khác nhau ở mỗi vòng điều khiển

- **HPA:** ứng dụng cần **bao nhiêu Pods** để xử lý tải?
- **Scheduler:** Pod này có **vừa và hợp lệ** trên node hiện có không?
- **Node autoscaler:** có nên tạo **node nào và bao nhiêu capacity** để Pod được schedule, trong giới hạn chính sách?
- **Kubelet/CSI/CNI:** node mới đã sẵn sàng cho **Pod network, image pull và storage mount** chưa?
- **Readiness/Service:** Pod mới đã phục vụ được request chưa?

Tăng node capacity là điều kiện hỗ trợ scheduling, không phải bằng chứng ứng dụng mới đã Ready hay request đã được cân bằng đúng.

### 2.2. Node autoscaling không phải node resource utilization alarm

Một dashboard cho thấy CPU node đang ở 95% chưa chắc khiến node autoscaler thêm node. Nhiều triển khai node autoscaling lấy **Pod chưa schedule được** và **resource requests** làm tín hiệu quan trọng; nếu mọi Pod vẫn vừa theo requests, nó có thể không tăng node dù actual CPU rất cao.

Ngược lại, node báo actual CPU thấp nhưng có Pod yêu cầu 4 CPU mà không node nào đủ **allocatable CPU trống** vẫn có thể phát sinh nhu cầu scale-up.

Đây là lý do phải xem **requests và FailedScheduling events** thay vì chỉ nhìn **kubectl top nodes**.

## 3. Scheduler tính theo requests, allocatable và ràng buộc

Giả sử node có:

~~~text
Capacity:    4 CPU, 8 GiB RAM
Allocatable: 3.7 CPU, 7.2 GiB RAM
Đã reserve cho Pods theo requests: 3.3 CPU, 6.8 GiB RAM
Còn có thể schedule theo requests: ~0.4 CPU, ~0.4 GiB
~~~

Một Pod yêu cầu:

~~~yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

có thể không schedule được lên node này vì **500m > 400m CPU có thể cấp** và/hoặc memory requests vượt phần còn lại. Trong tính toán CPU, **500m = 0,5 core**. Giá trị trên chỉ minh họa; allocatable thực phải đọc từ API và scheduler accounting.

### 3.1. Requests là hợp đồng scheduling

- **requests.cpu** và **requests.memory** được dùng trong quyết định sắp xếp Pod.
- **limits** giới hạn runtime (throttling/OOM theo semantics); không thay requests trong công thức scheduling.
- Nếu Pod không khai báo requests, QoS/policy hoặc LimitRange có thể cung cấp giá trị mặc định. Không suy tất cả requests=0 chỉ từ YAML chưa được admission xử lý.
- **Init containers** và **Pod overhead** có thể đóng góp vào yêu cầu tài nguyên hiệu dụng.
- **DaemonSet Pods** chiếm capacity trên mỗi node mới; controller phải xét overhead nếu muốn dự đoán chính xác Pod nào vừa.
- **kubeReserved/systemReserved**, capacity cho kubelet/container runtime và số Pods tối đa khiến **node allocatable nhỏ hơn tổng phần cứng**.
- Với GPU, ephemeral-storage, extended resources hoặc topology đặc thù, các ràng buộc khác có thể quan trọng hơn CPU/memory.

### 3.2. Tăng node không giải quyết mọi lý do Pending

| Lý do scheduler không đặt Pod | Có thể giải quyết bằng thêm node không? | Điều kiện |
| --- | --- | --- |
| **Insufficient cpu/memory** | Có | Instance/node mới đủ allocatable sau DaemonSet và overhead |
| **Too many pods** | Có | Node mới còn slot Pods, IP/CNI đáp ứng |
| **Node selector không khớp** | Chỉ nếu node mới có label phù hợp | Node group/template/NodePool requirements đúng |
| **Untolerated taint** | Chỉ nếu node mới không có taint đó hoặc Pod tolerates | Không tùy tiện bỏ taint bảo mật |
| **PV node affinity conflict** | Chỉ nếu node mới ở topology PV cho phép | Zonal/local storage phải khả dụng |
| **Pod affinity/anti-affinity không thỏa** | Có thể hoặc không | Tùy hiện diện Pods/labels/topology |
| **PVC Pending do provisioner/storage quota** | Không chỉ bằng thêm node | Cần provision/storage backend hợp lệ |
| **ImagePullBackOff** | Không | Node đã schedule; lỗi registry/credential/network |
| **FailedMount/CSI attach error** | Không nhất thiết | Storage plugin/zone/multi-attach cần xử lý |
| **Ứng dụng crash hoặc readiness fail** | Không | Cần sửa app/config/dependency/probe |
| **Namespace ResourceQuota** | Không | API có thể từ chối tạo Pod/requests ngay từ đầu |
| **Pod yêu cầu instance ngoài danh sách cho phép** | Không cho tới khi đổi policy | Limits, instance type, arch, zones, quotas |
| **Không có cloud capacity phù hợp** | Không ngay lập tức | Provider capacity/quota/price/capacity-type |

**Node autoscaler chỉ có ích khi có một node hợp lệ mà nền tảng có thể tạo ra**. Đừng bật scale-up vô hạn để chữa một selector sai hoặc một PVC không thể attach sang zone khác.

### 3.3. Nhìn resource requests đúng tầng

~~~bash
kubectl -n staging get pods -o wide
kubectl -n staging describe pod <pending-pod>
kubectl -n staging get pod <pending-pod> -o yaml
kubectl describe node <candidate-node>
kubectl top nodes
kubectl top pods -n staging
~~~

**kubectl top** cần metrics pipeline (thường metrics-server) và cho sử dụng quan sát, không thay **Pod requests/Node Allocatable**. Nếu top báo CPU thấp nhưng Pod Pending vì requests, cần tin vào scheduling events và tính toán requests trước.

## 4. Những thành phần trong node autoscaling

Một node mới không thể đột nhiên xuất hiện chỉ từ Kubernetes Deployment manifest. Phải có **tích hợp với hạ tầng tạo máy**, cloud APIs, identity/quota/networking và bootstrapping.

~~~mermaid
flowchart LR
    P["Pending Pod"] --> C["Node autoscaling controller"]
    C --> POL["Capacity policy / limits"]
    POL --> PROV["Cloud/provider API"]
    PROV --> VM["VM / node instance"]
    VM --> BOOT["Bootstrap: OS, kubelet, CNI, CSI, daemonsets"]
    BOOT --> NODE["Node object Ready"]
    NODE --> SCH["Scheduler đặt Pod"]
    SCH --> APP["Image pull + volume + readiness"]
~~~

### 4.1. Thời gian phản ứng có nhiều chặng

Từ lúc Pod tạo tới lúc ứng dụng phục vụ gồm:

1. HPA/workload controller tạo Pod.
2. Scheduler đánh giá và đánh dấu unschedulable nếu không vừa.
3. Autoscaler phát hiện nhu cầu và chọn capacity.
4. Cloud provider cấp máy ảo/instance.
5. Node bootstrap, kubelet join, CNI/CSI/DaemonSets sẵn sàng.
6. Scheduler bind Pod tới node mới.
7. Kubelet pull image, mount Secret/ConfigMap/PVC và khởi động container.
8. Startup/readiness probes đạt.
9. Service EndpointSlice cập nhật và dataplane route request.

**Thời gian tạo node không phải toàn bộ thời gian ứng dụng sẵn sàng.** Nếu yêu cầu tránh cold-start khi traffic tăng đột biến, giữ minimum node/headroom hoặc prewarm phù hợp thay vì chỉ dựa vào autoscaler.

### 4.2. Node được tạo thành công nhưng Pod vẫn không chạy

Node có thể xuất hiện nhưng chưa **Ready** vì:

- Bootstrap user data sai.
- Kubelet không authenticate/join được API server.
- CNI chưa sẵn sàng, thiếu Pod IPs.
- CSI plugin chưa chạy.
- Cloud IAM/instance profile thiếu quyền.
- Node có taints/labels khác với scheduler giả định.
- OS/CPU architecture khác image/container yêu cầu.
- Node bị capacity pressure, disk pressure hoặc chạm pod limits.

Đừng đánh dấu thành công chỉ khi provider tạo ra VM. Quan sát **Node Ready**, **Pod scheduled**, **container Running** và **readiness**.

## 5. Cluster Autoscaler: mở rộng node groups

**Kubernetes Cluster Autoscaler (CA)** là một controller vận hành dựa trên các nhóm node do cloud provider/tích hợp cung cấp. CA thường tăng kích thước nhóm khi có các Pod không thể schedule nhưng **có thể** vừa một node mới thuộc group đó; đồng thời cân nhắc thu nhỏ node groups khi an toàn.

~~~mermaid
flowchart LR
    P["Pending Pod"] --> CA["Cluster Autoscaler"]
    CA --> NG1["Node group A: general-purpose"]
    CA --> NG2["Node group B: memory-optimized"]
    CA --> NG3["Node group C: GPU"]
    NG1 --> N1["Nodes template của group A"]
    NG2 --> N2["Nodes template của group B"]
    NG3 --> N3["Nodes template của group C"]
    N1 --> S["Scheduler"]
    N2 --> S
    N3 --> S
~~~

### 5.1. Node group là gì?

Một node group có thể tương ứng:

- AWS EC2 Auto Scaling Group hoặc một nhóm managed nodes được tích hợp.
- GCP Managed Instance Group hoặc group mà GKE quản lý theo chế độ cluster.
- Azure VM Scale Set/AKS node pool theo phương án hỗ trợ.
- Một loại node pool/cloud provider implementation khác theo cluster.

Nhóm thường định nghĩa:

- **min/max/desired capacity**.
- Instance type hoặc tập machine templates được group hỗ trợ.
- Label/taint templates và launch/bootstrapping config.
- Region/zone/subnet, image, IAM/service account cấp node.
- Chi phí và chính sách interruption/capacity-type của provider.

CA **không tự tạo ra mọi hình dạng máy ảo có thể tưởng tượng** chỉ vì Pod yêu cầu CPU lớn. Nó lựa chọn trong những **node groups mà tích hợp nhận diện và được phép scale**.

### 5.2. Vòng scale-up theo Pod unschedulable

Một luồng thường gặp:

1. Scheduler không đặt được Pod trên nodes hiện tại.
2. CA đọc danh sách Pods còn **unschedulable** theo thông tin scheduler/API.
3. CA mô phỏng xem Pod có vừa template node mới của group nào không, xét requests và constraints.
4. CA chọn group theo chính sách, giới hạn và khả năng provider.
5. CA tăng desired capacity của node group.
6. Cloud provider cấp node; node bootstrap và join.
7. Scheduler đặt Pod; CA tiếp tục reconcile.

**CA không scale-up chỉ vì người dùng gọi kubectl scale deployment** nếu tất cả Pods mới vẫn đặt được trên nodes hiện tại. Ngược lại, Pod unschedulable vì selector bất khả thi sẽ không được chữa bằng cách tăng bừa node group.

### 5.3. Scale-from-zero

CA có thể scale một số node groups từ **0** khi tích hợp cloud provider có thông tin **template labels, taints, capacity, topology/instance shape** cần thiết để mô phỏng. Nhưng support và cách cấu hình phụ thuộc provider, loại group và annotations/tags/template metadata của nền tảng.

Không suy rằng mọi nhóm minSize=0 có thể tự khởi động lại chỉ vì có Pod Pending. Thiếu Node template labels cho workload GPU/zone đặc thù có thể khiến CA không chọn group.

### 5.4. Expander và lựa chọn nhóm

Khi nhiều node groups có thể đáp ứng Pod, CA có thể sử dụng cơ chế **expander** và chính sách cấu hình để chọn group. Tên expander/flags và hành vi cụ thể thay đổi theo phiên bản/triển khai.

Một số mục tiêu thường gặp:

- Giảm node waste/chi phí.
- Cân nhắc least-waste cho các Pod đang chờ.
- Tận dụng priority groups.
- Duy trì capacity trong các zones theo chính sách balance.
- Giữ headroom hoặc phù hợp special workloads.

Không giả định CA mặc định **luôn chọn instance rẻ nhất**. Cloud cost, Spot/on-demand, node group policy và khả năng quota phải được platform team thiết kế.

### 5.5. CA scale-down và drain

Khi nhu cầu giảm, CA có thể đánh giá nodes ít sử dụng dựa trên **resource requests và chính sách** rồi thử di chuyển các Pods có thể evict sang nodes khác. Một node chỉ xóa được khi những ràng buộc quan trọng được thỏa:

- Có nơi mới cho Pods cần giữ.
- PodDisruptionBudgets cho phép voluntary disruption tương ứng.
- Những Pod system-critical/khó di chuyển được xử lý theo policy.
- Storage volumes có thể detach/mount lại an toàn.
- Grace period của ứng dụng và node termination được tôn trọng.
- Cloud node group min size và các giới hạn không bị vi phạm.

**Không coi scale-down là hành động đơn giản xóa VM khi CPU thấp**. Phải bảo toàn desired Pods và tránh gián đoạn dữ liệu/traffic trong phạm vi policy hỗ trợ.

### 5.6. Khi nào CA phù hợp?

CA thường hợp với môi trường:

- Node groups/Managed node pools đã là đơn vị quản lý vận hành chuẩn.
- Platform muốn cấu hình instance shapes, bootstrap, IAM, AMI/image và zones theo từng group.
- Provider hỗ trợ CA chính thức và node group discovery rõ.
- Ưu tiên hành vi dễ dự đoán theo số lượng nodes của nhóm thay vì dynamic chọn từ nhiều instance types.
- Đã có cơ chế cost/quotas/monitoring quanh từng group.

Giới hạn có thể gồm số lượng groups phải quản lý, độ linh hoạt chọn shape, thời gian group provisioning và nhu cầu tạo group mới khi workload thay đổi.

## 6. Đọc thông tin CA an toàn

Một số cluster chạy CA như Deployment trong **kube-system**, nhưng các managed services có thể vận hành node automation khác hoặc ẩn implementation. **Không suy mặc định tên Deployment chính xác là cluster-autoscaler trên mọi cluster**.

~~~bash
kubectl -n kube-system get deployments
kubectl get nodes -o wide
kubectl get pods -A --field-selector=status.phase=Pending
~~~

Nếu được platform team xác nhận CA chạy dưới Deployment tên **cluster-autoscaler**:

~~~bash
kubectl -n kube-system get deployment cluster-autoscaler -o yaml
kubectl -n kube-system logs deployment/cluster-autoscaler \
  --since=15m --tail=200
~~~

Lệnh đọc logs có thể cần RBAC quyền **pods/log** và log level khác nhau giữa các bản CA. Có thể có ConfigMap/status object tùy installation, nhưng không dựa vào một tên object tùy đoán làm nguồn duy nhất.

**Không patch CA Deployment flags, IAM Role hoặc min/max cloud group** chỉ vì người học thấy Pending. Khi cần thay policy, phải theo quy trình của đội platform và provider.

## 7. Karpenter: cung cấp nodes linh hoạt theo yêu cầu Pod

**Karpenter** là một hệ thống node provisioning tập trung vào nhu cầu scheduling của Pods. Khác với cách Cluster Autoscaler thường điều chỉnh kích thước các node groups cấu hình từ trước, Karpenter có thể chọn **node shape/capacity cụ thể** từ một tập lựa chọn rộng hơn do **NodePool** và tích hợp cloud provider cho phép.

~~~mermaid
flowchart LR
    P["Unschedulable Pods"] --> K["Karpenter controller"]
    NP["NodePool: requirements, limits, disruption"] --> K
    NC["NodeClass: cloud subnet, security, image, instance role"] --> K
    K --> CL["NodeClaim: yêu cầu node cụ thể"]
    CL --> PROV["Cloud provider tạo instance"]
    PROV --> NODE["Node register + Ready"]
    NODE --> SCH["Scheduler gán Pod"]
~~~

**Karpenter không đồng nghĩa mọi Kubernetes cluster có thể tạo mọi instance type.** Tính năng phụ thuộc **Karpenter version, provider implementation, cloud IAM, CRDs, capacity offerings, quotas và NodePool policies**.

### 7.1. NodePool: ranh giới các nodes được phép tạo

Một **NodePool** mô tả chính sách capacity:

- Requirements cho CPU architecture, OS, instance family/size, zone và capacity type.
- Taints/startup taints, labels áp lên nodes được tạo.
- NodeClassRef liên kết với cấu hình cloud provider.
- Giới hạn capacity tổng của pool.
- Chính sách disruption/consolidation và ngân sách thay node.
- Những giới hạn thời hạn node, termination grace period hoặc weight tùy phiên bản.

Ví dụ **khung tham khảo**, không phải manifest để copy apply ngay:

~~~yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: general-apps
spec:
  template:
    spec:
      requirements:
        - key: kubernetes.io/arch
          operator: In
          values: ["amd64"]
        - key: kubernetes.io/os
          operator: In
          values: ["linux"]
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: approved-general-class
  limits:
    cpu: "100"
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 5m
~~~

**Ràng buộc của ví dụ:**

- API **karpenter.sh/v1** và các fields/values chỉ dành cho bản Karpenter hỗ trợ schema tương ứng. **Phải đối chiếu CRD và tài liệu đúng phiên bản**, không copy vào cluster khác theo trí nhớ.
- **group: karpenter.k8s.aws, kind: EC2NodeClass** là ví dụ **AWS provider**, không portable sang Azure/GCP/bare-metal.
- **approved-general-class** là placeholder, phải được platform team cấp và có IAM/subnet/security phù hợp.
- Không dùng mẫu này để sửa NodePool production; cập nhật requirements/disruption có thể tạo hoặc chấm dứt nodes, gây disruption và chi phí.
- Nếu cluster dùng API phiên bản cũ hoặc fields chính sách có tên/semantics khác, dùng manifest phù hợp installed CRDs.

### 7.2. NodeClass: cấu hình cloud-provider-specific

**NodeClass** mô tả cách một node được tạo theo provider. Trong AWS Karpenter, đối tượng thường là **EC2NodeClass**, bao gồm các lựa chọn như:

- AMI/OS image và chính sách cập nhật.
- Instance profile/role, IAM permissions.
- Subnet selectors, security group selectors.
- Storage root volume, network interfaces, tags.
- User data/bootstrap settings theo provider/version.
- Các yêu cầu bảo mật node, image và bản vá.

**NodeClass không phải Kubernetes core API hoặc một schema dùng chung cho mọi cloud**. Một cloud khác có thể dùng loại NodeClass/tài nguyên khác hoặc dịch vụ managed node provisioning riêng.

Không đưa IAM Role quá rộng, Security Group mở public hoặc subnet không phê duyệt vào NodeClass chỉ để “giúp Pod schedule được”. NodeClass tác động trực tiếp danh tính máy ảo và bề mặt mạng của cluster.

### 7.3. NodeClaim: yêu cầu node cụ thể

Karpenter tạo hoặc quản lý **NodeClaim** phản ánh yêu cầu provisioning cụ thể với constraints và status lifecycle. Tùy phiên bản:

- NodeClaim có điều kiện về launch, registration và initialization.
- Cloud provider instance và Kubernetes Node được liên kết qua status/labels.
- Một NodeClaim có thể tồn tại khi cloud instance đang tạo hoặc Node chưa Ready.
- Conditions có thể chỉ ra instance capacity/quota/NodeClass errors.

**Thông thường không tự tạo hoặc sửa NodeClaim bằng tay** để điều khiển autoscaling. Thay NodePool/NodeClass theo quy trình quản trị, để controller reconcile.

### 7.4. Một Pod có thể phù hợp nhiều NodePools

Nếu hai NodePools đều đáp ứng yêu cầu Pod, Karpenter quyết định theo NodePool weight, constraints và thuật toán của implementation. **NodePool weight không phải tỷ lệ HTTP traffic hay tỷ lệ replicas cố định.**

~~~text
NodePool A: on-demand, amd64, zone-a/b, weight tương đối cao
NodePool B: spot, amd64, zone-a/b, weight thấp hơn

Pod requests: 500m CPU, 512Mi, không chọn capacity-type cụ thể
~~~

Karpenter có thể ưu tiên NodePool/offerings theo policy và availability; không có cam kết cứ 10 Pods thì đúng 9 chạy A, 1 chạy B. Đây là **lựa chọn provisioning/scheduling**, không phải traffic splitting.

Nếu workload phải chạy on-demand, cần ràng buộc NodePool selection bằng các chính sách và yêu cầu Pod hợp lệ, không chỉ trông chờ weight mặc định.

### 7.5. Binpacking và lựa chọn instance types

Karpenter có thể xem một nhóm Pods đang chờ để chọn instance type/capacity đủ chỗ cho requests và overhead. Tập lựa chọn bị giới hạn bởi:

- NodePool requirements.
- Instance types thực tế được provider hỗ trợ trong zone/capacity type.
- DaemonSet overhead, kubelet/system reserved resources.
- Max pods/IPs, CNI limits, CPU/memory và extended resources.
- NodePool total resource limits.
- Cloud vCPU/GPU quota, service limits và giá/capacity availability.
- NodeClass subnet/security group/AMI compatibility.

**Không cam kết Karpenter luôn chọn instance rẻ nhất**. Việc chọn shape có thể phải thỏa nhiều yêu cầu, trong khi Spot availability, quotas và startup latency thay đổi.

### 7.6. Karpenter không tự biến mọi Pod Pending thành node

Một Pod có thể không phù hợp bất kỳ NodePool nào vì:

- NodeSelector yêu cầu **arm64** trong khi NodePool chỉ cho amd64.
- Toleration không phù hợp taint của mọi pools.
- PV nodeAffinity giới hạn zone không nằm trong NodePool.
- Pod yêu cầu memory/GPU lớn hơn instance cho phép.
- Startup taints chưa được CNI/CSI DaemonSet gỡ.
- NodePool limits đã đạt.
- NodeClass chưa Ready hoặc không resolve subnet/security/AMI.
- Cloud API quota, permissions hoặc capacity lỗi.

Thay vì nới mọi constraints, tìm **mâu thuẫn cụ thể** từ Pod Event và status/logs NodePool/NodeClaim.

## 8. Karpenter disruption: consolidation, drift và expiration

Karpenter không chỉ tạo node. Trong những bản hỗ trợ tính năng tương ứng, controller có thể chủ động thay thế/loại node theo **disruption policies**.

### 8.1. Consolidation

**Consolidation** nhằm giảm capacity lãng phí: nếu Pods trên một hoặc nhiều nodes có thể được đưa sang nodes khác hoặc shape phù hợp hơn mà vẫn đáp ứng ràng buộc, controller có thể cân nhắc loại/thay node.

~~~text
Trước:
  node-a: requests 0.5 CPU trên máy 4 CPU
  node-b: requests 0.7 CPU trên máy 4 CPU

Sau consolidation (nếu mọi constraints cho phép):
  node-a: 1.2 CPU requests
  node-b: được giải phóng và chấm dứt
~~~

Ví dụ lược bỏ memory, DaemonSet, PDB, taints, affinity, PVC topology, instance availability và node lifecycle. **Không tự giả định consolidation chắc chắn diễn ra** chỉ vì CPU requests thấp.

### 8.2. Drift

**Drift** có thể xảy ra khi node hiện có không còn khớp cấu hình desired state của NodePool/NodeClass/AMI policy. Controller có thể cân nhắc thay node theo cơ chế hỗ trợ.

Ví dụ khi đổi AMI theo security baseline, các nodes cũ có thể cần được thay nhưng quá trình đó phải xét:

- PDB, graceful termination và app readiness.
- Backend storage attach/detach, PVC topology.
- Subnet/IP availability và capacity node mới.
- Startup time, image pull, CSI/CNI readiness.
- Disruption budgets và priority.
- Headroom để không mất toàn bộ replicas cùng lúc.

**Đổi NodeClass không phải rolling update Deployment**. Nó tác động node lifecycle và có thể làm nhiều workloads trên node phải di chuyển.

### 8.3. Expiration

Một số cấu hình Karpenter hỗ trợ thời hạn node (chẳng hạn **expireAfter**) để chủ động thay nodes đã tồn tại lâu.

Điều này có thể giúp duy trì security lifecycle nhưng vẫn là **node disruption**. Với database dùng RWO PVC hoặc local storage, expiration cần runbook, fencing và xem kỹ cluster policy/version. Phải phân biệt voluntary replacement với những cơ chế expiration/interruption có thể được thực thi khác nhau.

**Disruption budget không phải bảo đảm tuyệt đối trước node crash, Spot interruption hoặc mọi hình thức termination.**

### 8.4. NodePool disruption budget và PodDisruptionBudget khác nhau

- **Karpenter NodePool disruption budget:** kiểm soát phạm vi/thời điểm một số loại node disruptions do Karpenter chủ động thực hiện theo cấu hình/version.
- **PodDisruptionBudget (PDB):** bảo vệ mức độ sẵn có của Pods trong những voluntary evictions tương ứng.
- **Deployment maxUnavailable:** điều tiết RollingUpdate workload, không trực tiếp là số node được phép terminate.
- **Storage fencing:** bảo vệ dữ liệu single-writer khi node cũ chưa chắc ngừng I/O; không thể thay bằng PDB.

Các chính sách **cùng tồn tại nhưng có phạm vi khác nhau**. Không suy một PDB minAvailable=1 là mọi node termination/expiration đều bị chặn hoặc dữ liệu luôn an toàn.

### 8.5. Do-not-disrupt và chi phí

Một số phiên bản/controller có annotations/policies hạn chế việc evict Pod hoặc node voluntary disruption. Nhưng dùng đại trà có thể khiến nodes khó consolidate và giữ chi phí cao.

Đừng đặt annotation giữ node vĩnh viễn lên mọi workload vì sợ gián đoạn. Nên:

1. Thiết kế graceful termination/readiness.
2. Đặt PDB thực tế với replicas đủ.
3. Dùng topology spread/anti-affinity vừa đủ cho HA.
4. Chỉ hạn chế disruption những workloads thực sự không thể di chuyển.
5. Theo dõi nodes bị giữ, chi phí và lý do evictions bị từ chối.

## 9. Cluster Autoscaler và Karpenter: so sánh

| Khía cạnh | Cluster Autoscaler | Karpenter |
| --- | --- | --- |
| Đơn vị scale-up | Node group size/desired count | NodeClaim/instance theo NodePool constraints |
| Capacity templates | Node groups cấu hình sẵn | Chọn offerings trong giới hạn NodePool/provider |
| Nguồn cấu hình hạ tầng | ASG/MIG/node pools, provider discovery | NodePool + provider-specific NodeClass |
| Scale-from-zero | Phụ thuộc node group templates/provider | Có thể provision khi NodePool/NodeClass hỗ trợ từ 0 |
| Tối ưu packing | Node group simulation và scale-down policy | Provisioning, consolidation/disruption theo version |
| Chính sách node lifecycle | Node group và CA/provider | NodePool disruption, drift, expiration theo version |
| Phụ thuộc cloud | CA cloud provider integration | Karpenter provider implementation |
| Quan sát | CA logs, node groups, Pods, Nodes | NodePools, NodeClaims, NodeClasses, logs/events |
| Giới hạn min/max | Node group min/max, cluster limits theo config | NodePool limits, budgets, capacity constraints |
| Instance shapes | Giới hạn bởi groups/templates | Có thể rộng hơn theo offerings được phép |
| Chi phí vận hành | Quản lý groups và buffer capacity | Quản lý policies, cloud offerings, churn/disruption |
| Mức độ portable | Phụ thuộc provider/flags | Phụ thuộc provider/CRD/schema/version |
| Có cần xử lý PDB/storage/network? | Có | Có |

**Không có kết luận “Karpenter luôn tốt hơn CA” hoặc “CA luôn rẻ hơn Karpenter”.** Lựa chọn phụ thuộc cloud, maturity, workload diversity, governance, chuẩn node image, audit, cost model và khả năng vận hành platform.

### 9.1. Khi CA có thể phù hợp hơn

- Node groups đã chuẩn hóa vòng đời AMI/VMSS/MIG.
- Workloads tương đối đồng nhất về shape/topology.
- Cần chính sách node group/ASG rõ, audit desired capacity.
- Provider hỗ trợ CA trưởng thành trong môi trường đó.
- Platform chưa muốn thêm CRDs/controller và capacity selection model.

### 9.2. Khi Karpenter có thể phù hợp hơn

- Workloads đa dạng CPU/memory/GPU, cần nhiều instance shapes.
- Muốn capacity linh hoạt theo Pods thay vì nhiều groups nhỏ.
- Provider hỗ trợ implementation được platform phê duyệt.
- Muốn tối ưu packing/consolidation và chấp nhận quản lý disruption.
- Có đội ngũ quản trị NodePool/NodeClass, cloud IAM, subnet/security, interruption/drift và image lifecycle.

### 9.3. Không để hai controllers quản lý cùng capacity bừa bãi

Một cluster **có thể** dùng CA cho tập node groups và Karpenter cho NodePools khác khi platform đã phân quyền ownership rõ. Nhưng không để hai controllers cùng điều khiển một capacity target theo cách xung đột:

~~~text
Controller A muốn giữ số lượng máy của group
Controller B muốn consolidate những máy mà A vẫn tính là cần
=> có nguy cơ churn, chi phí, khó xác định desired state
~~~

Đây là sơ đồ rủi ro khái niệm, không phải hành vi tất yếu. Chính sách discovery/tags/NodePools và node ownership phải thiết kế để tránh tranh chấp.

## 10. Lựa chọn theo nền tảng: cloud và managed services

**Node autoscaling gắn chặt cách platform tạo hoặc loại worker nodes.** Trước khi chọn công cụ, cần biết cluster do ai quản lý, được cấp máy bằng dịch vụ nào và autoscaling controller nào đã được provider hỗ trợ.

### 10.1. AWS EKS

Các kiến trúc EKS thường cân nhắc:

- **Cluster Autoscaler** điều chỉnh những Auto Scaling Groups/managed node groups được hỗ trợ.
- **Karpenter** dùng AWS provider với **NodePool** và **EC2NodeClass**, provision EC2 instances theo policy.
- Các chế độ **managed node provisioning** khác do AWS cung cấp nếu cluster đã bật, cần xác định owner và lifecycle riêng.

Không kết luận cluster EKS nào cũng chạy CA hoặc Karpenter. **EC2 quotas, IAM Roles/Pod Identity, subnets, security groups, EKS CNI IP address capacity, AMI và EBS zone** đều có thể chặn scale.

Ví dụ ứng dụng Java cần CPU nodes nhưng NodeClass subnet selector chỉ chọn một subnet gần hết IP: Karpenter có thể tìm được instance shape phù hợp nhưng vẫn không thể khởi tạo node có network interface dùng được. **Tăng NodePool CPU limit không tạo thêm subnet IPs**.

### 10.2. Google GKE

GKE có những cơ chế **cluster/node pool autoscaling** được quản lý theo chế độ cluster và node pools; các mô hình Standard và Autopilot có khả năng vận hành khác nhau.

Không copy **EC2NodeClass AWS** vào GKE. Kiểm tra GKE Standard node pool autoscaling, node auto-provisioning hoặc Autopilot theo sản phẩm/phiên bản và phân chia trách nhiệm đã được cấp.

### 10.3. Azure AKS

AKS có cơ chế node pool autoscaling trong các cấu hình hỗ trợ và những hướng **Node Auto Provisioning** theo năng lực dịch vụ/phiên bản, trong đó có triển khai dựa trên công nghệ Karpenter.

Không suy mọi AKS cluster hỗ trợ CRD **karpenter.k8s.aws/EC2NodeClass** hoặc có cùng NodePool behavior của AWS. Kiểm tra rõ **VM Scale Sets, AKS node pools, NAP và managed responsibilities** của cluster thực tế.

### 10.4. On-premises và bare metal

Kubernetes on-prem không thể tạo một máy vật lý mới bằng cloud API nếu không có hệ thống capacity/provisioning bên ngoài.

Có thể tồn tại:

- Node pools do nền tảng virtualization riêng quản lý.
- Cloud-provider integration cho OpenStack/VMware hoặc hạ tầng hỗ trợ.
- Karpenter provider implementation riêng nếu có và được platform chấp nhận.
- Một lượng máy cố định, dù controller có “autoscaling” cũng không tạo thêm hardware.

**Không nghĩ cài Cluster Autoscaler manifest lên bare-metal cluster sẽ làm tăng số máy chủ vật lý.** Phải có lớp cung cấp máy thật.

### 10.5. Provider-managed autoscaling

Nếu dịch vụ Kubernetes đã quản lý node automation, application team thường chỉ cần cấu hình hợp đồng nhu cầu:

- Container requests/limits.
- HPA min/max, scale behavior.
- NodeSelector/tolerations/affinity đúng policy.
- PDB, readiness, graceful shutdown.
- Quotas, instance-type constraints và budgets.

Không tự cài thêm CA/Karpenter chỉ vì không tìm thấy một Deployment tên mong đợi trong kube-system; implementation có thể nằm phía provider.

### 10.6. Bảng quyết định sơ bộ

| Bối cảnh | Hướng đầu tiên cần đánh giá | Ai xác thực cuối cùng? |
| --- | --- | --- |
| EKS đã có Managed Node Groups/ASGs | Cluster Autoscaler hoặc provider-managed option hiện hữu | AWS/platform owner |
| EKS cần nhiều shapes, chọn EC2 linh hoạt | Karpenter AWS provider theo policy | AWS/platform owner |
| GKE Standard với node pools | GKE node pool/cluster autoscaling đã hỗ trợ | GKE platform owner |
| GKE Autopilot | Cơ chế quản lý capacity của Autopilot | GKE platform owner |
| AKS managed node pools | AKS Cluster Autoscaler/NAP theo capabilities | AKS platform owner |
| On-prem VMs | CA/provider integration hoặc giải pháp provisioning riêng | Infrastructure owner |
| Bare metal không có provisioning | Capacity planning/manual provisioning hoặc hệ thống hỗ trợ | Datacenter owner |
| Multi-cloud | Định nghĩa abstraction/scheduling policy phù hợp từng provider | Platform architecture team |

**Đây không phải bảng lựa chọn một chiều**: cần đối chiếu ngày triển khai, phiên bản, service level, tính năng hỗ trợ và yêu cầu tổ chức. Đừng chọn một controller chỉ vì tên quen thuộc.

## 11. Karpenter status và API compatibility

### 11.1. Kiểm tra CRDs trước

Các lệnh **chỉ đọc**, có thể thất bại hợp lệ nếu Karpenter chưa cài:

~~~bash
kubectl api-resources --api-group=karpenter.sh
kubectl get nodepools.karpenter.sh
kubectl get nodeclaims.karpenter.sh
kubectl get nodes -o wide
~~~

Với AWS provider, nếu các CRDs tương ứng tồn tại:

~~~bash
kubectl api-resources --api-group=karpenter.k8s.aws
kubectl get ec2nodeclasses.karpenter.k8s.aws
~~~

Nếu API server không nhận resource type, **đừng tự cài CRDs**. Cluster có thể dùng CA, managed autoscaling hoặc provider khác; xác minh với platform team.

### 11.2. Đọc NodePool và NodeClaim

~~~bash
kubectl get nodepool <pool-name> -o yaml
kubectl get nodeclaims.karpenter.sh -o wide
kubectl describe nodepool <pool-name>
kubectl describe nodeclaim <nodeclaim-name>
~~~

Nên xem:

- NodePool **requirements/limits/disruption**.
- NodePool **status.conditions** theo version.
- NodeClaim **status.conditions**, providerID/nodeName và các instance constraints nếu được báo.
- Node objects có labels/taints thuộc pool, có Ready không.
- Events cho capacity/quota, NodeClass chưa Ready, insufficient offerings, Pod constraints mâu thuẫn.

Fields và condition names có thể đổi theo CRD/version. **Không dựa vào một condition có tên đoán trước**; đọc schema và status của cluster đang chạy.

### 11.3. Log controller và quyền đọc

Karpenter controller có thể chạy trong namespace riêng, tên Deployment/Helm release phụ thuộc cách cài:

~~~bash
kubectl get deployments -A
kubectl get pods -A
~~~

Chỉ sau khi **platform xác nhận đúng namespace/deployment**:

~~~bash
kubectl -n <karpenter-namespace> logs deployment/<karpenter-deployment> \
  --since=15m --tail=200
~~~

Log format không portable. Khi chia sẻ thông tin sự cố, ghi lại timestamp, Pod UID, NodePool/NodeClaim và lỗi provider, nhưng không đưa cloud credentials hoặc thông tin infrastructure nhạy cảm lên kênh công khai.

## 12. Capacity planning: requests, DaemonSet overhead và node limits

### 12.1. Công thức ước lượng sơ bộ

Giả sử một node mới có **allocatable CPU C** sau reserved resources. Các DaemonSets yêu cầu tổng CPU là **D**. Pod workload cần CPU request **R**.

Một xấp xỉ rất thô về số Pods chỉ xét CPU:

\[
N_{\mathrm{CPU}} \lesssim \left\lfloor \frac{C-D}{R} \right\rfloor
\]

Nhưng để schedule được cần đồng thời thỏa:

\[
N \leq \min(N_{\mathrm{CPU}},N_{\mathrm{mem}},N_{\mathrm{pods}},N_{\mathrm{extended}})
\]

cùng ràng buộc **affinity, topology, taints, volume, ports và capacity policy**.

Ví dụ:

~~~text
Node allocatable CPU:     3900m
DaemonSet CPU requests:    300m
Workload Pod requests:     600m
Giới hạn theo CPU:         floor((3900-300)/600) = 6 Pods

Node allocatable memory:  7 GiB
DaemonSet memory requests: 1 GiB
Workload Pod memory:       1.5 GiB
Giới hạn theo memory:     floor((7-1)/1.5) = 4 Pods

Số Pod theo hai tài nguyên: tối đa khoảng 4 Pods
~~~

Ví dụ không tính topology, maximum pods, ephemeral-storage, extended resources và overhead khác. Nó dùng cho **capacity reasoning**, không thay scheduler simulation của controller thực.

### 12.2. Requests quá cao và quá thấp đều có hại

**Requests quá cao so với usage**:

- Scheduler cho ít Pods lên node.
- Autoscaler phải tạo thêm node.
- Nodes ít được sử dụng thực tế, tăng chi phí.
- Khó consolidate nếu một Pod có request quá lớn cho mọi node còn lại.

**Requests quá thấp so với usage**:

- Scheduler đặt nhiều Pods lên một node dựa trên “nhu cầu” thấp.
- Runtime CPU contention/memory OOM có thể tăng.
- Node autoscaler không có tín hiệu unschedulable dù hệ thống đang bận.
- Khi HPA tính CPU utilization = usage / request, một request quá nhỏ có thể làm HPA phản ứng bất thường và tăng replicas nhiều hơn dự kiến.

Giải pháp là đo metrics đúng, đặt requests theo baseline thực và memory peak, kiểm thử load, dùng VPA recommendations cẩn trọng, không chỉ giảm requests để bớt chi phí node.

### 12.3. DaemonSet overhead tăng theo số node

Một node mới thường cần:

- CNI agent.
- CSI node plugin.
- Logging/monitoring agent.
- Security agent.
- kube-proxy hoặc dataplane tương ứng.
- DNS/cache agent theo kiến trúc.

Nếu mỗi node mới phải chạy DaemonSet dùng 300m CPU/400Mi memory, **thêm 10 nodes không tạo thêm toàn bộ raw CPU/memory cho ứng dụng**. Node autoscaler có thể tính overhead bằng các nguồn/template sẵn có, nhưng policy DaemonSet sai hoặc bootstrap chậm vẫn gây thiếu allocatable.

### 12.4. Network/IP capacity là giới hạn thường bị bỏ qua

Khi cloud subnet hoặc CNI không còn IP:

- Provider vẫn có thể tạo VM/instance.
- Node có thể không join hoặc không Ready.
- Pod có thể mắc ContainerCreating vì CNI allocate Pod IP thất bại.
- Metrics CPU/memory vẫn cho thấy còn capacity, nhưng Pod không nhận được network interface.

Cần giám sát **subnet free IPs, ENI/secondary IP limits, maxPods, CNI errors, IPAM settings** theo nhà cung cấp. Không sửa maxPods vượt giới hạn network thực để “tăng capacity ảo”.

### 12.5. Storage attach slots và zonal PVC

Node autoscaler có thể cấp node mới cùng CPU/memory phù hợp, nhưng:

- Cloud instance type đã chạm giới hạn số volumes attach.
- PV chỉ khả dụng trong một zone khác.
- Volume RWO còn attach vào node đang Terminating.
- CSI node plugin chưa sẵn sàng.
- Local PV chỉ tồn tại trên một node.

**Autoscaling không di chuyển dữ liệu vật lý hoặc thay đổi access mode**. Một stateful workload cần quy trình detach/attach, topology và dữ liệu nhất quán riêng.

## 13. Autoscaling và chi phí: không chỉ là giảm số nodes

Node autoscaling thường giúp dùng tài nguyên hiệu quả hơn, nhưng quyết định về chi phí có nhiều biến:

| Biến số | Rủi ro | Cách quản lý |
| --- | --- | --- |
| **Minimum nodes/headroom** | Luôn có chi phí nền | Chọn theo traffic spike, startup time, SLO |
| **Maximum nodes/NodePool limits** | Quá cao gây spend tăng bất ngờ | Quota, budget alerts, approval |
| **Instance shape** | Quá lớn gây idle waste, quá nhỏ làm overhead nhiều | Benchmark theo workload requests |
| **Spot/preemptible** | Rẻ hơn nhưng có thể bị gián đoạn | Workloads chịu lỗi, PDB, fallback capacity |
| **On-demand** | Ổn định hơn nhưng giá cao tùy provider | Dùng cho critical workloads theo policy |
| **Consolidation** | Tiết kiệm nhưng gây churn/disruption | Disruption budget, SLO, graceful termination |
| **Node startup** | Cold start tăng latency | Headroom/prewarm theo giờ cao điểm |
| **DaemonSet overhead** | Nhiều node nhỏ tăng chi phí hệ thống | Tối ưu agents/node sizing |
| **Image pull** | Lớn/chậm kéo dài Ready time | Prepull/caching/image hygiene theo policy |
| **Storage/network** | EBS/NFS/egress có chi phí độc lập | Giám sát volumes/snapshots/traffic |
| **LoadBalancer/IPv4** | Node giảm không chắc LB/IP cost giảm | Tính tổng cost of ownership |
| **Cloud quotas** | Limits chặn scale-up dù còn ngân sách | Quota monitoring và requests sớm |

### 13.1. Spot interruption không phải lịch bảo trì

Spot/preemptible instances có thể bị thu hồi bởi provider. Karpenter hay CA không thể bảo đảm thời điểm interruption hoặc duy trì đủ capacity spot khi thị trường thiếu.

Workloads chịu interruption cần:

- Replicas rải failure domains và PDB phù hợp.
- Idempotent jobs/checkpoints cho tác vụ dài.
- Graceful termination khi có tín hiệu báo trước.
- On-demand fallback capacity theo chính sách nếu cần.
- Không giữ state single-writer trên ephemeral local disk nếu không có backup/replication.

**Không dùng Spot cho critical stateful workload chỉ vì chi phí rẻ hơn** khi chưa thiết kế failover, data integrity và business continuity.

### 13.2. Cooldown/scale-down delay

Scale-down quá nhanh sau một đợt traffic spike có thể làm:

~~~text
Demand tăng -> tạo node -> Pod chạy
Demand giảm ngắn -> xóa node
Demand tăng lại -> tạo node lần nữa
=> cold start, cost churn, latency, disruption
~~~

Cần cân bằng **scale-down delay**, consolidation thresholds, HPA stabilization windows, traffic seasonality và SLO. Không dùng duy nhất một tham số để chữa cả HPA và node autoscaling oscillation.

### 13.3. Scale limits không tự là hard cap tiền

Một NodePool giới hạn CPU requests hoặc một node group maxSize giới hạn số nodes có thể tạo, nhưng tổng chi phí còn có:

- Instance pricing khác nhau.
- Data transfer, disks, snapshots, load balancers.
- Phần resources ngoài NodePool/group đó.
- Những nodes tồn tại ngoài managed group.
- Cloud shared services.

Cần dùng **cost allocation tags, quotas, budgets và alerts** phía provider cùng policy Kubernetes. Không xem một trường maxSize là hệ thống billing guardrail hoàn chỉnh.

## 14. Lab quan sát-first: từ Pod requests đến node capacity

Lab gồm hai cấp:

1. **Phần quan sát chỉ đọc:** an toàn nhất trên cluster dùng chung, cho phép phân biệt số Pod đang Pending, Node Allocatable, các dấu hiệu controller hiện hữu và constraints.
2. **Phần Deployment nhỏ, tùy chọn:** chỉ chạy trong namespace được cấp với quota và permission rõ, tăng replicas rất nhẹ rồi trả về mức ban đầu. Nếu cluster đủ capacity, **không nhất thiết tạo thêm node** và đó là kết quả đúng. Mục tiêu là quan sát chuỗi scheduler/Pod; không cố làm cluster thiếu CPU để buộc autoscaler chạy.

**Bài không cài Cluster Autoscaler/Karpenter**, không sửa node groups/NodePools/NodeClasses, không tắt node, không drain, không đổi cloud IAM và không cấp public LoadBalancer. Người học không có quyền phải dừng ở phần quan sát, không tìm cách vượt giới hạn.

### 14.1. Chuẩn bị và an toàn

Trước khi thực hành:

- Có kubectl context đúng cluster **lab/staging được cho phép**.
- Tài khoản có quyền get/list/describe Pods, Nodes và events tương ứng; một số cluster hạn chế get nodes do RBAC.
- Nếu chạy phần tạo workload, có namespace **autoscale-lab** thuộc quyền của bạn hoặc namespace thử nghiệm đã được cấp, quota cho tối đa vài Pods.
- Có Linux node, image **busybox:1.36** đã được platform chấp nhận.
- Biết loại autoscaling hiện có qua documentation/platform owner; không giả định chạy CA/Karpenter.
- Chi phí/quota được phê duyệt; không làm lab ở cluster public hoặc production bận.
- Dữ liệu trong Pod là không nhạy cảm, không cần PVC, Service, Secret hoặc credentials.

**Tuyệt đối không tạo một Pod yêu cầu 100 CPU hay một Deployment hàng nghìn replicas chỉ để thấy node tăng.** Việc đó có thể kích hoạt cloud spend, gây congestion và ảnh hưởng workloads khác.

### 14.2. Bước 1 — Xác minh context, Nodes và trạng thái

~~~bash
kubectl config current-context

kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone,kubernetes.io/arch
kubectl get pods -A --field-selector=status.phase=Pending
~~~

Ghi nhận:

- Node count hiện tại.
- Các node Ready/NotReady.
- Labels về zone, arch và node pool nếu platform dùng.
- Pending Pods có thực sự **Unschedulable** hay đang Pending vì image pull/mount?
- Cluster có quotas/constraints cần xem trước không?

Nếu RBAC không cho đọc toàn cluster, giới hạn phạm vi namespace:

~~~bash
kubectl -n <allowed-namespace> get pods -o wide
kubectl -n <allowed-namespace> get events \
  --sort-by=.metadata.creationTimestamp
~~~

Không tự xin cluster-admin chỉ để đọc node data; có thể đề nghị platform gửi báo cáo capacity đã được làm sạch thông tin nhạy cảm.

### 14.3. Bước 2 — Đọc resource requests của Pod

Chọn một Pending Pod thuộc namespace được phép:

~~~bash
kubectl -n <allowed-namespace> describe pod <pending-pod-name>

kubectl -n <allowed-namespace> get pod <pending-pod-name> \
  -o jsonpath='{.spec.containers[*].resources}{"\n"}'
~~~

Nhìn vào phần **Events**:

~~~text
Warning  FailedScheduling
0/3 nodes are available: 3 Insufficient cpu
~~~

Đây là **ví dụ minh họa**, không phải log có thật. Trong thực tế có thể nhiều nguyên nhân đồng thời: Insufficient memory, untolerated taints, node affinity hoặc volume node affinity conflict.

Phân tích thêm:

- CPU/memory requests của Pod hiệu dụng (tính init containers và overhead).
- NodeSelector/required affinity, taints/tolerations.
- PVC/PV topology nếu workload stateful.
- Pod PriorityClass/preemption policy.
- Giới hạn số Pods/CNI IPs.

**Kết luận hợp lệ:** “Pod chưa schedule vì không đủ CPU requests theo điều kiện scheduler”, không phải “node CPU runtime đã đạt 100%”.

### 14.4. Bước 3 — Đọc Node Allocatable và các Pods đang reserve

~~~bash
kubectl describe node <node-name>
kubectl get node <node-name> \
  -o jsonpath='{.status.allocatable.cpu}{" cpu\n"}{.status.allocatable.memory}{" memory\n"}{.status.allocatable.pods}{" pods\n"}'
~~~

Trong **kubectl describe node**, đọc các phần:

- **Capacity** và **Allocatable**.
- **Non-terminated Pods**.
- **Allocated resources** (requests/limits).
- **Conditions**, Pressure và Events.
- **Taints** và labels.
- Zone/OS/arch.

Có thể kiểm tra runtime metrics nếu metrics-server cho phép:

~~~bash
kubectl top nodes
kubectl top pods -n <allowed-namespace>
~~~

**Top là usage, describe node cho scheduling reservations.** Hai số có thể khác đáng kể.

### 14.5. Bước 4 — Xác minh loại autoscaler mà không sửa

Nếu platform xác nhận dùng CA:

~~~bash
kubectl -n kube-system get deployments
~~~

Sau khi biết đúng tên CA Deployment mới đọc:

~~~bash
kubectl -n kube-system logs deployment/<ca-deployment-name> \
  --since=15m --tail=100
~~~

Nếu platform xác nhận dùng Karpenter:

~~~bash
kubectl api-resources --api-group=karpenter.sh
kubectl get nodepools.karpenter.sh
kubectl get nodeclaims.karpenter.sh
~~~

Nếu dùng managed node autoscaling của provider, cần xem dashboards/events do provider cung cấp theo quyền được cấp. **Không thấy CA/Karpenter Deployment không có nghĩa cluster không thể scale node.**

Quan sát các trường hợp:

- Autoscaler nhận ra Pod unschedulable nhưng báo **max size/limits/quota**.
- Không tìm được node group/NodePool phù hợp với Pod labels/zone.
- Capacity được yêu cầu nhưng cloud API báo không đủ instance.
- Node mới có thể đang Creating/NotReady rồi dần Ready.
- Không có bất kỳ Pending Unschedulable Pod nào, nên controller không cần scale.

### 14.6. Bước 5 — Chỉ nếu được phép: tạo namespace lab

~~~bash
kubectl auth can-i create namespaces
kubectl create namespace autoscale-lab

kubectl auth can-i create deployments -n autoscale-lab
kubectl auth can-i get pods -n autoscale-lab
kubectl auth can-i get events -n autoscale-lab
kubectl -n autoscale-lab get resourcequota,limitrange
~~~

Nếu không được phép tạo Namespace, dùng namespace riêng đã được cấp và thay **metadata.namespace**/các lệnh **-n**. Không ghi đè object tên **requests-demo** đã tồn tại của người khác.

Nếu ResourceQuota/LimitRange không đáp ứng, **dừng lab** hoặc điều chỉnh quy mô theo chính sách; không tự sửa quota toàn namespace.

### 14.7. Bước 6 — Lưu file requests-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: requests-demo
  namespace: autoscale-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: requests-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: requests-demo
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
              echo "Waiting with small, explicit resource requests"
              while true; do sleep 30; done
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
~~~

**Vì sao manifest nhỏ?**

- Chỉ có **replicas:1** và mỗi Pod yêu cầu **50m CPU, 32Mi RAM**, không cố gây thiếu capacity.
- Không mount storage, không tạo Service/NodePort/LB, không cần quyền Kubernetes API.
- Chạy non-root, root filesystem read-only, drop Linux capabilities.
- Không có readiness probe vì đây là workload giả lập chỉ để quan sát **scheduling/resource requests**, không phải dịch vụ HTTP production.
- Linux nodeSelector phổ biến, nhưng nếu cluster chỉ có Windows nodes hoặc image pull bị hạn chế, không apply cho môi trường đó.

**Không tự tăng requests lên mức lớn để ép FailedScheduling.** Đó là thay đổi capacity có thể tốn tiền và gây ảnh hưởng đến cluster khác.

### 14.8. Bước 7 — Dry-run, apply và ghi baseline

~~~bash
kubectl apply --dry-run=server -f requests-demo.yaml
kubectl apply -f requests-demo.yaml

kubectl -n autoscale-lab rollout status \
  deployment/requests-demo --timeout=180s

kubectl -n autoscale-lab get deployments,pods -o wide
kubectl get nodes -o wide
~~~

Lưu lại số Nodes ban đầu và Pod placements. Nếu rollout timeout:

~~~bash
kubectl -n autoscale-lab describe deployment requests-demo
kubectl -n autoscale-lab get pods -o wide
kubectl -n autoscale-lab get events \
  --sort-by=.metadata.creationTimestamp
~~~

Phân loại lỗi: Pod Pending do requests, image pull, admission, quota hoặc nodeSelector; đừng kết luận node autoscaler thất bại chỉ vì image Registry chưa kéo xong.

### 14.9. Bước 8 — Tăng rất nhẹ replicas (tùy chọn)

**Chỉ làm nếu cluster thử nghiệm cho phép** thêm vài Pods và số lượng không gây chi phí mới ngoài phạm vi phê duyệt:

~~~bash
kubectl -n autoscale-lab scale deployment/requests-demo --replicas=4

kubectl -n autoscale-lab get pods \
  -l 'app.kubernetes.io/name=requests-demo' -o wide

kubectl -n autoscale-lab get events \
  --sort-by=.metadata.creationTimestamp

kubectl get nodes -o wide
~~~

Bốn Pods chỉ yêu cầu tổng khoảng **200m CPU và 128Mi memory** trước overhead; trên cluster còn trống, tất cả có thể schedule ngay và **node count không đổi**.

**Đây là kết quả hợp lệ của lab.** Nó chứng minh scheduler tận dụng nodes hiện có; không chứng minh autoscaler không hoạt động. Nếu tình cờ một Pod Pending vì constraint/capacity, đọc Events và quan sát autoscaler theo platform, không tăng thêm requests/replicas.

### 14.10. Bước 9 — Nhìn chuỗi trạng thái thay vì chỉ số node

Khi có Pod Pending thật, ghi:

~~~text
Thời điểm Pod được tạo (metadata.creationTimestamp)
  -> FailedScheduling event đầu tiên
  -> Autoscaler nhận diện nhu cầu
  -> Provider nhận yêu cầu tạo node
  -> Node object xuất hiện và Ready
  -> Pod được gán spec.nodeName
  -> Container Running
~~~

Trong lab nhỏ, có thể **không xuất hiện các bước cấp node mới**, vì scheduler đã tìm được chỗ ngay. Không tạo pressure nhân tạo để cố đủ các bước; dùng một case study mô phỏng ở phần sau.

Nếu theo dõi:

~~~bash
kubectl -n autoscale-lab get pods -o wide --watch
~~~

dừng watch bằng **Ctrl+C**. Không chạy vô hạn và không nhầm việc stop watch với xóa workload.

### 14.11. Bước 10 — Trả replicas về 1 và cleanup

Nếu đã scale từ 1 lên 4:

~~~bash
kubectl -n autoscale-lab scale deployment/requests-demo --replicas=1
kubectl -n autoscale-lab rollout status \
  deployment/requests-demo --timeout=180s

kubectl -n autoscale-lab get deployments,pods -o wide
~~~

Nếu triển khai theo GitOps, phải cập nhật nguồn **desired replicas** thay vì để controller tự phục hồi 4 replicas. Trong lab thủ công, cleanup:

~~~bash
kubectl -n autoscale-lab delete deployment requests-demo --ignore-not-found
~~~

Chỉ xóa namespace **autoscale-lab** nếu chính bạn tạo riêng và xác nhận không có resources người khác. Không xóa/cordon/drain Nodes; autoscaler sẽ tự quản lý nodes nếu có nhu cầu scale-down và chính sách cho phép.

## 15. Case study: HPA tăng replicas, node autoscaler chưa tăng nodes

Giả sử cluster có:

~~~text
Node-a allocatable: 2000m CPU
Node-b allocatable: 2000m CPU
Đã reserve bằng requests: gần 100% ở cả hai

Deployment orders-api:
  replicas 3 -> HPA desired replicas 8
  requests mỗi Pod: 500m CPU, 512Mi memory

Pod mới:
  5 Pods tạo ra
  1 Pod đặt được nhờ chỗ được giải phóng
  4 Pods vẫn Pending với Insufficient cpu
~~~

### 15.1. Quy trình suy luận đúng

1. HPA có thể đã tăng replicas thành công; **không sửa HPA chỉ vì còn Pending**.
2. Scheduler đánh dấu các Pods còn lại unschedulable.
3. Node autoscaler xem liệu một node hợp lệ có thể chứa chúng không.
4. Nếu CA: group template nào có 500m+ memory/overhead đủ và còn maxSize?
5. Nếu Karpenter: NodePool nào cho phép shape/zone/arch/capacity, còn limits và NodeClass Ready?
6. Nếu provider: còn quota, subnet IPs, instance availability và quyền cloud API không?
7. Sau khi node được tạo: CNI/CSI/DaemonSet, image pull và readiness có hoàn thành không?
8. Kiểm tra error rate/latency người dùng trong suốt cold start, không chờ Pod Ready mới bắt đầu quan sát.

### 15.2. Một phản ví dụ quan trọng

Nếu tất cả Pending Pods có:

~~~yaml
nodeSelector:
  kubernetes.io/arch: arm64
~~~

trong khi mọi node group/NodePool chỉ cho **amd64**, tăng số node amd64 không giúp gì. Phải sửa **node architecture contract hoặc pool policy** khi được phê duyệt; không tự loại bỏ selector nếu image chỉ hỗ trợ arm64.

### 15.3. Ví dụ workload với PVC zonal

Nếu Pod cần PVC đã Bound tại zone-a nhưng NodePool mới chỉ được provision tại zone-b, autoscaler không thể đơn giản tạo node và mount volume ở zone-b.

Ngay cả khi **ReadWriteOnce (RWO)** cho phép attach volume lần lượt ở các node phù hợp, nó không cho phép hai nodes cùng ghi tùy ý hoặc tự chuyển disk sang zone khác. Với **ReadWriteOncePod (RWOP)**, ràng buộc một Pod dùng volume càng cần được tôn trọng trong quy trình evict, detach và tạo Pod thay thế. Không force delete Pod hay force detach volume để ép node autoscaling hoàn tất khi chưa có xác minh fencing của storage owner.

Giải pháp cần tương thích **PV nodeAffinity/StorageClass topology**, lựa chọn node trong zone-a hoặc **data migration/replication** nếu thực sự muốn chuyển zone. HPA và NodePool CPU limits không thay đổi nơi dữ liệu tồn tại.

## 16. Case study: sau traffic spike node count vẫn cao

Một nền tảng vừa trải qua peak load; HPA scale Deployment từ 20 về 5 replicas, nhưng node count gần như không giảm.

Khả năng gồm:

- CA node group **minSize** đã chạm.
- Karpenter NodePool/NodeClass/policy có **disruption budgets**, consolidateAfter/expiration settings hoặc workloads không thể evict.
- Nodes còn DaemonSet/system Pods và requests đủ khiến khó gom.
- PDB minAvailable quá chặt, hoặc Pod không thuộc controller có quyền evict theo policy.
- Pod dùng local storage, PVC zonal/RWO hoặc Pod affinity/topology khó dời.
- Node taints/arch/instance shape làm Pods không vừa các node còn lại.
- Workloads vẫn giữ high requests dù usage thấp.
- Managed provider đang có scale-down cooldown hoặc delay.
- Node có annotations/policies bảo vệ không cho voluntary disruption.
- Traffic có thể tăng trở lại, platform chủ động giữ warm capacity.

**Không giải quyết bằng cách xóa Nodes trực tiếp qua kubectl delete node hoặc cloud console**. Xóa object Node có thể không dừng VM, bỏ qua drain/CSI detach, mất dữ liệu và làm controllers/managed group khôi phục theo policy.

### 16.1. Các bước điều tra

~~~bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get poddisruptionbudgets -A
kubectl top nodes
~~~

Trong trường hợp dùng Karpenter, kiểm tra NodePool disruption và NodeClaims; với CA, xem group min/max, scale-down logs và exclusion logic. Thu thập lý do **không evict được** thay vì chỉ dựa CPU dashboard.

### 16.2. PDB bảo vệ availability nhưng có thể giữ chi phí

Một PDB:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
~~~

nếu Deployment chỉ có **2 Ready Pods**, voluntary eviction có thể bị chặn vì mất một Pod sẽ vi phạm minAvailable. Điều này có thể bảo vệ SLO nhưng cũng ngăn node consolidation.

**Không xóa PDB production để giảm chi phí**. Cần xem có thể tăng replicas đủ để giữ availability, đổi placement, nâng cấp startup/readiness hoặc điều chỉnh PDB theo phê duyệt.

### 16.3. Workloads ghi dữ liệu và detach/mount

Nếu node chứa một database dùng PVC RWO, voluntary scale-down phải xét:

- Pod có graceful termination.
- Volume có thể detach hợp lệ khỏi node cũ.
- Node mới phù hợp zone/CSI attach constraints.
- Pod mới đọc lại dữ liệu nhất quán, ứng dụng recovery xong mới Ready.
- Không có writers đồng thời hoặc force detach.

**Không dùng Karpenter consolidation hay CA scale-down để bỏ qua yêu cầu fencing và data integrity.**

## 17. Chẩn đoán node autoscaling theo từng giai đoạn

Một lỗi Pending có thể nằm ở scheduler, autoscaler, cloud provider, bootstrap hoặc ứng dụng. Sơ đồ dưới đây giúp đi đúng tầng:

~~~mermaid
flowchart TD
    A["Pod chưa Ready"] --> B{"Pod đã được schedule vào Node?"}
    B -->|Có| C["Kiểm tra kubelet, CNI, CSI, image pull, app readiness"]
    B -->|Chưa| D{"Scheduler báo Unschedulable?"}
    D -->|Không| E["Quota, admission, PVC binding, scheduling queue"]
    D -->|Có| F{"Node group/NodePool hợp lệ cho Pod?"}
    F -->|Không| G["Requests, arch, taints, affinity, PV topology"]
    F -->|Có| H{"Autoscaler được phép scale?"}
    H -->|Không| I["Max size, NodePool limits, quota, policy"]
    H -->|Có| J{"Cloud provision có thành công?"}
    J -->|Không| K["API errors, IAM, subnet, offerings, capacity"]
    J -->|Có| L{"Node Ready và Pod schedulable?"}
    L -->|Không| M["Bootstrap, labels, CNI/CSI, Node taints"]
    L -->|Có| C
~~~

### 17.1. Phân biệt FailedScheduling với lỗi runtime

~~~bash
kubectl -n production get pod <pod-name> -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Các tình huống:

- **FailedScheduling / Insufficient cpu/memory:** scheduler không có node đủ điều kiện theo requests.
- **FailedScheduling / untolerated taint:** Pod không được đặt trên nodes có taints tương ứng.
- **FailedScheduling / node affinity hoặc nodeSelector conflict:** node labels không thỏa.
- **FailedScheduling / volume node affinity conflict:** topology PVC/PV không phù hợp.
- **ImagePullBackOff/ErrImagePull:** Pod đã được schedule; sửa registry/auth/network thay vì node autoscaler.
- **FailedMount:** node/CSI/storage; node autoscaler có thể không giải quyết nếu volume không thể attach.
- **CrashLoopBackOff:** process app lỗi; tăng node capacity thường không sửa code.
- **Pending Pod chưa bị scheduler đánh dấu Unschedulable:** cần xem PVC binding/admission/gates/queue, không suy autoscaler sẽ phản ứng ngay.

### 17.2. Autoscaler không nhận hoặc không thể dùng Pod

Nếu Pod Pending/Unschedulable đủ lâu mà chưa có scale action:

- CA có discover đúng node groups? Nhóm đã maxSize chưa?
- Karpenter có NodePool nào khớp Pod và NodeClass Ready?
- Scheduler có xét Preemption/PriorityClass hoặc Pod bị filter theo chính sách autoscaler không?
- Pod yêu cầu GPU/architecture/hugepages/ephemeral-storage vượt offering?
- Có một required nodeAffinity impossible hoặc topology spread hard constraint?
- Pod cần PVC chỉ attach zone-a nhưng pools tạo node zone-b?
- Taints/labels của templates khác node thực?
- Cluster limits/provider quota đã đạt?
- Có capacity mới nhưng launch đang chờ quá lâu do bootstrap?

**Không gom mọi lỗi thành “autoscaler không hoạt động”.** Một autoscaler có thể xử lý đúng bằng cách **không tạo node nào** nếu không có lựa chọn hợp lệ theo policy.

### 17.3. Node tạo rồi NotReady

~~~bash
kubectl get nodes -o wide
kubectl describe node <new-node-name>
kubectl get pods -A --field-selector=spec.nodeName=<new-node-name>
~~~

Nếu đủ quyền, xem:

- Node Conditions: Ready, NetworkUnavailable, DiskPressure, MemoryPressure.
- kubelet auth/bootstrap và certificate.
- CNI DaemonSet có chạy, IPAM/subnet có IP không.
- CSI node plugin nếu workload cần volume.
- Image pull/registry access.
- Node taints như **node.kubernetes.io/not-ready** hoặc taints khởi tạo thuộc platform.
- Architecture/OS, labels và resource allocatable.
- Node mới có giống template mà scheduler/CA/Karpenter dự kiến không.

Lưu ý **kubectl get pods -A --field-selector=spec.nodeName=...** dùng field selector API để lọc Pods theo node; nếu RBAC không cho cluster-wide, nhờ platform owner lấy dữ liệu.

### 17.4. Scale-up chậm không nhất thiết là controller lỗi

Các phần thời gian:

~~~text
T0: Pod Pending
T1: Autoscaler quyết định provision
T2: Cloud API chấp nhận yêu cầu
T3: VM/instance boot
T4: kubelet register Node
T5: Node Ready, CNI/CSI daemonsets hoàn tất
T6: Scheduler gán Pod
T7: image pull, app startup, readiness
~~~

Đo T0→T1 để hiểu autoscaler detection/scheduling; T1→T5 để hiểu infrastructure; T5→T7 để hiểu workload startup. Một image nhiều gigabytes hoặc ứng dụng Java warmup lâu có thể làm T7 kéo dài dù node đã Ready nhanh.

**Đừng thay scale-up flags ngẫu nhiên khi bottleneck là image pull hoặc Java startup.**

### 17.5. Scale-down kẹt: phân loại nguyên nhân

| Nhóm nguyên nhân | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Min capacity | CA node group minSize, warm pool | Desired/min group size |
| Controller policy | Karpenter consolidation delay, disruption budgets | NodePool disruption/status |
| PDB | minAvailable không cho evict Pod | kubectl get pdb -A, allowed disruptions |
| Pod không di chuyển | Local storage, unmanaged Pod, do-not-disrupt policy | Pod specs, annotations, ownerReferences |
| Scheduling | Pod không thể vừa nodes còn lại | Requests, affinity, taints, topology |
| Storage | PVC RWO/zonal, CSI detach delay | PV nodeAffinity, VolumeAttachment, events |
| System DaemonSet | Overhead và node lifecycle restrictions | DaemonSet placement/requests |
| Idle threshold | Requests vẫn cao dù CPU usage thấp | Node allocated resources, Pod requests |
| Recent scale-up | Cooldown hoặc cooldown analog của controller | Logs và policy version |
| Cloud API errors | Terminate/replace bị từ chối | Provider events/quota/permissions |

Không xóa PDB, annotation bảo vệ node hoặc PV finalizer như thao tác mặc định. Những constraint này có thể bảo vệ availability và dữ liệu.

## 18. Bảng sự cố cụ thể và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/điều chỉnh |
| --- | --- | --- |
| HPA desired replicas tăng nhưng Pod Pending | Thiếu allocatable hoặc ràng buộc scheduling | Describe Pod, Node Allocatable, Pod requests |
| Node CPU top thấp nhưng scale-up | Pod requests lớn hoặc unschedulable | Allocated resources thay vì chỉ usage |
| Node CPU top cao nhưng không scale-up | Không có Unschedulable Pod; requests thấp | HPA settings, requests, metrics |
| CA không thấy node group có thể scale | Discovery tags/templates/group policy | CA logs, provider groups |
| CA group đang maxSize | Min/max policy giới hạn | Xin review capacity, không patch bừa |
| Karpenter Pod incompatible with NodePool | Arch, taints, zone, instance type requirements | NodePool requirements, Pod spec |
| Karpenter NodeClass not ready | Subnet/security/AMI/provider permissions | NodeClass conditions, provider events |
| NodePool limits reached | cpu/memory/other limit đã đạt | NodePool spec/status, quota |
| Cloud vCPU quota exhausted | Provider từ chối tạo instance | Provider quotas/events |
| Spot instance unavailable | Thị trường/zone/capacity pool thiếu | Offerings, on-demand fallback theo policy |
| Node tạo ra nhưng NotReady | Bootstrap, kubelet, CNI, IAM, disk pressure | Node describe, platform logs |
| Pod vẫn Pending sau node Ready | Labels/taints/topology không phù hợp | Pod scheduler events và node labels |
| Pod stuck ContainerCreating | Image pull, CNI hoặc CSI mount | Pod Events, daemonsets/driver |
| PV volume node affinity conflict | Zonal/local storage | PV/node topology, data migration nếu cần |
| Too many Pods | MaxPods/CNI IP addresses | Node allocatable.pods, IPAM |
| NodeGroup mới nhưng Service không nhận requests | App chưa Ready hoặc EndpointSlice chưa cập nhật | Readiness, Service selector, EndpointSlice |
| CA scale-down blocked by PDB | PDB không đủ allowed disruptions | PDB and replica planning |
| Karpenter consolidation không diễn ra | PDB, disruption budget, requests/topology | NodePool status, node events |
| Node bị thay quá thường xuyên | Drift/expiration/consolidation/Spot interruptions | Node lifecycle policy, timestamps |
| Scale-up liên tục khi traffic dao động | HPA oscillation, requests thấp, no cooldown | HPA stabilization, autoscaler policy |
| Pod scale-up xong OOM | Memory limit/request sai hoặc leak | Container metrics/logs, request sizing |
| Ingress trả 503 khi node mới Ready | Pods chưa Ready hoặc routes khác | EndpointSlice/Gateway/Ingress status |
| CA và Karpenter cùng can thiệp | Ownership capacity không rõ | Discovery/groups/NodePools, platform design |
| Autoscaler controller có 403 cloud API | IAM/identity thiếu quyền | Provider-specific permission logs |
| Network IPs cạn khi provision | Subnet/IPAM/CNI giới hạn | Free IPs, CNI logs |
| GPU Pod Pending | Thiếu offering/driver/device plugin | NodePool/group GPU type và plugin |
| Scale-down gây downtime | Ít replicas, PDB/probe/drain yếu | SLO, PDB, grace period, topology spread |
| Stateful volume không detach | Node cũ chưa dừng/CSI Multi-Attach | CSI/storage owner, fencing policy |
| Cluster cost không giảm | Min nodes, PVC/LB costs, consolidation blocked | Billing + policy + scheduler metrics |

### 18.1. Hành động tuyệt đối không dùng làm “mẹo sửa nhanh”

- Không xóa hàng loạt **Pending Pods** nếu Deployment/HPA tiếp tục tạo lại nhu cầu.
- Không bỏ **nodeSelector/taints** bảo mật chỉ để một Pod chạy trên mọi node.
- Không cấp **cluster-admin/IAM administrator** cho autoscaler khi nhận 403.
- Không tăng **max node size/NodePool limits** vô điều kiện mà không kiểm tra cost/quota.
- Không **drain/cordon/delete Nodes** trên cluster dùng chung để tạo tình huống test.
- Không **force delete Pod/stateful volume attachment** để ép consolidation.
- Không tắt PDB toàn bộ để tiết kiệm node.
- Không ép chuyển PV zonal sang zone khác chỉ bằng sửa node labels.
- Không tắt resource requests để giảm giá nếu app cần dự trữ tài nguyên thật.
- Không suy node có Ready thì image, PVC và application readiness đều đạt.

## 19. Bảo mật, RBAC và ranh giới quyền cloud

Node autoscaler cần thao tác **trên tầng hạ tầng**, nên quyền của nó nhạy cảm hơn nhiều ứng dụng thông thường.

### 19.1. Những quyền cần phân biệt

| Chủ thể | Nhu cầu điển hình | Giới hạn |
| --- | --- | --- |
| Application team | Tạo Deployment/Pod, HPA, đọc Events/metrics trong namespace | Không cần create cloud instances trực tiếp |
| Scheduler | Chọn node cho Pod | Không tự gọi provider để provision VM |
| CA/Karpenter controller | Đọc Pods/Nodes và điều khiển capacity được cấp phép | Chỉ được quyền trên nhóm/NodePools/resources liên quan |
| Cloud node identity | Bootstrap, join cluster, kéo images, dùng CNI/CSI theo policy | Không cấp admin cloud toàn tài khoản |
| Platform/storage team | Quản lý node pools, IAM, CSI, quotas, PDB exceptions | Có review, audit và incident runbook |
| Security/FinOps | Policy quotas, budget, network/security group limits | Không đưa secrets vào logs/config |

**RBAC trong Kubernetes và IAM/cloud permissions là hai lớp khác nhau.** Một ServiceAccount được phép get Pods không đồng nghĩa được tạo EC2; cần cloud role/binding được provider hỗ trợ.

### 19.2. Hạn chế quyền của autoscaler

Các hướng thiết kế:

- Scope cloud IAM actions tới những instance/node groups/resources được controller sở hữu khi provider hỗ trợ.
- Dùng cloud identity integration chính thức thay vì long-lived static API keys trong Secret.
- Giới hạn ServiceAccount/RBAC của autoscaler theo manifest/phiên bản được platform phê duyệt.
- Tách quyền của app team khỏi quyền sửa NodeClass/NodePool và cloud group min/max.
- Có admission policy cho instance types, architectures, AMI/images, tags và CIDRs.
- Chỉ cho phép subnets và security groups đã review; không provision nodes vào public networks vô tình.
- Dùng audit trails cho thay đổi NodePool, NodeClass, node groups, IAM và provider instances.

**Đừng coi NodePool YAML là vô hại**: sửa NodeClass có thể tạo instances với network/security posture khác, gây drift và thay hàng loạt nodes.

### 19.3. Admission và governance ở workload layer

Pod specs ảnh hưởng trực tiếp cloud spend. Một người có quyền tạo Pod/Deployment và thay requests lớn có thể tạo áp lực khiến node autoscaler tăng capacity, ngay cả khi họ không có quyền sửa node group.

Để kiểm soát:

- **ResourceQuota** giới hạn requests.cpu/memory, Pods, PVCs trong namespace.
- **LimitRange** yêu cầu requests/limits hợp lý.
- Policy cho nodeSelector/tolerations, GPU usage, topology và PriorityClass.
- HPA maxReplicas theo rủi ro.
- Admission/OPA/Kyverno hoặc công cụ đã được platform triển khai để ngăn workload vượt ranh giới.
- Cost allocation labels/namespace budgets và cảnh báo.

Không sửa toàn cluster chỉ để chống một team tạo workload lớn; thiết kế quyền và quotas theo namespace/tenant.

### 19.4. Taints, node labels và isolation

Node taints/tolerations và label selectors có thể được dùng để tách workloads nhạy cảm (GPU, security, on-demand, dedicated nodes). Nhưng:

- Toleration chỉ cho phép scheduling trên node có taint, không bảo đảm Pod sẽ được đặt ở đó.
- NodeSelector/affinity chọn labels; labels bảo mật cần được bảo vệ khỏi bị thay tùy ý.
- Một NodePool mới có label giống nhưng security posture khác có thể phá ranh giới isolation.
- Karpenter/CA phải tạo nodes với labels/taints đúng template.
- Dedicated capacity nên có admission/RBAC và cloud-level boundaries thích hợp.

**Không bỏ taints để làm Pod Pending biến mất** khi chính taint đang bảo vệ isolation.

### 19.5. Secrets, logs và dữ liệu node

Node bootstrap/UserData/NodeClass và autoscaler logs có thể chứa identifiers, paths hoặc cấu hình nhạy cảm. Không chép cloud credentials, kubelet bootstrap tokens, instance profiles hoặc environment variables vào bài học/support ticket.

Dùng audit redaction, short-lived identities và các công cụ logging được tổ chức phê duyệt. Khi cần hỗ trợ, chia sẻ thông tin lỗi/timestamp đã làm sạch thay vì toàn bộ secrets.

## 20. Quan sát và cảnh báo cho node autoscaling

Một hệ thống node autoscaling ổn định cần metrics ở ít nhất bốn lớp.

### 20.1. Scheduler/Pod

- Số Pod **Pending và Unschedulable** theo namespace/priority/constraint.
- Thời gian từ Pod creation tới Scheduled.
- FailedScheduling reasons: Insufficient cpu/memory, taints, affinity, PV topology.
- Requested/allocated CPU, memory và Pod count per node.
- HPA desired/current replicas, số Pods Ready, startup latency.

### 20.2. Autoscaler/controller

- Scale-up decisions, attempted/succeeded/failed provisioning.
- Node groups/NodePool max limits và headroom.
- Unschedulable Pod fit failures theo group/pool.
- Consolidation candidates và lý do bị chặn.
- Controller reconcile errors, cloud API throttling.
- NodeClaims hoặc provider operations trạng thái tạo/terminate.
- Số Nodes bất thường ở trạng thái Empty/Underutilized nhưng chưa được gỡ.

### 20.3. Infrastructure

- Node provisioning duration, registration time, Ready time.
- Cloud quota, instance capacity availability, failure/error codes.
- Subnet IP capacity, CNI IPAM errors, max pods.
- CSI plugin readiness, attachment limit, zonal PV availability.
- Image pull, registry throughput, bootstrapping errors.
- Node NotReady/Spot interruptions và số lần thay instance.

### 20.4. Ứng dụng và chi phí

- Request rate, latency p95/p99, 5xx và business failures.
- Pod CPU throttling, OOM, restart counts, readiness.
- Cost theo node pool/instance type/capacity type/namespace.
- Idle capacity/headroom vs startup SLO.
- Churn/consolidation rate và số disruptions.
- Storage/network/LB costs không giảm theo số nodes.
- RPO/RTO đối với stateful services.

### 20.5. Mục tiêu SLO đo theo chuỗi

Không chỉ đặt SLO “node tạo trong X giây” nếu người dùng còn phải đợi Pod khởi động.

Ví dụ hệ thống có thể theo dõi:

~~~text
T_pod_created
T_first_unschedulable
T_autoscaler_request
T_node_registered
T_node_ready
T_pod_scheduled
T_container_started
T_pod_ready
T_first_successful_request
~~~

Những chênh lệch này giúp phân biệt **scheduler delay, provider startup, kubelet/CNI/CSI, image pull và JVM warm-up**. Thời gian kỳ vọng phải đo theo platform và ứng dụng thực; không đưa một SLA mặc định cho mọi cloud.

### 20.6. Cảnh báo có ý nghĩa

Gợi ý các tình huống cần alert:

- Unschedulable Pod count cao hoặc duration vượt SLO.
- NodePool/group đã chạm limits nhưng workloads còn Pending.
- Cloud API errors/quota/subnet IPs gần cạn.
- Node mới NotReady quá lâu.
- Tốc độ node provision/termination tăng đột biến.
- Pod evictions hoặc PDB blocking kéo dài.
- Persistent storage failover gây Multi-Attach trong khi scale-down.
- Cost spike hoặc requests lớn bất thường từ một namespace.
- HPA desired replicas tăng nhưng Ready replicas không tăng sau khoảng thời gian hợp lý.

**Không alert chỉ vì “có một Pod Pending trong vài giây”** khi hệ thống chủ động scale và có cold start bình thường. Đặt ngưỡng theo workload criticality, baseline và SLO.

## 21. Runbook thực tế: khi ứng dụng tăng tải nhưng thiếu node

Một runbook production nên giúp người trực trả lời **tại sao workload chưa Ready**, xác định rõ owner cho từng lớp và tránh hành động rủi ro.

### 21.1. Thu thập dữ kiện ban đầu

Ghi lại:

- Cluster/context, namespace, tên Deployment/HPA.
- Sự kiện bắt đầu traffic spike, HPA desired/current replicas.
- Tập Pods Pending và Pod UIDs, timestamps, FailedScheduling reasons.
- Node count, Ready/NotReady, resource allocatable và reservations.
- StorageClass/PV zone khi Pods cần PVC.
- Node autoscaling implementation: CA, Karpenter hoặc provider-managed.
- Quotas/cost limits và mức độ ảnh hưởng SLO.
- Các thay đổi gần đây về image, config, pod requests, constraints, node group/NodePool.

~~~bash
kubectl config current-context
kubectl -n production get deployments,hpa,pods -o wide
kubectl -n production get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
~~~

Nếu không có quyền đọc nodes hoặc autoscaler controller logs, nhờ platform cung cấp dữ liệu; **không tự tăng RBAC của ứng dụng**.

### 21.2. Xác định autoscaler đang thiếu capacity hay không thể schedule

- Nếu Pod có **FailedScheduling Insufficient cpu/memory**: xem CA groups/Karpenter pools phù hợp, limits/quota và node startup.
- Nếu **untolerated taints**: xem node labels/taints templates và Pod tolerations, không bỏ security boundary.
- Nếu **PV nodeAffinity conflict**: xem storage topology, không ép đổi zones.
- Nếu **pod affinity/anti-affinity**: kiểm tra hard requirements có thực tế với số nodes/zones đang được phép tạo không.
- Nếu **Pod chưa tạo được vì ResourceQuota**: autoscaler không thể phát hiện một Pod không tồn tại như một Pod Unschedulable; giải quyết quota theo governance.
- Nếu **Pod đã Scheduled nhưng CrashLoopBackOff**: chuyển sang app/runtime troubleshooting.

### 21.3. Escalation tới platform/cloud

Cung cấp cho platform:

~~~text
Environment: staging / production
Affected workload: namespace + Deployment + HPA
First affected time: exact timestamp
Observed scheduler Event: reason + message
Pending Pods count and representative UID
Node group / NodePool candidate:
Current min/max / limits:
PV/zone constraints (if any):
Cloud quota/capacity evidence (if available):
User impact: error rate / latency / unavailable replicas
Changes already performed:
Expected safe next action:
~~~

Không gửi cloud credentials, token hoặc private subnet details ra kênh không được bảo vệ.

### 21.4. Trước mọi thay đổi capacity

Hãy trả lời:

1. Có node shape **thực sự thỏa Pod requirements** không?
2. Node mới tạo có vào đúng zone/subnet và có CNI/CSI không?
3. Thay đổi limits/min/max có làm vượt quota/budget không?
4. Nó có tạo ra security isolation khác mong muốn không?
5. Có cần duy trì warm capacity thay vì chỉ tăng max?
6. Có đủ availability trong khi node được boot và app khởi động không?
7. Nếu không thêm được node, có phương án giảm tải/rate limit/queue hoặc rollback release ứng dụng an toàn không?
8. Ai là owner và ai duyệt thay đổi node pool/NodePool?

**Tăng giới hạn capacity không phải câu trả lời mặc định** cho một Pod unschedulable do selector sai. Nếu cần can thiệp hạ tầng, áp dụng qua source of truth và kiểm chứng.

### 21.5. Sau khi xử lý

Xác minh:

- Pending Pods được scheduler đặt đúng nodes.
- Node mới Ready và không có startup taints còn sót.
- CNI/CSI DaemonSets healthy.
- Containers Running và readiness đạt.
- Service/EndpointSlices phản ánh Pods Ready.
- HPA desired/current replicas dần hội tụ.
- App latency/error rate phục hồi.
- Quotas/cost không vượt phạm vi dự kiến.
- Scale-down sau đó không phá availability.
- Runbook ghi lại nguyên nhân, metrics và rollback plan.

**Thành công là ứng dụng phục hồi theo SLO**, không phải chỉ có thêm Node object.

## 22. Checklist triển khai node autoscaling an toàn

### Nền tảng và quyền sở hữu

- [ ] Đã xác định provider, Kubernetes version, node provisioning mode và owner?
- [ ] CA/Karpenter/provider-managed là công cụ thật đang điều khiển nodes này?
- [ ] Không có controllers trùng ownership capacity target?
- [ ] Có nguồn desired state cho node groups/NodePool/NodeClass?
- [ ] Karpenter CRDs/API versions/conformance được kiểm tra nếu sử dụng?
- [ ] Cloud IAM và Kubernetes RBAC có quyền tối thiểu, không chứa static keys?
- [ ] Subnets, security groups, AMI/image, labels/taints và identity đúng security baseline?
- [ ] Quotas, max nodes/limits và budget/cost alerts được thiết lập?
- [ ] Có quy trình đổi instance type/capacity type và rollback?

### Scheduler và capacity

- [ ] CPU/memory requests của Pods được đo bằng workload load test thực tế?
- [ ] LimitRange/ResourceQuota chặn requests vô lý?
- [ ] DaemonSet overhead, kubeReserved/systemReserved và maxPods được tính?
- [ ] Architecture/OS/GPU, nodeAffinity, tolerations và topology constraints tương thích pools?
- [ ] PV nodeAffinity và StorageClass topology phù hợp những zones được provision?
- [ ] CNI IPAM/subnet capacity và CSI attach slots có đủ?
- [ ] HPA maxReplicas và node limits được phối hợp thay vì cài độc lập?
- [ ] Có headroom cho traffic spike và startup latency quan trọng?
- [ ] Scale-from-zero được kiểm thử đúng provider/template metadata nếu cần?
- [ ] Workload image có thể chạy trên mọi architecture mà pool cho phép?

### Scale-down và disruption

- [ ] PDB đáp ứng SLO nhưng không chặn mọi evictions một cách vô ý?
- [ ] App xử lý SIGTERM/graceful shutdown, connection draining và readiness?
- [ ] NodePool disruption budget / CA scale-down policy được đánh giá?
- [ ] Có kế hoạch Spot/preemptible interruption và on-demand fallback?
- [ ] PVC RWO/RWOP, local PV và single-writer workloads có runbook fencing?
- [ ] Không ngộ nhận Karpenter consolidation đảm bảo không có downtime?
- [ ] Tối ưu consolidation không tạo churn theo giờ cao điểm?
- [ ] Có thể phục hồi node khi provider mất capacity hoặc AZ outage?
- [ ] Có PDB/replication và topology spread để chịu lỗi node/zone thích hợp?
- [ ] Không dùng force delete node/pod/finalizer để ép scale-down?

### Quan sát và bảo trì

- [ ] Có metrics unschedulable Pods, scheduling latency và node Ready latency?
- [ ] Có CA/Karpenter/provider logs/events đủ để giải thích quyết định?
- [ ] Có monitoring cloud quotas/IPs/attach limits/node startup errors?
- [ ] Có cảnh báo HPA desired tăng nhưng Pods Ready không tăng?
- [ ] Có metrics app SLO, latency, 5xx và saturation?
- [ ] Có cost allocation theo pool/namespace/instance type/capacity type?
- [ ] Có quy trình bảo trì AMI/image, drift, expiration và node refresh?
- [ ] Có kiểm thử rollback khi một thay đổi NodePool khiến Pods Unschedulable?
- [ ] Có owner trực incident và escalation path tới storage/network/cloud?
- [ ] Có lab/staging được cấp phép để kiểm thử, không fault-inject trên production?

## 23. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “HPA tăng Pod thì worker node cũng tự tăng” | HPA đổi replicas; node automation là một controller/lớp khác |
| “CPU usage 90% luôn làm node autoscaler scale-up” | Thường dựa vào Pods không schedule được theo requests/constraints |
| “Có Pod Pending nghĩa chắc chắn phải thêm node” | Có thể thiếu image, PVC, label/taint, quota hoặc app config |
| “CPU limit quyết định Pod vừa node không” | Scheduler chủ yếu dùng resource requests và constraints |
| “kubectl top CPU thấp chứng minh scheduler sai” | Requests/allocatable khác runtime usage |
| “Thêm node nào cũng giải quyết được Insufficient cpu” | Node mới phải thỏa requests, taints, arch, topology |
| “CA tự tạo bất kỳ instance type” | CA thường scale node groups/templates đã được cấu hình |
| “CA scale group từ 0 luôn hoạt động” | Phụ thuộc provider và template metadata |
| “Karpenter tự tạo capacity ngoài policy” | Bị giới hạn NodePool/NodeClass/quotas/offerings |
| “EC2NodeClass dùng được cho AKS/GKE” | AWS provider-specific, không portable |
| “NodePool weight là tỷ lệ traffic 90/10” | Là input chọn pool theo policy, không phải HTTP routing |
| “NodeClaim nên tạo thủ công cho mỗi Pod Pending” | Controller thường quản lý lifecycle NodeClaims |
| “Mọi Karpenter version có cùng API fields” | Cần kiểm tra CRDs/version/schema |
| “Pod có thể scale dù kiến trúc ARM không được pool hỗ trợ” | Node arch phải tương thích selector và image |
| “WaitForFirstConsumer tự chuyển PV zonal khi Pod đổi zone” | Nó giúp chọn topology ban đầu, không migrate dữ liệu |
| “Node mới Ready là ứng dụng đã Ready” | Còn CNI, CSI, image pull, app startup/readiness |
| “Spot node luôn rẻ và sẵn có” | Capacity biến động và interruption có thể xảy ra |
| “Disruption budget chặn mọi node failure” | Chủ yếu điều tiết các disruption cụ thể, không ngăn crash |
| “PDB là ngân sách xóa node của Karpenter” | PDB ở cấp Pod, NodePool budget ở cấp controller/node |
| “PDB minAvailable=2 với 2 replicas không ảnh hưởng scale-down” | Có thể ngăn voluntary evictions |
| “RWO volume dễ chuyển zone chỉ bằng reschedule” | Phụ thuộc backend attach và PV nodeAffinity |
| “Cluster Autoscaler và Karpenter không bao giờ cùng cluster” | Có thể cùng tồn tại khi capacity ownership được tách rõ |
| “Càng nhiều controllers autoscaler càng nhanh” | Trùng ownership có thể gây xung đột/churn |
| “MinSize=0 đồng nghĩa không có chi phí khác” | LB, volumes, network và system resources vẫn có thể tính phí |
| “HPA maxReplicas không cần phối hợp node limit” | HPA có thể yêu cầu nhiều Pods hơn capacity node được phép |
| “Tăng replicas trên shared production là lab vô hại” | Có thể kích hoạt cloud spend hoặc ảnh hưởng workloads khác |
| “Xóa Node object chắc chắn dừng VM” | Provider node lifecycle có thể độc lập; dữ liệu có thể bị ảnh hưởng |
| “Pod FailedMount cần tạo thêm node” | Có thể do CSI/volume topology; thêm node không chữa root cause |
| “Node thay thường xuyên luôn là lỗi Karpenter” | Có thể do drift/expiration/Spot/consolidation policy |
| “Autoscaler tối ưu chi phí là chỉ cần nhìn CPU” | Cần requests, binpacking, SLO, interruptions, storage/network cost |
| “Quota cloud cao là đã đủ” | Còn IAM, subnets, offerings, NodeClass, bootstrap, CNI/CSI |
| “Node mới chờ Ready vài phút nghĩa scale-up decision không được thực hiện” | Quyết định có thể thành công nhưng bootstrap/network lỗi |
| “Consolidation xóa node là zero-downtime mặc định” | Ứng dụng phải có graceful termination, PDB, replicas, data safety |
| “Tự động mở rộng node tạo HA cho một Pod stateful” | Cần replication/fencing/backup và phù hợp failure domains |

## 24. Câu hỏi tự kiểm tra

1. HPA, VPA và node autoscaling thay đổi ba loại trạng thái nào khác nhau?
2. Vì sao một HPA có desiredReplicas=10 nhưng chỉ 6 Pods Running không tự chứng minh HPA sai?
3. Scheduler dùng CPU **requests** hay CPU **usage** để quyết định Pod có vừa node?
4. Node Capacity và Allocatable khác nhau như thế nào?
5. Vì sao DaemonSets làm capacity thực của node mới thấp hơn raw CPU/memory?
6. Nêu ít nhất năm nguyên nhân Pod Pending mà việc thêm node có thể không sửa được.
7. Cluster Autoscaler điều chỉnh capacity qua đơn vị nào?
8. CA lựa chọn node group như thế nào khi Pod cần architecture/zone cụ thể?
9. Scale-from-zero cần thông tin node template nào để mô phỏng scheduling?
10. Karpenter **NodePool**, **NodeClass**, **NodeClaim** có vai trò gì?
11. Vì sao **EC2NodeClass** không phải tài nguyên phù hợp cho mọi cloud?
12. Karpenter có thể provision một NodeClaim nhưng Node chưa Ready vì những lý do nào?
13. Vì sao NodePool weight không phải phân phối HTTP requests giữa hai Services?
14. So sánh cách chọn instance shapes của CA node groups và Karpenter NodePools.
15. **NodePool limits** và node group **maxSize** bảo vệ điều gì, và chúng chưa bảo vệ được chi phí nào?
16. Nếu Pod yêu cầu **arm64** nhưng NodePool chỉ cho **amd64**, autoscaler có nên tạo node không?
17. Nếu PVC chỉ dùng được ở **zone-a**, tạo node ở zone-b sẽ có vấn đề gì?
18. Sự khác nhau giữa **consolidation**, **drift** và **expiration** trong Karpenter?
19. Karpenter disruption budget, PDB và Deployment maxUnavailable khác nhau về phạm vi?
20. Một PDB minAvailable=2 với đúng hai Ready Pods có thể làm scale-down thế nào?
21. Tại sao không nên force detach một RWO volume chỉ để gỡ node nhanh?
22. Vì sao Spot/preemptible capacity cần fallback và grace handling?
23. Khi Node mới Ready nhưng Pod vẫn ContainerCreating, nên kiểm tra những gì?
24. HPA desired replicas tăng nhưng Node CPU top còn thấp; có thể diễn giải thế nào?
25. Nếu subnet hết IP, tăng NodePool CPU limit có ích không?
26. Vì sao maxPods/IPAM/CNI có thể giới hạn số Pods trước khi hết CPU?
27. Một Pod memory requests 1.5Gi trên Node còn 1Gi allocatable memory được schedule không, dù actual usage thấp?
28. Nếu CA và Karpenter cùng xuất hiện trong cluster, cần xác minh ownership capacity nào?
29. Vì sao node autoscaling không thay thế ứng dụng readiness/Service EndpointSlice?
30. Node startup latency và Java warm-up latency ảnh hưởng SLO như thế nào?
31. Trong lab, vì sao **4 Pods nhỏ cùng chạy trên node cũ** vẫn là kết quả hợp lệ?
32. Vì sao không được tạo một Deployment 1.000 replicas để “thử autoscaler” trên môi trường dùng chung?
33. Kubernetes ResourceQuota và cloud quota khác nhau ở tầng nào?
34. Nếu scale-down không xảy ra sau traffic spike, liệt kê năm nguyên nhân ngoài CPU usage.
35. Khi Karpenter báo NodeClass chưa Ready, cần kiểm tra những cấu hình provider nào?
36. Vì sao không copy một Karpenter NodePool schema từ cluster khác khi CRDs khác phiên bản?
37. Mô tả cách đo thời gian từ FailedScheduling đến Node Ready rồi Pod Ready.
38. Với ứng dụng có một PVC RWO và yêu cầu HA across zones, node autoscaling một mình giải quyết được gì và chưa được gì?
39. Việc tăng requests sai lệch có thể làm tăng cloud cost thế nào?
40. Vì sao giảm requests quá thấp có thể gây runtime OOM/throttling dù autoscaler không tạo node?
41. Khi nào nên giữ minimum warm capacity thay vì đợi scale-from-zero?
42. Khi xảy ra Pod Pending trong production, những dữ kiện nào cần gửi platform team để xử lý nhanh và an toàn?
43. Vì sao không nên tự xóa Nodes hoặc VolumeAttachment finalizers để thử scale-down?
44. Một node autoscaler hoạt động tốt cần tối ưu những chỉ tiêu nào ngoài số lượng nodes?
45. Trước khi lựa chọn CA, Karpenter hay provider-managed automation, cần xác minh những đặc điểm nào của hạ tầng?

**Ghi nhớ:** **Node autoscaling bổ sung năng lực cho Kubernetes khi các Pods không được schedule vì yêu cầu tài nguyên hoặc constraints hợp lệ; nó không phải HPA và không phản ứng đơn thuần theo CPU usage.** **Cluster Autoscaler** thường thay đổi kích thước các **node groups** đã cấu hình, còn **Karpenter** có thể chọn và provision nodes linh hoạt qua **NodePool, NodeClass theo provider và NodeClaim**. Không có giải pháp nào tự vượt **requests/allocatable, taints, affinity, PV topology, subnet IPs, CSI, quota, IAM, disruption hay ứng dụng readiness**. Lựa chọn công cụ theo **nền tảng thật**, quan sát chuỗi **Pod Pending → capacity provision → Node Ready → Pod Ready**, kiểm soát **chi phí và gián đoạn**, và chỉ thử nghiệm thay đổi node capacity khi được phê duyệt trên môi trường an toàn.
