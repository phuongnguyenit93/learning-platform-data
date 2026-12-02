# Triển khai Kubernetes bằng RabbitMQ Cluster Operator

## Mục tiêu học tập

RabbitMQ thường là thành phần giữ các sự kiện đơn hàng, thông báo, job xử lý nền hoặc thông điệp giữa nhiều hệ thống. Khi triển khai vào Kubernetes, chỉ tạo một `Deployment` có ba replica **không tự tạo thành RabbitMQ cluster an toàn**: mỗi broker cần danh tính node ổn định, cơ chế peer discovery, dữ liệu bền vững, giao tiếp liên node và kế hoạch phục hồi. **RabbitMQ Cluster Operator** giúp khai báo mong muốn đó dưới dạng Kubernetes Custom Resource, rồi tự tạo/duy trì các tài nguyên cần thiết.

Bài này thuộc chương **Triển khai** trong module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Kiến thức được kết nối với exchange, queue, binding/routing, publisher confirms, consumer acknowledgements, retries/DLX, quorum queues, bảo mật, giới hạn tải và vận hành cluster. Học xong bạn có thể:

1. Phân biệt **RabbitMQ Cluster Operator** với **Messaging Topology Operator**, Helm chart và Kubernetes StatefulSet thông thường.
2. Cài Cluster Operator, khai báo `RabbitmqCluster` và xác minh các Pods, Services, StatefulSet, Secrets, PVCs được tạo.
3. Lập kế hoạch `replicas` lẻ, StorageClass, CPU/RAM, anti-affinity, failure domains, PodDisruptionBudget và rolling maintenance.
4. Kết nối ứng dụng Spring Boot/Java Client qua Kubernetes Service, hiểu Secret quản trị và mô hình tài khoản ứng dụng ít đặc quyền.
5. Bật AMQPS/TLS, bảo vệ inter-node traffic, giới hạn truy cập bằng NetworkPolicy.
6. Khai báo exchange/queue/binding bằng Messaging Topology Operator hoặc quy trình quản lý topology đã chọn.
7. Quan sát `status.quorumStatus`, RabbitMQ Prometheus metrics, pod health, disk/memory alarms và leader/member health.
8. Phân biệt **operator reconciliation**, **RabbitMQ rolling upgrade**, **cluster scaling** với quorum queue membership.
9. Thực hành kiểm tra pod restart, drain một node, producer reconnect và consumer redelivery mà không giả định exactly-once.
10. Xây dựng runbook phục hồi và checklist production, tránh các thao tác xóa PVC/`reset` có thể phá hủy dữ liệu.

> **Phạm vi:** RabbitMQ Cluster Operator hiện hành, Kubernetes và RabbitMQ AMQP 0-9-1. Ví dụ chỉ để chạy trên cluster lab có quyền quản trị; thông số tài nguyên, phiên bản và StorageClass phải được xác minh theo môi trường thực. Tài liệu cài đặt chính thức có **ma trận tương thích theo từng phiên bản operator/Kubernetes/RabbitMQ**; kiểm tra trước khi áp dụng, nhất là khi dùng tính năng TLS, startup probe hoặc thay đổi phiên bản.

## 1. Vì sao Kubernetes Deployment có nhiều replicas chưa đủ?

Một broker RabbitMQ không phải stateless HTTP server. Nếu chạy `kubectl scale deployment rabbitmq --replicas=3` mà không cấu hình peer discovery và dữ liệu ổn định, bạn có thể tạo **ba RabbitMQ brokers độc lập**, không phải một cluster. Pod bị xóa có thể được tạo lại với volume mới, mất messages hoặc metadata đang giữ.

Với workloads cần độ tin cậy, thường cần:

- **Stable node names:** StatefulSet tạo tên pod có thứ tự `orders-rmq-server-0`, `orders-rmq-server-1`, `orders-rmq-server-2`.
- **Peer discovery:** RabbitMQ nodes nhìn thấy nhau và join cùng cluster qua Kubernetes DNS và quyền truy cập phù hợp.
- **Erlang cookie:** node cùng cluster cần thông tin xác thực inter-node nhất quán; Secret được quản lý an toàn.
- **Persistent Volume Claims:** lưu message, queue state và metadata theo từng node.
- **Service cho client:** ứng dụng kết nối tới RabbitMQ mà không hardcode Pod IP.
- **Cơ chế khởi động/dừng an toàn:** node cần đủ thời gian trở lại, queue leader/quorum phải được quan sát.
- **Phân tán trên nodes/AZ:** tránh để ba replicas nằm trên một host/rack/availability zone.
- **Monitoring, backup và runbook:** Pod Running không chứng minh quorum hay publisher confirms đang hoạt động.

**Cluster Operator** tự tạo phần lớn tài nguyên Kubernetes này từ một `RabbitmqCluster` CR và liên tục **reconcile desired state** với actual state.

## 2. Kiến trúc RabbitMQ Cluster Operator

```mermaid
flowchart TB
    DEV["GitOps / kubectl apply<br/>RabbitmqCluster YAML"] --> API["Kubernetes API<br/>RabbitmqCluster CRD"]
    API --> OP["RabbitMQ Cluster Operator<br/>Deployment trong rabbitmq-system"]
    OP -->|"reconcile"| SS["StatefulSet<br/>orders-rmq-server"]
    OP --> SVC["Client Service: orders-rmq"]
    OP --> HEAD["Headless Service: orders-rmq-nodes"]
    OP --> SEC["Secrets + Config + ServiceAccount"]
    SS --> P0["Pod server-0 + PVC-0"]
    SS --> P1["Pod server-1 + PVC-1"]
    SS --> P2["Pod server-2 + PVC-2"]
    HEAD -. "peer discovery / node DNS" .-> P0
    HEAD -.-> P1
    HEAD -.-> P2
    APP["Spring Boot / Java Client"] -->|"AMQP(S) qua Service"| SVC
    SVC --> P0
    SVC --> P1
    SVC --> P2
```

### Những tài nguyên có vai trò gì?

| Tài nguyên | Operator tạo/quản lý | Ý nghĩa |
| --- | --- | --- |
| `CustomResourceDefinition rabbitmqclusters.rabbitmq.com` | Khi cài Operator | Định nghĩa API cho `RabbitmqCluster` |
| `RabbitmqCluster` | Người dùng/GitOps tạo | Mô tả **desired state**: nodes, image, storage, TLS, resources... |
| `StatefulSet` | Có | Đảm bảo pod identity và quản lý rollout theo quy tắc |
| `Service`, `Headless Service` | Có | Client endpoint và DNS peer discovery |
| `PersistentVolumeClaim` | Có qua StatefulSet template | Lưu dữ liệu node, không giống ephemeral container filesystem |
| `Secret`, `ConfigMap`, `ServiceAccount` | Có | Credentials/config/cluster internals, quyền và danh tính |
| `PodDisruptionBudget` | Có thể khai báo riêng | Hạn chế **voluntary disruptions**, không bảo vệ khỏi mọi node failures |
| `ServiceMonitor/PodMonitor` | Tùy Prometheus Operator | Scrape RabbitMQ/operator metrics |

**Lưu ý tên:** Cluster Operator chỉ quản lý **broker cluster**. Nó **không tự tạo** exchange `orders.events`, queue `orders.billing.q` và binding `orders.created` dựa trên RabbitmqCluster CR. Để quản lý objects trong RabbitMQ theo Kubernetes API, dùng **RabbitMQ Messaging Topology Operator** (operator thứ hai, cài riêng), hoặc IaC/definitions/ứng dụng với hợp đồng ownership rõ.

### Cluster Operator khác Messaging Topology Operator

| Câu hỏi | Cluster Operator | Messaging Topology Operator |
| --- | --- | --- |
| Tạo RabbitMQ Pods/StatefulSet/PVC? | **Có** | Không |
| Quản lý broker image, CPU, memory, TLS? | **Có** | Không |
| Tạo exchanges/queues/bindings? | Không trực tiếp qua `RabbitmqCluster` | **Có** qua `Exchange`, `Queue`, `Binding` CRs |
| Tạo vhosts/users/permissions/policies? | Không phải workflow topology chính | **Có** bằng CRs tương ứng |
| Có dùng độc lập không? | Có thể chỉ dùng Cluster Operator | Topology Operator dùng RabbitMQ qua Management API (có thể kết nối broker không do Cluster Operator quản lý) |
| Khả năng reconcile | Kubernetes broker resources | RabbitMQ messaging topology |

## 3. Chuẩn bị môi trường và ma trận tương thích

### 3.1. Prerequisites

Trước khi chạy:

1. Có **Kubernetes cluster** thật sự (kind/minikube/managed Kubernetes) và `kubectl` đã cấu hình đúng context.
2. Có RBAC để tạo namespace, CRDs, ClusterRole/RoleBindings và cài Operator; nếu môi trường hạn chế quyền thì đội platform phải cài trước.
3. Có **ít nhất ba worker nodes** nếu muốn ba RabbitMQ pods nằm trên ba node khác nhau; lab một node chỉ phù hợp thử API, không chứng minh HA.
4. Có StorageClass cung cấp PVC có thể mount/persist đúng lifecycle, đủ disk IOPS, dung lượng và replication theo hạ tầng.
5. Có CNI/DNS cho inter-node peer discovery và network policy nếu cần.
6. Kiểm tra version compatibility của **Cluster Operator**, RabbitMQ server image, Kubernetes và cert-manager. Tài liệu cài đặt mới nêu các điều kiện khác tài liệu quickstart cũ; **không coi điều kiện trong tutorial cũ là tiêu chuẩn cho mọi bản mới**.
7. Chọn namespace `messaging` cho RabbitMQ instance; Operator mặc định ở `rabbitmq-system`.
8. Có kế hoạch TLS/secrets và route network. Không mở management/metrics ra Internet.

Một phiên bản RabbitMQ Cluster Operator mới có thể yêu cầu **cert-manager**. Chẳng hạn tài liệu cài đặt chính thức hiện liệt kê cert-manager là prerequisite từ **Cluster Operator 2.20+** và yêu cầu Kubernetes tương thích theo nhánh. **Kiểm tra release notes cụ thể** trước khi chọn bản Operator, không chỉ copy `latest` vào production. <https://www.rabbitmq.com/kubernetes/operator/install-operator>

### 3.2. Kiểm tra context/StorageClass trước khi triển khai

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get storageclass
kubectl auth can-i create customresourcedefinitions
kubectl auth can-i create rabbitmqclusters.rabbitmq.com \
  --namespace messaging
