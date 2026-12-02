# Readiness, liveness và tránh khởi động lại broker sai nguyên nhân

## 1. Bối cảnh và mục tiêu

Bài học nằm trong chương **Triển khai** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trong một hệ thống nhắn tin bất đồng bộ, publisher gửi message qua exchange, queue, binding và routing; Java Client hoặc Spring AMQP tiêu thụ bằng acknowledgements. Độ tin cậy còn phụ thuộc publisher confirms, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và khả năng vận hành cluster. Một health check đặt sai có thể phá hỏng các bảo đảm này dù code publisher/consumer không có lỗi.

Hãy xét một cụm RabbitMQ ba node ở Kubernetes:

- `rabbit@rabbit-0`, `rabbit@rabbit-1` và `rabbit@rabbit-2`, mỗi node có PersistentVolume riêng.
- Queue `orders.critical` là quorum queue ba members, cần majority **2/3**.
- Một số classic queues đang lưu dữ liệu **chỉ ở node sở hữu queue**.
- Spring Boot producers có publisher confirms/returns; consumers ack sau khi ghi DB và có idempotency.
- Một node bị **disk alarm** trong giờ cao điểm, khiến publisher bị chặn. Readiness probe của deployment kiểm tra `check_local_alarms`, còn liveness probe cũng chạy cùng lệnh đó.
- Kubernetes liên tục kill node có disk alarm rồi restart; node vừa khởi động lại chưa kịp catch up, vẫn thiếu disk; producers retry, consumers redeliver, hai node còn lại tăng tải.

**Vấn đề gốc là thiếu disk**, nhưng cấu hình liveness đã biến resource pressure thành một chuỗi restart không giúp ích, thậm chí làm giảm tính sẵn sàng và tăng nguy cơ thiếu quorum.

Bài này trả lời câu hỏi: **khi nào nên rút broker khỏi traffic, khi nào cần chờ broker tự phục hồi, và khi nào restart thực sự là hành động hợp lý?**

### 1.1. Sau bài học, bạn có thể

1. Phân biệt ba loại Kubernetes probes: **startup**, **readiness**, **liveness**, cùng tác động thật sự của mỗi loại.
2. Nhận biết **mức độ kiểm tra**: Erlang runtime, RabbitMQ application, listener TCP, cluster metadata, quorum queues/streams, broker resource alarms và end-to-end message flow.
3. Chọn probe nhẹ, ít false-positive cho RabbitMQ; hiểu tại sao **AMQP TCP readiness + không đặt liveness probe** là baseline RabbitMQ khuyến nghị.
4. Tránh deadlock **StatefulSet `OrderedReady` + readiness yêu cầu broker boot hoàn tất**, nhất là khi Khepri cần majority sau full-cluster outage.
5. Cấu hình Kubernetes StatefulSet/Cluster Operator, PersistentVolume, DNS, startup budget và graceful termination một cách phù hợp.
6. Dùng `rabbitmq-diagnostics`, management health endpoints, Prometheus và logs để xác định đúng tầng lỗi.
7. Phân biệt lỗi **broker process**, **disk/memory alarms**, **quorum loss**, **network/DNS**, **TLS/auth** và **consumer/backlog**.
8. Lập decision tree quyết định **monitor / drain / retry / sửa hạ tầng / khởi động lại** thay vì biến mọi signal xấu thành liveness failure.
9. Thiết kế canary/fault-injection tests cho failure modes, đo thời gian khôi phục và business event integrity.
10. Viết runbook có các gates trước/sau restart, tránh gây message loss hoặc redelivery storm.

> **Phạm vi phiên bản:** Nội dung tập trung RabbitMQ **4.3+ với Khepri/Raft**, đối chiếu tài liệu RabbitMQ **4.4** và Kubernetes hiện hành. RabbitMQ 4.2 trở về trước có thể có metadata store Mnesia; đừng sao chép cơ chế partition recovery/`force_boot` từ bài cũ sang 4.3+. Tài liệu về Cluster Operator startup probe có điều kiện phiên bản Operator/broker riêng, được nêu rõ ở mục tương ứng.

## 2. Ba loại probe là ba quyết định vận hành khác nhau

### 2.1. Ý nghĩa phía Kubernetes

| Probe | Câu hỏi | Khi thất bại đủ ngưỡng | Có nên dùng làm business SLO? |
| --- | --- | --- | --- |
| **startupProbe** | Container có hoàn tất khởi động trong khoảng ngân sách được cấp không? | Kubelet **kill/restart** container; khi chưa thành công thì readiness/liveness chưa chạy | **Không** |
| **readinessProbe** | Pod có thể được đưa vào endpoints của Service để nhận kết nối mới không? | Pod bị đánh dấu **NotReady**, không còn nhận traffic mới qua matching Service; container **vẫn chạy** | **Không**; chỉ là traffic gate |
| **livenessProbe** | Process có mắc tình trạng hỏng mà **kill/restart** có thể khắc phục không? | Kubelet **kill/restart** container | **Không**; chỉ nên phản ánh failure thật sự không hồi phục |
| **Monitoring/alerting** | Cluster, queues, memory/disk, end-to-end messaging có đạt SLO không? | Gửi alert/ticket hoặc điều phối runbook; **không mặc nhiên kill broker** | **Có**, khi metrics có semantics phù hợp |

Một readiness failure **không** có nghĩa Kubernetes sẽ tự restart broker. Một liveness hoặc startup failure kéo dài **có thể** làm việc đó.

Startup probe chỉ chạy trong giai đoạn startup; nếu có, nó tạm **vô hiệu hóa readiness/liveness checks** cho đến khi startup probe pass. Điều này hữu ích cho ứng dụng khởi động chậm, nhưng với RabbitMQ, startup probe có thời gian quá ngắn sẽ chính nó tạo restart loop khi broker đang chờ metadata peers hoặc replica synchronization.

### 2.2. Mô hình quyết định

```mermaid
flowchart TD
    S["Một tín hiệu bất thường"] --> Q{"Bản thân broker process đã chết?"}
    Q -- Có --> OS["Kubelet/OS process supervisor có thể restart theo policy"]
    Q -- Không --> R{"Chỉ là broker không sẵn sàng nhận kết nối mới?"}
    R -- Có --> RD["Readiness=false / tạm rút traffic; process vẫn chạy"]
    R -- Không --> A{"Disk/memory alarm, backlog, quorum/network, DB?"}
    A -- Có --> FIX["Giữ state; giám sát, sửa hạ tầng/cluster/app"]
    A -- Không --> INV["Điều tra exception, deadlock/bug, evidence"]
    INV --> DEAD{"Có bằng chứng process wedged không thể tự hồi phục?"}
    DEAD -- Có --> RESTART["Thay đổi có kiểm soát, kiểm tra quorum & backup trước restart"]
    DEAD -- Không --> FIX
```

Đừng xây cả ba probes bằng cùng một script kiểu `rabbitmq-diagnostics check_running && check_alarms && check_virtual_hosts && synthetic_publish`. Script này có thể phản ánh nhiều sự cố nhưng **không có cùng ý nghĩa khắc phục**.

### 2.3. Ví dụ sự cố disk alarm

```text
T0: Đĩa node A giảm dưới ngưỡng RabbitMQ disk_free_limit.
T1: Broker đặt disk alarm, flow-control/block publishers.
T2: Probe chạy check_local_alarms -> exit nonzero.
T3: Nếu gắn vào liveness: kubelet restart A.
T4: A boot lại, disk vẫn đầy; alarm không tự biến mất.
T5: A cần đồng bộ queue/log, tốn thêm disk/network.
T6: Probe lại fail; tiếp tục restart.

Giải pháp:
  1. Alert về disk pressure.
  2. Bảo vệ quorum và giữ node sống nếu còn khả năng.
  3. Tăng disk/capacity, điều chỉnh retention/backlog/producer ingress.
  4. Xác nhận alarm tự clear theo broker semantics.
  5. Đối soát confirms/acks, không restart chỉ vì alarm.
```

Disk alarm khác process crash. Restart không làm tổng dung lượng đĩa tăng, và có thể làm consumer redeliver hoặc followers phải catch up.

## 3. RabbitMQ có nhiều tầng “khỏe”

### 3.1. Các điều kiện được kiểm tra

```mermaid
flowchart TB
    P["OS process / Erlang VM chạy"] --> Q["RabbitMQ application đã chạy"]
    Q --> L["AMQP listener TCP nhận kết nối"]
    L --> C["Cluster metadata Khepri có majority"]
    C --> D["Quorum queue/stream members có majority riêng"]
    D --> R["Exchange + bindings + permissions hoạt động"]
    R --> X["Publisher confirms, consumer delivery/ack"]
    X --> B["Business DB/outbox/idempotency/SLO"]
```

Sơ đồ là các **tầng quan sát**; thực tế một số tầng có thể hoạt động một phần ngay khi tầng khác lỗi. Chẳng hạn:

- Một node có listener 5672 mở nhưng một quorum queue trong vhost khác đang thiếu majority.
- Cluster Khepri có majority nhưng một quorum queue có members ở các nodes khác vẫn thiếu majority.
- Broker sẵn sàng cho TCP nhưng app user không đăng nhập được do sai password/vhost.
- Messages có thể được giao tới consumer nhưng chưa ack vì DB deadlock.
- Queue classic definition vẫn có trong metadata nhưng node giữ dữ liệu của queue đó đang offline.

**Không có probe một node nào bảo đảm “mọi giao dịch nghiệp vụ đều tốt”.**

### 3.2. So sánh các kiểm tra thường gặp

