# Hoàn thiện tài liệu topology, ma trận sự cố và hướng dẫn vận hành RabbitMQ

## Mục tiêu bài thực hành tổng hợp

Một hệ thống RabbitMQ chỉ thật sự sẵn sàng bàn giao khi người vận hành khác có thể trả lời được: *message đi từ đâu tới đâu, ai chịu trách nhiệm từng tài nguyên, lỗi nào cần xử lý trước, thao tác nào an toàn và làm sao chứng minh hệ thống đã phục hồi?* Một sơ đồ exchange/queue đẹp nhưng không thể dùng để trực ca, hoặc một runbook chỉ ghi “restart RabbitMQ khi lỗi” đều chưa đạt yêu cầu.

Trong bài thuộc chương **Thực hành tổng hợp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, bạn sẽ hoàn thiện bộ tài liệu **as-built** cho một dịch vụ xử lý đơn hàng bất đồng bộ bằng Java/Spring AMQP. Bài sử dụng đầy đủ các kiến thức đã học: exchange, queue, binding, routing, publisher confirms, consumer acknowledgement, idempotency, retry/DLX, quorum queues, performance/capacity, observability, bảo mật, cluster và bảo trì.

**Sản phẩm cần hoàn thành là một bộ hồ sơ vận hành có thể kiểm chứng**, gồm:

1. **Topology dossier:** sơ đồ message flow, bảng tài nguyên, vhost/ACL, queue type/replicas, DLX/DLQ, owner và nguồn cấu hình.
2. **Operational contract:** ý nghĩa ACK/confirm, điều kiện xử lý thành công, retry, DLQ, replay, ordering, SLO và giới hạn tài nguyên.
3. **Incident matrix:** triệu chứng → nguyên nhân khả dĩ → kiểm tra nhanh → giảm thiểu → điều kiện escalation/rollback.
4. **Runbooks:** lệnh **read-only** để chẩn đoán, trình tự thay đổi an toàn, khôi phục publisher/consumer, mất quorum, alarms và DLQ.
5. **Validation pack:** test kịch bản lỗi trong staging, số liệu/bằng chứng PASS/FAIL, người xác nhận và checklist bàn giao.

> **Phạm vi:** Kịch bản là **giả định có chủ đích**, không mô tả hạ tầng thực của tổ chức nào. Tên cụm, queue, endpoint, ngưỡng SLO và thành viên đội trực là ví dụ cần được thay bằng thông tin thực tế. Không thực hiện lệnh xóa/purge, reset cluster hoặc force-delete để hoàn tất bài. Nội dung tham chiếu RabbitMQ 4.x; tính năng có khác biệt theo phiên bản phải kiểm tra tài liệu và cấu hình runtime trước khi đưa vào production.

### Cách sử dụng bài học

Bạn có thể viết bộ hồ sơ trong một Markdown, wiki hoặc repository được quản lý bằng Git. Trong bài này, mọi biểu mẫu nằm **ngay trong tài liệu** để người học sao chép sang kho tài liệu của dự án. Không cần tạo file mới hay chạy thay đổi trên broker thật chỉ để học.

Các khối có tiền tố **MẪU** là dữ liệu minh họa; mục có nhãn **CẦN ĐIỀN** phải được hoàn thiện bằng quan sát từ staging/production. Mỗi thay đổi hạ tầng thực phải có owner, quyền truy cập, maintenance window và change ticket.

## 1. Bối cảnh của hệ thống mẫu

### 1.1. Yêu cầu nghiệp vụ

Dịch vụ **Order Processing** nhận sự kiện `order.created` từ ứng dụng API, đưa vào RabbitMQ và xử lý ở một nhóm workers:

- Java/Spring publisher phát một sự kiện sau khi transaction tạo đơn hàng được commit.
- Transactional outbox lưu sự kiện để có thể retry nếu broker mất kết nối hoặc confirm chưa rõ.
- Exchange loại **topic**, durable; chỉ route các sự kiện `order.created` tới một **quorum work queue**.
- Ba consumer instances cùng nhận việc trên **một** queue; mỗi consumer manual ACK sau DB commit.
- Xử lý lỗi tạm thời theo retry có giới hạn, không NACK-requeue vô hạn.
- Message không thể xử lý được đưa vào **DLQ** có owner, lịch triage và đường replay có kiểm soát.
- Cluster RabbitMQ gồm ba nodes; quorum queue có ba members phân bố trên ba nodes.
- API/worker dùng AMQPS/TLS và quyền tối thiểu; metrics của broker và ứng dụng được thu thập.
- Hệ thống tiếp tục an toàn dữ liệu khi một node tạm thời không khả dụng, nhưng tail latency có thể tăng khi leader election/recovery.

### 1.2. Ví dụ thông số đầu vào cần thu thập

| Thuộc tính | Giá trị **giả định** | Cần xác minh ở dự án thật |
| --- | --- | --- |
| Cluster | `rmq-orders-prod`, 3 nodes | Node names, zone, version, Operator/VM |
| Virtual host | `orders-prod` | Endpoint/vhost thực |
| Producer | `orders-api`, 6 instances | Owner, build, endpoints, outbox |
| Consumer | `orders-worker`, 3 instances | Concurrency, ACK mode, DB dependencies |
| Event | `order.created`, JSON schema v2 | Contract/schema registry và version |
| Arrival rate | Trung bình 300 msg/s, peak 800 msg/s | p95/p99 burst và fan-out |
| Payload size | p95 2 KiB | Body và headers thực |
| Quorum replicas | 3, một member/node | `quorum_status` live |
| Consumer prefetch | 10/consumer | Per-consumer settings, latency/heap |
| Downstream | Orders DB, inventory API | Owner và timeout |
| Max consumer outage | 20 phút | Bài toán retention/backlog |
| DLQ | `orders.created.dlq` | Triaging/replay owner |
| SLO xử lý | p95 event-to-commit ≤ 10 s ở tải thường | Dữ liệu/SLO phê duyệt |
| Publisher confirmation | p95 ≤ 200 ms ở steady state | Thử nghiệm với persistence/quorum |
| RTO/RPO | Đội vận hành tự phê duyệt theo nghiệp vụ | Không suy RTO/RPO chỉ từ 3 replicas |

**Không dùng các ngưỡng trên làm tiêu chuẩn RabbitMQ mặc định.** Đây là tiêu chí bài tập để thực hành quy trình xác nhận với dữ liệu và SLO của riêng hệ thống.

## 2. Tạo bộ hồ sơ và quy tắc cập nhật

Một cấu trúc tài liệu khuyến nghị:

```text
rabbitmq-operations/
├── 00-service-readme.md            # Bản đồ tìm mọi thứ trong 60 giây
├── 01-topology-as-built.md         # Luồng dữ liệu và inventory
├── 02-contracts-and-slos.md        # Reliability, ordering, retry, limits
├── 03-incident-matrix.md           # Severity, symptoms, owner
├── 04-runbooks.md                  # Triage, recovery, change, rollback
├── 05-game-days.md                 # Thí nghiệm và bằng chứng
└── evidence/                      # Snapshots đã lọc secrets
```

Đây là **mẫu cách tổ chức** cho dự án thực; không phải chỉ dẫn worker tạo thêm files trong module. Nếu tổ chức dùng một wiki page, giữ các mục trên dưới dạng headings. Mỗi bảng/mệnh lệnh phải trỏ tới **nguồn sự thật** và cách xác nhận nó còn đúng.

### 2.1. Mẫu metadata cho mọi runbook

```yaml
# MẪU TÀI LIỆU — thay bằng thông tin thật, không phải rabbitmq.conf
document_id: RMQ-ORDERS-OPS-001
title: Order Processing RabbitMQ - Topology and Runbook
environment: production
cluster: rmq-orders-prod
vhost: orders-prod
document_owner: team-orders-platform
incident_commander_group: oncall-messaging
service_owner: team-orders
data_owner: team-orders
reviewed_at: "2026-11-28"
next_review_due: "<ngày theo quy định nội bộ>"
last_verified_against_broker: "<timestamp UTC>"
rabbitmq_version: "<major.minor.patch>"
java_client_or_spring_amqp_version: "<version>"
change_ticket: "<link ticket>"
dashboard: "<internal URL>"
alert_channel: "<internal channel>"
runbook_revision: "v1.0"
```

**Không ghi** password, cookie Erlang, certificate private key, tokens, URI chứa credential hoặc dữ liệu khách hàng vào tài liệu; chỉ lưu **tham chiếu đến secret manager và vị trí truy cập được cấp quyền**.

### 2.2. Tiêu chí một tài liệu có thể sử dụng được

Mỗi thao tác trong runbook nên ghi:

- **Điều kiện kích hoạt**: metric/alert/log/incident nào khiến runbook được mở?
- **Quyền và phạm vi**: cluster, node, vhost, queue và vai trò cần thiết.
- **Preflight**: chỉ số và lệnh read-only cần PASS trước khi tác động.
- **Thao tác**: ai thực hiện, tác động gì, có gián đoạn không?
- **Điều kiện dừng**: lúc nào không tiếp tục, khi nào gọi incident commander?
- **Verify**: đo gì để chứng minh phục hồi, và trong bao lâu?
- **Rollback/recovery**: quay về trạng thái nào; trường hợp không thể đảo đơn giản?
- **Bằng chứng**: timestamp, dashboard link, sanitized output và người xác nhận.

