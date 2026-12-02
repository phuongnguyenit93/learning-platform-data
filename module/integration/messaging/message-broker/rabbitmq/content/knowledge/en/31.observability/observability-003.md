# Tốc độ publish, delivery, ack và redelivery

> **Chương:** Quan sát hệ thống  
> **Bối cảnh:** RabbitMQ, Spring AMQP, Management UI, HTTP API, Prometheus và Grafana.

## 1. Bài toán và mục tiêu

Một hệ thống đơn hàng có `publish rate` 1.000 message/s, `delivery rate` 1.500 delivery/s, `ack rate` 920/s và `redelivery rate` 500/s. Hàng đợi hiển thị `Ready=0` nhưng `Unacked=5000`. Hệ thống có chắc xử lý tốt không? **Không.** Consumer có thể nhận message quá nhiều so với khả năng xử lý, retry lặp hoặc đã mất kết nối sau khi nhận delivery.

Mục tiêu của bài là phân biệt tốc độ **publisher gửi**, **broker giao**, **consumer xác nhận** và **broker giao lại**, đọc đúng trạng thái queue và thiết kế cảnh báo không dựa vào một số duy nhất. Các ví dụ gắn với RabbitMQ AMQP 0-9-1, Java và Spring AMQP.

Sau bài, học viên cần có thể:

- Giải thích `publish`, `deliver`, `deliver_get`, `ack`, `redeliver`, `confirm` khác nhau ra sao.
- Đọc đồ thị trong RabbitMQ Management UI, truy xuất HTTP API và Prometheus.
- Viết truy vấn `rate`/`increase` đúng với counter và biểu đồ backlog đúng với gauge.
- Nhận biết fanout, consumer không ACK, poison-message loop, backlog, giới hạn prefetch.
- Gắn metrics RabbitMQ với số event nghiệp vụ thành công trong ứng dụng.

## 2. Message đi qua những chặng nào?

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| EX{{"Exchange"}}
    EX -->|"binding"| Q[("Queue")]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"basic.ack"| Q
    C -->|"basic.nack requeue=true"| Q
    Q -. "giao lại nếu requeue" .-> C
    EX -. "publisher confirm" .-> P
```

Bốn sự kiện cần phân biệt:

| Sự kiện | Ý nghĩa | Không chứng minh điều gì? |
| --- | --- | --- |
| `basic.publish` | Publisher gửi message vào exchange | Message đã vào queue, đã được consumer xử lý |
| `basic.deliver` hoặc `basic.get` | Broker giao một delivery cho client | Nghiệp vụ đã hoàn thành |
| Consumer `basic.ack` | Client xác nhận delivery trên channel | Publisher confirm hoặc commit DB nếu ACK quá sớm |
| `redelivered=true` | Message đã được giao trước và requeue | Event nghiệp vụ chắc chắn đã xử lý trước đó |

**Publisher confirm `basic.ack` và consumer `basic.ack` có cùng tên giao thức nhưng khác channel và trách nhiệm.** Producer nhận confirm không đồng nghĩa consumer đã ACK.

## 3. Publish rate và routing

`Publish in` đếm lần publish vào exchange; `publish out` phản ánh lần route message ra queue. Một publish có thể tạo nhiều bản vào các queue fanout/topic.

```text
Publisher -> fanout exchange -> queue.shipping
                           -> queue.billing
                           -> queue.analytics

100 lần publish trong một giây
  publish in  = 100/s
  publish out = 300 lượt enqueue/s khi cả ba binding hợp lệ
