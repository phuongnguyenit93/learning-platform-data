# Messaging Topology Operator và cấp phát tài nguyên qua manifest

> **Chương:** Triển khai  
> **Công nghệ:** RabbitMQ, Kubernetes, RabbitMQ Cluster Kubernetes Operator, RabbitMQ Messaging Topology Operator, AMQP 0-9-1 và Spring AMQP.  
> **Mục tiêu:** Khai báo exchange, queue, binding, virtual host, policy, user và permission bằng manifest có kiểm soát; xác minh trạng thái reconcile và tránh xóa dữ liệu ngoài ý muốn.

## 1. Bài toán: ứng dụng tạo topology lúc khởi động có những giới hạn gì?

Một hệ thống đặt hàng có ba microservice:

- `order-api` publish sự kiện `orders.created` vào topic exchange.
- `order-worker` consume queue chính, ACK sau khi hoàn tất giao dịch database.
- `order-ops` theo dõi dead-letter queue khi message không xử lý được.

Trong giai đoạn đầu, mỗi ứng dụng tự gọi `exchangeDeclare`, `queueDeclare`, `queueBind` hoặc để Spring AMQP `RabbitAdmin` tự khai báo các bean `Exchange`, `Queue`, `Binding` lúc kết nối.

Mô hình đó có thể phù hợp với môi trường nhỏ, nhưng khi đưa vào Kubernetes và quản lý nhiều service, phát sinh các câu hỏi:

1. Ai là **chủ sở hữu** của queue, exchange, binding và policy?
2. Ứng dụng nào có quyền `configure` để tạo hoặc sửa tài nguyên broker?
3. Khi triển khai 10 replica, có cần cả 10 replica cố khai báo lại cùng một topology không?
4. Nếu queue type hoặc tham số không tương thích thay đổi, ai kiểm tra trước khi rollout?
5. Khi một microservice bị gỡ hoặc Helm release bị xóa, queue chứa message phải được giữ lại hay xóa?
6. Làm sao review, version hóa, audit và tái triển khai topology bằng GitOps mà không dùng thao tác tay trên UI?

**RabbitMQ Messaging Topology Operator** giải quyết phần lớn bài toán **quản lý tài nguyên messaging theo khai báo** trên Kubernetes. Thay vì chạy lệnh quản trị trong mỗi ứng dụng, ta dùng những Custom Resource (CR) có `apiVersion: rabbitmq.com/v1beta1`. Operator đọc trạng thái mong muốn và thao tác với RabbitMQ để đưa tài nguyên thực đến trạng thái đó.

### Kết quả cần đạt sau bài

- Phân biệt **RabbitMQ Cluster Operator** với **Messaging Topology Operator**.
- Viết manifest `Vhost`, `Exchange`, `Queue`, `Binding`, `Policy`, `User` và `Permission` đúng schema.
- Kết nối topology object tới đúng `RabbitmqCluster` qua `spec.rabbitmqClusterReference`, kể cả tình huống cross-namespace.
- Triển khai manifest theo thứ tự hợp lý và kiểm tra `status.conditions`/`Ready`.
- Hiểu cách reconcile, xử lý drift, trường bất biến, finalizer và `deletionPolicy`.
- Dùng secrets/RBAC, phân quyền tối thiểu và TLS để bảo vệ API quản trị.
- Kết hợp ứng dụng Java/Spring AMQP với topology có sẵn, publisher confirms, ACK, retry và DLQ mà không tự tạo topology ở mọi replica.
- Thực hành thay đổi policy, kiểm tra routing, rollback an toàn và chẩn đoán lỗi Operator.

## 2. Hai Operator khác nhau: cluster và topology

RabbitMQ cung cấp **hai Operator** với trách nhiệm khác nhau:

| Thành phần | Tài nguyên đại diện | Việc quản lý | Không tự giải quyết |
| --- | --- | --- | --- |
| **RabbitMQ Cluster Kubernetes Operator** | `RabbitmqCluster` | Pod/StatefulSet, Service, cấu hình RabbitMQ node, storage, rollout, health cụm | Thiết kế routing nghiệp vụ cho từng service |
| **RabbitMQ Messaging Topology Operator** | `Queue`, `Exchange`, `Binding`, `Vhost`, `Policy`, `User`, `Permission`… | Khai báo và reconcile topology bên trong RabbitMQ qua Management API | Tạo capacity CPU/disk, sửa logic consumer, bảo đảm message exactly-once |
| **Ứng dụng Spring AMQP/Java** | `RabbitTemplate`, `@RabbitListener`, channel | Publish/consume, confirms/returns, ACK, idempotency và business transaction | Tự tạo mọi tài nguyên trên broker khi không có quyền/config phù hợp |

```mermaid
flowchart TD
    Git["GitOps / reviewed YAML"] --> API["Kubernetes API server"]
    API --> CR1["RabbitmqCluster CR"]
    API --> CR2["Queue / Exchange / Binding / Policy / Vhost CRs"]
    CR1 --> CO["RabbitMQ Cluster Operator"]
    CO --> Cluster["RabbitMQ Pods, Service, PVC, Cluster"]
    CR2 --> TO["Messaging Topology Operator"]
    TO -->|"Management HTTP API + credentials"| Cluster
    App["Java / Spring AMQP services"] -->|"AMQP/TLS publish + consume"| Cluster
```

**Hai đường kết nối khác nhau:**

- Operator → RabbitMQ: dùng **Management HTTP API** (HTTP/HTTPS), cần credentials và quyền quản trị để tạo tài nguyên.
- Ứng dụng → RabbitMQ: thường dùng **AMQP 0-9-1** (TCP/TLS), với account có quyền `write`/`read` phù hợp.

Làm việc với `Queue` CR không khiến Kubernetes API tự trở thành AMQP broker. RabbitMQ vẫn quyết định routing, lưu trữ, publisher confirms, consumer acknowledgements, quorum và replication.

**Quan trọng về phạm vi:** Messaging Topology Operator còn hỗ trợ `Federation`, `Shovel`, `OperatorPolicy`, `TopicPermission` và một số CRD nâng cao theo phiên bản. Các CRD này *khai báo tài nguyên RabbitMQ*, không thay thế việc cài plugin broker hoặc thiết kế topology/network tương thích.

## 3. Cơ chế reconcile và nguồn sự thật

Một Custom Resource gồm:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-work
  namespace: messaging-lab
spec:
  name: orders.work
  vhost: orders
  type: quorum
  durable: true
  rabbitmqClusterReference:
    name: rabbit-lab
```

Trong ví dụ:

| Trường | Ý nghĩa |
| --- | --- |
| `metadata.name: orders-work` | Tên **Kubernetes CR** để `kubectl`, RBAC và GitOps quản lý |
| `metadata.namespace: messaging-lab` | Namespace nơi CR tồn tại |
| `spec.name: orders.work` | Tên **queue thực** bên RabbitMQ |
| `spec.vhost: orders` | Virtual host thực trên RabbitMQ, khác Kubernetes namespace |
| `spec.type: quorum` | Kiểu queue được tạo; không mặc định sẽ có replication khi thiếu trường này |
| `spec.rabbitmqClusterReference.name` | Tên `RabbitmqCluster` Operator hướng tới |
| `status.conditions` | Kết quả reconcile do Operator cập nhật, **không** tự ghi trong manifest |

Hai loại tên không cần giống nhau. Nếu chuyển tên K8s CR nhưng giữ `spec.name`, đừng giả định Operator coi đó là cùng một đối tượng có ownership cũ: việc xóa CR cũ có thể kéo theo xóa queue thật tùy policy.

### 3.1. Đường đi từ Git tới RabbitMQ

```mermaid
sequenceDiagram
    participant Dev as Dev / GitOps
    participant K as Kubernetes API
    participant O as Topology Operator
    participant R as RabbitMQ Management API
    Dev->>K: kubectl apply Queue/Exchange/Binding
    K->>K: Validate CRD / admission webhook
    K-->>Dev: Kubernetes objects accepted
    K-->>O: Watch create/update events
    O->>R: Create/update topology
    R-->>O: HTTP result
    O->>K: Update status.conditions / observedGeneration
    Dev->>K: kubectl get / describe
    K-->>Dev: Ready=True hoặc lỗi reconcile
