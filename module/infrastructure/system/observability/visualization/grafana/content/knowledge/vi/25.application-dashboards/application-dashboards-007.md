# Hiển thị hàng đợi, tuổi công việc và kết quả tác vụ định kỳ

Một dashboard ứng dụng cần cho người vận hành biết công việc bất đồng bộ có được xử lý kịp tốc độ phát sinh hay không. Queue depth tăng liên tục có thể báo hiệu consumer thiếu năng lực; oldest-message age tăng cho thấy công việc đã chờ quá lâu; dead-letter queue (DLQ) tăng có thể phản ánh lỗi xử lý lặp lại. Với tác vụ định kỳ, số lần chạy thành công trong quá khứ chưa đủ: cần biết lần thành công gần nhất, lần tiếp theo dự kiến, thời gian chạy, kết quả gần nhất và lịch có bị trễ hoặc bỏ lỡ hay không.

Grafana có thể kết hợp metrics từ Prometheus-compatible backends, logs từ Loki và traces từ Tempo để trình bày các tín hiệu này trên một dashboard. **Queue depth, throughput, age, in-flight work và scheduled-job outcome là những phép đo khác nhau**; một panel đơn lẻ không thể thay thế tất cả. Dashboard tốt giúp người trực trả lời nhanh: backlog đang tăng hay giảm, công việc cũ nhất đã chờ bao lâu, consumer có tiến triển không, và lịch chạy định kỳ có còn đúng hạn không.

Bài học thuộc chương **Dashboard ứng dụng** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là **hiển thị hàng đợi, tuổi công việc và kết quả tác vụ định kỳ**, từ định nghĩa telemetry đến cách thiết kế panel, threshold và alert.

> **Nguyên tắc:** Queue depth là số lượng công việc đang chờ tại một thời điểm; throughput là tốc độ công việc đi vào/ra; age là thời gian công việc cũ nhất đã chờ; scheduled-job freshness là thời gian từ lần chạy thành công gần nhất. Đừng dùng một chỉ số thay cho chỉ số khác. Một queue có depth thấp nhưng oldest age cao vẫn có thể chứa công việc bị kẹt; một job có nhiều lần chạy thành công trong tháng vẫn có thể đang trễ lịch hôm nay.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **queue depth, backlog, consumer lag, in-flight/unacked, throughput, queue age và processing duration**.
2. Xác định metric contract cần có để dashboard hiển thị queue và scheduled jobs đúng ngữ nghĩa.
3. Dùng PromQL để hiển thị ready messages, in-flight messages, publish/ack rates, oldest-message age và queue wait time.
4. Phân tích xu hướng backlog bằng tốc độ enqueue/dequeue và ước lượng thời gian drain một cách thận trọng.
5. Hiểu khác biệt giữa queue systems như RabbitMQ, Kafka và cloud queues; không đánh đồng mọi loại lag.
6. Hiển thị DLQ, retry, failures và consumer progress.
7. Theo dõi lần chạy gần nhất, lần thành công gần nhất, lần tiếp theo dự kiến, lateness và missed runs của scheduled jobs.
8. Dùng histogram để xem p95 job duration và phân biệt runtime với schedule lateness.
9. Thiết kế Grafana panels, tables, variables và links cho queue workers và scheduler.
10. Đặt alert dựa trên age, backlog growth, consumer progress, DLQ và job freshness.
11. Phân biệt zero, No data, scrape failure và metric stale.
12. Kết hợp Prometheus, Loki và Tempo để đi từ tín hiệu tổng quan tới log/trace của một lần xử lý.

## 2. Mô hình công việc bất đồng bộ

Một queue thường nhận công việc từ producer và giao cho consumer xử lý. Công việc có thể được ack, retry, chuyển sang DLQ hoặc hết hạn.

~~~mermaid
flowchart LR
    P["Producer<br/>enqueue/publish"] --> Q["Queue<br/>ready backlog"]
    Q --> C["Consumer<br/>in-flight"]
    C -->|ack| D["Completed"]
    C -->|retry/nack| Q
    C -->|reject / max retries| DLQ["Dead-letter queue"]
    S["Scheduler"] -->|trigger at due time| J["Scheduled job"]
    J -->|success/failure| R["Run result"]
~~~

### 2.1. Producer, queue và consumer

- **Producer:** tạo hoặc gửi message/job vào queue.
- **Queue:** lưu công việc đang chờ consumer.
- **Consumer/worker:** lấy công việc và xử lý.
- **Ack/complete:** xác nhận công việc hoàn tất theo semantics của broker.
- **Retry:** đưa công việc trở lại hoặc tạo lần thử tiếp theo.
- **DLQ:** nơi chứa công việc không thể xử lý sau chính sách retry/reject.
- **Scheduler:** xác định thời điểm một job cần chạy và phát trigger.

Tùy hệ thống, queue có thể là RabbitMQ, Kafka, cloud queue hoặc một job store nội bộ. Tên metric và semantics khác nhau; các tên trong bài là **metric contract minh họa**, cần ánh xạ sang metric thật của backend.

### 2.2. Vì sao cần nhiều tín hiệu?

Giả sử queue có 10.000 messages ready:

- Nếu consumer xử lý 2.000 messages/s và producer chỉ thêm 500/s, backlog đang giảm.
- Nếu consumer xử lý 100/s trong khi producer thêm 500/s, backlog đang tăng.
- Nếu queue chỉ có 20 messages nhưng oldest age là 45 phút, có thể một công việc bị kẹt hoặc một partition không tiến triển.
- Nếu queue ready bằng 0 nhưng unacked bằng 800, consumer có thể đang giữ nhiều công việc chưa ack.
- Nếu DLQ tăng, công việc đang bị từ chối hoặc retry vượt giới hạn.

Vì vậy, dashboard phải trình bày **số lượng, tốc độ, tuổi và kết quả** cạnh nhau.

## 3. Định nghĩa các phép đo queue

| Tín hiệu | Ý nghĩa | Đơn vị thường dùng |
|---|---|---|
| **Ready depth** | Công việc đang chờ được consumer nhận | messages/jobs |
| **In-flight / unacked** | Công việc đã giao nhưng chưa ack/complete | messages/jobs |
| **Total backlog** | Ready cộng các trạng thái pending khác theo semantics broker | messages/jobs |
| **Consumer lag** | Khoảng cách giữa vị trí producer và consumer đã xử lý | offsets/records hoặc broker-specific |
| **Enqueue/publish rate** | Tốc độ công việc đi vào queue | messages/s |
| **Ack/complete rate** | Tốc độ công việc hoàn tất | messages/s |
| **Oldest-message age** | Thời gian công việc cũ nhất trong queue đã chờ | seconds |
| **Queue wait time** | Thời gian từ enqueue đến lúc bắt đầu xử lý | seconds |
| **Processing duration** | Thời gian worker thực hiện công việc | seconds |
| **Retry rate** | Tốc độ công việc được retry | retries/s |
| **DLQ depth** | Số công việc nằm trong dead-letter queue | messages/jobs |
| **Failure rate** | Tốc độ hoặc tỷ lệ xử lý thất bại | failures/s hoặc % |

