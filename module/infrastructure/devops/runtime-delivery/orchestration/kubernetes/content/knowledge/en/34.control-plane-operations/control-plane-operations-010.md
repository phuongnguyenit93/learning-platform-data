# Quản lý quy mô tài nguyên, khả năng tăng trưởng và giới hạn dịch vụ của cụm

> **Chương:** Vận hành control plane
>
> **Phạm vi module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo nguyên tắc trạng thái mong muốn và vận hành an toàn.

## 1. Mục tiêu và bối cảnh

Khi một cụm Kubernetes tăng từ vài chục lên hàng nghìn Pod, câu hỏi vận hành không còn chỉ là “còn bao nhiêu CPU?”. Cụm phải xử lý **tài nguyên để chạy workload**, **khả năng điều phối của control plane**, **giới hạn số đối tượng và dịch vụ hạ tầng**, đồng thời duy trì không gian dự phòng để nâng cấp, phục hồi sau lỗi và xử lý lưu lượng cao điểm.

Ví dụ, một nhóm có thể thêm node nhưng Deployment vẫn không scale được vì hết địa chỉ IP cấp cho Pod, namespace chạm `ResourceQuota`, API server bị giới hạn lưu lượng hoặc backend storage không cấp thêm volume. Ngược lại, ứng dụng không thiếu CPU nhưng vẫn mất khả dụng vì DNS hoặc dataplane mạng không chịu nổi số lượng kết nối.

Sau bài này, người học có thể:

1. Phân biệt **capacity**, **utilization**, **requests/limits**, **quota** và **giới hạn quy mô**; hiểu giới hạn của node, workload, control plane và dịch vụ phụ trợ.
2. Thu thập baseline từ `kubectl`, metrics và hệ thống giám sát để lập ngân sách tài nguyên có tính đến dự phòng, rollout và sự cố.
3. Thiết lập `ResourceQuota` và `LimitRange` theo namespace; nhận biết lỗi khi Deployment/HPA vượt hạn mức.
4. Lập kế hoạch tăng trưởng theo CPU, RAM, Pod slots, IP, storage, đối tượng API, tốc độ yêu cầu và độ trễ điều phối.
5. Chọn cách mở rộng phù hợp: tăng replicas, thêm node, tăng năng lực control plane hoặc phân chia workload ra nhiều cluster.
6. Thực hành kiểm tra giới hạn trong namespace riêng mà không thay đổi thành phần hệ thống của cluster.

**Ranh giới vận hành:** Bắt đầu bằng quan sát và thay đổi ở namespace kiểm thử. Không mặc định quyền can thiệp `kube-system`, API server, scheduler, controller-manager hoặc etcd. Với managed Kubernetes, nhà cung cấp chịu trách nhiệm nhiều phần control plane; giới hạn và cách nâng cấp phải đối chiếu phiên bản Kubernetes, CNI, CSI, loại node và hạn mức dịch vụ của nhà cung cấp.

## 2. Mô hình các lớp năng lực của cluster

Một cluster có nhiều loại “sức chứa” độc lập. Mở rộng thành công đòi hỏi tất cả các lớp cần thiết còn đủ dư địa.

```mermaid
flowchart TD
    U["Nhu cầu: user traffic, jobs, tenants"] --> W["Workload: replicas, CPU/RAM, rollout"]
    W --> N["Node pool: allocatable, pod slots, disk"]
    W --> C["Control plane: API, scheduler, controllers, etcd"]
    N --> D["Dịch vụ nền: CNI/IP, DNS, storage, load balancing"]
    C --> D
    D --> S["Khả dụng và hiệu năng nhìn từ client"]
    Q["Chính sách: quota, LimitRange, RBAC, admission"] -.-> W
    Q -.-> C
```

| Lớp | Năng lực cần quy hoạch | Dấu hiệu chạm giới hạn | Đơn vị/nguồn số liệu |
|---|---|---|---|
| Workload / namespace | Số Pod, CPU/RAM requests, memory limits, số PVC/Service, burst và rollout | `FailedCreate` do quota, Pod `Pending` hoặc OOMKilled | ResourceQuota, LimitRange, Deployment events |
| Worker node | `allocatable` CPU/RAM, Pod slots, disk, thiết bị đặc biệt, topology | `Insufficient cpu/memory`, `Too many pods`, DiskPressure | Node status, kubelet, scheduler events |
| Control plane | API throughput/latency, số watch/list, scheduling throughput, controller queues, dữ liệu etcd | API `429`/`5xx`, tăng độ trễ, controller không bắt kịp desired state | API server, scheduler, controller-manager, etcd metrics |
| Network / Service | IP cho Pod/Service, DNS throughput, băng thông, conntrack, load balancer, endpoint | Không cấp được Pod IP, DNS timeout, kết nối lỗi, LB không tạo được | CNI, CoreDNS, dataplane, cloud quota |
| Storage | Dung lượng, throughput/IOPS, số volume gắn mỗi node, provisioning speed | PVC `Pending`, attach/mount timeout, latency cao | CSI, StorageClass, backend storage |
| Quản trị / nhà cung cấp | Giới hạn tài nguyên API, số node/cluster, tài nguyên cloud và chính sách tổ chức | Yêu cầu tạo mới bị từ chối, đạt giới hạn dịch vụ | Tài liệu phiên bản, quota console, audit/events |

**Phân biệt năm khái niệm thường bị nhầm:**

- **`capacity`** là năng lực danh nghĩa của máy hoặc dịch vụ; **`allocatable`** là phần Kubernetes cho phép Pod sử dụng sau khi trừ phần dự trữ của hệ thống/kubelet.
- **`requests`** là cơ sở scheduler cân nhắc đặt Pod và tính quota ở một số loại tài nguyên; **`limits`** là giới hạn thực thi cho container (CPU có thể bị throttling, memory có thể gây OOM kill). CPU thực tế thấp ở thời điểm quan sát không chứng minh có thể schedule thêm Pod nếu requests đã kín.
- **`ResourceQuota`** giới hạn tổng tiêu thụ được khai báo hoặc số đối tượng trong **namespace**; nó không tự động tăng khả năng cung cấp của node.
- **`LimitRange`** đặt mặc định và ngưỡng min/max cho từng container/Pod/PVC tùy cấu hình; nó không thay thế hạn mức tổng của ResourceQuota.
- **Giới hạn khả năng mở rộng** là giới hạn chịu tải của toàn hệ, gồm thành phần Kubernetes, hạ tầng nền, phiên bản và quota của nhà cung cấp. Không nên áp một con số “tối đa bao nhiêu Pod/node” cho mọi cụm.