```

Nếu `kubectl auth can-i ...` trả `no`, nhờ platform admin cấp RBAC đúng vai trò; đừng dùng tài khoản cluster-admin cho CI thường ngày. Chọn StorageClass hỗ trợ PVC sau pod recreation. Nếu không có default StorageClass, bắt buộc khai báo `spec.persistence.storageClassName` trong `RabbitmqCluster`.

### 3.3. Lab và production khác nhau

| Thuộc tính | Lab tối thiểu | Production cần quan tâm |
| --- | --- | --- |
| Operator version | Có thể dùng release mới để thử | **Pin version**, review changelog/CRD compatibility |
| RabbitMQ image | Có thể dùng default theo operator | **Pin supported image tag/digest** và upgrade có kế hoạch |
| Replicas | 1 nếu chỉ học CRD; 3 để test quorum | 3 hoặc 5, phân bố failure domains |
| Storage | Default local-path/PVC lab | Volume bền, đủ IOPS, backup và reclaim policy hiểu rõ |
| TLS | Có thể thử chưa TLS trong mạng lab cô lập | AMQPS/mTLS/network segmentation |
| Credentials | Generated Secret chỉ để bootstrap | App-specific users/vhosts, rotation, secret store |
| Exposure | ClusterIP hoặc port-forward loopback | Internal networking, không mở public management |
| Monitoring | `kubectl`/Management | Prometheus/Grafana/alerts/runbooks |

## 4. Cài RabbitMQ Cluster Operator

Lệnh chính thức dùng manifest từ bản phát hành:

```bash
# Chạy trong cluster lab có quyền cài CRD/RBAC.
kubectl apply -f \
  'https://github.com/rabbitmq/cluster-operator/releases/latest/download/cluster-operator.yml'

# Xác minh CRD và Operator Deployment.
kubectl get crd rabbitmqclusters.rabbitmq.com
kubectl -n rabbitmq-system get deployments,pods
kubectl -n rabbitmq-system rollout status \
  deployment/rabbitmq-cluster-operator
```

**Production:** thay `latest` bằng URL manifest của **release đã phê duyệt** hoặc artifact nội bộ có checksum; dùng GitOps/IaC quản lý thay đổi. `latest` có thể thay đổi giữa hai lần triển khai và làm Operator upgrade hoặc rolling restart không dự tính.

Sau bước này, Kubernetes hiểu resource:

```bash
kubectl api-resources | grep rabbitmq
kubectl explain rabbitmqcluster.spec
```

Nếu CRD thiếu, `kubectl apply -f rabbitmqcluster.yaml` sẽ báo “no matches for kind RabbitmqCluster”. Chỉ cài Operator tạo CRD/RBAC; **chưa có RabbitMQ broker instance** cho đến khi bạn tạo `RabbitmqCluster`.

### Operator reconciliation hoạt động ra sao?

```mermaid
sequenceDiagram
    autonumber
    participant Git as GitOps / kubectl
    participant API as K8s API
    participant OP as Cluster Operator
    participant SS as StatefulSet controller
    participant RMQ as RabbitMQ Pods
    Git->>API: Apply RabbitmqCluster spec
    API-->>OP: Watch event / reconcile request
    OP->>API: Create Services, Secrets, StatefulSet, PVC template
    API-->>SS: Desired replicas, image, volumes
    SS->>RMQ: Start stable named Pods
    RMQ-->>OP: Status / readiness / node health
    OP->>API: Update RabbitmqCluster status
    Note over OP: Khi spec đổi / drift xảy ra,<br/>operator tiếp tục reconcile
```

**Không nên** sửa StatefulSet generated bằng `kubectl edit statefulset` để lưu cấu hình lâu dài: Operator có thể reconcile ghi đè thay đổi. Cấu hình mong muốn cần nằm trong `RabbitmqCluster.spec` hoặc cơ chế `spec.override` được chính Operator hỗ trợ (dùng rất thận trọng).

## 5. Khai báo RabbitmqCluster ba node, PVC và tài nguyên

Ví dụ sau có thể lưu thành `rabbitmqcluster.yaml` trong **repo lab của người học**. Bài hướng dẫn này **không thực thi** các lệnh lên cluster nào.

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
  labels:
    team: platform
    environment: lab
spec:
  replicas: 3
  service:
    type: ClusterIP
  persistence:
    # Để trống storageClassName sẽ dùng StorageClass mặc định.
    # Nếu cluster không có default, phải khai báo storageClassName.
    storage: 20Gi
  resources:
    requests:
      cpu: "1"
      memory: 2Gi
    limits:
      cpu: "2"
      memory: 2Gi
  rabbitmq:
    additionalConfig: |
      # Cấu hình được append sau operator defaults.
      consumer_timeout = 1800000
```

**Giải thích field chính:**

| Field | Vai trò | Lưu ý |
| --- | --- | --- |
| `apiVersion: rabbitmq.com/v1beta1` | API của CRD | Dùng đúng API được Operator cài |
| `kind: RabbitmqCluster` | Khai báo cluster broker | Không phải `Deployment` |
| `metadata.namespace` | Nơi tạo Pods, Services, Secrets, PVCs | Namespace phải tồn tại |
| `spec.replicas: 3` | Ba RabbitMQ nodes | Không có nghĩa quorum queue nào cũng có ba members |
| `spec.service.type: ClusterIP` | Endpoint nội bộ cho clients | Không expose public bởi mặc định |
| `spec.persistence.storage` | Kích thước PVC **mỗi node** | Không phải tổng dung lượng cả cluster |
| `spec.resources.requests` | Scheduler bảo đảm chỗ tối thiểu | Memory headroom cho Erlang/RabbitMQ |
| `spec.resources.limits` | Resource limit container | Memory limit quá sát có thể gây OOM |
| `spec.rabbitmq.additionalConfig` | Cấu hình RabbitMQ append | Tránh override thiết lập operator-generated |

Lệnh áp dụng:

```bash
kubectl create namespace messaging
kubectl apply -f rabbitmqcluster.yaml

kubectl -n messaging get rabbitmqcluster
kubectl -n messaging get statefulsets,pods,services,pvc
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
```

Nếu namespace đã tồn tại, `kubectl create namespace` có thể báo AlreadyExists; đó không phải lỗi của RabbitMQ. Với GitOps, quản lý Namespace declaratively. Các Pod thường mang tên `orders-rmq-server-0` đến `orders-rmq-server-2`; Service client mặc định là `orders-rmq` và headless service `orders-rmq-nodes`.

### Vì sao cần số replica lẻ?

Với Raft quorum queues:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Số queue members | Majority | Số member hỏng mà vẫn giữ majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

Với ba replicas phân bố trên ba nodes/AZ, một member hỏng thì queue quorum 3-member có thể vẫn commit nhờ 2/3. Nhưng **cluster có 3 nodes không bảo đảm mọi quorum queue được tạo với 3 replicas**. Cần kiểm tra membership riêng từng queue và placement. Với RabbitMQ 4.3+, Khepri metadata cũng có majority theo cluster members; **metadata quorum và queue quorum không phải luôn cùng member set**.

## 6. Kiểm tra cụm hoạt động thật, không chỉ Pods Running

```bash
# Resource trạng thái Kubernetes.
kubectl -n messaging get pods -o wide
kubectl -n messaging get sts,svc,pvc
kubectl -n messaging describe rabbitmqcluster orders-rmq

# Logs RabbitMQ node 0 và operator.
kubectl -n messaging logs orders-rmq-server-0 --tail=100
kubectl -n rabbitmq-system logs \
  deployment/rabbitmq-cluster-operator --tail=100

# Chạy RabbitMQ diagnostics bên trong node pod.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics status

# Tài nguyên đã được gắn storage?
kubectl -n messaging get pvc -o wide
```

**Vì sao các bước khác nhau?**

- `Pod READY 1/1` phản ánh các probes Kubernetes theo cấu hình, **chưa chứng minh** producer sẽ có confirms và consumer hoàn tất nghiệp vụ.
- `rabbitmq-diagnostics cluster_status` giúp kiểm tra node membership và running nodes từ một góc nhìn. Trong sự cố partition, đọc **từ nhiều node** nếu cần.
- `pvc Bound` xác nhận gắn volume, **không chứng minh** disk đủ IOPS hoặc có backup.
- `rabbitmq-diagnostics status` và logs giúp tìm Erlang node-name, config, alarms, boot failures.
- `RabbitmqCluster status` thể hiện mong muốn/điều kiện hiện tại, nhưng operator healthy cũng không thay thế kiểm tra queue leader/member/quorum.

### Các Services có ý nghĩa khác nhau

```text
orders-rmq.messaging.svc.cluster.local
  -> Client Service (ClusterIP), cho AMQP/Management/Metrics

orders-rmq-nodes.messaging.svc.cluster.local
  -> Headless Service hỗ trợ node identities/peer discovery

orders-rmq-server-0.orders-rmq-nodes.messaging.svc.cluster.local
  -> DNS cho một RabbitMQ pod cụ thể
```

Ứng dụng bình thường nên kết nối **client Service**, không hardcode IP của `orders-rmq-server-0`. Khi debugging leader/member hoặc network, đôi khi cần truy cập trực tiếp Pod DNS. Một Service Kubernetes cung cấp **routing TCP**, không phải broker-aware failover hoặc một cam kết queue quorum đạt majority.

### Quan sát quorumStatus trước maintenance

Phiên bản Cluster Operator hiện hành cung cấp `status.quorumStatus` để hỗ trợ đánh giá quorum health, đặc biệt trước rolling restart/upgrade:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq \
  -o jsonpath='{.status.quorumStatus}'