Một câu “kiểm tra RabbitMQ rồi restart” **không đạt** vì thiếu phạm vi, rủi ro, hậu điều kiện và quy tắc dừng.

## 3. Vẽ sơ đồ topology với cả luồng lỗi

### 3.1. Sơ đồ logic end-to-end

```mermaid
flowchart LR
    API["Orders API / DB transaction"] --> OUT["Transactional outbox<br/>eventId, targetExchange"]
    OUT --> PUB["Publisher Java / Spring AMQP<br/>confirms + mandatory returns"]
    PUB -->|"order.created"| EX["orders.events.x<br/>topic exchange"]
    EX -->|"binding order.created"| Q["orders.created.q<br/>quorum / 3 replicas"]
    Q --> C["Orders workers x3<br/>manual ACK + idempotency"]
    C --> DB["Orders DB / Inventory API"]
    C -->|"ACK after commit"| Q
    Q -->|"reject / delivery-limit"| DLX["orders.dead.x<br/>direct exchange"]
    DLX -->|"orders.dead"| DLQ["orders.created.dlq<br/>quorum / 3 replicas"]
    DLQ --> TRIAGE["DLQ triage + controlled replay"]
    TRIAGE -.->|"replay with approval + eventId"| OUT
```

Đường từ DLQ về outbox là **quy trình vận hành có kiểm soát**, không phải một RabbitMQ binding tự động. Không nối DLQ ngược vào work queue bằng chính DLX/TTL mà không có giới hạn, vì có thể tạo vòng lặp retry vô tận.

**Đường xác nhận:**

```text
Outbox commit (DB) ── không đồng nghĩa ── broker publisher confirm
Broker publisher confirm ── không đồng nghĩa ── consumer ACK
Consumer ACK ── không thể thay thế ── business DB commit
ACK mất sau business commit ── có thể gây redelivery
=> eventId + idempotency / inbox table là hợp đồng bắt buộc
```

### 3.2. Sơ đồ vật lý ba RabbitMQ nodes

```mermaid
flowchart TB
    LB["AMQPS service / LB<br/>Health-checked endpoints"] --> A["rmq-a<br/>node A / zone-a"]
    LB --> B["rmq-b<br/>node B / zone-b"]
    LB --> C["rmq-c<br/>node C / zone-c"]
    A <-->|"Erlang distribution + quorum replication"| B
    B <-->|"Replication"| C
    C <-->|"Replication"| A
    A --- DA["PVC/SSD A<br/>RabbitMQ data A"]
    B --- DB["PVC/SSD B<br/>RabbitMQ data B"]
    C --- DC["PVC/SSD C<br/>RabbitMQ data C"]
    A -.-> OBS["Prometheus / logs / alerts"]
    B -.-> OBS
    C -.-> OBS
```

Khi đưa sơ đồ vào tài liệu thật, bổ sung:

- RabbitMQ node names đầy đủ (short/longnames), OS/zone và version.
- Kênh AMQPS 5671, Management UI/API (thường 15672/15671), Prometheus thường 15692 và nội bộ cluster distribution/epmd theo cấu hình.
- Nơi đặt data directory/PVC cho **từng node**; không dùng chung một data directory cho nhiều nodes.
- Điểm kết nối của publisher/consumer và cơ chế failover: LB, DNS hoặc client multi-host recovery.
- Nếu dùng Kubernetes, ghi `RabbitmqCluster`, StatefulSet, namespace, PVC, PodDisruptionBudget và Operator version.
- Nếu dùng VM, ghi systemd service, file config, firewall, Erlang cookie **reference** trong secret manager.
- Queue leader/members **thực tế** có thể thay đổi sau failover; vẽ replica placement theo snapshot có timestamp, không hardcode leader vĩnh viễn.

### 3.3. Không suy quorum chỉ từ số broker nodes

Một cluster ba nodes **không đồng nghĩa** mọi quorum queue có ba replicas. Mỗi queue là một Raft group có tập member riêng. Với nhóm ba replicas, cần **ít nhất hai members online** để đạt majority. Nếu một member đã offline, dừng thêm một member còn sống có thể khiến queue không thể ghi/đọc theo semantics quorum.

Vì vậy tài liệu topology phải có **quorum_status per queue** và **mốc kiểm tra trước maintenance**, chứ không chỉ có ảnh chụp ba pod `Running`.

## 4. Inventory as-built: resources, binding và quyền truy cập

### 4.1. Bảng tài nguyên cần điền từ broker

| Resource | Vhost | Type/flags | Routing/binding | Owner | Vai trò/ghi chú |
| --- | --- | --- | --- | --- | --- |
| `orders.events.x` | `orders-prod` | topic, durable | publish `order.created` | Orders API | Producer event ingress |
| `orders.created.q` | `orders-prod` | quorum, durable, 3 members | từ `orders.events.x` key `order.created` | Orders Workers | Main work queue |
| `orders.dead.x` | `orders-prod` | direct, durable | dead-letter key `orders.dead` | Orders Platform | DLX cho lỗi không xử lý được |
| `orders.created.dlq` | `orders-prod` | quorum, durable, 3 members | từ `orders.dead.x` key `orders.dead` | Orders On-call | Giữ job cần triage |
| `orders.publisher` | `orders-prod` | application user | write exchange, read? không | API owner | Least privilege |
| `orders.consumer` | `orders-prod` | application user | read work queue, ack | Workers owner | Không cho sửa topology tùy ý |
| `orders-provisioner` | `orders-prod` | provisioning identity | configure exchange/queue/binding | Platform | Dùng trong deployment, không hot path |

Các tên user là ví dụ **logical identity**, không phải danh tính thật. RabbitMQ permissions thực tế dùng các regular expressions `configure`, `write`, `read` theo vhost; cần kiểm tra **regexp hiệu lực**, không suy từ tên role.

### 4.2. Bảng hợp đồng publisher/consumer

| Thuộc tính | Publisher contract | Consumer contract |
| --- | --- | --- |
| Client | Java Client/Spring AMQP, TLS | Spring `@RabbitListener`, TLS |
| Message ID | `eventId` ổn định qua retry | Dùng làm idempotency key |
| Delivery mode | Persistent | Không tự suy side effect thành công |
| Serialization | JSON UTF-8, schema v2 | Validate schema, version, required fields |
| Exchange/key | `orders.events.x` / `order.created` | Consume `orders.created.q` |
| Confirm | Correlated publisher confirm | Không liên quan `basicAck` của consumer |
| Unroutable | `mandatory=true` + returns | Không xử lý message chưa vào queue |
| Ack mode | Không áp dụng | `manual ACK` sau DB commit |
| Prefetch | Không áp dụng | 10 mỗi consumer (ví dụ để benchmark) |
| Error policy | Outbox retry có backoff | Transient retry bounded; invalid → DLQ |
| Duplicate contract | Confirm mất có thể republish | At-least-once; unique `eventId` |
| Ordering | Theo business key nếu cần | Không bảo đảm global FIFO với nhiều workers/retry |
| Schema migration | Versioned event contract | Backward/forward compatibility theo release |
| Shutdown | Dừng publish rồi settle pending confirms | Dừng nhận thêm, hoàn tất in-flight hoặc để redelivery |

### 4.3. Nguồn sự thật và mức ưu tiên thay đổi

| Dữ liệu | Source of truth | Cách xác minh thực tế |
| --- | --- | --- |
| Queue/exchange/binding | IaC / deployment provisioning / Spring beans **chỉ một owner** | `list_queues`, `list_exchanges`, `list_bindings` |
| Policies/DLX/TTL | RabbitMQ policy managed-as-code | `list_policies`, API queue details |
| ACL/user | RBAC/secret manager + vhost permissions | `list_permissions`, `list_users` (redacted) |
| Queue replica membership | Cluster runtime | `rabbitmq-queues quorum_status` |
| SLO/alerts | Monitoring-as-code | Prometheus/Grafana + alert rule |
| Java/Spring config | Build/Helm config + secrets | Effective app configuration/logs |
| Service ownership | Service catalog / team directory | On-call schedule, handover ack |
| Broker software/upgrade path | Change policy & release docs | `rabbitmq-diagnostics status` |

**Tài nguyên runtime có thể lệch với Git.** Nếu RabbitAdmin tự khai báo lại queue có arguments khác với provisioning, RabbitMQ có thể trả `406 PRECONDITION_FAILED` và đóng channel; không “sửa” bằng xóa queue chứa backlog. Dùng resource mới và migration khi đổi queue type.

## 5. Các lệnh lấy bằng chứng topology — chỉ đọc

Trước khi dùng lệnh, xác nhận đây là cluster **được cấp quyền** và vhost `orders-prod` đúng. Lệnh chạy trên máy quản trị có RabbitMQ CLI và Erlang cookie phù hợp; trong container/Operator dùng `kubectl exec` theo runbook môi trường.

