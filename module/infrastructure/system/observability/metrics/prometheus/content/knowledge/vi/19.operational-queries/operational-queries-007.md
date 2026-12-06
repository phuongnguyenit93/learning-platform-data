# Theo dõi hàng đợi, số kết nối và khả năng xử lý tồn đọng

## 1. Vì sao queue depth không đủ để đánh giá sức khỏe hệ thống?

Một dịch vụ Java/Spring Boot xử lý thanh toán có thể nhận sự kiện từ message broker, lưu message vào queue và để các consumer xử lý bất đồng bộ. Hàng đợi nhiều message không nhất thiết là lỗi: nó giúp hấp thụ traffic theo đợt. Vấn đề xuất hiện khi tốc độ công việc đến vượt năng lực xử lý trong thời gian dài, message cũ vi phạm SLO, hoặc các consumer mất kết nối/bị kẹt.

Ví dụ tại một thời điểm:

~~~text
Ready messages:           8.000
Unacknowledged/in-flight: 2.000
Total backlog:           10.000
Publish rate:               150 message/s
ACK completion rate:        120 message/s
Active consumers:            12
~~~

Nếu hai flow rates ổn định và không có retry, expiry, purge hay dead-letter làm thay đổi tồn kho, backlog sẽ **tăng xấp xỉ 30 message/s**. Chỉ tăng số kết nối TCP không đảm bảo tình hình cải thiện: consumer có thể đang chờ DB, gọi dịch vụ ngoài hoặc retry cùng một message.

Đây là bài thuộc chương **Truy vấn vận hành** trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Mục tiêu phù hợp với việc vận hành Prometheus từ metrics chuỗi thời gian, scrape, discovery/relabeling, PromQL, thiết kế nhãn, recording/alerting rules, lưu trữ TSDB, tích hợp Grafana và kiểm soát hiệu năng/cardinality.

### Sau bài học, bạn có thể

1. Phân biệt số message **ready**, **unacknowledged/in-flight**, **total**, tuổi message lâu nhất và DLQ.
2. Chọn gauge/counter/histogram phù hợp cho backlog, ingress, throughput, connections và processing latency.
3. Viết PromQL để tính tốc độ nhận, tốc độ ACK, net growth và độ dốc backlog.
4. Ước lượng thời gian thu hồi tồn đọng khi năng lực xử lý vượt tốc độ đến, nhận diện trường hợp **không có ETA hữu hạn**.
5. Đánh giá số connections, consumers và busy slots mà không đồng nhất chúng với throughput thật.
6. Thiết kế recording rules, alerts và Grafana dashboard có đơn vị/ngữ nghĩa đúng.
7. Phát hiện dữ liệu thiếu, đếm trùng, label mismatch và dấu hiệu retry storm.
8. Điều tra một sự cố queue growing theo quy trình từ broker tới worker và các dịch vụ phụ thuộc.

## 2. Mô hình stock-flow của hàng đợi

~~~mermaid
flowchart LR
    P["Producer<br/>λ message/s"] --> Q["Message broker"]
    Q --> R["Ready"]
    R --> C["Consumer<br/>Unacked / In-flight"]
    C -->|"ACK success"| D["Completed<br/>μ message/s"]
    C -->|"Retry / requeue"| R
    C -->|"Dead-letter / reject"| E["DLQ"]
    C -->|"DB/API"| F["Downstream dependency"]
~~~

Các khái niệm phải được định nghĩa theo **broker thực tế**:

| Đại lượng | Loại metric | Ý nghĩa |
| --- | --- | --- |
| Ready | Gauge | Message đang chờ được giao cho consumer |
| Unacked | Gauge | Message đã giao nhưng chưa được xác nhận hoàn tất |
| Total backlog | Gauge | Thường là ready + unacked theo định nghĩa broker |
| Published / enqueued | Counter | Lượt message đến trong vòng đời counter |
| Acknowledged / completed | Counter | Lượt message được xác nhận hoàn tất hoặc loại khỏi queue |
| Consumers | Gauge | Số consumer broker nhận diện, không phải số task thực thi song song |
| Connections | Gauge | Kết nối broker, DB hoặc pool theo phạm vi đo |
| Dead-lettered / retried | Counter | Lượt chuyển DLQ hoặc retry; một message có thể bị tính nhiều lần |
| Oldest message timestamp | Gauge | Unix timestamp nghiệp vụ của message lâu nhất theo trạng thái |
| Processing duration | Histogram | Phân phối thời gian xử lý task |
| End-to-end duration | Histogram | Phân phối thời gian từ tạo tới hoàn tất message |

### 2.1. Phương trình cân bằng

Với `B` là **tổng message còn tồn đọng**, `λ` là tốc độ nhập message mới, `μ` là tốc độ message **rời queue vĩnh viễn**:

~~~text
B(t + Δt) - B(t) ≈ arrivals - permanent removals
dB/dt ≈ λ - μ
~~~

Trong mô hình đơn giản, `μ` có thể được đo bằng tốc độ ACK. Nhưng tùy broker:

- Message có thể expire hoặc bị purge.
- Retry/requeue có thể quay lại chính queue hay một retry queue khác.
- Một lượt deliver không nhất thiết là một message được xử lý thành công.
- DLQ transfer có thể làm giảm main queue nhưng **không phải hoàn thành nghiệp vụ**.
- Queue có nhiều partition và consumer group với định nghĩa backlog khác nhau.

**Không khẳng định công thức λ−μ đúng tuyệt đối trước khi xác minh nguồn counter và vòng đời message.** Nó là một mô hình vận hành giúp giải thích xu hướng, phải kiểm tra bằng gauge backlog thực tế.

### 2.2. Ready giảm không có nghĩa công việc đã hoàn thành

Nếu ready giảm từ 8.000 xuống 2.000 nhưng unacked tăng từ 2.000 lên 8.000, total vẫn là **10.000**. Broker chỉ chuyển message từ trạng thái đang chờ sang đã giao; chưa chắc consumer ACK một message nào.

