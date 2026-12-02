# Pod disruption budget và quy trình bảo trì từng node RabbitMQ

## Mục tiêu bài học

Một cluster RabbitMQ có ba node chạy trên Kubernetes có thể tiếp tục phục vụ phần lớn workload khi một node cần bảo trì, **nhưng chỉ khi topology, số replica còn online và năng lực của các node còn lại cho phép**. Kubernetes `PodDisruptionBudget` (PDB) giúp hạn chế việc nhiều pod cùng bị *evict* trong các hoạt động bảo trì tự nguyện. RabbitMQ còn có cơ chế kiểm tra **quorum-critical**, **maintenance mode** và **graceful shutdown** để ngăn thao tác mất an toàn với quorum queues, streams hoặc metadata store sử dụng đồng thuận.

Nếu phối hợp sai, ví dụ đặt PDB nhưng dùng lệnh force-delete, tắt hai pod cùng lúc, giảm `terminationGracePeriodSeconds` tùy tiện hoặc bắt đầu bảo trì khi một replica đã offline, ứng dụng Java/Spring AMQP vẫn có thể mất kết nối, publisher confirm timeout, consumer ngừng nhận hoặc một quorum queue trở nên không khả dụng.

Bài thuộc chương **Triển khai** của module RabbitMQ. Sau bài này, bạn có thể:

1. Phân biệt **Kubernetes node drain**, **RabbitMQ node drain**, **PDB**, **preStop hook** và **readiness**.
2. Khai báo PDB chính xác cho `RabbitmqCluster` ba node, quan sát `disruptionsAllowed` và hiểu giới hạn của PDB.
3. Kiểm tra **quorum health** của RabbitMQ trước khi bảo trì từng node; không đánh đồng số pod Ready với đa số replica của từng queue.
4. Thực hiện **một-at-a-time maintenance** trên Kubernetes/Cluster Operator và hiểu khác biệt của VM/systemd.
5. Xây dựng các điểm **go/no-go**, kiểm tra sau restart, rollback khi gián đoạn kéo dài, và quan sát tác động tới publisher/consumer.
6. Thiết kế bài test staging để chứng minh còn quorum, dữ liệu không bị xử lý trùng và mục tiêu phục hồi đạt yêu cầu.

> **Phạm vi:** Ví dụ tập trung RabbitMQ 4.x, Kubernetes API `policy/v1` và RabbitMQ Cluster Operator. Hành vi hook, CRD fields và cấu hình mặc định có thể phụ thuộc version Operator. Trước khi vận hành production, cần kiểm tra cấu hình **đã sinh ra thực tế** trong StatefulSet/Pod và release notes của RabbitMQ/Kubernetes.

## 1. Một thao tác bảo trì liên quan nhiều lớp khác nhau

```text
              Người vận hành / automation
                        |
        +---------------+----------------+
        |                                |
  Kubernetes control plane        RabbitMQ Cluster Operator
        |                                |
  PodDisruptionBudget              RabbitmqCluster CR
        |                         StatefulSet / PVC
     Eviction API                        |
        |                          Pod lifecycle
   kubectl drain NODE            preStop / termination
        |                                |
        +----------------+---------------+
                         |
                  RabbitMQ node A
             quorum checks / drain / stop
                         |
                  Broker cluster B, C
                         |
              Java / Spring AMQP clients
             reconnect / confirms / ack
```

Bốn thuật ngữ cần phân biệt:

| Thuật ngữ | Ai điều khiển? | Bảo vệ điều gì? | Điều **không** bảo đảm |
| --- | --- | --- | --- |
| **PodDisruptionBudget** | Kubernetes Eviction API | Giới hạn **eviction tự nguyện** của các pod khớp selector | Không kiểm tra từng quorum queue; không chống mọi node failure; không trực tiếp giới hạn StatefulSet rolling update |
| **`kubectl drain <K8S_NODE>`** | Kubernetes | Cordon node, yêu cầu evict workload và đợi graceful termination | Không tự chuyển RabbitMQ queue leader hoặc khôi phục quorum |
| **RabbitMQ `rabbitmq-upgrade drain`** | RabbitMQ CLI | Đưa **broker node** vào maintenance mode, ngừng nhận client và cố chuyển quorum queue leaders | Không cordon/evict Kubernetes pod; không tự thay đổi PDB hay Kubernetes scheduling |
| **preStop hook + termination grace** | Kubelet và Pod/Operator | Cho phép ứng dụng thực hiện bước dừng an toàn trước khi process bị kết thúc | Không thể ngăn mất điện/VM crash và có giới hạn thời gian hữu hạn |

**Không nhầm hai lệnh cùng tên "drain":** `kubectl drain` áp dụng cho **Kubernetes worker node** và làm việc qua Eviction API; `rabbitmq-upgrade drain` áp dụng cho **RabbitMQ broker node** và làm việc bên trong RabbitMQ.

Trong Kubernetes có Operator, **thông thường ưu tiên cơ chế Kubernetes-native và hook Operator đã cung cấp**, không tự chạy chuỗi delete/restart không phối hợp. Đường VM/systemd có thể sử dụng `rabbitmq-upgrade drain` trực tiếp như một bước trong runbook riêng.

## 2. Điều kiện tiên quyết: quorum thực của queue, stream và metadata

Giả sử cluster ba node:

```text
                     RabbitMQ cluster orders-rmq
                  +---------------------------------+
                  |                                 |
                  |  orders-rmq-server-0 (Node A)   |
                  |       quorum leader Q           |
                  |                                 |
                  |  orders-rmq-server-1 (Node B)   |
                  |       quorum follower Q         |
                  |                                 |
                  |  orders-rmq-server-2 (Node C)   |
                  |       quorum follower Q         |
                  +---------------------------------+

Quorum queue Q có replica set {A, B, C}
Raft majority = floor(3/2) + 1 = 2 replica online
```

Nếu B và C khỏe, dừng A có thể làm leader election và queue tiếp tục hoạt động với 2/3 replica sau thời gian gián đoạn ngắn. Nhưng nếu C đã offline, dừng A sẽ để lại B (1/3), **không còn quorum**. PDB và readiness có thể giúp phát hiện mức độ thiếu pod, nhưng an toàn cuối cùng phải kiểm tra **replica set của từng queue/stream và thành phần nội bộ**.