```bash
# 1. Runtime và cluster health
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms

# 2. Vhosts, queue types và backlog
rabbitmqctl list_vhosts
rabbitmqctl -p orders-prod list_queues \
  name type durable state consumers messages_ready messages_unacknowledged

# 3. Tra cứu đường định tuyến
rabbitmqctl -p orders-prod list_exchanges name type durable
rabbitmqctl -p orders-prod list_bindings

# 4. Quyền, policy và runtime parameters
rabbitmqctl -p orders-prod list_permissions
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_parameters

# 5. Quorum queue — leader/members đang online
rabbitmq-queues quorum_status --vhost orders-prod orders.created.q
rabbitmq-queues quorum_status --vhost orders-prod orders.created.dlq

# 6. Trước khi dừng một node: exit code khác 0 = STOP
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Lưu ý:**

- `rabbitmq-diagnostics check_if_node_is_quorum_critical` phải chạy nhắm vào **node định dừng**, không phải node bất kỳ; nếu chạy remote dùng `-n rabbit@...` với node name thực.
- `rabbitmqctl list_connections` và `list_channels` có phạm vi **node được hỏi**; inventory đầy đủ cần kiểm tra từng node hoặc Management API cấp cluster.
- `list_parameters` và definitions export có thể chứa URI/credentials; phải **lọc/che** trước khi lưu bằng chứng.
- Khi node down, một số field queue có thể không trả đủ; **không coi trường vắng là 0**.
- Các trường CLI thay đổi theo RabbitMQ version; nếu lệnh không hỗ trợ field, dùng `rabbitmqctl help <command>`/API và ghi rõ gap, không tự đoán.

### 5.1. HTTP API read-only để kiểm tra theo resource

```http
GET /api/overview
GET /api/nodes
GET /api/queues/orders-prod/orders.created.q
GET /api/queues/orders-prod/orders.created.dlq
GET /api/exchanges/orders-prod/orders.events.x
GET /api/exchanges/orders-prod/orders.events.x/bindings/source
GET /api/consumers/orders-prod
GET /api/definitions/orders-prod
```

Vhost mặc định `/` phải mã hóa URL là `%2F`; cùng quy tắc với tên resource chứa ký tự đặc biệt. Đường dẫn `/api/definitions`/export chứa **topology/config, không chứa messages**; không coi đây là backup backlog. Dữ liệu definitions có thể chứa password hashes/runtime secrets.

Khi Management API unavailable do node/network, **đừng kết luận tài nguyên không tồn tại**. Kiểm tra bằng CLI trên node khỏe và logs, ghi nhận evidence gap.

### 5.2. Mẫu phiếu xác minh topology

```text
CHECK ID:           TOPO-01
Environment:        production / staging
Cluster & vhost:    ___________________________
Date/time (UTC):    ___________________________
RabbitMQ version:   ___________________________
Observed nodes:     ___________________________
Queue type:         ___________________________
Quorum members:     ___________________________
Exchange + key:     ___________________________
Queue binding:      ___________________________
DLX/DLQ health:     ___________________________
Policies / owner:   ___________________________
Evidence link:      ___________________________
Result:             PASS | FAIL | INCOMPLETE
Verified by:        ___________________________
```

## 6. Tài liệu hóa data safety, retry và ranh giới trách nhiệm

### 6.1. Event state machine

```mermaid
flowchart TD
    A["Business transaction + outbox commit"] --> B["PENDING: worker publish"]
    B --> C{"Confirm / mandatory return?"}
    C -->|"ACK + no return"| D["PUBLISHED / remove pending safely"]
    C -->|"Return / NACK"| E["FAILED: fix route, retry with same eventId"]
    C -->|"Timeout / lost connection"| U["UNKNOWN: retry can duplicate"]
    E --> B
    U --> B
    D --> F["Consumer delivery (manual ACK)"]
    F --> G{"Business transaction outcome"}
    G -->|"Commit success"| H["basicAck"]
    G -->|"Transient failure"| I["Bounded retry/backoff"]
    G -->|"Invalid / exhausted"| J["Reject/dead-letter to DLQ"]
    I --> F
    J --> K["Triage / replay approval"]
```

**Không trộn lẫn các tầng:**

1. **Publisher confirm** xác nhận broker đã nhận trách nhiệm publication; không chứng minh consumer đã xử lý.
2. **`mandatory/basic.return`** phát hiện publication không route tới queue nếu exchange tồn tại; publish tới exchange **không tồn tại** là `channel.close 404`, không phải `basic.return 312`.
3. **Consumer ACK** xác nhận delivery tại broker. Nếu DB commit nhưng ACK thất lạc, message có thể redeliver.
4. **DB commit + unique eventId** bảo vệ business side effect khỏi việc xử lý trùng.
5. **DLX** là cơ chế định tuyến message không xử lý được, **không tự bảo đảm message được lưu vĩnh viễn** hoặc tự sửa poison-message.

### 6.2. Quy định retry bằng bảng quyết định

| Loại lỗi | Ví dụ | Consumer action | Điều kiện kết thúc |
| --- | --- | --- | --- |
| Tạm thời | DB timeout, HTTP 503, rate limit | Retry **có delay/backoff** và attempt budget | Hết attempts → DLQ |
| Business invalid | JSON/schema sai, enum không hỗ trợ | Reject/dead-letter, không lặp hot retry | Owner triage/replay khi sửa |
| Khóa/idempotency conflict hợp lệ | `eventId` đã xử lý thành công | Không chạy business lần nữa; ACK duplicate | ACK |
| Dependency mất lâu | Downstream unavailable vài giờ | Circuit breaker, tạm dừng consumer/đưa delayed retry theo kế hoạch | Khôi phục downstream, rate-limited resume |
| Application shutdown trước ACK | Worker process crash | Broker có thể redeliver | Dedup + ACK sau commit |
| Missing exchange | `404 NOT_FOUND` ở publisher | Dừng publish vào đích sai, giữ outbox | Provision/sửa exchange rồi retry |
| Missing binding | `312 NO_ROUTE` (mandatory) | Sửa routing, không coi confirm ACK là đủ | Verify route + replay |
| Quorum unavailable | Chỉ còn 1/3 members online | Dừng changes/publish theo backpressure, khôi phục quorum | Live majority/replica healthy |

**Tài liệu phải ghi chính xác retry implementation**: retry queue TTL + DLX, scheduler, application outbox hoặc plugin. Không viết “retry 3 lần” nếu không có nơi lưu attempt counter và điều kiện dừng khi process restart.

### 6.3. Quorum queue và DLX cần ghi rõ semantics

RabbitMQ 4.x có các quy tắc quan trọng:

- **Quorum queue** dùng Raft majority; không phải classic mirrored queue. Classic mirroring đã bị loại bỏ ở RabbitMQ 4.0.
- RabbitMQ **4.0+** mặc định delivery limit **20** cho quorum queues, trừ khi được cấu hình khác.
- Từ **RabbitMQ 4.3**, `basic.nack(requeue=true)` không tăng `delivery-count` theo semantics delivery-limit mới. Nếu ứng dụng NACK-requeue liên tục thì **không được kỳ vọng** broker tự dead-letter sau 20 lượt như các bản trước.
- Quorum queue hỗ trợ **at-least-once dead-lettering** khi bật chiến lược và đáp ứng điều kiện (ví dụ `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, DLX tồn tại và các yêu cầu version/feature); **mặc định vẫn là at-most-once**.
- Trong at-least-once DLX, source có thể **giữ** message chờ destination confirm; target unreachable có thể gây áp lực memory/disk và tạo duplicates khi retry.
- Message vào nguồn nên có delivery mode persistent và DLQ durable nếu yêu cầu phục hồi qua restart.
- Không thay policy `at-least-once → at-most-once` hoặc overflow `reject-publish → drop-head` tùy tiện: có thể làm message DLX chưa confirm bị xóa khỏi nguồn.

**CẦN ĐIỀN:** queue hiện dùng delivery-limit bao nhiêu? DLX strategy nào? Overflow policy gì? DLQ owner là ai? Dung lượng DLQ và lịch triage bao lâu? Từng câu trả lời phải có evidence từ policy/runtime, không suy từ mặc định.

### 6.4. Ordering và duplicate contract

Ví dụ hệ thống xử lý thanh toán không thể áp `order.paid` trước `order.created`. Nhưng RabbitMQ **không bảo đảm global FIFO sau nhiều consumers, retries và requeue**. Cần viết rõ:

- Ordering **theo business key** (`orderId`) hay không yêu cầu ordering?
- Hash/partition key và số consumers có khiến event cùng key được giao đồng thời không?
- Consumer có kiểm tra sequence/version ở DB không?
- Retry một event cũ có thể xảy ra sau một event mới không?
- Source-of-truth DB cần tránh transition sai theo state machine nào?

Nếu không có ordering contract, tài liệu vận hành không được tuyên bố “queue FIFO nên luôn xử lý theo thứ tự”. Message delivery order và business **commit order** là hai khái niệm khác nhau.

## 7. Tài liệu capacity và cấu hình giới hạn

### 7.1. Tính backlog bằng số đo của bài tập

Giả sử arrivals đạt **800 messages/s** trong 20 phút consumer outage, một event vào **một quorum queue ba replicas**, payload p95 **2 KiB**:

```text
Outage:            20 phút = 1.200 giây
Incoming:          800 msg/s
Backlog:           800 × 1.200 = 960.000 messages

Logical body bytes:
  960.000 × 2.048 = 1.966.080.000 bytes ≈ 1,83 GiB

Replication (3 members):
  ≈ 3 × 1,83 GiB = 5,49 GiB body payload across 3 replicas

Chưa gồm headers, Raft WAL, index, compaction, DLQ, retry, disk reserve.
```

**Không cấp PVC tổng cộng đúng 5,49 GiB.** Cần đo bytes/message thực tế, cộng queue khác, retention, replay, disk-free watermark và headroom phục hồi **theo từng node**.

Giả sử sau outage consumer có thể commit **1.200 jobs/s** trong khi producer tiếp tục gửi 800/s:

```text
Net drain rate:       1.200 - 800 = 400 jobs/s
Backlog clear time:   960.000 / 400 = 2.400 s = 40 phút
```

Nếu DB chỉ cho 600 successful commits/s, **backlog vẫn tăng** dù tăng prefetch. Phải tăng năng lực xử lý thành công hoặc điều tiết publisher; không giải quyết bằng việc chỉ nâng prefetch.

### 7.2. Bảng giới hạn để điền

| Giới hạn | Mẫu thảo luận | Kiểm tra |
| --- | --- | --- |
| CPU/RAM/node | Production guideline bắt đầu từ 4 cores/4 GiB/node; benchmark theo tải | CPU throttling, memory, scheduler |
| Memory watermark | Relative mặc định khoảng 0,6; container thường dùng absolute | `rabbitmq-diagnostics status` và cgroup |
| Disk free limit | Production phải cao hơn mặc định tutorial 50 MB | Disk free bytes vs watermark |
| Storage performance | SSD/NVMe, fsync p95/p99, replica recovery | Disk throughput/IOPS/latency per node |
| Open file descriptors | Sizing theo connections, queues và margin | `fd_used/fd_total`, OS `nofile` |
| Consumer prefetch | Ví dụ 10 per consumer, benchmark | Unacked, throughput, memory |
| Connection/channel reuse | Cache hoặc long-lived, no per-message connect | Churn opened/s vs closed/s |
| Queue size/retention | Bounded according to business policy | Policy, backlog and DLQ capacity |
| Quorum replicas | 3, placement kiểm tra thực tế | `quorum_status` |
| DLQ handling | Owner, triage frequency, replay protocol | DLQ depth/age, incident records |
| Network | Private inter-node + AMQPS clients | RTT, retransmit, bandwidth |

Không “nâng ngưỡng watermark” chỉ để tắt alarm. Alarm là tín hiệu hệ thống có thể không còn headroom; tăng ngưỡng quá sát memory/volume limit có thể gây OOM/disk exhaustion.

## 8. Observability: thiết kế dashboard, alert và evidence

### 8.1. Các lớp cần đo

```text
[BUSINESS]
  event_created/s, event_committed/s, p95 event-to-commit,
  pending outbox age, duplicate_attempts, reconciliation_errors

[APPLICATION]
  publisher confirmations/returns/timeouts, client reconnects,
  consumer processing duration, error/retry/DLQ rates

[RABBITMQ QUEUES]
  ready, unacked, consumers, delivery/ack/redelivery rates,
  queue type, quorum leader/member health, DLQ backlog

[RABBITMQ NODES]
  mem used vs watermark, disk free vs limit, FD usage,
  CPU, network, alarms, listener/TLS errors, partitions

[INFRASTRUCTURE]
  PVC available/IOPS/fsync, pod/node status, kernel/OS,
  zone failure, alert pipeline availability
```

### 8.2. Metric chính thức và lưu ý scrape

RabbitMQ `rabbitmq_prometheus` thường có endpoint `/metrics` trên port 15692; `/metrics/detailed` hỗ trợ chọn metric families để hạn chế cardinality khi cluster có nhiều queues. Với RabbitMQ 4.x, có thể dùng:

```text
/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics
```

Các metric nhóm detailed phổ biến:

| Metric | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Queue messages chưa giao |
| `rabbitmq_detailed_queue_messages_unacked` | Messages đã giao nhưng chưa ACK |
| `rabbitmq_detailed_queue_messages` | Tổng ready + unacked |
| `rabbitmq_detailed_queue_consumers` | Consumer registrations trên queue |
| `rabbitmq_detailed_queue_messages_acked_total` | ACK count (counter) |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Redelivery count (counter) |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Deliveries với manual ACK |
| `rabbitmq_detailed_queue_messages_delivered_total` | Deliveries với auto ACK |

Metric names/labels phụ thuộc exporter endpoint và version; **xem output thực** trước khi tạo rule. Scrape **từng node**, không chỉ một LB ngẫu nhiên, và tránh sum trùng quorum replicas mà không hiểu metric cardinality.

### 8.3. PromQL minh họa và giới hạn

```promql
# Chỉ dùng khi các series detailed đã được scrape và có label đúng.
rabbitmq_detailed_queue_messages_ready{
  vhost="orders-prod", queue="orders.created.q"
}

rabbitmq_detailed_queue_messages_unacked{
  vhost="orders-prod", queue="orders.created.q"
}

rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="orders.created.q"
}

# Successful broker ACK rate; kiểm tra labels và node placement thực.
rate(rabbitmq_detailed_queue_messages_acked_total{
  vhost="orders-prod", queue="orders.created.q"
}[5m])
```

Chỉ số **event age** nên đo qua timestamp trong event hoặc metrics ở application/consumer, không giả định mọi queue type/exporter cung cấp sẵn một metric tên `oldest_message_age_seconds`.

### 8.4. Alert rule mẫu — hiệu chỉnh sau benchmark

| Alert | Điều kiện **ví dụ** | Mức ưu tiên | Cần xác minh |
| --- | --- | --- | --- |
| Queue worker absent | `consumers=0` liên tục 5 phút trong lịch phải xử lý | P1/P2 | Không phải pause bảo trì được duyệt |
| Backlog growth | Ready tăng liên tục 10 phút + p95 lag vượt SLO | P1/P2 | Ack/s vs publish/s, downstream DB |
| Unacked saturation | Unacked sát consumers×prefetch và ACK/s giảm | P2 | Consumer treo hay processing chậm |
| DLQ accumulation | DLQ tăng nhanh hoặc có poison-message spike | P1/P2 | Có xử lý mất dữ liệu/side effect không |
| Publisher confirm loss | NACK/timeout tăng, pending outbox age tăng | P1 | Broker, network, quorum, alarms |
| Unroutable publish | `basic.return`/NO_ROUTE > 0 ngoài planned test | P1 | Binding/routing key, exchange |
| Node memory/disk alarm | Alarm true ở bất kỳ node nào | P1 | Publishers có thể bị blocked cluster-wide |
| Quorum degraded | Một member offline, mất đa số hay leader | P1/P0 theo tác động | Stop maintenance, restore members |
| FD nearly exhausted | Per-node fd_used/fd_total vượt ngưỡng thử nghiệm | P2 | Connection churn/limits |
| No metrics | Scrape missing dù clients vẫn chạy | P2 | Quan sát mù, không tự kết luận broker down |

Các mức P0/P1/P2/P3 chỉ là **quy ước ví dụ**, không thay incident severity policy của tổ chức. Ngưỡng thời gian cần dựa SLO và baseline, không copy trực tiếp từ bảng vào Alertmanager.

### 8.5. Evidence bundle phải có gì?

```text
Incident ID / test ID:
Timestamp UTC:
Cluster / vhost / node:
App version / RabbitMQ version / Operator version:
Affected exchange, queue, routing key:
Before window:
  Publisher confirm rate / timeout:
  Ready / unacked / consumer count:
  DLQ depth / redelivery rate:
  Quorum leader/members:
  Memory/disk/FD alarms:
Action performed (with ticket):
After window:
  Same metrics + business p95 processing lag:
  Unique event IDs reconciled:
  Remaining unknown confirms:
Decision: PASS / FAIL / INCOMPLETE
Verified by / reviewed by:
```

Bằng chứng nên có dashboard link, **log đã xóa PII/secrets**, ảnh config diff và lệnh đã thực thi. Snapshot từ một node đơn lẻ không đủ chứng minh toàn cluster khỏe.

## 9. Ma trận sự cố tổng hợp — phần cần giao cho on-call

### 9.1. Cách phân loại mức ưu tiên

| Severity mẫu | Định nghĩa thực hành | Hành động |
| --- | --- | --- |
| **P0** | Mất khả năng phục vụ trên diện rộng, nguy cơ mất/vi phạm dữ liệu, không có recovery path rõ | Incident commander, dừng thay đổi, cô lập, escalation ngay |
| **P1** | Publisher/consumer chính ngừng hoặc SLO vi phạm nghiêm trọng, backlog tăng nhanh | Triage tức thời, owner ứng dụng + broker |
| **P2** | Degradation có headroom, một node down nhưng quorum còn, DLQ tăng có kiểm soát | Điều tra và khắc phục theo playbook |
| **P3** | Cảnh báo sớm, documentation drift, topology unused | Scheduled remediation, không vội thao tác |

Đây là **mẫu**, không phải bảng phân loại chính thức của RabbitMQ.

### 9.2. Incident matrix có thể dùng trực tiếp

