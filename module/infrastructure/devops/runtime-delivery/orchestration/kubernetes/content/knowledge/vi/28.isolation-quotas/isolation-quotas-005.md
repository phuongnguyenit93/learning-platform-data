# Ngăn ảnh hưởng từ nhóm dùng tài nguyên chung ngoài phạm vi quota tính toán

> **Chương:** Cách ly và hạn mức  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Trọng tâm:** Ngăn hiện tượng *noisy neighbor* giữa nhóm/tenant sử dụng chung cluster Kubernetes khi ảnh hưởng nằm **ngoài CPU và RAM**: mạng, DNS, lưu trữ/I/O, API server, log và metrics, registry, cơ sở dữ liệu, queue, dịch vụ đầu ra và các tài nguyên hạ tầng khác. Kết hợp ResourceQuota, LimitRange, RBAC, Pod Security, NetworkPolicy, node isolation, điều tiết lưu lượng, quan sát và quy trình vận hành an toàn.

Trong một Kubernetes cluster nhiều nhóm sử dụng chung, mỗi nhóm có thể có namespace, CPU requests/limits và memory quota riêng. Nhưng **quota tính toán không đồng nghĩa cách ly hiệu năng toàn hệ thống**. Một nhóm chạy Job ghi log hàng trăm MB mỗi phút có thể làm đầy pipeline log. Một nhóm khác tạo nhiều kết nối đến database dùng chung khiến nhóm còn lại bị timeout. Một Pod có CPU limit thấp vẫn có thể phát nhiều request mạng, tạo hàng nghìn object/watch trên Kubernetes API hoặc gây áp lực IOPS lên ổ đĩa node. Tất cả có thể làm ứng dụng khác mất SLO dù biểu đồ CPU/RAM quota của từng namespace đều “xanh”.

Đây là vấn đề *noisy neighbor*: **một tenant sử dụng tài nguyên hoặc phụ thuộc dùng chung theo cách khiến tenant khác bị ảnh hưởng**. Mục tiêu của bài không phải cách ly mọi nhóm tuyệt đối bằng một flag, mà là:

1. Nhận diện **tài nguyên chia sẻ thật** và đường lan truyền ảnh hưởng.
2. Hiểu ResourceQuota/LimitRange/Kubernetes scheduler **đã giới hạn gì và chưa giới hạn gì**.
3. Chọn cơ chế điều tiết/cách ly phù hợp từng tài nguyên: **rate limits, concurrency caps, storage performance classes, API Priority and Fairness, node pools, network policies, quota của backend, backpressure**.
4. Giữ giới hạn quyền/Blast radius giữa các namespace và workloads, không để nhóm tự vượt “hàng rào” bằng cấu hình Pod.
5. Đo mức tác động theo **SLO của nhóm bị ảnh hưởng**, không chỉ số requests hoặc CPU của nhóm gây tải.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt *resource accounting*, *admission quota*, *scheduler placement*, *runtime isolation* và *fairness*.
2. Giải thích vì sao `ResourceQuota` tính CPU/memory/object counts/storage requests không mặc định bảo đảm **băng thông, IOPS, DNS QPS hoặc latency của API server**.
3. Phân loại tài nguyên chung ở **node, cluster control plane và dịch vụ bên ngoài**.
4. Dùng `ResourceQuota` và `LimitRange` để đặt hàng rào baseline, hiểu requests/limits/QoS và giới hạn của ephemeral storage quota.
5. Thiết kế namespace/tenant boundary bằng RBAC, Pod Security, NetworkPolicy, ServiceAccount và admission controls.
6. Giảm tác động ở **mạng/Ingress/Egress/DNS** bằng rate limiting, connection caps, traffic shaping khi CNI/dataplane hỗ trợ và quan sát đúng lớp.
7. Xử lý **PVC capacity vs IOPS/throughput**, local ephemeral disk, CSI/storage classes và log write amplification.
8. Nhận diện tác động từ Kubernetes API/list-watch storms, webhooks, CRD/object churn và sử dụng **API Priority and Fairness (APF)** theo quản trị platform.
9. Kiểm soát shared backends như DB/cache/queue/object storage/registry bằng tenant-specific budgets, pools và backpressure.
10. Hiểu HPA/node autoscaling có thể **khuếch đại** áp lực lên tài nguyên chung thay vì giải quyết.
11. Xây dựng dashboard, isolation SLO, runbook chẩn đoán noisy neighbor mà không đổ lỗi sai cho nhóm khác.
12. Thực hành lab có giới hạn trong namespace riêng: kiểm kê quota/limits và quan sát hành vi admission mà **không tạo stress lên mạng, API server, storage hoặc nhóm khác**.

## 1. Bài toán nhiều nhóm dùng chung cluster

### 1.1. Không có “một quota bảo vệ tất cả”

Xét một cluster có ba nhóm:

~~~text
Cluster Kubernetes dùng chung
├── namespace team-orders
│   ├── Deployment orders-api
│   └── HPA min=2 max=8
├── namespace team-analytics
│   ├── CronJob batch-report
│   └── Job export-data
└── namespace team-payments
    ├── Deployment payment-api
    └── StatefulSet payment-cache

Cùng dùng:
  - worker nodes, NIC, disk trên node
  - CNI, DNS, Service routing, Ingress/Gateway
  - Kubernetes API server, etcd, admission webhooks
  - logging, tracing, monitoring backends
  - storage backend / CSI / object store
  - database, cache, message broker, external APIs
~~~

Mỗi namespace có quota CPU/memory riêng:

~~~yaml
# Trích đoạn định mức ví dụ, KHÔNG phải policy đầy đủ.
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
~~~

Các giới hạn này **không tự tạo trần** cho:

- Số request HTTP/s đi qua gateway hoặc DB.
- IOPS/throughput của PVC và đĩa node.
- Số truy vấn DNS/s, số kết nối TCP mở.
- Băng thông egress hoặc cloud egress cost.
- Tốc độ log phát sinh/metrics series cardinality.
- QPS tới API server, số watchers/controllers.
- Sức chứa connection pool hoặc queue của dịch vụ dùng chung.

**Một tenant có thể “đúng quota CPU” nhưng “sai quota tác động”** nếu thiếu kiểm soát ở những lớp trên.

### 1.2. Noisy neighbor diễn ra theo đường nào?

~~~mermaid
flowchart TD
    T["Tenant A: workload tạo tải"] --> NODE["Shared worker node\nCPU, memory, disk I/O, NIC"]
    T --> DNS["CoreDNS / DNS cache"]
    T --> API["Kubernetes API server / etcd"]
    T --> GATE["Ingress / Gateway / Egress"]
    T --> STORAGE["CSI / PV / storage backend"]
    T --> OBS["Logs, metrics, tracing pipeline"]
    T --> BACKEND["DB / cache / queue / external API"]
    NODE --> V["Tenant B: latency / errors / Pending"]
    DNS --> V
    API --> V
    GATE --> V
    STORAGE --> V
    OBS --> V
    BACKEND --> V
~~~

Ví dụ: Job xuất báo cáo của nhóm A ghi log cực nhiều. Kubelet/container runtime, log collector DaemonSet và backend log có thể tốn disk/network. Nhóm B không sử dụng thêm CPU quota của A nhưng Pods của B vẫn bị chậm do **cùng node I/O**, gateway hoặc monitoring pipeline.

### 1.3. Ba phạm vi chia sẻ cần phân biệt

| Phạm vi | Ví dụ tài nguyên dùng chung | Hướng kiểm soát |
| --- | --- | --- |
| **Trong một node** | CPU scheduling, memory pressure, ephemeral disk, local disk I/O, NIC, kubelet, container logs | Requests/limits/QoS, node pools, disk classes, runtime limits, placement |
| **Toàn cluster/control plane** | API server, etcd, scheduler, admission webhook, CoreDNS, Ingress/Gateway, logging/monitoring | API Priority and Fairness, quotas counts, rate limits, HA, admission, observability |
| **Ngoài cluster** | DB, Redis, Kafka, object storage, container registry, partner API, cloud egress budgets | Tenant budgets, connection pools, consumer quotas, service-level rate limits và chargeback |

**Namespace là ranh giới tổ chức/API, không phải VM riêng.** Ngay cả khi mọi Pod ở namespace khác nhau, chúng vẫn có thể cùng node hoặc dùng chung backend.

### 1.4. Mục tiêu “cách ly” có nhiều mức

Không phải mọi môi trường cần cách ly vật lý. Một mô hình đánh đổi:

| Mức | Giải pháp thường gặp | Ưu điểm | Rủi ro còn lại |
| --- | --- | --- | --- |
| **Logic** | Namespaces + RBAC + quotas | Rẻ, dễ quản trị | Chia sẻ node/control plane và nhiều backends |
| **Runtime/traffic** | NetworkPolicy + Pod Security + gateway/API limits | Giảm bề mặt ảnh hưởng | I/O/DB/log vẫn chia sẻ nếu không giới hạn |
| **Node pool riêng** | Node affinity/taints + admission kiểm soát placement | Giảm tranh chấp NIC/disk/node | Vẫn chia sẻ API/DNS/logging/backend |
| **Cluster riêng** | Dedicated cluster/control plane | Ranh giới vận hành mạnh hơn | Dịch vụ/cloud backend vẫn có thể chung |
| **Hạ tầng/DB riêng** | Isolated storage, DB tiers, networks | Giảm shared bottleneck | Chi phí và độ phức tạp cao |

Đối với tenant không tin cậy lẫn nhau hoặc workload có yêu cầu pháp lý/nhạy cảm đặc biệt, **namespace alone không phải ranh giới bảo mật đủ mạnh**; có thể cần node/cluster/identity isolation riêng.

## 2. ResourceQuota, LimitRange và điều chúng không bảo đảm

### 2.1. ResourceQuota là hạn mức tổng ở admission

`ResourceQuota` trong một namespace có thể giới hạn **tổng requests/limits** và **số lượng một số loại object**. Khi một API operation làm usage vượt hard quota, admission có thể từ chối request:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-orders
spec:
  hard:
    requests.cpu: "4"
    limits.cpu: "8"
    requests.memory: 8Gi
    limits.memory: 16Gi
    requests.ephemeral-storage: 20Gi
    limits.ephemeral-storage: 40Gi
    pods: "40"
    services: "15"
    configmaps: "100"
    persistentvolumeclaims: "10"
    requests.storage: 100Gi
~~~

**Đây là ví dụ, không phải khuyến nghị áp mức cụ thể cho mọi nhóm.** Các con số phải tính theo tải, mức dự phòng, cluster capacity và loại workloads. Một quota quá thấp có thể khiến Pod thay thế trong rolling update/HPA không được tạo.

`kubectl describe resourcequota` hoặc `kubectl get resourcequota -o yaml` cho biết `used` và `hard`. Nhưng `used` phản ánh những tài nguyên **được quota accounting tính**, không phản ánh mọi nguồn gây nghẽn runtime.

### 2.2. Request, limit và quota không đồng nghĩa nhau

| Khái niệm | Ai sử dụng? | Mục đích | Không đồng nghĩa |
| --- | --- | --- | --- |
| **CPU request** | Scheduler; QoS/accounting, CPU shares theo runtime | Đảm bảo placement/tỷ phần tài nguyên tương đối | CPU usage tối đa |
| **CPU limit** | Kubelet/container runtime (thường CFS quota) | Giới hạn CPU cgroup, có thể throttle | Mạng/IOPS/DB QPS bị giới hạn |
| **Memory request** | Scheduler, eviction prioritization | Placement/dự trữ lập kế hoạch | Memory hard cap |
| **Memory limit** | Runtime/cgroup | Có thể OOMKill khi vượt | Không bảo vệ disk/network |
| **ResourceQuota hard** | Admission/quota controller | Ngăn tổng tài nguyên được khai báo vượt ngân sách namespace | Runtime fairness ngoài những trường được tính |
| **LimitRange** | Admission/namespace | Default/min/max per container/Pod/PVC theo loại | Tổng quota namespace hoặc QoS mạng |

Một request CPU thấp không đồng nghĩa workload dùng ít CPU trong mọi thời điểm; một CPU limit thấp cũng không chặn ứng dụng tạo nhiều network requests khi phần việc chủ yếu **I/O-bound**.

### 2.3. LimitRange cung cấp defaults và ranh giới per-container

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: team-orders
spec:
  limits:
    - type: Container
      min:
        cpu: 25m
        memory: 32Mi
      max:
        cpu: "2"
        memory: 2Gi
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
~~~

Defaults giúp giảm tình trạng thiếu requests/limits, nhất là khi ResourceQuota có `requests.cpu`/`limits.cpu` hoặc HPA CPU utilization cần requests hợp lệ. Tuy nhiên:

- `LimitRange` là các rule cấp admission cho đối tượng, **không tạo ra tài nguyên node**.
- Một Pod có nhiều containers, nhiều Pods hoặc nhiều namespaces vẫn cần tổng budget.
- Defaults có thể khác explicit specs và phải kiểm tra manifests đã được defaulting.
- Điều kiện min/max hoặc defaultRequest/limit có thể từ chối workload không tương thích.
- LimitRange không hạn chế số request tới DB, network bandwidth hay số dòng log.

### 2.4. Pod QoS không phải QoS cho mọi tài nguyên

Kubernetes thường phân loại Pod QoS thành **Guaranteed**, **Burstable** và **BestEffort** theo cấu hình CPU/memory requests/limits. QoS ảnh hưởng đến việc xử lý pressure/eviction, nhưng:

- **Guaranteed không có nghĩa** storage IOPS hoặc bandwidth được bảo đảm.
- Pod BestEffort có thể bị eviction sớm hơn dưới pressure, gây churn và ảnh hưởng Service.
- CPU limits có thể khiến throttling, latency tăng dù CPU request đã được scheduler chấp nhận.
- Memory request/limit không bảo vệ database/cache/backend chung.

**Đừng dùng QoS class để suy ra network I/O isolation.** Nó không phải cơ chế fair-share băng thông đa tenant.

### 2.5. Một namespace có thể có nhiều quota resources

Nếu namespace có nhiều ResourceQuota objects, operations phải thỏa các constraints/quota scopes có liên quan. Không dùng thủ thuật tạo quota mới với hard lớn để “bù” quota cũ; cách áp dụng không phải phép cộng ngân sách đơn giản.

Ngoài CPU/memory, quota còn có thể giới hạn số objects, một số extended resources, PVC và storage theo StorageClass. Cấu hình thực phụ thuộc Kubernetes version và resource types đang được hỗ trợ.

### 2.6. Quota theo namespace, không tự tổng hợp theo team qua nhiều namespaces

Giả sử nhóm A sở hữu:

~~~text
team-a-dev:      requests.cpu quota = 4
team-a-staging:  requests.cpu quota = 4
team-a-prod:     requests.cpu quota = 8
~~~

Tổng ngân sách của nhóm **không tự bị chặn ở 8 CPU** chỉ vì mỗi namespace có quota riêng. Nếu cần budget cấp team/tenant trên nhiều namespaces, phải dùng cơ chế quản trị/hierarchical quota/automation phù hợp platform và có định nghĩa owner nhất quán.

**Namespace quota không đồng nghĩa organization-level cost budget** hoặc quota toàn bộ tài nguyên cloud do nhóm sử dụng.

## 3. Lưu trữ: dung lượng quota không phải bảo đảm IOPS

### 3.1. Tách bốn loại tài nguyên lưu trữ

| Tài nguyên | Ví dụ | Rủi ro noisy neighbor |
| --- | --- | --- |
| **PVC/PV dung lượng** | PVC yêu cầu 20Gi | Dùng quota dung lượng nhưng không giới hạn IOPS |
| **Backend I/O** | Shared block array, NFS, distributed storage | Một tenant phát nhiều read/write làm tăng latency của tenant khác |
| **Ephemeral storage** | Container writable layer, logs, `emptyDir` dùng disk | Node filesystem đầy; eviction/GC và I/O ảnh hưởng cả node |
| **Control-plane/CSI** | Provision volume, attach/detach, snapshot APIs | Nhiều PVC/Snapshot operations gây chậm các workload khác |

Storage là ví dụ điển hình tại sao quota tài nguyên khai báo **không bảo đảm hiệu năng**. Hai PVC đều `20Gi` nhưng một workload ghi tuần tự lớn, workload khác ghi random 4KiB có thể tạo mức IOPS và latency hoàn toàn khác.

### 3.2. `requests.storage` đếm dung lượng được yêu cầu

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-budget
  namespace: team-analytics
spec:
  hard:
    persistentvolumeclaims: "8"
    requests.storage: 200Gi
~~~

Quota có thể giới hạn **số PVC** và **tổng dung lượng requests PVC** trong namespace. Nó không mặc định:

- Bảo đảm mỗi PVC có 1000 IOPS hoặc 100MiB/s.
- Ngăn quá nhiều concurrent reads trên một NFS share.
- Giới hạn số API operations tới object storage.
- Ngăn một volume chậm do backend đã bão hòa hoặc bị throttling ở cloud disk.
- Bảo đảm mọi PVC được provision nếu StorageClass, capacity hay topology không phù hợp.

**PVC Bound chỉ chứng minh volume được bind/provision theo semantics của storage**, không chứng minh throughput/latency đáp ứng SLO.

### 3.3. StorageClass và performance tiers

Một platform có thể cung cấp:

~~~text
storageclass standard:
  hướng tới workload thông thường

storageclass high-iops:
  dành cho database/latency-sensitive workloads

storageclass archive:
  ưu tiên cost, không phù hợp truy cập độ trễ thấp
~~~

Các tên này là **ví dụ**, không phải StorageClasses có sẵn. Khả năng provision IOPS/throughput/QoS phụ thuộc CSI driver, backend và cloud provider. Có thể áp quota cho StorageClass cụ thể bằng các resource keys theo cú pháp Kubernetes, ví dụ:

~~~yaml
# Ví dụ quota theo StorageClass có tên "fast".
# Chỉ có ý nghĩa nếu StorageClass này tồn tại và được platform hỗ trợ.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: fast-storage-budget
  namespace: team-payments
spec:
  hard:
    fast.storageclass.storage.k8s.io/requests.storage: 100Gi
    fast.storageclass.storage.k8s.io/persistentvolumeclaims: "5"
~~~

Quota này nhằm kiểm soát **số PVC và dung lượng yêu cầu** trong class `fast`, vẫn không tự cap IOPS. IOPS per-volume/per-tenant cần thiết kế ở CSI/backend/storage service hoặc dedicated storage pool.

### 3.4. Một tenant ghi log nhiều gây pressure lên node