| Số replica online của queue Q | Khả năng ghi an toàn với nhóm 3 replicas | Hành động bảo trì |
| --- | --- | --- |
| **3/3** | Có đa số, dự kiến chịu được một replica mất | Có thể **xem xét** dừng một node sau preflight |
| **2/3** | Vẫn có đa số, nhưng đã mất dự phòng | **Không dừng thêm** node chứa một replica còn online |
| **1/3** | Không có đa số | Dừng maintenance và phục hồi quorum |
| **0/3** | Không có replica online | Recovery/incident theo runbook, không rolling maintenance |

Một RabbitMQ cluster có ba pod **không mặc nhiên** làm mọi queue có ba replica. Queue có thể là classic queue không replicated, quorum queue chỉ có một replica hoặc replica set lệch placement. Quorum queues và streams có nhóm replicas **riêng**; cấu hình metadata store (ví dụ Khepri) cũng cần quorum riêng.

### 2.1. Không nhầm Availability và Consistency

Quorum queue dùng đồng thuận để giữ an toàn dữ liệu. Khi không có majority, không thể ép phía thiểu số tiếp tục commit như bình thường. Hành động "giảm replica/force-delete để unblock" có thể làm dữ liệu không thể phục hồi.

Bảo trì một node chỉ là **điều kiện cần**, chưa đủ: hai node còn lại phải có CPU, RAM, disk IOPS, network và FD headroom để gánh connections, leader changes, quorum replication và backlog.

## 3. PodDisruptionBudget: ý nghĩa, quyền hạn và giới hạn

`PodDisruptionBudget` là đối tượng Kubernetes `policy/v1` chọn một nhóm pod bằng label selector, rồi khai báo **một trong hai** ràng buộc:

- `minAvailable`: ít nhất bao nhiêu pod được tính là healthy/available sau eviction.
- `maxUnavailable`: nhiều nhất bao nhiêu pod có thể unavailable sau eviction.

Đối với cluster ba pod và đích bảo trì một node/lần, hai ví dụ thường có ý nghĩa tương đương:

```yaml
# Biến thể A — chọn một trong hai, không dùng đồng thời:
spec:
  minAvailable: 2
```

```yaml
# Biến thể B — dùng trong manifest đầy đủ ở phần sau:
spec:
  maxUnavailable: 1
```

Ví dụ `maxUnavailable: 1` thường dễ hiểu hơn khi replica count thay đổi. **Không đặt cùng lúc `minAvailable` và `maxUnavailable`**. Kubernetes tính budget bằng trạng thái pod và số replicas dự kiến của workload controller. Với giá trị phần trăm, Kubernetes có **quy tắc làm tròn lên**, vì vậy khi cần chính xác "một pod" nên dùng số nguyên.

### 3.1. Điều gì PDB có thể và không thể ngăn?

| Sự kiện | PDB có giới hạn trực tiếp? | Giải thích |
| --- | --- | --- |
| `kubectl drain` worker node dùng Eviction API | **Có** | Eviction bị từ chối/tạm đợi nếu vượt budget |
| Voluntary evict qua API | **Có** | PDB được kiểm tra tại Eviction API |
| Một node vật lý/VM hỏng đột ngột | **Không** | Đây là gián đoạn ngoài ý muốn; có thể mất pod dù budget = 0 |
| OOMKilled/container crash | **Không** | PDB không phòng ngừa process chết |
| `kubectl delete pod` trực tiếp | **Không bảo đảm** | Direct deletion không đi qua cơ chế kiểm soát eviction như drain |
| Force delete `--grace-period=0 --force` | **Không** | Có thể bỏ qua graceful shutdown và làm mất quorum |
| StatefulSet/Deployment rolling update | **Không trực tiếp giới hạn** | Update controller có chiến lược riêng; các pod unavailable vẫn có thể làm giảm budget |
| RabbitMQ queue có một replica | **Không làm queue thành HA** | PDB không sao chép message hoặc thêm quorum replicas |

**Kết luận:** PDB là **hàng rào chống nhiều voluntary evictions**, không phải cơ chế high availability đầy đủ. Kết hợp với replica placement/quorum check, StatefulSet update strategy, Operator preStop, đúng storage và client recovery.

### 3.2. Healthy pods, budget còn lại và tính toán thực tế

Giả sử `spec.replicas = 3`, PDB `maxUnavailable = 1`:

| Trạng thái pods | Budget dự kiến | Có nên bảo trì thêm một node? |
| --- | --- | --- |
| 3 Ready và PDB observed state mới | `disruptionsAllowed = 1` | Có thể tiến hành **nếu RabbitMQ quorum check PASS** |
| 2 Ready, 1 chưa Ready | `disruptionsAllowed = 0` | **Không** |
| 1 Ready, 2 chưa Ready | `disruptionsAllowed = 0` | Incident, không bảo trì |
| 3 Ready nhưng một quorum replica bị lỗi | PDB có thể vẫn cho phép 1 | **Không** dựa riêng PDB; kiểm tra quorum thực |

`disruptionsAllowed` là số eviction được phép **ở thời điểm PDB controller quan sát**, không phải cam kết cho tương lai. Xem thêm `currentHealthy`, `desiredHealthy`, `expectedPods` và `observedGeneration`; nếu chưa đồng bộ, chờ và kiểm tra lại.

### 3.3. Cẩn thận selector và chính sách eviction pod unhealthy

Trong `policy/v1`, **selector rỗng** có thể khớp **toàn bộ pod trong namespace**. Vì vậy không deploy PDB với `selector: {}` hoặc label không được xác minh.

PDB có `unhealthyPodEvictionPolicy`, ví dụ `IfHealthyBudget` và `AlwaysAllow`. Kubernetes khuyến nghị cân nhắc `AlwaysAllow` để có thể evict pod lỗi trong hoạt động drain. Tuy nhiên, với RabbitMQ, một pod "NotReady" có thể vẫn chứa replica quan trọng; **không sử dụng chính sách này như cách bỏ qua quorum check**. Nếu dùng Operator, để hook và live quorum check tiếp tục bảo vệ, và chỉ thay policy sau khi hiểu rõ tác động.

## 4. Tạo PDB cho RabbitMQ Cluster Operator

Giả sử custom resource RabbitMQ tên `orders-rmq` trong namespace `messaging`. Trước tiên kiểm tra pod labels:

```bash
kubectl -n messaging get pods --show-labels
kubectl -n messaging get rabbitmqclusters orders-rmq
kubectl -n messaging get statefulsets
```

Để ý label do **Operator thực sự sinh ra**. Tài liệu RabbitMQ Cluster Operator sử dụng label selector `app.kubernetes.io/name: <RabbitmqCluster resource name>`. Ví dụ sau giả định các pod của cluster có label:

```text
app.kubernetes.io/name=orders-rmq
```

PDB manifest:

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

