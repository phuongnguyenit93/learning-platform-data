# Namespace, ResourceQuota và phân tách môi trường trên Alibaba Cloud ACK

## 1. Vì sao cần phân tách môi trường trong Kubernetes?

Một nền tảng học trực tuyến triển khai trên **Alibaba Cloud Container Service for Kubernetes (ACK)** có nhiều thành phần: API Spring Boot, frontend, worker xử lý video, job tạo báo cáo, kết nối RDS, truy cập OSS và công cụ giám sát. Nhóm phát triển thường có các môi trường **development, staging, production**; khi cùng dùng một cluster, một lần chạy thử tải hoặc tạo nhiều Pod ở staging có thể tranh giành CPU, bộ nhớ, địa chỉ IP và hạ tầng mạng với hệ thống production.

Kubernetes giải quyết **một phần** bài toán này bằng **Namespace**, **ResourceQuota** và **LimitRange**:

- **Namespace:** tạo không gian tên logic cho các Kubernetes resources theo môi trường, đội hoặc ứng dụng.
- **ResourceQuota:** giới hạn **tổng tài nguyên khai báo** và số lượng đối tượng mà một namespace có thể tiêu thụ.
- **LimitRange:** định nghĩa **mặc định và giới hạn** cho từng Container, Pod hoặc PersistentVolumeClaim trong namespace.

Tuy nhiên, ba công cụ trên **không tự tạo một ranh giới bảo mật mạnh** giữa các nhóm có thể không tin cậy lẫn nhau. Với môi trường production quan trọng, phải bổ sung **RAM + Kubernetes RBAC, NetworkPolicy, Pod Security Admission, kiểm soát secret, node isolation, policies cho storage và observability**; khi yêu cầu cô lập cao, cần **cluster hoặc tài khoản Alibaba Cloud riêng**.

Bài thuộc chương **Triển khai và vận hành Kubernetes** của module **CLOUD_PROVIDERS_ALIBABA**, nối kiến thức VPC, ECS, RAM, OSS, database, container, serverless và giám sát với việc xây dựng nền tảng cloud an toàn, có khả năng mở rộng và kiểm soát chi phí.

### 1.1. Mục tiêu sau bài học

Người học có thể:

1. Phân biệt **namespace-scoped** và **cluster-scoped resources**, biết giới hạn của Namespace.
2. Chọn chiến lược phân tách dev/staging/prod bằng namespace, node pool, cluster hoặc tài khoản.
3. Cấu hình **ResourceQuota** cho CPU, memory, Pod, PVC, storage, Service và các loại object.
4. Dùng **LimitRange** đặt request/limit mặc định cho từng Container hoặc giới hạn PVC.
5. Tính ngân sách khi có **rolling update, HPA và node autoscaling**, không coi quota là capacity thực.
6. Cấu hình **RAM và Kubernetes RBAC** để đội staging không sửa Deployment production.
7. Kiểm thử **NetworkPolicy** trên ACK Terway shared ENI, hiểu vì sao Namespace không tự chặn lưu lượng.
8. Xây dựng lab Spring Boot có kiểm thử tích cực/tiêu cực, quan sát lỗi quota và phân bổ chi phí bằng ACK Cost Insights.

## 2. Namespace thực sự làm gì?

### 2.1. Phạm vi tên và quyền sở hữu resource

Một Kubernetes Namespace là **không gian tên logic trong một cluster**. Resource có tên giống nhau vẫn hợp lệ khi thuộc các namespace khác nhau:

~~~text
ACK cluster: learning-platform

Namespace: learning-dev
  Deployment/learning-api
  Service/learning-api
  ConfigMap/api-config
  Secret/api-secret

Namespace: learning-staging
  Deployment/learning-api
  Service/learning-api
  ConfigMap/api-config
  Secret/api-secret

Namespace: learning-prod
  Deployment/learning-api
  Service/learning-api
  ConfigMap/api-config
  Secret/api-secret
~~~

Kubernetes không coi chúng là ba instance của cùng một Deployment: mỗi đối tượng là resource độc lập với namespace riêng. Một Pod ở `learning-staging` không thể tự tham chiếu Secret `api-secret` trong namespace `learning-prod` bằng khai báo secret volume chuẩn.

**Nhưng** nếu Pod staging có đường mạng, nó vẫn có thể gọi Service production qua DNS đầy đủ. Namespace **không tự chặn network traffic** giữa Pods.

### 2.2. Resource theo Namespace và resource toàn cluster

| Namespaced resource | Cluster-scoped resource |
| --- | --- |
| Pod, Deployment, ReplicaSet, StatefulSet, DaemonSet, Job, CronJob | Node, Namespace |
| Service, Ingress, NetworkPolicy, EndpointSlice | PersistentVolume (PV), StorageClass |
| ConfigMap, Secret, ServiceAccount | ClusterRole, ClusterRoleBinding |
| Role, RoleBinding | CustomResourceDefinition (CRD), PriorityClass |
| ResourceQuota, LimitRange, PersistentVolumeClaim (PVC) | Nhiều cấu hình hệ thống và cluster-scoped CR tùy CRD |

**Lưu ý:** không phải mọi đối tượng Kubernetes đều có namespace. Một ResourceQuota của `learning-staging` **không giới hạn số Node** hay số CRD của toàn cluster, bởi đó là tài nguyên có scope khác.

Namespace **không lồng nhau**: `learning/prod` không tạo một namespace con của `learning`. Nếu tổ chức muốn phân cấp team và môi trường, hãy dùng **quy ước tên, label và hệ thống quản trị**.

### 2.3. Các namespace hệ thống

Cluster Kubernetes/ACK có những namespace phổ biến:

- **default:** nơi tài nguyên xuất hiện khi lệnh tạo không chỉ rõ namespace (trừ khi kubeconfig context có default khác).
- **kube-system:** CoreDNS, network plugin, controllers và thành phần hệ thống; không đặt workload nghiệp vụ tùy tiện.
- **kube-public:** thông tin dành cho phạm vi công khai theo Kubernetes.
- **kube-node-lease:** Lease đối tượng phục vụ trạng thái heartbeat của node.

Không xóa hoặc sử dụng các namespace hệ thống làm môi trường thử quota. Trên ACK, giao diện console cũng có giới hạn và cảnh báo đối với thao tác xóa namespace built-in.

### 2.4. Tên, label, annotation và DNS

Tên namespace nên ngắn gọn, ổn định, theo DNS conventions, ví dụ `learning-dev`, `learning-staging`, `learning-prod`.

Gắn label quản trị:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning-staging
  labels:
    app.kubernetes.io/part-of: learning-platform
    environment: staging
    team: learning-services
    cost-center: learning
    pod-security.kubernetes.io/enforce: baseline
~~~

Label `pod-security.kubernetes.io/enforce` ở đây có ý nghĩa **Pod Security Admission** trên những cluster có cơ chế được bật; `baseline` là ví dụ để thảo luận, **không phải mức bắt buộc** của mọi cluster. Nếu production đòi `restricted`, cần kiểm tra toàn bộ manifest và plugin sidecar để tránh chặn workload hợp lệ.

DNS nội bộ khác namespace:

~~~text
learning-api.learning-staging.svc.cluster.local
learning-api.learning-prod.svc.cluster.local
~~~

Từ Pod ở namespace `learning-staging`, tên rút gọn `learning-api` thường resolve tới Service cùng namespace. Muốn kết nối sang namespace khác, dùng tên đủ `learning-api.learning-prod.svc.cluster.local` hoặc dạng rút gọn phù hợp. **Biết DNS tên production không có nghĩa đã được cấp quyền hoặc nên được phép truy cập production.**

## 3. Ba cấp độ phân tách môi trường

### 3.1. Cùng cluster, khác namespace

~~~mermaid
flowchart TB
    CLUSTER["ACK cluster dùng chung<br/>Control plane + node pools"]
    CLUSTER --> DEV["Namespace learning-dev"]
    CLUSTER --> STG["Namespace learning-staging"]
    CLUSTER --> PROD["Namespace learning-prod"]
    DEV -. "Chia sẻ cluster resources" .-> PROD
    STG -. "Chia sẻ node nếu không tách pool" .-> PROD
    SHARED["VPC / Nodes / CSI / CNI / Cluster-admin"]
    CLUSTER --> SHARED
~~~

**Ưu điểm:** ít cluster phải vận hành, tận dụng node capacity và phí quản trị; tiện cho tổ chức nhỏ hoặc staging có yêu cầu gần production.

**Hạn chế:** shared control plane và các thành phần hệ thống; lỗi CNI/CSI, quyền cluster-admin bị lộ, saturation ở node hoặc thiếu tài nguyên toàn cluster có thể ảnh hưởng nhiều namespace. Namespace chỉ là **soft multi-tenancy**.

### 3.2. Cùng cluster, khác namespace và node pool

Đặt staging và production trên những node pools khác nhau nhờ **node labels, taints/tolerations, nodeSelector/affinity**:

~~~text
Node pool: pool-staging -> nodes có label workload-tier=staging
Node pool: pool-prod    -> nodes có label workload-tier=production
~~~

Pods staging được lên lịch tới staging pool; Pods production tới production pool theo **scheduling constraints được kiểm soát bởi admission/RBAC**.

