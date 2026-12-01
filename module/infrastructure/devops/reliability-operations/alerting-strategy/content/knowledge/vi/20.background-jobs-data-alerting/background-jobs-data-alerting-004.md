# Theo dõi độ dài hàng đợi, tuổi thông điệp và tốc độ xử lý

Hàng đợi là bộ đệm giữa nơi tạo công việc và nơi thực thi công việc. Nó giúp hấp thụ lưu lượng tăng đột biến, tách rời vòng đời của producer và consumer, đồng thời cho phép thử lại khi xử lý tạm thời thất bại. Tuy nhiên, hàng đợi cũng có thể che giấu sự suy giảm của hệ thống: API tiếp tục trả về thành công vì đã đưa yêu cầu vào queue, trong khi công việc phía sau bị tồn đọng nhiều phút hoặc nhiều giờ.

Với chiến lược cảnh báo của `DEVOPS_ALERTING_STRATEGY`, giám sát background jobs cần trả lời ba câu hỏi: còn bao nhiêu công việc đang chờ, công việc cũ nhất đã chờ bao lâu, và hệ thống hoàn thành công việc nhanh hay chậm so với tốc độ tiếp nhận. Ba góc nhìn này bổ sung cho nhau. Queue depth cho biết quy mô backlog, message age cho biết mức trễ mà công việc đang chịu, còn processing rate cho biết năng lực thực tế và xu hướng backlog. Khi kết hợp chúng với SLO về thời gian hoàn thành hoặc độ tươi dữ liệu, đội trực có thể phát hiện sự cố trước khi hàng đợi trở thành một điểm nghẽn ảnh hưởng người dùng.

## 1. Hiểu đúng ba tín hiệu cốt lõi

### Độ dài hàng đợi (queue depth)

Queue depth là số thông điệp hoặc công việc đang nằm trong một trạng thái của hàng đợi tại một thời điểm. Tùy hệ thống, metric có thể đếm riêng:

- **Ready / pending:** thông điệp đã sẵn sàng nhưng chưa được consumer nhận.
- **In-flight / unacknowledged:** thông điệp đã được giao cho consumer nhưng chưa được xác nhận hoàn tất.
- **Delayed / scheduled:** thông điệp đang chờ đến thời điểm được phép xử lý hoặc chờ retry backoff.
- **Dead-letter queue (DLQ):** thông điệp đã vượt quá chính sách thử lại hoặc không thể xử lý theo luồng bình thường.

Không cộng các trạng thái này một cách máy móc. Một số broker báo queue depth chỉ gồm ready messages; hệ thống khác có thể gộp cả in-flight. Dashboard cần ghi rõ định nghĩa và tránh đếm trùng. Với log-based broker như Kafka, consumer lag thường là chênh lệch offset giữa vị trí mới nhất và vị trí consumer đã commit; nó không hoàn toàn giống số message ready của một queue truyền thống.

Queue depth cao có thể là bình thường khi producer vừa tạo một đợt batch lớn và consumer đang xử lý đúng tốc độ dự kiến. Queue depth thấp cũng chưa chắc an toàn: chỉ một thông điệp duy nhất bị kẹt trong hàng đợi FIFO có thể chặn một giao dịch quan trọng. Vì vậy, không dùng một ngưỡng depth duy nhất để đại diện cho mọi dịch vụ.

### Tuổi thông điệp (message age)

Message age đo khoảng thời gian từ một mốc thời gian của thông điệp đến thời điểm quan sát. Cần thống nhất mốc nào đang được đo:

| Loại tuổi | Điểm bắt đầu | Trả lời câu hỏi |
| --- | --- | --- |
| Queue waiting age | Thời điểm broker nhận thông điệp hoặc đưa nó vào trạng thái ready | Thông điệp đã chờ trong queue bao lâu? |
| Event age / data age | Thời điểm sự kiện nghiệp vụ hoặc bản ghi nguồn được tạo | Dữ liệu hiện tại cũ bao lâu khi tới bước xử lý? |
| Processing duration | Thời điểm consumer bắt đầu xử lý | Một lần xử lý mất bao lâu? |
| End-to-end latency | Thời điểm công việc được tạo đến khi hoàn thành cuối cùng | Người dùng hoặc downstream phải chờ tổng cộng bao lâu? |

Các chỉ số này không thể thay thế nhau. Một message vừa được đưa vào queue có queue waiting age gần bằng 0, nhưng event age có thể đã rất lớn nếu producer gửi dữ liệu trễ. Một consumer xử lý nhanh nhưng backlog lớn vẫn có thể khiến message chờ lâu trước khi được nhận. Khi đo SLO về độ tươi dữ liệu, thường cần event age hoặc end-to-end latency; khi điều tra năng lực consumer, queue waiting age và processing duration hữu ích hơn.

Đối với queue có thứ tự FIFO, tuổi của thông điệp ready cũ nhất thường là tín hiệu dễ hiểu. Với queue phân vùng, cần xem tuổi lớn nhất hoặc phân vị theo từng partition và consumer group; một partition nóng có thể bị che khuất khi chỉ nhìn trung bình toàn hệ thống. Với Kafka, offset lag phải được bổ sung bằng tuổi của record chưa được xử lý hoặc độ trễ theo timestamp nếu yêu cầu nghiệp vụ được định nghĩa theo thời gian.