| Kiểm tra | Điều chứng minh | Không chứng minh | Nơi dùng |
| --- | --- | --- | --- |
| Process/PID | Container process đang tồn tại | RabbitMQ app/AMQP listener sẵn sàng | Kubelet restartPolicy/OS supervisor |
| `rabbitmq-diagnostics -q ping` | Erlang node phản hồi và CLI có thể xác thực bằng cookie | RabbitMQ app đã boot, cluster/queue có quorum | Điều tra, không phải readiness tốt nhất |
| `rabbitmq-diagnostics -q status` | Thông tin node/runtime RabbitMQ | Toàn bộ workload đã phục hồi | Điều tra/manual checks |
| `rabbitmq-diagnostics -q check_running` | RabbitMQ application đang chạy | Queue healthy, disk alarms không có | Điều tra, không gắn vào liveness định kỳ |
| `rabbitmq-diagnostics -q check_local_alarms` | Không có alarms trên node | Node không bao giờ cần backpressure | Alert/diagnostics; **không dùng liveness** |
| `rabbitmq-diagnostics -q check_alarms` | Không có resource alarms ở các nodes được kiểm tra | Business traffic thực sự xử lý | Monitoring, không phải node liveness |
| `rabbitmq-diagnostics -q check_port_listener 5672` | Có listener đăng ký trên cổng | TCP handshake/AMQP login thành công | Kiểm tra thủ công |
| `rabbitmq-diagnostics -q check_port_connectivity` | Kết nối TCP tới listeners được chấp nhận | Protocol/auth/routing | Điều tra TCP/network |
| Kubernetes `tcpSocket: 5672` | AMQP TCP port ở pod đang chấp nhận kết nối | TLS identity, user permissions, queue health | **Readiness baseline** |
| `rabbitmq-diagnostics -q check_virtual_hosts` | Không có failed vhost dependencies theo check | Từng queue còn data/quorum | Alert/diagnostics |
| `rabbitmq-diagnostics cluster_status` | View cluster members/running nodes | Toàn bộ queue members/leaders khỏe | Operational checks |
| `rabbitmq-queues quorum_status` | Member/leader trạng thái của **một** quorum queue | Các queue khác hay DB app khỏe | Queue-specific investigation |
| `rabbitmq-streams stream_status` | Stream leader/replicas của stream cụ thể | Queue AMQP khác khỏe | Stream-specific investigation |
| Synthetic publish/consume | Một messaging route thực sự hoạt động | Mọi queue/consumer/side effects đều khỏe | **External monitoring/canary**, không liveness |

**Lệnh `rabbitmq-diagnostics node_health_check` là health check intrusive đời cũ đã deprecated**; đừng dùng nó cho probes hoặc dashboard mới. RabbitMQ khuyến cáo các checks nhỏ với ý nghĩa rõ ràng. Tham chiếu: [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring).

### 3.3. Vấn đề chi phí của exec/CLI probes

Phần lớn lệnh `rabbitmq-diagnostics` kết nối qua **Erlang distribution** và có thể tham gia/rời hệ thống distribution mỗi lần chạy. Probe `exec` của Kubernetes còn tạo process. Nếu cứ 1–2 giây chạy một nhóm lệnh trên hàng chục pods, chính probes có thể tiêu tốn CPU, RAM, scheduler time và tạo nhiễu logs.

Tác động phổ biến:

- Node CPU cao → check mất thời gian → báo false negative.
- Kubelet chạy nhiều `exec` song song → tăng fork/process pressure.
- Kết nối CLI phải có Erlang cookie/nodename đúng; sai secret/hostname khiến check fail dù listener có thể còn phục vụ.
- Một readiness check quá toàn diện khiến **tất cả pods bị NotReady**, Service không còn endpoints và client reconnect storm.

Vì vậy dùng **TCP readiness chi phí thấp** và **Prometheus thu thập metrics riêng**, thường mỗi 15–30 giây theo hạ tầng giám sát. Giữ CLI cho runbook/diagnostics, không biến thành watchdog gây restart.

## 4. Cấu hình cơ bản khuyến nghị trên Kubernetes

### 4.1. RabbitMQ là một stateful workload

RabbitMQ có:

- Node identity gắn với hostname/`RABBITMQ_NODENAME`;
- Data directory/PersistentVolume chứa queue/stream data và metadata state;
- Erlang cookie, peer discovery và mạng internode;
- Queue leaders, replicas và cơ chế consensus;
- TCP AMQP connections có thể bị gián đoạn khi pod đổi địa chỉ.

Vì vậy dùng **StatefulSet/PersistentVolumes** hoặc **RabbitMQ Cluster Operator**, tránh triển khai RabbitMQ production như Deployment stateless chỉ dựa vào liveness restart. Không xóa PVC chỉ để “sửa” pod NotReady.

### 4.2. Mẫu `readinessProbe` nhẹ với `podManagementPolicy: Parallel`

**Đoạn cấu hình minh họa** trong một StatefulSet **tự quản lý** (không phải manifest StatefulSet hoàn chỉnh):

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: rabbitmq
spec:
  serviceName: rabbitmq-headless
  replicas: 3
  # Quan trọng: không chờ pod đầu Ready mới tạo pod tiếp.
  podManagementPolicy: Parallel

  # selector, volumeClaimTemplates, template labels, Pod Security
  # và RabbitMQ peer discovery cần được cấu hình riêng.
  template:
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: rabbitmq
          image: rabbitmq:4.4-management
          ports:
            - name: amqp
              containerPort: 5672
          readinessProbe:
            tcpSocket:
              port: amqp
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 3
            successThreshold: 1
          # Không khai báo livenessProbe chỉ để kiểm tra alarm/cluster.
          # Kubelet vẫn restart container nếu main process thoát
          # và Pod restartPolicy cho phép.
```

**Đây là fragment**, không dùng trực tiếp để triển khai vì thiếu các fields bắt buộc và cấu hình storage/security. Tag image `4.4-management` là ví dụ format theo release; **production phải pin exact supported patch hoặc digest**, không suy rằng mọi image tag là hợp lệ/đã test.

Nếu AMQP chỉ dùng TLS listener `5671`, readiness chọn **đúng cổng đang bật**, không probe 5672 đã tắt.

```yaml
# Trích đoạn thay thế trong container khi dùng TLS-only:
ports:
  - name: amqps
    containerPort: 5671
readinessProbe:
  tcpSocket:
    port: amqps
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
```

TCP readiness **không verify TLS certificate, AMQP SASL user/password hay topology**. Nó chỉ cho biết node có khả năng nhận TCP connections trên port; đây là điểm mạnh của probe để không phản ứng quá mức với vấn đề nghiệp vụ, không phải sự bảo đảm đầy đủ.

### 4.3. Vì sao thường không cần livenessProbe?

RabbitMQ Kubernetes Operator theo tài liệu monitoring dùng **TCP readiness** và **không khai báo livenessProbe**, xem đó là thực hành tốt cho RabbitMQ. Khi process thực sự crash/exit, Kubernetes sẽ khởi động lại theo `restartPolicy` mà **không cần** liveness probe.

Nếu bạn thêm liveness check kiểu `check_alarms`, `check_virtual_hosts` hoặc synthetic publish:

- Disk/memory alarm kéo dài không tự hết sau restart.
- Network partition/thiếu quorum cần **khôi phục peer/network**, không phải kill node.
- Tạm ngừng traffic trong bảo trì có thể gây hàng loạt false-negative.
- Khi một node bị restart, consumers có thể nhận lại unacked deliveries.
- Một node còn online nhưng không thể kết nối monitoring backend sẽ bị kill vì lỗi ngoài broker.

**Chỉ cân nhắc liveness probe khi có cơ chế xác định một tình trạng wedged không thể tự hồi phục và restart là remediation đã được kiểm chứng**, kèm threshold/budget/chính sách bảo đảm quorum. Mặc định **không có liveness** thường an toàn hơn đối với RabbitMQ.

### 4.4. `startupProbe`: tùy chọn nhưng không được tạo restart loop

Kubernetes `startupProbe` có thể cho container thời gian khởi động dài mà chưa chạy các probes khác. Tuy nhiên **startupProbe thất bại đủ số lần sẽ kill container**, khác readiness.

Nếu cần một startup gate trong **self-managed StatefulSet**:

```yaml
# Ví dụ điều chỉnh theo thời gian bootstrap đo được của riêng cluster.
startupProbe:
  tcpSocket:
    port: amqp
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 120  # xấp xỉ 20 phút budget nếu probe đều 10 giây

readinessProbe:
  tcpSocket:
    port: amqp
  periodSeconds: 10
  timeoutSeconds: 3
  failureThreshold: 3
```

Dùng cùng `podManagementPolicy: Parallel`, không đợi startup/readiness của pod đầu để tạo peers. Con số **120 × 10 giây là ví dụ**, không phải thông số chuẩn; phải đo cold start, catch-up log, Khepri majority và failure scenarios.

Nếu Kubernetes/Operator đã cấu hình startup probe, **không ghi đè vô tội vạ**. Một startup check phụ thuộc vào target cluster size/metadata majority có thể chưa pass trước khi đủ peers; với `Parallel` và budget hợp lý, các peers vẫn có thể boot. Nếu không, tăng threshold vô hạn không giải quyết lỗi DNS/PVC/cookie thật.

### 4.5. Readiness không phải “bắn lệnh restart”

Một pod `NotReady`:

- Sẽ được rút khỏi các EndpointSlices của Kubernetes Services phù hợp; giảm **kết nối mới** qua Service.
- Những **TCP connections đã tồn tại** có thể không bị cắt ngay; behavior phụ thuộc Kubernetes dataplane, proxy/LB/client.
- Không tự đóng các RabbitMQ connections/channels hoặc di chuyển quorum queue leaders.
- Không đảm bảo tất cả clients đã có endpoint khác; app cần reconnect/address list/load balancer.
- Không sửa `x-queue-type`, network partitions hay queue data corruption.

Do đó, dùng readiness để hạn chế traffic mới và dùng **ops runbook** để sửa sự cố gốc. Nếu cần maintenance, phối hợp `rabbitmq-upgrade drain` và graceful shutdown, không coi NotReady là đã drain queue messages.

## 5. Cluster Operator: để Operator quản lý probes

### 5.1. Khuyến nghị triển khai

RabbitMQ khuyên **RabbitMQ Cluster Kubernetes Operator** thay cho một DIY StatefulSet. Operator quản lý cấu hình stateful, replica scheduling, preStop, secrets, service routing và rolling operations theo release đã được hỗ trợ.

Khi sử dụng Operator:

1. Xác định phiên bản **Cluster Operator** và **RabbitMQ broker**.
2. Kiểm tra StatefulSet/Pod thực tế do Operator tạo: `readinessProbe`, `startupProbe`, `terminationGracePeriodSeconds`, `podManagementPolicy` và `preStop`.
3. Ưu tiên cấu hình qua **RabbitmqCluster custom resource / documented overrides**.
4. Không tự `kubectl edit statefulset` rồi tạo drift: Operator có thể reconcile và ghi đè.
5. Không giả định bản Operator mới giữ nguyên probe strategy của bản cũ.
6. Quan sát `RabbitmqCluster.status.conditions` cùng Pod/EndpointSlice/queue health.

### 5.2. Điểm mới cần kiểm tra về startup probe

Theo tài liệu RabbitMQ Cluster Operator hiện hành:

- **Operator v2.22.0+** hỗ trợ cơ chế startup probe mới.
- Mặc định Operator dùng HTTP health check `/api/health/checks/reached-target-cluster-size` khi broker hỗ trợ.
- Endpoint này khả dụng trên **RabbitMQ 4.2.4+** và các Tanzu backports tương ứng.
- Với broker **cũ hơn 4.2.4**, có annotation `rabbitmq.com/legacy-startup-probe: "true"` để chọn behavior legacy.

**Đây là chi tiết theo phiên bản Operator**, khác với ví dụ tự quản lý chỉ dùng TCP readiness. Không sao chép HTTP check startup tùy tiện vào manifest DIY khi chưa hiểu authentication, liveness/restart budgets và peer discovery của Operator.

Ví dụ **RabbitmqCluster custom resource**:

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rabbitmq
spec:
  replicas: 3
  persistence:
    storage: 50Gi
  # Đây chỉ là cấu trúc minh họa, cần review các default
  # resources, security, anti-affinity, storageClass và TLS.
```

