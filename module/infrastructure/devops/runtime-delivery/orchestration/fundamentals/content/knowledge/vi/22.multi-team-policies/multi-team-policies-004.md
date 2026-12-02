# Ngăn một nhóm chiếm hết tài nguyên hoặc gây ảnh hưởng nhóm khác

Khi nhiều đội cùng sử dụng một Kubernetes cluster, một workload có thể ảnh hưởng đến workload của đội khác dù chúng chạy trong namespace riêng. Một nhóm có thể tạo quá nhiều Pod, yêu cầu lượng CPU/memory vượt khả năng cluster, chiếm hết PersistentVolume, tạo nhiều LoadBalancer hoặc làm nghẽn network và dịch vụ dùng chung. Khi đó, các ứng dụng không liên quan có thể bị `Pending`, tăng độ trễ hoặc mất khả năng phục vụ.

Kubernetes cung cấp nhiều cơ chế để kiểm soát việc sử dụng tài nguyên và tách quyền giữa các nhóm: Namespace, ResourceQuota, LimitRange, requests/limits, PriorityClass, scheduling constraints, NetworkPolicy, RBAC và Pod Security Admission. Các cơ chế này giải quyết những lớp vấn đề khác nhau. Namespace tổ chức và phân vùng object; quota đặt giới hạn tiêu thụ được khai báo; requests/limits điều khiển lập lịch và mức sử dụng container; policy kiểm soát truy cập và luồng mạng. Muốn có tính công bằng, cần kết hợp các cơ chế đó với capacity planning, quan sát và quy trình quản trị rõ ràng.

## Hiểu rủi ro noisy neighbor trong cluster dùng chung

Noisy neighbor là tình huống một workload sử dụng quá nhiều tài nguyên hoặc tạo quá nhiều hoạt động, làm giảm chất lượng dịch vụ của workload khác trên cùng hạ tầng. Nguyên nhân có thể là tải tăng đột biến, cấu hình sai, vòng lặp retry, memory leak, batch job chạy đồng thời, autoscaler không giới hạn hoặc một nhóm triển khai quá nhiều tài nguyên.

Các tài nguyên và dịch vụ dễ bị tranh chấp gồm:

| Tài nguyên/dịch vụ | Cách một nhóm có thể gây ảnh hưởng | Biểu hiện ở nhóm khác |
|---|---|---|
| CPU | Tạo nhiều Pod, đặt request/limit không phù hợp hoặc chạy batch CPU-bound. | CPU throttling, latency tăng, xử lý chậm. |
| Memory | Dùng memory vượt dự kiến, tạo cache lớn hoặc để memory leak. | Node memory pressure, Pod bị OOMKilled hoặc eviction. |
| Disk và ephemeral storage | Ghi log, temporary file hoặc `emptyDir` không giới hạn. | Disk pressure, Pod bị eviction, node không thể tạo container mới. |
| Persistent storage | Tạo quá nhiều PVC hoặc yêu cầu volume dung lượng lớn. | Hết quota/storage capacity, PVC không được provision hoặc attach. |
| Pod/IP/LoadBalancer | Tạo quá nhiều Pod, Service hoặc LoadBalancer. | Cạn IP subnet, giới hạn provider hoặc quota API. |
| Network | Tạo nhiều kết nối, retry storm, truyền dữ liệu lớn hoặc scan mạng. | Băng thông, NAT, conntrack hoặc proxy bị quá tải. |
| API server/control plane | Tạo nhiều object, watch hoặc request liên tục. | API latency tăng, controller chậm, rollout và scheduling trễ. |
| Dịch vụ dùng chung | Mở quá nhiều database connection hoặc gọi API bên ngoài quá mức. | Database, broker hoặc SaaS bị quá tải, nhiều ứng dụng cùng lỗi. |

Một namespace riêng không tự cô lập CPU, memory, disk, network hay node. Nếu các nhóm dùng chung node pool, CNI, CSI, ingress, DNS và database, chúng vẫn có thể ảnh hưởng lẫn nhau. Cần xác định lớp tài nguyên nào phải giới hạn và cơ chế nào thực sự kiểm soát được lớp đó.

## Xây dựng ranh giới tenancy bằng Namespace

Namespace tạo phạm vi tên cho phần lớn Kubernetes object và là đơn vị thường dùng để phân quyền, áp dụng quota và policy. Một mô hình phổ biến là cấp namespace theo team, môi trường hoặc workload boundary.

Ví dụ:

```text
cluster-production
├── team-orders
│   ├── orders-api
│   └── orders-worker
├── team-catalog
│   ├── catalog-api
│   └── catalog-indexer
└── team-platform
    ├── ingress-system
    └── observability
```

Namespace giúp đội vận hành áp dụng ResourceQuota, LimitRange, RBAC, NetworkPolicy và Pod Security labels theo từng nhóm. Tuy nhiên, namespace không phải ranh giới bảo mật tuyệt đối: một người có quyền cluster-wide vẫn có thể truy cập nhiều namespace; Pod có thể giao tiếp mạng nếu không có NetworkPolicy phù hợp; node, kernel, CNI và control plane vẫn là hạ tầng dùng chung.