### 3.1. Ready depth không phải total backlog

Một broker có thể tách message thành ready, unacked, delayed, scheduled hoặc in-flight. Hãy xác định trạng thái nào được tính vào backlog theo mục đích vận hành.

Ví dụ với queue có hai trạng thái:

\[
\text{Outstanding} = \text{Ready} + \text{Unacked}
\]

Công thức chỉ phù hợp nếu broker không có thêm trạng thái pending khác hoặc các trạng thái không bị đếm trùng. Không cộng consumer lag với ready depth nếu hai chỉ số biểu diễn cùng một backlog theo hai cách khác nhau.

### 3.2. Consumer lag không phải lúc nào cũng là số messages

Kafka consumer lag thường được biểu diễn bằng chênh lệch offset giữa log end và committed/current consumer offset. Nó không nhất thiết bằng chính xác số record còn lại nếu offset có gaps, compaction hoặc semantics đặc thù. Dashboard cần ghi rõ đơn vị và nguồn metric.

### 3.3. Age khác processing duration

- **Oldest-message age:** một công việc đang chờ bao lâu.
- **Queue wait time:** thời gian một công việc đã chờ trước khi worker bắt đầu.
- **Processing duration:** worker mất bao lâu để xử lý sau khi nhận.
- **End-to-end duration:** từ lúc tạo đến lúc hoàn tất, có thể gồm queue wait, processing và downstream waits.

Một worker có processing duration thấp nhưng queue wait cao vẫn khiến người dùng chờ lâu.

## 4. Metric contract trước khi xây dashboard

Trước khi viết query, xác định metric nào được xuất, labels nào ổn định và timestamp mang ý nghĩa gì.

### 4.1. Bộ metric queue tham khảo

Tên sau là ví dụ chuẩn hóa cho ứng dụng; broker exporter thực tế có thể dùng tên khác.

| Metric minh họa | Kiểu | Ý nghĩa |
|---|---|---|
| **app_queue_messages_ready** | Gauge | Ready messages hiện tại |
| **app_queue_messages_inflight** | Gauge | Messages đã giao nhưng chưa hoàn tất |
| **app_queue_messages_published_total** | Counter | Tổng messages được publish |
| **app_queue_messages_acked_total** | Counter | Tổng messages được ack |
| **app_queue_messages_retried_total** | Counter | Tổng số lần retry |
| **app_queue_messages_failed_total** | Counter | Tổng failures |
| **app_queue_oldest_message_timestamp_seconds** | Gauge | Unix timestamp của message cũ nhất |
| **app_queue_oldest_message_age_seconds** | Gauge | Age đã được exporter tính sẵn |
| **app_queue_wait_duration_seconds_bucket** | Histogram | Phân bố thời gian chờ |
| **app_queue_processing_duration_seconds_bucket** | Histogram | Phân bố thời gian xử lý |
| **app_queue_dead_letter_messages** | Gauge | Số messages trong DLQ |
| **app_queue_consumers_active** | Gauge | Số consumers/worker đang hoạt động |

### 4.2. Bộ metric scheduled job tham khảo

| Metric minh họa | Kiểu | Ý nghĩa |
|---|---|---|
| **app_scheduled_job_runs_total** | Counter | Tổng số lần chạy theo outcome |
| **app_scheduled_job_last_run_timestamp_seconds** | Gauge | Thời điểm lần chạy gần nhất |
| **app_scheduled_job_last_success_timestamp_seconds** | Gauge | Thời điểm lần thành công gần nhất |
| **app_scheduled_job_next_run_timestamp_seconds** | Gauge | Thời điểm chạy tiếp theo dự kiến |
| **app_scheduled_job_run_duration_seconds_bucket** | Histogram | Phân bố runtime |
| **app_scheduled_job_missed_total** | Counter | Số lần lịch bị bỏ lỡ nếu scheduler phát hiện |
| **app_scheduler_heartbeat_timestamp_seconds** | Gauge | Thời điểm scheduler heartbeat gần nhất |

Metric contract cần ghi rõ:
- Counter có tăng đơn điệu và reset theo process không?
- Gauge timestamp là Unix seconds hay milliseconds?
- Last-success có tồn tại ngay từ lần khởi tạo đầu tiên không?
- Next-run được cập nhật trước hay sau khi trigger?
- Outcome labels là success, failure, timeout hay tên khác?
- Job schedule timezone và grace period được xác định ở đâu?

### 4.3. Labels nên dùng

Labels hữu ích thường có cardinality hữu hạn:
- env
- cluster
- namespace
- queue
- consumer_group
- job
- schedule
- region
- result

Không gắn message_id, execution_id, request_id, trace_id, raw payload hoặc user ID thành Prometheus labels. Những giá trị gần như duy nhất tạo cardinality rất cao và làm tăng chi phí TSDB.

## 5. Hiển thị queue depth và in-flight work

### 5.1. Ready messages theo queue

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="$env"}
)
~~~

Panel này cho thấy số messages đang chờ consumer nhận. Dùng Time series để xem backlog biến động; dùng Stat để hiển thị giá trị hiện tại; dùng Table để so sánh nhiều queues.

### 5.2. In-flight/unacked messages

~~~promql
sum by (queue) (
  app_queue_messages_inflight{env="$env"}
)
~~~

Nếu in-flight tăng liên tục nhưng ack rate thấp, worker có thể bị treo, xử lý chậm hoặc không ack đúng cách.

### 5.3. Outstanding work

Nếu metric contract xác nhận hai gauge không trùng lặp:

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="$env"}
)
+
sum by (queue) (
  app_queue_messages_inflight{env="$env"}
)
~~~

Đặt tên panel **Ready + in-flight** hoặc **Outstanding work** và ghi rõ trạng thái được cộng. Không gọi nó là total backlog nếu broker còn delayed/scheduled states chưa tính.

### 5.4. Consumer lag

Với Kafka exporter, metric có thể đại diện lag theo consumer group và partition. Ví dụ tên minh họa:

~~~promql
sum by (topic, consumer_group) (
  app_kafka_consumer_lag_records{env="$env"}
)
~~~

Đơn vị là records/offset lag theo semantics exporter. Nếu cần nhìn partition bị kẹt, giữ thêm label partition trong Table/Drilldown; dashboard tổng quan có thể aggregate theo topic và consumer group.

### 5.5. Không cộng mọi queues vào một con số nếu ý nghĩa khác nhau

