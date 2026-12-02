# Giám sát sức khỏe cụm khác kiểm tra một cổng TCP còn mở

> **Chương:** Cụm và tính sẵn sàng  
> **Phạm vi:** RabbitMQ cluster, quorum queues, Java/Spring AMQP và vận hành production. Phân biệt kiểm tra TCP, health của một node, khả dụng của cluster, khả năng phục vụ một queue cụ thể và hoàn tất nghiệp vụ. Học cách sử dụng RabbitMQ CLI/HTTP API/Prometheus, liveness/readiness trong Kubernetes, synthetic messaging probes, cảnh báo và runbook sự cố.

## 1. Tình huống: cổng 5672 mở nhưng đơn hàng vẫn ngừng xử lý

Một hệ thống đặt hàng dùng RabbitMQ ba node và Spring Boot. Load balancer kiểm tra TCP port `5672` rồi đánh dấu cả ba backend **UP**. Khi node giữ leader của quorum queue bị cô lập khỏi phần lớn replica, ứng dụng vẫn có thể kết nối TCP hoặc thiết lập một số AMQP connection thành công, nhưng các message tới queue quan trọng không được xác nhận đúng hạn.

Một bảng điều khiển đơn giản có thể hiển thị:

```text
Node A TCP 5672: OPEN
Node B TCP 5672: OPEN
Node C TCP 5672: OPEN
Load balancer: 3/3 healthy

orders.created.q:
  queue type: quorum
  online members reachable to leader: insufficient majority
  publisher confirms: timed out
  consumer ACK rate: near zero
  oldest pending order: increasing
```

Sự khác biệt này cho thấy: **“port mở” là một quan sát mạng, không phải kết luận rằng dịch vụ nhắn tin đang hoạt động đúng.**

Kiểm tra TCP vẫn hữu ích, thậm chí **nên được giữ đơn giản** cho một số readiness probes. Nhưng để kết luận hệ thống RabbitMQ đáp ứng SLO, cần nhiều lớp quan sát khác: broker application có chạy không, các node có liên lạc không, quorum queues có leader/đa số không, producer có nhận confirm không, consumer có ACK sau xử lý không và độ trễ nghiệp vụ có còn trong giới hạn không.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích chính xác ý nghĩa và giới hạn của TCP connect, TLS handshake, AMQP login, broker process health và cluster/queue health.
2. Phân biệt **liveness**, **readiness**, **availability**, **data safety** và **business-level success**.
3. Sử dụng các phép kiểm tra RabbitMQ CLI, Management HTTP API và Prometheus đúng mục đích.
4. Xác minh quorum membership/leader riêng cho từng queue hoặc stream thay vì chỉ nhìn số node trong cluster.
5. Xây dựng dashboard, cảnh báo và synthetic end-to-end probes với chi phí hợp lý.
6. Cấu hình liveness/readiness của Kubernetes tránh restart storm và startup deadlock.
7. Chẩn đoán sự cố bằng ma trận tín hiệu: resource alarms, network partition, consumer stall, queue backlog, unroutable messages và publisher confirm timeout.
8. Kết nối việc giám sát broker với Java/Spring AMQP, publisher confirms, consumer acknowledgements, DLQ và idempotency.

## 2. Mỗi phép kiểm tra trả lời một câu hỏi khác nhau

| Kiểm tra | Nó trả lời được | Nó **không** chứng minh được |
| --- | --- | --- |
| TCP connect tới `5672` hoặc `5671` | Có một listener chấp nhận kết nối TCP từ vị trí kiểm tra | RabbitMQ đã khởi động đủ, auth hợp lệ, queue hoạt động |
| TLS handshake tới AMQPS | Endpoint trả chứng chỉ và có thể thương lượng TLS | AMQP login, permission, queue quorum, publish confirm |
| AMQP handshake/login | Credential/vhost/protocol phù hợp từ client đó | Mọi queue đều có leader/majority, consumer đang xử lý |
| `rabbitmq-diagnostics ping` | Erlang VM/CLI distribution tới node có thể phản hồi | Queue không kẹt, vhost không lỗi, không có resource alarms |
| `check_running` | RabbitMQ application đang chạy thay vì bị stop/pause | Một quorum queue cụ thể writable |
| `check_local_alarms` | Không có resource alarm cục bộ theo check | Consumer ACK thành công hoặc toàn bộ ứng dụng khỏe |
| `cluster_status` | View membership và các node reachable từ node được hỏi | Mọi quorum queue có đủ online replica |
| `quorum_status` của queue | Leader/follower và state của đúng quorum queue | Business side effect đã commit |
| HTTP `ready-to-serve-clients` | Node sẵn phục vụ client theo các điều kiện của check | Routing, confirms, consumer ACK, E2E thành công |
| Publisher confirm + mandatory return | Publish attempt đã được xác nhận và có/không route được theo điều kiện quan sát | Consumer đã xử lý |
| Consumer ACK + business database | Kết quả broker/ứng dụng đã hoàn tất ở từng mốc | Không bao giờ xảy ra duplicate delivery |

**Một chỉ số “UP” chỉ có ý nghĩa nếu biết câu hỏi mà nó đo.** Nếu dashboard đặt tên “RabbitMQ Healthy” cho `TCP:5672`, đội trực dễ xử lý sai mức nghiêm trọng của sự cố.

```mermaid
flowchart TD
    TCP[TCP port reachable] --> TLS[TLS + AMQP handshake]
    TLS --> NODE[Node runtime + RabbitMQ app]
    NODE --> CLUSTER[Cluster membership and partitions]
    CLUSTER --> QUEUE[Queue leader / quorum / consumers]
    QUEUE --> PUB[Publisher routing + confirm]
    PUB --> PROC[Consumer ACK + business commit]
    PROC --> SLA[Business latency and SLO]
    NOTE[Each layer needs its own evidence] -.-> NODE
    NOTE -.-> SLA
```

Không coi sơ đồ này như một chuỗi điều kiện luôn đúng theo một chiều. Ví dụ Management API có thể lỗi khi messaging data plane vẫn phục vụ bình thường; một queue có thể khỏe dù queue khác mất quorum; một consumer có thể đang chạy nhưng downstream database không phản hồi.

## 3. Hai mục tiêu khác nhau: Kubernetes probe và giám sát toàn hệ thống

Có hai trường hợp thường bị trộn:

- **Probe điều phối (orchestration probe):** quyết định khi nào pod có thể nhận traffic, có cần restart process hay không. Ưu tiên đơn giản, nhanh, ổn định, hạn chế false positives.
- **Giám sát/alerting production:** cần biết **tại sao** và **ở phạm vi nào** một dịch vụ suy giảm: node, cluster, vhost, queue, tenant, producer, consumer hoặc nghiệp vụ.

Một phép đo sâu hơn **không luôn phù hợp hơn cho liveness/readiness**. RabbitMQ khuyến nghị các probe Kubernetes ít xâm lấn; RabbitMQ Cluster Operator có thể dùng **TCP readiness probe trên AMQP port và không cấu hình liveness probe**. Điều này là hợp lý để tránh việc node đang mất quorum bị Kubernetes restart liên tục và càng khó phục hồi.

Nhưng cùng lúc đó, đội vận hành vẫn phải dùng Prometheus, cluster/quorum checks và application metrics để xác định liệu hệ thống có đáp ứng SLO hay không.

### Liveness, readiness và SLA

