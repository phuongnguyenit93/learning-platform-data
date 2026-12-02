# Quy trình xử lý sự cố có bằng chứng và tránh purge dữ liệu tùy tiện

> **Chương:** Chẩn đoán sự cố  
> **Ngữ cảnh:** Hệ thống RabbitMQ truyền message bất đồng bộ qua exchange, queue, binding, consumer Java hoặc Spring AMQP; có publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, giới hạn tài nguyên và cụm nhiều node.  
> **Mục tiêu vận hành:** Chẩn đoán dựa vào bằng chứng, giảm tác động và bảo vệ dữ liệu/khả năng phục hồi. Một đồ thị queue depth trở về 0 **không** có nghĩa sự cố đã được giải quyết.
>
> Các lệnh minh họa dùng trên môi trường được cấp quyền, phải kiểm tra phiên bản RabbitMQ, virtual host và mục đích trước khi chạy. Phần có thao tác xóa/reset được đánh dấu nguy hiểm và chỉ để giải thích **safety gate**, không phải quy trình mặc định. Không chạy diễn tập phá hoại trên production.

## 1. Tình huống: queue tăng vọt và đề xuất “purge cho sạch”

Một ngày cao điểm, `orders.created.q` có lượng message chờ xử lý tăng nhanh. Grafana báo `messages_ready` vượt ngưỡng. Một người vận hành đề xuất:

```text
"Queue đang gần một triệu message. Purge đi rồi deploy lại consumer,
đồ thị về zero là ổn."
```

Nhưng những message này có thể là **đơn hàng đã được xác nhận tiếp nhận** bởi publisher confirms, chưa được xử lý do database chậm. Purge có thể loại chúng khỏi queue mà không chuyển qua DLQ, không xin ý kiến nghiệp vụ và không có bản để phát lại. Khi khách hàng hỏi vì sao đơn hàng không được xử lý, dashboard đã không còn bằng chứng đầy đủ.

Một nhóm khác điều tra theo thứ tự:

1. Ghi **mốc sự cố, phạm vi tác động, bằng chứng hiện trạng và owner**.
2. Kiểm tra broker/cluster health, queue type, ready/unacked, số consumers, ACK rate, DLQ và publisher confirms.
3. Phát hiện consumer bị lỗi truy cập database sau thay đổi secret; broker vẫn hoạt động bình thường.
4. Sửa secret theo quy trình, khôi phục consumers, giữ nguyên event IDs và xử lý backlog có kiểm soát.
5. Đối soát producer outbox, queue/DLQ và business commits; chỉ đóng sự cố khi không còn event IDs chưa được giải thích.

**Kết quả khác nhau:** phương án purge làm triệu chứng biến mất nhưng có thể gây mất dữ liệu; phương án dựa trên bằng chứng giải quyết nguyên nhân và giữ được khả năng kiểm toán.

### Câu hỏi trọng tâm

- Message đang **chờ xử lý**, **đang được xử lý**, **đã dead-letter**, **đang retry**, hay **đã thật sự hoàn tất nghiệp vụ**?
- Queue chứa message nào? Có dữ liệu quan trọng, sự kiện có thể dựng lại hay telemetry được phép bỏ?
- Có cách giảm tốc producer, tăng an toàn consumer hoặc chuyển lỗi sang vùng cô lập thay vì xóa không?
- Nếu phải xóa do chính sách hoặc tình huống khẩn cấp, **ai phê duyệt**, bản ghi nào chứng minh phạm vi, và cách phục hồi/đối soát là gì?

## 2. Mục tiêu học tập

Sau bài học, người học có thể:

1. Áp dụng quy trình incident response **phát hiện → phân loại → bảo vệ → thu bằng chứng → giả thuyết → thử nghiệm → khôi phục → đối soát → hậu kiểm**.
2. Phân biệt triệu chứng RabbitMQ với nguyên nhân ở producer, consumer, DB, mạng, TLS hoặc cấu hình topology.
3. Đọc `messages_ready`, `messages_unacknowledged`, consumers, publish/deliver/ack/redeliver rates, quorum health, resource alarms và DLQ.
4. Thu thập bằng chứng CLI/metrics/logs theo hướng **read-only**, có timestamp và không lộ secret/message nhạy cảm.
5. Mô tả chính xác purge queue làm gì, không làm gì, và vì sao không thể coi purge là rollback.
6. So sánh các giải pháp an toàn hơn: backpressure, sửa consumer, scale có giới hạn, sửa routing/retry, cách ly poison messages và replay có idempotency.
7. Lập **safety gate** cho purge/delete/TTL/overflow/force recovery, bao gồm ownership, approval, event ledger, RPO/RTO, DR và giám sát.
8. Xây dựng runbook cho disk alarm, backlog, retry storm, DLQ, publisher confirm timeout, mất quorum, nghi ngờ duplicate/mất message.
9. Viết producer/consumer Java/Spring AMQP đáp ứng at-least-once delivery, publisher confirms, ACK sau commit và event IDs ổn định.
10. Chứng minh một sự cố đã được giải quyết bằng **đối soát kết quả nghiệp vụ**, không chỉ bằng đồ thị queue depth.

## 3. Nguyên tắc xử lý sự cố: bảo toàn lựa chọn trước khi sửa

Trong incident, thao tác tốt thường là thao tác **có thể quay lại** và **không phá hủy bằng chứng**.

| Mức độ | Ví dụ | Có thể làm ở pha nào? |
| --- | --- | --- |
| **Quan sát / read-only** | Metrics, logs, status, queue arguments, cluster/quorum status | Ngay từ đầu với quyền phù hợp |
| **Giảm tác động có kiểm soát** | Rate limit producer, tạm dừng luồng test, restore consumer credential | Sau khi xác định phạm vi và owner |
| **Thay đổi runtime có rủi ro** | Scale consumers, đổi prefetch, điều chỉnh policy TTL/overflow, chuyển routing | Sau hypothesis/test, đánh giá tác động dữ liệu |
| **Can thiệp cluster-critical** | Restart node quorum-critical, force recovery, reset node, forget member | Chỉ theo runbook/duyệt riêng, cần chuyên gia |
| **Phá hủy dữ liệu** | Purge queue, delete queue/vhost, drop DLQ, xóa PVC, xóa outbox rows | Mặc định **không thực hiện**; chỉ sau safety gate nghiêm ngặt |

**Ưu tiên giữ message hơn giữ dashboard xanh.** Trong hệ thống orders/payments, một queue chậm có thể là triệu chứng cần khắc phục, còn message chưa xử lý vẫn là nghĩa vụ nghiệp vụ.

### Thứ tự ưu tiên thực tế

1. Bảo vệ con người, an toàn hệ thống và tuân thủ pháp lý nếu có.
2. Dừng hoặc giảm **tổn thất đang diễn ra** bằng biện pháp nhỏ, có giám sát.
3. Giữ nguyên dữ liệu, metadata, evidence và đường phục hồi.
4. Cô lập fault domain, tìm nguyên nhân với giả thuyết kiểm chứng được.
5. Khôi phục luồng xử lý có kiểm soát, đo tác động/duplicate/data loss.
6. Đối soát SLO/RPO/RTO và đóng incident với bằng chứng.

Việc **tạm dừng producer** cũng là thay đổi có tác động: có thể khiến HTTP API từ chối đơn hoặc timeout; cần lựa chọn backpressure/queueing/outbox theo nghiệp vụ, không “stop all producers” theo phản xạ.

## 4. Phân biệt ba mặt phẳng: broker, ứng dụng và nghiệp vụ

```mermaid
flowchart TD
    P[Producer / transactional outbox] -->|basic.publish| EX[Exchange / routing]
    EX --> Q[(RabbitMQ queue)]
    Q --> C[Consumer / retry controller]
    C --> DB[(Business database)]
    C -->|basic.ack after commit| Q
    P -.->|Publisher confirm / return| EX
    Q -.->|dead-letter when configured| DLQ[(DLQ / quarantine)]
    OBS[Observability] -.-> P
    OBS -.-> Q
    OBS -.-> C
    OBS -.-> DB
```

- **Broker plane:** RabbitMQ nodes, queues, replication, listeners, resource alarms, flow control.
- **Application plane:** producer connection, confirms/returns, consumer ACK, retry/backoff, connection recovery.
- **Business plane:** đơn hàng có được ghi? Chuyển khoản có bị lặp? Event nào chưa được commit? Tuân thủ retention?

Một thành phần có thể xanh trong khi thành phần khác đỏ:

```text
RabbitMQ AMQP port: reachable
Cluster status: 3 nodes connected
Quorum queue: 3/3 replicas online
Queue ready: 125,000
Consumer count: 8
Consumer ACK rate: 0
Database credentials: expired

=> Broker healthy, business pipeline unhealthy.
=> Purge queue sẽ xóa chứng cứ công việc chờ xử lý.
```

### Các câu hỏi kiểm chứng

- Producer nhận confirms cho những event IDs nào?
- Queue có binding/routing đúng không? Có mandatory returns?
- Consumer đã **ACK** bao nhiêu? Trạng thái **unacked** thế nào?
- Consumer đã **COMMIT DB** những event IDs nào?
- Bao nhiêu event được đưa sang DLQ/retry? Có thể replay an toàn?
- Broker/cluster có resource alarm/quorum loss nào?
- SLO xử lý end-to-end có đáp ứng, hay chưa?

## 5. Phân loại mức độ sự cố theo tác động, không chỉ queue depth

| Severity minh họa | Dấu hiệu | Ưu tiên |
| --- | --- | --- |
| **SEV-1** | Nghi ngờ mất message đã được confirm, thanh toán trùng, quorum toàn luồng critical mất, disk full đe dọa data | Incident commander, đóng băng thao tác phá hủy, bảo vệ dữ liệu và kiểm toán |
| **SEV-2** | Backlog age vượt SLO, nhiều consumers fail, resource alarm kéo dài, DLQ critical tăng nhanh | Xác minh pipeline, khôi phục throughput có kiểm soát |
| **SEV-3** | Một queue nội bộ không critical chậm, có recovery và chưa vượt SLO | Triage, giảm ảnh hưởng, xử lý trong thời hạn |
| **Maintenance** | Queue test tạm, không chứa dữ liệu thật; đã xác minh ownership và retention | Thay đổi theo change process, vẫn cần evidence |

**Severity không thể suy ra từ con số một triệu message**: 1 triệu telemetry events có thể rẻ hơn 10 events thanh toán. Cần owner, data class, business impact và SLO.

### Phạm vi tác động

Xác định:

- Một queue hay cả vhost?
- Một node hay toàn cluster? Một availability zone hay nhiều?
- Một consumer group hay mọi clients?
- Events nào bị ảnh hưởng từ thời điểm nào?
- Dữ liệu được phép trễ bao lâu? Có thứ tự theo aggregate không?
- Có event IDs đã được confirm nhưng chưa commit?
- Có tác động lên khách hàng hoặc nghĩa vụ pháp lý không?

## 6. Ai được quyết định thao tác phá hủy?

| Vai trò | Quyền và trách nhiệm điển hình |
| --- | --- |
| **Incident commander (IC)** | Điều phối sự cố, ghi quyết định, quản lý communication, stop/go gates |
| **RabbitMQ/SRE owner** | Đánh giá broker, quorum, storage, topology, hiệu lực lệnh |
| **Application owner** | Xác định confirms, consumer ACK, retry, idempotency, impact với release |
| **Data/business owner** | Xác nhận loại dữ liệu, RPO, hậu quả mất message và phê duyệt deletion |
| **Database owner** | Business commit ledger, transactions, outbox, khả năng replay |
| **Security/compliance** | Incident liên quan dữ liệu nhạy cảm, retention, quyền truy cập, audit |
| **On-call executor** | Chạy đúng lệnh đã duyệt trên đúng cluster/vhost/queue, ghi evidence |

Một người có quyền CLI **không đồng nghĩa có thẩm quyền chấp nhận mất dữ liệu**. Cần tách "có thể thực thi" và "được phép ra quyết định".

### Four-eyes principle

Với purge/delete/reset ở production, tổ chức nên yêu cầu tối thiểu:

1. Người yêu cầu cung cấp chứng cứ và lý do.
2. Data owner duyệt phạm vi và mất dữ liệu có thể xảy ra.
3. SRE/Platform duyệt tính an toàn kỹ thuật/quorum.
4. Executor xác minh lại target trước thao tác.
5. IC ghi timestamp, quyết định, rollback/compensation plan và follow-up.

Mức phê duyệt cụ thể do chính sách tổ chức quyết định, nhưng **không để cron script tự purge queue critical vì ngưỡng depth**.

## 7. Dòng thời gian incident: mỗi sự kiện phải kiểm toán được

```text
2026-11-28 10:02:00+07  Alert: oldest pending event age > 5m
2026-11-28 10:03:14+07  IC acknowledged; SEV-2, affected vhost orders
2026-11-28 10:04:05+07  Snapshot: queue ready/unacked, consumers, alarms
2026-11-28 10:05:31+07  Correlated DB error starts at 10:00:40
2026-11-28 10:07:10+07  Hypothesis: consumer cannot authenticate DB
2026-11-28 10:10:00+07  Dry-run: repaired credential on one canary
2026-11-28 10:12:20+07  Consumer ACK rate + DB commits resume
2026-11-28 10:18:00+07  Controlled scale; backlog age falling
2026-11-28 10:39:00+07  Outbox/committed event reconciliation PASS
2026-11-28 10:42:00+07  IC closed mitigation; postmortem scheduled
```

Đây chỉ là **timeline minh họa**. Trong sự cố thật, lấy mốc thời gian từ monitoring logs và thay đổi deployment; phân biệt timezones, đồng bộ NTP, clock skew và độ trễ scrape.

### Một evidence entry nên có

```yaml
incident: "INC-EXAMPLE-20261128"
collected_at_utc: "2026-11-28T03:04:05Z"
collected_by: "oncall-platform"
environment: "prod"
cluster: "orders-rmq"
vhost: "orders"
queue: "orders.created.q"
source: "rabbitmqctl-list_queues-and-prometheus"
observation:
  messages_ready: 125000
  messages_unacknowledged: 0
  consumer_count: 8
  ack_rate_per_second: 0
  broker_alarms: []
hypothesis: "consumer downstream DB authentication error"
confidence: "under-investigation"
proposed_action: "repair consumer credentials on canary; NO PURGE"
approval_ticket: "INC-EXAMPLE"
secret_values_included: false
```

Lưu **giá trị quan sát và mốc thời gian**, không chỉ screenshot. Snapshot không xác nhận nguyên nhân; nó giúp thử/loại trừ giả thuyết.

## 8. Quy trình xử lý sự cố theo cổng kiểm soát

```mermaid
flowchart TD
    A[Alert / user report] --> B[Identify impact, owners, SLO]
    B --> C[Preserve evidence and data]
    C --> D[Read-only broker/app/DB triage]
    D --> E{Hypothesis supported?}
    E -->|No| D
    E -->|Yes| F[Choose reversible mitigation]
    F --> G[Test canary / narrow blast radius]
    G --> H{Technical and business checks pass?}
    H -->|No| I[Stop, rollback reversible change]
    I --> D
    H -->|Yes| J[Progressive recovery + monitoring]
    J --> K[Reconcile IDs, duplicates, DLQ, outcomes]
    K --> L{RPO/RTO/SLO and audit PASS?}
    L -->|No| D
    L -->|Yes| M[Close incident, postmortem]
    F -.-> X{Requires destructive purge/delete?}
    X -->|Yes| Y[Independent data-safety approval gate]
    Y --> J
```

Các thao tác không phá hủy vẫn cần đánh giá: tăng số consumers có thể quá tải DB; giảm publish rate có thể gây lỗi HTTP upstream. **Giảm blast radius** và **đo sau mỗi thay đổi** quan trọng hơn số lệnh được chạy.

### Bốn cổng quan trọng

- **Gate 1 — Evidence:** chưa có queue type, ready/unacked, consumer state và business impact thì chưa chỉnh dữ liệu.
- **Gate 2 — Hypothesis:** một hành động phải giải thích được nó tác động đến nguyên nhân nào.
- **Gate 3 — Data safety:** bất kỳ thao tác xóa/phá vỡ replication phải được review riêng.
- **Gate 4 — Recovery proof:** metric queue depth về 0 chưa đủ; cần producer/consumer/business reconciliation.

## 9. Thu bằng chứng an toàn: ưu tiên read-only

Một bộ chẩn đoán đầu tiên từ CLI RabbitMQ:

```bash
# Chạy trên node/management host được cấp quyền, với Erlang cookie phù hợp.
# Không truyền credential bằng argv; ví dụ vhost/queue chỉ minh họa.
rabbitmq-diagnostics -q status
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q listeners
rabbitmqctl cluster_status

# Tập trung vào một vhost và các counters cần điều tra.
rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders \
  source_name destination_name destination_kind routing_key
rabbitmqctl list_policies -p orders

# Với quorum queue được xác định:
rabbitmq-queues quorum_status -p orders orders.created.q
```

Một số field/cú pháp thay đổi theo RabbitMQ phiên bản và queue type; chạy `--help` để xác minh. Không thu mọi object trên cluster quá lớn liên tục vì Management API/per-object metrics cũng tạo chi phí.

### Tại sao cần ghi cả queue type?

Một durable classic queue **không tự động replicated**. Quorum queue có leader/members/majority; stream có log/offset/retention khác. Cùng chỉ số `messages_ready=100000` nhưng kế hoạch phục hồi và data safety có thể rất khác.

### Lệnh đọc nhưng cũng cần cẩn trọng

`rabbitmqctl list_connections`, `list_channels` hoặc truy vấn Management API có thể xuất metadata nhạy cảm (client IP, user names, internal topology). Chỉ lưu phần tối thiểu theo policy. Không sử dụng API `get messages` ở production như công cụ “xem thử vài message” nếu chưa hiểu tùy chọn ACK/requeue và tác động side effect.

## 10. Bằng chứng phải đến từ nhiều nguồn độc lập

| Nguồn | Chứng minh được | Giới hạn |
| --- | --- | --- |
| RabbitMQ node diagnostics | Alarms, listeners, runtime, node membership | Không chứng minh DB COMMIT |
| Queue metrics | Ready/unacked, consumers, publish/deliver/ack rates | Không phân biệt hoàn tất business với ACK lỗi |
| Quorum/stream diagnostics | Leader/member/offset trạng thái | Không thay business event ledger |
| Producer confirms/outbox | Event nào đã confirm, retry/in-doubt | Confirm không phải consumer success |
| Consumer logs/metrics | Exception, processing latency, ACK/retry | Logs có thể thiếu do crash hoặc sampling |
| Database ledger | Business event IDs đã commit | Cần so với producer events và DLQ |
| DLQ/quarantine records | Messages bị loại khỏi luồng chính | Chưa kết luận đã xử lý hoặc đã mất |
| Infrastructure | CPU/RAM/disk IOPS, network, PVC/OS events | Tài nguyên khỏe không bảo đảm routing |
| Change/audit timeline | Config, deployment, secret rotation | Tương quan thời gian chưa phải nguyên nhân |

**Mỗi kết luận quan trọng nên có hai mặt bằng chứng**: ví dụ "consumer không ACK do DB lỗi" cần RabbitMQ ACK rate bằng 0 **và** consumer DB failure/trace cùng thời điểm; "đã khôi phục" cần ACK rate hồi phục **và** DB ledger đối soát.

## 11. Thu thập metrics theo thời gian, không nhìn một ảnh chụp

Một giá trị tức thời có thể gây hiểu nhầm:

- `ready=0` vì consumer **đang giữ rất nhiều unacked**, không phải xử lý xong.
- `ready=0` vì queue vừa bị purge, không phải publish ngừng.
- `consumers=10` nhưng tất cả bị block ở DB; tốc độ ACK vẫn gần 0.
- `publish/s=1000` nhưng queue được định tuyến tới ba destinations; xử lý workload nhân lên.
- `redeliver/s` cao vì crash/requeue tight loop, không phải throughput hữu ích.
- `unacked=0` vì consumer dùng auto-ack, có thể mất message khi business lỗi.
- DLQ chỉ số 0 vì DLX chưa được cấu hình hoặc DLQ không tồn tại.
- Disk free tăng sau một thao tác không chứng minh message đã được lưu nơi khác.

### Cửa sổ quan sát

Ghi ít nhất:

1. Trước thời điểm alert.
2. Mốc change/deployment gần nhất.
3. Tốc độ tăng/giảm backlog theo cửa sổ đủ dài.
4. Producer publish confirmed vs returned/nacked/in-doubt.
5. Consumer deliver, ACK, redeliver và commits.
6. Queue/DLQ routing, TTL, overflow và delete events.
7. Disk/network/memory/per-node resource alarms.
8. Ảnh hưởng lên p95/p99 processing latency và oldest uncommitted event age.

**Không lấy metric label event ID**: gây cardinality explosion. Dùng ledger/database/traces chứa event IDs ở storage phù hợp.

## 12. Đọc chính xác trạng thái message trong RabbitMQ

| Trạng thái | Ý nghĩa thực tế | Bẫy dễ gặp |
| --- | --- | --- |
| **Ready** | Message sẵn trong queue để được giao cho consumer | Không có nghĩa chưa từng được deliver |
| **Unacknowledged** | Broker đã giao và đang chờ consumer ACK/NACK | Có thể redeliver khi channel/connection đóng |
| **Delivered/Redelivered counters** | Lần giao, số lần có dấu hiệu giao lại | Không phải số **unique business events** |
| **Acknowledged** | Consumer đã ACK delivery với broker | ACK có thể trước business COMMIT nếu code sai |
| **Dead-lettered** | Message được chuyển theo DLX/queue policy khi điều kiện xảy ra | Đích không được bảo đảm nếu topology/strategy sai |
| **Expired** | TTL đạt và queue xử lý expiration | Không thể giả định message sẽ lưu ở DLQ nếu không cấu hình |
| **Dropped/rejected by limits** | Queue length/overflow/routing dẫn đến không giữ message | Broker phải được cấu hình/giám sát đúng |
| **Publisher confirmed** | Broker đã phản hồi confirm theo publish attempt | Không đồng nghĩa consumer đã COMMIT |
| **Returned** | Mandatory publish không route được (với điều kiện tương ứng) | Confirm ACK có thể vẫn xảy ra |
| **In-doubt publish** | Client không xác định outcome sau timeout/disconnect | Retry nên dùng **stable logical event ID** |

**At-least-once delivery có thể tạo duplicate**. Nếu consumer COMMIT DB rồi chết trước ACK, broker có thể giao lại message. Đừng dùng `redelivered` flag đơn lẻ làm logic dedup; dùng event ID và unique constraint/idempotency ledger.

## 13. Vì sao `messages_ready` và `messages_unacknowledged` phải xem cùng nhau?

Ví dụ queue có:

```text
messages_ready          = 0
messages_unacknowledged = 800
consumers               = 20
consumer prefetch       = 40
consumer ACK rate       = 0
```

Queue depth hiển thị "ready=0" nhưng **800 deliveries đang bị giữ**; consumer có thể treo, chờ DB hoặc ACK chậm. Nếu chạy purge, thường **không xóa những deliveries đang unacked**; khi consumers disconnect, chúng có thể quay về ready để giao lại.

Ngược lại:

```text
messages_ready          = 200000
messages_unacknowledged = 0
consumers               = 0
```

Đây thường là vấn đề subscriber/listener không có hoặc queue đã tích lũy chờ; cần tìm tại sao không có consumers, không tự coi 200.000 message là "rác".

### Ước lượng throughput hữu ích

```text
publish_in_rate  = 800 messages/s
consumer_ack_rate = 500 messages/s

net_growth ≈ +300 messages/s (simple single-queue approximation)
after 10 minutes ≈ 180,000 additional queued messages
```

Công thức chỉ là **ước lượng** khi các counters phù hợp cùng một queue/vhost và không có TTL/drop/DLX/multiple destinations. Nếu TTL hoặc overflow đang xóa message thì depth tăng chậm/giảm **không chứng minh xử lý thành công**.

