# ACK có Pod Pending, CrashLoopBackOff hoặc lỗi kéo image

> **Chương:** Khắc phục sự cố  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Ngữ cảnh:** Vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud Container Service for Kubernetes (ACK), kết hợp VPC, ECS node pools, ALB, ApsaraDB RDS, OSS, Container Registry (ACR), RAM/KMS và hệ thống quan sát SLS/ARMS. Bài tập trung phân tích và xử lý ba nhóm lỗi khởi chạy Pod thường gặp mà không làm gián đoạn production ngoài ý muốn.
>
> **Quy tắc an toàn:** Ưu tiên kiểm tra đọc-only, ghi lại bằng chứng trước khi sửa. Những lệnh thay đổi Deployment, Node, Secret, registry hoặc quota trong tài liệu chỉ dành cho môi trường lab được cấp quyền hoặc quy trình thay đổi chính thức.

## 1. Mục tiêu và phạm vi

Trong ACK, một Deployment có thể báo ba replicas mong muốn nhưng Pod không đạt **Ready** vì những lý do rất khác nhau:

- Pod **Pending**: scheduler chưa chọn được node, hoặc Pod đã được gán node nhưng còn chờ tạo sandbox, mount volume hoặc tài nguyên khác.
- **CrashLoopBackOff**: tiến trình container đã chạy nhưng thoát nhiều lần; kubelet áp thời gian chờ tăng dần trước khi thử lại.
- **ErrImagePull / ImagePullBackOff**: node không tải được image cần chạy, có thể vì sai repository/tag/digest, credential, DNS, đường mạng hoặc registry bị từ chối.

Ba nhãn này xuất hiện trong cột **STATUS của kubectl get pods** nhưng không nhất thiết là ba giá trị **Pod phase** trong Kubernetes API. Ví dụ ImagePullBackOff thường là lý do container đang Waiting trong một Pod có phase Pending; CrashLoopBackOff thường hiển thị khi container đang được khởi động lại.

Kết quả cần đạt:

1. Có quy trình phân loại lỗi dựa trên trạng thái, Events và logs.
2. Giải thích scheduler sử dụng **resource requests**, labels, taints, affinity, topology và storage.
3. Chẩn đoán vòng restart từ exit code, Last State, previous logs và probes.
4. Tìm đúng nguyên nhân kéo image từ ACR, kể cả khác biệt edition, account, region và credential helper.
5. Phân biệt lỗi infrastructure, lỗi image, lỗi cấu hình và lỗi ứng dụng Spring Boot.
6. Khắc phục tối thiểu, tránh xóa Pod/Node hoặc mở quyền rộng khi chưa rõ lỗi.
7. Xác nhận sửa thành công bằng rollout, business SLI và bằng chứng.
8. Thực hành ba tình huống trên cluster lab và viết báo cáo incident.

## 2. Bối cảnh ứng dụng minh họa

Một dịch vụ checkout-api Java/Spring Boot chạy trên ACK Managed Cluster:

~~~mermaid
flowchart LR
    USER["Client / Mobile"] --> DNS["DNS"]
    DNS --> ALB["Alibaba Cloud ALB"]
    ALB --> SVC["Kubernetes Service"]
    SVC --> DEP["Deployment checkout-api"]
    DEP --> POD1["Pod trên ECS node A"]
    DEP --> POD2["Pod trên ECS node B"]
    POD1 --> RDS[("RDS orders")]
    POD2 --> RDS
    POD1 --> OSS[("OSS invoices")]
    POD2 --> OSS
    ACR["Container Registry ACR"] -. "Pull image" .-> POD1
    ACR -. "Pull image" .-> POD2
    RAM["RAM / credentials"] -. "Pull / service identity" .-> POD1
    VPC["VPC / Terway / vSwitch"] -. "Pod IP, network" .-> POD2
~~~

Khi Pod không lên, nguồn lỗi có thể ở nhiều lớp:

- **Kubernetes control:** scheduler, Admission Webhook, ResourceQuota, LimitRange, owner ReplicaSet.
- **ACK node layer:** ECS instance, kubelet, container runtime, image cache, taints, allocatable resource.
- **ACK network:** Terway/Flannel tùy cluster, Pod IP, ENI, vSwitch, VPC routes, NAT.
- **Storage:** PVC, CSI, cloud disk/NAS/OSS volume.
- **Registry:** ACR Personal/Enterprise, image manifest, digest và credential.
- **Application:** JAR, JVM memory, Spring profiles, DB credentials, liveness probe, migration script.
- **External dependency:** RDS, OSS, KMS, DNS, ACR endpoint, external API.

Không nên suy diễn “ACK lỗi” chỉ từ việc Pod không Ready. Mỗi tầng cần một loại bằng chứng.

## 3. Quy tắc xử lý incident trước khi chạy lệnh

### 3.1. Khoanh vùng ảnh hưởng

Trước hết xác định:

- Chỉ một Pod, một Deployment hay toàn cluster bị lỗi?
- Lỗi xuất hiện sau image release, node upgrade, policy change hay autoscaling?
- Số Pods Ready còn lại có đủ phục vụ traffic không?
- Business checkout success, 5xx, p95 latency và queue backlog có bị ảnh hưởng?
- Tác động xảy ra ở một AZ, node pool, namespace hay nhiều account/regions?
- Sự cố có liên quan thông tin bí mật, xóa dữ liệu hoặc quyền truy cập không?

Nếu mất hoàn toàn chức năng đặt hàng, ưu tiên khôi phục service và điều phối incident; không tự làm các thử nghiệm kéo dài ngoài change window.

### 3.2. Bảo vệ bằng chứng

Ghi lại ở nơi được cấp quyền:

- Thời gian UTC, cluster context và namespace.
- Deployment/ReplicaSet/Pod UID, Node, image digest/tag.
- Pod phase, container Waiting/Terminated reason, restart count.
- Events với timestamps, message và số lần lặp.
- Logs hiện tại và **--previous** (nếu container từng chạy).
- Bản thay đổi GitOps/Helm/Deployment gần nhất.
- RAM/ACR/network/storage configuration liên quan, đã che thông tin nhạy cảm.
- Business SLI, alert timeline và quyết định rollback.

**Không copy toàn bộ Kubernetes Secret, Docker config JSON, AccessKey, JWT, dữ liệu khách hàng hoặc environment chứa mật khẩu** vào chat, ticket hoặc báo cáo công khai. Logs có thể chứa PII: chỉ lưu phần cần thiết và redact.

### 3.3. Kiểm tra đúng cluster trước mọi thao tác

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
kubectl get nodes -o wide
~~~

Những lệnh trên chủ yếu đọc-only; một số tài khoản không có quyền xem nodes hoặc namespaces toàn cluster. Thiếu quyền RBAC không có nghĩa cluster đang hỏng.

Trước các thao tác sửa sau này, luôn xác nhận context, namespace, resource name và quyền đã được cấp. **Không chạy kubectl delete, force delete, cordon/drain hoặc thay cluster-wide permissions như phản xạ đầu tiên.**

## 4. Triage nhanh: trạng thái nào, hỏi câu gì?

~~~mermaid
flowchart TD
    A["Pod không Ready"] --> B["kubectl get pods / describe pod"]
    B --> C{"Lý do container hoặc Pod?"}
    C -- "FailedScheduling / Pending" --> P["Node, requests, affinity, taints, PVC, quota"]
    C -- "ErrImagePull / ImagePullBackOff" --> I["Image ref, auth, registry, DNS/TLS/network"]
    C -- "CrashLoopBackOff" --> X["--previous logs, exit code, OOM, config, probes"]
    C -- "ContainerCreating" --> V["Volume, sandbox, CNI, runtime"]
    C -- "Running nhưng 0/1 Ready" --> H["Readiness probe, service dependency"]
    P --> Z["Sửa nguyên nhân + xác nhận Pod Ready"]
    I --> Z
    X --> Z
    V --> Z
    H --> Z
    Z --> S["Rollout + business smoke test + SLI"]
~~~

| STATUS kubectl | Điều thường diễn ra | Kiểm tra đầu tiên |
|---|---|---|
| Pending | Chưa schedule hoặc còn chờ bước khởi tạo | Events: FailedScheduling, PVC, quota |
| ContainerCreating | Node tạo sandbox, mount volume, thiết lập network | describe Events, CSI/CNI |
| Init:Error / Init:CrashLoopBackOff | Init container không hoàn tất | Logs init container |
| ErrImagePull | Lần tải image thất bại | Events, image và registry |
| ImagePullBackOff | Kubelet chờ trước khi thử tải lại | Error nguyên thủy trong Events |
| CrashLoopBackOff | Container chạy rồi thoát lặp lại | Last State, Exit Code, --previous logs |
| CreateContainerConfigError | Thiếu Secret/ConfigMap key hoặc cấu hình | describe Events, refs trong spec |
| OOMKilled | Container bị kill do giới hạn bộ nhớ | Last State, limit và memory metrics |
| Running 0/1 Ready | Container chạy nhưng readiness chưa thành công | Readiness probe, app logs |
| Completed | Tiến trình hoàn tất với exit 0 | Job hợp lệ hay Deployment chạy sai command |
| Evicted | Pod bị đẩy khỏi node, thường do resource pressure | Pod reason, Node Conditions |
| Terminating lâu | Graceful shutdown, finalizer, volume/unmount | describe, owner, Node status |