| Mục tiêu | Nếu thất bại, hành động thường được cân nhắc | Có nên phụ thuộc vào queue ở node khác? |
| --- | --- | --- |
| **Liveness** | Có thể khởi động lại process bị lỗi không tự phục hồi | **Thường không**; tránh restart vì lỗi mạng/quorum tạm thời |
| **Readiness node** | Có thể tạm ngừng đưa kết nối mới tới node | Chỉ mức nhẹ theo lifecycle node; không mặc định yêu cầu mọi queue khỏe |
| **Cluster/service monitoring** | Cảnh báo, điều tra, can thiệp vận hành | **Có**, cần xem membership, alarms, quorum, flows |
| **Application readiness** | Ứng dụng có sẵn sàng phục vụ một chức năng cụ thể không? | Có thể phụ thuộc RabbitMQ, nhưng phải tránh cascade và hiểu trade-off |
| **Business SLO** | Đo tác động tới người dùng/đơn hàng | **Có**; xác minh processing latency và kết quả cuối |

Không dùng cảnh báo “consumer queue rỗng” để restart broker. Một queue rỗng có thể là trạng thái bình thường.

## 4. Cấp node: tiến trình sống không đồng nghĩa RabbitMQ sẵn sàng

Các cấp kiểm tra node trong tài liệu RabbitMQ có thể dùng khi chẩn đoán:

```bash
# Stage cơ bản: Erlang VM và khả năng CLI nói chuyện được.
rabbitmq-diagnostics -q ping

# Lấy thông tin runtime/node chi tiết hơn.
rabbitmq-diagnostics -q status

# RabbitMQ application có đang chạy?
rabbitmq-diagnostics -q check_running

# Có alarm trên node hiện tại?
rabbitmq-diagnostics -q check_local_alarms

# Xem các alarm liên quan cụm từ node này.
rabbitmq-diagnostics -q alarms

# Kiểm tra các virtual hosts có trạng thái lỗi hay không.
rabbitmq-diagnostics -q check_virtual_hosts

# Xem các listeners thực tế.
rabbitmq-diagnostics -q listeners
```

Thực hiện các lệnh này trong môi trường có quyền quản trị thích hợp. CLI RabbitMQ thường dùng Erlang distribution và cookie tương ứng, vì vậy **CLI lỗi authentication hoặc không phân giải được node name** không tự chứng minh AMQP data plane đã ngừng hoạt động.

### Ngữ nghĩa của các checks

| Check | Điều cần chú ý |
| --- | --- |
| `ping` | Check rất nhẹ; chỉ cho biết runtime reachable qua CLI |
| `status` | Đưa thêm thông tin node, nhưng vẫn chưa xác minh end-to-end |
| `check_running` | Phát hiện RabbitMQ application bị stop hoặc pause |
| `check_local_alarms` | Thất bại khi node có alarm cục bộ, ví dụ memory/disk liên quan |
| `alarms` | Giúp điều tra resource alarms; có thể cần kiểm tra cluster-wide |
| `check_virtual_hosts` | Phát hiện virtual host dependencies không chạy đúng |
| `listeners` | Cho biết ports/protocols mà node đã đăng ký, không kiểm tra message routing |

Một node có `ping` thành công vẫn có thể đang chịu **memory alarm**, flow control hoặc không chạy consumer có ích nào. Một check sâu hơn có thể fail dưới CPU contention và tạo false positive; vì vậy nên quan sát **nhiều tín hiệu** thay vì biến một lệnh thành định nghĩa sức khỏe duy nhất.

### Vì sao không chạy CLI health check mỗi giây?

Mỗi lần chạy công cụ CLI là một Erlang distribution client có chi phí kết nối/xác thực và thu thập dữ liệu. Trên cụm lớn hoặc node đang tải cao, chạy CLI sâu trên mọi pod mỗi giây có thể tạo thêm áp lực và làm việc khởi động/khôi phục chậm hơn.

Ưu tiên **metric scraping** cho giám sát liên tục; giữ CLI checks cho chẩn đoán theo sự kiện hoặc quy trình vận hành có tần suất phù hợp.

## 5. TCP cổng 5672 mở nhưng trạng thái vẫn sai ở đâu?

Một TCP listener có thể chấp nhận kết nối ngay cả khi:

1. RabbitMQ đang trong quá trình khởi động, chưa phục vụ các luồng nghiệp vụ quan trọng.
2. Node chịu memory/disk alarm, publisher bị chặn/chậm.
3. Client xác thực không thành công hoặc không được phép vào vhost.
4. Cluster có partition: node lẻ vẫn mở AMQP port nhưng quorum queue thiếu majority.
5. Queue đã bị xóa hoặc binding thay đổi, message bị return/unroutable.
6. Một queue không có consumer; backlog tăng nhưng broker vẫn trả TCP SYN/ACK.
7. Consumer còn kết nối nhưng bị kẹt ở database, số `unacked` tăng.
8. Reply của RPC không đến, mặc dù request đã được broker nhận.
9. TLS certificate sắp hết hạn hoặc không khớp hostname đối với client thật.
10. Một load balancer chỉ thấy một node khỏe, trong khi queue leader nằm ở vùng mất kết nối.

### Ví dụ phản trực giác

```text
HTTP load balancer health check: TCP 5672 -> PASS
AMQP client login: PASS
Exchange declaration: PASS
Publish to orders.events: call returned
Publisher confirm: TIMEOUT
Queue orders.created.q: no available quorum
Business orders completed: 0
```

Lúc này **TCP và AMQP connection thành công không hề mâu thuẫn với publish thất bại**. Các phép đo nằm ở những tầng khác nhau.

## 6. Sức khỏe cụm khác với sức khỏe một node

Một RabbitMQ cluster là nhiều Erlang nodes chia sẻ metadata và trao đổi dữ liệu. Cụm ba node có thể ở trạng thái:

- A nhìn thấy A và B nhưng không liên lạc được C.
- C vẫn mở TCP và nhận các kết nối client mới.
- Các quorum queues có membership/leader khác nhau, nên có queue còn đa số, có queue mất đa số.
- Một node có memory alarm và ảnh hưởng hoạt động publish ở phạm vi lớn hơn chính node đó.

```mermaid
flowchart TB
    subgraph Side1["Network segment 1"]
      A[Node A reachable]
      B[Node B reachable]
      A <-->|Erlang distribution| B
    end
    subgraph Side2["Network segment 2"]
      C[Node C TCP open]
    end
    A -.->|Partition| C
    B -.->|Partition| C
    APP[Spring Boot Publisher] -->|TCP / AMQP can connect| C
    S[Quorum queue with 3 replicas] -->|Majority A + B| Side1
```

Để xác minh cluster, kiểm tra:

```bash
rabbitmqctl cluster_status

# Lệnh chẩn đoán trạng thái cụm.
rabbitmq-diagnostics cluster_status

# Khi nghi partition, xem logs/metrics trên tất cả nodes.
# Không kết luận từ một cluster_status snapshot duy nhất.
```

**Quan trọng:** trạng thái cluster nhìn từ một node chỉ phản ánh **góc nhìn của node đó**. Khi network partition, nên lấy logs/metrics từ nhiều nodes, so sánh membership/reachable peers và kết hợp tín hiệu từ client ở những vùng mạng khác nhau.

### Cụm có đủ node nhưng queue vẫn không sẵn sàng

Cluster membership liệt kê ba node không chứng minh mọi quorum queue có ba replicas online. Một queue có thể chỉ có một hoặc ba member, và mỗi queue có leader riêng.

Vì thế cần phân biệt:

- **Cluster members:** số Erlang nodes thuộc cluster.
- **Queue replicas/members:** bản sao thuộc **một queue cụ thể**.
- **Online replicas:** thành viên queue hiện có khả năng tham gia đồng thuận.
- **Leader availability:** leader hiện có và có thể điều phối các hoạt động.
- **Majority:** số thành viên online cần thiết để tiến hành theo giao thức.

