# Đặt giới hạn cho môi trường preview, sandbox và workload ngoài kiểm soát trong Kubernetes

## Mục tiêu học tập

Môi trường **preview** theo pull request, **sandbox** cho thực hành và các workload chưa được xác minh thường có vòng đời ngắn nhưng độ biến động cao. Một nhóm có thể tạo hàng chục Pod khi chạy load test; một Job retry liên tục; một PVC không được xóa; hoặc một Service kiểu LoadBalancer tạo chi phí ngoài dự tính. Nếu chỉ tạo Namespace rồi coi là đã cách ly, các môi trường tạm vẫn có thể cạnh tranh CPU, memory, storage, IP và ngân sách với ứng dụng quan trọng.

Bài thuộc chương **Cách ly và hạn mức** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Kiến thức được đặt trong bối cảnh điều phối Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling, theo nguyên tắc **trạng thái mong muốn, quan sát được và vận hành an toàn**.

Trọng tâm là **thiết kế giới hạn có nhiều lớp**: quota tổng ở namespace, giới hạn/default cho từng container, bảo mật và kết nối, quyền tạo/xóa tài nguyên, trần chi phí hạ tầng và quy trình dọn môi trường có owner. Một quota đơn lẻ không thể thực hiện hết các mục tiêu này.

Sau khi học, bạn có thể:

1. Phân biệt **Namespace, ResourceQuota, LimitRange, requests/limits, PriorityClass, NetworkPolicy, RBAC và Pod Security Admission** về khả năng cách ly thực tế.
2. Thiết kế ngân sách CPU, memory, ephemeral storage, PVC và **số lượng API objects** cho preview/sandbox, bao gồm số Pod tối đa, Services, Jobs và PVCs.
3. Hiểu cách ResourceQuota tính `used`/`hard`, tại sao request bị từ chối và vì sao quota không đồng nghĩa bảo đảm Pod sẽ schedule được.
4. Áp `LimitRange` để đặt `defaultRequest`, `default`, `min`/`max` theo container và PVC, tránh container không có ngân sách rõ ràng.
5. Thiết lập giới hạn mạng, đặc quyền và danh tính; nhận biết các đường lách như `hostNetwork`, ClusterRoleBinding, NodePort/LoadBalancer hoặc tài nguyên cluster-scoped.
6. Kiểm soát HPA, Job/CronJob, PVC, namespace TTL, cleanup và rủi ro **workload ngoài kiểm soát**.
7. Thực hành an toàn với namespace riêng, quota nhỏ, một Deployment 2 replica, negative test bằng server-side dry-run và một phép thử tăng replica **bị quota chặn đúng kỳ vọng**.
8. Lập runbook phân biệt `exceeded quota`, `LimitRange`, `Forbidden` do RBAC/PSA, `FailedScheduling`, `OOMKilled`, CPU throttling và lỗi network policy.

## 1. Cách ly là nhiều ranh giới, không phải chỉ một Namespace

### 1.1. Ba môi trường tạm có rủi ro khác nhau

| Môi trường | Mục đích | Rủi ro điển hình | Mức kiểm soát ưu tiên |
|---|---|---|---|
| **Preview** | Triển khai một phiên bản ứng dụng theo PR/branch để review | Sinh nhiều namespace/release, quên xóa, tạo LB/PVC, image chưa ổn định | Quota per preview, thời hạn, chủ PR, chỉ routing nội bộ, cleanup cả cloud resources. |
| **Sandbox** | Thử YAML, viết Job, luyện Kubernetes hoặc test integration | Tự thay securityContext, loop tạo resource, tạo Pod không limits, cố truy cập node | RBAC tối thiểu, PSA Restricted/Baseline, ResourceQuota/LimitRange, NetworkPolicy, expiry. |
| **Workload ngoài kiểm soát** | Job lỗi, controller tạo replica không ngừng, code không tin cậy, autoscaler cấu hình sai | Saturation node, tốn storage/egress, ảnh hưởng hàng xóm, API request flood | Budget cứng, concurrency caps, watchdog/alerts, admission policies, tách node hoặc cluster theo rủi ro. |

**Không mặc định preview là đáng tin chỉ vì code đến từ pull request của nội bộ.** Fork/unreviewed code có thể chạy trong container và cố đọc Secrets, ServiceAccount token hoặc endpoints nội bộ. Với code thật sự không tin cậy, namespace là **ranh giới quản trị API**, không phải biên an ninh cứng tương đương máy ảo/cluster độc lập.

### 1.2. Những ranh giới tách biệt

~~~mermaid
flowchart LR
    User["Người dùng / CI preview"]
    RBAC["RBAC / ServiceAccount<br/>ai được làm gì"]
    NS["Namespace<br/>nhóm tài nguyên"]
    RQ["ResourceQuota<br/>tổng ngân sách"]
    LR["LimitRange<br/>giới hạn container/PVC"]
    PSA["Pod Security Admission<br/>hạn chế đặc quyền"]
    NP["NetworkPolicy<br/>luồng Pod network"]
    Node["Scheduler + kubelet<br/>node resource thực"]
    Cloud["Node pool / cloud quota<br/>ngân sách hạ tầng"]
    User --> RBAC --> NS
    NS --> RQ --> LR --> PSA --> Node
    NS --> NP
    Node --> Cloud
~~~

Sơ đồ trên diễn tả **các lớp kiểm soát bổ sung cho nhau**, không phải thứ tự admission chính xác. Cụ thể:

- **Namespace:** phạm vi đặt tên và tài nguyên namespaced; không tự chặn lưu lượng mạng hoặc giới hạn CPU.
- **ResourceQuota:** giới hạn **tổng** tài nguyên đã được yêu cầu hoặc số object trong một Namespace. Quota enforcement xảy ra khi các request API phù hợp được nhận.
- **LimitRange:** kiểm tra `min`, `max` và một số defaults tại thời điểm tạo Pod/PVC; không là ngân sách tổng toàn namespace.
- **CPU/memory requests:** scheduler dùng để quyết định Pod có đủ tài nguyên khai báo để đặt trên node không; HPA CPU utilization thường lấy requests làm mẫu số.
- **CPU/memory limits:** kubelet/container runtime thi hành ở cấp container: CPU có thể bị throttling, memory quá giới hạn có thể OOMKilled.
- **NetworkPolicy:** kiểm soát Pod ingress/egress theo CNI support; không tự sinh chính sách deny nếu chưa có rule chọn Pod.
- **RBAC/PSA:** chặn thao tác API vượt quyền hoặc Pod spec có đặc quyền không phù hợp.
- **Node pool/cloud limits:** giới hạn số node/VM, storage hoặc tài khoản cloud; ResourceQuota namespace không tự đặt giới hạn tiền tệ.

### 1.3. “Không làm hỏng hàng xóm” là một mục tiêu nhiều chiều

| Tài nguyên cần bảo vệ | Kiểm soát chính | Điều chưa được bảo đảm |
|---|---|---|
| CPU/memory khai báo | ResourceQuota `requests.*` và `limits.*`, LimitRange | Node thực có đủ sức chứa hay không; độ trễ CPU khi throttle. |
| Container memory thực | `resources.limits.memory`, cgroup/kubelet | Không tránh được mọi kiểu eviction/OOM; nhiều Pod nhỏ vẫn có thể gây I/O pressure. |
| Ephemeral disk | Requests/limits ephemeral storage, quotas, kubelet eviction | Cơ chế theo dõi local storage phụ thuộc node/filesystem; không phải giới hạn egress/log backend. |
| Persistent storage | PVC count và `requests.storage` quota; StorageClass/policy | Giá lưu trữ, IOPS, snapshot/backup và dữ liệu còn tồn tại sau cleanup. |
| Số Kubernetes objects | Object count quota và admission policy | Mọi CRD/subresource hoặc nguồn tạo cloud resources ngoài cluster. |
| Mạng | NetworkPolicy, Service exposure policy, egress gateway | CNI không hỗ trợ hoặc traffic ngoài phạm vi policy; chi phí truyền dữ liệu. |
| Privilege/API access | RBAC, PSA, ServiceAccount/token controls | Zero-day runtime, image supply-chain hoặc rò rỉ credential ngoài Pod. |
| Tổng chi phí | Namespace quota + node limits + cloud budgets + TTL | Hóa đơn chính xác không phải hàm trực tiếp của số Pods. |

**Tiêu chí nghiệm thu:** giới hạn được áp ở lớp thích hợp, workload đúng nhu cầu vẫn chạy, workload vượt ngân sách bị chặn có thông báo rõ, và hệ thống vẫn có cơ chế dọn tài nguyên/hạ tầng sau khi preview hết hạn.

## 2. ResourceQuota: ngân sách cộng dồn của Namespace

### 2.1. `hard` và `used` là gì?

`ResourceQuota` là resource **namespaced**. Trường `spec.hard` mô tả ngưỡng tổng tài nguyên được phép; `status.hard`/`status.used` phản ánh thông tin do quota controller quản lý.

~~~text
Namespace preview-a
  ResourceQuota:
    requests.cpu <= 600m
    requests.memory <= 768Mi
    pods <= 3

  Pod 1: requests.cpu=100m, requests.memory=64Mi
  Pod 2: requests.cpu=100m, requests.memory=64Mi

  used (minh họa):
    requests.cpu=200m
    requests.memory=128Mi
    pods=2
~~~

Nếu cố tạo Pod thứ ba với `requests.cpu: 500m`, tổng request CPU thành 700m và vượt quota 600m, nên request Pod creation có thể **bị admission từ chối** dù Pod count còn chỗ. Quota là **nhiều giới hạn đồng thời**, không phải chỉ một điều kiện OR.

### 2.2. ResourceQuota quản lý những gì?

| Resource quota | Ý nghĩa | Chú ý |
|---|---|---|
| `requests.cpu` | Tổng CPU requests được khai báo cho những Pods tính vào compute quota | Không bằng CPU usage thực tế. |
| `limits.cpu` | Tổng CPU limits được khai báo | Không trực tiếp bảo đảm một Pod có thể chạy tốt nếu limit quá thấp. |
| `requests.memory` | Tổng memory requests | Tham gia scheduling và quota accounting. |
| `limits.memory` | Tổng memory limits | Per-container memory limit vẫn có thể gây OOM. |
| `requests.ephemeral-storage` | Tổng yêu cầu ephemeral storage của những Pods tính quota | Cần khai báo theo container tương ứng. |
| `limits.ephemeral-storage` | Tổng giới hạn ephemeral storage được khai báo | Kubelet eviction có thể xảy ra khi dùng local storage vượt giới hạn. |
| `pods` | Số Pod **chưa terminal** thường được tính, như Pending/Running | Phân biệt với `count/pods` đếm object Pod. |
| `services` | Số Service objects | Không phải tổng requests/s hay network bytes. |
| `services.loadbalancers` | Số Service type LoadBalancer | Dùng 0 để chặn tạo loại Service này trong namespace; không bảo đảm chặn mọi cách tạo LB/cloud resource. |
| `services.nodeports` | Số Service type NodePort | Hữu ích với sandbox, nhưng cần chặn các đường exposure khác. |
| `configmaps`, `secrets` | Số objects theo resource | Không giới hạn dung lượng từng key hoặc quyền đọc nội dung. |
| `persistentvolumeclaims` | Số PVC | Không bằng total storage capacity nếu không kèm `requests.storage`. |
| `requests.storage` | Tổng storage requests của PVC | Không chặn mọi dạng snapshot, volume lifecycle hoặc cloud bill. |
| `count/deployments.apps` | Số Deployment objects | Các loại count/ theo API resource hỗ trợ version/cluster. |
| `count/jobs.batch` | Số Job objects | Job hoàn thành vẫn tồn tại cho tới khi bị xóa/TTL, có thể tiếp tục tính object count. |

Quota có thể áp trên nhiều nhóm tài nguyên khác như ephemeral storage, priority class scopes, storage class scopes và một số object count cho CRDs, tùy Kubernetes version và controllers. **Không chép một danh sách từ Internet rồi mặc định mọi quota key được hỗ trợ**; hãy server dry-run trên cluster đích và xem Events/status.

### 2.3. Một mẫu quota cho preview nhỏ

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: preview-budget
  namespace: preview-quota-lab
spec:
  hard:
    pods: "3"
    requests.cpu: "600m"
    requests.memory: "768Mi"
    limits.cpu: "1500m"
    limits.memory: "1536Mi"
    requests.ephemeral-storage: "768Mi"
    limits.ephemeral-storage: "1536Mi"
    services: "2"
    services.loadbalancers: "0"
    services.nodeports: "0"
    configmaps: "10"
    secrets: "10"
    persistentvolumeclaims: "1"
    requests.storage: "1Gi"
    count/deployments.apps: "2"
    count/jobs.batch: "2"
