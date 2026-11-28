# Đo tuổi thông điệp và độ trễ nghiệp vụ đầu cuối

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tuổi message** (*message age*), **thời gian chờ trong queue**, **thời gian xử lý consumer**, **độ trễ publish/confirm** và **độ trễ nghiệp vụ đầu cuối** (*end-to-end business latency*).
2. Xây dựng hợp đồng timestamp nhất quán từ lúc một sự kiện nghiệp vụ phát sinh, qua producer, RabbitMQ, retry/DLX, consumer cho đến khi **commit thành công**.
3. Hiểu những gì RabbitMQ tự đo được, những gì **không suy ra được** từ queue depth và giới hạn của `head_message_timestamp`.
4. Ghi metrics độ trễ bằng **Micrometer Timer/histogram** từ Java/Spring AMQP, đồng thời dùng RabbitMQ Prometheus exporter để quan sát backlog, ready/unacked và tốc độ xử lý.
5. Tính P50/P95/P99, tỷ lệ hoàn tất trong ngưỡng SLO và cảnh báo message bị mắc kẹt mà không nhầm publisher confirm với nghiệp vụ đã hoàn tất.
6. Xử lý đồng hồ lệch, timestamp bị thiếu, đơn vị giây/mili-giây, retry, redelivery, dead-lettering và stream replay.
7. Thiết kế bài integration test đo thời gian có timeout hữu hạn, trace theo event ID, khoanh vùng nghẽn và ngăn metric cardinality tăng không kiểm soát.

Bài học thuộc chương **Quan sát hệ thống** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Trong hệ thống messaging bất đồng bộ bằng RabbitMQ, exchange/queue/binding/routing cùng Java hoặc Spring AMQP đưa message đi qua nhiều service; publisher confirms, consumer acknowledgement, retry, DLX, quorum queue, điều tiết tải và vận hành cluster ảnh hưởng đáng kể đến **khoảng thời gian người dùng thực sự chờ kết quả**. Một hệ thống có queue depth bằng 0 **vẫn có thể xử lý chậm**; ngược lại một queue chứa nhiều message chưa chắc vi phạm SLA nếu hệ thống cố ý xử lý theo batch.

> **Thông điệp chính:** Số lượng message và tốc độ publish/consume nói về **áp lực của broker**. Tuổi message nói về **độ cũ** của một phần dữ liệu; độ trễ nghiệp vụ đầu cuối đo từ **thời điểm nghiệp vụ được xác lập** đến **khi tác dụng nghiệp vụ đã commit**, không phải từ lúc RabbitMQ nhận message đến khi publisher nhận ACK.

## 1. Đặt các timestamp trên cùng một trục thời gian

Ví dụ hệ thống bán hàng: Orders ghi đơn hàng, phát sự kiện `OrderCreated`, Inventory cập nhật tồn kho và sau đó ACK message.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Orders DB + Outbox
    participant P as Publisher
    participant Q as RabbitMQ queue
    participant C as Inventory consumer
    participant D as Inventory DB
    U->>O: Tạo đơn hàng
    O->>O: Commit order + event (t0)
    O->>P: Outbox worker nhận event
    P->>Q: Publish start (t1)
    Q-->>P: Publisher confirm (t2)
    Note over Q: Chờ delivery; retry/DLX nếu có
    Q->>C: Deliver (t3)
    C->>D: Xử lý + commit (t4)
    D-->>C: Commit success
    C-->>Q: Consumer ACK (t5)
~~~

**Quy ước đo** cho bài này:

| Mốc | Thời điểm | Đo ở đâu? | Ý nghĩa |
| --- | --- | --- | --- |
| `t0` | Sự kiện nghiệp vụ được commit vào DB/outbox | Orders | Bắt đầu **business E2E** |
| `t1` | Producer gọi publish | Producer | Bắt đầu đo quá trình gửi |
| `t2` | Producer nhận publisher confirm | Producer | Broker xác nhận publish theo semantics queue |
| `t3` | Consumer nhận delivery | Inventory | Đo tuổi message ở lúc **được giao** |
| `t4` | Consumer hoàn tất DB commit nghiệp vụ | Inventory | **Kết thúc business E2E** thành công |
| `t5` | Consumer gửi ACK (hoặc container tự ACK sau return) | Consumer/broker | Kết thúc delivery protocol, **không** phải mốc business commit |

Giữa `t1` và `t3` còn có thời điểm message thực sự được enqueue ở broker. RabbitMQ không tự cung cấp đầy đủ **per-message broker enqueue timestamp** có thể luôn đọc được cho mọi queue/protocol. Đừng gán `t2` (publisher confirm) bằng chính thời điểm enqueue hoặc lấy nó làm bắt đầu hàng đợi nếu không có phép đo bổ sung.

### Các loại độ trễ cần phân biệt

| Metric | Công thức hoặc phương pháp | Đang trả lời câu hỏi nào? |
| --- | --- | --- |
| **Business E2E latency** | `t4 − t0` | Người dùng/hệ thống tiếp theo phải chờ bao lâu để thay đổi có hiệu lực? |
| **Event age at delivery** | `t3 − t0` | Khi đến consumer, sự kiện đã cũ bao nhiêu? |
| **Approx. publish-to-delivery lag** | `t3 − t1` | Từ lúc publisher gửi đến lúc consumer nhận bao lâu? |
| **Publisher confirm latency** | `t2 − t1` | Broker xác nhận publish mất bao lâu? |
| **Consumer processing time** | Đo **`System.nanoTime()`** trước/sau xử lý + DB commit | Handler/DB mất bao lâu? |
| **Queue waiting time thực** | Broker enqueue → consumer delivery | Message nằm chờ ở broker bao lâu? |
| **Queue head age** | Hiện tại − timestamp của message đầu queue, **nếu đo được** | Message ở đầu queue đã có timestamp bao lâu? |
| **Consumer ACK delay** | Sau commit đến broker nhận ACK | Cơ chế delivery kết thúc chậm đến đâu? |

Queue waiting time thực **không** đồng nhất với `t3 − t1`: số này có thể chứa thời gian network, broker routing, xác nhận, ứng dụng nối lại kết nối hoặc retry, và không ghi nhận chính xác thời điểm enqueue.

### Minh họa số liệu

Giả sử các mốc UTC của một event:

| Mốc | Thời điểm | |
| --- | --- | --- |
| `t0` | 12:00:00.000 | Orders commit outbox event |
| `t1` | 12:00:00.120 | Publisher gửi |
| `t2` | 12:00:00.170 | Nhận confirm |
| `t3` | 12:00:03.200 | Consumer nhận delivery |
| `t4` | 12:00:03.480 | Inventory commit |
| `t5` | 12:00:03.500 | Consumer gửi ACK |

Khi đó:

~~~text
Business E2E         = t4 - t0 = 3480 ms
Age at delivery      = t3 - t0 = 3200 ms
Publish-to-delivery  = t3 - t1 = 3080 ms   (không phải pure queue wait)
Publisher confirm    = t2 - t1 =   50 ms
Consumer processing  ≈ t4 - t3 =  280 ms   (nên đo monotonic tại consumer)
~~~

Không lấy `t5 − t0` thay cho `t4 − t0` nếu business SLO đã định nghĩa theo **DB commit**. ACK là tín hiệu cấp giao thức. Với Spring `AcknowledgeMode.AUTO`, container ACK sau khi listener return; không thể lấy HTTP response hoặc RabbitMQ queue depth làm bằng chứng rằng DB transaction đã commit thành công nếu chương trình có bất đồng bộ bên trong listener.

## 2. Tuổi message khác thời gian chờ thực của queue

### 2.1. Định nghĩa theo nghiệp vụ

**Tuổi message tính từ thời điểm nghiệp vụ** tại thời điểm quan sát `T`:

\[
\operatorname{age}_{event}(T) = T - \operatorname{eventOccurredAt}
\]

**Tuổi từ lúc publish**:

\[
\operatorname{age}_{publish}(T) = T - \operatorname{publishedAt}
\]

**Business E2E latency thành công**:

\[
L_{e2e} = \operatorname{businessCommittedAt} - \operatorname{eventOccurredAt}
\]

Các giá trị trên dùng **thời gian thực (wall clock) UTC** vì mốc đầu và cuối có thể nằm trên hai host khác nhau. Không được trừ `System.nanoTime()` giữa hai máy: giá trị monotonic nanos chỉ có ý nghĩa cho khoảng đo **trên cùng tiến trình/máy**.

### 2.2. Không phải tất cả message “cũ” đều có lỗi

Một message được **scheduled** để chạy sau 20 phút có thể đã 19 phút tuổi mà vẫn đúng SLA. Ngược lại một message `OrderCreated` thường phải cập nhật Inventory trong vài giây; 20 giây tuổi là nghiêm trọng.

Vì thế mọi dashboard/cảnh báo tuổi phải xác định:

- **Event type/priority/SLO**: `order.created`, `email.reminder`, `inventory.reconcile` có ngưỡng khác nhau.
- **Ý nghĩa start time**: thời điểm nghiệp vụ commit hay thời điểm message gửi? Không thay đổi định nghĩa giữa chừng.
- **Ý nghĩa end time**: delivery, DB commit, hay đã thông báo khách hàng?
- **Luồng retry/delay**: cố ý giữ event trong retry queue hoặc quorum delayed delivery có tính vào SLA hay có allowance riêng?
- **Stream**: record cũ có thể được replay hợp lệ; mỗi consumer group cần tính **lag theo offset/processing SLA**, không tính oldest retained record như backlog còn xử lý.

### 2.3. So sánh queue depth với queue age

| Quan sát | Diễn giải có thể xảy ra | Điều cần xem thêm |
| --- | --- | --- |
| `messages_ready=50_000`, tuổi đầu queue 200 ms | Traffic burst nhưng consumer bắt kịp | Publish/deliver rate, tăng trưởng trong các phút tiếp |
| `messages_ready=5`, tuổi đầu queue 30 phút | Ít message nhưng bị mắc kẹt | Consumer status, poison message, prefetch, retry |
| `messages_ready=0`, `messages_unacknowledged=10_000` | Consumer giữ nhiều delivery chưa ACK | DB latency, prefetch, stalled handlers, connection |
| `messages_ready=0`, `unacked=0` | Có thể đã xử lý hết **hoặc** message bị drop/expired/unroutable | End-to-end success counter, DLQ, publisher returns |
| Stream retained 10 triệu records | Có thể bình thường theo retention | Offset lag của từng consumer, time-to-process |

**Queue depth là số lượng; age là thời gian.** Không dùng phép chia đơn giản `ready / publish_rate` làm “tuổi message” chính xác: đây chỉ là ước lượng backlog drain time trong điều kiện tốc độ và lịch phục vụ ổn định, không đúng khi retry, burst, priority, poison messages hoặc consumer bị đứng.

## 3. Thiết kế hợp đồng timestamp cho event

### 3.1. Timestamp tối thiểu nên mang theo

Một event đủ quan sát nên có:

~~~json
{
  "eventId": "evt-2026-11-28-0042",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAtUtc": "2026-11-28T05:00:00.000Z",
  "occurredAtEpochMs": 1795842000000,
  "orderId": "ORD-42"
}
~~~

Trong ví dụ, `eventId` dùng để correlate log/trace và deduplicate, **không được dùng làm Prometheus metric label**. `occurredAtUtc` dễ đọc trong JSON, `occurredAtEpochMs` thuận lợi tính hiệu số (mili-giây UTC); nếu có cả hai, phải kiểm tra **khớp nhau**. Trong triển khai thực có thể chỉ chọn một chuẩn timestamp duy nhất, tránh dữ liệu mâu thuẫn.

**Chọn đúng `occurredAt`:** với outbox pattern, event start được chốt cùng giao dịch nghiệp vụ. Nếu publisher retry sau 10 phút, `occurredAt` của event **không được cập nhật thành hiện tại**, vì làm giả độ trễ E2E ngắn đi. Thời điểm từng lần publish là metadata khác.

### 3.2. Những timestamp nên đặt ở đâu?

| Vị trí | Trường | Ai tạo | Có thay khi retry/replay? |
| --- | --- | --- | --- |
| JSON event/outbox | `occurredAtEpochMs` | Producer nghiệp vụ | **Không** |
| AMQP property `timestamp` | Publisher time, độ phân giải giây | Producer (optional) | Có thể giữ hoặc thay theo contract |
| Header `app-published-at-ms` | Thời điểm chuẩn bị lần publish hiện tại | Producer | **Có**, nếu republish mới |
| Header `app-event-occurred-at-ms` | Bản sao timestamp event cho phép đo | Producer | **Không** |
| Header `traceparent` | W3C trace context | Instrumentation/producer | Theo propagation, tránh tin mọi header đầu vào |
| Header `x-death` | Lịch sử dead-lettering do broker tạo | Broker | Broker cập nhật qua DLX, **không phải clock chuẩn E2E** |
| Consumer log | `receivedAt`, `businessCommittedAt` | Consumer | Mỗi delivery có các mốc riêng |

**Quan trọng:** AMQP 0-9-1 `BasicProperties.timestamp` là trường **do ứng dụng cung cấp**, biểu diễn thời gian theo **giây**, không phải timestamp do RabbitMQ tự gắn khi enqueue. Java Client dùng `java.util.Date` cho property này, nhưng wire precision chỉ tới giây. Nếu cần millisecond precision, dùng dữ liệu event hoặc header `app-event-occurred-at-ms` bằng integer 64-bit.

### 3.3. Clock skew và giá trị âm

Producer A có đồng hồ nhanh hơn consumer B 12 giây, thì phép tính `consumerNow − eventOccurredAt` có thể **âm**, dù message hoàn toàn hợp lệ. Cần đồng bộ NTP/chrony, giám sát time offset của các nodes và định nghĩa tolerance hợp lý.

Không mặc định sửa metric âm bằng `Math.max(0, elapsed)` rồi xem như không có lỗi: điều đó **giấu mất sự cố đồng hồ/timestamp**. Một thiết kế tốt:

1. Validate timestamp có giá trị, đúng đơn vị và nằm trong một cửa sổ tin cậy.
2. Nếu future timestamp vượt ngưỡng, ghi `messaging.business.timestamp.invalid` và **không** ghi giá trị âm vào Timer.
3. Nếu event quá cũ do replay/migration, gắn phân loại `replay` hoặc dùng metric riêng, tránh làm méo P95/P99 của luồng live.
4. Đồng bộ đồng hồ ở producer, consumer và các host tạo event; quan sát NTP offset.
5. Với thời gian xử lý **trong cùng process**, dùng `System.nanoTime()`/`Timer.Sample` thay vì wall-clock subtraction.

## 4. RabbitMQ đo được gì, và không đo được gì?

### 4.1. Các chỉ số sẵn có

RabbitMQ Management UI/HTTP API và Prometheus plugin có thể cung cấp:

| Broker metric | Vai trò | Giới hạn |
| --- | --- | --- |
| `messages_ready` | Message sẵn sàng được giao | Không có timestamp của từng event |
| `messages_unacknowledged` | Delivery đã tới consumer nhưng chưa ACK | Không thể suy ngay business commit status |
| `messages` | Tổng ready + unacked | Không phân biệt message cũ/mới |
| Publish/deliver/ack rates | Nhịp traffic và throughput | Không phải thời gian end-to-end |
| `consumers` | Consumer đang subscribe | Có consumer không có nghĩa đang xử lý tốt |
| Consumer capacity | Khả năng queue giao message ngay khi sẵn sàng | Không phải application latency |
| `head_message_timestamp` (nếu được hỗ trợ) | **Timestamp property của message đầu queue** | Do producer cung cấp, không phải broker enqueue time; có thể vắng mặt |
| Queue leader/replica/disk alarms | Môi trường vận hành, nghẽn dữ liệu | Không chỉ ra business processing time |

**Cạm bẫy:** `head_message_timestamp` theo CLI là **timestamp property của message đầu queue** và chỉ xuất hiện khi timestamp có sẵn **và message ở trạng thái paged-in**. Không nên xem đây là phép đo broker enqueue age chắc chắn cho mọi queue, nhất là khi header trống, queue có priority, paging, retry hoặc message đang unacked.

### 4.2. Lệnh RabbitMQ CLI để quan sát

~~~bash
# Chạy với quyền phù hợp trên RabbitMQ lab.
rabbitmqctl list_queues -p obs-lab \
  name type messages_ready messages_unacknowledged \
  consumers head_message_timestamp
~~~

Nếu CLI không có cột/giá trị mong muốn trên broker version hoặc queue type cụ thể, kiểm tra hỗ trợ của phiên bản và tập metrics thực tế. Không lấy một `head_message_timestamp` trống/không hợp lệ rồi kết luận queue không có message cũ.

**Không dùng `basic.get` hoặc nút “Get messages” trên Management UI chỉ để đọc timestamp khi monitoring production.** Nó là thao tác consumer và có thể lấy message ra khỏi queue, thay đổi thứ tự, redelivery, ACK/requeue hoặc tác động tới TTL. Ưu tiên metric không xâm lấn hoặc instrumentation của publisher/consumer.

### 4.3. RabbitMQ Prometheus exporter

Bật plugin trên node RabbitMQ:

~~~bash
rabbitmq-plugins enable rabbitmq_prometheus
~~~

Plugin cung cấp metrics theo định dạng Prometheus, thường trên port **15692** (có thể đổi bằng `rabbitmq.conf`). Scrape **tất cả nodes** hoặc đúng mục tiêu đã kiểm soát; không expose port metrics công khai ra Internet.