Kubelet/container runtime có thể lưu container stdout/stderr logs trên node; log agent DaemonSet đọc và gửi đi. Workload A tạo log quá mức:

~~~text
Pod A stdout → container log files → node filesystem writes
                                      ↓
                              log agent reads / retries
                                      ↓
                           shared network / log backend

Pod B cùng node:
  image pulls, layer writes, emptyDir reads, kubelet hoạt động
  → có thể bị ảnh hưởng disk latency hoặc filesystem pressure
~~~

Thậm chí khi `requests.cpu` và `limits.cpu` của Pod A thấp, đường log có thể tạo I/O và network load đáng kể. Biện pháp:

- Giảm log level/chỉ ghi các sự kiện cần thiết; sampling/structured logging.
- Giới hạn log volume bằng application log rate control và log agent policies.
- Quota/lifecycle cho log storage backend theo team.
- Cấu hình runtime log rotation/kubelet `containerLogMaxSize` và `containerLogMaxFiles` bởi platform owner khi phù hợp.
- Cảnh báo node disk pressure, log agent queue, dropped logs và ingestion throttling.
- Tách workload phát sinh I/O lớn vào node/storage tiers khác nếu cần.

**Log rotation không phải giới hạn runtime write throughput**: Pod có thể tạo và rotate file liên tục, vẫn làm disk/network I/O bận. Cần chặn ở nguồn và có backpressure downstream.

### 3.5. Ephemeral-storage requests/limits: có ích nhưng không thay disk QoS

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 128Mi
    ephemeral-storage: 512Mi
  limits:
    cpu: 500m
    memory: 512Mi
    ephemeral-storage: 2Gi
~~~

`ephemeral-storage` request có thể được scheduler dùng cho placement theo allocatable, còn limit có thể dẫn tới eviction khi local ephemeral storage usage vượt giới hạn theo cơ chế đo lường của kubelet. Nhưng:

- **Không bảo đảm hoặc cap IOPS/MBps** khi container ghi vào ephemeral storage.
- Mức đo usage phụ thuộc kubelet filesystem layout/monitoring mode và version.
- Eviction có thể xảy ra **sau khi** disk pressure làm workloads khác chậm.
- Logs, writable layers và `emptyDir` disk có thể góp vào usage, nhưng cần hiểu chính xác cấu hình kubelet để biết những paths nào được accounting.
- `emptyDir.medium: Memory` sử dụng RAM theo semantics tmpfs, không phải disk ephemeral storage thông thường; vẫn có tác động memory.

Do vậy phải xem **node-level disk throughput/latency và pressure**, không chỉ `ResourceQuota requests.ephemeral-storage`.

### 3.6. `emptyDir.sizeLimit` và các giới hạn

Ví dụ:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 1Gi
containers:
  - name: worker
    volumeMounts:
      - name: scratch
        mountPath: /scratch
~~~

`sizeLimit` giúp khai báo mức dung lượng mong muốn cho volume, nhưng không phải công cụ fair-share IOPS. Với nhiều `emptyDir`/container logs trên node, backend filesystem và kubelet vẫn là tài nguyên chung.

Không mount `hostPath` tới disk lớn của node chỉ để tránh accounting/limit: nó phá ranh giới bảo mật và có thể ghi đầy filesystem của node hoặc dữ liệu workload khác. Enforce Pod Security/admission để hạn chế hostPath đối với tenants không được phê duyệt.

### 3.7. Điều tra khi storage quota “còn dư” nhưng PVC chậm

Runbook read-only:

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pvc
kubectl -n TEN_NAMESPACE describe pvc TEN_PVC
kubectl get storageclass
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Trong phạm vi quyền/platform telemetry, kết hợp:

- IOPS, throughput, queue depth, read/write latency từ volume/CSI/backend.
- Node disk I/O wait, filesystem pressure, ephemeral usage.
- PVC class, topology, expansion, attach/detach warnings.
- Job start/finish times và batch concurrency.
- SLO của ứng dụng bị chậm.

**Không kết luận “PVC 20Gi còn 10Gi nên storage không thể nghẽn”**. Dung lượng trống không đo tốc độ I/O.

### 3.8. Shared file system và mount contention

NFS/RWX shares có thể có server-side throughput/connection limits. Một tenant liệt kê hàng triệu files hoặc làm nhiều small writes gây metadata contention và ảnh hưởng tất cả clients. Nếu workloads có SLO khác nhau:

1. Tách shares/filesystems hoặc storage pools.
2. Áp bandwidth/IOPS QoS tại backend nếu hỗ trợ.
3. Batching, cache, giảm random metadata operations.
4. Dùng per-team quotas hoặc chargeback backend.
5. Chạy load tests trên hệ thống tách biệt, không stress RWX của production để đo capacity.

## 4. Mạng, Gateway và DNS: giới hạn CPU không ngăn packet storm

### 4.1. Ba đường traffic

~~~text
North–south:
  Internet/client → Ingress/Gateway → Service → Pod

East–west:
  Pod A → Service/Pod B trong cluster

Egress:
  Pod → Internet, cloud API, DB, object storage, vendor endpoint
~~~

Những luồng này dùng chung network datapath, CNI, NIC, nodes, gateways, NAT/conntrack, DNS và backend. Kubernetes `ResourceQuota` CPU/memory không tự giới hạn **bytes/s, packets/s, connections/s** của chúng.

### 4.2. NetworkPolicy làm gì và không làm gì?

`NetworkPolicy` (khi CNI hỗ trợ) chủ yếu kiểm soát **ai được kết nối tới ai** theo selected Pods, namespace selectors, IP blocks và ports/protocols:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: only-app-to-api
  namespace: tenant-a
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Trong ví dụ, `podSelector` của peer chọn Pods trong **cùng namespace** nếu không có namespaceSelector. Đây là một mẫu allowlist ingress, chưa phải chính sách toàn diện cho DNS/API/egress.

**NetworkPolicy chuẩn không tự thiết lập tốc độ tối đa 100 req/s hoặc 10MiB/s**. Nó là reachability isolation, không phải traffic shaping. Nếu cần bandwidth/QPS:

- Gateway/Ingress/controller hỗ trợ rate limits/connection limits.
- CNI/dataplane hỗ trợ bandwidth management/egress shaping nếu được triển khai.
- Service mesh proxy hoặc API gateway quotas theo identity/tenant.
- Application backpressure/concurrency limits.
- Cloud network policies/NAT/service quotas.

**Không coi một NetworkPolicy default-deny là đảm bảo performance isolation nếu traffic được phép vẫn có thể bão hòa NIC/backend**.

### 4.3. Chọn lớp điều tiết theo loại tín hiệu

| Tải cần kiểm soát | Lớp xử lý hợp lý | Ví dụ |
| --- | --- | --- |
| HTTP request rate từ client | API Gateway/Ingress | Per-client/tenant token bucket, burst |
| Concurrent requests vào backend | App/service mesh | Limit in-flight, queue/backpressure |
| TCP connection churn | Proxy/network layer | Connection limits, keep-alive pooling |
| Egress bytes/s | CNI/cloud/network shaping | Egress bandwidth policy khi hỗ trợ |
| DNS QPS | App DNS cache / NodeLocal DNSCache / DNS control | Cache, retry budget, rate limit |
| Cross-tenant east–west | NetworkPolicy + service auth | Chỉ cho phép nguồn/đích cần thiết |
| NAT/conntrack pressure | Node/network telemetry, connection reuse | Giảm short-lived connections, node separation |

Mỗi công cụ có tác dụng khác. **Rate limit request HTTP ở gateway không giới hạn mọi TCP stream bypass gateway**. Một Pod có thể kết nối trực tiếp Pod/Service nếu network policy cho phép, nên phải thiết kế policy theo đường đi thật.

### 4.4. Token bucket và burst budget

Để hiểu rate limiting HTTP:

~~~text
Tenant A:
  sustained rate = 100 requests/second
  burst allowance = 200 requests

Nếu A gửi spike 1000 requests:
  gateway có thể phục vụ phần trong budget,
  queue hoặc trả 429 cho phần vượt,
  không chuyển tất cả vào cùng shared DB.
~~~

Con số trên **chỉ minh họa**, không phải setting mặc định. Rate limiter phải có khóa định danh tenant không dễ giả mạo, chính sách retry/backoff, chia sẻ counters nếu gateway chạy nhiều replicas và fail-open/fail-closed được xét theo SLA.

### 4.5. Tốc độ request và concurrency khác nhau

Little's Law dạng đơn giản:

\[
L = \lambda W
\]

Trong trạng thái ổn định, số request trung bình trong hệ thống `L` bằng throughput `λ` nhân thời gian xử lý trung bình `W`. Nếu backend latency tăng, lượng request in-flight tăng ngay cả khi request rate cố định. Vì vậy:

- Giới hạn **RPS** có thể không bảo vệ backend trước request rất chậm.
- Giới hạn **concurrency**/queue depth có thể trực tiếp bảo vệ thread pool/DB pool.
- Có timeout, retries với exponential backoff + jitter.
- Tránh retry storms khuếch đại traffic do backend đã lỗi.

Không dùng công thức như bảo đảm cứng cho traffic burst; đây là mô hình hữu ích khi hệ thống ở trạng thái tương đối ổn định.

### 4.6. CoreDNS cũng có thể thành shared bottleneck

Một container gọi DNS lookup cho mỗi HTTP request thay vì cache/connection reuse có thể làm CoreDNS tải cao. Symptoms:

~~~text
Tenant A tạo nhiều short-lived connections/DNS queries
    ↓
CoreDNS QPS, latency hoặc errors tăng
    ↓
Tenant B timeout khi resolve service names
    ↓
Pod B CPU/memory vẫn bình thường, app vẫn fail
~~~

Biện pháp:

- Connection reuse, DNS caching phù hợp TTL và DNS semantics.
- NodeLocal DNSCache nếu platform triển khai và xác minh an toàn.
- CoreDNS replicas/capacity, telemetry về QPS/latency/servfail.
- Quản lý retry budgets; tránh DNS query loops.
- Node pool/tenant isolation nếu một workload đặc thù gây tải rất lớn.

**Không tăng CoreDNS replicas mù quáng**: nếu nguồn phát DNS queries bất thường không được xử lý, control plane/network/backend vẫn chịu áp lực.

### 4.7. API Gateway hay CNI không thay authentication

Nếu quota theo header `X-Tenant-ID` do client tự cung cấp, tenant A có thể giả tenant B để vượt rate limit. Khóa quota nên dựa danh tính đã được gateway xác thực hoặc token claims đáng tin, kèm bảo vệ header forwarding/identity propagation.

Tương tự, NetworkPolicy không kiểm soát application-level identity. RBAC cho Kubernetes API không quyết định user nào được gọi endpoint `/payments` của app; service authn/authz phải xử lý riêng.

## 5. Kubernetes API server, etcd và admission: quota object không phải quota request rate

### 5.1. Một nhóm có thể làm nghẽn API mà không tăng CPU quota

Ví dụ một controller trong namespace `team-analytics` chạy vòng lặp:

~~~text
Mỗi 100ms:
  list tất cả Pods trong 10 namespaces
  xem rồi tạo/xóa ConfigMaps
  patch status của hàng trăm custom resources
~~~

Ngay cả khi controller chỉ request `100m` CPU, chuỗi API calls có thể:

- Tăng tải API server/etcd.
- Tạo nhiều object create/update notifications, watch events.
- Kéo dài latency những API calls của scheduler/kubelet/controllers khác.
- Kích hoạt admission webhooks hàng loạt.
- Tăng audit log volume và backend storage.
- Làm GitOps/controller khác reconcile chậm.

**ResourceQuota `configmaps: 100` chặn số lượng ConfigMaps đang tồn tại, không tự chặn tạo/xóa 100 ConfigMaps hàng nghìn lần/phút.** Object count quota không phải rate limit.

### 5.2. List/watch và poll khác nhau

| Cách quan sát | Đặc điểm | Rủi ro |
| --- | --- | --- |
| **List liên tục** | Gửi request mới, có thể trả nhiều dữ liệu | API CPU/bandwidth, etcd, serialization |
| **Watch** | Stream updates sau list ban đầu | Nhiều watchers, xử lý event, reconnect storms |
| **Informer/shared cache** | Dùng cache/watch với resync theo thư viện | Thường hiệu quả hơn polling nếu cấu hình đúng |
| **Patch/write liên tục** | Mỗi lần ghi có admission/storage/event | Write amplification, resourceVersion conflicts |

Trong ứng dụng controller:

- Dùng client libraries/informers và cache phù hợp thay vì `list` toàn cluster trong loop.
- Exponential backoff + jitter khi API lỗi `429`, timeout hoặc connection reset.
- Không retry không giới hạn; đặt retry budget và timeout.
- Giảm watch scope theo namespace/labels khi API hỗ trợ.
- Giảm cardinality của watches và subscriptions dư thừa.
- Tránh ghi status khi giá trị không thay đổi.

**Không cấp ClusterRoleBinding list/watch toàn cluster** nếu workload chỉ cần namespace của mình. Đây vừa là kiểm soát quyền RBAC, vừa là giới hạn phạm vi truy vấn tiềm năng.

### 5.3. API Priority and Fairness (APF) là gì?

Kubernetes có cơ chế **API Priority and Fairness** để phân loại và điều tiết request concurrency/queuing trong API server, giúp hạn chế một nhóm request lấn át request khác. Các tài nguyên liên quan gồm:

~~~text
FlowSchema
PriorityLevelConfiguration
~~~

APF có thể dựa trên thuộc tính request như User/Group/ServiceAccount, verb, resource và các rule phân loại theo cấu hình. Tuy nhiên:

- APF **không** phải định mức CPU/memory hay network bandwidth của Pods.
- APF kiểm soát **phần xử lý request bên trong API server** theo các chính sách, không tự giới hạn RPS tới DB của ứng dụng.
- Cấu hình APF sai có thể làm nghẽn kubelet/controller/scheduler requests quan trọng.
- Không nên để mỗi team tự sửa FlowSchema/PriorityLevelConfiguration bằng ClusterRoleBinding rộng.
- Watch requests có đặc điểm xử lý khác requests ngắn; cần hiểu semantics theo Kubernetes server version khi tuning.

**APF là công cụ platform-level**, không phải một snippet mà developer chạy trong namespace để tăng ưu tiên riêng cho mình.

### 5.4. Ví dụ phân lớp lưu lượng API

~~~text
Critical:
  node/kubelet/controller requests thiết yếu cho cluster

Managed workloads:
  CI/CD deploy và controllers được phê duyệt

Tenant clients:
  developer kubectl, custom operators, automation thông thường

High-volume batch:
  reports/export tools có thể backoff/queue
~~~

Đây là **mô hình tổ chức**, không phải cấu hình mặc định của APF. Mục tiêu là giữ **fairness giữa các nhóm và ưu tiên hoạt động hạ tầng thiết yếu**, không hứa mọi nhóm có băng thông API tuyệt đối cố định.

### 5.5. Khống chế object churn và CRD amplification

Một tenant có thể tạo CustomResources để kích hoạt controller. Một CRD event có thể dẫn đến:

~~~text
Create CustomResource
  → admission validation
  → etcd write
  → watcher/controller reconcile
  → create Deployment/Service/PVC/Secret
  → tạo Pod và storage resources
  → logging/metrics xuất hiện
~~~

Hàng rào bổ sung:

- ResourceQuota object counts cho loại resource có support, ví dụ `count/widgets.example.com` khi phù hợp API/quota support.
- Admission policy kiểm soát ai/namespace/field nào được tạo.
- Concurrency/rate caps tại custom controller.
- Đảm bảo controller có workqueue, retry/backoff, no-op reconciliation.
- Operator owner hiểu “một CR tạo bao nhiêu child objects”.
- Audit high-churn workloads và SLO của API server.

**Đừng chỉ quota Pods** nếu một CustomResource tạo hàng chục child resources hoặc gọi cloud APIs ngoài cluster.

### 5.6. Webhooks và admission latency là tài nguyên chung

Một namespace có admission webhooks của platform:

~~~text
Tenant A burst tạo 500 Pods
  → 500 admissions
  → validation/mutation webhooks
  → webhook Service Pods, API server connections
  → Tenant B rollout cũng đợi admission
~~~

Nếu webhook quá chậm hoặc fail-closed, Pod creations của nhiều nhóm bị trì hoãn/từ chối. Biện pháp:

- Giới hạn scope match bằng namespace/object selectors và rules chính xác.
- Webhook replicas/HA/PDB/capacity được platform sizing.
- Timeout/failurePolicy dựa rủi ro, không mở bypass mù.
- Admission code tối ưu, không gọi external APIs blocking trong critical path nếu không phù hợp.
- Rate/admission budgets cho batch jobs tạo quá nhiều Pods.
- Monitor admission latency/errors, request count theo policy.

Admission không phải lối đi riêng của từng namespace. **Một webhook chậm có thể ảnh hưởng toàn cluster** nếu match rộng.

### 5.7. Triệu chứng API server bị “noisy neighbor”

Ví dụ:

~~~text
Tenant B:
  kubectl get pods mất nhiều giây
  Deployment rollout chậm
  HPA metrics/Scale update có độ trễ

Tenant A:
  controller logs nhiều 429 Too Many Requests
  nhiều LIST/WATCH reconnect, PATCH conflicts
~~~

Phân tích phải nhìn API server request duration/long-running requests/APF queue metrics (tên cụ thể tùy phiên bản), audit user agents/identities và event rates. Không chỉ dựa CPU của controller tenant A.

**Truy cập API audit/APF configurations thường cần quyền platform/admin.** Namespace owner chỉ nên lấy dấu hiệu từ ứng dụng và chuyển cho nhóm hạ tầng, không tự thay APF toàn cluster để đo.

## 6. Log, metrics và tracing: một nhóm có thể tiêu thụ ngân sách quan sát của cả cluster

### 6.1. Pipeline quan sát là tài nguyên chung

~~~mermaid
flowchart LR
    APP["Tenant workload"] --> LOG["stdout / metrics / spans"]
    LOG --> AGENT["DaemonSet agents / OpenTelemetry"]
    AGENT --> QUEUE["Batching / buffering / retry"]
    QUEUE --> STORE["Logs, metrics, traces backends"]
    STORE --> USER["Tenant B queries / alerts / dashboards"]
~~~

Nếu tenant A phát log hoặc spans quá nhiều:

- Node disk, CPU/network agent có thể bị áp lực.
- Collector buffers đầy, retry storms hoặc backpressure.
- Backend ingestion rate/budget bị vượt.
- Tenant B chậm nhận metrics, mất logs hoặc query/dashboard timeout.
- Chi phí cloud observability tăng dù Pod CPU quota không thay đổi.