**Chỉ tạo PDB khi selector đã được xác minh khớp đúng các pod RabbitMQ dự định bảo vệ.** Không chỉ suy selector từ tên StatefulSet, và không tạo nhầm PDB áp dụng cho ứng dụng Java/Spring AMQP thay vì broker.

Kiểm tra/áp dụng:

```bash
# Xem trước: thao tác đọc/đánh giá trên cluster, không xóa pod
kubectl -n messaging get pods \
  -l app.kubernetes.io/name=orders-rmq -o wide

# Nếu manifest được lưu có kiểm soát:
kubectl apply -f rabbitmq-pdb.yaml

# Kiểm tra budget thực tế và các điều kiện
kubectl -n messaging get pdb orders-rmq-pdb
kubectl -n messaging describe pdb orders-rmq-pdb
kubectl -n messaging get pdb orders-rmq-pdb -o yaml
```

Khi chọn 3 pod, kỳ vọng trước maintenance là:

```text
NAME              MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS
orders-rmq-pdb    N/A             1                 1
```

Đây là **output minh họa**, không phải kết quả đã chạy trên cluster thật.

**Không mặc định PDB đã tồn tại chỉ vì RabbitmqCluster CR được tạo.** Tài liệu Operator mô tả việc tạo PDB là **tùy chọn** và có thể do người quản trị tạo. Kiểm tra `kubectl get pdb` rồi mới dựa vào bảo vệ đó.

## 5. RabbitMQ Cluster Operator: preStop và termination grace

PDB chỉ biết pod availability, còn Operator phải phối hợp dừng **RabbitMQ process**. RabbitMQ Cluster Operator quản lý StatefulSet, PVC và các pod theo vòng đời stateful. Theo tài liệu Operator/Upgrade hiện hành:

- StatefulSet do Operator sinh có **preStop hook** phục vụ graceful termination và quorum-aware shutdown.
- Quy trình preStop bao gồm chờ điều kiện **online quorum plus one** để không làm queue/stream mất đa số khi node này tắt.
- `terminationGracePeriodSeconds` cho phép hook có đủ thời gian. Tài liệu Operator nêu **giá trị mặc định 604800 giây (7 ngày)** để không hết hạn khi vẫn phải chờ quorum; đây là thời hạn bảo vệ, **không** có nghĩa shutdown bình thường mất bảy ngày.
- Operator thường dùng **TCP readiness probe tại AMQP port** và không thêm liveness probe; một readiness check quá sâu có thể tạo vòng bế tắc khi cluster đang boot/rolling restart.

### 5.1. Vì sao termination grace phải đủ dài?

```mermaid
sequenceDiagram
    participant O as Operator / kubectl
    participant K as Kubelet
    participant P as RabbitMQ Pod A
    participant C as RabbitMQ Nodes B,C

    O->>K: Eviction / termination Pod A
    K->>P: Chạy preStop hook
    P->>C: Kiểm tra quorum queue/stream online
    alt Đủ quorum nếu A dừng
        C-->>P: An toàn để rời cluster tạm thời
        P-->>K: preStop hoàn tất
        K->>P: Gửi tín hiệu dừng và chờ graceful termination
    else A là quorum-critical
        C-->>P: Không đủ quorum nếu A dừng
        Note over P,K: preStop chờ để bảo vệ dữ liệu
        Note over O: Operator phải phục hồi quorum trước
    end
```

Nếu một node khác đang down và Pod A là thành viên cuối giúp queue đủ majority, hook có thể **đợi lâu**. Đây là tín hiệu an toàn, không phải lý do mặc định để dùng `kubectl delete pod --force --grace-period=0`.

### 5.2. Kiểm tra cấu hình đã được Operator sinh

```bash
# Xem RabbitmqCluster và trạng thái Operator
kubectl -n messaging get rabbitmqclusters orders-rmq -o yaml

# Kiểm tra StatefulSet thực tế, không tự chỉnh trực tiếp
kubectl -n messaging get statefulsets
kubectl -n messaging get statefulset orders-rmq-server -o yaml

# Xem lifecycle hook, readiness và termination grace tại Pod
kubectl -n messaging get pod orders-rmq-server-0 -o yaml
```

Tên StatefulSet/Pod là **ví dụ theo mẫu thông thường của Operator**; nếu khác, lấy tên thực từ `kubectl get` trước khi chạy. Những câu lệnh trên **chỉ đọc**, dùng để kiểm chứng cấu hình hiện hành.

**Không** tự chỉnh trực tiếp StatefulSet do Operator quản lý rồi kỳ vọng Operator không reconcile và ghi đè. Khi cần thay resource/termination grace/rolling parameters, cập nhật **RabbitmqCluster CR** bằng trường được Operator version hỗ trợ và kiểm tra lại manifest đã sinh.

### 5.3. `quorumStatus` trong RabbitmqCluster CR

Một số phiên bản Operator cung cấp:

```yaml
status:
  quorumStatus: "ok"
```

Các giá trị thường gặp:

| `status.quorumStatus` | Cách hiểu | Có nên bảo trì? |
| --- | --- | --- |
| `ok` | Không có node quorum-critical được phát hiện | Có thể tiếp tục **live checks** |
| `ok (1 unavailable)` | Có node chưa kiểm tra được | **Điều tra** trước khi dừng thêm |
| `quorum-critical: <pod>` | Pod được nêu nếu dừng sẽ làm mất quorum | **Không dừng pod đó** |
| `quorum-critical: ... (N unavailable)` | Vừa có thành viên critical vừa có node không truy cập được | **Dừng bảo trì**, phục hồi cluster |
| `unavailable` | Không đủ điều kiện xác định quorum / cluster chưa sẵn sàng | **Không bảo trì** |

Xem nhanh (nếu Operator version hỗ trợ field này):

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq \
  -o jsonpath='{.status.quorumStatus}{"\n"}'
```

`quorumStatus` được cập nhật trong reconciliation loops, **không phải real-time**; có thể sai lệch vài phút hoặc unavailable do Management API/TLS/network. Field này là **thông tin hỗ trợ quyết định**, không thay thế `rabbitmq-diagnostics check_if_node_is_quorum_critical` kiểm tra ngay trước hành động. Bản thân field **không chặn pod deletion**; sự bảo vệ đến từ preStop và cách eviction được thực hiện.

## 6. Preflight: những điều phải kiểm tra trước một lần bảo trì

Đặt giả định:

```text
Namespace Kubernetes: messaging
RabbitmqCluster:       orders-rmq
RabbitMQ pods:         orders-rmq-server-0/1/2
Node sắp bảo trì:      orders-rmq-server-0
Kubernetes worker:     worker-a.example.internal
Critical queue:        orders.created.q (quorum, 3 replicas)
```

### 6.1. Kiểm tra Kubernetes và PDB

```bash
kubectl -n messaging get rabbitmqclusters orders-rmq
kubectl -n messaging get pods -o wide \
  -l app.kubernetes.io/name=orders-rmq