## 14. Chứng cứ phải có “chain of custody” tối thiểu

Khi nghi mất message hoặc có thao tác phá hủy:

- Ghi thời gian và người tạo evidence.
- Ghi nguồn, cluster ID/vhost/queue, version và môi trường.
- Giữ nguyên bản raw đã **redact** theo policy và checksum nếu cần điều tra pháp lý.
- Snapshot cả trước và sau thao tác; không chỉnh sửa hình/log nguồn mà không đánh dấu.
- Tách **fact** (counter, logs, event ID) và **hypothesis** (DB timeout gây backlog).
- Lưu change ticket/approvals/commands và target nhận diện rõ.
- Bảo vệ retention và quyền truy cập evidence theo data classification.
- Không giữ payload chứa PII quá mức cần thiết; hạn chế người xem.
- Đồng bộ thời gian UTC/múi giờ và ghi offset.

### Mẫu bảng fact → hypothesis → test

| Fact | Hypothesis | Phép kiểm chứng rẻ/an toàn | Kết luận |
| --- | --- | --- | --- |
| `ready` tăng, `ACK/s=0` | Consumer lỗi | App error logs + registration + DB health | Cần evidence app |
| Disk alarm và broker block publish | Disk headroom thấp | Disk free, growth trend, queue retention | Không purge |
| Quorum 1/3 online | Mất majority | Per-queue members + node/network status | Không restart nodes còn sống |
| Return rate tăng | Missing binding | Diff definitions/bindings, test exchange riêng | Sửa topology có duyệt |
| DLQ tăng rất nhanh | Poison message/retry storm | Sample metadata bằng approved flow, exception types | Cô lập class lỗi |
| Confirm timeout nhưng queue still processes | Network/ack ambiguity | Correlate stable event IDs, outbox/ledger | Outcome IN_DOUBT |

Đổi hypothesis khi bằng chứng mới xuất hiện. Không chọn trước một nguyên nhân rồi chỉ thu log hỗ trợ nó.


## 15. Resource alarms: đừng purge vì thấy publisher bị chặn

RabbitMQ phát resource alarms khi bộ nhớ hoặc dung lượng disk đạt ngưỡng bảo vệ. Một phần producer connections có thể bị block hoặc chịu flow control. Khi đó:

- Publisher timeout/in-doubt **không đồng nghĩa broker làm mất message**.
- Queue depths có thể tiếp tục thay đổi trong thời gian consumers đang drain.
- Disk utilization không giảm ngay khi đã ACK vì storage backend và reclamation có quy trình riêng.
- Khi một node trong cluster thiếu tài nguyên, tác động có thể lan đến publishers/flows qua nhiều nodes.
- Tăng `disk_free_limit` xuống thấp hơn để tắt alarm thường làm giảm safety margin, không tăng disk vật lý.

### Chuỗi kiểm tra

```bash
rabbitmq-diagnostics -q alarms
rabbitmq-diagnostics -q status
rabbitmqctl cluster_status
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers
```

Kết hợp metrics disk free/IOPS/latency, node memory, ingress/ACK rates, queue byte sizes nếu có và tốc độ backlog tăng.

### Giải pháp ưu tiên

1. Kiểm tra producer bursts và consumer downtime.
2. Khôi phục consumer/downstream nếu đó là nguyên nhân.
3. Giảm tốc hoặc tạm dừng **theo scope** producer có thể kiểm soát.
4. Tăng disk capacity theo quy trình storage được hỗ trợ, không overwrite data-dir.
5. Dùng retention/TTL/overflow **đã được phê duyệt từ trước** cho luồng dữ liệu được phép bỏ.
6. Xem trạng thái các queues DLQ/retry và replicas, tránh cứu một queue bằng phá queue khác.
7. Theo dõi khi broker unblocks, confirms và end-to-end SLO phục hồi.

**Không** tự xóa `/var/lib/rabbitmq`, Docker volume hoặc PVC để giải phóng dung lượng. Quorum/stream stores và cluster identity có thể bị phá hủy.

## 16. Sizing backlog: tính bằng bytes và thời gian khôi phục

Một queue có 200.000 messages kích thước vài bytes rất khác queue 200.000 messages kích thước vài MiB.

Một cách dự toán sơ bộ:

```text
publish_rate            = 500 messages / second
average_body            = 2 KiB / message
consumer_down           = 1 hour
new_queued_messages     = 500 × 3,600 = 1,800,000
logical_payload         = 1,800,000 × 2 KiB
                        = 3,686,400,000 bytes
                        ≈ 3.43 GiB

If consumer returns at:
  publish rate = 500 msg/s
  ACK rate     = 800 msg/s
  net drain    ≈ 300 msg/s
  pure backlog drain time ≈ 1,800,000 / 300
                         = 6,000 seconds ≈ 100 minutes
```

**Dự toán đơn giản:** chưa tính headers, message storage overhead, replication, fsync, DLQ/retry, redelivery, consumers DB capacity, queue-type behavior và storage compaction. Quorum queue ba members có replicated log/network costs; không lấy 3,43 GiB làm disk đủ cho cả cluster.

### Câu hỏi sizing đúng

- Bytes nhập/giây và bytes lưu trữ mỗi destination?
- Replication/durable queue type nào?
- Bao lâu DB/downstream có thể unavailable?
- Có nhiều queues cùng nhân bản mỗi logical event?
- TTL/delivery-limit có thể xóa/dead-letter message đang chờ hay không?
- Khi consumer trở lại, **ACK rate duy trì** có lớn hơn publish rate không?
- Capacity khi một node/AZ đang offline có còn headroom?
- Cần giữ backlog bao lâu theo quy định?

**Không quyết định purge từ số message alone**; phải biết giá trị/khả năng tái tạo, tuổi dữ liệu, byte budget và SLO.

## 17. Phân biệt network lỗi với nghiệp vụ lỗi

RabbitMQ có thể nhận kết nối nhưng:

- Producer `basicPublish` đã gọi và connection mất trước confirm.
- Quorum queue chưa có majority để commit như mong muốn.
- Consumer đang mất kết nối và các messages unacked được requeued.
- AMQPS certificate rotation làm một phần clients không reconnect.
- Message đi qua exchange có binding sai và nhận mandatory returns.
- Broker disk alarm làm flow control, producer timeout.

```mermaid
flowchart TD
    A[Publisher reports failure] --> B{DNS/TCP/TLS/AMQP login?}
    B -->|Fail| NET[Network/auth runbook; preserve outbox]
    B -->|Pass| C{Publish confirm received?}
    C -->|NACK| N[Review cause; keep event pending]
    C -->|Timeout/disconnect| U[IN_DOUBT; reconcile by stable ID]
    C -->|ACK| D{Mandatory return?}
    D -->|Yes| R[Unroutable; review bindings]
    D -->|No| E[Broker accepted; check consumer/business ledger]
```

**Không thay đổi queue/DLQ khi chưa phân loại outcome**. Nếu confirm timeout, retry cùng logical event ID có thể dẫn tới duplicate; consumer phải idempotent.

## 18. Publisher confirms và mandatory returns là chứng cứ, không phải magic exactly-once

### Phân biệt ba outcome

| Outcome | Ý nghĩa | Hành động |
| --- | --- | --- |
| Confirm **ACK** + không có return | Broker đã chấp nhận publish attempt theo semantics; có thể đã route | Giữ link đến event ID; chưa coi business commit |
| Confirm **NACK** | Broker không xác nhận thành công attempt | Giữ outbox pending, retry có giới hạn |
| **Returned** với mandatory | Không route vào queue hợp lệ theo protocol routing | Sửa topology, không đánh dấu published successfully |
| **Timeout/connection loss** trước confirm | Không biết chắc broker đã nhận hay chưa | **IN_DOUBT**, đối soát và retry cùng event ID |
| ACK từ consumer | Delivery được ack về broker | Cần kiểm tra business commit nếu xử lý có side effects |

### Lưu ý với nhiều queues đích

Publish được routing tới nhiều queues có thể làm một logical event tạo nhiều copies. Một ACK của producer không chứng minh mỗi consumer group đã xử lý. Cần ledger riêng cho từng processing contract nếu ứng dụng yêu cầu.

### Không làm điều sau

- Retry bằng event ID hoàn toàn mới chỉ vì confirm timeout.
- Xóa outbox entry khi `basicPublish` trả về nhưng confirm chưa tới.
- Chỉ nhìn message count để nói “không mất event”.
- Gắn “success” vào bản ghi đơn hàng khi consumer chưa commit.
- Purge queue vì nhận quá nhiều duplicates mà không sửa idempotency.

## 19. Consumer ACK: kiểm tra thứ tự trước khi nói “đã xử lý”

Ở chế độ **manual ACK** hoặc Spring `AcknowledgeMode.AUTO` với listener đồng bộ, message thường được ACK sau xử lý thành công. Nhưng nghiệp vụ vẫn có thể sai nếu code tự ACK trước transaction commit hoặc chuyển việc cho async worker rồi return quá sớm.

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as Business DB / inbox
    R->>C: Deliver eventId=evt-104
    C->>DB: BEGIN; apply if new; COMMIT
    DB-->>C: Commit success
    C-->>R: basic.ack
    Note over C,R: Crash after DB commit but before ACK?
    R-->>C: Redelivery later
    C->>DB: Duplicate eventId detected
    DB-->>C: Already committed
    C-->>R: basic.ack
```

**At-least-once delivery** tạo được sự bảo vệ khỏi mất khi consumer lỗi trước ACK, đổi lại duplicate deliveries là bình thường. Consumer phải xử lý `eventId` ổn định, DB unique constraint và side effects có idempotency key khi gọi hệ thống ngoài.

### Spring ACK modes

| Chế độ | Khi broker coi delivery đã ACK? | Rủi ro |
| --- | --- | --- |
| AMQP `autoAck=true` / Spring `AcknowledgeMode.NONE` | Ngay khi deliver, không chờ kết quả xử lý | Crash sau deliver có thể mất nhiệm vụ |
| Spring `AcknowledgeMode.AUTO` | Container ACK khi listener đồng bộ hoàn tất thành công | Cần cấu hình retry/error handler đúng |
| Spring `AcknowledgeMode.MANUAL` | Ứng dụng tự `basicAck`/`basicNack` | Rủi ro double ACK/ACK sớm nếu code sai |

Nếu một developer xử lý asynchronous nhưng listener return trước khi CompletableFuture hoàn tất, có thể xảy ra ACK sớm **nếu framework không được cấu hình async-aware**. Không khắc phục bằng purge queue.

## 20. Retry storm và poison messages: tách lỗi tạm thời với lỗi vĩnh viễn

Khi một message có lỗi schema hoặc nghiệp vụ, consumer có thể xử lý lặp:

```text
Delivery -> exception -> basicNack(requeue=true)
         -> Delivery -> exception -> requeue=true
         -> ...