Một số pipelines có cơ chế **drop logs/spans** khi vượt limit. Vì vậy phải phân biệt: *tài nguyên đã được bảo vệ* hay *đã mất dữ liệu cần thiết*.

### 6.2. Metrics cardinality là nguồn chi phí ẩn

Ví dụ app gắn label `user_id`, `request_id` hoặc `session_id` vào mỗi Prometheus metric series:

~~~text
http_requests_total{
  service="orders",
  user_id="12345678",
  request_id="unique-per-request"
}
~~~

Mỗi giá trị label mới làm tăng số time series. Điều này có thể:

- Tăng RAM, disk, network và ingest CPU của metrics backend.
- Tạo query latency cao hoặc OOM ở hệ thống chung.
- Bão hòa remote-write queues.
- Gia tăng chi phí lưu trữ và retention.

Để giảm noisy neighbor:

- Dùng **low-cardinality labels** (service, method, route template, status class).
- Không dùng unique IDs/raw URLs/session IDs làm label metrics.
- Per-tenant ingestion budgets, max series, query limits, recording rules.
- Drop/transform labels tại collector khi phù hợp.
- Truyền trace ID trong traces/logs có retention/authorization, không làm metric label không giới hạn.

**ResourceQuota memory của app không cap bộ nhớ metrics backend khi cardinality bị khuếch đại**.

### 6.3. Per-tenant log/tracing budgets

Một cấu hình vận hành có thể đặt:

~~~text
Tenant A:
  logs ingest budget: <x> MiB/min
  traces sampling ratio: <y>%
  query concurrency: <n>
  retention: <d> days

Tenant B:
  budgets độc lập phù hợp criticality
~~~

Các biến chỉ là placeholder, không phải Kubernetes resource fields. Implementation phụ thuộc logging/tracing/metrics stack: Loki, Elasticsearch/OpenSearch, Grafana Mimir, Prometheus remote-write, OpenTelemetry Collector, vendor SaaS...

Cần:

- Lựa chọn điểm enforce (collector, gateway, backend).
- Identity tenant gắn ở vị trí không dễ bị giả mạo.
- Alert khi drops/throttling xảy ra.
- Chi phí/chargeback và chênh lệch giữa ingest được gửi/được nhận.
- Bảo vệ logs chứa Secret/PII, không “giải quyết” bằng in nhiều dữ liệu nhạy cảm hơn.

### 6.4. Retention và query isolation

Một team có dashboard query toàn bộ raw logs trong 90 ngày có thể khiến search backend dùng nhiều CPU/I/O. Để bảo vệ teams khác:

- Per-tenant query concurrency/cost limits.
- Giới hạn time ranges hoặc yêu cầu aggregation cho queries nặng.
- Index lifecycle/retention tiers.
- Caching, recording rules và sample rates.
- RBAC/tenancy separation tại observability backend.
- Dashboards có SLO và cảnh báo chậm, không chỉ CPU cluster.

**Quyền `kubectl get pods` không cấp quyền xem mọi log/trace của mọi tenant**; hệ observability cần authn/authz riêng, đặc biệt khi dữ liệu có PII.

### 6.5. Lỗi thường gặp: log level DEBUG trong production

Một release bật DEBUG cho mọi request, log request bodies hoặc bearer tokens. Hậu quả kép:

1. **Hiệu năng**: tăng disk/network/log backend load.
2. **Bảo mật**: lộ credential, dữ liệu cá nhân, thông tin hệ thống.

Runbook: giảm log level tại app, lọc PII/token, dùng sampling, kiểm tra ingestion/dropped messages, rotate exposed credentials nếu cần, rồi khôi phục performance. Không chỉ nâng quota logs.

## 7. Database, cache, queue, object storage và các APIs dùng chung

### 7.1. HPA có thể khuếch đại shared backend load

Giả sử nhóm A dùng chung Postgres với nhóm B:

~~~text
Ứng dụng A:
  3 replicas, mỗi Pod mở pool tối đa 30 DB connections
  → tối đa 90 connections

HPA tăng:
  12 replicas × 30 connections/Pod
  → tối đa 360 connections

Database dùng chung:
  tổng budget khoảng 250 connections
~~~

Những con số này minh họa, không phải limits mặc định. A hoàn toàn có thể nằm trong CPU/memory quota nhưng làm B không lấy được DB connection hoặc tăng query latency. Vì vậy:

- **MaxReplicas** phải xét **per-replica downstream costs**.
- Có connection pooler/tenant-specific pool limits nếu kiến trúc cho phép.
- Có concurrency budgets và queueing/backpressure theo team.
- Dùng DB workload management/resource groups/quotas ở backend nếu hỗ trợ.
- Monitor active/idle connections, wait time, lock contention và slow queries.
- Cân nhắc DB instance/schema/cluster tách biệt khi cần strict SLO/isolation.

**Giới hạn số Pods không tự giới hạn mọi query**: một Pod có thể gửi hàng nghìn queries/s; cần enforce tại ứng dụng/backend khi phù hợp.

### 7.2. Queue consumers: lag một nhóm lan sang nhóm khác

Một Kafka/RabbitMQ/SQS hoặc queue backend chia sẻ có thể chịu áp lực:

~~~text
Tenant A producer phát messages quá nhanh
  → broker disk/network / partitions / API quota đầy
  → Tenant B consumer lag tăng
  → jobs bị delay dù Pods của B Ready
~~~

Biện pháp:

- Per-tenant producer/consumer rate quotas nếu broker hỗ trợ.
- Dedicated topics/partitions/queues và ownership.
- Batching, acknowledgment và backpressure.
- Consumer concurrency/max in-flight theo capacity downstream.
- DLQ/retry with jitter; tránh poison message loop gây throughput collapse.
- Giới hạn message size và retention theo tenant.
- Nếu dữ liệu hoặc SLO đòi hỏi, dùng broker pool/cluster riêng.

Tăng HPA consumers của B chưa chắc giảm lag nếu **broker disk hoặc downstream DB** mới là nút nghẽn.

### 7.3. Cache dùng chung và eviction interference

Redis/memcached shared có thể bị tenant A:

- Ghi quá nhiều keys, tăng memory/eviction.
- Tạo hot keys, network bandwidth bottleneck.
- Dùng lệnh O(N) làm nghẽn event loop.
- Tạo nhiều connections hoặc Lua script dài.

Biện pháp:

- Namespacing keys và quotas/capacity theo tenant.
- Tách Redis instance/database tier cho workloads critical (chỉ logical DB index không luôn là isolation mạnh).
- Memory/eviction policies theo service và SLO.
- Tránh unbounded key cardinality, key TTL hợp lý.
- Per-tenant connection/request limits nếu hỗ trợ.

**Namespace Kubernetes không bảo vệ Redis keys hoặc cache instance dùng chung**. Cần service authz và backend isolation.

### 7.4. Cloud object storage và request budget

Tenant A upload rất nhiều objects nhỏ có thể:

- Vượt S3/GCS/Azure API rate/throughput budgets theo kiến trúc.
- Gây egress cost hoặc NAT saturation.
- Làm chung một credentials/service account bị throttled.
- Tăng request latency cho workload B.

Giải pháp:

- Bucket/prefix/account hoặc IAM identity riêng theo trust boundary.
- Per-tenant concurrency/rate limits tại app gateway.
- Retry với exponential backoff + jitter, xử lý 429/503 hợp lệ.
- Object size/batching, multipart upload khi phù hợp.
- Budget/chargeback theo owner, alert egress.
- Không dùng một static cloud key chung cho tất cả namespaces.

Cloud quotas thường áp ở tài khoản/dịch vụ/region/credential hơn là Kubernetes namespace. **Định nghĩa rõ ranh giới quota backend** để không gộp chi phí sai.

### 7.5. Container registry cũng là dependency chung

Một batch job scale hàng trăm Pods cần pull image lớn có thể gây:

- Registry API throttling, rate limits hoặc bandwidth cost.
- Node network/disk contention.
- Pod startup chậm cho các nhóm khác.
- ImagePullBackOff ở một số workloads.

Giải pháp:

- Dùng image cache/nodes pre-pull khi phù hợp và tuân thủ supply-chain policy.
- Hạn chế batch Pod creation concurrency.
- Tối ưu image layers/size, digest pin và registry mirrors đã được phê duyệt.
- Lập capacity cho registry/NAT/cloud egress.
- Tách node pools hoặc dùng rollout waves.

Không vô hiệu hóa image signature/scan chỉ để pull nhanh hơn. Khi registry bị throttling, **HPA desired tăng vẫn không làm Pods Ready nhanh**.

### 7.6. Shared APIs cần quota theo consumer identity

Một external API cho cả nhóm A và B có quota `1000 requests/minute` trên **một API key chung**. Khi A dùng hết budget, B nhận `429 Too Many Requests`.

Thiết kế tốt hơn:

1. Dùng distinct identities/API keys khi provider hỗ trợ.
2. Limit request budgets per tenant tại API gateway/client.
3. Có central budget allocator nếu quota provider chung bắt buộc.
4. Queue và backpressure trước khi chạm provider limit.
5. Retry dựa `Retry-After` khi có, exponential backoff + jitter.
6. Observability theo tenant, không chỉ tổng requests.

Không đảm bảo bằng CPU quota rằng một API key chung có đủ ngân sách cho hai nhóm.

### 7.7. Ma trận backend: trần nào nên do ai enforce?

| Shared backend | Thứ cần hạn chế | Enforcement phù hợp | Owner |
| --- | --- | --- | --- |
| Postgres/MySQL | Connections, query concurrency, IOPS | DB pooler/resource governance, app budgets | Database/platform + teams |
| Redis | Memory, commands/s, connections | Backend tier/quota, app rate limits | Cache/platform |
| Kafka/queue | Producer throughput, consumer lag, storage | Broker client quotas, queues/partitions | Messaging team |
| Object storage | API QPS, bytes, egress, storage | Cloud IAM/service quotas + gateway | Cloud/platform |
| Registry | Image pull QPS, bandwidth | Registry quotas/mirrors, scheduling waves | Platform |
| Partner API | Requests per identity, retries | Per-consumer rate limiter, token budgets | Integrations team |
| Observability | Ingest rate, cardinality, query concurrency | Collectors/backend multi-tenancy controls | Observability team |

**Tất cả những ngân sách trên phải có chủ sở hữu và telemetry**, không thể giao hết cho người vận hành Kubernetes ResourceQuota.

## 8. Scheduling và node placement: giảm cạnh tranh ở tài nguyên vật lý

### 8.1. “Quota đúng” nhưng cùng node vẫn tranh chấp

Hai Pod có CPU requests hợp lệ đặt trên cùng node. Pod A đọc/ghi liên tục lên node disk, Pod B yêu cầu file latency thấp. Disk I/O có thể nghẽn dù:

~~~text
Node CPU còn trống
Namespace ResourceQuota chưa chạm hard
Pod B memory usage bình thường
~~~

Scheduler placement dựa trên **requests và các constraints**, không tự nhận diện mọi workload IOPS/network QPS. Vì vậy có thể cần node isolation theo workload profile.

### 8.2. Node pools dành cho workload profile

Ví dụ phân tầng:

~~~text
nodepool general:
  stateless APIs thông thường

nodepool io-heavy:
  batch exports, indexing, ETL

nodepool latency-critical:
  giao dịch có yêu cầu p99 thấp

nodepool platform:
  CNI/CSI/monitoring/control add-ons theo policy
~~~

Tên node pools chỉ minh họa. Mục tiêu không nhất thiết một node pool cho mỗi team, mà là **tách workloads có hành vi sử dụng tài nguyên không tương thích**. Các nodes vẫn cần đủ capacity, HA/zones, autoscaling budgets và lifecycle.

### 8.3. Node affinity, taints và tolerations khác nhau

**Node selector/affinity**: workload yêu cầu hoặc ưu tiên node có labels phù hợp.

~~~yaml
spec:
  nodeSelector:
    workload-tier: io-heavy
~~~

**Taint** trên nodes, ví dụ:

~~~text
dedicated=io-heavy:NoSchedule
~~~

**Toleration** trong Pod có thể cho phép Pod được scheduler xét trên node đó:

~~~yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: io-heavy
      effect: NoSchedule
~~~

**Toleration không bắt buộc Pod phải chạy ở node có taint.** Muốn đặt vào pool cụ thể, kết hợp **nodeSelector/required nodeAffinity** với taint/toleration. Với strict tenancy, platform phải:

- Bảo vệ labels/taints trên nodes.
- Áp admission để tenant không tự thêm tolerations/affinity nhằm chuyển vào nodepool khác.
- Kiểm soát quyền create/patch Pods/Deployments.
- Có Pod Security phù hợp chống privileged/hostPath/hostNetwork vượt boundary.
- Có nodepool capacity/quota để không cấp tài nguyên vô hạn.

Taints/tolerations là **cơ chế scheduling**, không phải vách tường bảo mật mạnh nếu actor được phép tự đặt Pod spec.

### 8.4. Mẫu Deployment đặt vào pool I/O-heavy

~~~yaml
# Trích đoạn Pod template minh họa; pool/labels phải tồn tại và được owner cấp.
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: io-heavy
      tolerations:
        - key: dedicated
          operator: Equal
          value: io-heavy
          effect: NoSchedule
      containers:
        - name: batch
          image: example.invalid/batch:1.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
~~~

**Không apply đoạn rời**; thiếu metadata, Deployment selector và bảo mật image. Nếu không có node matching, Pods sẽ Pending; đây là rủi ro cần đánh giá trong capacity plan.

### 8.5. PriorityClass không phải công cụ chia băng thông

Kubernetes PriorityClass/Pod preemption giúp scheduler ưu tiên Pods khi thiếu capacity, nhưng:

- Không cấp IOPS hay network bandwidth cho Pod ưu tiên cao.
- Pod high priority có thể gây preemption workload tenant khác nếu thiết kế sai.
- Không làm registry/DB/storage backend tăng capacity.
- Cần hạn chế **ai được sử dụng PriorityClass mạnh**, tránh tenant tự nâng priority.

Với workload critical, ưu tiên nodepool/capacity headroom và SLO thay vì cấp priority cực cao cho mọi Pod.

### 8.6. PodDisruptionBudget và availability

`PodDisruptionBudget` (PDB) giới hạn **voluntary disruptions** theo chính sách, hữu ích khi drain/maintenance, nhưng **không chống mọi eviction** do node pressure/hardware failure và không giới hạn IOPS/noisy neighbor. Nếu node disk pressure khiến Pod chết, PDB không thể biến lỗi hạ tầng thành zero disruption.

Phải kết hợp:

- Replicas và topology spread.
- Requests/limits.
- Dedicated pools khi cần.
- Graceful shutdown/readiness.
- Node capacity/pressure monitoring.
- Backend service-level limits.

### 8.7. Tách node không tách control plane hoặc backend

Ngay cả khi `team-a` và `team-b` dùng nodepools khác nhau:

~~~text
Nodepool A ─┐
            ├─ shared API server, etcd, DNS, observability, DB
Nodepool B ─┘
~~~

Một API storm/DB connection storm từ A vẫn có thể ảnh hưởng B. **Node isolation là một lớp**, không phải giải pháp đầy đủ cho mọi noisy neighbor.

## 9. Cách ly bảo mật: tenant không được tự gỡ hàng rào của tenant khác

### 9.1. Cách ly hiệu năng phụ thuộc vào cách ly quyền

Một cơ chế rate limit hay nodepool riêng trở nên vô nghĩa nếu user có thể:

- Sửa ResourceQuota/LimitRange của mình mà không có review.
- Tự thêm toleration/nodeSelector để chạy trên pool của nhóm khác.
- Tạo privileged/hostNetwork/hostPath Pod rồi truy cập tài nguyên node.
- Tạo ClusterRoleBinding hoặc impersonate ServiceAccount của platform.
- Sửa NetworkPolicy để cho traffic tới backend nhạy cảm.
- Thay gateway annotations để vô hiệu hóa rate limit.
- Thay policy engine exception để bỏ qua kiểm soát.

Vì vậy **RBAC và admission** phải bảo vệ chính các công cụ bảo vệ khỏi người được bảo vệ.

### 9.2. Một namespace không phải sandbox bảo mật tuyệt đối

Kubernetes namespace giúp phân vùng tài nguyên namespaced, RBAC, quota và một số policies. Tuy nhiên:

- Nodes và kernel vẫn có thể được chia sẻ.
- Một số resources là **cluster-scoped**: Node, ClusterRole, StorageClass, PriorityClass...
- ServiceAccount có thể được cấp ClusterRoleBinding hoặc quyền cross-namespace.
- NetworkPolicy có hành vi phụ thuộc CNI và không bảo đảm isolation hostNetwork/hostPath.
- Image/host privilege hoặc các lỗi runtime có thể vượt boundary mong muốn.
- Shared cloud IAM credentials có thể cho phép thao tác ngoài cluster.

Với tenants không tin cậy nhau, xét **dedicated nodes/clusters, sandboxed runtimes hoặc isolation tiers** thay vì giả định namespace tương đương VM.

### 9.3. Baseline controls theo tenant namespace

Một bộ nền tảng cần được owner thiết kế:

| Lớp | Control | Mục đích |
| --- | --- | --- |
| **Identity** | ServiceAccount riêng, short-lived tokens | Không dùng một danh tính quyền rộng cho nhiều apps |
| **RBAC** | Roles/RoleBindings theo namespace, hạn chế cluster-scoped grants | Không để tenant sửa quota/NetworkPolicy của người khác |
| **Admission/Pod Security** | PSA restricted hoặc policy tương đương | Chặn Pod privileged/host access không được phép |
| **Network** | Default-deny với allow rules chính xác, CNI support | Hạn chế cross-tenant reachability |
| **Scheduling** | Nodepool/taints/affinity + admission controls | Không tự vào pool hạn chế |
| **Quota/LimitRange** | CPU/mem/ephemeral/object count/StorageClass budgets | Giảm chiếm dụng resource khai báo |
| **External identity** | Cloud workload identity riêng theo ứng dụng | Không dùng chung S3/DB credentials toàn cluster |
| **Audit** | API modifications, workload activity, policy events | Điều tra thay đổi và phát hiện bypass |

**Có thể áp các controls theo độ nhạy từng tenant**, nhưng không nên bỏ authentication/network isolation chỉ vì namespace đã có ResourceQuota.

### 9.4. NetworkPolicy default-deny và DNS/API egress