Vì vậy dashboard nên hiển thị **ready**, **unacked** và **total** cùng lúc. Một hệ thống có ready=0, unacked=10.000 vẫn có thể đang bị kẹt.

## 3. Thiết kế metrics và nhãn an toàn

Các tên metric trong bảng dưới đây là **tên minh họa dành cho instrumentation nội bộ**, không phải tên bắt buộc của Prometheus/RabbitMQ/Kafka.

| Metric minh họa | Kiểu | Đơn vị |
| --- | --- | --- |
| `work_queue_messages_ready` | Gauge | message |
| `work_queue_messages_unacked` | Gauge | message |
| `work_queue_messages_total` | Gauge | message |
| `work_queue_published_total` | Counter | message |
| `work_queue_acked_total` | Counter | message |
| `work_queue_retried_total` | Counter | lượt retry |
| `work_queue_dead_lettered_total` | Counter | message |
| `work_queue_consumers` | Gauge | consumer |
| `work_queue_oldest_message_timestamp_seconds` | Gauge | Unix seconds |
| `worker_active_connections` | Gauge | connection |
| `worker_connection_limit` | Gauge | connection |
| `worker_busy_slots` | Gauge | slot |
| `worker_max_slots` | Gauge | slot |
| `worker_processing_duration_seconds_bucket` | Classic histogram | quan sát theo ranh giới giây |

Các labels thường có ích:

~~~text
cluster, namespace, queue, service, instance, pool
~~~

Hạn chế nhãn giá trị tăng vô hạn như `message_id`, `order_id`, `user_id`, `trace_id` hoặc payload. Ngay cả nhãn `queue` cũng có nguy cơ cardinality cao nếu ứng dụng tạo một queue cho **từng người dùng hoặc đơn hàng**.

### 3.1. Chọn PromQL theo loại metric

| Bạn muốn biết | Kiểu dữ liệu | Công cụ |
| --- | --- | --- |
| Backlog hiện tại | Gauge | Selector, `sum/max` nếu phạm vi phù hợp |
| Backlog có xu hướng tăng? | Gauge theo thời gian | `deriv(gauge[15m])` |
| Message đến/giây | Counter | `rate(published_total[5m])` |
| Message ACK/giây | Counter | `rate(acked_total[5m])` |
| Tổng message trong một giờ | Counter | `increase(counter[1h])` |
| Số kết nối đang dùng | Gauge | Giá trị hiện thời, quota ratio |
| Age của message | Timestamp gauge | `time()-timestamp_seconds` |
| P95 thời gian xử lý | Histogram | `histogram_quantile` sau `rate` và aggregation |

`rate()` được thiết kế cho **counter**, có xử lý reset. Không dùng `rate(work_queue_messages_total[5m])` để gọi là publish rate; queue depth là **gauge**.

## 4. Ví dụ RabbitMQ và khác biệt với Kafka

Theo tài liệu RabbitMQ, các detailed queue metrics có thể bao gồm:

~~~text
rabbitmq_detailed_queue_messages_ready
rabbitmq_detailed_queue_messages_unacked
rabbitmq_detailed_queue_messages
rabbitmq_detailed_queue_consumers
rabbitmq_detailed_queue_head_message_timestamp
~~~

- `messages_ready`: ready messages.
- `messages_unacked`: đã giao nhưng chưa ACK.
- `messages`: ready cộng unacked.
- `consumers`: số consumer trên queue.
- `head_message_timestamp`: timestamp message đầu hàng đợi, nếu exporter/broker cung cấp.

Các metric chi tiết có thể cần cấu hình riêng và tăng chi phí theo số queue. Không giả định mọi metric nêu trên đã tồn tại ở mọi phiên bản hoặc endpoint; kiểm tra endpoint thực và tài liệu của plugin.

**Kafka consumer lag** là độ lệch offset theo partition/consumer group, không trực tiếp là `ready+unacked` như RabbitMQ. Với Kafka phải xác định semantics của committed offsets, producer offsets, rebalance và retention trước khi áp dụng ETA/delta.

### 4.1. Cảnh báo đếm trùng từ cluster replicas

Một exporter có thể xuất mỗi queue một lần, nhưng hệ thống khác có thể xuất **cùng giá trị toàn cluster trên nhiều replica**. Nếu hai replica cùng báo total=10.000, câu:

~~~promql
sum by(cluster,queue) (work_queue_messages_total)
~~~

trả 20.000 — **sai backlog thật**.

Kiểm tra trước:

~~~promql
count by(cluster,queue) (work_queue_messages_total)
~~~

Nếu schema yêu cầu **một series/queue** mà kết quả lớn hơn một, cần xác minh. Trường hợp tất cả replicas báo cùng một global gauge, `max by(cluster,queue)` có thể là cách khử trùng đúng **sau khi kiểm chứng nguồn**. Với các partitions thật sự độc lập, `sum` mới cần thiết. Không tùy tiện chọn `max`/`sum` chỉ để tạo đồ thị đẹp.

## 5. Theo dõi queue depth, ready và unacked

### 5.1. Đọc giá trị hiện thời

~~~promql
work_queue_messages_ready{cluster="prod"}
~~~

~~~promql
work_queue_messages_unacked{cluster="prod"}
~~~

~~~promql
work_queue_messages_total{cluster="prod"}
~~~

Với một nguồn hợp lệ có:

~~~text
ready = 8.000
unacked = 2.000
total = 10.000
~~~

nên đối chiếu tổng với `ready+unacked`. Nếu không khớp, cần xem định nghĩa metric, thời điểm scrape, tính năng broker hoặc các trạng thái message khác.

### 5.2. Xem top queues

Sau khi đã chuẩn hóa để có **một gauge total đúng/queue**:

~~~promql
topk(10, work_queue_messages_total{cluster="prod"})
~~~

