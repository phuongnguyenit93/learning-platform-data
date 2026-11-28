# Stateful workload, persistent volume và phân bố pod theo miền sự cố

Một ứng dụng web stateless có thể tạo lại Pod ở bất kỳ node Kubernetes nào mà không cần mang dữ liệu cũ theo. RabbitMQ khác: broker có **node identity**, metadata của cluster, trạng thái queue/stream, dữ liệu message bền vững và các thành viên Raft cần tái sử dụng dữ liệu hợp lệ sau restart. Nếu Kubernetes thay Pod RabbitMQ bằng Pod mới có **volume rỗng**, đó không phải một “reschedule bình thường” đối với RabbitMQ node chứa dữ liệu. Nếu cả ba Pod của cluster được đặt trong **cùng một Availability Zone (AZ)**, mất AZ đó có thể khiến quorum queue ngừng hoạt động dù trên sơ đồ có ba RabbitMQ nodes.

Bài thuộc chương **Triển khai** của module RabbitMQ, tập trung vào cách chọn **StatefulSet / RabbitMQ Cluster Operator**, **PersistentVolumeClaim (PVC) / PersistentVolume (PV) / StorageClass**, **pod anti-affinity / topology spread constraints**, và các quy trình vận hành nhằm phân bố RabbitMQ Pods qua miền sự cố (node, rack, AZ). Những quyết định này phải được hiểu cùng với exchange, queue, binding, routing, Java/Spring AMQP clients, publisher confirms, consumer ACK, retry/DLQ, quorum queue, giới hạn tải, bảo mật và cluster availability.

> **Nguyên tắc:** Kubernetes có thể giữ danh tính Pod và gắn lại volume; RabbitMQ có thể replicate queue data khi dùng quorum queue/stream; scheduler có thể trải Pods qua nhiều AZ. **Không một tính năng đơn lẻ nào trong ba thứ đó đảm bảo không mất dữ liệu và luôn sẵn sàng.** Phải kết hợp **đúng queue type**, **đa số Raft**, **PV phù hợp topology**, **lịch bảo trì an toàn** và **khả năng phục hồi đã được kiểm thử**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao RabbitMQ cần **stateful workload** thay vì triển khai ba replicas bằng Deployment thông thường.
2. Phân biệt **Pod restart**, **Pod recreation**, **Kubernetes node failure**, **storage failure**, **AZ outage** và **cluster-wide disaster**.
3. Mô tả nhiệm vụ của **StatefulSet**, stable Pod identity, headless Service, Pod ordinal và PVC riêng của từng RabbitMQ node.
4. Thiết kế StorageClass/PVC với `ReadWriteOnce`, `WaitForFirstConsumer`, volume topology, disk capacity/IOPS/latency và cơ chế restore.
5. Viết manifest `RabbitmqCluster` ba nodes dùng RabbitMQ Cluster Operator, resource requests/limits, persistence, pod anti-affinity và topology spread.
6. Tính **majority** của quorum queue, phân bố Pod/queue members qua ba AZ và phân tích trường hợp một AZ biến mất.
7. Phân biệt **Pod placement** với **quorum queue replica placement**: ba pods trải ba AZ chưa bảo đảm mọi quorum queue có member ở đủ ba AZ.
8. Cấu hình PodDisruptionBudget và bảo trì có nhận biết quorum; hiểu giới hạn của PDB trước sự cố bất ngờ.
9. Tránh deadlock do ordered Pod startup/readiness khi cluster dùng Khepri/Raft; biết ý nghĩa `podManagementPolicy: Parallel`.
10. Thực hiện kiểm tra/chaos drills có kiểm soát, phân biệt sự cố Pending PVC, Multi-Attach, disk full, OOM và thiếu quorum.

## 2. Stateless Deployment và stateful RabbitMQ khác nhau thế nào?

| Tiêu chí | HTTP service stateless | RabbitMQ broker node |
|---|---|---|
| Danh tính Pod | Thường có thể thay thế tự do | Node name/hostname và identity liên quan cluster membership |
| Lưu trữ | Có thể dùng `emptyDir`/không volume | Cần **persistent data volume** khi lưu message/queue/metadata |
| Khởi động từ data rỗng | Thường bình thường | Có thể bị xem là **node mới**, không tự nhận queue state cũ |
| Scale số replicas | Thường tăng/giảm tương đối độc lập | Phải xét cluster membership, queue replicas, quorum |
| Rolling restart | Dừng/start nhiều Pod có thể chịu được nếu app stateless | Mỗi lần dừng node phải kiểm tra **quorum-critical** |
| Pod placement | Ưu tiên phân tải | Phân tải **và** phân tách failure domain/Raft members |
| Mất một node | Request retry qua Pod khác | Clients reconnect; queue có hoạt động tùy replication/majority |
| Dữ liệu bền vững | Thường nằm ở database bên ngoài | Nằm trong queue/stream data trên disks của RabbitMQ nodes |

**Replica của StatefulSet không phải replica của từng message.** Ba Pod RabbitMQ không tự tạo ba bản message của **classic queue**. Muốn queue data replicated, cần **quorum queue** hoặc **stream/partitioned stream** với số member được cấu hình đúng.

### Luồng kết hợp giữa Kubernetes và RabbitMQ

```mermaid
flowchart TB
  CL["RabbitmqCluster CR\nreplicas: 3"] --> OP["RabbitMQ Cluster Operator"]
  OP --> SS["StatefulSet\nstable Pod identities"]
  SS --> P0["rabbitmq-server-0\nNode / AZ-a"]
  SS --> P1["rabbitmq-server-1\nNode / AZ-b"]
  SS --> P2["rabbitmq-server-2\nNode / AZ-c"]
  P0 --> V0["PVC-0 → PV in AZ-a"]
  P1 --> V1["PVC-1 → PV in AZ-b"]
  P2 --> V2["PVC-2 → PV in AZ-c"]
  P0 <-->|"Cluster membership, metadata"| P1
  P1 <-->|"Inter-node communication"| P2
  P2 <-->|"Inter-node communication"| P0
  Q["Quorum queue orders.q\n1 leader + 2 followers"] --> P0
  Q --> P1
  Q --> P2
```

Sơ đồ minh họa lý tưởng cho **một queue ba members**, không phải cam kết rằng operator luôn phân phối mọi queue đúng ba AZ. Điều này phải được **kiểm tra thực tế**.

## 3. Các miền sự cố: Pod, host, disk, AZ, region

**Failure domain** là phạm vi các thành phần có thể cùng ngừng hoạt động vì một sự cố chung. Việc scheduler đặt ba pods lên ba host nhưng cùng một rack/nguồn điện/AZ vẫn để lại rủi ro chung.

| Miền sự cố | Ví dụ | Cách giảm rủi ro |
|---|---|---|
| **Container/Pod** | Process crash, OOMKilled, liveness restart | StatefulSet, health checks hợp lý, memory sizing |
| **Host/Kubernetes node** | Kernel panic, mất máy ảo, kubelet down | Pod anti-affinity theo hostname, volume có thể reattach |
| **PV/disk** | Disk fault, full, CSI attach/mount error | Durable storage, disk metrics, backup, replica data |
| **Rack/host group** | Switch/nguồn chung bị mất | Spreading theo nhãn rack/failure domain |
| **Availability Zone** | Mất AZ/các node và zonal block disks | Phân bố pods **và quorum members** trên ≥3 AZ |
| **Region** | Mất toàn vùng cloud | Multi-region DR bằng cluster riêng/Federation/Shovel/outbox/replay |
| **Control plane/CSI** | Scheduler hoặc controller không sẵn | Pod đang chạy có thể tiếp tục, nhưng reschedule/attach bị trì hoãn |

**Tách Pods ra ba AZ không tự tạo “regional storage”.** Với nhiều CSI block volumes, mỗi PV là **zonal**: chỉ gắn được với nodes trong AZ của PV. Khi AZ-a chết, Pod ordinal 0 có thể **không** gắn lại chính PV-a sang AZ-b. Hệ thống tồn tại nhờ **hai RabbitMQ replicas còn ở AZ-b/c**, không phải vì kube-scheduler có thể mang mọi disk đi bất kỳ đâu.

### Vì sao hai AZ không đủ để chịu mất một AZ theo mọi phía?

Nếu cluster có ba RabbitMQ nodes mà đặt phân bố **2 pods ở AZ-a, 1 pod ở AZ-b**:

```text
AZ-a: rabbit-0, rabbit-1 (2 votes)
AZ-b: rabbit-2           (1 vote)

Mất AZ-b -> còn 2/3: có thể còn majority.
Mất AZ-a -> còn 1/3: mất majority.
```

Hai AZ có cấu trúc bất đối xứng về quorum. Nếu yêu cầu **chịu mất bất kỳ một AZ**, thiết kế thực tế là **ba AZ**, đặt queue members độc lập trên ba AZ, giữ kết nối/latency phù hợp RabbitMQ cluster.

## 4. Quorum majority tính theo queue members, không theo Kubernetes replicas

Quorum queue (và những RabbitMQ replicated features dùng Raft) yêu cầu majority:

\[
\operatorname{majority}(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Queue member count | Majority | Có thể mất bao nhiêu member mà vẫn giữ majority |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Một **cluster 5 nodes** có thể có quorum queue với **chỉ ba members**. Mất hai nodes chứa members của queue đó khiến queue không có majority, dù ba node khác còn chạy. Luôn kiểm tra **member placement/leader** của từng queue:

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p / orders.created.q
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Không giảm member count của quorum queue chỉ để giảm disk/network cost nếu SLO yêu cầu HA.** Mỗi quorum queue member có dữ liệu và nhật ký Raft riêng; không phải mọi queue có ba replicas chỉ vì `RabbitmqCluster.spec.replicas: 3`.

### Khi node leader chết

Nếu queue có ba members trên ba AZ và mất AZ chứa leader, hai followers còn lại có thể bầu leader mới; có khoảng gián đoạn ngắn cho publish/deliver. Publisher chưa nhận confirm lúc mất connection có outcome **UNKNOWN**; consumer chưa ACK có thể redeliver. Ứng dụng Java/Spring AMQP cần **connection recovery**, publisher confirms/returns, durable outbox và consumer idempotency, không coi Kubernetes “đã restart Pod” là bằng chứng message được xử lý exactly once.

## 5. Vì sao StatefulSet phù hợp RabbitMQ?

Kubernetes `StatefulSet` cung cấp:

- **Stable ordinal identity**: ví dụ `rmq-server-0`, `rmq-server-1`, `rmq-server-2`.
- **Stable network identity**: headless Service cho DNS ổn định của Pod/peer-discovery.
- **Stable storage association**: một PVC trên mỗi ordinal, gắn lại khi Pod được tạo lại nếu volume còn hợp lệ.
- **Deployment/rolling lifecycle** có quản lý thứ tự, nhưng với RabbitMQ/Khepri cần lưu ý cơ chế startup bên dưới.

Pod `server-1` bị xóa và recreate vẫn là `server-1`, cố gắng gắn lại PVC của ordinal 1. Đây là **cơ chế Kubernetes**, không phải RabbitMQ tự phục hồi toàn bộ data nếu PV bị mất/format hoặc thiếu quorum.

### Vì sao không dùng Deployment + shared RWX volume cho ba brokers?

```text
Không nên:
  Deployment replicas=3
  /var/lib/rabbitmq = cùng một NFS/RWX directory cho mọi Pod

Đúng hướng:
  StatefulSet / Cluster Operator replicas=3
  server-0 -> PVC-0 -> data của node 0
  server-1 -> PVC-1 -> data của node 1
  server-2 -> PVC-2 -> data của node 2
```

**Không mount cùng một RabbitMQ data directory vào nhiều broker processes.** Mỗi node phải sở hữu **data path độc lập**; chia sẻ cùng file-system tree làm hỏng tính toàn vẹn dữ liệu. Nếu dùng storage có RWX capability, vẫn không dùng cùng directory làm shared message store giữa các nodes.

## 6. RabbitMQ Cluster Operator: nên ưu tiên khi dùng Kubernetes

**RabbitMQ Cluster Kubernetes Operator** quản lý `RabbitmqCluster` custom resource và tạo/cập nhật StatefulSet, Services, Secret/Config, peer discovery, lifecycle và một số guardrails. Các resource sinh bởi operator nên được **điều chỉnh thông qua custom resource**, tránh `kubectl edit statefulset` trực tiếp vì reconcile có thể ghi đè thay đổi.

| Hạng mục | Operator xử lý/hỗ trợ | Vẫn cần người vận hành |
|---|---|---|
| Stable identity/StatefulSet | Sinh StatefulSet, headless Service | Kiểm tra DNS, version, node startup |
| Persistence | `spec.persistence.storageClassName/storage` | StorageClass, IOPS, disk quotas, snapshots |
| Replicas | `spec.replicas` | Chọn 3/5 nodes và quorum topology |
| Resource limits | `spec.resources.requests/limits` | Workload sizing, memory high-watermark |
| Pod placement | `spec.affinity`, advanced `spec.override` | Thiết kế AZ constraints, label selectors |
| PreStop/rolling lifecycle | Có quorum-aware protections theo version | Kiểm tra status trước maintenance, tránh force-delete |
| Monitoring | RabbitMQ Prometheus plugin thường được bật | Scrape từng Pod, alerts, runbooks |
| Certificates/auth | Có TLS/Secret options | PKI rotation, least privilege, network policies |

**Phiên bản quan trọng:** RabbitMQ 4.3+ dùng **Khepri/Raft** cho metadata store, không còn Mnesia partition strategies như `pause_minority`/`autoheal`. Có trang operator/hướng dẫn cũ còn ví dụ `cluster_partition_handling=pause_minority`; **không copy cấu hình đó vào 4.3+**. Kiểm tra tương thích **RabbitMQ broker version + Operator version + Kubernetes version/CRD** trước khi triển khai.

## 7. Manifest tham khảo: RabbitmqCluster ba Pod, ba AZ

Giả định **trước khi áp dụng**:

- Cluster Kubernetes đã cài **RabbitMQ Cluster Operator** và CRD `rabbitmq.com/v1beta1` tương thích.
- Namespace `messaging` đã tồn tại.
- Có **ba AZ khả dụng**, mỗi AZ có Kubernetes workers đủ CPU/RAM và node label `topology.kubernetes.io/zone` chính xác.
- Có StorageClass `rabbitmq-zonal-ssd` dùng CSI block storage bền vững và có hỗ trợ `WaitForFirstConsumer` (xem mục 8).
- Resource limits phù hợp sizing từ tải thật; ví dụ 4 GiB RAM là **demo capacity**, không phải khuyến nghị áp cho mọi broker.
- Đã có chính sách TLS, image pinning, secret management, network policy, backup và monitoring riêng cho production.

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
spec:
  replicas: 3

  persistence:
    storageClassName: rabbitmq-zonal-ssd
    storage: 100Gi

  resources:
    requests:
      cpu: "2000m"
      memory: 4Gi
    limits:
      cpu: "4000m"
      memory: 4Gi

  # Không đặt hai RabbitMQ Pod cùng một Kubernetes host.
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app.kubernetes.io/name: orders-rmq
          topologyKey: kubernetes.io/hostname

  # Advanced override: cần kiểm tra CRD + Pod labels thực tế.
  # Với ba AZ đủ điều kiện, phân bố Pod tối đa lệch 1.
  override:
    statefulSet:
      spec:
        template:
          spec:
            topologySpreadConstraints:
              - maxSkew: 1
                minDomains: 3
                topologyKey: topology.kubernetes.io/zone
                whenUnsatisfiable: DoNotSchedule
                labelSelector:
                  matchLabels:
                    app.kubernetes.io/name: orders-rmq
```

**Đây là mẫu kiến trúc/manifest để review, không phải một file áp dụng mù quáng.** `spec.override.statefulSet` là chức năng nâng cao của operator; override sai cấu trúc hoặc đè các field do operator quản lý có thể làm cluster không hoạt động. Hãy kiểm tra CRD/operator đang cài, các Pod labels thực tế và rendered StatefulSet. Không thêm lại `nodeName` cố định cho Pods vì làm mất lợi ích scheduler/volume binding.

### Vì sao vừa anti-affinity theo host, vừa spread theo zone?

| Quy tắc | Mục tiêu | Khi thiếu capacity |
|---|---|---|
| Required pod anti-affinity theo `kubernetes.io/hostname` | Không đặt hai RabbitMQ Pods trên cùng host | Pod có thể Pending |
| Topology spread `topology.kubernetes.io/zone`, `maxSkew: 1` | Trải gần đều trên các AZ | Scheduler có thể Pending với `DoNotSchedule` |
| `minDomains: 3` | Yêu cầu đủ **ba miền đủ điều kiện** để giữ mức phân tán dự kiến | Khi chỉ còn hai AZ eligible, Pod mới có thể Pending |
| Resource requests | Bảo đảm Kubernetes chỉ chọn node đủ tài nguyên xin cấp | Pod Pending nếu cluster thiếu CPU/RAM |
| CSI PV topology | Data volume gắn theo AZ phù hợp | Pod Pending/PVC Pending hoặc attach fail khi zone không khớp |

**Trade-off quan trọng:** Hard constraints có thể **giữ Pod ở trạng thái Pending** thay vì nhét tất cả replicas vào một AZ rồi tạo cảm giác HA giả. Với broker đang chạy khi một AZ mất, mục tiêu có thể là giữ 2/3 members hoạt động và **không cưỡng ép dựng node thứ ba trong vùng không có PV phù hợp**. Cần quyết định khi nào giữ safety vs khi nào thực hiện quy trình khôi phục thành viên bị mất.

### Làm sao kiểm tra selector đúng?

```bash
kubectl -n messaging get pods --show-labels
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulsets -o wide

# Xem topology constraints và podManagementPolicy
# trên StatefulSet thật do operator tạo:
kubectl -n messaging get statefulset orders-rmq-server -o yaml
```

Tên StatefulSet theo naming convention thường là `orders-rmq-server`, nhưng **xác minh từ resource thực tế** thay vì giả định mọi operator version dùng đúng một tên. Label selector `app.kubernetes.io/name: orders-rmq` cũng phải **khớp labels của RabbitMQ Pods**: nếu sai, anti-affinity/spread coi như không áp dụng.

## 8. StorageClass: chọn PV theo topology của Pod

Kubernetes có ba đối tượng khác nhau:

- **StorageClass:** chính sách/provisioner, hiệu năng, encryption, topology binding, reclaim policy.
- **PVC:** lời yêu cầu storage có capacity và access mode (thường riêng mỗi StatefulSet ordinal).
- **PV:** volume thực tế được CSI/provisioner cấp và Kubernetes bind với PVC, có node affinity/topology.

```mermaid
flowchart LR
    POD["StatefulSet Pod server-1\nscheduled in AZ-b"] --> CLAIM["PVC data-server-1\nrequest 100Gi"]
    SC["StorageClass zonal SSD\nWaitForFirstConsumer"] --> CLAIM
    CLAIM --> PV["Bound PV\nzone AZ-b"]
    PV --> CSI["Cloud CSI / disk in AZ-b"]
```

### WaitForFirstConsumer có ý nghĩa gì?

Nếu `volumeBindingMode: Immediate`, provisioner có thể cấp một zonal disk **trước khi scheduler biết** Pod cần ở AZ nào; sau đó PVC/PV bị ràng buộc ở AZ-a nhưng Pod bị anti-affinity/spread đòi AZ-b → **không schedule được**.

Với `WaitForFirstConsumer`, Kubernetes trì hoãn binding/provisioning đến khi biết Pod đầu tiên sử dụng PVC và các yêu cầu scheduling tương ứng. CSI có thể cấp volume ở **AZ Pod sẽ chạy**. Điều này giảm tình huống **PVC và Pod topology mâu thuẫn ngay lần đầu khởi tạo**, không loại bỏ ràng buộc AZ của volume sau này.

Ví dụ **riêng AWS EBS CSI**, chỉ khi môi trường đã cài đúng CSI driver và chính sách cloud account cho phép:

```yaml
# Demo hạ tầng dành cho AWS EBS, không portable sang mọi cloud.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: rabbitmq-zonal-ssd
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
reclaimPolicy: Retain
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

Ở GKE/Azure/on-premise, cần thay đúng provisioner và parameters tương ứng; **không copy `ebs.csi.aws.com` lên cluster không dùng AWS**. `reclaimPolicy: Retain` giúp PV không bị tự động xoá khi PVC được xóa, nhưng tạo **gánh nặng xử lý/thu hồi thủ công và chi phí cloud**; chọn Retain/Delete phải theo chính sách dữ liệu của tổ chức. Đây là chính sách của **PV sau khi claim được giải phóng**, không phải cơ chế backup.

### Kiểm tra bằng CLI

```bash
kubectl get storageclass
kubectl get storageclass rabbitmq-zonal-ssd -o yaml
kubectl -n messaging get pvc -o wide
kubectl get pv -o wide
kubectl -n messaging describe pvc <pvc-name>
kubectl get pv <pv-name> -o yaml
```

Khi `PVC Pending`, xem **Events** và `StorageClass.volumeBindingMode` trước khi xử lý. Với `WaitForFirstConsumer`, PVC Pending trong thời gian scheduler chưa chọn được node **có thể là trạng thái chờ hợp lý**, không nhất thiết là CSI đã lỗi. Khi Pod không schedule do thiếu AZ/CPU/anti-affinity, PVC cũng có thể chờ theo.

## 9. Access modes: RWO, RWOP, RWX và giới hạn Multi-Attach

| Access mode | Ý nghĩa Kubernetes | Có phù hợp RabbitMQ data path không? |
|---|---|---|
| `ReadWriteOnce (RWO)` | Volume có thể được mount read-write bởi **một node tại một thời điểm** | Phổ biến cho một broker data disk/PVC |
| `ReadWriteOncePod (RWOP)` | Với CSI hỗ trợ, chỉ một **Pod** sử dụng volume | Có thể tăng chặt chẽ ownership, phải kiểm tra driver |
| `ReadWriteMany (RWX)` | Nhiều nodes có thể mount read-write | **Không** có nghĩa nhiều RabbitMQ nodes được dùng chung một data directory |
| `ReadOnlyMany (ROX)` | Nhiều nodes mount read-only | Không phù hợp data path có write |

**RWO không đồng nghĩa “một Pod”**: về định nghĩa, một volume RWO có thể được nhiều Pods cùng mount nếu các Pods ấy ở **cùng node**. Do đó vẫn cần mỗi RabbitMQ node một PVC/data directory. RWOP chặt hơn, nhưng chỉ dùng khi Kubernetes/CSI driver đáp ứng.

### Multi-Attach và volume fencing

Tình huống:

1. Pod `server-0` chạy trên host A, PVC gắn cloud disk vào A.
2. Host A mất liên lạc với control plane nhưng process RabbitMQ **có thể vẫn chạy**.
3. Scheduler muốn tạo Pod `server-0` trên host B, nhưng disk đang attached ở A.
4. CSI trả lỗi **Multi-Attach** hoặc chờ detach/fencing.

Đây là **cơ chế bảo vệ** tránh hai máy cùng ghi lên một volume, không phải lý do để force-detach bằng mọi giá. Nếu host A chưa thực sự bị fencing, cưỡng ép reattach disk sang B có thể gây **hai writers/data corruption**. Quy trình cần xác minh host cũ đã ngừng ghi, làm theo CSI/cloud fencing và runbook của platform team.

### Local PV khác zonal cloud block PV

- **Zonal cloud block PV:** thường có thể chuyển giữa **hosts cùng AZ** nếu volume được detach/reattach an toàn, không chuyển tự do sang AZ khác.
- **Local PV:** dữ liệu vật lý gắn với một host cụ thể; khi host mất, Pod có thể không tìm được node khác đủ điều kiện để mount chính PV ấy.
- **Network/RWX filesystem:** có mô hình availability khác, nhưng latency/fsync/locking semantics cần kiểm thử kỹ; đừng dùng shared RWX directory để thay replicated quorum queue.
- **ephemeral/emptyDir:** phù hợp CI/demo không yêu cầu giữ data, **không** là lựa chọn mặc định cho production persistent RabbitMQ.

## 10. Dung lượng, IOPS và disk latency quan trọng hơn “100Gi” đơn thuần

PVC `100Gi` chỉ mô tả dung lượng được yêu cầu; không chứng minh disk đạt throughput, IOPS hoặc p99 fsync mà broker cần. Quorum queues/streams có write-ahead log và replication, nhạy với tail latency disk/network. Broker có thể có **disk free còn nhiều** nhưng vẫn đạt publisher confirm p99 rất cao vì disk I/O bị nghẽn.

| Chỉ số storage | Câu hỏi vận hành | Hệ quả |
|---|---|---|
| PVC/PV capacity và filesystem free | Còn không gian cho backlog, WAL, log, snapshots? | Disk alarm, publishers blocked |
| Disk IOPS và write throughput | Có đủ cho persistent publish + quorum writes? | Confirm latency/throughput |
| Fsync/p99 write latency | Durable commit chậm khi peak không? | Tail latency và Raft catch-up |
| Disk utilization % / iowait | Storage bị bão hòa không? | Node chậm dù CPU rảnh |
| Queue bytes/Ready/Unacked, retention | Message tồn đọng bao lâu? | Data growth, memory/disk pressure |
| Volume resize support | Có tăng capacity online an toàn được không? | Phải lập kế hoạch khi gần đầy |
| Encryption/backup/snapshot | Dữ liệu được bảo vệ và khôi phục được không? | Data protection, DR compliance |

### Ước tính dung lượng sơ bộ

Nếu queue có \(M\) messages, body trung bình \(B\) bytes, overhead/index factor \(K\) và queue có \(R\) replicas, **storage tổng cụm cho các member data copies** có thể ước lượng thô:

\[
D_\text{cluster,raw} \approx M \times B \times K \times R
\]

Ví dụ backlog 10 triệu messages × 2 KiB × hệ số 1,5 × 3 replicas ≈ **85,8 GiB tổng dữ liệu thô/overhead**. Đây **không phải kích thước PVC cần đặt chính xác**: thêm WAL/segment management, Erlang DB, files, snapshots, retention/DLX, fragmentation, free-space watermark và burst headroom. Mỗi PVC phải được sizing theo **những queue replica members thực sự nằm trên node ấy**, không chia đều máy móc nếu data skew hoặc leaders không cân bằng.

**Không lấy `reclaimPolicy: Retain` làm cách “đảm bảo dữ liệu không mất”.** Nó giữ disk khi claim được giải phóng; không tạo backup point-in-time, không bảo vệ corruption, lỗi ứng dụng xóa queue, thảm họa AZ hoặc lỗi tài khoản cloud.

## 11. Lifecycle của PVC: Pod xóa không đồng nghĩa dữ liệu xóa

Đối với StatefulSet:

1. Kubernetes cấp **PVC riêng cho mỗi ordinal** thông qua volume claim templates hoặc operator-generated resources.
2. Pod bị restart/recreate thường **giữ PVC cũ**; PVC được bind tới cùng PV, nếu volume còn hợp lệ.
3. Khi **scale-down hoặc xóa StatefulSet**, PVC mặc định thường được giữ nhằm tránh vô tình mất dữ liệu; cơ chế retention policy có thể thay đổi hành vi nếu được cấu hình.
4. Xóa **PVC** có thể khiến PV chuyển sang Released và bị xóa theo `reclaimPolicy`; nếu Delete, backend disk cũng có thể bị xóa.
5. Tạo một PVC/PV rỗng có cùng tên **không khôi phục dữ liệu RabbitMQ cũ**.

| Thao tác | Điều thường xảy ra | Rủi ro cần kiểm tra |
|---|---|---|
| Restart container trong cùng Pod | Node vẫn dùng filesystem mounted | Crash recovery, WAL replay |
| Xóa Pod bằng API rồi StatefulSet recreate | Pod ordinal và PVC thường được dùng lại | Quorum, detach/attach, identity |
| Kubernetes worker chết | Scheduler có thể tạo lại Pod ở host phù hợp | PV topology / Multi-Attach / node fencing |
| Scale StatefulSet/RabbitmqCluster | Cluster membership và PVC lifecycle liên quan | Queue quorum, unsupported downscale |
| Xóa StatefulSet | PVC **có thể vẫn tồn tại** | Không giả định PVC bị xóa hay vẫn an toàn |
| Xóa PVC | PV phụ thuộc reclaim policy | **Có thể mất dữ liệu không thể phục hồi** |
| Thay StorageClass của PVC đã bind | Không phải mọi field đều sửa trực tiếp được | Migration/volume clone/restore |
| Restore từ backup/snapshot | Tạo data copy tại một thời điểm | Consistency, quorum membership, RPO/RTO |

**RabbitMQ Cluster Operator có các giới hạn scale-down riêng theo phiên bản.** Tài liệu operator hiện hành cảnh báo không thể tùy ý giảm `spec.replicas`; một số phiên bản hỗ trợ scale-to-zero với những điều kiện cụ thể. Không dùng `kubectl scale statefulset --replicas=1` để giảm chi phí một cluster production ba nodes: operator có thể reconcile trở lại, còn queue majority/metadata cluster có thể bị phá.

### Một PVC có thể “mồ côi” sau disaster

Khi Pod/Node bị loại nhưng PV vẫn giữ data, volume có thể còn các dấu vết liên quan RabbitMQ node identity. Đừng tự attach PV cũ vào một Pod có **Erlang node name khác** hay chép data giữa nhiều pods. Những hành động này đụng đến **cluster member identity và Raft logs**, cần runbook restore/member replacement đúng RabbitMQ version.

### Đừng cấu hình emptyDir cho persistent workload

RabbitMQ Operator cho phép dùng ephemeral storage khi `spec.persistence.storage: 0`, hữu ích cho CI/demo nơi mọi dữ liệu có thể xóa. Trong production cần giữ persistent queues, **không đặt 0 để “Pod schedule nhanh hơn”**. Khi pod bị recreate, `emptyDir` mới sẽ rỗng; durability của ứng dụng khác hẳn dù tên Service/Pod có thể không đổi.

## 12. Phân bố Pod khác phân bố queue replicas

Có **hai lớp placement độc lập**:

- **Kubernetes Pod placement:** AZ/host nào chạy RabbitMQ broker process.
- **RabbitMQ queue member placement:** quorum queue/stream replica member cụ thể nằm trên broker node nào.

```mermaid
flowchart LR
  subgraph A["AZ-a"]
    P0["server-0"]
  end
  subgraph B["AZ-b"]
    P1["server-1"]
  end
  subgraph C["AZ-c"]
    P2["server-2"]
  end
  Q1["quorum queue A\n3 members"] --> P0
  Q1 --> P1
  Q1 --> P2
  Q2["quorum queue B\nchỉ 1 member"] --> P0
  Q3["quorum queue C\n3 members ở cluster 6 nodes"] -.-> P0
  Q3 -.-> P1
  Q3 -.-> P2
```

Sơ đồ queue B chỉ có một member là cấu hình rủi ro, dùng để chỉ ra rằng **Pod spread không tự chuyển queue group size**. Queue C nhắc rằng ở cluster lớn hơn ba nodes, group size ba có thể chọn các nodes khác nhau; Pod spread tại cluster level không đủ chứng minh **từng queue** có member ở ba AZ. Với ba-node cluster và quorum queue **ba members được tạo đúng**, mỗi member sẽ ở một node khác nhau; nếu ba Pods nằm ba AZ thì queue đó có cơ sở chịu mất một AZ.

### Quan sát queue membership

```bash
# Thực hiện trong RabbitMQ Pod đang hoạt động, dùng đúng namespace.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status

kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status -p / orders.created.q

kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Đối chiếu RabbitMQ node names với Kubernetes Pod → host → AZ:

```bash
kubectl -n messaging get pods -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n messaging get pvc -o wide
```

**Đừng dựa vào cùng một screenshot của Kubernetes mà khẳng định quorum đã phân tán.** Kiểm tra queue member list/leader location riêng. Trên RabbitMQ **4.4+**, tài liệu quorum queues có thêm khả năng **AZ-aware member placement** bằng node tags và policy `member-placement-tag`; khi dùng phải gắn đúng tags cho các RabbitMQ nodes, kiểm tra version và kết quả thực tế. Những phiên bản cũ hơn **không tự biết nhãn AZ của Kubernetes** khi chọn quorum queue members.

### Khi cluster nhiều hơn ba nodes

Ví dụ cluster 6 pods: 2 pods/AZ, quorum queue 3 members. RabbitMQ có thể chọn members đều nằm ở **hai AZ**, khiến mất AZ chứa hai members làm queue mất majority. Để chịu mất một AZ, cần đặt mỗi member ở một AZ khác nhau hoặc có topology tương đương, **không chỉ “có 6 nodes across 3 AZ”**.

## 13. PodDisruptionBudget: giới hạn gián đoạn tự nguyện

**PodDisruptionBudget (PDB)** giúp giới hạn số Pods bị gián đoạn bởi những thao tác **voluntary eviction** như node drain. Với ba RabbitMQ Pods, mẫu `maxUnavailable: 1`:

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

PDB trên chỉ áp dụng khi Pod label selector khớp thực tế. Kiểm tra:

```bash
kubectl -n messaging get pdb
kubectl -n messaging describe pdb orders-rmq-pdb
kubectl -n messaging get pods --show-labels
```

| Kịch bản | PDB làm được gì? | Không làm được gì? |
|---|---|---|
| Admin drain một Kubernetes node | Có thể trì hoãn eviction làm gián đoạn quá một Pod | Không đảm bảo queue majority nếu member placement sai |
| Rolling maintenance theo Eviction API | Giữ ngân sách unavailable | Không đảm bảo publisher confirm latency không đổi |
| Host đột ngột crash | Không chặn được sự cố | **Không bảo vệ involuntary failures** |
| Admin force-delete Pod | Không nhất thiết chặn được | Không thay thế preStop/quorum check |
| Một Pod đã unavailable | Có thể chặn thêm eviction | Không tự khôi phục PVC/zone/queue |

**Không nhầm PDB với RabbitMQ quorum gate.** PDB đếm Pods đủ điều kiện/ready theo selector; quorum là majority **theo queue members và Raft metadata store**. Nếu một queue có chỉ hai members và một member đã mất, PDB `maxUnavailable=1` không “cứu” được queue đó.

### Quorum-critical preStop

RabbitMQ Cluster Operator có cơ chế preStop/quorum checks để giảm nguy cơ dừng một Pod khi queue/stream group sẽ mất majority. Operator cũng có trường status `quorumStatus` ở những phiên bản hỗ trợ:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml

kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Một số status:

- `ok`: không có node được xác định quorum-critical trong snapshot hiện tại.
- `quorum-critical: <pod-name>`: Pod được nêu **không nên dừng**.
- `ok (N unavailable)`: có node không kiểm tra được; cần điều tra trước khi bảo trì.
- `unavailable`: trạng thái quorum không xác định/tất cả nodes không reachable.

**Những giá trị này không phải giấy phép “muốn restart bao nhiêu Pod cũng được”.** Quorum status là snapshot; chỉ dừng một Pod mỗi đợt, chờ node/replicas bắt kịp và đánh giá lại giữa các bước. Không cắt ngắn tùy tiện `terminationGracePeriodSeconds` vì preStop có thể cần thời gian chờ điều kiện an toàn; operator có mặc định khá dài nhằm bảo vệ các queue có quorum critical status.

## 14. RabbitMQ 4.3+ và deadlock khi khởi động Kubernetes Pods

RabbitMQ **4.3+** dùng **Khepri** làm metadata store dựa trên Raft. Khi **cả cluster** vừa ngừng hoặc restart, metadata Raft group cần **đa số nodes online** để elect leader và hoàn tất startup.

Trong Kubernetes, StatefulSet mặc định có thể dùng `podManagementPolicy: OrderedReady`: controller tạo Pod 0, **đợi Pod 0 Ready**, rồi mới tạo Pod 1 và Pod 2. Nếu readiness probe của Pod 0 **đợi metadata Raft majority** (cần Pod 1 và 2), xảy ra vòng chờ:

```mermaid
sequenceDiagram
    participant S as StatefulSet OrderedReady
    participant A as RabbitMQ Pod 0
    participant K as Khepri Raft
    participant BC as Pod 1 + Pod 2
    S->>A: Start Pod 0
    A->>K: Await majority
    K-->>A: Need more members
    S->>A: Wait for Ready=true
    Note over BC: Không được tạo do OrderedReady gate
    Note over S,BC: Startup deadlock
```

RabbitMQ docs **khuyến nghị `Parallel` pod management policy** khi vận hành RabbitMQ trên Kubernetes, để StatefulSet **không đợi Pod ordinal trước Ready** rồi mới khởi tạo các Pods khác. Quan trọng: `Parallel` **không loại bỏ quorum requirement**; nó chỉ cho phép các RabbitMQ Pods khởi động/được schedule độc lập để Khepri có cơ hội đạt majority.

### Kiểm tra policy từ StatefulSet đã render

```bash
kubectl -n messaging get statefulset orders-rmq-server \
  -o jsonpath='{.spec.podManagementPolicy}{"\n"}'
```

Nếu policy đang là `OrderedReady` trong môi trường dùng Khepri, **không sửa trực tiếp StatefulSet được Operator quản lý**. Đánh giá Operator version, operator-generated manifests và cách override được hỗ trợ, sau đó thay qua `RabbitmqCluster` custom resource theo runbook. Những thay đổi `podManagementPolicy` của StatefulSet có thể là immutable/đòi recreate StatefulSet control object ở một số Kubernetes versions; **không tự xóa StatefulSet/PVC** để sửa chính sách khi chưa có phương án kiểm soát ownership và data.

### Readiness, liveness và startup probes là ba mục tiêu khác nhau

| Probe | Câu hỏi | Cấu hình sai có thể gây gì? |
|---|---|---|
| **Startup** | RabbitMQ đã có đủ thời gian khởi động/recover WAL chưa? | Restart loop ngay khi queue catch-up lâu |
| **Readiness** | Node có nên nhận client traffic lúc này không? | Chặn Pod Ready dù còn chờ peers/metadata |
| **Liveness** | Process đã hỏng tới mức cần restart chưa? | Quorum unavailable tạm thời gây restart storm, làm mất thêm majority |

Đừng biến liveness thành phép kiểm tra **mọi queue đều có leader và không có disk alarm**: một peer/AZ tạm mất có thể khiến probe fail và Kubernetes restart các node còn sống, làm outage lan rộng. Dùng startup probe có grace period đủ dài, readiness phù hợp client traffic, và quorum health metrics/alerts riêng để quyết định vận hành.

## 15. Rolling update và node drain an toàn

Quy trình bảo trì cơ bản:

1. Xác nhận cluster có expected number of running nodes, không có resource alarm nghiêm trọng.
2. Kiểm tra queue/stream quorum status và metadata health; không có **quorum-critical node** nằm trong kế hoạch dừng.
3. Kiểm tra PDB; bảo đảm chỉ **một Pod** của cluster bị gián đoạn trong đợt.
4. Xác nhận PVC/PV zone/CSI attach vẫn khả dụng cho Pod ordinal đó.
5. Thực hiện upgrade/rolling restart **qua Operator** (hoặc cơ chế lifecycle đã được phê duyệt).
6. Chờ Pod phục hồi, RabbitMQ node rejoin, quorum members catch-up và publisher confirms/consumer ACK rates trở lại bình thường.
7. Chỉ tiếp tục sang Pod kế sau khi đã xác minh queue availability/majority của các queues quan trọng.
8. Giữ rollback plan tương thích RabbitMQ/schema/feature flags; không mặc định “đổi image về bản cũ” luôn được hỗ trợ.

### Không ép restart cả ba Pods cùng lúc

Kubernetes rolling upgrade là thao tác **lên StatefulSet**, còn RabbitMQ data safety là thao tác **lên queue/stream Raft groups**. Mất leader trong lúc election có thể tạo khoảng trống ngắn; publishers cần confirms/outbox, consumers cần ACK sau DB commit, và clients cần reconnect endpoint khác.

**Không dùng lệnh `kubectl delete pods --all --force --grace-period=0` làm “fast reboot”**. Force deletion bỏ qua guardrails/graceful shutdown; với PersistentVolumes còn attached, việc node cũ chưa bị fencing có thể gây split access/corruption. Chỉ thao tác force theo procedure khẩn cấp có đánh giá mất dữ liệu và xác nhận hệ thống cũ đã dừng.

### Pod drain và PDB

Ví dụ read-only trước:

```bash
kubectl -n messaging get pods -o wide
kubectl -n messaging describe pdb orders-rmq-pdb
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get pvc -o wide
```

Khi dự kiến `kubectl drain <kubernetes-node>`, cần biết **host ấy đang chứa RabbitMQ Pods nào**. Nếu host chứa 2/3 RabbitMQ nodes do affinity sai, một lần drain có thể lấy đi majority, và PDB có thể chặn eviction; đó là **tín hiệu bảo vệ**, không phải lỗi Kubernetes cần bypass.

## 16. Tính sẵn sàng của ứng dụng: RabbitMQ Pods còn sống chưa đủ

RabbitMQ clients thường dùng DNS/Service/LB để mở AMQP connections. Một RabbitMQ Pod chuyển từ Node A sang Node B có thể thay IP, dù tên Pod và PVC giữ nguyên; **TCP connection cũ bị mất**. Producer/consumer Java/Spring AMQP phải nhận diện lỗi và kết nối tới node còn sống.

```mermaid
flowchart LR
    PUB["Order Service\nSpring RabbitTemplate"] --> SVC["RabbitMQ AMQP Service\nendpoints Ready"]
    CON["Email Service\nSpring @RabbitListener"] --> SVC
    SVC --> P0["orders-rmq-server-0\nAZ-a"]
    SVC --> P1["orders-rmq-server-1\nAZ-b"]
    SVC --> P2["orders-rmq-server-2\nAZ-c"]
    P0 -.-> Q["orders.created.q\nRaft leader/members"]
    P1 -.-> Q
    P2 -.-> Q
```

Một **Service** phân phối connections tới các RabbitMQ Pods có endpoint phù hợp. Nó **không** nhân bản message, không tự đảm bảo queue leader available và không replay publish chưa có confirm.

| Thành phần | Khi mất AZ-a | Cần làm gì? |
|---|---|---|
| AMQP connection đang nối Pod 0 | Socket đứt | Reconnect qua Pod 1/2 có readiness phù hợp |
| Publisher chưa nhận confirm | Outcome **UNKNOWN** | Retry theo outbox/eventId, dedup bên nhận |
| Quorum queue 3 members ở 3 AZ | Còn 2/3 có thể elect leader | Quan sát election/ACK/confirm latency |
| Consumer chưa ACK | Có thể redeliver | Handler idempotent, ACK sau business commit |
| Retry/DLQ queues | Phụ thuộc queue type/members của **chính chúng** | Không chỉ bảo vệ queue chính |
| Queue classic không replicate | Data nằm trên node bị mất | Có thể không sẵn sàng cho tới khi node/data phục hồi |
| Prometheus targets | Một target down | Alert theo node và quorum, tránh scrape một VIP duy nhất |

### Spring Boot/Java connection recovery

Với Java Client, sử dụng danh sách **địa chỉ thuộc cùng RabbitMQ cluster** hoặc RabbitMQ Service endpoint có health checks. Không trộn endpoint của hai cluster độc lập trong một connection list rồi coi chúng cùng chia sẻ queues.

```yaml
# Spring Boot 3.5, minh họa AMQP Services nội bộ.
spring:
  rabbitmq:
    host: orders-rmq.messaging.svc.cluster.local
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

Đây là ví dụ dùng AMQP **không TLS** trên mạng lab nội bộ. Với production, bật AMQPS/certificate verification, dùng Kubernetes Secret/secret store và Service DNS tương ứng; không commit credentials. `publisher-returns=true` + `mandatory=true` giúp phát hiện unroutable publishes, **không** là bằng chứng consumer đã xử lý.

**Lưu ý:** Java Client automatic recovery không tự replay mọi publish đang “in flight” khi connection mất. Khi không nhận confirm, ứng dụng phải lưu durable outbox và retry có idempotency, thay vì dựa vào StatefulSet tự restart node.

## 17. Kubernetes resource requests/limits và RabbitMQ memory alarm

Với operator manifest ở mục 7:

```yaml
resources:
  requests:
    cpu: "2000m"
    memory: 4Gi
  limits:
    cpu: "4000m"
    memory: 4Gi
```

**Memory request/limit** cần được xác lập theo workload, node capacity, buffer cho Erlang VM/RabbitMQ và khả năng OOM dưới burst. RabbitMQ có **memory high-watermark** để chặn publishing connections khi memory pressure vượt ngưỡng; Kubernetes có **cgroup/container OOM kill** nếu process vượt memory limit. Hai ngưỡng liên quan nhưng **không đồng nhất**.

### Vì sao đặt RAM quá nhỏ có thể gây outage?

1. Pod có memory limit 512 MiB, nhưng workload thực tế cần 1,5 GiB.
2. Erlang VM/connection buffers/queue processes tăng trong giờ peak.
3. Broker có thể phát memory alarm; publisher bị blocked.
4. Nếu process vượt cgroup memory limit, kubelet/kernel có thể OOMKill.
5. Pod restart, producer reconnect, queue leader có thể failover.
6. Nếu các nodes đều thiếu memory hoặc nhiều Pods cùng restart, queue majority có thể bị mất.

Đừng xử lý bằng cách **giảm memory watermark thật thấp** hoặc **tăng giới hạn lên vô hạn** mà không có monitoring. Đo resident memory, memory breakdown, GC, connection/channel counts, queue bytes, pod OOM events và memory headroom.

### CPU requests/limits

CPU requests ảnh hưởng scheduling; CPU limits có thể gây **throttling** trong peak. Một quorum queue leader nóng có thể bão hòa đường xử lý đơn queue dù tổng CPU trên node còn rảnh, vì vậy tuning CPU/RabbitMQ phải đi cùng **queue count/leader placement** và workload profile. Không chỉ tăng CPU limit khi nghẽn nằm ở disk fsync hoặc DB downstream.

## 18. Backup/restore: PV persistence và queue replication chưa đủ

Ba lớp bảo vệ phải tách riêng:

| Cơ chế | Bảo vệ khỏi | Không bảo vệ khỏi |
|---|---|---|
| **PersistentVolume** | Pod/container restart bình thường | Corruption/xóa nhầm/PV bị mất/AZ disaster |
| **Quorum queue 3 members** | Mất một replica/node nếu còn majority | Mất toàn bộ cluster, xóa message hợp lệ, mất ≥2 members |
| **Backup/DR** | Khôi phục từ điểm dữ liệu độc lập nếu được kiểm thử | Không đảm bảo RPO=0 nếu backup async và không có replay |

### Definitions backup khác message backup

RabbitMQ **definitions** gồm vhosts, users/permissions, exchanges, queues, bindings, policies và runtime parameters. Có thể export/import JSON để tái tạo topology, nhưng **definitions không chứa message bodies hay consumer ACK state**.

```bash
# Export definitions ra file tạm trong Pod đang chạy.
# Nội dung có thể chứa password hashes: xử lý như secret.
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl export_definitions /tmp/rabbitmq-definitions.json
```

**Cảnh báo:** Lệnh trên tạo file **chỉ bên trong Pod**, chưa chuyển nó tới một kho backup bền vững. Export definitions có thể chứa password hashes và thông tin cấu hình nhạy cảm; phải chuyển file đến storage được mã hóa và kiểm soát quyền bằng quy trình backup của tổ chức, rồi dọn bản tạm đúng chính sách. Không commit nguyên bản vào Git hoặc in nội dung ra logs.

### Snapshot/copy message store

RabbitMQ documentation **khuyến cáo không sao chép message store đang ghi liên tục** theo kiểu `cp -r /var/lib/rabbitmq` trong khi broker vẫn chạy. Snapshot của ba PVC được chụp **không cùng thời điểm** có thể lưu Raft logs/metadata ở các thời điểm không đồng bộ; không bảo đảm restore thành cluster consistent. Quy trình backup data đầy đủ cần:

1. Xác định **RPO/RTO**, queue type và message retention.
2. Chọn cơ chế backup phù hợp RabbitMQ version/cluster topology, được vendor/operator hỗ trợ.
3. Lập kế hoạch dừng/đóng băng ghi và **consistency point** phù hợp khi làm disk-level backup.
4. Giữ **node identity** và data directories thuộc đúng members khi restore.
5. Khôi phục trên **môi trường cách ly** và đo khả năng boot/queue data/confirm/consumer replay.
6. Dùng ứng dụng outbox/event store để **replay** dữ liệu phát sinh sau điểm backup nếu cần.

**Không gắn bản snapshot cũ của member A vào cluster A còn sống mà không có quy trình phục hồi được phê duyệt**: data/log state cũ có thể không tương thích với majority hiện hành. Không coi Kubernetes VolumeSnapshot của từng PVC là một backup RabbitMQ cluster-consistent theo mặc định.

### DR đa vùng

Một RabbitMQ cluster được phân tán qua **ba AZ trong cùng một vùng mạng LAN-like** để tăng availability nội vùng. Khi cần chịu **mất toàn region**, thường thiết kế **hai RabbitMQ clusters độc lập** tại hai regions, nối bằng **Federation/Shovel/application relay** theo semantics phù hợp. Việc truyền dữ liệu giữa clusters là bất đồng bộ trừ khi kiến trúc có cơ chế khác; đo **RPO, RTO, duplicate/replay** thay vì hứa “zero data loss vì có 6 Pods”.

## 19. Mất PV/PVC: phân biệt reschedule với thay replica

Nếu mất một RabbitMQ PV trong cluster ba nodes, nhưng hai quorum members khác còn hoạt động:

- Đầu tiên bảo vệ **majority còn sống**: không restart hai Pods còn lại để “cho sạch”.
- Kiểm tra RabbitMQ node identity/PV health/CSI issue: có thể chỉ là attach timeout chứ không mất dữ liệu thật.
- Nếu PV thực sự không thể phục hồi, cần quy trình **member replacement**: loại node mất theo RabbitMQ/Operator runbook, tạo member mới, đồng bộ lại quorum queues/streams từ majority còn sống.
- **Node mới có volume rỗng không tự có dữ liệu cũ**. Nó cần join cluster, nhận definitions và thành viên queue/stream phải được thêm/catch-up theo cơ chế đúng version (có thể có Continuous Membership Reconciliation/CMR).
- Nếu queue chỉ có **một replica** trên PV đã mất, không có replica khác để resync; phải restore từ backup hoặc chấp nhận mất dữ liệu trong quy trình sự cố.

### Vì sao không tự xóa PVC để "Pod chạy được"?

```text
Triệu chứng: Pod server-2 Pending do PVC attach lỗi.

Sai:
  kubectl delete pvc data-orders-rmq-server-2
  # Rủi ro xóa PV/backend disk theo reclaimPolicy;
  # tạo volume mới rỗng, mất node data identity/queue members.

Đúng hướng:
  1. Describe Pod/PVC/PV/StorageClass
  2. Kiểm tra CSI attach/detach, zone mismatch, node fencing
  3. Kiểm tra RabbitMQ quorumStatus/member placement
  4. Phân loại attach delay, disk failure hay member replacement
  5. Thực hiện runbook restore với rollback và audit
```

### Khi quorum đã mất

Nếu hai trong ba members của một quorum queue không còn khả dụng, queue sẽ không có majority. Đừng “force quorum” hoặc reset data directories một cách tùy tiện để lấy availability bằng mọi giá; các thao tác recovery đặc biệt có thể **mất dữ liệu chưa replicate/commit đúng**, làm sai order processing hoặc tạo duplicate sau replay. Cần phân tích trạng thái từng member/backup và thực hiện quy trình disaster recovery có chấp thuận mức mất dữ liệu.

## 20. Observability theo cả Kubernetes và RabbitMQ

| Nguồn | Chỉ số/đầu mối | Nó giúp xác định điều gì? |
|---|---|---|
| Kubernetes Pod | Ready, restarts, OOMKilled, Pending, node placement | Pod lifecycle/resource pressure |
| Kubernetes Node | Ready, CPU/memory/disk pressure, zone label | Host/AZ scheduling issues |
| PVC/PV/CSI | Bound/Pending, events, mount/attach latency, volume errors | Storage ownership/topology problems |
| StatefulSet | Ready replicas, pod management policy, update strategy | Rolling startup/ordered gate |
| RabbitmqCluster CR | Conditions, quorumStatus (nếu operator hỗ trợ) | Cluster reconciliation/quorum-critical risks |
| RabbitMQ node | Resource alarms, memory/disk, connections/channels | Producer blocked, cạn tài nguyên |
| Quorum queue/stream | Leader, member count, majority, replication lag | Queue cụ thể còn available không? |
| AMQP publisher | Confirm/NACK/return, reconnect, outbox age | Publish outcome unknown vs accepted |
| AMQP consumer | Unacked, redelivery, ACK, DLQ, business duration | Business processing và duplicate retry |

### Lệnh read-only hữu ích

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulset,pods,pvc,pdb -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get sc
kubectl get pv

# Quan sát broker từ Pod đã chạy:
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status -p / orders.created.q
```

Trong Kubernetes, nếu `orders-rmq-server-0` không chạy, chọn một **RabbitMQ Pod healthy khác** để xem cluster status; không cố `kubectl exec` vào Pod Pending rồi hiểu lỗi đó là RabbitMQ CLI lỗi.

### Không dùng một Service VIP làm mục tiêu Prometheus duy nhất

RabbitMQ Prometheus plugin thường expose `/metrics` trên từng node. Nếu Prometheus scrape một Service load-balancing ngẫu nhiên, các lần scrape có thể đến nodes khác nhau, gây sai node-local metrics. Scrape **mỗi RabbitMQ Pod** bằng target/ServiceMonitor thích hợp, có nhãn cluster/node/AZ; đồng thời dùng exporter Kubernetes/CSI để theo dõi PV và zone health.

### Cảnh báo nên có

- RabbitMQ Pods cùng cluster bị dồn vào một AZ hoặc pod topology skew tăng.
- PVC không Bound, volume attach lỗi, disk free gần `disk_free_limit`.
- Node OOM/restart loops, memory alarm hoặc publishing connections bị blocked.
- Quorum queue mất majority/leader, `quorumStatus` có node critical.
- Một AZ gặp sự cố và **remaining majority** có dấu hiệu yếu.
- Prometheus target mất/metadata telemetry thiếu (không coi metrics missing = 0).
- Client reconnect storm, publisher confirm timeout, unacked/redelivery/DLQ tăng.
- Backlog oldest age vượt SLO sau failover hoặc node recovery.

## 21. Bảo mật Stateful RabbitMQ trên Kubernetes

Stateful deployment không chỉ là scheduler/PVC. Một Pod mới có thể được gắn disk đúng, nhưng nếu thiếu Secret, certificate, Erlang cookie hoặc quyền truy cập peer discovery thì **không join cluster**.

| Phạm vi | Thiết kế an toàn | Dấu hiệu lỗi |
|---|---|---|
| Erlang cookie | Cùng secret cho **các node trong một cluster**, RBAC nghiêm ngặt | Nodes không xác thực/rejoin |
| RabbitMQ identity | Stable hostname/DNS theo Operator và PVC ordinal | Node name thay đổi, không nhận data cũ |
| Kubernetes RBAC | ServiceAccount đúng quyền discovery/operator | 403 từ Kubernetes API |
| AMQP user/vhost | Quyền `configure/write/read` vừa đủ | 403 ACCESS_REFUSED |
| TLS | AMQPS, cert hostname/CA verification, rotation | TLS handshake fail |
| NetworkPolicy | Cho đúng AMQP, DNS, inter-node, Prometheus/Operator | Pod Running nhưng cluster partition |
| Secret/PV | Encrypt at rest, hạn đọc, rotation, backups | Lộ cookies/private keys/message data |
| Security Context | UID/GID được phép đọc ghi PVC | Permission denied vào data directory |

RabbitMQ thường dùng 5672 (AMQP), 5671 (AMQPS), 15672 (Management), 15692 (Prometheus), và các cổng Erlang distribution/peer discovery như 4369/25672 tùy cấu hình. **Không public inter-node/management/metrics ports ra Internet**. Đừng bật NetworkPolicy deny-all mà quên DNS/peer discovery; nó có thể làm các Pod Running nhưng RabbitMQ mất majority.

## 22. Preflight checklist và xác minh sau triển khai

### 22.1. Trước khi apply

```bash
# Không thay đổi tài nguyên.
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get crd rabbitmqclusters.rabbitmq.com
kubectl get storageclass rabbitmq-zonal-ssd -o yaml
kubectl get namespace messaging
kubectl -n messaging get resourcequota,limitrange
```

Xác minh:

1. **Ba AZ thực sự có worker**, có zone labels và capacity cho resource requests.
2. CSI StorageClass đúng, có `WaitForFirstConsumer` và encryption/performance/reclaimPolicy hợp lý.
3. RabbitMQ Operator/CRD/broker versions hỗ trợ các field dùng trong manifest.
4. Pod labels khớp selectors của affinity, topology spread và PDB.
5. TLS/Secrets/ServiceAccount/NetworkPolicy/monitoring/backup đã sẵn.
6. Pod restart/zone failure được thiết kế sao cho **queue member majority** còn tồn tại.

### 22.2. Server-side dry-run

Sau khi lưu các manifest ví dụ thành file trong **môi trường deployment riêng**:

```bash
kubectl apply --dry-run=server -f rabbitmqcluster.yaml
kubectl apply --dry-run=server -f rabbitmq-pdb.yaml

# Chỉ áp thật khi đã review/approve:
# kubectl apply -f rabbitmqcluster.yaml
# kubectl apply -f rabbitmq-pdb.yaml
```

Dry-run chỉ kiểm tra schema/admission, **không chứng minh** PV attach được, scheduler có đủ ba AZ, queues có majority hay broker đã hoạt động.

### 22.3. Readback thực tế sau reconciliation

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulset,pods,pvc,pdb -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n messaging get pods --show-labels -o wide
kubectl -n messaging get statefulset orders-rmq-server -o yaml

# Chỉ khi Pod đã chạy và RabbitMQ process sẵn sàng:
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
```

Tạo exchange/queue/bindings bằng Messaging Topology Operator/definitions/provisioning **riêng**; custom resource `RabbitmqCluster` không tự tạo queue nghiệp vụ. Chỉ kiểm tra `quorum_status` sau khi queue tồn tại.

### 22.4. Bảng chứng cứ nghiệm thu

| Bằng chứng | Mong đợi |
|---|---|
| StatefulSet replicas Ready | 3/3 và không restart loop |
| Pod placement | Một RabbitMQ Pod/AZ, khác Kubernetes hosts |
| PVC/PV | Ba claims Bound, volumes đúng zone/node affinity |
| RabbitMQ cluster_status | Đủ ba running members, metadata healthy |
| Queue quorum_status | Queue quan trọng 3 members ở ba AZ |
| PDB | Selector khớp, disruptions budget phù hợp |
| Pod management | `Parallel` khi cần tránh deadlock Khepri bootstrap |
| Metrics/alarms | Không có memory/disk alarms, mỗi Pod được scrape |
| Publish/consume | Confirms, returns, consumer ACK và idempotency đạt SLO |
| Recovery | Đã test backup/restore và measured RPO/RTO |

## 23. Thực hành an toàn: Pod/PV/zone placement và failover

**Chỉ dùng Kubernetes test cluster và dữ liệu giả.** Không tạo AZ outage hoặc cố tình phá PV trên môi trường production.

### Lab A — Stable Pod identity và PVC

1. Deploy 3 RabbitMQ Pods với PVC riêng và kiểm tra Ready.
2. Ghi mapping ordinal → PVC UID → PV UID → host → AZ, ví dụ:

   ```text
   server-0 -> data-server-0 -> pv-a -> worker-a -> AZ-a
   server-1 -> data-server-1 -> pv-b -> worker-b -> AZ-b
   server-2 -> data-server-2 -> pv-c -> worker-c -> AZ-c
   ```

3. Trên cluster disposable, chỉ khi không có quorum-critical member, recreate **một** Pod bằng quy trình Operator an toàn; không dùng force-delete.
4. Xác nhận Pod mới giữ ordinal/PVC/PV, RabbitMQ node rejoin và queue members catch up.
5. Kiểm tra publisher confirms và consumer redelivery; cần stable eventId để dedup.

### Lab B — Topology spread chặn sai placement

1. Trên lab chỉ có hai AZ eligible, đặt `minDomains:3`, `maxSkew:1`, `DoNotSchedule`.
2. Dùng `kubectl describe pod` xem Pending vì topology/resource; dùng `describe pvc` xem binding nếu WaitForFirstConsumer.
3. Bổ sung capacity zone thứ ba rồi quan sát PVC provision trong đúng AZ.
4. Không bỏ hard constraints production chỉ để số Ready tăng nhưng mất mục tiêu HA.

### Lab C — Failure drill một Pod

1. Tạo quorum queue ba members trải ba nodes/AZ bằng payload **synthetic**.
2. Kiểm tra `quorum_status`, PDB và operator `quorumStatus`, xác nhận cả ba members healthy.
3. Dùng eviction/restart **có kiểm soát** theo runbook platform test; không force-delete.
4. Đo thời gian leader election, publish confirm/unknown, redeliveries và queue backlog.
5. Đợi Pod/volume reattach, node rejoin và replica catch-up trước thử nghiệm khác.

### Lab D — Một AZ gặp sự cố

1. Chỉ trên DR lab chuyên dụng, mô phỏng AZ-a unavailable.
2. Xác minh AZ-b/c vẫn có **2/3 queue members và metadata majority**.
3. Kiểm tra Service endpoints, application reconnect, producer outbox/consumer idempotency.
4. Xác nhận Pod có PV zonal trong AZ-a **không nhất thiết reschedule** sang AZ-b.
5. Khôi phục AZ-a, đo catch-up, RPO/RTO, age of oldest event và business correctness.

Nếu queue members phân bố **2 tại AZ-a, 1 tại AZ-b**, dù có Kubernetes Pod ở AZ-c thì queue **mất majority** khi AZ-a down. Bắt buộc kiểm tra **replica placement**, không chỉ Pod count.

### Lab E — Storage attach lỗi

Chỉ dùng fault injection được kiểm soát trên test cluster. Quan sát `Multi-Attach`, PVC events và CSI logs. Không cưỡng ép detach volume thật khi old process vẫn có thể ghi; xác minh fencing rồi để CSI xử lý theo runbook.

## 24. Troubleshooting: lỗi deployment/state/storage điển hình

| Triệu chứng | Nghi ngờ trước | Nguồn kiểm chứng | Hướng xử lý |
|---|---|---|---|
| Pod Pending | Thiếu CPU/RAM, anti-affinity, không đủ AZ | Pod Events, node zone labels | Cấp capacity đúng miền |
| PVC Pending | StorageClass sai/CSI lỗi/WaitForFirstConsumer | `describe pvc`, SC | Sửa topology/provisioner, không xóa vội |
| Multi-Attach | Disk còn gắn old host | CSI Events, node state | Fencing/detach đúng quy trình |
| CrashLoopBackOff | OOM, data dir permissions, cookie/identity | Pod describe, logs | Chẩn đoán, giữ nguyên data |
| 3 Pods Running, chỉ 2 RabbitMQ nodes | DNS, discovery, cookie, inter-node port | cluster_status, logs | Khôi phục cluster network/auth |
| Startup mắc ở Pod 0 | OrderedReady chờ Readiness phụ thuộc Khepri majority | StatefulSet policy, probes | Review Parallel via Operator |
| PDB chặn drain | Một Pod unavailable/critical | PDB, quorumStatus | Khôi phục quorum trước |
| preStop chờ dài | Member đang quorum-critical | Operator logs, quorum_status | Tránh force-delete |
| Pod không mount PV sau đổi AZ | PV nodeAffinity/binding cố định | PV/Pod Events | Đúng AZ hoặc recovery quy trình |
| Publish timeout, Service Ready | Queue thiếu majority, disk/memory alarms | quorum_status, broker metrics | Sửa resource/majority + app outbox |
| Messages biến mất sau recreate | EmptyDir, PV bị thay, TTL, overflow, purge | PVC/PV history, policies | Restore/replay, xác minh nguyên nhân |
| AZ outage kéo cả cluster down | Pods/members cùng failure domain | Pod zones + queue membership | Sửa placement + DR |

```bash
kubectl -n messaging describe pod orders-rmq-server-1
kubectl -n messaging get pvc -o wide
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n messaging describe pdb orders-rmq-pdb
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
```

**Không coi Pod Running là queue healthy**. Pod Running nghĩa container sống; PVC Bound là storage đã bind; RabbitMQ cluster_status mới xác định membership, còn quorum_status xác định majority của queue cụ thể.

## 25. Case study: cùng ba RabbitMQ Pods, ba kết quả khác nhau

### Case A — Ba Pod trên một host

Giả sử team tạo `RabbitmqCluster.spec.replicas: 3` nhưng **không có pod anti-affinity**, Kubernetes đặt cả ba Pods lên host `worker-01`. Mỗi Pod có PVC riêng, quorum queue cũng có ba members trên ba RabbitMQ nodes.

```text
worker-01, AZ-a
  rabbitmq-server-0 -> PVC-0
  rabbitmq-server-1 -> PVC-1
  rabbitmq-server-2 -> PVC-2

worker-02, AZ-b: trống
worker-03, AZ-c: trống
```

**Sự cố:** host `worker-01` mất điện. Mất cùng lúc **ba RabbitMQ members**, không còn majority. Việc có “3 replicas” trên Kubernetes không tạo ra availability cần thiết. **Sửa:** required pod anti-affinity theo hostname và spread theo AZ; quan sát placement sau mỗi scheduling/reconciliation; kiểm tra queue replicas sau khi Pod placement đã đúng.

### Case B — Ba Pod, ba AZ; chỉ một queue replica

Pods trải đúng ba AZ, nhưng application dùng **nonreplicated classic queue** và message store của queue nằm trên node AZ-a.

**Sự cố:** AZ-a mất; Pods ở AZ-b/c vẫn Running và cluster metadata có thể còn healthy, nhưng classic queue đó **không có bản dữ liệu trên AZ-b/c để trở thành leader thay thế**. **Sửa:** chọn quorum queue/stream theo yêu cầu durability/HA, member count đủ majority, và thực hành publisher confirms/recovery. Không suy data HA từ cluster metadata replication.

### Case C — Ba Pod, ba AZ; quorum queue ba members

Pods ở AZ-a/b/c, queue `orders.created.q` có ba members trên đúng ba nodes:

```text
AZ-a: RabbitMQ A — quorum leader
AZ-b: RabbitMQ B — follower
AZ-c: RabbitMQ C — follower
```

Khi AZ-a mất, B/C có thể tạo **2/3 majority** và elect leader mới. Tuy nhiên:

- Client connected tới A cần reconnect tới B/C.
- Publisher chưa nhận confirm sẽ có kết quả **UNKNOWN** (dù message có thể đã lưu), cần retry idempotent.
- Consumer processing trước ACK có thể redeliver; cần inbox/dedup.
- PVC-A là zonal, có thể không reattach tới AZ-b/c. Hệ thống cần hoạt động nhờ **remaining members**.
- Nếu đúng lúc này operator drain tiếp B, queue lại mất majority; PDB/quorum checks phải chặn voluntary disruption.

**Bài học:** kiến trúc chịu mất một AZ không có nghĩa **không có thời gian gián đoạn, không có retry, không có duplicate**. HA là khả năng **phục hồi và tiếp tục với majority**, không phải exactly-once end-to-end.

### Case D — Ba Pods cùng AZ nhưng ba “regional” PersistentVolumes

Giả sử storage backend sao chép dữ liệu block storage qua AZ, nhưng cả ba RabbitMQ Pods vẫn chạy cùng một AZ. Dù volumes có sao lưu nhiều nơi, sự cố mất AZ đó khiến ba broker processes biến mất cùng lúc; **không còn Raft members online** để xử lý message. Storage durability có thể hỗ trợ khôi phục về sau, **không thay được live broker replica distribution**. Bảo vệ availability cần **cả compute placement lẫn data replica/member placement**.

### Case E — Một Pod đang Pending, operator không tạo PVC mới

Với StorageClass `WaitForFirstConsumer`, PVC có thể chờ vì scheduler chưa tìm được eligible host/AZ do strict spread/resource requests. Nếu operator không cấp PV lập tức, đó **có thể đúng thiết kế**; không nên xóa claim hoặc đổi StorageClass sang `Immediate` chỉ để nó `Bound` sớm hơn. Trước hết kiểm tra `describe pod`, `describe pvc` và các điều kiện zone/resource; mục tiêu là **đạt placement an toàn**, không phải cải thiện số PVC Bound bằng mọi giá.

## 26. Runbook ngắn cho production: khi Pod/PV/AZ có vấn đề

### Phân loại trước khi hành động

```mermaid
flowchart TD
    S["Một RabbitMQ Pod không Ready"] --> A{"Kubernetes Pod Pending?"}
    A -->|Có| P["Đọc Pod Events, resources, affinity, zone"]
    P --> V{"PVC Pending hoặc Multi-Attach?"}
    V -->|Có| CSI["Đọc CSI/PV nodeAffinity, old host fencing\nKHÔNG xóa PVC tùy tiện"]
    V -->|Không| SCHED["Sửa placement/capacity/DNS policy"]
    A -->|Không| B["Container Running/CrashLoop?"]
    B --> C["Kiểm tra OOM, data directory permission,\nsecrets, peer discovery, RabbitMQ logs"]
    C --> Q{"Quorum majority còn không?"}
    CSI --> Q
    SCHED --> Q
    Q -->|Còn| SAFE["Giữ nodes còn sống, xử lý từng node\nđợi member catch-up"]
    Q -->|Mất| DR["Chuyển DR/runbook phục hồi dữ liệu,\nkhông force-reset/force-delete"]
    SAFE --> VERIFY["Xác minh confirms, ACK, backlog, eventId"]
    DR --> VERIFY
```

### Bước 1 — Cố định ngữ cảnh

Ghi rõ **timestamp UTC, Kubernetes context/namespace, Pod ordinal, node/zone, PV name/StorageClass, RabbitMQ broker/operator versions, queue type, member count, app release**. Giữ logs/events và health snapshots trước khi áp lệnh làm thay đổi tài nguyên.

### Bước 2 — Xác định phạm vi mất quorum

Dùng RabbitMQ nodes còn hoạt động để kiểm tra `cluster_status`, `quorum_status` của queues quan trọng, `quorumStatus` nếu operator hỗ trợ. Nếu queue hoặc Khepri metadata không có majority, ưu tiên **giữ an toàn hai nodes còn sống** (nếu có), tạm dừng maintenance khác và chuyển escalation cho RabbitMQ/platform owners.

### Bước 3 — Chọn nhánh xử lý

| Nhánh | Hành động |
|---|---|
| Pod Pending do affinity/zone | Bổ sung eligible capacity hoặc review constraint theo HA design |
| PVC chờ WaitForFirstConsumer | Sửa scheduler blocking trước; không bypass topology binding |
| Multi-Attach, old node vẫn có thể ghi | Fencing old node rồi CSI detach/reattach đúng runbook |
| Broker crash do OOM/permission | Sửa memory/securityContext và giới hạn workload, không xóa data |
| Một RabbitMQ member mất vĩnh viễn | Cluster Operator/RabbitMQ member replacement có kiểm soát |
| Queue mất majority | Khôi phục members hợp lệ hoặc DR restore/replay có RPO chấp nhận |
| Mất AZ nhưng còn majority | Giữ 2/3, theo dõi services/outbox/catch-up; không drain thêm |
| Mất region | DR sang **cluster riêng** theo runbook có routing/replication/reconciliation |

### Bước 4 — Xác minh business correctness

- Node/zone/PVC placement đúng và ổn định.
- Cluster membership/quorum queue leaders/replicas healthy.
- Không memory/disk alarms; publisher confirms/returns bình thường.
- Queue Ready/Unacked và oldest message age phục hồi về SLO.
- Consumer business commits/ACK và duplicate suppression phù hợp.
- Outbox pending, DLQ, retry backlog được xử lý theo chính sách.
- RPO/RTO thực tế và thời gian ảnh hưởng được ghi nhận.

### Bước 5 — Postmortem

Xác định lỗi nằm ở **storage, scheduler, node capacity, AZ design, RabbitMQ replica placement, operator lifecycle, app reconnect hay downstream processing**. Sửa bằng IaC và test định kỳ. Không kết luận “Kubernetes gây mất message” khi chưa đối chiếu confirm/ACK/outbox và queue topology.

## 27. Các anti-pattern nguy hiểm

| Anti-pattern | Vì sao sai | Thay thế |
|---|---|---|
| Dùng Deployment 3 replicas với `emptyDir` cho production broker | Pod data mất khi recreate, identity không ổn định | StatefulSet/Cluster Operator và PVC riêng |
| Ba RabbitMQ Pods cùng một data directory RWX | Race/corruption/identity conflicts | Một data dir/PVC riêng mỗi node |
| Ba Pods ở cùng một host | Host failure lấy cả majority | Required host anti-affinity |
| Ba Pods ở hai AZ (2+1) rồi khẳng định chịu mọi AZ loss | Mất AZ chứa 2 pods làm mất majority | Ba AZ và kiểm tra queue members |
| Pods ở ba AZ nhưng queue chỉ một member | Queue data không replicated | Quorum queue/stream đúng member count |
| Tin queue 3 members sẽ tự chọn mỗi AZ trong mọi version | Placement có thể không AZ-aware | Kiểm tra member placement; version-supported AZ policy |
| Dùng `Immediate` storage trên zonal disk mà bỏ scheduler topology | PVC có thể bind sai AZ | `WaitForFirstConsumer` khi CSI hỗ trợ |
| PVC Pending → xóa và tạo mới ngay | Có thể xóa PV/data | Describe Pod/PVC/CSI trước |
| Multi-Attach → force detach ngay | Old writer có thể còn chạy | Fencing và CSI runbook |
| RWO nghĩa không bao giờ có hai Pods cùng mount | RWO là **per node**, không phải per Pod | PVC riêng/RWOP nếu driver hỗ trợ |
| `reclaimPolicy: Retain` được coi là backup | Disk giữ nguyên lỗi/corruption | Backup/restore đã kiểm thử |
| Chụp snapshot các PVC bất kỳ lúc đang ghi | Các Raft members có thể không đồng bộ thời điểm | Coordinated RabbitMQ backup/DR |
| `export_definitions` được coi là sao lưu messages | Definitions chỉ là topology | Message data backup/replay/outbox |
| PDB `maxUnavailable=1` bảo vệ khỏi AZ outage | PDB chỉ voluntary disruptions | AZ-aware member placement |
| Force-delete Pod quorum-critical | Bỏ preStop, mất majority/data safety | Chờ quorum/replica catch-up |
| Dùng OrderedReady + readiness chờ Khepri majority | Có thể deadlock toàn cluster startup | `Parallel` qua Operator-supported approach |
| Liveness fail khi một quorum queue thiếu leader | Restart thêm nodes còn sống, làm outage tệ hơn | Probe phù hợp + quorum alert riêng |
| Edit trực tiếp StatefulSet do Operator tạo | Reconcile ghi đè, drift | Chỉnh RabbitmqCluster CR |
| Scale 3→1 để tiết kiệm khi idle | Mất majority, Operator constraints | Capacity/scale policy đúng version |
| Ba Pod healthy là publisher confirms được | Queue có thể không có leader/majority | Quorum/confirm/return metrics |
| Mất PV thì gắn disk rỗng như node cũ | Mất data/node identity | Member replacement/restore theo runbook |
| Một cluster qua WAN để DR | Consensus/network latency/partition risk | Cluster riêng, Federation/Shovel/outbox |
| Gỡ TLS verification để Pod Ready | Mất xác thực peer, rủi ro MITM | Sửa CA/SAN/cert |

## 28. Câu hỏi tự kiểm tra

1. Vì sao RabbitMQ không nên dùng Deployment + `emptyDir` cho workload lưu message bền vững?
2. StatefulSet đảm bảo những loại danh tính nào cho Pod?
3. Mỗi RabbitMQ node trong cluster cần dùng cùng PVC hay PVC riêng?
4. Kubernetes Pod replicas có đồng nghĩa queue data replicas không?
5. Quorum queue ba members cần bao nhiêu member còn hoạt động?
6. Vì sao ba Pods ở hai AZ phân bố 2+1 không chịu được mất bất kỳ AZ nào?
7. Vì sao ba Pods trải ba AZ chưa chắc mọi quorum queue đều AZ-aware?
8. StorageClass `WaitForFirstConsumer` giúp tránh loại deadlock/scheduling conflict nào?
9. PVC/PV ở AZ-a có tự mount lại trên Pod ở AZ-b không?
10. `ReadWriteOnce` giới hạn theo Pod hay theo node? `ReadWriteOncePod` khác gì?
11. Khi có Multi-Attach, điều gì phải kiểm tra trước khi detach disk?
12. Vì sao không cho ba brokers dùng chung một RWX data directory?
13. `reclaimPolicy: Retain` có thay backup không?
14. Khi PVC Pending, nên xem thông tin gì trước khi xóa?
15. Pod `Running` có chứng minh RabbitMQ node joined cluster không?
16. Cần dùng lệnh nào kiểm tra RabbitMQ cluster membership và quorum queue members?
17. PDB `maxUnavailable: 1` bảo vệ trước những loại disruption nào?
18. PDB có chặn AZ outage hoặc force-delete Pod không?
19. Tại sao một node có thể bị đánh dấu quorum-critical dù hai Pods khác Ready?
20. Vì sao `OrderedReady` có thể gây deadlock lúc restart toàn cluster Khepri?
21. `Parallel` pod management có làm mất yêu cầu Raft majority không?
22. Liveness probe phụ thuộc mọi queue đều có quorum có thể gây nguy hiểm gì?
23. Sự khác nhau giữa memory high watermark của RabbitMQ và Kubernetes OOM kill?
24. Definitions export của RabbitMQ có chứa message data không?
25. Vì sao copy/snapshot data directories khi broker còn ghi có rủi ro inconsistency?
26. Nếu một RabbitMQ PV hỏng nhưng hai quorum members còn tốt, nên làm gì trước tiên?
27. Điều gì xảy ra với AMQP connection khi Pod đang giữ TCP socket bị restart?
28. Publisher chưa nhận confirm trước khi node failover là ACK, NACK hay UNKNOWN?
29. Vì sao consumer cần idempotency sau node/zone failure?
30. Vì sao ba node trong một cluster không giải quyết được DR nếu mất cả region?
31. TopologySpreadConstraints `minDomains:3` có thể khiến Pod Pending khi thiếu một AZ vì sao?
32. Khi rolling upgrade, vì sao phải đợi replica catch-up trước khi dừng Pod kế tiếp?
33. Điều gì khác nhau giữa một PVC Bound và một quorum queue đã healthy?
34. Vì sao nên scrape RabbitMQ Prometheus metrics trên từng Pod thay vì một Service VIP?
35. Một triển khai stateful thành công phải có những bằng chứng gì ngoài 3/3 Pods Ready?

**Gợi ý đáp án:** (1) mất data/identity khi recreate; (2) stable ordinal/DNS/storage association; (3) PVC/data dir riêng; (4) không; (5) 2/3; (6) AZ chứa 2 members mất majority; (7) queue placement là một lớp khác; (8) provision disk ở AZ không khớp Pod placement; (9) thường không với zonal block disk; (10) RWO per node, RWOP per Pod khi CSI hỗ trợ; (11) old host fencing và CSI; (12) corruption/locking/identity; (13) không; (14) Pod Events, StorageClass, CSI/PV/zone; (15) không; (16) `rabbitmq-diagnostics cluster_status`, `rabbitmq-queues quorum_status`; (17) voluntary eviction; (18) không; (19) queue group có thể mất majority nếu node đó dừng; (20) Pod 0 chờ majority, controller chờ Pod 0 Ready trước khi tạo peers; (21) không; (22) restart storm dẫn tới mất thêm majority; (23) broker backpressure vs process vượt cgroup limit; (24) không; (25) các replicas/logs snapshot không đồng bộ; (26) giữ majority và dùng member replacement/restore đúng runbook; (27) socket đứt, client phải reconnect; (28) UNKNOWN; (29) redelivery/duplicate; (30) cùng failure domain region; (31) thiếu eligible zones theo hard spread; (32) không làm mất quorum khi bảo trì; (33) binding storage vs Raft leader/member state; (34) tránh bỏ sót node-local metrics; (35) Pod-to-AZ/PVC/PV mapping, queue members/majority, SLO/confirm/ACK, restore drill.

## 29. Ghi nhớ

- RabbitMQ là **stateful workload**: broker node có identity và dữ liệu. Ưu tiên **RabbitMQ Cluster Operator → StatefulSet → PVC riêng/Pod** thay vì Deployment chia sẻ một data directory.
- **Ba RabbitMQ Pods không bằng ba message replicas**. Quorum queues/streams mới có group leader/followers; majority được tính theo **queue members**.
- Để chịu mất một **AZ**, cần **cả Pods lẫn quorum members** trải trên ba AZ với mạng nội vùng ổn định; pod anti-affinity và topology spread giúp Kubernetes scheduling nhưng không tự biết queue member layout.
- `WaitForFirstConsumer` liên kết **PV provisioning với Pod scheduling topology**; zonal PV không thể tự do di chuyển qua AZ, và Multi-Attach cần fencing.
- `ReadWriteOnce` thường chỉ cho một node ghi volume; không dùng cùng PVC/data directory cho nhiều brokers. PVC Bound không phải data backup.
- PDB giới hạn **voluntary disruptions**, còn RabbitMQ quorum-critical/preStop giúp bảo vệ replicated features khi bảo trì; không force-delete/force-reset khi chưa đánh giá data safety.
- Với RabbitMQ **4.3+ Khepri**, tránh startup deadlock do `OrderedReady` và readiness chờ majority; kiểm tra `Parallel` trên StatefulSet được operator quản lý.
- PersistentVolume và queue replication **không thay backup/DR**. Definitions không chứa messages; snapshot message store cần consistency plan và restore testing.
- Java/Spring AMQP phải có publisher confirms, mandatory returns, durable outbox, consumer ACK sau commit và idempotency để chịu reconnect/redelivery.
- Chỉ tuyên bố deployment đạt HA khi có **Pod-to-AZ, PVC/PV, queue member majority, client recovery, monitoring và disaster drill evidence**, không chỉ “3/3 Pods Running”.

## Tài liệu tham khảo

- [RabbitMQ — Using the Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): `RabbitmqCluster`, persistence, resources, affinity, TLS, PDB, overrides.
- [RabbitMQ — Cluster Operator Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status): `quorumStatus`, safe maintenance và quorum-critical nodes.
- [RabbitMQ — Troubleshooting the Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator): Pending Pod/PVC, node replacement, preStop và force-delete warnings.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): metadata, quorum, pod management `Parallel`, node restarts.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): majority, leader/member placement và AZ-aware placement trong phiên bản hỗ trợ.
- [RabbitMQ — Cluster Partitions](https://www.rabbitmq.com/docs/partitions): Khepri từ 4.3 và Raft majority/leader elections.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): node count, compute, memory, storage/network sizing.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs messages và backup data consistency.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher confirms, consumer ACK/recovery, replicated queues.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): node/queue state và metrics.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): Pod identity, volume claim templates, pod management policy và retention.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): `WaitForFirstConsumer`, provisioners, reclaim policy.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC lifecycle, node affinity, binding/retention.
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): `maxSkew`, `minDomains`, zone scheduling.
- [Kubernetes — Pod Affinity and Anti-Affinity](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): hostname/zone affinity và placement controls.
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary vs involuntary disruptions và PDB.
- [Kubernetes — Storage Volumes / Access Modes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#access-modes): RWO, RWOP và attach semantics.
- [RabbitMQ — Spring/Java Client Reliability](https://www.rabbitmq.com/client-libraries/java-api-guide): recovery, confirms và client endpoint handling.