Khi chọn ranh giới namespace, nên cân nhắc:

- Đội nào sở hữu workload và chịu trách nhiệm chi phí/SLO?
- Các workload có cần chia sẻ Secret, ServiceAccount hoặc policy không?
- Có cần giới hạn riêng số Pod, PVC, Service và tài nguyên không?
- Có yêu cầu tách môi trường production/non-production không?
- Các workload có cùng mức độ tin cậy và quyền truy cập node không?
- Khi một team bị sự cố, phạm vi ảnh hưởng cần giới hạn đến đâu?

Không nên tạo một namespace duy nhất cho tất cả team chỉ vì dễ quản lý. Ngược lại, tạo quá nhiều namespace cho từng Pod hoặc thành phần rất nhỏ có thể làm policy và vận hành phức tạp. Chọn boundary theo owner, trust level và vòng đời triển khai.

## ResourceQuota: đặt trần tài nguyên theo namespace

ResourceQuota giới hạn tổng lượng tài nguyên được yêu cầu hoặc số object trong một namespace. API server kiểm tra quota khi tạo hoặc cập nhật object có liên quan. Nếu thao tác làm vượt quota, request bị từ chối và Kubernetes trả lỗi quota exceeded.

Các loại quota thường dùng:

- Tổng CPU và memory requests/limits.
- Tổng ephemeral-storage requests/limits.
- Tổng dung lượng storage được yêu cầu và số PersistentVolumeClaim.
- Số Pod, Service, Secret, ConfigMap, Job hoặc object khác.
- Số Service loại LoadBalancer hoặc NodePort.
- Tài nguyên mở rộng như GPU nếu cluster và resource name hỗ trợ.

### Ví dụ ResourceQuota cho một team

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-orders-quota
  namespace: team-orders
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 64Gi
    limits.cpu: "40"
    limits.memory: 96Gi
    requests.ephemeral-storage: 50Gi
    limits.ephemeral-storage: 100Gi
    requests.storage: 500Gi
    persistentvolumeclaims: "20"
    pods: "100"
    services: "30"
    services.loadbalancers: "2"
    count/secrets: "100"
    count/configmaps: "100"
```

Quota trên giới hạn tổng requests/limits được khai báo và số object trong namespace `team-orders`. Các con số chỉ là ví dụ; cần căn cứ capacity cluster, mức ưu tiên và nhu cầu thực tế của team. `requests.storage` giới hạn tổng dung lượng PVC được yêu cầu; quota này không đồng nghĩa backend storage đã dành sẵn đúng lượng dung lượng vật lý.

Khi quota có `requests.cpu`, `requests.memory`, `limits.cpu` hoặc `limits.memory`, Pod cần khai báo resource tương ứng hoặc nhận giá trị mặc định từ LimitRange. Nếu không, việc tạo Pod có thể bị từ chối vì quota không thể tính được mức sử dụng. Vì vậy, ResourceQuota thường được triển khai cùng LimitRange.

### Quota theo StorageClass

Nếu cluster có nhiều lớp lưu trữ, có thể giới hạn PVC theo từng StorageClass bằng resource quota có tên lớp lưu trữ:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-orders-storage-quota
  namespace: team-orders
spec:
  hard:
    fast.storageclass.storage.k8s.io/requests.storage: 200Gi
    fast.storageclass.storage.k8s.io/persistentvolumeclaims: "10"
    archive.storageclass.storage.k8s.io/requests.storage: 1Ti
```

Tên `fast` và `archive` phải khớp StorageClass thực tế. Quota giúp giới hạn yêu cầu của một namespace đối với từng lớp storage; nó không thay thế quota hoặc capacity policy ở backend storage provider.

### Quota đếm object

Một nhóm có thể không dùng nhiều CPU nhưng vẫn tạo quá nhiều object khiến control plane hoặc dịch vụ cloud chịu tải. Có thể giới hạn số lượng Pod, PVC, Service, LoadBalancer, Secret, ConfigMap, Job và các object hỗ trợ quota.

Ví dụ `services.loadbalancers: "2"` giới hạn số Service loại LoadBalancer trong namespace. Điều này hữu ích khi mỗi LoadBalancer tạo tài nguyên hoặc chi phí ở cloud provider. Cần kiểm tra danh sách resource hỗ trợ quota của phiên bản Kubernetes đang dùng.

### ResourceQuota không phải reservation

Quota là giới hạn tối đa trong namespace, không phải cam kết namespace sẽ được cấp đủ tài nguyên đó. Nếu ba namespace mỗi namespace có quota 20 CPU nhưng cluster chỉ còn 30 CPU allocatable, cả ba namespace có thể được phép tạo request tổng cộng 60 CPU; một phần Pod sẽ `Pending` vì scheduler không tìm được node phù hợp.

