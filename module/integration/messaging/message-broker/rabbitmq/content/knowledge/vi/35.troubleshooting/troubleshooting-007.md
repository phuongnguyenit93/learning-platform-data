# Unacknowledged tăng cao do tác vụ treo hoặc xác nhận sai

> **Chương:** Chẩn đoán sự cố  
> **Phạm vi:** RabbitMQ AMQP 0-9-1; Java Client và Spring AMQP/Spring Boot; classic queue và quorum queue; consumer acknowledgement, prefetch, retry/DLQ, giám sát và runbook sự cố. Các con số bên dưới chỉ là **giả định minh họa**, không phải cấu hình hoặc SLO mặc định của mọi hệ thống.  
> **Nguyên tắc an toàn:** Ưu tiên quan sát **read-only**. Các thao tác đóng connection, dừng consumer, thay đổi policy, đổi ACK mode hoặc xóa message chỉ được thực hiện trên môi trường lab hay theo quy trình change/incident đã phê duyệt.

## 1. Tình huống: Ready thấp mà hệ thống vẫn xử lý chậm

Một dịch vụ `orders-worker` dùng RabbitMQ để nhận `orders.created`. Có 10 consumer đang đăng ký trên queue `orders.work`, mỗi consumer `prefetch = 100`. Dashboard cho thấy:

| Chỉ số ở queue `orders.work` | Lúc bình thường | Khi sự cố |
| --- | ---: | ---: |
| `messages_ready` | 20–100 | 0–30 |
| `messages_unacknowledged` | 30–80 | ~1.000 |
| `consumers` | 10 | 10 |
| Consumer ACK/s | 600 | 5 |
| Publisher publish/s | 600 | 300 |
| Business completed/s | 600 | 5 |
| Consumer processing p99 | 150 ms | > 30 s |
| Redelivery/s | 0–2 | Tăng vọt sau reconnect |

Nhóm vận hành thấy `Ready≈0` nên nghĩ queue đã hết backlog. Một developer lại đề xuất tăng `prefetch` từ 100 lên 1.000 để consumer nhận nhiều message hơn. Trên thực tế, **1.000 message đã được broker giao nhưng chưa ACK**. Nếu worker đang kẹt database, việc tăng prefetch có thể chỉ đẩy thêm message vào vùng in-flight, khiến bộ nhớ ứng dụng tăng và việc redelivery sau lỗi tốn kém hơn.

**Câu hỏi đúng:** Ai đang giữ các delivery đó, bao lâu rồi, tại sao chưa ACK, và việc giải phóng chúng có an toàn đối với nghiệp vụ không?

Mục tiêu bài học:

1. Phân biệt `Ready`, `Unacknowledged` và tổng `messages`.
2. Truy vết queue → consumer → channel → connection → Pod/JVM → DB/API.
3. Phân biệt tác vụ thực sự **treo** với xử lý hợp lệ nhưng chậm, ACK bị quên, ACK sai channel, hoặc batch ACK có chủ đích.
4. Hiểu `prefetch`, `basicAck`/`basicNack`/`basicReject`, `multiple` và delivery tags.
5. Đọc lỗi `PRECONDITION_FAILED - unknown delivery tag`, consumer acknowledgement timeout và lỗi reconnect theo đúng **RabbitMQ version/queue type**.
6. Chẩn đoán Spring AMQP `AUTO`, `MANUAL`, `NONE` và listeners trả `CompletableFuture`.
7. Viết runbook khắc phục **không xóa nhầm dữ liệu**, có idempotency và DLQ/retry phù hợp.
8. Tạo dashboard, cảnh báo, bài thực hành tái lập và điều kiện kết thúc incident.

## 2. Delivery đi qua những trạng thái nào?

Khi AMQP consumer đăng ký với **manual acknowledgements**, RabbitMQ theo dõi delivery chưa được xác nhận. Một message có thể chuyển trạng thái như sau:

```mermaid
flowchart TD
    P["Publisher"] --> X{{"Exchange: routing"}}
    X --> R[("Queue: Ready")]
    R -->|"basic.deliver (manual ack)"| U["Delivered: Unacknowledged"]
    U -->|"basic.ack hợp lệ"| A["ACKed: broker loại delivery"]
    U -->|"basic.nack/reject requeue=true"| R
    U -->|"channel/connection đóng"| R
    U -->|"dead-letter eligible + requeue=false"| DLX{{"Dead-letter exchange"}}
    DLX --> DLQ[("Dead-letter queue")]
    U -. "xử lý mãi không trả về" .-> U
```

**Ba số đếm chính:**

| RabbitMQ metric | Ý nghĩa chính xác | Không có nghĩa là |
| --- | --- | --- |
| `messages_ready` | Message đang sẵn sàng được giao cho consumer | Tổng mọi message chưa hoàn tất |
| `messages_unacknowledged` | Delivery đã giao với manual ACK nhưng broker **chưa ghi nhận ACK/NACK/reject hoàn tất** | Message chắc chắn đang chạy CPU hay đang ở database |
| `messages` | Tổng `Ready + Unacknowledged` theo queue | Số business events duy nhất hoặc số success |
| `consumers` | Số consumer subscriptions được broker đăng ký | Số worker đang xử lý hiệu quả |
| `message_stats.ack` | Tổng lượt ACK đã ghi nhận trong cửa sổ/counter | Database transaction chắc chắn đã commit |
| `message_stats.redeliver` | Lượt giao lại | Một event nghiệp vụ đã bị xử lý hai lần |
| `consumer capacity` | Tỷ lệ thời gian queue có khả năng giao thêm ngay cho consumer | Hiệu suất ứng dụng/DB, hay số % CPU |

**Hai chế độ AMQP khác nhau:**

- **Manual acknowledgement:** `basic.consume(autoAck=false)`. RabbitMQ theo dõi delivery tới khi có `basicAck` hoặc negative outcome tương ứng. `Unacked` có ý nghĩa.
- **Automatic acknowledgement / no-ack:** `basic.consume(autoAck=true)`. Broker coi message đã được xử lý ngay khi gửi ra socket; những delivery này **không được giữ ở Unacked**. Đó **không phải** phương pháp chữa backlog an toàn khi cần bảo toàn event.

Đối với `basic.get` cũng có tham số `autoAck`. Không đồng nhất AMQP `autoAck=true` với **Spring `acknowledge-mode=AUTO`**; Spring AUTO vẫn sử dụng acknowledgement giao thức do container gửi sau khi listener xử lý thành công.

### 2.1. Phân biệt backlog và in-flight

```text
Queue orders.work:
  Ready                 = 20
  Unacknowledged        = 1.000
  Total messages        = 1.020

Nếu chỉ hiển thị Ready=20, dashboard bỏ qua 1.000 message
đã tới consumer nhưng chưa được broker xác nhận.
```

Một message đã được consumer nhận **không biến mất khỏi tổng queue depth** cho tới khi ACK hoặc có kết quả xử lý tương ứng. Việc consumer giữ delivery quá lâu có thể kéo dài lưu trữ và ảnh hưởng hoạt động của quorum queue.

### 2.2. Vì sao `Unacked` có thể đứng yên khi `Ready` vẫn tăng?

Nếu consumer đạt giới hạn prefetch, broker ngừng đẩy thêm delivery vào consumer đó cho tới khi ACK giải phóng credit. Producer tiếp tục publish thì `Ready` tích tụ. Khi đó có thể thấy **Ready tăng và Unacked bằng mức trần**. Đó thường là tín hiệu consumer/back-end chậm, nhưng cũng có thể do ACK bị quên, chờ batch timeout hoặc channel hỏng.

## 3. Bản đồ nguyên nhân: nhận message rồi không ACK

Các nguyên nhân thường gặp cần tách theo tầng:

| Lớp | Root cause khả dĩ | Dấu hiệu phân biệt |
| --- | --- | --- |
| Business logic | Vòng lặp vô hạn, deadlock, chờ lock | Thread dump có thread RUNNABLE lâu hoặc BLOCKED; không có DB commit |
| Database | Query treo, pool hết connection, transaction giữ lock lâu | Hikari pending cao, JDBC slow query, DB lock wait |
| External service | HTTP/gRPC không timeout, retries đồng bộ quá dài | Thread WAITING/socket read, outbound p99 cao |
| Spring Listener | `AUTO` chỉ ACK khi method trả về; method không bao giờ trả | Invocation timer kéo dài, listener thread bận |
| Spring `MANUAL` | Quên `basicAck`/`basicNack` trong một nhánh xử lý | Business thành công nhưng ACK/s gần 0 |
| Java client | `basicConsume(autoAck=false)` nhưng callback không ACK | Unacked tăng tới prefetch |
| Async processing | Trả Future/Mono không bao giờ complete; giữ delivery | In-flight app cao, timeout không cài |
| Sai delivery tag/channel | ACK tag của channel cũ, double ACK, sai `multiple` | Channel đóng do `PRECONDITION_FAILED`, redeliver tăng |
| Batching ACK | `batchSize/messagesPerAck` lớn; đang chờ batch/timeout | Unacked lên theo nhịp rồi giảm theo đợt |
| Prefetch | Nhiều consumer × prefetch quá lớn | Unacked gần trần nhưng không chứng minh CPU bận |
| Client recovery | Connection bị ngắt hoặc heartbeat/consumer cancellation | Reconnect logs, new consumers, redeliver tăng |
| Retry | Poison message bị requeue lặp | Delivery/redelivery nhiều, business success thấp |
| Queue type/version | Ack timeout hoặc delivery limit theo quorum queue | Log timeout, version/queue type và policy |
| Monitoring | Đang cộng nhầm nhiều queues/nodes; counter với gauge khác scope | Không khớp CLI và ứng dụng |

**Không phán đoán từ một chỉ số.** Ví dụ `Unacked≈prefetch×consumers` có thể nghĩa consumer đang xử lý chậm hợp lệ, nhưng cũng có thể là 10 threads bị block hoặc toàn bộ code manual ACK bị lỗi. Cần nhìn **thời gian xử lý và ACK rate**, không chỉ số lượng.

## 4. Triage trong 5–10 phút đầu: xác định độ nghiêm trọng và khoanh phạm vi

Một cách tiếp cận “ít gây hại trước”:

1. Xác định **cluster, node, vhost, queue name, queue type, owner**. Đừng nhầm hai queue cùng tên ở hai vhost.
2. Ghi biểu đồ `Ready`, `Unacked`, publish/s, deliver/s, ACK/s, redeliver/s trong **cùng khoảng thời gian**.
3. Xem `consumer_count`, `prefetch`, `channel`, `connection` và client IP/hostname của những delivery chưa ACK.
4. Kiểm tra business completed/s, processing p95/p99, app errors, retries, DB pool wait, JVM threads, GC.
5. Kiểm tra RabbitMQ logs cho timeout, channel exception, connection shutdown hoặc resource alarms.
6. Kiểm tra số lượng event có giá trị cao (payments/orders), retry/DLQ và idempotency trước bất kỳ thao tác ngắt consumer nào.
7. Nếu dữ liệu quan trọng bị chậm, kích hoạt incident owner và điều kiện **giảm intake/backpressure** thay vì xóa queue để làm dashboard đẹp.
8. Chỉ khi xác định root cause mới quyết định tăng capacity, sửa code, drain consumer hoặc thay đổi timeout.