Các endpoint đáng quan tâm:

| Endpoint | Đặc điểm |
| --- | --- |
| `GET /metrics` | Tổng hợp **aggregated** theo metric name, overhead thấp |
| `GET /metrics/per-object` | Theo từng object, có thể rất nặng với nhiều queues/connections |
| `GET /metrics/detailed?family=queue_coarse_metrics` | Lấy nhóm metrics queue được chọn, giảm tải |
| `GET /metrics/detailed?family=queue_metrics` | Metrics chi tiết của queues, gồm những trường phụ thuộc version |

Ví dụ lọc queue ở vhost lab:

~~~text
GET http://rabbit-node:15692/metrics/detailed?family=queue_coarse_metrics&vhost=obs-lab&queue=^orders\.

GET http://rabbit-node:15692/metrics/detailed?family=queue_metrics&vhost=obs-lab&queue=^orders\.
~~~

Đây là **đường metrics HTTP**, không phải AMQP connection. Ký tự regex trong query string cần URL-encode khi gọi thực tế; hệ thống Prometheus thường dùng một scrape job có query params cố định. Phần `queue_metrics` chi tiết có chi phí cao hơn, nên chỉ scrape khi cần và giới hạn vhost/queue.

Một số bản exporter cung cấp `rabbitmq_detailed_queue_head_message_timestamp` trong nhóm chi tiết; kiểm tra **metric thực tế** trên cluster trước khi tạo alert. Nếu có metric này, hiểu nó như **timestamp property** của message đầu queue, không phải server-created timestamp, và không phải tuổi của toàn bộ `unacked`.

**RabbitMQ Prometheus exporter không tự hiểu thời điểm Orders commit hay Inventory đã commit.** Các mốc nghiệp vụ đó phải được đo ở ứng dụng.

## 5. Thiết kế metrics nghiệp vụ ở ứng dụng

Để quan sát hoàn chỉnh, kết hợp **hai nguồn metrics**:

~~~mermaid
flowchart LR
    O["Orders producer<br/>event occurredAt + eventId"] --> Q[("RabbitMQ")]
    Q --> I["Inventory consumer<br/>business commit"]
    Q --> RP["RabbitMQ Prometheus plugin<br/>ready/unacked/rates"]
    I --> M["Micrometer<br/>E2E + processing histogram"]
    O --> PM["Publisher metrics<br/>confirm/return/outbox lag"]
    RP --> P["Prometheus"]
    M --> P
    PM --> P
    P --> G["Grafana + Alertmanager"]
    I --> TR["Traces / logs theo eventId"]
~~~

Một tập metrics ban đầu:

| Metric logic | Loại | Điểm ghi | Nhãn cardinality thấp |
| --- | --- | --- | --- |
| `messaging.business.e2e` | **Timer/histogram** | Sau commit nghiệp vụ thành công | `service`, `event_type`, `result` |
| `messaging.consumer.processing` | **Timer/histogram** | Khi handler xong (cả thành công và lỗi) | `service`, `event_type`, `result` |
| `messaging.business.timestamp.invalid` | Counter | Header thiếu, sai đơn vị hoặc clock skew | `service`, `reason` |
| `messaging.business.duplicate` | Counter | Event ID đã xử lý, redelivery/replay | `service`, `event_type` |
| `messaging.publisher.confirm` | Timer | Khi nhận publisher confirm/timeout | `service`, `exchange`, `result` |
| `messaging.publisher.return` | Counter | Mandatory return / unroutable | `service`, `exchange` |
| `messaging.outbox.pending` | Gauge | Bảng outbox còn chưa publish-confirmed | `service`, `event_type` |
| `messaging.business.incomplete` | Gauge/counter từ trạng thái durable | Có event phát sinh nhưng chưa có business completion | `service`, `event_type` |

**Không đưa vào nhãn metrics:** `eventId`, `orderId`, `messageId`, `correlationId`, `traceId`, user ID, full routing keys do người dùng tạo hoặc tên lỗi exception có cardinality không giới hạn. Dùng các ID đó trong **structured logs/traces**, không phải Prometheus labels.

### Tại sao dùng histogram thay vì lưu percentile trực tiếp?

Giả sử Inventory A xử lý 100.000 events còn Inventory B xử lý 100 events; trung bình P95 của hai service **không** bằng P95 tổng. Histogram buckets cộng được qua instances; tính `histogram_quantile` trên **tổng bucket rates** cho ra ước lượng percentile hợp lý. Percentile tính sẵn ở client thường **không cộng gộp chính xác**.

Micrometer có `Timer.publishPercentileHistogram()` và `serviceLevelObjectives(...)` để xuất buckets. Một Timer Prometheus thường có tên `messaging_business_e2e_seconds_bucket`, `_count`, `_sum` sau khi biến đổi metric name sang Prometheus conventions. **Kiểm tra output thực tế** vì naming và export mode còn phụ thuộc registry/version.

## 6. Spring AMQP: gắn thời điểm phát sinh lên message

Ví dụ Spring dùng Java 17+, Spring AMQP, Micrometer và RabbitMQ. Hai ứng dụng cần kết nối broker bằng credentials riêng. Trong Spring Boot, có thể sử dụng dependency AMQP starter tương ứng phiên bản (Boot 3.x/4.0–4.1: `spring-boot-starter-amqp`; Boot 4.2+: `spring-boot-starter-rabbitmq`), cùng Spring Boot Actuator/Prometheus registry để xuất metrics.

### 6.1. Producer giữ nguyên timestamp đã được ghi vào outbox

~~~java
import java.time.Instant;
import java.util.Date;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrdersEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    /**
     * eventCommittedAtMs phải lấy từ bản ghi outbox đã commit.
     * Retry publish không thay đổi eventId và timestamp này.
     */
    public void publishCreated(
            String eventId,
            String orderId,
            long eventCommittedAtMs) {
        long publishAttemptAtMs = System.currentTimeMillis();

        rabbitTemplate.convertAndSend(
            "orders.events.x",
            "order.created",
            orderId,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setHeader(
                    "app-event-occurred-at-ms", eventCommittedAtMs);
                props.setHeader(
                    "app-published-at-ms", publishAttemptAtMs);
                props.setHeader("app-event-type", "order.created");

                // BasicProperties.timestamp là AMQP timestamp,
                // độ phân giải trên wire là GIÂY, không phải ms.
                props.setTimestamp(
                    Date.from(Instant.ofEpochMilli(publishAttemptAtMs)));
                return message;
            });
    }
}
~~~

Ví dụ này minh họa **hợp đồng timestamp**, không tự bảo đảm publish đã confirmed. Trong production cần publisher confirms, mandatory returns, retry/transactional outbox và cập nhật trạng thái outbox **sau kết quả chắc chắn**. Nếu outcome là `UNKNOWN`, giữ lại cùng `eventId` và `eventCommittedAtMs` khi retry.

**Ranh giới đo:** `eventCommittedAtMs` phải là thời điểm của **sự kiện gốc**. Nếu một lệnh tạo đơn hàng bị chờ trong database transaction rồi mới commit, thời gian trước commit có thể nằm ngoài E2E theo định nghĩa này; nếu SLO bắt đầu từ lúc người dùng nhấn nút, cần một timestamp khác ở **API/request**.

### 6.2. Ví dụ Java Client tương đương, độc lập Spring

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Date;
import java.util.Map;