```

**`kubectl apply` thành công mới xác nhận Kubernetes API đã chấp nhận CR**, không bảo đảm broker đã tạo queue. Cần đọc trạng thái `Ready` của từng CR, log Operator khi cần và kiểm tra RabbitMQ thực.

**Reconciliation theo event:** Theo tài liệu Topology Operator, mặc định Operator xử lý khi CR được tạo/cập nhật/xóa. Có thể cấu hình `SYNC_PERIOD` cho reconcile định kỳ, nhưng không nên ngầm giả định mọi thay đổi thao tác tay trên RabbitMQ UI sẽ được sửa **ngay lập tức**. Reconcile định kỳ có chi phí API/CPU, và việc khôi phục metadata cũng không thể khôi phục message đã mất.

## 4. Điều kiện tiên quyết và lựa chọn phiên bản

Bài lab giả định đã có:

1. Kubernetes cluster thử nghiệm và `kubectl` với quyền quản trị CRDs cần thiết.
2. RabbitMQ Cluster Operator đang chạy.
3. `RabbitmqCluster` tên `rabbit-lab` trong namespace `messaging-lab` đã đạt trạng thái khỏe.
4. Messaging Topology Operator đã được cài, webhook/CRD hoạt động.
5. Operator truy cập được RabbitMQ Management API và credential secret do Cluster Operator cung cấp.
6. Các node có tài nguyên CPU/RAM/PVC/network phù hợp; quorum queue ba replica cần cluster đủ thành viên và đa số còn sống.
7. Quyền tạo CR giới hạn theo nhóm/service, không dùng Kubernetes `cluster-admin` cho mọi developer.
8. Không dùng queue/vhost/cluster production trong bài lab.

### 4.1. Kiểm tra môi trường trước khi apply

```bash
# Xác minh CRDs và Operator deployment (không thay đổi dữ liệu).
kubectl get crds | grep 'rabbitmq.com'
kubectl -n rabbitmq-system get deployment messaging-topology-operator
kubectl -n messaging-lab get rabbitmqcluster rabbit-lab

# Xem topology CRs hiện có để tránh đụng tên/ownership.
kubectl -n messaging-lab get queues.rabbitmq.com
kubectl -n messaging-lab get exchanges.rabbitmq.com
kubectl -n messaging-lab get bindings.rabbitmq.com
kubectl -n messaging-lab get vhosts.rabbitmq.com
```

Lệnh `grep` viết cho Bash/Linux/macOS/WSL; trong PowerShell có thể dùng `Select-String` hoặc chỉ `kubectl get crds`. Tên Deployment/namespace Operator có thể khác khi cài bằng chart/kustomize; phải dùng giá trị thực từ môi trường.

### 4.2. Cài đặt Operator có kiểm soát

Tài liệu RabbitMQ hỗ trợ cài qua release manifest (với cert-manager đã được cài và webhook certificates được cấu hình):

```bash
# VÍ DỤ CÀI ĐẶT: chỉ dùng khi đã review release/permissions,
# đã có cert-manager, và đúng cluster thử nghiệm.
kubectl apply -f \
  https://github.com/rabbitmq/messaging-topology-operator/releases/latest/download/messaging-topology-operator-with-certmanager.yaml
```

**Production:** Không chạy “latest” tùy ý. Pin phiên bản release/digest, review RBAC, ServiceAccount, webhook cert, network access và ma trận tương thích Kubernetes/Cluster Operator/RabbitMQ. Tài liệu dùng Operator yêu cầu Cluster Operator tương thích; phiên bản tối thiểu được công bố ở các trang có thể khác do cập nhật tài liệu, nên chọn **ma trận tương thích của đúng release đang triển khai** thay vì trộn hai tài liệu khác phiên bản.

**Tính năng theo phiên bản cần chú ý:**

- Từ Messaging Topology Operator **1.17**, `deletionPolicy: retain` được hỗ trợ cho `Queue`, `Vhost`, `Federation` và `Shovel`.
- Từ **1.20**, Secret được Custom Resource tham chiếu phải mang label `rabbitmq.com/topology-operator: "true"`.
- Với `importCredentialsSecret`, từ **1.20** Operator theo dõi thay đổi mật khẩu/hash và có thể rotation trực tiếp; Secret tạo ngẫu nhiên có lifecycle khác.
- Hỗ trợ non-Cluster-Operator-managed RabbitMQ bằng `connectionSecret` từ **1.4**; có giới hạn/label cần kiểm tra theo release.
- Các trường hoặc CRD phiên bản `v1alpha1` có thể thử nghiệm: đọc schema được cài trong cluster thay vì tự chép YAML từ phiên bản mới.

## 5. Thiết kế topology nghiệp vụ trước khi viết manifest

Mục tiêu lab: sự kiện `orders.created` vào topic exchange `orders.events`, route tới **quorum queue** `orders.work`. Khi poison message vượt giới hạn xử lý, cấu hình policy đưa sang dead-letter exchange `orders.dlx` và queue `orders.failed`.

```mermaid
flowchart LR
    P["Order API producer"] -->|"routing key orders.created"| E{{"orders.events (topic)"}}
    E --> B["Binding orders.created"]
    B --> Q[("orders.work (quorum)")]
    Q -->|"deliver"| C["Order worker"]
    C -->|"ACK sau DB commit"| Q
    Q -. "DLX khi dead-letter" .-> D{{"orders.dlx (fanout)"}}
    D --> F[("orders.failed")]
    S["Topology Operator"] -. "khai báo từ CRD" .-> E
    S -. "khai báo từ CRD" .-> Q
    S -. "khai báo từ CRD" .-> D
```

Các đối tượng cần khai báo:

| CRD | Tên trên Kubernetes | Đối tượng RabbitMQ | Vì sao có |
| --- | --- | --- | --- |
| `Vhost` | `orders-vhost` | Vhost `orders` | Phân vùng logic tên, quyền và policy |
| `Exchange` | `orders-events` | Topic `orders.events` | Route event theo routing key |
| `Queue` | `orders-work` | Quorum `orders.work` | Work queue có replication nội cluster |
| `Binding` | `orders-work-binding` | `orders.events` → `orders.work` | Chỉ nhận `orders.created` |
| `Exchange` | `orders-dlx` | Fanout `orders.dlx` | Nhận message dead-letter |
| `Queue` | `orders-failed` | Quorum `orders.failed` | Giữ message lỗi để điều tra |
| `Binding` | `orders-dlx-binding` | `orders.dlx` → `orders.failed` | Route DLX vào DLQ |
| `Policy` | `orders-work-retry-policy` | Policy cho `orders.work` | Giới hạn redelivery và gắn DLX |
| `User` | `orders-app-user` | User credentials riêng | Không dùng tài khoản admin của cluster |
| `Permission` | `orders-app-permission` | Quyền trên vhost `orders` | Publish/consume theo nguyên tắc tối thiểu |

**Giới hạn quan trọng:** `Vhost` của RabbitMQ **không phải** namespace Kubernetes. Hai namespace K8s có thể thao tác cùng một vhost nếu cluster cho phép. Người thiết kế cần quy tắc ownership để không có hai nhóm quản lý cùng tên queue/policy một cách cạnh tranh.

## 6. Chuẩn bị manifest nguồn trong repository

Trong ứng dụng thực tế, nên tách thành các tệp có mục đích rõ ràng:

```text
infra/
  rabbitmq/
    base/
      vhost.yaml
      exchanges.yaml
      queues.yaml
      bindings.yaml
      policies.yaml
      users-and-permissions.yaml
    overlays/
      dev/
      staging/
      prod/
```

Đây là **cấu trúc gợi ý trong repo của người học**, không có tệp nào được tạo bởi bài học này. Có thể dùng Kustomize, Helm hoặc GitOps controller để tổng hợp manifest. Hãy tránh sao chép secrets dạng plaintext vào repository; secret data phải tới từ External Secrets/Vault/SOPS/Sealed Secrets hoặc hệ thống quản lý secrets được duyệt.

Một cách khác cho lab là đặt toàn bộ CR vào **một tài liệu YAML nhiều object, phân tách bằng `---`**. Phần sau dùng cách này để dễ đọc. Khi triển khai thật, tách theo owner và phase phù hợp.

**Thứ tự mong muốn:** cluster khỏe → vhost → exchange/queue → binding/policy → user/permission → ứng dụng. Kubernetes không tự suy ra DAG giữa nhiều CR từ một tệp YAML; apply liên tiếp có thể chạy song song ở nhiều controller. Với lỗi phụ thuộc tạm thời, có thể Operator retry, nhưng release pipeline nên kiểm tra Ready và có điều kiện dừng rõ ràng trước khi chuyển phase.

## 7. Manifest hoàn chỉnh: vhost, exchanges và queues

Ví dụ sau hướng đến `RabbitmqCluster` tên `rabbit-lab` ở **cùng namespace `messaging-lab`**. Cluster phải **đã tồn tại**, có ít nhất ba node cho bài quorum lab. Đây là manifest **lab**, không phải đề xuất storage/CPU cho production.

### 7.1. Vhost

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Vhost
metadata:
  name: orders-vhost
  namespace: messaging-lab
spec:
  name: orders
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: rabbit-lab
```