Khi dùng image broker quá cũ nhưng Operator mới, annotation legacy có thể cần thiết:

```yaml
# CHỈ khi RabbitMQ version chưa có startup endpoint mà Operator hỗ trợ:
apiVersion: rabbitmq.com/v1beta1
kind: RabbitmqCluster
metadata:
  name: orders-rabbitmq
  annotations:
    rabbitmq.com/legacy-startup-probe: "true"
spec:
  replicas: 3
```

**Không áp dụng annotation legacy cho RabbitMQ 4.3+/4.4 chỉ vì gặp startup timeout**. Hãy tìm root cause (majority, network, DNS, disk/PVC) và điều chỉnh theo tài liệu Operator đúng version.

### 5.3. PodDisruptionBudget và graceful termination

`PodDisruptionBudget` (PDB) giúp giới hạn **voluntary evictions** trong lúc bảo trì node/Kubernetes upgrade, nhưng:

- Không ngăn máy chủ vật lý crash, mất AZ hoặc mất mạng.
- Không đảm bảo queue quorum nếu queue replica placement không phù hợp.
- Không ngăn liveness probe tự kill container khi cấu hình sai.
- Không thay thế `check_if_node_is_quorum_critical` trước RabbitMQ node maintenance.

Tại bước dừng pod, Operator có thể dùng `preStop` phối hợp `rabbitmq-upgrade await_online_quorum_plus_one` và `drain`. Người vận hành DIY phải xây quy trình tương ứng có kiểm tra majority, publisher/consumer impact và termination budget đủ cho tiến trình thoát.

**Không dùng PDB làm lý do để bỏ kiểm tra quorum hoặc backup.**

## 6. Bẫy restart toàn cluster: `OrderedReady`, Khepri và majority

### 6.1. Tại sao node đầu tiên chưa thể Ready?

RabbitMQ **4.3+** dùng **Khepri/Raft** để lưu metadata. Một cluster đã có ba nodes A/B/C cần **đa số 2/3** để có Khepri leader và hoàn tất startup metadata khi cả cluster ngừng.

```mermaid
flowchart TD
    STOP["A/B/C đều stopped"] --> A["StatefulSet OrderedReady tạo pod A"]
    A --> WAIT["A đợi Khepri metadata majority 2/3"]
    WAIT --> R["Readiness cần TCP AMQP listener hoặc check_running"]
    R --> FAIL["A chưa Ready"]
    FAIL --> BLOCK["Kubernetes không tạo B trước khi A Ready"]
    BLOCK --> WAIT
```

**Đây là deployment deadlock**, không tự chứng minh data corruption. Khi StatefulSet yêu cầu pod đầu tiên Ready mới tạo pod tiếp theo, nhưng RabbitMQ cần peer thứ hai khởi động để có majority, cả hai điều kiện chờ nhau.

### 6.2. Cách tránh deadlock

1. Dùng `podManagementPolicy: Parallel` cho RabbitMQ StatefulSet.
2. Giữ **stable node names**, PersistentVolumes đúng với pod ordinal và Erlang cookie đồng nhất.
3. Dùng peer discovery/DNS phù hợp; kiểm tra Kubernetes headless service và CoreDNS.
4. Bắt đầu đủ nodes song song để Khepri có thể đạt majority, thay vì đợi node A hoàn tất boot trước khi khởi động B.
5. Để readiness phản ánh **TCP listener**, không dùng một phép kiểm tra business cuối chuỗi.
6. Khi vừa phục hồi từ outage, đợi quorum queues/streams catch up và khách hàng reconnect trước khi tuyên bố workload đã khôi phục.
7. Không sửa bằng cách `rabbitmqctl reset`, `force_reset`, xóa PVC hoặc thay node name.

**Không khắc phục deadlock chỉ bằng tăng `initialDelaySeconds` của readiness.** Nếu B không được tạo đến khi A Ready thì chờ lâu hơn vẫn không giải quyết quan hệ phụ thuộc vòng.

### 6.3. Majority metadata khác queue majority

Giả sử cluster năm nodes A/B/C/D/E, queue `orders.critical` chỉ có quorum members A/D/E.

```text
Khepri cluster: A B C D E => majority 3/5.
Orders quorum:  A D E     => majority 2/3.

Hiện tại A/B/C chạy, D/E chưa boot:
  Khepri: 3/5 -> có thể phục vụ metadata operations.
  orders.critical: 1/3 -> queue thiếu majority.

Pod A/B/C có thể Ready ở tầng TCP, nhưng queue orders.critical chưa sẵn sàng.
```

Kết luận: **pod-level readiness không thay queue-level quorum health**. Không ép pod A/B/C vào restart loop chỉ vì một queue trên D/E chưa phục hồi; cần khởi động đúng queue members và dùng monitoring/alert theo queue.

### 6.4. Classic queue mất node sở hữu data

Trong RabbitMQ 4.x, classic queue không được replicate như quorum queue. Nếu node C đang giữ classic queue và mất disk vĩnh viễn, các nodes A/B vẫn biết queue definition qua metadata, nhưng **không có bản dữ liệu classic queue để tự phục hồi**.

Restart A/B không cứu được classic data tại C. Cần:

- Phục hồi node C với data directory cũ nếu vẫn an toàn/khả thi.
- Hoặc dùng backup/DR/outbox và kế hoạch tái dựng theo nghiệp vụ.
- Chuyển workload quan trọng cần HA sang queue type phù hợp trong một **migration riêng**.
- Đối soát publisher confirms, message IDs và consumer DB commits.

## 7. Lỗi resource: tuyệt đối không chữa bằng restart theo alarm

### 7.1. Disk alarm

RabbitMQ đặt disk free space watermark để tránh hết dung lượng. Khi disk alarm xuất hiện, publishers có thể bị **blocked/backpressured**; consumer vẫn có thể làm việc tùy trạng thái và chính sách.

**Nguồn gốc:** message backlog quá lớn, quorum/stream replica logs, retention, DLQ tăng, disk chậm, PVC nhỏ hoặc filesystem không còn free space.

```bash
# Chỉ đọc; đánh giá theo từng node:
rabbitmq-diagnostics alarms
rabbitmq-diagnostics check_local_alarms

# Tổng quan runtime:
rabbitmq-diagnostics status

# Queue backlog theo vhost:
rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers
```

**Hành động đúng:**

1. Xác nhận disk alert qua Prometheus/OS `df -h` và RabbitMQ alarm, tránh nhận nhầm PVC mount.
2. Bảo vệ data: không `purge`/delete queue quan trọng chỉ để xóa alarm.
3. Tăng dung lượng PVC/disk nếu hạ tầng hỗ trợ hoặc thực hiện quy trình mở rộng storage có backup.
4. Giảm ingress qua backpressure/rate-limit; cho consumers khỏe xử lý backlog.
5. Xem retention policy và DLQ ownership; chỉ xóa data theo chính sách được phê duyệt.
6. Xác minh disk alarm clear, publisher confirms trở lại, queue age giảm.
7. Chỉ restart nếu có nguyên nhân độc lập **mà restart thực sự giải quyết**, sau khi quorum và data safety được kiểm tra.

Một node disk alarm có thể still be liveness-healthy; liveness không nên phụ thuộc free disk watermark.

### 7.2. Memory alarm

Memory watermark chạm ngưỡng có thể kích hoạt flow control trên broker; nguyên nhân thường là lượng connections/channels lớn, queues/processes, huge messages, prefetch/unacked, management cache, GC/heap pressure.

```bash
# Dùng để điều tra, không chạy mỗi giây trong liveness:
rabbitmq-diagnostics memory_breakdown --unit MB
rabbitmq-diagnostics alarms
rabbitmq-diagnostics status
```

**Hành động đúng:** quan sát node/pod memory limit, VM memory, Erlang VM allocations, producer rate, consumer prefetch, high-cardinality metrics hoặc queue backlog; điều chỉnh capacity, backpressure, concurrency, limits theo benchmark.

**Không** giảm memory watermark hoặc đẩy `livenessProbe.failureThreshold=1` để “fix” alarm. Restart có thể giảm memory tạm thời nhưng còn nguyên traffic pattern, vấn đề sẽ tái diễn, cộng thêm queue re-election/recovery.

### 7.3. CPU cao, garbage collection hoặc I/O chậm

Một node CPU p95 cao có thể làm `rabbitmq-diagnostics` hoặc HTTP health endpoint timeout. Điều đó **không đủ** chứng minh broker deadlock.

- Giảm sampling/CLI probe frequency.
- Kiểm tra OS CPU throttling, Erlang scheduler run queue, disk latency và queue leaders.
- Xem kết nối/channels churn, TLS handshakes, topology redeclare loops.
- Xem publisher rate vs consumer ack rate và retry storm.
- Nếu broker còn progress (messages acked/confirmed tăng) thì **không coi là process chết** chỉ vì một probe timeout.

Nếu có bằng chứng Erlang VM thực sự **wedged không còn tiến triển**, cần thu diagnostics/logs/heap/scheduler evidence theo runbook trước khi cân nhắc restart một node, tránh làm mất quorum.

## 8. Mạng và identity: pod NotReady chưa chắc RabbitMQ lỗi

### 8.1. Bốn nhóm lỗi dễ nhầm

| Triệu chứng | Lớp lỗi thực tế | Cần làm trước |
| --- | --- | --- |
| `nxdomain` khi Erlang node tìm peer | DNS/CoreDNS/headless service/caching | Kiểm tra DNS và peer discovery |
| `no_epmd_port`, internode connection refused | Erlang distribution/network/firewall | Kiểm tra EPMD port 4369, distribution port và network policy |
| `Invalid challenge reply` hoặc cookie mismatch | Erlang cookie/nodename/permissions | So secret/cookie, không đổi node name tùy ý |
| Broker boot như node mới rỗng | PVC mount, hostname hoặc data dir bị đổi | Bảo tồn storage gốc, kiểm tra identity trước mọi reset |
| TLS handshake/`ACCESS_REFUSED` ở Java client | CA/SAN/user/vhost/permissions | Sửa cấu hình bảo mật, không restart broker mù quáng |
| Một quorum queue không có leader | Queue replica majority thiếu | Đọc `quorum_status` và phục hồi đúng members |
| Consumer không đăng ký sau deploy | Spring `@RabbitListener`, auth, queue declaration | Kiểm tra client logs, DLQ, queue và connection |
| Publisher blocked do alarm ở một node | Disk/memory flow control | Sửa capacity/ingress, không dùng restart loop |