```

Vì vậy **publish out lớn hơn publish in không mặc nhiên là duplicate do lỗi**. Ngược lại, publish vào exchange không có binding phù hợp có thể nhận publisher confirm ACK nhưng không đi vào queue nào. Để quan sát unroutable cần `mandatory=true`, publisher returns và counter unroutable.

Phải so sánh số đo ở **cùng phạm vi**: exchange, queue, channel, vhost hay cluster. Không lấy publish của toàn cluster chia cho ACK của riêng một queue rồi kết luận hệ thống xử lý thiếu.

## 4. Delivery rate và redelivery là tập con

RabbitMQ phân biệt consumer push (`basic.consume`, `@RabbitListener`) và polling (`basic.get`, `RabbitTemplate.receive`). Theo HTTP API `message_stats`:

| Bộ đếm | Định nghĩa |
| --- | --- |
| `deliver` | Push delivery khi consumer cần ACK |
| `deliver_no_ack` | Push delivery không đợi ACK |
| `get` | `basic.get` cần ACK |
| `get_no_ack` | `basic.get` không đợi ACK |
| `deliver_get` | Tổng của bốn nhóm trên |
| `redeliver` | **Tập con** của các delivery có cờ redelivered |

**Không cộng `deliver_get + redeliver`.** Một message bị NACK/requeue hai lần rồi ACK ở lần thứ ba tạo ba lượt giao, hai lượt redelivery và một ACK; vẫn chỉ có **một** event nghiệp vụ.

Redelivery có thể do NACK requeue, consumer mất kết nối khi chưa ACK hoặc listener gặp lỗi. `redelivered=false` không chứng minh ứng dụng chưa từng thấy **một message khác có cùng eventId**, vì producer có thể publish trùng. Consumer cần idempotency ở tầng nghiệp vụ.

## 5. ACK rate: tiến triển ở broker chưa chắc là kết quả nghiệp vụ

Với consumer manual acknowledgement, broker giữ delivery ở trạng thái `unacked` cho đến khi có tín hiệu xác nhận hoặc channel bị đóng.

| Cơ chế | Hành vi |
| --- | --- |
| `basic.ack(tag, false)` | Xác nhận một delivery |
| `basic.ack(tag, true)` | Xác nhận nhiều delivery tới tag đó trên channel |
| `basic.nack(tag, false, true)` | Từ chối và yêu cầu requeue |
| `basic.nack(tag, false, false)` | Từ chối, không requeue; có thể dead-letter nếu cấu hình DLX |
| `basic.reject(tag, false)` | Reject một delivery, không requeue |
| No-ack (`autoAck=true`) | Broker không đợi consumer gửi ACK |

Trong Spring AMQP, `AcknowledgeMode.AUTO` nghĩa là **container gửi ACK/NACK** sau khi listener hoàn thành hoặc ném lỗi. Nó **không phải** `autoAck=true` của AMQP. `AcknowledgeMode.MANUAL` giao trách nhiệm xác nhận cho code; `AcknowledgeMode.NONE` mới là chế độ không gửi ACK cho từng delivery.

Cần phân biệt **số ACK frames** với số **delivery đã được ACK**: một `basic.ack(multiple=true)` có thể xác nhận nhiều delivery. Trên RabbitMQ, metric messages acked phản ánh hoạt động xác nhận delivery, không phải số câu lệnh gọi của Java.

ACK có thể đến sau delivery do thời gian xử lý, prefetch và batch. Do đó `ACK rate < delivery rate` trong một vài giây **không đủ** kết luận lỗi.

Ví dụ một ứng dụng ACK message **trước** khi ghi DB, rồi process crash: RabbitMQ đã nhận ACK nhưng nghiệp vụ chưa hoàn thành. Ngược lại, DB đã commit nhưng ACK bị mất khi connection đóng có thể gây **redelivery**. Vì vậy cần idempotent consumer và metric `business_processed_success_total` phía ứng dụng.

## 6. Đọc Ready, Unacked và Consumers cùng các tốc độ

```text
messages_ready   = số message đang chờ được giao
messages_unacked = số message đã giao, còn chờ consumer ACK
messages         = messages_ready + messages_unacked
consumers        = số consumer đang đăng ký trên queue
```

| Hiện tượng | Khả năng cao | Cần kiểm tra |
| --- | --- | --- |
| Ready tăng, delivery thấp | Thiếu consumer, consumer không nhận được, prefetch bị chặn | Consumer count, connection, listener |
| Ready thấp, Unacked cao, ACK thấp | Consumer ôm nhiều delivery, xử lý chậm hoặc treo | DB latency, thread pool, prefetch |
| Publish cao, ACK cao, Ready ổn định | Có thể theo kịp **trên queue đang đo** | End-to-end latency, DLQ |
| Publish thấp, delivery cao | Consumer drain backlog hoặc redelivery nhiều | Ready slope, redelivery rate |
| Delivery cao, redelivery cao, ACK thấp | Retry vòng lặp, poison message, connection churn | NACK, exceptions, reconnect logs |
| Consumers=0 và Ready tăng | Listener không chạy hoặc mất kết nối | Deploy, Spring container, network |
| Ready=0, Unacked=0, publish tăng | Có thể route sang queue khác hoặc unroutable | Exchange publish out, bindings, returns |
| Ready=0, Unacked=0, ACK đang tăng | Consumer xử lý nhanh trong khoảng lấy mẫu | Không tự xem đó là lỗi |

Với một queue đơn, không TTL, không overflow, không dead-letter và mọi message cuối cùng ACK, biến thiên backlog **xấp xỉ**:

```text
delta_backlog ~= incoming_enqueues - successful_removals
```

Nhưng khi có `no-ack`, `basic.get`, fanout, TTL, DLX, requeue hoặc nhiều queue type, **không dùng công thức đơn giản để đối soát tuyệt đối**. Đo queue depth trực tiếp và xem các nguyên nhân message có thể rời queue không thông qua consumer ACK.

## 7. Đọc Redelivery rate và redelivery ratio

Một message được broker giao ba lần (hai requeue, một ACK cuối) làm `delivery` tăng ba nhưng `redeliver` tăng hai. Tốc độ redelivery thường là dấu hiệu đáng điều tra khi đi kèm:

- Consumer exception tăng, timeout hoặc mất kết nối thường xuyên.
- ACK rate giảm và thời gian xử lý tăng.
- Queue depth không giảm dù delivery rate cao.
- DLQ không nhận lỗi, consumer luôn `requeue=true`.

Có thể tính:

```text
redelivery_ratio = redelivery_rate / total_delivery_rate
```

Đây là tỷ lệ **lượt giao lại**, không phải phần trăm event đã lỗi. Trên queue ít traffic, 1 redelivery trong 2 lượt giao sẽ cho tỷ lệ cao dù mức ảnh hưởng nhỏ; cần thêm điều kiện throughput tối thiểu và baseline.

**Đặc biệt:** Redelivery flag là thông tin **broker gắn trên delivery**. Nó không giúp tìm mọi duplicate do producer retry cùng event ID; hãy bổ sung dedup/inbox table theo `eventId`. Nếu message nằm trong một DLQ rồi được republish sang queue khác, phân tích cũng cần xem trace và ID nghiệp vụ thay vì suy toàn bộ nguồn gốc qua cờ redelivered.

## 8. RabbitMQ Management UI và HTTP API

Management Plugin hiển thị rates ở Overview, Queues, Exchanges, Channels và Vhosts. Các endpoint phổ biến:

| Phạm vi | HTTP API | Các trường đáng xem |
| --- | --- | --- |
| Cluster overview | `GET /api/overview` | `message_stats`, `queue_totals` |
| Một queue | `GET /api/queues/{vhost}/{qname}` | `messages_ready`, `messages_unacknowledged`, `consumers`, `message_stats.*` |
| Một exchange | `GET /api/exchanges/{vhost}/{name}` | `publish_in`, `publish_out`, `confirm`, unroutable |
| Vhost | `GET /api/vhosts/{name}` | Message stats, queue totals nếu có |
| Channels | `GET /api/channels` | Channel activity, prefetch, unacked |

Ví dụ JSON **minh họa**, không phải kết quả chạy thực tế:

```json
{
  "name": "obs.orders",
  "vhost": "/",
  "messages_ready": 42,
  "messages_unacknowledged": 8,
  "consumers": 2,
  "message_stats": {
    "publish": 320,
    "publish_details": {"rate": 15.2},
    "deliver_get": 355,
    "deliver_get_details": {"rate": 18.4},
    "redeliver": 35,
    "redeliver_details": {"rate": 2.1}
  }
}
```

Phân biệt:

- `message_stats.publish` là bộ đếm, **không phải message/s**.
- `message_stats.publish_details.rate` là tốc độ đo trong khoảng sampling.
- `messages_ready` là **gauge tại thời điểm lấy mẫu**.
- Những trường chưa có hoạt động có thể bị **bỏ khỏi JSON**, không nên parse cứng rồi mặc định missing là lỗi.
- Default vhost `/` khi dùng HTTP API phải URL-encode thành `%2F`.

Thực hành lab với account `guest` chỉ ở localhost:

```bash
# curl -u guest hỏi mật khẩu tương tác.
curl --fail --silent --show-error -u guest \
  http://127.0.0.1:15672/api/overview

