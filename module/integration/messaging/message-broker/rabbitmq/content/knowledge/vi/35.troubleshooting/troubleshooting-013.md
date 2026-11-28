# Cụm mất đa số, lỗi DNS nội bộ và bản sao không theo kịp

## Mục tiêu học tập

Một RabbitMQ cluster có ba node báo ba Pod `Running`, nhưng publisher đôi khi timeout, consumer ngừng nhận message ở một vài queue, còn log chứa `leader election`, `nodedown` hoặc `epmd error: nxdomain`. Sau khi network được khôi phục, service vẫn chậm vì một follower đang tải lại Raft log. Đó là những triệu chứng có thể liên quan nhưng **không đồng nghĩa**.

Bài thuộc chương **Chẩn đoán sự cố** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Nội dung kết nối exchange/queue/binding/routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLX, quorum queues, bảo mật, capacity và vận hành Kubernetes/VM cluster.

Hoàn thành bài, bạn có thể:

1. Tách ba lớp lỗi **RabbitMQ node connectivity**, **Raft majority/leader availability** và **replica catch-up lag**.
2. Tính majority cho quorum queues và biết **cluster có N nodes không bảo đảm queue có N members**.
3. Phân biệt mất leader trong thời gian bầu cử, mất majority thật và một follower chậm nhưng majority vẫn hoạt động.
4. Đọc `rabbitmq-diagnostics cluster_status`, `rabbitmq-queues quorum_status`, `check_if_node_is_quorum_critical` và Kubernetes `RabbitmqCluster.status.quorumStatus`.
5. Kiểm tra DNS nội bộ, StatefulSet/headless Service, EndpointSlice, CoreDNS, node names, Erlang cookie, EPMD `4369` và distribution `25672`.
6. Hiểu ảnh hưởng của replica lag do network, disk IOPS, CPU/GC, WAL/segments, Khepri metadata và quorum queue leader placement.
7. Khôi phục node bị cô lập **mà không dùng** `force_reset`, xóa PVC hay ép minority nhận writes.
8. Viết producer/consumer Java/Spring Boot có publisher confirms, manual ACK, outbox/inbox và reconnect/retry idempotent.
9. Dựng dashboard/alerts cho cluster, quorum, network và recovery SLO; thực hành fault injection trên lab ba node.
10. Ra quyết định maintenance/rollback an toàn với PDB, quorum-critical checks và kiểm tra business event completeness.

> **Phạm vi và an toàn:** Các thao tác tạo network partition, chặn DNS, shutdown Pod hoặc làm chậm disk trong bài **chỉ dành cho cluster lab độc lập**, có bản sao dữ liệu test và phương án khôi phục đã kiểm chứng. Trong production, bắt đầu bằng lệnh **chỉ đọc** và điều tra hiện trạng. Không xóa Raft log, không `rabbitmqctl reset`/`force_reset`, không xóa PVC, không force-delete các Pod quorum-critical để “sửa nhanh”. RabbitMQ 4.3 có một số thay đổi lớn so với 4.1/4.2; khi triển khai phải đọc tài liệu **đúng version**.

## 1. Ba lớp sự cố: đừng nhập nhằng

Hãy tách các tín hiệu thành ba tầng:

| Lớp | Câu hỏi | Triệu chứng điển hình | Điều chưa được kết luận |
| --- | --- | --- | --- |
| **Node/cluster connectivity** | Các RabbitMQ Erlang nodes nhìn và kết nối được với nhau không? | `nodedown`, `cluster_status` thiếu node, `nxdomain`, `no_epmd_port` | Chưa xác định queue nào mất majority |
| **Quorum queue/Raft** | Queue cụ thể còn số members online đạt majority, còn elected leader không? | `quorum_status` có members offline, leader election, publish NACK/timeout | Không phải mọi queue trong cluster đều down |
| **Replica catch-up** | Follower quay lại đã nhận đủ missing log entries/snapshot chưa? | Follower behind, disk/network saturate, member recovering | Không đồng nghĩa consumer backlog Ready/Unacked tăng |

Một **node chỉ có thể** cùng lúc:

- Vẫn trả `rabbitmq-diagnostics status` thành công nhưng bị các peers mất liên lạc.
- Phục vụ TCP `5672` nhưng queue leader/quorum cần thiết không sẵn sàng.
- Có follower đang catch up, trong khi leader và một follower khác vẫn commit và consumer xử lý được.
- Báo Pod Ready theo probes nhưng ứng dụng có publish timeout do queue membership hoặc disk alarm.

### Sơ đồ luồng lỗi

```mermaid
flowchart TB
    A["Kubernetes Pod/VM đang chạy"] --> B{"Node DNS + EPMD + distribution?"}
    B -->|"Không"| NET["Node connectivity / peer discovery lỗi"]
    B -->|"Có"| C{"Queue Raft members online đạt majority?"}
    C -->|"Không"| DOWN["Queue unavailable: không ép writes"]
    C -->|"Có"| D{"Có elected leader?"}
    D -->|"Chưa"| ELECT["Election window: chờ/điều tra election churn"]
    D -->|"Có"| E{"Follower mới quay lại và lag?"}
    E -->|"Có"| LAG["Catch up: theo dõi disk/network/raft progress"]
    E -->|"Không"| F["Kiểm tra publish confirms, routes, consumers"]
    NET --> G["Sửa DNS/ports/cookie/network rồi quan sát Raft"]
    G --> C
```

**Nguyên tắc:** nhìn theo **cluster → vhost → queue → leader/members → application**. Đừng kết luận “RabbitMQ healthy” chỉ vì management dashboard mở được hoặc `up=1`.

## 2. Raft majority, leader election và data safety

Quorum queue lưu nhiều bản sao **members** và dùng Raft. Mỗi queue có một **leader** và các **followers**. Leader điều phối thay đổi trạng thái, replicate log entries và đợi **đa số members** ghi nhận để commit. Khi leader không còn liên lạc được, bên đủ majority có thể bầu leader mới.

### 2.1. Công thức majority

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Members của **một queue** | Majority | Cho phép unavailable tối đa, nếu các member còn lại liên lạc được |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Ví dụ queue `orders.billing.q` có ba members A, B, C:

- A + B liên lạc được, C offline → **2/3**, queue có thể tiếp tục sau election nếu leader cần bầu lại.
- Chỉ C chạy và không liên lạc được A/B → **1/3**, C thuộc minority, **không được commit mới**.
- A chạy, B/C cùng offline → **1/3**, queue unavailable dù AMQP connection tới A có thể còn.
- A/B/C đều Running nhưng C **không kết nối được** → điều kiện là **reachability**, không phải chỉ container status.

```mermaid
flowchart LR
    subgraph A["Majority 2/3: có thể tiến triển"]
      L["A<br/>Leader"] <-->|"Raft replication"| F["B<br/>Follower"]
    end
    M["C<br/>Isolated minority"] -. "Không liên lạc" .-> L
    M -. "Không liên lạc" .-> F
    CLI["Producer"] --> L
    L --> ACK["Confirm khi broker đáp ứng semantics commit"]
```

**Không phải cluster-wide leader:** RabbitMQ không có một “leader của cả cụm” cho mọi queue. **Mỗi quorum queue** có Raft leader/member set riêng; metadata store hoặc stream coordinator có Raft state độc lập. Mất một queue leader không có nghĩa cả cluster đã mất metadata majority.

### 2.2. Số broker nodes khác với số queue members

Một cluster có ba RabbitMQ nodes nhưng queue `audit.q` có **một quorum member** thì queue này vẫn không chịu được node member bị mất. Một queue khác có ba members thì chịu được một unavailable. Thêm broker node mới **không tự bảo đảm** mọi quorum queues cũ được tự động mở rộng member set ngay.

Vì thế phải tra `rabbitmq-queues quorum_status` **cho từng queue quan trọng**, hoặc tương đương Management API/monitoring, không suy từ `spec.replicas: 3`/Pods Ready=3.

### 2.3. Leader mất khác với mất majority

| Sự kiện | Kết quả kỳ vọng | Ứng dụng cần làm |
| --- | --- | --- |
| Một follower ngắt kết nối, vẫn còn leader + majority | Queue có thể tiếp tục commit | Theo dõi catch-up, chưa cần failover |
| Leader ngắt kết nối, majority followers còn | Tạm gián đoạn trong election rồi leader mới hoạt động | Retry có backoff, publisher confirms/UNKNOWN |
| Không bên nào có majority | Không có bên đủ quyền tiến hành Raft writes | Giữ outbox, không ép nhận publish |
| Follower quay lại và ở phía chậm | Nhận missing log entries/snapshot; leader có thể tiếp tục | Theo dõi replication lag, disk/CPU/network |
| Vừa phục hồi DNS nhưng peers chưa kết nối | Có thể mất thời gian reconnect, resolve cache hoặc TLS/auth | Xác minh nodes thực sự rejoin trước rollout khác |

RabbitMQ Raft-based features **ưu tiên an toàn dữ liệu trước khả dụng** khi mất majority: minority không được tự nhận writes rồi tạo lịch sử song song. Vì thế giải pháp “ép node minority tự lên làm leader bằng reset” có thể phá consistency.

### 2.4. RabbitMQ 4.3: metadata Khepri cũng dùng majority

Từ **RabbitMQ 4.3**, RabbitMQ chỉ dùng **Khepri**, metadata store dựa trên Raft; Mnesia và cơ chế partition handling như `pause_minority` thuộc nhánh cũ đã bị loại bỏ. Điều này có nghĩa là:

- **Quorum queue** cần majority của **queue members**.
- **Khepri metadata** cần majority của metadata Raft group, thường liên quan các cluster members.
- **Streams/stream coordinators** cũng có replication/group semantics riêng.
- Một queue có thể healthy trong khi metadata operations gặp hạn chế, hoặc ngược lại; phân tích phải đúng **Raft group**.

Với RabbitMQ **trước 4.3**, cụm có thể dùng metadata Mnesia hoặc Khepri tùy cấu hình/phiên bản; không copy tài liệu `pause_minority` 4.2 vào runbook 4.3. Hãy ghi exact server version trong incident report.

## 3. Điều tra đầu tiên: chụp hiện trạng trước khi sửa

Ở giai đoạn đầu, đừng restart toàn bộ cluster. Thu thập snapshot từ **nhiều nodes**, vì một partition có thể khiến mỗi phía nhìn cluster khác nhau.

### 3.1. Các lệnh chỉ đọc trên RabbitMQ node

```bash
# Trên từng RabbitMQ node có thể truy cập được:
rabbitmq-diagnostics status
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics alarms
rabbitmq-diagnostics listeners

# Xem node có đang quorum-critical không: non-zero => không tắt.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Queue quorum quan trọng, thay vhost và tên đúng thực tế:
rabbitmq-queues quorum_status orders.billing.q --vhost /orders

# Inventory queue type và backlog:
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged \
  messages consumers
```

Chạy CLI trên cùng host/container với RabbitMQ thường đơn giản vì có đúng Erlang cookie/node-name. Nếu chạy remote CLI, phải có network/permissions/cookie và longname phù hợp; không đổ lỗi “node down” chỉ từ một CLI call sai credentials.

### 3.2. Đọc output theo từng tầng

**`cluster_status`** trả lời node membership/running nodes từ góc nhìn node được hỏi; nếu A nói B missing nhưng C thấy B thì có thể là partition/route bất đối xứng. **`quorum_status`** cho biết **leader/followers** của một queue, không phải snapshot mọi queues. **`check_if_node_is_quorum_critical`** dùng làm **gate trước khi chủ động dừng node**, không tự chứng minh cluster hoàn toàn khỏe trong mọi trường hợp.

Trong log/monitoring ghi:

| Nhóm thông tin | Giá trị |
| --- | --- |
| Version và timestamp | RabbitMQ, Erlang/OTP, Operator, K8s version, thời điểm bắt đầu |
| Cluster và node identities | `rabbit@hostname` / longnames, vhost, instance/pod, node/AZ |
| Node reachability | Running/missing members theo từng node, log network partitions |
| Queue-specific Raft | Queue name/type, leader, member list, online count, catch-up |
| Storage/system | Disk free, IOPS latency, memory/alarms, CPU throttling, network RTT |
| Client impact | Confirm ACK/NACK/UNKNOWN, returns, consumer lag/redelivery, oldest outbox age |
| Deployment changes | DNS/CoreDNS, NetworkPolicy, certificates/cookie, OS clock, storage, rolling restarts |

### 3.3. Đặt các câu hỏi có thể hành động ngay

1. **Mất quorum một queue hay nhiều queues?** Nếu chỉ `orders.billing.q`, đừng assume tất cả queue đều down.
2. **Node mất thật hay DNS không resolve được?** Container Running và pod IP reachable chưa đủ cho Erlang node name.
3. **Leader mất hay follower chậm?** Nếu majority còn, có thể tập trung catch-up thay vì emergency recovery.
4. **Đã có người drain/upgrade node khác chưa?** Không được tiếp tục maintenance khi node còn lại đang critical.
5. **Disk alarm/volume full có tồn tại không?** Network khỏe nhưng Raft writes vẫn nghẽn vì disk.
6. **Publish timeout là UNKNOWN không?** Giữ outbox, không retry nóng hoặc tạo eventId mới.

## 4. Ma trận triệu chứng: DNS, kết nối, majority hay replica lag?

| Triệu chứng | Giả thuyết ưu tiên | Phép kiểm tra phân biệt |
| --- | --- | --- |
| `epmd error for host ...: nxdomain` khi boot | DNS Pod FQDN chưa có hoặc negative cache | DNS Service/EndpointSlice, nslookup từ Pod/utility |
| `{error,no_epmd_port}` | DNS sai, epmd không chạy hoặc cổng `4369` bị chặn | Resolve host, listeners, connectivity 4369 |
| Erlang cookie mismatch / `authentication failed` | Peers dùng secrets/cookies khác hoặc file permission sai | `erlang_cookie_sources`, Secret/OS perms (không log cookie) |
| `cluster_status` thấy chỉ 1 node, Pods Ready=3 | NetworkPolicy, peer discovery, distribution ports, identity | DNS pod-to-pod, 4369/25672, node names |
| AMQP 5672 reachable nhưng queue publish timeout | Queue không leader/majority, resource alarm, binding/routing | `quorum_status`, alarms, publisher returns |
| Queue leader election lặp lại | Intermittent network, CPU pauses, disk latency | Logs timestamp, RTT, node I/O/CPU |
| Một follower `behind` nhưng publisher confirms vẫn chạy | Member catch-up, leader+majority healthy | Quorum status, Raft progress/logs, IOPS |
| Nhiều follower đồng loạt lag | Slow network/storage, overloaded leader, frequent partitions | Node metrics, cluster logs, Raft members |
| Ready queue tăng | Consumer chậm/offline, producer quá nhanh | Consumer count/ACK rates, app processing p99 |
| `Unacked` tăng, Ready thấp | Prefetch quá cao hoặc ACK/handler kẹt | Delivery logs, consumer thread/DB |
| `quorumStatus=unavailable` | Operator không reach API/Pods/TLS, hoặc cluster down | Per-pod Management API health, Operator logs |
| PDB không cho drain | Không đủ healthy Pods, quorum-critical hoặc readiness | `kubectl describe pdb`, quorum checks |

**Nhớ:** quorum **replica lag** là follower thiếu Raft entries so với leader. Queue **backlog** là messages chờ consumers. Hai biểu đồ có thể tương quan khi disk/CPU quá tải, nhưng không thể dùng một metric `messages_ready` để đo replica lag.

## 5. DNS nội bộ trên Kubernetes: StatefulSet, Service và node name

Với RabbitMQ Cluster Operator, các brokers thường chạy trong **StatefulSet**; mỗi Pod có tên ổn định và network identity thông qua **headless Service**.

Ví dụ RabbitmqCluster:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rmq
  namespace: messaging
spec:
  replicas: 3
  persistence:
    storage: 20Gi
  resources:
    requests:
      cpu: "1"
      memory: 2Gi
    limits:
      cpu: "2"
      memory: 2Gi
```

Đây là **manifest lab minh họa**, phải có Cluster Operator/CRD và StorageClass phù hợp trước khi áp. Chúng ta chỉ đọc trạng thái của một instance **đã được tạo** trong mục chẩn đoán, không tự cài/scale cluster đang chạy production.

### 5.1. Ba loại DNS khác nhau trong cùng cụm

| DNS | Vai trò | Ví dụ |
| --- | --- | --- |
| **Client Service** | Ứng dụng AMQP kết nối các broker endpoints | `orders-rmq.messaging.svc.cluster.local` |
| **Headless Service** | Discovery/endpoints cho các StatefulSet pods | `orders-rmq-nodes.messaging.svc.cluster.local` |
| **Pod stable FQDN** | Tên riêng của node, một phần Erlang `RABBITMQ_NODENAME` | `orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local` |

```mermaid
flowchart TB
    APP["Java/Spring Boot<br/>AMQP client"] --> SVC["orders-rmq Service<br/>ClusterIP"]
    SVC --> P0["server-0<br/>Pod/PVC-0"]
    SVC --> P1["server-1<br/>Pod/PVC-1"]
    SVC --> P2["server-2<br/>Pod/PVC-2"]
    H["orders-rmq-nodes<br/>Headless Service"] -. "DNS Pod FQDN" .-> P0
    H -. "DNS Pod FQDN" .-> P1
    H -. "DNS Pod FQDN" .-> P2
    P0 <-->|"Erlang distribution"| P1
    P1 <-->|"Erlang distribution"| P2
    P0 <-->|"Erlang distribution"| P2
```

**Không thay Pod FQDN trong node name bằng Service client DNS.** Tất cả nodes có thể resolve `orders-rmq.messaging.svc.cluster.local`, nhưng đó là địa chỉ cân bằng đến **nhiều Pod IP** và không tạo một identity duy nhất cho mỗi Erlang node. Node names phải ổn định qua Pod restart với PVC tương ứng.

### 5.2. Bắt đầu bằng Kubernetes API, chưa cần exec vào Pod

```bash
# Chỉ đọc, thay namespace/cluster theo môi trường thực.
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml
kubectl -n messaging get statefulsets,pods,services -o wide
kubectl -n messaging get service orders-rmq-nodes -o yaml

# EndpointSlice của headless Service:
kubectl -n messaging get endpointslices \
  -l kubernetes.io/service-name=orders-rmq-nodes -o wide

kubectl -n messaging get pods \
  -l app.kubernetes.io/name=orders-rmq -o wide

# Events/conditions nếu Pod không ready/không được schedule.
kubectl -n messaging describe pod orders-rmq-server-1
kubectl -n messaging get events --sort-by='.lastTimestamp'
```

Giá trị label được Operator đặt khác nhau theo release; nếu query `-l app.kubernetes.io/name=orders-rmq` không thấy Pod, **dùng `kubectl get pods --show-labels`** để xem nhãn thực thay vì kết luận Pod biến mất. `EndpointSlice` không có Pod IP có thể là hậu quả Pod chưa Ready/selector sai/Service không publish unready endpoints; phải kiểm tra `publishNotReadyAddresses` và trạng thái readiness.

### 5.3. Kiểm tra DNS từ **bên trong network namespace**

Nếu image RabbitMQ có `getent`/`nslookup`:

```bash
# Kiểm tra resolve một peer FQDN từ server-0:
kubectl -n messaging exec orders-rmq-server-0 -- \
  getent hosts \
  orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local

# Kiểm tra self FQDN trên server-0:
kubectl -n messaging exec orders-rmq-server-0 -- \
  getent hosts \
  orders-rmq-server-0.orders-rmq-nodes.messaging.svc.cluster.local
```

Nếu container thiếu `getent`, **không cài packages vào image production** hoặc thay entrypoint. Dùng **debug Pod do platform phê duyệt** ở namespace và network policy tương đương, hoặc RabbitMQ diagnostic resolver dưới đây.

Trên RabbitMQ node hoặc CLI có đúng Erlang runtime:

```bash
# CLI tra DNS qua Erlang resolver, không chỉ libc resolver:
rabbitmq-diagnostics resolver_info

# --offline tra hostname tại môi trường CLI, không kết nối remote node.
rabbitmq-diagnostics resolve_hostname \
  orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local \
  --address-family IPv4 --offline

# Chạy trên RabbitMQ node để kiểm tra server's resolver context.
rabbitmq-diagnostics resolve_hostname \
  orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local \
  --address-family IPv4
```

**Phân biệt:** `getent` dựa vào OS resolver, còn `rabbitmq-diagnostics resolve_hostname` phản ánh đường Erlang runtime mà RabbitMQ dùng. Nếu chúng cho kết quả khác, kiểm tra `/etc/hosts`, `/etc/resolv.conf`, Erlang inetrc/lookup order, IPv4/IPv6 và DNS caches.

### 5.4. DNS lỗi khi Pod mới khởi động

Một tình huống đặc trưng:

```text
epmd error for host
orders-rmq-server-1.orders-rmq-nodes.messaging.svc:
nxdomain (non-existing domain)

Error during startup: {error,no_epmd_port}
```

Có thể Pod vừa được tạo nhưng DNS cache còn ghi nhận kết quả **NXDOMAIN** từ trước khi EndpointSlice được cập nhật. RabbitMQ cần resolve hostname của chính mình và peers **ngay khi boot**. Nếu CoreDNS negative cache tồn tại lâu, Pod có thể `CrashLoopBackOff` rồi Ready sau một thời gian khi cache hết hạn.

Tài liệu RabbitMQ Kubernetes troubleshooting hướng dẫn xem xét giảm **CoreDNS cache interval** về khoảng **5–10 giây** trong môi trường bị ảnh hưởng, thay vì default khoảng 30 giây ở một số cấu hình. Đây là thay đổi **chung của DNS infrastructure**, chỉ platform admin thực hiện sau khi đánh giá tải DNS, rollout/rollback và version; **không tự sửa CoreDNS ConfigMap** chỉ vì một lần lookup thất bại.

Hãy kiểm tra:

1. Pod đã có `metadata.name` và `spec.hostname/subdomain` phù hợp với headless service chưa?
2. Service `orders-rmq-nodes` có `clusterIP: None` và selector match Pod labels không?
3. EndpointSlice có đúng endpoints IP/hostname và conditions không?
4. `publishNotReadyAddresses` có phù hợp với yêu cầu DNS **trước readiness** không?
5. CoreDNS pods còn Ready, Service `kube-dns` hoạt động, NetworkPolicy có cho UDP/TCP 53 không?
6. Pod đang dùng `dnsPolicy` đúng và `/etc/resolv.conf` có search domain cần thiết không?
7. DNS chỉ fail **lúc startup** (negative cache) hay fail **liên tục** (Service/endpoint/network/config)?

### 5.5. DNS trong Kubernetes không phải chỉ có UDP 53

DNS queries chủ yếu dùng UDP 53, nhưng TCP 53 có thể dùng khi response lớn, fallback hoặc tuỳ resolver. Một NetworkPolicy allow only UDP 53 có thể làm những truy vấn khác lỗi khó tái hiện. Đồng thời:

- CoreDNS truy cập Kubernetes API để biết Service/EndpointSlices.
- Pod↔Pod TCP distribution vẫn cần các cổng riêng sau khi DNS đã thành công.
- TLS/mTLS cần certificate SAN khớp Pod FQDN; DNS đúng nhưng TLS verify sai vẫn không liên lạc được.
- K8s Service endpoint tồn tại không chứng minh EPMD hoặc Erlang distribution port đang nhận kết nối.

### 5.6. Đừng chỉnh node name để “vượt” DNS nhanh

Thay `RABBITMQ_NODENAME` của một Pod đang có PVC có thể khiến nó được xem là **node khác** với metadata/member identity cũ. Với quorum/Raft state, đó không phải một đổi tên vô hại. Sửa đúng DNS/StatefulSet identity, không thay hàng loạt node names mà không có kế hoạch migration/backup/quorum.

## 6. VM và Kubernetes đều cần: node names, Erlang cookie, ports

DNS là điều kiện cần, nhưng **không đủ**. RabbitMQ nodes còn cần xác thực inter-node và giao tiếp qua Erlang distribution.

### 6.1. Short name / long name và hostname resolution

Erlang node names có dạng `rabbit@hostname`. Nếu dùng FQDN như `rabbit@rmq1.internal.example`, RabbitMQ và CLI phải được cấu hình **longnames** nhất quán:

```bash
# Chỉ minh họa biến môi trường trước khi khởi động node
# trong config deployment, KHÔNG tự đổi live node identity.
export RABBITMQ_USE_LONGNAME=true
export RABBITMQ_NODENAME=rabbit@rmq1.internal.example
```

Khi CLI chạy bên ngoài:

```bash
rabbitmq-diagnostics --longnames -n rabbit@rmq1.internal.example status
```

**Lưu ý:** đã dùng shortnames thì không thể chỉ bật `RABBITMQ_USE_LONGNAME` giữa một cluster đang chạy và hy vọng mọi members tiếp tục join bình thường. Đồng bộ cả config, certificates, DNS và on-disk node identity theo runbook version.

### 6.2. Erlang cookie

Các nodes trong cùng RabbitMQ cluster phải dùng **cùng Erlang cookie**, còn permissions file phải bảo mật (thường `0600` cho OS user sở hữu). Sai cookie có thể dẫn tới lỗi authentication/`nodedown` dù DNS và port đều reachable.

```bash
# Chỉ báo nơi CLI đọc cookie, không in nội dung bí mật.
rabbitmq-diagnostics erlang_cookie_sources