~~~

Đây là quota **dành cho namespace lab**, không phải sizing chuẩn cho mọi ứng dụng. Các giới hạn được chọn để thấy sự kiện vượt quota với số Pod rất ít:

- Đặt `pods: "3"` cho phép quan sát khi Deployment cố scale từ 2 lên 4.
- `requests.cpu` và `limits.cpu` giúp cả **tổng yêu cầu** lẫn **tổng giới hạn container** nằm trong budget.
- `services.loadbalancers: "0"` và `services.nodeports: "0"` hạn chế hai loại Service công khai thường phát sinh chi phí/exposure.
- `count/jobs.batch` chặn tích lũy Job objects; TTL/CronJob cleanup vẫn cần thiết.
- `requests.storage` và `persistentvolumeclaims` tránh PVC bị tạo không kiểm soát, nhưng **không có PVC nào** được dùng trong lab.

**Không áp manifest này vào namespace có workloads khác.** Quota có thể làm controller của họ không tạo được Pod sau rollout, scale-out hoặc node failure.

### 2.4. Quota áp dụng ở thời điểm tạo/cập nhật resource

ResourceQuota không liên tục giảm số replicas hoặc terminate Pod đã chạy khi bạn đặt `hard` thấp hơn `used`. Những requests tạo/thay đổi sau đó có thể bị chặn cho tới khi usage hạ xuống dưới ngưỡng. Nên luôn thu thập baseline `used`/`hard` và thực hiện rollout theo owner.

Khi một Deployment `spec.replicas=5` được API chấp nhận, **ReplicaSet** có thể không tạo nổi 5 Pods vì quota. Kết quả:

~~~text
Deployment desired replicas: 5
ResourceQuota hard pods: 3
Pods Running/Pending: tối đa 3 tính quota
ReplicaSet Events: FailedCreate / exceeded quota
Deployment availableReplicas: có thể nhỏ hơn desired
~~~

Đây là biểu hiện **đúng của guardrail**, nhưng cũng là tín hiệu cần xử lý về reliability; không gọi quota hoạt động tốt là “ứng dụng đã scale được”.

### 2.5. Một Namespace có thể có nhiều ResourceQuota

Các quotas cùng tồn tại trong một namespace được kiểm tra khi request liên quan; **mỗi quota matching** phải cho phép request. Một quota khác với trần thấp hơn có thể làm Pod creation bị chặn dù `preview-budget` còn dư.

Vì vậy runbook phải kiểm tra **toàn bộ quotas**:

~~~bash
kubectl -n TEN_NAMESPACE get resourcequota
kubectl -n TEN_NAMESPACE describe resourcequota
kubectl -n TEN_NAMESPACE get resourcequota -o yaml
~~~

Không chỉ đọc `ResourceQuota` mà Helm chart của bạn tạo. Quota có thể được platform/GitOps tự bổ sung bằng policy template hoặc namespace provisioning controller.

### 2.6. Quota khác capacity thực của node

Ví dụ quota cho phép `requests.cpu=600m`, nhưng node pool tạm đang hết allocatable CPU:

- API server có thể nhận Pod request vì **quota còn chỗ**.
- Scheduler đặt Pod ở `Pending` với Event `Insufficient cpu`.
- Node autoscaler có thể tạo thêm node **nếu có cài, còn quota cloud và cấu hình node group cho phép**.

Ngược lại, node pool còn rất nhiều CPU nhưng `requests.cpu` quota đã hết: admission có thể từ chối Pod **trước khi scheduler có cơ hội chọn node**. Không xử lý sự cố quota bằng cách tăng số node, và không xử lý scheduling bằng cách nới quota khi hard chưa chạm.

## 3. LimitRange: đặt default và giới hạn cho từng container/PVC

### 3.1. ResourceQuota cộng dồn, LimitRange kiểm soát đơn vị

Nếu chỉ có ResourceQuota `limits.cpu=1500m`, một container với CPU limit 1000m có thể tiêu thụ phần lớn ngân sách limit của cả namespace. Ngược lại, nếu có LimitRange max 500m/container nhưng không có ResourceQuota, người dùng có thể tạo **nhiều** container 500m, tổng cộng rất lớn.

**Hai loại tài nguyên cần đi cùng nhau:**

~~~text
ResourceQuota:
  Tổng số Pod, tổng CPU/memory requests/limits,
  storage requests, số object

LimitRange:
  Mỗi Container/Pod/PVC được phép tối thiểu/tối đa bao nhiêu?
  Nếu chưa khai báo resource, default nào được áp?
~~~

### 3.2. LimitRange mẫu cho namespace lab

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: preview-container-policy
  namespace: preview-quota-lab
spec:
  limits:
    - type: Container
      min:
        cpu: 25m
        memory: 32Mi
      max:
        cpu: 500m
        memory: 512Mi
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      default:
        cpu: 250m
        memory: 128Mi
    - type: PersistentVolumeClaim
      min:
        storage: 128Mi
      max:
        storage: 1Gi
~~~

Giải thích:

- `min` và `max` áp vào trường tương ứng theo `type` để từ chối container/PVC yêu cầu nhỏ/lớn hơn mức cho phép.
- `defaultRequest` dùng khi container không khai báo request CPU/memory; `default` dùng khi không khai báo limit CPU/memory trong trường hợp admission phù hợp.
- Đây là **mặc định ở admission**, không tự thay request/limit trên Pod đã có từ trước.
- `PersistentVolumeClaim` min/max giới hạn **size PVC được yêu cầu**, không quản lý dữ liệu thực đã viết trong filesystem.
- Không nên dựa vào defaults để che việc image hoặc sidecar không có resource profile; workload production cần khai báo requests/limits rõ ràng.

Nếu một container không có resource fields, một vài trường có thể được default theo LimitRange hoặc theo semantics API khi limits đã tồn tại. Hãy xem **Pod object sau admission** bằng `kubectl get pod -o yaml`; đừng suy mọi field từ manifest nguồn.

### 3.3. Vì sao defaults có thể gây lỗi không ngờ?

Một LimitRange có `default cpu=250m`, `defaultRequest cpu=100m`, còn ResourceQuota chỉ có chỗ cho 200m limits.cpu. Khi tạo Pod mới chưa khai báo CPU fields, admission có thể gắn limit 250m → vượt quota và **từ chối**.

Với sidecars hoặc init containers, tổng resource budget cần tính đúng semantics Kubernetes:

- Với regular app containers, requests thường **cộng các containers** có thể chạy đồng thời.
- Với init containers kiểu chạy đến hoàn tất, effective request có thể lấy **max giữa tổng app requests và request init container lớn nhất** (có các sắc thái với restartable init/sidecar và Pod overhead theo version).
- Pod overhead nếu RuntimeClass hỗ trợ có thể thêm vào resource accounting.
- Quota compute và scheduler dùng **resource Pod hiệu lực**, không đơn giản đếm số Pod nhân limit của container đầu tiên.

**Không** cấp một LimitRange default quá cao cho mọi container rồi kỳ vọng namespace quota còn nhiều chỗ.

### 3.4. QoS và behavior khi vượt giới hạn

| Trạng thái | Ý nghĩa | Đừng nhầm với |
|---|---|---|
| `Guaranteed` | Mỗi container có CPU và memory request=limit (theo semantics QoS) | Không bảo đảm latency hoặc chống node failure. |
| `Burstable` | Có requests/limits nhưng không thỏa Guaranteed | Không phải được phép vượt namespace quota. |
| `BestEffort` | Không có CPU/memory requests/limits | Không tự tốt cho sandbox; dễ bị eviction khi node pressure. |
| CPU limit | Runtime có thể throttle container khi chạm limit | Không phải API admission denial. |
| Memory limit | Container có thể OOMKilled khi vượt | Không phải ResourceQuota “tự kill vì usage”. |
| Ephemeral storage limit | Kubelet có thể evict Pod khi usage vượt giới hạn | Không phải PVC quota, và không bảo đảm xóa external logs. |

ResourceQuota tính **khai báo**; kubelet/runtime xử lý **usage thực**. Khi CPU limit quá thấp, thêm Pod hoặc tăng limit trong quota có thể cần thay ngân sách, nhưng phải đo throughput/latency và node capacity trước.

## 4. Cấu hình hạn mức theo loại môi trường

### 4.1. Thiết kế budget dựa trên nhu cầu, không copy một giá trị

| Profile | Pods | Requests CPU/memory | Persistent storage | Nguy cơ chính |
|---|---|---|---|---|
| **Preview PR** | Nhỏ, theo một release | Đủ cho smoke test, không cho stress test | Ưu tiên ephemeral; PVC chỉ khi cần | Namespace/Service/Ingress tồn tại quá lâu sau khi merge. |
| **Sandbox học tập** | Ít và capped | Requests thấp, max/container cứng | Storage hạn chế, không dùng cloud premium mặc định | Người dùng vô tình tạo resource lặp hoặc chạy root/host. |
| **Integration test** | Tùy test suite | Phải đủ chạy test chính xác | Có thể cần PVC test, snapshots có cleanup | Test false negative nếu quota thấp hơn profile thật. |
| **Batch không tin cậy** | Giới hạn parallelism/concurrency | Capped per Job/Pod và timeout | Scratch + output quota | Retry/batch data growth, CPU runaway và network abuse. |
| **Performance test được duyệt** | Có kế hoạch tải và quota riêng | Có headroom nhưng có budget tối đa | Dữ liệu giả và có lifecycle | Có thể gây noisy neighbor dù requests phù hợp. |

Một preview quá nhỏ khiến container thường xuyên bị CPU throttling có thể làm **review sai hành vi ứng dụng**. Vì thế budget không chỉ “rẻ nhất”: phải đủ phục vụ mục tiêu test đã được thống nhất.

### 4.2. Tính tổng dự kiến trước khi chọn quota

Giả sử preview có 2 Pods app, mỗi Pod:

~~~text
requests: CPU 100m, memory 64Mi
limits:   CPU 250m, memory 128Mi
~~~

Khi chạy đủ hai Pod:

\[
\text{CPU requests} = 2 \times 100m = 200m
\]

\[
\text{Memory requests} = 2 \times 64Mi = 128Mi
\]

Trong quota ví dụ `600m requests.cpu`, còn 400m requests.cpu cho số Pod khác; nhưng `pods: 3` cho phép tối đa thêm **một Pod non-terminal** nếu không có Pod khác. Khi Deployment scale lên 4, quota Pod count có thể là rào chắn trước CPU/memory.

**Lưu ý rollout:** Deployment có `maxSurge` có thể tạo Pod mới trong khi Pod cũ còn tồn tại, nên muốn rollout 2 replicas không gián đoạn có thể cần sức chứa **hơn 2 Pods**. Trần quota quá chặt có thể làm `RollingUpdate` kẹt, nhất là khi `maxUnavailable=0`. Đây là một trade-off quan trọng giữa chi phí và khả năng cập nhật an toàn.

### 4.3. Budget phải có hai chiều: request và limit

- **Requests quota** giới hạn lượng capacity mà scheduler phải tính như đã dành cho namespace.
- **Limits quota** giới hạn tổng giới hạn danh nghĩa của containers; nhưng CPU usage tổng còn phụ thuộc cách các Pods hoạt động và node resources.
- Giới hạn **Pod count** ngăn hàng trăm Pod rất nhỏ ăn mòn control-plane/scheduling overhead.
- Giới hạn **object count** chặn tạo quá nhiều ConfigMaps, Secrets, Jobs, PVCs, Services.
- **Cloud budget/TTL** bảo vệ những chi phí không đi qua quota hoặc không giảm cùng số Pod.

Đừng chỉ dùng `requests.cpu` rồi để `limits.cpu` tùy ý; một Pod có request nhỏ nhưng CPU limit cao có thể gây tranh tài nguyên trên node vào thời điểm burst.

## 5. Cách ly mạng và truy cập tài nguyên

### 5.1. Namespace không tự cách ly network

Trong nhiều cluster, Pod ở namespace A có thể gọi Pod/Service ở namespace B qua địa chỉ IP/DNS nếu không có chính sách mạng ngăn chặn. Namespace tổ chức tài nguyên API, **không phải một firewall**.

Đối với preview/sandbox:

- Mặc định **không cho ingress từ workloads khác** nếu không có yêu cầu.
- Mặc định **không cho egress tùy ý** tới Internet, metadata endpoints hoặc database production.
- Chỉ mở DNS, API/service endpoints và upstreams cần thiết theo mục tiêu thử nghiệm.
- Không expose public Service/Ingress/Gateway mặc định; nếu cần review URL, dùng ingress controller/route có xác thực và TTL phù hợp.
- Không để sandbox dùng Secrets, credentials hoặc cloud IAM của production.

### 5.2. NetworkPolicy default-deny