Do đó, cần phân biệt:

- **Quota:** giới hạn lượng tài nguyên một namespace được phép yêu cầu.
- **Request:** lượng tài nguyên scheduler dùng để tính khả năng đặt Pod.
- **Capacity/allocatable:** tài nguyên node có thể cấp cho Pod.
- **Reservation/guarantee:** cơ chế hoặc thiết kế riêng để dành capacity cho workload/nhóm; ResourceQuota đơn thuần không tạo guarantee này.

Nếu cần bảo đảm một team có capacity tối thiểu, phải kết hợp quota với node pool dành riêng, reservation/overprovisioning, priority và kế hoạch capacity. Cũng cần tránh tổng quota được cấp vượt xa capacity nếu các team đều có thể tăng tải đồng thời.

## LimitRange: đặt mặc định và giới hạn cho từng container hoặc PVC

ResourceQuota kiểm soát tổng namespace. LimitRange kiểm soát từng object hoặc container bằng cách đặt giá trị mặc định, minimum và maximum. Nó giúp ngăn một Pod khai báo request quá thấp hoặc limit quá cao so với chính sách nhóm.

Ví dụ:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: team-orders-container-limits
  namespace: team-orders
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
        ephemeral-storage: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
        ephemeral-storage: 2Gi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "4"
        memory: 8Gi
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 200Gi
```

Trong ví dụ, container không khai báo request/limit sẽ nhận giá trị mặc định. Một container yêu cầu CPU hoặc memory thấp hơn `min` hay cao hơn `max` sẽ bị từ chối. PVC nhỏ hơn 1Gi hoặc lớn hơn 200Gi cũng không được chấp nhận trong namespace này.

LimitRange không tự đặt tổng quota cho namespace. Một team vẫn có thể tạo nhiều Pod, mỗi Pod nằm trong giới hạn riêng, cho đến khi ResourceQuota được chạm tới. Vì vậy, hai cơ chế bổ sung cho nhau.

Giá trị default phải phù hợp nhiều loại workload trong namespace. Nếu một namespace chứa API nhỏ, batch job lớn và database, một bộ default chung có thể không phù hợp. Có thể tách namespace theo workload class hoặc yêu cầu mỗi workload khai báo resource rõ ràng rồi dùng LimitRange để đặt min/max và fallback an toàn.

## Requests, limits và QoS: kiểm soát tranh chấp CPU/memory

Kubernetes dùng requests và limits để lập lịch, giới hạn và xử lý áp lực tài nguyên:

- **CPU request:** lượng CPU scheduler tính khi đặt Pod; CPU có thể được chia sẻ theo mức request khi node bận.
- **CPU limit:** mức CPU tối đa container được sử dụng theo cơ chế quota của runtime/kernel; container có thể bị throttling khi vượt.
- **Memory request:** lượng memory scheduler dùng để tính khả năng đặt Pod; không phải lúc nào cũng là mức tiêu thụ tối đa.
- **Memory limit:** ngưỡng memory cgroup; container có thể bị OOM kill khi vượt.

Ví dụ:

```yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "2"
    memory: 1Gi
```

Container được scheduler tính 0,5 CPU và 512Mi memory, nhưng khi node còn capacity, nó có thể dùng CPU cao hơn request đến tối đa 2 CPU và memory đến 1Gi. Nếu đặt CPU limit quá thấp, ứng dụng có thể bị throttling và latency tăng. Nếu đặt memory request quá thấp, scheduler có thể xếp quá nhiều Pod lên node; nếu memory limit quá thấp, container có thể bị OOM kill.

### QoS class

Kubernetes phân loại Pod thành Guaranteed, Burstable hoặc BestEffort dựa trên requests/limits của các container:

| QoS class | Điều kiện khái quát | Đặc điểm |
|---|---|---|
| Guaranteed | Mọi container có CPU và memory request/limit, và request bằng limit cho từng tài nguyên tương ứng. | Ưu tiên bảo vệ cao hơn trong một số tình huống node pressure; ít linh hoạt khi burst. |
| Burstable | Pod có ít nhất một request/limit nhưng không thỏa Guaranteed. | Có thể burst trên request nếu capacity còn; hành vi khi pressure phụ thuộc mức sử dụng và cấu hình node. |
| BestEffort | Không container nào khai báo CPU hoặc memory request/limit. | Không có request tài nguyên; dễ bị ảnh hưởng khi node chịu pressure. |

Không nên đặt mọi workload thành Guaranteed chỉ để tránh bị eviction. Điều đó có thể giảm khả năng chia sẻ và làm scheduler khó đặt Pod. Cần chọn requests/limits theo đặc tính workload và SLO.

## Kiểm soát ephemeral storage và log

Disk cục bộ trên node được dùng cho writable container layer, container log và `emptyDir`. Nếu một Pod ghi log hoặc temporary file không giới hạn, node có thể rơi vào `DiskPressure`, ảnh hưởng Pod khác và kubelet.

Có thể khai báo request/limit ephemeral storage:

```yaml
resources:
  requests:
    ephemeral-storage: 1Gi
  limits:
    ephemeral-storage: 4Gi
