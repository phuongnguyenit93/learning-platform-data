# Theo dõi trạng thái cluster, node, workload và ứng dụng theo các lớp

## Mục tiêu bài học

Một Deployment có thể hiển thị `READY 3/3` nhưng người dùng vẫn nhận HTTP 500. Ngược lại, một API trả lời bình thường trong vài phút dù một Node đã `NotReady`, bởi các Pod còn lại vẫn phục vụ lưu lượng. Hai ví dụ này cho thấy một tín hiệu **không đủ đại diện cho sức khỏe toàn hệ thống**. Quan sát Kubernetes cần kết hợp trạng thái của **cluster/control plane, node, workload và ứng dụng**, sau đó liên hệ với trải nghiệm người dùng, phụ thuộc bên ngoài và mục tiêu dịch vụ.

Bài thuộc chương **Quan sát hệ thống** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong phạm vi học điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling, ta cần biết **xem trạng thái mong muốn ở Kubernetes API, xem trạng thái quan sát được ở controller/runtime và đo hành vi thật của ứng dụng**. Mục tiêu không phải dựng một dashboard thật nhiều màu, mà là tìm đúng tín hiệu, phát hiện thay đổi, khoanh vùng nguyên nhân và xác minh phục hồi an toàn.

Sau khi hoàn thành, bạn có thể:

1. Giải thích mô hình quan sát **bốn lớp**: cluster/control plane, node/runtime, workload/Kubernetes objects và ứng dụng/người dùng; nhận diện ranh giới và tín hiệu giao nhau.
2. Phân biệt **metrics, logs, traces, Kubernetes Events, audit records và profiles**; biết mỗi tín hiệu trả lời loại câu hỏi nào và giới hạn retention/sampling của nó.
3. Đọc `NodeConditions`, `Capacity/Allocatable`, resource requests, usage, taints và Node Leases mà không nhầm một Node có CPU thấp với Node đủ capacity cho workload.
4. Theo dõi `PodPhase`, Pod conditions, container states, `restartCount`, `lastState`, exit codes, `OOMKilled`, readiness/liveness/startup probes và Events.
5. Đọc tình trạng Deployment, ReplicaSet, StatefulSet, DaemonSet, Job, CronJob, HPA, Service/EndpointSlice, PVC/CSI và network/DNS theo **chuỗi phụ thuộc**.
6. Dùng các lệnh `kubectl get/describe/logs/events/top/rollout` đúng namespace, context, container và cửa sổ thời gian; hiểu khi nào `kubectl top` không khả dụng.
7. Phân biệt Metrics Server, kube-state-metrics, kubelet/cAdvisor, node exporter, Prometheus, OpenTelemetry, log pipeline và tracing backend.
8. Thiết kế SLI/SLO phù hợp dịch vụ, đo **latency, traffic, errors, saturation**, các phương pháp RED/USE và cảnh báo ưu tiên người dùng bị ảnh hưởng.
9. Dùng PromQL mẫu để quan sát requests, resource usage, lỗi ứng dụng, restart và latency histogram, đồng thời tránh kết luận sai từ thiếu dữ liệu hoặc độ trễ scrape.
10. Thực hành một lab kind cô lập: triển khai ứng dụng demo có `/healthz`, `/readyz`, `/metrics`, structured logs, kiểm tra API state và sinh response 503 có chủ đích để đối chiếu trạng thái Kubernetes với SLI.
11. Chẩn đoán theo lớp từ triệu chứng → xác nhận phạm vi → kiểm tra bằng chứng → giả thuyết → hành động có giới hạn → xác minh hồi phục, có runbook và rollback.
12. Nhận diện rủi ro quyền truy cập, cardinality, chi phí lưu trữ, thông tin nhạy cảm và các lỗi observability thường gặp.

**Nguyên tắc an toàn:** Các lệnh thăm dò production trong bài chủ yếu **read-only**; không chạy stress test, drain Node, xóa Pod/PVC hay thay Prometheus configuration trên cluster dùng chung chỉ để tạo biểu đồ. Lab sử dụng cluster kind và namespace thuộc riêng người học, không dùng dữ liệu nhạy cảm. Khi thiếu RBAC hoặc metrics backend, ghi nhận đúng giới hạn quan sát thay vì xin quyền cluster-admin không cần thiết.

## 1. Vì sao phải quan sát Kubernetes theo các lớp?

### 1.1. Một hệ thống có nhiều trạng thái đúng cùng lúc

Giả sử:

```text
Control plane:  API server đáp ứng
Node:           3/3 Ready
Deployment:     4/4 Ready
Service:        có EndpointSlices và endpoints
Application:    20% HTTP 500 khi gọi database
User:           không hoàn thành giao dịch
```

Từ góc nhìn API Kubernetes, nhiều đối tượng đang trong trạng thái **Ready**, nhưng yêu cầu nghiệp vụ vẫn thất bại. Không thể kết luận “hệ thống khỏe” chỉ từ `kubectl get pods`.

Ngược lại:

```text
Control plane:  API server có lỗi tạm thời
Node:           một worker NotReady
Deployment:     vẫn có 3 replicas trên workers khác
Application:    99.99% requests thành công trong cửa sổ đo
User:           chưa thấy gián đoạn
```

Đó vẫn là **rủi ro hạ tầng nghiêm trọng** cần xử lý, nhưng mức ưu tiên và thông báo sự cố phải dựa trên cả **tác động người dùng** lẫn **khả năng chịu lỗi còn lại**.

### 1.2. Mô hình bốn lớp chính

**Lớp 1 — Cluster/control plane:** Kubernetes API server, scheduler, controller managers, etcd và khả năng điều phối trạng thái mong muốn. Câu hỏi: các yêu cầu có được chấp nhận, điều khiển và lưu trạng thái không?

**Lớp 2 — Node/runtime:** kubelet, container runtime, Node condition, OS, filesystem, CPU/memory, network interfaces và cơ sở hạ tầng máy ảo/host. Câu hỏi: Node có đủ sức chạy Pod và duy trì tiến trình không?

**Lớp 3 — Workload/Kubernetes objects:** Deployment/ReplicaSet/StatefulSet/Job, Pod conditions, HPA, Service/EndpointSlice, PVC/PV/CSI, CNI/DNS. Câu hỏi: các controller đã tạo và kết nối đúng số lượng workload theo spec chưa?

**Lớp 4 — Application/user experience:** HTTP/gRPC requests, nghiệp vụ, DB queries, dependencies, latency, error rate, queue lag, SLI/SLO và distributed traces. Câu hỏi: **dịch vụ có phục vụ đúng, nhanh và đủ tin cậy với người sử dụng không?**

### 1.3. Sơ đồ phụ thuộc

```mermaid
flowchart TB
    U["Người dùng / synthetic probe"] --> APP["Ứng dụng<br/>success, latency, traffic"]
    APP --> W["Workload<br/>Deployment, Pods, probes, Service"]
    W --> N["Nodes<br/>kubelet, CRI, CPU/RAM/disk/network"]
    N --> CP["Control plane<br/>apiserver, scheduler, controllers, etcd"]
    W --> D["Dependencies<br/>DNS, CNI, CSI, DB, queues"]
    APP --> D
    CP -.-> W
    CP -.-> N
```

Mũi tên mô tả **liên hệ vận hành**, không phải đồ thị gói tin hay thứ tự bắt buộc khi xử lý một HTTP request. Một application request thông thường **không phải** đi qua Kubernetes API server. Vì vậy lỗi control plane có thể xảy ra mà lưu lượng Service tới Pods đang chạy vẫn tiếp tục.

### 1.4. Từ desired state sang observed state

Kubernetes dựa trên cơ chế đối soát: trong spec người dùng nêu **muốn gì**, controller/kubelet ghi **đã quan sát gì** ở status.

Ví dụ Deployment:

```yaml
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 2
  availableReplicas: 2
  updatedReplicas: 3
```

Đây là dữ liệu minh họa. Ý nghĩa:

- `spec.replicas=3`: mong muốn ba Pod replicas.
- `status.updatedReplicas=3`: số Pod mới theo template revision đã được tính trong status.
- `status.readyReplicas=2`: chỉ hai Pods thỏa readiness.
- `status.availableReplicas=2`: chỉ hai Pods thỏa điều kiện available, có thể bị ảnh hưởng bởi `minReadySeconds`.

**Đừng suy** ba replicas được cập nhật đồng nghĩa ba Pods đang phục vụ. Cần kiểm tra Pod conditions, Service endpoints và request metrics để biết tình trạng thực tế.

### 1.5. Status có thể trễ và có thể không đầy đủ

API status được cập nhật bất đồng bộ. Các tình huống:

- `metadata.generation` đã tăng, nhưng `status.observedGeneration` còn nhỏ: controller **chưa quan sát/xử lý** spec mới theo điều kiện của resource đó.
- Kubelet chưa gửi heartbeat/Node Lease, Node condition có thể bị chuyển `Unknown` sau timeout.
- Metrics scraper chưa lấy sample mới, biểu đồ đang hiển thị giá trị cũ.
- Log pipeline bị trễ hoặc drop, trace bị sampling nên không thấy request cụ thể.

Một bảng tổng hợp phải nêu **timestamp, nguồn, đơn vị và mức độ tin cậy**, không chỉ màu xanh/đỏ.

### 1.6. Một “healthy cluster” không có nghĩa “healthy business”

Ví dụ một checkout API có:

- Deployment 5/5 Available.
- Node Ready và CPU thấp.
- Service EndpointSlice có đủ endpoints.
- 15% checkout request thất bại do payment gateway timeouts.

Người dùng vẫn không thanh toán được. Thứ tự quan sát nên là:

1. Xác nhận **tỷ lệ thành công** checkout giảm.
2. Tách theo endpoint/operation, version, zone và dependency.
3. Dùng traces/logs xác minh bước gọi payment gateway chậm/lỗi.
4. Kiểm tra workload, Node, DNS/network xem có dấu hiệu hạ tầng gây lỗi hay không.

**Đừng ép mọi incident vào Node/Pod** chỉ vì chương trình đang chạy trên Kubernetes.

## 2. Các tín hiệu observability: metrics, logs, traces, Events

### 2.1. Metrics: biến số đo theo thời gian

**Metrics** là các chuỗi số theo timestamp và labels:

```text
http_requests_total{service="checkout",code="200"} 10452
http_requests_total{service="checkout",code="500"} 152
container_memory_working_set_bytes{pod="checkout-abc"} 73400320
```

Các giá trị trên chỉ để minh họa, không phải số liệu từ cluster nào. Chúng hỗ trợ đo:

- Lưu lượng, error rate, throughput.
- Latency p50/p95/p99 từ histogram phù hợp.
- CPU/memory, disk I/O, filesystem và network.
- Replicas, trạng thái readiness, restart counts.
- SLO/error budget và alert thresholds.

Một metric không thể luôn cho biết **vì sao** request lỗi; cần thêm logs/traces và điều kiện của dependencies.

### 2.2. Logs: bản ghi sự kiện của tiến trình

**Logs** là sự kiện riêng lẻ được process/runtime ghi:

```json
{"timestamp":"2026-11-29T04:17:01Z","level":"ERROR","service":"checkout","request_id":"demo-r1","event":"payment_failed","error_type":"gateway_timeout","duration_ms":1302}
```

Ví dụ đã dùng giá trị giả. Logs phù hợp để biết:

- Request/action cụ thể đã xử lý ở bước nào.
- Exceptions, stack traces, error types.
- Config/version/feature flag khi được log an toàn.
- Context liên quan giữa app và dependencies.

Nhược điểm: có thể rất nhiều, không đầy đủ nếu process chết trước flush, có thể lộ dữ liệu nhạy cảm và cần index/retention policy.

### 2.3. Traces: đường đi của một yêu cầu

Distributed trace theo dõi các **spans** trong một giao dịch:

```text
Trace T-123
  frontend GET /checkout       1.45 s
  ├─ cart-service              0.06 s
  ├─ inventory-service         0.09 s
  └─ payment-service           1.29 s
       └─ external gateway     1.21 s  timeout
```

Trace giúp xác định bước nào tạo latency hoặc lỗi **theo đường nhân quả** tốt hơn một dashboard chung. Nó vẫn có giới hạn: sampling, propagation breaks, spans thiếu instrumentation, clock skew và attribution.

**Một Pod Ready không chứng minh dependency span khỏe**. Kết nối traces với service/namespace/pod/version giúp khoanh vùng.

### 2.4. Kubernetes Events: ghi nhận điều kiện điều phối

Các Events thường cho biết:

```text
Scheduled
Pulling / Pulled
Created / Started
Unhealthy
BackOff
FailedScheduling
FailedMount
Killing
```

Events là dữ liệu **trạng thái chuyển đổi/hoạt động của Kubernetes controllers/kubelet**. Chúng có thể bị tổng hợp/rate limited và có retention ngắn, không phải kho audit hoặc log ứng dụng bền vững.

Ví dụ:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp
```

Khi không thấy Event, **không khẳng định một sự kiện đã không xảy ra**: Events có thể bị hết TTL, API rate limit, collector chưa lấy được hoặc RBAC không cho xem.

### 2.5. Kubernetes audit records là tín hiệu khác

API server audit records trả lời:

> Ai đã gửi yêu cầu API nào, tới object nào, khi nào, với kết quả gì?

Ví dụ: ai cập nhật Deployment, sửa RBAC, xóa PVC hoặc thay Namespace label. Audit giúp phân tích **thay đổi quản trị và an ninh**, khác với log stdout/stderr của app và Kubernetes Events.

API audit thường được đội platform/cloud provider quản lý; nhiều người dùng namespace **không thể tự đọc**. Việc không có quyền audit không phải lý do xin cluster-admin để điều tra một lỗi HTTP thông thường.

### 2.6. Continuous profiling và crash data

Profiles (CPU/heap/allocations/locks) có thể chỉ ra hàm nào tiêu tốn tài nguyên, còn heap dumps/core dumps giúp debug sâu. Nhưng:

- Có thể chứa credentials, user data và object contents.
- Có overhead và tác động hiệu năng.
- Cần toolchain/permission tương ứng.
- Không nên bật runtime profiling toàn production không có phê duyệt.

Đối với bài cơ bản, metrics/logs/traces/Events là nền tảng; profiles dùng khi có **giả thuyết rõ** và chính sách bảo vệ dữ liệu.

### 2.7. Bảng chọn tín hiệu

| Câu hỏi | Tín hiệu ưu tiên | Tín hiệu bổ sung |
|---|---|---|
| Người dùng có gặp lỗi tăng? | Error-rate metric/SLI | Logs theo request, traces |
| Endpoint nào chậm? | Latency histogram theo route | Trace spans, DB metrics |
| Vì sao Pod Pending? | Pod Events/describe | Scheduler logs và Node capacity |
| Vì sao container restart? | LastState/restartCount | Previous logs, kubelet Events, memory |
| Node có thiếu RAM? | Node memory metrics/conditions | Process/containers breakdown |
| Ai đổi image lúc xảy ra lỗi? | API audit/change record | Deployment history, GitOps revisions |
| Service có backend nào Ready? | EndpointSlice + Pod Ready | CNI/DNS probe, request metrics |
| Volume mount chậm/lỗi? | Pod FailedMount events | CSI logs/storage metrics |
| API server có đang chậm? | API server request latency/error metrics | etcd/control plane metrics |
| DB timeout do mạng hay DB? | Traces + dependency metrics | Network/DNS, app logs |

**Không chọn một tín hiệu duy nhất cho mọi loại sự cố.** Câu hỏi vận hành quyết định loại dữ liệu phải lấy.

## 3. Quan sát lớp cluster và control plane

### 3.1. Những thành phần cần hiểu

Ở cluster tự quản lý, người vận hành có thể quan sát:

- **kube-apiserver:** phục vụ các API requests, authentication/authorization/admission và đọc/ghi trạng thái.
- **etcd:** kho trạng thái nhất quán được API server sử dụng; latency, quorum, dung lượng, compaction/defragmentation có quy trình riêng.
- **kube-scheduler:** chọn Node cho Pod chưa được gán dựa trên constraints/capacity.
- **kube-controller-manager:** chứa các controller reconcile desired/observed state.
- **Cloud controller manager** nếu cluster dùng cloud integration; cấp phát Node/LoadBalancer và một số chức năng provider-specific.
- **CoreDNS và add-ons:** tuy không đồng nhất với control plane core, chúng ảnh hưởng name resolution và hoạt động của workloads.

Trên managed Kubernetes, provider có thể **ẩn Pods/metrics/control plane logs** hoặc xuất chúng qua cloud service riêng. Không thể giả định bạn sẽ thấy kube-apiserver/etcd trong `kubectl -n kube-system get pods`.

### 3.2. Cluster liveness khác khả năng thao tác API

Lệnh nhanh:

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> \
  cluster-info

kubectl --context <APPROVED_CONTEXT> \
  get --raw='/readyz'
```

**Diễn giải:**

- `cluster-info` kiểm tra endpoint thông tin kết nối, nhưng không chứng minh tất cả controllers và workloads khỏe.
- `/readyz` phản ánh readiness checks của API server ở thời điểm gọi, không đo độ sẵn sàng người dùng cuối.
- Nếu `get --raw` bị `Forbidden`, có thể là thiếu RBAC/non-resource URL permission; không khẳng định control plane down.
- Nếu TLS/connection timeout, cần phân biệt kubeconfig/context sai, local DNS/proxy/VPN, network hoặc API server thực sự lỗi.

**Không dùng `kubectl get --raw='/metrics'` trên production chỉ để xem dữ liệu thô khi không có quyền hoặc metric có chứa labels nhạy cảm.** Dùng hệ thống metrics được platform vận hành.

### 3.3. Câu hỏi cho kube-apiserver

Các tín hiệu quan trọng:

1. **Availability:** tỷ lệ requests thành công, lỗi 5xx, admission failures và tình trạng quá tải.
2. **Latency:** phân bố độ trễ request theo verb/resource/subresource; phân biệt p50 với p99.
3. **Traffic:** số requests/giây theo method, resource và client khi available.
4. **Saturation:** inflight requests, API Priority and Fairness (APF) queues, flow-control drops/rejections, CPU/memory/network của control plane.
5. **Health:** readiness/liveness checks và lỗi kết nối etcd.
6. **Audit/change correlation:** thay đổi AdmissionPolicy, RBAC, CRDs, webhook configurations.

Một metrics backend có thể cung cấp các chuỗi như `apiserver_request_total` hoặc latency histograms, nhưng **tên metric/labels có thể thay đổi theo release và provider**. Kiểm tra chính metric exposition, recording rules và dashboard đang được hỗ trợ.

### 3.4. Scheduler: Pod Pending có thật do scheduling?

Nếu nhiều Pods Pending:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <PENDING_POD>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp
```

Tìm `FailedScheduling`, ví dụ:

```text
0/3 nodes are available: 2 Insufficient memory, 1 node(s) had untolerated taint
```

Đó là **bằng chứng scheduler không tìm thấy Node phù hợp** theo constraints ở thời điểm đó. Pod Pending cũng có thể do volume binding hay image setup; không gán mọi Pending cho scheduler nếu `spec.nodeName` đã có Node hoặc Events đang chỉ lỗi khác.

Kiểm tra cùng:

- `requests` CPU/memory/ephemeral storage và tài nguyên đặc biệt.
- nodeSelector/affinity/anti-affinity, topologySpreadConstraints.
- taints/tolerations và Node readiness.
- PVC volume topology, storage capacity.
- Pod density/node allocatable.
- CA/Karpenter provisioning decisions nếu cluster dùng.

**Không xóa taint hoặc đổi hard affinity thành preferred trong production chỉ để Pod hết Pending.** Ràng buộc có thể bảo vệ tính sẵn sàng, dữ liệu hoặc isolation.

### 3.5. Controller lag và observedGeneration

Để đánh giá controller đã nhận spec mới chưa, xem:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment <DEPLOYMENT_NAME> -o yaml
```

Chú ý:

```text
metadata.generation = 12
status.observedGeneration = 11
```

Đây là dấu hiệu controller status chưa phản ánh spec generation 12 tại thời điểm đọc. Tuy nhiên, không phải mọi resource có cùng field/semantics, và trạng thái có độ trễ tự nhiên. **Đánh giá theo cửa sổ thời gian và workload conditions**, không alert tức thì mỗi lần generation vượt observedGeneration vài giây.

### 3.6. etcd: phụ thuộc sống còn nhưng không truy cập tùy ý