Điều này giảm tranh giành CPU/memory trên cùng node, nhưng **không tách control plane, cluster-wide RBAC, CRDs, network plugin và các quyền admin**. Một user có quyền sửa labels/tolerations của Pods vẫn có thể tìm cách phá quy tắc nếu không có chính sách bắt buộc.

### 3.3. Cluster riêng cho production

Khi production chứa dữ liệu nhạy cảm, yêu cầu tuân thủ, có nhiều tenant không tin cậy hoặc rủi ro uptime cao:

~~~mermaid
flowchart LR
    DEV["ACK dev / staging cluster"] -->|"CI/CD promote immutable image"| PIPE["Artifact / Approval Gate"]
    PIPE --> PROD["ACK production cluster"]
    DEV --> VPCA["VPC dev"]
    PROD --> VPCB["VPC production"]
    PROD --> DATA[("Production RDS / OSS")]
    DEV --> TESTDATA[("Test data (synthetic)")]
~~~

Cluster riêng tạo ranh giới tốt hơn cho admin plane và blast radius. Có thể đi xa hơn bằng **RAM account/Alibaba Cloud account riêng**, VPC riêng, KMS key riêng và IAM boundaries.

Đánh đổi: tăng chi phí control plane/node/monitoring, yêu cầu thêm pipeline và hạ tầng. Tuy nhiên, đây thường là lựa chọn phù hợp khi **không muốn một thao tác thử nghiệm làm hỏng production**.

### 3.4. Ma trận quyết định

| Yêu cầu | Namespace cùng cluster | Node pool riêng cùng cluster | Cluster riêng |
| --- | --- | --- | --- |
| Tách tên Deployment/Service | Có | Có | Có |
| ResourceQuota theo môi trường | Có | Có | Có |
| Hạn chế thao tác bằng RBAC | Có | Có | Có, cùng ranh giới cluster |
| Ngăn Pod tranh CPU trên cùng node | Không mặc định | Có thể nếu scheduling được enforce | Có về hạ tầng node |
| Tách sự cố kube-apiserver/CNI/CSI | Không | Không | Có mức độ độc lập cao hơn |
| Tách cluster-admin và CRDs | Không | Không | Có |
| Tách mạng và dữ liệu mặc định | Không | Không | Cần cấu hình VPC/SG/IAM riêng |
| Vận hành và phí hạ tầng | Thường thấp hơn | Trung bình | Thường cao hơn |

**Tách namespace không đồng nghĩa môi trường được bảo mật như tài khoản cloud riêng.** Chọn ranh giới theo threat model và SLO, không chỉ theo số lượng team.

## 4. ResourceQuota: giới hạn tổng resource trong namespace

### 4.1. Cơ chế admission

**ResourceQuota** là một Kubernetes API object trong namespace, có cấu trúc `spec.hard` xác định tổng mức tối đa. Khi có request tạo/cập nhật đối tượng liên quan, API server và admission controller so sánh tổng mức đã sử dụng `status.used` với giới hạn `status.hard`.

Nếu một thao tác vượt quota, Kubernetes thường từ chối với lỗi **HTTP 403 Forbidden** và thông báo **exceeded quota**.

~~~mermaid
flowchart TD
    USER["Developer tạo Pod/Service/PVC"] --> API["Kubernetes API server"]
    API --> AUTH{"RBAC được phép?"}
    AUTH -->|"Không"| FORBID["403 RBAC Forbidden"]
    AUTH -->|"Có"| ADMISSION["Admission / ResourceQuota"]
    ADMISSION --> CHECK{"Used + Requested <= Hard?"}
    CHECK -->|"Không"| QUOTA["403 exceeded quota"]
    CHECK -->|"Có"| STORE["Lưu resource vào API"]
    STORE --> SCHED["Scheduler xét Node allocatable"]
    SCHED --> RUN["Pod có thể chạy nếu có Node capacity"]
~~~

Sơ đồ giản lược. Scheduler và quota là **hai lớp khác nhau**: ResourceQuota chấp nhận Pod **không bảo đảm scheduler tìm được node**; quota giới hạn một tổng mức được khai báo, không cấp phát năng lực vật lý dự phòng.

### 4.2. ResourceQuota thường dùng

| Key trong `spec.hard` | Đếm/giới hạn gì? | Ghi chú |
| --- | --- | --- |
| `requests.cpu` | Tổng CPU request của Pod đang được tính trong namespace | 1 CPU = 1000m |
| `limits.cpu` | Tổng CPU limit | Limit không đồng nghĩa lượng CPU thực sử dụng |
| `requests.memory` | Tổng memory request | Có thể đặt Mi/Gi |
| `limits.memory` | Tổng memory limit | Nếu vượt runtime memory limit có thể OOM |
| `pods` | Số Pod không ở pha terminal được tính | Khác replicas khai báo của Deployment |
| `persistentvolumeclaims` | Số PVC | Không giới hạn số PV toàn cluster |
| `requests.storage` | Tổng dung lượng storage được PVC yêu cầu | Không đồng nghĩa dung lượng backend storage dùng thực |
| `services` | Số Kubernetes Services | Tránh tạo object vô kiểm soát |
| `services.loadbalancers` | Số Service type LoadBalancer | Hữu ích kiểm soát tài nguyên cloud có phí |
| `services.nodeports` | Số node ports được phân bổ | Lưu ý quota này đếm port, không đơn thuần Service |
| `secrets`, `configmaps` | Số lượng đối tượng | Giảm rủi ro lạm dụng control plane |
| `count/jobs.batch` | Số đối tượng Job thuộc namespace | Phòng CronJob tạo quá nhiều Job |
| `count/deployments.apps` | Số Deployment objects | Hữu ích cho multi-tenant platform |

**ResourceQuota chủ yếu xét tổng giá trị trong khai báo**, không đo CPU/memory usage tức thời như một hệ thống rate limit theo giây.

### 4.3. ResourceQuota cho staging

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: staging-quota
  namespace: learning-staging
spec:
  hard:
    requests.cpu: "4"
    limits.cpu: "8"
    requests.memory: 8Gi
    limits.memory: 12Gi
    pods: "25"
    persistentvolumeclaims: "6"
    requests.storage: 60Gi
    services: "10"
    services.loadbalancers: "1"
    secrets: "30"
    configmaps: "30"
    count/jobs.batch: "15"
~~~

Ví dụ nghĩa là tổng CPU requests đang được quota tính không vượt **4 vCPU**, CPU limits không vượt **8 vCPU**, memory requests không vượt **8 GiB**, tối đa **25 Pod** đang được tính và tối đa **60 GiB requests.storage** cho PVC. Những con số này **là giới hạn bài tập**, không phải quota mặc định ACK.

Chúng **không dành riêng** 4 vCPU hoặc 8 GiB RAM vật lý cho staging. Không có Pod sử dụng thì namespace khác có thể nhận CPU node, tùy scheduler và workload.

### 4.4. ResourceQuota cho production

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: prod-quota
  namespace: learning-prod
spec:
  hard:
    requests.cpu: "10"
    limits.cpu: "20"
    requests.memory: 24Gi
    limits.memory: 36Gi
    pods: "60"
    persistentvolumeclaims: "20"
    requests.storage: 200Gi
    services: "20"
    services.loadbalancers: "3"
    secrets: "100"
    configmaps: "100"
    count/jobs.batch: "40"
~~~

Production có mức cao hơn staging trong ví dụ, nhưng **không được suy luận** chỉ vì quota 10 CPU nên cluster lúc nào cũng có sẵn 10 CPU allocatable dành cho production. Scheduler còn cần node thực tế, taints/tolerations, affinity, quota IP mạng và các yêu cầu khác.

### 4.5. Quota vượt và lỗi có thể xuất hiện ở ReplicaSet

Với Deployment muốn tạo 20 replicas nhưng quota chỉ đủ cho 10 Pods:

1. API server vẫn có thể **chấp nhận đối tượng Deployment**.
2. Deployment controller tạo ReplicaSet.
3. ReplicaSet cố tạo Pods bổ sung.
4. Admission từ chối những Pod vượt quota.
5. Deployment vẫn tồn tại nhưng replicas không đầy đủ, có event **FailedCreate** / **exceeded quota**.

Do đó, khi `kubectl apply deployment.yaml` báo thành công **không có nghĩa toàn bộ Pod được tạo**. Cần xem Deployment conditions, ReplicaSet events, ResourceQuota used/hard và tình trạng Pod.

### 4.6. Thay đổi quota không giết Pod đang chạy

Kubernetes upstream giải thích việc hạ quota **không tự thu hồi** các tài nguyên đã tồn tại. Ví dụ namespace đang có tổng CPU request 6 cores, operator hạ quota requests.cpu về 4: những Pod cũ không nhất thiết bị dừng; nhưng request tạo Pod mới hoặc tăng request có thể tiếp tục bị từ chối cho tới khi mức sử dụng hợp lệ.

**Đây không phải công cụ eviction để lấy lại CPU đang chạy.** Muốn giảm tải hoặc thu hồi tài nguyên cần chủ động thay Deployment/Job hoặc dùng các chính sách scheduling và vận hành khác.

### 4.7. Một số giới hạn ít được chú ý

