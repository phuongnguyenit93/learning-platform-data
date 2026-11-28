# Redelivery tăng và vòng lặp requeue không có điểm dừng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chính xác các khái niệm `delivery`, `redelivery`, `ACK`, `NACK`, `reject`, `requeue`, `dead-letter` và phân biệt **lặp delivery** với **lặp business effect**.
2. Nhận diện vòng lặp redelivery qua triệu chứng: `redeliver_rate` cao, `messages_ready` dao động, `messages_unacknowledged` thay đổi nhanh, số lần xử lý lớn nhưng số lần commit nghiệp vụ thấp.
3. Phân biệt lỗi **độc hại cố định (poison message)**, **dependency tạm lỗi**, **consumer crash/connection loss**, **consumer acknowledgement timeout**, **Spring requeue mặc định** và sai topology retry/DLX.
4. Hiểu chính xác giới hạn của `redeliver` flag, `x-delivery-count`, `x-acquired-count`, `x-death`; đặc biệt **khác biệt RabbitMQ 4.3 với các phiên bản trước** khi `basic.nack` hoặc `basic.reject` requeue.
5. Thực hiện runbook **phát hiện → khoanh vùng → bảo toàn dữ liệu → sửa nguyên nhân → xả backlog → đối soát** mà không purge/hủy thông điệp nghiệp vụ.
6. Viết consumer Java Client và Spring AMQP có **manual ACK/ACK sau commit**, phân loại lỗi, retry giới hạn, backoff và DLQ/parking; không tạo vòng lặp vô hạn.
7. Thiết kế monitoring bằng RabbitMQ CLI và Prometheus, ma trận kiểm thử poison, DB outage, failover và xác minh idempotency.

Đây là bài thuộc chương **Chẩn đoán sự cố** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange/queue/binding/routing và Java/Spring AMQP, publisher confirms, consumer acknowledgement, retry, DLX, quorum queue, bảo mật và vận hành cụm. Tập trung vào lỗi **redelivery tăng và vòng lặp requeue không có điểm dừng**; những câu lệnh thay đổi tài nguyên chỉ dùng ở môi trường lab hoặc production qua change-control.

> **Nguyên tắc:** Redelivery là một cơ chế **at-least-once** bình thường, nhưng **redelivery không ngừng tăng trong khi số event nghiệp vụ hoàn tất gần bằng không là sự cố**. Đừng xử lý bằng cách tắt ACK, dùng `autoAck=true`, xóa queue hoặc đặt `requeue=false` hàng loạt trước khi kiểm tra DLX; những thao tác ấy có thể biến vòng lặp thành **mất dữ liệu thầm lặng**.

## 1. Bản chất của vòng lặp requeue

Trong AMQP 0-9-1, một message được broker gửi đến consumer với một `deliveryTag` trên channel. Nếu dùng manual acknowledgement, broker giữ delivery trong trạng thái **unacked** đến khi nhận kết quả:

| Consumer action | Broker xử lý | Có thể làm redelivery tăng? |
| --- | --- | --- |
| `basicAck(tag,false)` | Delivery hoàn tất khỏi work queue | Không trực tiếp |
| `basicNack(tag,false,true)` | Trả delivery về queue, có thể phát lại ngay | **Có** |
| `basicReject(tag,true)` | Reject và **requeue** delivery | **Có** |
| `basicNack(tag,false,false)` | Không requeue; dead-letter nếu cấu hình DLX, nếu không có thể bị drop | Không lặp ở cùng queue; phải kiểm tra đích |
| `basicReject(tag,false)` | Tương tự reject không requeue; DLX/drop | Không lặp ở cùng queue; có thể vào retry topology |
| Consumer channel/connection đóng khi có unacked | Broker tự requeue các delivery chưa ACK | **Có**, kể cả không gọi `nack` |
| `autoAck=true` | Broker coi delivery thành công ngay khi gửi | Không redeliver vì delivery đó, **nhưng có nguy cơ mất nghiệp vụ** |

**Bẫy tư duy:** requeue không có nghĩa message sẽ nằm cuối queue để chờ lâu. RabbitMQ có thể đặt lại message gần vị trí ban đầu; nếu nhiều consumers đều gặp cùng lỗi, message có thể được gửi lại **ngay**, kéo theo:

~~~mermaid
flowchart LR
    P["Publisher"] --> Q[("orders.work.q")]
    Q --> C["Consumer A"]
    C -->|"DB unavailable"| N["basicNack(requeue=true)"]
    N --> Q
    Q --> C2["Consumer B"]
    C2 -->|"DB still unavailable"| N2["basicReject(requeue=true)"]
    N2 --> Q
~~~

Mỗi vòng nhận → thất bại → requeue → nhận lại tiêu tốn:

- **Network bandwidth** giữa broker và consumers.
- **CPU/RAM** cho delivery, error handling, logs và requeue.
- **IO/WAL/replication** đối với quorum queue, tùy phiên bản và đường requeue.
- **DB/API traffic** khi consumer thử lại cùng dependency đang hỏng.
- **Connection/channels** và thời gian xử lý của các message lành.

Một queue có `messages_ready≈0` không đồng nghĩa đã xử lý xong. Nếu prefetch cao, messages có thể liên tục ở `unacked` hoặc di chuyển giữa ready/unacked trong một vòng lặp. Luôn kết hợp **ACK rate**, **redelivery rate** và **business completed rate**.

### 1.1. Minh họa bằng số

Giả sử queue có **100 message độc hại**, mỗi message được consumer nhận–NACK–requeue 50 lần mỗi phút:

~~~text
Unique outstanding events       = 100
Redeliveries/min                 ≈ 100 × 50 = 5.000
Redelivery rate                  ≈ 83,3 messages/s
Durable business completions/min = 0
Queue depth                     ≈ 100 (dao động ready/unacked)
~~~

Dashboard chỉ nhìn queue depth có thể tưởng queue không lớn; nhưng redelivery throughput cao đang dùng tài nguyên và có nguy cơ ngăn xử lý events hợp lệ.

### 1.2. Redelivery tăng không đồng nghĩa có hai business commits

Quy trình tin cậy thường là:

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Business DB
    Q->>C: Deliver eventId=evt-42
    C->>DB: Commit idempotent transaction
    DB-->>C: COMMITTED
    Note over C: Connection dies before ACK
    Q->>C: Redelivery evt-42
    C->>DB: Lookup idempotency key
    DB-->>C: Already applied
    C-->>Q: ACK
~~~

Lượt nhận thứ hai là **bình thường khi ACK thất lạc**. Hệ thống chỉ an toàn nếu consumer phát hiện eventId đã commit và **không thực hiện side effect lần hai**.

## 2. Triệu chứng và các nhóm nguyên nhân

| Nhóm | Dấu hiệu phổ biến | Cơ chế tạo lặp | Hướng kiểm tra |
| --- | --- | --- | --- |
| **Poison/schema** | Mọi lần nhận cùng eventId đều lỗi parse/validation | Consumer requeue lỗi permanent vô hạn | Exception, eventId, schemaVersion, contentType |
| **Dependency tạm lỗi** | DB/API 5xx, connection pool timeout trên nhiều events | Tất cả consumers requeue ngay khi dependency vẫn hỏng | DB health, HTTP latency, circuit breaker |
| **Consumer crash** | Pod restart/OOMKill, AMQP connections đóng liên tiếp | Broker tự requeue unacked khi channel mất | Restart count, heap, logs, consumer count |
| **ACK timeout** | Logs `PRECONDITION_FAILED` hoặc timeout, channel bị đóng | Unacked được requeue sau khi broker đóng channel | Processing duration, `consumer_timeout` |
| **ACK sai delivery tag/channel** | `unknown delivery tag`, channel exception | Consumer channel đóng, nhiều unacked bị requeue | Chỗ gọi ACK, thread/channel ownership |
| **Spring listener error** | Exception lặp, `defaultRequeueRejected=true` | Container reject/nack và requeue | Listener factory, error handler, advice chain |
| **Retry/DLX cycle** | `x-death` tăng, message đi qua retry queues | TTL → DLX quay lại main queue liên tục | DLX topology, TTL, routing, retry count |
| **Quorum delivery policy** | Message vào DLQ khi quá limit; hoặc NACK loop không bị chặn | Limit/delivery-count phụ thuộc version | RabbitMQ version, `delivery-limit`, reject vs nack |
| **Business commit nhưng ACK lỗi** | Redelivery của event đã có DB row | DB commit xong nhưng mất ACK | Durable idempotency ledger |
| **Consumer không đủ năng lực** | Unacked cao, lag tăng, response chậm | Prefetch/batch/DB saturation, timeout | Processing P95/P99, prefetch/concurrency |

**Quy tắc phân loại đầu tiên:** lỗi **permanent** (payload không hợp lệ, schema không hỗ trợ) không thể chữa bằng gửi lại cùng payload ngay. Lỗi **transient** (DB down, rate limit) có thể cần thử lại **sau khoảng chờ**. Lỗi **unknown outcome** (DB commit hoặc publisher confirm bị gián đoạn) cần **đối soát**, không retry mù với eventId mới.

## 3. Tìm nguyên nhân theo thứ tự: từ client đến broker

~~~mermaid
flowchart TD
    START["Cảnh báo redeliver rate tăng"] --> Q{"Queue nào / vhost nào?"}
    Q --> R{"ACK success có tăng cùng deliver không?"}
    R -->|Không| E["Lấy exception, eventId,<br/>consumer restart, DB status"]
    R -->|Có| D{"Duplicate/requeue bình thường<br/>sau failover?"}
    D -->|Có| OBS["Kiểm tra idempotency và SLO"]
    D -->|Không| E
    E --> T{"Permanent hay transient?"}
    T -->|Permanent| PARK["Quarantine/parking có DLX<br/>không tiếp tục requeue"]
    T -->|Transient| DELAY["Backoff/bounded retry;<br/>không requeue ngay vô hạn"]
    E --> CH{"Channel/ACK timeout?<br/>Restart/OOM?"}
    CH -->|Có| FIX["Sửa ACK lifecycle, prefetch,<br/>resource/processing time"]
    PARK --> AUDIT["Đối soát eventId, business outcome"]
    DELAY --> AUDIT
    FIX --> AUDIT
~~~

### 3.1. Đọc trạng thái queue, không sửa dữ liệu

~~~bash
# Ví dụ vhost /orders; các lệnh chỉ đọc.
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_local_alarms

rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl list_consumers -p /orders
rabbitmqctl list_connections name state channels
rabbitmqctl list_policies -p /orders
~~~

Nếu queue là quorum:

~~~bash
rabbitmq-queues quorum_status -p /orders orders.work.q
~~~

Xác minh type, leader/members và majority: nếu quorum không đủ members hoặc disk alarm, consumer có thể mất kết nối và tạo chuỗi redelivery. Tuy nhiên **đừng tự kết luận lỗi là Raft** khi exception ứng dụng cho thấy DB timeout.