**Đừng đánh đồng reason với phase.** Có thể gặp Pod phase Pending nhưng cột STATUS là ImagePullBackOff; việc chọn đúng nhánh chẩn đoán dựa trên **Conditions, Events và containerStatuses**.

## 5. Bộ lệnh đọc-only đầu tiên

Ví dụ namespace **checkout** và Deployment **checkout-api**:

~~~bash
kubectl -n checkout get deployment checkout-api
kubectl -n checkout get pods -o wide
kubectl -n checkout get replicasets
kubectl -n checkout get events --sort-by=.metadata.creationTimestamp
~~~

Sau khi xác định Pod bị lỗi:

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl -n checkout get pod <pod-name> -o yaml
kubectl -n checkout logs <pod-name> -c checkout-api --tail=200 --timestamps
kubectl -n checkout logs <pod-name> -c checkout-api --previous --tail=200 --timestamps
~~~

**Placeholder** trong dấu ngoặc nhọn phải thay bằng Pod thực. Lệnh logs chỉ có nội dung khi container đã từng khởi chạy và runtime còn giữ log. Nếu image chưa kéo được thì không có app logs; hãy đọc Events thay vì lặp lệnh logs.

### 5.1. Những trường quan trọng trong describe

- **Node:** Pod đã được scheduler gán node chưa?
- **Conditions:** PodScheduled, Initialized, ContainersReady, Ready.
- **Containers > State:** Running, Waiting hoặc Terminated; Waiting reason.
- **Last State:** trạng thái lần chạy trước và exit code.
- **Restart Count:** đã khởi động lại bao nhiêu lần.
- **Image/Image ID:** tên tag/digest, image thực tế sau pull.
- **Mounts/Volumes:** Secret, ConfigMap, PVC.
- **Requests/Limits:** CPU, memory, ephemeral-storage.
- **Events:** FailedScheduling, FailedMount, Pulling, Failed, BackOff, Unhealthy.

### 5.2. Kiểm tra log nhiều containers

Với Pod gồm sidecar hoặc init container, phải chọn đúng tên:

~~~bash
kubectl -n checkout get pod <pod-name> \
  -o jsonpath='{.spec.containers[*].name}'

kubectl -n checkout get pod <pod-name> \
  -o jsonpath='{.spec.initContainers[*].name}'
~~~

Nếu lỗi ở init container, log của checkout-api có thể hoàn toàn trống; hãy xem logs của init container có tên được khai báo.

### 5.3. Khi Events không còn

Kubernetes Events có thời hạn lưu và không phải nguồn audit vĩnh viễn. Nếu Pod đã biến mất hoặc Events hết hạn:

- Xem logs/metrics tập trung trong SLS, ARMS hoặc hệ thống observability đã cấu hình.
- Xem lịch sử ReplicaSet/Deployment và GitOps rollout.
- Xem node diagnostics hoặc ACK event center theo quyền được cấp.
- Bật lưu trữ logs/events phù hợp cho lần sau.

Không tự suy nguyên nhân nếu chỉ còn “Pod restart count tăng” mà không có logs hoặc event gốc.

## 6. Pending: scheduler chưa gán node

### 6.1. Đọc FailedScheduling thay vì tăng replicas

Ví dụ Event:

~~~text
Warning FailedScheduling
0/3 nodes are available:
2 Insufficient cpu, 1 node(s) had untolerated taint.
~~~

Ý nghĩa: scheduler không tìm được **bất kỳ node đơn lẻ nào** thỏa điều kiện của Pod. Thêm replicas hoặc xóa Pod không giải quyết nguyên nhân.

Bước xác minh:

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl -n checkout get deploy checkout-api -o yaml
~~~

Xem Events, Requested CPU/memory, nodeSelector, nodeAffinity, podAffinity/antiAffinity, taints/tolerations, topology spread và Node Conditions.

### 6.2. Requests và Limits khác nhau

Kubernetes scheduler đánh giá **resource requests**, không chỉ CPU/memory thực đang dùng.

Một node có allocatable CPU 4 cores, hiện tổng requests là 3,8 cores. Một Pod mới request 0,5 core không thể schedule lên node đó, dù CPU sử dụng thực chỉ 20%.

\[
\mathrm{Available\ request\ headroom} =
\mathrm{NodeAllocatable} - \mathrm{Sum(AllocatedRequests)}
\]

Với ví dụ:

\[
4 - 3{,}8 = 0{,}2\text{ cores} < 0{,}5
\]

Không thể coi 80% CPU utilization còn trống là 80% scheduling capacity trống.

Các hướng giải quyết cần đo lường:

- Right-size CPU/memory requests theo p95/p99 usage, tránh giảm bừa.
- Tối ưu workload hoặc dọn resource không còn dùng có approval.
- Scale-out node pool hoặc điều chỉnh instance type/quota.
- Phân phối workloads qua nhiều AZ/nodes.
- Kiểm tra ResourceQuota/LimitRange có làm Pod bị reject khi tạo.

**Không đặt requests bằng 0 tùy tiện** để ép Pod schedule: có thể làm node quá tải, eviction/OOM hoặc gây nhiễu nguồn lỗi.

## 7. Pending: node labels, taints và affinity

### 7.1. Node selector không khớp

Ví dụ Deployment yêu cầu:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: high-memory
~~~

Nếu không có node nào mang label **workload-tier=high-memory**, Pod sẽ Pending với message kiểu **didn't match Pod's node affinity/selector**.

Kiểm tra:

~~~bash
kubectl get nodes --show-labels
kubectl -n checkout get deploy checkout-api -o yaml
~~~

Chọn phương án sửa: gán label đúng cho node pool đã thiết kế, hoặc sửa selector nếu nó sai. **Không gán label lên node bất kỳ** chỉ để dập lỗi nếu node thiếu CPU, storage, architecture hoặc security isolation cần thiết.

### 7.2. Taints và tolerations

Node có taint:

~~~text
dedicated=payments:NoSchedule
~~~

Pod không có toleration tương ứng sẽ không schedule. Lệnh đọc:

~~~bash
kubectl describe node <node-name>
kubectl -n checkout describe pod <pod-name>
~~~

Toleration chỉ cho phép Pod vào node bị taint; **không bảo đảm Pod sẽ được chọn node đó**. Đừng thêm toleration cho taint control-plane hoặc node maintenance khi workload không được phép chạy ở đó.

### 7.3. Pod anti-affinity và topology spread

Một workload có hard anti-affinity không cho hai replicas cùng node, nhưng cluster chỉ có một eligible node. Replica thứ hai sẽ Pending.

Một ví dụ topology spread:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout-api
~~~

Nếu chỉ một AZ đủ điều kiện hoặc quota IP thiếu ở AZ thứ hai, hard constraints có thể khiến replicas Pending. Kiểm tra node labels, taints, available zones và nhu cầu HA trước khi chuyển sang **ScheduleAnyway**.

**Trade-off:** nới constraint giúp Pod lên nhanh nhưng có thể đưa toàn bộ replicas về cùng failure domain, làm mất mục tiêu HA. Cần cân bằng RTO/SLO và topology.

## 8. Pending: Node NotReady, cordon và capacity autoscaling

### 8.1. Node conditions

Các Node Conditions quan trọng:

- **Ready=False/Unknown:** kubelet hoặc node không sẵn sàng.
- **MemoryPressure:** node thiếu bộ nhớ.
- **DiskPressure:** disk/container runtime/ephemeral-storage bị áp lực.
- **PIDPressure:** thiếu process identifiers.
- **NetworkUnavailable** tùy plugin/cluster.

~~~bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get nodes -L topology.kubernetes.io/zone
~~~

Nếu nhiều nodes cùng NotReady, cần điều tra ACK node pool/ECS/network/runtime, không xóa Pods hàng loạt.

### 8.2. Unschedulable node

Node bị **cordon** có trường spec.unschedulable. Scheduler không thêm Pod thường mới vào node đó, dù node có nhiều tài nguyên.

Nguyên nhân hợp lệ có thể là bảo trì/upgrade. Chỉ **uncordon** sau khi xác nhận không còn change window hay lỗi underlying. Không đảo thao tác của đội platform đang drain node.

### 8.3. Cluster Autoscaler không tăng node như kỳ vọng

Kiểm tra:

- Node pool có bật autoscaling và thỏa selector/toleration của Pod không?
- Min/max node count và quota ECS/vCPU/ENI còn đủ không?
- AZ đang chọn có instance type/capacity hay không?
- vSwitch còn địa chỉ IP cho node/Pod hay không?
- Pod request quá lớn so với instance types autoscaler được dùng?
- Có hard affinity và PV zone affinity không thể thay đổi?
- Autoscaler logs/events đã có chứng cứ chưa?

Không kết luận “autoscaler hỏng” chỉ vì Pod Pending: rất có thể Pod **không thể chạy trên bất cứ loại node nào** do selector, PVC topology hoặc quota.