## 3. Đọc sức chứa hiện tại và lập baseline

### 3.1. Xác minh cluster, các node và tài nguyên đã phân phối

Trước khi đo, xác nhận context:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods
```

`kubectl get nodes` hiển thị năng lực mà kubelet báo cho scheduler. Để tìm node mất dư địa hoặc có sự kiện scheduling:

```bash
NODE="ten-node-can-kiem-tra"
kubectl describe node "$NODE"
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Thay giá trị biến `NODE` bằng tên node kiểm thử cụ thể. Lệnh `describe node` thường có mục **Allocated resources**, phản ánh tổng requests/limits được khai báo trên node, gồm cả Pod hệ thống; đó là tổng tài nguyên **đã đặt trước**, không phải mức CPU/RAM tức thời.

Nếu cụm cài Metrics Server và bạn có RBAC tương ứng:

```bash
kubectl top nodes
kubectl top pods -A --containers
```

`kubectl top` phản ánh mức sử dụng gần thời điểm đo, hữu ích để đối chiếu với requests nhưng không thay thế các số liệu theo thời gian của Prometheus hoặc cloud monitoring. Nếu `top` báo `Metrics API not available`, ghi nhận thiếu nguồn đo thay vì giả định tài nguyên bằng 0.

Kiểm tra giới hạn ở tầng namespace và autoscaling:

```bash
kubectl get resourcequota,limitrange -A
kubectl get deployments,statefulsets,daemonsets -A
kubectl get hpa,pdb -A
kubectl get storageclasses
```

Với một namespace cụ thể:

```bash
NS="namespace-can-kiem-tra"
kubectl -n "$NS" describe resourcequota
kubectl -n "$NS" describe limitrange
kubectl -n "$NS" get deploy,sts,ds,pods,svc,pvc -o wide
```

Lệnh đọc có thể bị RBAC chặn; trong môi trường được phân quyền tối thiểu, chỉ thu thập phần dữ liệu được cấp phép. Những truy vấn liệt kê toàn cluster có thể trả về nhiều đối tượng: ưu tiên namespace, label selector và khoảng thời gian phù hợp, nhất là khi cụm rất lớn.

### 3.2. Tính ngân sách tài nguyên có dự phòng

Đối với một loại tài nguyên như CPU, cách tính đầu tiên:

```text
khả_năng_phân_bổ_mới
  ≈ tổng_node_allocatable
    − tổng_requests_Pod_hiện_có
    − ngân_sách_dự_phòng_cho_sự_cố_và_tăng_trưởng
```

Trong phép tính này, `tổng_requests_Pod_hiện_có` phải **bao gồm DaemonSet và workload hệ thống** nếu chúng đang chạy trên node; không trừ cùng một Pod hệ thống hai lần. Với RAM, dùng `memory requests` để tính placement và theo dõi thêm memory working set/giới hạn vì tải memory ít đàn hồi hơn CPU. Ngoài tổng cluster, luôn kiểm tra **dư địa từng node**, vị trí zone, `taints`, `affinity`, yêu cầu volume và tài nguyên mở rộng như GPU.

**Ví dụ minh họa (không phải khuyến nghị tỷ lệ chung):** Cụm có 4 node, mỗi node `allocatable` 3,5 vCPU; tổng là 14 vCPU. Pod ứng dụng request 9 vCPU, Pod hệ thống request 1 vCPU. Nếu dành 2,8 vCPU làm ngân sách dự phòng (20% tổng allocatable), năng lực nhận thêm theo phép cộng trừ tổng chỉ còn:

```text
14 − 9 − 1 − 2,8 = 1,2 vCPU
```

Kết quả **1,2 vCPU** chưa bảo đảm scheduler đặt được Pod cần 1 vCPU: có thể không node nào còn một khối CPU trống đủ lớn; anti-affinity hoặc topology còn có thể thu hẹp lựa chọn. “Còn tài nguyên tổng” và “đặt được replica mới” là hai câu hỏi khác nhau.

Khi lập ngân sách, tính cả:

- Pod tăng đột biến theo HPA hoặc các job chạy cùng giờ.
- Pod bổ sung trong RollingUpdate theo `maxSurge` và Pod chờ kết thúc theo termination grace period.
- Tổn thất một node hoặc cả một zone theo yêu cầu chịu lỗi; không tận dụng 100% sức chứa khi cần failover.
- DaemonSet trên node mới, Pod DNS/observability, registry image pull, persistent volume và các khoản dự trữ không hiển thị qua Pod requests.
- `pod slots` và địa chỉ IP cấp cho Pod: còn CPU nhưng hết slot hoặc hết IP vẫn không scale được.

### 3.3. Số Pod tối đa và giới hạn dịch vụ không phải một hằng số

Trường `.status.allocatable.pods` của mỗi Node phản ánh số Pod tối đa node báo cho scheduler. Giá trị chịu ảnh hưởng `maxPods` của kubelet, CNI, địa chỉ IP và cấu hình nhà cung cấp. Đừng tự áp một ngưỡng Pod/node cố định cho mọi cụm; phải xác nhận trên node thực tế.

Tương tự, việc dùng `Service` không có nghĩa có thể tạo vô hạn địa chỉ ClusterIP, NodePort hoặc LoadBalancer. Các giới hạn có thể đến từ dải `service-cluster-ip-range`, dải port NodePort, quota load balancer của cloud, kết nối/conntrack, bộ nhớ dataplane, băng thông và CoreDNS. Với Service có rất nhiều backend, Kubernetes dùng `EndpointSlice` để phân phối danh sách endpoint hiệu quả hơn một đối tượng Endpoints quá lớn; tuy vậy từng thành phần tiêu thụ các thay đổi endpoint vẫn có giới hạn và độ trễ xử lý.

Không nên ghi các “giới hạn mặc định” dưới dạng con số tuyệt đối nếu chưa kiểm tra phiên bản, kubelet/CNI/CSI và cấu hình managed cluster của môi trường đích.

## 4. Quy hoạch riêng cho control plane

### 4.1. Control plane phải xử lý cả trạng thái lẫn tốc độ thay đổi

Control plane không trực tiếp phục vụ HTTP request nghiệp vụ của ứng dụng, nhưng lại quyết định việc **khởi tạo, cập nhật, đặt chỗ, phục hồi và công bố** phần lớn trạng thái trong cluster.