### 4.1. Chụp snapshot read-only

```bash
# THAY vhost, node và queue bằng thông số LAB / được cấp phép.
rabbitmqctl -n rabbit@rmq-a cluster_status

rabbitmqctl -n rabbit@rmq-a list_queues -p orders \
  name type messages messages_ready messages_unacknowledged consumers

rabbitmqctl -n rabbit@rmq-a list_channels \
  name user vhost connection consumer_count \
  messages_unacknowledged prefetch_count

rabbitmqctl -n rabbit@rmq-a list_connections \
  name user vhost state peer_host peer_port channels

rabbitmqctl -n rabbit@rmq-a list_consumers -p orders
```

CLI `list_channels`, `list_connections` và `list_consumers` phải chạy trên các RabbitMQ nodes nơi client connection thực sự kết thúc; có thể cần kiểm tra **từng node**, không chỉ queue leader. Nếu có nhiều consumers/channels, lọc danh sách theo vhost, queue, user và peer host; không tự tiết lộ connection addresses hoặc usernames ra dashboard công khai.

**Đọc mã lỗi/exit code:** Một lệnh thất bại vì thiếu quyền CLI hoặc node offline không chứng minh queue không còn unacked; kiểm tra target node và môi trường truy cập trước khi kết luận.

### 4.2. Ưu tiên phân loại thay vì đổi cấu hình ngay

```mermaid
flowchart TD
    A["Unacked tăng cao"] --> B{"Consumer ACK/s có tăng?"}
    B -->|"Không hoặc rất thấp"| C["Tìm channel/consumer giữ delivery"]
    B -->|"Có nhưng chậm"| D["Đo processing, backlog, prefetch/batch ACK"]
    C --> E{"App thread/DB/API đang treo?"}
    E -->|"Có"| F["Xử lý dependency, timeout, thread/DB capacity"]
    E -->|"Không"| G{"MANUAL ACK bị quên hoặc sai channel/tag?"}
    G -->|"Có"| H["Sửa ACK path, xem channel exceptions"]
    G -->|"Không"| I["Kiểm tra async future, batching, reconnect, timeout"]
    D --> J["So SLO với throughput, ACK latency, disk"]
    F --> K["Khắc phục có kiểm soát + verify idempotency"]
    H --> K
    I --> K
    J --> K
```

**Nguyên tắc:** Không “chữa” `Unacked` bằng `autoAck=true`, `purge_queue` hoặc kill tất cả Pods ngay lúc chưa rõ các transactions đang chạy.

## 5. Theo dấu từ queue → channel → consumer → ứng dụng

RabbitMQ Management UI thường cho thấy `messages_unacknowledged` ở queue, trong khi `rabbitmqctl list_channels` cho thấy delivery đang được giữ trên **channel** nào. Đây là điểm nối quan trọng giữa broker và JVM.

### 5.1. Ví dụ số liệu giả định

```text
Queue                  Ready  Unacked  Consumers
orders.work               40      600          6

Channel                 User      Unacked  Prefetch
amqp-conn-A:1          orders       100       100
amqp-conn-B:1          orders       100       100
amqp-conn-C:1          orders       100       100
amqp-conn-D:1          orders       100       100
amqp-conn-E:1          orders       100       100
amqp-conn-F:1          orders       100       100
```

Nếu các consumers đều giữ tới prefetch 100 và ACK/s gần 0, **đầu tiên điều tra consumer**. Tuy nhiên, `prefetch_count` ở channel là thông tin QoS báo cáo theo scope và version; nếu có **nhiều consumers trên một channel** hoặc RabbitMQ áp prefetch mỗi consumer thì phép nhân channel count × prefetch **không phải công thức tuyệt đối**.

### 5.2. Một chuỗi xác định ownership khả dụng

1. Queue `orders.work` được consume bởi connection user nào?
2. Channel nào giữ phần lớn `messages_unacknowledged`?
3. Connection đó kết thúc trên RabbitMQ node nào, `peer_host` nào?
4. Ở Kubernetes, Pod hoặc VM nào có IP/hostname tương ứng?
5. Listener container/consumer tag nào đang gắn với channel đó?
6. Thread xử lý message đang làm gì: đang chạy CPU, chờ DB lock, socket timeout, hay không gửi ACK?
7. Business event IDs nào đã commit DB nhưng vẫn chưa ACK?
8. Có retry/redelivery loop hoặc channel exception khiến broker giao lại không?

Trong môi trường Kubernetes NAT/Service mesh, `peer_host` có thể là proxy hoặc node IP chứ không phải Pod trực tiếp. Cần đối chiếu connection name, app logs, tracing, IP mapping và service mesh telemetry; không dựa duy nhất vào IP để kết luận owner.

### 5.3. Thêm dấu nhận diện ứng dụng mà không làm tăng cardinality

Với Java Client hoặc Spring AMQP, nên đặt **connection name** có nghĩa như `orders-worker-prod-a-1` (không chứa password/token) và log các thuộc tính ổn định: service, instance, queue, consumer tag, channel number, event ID. Đối chiếu app trace theo `eventId`, nhưng **không dùng eventId làm Prometheus metric label** vì cardinality vô hạn.

RabbitMQ Management UI có thể hiển thị connection client-provided name để tìm consumer nhanh. Tránh logging payload khách hàng, private headers, auth tokens hoặc key material.

## 6. Đo bằng Prometheus đúng counter và gauge

RabbitMQ Prometheus Plugin hỗ trợ endpoint tổng hợp `/metrics` và `/metrics/detailed` cho metric theo queue. Khi có nhiều queue, chỉ chọn metric families cần thiết để tránh làm monitoring quá tải.

Ví dụ endpoint riêng trong môi trường lab:

```bash
# Nên để Prometheus endpoint trong mạng riêng, không public port 15692.
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics&vhost=orders&queue=^orders\\."
```

Đầu vào `queue` là regex; escape/URL-encode theo shell và URI thực. `/metrics/detailed` chỉ xuất các families được yêu cầu. Xác minh tên metric có thật trên phiên bản RabbitMQ/Prometheus plugin đang chạy.

| Metric detailed | Loại | Cách hiểu |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Gauge | Ready của queue |
| `rabbitmq_detailed_queue_messages_unacked` | Gauge | Delivery đang chờ ACK |
| `rabbitmq_detailed_queue_messages` | Gauge | Ready + Unacked |
| `rabbitmq_detailed_queue_messages_acked_total` | Counter | Broker đã ghi nhận consumer ACK |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Lượt giao lại |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Counter | Lượt deliver cần ACK |
| `rabbitmq_detailed_queue_messages_delivered_total` | Counter | Lượt deliver ở no-ack mode |
| `rabbitmq_detailed_queue_consumers` | Gauge | Consumer registrations (tên có thể phụ thuộc family/plugin) |

**Lưu ý:** Một số tên metric của consumer count phụ thuộc family `queue_consumer_count`; hãy kiểm tra series thực khi đưa vào dashboard, không đoán names/labels rồi coi “không có metric” là “không có consumer”.

### 6.1. Các PromQL nên đặt cạnh nhau

**Unacked theo queue:**

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_unacked
)
```

**Ready theo queue:**

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

**ACK/s:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

**Redeliveries/s:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

**Delivery/s cần ACK:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_delivered_ack_total[5m])
)
```

**Tỷ lệ Redelivery/ACK** chỉ mang ý nghĩa điều tra tương đối, **không** phải xác suất duplicate business:

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
/
clamp_min(
  sum by (vhost, queue) (
    rate(rabbitmq_detailed_queue_messages_acked_total[5m])
  ),
  0.001
)
```

**Không dùng `rate(messages_unacked[5m])` để báo “ACK/s”.** `Unacked` là gauge, mức thay đổi chịu cả deliver và ACK; consumer ACK phải lấy từ counter riêng. Ngoài ra, nếu metrics queue được xuất từ nhiều nodes, xác minh series node-local/cluster-wide để tránh **sum đúp**. Nên scrape một scope thống nhất và so với `rabbitmqctl list_queues`.

### 6.2. Định nghĩa cảnh báo dựa trên diễn biến, không chỉ số tuyệt đối

Ví dụ **SLO giả định**, không phải mặc định của RabbitMQ:

- `Unacked > 500` trong 5 phút **và** ACK/s thấp hơn 20% so với baseline.
- `Unacked` gần trần được suy từ prefetch × số consumers **và** processing p99 vượt 30 giây.
- `Ready` tiếp tục tăng, consumer capacity thấp, end-to-end p99 vượt 5 giây.
- Redelivery/s tăng cùng channel exceptions hoặc acknowledgement timeout.
- Outbox pending/consumer business success lệch khỏi số publish và ACK đã xác nhận.

**Đừng alert chỉ theo `Unacked > 0`**: manual ACK giữ delivery trong lúc xử lý là bình thường. Một hệ thống có 100 workers đang xử lý trong 200 ms sẽ có Unacked dương ngay khi khỏe.

## 7. Prefetch: trần in-flight, không phải số worker xử lý đồng thời

AMQP `basic.qos(prefetchCount)` kiểm soát số delivery chưa ACK mà broker có thể giao cho consumer/channel theo semantics QoS. RabbitMQ khác AMQP 0-9-1 đặc tả ở chỗ mặc định **áp prefetch cho từng consumer** khi đăng ký; phạm vi có thể khác khi dùng QoS `global`, queue type và library.

### 7.1. Ước tính số in-flight tối đa

Giả sử:

- 8 consumers độc lập đang đăng ký trên queue `orders.work`.
- Mỗi consumer có `prefetch=50`.
- Không có giới hạn global thấp hơn hoặc behavior đặc biệt.

```text
In-flight budget sơ bộ ≈ 8 consumers × 50 = 400 deliveries

Nếu cả 8 consumers đều bị DB treo và không ACK:
  Unacked có thể tăng lên ~400
  Broker không giao thêm cho các consumer đã chạm prefetch
  Những message mới đến có thể tăng Ready.