- `metadata.name` là tên CR; `spec.name` là tên vhost RabbitMQ thực.
- `deletionPolicy: retain` có ý nghĩa với Topology Operator phiên bản hỗ trợ (từ 1.17). Nó **không phải bảo đảm backup/khôi phục data**, chỉ tác động xử lý khi xóa CR.
- Vhost tạo mới không tự cấp mọi quyền cho account ứng dụng. Cần User/Permission riêng.

### 7.2. Exchange nhận event và DLX

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Exchange
metadata:
  name: orders-events
  namespace: messaging-lab
spec:
  name: orders.events
  vhost: orders
  type: topic
  durable: true
  autoDelete: false
  rabbitmqClusterReference:
    name: rabbit-lab
---
apiVersion: rabbitmq.com/v1beta1
kind: Exchange
metadata:
  name: orders-dlx
  namespace: messaging-lab
spec:
  name: orders.dlx
  vhost: orders
  type: fanout
  durable: true
  autoDelete: false
  rabbitmqClusterReference:
    name: rabbit-lab
```

Topic exchange route theo routing key; fanout exchange DLX đưa message tới mọi queue bind với nó mà không phân biệt routing key. Trên production, nên cân nhắc DLX riêng theo loại lỗi/tenant để không đưa dữ liệu nhạy cảm sang queue không được phép.

### 7.3. Quorum queues

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-work
  namespace: messaging-lab
spec:
  name: orders.work
  vhost: orders
  type: quorum
  durable: true
  autoDelete: false
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: rabbit-lab
---
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-failed
  namespace: messaging-lab
spec:
  name: orders.failed
  vhost: orders
  type: quorum
  durable: true
  autoDelete: false
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: rabbit-lab
```

**Cẩn trọng với kiểu queue:**

- `type: quorum` là một **thuộc tính quan trọng lúc khai báo queue**. Đừng kỳ vọng sửa trực tiếp từ classic sang quorum trên queue đang chứa dữ liệu.
- `durable: true` và persistent publish nên đi với publisher confirms, consumer ACK và idempotent processing; không tự tạo exactly-once.
- Quorum queue cần đủ replica hoạt động để bảo đảm availability; một CR `Ready=True` không thay thế giám sát quorum leader, replica health và đa số.
- `deletionPolicy: retain` hỗ trợ giảm nguy cơ queue bị xóa khi gỡ CR có chủ đích nhưng không chặn người có quyền xóa queue trực tiếp qua RabbitMQ API; phải có backup/migration/runbook.
- Nếu cần đổi queue type, lập kế hoạch queue mới, cutover, chuyển/backfill dữ liệu và kiểm tra xử lý trùng, thay vì sửa `spec.type` với hy vọng không gián đoạn.

**Tại sao không đặt mọi `x-argument` trực tiếp trên Queue?** RabbitMQ khuyến cáo dùng **policy** cho nhiều tham số có thể điều chỉnh; optional arguments đặt khi declare có thể bất biến hoặc ưu tiên cao hơn policy, khiến rollout khó. `type` là loại queue nên khai báo có chủ đích; DLX/delivery-limit sẽ được cấu hình qua policy ở phần sau.

## 8. Manifest tiếp theo: bindings và policy

### 8.1. Binding của queue chính

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Binding
metadata:
  name: orders-work-binding
  namespace: messaging-lab
spec:
  vhost: orders
  source: orders.events
  destination: orders.work
  destinationType: queue
  routingKey: orders.created
  rabbitmqClusterReference:
    name: rabbit-lab
```

`source` và `destination` ở đây là **tên RabbitMQ thật** (trong `spec.name` của các CR Exchange/Queue), không phải `metadata.name` của Kubernetes. Với topic exchange, `routingKey` là pattern của binding. Trong ví dụ này chỉ sự kiện `orders.created` được route; `orders.cancelled` không tự đến queue.

### 8.2. Binding DLX tới DLQ

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Binding
metadata:
  name: orders-dlx-binding
  namespace: messaging-lab
spec:
  vhost: orders
  source: orders.dlx
  destination: orders.failed
  destinationType: queue
  routingKey: ""
  rabbitmqClusterReference:
    name: rabbit-lab
```

`orders.dlx` là **fanout exchange**, nên routing key của binding không quyết định route; giá trị rỗng chỉ làm ý nghĩa rõ ràng.

### 8.3. Policy giới hạn vòng đời retry ở quorum queue

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Policy
metadata:
  name: orders-work-retry-policy
  namespace: messaging-lab
spec:
  name: orders-work-retry
  vhost: orders
  pattern: "^orders\\.work$"
  applyTo: queues
  priority: 10
  definition:
    dead-letter-exchange: orders.dlx
    delivery-limit: 5
  rabbitmqClusterReference:
    name: rabbit-lab
```

Trong YAML dùng **dấu ngoặc kép** để thể hiện dấu `\\` phải escape đúng. Dòng `pattern` trên ở tệp YAML cuối cùng là `"^orders\\.work$"`, được parse thành regex `^orders\.work$`. Nếu dùng một cặp nháy đơn, viết `'^orders\.work$'`. Dấu `.` không escape trong regex sẽ khớp **mọi ký tự**, dễ khiến policy vô tình áp lên queue khác.

**Giải thích:**

- `applyTo: queues`: chỉ áp policy lên queue, không áp exchange.
- `pattern`: regex hẹp chỉ khớp `orders.work`.
- `priority: 10`: dùng khi nhiều user policies có pattern chồng nhau; phải xem effective policy trên broker để tránh override.
- `dead-letter-exchange: orders.dlx`: broker gửi message bị dead-letter vào exchange này khi đủ điều kiện.
- `delivery-limit: 5`: thiết lập giới hạn giao lại theo semantics **quorum queue** của phiên bản RabbitMQ đang dùng.

**Cảnh báo theo phiên bản:** Đừng kết luận rằng “mọi `basic.nack(requeue=true)` chắc chắn tăng `delivery-count` và sẽ vượt giới hạn sau đúng năm lần” trong mọi RabbitMQ release. Cách tính `delivery-count` đã thay đổi giữa các phiên bản, đặc biệt RabbitMQ 4.3 điều chỉnh việc tính failure attempts. Khi kiểm thử poison message, phải kiểm tra version thực và hành vi bằng message headers/metrics.

**DLX không bảo đảm exactly-once:** Quorum queue có thể dùng cơ chế dead-letter mặc định hoặc cấu hình at-least-once dead-lettering tùy policy; cơ chế mặc định không nên được coi là bảo đảm mất mát bằng 0 khi DLX target không sẵn sàng. Nếu cần tăng độ tin cậy DLX, phải thiết kế riêng `dead-letter-strategy`, overflow/at-least-once semantics và kiểm chứng broker version, dung lượng DLQ và failure mode.

**Tối ưu chính sách:** Không dùng `pattern: ".*"` trên production nếu chỉ muốn điều khiển một queue. Xác minh policy không ảnh hưởng những queue có SLA khác. RabbitMQ user policy và operator policy có quy tắc kết hợp khác nhau; Topology Operator `Policy` CR **không** đồng nghĩa `OperatorPolicy` CR.

## 9. Manifest quyền: User và Permission không cần mật khẩu trong Git

Một user runtime chỉ cần:

- Publish vào exchange `orders.events`.
- Consume/ACK từ queue `orders.work`.
- **Không** cần sửa topology vì Operator đã tạo và quản lý.
- Không cần management tag `administrator`.

Từ góc độ RabbitMQ, quyền thường là regex `configure`, `write`, `read` trên **vhost**, không phải Kubernetes RBAC. Hai hệ thống quyền độc lập này cần cấu hình riêng.

### 9.1. Operator tạo credentials ngẫu nhiên

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: User
metadata:
  name: orders-app-user
  namespace: messaging-lab
spec:
  usernameFromMeta: true
  rabbitmqClusterReference:
    name: rabbit-lab
```

Với `usernameFromMeta: true`, tên user RabbitMQ sẽ là `orders-app-user` (bắt nguồn `metadata.name`), còn mật khẩu do Operator sinh ngẫu nhiên. Credentials được lưu trong Kubernetes Secret `orders-app-user-user-credentials` cùng namespace. Không cần viết password vào YAML hay copy credential vào git.

**Không tự sửa trực tiếp Secret tự sinh và kỳ vọng Operator luôn đồng bộ RabbitMQ**. Loại Secret do Operator tạo không có vòng rotation giống `importCredentialsSecret`. Khi cần rotation, dùng quy trình User/Secret được Operator hỗ trợ hoặc External Secrets/Vault theo phiên bản đang triển khai.

### 9.2. Cấp permission qua User reference

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Permission
metadata:
  name: orders-app-permission
  namespace: messaging-lab
spec:
  vhost: orders
  userReference:
    name: orders-app-user
  permissions:
    configure: "^$"
    write: "^orders\\.events$"
    read: "^orders\\.work$"
  rabbitmqClusterReference:
    name: rabbit-lab
