# Quan sát confirm latency, returns và số lần gửi thất bại trong RabbitMQ

Một service Spring Boot ghi log `RabbitTemplate.convertAndSend(...) returned successfully` không có nghĩa message đã được lưu an toàn trong queue. Lệnh gửi AMQP 0-9-1 thường bất đồng bộ: ứng dụng có thể ghi bytes vào socket rồi mất kết nối; exchange có thể tồn tại nhưng không có binding; hoặc một quorum queue đang bầu leader mới khiến publisher confirm đến chậm. Nếu dashboard chỉ đếm số lần gọi hàm gửi, nhóm vận hành có thể nhìn thấy “100% publish thành công” trong khi nghiệp vụ ở consumer không nhận đủ sự kiện.

Để quan sát publisher đáng tin cậy, cần kết hợp **độ trễ xác nhận (publisher confirm latency)**, **message bị trả về (publisher returns)**, **lỗi gửi và kết quả không xác định**, cùng những chỉ số từ RabbitMQ broker. Bài này thuộc chương **Quan sát hệ thống** của module RabbitMQ, tập trung vào Java Client, Spring AMQP, Micrometer, Prometheus và Grafana. Ví dụ áp dụng cho giao thức **AMQP 0-9-1** và tham chiếu RabbitMQ 4.x; các giao thức khác có cơ chế settlement/ack riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **publish attempt**, **publisher confirm ACK/NACK**, **mandatory return**, **timeout**, lỗi đồng bộ và kết quả **UNKNOWN**.
- Giải thích vì sao **ACK vẫn có thể đến sau một `basic.return`** và không đồng nghĩa message đã tới queue mong muốn.
- Định nghĩa đúng **confirm latency**, đo bằng đồng hồ đơn điệu và quan sát p50/p95/p99 theo cửa sổ thời gian.
- Dùng `confirm.select`, publish sequence number, callbacks và `multiple` trong RabbitMQ Java Client để theo dõi từng message đang chờ confirm.
- Dùng `CorrelationData`, correlated publisher confirms/returns và `RabbitTemplate` trong Spring AMQP.
- Thiết kế Micrometer counters, timers/histograms, gauges với **low-cardinality tags** và không rò rỉ dữ liệu nhạy cảm.
- Đọc chỉ số RabbitMQ Prometheus cho published, confirmed, unroutable returned và dropped; biết giới hạn so sánh các bộ đếm.
- Viết dashboard/PromQL và cảnh báo theo latency, return rate, UNKNOWN outcome, pending confirms và lỗi kết nối.
- Thực hành routing key sai, exchange không tồn tại, broker mất kết nối, node đang chịu resource alarm và leader failover.
- Tạo runbook để phân biệt lỗi topology, queue/quorum, hạ tầng mạng, overload và lỗi ứng dụng.

## 2. Phân biệt các kết quả của một lần publish

Publisher gửi message `eventId=E1` tới exchange `orders.events` với routing key `orders.created`. Hãy xem đây là **một lần thử gửi vật lý**; cùng logical event E1 có thể có nhiều lần thử khi retry.

```mermaid
flowchart TD
    S["Publisher: send E1"] --> VALID{"Validate + encode<br/>thành công?"}
    VALID -->|"Không"| LOCAL["Local failure<br/>chưa cố publish"]
    VALID -->|"Có"| WRITE["AMQP basic.publish"]
    WRITE --> EX{"Exchange tồn tại?"}
    EX -->|"Không"| CLOSED["Protocol channel error<br/>channel bị đóng"]
    EX -->|"Có"| ROUTE{"Có queue/alternate route<br/>nhận message?"}
    ROUTE -->|"Không + mandatory=true"| RET["basic.return<br/>NO_ROUTE"]
    ROUTE -->|"Không + mandatory=false"| DROP["Unroutable drop"]
    RET --> ACK1["Publisher confirm ACK<br/>vẫn có thể xảy ra"]
    DROP --> ACK1
    ROUTE -->|"Có"| QUEUE["Queue xử lý publish"]
    QUEUE --> CF{"Confirm tới publisher?"}
    CF -->|"ACK"| GOOD["Accepted by broker<br/>theo queue semantics"]
    CF -->|"NACK"| NACK["Broker NACK"]
    CF -->|"Timeout / mất link"| UNKNOWN["UNKNOWN<br/>có thể broker đã nhận"]
```

Publisher confirms là giao thức xác nhận từ **broker tới producer**; consumer acknowledgements là xác nhận **consumer đã xử lý delivery**. Hai cơ chế độc lập. Xác nhận publisher không chứng minh listener chạy thành công, database đã commit hay business event đã hoàn tất. <https://www.rabbitmq.com/docs/confirms>

### 2.1. Bốn tình huống phải phân biệt

| Tình huống | `basic.return`? | Publisher confirm? | Ý nghĩa |
| --- | --- | --- | --- |
| Exchange hợp lệ, message vào queue | Không, nếu route hợp lệ | **ACK** sau khi broker/queue chấp nhận | Publish được broker tiếp nhận theo semantics của queue |
| Exchange hợp lệ, **không route**, `mandatory=true` | **Có**, thường `NO_ROUTE` | **ACK** vẫn có thể đến sau return | Broker đã xử lý publish nhưng **không có queue nhận theo tuyến này** |
| Exchange hợp lệ, không route, `mandatory=false` | Không | **ACK** vẫn có thể đến | Message có thể bị drop hoặc được xử lý bởi alternate exchange; **không biết lỗi từ return** |
| Exchange không tồn tại | Không theo đường NO_ROUTE thông thường | Channel bị đóng vì lỗi protocol; có thể thiếu confirm | **Không** kết luận là mandatory return |
| Broker không xử lý thành công vì lỗi nội bộ | Không bắt buộc | **NACK** trong một số trường hợp ngoại lệ | Broker không nhận trách nhiệm cho publish đó |
| Mất connection hoặc hết deadline khi chờ | Có thể đã return/ACK nhưng client chưa thấy | **Không rõ** | Không biết chắc broker nhận hay chưa; retry có thể tạo duplicate |

**Sai lầm phổ biến:** `confirmAck == true` được đếm ngay thành “delivered”. Một message **unroutable** có thể được broker ACK; muốn biết đường routing có hoạt động, publisher phải bật `mandatory=true`, thu thập **returned messages**, kiểm tra bindings và/hoặc alternate exchange.

### 2.2. Thời điểm confirm phụ thuộc queue

Với message **persistent** tới **durable queue**, RabbitMQ chờ xử lý lưu trữ tương ứng trước khi gửi ACK publisher. Với **quorum queue**, ACK phụ thuộc việc message được đa số replica chấp nhận theo mô hình quorum. Confirm cho một message không route được có thể rất nhanh, vì exchange chỉ xác định không có queue cần nhận. <https://www.rabbitmq.com/docs/confirms>

Do đó một p95 confirm latency thấp **không mặc nhiên tốt** nếu phần lớn message thực ra bị trả về hoặc drop. Cần luôn đặt biểu đồ latency bên cạnh **return rate, drop rate và trạng thái queue/quorum**.

## 3. Định nghĩa chính xác các phép đo

**Một lần thử gửi** là một attempt: từ khi ứng dụng chuẩn bị publish tới lúc nhận kết quả hoặc timeout. **Logical event** là dữ liệu nghiệp vụ, ví dụ `eventId=E1`; một event có thể có hai attempt khi producer không nhận confirm và retry.

| Metric logic | Định nghĩa | Tầng thu thập | Đơn vị |
| --- | --- | --- | --- |
| `publish_attempt_total` | Số lần ứng dụng cố publish | Producer | Counter |
| `publish_preflight_error_total` | Thất bại khi validate/serialize **trước publish** | Producer | Counter |
| `publisher_confirm_ack_total` | Số **message** nhận publisher ACK | Producer hoặc broker | Counter |
| `publisher_confirm_nack_total` | Số message nhận publisher NACK | Producer | Counter |
| `publisher_return_total` | Số message bị `basic.return` | Producer hoặc broker | Counter |
| `publisher_unroutable_dropped_total` | Message unroutable bị drop khi không mandatory | Broker | Counter |
| `publisher_send_exception_total` | Lỗi trong đường gọi publish | Producer | Counter |
| `publisher_confirm_timeout_total` | Message chưa có kết quả trước deadline | Producer | Counter |
| `publisher_unknown_outcome_total` | Attempt kết thúc **không xác định** do connection loss/timeout | Producer | Counter |
| `publisher_confirm_latency_seconds` | Thời gian từ bắt đầu gửi đến khi **nhận ACK/NACK** | Producer | Histogram/timer |
| `publisher_inflight` | Số message đang chờ confirm | Producer | Gauge |
| `publisher_oldest_inflight_age_seconds` | Tuổi lớn nhất của pending confirm | Producer | Gauge |
| `publisher_retry_total` | Số attempt **do retry** | Producer | Counter |
| `publisher_routed_success_total` | ACK và không có return/route error theo contract | Producer | Counter |

Các tên `publisher_*` ở bảng là **instrumentation do ứng dụng tự đặt**, **không phải bộ metric RabbitMQ có sẵn**. RabbitMQ có các broker counters riêng được nêu ở phần Prometheus.

### 3.1. Công thức confirm latency

```text
send_started_ns  = monotonic_clock_now() ngay trước basicPublish
confirmed_ns     = monotonic_clock_now() trong publisher ACK/NACK callback
confirm_latency  = confirmed_ns - send_started_ns
```

Sử dụng `System.nanoTime()` trong Java để lấy **elapsed duration**; không trừ `System.currentTimeMillis()` vì đồng hồ hệ thống có thể chỉnh khi NTP/time sync. Không dùng timestamp `occurredAt` của event để đo confirm latency, vì đó là **tuổi sự kiện** chứ không phải độ trễ xác nhận publish.

Thời gian đo từ producer bao gồm queueing trong ứng dụng, I/O client, network RTT, xử lý exchange/queue/replication và callback scheduling tùy vị trí đặt mốc; đây là **end-to-end publisher-observed confirm latency**, **không phải** số đo fsync/disk riêng của RabbitMQ. Muốn khoanh vùng broker vs mạng, kết hợp metrics server (disk/network/alarms/quorum) và application timer.

### 3.2. Histogram và percentiles

Khi có hàng nghìn message mỗi giây, average có thể che đuôi dài. Ví dụ minh họa:

| Chỉ số | Giá trị giả định | Diễn giải |
| --- | ---: | --- |
| p50 | 12 ms | Nửa số confirms hoàn thành trong 12 ms |
| p95 | 80 ms | 95% trong 80 ms |
| p99 | 450 ms | 1% cuối có độ trễ rất cao |
| max | 2.100 ms | Một số attempt rất chậm |
| Timeout ≥ 5 s | 40 lần/10 phút | Cần điều tra pending và trạng thái UNKNOWN |

**Không suy ra timeout = NACK.** Timeout nghĩa là **chưa biết kết quả**. Nếu broker đã ghi message nhưng frame ACK mất, producer gửi lại có thể tạo message duplicate. Việc này đòi `eventId` ổn định, inbox/idempotency ở consumer và hoặc outbox ở producer.

Percentile phải tính trên **histogram có cửa sổ đo rõ ràng**, không lấy trung bình p95 của từng instance. Khi dùng Prometheus, dùng `histogram_quantile` từ **cộng rate bucket** của tất cả instance cần tổng hợp.

## 4. Mô hình dữ liệu telemetry và trạng thái

Một event có thể tạo nhiều tín hiệu. Để không đếm trùng hoặc mất dấu, hãy theo dõi **attempt ID** riêng với logical `eventId`.

```mermaid
flowchart LR
  B["Business eventId E1"] --> A1["Attempt #1<br/>seq=17 / channel X"]
  B --> A2["Attempt #2<br/>seq=4 / channel Y"]
  A1 --> T1["Timed out / UNKNOWN"]
  A2 --> T2["ACK + routed"]
  A1 -. "Broker thực tế có thể đã nhận" .-> D["Potential duplicate at consumer"]
  A2 --> D
  D --> I["Consumer inbox<br/>unique eventId=E1"]
```

**Sequence number do confirm mode tạo là theo từng channel**, bắt đầu từ 1 và không phải global ID. Khi connection/channel được tạo lại, số thứ tự có thể lặp. Trong log/metrics, không dùng `publishSeqNo` làm khóa duy nhất giữa các instance/channels. Ghép `publisher instance + channel generation + seqNo` nếu cần chẩn đoán, nhưng **không dùng những giá trị này làm Prometheus label** vì cardinality sẽ tăng vô hạn.

### 4.1. State machine khuyến nghị

| Sự kiện nhận được | Kết quả attempt | Có thể coi là “routed success”? |
| --- | --- | --- |
| ACK, không ghi nhận return, topology đúng | `ACK_ROUTED` | Có, trong phạm vi broker routing |
| `basic.return` rồi ACK | `RETURNED_CONFIRMED` | **Không** |
| NACK | `NACKED` | **Không** |
| Channel close/protocol error khi còn outstanding | `UNKNOWN_OR_FAILED` | Không |
| Deadline quá hạn, chưa có confirm | `TIMEOUT_UNKNOWN` | Không |
| Validation lỗi trước khi gọi publish | `FAILED_BEFORE_SEND` | Không |
| Lỗi khi gọi `basicPublish`, không biết frame đã đi tới đâu | `SEND_EXCEPTION_UNKNOWN` | Không |

Nếu có alternate exchange, message không route trên exchange ban đầu **có thể được alternate exchange route thành công**, nên việc không có return cần được diễn giải theo routing contract thực tế. Nếu contract đòi message đến **một queue cụ thể**, các tín hiệu publish chỉ cho biết broker routing đã xử lý; cần thêm topology checks và quan sát queue/consumer để chứng minh đúng điểm đến.

## 5. Kiến trúc thu thập tín hiệu

```mermaid
flowchart TB
    APP["Java / Spring Publisher"] -->|"basic.publish"| MQ["RabbitMQ"]
    MQ -->|"basic.ack / basic.nack"| APP
    MQ -->|"basic.return (mandatory)"| APP
    APP --> PM["Micrometer:<br/>counters, timers, gauges"]
    MQ --> BE["rabbitmq_prometheus<br/>broker metrics"]
    PM --> PROM["Prometheus scrape"]
    BE --> PROM
    PROM --> GRAF["Grafana:<br/>latency + errors + routing"]
    PROM --> ALERT["Alertmanager / On-call"]
    APP --> LOG["Structured logs / traces<br/>eventId, exchange, route group"]
    MQ --> BLOG["Broker logs / management"]
    LOG --> RCA["Root cause analysis"]
    BLOG --> RCA
```

Không chỉ thu metric từ RabbitMQ: broker thường **không biết** thời điểm ứng dụng bắt đầu serialize, callback bị chậm bao lâu, deadline và ý nghĩa nghiệp vụ của `eventId`. Ngược lại, chỉ nhìn log ứng dụng cũng không biết exchange/queue đã nhận bao nhiêu message, broker đang memory alarm hay queue/quorum đang mất member.

### 5.1. Đặt tên, labels và cardinality

**Nhãn tốt:** `service`, `environment`, `cluster`, `vhost` (nếu số vhost được quản lý), `exchange_group`, `outcome` = {ack, returned, nack, unknown}, `reason_class` thuộc tập nhỏ được chuẩn hóa.

**Không đặt vào labels:** `eventId`, `orderId`, `correlationId`, dynamic `routingKey` chứa customer ID, `messageId`, Java exception message tùy ý, queue tạm `amq.gen-*`, toàn bộ URL/broker credentials. Dùng chúng trong **log/tracing có kiểm soát**, không tạo hàng triệu chuỗi metric thời gian.

Quy tắc phân biệt:

- **Metric** trả lời “có bao nhiêu, chậm bao lâu, đang tăng hay giảm?”.
- **Structured log** giúp tìm “event E1 bị return vì `NO_ROUTE` trên exchange nào?”.
- **Trace** theo hành trình producer → queue → consumer, với propagation phù hợp và sampling.
- **Broker counters** dùng đối chiếu, không thay unique event audit hoặc business success.

### 5.2. Số lần gửi thất bại không phải một counter duy nhất

Nên tách ít nhất:

1. `FAILED_BEFORE_SEND`: không đụng RabbitMQ, ví dụ JSON serialization/validation lỗi.
2. `SEND_EXCEPTION_UNKNOWN`: exception trong `basicPublish`/`RabbitTemplate`, trạng thái broker có thể chưa rõ.
3. `NACKED`: broker xác nhận **không** chấp nhận message.
4. `RETURNED_CONFIRMED`: publish được ACK nhưng **không route theo contract**.
5. `TIMEOUT_UNKNOWN`/`CONNECTION_LOST_UNKNOWN`: chờ confirm quá hạn hoặc channel chết khi còn pending.

Một dashboard “failed rate” có thể tổng hợp nhóm 1, 3 và 4, nhưng phải hiển thị nhóm **UNKNOWN** riêng, vì nếu gom UNKNOWN thành NACK sẽ dẫn tới retry hoặc xử lý mất/trùng không chính xác.

## 6. Metric phía RabbitMQ broker: Prometheus và Management UI

RabbitMQ có plugin `rabbitmq_prometheus` cung cấp số liệu lâu dài phù hợp để scrape bằng Prometheus. Management UI hữu ích để kiểm tra nhanh, nhưng không nên là hệ thống lưu trữ chỉ số lịch sử duy nhất.

### 6.1. Bật plugin trên broker lab

```bash
# Chỉ thực hiện trên RabbitMQ broker/cluster lab đã được phép quản trị.
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics -s listeners

# Cổng HTTP Prometheus mặc định thường dùng 15692.
# Chỉ truy cập từ localhost/mạng giám sát được bảo vệ.
curl --fail --silent http://localhost:15692/metrics
```

Ví dụ cấu hình nếu cần đổi port:

```ini
# rabbitmq.conf — chỉ là ví dụ trong môi trường thử nghiệm.
prometheus.tcp.port = 15692
```

**Bảo mật:** Cổng exporter có thể tiết lộ tên vhost, exchanges, queues và tài nguyên. Không mở trực tiếp ra Internet; dùng mạng nội bộ, TLS/authentication hoặc gateway theo hạ tầng monitoring. Ở cluster nhiều node, scrape **từng node RabbitMQ** với labels phân biệt instance/node, không chỉ scrape một node rồi coi đó là dữ liệu của toàn cluster.

### 6.2. Ba endpoint có phạm vi khác nhau

| Endpoint | Đặc tính | Khi nên dùng |
| --- | --- | --- |
| `/metrics` | Mặc định xuất metric **aggregated**, chi phí thấp | Overview node/cluster |
| `/metrics/per-object` | Xuất metric chi tiết trên từng đối tượng, có thể rất tốn tài nguyên | Chỉ khi quy mô nhỏ/thật cần |
| `/metrics/detailed?family=exchange_metrics` | Chỉ xuất nhóm metric chi tiết được yêu cầu | Theo dõi published/confirmed/unroutable ở exchange |

Endpoint `/metrics/detailed` **mặc định không trả nhóm metric nào** nếu không cung cấp `family`. Có thể lọc thêm theo vhost để giảm chi phí scrape:

```bash
# Thử trên node RabbitMQ được phép truy cập exporter:
curl --fail --silent \
  'http://localhost:15692/metrics/detailed?family=exchange_metrics&vhost=orders'
```

Với vhost `/`, phải URL-encode tên vhost trong query string. Trong Prometheus scrape config nên dùng `params`, không phải một URL thủ công có credentials hoặc giá trị nhạy cảm trong Git.

### 6.3. Các counters broker quan trọng

RabbitMQ 4.4 tài liệu Prometheus định nghĩa nhóm `exchange_metrics`:

| Metric từ `/metrics/detailed` | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_exchange_messages_published_total` | Số message publish tới exchange |
| `rabbitmq_detailed_exchange_messages_confirmed_total` | Số publish được broker xác nhận |
| `rabbitmq_detailed_exchange_messages_unroutable_returned_total` | Số message mandatory bị trả về vì không route được |
| `rabbitmq_detailed_exchange_messages_unroutable_dropped_total` | Số message không mandatory, unroutable và bị drop |

Nhóm `channel_metrics` còn có `rabbitmq_detailed_channel_messages_unconfirmed` cho số publish chưa được xác nhận trên channel; nhóm `connection_churn_metrics` có `rabbitmq_detailed_connections_opened_total`, `rabbitmq_detailed_channels_opened_total` và những metric đóng tương ứng.

**Tránh suy diễn sai từ metrics:**

- `confirmed_total` **không** phải số message đến một queue cụ thể hoặc consumer đã commit.
- `unroutable_returned_total` chỉ có khi publisher dùng **mandatory** và message thực sự bị return; một hệ thống `mandatory=false` có thể có **dropped** dù return bằng 0.
- Một lần publish có thể được counted ở **published** và **confirmed** và **unroutable returned**; ba counters **không phải các nhóm rời nhau**.
- Cân nhắc exchange → nhiều queues: số message **đi vào queues** có thể cao hơn số publish vào exchange vì fan-out; không so trực tiếp hai bộ đếm rồi gắn nhãn “duplicate”.
- Khi broker restart, counter có thể reset; dùng `rate(...)`/`increase(...)` thay cho lấy chênh lệch thô.
- Nếu exporter chưa scrape `/metrics/detailed`, những metric có prefix `rabbitmq_detailed_*` **sẽ không tự xuất hiện** trong Prometheus dù plugin hoạt động.

Nguồn: <https://www.rabbitmq.com/docs/prometheus>.

### 6.4. Mẫu Prometheus scrape cho detailed exchange metrics

```yaml
scrape_configs:
  - job_name: rabbitmq-exchange-detailed
    metrics_path: /metrics/detailed
    params:
      family: [exchange_metrics]
      vhost: [orders]
    static_configs:
      - targets:
          - rabbit-a1.internal:15692
          - rabbit-a2.internal:15692
          - rabbit-a3.internal:15692
```

Đây là **ví dụ cấu hình scrape** chứ không phải cấu hình thật của cluster. Trên production nên dùng service discovery, giới hạn mạng, nhãn cluster và xác thực/TLS phù hợp. Đừng bật tất cả detailed metric families cho hàng chục nghìn queue/channel nếu không cần; chi phí serialize và số time series có thể rất lớn.

## 7. Java Client: theo dõi async confirms đúng từng sequence

Với RabbitMQ Java Client, trình tự chuẩn:

1. Mở connection/channel chuyên dụng để publish.
2. Gọi `channel.confirmSelect()` trước khi gửi.
3. Đăng ký **confirm listener** cho ACK/NACK và **return listener**.
4. Trước mỗi publish, lấy `channel.getNextPublishSeqNo()` và lưu thời điểm bắt đầu/`eventId` vào map **theo sequence number**.
5. Publish với `mandatory=true` nếu contract cần route vào ít nhất một queue.
6. Khi nhận confirm, xóa những pending entry được xác nhận; tính duration và phân loại kết quả.
7. Khi quá deadline hoặc channel bị đóng, đánh dấu **UNKNOWN** cho những message chưa có kết luận và đưa sang cơ chế recovery có giới hạn.

### 7.1. Confirm có thể ACK nhiều message một lần

RabbitMQ gửi một `basic.ack` có `deliveryTag=42` và `multiple=true`: nghĩa là **mọi publisher sequence chưa được xác nhận tới và gồm số 42** trên **cùng channel** được ACK. Nếu code chỉ xóa entry `42`, các entry `1..41` có thể treo mãi trong map và gauge inflight tăng sai.

Ngược lại, `multiple=false` chỉ xác nhận sequence cụ thể. Confirm có thể đến không đúng thứ tự publish, nên không được dựa vào việc listener callback luôn tuần tự theo sequence.

### 7.2. Một lớp publisher có Micrometer telemetry

Ví dụ Java 17+, dependency `com.rabbitmq:amqp-client` và `io.micrometer:micrometer-core`. Trong app Spring Boot, `MeterRegistry` có thể được inject từ Actuator/Prometheus registry. Đoạn code dưới đây chỉ minh họa một **publisher chuyên dụng, một thread gọi `publish`, một channel**; cần thêm retry scheduler/outbox và shutdown quản lý vòng đời để dùng production.

**`ObservedPublisher.java`**

```java
package example.rabbitmq.observability;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ObservedPublisher {
    private record Pending(
            String eventId,
            long startedNs,
            AtomicBoolean returned) {}

    private final Channel channel;
    private final MeterRegistry metrics;

    // Sequence number chỉ có ý nghĩa trong channel instance hiện tại.
    private final ConcurrentNavigableMap<Long, Pending> pending =
            new ConcurrentSkipListMap<>();

    // basic.return không mang publish sequence number; tương quan bằng
    // messageId duy nhất trong phạm vi những message đang outstanding.
    private final ConcurrentHashMap<String, Pending> byMessageId =
            new ConcurrentHashMap<>();

    public ObservedPublisher(Channel channel, MeterRegistry metrics)
            throws IOException {
        this.channel = channel;
        this.metrics = metrics;

        channel.confirmSelect();
        channel.addConfirmListener(
                (sequence, multiple) -> settle(sequence, multiple, true),
                (sequence, multiple) -> settle(sequence, multiple, false));

        channel.addReturnListener((replyCode, replyText, exchange,
                routingKey, props, body) -> {
            String id = props.getMessageId();
            Pending p = id == null ? null : byMessageId.get(id);
            if (p != null) {
                p.returned().set(true);
            }
            metrics.counter("app.rabbitmq.publisher.returns",
                    "code", Integer.toString(replyCode)).increment();
            // Log có kiểm soát: id, exchange, routing group, replyCode.
            // Không log raw body hoặc credentials ở đây.
        });

        channel.addShutdownListener(cause -> {
            // Có thể broker đã nhận publish; mọi entry còn lại là UNKNOWN,
            // KHÔNG tự phân loại thành NACK hay "message chắc chắn mất".
            pending.forEach((seq, p) -> {
                if (pending.remove(seq, p)) {
                    byMessageId.remove(p.eventId(), p);
                    outcome("unknown_channel_closed");
                }
            });
        });

        Gauge.builder("app.rabbitmq.publisher.inflight",
                pending, ConcurrentNavigableMap::size)
                .register(metrics);
    }

    // Chỉ gọi tuần tự trên MỘT publish thread với channel này.
    public synchronized void publish(String eventId,
            String exchange, String routingKey, byte[] body)
            throws IOException {
        if (eventId == null || eventId.isBlank()) {
            metrics.counter("app.rabbitmq.publisher.preflight.errors")
                    .increment();
            throw new IllegalArgumentException("eventId required");
        }

        Pending p = new Pending(
                eventId, System.nanoTime(), new AtomicBoolean());
        if (byMessageId.putIfAbsent(eventId, p) != null) {
            throw new IllegalStateException(
                    "Same eventId already outstanding");
        }

        long sequence = channel.getNextPublishSeqNo();
        pending.put(sequence, p);
        metrics.counter("app.rabbitmq.publisher.attempts").increment();

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        try {
            channel.basicPublish(
                    exchange, routingKey, true, props, body);
        } catch (IOException | RuntimeException e) {
            // Dù API ném lỗi, không khẳng định frame chưa từng đến broker.
            if (pending.remove(sequence, p)) {
                byMessageId.remove(eventId, p);
                outcome("unknown_send_exception");
            }
            throw e;
        }
    }

    private void settle(long sequence, boolean multiple, boolean ack) {
        if (multiple) {
            while (true) {
                var first = pending.firstEntry();
                if (first == null || first.getKey() > sequence) {
                    break;
                }
                if (pending.remove(first.getKey(), first.getValue())) {
                    complete(first.getValue(), ack);
                }
            }
        } else {
            Pending p = pending.remove(sequence);
            if (p != null) {
                complete(p, ack);
            }
        }
    }

    private void complete(Pending p, boolean ack) {
        byMessageId.remove(p.eventId(), p);
        String state = !ack ? "nack"
                : p.returned().get() ? "returned_confirmed"
                : "ack_routed";

        outcome(state);
        long elapsedNs = System.nanoTime() - p.startedNs();
        Timer.builder("app.rabbitmq.publisher.confirm.latency")
                .tag("outcome", state)
                .publishPercentileHistogram()
                .register(metrics)
                .record(elapsedNs, TimeUnit.NANOSECONDS);
    }

    private void outcome(String state) {
        metrics.counter("app.rabbitmq.publisher.outcomes",
                "outcome", state).increment();
    }
}
```

Mã minh họa thể hiện đúng ba việc: **ACK/NACK qua confirm sequence**, **returns qua messageId** và **timer bắt đầu ngay trước publish**. `returned_confirmed` là một kết quả **routing failure** dù broker confirm ACK.

### 7.3. Giới hạn có chủ đích của ví dụ

- Một `Channel` không nên được nhiều publisher thread dùng đồng thời. Method `synchronized` chỉ bảo vệ những caller thông qua **chính instance này**, không bảo vệ khi code khác giữ reference của channel và publish trực tiếp.
- `getNextPublishSeqNo()` phải được lấy **trước `basicPublish`** trên cùng channel confirm mode. Sequence có thể khởi động lại khi channel thay mới.
- `basic.return` không chứa publish sequence number; ví dụ ghép bằng `messageId` duy nhất trong số outstanding. Nếu nhiều attempt đồng thời có **cùng eventId**, cần thêm **attempt ID riêng trong message properties/headers** để tương quan không mơ hồ.
- Code đang dùng `messageId` làm correlation ID để đơn giản hóa. Trong production, **logical eventId** nên ổn định qua retry, còn **attemptId** có thể khác giữa các attempt; lưu cả hai, truyền attemptId ở header chuẩn nội bộ.
- `basic.return` được gửi trước confirm tương ứng theo semantics của RabbitMQ. Với nhiều channels/callbacks, không trộn hai streams nếu chưa đảm bảo correlation.
- `pending` và `byMessageId` phải có **giới hạn số entry**, timeout sweeper và recovery/outbox để không giữ vô hạn khi confirm chậm. Code trên **chưa triển khai timeout sweeper**; gauge chỉ quan sát được vấn đề.
- Tránh làm I/O đồng bộ, ghi database hay retry publish trực tiếp trong confirm/return callback; chuyển công việc qua executor/bounded queue để không chặn đường xử lý mạng.
- Nếu channel đóng, kết quả những message chưa xác định vẫn là **UNKNOWN**; code có thể ghi nhận outcome nhưng không tự gửi lại. Lập quy trình reconcile và retry giữ nguyên logical event ID.
- Việc `mandatory=true` không bảo đảm một **queue cụ thể** đã nhận, nhất là có alternate exchange. Kiểm tra topology và business contract của destination.

### 7.4. Điều gì xảy ra khi returns là 0 nhưng broker dropped > 0?

Nếu một phiên bản publisher chưa bật `mandatory=true`, message không route sẽ bị drop/alternate route **không được gửi `basic.return`**. Khi đó:

```text
publisher_returns_total  = 0
broker_unroutable_dropped = tăng
publisher_confirm_ack    = vẫn tăng
```

Đây là lý do dashboard cần nhìn **cả counters ở broker** và cấu hình của publisher. Một tỷ lệ ACK cao có thể che việc gửi sai routing key trong thời gian dài.

## 8. Spring Boot/Spring AMQP: đo confirm latency bằng `CorrelationData`

Phần lớn ứng dụng Java dùng `RabbitTemplate` qua Spring AMQP. Từ Spring AMQP 2.2+, `CorrelationData.getFuture()` là `CompletableFuture<CorrelationData.Confirm>`. Nó cho phép lấy confirm theo từng publish và đối chiếu message được return mà không phải tự quản lý map publisher sequence.

### 8.1. Bật confirms, returns và mandatory

Ví dụ **Spring Boot 3.5.x / RabbitMQ AMQP 0-9-1**:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: observability_lab
    # Username/password qua secret/env, không hard-code credentials.
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-service
```