curl --fail --silent --show-error -u guest \
  http://127.0.0.1:15672/api/queues/%2F/obs.orders
```

Management Plugin thường thu thống kê mỗi **5 giây** theo `collect_statistics_interval`. Các chế độ `management.rates_mode`:

- `basic` mặc định cho rates cơ bản.
- `detailed` cho rate theo cặp channel–exchange–queue, có thể gây overhead đáng kể.
- `none` tắt các rates; **mất biểu đồ không chứng minh traffic bằng 0**.

Để theo dõi nhiều ngày/tuần và cảnh báo, ưu tiên Prometheus thay vì liên tục polling hàng nghìn đối tượng qua HTTP API. Management API và cổng `15672/15671` là bề mặt quản trị, cần TLS và network ACL phù hợp.

## 9. Prometheus: counter khác gauge

Prometheus scrape định kỳ, phân biệt hai kiểu metric quan trọng:

| Kiểu | Ví dụ | Cách truy vấn |
| --- | --- | --- |
| Counter | `*_total` của publish, delivery, ACK, redelivery | `rate(metric[5m])`, `increase(metric[5m])` |
| Gauge | `messages_ready`, `messages_unacked`, `consumers` | Giá trị hiện tại, `delta`, `deriv`, `avg_over_time` |
| Histogram/timer ứng dụng | Processing duration | `histogram_quantile` nếu có buckets được cấu hình |

**Không dùng `rate(messages_ready[5m])`.** Ready là gauge có thể tăng giảm, còn `rate()` dành cho counter và xử lý các lần counter reset.

Ví dụ scrape interval 15 giây, cửa sổ `[5m]` thường đủ mẫu để tính rate mượt hơn `[15s]`. Cửa sổ quá dài có thể che burst; đặt thêm biểu đồ `[1m]` nếu cần điều tra spike, nhưng đừng lấy một điểm ngắn làm bằng chứng lỗi kéo dài.

Metric biến mất có thể là **absent** vì exporter chưa thu family, thiếu hoạt động hoặc scrape fail; không tự suy absent = 0.

## 10. RabbitMQ Prometheus Plugin và các endpoint

Bật plugin trên **các node cần scrape**:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics -s listeners
```

Endpoint thường ở `15692`:

| Endpoint | Đặc điểm | Sử dụng |
| --- | --- | --- |
| `/metrics` | Aggregate mặc định, ít series, nhẹ | Tổng quan sức khỏe node |
| `/metrics/per-object` | Xuất metric từng object, có thể rất tốn RAM/CPU | Cluster nhỏ hoặc điều tra có kiểm soát |
| `/metrics/detailed` | Chọn `family`, `vhost`, `queue` cần thiết, prefix `rabbitmq_detailed_` | Tốc độ theo queue/exchange |

Các family liên quan:

- `queue_coarse_metrics`: `messages_ready`, `messages_unacked`, tổng queue depth.
- `queue_delivery_metrics`: push delivery, polling, ACK và redelivery.
- `queue_consumer_count`: số consumer.
- `exchange_metrics`: publish, confirms, unroutable.
- `queue_exchange_metrics`: publish vào queue theo cặp exchange–queue.

`/metrics/detailed` **không trả các family cần thiết nếu thiếu `family`**. Ví dụ lab:

```bash
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&family=queue_consumer_count&vhost=%2F"
```

Phải bảo vệ cổng metrics trong private network. Để giám sát cluster, cần scrape các node thay vì lấy ngầm một node làm đại diện. Khi tổng hợp, phân biệt metric **node-local** với metric **cluster-wide** để không đếm trùng.

## 11. Các metric chi tiết của RabbitMQ: chọn đúng tên

Theo tài liệu `rabbitmq_prometheus`, khi bật `exchange_metrics` có:

| Counter | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_exchange_messages_published_total` | Tổng lần publish vào exchange |
| `rabbitmq_detailed_exchange_messages_confirmed_total` | Tổng lần publish được broker confirm |
| `rabbitmq_detailed_exchange_messages_unroutable_returned_total` | Unroutable được trả về publisher (mandatory) |
| `rabbitmq_detailed_exchange_messages_unroutable_dropped_total` | Unroutable bị drop khi không mandatory |

Với `queue_delivery_metrics`:

| Counter | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Delivery push **có yêu cầu ACK** |
| `rabbitmq_detailed_queue_messages_delivered_total` | Delivery push **không đợi ACK** |
| `rabbitmq_detailed_queue_get_ack_total` | `basic.get` với ACK |
| `rabbitmq_detailed_queue_get_total` | `basic.get` không đợi ACK |
| `rabbitmq_detailed_queue_messages_acked_total` | Delivery được consumer ACK |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Delivery mang cờ redelivered |

**Bẫy cực quan trọng:** `rabbitmq_detailed_queue_messages_delivered_total` **không** phải “tổng của tất cả delivery” dù tên metric dễ khiến nhầm. Trong family này nó phản ánh push delivery **no-ack**. Muốn đếm tổng delivery, kết hợp hai loại push và hai loại get. `messages_redelivered_total` đã nằm trong các loại delivery đó.

Các gauge cơ bản:

| Gauge | Ý nghĩa |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Message chờ giao |
| `rabbitmq_detailed_queue_messages_unacked` | Message đã giao, chờ ACK |
| `rabbitmq_detailed_queue_messages` | Tổng Ready + Unacked |
| `rabbitmq_detailed_queue_consumers` | Số consumer đã đăng ký |

Để xem số lượt publish vào từng queue theo từng exchange, chọn `queue_exchange_metrics` và dùng `rabbitmq_detailed_queue_exchange_messages_published_total`. Metric này có chiều queue–exchange và tạo thêm series; chỉ thu khi cần phân tích routing/fanout.

**Nguồn cần phân biệt:** Các tên trên là metric của endpoint `/metrics/detailed`. Endpoint `/metrics` thông thường dùng prefix và cách aggregate khác; phải kiểm tra kết quả exporter đang chạy trước khi copy truy vấn vào dashboard.

## 12. Ví dụ PromQL: rate và backlog

Các truy vấn dưới đây giả sử Prometheus scrape `/metrics/detailed` trên node chứa queue liên quan, các labels `vhost`, `queue` hoặc `exchange` có mặt. Tên nhãn và số series cần được xác minh bằng Prometheus Explore trong triển khai thực tế.

### 12.1. Publish rate theo exchange

```promql
sum by (vhost, exchange) (
  rate(rabbitmq_detailed_exchange_messages_published_total[5m])
)
```

Đây là **publish vào exchange**, không phải tổng số delivery cho consumer.

### 12.2. Delivery rate theo queue — push và polling

```promql
sum by (vhost, queue) (
  rate({
    __name__=~"rabbitmq_detailed_queue_messages_delivered_ack_total|rabbitmq_detailed_queue_messages_delivered_total|rabbitmq_detailed_queue_get_ack_total|rabbitmq_detailed_queue_get_total"
  }[5m])
)
```

Truy vấn dùng `__name__` để chọn cả bốn bộ đếm; `sum` đưa chúng về chung queue. Khi chỉ dùng `@RabbitListener` với chế độ cần ACK, có thể dùng riêng:

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_delivered_ack_total[5m])
)
```

### 12.3. ACK rate

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

### 12.4. Redelivery rate

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

### 12.5. Redelivery ratio — áp dụng cho push consumer cần ACK

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
/
clamp_min(
  sum by (vhost, queue) (
    rate(rabbitmq_detailed_queue_messages_delivered_ack_total[5m])
  ),
  0.001
)
```

**Điều kiện sử dụng:** Denominator ở ví dụ trên chỉ đúng khi queue dùng **push delivery cần ACK**, không có `basic.get` hoặc push no-ack. Nếu hệ thống dùng nhiều chế độ, denominator phải là **tổng bốn nhóm delivery** ở mục 12.2. Khi không có traffic, `clamp_min` chỉ tránh chia 0, không tạo ra một tỷ lệ có ý nghĩa; đặt điều kiện min delivery rate khi cảnh báo.

### 12.6. Ready, Unacked và consumer count

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_unacked
)
```

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_consumers
)
```

**Tránh double-count:** Khi scrape cả cluster, cần hiểu một queue/replica được báo từ node nào và metric có phải cluster-wide không. Những metric **cluster-wide** xuất hiện lặp ở mỗi node không được cộng vô điều kiện. Với queue metrics, xác minh labels `instance`/`node` và tính chất collector trước khi tổng hợp.

### 12.7. Unroutable rate

Dùng selector tên metric để không mất vector khi một loại chưa có series:

```promql
sum by (vhost, exchange) (
  rate({
    __name__=~"rabbitmq_detailed_exchange_messages_unroutable_returned_total|rabbitmq_detailed_exchange_messages_unroutable_dropped_total"
  }[5m])
)
```

Unroutable nghĩa là exchange không route được đến **bất kỳ** queue nào (trừ cơ chế alternate exchange thích hợp), không có nghĩa thiếu một trong ba queue đích dự kiến.

## 13. Prometheus scrape cấu hình cho cluster

Ví dụ thu chỉ số tổng quan và các family chi tiết từ ba node, với namespace/vhost `production` (chỉ mang tính minh họa):

```yaml
scrape_configs:
  - job_name: rabbitmq-overview
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets:
          - rabbit-a.internal.example:15692
          - rabbit-b.internal.example:15692
          - rabbit-c.internal.example:15692

  - job_name: rabbitmq-queue-rates
    scrape_interval: 30s
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_delivery_metrics
        - queue_consumer_count
        - exchange_metrics
      vhost:
        - production
      queue:
        - '^orders\.'
    static_configs:
      - targets:
          - rabbit-a.internal.example:15692
          - rabbit-b.internal.example:15692
          - rabbit-c.internal.example:15692
```

**Lưu ý:** `family` nhận nhiều giá trị; `vhost` có thể nhận nhiều; `queue` là một regex lọc các metric liên quan queue, **không** tự lọc `exchange_metrics`. Với cluster có nhiều queue/exchange, chọn các family thực sự cần, tránh vô ý tạo rất nhiều series. Chỉ cho Prometheus truy cập `15692` trên private network hoặc endpoint TLS đã cấu hình.

### 13.1. Chi phí cardinality và cách giảm

- `/metrics` aggregated đủ cho nhiều dashboard overview.
- `/metrics/per-object` có thể rất đắt với hàng nghìn queue/channel; không bật bừa trên cluster lớn.
- `/metrics/detailed` có lọc family/vhost/queue, hiệu quả hơn khi dashboard chỉ cần Ready/ACK/Redelivery.
- Không đặt `eventId`, `orderId`, `correlationId`, email, payload vào label Prometheus. Đó là dữ liệu log/trace và tạo cardinality quá cao.
- Kiểm tra `scrape_duration_seconds`, `up`, số series và tài nguyên của RabbitMQ/Prometheus sau khi thay scrape job.

## 14. Lab trên broker RabbitMQ cô lập

Trên laptop hoặc CI test có Docker, chạy broker riêng và chỉ publish cổng ra loopback host:

```bash
docker run -d --name rabbit-obs-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -p 127.0.0.1:15692:15692 \
  rabbitmq:4-management