- Quota **không tự mở rộng node pool**, không tạo ENI/Pod IP, không tăng disk quota của Alibaba Cloud account.
- Có thể áp dụng **nhiều ResourceQuota** trong một namespace; đối tượng mới phải đáp ứng những quota có liên quan.
- Có thể dùng **scopes** (`BestEffort`, `NotBestEffort`, `Terminating`, `NotTerminating`) hoặc **scopeSelector** tùy nhu cầu. Đừng tạo các scopes mà không xác định tổng hợp/quy tắc tính.
- Một số API extension và CRDs có thể áp dụng quota `count/<plural>.<group>` theo khả năng API server; không suy diễn mọi aggregated API đều được quota native bảo vệ.
- ResourceQuota không giới hạn mặc định **dung lượng log ở hệ thống ngoài**, lưu trữ OSS, RAM API permissions hoặc hóa đơn của một EIP được tạo bên ngoài Kubernetes.

## 5. LimitRange: đặt ranh giới cho từng Container/Pod/PVC

### 5.1. Vì sao ResourceQuota chưa đủ?

Giả sử ResourceQuota cho staging `requests.cpu: "4"`. Một developer có thể tạo một Pod `requests.cpu: "4"`, làm các Pod khác không còn CPU request quota để tạo. ResourceQuota giới hạn tổng, **không đảm bảo một container không chiếm gần hết mức cấp**.

**LimitRange** giúp định nghĩa giới hạn theo đối tượng:

- Giá trị **minimum** và **maximum** cho CPU/memory của Container.
- **Default request** và **default limit** nếu manifest bỏ trống.
- Tỷ lệ `maxLimitRequestRatio` nếu cần.
- Giới hạn request storage tối thiểu/tối đa của từng PVC theo khả năng.

### 5.2. Ví dụ LimitRange staging

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: staging-default-limits
  namespace: learning-staging
spec:
  limits:
    - type: Container
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "2"
        memory: 4Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 20Gi
~~~

Giải thích:

- Container không khai báo CPU request được đặt mặc định **250m**.
- Container không khai báo memory request được đặt mặc định **256Mi**.
- Nếu không khai báo limit, mặc định limit CPU **1 core**, memory **1 GiB**.
- Container cần có mức CPU/memory phù hợp min/max trong namespace.
- PVC được yêu cầu từ **1 GiB đến 20 GiB** theo policy minh họa.

Nếu ứng dụng Spring Boot thực sự cần 768Mi request/1.5Gi limit, manifest phải khai báo rõ trong phạm vi được cho phép; default chỉ là **lưới an toàn**, không phải thay thế capacity test.

### 5.3. Requests và limits khác nhau

| Thuộc tính | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| `requests.cpu` | CPU dùng để scheduler tính khả năng đặt Pod | Góp vào quota requests.cpu; thường ảnh hưởng scheduling và autoscaling |
| `limits.cpu` | Trần CPU có thể dùng | CPU có thể bị throttling nếu vượt |
| `requests.memory` | Dung lượng bộ nhớ scheduler tính để đặt Pod | Góp vào quota requests.memory |
| `limits.memory` | Trần memory cgroup | Vượt limit có thể OOMKilled |
| Sử dụng CPU thực tế | Nhu cầu CPU tại thời điểm đo | Không được ResourceQuota tính lại mỗi giây |
| Sử dụng RAM thực tế | Bộ nhớ Pod đang dùng | Có thể vượt requests nhưng không nên vượt limits |

**Quota và LimitRange quản lý declared requests/limits**, còn node scheduler và runtime bảo vệ những mục tiêu khác nhau.

### 5.4. Khi nào yêu cầu request/limit là bắt buộc?

Theo tài liệu ACK và Kubernetes, nếu namespace có quota CPU/memory mà manifest Pod không khai báo các giá trị cần thiết, **admission có thể từ chối tạo Pod**, trừ khi một **LimitRange** hoặc cơ chế admission tương đương điền giá trị mặc định.

Để tránh lỗi âm thầm của Deployment controller:

1. Áp dụng LimitRange trong namespace trước.
2. Khai báo requests/limits tường minh cho production workloads.
3. Kiểm tra tổng requests và limits không vượt ResourceQuota.
4. Xem YAML của Pod thực sau admission bằng `kubectl get pod -o yaml`, không chỉ manifest nguồn.

### 5.5. LimitRange không sửa Pod đang chạy

LimitRange tác động tới **admission của đối tượng mới hoặc thay đổi được kiểm tra**; không phải công cụ retroactively thay tất cả container resource spec đang chạy. Thay mặc định LimitRange chưa chắc sửa requests/limits của những Pods được tạo trước đó.

### 5.6. Lỗi tương tác giữa LimitRange và ResourceQuota

Một Deployment 8 replicas, mỗi Pod có một Container dùng default requests **250m CPU, 256Mi memory**:

~~~text
8 Pods × 250m CPU = 2000m = 2 CPU requests
8 Pods × 256Mi = 2048Mi = 2Gi memory requests

8 Pods × 1 CPU limit = 8 CPU limits
8 Pods × 1Gi = 8Gi memory limits
~~~

Với staging quota ví dụ ở mục 4.3, về mặt tổng số 8 Pods này **chạm trần CPU limits**. Một Pod mới cùng defaults sẽ vượt `limits.cpu=8` dù `requests.cpu=4` còn dư.

**Bài học:** khi đặt defaults, phải tính cả **limits**, không chỉ requests. Cũng không nên đặt limit CPU quá thấp cho Java API khi benchmark cho thấy throttling làm p99 xấu.

## 6. Lập ngân sách tài nguyên cho nhiều môi trường

### 6.1. Một cluster giả định

Giả sử ACK cluster có **24 vCPU và 64 GiB memory allocatable** sau khi xem số liệu Node thực và các giới hạn; đây là ví dụ, không phải thông số một ECS family cụ thể.

Ngân sách minh họa:

| Nhóm | Tổng CPU requests quota | Memory requests quota | Pods quota |
| --- | ---: | ---: | ---: |
| learning-prod | 10 CPU | 24 GiB | 60 |
| learning-staging | 4 CPU | 8 GiB | 25 |
| learning-dev | 2 CPU | 4 GiB | 20 |
| Dư địa còn lại theo tổng requests quotas | 8 CPU | 28 GiB | Phụ thuộc thiết kế |

Tổng CPU requests quota 16 cores và memory requests quota 36 GiB **không khóa trước** 16 cores/36Gi cho các namespace. Đây chỉ là tổng trần namespace. Vì CPU/memory limits có thể cao hơn requests, thực tế cluster còn chịu **CPU contention, memory pressure và khả năng scale-out**.

Phải giữ dư địa cho **kube-system**, DaemonSets, rolling updates, hệ thống logging/monitoring và sự cố một node/zone. Nhiều thành phần này đã được trừ vào Node allocatable hoặc đang dùng requests; tránh **đếm dự phòng hai lần** nếu lập bảng tài nguyên cụ thể.

### 6.2. Công thức tính requests cho ứng dụng

Giả sử một Spring Boot container cần:

~~~text
CPU request:     500m = 0.5 vCPU
Memory request:  768Mi
CPU limit:       1500m = 1.5 vCPU
Memory limit:    1536Mi = 1.5Gi
Replicas:        4

Total declared requests:
  CPU = 4 × 0.5 = 2 vCPU
  RAM = 4 × 768Mi = 3072Mi = 3Gi

Total declared limits:
  CPU = 4 × 1.5 = 6 vCPU
  RAM = 4 × 1536Mi = 6144Mi = 6Gi
~~~

Đây là **dự toán khai báo**, không phải khẳng định ứng dụng luôn tiêu thụ 2 vCPU/3 GiB. Request cần đo bằng load test, metrics, GC/heap và mục tiêu SLO.

### 6.3. Rolling update phải có quota cho Pod mới

Với Deployment `replicas: 4`, `maxSurge: 25%`, Kubernetes có thể tạo **tối đa 1 Pod bổ sung** trong quá trình update, trước khi xóa Pods cũ theo strategy.

Dự toán ứng dụng nêu trên lúc surge:

~~~text
5 Pods:
  requests.cpu = 5 × 0.5 = 2.5 CPU
  requests.memory = 5 × 768Mi = 3840Mi = 3.75Gi
  limits.cpu = 5 × 1.5 = 7.5 CPU
  limits.memory = 5 × 1536Mi = 7680Mi = 7.5Gi
~~~

Nếu quota production đặt vừa đúng cho bốn Pods, rollout có thể **kẹt**, vì Pod mới bị từ chối tạo hoặc scheduler không có capacity. Phải dự phòng quota và node resources cho `maxSurge`, `maxUnavailable`, các Deployment khác và batch jobs.

### 6.4. HPA không tăng được nếu quota hết

**Horizontal Pod Autoscaler (HPA)** thay số replicas dựa trên metrics. Nhưng HPA không nâng ResourceQuota và không tự thêm CPU vật lý.

Ví dụ `learning-api` có 4 replicas, HPA max 8, mỗi Pod request 500m CPU:

~~~text
Minimum declared CPU requests for 4 Pods = 2 CPU.
Maximum declared CPU requests for 8 Pods = 4 CPU.
During rollout / surge, needs extra Pod quota and requests headroom.
~~~