Phụ thuộc thường có `spring-boot-starter-amqp`, `spring-boot-starter-actuator` và `micrometer-registry-prometheus` theo BOM của **Spring Boot 3.x**. Với **Spring Boot 4.x**, starter RabbitMQ AMQP 0-9-1 là `spring-boot-starter-rabbitmq`, không nhầm với AMQP 1.0; các property `spring.rabbitmq.*` cho RabbitMQ 0-9-1 vẫn là nhóm cấu hình tương ứng.

| Property | Tác dụng |
| --- | --- |
| `publisher-confirm-type: correlated` | Bật confirms theo từng `CorrelationData`, không chỉ simple |
| `publisher-returns: true` | Cho phép Spring nhận returned message |
| `template.mandatory: true` | Bật `mandatory` cho publish qua RabbitTemplate |
| `management.endpoints.web.exposure...` | Xuất metric ứng dụng theo Actuator khi được phép |

**Chỉ bật `mandatory` không đủ.** Cần `publisher-returns=true` và cơ chế callback hoặc `CorrelationData.getReturn()` để thực sự xử lý message bị trả về. **Chỉ bật returns cũng không đủ** nếu publisher không gửi mandatory message.

### 8.2. Ví dụ publisher có phân loại result và Micrometer

**`OrderEventPublisher.java`** (Spring Boot 3.5.x, Java 17+; `RabbitTemplate` đã được auto-configured với các property trên):

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

@Component
public final class OrderEventPublisher {

    public record PublishResult(String outcome, String reason) {}

    private final RabbitTemplate rabbit;
    private final MeterRegistry metrics;

    public OrderEventPublisher(
            RabbitTemplate rabbit, MeterRegistry metrics) {
        this.rabbit = rabbit;
        this.metrics = metrics;
    }

    // JSON payload đã được serialize/validate từ trước.
    public CompletableFuture<PublishResult> publish(
            String eventId, String routingKey, byte[] jsonBody) {

        // CorrelationData ID là ID của ATTEMPT, không phải logical event ID.
        // Vì E1 có thể được retry nhiều lần, mỗi attempt cần correlation riêng.
        CorrelationData correlation = new CorrelationData(
                UUID.randomUUID().toString());

        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId); // E1 ổn định qua các lần retry.
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        Message message = new Message(jsonBody, props);

        long startedNs = System.nanoTime();
        metrics.counter("app.rabbitmq.publisher.attempts").increment();

        try {
            rabbit.send("orders.events", routingKey, message, correlation);
        } catch (RuntimeException ex) {
            // Exception trong đường gửi chưa chứng minh broker không nhận.
            metrics.counter("app.rabbitmq.publisher.outcomes",
                    "outcome", "unknown_send_exception").increment();
            return CompletableFuture.completedFuture(
                    new PublishResult(
                            "unknown_send_exception",
                            ex.getClass().getSimpleName()));
        }