```

ResourceQuota có thể giới hạn tổng `requests.ephemeral-storage` và `limits.ephemeral-storage` theo namespace. Kubelet có thể evict Pod khi vượt limit hoặc khi node thiếu dung lượng theo chính sách eviction. Cách đo và enforcement phụ thuộc cấu hình filesystem/node; cần kiểm tra container log, writable layer và `emptyDir`.

Đặt `emptyDir.sizeLimit` giúp giới hạn dung lượng volume tạm:

```yaml
volumes:
  - name: work
    emptyDir:
      sizeLimit: 2Gi
```

`sizeLimit` không thay thế ephemeral-storage request/limit và không bảo đảm node luôn có đủ dung lượng. Cần kết hợp log rotation, retention, quota và cảnh báo disk usage.

## Scheduling và tách node pool cho workload khác mức độ tin cậy

Quota và requests giới hạn nhu cầu, nhưng không bảo đảm các nhóm không tranh chấp cùng node. Với workload cần cách ly mạnh hơn, có thể dùng node pool riêng và scheduling constraints:

- Node label và `nodeSelector`/`nodeAffinity` để chọn pool.
- Taint để ngăn workload không phù hợp chạy lên node chuyên dụng.
- Toleration chỉ cấp cho Pod được phép dùng pool.
- Pod topology spread/anti-affinity để phân bố replica.
- PriorityClass cho workload quan trọng theo chính sách chung.

Ví dụ node pool dành cho batch:

```bash
kubectl label node worker-batch-01 workload-pool=batch
kubectl taint node worker-batch-01 dedicated=batch:NoSchedule
```

Pod batch được phép dùng node pool đó:

```yaml
spec:
  nodeSelector:
    workload-pool: batch
  tolerations:
    - key: dedicated
      operator: Equal
      value: batch
      effect: NoSchedule
```

Toleration không buộc Pod lên node batch; nodeSelector mới giới hạn node có label tương ứng. Ngược lại, nodeSelector không bỏ qua taint. Cần cả hai khi muốn dành node pool cho workload đã được phê duyệt.

Node pool riêng có thể giảm noisy neighbor giữa các nhóm, nhưng làm capacity bị phân mảnh. Một pool rảnh không tự động giúp Pod ở pool khác chạy được nếu affinity/taint ngăn di chuyển. Cần chọn mức tách biệt theo yêu cầu isolation, hiệu suất, chi phí và khả năng autoscale.

### PriorityClass và preemption

PriorityClass gán độ ưu tiên cho Pod. Khi scheduler không tìm được chỗ cho Pod ưu tiên cao, cơ chế preemption có thể evict Pod ưu tiên thấp hơn để giải phóng tài nguyên nếu việc đó giúp Pod mới được lập lịch.

Ví dụ:

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: platform-critical
value: 100000
globalDefault: false
description: "Dành cho workload nền tảng thiết yếu đã được phê duyệt"
```

Pod tham chiếu:

```yaml
spec:
  priorityClassName: platform-critical
```

PriorityClass là tài nguyên cluster-scoped. Không nên cho mọi team tự tạo hoặc sử dụng priority cao tùy ý; một team có thể làm Pod khác bị preempt và gây gián đoạn. Dùng RBAC/admission policy để giới hạn các class được phép. `preemptionPolicy: Never` có thể cho Pod ưu tiên cao chờ capacity mà không preempt Pod khác.

Preemption không tạo thêm tài nguyên và không bảo đảm Pod được chạy nếu node vẫn không đáp ứng affinity, taint, volume hoặc resource requests. PDB có thể được scheduler cân nhắc khi chọn victim, nhưng không nên xem PDB là bảo đảm tuyệt đối chống preemption trong mọi trường hợp.

## Giới hạn ảnh hưởng qua NetworkPolicy

ResourceQuota không giới hạn lưu lượng mạng. NetworkPolicy giúp kiểm soát Pod nào được phép giao tiếp với Pod nào ở lớp L3/L4 nếu CNI hỗ trợ enforcement. Với cluster nhiều team, có thể mặc định chặn ingress/egress rồi mở đúng luồng cần thiết.

Ví dụ default-deny ingress và egress trong namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Policy trên chọn mọi Pod trong namespace và chặn ingress/egress theo mô hình NetworkPolicy khi CNI hỗ trợ. Sau khi áp dụng, cần thêm rule cho DNS, Service nội bộ, telemetry và dependency được phê duyệt; nếu quên DNS, ứng dụng có thể không phân giải được tên.