public class TimedEventPublisher {
    public static void main(String[] args) throws Exception {
        long occurredAtMs = System.currentTimeMillis();
        String eventId = "evt-timing-lab-001";
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setVirtualHost("obs-lab");
        factory.setUsername(System.getenv("RMQ_USER"));
        factory.setPassword(System.getenv("RMQ_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("timed-event-publisher");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            long publishingAtMs = System.currentTimeMillis();
            long confirmStartNanos = System.nanoTime();

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .timestamp(new Date(publishingAtMs))
                    .deliveryMode(2)
                    .headers(Map.of(
                        "app-event-occurred-at-ms", occurredAtMs,
                        "app-published-at-ms", publishingAtMs))
                    .build();

            channel.basicPublish(
                "orders.events.x", "order.created",
                properties,
                "ORD-42".getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000);
            long confirmElapsedNs =
                System.nanoTime() - confirmStartNanos;
            System.out.printf(
                "Broker confirmed event %s in %.2f ms%n",
                eventId, confirmElapsedNs / 1_000_000.0);
        }
    }
}
~~~

**Giới hạn ví dụ:** publisher chưa dùng `mandatory=true`/returns, nên confirm ACK có thể xảy ra ngay cả khi exchange không route tới queue. Đừng dùng dữ liệu `confirmElapsedNs` làm business E2E; nó chỉ đo publish → confirm **trên cùng process**.

**Độ chính xác:** `System.nanoTime()` phù hợp cho thời lượng ngay trong producer. `System.currentTimeMillis()` phù hợp đóng dấu mốc có thể trao đổi qua host, nhưng phụ thuộc đồng bộ đồng hồ. Ở Java Client, AMQP property `timestamp` được truyền theo giây; các headers custom bằng số nguyên 64-bit giữ được milliseconds.

## 7. Spring AMQP: ghi E2E latency đúng lúc business commit

Phần consumer cần một API nghiệp vụ **idempotent**. Giả sử `InventoryRepository.applyIfAbsent` thực thi transaction thật và trả `true` khi lần đầu áp dụng event, `false` khi event đã xử lý trước đó.

### 7.1. Định nghĩa repository contract

~~~java
public interface InventoryRepository {
    /**
     * Atomic transaction:
     * 1. Claim eventId bằng unique constraint.
     * 2. Áp dụng thay đổi Inventory nếu chưa từng apply.
     * 3. Commit DB trước khi trả về.
     *
     * true  = business effect vừa commit.
     * false = duplicate đã xử lý, không ghi lần hai.
     */
    boolean applyIfAbsent(String eventId, String orderId);
}
~~~

Đây là interface của bài lab; hệ thống thật cần một implementation có **transaction + unique constraint**. Chỉ dùng một `ConcurrentHashMap` ở memory làm dedup **không đủ** khi có nhiều pods hoặc restart.

### 7.2. Cấu hình Micrometer Timer

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingTimingMetrics {
    @Bean("businessE2eTimer")
    Timer businessE2eTimer(MeterRegistry registry) {
        return Timer.builder("messaging.business.e2e")
            .description(
                "From committed order event to inventory DB commit")
            .tag("service", "inventory")
            .tag("event_type", "order.created")
            .tag("result", "success")
            .publishPercentileHistogram()
            .serviceLevelObjectives(
                Duration.ofMillis(250),
                Duration.ofSeconds(1),
                Duration.ofSeconds(5),
                Duration.ofSeconds(30))
            .minimumExpectedValue(Duration.ofMillis(1))
            .maximumExpectedValue(Duration.ofMinutes(10))
            .register(registry);
    }

    @Bean("consumerProcessingTimer")
    Timer consumerProcessingTimer(MeterRegistry registry) {
        return Timer.builder("messaging.consumer.processing")
            .description("One listener invocation duration")
            .tags("service", "inventory",
                  "event_type", "order.created")
            .publishPercentileHistogram()
            .register(registry);
    }

    @Bean("invalidTimestampCounter")
    Counter invalidTimestampCounter(MeterRegistry registry) {
        return Counter.builder("messaging.business.timestamp.invalid")
            .tags("service", "inventory",
                  "event_type", "order.created")
            .register(registry);
    }

    @Bean("duplicateEventCounter")
    Counter duplicateEventCounter(MeterRegistry registry) {
        return Counter.builder("messaging.business.duplicate")
            .tags("service", "inventory",
                  "event_type", "order.created")
            .register(registry);
    }
}
~~~

Chọn buckets theo **SLO thật** của từng event type; giá trị 250 ms, 1 s, 5 s và 30 s chỉ là ví dụ. Histogram càng nhiều buckets và labels càng tốn RAM/time series. Đối với backlog nhiều giờ, cần tăng `maximumExpectedValue` theo SLO/khối lượng phù hợp hoặc dùng phân phối riêng; việc giới hạn trên quá thấp có thể làm số liệu percentile kém tin cậy.

### 7.3. Ghi một success sample sau khi DB đã commit

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Timer;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class TimedInventoryListener {
    private final InventoryRepository repository;
    private final Timer e2eTimer;
    private final Timer processingTimer;
    private final Counter invalidTimestamp;
    private final Counter duplicates;

    public TimedInventoryListener(
            InventoryRepository repository,
            @Qualifier("businessE2eTimer") Timer e2eTimer,
            @Qualifier("consumerProcessingTimer") Timer processingTimer,
            @Qualifier("invalidTimestampCounter") Counter invalidTimestamp,
            @Qualifier("duplicateEventCounter") Counter duplicates) {
        this.repository = repository;
        this.e2eTimer = e2eTimer;
        this.processingTimer = processingTimer;
        this.invalidTimestamp = invalidTimestamp;
        this.duplicates = duplicates;
    }

    @RabbitListener(queues = "inventory.orders.q")
    public void onOrderCreated(Message message) {
        long startNanos = System.nanoTime();
        try {
            String eventId =
                message.getMessageProperties().getMessageId();
            Object rawOccurred = message.getMessageProperties()
                .getHeaders().get("app-event-occurred-at-ms");

            if (eventId == null || eventId.isBlank()
                    || !(rawOccurred instanceof Number number)) {
                invalidTimestamp.increment();
                // Cần DLX/parking để không tạo poison retry vô hạn.
                throw new AmqpRejectAndDontRequeueException(
                    "Missing event id/timestamp");
            }
            long occurredAtMs = number.longValue();
            String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

            // Phải commit trước khi repository trả về.
            boolean newlyCommitted =
                repository.applyIfAbsent(eventId, orderId);
            long committedAtMs = System.currentTimeMillis();

            if (!newlyCommitted) {
                duplicates.increment();
                return; // AUTO ACK duplicate đã xử lý an toàn.
            }

            long durationMs = committedAtMs - occurredAtMs;
            if (durationMs < 0 || durationMs > 86_400_000L) {
                // Không ép âm thành 0 để khỏi che lỗi đồng hồ.
                // Chính sách 24 giờ là ranh giới ví dụ,
                // phải thay bằng yêu cầu nghiệp vụ thật.
                invalidTimestamp.increment();
                return; // Business đã commit; vẫn AUTO ACK.
            }

            e2eTimer.record(Duration.ofMillis(durationMs));
        } finally {
            // Duration một invocation: monotonic, không lệch NTP.
            processingTimer.record(
                System.nanoTime() - startNanos,
                TimeUnit.NANOSECONDS);
        }
    }
}
~~~

**Giải thích quan trọng:**

- `applyIfAbsent` được gọi trước lúc đo E2E. Trạng thái “success” phải mang nghĩa **DB đã commit**, không phải vừa nhận delivery.
- `Duration.ofMillis(durationMs)` chỉ được ghi sau commit **mới**, không ghi thêm E2E cho redelivery đã xử lý; Counter `duplicates` đo số lần phát hiện lại.
- Consumer processing Timer dùng `nanoTime` cùng process, gồm DB commit và các thao tác synchronous trong handler.
- `@RabbitListener` chế độ `AUTO` sẽ ACK khi listener **return bình thường**, không phải khi delivery vừa đến.
- `AmqpRejectAndDontRequeueException` yêu cầu reject **không requeue**. Nếu queue không có DLX, message có thể bị bỏ; với dữ liệu quan trọng phải cấu hình DLX/parking, alert và quy trình xử lý.
- Việc timestamp không hợp lệ được **ghi nhận riêng**; không làm transaction đã commit bị rollback chỉ vì không thể đo metric. Một chính sách chặt hơn có thể đưa event sai timestamp vào quarantine **trước** khi commit.

**Một điểm production quan trọng:** Nếu `InventoryRepository` chạy bất đồng bộ hoặc transaction chỉ commit **sau khi method return**, `committedAtMs` trên đây **không còn đúng**. Cần đo ở callback/after-commit hoặc tại phía service thực sự xác nhận kết quả. Hợp đồng repository của bài cố tình yêu cầu **synchronous durable commit**.

### 7.4. Nếu muốn đo cả sự kiện thất bại

Timer `messaging.business.e2e{result=success}` chỉ ghi khi business success đã commit. Đối với lỗi cần có:

- Counter `messaging.consumer.failures` theo **nhóm lỗi ít giá trị**: transient, permanent, timeout.
- Queue DLQ/parking gauge, số retries, tuổi event khi hết retry.
- Counter/gauge các event đang `pending`, quá hạn chưa thành công.
- Traces/error logs có `eventId`, exception class đã chuẩn hóa, consumer/retry attempt.
- Business completion outcomes: rejected, canceled hoặc expired theo định nghĩa nghiệp vụ.

**Không gán duration thành công cho message bị xử lý thất bại.** Nếu muốn theo dõi “time to terminal failure”, lập Timer riêng và định nghĩa mốc kết thúc khi đã lưu chắc chắn vào DLQ/parking hoặc trạng thái failure cuối cùng.

## 8. PromQL: P95/P99, SLO và queue head age

Phần này giả sử các Micrometer Timers được xuất qua **Prometheus registry** và có những tên điển hình:

~~~text
messaging_business_e2e_seconds_bucket{service="inventory",event_type="order.created",result="success",le="5.0"}
messaging_business_e2e_seconds_count{service="inventory",event_type="order.created",result="success"}
messaging_business_e2e_seconds_sum{service="inventory",event_type="order.created",result="success"}
messaging_consumer_processing_seconds_bucket{service="inventory",event_type="order.created",le="0.5"}
messaging_business_timestamp_invalid_total{service="inventory",event_type="order.created"}
messaging_business_duplicate_total{service="inventory",event_type="order.created"}
~~~

Tùy Micrometer/Prometheus versions và naming conventions, tên/nội dung metric thực tế có thể khác. **Luôn xem `/actuator/prometheus` hoặc Prometheus query explorer** trước khi copy dashboard/alerts.

### 8.1. Business E2E P95 trong 5 phút

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, event_type) (
    rate(messaging_business_e2e_seconds_bucket{
      service="inventory",
      event_type="order.created",
      result="success"
    }[5m])
  )
)
~~~