```

`userReference.name` ở đây là **tên Kubernetes User CR**. Operator sẽ dùng tên RabbitMQ thực tương ứng; cách này hữu ích cả khi User được tạo bằng credentials ngẫu nhiên.

**Giải thích regex:**

- `configure: "^$"`: hầu như không cấp quyền tạo/sửa tài nguyên tên không rỗng. Không dùng `configure: ".*"` cho app không quản trị.
- `write: "^orders\\.events$"`: chỉ cho phép publish vào `orders.events`. Tùy các luồng alternate exchange/DLX, các quyền phục vụ **khai báo ban đầu** vẫn do tài khoản Operator quản lý.
- `read: "^orders\\.work$"`: chỉ cho phép consume từ `orders.work`. App không thể tự consume `orders.failed`.
- Permission là một **vhost-specific grant**. User không tự có quyền trên mọi vhost hoặc quản trị Kubernetes.

**Chú ý:** Ví dụ dùng **một user chung cho publisher và consumer** để lab ngắn gọn. Production thường tách `orders-publisher` (write only) và `orders-consumer` (read only), cấp đúng exchange/queue, tách secrets và audit theo service.

### 9.3. Secret tới Pod ứng dụng

Operator-generated Secret được mount hoặc tham chiếu từ Pod ở **cùng namespace** theo chính sách Kubernetes. Ví dụ phần `env` của Deployment Java (một đoạn cấu hình, không phải full Deployment):

```yaml
env:
  - name: SPRING_RABBITMQ_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-app-user-user-credentials
        key: username
  - name: SPRING_RABBITMQ_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-app-user-user-credentials
        key: password
```

Spring Boot ánh xạ các biến môi trường này vào `spring.rabbitmq.username` và `spring.rabbitmq.password`. Kubernetes Secret **chỉ được base64 encode khi lưu YAML**, không được mã hóa bí mật mặc định; cần bật etcd encryption at rest, RBAC, hạn chế log dumps, và xem xét secret injection/rotation của nền tảng.

Nếu đã sử dụng Secret Manager hoặc Vault, cân nhắc `importCredentialsSecret` với label bắt buộc ở bản Operator mới, kèm policy rotation và cách rollout Pod. Không trộn Secret tự sinh và Secret do hệ thống ngoài quản lý mà không có quy tắc nguồn sự thật.

## 10. Tạo manifest theo pha để tránh race condition

Trong lab, có thể dùng các manifest YAML ở mục 7–9, rồi apply theo pha:

```bash
# Giả định đã lưu các đoạn manifest vào file riêng ở repo LAB.
# Các lệnh dưới đây là ví dụ hướng dẫn, không tự tạo file.

kubectl apply -f infra/rabbitmq/base/vhost.yaml
kubectl -n messaging-lab wait \
  --for=condition=Ready vhosts.rabbitmq.com/orders-vhost \
  --timeout=180s

kubectl apply -f infra/rabbitmq/base/exchanges.yaml
kubectl apply -f infra/rabbitmq/base/queues.yaml

kubectl -n messaging-lab wait \
  --for=condition=Ready exchanges.rabbitmq.com/orders-events \
  --timeout=180s
kubectl -n messaging-lab wait \
  --for=condition=Ready queues.rabbitmq.com/orders-work \
  --timeout=180s

kubectl apply -f infra/rabbitmq/base/bindings.yaml
kubectl apply -f infra/rabbitmq/base/policies.yaml
kubectl apply -f infra/rabbitmq/base/users-and-permissions.yaml
```

Cần chờ thêm `orders-dlx`, `orders-failed`, `orders-dlx-binding`, `orders-work-binding`, `orders-work-retry-policy`, `orders-app-user` và `orders-app-permission` trước khi khởi chạy app. Các ví dụ dùng `condition=Ready` theo status của Topology Operator. Nếu version CRD không trả điều kiện như dự kiến, xem `kubectl get ... -o yaml` để dùng **điều kiện thật** thay vì gán kết quả thành công sai.

**Vì sao apply theo pha?** RabbitMQ Management API sẽ trả lỗi nếu binding được khai báo khi exchange/queue/vhost nguồn chưa tồn tại. Operator có thể retry sau đó; tuy nhiên CI nên phân biệt lỗi tạm thời với quyền sai, tên resource sai và lỗi không tương thích.

### 10.1. Đừng dùng `kubectl get` như bằng chứng queue sẵn sàng

```bash
# CR tồn tại ở Kubernetes.
kubectl -n messaging-lab get queues.rabbitmq.com orders-work

# Trạng thái reconcile và nguyên nhân lỗi.
kubectl -n messaging-lab describe queues.rabbitmq.com orders-work
kubectl -n messaging-lab get queues.rabbitmq.com orders-work -o yaml

# Khi có quyền, xem tài nguyên RabbitMQ thật bằng UI/API/CLI.
# Ví dụ CLI này phải chạy trên RabbitMQ node test:
rabbitmqctl list_queues -p orders name type durable messages_ready messages_unacknowledged
```

Kết quả mong muốn là CR `Ready=True` **và** RabbitMQ có queue `orders.work` kiểu quorum trong vhost `orders`; sau đó mới chạy kiểm thử publish/consume.

### 10.2. Pipeline GitOps nên có những gate nào?

1. CRD/operator version và Kubernetes API compatibility hợp lệ.
2. Manifest được review và validate schema (server-side dry-run khi webhook hoạt động).
3. Secret references tồn tại và có quyền đọc đúng namespace.
4. Không có thay đổi destructive/immutable queue type, vhost, tên queue hoặc clusterRef.
5. Apply vhost, exchange/queue trước; chờ condition Ready.
6. Apply binding/policy/user/permission; chờ Ready.
7. Smoke test AMQP bằng user ứng dụng, producer confirms và consumer ACK.
8. Theo dõi lag, Ready/Unacked, DLQ, alarms, log Operator và rollback nếu SLO không đạt.
9. Lưu artifact Git commit, target cluster, version Operator và kết quả check.

## 11. Kiểm tra định tuyến end-to-end sau khi CR Ready

### 11.1. Spring Boot chỉ publish và consume, không quản lý topology

Trong môi trường có Topology Operator là chủ sở hữu exchange/queue, không để từng replica Java cố declare lại những resource đó với thuộc tính khác.

Ví dụ `application.yml` cho Spring Boot 3.5 (đổi host, vhost, credentials/TLS theo môi trường):

```yaml
spring:
  rabbitmq:
    host: rabbit-lab.messaging-lab.svc.cluster.local
    port: 5672
    virtual-host: orders
    dynamic: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
```

- `spring.rabbitmq.dynamic: false` **ngăn Spring Boot tự tạo `AmqpAdmin` bean** trong cấu hình auto-configuration thông thường; điều này giúp loại bỏ automatic declaration mặc định của `RabbitAdmin`.
- Nếu ứng dụng tự tạo `RabbitAdmin` bean hoặc gọi Java client `queueDeclare`, vẫn có thể phát sinh tác động. Phải review cả code, không chỉ YAML.
- Nếu broker lab dùng TLS, đổi sang port 5671, cấu hình certificate trust/hostname verification và network policy phù hợp; không coi `5672` plaintext là cấu hình production.
- Tên Kubernetes Service có thể khác ví dụ; kiểm tra `kubectl get svc -n messaging-lab`.

### 11.2. Producer Spring AMQP

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData sendCreated(String orderId) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData data = new CorrelationData(eventId);

        template.convertAndSend(
            "orders.events",
            "orders.created",
            "eventId=" + eventId + ";orderId=" + orderId,
            message -> {
                message.getMessageProperties().setMessageId(eventId);
                message.getMessageProperties().setDeliveryMode(
                    org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT);
                return message;
            },
            data
        );

        // Caller phải chờ/nhận future và xử lý NACK, returned, timeout.
        return data;
    }
}
```

Đây là ví dụ **gửi message** để minh họa topology. Trong production cần xử lý kết quả `CorrelationData.getFuture()`, `getReturned()` và retry/outbox khi confirm mơ hồ. `convertAndSend` trả về bình thường **không** chứng minh consumer đã xử lý thành công.