| Mã | Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra read-only | Giảm thiểu/khôi phục | Điều phải tránh |
| --- | --- | --- | --- | --- | --- |
| INC-01 | `404 NOT_FOUND - no exchange`, channel closed | Sai exchange/vhost; provisioning chưa xong | `list_exchanges`, app effective vhost, logs | Sửa đúng exchange config/provision, mở channel mới, retry outbox | Tạo exchange sai tên chỉ để hết 404 |
| INC-02 | `312 NO_ROUTE`/`basic.return` | Exchange có nhưng thiếu binding, wrong routing key | `list_bindings`, exchange type | Khôi phục binding đúng, replay event pending | Coi confirm ACK là message đã vào queue |
| INC-03 | `403 ACCESS_REFUSED` | User không có permission/read/write/configure | `list_permissions`, auth logs | Sửa ACL tối thiểu, kiểm tra account/vhost | Dùng administrator credentials cho app |
| INC-04 | `406 PRECONDITION_FAILED` | Queue/exchange redeclare khác type/durable/arguments | `list_queues`/`list_exchanges`, IaC diff | Khôi phục declaration tương đương; nếu đổi type → tài nguyên v2 | Xóa queue có dữ liệu để né 406 |
| INC-05 | Publisher confirmed thấp, pending outbox tăng | Quorum leader issue, network/TLS, memory/disk alarm | Alarms, cluster status, confirms/timeouts | Giữ pending, giảm replay, phục hồi underlying cause | Retry không backoff, coi timeout là không tồn tại message |
| INC-06 | `messages_ready` tăng, consumers=0 | Worker down, sai queue/vhost, paused deployment | `list_consumers`, app pods/logs | Khôi phục worker, kiểm tra DB và bounded catch-up | Purge queue để xóa backlog |
| INC-07 | Ready tăng dù consumers>0 | Consumer ACK rate thấp hơn arrivals; DB bottleneck | Ack/s, processing p95, DB metrics | Scale consumer/downstream hợp lý, throttle ingress | Chỉ tăng prefetch để che CPU/DB limit |
| INC-08 | Unacked cao, ACK/s thấp | Worker stuck, prefetch quá lớn, DB timeout | `list_channels`, unacked, traces | Điều tra handler, giảm P/scale hợp lý, graceful restart | Force-close hàng loạt khi transaction chưa biết kết quả |
| INC-09 | Redelivery/duplicate tăng | ACK mất sau DB commit, worker crash, retry loop | EventId logs, `redeliver/s`, app deploy | Dedup/inbox unique key, bounded retries | Đánh dấu duplicates là "message mới" |
| INC-10 | DLQ tăng, poison messages | Schema lỗi, downstream lâu không sẵn sàng, delivery-limit | DLQ depth, x-death/x-delivery-count nếu có, error logs | Triage, phân nhóm lỗi, sửa handler rồi replay có approval | Auto-replay vô hạn, purge DLQ |
| INC-11 | Memory alarm, publishers blocked | Backlog/in-flight/connection leak/WAL pressure | `rabbitmq-diagnostics alarms`, memory breakdown | Giảm ingress, xử lý backlog, tăng capacity có kiểm soát | Nâng watermark sát cgroup limit |
| INC-12 | Disk alarm, IO p99 cao | Backlog, retention, disk IOPS/space thiếu | Disk free/limit, `df -h` đúng volume, queue bytes | Mở rộng volume/IOPS, điều tiết publishers, phục hồi DLQ | Xóa thủ công Raft WAL/segment/data directory |
| INC-13 | Một node down, queue vẫn hoạt động | Planned maintenance hoặc node failure, quorum còn | `cluster_status`, `quorum_status`, node logs | Ngừng maintenance tiếp, phục hồi node, theo dõi sync | Dừng thêm một node trước khi majority khỏe |
| INC-14 | Quorum queue mất leader/majority | >1 replica down, network partition, disk failure | `quorum_status`, partitions, peers | Incident P0/P1, khôi phục thành viên/partition theo runbook | Force reset/forget cluster node khi chưa có kế hoạch dữ liệu |
| INC-15 | Client `ACCESS_REFUSED`/TLS handshake fails | Cert expired, CA/SAN sai, user/vhost sai | TLS logs, listeners, certificate expiry | Sửa trust chain/config/cert rotation | Tắt TLS/hostname verification |
| INC-16 | Connection/channel churn cao, FD áp lực | Connection per message, pool/cache sai | `list_connections`/`list_channels` từng node, FD ratio | Sửa client lifecycle, tăng limits có đo | Restart toàn cluster để che leak |
| INC-17 | Consumer ACK có nhưng business state thiếu | ACK trước DB commit, autoAck, transaction boundary sai | App logs/DB, manual ACK mode | Điều tra data gap, replay từ nguồn sự thật | Coi broker queue empty là business success |
| INC-18 | Alert không bắn, metrics biến mất | Exporter down, scrape sai node, labels thay đổi | `/metrics`, scrape status, `rabbitmq-diagnostics status` | Khôi phục telemetry, đánh dấu monitoring blind | Kết luận hệ thống khỏe chỉ vì không có alerts |

Ma trận là **khung điều tra**, không phải ánh xạ một triệu chứng thành một nguyên nhân duy nhất. Bắt đầu từ evidence, xác định blast radius và kiểm tra **broker + application + downstream** trước khi mutate.

## 10. Runbook chuẩn: tiếp nhận và điều tra incident

### 10.1. Template 7 bước có thể lặp lại

```mermaid
flowchart TD
    A["ALERT: xác nhận phạm vi + severity"] --> B["EVIDENCE: logs, metrics, cluster/vhost"]
    B --> C{"Mất dữ liệu / quorum / alarms?"}
    C -->|"Có / nghi ngờ"| E["FREEZE risky changes; escalate; protect outbox"]
    C -->|"Không"| D["ISOLATE: broker vs app vs DB, reproduce evidence"]
    E --> D
    D --> F["MITIGATE: hành động nhỏ, có owner và rollback"]
    F --> G["VERIFY: confirms, ACK, backlog, DLQ, business lag"]
    G --> H{"Đạt SLO + hết data unknown?"}
    H -->|"Không"| D
    H -->|"Có"| I["CLOSE: evidence, RCA, follow-up, doc update"]
```

**Bước 1 — Xác nhận incident.** Ai báo? Môi trường nào? Có customers/business events bị ảnh hưởng không? Ghi thời gian bắt đầu, severity, người trực và communication channel.

**Bước 2 — Cô lập phạm vi.** Node/vhost/queue/exchange nào? Toàn cluster hay một service? Trạng thái publisher/consumer? Đang maintenance/rolling upgrade không?

**Bước 3 — Thu chứng cứ trước thay đổi.** Lưu cluster status, alarms, queue ready/unacked/consumers, quorums, app logs, DB health, pending outbox. Ghi rõ snapshot timestamp.

**Bước 4 — Ưu tiên độ bền.** Không purge/delete queue. Giữ unknown publisher confirms trong outbox. Không force-recover quorum khi chưa xác minh đủ replicas và hậu quả.

**Bước 5 — Mitigation nhỏ nhất.** Sửa config/routing nếu topology lỗi; phục hồi worker nếu app down; rate-limit producer nếu backlog/disks; restore quorum/disk theo owner.

**Bước 6 — Verify và rollback.** So sánh trước/sau cùng metrics. Nếu không đạt tiêu chí trong maintenance window đã duyệt, dừng change/rollback theo runbook; có thể không rollback đơn giản nếu message đã chuyển hoặc DB commit.

**Bước 7 — Đóng incident.** Chủ dữ liệu xác nhận business correctness, không còn unknown events chưa đối soát; ghi root cause, preventive action và cập nhật runbook.

### 10.2. Lệnh đầu tiên — chỉ đọc

```bash
# Gắn đúng node name nếu CLI chạy từ host không phải broker
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms

rabbitmqctl -p orders-prod list_queues \
  name type state consumers messages_ready messages_unacknowledged

rabbitmqctl -p orders-prod list_bindings
rabbitmqctl -p orders-prod list_exchanges name type durable

# Quorum queue quan trọng
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q

# Xem connections/channels ở node hiện tại;
# để đầy đủ cần hỏi từng node hoặc Management API.
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection consumer_count \
  messages_unacknowledged
```

Nếu `rabbitmq-diagnostics ping` không đạt nhưng Management UI vẫn mở, kiểm tra có đang truy vấn **sai RabbitMQ node/Erlang cookie** không. Không đoán cluster chết chỉ từ lỗi CLI authentication.

### 10.3. Mẫu log sự kiện trong lúc xử lý

```text
15:02 UTC  Alert queue backlog growth fired; severity P2; owner A
15:05 UTC  Confirm queue orders.created.q ready=... unacked=...
15:07 UTC  Cluster status healthy; no alarms; DB latency p99 increased
15:10 UTC  Mitigation: scaled worker after DB owner approved
15:13 UTC  Ack/s recovered; backlog slope negative
15:45 UTC  Ready & unacked back to expected baseline
15:50 UTC  Confirmed business event reconciliation; incident resolved
Follow-up: tune DB pool, alert on consumer ACK lag
```

Đây là **mẫu timeline**, không phải số liệu của một incident thật. Mỗi mục phải dẫn link dashboard/ticket và người chịu trách nhiệm thực hiện.

## 11. Các runbook chuyên biệt có tiền điều kiện và hậu điều kiện

### 11.1. RB-01 — Publisher không route / exchange thiếu

**Trigger:** `404 NOT_FOUND - no exchange` hoặc `basic.return 312 NO_ROUTE`; outbox pending tăng.

**Preflight:** Xác minh effective app `vhost/exchange/routingKey`, cluster endpoint, permissions và tài nguyên hiện có; lưu pending message IDs.

```bash
rabbitmqctl -p orders-prod list_exchanges name type durable
rabbitmqctl -p orders-prod list_bindings
rabbitmqctl -p orders-prod list_permissions
rabbitmq-diagnostics alarms
```

**Mitigation:**

1. Nếu `404`: exchange không tồn tại trong đúng vhost/cluster; kiểm tra typo và deployment order. Broker đóng **channel** gây lỗi. Sửa source-of-truth, provision exchange/bindings qua pipeline đã duyệt; dùng channel mới sau khi sửa.
2. Nếu `312`: exchange tồn tại nhưng không route; sửa binding/routing key. Publisher confirm **ACK** có thể đến dù message bị trả lại.
3. Giữ outbox trạng thái `UNKNOWN/PENDING`; không xóa record khi chỉ biết Java `basicPublish` return bình thường.
4. Sau khi test route đạt, replay theo rate limit với cùng `eventId`.

