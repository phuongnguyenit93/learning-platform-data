# Đối chiếu broker metrics với log ứng dụng để xác định nguyên nhân

## 1. Bối cảnh: dashboard báo RabbitMQ khỏe nhưng đơn hàng vẫn bị chậm

`Order Service` sử dụng Spring AMQP phát sự kiện `OrderCreated` vào RabbitMQ. `Inventory Service` đọc từ queue `inventory.order-created.q` và ghi database. Một giờ sau bản triển khai mới, nhóm trực ca ghi nhận:

- API vẫn trả HTTP 202 và producer log `message sent`.
- RabbitMQ Management hiển thị ba broker nodes còn running, không có memory alarm.
- Số messages ready tăng từ vài trăm lên hàng chục nghìn.
- Một số khách hàng không thấy trạng thái đặt hàng được cập nhật.

Nếu chỉ kiểm tra log `message sent`, ta dễ kết luận producer đã hoàn thành nhiệm vụ. Nếu chỉ nhìn CPU broker thấp, ta dễ kết luận RabbitMQ không có lỗi. **Cả hai kết luận đều chưa đủ bằng chứng.** Muốn xác định nguyên nhân, phải ghép dữ liệu của broker với log và trạng thái nghiệp vụ của publisher/consumer.

Đây là bài thuộc chương **Chẩn đoán sự cố** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module tập trung vào hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java hoặc Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, giới hạn tải, bảo mật và vận hành cluster.

**Mục tiêu học tập:**

1. Phân biệt metrics broker, client metrics, logs, traces và dữ liệu nghiệp vụ; biết mỗi loại chứng minh được điều gì.
2. Xác định đúng scope `cluster/node/vhost/queue/exchange` khi truy vấn.
3. Dùng `eventId`, `attemptId`, `correlationId`, `traceId` và timestamp để nối các mốc của một sự kiện.
4. Đối chiếu ready/unacked, ingress/deliver/ack rates, consumer count, publisher confirms, returns, DLQ, resource alarms và logs Java/Spring AMQP.
5. Tránh các kết luận sai do metrics là **snapshot, gauge, counter tích lũy**, do sampling, label cardinality hoặc đồng hồ lệch nhau.
6. Thực hiện incident runbook theo từng giả thuyết, có bằng chứng kiểm chứng và điều kiện STOP rõ ràng.
7. Thiết kế observability contract cho producer, broker và consumer để giải quyết incident mà không purge/reset queue.

## 2. Mô hình chứng cứ: ba góc nhìn không thể thay thế nhau

```mermaid
flowchart LR
    U["Order API / DB"] --> O["Transactional outbox"]
    O --> P["Publisher Java/Spring AMQP"]
    P --> X["RabbitMQ exchange"]
    X --> Q["Queue / Quorum leader"]
    Q --> C["Inventory consumer"]
    C --> D["Business DB / processed_event"]
    P -. "Logs: attempt, confirm, return" .-> L["Centralized logs / traces"]
    C -. "Logs: received, committed, ACK" .-> L
    X -. "Publish / route stats" .-> M["Metrics / Prometheus"]
    Q -. "Ready, unacked, consumers, DLQ" .-> M
    D -. "Commit and idempotency facts" .-> L
```

Một message có thể đi qua nhiều tầng:

| Ranh giới | Bằng chứng chính | Không được suy ra |
| --- | --- | --- |
| DB lưu event vào outbox | Transaction/row commit, outbox status. | Broker đã nhận message. |
| Java gọi `basicPublish` hoặc `RabbitTemplate.convertAndSend` | `publish.attempt` log. | Broker đã xác nhận, message đã route hoặc consumer xử lý. |
| Broker gửi **publisher confirm** | ACK/NACK callback/future và attempt ID. | Queue đúng nghiệp vụ đã nhận nếu không đối chiếu returns/topology. |
| Routing từ exchange tới queue | Binding/queue ingress, mandatory return/alternate exchange và integration test. | Message đã được business consumer commit. |
| Queue giữ hoặc delivery message | `messages_ready`, `messages_unacknowledged`, deliver rates, consumer registration. | DB đã commit hoặc sẽ không redeliver. |
| Consumer nhận delivery | `consume.received` log có event ID, queue, redelivered flag. | Handler thành công hoặc ACK đã tới broker. |
| DB thực hiện side effect | Transaction commit/processed-event ledger. | Broker đã nhận consumer ACK. |
| Consumer yêu cầu ACK | `ack_requested` log hoặc channel API. | ACK chắc chắn đến broker; channel có thể mất ngay sau đó. |

**Nguyên tắc:** metrics broker cho biết **xu thế và trạng thái tổng hợp**; log/ledger cho biết **hành trình một event cụ thể**. Muốn điều tra một đơn hàng bị thiếu, cần cả hai.

### 2.1. Ví dụ cùng một snapshot nhưng hai nguyên nhân khác nhau

```text
RabbitMQ:
  messages_ready=0
  messages_unacknowledged=0
  consumers=1
```

Hai kịch bản có thể có cùng snapshot:

- **Healthy:** event đã delivery, consumer commit DB rồi ACK, queue trống là bình thường.
- **Lost business effect:** raw Java consumer dùng `autoAck=true`, broker coi message đã ACK ngay khi gửi delivery, process crash trước DB commit.

Không có metric queue depth nào tự phân biệt được hai kịch bản này. Cần log `consume.received`, `business.commit`, ACK mode và durable processed-event ledger.

### 2.2. Metric không phải event log

Metrics thường được scrape theo chu kỳ, ví dụ 15 giây, và phản ánh giá trị tổng hợp trong thời điểm hoặc khoảng thời gian. Một message tồn tại trong queue chỉ 20 ms có thể đến và đi **giữa hai lần scrape**, nên không xuất hiện trong ảnh chụp `messages_ready`. Ngược lại, tăng `messages_ready` có thể đại diện hàng nghìn events, không cho biết `eventId` nào đang ở đó.

Log có event ID hỗ trợ truy vết nhưng cũng có giới hạn: sampling, async logging buffer, redaction, clock skew hoặc log pipeline outage. **Không có log** không phải bằng chứng tuyệt đối sự kiện **không xảy ra**; bổ sung outbox/DB và broker counters/definitions.

## 3. Chuẩn hóa danh tính và mốc thời gian để join dữ liệu

### 3.1. Chọn đúng các ID

| Trường | Nguồn sinh | Giữ ổn định bao lâu? | Dùng để làm gì? |
| --- | --- | --- | --- |
| `eventId` / `messageId` | Producer/outbox. | Cùng logical event qua mọi lần gửi lại. | Đối soát nghiệp vụ, idempotency và hành trình event. |
| `attemptId` / `CorrelationData.id` | Publisher trước mỗi lần `basic.publish`. | Chỉ một publish attempt. | Ghép send, confirm, return, timeout; phân biệt retries. |
| `correlationId` | Request/workflow/caller. | Theo workflow hoặc request. | Nối nhiều events, RPC request-reply và traces. |
| `traceId` / spanId | Tracing SDK/instrumentation. | Theo distributed trace/span. | Truy xem call chain và latency khi trace được giữ. |
| `deliveryTag` | RabbitMQ channel. | **Chỉ trong một channel**. | ACK/NACK đúng delivery; không phải khóa idempotency. |
| `queue`/`vhost`/`exchange`/`routingKey` | Topology/app effective configuration. | Theo lần publish/consume. | Định danh điểm kiểm tra, tránh nhìn nhầm môi trường. |
| `node`/`connectionName`/`clientProvidedName` | Broker/connection factory. | Theo connection lifetime. | Ghép connection churn với broker node/rollout. |

RabbitMQ không tự đảm bảo `messageId` là duy nhất hoặc deduplicate theo nó. Ứng dụng phải tạo `eventId` ổn định khi cần và consumer phải có idempotency storage tương ứng.

### 3.2. Cấu trúc một log event có thể truy vấn

Ví dụ minh họa cho producer:

```json
{
  "timestamp": "2026-11-28T08:15:21.115Z",
  "level": "INFO",
  "service": "order-publisher",
  "environment": "staging",
  "event": "rabbit.publish.attempt",
  "eventId": "evt-101",
  "attemptId": "pub-101-a1",
  "correlationId": "order-workflow-77",
  "traceId": "86b0c2eb613e5ebaaa110aa4ac304525",
  "vhost": "orders",
  "exchange": "orders.events.x",
  "routingKey": "orders.created",
  "queueTypeExpected": "quorum"
}
```

Đây là **schema log do ứng dụng sở hữu**, không phải JSON mà RabbitMQ tự phát ra. Không ghi password, Erlang cookie, AMQP URI có credential, certificate private key, payload đơn hàng hoặc PII. `queueTypeExpected` chỉ là ý định ứng dụng; phải kiểm tra **queue type thực tế** trên broker.

### 3.3. Đồng hồ UTC, monotonic clock và lệch thời gian

Khi join broker/node/application logs:

1. Ghi thời điểm bằng UTC theo format ISO 8601, có timezone/offset, ví dụ `2026-11-28T08:15:21.115Z`.
2. Bảo đảm hosts/pods đồng bộ giờ, giám sát clock offset và hiểu độ trễ log pipeline.
3. Tính **duration** trong một process bằng `System.nanoTime()` (hoặc monotonic timer phù hợp), không lấy chênh lệch hai wall clocks từ hai hosts làm latency “chính xác”.
4. Khi join log theo thời gian, dùng **cửa sổ dung sai** dựa vào clock skew, queueing và ingestion delay; ưu tiên `eventId`/`attemptId` hơn cách ghép bằng timestamp.
5. Tách `eventTime` (sự kiện được tạo), `publishTime`, `enqueueTime` nếu có đo, `deliverTime` và `commitTime`; không gọi chúng đều là “latency RabbitMQ”.

Ví dụ API nhận order lúc `08:00:00Z`, publisher có confirm lúc `08:00:01Z`, consumer DB commit lúc `08:03:00Z`. Publisher confirm khoảng một giây **không phản ánh** ba phút waiting/processing phía downstream.

### 3.4. Không gắn mỗi event ID làm Prometheus label

`eventId`, `attemptId`, `correlationId` và `traceId` thường có số giá trị tăng không giới hạn. Đưa chúng vào Prometheus labels tạo cardinality cao, tăng RAM/storage và khó giám sát.

- **Metrics:** dùng labels hữu hạn như `service`, `environment`, `vhost`, `queue`, `outcome`, với ngân sách cardinality cụ thể.
- **Logs/traces:** giữ IDs từng event, có retention/index/sampling policy.
- **Database ledger/outbox:** lưu thông tin bền vững cần đối soát ngay cả khi trace đã bị sampling.

Không được log full message body chỉ để “tìm message thất lạc”; đó là rủi ro bảo mật và chi phí lớn.

## 4. Chuẩn bị trước incident: những nguồn dữ liệu nào phải tồn tại?

### 4.1. RabbitMQ broker

Tùy phiên bản và plugin đã bật, nên có:

- **Node/cluster health:** running nodes, partitions, Erlang/RabbitMQ version, memory/disk alarms, file descriptors/sockets, CPU/GC và disk I/O.
- **Queue depth:** messages ready, messages unacknowledged, total messages, consumer count; chú ý vhost/queue.
- **Flows/rates:** publishes vào exchanges/queues, deliveries, consumer ACKs, redeliveries, dead-letter/reject/expired/overflow nếu exporter/version cung cấp.
- **Connections/channels:** connections opened/closed, churn, channels, connection users/client names và network bytes.
- **Quorum queues/streams:** leader, online members, replica status, majority/lag theo tooling version.
- **Management definitions:** exchanges, bindings, policies, queue type/arguments, vhosts, DLX/DLQ.

RabbitMQ thường cung cấp Prometheus metrics qua `rabbitmq_prometheus` plugin, thường trên HTTP port `15692` khi enabled/configured. Management UI/API là một mặt phẳng khác, thường dùng port `15672` (HTTP) hoặc `15671` (HTTPS) nếu được cấu hình. **Không giả định mọi plugin, listener và metric đều bật trong mọi deployment.**

### 4.2. Java/Spring AMQP application

Publisher nên có:

- `publish.attempt`, `publish.confirm_ack`/`nack`, `publish.returned` và `publish.unknown`/timeout.
- Số outstanding confirms và **tuổi attempt pending lớn nhất**.
- Tốc độ logical events từ outbox so với số publish attempts (bao gồm retries).
- Confirm latency p50/p95/p99, tách outcome và phân biệt send-call vs confirm.

Consumer nên có:

- `consume.received`, `business.processing_started`, `business.committed`/`failed`, `consume.ack_requested`/`nack_requested`.
- Processing latency p50/p95/p99, redelivery flag, retry attempts và DLQ/quarantine reasons.
- Current DB health: connection pool, lock waits, retries, transaction errors.
- Processed-event idempotency ledger, business status và outbox backlog.

Nếu chỉ có metrics RabbitMQ, người trực ca sẽ không biết **DB commit** đã xảy ra chưa; nếu chỉ có app logs, người trực ca có thể không biết broker đang mất quorum hoặc disk alarm.