| Thành phần | Công việc tạo tải | Khi quá tải sẽ thấy |
|---|---|---|
| `kube-apiserver` | API `LIST`/`WATCH`/`GET`/`PATCH`/`CREATE`, xác thực, authorization, admission, serialization | Request latency tăng, `429 Too Many Requests`, timeout, watcher reconnect |
| `etcd` | Lưu trạng thái cluster, ghi/đọc object, duy trì quorum và đồng bộ thành viên | Ghi API chậm, database/latency tăng, alarm hoặc suy giảm khả năng điều khiển |
| `kube-scheduler` | Xử lý Pod Pending, lọc node, chấm điểm node, bind Pod | Hàng đợi scheduling dài, Pod chờ đặt lên node dù nhìn sơ bộ còn tài nguyên |
| `kube-controller-manager` | Reconcile Deployment/ReplicaSet, node, endpoints và nhiều controller khác | Desired state và actual state lệch lâu, workqueue backlog |
| Admission webhooks / API extensions | Policy checks, CRD validation/conversion, custom controllers | `CREATE`/`UPDATE` chậm hoặc bị từ chối; controller lặp lại lỗi |

Vì vậy, capacity planning phải xem hai trục:

1. **Quy mô trạng thái**: bao nhiêu Node, Pod, Secret, ConfigMap, Service, EndpointSlice, custom resource; mỗi object lớn cỡ nào và có bao nhiêu watcher quan tâm.
2. **Tốc độ biến động**: bao nhiêu Pod tạo/xóa mỗi phút, request/giây tới API, thời gian rollout hàng loạt, mức cập nhật status/events và số lượng controller đang reconcile.

Hai cluster có cùng số Pod vẫn có mức tải control plane rất khác nếu một cluster tạo hàng nghìn Job ngắn hạn và thường xuyên cập nhật CRD, còn cluster kia chỉ duy trì Deployment ổn định.

### 4.2. Những tín hiệu nên đặt lên dashboard

| Tín hiệu | Vì sao cần | Cách diễn giải khi tăng |
|---|---|---|
| API request rate theo verb/resource/client | Phát hiện client gọi quá thường xuyên, `LIST` dày hoặc reconcile loop | Phân tích thay đổi gần đây của controller/tool thay vì chỉ thêm CPU |
| API latency p50/p95/p99, tỷ lệ `429` và `5xx` | Quan sát thời gian điều khiển và request bị từ chối | Tách lỗi RBAC, webhook, queue và storage latency |
| API Priority and Fairness (APF) queue/reject | Thấy lưu lượng bị xếp hàng hoặc từ chối theo priority level | Kiểm tra đối tượng tạo burst và cấu hình phân luồng được hỗ trợ |
| Scheduler pending pods và scheduling attempt latency | Đánh giá tốc độ đặt Pod | Đối chiếu với resource requests, node labels, taints, affinity và PVC |
| Controller workqueue depth, retries, reconcile latency | Phát hiện chậm hội tụ trạng thái mong muốn | Tìm lỗi liên tục, object conflict hoặc dependency chậm |
| etcd commit/fsync latency, DB size, leader/quorum health | Đánh giá storage nền của Kubernetes API | Kiểm tra I/O, network giữa member, object churn, disk và backup |
| Controller/admission webhook error rate và latency | Phát hiện thành phần mở rộng gây nghẽn API | Kiểm tra `timeoutSeconds`, failure policy và độ sẵn sàng webhook |
| Thời gian từ Pod tạo đến `Ready` | Chỉ số trải nghiệm vận hành có liên hệ workload | Phân rã thời gian scheduling, image pull, startup và readiness |

Trong một stack Prometheus, tên metric thường gặp có thể gồm `apiserver_request_total`, `apiserver_request_duration_seconds`, `apiserver_flowcontrol_rejected_requests_total`, `scheduler_pending_pods` và `workqueue_depth`; tên/nhãn/điểm scrape cụ thể phụ thuộc phiên bản và cách triển khai. Metric etcd và controller-manager có thể được cung cấp qua endpoint riêng và không có quyền đọc trong managed cluster.

Có thể kiểm tra sức khỏe API server theo cách đọc (nếu có quyền truy cập đường dẫn không phải resource):

```bash
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez?verbose'
```

`readyz` và `livez` là tín hiệu sức khỏe thành phần tại thời điểm truy vấn; chúng **không** thay thế SLO về API request latency, số request bị từ chối hay tốc độ tạo Pod. Trên dịch vụ managed, một số endpoint hoặc thông tin control plane bị hạn chế; hãy dùng dashboard/metric của nhà cung cấp thay thế. Không viết script polling dày vào `readyz` hoặc `/metrics` vì chính việc quan sát có thể tăng tải.

### 4.3. Mở rộng control plane đúng lớp

Với cluster tự quản, năng lực API server có thể phụ thuộc số instance, CPU/RAM, endpoint load balancing, authn/authz, webhook và tốc độ storage. Với etcd, khả năng sẵn sàng phụ thuộc **quorum và I/O ổn định**, không đơn giản là “cứ thêm member thì nhanh hơn”: việc tăng số member còn làm tăng chi phí đồng thuận. Một topology 3 member có thể chịu mất 1 member; 5 member có thể chịu mất 2 member khi quorum vẫn tồn tại, nhưng quyết định số member phải theo thiết kế HA và hướng dẫn vận hành etcd đang dùng.

Thêm worker node **không tự tăng** throughput API server, etcd hoặc admission webhook. Tương tự, tăng API server replica không khắc phục etcd ghi chậm hoặc controller tạo quá nhiều request. Nên tìm nút nghẽn thực tế rồi chọn thay đổi:

- Giảm `LIST` quét toàn cụm và cập nhật status quá dày; dùng cache/informer/watch, lọc theo namespace/label/resourceVersion khi phù hợp.
- Tối ưu controller tùy biến, concurrency, rate limiter, retry có backoff; tránh vòng `PATCH` liên tục trên cùng object.
- Phân bổ ưu tiên API hợp lý với APF ở môi trường được phép quản trị; không tùy tiện tăng toàn bộ client QPS vì có thể khuếch đại nghẽn.
- Kiểm tra độ trễ admission webhook và chiến lược failure policy theo mức độ quan trọng của policy; không vô hiệu hóa kiểm soát bảo mật chỉ để tăng throughput.
- Với self-managed cluster, đánh giá tài nguyên control plane, lưu trữ etcd, quorum và phương án backup/restore trước thay đổi.
- Với managed cluster, xác nhận giới hạn chính thức, metrics được cung cấp và quy trình nâng cấp/tăng quy mô của nhà cung cấp.