**Verify:** 0 returns bất thường, confirm p95 trở lại baseline, queue đích nhận dữ liệu, backlog/unique business IDs đối soát.

**Stop/rollback:** Nếu policy permissions hoặc topology version không rõ, không tạo exchange tên “gần giống” rồi bỏ qua owner; rollback config deploy hoặc dừng publish cho đến khi xác minh.

### 11.2. RB-02 — Consumer treo hoặc ngừng nhận

**Trigger:** `consumers=0` ngoài kế hoạch, `ready` tăng, hoặc `unacked` cao nhưng ACK/s thấp.

**Preflight:** Kiểm tra queue type/vhost, worker deployments, DB/API downstream, prefetch và consumer exceptions.

```bash
rabbitmqctl -p orders-prod list_queues \
  name consumers messages_ready messages_unacknowledged
rabbitmqctl -p orders-prod list_consumers
rabbitmqctl list_channels connection consumer_count \
  messages_unacknowledged prefetch_count
```

**Mitigation:**

1. `consumers=0`: sửa worker deployment, startup config, TLS/auth, wrong queue name hoặc upstream dependency.
2. `unacked` cao: xem worker có đang xử lý hay deadlocked/blocked ở DB; không ACK thay worker từ CLI.
3. Khi cần restart worker, ưu tiên **graceful shutdown** để in-flight processing commit/ACK; nếu connection mất, broker có thể requeue.
4. Bật idempotency để redelivery không gây side effect trùng.
5. Nếu downstream DB thiếu capacity, điều tiết publisher/worker concurrency; không đơn giản tăng prefetch.

**Verify:** consumers đạt số mong đợi, ACK/s tăng, backlog slope âm, retry/DLQ không tăng bất thường, business lag đạt SLO.

**Stop:** Không scale workers nếu DB đang quá tải; cần DB owner xác nhận capacity trước.

### 11.3. RB-03 — Memory/disk resource alarm

**Trigger:** `rabbitmq-diagnostics alarms` báo memory hoặc disk alarm; publishers bị back-pressure.

```bash
rabbitmq-diagnostics alarms
rabbitmq-diagnostics memory_breakdown
rabbitmq-diagnostics status
rabbitmqctl -p orders-prod list_queues \
  name type messages_ready messages_unacknowledged

# Trên node/Pod đúng filesystem data dir; ví dụ đường dẫn Linux:
df -h /var/lib/rabbitmq
df -i /var/lib/rabbitmq
```

**Mitigation:**

1. Kiểm tra **node nào** chạm alarm; trạng thái một node có thể ảnh hưởng publish toàn cluster.
2. Disk: xác định đúng PVC/data dir, backlog, WAL/retention và fsync latency. Mở rộng volume/IOPS hoặc giảm ingress có kiểm soát.
3. Memory: xem connections, unacked, queue/WAL, cgroup hard limit. Giảm ingress, xử lý backlog và tăng capacity theo benchmark.
4. Giữ outbox, xử lý confirms không rõ kết quả và giới hạn tốc độ replay.
5. Sau khi hết alarm, xác nhận free headroom và message flows trở lại bình thường.

**Không được:** xóa thủ công Raft logs, queue segment/data files, nâng watermark ngang cgroup limit hoặc purge DLQ không có owner. Đó là thao tác có thể gây mất dữ liệu.

### 11.4. RB-04 — Một node down hoặc quorum mất đa số

**Trigger:** Cluster node unavailable, `quorum_status` thiếu member, leader không ổn định, publishes bị timeout.

```bash
rabbitmqctl cluster_status
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.dlq

# Chạy nhắm node chuẩn bị dừng, KHÔNG phải kiểm tra ngẫu nhiên
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Mitigation khi 2/3 quorum members còn online:**

1. **Dừng mọi planned maintenance** khác.
2. Điều tra node mất: pod/VM power, DNS, TCP distribution, disk, Erlang cookie, cert, OS resource.
3. Phục hồi node cũ với đúng data directory/PVC và node name, tránh clone dữ liệu đang live cho một node khác.
4. Chờ queue members/replica sync healthy trước khi drain/restart node tiếp theo.
5. Theo dõi confirm p95/p99 và consumer ACK, vì hệ thống có thể chậm trong leader election.

**Khi chỉ còn 1/3:** đây là mất majority; escalations P0/P1. Ưu tiên phục hồi thành viên hợp lệ và data safety theo runbook DR. Không `force_reset`, `forget_cluster_node`, xóa PVC hoặc restart đồng thời các nodes để “ép queue lên” nếu chưa đánh giá an toàn dữ liệu và version.

**Verify:** Majority và expected members online, leader ổn định, publisher confirms/consumer ACK phục hồi, không còn resource alarms.

### 11.5. RB-05 — DLQ tăng / poison messages

**Trigger:** DLQ growth bất thường, redeliveries tăng, lỗi schema hoặc retry quá mức.

**Preflight:** Đếm queue ready/unacked trên DLQ; xem sanitized message metadata (eventId, headers `x-death`/delivery count nếu có), schema version, nguồn publisher/consumer.

**Quy trình:**

1. **Không purge**; tạo incident/ticket và xác định data owner.
2. Lấy **mẫu nhỏ** trong staging/đường đọc an toàn, tránh log payload nhạy cảm hoặc `basic.get` trên production mà không hiểu tác động.
3. Nhóm lỗi: invalid schema, transient dependency, poison state, permission, DLX target không route.
4. Sửa root cause và kiểm chứng trên synthetic event hoặc replay sandbox.
5. Nếu được duyệt, replay theo batch nhỏ với **eventId không đổi**, rate limit, publisher confirms/mandatory returns, consumer dedup.
6. Xác nhận DLQ thực giảm theo số event được xử lý/reconciled, không tăng vì vòng lặp retry.

**Cảnh báo:** Retry từ DLQ rồi ACK source trước destination confirm có thể gây mất message. Nhưng kể cả confirm trước source ACK vẫn có thể tạo duplicate khi ACK source thất lạc. Mô tả chính xác **at-least-once + idempotency**, không hứa exactly-once.

### 11.6. RB-06 — TLS, permission và connectivity

**Trigger:** `ACCESS_REFUSED`, TLS handshake failed, authentication refused, connection churn.

**Kiểm tra:**

- Effective vhost, username, user tags/permissions; tài khoản publisher/consumer đúng vai trò.
- CA certificate, SAN/hostname, truststore, certificate expiry, TLS versions.
- Listener ports, firewall, DNS, LB health và RabbitMQ node name.
- Java Client/Spring AMQP connection retries, heartbeats, automatic recovery/caching.
- `list_connections` và `list_channels` từng node, FD usage.

**Mitigation:** Sửa ACL/secret/cert thông qua quy trình rotation, test connection bằng một client được cấp phép, theo dõi connect/reconnect rate. Không tắt TLS hoặc hostname verification để làm mất lỗi.

## 12. Runbook thay đổi: cấu hình, topology và rolling maintenance

### 12.1. Change checklist — trước khi chạm production

- [ ] Change ticket có owner, maintenance window, expected impact và rollback plan.
- [ ] Sơ đồ và resource inventory được cập nhật theo đúng cluster/vhost.
- [ ] Cluster có đủ quorum; resource alarms false và disk/RAM/FD headroom đủ.
- [ ] Chính sách publish/ACK/duplicate và pending outbox đã kiểm tra.
- [ ] Đã chạy staging test cho thay đổi config/type/policy với cùng queue type/replicas.
- [ ] Nếu thay queue type/exchange type, **tạo resource v2 rồi chuyển luồng**, không redeclare cùng tên với type khác.
- [ ] Nếu đổi DLX/TTL/overflow, kiểm tra policy hiệu lực và số message có thể bị ảnh hưởng.
- [ ] Có freeze/backpressure plan cho publishers và graceful shutdown cho consumers.
- [ ] Không có incident khác hoặc rollout concurrent đang tác động cluster.
- [ ] Người xác nhận business correctness và người vận hành broker đều có mặt.

### 12.2. Rolling maintenance: một node mỗi lần

**Không** dừng node kế tiếp chỉ vì hai pod khác báo `Ready`. Trước từng bước:

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q

# Target node to be stopped: kiểm tra exit code
rabbitmq-diagnostics -n rabbit@rmq-a \
  check_if_node_is_quorum_critical
```

Runbook:

1. Preflight trên target node; nếu quorum-critical check fail, **STOP**.
2. Nếu chạy Kubernetes/Cluster Operator: sử dụng quy trình Operator/StatefulSet đã phê duyệt, preStop quorum-aware, PodDisruptionBudget cho voluntary evictions và termination grace phù hợp; PDB **không** ngăn mọi node failure hoặc trực tiếp bảo vệ mọi StatefulSet rolling update.
3. Nếu chạy VM/systemd: dùng RabbitMQ maintenance mode `rabbitmq-upgrade drain` theo runbook version, bảo đảm client reconnect và queue leader chuyển hợp lý trước stop.
4. Dừng **một** broker node, hoàn thành OS/config operation, khởi động lại đúng node/data directory.
5. Chờ quorum/replicas và app reconnect ổn định; quan sát confirm/ACK, memory/disk và replica sync.
6. Lặp preflight cho node kế tiếp. Không dùng force-delete pod hoặc xóa PVC để vượt preStop đang đợi quorum.