```

Với các bản Operator có tính năng này, tài liệu chính thức mô tả các trạng thái thường gặp:

| Giá trị `quorumStatus` | Diễn giải vận hành |
| --- | --- |
| `ok` | Không thấy node quorum-critical trong lần kiểm tra gần nhất; vẫn cần kiểm tra application/queue SLO |
| `ok (1 unavailable)` | Một node không thể truy cập khi thu thập; phải điều tra trước maintenance dù chưa phát hiện critical node |
| `quorum-critical: orders-rmq-server-0` | Node được nêu không nên bị dừng vì có thể làm mất quorum của queue/stream |
| `unavailable` | Chưa kiểm tra được các nodes hoặc cluster chưa sẵn sàng; không coi là đủ điều kiện maintenance |

Trường này được cập nhật theo **vòng reconciliation**, không phải cảm biến thời gian thực ở mỗi millisecond; thay đổi queue membership trực tiếp qua CLI/API có thể làm thông tin chưa kịp phản ánh. Giá trị/định dạng còn phụ thuộc Operator version. Đọc tài liệu “Quorum Status Monitoring” tương ứng trước khi xây automation. **Không giả định field trống hoặc `ok (N unavailable)` là hoàn toàn Healthy**. Với queue quan trọng, kiểm tra thêm:

```bash
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status -p / orders.billing.q
```

Lệnh thứ hai chỉ áp dụng sau khi queue `orders.billing.q` đã tồn tại, đúng vhost và quyền CLI.

## 7. Kết nối RabbitMQ từ ứng dụng Kubernetes

### 7.1. Service DNS, AMQP và credentials

Với RabbitmqCluster `orders-rmq` nằm trong namespace `messaging`, client chạy trong cùng Kubernetes cluster có thể dùng:

```text
Host: orders-rmq.messaging.svc.cluster.local
AMQP port: 5672 khi chưa bật TLS
AMQPS port: 5671 khi TLS đã được bật
Management UI/API: 15672 (nếu HTTP listener còn bật)
Metrics: 15692 (nếu plugin/config tương ứng đang bật)
```

Operator tạo `Secret` quản trị mặc định có tên dạng `<INSTANCE>-default-user`. Ví dụ `orders-rmq-default-user` chứa keys `username` và `password`, có thể tìm reference từ trạng thái CR:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq \
  -o jsonpath='{.status.defaultUser.secretReference.name}'

kubectl -n messaging get secret orders-rmq-default-user
```

**Không in password ra terminal chung, logs CI, ticket hoặc screenshot.** Dữ liệu trong Kubernetes Secret thường chỉ được **base64 encode**, không phải tự động mã hóa đầu cuối. Cluster production phải có encryption at rest, RBAC, secret store và quy trình rotation.

### 7.2. Truy cập Management UI trong lab

```bash
# Tạo tunnel chỉ trên loopback máy chạy kubectl.
kubectl -n messaging port-forward \
  service/orders-rmq 15672:15672 \
  --address 127.0.0.1
```

Sau đó mở `http://127.0.0.1:15672` và đăng nhập bằng bootstrap admin credential đã lấy an toàn. Port-forward chỉ dành cho **lab/debug có quyền**, không phải thiết kế public access. Nếu bạn bật TLS và tắt non-TLS management listener, phải chọn đúng HTTPS port theo Service/config thực tế; không dùng đường HTTP khi nó không còn tồn tại.

### 7.3. Tài khoản ứng dụng khác tài khoản quản trị

Không nên lấy `orders-rmq-default-user` làm tài khoản cho Order Service hoặc Billing Service vì quyền quá rộng. Mô hình production:

- `orders_pub`: quyền **write** trên exchange orders được phép, không quyền toàn vhost.
- `billing_consumer`: quyền **read** trên queue billing và giới hạn configure nếu ứng dụng thực sự khai báo topology.
- Vhost như `/orders` để tách môi trường/domain.
- Credentials được lưu trong Kubernetes Secret/external secret manager, mount/inject theo ServiceAccount cần thiết.
- Queue/exchange/binding do **Topology Operator hoặc IaC** quản lý tập trung, ứng dụng runtime có thể không cần quyền `configure`.
- RabbitMQ permissions là **configure/write/read regex** trên các resources; cần test đúng permission pattern và AMQP operations thực tế.

Ví dụ cấu hình Spring Boot chạy trong cluster (chỉ app lab chưa TLS, app user phải được tạo và cấp permission trước):

```yaml
spring:
  rabbitmq:
    host: orders-rmq.messaging.svc.cluster.local
    port: 5672
    username: ${RABBITMQ_APP_USERNAME}
    password: ${RABBITMQ_APP_PASSWORD}
    virtual-host: /orders
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

Nếu chuyển sang TLS, cấu hình SSL của Spring Boot theo phiên bản hiện hành, CA truststore và **hostname verification**; thường dùng host `orders-rmq.messaging.svc.cluster.local` và port `5671`. Không chỉ đổi port rồi tắt certificate validation. Java Client cũng có recovery/reconnect nhưng **reconnect không tự đảm bảo replay in-flight messages exactly-once**; producer cần outbox/confirm correlation, consumer cần idempotency.

### 7.4. Ví dụ Kubernetes Deployment trỏ tới app Secret

Sau khi đội platform cấp một Kubernetes Secret `orders-rmq-app-credentials` chứa keys `username` và `password` cho **account ứng dụng**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-worker
  namespace: messaging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-worker
  template:
    metadata:
      labels:
        app: billing-worker
    spec:
      containers:
        - name: billing
          image: registry.example.internal/billing-worker:1.0.0
          env:
            - name: SPRING_RABBITMQ_HOST
              value: orders-rmq.messaging.svc.cluster.local
            - name: SPRING_RABBITMQ_PORT
              value: "5672"
            - name: SPRING_RABBITMQ_VIRTUAL_HOST
              value: /orders
            - name: SPRING_RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-rmq-app-credentials
                  key: username
            - name: SPRING_RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-rmq-app-credentials
                  key: password
```

`registry.example.internal/billing-worker:1.0.0` là **placeholder image**, không phải image phát hành thật. Secret và image phải tồn tại trước khi apply, đồng thời phải có business handler, retries/ACK và liveness/readiness của ứng dụng. Với namespace khác, Secret thường cần hiện diện trong **namespace của Pod**; không thể tham chiếu trực tiếp Secret của namespace `messaging` từ Pod namespace khác chỉ bằng `secretKeyRef`.

## 8. Bảo vệ TLS, cookie và lưu lượng inter-node

### 8.1. Bật TLS client-server

Để client kết nối RabbitMQ bằng TLS, cần Secret `tls-secret` trong **cùng namespace** chứa `tls.crt` và `tls.key`; chứng chỉ phải có Subject Alternative Names phù hợp DNS mà client sử dụng.

```bash
# Chỉ ví dụ trong lab, dùng cert PEM đã phát hành hợp lệ.
kubectl -n messaging create secret tls orders-rmq-tls \
  --cert=server.pem --key=server-key.pem
```

Đoạn CR bên dưới **thêm vào `spec`** của RabbitmqCluster đang có, không phải một CR mới khác:

```yaml
spec:
  tls:
    secretName: orders-rmq-tls
    disableNonTLSListeners: true
```

**Quan trọng:** chỉ bật `spec.tls.secretName` thường **không tự tắt** các non-TLS listeners. `disableNonTLSListeners: true` mới yêu cầu không chấp nhận client non-TLS. Sau khi bật, ứng dụng phải dùng AMQPS/TLS và trust CA đúng cách; cần chuyển đổi client trước để tránh gây outage. Việc các cổng Management/API dùng HTTPS hay không phải được kiểm tra trên đúng Operator/RabbitMQ version. <https://www.rabbitmq.com/kubernetes/operator/using-operator>

### 8.2. TLS SAN phải khớp DNS trong Kubernetes

Trong ví dụ `orders-rmq`, namespace `messaging`, cluster domain `cluster.local`, các SAN thường cần gồm:

```text
orders-rmq.messaging.svc.cluster.local
*.orders-rmq-nodes.messaging.svc.cluster.local

Nếu không dùng wildcard:
orders-rmq-server-0.orders-rmq-nodes.messaging.svc.cluster.local
orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local
orders-rmq-server-2.orders-rmq-nodes.messaging.svc.cluster.local
```

Nếu expose NodePort/LoadBalancer, SAN phải bao gồm **hostname/IP thực sự** mà client dùng để xác minh certificate. Không dùng `trustAll` hoặc `verify_none` trong production để vượt lỗi hostname.

### 8.3. mTLS cho client và inter-node

Nếu muốn RabbitMQ **xác minh certificate client**:

- Tạo Secret CA có key `ca.crt`.
- Đặt `spec.tls.caSecretName` tham chiếu CA đó.
- Cấu hình yêu cầu peer certificate với `ssl_options.fail_if_no_peer_cert = true` trong `additionalConfig` cùng chính sách verify phù hợp.
- Xác minh user authentication/authorization, vì mTLS encryption/xác thực chứng chỉ không tự thay thế tất cả RabbitMQ ACL.

Với phiên bản Operator hỗ trợ **automated inter-node mTLS**, có thể dùng `spec.tls.interNode.enabled: true` và `issuerRef` trỏ tới cert-manager Issuer/ClusterIssuer phù hợp. Tính năng này còn yêu cầu **cert-manager CSI driver** và **CA-capable issuer**; SelfSigned/ACME Issuer theo hướng dẫn hiện hành không cung cấp CA chain dùng cho inter-node verification. **Không bật chỉ một field trên production** trước khi cài dependencies và thử pod join/scale ở lab.

### 8.4. Mạng nội bộ cluster khác cổng AMQP

RabbitMQ peer discovery và Erlang distribution cần lưu lượng **pod ↔ pod**. Phổ biến gồm Erlang Port Mapper Daemon (EPMD, `4369`), Erlang distribution port (`25672` theo cấu hình thông thường), và các kết nối cluster khác do server/node plugin sử dụng. Kubernetes NetworkPolicy quá chặt có thể khiến AMQP client `5672` hoạt động ở từng Pod, nhưng RabbitMQ cluster **không join được hoặc phân vùng mạng**.

Vì vậy, NetworkPolicy production nên phân loại:

1. **Intra-cluster traffic**: giữa các Pod RabbitMQ, các ports chính xác theo `rabbitmq-diagnostics listeners`/operator config.
2. **Application ingress**: chỉ namespace/Pod được ủy quyền truy cập AMQP(S) `5671/5672`.
3. **Management/metrics**: chỉ admin/monitoring namespace được phép.
4. **Egress cần thiết**: DNS, Kubernetes API/peer discovery, certificate/secret systems nếu Operator/Pod dùng.

Không copy một policy “deny all” chưa được thử. Kiểm tra bằng pod-to-pod connectivity và `cluster_status` sau khi áp.

## 9. Messaging Topology Operator: tạo exchange, queue, binding bằng CRs

Cluster Operator làm **broker có thể phục vụ**; các ứng dụng vẫn cần topology. Nếu dùng Messaging Topology Operator, cài nó theo hướng dẫn riêng và đảm bảo CRDs `exchanges.rabbitmq.com`, `queues.rabbitmq.com`, `bindings.rabbitmq.com` đã có:

```bash
kubectl get crd exchanges.rabbitmq.com
kubectl get crd queues.rabbitmq.com
kubectl get crd bindings.rabbitmq.com
```

**Nếu chưa cài**, các lệnh kiểm tra CRD sẽ thất bại và áp `Exchange/Queue/Binding` cũng sẽ thất bại — đừng nhầm đó là lỗi của Cluster Operator. Lấy manifest cài Topology Operator được **pin version** theo tài liệu chính thức, không tùy tiện tự sáng tạo CRDs.

### 9.1. Ba CRs cho luồng đơn giản

Các tài nguyên Topology Operator cùng namespace `messaging` với `RabbitmqCluster`, tham chiếu tên `orders-rmq`. Ví dụ ở default vhost `/` để dễ lab:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Exchange
metadata:
  name: orders-events
  namespace: messaging
spec:
  name: orders.events
  type: topic
  durable: true
  rabbitmqClusterReference:
    name: orders-rmq
---
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-billing
  namespace: messaging
spec:
  name: orders.billing.q
  durable: true
  autoDelete: false
  rabbitmqClusterReference:
    name: orders-rmq
---
apiVersion: rabbitmq.com/v1beta1
kind: Binding
metadata:
  name: orders-created-to-billing
  namespace: messaging
spec:
  source: orders.events
  destination: orders.billing.q
  destinationType: queue
  routingKey: orders.created
  rabbitmqClusterReference:
    name: orders-rmq
```

**Cảnh báo về queue type:** ví dụ `Queue` trên không khai báo `quorum`; nó dùng default queue type của RabbitMQ vhost/cluster, **không được suy rằng đã có quorum queue**. Trong production, phải chọn queue type `quorum` một cách tường minh theo API/version và kiểm tra queue type thực, hoặc tạo bằng Spring AMQP `QueueBuilder.durable(...).quorum()`/operator supported arguments theo contract phù hợp. Type và một số queue arguments là **immutable** sau khi tạo; không đổi classic→quorum chỉ bằng redeclare lại cùng tên.

### 9.2. Đối chiếu topology thật

```bash
kubectl -n messaging get exchanges,queues,bindings
kubectl -n messaging describe exchange orders-events
kubectl -n messaging describe queue orders-billing
kubectl -n messaging describe binding orders-created-to-billing

kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl list_queues -p / name type messages consumers
```

`RabbitmqCluster` CRD và các topology CRDs đều ở group `rabbitmq.com/v1beta1` nhưng **không được quản lý cùng một controller**. Nếu Topology Operator gặp lỗi truy cập Management API, RabbitMQ Pods vẫn có thể đang Running. Kiểm tra status conditions/events và logs của **Topology Operator**, không chỉ `rabbitmq-cluster-operator`.

### 9.3. Tách vhost/users/permissions, tránh default admin

Production nên tạo `Vhost`, `User`, `Permission` CRs với least privilege. Lưu credentials bên ngoài manifest Git plaintext. Với Topology Operator hiện hành, Secret được CR tham chiếu có thể phải có label `rabbitmq.com/topology-operator: "true"` (từ các phiên bản mới); ngoài ra, cross-namespace topology cần annotations/allowlist đúng. **Đọc tài liệu Topology Operator đúng version** trước khi cấu hình.

Khi ứng dụng Spring Boot tự declare queue/exchange qua `RabbitAdmin`, hãy chọn **một ownership model**: hoặc topology do platform/GitOps quản lý, hoặc application chịu trách nhiệm khai báo có kiểm soát. Hai nguồn khai báo khác queue type/arguments có thể dẫn đến `PRECONDITION_FAILED` trên channel, nhất là khi thay classic/quorum queue hoặc durable/autoDelete flags.

## 10. High Availability: Anti-affinity, Availability Zones và PodDisruptionBudget

### 10.1. Ba pods cùng node không phải ba failure domains

Kubernetes scheduler có thể đặt nhiều Pods cùng một worker node nếu không có ràng buộc. Khi node đó hỏng, nhiều RabbitMQ replicas có thể mất cùng lúc, làm queue mất majority dù cấu hình `replicas: 3`.

```mermaid
flowchart LR
    subgraph BAD["Không nên: cả ba pods cùng host"]
      HOST["worker-1"] --> A["rabbit-0"]
      HOST --> B["rabbit-1"]
      HOST --> C["rabbit-2"]
    end
    subgraph GOOD["Nên: ba failure domains độc lập"]
      Z1["zone-a / worker-1"] --> P0["rabbit-0"]
      Z2["zone-b / worker-2"] --> P1["rabbit-1"]
      Z3["zone-c / worker-3"] --> P2["rabbit-2"]
    end
```

**Placement là một quyết định về khả dụng.** Nếu mất AZ có hai RabbitMQ Pods, một queue 3-member đặt trên ba Pods có thể mất 2/3 và không còn majority. Để chịu được mất một AZ bất kỳ, cần đảm bảo các members được phân bố và không có AZ nào chứa quá nhiều members của cùng queue.

### 10.2. Ví dụ anti-affinity trong RabbitmqCluster spec

Đoạn này **bổ sung trong `spec`** của CR `orders-rmq`:

```yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app.kubernetes.io/name: orders-rmq
          topologyKey: kubernetes.io/hostname
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          podAffinityTerm:
            labelSelector:
              matchLabels:
                app.kubernetes.io/name: orders-rmq
            topologyKey: topology.kubernetes.io/zone
```

`requiredDuringScheduling...` với `kubernetes.io/hostname` đòi ba Pods không cùng node; nếu cluster chỉ có hai schedulable worker nodes, Pod thứ ba sẽ **Pending** thay vì vi phạm ràng buộc. `preferred...` với zone là **ưu tiên**, không bảo đảm có ba AZ khác nhau. Nếu RPO/RTO yêu cầu chịu lỗi mất AZ, cần ràng buộc/kiểm chứng topology chặt hơn với `topologySpreadConstraints` hoặc node scheduling policy được Operator hỗ trợ, và quan sát actual pod placement sau deployment.

Không copy nguyên anti-affinity vào cluster một-node để test rồi báo Operator lỗi. Khi Pod Pending, xem `kubectl describe pod` để biết scheduler không đủ nodes/taints/resources/PV zone.

### 10.3. PodDisruptionBudget bảo vệ những gì?

Kubernetes **PodDisruptionBudget (PDB)** giới hạn số Pod bị ngừng cùng lúc trong **voluntary disruptions** như `kubectl drain`. Ví dụ cho `orders-rmq`:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-rmq-pdb
  namespace: messaging
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-rmq
```

```bash
kubectl apply -f rabbitmq-pdb.yaml
kubectl -n messaging get pdb orders-rmq-pdb
kubectl -n messaging describe pdb orders-rmq-pdb
```

**Không hiểu sai giới hạn PDB:**

- PDB **không cứu** Pod khỏi host crash, disk failure, network partition hoặc `kubectl delete pod --force` ngoài eviction API.
- PDB không thay thế **quorum queue replication**; ba Pods Running không có nghĩa queue đó có ba members.
- PDB có thể làm `kubectl drain` **chờ**, đúng chức năng bảo vệ voluntary maintenance.
- PDB bảo vệ theo **Pod readiness**, không biết mọi queue leader/metadata quorum đang khỏe. Xem `quorumStatus` và quorum queues trước khi maintenance.
- Nếu Cluster Operator/StatefulSet đang rolling restart, mọi thao tác dừng Pod khác phải được phối hợp; không song song drain hai worker nodes.

### 10.4. Quorum queue membership và node count