Nếu mỗi queue có nhiều replica reports, truy vấn trên có thể trả 10 series thuộc cùng một vài queue. Phải khử trùng hoặc tổng hợp đúng theo ownership **trước** `topk()`.

### 5.3. Tổng backlog theo service

Khi mỗi queue có một nguồn hợp lệ, nhãn `service` đại diện service sở hữu queue và mỗi queue thuộc đúng một service:

~~~promql
sum by(cluster,service) (work_queue_messages_total)
~~~

Không dùng tổng backlog toàn service để phát hiện mọi queue nóng. Một queue có priority cao đang đói có thể bị che bởi hàng loạt queue bình thường.

## 6. Đo ingress, ACK throughput và net flow

### 6.1. Tốc độ publish và hoàn tất

Nếu metrics là counters theo queue:

~~~promql
rate(work_queue_published_total{cluster="prod"}[5m])
~~~

~~~promql
rate(work_queue_acked_total{cluster="prod"}[5m])
~~~

Nếu có thêm `producer_instance` hoặc `worker_instance`, phải aggregate trên các nguồn độc lập, **sau khi rate từng counter**:

~~~promql
sum by(cluster,queue) (
  rate(work_queue_published_total{cluster="prod"}[5m])
)
~~~

~~~promql
sum by(cluster,queue) (
  rate(work_queue_acked_total{cluster="prod"}[5m])
)
~~~

Mỗi message phải được đếm một lần trong counters tương ứng. Counter deliver/retry thường **không** có cùng ý nghĩa với ACK success; nếu một message được deliver ba lần, deliver rate có thể lớn hơn số công việc thực sự hoàn tất.

### 6.2. Net arrival theo queue

~~~promql
sum by(cluster,queue) (
  rate(work_queue_published_total[5m])
)
-
on(cluster,queue)
sum by(cluster,queue) (
  rate(work_queue_acked_total[5m])
)
~~~

Biểu thức trả message/s:

- Dương: theo mô hình, queue có xu hướng **tăng**.
- Âm: tốc độ ACK vượt ingress, có tiềm năng **giảm**.
- Gần 0: có thể ổn định ở backlog nhỏ **hoặc tồn đọng lớn**.

Nếu hai phía không có cùng nhãn, cần tổng hợp về khóa chung như `cluster,queue` trước khi dùng phép trừ. Nếu một phía thiếu sample, phép trừ **không tự trả 0**.

### 6.3. Ví dụ tính tay

~~~text
Backlog B = 10.000 message
Ingress λ = 150 message/s
ACK μ = 120 message/s

Net arrival = λ - μ = +30 message/s
Sau 10 phút, tăng ước tính 30 × 600 = 18.000 message.
~~~

Dự báo này chỉ hợp lệ nếu tốc độ giữ nguyên và không có các loại removal khác. Thực tế cần quan sát backlog gauge để biết có tồn tại mismatch giữa hai mô hình hay không.

### 6.4. Độ dốc gauge

Với một series total/queue:

~~~promql
deriv(work_queue_messages_total[15m])
~~~

`deriv()` tính độ dốc hồi quy tuyến tính của gauge, đơn vị xấp xỉ **message/giây**.

Một lựa chọn khác:

~~~promql
delta(work_queue_messages_total[15m])
~~~

`delta()` ước lượng mức thay đổi gauge trong cửa sổ. Nó không tương đương counter increase, cũng không phải một phép đếm message đến. Có thể so sánh độ dốc gauge và net flow để tìm dấu hiệu retry, expiry hoặc số liệu không nhất quán.

## 7. Khả năng xử lý hết tồn đọng và ETA

### 7.1. Phân biệt hai câu hỏi

- **Producer dừng gửi việc mới:** ước lượng `ETA ≈ B/μ` nếu tốc độ hoàn tất dương và ổn định.
- **Producer tiếp tục gửi với tốc độ λ:** ước lượng `ETA ≈ B/(μ−λ)`, **chỉ khi μ>λ**.

Giả sử tăng consumer capacity để ACK được 200 message/s, ingress vẫn 150 message/s và backlog 10.000:

~~~text
Net drain = 200 - 150 = 50 message/s
ETA ≈ 10.000 / 50 = 200 giây = 3 phút 20 giây.
~~~

Nếu dùng `B/μ=50 giây` trong khi producer vẫn tiếp tục, bạn đã đánh giá quá lạc quan. Khi `μ≤λ`, không có ETA dương hữu hạn theo mô hình tốc độ hiện tại.

### 7.2. PromQL ETA có điều kiện

Giả sử `work_queue_messages_total` là **một gauge/queue** có nhãn `cluster,queue`, còn các counters được cộng đúng theo queue:

~~~promql
(
  work_queue_messages_total
  /
  on(cluster,queue)
  (
    sum by(cluster,queue) (rate(work_queue_acked_total[10m]))
    -
    sum by(cluster,queue) (rate(work_queue_published_total[10m]))
  )
)
and on(cluster,queue)
(
  (
    sum by(cluster,queue) (rate(work_queue_acked_total[10m]))
    -
    sum by(cluster,queue) (rate(work_queue_published_total[10m]))
  ) > 0
)
~~~

Kết quả là **giây**, chỉ khi net drain dương và các chuỗi hai bên tồn tại. Nếu query không trả sample cho một queue, điều đó có thể nghĩa là **không thể drain theo tốc độ hiện tại**, hoặc **thiếu telemetry**. Cần phân biệt bằng panel/rule khác.

**Không dùng `clamp_min(μ−λ,1e-9)` để “sửa” ETA khi μ≤λ:** điều đó tạo một ETA dương rất lớn nhưng gây hiểu nhầm về trạng thái thực tế.

### 7.3. Hạn chế của ETA

ETA là ước lượng, không phải cam kết:

- Task duration biến thiên và có long-tail.
- Worker concurrency, prefetch, DB connections và quotas có thể thay đổi.
- Producer có burst hoặc chu kỳ ngày/tuần.
- Retry và requeue khiến ACK count không đại diện business completion.
- Message bị expire/purge/dead-letter; flow model chưa tính đủ.
- Partition/priority queue làm một số message có thể bị đói.
- Hàng đợi gần rỗng, μ ước lượng từ cửa sổ cũ có thể không còn đại diện.

Muốn dùng ETA để ra quyết định autoscaling, nên kiểm tra cả độ dốc backlog thật, age, processing duration và xu hướng ở nhiều cửa sổ (5m/30m/1h).

## 8. Tuổi message và deadline/SLO

### 8.1. Oldest ready age

Một gauge có giá trị Unix seconds của message ready lâu nhất:

~~~text
work_queue_oldest_message_timestamp_seconds{cluster="prod",queue="payments"} 1760000000
~~~

Nếu exporter đảm bảo semantics ấy, tính tuổi:

~~~promql
time() - work_queue_oldest_message_timestamp_seconds
~~~

Đây là **thời gian chờ message ready lâu nhất**, không phải p95 latency của tất cả message.

Nếu exporter có thể giữ timestamp cũ hoặc dùng 0 khi queue rỗng, lọc:

~~~promql
(
  time() - work_queue_oldest_message_timestamp_seconds
)
and on(cluster,queue)
(
  work_queue_messages_ready > 0
)
~~~

Hai series phải cùng định danh queue. Khi metric timestamp **không có sample**, biểu thức age sẽ vắng mặt, không tự trả 0.

### 8.2. Cảnh báo tuổi message

~~~promql
(
  time() - work_queue_oldest_message_timestamp_seconds > 300
)
and on(cluster,queue)
(
  work_queue_messages_ready > 0
)
~~~

Ngưỡng 300 giây là ví dụ (5 phút). Cần đặt theo chính sách xử lý và thực tế tuổi công việc.

### 8.3. Ready age, unacked age và end-to-end age

- **Ready age:** message còn chờ giao, dùng timestamp của head nếu broker hỗ trợ.
- **Unacked age:** một message đã giao nhưng consumer giữ lâu; cần metric/timestamp riêng.
- **Processing latency:** thời gian consumer bắt đầu xử lý tới lúc hoàn tất.
- **End-to-end latency:** thời gian producer tạo message tới hoàn thành nghiệp vụ.

Một queue có ready=0 nhưng 1.000 unacked bị kẹt không được phát hiện bằng oldest **ready** age. Nếu SLO nói về end-to-end, hãy instrument duration hoặc heartbeat xuyên pipeline.

### 8.4. Little's law không phải p95 hay ETA drain

Trong điều kiện hệ thống ổn định và thống nhất phạm vi đo, Little's law có dạng:

~~~text
L = λ × W
W ≈ L / λ
~~~

L là số công việc trung bình trong **hệ thống được định nghĩa**, λ là throughput trung bình và W là **thời gian trung bình** ở trong phạm vi đó.

Không lấy backlog/throughput trong một sự cố queue growing rồi gọi là p95 end-to-end latency hoặc deadline chắc chắn. Muốn p95 thực sự phải đo phân phối thời gian của từng message, thường bằng histogram.

## 9. Số connections: hiểu rõ kết nối nào và giới hạn nào

Một worker có thể dùng nhiều loại connection: broker TCP connections, DB connection pool, HTTP client connections. Các metric và quota tương ứng **không thể cộng lẫn nhau**.

### 9.1. Per-instance connection utilization

Giả sử:

~~~text
worker_active_connections{cluster="prod",service="payments-worker",instance="a"} 32
worker_connection_limit{cluster="prod",service="payments-worker",instance="a"} 40
~~~

Tỷ lệ:

~~~promql
100 *
worker_active_connections
/
on(cluster,service,instance)
worker_connection_limit
~~~

= **80%** cho instance a. Khi có nhiều pool một instance, thêm `pool` vào khóa matching để không ghép nhầm.

### 9.2. Tổng kết nối và tổng giới hạn theo service

~~~promql
100 *
sum by(cluster,service) (worker_active_connections)
/
on(cluster,service)
sum by(cluster,service) (worker_connection_limit)
~~~

Đây là tỷ lệ **tổng active / tổng limit**, không phải trung bình tỷ lệ các instance. Khi các pool có limit khác nhau, trung bình phần trăm theo instance có thể tạo câu trả lời khác.

Một instance bão hòa vẫn có thể bị che dưới tỷ lệ toàn service. Xem thêm top các instance:

~~~promql
topk(
  5,
  worker_active_connections
  /
  on(cluster,service,instance)
  worker_connection_limit
)
~~~

### 9.3. Connection headroom

~~~promql
clamp_min(
  worker_connection_limit
  - on(cluster,service,instance) worker_active_connections,
  0
)
~~~

Kết quả biểu diễn số kết nối có thể cấp thêm theo **giới hạn đo được**, với điều kiện metrics cùng pool và cùng phạm vi.

Tuy nhiên headroom về quota không bảo đảm downstream khỏe: một DB có CPU 100% vẫn có thể trả truy vấn rất chậm dù pool chưa đầy. Nếu exporter có pending-acquisition gauge, timeout/error counter, nên quan sát chúng song song.

### 9.4. Consumers không đồng nghĩa connections hay worker slots

- Một TCP connection có thể mang nhiều consumer/channel.
- Một consumer có thể giữ nhiều unacked messages vì prefetch.
- Một worker có nhiều slots nhưng bị block trên network/DB.
- Autoscale consumers không tăng throughput nếu broker partition hoặc external API là điểm nghẽn.
- Broker có connections cao không nhất thiết là queue đang drain.

Vì vậy **consumer count là tín hiệu về hiện diện**, không phải một con số đo năng lực xử lý task/s.

## 10. Concurrency, thời gian xử lý và throughput

Giả sử worker đo:

~~~text
worker_busy_slots{service="payments-worker",instance="a"} 18
worker_max_slots{service="payments-worker",instance="a"} 20
~~~

