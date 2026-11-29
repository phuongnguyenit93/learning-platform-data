# Đối soát sử dụng, chủ sở hữu, vòng đời tài nguyên và phân bổ chi phí

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học tìm hiểu cách Kubernetes điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling; biết triển khai, cập nhật, giám sát và xử lý sự cố workload theo **trạng thái mong muốn**, đồng thời vận hành cluster an toàn.

Ở chương **Cách ly và hạn mức**, ta chuyển từ câu hỏi “mỗi Pod được dùng tối đa bao nhiêu CPU và memory?” sang những câu hỏi cần thiết cho vận hành nhiều nhóm:

- **Ai chịu trách nhiệm** cho một Deployment, Service, PVC, Job, namespace và chi phí đi kèm?
- Một workload **đã yêu cầu**, **đang sử dụng**, **được cấp phát trên node** và **được cloud tính phí** bao nhiêu tài nguyên?
- Dữ liệu Kubernetes, telemetry và hóa đơn cloud có **đối soát** được không?
- Khi một Pod/namespace bị xóa, những storage volumes, snapshots, load balancers, IP addresses, node capacity hoặc cloud resources nào **có thể tiếp tục phát sinh chi phí**?
- Chi phí của node chung, DNS, ingress, CNI, monitoring và idle capacity nên phân bổ cho ai để quyết định có thể **giải thích và kiểm tra lại**?

Sau bài học, bạn có thể:

1. Phân biệt **resource requests**, **limits**, **usage**, **node allocatable/capacity**, **quota** và **chi phí hóa đơn thực tế**.
2. Thiết kế bộ metadata tối thiểu cho **owner, team, environment, cost center, application, lifecycle/expiry**; hiểu vì sao label hiện tại không đủ để tái lập owner của Pod đã bị xóa.
3. Theo dõi vòng đời Deployment/ReplicaSet/Pod/Job/CronJob, Service kiểu LoadBalancer, PVC/PV, snapshots và những tài nguyên cloud còn sót.
4. Xây dựng sơ đồ đối soát giữa Kubernetes API snapshots, metrics/time series, node inventory, cloud billing export và inventory tài nguyên bên ngoài cluster.
5. Tính **CPU core-hours, memory GiB-hours, shared overhead, idle/unallocated cost** và lập bảng phân bổ chi phí có tổng đúng với cost pool đã chọn.
6. Phân biệt **showback** (hiển thị chi phí theo nhóm) với **chargeback** (quy trách nhiệm thanh toán), và biết khi nào không đủ bằng chứng để chargeback.
7. Xử lý tình huống namespace đổi owner, Pod bị recreate, HPA/VPA thay requests, node autoscaling, node Spot/preemptible, tài nguyên dùng chung và dữ liệu metrics bị thiếu.
8. Dùng các lệnh `kubectl` **chỉ đọc** để lập inventory quyền sở hữu, requests/limits, quota, Pod/node/PVC lifecycle; thực hành phân bổ trên **số liệu giả định**, không cần quyền truy cập billing hay thay đổi workload.
9. Lập checklist chi phí, bảo mật, vòng đời và quy trình xử lý tài nguyên mồ côi trước khi rollout hoặc hủy một dịch vụ.

> **Phạm vi và cảnh báo:** Bài này là kiến thức vận hành/FinOps cho Kubernetes, **không phải bảng giá của AWS, GCP, Azure hay một công cụ báo giá chính thức**. Các con số tiền đều **giả định để tính tay**. Không xóa node, PVC, PV, snapshot, LoadBalancer, namespace, bucket hoặc cloud resource thật chỉ để tiết kiệm chi phí khi chưa có owner, backup/retention policy và phê duyệt. Việc gắn label `expiry` **không tự động xóa** tài nguyên Kubernetes.

## 1. Vì sao Kubernetes “đang chạy đúng” vẫn có thể tốn tiền khó giải thích?

Kubernetes quản lý **trạng thái mong muốn**: Deployment có `replicas: 4` thì controller cố tạo đủ Pods; HPA có thể điều chỉnh replicas; scheduler chọn node; storage controller provision PV; Service có thể yêu cầu load balancer từ nhà cung cấp.

Nhưng Kubernetes **không mặc định trả lời**:

```text
Đơn vị sản phẩm A tốn bao nhiêu tiền trên cluster chung tháng này?
Trong số đó:
  bao nhiêu là compute dành cho workload A?
  bao nhiêu là PVC/volume?
  bao nhiêu là LoadBalancer và public IP?
  bao nhiêu là network egress/cross-zone traffic?
  bao nhiêu là monitoring, ingress và idle node capacity?
  những khoản nào chưa xác định được owner?
```

Một Pod có thể bị xóa nhưng chi phí PVC hoặc cloud disk vẫn còn. Một Service kiểu `LoadBalancer` có thể tạo hạ tầng cloud ngoài object Pod. Một namespace đã trống vẫn có thể còn PV với `reclaimPolicy: Retain`, snapshots hoặc tài nguyên ngoài cluster được provision thủ công.

### 1.1. Một ví dụ nhiều nhóm

```text
Cluster production
├── namespace orders-prod
│   ├── Deployment api (4 Pods)
│   ├── CronJob export
│   ├── Service LoadBalancer
│   └── PVC reports
├── namespace payments-prod
│   ├── StatefulSet ledger
│   ├── PVC data-ledger-0
│   └── Job reconciliation
├── namespace observability
│   ├── Prometheus/collector
│   └── log pipeline
└── nodes / network / disks / load balancers
    └── Phần capacity dùng chung và chưa dùng
```

Một báo cáo chỉ cộng `requests.cpu` từ namespace `orders-prod` chưa thể nói đúng **toàn bộ chi phí Orders**: còn shared observability, network, storage, chi phí node idle và những khoản không nhìn thấy qua Pod resources.

### 1.2. Bốn câu hỏi cần trả lời riêng

| Câu hỏi | Dữ liệu chính | Kết quả hợp lý |
| --- | --- | --- |
| **Ai sở hữu?** | Namespace/app labels, ownerReferences, service catalog, IAM/ownership records | Owner/team/cost center và độ tin cậy |
| **Đã đặt chỗ bao nhiêu?** | Pod requests, node allocatable, quota | CPU core-hours, memory GiB-hours requested |
| **Thực dùng bao nhiêu?** | CPU/memory/network/disk metrics theo thời gian | Usage, saturation, over/under-provisioning |
| **Bị tính phí bao nhiêu?** | Cloud billing export, pricing/discounts, resources inventory | Chi phí thực hoặc ước tính có nguồn/trạng thái |

**Không dùng một phép đo thay cho cả bốn câu hỏi.** HPA có thể dùng CPU utilization làm tín hiệu scale; quota dùng requests làm budget; cloud tính tiền node theo cơ chế hợp đồng/billing riêng; người chịu trách nhiệm được xác định qua metadata và quy trình tổ chức.

## 2. Từ điển dữ liệu: request, limit, usage, quota, capacity và cost

### 2.1. Resource request

Trong Pod:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
```

Đây là **nhu cầu được khai báo** cho scheduling và các cơ chế liên quan. CPU `250m = 0,25 CPU core`; `256Mi = 0,25Gi` theo đơn vị nhị phân.

Nếu một Pod có hai containers cùng request `250m CPU` và `256Mi memory`, tổng requests của hai app containers thông thường là:

```text
CPU = 250m + 250m = 500m = 0,5 core
Memory = 256Mi + 256Mi = 512Mi = 0,5Gi
```

Với init containers, native sidecars và Pod overhead, **effective Pod resources** không luôn là phép cộng đơn giản mọi containers. Khi làm báo cáo chính thức phải theo semantics của Kubernetes/version đang vận hành.

### 2.2. Resource limit

```yaml
resources:
  limits:
    cpu: "500m"
    memory: "512Mi"
```

Limit xác định giới hạn thực thi theo cơ chế runtime:

- CPU limit thường gây **throttling** khi vượt trong chu kỳ cgroups quota.
- Memory limit có thể dẫn tới **OOM kill** khi workload vượt khả năng được cấp.
- Limit **không phải** lượng CPU/memory chắc chắn đã dùng.
- Limit **không phải** chi phí cloud tự động được nhân với đơn giá.

Ví dụ, container có CPU limit 500m nhưng usage 30m phần lớn thời gian không có nghĩa nó đã tiêu thụ 500m CPU liên tục.

### 2.3. Resource usage

Usage là quan sát runtime:

- **CPU usage** thường lấy từ cumulative CPU seconds counter theo thời gian rồi tính rate.
- **Memory usage/working set** là phép đo tại thời điểm/chuỗi thời gian, có khác biệt giữa các metrics.
- Network bytes, disk I/O, GPU utilization, ephemeral storage cần metrics/nguồn đo riêng.

`kubectl top` là công cụ quan sát **mẫu hiện tại/gần đây** nếu Metrics Server có sẵn; nó **không phải** sổ usage lịch sử đầy đủ hay nguồn đơn giá.

### 2.4. Node capacity và allocatable

`capacity` là khả năng phần cứng/node báo cáo. `allocatable` là phần Kubernetes định nghĩa có thể dành cho Pods sau các reservations theo cấu hình, không nhất thiết bằng toàn bộ capacity.

Ví dụ:

```text
Node capacity.cpu     = 8
Node allocatable.cpu  = 7.5
Node capacity.memory  = 32Gi
Node allocatable.memory = 29Gi
```

Nếu cloud tính phí **cả VM/node** thì chi phí hạ tầng không biến mất chỉ vì một phần CPU/memory được reserve cho hệ thống, hoặc Pods dùng ít tài nguyên.

### 2.5. ResourceQuota và LimitRange

`LimitRange` kiểm soát min/max/default/tỷ lệ theo **Container/Pod/PVC** trong namespace. `ResourceQuota` giới hạn **tổng namespace** như `requests.cpu`, `limits.memory`, `pods`, `persistentvolumeclaims` và `requests.storage`.

Ví dụ:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: orders-budget
  namespace: orders-prod
spec:
  hard:
    requests.cpu: "8"
    requests.memory: "16Gi"
    pods: "40"
    persistentvolumeclaims: "10"
    requests.storage: "100Gi"
```

Đây là YAML minh họa **không áp production**. Quota được sử dụng để kiểm soát khối lượng resources qua admission, **không tự tính tiền**, không phản ánh hóa đơn, và không chặn được mọi chi phí cloud phát sinh từ egress, load balancer, snapshots hay managed services.

### 2.6. Chi phí được cloud tính

Cloud thường tính theo các đơn vị hợp đồng/dịch vụ:

- VM/node uptime hoặc mô hình instance billing, discounts/commitments.
- Managed control plane nếu gói dịch vụ có khoản phí tương ứng.
- Block/object/file storage provisioned/capacity và IOPS/throughput tùy dịch vụ.
- Load balancer, IP, traffic processing, data transfer/egress/cross-zone.
- NAT gateways, endpoints, DNS/monitoring/logging/backup.
- GPU accelerators, dedicated hardware, managed services và support/taxes/fees khi áp dụng.

**Kubernetes resource requests không trực tiếp xuất hiện dưới dạng CPU-core-hour trên mọi hóa đơn cloud**. Nhiều cluster dùng node/VM billing: chi phí phát sinh cho node **ngay cả khi có không Pod nào đang dùng 100% capacity**.

### 2.7. Giá niêm yết, giá thực và chi phí phân bổ

| Khái niệm | Ý nghĩa | Tránh nhầm |
| --- | --- | --- |
| **List price** | Bảng giá công khai/hợp đồng chuẩn | Không chắc bằng khoản thực trả |
| **Effective cost** | Chi phí sau discounts/credits/commitments theo chính sách kế toán | Có thể cần phân bổ commitment fees |
| **Allocated cost** | Một phần cost pool được gán cho workload/owner theo quy tắc | Là mô hình, không luôn là nguyên dòng hóa đơn |
| **Idle/unallocated** | Chi phí node/cost pool chưa được gán cho workload hoặc chưa dùng | Không tự biến mất khỏi hóa đơn |
| **Shared cost** | Chi phí ingress/monitoring/platform dùng nhiều teams | Cần quy tắc chia minh bạch |
| **Unit cost** | Chi phí trên một request/giao dịch/đơn vị sản phẩm | Cần metric nghiệp vụ đáng tin |

Một dashboard đẹp không thay được **định nghĩa kế toán** về những khoản đã cộng, loại trừ hoặc phân bổ.

## 3. Chủ sở hữu phải được xác định trước khi có hóa đơn

### 3.1. Nhãn tiêu chuẩn cho workload

Kubernetes khuyến nghị nhóm nhãn `app.kubernetes.io/*` cho mô tả ứng dụng:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: order-api
    app.kubernetes.io/instance: order-api-prod
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: order-platform
    app.kubernetes.io/managed-by: gitops
```

Các labels giúp xác định **workload lineage** nhưng chưa nhất thiết có **cost center, email/nhóm chịu trách nhiệm hoặc thời hạn**. Có thể bổ sung keys của tổ chức:

```yaml
metadata:
  labels:
    finops.example.invalid/team: orders
    finops.example.invalid/environment: prod
    finops.example.invalid/cost-center: cc-orders
    finops.example.invalid/service: order-api
  annotations:
    finops.example.invalid/owner-ref: "service-catalog:order-platform"
    finops.example.invalid/lifecycle: "long-lived"