### 8.2. Vấn đề hostname và PVC

RabbitMQ node identity dựa vào node name gắn với host identity. Kubernetes StatefulSet tạo ổn định như `rabbitmq-server-0.rabbitmq-nodes.default.svc.cluster.local` theo cấu hình. Nếu đổi hostname hoặc map sai PVC:

- Erlang node có thể không nhìn thấy peers cũ.
- RabbitMQ có thể khởi động với một data directory mới trống.
- Existing queue/stream data của node cũ bị bỏ quên.
- Khepri cluster identity có thể xung đột với member cũ.
- Liveness restart không thể sửa dữ liệu sai đường dẫn.

Runbook:

1. Đọc Pod YAML/StatefulSet **đã được Operator tạo**, kiểm tra node names và volumeMounts.
2. Kiểm tra PVC/PV binding, disk mount contents và quyền file; **không xóa dữ liệu**.
3. Đối chiếu `RABBITMQ_NODENAME`, `RABBITMQ_MNESIA_DIR`/data directory và hostname với before-change.
4. Kiểm tra Erlang cookie, peer DNS, network.
5. Nếu node đã boot với identity sai, dừng thay đổi và thực hiện incident data recovery; không tiếp tục reset những peers còn dữ liệu.

### 8.3. Lỗi cấu hình TLS và authentication

Broker có thể vẫn Ready ở TCP port nhưng producer/consumer không làm việc vì:

- Client chưa trust CA hoặc certificate SAN khác hostname.
- URI `amqp://` được dùng với cổng TLS `5671`, hoặc ngược lại.
- Credentials bị rotate nhưng ứng dụng chưa cập nhật.
- User không có quyền `read` queue/`write` exchange hoặc vhost access.
- Spring Boot container đang reconnect sai service endpoint.

Việc restart RabbitMQ **không sửa credential sai ở phía Java/Spring**. Mỗi client phải tự reconnect/recover, publisher xử lý confirms chưa xác định, consumer ack/redelivery/idempotency.

```text
Kubernetes broker readiness: PASS (port 5671 mở).
TLS client handshake: FAIL (hostname mismatch).
AMQP login: chưa diễn ra.
Business readiness: FAIL.

Tác vụ đúng: sửa SAN/DNS/truststore của client hoặc certificate,
không kill RabbitMQ vì một app chứng thực sai.
```

## 9. Mất quorum: restart liên tục có thể làm sai bài toán

### 9.1. Metadata Khepri Raft

RabbitMQ 4.3+ chỉ có Khepri là metadata store. Raft cần cluster majority để cập nhật metadata và hoàn tất startup trong nhiều tình huống restart toàn cụm.

- 3 nodes → majority 2;
- 5 nodes → majority 3;
- 2 nodes → majority 2, không chịu được một node failure.

Nếu chỉ A còn sống trong cluster A/B/C, **A không thể tự làm majority bằng restart**. Phải phục hồi B hoặc C cùng node identity/data hiện hữu, hoặc dùng quy trình Khepri disaster recovery khi mất members vĩnh viễn.

### 9.2. Quorum queues và streams có consensus groups riêng

```text
Cluster nodes: A B C D E
Khepri: còn A B C, majority 3/5 => có thể healthy metadata.

Quorum queue payments:
  Members: C D E
  Online:  C (1/3)
  Queue majority 2/3: MẤT.

=> Restart A hoặc B không giúp queue payments.
=> Cần phục hồi D hoặc E, hoặc làm queue-level recovery theo docs.
```

Kiểm tra:

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p /shop payments
rabbitmq-streams stream_status -p /shop audit.events

# Trước khi dừng một node vì maintenance:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Không dùng `reset`, `force_reset`, `forget_cluster_node` hoặc `force_boot` của hướng dẫn Mnesia cũ để chữa thiếu quorum Khepri, nếu chưa có runbook Khepri recovery chính thức cho exact release.

### 9.3. Readiness theo từng queue không hợp làm Pod readiness

Vì sao không chạy `quorum_status` cho 500 queues bên trong `readinessProbe`?

1. Rất tốn CPU/metadata/CLI cost.
2. Một queue bị lỗi sẽ khiến **mọi Pod** bị NotReady nếu probe kiểm tra toàn cụm.
3. Toàn bộ client endpoints biến mất, kể cả queues vẫn khỏe.
4. Tất cả pods cùng NotReady không làm queue có thêm members.
5. Với broker multi-tenant, một tenant DLQ/backlog có thể chặn tenant khác.
6. Thay đổi queue membership/topology có thể khiến probe flapping.

**Đo per-queue majority/leader bằng monitoring và alert**, phối hợp DR/runbook, không nhúng vào node TCP readiness.

## 10. Lỗi ở ứng dụng: broker restart không chữa consumer

### 10.1. Spring AMQP đang chậm

Giả sử:

```text
RabbitMQ Ready = 0
RabbitMQ Unacked = 1.000
Consumers registered = 50
Spring listener p95 duration = 12 giây
Business DB pool = cạn connections
```

Queue không phải không có messages; chúng đã được giao cho consumers nhưng chưa ack. Restart RabbitMQ có thể khiến toàn bộ deliveries Unacked bị redeliver, tăng load DB và duplicate attempts.

**Cách đúng:** sửa DB pool/transactions, giảm prefetch hoặc listener concurrency khi upstream không chịu được, đo business completion rate và backpressure. Không restart broker để “đẩy Unacked về Ready”.

### 10.2. Publisher chưa nhận confirms

Khi connection mất trước broker publisher confirm, kết quả publish có thể **UNKNOWN**: broker đã lưu message nhưng confirm bị mất, hoặc message chưa được broker commit.

- Giữ event ID/outbox state và retry có kiểm soát.
- Consumer phải idempotent, chấp nhận redelivery/duplicate publishes.
- Không dùng readiness/liveness như cơ chế thay thế publisher confirms/returns.
- Nếu publish confirm ack nhưng message không vào queue, kiểm tra `mandatory`/returns, exchange/binding; đừng suy broker phải restart.
- Cảnh báo publisher returned `NO_ROUTE` cần sửa routing/topology.

### 10.3. Retry/DLQ và backpressure là triệu chứng nghiệp vụ

Một message không hợp lệ bị `basicNack(requeue=true)` liên tục có thể tạo vòng retry nóng. CPU broker và consumer đều tăng; readiness/liveness bị timeout như hậu quả thứ cấp.

Hướng xử lý:

- Phân loại transient vs permanent failure.
- Cấu hình retry giới hạn, backoff/delay và DLX/DLQ.
- Dùng poison-message handling, quorum delivery-limit hoặc dead-lettering theo queue type/version.
- Theo dõi redelivery rate và business event IDs, không chỉ total deliveries/s.
- Giảm input rate/scale consumers có đo lường, không dùng cluster restart làm cách clear vòng lặp.

**Độ tin cậy message và health probes là hai mảng khác nhau:** message safety cần confirms, ack, durability/quorum, outbox và idempotency; probes chỉ hỗ trợ traffic routing và tiến trình container.

## 11. Tầng quan sát: tách metrics, probes và synthetic monitoring

### 11.1. Ba câu hỏi để tránh alert giả

| Câu hỏi | Phương tiện đúng | Không nên dùng |
| --- | --- | --- |
| Broker node còn nhận TCP AMQP không? | TCP readiness | Full queue listing + DB query ở mỗi probe |
| Broker/cluster có đang thiếu tài nguyên/quorum? | Prometheus, diagnostics, logs, alerts | Liveness fail → auto-restart |
| Đơn hàng có xử lý end-to-end đúng SLA không? | Synthetic publish/consume + business metrics | Pod Ready là bằng chứng duy nhất |

Metrics Prometheus thường xuất từ RabbitMQ `rabbitmq_prometheus` plugin, cổng `15692`; broker-side metrics và Spring Actuator/Micrometer listener metrics là hai nguồn khác nhau.

### 11.2. Những metrics cần giám sát

| Nhóm | Ví dụ đo | Khi cảnh báo |
| --- | --- | --- |
| Node/pod stability | Restarts, OOMKilled, `lastState`, `CrashLoopBackOff` | Tăng đột ngột không theo change |
| RabbitMQ app readiness | AMQP TCP listener reachable, EndpointSlice membership | Pod NotReady kéo dài, endpoints giảm |
| Cluster metadata | Expected vs running nodes, Khepri majority | Metadata operations timeout |
| Quorum/stream health | Leader, online members, member sync, stream coordinator | Mất majority/leader |
| Resource alarms | Disk/memory alarm, disk free, memory used | Publishers blocked hoặc sắp quá giới hạn |
| Client connections | Connection churn, AMQP auth failures, heartbeat disconnects | Reconnect storm |
| Queue health | Ready, Unacked, consumers, publishes/acks, redeliveries | Backlog, stuck consumer, DLQ growth |
| Publisher results | Confirms/nacks/returns/UNKNOWN, confirm p95 | Broker slow hoặc routing sai |
| Application | Spring listener p95, business commits, outbox age, idempotency skips | SLO end-to-end giảm |
| Storage/network | IOPS, latency, filesystem pressure, inter-node RTT | Fsync/replication chậm |
| Probe stability | Readiness transitions, startup failures, probe execution time | Probe flapping, false-negative |

### 11.3. Những lệnh CLI dành cho điều tra, không cho liveness

```bash
# Một số checks chuyên sâu. KHÔNG nhúng tất cả vào probe chạy 5 giây.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q listeners
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q check_local_alarms
rabbitmq-diagnostics -q check_port_listener 5672
rabbitmq-diagnostics -q check_virtual_hosts
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical

rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers

rabbitmq-queues quorum_status -p /shop orders.critical
rabbitmq-streams stream_status -p /shop audit.events
```

Nếu TLS-only, dùng listener `5671` tương ứng. CLI nhiều lệnh cần Erlang cookie và quyền OS/CLI đúng; lỗi xác thực CLI **không tự đồng nghĩa broker AMQP listener không sẵn sàng**.

### 11.4. Phân tích `kubectl` khi pod NotReady/restarting

```bash
# Lệnh read-only, thay namespace/tên pod phù hợp:
kubectl -n messaging get pods -o wide
kubectl -n messaging describe pod rabbitmq-server-0
kubectl -n messaging logs rabbitmq-server-0 -c rabbitmq --tail=200

# Lấy log container trước khi bị restart (nếu có):
kubectl -n messaging logs rabbitmq-server-0 \
  -c rabbitmq --previous --tail=200

# Kiểm tra StatefulSet và pods được tạo:
kubectl -n messaging get statefulset
kubectl -n messaging get endpointslices

# Kiểm tra tài nguyên cluster do Operator quản lý:
kubectl -n messaging get rabbitmqclusters
kubectl -n messaging describe rabbitmqcluster orders-rabbitmq
```