etcd là kho trạng thái của control plane. Tín hiệu cần platform quan sát:

- Member/quorum health và leader changes.
- Backend commit/WAL fsync latency.
- Disk capacity/fragmentation và free space.
- Network latency giữa etcd members.
- Request timeouts, storage errors và snapshot/restore readiness.

Trong managed services, bạn có thể chỉ thấy tổng hợp qua provider metrics/support. **Không chạy `etcdctl snapshot restore`, defrag hoặc chỉnh quorum trên cluster production chỉ vì một dashboard báo chậm**. Đây là thao tác có rủi ro cao, cần runbook platform riêng.

### 3.7. API availability không đồng nghĩa workload availability

Trong một control-plane partition ngắn, các Pod đã chạy vẫn có thể phục vụ qua dataplane, còn:

- New Pods không được schedule.
- Controllers không reconcile thay đổi.
- `kubectl apply`/HPA/controller updates bị ảnh hưởng.
- Node status thông báo chậm hoặc unknown.

Phải có hai nhóm alert riêng:

1. **Control-plane health:** để bảo vệ khả năng điều phối/khôi phục.
2. **Service SLO:** để đo tác động giao dịch và người dùng.

Một alert “API server down” nghiêm trọng nhưng **không tự chứng minh checkout error rate đang cao**; và checkout 5xx tăng có thể do DB dù API server hoàn toàn khỏe.

### 3.8. Điều kiện thay đổi cluster-wide

Khi thấy latency API tăng đột ngột, đối chiếu với:

- Số Controllers/operators vừa được cài đặt hoặc nâng version.
- Webhook timeouts, admission policies mới, API Priority and Fairness queues.
- CRD update/list/watch load.
- Event storm hoặc Pod churn do deployment/health checks.
- Cloud control plane limits và maintenance events.

**Chỉ xem dashboard không đủ kết luận**; cần audit/change log, metrics theo resource/verb và thời điểm trước/sau thay đổi.

## 4. Quan sát lớp Node, kubelet và container runtime

### 4.1. Phân biệt Capacity, Allocatable, Requests và Usage

Một Node có:

```text
Capacity CPU:               4 vCPU
Allocatable CPU:            3800m
Tổng Pod CPU requests:      3300m
CPU usage tức thời:         700m
```

Các giá trị này **không mâu thuẫn**:

- `Capacity`: tài nguyên vật lý/ảo Node báo có.
- `Allocatable`: phần Node có thể dành cho Pods sau khi trừ lượng dự trữ/eviction constraints theo kubelet/platform.
- **Requests**: số scheduler tính khi quyết định Pod có fit Node không.
- **Usage**: lượng dùng thực đo theo khoảng thời gian/sample, không phải cam kết năng lực cho Pod mới.

CPU usage 700m không có nghĩa scheduler có thể nhận Pod request 2000m: theo requests, Node chỉ còn 500m allocatable trừ phần đã request. Thêm Pod quá lớn có thể Pending dù biểu đồ CPU còn thấp.

### 4.2. Lệnh đọc Node inventory

```bash
kubectl --context <APPROVED_CONTEXT> \
  get nodes -o wide

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get node <NODE_NAME> -o yaml
```

Đọc:

- `metadata.labels` và `spec.taints`.
- `spec.unschedulable`: Node có đang cordon không?
- `status.conditions` và thời gian cập nhật.
- `status.capacity`, `status.allocatable`.
- Phần **Allocated resources** của `describe node`: requests/limits tổng hợp.
- Non-terminated Pods trên Node và các namespace liên quan.

**Không coi `SchedulingDisabled` đồng nghĩa `NotReady`.** Một Node Ready nhưng cordoned không được scheduler chọn cho Pod mới theo thông lệ, nhưng các Pod đang chạy có thể tiếp tục phục vụ.

### 4.3. Những Node Conditions thường gặp

| Condition | `True` thường có ý nghĩa | Điều cần làm |
|---|---|---|
| `Ready` | Kubelet/Node có thể được coi Ready | Kiểm tra thật trạng thái Pod/runtime và network |
| `MemoryPressure` | Node chịu áp lực memory | Xem usage/evictions và container OOM |
| `DiskPressure` | Node chịu áp lực disk hoặc filesystem theo kubelet | Xem ephemeral storage, image/container logs, inode |
| `PIDPressure` | Áp lực số process IDs | Xem Pod churn/process leak và Node limits |
| `NetworkUnavailable` | Network chưa sẵn theo Node/network integration | Xem CNI/Node network và route |

Đối với `Ready=False/Unknown`, xem taints `node.kubernetes.io/not-ready`/`unreachable`, kubelet heartbeat và provider events. Condition `Unknown` thường là **mất khả năng quan sát Node** theo timeout, không chứng minh máy ảo đã bị xóa.

### 4.4. Node Lease và heartbeat

Kubernetes có cơ chế Lease cho Node heartbeats bên cạnh cập nhật NodeStatus:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get leases -n kube-node-lease

kubectl --context <APPROVED_CONTEXT> \
  get lease <NODE_NAME> -n kube-node-lease -o yaml
```

**Chỉ chạy nếu RBAC cho phép.** Thời điểm `renewTime` giúp đánh giá lần cập nhật gần nhất; nhưng cần hiểu time skew, controller timeout, kubelet status semantics và tình trạng network. Một Lease vừa được renew không chứng minh mọi container trên Node đều Ready hoặc CPU/memory không chịu pressure.

### 4.5. Kubelet và CRI runtime

Kubelet phụ trách duy trì containers/Pod volume setup trên Node. CRI runtime (containerd, CRI-O hoặc runtime khác) tạo và quản lý containers. Khi Pod không chạy:

```text
API scheduler đã gán Node
    ↓
kubelet nhận PodSpec
    ↓
image pull / sandbox / CNI / volumes
    ↓
runtime tạo container
    ↓
process start / probes
```

Lỗi có thể nằm ở:

- ImagePullBackOff: image, registry, credentials, network.
- CreateContainerConfigError: Secret/ConfigMap/key/UID hoặc securityContext không hợp lệ.
- ContainerCreating kéo dài: CNI sandbox, CSI volume mount, runtime.
- CrashLoopBackOff: app exit liên tiếp, restart/backoff.
- OOMKilled: process bị kill do memory limit/cgroup hoặc pressure theo điều kiện.

**Không cố xem container logs nếu container chưa được tạo**. Bắt đầu bằng Pod Events và `containerStatuses` trước; với lỗi image pull không có application stdout để đọc.

### 4.6. Tài nguyên CPU/memory có nhiều góc đo

CPU:

- **Usage**: lượng CPU tiêu thụ theo thời gian.
- **Requests**: cơ sở scheduling và chia sẻ tài nguyên.
- **Limits**: giới hạn runtime/throttling theo cgroups.
- **Throttling**: giới hạn CPU có thể làm latency tăng dù Node còn capacity.

Memory:

- **Working set/RSS/cache** không đồng nhất; backend đo có semantics khác nhau.
- **Request** là tài nguyên scheduler bảo đảm ở mức admission/scheduling, không phải minimum app thực dùng.
- **Limit** có thể dẫn tới OOMKilled nếu container vượt giới hạn tương ứng.
- **Node MemoryPressure** có thể gây evictions theo kubelet policy ngay cả khi một container chưa vượt limit của chính nó.

Đừng so sánh các số có đơn vị/sampling khác nhau như thể tương đương. Một dashboard “Memory 80%” phải nói rõ **80% của gì: allocatable, limit, request hay tổng machine capacity?**

### 4.7. kubectl top dùng khi nào?

```bash
kubectl --context <APPROVED_CONTEXT> \
  top nodes

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  top pods

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  top pods --containers
```

Các lệnh này cần **Metrics API**, thường do Metrics Server cung cấp. Trong nhiều cluster kind trống, **Metrics Server không được cài sẵn**, nên `kubectl top` có thể báo:

```text
error: Metrics API not available
```

Đây là **thiếu nguồn metrics hoặc quyền/API**, không phải bằng chứng Node không có CPU usage hay cluster down.

**kubectl top không phải hệ thống metrics lịch sử**: chỉ cho số gần thời điểm hiện tại, không phù hợp tính p99 latency, error budgets hoặc truy vết quá khứ. Dùng Prometheus/managed metrics backend cho timeseries/alerting nếu tổ chức có.

### 4.8. Khi Node DiskPressure

Đừng vội xóa image/cache/logs trên host bằng lệnh không rõ tác động. Đọc:

```bash
kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  get pods -A -o wide --field-selector spec.nodeName=<NODE_NAME>
```

Khả năng:

- Container logs tăng mạnh, node filesystem đầy.
- Image layers hoặc container writable layers chiếm disk.
- `emptyDir`/ephemeral storage của Pod vượt budget.
- Inode exhaustion dù dung lượng còn.
- CSI mount/backend có lỗi riêng.

Với managed Node, cần Node/infra owner xử lý cleanup theo policy. **Không chạy `rm -rf` trên host/container runtime directories** nếu chưa hiểu dữ liệu và quy trình kubelet GC.

### 4.9. Node Ready nhưng một Pod vẫn bị lỗi

Node Ready chỉ xác nhận khả năng hạ tầng theo Node condition. Một container có thể vẫn:

- Không pull được image private.
- Mount Secret/PVC thất bại.
- OOMKilled vì limit thấp.
- Không Ready do probe timeout.
- Ứng dụng lỗi database connection.

Quan sát theo lớp giúp **không quy một lỗi của Pod thành sự cố toàn Node**, và ngược lại tránh bỏ qua Node pressure khi nhiều Pods trên cùng Node cùng bị ảnh hưởng.

### 4.10. Điều tra khi nhiều Pods cùng Node bị restart

Giả sử năm Pods từ nhiều namespace trên Node A cùng restart trong khoảng vài phút:

1. Kiểm tra Node Ready/MemoryPressure/DiskPressure/PIDPressure và Events.
2. Đối chiếu container `lastState.terminated.reason` (OOMKilled, Error, Completed…).
3. Kiểm tra thời điểm kubelet/runtime/Node maintenance, CNI/CSI errors.
4. So sánh Pods trên các Nodes khác có cùng image/version hay không.
5. Liên hệ deployment/change events và app request metrics.

Nếu chỉ một image revision lỗi trên mọi Nodes, nghiêng về app/deployment. Nếu nhiều workloads không liên quan chỉ trên một Node đồng thời lỗi, tăng ưu tiên node/runtime/network investigation. **Đây là giả thuyết, không phải kết luận tự động**.

### 4.11. Thu thập theo quyền tối thiểu

Node-level logs/profiles/host filesystem là vùng nhạy cảm. Người vận hành ứng dụng thường chỉ cần Pod status, Events, metrics và logs trong namespace. Với lỗi thuộc kubelet, CRI hay kernel, nên chuyển ticket cho platform kèm **Node, Pod, timestamp, điều kiện và evidence**, thay vì tự chạy Pod privileged mount host.

## 5. Quan sát lớp workload: Pod và các controllers

### 5.1. Pod Phase chỉ là thông tin tổng quát

Những giá trị Pod Phase:

| Phase | Diễn giải ngắn | Không được suy diễn |
|---|---|---|
| `Pending` | Pod được chấp nhận nhưng chưa có tất cả containers sẵn sàng/chạy | Không chắc do thiếu Node |
| `Running` | Pod đã được gán Node, ít nhất một container đang chạy/khởi động/thay đổi | Không chắc app Ready hoặc HTTP 200 |
| `Succeeded` | Tất cả containers đã kết thúc thành công và không restart | Không phải lỗi vì Job đã xong |
| `Failed` | Ít nhất một container kết thúc lỗi hoặc Pod không thể hoàn tất | Cần xem exit code/reason |
| `Unknown` | Không lấy được tình trạng Pod đáng tin, thường do mất liên lạc Node | Không chứng minh Pod đã biến mất khỏi host |

**CrashLoopBackOff, ImagePullBackOff và ContainerCreating không phải Pod Phase**. Đó là trạng thái/nhãn hiển thị liên quan container hoặc lý do đang chờ, thường xuất hiện ở cột `STATUS` của `kubectl get pods`.

### 5.2. Pod Conditions quan trọng hơn màu cột STATUS

Các điều kiện thường gặp:

- `PodScheduled`: scheduler đã gán Node, hoặc có lý do không schedule.
- `Initialized`: init containers đã chạy đủ theo semantics Pod.
- `ContainersReady`: các containers liên quan đã Ready.
- `Ready`: Pod sẵn sàng phục vụ theo readiness gates/containers.
- `PodReadyToStartContainers` trong các phiên bản/kubelet hỗ trợ: tình trạng sandbox/network setup và khả năng start containers.

Một Pod `Running` nhưng `Ready=False` không nhất thiết có lỗi runtime: readiness probe có thể từ chối nhận traffic khi dependency chưa sẵn. Ngược lại, Pod `Ready=True` vẫn có thể trả HTTP 500 cho một endpoint nghiệp vụ **không được probe kiểm tra**.

### 5.3. Đọc trạng thái Pod đầy đủ

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o yaml
```

Đọc:

1. `metadata.ownerReferences`: Pod do Deployment/ReplicaSet, StatefulSet, Job hay Pod trực tiếp tạo?
2. `spec.nodeName` và affinity/taints.
3. `status.phase` và `conditions[].type/status/reason/message`.
4. `status.containerStatuses[]`: ready, started, restartCount, imageID, state, lastState.
5. `status.initContainerStatuses[]`: init step nào đang lỗi?
6. `status.startTime` và container terminated timestamps.
7. Events cuối Pod do kubelet/scheduler/CSI/CNI phát.

**Không copy toàn bộ `kubectl get pod -o yaml` vào ticket công khai** khi spec có env values, secretRefs, token metadata hoặc cấu hình nội bộ. Có thể chụp các trường tối thiểu và redact theo chính sách.

### 5.4. JSONPath đọc Pod condition

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{"\n"}{end}'
```

JSONPath trên in những điều kiện hiện có; không phải API nào cũng có đủ các conditions ở mọi Kubernetes version. Một condition bị thiếu **khác** với `False`: cần xem Pod API schema/phase và version.

### 5.5. Container state, lastState và restartCount

Ví dụ:

```yaml
status:
  containerStatuses:
    - name: api
      ready: false
      restartCount: 5
      state:
        waiting:
          reason: CrashLoopBackOff
      lastState:
        terminated:
          exitCode: 137
          reason: OOMKilled
```

Đây là **trích status minh họa**, không dùng như manifest đầu vào. Container đang chờ backoff sau một lần kết thúc vì OOMKilled. Tuy nhiên, không đủ để biết:

- Tại sao memory tăng (memory leak, load, cache, config?).
- Pod có bị Node MemoryPressure chung không.
- Limit quá thấp hay app dùng memory bất thường.
- Có sự thay đổi image/traffic cùng thời điểm không.

Xem resource limits, container metrics theo thời gian, app logs gần trước crash, Node conditions và rollout history trước khi tăng memory limit.

### 5.6. Exit codes giúp xác định hướng chẩn đoán

| Dấu hiệu | Ý nghĩa có thể có | Cần xác minh |
|---|---|---|
| `exitCode: 0`, reason Completed | Process kết thúc bình thường | Job hoàn tất hay Deployment app thoát quá sớm? |
| `exitCode: 1` | Lỗi ứng dụng chung | Logs/stack trace/arguments |
| `exitCode: 137` | Thường liên quan SIGKILL; có thể do OOM | `reason: OOMKilled`, cgroups, Node memory |
| `exitCode: 143` | Thường liên quan SIGTERM | Rollout, drain, shutdown path |
| `CrashLoopBackOff` | Kubernetes đang delay restart sau thất bại lặp | LastState, previous logs, Events |
| `ImagePullBackOff` | Retry kéo image thất bại | Registry, image name, credentials, network |

**Không suy “137 luôn là OOM”**: SIGKILL có nhiều nguyên nhân. Dựa vào termination reason/Node Events/container runtime evidence và application timeline.

### 5.7. Liveness, readiness và startup probes

Ba probe trả lời những câu khác nhau:

**Liveness:** process có cần restart vì không còn tiến triển hay không? Khi liveness fail đủ ngưỡng, kubelet có thể restart container.

**Readiness:** Pod hiện có nên được coi là backend sẵn sàng nhận traffic thông qua Service endpoint selection hay không? Khi readiness fail, Pod có thể vẫn Running nhưng không Ready.

**Startup:** ứng dụng đã hoàn thành giai đoạn khởi động chưa? Dùng cho startup dài để tránh liveness/readiness xử lý app quá sớm theo các semantics probe.

Ví dụ:

```yaml
startupProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 5
  failureThreshold: 24
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  failureThreshold: 2
```

Đây là các **trích fields trong container**. Chọn ngưỡng dựa startup/latency thực và timeout phù hợp; không sao chép giá trị cứng cho mọi app.

**Lỗi thiết kế điển hình:** readiness kiểm tra một external dependency quá nhạy khiến toàn bộ Pods cùng NotReady khi dependency trục trặc, trong khi app vẫn có thể phục vụ những chức năng không phụ thuộc nó. SLO và traffic behavior phải quyết định readiness contract.

### 5.8. Restart loop khác deployment rollout

Một Pod bị restartCount tăng do liveness fail; một Pod khác bị xóa và thay bằng Pod tên mới trong rollout. Cột restartCount của Pod mới có thể là 0, nhưng **service đã trải qua disruption**.

Vì vậy giám sát:

- Tổng số Pod restarts trên các replicas hiện còn.
- Số Pod mới/churn events/deletions.
- Deployment revisions và rollout duration.
- Readiness/available count theo thời gian.
- Error-rate/latency ở ứng dụng.

**Không dùng tổng restartCount hiện tại làm chỉ số duy nhất của reliability**: khi Pod bị thay, bộ đếm cũ có thể biến mất khỏi nguồn kube-state-metrics.

### 5.9. Deployment trạng thái mong muốn và rollout

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployments -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe deployment <DEPLOYMENT_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get replicasets -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout status deployment/<DEPLOYMENT_NAME> --timeout=60s

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout history deployment/<DEPLOYMENT_NAME>
```

`rollout status` có thể đợi rồi timeout. Timeout **không tự nói nguyên nhân**; cần xem Deployment conditions, ReplicaSets, Pods, Events và images.

Quan sát:

- `spec.replicas`, `status.replicas`, `updatedReplicas`, `readyReplicas`, `availableReplicas` và `unavailableReplicas` khi có.
- Conditions `Available`, `Progressing` và lý do `ProgressDeadlineExceeded`.
- `maxSurge`/`maxUnavailable` và `minReadySeconds`.
- HPA/Deployment controller có đang đồng thời cập nhật replicas?

**Không chạy `kubectl rollout undo` trên production chỉ vì một command timeout**; cần xác định revision, readiness, data compatibility và change owner.

### 5.10. StatefulSet: ordinal, PVC và an toàn dữ liệu

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get statefulsets -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe statefulset <STATEFULSET_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -l app=<APP_LABEL> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide
```

Ngoài Ready count, quan sát:

- Pod ordinals và identities/hostnames.
- PVC per ordinal, volume topology và CSI attach.
- Readiness của từng member, leader/quorum, replication lag.
- Update strategy và rollout order.
- Application state recovery time.

**StatefulSet 3/3 Ready không tự chứng minh database đã đồng bộ dữ liệu và đáp ứng quorum nghiệp vụ**. Các metrics của DB/replication/operator phải được xem cùng.

### 5.11. DaemonSet: coverage trên những Nodes hợp lệ

DaemonSet quản lý agent chạy trên Node:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get daemonsets -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe daemonset <DAEMONSET_NAME>
```

Đọc desiredNumberScheduled, currentNumberScheduled, numberReady, numberAvailable, numberMisscheduled và updatedNumberScheduled theo phiên bản. Số Ready thấp có thể do:

- Node selectors/taints/tolerations thay đổi.
- ImagePullBackOff trên một kiến trúc/zone.
- CNI/CSI/host resources lỗi.
- Node NotReady hoặc Pod đang update.

Một lỗi DaemonSet của CNI/CSI/log collector có thể ảnh hưởng **nhiều workloads trên Node cùng lúc**; liên hệ với Node condition và pod Events.