```

**Không xem 400 là số threads đang chạy**, cũng không bảo đảm là upper bound tuyệt đối trên mọi topology. Một consumer có thể buffer 50 delivery nhưng chỉ xử lý một message tại một thời điểm; có thể có nhiều consumer subscriptions trên channel, batch, hoặc prefetch thay đổi khi delivery đang in-flight.

Với `prefetch=0`, AMQP QoS biểu thị **không giới hạn prefetch** ở tầng channel; điều đó không có nghĩa mọi queue type sẽ cho phép in-flight vô hạn. RabbitMQ quorum queues áp mức trần bảo vệ riêng (trong tài liệu 4.4, tối đa **2.000** đối với consumer prefetch). Không dùng `0` làm mặc định cho message lớn/tác vụ chậm.

### 7.2. Vì sao tăng prefetch thường không chữa consumer bị treo?

| Hiện tượng | Nếu tăng prefetch | Kết quả có thể |
| --- | --- | --- |
| DB query bị deadlock | Broker giao thêm message đến consumer | Tăng Unacked, không tăng business success |
| Consumer CPU đang bão hòa | Thêm buffer in-flight | JVM heap áp lực lớn hơn, GC/p99 có thể tăng |
| Consumer bị giới hạn RTT rất cao và xử lý nhanh | Có thêm delivery chờ sẵn | Throughput có thể tăng |
| Consumer chỉ có một worker thực hiện blocking I/O | Buffer 200 message | Chỉ một message xử lý, số còn lại giữ lâu |
| Event payload 10 MiB, prefetch 500 | Buffer logic rất lớn | Nguy cơ OOM/GC, cần giới hạn bộ nhớ |
| Quorum queue nhiều delivery chưa ACK | Log/retention bị giữ lâu | Tăng disk pressure, giảm khả năng thu hồi |

**Prefetch phù hợp cần đo**, không chọn theo “càng cao càng tốt”. Khi nghi ngờ tasks treo, hãy đo DB/API timeout, xử lý/ACK rate và thread states trước.

### 7.3. Dùng Little's Law một cách đúng đắn

Tại trạng thái ổn định và cùng phạm vi đo:

\[
L = \lambda W
\]

Trong đó `L` là số delivery trung bình đang trong hệ thống theo ranh giới đã chọn, `λ` là throughput trung bình và `W` là thời gian trung bình từ lúc vào tới lúc rời ranh giới đó.

Ví dụ consumer hoàn thành **100 delivery/s** và thời gian từ nhận đến ACK trung bình **0,2 giây** thì trung bình có khoảng `20` delivery in-flight. Đây không phải lời khuyên chọn `prefetch=20` ngay: độ biến thiên, burst, số consumer và network RTT vẫn phải được đo.

**Không nhân p99 với peak publish rate rồi gọi đó là Little's Law.** Tác vụ bị treo làm hệ thống mất trạng thái ổn định; số outstanding có thể tăng liên tục và mô hình trung bình không còn phản ánh chính xác tình huống.

## 8. Tác vụ treo: tách thread, DB pool, API và deadlock

Một listener với `AUTO` hoặc `MANUAL` không ACK khi tác vụ nghiệp vụ chưa hoàn tất. Vấn đề có thể nằm bên ngoài RabbitMQ.

### 8.1. Xem thread dump của JVM bị nghi ngờ

Khi đã xác định service/Pod liên quan, thu bằng công cụ quan sát được phép:

```bash
# READ ONLY về phía logic RabbitMQ; cần xác minh PID JVM thật.
jcmd <JAVA_PID> Thread.print
jcmd <JAVA_PID> GC.heap_info

# Trong Kubernetes, lấy tên Pod thực, đọc logs và resource usage.
kubectl -n orders get pods -o wide
kubectl -n orders logs orders-worker-example --tail=200
kubectl -n orders top pods
```

`<JAVA_PID>` chỉ là placeholder, phải thay PID thật. `jcmd` có thể gây tạm dừng/overhead, nhất là trong JVM lớn; sử dụng theo chính sách SRE. Trong Kubernetes, container base image có thể không có JDK tools; lấy thread dump qua JFR/diagnostic endpoint đã cấp quyền, tránh cài tool vào production container trong lúc sự cố.

Đọc các trạng thái:

| Java thread state | Phân tích |
| --- | --- |
| `RUNNABLE` lâu trong cùng method | Có thể busy loop hoặc CPU-bound; cần CPU profile, không suy từ state đơn lẻ |
| `BLOCKED` | Đang chờ monitor lock; điều tra lock owner và contention |
| `WAITING` / `TIMED_WAITING` | Có thể chờ pool, future, sleep, socket, lock; phải xem stack |
| HTTP client `read` với timeout dài | Downstream API/network; thiếu timeout/circuit breaker |
| JDBC pool `getConnection` chờ | DB pool exhausted hoặc leak |
| Lock wait trong DB | Transaction dài hoặc deadlock database |
| Thread bình thường nhưng ACK thấp | Có thể do code manual ACK quên gửi, batch ACK hoặc channel lỗi |

**Một thread WAITING không chứng minh “deadlock”.** Nhiều listener threads rảnh là bình thường. Cần đối chiếu active task IDs, thời gian chờ, DB lock graph, CPU và throughput thực tế.

### 8.2. DB connection pool là nút thắt phổ biến

Giả sử 20 listener threads cùng xử lý nhưng Hikari pool chỉ có 5 connections; các transaction giữ connection 10 giây:

```text
Service capacity lý thuyết tối đa của DB pool ≈
  5 connections / 10 seconds = 0,5 transaction/s

Nếu producer gửi 30 event/s:
  RabbitMQ delivery bắt đầu bão hòa prefetch
  Unacked tăng và Ready có thể tăng tiếp.
```

Đây chỉ là ví dụ mô hình. Transaction thực tế có thể tiêu tốn lock, CPU và network khác nhau. Việc tăng concurrency lên 100 có thể làm **pool wait p99 tệ hơn**. Cần đo `hikaricp_connections_active`, `pending`, query time và database locks trên nguồn metrics thật của ứng dụng.

### 8.3. HTTP client thiếu timeout kéo theo Unacked lâu

```java
// Ví dụ nguyên tắc với Java HttpClient: phải có timeout hữu hạn.
java.net.http.HttpClient http =
    java.net.http.HttpClient.newBuilder()
        .connectTimeout(java.time.Duration.ofSeconds(3))
        .build();

java.net.http.HttpRequest req =
    java.net.http.HttpRequest.newBuilder()
        .uri(java.net.URI.create("https://example.internal/orders"))
        .timeout(java.time.Duration.ofSeconds(8))
        .GET()
        .build();
```

Code chỉ minh họa connect timeout và per-request timeout. Cần thêm bounded retry/backoff, circuit breaker, idempotency keys, response handling và timeout budgets theo SLO. Nếu API chậm 20 phút, RabbitMQ không “sửa” được I/O bị kẹt; ứng dụng phải quản lý thời gian sống của task.

### 8.4. Phân biệt xử lý hợp lệ lâu với “treo”

Một job tạo báo cáo 40 phút có thể là **đang hoạt động đúng thiết kế**, nhưng vẫn không phù hợp nếu broker đang áp acknowledgement timeout 30 phút hoặc cần xử lý hàng nghìn job song song.

Thay vì tăng vô hạn consumer timeout, cân nhắc chia job thành bước ngắn, lưu progress/checkpoint trong DB và ACK khi work được durable handoff sang hệ thống phù hợp. Nếu cần ACK sau hoàn thành thật, phải định nghĩa timeout/prefetch phù hợp với tail latency đã đo.

## 9. Sai ACK: quên ACK, ACK trùng, sai channel và dùng `multiple`

ACK protocol có quy tắc nghiêm ngặt. Một lỗi nhỏ trong code có thể làm Unacked đứng yên hoặc làm channel liên tục đóng/mở.

### 9.1. Delivery tag thuộc **channel**, không thuộc queue hay connection

```text
Channel #1:
  basic.deliver(deliveryTag=42) -> orders.work
  basicAck(42, false)           -> hợp lệ trên Channel #1

Channel #2:
  basicAck(42, false)           -> KHÔNG hợp lệ cho delivery của Channel #1

Sau reconnect:
  New Channel #3, deliveryTag=1...
  Không được ACK tag=42 cũ từ Channel #1.