### 12.3. Versioned topology migration

Ví dụ muốn đổi `orders.created.q` từ classic sang quorum:

```text
V1 classic queue đang có backlog
      |
      +-- CREATE orders.created.q.v2 type=quorum
      +-- VERIFY queue v2/replicas/policy/ACL
      +-- QUIESCE producer hoặc ROUTE new events to v2 theo plan
      +-- MOVE V1 backlog (Shovel on-confirm hoặc bridge có confirms)
      +-- RECONCILE event IDs, ready/unacked và DLQ
      +-- CUTOVER consumer/publisher v2
      +-- VERIFY SLO, data integrity
      +-- RETIRE v1 sau retention + approval
```

`x-queue-type` là thuộc tính bất biến. Dù dùng Shovel `on-confirm`, duplicate vẫn có thể xảy ra; không xóa queue v1 khi chưa đối soát. Definitions export **không chứa message bodies**, nên không phải phương án rollback dữ liệu nếu đã delete v1.

### 12.4. Rollback không phải lúc nào cũng “đảo flag”

| Thay đổi | Rollback đơn giản? | Lưu ý |
| --- | --- | --- |
| Sửa app routing key trước khi có traffic mới | Có thể | Verify bindings và event pending |
| Thêm binding mới | Thường có thể unbind | Đã route thêm message thì cần xử lý duplicate/side effects |
| Đổi TTL/DLX policy | Có thể đổi lại config | Message đã expired/dead-lettered không tự phục hồi |
| Bắt đầu Shovel chuyển backlog | **Không đơn giản** | Source đã ACK một phần, event ở destination |
| Quorum queue v2 đã xử lý business events | **Không đơn giản** | DB commits, dedup/replay reconciliation |
| Xóa queue/vhost/PVC | **Có thể không thể** | Không có backup message thì dữ liệu đã mất |
| Restart một node khỏe | Phụ thuộc quorum/replica | Không dừng tiếp nếu node trước chưa phục hồi |

## 13. Game day: diễn tập sự cố trong staging có bằng chứng

**Nguyên tắc:** Tất cả kịch bản phá lỗi phải chạy **staging lab riêng**, có rollback và snapshot dữ liệu thử. Không fault-inject node/disk/cert production trong lúc làm bài.

### 13.1. Mẫu test case áp dụng cho mọi bài diễn tập

```yaml
# MẪU TÀI LIỆU DIỄN TẬP, KHÔNG PHẢI CẤU HÌNH RABBITMQ
test_id: GD-01
environment: staging
owner: "<người phụ trách>"
hypothesis: "<điều dự đoán sẽ xảy ra>"
preconditions:
  - "Broker/cluster khỏe, không có dữ liệu thật"
  - "Có synthetic events với eventId xác định"
action: "<fault injection / deployment switch>"
expected:
  - "<trạng thái message/routing/quorum>"
  - "<behavior ứng dụng>"
observations:
  - "<ready/unacked, confirms, ACK, DLQ>"
  - "<logs and dashboards>"
decision: "PASS | FAIL | INCOMPLETE"
cleanup: "<khôi phục lab, giữ bằng chứng>"
```

### 13.2. Bảng 10 kịch bản thực hành

| Test | Kịch bản trong staging | Kỳ vọng/bằng chứng cần thu | Không được kết luận vội |
| --- | --- | --- | --- |
| GD-01 | Publish tới exchange tên sai | `404 NOT_FOUND` đóng channel, outbox giữ event | Hàm Java không throw ngay ≠ publish thành công |
| GD-02 | Exchange có nhưng thiếu binding, `mandatory=true` | `basic.return 312 NO_ROUTE`, channel còn sống | Publisher confirm ACK ≠ route thành công |
| GD-03 | Dừng consumer group tạm thời | Ready tăng, consumer=0, outbox/publisher bình thường | Queue rỗng trước đó ≠ business đã xong |
| GD-04 | Worker commit DB rồi crash trước `basicAck` | Redelivery same eventId, DB side effect chỉ một lần | Redelivered=false không chứng minh event chưa xử lý |
| GD-05 | Poision message cố định | Message được reject/dead-letter, DLQ tăng có kiểm soát | Tăng DLQ không tự giải thích nguyên nhân |
| GD-06 | Đặt prefetch từ 1 lên 10 khi workload chậm | Peak unacked tăng, fairness có thể đổi | Prefetch cao không tự làm số task thực thi song song tăng |
| GD-07 | Dừng **một** RabbitMQ node trên cluster staging ba members, có quorum | Hai members còn majority; confirms/reconnect có thể gián đoạn ngắn | Pod Ready ≠ quorum member hoàn toàn synchronized |
| GD-08 | Mô phỏng resource pressure trên **lab có giới hạn** hoặc tạo alert synthetic | Alert chuyển đúng on-call, publisher flow control được nhận biết | Không cố lấp đầy disk production để “chứng minh alarm” |
| GD-09 | Đổi routing từ v1 sang v2 bằng feature flag | Event không mất, không routing double ngoài plan | Chỉ tăng ready ở v2 chưa chứng minh v1 đã drained |
| GD-10 | Export/import definitions vào môi trường trống **riêng** | Topology có thể phục hồi; message bodies **không** có trong export | Definitions export không phải backup messages |

### 13.3. Quy trình thực nghiệm chuẩn

1. **Baseline:** ghi versions, topology, messages ready/unacked/DLQ, quorum, p95 confirm, ACK/s và business event lag.
2. **Hypothesis:** viết rõ một điều cần chứng minh, ví dụ “worker crash trước ACK khiến job được redeliver”.
3. **Inject:** chỉ thay đổi **một biến** mỗi lượt, trên staging.
4. **Observe:** lưu time series và logs theo timestamp, correlationId/eventId.
5. **Restore:** khôi phục worker/node/config an toàn, để queue và replica phục hồi đầy đủ.
6. **Reconcile:** đối chiếu unique event IDs, DB state, publisher confirms và DLQ.
7. **Judge:** PASS/FAIL/INCOMPLETE dựa trên tiêu chí, không chỉ “không thấy lỗi”.
8. **Update:** bổ sung phát hiện vào ma trận sự cố, alert threshold và runbook.

### 13.4. Tiêu chí PASS/FAIL cho toàn bài

| Nhóm nghiệm thu | PASS khi | FAIL/INCOMPLETE khi |
| --- | --- | --- |
| Topology | Sơ đồ khớp live inventory, owner/ACL rõ, queue/replicas đúng | Thiếu queue type, vhost, DLX, binding, owner |
| Data integrity | Unique event IDs và DB side effects đối soát được | Missing events không giải thích được hoặc duplicate side effects |
| Confirms/returns | Phân biệt ACK, NACK, UNKNOWN, NO_ROUTE, 404 | Coi `basicPublish` return là bằng chứng đã lưu |
| Consumer | Manual ACK sau commit; redelivery idempotent | ACK trước commit hoặc retry không giới hạn |
| Quorum/failover | Sau dừng một node staging còn majority, recovery đạt mục tiêu | Quorum mất, force recovery không có runbook |
| DLQ | Poison messages nằm ở DLQ, có owner/replay gate | Purge/dead-letter loop không kiểm soát |
| Monitoring | Alert fire, dashboard hiển thị đủ broker/app/business | Scrape thiếu mà vẫn kết luận “healthy” |
| Runbooks | Preflight, action, STOP, verify, rollback rõ | Chỉ viết “restart” hoặc “xóa backlog” |
| Security | Secret references/ACL/TLS chuẩn, không lộ credential | Tài liệu chứa passwords/keys hoặc yêu cầu tắt TLS |
| Evidence | Có timestamps, versions, snapshots và reviewer | Chỉ tuyên bố PASS không có bằng chứng |

## 14. Bài tập bàn giao: cho một đội không tham gia xây dựng

Một tài liệu vận hành được đánh giá tốt nhất bằng việc **người khác dùng được mà không cần tác giả giải thích miệng**.

### 14.1. Tổ chức buổi handover 45–60 phút

- **10 phút:** trình bày topology message flow, exchange/binding/queue/replicas và event contract.
- **10 phút:** chạy read-only inventory; người nhận tìm đúng vhost, queue depth, policies và DLQ.
- **10 phút:** đưa một incident giả lập “publisher NO_ROUTE”; người nhận chỉ ra nguyên nhân, runbook và cách bảo vệ outbox.
- **10 phút:** đưa incident “worker crash sau commit trước ACK”; người nhận giải thích redelivery/idempotency và hậu kiểm DB.
- **10 phút:** thực hành phát hiện một node quorum-critical, quyết định **STOP maintenance**.
- **5–10 phút:** ghi gap, người chịu trách nhiệm và ngày cập nhật.

**Không cung cấp mật khẩu thật trong buổi bàn giao.** Người nhận truy cập qua RBAC/secret manager hoặc dùng môi trường lab đã tách biệt.

### 14.2. Mẫu phiếu ký nhận tài liệu

```text
Document revision:                   ____________
Topology owner:                      ____________
Service/business owner:              ____________
Broker/on-call owner:                ____________
Data retention/DLQ owner:            ____________
Incident matrix reviewed by:         ____________
Runbooks validated in staging:       ____________
Last game day date:                  ____________
Known gaps/limitations:              ____________
RTO/RPO approvals (if any):          ____________
Next review due:                    ____________
Approved for handover?               YES / NO
Ticket / link to evidence:           ____________
```