## 7. Kiểm tra quorum queue theo từng queue

Với quorum queue có `N` replicas:

```text
majority = floor(N / 2) + 1

N = 3 -> majority = 2
N = 5 -> majority = 3
```

Bảng minh họa:

| Queue | Replica members | Online | Có majority? | Kết luận |
| --- | ---: | ---: | --- | --- |
| `orders.created.q` | 3 | 3 | Có | Đủ điều kiện quorum, vẫn phải theo dõi processing |
| `orders.created.q` | 3 | 2 | Có | Có thể tiếp tục, nhưng giảm redundancy |
| `orders.created.q` | 3 | 1 | **Không** | Không thể commit bình thường |
| `reports.jobs.q` | 1 | 1 | Có | Không có khả năng chịu lỗi member |
| `payments.events.q` | 5 | 3 | Có | Còn majority nhưng đã giảm mức dự phòng |

Đây là ví dụ lý thuyết về majority, **không phải số liệu thực của một cluster**. Không thể tự kết luận queue có ba replicas chỉ vì cluster có ba nodes.

Lệnh chẩn đoán:

```bash
# Kiểm tra đúng queue và vhost cần quan sát.
rabbitmq-queues quorum_status -p /orders orders.created.q

# Một node có đang là quorum-critical nếu muốn tắt node đó?
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Câu hỏi của hai lệnh **khác nhau**:

- `quorum_status`: leader/follower và state của **queue được hỏi**.
- `check_if_node_is_quorum_critical`: việc **dừng node đang kiểm tra** có nguy cơ làm mất quorum cho queue/stream nào không.

Nếu check **node-is-quorum-critical** báo node không an toàn để shutdown, đừng coi đó là lệnh “restart node để chữa lỗi”. Nó phục vụ **quyết định bảo trì/drain**, không phải một bộ chỉ số liveness chung.

### Quorum critical không có nghĩa node “hỏng”

Một node khỏe mạnh có thể là thành viên **thiết yếu** của queue đang chỉ có vừa đủ majority. Check này có thể phản đối shutdown vì **node quá quan trọng**, không phải vì node không hoạt động. Dùng nó làm Kubernetes liveness sẽ tạo hành vi nghịch lý: **restart chính node không nên bị dừng**.

## 8. HTTP health checks qua Management API

Nếu bật `rabbitmq_management`, RabbitMQ cung cấp các HTTP API health checks trên Management listener (thường `15672` hoặc HTTPS `15671` nếu được cấu hình).

| Endpoint | Câu hỏi chính | Giới hạn |
| --- | --- | --- |
| `GET /api/health/checks/local-alarms` | Node được hỏi có local resource alarms? | Không chứng minh end-to-end routing |
| `GET /api/health/checks/alarms` | Có resource alarms được kiểm tra ở phạm vi cluster? | Không phát hiện mọi dạng consumer stall |
| `GET /api/health/checks/virtual-hosts` | Vhost components có chạy đúng theo check? | Không chứng minh mọi queue có consumer |
| `GET /api/health/checks/protocol-listener/amqp` | Có listener AMQP không? | Không xác minh login và publish |
| `GET /api/health/checks/ready-to-serve-clients` | Node in-service, có listener AMQP/AMQPS, dưới connection limit? | **Không** chứng minh quorum queue cụ thể writable |
| `GET /api/health/checks/node-is-quorum-critical` | Có an toàn khi shutdown node theo kiểm tra quorum-critical? | Không phải liveness hoặc readiness đa năng |

Các endpoint và semantics cần đối chiếu **RabbitMQ version đang chạy**. Thông thường health endpoint trả **HTTP 200** nếu điều kiện thỏa và **503** nếu không; lỗi authentication `401/403` hoặc không truy cập Management listener không được diễn giải thành lỗi data plane một cách máy móc.

Ví dụ truy vấn **trong môi trường đã cấu hình HTTPS và credential có quyền**:

```bash
# File cấu hình curl có quyền truy cập hạn chế chứa authentication.
# Không đưa password/token trực tiếp vào tham số dòng lệnh.
curl --fail --silent --show-error \
  --config /run/secrets/rabbitmq-monitoring.curlrc \
  https://rmq1.internal:15671/api/health/checks/ready-to-serve-clients

curl --fail --silent --show-error \
  --config /run/secrets/rabbitmq-monitoring.curlrc \
  https://rmq1.internal:15671/api/health/checks/alarms
```

File curl config ở đây là **phụ thuộc do hạ tầng tự cấp**, không phải file mà bài này tạo. Bảo vệ credential, kiểm tra TLS CA/hostname; không dùng `-k` để bỏ xác minh certificate trong production.

### Cảnh báo về “quorum-critical” endpoint

`node-is-quorum-critical` trả 200 khi node **không** bị xác định là quorum-critical và 503 khi node **có** rủi ro làm queue/stream mất quorum nếu bị shutdown. Vì vậy:

- 503 không nhất thiết có nghĩa node không thể phục vụ AMQP.
- Không dùng 503 này làm nguyên nhân restart node.
- Dùng để hỗ trợ **maintenance safety checks**, kết hợp queue membership và trạng thái cluster.

## 9. Health check khác deep end-to-end synthetic test

Một bài test **publish → confirm → consume → DB commit → ACK** có thể cung cấp bằng chứng mạnh về đường nghiệp vụ cụ thể, nhưng **không nên chạy làm liveness probe trên mọi pod mỗi vài giây**.

```mermaid
sequenceDiagram
    participant SYN as Synthetic Tester
    participant P as Spring Publisher
    participant R as RabbitMQ
    participant C as Test Consumer
    participant DB as Probe Store
    SYN->>P: Request probe with unique eventId
    P->>R: Publish to dedicated test exchange
    R-->>P: Publisher confirm and no return
    R->>C: Test message delivery
    C->>DB: Record completion by eventId
    DB-->>C: COMMIT
    C-->>R: Consumer ACK
    SYN->>DB: Check completion within deadline
    DB-->>SYN: Success / timeout
```

Lưu ý:

- Test phải có **exchange/queue riêng**, không đưa probe message vào queue nghiệp vụ chứa đơn hàng thật.
- Test cần **message ID/correlation ID duy nhất**, retention/TTL có kiểm soát và cleanup.
- Publisher confirm không thay business completion; cần thêm bằng chứng từ consumer và store.
- Nếu probe path dùng **database test khác production database**, nó chỉ chứng minh đường probe tương ứng, không chứng minh mọi luồng đơn hàng.
- Không tạo synthetic traffic với tần suất cao gây queue bloat hoặc tăng cardinality metrics.
- Không chỉ ping broker từ chính node; cần kiểm tra từ **góc nhìn của client thực** qua DNS/LB/TLS/vhost/auth đúng.
- Kết quả một probe **không phải bằng chứng exactly-once**; nếu probe được gửi lại sau timeout, consumer phải idempotent.

### Các mốc trạng thái rõ ràng

| Mốc | Ý nghĩa |
| --- | --- |
| TCP connection thành công | Network path tới AMQP listener |
| AMQP authentication thành công | Client được broker chấp nhận |
| Publish method return | Chưa có bảo đảm broker đã commit/route |
| Publisher confirm ACK | Broker đã nhận trách nhiệm theo cơ chế queue |
| Mandatory return | Message không route tới queue thích hợp |
| Consumer delivery | Worker đã nhận message |
| Business COMMIT | Nghiệp vụ đã ghi kết quả bền vững |
| Consumer ACK | Broker nhận thông báo xử lý delivery hoàn tất |
| SLA result | Tất cả mốc cần thiết hoàn tất trong deadline |

Không suy ra “data lost” từ publisher confirm timeout: có thể broker đã commit rồi response confirm thất lạc. Khi retry, sử dụng cùng business event ID và áp dụng idempotency.

## 10. Giám sát Prometheus: thu thập từ **mọi node**

RabbitMQ khuyến nghị Prometheus/Grafana cho giám sát dài hạn. `rabbitmq_prometheus` là plugin cung cấp endpoint metrics, mặc định dùng TCP `15692`.

```bash
# Trên node test được cấp quyền quản trị.
rabbitmq-plugins enable rabbitmq_prometheus