kubectl -n messaging get pdb orders-rmq-pdb
kubectl -n messaging describe pdb orders-rmq-pdb

# StatefulSet thật và các điều kiện update/ready
kubectl -n messaging get statefulsets
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp
```

**Go/no-go của Kubernetes:**

- Dự kiến đúng ba pod, tất cả healthy/Ready và PVC đang Bound.
- PDB chọn đúng pod và `disruptionsAllowed >= 1`.
- Không có pod khác `Terminating` hoặc rollout/update đồng thời.
- Kubernetes worker khác đủ resources để schedule replacement Pod và đủ khả năng attach PV/PVC theo topology/zone.
- Không có planned drain/cluster upgrade khác có thể tác động RabbitMQ cùng lúc.

Nếu PDB đã `disruptionsAllowed = 0`, **không tăng `maxUnavailable` để ép bảo trì**. Tìm nguyên nhân pod NotReady, readiness fail, PDB selector, controller replicas, đang có eviction hoặc rollout chưa xong.

### 6.2. Kiểm tra RabbitMQ cluster và quorum live

Trên pod dự kiến dừng, qua `kubectl exec`:

```bash
# Kiểm tra cụm, node names, network partitions, đang bảo trì hay chưa
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl cluster_status

# Kiểm tra cluster resource alarms
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms

# Quan trọng: mã thoát phải thành công trên node DỰ KIẾN DỪNG
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical

# Kiểm tra cụ thể queue quan trọng, leader và member online
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q
```

Kết quả:

- Nếu `check_if_node_is_quorum_critical` trả **mã non-zero**, node này **không được dừng**; xác định thành phần/quorum queue/stream bị ảnh hưởng rồi phục hồi số replica online.
- Nếu queue chưa đủ replicas như kế hoạch, không suy rằng Pod Ready tức queue đã an toàn.
- Kiểm tra thêm quorum queue **initial replica synchronization** nếu vừa thay membership hoặc thêm node theo runbook/version CLI hỗ trợ.
- Nếu broker đang memory/disk alarm, client reconnection hoặc replica catch-up có thể làm tình hình nặng hơn. Ưu tiên sửa resource alarm trước.

**Không dùng `rabbitmq-upgrade await_online_quorum_plus_one` như một health-check read-only không có timeout:** lệnh có thể **đợi** tới khi online quorum đủ, phù hợp trong preStop/runbook tự động. Để chẩn đoán tức thời trước maintenance, dùng `check_if_node_is_quorum_critical` và xem exit code.

### 6.3. Kiểm tra ứng dụng và dữ liệu

- Publisher Java/Spring AMQP có nhiều broker endpoints hoặc load balancer health checks; đã bật confirms và theo dõi pending events.
- Consumer dùng manual ack, hỗ trợ reconnect, recovery và xử lý idempotent cho redelivery.
- Queue backlog/DLQ không tăng bất thường; không có nguồn poison-message retry storm.
- Capacity của các node còn lại đủ cho connections, CPU, RAM, disk và Raft replication.
- Đã có backup/restore plan, rollback/cancellation và người trực theo dõi dashboard.

Chỉ khi **Kubernetes + RabbitMQ quorum + application readiness** đều đạt thì bắt đầu bảo trì.

## 7. Runbook A — Bảo trì một Kubernetes worker node

Đây là tình huống có một RabbitMQ Pod nằm trên worker node cần OS/kernel/host maintenance. Khi Cluster Operator đã có preStop bảo vệ quorum, nên **dùng Kubernetes Eviction API thông qua `kubectl drain`** và để hook thực hiện quy trình shutdown an toàn.

### Bước A1 — Chọn đúng node cần bảo trì

```bash
kubectl get nodes -o wide
kubectl -n messaging get pod orders-rmq-server-0 -o wide
kubectl -n messaging get pdb orders-rmq-pdb
```

Xác minh tên Kubernetes worker đúng với `NODE` trong `kubectl drain`. **Kubernetes worker name không phải** RabbitMQ node name (`rabbit@...`), cũng không nhất thiết trùng Pod name.

### Bước A2 — Thực hiện một lần drain

```bash
# TÁC ĐỘNG: chỉ thực hiện theo maintenance window và sau preflight PASS.
# Ví dụ worker-a.example.internal là đúng worker đang chạy Pod cần bảo trì.
kubectl drain worker-a.example.internal --ignore-daemonsets
```

`kubectl drain` sẽ cordon worker, thử evict các pod chịu quản lý, chờ graceful termination. Nếu Eviction API từ chối do PDB, drain có thể thử lại/đợi — **không chuyển sang `--disable-eviction` để vượt PDB**.

Trong production, lệnh drain áp dụng cho **mọi workload phù hợp trên worker**, không riêng RabbitMQ. Phải kiểm tra các PDB/Pod khác trước khi làm để tránh ảnh hưởng dịch vụ không liên quan. `--delete-emptydir-data` có thể xóa dữ liệu tạm của các pod dùng `emptyDir`; **không** thêm cờ đó khi chưa kiểm kê dữ liệu. RabbitMQ data directory tuyệt đối không được nằm trên `emptyDir` nếu cần lưu message bền vững.

### Bước A3 — Quan sát dừng Pod và hoạt động broker

```bash
# Chạy từ terminal giám sát thứ hai trong lúc drain
kubectl -n messaging get pods -o wide \
  -l app.kubernetes.io/name=orders-rmq
kubectl -n messaging describe pdb orders-rmq-pdb

# Kiểm tra trạng thái cluster qua một RabbitMQ pod vẫn khỏe
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmqctl cluster_status
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-diagnostics alarms
```

Điểm cần nhìn:

- Không mất quorum của queue/stream quan trọng.
- Publisher connections ở pod bị đóng được khôi phục sang node khác; confirm latency có thể tăng tạm thời.
- Consumer mới hoặc consumer đã recovery tiếp tục nhận message; redelivery có thể xảy ra với message chưa ack.
- Broker data trên PVC **vẫn tồn tại**; replacement Pod có thể chỉ được schedule khi worker/zone/storage cho phép.

**Một Pod `Terminating` lâu bất thường không nhất thiết là bug:** preStop có thể đang đợi quorum. Xem status, events, logs và `quorumStatus`; **không force delete** nếu chưa xác minh nguyên nhân và chấp nhận hậu quả dữ liệu.

### Bước A4 — Hoàn tất host maintenance và đưa worker về hoạt động

Sau khi `kubectl drain` hoàn tất và host work đã được thực hiện theo kế hoạch:

```bash
# TÁC ĐỘNG: chỉ thực hiện sau khi host đã sẵn sàng trở lại
kubectl uncordon worker-a.example.internal