Tên Pod/CR trong ví dụ **chỉ minh họa**; Operator có naming conventions riêng. Bắt đầu từ Pod Events, `Last State`, `Reason`, `Restart Count` để phân biệt:

- Probe failed;
- OOMKilled;
- Main process exit/crash;
- ImagePullBackOff;
- DNS failure;
- PVC Pending/mount error;
- Node pressure/eviction;
- Deployment đã đổi image/secret và rollback.

### 11.5. Phân biệt `OOMKilled` với `memory_alarm`

- **RabbitMQ memory alarm:** broker chủ động backpressure publishers theo watermark; process có thể còn chạy và data an toàn.
- **Kubernetes OOMKilled:** kernel/container runtime đã kill process khi vượt memory limit; đây là **process death**, kubelet restart theo restart policy.

Hai tình huống có thể liên quan nhưng **không đồng nghĩa**. Nếu `OOMKilled`, điều tra container memory limit/actual usage, Erlang memory configuration, system reserves, backlog/connection churn trước khi khởi động lại vô hạn. Nếu chỉ có memory alarm, sửa capacity/traffic chứ không tự kill node.

## 12. Runbook quyết định có restart broker hay không

### 12.1. Quy tắc “restart là phương án có điều kiện”

Chỉ cân nhắc restart khi có **bằng chứng** rằng tiến trình RabbitMQ bị lỗi không thể hồi phục bằng giải pháp ít phá vỡ hơn, hoặc cần restart theo **planned maintenance/upgrade** đã đánh giá quorum. Không định nghĩa “mất SLO” là “process đáng bị kill”.

**Điểm dừng bắt buộc:** Nếu cluster thiếu majority, data directory/PVC chưa được xác minh, hoặc node dự định stop là quorum-critical, **không restart tiếp** chỉ để làm bảng Pod trạng thái xanh.

### 12.2. Decision matrix

| Hiện tượng | Restart broker? | Lý do và hành động đúng |
| --- | --- | --- |
| Main RabbitMQ process crash/exit | Kubelet/service manager sẽ restart theo policy; cần triage nếu lặp | Thu log/exit code, memory/disk và bản vá lỗi |
| Erlang VM thực sự treo, không tiến triển sau diagnostics độc lập | **Có thể**, theo incident runbook | Giữ evidence, kiểm tra quorum/node data, restart một node có kiểm soát |
| Disk alarm, node còn chạy | **Không mặc định** | Tăng disk, giảm backlog/ingress, kiểm tra retention |
| Memory alarm, process còn chạy | **Không mặc định** | Giảm memory pressure, prefetch/traffic, mở rộng RAM |
| OOMKilled | Process đã bị kill; điều tra nguyên nhân | Sửa limits/RAM/usage; không để CrashLoop |
| Queue thiếu majority | **Không mặc định** | Khôi phục **đúng replica members**, không restart peers khỏe |
| Khepri đang đợi majority sau full stop | **Không** | Bật đủ nodes và sửa `OrderedReady`/peer connectivity |
| TLS SAN/CA mismatch | **Không** | Sửa certificate, DNS/truststore/client configuration |
| Consumer DB timeout | **Không** | Tối ưu app/DB pool, retry/backoff/prefetch |
| Poison message requeue loop | **Không** | Retry giới hạn, DLX/DLQ, idempotency |
| Classic queue leader offline do node crash | **Có thể cần khôi phục node gốc** | Giữ data dir, phục hồi storage; không restart toàn cluster |
| Một instance cần upgrade config/image | **Có**, planned rolling restart | Gate quorum, drain, one-at-a-time, postflight |
| Node có RabbitMQ app stopped do maintenance | Theo runbook/bên vận hành | `start_app`/start service đúng nguyên nhân, không reset node |
| Probe HTTP management 15672 fail nhưng AMQP 5672 vẫn chạy | **Không mặc định** | Management plugin/network issue; đo AMQP path riêng |
| Probe exec chậm do high CPU | **Không mặc định** | Giảm probe overhead, tăng threshold hợp lý, đo node performance |

### 12.3. Incident response theo từng bước

**Bước 1 — Khoanh vùng.**

```text
1. Pod/container nào đang restart?
2. Hành vi là readiness NotReady hay CrashLoopBackOff?
3. Main process có chết không? Có OOMKilled/probe failed không?
4. Cả cluster hay chỉ một node bị ảnh hưởng?
5. Publisher/consumer/business SLO đang bị ảnh hưởng thế nào?
```

**Bước 2 — Bảo tồn trạng thái.**

- Thu Pod events, `kubectl logs --previous`, RabbitMQ logs và snapshot metrics.
- Ghi đúng Kubernetes node, Pod ordinal, RabbitMQ nodename, PVC/PV và RabbitMQ/Erlang release.
- Không xóa PVC, data directory, queue, vhost hoặc runtime parameters khi chưa biết impact.
- Không tự `force_reset`/`forget_cluster_node` để chữa liveness.

**Bước 3 — Phân loại nguyên nhân.**

```mermaid
flowchart TD
    START["Broker/queue chậm hoặc NotReady"] --> S{"Process đã exit?"}
    S -- Có --> CRASH["Kiểm tra OOMKilled/crash/exit code"]
    S -- Không --> TCP{"AMQP TCP listener hoạt động?"}
    TCP -- Không --> STARTUP["Kiểm tra bootstrap, Khepri majority, DNS/PVC/TLS listener"]
    TCP -- Có --> ALARM{"Disk/memory alarms?"}
    ALARM -- Có --> RESOURCE["Giải quyết capacity/backpressure"]
    ALARM -- Không --> Q{"Một queue/stream thiếu leader/majority?"}
    Q -- Có --> REPL["Phục hồi members/network; không kill peers khỏe"]
    Q -- Không --> APP["Điều tra client auth/routing, consumer DB, retry/DLQ"]
    CRASH --> SAFE["Đánh giá quorum/data trước mọi restart bổ sung"]
    STARTUP --> SAFE
    RESOURCE --> OBS["Monitoring và postflight business checks"]
    REPL --> OBS
    APP --> OBS
    SAFE --> OBS
```

**Bước 4 — Chọn remediation ít tác động nhất.**

- Network → sửa DNS, firewall, TLS, Erlang distribution.
- Disk → tăng/khôi phục capacity, giảm ingress, quản lý retention/backlog.
- Memory → rà soát connections, prefetch, heap/limits, retry.
- Quorum → phục hồi missing members/leader theo đúng queue group.
- App → sửa Spring listener, DB, credentials, topology, retry/DLQ.
- Crash/bug → fix version, config, resource limit; restart có kiểm soát nếu cần.

**Bước 5 — Đo lại.**

Không tuyên bố resolved chỉ vì Pod trở thành Ready. Xác minh node membership, Khepri majority, quorum/stream leaders, publisher confirm/returns, consumer ack, outbox và business event IDs.

### 12.4. Nếu thực sự phải restart một node

1. Xác nhận chỉ một node trong phạm vi thay đổi, peers còn healthy.
2. Kiểm tra `rabbitmq-diagnostics check_if_node_is_quorum_critical` trên **đúng node dự định dừng**.
3. Kiểm kê classic queue leaders, quorum/stream members và replica catch-up status.
4. Xác nhận disk/CPU/network headroom trên survivors cho N-1 load.
5. Phối hợp với clients: publisher outbox, confirms, retries; consumer ack/idempotency.
6. Dùng `rabbitmq-upgrade await_online_quorum_plus_one`/`drain` theo version/chính sách bảo trì được hỗ trợ.
7. Dừng node qua Operator/service manager; giữ node identity và **cùng persistent data directory**.
8. Khởi động node cũ, đợi app/listener, metadata membership và queue/stream members phục hồi.
9. Đợi followers catch up, xác minh không có alarm kéo dài, end-to-end messaging hoạt động.
10. **Chỉ sau postflight pass** mới cân nhắc dừng node khác.

```bash
# Read-only preflight trên node được định dừng:
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical

# MAINTENANCE commands: chỉ trong change window được phê duyệt.
rabbitmq-upgrade await_online_quorum_plus_one
rabbitmq-upgrade drain

# Broker được dừng/start bởi Operator hoặc service manager phù hợp.
# Không dùng rabbitmqctl reset/force_reset trong normal restart.
```

Các CLI commands mang ý nghĩa theo phiên bản RabbitMQ; Operator có thể tự tích hợp checks/preStop. Không gọi `drain` trong liveness probe hay mỗi lần một queue thiếu consumer. Nếu node đã drain nhưng kế hoạch dừng bị hủy, dùng `rabbitmq-upgrade revive` khi được hỗ trợ.

### 12.5. Graceful termination và `terminationGracePeriodSeconds`

Kubernetes khi xóa Pod thường đánh dấu endpoint terminating, thực hiện preStop hook (nếu có), gửi SIGTERM và chờ grace period trước SIGKILL. Cần thời gian phù hợp cho broker drain/process exit và không nên đặt rất ngắn chỉ để rollout nhanh.

Khi grace period quá ngắn:

- Client connections có thể bị ngắt đột ngột;
- In-flight publish outcomes trở thành UNKNOWN;
- Consumer deliveries chưa ack có thể redeliver;
- Quorum queue leader election có thể tạo latency spike;
- Follower chưa kịp đồng bộ sau maintenance trước khi tiếp tục node kế.

Grace period **không bảo đảm** mọi consumer business transaction hoàn tất: ứng dụng phải có outbox và idempotency riêng. Quá dài cũng ảnh hưởng rollout/RTO; cần đo thử trong test cluster.

## 13. Sự khác biệt giữa Pod readiness và Spring application readiness

### 13.1. Một ứng dụng phụ thuộc RabbitMQ có thể “NotReady” mà broker khỏe

Ví dụ Spring Boot app:

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5671,rabbit-b.internal:5671,rabbit-c.internal:5671
    virtual-host: /shop
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        prefetch: 16
```

Nếu app không kết nối RabbitMQ vì certificate không hợp lệ, **sửa app truststore/certificate**, không restart broker có listeners/queue healthy.

Cần xác định một số service có thể tiếp tục nhận request rồi ghi bền vững vào **transactional outbox** khi RabbitMQ tạm unavailable. Trong trường hợp đó, readiness của API có thể **không nhất thiết** phụ thuộc khả năng kết nối RabbitMQ tức thì, miễn product contract/backpressure/outbox capacity cho phép.

Ngược lại, dịch vụ synchronous RPC cần broker để trả lời ngay có thể phải coi broker connection là dependency bắt buộc. **Không copy một readiness rule cho mọi app**.

### 13.2. Phân biệt availability của exchange/queue với kết quả nghiệp vụ

Các tầng của request:

```text
HTTP request accepted → DB/outbox commit
    → publisher AMQP connect
    → broker exchange routing
    → queue durability/replication + publisher confirm
    → consumer delivery
    → DB transaction commit
    → consumer acknowledgement