Nếu tổng quota CPU của namespace đã bị các workload khác dùng gần hết, các replica HPA yêu cầu có thể **không được tạo**, dù HPA báo desiredReplicas đã tăng. Phải kiểm tra HPA, ReplicaSet events và quota.

### 6.5. Node autoscaling vẫn là một lớp riêng

Ngay cả khi ResourceQuota còn dư, Pod có thể Pending do:

- Node không còn allocatable CPU/memory.
- Node taints/tolerations, node affinity hoặc zone constraint.
- Thiếu địa chỉ Pod IP/vSwitch IP/ENI nếu dùng Terway.
- Volume node affinity/PVC không bind được ở zone.
- Quota Auto Scaling/node pool hoặc instance family không còn capacity.
- Deployment có ràng buộc topology spread quá chặt.

ResourceQuota giống **ngân sách cho một tenant**, còn node pool/cluster autoscaler quyết định **năng lực vật lý**. Cần phối hợp hai công cụ, không thay thế nhau.

## 7. RBAC và RAM: ngăn nhóm staging sửa production

### 7.1. ACK có hai lớp quyền khác nhau

ACK dùng cả **Alibaba Cloud Resource Access Management (RAM)** và **Kubernetes Role-Based Access Control (RBAC)**:

- **RAM:** ai được gọi API quản lý ACK/ECS/VPC, tạo cluster, mở rộng node pool, truy cập dịch vụ cloud.
- **Kubernetes RBAC:** ai được `get/list/watch/create/update/patch/delete` Deployment, Pod, Service, Secret, Namespace, ResourceQuota trong Kubernetes API.

Theo tài liệu ACK, RAM user/role cần được cấp quyền phù hợp tại cả **cloud API layer** và **cluster Kubernetes RBAC layer** cho các thao tác dự kiến. Không nhầm một role có quyền xem ACK cluster với quyền sửa mọi Deployment bên trong.

### 7.2. Role và RoleBinding theo namespace

Ví dụ chỉ cho nhóm triển khai staging xem và cập nhật Deployment tại `learning-staging`, không cho quản lý Secret/quota:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: staging-deployer
  namespace: learning-staging
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: staging-deployer-binding
  namespace: learning-staging
subjects:
  - kind: Group
    name: learning-staging-deployers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: staging-deployer
  apiGroup: rbac.authorization.k8s.io
~~~

Đây là **Kubernetes RBAC example**, không tự tạo ra một nhóm RAM hay ánh xạ group người dùng đúng trong ACK. Khi sử dụng RAM users/roles qua ACK console, tài liệu ACK có cơ chế **custom ClusterRole và authorization UI** riêng; phải đối chiếu cách identity được xác thực và cách RoleBinding/ClusterRole được gắn tại cluster thực.

Một RoleBinding ở namespace cho quyền đã liệt kê trong namespace đó, không cho thao tác tương tự trên namespace khác. Tuy nhiên, nếu một user được cấp **cluster-admin** qua kênh khác, hạn chế ở RoleBinding này không thu hồi quyền rộng đã có.

### 7.3. Bảo vệ ResourceQuota khỏi bị nới

Nếu developer có thể `update` hoặc `delete` ResourceQuota của chính namespace, quota không còn là guardrail đáng tin cậy. Nên tách:

- **Platform admin:** tạo/sửa namespace, quota, LimitRange, policies.
- **Application deployer:** triển khai Deployment/Service/ConfigMap được duyệt, không sửa quota.
- **Read-only auditor:** đọc resources, policy và events.
- **CI/CD identity:** chỉ patch/update workload trong namespace và phạm vi cần thiết.

Cân nhắc admission policies/GitOps để ngăn thay đổi ngoài quy trình. Bảo vệ cả quyền tạo Pod với **hostPath, privileged, hostNetwork, service account token** nếu dùng multi-tenant; quota một mình không ngăn privilege escalation.

### 7.4. Kiểm tra quyền bằng kubectl

Từ một kubeconfig/identity **đã được cấp**:

~~~bash
# Kiểm tra quyền đối với namespace tương ứng.
kubectl auth can-i get deployments -n learning-staging
kubectl auth can-i patch deployments -n learning-staging

# Lệnh dưới kỳ vọng "no" với identity chỉ được cấp staging:
kubectl auth can-i patch deployments -n learning-prod
kubectl auth can-i delete resourcequotas -n learning-staging
~~~

Không dựa hoàn toàn vào lệnh `kubectl auth can-i --as=...` khi user không có quyền impersonate; với bài kiểm thử thực, dùng **đúng principal** staging và xác minh kết quả từ nguồn tin cậy.

### 7.5. ServiceAccount và workload identity

Pod có **Kubernetes ServiceAccount** để tương tác với Kubernetes API, nhưng đó **không tự động là một RAM role** được phép đọc OSS hoặc Secrets Manager.

Trên ACK, nếu ứng dụng cần Alibaba Cloud APIs, hãy dùng **cơ chế workload identity/RAM được hỗ trợ** (ví dụ RRSA với điều kiện tương ứng) và quyền hạn chế trên bucket/prefix. Không gắn AccessKey quản trị cloud vào Secret của mọi namespace.

Nếu service không cần gọi Kubernetes API, cân nhắc:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

Trường trên thuộc **Pod spec**. Không thêm vào Pod cần API token hoặc dùng identity dựa trên token khi chưa xác minh cơ chế phụ thuộc; điều đó có thể làm ứng dụng mất quyền hợp lệ.

## 8. NetworkPolicy và cô lập traffic giữa các namespace

### 8.1. Namespace không chặn network

Một Pod có thể gọi DNS:

~~~text
learning-api.learning-prod.svc.cluster.local
~~~

từ namespace staging nếu không có chính sách chặn và đường mạng hợp lệ. Vì vậy, không coi chỉ đổi namespace là bảo mật cho database hoặc API production.

### 8.2. Điều kiện ACK: Terway và Flannel

Theo hướng dẫn Alibaba Cloud ACK cập nhật 2026, **Kubernetes NetworkPolicy** có thể được áp dụng khi sử dụng **Terway với shared ENI mode và hỗ trợ NetworkPolicy được bật**, theo phiên bản/node pool tương thích. **Flannel** trên ACK không thực thi Kubernetes NetworkPolicy; một YAML NetworkPolicy có thể được API server chấp nhận nhưng không chặn traffic như mong muốn.

Cần xác minh plugin, mode, version và **negative test** trước khi tuyên bố môi trường staging đã được tách mạng.

### 8.3. Default deny ở namespace production

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: learning-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Với dataplane **thực thi NetworkPolicy**, policy này cô lập tất cả Pods trong `learning-prod` về ingress và egress, trừ những luồng được policy khác cho phép.

**Không triển khai nguyên trạng trên production** nếu chưa có allow rules cho CoreDNS, ingress/load balancer health checks, RDS, OSS, telemetry và các dependencies cần thiết; ứng dụng có thể mất toàn bộ kết nối.

### 8.4. Cho phép DNS từ production Pods

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: learning-prod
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
~~~

**Cần kiểm chứng nhãn CoreDNS và cách service dataplane xử lý DNS** trong cluster thực tế; không phải mọi addon đều giữ cùng labels. DNS có thể được chuyển tiếp qua Service ClusterIP nên policy cần được thử bằng `nslookup`/kết nối thật.

### 8.5. Giới hạn ingress theo namespace và Pod

Ví dụ frontend ở `learning-prod` có label `app=learning-web`, backend có label `app=learning-api`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-only-web
  namespace: learning-prod
spec:
  podSelector:
    matchLabels:
      app: learning-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: learning-web
      ports:
        - protocol: TCP
          port: 8080
~~~

Policy này cho frontend cùng namespace gọi port 8080. Khi kết hợp default deny, các traffic từ nơi khác chỉ được phép nếu có NetworkPolicy khác cho phép. **NetworkPolicy allow rules có tính cộng hợp (union)**; không có quy tắc Deny tường minh trong NetworkPolicy chuẩn.

Nếu ingress đi qua ALB/Ingress controller, cần cho phép **nguồn thực tế** theo đường mạng, health checks và cổng phù hợp, không chỉ frontend Pod. Không thêm `0.0.0.0/0` để chữa lỗi mà chưa phân tích.

## 9. Secrets, storage và dữ liệu giữa các môi trường

### 9.1. Secret per namespace không bằng secret an toàn tuyệt đối

Kubernetes Secret có phạm vi namespace cho API references chuẩn, nhưng:

- User có quyền `get` Secret trong namespace có thể đọc dữ liệu Secret theo quyền Kubernetes.
- Một privileged Pod hoặc đối tượng có quyền node/cluster-admin có thể làm suy yếu ranh giới.
- Secret được encode base64 trong manifest **không phải mã hóa dữ liệu secret an toàn**.
- Cần cơ chế encryption at rest của cluster, quản lý bí mật ngoài Kubernetes hoặc tích hợp KMS/Secrets Manager theo yêu cầu.

Không dùng Secret production trong staging; dữ liệu test nên dùng dữ liệu **giả**. Với Alibaba Cloud, cân nhắc KMS và Secrets Manager theo chiến lược quản trị chung.

### 9.2. PVC, PV và StorageClass