```

RabbitMQ cấp delivery tags tăng dần theo từng channel. Nếu ACK tag không tồn tại/chưa được giao trong channel đó, hoặc ACK **một tag đã được ACK trước đó**, RabbitMQ có thể đóng channel với:

```text
PRECONDITION_FAILED - unknown delivery tag 42
```

Điều này thường dẫn tới toàn bộ **unacked deliveries trên channel bị đóng được requeue** và delivery/redelivery count tăng. Khi nhìn thấy lỗi, điều tra code ACK sai **trước khi tăng prefetch**.

### 9.2. `multiple=true` nguy hiểm khi concurrency không phù hợp

`basicAck(tag, true)` ACK **tất cả outstanding delivery tags ≤ tag** trên **cùng channel**, không chỉ message có tag đó.

```text
Outstanding trên Channel X: 15, 16, 17, 18
basicAck(18, false) -> chỉ ACK 18
basicAck(18, true)  -> ACK toàn bộ 15,16,17,18
```

Nếu delivery 18 hoàn thành **trước** delivery 16 vì xử lý song song, dùng `multiple=true` có thể ACK cả message 16 **trước khi commit DB**, gây mất business effect nếu process crash. Khi các workers sau đó ACK 16, broker lại có thể báo double ACK/unknown delivery tag.

**Quy tắc:** Khi processing được chuyển sang nhiều threads và ACK diễn ra không theo thứ tự, dùng `basicAck(tag, false)` cho từng delivery hoặc một cơ chế serialize/contiguous-commit đã được thiết kế chặt. RabbitMQ Java client cảnh báo `multiple=true` không an toàn khi ACK từ threads khác thread nhận delivery trong mô hình này.

### 9.3. Quên ACK khi có exception/early return

Ví dụ sai:

```java
void handle(Message message, Channel channel) throws Exception {
    long tag = message.getMessageProperties().getDeliveryTag();

    if (isDuplicate(message)) {
        return; // SAI với MANUAL: delivery bị giữ Unacked
    }

    processOrder(message);
    channel.basicAck(tag, false);
}
```

Hai vấn đề:

- Nhánh duplicate `return` không ACK nên Unacked không giảm.
- Nếu `processOrder` ném exception mà không có handler/nack thích hợp, outcome của delivery phụ thuộc listener container và recovery; trong manual ACK, không thể giả định broker tự ACK.

Sửa đúng bằng **một terminal outcome có kiểm soát** cho mỗi message: ACK khi đã hoàn tất/idempotent duplicate đã được nhận diện, hoặc NACK/reject/dead-letter khi đã quyết định xử lý lỗi. Không đặt `basicAck` trong `finally` vì sẽ ACK cả khi business transaction thất bại.

### 9.4. ACK protocol và publisher confirms khác nhau

Cùng tên method `basic.ack`, nhưng:

- **Consumer ACK:** nhận xét delivery **từ broker tới consumer** đã được xử lý theo policy.
- **Publisher confirm ACK:** broker báo publish **từ producer tới broker** đã được xử lý theo queue/durability semantics.

Publisher confirm thành công **không làm giảm `messages_unacknowledged`** của consumer. Nếu người vận hành xem confirm ACK/s rồi cho rằng consumer xử lý xong, đó là sai đơn vị.

## 10. Spring AMQP: `AUTO`, `MANUAL` và `NONE` phải hiểu đúng

Spring AMQP listener container có ba `AcknowledgeMode`:

| Spring mode | Hành vi thực tế | Vấn đề thường gặp |
| --- | --- | --- |
| `AUTO` (thường mặc định) | Container gửi consumer ACK khi listener trả thành công; xử lý lỗi dựa trên error handler/requeue config | Listener **không bao giờ return** nên không ACK |
| `MANUAL` | Ứng dụng tự `basicAck`, `basicNack` hoặc `basicReject` trên channel nhận delivery | Quên ACK, dùng sai channel/tag, timeout |
| `NONE` | Dùng AMQP **auto-ack/no-ack**; broker coi delivery được xử lý ngay khi gửi | Không có Unacked để phát hiện treo, có nguy cơ mất message khi consumer crash |

**Không đổi `AUTO` sang `NONE` để làm Unacked về 0** nếu xử lý đơn hàng/thanh toán cần at-least-once. Đó là thay đổi **bảo đảm dữ liệu**, không phải tối ưu throughput thông thường.

### 10.1. Spring AUTO không “ACK sau một khoảng thời gian”

Với listener đồng bộ, Spring AUTO chỉ ACK khi listener **đã xử lý xong và trả về thành công** (có thể theo batch/transaction semantics của container). Nếu method treo ở JDBC hoặc chờ HTTP không có timeout, nó không trả về, nên broker tiếp tục đếm delivery là Unacked.

Spring `batchSize`, `messagesPerAck` và `ackTimeout` có thể làm ACK gửi theo **lô** trên những container hỗ trợ:

| Thuộc tính | Ý nghĩa cần biết |
| --- | --- |
| `batchSize` (SMLC) | Với AUTO, container có thể ACK sau một nhóm messages, hoặc khi receive timeout; cũng ảnh hưởng transaction |
| `messagesPerAck` (DMLC) | Gộp số delivery giữa những ACK để giảm traffic; có thể giữ Unacked lâu hơn |
| `ackTimeout` (DMLC) | Timeout xấp xỉ khi gộp ACK, phụ thuộc monitor interval, không phải cơ chế cứu business task treo |
| `prefetch` | Giới hạn delivery chưa ACK; Spring có thể **nâng prefetch** để phù hợp `batchSize`/`messagesPerAck` |
| `concurrency`/`max-concurrency` | Số consumer xử lý song song theo container type | 

**SMLC** = `SimpleMessageListenerContainer`, **DMLC** = `DirectMessageListenerContainer`. Không copy mọi setting giữa hai container rồi giả định hành vi giống nhau. `messagesPerAck` **không áp dụng** cho transacted channels theo docs; kiểm tra cấu hình container thực khi chẩn đoán.

### 10.2. Một cấu hình baseline dễ quan sát

```yaml
spring:
  rabbitmq:
    addresses: "rmq-a.internal.example:5671,rmq-b.internal.example:5671"
    virtual-host: orders
    ssl:
      enabled: true
    requested-heartbeat: 30s
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
```

Đây là ví dụ để quan sát **không phải cấu hình tối ưu**. `default-requeue-rejected=false` khi listener exception có thể làm message bị reject **không requeue**; nếu queue **không có DLX**, message có thể bị drop. Chỉ dùng khi đã có retry/DLX/DLQ policy hợp lệ hoặc nghiệp vụ chủ động chấp nhận loại message. Trong production phải cấu hình credentials qua Secret/Vault và TLS certificate verification phù hợp.

### 10.3. Kiểm tra đúng container và bean

Khi listener không ACK:

- Xem `spring.rabbitmq.listener.simple.*` hay `direct.*` đang thực sự được sử dụng.
- Có custom `SimpleRabbitListenerContainerFactory` hoặc `DirectRabbitListenerContainerFactory` override application properties không?
- Có `@RabbitListener(containerFactory = "...")` dùng một factory khác?
- Có code tự gọi channel basicAck trong `AUTO` (dễ double ACK) không?
- Có cấu hình transaction/channelTransacted/batch khiến ACK chậm hơn mong đợi?
- Có listener thực thi Future/Mono không bao giờ complete?
- Có exception swallowed, hoặc method catch lỗi rồi return khiến AUTO ACK message lỗi?

Một thay đổi YAML không chắc đã tác động listener đang chạy nếu custom factory bean đã override, hoặc configuration đã thay nhưng Pod chưa restart. Đối chiếu **effective runtime config** qua logs/container introspection được phép.

## 11. Spring AUTO: xử lý nghiệp vụ rồi ACK, không ACK sớm

Đối với nhiều ứng dụng, `AUTO` đơn giản và an toàn hơn MANUAL nếu listener xử lý đồng bộ, có transaction rõ ràng.

### 11.1. Mẫu listener đồng bộ, có đo thời gian

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderAutoAckListener {
    private final OrderService service;
    private final MeterRegistry registry;

    public OrderAutoAckListener(OrderService service, MeterRegistry registry) {
        this.service = service;
        this.registry = registry;
    }

    @RabbitListener(queues = "orders.work")
    public void onOrder(String eventPayload) {
        Timer.Sample sample = Timer.start(registry);
        try {
            // Transaction/idempotency do service tự đảm bảo.
            service.processAndCommitIdempotently(eventPayload);
            registry.counter("app.orders.consumed",
                    "result", "success").increment();
        } catch (RuntimeException ex) {
            registry.counter("app.orders.consumed",
                    "result", "failure").increment();
            throw ex; // Không nuốt lỗi: container quyết định NACK/reject.
        } finally {
            sample.stop(registry.timer(
                    "app.orders.listener.processing.duration"));
        }
    }
}
```

`OrderService` là service nghiệp vụ **do ứng dụng tự triển khai**. Contract của `processAndCommitIdempotently` phải bảo đảm DB transaction đã **commit** khi trả về. Khi dùng proxy `@Transactional` ở service riêng, commit thường hoàn tất trước khi lời gọi quay về listener; xác minh implementation thực để tránh transaction deferred/async.

Tại cuối listener:

- Nếu service trả thành công và không còn lỗi container, Spring AUTO sẽ ACK theo cơ chế container.
- Nếu service ném exception, container sử dụng error handler/retry/requeue policy. Không mặc định mọi exception đều vào DLQ.
- Nếu service treo vô hạn ở HTTP/DB, listener không trả và `Unacked` vẫn giữ.
- Nếu service catch exception rồi **return thành công giả**, container có thể ACK message dù business thất bại.

### 11.2. Thêm timeout ở dependency chứ không chỉ tăng ACK timeout

Ví dụ quy tắc thiết kế:

```text
Business SLO end-to-end: 10 giây
  DB connection wait budget: 1 giây
  DB query/transaction budget: 3 giây
  HTTP dependency timeout: 2 giây / attempt
  Bounded attempts: tối đa 2 (có backoff)
  Margin cho listener framework, serialization, ACK

Nếu quá ngân sách:
  Phát hiện lỗi/timeout có kiểm soát
  Roll back transaction hoặc lưu state retry
  Negative acknowledgement / DLX theo policy
  Không giữ Unacked vô hạn.
```

Đây là **mẫu phân bổ budget**, không phải tất cả call paths có thể cộng timeout đơn giản; cần tính concurrency, transaction rollback và API quotas. Một HTTP timeout không tự hủy transaction DB đã commit; ranh giới trạng thái nghiệp vụ phải xác định độc lập.

## 12. Spring MANUAL: ACK chính xác **một lần** sau commit

MANUAL thích hợp khi ứng dụng cần quyết định rõ outcome, nhưng dễ sai hơn. Sử dụng đúng `Channel` được Spring truyền vào listener và `deliveryTag` của **delivery hiện tại**.

### 12.1. Cấu hình MANUAL có DLX

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
        concurrency: 4