### 11.3. Consumer Spring AMQP

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    private final OrderService service;

    public OrderWorker(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void consume(String payload) {
        // Service ứng dụng phải parse schema và lưu eventId để idempotent.
        service.commitOrderIdempotently(payload);
        // acknowledge-mode=AUTO: container ACK khi method kết thúc thành công.
    }
}
```

`OrderService` là service do ứng dụng tự cài đặt, không phải class có sẵn của RabbitMQ. ACK cần **sau** khi business transaction đã commit. Nếu DB commit rồi ACK mất trong network failure, event có thể được redeliver; consumer cần idempotency.

### 11.4. Một phép thử chức năng đúng kỳ vọng

1. Xác minh tất cả CR đã `Ready=True` và broker có topology đúng.
2. Kết nối bằng `orders-app-user` tại vhost `orders`.
3. Publish event `orders.created` có `eventId` duy nhất và persistent delivery.
4. Chờ publisher confirm ACK, kiểm tra không có mandatory return.
5. Đọc queue `orders.work` bằng consumer được kiểm soát, hoàn tất nghiệp vụ và ACK.
6. Publish key `orders.unknown`; nếu không binding, kiểm tra returned/unroutable khi `mandatory=true`.
7. Kiểm tra quyền: account runtime không có quyền declare exchange/queue hoặc đọc `orders.failed`.
8. Quan sát queue Ready/Unacked và dead-letter khi có lỗi **trên lab**.

**Không dùng Management API `GET messages` hoặc `basic.get` vào queue production chỉ để “nhìn thử” payload**, vì các thao tác này có thể tiêu thụ message. Dùng metrics/tracing hoặc queue test riêng.

## 12. Schema và policy: những thay đổi không nên apply trực tiếp

Không phải mọi thay đổi YAML đều cập nhật được trên broker đang hoạt động.

| Thay đổi | Mức an toàn / cách xử lý |
| --- | --- |
| Sửa annotation/label CR | Thường an toàn, có thể kích hoạt reconcile |
| Sửa policy `delivery-limit`/DLX | Có thể tác động message đang xử lý; kiểm thử trước và theo dõi DLQ |
| Đổi binding routing key | Có thể làm message mới route khác ngay khi hiệu lực; rollout có kiểm soát |
| Đổi `Queue.spec.name` | **Bị webhook chặn** do trường bất biến; cần queue mới/migration |
| Đổi `Queue.spec.vhost` | **Bị webhook chặn**; vhost là ranh giới tài nguyên |
| Đổi `rabbitmqClusterReference` | **Bị chặn** đối với nhiều CR; không coi là thao tác chuyển dữ liệu |
| Đổi classic → quorum bằng sửa Queue CR | Không thể kỳ vọng in-place migration; queue type không đổi theo cách này |
| Đổi exchange type direct → topic cùng tên | RabbitMQ có thể báo `PRECONDITION_FAILED`; phải có kế hoạch cutover |
| Đổi owner từ app auto-declare sang Operator | Cần kiểm tra trùng tên/type/arguments và tắt declare cũ |
| Xóa CR Queue/Vhost | Có thể **xóa queue/vhost cùng dữ liệu** tùy `deletionPolicy` |

### 12.1. Immutable field và validating webhook

RabbitMQ Messaging Topology Operator dùng admission webhook để chặn một số cập nhật không hợp lệ. Ví dụ `Queue.spec.name`, `spec.vhost` và `spec.rabbitmqClusterReference` không được đổi trực tiếp; thao tác `kubectl apply` sẽ bị từ chối.

**Ngay cả khi webhook cho phép thay đổi một trường, RabbitMQ API vẫn có thể từ chối do thuộc tính không tương thích hoặc tài nguyên đang sử dụng.** Phải kiểm tra cả server-side validation, status condition và broker state.

### 12.2. Quy trình thay queue type không mất dữ liệu

Ví dụ `orders.work` đang là classic và cần chuyển sang quorum:

1. **Không sửa `type` của queue cùng tên** rồi kỳ vọng in-place conversion.
2. Tạo queue mới `orders.work.v2` kiểu quorum trong cùng vhost/cluster; dùng CR mới.
3. Chuẩn bị binding mới, producer routing cutover và chiến lược chuyển message/backlog (Shovel hoặc ứng dụng migration được kiểm chứng).
4. Đảm bảo message ID ổn định; consumer mới xử lý duplicate idempotent.
5. Giám sát unacked/backlog trên queue cũ, queue mới và DLQ; đánh giá thời điểm ngắt consumer cũ.
6. Chỉ khi dữ liệu đã được chuyển/xử lý theo hợp đồng mới xem xét gỡ CR cũ, kèm backup/retention policy.
7. Xác minh end-to-end SLO sau cutover và khả năng rollback.

**Shovel** để chuyển message không đồng nghĩa transaction xuyên hai queue. Publisher confirms, consumer ACK, retry và reconciliation vẫn cần được kiểm tra. Đừng xóa CR queue cũ chỉ vì `kubectl get queues` đã có queue mới.

## 13. Cross-namespace: topology ở namespace ứng dụng

Giả sử nhóm hạ tầng triển khai `RabbitmqCluster rabbit-prod` trong namespace `rabbitmq-system`, còn nhóm Orders muốn quản lý topology ở namespace `orders-team`.

Mặc định, Topology Operator chỉ cho phép một topology CR thao tác với `RabbitmqCluster` **cùng namespace**. Cross-namespace yêu cầu:

1. Chủ RabbitmqCluster cấp allowlist qua annotation.
2. Mỗi CR chỉ rõ `spec.rabbitmqClusterReference.namespace`.

### 13.1. Allowlist do chủ cluster quản lý

Ví dụ **đoạn manifest minh họa** của RabbitmqCluster, không được apply đè lên cluster đang chạy nếu chưa review toàn bộ spec:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: rabbit-prod
  namespace: rabbitmq-system
  annotations:
    rabbitmq.com/topology-allowed-namespaces: "orders-team"
spec:
  replicas: 3
  # Production cần resources, persistence, affinity, TLS...
```

`rabbitmq.com/topology-allowed-namespaces` nhận danh sách namespace phân tách bằng dấu phẩy, không có khoảng trắng. Giá trị `"*"` cho phép mọi namespace và **không phù hợp** mặc định ở môi trường multi-tenant.

### 13.2. Queue nằm trong namespace ứng dụng, broker vẫn ở namespace khác

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-team-work
  namespace: orders-team
spec:
  name: orders.work
  vhost: orders
  type: quorum
  durable: true
  rabbitmqClusterReference:
    name: rabbit-prod
    namespace: rabbitmq-system
```

CR `Queue` nằm ở namespace `orders-team`, nhưng queue thực vẫn thuộc **vhost `orders` của RabbitMQ cluster `rabbit-prod`**. Namespace ứng dụng không tạo một RabbitMQ cluster hay queue độc lập.

**Ba loại quyền độc lập:**

- **Kubernetes RBAC:** ai được tạo/sửa/xóa Topology CR trong namespace?
- **RabbitMQ permissions:** runtime AMQP user được publish/consume trên vhost nào?
- **RabbitmqCluster allowlist:** namespace nào được Operator cho phép tham chiếu tới cluster?

Không dùng một loại thay thế loại khác. Developer có quyền `delete Queue` CR có thể gây xóa queue thật tùy `deletionPolicy`, vì vậy quyền xóa CR phải được quản lý như quyền thao tác dữ liệu.

### 13.3. Trùng ownership giữa namespace có thể phá dữ liệu

Nếu `team-a` và `team-b` cùng quản lý hai CR khác tên K8s nhưng đều trỏ tới `orders.work` ở **cùng cluster và vhost**, các CR khác nhau vẫn đại diện **một queue RabbitMQ thật**. Xóa CR của team-a có thể xóa queue mà team-b nghĩ mình quản lý.

**Quy tắc:** Mỗi bộ khóa `(cluster, vhost, RabbitMQ resource type, RabbitMQ name)` chỉ có **một manifest owner**. Thiết lập conventions, review và admission policy ở tầng tổ chức để tránh cạnh tranh.

## 14. Broker không do Cluster Operator tạo: connectionSecret

Topology Operator có thể quản lý RabbitMQ broker/cluster không được tạo bởi Cluster Operator thông qua một `connectionSecret` trong các phiên bản hỗ trợ.

Secret cho kết nối quản trị phải cung cấp:

- `username` và `password` có đủ quyền quản lý topology.
- `uri` là **Management HTTP API URL**, ví dụ `https://rabbit-admin.internal.example:15671`, không phải `amqp://broker:5672`.
- Label `rabbitmq.com/topology-operator: "true"` khi Secret được Custom Resource tham chiếu trong các phiên bản yêu cầu (từ 1.20).
- TLS CA/hostname trust và namespace access phù hợp.

Ví dụ **khung minh họa Secret** (giá trị password chưa phải secret thật; không commit mật khẩu production):

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: rabbitmgmt-credentials
  namespace: messaging-lab
  labels:
    rabbitmq.com/topology-operator: "true"
type: Opaque
stringData:
  username: REPLACE_WITH_SECRET_PROVIDER
  password: REPLACE_WITH_SECRET_PROVIDER
  uri: https://rabbit-admin.internal.example:15671
```

Sử dụng External Secrets/Vault/SOPS/Sealed Secrets hoặc secret management đã được phê duyệt thay vì lưu mật khẩu vào Git. Những chuỗi `REPLACE_...` là placeholder không thể đăng nhập được.

CR tham chiếu:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: ext-orders-queue
  namespace: messaging-lab
spec:
  name: ext.orders.work
  vhost: orders
  type: quorum
  durable: true
  rabbitmqClusterReference:
    connectionSecret:
      name: rabbitmgmt-credentials
```