- **PVC** là namespaced; ResourceQuota có thể giới hạn số lượng và tổng **requests.storage**.
- **PV** và **StorageClass** là cluster-scoped; namespace quota không tự chặn một admin tạo PV/StorageClass.
- Với ACK CSI, PVC có thể tương ứng với **cloud disk hoặc NAS** tùy StorageClass, tạo chi phí cloud ngoài CPU/memory.
- PVC quota không thay **snapshot/backup retention**, encryption, storage class access hay phí lưu trữ.

Ví dụ quota `requests.storage: 60Gi` là tổng mức yêu cầu PVC được kiểm tra theo API, **không phải giới hạn byte người dùng ghi thực tế trên OSS**.

### 9.3. Môi trường phải tách dữ liệu và credentials

| Thành phần | Staging | Production |
| --- | --- | --- |
| RDS | DB staging / dữ liệu test | DB production riêng |
| OSS | Bucket/prefix test, quyền hạn chế | Bucket/prefix production, policy chặt |
| RAM/workload identity | Chỉ quyền staging | Chỉ quyền production |
| Ingress/DNS | staging.example.com | app.example.com |
| KMS/secret store | Key và secret staging theo chính sách | Key và secret prod theo chính sách |
| Logs/traces | Mask dữ liệu và retention ngắn hơn nếu hợp lý | Retention/tuân thủ theo nghiệp vụ |
| Backup | Phục hồi test và dữ liệu giả | RPO/RTO và kiểm thử restore chính thức |

**Namespace khác nhau nhưng cùng database password** là phân tách yếu. Nếu cả hai môi trường dùng cùng IAM role/bucket key, một lỗi trong staging có thể lan sang production.

## 10. Bài thực hành: chia staging và production cho Spring Boot

### 10.1. Mục tiêu kiến trúc

Bài thực hành sử dụng **ACK managed cluster thử nghiệm** đã được cấp quyền và có node capacity phù hợp. Không tác động tới môi trường thật.

~~~mermaid
flowchart TB
    DEV["CI/CD và người phát triển"] --> STG["learning-staging Namespace"]
    RELEASE["Release approver"] --> PROD["learning-prod Namespace"]
    STG --> STGPOD["Spring Boot Deployment + Service"]
    PROD --> PRODPOD["Spring Boot Deployment + Service"]
    STG --> STGQUOTA["ResourceQuota + LimitRange"]
    PROD --> PRODQUOTA["ResourceQuota + LimitRange"]
    RBAC["RAM + Kubernetes RBAC"] -. "Phân quyền" .-> STG
    RBAC -. "Phân quyền" .-> PROD
    NET["NetworkPolicy / SG / VPC"] -. "Cô lập luồng" .-> STG
    NET -. "Cô lập luồng" .-> PROD
    PRODPOD --> PRDDB[("RDS / OSS prod")]
    STGPOD --> TESTDB[("RDS / OSS test")]
    OBS["Cost Insights + CloudMonitor"] -. "Quan sát" .-> STG
    OBS -. "Quan sát" .-> PROD
~~~

Để tập trung vào quota, ứng dụng dùng **image Spring Boot demo** không xử lý dữ liệu cá nhân. Khi dùng môi trường production thật, nên tách cluster nếu threat model yêu cầu.

### 10.2. Bước 1 — Tạo namespaces

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning-staging
  labels:
    app.kubernetes.io/part-of: learning-platform
    environment: staging
    team: learning-services
    cost-center: learning
---
apiVersion: v1
kind: Namespace
metadata:
  name: learning-prod
  labels:
    app.kubernetes.io/part-of: learning-platform
    environment: production
    team: learning-services
    cost-center: learning
~~~

Lưu nội dung này vào manifest thuộc **repo/lab của người học** khi thực hiện bài, không tạo file ngoài phạm vi nhiệm vụ viết tài liệu hiện tại. Dùng lệnh có namespace rõ ràng để tránh triển khai nhầm:

~~~bash
kubectl apply -f namespaces.yaml
kubectl get namespaces --show-labels
kubectl config current-context
~~~

**Không đặt context production làm default một cách vô ý**. Nên có bước xác nhận cluster/context trước mọi thao tác ghi.

### 10.3. Bước 2 — Áp dụng ResourceQuota và LimitRange

Áp dụng hai manifest ở mục **4.3** và **5.2** cho `learning-staging`, và manifest ở **4.4** cho `learning-prod`. Production cũng nên có LimitRange riêng, được tính theo thực tế ứng dụng và load test, không mặc định copy staging.

~~~bash
kubectl apply -f staging-quota.yaml
kubectl apply -f staging-limit-range.yaml
kubectl apply -f prod-quota.yaml

kubectl get resourcequota -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging

kubectl get limitrange -n learning-staging
kubectl describe limitrange staging-default-limits -n learning-staging
~~~

Tên file lệnh là **gợi ý cho bài thực hành**, không phải file đã được tạo sẵn. Hãy lưu các khối YAML tương ứng khi thực hiện lab.

### 10.4. Bước 3 — Triển khai Deployment Spring Boot

Ví dụ triển khai trong **staging** với hai replicas; image là placeholder cần thay bằng artifact do nhóm sở hữu:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-api
  namespace: learning-staging
  labels:
    app: learning-api
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: learning-api
  template:
    metadata:
      labels:
        app: learning-api
    spec:
      automountServiceAccountToken: false
      containers:
        - name: learning-api
          image: registry.example.com/learning/api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 30
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: learning-api
  namespace: learning-staging
spec:
  type: ClusterIP
  selector:
    app: learning-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Ghi chú:**

- Đây là ví dụ **mang tính giảng dạy**, cần thay image thật và kiểm tra Registry credentials, ServiceAccount, network policy, TLS và các cấu hình bảo mật.
- Spring Boot Actuator health paths phải được bật theo phiên bản đang dùng; endpoint nhạy cảm không được public.
- `automountServiceAccountToken: false` chỉ hợp lý nếu workload này không cần Kubernetes API token hay cơ chế workload identity dựa vào token.
- Với Pod Security Admission `restricted`, manifest cần thêm securityContext thích hợp, đồng thời image phải tương thích với non-root/container policy.
- Quota staging ví dụ tính cho hai Pod này: requests.cpu **500m**, requests.memory **1 GiB**, limits.cpu **2 cores**, limits.memory **2 GiB**.

### 10.5. Bước 4 — Kiểm tra rollout

~~~bash
kubectl apply -f learning-api-staging.yaml
kubectl rollout status deployment/learning-api -n learning-staging
kubectl get deployments,pods,svc -n learning-staging
kubectl describe deployment learning-api -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging
~~~

Nếu image placeholder chưa được thay, Deployment có thể ở trạng thái **ImagePullBackOff**; đó là lỗi image, **không phải ResourceQuota**. Để kiểm chứng bài lab, phải dùng image do nhóm thực sự có quyền pull.

### 10.6. Bước 5 — Kiểm thử quota không vượt và vượt

Trong môi trường lab, tăng replicas trong phạm vi đủ quota:

~~~bash
# Hai Pod ban đầu -> dự kiến bốn Pod nếu quota và node capacity cho phép.
kubectl scale deployment learning-api -n learning-staging --replicas=4
kubectl rollout status deployment/learning-api -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging
~~~

Sau đó, tạo một **Deployment thử nghiệm riêng** có **5 replicas**, mỗi Pod yêu cầu **1 vCPU** và limit **1 vCPU**, memory request 512Mi, limit 1Gi. Với quota staging requests.cpu = 4, không thể admission đủ cả 5 Pods của workload đó nếu không có resource khác bị xóa và không có quota khác được điều chỉnh; test này chứng minh giới hạn tổng.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: quota-probe
  namespace: learning-staging
spec:
  replicas: 5
  selector:
    matchLabels:
      app: quota-probe
  template:
    metadata:
      labels:
        app: quota-probe
    spec:
      containers:
        - name: probe
          image: registry.example.com/learning/api:1.0.0
          resources:
            requests:
              cpu: "1"
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Trước khi thử, có thể scale `learning-api` về 2 replicas để tạo điều kiện lặp lại bài. Lưu ý **LimitRange staging max cpu 2**, nên từng container probe dùng 1 CPU **không vi phạm LimitRange**; lỗi phải đến từ tổng `requests.cpu` hoặc `limits.cpu` của ResourceQuota. 

Kiểm tra:

~~~bash
kubectl apply -f quota-probe.yaml
kubectl get deployment quota-probe -n learning-staging
kubectl describe deployment quota-probe -n learning-staging
kubectl get replicasets -n learning-staging
kubectl describe replicaset -n learning-staging <replicaset-name>
kubectl describe resourcequota staging-quota -n learning-staging
kubectl get events -n learning-staging --sort-by=.lastTimestamp
~~~

**Dự kiến:** Deployment object được tạo nhưng một số Pods bị từ chối với thông báo `exceeded quota`. Đừng chờ `kubectl rollout status` mãi khi đã cố tình tạo một workload vượt quota; cần đọc events và ghi kết quả.

### 10.7. Bước 6 — Kiểm thử LimitRange

Thực hiện hai phép thử riêng:

1. Tạo một Pod hợp lệ nhưng **không khai báo resource requests/limits**: sau admission, xem Pod spec thật để xác nhận giá trị mặc định được điền; nếu namespace đã gần quota thì test có thể bị từ chối vì quota trước khi Pod được tạo.
2. Tạo Pod với **CPU request hoặc limit lớn hơn max 2 CPU/Container**, ví dụ limit 4 CPU: phải bị từ chối do LimitRange theo điều kiện hỗ trợ.