Kết quả theo **giây**. Đối với P99, thay `0.95` bằng `0.99`. Khi traffic thấp, P99 trong cửa sổ ngắn có thể dao động mạnh; dùng một cửa sổ phù hợp với số mẫu và quan sát `_count`.

### 8.2. Tỷ lệ event thành công trong ngưỡng 5 giây

Giả sử Histogram có bucket SLO `le="5.0"`:

~~~promql
sum by (service, event_type) (
  rate(messaging_business_e2e_seconds_bucket{
    service="inventory",
    event_type="order.created",
    result="success",
    le="5.0"
  }[30m])
)
/
sum by (service, event_type) (
  rate(messaging_business_e2e_seconds_count{
    service="inventory",
    event_type="order.created",
    result="success"
  }[30m])
)
~~~

Phép tính này cho biết tỷ lệ **trong số event đã hoàn tất thành công** có E2E không quá 5 giây. Nó **không tự tính những event chưa bao giờ hoàn tất**. Nếu nghiệp vụ đặt SLO “99% đơn hàng được Inventory áp dụng trong 5 giây kể từ khi tạo”, mẫu số phải dựa trên **event được phát sinh/eligible** chứ không chỉ các completion samples.

Một phương pháp SLO bền vững hơn:

1. Ghi số event gốc vào **durable outbox** với `eventId` và `occurredAt`.
2. Khi Inventory commit, ghi outcome theo `eventId`.
3. Đối soát event gốc và completion theo cửa sổ thời gian, tính cả **pending quá hạn** là vi phạm.
4. Xử lý trạng thái hủy, delayed scheduling, replay và duplicate một cách rõ ràng.
5. Prometheus dùng aggregated counters/gauges từ phép đối soát; không đưa từng `eventId` vào label.

Nếu yêu cầu SLO nghiêm ngặt, việc chỉ có **histogram của successful deliveries** sẽ tạo **survivorship bias**: khi toàn bộ consumer chết, histogram không có sample mới và biểu đồ P95 có thể biến mất thay vì tăng.

### 8.3. Average không thay thế P95/P99

~~~promql
sum(
  rate(messaging_business_e2e_seconds_sum{
    service="inventory",event_type="order.created"
  }[5m])
)
/
sum(
  rate(messaging_business_e2e_seconds_count{
    service="inventory",event_type="order.created"
  }[5m])
)
~~~

Đây là **trung bình** E2E (seconds). Một tập có 99 events hoàn tất trong 100 ms và 1 event mất 90 giây vẫn có average dễ đánh lừa; P99 và số event quá hạn thường quan trọng hơn cho trải nghiệm cuối đuôi.

### 8.4. RabbitMQ queue ready/unacked

Ví dụ nếu đã scrape nhóm `queue_coarse_metrics` qua `/metrics/detailed`:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="obs-lab", queue="inventory.orders.q"
}

rabbitmq_detailed_queue_messages_unacked{
  vhost="obs-lab", queue="inventory.orders.q"
}
~~~

Trên RabbitMQ version/export mode khác, hãy dùng **tên metric thực tế** của exporter. Với nhiều queue instances, phải xác minh labels và tránh cộng đôi số liệu khi đang scrape nhiều nodes cùng một metric ở các endpoint không cùng semantics.

### 8.5. Ước lượng tuổi đầu queue từ timestamp

Nếu RabbitMQ version và metrics plugin thực tế **có** `rabbitmq_detailed_queue_head_message_timestamp` (Unix seconds):

~~~promql
time() - rabbitmq_detailed_queue_head_message_timestamp{
  vhost="obs-lab", queue="inventory.orders.q"
}
~~~

Đây chỉ là **“đã bao lâu kể từ timestamp property do publisher đặt ở message đầu queue”**, **không phải** broker enqueue age bảo đảm chính xác.

Điều kiện để biểu đồ có ý nghĩa:

- Producer thật sự đặt `BasicProperties.timestamp` với đơn vị **giây UTC**.
- Metric có mặt trên phiên bản RabbitMQ/queue type và message được xem xét (CLI chú thích chỉ hiện khi message `paged-in`).
- Đầu queue đại diện cho backlog cần quan sát; priority/TTL/unacked/retry có thể làm khác.
- Đồng hồ publisher và Prometheus host đồng bộ.
- Nếu metric absent, timestamp bằng 0 hay không hợp lệ, **không** phát alert “queue age > 50 năm” như thể đó là dữ liệu đúng.

**Nên làm:** dùng RabbitMQ broker metrics làm tín hiệu sức khỏe hạ tầng và kết hợp **application E2E Timer** cho SLA thực. Nếu cần *oldest unprocessed event age* chính xác, quản lý `eventId + occurredAt + processing state` trong outbox/workflow tracker; một `head_message_timestamp` không thể bao quát cả event đang unacked hoặc đã rời queue sang DLQ.

## 9. Spring Observation/Tracing và phép đo tự xây

Spring AMQP có tích hợp **Micrometer Observation** cho `RabbitTemplate` và listener containers (từ Spring AMQP 3.0). Khi bật observation, thư viện có thể tạo spans/metrics tương ứng và truyền trace context; nó **không tự biết `occurredAt` hay DB commit** trong toàn bộ chuỗi nghiệp vụ.

### Bật observation cho template và listener factory

Đoạn cấu hình minh họa, cần điều chỉnh theo auto-configuration và concurrency của dự án:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitObservationConfig {
    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setObservationEnabled(true);
        return factory;
    }
}
~~~

**Không copy nguyên cấu hình factory vào production** nếu Spring Boot đã có các tùy chỉnh prefetch, concurrency, retry, converter, transactions hoặc listener error handlers. Khi tự định nghĩa factory, phải **kế thừa/tái áp dụng** các tùy chỉnh đang dùng hoặc cấu hình observation trên factory hiện có.

Theo Spring AMQP documentation, bật `observationEnabled` sẽ **tắt Micrometer Timers cũ** của template/listener vì metrics được xử lý bởi observations. Đừng bật đồng thời rồi cộng hai bộ metrics như thể là hai lần xử lý khác nhau.

**Giới hạn:** Spring AMQP không tạo observations cho batch listener containers trong trường hợp có sự mơ hồ về trace. Nếu dùng batch, cần một chiến lược đo riêng cho từng event hoặc cả batch và ghi rõ ngữ nghĩa metric.

### Trace correlation khác E2E metrics

Một trace có thể giúp nhìn chuỗi:

~~~text
HTTP POST /orders [trace 8af...]
  └─ Orders DB commit + outbox
      └─ RabbitTemplate publish orders.events.x
          └─ RabbitMQ queue wait [thường không phải span broker mặc định]
              └─ Inventory @RabbitListener
                  └─ Inventory DB transaction / commit
~~~

Những **khoảng trống giữa spans** có thể là thời gian message chờ queue, nhưng không được coi là phép đo broker-residence chính xác nếu trace không đồng bộ clock/không có mốc enqueue. Tracing có sampling, E2E metrics nên đo trên luồng phù hợp (đa số event hoặc tổng hợp representative) **không chỉ trên sampled traces**.

Khi sử dụng W3C Trace Context, propagators có thể thêm `traceparent` vào AMQP headers. `eventId` có ý nghĩa **định danh nghiệp vụ**, có thể sống qua retries và replay; `traceId` phục vụ lần thực thi/causal chain. Không dùng traceId mới của mỗi delivery để thay thế eventId trong idempotency.

**Tránh thông tin nhạy cảm:** message body, customer ID, order ID hoặc headers chứa PII không nên trở thành span attributes không kiểm soát. Sử dụng `event_type`, queue/exchange name, status và error category đã chuẩn hóa.

## 10. Retry, DLX, quorum queue và stream làm thay đổi cách đo

### 10.1. Retry không reset tuổi của sự kiện nghiệp vụ

Ví dụ OrderCreated phát sinh lúc `12:00:00`; consumer gặp transient DB error và bị đưa qua retry queue với TTL 10 giây; lần thứ ba mới commit lúc `12:00:25`.