Nếu broker nằm trong Kubernetes/containers, phải lấy **cùng thời gian**: log RabbitMQ node, logs app, pod restarts, connection-close reasons, broker/consumer metrics. Gắn timestamps UTC và eventId để không nối nhầm hai lần lỗi cách nhau nhiều giờ.

### 3.2. Kiểm tra nguyên nhân ở client

1. Có bao nhiêu instance `@RabbitListener`/Java consumer cùng nhận queue này?
2. `autoAck` hay manual ACK? Spring `AcknowledgeMode.AUTO` có bị nhầm với protocol auto ACK?
3. Consumer có bắt mọi exception rồi `basicNack(requeue=true)` không?
4. Có logic catch exception → throw → container mặc định requeue? Có `ImmediateRequeueAmqpException`?
5. Consumer có **commit DB trước ACK**? Có xử lý idempotent cho duplicate delivery không?
6. Handler có vượt `consumer_timeout` (ví dụ tải chậm/GC/DB lock) hay ACK sai channel?
7. Prefetch và concurrency thực tế là bao nhiêu? Một consumer crash có thể requeue **cả nhóm** unacked.
8. Đã có retry bounded, DLX/parking, alerts và cơ chế replay có kiểm soát chưa?

### 3.3. Dữ liệu cần ghi trong một mẫu log

~~~json
{
  "eventId": "evt-43",
  "queue": "orders.work.q",
  "outcome": "RETRY_SCHEDULED",
  "errorClass": "DOWNSTREAM_TIMEOUT",
  "redelivered": true,
  "deliveryCount": 3,
  "consumerInstance": "orders-worker-2",
  "retryPath": "quorum-native-delayed",
  "occurredAtUtc": "2026-11-28T07:20:00Z"
}
~~~

`deliveryCount` trong log trên là **giá trị từ broker/header nếu có** hoặc từ ledger bên ngoài được mô tả rõ, không phải biến cục bộ reset mỗi lần callback. Đừng log toàn bộ body có PII/secret. Đừng đưa từng eventId vào Prometheus labels vì tăng cardinality; dùng logs/traces và một audit ledger bền vững.

## 4. Phân biệt `redeliver`, `x-delivery-count`, `x-acquired-count` và `x-death`

Đây là phần thường gây chẩn đoán nhầm nhất: **bốn tín hiệu không cùng ý nghĩa**, và broker version thay đổi cách đếm.

### 4.1. Cờ `redeliver` không phải số lần thử

Java Client:

~~~java
boolean redelivered =
    delivery.getEnvelope().isRedeliver();
~~~

Cờ `redeliver=true` chỉ cho biết broker biết message **đã từng được giao**; nó không cho biết số lần, nguyên nhân hay business effect đã được commit. `redeliver=false` cũng không chứng minh eventId chưa từng tạo side effect: ứng dụng có thể **publish lại một message mới** cùng eventId hoặc đã được xử lý ở một queue khác.

### 4.2. Quorum queue delivery limit: hai thời kỳ

| Phiên bản RabbitMQ | Quorum `delivery-limit` | `basic.reject(tag,true)` | `basic.nack(tag,false,true)` |
| --- | --- | --- | --- |
| 3.x | Thường không giới hạn mặc định | Requeue, nguy cơ loop | Requeue, nguy cơ loop |
| 4.0–4.2 | Mặc định **20** | Có thể làm tăng số lần unsuccessful delivery được tính | Có thể được tính vào limit theo semantics lúc đó |
| **4.3+** | Mặc định **20**, tính dựa trên `delivery-count` | **Tăng** failed delivery count khi requeue | **Không tăng** failed delivery count; chỉ tăng số lần message được acquired |

**Hậu quả quan trọng ở RabbitMQ 4.3+:**

~~~text
basic.nack(tag, false, true) lặp mãi:
  x-acquired-count tăng
  x-delivery-count không tăng do NACK này
  => delivery-limit = 20 KHÔNG dừng được loop chỉ vì NACK

basic.reject(tag, true) lặp khi xử lý thất bại:
  x-acquired-count tăng
  x-delivery-count tăng
  => delivery-limit có thể chuyển message sang DLX hoặc drop
~~~

Với client crash/connection loss có **unacked**, RabbitMQ 4.3 coi đây là một lần delivery thất bại và có thể tăng `delivery-count`. Ngược lại, một vài kiểu trả message khác như `basic.nack`/consumer acknowledgement timeout có thể không tăng failed count ở 4.3. **Không dựa vào thông tin “20 lần mặc định” để hứa loop nào cũng tự dừng**.

Tài liệu RabbitMQ 4.3 có bảng chi tiết: [Quorum Queues – Repeatedly Requeued Deliveries](https://www.rabbitmq.com/docs/4.3/quorum-queues), [Negative Acknowledgements](https://www.rabbitmq.com/docs/nack), [Limits and Timeouts](https://www.rabbitmq.com/docs/limits).

### 4.3. Ý nghĩa của `x-delivery-count` và `x-acquired-count`

| Header | Phạm vi | Dùng để làm gì? | Không dùng để làm gì? |
| --- | --- | --- | --- |
| `x-delivery-count` | Quorum queue redelivery | Đếm unsuccessful deliveries theo quy tắc của phiên bản; cơ sở của delivery limit 4.3+ | Không thay thế application retry budget ở tất cả topology |
| `x-acquired-count` | Quorum queue 4.3+ | Số lần message được consumer nhận/acquire, kể cả nhiều return không coi là failure | Không đồng nghĩa số lỗi nghiệp vụ |
| `x-death` | Broker dead-lettering giữa queues | Lịch sử queue/reason/count khi message **đã đi qua DLX** | Không đo mỗi lần `basicNack(requeue=true)` trong cùng queue |
| `redeliver` flag | AMQP delivery hiện tại | Có từng được broker giao trước đó không | Không cung cấp số lần, lý do, business commit |

Một message ở DLQ có thể mang lịch sử:

~~~text
x-first-death-queue       = orders.work.q
x-first-death-reason      = rejected
x-last-death-queue        = orders.retry.q
x-last-death-reason       = expired
x-death entries           = nhóm queue/reason, kèm count
~~~

Các trường `x-first-death-*`/`x-last-death-*` bổ trợ nhưng không phải universal retry counter; khi ứng dụng **republish** một message mới hoặc message đi qua nhiều queues, dữ liệu lịch sử có thể bị thay đổi/không còn. RabbitMQ có thể gộp các lần dead-letter cùng queue và reason trong `x-death`. Không dựa vào `x-death[0].count` như một attempt counter nghiệp vụ bất biến cho mọi topology.

### 4.4. Cách đọc headers an toàn trong Java

~~~java
import com.rabbitmq.client.Delivery;
import java.util.Map;

public final class DeliveryDiagnostics {
    public static String describe(Delivery delivery) {
        Map<String, Object> headers =
            delivery.getProperties().getHeaders();
        Object failed = headers == null ? null
            : headers.get("x-delivery-count");
        Object acquired = headers == null ? null
            : headers.get("x-acquired-count");
        Object dead = headers == null ? null
            : headers.get("x-death");

        return "redeliver="
            + delivery.getEnvelope().isRedeliver()
            + ", failedCount=" + safeNumber(failed)
            + ", acquiredCount=" + safeNumber(acquired)
            + ", hasXDeath=" + (dead != null);
    }

    private static String safeNumber(Object value) {
        return value instanceof Number n
            ? Long.toString(n.longValue()) : "unknown";
    }
}
~~~

Không log trực tiếp toàn bộ `x-death` và message body trong production; chúng có thể lớn/nhạy cảm. Header vắng mặt nghĩa là **không có thông tin đáng tin để kết luận** hoặc phiên bản/queue type không hỗ trợ, không được tự điền `0` rồi dùng để chọn drop.

### 4.5. Không tắt delivery limit để chữa triệu chứng

Ở RabbitMQ 4.x, có thể đặt `delivery-limit=-1` cho quorum queue, nhưng đây **không phải** giải pháp cho lỗi consumer; nó bỏ một hàng rào cuối cùng chống poison messages. Ngược lại, nếu giữ limit nhưng **không cấu hình DLX/parking đúng**, RabbitMQ có thể loại bỏ message khi vượt giới hạn.

**Khuyến nghị:** giữ limit phù hợp với chính sách nghiệp vụ, bảo đảm DLX route được đến parking bền vững; áp dụng delayed retry/bounded application attempts, đặc biệt khi client sử dụng `basic.nack` trên 4.3+.

## 5. Đo lường chính xác vòng lặp bằng Prometheus

RabbitMQ plugin `rabbitmq_prometheus` cung cấp các metrics của broker. Những counters hữu ích nằm ở family `queue_delivery_metrics` trong endpoint `/metrics/detailed`; không phải cài đặt nào cũng expose chúng qua endpoint aggregate `/metrics`.

~~~bash
# Chỉ ở cluster được vận hành/cho phép:
rabbitmq-plugins enable rabbitmq_prometheus
~~~

Các series quan trọng:

| Metric | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Tổng số redeliveries của queue |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Tổng deliveries được giao ở manual ACK mode |
| `rabbitmq_detailed_queue_messages_acked_total` | Tổng deliveries được consumer ACK |
| `rabbitmq_detailed_queue_messages_ready` | Message chờ delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Message đã giao nhưng chưa ACK |
| `rabbitmq_detailed_queue_messages` | Ready + unacked |

**Chú ý:** metrics có các labels `vhost`, `queue` và những labels do scrape/pipeline tạo. Kiểm tra RabbitMQ exporter cụ thể trước khi viết alert; cùng một queue có thể bị scrape từ nhiều nodes hoặc data centers gây double-count nếu không lọc đúng nguồn.

### 5.1. PromQL: redelivery rate

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/orders", queue="orders.work.q"
  }[5m])
)
~~~

ACK rate tương ứng:

~~~promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/orders", queue="orders.work.q"
  }[5m])
)
~~~

### 5.2. Ready và unacked trên cùng biểu đồ

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders", queue="orders.work.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders", queue="orders.work.q"
}
~~~

**Đọc kết hợp:**

| Redeliveries | ACKs | Ready/unacked | Diễn giải ưu tiên |
| --- | --- | --- | --- |
| Cao | Gần 0 | Dao động cùng một khoảng | Poison hoặc dependency failure loop |
| Cao | Cao | Queue giảm dần | Consumer có retry nhưng vẫn tiến; kiểm tra duplicate load |
| Vừa | Gần 0 | Unacked cao rồi channel restart | Consumer crash/ACK timeout |
| Thấp | Thấp | Ready tăng đều | Consumer thiếu, ingress tăng hoặc queue bị block |
| Thấp | Cao | Queue giảm ổn định | Drain bình thường, chưa chắc business correctness |

### 5.3. Định nghĩa vòng lặp bằng cửa sổ đo

Một cách phát cảnh báo trong môi trường mẫu:

~~~text
Redelivery rate 5 phút    > 100/s
ACK success rate 5 phút   < 10/s
Condition kéo dài         >= 5 phút
AND có active consumers

=> Alert: possible requeue loop
~~~