# Endpoint metrics mặc định.
curl --fail --silent --show-error \
  http://rmq1.internal:15692/metrics
```

Chỉ dùng HTTP nội bộ khi mạng thực sự đã được bảo vệ; nếu cần bảo mật, bật xác thực/TLS hoặc dùng proxy theo hạ tầng. Không expose metrics/Management UI công khai.

### Vì sao phải scrape từng node?

Mỗi node xuất node-specific metrics của chính nó. Nếu Prometheus chỉ scrape `rmq1`:

- Bạn có thể không thấy memory/disk alarm hoặc tải thực của `rmq2`.
- Một node bị tách khỏi mạng có thể mất telemetry theo những cách khác nhau.
- Không thể chắc chắn metrics toàn cụm đủ dữ liệu nếu còn nodes chưa được scrape.

Cấu hình Prometheus minh họa:

```yaml
scrape_configs:
  - job_name: rabbitmq
    scrape_interval: 30s
    static_configs:
      - targets:
          - rmq1.internal:15692
          - rmq2.internal:15692
          - rmq3.internal:15692
```

Nếu dùng Kubernetes và RabbitMQ Cluster Operator, ưu tiên tích hợp ServiceMonitor/PodMonitor và cách scrape theo hướng dẫn operator. Thời gian scrape tối ưu phụ thuộc tải và độ phân giải cảnh báo, không nên chọn 1 giây một lần theo thói quen.

### Metrics aggregated và per-object

| Endpoint | Điểm mạnh | Điểm cần lưu ý |
| --- | --- | --- |
| `/metrics` | Aggregated metrics mặc định, payload ổn định và rẻ hơn | Không phải lúc nào có queue-level labels |
| `/metrics/per-object` | Chi tiết từng queue/connection/object | Có thể gây overhead lớn khi có rất nhiều objects |
| `/metrics/detailed` | Chọn families và vhosts cần quan sát | Phải chỉ định families/filters; không trả mọi thứ mặc định |

Ví dụ truy vấn chỉ những family cần thiết:

```text
GET /metrics/detailed?vhost=orders&family=queue_coarse_metrics&family=queue_consumer_count
```

Trên cluster lớn có hàng chục nghìn queues/connections, việc scrape per-object toàn bộ quá thường xuyên gây overhead đáng kể. Chỉ bật những metric đủ để trả lời vấn đề, và không đưa event ID hay raw routing key có cardinality cao thành label.

## 11. Node, cluster, queue và application metrics

### 11.1. Node metrics

- CPU/scheduler utilization, memory usage, disk available.
- Disk/memory resource alarms và connection blocking.
- File descriptors và socket usage.
- Active connections/channels, connection churn, channel exceptions.
- Erlang process counts, network throughput, TLS/connection failures.
- Restart counts và uptime; restart loop không được “bình thường hóa”.

### 11.2. Cluster metrics

- Số node expected và số node reachable/online.
- Network partition indicators và membership changes.
- Queue/stream leader changes.
- Quorum-critical nodes, số online replicas trên các queue trọng yếu.
- Metadata store availability và trạng thái quản trị khi áp dụng.
- Đồng bộ version/config/secret liên node, nhất là sau rolling upgrade.

### 11.3. Queue-level metrics

- `messages_ready`: message chờ giao.
- `messages_unacknowledged`: message đã giao, chờ ACK.
- Consumer count, deliver rate, ACK rate, redelivery rate.
- Oldest message/job age hoặc thời gian chờ nghiệp vụ.
- Quorum members, leader và queue state.
- Retry queue/DLQ depth, dead-letter rate nếu có đo.

### 11.4. Application metrics

- Published logical events, confirmed publishes, returned/nacked/in-doubt attempts.
- Listener completion rate và processing latency p50/p95/p99.
- Business COMMIT rate, end-to-end latency, oldest pending business job.
- Idempotency hits/duplicate events, retry attempts, DLQ outcomes.
- Connection recovery, channel close reasons, authentication failure.
- Downstream HTTP `429/5xx`, database pool wait và timeout.

**Broker queue metrics không thể biết mọi trạng thái nghiệp vụ.** Ví dụ RabbitMQ báo `ready=0` nhưng API báo 200 đơn hàng vẫn chưa xử lý; có thể messages đang `unacked`, đã dead-letter hoặc worker ACK sớm trước khi database commit.

## 12. Một dashboard thực dụng gồm những gì?

```mermaid
flowchart LR
    N1[Node 1 /metrics] --> P[(Prometheus)]
    N2[Node 2 /metrics] --> P
    N3[Node 3 /metrics] --> P
    APP[Java / Spring Micrometer] --> P
    PROBE[Synthetic business probe] --> P
    P --> G[Grafana dashboards]
    P --> A[Alertmanager / On-call]