```

Đây là phần listener config; các yêu cầu TLS/auth/vhost giống mục 10. Khi dùng `basicNack(..., requeue=false)`, queue **phải có DLX/binding được khai báo trước** nếu muốn giữ message lỗi thay vì drop. Với quorum queue, xem thêm delivery limit, at-least-once dead-letter strategy và data safety theo version.

### 12.2. Mẫu listener MANUAL không ACK trong finally

```java
import java.io.IOException;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderManualAckListener {
    private final OrderService service;

    public OrderManualAckListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void onOrder(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            // processAndCommitIdempotently phải commit DB trước khi trả.
            service.processAndCommitIdempotently(message.getBody());
        } catch (RuntimeException businessFailure) {
            // Queue phải cấu hình DLX nếu muốn giữ lại message lỗi.
            // Không requeue tức thì để tránh retry hot loop.
            channel.basicNack(tag, false, false);
            return;
        }

        // Chỉ ACK trên ĐÚNG channel, đúng tag sau business success.
        channel.basicAck(tag, false);
    }
}
```

**Ý nghĩa ba tham số:**

- `basicAck(tag, false)`: ACK **một** delivery tag, không ACK hàng loạt.
- `basicNack(tag, false, false)`: NACK **một** delivery và yêu cầu **không requeue**; RabbitMQ dead-letter nếu cấu hình, nếu không có thể loại message.
- `multiple=false` tránh ACK những deliveries khác đang xử lý.

**Giới hạn ví dụ:** Mọi `RuntimeException` được NACK không requeue; production phải phân loại *transient/permanent*, có retry/backoff/quota, poison handling, idempotency và bảo đảm DLX không bị cấu hình sai. Nếu `basicAck` hoặc `basicNack` ném `IOException` sau khi channel bị mất, **không thể biết chắc ACK/NACK đã tới broker hay chưa**. Để container recovery xử lý, đối soát event IDs và chấp nhận redelivery; không cố ACK lại tag cũ trên channel mới.

### 12.3. Bảng outcome cho từng nhánh

| Nhánh trong listener | Hành động mong muốn | Rủi ro |
| --- | --- | --- |
| Business commit thành công | `basicAck(tag, false)` | Nếu connection mất ngay sau commit, message có thể redeliver |
| Duplicate event đã được inbox xác minh | ACK delivery mới sau khi xác nhận trạng thái | Không `return` mà quên ACK |
| Lỗi schema/permanent | NACK/reject không requeue → DLQ đã cấu hình | Không có DLX sẽ mất message |
| Lỗi DB/API transient | Retry có backoff và giới hạn, hoặc DLX retry topology | Requeue tức thì vô hạn gây hot loop |
| Channel đóng/ACK thất bại | Ghi log correlation, để recovery diễn ra | Không ACK delivery tag cũ trên channel mới |
| Task bị cancel do timeout | Rollback/cleanup, quyết định kết quả theo policy | Không ACK khi side effect chưa được xác minh |
| ACK đã gửi rồi callback khác cũng ACK | Chỉ một owner của ACK lifecycle | Double ACK làm đóng channel |

**Không vừa dùng Spring AUTO vừa tự ACK trong code.** Đổi mode phải đồng bộ factory/annotation và deployment; test channel exception, redelivery và business dedup.

## 13. Consumer acknowledgement timeout: phân biệt RabbitMQ 4.2 và 4.3+

RabbitMQ có `consumer_timeout` để tránh giữ delivery chưa ACK quá lâu. Tuy nhiên, **phạm vi áp dụng và kết quả khi timeout đã thay đổi theo phiên bản**.

### 13.1. Bảng khác biệt bắt buộc biết

| Nhánh phiên bản RabbitMQ | Delivery acknowledgement timeout | Khi quá hạn |
| --- | --- | --- |
| `4.2.x` và nhiều nhánh cũ | Docs mô tả cơ chế enforce đối với consumers/queues, bao gồm classic và quorum theo tính năng phiên bản | Channel AMQP 0-9-1 có thể đóng với `PRECONDITION_FAILED`, unacked requeue |
| **`4.3+` (bao gồm `4.4`)** | **Chỉ hỗ trợ timeout trên quorum queues** | Delivery timeout được trả lại queue; consumer AMQP 0-9-1 bị **cancel nếu client hỗ trợ cancel notification**, nếu không có thể đóng channel với `PRECONDITION_FAILED` |
| AMQP 1.0/MQTT ở `4.3+` | Protocol-specific outcome | AMQP 1.0 `released`, MQTT subscription ended; không áp dụng nguyên mô hình channel AMQP 0-9-1 |

Nguồn: hướng dẫn *RabbitMQ Consumers* theo nhánh phiên bản. **Không áp một cảnh báo “mọi classic queue luôn tự hủy unacked sau 30 phút” cho RabbitMQ 4.4.**

Thời gian mặc định đang được RabbitMQ 4.4 tài liệu hóa là **30 phút (1.800.000 ms)** cho đối tượng hỗ trợ. Nó không phải timeout để hủy tác vụ Java một cách an toàn; task phía ứng dụng có thể vẫn đang chạy sau khi broker đã cancel subscription và giao delivery cho consumer khác.

### 13.2. Timeout giúp tránh vấn đề gì?

Với quorum queues, một delivery chưa ACK kéo dài có thể khiến trạng thái durable/log được giữ lại, làm chậm dọn dẹp và tăng disk pressure. Timeout là **guardrail broker**, không thay thế:

- Application deadline, DB transaction/query timeout.
- HTTP/gRPC timeout và bounded retry.
- Graceful cancellation, idempotency/transaction.
- Giám sát message age và consumer ACK latency.
- DLX/DLQ hoặc workflow dài phù hợp.

### 13.3. Ví dụ cấu hình có chủ đích (lab)

```ini
# rabbitmq.conf — CHỈ thay khi đã đánh giá SLO, phiên bản và queue type.
# Giá trị 30 phút theo tài liệu:
consumer_timeout = 1800000
```

Nếu nghiệp vụ thật sự cần 1 giờ và muốn giới hạn cho **một quorum queue**, có thể dùng policy được phiên bản hỗ trợ:

```bash
# LỆNH THAY ĐỔI BROKER: lab/approved change ONLY.
rabbitmqctl set_policy -p orders orders_consumer_timeout \
  '^orders\.work$' '{"consumer-timeout":3600000}' \
  --apply-to quorum_queues
```

Đây là policy cho ví dụ `orders.work`, không phải khuyến nghị tăng timeout tất cả queue. Khi dùng policy, kiểm tra regex, priority, effective policy và RabbitMQ version. Một optional queue argument `x-consumer-timeout` có thể đặt khi khai báo queue, nhưng x-arguments hardcode có thể làm thay đổi khó hơn policy.

**Không disable timeout hoàn toàn để che tác vụ treo.** Với job hợp lệ cần >30 phút, thiết kế lại thành checkpoints/job handoff, hoặc thay timeout trong phạm vi queue với business owner phê duyệt và tính thêm disk/retention budget.

### 13.4. Log và phản ứng ứng dụng

Trong nhánh RabbitMQ cũ, có thể gặp thông báo dạng:

```text
PRECONDITION_FAILED - delivery acknowledgement on channel ... timed out
Consumer ... has timed out waiting for a consumer acknowledgement
```

Ở RabbitMQ 4.3+ với AMQP 0-9-1 client hỗ trợ consumer cancellation notification, **consumer cancel** có thể là kết quả thay vì channel exception. Vì vậy:

1. Đọc **exact RabbitMQ version** và `queue type`.
2. Kiểm tra log broker, cancel events, channel exceptions và client library logs.
3. Xác định delivery đã được trả queue và có consumer khác nhận chưa.
4. Dùng event ID/inbox để xác minh không có **double business effect**.
5. Thay đổi timeout chỉ khi task có thời lượng hợp lệ vượt giới hạn và đã có monitoring.

Nếu task Java vẫn chạy sau khi bị cancel, nó có thể commit DB **song song** với consumer khác đã nhận lại delivery. Đây là lý do cần business idempotency và cancellation/lease semantics đúng.

## 14. Asynchronous listener: Future/Mono không complete làm Unacked tăng

Một listener trả `CompletableFuture<?>` hoặc Reactor `Mono<?>` có thể xử lý bất đồng bộ. Spring AMQP hỗ trợ cơ chế ACK/NACK **khi asynchronous result hoàn tất**, thay vì ACK ngay lúc method trả về.

### 14.1. Mẫu sai: trả Future rồi không bao giờ complete

```java
@RabbitListener(queues = "orders.work")
public java.util.concurrent.CompletableFuture<Void> onMessage(String payload) {
    return new java.util.concurrent.CompletableFuture<>();
    // Không có ai complete hoặc completeExceptionally -> Unacked giữ mãi.
}
```

Trong thực tế, Future còn có thể bị treo do executor queue full, deadlock hoặc downstream API không trả lời; đây là dạng “listener method return rồi nhưng Unacked vẫn tăng”, rất dễ bị bỏ qua nếu chỉ đặt timer quanh **thân method**.

### 14.2. Mẫu đúng theo container quản lý ACK khi hoàn tất

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AsyncOrderListener {
    private final AsyncOrderService service;

    public AsyncOrderListener(AsyncOrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public CompletableFuture<Void> onMessage(String payload) {
        try {
            // Future hoàn thành CHỈ khi business effect đã commit.
            // Container Spring AMQP ACK/NACK theo outcome của Future.
            return service.processAndCommitIdempotentlyAsync(payload)
                    .orTimeout(30, TimeUnit.SECONDS);
        } catch (RuntimeException startupFailure) {
            // Không để exception trước khi tạo Future khiến lifecycle ACK mơ hồ.
            return CompletableFuture.failedFuture(startupFailure);
        }
    }
}
```

`AsyncOrderService` là service do ứng dụng tự định nghĩa. `orTimeout` chỉ làm Future thất bại sau deadline; **không bảo đảm work dưới nền đã bị hủy**. Nếu work cũ sau đó vẫn commit DB, delivery khác có thể xử lý trùng; cần cancellation logic, transaction/lease và idempotency.

**Theo tài liệu Spring AMQP:** Listener trả async type phải dùng `AcknowledgeMode.MANUAL` để container không ACK trước khi async result hoàn tất; nhiều bản Spring AMQP tự đặt MANUAL khi phát hiện return type async, nhưng nên xác minh effective listener factory và version. Trong ví dụ **không tự gọi** `channel.basicAck`; container xử lý ACK/NACK theo Future. Đừng kết hợp hai “owner” ACK cùng một delivery.

### 14.3. Thiết kế giới hạn async in-flight

| Guardrail | Vì sao |
| --- | --- |
| Bounded executor queue | Tránh nhận 10.000 Futures không thể chạy |
| Concurrency semaphore | Giới hạn DB/API đồng thời |
| Timeout cả Future và dependency | Không chờ vô hạn hoặc giữ task rơi vào trạng thái mơ hồ |
| Executor metrics | Theo dõi active/queued/rejected tasks |
| Idempotency key | Chống commit trùng khi timeout/redelivery |
| Cancellation/lease | Tránh hai workers xử lý cùng business key vô hạn |
| Retry/DLQ rõ ràng | Không requeue hot loop khi Future liên tục thất bại |

Nếu method sử dụng coroutine/Kotlin `suspend` hoặc Reactor, nguyên tắc **ACK theo terminal async outcome** tương tự nhưng cấu hình và exception propagation phụ thuộc phiên bản Spring. Theo dõi logs của container, không suy từ một method signature.

## 15. RabbitMQ Java client thuần: ví dụ manual ACK đúng chỗ

Java client không tự gửi manual ACK sau khi callback kết thúc. Khi đăng ký `autoAck=false`, chính callback phải quyết định outcome.

### 15.1. Mẫu tương đối an toàn trong Java client (sơ đồ code)

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public final class OrdersConsumerBootstrap {
    public static void start(OrderService service) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        // Đọc từ Secret/Vault, không hardcode credentials vào Git.
        factory.setUri(System.getenv("RABBITMQ_AMQP_URI"));

        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();
        channel.basicQos(20); // Giới hạn in-flight ở consumer.

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String payload = new String(delivery.getBody(),
                    StandardCharsets.UTF_8);

            try {
                service.processAndCommitIdempotently(payload);
            } catch (RuntimeException businessFailure) {
                // Queue phải có DLX nếu cần giữ message để điều tra.
                channel.basicReject(tag, false);
                return;
            }

            // ACK chỉ sau commit, trên đúng channel nhận delivery.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
                "orders.work",
                false, // AMQP manual ACK, không phải no-ack.
                callback,
                consumerTag -> {
                    // Log cancellation, bắt đầu logic restart/recovery.
                });

        // Application phải quản lý lifecycle connection/channel ở shutdown.
    }
}
```

Đây là ví dụ khởi tạo, **chưa production-ready**: `OrderService` là service tự định nghĩa, chưa có TLS trust/hostname verification chi tiết, cancellation shutdown, bounded retries, DLQ topology, connection recovery, metrics. `factory.setUri` có thể mang credentials trong environment nên phải bảo vệ process env/logs. URI cần là `amqps://...` và trust phù hợp trong production.

### 15.2. Thread-safety và `multiple`

Java client có thể dispatch callbacks qua executor. Khi nhiều delivery được xử lý song song trên cùng channel, thứ tự hoàn tất khác thứ tự delivery; RabbitMQ Java Client docs khuyến cáo **không dùng `multiple=true` để ACK từ những threads khác** vì dễ ACK sớm/double ACK.

Không tùy ý dùng chung một `Channel` cho mọi producer và consumer threads. Tách ownership/lifecycle rõ ràng hoặc dùng Spring listener container/caching infrastructure đã quản lý concurrency.

### 15.3. Automatic recovery có xử lý delivery tags không?

Trong RabbitMQ Java client **có automatic recovery**, library theo dõi/điều chỉnh delivery tags qua reconnect và có thể **không gửi ACK cho stale tags** nhằm tránh channel exception. Nhưng:

- Không có nghĩa ACK cũ đã được broker nhận.
- Không có nghĩa message không redeliver.
- Không thay thế idempotency/transaction.
- Không nên trộn automatic recovery của Java client với recovery do Spring AMQP quản lý.

**Quy tắc protocol vẫn là:** delivery tag thuộc channel/broker connection, không được “tái sử dụng” tag cũ. Đừng coi automatic recovery là cách khôi phục business state tự động.

## 16. Can thiệp khi Unacked đang cao: cứu dữ liệu trước khi cứu biểu đồ

Sau khi đã xác định tác vụ treo/ACK sai, cần chọn hành động theo **mức độ chắc chắn của business transaction**.

### 16.1. Thứ tự xử lý an toàn

1. **Đóng băng các thay đổi không liên quan:** Không scale tất cả consumers, không sửa prefetch/ACK mode liên tục khi chưa có bằng chứng.
2. **Bảo vệ workload đang vào:** Nếu producer quá nhanh, dùng rate limit/backpressure hoặc outbox. Đừng dừng publisher một cách mất kiểm soát nếu event không có nơi lưu bền vững.
3. **Phục hồi dependency trước:** Giải quyết DB lock/pool, HTTP timeout, API outage. Nếu worker xử lý được trở lại, Unacked có thể tự giảm nhờ ACK.
4. **Sửa ACK path:** Với manual mode, thêm ACK outcome cho mọi branch, đồng bộ code và container config; rollout có kiểm soát.
5. **Đánh giá in-flight task:** Task đã commit DB chưa? Có transaction còn mở không? Có idempotent inbox/unique keys không?
6. **Dừng/khôi phục consumer một cách có kế hoạch** nếu task không thể tiến triển. Khi channel/connection đóng, broker requeue unacked; expect redelivery.
7. **Kiểm tra DLQ và retry policies** trước khi resuming traffic. Poison message có thể tạo hot loop hoặc bị drop nếu không có DLX.
8. **Đo lại** Ready, Unacked, ACK/s, business success/s, p99, redelivery, DB errors và disk/memory.
9. **Đối soát event IDs** để biết message nào bị giao lại hoặc business commit trùng/chưa hoàn tất.
10. **Kết thúc incident** chỉ khi SLO và dữ liệu ổn định, không chỉ vì Unacked từ 1.000 về 0.

### 16.2. Khi nào được đóng connection/consumer?

Đóng channel/connection **sẽ khiến các manual-ACK deliveries chưa xác nhận được requeue**. Điều này có ích để trả công việc cho consumer khỏe, nhưng rất rủi ro nếu:

- Consumer cũ vẫn đang tiếp tục DB transaction, chưa được fence/hủy.
- Có message đã commit rồi nhưng ACK chưa tới broker.
- Có nhiều consumer khác trên cùng channel, có thể bị redeliver hàng loạt.
- Queue có quorum delivery limit/poison handling và nhiều lần crash/requeue, khiến message có thể bị DLQ/drop.
- DLQ không sẵn sàng hoặc workload không idempotent.

**Phải xác định business transaction status và có dedup/cancellation plan trước.** Không đưa ví dụ `close_connection`/`DELETE /api/connections` như một cách “dọn Unacked” mặc định; đó là thao tác gây gián đoạn cần phê duyệt.

### 16.3. Những hành động phải tránh

| Hành động vội vàng | Vì sao nguy hiểm | Thay thế |
| --- | --- | --- |
| `rabbitmqctl purge_queue` | Xóa **Ready** messages; không khắc phục root cause Unacked | Tìm consumer/channel và sửa ACK/dependency |
| Bật AMQP `autoAck=true` | Broker không giữ Unacked, consumer crash gây mất delivery | ACK sau commit, idempotency |
| Tăng prefetch từ 100 lên 10.000 | Giữ nhiều delivery chưa xử lý hơn, memory/GC và redelivery tăng | Tune sau khi xác định bottleneck |
| Restart tất cả Pods cùng lúc | Rất nhiều Unacked redeliver và retry storm | Rollout từng nhóm, backpressure, monitor |
| ACK trong `finally` | ACK cả message xử lý lỗi | Outcome explicit thành công/lỗi |
| NACK requeue=true vô hạn | Delivery/redelivery loop, queue bận giả | Backoff, bounded retry, DLQ |
| Xóa DLQ cho “sạch” | Mất dấu vết thất bại/data quan trọng | Điều tra/replay theo event ID |
| Disable consumer timeout vô hạn | Giữ stalled deliveries không giới hạn, disk pressure | App timeouts/checkpoint, scoped policy nếu có lý do |
| ACK tag cũ sau reconnect | Sai channel/tag hoặc ACK bị library bỏ qua | ACK delivery mới, idempotent processing |
| Dùng `multiple=true` trong xử lý parallel | ACK các task chưa commit | `multiple=false`, ack ownership |
| Chỉ nhìn queue Ready=0 | Bỏ qua Unacked, business failure | Dashboard Ready + Unacked + ACK/s + business success |

### 16.4. Sau khi can thiệp, điều gì chứng minh thành công?

- Consumer ACK/s tăng tương ứng business success/s.
- `Unacked` về mức phù hợp **throughput × processing time** ở steady state, không phải bắt buộc về 0.
- `Ready` không tăng không kiểm soát và backlog có thể drain khi traffic mới vẫn tới.
- Không còn channel exceptions `unknown delivery tag`/ack timeouts bất thường.
- Redelivery tăng trong giai đoạn reconnect nhưng giảm sau đó; duplicate business effects = 0 theo phương thức xác minh.
- Không còn DB pool waits/HTTP hangs, p95/p99 processing nằm trong SLO.
- Không memory/disk alarms/quorum unavailability.
- Có root cause, change diff, run ID và bước phòng ngừa tái phát.

## 17. Classic, quorum và stream: không áp dụng cùng một giả định

Cơ chế ACK timeout và poison-message handling phụ thuộc **RabbitMQ version, queue type và protocol**. Khi điều tra Unacked, luôn ghi đủ cả ba.

| Chủ đề | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Manual ACK AMQP 0-9-1 | Có; unacked theo delivery/channel | Có; unacked ảnh hưởng queue log/retention | Stream protocol có offset/replay riêng, không áp mọi suy luận queue AMQP |
| Prefetch | Giới hạn delivery in-flight | Có giới hạn bảo vệ riêng (RabbitMQ 4.4 nêu cap 2.000) | Flow control phụ thuộc protocol/client |
| Ack timeout kể từ `4.3` | Không còn được enforce theo docs 4.3+ | Có, mặc định 30 phút | Không áp quy tắc quorum AMQP-queue |
| Poison handling | Retry/DLX theo policy và ứng dụng | Có `delivery-limit` và failed-delivery counting | Retention/replay và offset semantics |
| Khi channel đóng, manual ACK chưa đến | Redelivery/requeue | Redelivery/requeue, lưu ý delivery limit | Xem mô hình consumer offset |
| Xử lý trùng | Consumer idempotent | Consumer idempotent | Consumer idempotent theo nghiệp vụ |

### 17.1. Đổi hành vi rất quan trọng từ RabbitMQ 4.3

Quorum queues có `delivery-limit=20` theo mặc định từ RabbitMQ **4.0**. Trước RabbitMQ 4.3, message requeued qua `basic.nack` có thể làm tăng delivery count, nhưng từ **4.3**:

- `x-acquired-count` phản ánh số lần message được giao/acquired.
- `x-delivery-count` phản ánh số lần delivery bị coi là **failed**.
- `basic.nack(..., requeue=true)` **không làm tăng delivery-count**, nên một poison message có thể NACK/requeue liên tục mà không chạm limit.
- `basic.reject(..., requeue=true)` được tính là một failed delivery.
- Connection/client crash có thể tăng `delivery-count`; consumer timeout **không** tính failed delivery theo bảng của RabbitMQ 4.3+.
- Khi delivery limit bị vượt, message có thể bị **drop** hoặc dead-letter nếu DLX hợp lệ; cần kiểm tra DLQ.

**Hệ quả với Unacked:** Không dựa vào “20 lần NACK tự vào DLQ” nếu ứng dụng dùng RabbitMQ 4.3+. Cần bounded retry/backoff và phân loại lỗi ở consumer, hoặc delayed retry được release hỗ trợ. Khi điều tra, xem cả `x-acquired-count` và `x-delivery-count` đúng phiên bản.

### 17.2. Cẩn trọng khi nâng cấp

Nếu vừa nâng RabbitMQ từ 4.2 lên 4.3/4.4, thay đổi hành vi delivery-limit và consumer timeout có thể khiến biểu đồ Unacked/redelivery khác dù Java code giữ nguyên. Đọc release notes, xem `queue type`, effective policy và viết integration tests cho `basic.nack`, `basic.reject`, timeout và DLX.

## 18. Sáu ca điển hình: cùng Unacked cao nhưng cách sửa khác nhau

### Ca A — Spring AUTO treo ở DB

**Triệu chứng:** 12 consumers × prefetch 50; Unacked≈600, Ready tăng. Hikari pending=80, DB query p99 >30 giây, app xử lý thành công dưới 10/s, broker không memory alarm.

**Giả thuyết:** Listener đang chờ DB và **không return**, Spring AUTO chưa ACK; bottleneck ở downstream chứ không phải RabbitMQ broker.

**Phép thử:** Đối chiếu thread dump với DB lock waits, kiểm tra pool active/pending, tạm dùng DB mock **trên lab** giữ workload. Nếu ACK/s hồi phục, giả thuyết được củng cố.

**Sửa:** Tối ưu query/transaction, thêm timeout, giới hạn concurrency và upstream backpressure. **Không tăng prefetch** để che tác vụ kẹt.

### Ca B — Spring MANUAL quên ACK ở nhánh duplicate

**Triệu chứng:** Code có `if (inbox.exists(eventId)) return;`, Unacked leo tới prefetch, business database có unique event ID, nhưng ACK/s thấp.

**Giả thuyết:** Nhánh duplicate không ACK. Đây là lỗi kiểm soát flow trong application.

**Sửa:** Sau khi xác minh inbox transaction đã commit, ACK **delivery tag hiện tại** rồi return. Viết tests bao phủ cả duplicate, new, permanent failure, transient failure và connection lost.

**Không sửa bằng:** Mở no-ack vì sẽ mất bảo đảm xử lý nếu app crash.

### Ca C — Double ACK khi đa luồng

**Triệu chứng:** Java consumer dispatch công việc cho thread pool, dùng `basicAck(tag, true)`. Logs lặp `PRECONDITION_FAILED - unknown delivery tag`, channel đóng và redelivery tăng.

**Giả thuyết:** `multiple=true` ACK cả delivery chưa hoàn tất; thread khác ACK lại tag đã bị ACK.