# Kiểm tra server node và CLI identity từ status.
rabbitmq-diagnostics status
```

Trong Kubernetes, cookie thường do Operator quản lý bằng Secret. Không copy literal cookie vào chat/ticket/log, không mở Secret cho mọi ServiceAccount và **không rotate cookie một Pod đơn lẻ** khi cluster đang chạy. Credential rotation liên node cần quy trình đồng bộ đặc biệt.

### 6.3. Những cổng cần kiểm tra

| Port mặc định | Thành phần | Có phải cổng duy nhất cần mở? |
| --- | --- | --- |
| `4369/TCP` | Erlang Port Mapper Daemon (**EPMD**) giúp tìm distribution port | Không, EPMD không thay kết nối distribution |
| `25672/TCP` | Erlang inter-node distribution (mặc định AMQP port + 20000) | Có thể đổi theo cấu hình; kiểm tra listener thực |
| `5672/TCP` | AMQP 0-9-1 client | Không phải Raft replication port |
| `5671/TCP` | AMQPS client khi TLS bật | Có thể không được bật hoặc khác |
| `15672/TCP` | Management UI/API HTTP theo config | Monitoring/control API, không thay distribution |
| `15692/TCP` | Prometheus RabbitMQ plugin theo config | Metrics, không thay cluster communication |
| `6000–6500/TCP` | Stream replication trong cấu hình phổ biến | Chỉ khi dùng Streams; tuân theo version/config |

Đối với Raft quorum queues, traffic replication thường đi qua **Erlang distribution**, không phải TCP 5672 mà ứng dụng dùng để publish. Một cấu hình cho phép AMQP clients nhưng chặn 25672 giữa RabbitMQ Pods có thể khiến **connection được chấp nhận nhưng quorum không tiến triển**.

Trên node chạy được CLI:

```bash
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
```

Từ Linux VM cùng mạng:

```bash
# Chỉ kiểm tra connectivity (khi nc có sẵn).
nc -vz rmq1.internal.example 4369
nc -vz rmq1.internal.example 25672

# Kiểm tra DNS trước, tránh nhầm refused và NXDOMAIN.
getent ahostsv4 rmq1.internal.example
```

Trong Kubernetes, NetworkPolicy phải cho đúng **pod selectors, namespace selectors, cả ingress/egress** của các RabbitMQ Pods. Nếu cloud firewall/security group/NACL chặn, thay NetworkPolicy trong cluster thôi chưa đủ.

### 6.4. Bảng quyết định sau khi DNS đã resolve

| DNS | TCP 4369 | TCP 25672 | Erlang auth | Hướng điều tra |
| --- | --- | --- | --- | --- |
| Fail | Chưa đáng tin | Chưa đáng tin | Chưa đáng tin | DNS Service/Endpoints/CoreDNS/hosts |
| OK | Fail | Chưa chắc | Chưa chắc | EPMD listener, firewall, NetworkPolicy |
| OK | OK | Fail | Chưa chắc | Distribution port/routing, port range, TLS firewall |
| OK | OK | OK | Fail | Erlang cookie, longname, node identity, timeouts |
| OK | OK | OK | OK | Raft queue members, disk/CPU/GC, leader election |

**Cẩn trọng:** một lần `nc -vz` thành công không chứng minh Raft traffic khỏe về latency/loss, và không phát hiện packet drops từng lúc. Dùng broker logs + metrics/RTT trong một cửa sổ đủ dài.

## 7. Follower bị lag và bắt kịp: không giống backlog consumer

### 7.1. Cơ chế catch-up

Raft followers của quorum queue nhận log entries từ leader. Nếu một follower tạm offline, rồi quay lại khi majority vẫn hoạt động, nó phải đồng bộ những entries đã bỏ lỡ; nếu dữ liệu cần thiết đã được compact, có thể cần snapshot theo cơ chế của phiên bản đang chạy.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant L as Raft Leader A
    participant F1 as Follower B
    participant F2 as Follower C (offline)
    P->>L: Publish E1..E100
    L->>F1: Replicate entries
    F1-->>L: Acknowledge replication
    L-->>P: Publisher confirms (majority satisfied)
    Note over F2: Offline, log index behind
    F2->>L: Reconnect and discover leader
    L-->>F2: Missing log entries / snapshot if required
    F2-->>L: Catch-up progress
    Note over L,F2: Healthy follower is no longer behind
```

**Leader + one up-to-date follower** trong queue 3-member có thể commit dù third follower lag; tuy nhiên khi một member khác mất, queue trở nên rất mong manh. Đừng thực hiện rolling restart một node đang healthy khi node còn lại vẫn lag hoặc offline.

### 7.2. Những nguyên nhân phổ biến khiến replica chậm

| Nhóm | Nguyên nhân | Bằng chứng cần xem |
| --- | --- | --- |
| Network | Loss/jitter, latency cao xuyên AZ, conn resets, firewall state | RTT, retransmits, Raft reconnect logs |
| Disk | PVC IOPS throttle, high fsync latency, disk full/resource alarm | Disk utilization/await/free, RabbitMQ alarms |
| CPU | Erlang schedulers bận, Kubernetes CPU throttling, GC pauses | Process/container CPU, scheduler metrics, logs |
| Resource contention | Nhiều queue leaders/streams, workload backfill lớn, compaction | Per-node queue placement, disk write rate |
| Startup/recovery | Node mới reboot, lượng missing entries lớn, WAL/snapshot | Boot logs, replica progress theo version |
| Topology/network DNS | Re-resolve peer host lỗi, Pod IP đổi, node name mismatch | EndpointSlice/Service, Erlang name resolution |
| Quorum membership | Member thực tế chưa được add/grow hoặc đã bị remove | Queue-specific member list |
| Version/config | Mixed incompatible versions, feature flags và configuration drift | Release matrix, server/operator logs |

**Không nhầm:** một consumer DB chậm làm `messages_ready` tăng nhưng quorum replicas có thể vẫn theo kịp hoàn toàn. Ngược lại, consumer ACK nhanh không có nghĩa follower đã catch up.

### 7.3. Chẩn đoán catch-up trên đúng queue

```bash
# Cùng một queue trên những nodes còn truy cập được:
rabbitmq-queues quorum_status orders.billing.q --vhost /orders

# Kiểm tra chạy/partition/alarms:
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics alarms

# Ngữ cảnh: xem node resource state và queue backlog.
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged
```

Xem **leader, followers, online/offline state, các chỉ số Raft indices hoặc tình trạng đồng bộ** nếu command/API của version xuất ra. Đừng giả định mọi RabbitMQ release đều có metric tên `replica_lag_seconds` hoặc mọi output có trường `commit_index`; kiểm tra `rabbitmq-queues help quorum_status` và Prometheus exporter metrics thực.

Trong RabbitMQ 4.3+, node quay lại với Raft log còn nguyên thường tự đồng bộ phần còn thiếu; **không yêu cầu** bạn chạy thủ công một “full sync” destructive. Nếu follower mất PVC/data hoặc member identity bị đổi, đó là **một loại sự cố khác** và cần runbook quorum membership/data recovery đã được phê duyệt.

### 7.4. Bốn sai lầm khi follower chậm

1. **Restart leader** để “buộc đổi leader”: có thể làm queue mất majority hoặc tăng election churn.
2. **Xóa WAL/segment files** để giảm disk: có thể phá state và mất message.
3. **Tăng producers/in-flight** trong lúc replica chậm vì IOPS: làm disk pressure/lag tệ hơn.
4. **Thêm broker node rồi cho rằng queue đã thêm follower**: queue membership cần được kiểm chứng, không suy từ cluster size.

### 7.5. Khi nào nên chờ, khi nào cần can thiệp?

**Có thể quan sát và cho catch-up tiếp tục** nếu leader+majority khỏe, missing entries giảm, storage/network còn headroom, confirm p99 và business SLO chấp nhận được.

**Cần escalations/maintenance plan** nếu lag tiếp tục tăng, follower không reconnect, disk/CPU I/O bão hòa, leader election lặp lại, publisher confirms/consumer ACK bị ảnh hưởng, hoặc một member còn lại sắp phải dừng vì maintenance.

**Không can thiệp phá hủy state** chỉ vì replica chưa theo kịp trong vài phút sau restart. Đo **xu hướng** chứ không chỉ một snapshot.

## 8. RabbitMQ Cluster Operator: đọc quorumStatus đúng cách

Khi RabbitMQ được triển khai bởi **RabbitMQ Cluster Operator**, có thể xem:

```bash
kubectl -n messaging get rabbitmqcluster orders-rmq \
  -o jsonpath='{.status.quorumStatus}'

kubectl -n messaging describe rabbitmqcluster orders-rmq
kubectl -n messaging get statefulset orders-rmq-server
kubectl -n messaging get pdb -o wide
```

Theo RabbitMQ Operator documentation, field `status.quorumStatus` được tính qua **reconciliation loop**, dựa trên health check API của các RabbitMQ Pods. Nó là **tín hiệu hỗ trợ maintenance**, không phải data-plane health check cho mỗi publish.

| `quorumStatus` | Ý nghĩa | Quyết định maintenance |
| --- | --- | --- |
| `ok` | Không phát hiện node quorum-critical trong lần kiểm tra gần đây | Có thể tiếp tục đánh giá; vẫn kiểm tra queue/client SLO |
| `ok (1 unavailable)` | Một Pod không được health check truy cập, chưa phát hiện critical node | **Chưa drain node khác** khi chưa điều tra unavailable |
| `quorum-critical: orders-rmq-server-0` | Dừng Pod được nêu có thể khiến quorum unavailable | **Không stop/restart** Pod đó |
| `quorum-critical: A, B (N unavailable)` | Nhiều critical nodes và unavailable peers | Tình trạng mong manh, ngừng rolling maintenance |
| `unavailable` | Không kiểm tra được các nodes hoặc cụm chưa ready | Không suy rằng dữ liệu mất; điều tra Pod/API/TLS/DNS |
| Trường rỗng/không tồn tại | Version không hỗ trợ hoặc chưa reconcile/status chưa có | Đọc version docs, sử dụng CLI queue checks |