### 5.12. Job và CronJob: hoàn tất không phải uptime

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get jobs,cronjobs -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe job <JOB_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods -l job-name=<JOB_NAME>
```

Với Job:

- Conditions Complete/Failed, succeeded/failed/active counts.
- Duration so với SLA xử lý.
- Retries/backoffLimit, podFailurePolicy, resource/time constraints.
- Output artifacts thực sự được ghi đầy đủ chưa?

Với CronJob:

- Lịch chạy, timezone, `concurrencyPolicy`, suspend, startingDeadlineSeconds.
- Jobs đã được tạo đúng hạn không?
- Tỉ lệ Job thành công và thời gian hoàn thành.

**Một Job Pod ở phase Succeeded là trạng thái tốt khi tác vụ đã hoàn tất**. Không xây alert “mọi Pod không Running đều lỗi”. Với batch, SLI thường là **tỷ lệ hoàn thành đúng hạn và tính đúng của output**, không phải Pod uptime.

### 5.13. HPA: desired/current và chất lượng metrics

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get hpa -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe hpa <HPA_NAME>
```

Kiểm tra:

- Current/desired replicas và minReplicas/maxReplicas.
- Current metrics, target metrics, missing/unavailable metrics.
- ScalingLimited/AbleToScale/ScalingActive conditions theo status.
- Stabilization policies/cooldowns.
- Pod requests và metrics availability (CPU utilization tính tương quan với requests).

Nếu HPA không scale, có thể do:

- Metrics API/adapter không sẵn.
- CPU requests thiếu hoặc zero.
- maxReplicas đã chạm giới hạn.
- Scale target không cho phép hay conflict với controller khác.
- Scheduler/cluster autoscaler không cung cấp Nodes cho Pods mới.

**Không nhầm HPA desired replicas tăng với Pods Ready tăng**. HPA có thể yêu cầu thêm replicas, Deployment tạo Pods, nhưng scheduling/storage/image pull vẫn làm chúng Pending.

### 5.14. PDB và Availability trong maintenance

PodDisruptionBudget giới hạn **voluntary evictions** theo budget, không tự bảo đảm app không lỗi:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pdb <PDB_NAME>
```

Quan sát `currentHealthy`, `desiredHealthy`, `disruptionsAllowed`, selectors và số replicas thực. PDB `ALLOWED=0` có thể là chủ đích để bảo vệ quorum, nhưng cũng có thể chặn drain khi pods NotReady. **Không hạ PDB chỉ để node bảo trì đi nhanh hơn** nếu chưa xem SLO và dữ liệu.

### 5.15. Status table cho các loại workload

| Workload | Desired/observed state cần theo dõi | Application signal phải thêm |
|---|---|---|
| Deployment | updated/ready/available replicas, rollout conditions | HTTP/gRPC success, latency |
| StatefulSet | ordinals Ready, PVC attachment, update revisions | DB quorum, replication lag, durability |
| DaemonSet | coverage/ready theo eligible Nodes | Agent heartbeat/collector drops |
| Job | completions, failed/active, duration, retries | Output correctness, deadline success |
| CronJob | schedule → Job creation, missed schedules | Business outcome và SLA đúng giờ |
| HPA | current/desired replicas, metrics, scaling conditions | Service saturation và demand |
| Service | EndpointSlices/address/port/readiness | Synthetic request success |
| PDB | available budget, selected Pods | Maintenance safety/app SLO |

Một resource type không nên được giám sát bằng cùng một ngưỡng “Ready replicas = desired” nếu bản chất là Job chạy xong hoặc DaemonSet chỉ cần có mặt trên những Node đủ điều kiện.

## 6. Các phụ thuộc giữa workload, network, DNS và storage

### 6.1. Service không chạy process

Kubernetes Service là điểm truy cập/abstraction tới tập backend Pods. Để xử lý `Service trả lỗi`, cần xem:

1. Service name/namespace/type/port/targetPort.
2. Selector có match Pod labels?
3. EndpointSlices có đúng Pod addresses/ports/ready conditions?
4. App process có listen đúng interface/port?
5. CNI/kube-proxy hoặc dataplane tương ứng có xử lý đường kết nối?
6. NetworkPolicy/firewall/mesh có cho phép traffic?
7. App có trả 2xx/5xx theo request?

**Service tồn tại và có ClusterIP không chứng minh có một backend Ready**.

### 6.2. Lệnh đọc Service và EndpointSlice

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get services -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe service <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --show-labels -o wide
```

Trên các cluster hiện đại, **EndpointSlice** là nguồn quan sát backend endpoints nên ưu tiên hơn cách dựa độc nhất vào Endpoints API cũ. Nhưng sự tồn tại endpoint chỉ cho thấy controller đã công bố backend; **khả năng kết nối thực tế** cần đo bằng request phù hợp.

### 6.3. Cách đọc chuỗi từ Pod tới Service

```mermaid
flowchart LR
    D["Deployment desired 3"] --> RS["ReplicaSet"]
    RS --> P1["Pod A Ready"]
    RS --> P2["Pod B NotReady"]
    RS --> P3["Pod C Ready"]
    P1 --> ES["EndpointSlice<br/>ready backends"]
    P3 --> ES
    ES --> S["Service"]
    S --> CL["Client"]
```

Trong ví dụ Pod B NotReady nên không được dùng như một backend Ready thông thường, tùy Service settings và endpoint conditions. **Không mặc định mọi endpoint sẽ chỉ bao gồm Ready**: xem `publishNotReadyAddresses`, terminating/serving/ready conditions và các khác biệt của headless/StatefulSet Service.

### 6.4. DNS: phân biệt resolution và application failure

Một client báo:

```text
temporary failure in name resolution
```

Hãy kiểm tra:

- Pod DNS policy và resolver configuration.
- CoreDNS availability/logs/metrics theo quyền.
- Service name, namespace và FQDN đúng không.
- Network path tới DNS Service, CNI và NetworkPolicy.
- Node resolver/upstream DNS có vấn đề không.

Với Service `api` ở namespace `shop`, hostname nội bộ thường dạng `api.shop.svc.cluster.local`, nhưng **cluster domain có thể khác**. Không hard-code `cluster.local` như một chân lý toàn cluster.

Nếu DNS resolve thành công nhưng kết nối TCP timeout, vấn đề có thể ở network policy, endpoints, route hoặc app. Không sửa CoreDNS config chỉ vì một HTTP endpoint trả 500.

### 6.5. NetworkPolicy là ý định, CNI mới thực thi

Kubernetes NetworkPolicy mô tả ingress/egress rules. Enforcement phụ thuộc **network plugin/CNI và khả năng hỗ trợ**. Các cluster không có CNI hỗ trợ NetworkPolicy có thể chấp nhận object nhưng không thực thi như mong đợi.

Để chẩn đoán:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe networkpolicy <POLICY_NAME>
```

Không suy `NetworkPolicy tồn tại = chắc chắn đã chặn traffic`; cần test mạng được phê duyệt, quan sát CNI/flow logs hoặc network policy reports.

**Không thử vượt NetworkPolicy bằng Pod privileged/hostNetwork** trong môi trường chia sẻ. Đây là hành vi có thể phá isolation và khác với debugging được phép.

### 6.6. PVC/CSI: Pod có thể schedule mà vẫn không Ready

Nếu Pod đã được gán Node nhưng ở `ContainerCreating` lâu, xem:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pvc <PVC_NAME>
```

Dấu hiệu:

- `FailedMount`, `FailedAttachVolume`, Multi-Attach.
- PVC Pending do StorageClass/provisioner/volume binding.
- PV nodeAffinity/zone không fit target Node.
- CSI driver/backend outage hoặc credential/secret issues.
- File permissions/fsGroup ownership làm app không ghi được sau khi mount.

**Pod Pending với FailedScheduling khác Pod đã schedule nhưng mount lỗi**. Hãy dựa vào Pod events và `spec.nodeName` để chọn đường điều tra.

### 6.7. PV và StorageClass là cluster-scoped

Một số lệnh đọc sâu:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get persistentvolumes -o wide

kubectl --context <APPROVED_CONTEXT> \
  get storageclasses
```

Chỉ thực hiện nếu RBAC cho phép. Nếu thiếu quyền, nhờ storage/platform owner cung cấp topology/CSI events. **Không sửa `PV.nodeAffinity`, reclaim policy hoặc xóa PVC** để “test” lỗi mount; có nguy cơ mất dữ liệu.

### 6.8. Dependency health là lớp ngang

Một request thất bại có thể do:

- Database pool cạn connections.
- Queue backlog, consumer lag.
- Cache hit rate giảm.
- DNS/upstream timeout.
- External payment/auth provider latency.
- Cloud disk/network service degradation.

Những phụ thuộc này giao nhau giữa workload và application. Xem **dependency latency/error signals** song song với Pods Ready/Node status. Một hệ thống observability tốt liên kết cùng request/trace ID, service version, namespace, vùng địa lý và deployment change ID khi phù hợp.

### 6.9. Thử connectivity an toàn

Khi có quyền và được owner đồng ý, có thể dùng:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  port-forward service/<SERVICE_NAME> 18080:<SERVICE_PORT>
```

Sau đó trong **terminal riêng** trên máy người thực hành:

```bash
curl -i --max-time 5 http://127.0.0.1:18080/healthz
```

**Không giả định mọi Service có `/healthz`**, và không chọn một Service production chứa dữ liệu nhạy cảm để test tùy tiện. Port-forward kiểm tra **một đường kết nối cụ thể**, có thể bypass một số thành phần (Ingress, external LB, chính sách egress từ workload khác). Nó không thay end-to-end probe qua đường đi người dùng thực.

### 6.10. E2E probe cần độc lập với đường theo dõi

Nếu probe chạy **chỉ bên trong cluster**, một sự cố toàn cluster có thể khiến cả app lẫn probe biến mất, tạo lỗ hổng quan sát. Với SLO công khai, cân nhắc **synthetic probes từ ngoài cluster**, các vùng khác nhau và dependency isolation.

Tuy nhiên, external probe cũng có false positives vì DNS, Internet transit hoặc probe provider. Kết hợp nhiều nguồn độc lập và giữ **runbook kiểm chứng** trước khi tuyên bố dịch vụ thật sự down.

## 7. Lớp ứng dụng: đo điều người dùng thực sự trải nghiệm

### 7.1. Health endpoint và business success khác nhau

Một app có thể cung cấp:

```text
/healthz   → process chưa bị deadlock, có thể chạy
/readyz    → sẵn sàng nhận request theo contract
/metrics   → số liệu nội bộ để scrape
/checkout  → giao dịch thật với DB và payment provider
```

Không nên tạo một `/healthz` kiểm mọi external dependency một cách blocking khiến liveness restart liên tục khi DB bảo trì. Ngược lại, một `/readyz` luôn trả 200 bất chấp app chưa load config/sẵn sàng nhận lưu lượng sẽ báo sai khả năng phục vụ.

**Tùy ứng dụng và SLO**, readiness nên phản ánh điều kiện cần thiết để phục vụ **loại traffic đi qua backend đó**, còn synthetic/business probes đo logic nghiệp vụ ngoài khái niệm Pod Ready.

### 7.2. Golden signals

Bốn tín hiệu thường áp cho hệ thống phục vụ request:

1. **Latency:** thời gian hoàn thành một request hoặc transaction, gồm phân bố p50/p95/p99.
2. **Traffic:** tốc độ requests/giây, transactions/giây, messages/giây.
3. **Errors:** tỷ lệ requests thất bại theo contract, không chỉ HTTP 500.
4. **Saturation:** mức độ gần giới hạn tài nguyên, queue length, concurrency, thread pool, DB pool, rate limits.

Ví dụ một gateway có 200 req/s, p95 latency 150ms và errors 0,1% có thể vẫn bị **saturation** khi DB pool gần cạn vào peak hour. Theo dõi cả lead signals (queue depth) lẫn lagging signals (5xx).

### 7.3. RED và USE

**RED** phù hợp cho services:

- **Rate**: request rate.
- **Errors**: error rate.
- **Duration**: latency distribution.

**USE** phù hợp tài nguyên:

- **Utilization**: mức sử dụng trong thời gian đo.
- **Saturation**: queue/throttling/áp lực khi tài nguyên gần hoặc vượt khả năng phục vụ.
- **Errors**: lỗi tài nguyên/disk/network/device.

Áp dụng:

| Thành phần | RED | USE |
|---|---|---|
| HTTP API | req/s, 5xx, p95 | CPU/throttling, thread/DB pool saturation |
| Database | query/s, timeout/error, query latency | Connections, disk I/O wait, buffer pool |
| Queue consumer | message rate, failed messages, processing duration | Backlog, consumer lag, workers busy |
| Node | Ít phù hợp trực tiếp nếu không là service | CPU/memory/disk/network usage, pressure, errors |
| Kubernetes API server | API req/s, errors, latency | APF queue, inflight requests, CPU/memory |

**Không dùng RED của API để thay USE của Node**, hoặc lấy một chỉ số CPU 20% để suy API p99 thấp.

### 7.4. Định nghĩa SLI theo contract

**SLI (Service Level Indicator)** là phép đo định lượng của dịch vụ, ví dụ:

```text
Availability SLI =
  số yêu cầu hợp lệ thành công / tổng yêu cầu hợp lệ

Latency SLI =
  số yêu cầu hợp lệ hoàn thành dưới 300ms / tổng yêu cầu hợp lệ

Batch success SLI =
  số job hoàn thành đúng SLA / tổng job đến hạn
```

Định nghĩa “yêu cầu hợp lệ” là quan trọng:

- Lỗi HTTP 4xx do client gửi request sai có được tính là lỗi service?
- Một request retry thành công sau 3 lần có tính là một hay ba attempts?
- Lỗi từ dependency được ghi nhận như thế nào?
- Các endpoint `/healthz` hoặc `/metrics` có nên bị loại khỏi SLI người dùng?
- Với gRPC, phải xem status codes và application error contract, không chỉ HTTP transport status.

**Không mặc định tất cả 4xx là lỗi server hoặc mọi 2xx là giao dịch nghiệp vụ thành công**.

### 7.5. SLO và error budget

**SLO (Service Level Objective)** là mục tiêu cho SLI trong một cửa sổ, ví dụ:

> Trong 30 ngày, ít nhất 99,9% yêu cầu checkout hợp lệ phải thành công.

Error budget tương ứng là 0,1% các yêu cầu hợp lệ trong cửa sổ. Nếu dùng mô hình thời gian downtime liên tục và có lưu lượng đều, 0,1% của 30 ngày tương ứng **43,2 phút**, nhưng đây chỉ là cách quy đổi trực giác; request-based SLO thật cần tính bằng **số lượng events và distribution traffic**.

**SLA** là cam kết dịch vụ theo hợp đồng với điều kiện/đền bù; không đồng nhất mọi SLO nội bộ với SLA pháp lý.

### 7.6. Burn rate và multi-window alerts

Một dịch vụ có SLO 99,9%, error-budget ratio là 0,001. Nếu error ratio gần đây là 0,0144 thì mức tiêu thụ budget theo tốc độ (burn rate) xấp xỉ **14,4 lần** so với tốc độ cho phép nếu kéo dài.

Nên phân biệt:

- **Tấn công nhanh/incident lớn:** error rate cao trong cửa sổ ngắn.
- **Suy giảm kéo dài:** error rate vừa nhưng tồn tại nhiều giờ/ngày.
- **Noise:** một vài request lỗi trong phút ít traffic có thể làm tỷ lệ dao động mạnh.

Multi-window, multi-burn-rate alerting dùng các cặp cửa sổ ngắn/dài để giảm báo động giả nhưng vẫn phát hiện biến cố nghiêm trọng. **Threshold và window phải được thiết kế theo SLO/cỡ mẫu**, không copy một công thức của dịch vụ khác rồi coi là chuẩn.

### 7.7. Percentile và giá trị trung bình

Giả sử 100 requests:

- 95 requests dưới 100ms.
- 5 requests mất 5 giây.

Average và p95/p99 cho các góc nhìn khác nhau; một giá trị trung bình có thể che long tail latency. Với histogram:

- Buckets phải bao phủ các ngưỡng latency quan trọng.
- Cần đủ samples trong cửa sổ.
- Ưu tiên aggregate buckets theo dimensions phù hợp trước `histogram_quantile`.
- Không tính trung bình đơn giản của p99 từng Pod để ra p99 toàn Service.

**Nếu metrics backend chỉ thu thập averages mà không có histogram hoặc distribution**, không tự tạo “p99” từ một số trung bình.

### 7.8. Metrics của queue và batch

Các hệ thống async cần chỉ số khác HTTP API:

- Message enqueue rate và dequeue/processing rate.
- Queue backlog, age of oldest message.
- Consumer lag, retry/dlq counts.
- Business event completion rate, deadline misses.
- Idempotency/conflict rate, data processing accuracy.

Kubernetes Pod Ready/CPU có thể ổn khi queue backlog vẫn tăng nhanh. Một batch Job Succeeded cũng chưa chắc tạo **đúng** báo cáo hoặc dữ liệu đủ completeness. Dùng SLI nghiệp vụ.

### 7.9. Dependency correlation

Khi latency tăng, đặt câu hỏi:

1. Endpoint nào, user segment nào, region nào?
2. Thay đổi bắt đầu ở thời điểm nào? Có rollout/feature flag/network change?
3. Pod versions/Nodes/zones nào bị ảnh hưởng?
4. Trace nào chứa spans chậm và dependency nào?
5. Dependency metrics xác nhận lỗi độc lập không?
6. Lỗi có tương quan với CPU throttling, DB pool exhaustion, DNS/CSI events không?

Một timeline có **thời gian đồng bộ, timezone và request IDs** giúp giảm suy đoán. Correlation không tự chứng minh quan hệ nhân quả; cần phép thử hoặc bằng chứng bổ sung.

### 7.10. Đặt alert theo hành động, không theo số lượng dashboard

Một cảnh báo tốt cần có:

- **Triệu chứng có ý nghĩa:** SLO burn rate cao, 5xx tăng, job deadline missed, Node DiskPressure ảnh hưởng workloads.
- **Cửa sổ** và điều kiện tránh noise.
- **Owner/team on-call** và mức độ ưu tiên.
- **Runbook**: những lệnh và dashboard cần xem.
- **Actionability**: người nhận có thể thực hiện hoặc chuyển đúng owner.
- **Labels giới hạn cardinality** để không tạo hàng nghìn alerts riêng cho mỗi request ID.

Không alert paging vì **CPU vượt 60% trong 30 giây** nếu ứng dụng vẫn khỏe và auto-scaling có headroom; đó có thể là tải hợp lệ.

## 8. Kiến trúc thu thập dữ liệu observability

### 8.1. Các nguồn dữ liệu không giống nhau

```mermaid
flowchart LR
    AP["Kubernetes API<br/>object statuses / Events"] --> KSM["kube-state-metrics<br/>(nếu cài)"]
    KL["kubelet / cAdvisor"] --> SCR["Metrics scraper"]
    N["Node OS"] --> NE["node exporter / agent<br/>(nếu cài)"]
    APP["App /metrics"] --> SCR
    KSM --> SCR
    NE --> SCR
    SCR --> TS["Prometheus / managed TSDB"]
    APP --> OT["OTel SDK/Collector<br/>traces/metrics/logs"]
    APP --> LG["stdout/stderr → log agent"]
    OT --> BK["Backend OTLP / tracing"]
    LG --> LB["Log backend"]
    TS --> DASH["Dashboards/alerts"]
    BK --> DASH
    LB --> DASH
```

Sơ đồ là **kiến trúc có thể chọn**, không khẳng định tất cả components tồn tại trong mọi cluster. Một managed provider có thể thay nhiều thành phần bằng dịch vụ riêng. Kubernetes mặc định **không cấp sẵn đầy đủ Prometheus, log retention và tracing backend**.

### 8.2. Metrics Server phục vụ gì?

**Metrics Server** thu gom resource usage metrics gần hiện tại từ kubelet và cung cấp metrics API (thường `metrics.k8s.io`) để:

- `kubectl top node/pod`.
- HPA sử dụng resource metrics như CPU/memory theo cấu hình.

Nó **không** là hệ thống timeseries lưu dữ liệu dài hạn, không tự cung cấp HTTP request error rate hoặc tracing và không thay Prometheus.

Nếu kind lab chưa có Metrics Server, **không cần cài một add-on kém kiểm soát** chỉ để bài học hoàn thành. Có thể quan sát kube objects, logs và app metrics trực tiếp.

### 8.3. kube-state-metrics không đo CPU thực

**kube-state-metrics (KSM)** xuất metrics từ trạng thái Kubernetes API objects:

```text
kube_deployment_spec_replicas
kube_deployment_status_replicas_available
kube_pod_status_phase
kube_pod_container_status_restarts_total
kube_node_status_condition
```