Một RabbitMQ cluster ba node nên kết hợp quorum queue ba members cho dữ liệu quan trọng, nhưng cần khai báo **queue type** và xác minh queue members đúng cách. Ví dụ Spring AMQP:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue billingQuorumQueue() {
    return QueueBuilder.durable("orders.billing.q")
            .quorum()
            .build();
}
```

**Chỉ tạo trên vhost phù hợp và khi queue chưa tồn tại**. Nếu queue cùng tên đã tồn tại loại classic, redeclare `quorum` sẽ bị lỗi precondition; cần migration runbook riêng. Các trường hợp replica placement, `x-quorum-initial-group-size`, auto-grow/membership management phụ thuộc phiên bản RabbitMQ, không suy tự động từ `RabbitmqCluster.spec.replicas`.

## 11. Storage, resource limits và khả năng khôi phục dữ liệu

### 11.1. Mỗi Pod có PersistentVolumeClaim riêng

`RabbitmqCluster.spec.persistence.storage: 20Gi` yêu cầu PVC cho mỗi RabbitMQ node, chứ không phải một volume được ba Pods dùng chung. StatefulSet tạo claim với identity phù hợp và remount khi Pod tương ứng quay lại.

```text
RabbitMQ server-0 → PVC-0 → PV-0
RabbitMQ server-1 → PVC-1 → PV-1
RabbitMQ server-2 → PVC-2 → PV-2
```

**PVC Bound không đồng nghĩa dữ liệu an toàn:** disk có thể hỏng, volume có thể bị xóa theo reclaim policy, snapshot crash-consistency có thể không đủ cho toàn bộ cluster, hoặc PVC ở một AZ không mount được ở AZ khác.

### 11.2. Kế hoạch lưu trữ phải bao gồm

- Dung lượng cho message bodies, Raft logs/segments, metadata, disk indices và overhead.
- Peak backlog: traffic mới vào nhanh hơn consumer ACK, và **nhiều copies ở quorum members**.
- IOPS, latency p95/p99 của volume và hành vi throttling (ví dụ cloud block storage).
- StorageClass volume binding mode, zone topology, reclaim policy và khả năng resize.
- Retention/TTL/DLX; đừng để poison queue tăng vô hạn chỉ vì đã có PVC.
- Disk free alarm threshold và headroom, vì RabbitMQ có thể block publishers khi disk thấp.
- Restore test: snapshot/backup phải có **quy trình khôi phục có kiểm chứng** trong một môi trường riêng.

### 11.3. Không nhầm replica với backup

Quorum queue replication giúp chịu lỗi một số members nhưng **không phải backup**. Một thao tác xóa queue, xóa vhost, publisher gửi dữ liệu sai, TTL quá thấp hoặc policy lỗi có thể ảnh hưởng mọi replicas. Kế hoạch bảo vệ dữ liệu nên tách:

1. **RabbitMQ definitions**: exchanges, queues, bindings, vhosts, users/policies được quản lý bằng GitOps/Topology Operator và có lịch sử thay đổi.
2. **Message recovery**: với dữ liệu nghiệp vụ quan trọng, nên có **outbox/event store/source replay** độc lập; RabbitMQ không phải “bản sao vĩnh viễn duy nhất”.
3. **Infrastructure state**: VolumeSnapshot/backup theo phương án được RabbitMQ và storage backend hỗ trợ, có thể cần phối hợp trạng thái cụm.
4. **Test phục hồi**: mô phỏng mất Pod/PVC trong lab và xác minh data consistency/quorum, không coi screenshot backup job Success là đủ.
5. **RPO/RTO**: được đo cho cả broker availability và business event processing.

**Đặc biệt:** không sao chép/cấy ghép thư mục Mnesia/Raft data từ một PVC tùy ý sang cluster khác như cách “khôi phục” mặc định. Node IDs, Erlang cookie, cluster membership và version compatibility đều quan trọng; làm sai có thể dẫn tới mất dữ liệu hoặc cluster không start.

### 11.4. CPU/RAM: vì sao không đặt sát container limit?

RabbitMQ chạy trên Erlang VM, có memory accounting, garbage collection và buffering; tổng resident memory có thể vượt một số ước lượng nội bộ trong những đợt cao điểm. Cluster Operator có logic tạo **memory headroom** theo Operator version. Nếu đặt memory limit quá thấp, Pod có thể bị `OOMKilled` trước khi broker kịp giải quyết áp lực qua flow control.

Nên đo:

| Metric | Hậu quả khi vượt khả năng | Can thiệp |
| --- | --- | --- |
| Container RSS / memory limit | OOM kill / restart loop | Tăng RAM có cơ sở, sửa backlog, cấu hình watermark |
| CPU saturation / throttling | Confirm/ACK latency tăng, scheduler chậm | Tối ưu resource requests/limits, workload và topology |
| Disk free / disk alarm | Publisher bị blocked | Tăng dung lượng, drain backlog hợp lệ, rà soát TTL/DLQ |
| Volume IOPS latency | Raft commit/confirm chậm | Nâng storage class, giảm write pressure |
| Network RTT/loss | Leader election/reconnect tăng | Kiểm tra CNI/AZ, điều chỉnh topology mạng |
| Queue Ready/Unacked | Producer vượt consumer capacity | Backpressure, scaling consumer theo downstream headroom |

**Không thay đổi** `vm_memory_high_watermark` hay `disk_free_limit` một cách mù quáng để tắt cảnh báo. Đó là cơ chế bảo vệ broker; cần giải quyết nguồn áp lực và kiểm tra config Operator-generated trước khi override.

## 12. Startup/readiness/liveness, graceful shutdown và maintenance

### 12.1. Pod Running khác ứng dụng thực sự sẵn sàng

Kubernetes probes quyết định khi Pod được đánh dấu Ready hoặc restart:

- **Startup probe:** dành thêm thời gian cho RabbitMQ khởi động/khôi phục cluster, tránh liveness kill trước khi boot xong.
- **Readiness probe:** cho Kubernetes quyết định Pod có thể nhận traffic qua Service không.
- **Liveness probe:** giúp phát hiện process hỏng, nhưng quá nhạy có thể tạo restart storm lúc disk chậm/quorum recovery.

Các checks do Cluster Operator tạo và cách dùng có thể thay đổi theo release. Ví dụ Operator 2.22+ mặc định dùng startup probe dựa trên Management API `/api/health/checks/reached-target-cluster-size`, yêu cầu RabbitMQ version có endpoint tương ứng. Với RabbitMQ cũ hơn có annotation legacy startup probe theo tài liệu, **không copy annotation đó vào mọi cluster**. <https://www.rabbitmq.com/kubernetes/operator/using-operator>

**Không tùy tiện đặt readiness = ping TCP 5672** rồi kết luận quorum healthy. Pod có thể nhận kết nối TCP nhưng queue cụ thể thiếu leader hoặc majority.

### 12.2. Graceful termination và quorum-critical node

Cluster Operator cấu hình lifecycle/preStop cho RabbitMQ Pods; có thể kiểm tra khả năng dừng node an toàn đối với quorum queues qua:

```bash
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Nếu node đang là **quorum critical** đối với queue nào đó, việc dừng có thể làm queue mất availability. Điều này đặc biệt quan trọng khi `kubectl drain`, nâng cấp K8s nodes, rolling upgrade RabbitMQ hoặc cần di chuyển storage.

`spec.terminationGracePeriodSeconds` được Operator hỗ trợ nhưng **không giảm tùy ý xuống vài giây** cho cluster production: graceful stop có thể cần chờ quorum conditions, state flush và member catch-up. Tuy vậy giá trị quá dài cũng làm rollout mắc kẹt khi quorum đã mất; cần runbook riêng theo bản Operator.

### 12.3. Một quy trình drain node lab có kiểm soát

1. Kiểm tra `status.quorumStatus` và `rabbitmq-queues quorum_status` với queues trọng yếu.
2. Kiểm tra PDB đã có `disruptionsAllowed` phù hợp, và không có rolling restart khác đang diễn ra.
3. Đảm bảo hai RabbitMQ Pods còn lại chạy trên hosts/AZ khác và đủ queue members để giữ majority.
4. Chỉ trong **lab**, thực hiện `kubectl drain <worker-node> --ignore-daemonsets` bằng quyền phù hợp; theo dõi PDB/eviction.
5. Xác minh publisher confirms tiếp tục/khôi phục sau leader election, consumer redelivery/idempotency.
6. `kubectl uncordon <worker-node>` rồi kiểm tra Pod placement và Raft catch-up.

Không thực hiện drain trên production chỉ để thử; cần maintenance window và rollback plan. PDB có thể chặn drain để bảo vệ quorum — **đừng bỏ PDB rồi force-delete Pod** nếu chưa đánh giá dữ liệu.

## 13. Observability trong Kubernetes: broker và operator đều cần theo dõi

RabbitMQ Cluster Operator thường bật mặc định `rabbitmq_prometheus`, `rabbitmq_management` và `rabbitmq_peer_discovery_k8s`. Nhưng **plugin enabled** không đồng nghĩa Prometheus đã được cấu hình scrape.

### 13.1. Các luồng metrics riêng

```mermaid
flowchart LR
    N0["RabbitMQ Pod 0<br/>:15692/metrics"] --> PROM["Prometheus"]
    N1["RabbitMQ Pod 1<br/>:15692/metrics"] --> PROM
    N2["RabbitMQ Pod 2<br/>:15692/metrics"] --> PROM
    OP["Cluster Operator<br/>metrics"] --> PROM
    APP["Spring Boot Actuator<br/>:8080/actuator/prometheus"] --> PROM
    PROM --> G["Grafana"]
    PROM --> A["Alertmanager / on-call"]
```

Prometheus nên scrape **mỗi RabbitMQ Pod/node**, không chỉ một Service bị load-balance đến bất kỳ node nào. Quan sát Operator metrics/logs để biết lỗi reconciliation; quan sát broker metrics để biết tình trạng RabbitMQ thật.

### 13.2. Prometheus Operator (nếu đã được cài)

Nếu Kubernetes cluster có Prometheus Operator, nó tạo các CRDs như `ServiceMonitor`/`PodMonitor`. Kiểm tra trước khi apply:

```bash
kubectl get crd servicemonitors.monitoring.coreos.com
kubectl get crd podmonitors.monitoring.coreos.com
```

RabbitMQ có manifest ServiceMonitor chính thức:

```bash
# Chỉ chạy trong lab/cluster có Prometheus Operator và
# theo release pin/version được quản trị phê duyệt.
kubectl apply -f \
  https://raw.githubusercontent.com/rabbitmq/cluster-operator/main/observability/prometheus/monitors/rabbitmq-servicemonitor.yml
```

**Production:** pin manifest vào commit/tag, đọc namespace/selector/RBAC trước khi apply. Nếu Prometheus CR có `serviceMonitorSelector` hoặc `serviceMonitorNamespaceSelector`, nhãn/namespace của ServiceMonitor phải phù hợp; nếu không, Prometheus **không tự scrape** dù ServiceMonitor đã được tạo.

### 13.3. Dashboard/alerts tối thiểu

| Dashboard/metric | Câu hỏi vận hành |
| --- | --- |
| `RabbitmqCluster.status.quorumStatus` | Có an toàn để thay đổi/restart node không? |
| Pod ready/restarts/OOMKilled/PVC Pending | K8s scheduling/storage/lifecycle có lỗi? |
| RabbitMQ `messages_ready`, `messages_unacked`, `messages` | Backlog và delivery in-flight ra sao? |
| Publisher confirms/returns/NACK/timeout | Message có được chấp nhận và route đúng không? |
| Consumer ACK/redelivery rate | Handler đang tiến triển hay bị retry loop? |
| Quorum leader/member status và Raft metrics | Queue quan trọng có majority không? |
| Node memory, disk alarms, flow control | Broker có đang block publishers? |
| Operator reconcile errors | Desired state có đang áp dụng đúng không? |
| Spring handler p95/p99/outbox oldest age | Business SLO đang đạt hay bị trễ? |

**Không dùng một gauge đơn như Pods Ready=3/3 để kết luận hệ thống xử lý đúng.** Một publish có thể unroutable, queue classic không replicated, hoặc consumer đã commit DB nhưng mất ACK nên được redeliver. Cần application metrics và đối soát event ID.

## 14. Cập nhật cấu hình, upgrade và scaling

### 14.1. Update RabbitmqCluster CR thay vì sửa StatefulSet

Khi muốn đổi resources/replicas/image/config:

```bash
# Đặt thay đổi vào rabbitmqcluster.yaml (GitOps source).
kubectl apply -f rabbitmqcluster.yaml

# Quan sát reconciliation và rollout.
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging rollout status statefulset/orders-rmq-server
kubectl -n messaging get pods -o wide
```

Một số field có thể không thay đổi an toàn khi cluster đã có dữ liệu. Đừng dựa vào `kubectl apply` Success để kết luận RabbitMQ đã nâng cấp/di chuyển dữ liệu xong; cần quan sát Pods, cluster status, quorum và ứng dụng.

### 14.2. Upgrade Operator và RabbitMQ server là hai việc khác nhau