Tỷ lệ busy slots:

~~~promql
100 *
sum by(service) (worker_busy_slots)
/
on(service)
sum by(service) (worker_max_slots)
~~~

Nếu một worker có 20 slots và mean processing duration khoảng 0,5 giây, năng lực lý thuyết trong môi trường ổn định có thể xấp xỉ:

~~~text
20 / 0,5 = 40 tasks/s
~~~

Nhưng điều kiện **slots luôn có việc, không chờ bottleneck khác, task độc lập** hiếm khi hoàn toàn đúng. Đó là ước lượng giúp hình thành giả thuyết, không phải throughput được đo.

### 10.1. P95 processing latency từ histogram

Với classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(worker_processing_duration_seconds_bucket[5m])
  )
)
~~~

Kết quả có đơn vị **giây**, là p95 thời gian thực thi theo phạm vi instrumentation. Nó **không gồm thời gian chờ queue** nếu timer chỉ bắt đầu khi consumer nhận việc.

### 10.2. Tín hiệu kết hợp để chẩn đoán

| Queue/worker pattern | Giả thuyết cần kiểm tra |
| --- | --- |
| Ready tăng, unacked thấp, consumers=0 | Không có worker đang đọc / cấu hình subscribe sai |
| Ready giảm, unacked tăng mạnh | Prefetch cao hoặc consumer xử lý/ACK chậm |
| ACK rate giảm, processing p95 tăng | Worker/downstream chậm |
| Consumer count tăng, ACK không tăng | Scaling không giải được bottleneck |
| Connection ratio >90%, pending/timeouts tăng | Bão hòa pool hoặc connection leak |
| Retry/DLQ rate tăng | Task lỗi, poison message hoặc dependency thất bại |
| Backlog tăng khi publish rate tăng đột ngột | Capacity chưa theo kịp burst |
| Backlog ổn nhưng oldest ready age tăng | Priority starvation hoặc exporter age không được cập nhật đúng |

Bảng là **định hướng điều tra**, không phải kết luận nguyên nhân chỉ từ một metric.

## 11. Recording rules dùng lại trong dashboards và alerts

**Chỉ dùng ví dụ này khi** broker/exporter thực sự cung cấp gauge tổng/queue thống nhất. Nếu mỗi replica cùng xuất một **global queue total**, `max by(cluster,queue)` có thể loại trùng; nếu từng replica báo **partition riêng**, cần `sum` thay thế.

~~~yaml
groups:
  - name: queue-operational
    interval: 30s
    rules:
      - record: queue:backlog:messages
        expr: |
          max by(cluster,queue) (
            work_queue_messages_total
          )

      - record: queue:published:rate5m
        expr: |
          sum by(cluster,queue) (
            rate(work_queue_published_total[5m])
          )

      - record: queue:acked:rate5m
        expr: |
          sum by(cluster,queue) (
            rate(work_queue_acked_total[5m])
          )

      - record: queue:net_arrival:rate5m
        expr: |
          queue:published:rate5m
          - on(cluster,queue)
          queue:acked:rate5m

      - record: queue:net_drain:rate5m
        expr: |
          queue:acked:rate5m
          - on(cluster,queue)
          queue:published:rate5m
~~~

**Ghi nhớ:** `max` ở đây có ý nghĩa khử trùng các bản báo **cùng một gauge total**. Nếu thiết kế chỉ có một exporter/queue, có thể loại bước `max`; nếu mỗi shard có backlog riêng, cần tổng hợp qua shard. Mọi recording rules thêm series vào TSDB, không xóa series gốc.

### 11.1. ETA dựa trên recording rules

~~~promql
(
  queue:backlog:messages
  /
  on(cluster,queue)
  queue:net_drain:rate5m
)
and on(cluster,queue)
(
  queue:net_drain:rate5m > 0
)
~~~

Có thể hiển thị đơn vị **seconds** ở Grafana. Khi net drain không dương hoặc thiếu metric, ETA không có sample; dashboard cần hiển thị trạng thái riêng.

## 12. Alerting rules theo hành vi, không chỉ giá trị tức thời

### 12.1. Backlog cao và tiếp tục tăng

~~~yaml
groups:
  - name: queue-health
    interval: 30s
    rules:
      - alert: QueueBacklogGrowing
        expr: |
          (queue:backlog:messages > 10000)
          and on(cluster,queue)
          (deriv(queue:backlog:messages[15m]) > 1)
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Backlog {{ $labels.queue }} tăng liên tục"
          description: "Backlog trên 10.000 và độ dốc trên 1 msg/s."
~~~

Ở đây `deriv` tính độ dốc dựa trên **gauge được recording**. Ngưỡng 10.000 và 1 msg/s cần điều chỉnh theo đặc tính queue/SLO. Độ dốc tuyến tính dương không chứng minh sẽ tiếp tục tăng mãi.

### 12.2. Backlog lớn nhưng ACK gần dừng

~~~yaml
      - alert: QueueProcessingStalled
        expr: |
          (queue:backlog:messages > 1000)
          and on(cluster,queue)
          (queue:acked:rate5m < 0.1)
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Queue {{ $labels.queue }} có backlog và ít ACK"
~~~

Nếu `queue:acked:rate5m` **mất hẳn**, RHS trống và alert trên có thể không firing. Cần alert **missing metrics** độc lập.

### 12.3. Oldest ready age vượt SLO

~~~yaml
      - alert: QueueOldestReadyTooOld
        expr: |
          (
            time() - work_queue_oldest_message_timestamp_seconds > 300
          )
          and on(cluster,queue)
          (work_queue_messages_ready > 0)
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Queue {{ $labels.queue }} có message chờ quá 5 phút"
~~~

Điều kiện chỉ áp dụng khi metric timestamp có nghĩa đối với ready message. Một task đang kẹt ở unacked cần alert khác.

### 12.4. Queue không còn consumer