Đồng hồ producer và consumer có thể lệch nhau. Nếu tính age bằng timestamp do producer gửi, hãy đồng bộ thời gian, kiểm tra timestamp tương lai và phân biệt thời điểm tạo nghiệp vụ với thời điểm publish. Nếu broker cung cấp timestamp nhận message đáng tin cậy, dùng nó để đo queue waiting age. Đừng âm thầm coi timestamp lỗi hoặc thiếu là tuổi bằng 0.

### Tốc độ tiếp nhận và tốc độ xử lý (arrival and processing rate)

Processing rate nên phản ánh số công việc hoàn thành thành công trong một đơn vị thời gian, chẳng hạn message/phút hoặc job/giây. Cần phân biệt các sự kiện:

- **Enqueued / published rate:** số thông điệp được đưa vào hệ thống trong một khoảng thời gian.
- **Delivered / dequeued rate:** số thông điệp được broker giao cho consumer.
- **Started rate:** số công việc bắt đầu chạy.
- **Successful completion rate:** số công việc hoàn tất thành công và được xác nhận hoặc commit.
- **Retry / failure rate:** số lần xử lý thất bại hoặc được lên lịch thử lại.

Không dùng delivered rate làm processing rate. Consumer có thể nhận rất nhiều thông điệp rồi thất bại, timeout hoặc crash trước khi xác nhận. Khi tính năng lực thực, hãy đếm completion thành công theo định nghĩa nghiệp vụ. Nếu một công việc gồm nhiều bước, thống nhất việc đếm một lần hoàn thành cuối cùng, tránh tăng counter ở mỗi lần retry.

So sánh tốc độ tiếp nhận \(\lambda\) với tốc độ hoàn thành thành công \(\mu\):

- Nếu \(\mu > \lambda\) trong một khoảng đủ ổn định, hệ thống có năng lực xử lý phần công việc mới đến và có thể làm giảm backlog hiện tại.
- Nếu \(\mu = \lambda\), backlog hiện tại không tự giảm đáng kể; hệ thống chỉ vừa theo kịp lượng mới đến.
- Nếu \(\mu < \lambda\), backlog có xu hướng tăng. Kéo dài tình trạng này sẽ làm message age tăng và có thể vi phạm SLO.

Tốc độ cần dùng cùng đơn vị và cùng phạm vi. So sánh 100 job/giây của một queue với 100 job/phút của toàn hệ thống là sai. Nếu có nhiều loại job với chi phí rất khác nhau, đếm số message có thể đánh giá sai năng lực. Hãy bổ sung thời gian xử lý, trọng số công việc hoặc throughput theo loại tác vụ.

## 2. Đọc ba tín hiệu cùng nhau

Mỗi tín hiệu chỉ phản ánh một phần của vấn đề. Bảng sau giúp phân biệt các tình huống phổ biến:

| Queue depth | Message age | Processing rate so với arrival rate | Diễn giải và hướng kiểm tra |
| --- | --- | --- | --- |
| Cao | Tăng | Processing thấp hơn arrival | Backlog đang tích lũy; kiểm tra consumer, dependency, concurrency và lỗi retry |
| Cao | Ổn định hoặc giảm | Processing cao hơn arrival | Có thể là backlog batch đang được xả; ước tính thời gian drain và theo dõi SLO |
| Thấp | Cao | Processing gần 0 | Có thể có một message bị kẹt, partition nóng, poison message hoặc consumer không nhận được việc |
| Thấp | Thấp | Processing bằng arrival | Hệ thống có thể đang ổn định; xác nhận không có queue khác hoặc job bị bỏ sót |
| Tăng | Thấp | Processing cao hơn arrival | Có thể vừa có burst mới; quan sát tốc độ tăng và khả năng hấp thụ trong cửa sổ tiếp theo |
| Không đổi | Tăng | Processing thấp hoặc không có | Thông điệp cũ không tiến triển; kiểm tra in-flight, consumer stuck và retry loop |

Ví dụ, queue có 50.000 message nhưng consumer hoàn thành 8.000 message/phút trong khi producer chỉ gửi 5.000 message/phút. Backlog đang giảm khoảng 3.000 message/phút. Đây có thể là quá trình phục hồi sau một đợt tăng tải, miễn là tuổi thông điệp và thời gian hoàn thành đang tiến về mục tiêu. Ngược lại, queue chỉ có 20 message nhưng message cũ nhất đã chờ 40 phút có thể là sự cố nghiêm trọng nếu các message đó là lệnh thanh toán cần xử lý trong 2 phút.

## 3. Ước tính thời gian xả backlog

Đặt:

- \(B\): số công việc đang tồn trong backlog.
- \(\lambda\): tốc độ công việc mới đến.
- \(\mu\): tốc độ hoàn thành thành công của consumer.

Khi tốc độ tương đối ổn định và \(\mu > \lambda\), thời gian ước tính để xả backlog trong khi vẫn nhận công việc mới là:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