**Không** khai báo đồng thời `rabbitmqClusterReference.name` và `connectionSecret` cho một CR. Cross-namespace Secret có điều kiện allowlist riêng; Secret cùng namespace là cách đơn giản và an toàn hơn khi lab.

**Giới hạn:** Topology Operator quản lý exchange/queue/vhost trên broker ngoài Kubernetes **không có nghĩa** nó quản lý Pod, PVC, CPU/RAM/disk, queue quorum placement hay HA của broker đó.

## 15. GitOps, drift và nguồn sự thật

```mermaid
flowchart LR
    Repo["Git: reviewed desired topology"] --> CD["GitOps controller"]
    CD --> K["Kubernetes topology CRs"]
    K --> Operator["Messaging Topology Operator"]
    Operator -->|"Management API"| Broker["RabbitMQ topology"]
    Broker -. "status/metrics" .-> Monitor["Monitoring / smoke tests"]
```

GitOps giữ **Kubernetes CR** theo repo; Topology Operator giữ **RabbitMQ topology** theo CR. Hai vòng reconcile có trách nhiệm khác nhau.

Nếu ai đó sửa policy trực tiếp qua RabbitMQ Management UI, broker có thể khác trạng thái khai báo trong một khoảng thời gian. Theo tài liệu, Topology Operator mặc định reconcile theo **events** của CR; có thể bật `SYNC_PERIOD` theo bản Operator hỗ trợ, nhưng không được ngầm tin rằng sửa tay ở broker sẽ bị đảo ngược ngay lập tức.

Ví dụ một phần cấu hình **Deployment Topology Operator**, không phải trường của Queue CR:

```yaml
env:
  - name: SYNC_PERIOD
    value: 5m
```

`5m` chỉ là ví dụ. Periodic reconciliation của hàng nghìn CR có thể gây nhiều request Management API; lựa chọn dựa trên yêu cầu drift SLO và tài nguyên của Operator.

**Reconcile không phải khôi phục dữ liệu:** Nếu queue đã bị xóa ở RabbitMQ, Operator có thể tạo lại queue cùng tên nhưng **không khôi phục các message cũ**.

### 15.1. Pull request GitOps phải kiểm tra gì?

| Thay đổi | Rủi ro |
| --- | --- |
| Đổi `spec.name`/`vhost`/clusterRef | Trường bất biến, sai ownership, tạo queue mới |
| Đổi queue type hoặc exchange type | Không thể bảo đảm update in-place |
| Đổi policy pattern/priority | Áp nhầm TTL/DLX/delivery limit cho queue khác |
| Đổi User/Permission regex | Tăng quyền publish/consume vô tình |
| Đổi cross-namespace allowlist | Mở quyền quản trị topology ngoài dự kiến |
| Xóa file YAML hoặc Helm release | GitOps prune có thể xóa CR rồi xóa tài nguyên RabbitMQ |
| Đổi `deletionPolicy` | Quyết định còn hay mất queue/vhost khi CR bị xóa |
| Đổi TLS/Secret reference | Operator mất khả năng kết nối Management API |
| Đổi version CRD/API | Manifest mới không được webhook/Operator cũ hỗ trợ |

**Không triển khai tự động bằng cách prune queue/Vhost CR như một ConfigMap vô trạng thái.** Khi delete/rename resource, cần phê duyệt dữ liệu và runbook cutover.

## 16. Xóa CR có thể xóa queue thật: finalizer và deletionPolicy

Topology Operator sử dụng **Kubernetes finalizer** để đồng bộ xóa tài nguyên RabbitMQ khi Custom Resource bị xóa. Mặc định, xóa CR có thể làm **xóa tài nguyên thật**, bao gồm queue và những message còn trong queue.

Từ Messaging Topology Operator **1.17**, có thể dùng `spec.deletionPolicy` cho `Queue`, `Vhost`, `Federation` và `Shovel`:

| Giá trị | Hành vi | Lưu ý |
| --- | --- | --- |
| `delete` (mặc định) | Xóa resource RabbitMQ tương ứng khi CR bị xóa | Queue mất message; vhost deletion có thể xóa mọi tài nguyên thuộc vhost |
| `retain` | Giữ resource RabbitMQ, chỉ bỏ CR quản lý | Resource bị **orphan**, không còn được GitOps/CR cũ quản lý |

**Không giả định `deletionPolicy` có trên mọi kind**, ví dụ `Exchange`, `Binding`, `Policy`, `Permission`; tra đúng schema/version.

### 16.1. Retain queue không cứu được khi vhost bị xóa

Nếu Queue đặt `deletionPolicy: retain` nhưng Vhost `orders` bị xóa, RabbitMQ sẽ xóa **các tài nguyên bên trong vhost**. Queue retention ở CR khác không thể giữ message khi vhost thực đã biến mất. Vì vậy manifest lab đặt `retain` cho cả Vhost và Queue.

`retain` không thay thế backup, immutable object protection hay RabbitMQ permissions; người có quyền quản trị broker vẫn có thể xóa queue.

### 16.2. Quy trình decommission an toàn

1. Xác định ownership, producer/consumer và queue/DLQ còn liên quan.
2. Ngừng message mới hoặc cutover routing sang queue mới theo kế hoạch.
3. Đo Ready, Unacked, pending confirms, DLQ, event IDs và business completion.
4. Giữ backup/retention phù hợp RPO/RTO; chọn `retain` nếu muốn giữ object sau khi gỡ CR.
5. Phê duyệt riêng thao tác `kubectl delete`, Helm uninstall hoặc GitOps prune.
6. Dọn binding/policy/consumers theo thứ tự; không tháo DLX trước khi xử lý message lỗi.
7. Xóa CR chỉ khi hiểu chính xác semantics của từng kind trong Operator version đang dùng.
8. Xác minh broker state và kiểm kê orphan sau khi thao tác.

### 16.3. Không xóa finalizer thủ công để “sửa kẹt”

Nếu CR `Terminating`, Operator có thể đang mất liên lạc broker, thiếu credentials hoặc không cleanup được. Đừng tự bỏ finalizer chỉ để Kubernetes xóa CR. Điều đó có thể để lại resource thật ngoài quản lý hoặc làm sai quy trình retention. Điều tra log/status và dùng quy trình break-glass có phê duyệt khi thực sự cần.

## 17. Chẩn đoán Ready=False, lỗi webhook và quyền

### 17.1. Lệnh điều tra theo từng lớp

```bash
# Kubernetes CR được chấp nhận, status và events thế nào?
kubectl -n messaging-lab get queues.rabbitmq.com orders-work -o yaml
kubectl -n messaging-lab describe queues.rabbitmq.com orders-work

# Operator controller có hoạt động/reconcile lỗi không?
kubectl -n rabbitmq-system get deploy messaging-topology-operator
kubectl -n rabbitmq-system logs \
  -l app.kubernetes.io/name=messaging-topology-operator --tail=200

# RabbitMQ cluster/Service có hoạt động?
kubectl -n messaging-lab get rabbitmqcluster rabbit-lab
kubectl -n messaging-lab get svc
```

Selector log trên là ví dụ từ hướng dẫn chính thức; nếu không chọn được Pod, hãy kiểm tra label thật của Operator deployment theo phiên bản đang cài.

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| `no matches for kind Queue` | CRD chưa cài, apiVersion sai, Operator không có | `kubectl get crds`, release compatibility |
| Webhook timeout khi apply | Webhook Service/certificate/network lỗi | cert-manager, webhook config, API connectivity |
| `Ready=False`, HTTP 401/403 | Operator credentials sai hoặc thiếu quyền trong RabbitMQ | Cluster default-user secret, Operator logs |
| `Ready=False`, 404 vhost | Vhost chưa Ready hoặc `spec.vhost` sai | Vhost CR, namespace, RabbitMQ API |
| Binding error “exchange not found” | Exchange chưa Ready hoặc `source` dùng tên CR thay vì tên RabbitMQ | `Exchange.spec.name` và phase ordering |
| Permission error “user not found” | User CR chưa Ready, `userReference` sai | User status, generated credential secret |
| Cross-namespace bị từ chối | Thiếu annotation allowlist hoặc thiếu namespace | ClusterRef, annotation và namespace |
| Secret missing/unlabeled | Secret tham chiếu không có label bắt buộc phiên bản mới | Name/namespace/`rabbitmq.com/topology-operator` |
| `x509 unknown authority` | Operator không trust CA hoặc SAN/hostname sai | CA trust, TLS certificate, connection URI |
| `PRECONDITION_FAILED` | Queue/exchange thực tồn tại nhưng type/durable/arguments khác | So broker topology thực tế |
| CR Ready nhưng app báo `ACCESS_REFUSED` | Runtime user thiếu RabbitMQ permission/vhost | User/Permission CR và app config |
| CR Ready nhưng quorum queue không hoạt động | Node/replica/leader mất đa số | Quorum health, cluster status |
| CR stuck `Terminating` | Finalizer không thể liên lạc/cleanup broker | Operator logs; đừng bỏ finalizer tùy tiện |
| UI sửa policy nhưng chưa bị đưa về CR | Reconcile mặc định event-driven | Cấu hình `SYNC_PERIOD` khi cần |