| Việc | Thao tác chính | Rủi ro và xác minh |
| --- | --- | --- |
| **Upgrade Cluster Operator** | Apply manifest phiên bản Operator mới đã pin | CRDs/controller thay đổi; release có thể yêu cầu rolling restart server Pods |
| **Upgrade RabbitMQ server** | Đổi `spec.image` hoặc quy trình version theo Operator | Kiểm tra upgrade path, feature flags, rolling order, compatibility |
| **Đổi thêm config RabbitMQ** | `spec.rabbitmq.additionalConfig` | Một số config cần restart; tránh conflict operator-generated |
| **Đổi resources** | `spec.resources` | Có thể thay Pod template → rolling rollout; giới hạn mới gây OOM |
| **Đổi storage** | `spec.persistence` và StorageClass/PVC policies | PVC resize support, zone binding, có thể không đổi StorageClass in-place |

Tài liệu RabbitMQ “Upgrading Operators” cho biết upgrade Operator thường là cập nhật manifest, nhưng **một số bản sẽ khiến RabbitmqCluster Pods rolling restart**. Xem release notes trước, chọn maintenance window và quan sát quorum. <https://www.rabbitmq.com/kubernetes/operator/upgrade-operator>

### 14.3. Rolling upgrade cần readiness/quorum gate

Một quy trình hợp lý:

1. Snapshot trạng thái ứng dụng/broker: queues, members, lag, confirmations, running versions.
2. Xác nhận backup/definitions/outbox và rollback plan có thể dùng được.
3. Kiểm tra `status.quorumStatus`, PDB và rằng cluster không bị network partition.
4. Chọn **supported upgrade path** theo RabbitMQ và Operator release notes; không bỏ qua các phiên bản trung gian bắt buộc.
5. Apply thay đổi một lần qua GitOps; không scale/drain node khác song song.
6. Theo dõi StatefulSet rollout, RabbitMQ logs, queue leader election và member catch-up.
7. Kiểm tra publisher confirm latency, mandatory returns, consumer ACK/redelivery và business SLO.
8. Chỉ tiến tới thay đổi tiếp theo khi ứng dụng và queue quorum ổn định.

**Không coi downgrade image là rollback luôn an toàn.** RabbitMQ metadata/log formats, feature flags hoặc internal schema có thể đã thay đổi; rollback phải theo tài liệu và backup/restore plan, không tự gắn một image cũ vào PVC mới nâng cấp.

### 14.4. Scaling RabbitMQ khác scaling consumers

**Scale RabbitMQ nodes** qua `RabbitmqCluster.spec.replicas` liên quan đến metadata cluster, peer discovery, storage và quorum membership. **Scale consumers** qua `Deployment/HPA` ứng dụng chỉ tăng số worker nhận delivery; đó là hai tầng hoàn toàn khác nhau.

Cluster Operator có giới hạn **scale down** theo version; tài liệu hiện hành nhấn mạnh không thể giảm số replicas tùy ý (một số version hỗ trợ scale-to-zero rồi scale lại số cũ). Việc giảm từ 5 xuống 3 broker nodes **không** nên thực hiện bằng cách sửa thẳng `replicas` rồi xóa PVC. Cần runbook cluster membership/queue member shrink, đánh giá mất quorum và tính tương thích của Operator.

Thêm node mới **không chắc** tự tăng số replicas của mỗi quorum queue đã có. Kiểm tra `rabbitmq-queues quorum_status` và tài liệu quản lý membership, rồi mới kết luận khả năng chịu lỗi thực đã tăng.

### 14.5. Khi nào cân nhắc nhiều RabbitMQ clusters thay vì một cluster xuyên vùng?

RabbitMQ cluster cần liên lạc inter-node đáng tin và độ trễ thấp; trải một cluster qua WAN thường tạo nhiều rủi ro Raft leader churn, network partition và confirm p99. Nếu nhiều khu vực mạng độc lập, hãy cân nhắc **Federation** hoặc **Shovel** giữa những RabbitMQ clusters riêng, cùng durable outbox, idempotency và eventual consistency. Federation/Shovel **không** phải quorum replication xuyên vùng.

## 15. Troubleshooting: từ Kubernetes tới RabbitMQ

Khi một RabbitMQ instance trên Kubernetes không sẵn sàng, điều tra theo thứ tự **Kubernetes scheduling/storage → Operator reconciliation → RabbitMQ cluster → queue/quorum → application**. Không chỉ tập trung vào Pod logs hoặc chỉ mở Management UI.

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra | Cách xử lý có kiểm soát |
| --- | --- | --- | --- |
| `no matches for kind RabbitmqCluster` | Chưa cài CRD hoặc chọn sai cluster/context | `kubectl get crd rabbitmqclusters.rabbitmq.com` | Cài Operator bản phù hợp, kiểm tra quyền và context |
| Operator Pod `CrashLoopBackOff` | Config/RBAC/cert-manager/webhook/dependency | `kubectl -n rabbitmq-system logs deployment/rabbitmq-cluster-operator` | Theo release notes/dependency, không xóa CRD mù |
| RabbitmqCluster không tạo StatefulSet | Operator không reconcile, namespace/RBAC lỗi hoặc CR invalid | `kubectl describe rabbitmqcluster`, events | Sửa CR validation, operator permissions |
| RabbitMQ Pod `Pending` | Thiếu CPU/RAM/node, anti-affinity quá chặt, taints | `kubectl describe pod`, nodes/taints | Cấp đủ nodes/resources hoặc điều chỉnh placement có chủ đích |
| PVC mãi `Pending` | Không có default StorageClass, PV không provision, thiếu quota | `kubectl get pvc,sc` và `describe pvc` | Chọn StorageClass hợp lệ, kiểm tra CSI/storage quota |
| Pod `ContainerCreating` lâu | Image pull/volume attach/DNS/secret | `describe pod`, events, imagePullSecrets | Sửa registry access, CSI/secret issues |
| Pod `CrashLoopBackOff` | OOM, RabbitMQ config invalid, disk state, TLS/cookie, node name | `kubectl logs --previous`, `describe pod` | Sửa config/tài nguyên, giữ PVC để khôi phục |
| `OOMKilled` | Memory limit thấp, backlog lớn, VM overhead | Pod lastState, node RAM, memory metrics | Điều chỉnh resources/flow/backlog, không hạ memory watermark mù |
| Pod Ready nhưng cluster_status chỉ một node | Peer discovery lỗi, DNS/network policy/Erlang ports | `cluster_status` từ nhiều Pods, logs, DNS | Sửa headless service/DNS/network policies |
| Node names thay đổi sau restart | Đổi hostname/cluster domain/PVC identity hoặc override không đúng | StatefulSet/pod DNS, logs, cluster membership | Khôi phục identity đúng, không `force_reset` mặc định |
| `ACCESS_REFUSED` khi app kết nối | Sai user/vhost/permissions/Secret | Broker auth logs, topology CR status, app config | Cấp least-privilege đúng, kiểm tra secret ref |
| Client timeout dù Service có endpoints | Queue thiếu leader/quorum, TLS/cert lỗi, broker blocked | Queue quorum, disk/memory alarms, client logs | Phục hồi majority, sửa TLS/alarms thay vì retry nóng |
| TLS handshake fail | Chứng chỉ không có SAN service DNS, CA không trusted | Client TLS logs, Secret SAN, Service DNS | Reissue cert với SAN đúng, không tắt verify |
| Topology CR `Ready=False` | Topology Operator không truy cập Management API hoặc conflict queue arguments | `describe queue/exchange`, operator logs | Sửa quyền, TLS, queue contract; không xóa queue đang có dữ liệu |
| `PRECONDITION_FAILED` khi declare queue | Sai durable/type/x-arguments so với queue đã tồn tại | `list_queues name type arguments` | Migration rõ ràng, không cố redeclare ép type |
| PDB chặn `kubectl drain` | Không đủ healthy pods/disruptionsAllowed | `kubectl describe pdb`, quorumStatus | Phục hồi Pod/quorum trước, không cưỡng bức xóa |
| Rolling upgrade treo | Pod không ready, quorum-critical check, disk chậm | StatefulSet rollout, logs, quorumStatus | Tạm ngừng thao tác khác, xử lý root cause |
| Metrics không hiện | Prometheus plugin/ServiceMonitor selector/network access | `curl :15692/metrics` từ mạng monitoring, Targets | Sửa scraping, không mở public port |
| Quorum queue unavailable khi 2/3 Pods còn Running | Queue members không nằm cả trên ba Pods, partition hoặc leader khác | `rabbitmq-queues quorum_status` | Xem members và Raft, khôi phục network/quorum |
| Ready backlog tăng sau rolling restart | Consumer reconnect, redelivery, broker failover | Ack/redelivery rates, app retries, quorum status | Backoff, idempotency, kiểm tra DB/throttle |
| Messages “biến mất” sau queue CR deletion | Topology Operator deletion policy mặc định xóa resource | GitOps diff, Queue CR status/events | Dừng thay đổi, đối soát outbox/backups |

### 15.1. Bộ lệnh điều tra an toàn

```bash
# 1. K8s: trạng thái desired/actual.
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get pods,sts,svc,pvc -o wide

# 2. Scheduling/PVC/events.
kubectl -n messaging describe pod orders-rmq-server-0
kubectl -n messaging get events --sort-by='.lastTimestamp'
kubectl -n messaging describe pvc

# 3. RabbitMQ boot log, trước khi pod restart.
kubectl -n messaging logs orders-rmq-server-0 --tail=200
kubectl -n messaging logs orders-rmq-server-0 \
  --previous --tail=200

# 4. Operator logs / reconciliation.
kubectl -n rabbitmq-system logs \
  deployment/rabbitmq-cluster-operator --tail=200

# 5. RabbitMQ cluster/quorum.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
```

`--previous` có thể báo lỗi nếu Pod chưa từng restart; đây là bình thường. `rabbitmq-diagnostics alarms` kiểm tra alarms trên node được hỏi; trong cluster có thể cần đối chiếu nhiều nodes. Không in secrets vào logs khi gửi cho người khác.

### 15.2. Bốn nhóm lỗi dễ nhầm lẫn

**Nhóm 1 — Kubernetes hỏng trước:** Pod Pending/PVC Pending, image pull, node taints. RabbitMQ chưa có cơ hội khởi động, không nên debug exchange/binding.

**Nhóm 2 — RabbitMQ chạy nhưng cluster không lập được:** headless DNS, Erlang cookie mismatch, blocked inter-node ports, peer discovery permissions. Service 5672 có thể hoạt động tới một node nhưng đó không phải một cluster healthy.