```

Hệ quả:

- CPU/log I/O tăng dù **business throughput gần 0**.
- Queue ready có thể thấp do message bị giao lại liên tục.
- `redeliver` rate cao, trong khi ACK rate thấp.
- Đẩy backlog age lên, làm consumer group không tiến.
- Ứng dụng có thể kết nối lại trong vòng lặp và tạo restart storm.
- Quorum queue có delivery limit theo version/config; khi đạt giới hạn, outcome có thể dead-letter hoặc discard tùy policy.

### Chiến lược đúng

1. Phân loại **transient** (DB downtime, HTTP 503, network) và **permanent** (invalid schema, unsupported event type).
2. Tạo bounded retry với backoff/exponential delay, không requeue tight loop.
3. Có DLX/DLQ hoặc quarantine target phù hợp, có owner và retention.
4. Cảnh báo DLQ growth và oldest DLQ message age.
5. Chỉ replay sau khi nguyên nhân được sửa và dedup được kiểm thử.
6. Thử poison message trong staging với số lần retry giới hạn.
7. Không tự tăng retry attempts vô hạn chỉ vì “message quan trọng”.
8. Xác minh dead-letter transfer semantics của queue type/policy/version, không giả định mọi route là at-least-once.

### Một bẫy

`basicNack(requeue=false)` **không có nghĩa** message tự động tới DLQ. Nó chỉ được dead-letter khi có topology/policy thỏa điều kiện; nếu không, message có thể bị discard theo semantics RabbitMQ. Cần verify DLX, queue binding, TTL và delivery limit.

## 21. DLQ là vùng giữ bằng chứng, không phải thùng rác mặc định

DLQ thường chứa:

- Message lỗi schema/validation.
- Message retry hết hạn hoặc vượt delivery limit.
- Message expired từ queue có DLX đã cấu hình.
- Message bị dead-letter vì queue length/overflow trong điều kiện phù hợp.
- Message bị reject/NACK với `requeue=false` và route DLX.

**DLQ là queue bình thường**, cần durable/replication phù hợp, storage, permission, monitoring, retention, purge controls và owner.

### Các câu hỏi trước khi replay

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Message ID và schema version là gì? | Dedup và compatibility |
| `x-death` headers nói gì? | Có thể chỉ ra hops/reason, không thay business ledger |
| Lỗi còn tồn tại không? | Replay sớm gây storm |
| Đích replay là queue/exchange nào? | Tránh loop |
| Có consumer idempotent chưa? | Tránh double-charge |
| Chạy lại từng message hay toàn batch? | Blast radius và throttling |
| Có message nhạy cảm không? | Quyền xem payload, retention |
| Ai phê duyệt và theo dõi replay? | Accountability |

**Không tự purge DLQ vì dashboard đỏ.** Nếu retention hợp pháp yêu cầu xóa, cần chứng minh phạm vi và điều kiện xóa riêng; xử lý theo data classification, không theo pressure từ SRE metric.

## 22. Quorum queue: khi mất majority, giữ dữ liệu quan trọng hơn việc ép queue online

Quorum queue dùng replication dựa trên consensus. Với **ba replicas**, majority là **hai**:

```text
3/3 members available -> normal operation
2/3 members available -> can still form majority, reduced redundancy
1/3 members available -> no majority for normal committed operations
```

Một cluster có ba RabbitMQ nodes không bảo đảm mọi queue có ba replicas; cần **kiểm tra membership của queue cụ thể**.

### Không làm trong lúc thiếu quorum

- Restart node còn đang phục vụ replicas quan trọng.
- Xóa PVC/data directory để buộc node rejoin sạch.
- `rabbitmqctl reset`/`forget_cluster_node` tùy tiện.
- Force leader recovery khi chưa đọc runbook/version-specific safety caveats.
- Purge/delete queue vì nó không trả confirm.
- Scale down cluster trong lúc replica catch-up.
- Bật auto-remediation có thể cùng lúc restart nhiều nodes.

### Hành động ưu tiên

1. Kiểm tra cluster membership, network partitions, disk/PVC và identity.
2. Kiểm tra queue leaders, members, online replicas, lag/recovery state.
3. Khôi phục network/failed node từ dữ liệu bền vững.
4. Hoãn maintenance trên nodes còn majority.
5. Khi đủ majority, test publisher confirms, redelivery/consumer ACK.
6. Đối soát outbox/consumer ledger vì một số publishes có outcome `IN_DOUBT`.

Các lệnh kiểm tra an toàn:

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics -q alarms
rabbitmq-queues quorum_status -p orders orders.created.q

# Chỉ dùng cho đánh giá maintenance, KHÔNG dùng làm liveness probe:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Purge không sửa được network partition hoặc thiếu majority.** Cố xóa dữ liệu trên replica còn sống có thể làm tình trạng nghiêm trọng hơn.

## 23. Classic queue và stream có semantics khác khi xử lý incident

| Loại | Điểm chú ý | Sai lầm dễ gặp |
| --- | --- | --- |
| Durable classic queue | Bền vững theo storage của queue/node, không tự multi-node replicated | Nghĩ cluster ba nodes = classic queue ba bản |
| Quorum queue | Leader, replicas, majority, replicated log | Restart node quorum-critical |
| Stream | Append-only log, retention, offsets/consumers có vị trí đọc khác | Dùng `purge_queue` như thể stream là queue AMQP thông thường |
| Temporary/auto-delete queue | Lifecycle có thể gắn connection/consumer | Nghĩ sự biến mất của queue tạm là data loss cần force recover |
| Dead-letter queue | Queue đích có policies/storage riêng | Coi DLQ như nơi bỏ không cần giám sát |

Với Streams, điều tra **offset, retention, stream leader/replication** và protocol-specific tools. Không dùng một runbook purge classic/quorum queue như thao tác chung cho Stream.

## 24. Những lựa chọn thay thế purge thường an toàn hơn

| Triệu chứng | Biện pháp có thể đảo ngược | Kiểm tra hậu tác động |
| --- | --- | --- |
| Consumer DB lỗi | Sửa secret/DB connectivity, canary consumer | ACK rate + business commits |
| Consumer thiếu capacity | Scale vừa đủ, benchmark prefetch/DB pool | Throughput > ingress, p99/DB headroom |
| Producer burst làm disk tăng | Rate limit/bounded publish, upstream buffering/outbox | Disk growth trend và timeout |
| Poison-message loop | Bounded retry; quarantine/DLQ có giám sát | Redeliver rate giảm, DLQ owner theo dõi |
| Binding sai | Sửa topology với change review | Mandatory returns, queue destinations |
| Disk alarm | Recover consumers, thêm disk capacity, hạn chế ingress | Alarm clear + SLO/ledger |
| Quorum thiếu majority | Khôi phục node/network/disk, không restart thêm | Replicas online + confirms |
| Credential rotation sai | Rollout canary/revert credential theo IAM process | Auth failures giảm, consumer registration |
| Schema migration sai | Dual-read/compatibility fix, replay có dedup | Event IDs reconciled |
| Event lỗi từ một tenant | Isolate tenant flow/routing theo scope | Giữ các tenants khác hoạt động |
| Retry/DLQ phình to | Sửa permanent fault, quản lý replay/retention | DLQ age + audit |

**Không phải lựa chọn nào cũng zero-risk.** Ví dụ tăng consumers không giúp khi DB pool đã đầy; thay policy TTL có thể loại message đang chờ. Mỗi biện pháp vẫn cần measurement và rollback thích hợp.

## 25. Purge queue là thao tác gì?

Với RabbitMQ queue thông thường, thao tác **purge queue** xóa các messages **đang sẵn sàng trong queue (ready)** tại thời điểm lệnh được áp dụng. Đây là **thay đổi dữ liệu**, không phải một loại "restart consumer" hay "xóa cache".

Cần phân biệt:

- **Ready:** message đang ở trong queue chờ delivery → là đối tượng purge có thể xóa.
- **Unacked:** delivery đã gửi tới consumer nhưng chưa ACK → purge thường **không xóa** những deliveries này; sau consumer failure có thể quay lại ready.
- **In flight:** producer đang publish/confirm hoặc consumer đang xử lý → state biến động đồng thời; có race conditions.
- **DLQ/retry queue:** là **queue riêng** → purge main queue không purge DLQ và ngược lại.
- **Publisher outbox:** dữ liệu ở DB/app riêng → purge RabbitMQ không xóa nó.
- **Business database:** đã commit ở app riêng → purge không undo giao dịch nghiệp vụ.

Một queue có nhiều consumers và producers vẫn chạy nên số liệu ngay trước lệnh **không phải tập message cố định**; không thể đảm bảo xóa đúng một batch chỉ bằng tên queue và một snapshot count.

### Lệnh nguy hiểm cần nhận diện, **không chạy làm troubleshooting mặc định**

```bash
# DANGER - DESTRUCTIVE DATA OPERATION.
# Chỉ dùng trong diễn tập trên queue lab chuyên dụng hoặc sau khi
# approval, data classification, scope validation và recovery plan PASS.
rabbitmqctl purge_queue -p lab diagnostics.disposable.q
```

RabbitMQ Management UI/API cũng có hành động purge. **Phân quyền và audit thao tác control plane** phải chặn việc một người nhấn nhầm nút này trong production. Không copy lệnh lab rồi thay `-p` sang production mà bỏ qua dữ liệu, SLO và owner.

## 26. Purge không làm những việc mà nhiều người tưởng

| Niềm tin sai | Sự thật cần hiểu |
| --- | --- |
| "Purge là xóa cache, restart sẽ phục hồi" | Message bị xóa khỏi queue, không tự xuất hiện lại khi restart |
| "Purge chỉ xóa message lỗi" | Purge xóa ready messages **không phân biệt lỗi/tốt** |
| "Purge sẽ xóa cả unacked nên queue sạch hoàn toàn" | Unacked thường không bị purge, có thể requeue sau disconnect |
| "Purge chuyển message sang DLQ" | Purge **không phải** DLX/reject; không giả định DLQ nhận được |
| "Purge là cách khôi phục publisher confirm timeout" | Timeout là in-doubt, purge có thể xóa message đã được broker nhận |
| "Purge giải quyết thiếu quorum" | Không sửa network/replica/majority |
| "Purge giải quyết root cause DB lỗi" | DB vẫn lỗi, backlog sẽ tiếp tục |
| "Queue depth 0 sau purge = đã xử lý" | Dữ liệu chưa COMMIT có thể đã bị loại |
| "Có definitions export thì restore message được" | Definitions chỉ metadata/topology, **không chứa message payload** |
| "Có quorum ba replicas nên purge có thể undo" | Replication giữ các thao tác queue, không phải recycle bin |
| "Purge là thao tác atomic đúng 100.000 IDs" | Concurrent publish/deliver làm snapshot count không là ID set |
| "Purge mọi queues trong vhost giống purge một queue" | Blast radius lớn hơn nhiều; tuyệt đối cần scope review |

### Khi nào purge **có thể** là yêu cầu hợp lệ?

Ví dụ **queue test riêng biệt**, messages hoàn toàn có thể dựng lại và data owner đã chấp nhận hủy; hoặc lệnh xóa thuộc incident bảo mật/retention được chỉ định sau review. Khi ấy cần một **kế hoạch kiểm soát riêng**, không phải lệnh tắt để xử lý sự cố throughput.

## 27. Safety gate trước thao tác xóa dữ liệu

Một purge/delete/expire-all operation ở production chỉ được cân nhắc nếu toàn bộ điều kiện **có bằng chứng** sau đáp ứng:

| Gate | Câu hỏi bắt buộc | Trạng thái cần có |
| --- | --- | --- |
| **G1 — Identity** | Đúng cluster, environment, vhost, queue name, queue type? | Chụp identity từ runtime, double-check |
| **G2 — Ownership** | Ai sở hữu dữ liệu và có quyền quyết định mất dữ liệu? | Data owner/IC phê duyệt |
| **G3 — Classification** | Queue chứa payment, orders, PII, audit, telemetry hay test? | Đã phân loại, rõ retention/compliance |
| **G4 — Scope** | Có thể chọn **ID/subset** thay vì xóa tất cả ready messages? | Blast radius nhỏ nhất được xác nhận |
| **G5 — Alternatives** | Có thể sửa consumer, rate limit hoặc quarantine? | Đã thử hoặc có lý do loại trừ |
| **G6 — In-flight** | Producer/consumers có tiếp tục tạo/deliver không? | Chỉ định kiểm soát concurrency |
| **G7 — Counts** | Ready/unacked, retry/DLQ, age, replicated members hiện trạng? | Snapshot kèm timestamp |
| **G8 — Ledger** | IDs nào đã confirmed/committed/in-doubt? | Đối soát có nguồn đáng tin |
| **G9 — Restore** | Có thể tái tạo dữ liệu? Bằng công cụ, nguồn, thời gian nào? | Restore/replay plan đã thử |
| **G10 — RPO/RTO** | Thiệt hại tối đa và gián đoạn có nằm trong mức được duyệt? | Business sign-off |
| **G11 — Access** | Ai execute, xác thực và nhật ký audit ra sao? | Four-eyes và change ticket |
| **G12 — Aftercare** | Ai theo dõi, đóng incident và xử lý missing IDs? | Monitoring/rollback/compensation rõ |

Nếu một gate quan trọng **UNVERIFIED**, mặc định là **NO-GO**, trừ quyết định khẩn cấp theo quy chế riêng với người có thẩm quyền và lý do được ghi lại.

### Lưu ý "queue empty"

`messages_ready=0` và `messages_unacknowledged=0` là điều kiện hữu ích khi decommission, nhưng **không đủ để kết luận đã hoàn tất nghiệp vụ**. Có thể message bị TTL/drop/misroute, producer đã confirm nhưng consumer chưa commit, hoặc event nằm trong retry/DLQ. Cần ledger và kiểm tra route.

## 28. Mẫu quyết định purge có thể kiểm toán

```yaml
operation_request:
  action: "PURGE_QUEUE"
  environment: "STAGING_ONLY_EXAMPLE"
  cluster: "rmq-lab"
  vhost: "qa"
  queue: "disposable.loadtest.q"
  ticket: "CHG-EXAMPLE"
  business_owner: "qa-owner"
  operator: "platform-oncall"
  reviewer: "second-operator"
  requested_at_utc: "2026-11-28T04:10:00Z"
  classification: "synthetic-test-only"
  reason: "End of isolated load test; all events intentionally disposable"
  readback:
    queue_type: "classic"
    messages_ready: 10000
    messages_unacknowledged: 0
    consumers: 0
    publishers_stopped: true
    routing_disabled_for_test: true
  checks:
    restore_required: false
    cross_queue_impact: false
    compliance_approval: "NOT_REQUIRED_FOR_SYNTHETIC_TEST"
    confirmation_from_owner: "APPROVED"
    independent_review: "APPROVED"
    execution_status: "NOT_EXECUTED"
    post_action_audit: "PENDING"