# Xem Pod, StatefulSet, PDB và cluster
kubectl -n messaging get pods -o wide \
  -l app.kubernetes.io/name=orders-rmq
kubectl -n messaging get statefulsets
kubectl -n messaging get pdb orders-rmq-pdb
```

Nếu replacement pod đã chạy trên worker khác, uncordon không tự di chuyển pod về worker cũ; không xóa pod chỉ để "cân bằng". Đợi replica sync, queue health, consumer recovery và metrics ổn định trước khi maintenance worker tiếp theo.

## 8. Runbook B — Rolling restart/upgrade RabbitMQ pods

RabbitMQ version/config/Operator upgrade thường thay đổi **`RabbitmqCluster` CR hoặc Operator-managed deployment**. Hướng dẫn quan trọng là:

- Để **RabbitMQ Cluster Operator** quản lý StatefulSet/pod rollout; không tự sửa StatefulSet bên dưới mà Operator có thể reconcile.
- Kiểm tra RabbitMQ upgrade path hợp lệ, feature flags, Erlang compatibility và plugin compatibility. Không nhảy version tùy ý.
- Triển khai **một node một lần**, đợi node vừa restart quay về trạng thái ổn định trước khi đi tiếp.
- Có thể cần rebalance queue/stream leaders sau maintenance nếu lệch tải; đây là thao tác riêng có tác động.

### 8.1. PDB không phải khóa an toàn duy nhất của rolling update

Kubernetes **không trực tiếp dùng PDB để giới hạn** rolling update của workload controller như StatefulSet. Những pod đang rollout vẫn làm giảm `disruptionsAllowed`, nhưng chiến lược cập nhật StatefulSet và hook mới là phần điều khiển shutdown.

Vì vậy:

1. Đặt PDB để ngăn **external voluntary evictions** trong thời gian rollout.
2. Kiểm tra StatefulSet update strategy/pod management do Operator sinh.
3. Giữ preStop quorum safety check và termination grace.
4. Dùng Operator CR theo quy trình versioned upgrades, tránh đồng thời restart nhiều pod thủ công.
5. Quan sát quorum/replica health sau mỗi pod thay đổi.

Nếu tự chạy `kubectl rollout restart statefulset/orders-rmq-server` khi Operator còn đang reconcile, cần hiểu tác động và có runbook được duyệt; **không coi đó là mặc định thay thế Operator-managed upgrade**.

### 8.2. Mẫu kiểm tra trước, trong, sau rollout

```bash
# Trước:
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get pods -o wide -l app.kubernetes.io/name=orders-rmq
kubectl -n messaging get pdb orders-rmq-pdb

# Trong quá trình CR/Operator-managed rollout:
kubectl -n messaging get pods -w
kubectl -n messaging get events --sort-by=.metadata.creationTimestamp

# Sau khi pod trở lại:
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmqctl cluster_status
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms
```

Với từng Pod, xác minh nó **Ready**, broker nhận kết nối, queue/stream replicas online, không còn sync backlog bất thường và `check_if_node_is_quorum_critical` không báo node tiếp theo là critical. Đừng đặt "Pod Ready" làm tiêu chuẩn duy nhất để đi tới node tiếp theo: readiness TCP có thể PASS trước khi mọi replica đồng bộ xong.

### 8.3. Vì sao không giảm `terminationGracePeriodSeconds` còn vài giây?

Một quorum-critical Pod có thể cần đợi node khác lên lại; nếu grace period quá ngắn, kubelet có thể kết thúc process trước khi preStop hoàn tất. Tài liệu Operator nêu default dài **604800 giây** để giữ an toàn. Điều chỉnh ngắn hơn chỉ khi đã hiểu workload, thời gian sync/recovery, giới hạn maintenance và hậu quả dữ liệu.

**Nếu deployment/rollout bị treo, hãy xem đây là một tín hiệu kiểm tra quorum và storage**, không tự force-delete để tiến độ triển khai vượt dữ liệu.

## 9. Runbook C — Bảo trì RabbitMQ node trên VM/systemd

Với cluster RabbitMQ trên VM **không có Kubernetes PDB**, sử dụng RabbitMQ maintenance mode trực tiếp để giảm gián đoạn:

### Bước C1 — Kiểm tra node và quorum

```bash
rabbitmqctl -n rabbit@rmq-a cluster_status
rabbitmq-diagnostics -n rabbit@rmq-a alarms

# Mã trả về khác 0 => không dừng A
rabbitmq-diagnostics -n rabbit@rmq-a \
  check_if_node_is_quorum_critical

rabbitmq-queues -n rabbit@rmq-a \
  quorum_status --vhost orders-prod orders.created.q
```

### Bước C2 — Chuyển sang maintenance mode

```bash
# TÁC ĐỘNG: node A dừng nhận client, đóng connection cũ,
# cố chuyển quorum queue leaders đi nơi khác.
rabbitmq-upgrade -n rabbit@rmq-a drain

# Quan sát cluster status từ node khác
rabbitmqctl -n rabbit@rmq-b cluster_status
```

Theo tài liệu RabbitMQ, `drain`:

- Tạm ngừng client connection listeners.
- Đóng các client connections hiện có để ứng dụng reconnect tới node khác.
- Cố chuyển leader/primary replicas của quorum queues nếu điều kiện an toàn cho phép.
- Đánh dấu node đang bảo trì; node không được ưu tiên cho leader placement mới.

**Không đồng nghĩa không mất TCP connection:** mọi client kết nối trực tiếp tới node đang drain sẽ phải reconnect. Publisher confirm và consumer ack chưa rõ kết quả phải được xử lý theo semantics at-least-once.

### Bước C3 — Dừng, bảo trì và khởi động lại

```bash
# Chỉ trên đúng VM được chọn, sau khi preflight và drain hoàn thành
sudo systemctl stop rabbitmq-server

# Sau khi hoàn tất bảo trì
sudo systemctl start rabbitmq-server