**Chốt thiết kế:** Capacity ở control plane được đánh giá bằng **tốc độ hội tụ và độ trễ** khi có burst tạo/sửa/xóa object, không chỉ bằng việc nhìn biểu đồ CPU.

## 5. Giới hạn tài nguyên và dịch vụ: kiểm soát ở đâu?

### 5.1. ResourceQuota, LimitRange và cơ chế lập lịch

`ResourceQuota` và `LimitRange` đều thuộc namespace nhưng giải quyết bài toán khác nhau:

| Cơ chế | Phạm vi | Ví dụ | Không làm được |
|---|---|---|---|
| `ResourceQuota` | Tổng ngân sách hoặc số đối tượng trong một namespace | `pods: 20`, `requests.cpu: 4`, `services: 5` | Tự tạo node mới hoặc bảo đảm tổng quota toàn cụm có đủ capacity |
| `LimitRange` | Mặc định/min/max cho Pod, container hoặc PVC | Mặc định request 100m/64Mi, cấm một container request quá mức | Giới hạn tổng số replica của cả namespace |
| `requests` / `limits` | Từng container/Pod theo cấu hình | CPU request 100m; memory limit 128Mi | Bảo đảm latency hoặc tránh overload khi hệ thống khác gặp lỗi |
| Scheduler | Đặt Pod trên node đủ điều kiện | Từ chối đặt nếu thiếu allocatable CPU/RAM, Pod slots hoặc ràng buộc topology | Tự động tăng node nếu không có cluster autoscaler/provisioner |
| HPA | Thay đổi số replica theo metric và chính sách scale | Giữ CPU utilization mục tiêu | Vượt ResourceQuota, giải quyết IP exhaustion hoặc cấp node khi cluster autoscaling không sẵn sàng |
| Node autoscaler/provisioner | Bổ sung hoặc thu bớt node theo Pod chưa schedule và khả năng hạ tầng | Thêm worker node cho pending capacity | Giải quyết trực tiếp quá tải API server, quota namespace hoặc hạn mức cloud đã chạm |

Khi `ResourceQuota` giới hạn `requests.cpu`, điều đang bị kiểm soát là **tổng CPU request được khai báo và tính vào quota**, không phải CPU tức thời đo từ `kubectl top`. Nếu quota tài nguyên tính toán được bật, Pod thường phải khai báo requests/limits phù hợp hoặc nhận defaults từ LimitRange thì mới được chấp nhận. Đặt request quá thấp để “vượt” capacity là cách làm nguy hiểm vì có thể khiến scheduler đặt nhiều Pod lên node hơn mức tải thực.

Đối với Service, ResourceQuota có thể kiểm soát số lượng `services` và các biến thể như `services.loadbalancers` hoặc `services.nodeports`, nhưng việc có quota cho phép tạo đối tượng **không bảo đảm** cloud provider còn địa chỉ IP public, LoadBalancer hay tài nguyên mạng. Giới hạn admission và giới hạn hạ tầng là hai cổng kiểm soát khác nhau.

### 5.2. Bản đồ các giới hạn cần tra trước khi mở rộng

| Nhu cầu tăng trưởng | Cần kiểm tra trước | Vấn đề thường xảy ra |
|---|---|---|
| Tăng Deployment lên nhiều replica | Namespace quota, requests, PDB, node capacity, HPA max, topology spread, surge | `FailedCreate`, `Pending`, rollout không đủ Ready |
| Thêm worker node | Node quota cloud, subnet/IP, node pool min/max, bootstrap, DaemonSet overhead | Node mới không `Ready` hoặc Pod không nhận IP |
| Tạo hàng loạt Job/CronJob | Pod quota, API request burst, controller throughput, TTL/retention | Tích tụ Job/Pod objects, API và scheduler queue |
| Tăng số Service hoặc exposed endpoints | Dải ClusterIP, NodePort, LB quota, DNS, EndpointSlice, dataplane | LB provisioning fail, DNS/conntrack quá tải |
| Tăng số PVC/volume | StorageClass, CSI provisioner, capacity, quota storage, volume attachment limit | PVC `Pending`, `FailedAttachVolume` |
| Tăng số CRD/custom controller | Số/object size, watch cardinality, reconciliation, webhook availability | API latency, etcd growth, webhook timeout |
| Tăng tenant/namespace | Tổng quota đã cấp, policy, RBAC, APF, observability/cardinality | Hạn mức “trên giấy” vượt capacity thực tế |

Quota của các namespace có thể được thiết lập tổng cộng **lớn hơn capacity hiện có**; Kubernetes không biến mọi quota thành tài nguyên vật lý được dành riêng. Nếu muốn cam kết năng lực cho các team, phải lập kế hoạch tổng requests có thể hoạt động đồng thời, mức overcommit có chủ đích và thứ tự ưu tiên khi thiếu năng lực.

## 6. Lab: chạm giới hạn namespace và quan sát controller

### 6.1. Chuẩn bị và mục tiêu đo

Lab này chỉ tạo **một namespace kiểm thử**, một `ResourceQuota`, một `LimitRange`, một Deployment NGINX và một ClusterIP Service. Chúng ta cố tăng Deployment từ 3 lên 7 Pod trong khi quota chỉ cho tối đa 6 Pod. Qua đó quan sát được sự khác biệt giữa:

- **Desired state:** số replica người vận hành yêu cầu và API server đã chấp nhận vào Deployment.
- **Actual state:** số Pod controller thực sự tạo được sau khi admission quota áp dụng.
- **Availability:** số replica Ready và khả năng client tiếp tục sử dụng Service.

Lab cần quyền tạo namespace; tạo/đọc Deployment, Pod, Service, ResourceQuota, LimitRange; quyền scale Deployment và xem Events. Trên cluster thực tế chỉ có RBAC cấp namespace, nhờ người quản trị cấp sẵn namespace riêng rồi **bỏ tài nguyên Namespace** trong manifest. Không sửa quota của team đang chạy workload thật.

Kiểm tra context lần nữa:

```bash
kubectl config current-context
kubectl get nodes
```