**Sửa:** `basicAck(tag, false)` trên đúng channel hoặc một ACK-owner serialized theo thứ tự contiguous commit. Kiểm thử out-of-order task completion trước rollout.

### Ca D — Quorum queue 4.4 nhưng job hợp lệ chạy 45 phút

**Triệu chứng:** Default consumer timeout 30 phút, một report job chạy 45 phút. Consumer bị cancel, message được trả queue; worker cũ có thể tiếp tục thực thi database job.

**Giả thuyết:** Legitimate processing time lớn hơn ACK timeout, cancellation broker không dừng hẳn task Java.

**Sửa:** Thiết kế checkpoint/durable job thay vì giữ delivery hàng chục phút. Nếu cần, policy `consumer-timeout` chỉ riêng quorum queue, giám sát disk và idempotency/lease để ngăn hai workers áp cùng side effect.

### Ca E — Async Future không bao giờ complete

**Triệu chứng:** `@RabbitListener` trả Future ngay nhưng Unacked tăng, executor queue dài, completion rate ~0, method-level latency cực thấp.

**Giả thuyết:** Spring chờ async result complete để ACK/NACK; completion path bị treo hoặc không được gọi.

**Sửa:** Bounded executor, timeout cả Future lẫn downstream operation, propagate success/failure, có idempotent transaction; không ACK ngay lúc Future được tạo.

### Ca F — NACK hot loop trên quorum queue 4.4

**Triệu chứng:** `redeliver/s` ≫ publish/s, business success thấp, `basicNack(tag,false,true)` lặp trên cùng event ID. Delivery-limit không đưa poison message vào DLQ.

**Giả thuyết:** `basic.nack` return từ 4.3 không tăng `delivery-count`; vòng lặp không chạm limit.

**Sửa:** Circuit breaker, bounded retry/backoff, DLQ hoặc cơ chế delayed retry được hỗ trợ. Chọn `basic.reject`/failed-delivery semantics phù hợp khi lỗi thực và kiểm tra producer/consumer idempotency, không dựa duy nhất vào default delivery limit.

## 19. Runbook chẩn đoán và điều kiện kết thúc incident

```mermaid
flowchart TD
    START["Unacked cao hoặc đạt prefetch"] --> SCOPE["Xác định cluster/vhost/queue/type/version"]
    SCOPE --> METRICS["So Ready, Unacked, ACK/s, Redeliver/s, business success"]
    METRICS --> OWNER["Map channel/connection tới Pod/JVM"]
    OWNER --> PROTO{"Có channel exception unknown-tag?"}
    PROTO -->|"Có"| ACK["Kiểm tra MANUAL ACK, double ACK, channel, multiple"]
    PROTO -->|"Không"| TIME{"Có timeout/cancel notification?"}
    TIME -->|"Có"| VER["Kiểm tra RabbitMQ version, quorum, consumer_timeout"]
    TIME -->|"Không"| TASK{"DB/API/Future/thread treo?"}
    TASK -->|"Có"| APP["Sửa dependency, deadline, executor, DB pool"]
    TASK -->|"Không"| CONFIG["Kiểm tra batching, prefetch, listener mode và nhánh return"]
    ACK --> SAFE["Kiểm tra idempotency và kế hoạch recovery"]
    VER --> SAFE
    APP --> SAFE
    CONFIG --> SAFE
    SAFE --> TEST["Đo ACK/s, business success, redeliver, p99, DLQ"]
    TEST --> GO{"SLO và event reconciliation PASS?"}
    GO -->|"Không"| SCOPE
    GO -->|"Có"| CLOSE["RCA + phòng ngừa tái diễn"]
```

### 19.1. Mẫu quy trình có bằng chứng

| Mốc | Hành động | Bằng chứng | Gate |
| --- | --- | --- | --- |
| 0–5 phút | Xác định owner, vhost, queue type, impact | Ready/Unacked/ACK/s/consumers | Không nhầm queue/vhost |
| 5–10 phút | Tìm channels đang giữ delivery | `list_channels`, `list_consumers`, connection peer | Có owner/permission |
| 10–20 phút | Đo JVM/DB/API/Future, channel errors | Thread dump, Hikari pool, stack, timeout logs | Root cause có thể bác bỏ |
| Can thiệp | Sửa dependency/ACK/async hoặc controlled consumer restart | Change ID, DLQ/retry/idempotency | Không rủi ro mất dữ liệu không được duyệt |
| Verify | Monitor Ready, Unacked, ACK, p99, business success | Cùng window và event IDs | SLO, RPO và duplicates đạt |
| Đóng | Lưu RCA, tests, action owner | Logs, metrics, patch, runbook | Không còn Unacked tăng bền vững |

### 19.2. Một phiên điều tra read-only mẫu

```bash
rabbitmqctl -n rabbit@rmq-a list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl -n rabbit@rmq-a list_channels \
  name user vhost connection consumer_count messages_unacknowledged prefetch_count

rabbitmqctl -n rabbit@rmq-a list_consumers -p orders

rabbitmqctl -n rabbit@rmq-a list_connections \
  name user vhost state peer_host peer_port channels

# Sau đó mới điều tra đúng Pod/host/DB, không tự close channel ở bước này.
```

**Không khẳng định “RabbitMQ quá tải” chỉ vì Unacked cao.** Khi broker vẫn có headroom nhưng app đang chờ DB lock, giải pháp là sửa DB/application. Nếu sau khi sửa Unacked trở lại trạng thái ổn định nhưng processing p99 vẫn không đạt, phải tiếp tục điều tra bottleneck kế tiếp.

### 19.3. Tiêu chí kết thúc sự cố

1. Số business transactions thành công/giây khớp nhu cầu, không chỉ ACK/s.
2. `Unacked` giảm về **mức in-flight hợp lý** theo workload, không nhất thiết về 0.
3. `Ready` ổn định hoặc đang drain với net positive throughput.
4. Không có ACK unknown-tag, consumer timeout bất thường hoặc retry hot loop.
5. Không có event mất vĩnh viễn ngoài RPO; duplicate side effects được ngăn bằng inbox/idempotency.
6. DLQ, outbox pending và memory/disk usage trong ngân sách.
7. Có RCA gồm nguyên nhân, phép thử, thay đổi, rollback và owner.

## 20. Tám bài thực hành tái hiện và sửa Unacked cao

> **Quy tắc thực hành:** Chỉ chạy trên RabbitMQ/vhost/queues **lab độc lập** do bạn sở hữu. Không cố tình giữ delivery 30 phút, NACK loop, đóng connection, dừng consumer hoặc thay policy trên production/shared cluster. Tất cả bài có consumer ACK sau transaction, mô phỏng business DB bằng sandbox và dùng event IDs để đối soát.

### Bài A — Phân biệt Ready và Unacked

1. Tạo queue lab `lab.orders.work` và một consumer Java dùng `basicConsume(autoAck=false)`, `prefetch=5`.
2. Publish 12 messages có `eventId` duy nhất.
3. Cho consumer giữ năm delivery chưa ACK trong thời gian **rất ngắn, có giới hạn**.
4. Đọc `messages_ready`, `messages_unacknowledged` và `messages`.
5. Khi lần lượt ACK năm delivery, quan sát broker giao tiếp phần còn lại.
6. Giải thích vì sao Ready có thể thấp nhưng toàn bộ business chưa hoàn tất.

**Đạt:** Có bảng số liệu theo thời điểm; Ready + Unacked khớp `messages` theo cùng snapshot, không nhầm ACK với publish confirm.

### Bài B — Nhánh MANUAL quên ACK

1. Viết consumer lab có một nhánh duplicate `return` không gửi ACK.
2. Publish các events có IDs đã tồn tại trong inbox test.
3. Quan sát Unacked leo lên mức prefetch và ACK/s thấp.
4. Sửa nhánh duplicate để ACK đúng tag trên đúng channel **sau khi xác minh inbox**.
5. Test lại new event, duplicate, transient failure và permanent failure.
6. Kiểm tra DLX hoạt động nếu code chọn `basicNack(..., false, false)`.

**Đạt:** Mỗi delivery có một terminal outcome; không còn Unacked leak qua nhánh return.

### Bài C — Sai `multiple=true` khi xử lý parallel

1. Tạo một queue/channel Java client lab, prefetch=5.
2. Dispatch hai event vào hai workers và cho event thứ hai hoàn thành trước.
3. Mô tả hoặc tạo bài test an toàn với `basicAck(tag, true)` để thấy nguy cơ ACK cả tag thứ nhất chưa hoàn tất.
4. Quan sát channel error nếu worker thứ nhất cố ACK tag đã ACK.
5. Sửa thành `basicAck(tag, false)` và test lại out-of-order completion.
6. Đối chiếu DB commits để chứng minh không ACK sớm.

**Đạt:** Hiểu delivery tag channel scope và tác động của `multiple`; không còn double ACK.

### Bài D — JDBC/HTTP bị treo

1. Dùng Spring `AUTO` listener trong lab, có downstream giả lập với thời gian chờ hữu hạn.
2. Tăng latency downstream để ACK/s giảm, Unacked tiến tới prefetch.
3. Quan sát thread dump, executor, connection pool/HTTP timer.
4. Thử giảm concurrency, thêm request/DB timeouts và bounded retry.
5. Đo before/after: Ready, Unacked, business success/s, processing p99, retry/DLQ.
6. So với một consumer giả không gọi DB để xác định bottleneck.

**Đạt:** Có bằng chứng gốc tại dependency, không “sửa” bằng tăng broker RAM.

### Bài E — Prefetch tuning có kiểm soát

1. Giữ payload, publisher rate, queue type, business delay và consumer count cố định.
2. Thử `prefetch=1`, `10`, `50`.
3. Đo ACK/s, Unacked peak, processing p95/p99 và client heap.
4. Khi thử tải có consumer treo, xác minh prefetch tăng chỉ làm in-flight buffer tăng.
5. Chọn mức đạt SLO mà vẫn có headroom, không chỉ throughput lớn nhất.

**Đạt:** Giải thích được trade-off và định nghĩa prefetch theo **mỗi consumer** ở RabbitMQ trong điều kiện áp dụng.

### Bài F — Ack timeout trên quorum queue 4.3+

1. Xác minh RabbitMQ version `4.3+` và queue type `quorum` trên lab.
2. Xem `consumer_timeout` thực và policy `consumer-timeout` nếu có.
3. Nếu cần thử timeout, dùng giá trị **ít nhất vài phút** (không dùng 1 giây; RabbitMQ kiểm tra theo chu kỳ), có đồng ý của owner lab.
4. Cho một consumer cố tình không ACK trong cửa sổ test đã giới hạn.
5. Quan sát consumer cancellation hoặc channel close theo client support, redelivery và `x-acquired-count`/`x-delivery-count` nếu có.
6. So lại với classic queue **trên cùng phiên bản** để thấy khác biệt behavior.
7. Khôi phục policy và clean queue test có kiểm soát.