Ví dụ cho phép Pod của team-orders truy cập DNS qua UDP/TCP 53:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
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
```

Label Pod DNS có thể khác theo bản phân phối cluster; hãy kiểm tra label thực tế. Nếu cluster dùng NodeLocal DNSCache hoặc DNS endpoint khác, rule cần phản ánh đường DNS thực tế.

NetworkPolicy có semantics additive: các rule cho phép từ mọi policy áp dụng được hợp lại. Một policy allow không ghi đè policy deny theo thứ tự vì NetworkPolicy chuẩn không có thứ tự ưu tiên như firewall rule truyền thống. Cần thiết kế tập policy thống nhất và xác minh CNI thực thi đúng.

NetworkPolicy không phải bộ giới hạn băng thông hoặc request rate. Để ngăn một nhóm chiếm hết network/NAT/API quota, có thể cần egress gateway, service mesh rate limit, CNI bandwidth controls, proxy quota hoặc giới hạn ở dịch vụ đích.

## RBAC: giới hạn quyền của từng nhóm

Một team chỉ nên quản lý object trong namespace của mình, trừ các thao tác được phê duyệt. Role và RoleBinding giới hạn quyền theo namespace; ClusterRole/ClusterRoleBinding có phạm vi rộng hơn và cần được quản trị tập trung.

Ví dụ Role cho developer quản lý Deployment, Pod và Service trong namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: team-developer
  namespace: team-orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch", "create", "update", "patch"]
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
```

Gắn Role với nhóm người dùng hoặc ServiceAccount qua RoleBinding. Không cấp quyền `get/list/watch` Secret rộng nếu team không cần; không cấp quyền tạo ClusterRole, sửa Namespace, thay ResourceQuota hoặc xóa NetworkPolicy cho developer thông thường.

RBAC không giới hạn tài nguyên runtime. Nó ngăn người dùng sửa object ngoài phạm vi, còn ResourceQuota/LimitRange kiểm soát lượng tài nguyên mà object được phép yêu cầu. Cần cả hai để tránh một team vừa tiêu thụ quá mức vừa tự nới giới hạn của mình.

## Pod Security Admission và giới hạn quyền ở node

Trong cluster dùng chung, Pod chạy privileged hoặc mount host filesystem có thể ảnh hưởng node và workload khác. Pod Security Admission (PSA) cho phép áp dụng các mức `privileged`, `baseline` và `restricted` theo namespace.

Ví dụ gắn nhãn namespace để áp dụng mức restricted:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-orders
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Mức restricted yêu cầu cấu hình Pod chặt chẽ hơn, ví dụ chạy non-root, hạn chế privilege escalation, capabilities và volume type theo chuẩn Pod Security. Cần kiểm tra phiên bản Kubernetes và workload hiện có trước khi bật enforce; có thể dùng audit/warn để phát hiện vi phạm trước khi chặn.

PSA không giới hạn CPU/memory, không thay thế NetworkPolicy và không bảo vệ mọi lỗ hổng kernel/runtime. Với workload cần host access như CNI/CSI hoặc node agent, nên đặt trong namespace riêng, giới hạn owner và policy ngoại lệ có kiểm soát.

## Kiểm soát quota của dịch vụ dùng chung bên ngoài namespace

Một team có thể tuân thủ CPU/memory quota nhưng vẫn làm quá tải database, broker hoặc API dùng chung. ResourceQuota không biết một Pod mở bao nhiêu connection đến database hay gửi bao nhiêu request đến SaaS.

Các biện pháp bổ sung:

- Giới hạn connection pool theo Pod và tính tổng theo số replica tối đa.
- Dùng rate limit/concurrency limit theo team hoặc tenant tại gateway/service mesh.
- Đặt quota và credential riêng cho từng team ở database, broker hoặc provider.
- Dùng queue có giới hạn, backpressure và dead-letter policy.
- Áp dụng timeout, retry budget, exponential backoff và jitter để tránh retry storm.
- Tách worker/batch workload khỏi API latency-sensitive nếu cần.
- Theo dõi quota provider, NAT connection, database connection và broker partition.

Ví dụ, nếu một Pod mở tối đa 30 database connection và HPA có thể tăng đến 20 replica, workload có thể tạo đến 600 connection. Nếu database chỉ cho phép 500 connection cho toàn ứng dụng, cần giới hạn pool hoặc replica để không ảnh hưởng client khác. Tính toán phải bao gồm rolling update, surge Pod, worker và kết nối quản trị.

## Phối hợp HPA với quota và capacity

HPA có thể tăng replica theo CPU, memory hoặc custom metric. Nếu namespace đã dùng hết ResourceQuota, ReplicaSet không thể tạo thêm Pod dù HPA mong muốn scale up. Nếu quota còn nhưng cluster không có node phù hợp, Pod vẫn `Pending`.

Khi thiết kế HPA, cần:

- Bảo đảm quota đủ cho `maxReplicas` và số Pod tạm thời trong rollout nếu cần.
- Tính requests của mỗi Pod nhân với replica tối đa.
- Tính cả sidecar, init container và Pod overhead theo quy tắc scheduler.
- Giữ headroom cho surge, job và workload nền tảng.
- Theo dõi HPA condition, ReplicaSet events, quota usage và scheduler events.
- Không đặt `maxReplicas` cao hơn khả năng database/broker/API downstream.