Chỉ tiếp tục nếu đây là cluster sandbox/staging được phép chạy thử, có đủ tài nguyên cho ít nhất **6 Pod nhỏ** để có thể quan sát quota chặn Pod thứ bảy, và có thể xóa namespace sau bài. Nếu cluster chỉ chứa được 3–5 Pod thì kết quả có thể phản ánh giới hạn node thay vì quota.

### 6.2. Tạo tài nguyên mẫu

Lưu nội dung dưới vào file `capacity-lab.yaml` trong thư mục thao tác:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: cp-capacity-lab
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: cp-capacity-lab
spec:
  hard:
    pods: "6"
    services: "2"
    requests.cpu: "800m"
    requests.memory: "768Mi"
    limits.cpu: "2"
    limits.memory: "1Gi"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-budget
  namespace: cp-capacity-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "250m"
        memory: "128Mi"
      min:
        cpu: "25m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "256Mi"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: capacity-demo
  namespace: cp-capacity-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: capacity-demo
  template:
    metadata:
      labels:
        app: capacity-demo
    spec:
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: capacity-demo
  namespace: cp-capacity-lab
spec:
  selector:
    app: capacity-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

Ở baseline, 3 Pod có tổng requests là 300m CPU và 192Mi RAM; tổng limits là 750m CPU và 384Mi RAM. Các mức này **nhỏ hơn** quota tương ứng. Quota `pods: 6` cho phép tăng tối đa sáu Pod tính vào quota của namespace, nếu không có Pod khác cũng được tạo ở đây. Trên từng container, `LimitRange` giới hạn CPU tối đa 500m, memory tối đa 256Mi; container mẫu đều nằm trong ngưỡng.

Triển khai:

```bash
export NS=cp-capacity-lab
kubectl apply -f capacity-lab.yaml
kubectl -n "$NS" rollout status deployment/capacity-demo --timeout=180s
kubectl -n "$NS" get deployment,replicaset,pods,service -o wide
kubectl -n "$NS" describe resourcequota team-budget
kubectl -n "$NS" describe limitrange container-budget
```

Trước khi gây lỗi quota, cần kiểm tra `READY 3/3` và xác nhận ba Pod không bị `ImagePullBackOff`, `Pending` hoặc `CrashLoopBackOff`. Nếu node không đủ tài nguyên, sửa điều kiện cluster sandbox hoặc dừng lab: đây là lỗi capacity nền, không phải lỗi quota đang muốn minh họa.

### 6.3. Cố tình yêu cầu quá quota

Giữ một terminal theo dõi trạng thái:

```bash
kubectl -n "$NS" get deployment,replicaset,pods -w
```

Trong terminal thứ hai, yêu cầu 7 replica:

```bash
kubectl -n "$NS" scale deployment/capacity-demo --replicas=7
kubectl -n "$NS" get deployment,replicaset,pods
kubectl -n "$NS" describe resourcequota team-budget
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=capacity-demo
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

**Dự kiến:** Lệnh `scale` chấp nhận yêu cầu thay đổi `Deployment.spec.replicas` thành 7 vì bản thân đối tượng Deployment không vượt quota Pod tại thời điểm ghi. Controller cố tạo Pod mới; quota chỉ cho phép số Pod tính quota tăng đến 6. Yêu cầu tạo Pod thứ bảy bị admission từ chối. Deployment có thể hiển thị desired 7 nhưng số replica có thể tạo/Ready không vượt 6; trong Events/`describe replicaset` thường xuất hiện `FailedCreate` hoặc thông báo `exceeded quota: team-budget`.

Xác minh ReplicaSet và Deployment cụ thể:

```bash
kubectl -n "$NS" get deploy capacity-demo \
  -o jsonpath='{.spec.replicas}{" desired; "}{.status.readyReplicas}{" ready\n"}'