### 4.3. Bốn nguyên tắc giữ bằng chứng

1. Snapshot **đúng khoảng thời gian incident**, không thay thế bằng “hiện tại đang bình thường” sau khi rollback.
2. Ghi query scope, timestamp, source version, metric semantics và các biến lọc.
3. Giữ read-only evidence trước khi sửa topology/policies; thao tác purge/delete làm mất dữ liệu và bằng chứng.
4. Chú thích **nguồn quan sát** cho mỗi kết luận: broker metrics, broker logs, application logs, traces, outbox/DB hay synthetic test.

## 5. Đọc đúng ngữ nghĩa broker metrics: gauge, counter, rate, histogram

Đây là bước quan trọng trước khi truy vấn Prometheus hoặc Management API. Nếu so sai đơn vị/phạm vi, ngay cả dashboard đẹp cũng dẫn tới kết luận sai.

### 5.1. Gauge cho biết trạng thái tại thời điểm

| Gauge | Cách diễn giải | Không nên suy ra |
| --- | --- | --- |
| `messages_ready` | Số messages đang chờ delivery tại thời điểm quan sát. | Tổng số publishes hoặc messages đã mất trong 5 phút. |
| `messages_unacknowledged` | Số deliveries đang chờ consumer ACK trên queue. | Số message DB đã commit. |
| `messages` | Tổng số message đang ở queue theo semantics exporter (thường ready + unacked). | Tổng message từ khi broker start. |
| `consumers` | Số consumer registrations tại thời điểm. | Consumer đang xử lý khỏe, commit được DB. |
| Connections/channels open | Các connection/channel hiện có. | Có bao nhiêu logical events sẽ thành công. |
| Disk/memory resources | Mức dùng/thông số hiện tại. | Tự động giải thích publish confirm latency nếu không xem trend. |

Ví dụ:

```text
08:00:00 ready=100   unacked=50
08:00:15 ready=500   unacked=50
08:00:30 ready=900   unacked=50
```

Queue đang có backlog ready tăng theo xu hướng, nhưng **chưa thể kết luận nguyên nhân**. Có thể publisher ingress tăng, consumer chậm, consumer count giảm, TTL/retry thay đổi hoặc một queue khác được reroute sang đây.

### 5.2. Counter tích lũy phải chuyển thành rate đúng cách

Các counters thường tăng theo số sự kiện cho đến khi broker/process/application restart hoặc metric reset. Muốn hỏi “mỗi giây có bao nhiêu ACK?” cần tính **tốc độ trên khoảng thời gian**, không nhìn giá trị tuyệt đối.

```text
publish_total tăng từ 1.200.000 lên 1.215.000 trong 5 phút
  Δ = 15.000 publishes / 300 s ≈ 50 publishes/s
```

Trong Prometheus thường dùng `rate(counter[5m])` hoặc `increase(counter[5m])`, không lấy `rate(gauge[5m])` để giải thích mức backlog một cách máy móc và không dùng `increase` trên gauge (nó chỉ phù hợp counter). Counters có thể reset khi restart, còn `rate`/`increase` được thiết kế để xử lý reset theo semantics Prometheus.

**Cảnh báo tổng hợp:** một counter có thể phản ánh message đi qua **exchange** trong khi counter khác phản ánh queue deliveries hoặc messages vào nhiều queues sau fanout. Không thể lấy hai counters ở hai scopes/đơn vị khác nhau để tính “messages bị mất” bằng phép trừ trực tiếp.

### 5.3. Histogram/timer có điều kiện thống kê

Latency p99 từ ứng dụng khác metrics broker publish/deliver rates. Nếu ứng dụng chỉ ghi duration khi **confirm ACK đã đến**, các publishes đang treo/chưa timeout **không xuất hiện trong histogram**. P99 có thể vẫn đẹp trong lúc pending confirms và oldest pending age đang tăng.

Để đo publish reliability:

- `attempt_count` theo outcome `ACK_NO_RETURN`/`RETURNED`/`NACK`/`UNKNOWN`.
- Confirm duration p50/p95/p99 cho những attempts có kết quả.
- Pending confirms gauge và age lớn nhất của attempt chưa hoàn tất.
- Logical outbox events pending, retries count và oldest outbox age.
- Confirm success rate theo điều kiện **business routing contract**, không tính returned message là delivered.

Tương tự consumer processing timer nếu chỉ ghi lúc handler success sẽ che mất những handlers thất bại/timeout. Tách metrics `processed`, `failed`, `requeued` và `dead_lettered` khi có thể.

### 5.4. Scope và fanout: sao `published` không bằng `delivered`?

Một exchange `fanout` có thể route một message tới ba queues; điều này tạo một publish attempt nhưng nhiều queue copies/deliveries. Cùng một queue có thể redeliver một event nhiều lần khi consumer chưa ACK. Vì vậy:

```text
1 publisher publish
  -> 3 queue copies
  -> queue A delivery 1 lần
  -> queue B delivery 2 lần do redelivery
  -> queue C delivery 1 lần

Published attempts = 1
Queue copies       = 3
Deliveries         = 4
Business commits   = 0..3 (tùy ứng dụng)
```

Số `deliveries > publishes` chưa chắc là lỗi; cần xem topology, redeliveries và idempotency. Số `ACKs > logical events` có thể do nhiều consumers/queues theo contract hoặc retry/resend khác nhau.

### 5.5. Counters không phải “trạng thái đúng lúc xảy ra”

Khi broker restart trong incident:

- Queue depth có thể trở lại theo persistent data hoặc khác đi theo durability/TTL.
- Counters trong process có thể reset.
- Một series có thể đổi labels vì node/pod name mới.
- Scrapes có thể thiếu vài phút, khiến `rate` và p99 thiếu mẫu.

Ghi lại restart times, scrape gaps và các lần deploy để không quy đoạn đồ thị đứt gãy thành “throughput về 0 do consumer”.

## 6. Thu thập dữ liệu từ RabbitMQ an toàn

### 6.1. CLI chỉ đọc

Trên host/container có quyền và đúng Erlang cookie/nodename, các lệnh thường dùng:

```bash
# Trạng thái node, listeners, alarms.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
rabbitmq-diagnostics -q check_local_alarms

# Membership và tình trạng cluster.
rabbitmqctl cluster_status

# Queue hiện tại, tách ready và unacked.
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Routing/policy ở đúng vhost.
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_policies -p orders
```

Các tên subcommand/field names có thể khác hoặc không được hỗ trợ ở một số RabbitMQ versions; kiểm tra `rabbitmqctl help list_queues` và `rabbitmq-diagnostics help`. Nếu queue count/connection count rất lớn, truy vấn liệt kê toàn bộ cũng gây tải; cân nhắc giới hạn vhost/fields và dùng Prometheus cho time series.

**Không bao giờ chạy** `purge_queue`, `delete_queue`, `reset` hoặc `force_reset` chỉ để xem “message còn không”. Chúng có thể làm mất data hoặc thay đổi cluster state.

### 6.2. Prometheus plugin và scrape endpoint

Trên RabbitMQ cluster đã được vận hành theo chính sách:

```bash
# Chỉ quan sát trên broker có plugin/port đã được cấu hình:
rabbitmq-plugins list -e

# Tùy deployment, Prometheus plugin thường phục vụ endpoint trên 15692.
# Chỉ dùng nội bộ qua network/endpoint đã được cấp phép.
curl --fail --silent --show-error \
  http://rabbitmq-metrics.internal.example:15692/metrics
```

**Không** tự bật plugin, mở firewall hoặc expose metrics public để làm bài tập production. Exporter có thể trả rất nhiều series chứa topology nội bộ. Management HTTP API, Prometheus plugin, Spring Actuator và OpenTelemetry Collector là **nguồn dữ liệu khác nhau**, cần xác định đâu là nguồn của mỗi series.

RabbitMQ có nhiều kiểu endpoint/metric families (aggregate, per-object hoặc detailed) tùy version và cách cấu hình plugin. **Không giả định** metric per-queue luôn có sẵn hoặc tên/labels giống một ví dụ trên mạng. Kiểm tra chính endpoint `/metrics` và documentation của phiên bản; nếu thiếu per-object metrics, dùng cách thu thập chi tiết đã được hỗ trợ mà không phá vỡ cardinality budget.

### 6.3. Management HTTP API (nếu được bật)

Ví dụ truy vấn queue qua HTTP API trong vhost `orders`:

```bash
# Endpoint HTTPS minh họa, user do hệ thống cấp qua secret handling.
# curl sẽ yêu cầu password theo cơ chế --user USER không kèm password.
curl --fail --silent --show-error \
  --cacert /path/to/approved-ca.pem \
  --user "$RABBITMQ_USER" \
  "https://mq-admin.internal.example:15671/api/queues/orders/inventory.order-created.q"
```

Vhost `/` cần URL encode `%2F` khi là path segment. Management API có thể hiển thị queue depth, consumer info và các thông số rates hoặc policies, nhưng **không** phải audit log per-message. Các responses có thể chứa cấu hình nhạy cảm; dùng quyền hạn tối thiểu, không commit ra repository hay paste lên kênh public.

### 6.4. Cảnh báo với RabbitMQ Management “Get messages”

Lấy message từ queue qua UI/API có thể là **một hành động consume** với ack/requeue semantics tương ứng; nó không phải phép đọc không tác động như `SELECT` trên database snapshot.

- Không dùng “Get messages” bừa bãi trên queue production để tìm event ID.
- Không chọn ACK nếu chỉ muốn nhìn payload.
- Ưu tiên logs, tracing, outbox/processed-event ledger, queue metrics và DLQ quan sát theo quy trình có quyền.
- Nếu bắt buộc đọc một DLQ payload, dùng quy trình quarantine/requeue được phê duyệt và bảo vệ dữ liệu nhạy cảm.

### 6.5. Đúng node, đúng queue type

Quorum queue có leader/voting members; một broker node đang running không chứng minh queue thiếu majority vẫn hoạt động. Khi nghi failover/partition, kết hợp `cluster_status` với **queue-specific status** theo phiên bản, ví dụ kiểm tra trợ giúp trước:

```bash
rabbitmq-queues help quorum_status
# Nếu binary/version hỗ trợ:
rabbitmq-queues quorum_status -p orders inventory.order-created.q
```

Không tự suy queue N=5 chỉ vì cluster có năm nodes; majority được tính theo **voting members thật của queue ấy**. Với streams, leadership/replica lag và consumer offsets có semantics khác, cần dashboard/tooling chuyên biệt.

## 7. Kịch bản join dữ liệu: dựng một timeline có kiểm chứng

Giả sử có một event nghi mất:

```text
eventId:       evt-order-101
correlationId: flow-order-77
vhost:         orders
exchange:      orders.events.x
routingKey:    orders.created
targetQueue:   inventory.order-created.q
incident:      08:15Z - 08:30Z
```

### 7.1. Tìm hành trình theo sáu câu hỏi

1. **Source/outbox có event không?** Tra `eventId` trong outbox/DB transaction, trạng thái là `pending` hay `published`? Nếu row chưa commit, không bắt đầu bằng RabbitMQ.
2. **Có publish attempt không?** Tìm `rabbit.publish.attempt` theo `eventId`, lấy mọi `attemptId` và exchange/key/host/vhost thực tế.
3. **Broker xác nhận thế nào?** Ghép confirm ACK/NACK, `basic.return`, timeout/connection closed theo từng `attemptId`. Ghi rõ **unknown**, không suy chưa publish.
4. **Queue nào nhận?** So binding/policies tại thời điểm publish, queue ingress rates/ready/unacked và vhost. Nếu không có bằng chứng per-event từ broker, ghi “có khả năng”, không khẳng định.
5. **Consumer nào xử lý?** Tìm `consume.received` theo eventId và các attempts/redelivery flags; xem consumers count, prefetch, DB error logs.
6. **Business commit/ACK ra sao?** Tra processed-event ledger/transaction result, rồi đối chiếu `ack_requested`, DLQ, redelivery và pending retries.

### 7.2. Timeline minh họa

| UTC | Nguồn | Dữ liệu | Kết luận có căn cứ |
| --- | --- | --- | --- |
| 08:15:00.100 | Order DB | `outbox evt-101 inserted & committed` | Event logic tồn tại bền vững tại source. |
| 08:15:00.150 | Publisher log | `publish.attempt attemptId=a1` | Ứng dụng đã thử gửi. |
| 08:15:00.180 | Publisher log | `confirm_ack a1`, `returned=false` | Broker xử lý publish và không có mandatory return quan sát được. |
| 08:15:15 | RabbitMQ metrics | `ready` tăng; `consumers=0` | Backlog đang tăng vì không có consumer đăng ký (tại thời điểm đo). |
| 08:16:04.050 | Consumer log | `consume.received evt-101` | Event đã được delivery tới consumer. |
| 08:16:04.070 | Consumer/DB logs | `SQL transient failure` | Chưa chứng minh business commit. |
| 08:16:04.100 | Consumer log | `nack_requested requeue=false` | App chủ động terminal-nack; cần kiểm tra DLX. |
| 08:16:15 | DLQ metrics | `failed queue +1`, x-death reason rejected | Thích hợp giả thuyết message chuyển DLQ; vẫn cần per-event DLQ log nếu cần khẳng định event cụ thể. |