Một pattern ở namespace tenant:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Nếu CNI triển khai semantics NetworkPolicy, policy này chọn tất cả Pods trong namespace và **không cho ingress/egress mới theo rules của NetworkPolicy** trừ khi policy khác cho phép. **Không apply nguyên xi vào namespace đang chạy**: app có thể mất DNS/API/DB connectivity, readiness fail, kéo theo outage.

Sau default deny, cần cho phép đúng DNS, API server, DB, log/metrics exporter, internal service ports và external dependencies được phê duyệt. “Cho DNS” không đồng nghĩa “cho mọi egress”; địa chỉ CoreDNS/NodeLocal DNSCache có thể khác tùy cluster, và CNI xử lý hostNetwork đặc biệt.

**NetworkPolicy không là bức tường bảo mật cho traffic mà CNI không thực thi**, và không tự đặt trần QPS/bytes.

### 9.5. Bảo vệ quota và network policy khỏi self-service bypass

Một nhóm được cấp `create/patch deployments` không nhất thiết nên có:

~~~text
patch namespaces
delete resourcequotas
create clusterrolebindings
update priorityclasses
patch networkpolicies ở namespace khác
modify policy exceptions
create serviceaccounts/token cho SA nhạy cảm
~~~

Các quyền này cần platform/security owner và approval. Tuy nhiên cũng phải nhận ra **quyền tạo Pod/Deployment có thể gián tiếp dùng ServiceAccount mạnh** nếu namespace chứa SA có quyền rộng mà không có admission kiểm soát. Hãy tách các danh tính đặc quyền khỏi tenants thông thường.

### 9.6. Cross-namespace access cần dựa vào identity chứ không chỉ tên Service

Giả sử backend `payments-db` nhận connections từ hai tenant:

~~~text
Tenant A: team-analytics/analytics-worker
Tenant B: team-payments/payment-api
~~~

NetworkPolicy có thể hạn chế nguồn Pods/namespaces theo labels, nhưng database vẫn cần **authentication và permissions riêng**. Nếu dùng cùng DB credential:

- A có thể làm đầy B connection pool.
- A có thể truy cập dữ liệu của B nếu DB roles không tách.
- Attribution/chargeback khó chính xác.
- Revoke credential A có thể làm B mất kết nối.

Giải pháp: distinct identities, DB roles, pool budgets và telemetry; network controls chỉ là lớp hạn chế reachability.

### 9.7. Cảnh báo với metadata labels do tenant tự kiểm soát

Nếu một namespace có thể tự gắn label `tenant=platform`, còn APF/admission/rate limiter dựa duy nhất trên nhãn này để ưu tiên cao, tenant có thể tự nâng quyền gián tiếp. Các identity keys để enforce budget phải có nguồn đáng tin (ServiceAccount/IdP/Gateway mTLS/verified JWT) và quyền sửa bị khóa.

**Fairness phải được áp theo identity đáng tin**, không dựa vào header/label bất kỳ.

## 10. HPA, batch jobs và node autoscaling có thể khuếch đại ảnh hưởng

### 10.1. HPA giải quyết thiếu Pod capacity của ứng dụng, không giải quyết mọi shared bottleneck

~~~mermaid
flowchart TD
    TRAFFIC["Tenant A traffic tăng"] --> HPA["HPA tăng replicas"]
    HPA --> P["Nhiều Pods và connections"]
    P --> DB["Shared DB / queue / registry / DNS"]
    DB --> SAT["Backend saturation"]
    SAT --> LAT["Tenant A/B latency tăng"]
    LAT --> RETRY["Retries tăng"]
    RETRY --> TRAFFIC
~~~

Vòng lặp này có thể gây **positive feedback**: tải tăng → scale Pods → tăng kết nối/queries → backend chậm → client retries → tải tăng. ResourceQuota CPU của namespace A có thể đặt trần Pod creation, nhưng không nhất thiết ngăn tình trạng backend đã bão hòa trước trần đó.

### 10.2. Tính ngân sách downstream theo số replicas

Ví dụ:

~~~text
HPA maxReplicas = 12
Mỗi Pod có DB pool size = 25 connections
Ngân sách DB connections của tenant A = 200

Tối đa theo cấu hình app = 12 × 25 = 300 > 200
~~~

Để khớp budget, có thể:

- Giảm per-Pod pool size dựa concurrency thực (ví dụ 15 connections/Pod → 180), nếu đủ throughput.
- Dùng DB proxy/pooler với hard tenant allocation.
- Giảm HPA maxReplicas theo capacity test.
- Dùng queue/backpressure khi peak vượt budget.
- Tách DB backend nếu SLO bắt buộc tăng capacity.

**Các giá trị là ví dụ**, không được suy rằng pool size 15 luôn tốt. Cần thực nghiệm latency/throughput/lock contention và guardrails của DB.

### 10.3. HPA maxReplicas không phải rate limit

`maxReplicas: 10` hạn chế **desired replicas HPA**, không giới hạn:

- Request rate của mỗi Pod.
- Tổng số Pod objects tạm khi Deployment rolling update có surge.
- Traffic từ non-HPA Jobs/CronJobs.
- Số API calls khi app có tight loop.
- Dung lượng log, DB connections nếu cấu hình per-Pod không theo max.

Ngoài ra quota Pod/count/CPU có thể khiến HPA desired tăng nhưng Deployment Available không tăng; đó là **hàng rào capacity**, không phải hành vi đảm bảo latency. Hãy theo dõi HPA desired/current và Pending/admission denial.

### 10.4. CronJob concurrency cũng quan trọng

Một CronJob chạy mỗi phút nhưng Job mất 10 phút. Nếu cho phép nhiều Jobs chồng lắp, có thể:

~~~text
00:00 start Job #1
00:01 start Job #2
00:02 start Job #3
...
00:09 có tới 10 Jobs cùng chạy
~~~

`concurrencyPolicy: Forbid` có thể giúp ngăn Jobs từ **cùng một CronJob** chồng nhau, nhưng không điều phối toàn bộ CronJobs của mọi tenant:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: report
  namespace: team-analytics
spec:
  schedule: "0 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: example.invalid/report:1.0
              resources:
                requests:
                  cpu: 100m
                  memory: 128Mi
                limits:
                  cpu: 500m
                  memory: 512Mi
~~~

Đây là **manifest minh họa** với image placeholder, không apply. `Forbid` không đảm bảo global rate limit hoặc FIFO scheduling giữa mọi Jobs; có thể cần batch queue/controller, namespace quotas và node pools riêng.

### 10.5. Node autoscaling cũng có trần

Khi HPA/Jobs tạo nhiều Pods Pending, node autoscaler có thể bổ sung nodes nếu được cấu hình. Nhưng:

- Cloud quota, node pool max, instance types và topology có thể giới hạn.
- Thời gian provisioning có thể dài hơn SLO.
- Mỗi node mới làm tăng DaemonSet overhead, image pulls và log agent load.
- Node autoscaler không giải quyết API server/DB/registry bottleneck.
- Nếu có namespace quotas không hợp lý, Pods bị quota reject trước khi node autoscaler nhìn thấy Pending Pods.

Cần phối hợp **HPA max replicas + requests + quota + nodepool budgets + downstream budgets**. Không coi node autoscaler là “cỗ máy sinh capacity vô hạn”.

### 10.6. Priority/preemption có thể đẩy ảnh hưởng sang nhóm khác

Một Pod có PriorityClass rất cao có thể preempt Pod thấp hơn khi thiếu capacity. Nếu nhóm A tự chọn high priority:

~~~text
Tenant A batch Pod high-priority xuất hiện
  → một số Pod B bị preempt
  → B mất endpoint, restart, cache warm-up
  → SLO B giảm
~~~

Platform nên hạn chế quyền sử dụng PriorityClass cao và xác định chính sách công bằng. Đối với batch jobs, ưu tiên queue/scheduling windows/capacity budgets thay vì “ưu tiên cao cho tất cả”.

### 10.7. Các loại “trần” không hoán đổi được

| Cơ chế | Trần gì? | Không chặn trực tiếp |
| --- | --- | --- |
| HPA `maxReplicas` | Desired replicas của workload | Request rate, DB IOPS |
| ResourceQuota `pods` | Số Pods theo quota accounting trong namespace | Latency giữa Pods cùng node |
| ResourceQuota CPU/mem | Tổng requests/limits khai báo | DNS QPS, network bytes |
| Nodepool max | Số node/capacity của pool | DB connections, API event rate |
| Ingress rate limit | Requests qua gateway path được kiểm soát | Traffic bypass gateway |
| NetworkPolicy | Reachability Pod traffic theo CNI | Throughput của flow được phép |
| DB connection budget | Connections tới DB của tenant | CPU quota của Pod |
| Storage IOPS tier | Storage throughput/IOPS theo backend contract | DNS, logging, Kubernetes API |

**Muốn bảo vệ nhiều nhóm, phải có nhiều trần trên các đường áp lực khác nhau.**

## 11. Thiết kế “ngân sách tác động” theo tenant và SLO

### 11.1. Từ quota tài nguyên sang budget đa chiều

Một ResourceQuota là một phần của **tenant budget**:

~~~text
Tenant "team-analytics"
├── Kubernetes:
│   ├── CPU/memory requests/limits
│   ├── Pod/PVC/Service/object counts
│   └── ephemeral storage requests/limits
├── Scheduling:
│   ├── nodepool batch
│   ├── max concurrent Jobs
│   └── allowed PriorityClasses
├── Network:
│   ├── egress budget
│   ├── gateway requests/s + max concurrency
│   └── allowed destinations
├── Storage:
│   ├── PVC capacity
│   ├── IOPS/throughput tier
│   └── object storage request/bytes budgets
├── Control plane:
│   ├── API calls/controller backoff
│   └── APF classification do platform quản lý
├── Shared backends:
│   ├── DB connections/query budgets
│   └── queue producer/consumer budgets
└── Observability:
    ├── log bytes, traces sampling
    └── metrics series/query concurrency
~~~

Không phải các trường trên đều được cấu hình bằng Kubernetes-native YAML. Nhiều ngân sách **thuộc gateway, DB, storage hoặc cloud platform**. Điều quan trọng là tài liệu hóa owner và cơ chế enforcement thực tại mỗi lớp.

### 11.2. SLO là của cả nhóm bị ảnh hưởng

Ví dụ:

~~~text
Tenant B payment API SLO:
  p99 < 250 ms cho 99.9% request thành công

Shared DB budget:
  B phải lấy được connection trong <= 25 ms

Shared storage SLO:
  read latency p99 < 20 ms trong phạm vi workload
~~~

Con số minh họa phải xuất phát từ capacity tests và business SLO. Đo noisy neighbor:

1. **Baseline:** B latency/throughput khi A không chạy heavy job.
2. **Normal overlap:** B khi A chạy mức được phép thông thường.
3. **Controlled peak:** A dùng đến ngân sách được phê duyệt trong sandbox/dedicated test.
4. **Recovery:** Sau khi A dừng tải, B phục hồi trong thời gian chấp nhận được.

Không dùng stress load vào production của tenant B để “chứng minh” isolation. Thử nghiệm peak phải có môi trường, consent, người giám sát và giới hạn rõ.

### 11.3. Fairness khác nhau giữa các use cases

| Mục tiêu | Chiến lược | Rủi ro khi áp sai |
| --- | --- | --- |
| **Phân chia công bằng giữa tenants** | Per-tenant quotas, weighted fair queues | Critical tenant có thể thiếu phần ưu tiên cần thiết |
| **Bảo vệ SLO quan trọng** | Priority tiers, dedicated capacity, reserved budgets | Batch có thể starvation nếu không có fairness floor |
| **Giảm chi phí** | Burst allowance, scheduled batch windows, autoscaling budgets | Scale-down quá mạnh gây cold-start latency |
| **Cách ly bảo mật** | Namespace/RBAC/PSA/network/node isolation | Tốn vận hành, vẫn còn shared cloud dependencies |
| **Đơn giản hóa quản trị** | Shared platform defaults + exceptions có review | Defaults có thể không phù hợp workload đặc thù |

Không có một ngưỡng CPU chung cho mọi ứng dụng. SLO-critical payments và long-running ETL cần các **profiles khác nhau**, nhưng phải có accountability/chargeback để tránh ưu tiên vĩnh viễn cho nhóm lớn tiếng nhất.

### 11.4. Mô hình tenant profile

Ví dụ **tài liệu thiết kế**, không phải Kubernetes API object:

~~~yaml
tenantId: team-analytics
owner: data-platform
environment: staging
kubernetes:
  namespaces:
    - analytics-staging
  cpuRequestsBudget: "4"
  memoryRequestsBudget: 8Gi
  podCountBudget: 30
  pvcCapacityBudget: 100Gi
scheduling:
  nodePool: batch
  maxConcurrentJobs: 4
network:
  gatewayRps: 100
  gatewayMaxInFlight: 20
  egressBudgetMiBPerHour: 1024
storage:
  performanceClass: standard
  backendIopsBudget: "platform-defined"
database:
  maxConnections: 40
observability:
  logIngestMiBPerHour: 512
  maxActiveSeries: 50000
approvals:
  - tenant-owner
  - platform-owner
~~~

Trường `tenantId`/`backendIopsBudget`/`gatewayRps` là schema governance **tự định nghĩa**, Kubernetes không tự đọc hoặc thực thi. Phải map từng field sang controller/API có hỗ trợ và test enforcement. Nếu thiếu backend capability, hãy ghi **“monitor-only”** rõ thay vì giả vờ có hard limit.

### 11.5. Ma trận “đã enforce” hay chỉ “đang quan sát”

| Budget | Policy declared? | Enforcement point | Evidence |
| --- | --- | --- | --- |
| CPU requests | Có | ResourceQuota admission | `used/hard`, quota denies |
| API server per-tenant fairness | Theo APF config | API server APF | Queue/request latency, 429 |
| Gateway RPS | Theo gateway policy | Ingress/API Gateway | 429/throttles per tenant |
| DB max connections | Theo DB/app config | Pooler/DB | Active/wait counts |
| Storage IOPS | Theo backend tier | CSI/storage service nếu hỗ trợ | IOPS/throttle/latency |
| Log ingest | Theo collector/backend | Pipeline tenancy limits | Drop/throttle counters |
| DNS QPS | Có thể chỉ monitor | CoreDNS/NodeLocal DNS hoặc app cache | QPS/latency, cache hits |

Ghi rõ khi **không có enforcement**, ai chịu trách nhiệm nếu quan sát thấy vượt mức. Một policy “max IOPS=1000” trong YAML tài liệu không chặn được volume thực nếu backend không áp.

### 11.6. Tenant ID và chargeback phải đáng tin

Nếu chi phí logs gắn tenant theo label `team` có thể tự sửa, nhóm có thể đổi label để chuyển phí. Một mô hình đáng tin cần:

- Mapping namespace → owner do platform quản lý.
- ServiceAccount/cloud IAM identity riêng cho backend.
- Labels chuẩn có admission validation và quyền sửa phù hợp.
- Source Git, billing reports, audit reconciliation.
- Cơ chế xử lý resources không có owner hoặc bị chuyển namespace.

**Chargeback chỉ có giá trị khi attribution có thể kiểm chứng**. Không đưa tất cả network egress vào namespace của Pod nếu NAT/gateway thực sự dùng chung mà thiếu telemetry identity.

## 12. Quan sát noisy neighbor: nhìn nguyên nhân, nạn nhân và dependency

### 12.1. Ba góc nhìn

Một dashboard chung cần theo dõi:

| Góc nhìn | Dữ liệu | Câu hỏi |
| --- | --- | --- |
| **Tenant nghi gây tải** | CPU, mem, disk writes, network tx, API QPS, logs ingest, DB calls | Ai tăng nhu cầu và ở thời điểm nào? |
| **Tài nguyên chung** | NIC saturation, disk latency, CoreDNS, API server APF, storage backend, DB queue | Chỗ nào đang bão hòa? |
| **Tenant bị ảnh hưởng** | p95/p99, error rate, queue age, Pod Ready, HPA desired vs available | Tác động tới trải nghiệm/SLO bao nhiêu? |

**Correlation không phải causation**. Hai nhóm có traffic cùng tăng vì chiến dịch marketing; không thể chỉ nhìn “A CPU tăng cùng lúc B chậm” rồi đổ lỗi A. Cần có telemetry chung theo dependency và timeline.

### 12.2. Tín hiệu node-level

Theo khả năng stack:

- Node disk utilization, read/write latency, IOPS, queue depth và filesystem pressure.
- Network interface throughput/packets/drops, conntrack entries/errors.
- Kubelet pod start/eviction, image pull latency.
- Node memory pressure, PID pressure, OOM/restarts.
- DaemonSet logging/monitoring CPU/memory/queue backlog.
- Số Pods Pending theo pool/node pressure.
- Storage mount/CSI attach/provision timings.

Tên metrics thay đổi theo exporter/CNI/CSI/cloud. **Không giả định một số liệu có sẵn trong mọi cluster**. Nếu metrics không có, platform cần bổ sung instrumentation trước khi khẳng định root cause.

### 12.3. Tín hiệu control-plane

- API request rate/latency phân loại theo verb/resource/user agent khi có thể.
- APF queues/rejects, priority level utilization.
- Etcd latency/size/compaction health.
- Admission webhook request latency/errors.
- CoreDNS QPS/cache hit/servfail.
- Controller reconcile errors/retries, watch reconnect storms.
- API 429 và client backoff behavior.

Mục đích là phân biệt “Pod B không được tạo vì quota” với “controller chậm vì API server bão hòa”.

### 12.4. Tín hiệu backend/egress

- DB connection active/wait, transaction latency, query wait, locks.
- Broker lag, queue depth, producer throttling.
- Object storage 429/503, request latency, bytes, cloud cost.
- Gateway 429/503, inflight requests và upstream saturation.
- Log ingestion dropped/throttled, traces sampling, metrics active series.
- Registry pull throttling, image pull failures.

Chỉ số cho backend phải có attribution theo identity/tenant nếu provider hỗ trợ. Khi không thể có phân tách, cân nhắc tách backend hoặc thêm gateway/proxy kiểm soát.

### 12.5. Timeline sự cố mẫu

~~~text
10:00  Tenant A khởi chạy batch-report (tải I/O cao)
10:02  Shared storage latency p99 tăng
10:03  Tenant B payment-db query latency tăng
10:04  Tenant B API p95 vượt SLO, retry rate tăng
10:05  B HPA scale từ 3 → 6 Pods
10:06  DB connections tăng thêm, B còn chậm hơn
10:08  A batch được tạm dừng theo quy trình
10:10  Storage latency giảm; B dần phục hồi
~~~

Đây là **timeline giả định**, không phải bằng chứng một Job cụ thể đã gây lỗi. Kết luận cần kiểm tra workload ID, node/backend và trace/query metrics; có thể có nguyên nhân khác đồng thời.