docker exec rabbit-obs-lab rabbitmq-plugins enable rabbitmq_prometheus
docker exec rabbit-obs-lab rabbitmq-diagnostics -s listeners
```

UI: `http://127.0.0.1:15672`. Prometheus: `http://127.0.0.1:15692/metrics` nếu listener đã bật. Account mặc định `guest/guest` **chỉ cho lab local**, không dùng trên public broker.

```bash
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=%2F"
```

Bước kế tiếp dùng Spring Boot với dependency AMQP (và starter test nếu muốn viết integration tests). Đối với Spring Boot 3.5 có thể dùng:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

Nếu dự án đã chọn Spring Boot 4.x, dùng starter RabbitMQ AMQP 0-9-1 phù hợp BOM/phiên bản thay vì trộn artifact giữa các dòng.

### 14.1. Tạo một direct exchange và một queue

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ObsTopology {
    public static final String EXCHANGE = "obs.events";
    public static final String QUEUE = "obs.orders";
    public static final String KEY = "orders.created";

    @Bean
    DirectExchange obsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue obsQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding obsBinding(Queue obsQueue, DirectExchange obsExchange) {
        return BindingBuilder.bind(obsQueue)
                .to(obsExchange).with(KEY);
    }
}
```

Vì chỉ có một binding và một queue, việc so publish/ACK dễ hiểu hơn fanout. `RabbitAdmin` có thể tự declare các bean topology khi Spring thiết lập connection, nếu user có quyền phù hợp.

### 14.2. Cấu hình Spring Boot cho lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 1
        default-requeue-rejected: false
```

`prefetch=5` giới hạn delivery đang chờ ACK ở consumer, **không** phải max queue depth. `acknowledge-mode: manual` cho phép ví dụ quyết định chính xác khi nào ACK và NACK.

### 14.3. Publisher tạo event ID

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ObsPublisher {
    private final RabbitTemplate template;

    public ObsPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public String send(String payload) {
        String eventId = UUID.randomUUID().toString();
        template.convertAndSend(
                ObsTopology.EXCHANGE,
                ObsTopology.KEY,
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                });
        return eventId;
    }
}
```

`convertAndSend` gửi message để tạo traffic trong lab; code **không đợi publisher confirm**. Trong production, cần `CorrelationData`/confirm callbacks, xử lý publisher returns và outbox theo nhu cầu độ bền. Lấy một `eventId` ổn định cho retry cùng sự kiện, không tạo ID mới mỗi lần gửi lại.

### 14.4. Consumer NACK đúng một lần để quan sát redelivery

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ObsConsumer {
    private final Set<String> nackedOnce = ConcurrentHashMap.newKeySet();

    @RabbitListener(queues = ObsTopology.QUEUE, ackMode = "MANUAL")
    public void consume(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();
        boolean redelivered = message.getMessageProperties().isRedelivered();

        String payload = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // LAB ONLY: cố ý NACK lần đầu của event có prefix retry-once.
        if (payload.startsWith("retry-once:")
                && eventId != null && nackedOnce.add(eventId)) {
            channel.basicNack(tag, false, true);
            return;
        }

        System.out.printf(
                "Processed eventId=%s redelivered=%s%n",
                eventId, redelivered);

        // Production: commit business transaction trước ACK.
        channel.basicAck(tag, false);
    }
}
```

Kỳ vọng: message thường được giao một lần rồi ACK. Message `retry-once:order-42` nhận một NACK với requeue=true, sau đó có thể được giao lại với `redelivered=true` và ACK. Counters redelivery và delivery tăng, còn ACK cuối cùng chỉ tăng khi đã xác nhận.

**Không dùng cơ chế nackedOnce bằng RAM trong production.** Nếu restart giữa hai lần giao, state có thể mất và NACK lặp vô hạn. Dùng retry/backoff/DLQ có giới hạn, idempotency bền vững và quan sát `x-death`, delivery limit của quorum queue khi phù hợp.

## 15. Tạo dữ liệu thử nghiệm và đối chiếu số liệu

Có thể chạy ví dụ bằng một `ApplicationRunner` chỉ bật khi profile `obs-demo` được chọn; tránh tự gửi message thử nghiệm trong mọi lần khởi động production.

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("obs-demo")
public class ObsLabRunner {
    @Bean
    ApplicationRunner publishLabMessages(ObsPublisher publisher) {
        return args -> {
            for (int i = 0; i < 40; i++) {
                publisher.send("ok:order-" + i);
            }

            for (int i = 0; i < 10; i++) {
                publisher.send("retry-once:order-" + i);
            }
        };
    }
}
```

Chạy ứng dụng Spring Boot với profile `obs-demo` trên RabbitMQ **lab**. Lần chạy này tạo 50 message nghiệp vụ: 40 message xử lý một lần và 10 message được NACK/requeue đúng một lần (khi trạng thái `nackedOnce` còn trong RAM).

Dự kiến sau khi tất cả xử lý:

```text
Publish vào exchange obs.events = 50
Enqueue mới vào queue obs.orders = 50
Tổng lượt delivery            = 60
Lượt redelivery                = 10
Delivery được ACK              = 50
Ready và Unacked cuối          = 0
```

Đây là **kết quả lý thuyết của demo trong điều kiện lý tưởng**, không phải kết quả chạy thực tế. Với restart, timeout, consumer khác hoặc message tồn từ trước, số liệu có thể khác. Nếu gửi quá nhanh, biểu đồ rates trong Management UI có thể làm mượt, thậm chí bỏ qua burst ngắn giữa các lần lấy mẫu. Dùng counter chênh lệch trước/sau hoặc `increase` trên một cửa sổ đủ dài để kiểm chứng.

Một phản hồi log `redelivered=true` không tự cho biết event trước đó đã làm tác dụng phụ ở DB hay chưa; đó là lý do dùng event ID và idempotent processing.

### 15.1. Cách đo qua HTTP API

```bash
# Lấy thông tin queue lab trước/sau khi gửi, so sánh các bộ đếm.
curl --fail --silent --show-error -u guest \
  http://127.0.0.1:15672/api/queues/%2F/obs.orders