# Xác minh
rabbitmq-diagnostics -n rabbit@rmq-a status
rabbitmqctl -n rabbit@rmq-b cluster_status
rabbitmq-diagnostics -n rabbit@rmq-b alarms
```

Node restart sẽ **tự thoát maintenance mode**. Nếu hủy kế hoạch sau `drain` mà **không restart**, có thể dùng:

```bash
rabbitmq-upgrade -n rabbit@rmq-a revive
```

`revive` chỉ đưa node trở về chế độ phục vụ bình thường; không nhất thiết chuyển queue leaders lại node A. Đợi node và replicas khỏe trước khi bảo trì B hoặc C.

### 9.1. Không trộn quy trình VM với Kubernetes bừa bãi

**Lưu ý quan trọng:** nếu chạy `rabbitmq-upgrade drain` **thủ công trước** `kubectl drain` trong cluster có PDB, RabbitMQ có thể đóng listeners khiến Pod **NotReady**, làm PDB còn `disruptionsAllowed = 0` và Eviction API không cho evict chính pod đó. Do đó, với Operator/Kubernetes, nên dùng **runbook do Operator cung cấp** và preStop safety, hoặc thiết kế rõ chuỗi thao tác kết hợp với PDB; không copy nguyên xi VM runbook vào pod đang được Operator quản lý.

## 10. Tác động lên publisher/consumer Java và Spring AMQP

PDB không làm TCP connections "chuyển node". Khi một RabbitMQ Pod đóng:

- Các publisher/consumer có socket kết nối pod đó sẽ nhận connection close hoặc socket error; cần **reconnect** tới pod/broker endpoint khác.
- Các connections tới node khác có thể không bị đóng nhưng có thể thấy publish confirm trễ khi quorum queue leader được bầu lại.
- Publisher chưa nhận `basic.ack` confirm có trạng thái **chưa xác định**: message có thể đã được commit nhưng confirm thất lạc. Retry có thể sinh duplicate.
- Consumer đã xử lý business thành công nhưng `basic.ack` bị mất có thể nhận lại message sau recovery. Cần idempotency.
- **Publisher confirms ≠ consumer acknowledgements ≠ business transaction commit**.

### 10.1. Spring Boot cấu hình khả năng phục hồi

Ví dụ lab/private network:

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5672,rmq-b.internal:5672,rmq-c.internal:5672
    virtual-host: orders-prod
    username: orders_app
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 20s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 50
        concurrency: 4
```

Khi deploy Kubernetes, `addresses` có thể trỏ tới Service/LB hoặc nhiều broker endpoints đáp ứng failover; không hard-code tới duy nhất Pod sẽ bị dừng. Với production cần TLS (thường AMQPS 5671), CA chain và hostname verification; ví dụ 5672 không phải cấu hình bảo mật khuyến nghị.

Spring-managed `CachingConnectionFactory` và listener containers có cơ chế recovery riêng; không tự mở consumer trùng lên queue trong callback reconnect. Lưu pending events trong outbox, theo dõi confirm correlation và retry với backoff khi cần.