| Mốc | Thời gian | Diễn giải |
| --- | --- | --- |
| `occurredAt` | 12:00:00 | Event gốc |
| Lần xử lý 1 | 12:00:01 | Thất bại |
| Retry queue lần 1 | 12:00:01 → 12:00:11 | Delay có chủ đích |
| Lần xử lý 2 | 12:00:12 | Thất bại |
| Retry queue lần 2 | 12:00:12 → 12:00:22 | Delay có chủ đích |
| Lần xử lý 3 | 12:00:24–12:00:25 | Commit thành công |

**E2E = 25 giây**, không phải 1 giây của lần giao cuối. Nếu publisher/republisher cố tình đặt lại `occurredAt=12:00:24`, dashboard sẽ báo sai nghiêm trọng.

RabbitMQ `x-death` ghi lịch sử dead-letter theo **queue + reason** và count, hữu ích để điều tra `rejected`/`expired`, nhưng **không phải tổng số lượt xử lý ứng dụng**. Retry bên trong Spring Retry có thể chạy nhiều lần trong cùng delivery, không tạo entry `x-death`. Khi điều tra cần kết hợp eventId, delivery attempts, error category, count x-death và thời điểm commit.

### 10.2. DLQ/parking làm mẫu success bị thiếu

Khi sự kiện không thể xử lý và được lưu vào **parking queue**, không còn completion success để ghi `messaging.business.e2e`. SLO phải phân biệt:

- Event quá hạn **chưa hoàn tất**.
- Event ở retry queue vì backoff có chủ đích.
- Event đã vào DLQ/parking, cần xử lý thủ công.
- Event **đã xử lý thành công** sau khi replay.
- Event bị drop/expired mà không còn đường khôi phục.

Ghi một **terminal failure counter** khi đã xác nhận chắc chắn việc lưu vào parking, và giữ eventId/occurredAt của event gốc. Khi replay thành công sau vài giờ, nên có metric riêng `replay_completion_latency` hoặc phân loại `traffic=retry/replay`; không âm thầm trộn lẫn với latency của traffic live.

### 10.3. Quorum queue không tự bảo đảm SLA thời gian

Replication Raft và publisher confirms có thể tăng data safety; chúng không nói bao lâu Inventory xử lý. Khi leader election hoặc mất majority, publish/consume bị gián đoạn, làm **E2E latency tăng**. Theo dõi member status, quorum availability, leader churn, disk alarms cùng queue backlog và event age.

RabbitMQ 4.4 hỗ trợ delayed deliveries mới cho quorum queues bằng `x-opt-delivery-time`; sự kiện được giữ đến lúc có thể giao. Nếu ứng dụng chủ động đặt một delivery time trong tương lai, tuổi tính từ `occurredAt` vẫn tăng, nhưng SLA có thể cần mô hình **eligibleAt**/deadline riêng. Không coi mọi delay có chủ đích là lỗi consumer.

### 10.4. Stream: retained record không phải backlog chưa xử lý

RabbitMQ Stream là **append-only log**: record không bị xóa chỉ vì consumer đã đọc hoặc ACK qua AMQP 0-9-1. Vì thế “record đầu stream đã 30 ngày tuổi” **không** có nghĩa consumer đang chậm 30 ngày.

Với stream, cần đo **theo consumer group/subscription**:

- Current end offset (cuối log) và committed/last processed offset của consumer.
- **Offset lag**: số record chưa xử lý theo group.
- **Event-time lag**: tuổi event ở offset đang xử lý.
- Processing rate, replay mode, retention expiry risk và consumer restart/rebalance.
- E2E business commit time theo eventId, nhưng tách metric replay/backfill khỏi traffic live.

**Retention** có thể xóa record trước khi consumer chậm bắt kịp; producer E2E success histogram không báo sự kiện đã mất vì thiếu completion sample. Theo dõi offset lag và retention horizon đồng thời.

### 10.5. Shovel và nhiều broker

Shovel/Federation hoặc ứng dụng bridge có thể chuyển một event qua nhiều clusters, nên thời gian đi mạng/reconnect trở thành một phần E2E. Khi re-publish:

- **Giữ nguyên `eventId` và `occurredAt`** để không làm ngắn latency giả.
- Đo riêng thời gian chờ tại A, thời gian Shovel chuyển, chờ tại B nếu cần.
- Phân biệt confirm broker B với **business commit ở consumer B**.
- Chấp nhận khả năng duplicate khi destination publish thành công nhưng ACK source thất lạc.
- Dùng event ID để đối soát trên cả hai hệ thống, không rely vào deliveryTag vì tag chỉ có ý nghĩa trên một channel.

## 11. Thiết kế dashboard và cảnh báo theo SLO

Một dashboard hữu dụng không chỉ có “số message trong queue”. Nên đặt các panel cạnh nhau để giải thích **cả nguyên nhân và tác động nghiệp vụ**.

| Panel | Dữ liệu | Mục đích |
| --- | --- | --- |
| Business E2E P50/P95/P99 | Histogram từ consumer sau DB commit | Đo trải nghiệm và long-tail latency |
| Successful completion rate | `..._seconds_count` per event type | Có bao nhiêu event thật sự hoàn tất? |
| Deadline misses / still pending | Đối soát event gốc với durable completion state | Phát hiện event **không bao giờ có success sample** |
| Ready / unacked per queue | RabbitMQ exporter | Phân biệt queue wait và consumer giữ delivery |
| Queue head timestamp age (nếu có) | RabbitMQ detailed metric | Tín hiệu tham khảo về sự kiện ở đầu queue |
| Consumer processing P95 | Handler Timer | Phát hiện DB/API downstream chậm |
| Outbox pending age & count | Producer/outbox application | Phát hiện event chưa publish |
| Publisher confirm P95/NACK/return | Producer metrics | Phát hiện nghẽn broker/routing |
| Retry/DLQ/parking count | Broker queue + ứng dụng | Phát hiện poison events, retry storm |
| Clock skew/missing timestamps | Invalid timestamp Counter + node time offset | Phát hiện số đo E2E không đáng tin |

### Ví dụ SLO

Giả sử yêu cầu:

> 99% sự kiện `order.created` phải được Inventory commit **trong 5 giây** kể từ khi Orders commit sự kiện, tính cả retry, trong cửa sổ quan sát 30 phút.

Muốn đánh giá:

- **Mốc bắt đầu:** `occurredAt` của outbox event đã commit.
- **Mốc kết thúc:** commit của Inventory (không phải delivery, ACK hay publisher confirm).
- **Đơn vị xét:** **eventId duy nhất**, tránh đếm nhiều lần khi redelivery/replay.
- **Mẫu số:** tổng số eventId đủ điều kiện đã phát sinh trong cửa sổ, sau khi áp dụng quy tắc cutoff/deadline.
- **Tử số:** eventIds commit thành công trong 5 giây.
- **Trường hợp chưa commit sau 5 giây:** **vi phạm SLO**, không được loại bỏ vì không có Timer sample.
- **Trường hợp business cancel/hủy hợp lệ:** cần định nghĩa rõ có nằm ngoài tập eligible hay không.

### Các cảnh báo gợi ý

| Tín hiệu | Ngưỡng minh họa | Cảnh báo mang ý nghĩa gì? |
| --- | --- | --- |
| E2E P95 | Trên 5 s trong 10 phút, đủ số mẫu | Tốc độ phục vụ đã chậm |
| Deadline miss ratio | Trên 1% event IDs eligible trong 30 phút | Vi phạm SLO thực, gồm pending |
| Oldest incomplete event age | Trên 30 s với `order.created` | Có event mắc kẹt dù queue depth nhỏ |
| Source outbox pending | Tuổi bản ghi chưa confirmed trên 60 s | Producer/relay bị nghẽn |
| Unacked count | Tăng liên tục cùng consumer processing P95 | Handler, DB hoặc prefetch đang nghẽn |
| DLQ/parking | Có message mới vào queue cách ly | Cần điều tra và replay theo quy trình |
| Timestamp invalid | Bất kỳ đột biến so với baseline | Clock skew hoặc producer phá hợp đồng |
| Publisher mandatory returns | Lớn hơn 0 với exchange bắt buộc route | Binding/vhost/routing key sai |

**Ngưỡng trên chỉ là lab defaults.** Cần điều chỉnh theo SLA từng event, business calendar, traffic shape và on-call capacity. Đối với luồng ít event, nên kết hợp sự kiện quá hạn với thời gian tính toán đủ dài thay vì chỉ alert từ P99 với vài mẫu.

### Alert query mẫu

Ví dụ ngưỡng E2E P95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(messaging_business_e2e_seconds_bucket{
      service="inventory",
      event_type="order.created",
      result="success"
    }[10m])
  )
) > 5
~~~