Không cần dùng workload thật của học viên để test giới hạn; dùng image test, dữ liệu giả và môi trường được cấp quyền.

### 10.8. Bước 7 — Kiểm thử phân quyền staging/prod

- Dùng identity được cấp **deploy staging**, chạy `kubectl auth can-i patch deployments -n learning-staging`: kết quả nên là **yes**.
- Với cùng identity, thử `kubectl auth can-i patch deployments -n learning-prod`: nên **no**.
- Kiểm tra quyền `delete resourcequotas -n learning-staging`: nên **no**.
- Kiểm tra khả năng truy cập API production từ Pod staging qua **NetworkPolicy** và yêu cầu xác thực ứng dụng; với dataplane Terway được bật đúng, nguồn staging không trong allow rules phải bị chặn.

Không tiến hành sửa/xóa Deployment production để “thử quyền”; dùng `can-i` và negative test an toàn.

### 10.9. Bước 8 — Thu thập chứng cứ và cleanup

~~~bash
kubectl get resourcequota,limitrange -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging
kubectl get pods -n learning-staging -o wide
kubectl get events -n learning-staging --sort-by=.lastTimestamp
~~~

Ghi vào báo cáo: quota `Hard` / `Used`, số Pod Running/FailedCreate, nguyên nhân lỗi, tài nguyên cấp cho từng Pod, kết quả RBAC, log network policy và ước tính chi phí.

Sau khi lab kết thúc, xóa **chỉ tài nguyên thử nghiệm đã tạo** theo quy trình và đúng kubecontext; không xóa namespace production hay những namespace hệ thống.

## 11. Vận hành quota với HPA, CronJob và rolling update

### 11.1. HPA và quota

Ví dụ HPA cho staging:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: learning-api
  namespace: learning-staging
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: learning-api
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

HPA cần nguồn metrics phù hợp; khi dùng CPU utilization, container cần có **CPU requests** để tính tỉ lệ. Ví dụ quota staging `limits.cpu=8` có thể cho phép sáu Pods ứng dụng nếu các workload khác không tiêu thụ vượt giới hạn, nhưng quota còn phải dự phòng rollout surge và các Pods khác.

Kiểm tra:

~~~bash
kubectl get hpa -n learning-staging
kubectl describe hpa learning-api -n learning-staging
kubectl describe quota staging-quota -n learning-staging
kubectl get events -n learning-staging --sort-by=.lastTimestamp
~~~

Nếu `kubectl get hpa` hiện desired replicas cao nhưng Deployment chưa có đủ Pods, xem **ReplicaSet/Quota** thay vì chỉ thay ngưỡng HPA.

### 11.2. CronJob sinh nhiều Jobs

Một CronJob chạy mỗi phút nhưng job kéo dài 10 phút có thể tạo nhiều đối tượng Job/Pod chồng lấn. Cần phối hợp:

- `concurrencyPolicy: Forbid` hoặc cơ chế phù hợp để hạn chế chồng lấn.
- `successfulJobsHistoryLimit` / `failedJobsHistoryLimit` và TTL controller khi hỗ trợ.
- `activeDeadlineSeconds` cho job có điểm dừng rõ ràng.
- Quota `count/jobs.batch` và `pods` để tránh cạn tài nguyên namespace.
- Cảnh báo khi backlog hoặc job thất bại.

Nếu quota Job/POD quá thấp, những job cần xử lý sự kiện khẩn cấp cũng có thể bị từ chối. Quota phải có **dự toán nhu cầu burst** và mức ưu tiên phù hợp.

### 11.3. Quota và rollout gây tắc

Trường hợp `maxSurge: 1`, quota đã đầy, Deployment mới không tạo được Pod bổ sung. Những lựa chọn:

1. Điều chỉnh số Pod hoặc workload khác để giải phóng quota.
2. Tăng quota **có phê duyệt** sau khi xác minh node capacity và ngân sách.
3. Thay chiến lược rollout nếu đánh đổi availability chấp nhận được.
4. Dùng môi trường/cluster mới cho blue-green nếu yêu cầu zero downtime và quota production chật.
5. Không hạ `maxUnavailable` hoặc tăng `maxSurge` mà không tính quota lại.

### 11.4. Khi quota bị hạ dưới `Used`

Quota không lập tức xóa các Pod hiện hữu. Trường hợp `Used > Hard` sau khi operator hạ quota, resource hiện hữu vẫn có thể tồn tại, nhưng admission mới bị từ chối. Cần lên lịch giảm workload hoặc tăng lại quota theo capacity thực, không đánh giá là quota engine “không hoạt động”.

## 12. Xử lý sự cố namespace và ResourceQuota

### 12.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| `Error from server (Forbidden)` khi apply | RBAC hoặc ResourceQuota | Đọc message: `cannot create resource` hay `exceeded quota` |
| Deployment tạo được, ít Pods hơn replicas | ReplicaSet bị quota deny, scheduler thiếu capacity, image pull | `describe deployment/rs`, events |
| `exceeded quota: staging-quota` | Used + Requested vượt Hard | `kubectl describe quota` |
| `must specify limits/requests` | CPU/memory quota yêu cầu khai báo, thiếu LimitRange defaults | Pod resources, LimitRange |
| `maximum cpu usage per Container` | LimitRange max bị vượt | `describe limitrange`, resource specs |
| Pod Pending dù quota còn | Node CPU/RAM thiếu, taints, affinity, Pod IP, PVC | `kubectl describe pod`, scheduler events |
| HPA muốn tăng nhưng không có Pod mới | Quota thiếu headroom hoặc node không đủ | HPA + ReplicaSet + quotas |
| Spring Boot bị OOMKilled | Memory limit quá thấp hoặc heap/native memory cao | Pod LastState, memory usage, JVM |
| CPU request thấp, p99 tăng | CPU throttling/undersizing/downstream | Throttling metrics, load test, tracing |
| Staging gọi được production dù khác namespace | Chưa có/không enforce NetworkPolicy | CNI mode, policy, source tests |
| NetworkPolicy áp dụng nhưng không chặn | ACK Flannel/unsupported Terway mode, selectors sai | CNI, Terway support, logs |
| Dev xem được Secret production | RBAC quá rộng, privileged workload, cluster-admin | RoleBindings/ClusterRoleBindings và service account |
| Namespace `Terminating` kéo dài | Object finalizers/CSI/API service có lỗi | Objects/finalizers; không xóa force tùy tiện |
| Cost Insights namespace = 0 bất thường | Chưa bật Cost Insights, request CPU không có, dữ liệu chưa đồng bộ | Cost Suite config, CPU requests, billing window |
| Quota storage còn nhưng PVC Pending | StorageClass/zone/disk quota/KMS hoặc CSI lỗi | PVC events, StorageClass, cloud quota |
| Đặt quota thấp không giảm hóa đơn | Các node ECS vẫn đang chạy | Node pool, billing, autoscaler và utilization |

### 12.2. Quy trình xử lý theo tầng

1. Xác định **kubecontext, namespace, object kind/name, timestamp** và principal đang dùng.
2. Nếu `Forbidden`, phân biệt **RBAC denial** với **quota admission denial** qua thông báo.
3. Xem `kubectl describe resourcequota` và `limitrange`; so sánh Hard/Used và manifest requests/limits.
4. Với Deployment, xem **ReplicaSet events** để tìm FailedCreate; đừng chỉ xem trạng thái Deployment.
5. Nếu Pod tồn tại nhưng Pending, chuyển sang **scheduler/Node/ENI/PVC**.
6. Nếu Pod Running nhưng API lỗi, xem readiness, Service endpoints, NetworkPolicy, SG, RDS/OSS IAM và Spring Boot logs.
7. Điều chỉnh **một yếu tố** trong môi trường test, đo lại HPA/rollout/latency/cost.
8. Ghi nguyên nhân gốc và sửa manifest/GitOps policy để tránh lặp lại.

### 12.3. Lệnh quan sát an toàn

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl get resourcequota,limitrange -n learning-staging
kubectl describe resourcequota staging-quota -n learning-staging
kubectl describe limitrange staging-default-limits -n learning-staging
kubectl get deployments,replicasets,pods,hpa -n learning-staging
kubectl get events -n learning-staging --sort-by=.lastTimestamp
kubectl auth can-i patch deployments -n learning-prod
~~~

Không dùng `kubectl delete namespace` để chữa quota, vì thao tác này xóa hàng loạt namespaced resources và có thể kéo theo mất dữ liệu.

## 13. Quan sát, FinOps và chi phí theo namespace trong ACK

### 13.1. ResourceQuota không phải hóa đơn

ResourceQuota là giới hạn **số resource và requests/limits**. Nó không tương đương:

- Số CPU giây thực được tính tiền.
- Hóa đơn ECS của node pool trong tháng.
- Phí ALB/SLB, NAS/cloud disk, OSS, NAT, EIP, data transfer hoặc logs.
- Chi phí tự động giảm khi namespace dùng ít CPU nếu các ECS node vẫn giữ nguyên.