### 8.1. Giới hạn của Operator status

- Chỉ cập nhật khi Operator reconcile; không phải stream cập nhật từng millisecond.
- Nếu Operator không truy cập được **Management API** của một Pod, có thể đánh dấu unavailable dù Pod/Raft hoạt động.
- Nếu đã bật TLS, certificate SAN cần phù hợp **Pod stable FQDN**; Operator có thể fail peer verify dù DNS A record đúng.
- Thay queue membership bằng CLI/API ngoài Operator có thể khiến status chậm phản ánh thực tế.
- `quorumStatus` không ngăn `kubectl delete pod --force`; pod preStop/PDB bảo vệ một số đường graceful stop nhưng không chặn mọi cưỡng bức.

Vì thế **trước khi dừng một node**, ngoài Operator status hãy chạy:

```bash
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical

kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-queues quorum_status orders.billing.q --vhost /orders
```

Lệnh quorum-critical exit nonzero hoặc output không chắc chắn → **dừng maintenance**, điều tra queue/stream/metadata online members. Không coi không chạy được CLI là “không có critical member”.

### 8.2. PodDisruptionBudget cũng không thay quorum check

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

**Đây là ví dụ**, label phải khớp actual pods do Operator tạo. PDB hạn chế các **voluntary evictions** như `kubectl drain`, không giúp khi VM chết, Pod bị force-delete, disk hỏng hoặc network partition. Nó cũng không hiểu queue nào có majority; kiểm tra riêng `quorumStatus` và members.

## 9. Runbook khôi phục an toàn theo nguyên nhân

### 9.1. Giai đoạn 0 — Bảo vệ dữ liệu và đóng băng thao tác nguy hiểm

Trong 5–10 phút đầu của một sự cố:

1. **Dừng rolling upgrades/scale-down/node drains** mới. Tránh dừng một node khỏe để “thử xem”.
2. Tách **thao tác chỉ đọc** (logs, DNS, status) khỏi thao tác ghi/khôi phục (restart, change policy, PVC, queue membership).
3. Ghi exact cluster name, vhost, queue, version, leader/members, những node reachable/unreachable từ mỗi phía.
4. Với publisher confirmations chưa đến: đánh dấu **UNKNOWN**, giữ durable outbox. Không retry flood với eventId mới.
5. Với consumer deliveries chưa ACK: chuẩn bị cho **redelivery** sau reconnect; inbox/idempotency bảo vệ DB side effects.
6. Kiểm tra `disk_free_limit`/memory alarms, leader election, network và storage trước khi chọn biện pháp.
7. Phân công incident owner và ghi timestamps; không chạy `reset` hay `forget_cluster_node` theo phỏng đoán.

### 9.2. Giai đoạn A — DNS/EPMD/node identity không thông

**Dấu hiệu:** `nxdomain`, `no_epmd_port`, peer discovery error, `cluster_status` không có node mặc dù Pod Running.

Quy trình:

1. So sánh Pod hostname/`RABBITMQ_NODENAME` với DNS dưới headless Service, EndpointSlices và Kubernetes namespace.
2. Resolve Pod self/peers **từ Pod**, dùng Erlang `resolve_hostname` và OS resolver.
3. Nếu DNS chưa resolve: xem CoreDNS readiness, negative caching, `publishNotReadyAddresses`, selector, NetworkPolicy TCP/UDP 53.
4. Nếu DNS đúng nhưng EPMD fail: kiểm tra TCP `4369`; nếu EPMD OK nhưng distribution fail: TCP `25672` hoặc port custom.
5. Nếu transport thông nhưng cluster join fail: so node names short/long, Erlang cookie/permissions, TLS/cert SAN và server logs.
6. Sửa **hạ tầng/nguyên nhân**, không đổi một Pod thành node name mới hay xóa PVC. Để RabbitMQ tự reconnect và sau đó kiểm tra Raft majority/catch-up.

**Điểm dừng:** không bắt đầu upgrade/restart khác cho tới khi `cluster_status` và `quorum_status` nhất quán, DNS resolution bền trong nhiều lần đo và clients xác nhận publish/consume.

### 9.3. Giai đoạn B — Majority bị mất nhưng peers có thể phục hồi

**Dấu hiệu:** queue 3-member chỉ còn một member online/reachable, hoặc cluster metadata majority bị mất; producers timeout/NACK, consumer delivery bị ngưng.

1. Xác nhận **members danh nghĩa** của queue và **members thật sự online/reachable**.
2. Xác định node missing do **network**, **VM suspend**, **Pod scheduling/PVC attach**, **disk full**, **Erlang cookie**, hay process crash.
3. Ưu tiên **khôi phục chính các members cũ với PVC/data identity nguyên vẹn**.
4. Nếu là network partition, khôi phục đường truyền giữa các bên (DNS, CNI, firewall, security groups); **không ép minority làm leader**.
5. Nếu process dừng, khởi động lại có kiểm soát **node đã dừng** sau khi xác nhận volume/config/identity. Không restart leader healthy và các members khác đồng thời.
6. Chờ queue members reconnect/replay log; xác minh leader/majority, rồi publisher confirms và consumer ACK.
7. Nếu **nhiều members mất vĩnh viễn dữ liệu** và không thể đạt majority, đó là tình huống **data recovery đặc biệt**; cần DBA/platform/vendor runbook, backup/replay và chấp nhận khả năng mất dữ liệu có phê duyệt. Không tự quyết `force_reset`.

**Không chạy:** `rabbitmqctl force_reset`, `rabbitmqctl reset`, `rabbitmqctl forget_cluster_node`, `rabbitmq-queues shrink`, xóa quorum queue hoặc xóa PVC với mục tiêu “tạo majority mới”. Những lệnh quản trị có thể có use case khẩn cấp ở tài liệu chuyên biệt, nhưng không phải biện pháp mặc định và có thể **mất message/metadata**.

### 9.4. Giai đoạn C — Majority khỏe nhưng follower catch-up chậm

1. Giữ **leader + majority members khỏe**; không chủ động stop thêm node.
2. Đo xu hướng follower catch-up, log replay/snapshot; không dựa queue Ready để đo Raft lag.
3. Kiểm tra NIC RTT/packet loss, PVC IOPS, fsync latency, disk pressure, CPU throttling và Erlang scheduler saturation.
4. Tạm pause các backfill/bulk producers, giảm ingress rate nếu storage quá tải; không tăng publisher in-flight vô hạn.
5. Tách hành vi leader election liên tục (network problem) khỏi một đợt catch-up ổn định (recovery).
6. Theo dõi health check/node-critical khi follower hoàn tất, kiểm tra mỗi queue còn đủ members như contract.
7. Nếu không có tiến triển, escalation tới DBA/platform hoặc RabbitMQ chuyên gia với version logs/metrics; **không xóa WAL/segment**.

### 9.5. Giai đoạn D — Verify phục hồi toàn diện

Phải đạt **bốn** điều kiện:

| Trụ cột | Câu hỏi xác minh |
| --- | --- |
| **Topology/network** | DNS ổn định, Erlang nodes nhìn nhau, không còn partition/epmd failures? |
| **Raft** | Queue/metadata groups có majority, leader ổn định, members online và catch-up hoàn tất/đang tiến triển an toàn? |
| **Application** | Publisher confirms/mandatory returns, consumer ACK/redelivery, outbox age và p99 processing trở lại SLO? |
| **Data integrity** | Source outbox, inbox/DB, DLQ/Retry đối soát event IDs; không bỏ sót/duplicate side effects? |

**Không đóng incident chỉ vì 3/3 Pods Ready hoặc RabbitMQ UI lên lại.**

## 10. Ví dụ quyết định: 5 tình huống cần phản ứng khác nhau

### Tình huống A — Follower C mất 30 giây

Queue 3 members: leader A, followers B/C. C offline nhưng A–B liên lạc bình thường. Confirm latency chỉ tăng nhẹ; queue có thể tiếp tục. Khi C trở lại, Raft tự đồng bộ delta. **Hành động:** giữ A/B, quan sát catch-up, không restart A/B; xác minh giảm lag trước maintenance.

### Tình huống B — Leader A bị cô lập, B–C còn liên lạc

B/C giữ majority 2/3, bầu một leader mới sau cửa sổ election. Các publish đang chờ có thể NACK/timeout hoặc mất confirm. **Hành động:** producer outbox đánh UNKNOWN, retry có backoff cùng eventId; consumer idempotent.

### Tình huống C — Chỉ A còn accessible

Queue 3 members, A là minority 1/3. Không thể commit mới, dù A vẫn trả TCP AMQP và Management. **Hành động:** khôi phục B/C hoặc network để có majority, không bật writes trên A bằng reset.

### Tình huống D — B thấy C qua Pod IP nhưng không resolve Pod FQDN

Kiểm tra Service/headless, EndpointSlice, CoreDNS negative cache, `RABBITMQ_USE_LONGNAME`. IP reachable **không đủ** nếu Erlang identity cần hostname. **Hành động:** sửa DNS/identity, sau đó xác minh distribution và Raft; không hardcode IP trong node name.

### Tình huống E — C trở lại, Ready=0 nhưng log replication chưa xong

Queue Ready=0 chỉ nói không có messages đang chờ delivery. C còn lag Raft entries/snapshot; nếu B rơi tiếp, A–C có thể không sẵn sàng như kỳ vọng. **Hành động:** đo catch-up và quorum-critical check; chưa drain/upgrade B. Không dựa Ready/Unacked để kết luận replica caught up.

## 11. Thiết kế khả dụng ngay từ đầu: placement và upgrades

### 11.1. Failure domains quan trọng hơn số replicas

Ba quorum members trên ba Pods **cùng worker node** không chịu được một node failure. Trên Kubernetes:

- Dùng Pod anti-affinity/topology spread theo `kubernetes.io/hostname` và `topology.kubernetes.io/zone`.
- Kiểm tra **actual placement**, không chỉ spec có anti-affinity.
- Storage/PVC zone topology phải tương thích với node rescheduling; một volume AZ-bound không tự mount ở AZ khác.
- Dùng PDB để hạn chế voluntary evictions và quorum-critical hooks.
- Có network policy cho peer-to-peer ports; kiểm thử sau mỗi thay đổi CNI/CoreDNS.

### 11.2. Rolling upgrade là chuỗi có điều kiện

Trước khi restart node tiếp theo:

1. Xác nhận queue quorum + Khepri metadata health, không có node-critical.
2. Xem `rabbitmq-diagnostics check_if_node_is_quorum_critical` trên **node dự định dừng**.
3. Kiểm tra follower vừa restart đã catch up, publisher confirm p99/consumer ACK rates ổn định.
4. Kiểm tra data PVC, disk/memory alarms, network/DNS và CPU.
5. Thực hiện **một node tại một thời điểm** theo supported upgrade path.
6. Chờ cluster đạt conditions trước khi tiến hành node tiếp theo.

RabbitMQ có lệnh `rabbitmq-upgrade await_online_quorum_plus_one` hỗ trợ việc chờ điều kiện đủ member cho rolling upgrade; nhiều deployment Operator đã có preStop hooks tương tự. Đây **không** phải sự thay thế monitoring, không nên chạy như “unblock” trên cluster đã mất majority.

### 11.3. Node mới không có nghĩa queue tự rebalance ngay