**Không lấy mốc 08:15:15 từ gauge như thời điểm `evt-101` được enqueue.** Snapshot chỉ cho biết tổng queue ready ở thời điểm scrape; xác nhận event-specific routing cần application receipt/consumer log, DLQ metadata hoặc instrumentation thích hợp.

### 7.3. Lưu bằng chứng và độ tin cậy của kết luận

Mỗi nhận định nên ghi:

```text
Hypothesis: Inventory DB failure prevents business commit.
Evidence:
  - consumer log evt-101 at 08:16:04Z
  - SQL timeout for transaction linked to evt-101
  - no processed_event row after transaction rollback
  - queue DLQ/rejected rate increased in same interval
Alternative:
  - event might be routed to a different retry queue
Confidence: HIGH for DB rollback, MEDIUM for exact DLQ path
Next observation: inspect redacted DLQ metadata for evt-101
```

Tách **quan sát**, **giả thuyết**, **thử nghiệm bác bỏ** và **kết luận**, không gắn nhãn root cause chỉ vì hai đồ thị cùng tăng một lúc.

## 8. Spring AMQP: instrument publisher để đối chiếu confirm với broker metrics

Ví dụ dùng **Java 17+, Spring Boot 3.x, Spring AMQP 3.x và Micrometer**. Nó minh họa cách nối `eventId` bền vững với `attemptId` của một publish; nếu dùng phiên bản thư viện khác, hãy xác minh API và autoconfiguration.

### 8.1. Cấu hình publisher confirms và mandatory returns

```yaml
# application.yml — broker và vhost test phải tồn tại.
spring:
  application:
    name: order-publisher
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Endpoint Spring Actuator `/actuator/prometheus` chỉ hoạt động nếu dự án có dependency registry Prometheus tương ứng (ví dụ `micrometer-registry-prometheus`) và security/exposure đúng. **Không expose Actuator metrics với topology/hostname nhạy cảm công khai.** Các dòng trên dùng env vars thay vì hardcode credential; account runtime không cần quyền admin.

### 8.2. Publisher ghi bốn outcome, không đánh đồng ACK với delivered

File `ObservedEventPublisher.java`:

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ObservedEventPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(ObservedEventPublisher.class);

    private final RabbitTemplate template;
    private final MeterRegistry metrics;

    public ObservedEventPublisher(RabbitTemplate template, MeterRegistry metrics) {
        this.template = template;
        this.metrics = metrics;
    }

    public enum Outcome {
        ACK_NO_RETURN, RETURNED, NACK, UNKNOWN
    }

    public record PublishResult(String eventId, String attemptId, Outcome outcome) {}

    public CompletableFuture<PublishResult> publish(
            String eventId, String correlationId,
            String jsonBody, String routingKey) {
        String attemptId = UUID.randomUUID().toString();
        long startedNanos = System.nanoTime();
        CorrelationData correlation = new CorrelationData(attemptId);
        CompletableFuture<PublishResult> result = new CompletableFuture<>();

        log.info("rabbit.publish.attempt eventId={} attemptId={} " +
                        "correlationId={} vhost={} exchange={} routingKey={}",
                eventId, attemptId, correlationId,
                "orders", "orders.events.x", routingKey);

        // Đăng ký trước send để không bỏ lỡ confirm đến rất nhanh.
        correlation.getFuture().whenComplete((confirm, failure) -> {
            Outcome outcome;
            if (failure != null || confirm == null) {
                outcome = Outcome.UNKNOWN;
            } else if (!confirm.isAck()) {
                outcome = Outcome.NACK;
            } else if (correlation.getReturned() != null) {
                outcome = Outcome.RETURNED;
            } else {
                outcome = Outcome.ACK_NO_RETURN;
            }
            finishOnce(result, eventId, attemptId, outcome, startedNanos);
        });

        try {
            template.convertAndSend(
                    "orders.events.x",
                    routingKey,
                    jsonBody,
                    message -> {
                        var properties = message.getMessageProperties();
                        properties.setMessageId(eventId);
                        properties.setCorrelationId(correlationId);
                        properties.setContentType("application/json");
                        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlation);
        } catch (AmqpException error) {
            // Khi send lỗi, không suy broker chắc chắn chưa nhận message.
            finishOnce(result, eventId, attemptId, Outcome.UNKNOWN, startedNanos);
            log.warn("rabbit.publish.send_error eventId={} attemptId={} type={}",
                    eventId, attemptId, error.getClass().getSimpleName());
        }

        return result;
    }

    private void finishOnce(
            CompletableFuture<PublishResult> result, String eventId,
            String attemptId, Outcome outcome, long startedNanos) {
        if (!result.complete(new PublishResult(eventId, attemptId, outcome))) {
            return; // Không ghi metric hai lần khi lỗi đồng bộ đua với callback.
        }

        String label = outcome.name().toLowerCase();
        metrics.counter("app.rabbit.publish.outcome", "outcome", label)
                .increment();
        Timer.builder("app.rabbit.publish.confirm.duration")
                .tag("outcome", label)
                .description("Elapsed time from send attempt to observed outcome")
                .publishPercentileHistogram()
                .register(metrics)
                .record(System.nanoTime() - startedNanos, TimeUnit.NANOSECONDS);

        log.info("rabbit.publish.outcome eventId={} attemptId={} " +
                        "outcome={} elapsedMs={}",
                eventId, attemptId, outcome,
                TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedNanos));
    }
}
```

**Điểm cần diễn giải đúng:**

- `eventId`/`messageId` là **logical key**, giữ nguyên khi retry; `attemptId`/`CorrelationData.id` là key của mỗi publish attempt.
- Spring AMQP có thể gắn returned message vào `CorrelationData` trước khi future confirm hoàn thành khi cấu hình returns/mandatory đúng; kiểm tra điều này bằng integration test trên phiên bản thực.
- `ACK_NO_RETURN` chỉ có nghĩa broker gửi ACK và app không thấy return theo routing contract. Nếu binding dẫn đến **queue sai nhưng vẫn hợp lệ**, broker không thể tự biết đây là lỗi nghiệp vụ.
- `UNKNOWN` là **trạng thái chưa thể xác nhận**, không phải “đã thất bại chắc chắn”. Retry phải dựa trên outbox và idempotent consumer.
- Timer trên ghi elapsed tới **outcome được quan sát**. Với lỗi đồng bộ, đó không phải broker-confirm latency thuần; khi báo cáo p99 ACK, phải lọc outcome và tách lỗi.
- Ví dụ chưa có timeout scheduler, bounded in-flight confirms, outbox persistence, reconnect policy hoặc retention cho pending futures. Trong production phải bổ sung; một future treo có thể **không được ghi histogram**.
- Không đặt `eventId`/`attemptId` vào Micrometer tags; chúng nằm ở structured logs/ledger.

### 8.3. Khi muốn đo timeout và oldest pending

Production thường cần một bảng/outbox hoặc outstanding map:

```text
publish attempt:
  eventId: evt-101
  attemptId: pub-101-a1
  startedMonotonicNanos: ...
  deadline: 10s
  state: PENDING

on confirm ACK/RETURN/NACK:
  close attempt exactly once
  record outcome and duration
  remove from bounded outstanding set

on deadline:
  close observation as UNKNOWN (không đánh dấu broker chắc chắn failed)
  keep logical event pending for reconciliation/idempotent retry

metrics:
  outstanding_confirms (gauge)
  oldest_outstanding_seconds (gauge)
  publish_outcome_total{outcome=...} (counter)
  confirm_duration_seconds_bucket (histogram for completed outcomes)
```

Nếu broker ngưng gửi confirms, histogram của successes có thể vẫn thấp; **outstanding count/age và timeout rate mới phát hiện tình trạng đang treo**.

### 8.4. Những log cần có khi không dùng Spring

Với RabbitMQ Java Client trực tiếp, bật publisher confirms qua `Channel.confirmSelect()` và theo dõi các `ConfirmListener` hoặc phương thức phù hợp phiên bản; nếu cần unroutable detection, sử dụng `mandatory` và `ReturnListener`. Event log schema vẫn nên gồm eventId, attemptId, exchange, key, outcome. **Không** dùng `waitForConfirms` tuần tự cho mọi publish chỉ vì muốn thêm một dòng log; đó có thể làm giảm throughput nghiêm trọng khi broker RTT cao.

## 9. Spring AMQP: log từ consumer và DB để phân biệt ACK sớm với xử lý chậm

### 9.1. Cấu hình listener

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        default-requeue-rejected: false
```

Trong Spring AMQP, `AcknowledgeMode.AUTO` là **ACK do container quản lý sau khi listener xử lý thành công theo cấu hình**, **không** đồng nghĩa RabbitMQ Java Client `basicConsume(queue, true, ...)` với autoAck/noAck. Spring `AcknowledgeMode.NONE` mới tương ứng noAck. Lỗi hiểu nhầm này có thể khiến người trực ca chẩn đoán sai vụ việc “ready=0, DB không commit”.

### 9.2. Consumer log các giai đoạn không đánh đồng với ACK thật

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ObservedInventoryListener {
    private static final Logger log =
            LoggerFactory.getLogger(ObservedInventoryListener.class);

    private final InventoryProcessor processor;
    private final MeterRegistry metrics;

    public ObservedInventoryListener(
            InventoryProcessor processor, MeterRegistry metrics) {
        this.processor = processor;
        this.metrics = metrics;
    }

    @RabbitListener(queues = "inventory.order-created.q")
    public void handle(Message message) {
        var props = message.getMessageProperties();
        String eventId = props.getMessageId();
        String correlationId = props.getCorrelationId();
        long started = System.nanoTime();
        String outcome = "failed";

        log.info("rabbit.consume.received eventId={} correlationId={} " +
                        "queue={} redelivered={} deliveryTag={}",
                eventId, correlationId, "inventory.order-created.q",
                props.isRedelivered(), props.getDeliveryTag());
        try {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("eventId is required");
            }

            // Phải là commit bền vững / dedup theo event ID.
            processor.commitOnce(eventId, message.getBody());
            outcome = "committed";

            log.info("inventory.business.committed eventId={} correlationId={}",
                    eventId, correlationId);
            // Container AUTO gửi ACK sau khi listener return thành công.
            // Đây CHƯA phải log broker.ack.confirmed.
        } catch (RuntimeException error) {
            log.error("inventory.business.failed eventId={} type={}",
                    eventId, error.getClass().getSimpleName());
            throw error; // Không nuốt lỗi rồi return khiến container ACK.
        } finally {
            metrics.counter("app.rabbit.consume.outcome", "outcome", outcome)
                    .increment();
            Timer.builder("app.rabbit.consume.processing.duration")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(metrics)
                    .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }
    }
}
```

`InventoryProcessor` là service cần được dự án cung cấp, ví dụ một phương thức transaction lưu `processed_event(consumer,eventId)` với unique constraint và cập nhật inventory trong cùng transaction. Đây là **mảnh ứng dụng minh họa**, không phải một project độc lập có sẵn schema/bean để chạy.

### 9.3. Vì sao log `business.committed` vẫn cần đối chiếu DB?

Nếu `processor.commitOnce(...)` sử dụng một method `@Transactional` trên bean được Spring proxy và chỉ return sau commit hoàn tất, log ở listener sau lời gọi đó thường phản ánh transaction đã hoàn tất. Nhưng nếu code mở giao dịch bất đồng bộ, dùng connection khác hoặc ghi log **trước** transaction commit, log không đủ làm bằng chứng.

Với sự kiện quan trọng, dùng:

- DB transaction status và row `processed_event(eventId)`.
- Application log sau khi điểm commit thực sự hoàn thành.
- DLQ/retry counters và `redelivered` flag.
- Queue `messages_unacknowledged` và ack rates khi kiểm tra consumer lifecycle.

Spring container `AUTO` ACK sau listener return không phải một transaction nguyên tử với DB. Khi DB commit rồi connection đóng trước broker nhận ACK, message có thể **redeliver**; consumer phải idempotent.

### 9.4. Các lỗi listener gây nhầm giữa broker và application

| Code/cấu hình | Hậu quả quan sát | Bằng chứng xác nhận |
| --- | --- | --- |
| `AcknowledgeMode.NONE` hoặc Java `autoAck=true`. | Ready/unacked về 0 dù app chưa commit; mất business work khi crash. | Effective ACK mode, consumer logs và DB thiếu processed-event. |
| Spring `AUTO` nhưng handler catch exception rồi return. | Container xem xử lý thành công và ACK dù DB lỗi. | Logs lỗi DB xuất hiện trước listener return, không throw, DB thiếu row. |
| Spring `AUTO` throw exception, `default-requeue-rejected=false` và DLX. | Message có thể vào DLQ; ready/unacked giảm. | `x-death.reason=rejected`, DLQ rate tăng, error handler logs. |
| Manual ACK trước DB commit. | Queue trống dù transaction rollback. | Source code/call order, DB rollback logs. |
| Consumer prefetch quá cao. | Ready thấp, unacked cao, DB chậm. | Prefetch config, processing duration, unacked trend. |
| Consumer khác cùng queue nhận message. | Một service không thấy event, service khác có delivery. | Connection/user/client name và `consume.received` của các instances. |
| Consumer commit rồi connection chết trước ACK. | Event có thể redeliver, ACK rates khác DB commits. | Event ledger, redelivered flag, reconnect logs. |