~~~yaml
      - alert: QueueNoConsumers
        expr: |
          (work_queue_consumers == 0)
          and on(cluster,queue)
          (work_queue_messages_total > 0)
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Queue {{ $labels.queue }} còn backlog nhưng không có consumer"
~~~

Nếu metric consumers mất hẳn, nó **không tự thành 0**. Phải kiểm tra exporter/target/metric absence riêng.

### 12.5. Connection pool gần đầy

~~~yaml
  - name: worker-pool
    interval: 30s
    rules:
      - alert: WorkerPoolConnectionsSaturated
        expr: |
          (
            worker_active_connections
            /
            on(cluster,service,instance)
            worker_connection_limit
          ) > 0.9
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Pool kết nối gần bão hòa trên {{ $labels.instance }}"
~~~

Chú ý key `pool` nếu một instance có nhiều pools, denominator zero và các nhãn triển khai. Dùng thêm gauge pending và timeout counter (nếu có) để xác nhận pool là nút thắt.

### 12.6. Cảnh báo mất dữ liệu

Một exporter target đang lỗi scrape:

~~~promql
up{job="queue-exporter"} == 0
~~~

Không còn target nào trong job:

~~~promql
absent(up{job="queue-exporter"})
~~~

Metric của một queue bắt buộc không còn:

~~~promql
absent(work_queue_messages_total{cluster="prod",queue="payments"})
~~~

Đối với **nhiều queue bắt buộc**, một selector tổng quát không thể tự suy ra queue nào bị mất nếu các queue khác vẫn còn. Cần metric inventory/expected queue list hoặc rules riêng theo đối tượng ổn định.

**Đừng dùng so sánh có `bool` trực tiếp cho alert**: các sample có giá trị 0 vẫn có mặt và có thể làm alert firing. Dùng phép lọc `>`/`==` bình thường.

## 13. Dashboard Grafana tối thiểu

| Panel | Biểu thức hoặc nguồn | Đơn vị / cách đọc |
| --- | --- | --- |
| Queue ready và unacked | `work_queue_messages_ready` và `work_queue_messages_unacked` | Message |
| Total backlog | `queue:backlog:messages` | Message |
| Backlog trend | `deriv(queue:backlog:messages[15m])` | Message/s (xấp xỉ) |
| Top queues | `topk(10,queue:backlog:messages)` | Message |
| Publish rate | `queue:published:rate5m` | Message/s |
| ACK rate | `queue:acked:rate5m` | Message/s |
| Net drain | `queue:net_drain:rate5m` | Message/s |
| Drain ETA | Backlog / net drain với guard >0 | Giây, chỉ là ước lượng |
| Oldest ready age | `time()-work_queue_oldest_message_timestamp_seconds` | Giây |
| Consumer count | `work_queue_consumers` | Consumer |
| Connection pressure | `active_connections/connection_limit` | Tỷ lệ hoặc % |
| Worker concurrency | `worker_busy_slots/worker_max_slots` | Tỷ lệ hoặc % |
| Worker processing p95 | `histogram_quantile(0.95, sum by(service,le)(rate(worker_processing_duration_seconds_bucket[5m])))` | Giây |
| Retry/DLQ rate | `rate(work_queue_retried_total[5m])`, `rate(work_queue_dead_lettered_total[5m])` | Lượt/s |
| Exporter health | `up{job="queue-exporter"}` | 0/1 scrape |

### 13.1. Ba trạng thái giao diện phải tách rõ

1. **Backlog=0 và telemetry hợp lệ:** queue thực sự rỗng theo metric.
2. **Backlog>0 nhưng μ≤λ:** queue còn tồn và không có ETA hữu hạn theo model.
3. **No data:** metric thiếu hoặc query không match; không thể suy luận queue rỗng.

Nếu Grafana ép No data thành 0, phải ghi chú rõ đó là **chính sách hiển thị**, không phải một sample đã được Prometheus đo. Đặt tên panel và đơn vị phản ánh đúng bản chất: *messages*, *messages/s*, *seconds*, *connections*, *percent*.

## 14. Runbook: xử lý sự cố backlog tăng liên tục

### Bước 1 — Xác minh exporter và nguồn queue

~~~promql
up{job="queue-exporter"}
~~~

~~~promql
work_queue_messages_total{cluster="prod",queue="payments"}
~~~

Kiểm tra label set, số series theo queue, trạng thái target discovery và metric có per-node/per-partition/cluster-wide semantics hay không.

### Bước 2 — Đọc ready/unacked/total

| Biểu hiện | Giả thuyết cần kiểm tra |
| --- | --- |
| Ready tăng, unacked rất thấp | Consumer thiếu hoặc broker giao việc chậm |
| Ready thấp, unacked rất cao | Prefetch lớn, consumer chậm ACK hoặc downstream bị chặn |
| Cả ready và unacked tăng | Ingress cao hơn completion, bottleneck kéo dài |
| Ready về 0, total vẫn cao | Work đang in-flight, chưa hoàn tất |
| Total giảm đột ngột nhưng ACK không tăng | Queue bị purge/expire/move DLQ hoặc telemetry sai |
| Oldest ready age tăng dù depth ổn | Priority starvation, message kẹt hoặc exporter age sai |

Không kết luận nguyên nhân chỉ từ một gauge. Đối chiếu lifecycle trong broker, code consumer và logs/traces.

### Bước 3 — So sánh ingress và throughput

~~~promql
queue:published:rate5m
~~~

~~~promql
queue:acked:rate5m
~~~

~~~promql
queue:net_arrival:rate5m
~~~

Nếu nguồn đang có lịch sử, so sánh cùng mốc một ngày trước:

~~~promql
queue:published:rate5m
-
on(cluster,queue)
queue:published:rate5m offset 1d
~~~

Cần retention đủ dài, schema nhãn ổn định và không dùng tên queue động. Một biểu thức offset chỉ đọc lịch sử, không làm TSDB tự phục hồi dữ liệu cũ đã bị xóa.

### Bước 4 — Kiểm tra consumers và connections