Ví dụ workload có request 500m CPU và 512Mi memory, HPA max 20 replica sẽ cần khoảng 10 CPU request và 10Gi memory request cho 20 Pod, chưa tính sidecar, init container, DaemonSet và Pod overhead. Namespace quota phải đủ; cluster cũng cần allocatable capacity ở các node phù hợp.

Nếu HPA scale không đạt, kiểm tra theo thứ tự: HPA metric và desired replicas; ResourceQuota; ReplicaSet events; Pod Pending reason; node pool/autoscaler; dependency downstream. Không nên tăng quota hoặc node count ngay nếu nguyên nhân thực tế là metric sai hoặc dependency đã quá tải.

## Chính sách công bằng và phân bổ ngân sách cho team

Kubernetes ResourceQuota cung cấp hard limit theo namespace, nhưng không tự thực hiện mô hình fair-share hoàn chỉnh giữa các nhóm. Một namespace có quota lớn có thể ít dùng trong khi namespace khác cần capacity; quota không tự chuyển phần dư sang nhóm khác hoặc đảm bảo mỗi team luôn nhận được một tỷ lệ CPU.

Một mô hình quản trị có thể kết hợp:

1. **Base allocation:** ngân sách requests tối thiểu dựa trên mức dịch vụ và nhu cầu đã thống nhất.
2. **Burst allowance:** giới hạn bổ sung để team xử lý tải đột biến khi cluster còn capacity.
3. **Hard ceiling:** ResourceQuota chặn mức yêu cầu vượt ngân sách tối đa.
4. **Node pool hoặc reservation:** dành capacity cho workload có SLO hoặc trust boundary riêng.
5. **Priority policy:** bảo vệ workload nền tảng và dịch vụ thiết yếu khi thiếu capacity.
6. **Usage reporting:** đo request, usage, peak, idle capacity và chi phí theo team/namespace.
7. **Review cycle:** điều chỉnh ngân sách theo mức sử dụng và kế hoạch tăng trưởng.

Không nên nhầm quota với fair scheduling. Scheduler mặc định tìm node phù hợp cho từng Pod; nó không tự đảm bảo các namespace nhận phần CPU công bằng theo tỷ lệ. Nếu cần queue fairness hoặc weighted sharing ở cấp workload, cần cơ chế bổ sung như scheduler plugin, batch scheduler hoặc nền tảng quản lý workload chuyên biệt.

## Thiết kế policy theo mức độ tin cậy và loại workload

Không phải mọi team cần cùng mức cô lập. Có thể phân loại workload:

| Workload class | Cách quản lý gợi ý | Lý do |
|---|---|---|
| Production API | Namespace riêng, quota/LimitRange, NetworkPolicy, PSA restricted, priority theo phê duyệt. | Bảo vệ latency và giới hạn ảnh hưởng. |
| Batch/analytics | Quota riêng, node pool batch, concurrency limit, priority thấp hơn API. | Batch có thể tiêu thụ CPU/memory trong thời gian dài. |
| Platform agents | Namespace nền tảng, RBAC/priority chặt, node selector/toleration. | Thành phần cần thiết cho cluster nhưng có quyền node đặc biệt. |
| Development/test | Quota nhỏ, TTL/cleanup, hạn chế LoadBalancer và storage class đắt tiền. | Ngăn tài nguyên thử nghiệm tồn tại hoặc tăng vô hạn. |
| Untrusted workload | Node pool hoặc cluster riêng nếu threat model yêu cầu, PSA/NetworkPolicy nghiêm ngặt. | Namespace không phải security boundary mạnh trước workload có rủi ro cao. |

Nếu workload không tin cậy cần cách ly kernel, runtime hoặc dữ liệu mạnh hơn, cân nhắc sandboxed runtime, dedicated node hoặc cluster riêng. Các cơ chế namespace và NetworkPolicy không thay thế ranh giới bảo mật phần cứng/cluster khi threat model yêu cầu.

## Ví dụ bộ chính sách cho một team

Một namespace team thường cần nhiều policy cùng lúc. Mẫu dưới đây minh họa cấu trúc, cần điều chỉnh theo cluster và workload thực tế:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-catalog
  labels:
    owner: team-catalog
    environment: production
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-catalog-quota
  namespace: team-catalog
spec:
  hard:
    requests.cpu: "12"
    requests.memory: 48Gi
    limits.cpu: "24"
    limits.memory: 72Gi
    requests.storage: 300Gi
    persistentvolumeclaims: "12"
    pods: "60"
    services.loadbalancers: "1"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: team-catalog-defaults
  namespace: team-catalog
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 1Gi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "4"
        memory: 8Gi