**Không gọi một dòng `listener.success` là `ack.confirmed`.** AMQP consumer `basicAck` không có cơ chế publisher-confirm-style response chứng minh broker đã nhận frame ACK.

### 9.5. Logging với context propagation

Nếu app dùng SLF4J MDC, thêm `eventId`, `correlationId` và `queue` trong scope listener rồi **xóa ở `finally`** để thread pool không rò context của message trước sang message sau. Với reactive/async tasks, MDC không tự động truyền sang thread khác; dùng context propagation phù hợp phiên bản. `traceparent` có thể nằm trong AMQP headers nhưng cần propagation instrumentation và policy redaction; không nhầm header tồn tại với trace đã được collector nhận.

## 10. PromQL: ghép broker gauge với application outcome

Các biểu thức dưới đây dành cho **môi trường demo có per-queue metrics và các custom app metrics của mục 8–9 đã được scrape**. Tên series và labels được dùng như **ví dụ**, không phải hợp đồng cố định cho tất cả RabbitMQ/Prometheus/Micrometer versions. Phải kiểm tra endpoint thực tế và điều chỉnh `vhost`, `queue`, `service` theo labels được exporter cung cấp.

### 10.1. Độ sâu và consumer count của từng queue

```promql
# Cần xác minh metric families/labels này tồn tại ở môi trường thật.
rabbitmq_queue_messages_ready{
  vhost="orders", queue="inventory.order-created.q"
}

rabbitmq_queue_messages_unacked{
  vhost="orders", queue="inventory.order-created.q"
}

rabbitmq_queue_consumers{
  vhost="orders", queue="inventory.order-created.q"
}
```

Đừng cộng `ready` của toàn bộ queues rồi so với `unacked` của **một** queue. Nếu vhost có queue retry, DLQ và các queues fanout, phải giữ scope của từng stage riêng.

### 10.2. Tốc độ kết quả publisher theo outcome

Ví dụ exporter Prometheus từ `metrics.counter("app.rabbit.publish.outcome", "outcome", label)`:

```promql
# Chỉ tính attempts có ACK và không returned như một nhóm riêng.
sum(rate(app_rabbit_publish_outcome_total{
  outcome="ack_no_return"
}[5m]))

# Các attempts returned, NACK hoặc unknown cần theo dõi riêng.
sum by (outcome) (
  rate(app_rabbit_publish_outcome_total[5m])
)
```

Nếu counters không có label `service`, không tự ghép một service khác vào kết quả. Nếu dùng nhiều replicas và scraping nhiều targets, phải tổng hợp nhất quán theo service/application/environment, không trộn staging/prod.

### 10.3. P99 publish confirm đã hoàn thành

Nếu Timer có histogram buckets được export:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(app_rabbit_publish_confirm_duration_seconds_bucket{
      outcome="ack_no_return"
    }[5m])
  )
)
```

Đơn vị ở Prometheus Timer histogram thường là **giây**; muốn hiển thị mili-giây có thể nhân `1000` khi panel yêu cầu. Đây là P99 của **attempts hoàn thành** với outcome `ack_no_return`, **không** bao gồm những attempts còn pending. Khi có ít samples, P99 không đủ tin cậy để ra quyết định capacity. Có thể cần `sum by (le,service)` để không trộn các dịch vụ.

### 10.4. Số consumer commits so với publish outcomes

```promql
sum(
  rate(app_rabbit_consume_outcome_total{
    outcome="committed"
  }[5m])
)
```

**Cảnh báo:** không lấy hai rates trên trừ nhau để khẳng định loss rate nếu messages fanout sang nhiều queues, một publisher retry cùng event, consumer redeliver hoặc service đo các business stages khác nhau. Hãy chỉ dùng phép so gần đúng khi đã chứng minh cùng một logical stream, một queue copy, không redelivery đáng kể và phạm vi thời gian phù hợp.

### 10.5. Bảng đề xuất dashboard cho điều tra

| Panel | Series/nguồn | Giải thích khi kết hợp |
| --- | --- | --- |
| Queue ready/unacked theo vhost + queue | RabbitMQ queue gauges. | Backlog chờ giao khác in-flight chờ ACK. |
| Consumer count | Broker queue gauge. | Phân biệt thiếu consumers và xử lý chậm. |
| Publisher attempt/outcome rates | App Micrometer counters. | Thấy send, confirm ACK, returned, NACK, unknown. |
| Confirm p95/p99 và pending age | App Timer + gauges. | Phân biệt broker chậm và confirms chưa có kết quả. |
| Consumer commit/failure rates | App + DB counters. | Phân biệt broker deliveries và side effects thực sự. |
| Consumer processing p95/p99 | App Timer. | Giải thích unacked tăng khi DB/API chậm. |
| DLQ/expired/redeliver | Broker metrics + app logs. | Phân biệt TTL, poison/reject và retry. |
| Node alarm, disk, memory, network | Broker/system metrics. | Liên hệ confirm latency/backpressure với tài nguyên. |
| Reconnects/connection closures | Broker + client logs. | Phát hiện failover, DNS/LB, TLS và network. |
| Oldest outbox event age | Source DB/application. | Đo freshness nghiệp vụ ngay cả khi queue trống. |

### 10.6. `rate` theo cửa sổ và scrapes bị thiếu

Với workload bursty, `rate(...[1m])` nhạy nhiễu và có thể không đủ samples; `rate(...[5m])` mượt nhưng phản ứng trễ hơn. Khi incident bắt đầu nhanh, so các cửa sổ và xem số scrape samples/targets `up`.

Một panel hiện “0” có thể do:

- Dữ liệu thật sự bằng 0.
- Metric chưa được export hoặc label filter sai.
- Exporter/scrape target down, query trả no data nhưng dashboard hiển thị 0.
- Một instance vừa restart làm counters reset.
- Thời gian query ngoài retention hoặc lệch UTC.

**Phân biệt no data với true zero** trước khi kết luận “không có publishes”.

## 11. Tám mẫu triệu chứng và nguyên nhân thường gặp

### 11.1. Mẫu A — Ready tăng, consumers bằng 0

**Broker:**

```text
orders / inventory.order-created.q
  ready: 2.100 -> 8.900
  unacked: 0
  consumers: 0
  node alarms: none
```

**App logs:** publisher có confirms ACK, Inventory không có `consume.received` mới; logs container hiển thị listener startup failed hoặc AMQP authentication/queue declaration error.

**Giả thuyết mạnh:** consumer không đăng ký được hoặc service không chạy. Điều này khác việc DB xử lý chậm.

**Bằng chứng cần kiểm tra:** `@RabbitListener` queue name, vhost, user read permission, connection errors, `RabbitAdmin` declaration mismatch, readiness/kubernetes endpoints, number of listener containers. Một pod Running không có nghĩa listener đang subscribe.

**Khắc phục đúng:** phục hồi listener/connection và giám sát consumer commit/s, backlog drain. Không tăng TTL hay purge queue làm “fix” nếu nguyên nhân là thiếu consumers.

### 11.2. Mẫu B — Ready thấp, unacked tăng, DB latency cao

**Broker:** `consumers=10`, `ready≈0` hoặc tăng chậm, `unacked=500`; delivers vẫn có nhưng ACK rate giảm.

**App logs/traces:** `consume.received` xuất hiện; DB pool exhausted, `SQLTimeoutException` hoặc transaction duration p99 tăng; `business.committed` giảm.

**Giả thuyết mạnh:** deliveries đã được prefetched nhưng handlers/DB bị nghẽn; queue depth ready có thể đánh lừa.

**Kiểm tra tiếp:** prefetch/concurrency, thread pool, DB connection pool/locks, transaction durations, ACK mode, message redelivery. Với Spring `AUTO`, method chưa return thành công thì broker còn chờ ACK. Nếu consumer bị crash sau commit, có thể redelivery.

**Hướng xử lý:** giới hạn prefetch/concurrency phù hợp downstream, khắc phục DB, áp backpressure ở producer khi cần. Không tăng consumer count vô hạn khiến DB càng nghẽn.

### 11.3. Mẫu C — Publisher ACK cao nhưng main queue không nhận, returns tăng

**Broker:** queue ingress không tăng hoặc routing thay đổi sau deploy. **App:** `rabbit.publish.outcome=RETURNED` tăng; logs gồm routing key mới `orders.created.v2` nhưng binding vẫn là `orders.created`.

**Nguyên nhân ưu tiên:** exchange/routing key/binding/vhost mismatch. Confirm ACK chỉ phản ánh broker xử lý publish, không chứng minh message đến đúng queue.

**Kiểm tra:** `list_exchanges`/`list_bindings` trong đúng vhost, alternate exchange, mandatory flag, actual app config của deployment. Nếu publisher không bật mandatory returns, ACK có thể xuất hiện mà không có returned event, nên cần topology test và source/outbox reconciliation.

**Hướng xử lý:** sửa binding hoặc producer key theo contract đã duyệt, không mở wildcard `#` tùy tiện. Replay events chưa xử lý bằng stable `eventId` và idempotent consumer.

### 11.4. Mẫu D — Ready giảm, expired/DLQ tăng, consumer vừa down

**Broker:** `messages_ready` giảm, TTL policy `message-ttl=3000`, queue DLQ hoặc dead-letter rate tăng. **App:** Inventory outage 15 phút; khi khởi động lại không còn events cũ.

**Giả thuyết:** messages đã expire trong lúc chờ. Có thể chúng vào DLQ nếu DLX/routing đúng, hoặc bị loại nếu không có đường dead-letter bảo đảm.

**Kiểm tra:** queue-level/per-message TTL, policy/operator policy, `x-death.reason=expired` ở DLQ, oldest event age, time of outage và routing của DLX.

**Hướng xử lý:** xác định business deadline/retention, sửa policy có kiểm soát, đảm bảo DLQ capacity và replay theo source/outbox; không tự đặt TTL vô hạn vì disk capacity có giới hạn.

### 11.5. Mẫu E — Ready và unacked bằng 0 nhưng DB không có record

**Broker:** queue trống, ACK/delivery counts có thể tăng. **App:** `consume.received` có eventId, tiếp theo `business.failed`, nhưng listener return bình thường hoặc dùng raw Java autoAck/noAck.

**Giả thuyết:** premature ACK hoặc handler nuốt exception. Với Java Client `basicConsume(..., true, ...)`, broker coi delivery đã ACK khi gửi; với Spring `AcknowledgeMode.AUTO`, container ACK sau listener method thành công, nên method nuốt lỗi có thể gây hiệu ứng tương tự.

**Kiểm tra:** effective listener ACK mode, source code catch/error handling, transaction commit logs/DB ledger, competing consumers. Không tự kết luận RabbitMQ đã drop message.

**Hướng xử lý:** ACK sau durable processing, propagate exception đúng, bounded retry/DLQ và idempotency. Những events đã ACK nhưng DB không commit cần đối soát nguồn/outbox, không thể chỉ “nack lại” từ queue trống.

### 11.6. Mẫu F — Confirm p99 tăng, pending confirms tăng, broker disk alarm

**Broker:** disk free gần ngưỡng, alarm active, disk write latency hoặc inter-node replication lag tăng. **App:** `rabbit.publish.attempt` đều, valid confirm throughput giảm, oldest pending age tăng; callback success p99 có thể vẫn thấp vì những attempts đang treo chưa xuất hiện trong histogram.

**Giả thuyết:** broker resource pressure/flow control, storage/replication bottleneck hoặc disk alarm.

**Kiểm tra:** `rabbitmq-diagnostics check_local_alarms`, free disk, disk I/O, queue leader distribution, quorum members, network RTT, connection blocked status và outbox backlog. Không coi mọi timeout là message chưa được broker nhận.

**Hướng xử lý:** backpressure, giảm offered load hoặc tăng dung lượng/consumer capacity theo runbook; không tắt alarm hay purge dữ liệu nghiệp vụ để tạo con số TPS đẹp. Giữ logical event IDs khi retry unknown outcomes.

### 11.7. Mẫu G — Reconnect storm, redelivery và duplicate DB attempts

**Broker:** connections/channels churn tăng, một node vừa rolling restart, redeliveries tăng; queue unacked dao động. **App:** `connection.closed`, `consumer.restarted`, `redelivered=true`, `publish.unknown` và unique constraint duplicate events.

**Giả thuyết:** failover/reconnect bình thường nhưng application recovery/retry tạo nhiều attempts hoặc client reconnect về node sai.

**Kiểm tra:** thời điểm deploy/LB drain, connection targets, `eventId` ổn định hay bị tạo mới khi retry, DB idempotency, consumer ACK timing. Quorum queue có thể healthy nhưng duplicate deliveries vẫn là bình thường theo at-least-once semantics.