Queue email, payment và analytics có SLA khác nhau. Một tổng backlog toàn hệ thống có thể che khuất một queue quan trọng đang trễ. Dùng dashboard tổng quan để xếp hạng theo age hoặc SLA; cho phép drilldown theo queue.

## 6. Throughput: enqueue, dequeue và ack rate

### 6.1. Publish rate

~~~promql
sum by (queue) (
  rate(app_queue_messages_published_total{env="$env"}[5m])
)
~~~

Đơn vị: messages/s. Counter rate giúp theo dõi tốc độ message mới đi vào queue.

### 6.2. Ack/complete rate

~~~promql
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

Đơn vị: messages/s. Đây là tốc độ message được xác nhận hoàn tất theo semantics của instrumentation.

### 6.3. Retry và failure rate

~~~promql
sum by (queue) (
  rate(app_queue_messages_retried_total{env="$env"}[5m])
)
~~~

~~~promql
sum by (queue) (
  rate(app_queue_messages_failed_total{env="$env"}[5m])
)
~~~

Retry không nhất thiết là failure cuối cùng. Một message retry ba lần rồi thành công vẫn tạo ba retry events nhưng chỉ một completion thành công. Đặt tên và mô tả panel chính xác.

### 6.4. Backlog growth rate

Nếu publish và ack cùng đếm một loại message và cùng scope:

~~~promql
sum by (queue) (
  rate(app_queue_messages_published_total{env="$env"}[5m])
)
-
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

- Kết quả dương: tốc độ đi vào lớn hơn tốc độ hoàn tất, backlog có xu hướng tăng.
- Kết quả âm: tốc độ hoàn tất lớn hơn tốc độ đi vào, backlog có xu hướng giảm.
- Gần 0: throughput cân bằng trong cửa sổ.

Đây là **ước lượng xu hướng**. Nó có thể không khớp đạo hàm của ready depth vì in-flight, retry, expiration, DLQ, batch ack và các loại message khác nhau. Hãy đối chiếu với gauge depth thực tế.

### 6.5. Counter reset và cửa sổ rate

Dùng rate trên counter trước khi aggregate để Prometheus xử lý reset theo từng series:

~~~promql
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

Không lấy rate trên gauge depth. Gauge có thể tăng hoặc giảm; dùng trực tiếp giá trị gauge hoặc delta/deriv khi có mục tiêu và semantics phù hợp.

## 7. Oldest-message age và queue wait time

Đây là hai tín hiệu rất quan trọng cho freshness của công việc.

### 7.1. Age gauge đã được tính sẵn

Nếu exporter cung cấp số giây message cũ nhất đã chờ:

~~~promql
max by (queue) (
  app_queue_oldest_message_age_seconds{env="$env"}
)
~~~

Dùng max by(queue) nếu có nhiều series cho partitions/shards và cần tuổi lớn nhất. Kiểm tra exporter có xuất zero khi queue rỗng hay bỏ series; cách xử lý No data phụ thuộc contract.

### 7.2. Tính age từ timestamp của message cũ nhất

Nếu metric là Unix timestamp của message cũ nhất, không phải age:

~~~promql
time()
-
min by (queue) (
  app_queue_oldest_message_timestamp_seconds{env="$env"}
)
~~~

Lấy min timestamp để tìm thời điểm cũ nhất khi mỗi partition/shard xuất một timestamp. time() là thời điểm evaluation của Prometheus. Nếu mỗi queue chỉ có một series, không cần aggregate phức tạp.

**Không dùng công thức này nếu metric đã là age seconds.** Khi đó phép trừ time() sẽ sai đơn vị và tạo giá trị vô nghĩa.

### 7.3. Queue wait time từ histogram

Nếu worker ghi nhận thời gian từ lúc enqueue đến lúc bắt đầu xử lý:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_queue_wait_duration_seconds_bucket{env="$env"}[5m])
  )
)
~~~

Kết quả là p95 queue wait time theo giây, trong cửa sổ 5 phút. Đây là phân bố của những công việc đã bắt đầu xử lý và được instrument; nó có thể không phản ánh công việc vẫn đang chờ chưa được dequeue. Kết hợp với oldest-message age để nhìn cả backlog hiện tại.

### 7.4. Processing duration

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_queue_processing_duration_seconds_bucket{env="$env"}[5m])
  )
)
~~~

Panel này đo p95 thời gian worker thực hiện công việc sau khi nhận. Nếu processing duration tăng, nguyên nhân có thể nằm trong code, database hoặc downstream service. Nếu wait time tăng nhưng processing duration ổn định, vấn đề có thể là thiếu consumer hoặc backlog.

### 7.5. Age không bằng end-to-end latency

Age của oldest message chỉ mô tả một công việc cũ nhất còn tồn tại. Nó không phải percentile của tất cả công việc đã hoàn thành. Muốn đo p95 end-to-end, instrument timestamp enqueue và completion theo từng job hoặc histogram phù hợp.

## 8. Ước lượng thời gian drain backlog

Một câu hỏi vận hành thường gặp: nếu không có message mới, queue hiện tại mất bao lâu để xử lý hết?

### 8.1. Công thức khái niệm

\[
\text{Drain time} \approx \frac{\text{Ready backlog}}{\text{Effective completion rate}}
\]

Nếu ready backlog là 12.000 messages và completion rate là 600 messages/s, ước lượng đơn giản là 20 giây.

### 8.2. PromQL minh họa

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="$env"}
)
/
clamp_min(
  sum by (queue) (
    rate(app_queue_messages_acked_total{env="$env"}[5m])
  ),
  0.001
)
~~~

Kết quả có đơn vị seconds nếu tử số là messages và mẫu số là messages/s.

### 8.3. Giới hạn của ước lượng

- Ack rate hiện tại có thể thay đổi.
- Consumer capacity có thể scale up/down.
- Producer vẫn tiếp tục enqueue.
- Retry và poison messages có thể kéo dài.
- Batch processing làm throughput dao động.
- clamp_min tránh chia cho 0 nhưng có thể tạo con số rất lớn giả tạo khi không có progress.

Hãy chỉ hiển thị drain estimate khi ack rate dương và đủ ổn định; đồng thời hiển thị trạng thái **No progress** khi backlog dương nhưng ack rate bằng 0. Đây là ước lượng phục vụ vận hành, không phải cam kết thời gian hoàn tất.

## 9. Consumer health và khả năng xử lý

### 9.1. Số consumer hoạt động

~~~promql
sum by (queue) (
  app_queue_consumers_active{env="$env"}
)
~~~

Nếu số consumer bằng 0 trong khi backlog dương, queue có nguy cơ không được xử lý. Một metric consumer count dương cũng chưa chứng minh worker đang tiến triển.