Manifest ví dụ, **chỉ áp vào namespace lab cô lập nếu CNI có hỗ trợ NetworkPolicy**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress-egress
  namespace: preview-quota-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Ý nghĩa:

1. `podSelector: {}` chọn **mọi Pod trong namespace**.
2. Không khai báo `ingress`/`egress` rules nhưng có `policyTypes` tương ứng → policy chọn Pod và không cho các connections ingress/egress thông thường theo semantics NetworkPolicy.
3. Nếu cần app gọi DNS, database test hoặc service nội bộ, phải tạo **allow policies** cụ thể.
4. Các NetworkPolicies áp vào cùng Pod được kết hợp theo **union của các allow rules**; một default-deny không thể phủ định một allow quá rộng do người khác tạo.

**Giới hạn:** policy chỉ có tác dụng khi CNI/network policy engine thực sự thi hành. Lưu một NetworkPolicy object **không chứng minh** gói tin bị chặn. Những tương tác với node, host networking, plugin khác hoặc đường traffic đặc thù cần kiểm tra riêng theo CNI.

### 5.3. Cho phép DNS phải kiểm chứng nhãn thực

Nếu Pod cần resolve DNS, có thể cần một egress allow hướng tới CoreDNS/kube-dns trên TCP/UDP 53, nhưng labels của DNS Pods **không đồng nhất giữa mọi cluster**. Ví dụ khái niệm:

~~~yaml
# Trích đoạn egress; chỉ sử dụng nếu nhãn DNS thực khớp.
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
        podSelector:
          matchLabels:
            k8s-app: kube-dns
    ports:
      - protocol: UDP
        port: 53
      - protocol: TCP
        port: 53
~~~

Đây **không phải NetworkPolicy đầy đủ** và nhãn `k8s-app: kube-dns` chỉ mang tính ví dụ; nhiều cluster sử dụng nhãn khác, DNS chạy trên node hoặc có dataplane đặc thù. Không mở egress 0.0.0.0/0 chỉ vì DNS bị chặn; phải xác nhận endpoints và policy engine đúng.

### 5.4. Chặn exposure công khai có nhiều tầng

ResourceQuota mẫu đặt:

~~~yaml
hard:
  services.loadbalancers: "0"
  services.nodeports: "0"
~~~

Điều này giúp chặn Service loại LoadBalancer/NodePort **được tạo trong namespace** khi quota enforcement áp dụng. Nhưng vẫn cần:

- RBAC để chỉ controller/CI được duyệt có thể tạo Ingress/Gateway/HTTPRoute.
- Admission policy kiểm tra hostnames, annotations, loadBalancerClass hoặc cách expose khác theo hạ tầng.
- DNS và certificate automation chỉ cấp tên có quyền sở hữu/TTL.
- NetworkPolicy để giới hạn Pod endpoints thực.
- Cloud budgets để theo dõi LB, public IP, network egress và storage.

**Không** coi quota Service là lời hứa “preview không thể ra Internet”. Một Pod có egress network vẫn có thể gửi dữ liệu ra ngoài; một tài nguyên ngoài namespace có thể route tới Service bên trong nếu platform cho phép.

## 6. RBAC, Pod Security và ranh giới tin cậy của sandbox

### 6.1. Giảm quyền của danh tính trước khi cấp quota

Một quota chỉ giới hạn **tài nguyên trong namespace**. Nếu ServiceAccount sandbox có ClusterRoleBinding `cluster-admin` hoặc quyền tạo namespaces/ClusterRoles/Nodes, nó có thể tạo tài nguyên ở nơi khác và bypass phạm vi quota.

Các nguyên tắc:

- CI preview chỉ được create/update/delete các **namespaced resources** cần thiết trong namespace preview.
- Việc tạo/xóa Namespace, ResourceQuota, LimitRange và thay chính sách bảo mật nên do platform provisioning workflow có owner kiểm soát.
- Không cấp quyền `update namespaces` cho Pod/CI sandbox nếu điều đó cho phép đổi nhãn Pod Security Admission hoặc thay metadata bảo vệ.
- Không dùng ClusterRoleBinding rộng, quyền `bind`/`escalate`/`impersonate` hoặc nhóm `system:serviceaccounts` chung khi chỉ cần thao tác namespace.
- Tắt automount ServiceAccount token cho Pod không cần gọi Kubernetes API.
- Với preview chạy untrusted PR code, **không cung cấp deploy credentials trong Pod**, không mount cloud admin tokens và kiểm soát egress.

### 6.2. Role quan sát nhỏ hơn quyền quản trị

Ví dụ Role namespaced để xem trạng thái một preview:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: preview-observer
  namespace: preview-quota-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
~~~

Đây là ví dụ **chỉ đọc, không tự áp trong lab**, vì tạo Role/RoleBinding không phải bước bắt buộc để học quota. Quyền đọc `pods/log` vẫn có thể lộ dữ liệu nhạy cảm nếu app ghi token/PII vào log; cần kiểm soát danh tính được bind Role.

### 6.3. Pod Security Admission cho preview

Một namespace sandbox thông thường nên hướng tới **PSS Restricted** khi images hỗ trợ:

~~~bash
# Chỉ namespace LAB do bạn sở hữu, không áp lên namespace chung.
kubectl label namespace preview-quota-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
~~~

Ví dụ Pod Restricted Linux thường cần:

- `runAsNonRoot: true` và không chạy UID 0.
- `seccompProfile.type: RuntimeDefault` hoặc profile hợp lệ.
- `allowPrivilegeEscalation: false`.
- `capabilities.drop: ["ALL"]` ở container.
- Không sử dụng `privileged`, `hostPath`, `hostNetwork` và những host namespaces bị PSS chặn.

**Không** áp Restricted lên namespace production mà chưa kiểm thử image/init/sidecar/Job/volume. Existing Pods có thể tiếp tục chạy nhưng Pod mới bị admission từ chối sau rollout hoặc HPA scale-out.

### 6.4. Namespace không phải biên an ninh cứng cho code không tin cậy

Khi chạy code từ fork PR của bên ngoài hoặc người dùng chưa tin cậy:

- Có thể cần **node pool riêng**, RuntimeClass với sandboxed container runtime nếu nền tảng hỗ trợ, hoặc **cluster/virtual cluster riêng** theo threat model.
- Không đặt workload với quyền kernel/host gần dữ liệu production hoặc workloads nhạy cảm nếu chỉ dựa trên Namespace.
- Giới hạn privileged Pods, host mounts, Kube API token và cloud metadata access.
- Có quota cho CPU/memory/disk nhưng cũng giới hạn egress bandwidth/destinations bằng hạ tầng mạng phù hợp.
- Cân nhắc supply-chain checks, image signature, scanning và nguồn dependencies.

Kubernetes RBAC và ResourceQuota là công cụ quan trọng của **soft multi-tenancy**, nhưng không bảo đảm chống mọi container escape, DoS ở kernel/node hoặc traffic lách CNI.

### 6.5. Ai được sửa ResourceQuota và LimitRange?

Nếu một workload có quyền tự `patch resourcequotas` hoặc `update limitranges` trong namespace, nó có thể làm thay guardrails nếu không bị admission policy khác kiểm soát. Vì thế:

- Platform sở hữu các object budgets/guardrails hoặc reconcile chúng bằng controller GitOps đáng tin.
- App team có quyền điều chỉnh Deployment/Job trong ngân sách, **không** tự nới quota.
- Có kiểm tra drift và audit khi quota hard, PSA labels hoặc NetworkPolicies thay đổi.
- Những trường hợp cần tăng budget phải có request, owner, thời hạn và chi phí dự kiến; không tăng trần vô hạn để giải quyết `exceeded quota`.

## 7. Kiểm soát Job, HPA và controllers có thể sinh resource liên tục

### 7.1. Pod count quota là phanh cuối, không thay chiến lược retry

Ví dụ một Job lỗi do mã kết thúc không thành công. Nếu Job được cấu hình retry nhiều, controller có thể tạo Pod lặp lại; quota `pods` có thể giới hạn số Pod non-terminal đồng thời, nhưng **không** thay:

- `backoffLimit` và `activeDeadlineSeconds` để giới hạn retry/thời gian.
- `parallelism` và `completions` để giới hạn đồng thời và tổng công việc.
- `ttlSecondsAfterFinished` để thu dọn Job object đã hoàn tất sau thời gian đặt.
- Quan sát pod failures, retry count và business idempotency.
- Giới hạn kích thước logs, output, external requests và số message xử lý.

Một Job tạo Pod mới sau Pod cũ đã terminal có thể tiếp tục retry trong ngân sách Pod count. Đặt `pods:3` không có nghĩa “Job chỉ chạy ba lần”.

### 7.2. Job mẫu có thời gian và đồng thời bị giới hạn

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: sandbox-batch-example
  namespace: preview-quota-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  activeDeadlineSeconds: 180
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: busybox:1.36
          command: ["sh", "-c", "echo sandbox-task; sleep 5"]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
              ephemeral-storage: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
              ephemeral-storage: 64Mi
~~~

Đây là **mẫu tham khảo**, không bắt buộc chạy trong lab ở mục 10 vì quota Pod 3 và Deployment 2 replicas có thể làm Job cạnh tranh capacity. `activeDeadlineSeconds` giới hạn thời gian Job, không tự giới hạn thời lượng của một request bên ngoài đã được gửi hoặc bảo đảm mọi hiệu ứng nghiệp vụ được rollback.

`ttlSecondsAfterFinished` chỉ áp cho Job được hỗ trợ bởi TTL controller, **không** đặt TTL cho toàn namespace hoặc PVC. Với CronJob, có thể quản lý `concurrencyPolicy`, `startingDeadlineSeconds` và history limits riêng, nhưng không nhầm `Forbid`/`Replace` với “exactly once execution”.

### 7.3. HPA scale-out có thể chạm quota

~~~mermaid
flowchart LR
    Load["Tải tăng"]
    HPA["HPA tăng desiredReplicas"]
    Deploy["Deployment tăng replicas"]
    RS["ReplicaSet tạo Pod"]
    Quota{"ResourceQuota còn chỗ?"}
    Ready["Pod được tạo và xét scheduling"]
    Deny["FailedCreate: exceeded quota"]
    Load --> HPA --> Deploy --> RS --> Quota
    Quota -->|"Có"| Ready
    Quota -->|"Không"| Deny
~~~

HPA **không tự nới** ResourceQuota. Đặt `maxReplicas` cao hơn budget Pod/CPU trong namespace có thể khiến HPA cố tăng replica nhưng thiếu backend thực, làm latency/error rate xấu đi dưới tải.

Tính capacity headroom nên bao gồm:

~~~text
quota pod count >= baseline replicas
                 + rollout surge allowance
                 + batch/debug Pod allowance
                 + operational reserve
~~~

Điều này không phải công thức cố định cho mọi workload: StatefulSet, DaemonSet, Job và sidecars có đặc điểm khác nhau. Chọn trần sau khi thử **rollout dưới tải, scale-out và khôi phục sau node failure**.

### 7.4. PriorityClass không phải giấy phép phá quota

PriorityClass/preemption ảnh hưởng scheduling khi node thiếu tài nguyên; nó không tự vượt ResourceQuota namespace. Một sandbox không nên tự chọn PriorityClass cao dành cho workloads production hoặc critical system components.

Có thể áp các ResourceQuota theo `scopeSelector` cho PriorityClass trong những thiết kế multi-tenant nâng cao, nhưng cần platform kiểm soát **quyền tạo/sử dụng PriorityClass**, policy admission, và xem các tác động tới scheduling/preemption.

Không cấp một PriorityClass cực cao cho preview chỉ để Pod hết Pending; cách đó có thể làm Pods ít ưu tiên hơn bị preempt và phá SLO của tenant khác.

### 7.5. API object count và “churn” của controller

Object-count quotas hạn chế số objects **cùng tồn tại**, nhưng một controller lỗi vẫn có thể liên tục tạo/xóa tài nguyên và tạo **API server churn** ngay khi count không vượt cao.

Giải pháp bổ sung:

- Backoff/retry budgets cho controller và Job.
- API Priority and Fairness ở cấp cluster (do platform vận hành) để bảo vệ API server khỏi client quá tải.
- Giới hạn concurrency/workers trong CI hoặc preview provisioner.
- Quota objects, timeouts, namespace lifetime và alert trên create/delete rate.
- Admission policy chọn resource kinds/operations nếu cần chặn mẫu lạm dụng cụ thể.

Không tự chỉnh API Priority and Fairness cluster-scoped chỉ để xử lý một Job sai trong sandbox. Ưu tiên dừng/chỉnh workload và giới hạn chính xác ở nguồn tạo request.

## 8. Vòng đời preview: tạo có ngân sách, xóa đúng hạn