Có thể quota cao nhưng chi phí thấp khi không có workloads; cũng có thể quota thấp nhưng chi phí cloud vẫn cao vì node pool luôn chạy hoặc PVC/LB tồn tại.

### 13.2. ACK Cost Insights

Alibaba Cloud ACK cung cấp **Cost Insights** để phân tích theo **cluster, namespace, node pool và application**, khi tính năng được hỗ trợ và bật. Theo tài liệu cập nhật **13/10/2026**, công cụ có thể phân bổ chi phí Pod bằng mô hình dựa trên **CPU requests, memory requests hoặc trọng số kết hợp**, có xét mức giá của node chứa Pod.

Ví dụ:

~~~text
Namespace learning-prod:
  Estimated Pod cost = sum(estimated allocated cost of Pods in namespace)

Allocated cost of a Pod (conceptual):
  (Pod resource request / Node capacity) × Node cost
~~~

Đây là **mô hình ước tính**. Alibaba Cloud lưu ý chi phí theo namespace dựa trên list/original billing cost hoặc công thức phân bổ và **không nhất thiết khớp hóa đơn cuối** do giảm giá, savings plans, coupon và thời điểm đồng bộ.

Đặc biệt, theo tài liệu ACK, **Pods không cấu hình CPU Resource Request có thể không được đưa vào thống kê chi phí namespace trong mô hình mặc định**. Vì vậy, **LimitRange và khai báo requests** vừa giúp scheduling/quota vừa giúp báo cáo FinOps chính xác hơn.

### 13.3. Dashboard và cảnh báo gợi ý

| Chỉ số | Ý nghĩa |
| --- | --- |
| `ResourceQuota used/hard` theo key | Còn bao nhiêu headroom cho tạo mới |
| Admission rejected / FailedCreate events | Dấu hiệu quota hoặc policy cản rollout |
| HPA desired/current replicas | Nhu cầu replicas và kết quả thực |
| Pod Pending/Unschedulable | Node resource hoặc điều kiện scheduling không đáp ứng |
| Namespace CPU/memory requests vs usage | Đánh giá over/under-provision |
| CPU throttling, OOMKilled | Requests/limits không phù hợp |
| PVC requested capacity | Rủi ro tăng phí cloud disk/NAS |
| LoadBalancer services count | Tránh tạo nhiều LB ngoài ngân sách |
| Namespace/node pool cost estimation | Phân bổ trách nhiệm và tối ưu |
| 5xx, p95/p99, queue lag | Kết quả nghiệp vụ, tránh tối ưu quota gây outage |

Cảnh báo quota sắp chạm trần không nên tự động tăng quota vô hạn: phải có **budget, cluster capacity và chính sách phê duyệt**.

### 13.4. Quy trình thay quota production

Tài liệu ACK khuyến nghị sửa quota trong **giờ thấp điểm**, kiểm tra mức sử dụng trước, dự phòng cho **HPA scale-out** và theo dõi cluster **ít nhất 30 phút** sau điều chỉnh.

Runbook:

1. Ghi `Used`/`Hard`, resource owners và lý do thay đổi.
2. Ước tính số Pods tối đa (HPA + rollout + jobs).
3. Đối chiếu Node allocatable, Pod IP/vSwitch/ENI, PVC/disk quota và chi phí.
4. Xem tác động sang môi trường khác và HA một node/zone.
5. Review và approve thay đổi trong GitOps/IaC.
6. Áp dụng trong cửa sổ bảo trì phù hợp.
7. Quan sát 30 phút hoặc lâu hơn theo workload/chu kỳ scaling.
8. Rollback hoặc chỉnh phương án khi xuất hiện FailedCreate, p99 hoặc chi phí tăng.

## 14. Khi ResourceQuota tĩnh không đủ: capacity scheduling

### 14.1. Vấn đề quota phân mảnh

Một namespace staging được giới hạn requests.cpu = 4, nhưng chỉ dùng 0.5 CPU; production cần thêm 3 CPU khi có spike mà quota production đã đầy. Tài nguyên cluster có thể còn nhưng production không được phép dùng vì trần namespace của chính nó.

**ResourceQuota chuẩn** là **hard cap theo namespace**; không chuyển một phần “quota chưa dùng” từ namespace staging sang production tự động. Ngược lại, tăng trần trên nhiều namespace có thể khiến chúng cùng lúc tạo workload vượt capacity vật lý.

### 14.2. ElasticQuotaTree trên Alibaba Cloud

Alibaba Cloud ACK có tính năng **capacity scheduling/ElasticQuotaTree** cho những cluster và addon được hỗ trợ, cho phép lập cây quota theo team và chia sẻ capacity nhàn rỗi có kiểm soát.

Khái niệm:

- **Quota hierarchy:** quota cấp tổ chức → team → nhóm namespace.
- **Minimum/guarantee và maximum:** xác định bảo đảm và mức dùng có thể tăng lên.
- **Borrow unused capacity:** tận dụng tài nguyên đội khác không dùng, sau đó reclaim theo chính sách.
- **Scheduler integration:** quy tắc phân bổ capacity động thay vì chỉ hard caps cố định.

Theo tài liệu Alibaba Cloud (17/06/2026), một số use case cần **ACK managed Pro** và các component như **ack-koordinator/ack-scheduler** theo điều kiện hỗ trợ.

**Không coi ElasticQuotaTree là alias của ResourceQuota chuẩn**: đây là tính năng scheduling bổ sung với CRDs, controller, phiên bản và chi phí vận hành riêng. Với bài toán nhỏ, bắt đầu bằng ResourceQuota + LimitRange đơn giản rồi đo nhu cầu thực.

## 15. Chuyển đổi và dọn dẹp môi trường

### 15.1. Namespace không phải “thẻ đánh dấu” có thể đổi tại chỗ

Phần lớn Kubernetes namespaced resources có namespace cố định trong metadata; không thể thay `metadata.namespace` của Deployment đang tồn tại từ staging thành prod và coi như di chuyển tại chỗ.

Quy trình promote nên:

1. Build một **immutable container image** với tag/digest có thể xác minh.
2. Tạo manifest/Kustomize/Helm values riêng cho mỗi môi trường.
3. Deploy cùng image digest sang staging, test SLO và migration.
4. Sau approval, deploy manifest mới tới production namespace/cluster.
5. Quản lý database migration backward-compatible, secret và environment-specific endpoints.
6. Có rollback image và data plan.

**Không sao chép nguyên Secret/RDS credential production sang staging**. Nếu cần dữ liệu gần thực, dùng kỹ thuật masking và quyền phù hợp.

### 15.2. Xóa namespace là thao tác phá hủy

Xóa namespace sẽ bắt đầu xóa các namespaced resources, gồm Deployment, Pod, Secret, PVC và nhiều đối tượng khác. Với PVC, hậu quả lên **PV/cloud disk** phụ thuộc reclaim policy và CSI; có thể dẫn tới xóa dữ liệu.

Không chạy `kubectl delete namespace learning-prod` như thao tác cleanup đơn giản. Với lab, nên xóa từng workload/quota thử nghiệm, xác minh target và quyền owner. Nếu namespace `Terminating`, điều tra finalizers/CSI thay vì force-remove finalizer không hiểu tác động.

### 15.3. Chuẩn hóa bằng GitOps và policy

- Namespace, quota, LimitRange, RBAC, NetworkPolicy được version-control.
- Pipeline chỉ deploy vào đúng cluster/namespace qua service account có quyền tối thiểu.
- PR sửa quota cần review về capacity, SLO và cost.
- Admission/Policy engine chặn privileged Pod, namespace không đúng, image không đạt chuẩn hoặc secret thiếu bảo vệ.
- Dashboard theo team/environment label, ACK Cost Insights, cluster operations logs.
- Không dùng lệnh console thủ công để “fix tạm” rồi quên đồng bộ với GitOps source.

## 16. Những nhầm lẫn thường gặp

**“Namespace cô lập hoàn toàn production.”** Sai. Nó chủ yếu tách resource names và quyền API theo scope; cluster, nodes, CNI, CSI và network có thể vẫn dùng chung.

**“ResourceQuota giữ sẵn 4 CPU cho staging.”** Sai. Đây là giới hạn tối đa về request, không phải tài nguyên vật lý được reserve.

**“Có ResourceQuota thì không cần LimitRange.”** Sai. Một container có thể dùng gần hết quota; thiếu default requests/limits cũng có thể bị admission từ chối.

**“ResourceQuota dựa vào CPU thực trong Prometheus.”** Sai. Quota tính từ resources/object declarations theo semantics, không phải thống kê CPU từng giây.

**“Hạ quota sẽ tự xóa các Pod vượt mức.”** Sai. Kubernetes không tự xóa resource hiện có chỉ vì hạ `Hard`.

**“Deployment apply thành công nghĩa là replicas đủ.”** Sai. ReplicaSet có thể tạo Pod thất bại vì quota.

**“HPA tự mở rộng quota khi cần.”** Sai. HPA điều chỉnh desired replicas nhưng vẫn chịu namespace quota và cluster/node capacity.

**“LimitRange sửa ngay mọi Pod cũ.”** Sai. Admission defaults/limits không tự thay Pods đã tạo trước đó.

**“CPU request 250m nghĩa là Pod chỉ dùng tối đa 250m.”** Sai. Request liên quan scheduling, limit mới là trần.