**Phân biệt 403 của hai hệ thống:** Kubernetes API trả Forbidden khi tạo CR thường là Kubernetes RBAC; RabbitMQ Management API trả HTTP 403 trong log Operator là quyền RabbitMQ. Cùng mã lỗi nhưng chủ thể và cách sửa khác nhau.

### 17.2. Ready không thay thế smoke test nghiệp vụ

`Ready=True` có nghĩa Operator đã reconcile topology CR thành công; nó **không** chứng minh:

- Quorum queue đã có đa số replica hoặc leader xử lý được.
- Publisher nhận confirms, returns hợp lệ hoặc không bị memory/disk alarm.
- Consumer có đang đăng ký, ACK sau database commit hoặc xử lý idempotent.
- DLQ nhận message lỗi không mất/trùng trong tình huống mất network.
- Application Pod đã nhận đúng secret/vhost hoặc đạt p95/p99 latency.

**Go-live cần hai tầng:** Topology CR đã Ready **và** message flow end-to-end được smoke test bằng user ứng dụng thực với producer confirms, consumer ACK và business receipt.

## 18. CRD nâng cao: Federation, Shovel, OperatorPolicy, TopicPermission

Messaging Topology Operator còn hỗ trợ các nguồn lực nâng cao theo phiên bản. Đừng bật tất cả trong một deployment chỉ để “dự phòng”.

| Kind | Mục đích | Điều kiện quan trọng |
| --- | --- | --- |
| `Federation` | Upstream nối hai broker/cluster độc lập | Có plugin Federation; URI secret; cần **Policy** để liên kết thực sự hoạt động |
| `Shovel` | Consume ở nguồn, republish tới đích | Có Shovel plugin; URI secret; xử lý duplicates/retry/migration |
| `OperatorPolicy` | Broker operator đặt guardrails lên tài nguyên | Không chấp nhận mọi definition key như Policy thường |
| `TopicPermission` | Giới hạn routing key đối với topic exchange | Không thay thế vhost permission cơ bản |
| `SuperStream` nếu CRD hỗ trợ | Super stream phân vùng | Phiên bản CRD có thể `v1alpha1`; cần tính năng stream tương ứng |
| `SchemaReplication` nếu release hỗ trợ | Đồng bộ cấu hình/schema theo nguồn | Cần plugin, secret và cơ chế xác thực phù hợp |

### 18.1. Federation upstream CR chưa tự chuyển message

Ví dụ cấu trúc cho **lab khác** đã bật plugin Federation và tạo Secret `fed-upstream-uri` chứa key `uri` với URI AMQP upstream, đã gắn label `rabbitmq.com/topology-operator: "true"`:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Federation
metadata:
  name: orders-fed-upstream
  namespace: messaging-lab
spec:
  name: orders-origin
  vhost: orders
  uriSecret:
    name: fed-upstream-uri
  ackMode: on-confirm
  rabbitmqClusterReference:
    name: rabbit-lab
---
apiVersion: rabbitmq.com/v1beta1
kind: Policy
metadata:
  name: orders-fed-policy
  namespace: messaging-lab
spec:
  name: orders-fed-policy
  vhost: orders
  pattern: "^orders\\.events$"
  applyTo: exchanges
  definition:
    federation-upstream: orders-origin
  rabbitmqClusterReference:
    name: rabbit-lab