### 8.1. Mỗi môi trường phải có identity và thời điểm hết hạn

Một preview được tạo bởi CI cần metadata để biết ai chịu trách nhiệm:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: preview-pr-142-example
  labels:
    environment: preview
    managed-by: preview-provisioner
    team: payments
  annotations:
    preview.example.com/pull-request: "142"
    preview.example.com/owner: "payments-team"
    preview.example.com/expires-at: "2026-12-02T18:00:00Z"
~~~

Đây là **manifest minh họa, không dùng để tạo namespace thật**. Annotation ngày hết hạn **không kích hoạt TTL controller của Kubernetes**. Hệ thống dọn dẹp riêng của platform hoặc workflow CI phải đọc thông tin và thực hiện cleanup theo quyền được cấp.

Các metadata cần thiết:

- **Owner/team** để gửi cảnh báo trước khi hết hạn và phê duyệt gia hạn.
- **Nguồn tạo** như PR/commit/release ID, tránh xóa nhầm namespace lâu dài.
- **Ngày hết hạn** theo timezone/UTC rõ, không dựa vào tên branch để tính thời hạn.
- **Policy tier** hoặc budget profile gắn với preview/test type.
- **Managed-by** và source-of-truth để biết ai được phép sửa hoặc xóa.

Nếu labels/annotations do người tạo untrusted PR tự chỉnh được, không dùng chúng làm cơ sở duy nhất cho xóa tài nguyên hoặc nới quota. Platform provisioning controller phải xác minh ownership qua hệ thống tin cậy.

### 8.2. Quy trình lifecycle chuẩn

~~~mermaid
flowchart LR
    Request["PR / yêu cầu sandbox"]
    Validate["Xác thực owner<br/>budget + approvals"]
    Create["Tạo namespace<br/>guardrails trước app"]
    Deploy["Triển khai bounded workload"]
    Monitor["Theo dõi quota + cost<br/>expiry warnings"]
    Grace["Đóng truy cập / drain<br/>nếu cần"]
    Cleanup["Xóa đúng scope<br/>và cloud resources"]
    Verify["Kiểm chứng không còn<br/>tài nguyên/chí phí"]
    Request --> Validate --> Create --> Deploy --> Monitor --> Grace --> Cleanup --> Verify
~~~

Giai đoạn tạo phải **bootstrap guardrails** (ResourceQuota, LimitRange, PSA labels, RBAC, NetworkPolicy) trước khi cho CI ứng dụng có quyền tạo workload. Nếu cấp quyền deployment trước khi áp quotas, pipeline có thể tạo nhiều resource trong khoảng trống cấu hình.

### 8.3. Các loại “TTL” khác nhau

| Cơ chế | Áp dụng cho | Không áp dụng cho |
|---|---|---|
| `Job.spec.ttlSecondsAfterFinished` | Job đã Complete/Failed khi TTL controller hỗ trợ | Namespace, PVC, Service, Deployment, CronJob. |
| CronJob history limits | Số Jobs thành công/thất bại giữ theo lịch và controller | Không tự xóa tất cả dữ liệu/output/PVC. |
| OwnerReferences / garbage collection | Tài nguyên có quan hệ owner hợp lệ | Không bảo đảm dọn external cloud resources hoặc đối tượng cluster-scoped tùy sở hữu. |
| Namespace deletion | Các namespaced resources bị xóa theo vòng đời namespace | External buckets, cloud DB, PV retained, DNS/CI artifacts; finalizer có thể giữ namespace Terminating. |
| Preview expiry controller/CI | Tùy hệ thống platform xây dựng, có thể xóa namespace/release sau hạn | **Không phải TTL built-in** của Namespace. |

Một CronJob dọn môi trường chạy với quyền xóa Namespace là **tác vụ nhạy cảm cluster-wide**, không nên để token tương ứng trong sandbox. Cần controller được platform quản lý, owner validation, dry-run danh sách mục tiêu, approval/giới hạn và audit.

### 8.4. Giữ an toàn cho dọn dẹp

Một quy trình cleanup tốt:

1. Xác nhận namespace đúng **managed-by**, owner, PR ID, expiry và không thuộc danh sách protected.
2. Đọc trạng thái hiện tại để xác định có workload/PVC/data cần giữ theo policy không.
3. Gửi cảnh báo trước TTL hoặc cho cơ chế gia hạn có phê duyệt.
4. Dừng pipeline tạo thêm resource; tránh race giữa deploy và delete.
5. Xóa resource đúng owner/scope; kiểm tra các finalizers và cloud resources do controllers quản lý.
6. Kiểm tra Namespace biến mất và những external resources được giải phóng.
7. Ghi lại audit event, ai xóa và lý do; không lưu Secret/token vào log.

**Không** dùng script kiểu `kubectl delete namespace --all` hoặc chọn tên theo một prefix quá rộng trên cluster production. Cũng không xóa finalizer bằng tay để “giải phóng nhanh” nếu chưa hiểu hậu quả; có thể để lại LoadBalancer, volume hoặc cloud resource còn tính phí.

### 8.5. PVC và storage cần chính sách riêng

Một PVC trong preview có thể:

- Sử dụng StorageClass có giá cao, IOPS/throughput được tính thêm.
- Tạo PV có `persistentVolumeReclaimPolicy: Retain` khiến backend disk tiếp tục tồn tại sau khi xóa PVC/Namespace.
- Sinh snapshots/backups không tự bị xóa theo Namespace.
- Giữ dữ liệu của người dùng hoặc bản sao production nếu workflow test copy dữ liệu thật.

Vì thế quota `requests.storage=1Gi` chỉ giới hạn **khai báo storage request** trong Namespace, không phải trần chi phí tuyệt đối. Thiết kế preview nên ưu tiên **dữ liệu giả**, storage tier hợp lý, snapshots có lifecycle, explicit cleanup và quy trình xử lý dữ liệu nhạy cảm.

### 8.6. Trần chi phí cần bảo vệ ở cấp ngoài namespace

Một nhóm tạo 100 namespace preview, mỗi namespace cho 3 Pod, tổng cộng **có thể tạo 300 Pod** dù mỗi namespace không vượt quota. Vì vậy hệ thống phải có:

- Số lượng preview đồng thời tối đa **per team/per repository/per environment**.
- Budget tổng theo node pool, account/project cloud và billing alerts.
- Node autoscaler min/max, scheduling placement và capacity reserved cho production.
- Quota cloud APIs, external database, object storage, monitoring/logging và network egress.
- Thời hạn preview và tự động dọn môi trường đã merge/close/expire.
- Rate limits cho requests tới Kubernetes API và CI runners.

Đây là bài toán **quota theo nhiều cấp**. ResourceQuota namespace bảo vệ một namespace không làm cạn toàn cluster, nhưng không tự cộng gộp ngân sách cho mọi Namespace của cùng tổ chức.

## 9. Hạn mức liên quan chi phí và độ tin cậy

### 9.1. Quota không trực tiếp tính hóa đơn cloud

Mô hình đơn giản:

\[
C_{\text{total}} =
C_{\text{nodes}} + C_{\text{volumes}} + C_{\text{network}} +
C_{\text{LB}} + C_{\text{logs}} + C_{\text{managed services}}
\]

Trong đó:

\[
C_{\text{nodes}} =
\sum_{i=1}^{n} \text{node-hours}_i \times \text{unit-price}_i
\]

Số CPU limits của Pod không phải con số tiền phải trả. Nếu node pool đã có capacity, tạo thêm một Pod có thể chưa tăng node-hours; nhưng nếu requests lớn hoặc hard topology constraints, một Pod có thể buộc thêm node đắt tiền.

### 9.2. Right-size requests để tránh lãng phí và nghẽn

Giả sử sandbox app chỉ dùng 50m CPU ở peak test nhưng khai báo `requests.cpu: 1000m`. Một Pod có thể chiếm budget tương đương nhiều Pod nhỏ trong scheduler, khiến:

- HPA CPU utilization thấp giả vì mẫu số request quá lớn.
- Nodes bị coi là đầy theo requests dù usage thấp.
- Cluster Autoscaler tạo thêm node nếu Pod không schedule được.
- ResourceQuota chạm request cap nhanh.

Ngược lại, request quá thấp có thể làm Pod xếp quá dày, gặp CPU contention và memory pressure. Hãy dựa trên **số liệu quan sát, p95/p99 resource usage và SLO của bài test**, không chỉ đặt requests nhỏ nhất để giảm quota consumption.

### 9.3. Hạn mức quá chặt có thể chặn khả năng tự phục hồi

Một preview dành cho review UI có thể chấp nhận chỉ 1 Pod, nhưng một integration test cần kiểm chứng rolling update hoặc failover có thể cần ít nhất 2 replicas và headroom cho maxSurge.

Khi quota `pods:3`:

- Deployment 2 replicas + 1 surge Pod có thể rollout được tùy cách update.
- Deployment 3 replicas + 1 surge Pod có thể bị chặn khi tạo Pod mới.
- Một Job đang hoạt động có thể cạnh tranh Pod slot của rollout.
- HPA muốn tăng replica nhưng thiếu quota sẽ không tạo được capacity cần cho SLO.

**Thiết kế quota theo test objective**, không dùng một profile rẻ nhất cho mọi workflow. Mục tiêu là giới hạn rủi ro, nhưng không bóp nghẹt khả năng kiểm chứng chức năng đúng của ứng dụng.

### 9.4. Những chỉ số chứng minh môi trường được kiểm soát

| Nhóm | Metric/quan sát | Mục tiêu |
|---|---|---|
| Quota | `used/hard` theo CPU/memory/PVC/object counts | Thấy áp lực trước khi hết budget. |
| Scheduling | Pending Pods/`FailedScheduling` và node allocatable | Phân biệt quota với thiếu capacity. |
| Runtime | CPU throttling, OOMKilled, ephemeral disk eviction | Phát hiện giới hạn đơn vị quá thấp. |
| Controller | Desired/Ready replicas, ReplicaSet FailedCreate, Job retries | Nhận biết quota chặn hành vi cần thiết. |
| Security | PSA denial, RBAC Forbidden, NetworkPolicy connectivity tests | Kiểm chứng isolation nhiều lớp. |
| Cost | Node-hours, LB, PVC/PV, egress, logs | Biết chi phí thật ngoài Pod count. |
| Lifecycle | Preview age, expires-at, cleanup failures, namespace Terminating | Ngăn tài nguyên mồ côi. |

Thiết lập cảnh báo theo **ngưỡng phần trăm sử dụng quota + đà tăng** và theo sự kiện chặn request. Nhưng những threshold như 80%/90% chỉ là gợi ý vận hành, không phải giá trị mặc định của Kubernetes; cần dựa trên độ biến động và thời gian phản ứng của đội phụ trách.

## 10. Thực hành an toàn: quota và LimitRange chặn workload vượt ngân sách

### 10.1. Bối cảnh và điều kiện dừng

Lab triển khai **chỉ trong namespace `preview-quota-lab` do người học tạo riêng** trên một cluster thực hành đã được cho phép. Không tạo NodePort, LoadBalancer, PVC hoặc cấu hình cluster-scoped; không chạy load generator và không đụng tới production.

Mục đích là xác minh:

1. Namespace có **ResourceQuota** và **LimitRange** trước khi app tạo Pod.
2. Một Deployment 2 replica, mỗi container nhỏ và Restricted-compatible, tạo Pod thành công.
3. Request có CPU limit vượt `LimitRange.max` bị từ chối trong **server-side dry-run**.
4. Request có CPU request vượt quota namespace bị từ chối trong **server-side dry-run**.
5. Tăng Deployment từ 2 lên 4 replicas: quota `pods:3` có thể cho Pod thứ ba nhưng chặn Pod tiếp theo. Quan sát `ReplicaSet FailedCreate` rồi **khôi phục 2 replicas ngay**.
6. Thử Service kiểu LoadBalancer bằng **server-side dry-run**, không cấp phát LB thật.
7. Dọn môi trường sau khi ghi kết quả, chỉ khi namespace hoàn toàn thuộc sở hữu lab.

**Không làm trên cluster chung nếu platform chưa phê duyệt thử thay đổi quota/scale**, vì dù giới hạn nhỏ, mỗi Pod demo vẫn chiếm tài nguyên và tác động scheduler/registry.

### 10.2. Điều kiện tiên quyết

- `kubectl` kết nối tới cluster lab, kubeconfig context đúng.
- Có quyền tạo namespace, sửa nhãn namespace và tạo ResourceQuota, LimitRange, Deployment/Pod; nếu muốn thử network isolation thì thêm quyền tạo NetworkPolicy.
- Có ít nhất đủ khả năng schedule **2–3 Pods nhỏ** với image `busybox:1.36`.
- Pod Security Admission trong namespace chấp nhận cấu hình Restricted Linux minh họa, hoặc platform cung cấp mức tương đương.
- Không có default policy/quotas bổ sung khiến ví dụ không đại diện; nếu có, phải ghi lại và diễn giải theo policy thực.
- Không cài controller đặc biệt, không nâng RBAC, không mở port ngoài và không sử dụng dữ liệu nhạy cảm.