### 10.2. Manual ACK và idempotency khi pod failover

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public class OrderEventConsumer {
    private final OrderService orderService;

    public OrderEventConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // processOnceFromJsonBody: hàm nghiệp vụ giả định,
        // lấy eventId từ payload và commit business state +
        // processed_message_id cùng trong một database transaction.
        orderService.processOnceFromJsonBody(message.getBody());

        // Ack trên chính channel nhận delivery, sau DB commit.
        channel.basicAck(tag, false);
    }
}
```

Đây là **minh họa thứ tự xử lý**, không phải ứng dụng hoàn chỉnh. Nếu business handler ném lỗi thì listener/error handler phải thực hiện retry/DLQ theo chính sách; code không cố ACK khi xử lý chưa thành công. Delivery tag chỉ hợp lệ trên channel nhận message; sau reconnect không ack bù bằng tag cũ trên channel mới.

## 11. Giám sát để quyết định có dừng node tiếp theo không

Đề xuất dashboard per-node và application:

| Tầng | Chỉ báo | Go/no-go |
| --- | --- | --- |
| Kubernetes | Pod Ready/Terminating, PDB `disruptionsAllowed`, nodes/PVC/events | Không có pod unexpected down, budget đủ cho **một** eviction |
| Operator | `RabbitmqCluster.status.quorumStatus`, reconciliation health | Không có node quorum-critical hoặc unavailable bất thường |
| RabbitMQ | `cluster_status`, network partitions, quorum/stream member online, leader health | Replica sets khỏe, không mất quorum |
| RabbitMQ resources | Memory/disk alarms, disk free headroom, CPU, FD, replication traffic | Không ở mức có nguy cơ chặn publisher/restart |
| Application publishers | Connection close/recovery, confirms ack/nack/timeout, pending outbox | Không có lượng message chưa rõ kết quả tăng không kiểm soát |
| Application consumers | Ack success/s, unacked, redeliveries, DLQ, oldest event age | Xử lý tiếp tục, backlog/catch-up trong giới hạn |
| Độ trễ | Confirm latency p95/p99, end-to-end processing lag | Đạt SLO đã định hoặc trở lại baseline sau mỗi node |

**Quy tắc quyết định:** Node tiếp theo chỉ được bảo trì khi pod trước đã phục hồi hoặc số replica online cho phép ngừng thêm một node an toàn, các quorum health checks thành công **và** tài nguyên đủ. Trong cluster ba node, lựa chọn đơn giản, an toàn nhất là **đợi cả ba node khỏe trở lại** trước lần dừng tiếp theo.

### 11.1. Những chỉ báo alert nên có

- PDB `disruptionsAllowed = 0` trong maintenance window có dự kiến eviction.
- Pod `Terminating` lâu và status cho thấy quorum-critical.
- RabbitMQ node down ngoài lịch hoặc cluster network partition.
- Quorum queue/stream có replica offline hoặc không có leader.
- Publisher confirms timeout/nack hoặc blocked state tăng.
- Ready/unacked backlog, message age, DLQ/redelivery tăng.
- Memory/disk resource alarms và PVC headroom quá thấp.
- Replica resynchronization chưa hoàn tất mà automation định dừng node tiếp theo.

Không dùng một con số timeout ngắn áp dụng mọi cluster. Quorum replica synchronization phụ thuộc backlog, disk/IOPS, network và phiên bản.

## 12. Khi bảo trì bị kẹt: cách xử lý an toàn

| Triệu chứng | Nguyên nhân có thể | Thao tác chẩn đoán và xử lý |
| --- | --- | --- |
| `kubectl drain` chờ vì PDB `disruptionsAllowed=0` | Pod khác NotReady; đang có eviction; selector/replicas không đúng | `describe pdb`, `get pods -o wide`; phục hồi pod còn lỗi, **không bypass PDB** |
| Pod RabbitMQ `Terminating` rất lâu | preStop đang chờ quorum, PVC/IO hoặc shutdown bị chặn | Kiểm tra `quorumStatus`, live quorum checks/logs; phục hồi replica thay vì force-delete |
| PDB `disruptionsAllowed=1` nhưng quorum check FAIL | Queue/stream replica không phân bố như dự kiến hoặc member lỗi | Dừng thao tác, xem `quorum_status` và replica health; **quorum check ưu tiên** |
| 3 Pod Ready nhưng queue mất leader | Readiness TCP không bảo đảm queue/stream state | Chẩn đoán Raft leader, replicas, partitions; không maintenance tiếp |
| Pod replacement `Pending` | Không đủ CPU/memory, anti-affinity/zone, PVC cannot attach | `describe pod`, `get pvc` và storage events; điều chỉnh capacity/scheduling |
| Pod mới boot nhưng chưa Ready | DNS/node names, Erlang cookie, plugin config, file permissions, TLS hoặc recovery | Xem pod logs/events, `rabbitmq-diagnostics` và PVC data |
| Phiên bản RabbitMQ sau rollout không tương thích | Upgrade path/feature flags/Erlang/plugin không phù hợp | Dừng rollout, kiểm tra release notes và kế hoạch phục hồi, không downgrade mù |
| Publishers bị ngắt hàng loạt | LB/backend endpoints hoặc RabbitMQ node drain đóng listeners | Kiểm tra reconnect hosts/TLS, outbox, confirms; hạn chế retry storm |
| Consumer nhận lại message | ACK thất lạc hoặc channel reconnect | Idempotency theo eventId, manual ack sau DB commit |
| Memory/disk alarm sau một pod dừng | Node còn lại quá tải do failover hoặc replica catch-up | Hoãn maintenance, điều tiết publisher và mở rộng capacity an toàn |

### 12.1. Khi nào **không được** force-delete?

Đặc biệt không force-delete nếu:

- Pod được Operator ghi nhận `quorum-critical`.
- Chỉ còn đúng đa số replica, và node định xóa thuộc nhóm replica còn online.
- PVC còn gắn hoặc chưa biết process RabbitMQ cũ đã thực sự kết thúc; có nguy cơ double writer và hỏng dữ liệu.
- Cluster đang có network partition hoặc membership/recovery chưa rõ.
- Chưa có phương án recovery và chủ dữ liệu chưa chấp nhận mất message.

Nếu preStop treo, hãy **điều tra thành phần nào đang mất quorum trước**. "Xóa cho khỏi treo" không phải cách sửa quorum. Chỉ có thể cân nhắc force-delete trong disaster-recovery runbook riêng sau khi đã xác nhận hậu quả và điều kiện khôi phục.

## 13. Kiểm thử trong staging: PDB có thực sự bảo vệ cluster không?

Dùng staging ba node có quorum queue ba replicas, payload giả lập và ứng dụng publisher/consumer có confirms/manual ACK.

### 13.1. Kịch bản 1 — Một voluntary eviction

1. Xác nhận ba pod Ready, PDB `maxUnavailable: 1`, `disruptionsAllowed: 1`, quorum check PASS.
2. Drain Kubernetes worker chứa một RabbitMQ Pod bằng Eviction API.
3. Xác nhận Pod được dừng qua preStop, peer nodes còn quorum; connection clients trên pod bị đóng và reconnect.
4. Đo tạm dừng publisher confirms, consumer deliveries, redelivery và queue backlog.
5. Cho node/pod trở lại, đợi đầy đủ replica health, PDB `disruptionsAllowed` trở về mức dự kiến.

**Kết quả mong đợi:** không có đồng thời hai voluntary evictions từ cùng PDB, dữ liệu đã được broker xác nhận và nghiệp vụ đã commit không bị xử lý sai nhờ confirms/acks/idempotency.

### 13.2. Kịch bản 2 — Đang thiếu một node

1. Trong **lab hoàn toàn tách biệt**, mô phỏng một pod không Ready hoặc đã bị evict hợp lệ.
2. Kiểm tra PDB `disruptionsAllowed = 0` cho cluster ba pod, maxUnavailable 1.
3. Kiểm tra RabbitMQ quorum-critical check trên node dự kiến dừng tiếp.
4. Thử **đánh giá** hành vi `kubectl drain` theo runbook lab; PDB phải từ chối/đợi eviction thêm.
5. Phục hồi pod và replica health **trước khi kết thúc test**.

**Không cần force-delete pod** để chứng minh tính năng PDB: mục tiêu chính là nhìn trạng thái budget và hành vi Eviction API được bảo vệ.

### 13.3. Kịch bản 3 — PDB không chặn sự cố ngoài ý muốn

Trong lab, mô phỏng node bất ngờ unavailable (không dùng force-delete production). Quan sát PDB **không ngăn được sự cố**, `currentHealthy` giảm, queue vẫn hoạt động nếu còn đa số, và không nên thực hiện voluntary eviction thêm trong lúc phục hồi.

### 13.4. Kịch bản 4 — Rolling update và preStop

Kiểm chứng quy trình Operator-managed rolling update:

- Trước khi bước sang node tiếp theo, Operator/pod lifecycle phải chờ điều kiện an toàn.
- Khi một node chưa đồng bộ replica, kiểm tra `quorumStatus` và live quorum.
- Không rút `terminationGracePeriodSeconds` chỉ để test nhanh hơn.
- Thu thập time series để xác định **thời gian thực** hoàn tất update, không gắn SLA tùy ý.

### 13.5. Mẫu biên bản kiểm thử

| Trường | Ghi nhận |
| --- | --- |
| RabbitMQ / Operator / Kubernetes versions | Versions và upgrade path đã test |
| Topology | Số pod, quorum queues/streams, replica placement |
| PDB | Selector, `maxUnavailable`, allowed disruptions trước/trong/sau |
| Quorum | Kết quả `check_if_node_is_quorum_critical` trước mỗi eviction |
| Kubernetes | Events, pod Ready/Terminating, PVC bind/attach |
| Application | Confirm latency, pending outbox, ack rate, redelivery/DLQ |
| Capacity | CPU/RAM/disk/FD hai node còn lại và replica sync |
| Outcome | Data integrity, event lag SLO, rollback và bài học |
| Remaining risk | Trường hợp chưa mô phỏng: AZ loss, disk failure, WAN partition |

## 14. Checklist go/no-go và câu hỏi ôn tập

### 14.1. Checklist trước mỗi node

- [ ] Chỉ có **một** kế hoạch bảo trì RabbitMQ đang diễn ra; Operator/StatefulSet không rollout song song.
- [ ] RabbitMQ cluster status tốt, không network partition; các quorum queues/streams quan trọng có đủ replicas online.
- [ ] `check_if_node_is_quorum_critical` trên node sẽ dừng trả kết quả an toàn.
- [ ] Không có initial replica sync chưa hoàn tất hoặc replica đang mất.
- [ ] PDB `policy/v1` chọn **đúng pods**, `disruptionsAllowed >= 1` nếu dùng Kubernetes Eviction API.
- [ ] StatefulSet/Operator preStop, `terminationGracePeriodSeconds`, PVC và readiness được xác minh.
- [ ] Node khác đủ CPU/RAM/disk/FD/network headroom khi dồn tải.
- [ ] Publisher confirms, consumer manual ACK, retry/idempotency và client reconnection đã test.
- [ ] Không có memory/disk alarms, backlog hoặc DLQ tăng mạnh.
- [ ] Các bước rollback/cancellation, người trực, dashboard, maintenance window rõ ràng.
- [ ] Sau mỗi bước: pods và quorum healthy, replica sync hoàn tất, latency/backlog trở lại baseline **trước khi dừng tiếp**.

### 14.2. Câu hỏi tự kiểm tra

**Câu 1.** Cluster RabbitMQ ba Pod, PDB `maxUnavailable=1`. Một Pod đã NotReady, còn hai Pod Ready. Có nên bảo trì thêm một Pod?

> **Không.** PDB thường còn `disruptionsAllowed=0`; dừng thêm có thể làm quorum queue ba replicas mất majority. Phải phục hồi Pod và kiểm tra quorum trước.

**Câu 2.** PDB có bảo đảm RabbitMQ quorum queue luôn online khi một Kubernetes worker đột ngột hỏng?

> **Không.** PDB chỉ kiểm soát **voluntary evictions**; phần bảo đảm chịu lỗi phụ thuộc replica count, placement, quorum và năng lực node còn lại.

**Câu 3.** `kubectl drain worker-a` và `rabbitmq-upgrade drain` có giống nhau không?

> **Không.** Một lệnh làm Kubernetes cordon/evict pod; lệnh kia đưa RabbitMQ broker node vào maintenance mode, ngừng listener và cố chuyển queue leaders.

**Câu 4.** Kubernetes StatefulSet rolling update có luôn bị PDB `maxUnavailable=1` trực tiếp giới hạn không?

> **Không.** Workload controller dùng update strategy riêng. PDB được phản ánh trong budget availability nhưng không phải cơ chế enforce trực tiếp quá trình rolling update.

**Câu 5.** Pod `Terminating` lâu vì preStop chờ quorum. Có nên đặt `--grace-period=0 --force`?

> **Không theo mặc định.** Cần xác định replica nào thiếu/quorum-critical và phục hồi. Force-delete có thể làm mất quorum/dữ liệu.

**Câu 6.** RabbitMQ Cluster Operator `quorumStatus=ok` có đủ để dừng một pod ngay không?

> **Chưa đủ.** Status cập nhật theo reconciliation, có thể cũ. Phải kiểm tra live `check_if_node_is_quorum_critical`, PDB, readiness, PVC và resource headroom.

**Câu 7.** Sau `rabbitmq-upgrade drain` trên VM, có cần `revive` khi node đã restart thành công không?

> **Không.** Restart tự thoát maintenance mode. `revive` cần khi hủy bảo trì mà không restart.

**Câu 8.** RabbitMQ Pod Ready nhưng quorum queue leader chưa có hoặc follower đang sync. Có an toàn chuyển sang pod kế tiếp?

> **Không.** Readiness TCP không bảo đảm queue replica state. Đợi đủ quorum/replicas và đồng bộ phù hợp trước khi tiếp tục.

**Câu 9.** Publisher chưa nhận confirm khi pod bị dừng. Có thể chắc chắn message chưa được lưu để retry không?

> **Không.** Message có thể đã được quorum commit nhưng confirm thất lạc. Retry an toàn cần message ID ổn định, outbox và consumer idempotency.

**Câu 10.** Vì sao không nên tự chạy RabbitMQ `drain` trước `kubectl drain` khi có PDB mà chưa có runbook phối hợp?

> Vì RabbitMQ drain có thể ngừng listeners làm Pod NotReady, khiến PDB giảm allowed disruptions về 0 và Kubernetes Eviction API **không cho evict**. Với Operator nên ưu tiên quy trình Kubernetes-native và preStop đã được thiết kế.

## Tài liệu tham khảo

- [RabbitMQ — Using the Cluster Kubernetes Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator): cấu hình `RabbitmqCluster`, PDB `maxUnavailable: 1`, preStop và termination grace.
- [RabbitMQ — Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status): `status.quorumStatus`, phân loại quorum-critical và tương tác với preStop hooks.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, `check_if_node_is_quorum_critical`, `await_online_quorum_plus_one`, `drain`/`revive` và client reconnection.
- [RabbitMQ — rabbitmq-upgrade CLI](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8): lệnh bảo trì và kiểm tra quorum.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft majority, leader election, replicas và data safety.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): RabbitMQ node health/readiness và khuyến nghị Kubernetes probes.
- [Kubernetes — Specifying a PodDisruptionBudget](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): `policy/v1`, `minAvailable`, `maxUnavailable`, selectors và budget behavior.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruptions, Eviction API và giới hạn đối với workload rolling updates.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): quy trình drain/uncordon và graceful termination.
- [Kubernetes — kubectl drain](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/): các tùy chọn drain và cảnh báo khi bypass Eviction API.
- [RabbitMQ — Troubleshooting the Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator): pod termination bị chặn do quorum-critical và cách điều tra an toàn.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ranh giới bảo đảm dữ liệu khi client bị ngắt trong maintenance.

**Ghi nhớ:** PDB **hạn chế voluntary evictions**, nhưng **không tự kiểm tra RabbitMQ quorum và không bảo vệ khỏi mọi sự cố**. Với RabbitMQ Cluster Operator, hãy dùng PDB `maxUnavailable: 1` cho cluster ba node (sau khi xác minh selector), Operator preStop quorum checks, grace period phù hợp và **bảo trì đúng một node mỗi lần**. Luôn kiểm tra quorum/replica thực, đợi node trước phục hồi, đo confirms/acks ở Java/Spring và tuyệt đối không dùng force-delete như một lối tắt khi quá trình dừng đang chờ quorum.