### 9.2. In-flight và ack rate

Đặt hai panel cạnh nhau:
- In-flight/unacked.
- Ack/complete rate.

Nếu in-flight cao và không giảm, kiểm tra worker concurrency, timeout, stuck handlers và broker ack timeout.

### 9.3. Worker utilization

Nếu ứng dụng instrument worker slots:

~~~promql
sum by (queue) (
  app_worker_slots_busy{env="$env"}
)
/
clamp_min(
  sum by (queue) (
    app_worker_slots_total{env="$env"}
  ),
  1
)
~~~

Kết quả là tỷ lệ worker slots đang bận, 0–1. Đặt Grafana Unit Percent (0.0–1.0). Tên metric chỉ là contract minh họa; đảm bảo busy và total có cùng scope.

### 9.4. Không nhầm consumer count với consumer health

Consumer có thể kết nối broker nhưng bị deadlock, chờ dependency hoặc không ack. Kết hợp heartbeat, last-message-processed timestamp, ack rate và error rate để xác định progress.

## 10. Retry, failures và dead-letter queue

### 10.1. DLQ depth

~~~promql
sum by (queue) (
  app_queue_dead_letter_messages{env="$env"}
)
~~~

DLQ khác queue chính. Một DLQ nhỏ nhưng liên tục tăng có thể báo hiệu một lỗi mới đang đẩy công việc sang dead-letter.

### 10.2. Tỷ lệ retry trên số lần publish

~~~promql
sum by (queue) (
  rate(app_queue_messages_retried_total{env="$env"}[15m])
)
/
clamp_min(
  sum by (queue) (
    rate(app_queue_messages_published_total{env="$env"}[15m])
  ),
  0.001
)
~~~

Đây là **retry events per publish rate ratio** theo cửa sổ, không nhất thiết là tỷ lệ message duy nhất từng retry. Một message có thể retry nhiều lần. Chỉ hiển thị phần trăm nếu hai counter và cohort có semantics tương thích; khi publish rate bằng 0, cần hiển thị No traffic/undefined thay vì ép thành 0%.

### 10.3. Failure ratio theo outcome

Nếu metric runs/messages có label result:

~~~promql
sum by (queue) (
  rate(app_queue_processing_total{result="failure", env="$env"}[15m])
)
/
sum by (queue) (
  rate(app_queue_processing_total{env="$env"}[15m])
)
~~~

Tử số và mẫu số cùng counter, cùng environment, cùng queue scope; tử số lọc outcome failure. Nếu metric tên hoặc outcome label khác, thay bằng contract thật. Không chia failure logs cho tổng messages nếu một message sinh nhiều logs.

### 10.4. Kiểm tra poison message

DLQ tăng hoặc retry lặp có thể do:
- Payload không hợp lệ.
- Schema version không tương thích.
- Dependency liên tục timeout.
- Permission/credential hết hạn.
- Worker code regression.
- Retry policy quá ngắn hoặc không có backoff.

Dashboard nên cung cấp link sang Loki Explore để xem error reason và Tempo để xem trace của một lần xử lý, nếu correlation ID có trong telemetry.

## 11. Dashboard cho scheduled jobs

Scheduled job chạy theo lịch như mỗi phút, mỗi giờ, mỗi ngày hoặc theo cron. Đối với job định kỳ, câu hỏi quan trọng là **lịch có được thực thi đúng hạn không**, chứ không chỉ có bao nhiêu lần chạy trong quá khứ.

### 11.1. Các mốc thời gian cần phân biệt

- **Scheduled/due time:** thời điểm job đáng lẽ được kích hoạt.
- **Actual start time:** thời điểm worker bắt đầu.
- **Finish time:** thời điểm job kết thúc.
- **Last run:** lần thực thi gần nhất, bất kể outcome.
- **Last success:** lần chạy thành công gần nhất.
- **Next run:** thời điểm chạy tiếp theo dự kiến.
- **Lateness:** actual start trễ so với due time.
- **Runtime:** thời gian từ start đến finish.

Một job có thể chạy đúng lịch nhưng thất bại; cũng có thể chạy thành công nhưng bắt đầu trễ. Dashboard cần thể hiện hai khía cạnh này riêng.

### 11.2. Thời gian từ lần thành công gần nhất

~~~promql
time()
-
max by (job) (
  app_scheduled_job_last_success_timestamp_seconds{env="$env"}
)
~~~

Kết quả là số giây kể từ lần thành công gần nhất. Nếu job chạy mỗi 5 phút, giá trị này vượt 5 phút cộng grace period có thể cho thấy job đang stale.

### 11.3. Thời gian từ lần chạy gần nhất

~~~promql
time()
-
max by (job) (
  app_scheduled_job_last_run_timestamp_seconds{env="$env"}
)
~~~

Last run age khác last success age. Một job vừa chạy thất bại có last-run age nhỏ nhưng last-success age có thể rất lớn.

### 11.4. Lần chạy tiếp theo và overdue time

Nếu scheduler xuất Unix timestamp của next run:

~~~promql
clamp_min(
  time()
  -
  max by (job) (
    app_scheduled_job_next_run_timestamp_seconds{env="$env"}
  ),
  0
)
~~~

- Giá trị 0: next run chưa quá hạn.
- Giá trị dương: next run timestamp đã ở quá khứ; số đo là thời gian quá hạn.

Công thức chỉ đúng nếu scheduler cập nhật next-run timestamp theo contract đã thống nhất. Một số scheduler xóa hoặc thay next_run ngay khi trigger; khi đó cần metric riêng ghi due time hoặc last scheduled execution.

### 11.5. Lateness của từng lần chạy

Tốt nhất instrumentation ghi histogram:

~~~text
app_scheduled_job_start_lateness_seconds
~~~

Giá trị là actual_start_time trừ scheduled_due_time. Lateness dương nghĩa bắt đầu trễ; âm có thể nghĩa bắt đầu sớm nếu scheduler cho phép. Không thể tính chính xác lateness chỉ từ last-run timestamp nếu không biết due time tương ứng.

## 12. Kết quả scheduled job: success, failure và timeout

### 12.1. Số lần chạy theo outcome

~~~promql
sum by (job, result) (
  increase(app_scheduled_job_runs_total{env="$env"}[24h])
)
~~~

Dùng Stat/Table hoặc Bar chart để so sánh số lần chạy success/failure/timeout trong 24 giờ. increase trên counter cho tổng tăng trong cửa sổ, có thể là số thập phân do nội suy.

### 12.2. Job failure ratio

~~~promql
sum by (job) (
  rate(app_scheduled_job_runs_total{result="failure", env="$env"}[1h])
)
/
sum by (job) (
  rate(app_scheduled_job_runs_total{env="$env"}[1h])
)
~~~