### Bước 1 — Xác nhận context và quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ khi context là **cluster sandbox được phép**:

~~~bash
kubectl create namespace preview-quota-lab
kubectl auth can-i create resourcequotas -n preview-quota-lab
kubectl auth can-i create limitranges -n preview-quota-lab
kubectl auth can-i create deployments.apps -n preview-quota-lab
kubectl auth can-i create pods -n preview-quota-lab
kubectl auth can-i update namespaces
kubectl -n preview-quota-lab get quota,limitrange
~~~

Nếu namespace đã tồn tại trước hoặc có tài nguyên do người khác sở hữu, **không tái sử dụng/xóa namespace đó**. Nếu thiếu quyền tạo guardrails, dừng và nhờ platform cấp namespace có quota/LimitRange tương đương thay vì cấp `cluster-admin` cho người học.

### Bước 2 — Áp Pod Security Restricted cho namespace riêng

Chỉ khi người học được phép sửa namespace lab **do mình vừa tạo**:

~~~bash
kubectl label namespace preview-quota-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite

kubectl get namespace preview-quota-lab --show-labels
~~~

Trong production, nên kiểm tra và có thể pin `enforce-version` theo Kubernetes minor đã được review; ví dụ lab dùng mặc định của cluster để tránh giả định một version cố định. Nếu platform đang có admission policy khác, kết quả vẫn chịu các kiểm soát đó.

### Bước 3 — Cài LimitRange trước rồi ResourceQuota

Lưu thành `limitrange.yaml`, **sao chép nguyên manifest ở mục 3.2**; lưu thành `quota.yaml`, **sao chép nguyên manifest ở mục 2.3**. Cả hai đã chỉ rõ `namespace: preview-quota-lab`.

~~~bash
kubectl apply --dry-run=server -f limitrange.yaml
kubectl apply --dry-run=server -f quota.yaml

kubectl apply -f limitrange.yaml
kubectl apply -f quota.yaml

kubectl -n preview-quota-lab get limitrange,resourcequota
kubectl -n preview-quota-lab describe limitrange
kubectl -n preview-quota-lab describe resourcequota
~~~

**Vì sao phải trước Deployment?** Tạo workload trước guardrails có thể để Pod được nhận với requests/limits không đúng. Trên cluster dùng chung, platform nên bootstrap policy trước khi cấp quyền deploy cho người dùng sandbox.

Xác nhận quota thực có:

~~~text
ResourceQuota preview-budget:
  pods=3
  requests.cpu=600m
  limits.cpu=1500m
  requests.memory=768Mi
  limits.memory=1536Mi
  requests.ephemeral-storage=768Mi
  limits.ephemeral-storage=1536Mi
  ...

LimitRange preview-container-policy:
  container min CPU 25m / memory 32Mi
  container max CPU 500m / memory 512Mi
  defaultRequest CPU 100m / memory 64Mi
  default CPU 250m / memory 128Mi
~~~

Đây là **tóm tắt mong đợi**, không phải output nguyên văn của `kubectl describe`. Các quotas/LimitRanges khác do platform thêm cũng có thể áp dụng; đọc tất cả chứ không chỉ hai tên lab.

### Bước 4 — Deployment nhỏ, non-root và resource fields rõ

Lưu thành `deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: preview-sleeper
  namespace: preview-quota-lab
  labels:
    app: preview-sleeper
spec:
  replicas: 2
  selector:
    matchLabels:
      app: preview-sleeper
  template:
    metadata:
      labels:
        app: preview-sleeper
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["sh", "-c", "echo preview-pod-started; exec sleep 3600"]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
              ephemeral-storage: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
              ephemeral-storage: 128Mi
~~~

Manifest có các điểm an toàn:

- `replicas:2` và quota hard pods=3; không tạo hàng trăm Pod.
- Không expose Service hoặc ingress, không gọi endpoint ngoài cluster.
- `automountServiceAccountToken:false` vì app không cần Kubernetes API.
- Linux non-root, seccomp RuntimeDefault, drop ALL capabilities và no privilege escalation, phù hợp các yêu cầu Restricted trọng tâm.
- Có requests/limits CPU, memory và ephemeral-storage rõ ràng để quota accounting dự đoán được.
- Không tạo PVC, hostPath hoặc writable volume; command chỉ ghi ra stdout và ngủ có thời hạn.

Trong lab:

~~~bash
kubectl apply --dry-run=server -f deployment.yaml
kubectl apply -f deployment.yaml
kubectl -n preview-quota-lab rollout status \
  deployment/preview-sleeper --timeout=120s
kubectl -n preview-quota-lab get deployment,pods -o wide
kubectl -n preview-quota-lab describe quota preview-budget
kubectl -n preview-quota-lab logs deployment/preview-sleeper -c sleeper
~~~

Kỳ vọng **nếu image/runtime và node capacity phù hợp**: hai Pod Running/Ready. CPU requests tổng khoảng `200m`, memory requests `128Mi`, ephemeral requests `128Mi`; CPU limits tổng `500m`, memory limits `256Mi`. Kiểm tra `used` thật thay vì chỉ làm phép nhân, vì Pod overhead/mutation có thể làm resource accounting khác.

### Bước 5 — Negative test: container vượt LimitRange max

Lưu `too-large-limit.yaml` (chỉ dry-run):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: too-large-limit
  namespace: preview-quota-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo dry-run"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
        limits:
          cpu: 750m
          memory: 128Mi
          ephemeral-storage: 128Mi
~~~

`LimitRange.max.cpu` là `500m` mỗi container, còn manifest yêu cầu limit `750m`:

~~~bash
kubectl apply --dry-run=server -f too-large-limit.yaml
~~~

**Kỳ vọng:** API từ chối với thông tin `LimitRange` và CPU vượt max, hoặc một admission error khác nếu cluster có policy bổ sung. Không tạo Pod thật; đây là phép thử cho guardrail, không phải lỗi cần “sửa” bằng cách nới LimitRange trong sandbox.

### Bước 6 — Negative test: request vượt ResourceQuota tổng

Lưu `exceeds-quota.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: exceeds-namespace-cpu
  namespace: preview-quota-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo dry-run"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 500m
          memory: 64Mi
          ephemeral-storage: 64Mi
        limits:
          cpu: 500m
          memory: 128Mi
          ephemeral-storage: 128Mi
~~~

Pod mới **không vượt max CPU/container** vì limit 500m bằng max của LimitRange. Nhưng nếu hai Pod ban đầu vẫn hoạt động:

~~~text
used CPU requests trước:       2 × 100m = 200m
Pod test CPU request:                      500m
Tổng nếu được nhận:                        700m
ResourceQuota hard requests.cpu:          600m
Kết quả dự kiến: từ chối vì vượt 100m
~~~

Kiểm tra không tạo Pod:

~~~bash
kubectl -n preview-quota-lab describe quota preview-budget
kubectl apply --dry-run=server -f exceeds-quota.yaml
kubectl -n preview-quota-lab get pod exceeds-namespace-cpu
~~~

`kubectl get pod` thường báo `NotFound` nếu chỉ dry-run, vì không có Pod được ghi vào API. Một số policy engine/cluster có thông báo validation khác; đọc **reason và quota hard/used** của namespace thật, không suy đoán từ một output mẫu.

**Điều kiện quan trọng:** hai Pod ban đầu phải đã được tạo và đang tính compute quota. Nếu Deployment còn Pending do Pod không tồn tại hoặc đã bị xóa, phép tính `used` có thể khác; hãy kiểm tra baseline trước negative test.

### Bước 7 — Thử scale-out có kiểm soát để thấy controller bị quota chặn

Chỉ tiếp tục trên namespace lab riêng, khi hai Pod đã Running, quota `pods:3` và không có workload khác:

~~~bash
kubectl -n preview-quota-lab get deployment preview-sleeper
kubectl -n preview-quota-lab describe quota preview-budget

# Tăng có kiểm soát: quota giới hạn tối đa 3 Pod non-terminal.
kubectl -n preview-quota-lab scale \
  deployment/preview-sleeper --replicas=4

kubectl -n preview-quota-lab get deployment,replicasets,pods
kubectl -n preview-quota-lab get events --sort-by=.lastTimestamp
kubectl -n preview-quota-lab describe replicaset \
  -l app=preview-sleeper
~~~

**Kết quả dự kiến:** Deployment mong muốn 4 replica; ReplicaSet có thể tạo thêm một Pod lên tổng 3, nhưng việc tạo thêm Pod thứ tư bị từ chối vì `pods:3`. Events có thể chứa `FailedCreate`, `exceeded quota` và thông tin `requested`/`used`/`limited` theo Kubernetes version.

Chỉ quan sát ngắn rồi **khôi phục cấu hình**:

~~~bash
kubectl -n preview-quota-lab scale \
  deployment/preview-sleeper --replicas=2
kubectl -n preview-quota-lab rollout status \
  deployment/preview-sleeper --timeout=120s
kubectl -n preview-quota-lab get deployment,pods
kubectl -n preview-quota-lab describe quota preview-budget
~~~

Nếu một Pod đã tồn tại với lỗi startup/Node issues, kết quả có thể khác; mục tiêu là nhận diện loại lỗi **quota** thay vì bắt buộc phải thấy ba Pod Ready. Không scale lên hàng chục replica để “thử cho chắc”, cũng không xóa Pod của người khác để tạo quota headroom.

**Bài học:** controller vẫn muốn reconcile `spec.replicas=4`, nhưng admission ResourceQuota có thể chặn Pod creation. Đây là **điều kiện an toàn chi phí có thể làm rollout/scale chậm lại**, cần được thiết kế cùng capacity và SLO.

### Bước 8 — Thử chặn Service công khai, chỉ server dry-run