```

- Broker TCP readiness chỉ bao phủ **một phần tầng connect**.
- Publisher confirm phản ánh broker-side publish outcome, không chứng minh consumer DB commit.
- `mandatory`/returns giúp phát hiện unroutable messages; broker có thể confirm ack kèm return.
- Consumer acknowledgement có thể bị thất lạc; redelivery là hợp lệ, cần dedupe.
- Queue SLO và business SLO cần metric riêng.

### 13.3. Tránh dependency loop giữa probes

Một anti-pattern:

```text
RabbitMQ Pod readiness yêu cầu Spring consumer business success.
Spring consumer Pod readiness yêu cầu RabbitMQ Pod Ready qua Service.
=> Cả hai cùng đợi nhau, không bao giờ nhận traffic.
```

Mỗi service nên có health contract **hẹp theo trách nhiệm**. Broker readiness = khả năng nhận kết nối; business synthetic monitor được chạy bên ngoài để phát hiện pipeline không hoàn tất. Không biến một hệ thống phân tán thành một vòng dependency probes lẫn nhau.

## 14. Các kiểu lỗi probe phổ biến

| Anti-pattern | Hậu quả | Thiết kế tốt hơn |
| --- | --- | --- |
| `livenessProbe: rabbitmq-diagnostics check_alarms` | Disk/memory pressure gây restart storm | Bỏ liveness; monitor alarms và sửa capacity |
| Liveness kiểm tra `messages_ready == 0` | Backlog bình thường khiến broker bị kill | Backlog là metric/SLO, không liveness |
| Liveness publish+consume một test message | Sai topology/auth/queue ⇒ kill broker khỏe | External synthetic monitoring |
| Liveness kiểm tra mọi quorum queues | Một queue thiếu quorum gây kill toàn cluster | Alert per-queue, runbook replica recovery |
| Readiness `rabbitmq-diagnostics node_health_check` | Check deprecated/intrusive, false negatives | TCP readiness + finer checks bên ngoài |
| Readiness exec CLI mỗi 1 giây | Tăng Erlang distribution/process pressure | TCP readiness 10s hoặc cadence hợp lý |
| `OrderedReady` + readiness cần fully boot | Full-cluster startup deadlock | `Parallel` pod policy |
| Startup threshold quá ngắn | Kill node đang chờ quorum/catch-up | Budget từ cold-start measurement, start peers |
| Probe cổng 5672 khi broker TLS-only | Pod vĩnh viễn NotReady | Probe đúng cổng 5671 |
| Probe management HTTP 15672 khi plugin không bật | Pod NotReady dù AMQP chạy | TCP AMQP readiness |
| Node data dir sai nhưng restart loop | Broker boot như cluster mới/rỗng | Bảo tồn PVC và xác minh identity |
| Mọi Pods NotReady khi một queue vhost lỗi | Loại bỏ mọi AMQP entrypoints | Monitor workload riêng, không broadcast NotReady |
| `initialDelaySeconds` cực lớn | Không phát hiện ứng dụng chưa sẵn sàng hợp thời | Startup budget có đo lường, readiness ổn định |
| Liveness `failureThreshold=1` khi CPU 95% | Probe timeout → kill node quá dễ | Không liveness hoặc dùng bằng chứng lỗi cứng |
| Dùng `kubectl rollout restart` như phương pháp xử lý đầu tiên | Tăng mất leader/ack, nguy cơ thiếu quorum | Chẩn đoán và preflight từng node |
| Đổi readiness false rồi coi đã drain | Client cũ có thể vẫn connected, leaders không chuyển | Maintenance/drain runbook |
| Dựa vào PDB để “bảo đảm không bao giờ thiếu quorum” | PDB không kiểm soát liveness/crash/AZ outage | Queue-aware health + replica placement |
| Dùng `/actuator/health` của một Spring app làm broker liveness | App lỗi DB khiến broker restart | Tách service health theo owner |
| Reset node khi thiếu Khepri majority | Có thể mất dữ liệu/state, không tạo majority an toàn | Khôi phục members gốc hoặc DR chính thức |

## 15. Bài thực hành trên RabbitMQ lab cluster

### 15.1. Chuẩn bị môi trường

Cần một namespace Kubernetes **test hoàn toàn tách khỏi production**, hoặc ba VMs/containers lab:

- RabbitMQ 4.3+/4.4, ba node và metadata cluster healthy.
- PersistentVolumes, node identity/Erlang cookie/peer DNS được cấu hình đúng.
- Quorum queue `lab.orders.critical` ba members, một classic queue `lab.emails.classic` và có thể thêm stream `lab.audit`.
- Exchange `lab.events` cùng bindings, user test với quyền tối thiểu.
- Một Java/Spring producer có confirms/returns, consumer có ack sau DB commit và event IDs ổn định.
- Prometheus/RabbitMQ plugin hoặc ít nhất CLI/management view để ghi metrics.
- Backup data và quyền xóa/recreate **lab namespace** nếu cần.
- Không chạy fault injection, lệnh xóa/reset, kill pod hay capacity stress trên cluster production.

### 15.2. Lab A — Readiness false không restart container

1. Triển khai một Pod test có readiness kiểm tra TCP port 5672 hoặc 5671 phù hợp.
2. Ghi Pod `restartCount`, `Ready`, EndpointSlice trước thí nghiệm.
3. Trong lab, làm AMQP listener tạm unavailable mà giữ container process còn sống theo phương pháp được duyệt.
4. Quan sát Pod chuyển `NotReady` và bị rút khỏi normal Service endpoints.
5. Xác nhận **restartCount không tự tăng chỉ do readiness false**.
6. Phục hồi listener; Pod Ready trở lại mà không cần container restart.
7. Ghi ảnh hưởng tới existing vs new client connections.

**Tiêu chí đạt:** diễn giải được action của readiness khác liveness.

### 15.3. Lab B — Tái hiện anti-pattern disk-alarm liveness

1. **Không làm đầy disk thật**; sử dụng harness/probe simulation trong lab để trả non-zero giống `check_local_alarms`.
2. Gắn simulated alarm-check vào liveness của một **test dummy container** hoặc môi trường broker test có thể khôi phục.
3. Quan sát kubelet restart container khi probe failure đủ ngưỡng.
4. Chứng minh restart không loại bỏ simulated underlying alarm.
5. Đổi liveness sang cấu hình không phụ thuộc resource alarm, đưa alarm vào Prometheus/monitoring.
6. Kiểm tra readiness/metrics tiếp tục báo đúng khi simulated alarm còn.
7. Ghi restartCount và thời gian outage trước/sau thay đổi.

**Tiêu chí đạt:** nhận diện được restart storm từ probe sai, không làm nguy hiểm một quorum queue thật.

### 15.4. Lab C — `OrderedReady` deadlock sau full-cluster restart

Chỉ dùng Kubernetes namespace test.

1. Có ba brokers đã tạo cluster và giữ data identities/volumes.
2. Ghi `StatefulSet.podManagementPolicy`, readiness và cluster node names.
3. Với mô hình test dùng `OrderedReady`, thực hiện full stop/restart có kiểm soát.
4. Quan sát pod đầu được tạo nhưng còn đợi Khepri majority; pod sau không được tạo vì chờ Ready.
5. Đọc logs chứng minh `waiting for majority`, không kết luận ngay metadata data mất.
6. Áp dụng chiến lược `Parallel` qua manifest/Operator mechanism được hỗ trợ trong test.
7. Start đủ peers để đạt 2/3; xác minh metadata, queue health và event IDs.
8. Không dùng `force_boot`/`reset` để chữa kẹt startup.

**Tiêu chí đạt:** giải thích được deadlock là **vòng phụ thuộc orchestration**, không phải vấn đề CPU/timeout probe đơn thuần.

### 15.5. Lab D — Khepri healthy nhưng một quorum queue không healthy

1. Dùng cluster **năm nodes** và quorum queue ba members ở C/D/E (xác minh membership trước).
2. Trong lab, giữ A/B/C online, dừng D/E theo kịch bản an toàn đã chuẩn bị.
3. Metadata có thể còn majority `3/5`, queue chỉ còn C `1/3`.
4. Pod TCP readiness ở A/B/C có thể thành công; queue operations trên queue đó bị ảnh hưởng.
5. Không dùng queue-wide health làm liveness cho A/B/C.
6. Phục hồi D hoặc E, xác minh quorum queue lấy lại majority/leader.
7. Đối soát publisher outcomes, consumer ack và idempotency.

**Tiêu chí đạt:** tách được node-level readiness, metadata-level majority và queue-level majority.

### 15.6. Lab E — Sai cổng và sai TLS

1. Bật AMQPS listener 5671 trên broker test; tùy chính sách, tắt plaintext 5672.
2. Dùng `readinessProbe.tcpSocket` 5672 và quan sát NotReady.
3. Đổi readiness đúng 5671 và quan sát Ready sau khi listener mở.
4. Dùng client cố kết nối AMQPS với CA hoặc SAN sai; TLS handshake fail **dù pod Ready**.
5. Dùng client có CA/SAN đúng nhưng password sai; TLS pass, AMQP login fail.
6. Kết luận: TCP readiness không thay TLS/authn/authz checks.

**Tiêu chí đạt:** không restart broker để sửa lỗi client credentials hoặc readiness sai port.

### 15.7. Lab F — Consumer DB chậm làm Unacked tăng

1. Producer publish 100 event IDs và nhận confirms.
2. Consumer xử lý chậm có chủ đích bằng test DB/stub, giữ ack sau commit.
3. Quan sát Ready giảm nhưng Unacked tăng, listener p95 và DB latency tăng.
4. Đảm bảo readiness của broker không đổi thành liveness failure.
5. Giảm load hoặc phục hồi DB; messages dần được ack.
6. Cố tình kill một consumer process trong lab trước ack: redelivery có thể xảy ra.
7. Kiểm tra DB chỉ commit một lần nhờ idempotency.

**Tiêu chí đạt:** biết gốc vấn đề nằm ở ứng dụng/DB, không phải broker cần restart.

### 15.8. Lab G — Planned rolling restart an toàn

1. Xác nhận cluster 3/3 healthy, queue three-member majority.
2. Chạy `check_if_node_is_quorum_critical` trên target.
3. Lưu baseline per-node disk/memory alarms, queue leaders, Ready/Unacked và confirmed event IDs.
4. Dùng drain/maintenance theo version/Operator, dừng **một** node lab.
5. Xác nhận peers còn majority, publisher/consumer recovery hoạt động.
6. Start lại node cũ với **đúng PVC và nodename**.
7. Đợi follower/leader state healthy; đo redelivery, confirms và app DB.
8. Chỉ sau postflight pass mới tiếp tục node khác (nếu cần).

**Tiêu chí đạt:** phân biệt planned maintenance có quorum gate với restart loop từ liveness sai.

### 15.9. Lab H — Broker process exit vs NotReady

1. Trong một dummy container, cấu hình readiness và không có liveness.
2. Làm readiness fail nhưng process còn sống: Pod NotReady, không tự restart.
3. Làm main process exit trong test: kubelet restart theo Pod restartPolicy.
4. Quan sát `lastState`/`restartCount` và Pod events.
5. Lặp với startupProbe fail đủ ngưỡng; xác nhận kubelet kill container.
6. Tổng hợp bảng phân biệt ba loại probe bằng evidence.

**Tiêu chí đạt:** biết chính xác **ai khởi động lại container và vì sao**.

## 16. Ma trận kiểm thử probe và recovery

| Test | Fault injection / tình huống | Kết quả cần kiểm chứng |
| --- | --- | --- |
| D01 | RabbitMQ AMQP listener ready, không có liveness | Service endpoint active, container không cần liveness |
| D02 | Readiness TCP thất bại, process còn sống | Pod NotReady, **không** restart do readiness |
| D03 | Liveness fail đủ ngưỡng | Kubelet restart container |
| D04 | StartupProbe fail đủ ngưỡng | Kubelet restart; readiness/liveness chưa chạy trước success |
| D05 | Main process exit, không có liveness | Restart theo container policy |
| D06 | Broker memory alarm còn process | Alert resource, không kill broker |
| D07 | Broker disk alarm còn process | Alert capacity, không kill broker |
| D08 | CPU high khiến CLI probe timeout | Không gắn expensive CLI vào liveness |
| D09 | `rabbitmq-diagnostics ping` pass nhưng app stopped | Không coi ping là AMQP Ready |
| D10 | AMQP 5671 TLS-only, probe 5672 | NotReady do sai port, không reset broker |
| D11 | TCP readiness pass, TLS CA sai ở app | App handshake fail; broker không phải root cause |
| D12 | TCP readiness pass, RabbitMQ user sai mật khẩu | AMQP login fail; không restart broker |
| D13 | TCP readiness pass, queue thiếu majority | Queue-level monitoring/DR phát hiện |
| D14 | Khepri cluster 3 nodes chỉ một node online | Không có majority; khôi phục peers, không force_boot |
| D15 | Cluster 5 nodes metadata 3/5, queue 1/3 | Metadata và queue health tách biệt |
| D16 | Full-stop + OrderedReady + fully-booted readiness | Startup deadlock được tái hiện |
| D17 | Full-stop + Parallel + đủ Khepri peers | Cluster có thể khởi động qua majority |
| D18 | Readiness phụ thuộc Management UI plugin bị tắt | Thấy false NotReady, chuyển TCP readiness |
| D19 | Headless Service peer discovery DNS lỗi | Sửa DNS/Service trước broker restart |
| D20 | Erlang cookie mismatch | Node không join peers; sửa identity/secret |
| D21 | PVC mount sai/node name đổi | Bảo tồn data, không reset |
| D22 | Kubelet OOMKilled | Phân biệt process death với RabbitMQ memory alarm |
| D23 | Broker queue Ready tăng, consumer count=0 | Sửa app/listener/auth, không dùng liveness |
| D24 | Unacked cao vì DB pool cạn | Sửa downstream, prefetch, idempotency |
| D25 | Poison message requeue hot loop | Retry backoff/DLX/DLQ, không restart |
| D26 | Publisher confirm UNKNOWN sau disconnect | Outbox retry + dedupe |
| D27 | Readiness false và existing TCP connection còn | Không giả định readiness đã drain |
| D28 | Operator reconciles manual StatefulSet edit | Config source-of-truth ở CR, không drift |
| D29 | Startup check không có trên broker cũ | Dùng legacy Operator option khi đúng version |
| D30 | PDB hiện có nhưng node crash | PDB không ngăn involuntary failure |
| D31 | Node quorum-critical trong rolling maintenance | Runbook dừng thay đổi |
| D32 | Node rejoin nhưng followers chưa catch up | Không bảo trì node kế |
| D33 | Classic queue node data mất | Peer cluster không tự có message copy |
| D34 | Queue healthy, exporter scrape fail | Phân biệt monitoring outage với broker outage |
| D35 | 100 pod probes cùng chạy CLI 1s | Probe overhead tăng; dùng TCP + Prometheus |
| D36 | Restart một broker trong lúc WAN chập chờn | Đo client reconnect, confirms, redeliveries |
| D37 | Certificate rotation sai SAN | Kết nối TLS fail dù TCP port Ready |
| D38 | Grace period quá ngắn khi drain | Confirm UNKNOWN/redelivery có thể tăng |
| D39 | Một vhost failed, các vhost khác khỏe | Không kill toàn cluster do per-vhost issue |
| D40 | Broker app stopped do maintenance | `check_running` fail có chủ đích, không process deadlock |

**Yêu cầu kiểm thử:** ghi baseline, expected state, observed state, Pod events, CLI/metrics và business event IDs. Chạy fault injection trên lab riêng; không “thử sức” production bằng cách ngắt quorum, xóa PVC hoặc làm đầy đĩa.

## 17. Runbook cho người trực vận hành

### 17.1. Câu hỏi bắt buộc trước khi restart

1. **Ai báo lỗi?** Readiness, startup, liveness, OS crash, kubelet eviction hay monitoring?
2. **Process chết chưa?** `Last State`/exit code/OOMKilled hay vẫn chạy?
3. **Còn AMQP listener không?** TCP 5672/5671 và `check_running`?
4. **Có alarms?** Disk/memory cần sửa resource hay broker thực sự wedged?
5. **Cluster còn majority không?** Khepri 2/3, 3/5 theo số members.
6. **Quorum queues/streams có majority riêng không?** Đúng queue nào bị ảnh hưởng?
7. **Node này có classic queue data duy nhất không?** Nếu có, restart làm queue downtime.
8. **Client/application có lỗi không?** TLS/auth, publisher confirms/returns, Spring listener, DB/HTTP?
9. **Restart sẽ sửa nguyên nhân gì?** Có bằng chứng root cause hay chỉ là hành động dễ làm?
10. **Có thể khôi phục an toàn không?** PVC, node identity, data directory, backups, peer connectivity?
11. **SLO sau restart được xác nhận thế nào?** Event IDs, confirms, consumer acks, outbox, DLQ, latency?
12. **Có migration/Operator reconcile đồng thời không?** Tránh race và rollout không mong muốn.

### 17.2. Điều kiện “không restart”

Không khởi động lại broker chỉ vì:

- Readiness NotReady nhưng đã biết lỗi DNS, port hoặc peer đang bootstrap;
- Queue backlog tăng nhưng business app/DB mới là bottleneck;
- Memory/disk alarm còn nhưng process vẫn tiến triển;
- Một consumer app không connect được vì password/SAN;
- Một vhost/queue riêng thiếu quorum;
- Alert Prometheus bị mất data;
- PDB cho thấy quá ít healthy pods;
- Operator đang reconcile hoặc replica đang catch up;
- Chưa biết Pod đang gắn đúng PVC/data directory.

### 17.3. Điều kiện cần trước khi cho phép planned restart

- [ ] Root cause đã xác định hoặc có documented maintenance window.
- [ ] Kiểm tra quorum-critical trên node target pass.
- [ ] Classic queue leaders và critical workloads đã được xem xét.
- [ ] Cluster Khepri và queue/stream majority sẵn sàng.
- [ ] Các nodes còn lại có đủ CPU/disk/network headroom.
- [ ] Data directories/PVC/nodename/cookie đã được xác minh.
- [ ] Publisher outbox/confirms và consumer idempotency đã sẵn sàng.
- [ ] Graceful drain/preStop/termination budget đã kiểm tra.
- [ ] Có khả năng rollback/recover và on-call owner.
- [ ] Sau restart phải pass queue/business health gates mới chuyển sang node kế.

## 18. Troubleshooting nhanh

| Triệu chứng | Khả năng cao | Bước hành động |
| --- | --- | --- |
| `0/1 Ready`, restartCount=0, logs đang đợi quorum | Pod còn chờ Khepri peers | Kiểm tra Parallel, peers, DNS/network |
| `CrashLoopBackOff`, `Liveness probe failed` | Liveness quá strict hoặc process thật sự lỗi | Đọc events/logs, tách failure types |
| `CrashLoopBackOff`, `OOMKilled` | Thiếu RAM/limit | Điều tra memory allocation, limits, backlog |
| `Ready` nhưng publisher vẫn blocked | Disk/memory alarm hoặc flow control | Xem alarms, capacity |
| `Ready` nhưng Java client handshake lỗi | TLS/SAN/CA/port sai | Sửa client/server TLS |
| `Ready` nhưng AMQP `ACCESS_REFUSED` | Vhost/resource permission | Sửa IAM/permissions |
| `Ready` nhưng consumer không nhận message | Queue/binding/consumer registration | Xem topology, listener status, queue metrics |
| Broker CLI `ping` pass, `check_running` fail | App chưa boot/stopped | Kiểm tra startup/quorum/maintenance |
| Probe 15672 fail, AMQP vẫn hoạt động | Management plugin/API down/disabled | Dùng TCP AMQP readiness |
| Pod mới boot như node rỗng | PVC/nodename mismatch | Dừng thay đổi, kiểm tra dữ liệu gốc |
| A/B healthy, C NotReady sau restart | C sync chậm, DNS hoặc plugin/port lỗi | Kiểm tra logs/replica status; không dừng A/B |
| Queue thiếu leader nhưng pods xanh | Per-queue majority thiếu | Phục hồi queue members |
| Tăng redelivery sau một restart | Ack in-flight thất lạc | Dedupe/idempotency, kiểm tra DB |
| Lỗi queue `PRECONDITION_FAILED` sau deploy | App redeclare khác type/args | Sửa IaC/Spring topology, không xóa queue có dữ liệu |
| Disk alarm sau full restart | Backlog/replica catch-up làm disk pressure | Tăng disk/điều phối restore, tránh restart loop |
| Probe chạy chậm sau khi tăng queue count | CLI/management probe quá nặng | TCP readiness, giám sát riêng |
| Service không có endpoints dù Pod process chạy | Readiness quá strict | Xem EndpointSlice và probe logs |
| Cluster Operator tự thay probe đã sửa | Manual drift trong resource do Operator quản lý | Dùng RabbitmqCluster CR/overrides |
| Không start thêm pods vì OrderedReady | Deployment deadlock | Chuyển sang Parallel theo quy trình hỗ trợ |
| Full-cluster restart thiếu Khepri majority | Chưa đủ node gốc online | Khôi phục peers/PVC, không force_boot |

## 19. Câu hỏi tự kiểm tra

1. **Readiness failure có kill RabbitMQ container không?** — Không tự nó; Pod bị NotReady và rút khỏi matching Service endpoints.
2. **Liveness failure đủ ngưỡng làm gì?** — Kubelet kill/restart container theo policy.
3. **StartupProbe failure đủ ngưỡng làm gì?** — Kubelet restart; readiness/liveness chưa chạy trước khi startup pass.
4. **Vì sao không dùng disk alarm làm liveness?** — Restart không làm disk trống và có thể tạo restart storm.
5. **Memory alarm có đồng nghĩa OOMKilled không?** — Không, một bên là broker flow control, một bên process đã bị kernel kill.
6. **RabbitMQ Kubernetes Operator theo monitoring docs có livenessProbe mặc định không?** — Khuyến nghị không khai báo liveness probe.
7. **Readiness baseline nào phù hợp RabbitMQ AMQP?** — TCP check cổng AMQP 5672 hoặc AMQPS 5671 đang bật.
8. **TCP readiness có xác nhận username/password/TLS hostname không?** — Không.
9. **`rabbitmq-diagnostics ping` kiểm tra điều gì?** — Erlang runtime reachable và CLI auth, chưa chứng minh RabbitMQ app fully boot.
10. **`check_running` kiểm tra điều gì?** — RabbitMQ application đang chạy.
11. **`check_local_alarms` có nên chạy trong liveness không?** — Không; để monitoring/diagnostics.
12. **`node_health_check` có nên dùng làm probe hiện đại không?** — Không, đã deprecated/intrusive.
13. **Tại sao không chạy CLI mỗi giây trong probes?** — Tốn process/Erlang distribution, có thể tạo false negatives.
14. **`OrderedReady` nguy hiểm khi full restart Khepri ở đâu?** — Pod đầu chờ majority để Ready nhưng Pod tiếp theo chưa được tạo.
15. **StatefulSet policy được khuyến nghị?** — `podManagementPolicy: Parallel`.
16. **Cluster ba nodes Khepri cần mấy nodes để có majority?** — Hai.
17. **Khepri majority có chứng minh mọi quorum queue có leader không?** — Không.
18. **Một queue three-member ở D/E/C mà chỉ C online có majority không?** — Không, chỉ 1/3.
19. **Classic queue 4.x node sở hữu data mất disk, peer có bản message copy không?** — Không.
20. **Khi PVC gắn sai, có nên xóa node state để tạo Pod mới nhanh?** — Không; phải bảo tồn dữ liệu và khôi phục identity.
21. **Pod Ready nhưng producer bị ACCESS_REFUSED, lỗi chính ở đâu?** — Authentication/authorization, không phải TCP readiness.
22. **Queue Ready=0, Unacked=1000, có thể còn backlog không?** — Có, messages đang in-flight chưa ack.
23. **Publisher mất confirm trước disconnect có thể kết luận message chưa đến không?** — Không; outcome UNKNOWN.
24. **Ack consumer thất lạc sau DB commit có thể redeliver không?** — Có; cần idempotency.
25. **StartupProbe rất ngắn có thể gây lỗi gì?** — Kill node đang bootstrap/chờ quorum và tạo restart loop.
26. **Có nên dùng synthetic publish+consume làm broker liveness không?** — Không, dùng external monitoring.
27. **PDB có ngăn kubelet liveness kill không?** — Không.
28. **Readiness false có tự chuyển quorum leaders và drain client cũ không?** — Không.
29. **Trước planned restart phải kiểm tra lệnh gì?** — `check_if_node_is_quorum_critical` cùng queue/node health.
30. **Operator v2.22+ có startup probe mới gì?** — HTTP health check reached-target-cluster-size khi broker 4.2.4+ hỗ trợ, theo docs hiện hành.
31. **Readiness của broker và readiness của ứng dụng Spring có nhất thiết giống nhau?** — Không, phụ thuộc responsibilities.
32. **Nếu Prometheus scrape fail, có tự coi broker đã chết không?** — Không; cần network/exporter/process evidence.
33. **Một RabbitMQ node disk alarm nên xử lý đầu tiên thế nào?** — Điều tra dung lượng/backlog và tăng disk/backpressure, không restart mù quáng.
34. **Một Pod bị OOMKilled liên tục cần sửa gì?** — Memory capacity/limits/usage và nguyên nhân workload, không chỉ tăng restart retries.
35. **Làm sao biết restart thật sự thành công?** — Đúng identity/cluster/quorum, queue ready, confirms/acks và business event IDs/SLO đạt.

## 20. Checklist triển khai production

- [ ] RabbitMQ dùng StatefulSet/PVC hoặc Cluster Operator, không triển khai stateful broker kiểu stateless.
- [ ] Node names, Erlang cookies, DNS/peer discovery và PV bindings ổn định.
- [ ] StatefulSet `podManagementPolicy: Parallel` để tránh full-cluster startup deadlock.
- [ ] RabbitMQ 4.3+ Khepri majority được hiểu đúng; không dùng mẹo Mnesia legacy.
- [ ] Readiness dùng TCP AMQP/AMQPS đúng cổng, có threshold hợp lý.
- [ ] **Không mặc định bật liveness** trên RabbitMQ; đã đánh giá mọi custom liveness.
- [ ] Nếu có startupProbe, biết rõ failure sẽ restart và có bootstrap budget phù hợp.
- [ ] Không dùng disk/memory alarm, queue depth hoặc queue quorum làm liveness.
- [ ] Không chạy CLI `exec` quá thường xuyên trong probes.
- [ ] Monitoring có disk/memory alarms, cluster/quorum, queue Ready/Unacked/redelivery, client error metrics.
- [ ] Có synthetic end-to-end monitor riêng không tác động production data.
- [ ] Probe failure được phân biệt rõ với process exit và OOMKilled trong on-call dashboard.
- [ ] Operator version/broker version và startup probe defaults đã được kiểm tra.
- [ ] Không tự chỉnh StatefulSet do Operator quản lý không qua CR/overrides.
- [ ] Có PDB cho voluntary disruptions nhưng vẫn kiểm tra queue-aware quorum.
- [ ] Có graceful drain/preStop và termination grace period đã test.
- [ ] Không restart node quorum-critical hoặc khi followers chưa catch up.
- [ ] Classic queue leaders/data được inventory và DR có chủ sở hữu.
- [ ] Publisher confirms/returns, outbox và consumer ack/idempotency được đo.
- [ ] RabbitMQ TLS/credentials/vhost/permissions không bị đánh đồng với TCP readiness.
- [ ] Spring application health contract không tạo dependency loop với broker readiness.
- [ ] Có fault-injection lab cho alarms, full restart, OOMKilled và TLS/auth failure.
- [ ] Có runbook xử lý disk/memory/network/PVC/quorum trước bước restart.
- [ ] Sau mọi planned restart có đối soát event IDs, DLQ, business commits và SLO.

## 21. Tóm tắt

**RabbitMQ cần health check phân biệt đúng mục đích:**

- **Readiness:** một phép thử nhẹ cho khả năng nhận kết nối **AMQP TCP**; NotReady chỉ rút pod khỏi luồng traffic mới, không tự sửa queues hoặc restart process.
- **Liveness:** một quyết định có tính phá vỡ vì failure có thể kill node. RabbitMQ Kubernetes Operator không dùng liveness probe làm baseline; việc broker process crash đã được Kubernetes restart policy xử lý.
- **Startup:** cho node thời gian boot, nhưng failure hết ngân sách cũng sẽ restart; Khepri 4.3+ có thể chờ majority, nên cần `Parallel` và đủ peers.

**Một broker chưa phục vụ được nghiệp vụ không đồng nghĩa một broker nên bị restart.** Disk/memory alarms cần sửa capacity; queue quorum cần phục hồi members; TLS/auth cần sửa client credentials; consumer backlog cần xem DB/prefetch/retry; PVC/nodename mismatch cần bảo tồn data; monitor downtime không được biến thành kill signal.

Khi restart thực sự cần thiết, phải có **quorum preflight, one-node-at-a-time/drain, persistent identity, postflight queue health** và end-to-end đối soát publisher confirms, consumer acks, outbox/idempotency. Quyết định đúng là quyết định **giảm tổng downtime và rủi ro mất message**, không phải làm bảng pods lập tức xanh bằng mọi giá.

## Tài liệu tham khảo

- [RabbitMQ — Monitoring: Health Checks and Readiness Probes](https://www.rabbitmq.com/docs/monitoring): levels của diagnostics, TCP readiness và lý do không khai báo liveness mặc định.
- [RabbitMQ — Deploying to Kubernetes (DIY)](https://www.rabbitmq.com/docs/install-kubernetes-diy): StatefulSet, PVC, `podManagementPolicy: Parallel` và TCP readiness.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): cluster restart, peer discovery, node identity và Khepri quorum.
- [RabbitMQ — Metadata Store and Khepri](https://www.rabbitmq.com/docs/metadata-store): metadata consensus và phân biệt message data.
- [RabbitMQ — Clustering with Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): majority khi restart cluster nodes.
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions): Khepri từ RabbitMQ 4.3+, partition semantics và khác Mnesia.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): disk/memory thresholds, publisher flow control và cách ứng xử.
- [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `ping`, `check_running`, alarms, port checks và quorum-critical health.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft majority, leader elections và replication.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream members, replication và recovery.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): `await_online_quorum_plus_one`, maintenance drain và rolling node safety.
- [RabbitMQ — Cluster Operator Usage](https://www.rabbitmq.com/kubernetes/operator/using-operator): RabbitmqCluster CR, startupProbe từ Operator v2.22+ và legacy option.
- [RabbitMQ — Cluster Operator Troubleshooting](https://www.rabbitmq.com/kubernetes/operator/troubleshooting-operator): Pod restart, DNS failure, CrashLoopBackOff và status conditions.
- [RabbitMQ — Prometheus Plugin](https://www.rabbitmq.com/docs/prometheus): broker metrics, queue/resource monitoring.
- [RabbitMQ — Consumer Acks and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm/ack semantics và redelivery.
- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): kubelet actions, thresholds và EndpointSlices.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): pod management policy và stable network/storage identity.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate confirms, listener recovery, acknowledgements.
- [Spring Boot — RabbitMQ Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Spring RabbitMQ client configuration và connection recovery.