~~~promql
work_queue_consumers{cluster="prod",queue="payments"}
~~~

~~~promql
worker_active_connections
/
on(cluster,service,instance)
worker_connection_limit
~~~

Kiểm tra thêm HikariCP pending/timeout nếu dùng DB, CPU throttling, GC, queue consumer exceptions, broker flow control, network và external API quotas.

### Bước 5 — Kiểm tra retry, poison messages và DLQ

~~~promql
sum by(cluster,queue) (
  rate(work_queue_retried_total[5m])
)
~~~

~~~promql
sum by(cluster,queue) (
  rate(work_queue_dead_lettered_total[5m])
)
~~~

ACK/deliver tăng nhưng số công việc hoàn tất theo nghiệp vụ không tăng có thể là **retry loop**. Cần kiểm tra idempotency, backoff, poison messages, dead-letter handling và số lượt xử lý trùng.

### Bước 6 — Chọn hành động theo bottleneck

- Scale consumers khi thiếu năng lực worker thực sự và downstream còn headroom.
- Điều chỉnh prefetch/concurrency khi message bị giữ ở unacked quá nhiều.
- Giải quyết DB/API/connection pool saturation trước khi tăng thêm consumers.
- Thêm retry backoff, circuit breaker và dead-letter policy khi lỗi phụ thuộc.
- Throttle producer hoặc áp dụng backpressure nếu ingress vượt capacity bền vững.
- Không purge/delete message để “làm đẹp dashboard” khi chưa có phê duyệt xử lý mất dữ liệu.

### Bước 7 — Xác minh sau thay đổi

Xem queue depth, oldest age, net drain, ACK rate, retry/DLQ, connection utilization và processing p95 **trước/sau**. Tốc độ giảm backlog thực tế phải tương đối phù hợp với estimate; nếu không, mô hình stock-flow hoặc counters có thể chưa phản ánh đúng thực tế.

## 15. Lỗi thường gặp và biện pháp sửa

| Triệu chứng | Sai lầm thường gặp | Cách khắc phục |
| --- | --- | --- |
| Queue total bị nhân theo replicas | Cộng các bản báo global gauge bằng `sum` | Xác định ownership; không cộng trùng |
| Dùng `rate(queue_depth[5m])` | Gauge bị coi là counter | Dùng `deriv`/`delta` và counters thật |
| ETA âm | μ≤λ nhưng vẫn chia B/(μ−λ) | Chỉ tính khi net drain dương |
| ETA quá lạc quan | Dùng B/μ khi producer còn gửi | Dùng B/(μ−λ) nếu model hợp lệ |
| ETA là No data | Rate không match hoặc net drain không dương | Kiểm tra hai vế, ghi rõ không thể dự báo |
| ACK nhiều nhưng backlog không giảm | Retry/requeue hoặc counter có semantics khác | Kiểm tra stock-flow, DLQ/expiry |
| Ready=0 được hiểu là queue đã sạch | Unacked còn lớn | Xem total và in-flight |
| Oldest age lớn vô lý | Timestamp=0, nguồn stale hoặc queue rỗng | Lọc ready>0, xác minh nguồn timestamp |
| Consumer count tăng mà throughput không tăng | Nghẽn DB/API/broker hoặc retry loop | Xem p95 processing, pool/timeout |
| Connection utilization trung bình thấp | Một instance đã đầy nhưng bị che khi aggregate | Xem per-instance topk và pending |
| `count(queue_metric)` bị coi là số queue | Nhiều series cho cùng queue | Đếm distinct keys sau chuẩn hóa |
| Alert queue stalled không firing | Ack counter mất, RHS thiếu sample | Giám sát missing metrics riêng |
| `up=0` không phát hiện job biến mất | Target không còn trong discovery | Thêm `absent(up{job="..."})` |
| Panel trông như backlog=0 | Grafana thay No data bằng zero | Giữ trạng thái thiếu dữ liệu riêng |
| Retry counter được gọi là số message lỗi độc nhất | Một message có thể retry nhiều lần | Dùng business-outcome metric |
| Connection count được gọi là capacity xử lý | Một connection không tương đương một worker slot | Đo concurrency và throughput |
| Cardinality tăng vọt | Label chứa message/user ID hoặc queue động | Chuẩn hóa nhãn và giới hạn nguồn |
| P95 không firing khi exporter mất | Không có series histogram để so sánh | Alert missing/target coverage riêng |
| Thay `sum(rate(counter))` bằng `rate(sum(counter))` | Counter resets bị che khi cộng trước | Dùng `rate` riêng rồi tổng hợp |
| Dùng `predict_linear` như cam kết ETA | Hồi quy trên gauge không biết arrivals/capacity tương lai | Dùng như tín hiệu tham khảo cùng guard |

## 16. Bài tập thực hành có đáp án

### Bài 1 — Stock và flow

Cho ready=8.000, unacked=2.000, published_total=2.000.000, acked_total=1.990.000. Metric nào là gauge, metric nào là counter?

**Đáp án:** ready/unacked là gauges; published/acked totals là counters. Backlog snapshot là 10.000 nếu total=ready+unacked. Không khẳng định backlog luôn bằng hiệu hai counters vì resets, lifecycle, retries, expiry và DLQ.

### Bài 2 — Backlog growth

Ingress=150 msg/s, ACK=120 msg/s, backlog=10.000. Nếu flow model đúng, sau 10 phút backlog thay đổi xấp xỉ bao nhiêu?

**Đáp án:** tăng `(150−120)×600=18.000` message; backlog có thể lên khoảng 28.000 nếu không có thay đổi khác.

### Bài 3 — Drain khi còn producer

Ingress=150 msg/s, ACK=200 msg/s, backlog=10.000. Thời gian thu hồi ước lượng là bao nhiêu?

**Đáp án:** net drain=50 msg/s; ETA≈**200 giây**, không phải 50 giây.

### Bài 4 — Ready=0 nhưng unacked=2.000