**Nhóm 3 — Cluster healthy nhưng queue không sẵn sàng:** queue chưa được tạo/không route, quorum queue member set không đủ majority, DLQ/policy, queue type mismatch. Phải xem queue-specific status.

**Nhóm 4 — Broker/queue healthy nhưng nghiệp vụ chưa thành công:** producer không bật mandatory returns, confirm timeout UNKNOWN, consumer commit lỗi, ACK trước DB commit, retry loop. Cần outbox/inbox metrics và logs ứng dụng.

## 16. Thực hành trên Kubernetes cluster lab

> Chỉ thực hiện fault injection và thao tác xóa/dừng trên **cluster/namespace lab**, không áp thẳng những lệnh dưới lên production. Nếu cluster lab một-node, hãy chạy các bài triển khai/observability trước; bài HA, AZ failure và quorum cần môi trường nhiều worker nodes thật sự.

### Bài 1 — Cài Operator và xác minh CRD

**Yêu cầu:** cài Cluster Operator release phù hợp, kiểm tra Deployment `rabbitmq-cluster-operator` ở `rabbitmq-system` và CRD `rabbitmqclusters.rabbitmq.com`.

**Tiêu chí PASS:** Operator Pod healthy, `kubectl explain rabbitmqcluster.spec` hiện fields. Giải thích vì sao cài Operator xong vẫn chưa có broker instance.

### Bài 2 — Tạo RabbitmqCluster một node rồi ba node

Tạo CR lab `orders-rmq` với persistence. Quan sát StatefulSet, Pod names và Services. Khi có ba worker nodes và storage, dùng `replicas: 3` từ đầu cho lab HA; không “hạ từ 3 xuống 1” để quay về lab đơn-node vì scale-down có giới hạn.

**PASS:** CR reconciliation hoàn tất, ba pods có stable identities, PVC Bound và `cluster_status` thấy các nodes.

### Bài 3 — So sánh Service client và headless service

```bash
kubectl -n messaging get svc orders-rmq orders-rmq-nodes -o wide
kubectl -n messaging get endpointslices \
  -l kubernetes.io/service-name=orders-rmq
```

Giải thích vì sao client kết nối `orders-rmq.messaging.svc.cluster.local`, còn headless service dùng cho stable node names/peer discovery. EndpointSlice selector có thể phụ thuộc labels generated theo Kubernetes version; kiểm tra tài nguyên thực tế.

### Bài 4 — Tạo exchange, queue, binding bằng Topology Operator

Cài **Messaging Topology Operator riêng** (nếu lab cho phép) và apply ba CRs mục 9. Publish `orders.created` qua exchange `orders.events` rồi consume từ queue `orders.billing.q`.

**PASS:** Queue CR `Ready=True`, broker có queue/binding và có một delivery. Thử cố ý đổi kiểu queue hoặc exchange đã tồn tại với định nghĩa không tương thích để quan sát lỗi `PRECONDITION_FAILED` (trên tài nguyên lab không chứa dữ liệu thật).

### Bài 5 — Client Java/Spring Boot dùng Service DNS

Chạy ứng dụng producer/consumer trong namespace được phép; dùng app-specific Secret và `SPRING_RABBITMQ_HOST`. Bật publisher confirms, mandatory returns và consumer ACK sau xử lý.

**PASS:** producer nhận confirm đúng routing, consumer xử lý rồi ACK, không sử dụng default admin trong runtime. Dùng `eventId` để đối soát khi retry.

### Bài 6 — Anti-affinity và Pod placement

Thêm podAntiAffinity từ mục 10, áp CR và kiểm tra:

```bash
kubectl -n messaging get pods -o wide
kubectl get nodes --show-labels
```

**PASS:** mỗi RabbitMQ Pod ở host độc lập; ưu tiên zone có hiệu lực nếu cluster đa AZ. Giải thích vì sao required hostname anti-affinity làm Pending khi chỉ có hai worker nodes.

### Bài 7 — PDB và voluntary disruption

Tạo PDB `maxUnavailable: 1`, xác minh `disruptionsAllowed` khi đủ Pods ready; trong lab tiến hành drain một worker node có RabbitMQ Pod. Quan sát Pod reschedule, quorum và Service endpoints; không force-delete khi PDB ngăn chặn.

**PASS:** không có hai RabbitMQ nodes bị evict cùng lúc bởi cùng đợt voluntary maintenance; publisher/consumer phục hồi phù hợp.

### Bài 8 — Khởi động lại một Pod và kiểm tra PVC

Trong **lab**, xóa một Pod bằng API bình thường để StatefulSet tái tạo:

```bash
kubectl -n messaging delete pod orders-rmq-server-1
kubectl -n messaging get pod orders-rmq-server-1 -w
```

**PASS:** Pod tái tạo **cùng identity** và gắn PVC đã có. Không xóa PVC để “thử restart”, vì đó là bài test data loss khác và có thể không phục hồi được.

### Bài 9 — Quorum queue leader failover

Tạo quorum queue ba members trên cụm lab và kiểm tra `quorum_status`. Dừng một Pod chứa leader theo runbook, xác minh majority 2/3 vẫn tồn tại, leader được bầu và publish/consume tiếp tục sau gián đoạn hợp lý.

**PASS:** confirmed message không bị tính là business success khi consumer chưa commit, redelivery không tạo side effect trùng nhờ inbox/idempotency.

### Bài 10 — Mất majority trong lab

Trong cluster/quorum queue ba-member riêng, mô phỏng cô lập hai members hoặc ngắt inter-node networking. Quan sát publisher timeout/NACK/UNKNOWN, queue leader/quorum unavailable. Khôi phục network và kiểm tra members catch up.

**PASS:** không tuyên bố thành công khi queue thiếu majority; outbox giữ event chưa có confirm. Không dùng `reset`, `force_reset`, `forget_cluster_node` hay xóa PVC để ép broker chạy.

### Bài 11 — TLS và SAN

Tạo certificate lab có SAN cho `orders-rmq.messaging.svc.cluster.local` và Pod DNS cần thiết. Apply `spec.tls.secretName`; kiểm tra AMQPS với client verify CA/hostname. Bật `disableNonTLSListeners: true` **sau khi** đã chuyển client dùng TLS.

**PASS:** AMQPS có kết nối và publish/consume thành công; non-TLS AMQP bị từ chối sau khi khóa listener.

### Bài 12 — NetworkPolicy có kiểm soát

Chỉ trong lab đã biết các cổng RabbitMQ, cho phép app namespace truy cập AMQPS và monitoring namespace truy cập metrics, giữ inter-node EPMD/distribution và DNS/Kubernetes API traffic.

**PASS:** app được phép hoạt động, app không được phép không kết nối được, RabbitMQ nodes vẫn join cluster và `cluster_status` ổn định.

### Bài 13 — Prometheus/Grafana giám sát Pod & queue

Bật scrape RabbitMQ plugin/Operator, tạo panels cho Ready/Unacked/Total, consumer count, ACK/redelivery, disk/RAM, quorumStatus, Pod Ready/OOMKilled. Dừng một consumer trong lab để backlog tăng.

**PASS:** dashboard có dấu hiệu rõ ràng của consumer downtime; `up=1` không bị nhầm với business healthy.

### Bài 14 — Upgrade Operator và RabbitMQ có kiểm soát

Đọc release notes của bản đích, xác minh compatibility và `quorumStatus`; pin manifest Operator và RabbitMQ image theo quy trình. Chỉ thực hiện một thay đổi/lần, đợi StatefulSet rollout và queue catch up, so sánh metrics trước/sau.

**PASS:** cluster và application hoạt động, event IDs không thiếu sau rolling update, có kế hoạch rollback/restore thực tế thay vì chỉ hy vọng downgrade image.

### Bài 15 — PVC Pending và resource Pending

Trên namespace lab, chọn một StorageClass không tồn tại hoặc yêu cầu CPU quá cao, quan sát Pod/PVC Pending và Events. Khôi phục manifest hợp lệ.

**PASS:** phân biệt đúng lỗi scheduler/CSI với lỗi RabbitMQ startup, không xóa volume thật để “sửa”.

### Bài 16 — Điều tra Topology Operator lỗi

Tạo một `Queue` CR trỏ sai `rabbitmqClusterReference.name` hoặc policy/credentials giả lập không hợp lệ. Quan sát `kubectl describe queue` và logs của **Messaging Topology Operator** thay vì Cluster Operator.

**PASS:** xác định được hai controllers khác nhau và sửa CR/credentials, không reset RabbitMQ broker.

### Bài 17 — Backup/restore drill

Ghi nhận definitions, outbox source và queue event IDs trong lab. Chuẩn bị snapshot/backup được vendor storage/RabbitMQ hỗ trợ, rồi diễn tập **restore vào một môi trường tách biệt** theo runbook đã được review. Xác minh queue/metadata compatibility và tính đầy đủ của nghiệp vụ.

**PASS:** có bằng chứng restore thành công, RTO/RPO đo được và kế hoạch xử lý missing/duplicate events. **Không** áp dụng một lệnh xóa PVC cluster thật để thử backup.

### Bài 18 — Kiểm thử SLO sau broker node failure

Trong lab ba-node, chạy producer confirm + consumer ACK liên tục. Mô phỏng một node không khả dụng, ghi confirm p95/p99, consumer lag, redelivery, số event UNKNOWN và thời gian phục hồi. Kiểm tra event side effects idempotent sau reconnect.

**PASS:** kết quả là số đo thực, không chỉ “pods về Ready”. Xác định RTO, RPO, số duplicate physical deliveries và oldest outbox pending age.

## 17. Runbook xử lý sự cố và rollback

### A. Trước thay đổi

1. Xác nhận đúng **Kubernetes context**, namespace, Operator/RabbitMQ image versions và owner.
2. Đọc `RabbitmqCluster.spec/status`, `quorumStatus`, PDB và actual queue member sets.
3. Xác nhận Services/Secrets/PVCs, monitoring và cluster DNS hoạt động.
4. Kiểm tra app publisher confirms, consumer ACK, DLQ/backlog và outbox lag; ghi baseline.
5. Chuẩn bị backup/restore hoặc nguồn replay, maintenance window và rollback strategy đã được kiểm chứng.
6. Review GitOps diff/CRD compatibility; chỉ một nhóm thay đổi mỗi lần.

### B. Trong khi rollout/sự cố