Đây là **ví dụ họ metric**, phụ thuộc phiên bản KSM, collectors, enabled resources và label conventions. KSM không phải nơi đo CPU usage thực hay p99 HTTP latency. Nó quan sát **desired/observed API state**.

### 8.4. Kubelet/cAdvisor và node exporter

Kubelet/cAdvisor có thể xuất container resource metrics, ví dụ:

```text
container_cpu_usage_seconds_total
container_memory_working_set_bytes
container_network_receive_bytes_total
```

Node exporter hoặc Node-level telemetry đưa ra:

```text
node_cpu_seconds_total
node_filesystem_avail_bytes
node_network_receive_errs_total
```

**Không chắc tên metric, label và bộ lọc nào có sẵn ở stack cụ thể.** Container metrics có thể thiếu cgroup hierarchy, bị relabel/drop hoặc khác khi runtime/cgroup v2 thay đổi. Tránh xem container ID ngắn hoặc pod name là identity ổn định qua rollout.

### 8.5. Prometheus và scraping

Prometheus thường thu thập metric endpoints theo lịch:

```text
Target /metrics
    ↓ scrape mỗi N giây
Time series gắn labels
    ↓ rule / query
Dashboard, alerting, recording rules
```

Tín hiệu quan trọng cho sức khỏe **quan sát được**:

- `up` của từng target theo config scrape.
- Scrape duration và scrape samples/errors.
- Ingestion rate, TSDB disk/retention, remote write queue.
- Recording/alert rule evaluations.
- Target discovery/ServiceMonitor/PodMonitor khi cluster cài CRDs tương ứng.

**`up=1` chỉ nói Prometheus scrape target thành công**, không chứng minh service đáp ứng mọi API hoặc traces/logs đang được thu. `up=0` có thể do auth/network/endpoint scrape lỗi dù app vẫn phục vụ request.

### 8.6. Prometheus Operator CRDs không phải Kubernetes built-in

Một số stack dùng:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
```

hoặc `PodMonitor` để mô tả scrape targets. Chúng **không phải Kubernetes core API**; chỉ tồn tại nếu Prometheus Operator/stack tương ứng đã cài CRDs.

Nếu `kubectl get servicemonitors` báo “server doesn't have a resource type”, **đó không phải cluster broken**. Dùng discovery/đọc kiến trúc monitoring hiện có thay vì tự cài Operator production.

### 8.7. Structured application logs

Một record JSON hữu ích:

```json
{
  "timestamp": "2026-11-29T04:30:05Z",
  "level": "WARN",
  "service": "orders",
  "environment": "staging",
  "trace_id": "demo-trace-id",
  "request_id": "demo-request-2",
  "route": "POST /orders",
  "status_code": 503,
  "duration_ms": 500
}
```

Thiết kế:

- Timestamp chuẩn hóa UTC và định dạng có thể parse.
- Severity/structured event name thống nhất.
- Service/version/namespace/pod khi collector gắn metadata.
- Route template thay raw URL có IDs (giảm cardinality và lộ PII).
- Trace ID/request ID **chỉ khi được phát hành đúng**; không tự gọi chuỗi ngẫu nhiên là trace.
- Có retention và quyền đọc hạn chế, tránh secrets/password/access tokens.

### 8.8. Log pipeline không đồng nghĩa kubectl logs

Container ghi stdout/stderr → CRI/kubelet quản lý log files → agent/collector ship về log backend (nếu có). `kubectl logs` thường đọc log container **còn được Node/runtime lưu**, không thay kho log trung tâm sau Pod deletion/rotation.

Khi crash nhanh, xem:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> --previous \
  --timestamps --tail=100
```

`--previous` chỉ hữu ích khi có instance container trước đó còn được runtime giữ log. Nếu Pod đã bị xóa và GC, có thể không xem được; cần log backend nếu đã thu từ trước.

### 8.9. OpenTelemetry, context propagation và tracing

**OpenTelemetry (OTel)** cung cấp SDK/instrumentation conventions/protocols (OTLP) và Collector để xử lý telemetry. Một pipeline có thể:

```text
App SDK / auto-instrumentation
    ↓ OTLP
OTel Collector agent/gateway
    ↓ processors: batch, filter, resource attrs, sampling
Tracing backend / metrics backend / log backend
```

Để ghép spans xuyên services cần truyền **trace context** qua HTTP/gRPC/message headers (ví dụ W3C `traceparent`). Nếu service A không propagate context sang B, một giao dịch có thể bị chia thành nhiều traces không nối được.

Trace sampling có thể là head-based/tail-based theo backend; **không thấy span** không chứng minh request không xảy ra. Đừng sample bỏ toàn bộ lỗi quan trọng mà chưa có chính sách/đánh giá chi phí.

### 8.10. Service metadata và correlation

Gắn các thông tin có cấu trúc:

```text
service.name
service.version
deployment.environment.name
k8s.namespace.name
k8s.pod.name
k8s.node.name
trace_id
span_id
```

Tên thuộc tính trên phản ánh các conventions OTel thường dùng; **vẫn cần kiểm tra version của semantic conventions và collector mappings**.

Nguyên tắc:

- Dùng route template `/orders/{id}` thay raw URL có hàng triệu IDs.
- Tránh labels theo user ID, session ID, IP tùy ý hoặc full stack trace trong metrics.
- Tách high-cardinality correlation IDs sang logs/traces với storage thích hợp.
- Không cho metadata nhạy cảm vào một backend công khai.

### 8.11. Observability pipeline cũng có thể hỏng

Trong incident:

```text
App tiếp tục xử lý 1000 req/s
Prometheus target up=0 vì scraper network
Log collector đang backpressure
Trace sampling quá thấp
Dashboard: trống, không có lỗi
```

**Dashboard trống không phải trạng thái khỏe**. Cần quan sát **bản thân pipeline**: scrape/ingest lag, dropped samples, exporter queues, remote write failures, log agent drops và telemetry gaps.

Nên có cảnh báo về mất nguồn dữ liệu quan trọng, nhưng tránh nhầm mất metric với ứng dụng down nếu chưa có synthetic probes độc lập.

### 8.12. Quy hoạch retention, cardinality và chi phí

Các yếu tố làm tăng chi phí:

- Scrape interval quá dày cho mọi metric.
- Labels có giá trị duy nhất cho từng request/pod ID/token/user.
- Histograms nhiều buckets và dimensions.
- Logs ở DEBUG mọi request trong production.
- Traces 100% sampling ở traffic lớn.
- Retention quá dài không có tiering/privacy review.

Chọn retention theo nhu cầu điều tra/SLO/compliance. Hạn chế labels, logs và trace attributes có PII/secret. **Quan sát được phải bền vững và an toàn**, không phải thu mọi byte rồi mới tính chuyện quản trị dữ liệu.

## 9. Query metrics: PromQL mẫu và cách diễn giải

**Điều kiện áp dụng:** Những ví dụ dưới đây **chỉ chạy được khi cluster có Prometheus/managed PromQL-compatible backend và đã scrape nguồn metrics cần thiết**. Kubernetes không bảo đảm các metric names hay labels sẽ xuất hiện trong mọi cluster. Thay `namespace`, `job`, `service`, `route` theo **labels thật** được instrumentation/collector cung cấp, không mặc định chúng tồn tại.

### 9.1. Kiểm tra target scrape

```promql
up{job="kubernetes-pods"}
```

Ý nghĩa phổ biến: target trả scrape thành công gần nhất thì value=1, thất bại thì 0. Không thấy series có thể do **job name khác, target chưa được discover, relabel drop hoặc metrics pipeline lỗi**.

**Không kết luận `up=1` nghĩa application endpoint trả 200**, bởi exporter sidecar có thể vẫn trả metrics khi app bên trong lỗi.

### 9.2. Deployment desired vs available

Nếu KSM xuất:

```promql
kube_deployment_spec_replicas{namespace="shop", deployment="checkout"}
```

và:

```promql
kube_deployment_status_replicas_available{namespace="shop", deployment="checkout"}
```

So sánh hai series để biết desired và available. Một cách tính gap đơn giản:

```promql
kube_deployment_spec_replicas{namespace="shop", deployment="checkout"}
-
kube_deployment_status_replicas_available{namespace="shop", deployment="checkout"}
```

**Giới hạn:** KSM scrape có độ trễ; absence of metrics không tự là 0 replicas. Có thể có labels như cluster/instance ảnh hưởng vector matching, nên test query thực tế và aggregate theo labels thích hợp.

### 9.3. Node Ready condition

```promql
kube_node_status_condition{condition="Ready", status="true"} == 1
```

Đây là tín hiệu Node Ready từ KSM nếu metric tồn tại. Với biểu thức trên, series không thỏa filter bị loại; **không thấy Node trong query không phân biệt Node NotReady với Node không có metric**. Dùng phép truy vấn đầy đủ các giá trị status/condition hoặc absence alerts để xác định.

Đọc thêm:

```promql
kube_node_status_condition{condition=~"Ready|MemoryPressure|DiskPressure|PIDPressure"}
```

Giải thích đầy đủ phải xét `status=true/false/unknown` cho từng condition, không chỉ graph một line.

### 9.4. Container CPU usage rate

Ví dụ từ kubelet/cAdvisor:

```promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="shop",
    container!="",
    container!="POD"
  }[5m])
)
```

Counter `container_cpu_usage_seconds_total` đo tổng CPU seconds tích lũy; `rate(...[5m])` xấp xỉ lượng CPU cores đã sử dụng bình quân theo thời gian.

Nếu kết quả `0.7`, đó gần 0,7 CPU core tương đương trên khoảng đo, **không phải 70% Node CPU** trừ khi Node có capacity 1 core và các điều kiện so sánh phù hợp.

**Giới hạn:** Labels và các pseudo-containers khác nhau giữa exporters; kiểm tra actual series trước khi lọc, và không nhầm rate 5m với instantaneous peak.

### 9.5. Container memory working set

```promql
sum by (namespace, pod) (
  container_memory_working_set_bytes{
    namespace="shop",
    container!="",
    container!="POD"
  }
)
```

Đây là một **gauge** theo sample, không dùng `rate` như counter. Working set khác RSS, total usage và limit. Muốn đánh giá nguy cơ OOM, đối chiếu:

- Cgroup memory limit/usage semantics.
- Process/heap metrics và GC behavior.
- Node MemoryPressure.
- Termination reason OOMKilled.
- Container memory spikes trong khoảng scrape bị bỏ lỡ.

**Memory working set cao không tự chứng minh memory leak**; có thể do cache/active workload.

### 9.6. RestartCount theo thời gian

KSM có thể xuất:

```promql
increase(kube_pod_container_status_restarts_total{
  namespace="shop"
}[15m])
```

Query này muốn đo số lần restart **của các container series còn trong phạm vi quan sát** trong 15 phút. Tuy nhiên, Pod churn làm series biến mất/tạo mới, nên nó **không đếm hoàn hảo tất cả restart của Pods đã bị xóa**. Để phát hiện Pod replacement do rollout hoặc node failures, kết hợp Events, Deployment status và logs lịch sử.

Với tên metric/labels khác, điều chỉnh theo KSM version. Cần tránh báo động giả khi các Jobs dự kiến restart theo policy hoặc Pod được thay hợp lệ.

### 9.7. Application request rate

Giả sử app instrument:

```promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Đây là **request throughput theo route** nếu series/labels như ví dụ tồn tại. `http_requests_total` là tên minh họa phổ biến, **không phải metric mặc định do Kubernetes tạo ra**.

Không dùng raw URL chứa user/customer/order IDs làm label `route`; nên dùng `/orders/{id}` để hạn chế cardinality.

### 9.8. Error ratio theo code

Nếu app instrument `http_requests_total` có label `code` và HTTP 5xx được tính là errors:

```promql
sum(rate(http_requests_total{
  service="checkout",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
```

Đây là tỷ lệ 5xx trên request rate trong cửa sổ. **Chỉ là proxy SLI** nếu business error definition khác với HTTP 5xx. Với gRPC, business errors/timeout có thể không tương đương HTTP status.

Nếu không có traffic (denominator=0), kết quả có thể không hữu ích/NaN/NoData. **Không đổi missing data thành success=100%**. Nên có quy tắc NoData và minimum traffic volume cho alert.

### 9.9. Latency p95 qua histogram

Giả sử app xuất classic histogram `http_server_request_duration_seconds_bucket` với labels `route` và `le`:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
```

Ý nghĩa: ước lượng p95 theo route từ buckets sau aggregation. Những lưu ý:

- Buckets phải phù hợp với latency thresholds cần đánh giá.
- Cửa sổ quá ngắn và traffic thấp làm quantile rung lắc.
- Classic và native histograms có query/capability khác.
- Không cộng p95 của từng Pod; tổng hợp buckets trước rồi tính quantile.
- Không coi p95 của một route là độ trễ mọi giao dịch nghiệp vụ.

### 9.10. Tính success theo HTTP status đúng contract

Một ứng dụng có thể trả HTTP 200 với JSON:

```json
{"result":"declined","reason":"payment-provider-unavailable"}
```

Nếu business yêu cầu thanh toán thành công, một HTTP 200 không đủ. Cần instrument:

```text
checkout_attempts_total{result="success"}
checkout_attempts_total{result="payment_failed"}
```

Trong production phải phân loại failure theo **nguyên nhân/business contract**, tránh metric “success” bị overcount vì client retry hoặc success của một giai đoạn trước khi transaction commit.

### 9.11. Counter vs gauge vs histogram

| Loại | Đặc điểm | Query thường dùng |
|---|---|---|
| Counter | Tăng theo sự kiện, reset khi process restart | `rate`, `increase` |
| Gauge | Có thể tăng/giảm | giá trị hiện tại, `avg_over_time`, `max_over_time` |
| Classic histogram | Các bucket counters + sum/count | `rate` buckets rồi `histogram_quantile` |
| Native histogram | Kiểu histogram mới theo backend hỗ trợ | Hàm native histogram tương ứng |
| Summary | Client-side quantiles/sum/count tùy library | Không aggregate quantile trực tiếp giữa Pods |

**Không lấy `rate` của memory gauge** hoặc `sum` trực tiếp p99 từ nhiều replicas. Chọn phép tính dựa trên **metric type**.

### 9.12. Rates và counter resets

Container/app restart có thể reset counter về 0. Hàm `rate`/`increase` có cơ chế xử lý counter resets trong time range; nhưng nếu series identity thay hoàn toàn hoặc scrape bị gap lớn, số liệu vẫn có thể thiếu.

Ví dụ:

```text
t=0  counter=100
t=1  counter=120
t=2  process restart, counter=0
t=3  counter=10
```

Đừng tính requests bằng `counter(t3)-counter(t0)` rồi nhận -90 như một tín hiệu “âm traffic”. Hãy dùng metric functions tương ứng và kiểm tra restart/churn.

### 9.13. Label matching và aggregation

Một metric có thêm label `cluster`, metric khác không có. Phép trừ trực tiếp có thể trả empty vì label sets không match. Cần:

- Quan sát actual labels/series.
- Chọn grouping `by (cluster,namespace,deployment)` khi phù hợp.
- Dùng PromQL vector matching `on()/ignoring()/group_left` **chỉ sau khi hiểu cardinality**.
- Không bỏ cluster label khiến data từ hai clusters bị trộn nhầm.

**Trộn nhiều môi trường production/staging trong một recording rule** có thể làm alert sai hoặc bỏ sót incident.

### 9.14. Alert missing metrics

Một biểu đồ không trả data vì:

- Target scrape fail hoặc exporter không lên.
- Metric đổi tên/label trong upgrade.
- Query filter sai namespace/job.
- Resource đã bị xóa.
- Collector pipeline lag hoặc remote write drop.

Không coi empty vector là giá trị 0 mặc định cho mọi metric. Với một số tín hiệu, **absence chính là sự cố** (mất probe/collector); với tín hiệu khác, series không tồn tại là hợp lệ (Pod đã scale xuống 0).

### 9.15. Từ PromQL đến hành động an toàn

Một alert “container CPU usage tăng” nên dẫn đến:

1. Kiểm tra app request rate/latency và SLO.
2. Xem CPU throttling, CPU requests/limits và Node allocatable.
3. Đối chiếu new deployment/traffic patterns.
4. Tìm hiểu CPU hotspots nếu có quyền profiling.
5. Thay đổi config/scale theo owner/runbook, xác minh metric sau đó.

**Không tự tăng CPU limits/replicas hoặc xóa Pod production** chỉ từ một đồ thị CPU cao.

## 10. Lệnh kubectl thực dụng và cách dùng đúng thời điểm

### 10.1. Xác minh context trước mọi truy vấn

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> \
  cluster-info

kubectl --context <APPROVED_CONTEXT> \
  get namespaces
```

**Trong production, đọc đúng context là bước bắt buộc.** Không dựa vào tên context đang active hay terminal prompt; nhiều clusters có namespace/workload names trùng nhau.

### 10.2. Snapshot tổng quan namespace

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment,statefulset,daemonset,job,cronjob,pods,hpa,pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service,ingress,pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -o wide
```

Đây là một **snapshot**, không đảm bảo mọi resource type đều được RBAC cho phép và không thể thay long-term trend. Một số CRDs như custom autoscalers/operators không nằm trong danh sách này.

### 10.3. Xem lịch sử events có thứ tự

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>
```

Phân biệt time object được tạo và last observed occurrence của Event; Events có thể được aggregate/expire. Đọc Events **cùng** hiện trạng Pod và controller; không dựa vào một dòng Event cũ để kết luận lỗi vẫn còn.

### 10.4. Xem logs của một Pod/container

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> \
  --since=15m --timestamps --tail=200
```

Đặc điểm:

- `-c` chỉ rõ container khi Pod có sidecar/init.
- `--since=15m` giới hạn cửa sổ, tránh đổ hàng triệu dòng.
- `--timestamps` thêm timestamp của log stream.
- `--tail` lấy đoạn gần nhất, không phải tất cả logs trong 15 phút nếu quá dài.

**Đừng dùng lệnh logs không giới hạn trên production** với Pod ghi dữ liệu nhạy cảm/khổng lồ; có thể gây tải và để lộ dữ liệu.

### 10.5. Xem logs instance container trước

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> \
  --previous --timestamps --tail=200
```

Hữu ích với CrashLoopBackOff có previous container instance; không luôn tồn tại. Nếu Pod đã bị xóa và runtime GC, cần log backend đã thu trước đó.

### 10.6. Follow logs trên lab hoặc khi được duyệt

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs -f <POD_NAME> -c <CONTAINER_NAME> \
  --since=1m --timestamps
```

Lệnh follow tạo stream lâu dài; kết thúc bằng Ctrl+C. Chỉ dùng khi có mục tiêu debug rõ và quyền. **Không mở hàng trăm follow streams trên API server** trong incident.

### 10.7. Quan sát các thay đổi Pod theo thời gian

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pods --watch
```

Watch giúp thấy transition trong thời gian theo dõi nhưng **không phải timeline đầy đủ lịch sử**; có thể bị disconnect/compaction, và sự kiện trước khi watch bắt đầu không được tái hiện đầy đủ.

### 10.8. Đọc revisions thay vì tự động rollback

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout history deployment/<DEPLOYMENT_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe deployment <DEPLOYMENT_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get replicasets -o wide
```

Nếu `updatedReplicas` tăng cùng lúc error rate tăng, đây là **bằng chứng tương quan** để điều tra revision. Rollback cần change approval, tránh đảo ngược DB schema migration hoặc đổi image tương thích dữ liệu.

### 10.9. Khi kubectl top không chạy

```bash
kubectl --context <APPROVED_CONTEXT> \
  get apiservices | grep metrics
```

Lệnh trên có thể cần `grep` của môi trường shell; khi không có, bỏ lọc và xem `get apiservices`. Không bắt buộc. Cũng có thể xem:

```bash
kubectl --context <APPROVED_CONTEXT> \
  api-resources --api-group=metrics.k8s.io
```

API service tồn tại nhưng không healthy hoặc quyền bị hạn chế vẫn khiến `top` lỗi. **Không tự deploy Metrics Server vào production** để sửa một lệnh read-only, vì nó liên quan cấu hình kubelet TLS/network và tài nguyên cluster.

### 10.10. Xuất bằng chứng tối thiểu trong ticket

Một incident ticket tốt có:

```text
UTC timestamp and local timezone:
Cluster/context (không bao gồm credentials):
Namespace / workload / owner:
Service SLI/error/latency symptom:
Affected replicas / pods / nodes / zones:
Pod conditions / lastState / events:
Deployment revision / change window:
Traffic / dependency metrics:
Hypotheses and evidence:
Actions taken / not taken:
Rollback/verification plan:
Links to authorized dashboards/traces/logs:
```

**Không copy kubeconfig, Bearer token, Secret values hoặc user PII** vào ticket. Nếu cần chia sẻ log, redact và giới hạn retention/quyền xem theo policy.

## 11. Lab kind: đối chiếu Kubernetes Ready với ứng dụng trả 503

### 11.1. Mục tiêu và nguyên tắc

Trong lab này người học dựng một ứng dụng HTTP tối giản trong **cluster kind riêng**, với:

- `/healthz`: trả 200 cho liveness.
- `/readyz`: trả 200 cho readiness.
- `/`: trả 200 cho request thành công.
- `/fail`: **cố ý trả 503**, chỉ để quan sát tín hiệu lỗi cấp ứng dụng, **không** khiến readiness fail.
- `/metrics`: xuất một Prometheus-style counter theo HTTP status cho **requests nghiệp vụ demo**.
- Structured JSON log cho mỗi request demo ngoài health/ready/metrics.

Kết quả cần chứng minh:

> Pod có thể `Ready=True` và Deployment `READY 1/1`, nhưng một request nghiệp vụ `/fail` vẫn trả 503. Vì vậy cần cả **Kubernetes workload status** và **ứng dụng success/SLI**.

**Lab không có Prometheus/OTel collector mặc định**; người học đọc `/metrics` trực tiếp qua port-forward. Điều này chứng minh instrumented endpoint, **không chứng minh metrics đã được scrape/lưu/alert**.

### 11.2. Ranh giới an toàn

```text
kind cluster:         observe-lab
kubectl context:      kind-observe-lab
namespace:            observability-lab
Deployment:           demo-web
Service:              demo-web (ClusterIP)
HTTP port:            8080
Image:                python:3.12-alpine (demo; production cần pin digest)
App:                  Python standard library, không gọi DB/external APIs
Data:                 only in-memory counters
Secrets/PVC/hostPath: không có
Stress/load:          không yêu cầu
```

**Không chạy trên production hay cluster nhiều người dùng**, và không dùng app này làm một dịch vụ public. Chỉ cần vài request qua `localhost` để tạo tín hiệu; không tạo traffic storm hoặc dùng `kubectl delete pod` để cố gây lỗi.

### 11.3. Kiểm tra công cụ và cluster sở hữu

```bash
kubectl version --client
kind version
kind get clusters
```

Nếu tên `observe-lab` đã tồn tại nhưng không biết owner, **dừng và chọn tên cluster khác**; đừng xóa cluster để sử dụng lại tên. Với một cluster riêng chưa tồn tại:

```bash
kind create cluster --name observe-lab

kubectl config get-contexts

kubectl --context kind-observe-lab cluster-info

kubectl --context kind-observe-lab get nodes -o wide
```

Lệnh `kind create cluster` tạo tài nguyên hạ tầng local và có thể cần container engine/kubeconfig. Đây là thao tác **người học tự chạy**; tác giả bài không xác nhận lab đã được thực thi.

Nếu container engine không sẵn, không có quyền tạo cluster hoặc thiếu CPU/RAM, vẫn có thể làm các bài tập **đọc manifest và suy đoán output** mà không đụng cluster chia sẻ.

### 11.4. Tạo namespace riêng

```bash
kubectl --context kind-observe-lab \
  get namespace observability-lab
```

Chỉ khi namespace chưa có và cluster là của bạn:

```bash
kubectl --context kind-observe-lab \
  create namespace observability-lab
```

Không dùng namespace `default` làm nơi thử khi cluster có workloads khác. Kiểm tra context trước mọi lệnh write.

### 11.5. Manifest demo-app.yaml

Lưu file local `demo-app.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: observability-lab
  labels:
    app: demo-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: python:3.12-alpine
          imagePullPolicy: IfNotPresent
          command: ["python", "-u", "-c"]
          args:
            - |
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
              import json
              import threading
              import time

              counts = {"200": 0, "404": 0, "503": 0}
              lock = threading.Lock()

              class Handler(BaseHTTPRequestHandler):
                  def log_message(self, format, *args):
                      return

                  def reply(self, status, payload, content_type="text/plain"):
                      body = payload.encode("utf-8")
                      self.send_response(status)
                      self.send_header("Content-Type", content_type)
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

                  def do_GET(self):
                      started = time.perf_counter()
                      route = self.path.split("?", 1)[0]
                      if route in ("/healthz", "/readyz"):
                          self.reply(200, "ok\n")
                          return

                      if route == "/metrics":
                          with lock:
                              snapshot = dict(counts)
                          lines = [
                              "# HELP demo_http_requests_total Demo HTTP requests",
                              "# TYPE demo_http_requests_total counter",
                          ]
                          for code, value in snapshot.items():
                              lines.append(
                                  'demo_http_requests_total{code="' +
                                  code + '"} ' + str(value)
                              )
                          self.reply(200, "\n".join(lines) + "\n")
                          return

                      status = 503 if route == "/fail" else (
                          200 if route == "/" else 404
                      )
                      with lock:
                          counts[str(status)] += 1

                      self.reply(
                          status,
                          json.dumps({"route": route, "status": status}) + "\n",
                          "application/json"
                      )
                      print(json.dumps({
                          "ts_unix": time.time(),
                          "level": "ERROR" if status >= 500 else "INFO",
                          "event": "demo_request",
                          "route": route,
                          "status_code": status,
                          "duration_ms": round(
                              (time.perf_counter() - started) * 1000, 3
                          )
                      }), flush=True)

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          env:
            - name: PYTHONDONTWRITEBYTECODE
              value: "1"
          ports:
            - containerPort: 8080
              name: http
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 48Mi
            limits:
              memory: 192Mi
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: observability-lab
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      port: 8080
      targetPort: http
```

**Giải thích thiết kế:**

- Đây là **image public phục vụ lab**, tag mutable và không pin digest: production cần image scanning, signature/trust và digest pinning.
- `python:3.12-alpine` chạy một process HTTP bằng Python standard library; không gọi external DB hay chứa credentials.
- SecurityContext non-root, drop capabilities, seccomp RuntimeDefault, rootfs read-only để tránh cần privileged Pod.
- `PYTHONDONTWRITEBYTECODE=1` tránh tạo bytecode cache trong root filesystem chỉ đọc.
- API probes chỉ gọi `/healthz` và `/readyz`; endpoint `/fail` **không tham gia** probe evaluation.
- App **không tính probe/metrics requests vào counter nghiệp vụ demo**, tránh để health checks làm sai success ratio.
- Metrics chỉ có label `code` với ba giá trị cố định: giảm cardinality và dễ diễn giải.
- Biến `counts` chỉ lưu trong memory của **một process**; restart/Pod replacement làm counter reset.
- `ThreadingHTTPServer` và mutex giúp cập nhật counter an toàn hơn khi có vài requests đồng thời.
- NGINX/service mesh/Ingress/OTel không được triển khai trong lab này; mục tiêu là học phân biệt layers.

**Rủi ro compatibility:** Các image/runtime/platform policies có thể khác; nếu Pod không Ready, đọc Events/Pod logs/Node trước khi nới quyền. Không biến bài thành thử nghiệm tắt SecurityContext hoặc cài monitoring stack ngoài phạm vi.

### 11.6. Kiểm tra dry-run và apply

```bash
kubectl --context kind-observe-lab -n observability-lab \
  apply --dry-run=server -f demo-app.yaml -o name

kubectl --context kind-observe-lab -n observability-lab \
  diff -f demo-app.yaml
```

`kubectl diff` có thể trả exit code 1 chỉ vì có khác biệt. Server dry-run xác nhận API admission/schema, **không chứng minh image pull/process runtime thành công**.

Sau khi xác minh cluster/context và namespace:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  apply -f demo-app.yaml

kubectl --context kind-observe-lab -n observability-lab \
  rollout status deployment/demo-web --timeout=180s

kubectl --context kind-observe-lab -n observability-lab \
  get deployment,pods,service -o wide
```

Nếu rollout timeout, **không tuyên bố lab thành công**. Tiếp tục xem describe Events/logs theo phần troubleshooting; không chạy stress/load.

### 11.7. Quan sát từ Deployment xuống Pod

```bash
kubectl --context kind-observe-lab -n observability-lab \
  describe deployment demo-web

kubectl --context kind-observe-lab -n observability-lab \
  get pods -l app=demo-web -o wide

kubectl --context kind-observe-lab -n observability-lab \
  get pods -l app=demo-web \
  -o custom-columns=NAME:.metadata.name,PHASE:.status.phase,NODE:.spec.nodeName

kubectl --context kind-observe-lab -n observability-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Kỳ vọng khi image pull thành công:

- Deployment `READY 1/1`.
- Một Pod Running/Ready.
- Pod có Node được gán.
- Events có thể có Scheduled, Pulling/Pulled, Created/Started; không bắt buộc có đủ Events nếu retention/aggregation khác.

**Không kết luận ứng dụng SLI tốt chỉ từ 1/1 Ready**. Tiếp theo ta cố tình gọi một endpoint lỗi.

### 11.8. Kiểm tra EndpointSlice

```bash
kubectl --context kind-observe-lab -n observability-lab \
  get endpointslices -l kubernetes.io/service-name=demo-web -o wide

kubectl --context kind-observe-lab -n observability-lab \
  describe service demo-web
```

Kỳ vọng EndpointSlice có endpoint phù hợp Pod demo. Nếu không có, đọc Pod readiness, selectors/labels, Service targetPort và namespace. **Service tồn tại không tự bảo đảm endpoints Ready**.

### 11.9. Mở port-forward, không expose Internet

Ở **terminal A**:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  port-forward service/demo-web 18080:8080
```

Giữ terminal A chạy; `kubectl port-forward` là một kết nối tạm, không tạo Ingress hoặc LoadBalancer public. Không thay bằng `--address 0.0.0.0` nếu không có yêu cầu; dùng localhost an toàn hơn.

Ở **terminal B** trên cùng máy:

```bash
curl -sS -i --max-time 5 http://127.0.0.1:18080/healthz

curl -sS -i --max-time 5 http://127.0.0.1:18080/readyz

curl -sS -i --max-time 5 http://127.0.0.1:18080/
```

Kỳ vọng các endpoint trên trả 200 khi app healthy. Nếu port 18080 trên máy local đã bị chiếm, chọn một port local khác và cập nhật lệnh curl; không kill process khác chỉ để giải phóng port.

### 11.10. Tạo một lỗi ứng dụng có kiểm soát

Vẫn tại terminal B:

```bash
curl -sS -i --max-time 5 http://127.0.0.1:18080/fail
```

Kỳ vọng:

```text
HTTP/1.0 503 Service Unavailable
...
{"route": "/fail", "status": 503}
```

**Đây là lỗi có chủ đích ở demo endpoint**, không phải Node/Service/PSA/CSI outage. Đường `/fail` trả 503 nhưng `/healthz`/`/readyz` vẫn 200, nên Pod có thể tiếp tục Ready. Đó là bài học trung tâm: **workload health không đồng nghĩa mọi request business thành công**.

Không chạy `/fail` trên service production bất kỳ; endpoint này chỉ có trong mã lab.

### 11.11. Đọc trực tiếp metrics của ứng dụng

```bash
curl -sS --max-time 5 http://127.0.0.1:18080/metrics
```

Ví dụ sau một request `/` và một `/fail`:

```text
# HELP demo_http_requests_total Demo HTTP requests
# TYPE demo_http_requests_total counter
demo_http_requests_total{code="200"} 1
demo_http_requests_total{code="404"} 0
demo_http_requests_total{code="503"} 1
```

**Số thực tế có thể khác** nếu bạn đã gọi endpoints thêm hoặc process bị restart. Cách đọc:

- Counter 200 tăng theo requests demo thành công.
- Counter 503 tăng khi gọi `/fail`.
- Health checks và metrics scrapes **không** làm tăng counters trong mã demo.
- Đây là metrics **ở một process/Pod**, chưa phải aggregate toàn Service hoặc một Prometheus timeseries.

Nếu counter reset về 0, kiểm tra Pod replacement/restart; **không kết luận traffic đã biến mất** mà quên process memory không bền vững.

### 11.12. Đọc JSON logs cùng request

```bash
kubectl --context kind-observe-lab -n observability-lab \
  logs deployment/demo-web -c app --since=10m --timestamps --tail=100
```

Khi chỉ một Pod, `logs deployment/demo-web` có thể chọn Pod phù hợp. Nếu nhiều Pods, cần chọn **Pod name cụ thể** để tránh hiểu nhầm đã thu tất cả logs.

Log mẫu:

```json
{"ts_unix":1795926000.0,"level":"ERROR","event":"demo_request","route":"/fail","status_code":503,"duration_ms":0.324}
```

Thời gian, duration và số liệu trong log trên chỉ minh họa. Đối chiếu:

| Nguồn | Điều nhìn thấy | Kết luận |
|---|---|---|
| Deployment | 1/1 Ready | Kubernetes workload đã đáp ứng readiness |
| Pod | Running, Ready | Process/Pod đang phục vụ theo probe |
| EndpointSlice | Có backend | Service có endpoint được công bố |
| curl /healthz | HTTP 200 | Health endpoint còn hoạt động |
| curl /fail | HTTP 503 | Một request ứng dụng bị lỗi có chủ đích |
| /metrics | Counter 503 tăng | Application error signal đã được instrument |
| stdout log | event demo_request, status=503 | Có context của request bị lỗi |

**Đừng nói “Kubernetes health checks sai”**: chúng đang trả lời câu hỏi healthz/readyz được ứng dụng định nghĩa. Khi cần business success, phải tạo SLI/probe phù hợp.

### 11.13. Có cần kubectl top trong lab không?

Có thể thử **chỉ đọc**:

```bash
kubectl --context kind-observe-lab top nodes

kubectl --context kind-observe-lab -n observability-lab top pods
```

Trong kind cluster trống, Metrics Server thường không có sẵn, nên lệnh có thể báo Metrics API not available. **Đây là một finding đúng**: bạn đã xác định giới hạn nguồn telemetry.

Không tự cài Metrics Server dùng cấu hình bỏ qua TLS verification/permission rộng chỉ để “làm bài pass”. Bài đã có app metrics/Pod state/logs mà không cần metrics-server.

### 11.14. Tùy chọn: so sánh replicas trước/sau scale

Nếu muốn minh họa desired state reconciliation, có thể thực hiện **chỉ trong cluster kind lab**:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  scale deployment/demo-web --replicas=2

kubectl --context kind-observe-lab -n observability-lab \
  rollout status deployment/demo-web --timeout=180s

kubectl --context kind-observe-lab -n observability-lab \
  get pods -l app=demo-web -o wide
```

Khi có hai replicas:

- Deployment có thể đạt `2/2 Ready`.
- Mỗi Pod có **counter in-memory riêng**.
- Port-forward tới Service có thể đi tới **một backend**; gọi /metrics vài lần không tự aggregate counters giữa hai Pods.
- Metrics backend thực cần scrape cả Pods/targets rồi sum theo nhãn phù hợp để đo Service aggregate.

Hoàn nguyên lab:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  scale deployment/demo-web --replicas=1

kubectl --context kind-observe-lab -n observability-lab \
  rollout status deployment/demo-web --timeout=180s
```

**Scale xuống có thể xóa Pod chứa counters**: chúng chỉ ở memory, không persist. Đó là khác biệt giữa API state, app local metrics và long-term observability backend.

### 11.15. Cleanup an toàn

Ngừng port-forward ở terminal A bằng **Ctrl+C**. Trên **kind cluster thuộc riêng bạn**, xác minh:

```bash
kubectl --context kind-observe-lab cluster-info

kubectl --context kind-observe-lab -n observability-lab \
  get deployment,service,pods
```

Xóa đúng hai objects trong manifest:

```bash
kubectl --context kind-observe-lab -n observability-lab \
  delete -f demo-app.yaml
```

Nếu namespace chỉ thuộc lab và không còn dữ liệu/tài nguyên khác:

```bash
kubectl --context kind-observe-lab \
  delete namespace observability-lab
```

Chỉ khi **cả cluster kind** là tài nguyên disposable do chính bạn tạo:

```bash
kind delete cluster --name observe-lab
```

Lệnh cuối xóa toàn bộ cluster kind, không chỉ namespace. **Không làm vậy với cluster dùng chung hoặc chưa xác minh ownership.**

### 11.16. Lab chứng minh điều gì, và chưa chứng minh gì?

Lab **chứng minh trong phạm vi được thực thi thành công**:

- Desired replicas và observed Pod readiness được xem từ Kubernetes API.
- Service/EndpointSlice cho thấy backend gắn với Pod.
- HTTP 503 có thể xuất hiện khi Pod vẫn Ready.
- Structured app logs và app counters mô tả cùng lỗi nghiệp vụ.
- Metrics Server có thể không có trong kind, nhưng observability không giới hạn ở `kubectl top`.

Lab **không chứng minh**:

- Prometheus/OTel đã scrape/ship metrics/traces.
- SLO/availability production và error budget.
- Ingress/LB/network path người dùng thực.
- Multi-zone HA, HPA/Cluster Autoscaler.
- Control plane/etcd latency và cloud provider metrics.
- NetworkPolicy/CSI/Security telemetry đã được enforce.

Ghi rõ output thực tế và những bước chưa chạy. **Không báo “lab đã pass” nếu chỉ đọc manifest**.

## 12. Quy trình chẩn đoán sự cố theo lớp

### 12.1. Từ triệu chứng người dùng tới giả thuyết hạ tầng

Khi nhận cảnh báo “checkout lỗi” hoặc “Pods Pending tăng”, trước tiên:

1. **Xác nhận tác động:** error rate/latency/failed transactions đang tăng thật hay chỉ mất telemetry?
2. **Xác định phạm vi:** một route, một version, một namespace, một Node/zone hay toàn cluster?
3. **Đặt mốc thời gian:** lỗi bắt đầu khi nào, so với deployments/infra changes/traffic peaks?
4. **Quan sát từ ngoài vào trong:** user/app → Service/Pod/workload → Node/CSI/CNI → control plane, hoặc bắt đầu từ lớp có symptom rõ.
5. **Xây giả thuyết có thể bác bỏ:** bằng chứng nào xác nhận/làm yếu giả thuyết?
6. **Hành động nhỏ, có owner và rollback:** không thay đổi nhiều controls cùng lúc.
7. **Xác minh hồi phục ở cả app SLO và workload/hạ tầng**.

**Đừng bắt đầu incident bằng “xóa tất cả Pods để thử lại”**. Điều đó phá bằng chứng, có thể xóa ephemeral data và tăng disruption.

### 12.2. Cây quyết định tổng quát

```mermaid
flowchart TD
    A["Alert hoặc user báo lỗi"] --> B{"App SLI và synthetic probe<br/>có xác nhận vấn đề?"}
    B -->|"Không / thiếu data"| C["Kiểm tra telemetry gap,<br/>scope và timestamp"]
    B -->|"Có"| D{"Ảnh hưởng một service<br/>hay nhiều service?"}
    D -->|"Một service"| E["Deployment revision, Pods Ready,<br/>Service endpoints, app traces/logs"]
    D -->|"Nhiều service"| F["Shared Node/zone/CNI/DNS/CSI,<br/>control plane, external deps"]
    E --> G{"Pod không Ready<br/>hoặc bị restart?"}
    G -->|"Có"| H["Pod conditions, lastState,<br/>events, previous logs, limits"]
    G -->|"Không"| I["App endpoint/DB/queue,<br/>errors, latency, traces"]
    F --> J{"Nhiều Pod cùng Node<br/>và pressure?"}
    J -->|"Có"| K["Node kubelet/CRI, disk/memory,<br/>platform investigation"]
    J -->|"Không"| L["Shared network, provider,<br/>DNS, storage, dependency"]
    C --> M["Xác minh nguồn metric/log/tracing<br/>và fallback observation"]
    H --> N["Giả thuyết → hành động duyệt → kiểm chứng"]
    I --> N
    K --> N
    L --> N
    M --> N
```

Cây này không khẳng định mọi lỗi chỉ có một root cause. Ví dụ Node DiskPressure và ứng dụng write errors có thể đồng thời xuất phát từ log volume tăng mạnh; việc xử lý sai log retention có thể tái diễn sự cố.

### 12.3. P0/P1: ảnh hưởng người dùng lớn

Khi SLO burn rate cao:

- Xác minh **nguồn cảnh báo** và request volume.
- Kiểm tra có đang deploy/rollout/config change song song không.
- Đọc số Pods Ready/Service endpoints, hạ tầng shared.
- Xác định on-call của app, platform, storage/network/dependency khi cần.
- Ưu tiên khôi phục dịch vụ theo runbook có phê duyệt.
- Đóng băng thay đổi không thiết yếu nếu được incident commander chỉ đạo.
- Lưu bằng chứng tối thiểu trước khi các Pods biến mất.

**Không chờ thu đủ mọi metric mới bắt đầu hành động an toàn rõ ràng** khi user impact lớn. Quan sát hỗ trợ quyết định, không trở thành trở ngại kéo dài phục hồi.

### 12.4. Pod Pending: tách scheduling khỏi runtime

Trình tự:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> \
  -o jsonpath='{.spec.nodeName}{"\n"}{.status.phase}{"\n"}'
```

- **Không có Node, FailedScheduling:** resource requests, taints, affinity, topology spread, volume binding.
- **Đã có Node, ContainerCreating:** image pull, CNI/sandbox, volume attach/mount, runtime.
- **Đã start rồi CrashLoop:** process exit, config, probes, OOM, app dependency.

**Không tăng Node count** nếu Pod Pending vì PVC chỉ bind ở zone không có eligible Nodes, hoặc required affinity không cho vào Node mới.

### 12.5. Pod CrashLoopBackOff: lộ trình rõ

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> \
  --previous --timestamps --tail=200
```

Đọc:

- `lastState.terminated.reason/exitCode/finishedAt`.
- OOMKilled vs app error vs liveness kill.
- Environment/config/Secret mounts đúng chưa (không in giá trị Secret).
- Startup/readiness/liveness thresholds và logs.
- Image version/command/workingDirectory, filesystem permissions.
- Node pressure và deployment events.

Lỗi `CrashLoopBackOff` có thể là **hậu quả**: Pod restart vì liveness probe đang kiểm DB ngoài cluster, trong khi DB mới là root cause.

### 12.6. ImagePullBackOff: ứng dụng chưa chạy

Nếu Events nói registry auth/manifest not found/rate limit/network timeout:

- Kiểm tra image repository/tag/digest trong spec.
- Xác minh imagePullSecret tồn tại và ServiceAccount/Pod references đúng (không in secret).
- Xem registry availability/proxy/DNS/network.
- Phân biệt image architecture mismatch/node OS.
- Liên hệ image promotion pipeline và deployment revision.

**Không xem app logs như nguồn chính** khi container chưa được pull hoặc chưa được tạo.

### 12.7. OOMKilled và Node MemoryPressure

Quan sát một OOM:

```text
Pod lastState: reason=OOMKilled
Container limit: 128Mi
Usage trước khi chết: 120Mi, sample cách nhau 30s
Node Ready, MemoryPressure=False
```

Kết luận đúng: container đã bị OOM kill theo runtime/kubelet evidence. **Không thể loại trừ spike vượt 128Mi nằm giữa samples**. Nên:

1. Xem memory profile/GC/heap/caches theo app.
2. So requests/limits/actual peaks.
3. Xem request rate/traffic spikes.
4. Đánh giá cần sửa leak, giảm concurrency hay điều chỉnh limits.
5. Test canary và theo dõi p95/error rate sau thay đổi.

Nếu Node MemoryPressure=True và nhiều Pods bị evict, phạm vi điều tra rộng hơn container limit.

### 12.8. Service có endpoints nhưng HTTP lỗi

Quan sát:

```text
Deployment: 3/3 Ready
Service: 3 ready endpoints
Client: 10% HTTP 503
```

Ưu tiên:

- Phân loại 503 do app, gateway/mesh hay external LB.
- Xem per-route/per-version/per-zone error rate.
- Đối chiếu trace spans và app logs.
- Xem timeout/retry policies, connection pool saturation, queues.
- Kiểm tra có endpoint mới liên quan rollout chưa warm up.
- Test đường **người dùng thật**, không chỉ port-forward.

Không tự restart toàn bộ Pods chỉ vì Service có lỗi; nếu root cause DB pool, restart đồng loạt có thể làm connection storm.

### 12.9. DNS failures

Nếu nhiều applications cùng báo resolve timeout:

1. Kiểm tra CoreDNS endpoints/Pods và health metrics theo quyền.
2. Xem NetworkPolicy/CNI changes gần thời điểm lỗi.
3. Xác minh DNS upstream/Node resolver và network.
4. Phân biệt FQDN sai của một service với lỗi DNS chung.
5. Xem latency/error của DNS requests và retries trong app.

Nếu chỉ một Pod có DNS config khác, kiểm tra `dnsPolicy`/`dnsConfig` của Pod đó trước khi thay CoreDNS cluster-wide.

### 12.10. Volume mount và data corruption là hai lớp

Một Pod ContainerCreating vì `FailedAttachVolume` có thể do CSI/backend, topology hoặc volume còn attached nơi cũ. **Đừng force detach RWO volume** khi writer cũ có thể còn hoạt động.

Một Pod Running nhưng DB không thể đọc data files có thể do **permissions, filesystem corruption hoặc application schema**. Volume mount success không chứng minh dữ liệu toàn vẹn. Cần storage/app owner và backup/restore plan riêng.

### 12.11. Kube-apiserver lỗi nhưng app vẫn phục vụ

Nếu `kubectl get pods` timeout trong một phút nhưng synthetic probes từ ngoài vẫn thành công:

- Kiểm tra kubeconfig/VPN/client network vs API server availability.
- Dùng platform monitoring của API server/admission/etcd.
- Theo dõi app SLO độc lập để biết user impact.
- Xem khả năng controller reconcile/scale/replace Pod trong giai đoạn lỗi.

**Không tuyên bố “không có incident” chỉ vì user chưa thấy lỗi**, bởi mất control plane có thể làm cluster không tự chữa sự cố mới.

### 12.12. Có dashboard nhưng query mất data

Nếu biểu đồ hôm nay trống:

- Kiểm tra query labels/metric name/schema thay sau nâng cấp.
- Kiểm tra target `up`, scrape failures, collector logs.
- Kiểm tra retention/remote write/TSDB capacity.
- Xác minh timestamp/time range của dashboard.
- So với Kubernetes API read-only commands và synthetic probes.

**Không điền số 0 tùy tiện** vào trống dữ liệu, vì có thể biến mất telemetry thành “traffic/latency=0” giả.

### 12.13. Phân loại theo phạm vi lỗi

| Phạm vi | Nghi vấn ưu tiên | Evidence |
|---|---|---|
| Một endpoint, nhiều Pods | App code/dependency/feature flag | Traces/route metrics/logs |
| Một image revision | Rollout/config/image regression | ReplicaSet/deployment history |
| Một Pod | Crash/OOM/config/volume/local dependency | LastState, previous logs, Pod events |
| Một Node, nhiều namespaces | kubelet/CRI/Node pressure/CNI/CSI | Node conditions, co-located Pod events |
| Một zone | Capacity, PV topology, provider network | Node labels/zone, CSI/storage |
| Nhiều namespaces cùng DB | Shared dependency outage | DB metrics, tracing |
| Toàn cluster API lỗi | API server/etcd/admission/APF | Control plane metrics/audit |
| Dashboard mất dữ liệu, app vẫn khỏe | Collector/scrape/TSDB | up, ingest lag, synthetic probe |

**Bảng chỉ giúp lập giả thuyết**, không thay bằng chứng. Một lỗi network global có thể xuất hiện như lỗi của một route duy nhất nếu chỉ route đó gọi dependency bị ảnh hưởng.

## 13. Alerting, dashboard và các mối liên hệ hữu ích

### 13.1. Ba tầng cảnh báo

Thiết kế alert nên phân loại:

1. **User-impact paging:** SLO burn rate, checkout error ratio, latency vượt objective có traffic đủ lớn.
2. **Risk/capacity alerts:** Node DiskPressure, PDB budget cạn trước maintenance, HPA đạt maxReplicas trong tải tăng, PVC gần đầy.
3. **Telemetry health alerts:** mất scrape targets trọng yếu, log collector drops, trace ingestion lỗi, API audit pipeline không còn ghi.

Ba tầng có urgency và người nhận khác nhau. **Không page on-call ứng dụng mỗi lần một Pod restart một lần** khi Deployment có replicas thay thế và SLO vẫn ổn.

### 13.2. Dashboard theo luồng quyết định

Một dashboard dịch vụ nên từ trên xuống:

```text
Top row: SLO / user impact
  availability, latency, traffic, errors, error budget

Second row: application internals
  endpoint breakdown, dependency latency, queue lag

Third row: Kubernetes workload
  desired/ready/available replicas, Pod restarts, rollout

Fourth row: infrastructure
  Node pressure, CPU/memory/disk, CSI/CNI metrics

Fifth row: telemetry integrity
  scrape health, ingest lag, missing signals
```

Không xếp mọi thông số hạ tầng lên đầu làm che triệu chứng user-facing. Khi đi từ user SLO xuống Node metrics, ta giải thích **tại sao một thay đổi hạ tầng liên quan trải nghiệm người dùng**.

### 13.3. Khi nào dùng threshold resource?

Resource alerts nên có ngưỡng phản ánh hậu quả:

- NodeDiskPressure=True kéo dài và có Pods bị ảnh hưởng.
- PVC free space thấp **và** dự báo cạn trước thời gian phản ứng.
- HPA at maxReplicas **và** latency/errors/saturation tăng.
- CPU throttling tăng cùng tail latency, không chỉ CPU usage cao.

Một ngưỡng 80% memory không áp dụng đồng nhất cho **RSS, working set, JVM heap, Node memory, cgroup memory**. Xác định denominator và metric semantics trước khi alert.

### 13.4. Alert routing và inhibition

Một sự cố CNI có thể tạo hàng trăm Pod warnings. Hệ thống alert nên:

- Gộp nhóm alerts theo cluster/zone/service/root symptom.
- Ưu tiên một alert nguyên nhân/hạ tầng khi đã đủ bằng chứng và có owner.
- Inhibit các alerts phụ thuộc rõ khi có alert cha đang active, nhưng không che user SLO.
- Dùng silence có thời hạn và audit during planned maintenance.
- Gửi kèm dashboard/runbook, không chỉ “FIRING”.

**Không silence toàn bộ production alerts vô thời hạn** chỉ để giảm noise; sẽ làm mất khả năng phát hiện sự cố thật.

### 13.5. Triển khai thay đổi observability cũng phải có rollout

Thay scrape interval, histogram buckets, labels hoặc OTel sampling có thể:

- Tăng ingest/storage cost.
- Làm alert rules/query cũ mất dữ liệu.
- Gây collector CPU/memory pressure.
- Thay đổi ý nghĩa SLI vì route/status cardinality.
- Làm mất correlation với traces/logs.

Quy trình: review source → staging/canary → đo dữ liệu và chi phí → rollout có version → kiểm tra alerts → rollback nếu mất signals. Observability là **hạ tầng sản xuất** chứ không phải chỉ là trang dashboard.

### 13.6. Bảo vệ tính riêng tư

Tránh:

- Raw URL chứa customer ID/phone/email làm Prometheus label.
- Query parameters, Authorization header hoặc Secret values trong logs.
- Trace attributes chứa token/bank details.
- Heap dumps không có encryption/access/retention.
- Node-wide log access cho người chỉ phụ trách một namespace.

Dùng route templates, redact, attribute filtering, RBAC, encryption và retention. Incident analysis không được trở thành nguyên nhân rò rỉ dữ liệu.

### 13.7. Bằng chứng hồi phục phải có hai tầng

Sau sửa sự cố, xác nhận:

**Kubernetes:** Pod Ready/Available counts, Node conditions, EndpointSlices, CSI/CNI, controllers ổn định.

**Ứng dụng/người dùng:** error ratio/latency trở lại SLO, synthetic transactions thành công, queue lag giảm, DB replication/quorum hồi phục và không còn backlog nguy hiểm.

Nếu Pods 3/3 Ready nhưng payment errors vẫn 10%, **chưa thể tuyên bố incident resolved**.

## 14. Runbook production: kiểm tra sức khỏe theo từng lớp

### 14.1. Điều kiện trước khi đọc thông tin

Runbook này chủ yếu dành cho **quan sát read-only**, không phải hướng dẫn thay đổi trạng thái cluster tùy tiện. Trước khi dùng:

- Xác nhận cluster/context, environment và namespace.
- Xác nhận bạn có quyền đọc đúng resources/logs; không nâng lên cluster-admin nếu thiếu.
- Xác định thời gian sự cố theo UTC và timezone của dashboard.
- Biết owner của workload và hệ thống monitoring.
- Ghi lại user impact nếu có: success ratio, latency, failed business operations.
- Kiểm tra data sensitivity trước khi chia sẻ PodSpec/logs/traces.

**Mọi hành động thay đổi** như scale, rollout undo, uncordon, xóa Pod/PVC, sửa probes hoặc policy đều cần change/incident owner theo quy trình. Không tự chạy từ tài liệu học.

### 14.2. Bước 1 — Kiểm tra SLI và dấu hiệu bên ngoài

Điền:

```text
Service / route / business transaction:
Expected SLO:
Observed success ratio:
Observed p95/p99 latency:
Current request rate / sample volume:
Affected regions / user segments:
Independent synthetic probe:
Start time and duration:
Recent changes:
```

Nếu error rate tăng ở một route duy nhất, không vội kết luận cluster toàn vùng bị lỗi. Nếu dashboard không có data, kiểm tra collector pipeline và probe độc lập.

### 14.3. Bước 2 — Snapshot Kubernetes workload

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get deployment,statefulset,daemonset,job,cronjob,pods,hpa,pdb -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get service,ingress,pvc -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -o wide
```

Không phải resource nào cũng có trong mọi namespace; `No resources found` cho một loại không nhất thiết là lỗi. Nếu `Forbidden`, ghi nhận RBAC limitation thay vì kết luận resource down.

### 14.4. Bước 3 — Deployment, ReplicaSet và revisions

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe deployment <DEPLOYMENT_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get replicasets -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  rollout history deployment/<DEPLOYMENT_NAME>
```

Trả lời:

- Spec replicas so với Ready/Available khác nhau thế nào?
- Update revision nào đang triển khai?
- Có Pod mới bị probe fail/image pull/OOM không?
- Có `ProgressDeadlineExceeded` hay `minReadySeconds` gây chậm?
- HPA có điều chỉnh replicas cùng lúc?
- Có GitOps/Helm/operator reconcile thay đổi lại không?

### 14.5. Bước 4 — Điều tra Pod/container

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  logs <POD_NAME> -c <CONTAINER_NAME> \
  --since=15m --timestamps --tail=200

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp
```

Nếu container restart, thử `logs ... --previous` nếu còn instance. Đối chiếu Pod conditions, `lastState`, `restartCount`, image/version, volumeMounts, probes và Node assignment.

**Đừng tìm app stack trace trong một container chưa bao giờ tạo thành công.** Lỗi ImagePullBackOff/FailedMount cần Events/runtime/registry/CSI evidence.

### 14.6. Bước 5 — Node và tài nguyên

```bash
kubectl --context <APPROVED_CONTEXT> \
  get nodes -o wide

kubectl --context <APPROVED_CONTEXT> \
  describe node <NODE_NAME>

kubectl --context <APPROVED_CONTEXT> \
  top nodes
```

Lệnh `top` chỉ khả dụng nếu Metrics API được cung cấp. Nếu không có, dùng dashboard/resource metrics backend của platform hoặc chỉ ghi rõ “không đo được usage từ metrics.k8s.io”. Không coi lỗi top là Node chết.

So sánh:

- Node pressure, readiness, taints, maintenance state.
- Capacity/Allocatable vs Pod requests.
- Usage CPU/memory theo thời gian.
- Disk/storage saturation, PID pressure.
- Pods cùng Node có pattern lỗi chung không.

### 14.7. Bước 6 — Network/Service và storage

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  describe service <SERVICE_NAME>

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get endpointslices -l kubernetes.io/service-name=<SERVICE_NAME> -o wide

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get networkpolicies

kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  get pvc -o wide
```

Câu hỏi:

- Service có đúng ready backends không?
- Có port/targetPort mismatch không?
- CNI/NetworkPolicy/mesh policy thay đổi gần lúc sự cố không?
- DNS resolution có lỗi hay chỉ app timeout?
- PVC Bound/mount có ổn, driver/backend có Multi-Attach/FailedMount không?

**Không thay policy mạng hoặc xóa PVC trên production để thử một giả thuyết chưa xác minh.**

### 14.8. Bước 7 — Application request và dependency signals

Xem:

- Error ratio/latency theo **route và phiên bản**.
- Trace IDs của một nhóm requests bị lỗi.
- Structured app logs gắn request IDs, không lộ secrets.
- Dependency error/latency: DB, cache, queue, external provider.
- Thread pool/concurrency/connection pool/queue depth.
- Response distributions, đặc biệt tail latency.

Nếu error chỉ trên một route sau một feature flag update, Kubernetes infrastructure có thể chỉ là nền không liên quan trực tiếp. Điều tra code/config/dependency trước khi restart Pods.

### 14.9. Bước 8 — So sánh với control plane

Nếu nhiều namespaces/Nodes bị ảnh hưởng:

- Kubernetes API server errors/latency/admission status.
- Scheduler Pending/FailedScheduling trend.
- Controllers observedGeneration lag và reconciliation errors.
- etcd health qua platform.
- API audit/config changes khi được phép.

Trong managed Kubernetes, chỉ đọc thông tin provider được cấp; không giả định quyền vào etcd/kube-apiserver host.

### 14.10. Bước 9 — Xây giả thuyết và hành động có kiểm soát

Mẫu:

```text
Symptom:
Scope/time:
Hypothesis A:
Evidence supporting A:
Evidence against A:
Safest read-only next check:
Proposed change and owner:
Expected positive effects:
Failure/stop conditions:
Rollback:
Verification SLI and Kubernetes status:
```

Nếu cần sửa, **chỉ một thay đổi rõ nguyên nhân một lần** theo runbook đã duyệt. Ví dụ hạ một image revision có thể là phương án rollback, nhưng không làm nếu image cũ không tương thích schema dữ liệu mới.

### 14.11. Bước 10 — Xác minh thật sự phục hồi

Điều kiện kết thúc:

- Ứng dụng user-facing success/latency ổn định đủ cửa sổ quan sát.
- Queue/dependency backlog và retries về mức chấp nhận.
- Deployment/StatefulSet desired vs available ổn, Pod restarts không tăng bất thường.
- Node pressure/CSI/CNI/DNS ổn theo evidence.
- Telemetry pipeline hoạt động; không phải “mọi chart trống”.
- Nếu rollback, source of truth/GitOps/Helm nhất quán với trạng thái đã chạy.
- Có postmortem/learning actions để tránh tái diễn.

**Không đóng incident chỉ vì lệnh `kubectl get pods` hiện toàn Running** nếu request errors hoặc nghiệp vụ chưa hồi phục.

### 14.12. Quy trình riêng cho thiếu telemetry

Nếu Prometheus/log backend down:

1. Xác minh đây là collector outage hay application outage bằng synthetic probe/kubectl.
2. Kiểm tra target discovery/scrape/ingest/remote-write metrics nếu có.
3. Giữ những sources khác: Events, API status, provider health, app logs, external probes.
4. Không tự gắn `NoData = OK` cho SLO alerts.
5. Theo incident process của observability platform; cần khôi phục telemetry và đánh dấu vùng dữ liệu bị mất.

**Đừng tạo “success” giả bằng cách nội suy khoảng trống mà không gắn chú thích**. Sau incident, báo cáo mức độ thiếu dữ liệu trong timeline.

### 14.13. Checklist bàn giao on-call

| Mục | Đã xác minh | Người sở hữu |
|---|---|---|
| Cluster/context đúng | Context và namespace được chỉ định | On-call app |
| Business SLI bị ảnh hưởng? | SLO/error/latency/traffic | Service owner |
| Deployment rollout state | Revisions, ready/available | App owner |
| Pod/container failures | LastState/Events/logs | App + platform |
| Node conditions | Ready/pressure/requests/usage | Platform |
| Service endpoints | EndpointSlice/port readiness | App/network |
| DNS/CNI | Resolution/policy/connectivity | Network/platform |
| PVC/CSI | Mount/data integrity | Storage |
| Dependencies | DB/queue/external calls | Dependency owner |
| Control plane | API/scheduler/controller/etcd | Platform/provider |
| Telemetry health | Scrape/ingest/logs/traces | Observability |
| Recovery verification | User SLI + workload state | Incident commander |

## 15. Tình huống vận hành theo các lớp

### 15.1. Tình huống A — Pod Running nhưng readiness false

Deployment `READY 0/3`, các Pods vẫn ở phase Running. Liveness vẫn pass, readiness probe `/readyz` trả 503 vì app chưa load cấu hình.

**Phân tích:** Process sống nhưng không sẵn sàng nhận traffic; ứng dụng có thể thiếu config/secret/dependency. Đọc Pod conditions, readiness failure Events và logs. **Không tự tăng liveness threshold để “sửa readiness”** nếu nguyên nhân không liên quan.

### 15.2. Tình huống B — Deployment 3/3 nhưng lỗi checkout

Mọi Pods Ready, EndpointSlices đầy đủ, nhưng checkout error ratio 15%. Traces cho thấy payment provider latency tăng.

**Phân tích:** Kubernetes healthy không chứng minh business success. SLI/tracing/dependency metrics dẫn tới root cause; restart Deployment không tự sửa provider.

### 15.3. Tình huống C — Node Ready nhưng Pod Pending

Node reports Ready, CPU usage thấp. Pod mới request 4 CPU trong khi Node chỉ còn 1 CPU Allocatable trừ requests; `FailedScheduling: Insufficient cpu`.

**Phân tích:** Scheduler dùng requests/allocatable và constraints, không phải chỉ instantaneous CPU usage. Cần sizing/capacity plan, không sửa fake resource requests tùy tiện.

### 15.4. Tình huống D — Pod CrashLoopBackOff do process exit 1

Container repeatedly exits 1 vì thiếu ENV var, Pod restartCount tăng. App previous logs ghi config validation failed.

**Phân tích:** Đây là vấn đề app/config ở container startup, không phải Node NotReady. Xem ConfigMap/Secret references **không in values** và source manifest.

### 15.5. Tình huống E — Exit 137 không phải lúc nào cũng OOM

Container terminated exit 137; người trực kết luận memory leak. Nhưng `reason` không phải OOMKilled, và Pod bị force terminated trong maintenance.

**Phân tích:** Exit code 137 thường liên quan SIGKILL, cần thêm termination reason/Events/Node timeline. Không khẳng định OOM chỉ từ số.

### 15.6. Tình huống F — OOMKilled lặp dù Node còn memory

Container limit 128Mi, Node có hàng GiB RAM trống, app dùng 200Mi rồi OOMKilled.

**Phân tích:** Container memory limit vẫn được thực thi dù Node còn RAM. Cần app memory profiling/limit sizing, không lấy Node total capacity làm ngưỡng cho container.

### 15.7. Tình huống G — Liveness restart app khi DB unavailable

Mọi Pods liveness kiểm DB; DB tạm downtime khiến tất cả Pods restart, làm recovery khó hơn.

**Phân tích:** Probe contract sai có thể biến dependency outage thành restart storm. Cần phân biệt liveness (process tiến triển) với readiness (có thể phục vụ) và business SLI.

### 15.8. Tình huống H — Readiness quá dễ khiến app 500

Probe `/readyz` luôn 200 trước khi app load routes/cache. EndpointSlice đánh Pod Ready, client gọi endpoint thật nhận 500.

**Phân tích:** Phải điều chỉnh readiness theo điều kiện app sẵn sàng, thêm synthetic business probes; không đổ lỗi cho Kubernetes vì probe logic do app định nghĩa.

### 15.9. Tình huống I — Kube API chậm, Service vẫn phản hồi

`kubectl get pods` mất 10 giây, nhưng traffic qua Ingress tới Pod ổn định.

**Phân tích:** Control plane và dataplane khác nhau. Kiểm tra apiserver latency/APF/etcd, đồng thời giám sát user-facing SLI và khả năng autoscale/reconcile.

### 15.10. Tình huống J — Một Node NotReady, app vẫn còn 4/5 Pods

Node A mất heartbeat; một Pod trên A Unknown, còn 4 Pods trên B/C Ready, SLI chưa lỗi.

**Phân tích:** Hạ tầng có rủi ro và khả năng chịu lỗi giảm, dù user chưa bị ảnh hưởng. Theo dõi Node recovery/Pod rescheduling/PDB/capacity và chuẩn bị nếu load tăng.

### 15.11. Tình huống K — Node DiskPressure do container logs

Node filesystem gần đầy, Pod evictions xuất hiện. Logs của một service rất lớn sau khi bật DEBUG.

**Phân tích:** Observability có thể trở thành nguồn áp lực hạ tầng. Giảm log volume bằng config/rotation theo quy trình, không xóa runtime directories thủ công.

### 15.12. Tình huống L — kubectl top báo Metrics API not available

Trong kind, `kubectl get pods` hoạt động nhưng `kubectl top pod` lỗi.

**Phân tích:** Có thể chưa cài Metrics Server hoặc metrics API không healthy/RBAC hạn chế. Không kết luận cluster không có tài nguyên hay workload không chạy; dùng status/logs/synthetic app probes.

### 15.13. Tình huống M — Prometheus target up=1, app trả HTTP 500

Exporter trả metrics bình thường, `up=1`, nhưng service request metric có 5xx tăng.

**Phân tích:** Scrape health không đồng nghĩa application health. Cần SLI metrics và traces; exporter có thể sống độc lập với app.

### 15.14. Tình huống N — Dashboard trống nhưng service phục vụ bình thường

Prometheus remote write queue bị backpressure, dashboard không có samples trong 15 phút, nhưng synthetic probes bên ngoài vẫn 200.

**Phân tích:** Ưu tiên điều tra telemetry pipeline; ghi lại khoảng trống dữ liệu. Không kết luận service khỏe tuyệt đối chỉ từ probes, nhưng cũng không báo user outage không có bằng chứng.

### 15.15. Tình huống O — Pod restartCount=0 nhưng service đã bị gián đoạn

Deployment rollout thay toàn bộ Pods, Pod names mới đều restartCount=0, nhưng user errors tăng khi rollout vì warmup chậm.

**Phân tích:** Restart counter tính trên lifetime container/Pod; cần Pod churn, EndpointSlice readiness, rollout history và SLI theo thời gian.

### 15.16. Tình huống P — Kubernetes Events đã hết TTL

Sáng hôm sau, một Pod từng FailedScheduling nhưng Events không còn. Operator kết luận chưa hề có lỗi scheduler.

**Phân tích:** Events có retention giới hạn và có thể bị aggregate; cần long-term event collection/audit/metrics nếu yêu cầu incident review nhiều ngày.

### 15.17. Tình huống Q — StatefulSet 3/3 nhưng DB replication lag lớn

Ba Pods Ready, PVC Bound, nhưng follower sau 10 phút vẫn lag 10GB so với leader.

**Phân tích:** Pod Ready không thay application consistency. Cần DB quorum/replication metrics, lag alerts và operational runbook. Không roll hoặc delete PVC chỉ để giảm lag.

### 15.18. Tình huống R — Job Succeeded nhưng dữ liệu xuất thiếu

Kubernetes Job Complete=1, exit 0, nhưng CSV thiếu 20% records do app bỏ qua batch errors.

**Phân tích:** Job status chỉ là process completion. Business success SLI cần output correctness/completeness và validation logic.

### 15.19. Tình huống S — HPA tăng desired nhưng Pods Pending

Traffic tăng, HPA desired=12, Deployment ready=6, Pods mới Pending vì nodeAffinity/requests thiếu Nodes phù hợp.

**Phân tích:** HPA đưa ra desired replicas, scheduler/Cluster Autoscaler/CSI còn phải cung cấp placement; theo dõi SLO và topology. Không coi HPA hoạt động là scaling thành công.

### 15.20. Tình huống T — Service có ClusterIP nhưng không có endpoints

Service selector `app=api`, Pods có label `app=api-v2`. Service tồn tại nhưng EndpointSlice không có ready backends.

**Phân tích:** So Service selector và Pod labels, readiness conditions, không sửa DNS vì ClusterIP không có endpoint.

### 15.21. Tình huống U — DNS resolution fail ở một namespace

Chỉ một namespace mới triển khai egress NetworkPolicy deny DNS, còn các namespaces khác vẫn resolve.

**Phân tích:** Có thể network policy egress chặn DNS trên CNI hỗ trợ; kiểm rule/namespace selectors/ports. Không restart CoreDNS cluster-wide khi bằng chứng chỉ giới hạn một namespace.

### 15.22. Tình huống V — PVC Bound nhưng Pod ContainerCreating

PVC Bound tới RWO disk zone A, Pod được schedule ở Node A2 nhưng backend volume chưa detach từ Node A1; Pod báo Multi-Attach/FailedAttachVolume.

**Phân tích:** Scheduling đã xảy ra, CSI attach/detach mới là blocker; không force detach khi writer cũ có thể còn hoạt động.

### 15.23. Tình huống W — Zone-specific error sau rollout

App revision mới chỉ chạy ở zone B do topology. Error rate zone B cao, zone A bình thường, toàn Service error 3%.

**Phân tích:** Aggregate SLI che khu vực ảnh hưởng. Phân nhóm theo zone/revision trong phạm vi cardinality hợp lý, đối chiếu Node/CNI/CSI/dependency metrics.

### 15.24. Tình huống X — Histogram p99 sai khi cộng từng Pod

Dashboard lấy trung bình p99 của 10 Pods, nhưng một Pod nhận 90% traffic.

**Phân tích:** Percentiles không cộng/average trực tiếp để ra global percentile. Aggregate histogram buckets/appropriate distributions trước khi tính quantile.

### 15.25. Tình huống Y — Counter giảm sau restart

App `http_requests_total` từ 10.000 về 0 sau Pod restart, dashboard lấy delta thô thấy requests=-10.000.

**Phân tích:** Counter reset cần `rate/increase`, và churn/series identity vẫn cần xử lý. Không lấy giá trị tuyệt đối cuối trừ đầu như một phép đo chính xác khi restart.

### 15.26. Tình huống Z — Metrics cardinality bùng nổ

Developer dùng raw `user_id` và `request_id` làm Prometheus labels. TSDB tăng hàng triệu series, Prometheus lag.

**Phân tích:** Dùng route templates/low-cardinality labels cho metrics, correlation IDs trong logs/traces; áp budgets và label filtering, không ném toàn bộ yêu cầu nghiệp vụ vào metrics labels.

### 15.27. Tình huống AA — Trace missing vì propagation đứt

Trace từ API gateway dừng ở service A, nhưng service B có logs lỗi cùng khoảng thời gian. HTTP client giữa A/B không truyền `traceparent`.

**Phân tích:** Distributed tracing cần instrumentation và context propagation. Không thấy span B chưa có nghĩa B không được gọi; đối chiếu logs, request IDs và network evidence.

### 15.28. Tình huống AB — Alert cả nghìn Pod restarts sau Node outage

Một Node fail làm hàng trăm Pods bị reschedule. Alert per-Pod tạo spam dù root cause chung là Node/CNI incident.

**Phân tích:** Group/inhibit alerts theo root cause, nhưng vẫn giữ user SLO alert; không silence toàn bộ notifications hoặc che một incident độc lập.

### 15.29. Tình huống AC — API audit cho thấy cấu hình thay đổi

Error rate tăng sau khi Service targetPort đổi. API audit cho thấy một pipeline cập nhật Service lúc 12:05.

**Phân tích:** Thời điểm thay đổi là bằng chứng tương quan mạnh; xác minh actual Service endpoints/ports, app listener và rollback plan. Không tự gán lỗi cho cá nhân khi chưa phân tích change process.

### 15.30. Tình huống AD — Synthetic probe xanh nhưng khách hàng báo lỗi

Probe chỉ gọi `GET /healthz`, trong khi request thật `POST /checkout` cần database và payment gateway.

**Phân tích:** Probe không bao phủ business path. Thiết kế synthetic journey với data cô lập/có kiểm soát, không dùng tài khoản thanh toán thật hoặc tạo side effects ngoài ý muốn.

## 16. Bài tập thực hành, phân tích và thiết kế

### 16.1. Bài 1 — Vẽ sơ đồ bốn lớp

Vẽ một sơ đồ cho service `orders`:

- Client gọi `GET /orders/{id}` qua Ingress/LB.
- Service định tuyến tới hai Pods Deployment.
- Pods chạy trên Nodes khác nhau.
- Ứng dụng gọi database và queue.
- Control plane quản lý Pods/Nodes.

Ghi **một tín hiệu metrics, một log/Event và một phép kiểm tra trạng thái** ở mỗi lớp phù hợp. Tại sao bạn không vẽ Kubernetes API server như một thành phần phải đi qua của **mỗi HTTP request**?

### 16.2. Bài 2 — Phân loại signals

Hãy phân loại:

```text
kube_node_status_condition
http_requests_total
kubectl logs pod-x
kubectl get events
API audit log: user PATCH deployment
OpenTelemetry span payment-service
heap profile
```

Tín hiệu nào trả lời “có lỗi”, “lỗi ở đâu”, “ai đã thay đổi”, “hàm nào tiêu tốn CPU”? Tín hiệu nào không có retention dài mặc định?

### 16.3. Bài 3 — Running khác Ready

Pod phase `Running`, `ContainersReady=False`, Deployment `READY 1/2`. App có readiness probe gọi `/readyz`.

1. Có thể có bao nhiêu container đang chạy?
2. Cần xem fields nào trong Pod conditions?
3. Service endpoints có chắc gồm cả hai Pods không?
4. Nếu app `/healthz` trả 200, điều đó có giải thích readiness false không?

### 16.4. Bài 4 — Deployment desired vs available

Cho:

```yaml
spec:
  replicas: 5
status:
  replicas: 5
  readyReplicas: 3
  availableReplicas: 2
  updatedReplicas: 5
```

Hãy giải thích số nào biểu diễn:

- Desired.
- New template Pods.
- Ready.
- Available.

Vì sao `updatedReplicas=5` không chứng minh rollout đã hoàn thành tốt? Nếu có `minReadySeconds`, tại sao Ready và Available có thể khác nhau?

### 16.5. Bài 5 — ObservedGeneration

Deployment metadata.generation=17, status.observedGeneration=16. Đây có thể là dấu hiệu gì? Tại sao một khoảng trễ ngắn chưa chắc là incident? Khi nào bạn cần xem controller metrics/logs?

### 16.6. Bài 6 — Resource requests vs usage

Node có:

```text
CPU capacity:       8 cores
CPU allocatable:    7500m
Current requests:   6800m
CPU usage:          2100m
Pending Pod request: 1000m
```

Nếu không còn constraints khác, CPU requests có fit không? Vì sao “CPU usage chỉ 2100m nên chắc đủ” là suy luận thiếu? Điều gì khác ngoài CPU có thể tiếp tục chặn Pod?

### 16.7. Bài 7 — Phân tích Node conditions

Node A:

```text
Ready=True
MemoryPressure=False
DiskPressure=True
PIDPressure=False
spec.unschedulable=False
```

Hãy xác định các Pod risks, phần nào cần platform owner xử lý và những lệnh read-only cần xem. Vì sao không chạy ngay `rm -rf /var/lib/containerd`?

### 16.8. Bài 8 — Node Ready nhưng cordoned

Một Node Ready=True và `SchedulingDisabled`. Pod cũ tiếp tục phục vụ, Pod mới không được schedule tới đó.

Giải thích khác biệt giữa `NodeCondition Ready` và `spec.unschedulable`. Tình huống maintenance nào khiến trạng thái này hợp lý? Khi nào không được tự `uncordon`?

### 16.9. Bài 9 — Exit 137, 143 và OOMKilled

Cho ba Pod terminations:

```text
Pod A: exitCode=137, reason=OOMKilled
Pod B: exitCode=137, reason=Error
Pod C: exitCode=143, reason=Error
```

Tình huống nào cung cấp bằng chứng OOM rõ nhất? Hai Pod còn lại cần thêm Events/Node/rollout timeline gì? Vì sao exit code không đủ để xác định nguyên nhân tuyệt đối?

### 16.10. Bài 10 — Readiness, liveness, startup

Một app cần 90 giây load model khi khởi động, sau đó xử lý HTTP.

Thiết kế startup/liveness/readiness probes để không restart liên tục trước khi app ready. Có nên dùng DB readiness check cho liveness không? Viết lý do theo mục đích của từng probe và workload SLO.

### 16.11. Bài 11 — CrashLoopBackOff không có previous logs

Pod đang CrashLoopBackOff, lệnh `kubectl logs --previous` trả lỗi vì previous container instance không có log được giữ.

Hãy nêu các bước tiếp theo:

- Pod describe/lastState.
- Events và image/config.
- Log backend nếu đã thu trước.
- Kubelet/runtime observations qua platform.
- Phân biệt thiếu log với app không bị lỗi.

### 16.12. Bài 12 — Service không có backend Ready

Service selector `app=orders`, Pods labels `app=orders-v2`.

1. Bạn sẽ dùng lệnh nào đọc Service selector?
2. Lệnh nào liệt kê EndpointSlices?
3. Lệnh nào cho biết Pod Ready?
4. Tại sao Service ClusterIP vẫn tồn tại?
5. Sửa nhãn/selector ở nơi nào theo source of truth và approval?

### 16.13. Bài 13 — Phân biệt networking và application timeout

Client báo:

```text
name resolution failed
```

ở một namespace; các namespace khác không lỗi. Liệt kê năm nguyên nhân cần xem trước khi thay CoreDNS (dnsPolicy, NetworkPolicy, Service FQDN, CNI, Node DNS). Chỉ ra lệnh read-only nào hỗ trợ mỗi bước.

### 16.14. Bài 14 — PVC Pending và FailedMount

Hai Pods:

```text
A: Pending, spec.nodeName empty, Event FailedScheduling due volume binding
B: spec.nodeName=worker-b, ContainerCreating, Event FailedMount
```

Vì sao hai Pods cần điều tra khác nhau? Bạn sẽ đọc PVC/PV/StorageClass/CSI Events thế nào với quyền tối thiểu? Vì sao không force detach hoặc xóa PVC ngay?

### 16.15. Bài 15 — HPA desired không bằng app capacity

HPA desired=10, current=6, Deployment available=6, bốn Pods Pending do `Insufficient memory`.

Giải thích các controller/metrics liên quan và cách đo user impact. Nếu Node CPU usage thấp nhưng requests cao, điều đó ảnh hưởng việc schedule Pods mới thế nào?

### 16.16. Bài 16 — Job Complete nhưng SLA thất bại

CronJob chạy hằng giờ, Job Complete=True nhưng hoàn thành sau deadline 45 phút và output thiếu records.

Đề xuất ba SLIs phù hợp Job và business pipeline. Vì sao không page alert “Pod phase Succeeded” như một lỗi?

### 16.17. Bài 17 — SLI và SLO

Một API có:

```text
10,000 requests hợp lệ trong cửa sổ
9,950 success
50 failures
SLO success target: 99.9%
```

Hãy tính:

- Success ratio.
- Error ratio.
- Error budget được phép trong 10,000 requests theo SLO.
- Budget vượt bao nhiêu requests.

Nêu cách diễn giải nếu 50 failures tập trung trong một phút và traffic phân bổ không đều.

### 16.18. Bài 18 — HTTP status khác business success

Ứng dụng trả HTTP 200 cho một request nhưng payload:

```json
{"state":"failure","reason":"inventory_unavailable"}
```

Nếu business yêu cầu order được đặt thành công, SLI nào phù hợp? Có nên coi HTTP 200 là thành công vô điều kiện không? Làm sao instrument counter mà không đưa order ID vào metric label?

### 16.19. Bài 19 — PromQL counter và gauge

Phân loại:

```text
http_requests_total
container_cpu_usage_seconds_total
container_memory_working_set_bytes
kube_deployment_status_replicas_available
http_server_request_duration_seconds_bucket
```

Metric nào cần `rate/increase`, metric nào là gauge? Vì sao không áp `rate` cho memory working set như cho CPU seconds counter?

### 16.20. Bài 20 — Error rate query

Cho:

```promql
sum(rate(http_requests_total{service="orders",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="orders"}[5m]))
```

Giải thích tử/mẫu, ý nghĩa no traffic (denominator=0) và vì sao không coi mọi 4xx là application errors. Nếu app dùng gRPC, cần lưu ý gì?

### 16.21. Bài 21 — p95 latency và histograms

Bạn có 3 Pods với traffic phân bố 10%, 20%, 70%. Một dashboard lấy trung bình p95 của ba Pods.

Tại sao phép trung bình này không đại diện p95 toàn Service? Nêu cách dùng `histogram_quantile` sau aggregate buckets theo `le` và route.

### 16.22. Bài 22 — Missing metrics

Prometheus dashboard `container_cpu_usage_seconds_total` trống sau nâng version kubelet.

Liệt kê:

- Kiểm tra target up/scrape errors.
- Kiểm tra metric name và labels đã thay đổi.
- Kiểm tra relabel/drop rules/remote write.
- Kiểm tra quyền access/endpoint availability.
- So với kubectl status và synthetic probes.

Vì sao `NoData = 0 CPU` là cách diễn giải nguy hiểm?

### 16.23. Bài 23 — Logs, traces và request correlation

Một giao dịch gọi:

```text
gateway → orders → inventory → payment
```

Viết những fields cần có trong structured logs/traces để nối các spans mà không lộ PII. W3C `traceparent` có vai trò gì? Vì sao sampling có thể làm thiếu một span?

### 16.24. Bài 24 — Metrics cardinality

Developer thêm nhãn:

```text
user_id
request_id
url_full_path
pod_uid
```

vào mỗi request counter. Hãy xác định labels nào cardinality nguy hiểm và đề xuất alternative route/service/status/cluster/namespace labels. Nên đưa correlation IDs vào lớp nào?

### 16.25. Bài 25 — Kịch bản app HTTP 503 trong lab

Theo §11, hãy ghi:

1. Cluster/context/namespace thực sự được dùng.
2. Deployment desired/Ready trước test.
3. Pod conditions và Node assignment.
4. EndpointSlice sẵn hay không.
5. Output `/healthz` và `/readyz`.
6. Output `/fail` có HTTP 503.
7. Counter trên `/metrics` tăng ở `code="503"`.
8. JSON log tương ứng với route/status.
9. Pod vẫn Ready hay không sau request lỗi.
10. Cleanup đúng cluster riêng.

**Không ghi test PASS nếu chưa chạy cluster thực.** Giải thích vì sao HTTP 503 ở đây là **ứng dụng demo chủ đích**, không phải một tình trạng cluster down.

### 16.26. Bài 26 — Hai replicas, counters per process

Sau scale Deployment demo từ một lên hai Pods:

- Port-forward tới Service chọn một backend như thế nào?
- Vì sao hai lần gọi `/metrics` có thể cho counts khác nhau?
- Một Prometheus scrape toàn Service qua một endpoint duy nhất có thể bỏ sót backend nào?
- Thiết kế target discovery/aggregation để đo tổng số requests toàn Deployment?

Không coi cộng các counter values hiện tại của Pods đang sống là chính xác nếu Pod churn/restarts chưa được xử lý.

### 16.27. Bài 27 — User impact vs infra risk

Node A NotReady nhưng SLO success 99.99%, traffic đang đi tới Pods trên B/C. Hãy xác định:

- Có user outage đã chứng minh chưa?
- Rủi ro headroom/HA còn lại là gì?
- Nên alert team nào ở mức nào?
- Theo dõi Node recovery, rescheduling, PDB và available replicas ra sao?

### 16.28. Bài 28 — Một sự cố có nhiều lớp

Sau rollout:

```text
Deployment desired=6, Ready=4
2 Pods Pending do PVC zone topology
HTTP 5xx: 8%
Node B: DiskPressure=True
Prometheus target: up=1
```

Lập ba giả thuyết có thể kiểm chứng. Chỉ ra dữ liệu app, workload, Node và storage cần xem trước khi sửa. Tại sao `up=1` không phủ nhận user outage?

### 16.29. Bài 29 — Thiết kế alert ưu tiên người dùng

Thiết kế ba alerts:

1. Checkout error-budget burn rate nhanh.
2. Queue backlog tăng liên tục nhưng chưa vượt SLA.
3. Log collector mất kết nối với backend trên một Node.

Mỗi alert cần metric, scope, window, threshold có rationale, owner, severity và runbook. Nêu cách tránh alert storm khi Node outage tạo hàng trăm Pod alerts.

### 16.30. Bài 30 — Báo cáo incident theo timeline

Giả sử:

```text
10:00 Deployment revision tăng
10:03 Error rate từ 0.1% lên 12%
10:04 Ready replicas từ 5 xuống 3
10:05 Two Pods CrashLoopBackOff
10:06 Previous logs ghi missing config
10:12 Owner rollback theo change plan
10:18 Ready 5/5, Error rate về 0.1%
```

Viết báo cáo ngắn gồm:

- Trigger/timeline/timezone.
- User impact và window.
- Evidence từ SLI, Deployment, Pods và logs.
- Root cause hypothesis và xác minh.
- Action/rollback/verification.
- Các follow-up như canary config validation, rollout monitoring và alert improvements.

**Không đồng nhất thời điểm correlation với root cause được chứng minh nếu chưa xem image/config change và logs chi tiết.**

## 17. Những nhầm lẫn phổ biến về quan sát Kubernetes

**Sai:** “Cluster Healthy thì mọi ứng dụng chắc chắn khỏe.”  
**Đúng:** Control plane/Nodes/Pods có thể Ready trong khi business requests lỗi do dependencies, code hoặc dữ liệu.

**Sai:** “Deployment `READY 3/3` là bằng chứng 100% request thành công.”  
**Đúng:** Ready count phản ánh probes và controller status; cần success ratio, latency và synthetic transactions.

**Sai:** “Pod phase Running nghĩa container không lỗi.”  
**Đúng:** Pod Running có thể không Ready, có container restart và application 5xx.

**Sai:** “CrashLoopBackOff là một Pod Phase.”  
**Đúng:** Đây là trạng thái chờ/backoff liên quan containers, không nằm trong nhóm Pod phase chuẩn.

**Sai:** “Một Pod không Running luôn là incident.”  
**Đúng:** Job Pod Succeeded là kết quả bình thường; cần xét workload/controller semantics.

**Sai:** “Pod exit code 137 luôn chứng minh memory leak.”  
**Đúng:** Cần `reason: OOMKilled`, Node/cgroup status, memory usage và timeline.

**Sai:** “Container OOMKilled nghĩa Node đã hết RAM.”  
**Đúng:** Container có memory limit riêng, có thể OOM dù Node còn memory.

**Sai:** “Node Ready nghĩa scheduler có thể đặt mọi Pod lên đó.”  
**Đúng:** Node có thể cordoned, thiếu allocatable requests, vướng taints/affinity/volume topology.

**Sai:** “Node CPU usage 10% thì đủ sức schedule Pod 4 cores.”  
**Đúng:** Scheduler dựa resource requests/allocatable và các constraints, không chỉ usage tức thời.

**Sai:** “SchedulingDisabled và NotReady là một trạng thái.”  
**Đúng:** Cordon/unschedulable và Node readiness độc lập về ý nghĩa.

**Sai:** “Node Lease gần đây chứng minh tất cả Pods Ready.”  
**Đúng:** Heartbeat Node chỉ là một phần Node health, không xác nhận business/path-level readiness.

**Sai:** “kubectl top lỗi là cluster down.”  
**Đúng:** Metrics Server/Metrics API có thể chưa được cài, bị lỗi hoặc không được RBAC cho phép.

**Sai:** “Metrics Server là Prometheus.”  
**Đúng:** Metrics Server chủ yếu cung cấp near-real-time resource metrics API, không tự là timeseries backend/tracing.

**Sai:** “kube-state-metrics đo CPU usage thật.”  
**Đúng:** KSM chuyển Kubernetes API object states thành metrics; CPU usage thường từ kubelet/cAdvisor hoặc nguồn tài nguyên khác.

**Sai:** “Prometheus `up=1` nghĩa app 100% success.”  
**Đúng:** `up` phản ánh scrape target, không đo transaction thành công.

**Sai:** “Không có metric trong dashboard nghĩa giá trị bằng 0.”  
**Đúng:** Có thể query sai, exporter lỗi, remote write delay hoặc time series đã biến mất.

**Sai:** “Lấy trung bình p99 từng Pod sẽ ra p99 toàn Service.”  
**Đúng:** Percentiles không aggregate tuyến tính; dùng histogram/distribution aggregation hợp lệ.

**Sai:** “Counter luôn tăng nên phép trừ đầu/cuối không cần xét restart.”  
**Đúng:** Counter reset, Pod churn và scrape gaps phải được xử lý bằng hàm/dữ liệu phù hợp.

**Sai:** “Kubernetes Events là kho log lịch sử vĩnh viễn.”  
**Đúng:** Events có TTL/aggregation/rate limits; cần pipeline riêng nếu muốn phân tích dài hạn.

**Sai:** “API audit records và application stdout logs là cùng loại.”  
**Đúng:** Audit phản ánh yêu cầu quản trị API, app logs phản ánh quá trình ứng dụng xử lý.

**Sai:** “Service có ClusterIP nên client có thể truy cập thành công.”  
**Đúng:** Có thể không có Ready endpoints hoặc bị network policy, port mismatch, app errors.

**Sai:** “EndpointSlice có endpoint nghĩa request path không thể lỗi.”  
**Đúng:** Còn CNI/network/mesh/TLS/app/dependency, và endpoint Ready không đo business success.

**Sai:** “PVC Bound nghĩa app chắc chắn đọc/ghi dữ liệu.”  
**Đúng:** CSI mount, filesystem permissions, topology và dữ liệu application vẫn có thể lỗi.

**Sai:** “NetworkPolicy YAML tồn tại nghĩa CNI chắc chắn enforce.”  
**Đúng:** Phụ thuộc plugin và cấu hình; cần test/traces/flow logs phù hợp.

**Sai:** “Liveness probe nên gọi tất cả dependencies để bảo đảm dịch vụ khỏe.”  
**Đúng:** Một dependency outage có thể làm restart storm; thiết kế probes theo mục đích rõ.

**Sai:** “Readiness=TRUE chứng minh endpoint checkout hoạt động.”  
**Đúng:** Chỉ nếu readiness contract thật sự bao phủ điều kiện đó, và thường vẫn cần SLI nghiệp vụ riêng.

**Sai:** “Có traces thì mọi request đều có span đầy đủ.”  
**Đúng:** Sampling, propagation breaks và instrumentation gaps làm traces thiếu.

**Sai:** “Mọi request ID nên là Prometheus label để dễ tìm.”  
**Đúng:** Cardinality bùng nổ; correlation IDs phù hợp logs/traces với storage/filtering đúng.

**Sai:** “Càng nhiều alerts càng tốt.”  
**Đúng:** Alert fatigue che incident; ưu tiên actionable SLO alerts và route theo owner.

**Sai:** “CPU cao tự động cần scale, không cần xem errors.”  
**Đúng:** Tải hợp lệ có thể làm CPU cao; đánh giá saturation, throttling, SLO và headroom.

**Sai:** “Bật DEBUG cho mọi Pod vô thời hạn giúp điều tra nhanh hơn.”  
**Đúng:** Chi phí logs/Node disk/privacy có thể gây sự cố; dùng logging levels/retention theo yêu cầu.

**Sai:** “kubectl port-forward localhost chứng minh đường Internet tới Ingress hoạt động.”  
**Đúng:** Port-forward dùng một đường nội bộ khác và có thể bỏ qua external load balancer, WAF, DNS và một số NetworkPolicy behaviors.

**Sai:** “Đã khôi phục 3/3 Ready thì incident resolved.”  
**Đúng:** Cần kiểm SLO, queue lag, dependency, dữ liệu và telemetry integrity.

**Sai:** “Đọc một Event cảnh báo cũ đủ kết luận lỗi vẫn đang xảy ra.”  
**Đúng:** Cần timestamp, current state, occurrence count và các signals mới.

**Sai:** “Một lần metrics scrape là dữ liệu đủ để đánh giá xu hướng.”  
**Đúng:** Phần lớn rate/quantile/SLO cần time window và đủ samples.

**Sai:** “Thiếu RBAC thì cứ bật cluster-admin để debug.”  
**Đúng:** Giữ least privilege, nhờ đúng owner truy xuất Nodes/control plane/audit data.

## 18. Checklist nghiệm thu hệ thống quan sát theo lớp

### 18.1. Bảng kiểm chức năng

| Lớp | Cần quan sát được | Dấu hiệu xác minh |
|---|---|---|
| Control plane | API errors/latency/availability | API metrics/provider dashboard, health checks |
| Controllers | Desired vs observed reconciliation, lag | Conditions, observedGeneration, events |
| Scheduler | Pending/FailedScheduling reasons | Pod Events, resource fit |
| Node | Ready/pressure/allocatable/taints | Node conditions, describe, time series |
| Runtime | Container lifecycle/restarts/OOM | ContainerStatuses, previous logs |
| Workload | Replicas, rollout, job outcomes | Deployment/StatefulSet/Job status |
| HPA | Desired/current, metrics errors | HPA conditions, adapter metrics |
| Network | Service/EndpointSlice/Policy | Ready backends, CNI/DNS/connectivity tests |
| Storage | PVC Bound/CSI mount/data integrity | PVC/PV/Events + app storage metrics |
| Application | Rate/errors/latency/saturation | RED/Golden signals |
| Dependencies | DB/queue/cache/external latency/errors | Traces/metrics/health checks |
| User | Success ratio/SLO/synthetic journey | External/user-facing SLI |
| Telemetry itself | Scrape/ingest/logs/traces health | up, queue/drop/latency metrics |
| Security | Data access/audit/retention | RBAC, redaction, audit policy |

### 18.2. Go/No-go khi khẳng định “observability đã đủ”

**Go** khi:

1. Có SLI/alert đo **tác động người dùng**, không chỉ Node/Pod health.
2. Biết source/owner/retention của metrics, logs, traces, Events.
3. Dashboard phân biệt desired/observed Kubernetes state và app behavior.
4. Có Node pressure, scheduler, rollout, HPA và CSI/CNI data phù hợp hạ tầng.
5. Kết nối context qua service/namespace/version/trace ID mà không làm metric cardinality vô hạn.
6. Alerting ưu tiên actionable symptoms, có owner/runbook và window phù hợp.
7. Có cảnh báo mất telemetry để không coi NoData là healthy.
8. Đã kiểm RBAC, log redaction, sensitive attributes và retention.
9. Có lộ trình xử lý khi Metrics API/backend không sẵn.
10. Có bằng chứng trên staging/lab chứng minh dashboard/query/alert phản ánh đúng events cần đo.

**No-go** khi:

- Tất cả dashboards chỉ có CPU/memory nhưng không có application success/latency.
- Mọi Pod Running được tô xanh bất chấp Ready=False và 5xx.
- Không có cách phân biệt Pod restart, Pod replacement và Job completed.
- Pipeline logs/traces có thể drop mà không ai theo dõi.
- Metric labels chứa request/customer IDs tạo chi phí và privacy risk.
- Không có change timeline/audit khi một policy/Deployment rollout gây lỗi.
- Không rõ context/environment đang được dashboard truy vấn.
- Team dự định “fix” mọi outage bằng restart Pods khi chưa có giả thuyết.

### 18.3. Checklist riêng cho một service

```text
Service name, owner, environment, namespace
Critical user-facing routes/transactions
Availability/latency SLI definition
SLO target and window
Error budget policy
Traffic volume and minimum sample thresholds
RED metrics / dependency metrics
Health/readiness/startup probe contracts
Deployment/HPA/Pod/EndpointSlice status dashboards
Node/CSI/CNI dependencies
Structured logs / trace propagation
SLO alert thresholds and routing
Telemetry pipeline monitoring
Release/change annotations/timeline
Runbook and tested rollback
Privacy/retention/RBAC controls
```

Không dùng một dashboard chung với labels tùy ý làm thay thế **service ownership** và **contract kinh doanh** của từng ứng dụng.

### 18.4. Bốn câu hỏi xác minh nhanh trong incident

1. **Người dùng có bị ảnh hưởng thật không?** Xem SLI/synthetic probe/request volume, không chỉ Kubernetes status.
2. **Lỗi tập trung ở đâu?** Một route/version/Pod/Node/zone/dependency hay tất cả?
3. **Nguồn bằng chứng nào đáng tin tại thời điểm này?** Metrics còn scrape không, logs/traces đầy đủ không, Events còn retention không?
4. **Thao tác khôi phục tối thiểu và cách chứng minh kết quả là gì?** Có owner/rollback và cả Kubernetes + SLO verification không?

Nếu câu hỏi thứ ba chưa trả lời được vì telemetry pipeline đang lỗi, **ghi rõ độ không chắc chắn** và dùng nguồn độc lập thay vì suy rằng không có lỗi.

### 18.5. Checklist bàn giao và cải tiến dài hạn

Sau một incident, xem lại:

- Alarm nào phát hiện đầu tiên, có quá trễ/noise không?
- Có thời gian nào dashboard NoData nhưng không ai biết?
- Có thiếu Pod restart history hoặc Events vì retention?
- Có thiếu route-level SLI hoặc trace propagation?
- Có label nào gây cardinality quá cao?
- Có privileged access quá rộng chỉ để debug?
- Có query/alert nào trộn nhiều clusters/versions?
- Có thiếu canary/rollout annotations khiến root cause khó xác định?
- Có cần test synthetic user journey qua đường thật?
- Có bản runbook được cập nhật, ai sở hữu và khi nào diễn tập lại?

**Observability được cải thiện qua vòng phản hồi sau mỗi sự cố**; không phải công việc hoàn tất một lần khi cài Prometheus dashboard.

## 19. Tổng kết

**Theo dõi Kubernetes cần đi từ hệ thống tới trải nghiệm người dùng, đồng thời liên kết các lớp với nhau**. Ở lớp cluster/control plane, quan sát API server, scheduler, controllers và etcd để biết khả năng điều phối và cập nhật trạng thái mong muốn. Ở lớp Node, xem kubelet/runtime, Ready/Pressure, Capacity/Allocatable, requests, usage và disk/network. Ở lớp workload, đọc controller statuses, Pod conditions/container states, probes, rollout, HPA, Service/EndpointSlice và PVC/CSI. Ở lớp ứng dụng, đo **traffic, errors, latency, saturation, SLI/SLO và dependency outcomes**.

**Metrics, logs, traces, Kubernetes Events, audit records và profiles có vai trò khác nhau**. Metrics giúp phát hiện xu hướng/SLO, logs cho bối cảnh lỗi, traces mô tả đường request, Events cho biết quyết định của Kubernetes controllers/kubelet, audit theo dõi thay đổi API. Một tín hiệu có thể bị thiếu do RBAC, retention, sampling, scrape errors hoặc collector backlog; **không biến thiếu dữ liệu thành kết luận hệ thống khỏe**.

Các công cụ thường gặp cũng khác mục đích: `kubectl get/describe/events/logs/rollout` đọc trạng thái và evidence gần hiện tại, `kubectl top` cần Metrics Server, kube-state-metrics xuất object states, kubelet/cAdvisor và node exporter cho resource usage, Prometheus giữ/query time series và OpenTelemetry hỗ trợ instrumentation/telemetry pipelines. Không cluster nào mặc định có toàn bộ stack; cần xác minh API/resources, exporters, labels, retention và quyền.

Lab kind cho thấy một ứng dụng vẫn có Deployment/Pod **Ready** trong khi endpoint nghiệp vụ cố ý trả **HTTP 503**, có JSON log và counter riêng ghi lại lỗi. Đây là bằng chứng thực hành về sự khác biệt giữa **trạng thái Kubernetes** và **chất lượng dịch vụ**; lab không giả định Prometheus/OTel đã được cài hoặc metrics đã được lưu dài hạn.

Vận hành an toàn là **xác minh user impact → khoanh vùng → đọc evidence theo lớp → lập giả thuyết → thay đổi tối thiểu có owner/rollback → xác nhận cả hạ tầng và SLO hồi phục**. Không dùng restart, xóa Pod/PVC, thay Node/policy hoặc cấp cluster-admin làm phép thử mặc định; và không kết luận incident hoàn tất chỉ vì `READY 3/3`.

**Kết luận:** Một hệ thống Kubernetes được quan sát tốt không chỉ cho biết **cái gì đang chạy**, mà còn cho biết **điều gì người dùng nhận được, tại sao nó thay đổi và cách khôi phục một cách có kiểm chứng**. Kết nối đúng cluster, node, workload và application signals là nền tảng để triển khai, cập nhật, giám sát và khắc phục sự cố workload an toàn theo nguyên tắc trạng thái mong muốn.