Có thể kết luận queue đã xử lý hết công việc chưa?

**Đáp án:** Chưa. Message đã được giao nhưng chưa ack; total còn 2.000 theo định nghĩa ready+unacked. Kiểm tra worker, unacked age và ACK throughput.

### Bài 5 — Kết nối

Pool active=32, limit=40. Tính utilization và headroom.

**Đáp án:** 80% và 8 connections theo quota, nhưng chưa đủ chứng minh worker có năng lực xử lý thêm.

### Bài 6 — Counter nhiều producer

Viết tốc độ publish theo `cluster,queue` nếu counter có thêm nhãn `producer_instance`.

**Đáp án:**

~~~promql
sum by(cluster,queue) (
  rate(work_queue_published_total[5m])
)
~~~

Với giả định mỗi message chỉ được đếm một lần và mọi producer series thuộc đúng queue.

### Bài 7 — Độ dốc gauge

Để ước lượng queue total tăng trung bình bao nhiêu message/giây trong 15 phút, dùng `rate` hay `deriv`?

**Đáp án:** dùng `deriv(work_queue_messages_total[15m])`. `rate` dành cho counter.

### Bài 8 — ETA không có sample

Queue còn 5.000 message nhưng ACK=100/s, publish=120/s. Một query ETA có guard `net_drain>0` trả vector rỗng.

**Đáp án:** net drain=−20/s; không có thời gian hoàn thành hữu hạn theo mô hình. Không coi kết quả rỗng là 0 giây.

### Bài 9 — Consumers và unacked

Số consumers tăng từ 5 lên 20, ACK rate giữ nguyên và unacked tăng. Nêu ba nguyên nhân khả dĩ.

**Đáp án:** worker bị chặn DB/API, prefetch quá cao, broker throttling, lỗi/retry loop hoặc concurrency hiệu dụng không tăng. Cần metrics về processing latency, pool/timeout và retry.

### Bài 10 — No data sau deploy

Grafana hiển thị queue total=0 nhưng `up{job="queue-exporter"}` không còn bất kỳ sample. Có thể kết luận queue rỗng không?

**Đáp án:** Không. Kiểm tra job discovery, relabeling, exporter target, `absent(up{job="queue-exporter"})` và metric thực trước khi tin vào trạng thái 0.

### Bài 11 — Oldest age và SLO

Message chờ ready 12 phút rồi consumer xử lý 2 giây. Nếu timer chỉ đo khi bắt đầu xử lý, nó ghi 2 giây hay 12 phút 2 giây?

**Đáp án:** khoảng **2 giây** processing duration. End-to-end latency gần **12 phút 2 giây** cần timestamp xuyên pipeline.

### Bài 12 — RabbitMQ ready/unacked

Ready=500, unacked=2.000, consumers=10. Bạn nên kiểm tra gì trước?

**Đáp án:** kiểm tra prefetch, processing latency, trạng thái consumer ACK, downstream và retry. Chưa đủ chứng cứ để kết luận 10 consumers đều bị treo.

## 17. Checklist vận hành

- [ ] Biết rõ broker semantics của ready, unacked, total và DLQ.
- [ ] Chọn gauge cho backlog/connections và counter cho arrivals/completions.
- [ ] Dùng `rate` trước `sum` trên counters để xử lý reset từng series.
- [ ] Dùng `deriv` hoặc `delta` để theo dõi xu hướng của gauge.
- [ ] Xác minh metric là per-node, per-partition hay cluster-wide trước khi cộng.
- [ ] Giữ các nhãn `cluster,namespace,queue` ổn định và phù hợp với phạm vi.
- [ ] Tránh message ID, user ID, order ID và các nhãn có cardinality cao.
- [ ] Quan sát cả queue depth và xu hướng, không chỉ ngưỡng hiện tại.
- [ ] Theo dõi publish/ACK rates, retries, dead-letter và outcome thật.
- [ ] Không gọi delivery attempts là công việc đã hoàn thành.
- [ ] Chỉ tính ETA nếu net drain dương và flow model phù hợp.
- [ ] Không dùng ETA để thay thế SLO hoặc bỏ qua oldest age.
- [ ] Đo ready age, unacked age và end-to-end duration tùy SLA.
- [ ] Không đồng nhất consumer count với số connections/concurrency.
- [ ] Giám sát max/active pool, pending/timeouts và busy worker slots.
- [ ] Kiểm tra CPU, DB, network, broker throttling trước khi scale workers.
- [ ] Viết alert theo backlog growth, stalled, oldest age, missing consumers và missing data.
- [ ] Không coi No data hoặc series rỗng là backlog bằng 0.
- [ ] Xác minh recording rules không cộng trùng hoặc che mất labels quan trọng.
- [ ] Đối chiếu scrape health, service discovery và metric exporter khi có bất thường.
- [ ] Kiểm tra hiệu năng query, series cardinality, remote write và TSDB.
- [ ] Có runbook để xử lý retry storm, DLQ và backpressure.
- [ ] Không purge/drop messages khi chưa có chính sách và phê duyệt.
- [ ] Xác nhận backlog, age, rate, p95 và pool health sau khi thay đổi hệ thống.

**Điểm cần nhớ:** Một hàng đợi khỏe không chỉ là hàng đợi có ít message. Cần biết **bao nhiêu việc đang chờ, bao nhiêu đang xử lý, tốc độ đến và hoàn tất, message cũ nhất đã đợi bao lâu, năng lực consumer/connections còn bao nhiêu và có thể xử lý hết tồn đọng theo điều kiện nào**. PromQL giúp liên kết các tín hiệu, nhưng kết luận đáng tin đòi hỏi kiểm chứng schema nhãn, phạm vi metric, nguồn dữ liệu và giả định của mô hình stock-flow.

## Tài liệu tham khảo

- [Prometheus — PromQL functions: rate, increase, deriv, delta, histogram_quantile, absent](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Operators: aggregation, comparisons, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