**Đạt:** Không lặp lại kết luận cũ “RabbitMQ 4.4 tự đóng mọi classic channel sau 30 phút”.

### Bài G — Async Future không hoàn tất

1. Tạo `@RabbitListener` trả `CompletableFuture<Void>` trên Spring AMQP lab.
2. Có một event tạo Future nhưng không complete, quan sát Unacked giữ.
3. Bổ sung timeout và completion/error propagation, executor queue bounded.
4. Kiểm tra effective `AcknowledgeMode.MANUAL`; không tự basicAck nếu container là ACK-owner.
5. Mô phỏng task DB hoàn thành muộn và kiểm tra idempotent business state.
6. Đối chiếu số Future created/completed với ACK/s, errors, p99.

**Đạt:** Mọi async delivery kết thúc bằng success/failure có kiểm soát, không tồn tại Future treo vô hạn.

### Bài H — Controlled recovery và dedup sau mất connection

1. Tạo quorum queue lab có publisher confirms, consumer MANUAL/ AUTO và inbox unique keys.
2. Cho consumer nhận message, commit DB, nhưng mô phỏng mất connection trước ACK trên lab.
3. Quan sát unacked requeue/redelivery, consumer mới xử lý lại event ID.
4. Inbox phát hiện duplicate; consumer ACK delivery mới mà không tạo side effect thêm.
5. Đo event IDs ở publisher, RabbitMQ delivery/redeliver, DB inbox, DLQ.
6. Viết runbook lúc nào có thể đóng connection an toàn và những điều kiện phải chặn hành động.
7. Xác nhận SLO/duplicate effects sau khi khôi phục.

**Đạt:** At-least-once delivery không dẫn tới hai business transactions cho cùng event ID.

## 21. Checklist vận hành và câu hỏi tự kiểm tra

### 21.1. Checklist nhanh khi Unacked đột biến

- [ ] Xác định đúng RabbitMQ cluster/node, vhost, queue, queue type và version.
- [ ] Đo `messages_ready` **và** `messages_unacknowledged`, không chỉ một gauge.
- [ ] Đo publish/s, deliver/s, consumer ACK/s, redelivery/s và business success/s **cùng window**.
- [ ] Phân biệt ACK consumer với publisher confirm.
- [ ] Kiểm tra consumer count, `prefetch`, batching settings và concurrency thật.
- [ ] Map channels giữ Unacked tới connections, client hostname, Pod và listener.
- [ ] Kiểm tra `PRECONDITION_FAILED - unknown delivery tag`, double ACK, wrong channel hoặc stale tag.
- [ ] Kiểm tra RabbitMQ ack timeout theo **version và queue type**; từ 4.3 chỉ quorum queues theo docs.
- [ ] Kiểm tra Spring mode `AUTO`/`MANUAL`/`NONE` và custom container factory.
- [ ] Nếu MANUAL, mọi branch duplicate/success/failure có terminal ACK/NACK/reject đúng.
- [ ] Không dùng `multiple=true` khi completion không theo thứ tự hoặc concurrency không phù hợp.
- [ ] Nếu AUTO, listener đồng bộ phải return sau business commit.
- [ ] Nếu async, Future/Mono phải complete hoặc fail, không bị treo vô hạn.
- [ ] Kiểm tra JVM thread dump, GC, DB lock, Hikari pending, HTTP timeouts và executor queue.
- [ ] Dùng prefetch sau khi hiểu bottleneck; không tăng vô hạn để giấu lỗi.
- [ ] Không bật no-ack, purge queue, xóa DLQ hoặc restart mọi Pod như bước chẩn đoán đầu tiên.
- [ ] Có policy bounded retry, backoff, DLX/DLQ và retention hợp đồng.
- [ ] Kiểm tra RabbitMQ `4.3+` thay đổi `basic.nack`/delivery-count đối với quorum queues.
- [ ] Trước khi đóng consumer/connection, đối soát in-flight business transaction và idempotency.
- [ ] Quan sát recovered ACK/s, p95/p99, Ready/Unacked, redelivery và business success.
- [ ] Không đóng incident nếu chưa kiểm tra duplicate/missing business effects theo event IDs.
- [ ] Có RCA, integration test cho ACK paths, owner và kế hoạch phòng ngừa tái phát.

### 21.2. Bẫy chẩn đoán thường gặp

| Sai lầm | Hệ quả | Cách đúng |
| --- | --- | --- |
| “Ready=0, không backlog” | Bỏ qua Unacked đang tăng | Xem `Ready + Unacked` |
| “Unacked>0 là sự cố” | Alert sai khi consumer đang xử lý hợp lệ | So ACK latency, throughput, SLO |
| “Consumer count=10 nghĩa 10 consumer đang xử lý khỏe” | Có thể cùng kẹt DB | Map channel→Pod→JVM và business success |
| “Prefetch=500 giúp xử lý nhanh hơn” | Có thể tăng in-flight/heap/GC | Đo bottleneck trước |
| “Spring AUTO là AMQP autoAck=true” | Hiểu sai safety | Spring AUTO vẫn chờ listener hoàn thành |
| “Đặt ACK vào finally” | ACK cả công việc thất bại | Terminal outcome theo transaction |
| “MANUAL catch exception rồi return” | Dễ quên NACK/ACK | Mọi branch có outcome rõ |
| “Dùng tag từ channel trước sau reconnect” | Protocol exception hoặc ACK bị recovery layer bỏ | Delivery tag mới trên đúng channel |
| “`multiple=true` luôn tối ưu” | ACK quá sớm và double ACK | `multiple=false` khi parallel/out-of-order |
| “Timeout 30 phút áp mọi queue ở RabbitMQ 4.4” | Suy luận sai với classic queue | Đọc versioned consumers docs |
| “Quorum delivery-limit luôn đếm mọi NACK” | NACK hot loop từ 4.3 | Bounded retries và xem acquired/delivery counts |
| “Kill Pod là giải pháp an toàn cho Unacked” | Redelivery có thể nhân đôi business side effects | Idempotency/lease và controlled stop |
| “ACK/s cao nghĩa DB đã commit” | Code có thể ACK sớm | Business ledger/inbox/outbox metrics |
| “Consumer timeout hủy luôn job Java” | Job có thể tiếp tục commit sau cancel | Cancellation, transaction fencing, idempotency |
| “DLQ lúc nào cũng bảo toàn message” | DLX/binding/target/quota có thể lỗi | Kiểm chứng DLX và bảo đảm đúng version |
| “Chỉ nhìn biểu đồ một node RabbitMQ” | Connection ở node khác bị bỏ sót | Correlate toàn cluster/channel/consumer |

### 21.3. Câu hỏi tự kiểm tra

1. `messages_ready`, `messages_unacknowledged` và `messages` khác nhau như thế nào?
2. Vì sao Ready=0 chưa chứng minh mọi business event đã xử lý xong?
3. Khi nào manual ACK đưa message vào Unacked?
4. AMQP `autoAck=true` khác Spring `acknowledge-mode=AUTO` ra sao?
5. Vì sao `consumer_count=10` không bảo đảm 10 consumer đang xử lý hữu ích?
6. Nếu 8 consumers × prefetch 50, Unacked có thể tiến gần bao nhiêu trong mô hình đơn giản?
7. Vì sao prefetch cao không chữa DB deadlock?
8. `basic.qos(global=false)` được RabbitMQ áp theo phạm vi nào?
9. Khi nào một queue có Ready tăng đồng thời Unacked đạt trần?
10. Little's Law áp dụng khi nào, và vì sao không dùng p99 thay mean?
11. Dùng lệnh nào để tìm channel đang giữ nhiều Unacked?
12. `list_consumers` và `list_connections` giúp nối những tầng nào?
13. Vì sao cần kiểm tra nhiều RabbitMQ nodes khi consumer connections phân tán?
14. Những chỉ số Hikari/DB/HTTP nào giúp chứng minh tác vụ treo?
15. Vì sao Java `WAITING` không tự chứng minh deadlock?
16. Spring listener AUTO sẽ gửi ACK khi nào?
17. Vì sao listener AUTO catch exception rồi return có thể làm mất event nghiệp vụ?
18. Spring MANUAL phải ACK ở những nhánh nào?
19. `basicAck(tag, false)` khác `basicAck(tag, true)` ra sao?
20. Vì sao `multiple=true` nguy hiểm khi xử lý song song không theo thứ tự?
21. Delivery tag gắn với queue, connection hay channel?
22. Khi nào RabbitMQ đóng channel với `PRECONDITION_FAILED - unknown delivery tag`?
23. Nếu một manual ACK bị mất khi reconnect, broker làm gì với delivery?
24. Vì sao Java client automatic recovery không thay thế consumer idempotency?
25. Nếu DB commit trước ACK và channel chết, cần bảo đảm gì ở business DB?
26. Nếu ACK trước commit và JVM crash, sự cố nào có thể xảy ra?
27. Spring `NONE` làm Unacked thay đổi thế nào và có rủi ro gì?
28. `batchSize` và `messagesPerAck` có thể giữ Unacked trong thời gian nào?
29. Vì sao `ackTimeout` của DMLC không cứu một task JDBC bị treo?
30. Listener trả `CompletableFuture` cần cơ chế ACK nào?
31. Future không complete gây tác động gì đến Unacked?
32. Timeout Future có tự chặn underlying database task không?
33. RabbitMQ 4.2 và 4.4 khác gì về phạm vi consumer acknowledgement timeout?
34. RabbitMQ 4.4 AMQP 0-9-1 xử lý quorum consumer timeout bằng cancel hay channel exception?
35. `consumer_timeout` mặc định là bao nhiêu phút?
36. Khi nào nên điều chỉnh per-queue `consumer-timeout` thay vì toàn cluster?
37. Quorum queue 4.0+ có default `delivery-limit` là bao nhiêu?
38. Vì sao `basic.nack(requeue=true)` trong RabbitMQ 4.3+ có thể không chạm delivery-limit?
39. `x-delivery-count` và `x-acquired-count` khác nhau thế nào?
40. Điều gì xảy ra nếu `basicNack(..., requeue=false)` mà không có DLX?
41. Tại sao không thể dựa duy nhất vào redeliveries/s để suy số business duplicates?
42. Khi nào được cân nhắc đóng connection để giải phóng Unacked?
43. Vì sao không nên dùng `purge_queue` để khắc phục Unacked?
44. Một dashboard chẩn đoán cần đặt counter và gauge nào cạnh nhau?
45. Những điều kiện nào đủ để kết thúc incident Unacked cao?

## 22. Tài liệu tham khảo

- [RabbitMQ 4.4 — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ 4.4 — Consumers (delivery acknowledgement timeout, consumer capacity)](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ 4.2 — Consumers (ack timeout phiên bản trước)](https://www.rabbitmq.com/docs/4.2/consumers)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Quorum Queues, Delivery Count and Poison Message Handling](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — RabbitMQ CLI: list_queues, list_channels, list_consumers](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Asynchronous RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