Nếu \(\mu \leq \lambda\), backlog không thể tự xả trong điều kiện hiện tại. Cần giảm arrival rate, tăng năng lực xử lý hoặc thay đổi cách điều phối công việc. Nếu producer tạm dừng hoàn toàn, thời gian xử lý phần backlog hiện có có thể ước tính gần đúng bằng \(B/\mu\), nhưng đây là một giả định khác với việc hệ thống vẫn tiếp nhận traffic.

Ví dụ, backlog có 12.000 job, producer gửi 1.200 job/phút và consumer hoàn thành 1.600 job/phút. Năng lực dư là 400 job/phút, nên thời gian để queue trở về gần rỗng là khoảng 30 phút nếu hai tốc độ duy trì ổn định. Nếu chỉ tính \(12.000/1.600 = 7,5\) phút, kết quả đó giả định không có job mới đến và sẽ đánh giá quá lạc quan cho hệ thống đang hoạt động.

Đây chỉ là ước tính vận hành. Thời gian thực tế thay đổi khi job có chi phí xử lý khác nhau, consumer scale up/down, retry phát sinh, partition bị lệch tải hoặc dependency bị giới hạn. Dashboard nên hiển thị cả backlog, arrival rate, successful processing rate và thời gian drain ước tính; đồng thời ghi rõ công thức cùng giả định.

### Liên hệ với định luật Little

Trong hệ thống ổn định, với cùng một ranh giới đo và đơn vị thời gian nhất quán, định luật Little mô tả:

\[
L = \lambda W
\]

Trong đó \(L\) là số công việc trung bình trong hệ thống, \(\lambda\) là throughput trung bình và \(W\) là thời gian trung bình một công việc ở trong hệ thống. Công thức giúp kiểm tra tính hợp lý của dashboard: nếu hệ thống hoàn thành 100 job/giây và trung bình có 2.000 job trong hệ thống, thời gian lưu trú trung bình tương ứng khoảng 20 giây.

Little's Law giả định hệ thống ổn định trong khoảng đo và số liệu cùng mô tả một phạm vi. Khi backlog đang tăng nhanh, traffic theo burst hoặc có job bị treo vô thời hạn, không nên dùng trung bình này để suy ra tuổi của message cũ nhất. Nó cũng không thay thế phép đo percentile hoặc oldest-message age.

## 4. Chọn SLI và SLO cho background jobs

Không phải mọi queue đều có cùng mục tiêu. Một pipeline gửi email có thể chấp nhận độ trễ vài phút; pipeline cập nhật tồn kho hoặc chống gian lận có thể cần xử lý trong vài giây. Hãy định nghĩa mục tiêu theo cam kết với người dùng hoặc downstream:

- **Timeliness:** tỷ lệ job hoàn thành trong thời hạn kể từ lúc được tạo hoặc nhận.
- **Freshness:** tuổi của dữ liệu khi tới hệ thống tiêu thụ hoặc khi được công bố.
- **Completion:** tỷ lệ job hoàn tất thành công trong cửa sổ thời gian đã định.
- **Correctness:** tỷ lệ job hoàn tất với kết quả hợp lệ, không chỉ là được ack.
- **Durability:** công việc đã được xác nhận publish không bị mất khi broker hoặc consumer gặp lỗi.

Ví dụ SLO cho queue thanh toán bất đồng bộ có thể là: 99% tác vụ được hoàn tất trong vòng 2 phút kể từ thời điểm tạo; 99,9% tác vụ được hoàn tất thành công trong 24 giờ, loại trừ những yêu cầu đã bị hủy hợp lệ theo quy tắc nghiệp vụ. Ví dụ cho pipeline dữ liệu có thể là: 99% partition có watermark mới nhất không trễ quá 10 phút so với thời gian sự kiện.

Định nghĩa rõ điểm bắt đầu và điểm kết thúc. “Message được consumer nhận” không đồng nghĩa “job hoàn tất”. Với tác vụ dài, cần có heartbeat hoặc trạng thái tiến độ để phân biệt job đang chạy hợp lệ với job bị treo. Với job có retry, SLO hoàn thành nên tính tới thời điểm hoàn tất cuối cùng, không chỉ lần xử lý đầu tiên.

Đo tuổi ở đúng nơi phù hợp với cam kết. Nếu cam kết là dữ liệu đến warehouse trong 15 phút kể từ khi event xảy ra, queue waiting age ở broker là chưa đủ. Cần đo end-to-end event age tại warehouse hoặc watermark của pipeline. Nếu cam kết là lệnh được worker bắt đầu xử lý trong 30 giây, queue waiting age có thể là SLI trực tiếp.

## 5. Thiết kế metric và dashboard

Một bộ metric thực dụng nên bao gồm các nhóm sau:

| Nhóm | Metric gợi ý | Loại đo | Mục đích |
| --- | --- | --- | --- |
| Backlog | `queue_messages_ready`, `queue_messages_in_flight` | Gauge | Số message đang chờ và đang được xử lý |
| Tuổi | `queue_oldest_message_age_seconds` | Gauge | Tuổi của message ready cũ nhất |
| Arrival | `queue_messages_enqueued_total` | Counter | Tổng message đã được publish |
| Completion | `queue_messages_completed_total` | Counter | Tổng job hoàn thành thành công |
| Failure | `queue_messages_failed_total`, `queue_messages_retried_total` | Counter | Lỗi và số lần retry |
| Dead letter | `queue_messages_dead_lettered_total` | Counter | Công việc chuyển sang DLQ |
| Processing time | `queue_processing_duration_seconds` | Histogram | Thời gian xử lý mỗi lần hoặc mỗi job theo định nghĩa đã chọn |
| Consumer health | `queue_consumer_active`, `queue_consumer_in_flight` | Gauge | Consumer đang hoạt động và số job đang giữ |
| Partition lag | `queue_partition_lag`, `queue_partition_oldest_age_seconds` | Gauge | Phát hiện partition hoặc consumer group bị tụt lại |

Tên metric trên là tên minh họa; adapter và exporter thực tế có thể khác. Ghi chú rõ metric nào là per-queue, per-partition, per-consumer hoặc tổng hợp toàn dịch vụ. Counter phải tăng đơn điệu và được xử lý bằng `rate()` hoặc `increase()`; gauge thể hiện trạng thái tại thời điểm scrape, không dùng `rate()` theo cách dành cho counter.

Nhãn nên ưu tiên `service`, `queue`, `environment`, `region`, `consumer_group` và `priority` khi các chiều đó có giá trị vận hành. Tránh nhãn có cardinality cao như `message_id`, `user_id`, `order_id`, `request_id` hoặc nội dung message. Các giá trị định danh riêng lẻ nên nằm trong log hoặc trace có kiểm soát truy cập.

Dashboard cho mỗi queue quan trọng nên có:

1. Queue depth theo trạng thái ready, in-flight, delayed và DLQ.
2. Oldest message age và phân vị age nếu có phân bố phù hợp.
3. Arrival rate, successful processing rate, failure rate và retry rate trên cùng đơn vị thời gian.
4. Thời gian xử lý p50/p95/p99 và số consumer đang hoạt động.
5. Backlog growth rate và estimated time to drain.
6. Phân bố theo partition, priority hoặc loại job để phát hiện hot spot.
7. Đường biểu diễn SLO hoặc deadline nghiệp vụ để thấy khoảng cách giữa trạng thái hiện tại và mục tiêu.

Không chỉ vẽ một đồ thị queue depth. Đặt các đồ thị cùng trục thời gian để người trực nhìn thấy lúc arrival tăng, processing giảm, age tăng và consumer thay đổi. Cung cấp liên kết tới log, trace, runbook và trang quản lý DLQ.

## 6. Ví dụ truy vấn PromQL

Giả sử exporter cung cấp các metric theo tên minh họa trong phần trước. Các truy vấn sau cho thấy cách tính tốc độ và phát hiện backlog:

```promql
# Số message ready theo queue
sum by (service, queue) (
  queue_messages_ready{environment="production"}
)
```

```promql
# Tốc độ message được tiếp nhận trong 5 phút
sum by (service, queue) (
  rate(queue_messages_enqueued_total{environment="production"}[5m])
)
```

```promql
# Tốc độ job hoàn thành thành công trong 5 phút
sum by (service, queue) (
  rate(queue_messages_completed_total{environment="production"}[5m])
)
```

```promql
# Tuổi message ready cũ nhất theo queue
max by (service, queue) (
  queue_oldest_message_age_seconds{environment="production"}
)
```

```promql
# p95 thời gian xử lý, tính từ histogram bucket
histogram_quantile(
  0.95,
  sum by (le, service, queue) (
    rate(queue_processing_duration_seconds_bucket{environment="production"}[5m])
  )
)
```

```promql
# Chênh lệch tốc độ tiếp nhận và hoàn thành; dương nghĩa là backlog có xu hướng tăng
sum by (service, queue) (
  rate(queue_messages_enqueued_total{environment="production"}[10m])
)
-
sum by (service, queue) (
  rate(queue_messages_completed_total{environment="production"}[10m])
)
```

Các truy vấn phải được điều chỉnh theo nhãn và semantics exporter. Nếu counter completion không có cùng nhãn `service` và `queue` với counter enqueue, cần chuẩn hóa trước khi trừ. Khi một queue không phát sinh message, một số exporter có thể không xuất series; dashboard nên xử lý trường hợp thiếu dữ liệu riêng, tránh coi “không có series” là giá trị 0 mà không kiểm tra scrape health.

## 7. Đặt ngưỡng và cảnh báo có thể hành động

### Cảnh báo theo message age

Đây thường là tín hiệu gần với tác động người dùng nhất. Chọn ngưỡng dựa trên deadline của job hoặc SLO. Nếu 99% job phải hoàn thành trong 2 phút, cảnh báo khi oldest message age vượt một ngưỡng thấp hơn hoặc gần deadline để còn thời gian xử lý. Có thể chia mức:

- **Warning:** age tăng vượt ngân sách cảnh báo trong vài phút; tạo ticket hoặc thông báo cho service owner.
- **Page:** age vượt deadline quan trọng, hoặc tỷ lệ job quá hạn tăng trên hành trình cốt lõi; đánh thức đội trực.
- **Critical:** queue age tăng liên tục, không có completion hoặc tác vụ thiết yếu bị ngừng; kích hoạt quy trình sự cố tương ứng.

Đừng đặt một ngưỡng 5 phút cho mọi queue. Email marketing theo batch và xác nhận thanh toán có thời hạn khác nhau. Cần xét lịch chạy, giờ cao điểm, thời gian bảo trì, độ trễ hợp lệ của upstream và mức ưu tiên của công việc.

### Cảnh báo theo backlog và tốc độ tăng

Queue depth hữu ích khi kết hợp với điều kiện tăng kéo dài hoặc với ước tính thời gian drain. Cảnh báo chỉ vì depth vượt một con số cố định có thể gây page mỗi khi có batch hợp lệ. Một quy tắc nên yêu cầu:

1. Backlog vượt ngưỡng dung lượng hoặc mức đã hiệu chỉnh.
2. Arrival rate lớn hơn completion rate trong một cửa sổ đủ dài.
3. Tuổi message hoặc estimated time to drain đang tiến gần SLO.

Không nhất thiết gộp cả ba điều kiện vào một alert duy nhất. Có thể tạo cảnh báo dự báo backlog tăng để ticket sớm, và cảnh báo age vượt deadline để page. Điều quan trọng là mỗi cảnh báo phải có ý nghĩa, owner và hành động cụ thể.

### Cảnh báo theo lỗi, retry và DLQ

Retry tăng đột biến có thể làm tăng tải mà không tăng số job hoàn thành. Poison message có thể khiến cùng một công việc thất bại liên tục, chiếm worker và tạo retry storm. DLQ tăng cho thấy công việc đã rời luồng bình thường; cần cảnh báo theo tỷ lệ hoặc số lượng có ý nghĩa, kèm loại job và owner. Không tự động replay toàn bộ DLQ khi chưa biết nguyên nhân và chưa xác nhận tính idempotent của consumer.

### Ví dụ Prometheus alert rule

Ví dụ dưới đây minh họa hai cảnh báo độc lập: tuổi message vượt deadline và backlog tăng kéo dài ở mức đáng kể.

```yaml
groups:
  - name: background-queue-alerts
    rules:
      - alert: BackgroundQueueOldestMessageTooOld
        expr: |
          max by (service, queue) (
            queue_oldest_message_age_seconds{environment="production"}
          ) > 300
        for: 2m
        labels:
          severity: page
          team: data-platform
        annotations:
          summary: "Message trong queue đã chờ quá lâu"
          description: "Kiểm tra backlog, consumer health và dependency của queue {{ $labels.queue }}."
          runbook_url: "https://runbooks.example.invalid/background-queues/age"

      - alert: BackgroundQueueBacklogGrowing
        expr: |
          (
            sum by (service, queue) (
              rate(queue_messages_enqueued_total{environment="production"}[10m])
            )
            >
            sum by (service, queue) (
              rate(queue_messages_completed_total{environment="production"}[10m])
            )
          )
          and
          (
            sum by (service, queue) (
              queue_messages_ready{environment="production"}
            ) > 10000
          )
        for: 10m
        labels:
          severity: warning
          team: data-platform
        annotations:
          summary: "Backlog đang tăng liên tục"
          description: "Arrival rate vượt completion rate và queue đang có backlog lớn; ước tính thời gian drain."
          runbook_url: "https://runbooks.example.invalid/background-queues/backlog"
```

Các giá trị `300` giây, `10.000` message và thời gian `for` chỉ là ví dụ. Chúng phải được thay bằng SLO, throughput bình thường, kích thước batch và năng lực đã đo của dịch vụ. Nhãn `team` và `severity` cần khớp quy ước định tuyến thực tế. URL `.example.invalid` là placeholder; phải thay bằng runbook đang được duy trì. Nếu queue có nhiều priority, hãy cân nhắc cảnh báo riêng cho queue ưu tiên cao để backlog của job ít quan trọng không che khuất công việc khẩn cấp.

## 8. Điều tra khi backlog tăng hoặc message bị già

Khi nhận cảnh báo, người trực nên đi từ tác động đến phạm vi rồi mới khoanh vùng nguyên nhân.

### Bước 1: Xác định queue và công việc bị ảnh hưởng

- Queue, service, consumer group và environment nào đang báo động?
- Job thuộc loại nào, priority nào và được tạo vào khoảng thời gian nào?
- Có deadline nghiệp vụ hoặc người dùng nào đang bị ảnh hưởng không?
- Age là queue waiting age hay event age? Metric có dữ liệu hợp lệ không?
- Một queue duy nhất hay nhiều queue cùng tăng? Một partition hay toàn bộ partition?

Kiểm tra mẫu message hoặc trace đại diện theo cách không làm lộ dữ liệu nhạy cảm. Nếu một loại công việc duy nhất bị ảnh hưởng, ưu tiên điều tra producer, schema hoặc handler tương ứng. Nếu nhiều queue dùng chung dependency cùng suy giảm, xem xét database, API downstream, network hoặc broker.