```

Gợi ý bố cục dashboard:

| Hàng | Nhóm biểu đồ | Câu hỏi chính |
| --- | --- | --- |
| **1. Cluster overview** | Node count/up, partitions, alarms, leader changes | Cụm có bất thường không? |
| **2. Node resources** | Memory, disk, file descriptors, CPU, connections | Có nguy cơ flow control/saturation không? |
| **3. Critical queues** | Ready/unacked, ACK rate, consumers, online quorum members | Queue kinh doanh quan trọng có hoạt động không? |
| **4. Publish outcomes** | Confirm ACK/NACK, mandatory returns, confirm latency | Message có vào broker/queue đúng cách không? |
| **5. Processing outcomes** | Business completion latency, retry/DLQ, idempotency | Người dùng có được phục vụ không? |
| **6. Recovery** | Reconnects, restart count, quorum changes, time-to-recover | Hệ thống hồi phục ra sao? |

Một dashboard chỉ có màu xanh cho `TCP reachable`, `CPU<80%` và `disk free>20%` vẫn bỏ qua những failure mode quan trọng: mất quorum của một queue cụ thể, routing key sai hoặc worker thiếu ACK.

## 13. Tín hiệu quan trọng: ready, unacked và ACK rate

Cần đọc các metrics cùng nhau thay vì từng giá trị riêng:

| Ready | Unacked | ACK rate | Có thể gợi ý |
| --- | --- | --- | --- |
| Cao, tăng | Thấp | Thấp | Thiếu consumer, routing/consumer startup lỗi hoặc giới hạn prefetch |
| Cao, tăng | Cao | Thấp | Worker chậm hoặc downstream nghẽn |
| Thấp | Cao | Thấp | Message đang bị worker giữ nhưng chưa xử lý xong |
| Thấp | Thấp | Cao | Tải đang được xử lý tốt nếu business latency đúng |
| Thấp | Thấp | Thấp | Có thể **không có tải**; chưa đủ kết luận lỗi |
| DLQ tăng | Tùy | Tùy | Poison messages, validation bug, retry exhaustion |

`messages_ready=0` không có nghĩa không còn công việc. Nếu nhiều worker nhận message với prefetch lớn nhưng bị kẹt ở database, `messages_unacknowledged` có thể cao và application SLO bị vi phạm.

### Công thức ước lượng backlog

Với tốc độ đến `λ` (messages/giây) lớn hơn tốc độ hoàn tất `μ`, queue sẽ tăng theo xấp xỉ:

```text
backlog_growth_rate ≈ max(0, incoming_rate - successful_ack_rate)
```

Đây là ước lượng thô; phải phân biệt requeue/redelivery, consumer ACK và business completion. Có thể ACK nhanh nhưng business thất bại nếu listener xử lý không đúng ranh giới.

Một mục tiêu SLO hữu ích hơn số lượng message tuyệt đối là **thời gian chờ của event cũ nhất** hoặc **p99 end-to-end latency**, vì 10.000 jobs chờ với service xử lý 100.000 jobs/giây khác rất nhiều 10.000 jobs chờ với 10 jobs/giây.

## 14. Quorum queue health và kế hoạch rolling maintenance

Trong cụm có quorum queue, không nên restart node chỉ dựa vào việc “load balancer báo 503”.

Ví dụ cluster ba node, một queue có ba replicas:

| Trạng thái | Majority | Hành động vận hành |
| --- | --- | --- |
| 3/3 online | 2 | Có thể lên kế hoạch rolling restart, vẫn cần kiểm tra node critical |
| 2/3 online | 2 | Đã mất một dự phòng; **tránh** restart thêm một member |
| 1/3 online | 2 | Queue không có quorum; ưu tiên phục hồi member/dữ liệu |
| 2/3 online nhưng network partition | 2 | Phân tích phía majority, tránh thao tác làm mất thêm node |

Không có node nào được tự động “cứ hỏng health check là kill” nếu node đó đang giúp cụm giữ majority.

Với RabbitMQ Kubernetes Operator có hỗ trợ quorum status, trường `status.quorumStatus` của `RabbitmqCluster` giúp biết nodes nào là **quorum-critical** cho bảo trì. Dữ liệu này phục vụ quyết định shutdown, không phải SLA của queue; đối chiếu thêm metrics, queue status và client behavior.

### Vấn đề startup deadlock trên Kubernetes

Một readiness probe quá nghiêm (đòi **mọi node lên đủ, mọi quorum queue khỏe**) có thể cản trở StatefulSet rolling start. Một số metadata-store configurations, ví dụ Khepri khi dùng, cần majority nodes để hoàn tất startup. Nếu orchestrator chờ pod đầu tiên pass readiness **trước** khi tạo pod tiếp theo, quá trình có thể kẹt vì thiếu các peer mà readiness đang yêu cầu.

RabbitMQ khuyến nghị không cấu hình một probe đòi đầy đủ cluster health theo cách làm khóa vòng khởi động. Giữ probe nhẹ, điều chỉnh pod management/upgrade strategy theo tài liệu operator và chuyển **cluster-level health checks** sang monitoring/alerting riêng.

## 15. Kubernetes: ví dụ readiness nhẹ, không restart vì peer hỏng

Một fragment Pod/StatefulSet minh họa:

```yaml
spec:
  containers:
    - name: rabbitmq
      image: rabbitmq:4-management
      ports:
        - name: amqp
          containerPort: 5672
      readinessProbe:
        tcpSocket:
          port: amqp
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
      # Không tự thêm livenessProbe chạy kiểm tra cluster sâu.
      # Với RabbitMQ Cluster Operator, ưu tiên probe/operator defaults.