**Hướng xử lý:** bounded reconnect with jitter, consumer dedup, outbox/attempt ledger, không ack trước business commit và không chạy lại toàn bộ outbox một cách không kiểm soát.

### 11.8. Mẫu H — Một node healthy, nhưng queue quan trọng thiếu quorum

**Broker:** `rabbitmq-diagnostics ping` tới node A thành công, TCP listener mở; `cluster_status` có members offline, queue-specific quorum status thiếu majority/leader. **App:** connections vẫn open nhưng publish confirm pending hoặc consumer không tiến triển.

**Giả thuyết:** queue unavailable vì voting members/leader/partition, không phải chỉ DNS/auth.

**Kiểm tra:** actual quorum queue members/majority, inter-node connectivity, replica lag, disk alarms và queue type; không dùng tổng cluster node count thay queue membership.

**Hướng xử lý:** kích hoạt cluster recovery playbook, bảo toàn data volumes và members. **Không `force_reset`/`forget_cluster_node` tùy tiện**, vì có thể làm mất thêm dữ liệu.

## 12. Decision tree phân loại nhanh khi “message thất lạc”

```mermaid
flowchart TD
    A["App báo thiếu một event"] --> B{"Outbox/DB source có eventId?"}
    B -->|Không| C["Điều tra nguồn tạo event, transaction/HTTP path"]
    B -->|Có| D{"Publish attempt có confirm/return outcome?"}
    D -->|Unknown| E["Kiểm tra connection, pending confirms, broker alarms; đối soát/retry idempotent"]
    D -->|Returned| F["So exchange, key, binding, vhost và alternate exchange"]
    D -->|ACK no return| G{"Queue ingress / consumer metrics?"}
    G -->|"ready tăng, consumers=0"| H["Listener registration/AMQP auth/queue mismatch"]
    G -->|"unacked cao"| I["Processing/DB/prefetch/ACK lifecycle"]
    G -->|"DLQ/expired tăng"| J["TTL/DLX/overflow/rejection"]
    G -->|"ready=0, unacked=0"| K["Tìm consume.received, DB commit, ACK mode, competing consumer"]
    E --> L["Kết luận với event ID + broker metrics + business ledger"]
    F --> L
    H --> L
    I --> L
    J --> L
    K --> L
```

Sơ đồ là **triage**, không chứng minh duy nhất một root cause. Trong một incident có thể cùng lúc thay routing key, làm consumer fail và tạo DLQ spike. Điều tra phải theo từng event class và change window.

## 13. Runbook incident theo chứng cứ: từ báo động đến root cause

### 13.1. Bước 0 — Xác định mức độ, chủ sở hữu và phạm vi

```text
Incident ID:     RMQ-INC-2026-LAB-014
Environment:     production/staging (ghi rõ)
Cluster / vhost: orders-rmq-a / orders
Affected flow:   OrderCreated -> Inventory Service
Exchange / key:  orders.events.x / orders.created
Target queue:    inventory.order-created.q
Start window:    2026-11-28T08:00:00Z
Service owners:  Order Publisher, Inventory Consumer, RabbitMQ SRE
User impact:     pending inventory reservations / freshness SLA
Severity / RTO:  theo incident policy
```

Tách **phạm vi business** khỏi phạm vi kỹ thuật: một queue lỗi có thể ảnh hưởng 5.000 đơn/h, nhưng một instance consumer lỗi có thể chỉ ảnh hưởng một phần lưu lượng. Đừng tuyên bố “RabbitMQ cluster down” khi chỉ một queue thiếu consumers.

### 13.2. Bước 1 — Giữ snapshot read-only trước thay đổi

Thu các bằng chứng có timestamp UTC:

1. Broker nodes running, resource alarms, partitions và RabbitMQ version.
2. Queue ready/unacked/consumers tại **đúng vhost/queue**.
3. Rates publisher valid confirms, returned/NACK/unknown và pending age.
4. Consumer commits/failures, processing p99, DB errors, retries/DLQ.
5. Topology exchange/binding/policies và thay đổi deploy trong incident window.
6. Mẫu `eventId` bị ảnh hưởng từ nguồn/outbox để truy cứu per-event.

Nếu dashboard mất dữ liệu, đánh dấu **telemetry gap** thay vì giả định giá trị 0. Ưu tiên CLI/API read-only. Không tự purge queue hoặc reset cluster để “kéo metrics về bình thường”.

### 13.3. Bước 2 — Xây timeline từ ít nhất hai nguồn độc lập

| Mốc | Application evidence | Broker evidence | Mức chắc chắn |
| --- | --- | --- | --- |
| Event created | Outbox/DB commit. | Chưa có. | Cao rằng source có event. |
| Publish called | `publish.attempt` log. | Có thể chưa có. | Cao rằng app đã thử gửi. |
| Broker accepted | `publish.confirm_ack`. | Publish rate/counters thay đổi. | Cao về confirm nếu callback đáng tin, chưa đủ business routing. |
| Message routed | Mandatory no-return + contract test; hoặc consume receipt. | Queue ingress/topology. | Mức tùy evidence per-event. |
| Consumer received | `consume.received` với eventId. | Delivery counters/unacked. | Cao về delivery nếu ID nhất quán. |
| Business processed | DB row + transaction commit. | Không quan sát trực tiếp. | Cao về business state. |
| Consumer ACK | `ack_requested` nếu MANUAL hoặc container metrics. | ACK counters. | ACK request không là broker confirmation per delivery. |

Đánh dấu từng hàng là **observed**, **inferred** hoặc **unknown**. Mỗi mức unknown cần bước thu thập/đối soát, không tự lấp bằng giả định.

### 13.4. Bước 3 — Đặt các giả thuyết có thể bác bỏ

Ví dụ alert `messages_ready` tăng:

| Giả thuyết | Dự đoán nếu đúng | Bằng chứng bác bỏ |
| --- | --- | --- |
| H1: Consumer offline | Consumers ≈ 0, không có `consume.received` mới. | Consumers vẫn đăng ký và commit rate bình thường. |
| H2: DB chậm | Unacked/processing duration/DB errors tăng, commit/s giảm. | DB healthy, unacked thấp, consumers không đăng ký. |
| H3: Publisher tăng tải | Per-queue ingress/s tăng, consumer commit/s tương đối ổn. | Ingress/s không tăng, consumer commit/s giảm. |
| H4: Retry loop | Redelivery/retry/DLQ rates tăng, event IDs lặp. | Không có retried events và message lineage là mới. |
| H5: Queue routing đổi | New binding/traffic redistribution, ingress khác queue trước. | Topology không đổi và ingress cùng phân bố. |

Không thể chứng minh H2 chỉ vì `DB CPU cao` và `ready tăng` cùng lúc; DB CPU có thể tăng vì một workload khác. Cần liên kết connection pool, SQL transaction durations và event IDs đúng consumer.

### 13.5. Bước 4 — Test một biến trong staging hoặc canary an toàn

- Với binding lỗi: publish synthetic `eventId` tới exchange/key theo contract, kiểm tra returned + đúng queue.
- Với consumer DB lỗi: mô phỏng DB timeout trên integration test, theo dõi `business.failed`, NACK/DLQ, không nuốt exception.
- Với TTL: đặt TTL ngắn trên **queue lab riêng**, không đổi policy production rồi chờ message mất.
- Với network: đo DNS/TCP/TLS/AMQP từ **client runtime**, không giả định ping broker là ứng dụng truy cập được.
- Với quorum: thử failure trong cluster lab đủ replicas, không network-partition production để chứng minh giả thuyết.

Mỗi test nên có **kết quả mong đợi** và **điều kiện thất bại** định nghĩa trước; không chỉ “chạy lại rồi thấy xanh”.

### 13.6. Bước 5 — Mitigation và điều kiện dừng

| Root cause khả dĩ | Mitigation có kiểm soát | Khi phải STOP / escalate |
| --- | --- | --- |
| Consumer offline | Khôi phục listener/credentials/queue name; canary consume. | Reconnect storm, consumer lỗi liên tục, DLQ tăng mạnh. |
| DB bottleneck | Giảm prefetch/concurrency nếu quá tải, backpressure upstream; tăng DB capacity hợp lệ. | DB commits gần 0, oldest event age vượt SLA. |
| Routing mismatch | Sửa exchange/key/binding chính xác; test mandatory return. | Fix làm leak data sang queue khác, changed blast radius không rõ. |
| TTL/DLX sai | Sửa policy có approval và điều tra DLQ/retention. | Event nghiệp vụ bị expired trước deadline hoặc DLQ unavailable. |
| Auto ACK/premature ACK | Sửa ACK mode/transaction handling, thêm idempotency; replay nguồn. | Có xác nhận mất side effects bắt buộc không thể replay. |
| Disk alarm/quorum issue | Giảm ingest và khôi phục storage/members theo playbook. | Mất majority/data integrity hoặc alarm không an toàn. |
| Publish confirms unknown | Giữ outbox pending, retry bounded với stable event ID. | Pending age và error budget vượt ngưỡng. |

**Mitigation có thể làm thay đổi dữ liệu**, nên phải có owner/approval và audit khi ảnh hưởng queue/producers/consumers production. Không dùng lệnh `reset`, `force_reset` hoặc `purge` như phản xạ điều tra.

### 13.7. Bước 6 — Đóng incident sau khi nghiệp vụ đã được đối soát

Điều kiện đóng:

1. Valid publisher confirm success rate và routed messages trở lại baseline.
2. Consumer committed/s đủ để xử lý ingress, backlog ổn định/giảm.
3. Oldest pending event age, DLQ, retries và error rates dưới SLO.
4. Không có customer-facing missing/duplicate business effect chưa được triage.
5. Event IDs trong incident window đã đối soát với source/outbox/processed-event ledger.
6. Có timeline root cause, trigger, contributing factors, mitigation, rollback và các telemetry gaps.

**Không đóng incident chỉ vì `messages_ready=0`**. Điều đó có thể là luồng xử lý khỏe hoặc một lỗi autoAck/TTL đã loại hết messages.

## 14. Case study định lượng: backlog tăng dù publisher confirm ổn

Giả sử `inventory.order-created.q` chỉ nhận **một bản cho mỗi event**, chưa có replay/TTL/overflow đáng kể trong cửa sổ đo. Lấy kết quả broker và application theo cùng một khoảng steady-state dài 10 phút:

```text
Queue ingress (broker):            2.800 messages/s
Consumer business commit (app):    2.000 events/s
Consumer ACK (broker):             gần 2.000 deliveries/s
Consumer redeliveries:             không đáng kể
Publisher valid confirms (app):    2.800 events/s
Consumers registered:              8
Ready queue trend:                  tăng đều
DB transaction p99:                850 ms, tăng từ baseline 100 ms
```

Trong các **giả định này**, backlog tăng ròng gần:

\[
\Delta Q \approx (2.800 - 2.000) \times (10 \times 60) = 480.000
\]

Điều này chỉ là mô hình xấp xỉ, vì trong thực tế có prefetched unacked, retries, redeliveries, TTL, requeue, fanout và batch processing. Không áp công thức trên khi metrics ở khác scopes.

### 14.1. Kết luận có căn cứ

- Publisher valid confirms ổn, nên **chưa có bằng chứng publisher lỗi**.
- Queue ingress lớn hơn tốc độ commits, nên **downstream không theo kịp** trong cửa sổ đó.
- DB transaction p99 tăng đồng thời, tạo một **giả thuyết mạnh về DB bottleneck**.
- Cần kiểm tra DB locks/pool, handler concurrency, unacked age và có phải commit rate bị giới hạn bởi nghiệp vụ khác hay không.
- Không phải cứ tăng thêm `@RabbitListener` consumers là throughput tăng: nếu DB pool/lock đang đầy, thêm consumers có thể xấu hơn.

### 14.2. Capacity recovery

Nếu sau khắc phục DB, consumer có thể commit `3.200 events/s` trong khi publisher tiếp tục tạo `2.800 events/s`, tốc độ xả ròng khoảng:

```text
3.200 - 2.800 = 400 events/s
480.000 / 400 = 1.200 s ≈ 20 phút
```

Nếu SLA chỉ cho phép event lag tối đa năm phút, **một sự cố 10 phút có thể còn tác động dài hơn sau khi DB đã khỏe**. Runbook phải có backpressure/capacity headroom và theo dõi oldest event age.

### 14.3. Không nhầm p99 broker với p99 business

`publish.confirm.latency` đo đến broker confirm; `consumer.processing.duration` đo handler/DB; end-to-end freshness đo từ event creation đến business commit. Ba metric này dùng **mốc bắt đầu/kết thúc khác nhau** và không thể lấy p99 của từng đoạn rồi cộng thành p99 end-to-end một cách chính xác.

Muốn báo p99 end-to-end, cần đo trên các events hoàn tất thật, dùng timestamps có quản lý clock skew hoặc event lifecycle record đáng tin. Tránh nhìn p99 publisher nhỏ rồi kết luận event latency nhỏ.

## 15. Case study: confirm ACK tăng nhưng `business.processed` không tăng