Chỉ đánh dấu **“Approved”** sau khi cả **service owner** và **broker/on-call owner** đồng ý phạm vi và trách nhiệm. Nếu thiếu quyền xem logs/metrics hoặc chưa rõ cách phục hồi dữ liệu, bàn giao phải ghi **BLOCKED** kèm owner để khắc phục.

## 15. Kiểm tra kiến thức cuối bài

**Câu 1.** Một queue có `consumers=0` nhưng vẫn có 25 message trong DLQ. Có phải tài nguyên không còn dùng?

> **Không.** DLQ có thể cố ý chờ xử lý thủ công. Cần data owner/retention/replay procedure trước khi quyết định xóa.

**Câu 2.** Đã bật publisher confirms, không cần `mandatory/basic.return` nữa?

> **Sai.** Broker có thể confirm publication unroutable. `basic.return` giúp phát hiện `312 NO_ROUTE` khi exchange tồn tại mà không route được.

**Câu 3.** Có ba nodes trong RabbitMQ cluster, nên mọi quorum queue chắc chắn chịu được mất một node?

> **Chưa đủ thông tin.** Cần xác nhận **replica set** của từng queue, members online và majority; số cluster nodes không tự quyết định queue membership.

**Câu 4.** Dùng `basicNack(requeue=true)` 50 lần với quorum queue RabbitMQ 4.4, delivery-limit mặc định 20 tự bảo đảm vào DLQ?

> **Không.** Từ RabbitMQ 4.3, explicit `basic.nack` requeue không làm tăng delivery-count theo semantics mới; phải có retry budget/backoff riêng, hoặc chọn chính sách khác đã kiểm chứng.

**Câu 5.** Vì sao policy `dead-letter-strategy=at-least-once` không thể bật tùy ý cho mọi queue?

> Nó áp dụng trong các điều kiện nhất định của quorum source queue, cần phối hợp overflow và resource headroom. Destination không confirm có thể khiến source giữ dead-letter messages, áp lực tăng và transfer vẫn có thể duplicate.

**Câu 6.** Export definitions có đủ để phục hồi backlog 100.000 messages sau khi xóa queue?

> **Không.** Export definitions lưu topology/config, **không** chứa message bodies. Cần nguồn replay/backup data được kiểm chứng.

**Câu 7.** Node A đang quorum-critical và runbook bảo trì định dừng A để upgrade. Xử lý?

> **STOP**. Phục hồi replica/majority trước, đánh giá lại ở target node. Không force-delete Pod hoặc reset node để vượt kiểm tra.

**Câu 8.** Sau incident, `messages_ready=0` nhưng `messages_unacknowledged=200`. Có thể xác nhận backlog cleared không?

> **Không.** Vẫn còn 200 deliveries chưa ACK. Cần chờ ACK/commit hoặc xử lý recovery, không chỉ dựa ready count.

**Câu 9.** Khi on-call thấy broker memory alarm, việc đầu tiên nên làm là nâng watermark sát memory limit?

> **Không.** Xác định node, footprint, connection count, ready/unacked và cgroup headroom; giảm ingress/tăng capacity đúng nút cổ chai.

**Câu 10.** Vì sao runbook phải ghi cả `STOP/rollback condition`?

> Để người vận hành biết **khi nào không được tiếp tục**. Một thao tác có thể gây mất quorum, xóa dữ liệu hoặc tăng duplicate dù các lệnh đều chạy thành công.

**Câu 11.** Hai workers xử lý cùng một queue có bảo đảm mỗi event chỉ gây một DB transaction không?

> **Không tự động.** Delivery thường tới một consumer tại một thời điểm, nhưng redelivery/retry có thể dẫn tới xử lý lại. Cần idempotency theo eventId trong DB.

**Câu 12.** Có thể đánh giá hoàn thiện tài liệu chỉ bằng việc đầy đủ sơ đồ và bảng lệnh không?

> **Chưa.** Cần owner, version, nguồn sự thật, test evidence, quyền truy cập, runbook khả thi, rollback và một đội khác xác nhận có thể sử dụng.

### Bài thực hành mở rộng — tự chấm theo thang 100

| Tiêu chí | Điểm tối đa |
| --- | ---: |
| Topology as-built đầy đủ exchange/queue/binding/replica/vhost | 20 |
| Owner, ACL, source of truth, message contract | 15 |
| Xác định publisher confirms, consumer ACK, retry/DLQ, idempotency | 15 |
| Ma trận sự cố có triage, evidence, severity, STOP | 20 |
| Runbooks có preflight, safe action, verify, rollback | 15 |
| Game day có PASS/FAIL và bằng chứng đối soát | 10 |
| Handover, ownership và review cadence | 5 |
| **Tổng** | **100** |

**Gợi ý nghiệm thu:** từ **85/100** và **không** có lỗi chặn về data integrity/security/quorum/rollback mới đề xuất bàn giao. Đây chỉ là **rubric đào tạo**, không phải chứng nhận production từ RabbitMQ.

## 16. Checklist cuối cùng và lịch bảo trì tài liệu

### 16.1. Checklist trước khi đóng bài

- [ ] Có tài liệu định danh cluster, vhost, RabbitMQ version, owner, link dashboard/alerts.
- [ ] Sơ đồ luồng xử lý bao gồm publisher, exchange, routing key, main queue, workers, DLX/DLQ.
- [ ] Sơ đồ node/zone/PVC, queue type và replica membership được kiểm chứng từ runtime.
- [ ] Resource inventory có name, type, durable, binding, policy, user/permission và nguồn cấu hình.
- [ ] Publisher contract có outbox, mandatory returns, correlated confirms và cách xử lý UNKNOWN.
- [ ] Consumer contract có manual ACK sau DB commit, prefetch và idempotency theo eventId.
- [ ] Retry có backoff, attempt budget, DLQ owner; không NACK-requeue vô hạn.
- [ ] Quorum delivery-limit/DLX strategy được ghi theo version và policy hiệu lực.
- [ ] SLO, resource limits/headroom, backlog recovery time và failover capacity có số đo.
- [ ] Dashboard có queue ready/unacked, consumers, ACK/redelivery/DLQ, confirms và node alarms.
- [ ] Incident matrix gồm 404/312/403/406, consumer, retry/DLQ, resource alarms, quorum, TLS và FD.
- [ ] Runbooks ghi lệnh read-only, preflight, người duyệt tác động, STOP/verify/rollback.
- [ ] Game day staging có bằng chứng và kết luận, không fault-inject production.
- [ ] Handover được on-call/owner phê duyệt; không để secret/PII trong tài liệu.
- [ ] Lịch review và người chịu trách nhiệm được ghi rõ.

### 16.2. Khi nào phải cập nhật tài liệu?

| Sự kiện | Điều cần sửa |
| --- | --- |
| Thêm/bớt queue/exchange/binding | Sơ đồ topology, inventory, route matrix và owner |
| Chuyển classic → quorum hoặc đổi replica count | Queue semantics, quorum health check, capacity/runbook |
| Đổi publisher/consumer Java/Spring AMQP version | Confirm/return/ACK/recovery behaviors đã kiểm thử |
| Thay vhost/user/TLS/ACL | Security matrix, connection endpoints, secret references |
| Thay DLX, delivery limit hoặc retry | Error policy, DLQ ownership, game day và incident matrix |
| Thay Kubernetes Operator/VM/node storage | Rolling upgrade, PDB/preStop, data directory/PVC recovery |
| Thay SLO/retention/prefetch/concurrency | Capacity, alert thresholds và data processing contract |
| Mỗi incident P0/P1 | RCA findings, test tái hiện, prevention action và version mới |
| Định kỳ mỗi quý (ví dụ) | Rà runtime drift, runbook ownership, hết hạn certificates, dashboard |

**Ghi nhớ:** Tài liệu topology là **bản đồ hệ thống**, ma trận sự cố là **cách suy luận khi có triệu chứng**, còn runbook là **quy trình hành động có kiểm chứng**. Bộ ba chỉ thật sự hữu ích khi phản ánh trạng thái broker đang chạy, có owner và bằng chứng, bảo vệ publisher confirms/consumer ACK/DB commit, tôn trọng quorum, và nói rõ **khi nào phải dừng thay đổi** để tránh mất dữ liệu.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): capacity, cluster, limits, backup/security và day-two operations.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): health stages, node/queue metrics, broker diagnostics.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics`, `/metrics/detailed` và queue metric families.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI/HTTP API, vhost/queue/exchange inventory.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): queue/exchange/binding details và node status.
- [RabbitMQ — Schema Definitions Export and Import](https://www.rabbitmq.com/docs/definitions): export topology, giới hạn definitions và thông tin nhạy cảm.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): pending/unknown publish, manual ACK/NACK, redelivery.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, delivery-limit, `basic.nack` từ 4.3 và at-least-once DLX điều kiện.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, routing, dead-letter conditions và policy.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer limits, `global=false` và khác biệt 4.3.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarm và publisher backpressure.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): network partitions và quorum member health.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, quorum-critical checks, graceful maintenance.
- [RabbitMQ — rabbitmqctl CLI](https://www.rabbitmq.com/docs/man/rabbitmqctl.8) và [rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): cấu hình/trạng thái và lệnh read-only.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate, @RabbitListener, channel management, confirmations và error handling.