Các ngưỡng là **ví dụ**, phụ thuộc baseline và SLA; không có ngưỡng redelivery/s thống nhất cho mọi RabbitMQ cluster. Khi đang có failover/rolling restart, redelivery rate có thể tăng nhất thời nhưng **event IDs vẫn hoàn tất**. Cần theo dõi thêm:

- Consumer error/restart rate, timeout, OOM/GC.
- Retry/DLQ depth và oldest outstanding age.
- Application durable completion rate theo eventId duy nhất.
- Queue leader quorum, disk/memory alarms và node pressure.
- Độ trễ business DB/API, circuit breaker state.

**Không lấy consumer `deliver rate` làm throughput xử lý nghiệp vụ.** Một message poison được delivered 10.000 lần tạo rate cao dù business completion bằng 0.

## 6. Runbook xử lý khi redelivery đột ngột tăng

Mục tiêu incident response là **ngừng đốt tài nguyên và giữ dữ liệu**, sau đó chữa nguyên nhân. Không chỉ giảm biểu đồ redelivery bằng cách xóa tất cả messages lỗi.

### Giai đoạn R0 — Xác nhận có sự cố

1. Ghi thời gian bắt đầu, cluster, vhost, queue, node, ứng dụng consumer, phiên bản broker.
2. Đo redelivery/ACK rates trong 1 và 5 phút; so sánh với baseline trước deploy.
3. Kiểm tra ready/unacked/consumers và **business completion rate**, không chỉ queue depth.
4. Xem ứng dụng vừa deploy schema mới, đổi retry/error handler, DB outage hoặc pod restart hay không.
5. Phân loại mức độ ảnh hưởng: traffic toàn cluster, riêng một queue hay chỉ một eventId.

### Giai đoạn R1 — Bảo vệ broker và dữ liệu

- **Giảm công việc bị retry ngay lập tức:** pause/scale down **đúng nhóm consumers lỗi** theo runbook và quyền hạn; chặn luồng vào nếu upstream có cơ chế backpressure được phê duyệt.
- Chấp nhận rằng khi consumer channel đóng, unacked deliveries sẽ **được requeue một lần**; điều này có thể làm ready tăng tạm. Không gọi `purge` để triệt tiêu.
- Nếu DB/API downstream đang outage, mở circuit breaker/ngừng yêu cầu mới đến dependency thay vì làm 500 lỗi/giây không có ích.
- Giữ publishers có **confirms/outbox**; nếu throttling, lưu event bền vững ở nguồn, không âm thầm bỏ publish.
- Quan sát disk/memory alarms, thời gian còn đủ disk và sự gia tăng DLQ/parking; **không đặt `disk_free_limit` về gần 0** để kéo dài chạy.
- Ghi tập **eventId bị ảnh hưởng**, trace mẫu và trạng thái DLX, chuẩn bị đối soát sau sửa.

**Đặt tiêu chí dừng:** ví dụ redeliveries 5 phút vượt ngưỡng và ACK/completion gần 0 trong 5 phút; lúc này chuyển consumer sang trạng thái paused thay vì để retry loop chạy đến lúc cluster unhealthy. Việc pause là biện pháp cô lập tạm thời, **không thay thế** khắc phục nguyên nhân.

### Giai đoạn R2 — Xác định nhánh nguyên nhân

| Bằng chứng | Nhánh điều tra | Biện pháp ưu tiên |
| --- | --- | --- |
| Cùng eventId lỗi `JSON/validation` nhiều lần | Poison permanent | Reject không requeue **khi DLX/parking đã được xác minh**, lưu audit |
| Nhiều eventIds lỗi DB timeout giống nhau | Transient shared dependency | Sửa DB/connection pool, circuit breaker, retry **có delay** |
| OOM/restart count tăng | Consumer crash | Giảm prefetch/batch; sửa leak/heap, idempotency |
| `unknown delivery tag` | ACK sai channel/tag hoặc ACK kép | Sửa ownership, loại bỏ double settlement |
| Ack timeout channel closes | Handler chặn quá lâu | Giảm xử lý/batch, timeout policy, xử lý async an toàn |
| `x-death` tăng qua retry queue | DLX/TTL cycle | Giới hạn retry theo eventId, sửa routing |
| `x-delivery-count` tăng gần limit | Quorum poison handling | Kiểm tra delivery-limit + DLX đích |
| RabbitMQ 4.3, `basic.nack(requeue=true)` liên tục | Limit không tự tăng | Dùng reject cho failure hoặc delayed retry/bounded app budget |

### Giai đoạn R3 — Thay đổi an toàn

1. Đảm bảo **DLX đích tồn tại**, binding đúng, queue đích durable/HA phù hợp và có disk headroom.
2. Đưa ứng dụng lỗi vào **controlled rollout**: sửa exception classification, ACK timing, bounded retry/backoff.
3. Dùng canary message/eventId giả kiểm tra happy path, transient retry, poison parking; không chạy trên business queue chung nếu chưa có synthetic mode.
4. Chỉ khi consumer đã xử lý đúng exception, lần lượt mở số instances/ingress tăng dần.
5. Theo dõi redelivery rate giảm, ACK/business completion tăng; kiểm tra DLQ không tăng ngoài dự đoán.

### Giai đoạn R4 — Xả backlog và đối soát

Đặt:

- `B_0`: backlog các business events chưa hoàn tất khi bắt đầu recovery.
- `λ`: tốc độ event mới vào queue.
- `μ_success`: tốc độ **business completion thành công, unique eventId**.

Thời gian lý thuyết để giảm tồn đọng nếu tốc độ gần ổn định:

\[
T_{\text{drain}} \approx
\frac{B_0}{\mu_{\text{success}}-\lambda}
\quad \text{khi } \mu_{\text{success}}>\lambda
\]

Ví dụ backlog 80.000 events; producer tiếp tục 400/s; consumer hoàn tất 900/s:

~~~text
Net successful drain rate = 900 - 400 = 500 unique events/s
Drain estimate            = 80.000 / 500 = 160 seconds
~~~

Đây là **ước lượng** không tính poison retries, DB saturation, DLQ và acknowledgement delay. Nếu `μ_success≤λ`, không thể xả backlog bằng mức năng lực hiện tại; phải tăng headroom hoặc điều tiết ingress.

Đối soát:

~~~text
S = tập eventId producer đã được broker confirm
C = tập eventId đã durable business COMMIT
P = tập eventId còn pending/retry/parking được chấp nhận
F = tập eventId terminal failure đã phê duyệt

Tại cutoff được công bố:
S phải là tập con của C hợp P hợp F
~~~

**Không chỉ so `messages_ready`:** message có thể đã chuyển sang retry/DLQ, expiration/overflow, đã được consumer ACK trước commit hoặc đã bị xử lý trùng. Với dữ liệu quan trọng, runbook phải dùng outbox/ledger và một báo cáo missing/unknown event IDs.

### Giai đoạn R5 — Sau sự cố

- Ghi nguyên nhân gốc: permanent poison, downstream outage, requeue policy hay crash/ACK timeout.
- Cập nhật default policies và test chống loop cho những queue mới/consumer mới.
- Đặt alert về ratio redelivery, ACK/completion rate, oldest outstanding age, DLQ depth, pod restarts.
- Kiểm thử failover/DB outage/poison message trong staging, không fault-inject production để tạo lại sự cố.
- Lưu quy trình **replay từ parking** với versioned schema, idempotency và approval; không tự đẩy toàn bộ DLQ trở lại main vào giờ cao điểm.

## 7. Chọn đúng chiến lược xử lý lỗi: không phải lỗi nào cũng requeue

| Lỗi | Có ích nếu retry ngay? | Hành động phù hợp | Lý do |
| --- | --- | --- | --- |
| JSON không parse được, thiếu mandatory field | **Không** | Parking / DLQ sau reject không requeue | Payload không tự sửa |
| Event schema version không hỗ trợ | Thường không | Parking, báo cần deploy compatible consumer | Retry ngay chỉ lặp parse exception |
| DB connection timeout vài giây | Có nhưng **sau delay** | Circuit breaker + retry bounded/backoff | Giảm tải lúc dependency hồi phục |
| External API 429/rate limit | Không ngay | Delay theo Retry-After/backoff, bounded attempts | Tránh retry storm |
| Consumer pod OOM / channel close | Không do message luôn | Sửa memory/prefetch và restart, idempotency | Auto requeue unacked là hệ quả |
| DB committed nhưng mất ACK | Cần **dedup** khi redelivery | ACK sau kiểm tra durable ledger | Không tạo side effect lần hai |
| Disk alarm / lost quorum majority | Không | Khôi phục broker health/majority | Consumer retry làm cluster tệ hơn |
| Publisher chưa nhận confirm | Unknown | Outbox + retry cùng eventId, mandatory/confirm | Không tạo một business ID mới |
| Retry queue target không tồn tại | Không | Sửa DLX/binding trước khi reject messages | Reject không requeue có thể bị drop |

### 7.1. Ba tầng retry có mục đích khác nhau

~~~mermaid
flowchart LR
    IN["Delivery"] --> APP{"App processing"}
    APP -->|Success| ACK["ACK after commit"]
    APP -->|"Short transient"| LOCAL["Bounded in-process retry<br/>ví dụ 2–3 lần"]
    LOCAL -->|Success| ACK
    LOCAL -->|Still failing| BROKER["Broker delayed retry<br/>hoặc parking"]
    APP -->|Permanent| PARK["Parking/DLQ"]
    BROKER -->|Due for retry| APP
    BROKER -->|Attempts exhausted| PARK
~~~

- **In-process retry:** giữ delivery unacked trong handler, có thể phù hợp lỗi cực ngắn; cần **bounded attempts/time**. Sleep quá lâu trong listener giữ channel unacked và có thể đụng consumer ACK timeout.
- **Broker retry:** giải phóng consumer khỏi việc giữ connection/chờ vài phút, với delay/retry budget rõ. RabbitMQ 4.3+ có **native delayed retry cho QQ**; ở older versions có thể dùng TTL+DLX hoặc app republish có confirms.
- **Parking/DLQ:** giữ event không thể xử lý, có owner, reason, alert, retention và manual replay. Nó không phải thùng rác để purge sau mỗi deploy.

### 7.2. Không dùng `Thread.sleep` + `requeue=true` như “backoff”

~~~java
// ANTI-PATTERN: không dùng trong production.
try {
    process(message);
    channel.basicAck(tag, false);
} catch (Exception e) {
    Thread.sleep(1000); // giữ unacked, chiếm consumer thread
    channel.basicNack(tag, false, true);
}
~~~

Nếu 1.000 consumers cùng sleep/throw, vẫn gây backlog và giữ một lượng lớn unacked; sau 1 giây tất cả có thể requeue lại cùng lúc. Nếu sleep quá lâu, broker có thể đóng channel vì consumer acknowledgement timeout và tự requeue **tất cả unacked** trên channel. Sử dụng bounded retry trong client rất ngắn hoặc retry có delay tại broker.

### 7.3. Backoff có jitter và retry budget

Một retry policy có thể dùng:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1}) + J_n
\]