Sau release của `Order Service`, topic exchange routing key từ `order.created` đổi thành `orders.created.v2`. Queue Inventory vẫn bind bằng `order.created`.

| Quan sát | Dữ liệu | Diễn giải |
| --- | --- | --- |
| Publisher attempts | Tăng bình thường. | Có gửi attempts. |
| Publisher confirms | ACK ~99,99%. | Broker xử lý publish; chưa đủ routing evidence. |
| Publisher returns | Bắt đầu tăng đúng thời điểm deploy. | Strong evidence messages unroutable theo mandatory. |
| Inventory queue ready | Không tăng. | Không có backlog ở queue đích; có thể message không vào queue. |
| Inventory consume.received | Không có event IDs mới. | Không có bằng chứng consumer nhận. |
| Broker binding | Cũ: `order.created`, khác key mới. | Đã tìm thấy mismatch cụ thể. |
| Inventory DB | Không có processed-event rows mới. | Business không tiến triển. |

**Root cause:** key ở producer và binding ở broker không còn khớp theo exchange semantics, đã được xác minh bằng event test và topology snapshot tại thời điểm lỗi.

**Mitigation:** cập nhật publisher key hoặc binding đúng contract, thử synthetic event, giữ mandatory returns + correlated confirms; replay những logical events thiếu từ outbox/source. Nếu producer chỉ log `send success` và không bật returns, mất nhiều thời gian hơn để phát hiện sai routing.

### 15.1. Phân biệt correlation và cause ở đây

`publisher confirm ACK` và `business processed=0` chỉ là hai quan sát. **Binding mismatch** được xác định khi có đủ:

1. Actual exchange type và routing key tại thời điểm publish.
2. Actual binding key trong cùng vhost ở thời điểm đó.
3. Mandatory return hoặc test tái hiện trên topology tương ứng.
4. Consumer không có receipt và DB thiếu commit của affected events.

Sửa binding chỉ nên thực hiện theo topology owner/IaC; thêm wildcard `#` vô điều kiện có thể đưa events vào queue không đúng nghiệp vụ hoặc lộ dữ liệu.

## 16. Case study: log `consumer.received` nhưng DB không có order

Broker hiển thị queue ready thấp, unacked gần 0, delivery/ACK throughput bình thường. Inventory code sau rollout:

```java
// ANTI-PATTERN: Spring @RabbitListener với AcknowledgeMode.AUTO
try {
    inventoryProcessor.commitOnce(eventId, body);
} catch (Exception error) {
    log.error("Unable to commit, eventId={}", eventId);
}
// Method return bình thường => container có thể ACK delivery.
```

**Bằng chứng:**

- `consume.received` có event ID.
- DB log có exception/rollback, processed-event row không tồn tại.
- Listener không throw/reject/NACK; container `AUTO` xem method thành công.
- Broker ACK counter tăng, queue không còn delivery đó.

**Root cause:** ứng dụng nuốt lỗi handler, làm container ACK sớm so với business commit. Nó không phải RabbitMQ tự làm mất message.

**Fix:** propagate exception hoặc xử lý terminal failure có kiểm soát, retry budget và DLQ; dùng durable idempotency. Các events đã được ACK mà không commit cần replay từ nguồn nếu còn, vì broker **không còn delivery có thể redeliver**.

Nếu listener được cấu hình Spring `acknowledge-mode: none` hoặc raw Java `autoAck=true`, broker sẽ tự coi delivery được ACK mà không chờ handler, đó là **một nhánh nguyên nhân khác**. Phải kiểm tra effective configuration chứ không chỉ từ khóa “auto” trong log.

## 17. Thực hành: dựng một góc quan sát RabbitMQ riêng

Các thao tác thay đổi dưới đây **chỉ dành cho lab cô lập**. Không dùng broker production để cố tình tạo unroutable messages, xóa consumers, làm chậm DB hoặc gây disk alarm.

### 17.1. Docker Compose tối giản

Ví dụ `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-observability-lab
    environment:
      RABBITMQ_DEFAULT_USER: ${RABBITMQ_USER:?required}
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?required}
      RABBITMQ_DEFAULT_VHOST: orders
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    volumes:
      - rabbitmq-lab-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "check_running"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rabbitmq-lab-data:
```

Đây là single-node lab. Không có quorum redundancy, TLS listener hay triển khai production đầy đủ. Tag image minh họa, production nên pin exact version/digest đã thử nghiệm. `RABBITMQ_DEFAULT_USER/PASS/VHOST` chỉ tác động bootstrap theo trạng thái broker/volume; đổi env khi volume đã có dữ liệu không có nghĩa reset credential.

### 17.2. Bật Prometheus plugin trong lab nếu chưa có

```bash
# Chỉ chạy sau khi broker lab đã startup và plugin chưa enabled.
docker compose exec rabbitmq rabbitmq-plugins list -e

# MUTATING: chỉ dành cho broker lab, không chạy production tùy tiện.
docker compose exec rabbitmq rabbitmq-plugins enable rabbitmq_prometheus

# Trên Docker host, khi plugin listener 15692 hoạt động.
curl --fail --silent --show-error \
  http://127.0.0.1:15692/metrics
```

Nếu `curl` không kết nối được, kiểm tra plugin enabled, listener port thực tế, Docker port mapping và log broker. Không mở metrics public; bind `127.0.0.1` trong lab chỉ cho host local. Plugin có thể đã được bật bởi image/chart; **không** mặc định rằng lệnh enable luôn cần thiết.

### 17.3. Topology test

Chọn các resources độc lập:

| Resource | Giá trị |
| --- | --- |
| Vhost | `orders` |
| Exchange | `diag.orders.events.x` (direct) |
| Main queue | `diag.orders.created.q` |
| Binding key | `orders.created` |
| DLX | `diag.orders.dlx` |
| DLQ | `diag.orders.failed.q` |
| Sample eventId | `evt-observe-101` |
| Workflow ID | `flow-observe-77` |

Provision bằng Spring `@Bean` fixture, test setup hoặc IaC trong vhost lab. Nếu sử dụng Spring RabbitAdmin để declare, account lab cần `configure`; không đưa quyền admin này sang producer runtime production.

### 17.4. Test A — Consumer tạm dừng, backlog ready tăng

1. Không start Inventory consumer; chỉ start broker và publisher.
2. Publish 100 messages `eventId` khác nhau với binding đúng.
3. Ghi số `publish.attempt`, confirm outcomes, queue depth/consumers trước và sau.
4. Xem `rabbitmqctl list_queues -p orders` và Prometheus queue gauges (nếu được export).
5. Khởi động consumer, ghi `consume.received` và `business.committed`.
6. Quan sát ready giảm, unacked có thể tăng ngắn hạn và commit/s tăng.

**Kết quả mong đợi:** producer confirms có thể hoạt động khi không có consumer; queue giữ backlog (nếu không TTL/overflow và queue đủ khả dụng). Khi listener chạy, ứng dụng mới bắt đầu commit nghiệp vụ. Đây là bằng chứng **publisher confirm không tương đương consumer processed**.

### 17.5. Test B — DB chậm, ready thấp nhưng unacked tăng

1. Dùng consumer fixture có `prefetch=20` và DB giả lập lỗi/chậm trong lab.
2. Publish batches 50–200 events, giữ IDs.
3. Theo dõi `messages_ready`, `messages_unacknowledged`, consumer processing timer và DB commit counter.
4. Cho DB hồi phục, kiểm tra messages được ACK hoặc DLQ/retry đúng policy.

**Kết quả mong đợi:** nhiều deliveries chuyển sang unacked ngay cả khi chưa commit; ready có thể giảm mà nghiệp vụ chưa tiến triển. Phân tích phải dùng **cả unacked và app commit logs**, không dùng ready riêng.

### 17.6. Test C — Routing sai, confirm vẫn ACK

Trong direct exchange chỉ bind `orders.created`:

```java
// Mảnh code: publisher đã cấu hình mandatory returns + correlated confirms.
String json = "{\"eventType\":\"OrderCreated\",\"test\":true}";
publisher.publish("evt-observe-routed-101", "flow-observe-77",
        json, "orders.created");
publisher.publish("evt-observe-no-route-101", "flow-observe-77",
        json, "orders.created.v2");
```

**Lưu ý kỹ thuật:** ví dụ `ObservedEventPublisher` ở mục 8 nhận `routingKey` làm tham số. Chỉ sử dụng giá trị sai `orders.created.v2` trong **fixture của bài lab** để tạo unroutable outcome; không phát event thử sai định tuyến vào exchange production.

Với key không match, bắt mandatory return và confirm; đối chiếu broker queue ingress và binding. Nếu exchange có alternate exchange/binding khác, kết quả khác dự đoán; dùng topology lab đã khóa.

### 17.7. Test D — Spring AUTO nhưng exception bị nuốt

Tạo một listener lab cố ý catch DB exception rồi return:

```java
// ANTI-PATTERN, chỉ chạy trên dữ liệu lab.
try {
    inventoryProcessor.commitOnce(eventId, body);
} catch (RuntimeException error) {
    log.error("lab.swallowed_failure eventId={}", eventId);
}
// Spring AUTO container có thể ACK dù DB không commit.
```

Ghi queue ACK trends, `consume.received`, `business.failed` và processed-event ledger. Sau đó sửa thành **throw lỗi**, áp retry/DLQ đúng và quan sát khác biệt. Nếu đang dùng Spring `AcknowledgeMode.NONE`, diễn giải sẽ khác vì broker noAck từ đầu.

### 17.8. Test E — TTL và DLQ

Chỉ dùng queue lab đặt message TTL một vài giây và DLX:

1. Đảm bảo không có consumer trên main queue.
2. Publish event có `messageId`/event ID ổn định.
3. Poll queue metrics và DLQ metrics với deadline, không assert cứng đúng mili-giây hết hạn.
4. Đọc redacted DLQ header `x-death.reason=expired` bằng test consumer được phép.
5. Giải thích vì sao `main.ready=0` không có nghĩa event chưa từng được broker nhận.

Nếu DLX/binding sai, expired messages có thể không vào DLQ. Không sử dụng message TTL ngắn trên queue nghiệp vụ thật để “dễ thấy metrics”.

### 17.9. Test F — Reconnect và duplicate

Trong cluster lab hoặc một integration-test broker riêng:

1. Publisher phát event với stable `eventId`, tạo `attemptId=a1`.
2. Ngắt connection có kiểm soát khi confirm pending.
3. Đánh dấu outcome `UNKNOWN`, retry cùng event ID với `attemptId=a2`.
4. Consumer dùng unique constraint `(consumer,eventId)` để không tạo side effects trùng.
5. Kiểm tra app logs/outbox/DB và broker redelivery counters; ghi lý do không thể suy từ timeout rằng first attempt chưa được broker nhận.

**Không** inject network partition hoặc kill voting members của cluster production. Các kết quả này phải được xác minh ở lab với một protocol/test harness có thể quan sát.

## 18. Ma trận kiểm thử correlation và điều tra sự cố

Các ca dưới đây cần được kiểm tra trong CI/staging với fixtures nhất quán, không chạy destructive fault injection trên broker có dữ liệu thật.