```

Đây chỉ là **mẫu báo cáo minh họa**. Không có mật khẩu/URI/private keys trong ticket. Bản phê duyệt thật phải kèm snapshot và chính sách tổ chức. `NOT_EXECUTED` không thể được trình bày là thao tác thành công.

### Pre-execution readback

Trước bất kỳ thay đổi phá hủy đã được duyệt, executor phải **đọc lại target** từ session/tool sắp chạy: cluster và vhost, queue, dữ liệu hiện trạng, phiên bản, identity và timestamp. Nếu có thay đổi không dự kiến giữa approval và execution → **dừng để review lại**.

## 29. Khi sự cố nghiêm trọng đến mức có người yêu cầu purge khẩn cấp

Ví dụ queue nhận message độc hại hoặc dữ liệu không được phép lưu theo yêu cầu bảo mật. Thao tác khẩn cấp có thể cần xóa trong giới hạn pháp lý, nhưng **khẩn cấp không có nghĩa thao tác ngẫu hứng**.

Quy trình ra quyết định:

1. IC xác nhận incident class và thẩm quyền của Security/Data/Legal.
2. Cô lập đường publish/consume gây hại theo scope, tránh mở rộng.
3. Giữ **metadata/evidence tối thiểu hợp pháp**; không lưu PII/payload trái retention policy.
4. Phân loại có cần xóa chọn lọc hoặc purge toàn queue không.
5. Xác nhận DLQ, retry, other bindings, logs, replicas, snapshots và consumer caches cũng có thể chứa bản sao; **purge một queue không xóa mọi bản sao ở toàn hệ thống**.
6. Đánh giá data loss và downstream compensation.
7. Thực thi theo runbook hạn chế quyền, có approval hoặc documented emergency exception.
8. Quan sát outcome, xử lý source leak và thông báo phù hợp.

**Không hứa "purge đảm bảo xóa dữ liệu khỏi mọi backup/replica"**. Compliance erasure cần quy trình data lifecycle/retention end-to-end; broker purge chỉ là một thao tác ở một nơi.

## 30. Cách ly poison message: đừng xóa cả queue để bỏ một message

Có thể một message có schema lỗi khiến consumer requeue vô hạn. Mục tiêu là loại nó ra khỏi **luồng xử lý bình thường** mà vẫn giữ evidence và tránh duplicate.

### Các lựa chọn

- Dừng/giới hạn retry ở consumer, dùng error handler và DLQ có định tuyến rõ.
- Sửa consumer để nhận schema cũ hoặc ghi một lỗi phân loại có kiểm soát.
- Với ứng dụng sở hữu protocol, dùng **quarantine processor** lưu event ID, reason, metadata/sanitized payload reference theo governance, chỉ ACK sau khi lưu an toàn.
- Dùng retry queues với backoff, không tight loop.
- Sử dụng application-level filter theo message ID **khi consumer nhận được**; không cố “purge chọn ID” vì RabbitMQ queue purge không có bộ lọc chọn lọc.
- Thiết kế queues riêng theo version/tenant/severity để hạn chế blast radius tương lai.

### Mẫu xử lý quarantine ở mức logic

```text
receive eventId E
  -> validate schema
  -> if permanent invalid:
       write quarantine record E with reason (transactionally)
       ensure durable storage/route for recovery
       ACK original only after quarantine confirmed
  -> else:
       apply business transaction with idempotency key E
       ACK original only after commit
```

**Những thao tác cross-system không có transaction atomic RabbitMQ+DB tự động.** Crash giữa quarantine commit và ACK có thể tạo duplicate quarantine rows; cần unique event ID/idempotent upsert. Nếu dùng DLX do broker, verify dead-letter behavior/guarantees của queue type/version; không giả định một NACK luôn tạo durable DLQ copy.


## 31. Replay DLQ/retry đúng: "chạy lại" cũng là thay đổi dữ liệu

Replay không đơn giản là publish lại tất cả message. Một event đã gây lỗi ở consumer cũ có thể đã COMMIT một phần side effect. Replay bằng event ID mới hoặc không giới hạn tốc độ có thể làm duplicated orders/payment requests.

### Quy trình replay được kiểm soát

1. Xác định incident và class lỗi đã được sửa hoặc có xử lý riêng.
2. Kiểm tra nguồn event IDs: DLQ, application quarantine, outbox hay upstream event log.
3. Chụp message count, schema versions, poison reason, age/retention và approval.
4. Kiểm tra consumer idempotency, unique constraints và external API idempotency support.
5. Dùng **stable event ID**, preserve correlation/causation metadata cần thiết.
6. Quyết định replay theo ID range, customer/tenant scope hoặc batch có thể kiểm toán.
7. Chạy **canary vài event**; đợi publisher confirms và business COMMIT.
8. Giới hạn concurrency/rate theo DB/consumer capacity.
9. Theo dõi DLQ growth, return/NACK, delivery redelivery, consumer business latency.
10. Đối soát tổng event IDs và retry outcomes.
11. Ghi log replay batch, operator, approvals, start/end và sai lệch.
12. Chỉ đóng khi toàn bộ IDs đều ở trạng thái giải thích được.

### Vì sao replay phải có ledger?

```text
Logical event E:
  Producer publish attempt #1 -> broker accepted
  Consumer DB commit -> ACK lost
  Event E redelivered, consumer dedup
  DLQ replay may deliver E again
  Consumer dedup E, no second business effect

Result:
  3 physical deliveries, 1 logical business action.
```

**Số physical deliveries không phải số business transactions.** Vì vậy metric `redelivered`/`ack` không thay thế event ledger.

### Không lấy message từ queue theo kiểu "peek vô hại"

RabbitMQ Management API `get messages` có các mode xử lý ACK/requeue. Dùng sai mode có thể **thực sự lấy khỏi queue hoặc giao lại** và tác động thứ tự, thậm chí làm DLQ/TTL side effects. Ưu tiên metrics, sanitized logs, outbox/ledger hoặc công cụ quarantine đã được phê duyệt. Không lấy raw payload chỉ để xem nếu message chứa PII hoặc access chưa được cấp.

## 32. Cô lập luồng lỗi theo route/tenant, không ảnh hưởng toàn cluster

Nếu chỉ một routing key hoặc tenant tạo poison events, có thể cân nhắc:

- Rate limit upstream riêng cho luồng đó.
- Tạm dừng producer/consumer **theo scope và owner**, để các luồng lành vẫn hoạt động.
- Chuyển event qua quarantine exchange/queue phiên bản mới, có correlation/ID preservation.
- Tách consumer group hoặc queue theo tenant/priority nếu kiến trúc cho phép.
- Áp circuit breaker/bulkhead ở application service.
- Ngăn retry storm ảnh hưởng quorum/disk của queues khác.
- Không sửa binding đang chạy nếu chưa hiểu routing tới nhiều queues và ordering.

### Thay binding có thể gây message gap

Khi đổi routing key, producer đang publish đồng thời có thể gửi event tới đích cũ/mới hoặc không tới queue nào nếu các bước làm sai thứ tự. **Publisher confirms + mandatory returns + canary + versioned topology** giúp phát hiện gap; không thể thay bằng purge.

### Thay TTL/overflow cũng có thể phá dữ liệu

Thay policy để backlog tự hết hạn nhanh hơn **không khác nhiều về hậu quả** so với xóa trực tiếp nếu message là dữ liệu quan trọng. Policy review phải giải thích event nào được phép expire/drop và nguồn replay nào tồn tại.

## 33. Transactional outbox và idempotent inbox là lớp bảo vệ trước các thao tác thủ công

```mermaid
sequenceDiagram
    participant O as Orders DB / Outbox
    participant P as Outbox Dispatcher
    participant R as RabbitMQ
    participant C as Consumer
    participant I as DB Inbox/Unique Ledger
    O->>P: event E pending
    P->>R: publish E (mandatory, persistent)
    alt Confirm ACK and routed
      R-->>P: Confirm ACK
      P->>O: Mark dispatched
    else NACK / return / timeout
      R-->>P: NACK/return/IN_DOUBT
      P->>O: Keep for replay/reconciliation
    end
    R->>C: deliver E
    C->>I: applyOnce(E) + COMMIT
    I-->>C: committed or duplicate
    C-->>R: basic.ack
```

**Outbox và inbox không bảo đảm exactly-once physical delivery.** Chúng hỗ trợ xử lý nghiệp vụ idempotent qua các khoảng crash/retry/duplicate.

### Khi purge đã xảy ra

Nếu message đã bị xóa, **outbox không bảo đảm có thể replay tất cả**: dispatcher có thể đã đánh dấu published sau confirm và có chính sách xóa/retention. Một event log bền vững có khả năng replay hoặc outbox vẫn còn payload/hợp đồng cũng cần được xác minh. Không hứa có thể "replay từ outbox" nếu evidence chỉ có một trường trạng thái `SENT` nhưng payload đã bị xóa.

## 34. Ví dụ Spring AMQP: producer giữ trạng thái confirm/return có thể kiểm toán

Một mẫu đơn giản minh họa **publisher confirm correlation**; ứng dụng thật cần outbox transaction, retries và metrics riêng:

```java
package com.example.orders.messaging;

import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ConfirmedOrderPublisher {
    private final RabbitTemplate template;

    public ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public enum Outcome {
        CONFIRMED_ROUTED, NACKED, RETURNED, IN_DOUBT
    }

    public Outcome send(String eventId, byte[] payload)
            throws InterruptedException {
        // eventId stays stable across retries; attemptId does not.
        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(attemptId);

        try {
            template.convertAndSend(
                "orders.events",
                "orders.created",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                correlation);

            CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACKED;
            }
            if (correlation.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return Outcome.CONFIRMED_ROUTED;

        } catch (TimeoutException
                 | ExecutionException
                 | AmqpException e) {
            // A failure to observe a confirm is NOT proof of non-delivery.
            return Outcome.IN_DOUBT;
        }
    }
}
```

**Cấu hình cần thiết:** Spring Boot/AMQP phải bật correlated publisher confirms, publisher returns và `mandatory=true`. Nếu không, kết quả `getReturned()` có thể vô nghĩa với yêu cầu phát hiện unroutable. Mẫu chờ đồng bộ một event để minh họa; ở tải cao dùng async confirms và bounded in-flight.

### Một đoạn cấu hình tham khảo

```yaml
spring:
  rabbitmq:
    addresses: rmq-a.internal:5671,rmq-b.internal:5671,rmq-c.internal:5671
    virtual-host: orders
    username: orders_publisher
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      verify-hostname: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Các property keys phải được kiểm tra theo **Spring Boot phiên bản đang triển khai**. Mật khẩu lấy qua secret manager/environment injection, không commit giá trị thật và không log URI chứa credentials.