1. Quan sát Operator logs/CR status và StatefulSet rollout, không sửa child resources bằng tay.
2. Nếu Pod Pending: xem scheduler/StorageClass/CSI/anti-affinity trước.
3. Nếu RabbitMQ node lỗi boot: xem logs/config/cookie/DNS/PVC và TLS.
4. Nếu quorum thiếu: phục hồi network/members/volume theo runbook; **không ép phía minority nhận writes**.
5. Nếu publisher timeout: đánh dấu `UNKNOWN`, giữ durable outbox, tránh retry storm.
6. Nếu consumer redelivery: xử lý idempotent theo `eventId`, ACK sau DB commit.
7. Nếu PDB chặn drain: phục hồi trạng thái healthy hoặc thay đổi maintenance plan, không force delete.

### C. Sau khi ổn định

1. `cluster_status` nhất quán từ các nodes, `quorumStatus` healthy theo version và queue member majority đủ.
2. PVC vẫn Bound và không có unexpected recreation/data reset.
3. Producer confirm/mandatory returns/consumer ACK hoạt động; không có client `ACCESS_REFUSED` hoặc TLS failures.
4. Ready/Unacked/DLQ/outbox lag giảm về baseline, oldest event age đáp ứng SLO.
5. Đối soát business `eventId` giữa source outbox và downstream inbox/DB, phân biệt duplicate physical deliveries với side effects trùng.
6. Ghi nhận duration, lost/unknown/duplicate attempts, root cause, tài nguyên và cập nhật dashboards/alert/runbook.

### D. Các thao tác không được xem là rollback mặc định

- `kubectl delete rabbitmqcluster orders-rmq`: có thể xóa Kubernetes resources do Operator quản lý, làm dịch vụ mất; hậu quả với volumes tùy storage/owner references/reclaim policies.
- `kubectl delete pvc`: có thể phá hủy data persisted, đặc biệt nếu PV reclaim policy là `Delete`.
- `rabbitmqctl reset/force_reset/forget_cluster_node`: thay đổi/xóa cluster state, có nguy cơ làm mất message/metadata và quorum.
- Force-delete một Pod đang giữ node identity/PVC hoặc skip PDB: có thể gây nhiều node down và split-brain assumptions.
- Đổi image RabbitMQ xuống version cũ: có thể không hỗ trợ metadata/log format sau upgrade.
- Xóa queue/topology CR vì `Ready=False`: có thể kích hoạt Topology Operator xóa resource và toàn bộ messages.
- Tắt TLS, hạ memory/disk alarms hoặc mở port công khai “cho kết nối lại”: gây nguy cơ bảo mật/data safety.

Trong một sự cố thực sự đã mất vĩnh viễn nhiều quorum members, cần runbook recovery chuyên biệt và chấp nhận rủi ro dữ liệu được phê duyệt; bài triển khai cơ bản **không** tự động hóa emergency recovery phá hủy dữ liệu.

## 18. Checklist triển khai production

- [ ] Có ownership rõ: Platform quản lý `RabbitmqCluster`, Topology Operator/IaC quản lý exchange/queue/binding, ứng dụng quản lý business logic.
- [ ] Đã kiểm tra tương thích Kubernetes/Operator/RabbitMQ/cert-manager, **pin image/tag và manifest release**.
- [ ] Operator CRDs/RBAC và controller Healthy, không có reconcile errors.
- [ ] Số RabbitMQ replicas lẻ và đủ nodes/AZ failure domains để đáp ứng RPO/RTO.
- [ ] Có anti-affinity/topology spread, kiểm tra **actual Pod placement** sau mỗi rollout.
- [ ] Có PDB phù hợp voluntary disruptions, maintenance không drain hai nodes cùng lúc.
- [ ] Mỗi RabbitMQ Pod có PVC riêng, StorageClass/PV/CSI phù hợp zone và có đủ IOPS, capacity, reclaim policy.
- [ ] Có backup/definitions/source outbox, thực hành restore trên cluster tách biệt.
- [ ] Resource requests/limits đủ cho Erlang memory headroom, disk/flow-control alarms được giám sát.
- [ ] Service nội bộ `ClusterIP` dùng cho ứng dụng; headless service phục vụ peer discovery, không hardcode Pod IP.
- [ ] TLS certificate SAN khớp Service/Pod DNS, client hostname verification hoạt động.
- [ ] Non-TLS listeners được tắt khi chính sách yêu cầu; client transition được thực hiện trước.
- [ ] Secrets/credentials nằm trong secret store/K8s Secret có RBAC và encryption at rest; không dùng admin user cho app runtime.
- [ ] NetworkPolicy cho phép AMQP(S) từ app được cấp quyền, metrics/management từ monitoring/admin và inter-node Erlang traffic.
- [ ] Queue quan trọng có đúng **quorum queue member set**, leader/quorum online, không chỉ đếm cluster Pod replicas.
- [ ] Publisher bật confirms và mandatory returns; timeout là UNKNOWN, outbox/consumer idempotency được triển khai.
- [ ] Consumer ACK sau commit, có retry/backoff, DLX/DLQ và giới hạn prefetch.
- [ ] Topology Operator (nếu dùng) được cài riêng, CR Ready, vhost/permissions/queue type tương thích.
- [ ] Không dùng hai nguồn khai báo queue khác durable/type/arguments gây `PRECONDITION_FAILED`.
- [ ] `status.quorumStatus`, `rabbitmq-queues quorum_status` và node readiness được kiểm tra trước rolling change.
- [ ] Prometheus scrape mọi RabbitMQ Pods và Operator; Grafana có queue depth, ACK/redelivery, Raft, resource và application SLO.
- [ ] Rolling upgrades theo supported version path, có maintenance window và rollback/restore strategy đã kiểm chứng.
- [ ] Không scale down nodes tùy tiện hoặc xóa PVC/queue/`RabbitmqCluster` để “reset”.
- [ ] Fault injection một node, PDB drain, TLS failure, consumer redelivery và recovery đã được thử trên lab.
- [ ] Runbook có người trực, alerts, decision gates, đối soát event IDs và mục tiêu RTO/RPO.

## Câu hỏi tự kiểm tra

1. Vì sao `Deployment replicas: 3` chưa bảo đảm ba RabbitMQ instances sẽ thuộc cùng một cluster?
2. `RabbitmqCluster` CR khác gì `StatefulSet` mà Cluster Operator tạo từ nó?
3. Nhiệm vụ của RabbitMQ Cluster Operator khác Messaging Topology Operator như thế nào?
4. Tại sao cần StatefulSet stable pod names và headless Service để peer discovery?
5. Điều gì có thể xảy ra nếu không có default StorageClass mà CR không đặt `persistence.storageClassName`?
6. `persistence.storage: 20Gi` nghĩa là tổng 20Gi cho ba nodes hay 20Gi mỗi node?
7. Vì sao cluster có ba Pods chưa đủ để bảo đảm mỗi quorum queue có 3 members?
8. Định nghĩa majority của queue 3-member và 5-member; số members có thể hỏng tương ứng?
9. `PodDisruptionBudget.maxUnavailable: 1` bảo vệ được những loại disruption nào, không bảo vệ loại nào?
10. Vì sao anti-affinity bắt buộc theo hostname có thể khiến pod thứ ba Pending trên cluster chỉ hai worker nodes?
11. Tại sao phải quan tâm Pod/AZ placement riêng cho **members của cùng quorum queue**?
12. `orders-rmq` client Service và `orders-rmq-nodes` headless Service phục vụ những mục đích nào?
13. Secret `orders-rmq-default-user` có nên được các ứng dụng business dùng trực tiếp không? Tại sao?
14. `tls.secretName` có tự tắt non-TLS listeners không? Cần field nào để tắt chúng?
15. Một TLS certificate thiếu SAN service DNS sẽ gây triệu chứng gì khi Java Client bật hostname verification?
16. NetworkPolicy chỉ cho phép TCP 5672 giữa clients và RabbitMQ có đủ để các RabbitMQ nodes join cluster không?
17. Vì sao `RabbitmqCluster.status.quorumStatus` và `rabbitmq-queues quorum_status` đều hữu ích trước maintenance?
18. Scale thêm RabbitMQ nodes có tự thêm replicas vào tất cả quorum queues đã tồn tại không?
19. Vì sao cần phân biệt RabbitMQ image upgrade và Cluster Operator upgrade?
20. `RabbitAdmin` và Topology Operator cùng khai báo một queue với type khác nhau có thể gây lỗi gì?
21. Làm sao phân biệt Pod `Pending` do PVC, do anti-affinity và do thiếu CPU/RAM?
22. Tại sao xóa Queue CR ở Topology Operator có thể làm mất message trong RabbitMQ?
23. Điều gì cần được đo để khẳng định ứng dụng phục hồi sau một node failure, ngoài chỉ số Pods Ready?
24. Vì sao snapshot PVC của một node đơn lẻ không tự đủ để chứng minh toàn cluster có backup nhất quán?
25. Khi publisher mất connection trước confirm, làm sao tránh duplicate side effect sau khi ứng dụng reconnect?

## Tài liệu tham khảo

- [RabbitMQ — Kubernetes Operators Overview](https://www.rabbitmq.com/kubernetes/operator/operator-overview)
- [RabbitMQ — Install Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/install-operator)
- [RabbitMQ — Cluster Operator Quickstart](https://www.rabbitmq.com/kubernetes/operator/quickstart-operator)
- [RabbitMQ — Using Cluster Operator: CRD, PVC, TLS, Resource Limits](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Upgrade RabbitMQ Kubernetes Operators](https://www.rabbitmq.com/kubernetes/operator/upgrade-operator)
- [RabbitMQ — Monitoring Operator-Deployed Clusters](https://www.rabbitmq.com/kubernetes/operator/operator-monitoring)
- [RabbitMQ — Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status)
- [RabbitMQ — Install Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/install-topology-operator)
- [RabbitMQ — Using Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/using-topology-operator)
- [RabbitMQ — Messaging Topology Operator API CRDs](https://github.com/rabbitmq/messaging-topology-operator/blob/main/docs/api/rabbitmq.com.ref.asciidoc)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering and Peer Discovery](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Reliability and Publisher Confirms](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer ACK and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ — Monitoring with Prometheus/Grafana](https://www.rabbitmq.com/docs/prometheus)
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Pod Disruptions and PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — Assigning Pods to Nodes (Affinity)](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Spring Boot — AMQP Messaging Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