kubectl -n "$NS" describe deployment capacity-demo
kubectl -n "$NS" get rs -l app=capacity-demo
kubectl -n "$NS" describe resourcequota team-budget
```

Nếu không thấy đúng hành vi, kiểm tra các khả năng: namespace chứa Pod khác, quota chưa áp dụng, node thiếu năng lực trước khi đạt quota, Pod chưa qua readiness hoặc admission policy khác đã từ chối tài nguyên. Sự kiện có thể đến trễ và vòng reconcile sẽ thử lại; **không** khẳng định Pod cuối bị quota chặn chỉ dựa vào một ảnh chụp `kubectl get pods`.

Một điểm quan trọng: `kubectl scale` thành công nghĩa là API đã lưu **mong muốn** của Deployment, không có nghĩa controller đã thực hiện được. Các endpoint Ready của Service vẫn có thể tồn tại cho những Pod đã được tạo; quota từ chối Pod mới không tự xóa backend cũ. HPA cũng có thể yêu cầu số replica cao hơn quota; khi ấy thiếu Pod mới là triệu chứng của một **giới hạn chính sách**, không phải lỗi tính toán HPA.

### 6.4. Khôi phục và rút ra bài học rollout

Đưa Deployment về 3 replica:

```bash
kubectl -n "$NS" scale deployment/capacity-demo --replicas=3
kubectl -n "$NS" rollout status deployment/capacity-demo --timeout=180s
kubectl -n "$NS" get deploy,pods,quota -o wide
```

Với `maxSurge: 1` và `maxUnavailable: 0`, RollingUpdate cần chỗ cho Pod mới trước khi loại Pod cũ. Nếu quota vừa đúng bằng số replica đang chạy (ví dụ cả 6/6 Pod đã chiếm hết quota), một lần cập nhật image có thể bị **kẹt surge** dù workload vẫn có đủ Pod Ready hiện tại. Do đó ngân sách quota và node capacity phải bao gồm **headroom cho upgrade/rollout**, không chỉ số replica ở steady state. Trong production, việc điều chỉnh chiến lược rollout phải cân nhắc SLO, PDB, termination và thời gian khởi động.

Khi hoàn thành, dừng terminal theo dõi bằng `Ctrl+C`. Xóa namespace lab **chỉ sau khi xác nhận namespace này không chứa tài nguyên của người khác**:

```bash
kubectl delete namespace cp-capacity-lab
```

Không điều chỉnh quota của namespace thật để “chứng minh” thất bại. Kết quả cần ghi lại gồm: quota hard/used trước khi scale, desired replicas, Ready replicas, số Pod thực, Events từ ReplicaSet và thời gian khôi phục.

### 6.5. Mở rộng lab nếu có metrics và node autoscaling

Nếu cluster kiểm thử có Metrics Server, có thể so sánh `kubectl top pods` với requests của Pod để thấy quota tính theo **cấu hình được khai báo** chứ không theo CPU tức thời. Nếu cụm có autoscaler cho node, tạo Pod với requests lớn hơn dung lượng mỗi node (nhưng vẫn trong phạm vi an toàn của lab) để nghiên cứu `Unschedulable`; cần làm thành bài thử riêng và **không** kết luận autoscaler phải sửa lỗi khi bị ResourceQuota từ chối tạo Pod.

Trong những bài thử lớn hơn, thay đổi **một biến mỗi lần**: replica count, requests, lượng Pod đồng thời, số Service hay tốc độ ghi API. Không tăng tất cả cùng lúc, vì rất khó phân biệt quota, scheduler, node allocator, API server và dịch vụ cloud nào đã đạt ngưỡng trước.

## 7. Dự báo tăng trưởng và quyết định cách mở rộng

### 7.1. Chuyển nhu cầu nghiệp vụ thành yêu cầu hạ tầng

Một bảng capacity planning có thể xuất phát từ lưu lượng hiện tại và mức tăng dự kiến. Ví dụ:

| Biến đầu vào | Giá trị minh họa | Cách dùng |
|---|---:|---|
| Lưu lượng đỉnh hiện tại | 600 request/s | Baseline từ load test hoặc telemetry |
| Tốc độ đỉnh mỗi Pod đáp ứng SLO | 150 request/s | Đo tại latency/error rate cho phép, không phải throughput tối đa khi lỗi |
| Hệ số tăng trưởng dự kiến | 1,5 lần | Kịch bản từ 600 lên 900 request/s |
| Số Pod cần để chịu tải mới | 6 Pod | `ceil(900 / 150)` |
| Số replica muốn chịu mất 1 Pod | 7 Pod | Để còn 6 Pod phục vụ khi một Pod lỗi; cần kiểm chứng tải lại khi failover |
| Requests mỗi Pod | 250m CPU, 256Mi RAM | Cần thiết cho lập lịch; điều chỉnh từ số đo có độ tin cậy |
| Nhu cầu requests cho 7 Pod | 1,75 vCPU; 1,75Gi RAM | Chưa tính rollout surge, nền tảng và headroom |

Với ví dụ này, **7 replica là mục tiêu minh họa**, không phải kết quả bảo đảm từ Kubernetes. Cần kiểm chứng rằng sáu replica còn lại thực sự duy trì SLO khi một Pod hoặc node mất, cùng với giới hạn DNS, connection pool, database và tốc độ autoscale. Nếu các Pod cùng nằm trên một node, mất node có thể làm mất nhiều hơn một replica.

Một cách diễn đạt ngân sách tối thiểu ở mức workload:

```text
replica_cho_lưu_lượng = ceil(RPS_đỉnh_dự_báo / RPS_mỗi_Pod_đáp_ứng_SLO)
replica_cần_chạy = replica_cho_lưu_lượng + replica_dự_phòng_theo_failure_domain
pod_slots_cần_chừa = replica_cần_chạy + pod_tăng_tạm_thời_do_rolling_update
```

Nếu mục tiêu là chịu mất nguyên một zone, `replica_dự_phòng_theo_failure_domain` không thể đơn giản là “+1”; phải tính số Pod lớn nhất có thể cùng mất ở zone đó, topology spread và capacity của zone còn lại. HPA cũng có độ trễ đo metric, ra quyết định và khởi chạy Pod; ngân sách dự phòng cần chịu được giai đoạn trước khi autoscaling có hiệu lực.

### 7.2. Chọn mở rộng theo điểm nghẽn thật

```mermaid
flowchart TD
    A["Workload không đạt SLO hoặc Pod không tăng được"] --> B{"Có Pod Pending / FailedCreate?"}
    B -->|Có| C{"Event báo quota?"}
    C -->|Có| D["Rà soát ResourceQuota, request, headroom rollout"]
    C -->|Không| E{"Scheduler báo thiếu capacity?"}
    E -->|Có| F["Kiểm tra node allocatable, pod slots, IP, volume; cân nhắc node autoscaler"]
    E -->|Không| G["Kiểm tra policy, image pull, CNI, CSI, webhook"]
    B -->|Không| H{"Pod Ready nhưng client lỗi/chậm?"}
    H -->|Có| I["Kiểm tra app, dependency, DNS, network, storage; xem API control plane khi rollout chậm"]
    H -->|Không| J["Kiểm tra metric, mục tiêu HPA, load test và quan sát theo thời gian"]