### Tại sao code này liên quan đến purge?

Khi message queue bị xóa, `CONFIRMED_ROUTED` chỉ chứng minh broker từng nhận và định tuyến; nó không chứng minh consumer đã COMMIT. Để đối soát thiệt hại, kết nối bảng outbox với bảng business inbox thông qua **eventId**.

## 35. Ví dụ Spring AMQP: ACK sau commit, permanent lỗi đi vào quarantine/DLQ

Một listener **minh họa**, dùng manual ACK và một DB service idempotent:

```java
package com.example.orders.messaging;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SafeOrderListener {
    private final OrderInboxService inbox;

    public SafeOrderListener(OrderInboxService inbox) {
        this.inbox = inbox;
    }

    @RabbitListener(queues = "orders.created.q", ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            // Idempotent DB transaction:
            // eventId unique constraint + business change in one commit.
            inbox.applyOnce(eventId, message.getBody());

        } catch (InvalidOrderEventException permanent) {
            // Reject/no requeue; DLX/DLQ must be configured and tested.
            channel.basicReject(tag, false);
            return;

        } catch (TransientOrderDependencyException transientFailure) {
            // Example chooses non-requeue to avoid a tight loop;
            // a retry/DLQ controller owns bounded delayed retries.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK only after business transaction returned committed.
        // If this ACK fails after commit, redelivery must be idempotent.
        channel.basicAck(tag, false);
    }
}
```

`OrderInboxService` và hai exception classes là **thành phần nghiệp vụ cần hiện thực**; đây không phải source độc lập biên dịch. Trong mô hình này, DLX/DLQ có route rõ và một retry controller phân loại thông điệp lỗi. `basicNack(..., false, false)` **không** tự tạo retry delay; nếu không có DLX phù hợp, message có thể bị discard. Những exception khác cần được container xử lý theo policy đã kiểm thử để không tạo requeue loop.

### Tại sao cần ranh giới transaction?

Nếu `applyOnce` đã COMMIT nhưng `basicAck` thất bại, broker redeliver. Unique event ID làm hiệu ứng nghiệp vụ không lặp. Nếu ACK được gửi trước `applyOnce` thì message có thể mất khi DB COMMIT lỗi — không purge nào khắc phục được.

### Không gửi một ACK cho nhiều deliveries nhầm

Delivery tag mang ý nghĩa **trên channel**. Không truyền tag qua channel khác; không dùng `multiple=true` nếu chưa kiểm soát các deliveries đang xử lý song song. Một channel bị đóng sau lỗi ACK có thể làm unacked messages redeliver.

## 36. Ví dụ Java AMQP client: chụp trạng thái một connection mà không động vào queue

```java
package com.example.rabbitmq.diagnostics;

import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class AmqpConnectivityEvidence {

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_AMQPS_URI");
        if (uri == null || !uri.startsWith("amqps://")) {
            throw new IllegalArgumentException(
                "A secret-backed AMQPS URI is required");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.enableHostnameVerification();
        factory.setConnectionTimeout(5_000);
        factory.setHandshakeTimeout(5_000);
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection connection = factory.newConnection("incident-probe")) {
            System.out.println("AMQP login PASS");
            // Does not publish, consume, purge or declare any queue.
            // This alone does NOT verify quorum or business SLO.
        } catch (Exception e) {
            System.err.println("AMQP probe failed: "
                               + e.getClass().getSimpleName());
            throw e;
        }
    }

    private AmqpConnectivityEvidence() {}
}
```

Mẫu chỉ dùng trong môi trường có **CA/truststore** đúng và network access được cấp. Không ghi URI/password vào log hoặc process command line. `setAutomaticRecoveryEnabled(false)` chỉ để one-shot probe, **không phải khuyến nghị app production**.

**Tách health layers:** AMQP login PASS không chứng minh exchange/binding đúng, quorum queue có majority, producer confirm đã ACK hoặc business side effects đã commit.

## 37. Đối soát event IDs trước và sau khôi phục

Đối soát phải trả lời một câu hỏi nghiệp vụ:

> Trong tập logical events mà producer công bố là cần xử lý, event nào đã được consumer nghiệp vụ commit, event nào đang chờ, event nào đang lỗi, và event nào chưa có bằng chứng?

### Một mô hình ledger

```text
Producer outbox events:
  evt-001 confirmed
  evt-002 confirmed
  evt-003 in_doubt
  evt-004 confirmed

Consumer inbox/business committed events:
  evt-001 committed
  evt-004 committed

DLQ/quarantine:
  evt-002 permanent_invalid (has replay plan)

Unknown:
  evt-003 requires broker/outbox investigation

Invariant:
  Every required logical event eventually has a supported outcome:
  committed, pending/retry, quarantined with owner, or documented loss.
```

Không kết luận `evt-003` bị mất chỉ vì không thấy consumer log; có thể còn trong queue/unacked hoặc producer chưa biết confirm outcome. Không coi `evt-002` đã xử lý vì vào DLQ; nó vẫn là trách nhiệm xử lý hoặc loại trừ có phê duyệt.

### Ví dụ SQL đối soát bằng ID

Một truy vấn PostgreSQL **minh họa** cho event IDs trong outbox không có bản ghi COMMITTED trong consumer ledger:

```sql
SELECT o.event_id, o.created_at, o.publish_state
FROM order_outbox AS o
LEFT JOIN order_inbox AS i
  ON i.event_id = o.event_id
 AND i.processing_state = 'COMMITTED'
WHERE o.created_at >= :incident_start
  AND o.created_at < :incident_end
  AND i.event_id IS NULL
ORDER BY o.created_at;
```

Tên bảng/columns/parameters là ví dụ và cần dữ liệu business thực. Truy vấn này **chỉ tìm những IDs chưa thấy COMMITTED trong ledger**; không được tự coi tất cả đã mất — cần gắn thêm outcome từ queue, retry, DLQ, retention và in-doubt. Trên dataset lớn, dùng time partition/index phù hợp và chạy trên read replica khi được phép.

### Các tập cần đối chiếu

- `P`: logical events producer phải giao theo business contract.
- `C`: logical events consumer đã COMMIT.
- `Q`: events có bằng chứng còn trong queue/in-flight.
- `D`: events trong DLQ/quarantine.
- `R`: events đang retry/outbox cần xử lý.
- `L`: events được xác nhận mất/được phép bỏ với owner approval.

Về lý tưởng, **mọi event trong P đều được giải thích** bằng một trạng thái phù hợp. Các tập có thể overlap tạm thời do redelivery, confirm races và asynchronous timing; không dùng phép trừ số lượng thuần túy thay cho ID-level checks.

## 38. Runbook A — Disk alarm, queue tăng nhanh và áp lực purge

**Triệu chứng:** RabbitMQ disk free alarm, publishers bị block, `orders.created.q` tăng hàng trăm nghìn messages.

### Pha 1 — Dữ liệu và tác động

1. IC tuyên bố incident, ghi time window.
2. Xác minh vhost/queues/tenants bị tác động.
3. Thu read-only metrics: alarms, disk free, ingress, ready/unacked, ACK, DLQ, queue type.
4. Đo backlog body bytes và retention dự kiến.
5. Kiểm tra quorum/stream members và data directory health.
6. Tìm nguyên nhân consumer backlog: DB outage, disabled listener, retry storm, load burst.
7. Phân loại message có thể tái tạo hay bắt buộc giữ.

### Pha 2 — Giảm áp lực

- Nếu DB bị outage, khôi phục DB/credentials, canary consumer.
- Nếu producer burst, rate limit theo tenant/priority, dùng outbox/buffer phù hợp.
- Nếu disk sắp đầy, mở rộng storage bằng quy trình được hỗ trợ.
- Nếu retry storm, giới hạn attempts và quarantine poison class.
- Không giảm disk_free_limit xuống sát 0 chỉ để tắt alarm.
- Không xóa PVC, manual delete queue data files hoặc purge DLQ.

### Pha 3 — Xác minh

- Disk alarm không còn và disk free trend ổn định.
- Publisher confirms/returns và ACK rates hồi phục.
- Backlog growth chuyển thành drain có kiểm soát.
- Quorum redundancy giữ an toàn, không có data directory loss.
- Producer event IDs và consumer commits được đối soát; no unexplained loss.

**Khi nào có thể bỏ dữ liệu?** Chỉ nếu luồng được thiết kế **loss-tolerant** với retention/overflow policy đã phê duyệt, không phải tự quyết trong incident.

## 39. Runbook B — Consumer đã biến mất, ready tăng, DB down

**Triệu chứng:** `consumers=0` hoặc consumers còn nhưng ACK rate gần 0, backlog age vượt SLA.

### Evidence

```bash
rabbitmqctl list_queues -p orders \
  name messages_ready messages_unacknowledged consumers
rabbitmq-diagnostics -q alarms
```

Đối chiếu:

- Listener bean/container status từ Spring app.
- Authentication/vhost/queue declare failure.
- Database connection pool, DB migrations, secret rotation.
- Consumer deployment/replica count/Pod Ready events.
- Prefetch và concurrent in-flight count.
- Retry/DLQ rates và poison message exception.

### Mitigation theo tầng

1. Sửa consumer connection/DB issue đã xác nhận.
2. Canary một instance, xác minh ACK sau business COMMIT.
3. Nếu app có bug gây duplicate, giữ traffic nhỏ và fix before scaling.
4. Tăng concurrency từng bước chỉ khi DB còn headroom.
5. Đo net drain rate, backlog age và disk pressure.
6. Ghi event IDs sau khi consumer hồi phục, không chỉ count.
7. Nếu producers chưa thể dừng, tạo backpressure/circuit breaker theo contract.

**Tránh:** chuyển `acknowledge-mode=none` để đồ thị ready giảm, nuốt exception để Spring AUTO ack sớm hoặc purge để làm độ sâu biến mất.

## 40. Runbook C — Poison message/retry storm và DLQ tăng

**Triệu chứng:** cùng error type lặp nhiều lần, redelivery rate cao, CPU/log traffic tăng; queue có thể "chuyển động" liên tục nhưng SLO xấu.

### Thu bằng chứng

- Consumer exception class/sanitized message schema version.
- Routing key, message IDs (trong ledger an toàn), attempt counters.
- `messages_ready`/`unacked`, redeliver/ACK rates.
- DLQ queue name/type, retention, policy, dead-letter route.
- Có loop DLQ→main queue hoặc retry TTL→DLX→retry?
- Quorum delivery limit và dead-letter strategy theo version/config.

### Khôi phục

1. Stop/limit specific retry worker nếu đang gây loop.
2. Chuyển **lỗi vĩnh viễn** vào quarantine/DLQ với retention/ownership phù hợp.
3. Với transient error: bounded delayed retry với backoff.
4. Triển khai schema compatibility fix qua canary.
5. Chỉ replay tập nhỏ event IDs sau khi fix, có dedup.
6. Theo dõi unique committed count và DLQ age.
7. Cập nhật alert theo error class và retry budget.

**Không** purge cả queue chính chỉ để loại một message poison; không purge DLQ vì chưa có người trực xử lý.

## 41. Runbook D — Publisher confirm timeout và nghi mất message

**Triệu chứng:** producer publish rồi timeout chờ confirm, consumer vẫn có thể xử lý một số events.

### Phân biệt outcome

- **Confirm ACK:** broker đã xác nhận publish theo semantics.
- **Confirm NACK:** attempt không được chấp nhận.
- **Mandatory return:** unroutable; routing cần sửa.
- **Timeout/disconnect:** **IN_DOUBT**; message có thể đã được broker nhận hoặc chưa.

### Evidence