        // Deadline là giới hạn chờ phía app; không biến timeout thành NACK.
        return correlation.getFuture()
                .orTimeout(10, TimeUnit.SECONDS)
                .handle((confirm, error) -> {
                    String outcome;
                    String reason = "";

                    if (error != null) {
                        outcome = "unknown_timeout_or_channel_close";
                        reason = error.getClass().getSimpleName();
                    } else if (!confirm.isAck()) {
                        outcome = "nack";
                        reason = confirm.getReason() == null
                                ? "" : confirm.getReason();
                    } else if (correlation.getReturn() != null) {
                        outcome = "returned_confirmed";
                        reason = "unroutable";
                    } else {
                        outcome = "ack_routed";
                    }

                    metrics.counter("app.rabbitmq.publisher.outcomes",
                            "outcome", outcome).increment();

                    // Không thêm timeout vào confirm latency histogram:
                    // timeout là một quan sát bị kiểm duyệt (censored).
                    if (error == null) {
                        Timer.builder("app.rabbitmq.publisher.confirm.latency")
                                .tag("outcome", outcome)
                                .publishPercentileHistogram()
                                .register(metrics)
                                .record(System.nanoTime() - startedNs,
                                        TimeUnit.NANOSECONDS);
                    }
                    return new PublishResult(outcome, reason);
                });
    }
}
```

**Điểm quan trọng về `CorrelationData`:**

- `CorrelationData` cần ID **riêng cho mỗi attempt** nếu muốn tương quan returns đáng tin; logical event ID vẫn giữ nguyên trong body/message properties.
- Với `publisher-confirm-type=correlated` và returns được bật, `correlation.getReturn()` được điền **trước khi** future nhận confirm tương ứng theo contract của Spring AMQP; vì vậy sau ACK có thể kiểm tra `getReturn()` rồi mới kết luận.
- Khi `confirm.isAck()==false`, đó là publish NACK hoặc framework báo lỗi channel, không phải routing return.
- `orTimeout(...)` đặt timeout trên chính future; **broker có thể vẫn ACK sau deadline**. App đã đánh dấu UNKNOWN không nên tự thay thành “chắc chắn thất bại”. Với app có outbox, thực hiện trạng thái/reconciliation riêng, không xóa event khi chưa có kết quả an toàn.
- Ví dụ tối giản trả về `PublishResult`, chưa lưu pending vào durable store và chưa đưa vào bounded retry queue. Nếu production không thể mất event khi process crash, dùng **transactional outbox** để lưu ý định publish và chỉ đánh dấu sent sau confirm **ACK mà không return**, với idempotency downstream.
- Trong Spring AMQP, `RabbitTemplate` có callback returns/confirm **toàn template** và mỗi loại chỉ hỗ trợ một callback. Đăng ký nhiều component cạnh tranh `setReturnsCallback` có thể ghi đè telemetry hoặc business handling. Dùng một thành phần sở hữu callback hoặc dùng `CorrelationData` như trên.

### 8.3. Không đánh đồng tự động Observation của Spring với metric này

Spring Boot/Spring AMQP có tích hợp Micrometer Observation/tracing, ví dụ `spring.rabbitmq.template.observation-enabled=true` ở những phiên bản hỗ trợ. Observation có thể theo dõi **thao tác RabbitTemplate.send** và span context, nhưng **không bảo đảm duration của span kết thúc chính xác lúc broker publisher confirm đến**. Muốn có **confirm latency** đúng nghĩa, phải có correlation và đo tới ACK/NACK như ví dụ.

Nếu bật cả tracing và metrics tự định nghĩa, tránh đặt hai timer khác nghĩa với cùng một tên. Có thể đặt:

```text
rabbitmq.template.send.duration       = thời gian gọi phương thức gửi
app.rabbitmq.publisher.confirm.latency = thời gian chờ broker confirm
app.rabbitmq.publisher.outcomes        = phân loại ACK/RETURN/NACK/UNKNOWN
```

Đây là **tên logic minh họa**: kiểm tra tên meter thực tế trong phiên bản Spring Boot/Micrometer của bạn; không khẳng định `rabbitmq.template.send.duration` luôn là meter được framework phát ra.

## 9. PromQL/Grafana: đo những gì trên một dashboard?

Một dashboard hữu ích nên cho thấy **volume**, **confirmed latency**, **routing failures**, **unknown outcomes**, **tài nguyên broker** và **consumer/business output** trong cùng time range.

### 9.1. PromQL phía ứng dụng (ví dụ Micrometer)

Các metric sau giả định ứng dụng có `ObservedPublisher` hoặc `OrderEventPublisher` ở trên và một Prometheus-compatible MeterRegistry:

**Publish attempt rate / giây:**

```promql
sum(rate(app_rabbitmq_publisher_attempts_total[5m]))
```

**Publisher ACK-routed rate / giây:**

```promql
sum(rate(app_rabbitmq_publisher_outcomes_total{
  outcome="ack_routed"
}[5m]))
```

**Return count và return ratio trong 5 phút:**

```promql
sum(increase(app_rabbitmq_publisher_outcomes_total{
  outcome="returned_confirmed"
}[5m]))
```

```promql
sum(rate(app_rabbitmq_publisher_outcomes_total{
  outcome="returned_confirmed"
}[5m]))
/
clamp_min(sum(rate(app_rabbitmq_publisher_attempts_total[5m])), 1e-9)
```

**NACK hoặc UNKNOWN rate:**

```promql
sum by (outcome) (
  rate(app_rabbitmq_publisher_outcomes_total{
    outcome=~"nack|unknown.*"
  }[5m])
)
```

**Confirm p95 và p99 (tính từ histogram):**

```promql
histogram_quantile(
  0.95,
  sum by (le, outcome) (
    rate(app_rabbitmq_publisher_confirm_latency_seconds_bucket[5m])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by (le, outcome) (
    rate(app_rabbitmq_publisher_confirm_latency_seconds_bucket[5m])
  )
)
```

**Số outstanding confirms:**

```promql
sum(app_rabbitmq_publisher_inflight)
```

Những tên Prometheus ở trên tương ứng cách Micrometer thường chuyển các meter Java dạng dấu chấm sang snake_case, `Timer` sang `_seconds_bucket` và `Counter` sang `_total`. **Hãy kiểm tra `/actuator/prometheus` thực tế**: naming convention của registry, prefix và tags có thể khác.

### 9.2. PromQL phía RabbitMQ broker

Sau khi scrape `/metrics/detailed?family=exchange_metrics`:

```promql
# Tốc độ publish vào exchange (mọi node scrape được):
sum by (exchange) (
  rate(rabbitmq_detailed_exchange_messages_published_total[5m])
)
```

```promql
# Tốc độ broker confirmed publish:
sum by (exchange) (
  rate(rabbitmq_detailed_exchange_messages_confirmed_total[5m])
)
```

```promql
# Tốc độ message mandatory bị return:
sum by (exchange) (
  rate(rabbitmq_detailed_exchange_messages_unroutable_returned_total[5m])
)
```

```promql
# Tốc độ unroutable bị drop khi mandatory=false:
sum by (exchange) (
  rate(rabbitmq_detailed_exchange_messages_unroutable_dropped_total[5m])
)
```

Ở PromQL thật, label `exchange`/`vhost` hoặc `cluster` phụ thuộc target/relabelling và phiên bản exporter; kiểm tra series thực tế trước khi sao chép dashboard. **Không cộng một metric đã aggregated ở mỗi node như thể mỗi node đều mang cùng cluster total**: đọc semantic endpoint/labels để tránh đếm trùng.

### 9.3. Không lấy Published − Confirmed để tính mất message một cách đơn giản

Ví dụ trong 1 phút:

```text
published = 10 000
confirmed = 9 980
returned = 25
dropped = 0
```

Không thể suy ra “20 message đã mất”:

- Một số publisher confirms có thể đang **in-flight** và đến ở phút tiếp theo.
- `returned` có thể nằm **trong** tập `confirmed`, không phải một nhóm để cộng/trừ cơ học.
- Broker/producer counters có thời điểm ghi nhận khác nhau, có reset và scraping interval khác.
- Message có thể routed vào **nhiều queues**, còn queue consumer lag có thể tiếp tục sau confirm.

Muốn biết **mất logical event**, cần audit `eventId` được gửi/được confirm/được consumer xử lý hoặc dữ liệu outbox/inbox, kết hợp queue/DLQ/replay. Counters là tín hiệu giám sát và điều tra, không phải phép đối soát từng event.

## 10. Thiết kế cảnh báo và SLO cho publisher

Không có ngưỡng p99/rate áp dụng cho mọi RabbitMQ deployment. Một quorum queue chạy cross-AZ, disk persistence và publisher traffic lớn có đường latency khác một classic queue lab nhỏ. Đặt threshold theo **SLO nghiệp vụ**, benchmark baseline và failure budget.

| Tín hiệu | Ngưỡng **giả định để thử lab** | Mức độ | Hành động |
| --- | --- | --- | --- |
| Return rate | `> 0` cho exchange nghiệp vụ không cho phép unroutable trong 5 phút | Cao | Kiểm routing key, bindings, topology, mandatory |
| Unroutable dropped | `> 0` trong 5 phút | Cao | Kiểm publisher chưa bật mandatory và alternate exchange |
| NACK rate | `> 0` kéo dài | Cao | Kiểm broker errors, queue/quorum và node logs |
| UNKNOWN/timeout | `> 10` attempt/5 phút | Cao | Kiểm connection, publisher confirms, outbox/retry |
| p99 confirm latency | `> 500 ms` 10 phút | Cảnh báo điều tra | So baseline, disk, quorum, network, workload |
| Inflight confirms | `> 1.000` / instance liên tục | Cảnh báo | Kiểm pending age, callbacks, publisher throughput |
| Connection/channel churn | Tăng bất thường so baseline | Cảnh báo | Connection pool, reconnect storms, channel leak |
| Broker resource alarm | Bất kỳ alarm thật nào không phục hồi | Cao | Kiểm memory/disk, flow control |

**Những con số ở bảng không phải SLO RabbitMQ khuyến nghị chung.** Với hệ thống thanh toán, một mandatory return có thể cần page ngay; với một topic exchange cho phép event bỏ qua nếu không có subscriber, số return có thể không áp dụng.

### 10.1. Ví dụ Prometheus alerting rule

```yaml
groups:
  - name: rabbitmq-publisher-observability
    rules:
      - alert: OrderPublisherUnroutable
        expr: |
          sum(rate(app_rabbitmq_publisher_outcomes_total{
            outcome="returned_confirmed"
          }[5m])) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Publisher trả về message không route được"

      - alert: OrderPublisherUnknownOutcomes
        expr: |
          sum(increase(app_rabbitmq_publisher_outcomes_total{
            outcome=~"unknown.*"
          }[5m])) > 10
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Nhiều publish attempts chưa rõ kết quả"
```

Đây là **mẫu cú pháp**: trong hệ thống thực tế nên lọc theo `service`/`cluster`/`environment` có nhãn phù hợp, tránh một service nhiều lưu lượng làm cảnh báo của service khác bị gộp. Alert cần có runbook link, owner/team, quy tắc silence và chống alert storm.

### 10.2. Cảnh báo khi không còn traffic?

`rate(return_total) == 0` không có nghĩa hệ thống khỏe: có thể publisher **không gửi được bất kỳ message nào**. Bổ sung:

- Publisher attempts rate thấp bất thường so với workload dự kiến.
- Outbox pending và **tuổi event chưa gửi lâu nhất** tăng.
- Không có confirms trong khi inflight tăng.
- Ứng dụng probe end-to-end hoặc synthetic transaction trong môi trường phù hợp.
- Consumer/business throughput giảm dù broker báo confirmed.

Một dashboard vận hành tốt phải phát hiện cả **error spikes** lẫn tình trạng **im lặng bất thường**.

## 11. Chẩn đoán chậm confirm: tìm đúng điểm nghẽn

Độ trễ xác nhận publisher là kết quả của nhiều thành phần nối tiếp:

```mermaid
flowchart LR
    APP["App encode / scheduling"] --> SOCKET["Client channel + TCP/TLS"]
    SOCKET --> ROUTE["Exchange routing"]
    ROUTE --> Q["Queue leader / storage"]
    Q --> REPL["Quorum replication hoặc disk"]
    REPL --> ACK["Broker ACK"]
    ACK --> CALLBACK["Client callback thread"]
```

Không nên thay đổi publisher batch size hoặc timeout chỉ vì một lần p99 cao. Trước hết xác định có **return/UNKNOWN** không, rồi kiểm broker và consumer.

### 11.1. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Dấu hiệu bổ sung | Hành động ưu tiên |
| --- | --- | --- | --- |
| ACK nhiều, return tăng | Sai routing key, thiếu binding hoặc queue bị xóa | `NO_ROUTE`, broker unroutable returned | So exchange, queue, bindings và mandatory |
| ACK nhiều, broker dropped tăng nhưng return = 0 | `mandatory=false` | Broker unroutable dropped | Sửa cấu hình returns, xét alternate exchange |
| `basicPublish` ném lỗi, channel đóng | Exchange không tồn tại, `PRECONDITION_FAILED` hoặc I/O | Broker channel exception/log | Không tiếp tục dùng channel đã đóng; sửa topology |
| NACK bất thường | Broker không xử lý publish do lỗi nội bộ | NACK callback, server logs | Điều tra queue/node/cluster, giữ event để retry |
| Confirm latency tăng nhưng return ổn định | Disk/fsync, quorum replication, network, flow control | Disk I/O, quorum member lag, resource alarm | So node metrics và topology |
| Inflight tăng, confirm rate giảm | Broker tắc nghẽn, publisher quá nhanh, network stall, callback bị chặn | Pending age tăng, network RTT | Backpressure, giới hạn outstanding, điều tra link |
| Timeout tăng khi broker failover | Leader election/reconnect | Channel shutdown, connection churn | Chờ recovery, retry có giới hạn theo event ID |
| p99 tăng nhưng p50 bình thường | Tail latency từ disk batch, một AZ chậm, một node nóng | Per-node metrics/latency breakdown | Điều tra node/queue type cụ thể |
| ACK thấp nhưng consumer backlog lớn | Consumer chậm không trực tiếp quyết định confirm | Queue ready/unacked tăng; publish vẫn ACK | Phân biệt producer acceptance với consumer processing |
| Callback metrics im lặng sau deploy | Confirm mode chưa bật hoặc callback handler mất | Attempt tăng, outstanding tăng, không có confirm | Kiểm `confirm.select`, Spring correlated config |
| Metric return 0 nhưng người dùng báo thiếu sự kiện | Non-mandatory drop, sai exchange, consumer failure | Broker dropped, DLQ, audit IDs | Tái dựng luồng end-to-end |

### 11.2. Một quy trình điều tra theo thứ tự

1. **Khoanh thời gian**: bắt đầu lúc nào, instance/service/exchange/vhost nào?
2. **Xác minh attempt volume**: có message được gửi không, hay producer đã chết trước publish?
3. **Xem phân loại outcome**: `ACK_ROUTED`, `RETURNED_CONFIRMED`, `NACKED` và `UNKNOWN`.
4. **Kiểm latency percentiles và inflight**: p95/p99 tăng, oldest pending bao nhiêu?
5. **So metrics broker**: exchange published/confirmed/returned/dropped, node disk/RAM alarms, queue/quorum health.
6. **Kiểm topology**: exchange có tồn tại, type/routing key/bindings/alternate exchange có đúng không?
7. **Kiểm client**: reconnect, channel churn, TLS/DNS, cache/pool, timeout và callback executor.
8. **Kiểm consumer/DLQ** nếu publish đã được broker chấp nhận: business commit có thành công không?
9. **Khoanh event IDs** bằng logs/audit, quyết định retry/replay với idempotency.
10. **Đánh giá sau khắc phục**: confirm p99, UNKNOWN rate, return count và business delivery có phục hồi?

### 11.3. Vì sao disk, quorum và node alarm làm latency tăng?

Publisher confirm cho persistent message routed đến durable queue phản ánh tiến độ broker lưu dữ liệu; quorum queue cần majority chấp nhận. Khi disk bận, node thiếu I/O, replication qua mạng chậm hoặc leader election, confirm có thể đến muộn hoặc không đến trước timeout của app. <https://www.rabbitmq.com/docs/confirms>

RabbitMQ có **memory/disk alarms** và connection blocking để bảo vệ node khi thiếu tài nguyên. Khi connection bị blocked, client có thể gửi rất chậm, write timeout hoặc fail; cần quan sát trạng thái blocked/unblocked và disk/memory metrics thay vì chỉ tăng application timeout. <https://www.rabbitmq.com/docs/alarms>

Không cố tạo disk alarm trên production để tái hiện: dùng broker lab hoặc fault-injection environment có cơ chế phục hồi và cách ly.

## 12. Kiểm thử telemetry bằng kịch bản có kiểm soát

Các bài lab sau dùng một broker/vhost **riêng**, không đụng tới queue chứa dữ liệu thật. Có thể chạy RabbitMQ qua Testcontainers hoặc broker lab. Mục tiêu là **xác minh tín hiệu**, không chỉ thử publish cho có.

### 12.1. Chuẩn bị topology

Giả sử vhost `observability_lab` có một topic exchange và một queue:

```java
// Chạy với Channel trên broker lab, vhost observability_lab.
channel.exchangeDeclare("orders.events", "topic", true);
channel.queueDeclare("orders.events.received", true, false, false, null);
channel.queueBind("orders.events.received",
        "orders.events", "orders.created");
```

Thiết lập một publisher **dedicated channel** bật `confirmSelect` và có return listener, hoặc dùng Spring Boot properties ở phần 8. Nếu theo dõi queue depth, tạm thời **không mở consumer** để message ở queue, rồi dọn queue lab sau thí nghiệm.

### 12.2. Case A — publish thành công, có route

1. Publish một JSON với routing key `orders.created` và `mandatory=true`.
2. Bật publisher confirms; chờ ACK với deadline hữu hạn.
3. Assert **không có return** cho attempt; broker queue có message đúng ID.
4. Kiểm `publish_attempt_total` tăng 1, `ack_routed` tăng 1, `returned_confirmed` không tăng.
5. Quan sát histogram confirm latency có sample cho ACK.

### 12.3. Case B — exchange có thật nhưng không có binding

1. Giữ exchange `orders.events` nhưng publish với `routingKey=orders.not-matched`.
2. Dùng `mandatory=true` và đăng ký return listener.
3. **Kỳ vọng:** Nhận `basic.return` (`NO_ROUTE`), rồi broker vẫn có thể gửi publisher **ACK**.
4. Đếm **một** attempt outcome `returned_confirmed`, không đếm `ack_routed`.
5. Broker metric `rabbitmq_detailed_exchange_messages_unroutable_returned_total` tăng nếu được scrape đúng.
6. Test này là bằng chứng **ACK không đồng nghĩa routed**.

**Spring AMQP JUnit 5 test minh họa** (yêu cầu broker Testcontainers và topology đã tạo):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

@SpringBootTest
class UnroutableConfirmIT {
    private final RabbitTemplate template;

    @Autowired
    UnroutableConfirmIT(RabbitTemplate template) {
        this.template = template;
    }

    @Test
    void mandatoryUnroutableIsReturnedButCanBeAcked()
            throws Exception {
        // RabbitMQ Testcontainers, existing exchange và mandatory returns
        // phải được cấu hình trong test ApplicationContext trước khi chạy.
        CorrelationData cd = new CorrelationData(
                UUID.randomUUID().toString());
        template.convertAndSend(
                "orders.events", "orders.unmatched",
                "sample", cd);

        var confirm = cd.getFuture().get(10, TimeUnit.SECONDS);
        assertTrue(confirm.isAck());
        assertNotNull(cd.getReturn(), "Expected basic.return for NO_ROUTE");
        assertEquals("NO_ROUTE", cd.getReturn().getReplyText());
    }
}
```

**Điều kiện cần:** `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`, exchange đã tồn tại, route không match bất kỳ queue/alternate exchange nào. `@SpringBootTest` và `@Autowired` giải quyết injection, nhưng ứng dụng vẫn cần cấu hình RabbitMQ Testcontainers hoặc broker lab và khai báo topology fixture trước khi chạy.

### 12.4. Case C — publish non-mandatory bị drop

1. Publish với routing key `orders.unmatched` nhưng **mandatory=false**.
2. Broker có thể vẫn confirm ACK; không gửi return.
3. Metric phía app phân loại theo ACK thành công sẽ **không đủ để phát hiện drop**, trong khi `rabbitmq_detailed_exchange_messages_unroutable_dropped_total` tăng.
4. Khôi phục `mandatory=true` và bảo đảm production có return handler khi cần guaranteed routing.

### 12.5. Case D — exchange không tồn tại

1. Publish vào `exchange=orders.missing` với `mandatory=true` trên **channel riêng của lab**.
2. **Kỳ vọng:** Broker phát lỗi channel kiểu `NOT_FOUND` và đóng channel.
3. Đếm channel shutdown/protocol error, đánh dấu pending confirms là `UNKNOWN_OR_FAILED` theo kết quả quan sát; **không** mặc định có `NO_ROUTE` return.
4. **Không tái sử dụng channel đã đóng**; mở channel mới sau khi sửa exchange/bindings.

### 12.6. Case E — broker timeout/connection mất

1. Publish message persistent có `eventId` vào queue test.
2. Dùng network fault injection hoặc dừng broker **sau khi ứng dụng bắt đầu publish nhưng trước khi nhận confirm** (lab mới, không phải cluster production).
3. Ghi rõ kết quả: đã có ACK, NACK hay **UNKNOWN** trước khi mất link?
4. Với UNKNOWN, **không kết luận message mất**. Khôi phục broker rồi đối chiếu queue/audit ID, nếu retry giữ nguyên `eventId` và consumer phải dedupe.
5. Kiểm `unknown_*` counter và pending gauge; sau recovery không được để orphan pending mãi.

### 12.7. Case F — confirm latency tăng dưới tải

1. Tạo baseline với một publisher, queue durable và batch messages persistent.
2. Tăng tốc độ publish **có giới hạn** hoặc thay đổi queue type trong lab; không ép disk hết chỗ.
3. Thu histogram, confirm throughput, inflight và broker disk I/O / quorum metrics.
4. So p50/p95/p99 khi dùng `waitForConfirmsOrDie` từng message với async confirms/batching; kỹ thuật **chờ tuần tự từng message** thường giảm throughput mạnh.
5. Kiểm không được lấy tốc độ ACK cao làm bằng chứng consumer đã xử lý event.

### 12.8. Bảng kỳ vọng test

| Scenario | `ACK` | `RETURN` | Channel đóng | Outcome chính |
| --- | :---: | :---: | :---: | --- |
| Valid exchange + matching queue | Có | Không | Không | `ack_routed` |
| Valid exchange + no route + mandatory | Có thể/có theo broker | **Có** | Không | `returned_confirmed` |
| Valid exchange + no route + non-mandatory | Có thể/có | Không | Không | Broker `unroutable_dropped` |
| Exchange không tồn tại | Không kỳ vọng confirm bình thường | Không | **Có** | `unknown/channel_error` |
| Mất link trước confirm | Không rõ | Không rõ | Có thể | `unknown` |
| Quorum leader failover | Có thể trễ/timeout | Không nếu route đúng | Có thể | Latency tail và retry |

Hãy kiểm chứng từng kết quả bằng **logs + app metrics + broker metrics + trạng thái queue**, không chỉ một assertion trên phương thức gửi.

## 13. Retry và kết quả UNKNOWN: đếm đúng, gửi lại an toàn

Trong messaging phân tán, **không nhận được confirm** có ít nhất hai khả năng: broker chưa ghi message hoặc broker đã ghi message nhưng frame ACK không đến được publisher. Nếu ứng dụng **bỏ luôn message** vì tưởng đã gửi, có thể mất nghiệp vụ. Nếu ứng dụng **gửi lại không có idempotency**, có thể xử lý trùng.

### 13.1. Mô hình trạng thái một logical event

```mermaid
flowchart TD
    NEW["Outbox/event E1: PENDING"] --> SEND["Attempt #1 publish"]
    SEND --> CF{"ACK + không return?"}
    CF -->|"Có"| SENT["MARK SENT<br/>sau broker confirm"]
    CF -->|"Return"| ROUTE["Routing failure<br/>repair topology / quarantine"]
    CF -->|"NACK"| RETRY["Retryable failure<br/>backoff + limit"]
    CF -->|"Timeout/lost connection"| UNCERTAIN["UNKNOWN<br/>broker có thể đã nhận"]
    UNCERTAIN --> RECON["Reconcile / retry<br/>giữ nguyên eventId E1"]
    RETRY --> SEND2["Attempt #2"]
    RECON --> SEND2
    SEND2 --> CF2{"ACK + route?"}
    CF2 -->|"Có"| SENT
    CF2 -->|"Không"| RETRY
    SENT --> INBOX["Consumer idempotency<br/>unique E1"]
```

**Một logical event `E1` có thể sinh nhiều attempts.** Hãy có hai cấp metric:

| Cấp | Key | Metric |
| --- | --- | --- |
| Attempt | `attemptId` duy nhất cho mỗi lần gửi | attempts/ACK/return/NACK/timeout/latency |
| Logical event | `eventId` ổn định qua retry | pending/confirmed/failed permanently, tuổi event cũ nhất, số lần retry |

Một hệ thống retries 3 lần cho một event nhưng chỉ đếm `publish_success_total=1` có thể che tỷ lệ lỗi lớn. Ngược lại, broker publish rate có thể gồm **tất cả 3 attempts** dù chỉ một logical event cần xử lý.

### 13.2. Chiến lược khi mỗi loại lỗi xuất hiện

| Kết quả | Hành động ứng dụng | Có cần retry? |
| --- | --- | --- |
| `FAILED_BEFORE_SEND` | Sửa dữ liệu/serializer, quarantine nếu không hợp lệ | Không retry mù quáng với payload sai |
| `RETURNED_CONFIRMED` | So exchange/bindings/routing; xử lý lỗi topology hoặc nghiệp vụ | Chỉ khi routing đã sửa |
| `NACKED` | Điều tra broker, retry có giới hạn và backoff | Có thể sau khi broker ổn định |
| `SEND_EXCEPTION_UNKNOWN` | Đối chiếu `eventId` và retry có idempotency | Có, theo chính sách at-least-once |
| `TIMEOUT_UNKNOWN` | Giữ outbox pending, đợi reconnect/confirm nếu còn, rồi reconcile | Có thể; chấp nhận duplicate |
| `ACK_ROUTED` | Đánh dấu ý định publish đã hoàn tất theo contract | Không retry cùng attempt |

Trường hợp publisher confirm ACK nhưng consumer vẫn lỗi là **luồng khác**: xử lý retry/DLQ ở consumer. Không cho producer tự gửi cùng sự kiện liên tục chỉ vì bảng business không cập nhật tức thì; điều đó dễ tạo bão duplicate.

### 13.3. Tại sao cần giới hạn inflight?

Nếu tốc độ publish 5.000 message/s nhưng broker chỉ xác nhận 4.000 message/s, pending tăng khoảng **1.000 message/s**. Sau 60 giây có thể có 60.000 pending entries giữ `eventId`/payload/timestamp trong RAM.

Một publisher bền vững cần:

- Giới hạn số message outstanding bằng semaphore/bounded work queue hoặc batching window.
- Khi chạm giới hạn, áp dụng **backpressure** lên producer upstream hoặc persist outbox và dừng gửi tạm.
- Theo dõi `publisher_inflight` và **age lớn nhất** của pending. Pending count thấp không đủ nếu chỉ một message bị treo lâu.
- Có deadline và một sweeper dọn pending đúng cách: timeout thành UNKNOWN, không tạo lặp outcome metric khi late callback đến.
- Khi reconnect, tạo **channel generation** mới, không ghép confirm sequence cũ vào channel mới.
- Retry theo exponential backoff + jitter; có circuit breaker khi broker/resource alarm.

Không giữ toàn bộ message body lớn trong map pending chỉ để log. Nếu có outbox bền vững, lưu `eventId`/attempt metadata để callback tham chiếu đến dữ liệu ở store, giới hạn heap usage.

## 14. Runbook khi dashboard phát cảnh báo

### 14.1. Lệnh điều tra broker hữu ích

```bash
# Trên RabbitMQ node có quyền vận hành:
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels name user vhost connection

# Trên vhost lab hoặc vhost được phép quan sát:
rabbitmqctl list_exchanges -p observability_lab name type durable
rabbitmqctl list_bindings -p observability_lab \
  source_name destination_name routing_key
rabbitmqctl list_queues -p observability_lab \
  name type messages_ready messages_unacknowledged
```

Kiểm Management UI: Connections có bị `blocked`/`blocking` không, Channels có tăng churn không, exchange bindings có match routing key, queue/quorum có leader và member khỏe không. Trên cluster nhiều node, kiểm các node liên quan, không chỉ node mà dashboard mặc định đang mở.

### 14.2. Runbook A — returns tăng, confirms vẫn ACK

1. Lấy **eventId/attemptId** từ structured logs và `replyCode`/`replyText` (ví dụ `NO_ROUTE`), tránh in payload nhạy cảm.
2. Kiểm publisher có dùng đúng `exchange`, `routingKey` và `mandatory=true`.
3. Xác minh exchange tồn tại và loại exchange (`direct`, `topic`, `headers`) đúng hợp đồng.
4. Kiểm bindings queue và headers/routing patterns; queue có bị xóa hoặc sai vhost không?
5. Nếu dùng alternate exchange, xác định đường route thay thế được phép không.
6. Sửa topology theo quy trình được phê duyệt; **chỉ replay** message sau khi xác nhận đường đích hợp lệ.
7. Theo dõi return rate giảm, ACK-routed tăng, consumer nhận và xử lý event mới thành công.

### 14.3. Runbook B — confirm p99 tăng, in-flight tăng

1. So p50/p95/p99 theo service instance, node, exchange group và queue type (nếu instrumented).
2. Xem broker disk free, fsync/write I/O, resource alarms, network RTT và quorum members.
3. Kiểm blocked connection events; nếu broker bị memory/disk alarm, ưu tiên giải phóng/backpressure, **không** chỉ tăng timeout.
4. Kiểm ứng dụng có gửi tuần tự `waitForConfirmsOrDie` cho từng message không, callback có đang bị blocking I/O không.
5. Kiểm channel/connection churn và publisher factory cache; xác nhận không mở connection per message.
6. Giảm concurrency/prefetch của publisher/bridge nếu đang gây quá tải, giữ nguồn event trong outbox.
7. Chỉ sau khi có baseline mới điều chỉnh batch/inflight/timeouts và đo lại end-to-end business latency.

### 14.4. Runbook C — UNKNOWN tăng đột ngột

1. Xem connection exceptions, channel shutdown, TLS/DNS, broker restart/failover, heartbeat và log resource alarms.
2. Đừng vội đánh dấu tất cả message là FAILED; **broker có thể đã nhận một phần**.
3. Giữ các event chưa confirm ở store có thể replay, không xóa `eventId`.
4. Chờ broker ổn định; xác định retry theo exponential backoff và giới hạn max attempts.
5. Consumer downstream phải có inbox/unique constraint để không tạo side effect nhiều lần.
6. Đối chiếu logical IDs sau sự cố và kiểm pending/outbox trở về trạng thái bình thường.

### 14.5. Quan sát blocked/unblocked connection

Java Client hỗ trợ callback khi RabbitMQ chặn publisher vì memory/disk alarm:

```java
import com.rabbitmq.client.BlockedListener;

// Sau khi mở connection publisher:
connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) {
        // Ghi metric/structured log; reason có thể chứa text không ổn định.
        // Gắn label "blocked", không dùng nguyên reason làm label.
        metrics.counter("app.rabbitmq.publisher.connection.events",
                "event", "blocked").increment();
    }

    @Override
    public void handleUnblocked() {
        metrics.counter("app.rabbitmq.publisher.connection.events",
                "event", "unblocked").increment();
    }
});
```

`metrics` là `MeterRegistry` của ứng dụng. Trong triển khai thật, có thể cần thêm method khai báo `throws IOException` theo interface/version client, và phải kiểm thread-safety của callback. Các notifications báo **connection bị block**, không đại diện cho publisher confirm per message.

## 15. Những anti-pattern khi theo dõi publisher

### 15.1. Coi `send()` không ném exception là success

Một `basicPublish`/`RabbitTemplate.send` có thể hoàn thành phần ghi phía client trước khi broker confirm. **Đừng xóa outbox record** chỉ vì hàm gửi trả về; kiểm correlated confirm và returns.

### 15.2. Đếm `basic.return` là publisher NACK

Return là **tín hiệu routing**. Broker có thể ACK chính message đó sau return, vì exchange đã xử lý publish. Phân biệt `returned_confirmed` với `nack`, không tính chúng thành hai message lỗi riêng nếu cùng một attempt.

### 15.3. Suy ra không có lỗi vì return = 0

Với `mandatory=false`, message unroutable có thể bị drop và **không có return**; broker có metric riêng cho dropped. Với alternate exchange, message có thể đi tuyến khác và không return. Cần hiểu contract và topology đích.

### 15.4. Đo “confirm latency” bằng thời gian gọi API

`RabbitTemplate.send` trả về không đồng nghĩa confirm đã đến. Đo `System.nanoTime()` từ trước publish đến callback/future confirmed, không đo chỉ quanh method call rồi đặt tên confirm latency.

### 15.5. Dùng average thay vì histogram

Average 20 ms có thể che p99 2 giây. Thu histogram percentiles và pending age, tách traffic/quorum type có ý nghĩa nhưng không tăng cardinality quá mức.

### 15.6. Đặt `eventId` trong Prometheus labels

Mỗi event tạo time series mới, dẫn đến bùng nổ cardinality, RAM và chi phí lưu trữ. `eventId`, `orderId`, dynamic routing key cần ở log/trace có kiểm soát, **không phải metric labels**.

### 15.7. Bỏ qua `multiple` của confirm listener

Một ACK có `multiple=true` có thể xác nhận hàng trăm pending publish. Nếu chỉ xóa sequence cuối, gauge inflight tăng mãi; timeout giả và retry trùng xuất hiện.

### 15.8. Dùng chung một `Channel` trên nhiều publisher thread

AMQP frames có thể bị interleave và correlation sequence sai. Dùng channel-per-publisher worker hoặc connection/channel pool được quản lý, không tự khóa bất kỳ chỗ nào rồi coi đã an toàn.

### 15.9. Coi timeout là message chắc chắn không được lưu

Connection có thể đứt **sau khi broker đã commit nhưng trước khi ACK đến client**. Gửi lại theo eventId/idempotency, không tạo UUID mới mỗi retry. Không dùng một counter “nack_or_timeout” duy nhất để làm quyết định nghiệp vụ.

### 15.10. Giữ callback blocking hoặc lỗi callback mà không quan sát

Ghi database hoặc gọi HTTP ngay trong confirm callback làm callback chậm, histogram từ caller có thể bị kéo dài và pending map tích lũy. Theo dõi callback executor saturation/errors, đẩy công việc sang bounded executor hoặc outbox-state worker.

### 15.11. Không phân biệt producer ACK với consumer/business ACK

Broker đã nhận persistent message không chứng minh consumer xử lý thành công. Dashboard của luồng critical cần cả producer confirms, queue health, consumer acknowledgements/DLQ và **business commit audit**.

### 15.12. Nhân đôi metrics khi kết quả đến muộn

Một attempt đã được đánh dấu `TIMEOUT_UNKNOWN`, rồi late ACK tới. Nếu cả hai callback đều tăng `attempt_terminal_total` độc lập, “tổng outcome” lớn hơn số attempts và gây hiểu nhầm. Dùng state transition atomic / idempotent metric completion, ghi late confirm ở metric riêng, và kiểm tra invariant **mỗi attempt chỉ có một terminal outcome**.

## 16. Checklist triển khai observability cho production

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Confirm mode | Java `confirm.select` hoặc Spring `publisher-confirm-type=correlated` đã bật |
| Mandatory returns | `mandatory=true` khi contract yêu cầu route và return handler được cấu hình |
| Correlation | Mỗi attempt tương quan đúng confirm/return; logical `eventId` ổn định qua retry |
| Latency | Timer đo **đến publisher confirm**, histogram p50/p95/p99; timeout tách riêng |
| Outcome taxonomy | Phân loại ACK-routed, returned, nack, send exception, timeout/unknown |
| Inflight | Gauge pending + oldest pending age; giới hạn outstanding và backpressure |
| Broker metrics | Prometheus plugin scrape node metrics và detailed exchange metrics cần thiết |
| Routing | Alert trả về/dropped, kiểm exchange/binding/alternate exchange |
| Resource health | Memory/disk alarms, blocked connection, queue/quorum health, node churn |
| App metrics | Prometheus endpoint/metrics registry có labels thấp cardinality |
| Logs/traces | Event ID/attempt ID có correlation, không log raw PII/credentials |
| Retry | Retry hữu hạn, backoff/jitter, outbox/inbox và idempotent consumer |
| Alerting | SLO theo workload, baseline, runbook và owner rõ ràng |
| CI integration | Kiểm success, return+ACK, dropped, channel error, timeout UNKNOWN |
| Recovery | Restart/channel generation không làm rò pending map và duplicate metrics |

### 16.1. Một dashboard tối thiểu nên có sáu panel

1. **Published vs Confirmed rate** (broker và ứng dụng, đặt chú thích phạm vi).
2. **Confirm latency p50/p95/p99** (từ app histogram, tách ít nhất ACK-routed với return/NACK).
3. **Returned vs Dropped** (broker detailed exchange counters và app return outcomes).
4. **NACK, UNKNOWN, send exceptions** (phân loại theo outcome, có số lần).
5. **Inflight confirms và oldest pending age** (app), kèm reconnect/channel churn.
6. **Queue/quorum, disk/memory alarms và consumer outcomes** (để đánh giá business impact).

Khi một alert phát, người trực vận hành cần chuyển từ panel sang **runbook và logs có event IDs tương quan**. Chỉ biết một biểu đồ đỏ nhưng không tìm được exchange/routing group/instance liên quan thì observability chưa đủ.

## 17. Bài thực hành tổng hợp: quan sát publish từ ứng dụng đến broker

**Môi trường:** RabbitMQ lab 4.x, Java 17+, JUnit 5, Spring Boot 3.5.x hoặc Java Client trực tiếp, Micrometer/Actuator và Prometheus/Grafana nếu có. Nếu chọn Spring Boot 4.x, sử dụng starter RabbitMQ AMQP 0-9-1 đúng version. Các bài lab phải dùng **vhost và queue thử nghiệm**, không gây mất dữ liệu production.

### Lab A — lập baseline confirm latency

1. Tạo `observability_lab`, exchange `orders.events` và durable queue `orders.events.received` có binding `orders.created`.
2. Bật confirms/returns/mandatory, đăng ký `CorrelationData` và timer.
3. Gửi 100–1.000 message **giả** có event ID riêng, đặt delivery mode persistent nếu phù hợp.
4. Thu số attempts, ACK-routed, NACK, returns, UNKNOWN và p50/p95/p99 latency; xác nhận tổng terminal outcomes phù hợp số attempts đã kết thúc.
5. Dùng queue classic và quorum (nếu cluster lab có đủ node) để so sự khác nhau; không mặc định độ trễ của hai loại queue giống nhau.
6. Ghi lại baseline với tốc độ publish, kích thước message, môi trường network/disk và broker version.

### Lab B — “ACK nhưng không đến queue”

1. Gửi `orders.unmatched` tới exchange hợp lệ với `mandatory=true`.
2. Chứng minh có `basic.return`, có thể sau đó là confirm ACK.
3. Metric `returned_confirmed` tăng; **`ack_routed` không tăng** cho attempt này.
4. Kiểm chỉ số broker `unroutable_returned_total`.
5. Gửi lại với `mandatory=false` trên **một client lab riêng**, chứng minh return callback không chạy nhưng broker `unroutable_dropped_total` tăng.
6. Kết luận vì sao một dashboard chỉ nhìn publisher ACK là không an toàn.

### Lab C — exchange không tồn tại

1. Tạo connection/channel test riêng và bật confirm mode.
2. Publish tới `orders.no_such_exchange`.
3. Quan sát RabbitMQ đóng channel với protocol exception, **không** có mandatory `NO_ROUTE` return như khi binding thiếu.
4. Kiểm `send exception`, `channel closed` và pending UNKNOWN metrics, xác nhận channel cũ không được reuse.
5. Tạo đúng exchange và reconnect qua channel mới rồi gửi event hợp lệ; đảm bảo metrics sau phục hồi ổn định.

### Lab D — ngắt broker trong khi còn pending

1. Gửi batch persistent messages có event IDs cố định, dùng confirms bất đồng bộ và giới hạn in-flight.
2. Dừng RabbitMQ node hoặc mô phỏng TCP partition **chỉ trong môi trường cô lập**; ghi lại attempts chưa nhận ACK/NACK.
3. Kiểm counter UNKNOWN, inflight age, connection errors, blocked callbacks (nếu xảy ra).
4. Khôi phục broker; đối chiếu message IDs đã đến queue và những ID chưa có kết quả.
5. Gửi lại các UNKNOWN theo cơ chế outbox/retry với **cùng event ID**, không tự sinh logical event ID mới.
6. Kiểm consumer idempotent không tạo hai side effects cho một logical event.

### Lab E — tăng độ trễ confirm và đọc dashboard

1. Thu baseline ở Lab A.
2. Tăng publish rate/batch size có kiểm soát hoặc thay queue type/replication factor trên lab.
3. So sánh confirm latency p50/p95/p99, inflight count, throughput và broker disk/quorum metrics.
4. Thử async confirm vs `waitForConfirmsOrDie` từng message, ghi nhận trade-off giữa throughput và độ đơn giản của code.
5. Đặt ngưỡng cảnh báo **giả định** và xác nhận alert được kích hoạt/giải trừ khi metrics tương ứng thay đổi.
6. Kiểm tra việc “kết thúc publish” ở phía app có khác với “consumer business commit” không.

### Lab F — drill vận hành: phân loại một sự cố giả lập

Tạo ba ca riêng:

- **Ca 1:** routing key đổi nhầm, returns tăng nhưng confirms vẫn ACK → kiểm bindings.
- **Ca 2:** broker bị chặn do resource alarm mô phỏng an toàn hoặc network stall → latency/inflight/UNKNOWN tăng → kiểm broker alarm/blocked connections.
- **Ca 3:** consumer hỏng và DLQ tăng nhưng publisher confirms vẫn bình thường → phân biệt broker acceptance với business processing.

Mỗi nhóm lập một báo cáo ngắn theo mẫu:

```text
Incident ID: publisher-lab-01
Time window: 10:00–10:15 UTC
Service / environment / exchange: order-service / lab / orders.events
Attempt rate: ...
ACK routed / Returned / NACK / UNKNOWN: ...
Confirm p50 / p95 / p99: ...
Broker routing/disk/quorum/alarms: ...
Consumer/DLQ/business result: ...
Hypothesis and evidence: ...
Recovery action: ...
Event IDs used for reconciliation: ...
Follow-up metrics/alerts: ...
```

**Tiêu chí đạt:** Người học phân biệt được **gửi thành công ở broker, không route được, bị NACK và chưa biết kết quả**, xây được dashboard có percentiles thực, và chứng minh retry sau timeout không dẫn đến tác động nghiệp vụ lặp.

## 18. Câu hỏi tự kiểm tra

1. Vì sao `basicPublish` không ném lỗi chưa đủ chứng minh queue đã lưu message?
2. Publisher confirm ACK và consumer acknowledgement khác nhau thế nào?
3. Message publish `mandatory=true` không có route có thể nhận publisher ACK không? Vì sao?
4. Exchange **không tồn tại** và exchange tồn tại **nhưng không binding** gây ra lỗi gì khác nhau?
5. `mandatory=false` làm return metric thay đổi thế nào đối với unroutable message?
6. Vì sao một p95 confirm latency thấp vẫn có thể là dấu hiệu xấu?
7. Khi tính confirm latency, `System.nanoTime()` có lợi gì so với timestamp từ hệ thống?
8. Việc ACK của quorum queue phụ thuộc thành viên Raft như thế nào?
9. `deliveryTag` trong publisher confirm có phải ID global của message không?
10. Callback `multiple=true` với sequence 42 phải giải quyết những pending entries nào?
11. Vì sao không đặt `eventId`, dynamic routing key hoặc raw exception message trong Prometheus labels?
12. Nêu khác nhau giữa `publish_attempt_total` và số **logical events** trong hệ thống.
13. `CorrelationData` giúp gì khi dùng Spring AMQP?
14. Trong Spring Boot cần bật những property nào để có correlated confirms và returns?
15. `CorrelationData.getReturn()` được đọc trước hay sau future confirm trong trường hợp Spring đã cấu hình tương quan returns?
16. Vì sao `RabbitTemplate.send` duration không nhất thiết là confirm latency?
17. Những broker metrics nào cho biết unroutable message bị **return** hoặc **drop**?
18. Vì sao không được trừ `published_total - confirmed_total` rồi kết luận đó là số message mất?
19. Khi connection mất trước confirm, producer có thể biết chắc message đã bị broker loại bỏ không?
20. Vì sao retry một message UNKNOWN phải giữ nguyên logical `eventId`?
21. Khi publisher NACK, return, timeout xảy ra, bảng outcome nên phân loại theo những trạng thái nào?
22. Khi inflight confirmations tăng không ngừng, cần kiểm nguyên nhân nào và áp dụng cơ chế backpressure gì?
23. Một broker memory alarm ảnh hưởng publisher connection và confirm latency ra sao?
24. Nếu producer reports toàn ACK nhưng consumer không commit nghiệp vụ, bạn cần kiểm tra các tín hiệu nào?
25. Tại sao histogram phải tổng hợp bucket trước khi tính p99 toàn service?
26. Một attempt timeout rồi late ACK đến thì có nên tăng hai terminal outcome counters không?

## Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm ACK/NACK, `multiple`, return-before-confirm, storage/quorum, ordering và durability.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher lifecycle, lỗi channel, unroutable, resource alarms và metrics liên quan.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): plugin, endpoints `/metrics`, `/metrics/detailed`, exchange metrics và cách scrape hiệu quả.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): broker node, queue metrics, Management API và quan sát production.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): blocked publishing connections và tác động tới throughput/safety.
- [RabbitMQ — Connection Blocked Notifications](https://www.rabbitmq.com/docs/connection-blocked): Java Client `BlockedListener`.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `confirmSelect`, `getNextPublishSeqNo`, `addConfirmListener` và `addReturnListener`.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, correlated publisher confirms/returns và `CorrelationData`.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, publisher confirms/returns, channel caching và callback lifecycle.
- [Spring Boot — RabbitMQ AMQP 0-9-1](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): cấu hình auto-config và starter phù hợp Spring Boot 3.x/4.x.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `publisher-confirm-type`, `publisher-returns`, `template.mandatory` và Observation.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timer, histogram, percentiles và đo duration.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): `histogram_quantile` và cách tổng hợp bucket.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): biểu thức cảnh báo và `for`.

**Ghi nhớ:** Muốn biết publisher RabbitMQ có thực sự đáng tin cậy, phải quan sát **ACK/NACK + mandatory returns + timeout/UNKNOWN + confirm latency**, không chỉ số lần gọi API gửi. Hãy đo thời gian đến **confirm** bằng callback/future, ghép đúng mỗi attempt, theo dõi p95/p99 và pending count, đồng thời đối chiếu broker `published/confirmed/unroutable` counters với queue/consumer/business outcomes. Khi không nhận confirm, **kết quả chưa chắc chắn**: giữ event có thể replay, retry có giới hạn và chống xử lý trùng bằng định danh ổn định.