### Bước 2: So sánh arrival, completion và lỗi

Đặt arrival rate, successful completion rate, failure rate và retry rate trên cùng cửa sổ. Xem backlog đang tăng hay đang giảm. Nếu arrival đột ngột tăng, xác định đó là chiến dịch, batch, replay hay vòng lặp producer bất thường. Nếu completion giảm, kiểm tra số consumer hoạt động, processing duration, số job in-flight và trạng thái dependency.

Đừng chỉ xem CPU. Worker có thể nhàn rỗi vì đang chờ database connection, bị giới hạn concurrency, hết credential hoặc mắc kẹt trong một call downstream. Ngược lại, CPU cao có thể là hệ quả của retry loop hoặc xử lý cùng một message quá nhiều lần.

### Bước 3: Kiểm tra consumer và dependency

- Consumer có đang chạy và còn nhận partition/lease không?
- Có deployment, config change, autoscaling event hoặc restart gần thời điểm bắt đầu không?
- Số worker có phù hợp với giới hạn connection, quota và khả năng của downstream không?
- Processing p95/p99 có tăng? Có timeout, lock contention hoặc thread starvation không?
- Có partition nóng, message quá lớn hoặc loại job có thời gian xử lý bất thường không?
- Broker có throttling, rebalance liên tục, storage pressure hoặc lỗi publish/ack không?

Với hệ thống partitioned, tăng consumer count vượt số partition có thể không tăng throughput. Với competing consumers, tăng concurrency quá mức có thể làm database quá tải, khiến mỗi worker chậm hơn và tổng throughput giảm. Thay đổi concurrency cần dựa trên giới hạn downstream và đo đạc.

### Bước 4: Kiểm tra retry, poison message và DLQ

Một message lỗi lặp lại có thể chiếm tài nguyên hoặc chặn FIFO queue. Xem số lần retry, nguyên nhân lỗi, backoff, giới hạn số lần thử và chính sách dead-letter. Phân biệt lỗi tạm thời như timeout với lỗi vĩnh viễn như schema không hợp lệ. Retry không giới hạn hoặc retry quá nhanh có thể khuếch đại sự cố của dependency đang suy giảm.

Nếu cần cách ly poison message, tuân theo chính sách DLQ và lưu đủ metadata để điều tra. Trước khi replay, xác nhận handler idempotent, thứ tự xử lý, tác động phụ và khả năng phát sinh duplicate. Replay nên theo batch có giới hạn và có thể dừng nhanh khi lỗi quay lại.

### Bước 5: Khôi phục và xác minh

Sau khi khắc phục, quan sát đồng thời backlog giảm, oldest age đi xuống, successful processing rate cao hơn arrival rate trong khoảng đủ dài, retry/DLQ không tiếp tục tăng và SLO trở lại vùng an toàn. Đừng đóng sự cố chỉ vì queue depth giảm nhất thời; consumer có thể đã dừng nhận message hoặc producer bị gián đoạn. Xác minh producer vẫn hoạt động, công việc mới vẫn được xử lý và không có message bị mất.

## 9. Các nguyên nhân thường gặp và biện pháp ứng phó

| Nguyên nhân | Dấu hiệu thường thấy | Hành động ban đầu |
| --- | --- | --- |
| Producer burst hoặc batch quá lớn | Arrival rate tăng đột ngột, depth tăng nhưng consumer vẫn khỏe | Kiểm tra lịch batch, giới hạn tốc độ publish, chia batch hoặc điều chỉnh lịch nếu được phép |
| Consumer dừng hoặc crash loop | Completion gần 0, in-flight thấp hoặc thay đổi bất thường, age tăng | Kiểm tra deployment, log, health check, credential và khả năng kết nối broker |
| Downstream chậm hoặc lỗi | Processing duration và retry tăng, nhiều queue dùng chung dependency bị ảnh hưởng | Kiểm tra dependency, áp dụng backpressure/circuit breaker theo runbook và giảm concurrency nếu đang gây quá tải |
| Concurrency quá thấp | Consumer khỏe nhưng throughput thấp, tài nguyên còn dư | Tăng worker theo từng bước nếu partition, connection pool và downstream cho phép |
| Concurrency quá cao | CPU, connection hoặc quota downstream quá tải; timeout tăng | Giảm concurrency về mức an toàn, kiểm tra giới hạn và điều chỉnh autoscaling |
| Poison message | Một message hoặc partition có age rất cao, cùng lỗi lặp lại | Cách ly theo chính sách, đưa vào DLQ và điều tra payload/handler |
| Partition nóng hoặc mất cân bằng | Tổng lag có vẻ chấp nhận được nhưng một partition có age cao | Kiểm tra key distribution, partition assignment và công việc lệch tải |
| Retry storm | Retry rate tăng mạnh, throughput hoàn thành không tăng tương ứng | Dùng backoff có jitter, giới hạn retry, ngắt vòng lặp và bảo vệ dependency |
| Broker hoặc network suy giảm | Publish/ack latency tăng, nhiều consumer cùng lỗi | Kiểm tra broker, network, quota và vùng lỗi; chuyển sang quy trình dự phòng nếu có |
| Job quá hạn hoặc lịch chạy sai | Message đến trễ theo chu kỳ, age tăng vào một thời điểm cố định | Kiểm tra scheduler, timezone, watermark và dependency đầu vào |