| ID | Điều kiện thử | Broker evidence | App/DB evidence và điều cần chứng minh |
| --- | --- | --- | --- |
| **T01** | Publish đúng exchange/key/vhost. | Queue ingress/ready hoặc delivery đúng. | Confirm ACK, no returned, event được consumer nhận. |
| **T02** | Publish tới sai binding key. | Không route vào queue đích. | Return với mandatory; không tính là delivery thành công. |
| **T03** | Publisher không bật mandatory. | Queue đích không nhận. | Confirm ACK không đủ chứng minh routing. |
| **T04** | Exchange có alternate exchange. | Message có thể vào fallback queue. | Không kết luận unroutable chỉ từ main queue trống. |
| **T05** | Producer và consumer khác vhost. | Queue trùng tên nằm vhost khác. | Effective app config và logs xác định mismatch. |
| **T06** | Consumer process không chạy. | Consumers=0, ready tăng. | Publisher confirm có thể ACK dù business commit=0. |
| **T07** | Consumer đăng ký sai queue. | Queue cần xử lý consumers=0. | Listener logs/queue name khác contract. |
| **T08** | DB xử lý chậm, prefetch cao. | Unacked cao, ready thấp/dao động. | Processing p99 tăng, committed/s giảm. |
| **T09** | DB pool exhausted. | Queue backlog tăng, broker không alarm. | SQL pool/timeout logs xác định downstream bottleneck. |
| **T10** | Spring AUTO listener throw exception. | NACK/requeue/DLQ tùy config. | Handler failed; không ACK success tự động. |
| **T11** | Spring AUTO nuốt exception. | ACK/delivery kết thúc, queue trống. | DB không commit; log cảnh báo swallowed exception. |
| **T12** | Spring NONE/raw Java autoAck=true. | Unacked thường không giữ delivery. | Consumer crash không tự redeliver; business mất. |
| **T13** | Manual ACK sau DB commit. | Broker ACK may arrive after commit. | Processed-event ledger tồn tại trước ACK request. |
| **T14** | Crash sau commit trước ACK. | Redelivery có thể xảy ra. | Dedup prevents duplicate business side effect. |
| **T15** | Producer retry sau unknown confirm. | Có thể có nhiều queue copies/deliveries. | Stable event ID, distinct attempt IDs, idempotency. |
| **T16** | TTL ngắn, consumer down. | Expired/dead-letter trends và DLQ. | `x-death.reason=expired` khi có DLQ entry. |
| **T17** | DLX binding sai. | DLQ không tăng như mong đợi. | App/source event reconciliation phát hiện mất đường recovery. |
| **T18** | Max-length overflow. | Overflow/drop/reject behavior theo policy. | Không nhầm với consumer ACK hoặc TTL. |
| **T19** | Quorum thiếu majority. | Queue-specific member status degraded. | Pending confirms/consumer stall dù AMQP listener còn mở. |
| **T20** | Broker disk/memory alarm. | Resource alarm, flow control, publish pressure. | Pending confirm age và outbox lag tăng. |
| **T21** | Connection/LB failover. | Connections churn, consumers đăng ký lại. | Reconnect logs, unknown confirms/redelivery, idempotency. |
| **T22** | Node restart làm counter reset. | Counter series reset, scrape gap có thể xảy ra. | Rate query không bị hiểu sai như âm throughput. |
| **T23** | Metrics series no data. | Prometheus scrape target xuống. | Không coi missing metric là actual zero. |
| **T24** | App log pipeline trễ. | Broker metrics vẫn đều. | Log ingestion delay khác eventTime, join với window dung sai. |
| **T25** | Clock skew giữa broker và client. | Timestamps lệch. | Join dựa event ID và monotonic durations, không cộng trừ wall clocks mù. |
| **T26** | Fanout một publish tới 3 queues. | Enqueue/deliver count lớn hơn publishes. | Không báo loss hoặc duplicate do so sai scopes. |
| **T27** | Consumer redelivery cùng eventId. | Delivery count tăng hơn successful commits. | DB idempotency/processed ledger giải thích số đếm. |
| **T28** | Trace sampling bỏ mất event. | Broker và app counters vẫn có. | Không có trace không đồng nghĩa event chưa chạy. |
| **T29** | Log chứa secret hoặc PII. | Không liên quan broker health. | Redaction test phát hiện và chặn log unsafe. |
| **T30** | E2E synthetic event sau mitigation. | Queue/confirm/ACK metrics theo contract. | Event được DB commit, retry/DLQ/freshness trong SLO. |

### 18.1. Tiêu chí PASS phải nằm ở đúng tầng

Một integration test cho routing không nên chỉ assert `rabbitTemplate.convertAndSend(...)` không ném exception. Cần confirm/return outcome và consumer/queue observation. Một test ACK mode không nên chỉ assert queue ready=0; cần **business commit row** và redelivery behavior khi process crash.

### 18.2. Poll điều kiện có deadline

Trong bài test async, tránh `Thread.sleep(3000)` rồi suy từ một snapshot. Pseudocode:

```java
String eventId = UUID.randomUUID().toString();
publishTestEvent(eventId);

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(processedEventRepository.existsByEventId(eventId))
            .isTrue());
```

Đoạn này **không tự biên dịch** nếu thiếu imports, Awaitility/AssertJ, repository, topology và test harness. Nó chỉ minh họa chờ điều kiện có thể quan sát. Phải có assertions riêng cho publisher confirms, returned outcomes và broker/consumer health nếu bài test muốn chứng minh các tầng ấy.

## 19. Đối soát outbox/processed-event ledger với logs và metrics

Khi cần trả lời **“eventId=evt-101 có được xử lý chưa?”**, metrics tổng hợp không đủ; cần truy vấn durable state theo business contract.

### 19.1. Ví dụ ledger của producer và consumer

Một ứng dụng có thể có hai bảng:

```sql
-- Minh họa schema; không phải schema mặc định của RabbitMQ hoặc Spring.
CREATE TABLE outbox_event (
    event_id VARCHAR(120) PRIMARY KEY,
    created_at TIMESTAMP NOT NULL,
    publish_state VARCHAR(30) NOT NULL,
    last_attempt_id VARCHAR(120),
    last_publish_at TIMESTAMP
);

CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

`outbox_event.publish_state` không nên nhảy thành `PUBLISHED` chỉ vì gọi gửi xong; phải dựa vào publisher outcome theo business routing contract, và unknown outcomes phải được đối soát/retry idempotent. Bảng `processed_event` phải được ghi cùng transaction với business side effect thích hợp; một record được insert trước khi side effect commit rồi transaction rollback phải không còn.

### 19.2. Tra một event trước khi xem dashboard

```sql
-- Chỉ đọc: ví dụ ứng dụng sở hữu schema này.
SELECT event_id, created_at, publish_state,
       last_attempt_id, last_publish_at
FROM outbox_event
WHERE event_id = 'evt-101';

SELECT consumer_name, event_id, processed_at
FROM processed_event
WHERE event_id = 'evt-101';
```

Nếu outbox có event nhưng processed ledger không có, đó là **bằng chứng thiếu business completion ở consumer đích**, chưa tự nói lý do. Sau đó tìm mọi attempts theo eventId trong logs:

```text
eventId=evt-101
  -> publish.attempt attemptId=a1
  -> publish.unknown attemptId=a1 (connection lost)
  -> publish.attempt attemptId=a2
  -> publish.confirm_ack attemptId=a2
  -> consume.received redelivered=true
  -> business.committed