```

Đây là **mảnh cấu hình học thuật**, không đủ để triển khai một cluster: còn cần StatefulSet/operator, persistent storage, peer discovery, secrets, pod topology, resource requests/limits, network policies và quorum-safe rollout.

Tại sao có thể chọn TCP readiness ở đây?

- Nó có overhead thấp, ít tạo false positive trong quá trình startup/upgrade.
- Nó không phụ thuộc peers, nên tránh giữ một pod ở trạng thái không ready chỉ vì node khác chưa xuất hiện.
- Nó cho orchestrator biết listener đã nhận TCP, phù hợp một tín hiệu điều phối **có giới hạn**.
- Việc **TCP pass không được dùng làm chứng cứ queue/SLO đã khỏe**, vì hệ thống monitoring riêng theo dõi điều đó.

### Không restart vì memory alarm

Một memory alarm có thể xuất hiện do spike workload. Nếu liveness probe chạy `check_local_alarms` và thất bại, Kubernetes có thể restart broker; restart có thể tăng downtime, tạo leader failover, consumer redeliveries và thậm chí phá quorum khi nhiều pods cùng bị restart. Đó là cơ chế **phản tác dụng**.

Alert memory/disk alarm cho người vận hành, giới hạn producer/admission, kiểm tra connection churn/prefetch/backlog và điều chỉnh capacity; không biến mọi áp lực tài nguyên thành lý do kill node.

## 16. HTTP health endpoint “ready-to-serve-clients” dùng lúc nào?

`GET /api/health/checks/ready-to-serve-clients` có ý nghĩa ở **mức node**. Theo API RabbitMQ, nó kết hợp các điều kiện như:

- Node đang **in service**.
- Có ít nhất AMQP hoặc AMQPS protocol listener phù hợp.
- Số connection chưa vượt giới hạn node tương ứng.

Điều đó hữu ích khi muốn biết một node đã đủ điều kiện tiếp nhận client connection hay chưa, nhất là trong các kịch bản quản trị. Nhưng check này **không gọi thử publish, không đo exchange routing và không bảo đảm quorum của mọi queue**.

**Không nên suy luận:** HTTP 200 từ endpoint này = mọi message business được xử lý trong SLA.

Nếu Management plugin không chạy hoặc API bị chặn bởi firewall/credential, endpoint có thể không truy cập dù AMQP data plane vẫn hoạt động. Khi chọn endpoint làm monitoring, phân biệt **lỗi collector/management plane** với **lỗi messaging plane**.

## 17. Cảnh báo có thể hành động, không tạo alert storm

Một bộ alert hữu ích có **ownership, thời gian duy trì và runbook**. Tránh đánh động đội trực chỉ vì giá trị dao động một lần.

| Alert | Điều kiện gợi ý | Hành động ban đầu |
| --- | --- | --- |
| **RabbitMQ metrics target down** | Một node `up=0` liên tục vượt ngưỡng | Xác minh node, network, exporter, maintenance |
| **Cluster member missing** | Số reachable nodes thấp hơn expected | Xem cluster status, partitions, node logs |
| **Quorum queue unavailable** | Queue critical thiếu majority/leader | Không restart thêm member; phục hồi quorum |
| **Node quorum-critical during maintenance** | Shutdown node sẽ mất quorum | Hoãn rollout/eviction, khôi phục replicas |
| **Resource alarm** | Memory/disk alarm kéo dài | Giảm tải và điều tra capacity/flow control |
| **Confirm timeouts/NACKs/returns** | Tỷ lệ vượt baseline/SLO | Điều tra route, quorum, disk/network |
| **No consumer on critical queue** | Consumer count 0 ngoài maintenance | Kiểm tra listener app, credentials, deployments |
| **Backlog age SLO breach** | Oldest pending job quá hạn | Kiểm tra throughput và bottleneck downstream |
| **Unacked high / ACK rate low** | Nhiều deliveries chưa hoàn tất kéo dài | Điều tra worker, DB pool, prefetch, poison messages |
| **DLQ growth** | Message lỗi tăng và chưa được xử lý | Phân loại lỗi, dừng retry storm |
| **Synthetic E2E fail** | Nhiều lần probe thất bại trong deadline | Xác minh producer, broker, consumer và data store |

### Ví dụ Prometheus rule cho telemetry availability

```yaml
groups:
  - name: rabbitmq-observability
    rules:
      - alert: RabbitMQMetricsEndpointDown
        expr: up{job="rabbitmq"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape a RabbitMQ target"
          description: "Inspect node reachability, exporter and cluster state."
```

Đây là **alert chỉ xác nhận không scrape được target**, **không được đặt tên “QuorumQueueUnavailable”**. Tên metric chính xác của queue/alarms phụ thuộc RabbitMQ version, Prometheus endpoint families và cấu hình labels; phải đối chiếu output `/metrics` hoặc `/metrics/detailed` thực tế trước khi viết alert expressions.

### Khi nào alert phải nghiêm trọng?

Dựa trên tác động tới người dùng:

- Queue `payments.events.q` mất quorum trong giờ thanh toán → có thể là incident nghiêm trọng.
- Một node Prometheus target down trong cửa sổ bảo trì đã được phê duyệt, nhưng queue vẫn phục vụ → mức thấp hơn.
- Queue `email.notifications.q` backlog tăng nhưng SLA 24 giờ vẫn đủ → cần theo dõi, chưa chắc phải đánh thức on-call ngay.

Đặt ngưỡng từ **SLO và capacity**, không từ một con số copy từ môi trường khác.

## 18. Java/Spring AMQP: quan sát đường gửi thay vì chỉ “đã gọi send”

Một ứng dụng Java có thể gọi `RabbitTemplate.convertAndSend` và method return, nhưng broker chưa xác nhận đã nhận message. Muốn đo publish reliability, dùng correlated publisher confirms và mandatory returns.

Ví dụ Spring Boot:

```yaml
spring:
  rabbitmq:
    addresses: rmq1.internal:5672,rmq2.internal:5672,rmq3.internal:5672
    virtual-host: orders
    username: orders_service
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 3
```

Đây là cấu hình minh họa cho môi trường test có kết nối AMQP plaintext trong mạng bảo vệ; production cần sử dụng AMQPS/TLS và secret injection phù hợp. Các flags confirms/returns **không tự ghi metric** nếu ứng dụng không quan sát callbacks/futures.

### Ví dụ publisher phân loại kết quả

```java
package com.example.orders.messaging;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public enum Outcome {
        CONFIRMED_ROUTED, NACKED, RETURNED, IN_DOUBT
    }

    public Outcome publish(String eventId, String payload)
            throws InterruptedException {

        CorrelationData attempt =
                new CorrelationData(eventId + ":" + UUID.randomUUID());

        try {
            rabbitTemplate.convertAndSend(
                    "orders.events", "orders.created", payload,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    attempt);

            CorrelationData.Confirm confirm =
                    attempt.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACKED;
            }
            if (attempt.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return Outcome.CONFIRMED_ROUTED;
        } catch (TimeoutException | java.util.concurrent.ExecutionException
                 | org.springframework.amqp.AmqpException ex) {
            // Không được kết luận message đã mất.
            return Outcome.IN_DOUBT;
        }
    }
}
```

Giải thích:

- `eventId` là ID nghiệp vụ **giữ nguyên qua retry**; `CorrelationData` nhận ID riêng cho mỗi publish attempt.
- `getFuture()` trả publisher confirm khi connection factory được cấu hình correlated confirms.
- `getReturned()` giúp phát hiện unroutable mandatory publish khi returns bật, nhưng điều này cần template/connection factory đúng và topology phù hợp.
- `IN_DOUBT` nghĩa là **không biết broker đã commit hay chưa**, không phải mất chắc chắn.
- Trong production, ledger/outbox phải lưu event trước khi publish để có thể retry và đối soát; ví dụ chỉ minh họa classification.
- Nếu publish throughput cao, dùng async futures/callbacks và bounded in-flight thay vì block từng message.

Ngay cả khi publisher returns và confirms đều tốt, consumer có thể đang kẹt. Vì vậy cần đo **consume success** và **business commit** riêng.

## 19. Consumer health: ACK là dấu hiệu, không phải toàn bộ kết quả

Ví dụ listener Spring:

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    private final OrderService orderService;

    public OrderCreatedListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.created.q")
    public void onOrderCreated(String eventId) {
        // Service phải commit trạng thái/idempotency trong database.
        orderService.processOnce(eventId);

        // Với Spring AUTO ACK: container ACK khi method hoàn tất thành công.
    }
}
```

Các điểm cần giám sát:

1. Listener invocation rate.
2. Processing duration p95/p99.
3. Success/failure count và exception cause.
4. Database transaction commit count.
5. Redelivery và duplicate business IDs.
6. Consumer ACK rate, messages unacked và retry/DLQ depth.
7. Downstream dependency latency, pool exhaustion, `429/5xx`.

**Không nuốt exception rồi return thành công** khi nghiệp vụ thực ra thất bại: với `AcknowledgeMode.AUTO`, container có thể ACK delivery. Một consumer có thể tạo cảm giác queue “khỏe” vì ACK rate cao nhưng mọi event đã bị đánh dấu thành công sai.

`AcknowledgeMode.AUTO` của Spring **khác** broker `autoAck=true`. Nó ACK sau khi listener sync hoàn tất; nếu đưa công việc vào executor rồi return, ACK có thể đến sớm. Với async processing, phải thiết kế completion/ACK phù hợp.

## 20. Actuator health của Spring Boot không phải cluster health

Spring Boot Actuator có thể cung cấp Rabbit health contributor khi AMQP và Actuator được cấu hình. Nó thường kiểm tra khả năng kết nối/tương tác nhất định với RabbitMQ từ ứng dụng; **không chứng minh** mọi quorum queue còn majority hoặc mọi message trong workflow hoàn tất.