Điều kiện này cần đi kèm **kiểm tra sample volume và pending/deadline-miss**. Nếu cả service ngừng xử lý nên không có success mới, truy vấn latency có thể trả **không có dữ liệu**. Alertmanager nên phát hiện mất target, missing metrics và overdue events, không coi “no data” là khỏe.

## 12. Runbook: khoanh vùng khi business E2E tăng

~~~mermaid
flowchart TD
    START["E2E P95 tăng hoặc deadline misses"] --> CLOCK{"Timestamp hợp lệ?<br/>Clock skew?"}
    CLOCK -->|Không| FIX["Sửa hợp đồng event, NTP,<br/>invalid timestamp alerts"]
    CLOCK -->|Có| OUTBOX{"Outbox pending age tăng?"}
    OUTBOX -->|Có| PUB["Kiểm tra relay, confirms,<br/>returns, connection/flow control"]
    OUTBOX -->|Không| READY{"Queue ready / head age tăng?"}
    READY -->|Có| CAP["Consumer count/capacity,<br/>prefetch, publish vs deliver rate"]
    READY -->|Không| UNACK{"Unacked / processing P95 tăng?"}
    UNACK -->|Có| DOWN["DB/API downstream,<br/>transactions, retries, stalled handlers"]
    UNACK -->|Không| DLQ{"Retry / DLQ / parking tăng?"}
    DLQ -->|Có| ERR["Poison message, transient failures,<br/>DLX, retry backoff"]
    DLQ -->|Không| TRACE["Inspect traces, business completion,<br/>missing events, stream offset lag"]
~~~

### 12.1. Bắt đầu bằng dữ liệu nghiệp vụ

Kiểm tra SLO có **định nghĩa nhất quán** và thời gian đo được tạo từ nguồn tin cậy. Với một eventId mẫu, tra:

~~~text
eventId = evt-1001
Orders commit (t0)          12:00:00.000
Outbox picked               12:00:00.090
Publish started (t1)        12:00:00.120
Publisher confirmed (t2)    12:00:00.170
RabbitListener received     12:00:03.200
Inventory commit (t4)       12:00:03.480
Consumer ACK                12:00:03.500
~~~

**Không in message body hoặc thông tin khách hàng nhạy cảm** chỉ để điều tra độ trễ. Correlate bằng eventId (hoặc opaque reference đã kiểm soát), vhost, exchange, queue, retry count, error category và traceId.

### 12.2. Phân biệt bốn bottlenecks

1. **Producer/outbox lag:** `occurredAt` rất cũ khi `publishedAt` mới. Broker có thể khỏe nhưng relay của Orders chậm, hoặc publisher không nhận confirms. Điều tra outbox scheduling, DB query, rate limiting, connection/blocking alarms.
2. **Queue backlog:** `ready`/head timestamp age tăng, publish rate vượt deliver rate. Điều tra consumer capacity, prefetch, competing consumers, queue leader/replicas, disk alarms.
3. **Consumer processing:** `unacked` và processing Timer tăng, trong khi ready không cao. Điều tra DB locks, connection pool exhaustion, remote HTTP, transactions chậm, thread starvation.
4. **Retries/terminal failures:** nhiều rejected/expired hoặc DLQ/parking; E2E dài vì backoff hoặc event chưa complete. Điều tra error categories, retry limits và DLX routing.

### 12.3. Khi queue trống nhưng người dùng vẫn chờ

Một queue trống không loại trừ:

- Event chưa được **publish** vì outbox/producer đứng.
- Message publish bị **unroutable** và không có queue nhận.
- Event được lấy khỏi queue nhưng handler ghi vào **async work pool** chưa hoàn tất.
- Event bị chuyển tới **retry/DLQ** hoặc hết TTL.
- Consumer ACK **trước khi DB commit** hoặc xử lý lỗi nhưng vẫn ACK.
- Stream consumer chưa bắt kịp offset, trong khi “ready” queue truyền thống không áp dụng.

Chỉ dashboard tổng queue count sẽ bỏ qua những trường hợp này. **Nguồn sự thật cho E2E là mốc business commit** hoặc một durable completion record tương đương.

## 13. Kiểm thử tính đúng đắn của metrics

### 13.1. Unit test công thức và quy tắc dữ liệu

Không phải bài kiểm thử nào cũng cần broker. Một unit test xác nhận phép tính và contract:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class BusinessLatencyMathTest {
    @Test
    void recordsDurationAfterCommit() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Timer timer = Timer.builder("messaging.business.e2e")
                .register(registry);

            long occurredAtMs = 1000L;
            long committedAtMs = 4480L;
            timer.record(
                Duration.ofMillis(committedAtMs - occurredAtMs));

            assertEquals(1L, timer.count());
            assertEquals(3480.0,
                timer.totalTime(TimeUnit.MILLISECONDS), 0.01);
        }
    }
}
~~~

Ở test thật, bọc phép tính vào một class có **injectable `Clock`** để kiểm thử timestamp trước/tương lai/quá cũ mà không thay đồng hồ hệ điều hành. Test `System.nanoTime` processing Timer bằng stopwatch abstraction hoặc dùng ngưỡng rộng, không assert chính xác từng mili-giây trên CI.

### 13.2. Ma trận integration test với RabbitMQ thật

| Case | Tác động kiểm thử | Assertions quan trọng |
| --- | --- | --- |
| O01 – happy path | Gửi event có `occurredAt` hợp lệ, consumer commit | Có **một** E2E sample; duration theo event gốc; message ACK |
| O02 – outbox publish chậm | Trì hoãn relay trước publish | E2E dài **bao gồm outbox lag**, không reset `occurredAt` |
| O03 – consumer chậm | Làm DB commit chậm có kiểm soát | Processing Timer và business E2E cùng tăng |
| O04 – queue backlog | Giữ consumer tắt, publish nhiều event rồi bật lại | Age at delivery tăng; ready tăng trước khi consumer chạy |
| O05 – ACK thất lạc | Commit thành công rồi ngắt connection trước ACK | Redelivery; duplicate counter tăng, E2E **không đếm thành công lần hai** |
| O06 – transient retry | Reject vào DLX/TTL rồi xử lý thành công | E2E tính cả backoff; event ID/timestamp giữ nguyên |
| O07 – poison message | Hết retry, vào parking | Không ghi success E2E; terminal failure/parking được ghi |
| O08 – timestamp thiếu | Message không có custom timestamp | Invalid counter tăng, error policy xử lý; không có negative Timer |
| O09 – timestamp ở tương lai | Đồng hồ publisher lệch nhanh 15 s | Invalid/clock skew phát hiện, không ép duration âm thành 0 |
| O10 – timestamp sai đơn vị | Header là epoch **seconds** thay vì ms | Validation phát hiện event quá cũ, tránh P99 bị phá |
| O11 – routeless publish | Publisher gửi key không có binding | Mandatory return/cảnh báo, không giả định publish confirm là completion |
| O12 – stream replay | Reader chạy lại offset cũ | Không ghi trùng business success; lag theo consumer group |
| O13 – scraper unavailable | Chặn endpoint `/metrics` trong lab | Target down alert, không suy latency = 0 |
| O14 – high-cardinality labels | Cố đưa eventId làm tag trong test nhỏ | Guard/metric filter từ chối hoặc phát hiện tăng time series |

### 13.3. Topology lab tối thiểu

Với Spring AMQP, tạo một direct exchange và một durable queue:

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ObservabilityTopology {
    @Bean
    Declarables observationQueues() {
        DirectExchange exchange =
            new DirectExchange("orders.events.x", true, false);
        Queue queue = QueueBuilder.durable("inventory.orders.q").build();

        return new Declarables(
            exchange,
            queue,
            BindingBuilder.bind(queue)
                .to(exchange).with("order.created"));
    }
}
~~~

**Trước khi chạy** tạo vhost `obs-lab`, account app phù hợp, RabbitMQ test (ví dụ Testcontainers) và bật metrics exporter nếu đo broker metrics. Service runtime chỉ cần permissions tương ứng; nếu account không có configure, provision topology bằng account/step riêng rồi tắt cơ chế auto-declare không cần thiết.

Trong bài O06/O07 cần tạo thêm retry/DLX/parking queues đúng semantics, và **không dùng cùng queue với consumer ngoài test**. Một RabbitMQContainer đơn node đủ chứng minh TTL/DLX/redelivery/metrics, nhưng **không** chứng minh quorum leader failover hoặc cluster resilience; dùng cluster lab thật cho các bài kiểm thử lỗi node.

### 13.4. Test thời gian bất đồng bộ không flaky

**Không nên**:

~~~java
Thread.sleep(1000);
assertEquals(1, metricCounter.count());
~~~

Thay bằng một điều kiện quan sát được với timeout hữu hạn:

~~~java
await().atMost(java.time.Duration.ofSeconds(15))
    .pollInterval(java.time.Duration.ofMillis(100))
    .untilAsserted(() -> {
        // Kiểm tra business completion đã commit và Timer count.
        assertEquals(1L, businessE2eTimer.count());
    });