**“CPU limit gấp đôi request luôn làm API nhanh hơn.”** Không chắc. JVM GC, CPU throttling, RDS và concurrency cần benchmark.

**“NetworkPolicy có hiệu lực chỉ vì kubectl apply không lỗi.”** Sai. CNI phải hỗ trợ enforcement, đặc biệt cần kiểm tra Terway shared ENI trên ACK.

**“Một namespace dùng được toàn bộ Secret namespace khác nếu biết tên.”** Sai đối với reference chuẩn; nhưng quyền Kubernetes/node bị cấp rộng có thể vượt ranh giới bảo vệ.

**“Quota cho PVC giới hạn tổng số byte trong OSS.”** Sai. PVC và OSS là những loại tài nguyên khác nhau.

**“Namespace cost trong Cost Insights chính xác bằng hóa đơn Alibaba Cloud.”** Sai. Đó là mô hình ước tính và phân bổ, có độ lệch theo giảm giá, node, requests và thời điểm dữ liệu.

**“Một namespace có thể được đổi tên như một folder.”** Kubernetes không hỗ trợ rename Namespace như đổi tên thư mục; cần tạo và triển khai lại resource theo quy trình.

## 17. Checklist triển khai và câu hỏi ôn tập

### 17.1. Checklist trước khi đưa workload vào production

- [ ] Đã xác định ranh giới dev/staging/prod phù hợp threat model: namespace, node pool, cluster hoặc account.
- [ ] Namespace có naming convention, environment/team/cost labels và owner.
- [ ] Không dùng default/kube-system cho ứng dụng nghiệp vụ mới.
- [ ] ResourceQuota giới hạn requests/limits CPU/memory và số Pod theo capacity test.
- [ ] Quota PVC/storage, Services/LoadBalancer, Secrets/ConfigMaps/Jobs phản ánh nhu cầu thật.
- [ ] Có LimitRange default requests/limits hợp lý hoặc khai báo tường minh trên mọi container.
- [ ] Đã tính headroom cho HPA max replicas, rolling update maxSurge, CronJob/job bursts.
- [ ] Node pools, IP vSwitch/ENI, storage class và zone capacity đủ cho requests khi scale-out.
- [ ] Quyền RAM + Kubernetes RBAC được phân theo môi trường và đội, không cấp cluster-admin cho developer thường ngày.
- [ ] Developer không có quyền sửa/xóa ResourceQuota, LimitRange hoặc network guardrails.
- [ ] ServiceAccounts và workload RAM identities có quyền tối thiểu, không dùng secret production ở staging.
- [ ] NetworkPolicy được cấu hình **và kiểm thử enforcement** trên CNI hỗ trợ; không coi namespace là network firewall.
- [ ] Có Security Group/VPC, TLS, RDS/OSS access policies và application-level authorization.
- [ ] Có Pod Security Admission/securityContext phù hợp, hạn chế privileged/hostPath/hostNetwork nếu cần.
- [ ] Đã kiểm tra quota exceeded và LimitRange violation bằng negative tests an toàn.
- [ ] Có dashboard ResourceQuota Used/Hard, HPA, ReplicaSet FailedCreate và Pod Pending.
- [ ] ACK Cost Insights/FinOps được bật khi phù hợp, phân tích costs theo namespace có chú thích ước tính.
- [ ] Có runbook đổi quota trong giờ thấp điểm và giám sát sau thay đổi.
- [ ] CI/CD/GitOps phân quyền deployment theo cluster/namespace, có approval cho production.
- [ ] Có backup, rollback và dữ liệu test riêng trước khi đổi hoặc xóa namespace.

### 17.2. Câu hỏi tự đánh giá

1. Namespace khác cluster ở ranh giới kỹ thuật và bảo mật thế nào?
2. Kể tên ít nhất ba namespaced resources và ba cluster-scoped resources.
3. Vì sao có thể tạo hai Deployment cùng tên ở hai namespace?
4. Vì sao namespace staging có thể gọi Service production nếu không có NetworkPolicy?
5. `ResourceQuota spec.hard.requests.cpu` tính giá trị gì? Có giữ trước CPU node không?
6. `limits.memory` trong Pod khác với memory request như thế nào?
7. Vì sao cần LimitRange khi namespace đã có ResourceQuota?
8. Nếu quota CPU có Hard = 4 và Used = 3.5, có tạo thêm Pod request 1 CPU được không?
9. Vì sao Deployment tạo thành công nhưng số Pod chạy thấp hơn replicas?
10. Hạ ResourceQuota xuống dưới Used có lập tức xóa Pod không?
11. Tại sao rollout `maxSurge: 1` cần quota bổ sung dù replicas khai báo không đổi?
12. HPA có thể scale thành công khi quota hết không?
13. ACK phân biệt RAM authorization và Kubernetes RBAC authorization thế nào?
14. NetworkPolicy có bảo vệ namespace ACK dùng Flannel không?
15. Tại sao phải thử quyền `kubectl auth can-i` bằng principal đúng?
16. PVC quota có tự chặn chi phí OSS hoặc tổng dung lượng log ngoài cluster không?
17. Những số liệu nào cần xem khi Pod Pending nhưng ResourceQuota còn dư?
18. Tại sao Cost Insights theo namespace có thể khác hóa đơn Alibaba Cloud?
19. Khi nào nên tạo production ACK cluster riêng thay vì chỉ namespace?
20. Bạn sẽ kiểm chứng staging không sửa được production và không cản HPA production bằng cách nào?

**Gợi ý trả lời:** (1) Namespace soft isolation trong cùng cluster; cluster tách control plane/nodes. (2) Deployment/Service/Secret là namespaced, Node/PV/StorageClass là cluster-scoped. (3) Kubernetes xác định tên trong phạm vi namespace. (4) Network không tự bị chặn. (5) Tổng CPU requests; không reserve node capacity. (6) Request dùng scheduling, limit là trần thực thi cgroup. (7) Quota giới hạn tổng, LimitRange giới hạn từng đối tượng và tạo defaults. (8) Không, vượt Hard. (9) ReplicaSet Pods có thể bị quota/scheduler từ chối. (10) Không. (11) Pod mới xuất hiện song song với Pod cũ. (12) Không nếu thiếu quota admission. (13) RAM cho cloud infrastructure APIs, RBAC cho Kubernetes resources. (14) Không theo ACK NetworkPolicy support hiện hành. (15) Quyền impersonation/nhóm khác có thể gây kết luận sai. (16) Không. (17) Node CPU/memory, taints, zone, Pod IP, PVC. (18) Ước tính dựa trên requests/node và giá gốc, chưa nhất thiết khớp giảm giá. (19) Khi cần blast radius, compliance và tenant isolation mạnh. (20) RBAC negative test, NetworkPolicy negative test, quota/HPA capacity calculations và mô phỏng rollout.

## 18. Tài liệu chính thức để đối chiếu

Khả năng và giao diện ACK có thể thay đổi theo phiên bản Kubernetes, edition, CNI và region. Các nguồn chính thức liên quan:

- [ACK: Manage namespaces and quotas](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/manage-namespaces-and-resource-quotas-1) — tạo namespace bằng console/kubectl, quota CPU/memory và điều chỉnh quota an toàn; cập nhật 03/08/2026.
- [ACK: Multi-tenancy security](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/multi-tenancy-security) — ranh giới namespace, RBAC, network policies, quota/limit range và node/cluster isolation.
- [ACK: Authorization overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/) — RAM và Kubernetes RBAC, scope của role và các quyền ACK.
- [ACK: Best practices for authorization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/best-practices-of-authorization) — nhóm vai trò, phân quyền cluster/namespace.
- [ACK: Use NetworkPolicy](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-network-policies) — mạng Terway và khả năng thực thi policy.
- [ACK: Cost Insights](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-cost-analysis) — dashboard costs theo namespace/node pool/workload; cập nhật 13/10/2026.
- [ACK: Capacity scheduling with ElasticQuotaTree](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-capacity-scheduling/) — quota chia sẻ động và prerequisites.
- [ACK: Cluster quotas/limits](https://www.alibabacloud.com/help/en/ack/product-overview/limits) — cluster quotas, giới hạn resources/node/network.
- [Kubernetes: Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — scope và giới hạn của Namespace.
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — quotas theo compute, storage, object count, admission và scope.
- [Kubernetes: Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — default, min/max requests/limits cho container/PVC.
- [Kubernetes: Configure memory and CPU quotas](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/quota-memory-cpu-namespace/) — bài tập quota và ví dụ lỗi exceeded quota.

**Kết luận:** **Namespace tổ chức tài nguyên, ResourceQuota giới hạn tổng mức khai báo, LimitRange điều chỉnh ngân sách mỗi workload; không thành phần nào một mình tạo ra môi trường production cô lập hoàn toàn.** Một thiết kế ACK vững cần phối hợp RAM/RBAC, NetworkPolicy được CNI thực thi, secret và data separation, capacity planning cho HPA/rolling update, monitoring và ACK Cost Insights. Nếu rủi ro bảo mật hoặc tính sẵn sàng vượt phạm vi shared cluster, hãy tách cluster/tài khoản và quản lý quá trình phát hành giữa các môi trường bằng pipeline có kiểm soát.