```

Nếu outbox publisher retry cùng event ID hai lần, consumer có thể nhận hai deliveries. **Không** sửa bằng cách xóa một attempt trong logs; dùng idempotency và đối soát kết quả DB.

### 19.3. Câu truy vấn log minh họa

Tùy platform (Loki, Elasticsearch, Splunk, OpenSearch), query syntax khác nhau. Một truy vấn Loki-style có thể là:

```logql
{service="order-publisher", environment="staging"} |= "evt-101"
```

Một truy vấn tương tự ở service consumer:

```logql
{service="inventory-consumer", environment="staging"} |= "evt-101"
```

Hai dòng là **ví dụ**, giả định log labels `service` và `environment` đã được ingest, dòng log chứa event ID trong message, user có quyền xem dữ liệu. Với structured logs JSON, nên dùng field queries của nền tảng để giảm false matches. Nếu event IDs bị sampling/redaction, không thể kết luận event thiếu chỉ vì query trả 0 hits.

### 19.4. Khi nào ledger cũng chưa đủ?

- Payment side effect thực hiện qua HTTP ở hệ thống bên ngoài nhưng chưa có idempotency key/reconciliation.
- Consumer dùng hai databases, một commit thành công còn database thứ hai rollback.
- Producer publish vào hai exchanges khác nhau theo feature flag mà outbox chỉ ghi một status chung.
- Event được xử lý bằng batch và chỉ có aggregate success log.
- Outbox/processed ledger retention ngắn hơn thời gian incident.

Trong các trường hợp đó, cần domain-specific reconciliation hoặc saga state, không hứa “dùng RabbitMQ metrics sẽ tìm lại mọi message đã mất”.

## 20. Các bẫy phân tích dữ liệu cần tránh

| Bẫy | Vì sao gây sai | Cách tránh |
| --- | --- | --- |
| Coi broker CPU thấp là queue healthy | Queue có thể thiếu consumer, DLX sai hoặc business DB lỗi. | Kết hợp queue metrics, node/queue-specific health và app ledger. |
| Coi `ready=0` là không có message thất lạc | Message đã delivered/unacked, ACK rồi, expired hoặc route sai. | Xem unacked, DLQ, confirms/returns, consumer commits. |
| Coi confirm ACK là đã xử lý xong | Confirm thuộc publisher→broker, không phải consumer→DB. | Đọc business commit/processed-event. |
| Tính loss = publish counter − ACK counter | Fanout, retries, redeliveries và scope khác nhau. | Chuẩn hóa logical event count/topology, dùng ledger per-event. |
| Tính `increase` trên gauge | Gauge tăng/giảm tự do, không phải cumulative counter. | Dùng gauge trend và các rate hợp lệ của counters. |
| Dựa vào p99 của successes khi pending tăng | In-flight messages chưa hoàn tất không vào histogram. | Theo dõi pending count/oldest age/timeout. |
| Ghép timestamp không UTC | Timezone hoặc clock skew tạo timeline giả. | UTC, clock sync và join bằng IDs. |
| Ghép mọi logs theo `correlationId` | Một workflow có nhiều events/attempts. | Thêm `eventId` và `attemptId`. |
| Dùng delivery tag làm event ID | Tag chỉ scoped trong channel, có thể lặp lại. | Producer-supplied logical ID ổn định. |
| Không phân biệt no data và zero | Scrape/exporter down có thể bị dashboard hiển thị 0. | `up`/target health, missing-series alerts. |
| Nhìn một node rồi suy cả cluster healthy | Quorum queue có voting members/leader cụ thể. | Cluster+queue-specific status và business test. |
| Nhìn metrics hiện tại để kết luận trạng thái trước rollback | Topology/labels/policies có thể đã đổi. | Lưu snapshots, audit logs và versioned definitions theo incident window. |
| Nhầm raw AMQP autoAck với Spring AUTO | Cơ chế ACK hoàn toàn khác nhau. | Kiểm tra effective ACK mode và handler exception path. |
| Dùng Management Get messages để “đọc thử” | Có thể consume/ACK/requeue, thay trạng thái. | Chỉ đọc metrics/metadata, DLQ test có kiểm soát. |
| Cho event ID vào Prometheus labels | Cardinality tăng mạnh. | Dùng logs/traces/ledger cho IDs; metrics tags hữu hạn. |
| Mở exporter/Management public để debug | Rò topology/thông tin quản trị. | Private network/VPN, TLS, RBAC/least privilege. |
| Tự purge queue khi ready lớn | Mất dữ liệu và xóa chứng cứ. | Backpressure, consumer recovery/capacity, replay plan. |
| Lấy một đồng biến làm nguyên nhân | Deploy cùng lúc có nhiều thay đổi. | Kiểm tra dự đoán có thể bác bỏ bằng event-specific evidence/test. |

### 20.1. Đặt ngưỡng alert theo SLO, không theo một con số máy móc

Một queue best-effort telemetry và một queue thanh toán không thể dùng cùng alarm policy. Ví dụ:

- **Thanh toán/đơn hàng:** valid confirm, no unexpected returned, processing success, oldest unprocessed age, DLQ và duplicate side effect phải được theo dõi nghiêm.
- **Email thông báo:** có thể chấp nhận eventual processing với backlog tạm thời, nhưng cần giới hạn TTL và theo dõi terminal failures.
- **Telemetry có thể mất:** có thể lựa chọn autoAck/noAck theo contract; giảm dữ liệu không đồng nghĩa sự cố kinh doanh như payment loss.

Các ngưỡng `p99 < 100 ms` hoặc `oldest age < 5 phút` chỉ là ví dụ; đội vận hành phải đặt theo workload và RPO/RTO/SLA của hệ thống thật. Một alert tốt có **hướng xử lý**, không chỉ chứa tên metric.

## 21. Checklist production: quan sát đủ để tìm root cause

### 21.1. Publisher và broker path

- [ ] Publisher tạo stable `eventId`/`messageId`, attempt ID khác cho mỗi lần publish.
- [ ] Producer log `publish.attempt`, confirm ACK/NACK, mandatory return và unknown/timeout.
- [ ] Metrics tách valid ACK/no return khỏi returned, NACK và unknown.
- [ ] Có publisher confirm p95/p99 **và** pending count/oldest pending age.
- [ ] Outbox event chỉ được chuyển state theo outcome đã xác minh; retry giữ logical event ID.
- [ ] Có route contract exchange/type/routing key/binding/vhost theo IaC.
- [ ] Broker metrics có ready/unacked/consumer count và rates theo queue/vhost hợp lệ.
- [ ] Metrics/management/CLI phản ánh đúng broker/cluster thực tế, không trộn môi trường.
- [ ] Không sử dụng metric per-queue chưa được exporter cung cấp mà không xác minh.
- [ ] Có metrics/alerts disk/memory alarms, cluster/queue quorum, connections/reconnect churn.

### 21.2. Consumer và business completion

- [ ] Consumer log `consume.received`, error type, business commit, retry và ACK/NACK request theo framework.
- [ ] Spring `AcknowledgeMode.AUTO` và AMQP `autoAck=true` được phân biệt đúng.
- [ ] Listener không nuốt exception khiến container ACK dù DB rollback.
- [ ] Consumer ACK sau durable processing; redelivery được xử lý bằng idempotency.
- [ ] Có DB transaction/processed-event ledger đối soát khi cần RPO nghiêm.
- [ ] Processing p50/p95/p99 và DB error/pool metrics được scrape.
- [ ] DLQ/expired/redelivered/rate/oldest-age metrics và dead-letter routing có test.
- [ ] Prefetch/concurrency được ghi trong deployment config, tránh đọc `ready` một mình.
- [ ] Competing consumers và queue ownership được kiểm tra theo service/vhost.
- [ ] Synthetic business test có event IDs riêng và không gây side effect production.

### 21.3. Logging, tracing và metric hygiene

- [ ] Timestamps UTC ISO 8601, clock skew/scrape lag được theo dõi.
- [ ] Có event ID/attempt ID/correlation ID/trace ID, xác định scope và semantics riêng.
- [ ] Một log `sent` không được đặt tên `broker_confirmed` khi chưa có confirm.
- [ ] Một log `listener.success` không được tuyên bố `broker_ack_confirmed`.
- [ ] Prometheus labels hữu hạn; không dùng IDs mỗi message làm labels.
- [ ] Application metrics nêu rõ scope, đơn vị và ý nghĩa counter/gauge/histogram.
- [ ] Dashboard không hiển thị no data thành zero mà không cảnh báo.
- [ ] Có nguồn logs trung tâm với quyền và retention theo incident window.
- [ ] Trace sampling/ingestion gaps không khiến hệ thống tuyên bố “event không xảy ra”.
- [ ] Secrets, password, Erlang cookie, PII và raw payment payload được redacted.

### 21.4. Incident/runbook

- [ ] Bắt đầu bằng đọc metrics/topology/audit/logs, không purge/delete/reset.
- [ ] Ghi rõ environment, cluster/node, vhost/queue/exchange và time window.
- [ ] Có mẫu timeline phân biệt observed/inferred/unknown.
- [ ] Có danh sách hypotheses, predicted evidence và phép test có thể bác bỏ.
- [ ] Nắm sự khác nhau giữa publish confirms, mandatory returns, delivery và DB commit.
- [ ] Có kịch bản xử lý thiếu consumer, DB chậm, routing mismatch, TTL/DLX, autoAck và quorum.
- [ ] Mọi mitigation thay đổi policies/topology/ACL/ACK mode đều có owner, approval và rollback.
- [ ] Có SLO/evidence xác định **khi nào phải STOP hoặc escalate**.
- [ ] Có outbox/DLQ/replay đối soát, bounded/idempotent, không lặp vô hạn.
- [ ] Đóng incident bằng business state reconciliation, không bằng một dashboard xanh duy nhất.

## 22. Bài tập thực hành và câu hỏi tự đánh giá

### Bài A — Queue ready tăng từ 0 lên 48.000 trong một phút

Bạn có các thông số:

```text
Queue ingress:                  2.600 messages/s
Consumer DB committed:         1.800 events/s
Consumers registered:          6
Publisher confirms:            ACK rate bình thường
DB transaction p99:            900 ms (baseline 80 ms)
```

Hãy tính backlog tăng lý thuyết trong 60 giây khi giả định một publish tương ứng một queue copy, không có TTL/retry/redelivery đáng kể. Sau đó chỉ ra **ba phép kiểm tra** để chứng minh hay bác bỏ giả thuyết DB bottleneck. Vì sao không thể sửa bằng cách chỉ tăng số publishers?

**Gợi ý:** `(2.600 - 1.800) × 60 = 48.000`. Đây chỉ là ước lượng dưới giả định đã nêu; backlog thực có thể bị ảnh hưởng bởi unacked, prefetch và queue retention.

### Bài B — Confirm ACK nhưng Inventory không thấy event

Producer ghi:

```text
eventId=evt-202
attemptId=pub-202-a1
exchange=orders.events.x
routingKey=orders.created.v2
confirm=ACK
returned=true
```

Broker có direct exchange và binding key `orders.created.v1`. Hãy viết:

1. Kết luận nào đã có bằng chứng?
2. Lệnh chỉ đọc nào dùng để kiểm tra exchange/binding trong đúng vhost?
3. Vì sao ACK không phủ định returned outcome?
4. Phương án fix an toàn và cách replay events bị ảnh hưởng.
5. Làm thế nào để nhận biết lỗi này trong metrics mà không gắn `eventId` thành Prometheus label?

### Bài C — Queue trống nhưng DB rollback

Một consumer Java dùng `basicConsume(queue, true, ...)`. Broker có `ready=0`/`unacked=0`, app log `consume.received`, ngay sau đó `SQLTimeoutException` và không có DB commit.

Hãy mô tả:

- ACK mode thực sự là gì và tại sao broker không chờ handler.
- Vì sao queue snapshot trông giống luồng healthy.
- Nguồn nào có thể dùng để replay event đã không còn trong queue.
- Nếu đổi sang Spring `AcknowledgeMode.AUTO` nhưng method catch rồi nuốt exception, nguy cơ còn không?

### Bài D — Đồng hồ lệch 45 giây

Broker log một delivery lúc `10:00:00Z`, consumer VM ghi `10:00:44Z` nhưng NTP metrics báo lệch đồng hồ khoảng 45 giây. Một kỹ sư kết luận “RabbitMQ queue delay 44 giây”.

Hãy giải thích vì sao kết luận đó không hợp lệ, những ID nào dùng join, cách đo latency với monotonic time trong cùng process và cách quan sát end-to-end freshness khi có clock skew.

### Bài E — P99 tốt nhưng producer đang treo

Metrics sau failover:

```text
Confirm success p99:          25 ms
Successful confirms/s:       giảm 80%
Outstanding confirms:        tăng liên tục
Oldest outstanding age:      25 s
Unknown/timeout outcomes:    tăng
```

Tại sao một histogram chỉ ghi **confirmed ACKs** có thể hiển thị p99 tốt? Bạn sẽ bổ sung metrics/logs nào và điều kiện STOP nào nếu event freshness là SLA 10 giây?

### Bài F — Fanout và phép trừ sai

Một `fanout exchange` nhận 1.000 logical events, mỗi event tới ba queues. Queue A có một lần redelivery cho 100 events. Kỹ sư thấy tổng deliveries trên ba queues lớn hơn 3.000 rồi ghi nhận “RabbitMQ tự nhân bản sai”.

Hãy tính số copies và số deliveries dự kiến trong ví dụ, sau đó giải thích tại sao phải dùng `eventId` và queue-specific facts khi điều tra duplicates.

**Gợi ý:** có `3.000` queue copies; nếu 100 events ở queue A redeliver thêm một lần, số deliveries được quan sát có thể khoảng `3.100` khi mọi copies đều được giao, trước các khác biệt khác.

### Bài G — Dựng incident timeline

Từ ba hệ thống:

- Outbox `evt-303`: status `PENDING`.
- Publisher logs: `attempt a1` rồi `UNKNOWN`, `attempt a2` rồi `ACK_NO_RETURN`.
- Consumer logs: hai `consume.received` cùng event ID, một lần `redelivered=true`.
- DB ledger: một row `processed_event(inventory,evt-303)`.
- Broker: reconnect/connection closures tăng trong cùng cửa sổ.

Viết bảng timeline có timestamp (giả định UTC), phân biệt quan sát và suy luận. Root cause có thể là failover sau publish/ACK, nhưng cần bằng chứng gì để xác nhận? Vì sao business side effect có thể đúng **một lần** dù RabbitMQ giao message nhiều lần?

### Bài H — Tạo runbook 15 phút đầu

Nhóm nhận cảnh báo `inventory backlog > 100.000`, `consumer committed/s` giảm, `DLQ` bắt đầu tăng. Trong 15 phút đầu:

1. Ai cần tham gia: RabbitMQ SRE, producer owner hay consumer/DB owner?
2. Những snapshots, log IDs, PromQL và queue/policy facts nào cần lấy **trước** khi thay đổi?
3. Hai giả thuyết độc lập nào bạn cần kiểm chứng?
4. Điều kiện nào buộc tạm giảm ingest hoặc dừng rollout application?
5. Sau mitigation cần đối soát dữ liệu và business SLIs nào để đóng incident?

### 22.1. Câu hỏi tự kiểm tra

1. Metrics của RabbitMQ và `business.transaction.committed` logs khác nhau về mặt chứng cứ thế nào?
2. Vì sao không có log chưa đủ chứng minh event không xảy ra?
3. `messages_ready` và `messages_unacknowledged` là gauge hay counter?
4. Khi nào dùng `rate`, `increase` trong PromQL; vì sao không dùng `increase` cho queue depth gauge?
5. Vì sao số deliveries có thể lớn hơn publishes trong một fanout workload?
6. Publisher confirm ACK xác nhận điều gì và không xác nhận điều gì?
7. Vì sao phải xử lý `basic.return` cùng confirm ACK khi dùng mandatory?
8. Phân biệt `eventId`, `attemptId`, `correlationId`, `traceId` và `deliveryTag`.
9. Vì sao một logical event retry phải giữ event ID nhưng có attempt IDs khác?
10. Khi publisher connection đóng trước confirm, outcome chắc chắn là failed hay unknown?
11. Vì sao success p99 có thể tốt khi outstanding confirms age tăng?
12. Queue ready=0 và unacked cao gợi ý điều gì về prefetch/consumer?
13. Queue ready tăng nhưng consumers=0 nên kiểm tra thành phần nào đầu tiên?
14. DB transaction duration tăng cùng queue backlog có đủ để kết luận DB là root cause không? Cần thêm gì?
15. Vì sao Spring `AcknowledgeMode.AUTO` không đồng nghĩa Java Client `autoAck=true`?
16. Handler nuốt DB exception sẽ tác động thế nào tới container ACK?
17. Consumer ACK frame có publisher-confirm-style ACK hồi đáp không?
18. Vì sao DB commit trước ACK vẫn có thể dẫn tới redelivery?
19. Quorum queue có đủ nodes running ở cluster nhưng thiếu majority ở queue cụ thể được không?
20. Nếu exporter per-queue metrics bị tắt, dashboard no data phải được đọc thế nào?
21. Tại sao không đưa `eventId` vào Prometheus labels?
22. Nếu application clock lệch broker 30 giây, có thể tính cross-host latency bằng trừ timestamps không?
23. Trong incident TTL, những policy/headers/DLQ facts nào có giá trị nhất?
24. Vì sao không nên dùng Management “Get messages” để chỉ đọc payload production?
25. Một outbox row `PUBLISHED` có chứng minh consumer commit không?
26. Khi các spans bị trace sampling bỏ qua, nên tra nguồn dữ liệu nào?
27. Một alert `messages_ready=0` có thể vừa là healthy flow vừa là mất business effect như thế nào?
28. Trong một change cùng lúc đổi binding và ACK mode, nên lập giả thuyết và test thế nào để xác định root cause?
29. Khi nào mitigation cần backpressure thay vì thêm consumer concurrency?
30. Những bằng chứng nào mới cho phép đóng incident ở tầng nghiệp vụ?

## 23. Tài liệu tham khảo và phạm vi phiên bản

Các khái niệm metrics, queue type, policies và thư viện khách có thể thay đổi theo RabbitMQ, Spring AMQP và Micrometer versions. Khi triển khai thật, đối chiếu tài liệu của **đúng phiên bản đang chạy**:

- RabbitMQ **Monitoring**: https://www.rabbitmq.com/docs/monitoring
- RabbitMQ **Prometheus and Grafana**: https://www.rabbitmq.com/docs/prometheus
- RabbitMQ **Management Plugin / HTTP API**: https://www.rabbitmq.com/docs/management
- RabbitMQ **Consumer Acknowledgements and Publisher Confirms**: https://www.rabbitmq.com/docs/confirms
- RabbitMQ **Publishers, Routing and Mandatory**: https://www.rabbitmq.com/docs/publishers
- RabbitMQ **Time-to-Live and Expiration**: https://www.rabbitmq.com/docs/ttl
- RabbitMQ **Dead Letter Exchanges**: https://www.rabbitmq.com/docs/dlx
- RabbitMQ **Quorum Queues**: https://www.rabbitmq.com/docs/quorum-queues
- Spring AMQP **Reference Documentation**: https://docs.spring.io/spring-amqp/reference/
- Micrometer **Concepts / Reference**: https://docs.micrometer.io/micrometer/reference/
- Prometheus **Querying Basics / Functions**: https://prometheus.io/docs/prometheus/latest/querying/

Các URLs là tài liệu để **kiểm tra và áp dụng đúng version**; mọi metric names/label examples, SLO thresholds và code lab trong bài phải được đối chiếu với exporter/framework thực tế. Không copy lệnh điều hành hoặc policy change vào production khi chưa có approval.

**Tiêu chí hoàn thành:** người học xây được timeline có `eventId`/`attemptId` liên kết outbox, publisher confirms/returns, RabbitMQ exchange/queue metrics, consumer logs và DB commits; đọc đúng gauge/counter/rate/histogram và no data; phân biệt queue ready/unacked, producer success với consumer processing, TTL/DLX với ACK sớm, resource alarms với DB bottleneck, quorum availability với TCP liveness; có PromQL/log/SQL evidence để **đặt và bác bỏ giả thuyết**; triển khai instrumentation Java/Spring AMQP với labels hữu hạn và idempotency; và chỉ kết luận sự cố đã khắc phục khi **business state, publisher outcomes, queue availability và freshness SLO đều được đối soát**. Không có một đồ thị hoặc dòng log riêng lẻ nào thay thế được chứng cứ xuyên suốt luồng message.