Đây là tỷ lệ run events thất bại trên tổng run events trong một giờ. Tử số và mẫu số phải cùng job, env và cùng counter; chỉ khác điều kiện result.

Nếu job rất ít chạy, rate trong cửa sổ ngắn có thể No data hoặc dao động mạnh. Với job hourly/daily, cân nhắc increase trên cửa sổ phù hợp và hiển thị số lần chạy cùng failure ratio để tránh hiểu sai mẫu nhỏ.

### 12.3. Phân biệt failure và missed run

- **Failure:** scheduler đã kích hoạt job, job có run record nhưng kết quả lỗi.
- **Missed run:** lịch đến hạn nhưng không có lần thực thi tương ứng.
- **Late run:** job có chạy nhưng bắt đầu sau due time.
- **Skipped by policy:** scheduler chủ động bỏ qua theo concurrency/misfire policy.
- **Disabled:** job bị vô hiệu hóa có chủ đích.

Không gộp mọi trạng thái thành failed. Dashboard cần có outcome label hoặc metric riêng cho missed/skipped.

### 12.4. Job duration p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(app_scheduled_job_run_duration_seconds_bucket{env="$env"}[24h])
  )
)
~~~

Kết quả là p95 runtime theo giây trong 24 giờ. Chọn cửa sổ đủ chứa số lần chạy có ý nghĩa. Với job chạy mỗi ngày, 24 giờ chỉ có một observation; percentile sẽ không đáng tin. Dùng khoảng dài hơn hoặc hiển thị duration từng lần chạy trong log/run history.

## 13. Phát hiện scheduler không hoạt động hoặc lịch bị bỏ lỡ

### 13.1. Scheduler heartbeat

Nếu scheduler cập nhật heartbeat timestamp:

~~~promql
time() - app_scheduler_heartbeat_timestamp_seconds{env="$env"}
~~~

Giá trị tăng vượt heartbeat interval và grace period có thể cho thấy scheduler không cập nhật. Nếu heartbeat metric biến mất hoàn toàn, đây là No data/absent series và cần alert riêng.

### 13.2. Job không có success mới

~~~promql
time()
-
app_scheduled_job_last_success_timestamp_seconds{job="daily-reconciliation", env="$env"}
~~~

So sánh với expected cadence cộng grace period. Ví dụ job chạy mỗi ngày có thể cho phép trễ 30 phút hoặc theo business calendar.

### 13.3. Phát hiện next run quá hạn

~~~promql
time()
-
app_scheduled_job_next_run_timestamp_seconds{env="$env"}
~~~

Nếu giá trị dương lâu hơn grace period, job có thể đã quá hạn. Có thể dùng clamp_min trong panel để không hiển thị số âm khi chưa tới lịch.

### 13.4. Missed-run counter

Nếu scheduler phát metric:

~~~promql
increase(app_scheduled_job_missed_total{env="$env"}[24h])
~~~

Panel này đếm số missed runs trong 24 giờ. Counter này chỉ đáng tin khi scheduler có logic phát hiện missed run và cập nhật metric cho đúng job/schedule.

### 13.5. Không dùng absent_over_time một mình cho mọi job

Một job daily có thể không phát metric run trong một giờ là hoàn toàn bình thường. Dùng absent_over_time với metric event chỉ phù hợp khi biết chu kỳ phát dữ liệu và kỳ vọng hiện diện. Với scheduled jobs, last-success timestamp và next-run timestamp thường biểu đạt freshness rõ hơn.

## 14. Thiết kế bố cục dashboard

Một dashboard ứng dụng có thể chia thành các hàng theo câu hỏi vận hành.

### 14.1. Hàng tổng quan queue

Các Stat panels:
- Ready depth tổng.
- Oldest-message age lớn nhất.
- Publish rate.
- Ack rate.
- Active consumers.
- DLQ depth.

Không gộp các queue có SLA khác nhau thành một Stat duy nhất nếu điều đó che khuất queue quan trọng.

### 14.2. Hàng xu hướng queue

Time series:
- Ready depth theo queue.
- Publish và ack rates trên cùng trục đơn vị.
- Oldest age theo queue.
- In-flight/unacked.
- Retry rate và DLQ growth.

### 14.3. Hàng chi tiết queue

Table:
- Queue.
- Ready.
- In-flight.
- Oldest age.
- Publish/s.
- Ack/s.
- Active consumers.
- DLQ depth.
- Status/threshold.

Dùng transformations để join các query theo label queue nếu các datasource trả về các frames phù hợp. Kiểm tra join key và null values; không giả định mọi queue có đủ mọi metric.

### 14.4. Hàng scheduled jobs

Table hoặc State timeline:
- Job name.
- Schedule/cadence.
- Last run.
- Last success.
- Next run.
- Last outcome.
- Last success age.
- Next-run lateness.
- p95/runtime.
- Missed runs.

Stat panels bổ sung số jobs overdue, jobs stale và failures trong 24 giờ.

### 14.5. Hàng điều tra

Links tới:
- Loki Explore cho queue/job errors.
- Tempo trace cho lần xử lý cụ thể.
- Runbook retry/DLQ/replay.
- Scheduler history hoặc job execution detail.
- Deployment annotations.

Không để panel chứa raw payload hoặc PII. Dùng identifiers đã được phê duyệt và kiểm soát quyền ở backend.

## 15. Variables và lọc dữ liệu

Variables giúp người trực đổi phạm vi dashboard mà không phải sửa từng query.

### 15.1. Variables gợi ý

- env
- cluster
- namespace
- queue
- consumer_group
- job
- region

Dùng query variables từ labels ổn định và có giới hạn. Multi-value/All cần được kiểm tra kỹ khi dùng regex matcher.

### 15.2. Ví dụ query với variable

~~~promql
sum by (queue) (
  app_queue_messages_ready{
    env="$env",
    queue=~"$queue"
  }
)
~~~

Cách interpolation chính xác phụ thuộc variable format và multi-value setting. Với multi-value regex, dùng format tương thích Grafana và xem query được render trong Query inspector.

### 15.3. Job và queue có ngữ nghĩa khác nhau

Không dùng một variable service cho queue name và job name nếu chúng không cùng miền giá trị. Giữ tên rõ để người vận hành biết mình đang lọc queue hay scheduler.

### 15.4. Variables không thay thế quyền truy cập

Ẩn queue nhạy cảm khỏi dropdown không ngăn người dùng tự sửa URL/query. Authorization phải nằm ở Grafana RBAC, datasource/backend tenant và chính sách dữ liệu.

## 16. Thresholds và trạng thái vận hành

Threshold nên xuất phát từ **SLO/freshness requirement, capacity và expected schedule**, không lấy một con số chung cho mọi hệ thống.

### 16.1. Queue depth