Một cấu hình app health groups minh họa:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,rabbit
```

**Cẩn thận:** đưa `rabbit` vào readiness của **mọi ứng dụng** có thể khiến các pods của dịch vụ đồng loạt NotReady khi broker gặp trục trặc ngắn, từ đó làm cascade HTTP availability. Với ứng dụng có chức năng chỉ đọc không cần RabbitMQ, cách này có thể quá nghiêm. Quyết định phải theo **chức năng thực sự phụ thuộc** và thiết kế degradations.

- Không đưa RabbitMQ phụ thuộc từ xa vào **liveness** chỉ để restart app khi broker lỗi.
- Nếu dùng readiness Rabbit, cần định nghĩa rõ những HTTP endpoints nào vẫn có thể phục vụ khi broker mất.
- Theo dõi connection recovery và publisher confirms riêng.
- Để biết cluster/quorum health, dùng monitoring của RabbitMQ; Actuator Rabbit chỉ là tín hiệu **từ góc nhìn của client**.

### Có nên viết custom HealthIndicator chạm queue mỗi lần gọi?

Có thể, nhưng không phải lựa chọn mặc định tốt. Một chỉ thị health endpoint bị Kubernetes hoặc LB gọi liên tục có thể tạo thêm AMQP channels/operations trên broker đang tải. Nếu custom HealthIndicator kiểm tra passive declare một queue, nó chỉ chứng minh queue hiện tồn tại/được truy cập qua connection tại thời điểm đó, **không phải end-to-end success**.

Nếu cần dependency-specific readiness, nên cache kết quả trong khoảng ngắn, có timeout, giới hạn tần suất và đo riêng slow broker calls. Đưa các phép kiểm tra sâu tới periodic synthetic monitoring riêng thay vì liveness.

## 21. Ma trận sự cố: cùng “TCP OPEN” nhưng nguyên nhân khác nhau

| Triệu chứng | TCP | Broker node | Queue/business | Chẩn đoán đầu tiên |
| --- | --- | --- | --- | --- |
| AMQP process vừa khởi động | Có thể mở | Chưa hoàn tất startup | Chưa xử lý | Startup logs, readiness lifecycle |
| Resource alarm | OPEN | Node chạy nhưng flow control | Confirms chậm, backlog tăng | `alarms`, memory/disk, connection blocking |
| Mất quorum một queue | OPEN | Nodes có thể chạy | Queue đó không tiến hành bình thường | `quorum_status` và majority |
| Network partition | OPEN nhiều node | Góc nhìn cluster khác nhau | Một số queue không khả dụng | Cluster status mọi phía, logs |
| Queue không có consumer | OPEN | Khỏe | Ready tăng, ACK rate thấp | Consumer count, listener rollout |
| Consumer kẹt ở DB | OPEN | Khỏe | Unacked tăng, latency cao | DB pool, thread dumps, unacked |
| Binding bị xóa | OPEN | Khỏe | Publish có thể unroutable | Mandatory return, topology diff |
| App thiếu permission | OPEN | Khỏe | AMQP `ACCESS_REFUSED` | AuthN/authZ, vhost permissions |
| TLS certificate sai | OPEN | Listener có thể chạy | Client TLS handshake fail | CA/SAN/expiry và endpoint |
| DLQ không route được | OPEN | Khỏe | Retry failures biến mất/không vào DLQ | DLX/binding/recoverer/policy |
| Leader vừa chuyển | OPEN | Recovery đang diễn ra | Confirm timeout ngắn hạn | Leader state, reconnect timeline |
| Monitoring plugin down | AMQP có thể OPEN | Data plane có thể khỏe | Business có thể vẫn chạy | Phân biệt exporter/management vs broker |
| Client chỉ kết nối 1 node | OPEN node còn lại | Cluster có thể khỏe | App không reconnect | Connection factory endpoints, DNS/LB |

Ma trận cho thấy **không thể dùng một TCP check để quyết định remediation**, nhất là khi hành động sai có thể restart chính node đang giữ quorum.

## 22. Runbook xử lý cảnh báo “RabbitMQ not healthy”

### Bước 1 — Xác định phạm vi và mức ảnh hưởng

- Một node, toàn cluster, một vhost, một queue hay một application?
- Producer bị lỗi publish hay consumer xử lý chậm?
- Có message confirmed bị thiếu đối soát, hay chỉ các publish attempts `IN_DOUBT`?
- Người dùng có thấy latency/error tăng không? SLO nào đang bị vi phạm?
- Có deploy, credential rotation, TLS change hoặc network policy change gần đây không?

### Bước 2 — Kiểm tra monitoring không đánh lừa

- Prometheus có scrape đủ nodes không? `up=0` là exporter down hay node down?
- Timestamps có mới không? Dashboard có đang hiển thị metric stale?
- Management HTTP API có authentication/TLS lỗi riêng không?
- LB health check đang đo TCP, HTTP, AMQP hay business path?

### Bước 3 — Chẩn đoán node và cluster

```bash
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -q alarms
rabbitmqctl cluster_status
rabbitmq-diagnostics -q check_virtual_hosts