```

Mẫu này mới kiểm soát một phần tài nguyên và bảo mật. Cần bổ sung NetworkPolicy, RBAC, node scheduling, quota storage class và policy admission phù hợp. Giá trị quota phải được phân bổ dựa trên capacity thực, không sao chép nguyên mẫu sang mọi namespace.

## Triển khai policy mà không làm gián đoạn workload

Áp dụng quota hoặc policy quá chặt ngay lập tức có thể làm các lần deploy tiếp theo bị từ chối. Cần triển khai theo từng bước:

1. Kiểm kê workload, requests/limits, PVC, Service và object hiện tại theo namespace.
2. Đo usage và peak trong khoảng thời gian đại diện; xác định nhu cầu batch và rollout surge.
3. Thống nhất owner, base allocation, burst và hard ceiling với từng team.
4. Áp dụng LimitRange và quota ở mức ban đầu phù hợp; kiểm tra object hiện tại và khả năng tạo Pod mới.
5. Bật audit/warn cho Pod Security và NetworkPolicy trước khi enforce nếu cần migration.
6. Kiểm tra HPA maxReplicas, Deployment maxSurge, Job parallelism và PVC expansion.
7. Thử tạo workload vượt quota có kiểm soát để xác nhận API server từ chối đúng.
8. Kiểm tra workload hợp lệ vẫn schedule và nhận traffic.
9. Theo dõi quota usage, Pending Pod, eviction, throttling và lỗi admission.
10. Điều chỉnh theo dữ liệu và ghi nhận ngoại lệ có owner, lý do và ngày hết hạn.

Không giảm quota xuống dưới mức đang sử dụng mà không có kế hoạch xử lý. Quota mới có thể ngăn object mới hoặc thay đổi làm tăng usage; các object đang tồn tại không nhất thiết bị xóa ngay chỉ vì quota được hạ. Cần xác minh hành vi admission và controller trong phiên bản cluster cụ thể.

## Quan sát và phân bổ chi phí theo team

Muốn ngăn một nhóm chiếm tài nguyên, cần đo cả yêu cầu khai báo lẫn mức sử dụng thực tế. Hai số liệu này trả lời câu hỏi khác nhau:

- Requests cho biết scheduler đã tính bao nhiêu capacity cho Pod.
- Usage cho biết workload đang tiêu thụ bao nhiêu tại thời điểm đo.
- Limits cho biết mức tối đa được khai báo cho container.
- Quota usage cho biết namespace còn bao nhiêu ngân sách theo hard limit.

Các tín hiệu cần theo dõi:

| Metric/sự kiện | Ý nghĩa |
|---|---|
| CPU/memory requests theo namespace | Mức capacity đã yêu cầu và được scheduler tính. |
| CPU/memory usage và throttling | Mức sử dụng thực tế và dấu hiệu CPU limit quá chặt. |
| OOMKilled và Pod eviction | Memory/disk pressure hoặc limit không phù hợp. |
| ResourceQuota usage/hard | Ngân sách còn lại theo từng loại tài nguyên. |
| Pod Pending và FailedScheduling | Thiếu capacity hoặc ràng buộc scheduling không phù hợp. |
| PVC usage và storage capacity | Mức sử dụng storage và nguy cơ hết dung lượng. |
| Network throughput, conntrack, NAT connections | Áp lực lên đường mạng dùng chung. |
| API request rate và object count | Tác động lên control plane. |
| Database connections, queue depth, provider 429 | Tranh chấp ở dependency dùng chung. |

Gắn label owner/team/environment vào namespace và workload để tổng hợp usage. Không dùng label tùy ý có cardinality cao làm metric label. Báo cáo chargeback/showback nên phân biệt request capacity, usage thực tế, chi phí node nhàn rỗi và chi phí dịch vụ dùng chung.

## Chẩn đoán khi một nhóm làm ảnh hưởng nhóm khác

Khi có phản ánh một ứng dụng chậm sau khi team khác deploy, không nên kết luận ngay rằng team kia đã “chiếm tài nguyên”. Cần xác định tài nguyên hoặc dependency đang bão hòa và đối chiếu thay đổi theo thời gian.

Các lệnh cơ bản:

```bash
# Xem quota và mức sử dụng của namespace
kubectl get resourcequota -n team-orders
kubectl describe resourcequota team-orders-quota -n team-orders

# Xem LimitRange
kubectl describe limitrange -n team-orders

# Xem Pod và node placement
kubectl get pods -n team-orders -o wide

# Xem requests/limits của workload
kubectl describe pod <pod-name> -n team-orders

# Xem resource usage nếu Metrics Server có sẵn
kubectl top pods -n team-orders
kubectl top nodes

# Xem PDB và NetworkPolicy trong namespace
kubectl get pdb,networkpolicy -n team-orders