## 9. Pending: PVC, disk, NAS, OSS volumes và CSI

Một Pod có thể chưa chạy vì persistent storage không được bind/attach/mount.

Các thông báo điển hình:

~~~text
pod has unbound immediate PersistentVolumeClaims
FailedMount
FailedAttachVolume
MountVolume.SetUp failed
volume node affinity conflict
~~~

Các kiểm tra đọc-only:

~~~bash
kubectl -n checkout get pvc
kubectl -n checkout describe pvc <pvc-name>
kubectl get pv
kubectl -n checkout describe pod <pod-name>
kubectl -n kube-system get pods
~~~

Xem:

- PVC có status **Bound** hay Pending?
- StorageClass có tồn tại, hỗ trợ provisioning ở zone cần thiết không?
- Cloud disk ở AZ nào, Pod có bị schedule sang AZ khác?
- Còn quota/capacity cloud disks, ENI và permissions CSI không?
- NAS endpoint, mount target, security group và mạng có đúng?
- Nếu dùng OSS CSI/OSSFS, credentials, bucket path và plugin version có tương thích?

**Không xóa PVC/PV để “thử lại” trên workload có dữ liệu thật.** Chính sách reclaim có thể gây mất dữ liệu. Với lỗi Cloud Disk AZ mismatch, ưu tiên sửa placement hoặc phương án di chuyển volume có backup.

ACK có tài liệu chuyên biệt về disk, NAS, OSS volumes và CSI: [ACK storage troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/storage-troubleshooting-1).

## 10. Pending: network sandbox và Terway/vSwitch IP

Trên ACK sử dụng **Terway**, Pod networking có thể cần ENI/IP từ vSwitch của cluster. Khi thiếu IP hoặc ENI quota, một Pod đã được schedule có thể vẫn kẹt ở **ContainerCreating**, với Event **FailedCreatePodSandBox** hoặc lỗi IP allocation.

Các dấu hiệu:

- **vSwitch have insufficient IP**.
- Không cấp được Pod IP.
- CNI plugin không phản hồi.
- ENI quota của ECS/node pool đạt giới hạn.
- Tạo sandbox thất bại do network attachment.

Điều tra:

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl get nodes -o wide
kubectl -n kube-system get pods
kubectl -n kube-system get daemonsets
~~~

Đối chiếu node/Pod IP và vSwitch CIDR trong ACK/ECS/VPC console. Nếu CNI daemonset bị lỗi, phải theo runbook của plugin đang cài; không tùy ý uninstall CNI trên production.

Các hướng khắc phục có thể gồm mở rộng vSwitch CIDR bằng **thêm vSwitch Pod phù hợp**, chọn node pool/AZ có IP còn trống, điều chỉnh cấu hình Terway theo sản phẩm hoặc tăng quota khi được duyệt.

Lưu ý: **không thể đơn giản sửa CIDR của một vSwitch hiện hữu tùy ý**; giải pháp phụ thuộc cấu trúc VPC và khả năng ACK. [Tài liệu ACK component troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/component-troubleshooting).

## 11. Pending: quota, admission và workload controller

Khi Deployment mong muốn 5 Pods nhưng không tạo đủ Pod objects, có thể lỗi ở **admission** chứ không phải scheduler:

- Namespace ResourceQuota hết Pod count, CPU requests, memory limits hoặc PVC count.
- LimitRange áp defaults quá cao hoặc reject spec.
- Admission webhook timeout/deny.
- PodSecurity admission/policy từ chối cấu hình đặc quyền.
- Không đủ quyền service account hoặc thiếu ServiceAccount lúc tạo.
- ReplicaSet có sự kiện FailedCreate, nhưng Pod chưa từng tồn tại.

Kiểm tra:

~~~bash
kubectl -n checkout describe deployment checkout-api
kubectl -n checkout get replicasets
kubectl -n checkout describe rs <replicaset-name>
kubectl -n checkout get resourcequota
kubectl -n checkout get limitrange
kubectl -n checkout get events --sort-by=.metadata.creationTimestamp
~~~

**Phân biệt:** có Pod object với PodScheduled=False → chủ yếu scheduling. Không có Pod object và ReplicaSet báo Forbidden/FailedCreate → admission/quota/RBAC. Không dùng lệnh delete Pod để sửa admission policy.

## 12. CrashLoopBackOff: hiểu vòng khởi động lại

**CrashLoopBackOff** xuất hiện khi kubelet thử chạy lại container nhưng nó liên tục thoát; khoảng chờ tăng dần nhằm tránh restart vô hạn với tần suất cao.

~~~mermaid
flowchart TD
    A["Container start"] --> B{"Process còn chạy?"}
    B -- "Có" --> P{"Liveness/startup probe?"}
    P -- "PASS" --> OK["Running / kiểm Readiness"]
    P -- "FAIL lặp lại" --> K["Kubelet kill/restart"]
    B -- "Không, process exited" --> K
    K --> W["BackOff chờ trước restart"]
    W --> A
~~~

Không thể suy ra root cause từ chữ CrashLoopBackOff. Root cause có thể nằm trong application logs, exit code, OOM event, probe failure, config hoặc storage.

### 12.1. Bộ lệnh quan trọng nhất

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl -n checkout logs <pod-name> -c checkout-api --previous --tail=200 --timestamps
kubectl -n checkout logs <pod-name> -c checkout-api --tail=200 --timestamps
kubectl -n checkout get pod <pod-name> -o yaml
~~~

**--previous** lấy logs của instance container đã kết thúc trước đó nếu còn được runtime lưu. Trong CrashLoopBackOff, đây thường là log cần xem nhất; log hiện tại có thể trống vì container chưa chạy lại.

### 12.2. Last State và Exit Code

| Exit/Reason | Cách hiểu ban đầu | Cần kiểm thêm |
|---|---|---|
| ExitCode 0, Completed | Process kết thúc bình thường nhưng Deployment cần process chạy liên tục | Entrypoint/command sai hay thực ra là Job? |
| ExitCode 1 | Lỗi ứng dụng hoặc launcher | Stack trace, config, JAR, DB |
| ExitCode 126 | Command không thể thực thi theo convention shell | Permission, executable bits, runtime |
| ExitCode 127 | Command không tìm thấy theo convention shell | ENTRYPOINT/PATH/image content |
| ExitCode 137 | SIGKILL có thể do OOM hoặc bị kill bởi runtime/node | **Reason OOMKilled**, events, memory metrics |
| ExitCode 143 | SIGTERM; đôi khi bình thường khi rollout/drain | Graceful shutdown, probe, last event |
| Reason OOMKilled | Container vượt giới hạn bộ nhớ hoặc bị OOM theo cgroup | JVM heap, native memory, limits |
| Reason Error | Process dừng với lỗi | Logs, exit code, command, dependencies |

**ExitCode 137 tự nó không chứng minh OOM.** Phải xác nhận Reason, events, cgroup/node diagnostics; một tiến trình cũng có thể nhận SIGKILL vì nguyên nhân khác. Tương tự ExitCode 143 không tự chứng minh app hỏng.

## 13. CrashLoopBackOff với ứng dụng Java/Spring Boot

### 13.1. Không tìm thấy hoặc không chạy được JAR

Các triệu chứng:

~~~text
Error: Unable to access jarfile /app/app.jar
no main manifest attribute
UnsupportedClassVersionError
exec /entrypoint.sh: no such file or directory
Permission denied
~~~

Cần đối chiếu:

- Dockerfile **COPY** đúng executable JAR hay nhầm plain/original JAR?
- Maven/Gradle đã tạo đúng artifact?
- Build bằng Java 21 nhưng runtime đang Java 17?
- ENTRYPOINT là đường dẫn tồn tại, có permission, đúng line endings và interpreter?
- Image architecture là linux/amd64 hay arm64, có phù hợp node?
- Chạy non-root có đọc JAR/cert/config được không?
- CMD/args trong Deployment có ghi đè ENTRYPOINT sai không?

Không vội tăng memory limit cho lỗi JAR không tồn tại.

### 13.2. Thiếu configuration hoặc secret

Các ví dụ Spring Boot:

~~~text
Could not resolve placeholder 'DB_JDBC_URL'
Failed to configure a DataSource
Access denied for user
BeanCreationException
Cannot load keystore
Invalid ConfigMap property
~~~

Đường xử lý:

1. Xác định env/config source được deployment tham chiếu.
2. Kiểm tra **tên** Secret/ConfigMap và namespace (không in giá trị).
3. Kiểm tra key có tồn tại và quyền mount/read phù hợp.
4. Kiểm tra app profile, JDBC URL, DNS của RDS, Security Group và DB role.
5. Kiểm tra KMS/Secrets Manager integration và credential refresh.
6. Test từ Pod debug được cấp quyền nếu cần và theo quy trình bảo mật.

Nếu Secret bắt buộc không tồn tại, kubelet có thể trả **CreateContainerConfigError** trước khi app chạy, không nhất thiết CrashLoopBackOff.

### 13.3. Schema migration thất bại

Flyway/Liquibase hoặc application startup có thể bị lỗi khi:

- Chạy migration nhiều lần đồng thời trên nhiều Pods.
- DB account không có quyền DDL cần thiết.
- Schema đã ở version không tương thích image.
- Migration lock giữ quá lâu.
- DB transaction/index operation vượt timeout.
- Kết nối RDS thất bại giữa quá trình migrate.

Cần đọc logs, kiểm tra trạng thái migration và lịch release. **Không xóa Flyway schema history hoặc sửa DB trực tiếp để dập CrashLoop**. Đối chiếu quy trình migration được duyệt và khả năng rollback schema/data.

### 13.4. Application chỉ chạy task rồi thoát

Một image chạy lệnh Java batch một lần có thể thoát code 0 liên tục nếu dùng Deployment với restartPolicy Always. Khi mục tiêu là **tác vụ chạy một lần**, Kubernetes **Job/CronJob** phù hợp hơn Deployment.

Nếu đây là API server, phải đảm bảo process web server vẫn chạy sau startup và port phù hợp.

## 14. CrashLoopBackOff vì OOMKilled và memory tuning

### 14.1. Giới hạn container và JVM

Ứng dụng Java có:

- Java heap.
- Metaspace, code cache và JIT.
- Thread stacks.
- Direct buffers/native allocations.
- TLS/network libraries và agents.
- mmap, memory của sidecar hoặc file cache theo accounting.

Do đó chỉ đặt **-Xmx** bằng toàn bộ container memory limit dễ gây OOM vì vẫn cần native memory/headroom.

Ví dụ Pod:

~~~yaml
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
~~~

Và Java runtime options mẫu:

~~~text
-XX:MaxRAMPercentage=65.0
-XX:+ExitOnOutOfMemoryError
~~~

Các tỷ lệ là **ví dụ**, cần đo với JVM/version/traffic thực và để đủ headroom cho native memory. Không tăng limit đến mức node có thể bị MemoryPressure mà không đánh giá capacity.

### 14.2. Chẩn đoán

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl -n checkout top pod <pod-name> --containers
kubectl top nodes
~~~

**kubectl top** cần Metrics Server hoặc pipeline metrics phù hợp và container phải đủ sống để đo. Với process chết trong vài giây, top có thể không có dữ liệu; phải dùng metrics lịch sử, kubelet/container events hoặc profiling có quyền.

### 14.3. Kế hoạch sửa

- Kiểm tra có memory leak/large allocation khi startup không.
- Tối ưu cache, threads, batch size, memory profile.
- Cân nhắc giới hạn heap/percentage phù hợp.
- Right-size requests/limits theo metrics.
- Cập nhật resource requests để scheduler chọn nodes đủ RAM.
- Test load và quan sát node headroom.
- Với node-wide OOM, xử lý **node pressure**, không chỉ một Pod.

## 15. CrashLoopBackOff do liveness/startup probe sai

### 15.1. Khi liveness làm app restart

Một Spring Boot service khởi động cần 90 giây, nhưng liveness probe bắt đầu sau 10 giây, timeout quá ngắn và liên tục fail. Kubelet có thể kill container trước khi startup hoàn tất, rồi lặp lại.

Các Events:

~~~text
Warning Unhealthy Liveness probe failed
Normal Killing Container failed liveness probe, will be restarted
Warning BackOff Back-off restarting failed container
~~~

Không vội vô hiệu hóa probes vĩnh viễn. Cần:

- Dùng **startupProbe** cho giai đoạn khởi động lâu.
- Dùng **readinessProbe** để kiểm khả năng nhận traffic.
- Dùng **livenessProbe** để xác định tiến trình cần restart.
- Đặt timeoutSeconds, periodSeconds, failureThreshold có căn cứ.
- Kiểm tra endpoint, port và bind address (0.0.0.0 nếu cần truy cập nội bộ Pod).
- Kiểm tra Actuator readiness/liveness thực đã bật.

### 15.2. Cấu hình gợi ý để thử trên lab

~~~yaml
containers:
  - name: checkout-api
    image: registry.example.com/learning/checkout-api:lab
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
~~~

**Giải thích:** startupProbe cho app tối đa khoảng 150 giây (30 × 5s) để khởi động trước khi liveness/readiness được đánh giá bình thường. Đây không phải SLA hoặc con số khuyến nghị chung; hãy đo startup distribution thực tế, nhất là ứng dụng Java có classpath lớn.

Đừng làm liveness phụ thuộc trực tiếp RDS/OSS. Khi DB chậm, restart mọi Pods có thể gây **restart storm** và làm sự cố trầm trọng. Readiness có thể phản ánh phụ thuộc thiết yếu nhưng phải tránh probe quá nặng và fail-open giả tạo.

## 16. Running nhưng không Ready: đừng nhầm CrashLoopBackOff

Một Pod có status Running nhưng **READY 0/1**:

- Process còn chạy.
- Liveness có thể PASS.
- Readiness probe đang FAIL hoặc container chưa Ready.

Đây không nhất thiết là CrashLoopBackOff. Các hướng kiểm tra:

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl -n checkout get endpointslices
kubectl -n checkout get service checkout-api
kubectl -n checkout logs <pod-name> -c checkout-api --tail=100
~~~

Nếu readiness sai port/path hoặc service chỉ bind localhost, Pod có thể không Ready dù logs báo “Started checkout-api”. Kiểm tra config Spring server.port, actuator endpoint, readiness, TLS và health logic.

Cẩn thận: **ContainerPort metadata không tự mở port hoặc thay đổi server.port** của Spring Boot.

## 17. Lỗi kéo image: ErrImagePull và ImagePullBackOff

### 17.1. Phân loại đúng từ Events

Các lỗi mẫu:

~~~text
Failed to pull image "...": not found
Failed to pull image "...": manifest unknown
pull access denied
unauthorized: authentication required
denied: requested access to the resource is denied
dial tcp: lookup ... no such host
i/o timeout
x509: certificate signed by unknown authority
toomanyrequests: rate limit exceeded
no matching manifest for linux/arm64
~~~

**ErrImagePull** thường là lần pull thất bại; **ImagePullBackOff** là cơ chế đợi trước lần thử tiếp theo. Đừng chỉ xóa Pod để nó pull lại liên tục: sẽ tạo lỗi lặp và có thể tăng rate-limit/traffic.

### 17.2. Kiểm tra image reference

~~~bash
kubectl -n checkout get deployment checkout-api \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl -n checkout describe pod <pod-name>
~~~

Đối chiếu:

- Domain registry đúng edition và instance.
- Namespace/repository đúng.
- Tag đã push hay digest tồn tại.
- Dùng **@sha256** đúng manifest/index digest.
- Image có architecture phù hợp ECS nodes.
- Registry permissions và retention không xóa image đang deploy.

Ví dụ format:

~~~text
<actual-registry-domain>/learning/checkout-api:1.4.2-gabcdef123456
<actual-registry-domain>/learning/checkout-api@sha256:<real-digest>
~~~

Các placeholder trên **không phải URL thật**; lấy địa chỉ từ ACR console của chính instance.

## 18. ACR: Personal/Enterprise, địa chỉ và đường truy cập

### 18.1. Không đoán registry domain

| Loại ACR | Dạng địa chỉ ví dụ | Điều cần xác nhận |
|---|---|---|
| Enterprise Edition | my-registry.cn-hangzhou.cr.aliyuncs.com | Instance domain và endpoint access |
| Personal Edition đời mới | crpi-xxxx.cn-hangzhou.personal.cr.aliyuncs.com | Domain hiển thị tại console |
| Personal Edition đời cũ | registry.cn-hangzhou.aliyuncs.com | Domain thực tế của instance |
| Custom domain | Theo cấu hình của đơn vị | DNS, TLS và route |

Những ví dụ trên dùng region China (Hangzhou) để minh họa. Registry domain, region và cách truy cập thực tế phải lấy từ trang **ACR Instance/Repository Access Credentials**.

Một Pod dùng sai domain có thể nhận **no such host** hoặc kết nối vào registry không chứa repository, gây **404/denied**.

### 18.2. Public endpoint vs VPC endpoint

Trong cùng region/VPC, một số cơ chế ACR cho phép dùng đường private/VPC; với runner hoặc node ở network khác phải xem hỗ trợ public Internet/cross-region/cross-account theo edition và cấu hình thực.

Trước khi sửa:

- Node ECS có DNS resolve được registry?
- Security Group, Network ACL, VPC route và NAT cho phép đường đi?
- Registry instance có network ACL/allowlist hạn chế?
- Có Private DNS record hoặc proxy thay đường sai?
- Egress có bị firewall chặn 443/TLS không?
- Nếu cross-region, đường private/cross-region có được hỗ trợ và cấp quyền?
- Có dùng IP hardcoded của registry thay vì domain không?

**Không bật public/anonymous repository hoặc nới 0.0.0.0/0** để “thử cho dễ”. Sửa đúng route và quyền.

## 19. ACR authentication: imagePullSecret và credential helper

### 19.1. Trường hợp dùng Kubernetes imagePullSecrets

Với repository private, node cần thông tin xác thực hợp lệ. Pod spec có thể tham chiếu:

~~~yaml
spec:
  imagePullSecrets:
    - name: acr-pull
  containers:
    - name: checkout-api
      image: my-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api:1.4.2