```

`Federation` tạo upstream runtime parameter, còn `Policy` chọn exchange để thực sự federate. Chỉ tạo `Federation` chưa chuyển bất kỳ event nào. **Không áp dụng ví dụ này lên broker lab ở mục 7 nếu chưa có broker upstream và Secret/tài khoản/permissions phù hợp.**

Federation dùng AMQP giữa broker độc lập, có thể vượt region hoặc biên tin cậy. Vì thế cần TLS, data residency policy, giới hạn mạng, backpressure và theo dõi link/buffer. Exchange federation không tự phát lại mọi message đã publish trước khi binding/link tồn tại.

### 18.2. Shovel dùng cho migration có kiểm soát

Shovel có thể chuyển message từ classic queue sang quorum queue, hoặc giữa hai broker. Nó consume từ queue nguồn, republish tới queue/exchange đích và xác nhận theo mode được cấu hình.

**Không tự cho rằng Shovel tạo transaction exactly-once xuyên broker.** Trong network failure, cần xử lý khả năng duplicate/loss, publisher confirms, consumer ACK, số lượng message trước/sau, backlog, event IDs và drain. Khi đổi queue type, producer routing cutover và consumer idempotency là phần bắt buộc của runbook.

### 18.3. Regular Policy và OperatorPolicy không giống nhau

RabbitMQ `Policy` do ứng dụng/đội quản lý chọn có thể chứa nhiều optional arguments. `OperatorPolicy` là lớp guardrail broker admin, chỉ hỗ trợ một số policy keys và có quy tắc kết hợp/giới hạn theo loại queue.

Không sao chép `definition` của Policy CR sang OperatorPolicy CR rồi kỳ vọng mọi key được hỗ trợ. Phải đọc schema RabbitMQ version, review effective policy trên broker và đo ảnh hưởng đến overflow/TTL/retention trước khi apply.

## 19. Tám bài thực hành có tiêu chí nghiệm thu

> **Giới hạn an toàn:** Chỉ thực hiện trên Kubernetes/RabbitMQ lab do bạn sở hữu. Không xóa queue, thay policy, bật federation/shovel, thử lỗi mạng hoặc GitOps prune trên broker production hay môi trường chia sẻ.

### Bài A — Nhận diện CRD, cluster và vhost

1. Chạy `kubectl get crds` và xác minh các CRD `queues.rabbitmq.com`, `exchanges.rabbitmq.com`, `bindings.rabbitmq.com`.
2. Kiểm tra `RabbitmqCluster rabbit-lab` đang hoạt động trong `messaging-lab`.
3. Dùng `kubectl explain queue.spec` và `kubectl explain exchange.spec` để kiểm tra schema thực.
4. Đọc một manifest và phân biệt `metadata.name`, `spec.name`, `spec.vhost`.
5. Xác định ai quản lý Pod/PVC, ai quản lý queue/exchange và ai publish/consume.

**Đạt:** Không đồng nhất Kubernetes namespace, RabbitMQ vhost và RabbitmqCluster.

### Bài B — Vhost, quorum queues và policy

1. Apply `Vhost orders` trong lab, chờ `Ready=True`.
2. Apply hai queue `orders.work` và `orders.failed` kiểu quorum.
3. Xác nhận queue type thật trong RabbitMQ, không chỉ `kubectl get`.
4. Apply `Policy orders-work-retry`, kiểm tra effective policy.
5. Quan sát quorum replica/leader health trong môi trường test.

**Đạt:** Resource tồn tại trên RabbitMQ, queue type đúng và policy chỉ match queue mong muốn.

### Bài C — Binding và routing theo topic

1. Apply `Exchange orders.events` và `Exchange orders.dlx`.
2. Apply bindings theo mục 8, chờ các CR Ready.
3. Publish `orders.created` với message ID duy nhất và `mandatory=true`.
4. Xác nhận `orders.work` nhận message, consumer ACK sau xử lý.
5. Publish `orders.unknown`; quan sát publisher return nếu không route được.

**Đạt:** Phân biệt `Binding.source/destination` là tên RabbitMQ thật và hiểu behavior của topic/fanout.

### Bài D — User/Permission least privilege

1. Apply `User orders-app-user` với `usernameFromMeta: true`.
2. Kiểm tra Secret `orders-app-user-user-credentials` **tồn tại**, không in mật khẩu vào log.
3. Apply `Permission` dùng `userReference`.
4. Kết nối bằng account lab, publish `orders.created` và consume `orders.work`.
5. Thử declare queue mới hoặc consume `orders.failed` bằng account đó và kỳ vọng bị từ chối.
6. Đối chiếu quyền RabbitMQ với quyền Kubernetes RBAC.

**Đạt:** Runtime app chỉ có quyền cần thiết; Operator là chủ sở hữu topology.

### Bài E — Trình tự deploy và Ready gates

1. Lưu các manifest thành những file trong repo lab.
2. Server-side dry-run trên cluster có CRDs/webhooks phù hợp.
3. Apply Vhost trước, đợi Ready; sau đó Queue/Exchange.
4. Apply Binding/Policy/User/Permission và đợi Ready.
5. Chạy AMQP smoke test thực; không chỉ dựa vào exit code của `kubectl apply`.

**Đạt:** Pipeline chặn deploy ứng dụng nếu một CR không Ready hoặc smoke test message flow thất bại.

### Bài F — Cross-namespace bị từ chối rồi được cấp quyền

1. Tạo một namespace lab khác namespace `RabbitmqCluster`.
2. Apply Queue CR với `rabbitmqClusterReference.namespace` đúng nhưng chưa có allowlist.
3. Đọc status/error của Topology Operator.
4. Owner lab thêm namespace vào `rabbitmq.com/topology-allowed-namespaces`.
5. Cập nhật CR để kích hoạt reconcile nếu phiên bản/hành vi yêu cầu; chờ Ready.
6. Khôi phục allowlist lab sau bài test nếu không còn cần.

**Đạt:** Giải thích được ba lớp quyền Kubernetes RBAC, namespace allowlist và RabbitMQ permissions.

### Bài G — Immutable fields, retain và nguy cơ GitOps prune

1. Tạo Queue CR **mới, rỗng, chỉ dành cho test** có `deletionPolicy: retain`.
2. Thử thay `spec.name` qua `kubectl apply --dry-run=server` và ghi nhận validating webhook.
3. Kiểm tra broker state và số message trước bất cứ thao tác xóa nào.
4. Trong môi trường lab, gỡ CR đó, xác minh queue RabbitMQ được retain theo phiên bản đã cài.
5. Nhận diện orphan resource và trình bày cách nhận quản lý lại.
6. Không thử xóa vhost chứa data thật.

**Đạt:** Hiểu cách delete/retain/finalizer khác nhau, và vì sao retain không phải backup.

### Bài H — Điều tra Ready=False và viết report GitOps

1. Trong lab, khai báo một Binding trỏ tới exchange không tồn tại.
2. Xem CR status, Operator logs và RabbitMQ Management API error.
3. Sửa `source` đúng bằng tên exchange RabbitMQ, chờ reconcile.
4. Ghi lại commit/tag, Operator version, namespace, timestamps, lỗi và cách khắc phục.
5. Chạy publisher confirm + consumer ACK smoke test sau khi sửa.
6. Tạo report PASS/FAIL/PENDING cho từng gate của pipeline.

**Đạt:** Một người khác có thể chạy lại bài và xác minh CR lẫn luồng message.

## 20. Checklist trước khi bật GitOps cho topology production

- [ ] Cluster Operator và Topology Operator được pin phiên bản tương thích.
- [ ] Manifest đã review theo CRD schema thật, không lấy ví dụ `latest` làm nguồn deploy mặc định.
- [ ] Một resource RabbitMQ thật chỉ có **một manifest owner**.
- [ ] Phân biệt Kubernetes namespace, RabbitMQ vhost và ClusterRef.
- [ ] RBAC được giới hạn; developer không mặc định có quyền xóa mọi Queue/Vhost CR.
- [ ] Cross-namespace allowlist chỉ mở cho namespace cần thiết.
- [ ] Operator chỉ truy cập Management API qua mạng/TLS được cho phép.
- [ ] Secret references có label bắt buộc, passwords không nằm trong Git/log.
- [ ] Runtime app có read/write tối thiểu, không có quyền admin/declare nếu không cần.
- [ ] Vhost/Queue/Exchange được Ready trước Binding/Policy/Permission.
- [ ] Queue type, replica health, PVC/disk budget và quorum availability đã được xác minh.
- [ ] Policy regex/priority được kiểm tra với mọi queue trong vhost.
- [ ] DLX, DLQ, retry/delivery limit và khả năng duplicate/loss đã được thử.
- [ ] Spring Boot `dynamic=false` nếu Topology Operator là chủ sở hữu resource; code không còn declaration mâu thuẫn.
- [ ] App dùng publisher confirms/returns, consumer ACK, idempotency/outbox theo SLO.
- [ ] `deletionPolicy` được phê duyệt cho queue/vhost; Helm uninstall/GitOps prune không mặc định an toàn.
- [ ] Các thay đổi type/name/vhost/clusterRef bất biến có migration plan.
- [ ] Có runbook cho Finalizer stuck, broker unreachable, credential rotation, rollback và orphan cleanup.
- [ ] Có monitor cho Operator reconciliation errors và RabbitMQ message/cluster health.
- [ ] Go-live chỉ khi CR status Ready **và** smoke test AMQP end-to-end đạt.
- [ ] Có audit log, repository commit, owner và phương án khôi phục dữ liệu theo RPO/RTO.

## 21. Câu hỏi tự kiểm tra

1. RabbitMQ Cluster Operator và Messaging Topology Operator quản lý khác nhau thế nào?
2. Tại sao `Queue` CR không trực tiếp chứa message?
3. `metadata.name` và `spec.name` trong Queue manifest khác nhau thế nào?
4. Kubernetes namespace có đồng nghĩa với RabbitMQ vhost không?
5. Topology Operator dùng AMQP hay Management HTTP API để tạo resources?
6. Vì sao `kubectl apply` exit code 0 chưa bảo đảm broker có queue?
7. `Ready=True` có bảo đảm quorum queue đã có đa số replica không?
8. Vì sao `Binding.spec.source` phải là tên exchange thực?
9. Quorum queue `type` có đổi in-place từ classic được không?
10. Tại sao nên đặt nhiều optional queue settings bằng `Policy` thay vì hardcode `arguments`?
11. Regex `'^orders\.work$'` khác `'^orders.work$'` ra sao?
12. `Policy.applyTo: queues` có tác động lên exchange không?
13. Tại sao broker vẫn có thể mất message khi dead-letter target lỗi?
14. Tại sao behavior `delivery-limit` cần kiểm tra theo RabbitMQ version?
15. User `usernameFromMeta: true` tạo credentials như thế nào?
16. `Permission.userReference.name` trỏ tới K8s CR hay RabbitMQ username?
17. Vì sao account app không cần `configure: ".*"`?
18. Tại sao nên tách user publisher và consumer trong production?
19. Generated Secret có giống `importCredentialsSecret` về rotation không?
20. Từ Topology Operator 1.20, secrets tham chiếu phải có label nào?
21. Cross-namespace cần annotation allowlist và `rabbitmqClusterReference.namespace` gì?
22. Vì sao hai Queue CR khác namespace có thể cùng trỏ tới một queue RabbitMQ?
23. `connectionSecret.uri` dùng Management API port hay AMQP port?
24. Reconciliation theo event khác periodic `SYNC_PERIOD` thế nào?
25. Vì sao Operator tạo lại queue không đồng nghĩa khôi phục các message đã mất?
26. Điều gì xảy ra nếu GitOps prune Queue CR mặc định?
27. `deletionPolicy: retain` được hỗ trợ cho kind nào từ 1.17?
28. Tại sao retain Queue không giữ được data nếu Vhost bị xóa?
29. Vì sao không nên xóa finalizer thủ công khi không rõ trạng thái broker?
30. Một 403 từ Kubernetes API khác với 403 từ RabbitMQ Management API ra sao?
31. Nếu Binding báo exchange not found, kiểm tra những bước nào?
32. Tại sao Spring Boot có thể đặt `spring.rabbitmq.dynamic=false`?
33. Nếu app không tự declare queue, làm sao đảm bảo consumer không start quá sớm?
34. Publisher confirm ACK có chứng minh consumer đã commit DB không?
35. Federation CR đã tạo xong có tự liên kết mọi queue/exchange không? Vì sao?
36. Shovel có những rủi ro delivery/duplicate nào khi migration?
37. OperatorPolicy và Policy thường khác nhau về supported keys và precedence ra sao?
38. Những dấu hiệu nào phân biệt lỗi webhook TLS với credentials Management API?
39. Một deployment được đánh dấu PASS cần bằng chứng nào ngoài CR Ready?
40. Một chiến lược GitOps nhiều team phải tránh ownership trùng thế nào?

## 22. Tài liệu tham khảo

- [RabbitMQ — Kubernetes Operators Overview](https://www.rabbitmq.com/kubernetes/operator/operator-overview)
- [RabbitMQ — Installing Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/install-topology-operator)
- [RabbitMQ — Using Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/using-topology-operator)
- [RabbitMQ — Messaging Topology Operator Source and Examples](https://github.com/rabbitmq/messaging-topology-operator)
- [RabbitMQ — Messaging Topology Operator API Reference](https://github.com/rabbitmq/messaging-topology-operator/blob/main/docs/api/rabbitmq.com.ref.asciidoc)
- [RabbitMQ — Using RabbitMQ Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Application Properties: rabbitmq.dynamic](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring AMQP — Queue and Exchange Declaration](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Kubernetes — Custom Resources and CRDs](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Kubernetes — Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