## 10. Tăng năng lực xử lý mà không tạo sự cố mới

Khi backlog tăng, tăng consumer count là phản ứng dễ nghĩ tới nhưng không phải lúc nào cũng đúng. Năng lực thực tế bị giới hạn bởi số partition, tài nguyên worker, connection pool, quota và tốc độ của downstream. Hãy tăng từng bước và theo dõi completion rate, processing duration, lỗi và tải dependency sau mỗi thay đổi.

Các biện pháp thường dùng:

- **Autoscaling theo backlog và age:** scale dựa trên queue depth mỗi worker, oldest age hoặc thời gian drain ước tính. Đặt min/max replicas, cooldown và giới hạn tốc độ scale để tránh dao động.
- **Backpressure:** làm chậm producer hoặc giới hạn publish khi consumer không theo kịp, thay vì để backlog tăng vô hạn.
- **Concurrency có giới hạn:** chọn số worker đồng thời theo năng lực downstream và đặc tính job; không vượt giới hạn partition hoặc quota.
- **Batching:** gộp các thao tác có thể xử lý theo lô để giảm overhead, đồng thời giới hạn kích thước và thời gian chờ gom batch để không vi phạm age SLO.
- **Ưu tiên công việc:** tách queue hoặc reservation cho job khẩn cấp để batch ít ưu tiên không chiếm hết năng lực. Theo dõi starvation của queue ưu tiên thấp.
- **Retry có kiểm soát:** exponential backoff với jitter, giới hạn số lần thử và DLQ cho lỗi không thể tự phục hồi.
- **Tối ưu handler:** giảm truy vấn lặp, thêm index phù hợp, dùng idempotency key và loại bỏ công việc không cần thiết.

Autoscaling chỉ theo queue depth có thể scale quá muộn khi backlog đã lớn hoặc scale vô ích nếu bottleneck là database. Scale theo age giúp phản ánh deadline, nhưng có thể nhạy với một message bất thường; nên kết hợp với backlog, throughput và health của downstream. Với partitioned log, số consumer hữu ích thường bị giới hạn bởi số partition đang được gán.

## 11. Kiểm thử đường truyền giám sát và cảnh báo

Một metric được scrape thành công chưa chứng minh cảnh báo hoạt động. Cần thử cả dữ liệu, quy tắc, định tuyến và khả năng hành động của người trực.

| Kịch bản | Cách thử an toàn | Kết quả cần xác nhận |
| --- | --- | --- |
| Burst hợp lệ | Publish một batch thử có kích thước đã kiểm soát trong môi trường staging | Depth tăng rồi giảm; cảnh báo không page nếu age và SLO vẫn an toàn |
| Producer nhanh hơn consumer | Giới hạn consumer hoặc tăng arrival trong test có kiểm soát | Backlog growth được phát hiện; drain estimate phản ánh đúng xu hướng |
| Consumer dừng | Dừng worker thử nghiệm hoặc ngắt kết nối broker trong staging | Completion giảm, age tăng, route tới đúng đội và có runbook |
| Consumer chậm | Thêm độ trễ xử lý có kiểm soát | Processing p95 tăng và cảnh báo theo age hoặc deadline kích hoạt đúng lúc |
| Poison message | Gửi payload thử không hợp lệ có định danh test | Retry có giới hạn, message vào DLQ, thông báo có thông tin điều tra |
| Partition nóng | Dồn key thử nghiệm vào một partition | Dashboard phát hiện lệch lag/age theo partition |
| Retry storm | Mô phỏng lỗi dependency và kiểm tra backoff | Retry có jitter, không tạo vòng lặp tăng tải vô hạn |
| Không có dữ liệu metric | Ngắt scrape/exporter trong môi trường test | Cảnh báo telemetry mất dữ liệu hoạt động; không diễn giải thiếu series thành queue rỗng |
| Khôi phục backlog | Khôi phục worker và quan sát quá trình drain | Age, depth và estimated drain cùng tiến về mục tiêu; không có message bị mất |

Gắn nhãn dữ liệu thử để loại khỏi SLO production nếu chính sách yêu cầu. Không tạo tải thử hoặc dừng consumer trên production nếu chưa có quy trình được phê duyệt. Kiểm thử cả route mặc định, acknowledgement timeout, escalation và liên kết runbook. Sau khi thay đổi metric name, exporter, queue topology hoặc consumer group, cần xác nhận dashboard và rule vẫn khớp schema mới.