Việc tăng `RabbitmqCluster.spec.replicas` thêm RabbitMQ broker nodes không nhất thiết thêm quorum queue replicas tới node mới. Cần nhìn **member set mỗi queue**. Các thao tác `rabbitmq-queues grow/shrink` là thay đổi membership có hậu quả và có thể gây lag khi transfer lượng lớn data; phải có kế hoạch đầy đủ, version-specific docs và approval, không đưa vào playbook khôi phục thiếu DNS.

## 12. Java Client: reconnect, publisher confirms và trạng thái UNKNOWN

Khi queue mất majority, producer Java có thể vẫn duy trì AMQP connection tới một RabbitMQ node. Tuy nhiên publish không nhất thiết được commit/confirmed. Với network partition, TCP socket có thể tiếp tục ghi trong một khoảng thời gian trước khi heartbeat phát hiện lỗi.

### 12.1. Connection recovery **không** tự khôi phục messages chưa confirm

RabbitMQ Java Client có automatic connection/topology recovery (bật mặc định trong các bản client hiện đại). Nó có thể reconnect, khôi phục channels/listeners/topology, nhưng:

- Không tự buffer/replay publishes khi connection down.
- Không đảm bảo một message đã ghi vào socket chắc chắn đến broker.
- Không tự biến một publish timeout thành NACK có thể xác định.
- Không giải quyết channel-level lỗi cấu hình như `PRECONDITION_FAILED 406`.
- Khi topology/consumer recovery thành công, **delivery tags/sequence scopes** có thể thay đổi; không reuse chúng làm business ID.

Hãy lưu **business event** ở durable outbox trước khi dispatch. Mỗi publish attempt có `attemptId` riêng; `eventId` phải giữ nguyên qua retries.

### 12.2. Java Client connection tới nhiều broker endpoints

Mẫu tối thiểu:

```java
package com.example.rabbitmq.ha;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

public final class ClusterConnection {
    public static Connection open() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/orders");
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        // Lab: ba endpoint DNS độc lập.
        // Trên K8s có thể dùng ClusterIP Service do platform cung cấp.
        List<Address> addresses = List.of(
                new Address("rmq-a.internal", 5672),
                new Address("rmq-b.internal", 5672),
                new Address("rmq-c.internal", 5672));
        return factory.newConnection(addresses, "orders-publisher");
    }
}
```

Trong production **dùng TLS** khi chính sách yêu cầu, có CA trust và hostname verification; ví dụ trên chỉ cho lab mạng nội bộ. Không hardcode credentials vào source, không chọn các endpoints trên public Internet. Khi đã dùng Kubernetes ClusterIP Service, Client Service DNS trỏ tới Pods nhưng **không thay thế** queue-specific Raft availability: client có thể kết nối node không giữ queue member; RabbitMQ vẫn route commands nội bộ tới leader theo semantics.

### 12.3. Publish with confirms, không xóa outbox trước ACK

```java
package com.example.rabbitmq.ha;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

public final class ConfirmedPublisher {
    public enum Outcome { ACKED_ROUTING_UNVERIFIED, UNKNOWN }

    // Gọi đúng MỘT lần trên mỗi publishing channel mới.
    public void enableConfirms(Channel channel) throws Exception {
        channel.confirmSelect();
    }

    // Method một-attempt đơn giản. Channel do publishing thread sở hữu.
    public Outcome tryPublish(
            Channel channel,
            String eventId,
            String json) throws Exception {

        // Caller đã gọi enableConfirms(channel) trước attempt đầu tiên.

        var props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        try {
            channel.basicPublish(
                    "orders.events", "orders.created",
                    true, props,
                    json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            // Chưa xử lý basic.return trong demo:
            // broker ACK không chứng minh đã route tới queue.
            return Outcome.ACKED_ROUTING_UNVERIFIED;
        }
        catch (Exception e) {
            // Broker có thể đã commit rồi confirm bị mất.
            // Giữ outbox record, retry cùng eventId có backoff.
            return Outcome.UNKNOWN;
        }
    }
}
```

**Đây là mô hình đơn giản, không phải publisher production đầy đủ:** `waitForConfirmsOrDie` chỉ kiểm tra ACK/NACK, **không tự phân biệt mandatory return**. Vì vậy enum trả `ACKED_ROUTING_UNVERIFIED` thay vì `CONFIRMED`; với `mandatory=true`, producer phải xử lý `basic.return` để kết luận **UNROUTABLE** ngay cả khi confirm ACK. Caller phải gọi `enableConfirms` một lần khi tạo channel mới. Nếu channel bị đóng/invalid, caller phải tạo lại channel thay vì tiếp tục dùng.

Trong production dùng callback/`CorrelationData` để theo dõi sequence/attempt, giới hạn in-flight count/bytes, queue settlement bounded và durable outbox. Đừng đẩy retry publish trực tiếp trong Java Client I/O confirm callback.

### 12.4. Trạng thái cần có trong outbox

```text
PENDING
   | dispatch attemptId=eventId:3
   v
IN_FLIGHT
   | ACK + routed         -> CONFIRMED
   | Publisher NACK       -> NACKED (retry bounded)
   | basic.return         -> UNROUTABLE (repair routing)
   | Timeout/disconnect   -> UNKNOWN (reconcile/retry)

Retry:
  same eventId + new attemptId + backoff/jitter.
```

**Quorum majority mất không cho phép hứa “publish success”**: nếu ứng dụng cần báo đồng bộ kết quả publish, nó phải phân biệt “đã nhận yêu cầu HTTP” với “broker đã xác nhận”, hoặc chuyển sang workflow outbox pending có response contract rõ.

## 13. Spring Boot/Spring AMQP: publisher/consumer resilient nhưng không giấu lỗi

### 13.1. Cấu hình Spring Boot AMQP 0-9-1

Ví dụ ứng dụng service trong Kubernetes namespace `messaging`:

```yaml
spring:
  rabbitmq:
    host: orders-rmq.messaging.svc.cluster.local
    port: 5672
    virtual-host: /orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 30s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
```

Các thông số retry/heartbeat/prefetch chỉ là **điểm bắt đầu để benchmark**. Nếu dùng AMQPS thay vì AMQP plaintext, cần `spring.rabbitmq.ssl.*`/SSL bundle phù hợp Spring Boot version, host name verification và port TLS thực tế (thường 5671). Trong production, credentials phải từ Kubernetes Secret/secret store, không commit vào Git.

### 13.2. Correlated publisher: success chỉ khi ACK và không return

```java
package com.example.orders;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuorumAwarePublisher {
    private final RabbitTemplate rabbit;
    private final SettlementSink settlements;

    public QuorumAwarePublisher(
            RabbitTemplate rabbit, SettlementSink settlements) {
        this.rabbit = rabbit;
        this.settlements = settlements;
    }

    public void sendAttempt(String eventId, String json) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData data = new CorrelationData(attemptId);

        try {
            rabbit.convertAndSend(
                    "orders.events",
                    "orders.created",
                    json,
                    data);
        }
        catch (Exception e) {
            // Sending có thể fail trước/sau khi client viết socket:
            // bảo thủ đánh UNKNOWN và để outbox reconcile.
            settlements.enqueueUnknown(eventId, attemptId);
            return;
        }

        data.getFuture()
                .orTimeout(5, TimeUnit.SECONDS)
                .whenComplete((confirm, error) -> {
                    if (error != null) {
                        settlements.enqueueUnknown(eventId, attemptId);
                    }
                    else if (!confirm.isAck()) {
                        settlements.enqueueNack(eventId, attemptId);
                    }
                    else if (data.getReturn() != null) {
                        settlements.enqueueUnroutable(eventId, attemptId);
                    }
                    else {
                        settlements.enqueueConfirmed(eventId, attemptId);
                    }
                });
    }
}
```

`SettlementSink` là interface ứng dụng phải tự triển khai với các methods `enqueueUnknown`, `enqueueNack`, `enqueueUnroutable`, `enqueueConfirmed`. Nó nên giao việc cho durable outbox settlement worker, không JDBC blocking trong callback. `orTimeout` khiến future hoàn thành exceptionally khi timeout; **late ACK** có thể tới sau, vì vậy phải giữ trạng thái UNKNOWN và reconcile, không xóa outbox hoặc tạo eventId mới.

**Lưu ý converter:** `convertAndSend(String json,...)` với converter mặc định không tự bảo đảm `contentType=application/json`. Đặt JSON converter/MessagePostProcessor đúng schema, `messageId` và body encoding nếu downstream phụ thuộc. Code này minh họa **confirm correlation**, không phải message schema chuẩn.

### 13.3. Consumer manual ACK sau commit, xử lý redelivery

```java
package com.example.billing;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.billing.q",
                    ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            // processOnce phải commit DB + inbox idempotency
            // trong một transaction trước khi return.
            service.processOnce(eventId, message.getBody());
        }
        catch (PermanentEventException bad) {
            // Chỉ an toàn khi DLX/DLQ được cấu hình đúng.
            channel.basicReject(tag, false);
            return;
        }
        catch (Exception transientError) {
            // Không requeue hot loop. NACK false -> DLX/retry topology.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK nằm NGOÀI try handler: nếu basicAck IOException,
        // không gửi thêm NACK trên cùng channel/delivery tag.
        channel.basicAck(tag, false);
    }
}
```

`BillingService` và `PermanentEventException` là types ứng dụng phải định nghĩa. Khi mất majority hoặc channel mất sau DB commit, broker có thể **redeliver**; unique inbox/business constraint theo `eventId` giúp tránh duplicate side effects. Nếu queue chưa có DLX, `basicReject(false)`/`basicNack(false,false)` có thể **loại message**, vì vậy retry/DLQ và attempt limits là điều kiện trước khi chạy.

### 13.4. Đừng tăng concurrency khi queue không có leader

Quorum majority mất không phải consumer throughput bottleneck. Tăng từ 4 lên 100 consumers trong lúc queue không có leader có thể chỉ tạo reconnect/recovery storms, làm logs/CPU/connection count tăng. Sửa **Raft reachability** trước rồi mới quyết định scaling consumers theo database/API headroom.

### 13.5. Reconciling late confirmations và outbox

Nếu Spring correlation future đã timeout và sau đó broker ACK:

- Business event vẫn có cùng `eventId`.
- Outbox status cần idempotent state transitions (không cho late callback ghi đè terminal state sai).
- Mỗi lần publish retry có `attemptId` khác, nhưng consumer inbox chỉ dựa trên **eventId** cho cùng business stream.
- Nếu downstream side effect nằm ngoài DB như HTTP thanh toán, cần provider idempotency key/transaction boundary riêng.
- Không dùng publisher confirm để tuyên bố consumer đã commit; publisher và consumer ACK là hai signal độc lập.

## 14. Quan sát replica/quorum, DNS và business health

Một dashboard tốt có **ba lớp metrics và một lớp sự kiện**:

| Lớp | Dữ liệu | Nguồn |
| --- | --- | --- |
| Kubernetes/DNS | Pod readiness/restarts, EndpointSlice count, CoreDNS SERVFAIL/NXDOMAIN, DNS latency, Node/AZ placement | kube-state-metrics, CoreDNS, CNI, Kubernetes events |
| RabbitMQ node | `up` từng node, node alarms, connections/channel churn, disk free, memory, CPU/network | `rabbitmq_prometheus`, OS/node exporter |
| Quorum queues | Leader/member availability, quorum-critical nodes, Raft election/replica progress | `rabbitmq-queues quorum_status`, operator `quorumStatus`, Raft/queue metrics |
| Business | Confirm ACK/NACK/returns/UNKNOWN, oldest outbox age, consumer ACK/redelivery, DB commits | Java/Spring Micrometer, logs/traces/outbox/inbox |

### 14.1. Prometheus scrape theo node

Không scrape một RabbitMQ Client Service dạng load-balancer rồi coi như đã có toàn cluster. Ví dụ:

```yaml
scrape_configs:
  - job_name: rabbitmq-nodes
    scrape_interval: 15s
    static_configs:
      - targets:
          - rmq-a.internal:15692
          - rmq-b.internal:15692
          - rmq-c.internal:15692
        labels:
          environment: lab

  - job_name: rabbitmq-critical-queues
    scrape_interval: 15s
    metrics_path: /metrics/detailed
    params:
      family: [queue_coarse_metrics, queue_delivery_metrics]
      vhost: [/orders]
    static_configs:
      - targets:
          - rmq-a.internal:15692
          - rmq-b.internal:15692
          - rmq-c.internal:15692
        labels:
          environment: lab
```

Targets/labels chỉ là ví dụ lab. Trong Kubernetes dùng PodMonitor/ServiceMonitor/discovery để scrape **mỗi Pod**. `/metrics/detailed` **không trả đầy đủ metrics mặc định**; phải truyền `family`. Với queue families, đối chiếu leader/replica ownership trước khi `sum` qua `instance` để không đếm trùng logical queue.

### 14.2. Một số PromQL chẩn đoán **có giới hạn**

```promql
# Exporter/endpoint của node đang up hay không?
up{job="rabbitmq-nodes"}
```

```promql
# Ready backlog: đây KHÔNG PHẢI Raft follower lag.
rabbitmq_detailed_queue_messages_ready{
  job="rabbitmq-critical-queues"
}
```

```promql
# Redelivery rate do consumer/channel recovery.
rate(
  rabbitmq_detailed_queue_messages_redelivered_total{
    job="rabbitmq-critical-queues"
  }[5m]
)
```

**Không tồn tại một phép suy luận chung** “Ready=0 ⇒ replica caught up” hay “`up=1` ⇒ quorum healthy”. Với Raft leader/member/replication metrics, dùng family `ra_metrics` và kiểm tra **metric names/labels đúng version** từ endpoint `/metrics/detailed?family=ra_metrics`, không giả định mọi version đều expose `replica_lag_seconds`. Một số thông tin tốt nhất vẫn phải lấy từ `quorum_status`/Management API và structured logs.

### 14.3. Đề xuất metrics ở ứng dụng

| Metric đề xuất | Type | Alert/use case |
| --- | --- | --- |
| `app_rabbitmq_publish_confirm_latency_seconds` | histogram | p95/p99 tăng khi leader election/disk |
| `app_rabbitmq_publish_unknown_total` | counter | Confirm timeout/disconnect |
| `app_rabbitmq_publish_nack_total` | counter | Broker từ chối attempts |
| `app_rabbitmq_unroutable_total` | counter | Wrong exchange/binding/routing |
| `app_outbox_oldest_pending_age_seconds` | gauge | SLO event chưa được publish/commit |
| `app_consumer_processing_seconds` | histogram | DB/API bottleneck |
| `app_consumer_redelivered_total` | counter | Redelivery/failover |
| `app_business_committed_total` | counter | Side effects thực tế (idempotent) |

Các tên `app_*` chỉ là **metrics do ứng dụng định nghĩa**, không phải RabbitMQ builtin. Không đưa `eventId`/`orderId`/`attemptId` vào Prometheus labels; dùng logs/traces có phân quyền và sampling để điều tra từng event.

## 15. Alert và incident timeline: đừng chỉ dựa RabbitMQ Management UI

### 15.1. Các alert nên có

| Tín hiệu | Mức ưu tiên gợi ý | Vì sao? |
| --- | --- | --- |
| RabbitMQ node exporter `up=0` trong 2–5 phút | Warning/critical theo replica health | Một node không scrape được; chưa biết queue affected |
| RabbitMQ node count running ít hơn expected | Warning | Phát hiện node unreachable; cần quorum gate |
| Raft quorum unavailable cho queue critical | **Critical** | Business event pipeline không thể commit tiến triển |
| `quorumStatus=quorum-critical` hoặc unavailable Pods | Warning/critical theo maintenance context | Không được stop thêm node |
| Leader elections liên tục | Warning/critical khi kéo dài | Network/disk/CPU instability, confirm tail latency |
| Replica lag tăng liên tục qua vài cửa sổ | Warning | Catch-up không theo kịp, resilience suy giảm |
| DNS NXDOMAIN/SERVFAIL/timeout tăng | Warning/critical nếu liên quan broker pod | Pod unable to resolve peers |
| Erlang distribution socket connect failures | Warning | Node peers không thể lập/tái lập connection |
| Disk/memory resource alarm active | Critical | Có thể block producers |
| Publisher UNKNOWN/NACK tăng, confirm p99 tăng | Critical nếu ảnh hưởng SLO | Ứng dụng không biết event đã được broker nhận chưa |
| Consumer redelivery tăng đột biến sau failover | Warning | Cần idempotency/poison detection |
| Outbox oldest pending age vượt SLA | Critical | Business event ngừng tiến triển |

**Quy tắc cảnh báo:** thiếu một metric series không có nghĩa “giá trị bằng 0”. Cần phân biệt:

- **Target DOWN**: `up=0` có series cho target dự kiến.
- **Target MISSING**: target biến mất khỏi Kubernetes discovery; không còn `up` series cho node dự kiến.
- **Business SLO violated**: event chưa hoàn tất theo deadline; có thể xảy ra dù mọi exporter `up=1`.

### 15.2. Prometheus alert cho một target known

Trong môi trường có danh sách nodes và `job` tương ứng:

```yaml
groups:
  - name: rabbitmq-replication-safety
    rules:
      - alert: RabbitMQNodeMetricsDown
        expr: up{job="rabbitmq-nodes"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "RabbitMQ metrics endpoint unreachable"
          description: "Node {{ $labels.instance }} needs investigation"

      - alert: RabbitMQPublisherUnknownSpiking
        expr: |
          sum by(service)(
            rate(app_rabbitmq_publish_unknown_total[5m])
          ) > 0.1
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Publish confirmations becoming unknown"
          description: "Check Raft quorum, connectivity, disk and app outbox"
```

`app_rabbitmq_publish_unknown_total` là **counter minh họa do application instrument**, không phải RabbitMQ exporter metric. Ngưỡng `0.1/s` chỉ là giả định cần tuning theo traffic. Prometheus phải được cấu hình `rule_files` và Alertmanager routing phù hợp; alert `up==0` **không phát hiện target biến mất hẳn** khỏi discovery, nên cần inventory/expected-target alert riêng.

### 15.3. Raft-specific alerts không nên dựa metric name phỏng đoán

`/metrics/detailed?family=ra_metrics` có các số đo Raft tùy version. Khi xây alert:

1. Scrape endpoint với family `ra_metrics` trên từng RabbitMQ Pod.
2. Xem exporter output thật, type (counter/gauge), labels `vhost`/`queue`/`node`.
3. Map queue business-critical sang member sets thực; tránh nhầm queue có 2/3 với node cluster có 2/3.
4. Nếu thiếu metric đủ tin cậy, dùng scheduled **read-only quorum status probe** có tần suất/permissions kiểm soát và xuất application/operator metric riêng.
5. Alert nếu quorum mất, follower lag không giảm, elections churn **và** business confirms/age bị ảnh hưởng.
6. Không nhầm `rabbitmq_detailed_queue_messages_ready` với Raft log-index gap.

### 15.4. Ví dụ timeline sự cố

```text
10:00:00  CoreDNS negative cache hit khi Pod server-2 vừa được tạo
10:00:05  server-2 báo epmd host nxdomain, Pod CrashLoopBackOff
10:00:10  Majority leader server-0 + follower server-1 còn hoạt động
10:01:00  Một quy trình khác bắt đầu drain server-1
10:01:10  Queue mất 2/3 => publish timeout, outbox UNKNOWN tăng
10:02:00  Team dừng drain, điều tra PDB/quorumStatus
10:03:00  DNS/EndpointSlice server-2 ổn định; server-2 rejoin
10:04:00  Raft bắt đầu catch-up, leader/member online đủ majority
10:07:00  Follower catches up; publisher confirms trở lại
10:10:00  Outbox replay bounded, consumer redeliver có inbox dedup
10:20:00  Đối soát eventId source/inbox và p99 latency
```

**Bài học:** một DNS issue ban đầu chưa làm queue unavailable (vẫn A+B). Nhưng tiếp tục maintenance trên node B trong khi C chưa catch up đã biến sự cố thành mất majority. PDB và quorum-critical check giúp phòng tránh, còn outbox/inbox xử lý giai đoạn publisher/consumer bị gián đoạn.

## 16. Troubleshooting: bảng phân biệt root cause

| Triệu chứng | Bước xác minh | Hướng xử lý | Không nên làm |
| --- | --- | --- | --- |
| Pod `Running`, không resolve peer FQDN | `getent`/`resolve_hostname`, EndpointSlice, CoreDNS | Sửa DNS/headless/NetworkPolicy | Thay RABBITMQ_NODENAME thành Pod IP |
| `epmd error ... nxdomain` chỉ lúc startup | Pod creation time, CoreDNS negative cache | Chờ/hạ cache theo platform process | Xóa PVC/force-reset node |
| `no_epmd_port` sau DNS OK | Port `4369`, EPMD process/firewall | Sửa EPMD connectivity | Mở 5672 công khai |
| EPMD được nhưng nodes không join | `25672`, Erlang cookie, longnames | Sửa distribution/auth/name | Copy cookie ra logs |
| Node tự chạy thành standalone mới | Node name/PVC/peer discovery config khác | Khôi phục identity + peers theo runbook | Merge data dirs bằng tay |
| 3 Pods Ready nhưng cluster_status chỉ 2 | Network partition hoặc readiness health lệch | Đọc từ nhiều nodes, so pods/IP/FQDN | Coi Pods=3 là cluster healthy |
| Queue 3 members còn 2 online | Một unavailable, majority vẫn có | Giữ 2 members; phục hồi member thứ ba | Drain một member còn lại |
| Queue 3 members còn 1 online | Mất majority | Phục hồi 2 members cũ/network | Force-reset minority/loại member |
| Leader biến mất, two followers online | Raft election đang diễn ra | Quan sát election/confirm, retry bounded | Restart thêm follower |
| Follower catch-up còn lâu | Network/disk/CPU/large log gap | Đo trend, storage/IO, hạn chế bulk traffic | Xóa WAL/segments |
| `up=1` nhưng publisher timeout | Queue Raft unavailable, alarms, routing | Quorum status + alarms + returns | Tăng concurrency producer vô hạn |
| `quorumStatus=unavailable` | Operator API/TLS/DNS hoặc cluster down | Per-pod API + TLS SAN + Operator logs | Khẳng định tất cả queues đã mất |
| `quorumStatus=ok (1 unavailable)` | Health check không tới được Pod | Điều tra unavailable trước maintenance | Coi như all green |
| TLS fail sau đổi Pod names | SAN thiếu FQDN, CA/peer verify sai | Reissue cert đúng SAN/trust | Tắt TLS verify production |
| Disk alarm active và follower lag | Disk pressure hoặc IOPS throttle | Storage resize/IOPS, giảm ingress | Hạ disk_free_limit để ép nhận |
| Consumer redelivery tăng sau election | Channel/ACK loss | Inbox idempotency, retry bounded | Auto-ACK để biểu đồ đẹp |
| Outbox pending tăng dù Ready=0 | Broker không route/confirm, no leader | Confirms/returns/quorum, source outbox | Kết luận event processed |
| StatefulSet Pod stuck Terminating | Quorum-critical preStop hoặc PVC issue | PDB/quorum status, Operator logs | Force delete vì thấy lâu |
| Một queue không khỏe nhưng queue khác bình thường | Member sets/leaders khác nhau | Queue-specific quorum_status | Restart cả cluster |

## 17. Diễn tập trên cluster lab: 20 bài thực hành