# Xuất counters từ detailed endpoint để Prometheus lấy định kỳ.
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_delivery_metrics&family=queue_coarse_metrics&vhost=%2F"
```

**Không dùng `RabbitTemplate.receiveAndConvert` lên một queue nghiệp vụ chỉ để “xem thử số liệu”**: nó tiêu thụ message thật. Dùng UI/API/metrics để quan sát, thay vì polling message trong production.

## 16. Bảy kịch bản thực hành đọc message rates

Các bài dưới đây chạy **trên broker test**, dùng queue riêng hoặc reset environment đúng quyền sở hữu. Không purge/xóa queue môi trường khác.

### A. Producer có traffic nhưng consumer dừng

1. Dừng listener test, giữ topology `obs.orders`.
2. Publish 100 message, ghi thời điểm bắt đầu/kết thúc.
3. Quan sát exchange publish rate tăng, `Ready` tăng, consumer count bằng 0.
4. Khởi động listener, xem delivery/ACK tăng và backlog giảm.
5. Giải thích vì sao `Ready` khác `Unacked`.

**Đạt:** Không coi publisher thành công là consumer thành công.

### B. Consumer chậm và prefetch hữu hạn

1. Trong **lab**, giả lập consumer mất 300 ms để xử lý mỗi message.
2. Giữ `prefetch=5` và `concurrency=1`.
3. Gửi burst 100 message.
4. Quan sát `Unacked` có thể tiến gần prefetch, còn `Ready` tăng.
5. Đo latency ứng dụng, thử concurrency=2 sau khi kiểm tra downstream DB đủ sức.

**Đạt:** Nêu rõ prefetch giới hạn in-flight deliveries, không phải hàng đợi và không trực tiếp tạo thêm throughput nếu DB là nút nghẽn.

### C. NACK requeue một lần

1. Gửi message `retry-once:order-42`.
2. Quan sát consumer NACK rồi ACK lần tiếp theo.
3. Xác minh redelivery counter tăng, delivery counter tăng hai lần.
4. Kiểm tra business event ID chỉ có một.
5. Tính redelivery ratio trên **đúng queue** và đúng khoảng.

**Đạt:** Không cộng redelivery vào delivery lần hai.

### D. Vòng requeue lỗi liên tục

1. Dùng **một consumer test riêng** cố ý NACK `requeue=true` mãi đối với một poison message.
2. Quan sát delivery/redelivery tăng nhanh trong khi ACK gần 0.
3. Dừng test ngay sau khi có dữ liệu đủ để quan sát, tránh gây tải kéo dài.
4. Thay logic bằng backoff, retry có giới hạn và DLQ.

**Đạt:** Phân biệt “nhiều lượt giao” với “nhiều kết quả nghiệp vụ”.

### E. Fanout tạo nhiều enqueue cho một publish

1. Tạo fanout exchange test với ba queue riêng.
2. Publish 100 event có ID rõ ràng.
3. Đếm publish in tại exchange và enqueue tại từng queue.
4. Giải thích vì sao 100 publish có thể dẫn tới 300 message nằm ở ba queue.
5. Không so ACK của một queue với tổng publish out của cả exchange.

**Đạt:** Đọc đúng scope trước khi so rate.

### F. Message unroutable

1. Tạo direct exchange test chỉ có binding `orders.created`.
2. Publish bằng key `orders.unknown` với `mandatory=true`.
3. Quan sát publisher return, confirm và unroutable metric.
4. Xác minh không queue nào nhận message dù confirm ACK có thể được phát.
5. Phân biệt `publish in` với `publish out`.

**Đạt:** Biết dùng publisher returns để phát hiện routing sai.

### G. Mất connection khi chưa ACK

1. Tại broker test, cho consumer nhận một message rồi chưa ACK.
2. Chủ động ngắt connection của **consumer test**, không làm ảnh hưởng cluster chung.
3. Khởi động consumer trở lại và quan sát message có thể được redeliver.
4. Kiểm tra redelivered flag, rate và xử lý idempotent.
5. Ghi nhận rằng redelivery giúp khôi phục nhưng không hứa hẹn exactly-once.

**Đạt:** Chẩn đoán được redelivery sau network failure và không xóa queue để “sửa” lỗi.

## 17. Thiết kế dashboard theo câu hỏi vận hành

Một dashboard hiệu quả nên có drill-down từ cluster → vhost → exchange → queue → consumer application.

| Panel | Metric chính | Câu hỏi |
| --- | --- | --- |
| Publish in/s | Exchange published counter | Producer có phát sự kiện? |
| Confirm/return/s | Confirm, unroutable returned/dropped | Broker chấp nhận và route được? |
| Enqueue vào queue/s | Queue-exchange published counter | Queue nào đang nhận traffic? |
| Delivery/s | Push delivery + basic.get | Broker đang giao bao nhiêu lượt? |
| Consumer ACK/s | Queue acked counter | Consumer đang xác nhận bao nhiêu? |
| Redelivery/s và ratio | Queue redelivered counter | Có retry loop hay reconnect churn? |
| Ready/Unacked | Queue gauges | Nghẽn trước hay sau delivery? |
| Consumers và capacity | Consumer count và capacity | Listener có hoạt động? |
| Processing p95/p99 | Timer ứng dụng | Nghẽn do DB/downstream hay broker? |
| DLQ length/ingress | DLQ metrics | Lỗi đang được cách ly hay bỏ quên? |
| Broker alarms | Memory/disk/connection metrics | Broker có backpressure hay thiếu tài nguyên? |

**Ví dụ:** ACK rate 500/s có thể tốt nếu enqueue 300/s và đang drain backlog, nhưng xấu nếu enqueue 1.200/s và Ready liên tục tăng. Không kết luận dựa trên một panel.

Ngoài throughput, cần theo dõi **thời gian chờ trong queue** và **end-to-end latency** (từ khi event phát sinh đến commit nghiệp vụ). Queue depth thấp không bảo đảm độ trễ p99 thấp. Với stream, consumer offset lag/retention có semantics khác Ready/Unacked của queue thông thường.

### 17.1. SLO và bối cảnh cần thiết

Đối với mỗi queue quan trọng, lưu metadata: owner, mức ưu tiên, business SLO, retry/DLQ policy, queue type, dự kiến traffic và thời gian xử lý. Một queue batch chạy mỗi đêm có thể có rate 0 phần lớn ngày mà hoàn toàn bình thường.

Bổ sung bảng thay đổi triển khai, outage, peak traffic và DB latency lên dashboard. Những dữ kiện đó giúp phân biệt một regression mới với dao động hợp lệ của hệ thống.

## 18. Thiết kế cảnh báo tránh noise

Thay vì paging theo một ngưỡng đơn, kết hợp nhiều dấu hiệu có tính liên tục:

| Tình huống | Điều kiện gợi ý | Hành động đầu |
| --- | --- | --- |
| Consumer biến mất | Consumer count = 0 **và** Ready > 0 kéo dài | Kiểm tra deploy, listener, connection |
| Backlog tăng bền vững | Ready tăng 10–15 phút, ACK không theo kịp enqueue | Kiểm tra xử lý, DB, downstream |
| Consumer kẹt | Unacked cao gần prefetch × consumers, ACK rất thấp | Thread dump, DB latency, locks |
| Requeue loop | Redelivery rate/ratio cao **và** business success thấp | NACK policy, exception, retry/DLQ |
| Publish không route | Unroutable returned/dropped tăng | Exchange, binding, routing key |
| Broker thiếu tài nguyên | Memory/disk alarm, publish confirm latency tăng | Quota, disk, flow control |
| Producer ngừng gửi | Publish rate thấp hơn baseline trong giờ làm việc | Producer health, outbox, upstream |

**Ngưỡng thực tế cần baseline**, tối thiểu một lượng traffic đủ lớn, cửa sổ nhiều mẫu và quy tắc `for`. Không áp 10% redelivery cho mọi queue: một queue chỉ có một message/ngày sẽ cho tỷ lệ 100% nếu message đó được giao lại một lần, nhưng chưa chắc cần báo động hệ thống.

ACK rate thấp có thể là normal nếu no-ack mode hoặc không có traffic. Always check semantics và business outcome trước khi alert.

## 19. Metric ứng dụng Spring AMQP: thành công nghiệp vụ

RabbitMQ không biết consumer đã commit database hay phát API response thành công. Với Micrometer, đo:

- Business `processed_total{result="success|failure"}`.
- Processing latency qua Timer, phân biệt success/failure.
- Retry attempts, DLQ publish, idempotent duplicate detection.
- Connection recovery, listener exception, DB timeout.

Ví dụ lớp đo lường đơn giản (ứng dụng có dependency Micrometer):

```java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderProcessingMetrics {
    private final MeterRegistry registry;

    public OrderProcessingMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSuccess(long elapsedNanos) {
        registry.counter(
                "app.rabbitmq.order.processed",
                "result", "success").increment();

        Timer.builder("app.rabbitmq.order.processing")
                .tag("result", "success")
                .register(registry)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }

    public void recordFailure() {
        registry.counter(
                "app.rabbitmq.order.processed",
                "result", "failure").increment();
    }
}
```

Đo `System.nanoTime()` trước xử lý, ghi **success sau khi business transaction đã commit**, ghi failure khi xử lý bị lỗi. Instrumentation thực tế cần tránh ghi success rồi ném exception trước ACK mà không có idempotency. Khi dùng Spring Boot Actuator và Prometheus registry, các meter này có thể được xuất trên endpoint metrics của **ứng dụng**, tách biệt RabbitMQ broker exporter.

**Không đưa `messageId`, `eventId`, email, payload hoặc `orderId` vào label metric**, vì mỗi giá trị gần như duy nhất tạo time series mới. Dùng log/trace với kiểm soát dữ liệu nhạy cảm và truyền `traceparent`/`correlationId` phù hợp để tra cứu một event cụ thể.

Ví dụ message envelope ứng dụng:

```json
{
  "eventId": "evt-2026-00042",
  "type": "order.created",
  "occurredAt": "2026-11-28T07:00:00Z",
  "orderId": "order-42"
}
```

`eventId` phục vụ idempotency và trace một nghiệp vụ, **không** thay publisher confirms hoặc consumer ACK.

## 20. Quy trình xử lý sự cố từ rate đến nguyên nhân

Khi người dùng báo “đơn hàng chậm”, đi theo thứ tự:

1. **Xác định phạm vi:** cluster, vhost, queue, thời gian, consumer service, loại queue.
2. **Publisher:** publish in có tăng? Confirm latency/nacks/returns có bất thường?
3. **Routing:** publish out/queue enqueue có đúng binding/key? Có unroutable?
4. **Backlog:** Ready, Unacked và consumer count đang biến thiên thế nào?
5. **Delivery:** Push hay basic.get? Có redelivery nhiều không?
6. **ACK:** ACK rate có giảm? Prefetch, batch size và consumer latency?
7. **Ứng dụng:** Error logs, DB pool, external API, transaction, idempotency.
8. **Broker:** Node/cluster health, quorum leader, memory/disk alarms, flow control.
9. **Cải thiện có kiểm soát:** sửa code, thêm backoff/DLQ, tối ưu DB, scale consumer khi đủ capacity, điều chỉnh prefetch.
10. **Xác nhận phục hồi:** Ready giảm bền vững, Unacked trở về mức ổn định, ACK/business success tăng, latency/SLO đạt.

**Không purge queue hoặc tăng retry vô hạn chỉ để làm biểu đồ tạm thời đẹp hơn.** Những thao tác này có thể xóa dữ liệu hoặc tạo tải/duplicate mới, che mất nguyên nhân gốc.

## 21. Các bẫy diễn giải phổ biến

| Sai lầm | Vì sao sai? | Cách đúng |
| --- | --- | --- |
| So publish của exchange với ACK từ một queue fanout | Một publish có thể đi vào nhiều queue | So đúng topology, scope và queue |
| Cộng redelivery vào deliver_get | Redelivery là tập con delivery | `redelivery_ratio = redeliver/delivery` |
| Đồng nhất ACK với DB commit | App có thể ACK trước khi commit | Đo business success và idempotency |
| ACK=0 nghĩa consumer đã chết | Consumer có thể chạy no-ack | Quan sát no-ack delivery và app metrics |
| Gọi `rate()` trên Ready/Unacked | Đó là gauge, không phải counter | Giá trị, delta, deriv và trend |
| Redelivery=0 nghĩa không có duplicate | Producer có thể publish trùng eventId bằng message mới | Dedup theo event ID |
| Ready=0 nghĩa queue rỗng hoàn toàn | Unacked có thể lớn | Xem cả Ready/Unacked |
| `deliver_get` chỉ là push delivery | Bao gồm cả `basic.get` | Phân biệt `deliver` và `get` |
| Scrape một node rồi coi là toàn cluster | Nhiều metric node-local | Scrape node cần thiết, kiểm tra labels |
| Sum metric cluster-wide lặp trên từng node | Dẫn đến double-count | Tách metric node-local/cluster-wide |
| Bật per-object stats không giới hạn | Cardinality và resource overhead lớn | Dùng `/metrics/detailed` theo family |
| `metric absent = 0` | Có thể chưa bật exporter/family | Kiểm tra `up`, scrape logs, config |
| Theo dõi một cửa sổ rất ngắn | Burst và counter reset làm biểu đồ nhiễu | Nhiều cửa sổ + baseline |
| Queue trống nhưng người dùng chậm | Có thể queue nhận sai routing hoặc lỗi downstream | Correlate exchange, app, SLO |
| Đặt `eventId` vào metric label | Cardinality tăng không giới hạn | Dùng log/trace có kiểm soát |

## 22. Tiêu chí hoàn thành và câu hỏi tự kiểm tra

### Tiêu chí thực hành

Học viên cần chứng minh:

- Đã tạo message trên **broker test** và quan sát được publish, delivery, ACK và redelivery.
- Đọc `messages_ready`, `messages_unacknowledged` và `message_stats.*` từ UI/API.
- Phân biệt ACK của publisher với ACK consumer; Spring `AUTO` với AMQP no-ack.
- Bật Prometheus Plugin, chọn đúng family `queue_delivery_metrics` và `queue_coarse_metrics`.
- Viết được các truy vấn `rate()` cho publish, delivery, ACK và redelivery; không áp `rate()` cho Ready.
- Diễn giải được một tình huống Ready tăng, Unacked tăng hoặc redelivery tăng.
- Đề xuất cảnh báo có ngưỡng theo baseline, throughput tối thiểu và thời gian kéo dài.
- Liên kết metric broker với số business transaction thành công phía ứng dụng.

### Câu hỏi tự kiểm tra

1. Publish rate ở exchange có luôn bằng số message vào một queue không? Vì sao?
2. Với fanout vào ba queue, 100 publish có thể tạo bao nhiêu enqueue?
3. `deliver_get` gồm những bộ đếm nào?
4. `redeliver` là bộ đếm cộng thêm ngoài delivery hay là một tập con?
5. Một message NACK/requeue hai lần rồi ACK sẽ tạo bao nhiêu delivery, redelivery và ACK?
6. Vì sao ACK rate có thể thấp hơn delivery rate dù consumer vẫn hoạt động?
7. Spring `AcknowledgeMode.AUTO` có phải AMQP `autoAck=true` không?
8. Consumer no-ack có thể xử lý message khi ACK rate bằng 0 không?
9. Ready=0 nhưng Unacked rất lớn gợi ý vấn đề gì?
10. Delivery rate lớn hơn publish rate có chứng minh bug duplicate không?
11. Vì sao redelivery=0 không bảo đảm không có duplicate nghiệp vụ?
12. Publisher confirm ACK có bảo đảm consumer ACK không?
13. Vì sao không dùng `rate(messages_ready[5m])`?
14. Management `message_stats.publish` và `publish_details.rate` khác nhau ra sao?
15. `/metrics`, `/metrics/per-object` và `/metrics/detailed` khác nhau về cardinality?
16. Prometheus metric nào đếm consumer ACK theo queue?
17. Metric nào đếm redelivery và dùng denominator nào cho ratio?
18. Vì sao cần scrape từng node và tránh sum metric cluster-wide lặp?
19. Consumer dùng `basic.get` sẽ được phản ánh bởi những bộ đếm nào?
20. Vì sao cần metric từ ứng dụng để khẳng định business processing thành công?
21. Những chỉ dấu nào giúp phân biệt poison-message loop và backlog thông thường?
22. Queue trống nhưng publish vẫn tăng: bạn sẽ kiểm tra routing/return ở đâu?
23. Tại sao prefetch quá cao có thể làm Unacked lớn mà không tăng throughput?
24. Khi nào tăng concurrency hợp lý và khi nào nên tối ưu DB trước?
25. Nếu không có traffic, redelivery ratio có nên kích hoạt alert không?
26. Vì sao đưa `eventId` vào Prometheus label là nguy hiểm?
27. Điều gì xảy ra khi consumer ACK trước khi commit rồi bị crash?
28. Vì sao nên quan sát processing latency p95/p99 bên cạnh tốc độ ACK?
29. Vì sao việc thay đổi policy TTL/DLX có thể làm backlog giảm mà ACK không tăng?
30. Những chỉ số nào nên đồng thời cải thiện trước khi kết luận sự cố đã phục hồi?

## Tài liệu tham khảo

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Management Plugin: Statistics Interval and Message Rates](https://www.rabbitmq.com/docs/management)
- [RabbitMQ — HTTP API Reference: Message Statistics](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide: Redelivery and Duplicates](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Quorum Queue Delivery Limits](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP — Consumer Acknowledgements](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — RabbitTemplate and Publishing](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Prometheus — Query Functions: rate, increase, delta](https://prometheus.io/docs/prometheus/latest/querying/functions/)