Theo dõi các chỉ số vận hành của chính hệ thống cảnh báo: tỷ lệ page có hành động hữu ích, thời gian từ alert đến acknowledgement, số cảnh báo không có owner, số lần escalation thất bại và số lần page do burst hợp lệ. Nếu cảnh báo queue depth thường xuyên phát nhưng age vẫn thấp và backlog drain nhanh, hãy hiệu chỉnh ngưỡng hoặc chuyển nó thành thông báo theo dõi. Nếu age SLO bị vi phạm mà không có page, cần xem lại metric, cửa sổ `for`, route và ngưỡng.

## 12. Ví dụ xuyên suốt: pipeline xử lý đơn hàng bị tụt lại

Một pipeline nhận sự kiện tạo đơn hàng và chuyển chúng tới worker cập nhật tồn kho. SLO quy định 99% sự kiện phải được xử lý trong 5 phút kể từ thời điểm nhận. Vào giờ cao điểm, dashboard cho thấy:

| Chỉ số | Trước khi tăng tải | Khi sự cố xảy ra |
| --- | ---: | ---: |
| Arrival rate | 700 job/phút | 1.200 job/phút |
| Successful processing rate | 720 job/phút | 900 job/phút |
| Ready backlog | 1.500 job | 12.000 job |
| Oldest queue age | 40 giây | 8 phút |
| Retry rate | Thấp và ổn định | Tăng gấp 4 lần |

Oldest message age đã vượt SLO 5 phút. Arrival rate cũng cao hơn completion rate 300 job/phút, nên backlog tiếp tục tăng. Đây là tín hiệu cần page vì dữ liệu tồn kho có thể không phản ánh đơn hàng mới và hệ thống đã vi phạm mục tiêu thời gian xử lý.

Người trực xác nhận phạm vi ảnh hưởng, kiểm tra log và trace, rồi phát hiện worker dành nhiều thời gian chờ database connection. Một lần triển khai gần đây làm tăng số truy vấn trên mỗi job. Đội xử lý giảm concurrency về mức database chịu được, rollback thay đổi gây lỗi và tối ưu truy vấn theo runbook. Sau khi dependency ổn định, nhóm tăng dần số worker và quan sát throughput.

Giả sử completion rate sau khôi phục đạt 1.600 job/phút trong khi arrival vẫn 1.200 job/phút. Với backlog 12.000 job, năng lực dư là 400 job/phút; thời gian drain ước tính khoảng 30 phút. Nhóm theo dõi age của message cũ nhất, không chỉ chờ depth giảm. Khi age trở lại dưới ngưỡng, tỷ lệ job hoàn thành trong 5 phút phục hồi, retry rate ổn định và backlog tiếp tục giảm, Incident Commander mới hạ severity hoặc đóng sự cố theo quy trình.

Nếu chỉ tăng worker lên mức rất cao mà không kiểm tra database, connection pool có thể tiếp tục quá tải và sự cố tái diễn. Nếu chỉ nhìn queue depth, nhóm có thể nghĩ rằng 12.000 job là nguyên nhân duy nhất mà bỏ lỡ việc consumer đang xử lý chậm. Kết hợp depth, age và successful processing rate giúp xác định cả mức tồn đọng, mức trễ và năng lực giải quyết.

## 13. Checklist vận hành

- [ ] Đã phân biệt ready, in-flight, delayed và DLQ; dashboard ghi rõ cách tính queue depth.
- [ ] Đã thống nhất queue waiting age, event age, processing duration và end-to-end latency.
- [ ] Đã đo arrival rate và successful completion rate bằng cùng đơn vị và cùng phạm vi.
- [ ] Đã tách retry, failure, delivery và completion để không đánh giá nhầm throughput.
- [ ] SLO có điểm bắt đầu, điểm kết thúc, deadline và quy tắc tính retry rõ ràng.
- [ ] Ngưỡng cảnh báo dựa trên SLO, tải bình thường và thời gian đội trực cần để phản ứng.
- [ ] Backlog growth, oldest age, processing rate và estimated time to drain có thể xem cùng nhau.
- [ ] Dashboard có phân tách theo queue, priority, consumer group và partition khi cần.
- [ ] Retry có backoff, jitter, giới hạn số lần thử và chính sách DLQ; replay được kiểm soát.
- [ ] Autoscaling và concurrency tôn trọng giới hạn broker, partition và downstream.
- [ ] Runbook nêu cách xác định phạm vi, kiểm tra consumer/dependency, giảm tải, xử lý DLQ và xác minh phục hồi.
- [ ] Đã kiểm thử alert rule, route, acknowledgement, escalation, mất telemetry và phục hồi backlog.
- [ ] Có service owner chịu trách nhiệm rà soát metric, SLO, ngưỡng và runbook khi topology thay đổi.

Theo dõi độ dài hàng đợi, tuổi thông điệp và tốc độ xử lý giúp đội vận hành nhìn thấy cả lượng công việc tồn, thời gian người dùng hoặc downstream phải chờ và năng lực thực tế của worker. Một hệ thống đáng tin cậy không chỉ giữ queue depth thấp; nó phải hoàn thành đúng công việc trong thời hạn đã cam kết, phát hiện sớm khi tốc độ xử lý không theo kịp, và cung cấp đủ ngữ cảnh để đội trực khôi phục mà không làm quá tải các dependency khác.