### 12.6. Định nghĩa một chỉ số ảnh hưởng giữa tenants

Nếu B p99 baseline là 150ms và khi A chạy batch B p99 là 300ms:

\[
\text{Tỷ lệ suy giảm latency B}
=\frac{300-150}{150}\times100\%=100\%.
\]

Chỉ số chỉ cho thấy **B chậm gấp đôi trong cửa sổ đo**, không tự chứng minh A là nguyên nhân hoặc phân biệt traffic pattern của B. Phải so sánh tải input và các dependency metrics cùng thời điểm.

### 12.7. Alert nên dựa SLO thay vì mức sử dụng đơn lẻ

Ví dụ điều kiện:

~~~text
IF:
  shared DB connection wait > threshold
  AND tenant B p99 latency vượt SLO
  AND tenant A connection usage đang chạm budget
THEN:
  cảnh báo backend contention
  link runbook và dashboards
~~~

Thay **threshold** bằng giá trị từ capacity test; không invent giá trị production. Alert không nên tự động xóa Pods của tenant A chỉ vì correlation. Các bước remediation có tác động phải có authorization, owner và rollback.

## 13. Lab an toàn: quota/limits theo namespace và suy luận tác động ngoài quota

### 13.1. Mục tiêu và ranh giới

Lab này **không dùng stress test**. Người học tạo tối đa hai Pods gần như không sử dụng CPU, để quan sát ResourceQuota/LimitRange **ở bước admission**. Sau đó đọc thông tin về node placement, NetworkPolicy và thảo luận tại sao quota Pods/CPU/memory/ephemeral storage **không chứng minh** băng thông, IOPS, DNS QPS hay backend isolation.

Bạn sẽ:

1. Kiểm tra context và quyền trên một namespace lab mới.
2. Tạo `ResourceQuota` giới hạn số Pods và budgets nhỏ.
3. Tạo `LimitRange` cung cấp CPU/memory defaults.
4. Tạo một Pod idle non-root với resource requests/limits rõ ràng.
5. Quan sát `used/hard`.
6. Gửi một Pod thứ hai **chỉ trong namespace lab**, dự đoán bị quota từ chối nếu budget Pod count đã đạt; nếu không bị từ chối, Pod vẫn là process ngủ không phát tải và phải được dọn.
7. Dùng lệnh chỉ đọc để phân biệt quota admission với node/network/storage telemetry.
8. Xóa **đúng các tài nguyên do lab tạo**.

**Không chạy network flood, `dd` trên PVC, disk benchmark, DNS storm, query DB, log spam hoặc API-list loop.** Những thao tác đó có thể gây ảnh hưởng thật tới các nhóm khác và không cần để học bài này.

### 13.2. Điều kiện tiên quyết

- Cluster sandbox/lab **được phép** và có một namespace riêng do người học sở hữu.
- Có quyền tạo/xóa ResourceQuota, LimitRange và Pod **trong đúng namespace lab**, hoặc platform owner hỗ trợ cấp sẵn.
- Có quyền quan sát Pod/quota/events; nếu không có quyền đọc node/metrics thì chỉ xem namespace.
- Image `busybox:1.36` được admission/registry cho phép, không cần pull image từ endpoint không được phê duyệt.
- Capacity đủ cho một Pod request **50m CPU và 32Mi memory**, limit 100m/64Mi, workload chỉ chạy `sleep`.
- Không có ứng dụng của người khác trong namespace lab; tên namespace nếu đã tồn tại phải được owner xác nhận.
- Không thay kubelet, CNI, quota controller, API server APF, StorageClasses hoặc node taints để làm lab.

Nếu không đủ điều kiện, thực hiện **bài tính toán trên YAML** ở mục 13.10 và không apply.

### 13.3. Preflight chỉ đọc

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace quota-noisy-neighbor-lab

# Quyền đánh giá theo namespace lab:
kubectl auth can-i create resourcequotas -n quota-noisy-neighbor-lab
kubectl auth can-i create limitranges -n quota-noisy-neighbor-lab
kubectl auth can-i create pods -n quota-noisy-neighbor-lab
kubectl auth can-i delete pods -n quota-noisy-neighbor-lab
~~~

Nếu namespace chưa tồn tại, lệnh `get namespace` có thể báo NotFound. Khi được phép và tên namespace chưa thuộc người khác:

~~~bash
kubectl create namespace quota-noisy-neighbor-lab
kubectl -n quota-noisy-neighbor-lab get pods,resourcequotas,limitranges
~~~

**Không tự tạo namespace trong production**. Kiểm tra owner, quota hiện hữu và admission policies trước khi apply.

### 13.4. File quota và LimitRange

Lưu thành `tenant-lab-budget.yaml`:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: small-budget
  namespace: quota-noisy-neighbor-lab
  labels:
    app.kubernetes.io/name: quota-noisy-neighbor-lab
spec:
  hard:
    pods: "1"
    requests.cpu: 100m
    limits.cpu: 300m
    requests.memory: 128Mi
    limits.memory: 256Mi
    requests.ephemeral-storage: 256Mi
    limits.ephemeral-storage: 512Mi
    services: "2"
    configmaps: "3"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: quota-noisy-neighbor-lab
  labels:
    app.kubernetes.io/name: quota-noisy-neighbor-lab
spec:
  limits:
    - type: Container
      min:
        cpu: 25m
        memory: 16Mi
      max:
        cpu: 500m
        memory: 256Mi
      defaultRequest:
        cpu: 50m
        memory: 32Mi
      default:
        cpu: 100m
        memory: 64Mi
~~~

Quota chỉ cho phép tối đa **một Pod được tính theo `pods`** trong namespace theo semantics của ResourceQuota (đặc biệt lưu ý Pod terminal không luôn được tính giống Pod active). CPU/memory/ephemeral budgets còn dư để minh họa **Pod count có thể chặn trước CPU**.

`LimitRange` có CPU/memory defaults cho containers thiếu khai báo, nhưng Pods mẫu phía dưới sẽ **khai báo explicit** để dễ tính và tránh khác biệt do defaulting. Đây là quota/limits dành cho lab, không gợi ý dùng trong production.

### 13.5. Pod A: chỉ ngủ, không phát tải