```

`finops.example.invalid/*` là **namespace label ví dụ**, không phải schema/standard bắt buộc của Kubernetes. Khi triển khai thật, tổ chức chọn prefix/domain mình quản lý, quy định allowed values, owner/source of truth và không đưa bí mật/PII vào metadata.

### 3.2. Taxonomy sở hữu nên ít nhưng đủ

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `team` | `orders` | Đội chịu trách nhiệm vận hành |
| `cost-center` | `cc-orders` | Đơn vị tài chính nhận showback/chargeback |
| `environment` | `prod` / `staging` / `dev` | Phân biệt rủi ro và ngân sách |
| `service` | `order-api` | Liên kết ứng dụng với cost |
| `owner-ref` | `service-catalog:order-platform` | Tra cứu owner thực trong service catalog |
| `lifecycle` | `long-lived` / `ephemeral` | Giúp áp retention/cleanup |
| `expires-at` | ISO 8601 UTC ở annotation theo quy ước | Ngày kiểm tra hết hạn của tài nguyên tạm |
| `managed-by` | `gitops` | Nguồn thay đổi có kiểm soát |

**Cảnh báo:** Kubernetes không có một controller chuẩn tự xóa Pod/namespace chỉ vì annotation `expires-at`. Muốn TTL thực thi cần controller/automation có owner, permission, safety policy và exception flow, hoặc Job TTL cơ chế chuyên biệt cho Job.

### 3.3. Cấp owner cho namespace và workload

Một namespace thường là đơn vị chargeback/showback hữu ích khi nó có **một owner rõ ràng**:

```yaml
# CHỈ MINH HỌA; không tạo namespace này trong production bằng lab.
apiVersion: v1
kind: Namespace
metadata:
  name: orders-prod
  labels:
    finops.example.invalid/team: orders
    finops.example.invalid/cost-center: cc-orders
    finops.example.invalid/environment: prod
  annotations:
    finops.example.invalid/owner-ref: "service-catalog:order-platform"
```

Nhưng namespace **không luôn bằng một owner**. Một namespace shared có 12 services của nhiều nhóm cần workload-level labels hoặc service catalog mapping; ngược lại, một service có thể chạy ở nhiều namespaces/clusters.

Quy tắc nên rõ:

1. Nếu **owner ở workload** hợp lệ và được platform tin cậy, gán theo workload.
2. Nếu workload thiếu, cân nhắc **namespace owner** làm fallback khi namespace thực sự đơn chủ.
3. Nếu cả hai không có hoặc mâu thuẫn, gán `unknown/unallocated` và tạo ticket xác minh.
4. Không tự chọn owner ngẫu nhiên để tổng dashboard đẹp hơn.
5. Bảo vệ **quyền sửa labels/annotations** có tác động chargeback bằng RBAC/admission/GitOps.

### 3.4. Phân quyền thay đổi nhãn chi phí

Label phân bổ chi phí có thể ảnh hưởng quyết định tài chính; vì thế không nên hoàn toàn tin metadata do workload tùy ý sửa.

Rủi ro:

```text
Một team đổi finops.example.invalid/cost-center
  từ cc-team-a sang cc-team-b.
Nếu pipeline tin label hiện tại tuyệt đối,
  khoản tiền của A có thể bị gán cho B.
```

Biện pháp:

- Service catalog/accounting mapping có owner/approver.
- Admission policy kiểm tra allowed cost center cho namespace/team hoặc binding đáng tin.
- GitOps protected branches và audit thay đổi labels.
- Ghi **lịch sử hiệu lực** label theo thời gian thay vì sửa hồi tố.
- Những khoản mâu thuẫn đưa vào `unattributed` cho tới khi được đối soát.

Admission không thay RBAC cho đọc billing; cũng không nên gắn thông tin cá nhân như email riêng, tên khách hàng nhạy cảm hoặc account secret vào labels.

### 3.5. Labels của Deployment không tự tương đương labels của Pod

Một Deployment có:

```yaml
metadata:
  labels:
    finops.example.invalid/team: orders
spec:
  template:
    metadata:
      labels:
        app: order-api
```

Nhãn chỉ nằm ở `Deployment.metadata.labels` **không nhất thiết xuất hiện trong Pod**. Nếu hệ thống tính cost bằng Pod labels, Pod có thể bị gán `unknown`.

Đúng hơn, khi phân bổ theo Pod labels, đặt metadata ở **Pod template** (đồng thời giữ Deployment metadata nếu cần):

```yaml
spec:
  template:
    metadata:
      labels:
        app: order-api
        finops.example.invalid/team: orders
        finops.example.invalid/cost-center: cc-orders
```

Cần test manifest selector consistency: `spec.selector.matchLabels` của Deployment phải khớp labels của Pod, nhưng labels cost-center có thể thay đổi theo quy trình mà không nhất thiết là selector.

### 3.6. Không dùng tên Pod làm khóa sở hữu duy nhất

Deployment/ReplicaSet có thể recreate Pods; Job reruns có thể tạo Pod names mới; thậm chí cùng tên Pod có thể được tái sử dụng sau khi object cũ bị xóa.

Khi phân tích history nên ưu tiên:

```text
cluster_id
namespace_uid / namespace_name
pod_uid
pod_start_time / pod_deletion_time
ownerReferences → ReplicaSet → Deployment
labels với thời gian hiệu lực
node_uid / node_identity theo thời điểm chạy
```

**Pod UID** đáng tin hơn `pod.name` để phân biệt vòng đời object. OwnerReferences của Pod thường trỏ tới ReplicaSet, không trỏ trực tiếp Deployment; nên muốn phân bổ theo Deployment/service cần giải chuỗi ownership đúng.

### 3.7. Ownership của Job/CronJob và Pods ngắn hạn

Ví dụ:

```text
CronJob nightly-report
  → Job nightly-report-<run>
    → Pod nightly-report-<run>-<suffix>
```

Không được gán `Job` và **Pods do Job tạo** thành hai lần compute cost riêng biệt; compute được gán theo mức tiêu thụ/requests của Pods và thời gian chạy. Controller object bản thân thường không tạo một VM bill trực tiếp; tuy nhiên Job có thể provision storage/load balancer/cloud resources bên ngoài.

Khi Pod đã bị cleanup bởi Job TTL, nếu không thu thập metrics và lineage **trước khi object biến mất**, hệ thống phân bổ lịch sử có thể mất owner, thời gian chạy và requests.

### 3.8. Chủ sở hữu thay đổi giữa tháng

Ví dụ service `billing-export` chuyển từ team A sang team B vào **15/11 12:00 UTC**.

Sai:

```text
Ngày 29/11 báo cáo cả tháng:
  đọc label hiện tại = team B
  gán 100% tháng 11 cho B
```

Đúng hơn:

```text
Khoảng trước thời điểm chuyển quyền: theo team A
Khoảng sau thời điểm chuyển quyền: theo team B
Những giờ thiếu dữ liệu/chưa có phê duyệt: unknown/review
```

Một ledger chi phí có thể dùng bản ghi:

```text
resource_uid | owner_id | valid_from | valid_to | source | approved_by
```

Đây là **mô hình dữ liệu** của hệ thống FinOps, không phải Kubernetes API object. Sử dụng timestamp rõ timezone và lưu event/audit để tái lập báo cáo khi có tranh chấp.

## 4. Vòng đời tài nguyên: “xóa workload” không đồng nghĩa “ngừng mọi chi phí”

### 4.1. Đồ thị vòng đời thường gặp

```mermaid
flowchart TD
    A["Deployment / StatefulSet / CronJob"]
    B["ReplicaSet / Job / Pod"]
    C["Service LoadBalancer / Ingress"]
    D["PVC"]
    E["PV / Cloud disk / Filesystem"]
    F["VolumeSnapshot / Backup"]
    G["Node / VM / GPU capacity"]
    H["External cloud LB / IP / Network"]
    I["Cloud billing export"]
    A --> B
    B --> G
    A --> C --> H
    A --> D --> E
    E --> F
    G --> I
    H --> I
    E --> I
    F --> I
```

Các cạnh trong sơ đồ là **quan hệ nghiệp vụ/chi phí**, không phải mọi quan hệ đều là Kubernetes `ownerReferences`. Ví dụ PVC có thể không thuộc Deployment và cloud disk có thể không còn object Kubernetes quản lý sau một quy trình giữ dữ liệu.

### 4.2. Các trạng thái cần quan tâm

Một bảng lifecycle nên theo dõi:

| Trạng thái | Định nghĩa nghiệp vụ | Câu hỏi chi phí |
| --- | --- | --- |
| **Requested** | Manifest/IaC được đề xuất | Đã phê duyệt budget/resource chưa? |
| **Provisioning** | API/controller tạo resource | Có cloud resource được cấp phát trong lúc chờ không? |
| **Active** | Pod chạy/Service hoạt động/PVC Bound | Ai là owner và cost rate là bao nhiêu? |
| **Idle** | Resource được cấp nhưng ít sử dụng | Có đúng cần giữ để đáp ứng SLO/headroom? |
| **Terminating** | Kubernetes deletion bắt đầu, finalizer/cleanup còn chạy | Chi phí cloud đã dừng chưa? |
| **Retained** | Data/snapshot/PV được giữ theo retention | Ai trả chi phí và bao lâu? |
| **Orphaned** | Không còn owner/references xác đáng nhưng resource vẫn còn | Cần phân loại, kiểm chứng, thu hồi an toàn |
| **Deprovisioned** | Cloud resource đã thực sự xóa/ngừng billing theo nguồn tin cậy | Billing export đã phản ánh chưa? |

**Một object có `deletionTimestamp` chưa chứng minh external resource đã bị xóa**. Cost ledger cần ghi trạng thái xác minh ở cả Kubernetes lẫn cloud inventory.

### 4.3. Deployment, ReplicaSet và Pod

Khi xóa Deployment theo cơ chế propagation policy:

- ReplicaSets/Pods có thể được Garbage Collector xóa theo `ownerReferences` nếu quan hệ phù hợp.
- Graceful termination, PodDisruptionBudget, node failure, finalizers và controller behavior có thể tạo độ trễ.
- Cloud VM/node vẫn có thể tồn tại; xóa Pod **không tự scale down VM** trong mọi cluster.
- Cloud disks, Services, PVCs và snapshots **không chắc** thuộc cùng ownerReferences chain.

Một khoản compute phải được tính theo **thời gian node/capacity phát sinh phí** và attribution window, không đơn giản bằng “Pod hiện đang có” tại thời điểm chạy báo cáo.

### 4.4. Job và CronJob sau khi hoàn thành

`Job` đã `Complete` có thể vẫn tồn tại để lưu trạng thái/log metadata; Pod hoàn thành có thể được giữ theo cleanup/history rules. Với Jobs, `ttlSecondsAfterFinished` có thể giúp controller TTL xóa Job sau khi kết thúc theo điều kiện hỗ trợ.

```yaml
# TRÍCH ĐOẠN ĐẶT CHÍNH SÁCH CHO JOB DEMO; KHÔNG APPLY NẾU CHƯA REVIEW.
apiVersion: batch/v1
kind: Job
metadata:
  name: one-time-report
  namespace: sandbox
spec:
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo report"]
          resources:
            requests:
              cpu: "50m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Đây là ví dụ trong namespace `sandbox` giả định. TTLAfterFinished xử lý **Job Kubernetes theo cơ chế TTL**, không xóa mặc định object storage mà Job đã upload hoặc một cloud resource ngoài cluster.

CronJob có các lựa chọn giới hạn **số Jobs thành công/thất bại được giữ** (`successfulJobsHistoryLimit`/`failedJobsHistoryLimit`). Việc đặt history limits không thay quota/budget cho Jobs đang chạy hoặc không bảo đảm chi phí bên ngoài biến mất khi Job object bị xóa.

### 4.5. PVC, PV và reclaimPolicy

Đây là nơi thường phát sinh chi phí sau khi ứng dụng “biến mất”.

```text
Pod
  → PersistentVolumeClaim (PVC)
    → PersistentVolume (PV)
      → Cloud disk / network storage / CSI backend
```

Kubernetes phân biệt:

| Thành phần | Ý nghĩa | Chi phí có thể phát sinh |
| --- | --- | --- |
| PVC | Yêu cầu dung lượng/access mode của workload | Có thể dẫn tới provisioned storage |
| PV | Đại diện khối lưu trữ thực/cấp phát | Cloud disk hoặc backend allocation |
| StorageClass | Quy tắc provision, binding, expansion và reclaim mặc định cho PV động | Loại/hiệu năng storage chi phối đơn giá |
| VolumeSnapshot | Snapshot theo CSI snapshot APIs nếu hỗ trợ | Snapshot storage và retention |
| Backup bên ngoài | Bản sao dữ liệu do hệ thống khác tạo | Object storage/backup service riêng |

`persistentVolumeReclaimPolicy` thường có các giá trị:

- `Delete`: khi claim được giải phóng theo lifecycle và driver hỗ trợ, controller cố xóa PV/backend asset tương ứng. **Không xem là bảo đảm mọi cloud disk bị xóa tức thì** nếu CSI/controller lỗi hoặc resource còn finalizer.
- `Retain`: PV/backend storage **được giữ lại** để xử lý dữ liệu thủ công; chi phí có thể tiếp tục.

Một PVC có thể được giữ khi StatefulSet bị xóa hoặc scale down tùy **PVC retention policy**, ownerReferences và phiên bản. Không đồng nhất `scale replicas=0` với `PVC không còn`.

### 4.6. StatefulSet và PVC per ordinal

`StatefulSet` thường tạo PVC cho từng replica/ordinal qua `volumeClaimTemplates`:

```text
StatefulSet ledger, replicas=3
  ledger-data-ledger-0
  ledger-data-ledger-1
  ledger-data-ledger-2
```

Khi scale down từ 3 xuống 1:

- Pods ordinal 2 và 1 có thể bị xóa.
- PVCs tương ứng **có thể tiếp tục tồn tại** nếu policy giữ dữ liệu.
- Cloud disks/PVs có thể vẫn phát sinh storage charges.

Các phiên bản Kubernetes mới hỗ trợ `persistentVolumeClaimRetentionPolicy` với lựa chọn khi scale/down/delete theo điều kiện API; phải xem **chính sách cụ thể của StatefulSet** và StorageClass/PV reclaim policy trước khi cleanup.

**Không xóa PVC của database chỉ vì không có Pod Mount tại thời điểm kiểm tra.** Nó có thể là dữ liệu dự phòng được giữ có chủ đích.

### 4.7. VolumeSnapshot và backup

Một app xóa PVC nhưng vẫn có:

```text
VolumeSnapshot theo CSI
Backup object trong S3/GCS/Azure storage
Snapshot cloud do scheduler khác quản lý
```

có thể tiếp tục tạo chi phí. Snapshot có chính sách lifecycle/retention riêng; trong một số cơ chế, xóa VolumeSnapshot object không đồng nghĩa xóa snapshot backend nếu deletion policy giữ data.

Trước khi dọn:

1. Ai là data owner?
2. Retention theo pháp lý/tuân thủ/RPO/RTO là bao lâu?
3. Snapshot/backup có đang dùng cho restore/DR không?
4. Có sự kiện backup gần nhất và restore test không?
5. Chính sách xóa backend khi xóa Kubernetes object là gì?
6. Có invoice/cloud inventory chứng minh asset đã không còn phí?

### 4.8. Service kiểu LoadBalancer và external resources

```yaml
apiVersion: v1
kind: Service
metadata:
  name: edge-api
  namespace: orders-prod
spec:
  type: LoadBalancer
  selector:
    app: edge-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Đây là ví dụ **không apply**. Trên nhiều managed clusters, Service kiểu `LoadBalancer` khiến cloud controller tạo hoặc cấu hình load balancer ngoài Kubernetes. Các khoản có thể tính riêng:

- Giờ chạy load balancer.
- Load balancer capacity units/data processing theo provider.
- Public IP, private endpoint hoặc forwarding rules.
- Network egress/cross-zone transfer.
- TLS termination/certificates/logging tùy dịch vụ.

Xóa Deployment **không tự xóa Service** nếu Service được quản lý độc lập. Xóa Service thường kích hoạt cleanup external LB theo controller/finalizers, nhưng lỗi/quyền cloud thiếu có thể để lại tài nguyên mồ côi. Cần đối soát **cloud inventory** thay vì chỉ nhìn `kubectl get svc`.

### 4.9. Ingress, Gateway API và shared LB

Một Ingress/Gateway có thể:

- Dùng shared L7 load balancer cho nhiều teams.
- Có dedicated load balancer cho một namespace.
- Dùng controller chạy trên Pods dùng chung node pool.
- Có domain/certificate/network processing phí riêng.

Không nên charge toàn bộ shared LB cho namespace chứa **Ingress Controller** rồi bỏ qua các teams dùng nó. Cần mô hình phân bổ theo **hostname/routes/traffic bytes/requests**, tỷ lệ đường truyền hoặc một business rule được công bố.

Trong shared infrastructure, “owner Kubernetes object” và “beneficiary của chi phí” có thể là **hai thực thể khác nhau**.

### 4.10. Node/VM và cluster autoscaling

Cluster Autoscaler hoặc một node provisioning controller có thể scale down những node thỏa điều kiện, nhưng:

- Node có DaemonSets, PDB/eviction restrictions, local storage, topology constraints hoặc Pods chưa di chuyển có thể không scale down.
- Node đang trống trong vài phút vẫn có thể bị tính phí cho giờ/phút đó theo cloud.
- Reserved/committed usage hoặc dedicated instance fees có thể còn dù VM đã bị xóa; cần chính sách financial allocation riêng.
- GPU/large-memory nodes có unit cost cao; idle capacity không được “miễn phí” chỉ vì không có requests.

Việc tự `kubectl delete node` **không phải** quy trình cloud deprovisioning an toàn; thao tác đó có thể chỉ xóa Kubernetes Node object hoặc làm scheduler/controller trạng thái sai. Cleanup node phải đi qua cluster autoscaler/node pool/cloud lifecycle của platform.

### 4.11. Finalizers và orphan resources

`metadata.finalizers` giúp controller đảm bảo cleanup trước khi Kubernetes object bị xóa hoàn toàn. Khi external cleanup gặp lỗi, object có thể kẹt `Terminating`.

Không nên xóa finalizer thủ công chỉ vì object không biến mất:

```text
Kubernetes object stuck Terminating
   ↓
Finalizer đang chờ cloud disk/LB cleanup
   ↓
Force-remove finalizer không sửa lỗi external cleanup
   ↓
Cloud resource có thể bị orphan và tiếp tục tính tiền
```

Quy trình:

1. Xác định **controller sở hữu finalizer**.
2. Đọc Events/logs/Cloud API errors theo quyền.
3. Kiểm tra asset external tồn tại hay đã xóa.
4. Sửa nguyên nhân IAM/network/CSI/cloud controller lỗi.
5. Chỉ platform owner quyết định override theo runbook và ghi audit.

`ownerReferences` và Garbage Collector kiểm soát **Kubernetes objects**; không thay kiểm kê external cloud assets.

### 4.12. TTL/expiry là chính sách, không phải phép xóa tức thời

Một annotation vòng đời:

```yaml
metadata:
  annotations:
    finops.example.invalid/expires-at: "2026-12-10T18:00:00Z"
    finops.example.invalid/cleanup-owner: "service-catalog:team-analytics"
```

chỉ là **metadata theo quy ước**. Để tự cleanup namespace preview cần automation thực thi có safeguards:

- TTL controller/CI workflow có quyền scoped theo namespaces.
- Owner notification trước khi xóa.
- Cho phép gia hạn có phê duyệt.
- Phân biệt stateless data và PVC/backup giữ theo retention.
- Dry-run và danh sách tài nguyên external.
- Không áp TTL một cách mù quáng lên namespace có production data.

**Một expiry label/annotation không được xem là cơ chế security/retention hoàn chỉnh** nếu không có controller, policy và bằng chứng cleanup thật.

## 5. Bản đồ tất cả cost pools cần đối soát

### 5.1. Các nhóm chi phí

| Cost pool | Đơn vị hóa đơn/usage phổ biến | Bằng chứng Kubernetes | Nguồn bổ sung để đối soát |
| --- | --- | --- | --- |
| Compute node/VM | VM/node time, instance type | Node metadata, Pod placement/requests | Cloud billing/instance inventory |
| GPU/special hardware | Accelerator/node time, SKU, sharing | Extended resource requests, node labels | Accelerator billing, plugins/MIG allocations |
| Block storage | Provisioned GiB-time, performance tier | PVC/PV/StorageClass/CSI | Cloud disk inventory và billing |
| File/object storage | GiB, operations, requests | App metadata có thể có, không luôn qua PVC | Object/file service billing, bucket tags |
| Load balancer | Instance/capacity units/time | Service/Ingress/Gateway | Cloud LB resources/billing |
| Public IP | Address reservation/time | Service status có thể cung cấp IP | Cloud IP allocation inventory |
| Network egress | Bytes, region/zone path | CNI/flow metrics có thể cung cấp | Cloud network billing/flow logs |
| NAT/private endpoint | Gateway/runtime/bytes | Không có object Pod tương ứng bắt buộc | Cloud infrastructure/billing |
| Logs/metrics/traces | Ingest/storage/queries/retention | Agents, namespace metrics | Observability provider billing |
| Backups/snapshots | Snapshot bytes/retention | VolumeSnapshot objects nếu có | Cloud backup inventory/billing |
| Control plane/management | Cluster/service fee nếu có | Cluster inventory | Billing/accounting |
| Shared platform | DNS/CNI/CSI/ingress/monitoring | System namespaces, shared deployments | Cost pool được duyệt |
| Discounts/taxes/support | Account-level adjustments | Không nằm trong Pod manifest | Finance/billing export |

Không phải nhà cung cấp nào cũng tính mọi khoản thành **dòng hóa đơn riêng**. Hãy dùng **billing export thực** và contract của tổ chức, tránh tự nhân nhiều đơn giá giả định rồi vô tình double-count cùng một khoản.

### 5.2. Direct vs shared vs unallocated

Chia trước khi tính:

```text
Cost pool 1: Directly attributable
  → Dedicated disk, dedicated LB, node pool dành riêng,
    nếu có chứng cứ owner rõ.

Cost pool 2: Shared
  → Ingress chung, monitoring, control plane, network nền.
  → Cần quy tắc chia phí đã duyệt.

Cost pool 3: Idle / unallocated
  → Node reserved capacity chưa được gán theo phương pháp requests.
  → Cloud assets chưa có owner hoặc metrics bị thiếu.
  → Phải hiện riêng, không “nhét” vào team tùy ý.
```

Một **tổng phân bổ khớp hóa đơn** không tự chứng minh từng workload được gán đúng; còn cần xác minh owner, quy tắc phân bổ và nguồn dữ liệu.

### 5.3. Tài nguyên dùng chung và chi phí nền

Các cách chia shared costs:

| Cách chia | Phù hợp khi | Hạn chế |
| --- | --- | --- |
| Chia đều theo team/namespace | Chi phí nền cố định, số nhóm ít | Không phản ánh tải |
| Theo CPU/memory requested | Nền tảng phục vụ tỷ lệ workload tương đối | Team request cao chịu nhiều hơn, không phản ánh usage |
| Theo CPU/memory usage | Có dữ liệu usage đáng tin và workload tiêu thụ khác nhau | Baseline/idle và noisy workload khó xử lý |
| Theo lưu lượng requests/bytes | Shared LB, gateway/network | Cần metrics lưu lượng có tenant attribution |
| Theo business units | Chi phí platform theo chiến lược tài chính | Không phản ánh sử dụng kỹ thuật |
| Dedicated allocation | Có bằng chứng resource chỉ phục vụ một team | Không áp cho hạ tầng chia sẻ |

**Công bố phương pháp trước khi chargeback**, thống nhất chu kỳ thay đổi và cho team xem số liệu chi tiết để đối chiếu. Việc phân bổ shared cost có thể là chính sách quản trị hơn là phép đo vật lý chính xác.

### 5.4. Không phân bổ hai lần một khoản phí

Rủi ro thường gặp:

```text
Cloud hóa đơn VM node = $100.
Báo cáo A cộng $100 toàn node.
Báo cáo B tính thêm "CPU request cost" $70 từ cùng node,
  rồi cộng thành $170.
```

Nếu $70 CPU allocation là **một phần $100 của node**, nó **không phải khoản hóa đơn mới**. Cần sổ:

```text
node_cost = allocated_workload_node_cost + idle_node_cost
```

Không cộng `node_cost` lần thứ hai sau khi đã phân bổ hết vào workload/idle. Tương tự, phí block disk không được tính cả từ PVC estimator và cloud disk invoice như hai cost pool độc lập nếu thực chất là cùng resource.

### 5.5. Dữ liệu cloud billing có độ trễ

Hóa đơn có thể chốt muộn, điều chỉnh credits/commitments hoặc backfill usage. Một dashboard 10:00 hôm nay có thể dựa trên **ước tính**, trong khi hóa đơn cuối kỳ có số khác.

Mỗi số chi phí nên có:

```text
source: billing_export | rate_card_estimate | allocation_model
period_start / period_end
currency
status: estimated | preliminary | finalized
data_freshness
allocation_method_version
coverage_percent
```

Không trình bày chi phí ước tính từ request như **số tiền chắc chắn đã trả**.

## 6. Công thức cơ bản: CPU core-hours, memory GiB-hours và chi phí node

### 6.1. Đơn vị tài nguyên theo thời gian

Với một container có CPU request `500m` chạy trong 2 giờ:

```text
CPU request = 500m = 0,5 core
Time        = 2 hours
CPU requested core-hours = 0,5 × 2 = 1 core-hour
```

Với memory request `256Mi = 0,25Gi` trong 2 giờ:

```text
Memory requested GiB-hours = 0,25 × 2 = 0,5 GiB-hour
```

Đây là **tài nguyên được yêu cầu theo thời gian**, không phải CPU **thực thi** hay RAM **đã sử dụng** theo telemetry.

Với các mốc biến động, phải tính theo từng khoảng:

```text
Từ 09:00–10:00: request CPU 0,5 core → 0,5 core-hour
Từ 10:00–12:00: request CPU 1,0 core → 2,0 core-hours
Tổng trong 3 giờ = 2,5 requested core-hours
```

Không lấy request lúc 12:00 nhân 3 giờ rồi kết luận toàn cửa sổ đã giữ 1 core.

### 6.2. Một phương pháp phân bổ node cost theo requests

Giả sử ta có **một node cost pool** trong một khoảng đồng nhất:

```text
Node price (giả định)             = $1.20 / giờ
Node allocatable CPU             = 8 cores
Node allocatable memory          = 32Gi
Tỷ trọng phân bổ cost CPU        = 60%
Tỷ trọng phân bổ cost memory     = 40%
```

Để không double-count, tách $1.20/giờ thành hai phần:

```text
CPU cost pool / hour    = $1.20 × 60% = $0.72
Memory cost pool / hour = $1.20 × 40% = $0.48
Total                  = $1.20
```

Đơn giá **nội bộ cho phân bổ**, không phải giá public cloud CPU/memory:

```text
Allocated CPU rate    = $0.72 / 8 cores  = $0.09 per core-hour
Allocated memory rate = $0.48 / 32Gi     = $0.015 per GiB-hour
```

Một workload có `2 CPU` và `4Gi` requests, chạy đủ 10 giờ, sẽ được gán:

```text
CPU allocated cost    = 2 cores × 10 h × $0.09  = $1.80
Memory allocated cost = 4 GiB × 10 h × $0.015   = $0.60
Total workload node allocation                = $2.40
```

**Quan trọng:** Giá $0.09 và $0.015 do chính sách phân bổ **tự tính từ tổng node price**. Không được cộng thêm chúng vào $1.20/giờ lần nữa.

### 6.3. Một cửa sổ 10 giờ với hai workload

Giả định:

| Thuộc tính | Workload A (Orders) | Workload B (Payments) |
| --- | ---: | ---: |
| Owner/cost center | `cc-orders` | `cc-payments` |
| CPU requests liên tục | 2 cores | 1 core |
| Memory requests liên tục | 4Gi | 8Gi |
| Thời gian | 10 giờ | 10 giờ |
| CPU core-hours | 20 | 10 |
| Memory GiB-hours | 40 | 80 |

Giá phân bổ như trên:

**Orders/A**

```text
CPU    = 20 core-hours × $0.09   = $1.80
Memory = 40 GiB-hours × $0.015  = $0.60
Total A node allocation         = $2.40
```

**Payments/B**

```text
CPU    = 10 core-hours × $0.09  = $0.90
Memory = 80 GiB-hours × $0.015 = $1.20
Total B node allocation        = $2.10
```

**Tổng node spend**

```text
Node cost = $1.20/h × 10h = $12.00
Allocated A = $2.40
Allocated B = $2.10
Remaining unallocated/idle = $12.00 - $2.40 - $2.10
                            = $7.50
```

Sổ chi phí:

| Đối tượng | CPU allocation | Memory allocation | Tổng |
| --- | ---: | ---: | ---: |
| Orders A | $1.80 | $0.60 | $2.40 |
| Payments B | $0.90 | $1.20 | $2.10 |
| **Idle/unallocated pool** | $4.50 | $3.00 | **$7.50** |
| **Tổng node pool** | **$7.20** | **$4.80** | **$12.00** |

Giải thích phần idle theo resource:

```text
Tổng allocatable CPU-hours = 8 cores × 10h = 80
Requested CPU-hours       = 20 + 10 = 30
Unallocated CPU-hours     = 50
50 × $0.09 = $4.50

Tổng allocatable memory GiB-hours = 32Gi × 10h = 320
Requested memory GiB-hours        = 40 + 80 = 120
Unallocated memory GiB-hours      = 200
200 × $0.015 = $3.00

Idle total = $4.50 + $3.00 = $7.50
```

**Cần hiểu chữ “idle”:** Đây là **phần chi phí chưa được gán theo phương pháp request-weighted**. Nó không chứng minh CPU cycles/RAM pages của node không hề được system processes, DaemonSets, kubelet hay ứng dụng sử dụng. Trong ví dụ ta đã chọn allocatable 8 CPU/32Gi và chỉ hai workloads để tính đơn giản. Với cluster thật cần phân bổ system overhead theo chính sách và tránh gán “idle” thành một đo lường usage chính xác.

### 6.4. Thêm disk, LoadBalancer và shared monitoring

Giả sử cũng trong 10 giờ có:

```text
Node pool                       = $12.00
Dedicated LoadBalancer Orders  = $2.00
Dedicated PVC storage Payments = $1.00
Shared monitoring/platform     = $3.00
--------------------------------------
Total cost pool                = $18.00
```

Quy tắc công bố:

- `$2.00` LoadBalancer gán trực tiếp Orders vì có owner/ràng buộc chắc chắn.
- `$1.00` PVC gán trực tiếp Payments.
- `$3.00` shared monitoring chia đều cho hai teams: `$1.50` mỗi team.
- `$7.50` node idle/unallocated **giữ thành khoản riêng**, không tự chuyển hết cho hai team.

Kết quả:

| Khoản | Orders | Payments | Idle/unallocated | Tổng |
| --- | ---: | ---: | ---: | ---: |
| Node CPU + memory allocation | $2.40 | $2.10 | $7.50 | $12.00 |
| LB trực tiếp | $2.00 | $0.00 | $0.00 | $2.00 |
| PVC trực tiếp | $0.00 | $1.00 | $0.00 | $1.00 |
| Shared monitoring (50/50) | $1.50 | $1.50 | $0.00 | $3.00 |
| **Tổng** | **$5.90** | **$4.60** | **$7.50** | **$18.00** |

Kiểm tra:

```text
$5.90 + $4.60 + $7.50 = $18.00
```

**Không cần gán toàn bộ idle cho Orders/Payments để tổng reconcile.** Đơn vị tài chính/platform có thể chọn charge idle theo quy tắc khác, nhưng phải tách rõ **phần do team dùng** và **phần shared/headroom** nhằm tránh kết luận sai về hiệu quả của ứng dụng.

### 6.5. Nếu muốn chargeback toàn bộ idle thì sao?

Có nhiều mô hình:

**Mô hình 1 — Platform giữ idle**

```text
Orders   = $5.90
Payments = $4.60
Platform idle budget = $7.50
```

Ưu: nhóm ứng dụng thấy phần request attribution rõ. Nhược: platform cần budget cho headroom và có thể thiếu động lực team giảm overprovisioning.

**Mô hình 2 — Chia idle theo requested node allocation**

Tỷ trọng requests allocation:

```text
A share = 2.40 / (2.40 + 2.10) ≈ 53.33%
B share = 2.10 / (2.40 + 2.10) ≈ 46.67%
```

Đưa `$7.50` idle vào hai team theo tỷ trọng, sau khi phê duyệt quy tắc:

```text
Orders thêm idle ≈ $4.00
Payments thêm idle ≈ $3.50
```

Khi đó:

```text
Orders charge = 5.90 + 4.00 = $9.90
Payments charge = 4.60 + 3.50 = $8.10
Total = $18.00
```

**Hai mô hình đều có tổng khớp cost pool, nhưng động lực quản trị khác nhau.** Không thay đổi chính sách giữa tháng mà không versioning hoặc áp hồi tố không thông báo.

### 6.6. Kiểm tra hệ số phân bổ

Để tránh lỗi nhập:

```text
cpu_weight + memory_weight = 1
0 ≤ allocated_resource_share ≤ 1 nếu không oversubscribed theo phương pháp
allocated + idle + unassigned = node cost
direct + shared + node = selected total cost pool
```

Trong thực tế CPU requests/memory requests có thể vượt allocatable tổng qua lỗi đo, time window mismatch, stale data hoặc một số semantics quản trị; **đừng clamp âm thành 0 rồi giấu sai lệch**. Tạo mục `reconciliation_error`, điều tra data quality/overlap/price source.

### 6.7. Cost theo usage khác cost theo requests thế nào?

Xét Pod A:

```text
request CPU = 2 cores
actual CPU usage trung bình ≈ 0,2 cores
```

Nếu phân bổ theo **requests**, A nhận chi phí cho 2 cores reserved theo mô hình. Nếu phân bổ theo **measured usage**, A chỉ được gán theo 0,2 core usage và phần còn lại có thể được tính vào idle/shared theo quy tắc.

Hai cách trả lời câu hỏi khác nhau:

- **Request-based allocation**: Ai đã **đặt chỗ** cho capacity, khiến scheduler không thể dùng nó cho mục đích khác?
- **Usage-based allocation**: Ai đã **tiêu thụ được đo** ở thời điểm chạy?

Một dashboard tốt có thể hiển thị **cả hai**:

```text
requested_cost_estimate
used_cost_proxy
request_to_usage_ratio
idle_allocated
actual_cloud_cost
```

Nhưng không gọi `usage-based proxy` là hóa đơn của riêng workload nếu cloud vẫn tính node theo uptime.

### 6.8. Sự khác nhau giữa efficiency và spend

Ví dụ:

```text
Ngày 1:
  Node pool 8 cores, giá $12/ngày.
  Workload dùng CPU trung bình 1 core.
  Efficiency CPU thấp.

Ngày 2:
  Workload CPU request giảm, nhưng node pool vẫn chạy 24h.
  Cloud node spend vẫn $12/ngày.
```

Right-sizing requests **cải thiện khả năng đóng gói** nhưng chỉ giảm cloud bill khi nó dẫn tới hành động **giảm số node/SKU/time**, hoặc giảm dịch vụ tính theo usage/provisioned capacity. Một bảng “estimated savings” không được coi là realized savings nếu autoscaler/node pool không thực sự deprovisioned.

## 7. Dựng pipeline đối soát có thể kiểm tra lại

### 7.1. Sơ đồ dữ liệu

```mermaid
flowchart TD
    K["Kubernetes API inventory\nnamespace, labels, Pod UID, ownerReferences,\nrequests/limits, node, PVC/PV"]
    M["Metrics/time series\nCPU, memory, network, disk,\nGPU theo thời gian"]
    B["Cloud billing exports\nnode/disk/LB/network/discounts"]
    C["Service catalog / IAM\nowner, cost-center, thời gian hiệu lực"]
    N["Cloud asset inventory\nVM, disks, snapshots, LB, IP"]
    T["Normalization\nunits, UTC, resource IDs, time windows"]
    J["Temporal joins\npod_uid + node_id + ownership history"]
    A["Allocation model\nrequest/usage/shared/idle"]
    R["Reconciliation\nallocated + residual = billed pools"]
    S["Showback / chargeback\nowner + confidence + source"]
    K --> T
    M --> T
    B --> T
    N --> T
    C --> T
    T --> J --> A --> R --> S
```

Mỗi nguồn có trách nhiệm:

| Nguồn | Điều xác minh được | Điều không tự chứng minh |
| --- | --- | --- |
| Kubernetes API snapshot | Pod/namespace/owner/requests hiện có | Usage history của Pod đã xóa, cloud price thật |
| Metrics Server | Usage gần đây nếu sẵn sàng | Monthly billing, dữ liệu quá khứ đầy đủ |
| Prometheus/cAdvisor/OTel metrics | Usage theo thời gian nếu retention/scrape đầy đủ | Cloud invoice đã trừ discounts |
| kube-state-metrics | Desired/current object state và resource metadata theo metrics | Không phải hóa đơn và không tự biết owner business thật |
| Cloud billing export | Chi phí bị tính ở account/project/subscription | Pod UID/team đúng nếu không có mapping |
| Cloud inventory | Resource external còn tồn tại và metadata | Mọi resource chắc được chia tiền chính xác |
| Service catalog | Owner/on-call/team và cost center được duyệt | Pod nào từng chạy tại giờ X nếu thiếu history |

Không nên lấy một snapshot `kubectl get pods` tại cuối tháng để phân bổ **toàn bộ chi phí tháng**: Pods đã bị xóa, node đã scale down và owners đã đổi sẽ mất dấu nếu không có event/history.

### 7.2. Chuẩn hóa thời gian và đơn vị

Lưu:

```text
period_start_utc
period_end_utc
cluster_id
namespace_uid
pod_uid
node_provider_id
resource_id
owner_id
source_system
currency
effective_cost
usage_quantity
unit
allocation_method_version
```

Chuyển CPU millicores sang cores, `Mi/Gi` thành GiB, bytes sang đơn vị cloud invoice theo quy định, timestamp thành UTC hoặc timezone kế toán nhất quán.

Ví dụ bug:

```text
CPU 500m bị hiểu là 500 cores → chi phí phóng đại 1000 lần.
Memory 512Mi bị hiểu là 512Gi → phóng đại 1024 lần.
Usage sample 5 phút nhân như một giờ → phóng đại 12 lần.
```

Unit conversion là bước kiểm tra bắt buộc, không phải định dạng hiển thị.

### 7.3. Khóa join tài nguyên

Ưu tiên:

- Pod `metadata.uid` + cluster ID.
- Node `spec.providerID` hoặc asset ID cloud được xác minh; tên node có thể tái sử dụng.
- PVC UID và PV UID, `volumeHandle`/cloud disk ID theo CSI khi có.
- Service UID + cloud LB ID, public IP/forwarding resource ID.
- Namespace UID và lịch sử tên/owner.
- OwnerReferences và thời điểm owner chain còn tồn tại.

Nếu không có cùng một ID giữa systems, cần **mapping table** và provenance. Matching bằng tên chuỗi không có thời điểm có thể gán nhầm Pod của hai lần triển khai hoặc disks được recreate.

### 7.4. Temporal join chứ không phải latest-label join

Một Pod đổi label/team giữa chu kỳ, Node được thay loại instance, LB được migrate hoặc namespace đổi owner.

Phương pháp:

```text
cost_record [10:00, 11:00)
  → find Pod/Node/Owner records valid within [10:00, 11:00)
  → split interval tại các thời điểm thay đổi nếu cần
  → allocate theo state/price tương ứng
```

Không join `cost_record tháng 11` với `namespace label ngày 29/11` rồi giả định đó là owner cả tháng. Sử dụng **valid-from/valid-to** và lưu lịch sử changes.

### 7.5. Pod đã bị xóa và metrics retention

Pods ngắn hạn có thể tồn tại dưới thời gian scrape:

```text
Job Pod chạy 20 giây.
Metrics scrape mỗi 60 giây.
Pod sinh và mất giữa hai lần scrape.
→ usage có thể không có sample.
```

Không tự quy `usage=0` cho Job ấy. Có thể dùng:

- Kubernetes object/events/Job status duration.
- Requests × runtime như proxy **có ghi là estimate**.
- Higher-resolution metrics hoặc tracing nếu sẵn có.
- Log/job execution records có phân quyền, không lộ secrets.

Khoản không chắc chắn cần được gắn `confidence: low` hoặc `unattributed`, không biến missing metrics thành zero cost.

### 7.6. Chọn cửa sổ tính tiền

Thực tế có thể:

- Số liệu Pod theo 1 phút/5 phút.
- Billing cloud theo giờ/ngày nhưng xuất muộn.
- IAM/owner mapping đổi giữa ngày.
- Tháng kế toán cắt ở timezone khác.

Để đối soát, chọn một **time grain** phù hợp (ví dụ 1 giờ cho nội bộ) và lưu raw source resolution. Khi dữ liệu billing cuối kỳ tới, thực hiện **reconciliation adjustment** thay vì viết đè số cũ không lưu phiên bản.

### 7.7. Confidence và coverage

Sổ chi phí nên có các cột:

```text
attribution_confidence = high | medium | low | unknown
metric_coverage_pct
owner_mapping_source
billing_data_status = estimate | preliminary | finalized
unallocated_reason
```

Ví dụ:

| Chi phí | Trạng thái | Lý do |
| --- | --- | --- |
| Dedicated LB có cloud ID và owner được duyệt | High | Mapping 1:1 có audit |
| Pod CPU request từ snapshot liên tục | Medium/High | Có đủ time-series và UID |
| Pod Job 20 giây không scrape được | Low | Dùng runtime/request proxy |
| Cloud snapshot không có owner tag | Unknown | Chưa xác nhận beneficiary |

Mục tiêu không phải ép 100% chi phí “được gán” nếu bằng chứng yếu, mà là **tăng tỷ lệ attribution có căn cứ**.

### 7.8. Bất biến đối soát (reconciliation invariants)

Với từng cost pool và kỳ:

```text
billed_pool =
    direct_allocated
  + shared_allocated
  + idle
  + unattributed
  + reconciliation_adjustments
```

Trong implementation phải có một số khoản **adjustment âm/dương** (credits, refunds, commitments), nhưng cần ghi rõ nguồn và không dùng adjustment như “thùng rác” che sai số.

Giám sát:

```text
absolute_reconciliation_error
relative_reconciliation_error
unattributed_percent
missing_telemetry_percent
unlabeled_pod_percent
stale_owner_mapping_count
orphan_cloud_resource_count
```

Khi tổng không khớp:

1. Kiểm tra cùng kỳ, timezone, currency và billing statuses.
2. Kiểm tra asset IDs, không join trùng PVC/VM.
3. Kiểm tra discounts/credits/commitment fees được xử lý ở đâu.
4. Kiểm tra metrics gaps và Pods đã xóa.
5. Kiểm tra owner changes/relabel.
6. Kiểm tra shared/idle có bị cộng hai lần không.

### 7.9. Chi phí theo requests và usage cần versioned method

Nếu tháng trước dùng 60% CPU/40% memory theo requests, tháng này dùng 70% CPU/30% memory theo usage, team có thể nhìn thấy biến động dù cloud spend không đổi.

Do đó báo cáo cần:

```text
allocation_method = requests-weighted-v1
cpu_weight = 0.60
memory_weight = 0.40
shared_overhead_method = equal-team-share-v1
idle_policy = separate-platform-pool
valid_from = YYYY-MM-DDTHH:MM:SSZ
```

Quy tắc chỉ thay sau review, **không retroactively “di chuyển” tiền giữa teams** nếu không có cơ chế điều chỉnh được công bố.

## 8. Showback, chargeback và trách nhiệm giải trình

### 8.1. Showback: hiển thị để học và tối ưu

**Showback** là báo cáo cho team biết ước tính/phân bổ chi phí sử dụng hạ tầng, thường **chưa phải giao dịch thanh toán nội bộ**.

Một bảng showback hợp lý:

| Team | Compute allocated | Storage | Network/LB | Shared overhead | Unallocated/idle | Mức tin cậy |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Orders | Có số theo kỳ | Có số theo kỳ | Có số theo kỳ | Theo công thức | Có thể tách riêng | High/Medium |
| Payments | Có số theo kỳ | Có số theo kỳ | Có số theo kỳ | Theo công thức | Có thể tách riêng | High/Medium |
| Unknown | Chưa gán | Chưa gán | Chưa gán | Nếu không xác định | Theo lý do | Low/Unknown |

Khởi đầu bằng showback giúp tìm:

- Workloads không có owner/cost center.
- Requests lớn so với usage.
- HPA max replicas vượt quota/budget.
- Disks/snapshots/LoadBalancers còn sống sau khi service nghỉ.
- Chi phí idle từ node pools/commitments khó giải thích.

**Không biến showback thành công cụ đổ lỗi** khi nguồn dữ liệu chưa đủ. Thay vào đó công bố method, giúp team phản hồi ownership và đối chiếu.

### 8.2. Chargeback: gắn tiền vào ngân sách

**Chargeback** là phân bổ chi phí thành trách nhiệm tài chính thực cho bộ phận/đơn vị. Điều này đòi hỏi:

1. **Quy tắc công bố trước** kỳ tính tiền.
2. Owner mapping và service catalog có kiểm soát.
3. Tài khoản/currency/billing exports được finance công nhận.
4. Xử lý discounts, credits, commitments, refunds và tax/support charges theo chính sách kế toán.
5. Quy tắc chia idle/shared cost được phê duyệt.
6. Quy trình khi team đổi owner hoặc dispute.
7. Audit/khả năng tái lập với cùng input/method version.
8. Điều kiện kết sổ và điều chỉnh cuối kỳ.

Một số tổ chức chỉ cần **showback** và quản lý ngân sách tập trung. Không có yêu cầu bắt buộc mọi namespace Kubernetes phải được chargeback 100%.

### 8.3. Tranh chấp chủ sở hữu

Giả sử Payments cho rằng một PVC gắn nhãn `cc-payments` thật ra thuộc Orders.

Quy trình defensible:

```text
1. Đóng băng record gốc: PVC UID, PV/cloud disk ID, timestamps,
   labels và mapping source.
2. Xác định ai tạo, ai sử dụng, ownerReferences/claimRef,
   volume attachments và service catalog owner.
3. Kiểm tra lịch sử chuyển quyền (valid_from/valid_to).
4. Có người có thẩm quyền phê duyệt reclassification.
5. Ghi adjustment/phiên bản báo cáo thay vì sửa âm thầm raw history.
```

Một app-team label hiện tại **không đủ** để chuyển khoản phí đã chốt nếu có bằng chứng lịch sử mâu thuẫn.

### 8.4. Phân bổ shared platform: công bằng hay động lực?

Một khoản monitoring chung có thể được chia theo:

- **Equal split** để đơn giản.
- **Log ingestion bytes** vì nhiều log tạo chi phí lưu trữ cao.
- **Active services count** nếu chi phí chủ yếu theo dịch vụ.
- **CPU/memory requests** khi mục tiêu là đặt chỗ hạ tầng.
- **Business-weighted** khi finance chọn funding model khác.

Mỗi lựa chọn có trade-off. Ví dụ dùng log bytes có thể khuyến khích giảm logging cần thiết cho security nếu không có minimum requirements. Dùng requests có thể khuyến khích underrequest nguy hiểm. Vì vậy **quy tắc phân bổ phải đi kèm guardrails an toàn và SLO**, không chỉ tối ưu con số thấp nhất.

### 8.5. Thước đo unit economics

Để đánh giá cost/value, ghép hạ tầng với metric nghiệp vụ:

```text
cost_per_1k_successful_requests
cost_per_order_processed
cost_per_gib_processed
cost_per_active_tenant
cost_per_batch_completed
```

Ví dụ hoàn toàn giả định:

```text
Tháng A: service allocated cost = $200, xử lý 2.000.000 requests.
Cost per 1.000 requests = $200 / 2000 = $0.10.
```

Với unit cost:

- Định nghĩa **request thành công** hay mọi requests; retries có tính không?
- Dữ liệu về traffic có độ phủ đủ không?
- Có tính shared/idle cost không?
- Các mốc thời gian cost và business activity có đồng nhất không?
- SLO/quality có đổi không? Giảm cost nhưng tăng error rate không phải tối ưu.

## 9. Các nguồn công cụ: dùng đúng để tránh suy luận sai

### 9.1. kubectl và metrics

`kubectl get/describe` giúp xem Kubernetes object state, quotas, labels, requests. `kubectl top` dùng metrics server cho usage gần thời điểm đọc, **không** tạo hoá đơn hay lịch sử.

Ví dụ:

```bash
kubectl get pods -n YOUR_NAMESPACE
kubectl get resourcequota,limitrange -n YOUR_NAMESPACE
kubectl top pods -n YOUR_NAMESPACE --containers
```

Nếu Metrics Server không được cài hoặc RBAC không cho phép, `kubectl top` có thể thất bại. Dùng pipeline monitoring được phê duyệt hoặc đánh dấu `usage_missing`, không tự điền usage=0.

### 9.2. kube-state-metrics

`kube-state-metrics` cung cấp metrics từ trạng thái các Kubernetes resources, chẳng hạn owner/labels/requests/limits mà implementation/version expose. Nó hữu ích cho tracking metadata theo thời gian nếu Prometheus scrape/retention đủ.

Nhưng:

- Không phải nguồn CPU usage thực của container.
- Không có cloud price/discounts tự động.
- Khi Pod biến mất và metrics hết retention, history có thể không còn.
- Labels cardinality cao có thể làm chi phí Prometheus tăng.

**Không export mọi label nhạy cảm** vào metrics chỉ để làm chargeback; cấu hình allowlist, tenant privacy và cardinality controls.

### 9.3. Prometheus, OpenTelemetry và CNI/flow metrics

Prometheus hoặc pipeline tương đương có thể lưu:

- CPU counter rates.
- Memory working set/resident/usage theo định nghĩa metric.
- Network ingress/egress bytes, packet counts.
- Disk I/O throughput/latency nếu collector expose.
- Node/pod/container labels liên kết owner, với cardinality kiểm soát.

OpenTelemetry giúp chuẩn hóa/thu thập traces/logs/metrics; nhưng **không tự tạo cloud cost mapping** nếu không có billing và attribution rules. Network bytes từ Pod không nhất thiết bằng egress bytes bị cloud charge (có overhead, zones, direction, NAT, peering/egress tiers).

### 9.4. OpenCost và các nền tảng FinOps

Các giải pháp như **OpenCost** hoặc nền tảng quản lý chi phí Kubernetes có thể giúp ước tính/phân bổ chi phí cluster theo workload/namespace và kết nối pricing/billing. Chúng **không thay**:

- Service catalog owner mapping.
- Chính sách idle/shared cost/discounts.
- Billing export kiểm toán.
- Lifecycle cleanup cloud assets.
- Bảo vệ labels và dữ liệu nhạy cảm.

Tính năng, schema, hỗ trợ cloud/provider và độ chính xác có thể khác theo phiên bản/configuration. **Không coi số “cost” từ một bảng điều khiển là hóa đơn cloud đã chốt** nếu chưa có reconciliation.

### 9.5. Cloud billing và cloud inventory

Để tính spend thực, cần dữ liệu cloud được cấp phép đọc:

- Account/project/subscription và billing period.
- Resource ID, usage type, region/zone, instance/disk/LB class.
- Discounts/credits, commitments/Spot, invoiced amount và currency.
- Kubernetes cluster mapping, node provider IDs, volume IDs.
- Data transfer/storage/snapshot/network usage.

Một cloud invoice có thể thiếu label Kubernetes; cần **join bổ sung**. Nếu resource cloud được tạo ngoài Kubernetes, phải quy owner bằng cloud tags/service catalog hoặc gán `unknown`; không tự gán cho namespace trùng tên.

### 9.6. Quy tắc bảo mật dữ liệu FinOps

Chi phí và metadata owner có thể nhạy cảm:

- Không gửi cloud billing exports, account IDs hoặc doanh thu khách hàng lên dịch vụ chưa được phê duyệt.
- Không đưa access tokens, kubeconfig keys, cloud IAM credentials vào báo cáo.
- Giới hạn quyền truy cập showback/chargeback theo team/finance.
- Redact resource names có thể chứa thông tin customer/project bảo mật.
- Thiết lập retention và encryption cho cost database/audit logs.
- Chỉ thu thập labels cần thiết; không nhân số series cho toàn bộ Kubernetes metadata.

## 10. Lab chỉ đọc: inventory owner, resources và vòng đời trên namespace được phép

Lab **không tạo/sửa/xóa** bất cứ tài nguyên Kubernetes nào. Chỉ dùng `kubectl get`/`describe`/`auth can-i`/`top` khi có quyền và số liệu giả định để tính cost. Bạn có thể làm phần tính tay hoàn toàn offline nếu không có cluster.

### 10.1. Điều kiện và an toàn

- Chọn một namespace **sandbox/test** mà bạn được phép đọc; không mặc định dùng `default` hoặc `kube-system`.
- Không yêu cầu `cluster-admin`, không đọc Secrets hoặc service account tokens.
- Không chạy `kubectl get all -A -o yaml` để gửi dữ liệu toàn cluster; đầu ra có thể chứa nội dung nội bộ không phù hợp chia sẻ.
- Những resource không đọc được vì RBAC thì đánh dấu **“không có quyền/không xác minh”**, không coi là không tồn tại.
- Các câu lệnh chỉ hiển thị metadata; vẫn không paste toàn bộ kết quả vào kênh public.

### 10.2. Kiểm tra context, namespace và quyền

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespaces

# Thay YOUR_NAMESPACE bằng namespace sandbox bạn đã được phép.
kubectl auth can-i get pods -n YOUR_NAMESPACE
kubectl auth can-i list deployments -n YOUR_NAMESPACE
kubectl auth can-i list persistentvolumeclaims -n YOUR_NAMESPACE
```

Nếu không có quyền list namespace toàn cluster, chỉ dùng namespace bạn đã được platform cung cấp; lỗi RBAC không phải lý do xin nâng quyền chỉ cho bài học.

### 10.3. Đọc nhãn chủ sở hữu

```bash
kubectl get namespace YOUR_NAMESPACE --show-labels
kubectl get deployments -n YOUR_NAMESPACE --show-labels
kubectl get pods -n YOUR_NAMESPACE --show-labels
```

Ghi vào bảng kiểm tra của riêng bạn:

| Resource | UID/name | Team label | Cost center label | Owner source | Độ tin cậy |
| --- | --- | --- | --- | --- | --- |
| Namespace | namespace ID | Có/thiếu | Có/thiếu | Namespace metadata | High nếu được bảo vệ |
| Deployment | deployment UID | Có/thiếu | Có/thiếu | GitOps/service catalog | Theo bằng chứng |
| Pod | pod UID | Có/thiếu | Có/thiếu | Pod labels/ownerReferences | Theo bằng chứng |

Nếu Pod không có team label nhưng Deployment có, hãy kiểm tra **`spec.template.metadata.labels`** thay vì tự kết luận Pod đã được gắn nhãn.

### 10.4. Đọc requests/limits và node placement

```bash
kubectl get pods -n YOUR_NAMESPACE -o wide

# Với một Pod bạn có quyền đọc:
kubectl get pod POD_NAME -n YOUR_NAMESPACE \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'

kubectl get pod POD_NAME -n YOUR_NAMESPACE \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.resources.requests.cpu}{"\t"}{.resources.requests.memory}{"\t"}{.resources.limits.cpu}{"\t"}{.resources.limits.memory}{"\n"}{end}'
```

Theo thứ tự cột trong câu lệnh cuối:

```text
container-name  cpu-request  memory-request  cpu-limit  memory-limit
```

Nếu field không có, output có thể trống — đừng tự điền giá trị giả. Kiểm tra Pod spec sau admission, LimitRange và semantics defaulting trên cluster.

Nếu được phép xem Node:

```bash
kubectl get nodes \
  -o custom-columns='NAME:.metadata.name,CPU_ALLOCATABLE:.status.allocatable.cpu,MEMORY_ALLOCATABLE:.status.allocatable.memory'
```

Node allocatable được dùng trong scheduler và trong một số mô hình cost allocation; nó không cho biết cloud bill rate. Đừng lấy Node name làm cloud resource ID nếu cloud inventory có stable provider ID khác.

### 10.5. Quan sát quota và LimitRange

```bash
kubectl get resourcequota,limitrange -n YOUR_NAMESPACE
kubectl describe resourcequota QUOTA_NAME -n YOUR_NAMESPACE
kubectl describe limitrange LIMITRANGE_NAME -n YOUR_NAMESPACE
```

Nếu namespace không có quota/LimitRange, hoặc bạn không có quyền đọc, ghi kết quả tương ứng; **không cần tạo policy mới** chỉ để hoàn thành lab.

Ghi rõ:

```text
requests.cpu: used / hard
requests.memory: used / hard
limits.cpu: used / hard nếu policy khai báo
pods: used / hard nếu quota kiểm soát
PVC count và requested.storage nếu kiểm soát
```

ResourceQuota `used` là **consumption theo quota accounting**, không phải CPU cycles và cũng không phải số tiền provider tính.

### 10.6. Quan sát storage và external-facing Services

```bash
kubectl get pvc -n YOUR_NAMESPACE -o wide
kubectl get svc -n YOUR_NAMESPACE -o wide
kubectl get ingress -n YOUR_NAMESPACE
```

Khi cluster không có Ingress resource/API hoặc caller thiếu quyền, bỏ qua tương ứng. Đối với PVC hãy ghi:

```text
name
UID
status Pending/Bound/Lost
requested storage
volumeName/PV reference nếu có
StorageClass
owner theo workload/service catalog
```

Nếu được platform cho đọc PV:

```bash
kubectl get pv
```

**PV là tài nguyên cluster-scoped**, có thể thấy thông tin về storage backend. Không yêu cầu quyền này trong lab nếu không có. Không suy mọi PVC thiếu Pod mount hiện tại đều có thể xóa.

Đối với Service kiểu LoadBalancer, việc thấy `EXTERNAL-IP` chỉ là một dấu hiệu có external resource; khoản phí LB/IP thật phải được đối chiếu **cloud inventory và billing**.

### 10.7. Quan sát usage nếu metrics sẵn sàng

```bash
kubectl top pods -n YOUR_NAMESPACE --containers
```

Khi có metrics, chọn một Pod và ghi:

```text
cpu_request
memory_request
observed_cpu_usage
observed_memory_usage
timestamp/độ trễ của lần đo nếu tool thể hiện
```

Nếu thấy `CPU: 50m` và request `200m`:

```text
Instantaneous utilization proxy ≈ 50/200 = 25%
```

Không kết luận Pod dùng 25% CPU suốt cả tháng. Một lần `kubectl top` là mẫu gần hiện tại, không phải series đủ để chargeback.

### 10.8. Tính core-hours/GiB-hours bằng số liệu **giả định**

Không cần cloud:

```text
Pod A:
  CPU request = 500m
  Memory request = 512Mi
  Runtime duration = 6h

CPU requested core-hours = 0,5 × 6 = 3
Memory requested GiB-hours = 0,5 × 6 = 3
```

Giả sử **đơn giá phân bổ nội bộ**:

```text
CPU rate = $0.09/core-hour
Memory rate = $0.015/GiB-hour

Pod A request allocation = 3 × $0.09 + 3 × $0.015
                         = $0.270 + $0.045
                         = $0.315
```

Đây là kết quả cost allocation **giả định** theo unit rate, không phải actual provider charge cho Pod A. Cần node cost pool, cloud bill và phần idle để reconcile.

### 10.9. Tự tạo showback giả định với hai team

Dùng data **hoàn toàn giả định**:

| Cột | Orders | Payments |
| --- | ---: | ---: |
| CPU request | 2 cores | 1 core |
| Memory request | 4Gi | 8Gi |
| Duration | 10h | 10h |
| CPU cost per core-hour | $0.09 | $0.09 |
| Memory cost per GiB-hour | $0.015 | $0.015 |

Hãy tính:

1. CPU core-hours và memory GiB-hours từng team.
2. Node cost allocation từng team.
3. Idle còn lại nếu total node pool là `$12.00`.
4. Thêm Orders LB `$2`, Payments PVC `$1`, shared monitoring `$3` chia đều.
5. Xác minh tổng `$18`.

**Đáp án:** Orders `$5.90`, Payments `$4.60`, idle/unallocated `$7.50`, tổng `$18.00`. Chi tiết phép tính nằm trong mục 6.

### 10.10. Đánh giá một resource mồ côi trên giấy

Tình huống:

```text
Namespace preview cũ đã xóa.
Cloud inventory vẫn có 1 disk 100Gi và 1 snapshot.
Không có owner tag.
PVC/PV không còn trong Kubernetes API.
```

**Không xóa ngay.** Hãy đề xuất quy trình:

1. Xác minh cloud resource IDs, created-at, tags và billing line.
2. Kiểm tra records của preview pipeline, backup/snapshot owner và IaC.
3. Tìm dấu vết PV reclaimPolicy/CSI cleanup, finalizer failures và retention policy.
4. Liên hệ data owner/security/finops.
5. Nếu đủ điều kiện xóa, có backup/recovery sign-off và change ticket.
6. Xóa qua công cụ có owner, kiểm tra cloud inventory/billing sau đó.

Điểm kết luận an toàn là **unknown owner → cần đối soát**, không phải “không thấy Pod → chi phí có thể xóa”.

### 10.11. Checklist kết quả lab

Sau lab bạn nên có:

- Một namespace được phép xem và owner metadata được ghi nhận.
- Một hoặc nhiều Pods/Deployments và requests/limits/Pod UID/node placement khi có quyền.
- Quota/LimitRange state hoặc ghi rõ không có/không được phép đọc.
- Danh sách PVC/Services LoadBalancer trong phạm vi cho phép, không kết luận cloud costs khi chưa có inventory.
- Phép tính core-hours/GiB-hours và showback giả định cộng khớp.
- Danh sách metadata còn thiếu làm attribution confidence thấp.
- Không tạo, sửa hoặc xóa Kubernetes/cloud resources.

## 11. Phát hiện và xử lý tài nguyên mồ côi (orphan resources)

### 11.1. Orphan không đơn giản là “không thấy Pod”

Một tài nguyên có thể **không gắn với Pod đang chạy** nhưng vẫn hợp lệ:

- PVC của StatefulSet được giữ để phục hồi dữ liệu khi scale up.
- Snapshot được giữ để đáp ứng retention/RPO.
- Public IP được reserve phục vụ failover.
- Node spare capacity được duy trì để chịu peak hoặc zone failure.
- Load balancer của một dịch vụ tạm thời scale về 0 nhưng sẽ phục vụ lại.
- Cloud disk của một DR replica chờ khởi động.

Chỉ khi đã xác minh **owner, mục đích, retention và không còn dependency**, mới có thể phân loại tài nguyên là **candidate for cleanup**.

### 11.2. Phân biệt tài nguyên mồ côi thực và giữ có chủ đích

| Dấu hiệu | Có thể là orphan? | Điều phải xác minh |
| --- | --- | --- |
| PVC không được Pod nào mount | Có thể | StatefulSet retention, backup/restore, owner |
| PV `Released` với `Retain` | Có thể còn disk | Reclaim policy, data retention, underlying cloud ID |
| LB không còn endpoint backend | Có thể | Maintenance, blue/green cutover, traffic, DNS |
| Public IP không attached | Có thể | Reserved IP for DR/failover, contract |
| Node không có app Pods | Có thể idle | DaemonSets/system Pods, autoscaler blockers, buffer/SLO |
| Job `Complete` > 30 ngày | Metadata cleanup candidate | Log/audit retention, output artifacts |
| Snapshot không có Kubernetes owner | Không đủ thông tin | Backup system ngoài cluster và pháp lý |
| Namespace label `expires-at` đã qua | Chưa tự đủ | TTL automation, được gia hạn hay chưa, exceptions |

**Bất kỳ thuật toán auto-delete nào dựa đơn thuần vào “không mount” hay “không có owner label” có thể xóa dữ liệu cần phục hồi.**

### 11.3. Quy trình an toàn sáu bước

```mermaid
flowchart TD
    A["Discover candidate\nK8s + cloud inventory"]
    B["Classify owner, data sensitivity,\ncriticality, retention"]
    C["Correlate usage, billing,\ndependencies, backup"]
    D{"Đủ bằng chứng và\nowner đã phê duyệt?"}
    E["Keep / investigate\nunknown owner"]
    F["Plan change + rollback\ncó audit và backup"]
    G["Cleanup qua controller/cloud IaC\nđúng owner"]
    H["Verify asset gone và\nbilling stop/adjust"]
    A --> B --> C --> D
    D -->|"Không"| E
    D -->|"Có"| F --> G --> H
```

Thông tin tối thiểu trong ticket:

```text
resource_id / cloud_asset_id
cluster_id / namespace / PVC/PV/Service UID nếu có
owner/team/cost_center
last_seen_in_Kubernetes
last_seen_in_cloud
recent_traffic_or_attachment_evidence
estimated_monthly_cost (source + confidence)
retention / legal_hold / DR dependency
cleanup_approval / change_window
verification_time / billing_followup
```

Không xóa cloud disk trước khi biết **dữ liệu nào đang ở trong nó**; không remove finalizer để làm biến mất Kubernetes object khi cloud cleanup chưa được xác minh.

### 11.4. Khi cloud resource tồn tại sau khi K8s object đã xóa

Khả năng:

1. Controller/CSI/cloud controller thiếu IAM permission để xóa.
2. Network endpoint đến cloud API lỗi hoặc retry chưa thành công.
3. Reclaim policy được thiết kế `Retain`.
4. Finalizer bị ép xóa và backend asset trở thành orphan.
5. IaC/cloud resource được tạo thủ công, không do Kubernetes sở hữu.
6. Deletion propagation, resource tags/IDs hoặc provider reconciliation có độ trễ.

Với mỗi trường hợp, hãy xác minh **asset ID** và mechanism tạo/xóa. Không đưa ra kết luận chỉ từ tên PVC/PV hoặc label.

### 11.5. Khi Kubernetes object còn nhưng cloud resource đã mất

Chiều ngược lại cũng xảy ra:

```text
Kubernetes PVC/PV còn tham chiếu disk.
Cloud disk đã bị xóa ngoài cluster.
→ Storage mount lỗi / PV lost / Pod Pending.
```

Đây là sự cố tính toàn vẹn dữ liệu, không phải một “chi phí tiết kiệm thành công”. Quy trình cần owner/storage platform xử lý, kiểm tra restore khả dụng và khôi phục GitOps/cloud source of truth.

### 11.6. Theo dõi saved cost thực

Một cleanup hoàn tất **chưa chắc** làm cloud bill giảm ngay bởi:

- Billing export bị trễ.
- Reserved/committed fees không giảm theo việc xóa instance.
- Disk snapshot/backup còn giữ chi phí.
- Shared LB/node vẫn chạy phục vụ workload khác.
- Savings chỉ giải phóng capacity nhưng chưa scale down node.

Phân biệt:

```text
potential_savings = ước tính trước khi thay đổi
realized_savings  = thay đổi cost pool thực sau khi đối soát hóa đơn,
                    đã điều chỉnh seasonality/traffic và discounts
```

Đừng báo cáo realized savings bằng cách chỉ lấy `requests_before - requests_after` nhân list-price.

## 12. Điều hành ngân sách và vòng đời với ResourceQuota, LimitRange, autoscaling

### 12.1. Quota bảo vệ admission budget, không tự đảm bảo budget tiền

Ví dụ:

```yaml
# Minh họa cấu hình, KHÔNG apply vào production.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: dev-resource-budget
  namespace: orders-dev
spec:
  hard:
    requests.cpu: "4"
    requests.memory: "8Gi"
    limits.cpu: "8"
    limits.memory: "16Gi"
    pods: "20"
    requests.storage: "50Gi"
    persistentvolumeclaims: "10"
```

Quota giúp phòng ngừa một namespace chiếm quá nhiều requests/objects theo định nghĩa. Tuy nhiên:

- Thực node/VM bill vẫn có thể phát sinh cho capacity nhàn rỗi.
- LB/NAT/egress có thể tăng mà không chạm quota requests CPU.
- Object storage và external managed service có thể không nằm trong Kubernetes quota.
- HPA có thể muốn scale nhiều hơn quota cho phép; Pods mới bị admission từ chối.
- Một namespace ít Pods vẫn có PVC lớn hoặc dịch vụ network tính tiền.

Vì vậy cần **budget alerts theo billing**, quota về resource, và ownership metadata — ba lớp độc lập.

### 12.2. LimitRange giúp quản lý defaults nhưng không thay sizing

`LimitRange` có thể đặt CPU/memory request/limit mặc định khi một container thiếu resources:

```yaml
# Ví dụ cấu hình đơn giản.
apiVersion: v1
kind: LimitRange
metadata:
  name: dev-container-limits
  namespace: orders-dev
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "1"
        memory: "1Gi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
```

Không đem manifest này apply lên environment thật khi chưa có owner. Defaults khiến requests **hiển thị trên Pod** dù Git Deployment template bỏ trống. Nếu FinOps gán chi phí theo requests, một thay đổi LimitRange có thể làm **chi phí phân bổ tăng/giảm** dù usage vật lý chưa thay đổi.

### 12.3. HPA và số replicas tăng

Giả sử:

```text
Một Pod:
  request.cpu = 250m
  request.memory = 256Mi
HPA minReplicas=2, maxReplicas=20
```

Khi HPA scale từ 2 lên 20:

```text
CPU requested:
  2 × 250m = 500m
  20 × 250m = 5000m = 5 cores

Memory requested:
  2 × 256Mi = 512Mi
  20 × 256Mi = 5120Mi = 5Gi
```

**HPA desired replicas** không có nghĩa 20 Pods đều được admission/scheduled; quota/node availability/PDB/rollout constraints còn ảnh hưởng. Cost model phải dùng **Pods thực và thời gian sống**, không lấy `maxReplicas` nhân số giờ cả tháng.

Nếu HPA tăng demand rồi Cluster Autoscaler tạo thêm VM/nodes, **real cloud spend** có thể tăng. Nếu HPA chỉ chiếm capacity node còn dư, bill compute node có thể không tăng ngay; **allocated cost** vẫn thay theo requests và policy.

### 12.4. VPA có thể làm cost attribution đổi dù replicas giữ nguyên

VPA khuyến nghị/điều chỉnh `requests.cpu` và `requests.memory` dựa trên sử dụng; khi requests tăng:

- Scheduler dùng tài nguyên nhiều hơn cho Pod mới/recreated theo mode.
- Request-based allocation cho workload tăng.
- ResourceQuota có thể chặn Pod update/recreation.
- Node autoscaler có thể cần capacity thêm.
- HPA CPU utilization có thể đổi vì mẫu số CPU request đổi.

Do đó báo cáo cần gắn:

```text
resource_request_changed_by
change_timestamp
vpa_update_mode (nếu có)
pod_uid / controller_uid
attribution_method_version
```

Không cộng `VPA recommendation` như tài nguyên đã thực dùng nếu nó chưa được áp lên Pod.

### 12.5. PodDisruptionBudget, priority và HA headroom

Node idle có thể là **sự đầu tư có chủ ý**:

- Giữ capacity để chịu node/zone failure.
- PDB/ngưỡng min availability khiến Pods không dễ bị evict.
- Priority classes hoặc taints dành node cho workload critical.
- Dedicated GPU node dùng theo ca/batch workload.
- Cluster autoscaler scale-down delays hoặc topology constraints.

Do đó “idle cost” không mặc nhiên là waste. Hãy phân loại:

```text
required_resilience_headroom
reserved_for_future_capacity
autoscaler_scale_down_blocked
oversized_node_or_workload
unattributed_telemetry
```

Chỉ sau khi hiểu nguyên nhân mới đề xuất giảm capacity/đổi node class.

### 12.6. Node Spot/preemptible và commitments

Với Spot/preemptible, chi phí/khả dụng có thể khác On-Demand; cần gắn **node instance type/lifecycle và effective rate theo thời gian**. Khi Pod được dời giữa node pools, một đơn giá cố định cả tháng có thể sai.

Discounts/Reserved Instances/Savings Plans/CUD hoặc các cơ chế tương tự cần mô hình:

- Ai nhận benefit của discount?
- Commitment fee được đưa vào node pool cost hay shared finance cost?
- Unused commitment có được báo riêng không?
- Chi phí node đã ngừng chạy có còn commitment obligations?

Không lấy list price từ Internet rồi trình bày như net billed spend của tổ chức.

### 12.7. Tài nguyên chuyên biệt và GPU

GPU thường được yêu cầu qua **extended resources** theo node/driver/plugin. Những yếu tố đặc biệt:

- GPU có thể được phân bổ nguyên device/slices/MIG/sharing theo platform.
- GPU utilization đo theo workload có thể khó nếu dùng chung một GPU.
- GPU request count không nhất thiết đồng nghĩa phần trăm thời gian GPU thực bận.
- GPU node có thể còn tính phí trong lúc không có Pod.
- ResourceQuotas có thể áp các extended resource requests khi cấu hình.
- DRA hoặc device allocation APIs có version/feature gates khác nhau.

Phân bổ GPU cost cần chính sách theo **device occupancy/time/slot hoặc request** phù hợp; nếu thiếu GPU telemetry, phải ghi đây là estimate, không tự giả định usage=100%.

### 12.8. Dedicated node pools vs multi-tenant node pools

**Dedicated node pool:** có thể phân bổ **toàn bộ node cost** cho team được chỉ định theo hợp đồng capacity reservation — kể cả idle — nếu điều này đã được phê duyệt.

**Shared node pool:** cần phân bổ theo workload requests/usage, đồng thời giữ shared/idle residual.

Không dùng một công thức requests-only cho cả hai rồi coi kết quả là “chi phí công bằng” mà chưa có business policy. Với node dedicated, idle có thể là chi phí của owner vì họ đặt capacity; với shared pools, idle có thể thuộc platform.

## 13. Quản trị thay đổi và dữ liệu: tránh chi phí bị gán sai

### 13.1. Ai được sửa owner/cost-center?

Nên phân quyền:

| Role tổ chức | Quyền vận hành phù hợp | Kiểm soát bắt buộc |
| --- | --- | --- |
| App team | Xem showback, đề xuất thay labels/requests | Không tự chuyển cost center sang team khác mà không approval |
| Platform | Tạo namespace/policies, quản lý node pools và integrations | RBAC, GitOps, SLO, audit |
| Finance/FinOps | Chốt allocation method và billing reports | Reconciliation, disputes, versioning |
| Security | Kiểm tra access, metadata trust, secret exposure | Least privilege, retention, audit |
| Data owner | Phê duyệt xóa dữ liệu/backup/volume | Data classification, legal hold, RPO/RTO |
| SRE/on-call | Xử lý sự cố capacity, drift và cost anomaly | Break-glass có audit, không tự xóa data |

Khi nhóm app được quyền sửa mọi `metadata.labels` của namespace, một cost-center label không thể được xem là danh tính tài chính đáng tin **nếu thiếu cơ chế kiểm soát**.

### 13.2. GitOps source of truth

Quản lý như code:

```text
namespace ownership metadata
Deployment/StatefulSet/CronJob Pod template labels
LimitRange và ResourceQuota
HPA/VPA/scheduling/node pool policies
StorageClass/PVC retention policy
Service/Ingress/Gateway ownership
Budget alert thresholds và cleanup policy
```

Nhưng cost actual xuất hiện từ **cloud billing**, không phải Git YAML. Source of truth có **hai phía**:

- Kubernetes/IaC: desired resources/ownership/policies.
- Cloud billing/inventory: tài nguyên và chi phí thực tế.

Một hệ thống đối soát cần theo dõi **drift giữa hai phía**, ví dụ PV Retain không còn trong namespace nhưng cloud disk tồn tại.

### 13.3. Kiểm tra metadata ở admission

ValidatingAdmissionPolicy/CEL, admission webhooks hoặc chính sách của platform có thể yêu cầu:

- Namespace phải có team/cost-center labels.
- Pod template có app/service/owner metadata theo chuẩn.
- Workload production phải có requests/limits phù hợp.
- Ephemeral namespace có TTL/owner được duyệt.
- Cấm labels sử dụng cost center không thuộc quyền team.

Thực thi phải dựa trên **nguồn quyền đáng tin** (service catalog, RBAC, namespace owner) chứ không chỉ tin giá trị tự khai.

Một policy bắt buộc mọi Pod có label trong khi cluster có nhiều controller-created Pods cần được **canary**; nếu bật Deny toàn cluster ngay có thể làm Deployments/Jobs/system Pods không tạo được.

### 13.4. Retention theo từng loại tài nguyên

| Resource | Có thể dùng cơ chế lifecycle nào? | Điều cần thẩm định |
| --- | --- | --- |
| Job | `ttlSecondsAfterFinished` | Job đã hoàn tất, logs/output retention |
| CronJob | history limits + Job TTL nếu cấu hình phù hợp | Jobs đang chạy không bị xóa nhầm |
| Pod ephemeral | Controller/namespace lifecycle workflow | Không xóa khi đang phục vụ traffic |
| Preview namespace | TTL controller/custom automation | Owner approval, Secrets/PVC/DB |
| StatefulSet PVC | `persistentVolumeClaimRetentionPolicy` khi hỗ trợ | Data survival, scale-down semantics |
| PV | `persistentVolumeReclaimPolicy` | Delete/Retain, CSI cleanup, backup |
| Snapshot/backup | Backup platform retention | Legal hold/RPO/RTO/restore |
| Service LB | Cloud controller + finalizers | Resource ID/cleanup đã hoàn tất |
| Node pool | Autoscaler/provider node lifecycle | PDB/HA/reservations/commitments |
| Cloud public IP/disk | Provider/IaC lifecycle | External dependencies, charges, access |

Không có một TTL annotation chuẩn thay mọi lifecycle controls trên bảng này.

### 13.5. Quy trình thay đổi owner

Ví dụ chuyển namespace `analytics-prod` từ team A sang team B:

1. Xác định thời điểm hiệu lực và approvers.
2. Cập nhật service catalog ownership.
3. Cập nhật namespace/workload labels qua GitOps.
4. Kiểm tra RBAC, IAM trust, on-call, alert routing và budget owner tương ứng.
5. Ghi timeline cho chargeback lịch sử.
6. Kiểm tra PVC, LB, Cloud resources ngoài Kubernetes có owner tags/mapping mới hay chưa.
7. Thực hiện reconciliation và publish report version mới.

Không chỉ đổi label trên Namespace rồi giả định mọi cloud assets và billing records tự thay owner.

### 13.6. Quy trình tắt một service (decommission)

Kế hoạch tắt dịch vụ nên liệt kê:

```text
1. Business owner sign-off, downstream consumers, DNS/traffic.
2. Backup/data retention/legal hold.
3. Deployment/StatefulSet/CronJob/Jobs/Pods cleanup plan.
4. Service/Ingress/Gateway/LB/IP cleanup plan.
5. PVC/PV/CSI volumes/snapshots/backup cleanup plan.
6. Cloud IAM roles, service accounts, Secrets, certificates.
7. Node pool/capacity/autoscaler adjustments, if dedicated.
8. Observability and audit retention.
9. Cloud inventory verification after deletion.
10. Billing export follow-up and realized savings calculation.
```

**Không thực hiện bước 3–7 nếu các approvals và data retention chưa rõ.** Có thể giữ chi phí dữ liệu hợp lệ sau khi service đã ngừng chạy.

### 13.7. Kiểm soát chi phí gián tiếp do logging và metrics

Một quyết định “giảm sampling” có thể tiết kiệm chi phí observability nhưng làm mất dữ liệu cần để **phát hiện sự cố hoặc đối soát chi phí**.

Với log/metrics pipeline:

- Điều chỉnh retention theo giá trị vận hành/compliance.
- Chọn labels cần thiết, tránh high cardinality per-request/user IDs.
- Không lưu payload/credentials nhạy cảm để làm báo cáo FinOps.
- Phân biệt ingest bytes và long-term storage costs.
- Giám sát tự thân chi phí collection của cost monitoring pipeline.

Một FinOps collector dùng nhiều CPU/logs cũng tạo chi phí; hãy đưa nó vào shared platform pool, không coi monitoring là miễn phí.

## 14. Runbook: đối soát sai lệch chi phí và điều tra một cost spike

### 14.1. Bắt đầu bằng đúng câu hỏi

Khi dashboard ghi “Orders tăng 60% chi phí tuần này”, ít nhất có bốn khả năng khác nhau:

1. **Cloud spend thực tăng:** node count/VM uptime, LB traffic, storage, network egress thật tăng.
2. **Allocation thay đổi:** requests/labels/weights đổi, nhưng tổng cluster bill gần như không đổi.
3. **Billing adjustment:** credits/discounts/commitment allocation hoặc export data hồi tố thay đổi.
4. **Data problem:** Pod UID duplicate, owner label mất, time window sai, missing metrics/price data.

Không đi thẳng tới thao tác scale down Pods chỉ vì một biểu đồ tăng. Trước hết xác định **trục tiền nào đang thay đổi**.

### 14.2. Runbook theo từng tầng

```mermaid
flowchart TD
    A["Cost spike / reconciliation gap"]
    B{"Source là actual billing\nhay request-based estimate?"}
    C["Billing: lọc resource ID,\nusage type, region, credits"]
    D["Allocation: kiểm tra\nmethod version, weights, owners"]
    E{"Cloud resource count/time\ncó thực tăng?"}
    F["VMs, LB, disks, snapshots,\ntraffic và commitments"]
    G{"K8s footprint thay đổi?"}
    H["Pod UID/time, HPA/VPA,\nJob/CronJob, quota, requests"]
    I{"Owner/namespace labels\nthay đổi?"}
    J["Temporal joins, catalog,\nGitOps, group approval"]
    K["Review idle/shared,\nmissing metrics, duplicates"]
    L["Tạo finding/owner,\nconfirm with finance"]
    A --> B
    B -->|"Billing"| C --> E
    B -->|"Estimate"| D --> G
    E -->|"Có"| F --> G
    E -->|"Không"| K
    G -->|"Có"| H --> I
    G -->|"Không"| I
    I -->|"Có"| J --> K
    I -->|"Không"| K
    K --> L
```

### 14.3. Đối soát cùng kỳ và đơn vị

Trước khi so hai biểu đồ:

```text
cost_window_start / cost_window_end
UTC vs timezone kế toán
currency và exchange-rate assumptions
gross vs net cost
invoice vs provisional estimates
commitments/credits/refunds
cost pool đã chọn
cluster_id/account/project
allocation_method_version
```

Một báo cáo 24 giờ UTC không thể so trực tiếp với báo cáo “ngày địa phương” nếu ranh giới ngày khác nhau. Một cost chart dùng giá list và một chart dùng actual cost sau commitments không có cùng meaning.

### 14.4. Phát hiện duplicate attribution

Một Pod có thể xuất hiện ở nhiều nơi:

```text
Deployment object
ReplicaSet object
Pod object
HPA target Deployment
```

Nếu báo cáo cộng resources của **Deployment template × replicas** và lại cộng **Pods thực** của Deployment, compute requests bị tính hai lần.

Đường đúng:

- Workload/controller là **đơn vị phân loại owner**.
- Pod UID và thời gian tồn tại là **đơn vị quan sát resources**.
- Node/provider resource ID và billing period là **đơn vị thực thu**.
- Mỗi physical cost pool chỉ được tính vào ledger **một lần**, sau đó phân bổ.

Tương tự, Cloud disk đang được PVC tham chiếu là **một tài sản**, không phải hai tài sản riêng vì có cả PVC object và PV object.

### 14.5. HPA scale-up hay label đổi?

Hai biểu đồ:

```text
Allocated cost Orders tăng.
Total cloud spend của cluster không tăng.
```

Khả năng:

- Orders có thêm Pods nhưng dùng node idle đang có.
- Team khác giảm requests nên tỷ lệ phân bổ thay đổi.
- Label/cost-center được cập nhật khiến attribution chuyển đội.
- Allocation weights/method đổi.

Không ghi đây là “cloud cost tăng” nếu cloud invoice không tăng. Có thể là **allocation shift** hoặc **usage redistribution**.

### 14.6. Node pool spend tăng nhưng Pods không tăng

Kiểm tra:

- VM/node mới được provision và vẫn chạy dù thiếu Pods do taints/affinity.
- Node group min size tăng do capacity buffer/SLO.
- Autoscaler không scale down vì PDB/DaemonSet/local storage/topology.
- Instance class/region/discount/lifecycle đổi.
- Worker nodes vẫn tồn tại sau khi workload bị xóa.
- Metrics collector thiếu visibility đối với system workloads.

Giảm node min capacity có thể ảnh hưởng HA; quyết định cần SRE/on-call và capacity plan, không chỉ finance.

### 14.7. Storage spend tăng dù không thêm PVC

Các giả thuyết:

- PVC đã được expand.
- Snapshot retention tăng.
- Backup/object storage tăng.
- Storage tier/IOPS/throughput được đổi.
- Disk orphan giữ lại sau PV reclaim policy.
- Workload write amplification/log retention tăng.
- Billing adjustments/historical backfill.

Xác minh storage assets và backup retention, không xóa PV/PVC dựa vào tổng số PVC.

### 14.8. Network spend tăng dù CPU ổn định

Network egress có thể tăng do:

- Cross-zone/cross-region calls.
- Chuyển traffic ra internet thay vì private endpoint.
- Retry storms và dữ liệu trả về lớn hơn.
- Load balancer traffic processing.
- NAT gateway/data transfer.
- CDN/cache miss hoặc data pipeline exports.

CPU/memory requests không cho biết chính xác bytes bị cloud tính phí. Cần cloud network billing/flow logs/correlation với application traffic. Không tự map toàn bộ egress vào một Pod chỉ vì nó có CPU usage cao.

### 14.9. Owner label thiếu sau deploy

Khi một Pod có `app.kubernetes.io/name` nhưng không có cost-center:

1. Kiểm tra Deployment/StatefulSet/Job `spec.template.metadata.labels`.
2. Kiểm tra namespace owner/allowed team mapping.
3. Kiểm tra Helm/Kustomize/GitOps template có đặt label đúng field không.
4. Kiểm tra admission mutation/validation nếu platform có.
5. Truy ngược ownerReferences/Pod UID và service catalog.
6. Ghi thời điểm mapping được xác minh; không áp hồi tố tùy tiện.

Một collector có thể hiển thị "unknown"; đó là tín hiệu cần sửa, không phải lý do tự gán đội đầu tiên xuất hiện trong namespace.

### 14.10. Thiếu metrics của Job ngắn hạn

Nếu Job chạy 10 giây nhưng scrape interval 60 giây, có thể **không có usage sample**. Sửa bằng:

- Job duration/controller events.
- Requested resource hours làm proxy có ghi chú.
- Scrape/telemetry retention phù hợp khi business value đủ lớn.
- Sử dụng workflow execution records hoặc batch job metrics nếu có.
- Mark estimated; không ghi workload cost bằng 0.

Với nhiều Jobs, cần thống kê theo `Job UID`/`CronJob owner` để tránh tên Pod liên tục thay đổi tạo series quá lớn.

### 14.11. Hóa đơn tăng do commitment/credit thay đổi

Ví dụ:

```text
Tháng trước node gross spend = $100, credit = -$30, net = $70.
Tháng này gross spend = $100, credit = $0, net = $100.
```

Net spend tăng `$30` dù VM usage **không tăng**. Không thể quy lỗi cho team ứng dụng chỉ vì label của họ chiếm nhiều node.

Finance/FinOps cần xác định liệu credit/commitment được đưa vào workload effective cost hay thành một account-level adjustment.

### 14.12. Kết luận một incident cost phải gồm những gì?

Một finding tốt:

```text
What changed?
  - Cost pool / actual vs allocated / time window / currency
Why changed?
  - Resource IDs, Pod UID, owner change, autoscaling, billing adjustment
Evidence:
  - Kubernetes + metrics + cloud billing timestamps
Confidence:
  - High/Medium/Low và missing evidence
Impact:
  - Spend, SLO, capacity, data retention, cross-team allocations
Action:
  - Owner, due date, approval, safe rollback
Verification:
  - Billing reconciliation and service health after change
```

Không báo cáo **“đã tiết kiệm X USD”** trước khi bằng chứng hạ tầng thực được deprovision và hóa đơn/expected commitments cho phép xác nhận.

## 15. Những tình huống cần phân tích và quyết định

### 15.1. Namespace không có owner nhưng đã có Prod Pods

**Bối cảnh:** namespace `ml-prod` có GPUs và PVCs, nhưng labels owner/cost center đều trống.

**Rủi ro:** Compute GPU đắt tiền không có trách nhiệm rõ; khi xảy ra incident không biết ai phê duyệt scale down hoặc xóa disk.

**Hành động:** Dựa trên service catalog, GitOps commit owners, RBAC audit và cloud assets để xác minh. Trước khi gán chi phí, đánh dấu `unknown` và tạo remediation ticket; không tự gán cho platform toàn bộ nếu service thực thuộc team khác.

### 15.2. Deployment đổi tên, Pods vẫn còn

**Bối cảnh:** team đổi tên Deployment trong release, các Pods cũ drain dần.

**Rủi ro:** Dùng tên Deployment làm key có thể tạo hai services giả, hoặc mất cost của Pods cũ.

**Hành động:** Phân bổ theo Pod UID/time và service catalog ID ổn định; mapping cả hai controller versions tới cùng service khi đủ bằng chứng.

### 15.3. HPA scale-out trong 30 phút peak

**Bối cảnh:** Pod count tăng từ 5 lên 20 trong nửa giờ rồi giảm.

**Sai:** `20 Pods × request × 24h` để tính cả ngày.

**Đúng:** Tính từng Pod theo `start_time`/`end_time` và khoảng requests có hiệu lực; đối chiếu Node autoscaler có thực tạo VM mới không. HPA desired replicas có thể lớn hơn Pods Ready do quota/capacity.

### 15.4. Node pool còn nhiều idle nhưng team bị charge toàn bộ

**Bối cảnh:** shared node pool với 60% unallocated resource cost. Finance chia 100% cho hai team theo requests mà không công bố.

**Rủi ro:** Team không phân biệt request inefficiency và platform HA buffer; tranh cãi chargeback.

**Hành động:** Tách idle pool trước; nếu chính sách charge idle cho teams, nêu công thức, version, approval và impacts. Đánh giá node packing/scale-down trước khi gọi idle là waste.

### 15.5. Xóa Deployment nhưng LoadBalancer vẫn tồn tại

**Bối cảnh:** đã xóa app Deployment, `Service type LoadBalancer` vẫn còn trong namespace.

**Rủi ro:** LB/IP/data processing có thể tiếp tục phát sinh phí dù không có endpoints.

**Hành động:** Xác định Service owner, DNS/routes/dependencies, approval và cloud LB ID. Nếu decommission chính thức, cleanup qua đúng controller/IaC và xác minh billing sau đó. Không xóa Service dùng chung với workload khác.

### 15.6. StatefulSet scale về 0 nhưng PVC/PV còn

**Bối cảnh:** StatefulSet ledger ngừng hoạt động, PVC retained theo data policy.

**Rủi ro:** Storage charges tiếp tục; bảng Pod cost không hiển thị.

**Hành động:** Giữ owner charge record cho PVC/PV/cloud disk và retention reason; review expiry/backup sign-off. Không kết luận tài nguyên “rác” chỉ vì Pod count 0.

### 15.7. PV `Retain` và namespace đã xóa

**Bối cảnh:** namespace bị xóa, PV Released còn giữ disk.

**Rủi ro:** Disk mồ côi, thông tin trong volume vẫn tồn tại, khó xác định owner.

**Hành động:** Gắn với PVC/PV UID/cloud disk ID lịch sử, data classification và retention policy; chỉ xóa khi owner/storage security xác nhận. Theo dõi phí cloud tới lúc resource deprovision.

### 15.8. Snapshot do hệ backup khác tạo

**Bối cảnh:** Kubernetes VolumeSnapshot object không còn nhưng cloud backup service lưu snapshot.

**Rủi ro:** Inventory chỉ đọc Kubernetes bỏ sót; chi phí backup tăng.

**Hành động:** Đối soát nguồn backup/cloud inventory/billing riêng, không chỉ dựa CRD VolumeSnapshot. Giữ legal hold/restore constraints.

### 15.9. Một Pod bị OOMKilled, tự restart nhiều lần

**Bối cảnh:** CPU/memory requests giữ nguyên, app restart vì memory limit thấp.

**Rủi ro:** Request-based allocated cost có thể ít đổi nhưng service quality giảm, logs/egress tăng do retry.

**Hành động:** Review app memory, limits, QoS, SLO, restart counts và metrics; không tuyên bố cost efficiency tốt chỉ vì resource requests thấp.

### 15.10. VPA tăng requests nhưng hóa đơn node chưa tăng

**Bối cảnh:** VPA request memory của app tăng từ 256Mi lên 512Mi, Pods vẫn fit node hiện tại.

**Kết quả:** Request-based cost allocation cho app có thể tăng; provider VM bill vẫn cố định.

**Hành động:** Báo cáo đây là **reallocation of reserved capacity**; kiểm tra autoscaler/node pool khi thật sự scale. Không tự khẳng định spend thực tăng do VPA.

### 15.11. Hai team dùng chung Ingress/Gateway

**Bối cảnh:** shared L7 load balancer nhận 90% requests của Orders và 10% Payments.

**Lựa chọn:** Chia shared LB theo request count, bytes, reserved capacity hoặc 50/50; mỗi cách khác nhau. Với network egress, bytes/route có thể phù hợp hơn requests vì payload sizes khác nhau.

**Hành động:** Chọn method đúng driver của phí, công bố/kiểm tra metrics coverage và không đếm cùng LB hai lần.

### 15.12. GPU node không có Pods trong 8 giờ

**Bối cảnh:** node GPU dedicated giữ để chạy training theo lịch nhưng bỏ trống qua đêm.

**Hành động:** Xác định training windows, reservations/commitments, node warmup và deadline. Nếu có thể autoscale-to-zero an toàn thì đánh giá; nếu phải giữ vì SLO hoặc license/HA thì ghi đây là **planned idle** và owner budget rõ.

### 15.13. Tài nguyên hết hạn nhưng annotation không gây cleanup

**Bối cảnh:** namespace preview có `finops.example.invalid/expires-at` ngày hôm qua, Pods vẫn chạy.

**Hành động:** Kiểm tra automation có xử lý annotation đó không; xác minh exceptions, owner, data retention và lịch cảnh báo. Không kết luận Kubernetes “lỗi TTL” khi mới chỉ có metadata.

### 15.14. Hóa đơn giảm nhưng traffic cũng giảm

**Bối cảnh:** node cost giảm $100 trong tuần nhưng traffic requests giảm 80%.

**Cảnh báo:** Không chắc efficiency cải thiện. Kiểm tra unit cost per successful request, SLO, utilization, autoscaler behavior; so với demand normalized baseline.

### 15.15. Cloud credit hết hạn

**Bối cảnh:** Net bill tăng 40%, VM counts/usage ổn định.

**Hành động:** Tách gross vs net cost và credit line items. Đừng yêu cầu app team xóa resources trước khi xác minh billing adjustment.

### 15.16. Metrics Server bị thiếu, cost dashboard gán $0 cho Job

**Bối cảnh:** Job chạy ngắn hơn scrape interval.

**Rủi ro:** Missing usage bị nhầm là zero usage; chi phí bị under-attributed.

**Hành động:** Dùng Pod/Job durations và requests làm proxy có confidence thấp, cải thiện collector cho workload quan trọng, giữ unallocated đúng.

### 15.17. Đổi label cost-center ở cuối kỳ

**Bối cảnh:** cost-center A đổi sang B ngày 28, dashboard lấy label hiện tại cho toàn tháng.

**Hành động:** Temporal join owner history; split cost theo valid-from/valid-to; nếu cần điều chỉnh sổ đã chốt, làm qua phê duyệt, không âm thầm overwrite.

### 15.18. Namespace chứa cả app của hai team

**Bối cảnh:** namespace `shared-apps` có A và B.

**Rủi ro:** Namespace-only allocation dồn hết tiền vào owner namespace, sai team. Đồng thời actor có quyền tạo Pod trong shared namespace có thể sử dụng ServiceAccount có quyền khác nếu thiếu guardrails.

**Hành động:** Workload-level attribution + service catalog; cân nhắc tách namespace theo security/cost boundary; RBAC/admission ServiceAccount-use controls.

### 15.19. Không có Node cost pool thực nhưng estimator vẫn hiện $100

**Bối cảnh:** dashboard định giá VM bằng list price không xét discounts/credits.

**Hành động:** Gắn `estimated_list_cost`, không gọi actual. Chỉ chuyển thành effective cost khi có billing export/contract và method xử lý discounts.

### 15.20. Hạ requests giúp bớt allocatable allocation nhưng không giảm số nodes

**Bối cảnh:** teams right-size CPU requests; idle cost tăng nhưng node count chưa giảm.

**Hành động:** Không gọi ngay là cash savings. Kiểm tra packing, autoscaler scale-down eligibility, node group min capacity và thời gian giảm node; chỉ xác nhận realized savings khi cloud bill thay đổi phù hợp.

### 15.21. ResourceQuota chặn HPA Pods mới

**Bối cảnh:** HPA target 30 replicas, quota hard CPU requests chỉ đủ 20 Pods.

**Hành động:** Xem HPA events, ReplicaSet `FailedCreate`, quota used/hard và node capacity; làm capacity planning/approval thay vì “xóa ResourceQuota”. Cost model chỉ tính thời gian các Pods thật đã tồn tại.

### 15.22. Cloud disk bị xóa ngoài Kubernetes

**Bối cảnh:** chi phí disk giảm nhưng StatefulSet Pods không mount volume.

**Rủi ro:** Incident mất dữ liệu/availability có thể lớn hơn saving.

**Hành động:** Khôi phục từ backup theo runbook, reconcile PV/PVC/cloud inventory, chặn IaC drift và truy vết actor cloud; không xem đây là cleanup thành công.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “`requests.cpu` càng lớn thì cloud chắc tính tiền nhiều hơn.” | Node-billed compute có thể giữ nguyên; attribution theo requests thay đổi, không phải lúc nào actual spend cũng đổi. |
| “`kubectl top` là hóa đơn chi phí Pod.” | Đây là metrics usage gần hiện tại, không phải cloud billing. |
| “CPU limit bằng 1 nghĩa Pod dùng 1 core liên tục.” | Limit chỉ ràng runtime, usage cần đo. |
| “`ResourceQuota` là budget USD theo namespace.” | Quota kiểm soát resource quantities/objects, không tự tính tiền. |
| “`LimitRange` chặn mọi chi phí cloud.” | Nó kiểm soát min/max/default per object, không giới hạn egress/LB/managed services. |
| “Một Pod đã xóa thì cost mọi thứ liên quan bằng 0.” | PVC, PV, LB, snapshots, backup, VM, commitments có thể tiếp tục. |
| “StatefulSet scale 0 luôn xóa PVC.” | Retention policy có thể giữ PVC/disk. |
| “PV `Retain` tự xóa cloud disk khi PVC biến mất.” | Retain được thiết kế giữ backend asset/data. |
| “Xóa finalizer luôn giải quyết orphan.” | Có thể bỏ qua cleanup và để cloud asset tiếp tục tính phí. |
| “Snapshot không có Pod là dữ liệu rác.” | Có thể có retention/DR/legal hold hợp lệ. |
| “Namespace hiện tại có owner B nghĩa cả tháng trước thuộc B.” | Cần ownership history/temporal joins. |
| “Namespace label tự lan xuống Pod labels.” | Không tự mặc định; Pod template phải được cấu hình hoặc mutate riêng. |
| “Tên Pod đủ ổn định làm billing key.” | Pod UID và time intervals an toàn hơn khi recreate/name reuse. |
| “Một Deployment có 4 replicas tính cost từ 4 Pod tên cố định cả tháng.” | Replica counts, replacements và time windows thay đổi liên tục. |
| “Quyền sửa cost-center label không quan trọng.” | Có thể ảnh hưởng chargeback, cần trust/control. |
| “Mọi chi phí phải được gán 100% cho teams.” | Idle/shared/unknown nên được giữ riêng nếu chưa có căn cứ/quy tắc. |
| “Tổng phân bổ khớp hóa đơn nghĩa từng team đúng.” | Còn owner mapping và allocation method/data quality. |
| “Không có CPU metrics nghĩa Pod không dùng CPU.” | Có thể thiếu telemetry/scrape cho Jobs ngắn hạn. |
| “Đơn giá core-hour nội bộ là giá trực tiếp của cloud.” | Có thể chỉ là mô hình phân chia node VM spend. |
| “Node billed $100 cộng CPU allocation $70 = $170.” | Nếu CPU allocation là phần $100 thì không được đếm đôi. |
| “Idle là tài nguyên chắc chắn thừa có thể xóa.” | Có thể là HA headroom/commitment/platform overhead. |
| “Xóa node Kubernetes object ngừng cloud billing.” | Node pool/VM lifecycle phải được xử lý đúng qua provider. |
| “HPA maxReplicas=20 nghĩa luôn có 20 Pods tính phí.” | Phải xét Pods thật/time/scale and scheduling. |
| “VPA recommendation tăng nghĩa usage thực tăng.” | Recommendation không phải actual usage và chưa chắc đã áp. |
| “Một lần `kubectl top` đủ làm chargeback tháng.” | Cần history có độ phủ, timestamps và billing reconciliation. |
| “LoadBalancer trong namespace ingress-controller thuộc chi phí một team.” | Có thể phục vụ nhiều teams, cần shared allocation. |
| “Lưu mọi nhãn Pod vào Prometheus là miễn phí.” | Cardinality/retention tạo chi phí và rủi ro thông tin. |
| “Xóa service và đếm resources bằng 0 là realized savings.” | Cần đối soát asset IDs/cloud bill và các khoản retained. |
| “Billing export hôm nay là dữ liệu đã chốt cuối kỳ.” | Có thể trễ và điều chỉnh credits/usage sau đó. |
| “Showback và chargeback là một.” | Showback hiển thị; chargeback gắn trách nhiệm tài chính và cần governance. |
| “Lấy giá public cloud là đủ cho financial chargeback.” | Actual effective cost phụ thuộc hợp đồng/discounts/credits và finance policy. |
| “`expires-at` tự xóa Kubernetes resources.” | Chỉ metadata, cần automation/controller có safeguard. |
| “Đọc quyền bị RBAC từ chối nghĩa tài nguyên không có.” | Cần phân biệt missing permission và resource absence. |
| “Giảm CPU request chắc giảm bill ngay.” | Node pool phải thật sự giảm billed capacity/time mới có cash savings trong mô hình node-billed. |
| “Cost center unknown nên gán vào platform để sạch báo cáo.” | Ghi unattributed, điều tra và gán có bằng chứng. |

## 17. Checklist đối soát, ownership, lifecycle và phân bổ chi phí

### 17.1. Ownership và metadata

- [ ] Mỗi namespace có owner/team và cost-center được duyệt, hoặc đánh dấu namespace shared.
- [ ] Workload có `app.kubernetes.io/name`, `part-of`, `component` và identity ổn định theo service catalog khi phù hợp.
- [ ] PodTemplate chứa labels cần cho Pod-level attribution; không chỉ Deployment metadata.
- [ ] Các labels/annotations financial governance không chứa credentials/PII.
- [ ] Giá trị owner/cost-center được validate với source đáng tin, không chỉ tin input do mọi actor chỉnh được.
- [ ] RBAC/admission/GitOps giới hạn ai có thể sửa owner labels và namespace ownership.
- [ ] Có phân biệt owner hiện tại với **owner lịch sử theo thời điểm hiệu lực**.
- [ ] Pod UID, namespace UID, node/cloud resource IDs được ghi khi có thể.
- [ ] OwnerReferences được truy từ Pod tới ReplicaSet/Deployment hoặc Job/CronJob đúng.
- [ ] Những khoản thiếu hoặc mâu thuẫn owner được báo riêng, không tự gán bừa.

### 17.2. Tài nguyên và thời gian

- [ ] CPU `m` đã đổi sang cores đúng, `Mi/Gi` đổi sang GiB đúng.
- [ ] Requests, limits, usage, node capacity và allocatable được lưu thành **các trường khác nhau**.
- [ ] Các trường Pod-level resources/init/native sidecars/overhead được tính theo semantics đúng version.
- [ ] Pod resource-time dùng interval thực, không lấy snapshot cuối kỳ nhân nguyên tháng.
- [ ] HPA desired replicas không bị nhầm thành Pods thật đã chạy.
- [ ] VPA recommendation không bị nhầm thành requests đã áp/usage thật.
- [ ] ResourceQuota và LimitRange được ghi rõ như **admission constraints**, không phải tiền USD.
- [ ] Node pool instance types/lifecycle và price rates có thời gian hiệu lực.
- [ ] Metrics coverage/scrape interval đủ với Jobs ngắn hạn hoặc có proxy estimate ghi chú.
- [ ] Missing samples không bị biến thành 0 usage/0 cost.
- [ ] Tất cả time windows dùng UTC hoặc timezone kế toán có chuyển đổi rõ.

### 17.3. Cost pools và reconciliation

- [ ] Cloud billing export có account/project/subscription, resource ID, currency và period.
- [ ] Phân biệt actual billed/effective cost với list-price/estimated cost.
- [ ] Node VM bill không bị cộng lần hai cùng CPU/memory allocation rút từ node bill.
- [ ] PVC/PV/cloud disk cùng asset không bị đếm thành nhiều dòng cost độc lập.
- [ ] Dedicated LB/IP/storage được map đúng owner có bằng chứng.
- [ ] Shared ingress/monitoring/control-plane/network có allocation rule được phê duyệt.
- [ ] Idle/unallocated được tách riêng, không ép 100% vào teams vô căn cứ.
- [ ] Discounts, credits, commitments/refunds và adjustments được xử lý nhất quán.
- [ ] Có biến số `allocation_method_version` và hiệu lực khi thay công thức.
- [ ] Có kiểm tra `allocated + idle + unattributed + adjustments = billed cost pool`.
- [ ] Reconciliation gap, attribution confidence và data freshness được hiển thị.
- [ ] Chỉ gọi realized savings sau khi cloud assets/billing thật đã xác minh.

### 17.4. Vòng đời và cleanup

- [ ] Preview namespace/Job có owner, retention và expiry workflow rõ.
- [ ] Annotation expiry có controller/automation riêng hoặc được ghi là thông tin, **không giả định tự xóa**.
- [ ] Xóa Deployment được kiểm tra với Service/Ingress/Gateway ngoài controller chain.
- [ ] StatefulSet `persistentVolumeClaimRetentionPolicy` và PVC ownership được review trước scale-down/delete.
- [ ] PV `reclaimPolicy`, CSI finalizers và actual cloud disk cleanup được xác minh.
- [ ] VolumeSnapshots, backups, legal hold và RPO/RTO đã được đối soát.
- [ ] Public IP, cloud LB, NAT/private endpoints còn tồn tại được kiểm kê.
- [ ] Node autoscaler/min size, PDB/HA buffer và commitments được đánh giá trước tiết kiệm compute.
- [ ] Không force-remove finalizers hoặc xóa PVC/PV/disks khi owner/data retention chưa rõ.
- [ ] Cloud assets đã deprovision có verification timestamp và billing follow-up.
- [ ] Orphan candidates có ticket/owner/approval/rollback, không auto-delete theo heuristics đơn giản.

### 17.5. Bảo mật và vận hành

- [ ] Các lệnh lab/điều tra dùng namespace và RBAC chỉ đọc khi không cần thay đổi.
- [ ] Không yêu cầu cluster-admin để đọc quota/metrics cho report.
- [ ] Không xuất Secrets, tokens, kubeconfig keys hoặc full Pod env values vào FinOps dashboard.
- [ ] Cost collector chỉ thu metadata cần thiết, tránh high cardinality và lộ customer data.
- [ ] Team chỉ được xem dữ liệu chi phí thuộc phạm vi được phê duyệt.
- [ ] Có owner cho billing export/cost database, retention, encryption và access audit.
- [ ] SLO và availability được kiểm tra cùng đề xuất right-sizing/scale-down.
- [ ] GitOps drift detection có cả phía Kubernetes và external cloud resources.
- [ ] Có runbook cho cost spike, billing mismatch, owner dispute và decommission.
- [ ] Sau cleanup, xác minh application health, data retention và cloud bill adjustment.

## 18. Câu hỏi tự kiểm tra

1. Resource request khác resource usage như thế nào?
2. CPU limit 500m có nghĩa container tiêu thụ 500m liên tục không?
3. Khi cloud tính phí VM/node theo uptime, giảm CPU request có chắc làm cloud bill giảm ngay không?
4. Vì sao `ResourceQuota.requests.cpu` không phải hạn mức USD?
5. `LimitRange` và `ResourceQuota` bổ sung cho nhau thế nào?
6. Những cost pools nào có thể tiếp tục phát sinh sau khi Pod bị xóa?
7. Service kiểu `LoadBalancer` có thể tạo tài nguyên cloud nào?
8. Vì sao phải giữ bảng liên kết Service UID với cloud LB ID?
9. Xóa Deployment có tự xóa mọi PVC và LB của ứng dụng không?
10. `persistentVolumeReclaimPolicy: Retain` có hàm ý gì đối với chi phí?
11. `Delete` reclaim policy có bảo đảm cloud disk biến mất tức thì trong mọi sự cố không?
12. Khi StatefulSet scale xuống 0, PVC có chắc bị xóa không?
13. VolumeSnapshot và backup ngoài Kubernetes có thể có vòng đời khác PVC không?
14. Vì sao không force-remove một finalizer chưa biết owner?
15. Annotation `expires-at` có tự động kích hoạt deletion trong Kubernetes chuẩn không?
16. Kubernetes `ttlSecondsAfterFinished` áp cho loại resource nào?
17. Vì sao CronJob history limits không thay thế storage retention của file export?
18. Một node không có app Pods có thể vẫn phát sinh phí không? Vì sao?
19. Idle node cost có luôn là lãng phí có thể xóa ngay không?
20. Ba nhóm cost pool lớn nên phân loại trước khi phân bổ là gì?
21. Tại sao `Pod UID` hữu ích hơn `pod.name` trong cost history?
22. Vì sao cần owner history/temporal join thay vì chỉ dùng namespace label hiện tại?
23. Nếu Deployment có label team nhưng Pod template không có, Pod có tự nhận label không?
24. Ai nên có quyền thay label cost-center ảnh hưởng chargeback?
25. Namespace một team và namespace shared nhiều teams có thể dùng cùng một owner fallback rule không?
26. Pod request 500m trong 2 giờ tạo bao nhiêu core-hours?
27. Pod request memory 256Mi trong 2 giờ tạo bao nhiêu GiB-hours?
28. Vì sao memory `Gi` và `G` không tương đương?
29. Node cost $1.20/giờ, CPU weight 60%, 8 allocatable cores: rate CPU nội bộ bằng bao nhiêu?
30. Với node đó, memory weight 40%, 32Gi: rate memory nội bộ bằng bao nhiêu?
31. Workload A request 2 cores và 4Gi trong 10 giờ sẽ nhận bao nhiêu node allocation theo hai rates trên?
32. Workload B request 1 core và 8Gi trong 10 giờ nhận bao nhiêu?
33. Nếu node pool cost $12 trong 10 giờ, sau A và B còn bao nhiêu idle/unallocated?
34. Thêm LB Orders $2, PVC Payments $1 và shared monitoring $3 chia 50/50: hai team nhận bao nhiêu?
35. Vì sao không cộng thêm $12 node bill vào $2.40 + $2.10 allocations?
36. Nếu muốn charge idle $7.50 cho hai team theo tỷ trọng allocation, cần công bố điều gì?
37. Request-weighted allocation và usage-weighted allocation khác nhau ở câu hỏi nào?
38. Một metrics sample từ `kubectl top` có đủ để chargeback một tháng không?
39. CPU usage bị thiếu ở Job 10 giây có nghĩa Job tiêu thụ bằng 0 không?
40. `kube-state-metrics` có tự cung cấp hóa đơn cloud sau discounts không?
41. Cloud billing export có tự biết Pod UID và owner Kubernetes không?
42. Tại sao nên dùng `node providerID` hoặc cloud VM ID khi join cost pool?
43. Khi cloud billing export bị trễ, report phải ghi trạng thái gì?
44. `allocated + idle + unattributed + adjustment` phải so với đại lượng nào?
45. Tổng phân bổ khớp invoice có đủ chứng minh từng team owner đúng không?
46. Showback và chargeback khác nhau thế nào?
47. Một team đổi cost center giữa tháng thì chi phí trước ngày đổi thuộc ai?
48. Khi HPA scale từ 5 đến 20 Pods trong 30 phút, vì sao không nhân 20 Pods với cả 24 giờ?
49. Khi VPA tăng CPU request nhưng Node count không đổi, actual cloud compute bill có chắc tăng không?
50. Nếu ResourceQuota chặn Pod mới của HPA, số tiền có thể dựa trên `maxReplicas` không?
51. Vì sao GPU node cần attribution riêng thay vì chỉ coi GPU request như CPU cores?
52. Một cloud disk không còn PVC trong cluster có chắc là orphan được phép xóa không?
53. Một Service không còn endpoints nhưng có LB ngoài cloud có chắc phải xóa ngay không?
54. Khi network egress tăng nhưng CPU requests không đổi, cần xem nguồn nào?
55. Credit cloud hết hạn làm net bill tăng, điều đó có chứng minh workloads dùng nhiều hơn không?
56. Vì sao phải tính chi phí observability pipeline trong shared platform cost?
57. Những điều kiện nào cần xác minh trước khi kết luận realized savings sau cleanup?
58. Vì sao ưu tiên owner mapping có audit thay vì tự lấy label do Pod gửi?
59. Hai lý do không nên xóa namespace hết hạn theo annotation một cách tự động là gì?
60. Một runbook decommission tối thiểu phải kiểm tra những nhóm tài nguyên và phê duyệt nào?

### 18.1. Gợi ý trả lời

1. Request là tài nguyên được khai báo/đặt chỗ cho scheduling; usage là tiêu thụ được đo trong runtime.
2. Không; 500m là giới hạn CPU, usage thực phụ thuộc tải.
3. Không; node vẫn có thể được tính phí cho uptime, chỉ giảm bill khi billed capacity/time hoặc dịch vụ tính theo usage thực thay đổi.
4. ResourceQuota giới hạn quantities/objects trong namespace, không đo giá tiền cloud.
5. LimitRange per-object defaults/min/max; ResourceQuota tổng resource/objects.
6. PVC/PV/disk, snapshots/backup, LB/IP, egress, node, commitments và dịch vụ liên quan.
7. External load balancer/forwarding resources/IP/network processing theo provider.
8. Để ghép đúng resource Kubernetes với dòng chi phí và cleanup backend.
9. Không; mỗi loại có lifecycle, ownerReferences và external cleanup riêng.
10. Dữ liệu/backend thường được giữ, phí storage có thể tiếp tục.
11. Không; controller/CSI/IAM/network/finalizers có thể lỗi hoặc delay.
12. Không; retention policy có thể giữ PVC.
13. Có, backup/snapshot backend và policies độc lập.
14. Có thể bỏ qua cleanup, khiến external asset orphan và mất dấu owner.
15. Không; cần automation/controller riêng.
16. `Job` sau khi hoàn thành theo TTL controller.
17. Job object retention không quản lý file/object storage được Job tạo.
18. Có; cloud có thể tính phí VM/GPU và commitments khi vẫn provisioned.
19. Không; có thể là HA buffer/DR/SLO/reservation.
20. Direct, shared và idle/unallocated.
21. UID phân biệt vòng đời object khi recreate hoặc tên được tái sử dụng.
22. Owner có thể thay giữa kỳ; latest-label join gây hồi tố sai.
23. Không tự động; PodTemplate labels cần được khai hoặc mutate có chủ đích.
24. Owner/platform/finance thông qua RBAC/admission/GitOps và approval workflow.
25. Không luôn; namespace shared cần workload-level attribution.
26. `0,5 core × 2h = 1 core-hour`.
27. `0,25Gi × 2h = 0,5 GiB-hour`.
28. Gi là binary unit, G là decimal unit.
29. `$1.20 × 0.60 / 8 = $0.09/core-hour`.
30. `$1.20 × 0.40 / 32 = $0.015/GiB-hour`.
31. `2×10×0.09 + 4×10×0.015 = $2.40`.
32. `1×10×0.09 + 8×10×0.015 = $2.10`.
33. `$12.00-$2.40-$2.10=$7.50`.
34. Orders `$5.90`, Payments `$4.60`; idle `$7.50`; total `$18`.
35. Vì allocations là **thành phần** của node bill $12, không phải khoản cộng thêm.
36. Idle allocation rule, method version, recipients, effective date và approval.
37. Ai đặt chỗ capacity so với ai đã tiêu thụ tài nguyên đo được.
38. Không; chỉ là metric gần thời điểm đọc, cần historical coverage.
39. Không; missing metrics cần proxy/estimate có confidence.
40. Không; kube-state-metrics tập trung object state, không có invoice thật.
41. Không mặc định; cần Kubernetes/cloud ID mapping.
42. Stable identity giúp tránh nhầm instance/node recreate, rename.
43. Estimated/preliminary/finalized, data freshness và source.
44. Actual/effective billed cost pool đã chọn theo cùng kỳ và currency.
45. Không; vẫn có thể gán sai owners hoặc double-count nội bộ nếu tổng bị bù trừ.
46. Showback minh bạch hóa; chargeback ảnh hưởng ngân sách/thu phí nội bộ có kiểm toán.
47. Theo owner history valid-from/valid-to, trước chuyển quyền thuộc owner cũ nếu được chứng minh.
48. Phải dùng Pod lifetimes/time intervals thực, không nhân peak count cả ngày.
49. Không chắc; có thể chỉ thay cost attribution/capacity reserved trong node pool hiện tại.
50. Không; tính Pods thực theo thời gian và cloud cost pools.
51. Device sharing/MIG, node GPU pricing, utilization và idle khác CPU.
52. Không; có thể được giữ theo retention, DR, backup hoặc do controller lỗi.
53. Không chắc; phải xem DNS/traffic/owner/shared dependencies/maintenance.
54. Cloud network billing, flow logs, LB/NAT và application traffic.
55. Không; gross usage có thể giữ nguyên nhưng credits thay.
56. Observability sử dụng compute/storage/ingest và có cost thực.
57. Deprovision thực, billing adjustment, commitments, traffic/SLO và thời gian tương ứng.
58. Label tự khai có thể bị đổi để chuyển tiền, owner phải có provenance.
59. Có thể có production data/retention hoặc TTL chưa được owner gia hạn/approve; cần safeguards.
60. Business sign-off, traffic/DNS, workload controllers, Services/LBs/IP, PVC/PV/backup, IAM, node, audit và billing follow-up.

## Tổng kết

**Đối soát chi phí Kubernetes không chỉ là cộng CPU/memory requests.** Một báo cáo có thể tái lập phải nối **danh tính owner và lịch sử sở hữu**, **Pod/resource UID theo thời gian**, **requests/usage/allocatable metrics**, **cloud asset IDs** và **billing exports**. Requests giúp đánh giá capacity được đặt chỗ; usage giúp tối ưu; ResourceQuota/LimitRange đặt guardrails; chỉ **cloud billing/contract** mới giải thích số tiền thực sự bị tính theo cost pool.

Khi phân bổ, hãy tách **direct costs**, **shared overhead**, **idle/unallocated** và **những khoản chưa rõ owner**, chọn phương pháp đã được phê duyệt, lưu version/độ tin cậy và kiểm tra **tổng phân bổ cộng residual bằng đúng cost pool**. Ví dụ 10 giờ trong bài minh họa node + LB + PVC + monitoring có tổng **$18.00**, được gán **$5.90 cho Orders**, **$4.60 cho Payments** và **$7.50 idle/unallocated**; các con số này là **bài tập giả định**, không phải cloud pricing.

Chi phí có thể tiếp tục sau khi ứng dụng tắt vì **PVC/PV `Retain`, snapshots, LoadBalancers, IPs, node capacity và financial commitments** có vòng đời độc lập. Vì vậy hãy quản lý rõ **owner, lifecycle, retention, expiry, finalizers, cloud inventory và cleanup approvals**; không xóa tài nguyên chỉ vì không thấy Pod sử dụng ở thời điểm hiện tại. Trong vận hành an toàn, một thay đổi được coi là tiết kiệm thành công khi **workload vẫn đáp ứng SLO, dữ liệu vẫn được bảo vệ và khoản giảm phí được xác minh bằng đối soát hóa đơn/capacity thực**, không chỉ bằng một dự báo từ requests.