Depth lớn chưa chắc nguy hiểm nếu throughput cao và age thấp. Ngược lại depth nhỏ nhưng age rất cao có thể là poison message hoặc partition bị kẹt.

Đánh giá depth cùng:
- Oldest age.
- Backlog growth rate.
- Ack rate.
- Consumer count.
- DLQ depth.

### 16.2. Oldest age

Oldest age thường gắn trực tiếp với freshness objective. Nếu công việc cần được xử lý trong 2 phút, age vượt ngưỡng đó có ý nghĩa rõ hơn một queue depth tùy ý.

### 16.3. Scheduled job freshness

Với job có cadence mỗi 15 phút:
- Expected interval: 15 phút.
- Grace period: ví dụ 5 phút, theo business requirement.
- Stale condition: last success age vượt 20 phút, nếu success phải xảy ra mỗi chu kỳ.

Job daily, monthly hoặc theo business calendar cần threshold riêng. Không dùng cron string đơn giản để suy ra mọi ngày đều có cùng số lần chạy, đặc biệt với timezone và daylight saving.

### 16.4. Trạng thái cần thể hiện

| Trạng thái | Ý nghĩa |
|---|---|
| **Healthy** | Age/freshness, progress và outcomes trong ngưỡng |
| **Backlog growing** | Enqueue rate vượt completion rate kéo dài |
| **Delayed** | Oldest age hoặc lateness vượt mục tiêu |
| **No progress** | Backlog dương nhưng ack/complete rate bằng 0 |
| **Failing** | Failure/retry/DLQ vượt ngưỡng |
| **Stale job** | Last success quá cũ so với cadence |
| **Missed schedule** | Next run quá hạn hoặc scheduler ghi nhận missed |
| **No data** | Metric/query không có dữ liệu; cần kiểm tra telemetry |

## 17. Alert rules cho queue

### 17.1. Oldest-message age vượt SLA

~~~promql
max by (queue) (
  app_queue_oldest_message_age_seconds{env="prod"}
) > 120
~~~

Ví dụ 120 giây chỉ minh họa. Alert cần for period phù hợp để tránh báo động do spike ngắn hoặc scrape delay.

### 17.2. Backlog tăng kéo dài

~~~promql
(
  sum by (queue) (
    rate(app_queue_messages_published_total{env="prod"}[10m])
  )
  -
  sum by (queue) (
    rate(app_queue_messages_acked_total{env="prod"}[10m])
  )
) > 0
~~~

Điều kiện dương trong một thời gian chưa chắc đã gây sự cố nếu backlog nhỏ và age thấp. Kết hợp với depth/age hoặc yêu cầu điều kiện kéo dài.

### 17.3. Không có progress khi queue còn backlog

~~~promql
(
  sum by (queue) (
    app_queue_messages_ready{env="prod"}
  ) > 0
)
and on (queue)
(
  sum by (queue) (
    rate(app_queue_messages_acked_total{env="prod"}[5m])
  ) == 0
)
~~~

Cảnh báo khi ready backlog còn nhưng không có ack progress trong cửa sổ. Nếu queue có traffic thấp, điều kiện này vẫn cần grace period và kiểm tra consumer heartbeat.

### 17.4. DLQ tăng

~~~promql
sum by (queue) (
  app_queue_dead_letter_messages{env="prod"}
) > 0
~~~

Có thể cảnh báo ngay khi DLQ không rỗng nếu DLQ chỉ chứa messages cần can thiệp. Nếu hệ thống chủ động dead-letter một số message hợp lệ, đặt threshold theo policy.

## 18. Alert rules cho scheduled jobs

### 18.1. Last success quá cũ

~~~promql
(
  time()
  -
  app_scheduled_job_last_success_timestamp_seconds{env="prod"}
) > 900
~~~

900 giây chỉ là ví dụ cho cadence/grace tương ứng. Mỗi job cần threshold riêng. Có thể dùng labels hoặc per-job rule configuration để không áp dụng một ngưỡng cho mọi lịch.

### 18.2. Next run quá hạn

~~~promql
(
  time()
  -
  app_scheduled_job_next_run_timestamp_seconds{env="prod"}
) > 300
~~~

Ví dụ báo khi lịch kế tiếp đã quá hạn hơn 5 phút. Chỉ dùng nếu scheduler giữ next-run timestamp sau due time cho đến khi run được ghi nhận.

### 18.3. Failure ratio

~~~promql
(
  sum by (job) (
    increase(app_scheduled_job_runs_total{result="failure", env="prod"}[1h])
  )
)
/
(
  sum by (job) (
    increase(app_scheduled_job_runs_total{env="prod"}[1h])
  )
) > 0.1
~~~

Tỷ lệ trên 10% là ví dụ, không phải ngưỡng chung. Cần thêm điều kiện số lần chạy tối thiểu để tránh một lần failure trong một job hiếm chạy tạo tỷ lệ 100% trên mẫu rất nhỏ.

### 18.4. Scheduler heartbeat stale

~~~promql
time() - app_scheduler_heartbeat_timestamp_seconds{env="prod"} > 120
~~~

Đặt ngưỡng dựa trên heartbeat interval và grace period. Ngoài alert cho giá trị stale, cần xử lý trường hợp metric biến mất hoàn toàn.

## 19. No data, zero và metric stale

Đây là phần dễ làm dashboard queue/job đưa ra kết luận sai.

| Trạng thái | Ví dụ | Cách hiểu |
|---|---|---|
| **Zero** | Queue ready depth = 0 | Có dữ liệu cho thấy không có ready messages |
| **No data** | Metric series không tồn tại | Có thể queue không được scrape, chưa tạo series hoặc exporter lỗi |
| **Stale** | Giá trị cuối không còn được cập nhật | Telemetry có thể đã ngừng nhưng UI còn hiển thị dữ liệu cũ tùy query |
| **Query error** | PromQL timeout/permission denied | Không có kết quả hợp lệ |
| **Not scheduled** | Job bị disable theo policy | Không nên đánh dấu missed nếu trạng thái disable được xác nhận |

### 19.1. Queue rỗng và exporter mất dữ liệu

Một queue rỗng nên xuất gauge 0 nếu metric contract bảo đảm. Nếu exporter bỏ series khi queue không tồn tại hoặc bị xóa, No data không đồng nghĩa zero. Theo dõi exporter/target health riêng.

### 19.2. Job chưa từng chạy thành công

Last-success timestamp có thể chưa được khởi tạo. No data hoặc giá trị 0 không giống một lần success gần đây. Dashboard cần phân biệt **never succeeded**, **stale success** và **telemetry missing**.

### 19.3. Không ép No data thành zero cho mọi panel