Lưu thành `tenant-lab-pod-a.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: idle-a
  namespace: quota-noisy-neighbor-lab
  labels:
    app.kubernetes.io/name: quota-noisy-neighbor-lab
    role: idle
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  activeDeadlineSeconds: 600
  terminationGracePeriodSeconds: 5
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: idle
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Pod có token automount tắt, chạy non-root, không network Service, không PVC/hostPath/hostNetwork và chỉ ngủ. `activeDeadlineSeconds: 600` giới hạn thời gian tồn tại của tác vụ, không phải bảo đảm xóa Pod object sau đúng 600 giây; dọn resource theo bước cuối.

### 13.6. Áp quota trước Pod

~~~bash
kubectl config current-context
kubectl -n quota-noisy-neighbor-lab get pods,resourcequotas,limitranges

kubectl apply -f tenant-lab-budget.yaml
kubectl -n quota-noisy-neighbor-lab describe resourcequota small-budget
kubectl -n quota-noisy-neighbor-lab describe limitrange container-defaults

kubectl apply -f tenant-lab-pod-a.yaml
kubectl -n quota-noisy-neighbor-lab get pod idle-a -o wide
kubectl -n quota-noisy-neighbor-lab describe resourcequota small-budget
~~~

**Kỳ vọng** sau khi Pod A được tạo và đang non-terminal:

~~~text
ResourceQuota pods: Used 1 / Hard 1
requests.cpu:     Used 50m / Hard 100m
limits.cpu:       Used 100m / Hard 300m
requests.memory:  Used 32Mi / Hard 128Mi
limits.memory:    Used 64Mi / Hard 256Mi
~~~

Output thực có thể khác do admission defaults, thời điểm cập nhật status, sidecar injection và policy cluster. **Đừng chạy tiếp nếu có workload/Pod của người khác hoặc Pod bị mutate với tài nguyên lớn ngoài dự tính**.

### 13.7. Pod B: thử hàng rào object count

Tạo `tenant-lab-pod-b.yaml` tương tự Pod A, **chỉ đổi `metadata.name: idle-b`**, vẫn có `activeDeadlineSeconds` và resource limits nhỏ. Để chạy lab tái lập dễ hơn, có thể lưu đầy đủ:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: idle-b
  namespace: quota-noisy-neighbor-lab
  labels:
    app.kubernetes.io/name: quota-noisy-neighbor-lab
    role: idle
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  activeDeadlineSeconds: 600
  terminationGracePeriodSeconds: 5
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: idle
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: 50m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Trước khi apply:

~~~bash
kubectl -n quota-noisy-neighbor-lab describe resourcequota small-budget
kubectl -n quota-noisy-neighbor-lab get pods
~~~

Nếu `pods: Used 1 / Hard 1` và Pod A vẫn non-terminal, việc tạo thêm Pod B thật **được kỳ vọng bị admission từ chối** vì `pods` quota. Chỉ trong sandbox đã được phê duyệt, có thể:

~~~bash
# Chỉ chạy khi đã xác nhận tên idle-b chưa tồn tại và Pod A còn active.
kubectl apply -f tenant-lab-pod-b.yaml

kubectl -n quota-noisy-neighbor-lab get pods
kubectl -n quota-noisy-neighbor-lab describe resourcequota small-budget
~~~

Nếu request báo `exceeded quota: small-budget` liên quan `pods`, đó là **kết quả mong đợi**. Nếu Pod B vẫn được tạo vì quota chưa thực thi, Pod A đã terminal hoặc cấu hình khác dự đoán, **không tạo thêm Pods**; dừng và điều tra. Pod B cũng chỉ ngủ, nhưng cần xóa trong cleanup.

**Lưu ý:** `--dry-run=server` có thể hữu ích để kiểm tra schema/admission; tuy nhiên không nên dùng duy nhất dry-run làm bằng chứng chính xác của **accounting quota liên quan objects đồng thời**. Thử nghiệm Pod B là một request tạo Pod có giới hạn trong namespace riêng, tuyệt đối không áp cho workload thật.

### 13.8. Vì sao lab không đo được IOPS và DNS QPS?

Quota đã chứng minh:

~~~text
Pod count = 1 hard → Pod thứ hai có thể bị reject
CPU/memory requests/limits có accounting
ephemeral-storage có requests/limits
~~~

Nhưng hoàn toàn **chưa chứng minh**:

~~~text
NIC bandwidth per tenant
Node disk IOPS limit
PVC read/write latency guarantee
CoreDNS QPS cap
API server request fairness của team
Log backend ingestion budget
DB connection/queue/object storage quota
~~~

Không có lý do gì phải tạo stress để “lấy bằng chứng thiếu quota”. Kết luận dựa vào **phạm vi tài liệu API của ResourceQuota và kiến trúc shared resources**; kiểm thử hiệu năng thật thuộc một capacity test được lập kế hoạch riêng.

### 13.9. Lệnh chỉ đọc bổ sung

~~~bash
kubectl -n quota-noisy-neighbor-lab get resourcequota small-budget -o yaml
kubectl -n quota-noisy-neighbor-lab get limitrange container-defaults -o yaml
kubectl -n quota-noisy-neighbor-lab get pod idle-a -o yaml
kubectl -n quota-noisy-neighbor-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n quota-noisy-neighbor-lab get networkpolicies

# Tùy quyền/cài metrics-server:
kubectl -n quota-noisy-neighbor-lab top pods
~~~

**Không chạy `kubectl get secrets -o yaml` hay dump kubeconfig/token** để phân tích quota. Nếu thiếu quyền đọc node/StorageClass/APF, nhờ platform owner cung cấp telemetry cần thiết, không tự xin cluster-admin.

### 13.10. Bài tính thay thế không cần cluster

Quota:

~~~text
pods hard:             1
requests.cpu hard:     100m
limits.cpu hard:       300m
requests.memory hard:  128Mi
limits.memory hard:    256Mi
~~~

Một Pod active:

~~~text
requests.cpu:     50m
limits.cpu:       100m
requests.memory:  32Mi
limits.memory:    64Mi
~~~

Hỏi: với hai Pod cùng cấu hình, requests CPU =100m (không vượt), memory =64Mi (không vượt), limits CPU=200m (không vượt), vậy vì sao Pod thứ hai bị chặn?

**Đáp án:** Do **`pods hard=1`**, một hạn mức object count độc lập với các ngưỡng CPU/memory. Các điều kiện quota liên quan phải đồng thời được đáp ứng.

Hỏi tiếp: nếu một Pod duy nhất mở 10.000 short-lived HTTP connections tới backend, ResourceQuota trong lab có tự từ chối từng connection không?

**Đáp án:** Không. Kubernetes CPU/memory/object quota không định nghĩa connection-rate limit. Cần gateway/network/backend control phù hợp.

### 13.11. Cleanup an toàn

~~~bash
kubectl config current-context
kubectl -n quota-noisy-neighbor-lab get pods,resourcequotas,limitranges

# Xóa hai Pod mẫu trước, dù pod B không được tạo.
kubectl delete -f tenant-lab-pod-b.yaml --ignore-not-found
kubectl delete -f tenant-lab-pod-a.yaml --ignore-not-found

# Xóa đúng ResourceQuota/LimitRange của lab.
kubectl delete -f tenant-lab-budget.yaml --ignore-not-found

kubectl -n quota-noisy-neighbor-lab get pods,resourcequotas,limitranges
~~~

Nếu chưa tạo file `tenant-lab-pod-b.yaml`, lệnh `kubectl delete -f` có thể báo lỗi đọc file; bỏ lệnh đó và xóa đúng Pod tên `idle-b` nếu nó tồn tại và thuộc bạn. Chỉ xóa namespace `quota-noisy-neighbor-lab` nếu chính bạn tạo riêng, đã kiểm kê không có resources người khác và được phép:

~~~bash
kubectl delete namespace quota-noisy-neighbor-lab
~~~

**Xóa namespace có thể xóa mọi resource bên trong**, không áp dụng trên namespace chung hoặc khi có PVC/Secret/workload của người khác. Không đụng node, policy cluster hoặc shared backends để dọn lab.

## 14. Runbook: tenant B chậm dù CPU/memory quota đều xanh

### 14.1. Bắt đầu từ triệu chứng và SLO của nạn nhân

Khi đội B báo latency p99 tăng hoặc Pods bị restart, đừng kết luận ngay “tenant A đang dùng quá quota”. Cần:

1. Xác nhận **thời điểm, loại request, dịch vụ và SLO bị ảnh hưởng**.
2. Kiểm tra thay đổi gần đây của chính tenant B: deploy, config, HPA, DB migrations.
3. Kiểm tra pod/node placement, DNS, network, storage, backend và API control plane có shared resource nào bão hòa.
4. Xác định **workload nào tương quan về thời gian** với bottleneck, theo identity/tenant.
5. Phân biệt **triệu chứng**, **root cause** và **chính sách giới hạn đang thiếu**.
6. Có biện pháp giảm áp lực **đúng scope** được owner phê duyệt, không xóa Pods người khác trước khi có bằng chứng.
7. Xác nhận B phục hồi và A vẫn hoạt động trong ngân sách đã thương lượng.

### 14.2. Sơ đồ chẩn đoán

~~~mermaid
flowchart TD
    A["Tenant B SLO suy giảm"] --> B{"Pod B đủ Ready/Available?"}
    B -->|Không| C["Pod status, scheduler, quota, storage mounts, admission, image pull"]
    B -->|Có| D{"Latency ở app hay dependency?"}
    D -->|App| E["CPU throttling, GC, queue, concurrency, retries"]
    D -->|Dependency| F{"Dependency nào đang bão hòa?"}
    F --> NET["Ingress/Egress/NIC/DNS"]
    F --> IO["PVC/CSI/node disk IOPS"]
    F --> API["API server/APF/webhook"]
    F --> DB["DB/cache/queue/external API"]
    F --> OBS["Logs/metrics/tracing backend"]
    NET --> G["Đối chiếu timeline, tenant attribution, quota enforcement"]
    IO --> G
    API --> G
    DB --> G
    OBS --> G
    E --> G
    C --> G
    G --> H["Mitigation scoped + đo phục hồi SLO"]
~~~

### 14.3. Bước 1 — Kiểm tra context và tenant namespace

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get deployments,statefulsets,daemonsets,jobs
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
kubectl -n TEN_NAMESPACE get resourcequota
kubectl -n TEN_NAMESPACE get limitrange
~~~

Nếu thiếu quyền một tài nguyên, dừng ở phạm vi được cho phép và nhờ platform owner. Không tự đọc secrets, cluster-wide audit logs hay thông tin tenant khác ngoài quyền.

### 14.4. Bước 2 — Quota có thật sự là nút chặn admission?

~~~bash
kubectl -n TEN_NAMESPACE describe resourcequota TEN_QUOTA
kubectl -n TEN_NAMESPACE describe limitrange TEN_LIMITRANGE
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Nếu message:

~~~text
exceeded quota: tenant-budget
requested: pods=1
used: pods=40
limited: pods=40
~~~

Đây là **quota admission deny** trên số Pod theo ví dụ. HPA/Deployment có thể mong thêm replicas nhưng API từ chối tạo Pod. Cách xử lý:

- Xem Pod terminal/stale resources và cleanup theo owner.
- Xem rollout `maxSurge`, HPA desired vs quota hard, Pod count đúng thời điểm.
- Đánh giá tăng quota nếu cluster/backends đủ capacity và được phê duyệt.
- Hoặc giảm workload, cân đối resources, sửa batch concurrency.

**Không xóa ResourceQuota** để thử nếu chưa xác định tenant ownership và impact.

### 14.5. Bước 3 — HPA desired tăng nhưng Available không tăng

~~~bash
kubectl -n TEN_NAMESPACE get hpa
kubectl -n TEN_NAMESPACE describe hpa TEN_HPA
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o wide
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.metadata.creationTimestamp
~~~

Phân loại:

| HPA/Deployment | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| HPA desired cao, quota reject Pod | `exceeded quota` | Object/resource quota, requests/defaults |
| Pod Pending | `FailedScheduling` | Nodes/affinity/taints/PVC/requests |
| Pod ContainerCreating lâu | `Pulling`/CSI events | Registry, network, storage, secrets |
| Pod Running nhưng not Ready | Probe/dependency errors | App startup/DB/DNS |
| Pods Ready tăng, B vẫn chậm | p99/DB/storage/gateway saturation | Shared dependencies |

**HPA chỉ điều chỉnh số replicas, không hứa capacity thật sự phục vụ request**. Tăng `maxReplicas` có thể làm shared backend tệ hơn nếu không có downstream budget.

### 14.6. Bước 4 — Disk I/O hoặc ephemeral pressure

Triệu chứng:

- Pod image pull lâu, filesystem latency cao.
- Kubelet báo disk pressure/eviction.
- CSI read/write latency tăng, PVC vẫn Bound.
- Log collector lag, node filesystem đầy hoặc churn.

Hỏi:

1. Tenant nào tăng disk read/write, log volume hoặc PVC activity?
2. Workloads đang cùng node/shared backend không?
3. `requests.ephemeral-storage`/`limits.ephemeral-storage` có được khai báo không?
4. StorageClass có performance tier phù hợp không?
5. Có shared RWX/NFS metadata bottleneck không?
6. Batch window có trùng request peak của B không?

**Đừng chẩn đoán bằng free disk capacity duy nhất**. Cần throughput/IOPS/latency/queue, không chỉ GiB đã dùng.

### 14.7. Bước 5 — Network/DNS/NAT

Triệu chứng:

~~~text
Ứng dụng B connect timeout / DNS SERVFAIL
Pod B CPU/memory bình thường
Ingress 5xx, upstream connect errors tăng
~~~

Kiểm tra:

- CoreDNS/NodeLocal DNS query latency, error rate và cache hit.
- NIC bytes/s, packets dropped, conntrack/NAT entries.
- NetworkPolicy changes hoặc gateway routing/endpoint health.
- Retry storms, short-lived connections, DNS lookup per request.
- Cloud NAT/network/egress quotas, gateway rate limit counters.

**NetworkPolicy default deny có thể gây timeout do bị chặn**, khác network saturation. Nếu traffic bị deny theo policy, sửa allowlist chính xác; nếu traffic được phép nhưng quá mức, cần rate/concurrency/throughput controls.

### 14.8. Bước 6 — Kubernetes API và admission/webhook bottleneck

Triệu chứng:

- Kubernetes API request latency tăng.
- Nhiều `429 Too Many Requests` hoặc client throttling.
- Controllers/Operator/GitOps reconcile chậm.
- ReplicaSets không tạo Pod dù quota chưa đầy.
- Webhook timeout hoặc validation failures.

Kiểm tra qua platform telemetry:

- APF classification/queue, request duration, rate per actor/UserAgent.
- Controller reconciliation/backoff, watch reconnects.
- Etcd latency, object counts/churn.
- Admission webhook latency/errors, certificate/DNS/Service.
- Những controllers tạo/update CRD quá nhiều.

Mitigation:

- Giảm polling sang informer/watch hợp lý.
- Throttle creation/reconciliation và retries ở tenant controller.
- Giới hạn access scope qua RBAC, không cấp list cluster-wide nếu không cần.
- Platform chỉnh APF/HA/capacity khi có bằng chứng và change approval.

**Không tự đổi FlowSchemas/PriorityLevelConfigurations production** chỉ để cho team của mình ưu tiên cao hơn; có thể làm các thành phần cluster-critical chậm hoặc lỗi.

### 14.9. Bước 7 — Shared backend

Nếu app B đợi DB/queue/Redis/external APIs:

| Bằng chứng | Có thể là bottleneck | Kiểm soát |
| --- | --- | --- |
| DB pool wait tăng, 429 hoặc connection errors | Too many connections | Pool budget, concurrency, DB capacity |
| Query latency/lock waits tăng | DB saturation/contention | Query profiling, isolation/maintenance windows |
| Queue lag tăng nhưng CPU worker thấp | Broker/disks/backend slow | Broker quotas, batching, downstream capacity |
| Redis evictions/hot-key spikes | Cache contention | Cache tier/keys/tenant limits |
| Object store 503/429 | Provider throttling | Per-identity rate, retry budget, queue |
| Registry image pull errors | Registry quota/network | Pull waves, cache/mirror, image size |

Đừng scale nhiều frontend Pods khi root cause là DB server đã saturated. Có thể cần **rate limit hoặc tạm ngưng batch** theo approved runbook.

### 14.10. Bước 8 — Log và metrics pipeline

Một nhóm A bật DEBUG:

~~~text
T+00: log rate A tăng
T+03: node log agent queue tăng
T+05: log backend throttling
T+07: monitoring của B có dữ liệu trễ, dashboard timeout
~~~

Giải pháp:

- Giảm log verbosity/sampling ở A.
- Áp ingest budgets và fair queuing theo tenant.
- Điều chỉnh retention/indexing và metrics cardinality.
- Cảnh báo mất log, không chỉ dựa ingestion accepted.
- Bảo vệ dữ liệu nhạy cảm trong debug logs.

Nếu giảm log làm mất dữ liệu điều tra sự cố, cần cân bằng loại dữ liệu ưu tiên và retention; không drop mọi security audit để giảm chi phí.

### 14.11. Bước 9 — Chọn mitigation theo tác động nhỏ nhất

**Thứ tự ưu tiên:**

1. Dừng nguyên nhân bất thường do owner quản lý: tight retry loop, DEBUG logs, batch concurrency.
2. Áp rate/concurrency budget cụ thể ở gateway/DB/queue/backend.
3. Giảm tải batch theo schedule hoặc ưu tiên traffic critical.
4. Tách nodepool/storage tier/backend nếu shared contention lặp lại.
5. Tối ưu requests/limits/quota/capacity khi đó thực sự là giới hạn.
6. Platform cân nhắc nâng tài nguyên chung nếu bottleneck là capacity thật.

Mọi mitigation có side effect: giảm batch có thể làm trễ nghiệp vụ A; tăng quota có thể tăng bill; đổi network policy có thể mở network path; di chuyển nodepool có thể làm Pods Pending. **Ghi owner, rollback và điều kiện phục hồi SLO**.

### 14.12. Bước 10 — Xác minh phục hồi và ngăn tái diễn

Sau thay đổi, cần thấy:

- SLO B phục hồi, không chỉ CPU bình thường.
- Shared backend latency/queue giảm.
- Tenant A còn hoạt động trong budget đã thống nhất.
- Không tăng errors/drop rate hoặc tạo SLO regression ở một tenant khác.
- Enforcements/budgets được ghi trong source of truth.
- Có alert khi quay lại tình trạng cũ.
- Postmortem chỉ ra cơ chế nào thiếu: requests/limits, APF, DB budgets, log quotas, nodepool isolation hay identity attribution.

**Đừng tuyên bố kết thúc incident chỉ vì đã xóa bớt Pod A** nếu nguyên nhân là query, gateway hoặc upstream API chung vẫn đang nghẽn.

## 15. Case study: batch tenant A làm tăng latency của tenant B dù quota đều hợp lệ

### 15.1. Kiến trúc

Một cluster có:

~~~text
team-analytics namespace:
  CronJob export-daily
  6 worker Pods khi chạy
  mỗi Pod request CPU 100m, memory 256Mi
  PVC 50Gi StorageClass standard
  ResourceQuota requests.cpu hard=2, requests.memory hard=4Gi
  ResourceQuota requests.storage hard=100Gi

team-payments namespace:
  Deployment payment-api 3 replicas
  StatefulSet payment-db với PVC trên storage backend chung
  ResourceQuota requests.cpu hard=6, requests.memory hard=12Gi

Shared:
  storage backend tier "standard"
  node network + log collection
  observability backend
~~~

Đây là **kiến trúc giả định** để phân tích cách ly hiệu năng, không phải một cluster thực.

### 15.2. Timeline giả định

| Thời điểm | Quan sát | Điều cần chú ý |
| --- | --- | --- |
| 09:00 | A bắt đầu `export-daily`, 6 Pods đều trong quota | Quota không bị vi phạm |
| 09:02 | A tăng storage writes và metadata operations | Shared storage I/O |
| 09:03 | Shared storage read latency p99 tăng 8ms→60ms | Backend đang nghẽn |
| 09:04 | B `payment-db` query latency tăng | B dùng chung backend |
| 09:05 | B payment-api p99 180ms→640ms | SLO B vượt ngưỡng |
| 09:06 | B HPA scale 3→6 (nếu CPU/tín hiệu phù hợp) | Pod count tăng, I/O bottleneck chưa biến mất |
| 09:07 | A log rate tăng mạnh, collector queue kéo dài | Shared observability pressure |
| 09:10 | Platform xác minh I/O contention; A owner giảm batch concurrency theo runbook | Mitigation có phê duyệt |
| 09:15 | Storage latency giảm, B p99 về gần baseline | Kiểm chứng phục hồi |

Các giá trị **chỉ minh họa**. Không được suy causal attribution từ timeline một mình; phải có storage backend IOPS/latency metrics và mapping volumes/tenants đáng tin.

### 15.3. Tại sao ResourceQuota không cứu được?

Tenant A dùng:

~~~text
CPU requests = 6 × 100m = 600m < quota 2 CPU
Memory requests = 6 × 256Mi = 1536Mi < quota 4Gi
PVC requested storage = 50Gi trong quota được cấp
~~~

Nhưng **I/O rate của PVC** có thể bão hòa backend cùng nhóm B. Quota CPU/memory/PVC capacity không cap random read/write IOPS.

Điều đó không chứng minh ResourceQuota vô dụng: nó vẫn ngăn một số loại chiếm dụng tài nguyên. Nó chỉ **không đủ** cho vấn đề cụ thể này.

### 15.4. Vì sao tăng HPA của B chưa chắc hiệu quả?

Nếu payment-api chậm chủ yếu vì query từ payment-db mất 60ms thay vì 8ms, thêm API Pods có thể:

- Tạo thêm DB connections.
- Tăng số request in-flight tới database.
- Tăng retries khi timeout.
- Không làm storage backend có thêm IOPS.
- Làm đỉnh queue cao hơn.

HPA là cơ chế tăng capacity ở một tầng, nhưng root bottleneck ở storage của tầng khác. **Không có công thức số replicas nào giải quyết được backend đã bão hòa mà không có kiểm soát tải/capacity phía backend**.

### 15.5. Kiểm tra bằng chứng trước khi hành động

Runbook:

1. B xác nhận p99/5xx/query latency tăng từ 09:04.
2. A xác nhận Job lịch 09:00 và write pattern đổi sau release.
3. Platform đối chiếu `StorageClass` và backend volumes/shared pools.
4. Volume metrics cho thấy A I/O tăng cùng lúc total backend queue depth tăng.
5. Không có network outage, CPU throttling, DNS failure hoặc DB lock storm khác giải thích cùng dấu hiệu.
6. A owner đồng ý giảm concurrency hoặc chuyển Job sang window khác.
7. Quan sát shared storage latency giảm và B p99 phục hồi.

**Không truy cập PVC hoặc dữ liệu của A/B ngoài quyền chỉ để chứng minh ai có lỗi.** Evidence về IOPS/latency/namespace/pod UID thường đủ, không cần xem nội dung dữ liệu.

### 15.6. Mitigation trước mắt

Có thể:

- Giảm `parallelism` hoặc worker concurrency của `export-daily` theo mức được duyệt.
- Giới hạn I/O ở backend/storage tier nếu CSI/cloud hỗ trợ và không gây ảnh hưởng bất ngờ.
- Dời batch sang giờ thấp điểm, nếu business deadline cho phép.
- Cân đối HPA B và DB pool để tránh khuếch đại khi DB chậm.
- Giảm log verbosity không cần thiết của batch.
- Thực hiện controlled rollback của batch release nếu nó đã thay đổi I/O pattern.

**Không delete Pods của A bằng quyền platform ngay lập tức** trừ khi incident command và runbook cho phép; có thể gây lỗi dữ liệu/Job cần phục hồi.

### 15.7. Thiết kế phòng ngừa dài hạn

Sau postmortem:

| Vấn đề | Control mới | Bằng chứng |
| --- | --- | --- |
| Shared I/O contention | Tách storage performance pools hoặc per-tenant IOPS budget | Volume metrics, I/O throttle |
| Batch chạy trùng peak | Job scheduling window/concurrency cap | Job start/active concurrency |
| Log burst | Per-tenant log ingest budget, sampling | Collector dropped/throttled, retained events |
| B API tăng Pods khi DB chậm | Downstream-aware concurrency limits | DB pool wait và p99 |
| Thiếu attribution IOPS | Volume/PVC→tenant mapping đáng tin | Dashboards and chargeback |
| Không có cảnh báo sớm | Alert storage queue depth + B p99 | Phát hiện trước outage |
| Nhiều nhóm trên một backend nhỏ | Capacity planning / service tier segmentation | SLO tests theo overlap profiles |

**Tách node pool** có thể giảm node-local disk contention, nhưng nếu hai PVC tiếp tục dùng **chung storage array**, node separation không giải quyết backend IOPS. Cần biết chính xác **tài nguyên nào đang thực sự chia sẻ**.

### 15.8. Kết quả chấp nhận sau thay đổi

Trong bài kiểm thử có kiểm soát:

~~~text
A hoàn thành batch theo deadline mới
B p99 không vượt SLO quá error budget
Storage I/O queue nằm trong năng lực backend
Log ingestion không kéo theo mất dữ liệu B
Không Pod/PVC nào bị eviction ngoài dự kiến
Quota và RBAC không bị nới quyền vô thời hạn
~~~

Không cần mọi throughput đạt cực đại. Mục tiêu multi-tenancy là **mức dịch vụ dự đoán được và không ảnh hưởng bất hợp lý giữa tenants**.

### 15.9. Bài học

Một tenant có thể:

1. Tuân thủ quota CPU/memory.
2. Không vượt PVC capacity.
3. Không có Pod Pending.
4. Vẫn gây ảnh hưởng nặng tới nhóm khác qua I/O, DNS, network hoặc backend.

**Ngăn noisy neighbor là bài toán lập ngân sách và cách ly đa chiều**, chứ không phải chỉ nâng `requests.cpu` hoặc giảm `limits.memory`.

## 16. Những hiểu nhầm thường gặp về cách ly và quota

**“Mỗi namespace có CPU/memory quota thì các nhóm không ảnh hưởng nhau.”** Sai. Vẫn chia sẻ NIC, disk I/O, API server, DNS, storage, logging và backends.

**“ResourceQuota là một giới hạn runtime toàn diện.”** Sai. Nó chủ yếu kiểm soát resource accounting/admission theo các tài nguyên được hỗ trợ, không tự cap mọi hoạt động khi Pod đã chạy.

**“CPU limit 100m nghĩa Pod chỉ tạo được số request/s nhỏ.”** Sai. I/O-bound workload có thể tạo nhiều network connections/API requests với CPU thấp.

**“Memory limit chặn Pod sử dụng băng thông node.”** Sai. Memory limit không phải network bandwidth limit.

**“ResourceQuota pods=10 bảo đảm API server không chịu request storm.”** Sai. Một Pod có thể gọi nhiều API operations, tạo event/watcher load.

**“Quota ConfigMaps=100 giới hạn tốc độ tạo/xóa ConfigMap.”** Sai. Nó giới hạn object count theo quota accounting, không tự giới hạn API create/delete QPS.

**“LimitRange tự giới hạn tổng tài nguyên namespace.”** Sai. LimitRange chủ yếu kiểm soát defaults/min/max ở cấp đối tượng, còn tổng budget cần ResourceQuota/cơ chế khác.

**“QoS Guaranteed bảo đảm IOPS, network bandwidth và p99.”** Sai. QoS class Kubernetes chủ yếu liên quan CPU/memory requests/limits/eviction semantics.

**“PVC requests.storage 20Gi bảo đảm 20Gi và IOPS riêng.”** Sai. Dung lượng được yêu cầu không đồng nghĩa performance isolation.

**“PVC Bound chứng minh volume không bị nghẽn.”** Sai. Bound là trạng thái binding/provisioning, không đo throughput/latency.

**“ephemeral-storage limit luôn chặn I/O ngay từ byte đầu.”** Sai. Kubelet accounting/eviction không đồng nghĩa IOPS shaping, và có monitoring/layout caveats.

**“emptyDir.sizeLimit là trần MB/s.”** Sai. Nó đề cập dung lượng, không phải throughput.

**“Chỉ cần tách nodepool sẽ hết mọi noisy neighbor.”** Sai. API server, DNS, cloud storage, log backends và DB vẫn có thể chung.

**“Toleration khiến Pod buộc chạy ở node có taint.”** Sai. Toleration cho phép scheduling xét node đó; muốn bắt buộc pool cần affinity/nodeSelector phù hợp.

**“Taint/toleration là ranh giới an ninh mạnh ngay cả khi tenant tự sửa Pod spec.”** Sai. Cần admission/RBAC giới hạn placements và quyền node/SA.

**“PriorityClass cao bảo đảm ứng dụng không bị ảnh hưởng bởi disk I/O.”** Sai. Scheduler priority/preemption không tạo IOPS hay cloud quota.

**“PodDisruptionBudget ngăn mọi Pod eviction.”** Sai. PDB chủ yếu điều tiết voluntary disruption, không bảo đảm tránh node pressure/hardware failure.

**“NetworkPolicy default-deny giới hạn request rate của kết nối được phép.”** Sai. NetworkPolicy chuẩn điều tiết reachability, không phải RPS/bandwidth shaping.

**“NetworkPolicy luôn áp cho hostNetwork Pod như Pod CNI thông thường.”** Không chắc. Phụ thuộc CNI/datapath; cần kiểm thử.

**“Gateway rate limit bảo vệ tất cả traffic trong cluster.”** Sai. East–west hoặc egress có thể bypass gateway nếu không được kiểm soát đúng.

**“Chỉ cần limit RPS là backend luôn an toàn.”** Sai. Slow requests và concurrency/queue depth có thể làm cạn connection/thread pools.

**“CPU quota tự bảo vệ CoreDNS.”** Sai. App có thể DNS lookup nhiều với CPU thấp; cần caching, retry budgets và DNS telemetry.

**“CoreDNS scale-out vô hạn giải quyết DNS loop.”** Sai. Nguồn query bất thường/retries vẫn gây áp lực shared network/backend.

**“APF là ResourceQuota cho mỗi namespace.”** Sai. API Priority and Fairness điều tiết request concurrency/queuing theo FlowSchema/PriorityLevelConfiguration, khác quota CPU/object.

**“APF quản lý cả request rate đến Postgres.”** Sai. APF thuộc Kubernetes API server, không phải DB gateway.

**“Dùng informer có nghĩa không còn load API.”** Sai. Informers vẫn watch/list/reconnect; thiết kế sai có thể tạo thừa watches và events.

**“Không thấy Pod CPU cao nghĩa không có noisy neighbor.”** Sai. Có thể do I/O/network/API/observability/external backend.

**“Log rotation đã giới hạn tốc độ ghi log.”** Sai. Rotation chỉ quản dung lượng/lifecycle, Pod vẫn có thể ghi rất nhanh.

**“Metrics có user_id/request_id label giúp debug mà không tốn tài nguyên.”** Sai. High cardinality có thể làm bão hòa metrics backend.

**“Namespace RBAC đồng nghĩa có quyền xem mọi logs/traces backend.”** Sai. Observability cần multi-tenant authn/authz riêng.

**“HPA maxReplicas=8 nghĩa DB không thể có hơn tám connections.”** Sai. Mỗi Pod có pool nhiều connections; Jobs/others cũng dùng DB.

**“HPA scale đúng thì workload SLO chắc đạt.”** Sai. Replica Ready có thể tăng nhưng downstream backend vẫn bão hòa.

**“Node autoscaler cấp node mới làm PVC backend nhanh hơn.”** Không chắc. Nodes mới không thay đổi giới hạn storage array hay DB.

**“CronJob concurrencyPolicy Forbid giới hạn mọi Jobs trong namespace.”** Sai. Nó chủ yếu ảnh hưởng các Jobs của cùng CronJob theo semantics controller.

**“Kubernetes quota một namespace tự là quota cấp team xuyên nhiều namespaces.”** Sai. Cần governance/hierarchical quotas hoặc budget riêng.

**“ServiceAccount ở namespace riêng tự tạo cloud API rate limit riêng.”** Không chắc. Nếu dùng cùng cloud identity/API key, provider vẫn có thể thấy một consumer chung.

**“Xóa Pod nhóm A là cách xác nhận A gây ra sự cố.”** Không phù hợp. Có thể phá nghiệp vụ/dữ liệu; cần bằng chứng, approval và phương án ít rủi ro.

**“Thấy hai metric tăng cùng lúc chứng minh causal impact.”** Sai. Cần dependency traces, backend saturation, controls và so sánh tải.

**“Tăng mọi resource quota là giải pháp cho Pending.”** Sai. Pending có thể do node/affinity/PVC; quota admission là một nhóm nguyên nhân khác.

**“Tăng maxReplicas luôn an toàn vì tenant đã có CPU quota.”** Sai. Scale-out có thể tăng DB connections, registry pulls, logging và API traffic.

**“Chỉ đọc SLO của nhóm A là đủ đánh giá noisy neighbor.”** Sai. Phải quan sát nhóm B và shared dependency.

**“Dán nhãn tenant-id là đủ cho chargeback/enforcement.”** Không nếu nhãn dễ bị tự sửa; cần identity và nguồn ownership đáng tin.

**“Tách namespace bảo mật mạnh bằng cluster riêng là không bao giờ cần.”** Sai. Với trust boundary cao, node/cluster/backend riêng có thể là yêu cầu.

## 17. Bài tập tự kiểm tra và đáp án gợi ý

### Bài tập 1 — Đếm tài nguyên theo quota

Namespace có:

~~~yaml
hard:
  requests.cpu: "2"
  requests.memory: 4Gi
  pods: "5"
~~~

Hiện có 4 Pod active, mỗi Pod request 200m CPU và 256Mi memory. Pod thứ năm request 500m CPU, 1Gi memory. Trên các quota này có vượt hard không?

**Gợi ý đáp án:** Tổng CPU `4×200m+500m=1300m≤2000m`; memory `4×256Mi+1024Mi=2048Mi≤4096Mi`; count Pods=5, bằng hard. **Không vượt ba quota này** nếu không có quota/admission ràng buộc khác. Scheduling/capacity vẫn có thể chặn.

### Bài tập 2 — Một quota chặn tất cả

Giữ hard quota ở bài 1, nhưng namespace đã có 5 Pod active, CPU mới dùng 800m. Một Pod request 50m CPU và 32Mi memory có tạo được không?

**Gợi ý đáp án:** Không theo `pods hard=5` nếu Pod được tính là active và quota đã dùng=5; CPU/memory còn dư không làm quota Pod count biến mất.

### Bài tập 3 — Quota tính toán có giới hạn DB QPS không?

Một Pod có limit CPU 100m, làm nhiều I/O-bound SQL queries. CPU chỉ 80m nhưng DB toàn cluster đã bão hòa. Có phải Kubernetes ResourceQuota đang bảo đảm DB fairness không?

**Gợi ý đáp án:** Không. Cần pool, per-tenant connection/query budgets, throttling/backpressure ở app/DB và có thể tách backend.

### Bài tập 4 — LimitRange khác ResourceQuota

Namespace có LimitRange default CPU request=100m/container nhưng không có ResourceQuota. Tổng CPU requests của namespace tự bị chặn tại 10 CPU không?

**Gợi ý đáp án:** Không. LimitRange đặt/default resource fields per container/Pod theo rules, không tự định ngân sách tổng 10 CPU. Cần ResourceQuota hoặc tenant governance khác.

### Bài tập 5 — QoS và IOPS

Pod `Guaranteed` có CPU/memory requests bằng limits. Có thể cam kết 500 IOPS cho PVC chỉ dựa QoS class không?

**Gợi ý đáp án:** Không. QoS class Kubernetes không bảo đảm storage IOPS; cần performance tier/QoS từ storage backend và monitoring.

### Bài tập 6 — PVC capacity và latency

PVC `20Gi` chỉ dùng 4Gi, nhưng read latency p99 lên 120ms. Có hợp lý không?

**Gợi ý đáp án:** Có. Capacity usage và I/O latency là đại lượng khác; backend IOPS/queue, network/storage topology và workload pattern có thể gây nghẽn.

### Bài tập 7 — Ephemeral storage

Container có `ephemeral-storage: 1Gi` limit. Nó có thể ghi 100MiB/s trong một khoảng ngắn trước khi chạm 1Gi không?

**Gợi ý đáp án:** Có thể. Storage limit không phải throughput cap; kubelet accounting/eviction có thời gian và điều kiện riêng.

### Bài tập 8 — Log rotation

Platform cấu hình container log rotation 10MiB/file. Job tiếp tục ghi 100MiB/min. Node disk I/O sẽ tự giảm xuống 10MiB/min không?

**Gợi ý đáp án:** Không. Rotation giới hạn vòng đời/kích thước files, không giảm tốc độ ghi ở nguồn. Cần điều chỉnh log level/sampling/agent ingest budget.

### Bài tập 9 — NetworkPolicy

NetworkPolicy chỉ cho Pod frontend gọi Service backend TCP/8080. Có bảo đảm frontend chỉ gửi 100 req/s không?

**Gợi ý đáp án:** Không. NetworkPolicy chủ yếu quyết định reachability/ports; rate limit cần gateway/mesh/app/proxy/backend nếu hỗ trợ.

### Bài tập 10 — Default deny không phải sửa mọi lỗi

Tenant B timeouts tới DNS sau khi default-deny egress được áp. Có nên tăng CPU quota cho B không?

**Gợi ý đáp án:** Trước hết kiểm tra allow rules DNS/NodeLocal DNSCache, CNI, endpoint, policy; tăng CPU quota không tạo network connectivity.

### Bài tập 11 — DNS noisy neighbor

Tenant A lookup DNS mới cho từng HTTP request, CoreDNS latency tăng và tenant B gặp SERVFAIL. Hãy nêu ba cách giảm tác động.

**Gợi ý đáp án:** Connection reuse/DNS cache với TTL phù hợp, backoff/retry budget, quan sát CoreDNS/NodeLocal DNSCache, platform capacity hoặc tách workload tùy case.

### Bài tập 12 — API list storm

Controller A có `list pods` toàn cluster và gọi API mỗi 100ms. Quota `pods: 10` trong namespace A có giới hạn được API QPS của controller không?

**Gợi ý đáp án:** Không. Quota Pods hạn chế object count, không rate API LIST. Cần informers/watch đúng scope, client-side backoff và platform APF/capacity.

### Bài tập 13 — API Priority and Fairness

APF có hạn chế DB connections giữa tenant A và B không?

**Gợi ý đáp án:** Không. APF điều tiết requests Kubernetes API server, không phải traffic Postgres. DB cần limits/pools/backend controls riêng.

### Bài tập 14 — Quota object count và churn

Namespace luôn chỉ có 20 ConfigMaps nhưng Job tạo/xóa lại 20 ConfigMaps hàng nghìn lần mỗi giờ. Quota `configmaps: 30` có thể vẫn xanh không?

**Gợi ý đáp án:** Có. Đếm objects hiện hữu khác write QPS/churn; API server/etcd/admission/audit vẫn chịu tải.

### Bài tập 15 — Admission webhook trở thành bottleneck

Tenant A tạo hàng nghìn Pods, webhook validation chậm, nhóm B rollout trễ. Cần kiểm tra tầng nào?

**Gợi ý đáp án:** Webhook Service health/latency/timeout/match scope, API requests, event rates, client backoff và batching. Không quy ngay CPU quota của B.

### Bài tập 16 — Metrics cardinality

App tạo metric với label `request_id` luôn unique. Điều gì xảy ra nếu có 100.000 requests với 100.000 giá trị khác nhau?

**Gợi ý đáp án:** Có thể tạo ít nhất 100.000 series/label combinations cho metric đó (tùy labels khác), gây memory/ingest/query costs cao. Dùng route/method/status labels thấp cardinality, để request_id trong traces/logs phù hợp.

### Bài tập 17 — Log quota monitoring-only

Tài liệu tenant ghi budget log 500MiB/ngày nhưng backend không có ingestion limit và không cảnh báo. Có phải hard quota đã enforce không?

**Gợi ý đáp án:** Không. Đây chỉ là ngân sách trên giấy. Cần collector/backend enforcement và evidence hoặc ghi rõ monitor-only.

### Bài tập 18 — NodeSelector và toleration

Pod có toleration `dedicated=batch:NoSchedule` nhưng không có nodeSelector. Nó có chắc chạy ở nodepool batch không?

**Gợi ý đáp án:** Không. Toleration cho phép Pod được xét trên tainted nodes, không buộc placement; cần required node affinity/nodeSelector, kiểm soát admission.

### Bài tập 19 — Nodepool không tách storage

Tenant A và B ở nodepools khác nhau nhưng hai PVC ở cùng storage backend. B còn bị ảnh hưởng IOPS của A không?

**Gợi ý đáp án:** Có thể. Nodepool giảm contention node-local, không thay backend IOPS. Cần storage pool/tiers/QoS hoặc concurrency budgets.

### Bài tập 20 — PDB và node disk pressure

Pod B có PodDisruptionBudget `minAvailable: 2`, node bị disk pressure và Pod bị eviction. PDB có bảo đảm eviction không xảy ra không?

**Gợi ý đáp án:** Không. PDB điều tiết voluntary disruptions như drain; không chặn mọi eviction do node resource pressure/hardware failures.

### Bài tập 21 — PriorityClass và công bằng

Tenant A batch Job đặt PriorityClass rất cao, Pod B bị preempt khi thiếu CPU. Đây có phải cách “phân chia công bằng” mặc định không?

**Gợi ý đáp án:** Không. Priority/preemption có thể ưu tiên workload quan trọng nhưng dễ làm tenant khác mất SLO nếu lạm dụng. Cần policy ai dùng PriorityClass nào, nodepool/headroom và batch scheduling.

### Bài tập 22 — DB pool và HPA

HPA maxReplicas=12, mỗi Pod mở tối đa 25 DB connections, ngân sách tenant tại DB là 200. Có vi phạm ngân sách tiềm tàng không?

**Gợi ý đáp án:** Có. `12×25=300>200`; phải giảm per-Pod pool/concurrency, max replicas hoặc dùng pooler/tenant budget đã test. 300 là trần theo cấu hình giả định, không phải số connections chắc đang mở.

### Bài tập 23 — RPS và concurrency

Gateway giới hạn 100 RPS nhưng mỗi request giữ một DB connection 10 giây. Có thể có khoảng bao nhiêu requests in-flight ở trạng thái ổn định nếu đạt 100 RPS?

**Gợi ý đáp án:** Theo Little's Law, `L≈100×10=1000` requests in-flight. Vì vậy giới hạn RPS **không thay** concurrency budget; cần limit in-flight/queue và timeout.

### Bài tập 24 — Retry storm

External API trả 429, controller A retry tức thì không backoff. Tenant B cũng dùng API key đó bị lỗi. Cần sửa gì?

**Gợi ý đáp án:** Retry có backoff+jitter, tôn trọng Retry-After khi có, shared/per-tenant budget, circuit breaker và identities riêng nếu hỗ trợ.

### Bài tập 25 — Shared cloud identity

Hai namespaces có ServiceAccounts Kubernetes khác nhau nhưng cùng map tới một cloud IAM role/API key. Nhà cung cấp throttles theo IAM identity. Có độc lập quota không?

**Gợi ý đáp án:** Không chắc; provider có thể coi là cùng một consumer. Cần distinct backend identity/quota attribution nếu cần isolation thực.

### Bài tập 26 — Registry pull spike

Một nhóm tạo 200 Pods cùng lúc cần image 1Gi, registry bị throttled. Nhóm khác có image pull chậm. CPU/memory quota đã đạt mục tiêu bảo vệ registry chưa?

**Gợi ý đáp án:** Không. Cần rollout waves, limit concurrent Pod creates, image optimization/cache/mirrors, registry/network capacity và identity-aware pull budgets.

### Bài tập 27 — CronJob ConcurrencyPolicy

Hai CronJobs cùng namespace, mỗi Job giới hạn `concurrencyPolicy: Forbid`. Có phải chỉ một Job trong cả namespace được chạy đồng thời không?

**Gợi ý đáp án:** Không. Forbid điều tiết jobs thuộc từng CronJob, không tạo global namespace concurrency quota. Cần batch queue/tenant quotas/scheduler ngoài.

### Bài tập 28 — Node autoscaling

HPA desired từ 4 lên 20, 16 Pods Pending. Node autoscaler đang cấp node. Có chắc DB và observability backends chịu được 20 Pods không?

**Gợi ý đáp án:** Không. Node capacity khác downstream capacity. Phải tính DB pools, log ingest, DNS, registry, request/concurrency budgets và SLO.

### Bài tập 29 — Tenant budget xuyên namespaces

Team A có ba namespaces, mỗi namespace quota requests.cpu=4 CPU. Team A có trần tổng 4 CPU không?

**Gợi ý đáp án:** Không. Tổng khả năng request có thể tới 12 CPU theo những quota độc lập này, tùy other constraints. Muốn tổng team budget cần governance/hierarchical quota/cơ chế tổng hợp.

### Bài tập 30 — Cách ly RBAC và storage

Tenant A có namespace riêng và RBAC không đọc được Pod B, nhưng cả hai dùng một NFS server. A có thể làm B chậm khi phát nhiều metadata operations không?

**Gợi ý đáp án:** Có. API RBAC không cách ly hiệu năng NFS. Cần server quotas/performance tiers, fair-share I/O hoặc tách shares/pools.

### Bài tập 31 — NetworkPolicy và security

Nodepool batch có taint, nhưng người dùng được tự set toleration/nodeSelector và chạy privileged Pods. Nodepool đó đã là strong tenancy boundary chưa?

**Gợi ý đáp án:** Chưa. Cần admission hạn chế placement, RBAC, Pod Security, kiểm soát ServiceAccount/host access và có thể cluster riêng với tenants không tin cậy.

### Bài tập 32 — Noisy neighbor và lỗi mạng

Pod B DNS lookup timeout ngay sau khi NetworkPolicy thay đổi; CoreDNS QPS vẫn bình thường. Nên nghi nguyên nhân gì trước?

**Gợi ý đáp án:** Policy egress/DNS reachability, NodeLocal DNSCache addresses, CNI enforcement, không mặc định DNS saturation. Xem policy changes và network telemetry.

### Bài tập 33 — Policy bypass qua label

Gateway rate limiter lấy tenant từ header `X-Team` do client tự ghi. Vì sao nguy hiểm?

**Gợi ý đáp án:** Client có thể mạo danh nhóm khác để vượt budget. Quota key phải gắn với authenticated identity/verified claim, không chỉ header không tin cậy.

### Bài tập 34 — Admission quota mà Pod vẫn chậm

Pod A có ResourceQuota trong quota, Pod B vẫn chậm. Có nên tăng ResourceQuota của B làm bước đầu?

**Gợi ý đáp án:** Không nếu chưa có bằng chứng quota đang chặn Pod/resource. Cần điều tra shared network/storage/API/backends, app bottleneck và SLO.

### Bài tập 35 — APF sửa sai

Một operator A tạo request storm, admin nâng APF priority của toàn bộ group A lên mức cao nhất. Có thể làm nhóm B tệ hơn không?

**Gợi ý đáp án:** Có. APF tuning không đúng có thể làm nhóm khác và cluster-critical traffic chậm. Ưu tiên sửa client polling/backoff/scope, platform APF review có monitoring.

### Bài tập 36 — Log drop và trạng thái hệ thống

Sau khi bật ingest rate limit cho team A, backend hết nghẽn nhưng security audit logs của A bị drop. Có thể coi mitigation hoàn chỉnh không?

**Gợi ý đáp án:** Chưa. Cần bảo vệ đường audit quan trọng, phân loại telemetry theo mức cần thiết, alert dropped data, retention/priority và chi phí phù hợp.

### Bài tập 37 — Tính suy giảm latency

Tenant B p99 baseline 120ms, khi A batch chạy tăng lên 300ms. Tỷ lệ tăng là bao nhiêu?

**Gợi ý đáp án:** `(300−120)/120×100%=150%`. Kết quả chỉ thể hiện suy giảm trong cửa sổ đo; chưa chứng minh A gây ra, cần đối chiếu backend/tải đầu vào.

### Bài tập 38 — Chọn tầng bảo vệ

Một Service API dùng chung bị bão hòa do tenant A gửi quá nhiều HTTP requests qua gateway. Hãy chọn hai controls khác NetworkPolicy.

**Gợi ý đáp án:** Per-tenant gateway rate limit và max concurrency/queue backpressure; bảo vệ bằng authenticated tenant identity, retry budget và app/backend capacity. NetworkPolicy không tự giới hạn RPS.

### Bài tập 39 — Ưu tiên theo SLO

Analytics A cần hoàn thành batch trong 2 giờ, Payments B yêu cầu p99 dưới 250ms. Shared storage backend không đáp ứng hai workload đồng thời. Nên làm gì?

**Gợi ý đáp án:** Đánh giá batch windows/rate cap hoặc storage tier/pool riêng, reserved IOPS cho B, cost/SLO tradeoffs và approval hai owners. Không tự preempt hoặc xóa A Pods nếu thiếu evidence.

### Bài tập 40 — Tình huống tổng hợp

Namespace A có CPU/memory/PVC quotas; CronJob tăng log/metrics cardinality; HPA ở namespace B tăng replicas nhưng app B vẫn timeout vì DB pool và metrics backend đều nghẽn. Hãy đề xuất chuỗi xử lý.

**Gợi ý đáp án:** Xác nhận B SLO và dependency latency; phân tách log ingest/cardinality, DB connection waits, gateway retry; đối chiếu A CronJob changes và backend identity; giảm nguồn log/cardinality và batch concurrency theo owner; áp ingest budgets và DB pool/concurrency caps; cân đối HPA max; xác minh B phục hồi, A còn đạt deadline; cập nhật tenant budget/GitOps/alerts và postmortem. Không chỉ tăng ResourceQuota hoặc node count.

## 18. Bảng quyết định nhanh: tài nguyên nghẽn → control → bằng chứng

| Dấu hiệu | Quota CPU/mem có đủ? | Control cần xem | Bằng chứng đáng tin |
| --- | --- | --- | --- |
| Pod bị `exceeded quota pods` | **Không**; đây là quota object | ResourceQuota/LimitRange, Pod counts, HPA/rollout surge | Quota used/hard, Events |
| CPU throttling ở tenant A | Có thể cần chỉnh compute | Requests/limits, capacity, QoS | cgroup CPU throttling, latency |
| Node disk pressure/ephemeral writes | **Không** | Ephemeral requests/limits, log rate, node capacity | Disk write latency, filesystem pressure, evictions |
| PVC còn dung lượng nhưng p99 chậm | **Không** | Storage performance tier/QoS, IOPS budget | Volume/backend latency, queue depth |
| Egress bandwidth/NAT đầy | **Không** | Egress shaping, per-tenant budgets, connection reuse | NIC/NAT drops, bytes, connection metrics |
| Ingress 429 và DB còn khỏe | Không trực tiếp | API gateway rate/connection limits | Gateway reject/budget counters |
| API server 429/chậm | Không trực tiếp | APF, controller client backoff, API capacity | APF queues, request duration, client identity |
| CoreDNS SERVFAIL cao | Không trực tiếp | DNS caching/backoff, CoreDNS capacity | DNS QPS/servfail/cache hit |
| Log backend ingestion throttled | Không trực tiếp | Collector budgets, sampling, log levels | Dropped/accepted bytes, lag |
| Metrics backend OOM/queries chậm | Không trực tiếp | Series cardinality/query limits | Active series, query concurrency |
| DB connection pool đầy | **Không** | Per-tenant pool/concurrency, DB limits | Active/wait/timeout counts |
| Queue broker throughput bão hòa | **Không** | Broker quotas, producer rate, batching | Lag, producer throttling, disk throughput |
| Pods Ready tăng mà SLO vẫn xấu | Không nhất thiết | Downstream saturation, gateway routing, retry storms | Tracing, p99, DB/storage/network metrics |
| Batch ảnh hưởng nhóm khác trên cùng node | Một phần | Nodepool, scheduling, I/O/network controls | Co-location và resource pressure metrics |
| Batch ảnh hưởng qua shared DB dù tách node | **Không** | Backend tenant quotas/tách backend | DB query/connection metrics theo identity |

**Bảng này để chọn hướng điều tra**, không phải luật kết luận chỉ từ một triệu chứng. Ví dụ `429` có thể đến từ API server, gateway hoặc external API; phải phân biệt response source bằng logs/headers/tracing được phép và không in credentials.

### 18.1. Thứ tự ưu tiên của các biện pháp

Nếu cùng lúc có thiếu compute và external bottleneck:

1. **Bảo vệ tính toàn vẹn và an toàn:** không để một tenant vượt namespace/RBAC/Pod Security.
2. **Bảo vệ SLO quan trọng:** đặt backpressure/rate limits cho shared backend theo ngân sách.
3. **Điều chỉnh nguồn phát tải:** batch concurrency, log/metrics emission, retries.
4. **Cấp capacity đúng tầng:** tăng DB IOPS hay gateway throughput khi đã đo, không thêm CPU node nếu nghẽn DB.
5. **Phân tách dài hạn:** nodepools/storage pools/backend instances/cluster riêng khi cần.
6. **Governance:** quota source-of-truth, identity attribution, alerts và exception expiration.

Không nên chọn “thêm node” là phương án đầu tiên trong mọi sự cố Kubernetes.

### 18.2. Chọn namespace, nodepool hay cluster riêng?

| Câu hỏi | Nếu câu trả lời là Có | Gợi ý |
| --- | --- | --- |
| Chỉ cần team ownership/API separation? | Có | Namespace + RBAC/quota/policies |
| Workload dùng I/O/network node quá khác nhau? | Có | Nodepool/placement riêng có admission bảo vệ |
| Cần cách ly control plane/API server? | Có | Cân nhắc cluster riêng |
| Cần dữ liệu/identity isolation nghiêm ngặt? | Có | Cluster/credentials/backend riêng theo threat model |
| Có shared DB/storage bottleneck không? | Có | Backend tiers/QoS hoặc instance/pool riêng |
| Cần giảm chi phí với batch linh hoạt? | Có | Batch windows, priority fairness, rate/queue budgets |

**Tách cluster không tự tách database cloud hoặc egress API quota**. Hãy vẽ đường phụ thuộc trước khi quyết định đầu tư.

## 19. Checklist vận hành nhiều nhóm dùng cluster chung

### 19.1. Kiểm kê trước onboarding tenant

- [ ] Có owner của tenant, namespaces, service accounts và backends.
- [ ] Xác định workload profile: interactive, batch, stateful, latency-critical, platform agents.
- [ ] Xác định SLO/criticality và peak traffic/concurrency đã biết.
- [ ] Có ResourceQuota CPU/memory/object counts phù hợp node capacity.
- [ ] Có LimitRange defaults/min/max phù hợp workloads/sidecars.
- [ ] Có quota PVC/dung lượng/StorageClass nếu cần và hiểu rõ **không giới hạn IOPS**.
- [ ] Có quản lý ephemeral storage/logging để tránh disk pressure.
- [ ] Có danh sách shared dependencies: DNS, API server, Ingress/Gateway, storage, DB, cache, queue, object storage, registry, observability.
- [ ] Có contact escalation cho platform/network/storage/DB/observability owners.
- [ ] Không gán cluster-admin cho tenant để tự sửa quota hoặc node placement.

### 19.2. Kiểm soát compute và scheduler

- [ ] CPU/memory requests và limits dựa profiling/capacity, không dùng giá trị quá nhỏ để “vượt” scheduler.
- [ ] HPA maxReplicas phù hợp quota, rollout surge và downstream capacity.
- [ ] Pod count quota không chặn recovery/rolling update dự kiến.
- [ ] Jobs/CronJobs có concurrency/retry/backoff chính sách phù hợp.
- [ ] Nodepools có đủ capacity/headroom, topology HA và autoscaling budgets.
- [ ] Workload I/O-heavy/latency-critical được tách placement khi có evidence.
- [ ] Taints/tolerations/nodeSelector được bảo vệ bằng admission/RBAC, không do tenant tự chọn nodepool đặc quyền.
- [ ] PriorityClasses không được tự đặt quá cao gây preemption cho nhóm khác.
- [ ] PDB được dùng đúng cho voluntary disruption, không coi là bảo vệ mọi evictions.
- [ ] Node disk/NIC/kubelet/CNI/CSI pressure có telemetry.

### 19.3. Kiểm soát network và DNS

- [ ] NetworkPolicy chỉ cho traffic cần thiết và CNI thực thi đúng.
- [ ] Đã test default-deny + explicit DNS/API/DB allows trong staging.
- [ ] Hiểu hostNetwork/NodeLocal DNSCache/CNI semantics và ngoại lệ.
- [ ] Gateway rate limit dựa authenticated tenant identity, không header dễ giả mạo.
- [ ] Có RPS, burst và max in-flight/concurrency khi phù hợp.
- [ ] Egress budgets/bytes/connection churn được monitor hoặc enforce bằng CNI/cloud/gateway khi hỗ trợ.
- [ ] Có retry budget/backoff+jitter, connection reuse và timeouts.
- [ ] CoreDNS QPS/latency/servfail và NAT/conntrack metrics được theo dõi.
- [ ] Không dùng NetworkPolicy như bằng chứng đã rate-limit.

### 19.4. Kiểm soát storage và observability

- [ ] PVC requests.storage quota theo nhu cầu, không giả định IOPS guarantee.
- [ ] StorageClass/CSI/backend có performance tier phù hợp workload.
- [ ] IOPS/throughput/latency/queue depth đo được per volume hoặc tenant.
- [ ] Shared RWX/NFS metadata operations có capacity test và fairness strategy.
- [ ] Ephemeral storage requests/limits được áp khi phù hợp, kubelet accounting hiểu rõ.
- [ ] Container logs có rotation, volume control và nguồn log được sampling khi cần.
- [ ] Log ingest/quota/dropped events theo tenant được giám sát.
- [ ] Metrics labels có cardinality kiểm soát; tránh IDs ngẫu nhiên/URLs full path.
- [ ] Tracing sampling và query concurrency được quản lý theo SLO/cost.
- [ ] Dữ liệu log/traces/metrics có authn/authz/retention và bảo vệ PII/Secrets.

### 19.5. Kiểm soát control plane và API

- [ ] Controllers dùng client libraries/backoff/informers đúng scope, không poll LIST liên tục.
- [ ] API server/APF latency/queues/429 có telemetry.
- [ ] API requests có attribution theo identity/user agent khi có thể.
- [ ] ResourceQuota object counts áp cho CRDs/high-churn resources phù hợp.
- [ ] Admission webhooks có HA, timeout/failurePolicy hợp lý và match scope đúng.
- [ ] RBAC tránh list/watch toàn cluster không cần thiết.
- [ ] Người dùng tenant không tự chỉnh APF, admission, Namespace labels/quotas trái policy.
- [ ] GitOps/CRD controllers có reconcile rate/queue limits và tránh write-noop loops.
- [ ] Khi API latency tăng, có runbook để phân biệt tenant storm với backend/control-plane failure.

### 19.6. Kiểm soát shared backends

- [ ] DB connection pools per app/tenant khớp HPA maxReplicas.
- [ ] Có backend concurrency/lock/query budgets hoặc isolation tiers.
- [ ] Queue/broker quotas/lag/retention được phân chia theo producer/consumer identities.
- [ ] Object storage/API rate và egress costs theo cloud identity/tenant.
- [ ] Container registry pull rate/capacity hỗ trợ rollout/spike hợp lý.
- [ ] Gateway/external API quotas không dùng một credential chung nếu SLO cần độc lập.
- [ ] Không để retries khuếch đại sự cố backend.
- [ ] Có owner chịu trách nhiệm khi tenant vượt budget, không dựa duy nhất auto-delete Pods.

### 19.7. Security và governance

- [ ] Namespace RBAC/ServiceAccount identities tách theo workload/tenant.
- [ ] PSA restricted hoặc admission controls phù hợp trust model.
- [ ] Tenant không có quyền sửa ClusterRoleBinding, PriorityClass, quota/limits của nhóm khác.
- [ ] Quyền tạo Pod/Deployment không gián tiếp dùng được ServiceAccount có đặc quyền quá mức.
- [ ] Nodepool labels, taints và placement policies có kiểm soát.
- [ ] Cloud IAM identities/backend roles không dùng chung vô trách nhiệm.
- [ ] Tenant identity cho rate limit/chargeback xuất phát từ nguồn đáng tin.
- [ ] Có policy-as-code/GitOps và audit cho thay đổi budgets.
- [ ] Ngoại lệ quota/rate-limit/placement có owner, timebox, approval và biện pháp giảm rủi ro.
- [ ] Với tenant không tin cậy hoặc dữ liệu nhạy cảm, đã đánh giá node/cluster/backend isolation mạnh hơn.

### 19.8. Điều tra và khắc phục sự cố

- [ ] Có SLO theo tenant và shared dependency latency metrics.
- [ ] Dashboard phân biệt **tenant gây tải — shared bottleneck — tenant bị ảnh hưởng**.
- [ ] Có khả năng đối chiếu Pod UID, PVC, node, backend identity và timeline theo quyền.
- [ ] Có runbook cho storage latency, DNS, APF, gateway, DB, observability.
- [ ] Alert tránh kết luận nguyên nhân chỉ từ một correlation.
- [ ] Biện pháp giảm tải có owner/rollback, không xóa Pods nhóm khác tùy tiện.
- [ ] Sau mitigation, đo SLO của cả bên gây tải và bị ảnh hưởng.
- [ ] Root cause và ngân sách được cập nhật qua review/source of truth.
- [ ] Không thử benchmark/stress lên cluster sản xuất hoặc backend chung mà thiếu phê duyệt.

## 20. Tổng kết: bảo vệ tài nguyên chia sẻ theo từng tầng

### 20.1. Quy tắc năm câu hỏi

Khi một nhóm chuẩn bị chạy ứng dụng hoặc khi xuất hiện noisy neighbor, hãy hỏi:

1. **Tài nguyên nào thật sự dùng chung?** CPU, RAM, disk IOPS, PVC backend, NIC/NAT, DNS, API server, log collector, DB, broker, registry hay cloud API?
2. **Quota hiện tại đo và chặn đại lượng nào?** Object count, CPU request, storage capacity, RPS, IOPS, connection count, active series hay network throughput?
3. **Điểm enforce có thật không?** Kubernetes admission, CNI/gateway, CSI/backend, DB pooler, message broker, APF hoặc observability platform?
4. **Ai có thể sửa/vượt hàng rào?** Developer RBAC, ServiceAccount, admission exceptions, gateway headers, PriorityClass, node tolerations hoặc cloud identities?
5. **Làm thế nào xác minh không ảnh hưởng nhóm khác?** SLO từng tenant, shared backend latency/queues, negative tests, controlled capacity tests và rollback.

Nếu không trả lời được câu thứ ba, chưa nên gọi một giá trị cấu hình là **hard quota**; nó có thể mới là **ngân sách mong muốn/monitor-only**.

### 20.2. Tư duy thiết kế nhiều lớp

~~~mermaid
flowchart TB
    TENANT["Tenant / workload identity"] --> SEC["RBAC + Pod Security + admission"]
    TENANT --> QUOTA["ResourceQuota + LimitRange"]
    SEC --> PLACE["Scheduling / nodepool isolation"]
    QUOTA --> PLACE
    PLACE --> NETWORK["NetworkPolicy + gateway/egress budgets"]
    PLACE --> STORAGE["StorageClass/PVC + backend IOPS governance"]
    NETWORK --> SERVICES["DB/cache/queue/external API budgets"]
    STORAGE --> SERVICES
    TENANT --> CONTROL["API Priority and Fairness + controller backoff"]
    TENANT --> OBS["Logs/metrics/traces tenancy limits"]
    SERVICES --> SLO["SLO và shared dependency telemetry"]
    CONTROL --> SLO
    OBS --> SLO
    SLO --> REVIEW["Capacity, policy review, remediation"]
    REVIEW --> TENANT
~~~

Mỗi lớp có chức năng khác nhau:

- **Quota/LimitRange** giúp giới hạn tài nguyên khai báo và tài nguyên object ở admission.
- **Node isolation** giảm một số dạng tranh chấp vật lý khi pool được thực thi đúng.
- **NetworkPolicy** giới hạn đường kết nối, không phải lưu lượng trên đường được phép.
- **Gateway/rate/concurrency limits** bảo vệ service request path cụ thể.
- **Storage performance governance** bảo vệ throughput/latency ngoài PVC capacity.
- **APF** quản lý fairness của Kubernetes API, không phải tất cả dịch vụ ngoài cluster.
- **DB/queue/observability budgets** ngăn ảnh hưởng dây chuyền ở những shared dependencies.
- **RBAC/admission/cloud identity** giữ mọi hàng rào không bị actor tenant tự vượt.
- **Telemetry và SLO** cho biết thiết kế có thực sự bảo vệ nhóm bị ảnh hưởng.

### 20.3. Một công thức tư duy về blast radius

Không có công thức Kubernetes chuẩn tính mức ảnh hưởng tổng của một tenant, nhưng có thể mô tả định tính:

~~~text
Tác động tối đa tiềm tàng của tenant
≈ tổng nhu cầu theo thời gian
  × phạm vi tài nguyên được phép truy cập
  × mức chia sẻ/công suất của dependencies
  ÷ hiệu quả của rate limits, fairness và isolation
~~~

Đây là **mô hình khái niệm**, không phải công thức toán định lượng để gán mức phần trăm đảm bảo. Ý chính: càng nhiều shared dependencies và càng thiếu limits ở từng tầng, một hành vi của tenant càng dễ lan ra ngoài namespace.

### 20.4. Kết luận

**ResourceQuota và LimitRange là nền tảng cần thiết nhưng chưa đủ để cách ly các nhóm sử dụng chung Kubernetes.** Chúng giúp quản lý CPU/memory requests/limits, số object, PVC capacity và một số tài nguyên khai báo; chúng **không tự bảo đảm** IOPS, network bandwidth, DNS QPS, Kubernetes API request fairness, log ingestion, metrics cardinality, DB connections hay throughput của queue/registry/cloud APIs.

Để ngăn *noisy neighbor*, trước tiên phải xác định **đường chia sẻ tài nguyên**, sau đó áp cơ chế đúng tầng: nodepool và placement cho node-local interference; storage QoS/backend tier cho I/O; gateway/mesh/app limits cho request/concurrency; CoreDNS caching cho DNS; APF và controller backoff cho API server; observability budgets cho log/metrics; DB/queue/cloud quota cho dependencies. Các giới hạn phải có **owner, identity đáng tin, enforcement thật, telemetry và quy trình thay đổi an toàn**.

Trong mô hình điều phối Kubernetes, Pod, Deployment, HPA, scheduler, networking và storage cùng tạo nên chuỗi phục vụ workload theo trạng thái mong muốn. Một nhóm có thể hoàn toàn nằm trong CPU/memory quota nhưng vẫn làm nhóm khác trễ hoặc lỗi qua tài nguyên chung. **Cách ly hiệu quả được đo bằng SLO của cả nhóm gây tải lẫn nhóm bị ảnh hưởng**, chứ không chỉ bởi cột `Used/Hard` của ResourceQuota. Hãy kết hợp least privilege, ngân sách đa chiều, backpressure, quan sát và kiểm chứng để các nhóm có thể dùng chung cluster **mà không truyền rủi ro hiệu năng hoặc bảo mật cho nhau một cách không kiểm soát**.