Trong đó `J_n` là jitter nhỏ ngẫu nhiên, được giới hạn để không vượt SLO/retention. Ví dụ delay 1 s, 2 s, 4 s, 8 s (max), dừng sau **4 retry attempts**, rồi parking.

**Không reset attempt count** khi republish qua nhiều exchanges/queues. Với topology TTL+DLX, `x-death` phản ánh broker dead-letter history nhưng application cũng cần **một retry ledger/header bền vững** cho business budget; khi republish, phải xác định rõ ai sở hữu thông tin attempt và đâu là source of truth.

### 7.4. Không để TTL + DLX cycle chạy mãi

~~~mermaid
flowchart LR
    MAIN[("orders.work.q")] -->|NACK requeue=false| DLX{"orders.retry.x"}
    DLX --> RETRY[("orders.retry.5s.q<br/>TTL 5s")]
    RETRY -->|expired via DLX| BACK{"orders.main.x"}
    BACK --> MAIN
    MAIN -->|permanent/max budget| PARK[("orders.parking.q")]
~~~

Đây là pattern hữu ích cho RabbitMQ cũ, **nhưng nếu consumer cứ reject về retry mà không có giới hạn**, diagram trên chính là **vòng lặp**. Lệnh broker “dead-letter cycle detection” có thể loại bỏ một số chu kỳ **không có rejection** để chống lặp tự động; không coi nó là cơ chế business retry budget. Với chuỗi reject/TTL thực sự, cần stop condition/counter riêng và nhánh parking chắc chắn.

**Thận trọng:** dead-lettering mặc định có thể là at-most-once theo cách xác nhận đích; DLX sai routing có thể khiến message bị mất. Với quorum, xét `dead-letter-strategy=at-least-once` và các điều kiện cấu hình của phiên bản nếu cần bảo đảm cao hơn; định nghĩa thêm quota, disk reserve và idempotency ở đích do at-least-once có thể phát trùng.

## 8. Quorum queue 4.3+: native delayed retry và giới hạn delivery

Từ RabbitMQ **4.3**, quorum queues có **native delayed retry**, giúp consumer trả delivery về queue nhưng broker giữ message ở trạng thái delayed đến lần thử tiếp theo; không cần tự tạo TTL queue cho một số trường hợp retry. Nó **không được bật mặc định**.

### 8.1. Cấu hình lab với policy tường minh

Topology sau đã được **provision trước** bằng account configure, trong vhost `/orders-lab`:

~~~mermaid
flowchart LR
    P["Publisher persistent"] --> X{"orders.work.x"}
    X --> Q[("orders.work.q<br/>quorum + delayed retry")]
    Q --> C["Manual ACK consumer"]
    C -->|"basicReject(requeue=true), transient"| Q
    C -->|"basicReject(requeue=false), permanent"| DLX{"orders.parking.x"}
    Q -->|"delivery-limit exceeded"| DLX
    DLX --> PARK[("orders.parking.q<br/>durable")]
~~~

Ví dụ các tài nguyên đã có trong lab:

~~~bash
# Chỉ trên vhost LAB đã được cấp phép; không chạy thay đổi lên production.
# Policy này chỉ khớp một queue tên chính xác.
rabbitmqctl set_policy -p /orders-lab \
  orders-loop-guard '^orders\.work\.q$' \
  '{"delivery-limit":5,"delayed-retry-type":"all","delayed-retry-min":2000,"delayed-retry-max":30000,"dead-letter-exchange":"orders.parking.x","dead-letter-routing-key":"orders.parking"}' \
  --priority 20 --apply-to quorum_queues

# Kiểm tra policy và queue đích, không giả định apply thành công:
rabbitmqctl list_policies -p /orders-lab
rabbitmqctl list_queues -p /orders-lab \
  name type messages_ready messages_unacknowledged
rabbitmq-queues quorum_status -p /orders-lab orders.work.q
~~~

**Điều kiện bắt buộc:** exchange `orders.parking.x`, queue `orders.parking.q` và binding với routing key `orders.parking` phải tồn tại trước. Policy không tự tạo chúng; nếu DLX không có hoặc route sai, message bị reject không requeue có thể **không đến được parking**.

Ý nghĩa:

| Policy key | Giá trị lab | Tác dụng |
| --- | --- | --- |
| `delivery-limit` | 5 | Giới hạn **failed deliveries** của quorum queue theo semantics bản 4.3+ |
| `delayed-retry-type` | `all` | Trì hoãn cả các message được return/nack và failed/reject |
| `delayed-retry-min` | 2000 ms | Khoảng trì hoãn nhỏ nhất |
| `delayed-retry-max` | 30000 ms | Khoảng trì hoãn lớn nhất |
| `dead-letter-exchange` | `orders.parking.x` | Đường gửi message vào parking |
| `dead-letter-routing-key` | `orders.parking` | Routing key dành riêng cho parking |

Độ trì hoãn native là **linear** theo delivery count (được chặn bởi min/max policy), **không phải exponential backoff + jitter**. Nếu consumer dùng `basic.nack` trên 4.3+ thì failed count không tăng vì hành động đó, do vậy delay có thể ở mức thấp lặp đi lặp lại; **dùng `basic.reject(requeue=true)` khi muốn ghi nhận failure** hoặc một retry budget/ledger ở ứng dụng.

Không đặt `delivery-limit=-1` để chữa loop. Không đổi `--apply-to quorum_queues` sang regex toàn vhost production mà chưa xác định tác động; cùng policy có thể ảnh hưởng những queue không thuộc sự cố.

### 8.2. Broker-delayed retry không đồng nghĩa guaranteed business retry

Vẫn cần:

1. **Đánh dấu retryable errors** và chỉ return message khi dependency có khả năng hồi phục.
2. Bảo đảm publisher gửi `messageId/eventId` ổn định và persistent delivery khi reliability cần.
3. Consumer **ACK sau durable commit**, có idempotency khi duplicate delivery.
4. Khi vượt `delivery-limit`, chuyển vào **DLX/parking** có monitoring và retention.
5. Alert nếu parking tăng hoặc outstanding event age vượt SLA.
6. Test đúng RabbitMQ minor version: 4.2/4.3 khác nhau ở việc NACK có được tính vào limit không.

### 8.3. At-least-once dead-lettering cần điều kiện thêm

Nếu yêu cầu parking không mất message khi DLX target tạm unavailable, quorum source có thể bật `dead-letter-strategy=at-least-once` (nếu version hỗ trợ). Khi đó phải:

- Dùng `overflow=reject-publish` thay `drop-head`.
- Có `dead-letter-exchange` hoạt động và các destinations được xác nhận.
- Kiểm tra feature flags cần thiết trên cluster theo phiên bản.
- Có disk/memory headroom cho **pending dead-letter messages vẫn còn ở source** khi target không confirm.
- Chấp nhận rằng dest có thể **nhận duplicate**, cần idempotency.
- **Không thay đổi ngược về at-most-once/drop-head trong khi còn pending messages** mà chưa đánh giá nguy cơ mất dữ liệu.

Ví dụ mở rộng policy **chỉ để minh họa các khóa** (không tự động áp dụng cùng đoạn phía trên nếu chưa review):

~~~json
{
  "delivery-limit": 5,
  "dead-letter-strategy": "at-least-once",
  "overflow": "reject-publish",
  "dead-letter-exchange": "orders.parking.x",
  "dead-letter-routing-key": "orders.parking",
  "delayed-retry-type": "all",
  "delayed-retry-min": 2000,
  "delayed-retry-max": 30000
}
~~~

Nếu dùng `reject-publish` và queue full, publisher phải kiểm tra **NACK/returns** theo đường publish, không chỉ tin rằng publish request đã gửi xong. Đó là một nguồn lỗi khác với consumer `basic.reject`.

## 9. RabbitMQ trước 4.3 và classic queues: điểm dừng phải do hệ thống thiết kế

RabbitMQ 3.13 và classic queues không có cùng native delayed retry/delivery-limit semantics của QQ 4.3+. Một loop NACK/requeue có thể không bị broker chặn nếu không có rule riêng. Ba cách phổ biến:

| Phương án | Ưu điểm | Điểm cần cẩn thận |
| --- | --- | --- |
| Spring Retry **bounded trong listener** → reject không requeue → DLX | Triển khai tương đối đơn giản, giữ event trong queue tới khi handler quyết định | Retry trong process giữ unacked, có thể tăng latency/timeout |
| Retry TTL + DLX **có attempt budget** | Không giữ một consumer thread ngủ quá lâu, áp dụng nhiều phiên bản | Nếu source/return không có stop condition thì lại tạo cycle vô hạn |
| Republish qua retry exchange bằng **publisher confirms** rồi ACK source | Chọn exponential backoff/jitter/attempts ở app, linh hoạt | Phải **confirm dest trước khi ACK source**, giải quyết UNKNOWN/duplicates |

### 9.1. Retry topology có giới hạn

Giả sử:

~~~text
attempt 1: main queue -> lỗi transient -> retry.1s queue
attempt 2: main queue -> lỗi transient -> retry.5s queue
attempt 3: main queue -> lỗi transient -> retry.30s queue
attempt 4: vẫn lỗi -> parking queue
~~~

Nếu dùng delayed TTL queues, từng queue có TTL và DLX quay về main; ứng dụng phải biết nó đang ở attempt nào để route sang **retry tier kế tiếp** hoặc parking. Không đặt cùng một `x-dead-letter-exchange` trên main cho mọi failure rồi để TTL queue quay lại mãi mà không ai kiểm đếm.

Hãy xem retry budget là một **state machine**:

~~~mermaid
stateDiagram-v2
    [*] --> FIRST
    FIRST --> DONE: commit OK
    FIRST --> RETRY1: transient failure
    RETRY1 --> DONE: commit OK
    RETRY1 --> RETRY2: transient failure
    RETRY2 --> DONE: commit OK
    RETRY2 --> RETRY3: transient failure
    RETRY3 --> DONE: commit OK
    RETRY3 --> PARKED: exhausted
    FIRST --> PARKED: permanent
    RETRY1 --> PARKED: permanent
    RETRY2 --> PARKED: permanent
    DONE --> [*]
    PARKED --> [*]
~~~

### 9.2. Không ghi attempt count vào một biến Java cục bộ

~~~java
// SAI: counter reset khi message được deliver lại.
public void onDelivery(byte[] body) {
    int attempts = 0;
    attempts++;
    // Ở lần giao tiếp theo, attempts lại là 1.
}
~~~

Các lựa chọn đáng tin:

- **Broker delivery metadata** khi semantics đã được kiểm tra trên queue type/version và biết lúc nào reset.
- **Durable ledger** keyed theo eventId trong DB, với transaction/upsert concurrency-safe, giới hạn theo business retry policy.
- **Header attempt được giữ qua republish** chỉ khi tất cả publisher/retry workers có contract và thao tác có confirms; không tin header do client tùy ý thay đổi để quyết định làm mất event critical.