**Yêu cầu môi trường:** RabbitMQ Cluster Operator ba-node trên ba worker hosts/AZ (hoặc ba VM/containers với storage riêng), **quorum queue ba members**, isolated namespace/vhost, event IDs giả và ứng dụng test có outbox/inbox. Các bài fault injection được mô tả ở mức thao tác phê duyệt; **không áp production**, không dùng lệnh phá data. Nếu chỉ có cluster một node, chỉ làm các bài DNS/metrics/quorum calculations/Java test lý thuyết và **không giả nhận đã kiểm thử majority**.

### Bài 1 — Tính majority của queue

Điền bảng N=1,2,3,4,5,7 và số lỗi chịu được. Vẽ topology queue 3 members A/B/C và chỉ ra bên nào có quyền commit khi partition A | B+C.

**PASS:** hiểu đó là members của **một Raft group**, không nhất thiết toàn broker cluster.

### Bài 2 — Đọc cluster_status từ nhiều nodes

```bash
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-diagnostics cluster_status
kubectl -n messaging exec orders-rmq-server-2 -- \
  rabbitmq-diagnostics cluster_status
```

**PASS:** chỉ ra membership/running nodes trong mỗi view. Nếu sai khác, điều tra network trước khi sửa.

### Bài 3 — Xác minh quorum queue leader/members

Tạo queue test `lab.quorum.q` ba members, chạy `rabbitmq-queues quorum_status lab.quorum.q --vhost /orders`. So sánh queue member set với ba RabbitMQ Pod nodes.

**PASS:** biết leader/followers, số online; không nhầm quorum queue 1 member với cluster 3 nodes.

### Bài 4 — Kiểm tra DNS Pod self/peer

Từ Pod server-0, resolve Pod FQDN của server-0 và server-1 bằng Erlang `resolve_hostname` và `getent hosts` khi có.

**PASS:** giải thích khác biệt giữa Pod stable FQDN và Client Service DNS.

### Bài 5 — EndpointSlice và CoreDNS

Đọc `kubectl get svc orders-rmq-nodes -o yaml`, EndpointSlices và Pod readiness. Thực hiện `nslookup`/`getent` nhiều lần trên debug Pod test.

**PASS:** tìm đúng selector, publishNotReadyAddresses, Pod IP và DNS name; không tự thay CoreDNS config production.

### Bài 6 — NXDOMAIN có thể là negative caching

Trong lab, mô phỏng việc lookup FQDN Pod trước khi endpoint xuất hiện, sau đó tạo Pod/EndpointSlice và quan sát thời gian lookup mới có A record. Đánh giá TTL/negative caching theo cấu hình lab.

**PASS:** phân biệt `NXDOMAIN` tạm thời lúc boot và Service selector sai tồn tại lâu.

### Bài 7 — EPMD và Erlang distribution ports

Kiểm tra TCP 4369/25672 giữa các Pods bằng debug utility được phép; đối chiếu `rabbitmq-diagnostics listeners` và NetworkPolicy.

**PASS:** không nhầm mở 5672 cho AMQP clients là đủ cho clustering.

### Bài 8 — Erlang cookie/longnames

Chỉ **đọc** `rabbitmq-diagnostics erlang_cookie_sources`, node names và longname settings; không hiển thị cookie content. Tạo config note xác định identity requirements.

**PASS:** hiểu cookie phải khớp, longnames thống nhất và không đổi node identity tuỳ tiện khi đã có PVC.

### Bài 9 — Một follower tạm unavailable

Trong cluster lab ba-node, dùng quy trình **graceful stop một member** (nếu quorum-critical check cho phép) hoặc network test fault đã được platform phê duyệt. Quan sát leader+majority còn hoạt động và producer confirmed event IDs.

**PASS:** A+B tiếp tục nếu C offline, không restart A/B cùng lúc.

### Bài 10 — Leader election khi leader unavailable

Chọn queue test, xác định leader qua `quorum_status`. Trong lab, tạm đưa leader offline khi hai followers khỏe. Đo thời gian election, publish NACK/UNKNOWN, consumer redelivery sau khôi phục.

**PASS:** side effect không nhân đôi nhờ inbox dedup, không tuyên bố mọi in-flight confirms đều chắc chắn failed.

### Bài 11 — Mất majority

Chỉ trong **lab riêng**, tạo tình huống queue 3 members mà **không nhóm nào giữ 2/3 connectivity** theo test plan đã duyệt. Quan sát queue unavailable nhưng AMQP TCP có thể vẫn reachable.

**PASS:** không publish thành công trên minority; khôi phục network/members cũ và đối soát event IDs. Không reset/delete Raft state.

### Bài 12 — Follower catch-up sau reconnect

Tạo một khoảng follower offline có giới hạn, tiếp tục publish test events trên majority, rồi cho follower trở lại. Theo dõi quorum status, logs và disk/network throughput.

**PASS:** majority có thể tiếp tục; follower đồng bộ phần missing entries, không nhầm với consumer queue Ready.

### Bài 13 — Disk IOPS làm follower chậm

Dùng **lab storage có throttle được quản trị**, thay đổi IO capability hoặc tạo tải disk test có giới hạn; quan sát confirm p99, leader election và catch-up. Không dùng `dd` ghi đầy production disk.

**PASS:** phân biệt disk latency với lỗi DNS, đo IOPS/await thay vì reset queue.

### Bài 14 — Resource alarm khác lost majority

Trong broker lab, mô phỏng disk alarm bằng thay ngưỡng có rollback thay vì ghi đầy volume. So sánh `rabbitmq-diagnostics alarms` và `quorum_status`.

**PASS:** hiểu disk alarm block publishers dù Raft majority vẫn có, không coi hai lỗi là một.

### Bài 15 — Operator quorumStatus

Đọc `RabbitmqCluster.status.quorumStatus` các trạng thái `ok`, `ok (N unavailable)`, `quorum-critical` và `unavailable` bằng kết quả lab hoặc synthetic examples.

**PASS:** không cho phép rolling maintenance khi còn unavailable/critical.

### Bài 16 — PDB và drain gate

Kiểm tra PodDisruptionBudget của lab, Pod placement và `check_if_node_is_quorum_critical` trước khi thực hiện một voluntary node drain có quyền. Quan sát nếu PDB chặn.

**PASS:** không bỏ PDB hoặc force-delete Pod để “lách” yêu cầu quorum.

### Bài 17 — Java Client recovery không replay publish

Gửi test events với publisher confirms và durable outbox, ngắt network client↔broker trong lab. Quan sát auto reconnect chỉ khôi phục connection; các attempts chưa confirm cần do ứng dụng retry.

**PASS:** eventId giữ nguyên, producer không đánh dấu SENT chỉ vì `basicPublish` return.

### Bài 18 — Spring consumer ACK/redelivery

Consumer manual ACK sau database commit, mô phỏng channel/connection loss trước ACK. Kiểm tra event được redeliver nhưng `processOnce` có inbox unique key.

**PASS:** duplicate delivery không thành duplicate business side effect.

### Bài 19 — Grafana/Prometheus alert

Scrape mọi node, thêm dashboard `up`, Pod restart, disk/free, queue Ready/Unacked, ACK/redelivery rates, app UNKNOWN/outbox age. Giả lập một target down và một target bị xoá khỏi discovery.

**PASS:** phân biệt exporter DOWN/MISSING, không kết luận `up=1` chứng minh quorum.

### Bài 20 — Recovery checklist và postmortem

Cho scenario: DNS peer server-2 lỗi lúc boot, server-1 đang được drain, publisher UNKNOWN tăng, server-0 vẫn trả AMQP TCP. Lập runbook ưu tiên:

1. Pause drain.
2. Xác định queue majority từ member set.
3. Kiểm tra DNS/headless/CoreDNS server-2.
4. Khôi phục server-2/server-1 an toàn và theo dõi catch-up.
5. Replay outbox bounded, inbox dedup.
6. Đối soát eventIds/DLQ và capacity metrics.

**PASS:** không reset/force-delete/quorum shrink, biết cách chứng minh phục hồi dữ liệu thay vì chỉ thấy Pods Ready=3.

## 18. Runbook ra quyết định nhanh cho on-call

Khi nhận cảnh báo RabbitMQ mất đa số, on-call nên dùng checklist quyết định **theo bằng chứng**, không chọn thao tác theo cảm giác. Bảng dưới là **gợi ý thứ tự**; mỗi cụm production cần runbook, RTO/RPO và escalation owners riêng.

### 18.1. Bảng quyết định

| Kết quả điều tra | Đường xử lý ưu tiên | Stop condition |
| --- | --- | --- |
| DNS Pod self/peer thất bại | Sửa Service/EndpointSlice/CoreDNS/NetworkPolicy; đợi resolver ổn định | Không đổi node name/cookie/PVC |
| DNS OK, EPMD `4369` không kết nối | Kiểm tra process listener/transport/firewall | Không assume 5672 reachable = cluster healthy |
| EPMD OK, distribution `25672` fail | Sửa network port/security groups/CNI | Không restart leader chỉ để thử |
| Ports OK, auth Erlang fail | Xác minh cookie source/permissions/longnames | Không in cookie hoặc rotate một node |
| Queue còn majority, follower offline | Bảo vệ members còn lại, sửa missing member | Không drain healthy member |
| Majority tồn tại, leader election một lần | Chờ election, xem publisher UNKNOWN và p99 | Nếu election lặp lại, điều tra network/storage |
| Queue mất majority, members vẫn có data | Khôi phục đường truyền/node identities/volumes cũ | Không force_reset/shrink/xóa PVC |
| Majority ổn, follower lag giảm đều | Giữ network/disk headroom, quan sát đến catch-up | Không restart leader/đổi membership |
| Majority ổn, follower lag tăng | Kiểm tra IOPS/CPU/network, throttle bulk ingress | Không tăng producer traffic |
| Disk alarm trên một node | Giảm ingress, phục hồi storage headroom theo runbook | Không hạ limit để ép nhận writes |
| Queue healthy nhưng outbox lag | Kiểm tra routing, confirms, consumer capacity | Không coi queue health=business success |
| Mất vĩnh viễn >= majority members' data | Escalate DR/vendor, xác định recovery strategy/RPO | Không tự tạo cluster mới bằng destructive CLI |

### 18.2. Thứ tự 10 lệnh quan sát tối thiểu

Mẫu trên Kubernetes RabbitMQ Cluster Operator; đổi tên phù hợp:

```bash
# 1. Kubernetes RabbitMQ CR / quorum summary
kubectl -n messaging get rabbitmqcluster orders-rmq -o yaml

# 2. Node/Pod placement
kubectl -n messaging get pods -o wide

# 3. Service/headless DNS source
kubectl -n messaging get svc orders-rmq orders-rmq-nodes

# 4. Headless endpoints
kubectl -n messaging get endpointslices \
  -l kubernetes.io/service-name=orders-rmq-nodes -o wide

# 5. Operator logs; tìm reconcile/TLS/Pod checks failures
kubectl -n rabbitmq-system logs \
  deployment/rabbitmq-cluster-operator --tail=100

# 6. Node view 0
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics cluster_status

# 7. Node view 1
kubectl -n messaging exec orders-rmq-server-1 -- \
  rabbitmq-diagnostics cluster_status

# 8. Queue-specific Raft health
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-queues quorum_status orders.billing.q --vhost /orders

# 9. Disk/memory alarms
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics alarms

# 10. Maintenance decision for node 0
kubectl -n messaging exec orders-rmq-server-0 -- \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Nếu một Pod không chạy/không reachable, `kubectl exec` sẽ thất bại: đó là một **finding**, không phải lý do dừng toàn bộ điều tra. Dùng `kubectl logs --previous`, Pod events, PVC/CSI status và chạy lệnh trên member khác còn hoạt động. Không lấy kết quả từ chỉ **một node** trong partition rồi cho rằng mọi node đều có cùng view.

### 18.3. Incident report mẫu

```yaml
incident:
  id: INC-RMQ-EXAMPLE
  severity: SEV2
  first_seen: "2026-11-28T01:15:00Z"
  environment: lab
  cluster: orders-rmq
  rabbitmq_version: "4.3.x"
  symptoms:
    - "quorum-status: unavailable on one critical queue"
    - "server-2: DNS NXDOMAIN while booting"
    - "publisher confirms UNKNOWN increased"
  cluster_views:
    server_0: "sees server_0 and server_1"
    server_1: "sees server_0 and server_1"
    server_2: "pod restarting / unreachable"
  queue:
    name: orders.billing.q
    vhost: /orders
    members_expected: 3
    majority_required: 2
    members_online: 2
  decision:
    - "Pause maintenance on server_1"
    - "Fix DNS and verify Erlang distribution"
    - "Allow server_2 to rejoin with existing PVC"
    - "Observe follower catch-up"
    - "Reconcile outbox/inbox event IDs"
  forbidden_actions:
    - force_reset
    - delete_pvc
    - force_delete_quorum_critical_pod