```

| Tình trạng | Thay đổi phù hợp | Khi nào không hiệu quả |
|---|---|---|
| Pod quá tải CPU trong khi node còn chỗ | Tối ưu app, tăng replicas qua HPA hoặc chủ động scale | Dependency/database mới là bottleneck |
| Pod Pending vì thiếu allocatable/pod slots | Điều chỉnh requests hoặc thêm node/node pool có capacity | Quota namespace chặn ngay từ admission |
| Hết Pod IP hoặc LB quota | Mở rộng subnet/IP pool, chỉnh CNI hoặc yêu cầu tăng quota cloud theo thiết kế | Chỉ thêm CPU/RAM cho node |
| API server chậm khi tạo hàng loạt Pod | Giảm churn, quan sát APF/webhook/etcd, nâng năng lực control plane theo nhà cung cấp | Chỉ thêm worker node |
| Quá nhiều Job/CRD/Events | Điều chỉnh concurrency, retention, controller và quy mô quan sát | Chỉ mở rộng frontend |
| Cluster tăng trưởng vượt giới hạn topology/tổ chức | Phân nhóm workload, tách cluster hoặc vùng failure domain có chủ đích | Tăng tất cả tài nguyên trên một cluster vô hạn |

Tách cluster làm giảm một phần blast radius và phân chia quota/vòng đời, nhưng đem lại chi phí vận hành: nhiều control plane, quản lý RBAC/policy, GitOps, networking, observability và dữ liệu xuyên cluster. Quyết định này cần dựa trên dữ liệu về giới hạn thực tế, rủi ro và yêu cầu tổ chức.

### 7.3. Kế hoạch thu thập số liệu theo thời gian

Một lần `kubectl top` không đủ cho dự báo. Nên lưu biểu đồ 7 ngày, 30 ngày và giai đoạn tải đỉnh theo chu kỳ nghiệp vụ, với:

- CPU/RAM **requests**, **limits**, usage và hiệu năng thực tế; so sánh theo namespace, workload và node pool.
- Số Pod active/ready/pending, thời gian schedule, thời gian khởi động, số lần OOM/eviction, tỷ lệ rollout thất bại.
- Số Node Ready/allocatable, số Pod slots trống, IP pool còn lại theo subnet/CNI, số volume còn gắn thêm được.
- Tổng số object theo kind và tốc độ create/update/delete, API request theo client và verb, thời gian xử lý webhook, API `429`/`5xx`.
- DNS query latency/error, network drops, service endpoint churn, LB provisioning time, throughput và latency storage.
- Dự báo ngân sách theo tăng trưởng, đỉnh, chi phí, reserve cho N-1 node/zone và thời gian cần thiết để nhà cung cấp cấp thêm quota.

Ví dụ PromQL **minh họa**, chỉ dùng khi có kube-state-metrics phát đúng các metric/nhãn này:

```promql
# Tỷ lệ CPU requests trên tổng node allocatable.
sum(kube_pod_container_resource_requests{resource="cpu",unit="core"})
/
sum(kube_node_status_allocatable{resource="cpu",unit="core"})
```

Metric hoặc nhãn có thể thay đổi theo bản kube-state-metrics và pipeline scrape. Đây là tỷ lệ requests/allocatable ở phạm vi các series được thu thập, **không** phải CPU utilization và cũng không đảm bảo từng node còn khối tài nguyên đủ để schedule Pod mới. Nếu nguồn chỉ scrape một số namespace/node, mẫu số và tử số có thể không cùng phạm vi.

## 8. Chẩn đoán khi cluster không tăng được quy mô

Sử dụng tín hiệu gần điểm lỗi nhất. Không bắt đầu bằng việc tăng quota hoặc tăng kích thước node nếu chưa biết thành phần nào từ chối yêu cầu.

| Triệu chứng | Kiểm tra đầu tiên | Nguyên nhân có thể | Hành động kiểm soát |
|---|---|---|---|
| Deployment desired 12 nhưng Ready 8 | `kubectl describe deploy`, `get rs`, Events, quota | Quota Pod/requests, Pod chưa Ready, rollout blocked | Xử lý đúng loại giới hạn; tránh ép xóa Pod đang phục vụ |
| `FailedCreate: exceeded quota` | `describe resourcequota`, tính `hard - used` | Namespace hết ngân sách cho Pod hoặc tài nguyên | Xem quyền ưu tiên, giảm requests không hợp lý hoặc đề xuất tăng quota có capacity đi kèm |
| Pod `Pending: Insufficient cpu/memory` | `describe pod`, `describe node`, requests | Scheduler không thấy node đủ điều kiện | Thêm capacity, giảm requests dư thừa theo số đo, rà soát affinity |
| `Too many pods` hoặc không cấp được Pod IP | Node `allocatable.pods`, CNI logs, pool IP | Vượt Pod slots, subnet/IP hoặc quota giao diện mạng | Điều chỉnh node pool/CNI/subnet có kiểm soát |
| PVC `Pending` / `FailedAttachVolume` | `describe pvc`, Events, CSI | Thiếu storage class/capacity, volume attachment limit | Bổ sung capacity, điều chỉnh placement hoặc yêu cầu quota storage |
| Service tạo được nhưng LB `Pending` | `describe service`, cloud controller logs | Hết IP public, LB quota hoặc sai cấu hình | Xin quota/tài nguyên mạng, kiểm tra provider và annotations |
| DNS lookup timeout | CoreDNS logs/metrics, CoreDNS replicas, network policy | DNS quá tải, upstream DNS lỗi hoặc policy chặn | Giảm truy vấn lặp, scale/tối ưu DNS đúng mức, kiểm tra kết nối |
| API `429`, `5xx`, request latency tăng | API metrics, APF queues, webhook/etcd latency | API bị burst, request xếp hàng, webhook/etcd chậm | Xác định client gây tải, giảm churn, khắc phục thành phần nghẽn |
| Pod được schedule rất chậm | Scheduler metrics, `Pending` reasons, Node conditions | Queue lớn, plugin scheduling nặng, quá nhiều ràng buộc | Kiểm tra queue, policy scheduling, node capacity/topology |
| HPA báo desired cao nhưng Pod không tăng | `describe hpa`, Deployment/ReplicaSet Events | Quota, node capacity, metric lỗi, maxReplicas hoặc policy | Kiểm tra từng lớp thay vì ép HPA vượt giới hạn |

### 8.1. Chuỗi kiểm tra ngắn khi Deployment không đạt số replica

```bash
NS="namespace-can-kiem-tra"
DEPLOY="deployment-can-kiem-tra"

kubectl -n "$NS" get deployment "$DEPLOY" -o wide
kubectl -n "$NS" describe deployment "$DEPLOY"
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" describe resourcequota
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

Nếu Pod đã tạo nhưng Pending, chọn **một Pod cụ thể** từ `get pods` rồi xem:

```bash
POD="pod-pending-can-kiem-tra"
kubectl -n "$NS" describe pod "$POD"
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods
```

Đọc dòng `Events` của Pod để phân biệt thiếu tài nguyên, node selector/taint, PVC hay lỗi admission. Nếu Deployment không tạo được Pod mới, sự kiện thường nằm ở **ReplicaSet/Deployment**, không nằm trên một Pod chưa từng tồn tại.

### 8.2. Chuỗi kiểm tra khi API/control plane chậm

1. Xác định **tác động quan sát được**: request API p95 tăng, rollout dài hơn, Pod schedule chậm hay người dùng cuối gặp lỗi HTTP? Các triệu chứng này không đồng nghĩa.
2. Kiểm tra API `429`/`5xx`, request rate theo client/verb, APF queue và thời điểm thay đổi controller hoặc workload.
3. Đối chiếu admission webhook latency/error, etcd storage/IO, scheduler queue và controller workqueue.
4. Xác định giải pháp có thể quay lui: giảm batch concurrency, sửa controller phát request vòng lặp, giới hạn tốc độ của job/CI, tăng năng lực theo cơ chế được hỗ trợ.
5. Đo lại trước/sau bằng cùng cửa sổ và loại traffic; ghi nhận thay đổi độ trễ, số request lỗi, thời gian converge và backlog.

Trên managed control plane, không có quyền vào etcd/kube-apiserver Pods là tình huống bình thường. Dùng metrics và log do provider cung cấp hoặc mở support case với các mốc thời gian, request ID và bằng chứng đã thu thập.