Grafana có thể dùng value mappings hoặc transformations để hiển thị null như 0. Chỉ làm vậy khi metric semantics chứng minh rằng series vắng có nghĩa zero. Nếu exporter chết, ép null thành 0 sẽ che lỗi telemetry.

### 19.4. No data policy của alert

Cấu hình alert rule riêng cho:
- No data.
- Error/timeout.
- Metric value vượt threshold.
- Target/exporter down.

Một queue depth bằng 0 có thể Healthy; một query không trả kết quả có thể là telemetry failure. Không gộp hai trạng thái.

## 20. Liên kết queue/job metrics với Loki và Tempo

Metrics cho biết backlog, age và outcome đang thay đổi. Logs và traces giúp giải thích một message/job cụ thể.

### 20.1. Từ queue panel sang Loki

Log có thể chứa event:
- message_received
- processing_started
- processing_completed
- retry_scheduled
- dead_lettered
- scheduled_job_started
- scheduled_job_failed

Ví dụ LogQL:

~~~logql
{env="prod", service="worker"} |= "dead_lettered"
~~~

Nếu log JSON có field queue hoặc job, dùng parser để lọc field sau khi xác minh schema. Dùng dashboard data links để giữ time range, queue/job và environment.

### 20.2. Từ logs sang Tempo

Nếu worker log trace ID, dùng Loki derived field link để mở trace trong Tempo. Trace có thể cho thấy database call hoặc downstream API làm một lần xử lý kéo dài.

### 20.3. Trace-to-logs

Từ span worker trong Tempo, mở logs liên quan dựa trên trace ID, service và time range. Cần cấu hình đúng Loki datasource UID và attribute-to-label mapping.

### 20.4. Không dùng message ID làm metric label

Message ID hoặc execution ID có thể được dùng trong log/traces hoặc truy vấn chi tiết khi có quyền. Không đưa chúng thành Prometheus labels vì cardinality cao. Dashboard tổng quan nên group theo queue, job, consumer group, service và outcome.

## 21. Ví dụ bố cục dashboard hoàn chỉnh

Một dashboard ứng dụng có thể có các hàng:

| Hàng | Panels | Câu hỏi vận hành |
|---|---|---|
| **Queue overview** | Ready depth, oldest age, publish/s, ack/s, active consumers, DLQ | Queue nào đang có rủi ro? |
| **Queue trends** | Depth time series, enqueue vs ack, age, in-flight | Backlog đang tăng hay giảm? |
| **Queue detail** | Table theo queue/consumer group/partition | Queue hoặc partition nào bị kẹt? |
| **Worker health** | Active workers, busy slots, processing p95, failures, retries | Consumer có đủ năng lực và tiến triển? |
| **Scheduled jobs** | Last success age, next run, lateness, last outcome, missed count | Job có chạy đúng lịch không? |
| **Job performance** | Runtime p50/p95, failure ratio, runs by outcome | Job chậm hay thất bại? |
| **Investigation** | Logs, trace links, runbook, deployment annotations | Nguyên nhân nằm ở đâu? |

### 21.1. Sắp xếp theo thứ tự ra quyết định

Đưa các tín hiệu quan trọng nhất lên đầu:
1. Oldest age và scheduled-job freshness.
2. Queue depth cùng backlog trend.
3. Consumer progress và DLQ.
4. Job outcome và runtime.
5. Logs/traces để điều tra.

Không xếp panel chỉ theo loại metric; xếp theo câu hỏi người trực cần trả lời.

### 21.2. Tên panel và đơn vị

Tên nên thể hiện queue/job và ý nghĩa:
- Ready messages by queue
- Oldest ready message age
- Publish vs ack rate
- Unacked messages
- Queue wait p95
- DLQ messages
- Last successful run age
- Next scheduled run
- Run lateness
- Job runtime p95
- Missed runs / 24h

Units:
- Depth: messages/jobs.
- Rates: messages/s hoặc jobs/s.
- Age/wait/runtime: seconds hoặc duration unit.
- Ratio: Percent (0.0–1.0).
- Timestamp: date/time.
- Outcome: state/value mapping, không dùng unit số không phù hợp.

## 22. Thực hành A — Dashboard queue depth và oldest age

**Mục tiêu:** Xây panel cho queue checkout-events.

1. Chọn Prometheus datasource.
2. Tạo variable env và queue từ labels có sẵn.
3. Tạo Time series cho ready depth:

~~~promql
sum by (queue) (
  app_queue_messages_ready{env="$env", queue=~"$queue"}
)
~~~

4. Tạo Time series cho in-flight:

~~~promql
sum by (queue) (
  app_queue_messages_inflight{env="$env", queue=~"$queue"}
)
~~~

5. Tạo panel oldest age:

~~~promql
max by (queue) (
  app_queue_oldest_message_age_seconds{env="$env", queue=~"$queue"}
)
~~~

6. Chọn unit messages và seconds.
7. So sánh queue depth với oldest age.
8. Mở time range Last 15 minutes và Last 6 hours.
9. Xác nhận queue rỗng hiển thị zero nếu exporter contract có phát zero; kiểm tra No data riêng.

**Tiêu chí đạt:** Người học giải thích được queue depth và oldest age là hai phép đo độc lập.

## 23. Thực hành B — Phân tích throughput và backlog growth

1. Tạo panel publish rate:

~~~promql
sum by (queue) (
  rate(app_queue_messages_published_total{env="$env"}[5m])
)
~~~

2. Tạo panel ack rate:

~~~promql
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

3. Tạo panel net backlog growth:

~~~promql
sum by (queue) (
  rate(app_queue_messages_published_total{env="$env"}[5m])
)
-
sum by (queue) (
  rate(app_queue_messages_acked_total{env="$env"}[5m])
)
~~~

4. Quan sát khi publish rate lớn hơn ack rate.
5. Đối chiếu với gauge ready depth.
6. Kiểm tra consumer count và in-flight.
7. Ghi lại trường hợp backlog tăng nhưng oldest age vẫn thấp, và trường hợp age cao dù depth nhỏ.

**Tiêu chí đạt:** Không kết luận queue unhealthy chỉ dựa vào depth; giải thích được trend, throughput và age.

## 24. Thực hành C — Theo dõi scheduled job freshness

**Điều kiện lab:** Scheduler xuất last-success, next-run và runs-total metrics.

1. Tạo variable job.
2. Tạo panel thời gian từ last success:

~~~promql
time()
-
max by (job) (
  app_scheduled_job_last_success_timestamp_seconds{env="$env", job=~"$job"}
)
~~~

3. Tạo panel next-run overdue:

~~~promql
clamp_min(
  time()
  -
  max by (job) (
    app_scheduled_job_next_run_timestamp_seconds{env="$env", job=~"$job"}
  ),
  0
)
~~~

4. Tạo panel runs theo outcome:

~~~promql
sum by (job, result) (
  increase(app_scheduled_job_runs_total{env="$env", job=~"$job"}[24h])
)
~~~

5. Tạo panel p95 runtime nếu histogram có đủ observations.
6. Đặt threshold theo cadence và grace period của từng job.
7. Thử job success, failure, late và disabled trong dữ liệu lab.
8. Kiểm tra No data khi job chưa từng chạy hoặc exporter ngừng.

**Tiêu chí đạt:** Phân biệt last run, last success, next run, lateness và runtime; không coi job disabled là missed run.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Queue depth và throughput khác nhau như thế nào?

**Câu 2.** Vì sao queue depth bằng 0 không chứng minh consumer khỏe?

**Câu 3.** Oldest-message age khác queue wait time p95 như thế nào?

**Câu 4.** Khi nào có thể cộng ready và in-flight để tính outstanding work?

**Câu 5.** Vì sao consumer lag của Kafka không luôn bằng số messages ready?

**Câu 6.** Publish rate cao hơn ack rate trong 5 phút cho biết điều gì?

**Câu 7.** Vì sao cần dùng rate trước khi sum trên các counter có thể reset?

**Câu 8.** Công thức tính age từ oldest-message timestamp yêu cầu metric có đơn vị gì?

**Câu 9.** Drain-time estimate có thể sai trong những trường hợp nào?

**Câu 10.** Last-run age và last-success age khác nhau thế nào?

**Câu 11.** Missed run khác failed run ra sao?

**Câu 12.** Vì sao scheduled job chạy mỗi ngày không phù hợp để tính p95 runtime trên cửa sổ 1 giờ?

**Câu 13.** Khi nào nên dùng absent_over_time để phát hiện job không chạy?

**Câu 14.** Vì sao không nên đưa message ID hoặc execution ID vào Prometheus labels?

**Câu 15.** Dashboard nên xử lý No data khác zero như thế nào?

### Gợi ý đáp án

1. Depth là số công việc tại thời điểm; throughput là tốc độ công việc vào/ra theo thời gian.
2. Có thể không có backlog, nhưng worker/exporter cũng có thể ngừng; cần heartbeat và telemetry health.
3. Oldest age là tuổi công việc cũ nhất còn chờ; wait p95 là phân vị thời gian chờ của những công việc đã bắt đầu xử lý.
4. Khi hai metric là trạng thái loại trừ nhau, cùng scope và không đếm trùng.
5. Kafka lag là offset distance, chịu ảnh hưởng semantics partition, offset và compaction.
6. Backlog có xu hướng tăng trong cửa sổ nếu hai rates cùng cohort/đơn vị.
7. rate xử lý counter reset ở từng series trước khi aggregate.
8. Unix timestamp seconds của message cũ nhất; không phải age seconds.
9. Producer tiếp tục enqueue, throughput đổi, retries, batch processing hoặc không có ack progress.
10. Last run có thể thất bại; last success cho biết lần thành công gần nhất.
11. Failed run đã thực thi nhưng lỗi; missed run không có lần thực thi khi lịch đến hạn.
12. Cửa sổ có thể không có đủ observations; percentile không có ý nghĩa.
13. Khi biết metric phải xuất theo chu kỳ ngắn hơn cửa sổ kiểm tra và đã xử lý job cadence/disabled state.
14. Cardinality rất cao, gây nhiều time series và tăng chi phí TSDB.
15. Zero là kết quả đo có dữ liệu; No data có thể là thiếu series, scrape failure hoặc chưa có observation.

## 26. Checklist trước khi phát hành dashboard

- [ ] Metric contract định nghĩa rõ ready, in-flight, backlog và consumer lag.
- [ ] Tôi không cộng các trạng thái có thể đếm trùng.
- [ ] Tôi ghi rõ đơn vị của Kafka offset lag hoặc broker-specific lag.
- [ ] Queue depth được hiển thị cạnh oldest age và throughput.
- [ ] Publish và ack rates dùng cùng queue/environment/cohort.
- [ ] Counter dùng rate hoặc increase đúng cách.
- [ ] Age query phân biệt timestamp seconds với age seconds.
- [ ] Queue wait time và processing duration được đặt tên riêng.
- [ ] Drain-time estimate có trạng thái No progress khi ack rate bằng 0.
- [ ] Consumer count được đối chiếu với actual progress/ack rate.
- [ ] Retry, failure và DLQ không bị gộp thành cùng một outcome.
- [ ] Scheduled job có last run, last success và next run.
- [ ] Lateness được tính từ due time, không suy đoán từ runtime.
- [ ] Job cadence, timezone và grace period được ghi rõ.
- [ ] Missed run, failed run, skipped và disabled được phân biệt.
- [ ] Histogram percentile có đủ observations trong cửa sổ.
- [ ] Variables dùng labels có cardinality hữu hạn.
- [ ] Không đưa message ID, execution ID, trace ID hoặc payload vào metric labels.
- [ ] Threshold gắn với freshness/capacity requirement của queue/job.
- [ ] Alert phân biệt No data, query error và zero.
- [ ] Dashboard có links sang Loki, Tempo và runbook phù hợp.
- [ ] Data links giữ time range, queue/job và environment cần thiết.
- [ ] Quyền datasource và tenant được kiểm tra.
- [ ] Dashboard được lưu và mở lại để kiểm tra panel, units, variables và links.

## 27. Ghi nhớ

Dashboard hàng đợi cần cho thấy **ready depth, in-flight, enqueue/ack throughput, oldest age, wait time, retries và DLQ**. Depth cho biết số công việc; throughput cho biết tốc độ; age cho biết freshness; wait duration cho biết trải nghiệm chờ của các công việc đã bắt đầu xử lý. Kết hợp các tín hiệu để nhận ra backlog tăng, consumer mất progress hoặc một nhóm công việc bị kẹt.

Dashboard scheduled jobs cần cho thấy **last run, last success, next run, lateness, runtime và outcome**. Một job vừa chạy nhưng thất bại không thể được xem là fresh success; một job bị disable không phải missed run; runtime thấp không chứng minh lịch chạy đúng hạn. Định nghĩa metric contract, schedule cadence và grace period trước khi đặt threshold.

Cuối cùng, dùng Prometheus cho số liệu tổng hợp, Loki để xem log event và Tempo để mở trace của lần xử lý cụ thể. Giữ labels có cardinality hữu hạn, phân biệt zero với No data và đặt alert theo yêu cầu vận hành thực tế. Khi dashboard trả lời được cả **công việc đang ở đâu, đã chờ bao lâu, có tiến triển không và lần chạy định kỳ có đúng hạn không**, người trực có thể phát hiện backlog và scheduler failures sớm hơn, đồng thời điều tra nguyên nhân với đủ ngữ cảnh.