Lưu `forbidden-loadbalancer.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: preview-public-test
  namespace: preview-quota-lab
spec:
  type: LoadBalancer
  selector:
    app: preview-sleeper
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

**KHÔNG apply tạo Service thật**; chỉ chạy:

~~~bash
kubectl apply --dry-run=server -f forbidden-loadbalancer.yaml
kubectl -n preview-quota-lab get services
~~~

Vì quota `services.loadbalancers: "0"`, yêu cầu Service LoadBalancer mới **dự kiến bị từ chối**. Đây là phép kiểm chứng API admission; nó không gọi cloud provider tạo LB thật do dùng server dry-run.

Không kết luận “mọi phương thức exposure bị chặn”, vì Ingress, Gateway, HTTPRoute và các controller bên ngoài có chính sách khác; cần RBAC/admission/network riêng.

### Bước 9 — Tùy chọn: NetworkPolicy default-deny

Chỉ khi CNI hỗ trợ NetworkPolicy và người học có quyền tạo policy trong namespace lab riêng:

~~~bash
kubectl auth can-i create networkpolicies.networking.k8s.io \
  -n preview-quota-lab
~~~

Lưu manifest ở mục 5.2 thành `deny-network.yaml` rồi:

~~~bash
kubectl apply --dry-run=server -f deny-network.yaml
kubectl apply -f deny-network.yaml
kubectl -n preview-quota-lab get networkpolicy
kubectl -n preview-quota-lab describe networkpolicy \
  deny-all-ingress-egress
~~~

Deployment trong lab chỉ `sleep` và in log, **không cần** Pod-to-Pod traffic nên default-deny không cản chức năng demo. Tuy nhiên, để tuyên bố network isolation hoạt động phải test network connectivity với một client được cấp phép và CNI thực; object tồn tại chưa đủ. Không mở egress Internet để bù cho việc DNS/test client không truy cập được.

Nếu CNI không hỗ trợ hoặc không đủ quyền, **bỏ qua bước này và ghi chú gap**. ResourceQuota/LimitRange vẫn có thể được học độc lập.

### Bước 10 — Thu bằng chứng và dọn dẹp

Bảng ghi kết quả:

| Phép thử | Trạng thái kỳ vọng | Evidence cần lưu |
|---|---|---|
| LimitRange/ResourceQuota được tạo | `get/describe` thấy hard và defaults | YAML hoặc sanitized output. |
| Deployment 2 replicas | Hai Pod tồn tại, đủ Ready nếu hạ tầng ổn | `get deployment/pods`, quota `used`. |
| Pod limit CPU 750m | **Server dry-run Denied** do max 500m | API error, resource field liên quan. |
| Pod requests CPU 500m với baseline 200m | **Server dry-run Denied** vì requests.cpu 700m > 600m | quota `used/hard` và API error. |
| Scale Deployment lên 4 | Desired=4, Pod count không vượt quota=3 | ReplicaSet Events `FailedCreate` và Pod count. |
| Khôi phục replicas về 2 | Desired/Ready hồi phục | Rollout status và quota used. |
| Service type LoadBalancer dry-run | **Denied** theo `services.loadbalancers=0` | API error, không có LB mới. |
| NetworkPolicy tùy chọn | Policy object tồn tại; enforcement phải test riêng | CNI/version/policy output. |

Trước khi xóa:

~~~bash
kubectl config current-context
kubectl -n preview-quota-lab get deployment,replicaset,pod
kubectl -n preview-quota-lab get resourcequota,limitrange,networkpolicy
kubectl -n preview-quota-lab get service,pvc,job
~~~

**Chỉ khi namespace `preview-quota-lab` do bạn tạo riêng và không chứa dữ liệu của người khác:**

~~~bash
kubectl delete namespace preview-quota-lab
~~~

Nếu namespace do platform cấp dùng chung, **không xóa Namespace**; chỉ gỡ đúng tài nguyên lab sau owner approval, và không thay quota/LimitRange chung. Đợi deletion hoàn tất và kiểm tra các external resources nếu trong môi trường có controller liên quan.

**Không tạo một thứ gì trên cluster thật chỉ để chứng minh các lệnh này**: lab là kế hoạch cho môi trường riêng, không phải yêu cầu thực thi trực tiếp trong bất kỳ production cluster nào.

## 11. Quan sát hạn mức và cảnh báo trước khi Pod bị chặn

### 11.1. Những lệnh quan sát cơ bản

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get resourcequota
kubectl -n TEN_NAMESPACE describe resourcequota
kubectl -n TEN_NAMESPACE get limitrange
kubectl -n TEN_NAMESPACE describe limitrange

kubectl -n TEN_NAMESPACE get deployment,replicaset,pod,job,cronjob
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Nếu có Metrics Server và RBAC:

~~~bash
kubectl -n TEN_NAMESPACE top pods
~~~

**Đừng nhầm `kubectl top` với quota accounting.** `top` đo CPU/memory usage gần hiện tại; `ResourceQuota.status.used` cho biết ngân sách đã được yêu cầu/đếm theo quota. Một Pod dùng 20m CPU nhưng request 300m vẫn tiêu 300m vào `requests.cpu` quota.

### 11.2. Đọc quota gần hết

Ví dụ minh họa:

~~~text
ResourceQuota preview-budget
Resource                    Used     Hard
pods                        3        3
requests.cpu                300m     600m
requests.memory             192Mi    768Mi
limits.cpu                  750m     1500m
limits.memory               384Mi    1536Mi
~~~

**Bottleneck đầu tiên là Pod count**, dù CPU request quota còn một nửa. Tăng requests.cpu không giúp tạo Pod thứ tư; phải giảm số Pod phù hợp hoặc điều chỉnh Pod cap qua change control nếu bài test thật cần.

Trái lại:

~~~text
pods                        2        3
requests.cpu                590m     600m
~~~

Pod count còn chỗ nhưng CPU requests budget chỉ còn 10m; một Pod mới request 100m sẽ bị từ chối nếu không có quota khác phù hợp.

### 11.3. Alert theo rủi ro thực

| Alert | Ý nghĩa | Người xử lý |
|---|---|---|
| Quota requests CPU/memory gần hard | Sắp không tạo được Pod có requests phù hợp | Tenant owner/platform review sizing. |
| Pod quota hard hit | Deployment/Job/HPA có thể bị FailedCreate | App owner xem desired/ready và job concurrency. |
| PVC/storage quota tăng kéo dài | Dữ liệu preview chưa được cleanup | Storage/platform và owner của preview. |
| Count Jobs/ConfigMaps/Secrets tăng không giảm | Controller/CI tạo object liên tục hoặc cleanup lỗi | CI/workload owner. |
| Node CPU pressure/OOM/throttling | Runtime resource contention, có thể khác quota | App + platform theo metrics/Events. |
| Preview quá hạn vẫn còn resource | TTL/provisioner/namespace deletion lỗi | Preview platform owner. |
| Node-hours/egress/LB chi phí tăng | Ngoài quota Pod hay budget tổng các namespace | FinOps/platform. |
| Quota/LimitRange bị sửa ngoài GitOps | Bị nới guardrails hoặc config drift | Security/platform audit. |

Không báo động theo một threshold cố định khi workload có traffic biến động mà chưa đo. Đặt ngưỡng theo capacity headroom cần cho rollout/recovery và thời gian hành động thực.

## 12. Runbook: phân biệt quota, scheduling, runtime và security

### 12.1. Bắt đầu từ thời điểm thất bại

~~~mermaid
flowchart TD
    A["Workload không phục vụ được"]
    B{"Pod object được tạo chưa?"}
    C["Xem API error hoặc<br/>ReplicaSet/Job FailedCreate"]
    D{"Pod có Pending?"}
    E["Xem FailedScheduling<br/>node/resources/taints"]
    F{"Container chạy và Ready?"}
    G["Image/mount/permissions,<br/>OOM/throttling, probes"]
    H["Xem Service/NetworkPolicy,<br/>SLO và downstream"]
    Q{"Admission reason?"}
    R["exceeded quota:<br/>ResourceQuota used/hard"]
    L["LimitRange max/min/default:<br/>requests và limits"]
    S["RBAC / PSA / admission:<br/>quyền và Pod security"]
    A --> B
    B -->|"Chưa"| C --> Q
    Q -->|"Quota"| R
    Q -->|"LimitRange"| L
    Q -->|"Khác"| S
    B -->|"Có"| D
    D -->|"Có"| E
    D -->|"Không"| F
    F -->|"Không"| G
    F -->|"Có"| H
~~~

Nếu Pod **không tồn tại** vì API từ chối tạo, không thể chẩn đoán bằng `kubectl logs TEN_POD`. Hãy xem **lỗi request** hoặc **Events của ReplicaSet/Job**. Nếu Pod đã tồn tại nhưng Pending, mới tập trung vào scheduler/node capacity.

### 12.2. Bảng lỗi và hành động

| Triệu chứng | Nguyên nhân điển hình | Bước kiểm chứng |
|---|---|---|
| `exceeded quota: preview-budget` | Tổng `used + requested` vượt `hard` một resource | `describe quota`, xem resource nào đầy, replica/Pod budget. |
| `must specify requests.cpu/limits.memory` | Namespace quota yêu cầu khai báo tài nguyên, LimitRange không default hoặc manifest thiếu | Đọc quota hard, LimitRange defaults và PodSpec sau admission. |
| `maximum cpu usage per Container is ...` | CPU limit/request vượt `LimitRange.max` | `describe limitrange` và đúng container gây lỗi. |
| `minimum memory usage per Container is ...` | Request/limit thấp hơn `min` | Kiểm tra requests/limits, không hạ min tùy tiện. |
| Deployment apply thành công nhưng Pods thiếu | ReplicaSet `FailedCreate` do quota/PSA/admission | `describe replicaset`, Events và `quota used/hard`. |
| `FailedScheduling: Insufficient cpu` | Node allocatable/constraints thiếu capacity | `describe pod`, scheduler Events, requests và node pool. |
| Pod Pending do PVC | PVC chưa Bound, StorageClass/zone/accessMode | `describe pvc/pod`, StorageClass, quota storage và provisioner. |
| `OOMKilled` | Container vượt memory limit hoặc process memory profile | Pod lastState/metrics và app logs; không nhầm quota admission. |
| CPU throttling/latency cao | CPU limit thấp hoặc contention | CPU throttling metrics, `requests/limits` và workload load. |
| Ephemeral storage eviction | Logs/emptyDir writable layer dùng quá nhiều | Kubelet Events, ephemeral usage, image/log retention. |
| `Forbidden: cannot create pods` | RBAC/authorization | Danh tính User/SA, verbs, namespace RoleBinding. |
| `violates PodSecurity restricted` | PSA chặn Pod đặc quyền/thiếu securityContext | Namespace labels/version, containers/init/ephemeral spec. |
| Service LoadBalancer bị từ chối | `services.loadbalancers:0` hoặc policy cloud exposure | `describe quota`; không bỏ rào chắn để lấy public IP. |
| NetworkPolicy tồn tại nhưng traffic vẫn đi | CNI không thi hành, allow policy khác, host/node path, selector sai | Inventory networkpolicies và test kết nối có kiểm soát. |
| App không truy cập được DNS/API | Default-deny egress, thiếu allow rule hoặc cloud firewall | DNS endpoints thực, CNI policy, ServiceAccount/API access. |
| HPA muốn 6 Pod, chỉ 3 Pod Running | Pod quota/CPU quota hoặc scheduling | `get hpa`, `describe replicaset`, quota và node Events. |
| Job hoàn tất nhưng không tạo Job mới | Job object count quota đã đầy | `get jobs`, `count/jobs.batch`, TTL/history policies. |
| Namespace ở `Terminating` lâu | Finalizer, APIService, storage/controller cleanup | `describe namespace` và finalizer owner; không gỡ bừa. |
| PVC xóa nhưng cloud bill vẫn còn | PV reclaim Retain, snapshot/external volume | PV/backend inventory và storage ownership. |
| Quota used không giảm ngay | Pod đang Terminating, controller chưa reconcile status, object còn tồn tại | Xem Pod phase, finalizers, quota status và đợi reconcile. |

### 12.3. Khi một Pod bị từ chối vì ResourceQuota

Lệnh đọc trong đúng namespace:

~~~bash
kubectl -n TEN_NAMESPACE get resourcequota
kubectl -n TEN_NAMESPACE describe resourcequota
kubectl -n TEN_NAMESPACE get limitrange
kubectl -n TEN_NAMESPACE describe limitrange
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Xác định:

1. **ResourceQuota nào** chặn? Một namespace có thể có nhiều quotas.
2. Resource nào hết ngân sách? `pods`, `requests.cpu`, `limits.memory`, `requests.storage`, `count/jobs.batch`...?
3. Resource `used` bao gồm những Pods/objects nào? Có những workload cũ chưa cleanup không?
4. Một LimitRange có gắn requests/limits mặc định làm Pod lớn hơn manifest gốc không?
5. Có Pod/Job đang Terminating/Completed nhưng object còn tồn tại làm count quota đầy không?
6. Nếu cần mở budget, chủ sở hữu có phê duyệt chi phí và biết tác động của scale-out/rollout không?

**Biện pháp ưu tiên:** dọn resource không còn cần; giảm concurrency/replicas hợp lý; right-size requests có số liệu; tăng quota **chỉ khi được phê duyệt** và cluster thực đủ capacity. Không xóa workloads khác hoặc gán PriorityClass cao để bypass budget.

### 12.4. Khi ResourceQuota còn chỗ nhưng Pod Pending

Đọc:

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Ví dụ có `FailedScheduling` vì `Insufficient memory` hoặc node affinity:

- Scheduler không nhìn vào CPU usage trung bình mà quyết định dựa trên **requests và constraints**.
- Đánh giá node allocatable, taints/tolerations, affinity, topology spread, PVC topology và PriorityClass.
- Nếu node autoscaler được cài, kiểm tra giới hạn node pool/cloud quota/provisioning time với platform.
- Không tăng ResourceQuota nếu quota không phải nguyên nhân.

### 12.5. Khi ứng dụng được tạo nhưng lỗi runtime

Kiểm tra:

~~~bash
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
~~~

**Những lỗi khác với quota admission:**

- OOMKilled vì memory limit chạm.
- CPU throttling vì CPU limit quá thấp.
- `Permission denied` khi non-root container ghi PVC.
- `Read-only file system` khi app ghi path không có writable volume.
- `ImagePullBackOff` vì registry/credentials/network node.
- Startup/readiness probe thất bại.

Thay resource requests/limits cần dựa vào app metrics và storage semantics; không gỡ PSA Restricted hoặc mở quyền host chỉ để xử lý lỗi file permissions.

### 12.6. Khi quota Pod chặn rolling update

Giả sử Deployment 3 replicas, quota `pods:3`, chiến lược RollingUpdate có `maxSurge:1` và `maxUnavailable:0`:

~~~text
ReplicaSet cũ: 3 Pods (quota đầy)
Controller muốn tạo 1 Pod mới trước khi giảm Pod cũ
ResourceQuota: từ chối Pod mới
maxUnavailable=0: không được tự giảm Pod cũ trước
Kết quả: rollout có thể không tiến triển
~~~

Cách giải quyết có kiểm soát:

- Thiết kế quota có headroom cho **surge + batch Pod** từ đầu.
- Nếu không thể tăng budget, xem lại `maxSurge`/`maxUnavailable` dựa trên SLO/HA và deployment behavior thực.
- Tạm giảm replicas chỉ khi owner chấp thuận ảnh hưởng availability.
- Kiểm tra quota CPU/memory tổng khi surge, không chỉ Pod count.
- Không force-delete ngẫu nhiên Pod production để trống quota; Deployment có thể tự tạo lại Pod cũ.

### 12.7. Khi NetworkPolicy cản thử nghiệm

Một default-deny egress có thể làm ứng dụng không truy cập DNS, message broker hoặc API endpoints test. Để kiểm chứng:

1. Xác định Pod labels/namespace mà policy chọn.
2. Inventory **mọi** NetworkPolicies áp vào Pod; allow rules được hợp nhất.
3. Kiểm tra CNI có thi hành network policy và các đường node/host đặc thù.
4. Chỉ tạo allow rule cho DNS/upstream thật sự cần, theo namespace/podSelector/IPBlock phù hợp.
5. Test từ một client được cấp phép trong sandbox, có thời lượng và không chứa credential.
6. Không mở `0.0.0.0/0` để “fix nhanh” nếu mục tiêu ban đầu là ngăn egress.

Khi thiếu NetworkPolicy engine hoặc dùng một CNI không hỗ trợ, hãy đánh dấu **chưa có bảo vệ mạng**, không coi `kubectl get networkpolicy` là bằng chứng security đầy đủ.

### 12.8. Khi namespace không thể xóa

Namespace deletion là bất đồng bộ và có thể bị chặn bởi finalizers/resources:

~~~bash
kubectl get namespace TEN_NAMESPACE
kubectl describe namespace TEN_NAMESPACE
~~~

Chỉ platform owner mới nên điều tra sâu APIs/finalizers. Các bước gồm tìm resource/controller owner còn tồn tại, kiểm tra APIService/storage provisioner, các cloud resources phụ thuộc và retry reconciliation theo hướng dẫn. **Không gỡ `spec.finalizers` bằng tay** nếu chưa chứng minh cleanup an toàn, vì có thể bỏ sót PV, LoadBalancer hoặc dữ liệu còn tính phí.

## 13. Các tình huống thiết kế và ra quyết định

### 13.1. Tình huống A — Mỗi PR tạo một namespace và không bao giờ dọn

Một repository tạo preview cho từng pull request, trung bình một preview có 2 Pod và 1 PVC. Một tuần có hàng chục PR được mở/đóng, nhưng CI cleanup chỉ chạy khi merge thành công. Những PR đóng không merge vẫn để Namespace/PVC tồn tại.

**Vấn đề:** quota của từng namespace đều dưới ngưỡng, nhưng **tổng số preview** tăng không kiểm soát. Node-hours, log volume, PV retained, DNS và cloud resources có thể tăng dù không namespace nào báo exceeded quota.

**Thiết kế đúng hơn:**

1. Đặt budget per preview bằng ResourceQuota/LimitRange.
2. Đặt **số preview đồng thời tối đa** per repo/team ngoài namespace.
3. Ghi owner, PR ID, createdAt, expiresAt từ hệ thống CI tin cậy.
4. Cleanup khi close/merge/cancel và có scheduled reconciliation cho trường hợp webhook/CI thất bại.
5. Xác minh PV/LB/snapshot/records đã được dọn theo storage/cloud lifecycle.
6. Cảnh báo preview quá tuổi và kiểm tra bill node/storage thực.

Kết luận: **quản lý lifecycle còn quan trọng như quotas** khi số namespaces có thể tăng.

### 13.2. Tình huống B — Quota có 3 Pod nhưng Deployment yêu cầu 4

Deployment `replicas:4`, quota `pods:3`. API server có thể nhận Deployment object, nhưng ReplicaSet không tạo được Pod thứ tư.

**Không** tăng PriorityClass hoặc scale NodePool trước khi hiểu lỗi. Kiểm tra:

- `kubectl describe replicaset` có `exceeded quota` không?
- Quota `pods` đã đủ cho 4 replicas cộng maxSurge và Job khác chưa?
- Tải thật có cần 4 replicas không, hay autoscaler target quá thấp?
- Nếu cần thêm Pod, ngân sách CPU/memory/node cho Pod mới có được phê duyệt chưa?
- SLO có bị ảnh hưởng do thiếu backend không?

Điều chỉnh quota nếu đúng yêu cầu và hạ tầng có capacity; nếu chỉ là preview UI, có thể đặt replica thấp hơn thay vì nới.

### 13.3. Tình huống C — CPU limit mỗi Pod phù hợp nhưng toàn cluster bị quá tải

100 Namespaces sandbox, mỗi Namespace có CPU limit tổng 1 core, mỗi Pod bị throttled đúng policy. Tuy nhiên tổng requests/limits và traffic có thể cao hơn năng lực node pool nếu không có giới hạn tổng.

Giải pháp:

- Quota **theo namespace** là lớp đầu.
- Quota/preview count **theo team/account** ở platform provisioning service là lớp thứ hai.
- Node pool sizing/max nodes, cluster capacity reservations và cloud budget là lớp thứ ba.
- API Priority and Fairness, image registry rate limits và network egress controls là lớp bổ sung.
- Nếu chạy untrusted code, tách node pool hoặc cluster theo threat model.

**Không** hy vọng CPU limits của từng namespace tự thay thế capacity planning toàn cluster.

### 13.4. Tình huống D — Không tạo được Pod vì LimitRange defaults

Ứng dụng có Pod 2 containers nhưng không khai báo resource fields. Platform đặt default `cpu limit=500m` cho mỗi container; quota `limits.cpu=800m`. Hai container sau default cần tổng limits 1000m → vượt quota.

Hướng giải quyết:

1. Xem PodSpec thực đã được default hoặc thông báo admission failure.
2. Khai báo requests/limits **phù hợp mức dùng thật** cho từng container.
3. Tính ngân sách Pod/namespace bao gồm sidecars/init và overhead.
4. Đánh giá lại defaultLimit/Quota theo profile môi trường nếu policy đang không hợp lý.
5. Không xóa LimitRange để “fix nhanh”; như vậy workload mới có thể không còn budget per container.

Điểm quan trọng là **default bảo vệ** và **quota tổng** phải được thiết kế cùng nhau, không đặt độc lập.

### 13.5. Tình huống E — Preview không cần Internet nhưng vẫn dùng cloud credentials

Một unreviewed PR chạy build/test trong Namespace với ServiceAccount có token Kubernetes API và secret cloud production. ResourceQuota giới hạn 3 Pod nhưng không chặn hành vi đọc credential hoặc gửi dữ liệu tới endpoint ngoài.

**Nguy cơ bảo mật không nằm ở CPU quota.**

Giải pháp:

- Pod không cần Kubernetes API: `automountServiceAccountToken: false`.
- CI không inject production credentials vào runtime preview.
- RBAC namespaced và secrets riêng không chứa dữ liệu thật.
- NetworkPolicy default-deny egress + egress gateway/firewall được platform kiểm chứng.
- PSA Restricted, image/source provenance và node/runtime sandboxing phù hợp.
- Nếu PR code không đáng tin, cân nhắc cluster/node pool cô lập.

### 13.6. Tình huống F — PVC quota đủ nhưng cloud bill không giảm

Preview tạo PVC 1Gi, pod test bị xóa, Namespace cũng bị xóa. Nhưng PV có reclaim policy Retain và snapshot lưu ngoài namespace, nên backend disk/snapshot vẫn được tính phí.

Phân biệt:

- `persistentvolumeclaims: 1` giới hạn số PVC objects trong Namespace.
- `requests.storage: 1Gi` giới hạn dung lượng **requested** của PVC.
- `StorageClass` và PV reclaim policy quyết định lifecycle storage backend.
- Snapshot/backup retention và storage class pricing có thể vượt phạm vi quota.

Xử lý qua storage owner, inventory PV/snapshots và xóa dữ liệu theo retention policy. Không chỉnh PV reclaim policy bừa hoặc xóa disk không backup để giảm bill.

### 13.7. Tình huống G — CronJob lỗi và tạo Job objects liên tục

CronJob chạy mỗi phút, mỗi lần tạo Job nhưng image không pull được. Một số Jobs/PODs còn Failed/Completed hoặc pending; count/jobs.batch quota đạt trần nên các schedule mới không tạo được Job.

**Tuyến xử lý:**

1. Kiểm tra `kubectl get cronjob,job,pod` và Events của controller.
2. Tìm nguyên nhân image pull hoặc app failure, không chỉ xóa Jobs để trống quota.
3. Thiết lập `concurrencyPolicy`, lịch phù hợp, history limits và `ttlSecondsAfterFinished` cho Jobs nếu hợp với retention.
4. Dùng `activeDeadlineSeconds` và `backoffLimit` để tránh retry vô hạn.
5. Giám sát lag/failure rate và dọn tài nguyên đúng chính sách.

Khi dọn Job đã Failed, cần xác định output, logs và nghiệp vụ đã được ghi nhận chưa; không xóa bằng wildcard trong production.

### 13.8. Tình huống H — NetworkPolicy mặc định deny làm test thất bại

Một sandbox vừa bật default-deny egress, trong khi app cần gọi một mocked payment service và DNS để resolve. Kết quả integration test timeout, nhưng CPU/memory khỏe và Pods Ready.

Lộ trình:

1. Xác định DNS/Service/mocked endpoints được phép.
2. Xem selectors của Pod, namespace, các NetworkPolicies hiện hành.
3. Thêm allow rule **hẹp tới DNS và payment mock** theo CNI, không mở toàn bộ Internet.
4. Dùng client được phép trong sandbox để test connectivity.
5. Giữ egress production và cloud metadata endpoint bị chặn theo policy.

Kết luận: security guardrail cần **allowlist đúng nghiệp vụ**, không bật default deny rồi mặc định mọi traffic lỗi là lỗi của ứng dụng.

## 14. Checklist triển khai preview/sandbox an toàn

### 14.1. Identity và phạm vi

- [ ] Có owner/team/repository/PR ID và metadata expiry từ hệ thống tin cậy.
- [ ] Preview được tạo trong đúng cluster/node pool có phép thử và mức tin cậy phù hợp.
- [ ] Namespace riêng chỉ dùng cho đúng một preview hoặc nhóm được quản trị.
- [ ] CI app team không thể tự nới ResourceQuota, LimitRange hoặc sửa policy labels.
- [ ] ServiceAccount cho workloads có RBAC tối thiểu, không mặc định token khi không cần.
- [ ] Không dùng ClusterRoleBinding quá rộng hoặc cloud production credentials trong sandbox.
- [ ] Workloads không tin cậy được tách node pool/cluster hoặc dùng runtime sandboxing theo threat model.

### 14.2. Budget tài nguyên

- [ ] ResourceQuota có `pods`, CPU/memory `requests` và `limits`.
- [ ] Có quota object counts cho các loại dễ tăng: Jobs, ConfigMaps, Secrets, Services.
- [ ] Có quota PVC count và `requests.storage` khi cho phép storage bền vững.
- [ ] Ephemeral storage được định mức bằng requests/limits và có monitoring.
- [ ] LimitRange có defaults, min/max hợp lý cho containers và PVC.
- [ ] Không lấy giá trị default làm lý do bỏ qua đo profile resource thực.
- [ ] Đã tính init containers, sidecars, rollout surge, Pod overhead và HPA capacity.
- [ ] Budget có headroom phù hợp mục tiêu test/khả năng khôi phục.
- [ ] Không dựa vào quota namespace để thay trần số preview toàn team.

### 14.3. Network và bảo mật

- [ ] Có NetworkPolicy ingress/egress phù hợp và đã xác minh CNI thực thi.
- [ ] Đã mở DNS/Service/upstream đúng nhu cầu thay vì egress rộng.
- [ ] ResourceQuota hoặc policy chặn Service LoadBalancer/NodePort không được duyệt.
- [ ] Ingress/Gateway/HTTPRoute và DNS exposure có RBAC/admission riêng.
- [ ] PSA Restricted/Baseline đã được chọn theo image/volume/controller compatibility.
- [ ] Không cho untrusted workload dùng hostPath, privileged, hostNetwork hoặc node APIs.
- [ ] Không đưa dữ liệu production/Secrets nhạy cảm vào preview nếu không có chuẩn bảo vệ riêng.

### 14.4. Controllers và lifecycle

- [ ] Job có retry/deadline/concurrency budget; CronJob có lịch và cleanup policy.
- [ ] HPA maxReplicas phù hợp với quota Pod/CPU/memory và node capacity.
- [ ] Deployment rollout strategy đã được test khi quota gần đầy.
- [ ] Preview có TTL/expiry workflow **riêng**, không ngộ nhận Namespace có TTL built-in.
- [ ] Có cleanup cho Service/Ingress/DNS/PVC/PV/snapshots và external cloud resources.
- [ ] Không gỡ finalizers thủ công khi chưa hiểu hậu quả và dữ liệu.
- [ ] Có cảnh báo namespace Terminating quá lâu hoặc preview quá hạn.
- [ ] Có rate limits/concurrency caps cho CI preview provisioner và API requests.

### 14.5. Kiểm thử và vận hành

- [ ] Test workload hợp lệ tạo được Pod/Deployment và đạt Ready.
- [ ] Test container vượt LimitRange bằng server-side dry-run, xác minh denial.
- [ ] Test vượt ResourceQuota bằng server-side dry-run, xác minh `hard/used`.
- [ ] Test HPA/Deployment scale-out có kiểm soát và khôi phục desired state.
- [ ] Test Service public exposure bị chặn theo policy, không thật sự cấp phát LB.
- [ ] Biết đọc `kubectl describe resourcequota/limitrange` và ReplicaSet Events.
- [ ] Có phân loại lỗi quota, scheduling, OOM/throttling, NetworkPolicy, PSA/RBAC.
- [ ] Có billing/cost dashboard ngoài `kubectl top` và quota object count.
- [ ] Có rollback/owner approval trước khi tăng ngân sách hoặc thay chính sách.
- [ ] Dọn đúng namespace/tài nguyên do bài test sở hữu, không ảnh hưởng tenant khác.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Tạo Namespace là đã cách ly CPU/memory.” | Namespace chỉ nhóm tài nguyên; cần ResourceQuota, requests/limits và node controls. |
| “Namespace tự chặn kết nối giữa các Pod.” | Cần NetworkPolicy/CNI và kiểm chứng connectivity. |
| “ResourceQuota tự đặt CPU limit cho từng container.” | ResourceQuota giới hạn tổng; LimitRange có thể đặt defaults/min/max. |
| “LimitRange đủ để hạn chế tổng tài nguyên namespace.” | LimitRange kiểm soát đơn vị, không thay tổng quota. |
| “Quota CPU 600m nghĩa ứng dụng không bao giờ dùng hơn 600m CPU thật.” | `requests.cpu`/`limits.cpu` quota là tổng khai báo; runtime enforcement ở container/node. |
| “`requests.cpu` giống `kubectl top cpu`.” | Requests là cấu hình scheduler/quota; `top` là usage đo được. |
| “CPU limit 100m sẽ báo `exceeded quota` khi process sử dụng 110m.” | CPU limit thường gây throttling, không phải admission denial theo usage. |
| “Memory limit chạm thì ResourceQuota xóa Pod.” | Container có thể OOMKilled; quota không kill Pod vì usage thực. |
| “Quota đầy nhưng node còn trống thì Pod phải chạy.” | Admission quota có thể từ chối Pod trước scheduling. |
| “Quota còn chỗ thì Pod chắc chắn được schedule.” | Node allocatable, taints, affinity, storage topology vẫn có thể gây Pending. |
| “`pods:3` nghĩa Job chỉ được retry tối đa 3 lần.” | Pod quota giới hạn số Pod non-terminal cùng lúc; retries phụ thuộc Job policy. |
| “`pods` và `count/pods` luôn giống nhau.” | `pods` compute quota thường đếm non-terminal Pods; object count quota có semantics riêng. |
| “Đặt quota nhỏ hơn used sẽ tự xóa Pods dư.” | Không; các request sau đó có thể bị chặn, existing Pods không tự bị xóa chỉ vì quota giảm. |
| “Deployment `apply` thành công thì đã có đủ replica.” | ReplicaSet có thể bị ResourceQuota chặn Pod creation. |
| “HPA sẽ tự nới quota khi traffic tăng.” | HPA thay desired replicas, quota vẫn là guardrail riêng. |
| “Đặt maxReplicas lớn thì node autoscaler chắc chắn thêm node.” | Pod quota có thể chặn trước; node autoscaler phụ thuộc Pod Pending, node pool, cloud limits. |
| “Quota 3 Pods luôn đủ cho rollout Deployment 3 replicas.” | RollingUpdate có thể cần Pod surge; quota chạm trần làm rollout kẹt. |
| “LimitRange defaults không ảnh hưởng quota.” | Defaults có thể thêm requests/limits vào Pod và làm tăng quota accounting. |
| “Sidecar/Init resources không ảnh hưởng tổng budget.” | Pod effective resource calculations tính các containers/overhead theo semantics Kubernetes. |
| “Quota `services.loadbalancers:0` chặn mọi cách expose ra Internet.” | Chỉ chặn một loại Service trong scope; Ingress/Gateway/egress vẫn cần policy riêng. |
| “NetworkPolicy object tồn tại thì traffic chắc chắn bị chặn.” | Cần CNI hỗ trợ và kiểm chứng đường traffic thực. |
| “Default-deny luôn cấm mọi traffic kể cả trên node.” | NetworkPolicy có phạm vi/thành phần thực thi cụ thể, node/host traffic cần đánh giá riêng. |
| “Không cấp Pod ServiceAccount token cũng không cần RBAC.” | Workload không dùng API nên nên tắt token; CI/operators vẫn cần RBAC phù hợp. |
| “ResourceQuota ngăn được untrusted code đọc Secrets.” | Cần RBAC, credentials isolation, PSA, NetworkPolicy và runtime hardening. |
| “Restricted Pod Security Admission là cách ly VM.” | PSA giảm đặc quyền Pod; không thay node/cluster isolation cho code có rủi ro cao. |
| “`ttlSecondsAfterFinished` tự xóa cả Namespace preview.” | TTL controller này chỉ dùng cho Jobs đã hoàn tất, không phải Namespace. |
| “Xóa Namespace bảo đảm không còn hóa đơn cloud.” | PV Retain, snapshots, external DB, DNS và cloud resources có thể còn. |
| “Mọi preview đều dưới quota thì tổng cluster chắc chắn trong ngân sách.” | Hàng trăm namespaces nhỏ vẫn có thể cộng thành chi phí lớn; cần quota theo team/account và TTL. |
| “Gỡ finalizer luôn là cách tốt nhất để xóa namespace kẹt.” | Có thể để lại resources/dữ liệu, phải điều tra finalizer owner và controller. |
| “Khi `exceeded quota` chỉ cần tăng quota cho xong.” | Phải kiểm tra usage, lifecycle, requests, SLO, node capacity và phê duyệt ngân sách. |

## 16. Câu hỏi tự kiểm tra

1. Vì sao một Namespace riêng không tự cách ly CPU, memory và mạng?
2. ResourceQuota và LimitRange khác nhau thế nào về phạm vi và tác dụng?
3. `requests.cpu` và `limits.cpu` quota kiểm soát gì? Chúng có trực tiếp giới hạn CPU usage theo thời gian thực không?
4. Với hai Pod mỗi Pod request 100m CPU, quota `requests.cpu=600m`, một Pod mới request 500m có qua quota không? Vì sao?
5. Vì sao một container request thấp nhưng limit cao có thể gây tranh tài nguyên trên node?
6. Hãy phân biệt `pods` quota với một object count quota cho Pod/Job.
7. Vì sao phải đặt cả Pod count, CPU/memory budget và object count quota cho preview?
8. `LimitRange.defaultRequest` và `default` khác nhau ở đâu?
9. Một LimitRange max CPU500m có cho container limit750m đi qua không? Điều này có phụ thuộc tổng namespace CPU quota không?
10. Vì sao default requests/limits từ LimitRange có thể làm Pod bị từ chối bởi ResourceQuota?
11. Khi Pod có init container và sidecar, cách tính effective Pod requests đơn giản hóa có điểm nào cần chú ý?
12. ResourceQuota có tự giảm replicas đang chạy khi giảm `hard.pods` xuống thấp hơn `used.pods` không?
13. Quota còn chỗ nhưng Pod vẫn Pending. Những lý do scheduling/storage nào cần kiểm tra?
14. Deployment `spec.replicas=4` trong namespace quota 3 Pod có thể nhận object Deployment không? Pod creation xảy ra thế nào?
15. Vì sao HPA `maxReplicas` cần phối hợp với ResourceQuota, node capacity và downstream SLO?
16. RollingUpdate `maxSurge=1` cần thêm bao nhiêu Pod slot nếu Deployment có 3 replicas và đang giữ đủ 3 Pods?
17. Container bị OOMKilled hoặc CPU throttling là lỗi admission quota hay runtime? Nên kiểm tra bằng chứng gì?
18. `requests.ephemeral-storage`, `limits.ephemeral-storage` và `requests.storage` khác nhau về loại storage nào?
19. PVC có StorageClass với `Retain` có thể ảnh hưởng cleanup/billing preview thế nào?
20. Quota `services.loadbalancers:0` có đủ để ngăn egress Internet hoặc HTTPRoute/Ingress không?
21. Khi áp NetworkPolicy default-deny, vì sao DNS và mocked service trong sandbox có thể ngừng hoạt động?
22. Cần kiểm tra gì để biết CNI thực sự áp NetworkPolicy thay vì chỉ lưu object?
23. Vì sao untrusted PR code không nên có Kubernetes API token hoặc production cloud credentials?
24. Khi nào nên tách preview sang node pool/cluster riêng thay vì chỉ dùng namespace?
25. Một CronJob tạo Jobs liên tục có thể chạm `count/jobs.batch` như thế nào, và TTL/retention giải quyết phần nào?
26. `ttlSecondsAfterFinished` có tự xóa namespace hay PVC của Job không?
27. Một preview cần những labels/annotations/owner và thông tin expiry nào để cleanup an toàn?
28. Vì sao chỉ có quota per namespace vẫn không kiểm soát được tổng số preview của một team?
29. Khi API báo `exceeded quota`, bạn sẽ thu thập những thông tin nào trước khi xin tăng hard limit?
30. Hãy thiết kế một profile ngân sách cho preview 2 replica có rolling update, một Job test ngắn và PVC test, gồm Pod headroom, CPU/memory, TTL và cách kiểm chứng.

## 17. Tài liệu tham khảo và lưu ý phiên bản

Các nguồn chính thức của Kubernetes để đối chiếu với phiên bản cluster:

1. [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): quota compute/storage/object counts, `hard`/`used`, scopes và giới hạn.
2. [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/): defaults, min/max, validation và phạm vi theo namespace.
3. [Kubernetes — Manage Memory, CPU and API Resources](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/quota-memory-cpu-namespace/): các ví dụ quota cho namespace.
4. [Kubernetes — Configure Default Memory Requests and Limits](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/memory-default-namespace/): cách LimitRange default resource fields.
5. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, resource accounting và runtime effects.
6. [Kubernetes — Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage): local storage limits/evictions và các lưu ý đo đạc.
7. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): default-deny, namespace/podSelectors, policy union và CNI enforcement.
8. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit theo namespace.
9. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): quản trị quyền tạo workload/Namespace/ResourceQuota và ServiceAccount.
10. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): replicas, RollingUpdate/maxSurge và controller reconciliation.
11. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): interactions với replica scale và resource requests.
12. [Kubernetes — TTL-after-finished](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/): TTL controller cho Job, không phải Namespace.
13. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC lifecycle và reclaim policy.
14. [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): phạm vi tài nguyên và cách tổ chức môi trường.
15. [Kubernetes — Pod Priority and Preemption](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/): PriorityClass và scheduling, không phải bypass quota.
16. [Kubernetes — API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/): bảo vệ API server dưới tải nhiều clients.

**Giới hạn:** một số quota keys (object counts cho CRD, scopes theo PriorityClass/StorageClass, ephemeral storage accounting), defaults và tính năng per-Pod resource có thể khác theo **Kubernetes minor, admission configuration, API extensions, CNI/CSI và cloud provider**. Vì vậy cần server-side dry-run, kiểm tra `kubectl describe`/Events và chính sách cluster thực trước khi áp sản phẩm. Các manifests và lệnh trong bài là **kịch bản đào tạo dành cho namespace sandbox cô lập**, không phải cấu hình áp dụng trực tiếp cho production. Chưa thực hiện vòng Content QA chuyên môn riêng.

**Ghi nhớ:** muốn kiểm soát preview, sandbox và workload ngoài kiểm soát, hãy áp **nhiều lớp giới hạn**: ResourceQuota cho **tổng ngân sách** theo namespace; LimitRange và container requests/limits cho **từng đơn vị**; RBAC/Pod Security/NetworkPolicy cho **quyền và kết nối**; node pool/cloud budgets cho **năng lực và chi phí tổng**; và preview lifecycle/TTL workflow cho **dọn tài nguyên đúng hạn**. Thành công không chỉ là API báo `exceeded quota`, mà còn là workload hợp lệ vẫn rollout/scale được, workload lạm dụng không lan ảnh hưởng, và không để lại chi phí hoặc dữ liệu mồ côi khi môi trường tạm kết thúc.