Với Spring Retry stateful, `messageId` ổn định là điều kiện quan trọng để xác định một message qua các lần giao lại; nếu thiếu ID, stateful retry có thể xử lý theo policy đặc biệt và gây lỗi consumer.

### 9.3. Tránh ACK source trước khi publish retry được xác nhận

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant SRC as Source queue
    participant DST as Retry queue
    SRC->>C: Deliver evt-9
    C->>DST: Republish with same eventId
    DST-->>C: Confirm ACK
    C-->>SRC: ACK old delivery
    Note over C,DST: Nếu mất ACK nguồn, có thể tạo duplicate; cần dedup
~~~

Nếu app `basicAck` source rồi mới publish retry, crash ở giữa sẽ **mất công việc**. Nếu app republish với confirm rồi ACK source, crash có thể **tạo duplicate**. Trong hệ thống at-least-once, ưu tiên **không mất dữ liệu + idempotent business effect**. Với Spring AMQP có `RepublishMessageRecovererWithConfirms` để chờ confirm khi republish; vẫn cần xử lý mandatory returned messages và correct routing.

**Không để retry loop xảy ra qua DLX bằng cách thiếu hiểu biết**: nếu policy auto dead-letter ở mỗi failure mà không có budget, message vẫn có thể chạy vòng vô hạn qua nhiều queues dù `redeliver` trong một queue nhìn có vẻ thấp.

## 10. Java Client 5.x: xử lý lỗi có điểm dừng trên quorum queue 4.3+

Ví dụ dành cho **RabbitMQ 4.3+** với topology/policy của phần 8 đã provision trước. Consumer dùng manual ACK; lỗi permanent được reject **không requeue** để vào parking, lỗi transient được `basicReject(requeue=true)` để kích hoạt **native delayed retry + tăng failed delivery count**. Đây là **một lựa chọn riêng cho quorum queue 4.3+**, không sao chép sang classic queue rồi tin rằng có delivery limit.

### 10.1. Lớp Java cho canary/diagnostic

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class BoundedQuorumConsumer {
    private static final String QUEUE = "orders.work.q";

    static class PermanentPayloadException
            extends RuntimeException {
        PermanentPayloadException(String message) {
            super(message);
        }
    }

    static class TransientDownstreamException
            extends RuntimeException {
        TransientDownstreamException(String message) {
            super(message);
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }

    // DEMO: thay bằng durable idempotent DB transaction ở production.
    static void applyOnce(String eventId, byte[] bytes) {
        String body = new String(bytes, StandardCharsets.UTF_8);
        if ("POISON".equals(body)) {
            throw new PermanentPayloadException(
                "Cannot parse/validate event");
        }
        if ("DB_DOWN".equals(body)) {
            throw new TransientDownstreamException(
                "Database temporarily unavailable");
        }

        // Mô phỏng success, KHÔNG có DB COMMIT thật ở lab này.
        System.out.println("DEMO processed eventId=" + eventId);
    }

    static String diagnostic(Delivery delivery) {
        Map<String, Object> h =
            delivery.getProperties().getHeaders();
        Object failures =
            h == null ? null : h.get("x-delivery-count");
        Object acquired =
            h == null ? null : h.get("x-acquired-count");
        return "redeliver=" + delivery.getEnvelope().isRedeliver()
            + " failedCount=" + failures
            + " acquiredCount=" + acquired;
    }

    public static void main(String[] args) throws Exception {
        String uri = required("RMQ_LAB_AMQP_URI");
        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        f.setConnectionTimeout(5_000);
        f.setAutomaticRecoveryEnabled(false);
        if (uri.startsWith("amqps://")) {
            f.enableHostnameVerification();
        }

        try (Connection connection =
                 f.newConnection("bounded-quorum-consumer");
             Channel ch = connection.createChannel()) {

            ch.queueDeclarePassive(QUEUE);
            ch.basicQos(20);

            DeliverCallback callback = (tag, delivery) -> {
                long deliveryTag =
                    delivery.getEnvelope().getDeliveryTag();
                String eventId =
                    delivery.getProperties().getMessageId();

                try {
                    if (eventId == null || eventId.isBlank()) {
                        throw new PermanentPayloadException(
                            "Missing eventId");
                    }
                    applyOnce(eventId, delivery.getBody());
                    // Production: applyOnce đã COMMIT trước khi ACK.
                    ch.basicAck(deliveryTag, false);
                } catch (PermanentPayloadException e) {
                    // DLX/parking đã được kiểm tra ở preflight.
                    System.err.println(
                        "PARK eventId=" + eventId + " "
                            + diagnostic(delivery));
                    ch.basicReject(deliveryTag, false);
                } catch (TransientDownstreamException e) {
                    // QQ 4.3+ + policy native delayed retry:
                    // reject(requeue=true) TĂNG failed count.
                    // KHÔNG thay bằng nack(requeue=true) nếu
                    // dựa vào delivery-limit để dừng poison.
                    System.err.println(
                        "RETRY eventId=" + eventId + " "
                            + diagnostic(delivery));
                    ch.basicReject(deliveryTag, true);
                } catch (RuntimeException e) {
                    // Lỗi chưa phân loại: giữ an toàn ở parking.
                    // Không nuốt lỗi rồi ACK "thành công".
                    System.err.println(
                        "UNEXPECTED -> PARK eventId=" + eventId);
                    ch.basicReject(deliveryTag, false);
                }
            };

            ch.basicConsume(
                QUEUE, false, callback, tag -> {});

            // Chỉ giữ consumer lab trong 60 giây.
            TimeUnit.SECONDS.sleep(60);
        }
    }
}
~~~

**Giải thích:**

- `basicConsume(..., false, ...)` nghĩa là **manual acknowledgement**.
- `basicQos(20)` giới hạn in-flight unacked, tránh một consumer lab giữ hàng nghìn messages lúc crash.
- `basicAck` chỉ gọi sau khi `applyOnce` xử lý thành công; trong production phải thay stub bằng transaction thật.
- `basicReject(tag,true)` làm failed count tăng ở quorum 4.3+, kết hợp delayed retry để không redeliver ngay.
- `basicReject(tag,false)` chỉ an toàn **khi DLX/parking đã được xác minh**. Nếu không có DLX, message có thể bị loại khỏi main queue mà không được lưu.
- Không gọi ACK/reject lần hai trên cùng delivery tag, và không ACK từ một channel khác.
- `setAutomaticRecoveryEnabled(false)` chỉ dành cho lab để phiên thử dễ kiểm soát; production cần chiến lược reconnect, idempotency và lifecycle rõ.

**Không suy đoán số lần retry chỉ từ `redeliver=true`.** Header `x-delivery-count`/`x-acquired-count` có thể vắng tùy queue type, lần delivery và broker version. Đây là các tín hiệu debug, còn quyết định dừng dựa vào **broker policy đã kiểm chứng + trạng thái nghiệp vụ**.

### 10.2. Producer tạo ba trường hợp kiểm thử

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class RequeueLoopLabPublisher {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RMQ_LAB_AMQP_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing lab AMQP URI");
        }

        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        if (uri.startsWith("amqps://")) {
            f.enableHostnameVerification();
        }
        try (Connection connection =
                 f.newConnection("requeue-loop-lab-producer");
             Channel ch = connection.createChannel()) {
            AtomicInteger returns = new AtomicInteger();
            ch.confirmSelect();
            ch.addReturnListener(message -> returns.incrementAndGet());

            for (String body : new String[]{
                    "OK", "DB_DOWN", "POISON"}) {
                String eventId = UUID.randomUUID().toString();
                AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .correlationId(eventId)
                        .contentType("text/plain")
                        .deliveryMode(2)
                        .build();

                ch.basicPublish(
                    "orders.work.x",
                    "orders.work",
                    true, properties,
                    body.getBytes(StandardCharsets.UTF_8));
                System.out.printf(
                    "published %s eventId=%s%n", body, eventId);
            }

            ch.waitForConfirmsOrDie(10_000);
            if (returns.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable test messages: " + returns.get());
            }
        }
    }
}
~~~

Điều kiện lab: exchange `orders.work.x` direct đã bind queue `orders.work.q` với key `orders.work`. Nếu topology dùng topic/fanout hoặc binding key khác, điều chỉnh cùng preflight; **đừng tạo một exchange default bypass routing thật rồi tuyên bố kiểm thử đúng**. `mandatory=true` + returns giúp phát hiện message unroutable dù broker confirm ACK.

### 10.3. Kỳ vọng khi test

| Body | Consumer xử lý | Message outcome |
| --- | --- | --- |
| `OK` | Stub thành công, ACK | Ra khỏi work queue |
| `DB_DOWN` | Lỗi transient; reject+requeue native delay | Sau các failed deliveries vượt limit sẽ đi **parking** nếu DLX đúng |
| `POISON` | Lỗi permanent | Reject không requeue, **parking ngay** nếu DLX đúng |

Đừng chọn `delivery-limit=5` rồi khẳng định chính xác phải có **6 deliveries** trong mọi broker release/điều kiện. Quan sát actual failed count và queue outcome vì ngưỡng được đánh giá khi message quay lại và có thể tương tác với channel failures. Dữ liệu lab có messageIds duy nhất để đối soát.

### 10.4. Kiểm tra parking queue không phá dữ liệu

~~~bash
rabbitmqctl list_queues -p /orders-lab \
  name type messages_ready messages_unacknowledged consumers
~~~

**Không dùng `rabbitmqctl purge_queue` hoặc UI Get Messages mặc định với auto ACK** trên parking queue chứa sự kiện cần điều tra. Dùng dashboard, một **dedicated diagnostic consumer** với manual ACK/khả năng requeue hoặc export metadata có kiểm soát. Nếu phải replay, giữ eventId gốc, ghi retry reason và xác minh downstream idempotent.

## 11. Spring AMQP: chấm dứt requeue mặc định và tránh mất message

Spring AMQP nhận một listener exception và quyết định ACK/reject/requeue theo container factory, advice chain, error handler. Nếu **`defaultRequeueRejected=true`**, listener lỗi có thể được broker giao lại không ngừng.

### 11.1. Cấu hình cơ bản có DLX đã provision

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 2
        max-concurrency: 4
        default-requeue-rejected: false
~~~

Điều này có nghĩa:

- Spring container `AUTO`: listener return thành công thì **container ACK**, không phải AMQP protocol auto ACK.
- Khi listener ném exception chưa được xử lý, `default-requeue-rejected=false` dẫn đến **reject không requeue**; khi DLX đúng, message được gửi đến parking.
- **Nếu không có DLX**, reject không requeue có thể **drop message**: phải provision/test parking trước khi áp cấu hình.
- Với lỗi transient cần retry, cấu hình một **bounded RetryOperationsInterceptor** hoặc dùng broker-native delayed retry theo version/semantics. Nếu không, mọi DB timeout đều đi parking ngay.
- Prefetch/concurrency là một phần performance policy; tăng vô hạn sẽ làm nhiều unacked bị requeue cùng lúc khi pod crash.

### 11.2. Phân biệt exception của ứng dụng

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.stereotype.Component;