# Chỉ kiểm tra đúng quorum queue liên quan tới incident.
rabbitmq-queues quorum_status -p /orders orders.created.q
```

Đọc logs ở các nodes và ứng dụng. Nếu cluster có partition hoặc mất quorum, **không restart hàng loạt**; ưu tiên khôi phục mạng/replica đang thiếu và bảo vệ remaining majority.

### Bước 4 — Chẩn đoán message flow

- Producer confirmations và returns có tăng lỗi?
- Queue `ready`/`unacked` thay đổi ra sao?
- Consumer count, ACK rate, redelivery, retry và DLQ?
- Database pool hoặc downstream HTTP đang nghẽn?
- Có message vừa bị TTL/overflow/delivery-limit loại theo policy không?

### Bước 5 — Khôi phục và đối soát

1. Chọn hành động có tác động nhỏ nhất phù hợp nguyên nhân.
2. Ghi lại timeline, leader/quorum state trước và sau thay đổi.
3. Khôi phục networking/credentials/storage hoặc worker/downstream.
4. Với publish `IN_DOUBT`, retry cùng business event ID qua outbox và consumer idempotent.
5. Đối soát confirmed IDs với queue/DLQ hoặc business state.
6. Chỉ đóng incident khi các chỉ số SLO thực tế đã phục hồi, không chỉ khi port lại mở.

**Không tự dùng `reset`, `forget_cluster_node`, xóa queue hay PVC** chỉ để health check chuyển xanh. Các thao tác này có thể làm mất metadata/replicas/message data và không phải là cách xử lý thông thường cho một sự cố monitoring.

## 23. Kịch bản kiểm thử: chứng minh giới hạn của TCP check

Tất cả fault injection phải chạy trên **cluster test được phép**, không làm gián đoạn production hay môi trường dùng chung.

### Test A — Node khỏe nhưng consumer ngừng

1. Dựng broker test và một queue dành riêng cho test.
2. Dừng application consumer, giữ broker hoạt động.
3. Xác minh TCP 5672 vẫn OPEN, AMQP connection từ publisher vẫn được chấp nhận.
4. Publish 100 events hợp lệ với IDs, thu thập publisher confirms.
5. Kiểm tra `messages_ready` tăng, consumer count về 0, business commit rate bằng 0.
6. Khởi động consumer; kiểm tra backlog được xử lý, ACK rate tăng và idempotency giữ đúng.

**Kết luận:** TCP UP không chứng minh event được xử lý.

### Test B — Binding sai

1. Trên topology test riêng, xóa/sửa một binding.
2. Giữ exchange và listener đang chạy, kiểm tra TCP và AMQP login vẫn pass.
3. Publish với mandatory returns bật.
4. Quan sát returned message dù có thể có publisher confirm ACK.
5. Sửa binding và kiểm tra publish/consume lại.

**Kết luận:** xác nhận broker nhận publish khác xác nhận message đã route tới queue.

### Test C — Mất leader của quorum queue

1. Dựng cluster có ba nodes và queue quorum **ba online members**.
2. Xác định leader thật qua `quorum_status`.
3. Publish messages với correlated confirms và lưu ledger.
4. Kill leader trong lab; quan sát TCP node khác vẫn mở.
5. Đo leader election, confirm timeout, consumer reconnect và thời gian phục hồi.
6. Khôi phục node, đối soát mọi event IDs đã confirm và xử lý duplicate an toàn.

**Kết luận:** cần kết hợp queue quorum, confirm và consumer metrics; một TCP check không thấy được các trạng thái chuyển tiếp.

### Test D — Mất đa số queue replicas

1. Đưa cluster về trạng thái đủ ba replicas.
2. Cố ý dừng hai members (giữ data volumes).
3. Xác minh node còn lại có thể vẫn chạy/có AMQP listener nhưng queue mất majority.
4. Thử publish có timeout, ghi kết quả `IN_DOUBT` thay vì “lost”.
5. Khôi phục member với storage cũ, chờ queue đạt quorum rồi đối soát.

**Kết luận:** broker process alive không đồng nghĩa queue có khả năng commit.

### Test E — Memory/disk alarm

1. Dùng môi trường lab có giới hạn tài nguyên được kiểm soát, **không ép broker production cạn disk**.
2. Tạo điều kiện alarm phù hợp hoặc dùng test infrastructure giả lập có kiểm soát.
3. So sánh TCP readiness, `check_local_alarms`, publisher confirm latency và flow control.
4. Xóa điều kiện alarm, xác nhận việc xử lý tiếp tục.
5. Không để liveness tự restart node trong suốt phép thử.

**Kết luận:** alarm là tín hiệu vận hành cần xử lý đúng nguyên nhân, không phải chỉ số đếm port.

### Test F — Synthetic end-to-end

1. Tạo test exchange/queue riêng, consumer probe và business-probe store.
2. Gửi event ID duy nhất, thu publisher confirm và kiểm tra no-return.
3. Đợi consumer commit theo bounded deadline.
4. Đo round-trip p95/p99; tạo lỗi downstream DB của probe rồi kiểm tra phát hiện.
5. Giới hạn tần suất và cleanup, không để test queue gây tồn đọng.

**Kết luận:** một probe ngoài cụm có thể kiểm chứng đường đi cụ thể, nhưng chỉ đúng với scope/workload nó mô phỏng.

### Tiêu chí đạt

- Người học chỉ ra được ít nhất ba trạng thái TCP UP nhưng messaging flow lỗi.
- Không dùng quorum-critical check làm liveness restart trigger.
- Có dashboard scrape **mọi node** và quan sát queue/business metrics.
- Có kịch bản publisher confirm timeout/returns và consumer ACK khác nhau.
- Phân biệt availability, durability và business correctness.
- Incident runbook ưu tiên phục hồi quorum và đối soát event IDs hơn khởi động lại bừa bãi.

## 24. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Gọi TCP `5672` pass là “cluster healthy” | Bỏ qua quorum, alarms, consumer stall | Monitoring nhiều lớp |
| Chạy phép kiểm tra sâu mọi giây làm liveness | Probe overhead, false positives, restart storm | Liveness nhẹ hoặc theo operator defaults |
| Đưa `node-is-quorum-critical` vào liveness | Restart node đang giữ quorum quan trọng | Chỉ dùng để hỗ trợ bảo trì an toàn |
| Dùng readiness bắt buộc toàn cluster up | Có thể gây startup deadlock | Readiness node nhẹ, cluster alert riêng |
| Scrape Prometheus một node | Thiếu telemetry nodes còn lại | Scrape mọi node |
| Dùng `/metrics/per-object` quá thường xuyên ở cluster lớn | Overhead và cardinality lớn | Aggregated/detailed endpoints |
| Thấy `messages_ready=0` nên kết luận mọi job xong | Có thể unacked/DLQ/discard | Đối soát ACK, DLQ, business ledger |
| Nghĩ ACK rate cao là business thành công | Listener có thể ACK sớm hoặc nuốt lỗi | Đo DB COMMIT và idempotency |
| Nghĩ publisher confirm là consumer ACK | Đánh giá sai SLO | Phân biệt publish và processing milestones |
| Coi timeout confirm là dữ liệu chắc chắn mất | Có thể broker đã commit | `IN_DOUBT` và retry cùng event ID |
| Check `cluster_status` là đủ cho quorum queues | Không thấy queue-specific replica availability | `quorum_status` cho critical queues |
| Dùng HTTP API 503 là data plane chắc chắn down | Có thể Management API hoặc quorum-critical check | Hiểu semantics từng endpoint |
| Không theo dõi backlog age | Queue size nhỏ nhưng job cũ vẫn kẹt | SLO theo tuổi và latency |
| Alert mọi spike trong một lần scrape | Alert fatigue | Baseline, `for` window và severity |
| Monitoring không có business metric | Broker xanh nhưng đơn hàng trễ | Micrometer/SLO instrumentation |
| Synthetic probe dùng queue production | Gây traffic giả, side effects | Queue và consumer probe riêng |
| Restart nhiều nodes khi 2/3 quorum còn sống | Có nguy cơ mất majority | Bảo vệ quorum, từng bước một |
| Lộ Management/Prometheus ports công khai | Lộ metadata hoặc quyền quản trị | TLS, auth, network ACL |
| Thay đổi topology ngay giữa incident không ghi audit | Rủi ro route sai/mất message | Change control và reconciliation |

## 25. Câu hỏi tự kiểm tra

1. TCP `5672` thành công chứng minh điều gì, và không chứng minh điều gì?
2. AMQP login thành công có bảo đảm quorum queue `orders.created.q` writable không?
3. `rabbitmq-diagnostics ping` khác `check_running` và `check_local_alarms` như thế nào?
4. Vì sao không nên dùng health check sâu làm Kubernetes liveness mỗi vài giây?
5. RabbitMQ Cluster Operator có thể dùng loại readiness probe nào và vì sao?
6. `ready-to-serve-clients` kiểm tra điều kiện gì? Nó có gửi thử message không?
7. `node-is-quorum-critical` báo 503 có nhất thiết nghĩa node bị lỗi không?
8. Cluster ba node có luôn đồng nghĩa mọi queue đều có ba replicas không?
9. Vì sao chỉ nhìn `cluster_status` không đủ để chứng minh queue còn majority?
10. Với quorum queue ba replicas, mất một và mất hai members khác nhau thế nào?
11. Vì sao phải scrape Prometheus từ từng RabbitMQ node?
12. Khi nào nên dùng `/metrics/detailed` thay cho `/metrics/per-object`?
13. Phân biệt `messages_ready` và `messages_unacknowledged`.
14. Khi `unacked` cao mà ACK rate thấp, cần xem điều gì ở worker/downstream?
15. Publisher confirm ACK và mandatory return có thể cùng xuất hiện cho một publish không?
16. RabbitMQ confirm timeout có chứng minh message đã mất không?
17. Vì sao business COMMIT và consumer ACK là hai mốc khác nhau?
18. Dùng Actuator Rabbit health làm liveness của Spring Boot có rủi ro gì?
19. Tại sao synthetic end-to-end check cần queue riêng và giới hạn tần suất?
20. Cảnh báo node metrics target down có chứng minh mọi business queue ngừng hoạt động không?
21. Một readiness quá nghiêm có thể gây deadlock khi cluster metadata cần majority ra sao?
22. Khi một quorum queue đã giảm còn 2/3 online replicas, vì sao phải hoãn restart member tiếp theo?
23. Những nguồn bằng chứng nào cần trong post-incident report?
24. Làm sao biết dashboard “UP” phản ánh đúng SLO của người dùng?

## 26. Ghi nhớ

**Một cổng TCP mở chỉ chứng minh kết nối tới listener ở mức mạng.** Nó không chứng minh RabbitMQ đã sẵn sàng phục vụ mọi request, cluster có đủ members, queue có leader và quorum, producer nhận confirm, consumer ACK sau business COMMIT hay workflow đạt SLO.

Cần **tách probe điều phối khỏi giám sát sức khỏe thực**: Kubernetes readiness/liveness nên nhẹ, tránh restart storm và startup deadlock; Prometheus/Grafana scrape mọi RabbitMQ nodes, kết hợp CLI/HTTP health checks, quorum status theo từng queue, metrics ready/unacked/ACK/retry/DLQ, publisher outcomes và business latency. `node-is-quorum-critical` là tín hiệu **bảo trì an toàn**, không phải liveness.

Trong ứng dụng Java/Spring AMQP, đừng coi `convertAndSend` return là message đã an toàn hoặc coi ACK là xử lý đúng một lần. Dùng correlated publisher confirms, mandatory returns, consumer acknowledgements, idempotent business handlers và ledger để đối soát sau sự cố. Một hệ thống “khỏe” phải được định nghĩa theo **chức năng, phạm vi và SLO**, chứ không phải một ô trạng thái màu xanh.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ Kubernetes Cluster Operator — Quorum Status Monitoring](https://www.rabbitmq.com/kubernetes/operator/quorum-status)
- [Spring Boot — Production-ready Actuator Health](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