~~~

Kiểm tra **chỉ metadata**:

~~~bash
kubectl -n checkout get secret acr-pull
kubectl -n checkout get serviceaccount default -o yaml
kubectl -n checkout describe pod <pod-name>
~~~

Lưu ý:

- Secret phải có trong **cùng namespace của Pod**.
- Secret kiểu **kubernetes.io/dockerconfigjson** là phổ biến cho private registry.
- Domain trong auth config phải phù hợp domain registry.
- Credential không hết hạn và có quyền pull repository.
- Pod dùng ServiceAccount nào, và ServiceAccount có imagePullSecrets liên quan không?
- Token push mạnh hơn pull không nên cấp cho runtime.

**Không dùng kubectl get secret -o yaml để chia sẻ với team**: data trong Secret mã hóa Base64 chỉ là encoding, không phải bảo mật nếu bị lộ. Dùng control-plane RBAC và secret management đúng tiêu chuẩn.

### 19.2. Credential-free pull add-on trên ACK

Alibaba Cloud có add-on **aliyun-acr-credential-helper** cho những mô hình ACR được hỗ trợ. Add-on có thể lấy **temporary credentials**, tạo/cập nhật Kubernetes Secret và gắn nó với ServiceAccount để giảm thao tác lưu registry password thủ công.

**Giới hạn quan trọng theo tài liệu 2026:**

- Hỗ trợ **ACR Enterprise Edition** trong các điều kiện được công bố.
- Với **Personal Edition**, cơ chế credential-free chỉ hỗ trợ **instances tạo vào hoặc trước ngày 8 tháng 9 năm 2024**; instance mới cần phương án authentication khác theo tài liệu hiện hành.
- Cross-account/cross-region cần cấu hình riêng về RAM roles, network và add-on.
- Tên add-on, managed/self-managed mode và version ACK phải phù hợp tài liệu.

Vì thế **không khuyên cài credential helper như giải pháp mặc định cho mọi Personal Edition**. Trước khi xử lý pull error, xác minh ACR edition, ngày tạo instance, ACK version và cấu hình add-on.