@Component
public final class OrdersWorkListener {
    private final OrdersWorkService service;

    public OrdersWorkListener(OrdersWorkService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work.q")
    public void handle(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid event: missing eventId");
        }
        // service là Spring bean KHÁC; DB transaction phải
        // commit trước khi service.applyOnce return.
        service.applyOnce(eventId, message.getBody());
        // Spring AUTO ACK sau listener success.
    }
}
~~~

~~~java
public interface OrdersWorkService {
    /**
     * Commit một transaction bền vững và idempotent:
     * unique eventId + business side effect, không dùng Set trong RAM.
     * Throw exception cho lỗi transient; không ACK trước COMMIT.
     */
    void applyOnce(String eventId, byte[] body);
}
~~~

Nếu `service.applyOnce` ném lỗi DB transient, Spring container sẽ xử lý qua retry advice (nếu cấu hình) hoặc reject/DLX theo `default-requeue-rejected`. Nếu consumer code bắt `Exception` rồi **return bình thường**, Spring AUTO **ACK message lỗi**: đây là **data-loss bug**, dù biểu đồ redelivery giảm. Không nuốt exception trừ khi đã có durable terminal outcome được phê duyệt.

### 11.3. Lỗi không thể deserialize có thể xảy ra trước listener

Một số lỗi JSON/message converter xảy ra **trước khi method `@RabbitListener` được gọi**. Spring AMQP có `ConditionalRejectingErrorHandler` mặc định nhận diện các fatal conversion/argument failures và reject không requeue. Khi thấy message vào DLQ mà business handler không log gì:

1. Xem container error handler logs, không chỉ service logs.
2. Kiểm tra content-type, content-encoding, JSON mapper và type metadata.
3. Đối soát message ở parking; tránh “fix” bằng `defaultRequeueRejected=true` gây poison loop.
4. Xác minh behavior của `x-death`/fatal-message handling theo Spring AMQP version thực tế.

**Không xóa DLQ trước khi hiểu schema/data issue**, và không tự đặt mã lỗi JSON thành retryable.

### 11.4. Spring Retry bounded với recoverer không requeue

Nếu chạy RabbitMQ classic/4.2 hoặc muốn retry rất ngắn trong process, dùng **bounded retry advice**. Ví dụ cấu hình Spring AMQP với listener container factory riêng:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BoundedConsumerConfiguration {
    @Bean
    public SimpleRabbitListenerContainerFactory boundedOrdersFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(50);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setDefaultRequeueRejected(false);

        // Hai lần retry sau lần thử đầu: bounded, không lặp vô hạn.
        // Dùng cho công việc ngắn; không giữ unacked nhiều phút.
        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                .maxRetries(2)
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(
                    new RejectAndDontRequeueRecoverer())
                .build());
        return factory;
    }
}
~~~

Chỉ định factory cho listener:

~~~java
@RabbitListener(
    queues = "orders.work.q",
    containerFactory = "boundedOrdersFactory")
public void consume(Message message) {
    orderService.applyOnce(
        message.getMessageProperties().getMessageId(),
        message.getBody());
}
~~~

**Lưu ý về Spring versions/dependencies:** Retry interceptor cần thư viện **Spring Retry** tương thích với Spring AMQP hiện hành; nếu chưa có, dự án phải khai báo dependency theo BOM. Ví dụ trên mô tả `stateless` retry khi **transaction được mở trong service bean riêng**. Nếu một transaction bao ngoài listener và bắt buộc rollback toàn bộ delivery trước lần retry tiếp theo, hãy đánh giá **stateful retry** và stable `messageId` thay vì copy cấu hình stateless.

**Quan trọng:** `RetryInterceptorBuilder.stateless()` có chính sách retry exceptions mặc định; các lỗi permanent có thể cũng được retry nội bộ vài lần trước recoverer. Trong production, cấu hình **retryable exception classifier** để chỉ retry transient failures và reject permanent ngay; tham chiếu `RetryTemplate`/Spring Retry version tương ứng. Ở ví dụ này nó vẫn **bị giới hạn**, không tạo vô hạn, nhưng chưa tối ưu phân loại mọi lỗi.

**Không dùng recoverer mặc định một cách vô thức:** một `MessageRecoverer` xử lý hết exception mà không ném lại có thể làm container **ACK** delivery sau retry exhausted. Nếu yêu cầu DLX broker xử lý, `RejectAndDontRequeueRecoverer` ném `AmqpRejectAndDontRequeueException` để yêu cầu reject không requeue. Nếu dùng `RepublishMessageRecoverer`, cần kiểm tra confirm destination trước khi source được ACK, nếu không có rủi ro mất message giữa hai thao tác.

### 11.5. `AmqpRejectAndDontRequeueException` và `ImmediateRequeueAmqpException`

| Spring exception | Ý nghĩa ứng dụng | Không được suy rằng |
| --- | --- | --- |
| `AmqpRejectAndDontRequeueException` | Yêu cầu container reject mà không requeue, bất kể default policy | Message chắc chắn đã được lưu ở DLQ |
| `ImmediateRequeueAmqpException` | Yêu cầu requeue bất kể default policy | Broker sẽ trì hoãn hoặc tự dừng retry |
| Exception thường từ listener | Container quyết định dựa trên defaultRequeueRejected, retry advice, error handler | Chỉ vì throw exception là broker biết permanent/transient |

Không ném `ImmediateRequeueAmqpException` cho JSON malformed để “thử thêm lần nữa”. Nếu nó luôn xảy ra, mọi consumer đều có thể bắt đúng poison message rồi requeue mãi. Với một dependency outage, việc requeue nhanh hàng nghìn lần/giây cũng không làm database hồi phục nhanh hơn.

### 11.6. Phòng lỗi ACK sai channel/tag

Trong AMQP 0-9-1:

- `deliveryTag` chỉ có ý nghĩa **trên channel** nhận message.
- Không ACK cùng tag **hai lần** và không ACK một delivery trên **channel khác**.
- Nếu asynchronous work được tách khỏi listener, không để Spring AUTO ACK khi task mới được queue vào thread pool nhưng DB chưa commit.
- Với manual ACK và nhiều threads, đảm bảo một cơ chế tuần tự hóa/ownership các thao tác ACK trên cùng channel; không share channel publish tùy tiện giữa threads.
- Khi channel bị đóng sau `PRECONDITION_FAILED`, những message chưa ACK có thể được redeliver. Sửa lỗi double ACK quan trọng hơn tăng delivery limit.

Ví dụ sai:

~~~java
// SAI: listener return sau khi chỉ submit async task;
// Spring AUTO có thể ACK dù task chưa hề commit.
@RabbitListener(queues = "orders.work.q")
public void wrongListener(Message message) {
    executor.submit(() -> orderService.applyOnce(
        message.getMessageProperties().getMessageId(),
        message.getBody()));
}
~~~

Ví dụ đúng ở mức nguyên tắc: listener đồng bộ gọi service `@Transactional` trên **bean khác**, đợi transaction commit thành công rồi mới return để container ACK. Nếu bắt buộc xử lý bất đồng bộ, cần thiết kế **manual ACK lifecycle** và ổn định channel ownership, timeout, idempotency, graceful shutdown; không chỉ đổi sang `@Async`.

## 12. Xử lý consumer timeout, prefetch và “requeue hàng loạt”

### 12.1. Consumer ACK timeout

RabbitMQ có cơ chế **delivery acknowledgement timeout** nhằm phát hiện delivery bị giữ unacked quá lâu. Khi timeout:

1. Broker có thể đóng channel với lỗi `PRECONDITION_FAILED` và thông tin timeout.
2. Những delivery chưa ACK trên channel có thể được requeued.
3. Khi app khởi động lại listener, nó lại nhận các message đó.
4. Nếu handler luôn chậm hơn timeout hoặc bị kẹt DB, chu trình tái diễn.

Đừng “chữa” bằng cách đặt timeout vô hạn khi handler đang mắc kẹt. Kiểm tra:

- Thời gian processing P95/P99, DB lock/transaction time, GC pause và network.
- Consumer prefetch, số lượng unacked.
- Batch size và thời điểm ACK cuối cùng, nhất là khi xử lý theo lô.
- `consumer_timeout` hiệu lực ở broker/queue theo phiên bản, không suy từ client socket timeout.
- Graceful shutdown drain những deliveries đang xử lý và tránh force-close channel ngay sau ACK.

### 12.2. Prefetch quá lớn làm tăng phạm vi redelivery

Giả sử có 5 consumers, mỗi consumer prefetch 500. Khi mọi consumer xử lý chậm rồi cùng restart:

~~~text
Max in-flight unacked (trước mọi limit khác)
  ≈ 5 × 500 = 2.500 deliveries

Khi connections/channels đóng:
  Có thể có tới ~2.500 deliveries bị requeue
  và được giao lại cho các consumers vừa restart.
~~~

Với quorum queues có delivery limit, một số lỗi requeue cả nhóm có thể đẩy nhiều messages tới ngưỡng limit cùng lúc. Đó là lý do **DLX/parking bền vững** và giảm prefetch trước khi thử restart nhiều pods là biện pháp phòng ngừa.

Không suy rằng mọi trường hợp có thể giữ đúng 2.500 unacked (broker limits, số ready, consumer type và QoS semantics làm thay đổi thực tế). Đây là **upper bound minh họa**.

### 12.3. Sửa lỗi ở đâu?

| Tình huống | Sửa |
| --- | --- |
| Handler DB mất 10 phút, ACK timeout 30 phút | Vẫn chạy nhưng rủi ro SLA; cân nhắc tối ưu/ngoài băng |
| Handler treo > timeout | Fix transaction/timeout/circuit breaker, không chỉ tăng broker limit |
| Prefetch 1.000 làm pod OOM | Giảm prefetch, giới hạn concurrency và message size |
| Pod crash ngay sau DB commit | Durable idempotency, ACK sau commit |
| Pod restart rolling deployment | Graceful stop, in-flight drain deadline, idempotency |
| Không rõ consumer nào giữ unacked | CorrelationId/eventId, queue + channel metrics, app traces |

### 12.4. Tránh nhầm consumer timeout với connection heartbeat

| Timeout | Mục đích | Lỗi gây ra |
| --- | --- | --- |
| TCP/AMQP heartbeat timeout | Phát hiện connection không đáp ứng | Channel/connection bị đóng, unacked requeue |
| Consumer acknowledgement timeout | Delivery giữ unacked quá lâu | Channel bị đóng theo timeout policy |
| DB transaction/query timeout | Giới hạn một thao tác DB | Application exception, retry/reject |
| Publisher confirm timeout | Chưa xác định broker accept publish | **UNKNOWN outcome**, có thể duplicate khi retry |

Đừng chỉnh một timeout bất kỳ rồi cho rằng đã chữa được loop. Log message/channel close reason và metric cho biết ranh giới nào đang bị vi phạm.

## 13. Idempotency: vòng redelivery hết nhưng dữ liệu không được phép trùng

Với at-least-once delivery, **một eventId có thể được giao nhiều lần** dù cấu hình retry hoàn hảo. Để không tạo order, thanh toán hoặc email trùng, consumer cần durable idempotency.