1. Event ID ổn định, attempt ID và timestamp.
2. Exchange/routing key, confirms/nacks/returns.
3. Connection lifecycle, broker node, queue quorum status.
4. Resource alarms/disk I/O và network/reconnect logs.
5. Outbox/pending event state và consumer ledger.
6. DLQ/retry paths và schema errors.

### Recovery

- Không purge queue hoặc outbox khi outcome chưa rõ.
- Retry theo bounded backoff với **cùng event ID**, attempt ID mới.
- Consumer phải dedup theo event ID, không theo attempt.
- Sửa missing binding hoặc thiếu quorum/network nếu có bằng chứng.
- Đối soát in-doubt events với committed IDs.
- Đóng incident sau khi không còn ID chưa giải thích và business SLO đạt.

## 42. Runbook E — Quorum queue không có majority

**Triệu chứng:** cluster AMQP endpoints vẫn reachable nhưng publisher confirms bị chậm/timeout, queue critical không phục vụ.

### Triage

```bash
rabbitmqctl cluster_status
rabbitmq-queues quorum_status -p orders orders.created.q
rabbitmq-diagnostics -q alarms

# Đánh giá node trước maintenance:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

### Không thực hiện

- Restart node cuối còn giữ replica có ích.
- Xóa PVC hoặc reset cluster identity.
- Purge/delete queue để "tạo lại quorum".
- Force recovery không có chuyên gia/quy trình theo đúng phiên bản.
- Deploy thêm thay đổi topology làm khó điều tra.

### Hướng xử lý

Khôi phục member/node/network/disk có dữ liệu, kiểm tra topology placement, cho replicas bắt kịp; chỉ sau khi majority được xác minh mới tăng traffic. Quorum safety được ưu tiên trước tốc độ recovery. Kết thúc bằng canary confirms/ACK và ID reconciliation.

## 43. Runbook F — Nghi duplicate business effects hoặc mất dữ liệu sau thao tác

**Triệu chứng:** hai payment charges cho cùng logical event, đơn hàng có trạng thái bất thường, hoặc biết có người đã purge một queue.

### Bảo toàn chứng cứ ngay

1. Ghi nhận ai/when/what qua RabbitMQ audit logs, change tickets và dashboard events.
2. **Dừng các thao tác destructive tiếp theo** trong phạm vi incident.
3. Snapshot queue/cluster topology, ready/unacked, DLQ/retry, outbox và ledger.
4. Giữ logs/metrics và backups theo data/security policies; không leak PII.
5. Tính tập impacted event IDs và thời gian của purge/rotation/deploy.
6. Không khẳng định "đã mất hết" hoặc "không mất" khi chưa có ID reconciliation.
7. Phân biệt data recovery, external compensation (refund), customer notification và compliance reporting.

### Recovery options

| Tình trạng | Có thể xem xét |
| --- | --- |
| Producer outbox còn payload/retained log | Replay có phê duyệt, stable event ID |
| DLQ còn dữ liệu | Sửa root cause và replay có dedup |
| Database đã COMMIT rồi ACK mất | Dedup theo event ID, không tạo side effect lần nữa |
| Quorum queue messages đã purge | Không giả định phục hồi bằng restart/replica |
| Definitions export còn | Phục hồi topology metadata, **không phục hồi messages** |
| Backup/DR snapshot được hỗ trợ tồn tại | Kiểm tra tính nhất quán/version/identity rồi restore theo runbook |
| Không có nguồn replay | Ghi nhận confirmed loss, xử lý nghiệp vụ/compensation và RCA |

### Kết thúc

Business owner xác nhận recovered/compensated/lost IDs, chi phí và nghĩa vụ truyền thông. SRE xác nhận guardrails được bổ sung để purge không còn là thao tác tiện tay.


## 44. Runbook G — Message có PII/secret hoặc nội dung không hợp lệ chính sách

**Triệu chứng:** phát hiện message chứa token, thông tin khách hàng không được phép lưu, hoặc dữ liệu thuộc yêu cầu xóa pháp lý.

### Vì sao không purge ngẫu hứng?

Một logical event có thể đã được copy tới **nhiều queue** qua exchange, retry/DLQ, producer outbox, database, log, trace, object store, analytics, backup hoặc consumer cache. **Purge một queue không xóa tất cả bản sao**, và có thể loại nhầm hàng nghìn messages hợp lệ.

### Quy trình

1. IC phân loại Security/Privacy incident và triệu tập người có thẩm quyền.
2. Cô lập nguồn phát tán; tránh tạo thêm bản sao nhạy cảm trong logs/ticket.
3. Khoanh vùng event IDs, destinations và retention bằng metadata có quyền truy cập.
4. Security/Data/Legal quyết định evidence nào được giữ, phải xóa gì và khi nào.
5. Xem xét lựa chọn xóa có kiểm soát trên từng data store, không coi queue purge là giải pháp tổng thể.
6. Ghi risk/approval/action/audit trail theo policy.
7. Kiểm tra log redaction, schema validation và producer safeguards để không lặp lỗi.
8. Đối soát tác động nghiệp vụ và compliance outcomes.

Không xem hướng dẫn này là giấy phép xóa bằng chứng hoặc phá quy định retention. Mọi thao tác phải có thẩm quyền và scope hợp pháp.

## 45. Incident communication: chỉ phát biểu điều đã có bằng chứng

Một báo cáo tiến độ tốt tách:

- **Observed:** facts đã quan sát, với timestamp và nguồn.
- **Impact:** user/business flows đang bị tác động.
- **Unknown:** điều chưa chứng minh, đặc biệt message loss.
- **Action:** biện pháp đã được duyệt và người thực hiện.
- **Next check:** điều kiện kiểm chứng kế tiếp.
- **Owner:** người chịu trách nhiệm.

> Ví dụ cập nhật nội bộ — 10:14 ICT: ACK rate của `orders.created.q` về gần 0 từ 10:00, backlog đang tăng. Quorum còn đủ; chưa thấy bằng chứng message đã bị purge. Consumer logs có lỗi DB authentication; đang đối chiếu đợt xoay secret. Chưa có hành động xóa dữ liệu. Một consumer canary đang được thử; chỉ sau khi xác nhận business COMMIT và outbox/inbox reconciliation mới mở rộng tải. Chưa thể kết luận mọi event đều an toàn.

### Luồng quyết định

```mermaid
flowchart LR
    A[Metrics + sanitized logs] --> IC[Incident commander]
    B[App/DB ledger and SLO] --> IC
    C[Queue/quorum/storage state] --> IC
    D[Security if relevant] --> IC
    IC --> UP[Stakeholder status]
    IC --> AP[Decision/approval audit]
    AP --> TEST[Canary then verification]
    TEST --> IC