# Xem sự kiện namespace
kubectl get events -n team-orders --sort-by=.metadata.creationTimestamp
```

Một số dấu hiệu và hướng kiểm tra:

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| Pod mới bị từ chối khi tạo | ResourceQuota, LimitRange, admission policy và lỗi API. |
| Pod `Pending` với `Insufficient cpu/memory` | Requests, allocatable, node pool, taint/affinity và capacity. |
| Pod `OOMKilled` | Memory usage, memory limit, request, node pressure và leak. |
| CPU throttling cao | CPU limit, usage, latency và khả năng tăng request/limit. |
| PVC không tạo được | Storage quota, StorageClass, provider quota và capacity. |
| Service không kết nối được | NetworkPolicy, DNS, CNI, endpoint và egress rule. |
| Database chậm dù Pod CPU thấp | Connection pool, query, DB saturation, network latency và quota theo team. |
| Node `DiskPressure` | Container logs, writable layer, `emptyDir`, image cache và ephemeral storage. |

`kubectl top` cần Metrics Server hoặc nguồn metric tương thích và chỉ cung cấp ảnh chụp usage hiện tại. Để điều tra peak hoặc tương quan giữa team, cần hệ thống metrics có lịch sử.

## Runbook xử lý noisy neighbor

Khi một team gây ảnh hưởng đến workload khác:

1. Xác định node, namespace, workload và dependency dùng chung đang bão hòa.
2. So sánh usage, requests, limits, quota và số replica trước/sau thời điểm sự cố.
3. Kiểm tra rollout, HPA, Job/CronJob, retry storm, memory leak và log growth.
4. Xác định ảnh hưởng nằm ở CPU, memory, disk, storage, network, API server hay dependency ngoài cluster.
5. Áp dụng giới hạn tạm thời theo runbook: giảm concurrency/parallelism, dừng batch, giới hạn replica hoặc rate limit.
6. Nếu cần, điều chỉnh ResourceQuota/LimitRange hoặc chuyển workload sang node pool phù hợp theo quy trình phê duyệt.
7. Bảo vệ workload critical bằng priority/capacity policy đã định trước; tránh tự ý nâng priority trong lúc sự cố.
8. Xác minh workload bị ảnh hưởng phục hồi latency/error rate và Pod không còn Pending/evicted.
9. Ghi nhận nguyên nhân, owner, mức tài nguyên và hành động phòng ngừa.
10. Cập nhật quota, alert và ngân sách team sau khi có số liệu đầy đủ.

Không nên chỉ tăng node count nếu nguyên nhân là database quota, NAT, API rate limit hoặc một Pod có retry không giới hạn. Thêm node có thể tăng số replica và làm tải downstream lớn hơn. Hãy xác định bottleneck trước khi scale.

## Các sai lầm thường gặp

- Cho rằng namespace tự cô lập CPU, memory, disk và network.
- Dùng ResourceQuota như thể nó dành sẵn capacity cho namespace.
- Chỉ đặt quota tổng mà không có LimitRange, khiến từng container có cấu hình bất thường.
- Đặt request quá thấp để “nhét” nhiều Pod lên node, gây contention.
- Đặt CPU limit quá thấp làm latency tăng do throttling.
- Không giới hạn ephemeral storage và log, dẫn đến DiskPressure.
- Cho mọi team tự chọn PriorityClass cao và preempt workload khác.
- Dùng node pool riêng nhưng không tính capacity phân mảnh và autoscaling.
- Bật default-deny NetworkPolicy mà quên DNS hoặc dependency bắt buộc.
- Coi NetworkPolicy là rate limiter hoặc băng thông quota.
- Chỉ giới hạn tài nguyên Kubernetes mà quên quota database, broker, NAT và SaaS.
- Đặt HPA maxReplicas cao hơn quota hoặc capacity downstream.
- Hạ quota dưới mức đang dùng mà không lập kế hoạch chuyển đổi.
- Không gắn owner/team label và không đo usage lịch sử.

## Ghi nhớ

Trong cluster nhiều nhóm, Namespace tạo ranh giới quản trị; ResourceQuota đặt trần tổng tài nguyên và object; LimitRange đặt mặc định/min/max cho từng container hoặc PVC; requests/limits điều khiển scheduling và mức sử dụng; PriorityClass, taint/affinity và node pool giúp quản lý mức ưu tiên và vị trí chạy. NetworkPolicy, RBAC và Pod Security Admission giảm ảnh hưởng qua mạng, quyền API và quyền truy cập node.

Không cơ chế đơn lẻ nào bảo đảm công bằng hoặc cách ly tuyệt đối. ResourceQuota không phải reservation, NetworkPolicy không giới hạn băng thông, PDB không điều khiển mọi loại scale-down và namespace không thay thế cluster boundary khi workload không đáng tin cậy. Cần phân bổ ngân sách dựa trên capacity, kiểm soát burst, đặt giới hạn cho dịch vụ dùng chung, đo usage theo owner và có runbook xử lý noisy neighbor. Chính sách tốt phải bảo vệ workload quan trọng mà vẫn cho phép team sử dụng phần capacity còn lại một cách có kiểm soát.