[Tài liệu ACK aliyun-acr-credential-helper](https://www.alibabacloud.com/help/en/ack/product-overview/aliyun-acr-credential-helper) và [Pull image cùng account bằng credential-free add-on](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image).

### 19.3. Phân biệt lỗi authentication và authorization

- **401 Unauthorized:** credential thiếu, sai hoặc không được chấp nhận.
- **403 Forbidden/denied:** credential có thể hợp lệ nhưng không được phép truy cập repository, hoặc registry/network policy từ chối.
- **404 Manifest unknown:** image/tag/digest không tồn tại hoặc bị giới hạn quyền nên không thấy.
- **TLS handshake/x509:** kết nối bảo mật hoặc CA/certificate chưa hợp lệ.
- **DNS timeout:** node không tới được registry, chưa chắc do credential.

Mã HTTP chỉ là tín hiệu ban đầu; thực tế registry có thể dùng thông điệp khác để che thông tin repository riêng tư.

## 20. Kiểm tra network và DNS khi pull image

### 20.1. Từ đâu phải kiểm?

Image thường được container runtime trên **node ECS** hoặc runtime backend kéo về, không phải từ pod checkout-api đã crash. Vì vậy test DNS/curl trong một Pod ứng dụng khác chỉ **tham khảo**, không đủ chứng minh node kéo được image.

Đối với ACK managed cluster:

- Xác định node nơi Pod được schedule.
- Kiểm tra VPC/vSwitch/AZ và egress.
- Xem lỗi pull trong Pod Events/kubelet/container runtime diagnostics.
- Nếu cần truy cập node, dùng quy trình có audit/quyền được cấp.
- Đối với ECI/serverless workloads, network và image pull identity có khác biệt, tham khảo tài liệu ECI thay vì áp máy móc quy trình ECS node.

### 20.2. Các nhánh lỗi

| Event | Điều cần xác minh | Tránh hành động |
|---|---|---|
| lookup registry: no such host | Domain, DNS resolver, VPC DNS | Sửa credential mù |
| i/o timeout | Route, NAT, registry ACL, SG, proxy | Bật Internet toàn cluster |
| x509 unknown authority | Trust chain, proxy intercept, TLS cert | Tắt TLS verify |
| connection refused | Endpoint/port/proxy/route | Xóa Pod hàng loạt |
| no matching manifest | CPU architecture và multi-arch index | Mở quyền ACR |
| rate limit exceeded | Docker Hub/registry rate quota | Infinite retries |
| failed to unpack/ENOSPC | Node disk/imageFS đầy | Nới RAM credential |
| permission denied | ACR repository policy và principal | Gán AdministratorAccess |

### 20.3. Nếu node image cache/disk đầy

Một số lỗi pull là lỗi **unpack image** hoặc ghi image layers, không phải HTTP download:

- DiskPressure.
- ImageFS còn ít không gian.
- Container runtime gặp filesystem error.
- Không còn inode/ephemeral storage.

Cần xem Node Conditions và runtime diagnostics. **Không xóa toàn bộ container images trên node production** vì có thể gây pull storm, ngắt workload và làm tình trạng nặng hơn.

## 21. Image tag/digest, architecture và chính sách pull

### 21.1. ImagePullPolicy

| Giá trị | Hành vi khái quát | Rủi ro |
|---|---|---|
| Always | Kubelet kiểm tra image reference/registry khi start theo semantics runtime | Tăng phụ thuộc registry khi restart |
| IfNotPresent | Chỉ pull nếu image chưa có local | Tag mutable có thể giữ image cũ |
| Never | Không pull từ registry | Pod fail nếu image không có local |

Kubernetes gán default imagePullPolicy tùy image tag/digest khi object **được tạo**, và giá trị này không nhất thiết tự đổi khi sửa image tag sau đó. Nên **khai báo rõ** để tránh hiểu nhầm.

**Pin image bằng digest** giúp kiểm soát nội dung artifact và giảm rủi ro tag bị ghi đè. Nếu image digest đã bị retention xóa hoặc không có permission, Pod mới vẫn không pull được.

### 21.2. Multi-platform image

Một image build từ laptop ARM64 có thể không chạy trên node ACK AMD64. Ngược lại, một manifest chỉ có amd64 sẽ không tự chạy được trên arm64.

Kiểm tra từ môi trường được phép có Docker Buildx:

~~~bash
docker buildx imagetools inspect <full-image-reference>
~~~

Đây là lệnh trên máy kiểm tra, không phải kubectl. Với multi-arch, có thể cần OCI index digest và từng platform manifest; đừng lấy một digest tùy ý thay cho index.

### 21.3. Khi tag tồn tại nhưng pod pull fail

Kiểm tra:

1. Tag đúng ở đúng ACR **instance**, region, namespace/repo.
2. Node có quyền đọc private repository.
3. Registry endpoint không bị chặn mạng.
4. Manifest phù hợp architecture.
5. Image chưa bị lifecycle/retention xóa.
6. Image signature/admission policy (nếu dùng) không chặn sau khi pull.
7. Container runtime có đủ disk để unpack.

## 22. Lỗi CrashLoop và ImagePull sau rolling update

Một Deployment sau release có thể hiện một số Pod cũ Ready, một số Pod mới ImagePullBackOff hoặc CrashLoopBackOff. Bước đầu nên so sánh **old ReplicaSet vs new ReplicaSet**.

~~~bash
kubectl -n checkout get replicasets -o wide
kubectl -n checkout describe deployment checkout-api
kubectl -n checkout rollout status deployment/checkout-api
kubectl -n checkout rollout history deployment/checkout-api
~~~

Các câu hỏi:

- Image mới có đúng digest đã build/test không?
- Resource requests/limits mới có vượt capacity không?
- New Helm values có đổi DB URL, secrets, probes hay command?
- Có schema migration không tương thích Pod cũ?
- Số **maxUnavailable/maxSurge** có làm thiếu capacity khi rollout?
- Pod mới có đang bị hard topology spread constraints chặn?
- Có giữ được đủ Pods cũ để phục vụ SLO không?

### 22.1. Rollback không được làm mù

Trong môi trường được phép, một thao tác có thể là:

~~~bash
# THAY ĐỔI TRẠNG THÁI - chỉ khi đã được phê duyệt
kubectl -n checkout rollout undo deployment/checkout-api
~~~

Nhưng nếu deployment được quản lý bằng **GitOps/Helm**, thay đổi thủ công có thể bị controller ghi đè. Ưu tiên revert commit/Helm release theo quy trình. Rollback image không tự rollback RDS schema hoặc dữ liệu đã ghi; cần kiểm tra compatibility.

## 23. Bảng triệu chứng → nguyên nhân → kiểm chứng

| Triệu chứng / Event | Nguyên nhân hay gặp | Kiểm chứng đầu tiên | Hướng sửa có kiểm soát |
|---|---|---|---|
| 0/x Insufficient cpu | Requests vượt allocatable | describe Pod/Node | Rightsize hoặc scale node pool |
| 0/x Insufficient memory | Không có node đủ requested RAM | Allocated resources | Rightsize/add memory/nodes |
| Untolerated taint | Pod thiếu toleration phù hợp | Node taints, Pod spec | Chỉnh đúng workload scheduling |
| Node affinity mismatch | Selector sai hoặc node labels thiếu | get nodes --show-labels | Sửa labels/affinity có approval |
| Pod anti-affinity conflict | Hard anti-affinity không đáp ứng | Pod spec, eligible nodes | Thêm nodes hoặc review policy |
| Node NotReady | Kubelet/ECS/network hỏng | Node Conditions | Theo node runbook |
| PVC unbound | StorageClass/quota/topology | describe PVC | Sửa storage provisioning, không xóa dữ liệu |
| FailedMount | CSI, permissions, mount target | Pod Events, CSI | Sửa volume/network/role |
| FailedCreatePodSandBox | CNI/Pod IP/vSwitch | Events, Terway diagnostics | Thêm IP/quota hoặc sửa plugin |
| CreateContainerConfigError | Secret/ConfigMap thiếu | Events, referenced names | Khôi phục cấu hình đúng |
| CrashLoop exit 1 | App/JAR/config/DB lỗi | --previous logs | Sửa root cause |
| CrashLoop OOMKilled | Memory limit/pressure | Last State/metrics | Heap/headroom/resource tuning |
| Liveness probe failed | Probe khởi động quá sớm/path sai | Events, probe config | Startup probe, chỉnh ngưỡng |
| Running NotReady | Readiness/API dependency lỗi | describe, app health | Sửa readiness/dependency |
| ErrImagePull: not found | Sai repo/tag/digest | ACR Image Versions | Publish đúng artifact |
| ErrImagePull: denied | Sai auth/permission | imagePullSecrets/helper/RAM | Scoped pull access |
| Pull DNS timeout | Node không tới registry | VPC/DNS/routes | Khắc phục đường mạng |
| Pull x509 | CA/cert/proxy sai | TLS diagnostics | Sửa trust chain |
| No matching manifest | Sai CPU architecture | Buildx platform inspect | Build image đúng platform |
| Unpack image ENOSPC | Node disk/imageFS đầy | Node DiskPressure | Phục hồi disk capacity |
| Pod Evicted | Node resource pressure | describe reason | Capacity/resource controls |

Đọc cột Event như **giả thuyết khởi đầu**, không phải lời kết luận. Ví dụ 403 có thể từ registry IAM, IP allowlist hoặc proxy chính sách; cần kiểm tra dữ liệu thật.

## 24. Quy trình xử lý theo từng lớp (SOP)

### Pha 1 — Quan sát

1. Xác nhận cluster context, namespace và ảnh hưởng người dùng.
2. Xác định owner Deployment/ReplicaSet/StatefulSet/Job.
3. Ghi Pod status, node name, image, UID và timestamps.
4. Đọc Pod Events, Conditions và resource requests/limits.
5. Nếu container từng chạy, lấy current/previous logs.
6. So sánh thay đổi GitOps/Helm, secrets, node pools gần đây.

### Pha 2 — Phân loại

~~~mermaid
flowchart LR
    A["Events + Pod state"] --> P{"Nhóm lỗi"}
    P --> S["Scheduler / capacity"]
    P --> C["CNI / CSI / volume"]
    P --> I["Registry / image pull"]
    P --> R["Runtime / CrashLoop"]
    S --> T["Root-cause test"]
    C --> T
    I --> T
    R --> T
~~~

Đánh dấu confidence: CONFIRMED, LIKELY, UNKNOWN. Nếu chưa có bằng chứng, đừng ghi "Confirmed: thiếu RAM" chỉ vì Pod Pending.

### Pha 3 — Thay đổi nhỏ nhất

Chỉ sau khi có nguyên nhân:

- Điều chỉnh Pod spec hoặc node pool qua GitOps/IaC được review.
- Sửa image tag/digest và credential theo quyền tối thiểu.
- Sửa secret reference hoặc permission, không in nội dung.
- Sửa probes/Java memory theo phép đo.
- Sửa storage/network theo runbook và quota.
- Nếu release mới gây lỗi, cân nhắc rollback có điều kiện.

**Không dùng node reboot hoặc delete namespace** làm cách xử lý phổ thông.

### Pha 4 — Xác minh

~~~bash
kubectl -n checkout rollout status deployment/checkout-api
kubectl -n checkout get pods -o wide
kubectl -n checkout get deployment checkout-api
kubectl -n checkout get events --sort-by=.metadata.creationTimestamp
~~~

Sau đó kiểm:

- Tất cả Pods mong muốn đã Ready và restart count ngừng tăng.
- New Pods có image digest/architecture đúng.
- ALB/Service có backend Ready.
- E2E checkout API thành công với idempotency key test.
- RDS/OSS/queue connections hoạt động.
- HTTP 5xx, latency và business SLI phục hồi.
- Không còn lỗi của cùng release trong AZ/namespace khác.
- Không tạo lỗ hổng security mới và chi phí vượt dự kiến.

## 25. Quan sát trên ACK console, SLS và ARMS

### 25.1. ACK console

Trên ACK Console:

1. Chọn đúng **cluster/region**.
2. Đi tới Workloads → Pods, chọn namespace và Pod.
3. Xem trạng thái, container, Events, Logs.
4. Với Pending, kiểm Nodes/Node pools, scheduling.
5. Với CrashLoop, xem **last container logs** nếu console hỗ trợ.
6. Với ImagePullBackOff, đọc nguyên bản error trong Events.
7. Với CSI/CNI, xem component diagnostics ở kube-system theo quyền.

Alibaba Cloud có **Pod troubleshooting SOP** và **Pod diagnostics** cho một số phiên bản/loại cluster. Công cụ tự động có thể tổng hợp bằng chứng nhanh hơn, nhưng kết quả vẫn cần xác minh trước khi mutate production.

### 25.2. SLS và logs tập trung

SLS/log store hỗ trợ giữ logs lâu hơn container runtime, phục vụ điều tra Pod đã bị recreate. Khi cấu hình:

- Gắn workload, namespace, Pod UID, node và image version.
- Dùng correlation ID/trace ID cho request.
- Có retention phù hợp và quyền truy cập theo team.
- Không đưa secret, token, credit card hoặc PII không cần thiết vào log.
- Alert khi restart rate, FailedScheduling, ImagePull errors tăng.

### 25.3. ARMS / Prometheus / Event Center

Các metric nên theo dõi:

| Metric | Lý do |
|---|---|
| kube_pod_status_phase | Tỷ lệ Pod Pending theo namespace |
| kube_pod_container_status_waiting_reason | ImagePullBackOff/CrashLoop reason |
| kube_pod_container_status_restarts_total | Restart rate |
| kube_node_status_condition | Node Ready/pressure |
| kube_pod_container_resource_requests | Scheduling demand |
| container_memory_working_set_bytes | Memory trend |
| kube_deployment_status_replicas_available | Capacity còn lại |
| kube_pod_status_unschedulable | Pod không được scheduler đặt |
| Image pull duration/errors | Registry reliability |
| Synthetic checkout success | Ảnh hưởng thật tới người dùng |

Tên metric cụ thể phụ thuộc Prometheus exporter, versions và labels; không mặc định mọi cluster có đủ số đo. **No data** từ metrics pipeline bị lỗi không được hiểu là **Healthy**.

## 26. Java/Spring Boot readiness và image checklist

### 26.1. Checklist image trước release

- [ ] Java runtime phù hợp bytecode.
- [ ] Executable JAR đúng path/entrypoint.
- [ ] Image được build bằng CI từ Git commit được duyệt.
- [ ] Image tag duy nhất hoặc digest pinning, có policy giữ image rollback.
- [ ] CPU architecture khớp node pool.
- [ ] User runtime không phải root nếu khả thi.
- [ ] No secret embedded in Dockerfile ARG/ENV/layer.
- [ ] Container stdout/stderr đủ logs, không ghi vào file mất dấu.
- [ ] Startup, readiness, liveness probe đã test.
- [ ] Resource requests/limits có benchmark.
- [ ] Network policy và DB/OSS permissions đã kiểm.
- [ ] ACR pull identity/region/VPC access đã test từ ACK.

### 26.2. Spring Boot health probes

Ứng dụng có Spring Boot Actuator và health probes phù hợp có thể hỗ trợ:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Không coi việc bật endpoint là đủ: cần xác nhận health groups, status mapping, network endpoint, application ports và security. Không công khai mọi Actuator endpoints nhạy cảm.

### 26.3. Tránh restart storm khi RDS hỏng

Nếu liveness phụ thuộc RDS và RDS failover 20 giây:

1. Mọi Pod liveness fail.
2. Kubelet restart các Pods.
3. Đồng thời mọi Pod mới mở lại Hikari connections.
4. RDS phục hồi bị connection storm và thời gian outage kéo dài.

Thiết kế tốt hơn: liveness xác định process còn khỏe; readiness điều khiển traffic khi dependency thiết yếu lỗi; retry có giới hạn, connection pool và backoff tránh làm DB quá tải.

## 27. Lưu ý về chỉnh sửa live và GitOps

Khi Deployment được quản lý bằng Argo CD/Flux/Helm:

- Sửa **live spec** bằng kubectl có thể bị controller reconcile về giá trị trong Git.
- Điều tra diffs giữa live, rendered manifest và Git commit.
- Đặt image/tag, resources, secrets references, probes, topology constraints trong source of truth.
- Phê duyệt PR, dùng gradual rollout/canary khi cần.
- Sau sửa, kiểm rollout và business metrics.

**Không sửa ConfigMap/Secret live** khi chưa rõ owner và cơ chế rotation; controller có thể ghi đè, hoặc làm các Pods lỗi đồng loạt.

### 27.1. Không xóa Pod đang lỗi để “reset”

Trong Deployment, xóa Pod thường làm ReplicaSet tạo Pod mới với **cùng cấu hình lỗi**:

- Pending vì affinity vẫn Pending.
- ImagePullBackOff vì secret vẫn không pull được.
- CrashLoop vì JAR sai vẫn crash.

Xóa Pod có thể làm mất last logs/events cần điều tra. Chỉ recreate sau khi đã sửa nguyên nhân hoặc cần kiểm hành vi theo runbook.

## 28. Bài thực hành A — Pod Pending do nodeSelector

**Môi trường:** namespace lab riêng trong ACK test cluster. Không sử dụng production. Tài khoản có quyền tạo Deployment lab; phải kiểm tra resource quota.

### 28.1. Manifest gây Pending có chủ đích

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-pending
  namespace: troubleshooting-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-pending
  template:
    metadata:
      labels:
        app: lab-pending
    spec:
      nodeSelector:
        course.example/role: node-that-does-not-exist
      containers:
        - name: web
          image: nginx:stable
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
~~~

Đảm bảo không có node nào vô tình mang label này. Khi tạo lab, Pod có thể Pending với FailedScheduling selector mismatch.

**Lệnh chỉ đọc sau khi đã tạo bằng quy trình được phê duyệt:**

~~~bash
kubectl -n troubleshooting-lab get pods -o wide
kubectl -n troubleshooting-lab describe pod <lab-pod-name>
kubectl get nodes --show-labels
~~~

### 28.2. Bài sửa

Sửa Deployment lab để nodeSelector phù hợp với node pool được cấp quyền, hoặc bỏ nodeSelector nếu bài tập cho phép. **Không gán label giả lên node production**. Xác minh Pod được schedule, Running/Ready, và không xâm phạm node isolation.

### 28.3. Báo cáo

Ghi event trước sửa, node labels, bản diff, thời gian Pod chuyển Pending → Ready và lý do chọn phương án.

## 29. Bài thực hành B — CrashLoopBackOff do tiến trình thoát

### 29.1. Manifest lab

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-crash
  namespace: troubleshooting-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-crash
  template:
    metadata:
      labels:
        app: lab-crash
    spec:
      containers:
        - name: crash-demo
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - "echo 'simulated startup failure'; exit 1"
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              memory: "64Mi"
~~~

Với image/command hợp lệ và registry truy cập được, container sẽ thoát code 1 và restart nhiều lần, dẫn tới CrashLoopBackOff. Nếu bị ImagePullBackOff do registry trước, đó là **nhánh lỗi khác**; không coi lab CrashLoop đã chạy thành công.

### 29.2. Chẩn đoán

~~~bash
kubectl -n troubleshooting-lab get pods
kubectl -n troubleshooting-lab describe pod <lab-crash-pod>
kubectl -n troubleshooting-lab logs <lab-crash-pod> \
  -c crash-demo --previous --tail=50
~~~

Ghi Last State Terminated, Exit Code, Restart Count, message **simulated startup failure**.

### 29.3. Sửa và xác nhận

Trong Deployment lab, sửa command sang một server/process chạy liên tục, ví dụ HTTP server mẫu có health check. Sau sửa kiểm rollout Ready. Không xóa Pods chỉ để “quên” logs.

**Mở rộng:** thay command lỗi bằng Spring Boot app thiếu DB secret trên lab để phân biệt exit 1 với CreateContainerConfigError và xác định rõ nguồn lỗi.

## 30. Bài thực hành C — ImagePullBackOff do sai tag

### 30.1. Manifest lab

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-imagepull
  namespace: troubleshooting-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-imagepull
  template:
    metadata:
      labels:
        app: lab-imagepull
    spec:
      containers:
        - name: web
          image: my-registry.example.invalid/learning/checkout-api:tag-that-does-not-exist
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
~~~

Domain **example.invalid** là domain được dành cho ví dụ, cố ý không tồn tại; vì vậy lỗi thực có thể là DNS lookup chứ **không nhất thiết** manifest unknown. Để tập trung vào tag không tồn tại, dùng **repository ACR lab thực có quyền** và tag chưa được publish; không dùng repository production.

### 30.2. Chẩn đoán

~~~bash
kubectl -n troubleshooting-lab get pods
kubectl -n troubleshooting-lab describe pod <lab-imagepull-pod>
kubectl -n troubleshooting-lab get deploy lab-imagepull \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
~~~

Ghi lỗi gốc **Failed to pull image** từ Events, phân loại DNS/auth/authorization/tag.

### 30.3. Sửa

Thay image bằng reference đã được kiểm tra từ ACR lab hoặc public registry được tổ chức cho phép. Nếu private, cấu hình pull permission tối thiểu và kiểm helper/Secret theo edition. Kiểm Pod Ready và digest image thực.

**Tuyệt đối không mở public repository chỉ để pass bài lab.**

## 31. Bài thực hành D — Resource requests và OOM

### 31.1. Scheduler vs runtime

Hai tình huống cần phân biệt:

**Tình huống 1: Insufficient memory.** Pod request 8 GiB trong cluster có node allocatable nhỏ hơn 8 GiB; scheduler không thể đặt Pod lên node.

**Tình huống 2: OOMKilled.** Pod request 512 MiB, limit 1 GiB; ứng dụng dùng quá 1 GiB theo cgroup và bị terminate; Pod có thể CrashLoopBackOff.

Đây là **hai vị trí lỗi khác nhau**: một trước khi chạy, một sau khi container đã chạy.

### 31.2. Phân tích

- Tính allocatable minus allocated requests.
- Đọc Node Conditions và Pod resource settings.
- Xác định Last State và Reason OOMKilled khi có.
- So sánh memory history và JVM heap/native allocations.
- Đề xuất right-sizing hoặc cải thiện app, không tăng limits vô hạn.

Với Java, thử MaxRAMPercentage phù hợp và kiểm sao cho **heap + native memory < container limit** dưới tải giả lập. Ghi kết quả và ảnh hưởng chi phí ECS nodes.

## 32. Mẫu runbook incident

~~~yaml
incident:
  id: ACK-INCIDENT-LAB-001
  cluster: ack-lab
  namespace: checkout
  workload: checkout-api
  symptom: ImagePullBackOff
  firstObservedUtc: "2026-11-29T08:00:00Z"
  businessImpact:
    checkoutSuccessRate: unknown
    availableReplicas: 1
    desiredReplicas: 2
  observations:
    eventReason: Failed
    eventMessage: "image pull denied - illustrative"
    previousContainerLogsAvailable: false
  hypotheses:
    - wrongRegistryCredentials
    - missingRepositoryPullPermission
    - registryEndpointMismatch
  rootCause: NOT_YET_CONFIRMED
  containment: "Keep healthy old replicas; do not delete working pods"
  repair:
    owner: platform
    proposed: "Review scoped ACR pull credentials and image reference"
    approved: false
  validation:
    newPodsReady: false
    businessSmokeTest: NOT_RUN
    restartRateStable: UNKNOWN
  outcome: INVESTIGATING
  notes: "Synthetic template only; redact any private values"
~~~

Trong incident thực, cập nhật điều kiện, timestamps và chứng cứ theo từng bước. Không điền **rootCause: CONFIRMED** nếu mới chỉ quan sát một Event chung.

### 32.1. Mẫu báo cáo nguyên nhân

1. **Impact:** user journeys và thời gian ảnh hưởng.
2. **Detection:** alert/probe/incident bắt đầu.
3. **Timeline:** Pod/Node events, release, sửa đổi.
4. **Evidence:** status/reason, previous logs, configuration diff.
5. **Root cause:** nguyên nhân được chứng minh, không đoán.
6. **Contributing factors:** thiếu alert, quyền rộng, thiếu capacity...
7. **Mitigation:** đã làm và vì sao an toàn.
8. **Validation:** Pods Ready, business tests, SLI.
9. **Prevention:** CI gates, quotas, probes, registry credential policy.
10. **Owner và due date** cho từng action.

## 33. Guardrails và các hành động cần tránh

| Hành động dễ làm khi hoảng | Vì sao nguy hiểm | Thay bằng |
|---|---|---|
| Xóa tất cả Pods đang lỗi | Mất logs và recreate cùng lỗi | Read Events/logs, sửa spec |
| Restart tất cả ECS nodes | Gián đoạn workloads lành | Diagnose node theo AZ/role |
| Nới Security Group ra 0.0.0.0/0 | Mở bề mặt tấn công | Sửa đúng route/port/principal |
| Cho ACR repository thành public | Lộ artifact private | Pull credential tối thiểu |
| Dán dockerconfigjson lên ticket | Base64 có thể giải mã | Chỉ metadata đã redact |
| Gán AdministratorAccess cho pull | Quyền quá mức | Read-only repository permission |
| Tắt TLS verify cho registry | Bỏ bảo vệ kết nối | Sửa CA/trust/endpoint |
| Giảm requests xuống cực thấp | Node overcommit và eviction | Rightsize theo metrics |
| Tăng memory limits vô hạn | Node MemoryPressure và chi phí | JVM profiling, sizing |
| Xóa PVC khi mount lỗi | Mất dữ liệu | CSI/PV/StorageClass diagnosis |
| Force delete Pod/Node | Có thể mất dữ liệu hoặc split-brain | Theo owner/runbook |
| Tắt liveness vĩnh viễn | Không phát hiện process chết | Sửa startup/probes đúng |
| Rollback image không xét DB | Schema incompatibility | App/data compatibility review |
| Dọn container images trên mọi node | Pull storm, gián đoạn cache | Sửa storage pressure đúng scope |
| Không kiểm business SLI sau Ready | User vẫn có thể lỗi | Synthetic E2E, ALB metrics |

## 34. Kiểm soát phòng ngừa trước production

### 34.1. Build và registry

- CI test Java/JAR, chọn đúng CPU architecture.
- Image scan, SBOM, immutable tag/digest theo policy.
- Preflight ACR pull từ cluster/namespace tương đương.
- Credential helper hoặc pull Secret được quản lý đúng edition và rotation.
- Image retention đủ cho rollback.
- Không dùng **latest** làm nguồn truth cho production.
- Registry DNS/network/TLS có monitoring và runbook.

### 34.2. Scheduling và capacity

- Resource requests/limits qua benchmark.
- Node pools multi-AZ, topology spread và headroom.
- Kiểm taints/labels khi thay node pool.
- Theo dõi ECS quota, vSwitch IP/ENI, autoscaler.
- PVC/StorageClass phù hợp zone và restore policy.
- ResourceQuota/LimitRange đã test với chart thật.
- Phased rollout với maxSurge/maxUnavailable không vượt capacity.

### 34.3. Ứng dụng và quan sát

- Spring Boot startup/liveness/readiness đã load test.
- DB connection retries/timeout và idempotency.
- Secrets/ConfigMaps được validate trước rollout.
- Logs tập trung cho container đã chết.
- Alerts cho FailedScheduling, CrashLoopBackOff, ImagePullBackOff, OOMKilled.
- Synthetic checkout/API tests và business SLI theo AZ.
- Có runbook rollback GitOps và database migration.

## 35. Bảng quyết định ngắn dùng khi trực on-call

| Quan sát | Bước kế tiếp |
|---|---|
| PodScheduled=False, FailedScheduling | Xem requests, affinity/taints, quota/node capacity |
| Pod Pending nhưng đã có Node, FailedMount | Xem PVC/CSI/mount/network |
| Pod đã schedule, sandbox fail | Xem Terway/CNI/vSwitch IP/ENI |
| Pod không có object, ReplicaSet FailedCreate | Xem ResourceQuota/admission |
| Container chưa từng chạy, pull failed | Xem Events + ACR ref/auth/network |
| Container từng chạy, CrashLoopBackOff | Xem --previous logs + Last State |
| ExitCode 137 + OOMKilled | Xem cgroup/node memory và JVM sizing |
| Liveness failed, startup lâu | Xem startupProbe và thresholds |
| Container Running, 0/1 Ready | Xem readiness, port, dependency |
| Pod Ready nhưng checkout lỗi | Xem ALB/Service, RDS, auth và business SLI |
| Chỉ new ReplicaSet lỗi sau deploy | Diff image/config/probe/resources và rollback option |

## 36. Câu hỏi tự kiểm tra

1. Pod phase Pending khác lý do container ImagePullBackOff như thế nào?
2. Vì sao Pod Pending không nhất thiết liên quan tới thiếu CPU?
3. Scheduler dựa trên actual CPU usage hay resource requests?
4. Nếu requests CPU một Pod lớn hơn allocatable của mọi node thì có nên giảm request về 0 không?
5. NodeSelector mismatch và untolerated taint khác nhau ra sao?
6. Hard pod anti-affinity có thể làm Pod Pending khi nào?
7. PodDisruptionBudget có làm một Pod đang Pending được schedule không?
8. Vì sao một Pod Pending có thể do PVC chưa Bound?
9. FailedCreatePodSandBox khác FailedScheduling ở giai đoạn nào?
10. Trên Terway, hết vSwitch IP có thể gây triệu chứng gì?
11. Vì sao phải xem Events của ReplicaSet khi không có Pod object?
12. Cần dùng kubectl logs --previous khi nào?
13. ExitCode 137 có luôn nghĩa là OOMKilled không?
14. Trong Spring Boot, dấu hiệu nào cho thấy executable JAR/path sai?
15. Một Secret bị thiếu có thể hiện CreateContainerConfigError hay CrashLoopBackOff?
16. Vì sao liveness gọi RDS trực tiếp có thể gây restart storm?
17. StartupProbe khác readinessProbe và livenessProbe thế nào?
18. Running 0/1 Ready có phải CrashLoopBackOff không?
19. ErrImagePull và ImagePullBackOff có ý nghĩa gì khác nhau?
20. Vì sao phải xác nhận ACR edition, instance và registry domain trước khi sửa credential?
21. ACR Personal Edition mới có dùng credential-free helper cùng cơ chế Personal cũ không?
22. Kubernetes Secret mã hóa Base64 có thể được chia sẻ an toàn công khai không?
23. Lỗi x509 có nên khắc phục bằng tắt TLS verify không?
24. Vì sao test DNS từ Pod khác không đủ chứng minh node pull image được?
25. ImagePullPolicy IfNotPresent và Always ảnh hưởng gì khi dùng tag mutable?
26. Vì sao Pod mới pull fail sau rollout trong khi Pod cũ còn chạy?
27. Khi dùng GitOps, kubectl set image thủ công có thể bị controller xử lý thế nào?
28. Vì sao xóa Pod lặp lại không sửa được sai image tag?
29. Khi sửa CrashLoop, vì sao phải kiểm business SLI sau khi Pods Ready?
30. Những thông tin nào cần redact trong incident report?

## 37. Kết luận

Đối với ứng dụng Java/Spring Boot trên Alibaba Cloud ACK, ba triệu chứng **Pending**, **CrashLoopBackOff** và **ImagePullBackOff** thường yêu cầu **ba nhánh phân tích khác nhau**:

- **Pending:** bắt đầu từ scheduling, resource requests, node readiness, affinity/taints, PVC và network sandbox.
- **CrashLoopBackOff:** bắt đầu từ container Last State, exit code, previous logs, JVM/config/DB và probes.
- **ImagePullBackOff:** bắt đầu từ Events, image reference, ACR edition/permission, registry DNS/TLS/network và architecture.

Cách xử lý đáng tin cậy không phải restart mọi thứ mà là **quan sát → phân loại → chứng minh nguyên nhân → thay đổi nhỏ nhất → xác minh rollout và trải nghiệm người dùng**. Khi chỉ một lớp được sửa mà SLI vẫn xấu, incident chưa thể coi là giải quyết xong.

## Tài liệu tham khảo

1. [Alibaba Cloud ACK — Pod troubleshooting SOP](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/pod-troubleshooting): tổng hợp FailedScheduling, image pull, runtime và network.
2. [Alibaba Cloud ACK — Pod troubleshooting (user guide)](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/pod-troubleshooting-1): Events và cách phân loại nguyên nhân.
3. [Alibaba Cloud ACK — Pod diagnostics](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/pod-diagnostics-1): chẩn đoán tự động và giới hạn.
4. [Alibaba Cloud ACK — Node troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/node-troubleshooting): NotReady, pressure và resource allocation.
5. [Alibaba Cloud ACK — Storage troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/storage-troubleshooting-1): PVC/CSI, disk/NAS/OSS volumes.
6. [Alibaba Cloud ACK — Component troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/component-troubleshooting): scheduling/CNI/Terway vSwitch IP.
7. [Alibaba Cloud ACK — aliyun-acr-credential-helper](https://www.alibabacloud.com/help/en/ack/product-overview/aliyun-acr-credential-helper): hỗ trợ ACR theo edition/ngày tạo.
8. [Alibaba Cloud ACK — Pull ACR Enterprise images with credential-free add-on](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image): managed credential flow.
9. [Alibaba Cloud ACR — Cross-account credential helper](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts): network và quyền cross-account.
10. [Alibaba Cloud ACK — Schedule by node pool labels](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/schedule-an-application-pod-to-a-specific-node-pool): labels/affinity.
11. [Kubernetes — Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/): Pod/Events/phase.
12. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): logs, exec, debug.
13. [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): phases, container states và restart.
14. [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): nodeSelector, affinity, taints.
15. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits.
16. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): imagePullPolicy, imagePullSecrets và manifest.
17. [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): semantics probes.
18. [Spring Boot — Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): readiness và liveness.