```

Tránh câu "không mất dữ liệu" nếu mới có `cluster_status` và một screenshot queue. Một event confirm timeout vẫn có thể đã được broker nhận.

## 46. Postmortem: vì sao purge từng được coi là cách chữa?

Không chỉ tìm người đã chạy lệnh. Hỏi điều kiện hệ thống:

1. Dashboard chỉ có queue count mà thiếu oldest pending business age?
2. On-call có nhìn thấy ready **và** unacked/DLQ/ACK rate không?
3. RabbitMQ admin credential có cho quá nhiều người quyền purge/delete?
4. Một runbook từ lab "disk full → purge" đã bị copy lên production?
5. Producer không có outbox hoặc consumer ACK trước business COMMIT?
6. Retry không giới hạn và DLQ không có owner?
7. Storage không có headroom khi một node/DB hỏng?
8. Auto-remediation restart node đang quorum-critical?
9. Không có topology/config drift control?
10. Không có event ID ledger nên không xác minh được message loss?
11. Secret/certificate rotation không qua canary?
12. Nhóm tưởng definitions export là backup messages?
13. Không có data owner phê duyệt tác động xóa?
14. Không có rehearsal dữ liệu và khôi phục?

### Action items có nghiệm thu

| Vấn đề hệ thống | Biện pháp | Cách chứng minh |
| --- | --- | --- |
| Purge dễ thực hiện | RBAC/approval gate và audit | Không có purge ngoài change process |
| Alert lệch | ACK rate, oldest event age, DLQ và business SLO | Simulated outage cảnh báo đúng |
| Duplicate side effects | Idempotency unique key / external API idempotency | Crash-after-commit test PASS |
| Không đối soát được | Outbox/inbox/ledger correlation | Report theo logical IDs |
| Retry storm | Bounded retry + DLQ/quarantine | Poison test không loop |
| Disk pressure | Backlog bytes + capacity sizing | One-node-down stress test PASS |
| Mất quorum do maintenance | Per-queue check, safe rollout/PDB | Failover drill PASS |
| Secret rotation lockout | Overlap credential/cert + canary | Reconnect/ACK test PASS |
| Chỉ backup definitions | DR plan + restore drill | RPO/RTO measured and approved |

Mọi action phải có owner và test, không chỉ thêm chữ "cẩn thận" trong tài liệu.

## 47. Ma trận chẩn đoán một trang cho on-call

| Triệu chứng | Evidence tối thiểu | Nguyên nhân có thể | Đừng làm |
| --- | --- | --- | --- |
| `ready↑, ACK/s≈0` | Consumers, app/DB errors, unacked | Downstream outage | Purge main queue |
| `unacked↑, ready≈0` | Prefetch, latency, connection state | Consumers giữ in-flight | Coi queue đã drain |
| `redeliver/s↑` | Exception class, retry mode | Requeue loop | Bật autoAck để ẩn lỗi |
| `DLQ↑` | DLX/queue binding, error class | Poison/schema/retry exhausted | Purge DLQ |
| `returns↑` | Exchange, routing key, bindings | Unroutable | Chỉ nhìn confirm ACK |
| `confirm timeout↑` | Alarms, quorum, disk/network | In-doubt publishes | Retry bằng ID mới |
| `disk alarm` | Disk free, queue byte growth | Backlog hoặc I/O pressure | Xóa data dir |
| `memory alarm` | Node memory, connections/channels | Memory pressure | Nâng watermark sát 100% |
| `quorum unavailable` | Per-queue members/leader | Majority bị mất | Reset/PVC delete |
| `connection churn↑` | TLS, auth, LB, rollout | Reconnect storm | Tăng retries vô hạn |
| `queue missing` | Operator/definition events | Delete/drift/migration | Tạo lại rồi coi đã restore messages |
| `business duplicate` | Ledger, ACK timing | Redelivery/idempotency thiếu | Purge queue để "xóa trùng" |
| `depth=0 sau incident` | Purge audit, TTL, DB commits | Processed **hoặc** dropped | Đóng incident ngay |

Một triệu chứng có thể có nhiều nguyên nhân; bảng này tạo **giả thuyết**, không phải kết luận.

## 48. Checklist trước, trong và sau một thay đổi incident

### Trước hành động

- [ ] Incident ID, severity, data owner và IC rõ.
- [ ] Target cluster/environment/vhost/queue/type đúng.
- [ ] Snapshot ready/unacked, consumers, DLQ/retry, publish/ACK/return/confirm, alarms/quorum.
- [ ] Có business impact/RPO/RTO/SLO và event ID ledger.
- [ ] Đã so app/DB errors, deployment/secret changes cùng timeline.
- [ ] Evidence redacted và lưu trong phạm vi được cấp quyền.
- [ ] Hypothesis và phép kiểm chứng có thể đảo ngược được ghi lại.
- [ ] Đã đánh giá alternative an toàn hơn purge.
- [ ] Nếu destructive: owner approvals, replay/restore plan, G1–G12 đạt.

### Trong hành động

- [ ] Executor xác minh lại target/trạng thái ngay trước lệnh.
- [ ] Không mở rộng blast radius ngoài scope được duyệt.
- [ ] Không restart quorum-critical nodes, không reset cluster/PVC tùy ý.
- [ ] Không giảm TLS/security controls để chữa sai nguyên nhân.
- [ ] Sau mỗi canary thu metrics/ledger, dừng nếu khác dự kiến.
- [ ] Mọi command/change, thời gian và approval được ghi audit.

### Sau hành động

- [ ] Root cause được giải quyết, không chỉ chỉ số queue.
- [ ] Publisher confirms/mandatory returns và consumer ACK-after-COMMIT đúng.
- [ ] Backlog/oldest pending age, DLQ và retry nằm trong SLO/plan.
- [ ] Mọi required event IDs có outcome được giải thích.
- [ ] RPO/RTO hoặc deviation được business owner duyệt.
- [ ] Runbook, postmortem/action items và on-call ownership được cập nhật.

## 49. Thực hành A — DB outage, khôi phục consumer không purge

**Phạm vi:** RabbitMQ và database **lab độc lập**; synthetic event IDs.

1. Tạo `lab.orders.q`, publisher confirms và consumer idempotent dùng bảng inbox.
2. Gửi 1.000 synthetic events; ghi confirmed IDs và committed IDs.
3. Trong lab, gây DB outage có kiểm soát để ACK rate giảm.
4. Thu queue ready/unacked, consumer exceptions, disk trend và incident timeline.
5. Viết hypothesis, so với DB evidence.
6. **Không purge.** Khôi phục DB connection hoặc credentials.
7. Canary một consumer; xác minh ACK sau transaction commit.
8. Tăng concurrency từng bước khi DB có headroom.
9. Đo net drain rate và oldest pending age.
10. Đối soát event IDs đã COMMIT, còn pending/retry/DLQ.

**PASS:** không xóa messages; mọi logical event có outcome rõ; duplicate deliveries không tạo duplicate business effect.

## 50. Thực hành B — Poison event và replay DLQ có dedup

**Phạm vi:** 20 synthetic events trên vhost lab, một event schema không hợp lệ.

1. Provision queue, DLX/DLQ, bounded retry (không tight loop).
2. Publish 20 IDs khác nhau, thu confirms.
3. Ghi exception của poison event, các counters redelivery/ACK.
4. Đảm bảo 19 events hợp lệ được COMMIT, event lỗi nằm trong quarantine/DLQ theo policy.
5. Sửa consumer schema và chạy canary test.
6. Replay **chỉ event lỗi**, giữ stable event ID.
7. Xác nhận không còn poison loop và không double business effect.
8. Ghi batch replay, approval, outcomes và retained evidence.

**PASS:** không purge main queue; không xóa DLQ khi chưa xác minh; tất cả 20 event IDs được giải thích.

## 51. Thực hành C — Hiểu purge trong queue disposable, không áp dụng lên production

**Phạm vi bắt buộc:** vhost `lab`, queue `lab.disposable.q`, không có user data, producer đã dừng và owner xác nhận event được phép bỏ.

1. Ghi queue type, ready/unacked, consumers, timestamp.
2. Dự đoán purge sẽ ảnh hưởng `ready` và `unacked` thế nào.
3. Viết mẫu approval G1–G12 cho synthetic data, tách khỏi production.
4. **Chỉ khi môi trường/giảng viên cho phép**, dùng thao tác purge lab có kiểm soát.
5. Quan sát lại counters, xác nhận không tự có message ở DLQ.
6. Chứng minh definitions export không phục hồi body/message data.
7. Tái tạo synthetic events từ nguồn test.
8. Lặp workload trên queue lab khác nhưng **khôi phục consumer, không purge**.
9. So sánh độ sâu queue và ledger giữa hai cách.

**PASS:** giải thích chính xác phạm vi và tính phá hủy của purge; phân biệt depth=0 với business COMMIT.

## 52. Thực hành D — Mất quorum và publishes IN_DOUBT

**Phạm vi:** ba RabbitMQ nodes trong staging được phê duyệt, quorum queue ba members, có runbook khôi phục.

1. Ghi members/leader và publisher confirmed event IDs.
2. Tạo một node failure **trong staging**, giữ majority và đo confirm latency.
3. Kiểm tra maintenance safety trước bất kỳ lỗi node khác.
4. Inject network loss giới hạn quanh publisher confirm, tạo outcome `IN_DOUBT`.
5. Không purge, reset, force-recover hoặc xóa PVC.
6. Phục hồi member/network, chờ replicas catch-up.
7. Retry các logical event IDs in-doubt qua outbox với dedup.
8. Đối soát producer events, consumer commits, retry/DLQ.
9. Ghi p95/p99 processing và RTO thật.

**PASS:** quorum/data safety được bảo vệ, không có destructive shortcuts; dữ liệu in-doubt được xử lý như unknown cho tới khi có chứng cứ.

## 53. Mẫu báo cáo nghiệm thu sự cố

| Phần | Bằng chứng cần nộp |
| --- | --- |
| Incident scope | ID, severity, cluster/vhost/queue, owners, affected services |
| Business impact | SLO/RPO/RTO, thời điểm và số business events liên quan |
| Observations | Time-stamped CLI, metrics, logs, redacted |
| Queue/cluster | Type, ready/unacked, consumers, quorum/leader, alarms |
| Routing | Exchange/bindings/policies và mandatory returns |
| Producer | Confirms ACK/NACK, in-doubt IDs, outbox state |
| Consumer | ACK/commit order, retry/DLQ, idempotency proof |
| Reasoning | Facts, hypotheses, tests, các giả thuyết bị loại |
| Action | Mitigation, owners, approvals, scope và recovery/rollback |
| Data safety | Có/không purge/delete/force-recovery, safety gate evidence |
| Reconciliation | Committed/pending/retry/quarantine/loss IDs |
| Closure | SLO, RPO/RTO, postmortem tasks, stakeholder update |

**Kết luận chưa đủ:** "Queue đã hết message, RabbitMQ hoạt động bình thường."

**Kết luận có bằng chứng:** "Consumer DB authentication failure làm ACK rate về gần 0. Cluster vẫn có quorum; không purge/delete. Sau canary credentials fix, ACK và business commits hồi phục, backlog drain đạt SLO. Outbox/inbox reconciliation theo event ID không còn sai lệch chưa giải thích; DLQ còn lại có owner/plan."

## 54. Sai lầm thường gặp và cách thay

| Sai lầm | Tác động | Thay bằng |
| --- | --- | --- |
| Purge vì backlog lớn | Xóa message hợp lệ | Tìm nguyên nhân ACK/DB và sizing |
| Purge vì disk alarm | Data loss không sửa root cause | Storage expansion + backpressure |
| Purge DLQ vì đỏ | Mất replay/audit | DLQ owner, bounded retries |
| Xóa PVC khi quorum lỗi | Mất replica/metadata | Phục hồi network/storage |
| Chỉ xem `ready` | Bỏ qua unacked/DLQ/drop | Counters + event ledger |
| ACK trước COMMIT | Mất business event | ACK-after-commit |
| Confirm = consumer success | Sai mức bảo đảm | Outbox + inbox ledger |
| Retry với ID mới | Duplicate nghiệp vụ | Stable ID + attempt ID |
| Dùng `redelivered` làm dedup key | Không định danh event | Unique logical event ID |
| Requeue poison vô hạn | Consumer/queue nóng, SLO hỏng | Bounded retry/quarantine |
| NACK(false) chắc vào DLQ | DLX chưa được kiểm tra | Verify DLX policy/route |
| Export definitions = backup messages | Restore thiếu payload | DR/message recovery design |
| GET messages để xem thử | Có thể ACK/requeue side effects | Read-only metadata |
| Tăng consumers vô hạn | DB quá tải | Benchmark với downstream |
| Giảm TTL "dọn dữ liệu" | Event expire mất | Retention review |
| App dùng admin credential | Có thể purge ngoài ý muốn | Least privilege |
| Restart node quorum-critical | Mất majority | Pre-maintenance quorum check |
| Không có timeline | Không tìm được change/root cause | Timestamped evidence |
| Đóng incident khi broker xanh | Business chưa phục hồi | Event reconciliation + SLO |
| Paste payload/secret vào ticket | Rò rỉ dữ liệu | Sanitized controlled evidence |

## 55. Câu hỏi tự kiểm tra

1. Vì sao queue depth cao chưa đủ để coi messages là "rác"?
2. Broker healthy khác business healthy thế nào?
3. Vì sao phải ghi timestamp và owner của bằng chứng?
4. `ready=0`, `unacked=800` có nghĩa queue đã drain xong không?
5. `redelivered` flag có định danh unique business event không?
6. Confirm ACK của producer bảo đảm điều gì?
7. Confirm timeout nên được xử lý là fail hay IN_DOUBT?
8. Mandatory returns giúp phát hiện điều gì?
9. Tại sao consumer phải ACK sau business COMMIT?
10. Crash sau COMMIT trước ACK tạo rủi ro gì?
11. Disk alarm nên được điều tra bằng metrics nào?
12. Vì sao tăng concurrency vô hạn có thể phản tác dụng?
13. Queue quorum ba replicas cần bao nhiêu online members để commit bình thường?
14. Vì sao không restart node cuối khi quorum đang thiếu?
15. Durable classic queue có nghĩa replicated không?
16. Stream offsets/retention khác AMQP queue purge thế nào?
17. Purge queue chủ yếu xóa messages nào?
18. Purge có tự đưa messages vào DLQ không?
19. Unacked deliveries có thể redeliver sau purge không?
20. Vì sao purge không phải rollback?
21. Export definitions có chứa message bodies không?
22. Gate G1–G12 cần những owner/approval và evidence nào?
23. Tại sao một snapshot count không là danh sách event IDs cần xóa?
24. Khi nào purge queue test disposable là hợp lệ?
25. Vì sao xóa dữ liệu nhạy cảm không đơn giản là purge một queue?
26. Làm sao cô lập poison message mà vẫn bảo toàn bằng chứng?
27. NACK(requeue=false) có luôn đưa message sang DLQ không?
28. DLQ cần owner và retention vì sao?
29. Replay DLQ có thể duplicate nghiệp vụ ra sao?
30. Vì sao replay cần stable logical event ID?
31. Quarantine commit rồi ACK thất bại dẫn tới tình huống gì?
32. Outbox có luôn giữ payload đủ để replay sau purge không?
33. Physical deliveries có bằng business commits không?
34. Lệnh CLI nào giúp chẩn đoán read-only?
35. Vì sao cần metrics time series thay cho snapshot duy nhất?
36. Khi AMQP login PASS, có thể suy queue quorum healthy không?
37. Không thấy event ID trong DB ledger có nghĩa message chắc chắn đã mất không?
38. Một timeline xoay secret có thể kiểm chứng hypothesis consumer lỗi như thế nào?
39. Postmortem nên thêm những kiểm soát purge nào?
40. Khi nào mitigation được coi là thành công và khi nào incident mới được đóng?
41. Tiêu chí nào chứng minh RPO/RTO/SLO đã phục hồi?
42. Vì sao đổi TTL và purge cùng lúc khiến reconciliation khó hơn?

## 56. Ghi nhớ

**Chẩn đoán RabbitMQ là quy trình dựa trên bằng chứng, không phải dọn dashboard.**

- **Đo đúng:** queue type, ready/unacked, publisher confirms/mandatory returns, ACK/redelivery, retry/DLQ, alarms/quorum và business ledger.
- **Phân loại đúng:** producer, consumer/DB, topology/routing, connection, resource limits, poison messages và replicated queue availability.
- **Bảo toàn dữ liệu:** ưu tiên khôi phục root cause, canary, backpressure, bounded retry, quarantine, outbox và idempotent replay.
- **Không purge tùy tiện:** purge xóa ready messages; không tự xóa unacked, không phải DLX, không rollback bằng restart, không sửa DB lỗi hoặc quorum loss.
- **Phá hủy phải có gate:** target identity, data owner, classification, replay/restore plan, RPO/RTO, independent approval, audit và postconditions.
- **Khôi phục phải chứng minh:** confirms/returns, ACK sau COMMIT, event IDs được đối soát, DLQ có owner và business SLO trở lại.
- **Phòng ngừa:** RBAC/limits/monitoring, runbook có test, rehearsal và postmortem có owner.

**Một queue trống không chứng minh không mất dữ liệu; một queue đầy không chứng minh messages vô giá trị.** Chỉ có hợp đồng dữ liệu, bằng chứng và kết quả nghiệp vụ mới giúp quyết định thao tác nào an toàn.

## Tài liệu tham khảo chính thức

### RabbitMQ

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Definitions Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)

### Java và Spring

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