```

Thông tin trên là **tình huống mô phỏng**, không phải incident đã xảy ra. Trong production, tránh ghi secrets/IP cá nhân/customer payload vào báo cáo. Tách `actual findings` khỏi `assumptions`, ghi source và timestamps, cập nhật khi node views thay đổi.

## 19. Checklist trước/sau khi sửa cụm production

### A. Phân biệt nguyên nhân

- [ ] Đã xác định RabbitMQ/Kubernetes/Operator version, Node names short/long và vhost/queue bị ảnh hưởng.
- [ ] Đã kiểm tra `cluster_status` từ nhiều nodes, không chỉ Pods Ready.
- [ ] Có danh sách **member set theo từng quorum queue**, majority requirement và queue leader.
- [ ] Không suy từ broker node count rằng quorum queue có cùng replication factor.
- [ ] Có thông tin riêng cho Khepri metadata majority trên RabbitMQ 4.3+.
- [ ] Đã tách DNS resolution failure, EPMD/distribution port failure, cookie/longname authentication failure.
- [ ] Kiểm tra Pod FQDN, headless Service selector, EndpointSlices, Pod readiness, CoreDNS/network policy.
- [ ] Nếu thấy `nxdomain` khi boot, đã xem xét negative DNS cache/endpoint timing.
- [ ] Kiểm tra cả UDP/TCP 53, Erlang 4369/25672 và relevant custom ports.
- [ ] Không dùng IP thay cho stable Erlang node name trên StatefulSet có PVC.
- [ ] Phân biệt queue consumer backlog với Raft follower replication lag.
- [ ] Có logs/metrics về leader elections, follower recovery, disk IOPS/CPU/network.

### B. Bảo vệ majority và dữ liệu

- [ ] Đã pause rolling upgrade, scale-down, node drain nếu quorum chưa khỏe.
- [ ] Đã chạy `check_if_node_is_quorum_critical` trước mỗi voluntary stop.
- [ ] Đã đọc `RabbitmqCluster.status.quorumStatus` và hiểu giới hạn reconcile timing.
- [ ] PDB và topology spread/anti-affinity đúng actual Pod placement.
- [ ] Không force-delete Pod đang quorum-critical, không xóa PVC/raft log để “khởi động lại”.
- [ ] Không dùng `reset/force_reset/forget_cluster_node/shrink` khi chưa có recovery approval.
- [ ] Nếu missing majority, ưu tiên phục hồi **members cũ + persisted identities/data**.
- [ ] Nếu mất vĩnh viễn dữ liệu nhiều members, đã escalated tới DR/vendor và RPO decision.
- [ ] Không ép minority tiếp nhận writes, không mở network split-brain “fix” bằng thủ thuật.
- [ ] Không triển khai release mới trong lúc follower đang catch-up với capacity không đủ.

### C. Ứng dụng và capacity

- [ ] Producer bật publisher confirms, mandatory returns, giữ outbox khi ACK chưa đến.
- [ ] Phân loại ACK+routed, NACK, UNROUTABLE, UNKNOWN.
- [ ] Retry giữ business eventId, attemptId riêng, backoff/jitter và bounded in-flight.
- [ ] Consumer manual ACK/container ACK sau DB commit, inbox idempotency.
- [ ] Retry/DLX/DLQ có owner, không chạy requeue hot loops làm quá tải broker.
- [ ] Khi majority mất, không scale producer/consumer bừa; fix Raft reachability.
- [ ] Disk/memory alarms, IOPS, network RTT và CPU throttling đã được kiểm tra.
- [ ] Không tự động replay toàn bộ outbox sau reconnect; ramp up theo capacity.
- [ ] Application metrics theo dõi publish UNKNOWN/returns, consumer redelivery, outbox oldest age.

### D. Xác nhận phục hồi

- [ ] DNS Pod self/peer resolve ổn định từ Erlang runtime và đúng FQDN.
- [ ] Các nodes có cluster views nhất quán, EPMD/distribution hoạt động.
- [ ] Mọi critical queue có elected leader, đủ majority members và replica catch-up đạt yêu cầu.
- [ ] Không còn unexpected election churn/partition alarms.
- [ ] Operator status không có critical/unavailable chưa điều tra; PDB/maintenance gate khôi phục.
- [ ] Publisher confirms và routing thực với mandatory returns được kiểm chứng.
- [ ] Consumers commit/ACK và redelivery giảm, handler p95/p99 đáp ứng SLO.
- [ ] Backlog/source outbox age và DLQ không tăng bất thường.
- [ ] Outbox/inbox event IDs đối soát, duplicate physical deliveries không tạo duplicate side effects.
- [ ] Incident report có timeline, root cause, cấu hình trước/sau, owner và next preventive action.

## 20. Câu hỏi tự kiểm tra

1. RabbitMQ cluster có 3 Pods Running có nghĩa mọi quorum queue đều có 3 members không?
2. Majority của queue có 1, 2, 3, 4 và 5 members là bao nhiêu?
3. Queue 3 members còn 1 reachable member có được nhận writes có xác nhận không?
4. Queue 3 members có leader mất nhưng 2 followers còn liên lạc được sẽ xảy ra điều gì?
5. Sự khác nhau giữa **node unreachable** và **quorum queue lost majority** là gì?
6. Vì sao `rabbitmq-diagnostics cluster_status` từ chỉ một node có thể không đủ?
7. `rabbitmq-queues quorum_status` bổ sung điều gì mà cluster_status không thể kết luận?
8. Vì sao RabbitMQ 4.3 có thêm metadata majority concern với Khepri?
9. Những khác biệt quan trọng giữa partition handling 4.2 và 4.3 là gì?
10. `RabbitmqCluster.status.quorumStatus=ok (1 unavailable)` có cho phép tiếp tục drain node khác không?
11. Tại sao `quorumStatus` có thể stale sau khi thay queue membership trực tiếp?
12. `check_if_node_is_quorum_critical` dùng vào thời điểm nào?
13. PodDisruptionBudget bảo vệ voluntary disruption hay mọi loại failure?
14. Client ClusterIP Service DNS khác với headless Pod FQDN ở đâu?
15. Tên `orders-rmq-server-1.orders-rmq-nodes.messaging.svc.cluster.local` có vai trò gì với Erlang node identity?
16. Vì sao Pod IP reachable nhưng RabbitMQ nodes vẫn không join cluster?
17. Khi log báo `nxdomain` lúc Pod boot, nên kiểm tra Service/EndpointSlice/CoreDNS gì?
18. Negative DNS caching có thể làm Pod `CrashLoopBackOff` rồi tự Ready sau một thời gian như thế nào?
19. Vì sao NetworkPolicy phải cho UDP/TCP 53 ngoài AMQP ports?
20. EPMD thường dùng cổng nào? Distribution port thường là gì?
21. Vì sao mở `5672` giữa RabbitMQ Pods không đủ cho peer-to-peer Raft?
22. Erlang cookie có ý nghĩa gì? Có nên in cookie vào logs/CI không?
23. Khi dùng FQDN node names, `RABBITMQ_USE_LONGNAME` cần áp dụng ra sao?
24. `resolve_hostname` giúp kiểm tra điều gì khác với `getent`?
25. Vì sao không tự đổi `RABBITMQ_NODENAME` trên Pod đang có PVC?
26. Follower catch-up lag và queue consumer Ready backlog khác nhau thế nào?
27. Một follower chưa caught up có nhất thiết làm publisher mất khả dụng nếu leader và majority còn không?
28. Những nguyên nhân disk/network/CPU nào khiến follower catch-up kéo dài?
29. Vì sao tăng publisher in-flight trong khi disk saturated có thể làm lag tệ hơn?
30. Khi quorum queue chỉ còn hai trong ba members online, có nên rolling restart một member trong hai không?
31. Khi mất majority, vì sao `force_reset`/xóa Raft files là giải pháp nguy hiểm?
32. Nếu node bị partition nhưng PVC/data còn, nên ưu tiên phương án khôi phục nào?
33. Java Client automatic recovery có tự buffer/replay publishes chưa confirm không?
34. Tại sao publisher confirm timeout phải coi là UNKNOWN chứ không phải chắc chắn FAILED?
35. Mandatory return và confirm ACK có thể cùng xảy ra khi message unroutable không?
36. Khi consumer DB commit rồi mất ACK, redelivery có thể tạo duplicate side effects như thế nào?
37. Vì sao ứng dụng cần inbox unique key theo business eventId?
38. `up{job="rabbitmq-nodes"}=1` có chứng minh queue có majority không?
39. Một target biến mất khỏi service discovery có biểu hiện khác `up=0` thế nào?
40. Cần thu thập bằng chứng nào để kết luận replica đã catch up?
41. Vì sao thêm node RabbitMQ không tự bảo đảm queue member set mở rộng?
42. Khi network DNS vừa phục hồi, vì sao nên chờ Raft catch-up trước khi upgrade tiếp?
43. Một resource alarm có thể khiến publish timeout dù quorum vẫn healthy bằng cách nào?
44. Vì sao không thể đóng incident chỉ dựa trên `Pods Ready=3/3`?
45. Bốn trụ cột cần kiểm chứng khi tuyên bố khôi phục hoàn toàn là gì?

## 21. Tài liệu tham khảo

Tài liệu chính thức có thay đổi đáng kể **giữa RabbitMQ 4.1, 4.2 và 4.3**, nhất là Khepri/partitions. Trước khi thao tác recovery cần ghi phiên bản đang chạy và đối chiếu tài liệu đúng nhánh:

- [RabbitMQ — Quorum Queues: Raft, Members, Leader Election and Catch-up](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering and Network Partitions (RabbitMQ 4.3+)](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Network Partitions (RabbitMQ 4.2)](https://www.rabbitmq.com/docs/4.2/partitions)
- [RabbitMQ — Clustering Guide: Erlang Cookie, Names, Ports](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation)
- [RabbitMQ — Networking: Erlang Resolver and Node Names](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Troubleshooting Network Connectivity](https://www.rabbitmq.com/docs/troubleshooting-networking)
- [RabbitMQ — Quorum and Operational Health Checks](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Upgrading RabbitMQ (Quorum Critical Checks)](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — RabbitmqCluster Operator: Using Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Cluster Operator: Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status)
- [RabbitMQ — Cluster Operator Troubleshooting (DNS NXDOMAIN)](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator)
- [RabbitMQ — Monitoring in Kubernetes](https://www.rabbitmq.com/kubernetes/operator/operator-monitoring)
- [RabbitMQ — Prometheus Metrics and Family Filters](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability and Publisher Recovery](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide: Automatic Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Tutorial 7 (Java): Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [Spring AMQP — RabbitTemplate and Publisher Confirm Callbacks](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Containers and Manual ACK](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Kubernetes — StatefulSets and Stable Pod Identity](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Services, Headless Services and EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Pod Disruptions and PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