## 9. Quy trình thay đổi capacity an toàn

Một đề xuất mở rộng nên đi qua các bước tuần tự:

1. **Định nghĩa SLO và failure domain:** Ví dụ thời gian tạo Pod, API p99, số request lỗi, khả năng chịu mất một worker hoặc zone.
2. **Chốt baseline:** Tổng allocatable/requests, usage theo thời gian, Pod slots, IP, storage, object count, control plane metrics và quota hiện hành.
3. **Lập dự báo:** Traffic peak, tốc độ tăng object, HPA max, rollout surge, N-1 node/zone và thời gian scale-out.
4. **Xác nhận ràng buộc:** RBAC, ResourceQuota, LimitRange, PDB, affinity, subnet/IP, cloud quotas, chi phí và giới hạn chính thức của phiên bản/provider.
5. **Thay đổi theo đợt nhỏ:** Bắt đầu ở môi trường staging, lưu manifest bằng GitOps/IaC nếu quy trình tổ chức yêu cầu; giữ cách quay lui rõ ràng.
6. **Quan sát cả thời gian chuyển tiếp:** Không chỉ nhìn trạng thái sau khi ổn định; đo API latency, Pod Ready, request error, scheduling time và tiến độ rollout.
7. **Ghi nhận quyết định:** Ai thay đổi, vì sao, khi nào dừng tăng, cách rollback, kết quả so với mục tiêu và ngưỡng cảnh báo cho lần tăng trưởng kế tiếp.

**Ví dụ ngưỡng cảnh báo** cần điều chỉnh theo SLO riêng của cluster:

| Cảnh báo | Ý nghĩa vận hành | Phản ứng gợi ý |
|---|---|---|
| CPU requests / allocatable tăng liên tục và gần ngưỡng reserve đã cam kết | Sắp thiếu năng lực đặt Pod/failover | Dự báo ngày hết dư địa; thêm capacity trước cao điểm |
| Pod Pending tồn tại lâu với lý do `Insufficient` | Có workload không đặt được | Phân nhóm theo node pool, requests và autoscaler |
| ResourceQuota `used` gần `hard` | Sắp bị từ chối tạo object | Xác định nhu cầu thực, thêm quota có ngân sách vật lý |
| API `429`/`5xx` hoặc p99 vượt SLO | Điều khiển cluster suy giảm | Xem client burst, APF, webhook, etcd; thực hiện runbook control plane |
| Pod/IP/volume attachment slots gần hết | CPU còn nhưng tài nguyên phụ trợ sắp cạn | Đặt kế hoạch subnet/CNI/CSI/instance thay vì chỉ tăng CPU |

Không có một ngưỡng % cố định áp dụng mọi loại cluster: cluster có workload stateful, startup chậm hoặc mức yêu cầu N-1 zone phải dành reserve khác với cluster batch có thể trì hoãn.

### 9.1. Những sai lầm nên tránh

- **Tính requests = usage:** Nếu Pod đang dùng 50m CPU nhưng request 500m, scheduler vẫn xem 500m là nhu cầu đặt chỗ; phải điều chỉnh requests dựa trên dữ liệu đủ dài và SLO, không đo một mẫu rồi giảm ngay.
- **Coi quota là sức chứa đã cấp:** Team có quota 20 CPU không có nghĩa cluster vật lý còn 20 CPU trống; nhiều namespace có thể được cấp quota vượt tổng sức chứa.
- **Chỉ nhìn CPU/RAM:** Pod slots, IP, storage, topology, network và API throughput cũng có thể là nút nghẽn đầu tiên.
- **Giả định HPA tự giải quyết mọi quá tải:** HPA yêu cầu replica; việc tạo Pod vẫn phụ thuộc admission, scheduler, node provisioner và khả năng backend chịu tăng tải.
- **Bỏ quên rollout surge và PDB:** Đủ chỗ cho steady state nhưng thiếu chỗ cho RollingUpdate hoặc drain là cách làm upgrade bị kẹt.
- **Tăng số replica control plane/etcd tùy tiện:** Thao tác này khác nhau giữa self-managed và managed cluster, có thể làm tăng chi phí quorum, latency hoặc rủi ro vận hành.
- **Dùng một “giới hạn Kubernetes tối đa” chung:** Giới hạn được hỗ trợ phụ thuộc phiên bản, kiến trúc, provider/CNI/CSI, dải IP và bài kiểm thử quy mô của chính môi trường đó.

## 10. Câu hỏi tự kiểm tra

1. Một cụm còn 30% CPU usage nhưng tất cả Pod mới đều Pending với `Insufficient cpu`. Hãy giải thích bằng `requests`, `allocatable` và phân bố tài nguyên theo node.
2. Vì sao tổng `ResourceQuota.requests.cpu` của các namespace có thể lớn hơn tổng node allocatable? Cần điều kiện gì nếu muốn cam kết tài nguyên cho từng team?
3. Deployment có 6 Pod Ready, quota `pods: 6` và `maxSurge: 1`. Điều gì có thể xảy ra khi cập nhật image với `maxUnavailable: 0`?
4. Trong lab, vì sao `kubectl scale --replicas=7` có thể thành công nhưng Pod thứ bảy không được tạo? Sự kiện lỗi nằm ở đâu?
5. Khi tăng node mà `FailedCreatePodSandBox` liên quan địa chỉ IP vẫn xảy ra, những lớp nào cần kiểm tra trước khi tăng CPU/RAM?
6. Hai cụm có số Pod bằng nhau nhưng cụm A tạo/xóa hàng nghìn Job mỗi phút, còn cụm B ổn định. Cụm nào có khả năng tạo tải API/etcd lớn hơn và cần đo metric nào?
7. Tại sao tăng node autoscaler không khắc phục được quota namespace, API server bị `429` hoặc admission webhook timeout?
8. Nếu yêu cầu chịu mất một zone, vì sao phép tính “replica cho traffic + 1” có thể thiếu an toàn?

**Kết quả mong đợi:** Người học có thể thu thập baseline, tính headroom theo cả requests và failure domain, phân biệt chính sách quota với giới hạn vật lý/điều khiển, chẩn đoán nút nghẽn bằng sự kiện và metrics, thực hành tình huống chạm quota rồi hoàn nguyên. Khả năng tăng trưởng của Kubernetes là bài toán phối hợp giữa **workload, scheduler, node, control plane và dịch vụ nền**, cần được chứng minh bằng SLO và dữ liệu đo trong môi trường thực tế.