### 13.1. Thiết kế transaction đơn giản với PostgreSQL

~~~sql
CREATE TABLE processed_order_events (
    event_id VARCHAR(128) PRIMARY KEY,
    order_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Pseudocode giao dịch:

~~~text
BEGIN TRANSACTION
  INSERT INTO processed_order_events(event_id, order_id)
  VALUES (?, ?)
  ON CONFLICT (event_id) DO NOTHING

  IF insert_count == 1:
      apply_business_effect_atomically()
  ELSE:
      return_ALREADY_PROCESSED_without_side_effect()
COMMIT

// Chỉ sau commit thành công, consumer mới ACK.
~~~

Với business effect nằm ngoài DB (HTTP API, gửi email), unique constraint DB chưa đủ nếu side effect không cùng transaction. Cần thêm **outbox/inbox** hoặc provider idempotency key, hợp đồng retry nhất quán, và đối soát outcome. Không tuyên bố exactly-once end-to-end chỉ vì có unique index ở một bảng.

### 13.2. Ghi nhận trạng thái theo eventId, không theo số deliveries

~~~text
published_confirmed:
  evt-1, evt-2, evt-3

broker_deliveries:
  evt-1 (1 lần), evt-2 (5 lần), evt-3 (12 lần)

business_committed:
  evt-1, evt-2

parking:
  evt-3 (schema incompatible)
~~~

Số deliveries = 18 nhưng số unique event IDs = 3; số business completions = 2. Báo cáo đúng là “2 thành công, 1 đang parking”, **không** phải 18 events đã xử lý.

### 13.3. Khi nào message ở DLQ được replay?

Một runbook replay an toàn:

1. Chủ sở hữu xác nhận **nguyên nhân đã được sửa** (schema converter, DB recovery, permission).
2. Lấy snapshot danh sách eventIds, errors và độ tuổi, lọc những event đã commit.
3. Thử **canary replay nhỏ** trong staging hoặc production synthetic đã được phép.
4. Replay theo batch/rate limiter, giữ eventId gốc và schema version; không đưa đột ngột hàng triệu messages về main.
5. Dùng publisher confirms và mandatory returns khi republish; chỉ ACK/xóa source DLQ sau khi target được xác nhận theo chiến lược at-least-once.
6. Kiểm tra business completion/duplicate effects và DLQ quay lại; dừng nếu lỗi tái phát.
7. Lưu audit quyết định replay, thời điểm và các terminal failures chưa thể phục hồi.

## 14. Ma trận kiểm thử để chứng minh vòng lặp đã dừng

Không kiểm tra chỉ bằng một message `OK`. Một hệ thống đã “sửa” loop có thể vẫn âm thầm mất poison message, hoặc retry một lỗi transient vô hạn khi dependency lâu hồi phục.

| ID | Kịch bản | Cách thực hiện trên lab/staging | Kết quả PASS |
| --- | --- | --- | --- |
| R01 | Happy path | Publish valid eventId | Một durable business commit, ACK sau commit |
| R02 | JSON malformed | Publish body không parse được | Parking có eventId/reason, không requeue nóng |
| R03 | Missing messageId | Publish thiếu stable ID | Reject không requeue vào parking; log rõ |
| R04 | Schema version mới | Consumer cũ nhận event không hỗ trợ | Parking và alert tương thích schema |
| R05 | DB timeout 2 giây | Inject transient failure ngắn | Bounded retry, cuối cùng commit, không hot loop |
| R06 | DB down 30 phút | Inject dependency outage trong lab | Backoff/circuit-breaker, no overload, backlog bền vững |
| R07 | HTTP 429 | Downstream rate limit | Retry có delay, không spam mỗi mili-giây |
| R08 | RabbitMQ 4.3 QQ NACK requeue | Cố tình `basicNack(...,true)` | `x-acquired-count` tăng, không giả định limit dừng |
| R09 | RabbitMQ 4.3 QQ reject requeue | Cố tình `basicReject(tag,true)` | `x-delivery-count` tăng, hết limit → parking |
| R10 | RabbitMQ 4.2 QQ NACK requeue | Chạy riêng cluster/version thích hợp | Nắm khác biệt trước/4.3 về delivery count |
| R11 | QQ no DLX | Negative lab only, reject không requeue | Phát hiện nguy cơ data drop; production gate FAIL |
| R12 | Quorum delayed retry | Policy `all`, min/max delay có hiệu lực | Retry có khoảng cách, không liên tục ngay |
| R13 | Retry TTL+DLX loop | Bơm poison trên topology cũ | Attempt budget dừng ở parking, không đi vòng mãi |
| R14 | DLX route bị sai | Bỏ binding **chỉ trong lab** | Detect delivery failure/missing target, không báo data safe |
| R15 | At-least-once DLX target down | Tạm vô hiệu target trong staging | Source giữ pending theo guarantee, cảnh báo disk/flow |
| R16 | Crash consumer trước ACK | Kill worker sau khi nhận | Broker redeliver, không mất event |
| R17 | Crash consumer sau DB commit trước ACK | Inject failure ở ranh giới ACK | Redelivery duplicate, **không** nhân đôi side effect |
| R18 | Unknown delivery tag | ACK sai channel/double ACK trong lab | Có channel error, log nguyên nhân, không loop không rõ |
| R19 | Consumer ACK timeout | Handler cố tình quá timeout | Channel close/requeue được phát hiện; runbook xử lý |
| R20 | Prefetch 500 và pod restart | Tạo nhiều unacked rồi restart lab pod | Bulk redelivery có thể quan sát, không silent loss |
| R21 | Spring default requeue true | Listener ném exception vô hạn trong lab | Test phát hiện hot loop, không pass vì queue depth thấp |
| R22 | Spring bounded retry | Advice retry N lần, recoverer reject | Số lần xử lý có trần, DLQ nhận exhausted |
| R23 | Spring deserialize trước listener | Content-type/schema lỗi | Error handler chặn poison, không requeue nóng |
| R24 | Multiple consumers same queue | Một poison event, vài healthy events | Poison không starvation dài hạn của healthy events |
| R25 | Drain sau dependency phục hồi | Producer vẫn gửi, consumer đã khỏe | `μ_success>λ`, deadline đạt theo business IDs |
| R26 | DLQ replay an toàn | Replay 10 events từ parking | Confirm + idempotency + audit, không duplicate effects |
| R27 | Broker disk alarm | Threshold cô lập trong staging | Publisher block/alerts rõ, không hạ alarm để che lỗi |
| R28 | Quorum mất một member | Failover trong cluster staging ba nodes | Redelivery/ACK khôi phục, không thiếu confirmed IDs |

**Tiêu chí nghiệm thu chung:**

1. Vòng requeue **không tiếp tục vô hạn** với poison message.
2. Lỗi transient có **delay và budget**, không biến thành vài nghìn attempts/giây.
3. Các event không thể xử lý được lưu đúng **parking/DLQ bền vững** với eventId/reason.
4. Không có message bị drop do thiếu DLX, overflow/TTL hoặc delivery-limit không được giám sát.
5. Lượt redelivery/duplicate có thể xảy ra nhưng **một eventId chỉ tạo một business effect**.
6. RabbitMQ resources ổn định, không còn disk/memory alarms bất thường.
7. Queue drain đạt deadline sau recovery, kể cả khi traffic mới tiếp tục tới.

### 14.1. Không giả lập quorum HA bằng vài containers độc lập

Ba RabbitMQ containers đứng riêng **không tự thành cluster**. Với test quorum replication/leader failure phải join cluster thật, mỗi node có data volume riêng, kiểm tra `cluster_status` và `quorum_status` trước test.

Không chạy fault injection, purge queue hoặc thay binding DLX trên production. Dùng vhost, exchange và queue **dành riêng cho lab**, synthetic IDs và max message count/time để không làm đầy shared broker.

## 15. Bài thực hành có thể tự kiểm tra

### Lab A — Nhận biết hot loop trong vài giây

1. Tạo queue `orders.work.q` **chỉ trong lab** và một consumer cố tình `basicNack(tag,false,true)` cho payload `POISON`.
2. Publish một persistent event với eventId cố định và bật publisher confirms.
3. Quan sát `redeliver_rate`, `messages_ready`, `unacked`, CPU/log lines và số business commits.
4. Chứng minh rằng **queue depth không tăng** dù redelivery rate có thể cao.
5. Dừng test ở time/message budget đã đặt; không để loop nóng kéo dài vô hạn chỉ để ghi số liệu.

**Đạt:** giải thích được vì sao deliver throughput cao **không** là business throughput, và vì sao cần phân loại lỗi/điểm dừng.

### Lab B — So sánh `basic.nack` và `basic.reject` ở RabbitMQ 4.3

1. Provision quorum queue ba members và parking DLX; policy `delivery-limit=5` cùng native delayed retry.
2. Chạy message A bị `basicNack(tag,false,true)` lặp lại theo số lượt hữu hạn, ghi headers.
3. Chạy message B bị `basicReject(tag,true)`; ghi `x-delivery-count`/`x-acquired-count`.
4. So sánh: ở 4.3+, NACK không làm failed count tăng, còn reject có.
5. Xác nhận B đi parking khi vượt limit; A vẫn cần budget nếu chỉ NACK.
6. Lặp lại trên một cluster **4.2 staging riêng** nếu hệ thống đang nâng cấp và xác minh khác biệt version.

**Đạt:** không ghi policy `delivery-limit` là “tự xử lý mọi loại requeue”, diễn giải đúng semantics theo release.

### Lab C — Spring AMQP dùng exception classification

1. Viết listener nhận event JSON; bật manual/`AUTO` container ACK sau commit đúng.
2. Tạo payload `POISON` không hợp lệ để kiểm tra `AmqpRejectAndDontRequeueException` và DLQ.
3. Tạo DB timeout trong 5 giây và cấu hình retry advice bounded; kiểm tra số attempts và backoff.
4. Tạo DB timeout kéo dài qua retry budget; xác nhận event được giữ ở parking, không ACK giả.
5. Xem logs `ConditionalRejectingErrorHandler` cho message conversion failure trước khi vào listener.
6. Replay canary từ parking sau khi sửa, xác minh một business effect.

**Đạt:** test cho thấy **cả** vòng lặp chấm dứt **và** message không bị mất.

### Lab D — Consumer restart và ACK timeout

1. Đặt prefetch 100, dùng một consumer lab xử lý 100 events có event IDs.
2. Kill consumer trong lúc có unacked; quan sát delivery redeliver sau reconnect.
3. Thiết kế injection để DB commit một event nhưng ACK chưa gửi, xác minh idempotency sau redelivery.
4. Tạo một handler bị chặn quá `consumer_timeout` (chỉ trên lab), kiểm tra broker channel error và subsequent redelivery.
5. Giảm prefetch, sửa timeout/transaction processing và lặp test.

**Đạt:** nhận biết requeue do **consumer crash/timeout**, không quy tất cả lỗi cho poison message hoặc exchange routing.

### Lab E — DLX cycle và bounded retry

1. Tạo source queue, retry TTL queue và parking queue **trong lab**.
2. Publish một event tạm lỗi, cho nó đi qua main → retry TTL → main.
3. Đếm attempt theo eventId/ledger, dừng tại ngưỡng đã quy định.
4. Sau khi hết budget, đảm bảo event chỉ đến parking, không có DLX cycle tiếp.
5. Cố tình tạo missing DLX binding trong một test khác để phát hiện nguy cơ message drop.

**Đạt:** có **bằng chứng terminal outcome** và quy trình phục hồi safe replay, không chỉ biểu đồ ready xuống 0.

### Lab F — Recovery SLO và đối soát

1. Trong giai đoạn consumer paused, tích lũy 80.000 synthetic events vào queue theo nguồn có outbox.
2. Khôi phục consumer có khả năng commit 900 eventId/s, giữ ingress mới 400/s.
3. Tính `T_drain≈160s`; đo actual ready/unacked, DB commit rate, oldest age.
4. Nếu actual sai lệch, tìm retry/DB saturation/DLX và điều chỉnh `μ_success` thực.
5. Sau cutoff, đối soát tập confirmed eventIds với completed/pending/terminal outcomes.

**Đạt:** deadline và integrity đều đạt, không tăng duplicate side effects.

## 16. Những chẩn đoán sai thường gặp

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “`messages_ready=0` tức queue đã xử lý xong” | Có thể còn unacked hoặc đã chuyển DLX | Theo dõi ready + unacked + business outcomes |
| “Redelivery tăng đồng nghĩa broker bị lỗi” | Consumer error/restart/ACK timeout thường là nguyên nhân | Nối client logs, broker metrics và DB traces |
| “Retry ngay giúp khắc phục DB outage” | Gửi liên tục vào dependency down làm quá tải | Circuit breaker + delayed/bounded retry |
| “RabbitMQ 4.x có default limit 20 nên không thể loop” | 4.3 NACK requeue không tăng failed count | Phân biệt nack/reject và policy theo release |
| “`x-death` là số lần consumer thử” | Chỉ liên quan dead-letter history | Retry ledger/x-delivery-count phù hợp |
| “`redeliver=false` là business event mới” | Republish có thể tạo delivery mới cùng eventId | Idempotency theo eventId |
| “Chuyển `requeue=false` là an toàn” | Nếu DLX không có, message có thể bị drop | Provision/test DLX + parking trước |
| “`@RabbitListener` bắt exception là đủ” | Spring default có thể requeue, converter có thể fail trước handler | Kiểm tra factory/advice/error handler |
| “Consumer `AUTO` trong Spring là protocol auto ACK” | Spring AUTO ACK sau listener success | Phân biệt với `AcknowledgeMode.NONE` |
| “Cứ tăng `delivery-limit` lên vô hạn” | Che poison loop, hao tài nguyên | Giữ limit + DLX + bounded retries |
| “Thêm consumers thì retry loop sẽ hết” | Tất cả có thể tiếp tục requeue cùng poison | Phân loại lỗi, circuit breaker, isolate |
| “Giảm prefetch sẽ tự sửa data lỗi” | Chỉ giảm in-flight và blast radius | Sửa schema/DB, dùng parking |
| “Đã có DB row thì không cần idempotency” | Redelivery có thể gọi lại side effect | Durable unique key + transactional apply |
| “Đọc một message từ DLQ rồi auto ACK để debug là vô hại” | Có thể làm mất evidence | Manual ACK và quy trình audit/replay |
| “DLQ tăng là đã giải quyết xong lỗi” | Message vẫn chưa được xử lý nghiệp vụ | Owner, remediation, replay/terminal status |
| “Cứ restart RabbitMQ là hết redelivery” | Client bug/DB outage vẫn còn | Sửa root cause, tránh restart không cần thiết |

## 17. Checklist ngắn để vận hành không tái phát

- [ ] Người vận hành biết broker **version** và queue **type** đang bị lỗi.
- [ ] Queue có owner, publisher/consumer names, retry/DLX map và on-call rõ ràng.
- [ ] Producers gửi persistent messages và theo dõi publisher confirms/mandatory returns khi yêu cầu data safety.
- [ ] Consumers ACK **sau commit**, idempotent theo eventId; không dùng protocol auto ACK để che lỗi.
- [ ] Permanent errors đi parking và không retry nóng.
- [ ] Transient errors có backoff, bounded attempts, circuit breaker và stop condition.
- [ ] Với QQ 4.3+, có kiểm thử riêng sự khác nhau của `basic.reject` và `basic.nack` khi tính delivery limit.
- [ ] Delivery limit không bị tắt thiếu lý do; DLX target được provision, đúng binding, đủ capacity.
- [ ] Nếu yêu cầu at-least-once DLX, `dead-letter-strategy`/`overflow` đúng version và có reserve cho pending.
- [ ] Không có retry TTL/DLX cycle không giới hạn; mọi eventId có terminal outcome.
- [ ] Prefetch và consumer timeout hợp với processing duration, tránh bulk requeue khi restart.
- [ ] Dashboard có redelivery/ACK/ready/unacked, app business commit, DLQ, disk/memory alarms.
- [ ] Có runbook pause/restore consumers và replay parking an toàn với rate limit.
- [ ] Có test poison/DB outage/ACK lost/failover trong staging và đối soát confirmed IDs.

## 18. Câu hỏi tự đánh giá

1. RabbitMQ requeue có nhất thiết đưa message xuống cuối queue và chờ một khoảng thời gian không?
2. Vì sao một queue có 100 messages có thể tạo 5.000 redeliveries/phút nhưng không có business commit?
3. `redeliver=true` chứng minh điều gì và không chứng minh điều gì?
4. Khi consumer mất channel với 100 unacked deliveries, broker sẽ làm gì?
5. `basicAck` khác `basicNack(requeue=true)` và `basicReject(requeue=false)` như thế nào?
6. Vì sao `basicReject(requeue=false)` có nguy cơ mất message nếu DLX/parking sai?
7. Ở RabbitMQ 4.3+, `basic.nack(requeue=true)` và `basic.reject(requeue=true)` khác nhau thế nào về `x-delivery-count`?
8. Vì sao `delivery-limit=20` không phải bảo đảm tất cả requeue loops tự dừng?
9. `x-death` có đếm từng lần NACK requeue trong cùng queue không?
10. `x-acquired-count` hữu ích cho diagnostic khi nào?
11. Vì sao RabbitMQ 4.2 và 4.3 phải được kiểm thử khác nhau nếu consumer dùng NACK requeue?
12. Một poison JSON luôn lỗi parse; nên delayed retry hay chuyển parking ngay?
13. Khi database mất kết nối 30 phút, requeue ngay hàng nghìn lần/giây có giúp phục hồi không?
14. `dead-letter-strategy=at-least-once` cần chú ý `overflow` và pending dead-letter disk như thế nào?
15. Làm sao thiết kế TTL+DLX retry không tạo vòng lặp vĩnh viễn?
16. Vì sao counter trong biến Java cục bộ không dùng để đếm attempts xuyên redelivery?
17. Consumer DB commit thành công nhưng mất ACK; khi nhận lại cùng eventId phải làm gì?
18. Vì sao `messages_ready=0` và redelivery rate giảm chưa đủ kết luận xử lý nghiệp vụ thành công?
19. Spring `AcknowledgeMode.AUTO` khác protocol autoAck như thế nào?
20. Vì sao Spring listener error handler có thể xử lý message trước khi code `@RabbitListener` chạy?
21. Vì sao một `MessageRecoverer` nuốt hết exception có thể khiến message được ACK mà không đi DLX?
22. Khi gặp `unknown delivery tag`, cần kiểm tra hai lỗi programming nào?
23. Nếu prefetch=500 và 5 consumers cùng crash, tại sao số unacked requeue có thể lên đến khoảng 2.500?
24. Công thức nào ước tính drain time khi vẫn có producer traffic mới?
25. Khi replay từ DLQ, tại sao phải giữ eventId và đợi destination publisher confirm?

## 19. Tài liệu tham khảo chính thức

Các nội dung có khác biệt theo phiên bản nên kiểm tra tài liệu tương ứng với RabbitMQ và Spring AMQP **đang chạy**, không chỉ dựa vào blog cũ:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK/reject, requeue, redelivery flag, channel ownership, redelivery loop và prefetch.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, khác biệt với `basic.reject` và cơ chế đếm failed delivery trên quorum queue.
- [RabbitMQ 4.3 — Quorum Queues](https://www.rabbitmq.com/docs/4.3/quorum-queues): `x-delivery-count`, `x-acquired-count`, `delivery-limit`, native delayed retry, nack/reject semantics và poison message handling.
- [RabbitMQ — Quorum Queues (current)](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, failure behavior, dead-letter strategy, delayed retry và policy.
- [RabbitMQ 4.2 — Quorum Queues](https://www.rabbitmq.com/docs/4.2/quorum-queues): đối chiếu khác biệt delivery-limit trước 4.3.
- [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): native delayed retries, phân loại failed deliveries và unlimited explicit returns.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject không requeue, TTL/overflow/delivery-limit, `x-death` và dead-letter cycle.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): TTL semantics và giới hạn dùng TTL retry queues.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): delivery limit và các giới hạn resource.
- [RabbitMQ — Delivery Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers#delivery-acknowledgement-timeout): consumer acknowledgement timeout và tác động lên channel/unacked.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycle, pending ACK, protocol errors và redelivery.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `queue_delivery_metrics`, `rabbitmq_detailed_queue_messages_redelivered_total`, ACK/ready/unacked counters.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): các phép đo queue/node, ready/unacked, application health.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms, publisher block và bảo vệ broker.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk watermark và headroom.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): idempotency, unconfirmed outcomes, consumer reconnect và at-least-once delivery.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicConsume`, confirms, `basicAck`/`basicReject`, connection recovery.
- [Spring AMQP — Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, Spring Retry stateful/stateless, recoverers.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, message conversion errors và fatal exceptions.
- [Spring AMQP — Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container, ACK modes, prefetch, concurrency, transactions.
- [Spring Retry — Reference](https://docs.spring.io/spring-retry/reference/): retry budget, backoff, classifiers và recovery.

> **Ghi nhớ:** Khi redelivery tăng, tìm nguyên nhân từ **consumer exception/ACK lifecycle + RabbitMQ queue type/version + retry/DLX topology**, không chỉ tăng delivery limit. Với **RabbitMQ 4.3+**, `basic.nack(requeue=true)` không làm tăng `x-delivery-count`, nên có thể tạo vòng lặp vô hạn mặc dù `delivery-limit=20`; `basic.reject(requeue=true)` được tính là failed delivery. Giải pháp bền vững là **phân loại permanent/transient, delayed/bounded retry, parking an toàn, ACK sau durable commit, idempotency và đối soát eventId**. Khi xử lý sự cố, giữ nguyên dữ liệu và kiểm tra cả broker lẫn business outcomes trước khi tuyên bố hoàn tất.