~~~

Đoạn sau giả định test có dependency **Awaitility** và biến `businessE2eTimer` đã được inject. **Đừng** dùng `basicGet` trên queue test cùng lúc với listener thật để thăm dò message age; hành động đó thay đổi trạng thái delivery và làm kết quả sai.

## 14. Các lỗi phổ biến khi đo message age và E2E

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Dùng `messages_ready` làm latency | Count không có đơn vị thời gian | Ghi timestamp và Timer/histogram |
| Lấy `head_message_timestamp` là broker enqueue time | Đây là publisher timestamp property, có thể thiếu hoặc chỉ hiện khi paged-in | Xem giới hạn metric; đo thêm trong ứng dụng |
| Tính E2E từ producer publisher confirm | Broker ACK không phải business commit | Kết thúc tại DB commit/downstream outcome |
| Trừ `nanoTime` giữa hai services | Monotonic clock không chia sẻ mốc tuyệt đối | Dùng epoch UTC đã đồng bộ cho cross-host |
| Dùng AMQP timestamp như milliseconds | AMQP timestamp có độ phân giải giây | Dùng custom header/event timestamp epoch ms |
| Reset occurredAt mỗi lần retry | Làm E2E giảm giả | Giữ timestamp event gốc bất biến |
| Ghi E2E khi listener mới nhận | Bỏ qua DB/API processing | Ghi sau durable commit |
| Ghi nhiều success samples khi redelivery | Duplicate méo count và P95 | Idempotent consumer, một completion/eventId |
| Lấy average thay P99 | Che tail latency | Histogram, percentile đúng cửa sổ |
| Tính trung bình P95 của các pods | Percentiles không cộng tuyến tính | Tổng bucket rates trước `histogram_quantile` |
| Chỉ dùng success samples cho SLO | Không thấy event bị treo/mất | Dùng durable incomplete/deadline-miss tracking |
| Thấy metric absent mà coi age = 0 | Head timestamp có thể thiếu/unpaged | Phân biệt missing signal với queue khỏe |
| Lấy ready = 0 làm “xong hết” | Có thể unacked, outbox, unroutable, DLQ, TTL | Kiểm tra end-to-end completion và tất cả queues |
| Trộn replay stream vào live SLO | Retained data có thể cũ hợp lệ | Phân loại traffic mode và offset lag |
| Gắn eventId/orderId vào Prometheus label | Cardinality tăng theo số event, gây tốn RAM/CPU | Đưa IDs vào logs/traces |
| Dùng `Thread.sleep` xác nhận TTL/retry | Scheduler và broker không chính xác từng ms | Await event/condition với timeout |
| Bật observation rồi cộng timers cũ | Có thể đo cùng operation hai lần | Chọn một cơ chế metric và đặt tên rõ |
| Đọc body bằng Management `Get messages` trên production | Có thể consume/ACK/requeue dữ liệu | Dùng passive metrics/structured logs |

## 15. Bài thực hành tự hoàn thành

### Lab A — Chuẩn hóa timestamp

1. Chốt hợp đồng `eventId`, `occurredAtEpochMs` và `app-published-at-ms`.
2. Ghi sự kiện trong outbox cùng transaction tạo đơn, không reset `occurredAt` khi relay retry.
3. Publish vào `orders.events.x` với timestamp property AMQP và header epoch milliseconds.
4. Consumer đọc lại header, kiểm tra đơn vị, tính event age tại delivery.
5. Tạo event timestamp bị lệch 12 giây vào tương lai và kiểm tra invalid counter; không ghi duration âm.

**Đạt:** giải thích được nguồn gốc từng timestamp và sự khác nhau giữa wall-clock với monotonic duration.

### Lab B — E2E Timer và Prometheus

1. Dùng `MessagingTimingMetrics` và `TimedInventoryListener` với repository mock/lab có commit synchronous.
2. Gửi ít nhất 100 events đủ điều kiện, dùng nhiều mức delay (ví dụ 100 ms, 500 ms, 2 s) được điều khiển bởi test infrastructure.
3. Kiểm tra `/actuator/prometheus` có `messaging_business_e2e_seconds_bucket`, `_count`, `_sum` phù hợp.
4. Dùng `histogram_quantile` tính P50, P95, P99 và so với số liệu test.
5. Đo consumer processing Timer, giải thích khi nào E2E tăng do queue wait, khi nào do DB.

**Đạt:** chỉ ghi một E2E sample cho mỗi event mới commit, không ghi thêm khi duplicate delivery.

### Lab C — Message chưa hoàn tất

1. Dừng Inventory consumer trong môi trường test, tiếp tục tạo Orders events và publisher confirms.
2. Quan sát `messages_ready` tăng và **business incomplete age** tăng theo event gốc.
3. Kiểm tra E2E histogram **không có sample mới** khi consumer dừng.
4. Thiết lập một alert theo overdue event IDs hoặc durable pending count; xác nhận nó vẫn báo động khi histogram im lặng.
5. Bật lại consumer, xác nhận message được xử lý và đo E2E bao gồm thời gian chờ.

**Đạt:** không nhầm “no latency samples” với “latency đã về 0”.

### Lab D — Retry, DLX, replay và phân tích

1. Tạo một event cố tình fail hai lần rồi thành công sau retry delay.
2. Giữ `eventId`/`occurredAt` không đổi qua DLX; kiểm tra E2E tính đủ toàn bộ delay.
3. Tạo poison event đi parking; kiểm tra nó **không** xuất hiện như E2E success.
4. Replay cùng eventId sau khi đã commit; duplicate counter tăng nhưng business effect không lặp.
5. Nếu dùng stream, chạy consumer từ offset cũ, kiểm tra offset lag và tách replay metric khỏi live SLO.
6. Dùng trace/eventId/log để tái hiện chuỗi nguyên nhân của một event chậm.

**Đạt:** biết đo đúng business latency trong một hệ thống có retry và nhận diện cửa sổ mất/trùng message.

### Câu hỏi tự đánh giá

1. Tại sao publisher confirm ACK không chứng minh Inventory đã cập nhật database?
2. Vì sao `messages_ready=0` có thể xảy ra khi người dùng vẫn chờ dữ liệu?
3. `head_message_timestamp` lấy từ đâu và có những giới hạn nào?
4. Khi producer retry sau 10 phút, nên giữ hay reset `occurredAt`?
5. Trường `timestamp` của AMQP 0-9-1 dùng đơn vị gì?
6. Tại sao không thể trừ `System.nanoTime()` của producer và consumer trên hai hosts?
7. Nếu không có success samples vì consumer chết, P95 dashboard sẽ biểu hiện ra sao? Alert nào phát hiện?
8. Làm sao tính P95 gộp nhiều pods đúng cách?
9. Retry queue TTL 30 giây có nên được tính vào business E2E không, và khi nào cần một SLO khác?
10. Tại sao `eventId` dùng cho idempotency/log nhưng **không** dùng làm Prometheus label?

## 16. Tài liệu tham khảo

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue ready/unacked, publish/deliver rates, node alarms, ưu tiên metric thụ động.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, `/metrics`, `/metrics/detailed`, group metrics, overhead và hướng dùng dashboards.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues`, `head_message_timestamp` và giới hạn khi message không paged-in.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): timestamp là thuộc tính application-provided, message IDs, publisher confirms và returns.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ranh giới xác nhận broker và consumer processing.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiration và độ trễ expire không chính xác từng mili-giây.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): lý do `x-death`, retry/DLX và dead-letter failures.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): publisher confirms, delivery limit, delayed deliveries, leader và majority.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only log, retention và offset semantics.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): `RabbitTemplate` và listener observations, tracing, hạn chế batch.
- [Spring AMQP — Micrometer Observation Metrics/Spans](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): định danh observation metrics và span attributes.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `publishPercentileHistogram`, buckets, server-side percentile và SLO boundaries.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): đo duration, count, time units và monotonic timing.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram quantile, SLA và tính percentiles gộp.
- [OpenTelemetry — Semantic Conventions for Messaging](https://opentelemetry.io/docs/specs/semconv/messaging/): spans, context propagation và các thuộc tính cho messaging operations.

> **Ghi nhớ:** **Độ trễ nghiệp vụ thật = thời điểm commit kết quả − thời điểm nghiệp vụ phát sinh**, có bao gồm outbox, network, chờ queue, retry và xử lý consumer theo SLO đã định nghĩa. Queue depth/`head_message_timestamp` là các tín hiệu quan sát broker, **không** thay thế mốc commit. Muốn đo đúng, hãy giữ `eventId`/`occurredAt` bất biến, đồng bộ đồng hồ, ghi histogram sau commit, dùng P95/P99 và **đếm cả event quá hạn chưa hoàn tất** để không bỏ sót thất bại im lặng.
