# Giám sát hàng đợi gửi, tỷ lệ thất bại và giới hạn nhà cung cấp

Một cảnh báo đã được tạo và route đúng vẫn có thể không tới được người nhận. Notification có thể nằm lâu trong queue, bị retry liên tục, bị provider từ chối do vượt rate limit, hết quota, lỗi xác thực hoặc gặp sự cố mạng. Nếu chỉ theo dõi trạng thái alert ở Prometheus hay Alertmanager, đội vận hành có thể tưởng rằng cảnh báo đã được gửi trong khi delivery pipeline đang mất khả năng chuyển thông tin tới email, chat, SMS, paging hoặc webhook.

Trong DEVOPS_ALERTING_STRATEGY, delivery pipeline là một phần của hệ thống cảnh báo cần được giám sát như một dịch vụ production. Cần đo lượng công việc đang chờ, tuổi thông báo cũ nhất, throughput, latency, tỷ lệ lỗi theo nguyên nhân và headroom trước giới hạn của từng provider. Bài này trình bày cách thiết kế metric, xử lý lỗi tạm thời và lỗi vĩnh viễn, tuân thủ quota, tránh retry storm, dùng dead-letter queue và xây alert/runbook để phát hiện sớm việc notification không thể tới đích.

## 1. Phân biệt alert, notification và delivery

Một alert firing không đồng nghĩa đã có notification; notification được tạo cũng chưa chứng minh provider đã chấp nhận hoặc người nhận đã thấy thông tin.

| Giai đoạn | Ý nghĩa | Bằng chứng cần có |
| --- | --- | --- |
| Signal | Metric/log/event làm điều kiện cảnh báo đúng | Rule evaluation hoặc event source |
| Alert state | Alert chuyển sang pending, firing hoặc resolved | Alert state và fingerprint/generation |
| Notification intent | Hệ thống quyết định cần gửi một thông báo | Notification record có receiver, group và event identity |
| Queue accepted | Notification được ghi bền vững vào hàng đợi | Queue message ID và enqueue timestamp |
| Delivery attempt | Worker bắt đầu gọi provider | Attempt ID, start time và destination |
| Provider accepted | Provider phản hồi đã nhận request theo hợp đồng API | Response code, provider message ID hoặc receipt |
| Destination delivered | Provider xác nhận đã chuyển tới đích nếu có delivery receipt | Delivery status/receipt từ provider |
| Human acknowledged | Người trực xác nhận đã nhận hoặc xử lý | Acknowledgement từ hệ thống paging/on-call |

Các hệ thống khác nhau có thể gộp hoặc tách một số giai đoạn. Hãy định nghĩa rõ trạng thái nội bộ và không dùng từ delivered cho một HTTP 200 nếu API chỉ xác nhận đã nhận request. Với email, HTTP 202 có thể chỉ có nghĩa provider đã nhận để xử lý; với webhook, HTTP 2xx từ endpoint nhận có thể là bằng chứng mạnh hơn nhưng vẫn phụ thuộc hợp đồng của endpoint đó.

Delivery pipeline thường gồm notification router, queue/broker, worker, provider adapter, network path, provider API và destination. Mỗi thành phần có thể hỏng độc lập. Dashboard và alert cần giúp xác định thông báo bị dừng ở giai đoạn nào.

## 2. Mô hình trạng thái hàng đợi gửi

Một notification queue nên có trạng thái được định nghĩa rõ để có thể đo và khôi phục:

- **Ready:** thông báo đã enqueue và sẵn sàng được worker xử lý.
- **Leased/in-flight:** worker đã nhận quyền xử lý và đang gửi.
- **Retry scheduled:** lần gửi trước thất bại tạm thời; message chờ tới thời điểm retry.
- **Delivered/accepted:** đã đạt điều kiện thành công được định nghĩa cho destination.
- **Dead-lettered:** đã vượt retry/expiry policy hoặc gặp lỗi không thể tự phục hồi.
- **Expired/cancelled:** notification không còn cần gửi, đã quá hạn hoặc bị hủy theo chính sách.

Tránh để message biến mất khi worker crash. Queue cần acknowledgement/lease hoặc cơ chế tương đương; nếu worker không hoàn tất trước lease timeout, message có thể được giao lại. Điều này tạo delivery semantics at-least-once trong nhiều thiết kế, nên consumer/provider call cần có idempotency hoặc cơ chế phát hiện gửi trùng.

Định nghĩa trạng thái cuối cùng riêng cho từng channel. Một notification email được provider chấp nhận có thể được coi là accepted; một page cần provider receipt hoặc acknowledgement theo hợp đồng paging. Không gộp mọi channel thành một trạng thái delivered chung nếu bằng chứng thực tế khác nhau.

## 3. Các chỉ số cốt lõi của queue

Không chỉ nhìn queue depth. Một queue có nhiều message nhưng worker xử lý nhanh hơn tốc độ enqueue có thể khỏe; queue nhỏ nhưng message cũ nhất đã chờ 30 phút có thể đang bị kẹt.

| Chỉ số | Cách hiểu | Câu hỏi vận hành |
| --- | --- | --- |
| Queue depth | Số message đang chờ xử lý | Còn bao nhiêu notification chưa được worker nhận? |
| Oldest message age | Thời gian từ enqueue của message cũ nhất tới hiện tại | Cảnh báo quan trọng nhất đang chờ bao lâu? |
| Enqueue rate | Số message được thêm mỗi giây/phút | Hệ thống đang tạo thông báo với tốc độ nào? |
| Dequeue/attempt rate | Số message worker bắt đầu xử lý mỗi giây/phút | Worker đang xử lý được bao nhiêu? |
| Delivery throughput | Số notification đạt trạng thái thành công mỗi đơn vị thời gian | Tốc độ giao thành công thực tế là bao nhiêu? |
| Queue wait time | Thời gian từ enqueue tới attempt đầu tiên | Hệ thống có bắt đầu xử lý đủ nhanh không? |
| End-to-end delivery latency | Thời gian từ notification intent tới accepted/delivered | Người nhận phải chờ bao lâu? |
| In-flight count | Số message đang được worker xử lý | Có quá nhiều request đồng thời tới provider không? |
| Retry backlog | Số message đang chờ retry | Lỗi tạm thời có tích tụ không? |
| Dead-letter count | Số message bị đưa sang DLQ | Có thông báo không thể gửi cần người xử lý không? |

Queue depth nên được phân tích cùng enqueue rate, throughput và queue age. Nếu enqueue rate cao hơn delivery throughput trong thời gian dài, backlog sẽ tăng. Nếu throughput bằng 0 trong khi queue depth dương, có thể worker, provider adapter hoặc queue consumer đang ngừng hoạt động.

## 4. Tính thời gian xử lý backlog

Một ước lượng đơn giản về thời gian xả queue:

~~~text
backlog_drain_time ≈ queue_depth / net_drain_rate
net_drain_rate = delivery_throughput - enqueue_rate
~~~

Chỉ có thể xả backlog nếu delivery throughput lớn hơn enqueue rate. Nếu net drain rate bằng hoặc nhỏ hơn 0, queue không giảm; tăng worker chỉ hữu ích khi provider còn capacity và lỗi không nằm ở quota/destination.

Ví dụ queue có 12.000 notification, enqueue rate 20 message/giây và delivery throughput 100 message/giây:

- Net drain rate = 100 - 20 = 80 message/giây.
- Thời gian xả ước tính = 12.000 / 80 = 150 giây.

Đây là ước lượng khi tốc độ ổn định và không có retry backlog tăng thêm. Trong thực tế cần tính riêng theo priority, provider, channel và retry schedule. Nếu 80% message thuộc một provider đang throttling, throughput trung bình toàn queue có thể che việc một partition không thể xả.

Không chỉ scale worker theo queue depth. Trước tiên kiểm tra concurrency limit, provider rate limit, connection pool, queue partition, worker CPU/memory và lỗi response. Nếu provider chỉ cho phép 50 request/giây, tăng worker lên 500 có thể làm 429 tăng mạnh hơn.

## 5. Phân loại lỗi gửi

Mỗi delivery attempt nên có kết quả chuẩn hóa để phân biệt lỗi có thể retry với lỗi cần can thiệp:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Network/transient | DNS timeout, connection reset, TLS handshake tạm thời lỗi | Retry có backoff và giới hạn |
| Provider overload | HTTP 429, 503, throttling hoặc quota tạm thời | Tuân thủ Retry-After, giảm concurrency và backoff |
| Provider server error | HTTP 5xx hoặc gateway error | Retry có giới hạn, theo dõi provider health |
| Authentication/config | HTTP 401/403, token hết hạn, sender bị disable | Không retry dày; báo owner sửa credential/config |
| Invalid destination | Email sai định dạng, webhook URL không hợp lệ, channel bị xóa | Permanent failure hoặc quarantine theo policy |
| Payload/schema | Provider từ chối field, payload quá lớn hoặc template sai | Không retry cùng payload; sửa producer/template |
| Policy/quota hard limit | Hết monthly quota hoặc channel bị khóa | Escalate, đổi channel dự phòng nếu được phê duyệt |
| Internal worker error | Exception, serialization error, process crash | Retry an toàn nếu message còn nguyên; phát cảnh báo worker |

Không phân loại chỉ dựa trên HTTP status. Provider có thể dùng mã lỗi riêng trong response body hoặc header; cùng một status code có thể mang ý nghĩa khác nhau theo API. Provider adapter cần chuyển response thành error class nội bộ có tài liệu và test.

Không ghi toàn bộ payload/response vào log nếu chứa địa chỉ email, số điện thoại, token hoặc nội dung cảnh báo nhạy cảm. Lưu mã lỗi, provider request ID và thông tin đã được redaction.

## 6. Thiết kế retry có giới hạn

Retry giúp vượt qua lỗi tạm thời nhưng có thể khuếch đại sự cố. Khi provider chậm, retry đồng loạt làm tăng request rate, queue và áp lực lên provider. Một policy nên quy định error class được retry, số attempt tối đa, tổng thời gian retry, backoff, jitter, cách xử lý Retry-After, message expiry/deadline, điều kiện chuyển DLQ/fallback và cách tránh gửi trùng.

Ví dụ exponential backoff có jitter:

~~~text
base_delay = 2 seconds
max_delay = 5 minutes
delay_n = min(max_delay, base_delay × 2^(attempt - 1))
scheduled_delay = random(0, delay_n)
~~~

Các con số chỉ minh họa. Với provider trả Retry-After, client nên tôn trọng thời điểm đó nếu nằm trong policy và deadline. Jitter giúp nhiều worker không cùng retry ở một thời điểm sau outage.

Không retry vô hạn. Retry budget giới hạn số lần thử hoặc tổng thời gian retry trên mỗi message/receiver. Khi hết budget, đưa message vào DLQ hoặc đánh dấu permanent failure để owner điều tra. Một message đã quá hạn có thể không còn giá trị gửi, ví dụ page về incident đã resolved; cần áp dụng expiry policy theo loại notification.

## 7. Giới hạn nhà cung cấp: rate, concurrency và quota

Provider có thể giới hạn theo nhiều chiều khác nhau: request per second/minute, concurrent requests, số message/email/SMS trong ngày hoặc tháng, số recipient mỗi request, payload size, quota theo account/sender/API key/tenant và burst limit.

Không giả định rate limit giống nhau giữa các endpoint hoặc giữa các gói dịch vụ. Cần lưu quota chính thức, phạm vi áp dụng, cửa sổ reset, cách provider báo throttling và đầu mối yêu cầu tăng limit.

Giới hạn nội bộ nên thấp hơn hoặc bằng capacity provider đã xác nhận, có safety margin cho traffic burst và retry. Ví dụ nếu provider cho phép 100 request/giây, hệ thống có thể đặt token bucket ở 70–80 request/giây tùy nhu cầu và mức dự phòng. Đây chỉ là ví dụ; cần tính cả retry, health checks, các ứng dụng khác dùng chung credential và giới hạn theo account.

Rate limit kiểm soát tốc độ trung bình/burst; concurrency limit kiểm soát số request đang chạy. Một worker có latency cao có thể tạo concurrency lớn dù request rate không cao. Cần giới hạn cả hai nếu provider hoặc client connection pool yêu cầu.

## 8. Tôn trọng HTTP 429 và Retry-After

HTTP 429 thường biểu thị client gửi quá nhiều request theo quota/rate policy. Provider có thể trả Retry-After dưới dạng số giây hoặc HTTP date. Adapter cần parse đúng định dạng, xử lý clock skew và không retry sớm hơn thời điểm provider yêu cầu.

Khi nhận 429:

1. Ghi nhận provider, endpoint, account/credential scope và response metadata an toàn.
2. Đọc Retry-After hoặc quota reset header nếu có.
3. Giảm tốc độ gửi theo token bucket hoặc adaptive limiter.
4. Dãn retry có jitter và tôn trọng message deadline.
5. Theo dõi tỷ lệ 429, queue age và net drain rate.
6. Kiểm tra traffic từ các producer khác đang dùng chung quota.
7. Nếu throttling kéo dài, báo owner/provider support và xem fallback đã được phê duyệt.

Không retry ngay tất cả message bị 429. Điều đó tạo vòng lặp throttling. Cũng không coi mọi 429 là quota hết vĩnh viễn; có thể quota theo phút sẽ reset. Phân biệt throttling tạm thời với account quota exhausted bằng response code, header và tài liệu provider.

## 9. Circuit breaker và giới hạn concurrency

Circuit breaker ngăn hệ thống liên tục gọi một provider đang lỗi. Các trạng thái thường gồm:

- **Closed:** request được gửi bình thường, lỗi được theo dõi.
- **Open:** tạm ngừng gửi request tới provider hoặc route cụ thể.
- **Half-open:** cho phép một lượng probe/request giới hạn để kiểm tra phục hồi.

Circuit breaker nên được cấu hình theo provider endpoint hoặc credential scope phù hợp. Nếu chỉ một endpoint bị lỗi, không nhất thiết mở circuit cho mọi dịch vụ của provider. Khi circuit open, message cần tiếp tục được giữ bền vững, được retry theo lịch hoặc chuyển sang fallback channel đã phê duyệt.

Concurrency limiter giới hạn số request in-flight. Có thể dùng semaphore hoặc worker pool theo provider. Khi latency tăng, giới hạn concurrency ngăn worker tạo quá nhiều socket/request đang chờ. Theo dõi in-flight count, queue wait, provider latency và timeout để hiệu chỉnh.

Không để circuit breaker biến thành nơi âm thầm bỏ thông báo. Mỗi message phải có trạng thái rõ: queued, retry scheduled, fallback, expired hoặc DLQ. Alert cần cho biết circuit đang mở bao lâu và số notification bị trì hoãn.

## 10. Dead-letter queue và xử lý message không thể gửi

Dead-letter queue (DLQ) lưu notification đã hết retry budget, quá hạn hoặc gặp lỗi permanent. DLQ giúp giữ lại bằng chứng và cho phép xử lý có kiểm soát thay vì mất message.

Một DLQ record nên có notification ID và event fingerprint/generation, receiver/channel/provider, thời điểm enqueue và attempt gần nhất, thời điểm chuyển DLQ, error class, provider status/code, request ID an toàn, attempt count, retry history đã redaction, expiry/deadline và lý do không thể gửi.

DLQ cần retention, access control và quy trình replay. Replay chỉ thực hiện khi thông báo vẫn còn giá trị, lỗi đã được khắc phục và người vận hành hiểu nguy cơ gửi trùng hoặc gửi notification lỗi thời. Không replay hàng loạt DLQ ngay sau khi provider phục hồi; cần rate limit và ưu tiên theo severity/age.

DLQ depth tăng liên tục là tín hiệu cần cảnh báo. Một DLQ rỗng không chứng minh pipeline khỏe nếu message bị drop trước khi enqueue hoặc worker không ghi nhận failure. Theo dõi cả enqueue failures, dropped messages và queue storage errors.

## 11. Idempotency và tránh gửi trùng

Queue thường đảm bảo message được giao ít nhất một lần thay vì đúng một lần tuyệt đối. Worker có thể gửi thành công tới provider rồi crash trước khi ghi trạng thái delivered; khi message được giao lại, provider có thể nhận cùng notification lần thứ hai.

Để giảm duplicate:

- Tạo notification ID ổn định theo event, receiver và generation.
- Dùng idempotency key nếu provider API hỗ trợ.
- Lưu attempt state và provider message ID bền vững.
- Thiết kế worker xử lý lại an toàn.
- Phân biệt retry cùng event với event mới có cùng alert fingerprint.
- Dùng deduplication window phù hợp nhưng không suppress một incident tái phát thực sự.

Không dùng nội dung text làm idempotency key duy nhất; template hoặc annotation có thể thay đổi. Key nên dựa trên identity của notification và generation/state transition. Nếu provider không hỗ trợ idempotency, cần ghi rõ delivery semantics và cách người trực nhận biết thông báo có thể bị gửi lặp.

## 12. Ưu tiên notification theo mức độ quan trọng

Khi provider hoặc worker bị giới hạn, không phải mọi notification đều có giá trị như nhau. Một page critical cần được gửi nhanh hơn một thông báo tổng hợp hằng ngày hoặc một warning không khẩn cấp.

Có thể chia queue thành các lane:

| Lane | Nội dung | Chính sách |
| --- | --- | --- |
| Critical paging | Alert cần người trực phản ứng ngay | Worker/concurrency dự phòng, deadline ngắn, fallback đã kiểm thử |
| High priority | Sự cố ảnh hưởng đáng kể nhưng chưa cần page ngay | Ưu tiên sau critical, retry có kiểm soát |
| Normal | Warning và notification vận hành thông thường | Xử lý theo throughput còn lại |
| Bulk/digest | Summary, report hoặc notification không khẩn cấp | Có thể trì hoãn hoặc gộp khi provider bị giới hạn |

Một queue chung không có priority control có thể bị bulk notification chiếm hết capacity. Ngược lại, nếu critical lane luôn chiếm mọi worker, lane thường có thể starvation. Hãy dành capacity tối thiểu cho từng lane, giới hạn burst và theo dõi queue age riêng.

Không tăng severity chỉ để notification được ưu tiên. Severity phải phản ánh tác động dịch vụ; delivery priority là quyết định của pipeline dựa trên severity, channel và deadline.

## 13. Delivery SLI và mục tiêu dịch vụ

Delivery SLI cần đo được kết quả mà hệ thống cam kết. Một số định nghĩa hữu ích:

- Acceptance success ratio: số notification được provider chấp nhận chia cho số notification hợp lệ đến hạn phải gửi trong cùng cohort.
- First-attempt success ratio: tỷ lệ notification được chấp nhận ngay lần thử đầu.
- Delivery latency: thời gian từ enqueue hoặc notification intent tới provider acceptance/receipt.
- Queue freshness: tỷ lệ notification được attempt trong thời hạn mục tiêu.
- Permanent failure ratio: tỷ lệ notification kết thúc với lỗi không thể retry.
- DLQ ratio: tỷ lệ notification bị đưa vào dead-letter queue.
- Provider throttling ratio: tỷ lệ attempt bị provider throttling.

Mẫu số cần được định nghĩa rõ. Không tính notification đã expired/cancelled theo chính sách vào denominator như một delivery failure nếu chúng không còn phải gửi; nhưng phải theo dõi expired count riêng để phát hiện expiry policy quá chặt hoặc backlog kéo dài.

Ví dụ SLI acceptance:

~~~text
acceptance_success_ratio = accepted_notifications / eligible_notifications_due
delivery_latency = provider_accepted_timestamp - notification_enqueued_timestamp
~~~

Một mục tiêu minh họa có thể là 99% critical notifications được provider chấp nhận trong 30 giây và 99,9% trong 2 phút. Các giá trị thực tế phải được thống nhất với on-call process và khả năng provider. Email digest có thể có mục tiêu tính bằng phút hoặc giờ; SMS/page critical cần mục tiêu ngắn hơn.

Provider acceptance không đồng nghĩa con người đã đọc hoặc ACK. Nếu mục tiêu là human acknowledgement, cần lấy receipt/ack từ hệ thống paging riêng và đo một SLI khác.

## 14. Metric schema cho queue và delivery

Một delivery worker có thể xuất các metric chuẩn hóa:

| Metric | Loại gợi ý | Ý nghĩa |
| --- | --- | --- |
| notification_queue_depth | Gauge | Số notification đang chờ theo queue/lane/provider |
| notification_queue_oldest_age_seconds | Gauge | Tuổi message cũ nhất |
| notification_enqueue_total | Counter | Tổng notification được enqueue |
| notification_delivery_eligible_total | Counter | Tổng notification hợp lệ đến hạn cần gửi theo policy |
| notification_delivery_attempts_total | Counter | Tổng attempt theo kết quả/error class |
| notification_delivery_accepted_total | Counter | Tổng notification được provider chấp nhận |
| notification_delivery_latency_seconds | Histogram | Thời gian từ enqueue tới accepted |
| notification_delivery_attempt_duration_seconds | Histogram | Thời gian một lần gọi provider |
| notification_inflight | Gauge | Số attempt đang chạy |
| notification_retry_scheduled | Gauge | Số message chờ retry |
| notification_dead_letter_total | Counter | Tổng message chuyển DLQ |
| notification_provider_throttled_total | Counter | Số attempt bị 429/throttling |
| notification_provider_quota_remaining | Gauge | Quota còn lại nếu provider cung cấp |
| notification_worker_up | Gauge | Worker/consumer có hoạt động |
| notification_queue_publish_errors_total | Counter | Lỗi ghi message vào queue |

Label hữu hạn nên gồm provider, channel, environment, region, queue, priority, result và error_class. Không đưa notification ID, email, phone number, alert fingerprint, message body, provider request ID hoặc destination URL đầy đủ vào metric labels. Các giá trị định danh từng attempt nằm trong log/tracing đã bảo vệ.

Giữ error_class là danh mục hữu hạn, ví dụ network_timeout, throttled, auth, invalid_destination, provider_5xx và internal_error. Không dùng raw exception message làm label.

## 15. Đo tỷ lệ thất bại theo provider và nguyên nhân

Một tỷ lệ lỗi tổng hợp có thể che việc một provider đang lỗi hoàn toàn trong khi provider khác khỏe. Hãy phân tích theo provider, channel, region và error class.

Ví dụ PromQL tính tỷ lệ attempt thất bại trong 5 phút:

~~~promql
sum by (provider, channel, error_class) (
  rate(notification_delivery_attempts_total{result="failure"}[5m])
)
/
on (provider, channel) group_left(error_class)
clamp_min(
  sum by (provider, channel) (
    rate(notification_delivery_attempts_total[5m])
  ),
  1e-9
)
~~~

Biểu thức dùng vector matching on(provider, channel) group_left(error_class) vì numerator có thêm chiều error_class còn denominator được tổng hợp theo provider và channel. clamp_min chỉ tránh chia cho zero; không được diễn giải tỷ lệ khi không có traffic là khỏe. Cần có alert riêng cho no attempts, worker down hoặc queue backlog.

Với provider throttling:

~~~promql
sum by (provider, channel) (
  rate(notification_provider_throttled_total[5m])
)
~~~

Theo dõi cả tỷ lệ và số lượng tuyệt đối. Một provider nhỏ có thể có tỷ lệ lỗi 100% từ một attempt; một provider lớn có tỷ lệ 1% nhưng hàng nghìn notification bị ảnh hưởng. Severity cần kết hợp tỷ lệ, volume, priority và queue age.

## 16. Cảnh báo queue backlog và message quá cũ

Queue depth cao là một tín hiệu hữu ích nhưng cần kết hợp tuổi message và tốc độ xả. Ví dụ:

~~~yaml
groups:
  - name: notification-delivery
    rules:
      - alert: NotificationQueueBacklogHigh
        expr: notification_queue_depth{priority="critical"} > 500
        for: 2m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Critical notification queue đang tích tụ"
          description: "Kiểm tra enqueue rate, delivery throughput, worker và provider limits."

      - alert: NotificationOldestMessageTooOld
        expr: notification_queue_oldest_age_seconds{priority="critical"} > 30
        for: 1m
        labels:
          severity: critical
          team: on-call-platform
        annotations:
          summary: "Critical notification đang chờ gửi quá lâu"
          description: "Kiểm tra queue consumer, provider throttling và fallback channel."

      - alert: NotificationWorkerUnavailable
        expr: notification_worker_up == 0
        for: 1m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Notification worker không hoạt động"
~~~

Các ngưỡng là ví dụ. Queue depth cần được hiệu chỉnh theo throughput, số partition và priority lane. Oldest age cần dựa trên delivery objective của channel; 30 giây có thể quá dài với critical paging nhưng quá ngắn với digest.

Metric oldest age có thể được tính từ timestamp enqueue nhỏ nhất của message chưa hoàn tất. Nếu queue backend không cung cấp metric này, worker hoặc queue exporter cần đo trực tiếp. Đừng thay bằng age trung bình vì một message cũ bị kẹt có thể bị nhiều message mới làm loãng.

## 17. Cảnh báo tỷ lệ lỗi và provider throttling

Ví dụ alert khi tỷ lệ attempt failure tăng:

~~~yaml
groups:
  - name: notification-provider-health
    rules:
      - alert: NotificationProviderFailureRateHigh
        expr: |
          (
            sum by (provider, channel) (
              rate(notification_delivery_attempts_total{result="failure"}[5m])
            )
            /
            clamp_min(
              sum by (provider, channel) (
                rate(notification_delivery_attempts_total[5m])
              ),
              1e-9
            )
          ) > 0.10
        for: 5m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Tỷ lệ gửi notification thất bại cao"
          description: "Kiểm tra provider, error class, queue age và retry backlog."

      - alert: NotificationProviderThrottling
        expr: |
          sum by (provider, channel) (
            rate(notification_provider_throttled_total[5m])
          ) > 1
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Provider đang throttling notification"
          description: "Kiểm tra Retry-After, quota, rate limiter và các producer dùng chung account."
~~~

Không dùng một ngưỡng failure rate chung cho tất cả channel. Với critical page, một số lần thất bại liên tiếp có thể cần page ngay; với email digest, có thể chấp nhận retry trong một khoảng dài hơn. Đặt minimum attempt volume để tránh alert do mẫu quá nhỏ, nhưng không để điều kiện volume che trường hợp critical lane có một notification duy nhất bị kẹt.

Alert về provider failure nên route tới owner của delivery platform. Khi một provider bên ngoài có sự cố, thông báo có thể cần được chuyển qua channel dự phòng, nhưng chỉ khi fallback đã được kiểm thử và không tạo vòng lặp gửi trùng.

## 18. Phát hiện quota sắp cạn

Nếu provider cung cấp quota remaining hoặc usage/reset metadata, thu thập nó như một tín hiệu capacity. Ví dụ: messages sent today/month, quota remaining, reset timestamp, rate limit window, burst tokens, số request bị throttling và sender/account status.

Không phải provider nào cũng cung cấp quota API hoặc usage metric gần thời gian thực. Khi thiếu nguồn chính thức, có thể duy trì bộ đếm nội bộ từ response/receipt nhưng cần ghi rõ đó là ước lượng và có thể lệch với provider.

Một alert quota cần tính tốc độ tiêu thụ và thời gian tới reset:

~~~text
estimated_time_to_quota_exhaustion = quota_remaining / average_consumption_rate
~~~

Nếu thời gian cạn dự kiến ngắn hơn thời gian cần để xin tăng quota hoặc chuyển channel, hãy cảnh báo sớm. Phải tính burst, retry và các producer khác dùng chung account. Không gửi alert mỗi lần quota giảm một đơn vị; dùng threshold, forecast và hysteresis để tránh notification storm.

## 19. Không để delivery monitoring phụ thuộc cùng một đường gửi

Nếu notification pipeline gặp sự cố, cảnh báo về chính pipeline đó có thể cũng không gửi được qua cùng provider. Đây là failure of the monitor notification path.

Các biện pháp:

- Có watchdog độc lập kiểm tra queue/worker/provider và gửi heartbeat qua một kênh khác.
- Dùng ít nhất một destination dự phòng đã được kiểm thử cho critical delivery failure.
- Giám sát queue và worker bằng metric local hoặc backend độc lập khi remote write hỏng.
- Có dashboard và runbook truy cập được khi notification provider không khả dụng.
- Kiểm tra định kỳ đường gửi dự phòng và quyền truy cập của người trực.

Không dùng một provider SMS duy nhất để cảnh báo rằng chính SMS provider đang down. Kênh dự phòng có thể là paging provider khác, voice, incident bridge hoặc cơ chế vận hành đã thống nhất. Chỉ bật fallback khi có policy để tránh gửi đồng thời nhiều bản tin không kiểm soát.

## 20. Grouping và batch mà không làm chậm critical notification

Grouping giúp giảm số lần gọi provider khi nhiều alert cùng firing. Batch có thể giảm overhead API hoặc phí theo message. Tuy nhiên, grouping quá rộng có thể làm một notification lớn chờ đủ cửa sổ group, che mất alert quan trọng hoặc vượt payload size.

Thiết kế nên:

- Group theo service, environment, region và incident/root cause phù hợp.
- Dành lane riêng cho critical page để không chờ batch/digest.
- Giới hạn group wait và batch size theo delivery objective.
- Tách receiver/provider có quota riêng.
- Theo dõi số alert trong một notification và kích thước payload.
- Bảo đảm notification chứa link tới danh sách alert/incident đầy đủ.

Grouping là tối ưu số notification, không phải lý do bỏ qua queue age hoặc delivery failure. Nếu một batch thất bại, phải biết những alert nào nằm trong batch và có được retry/replay an toàn không.

## 21. Fallback channel và chuyển hướng có kiểm soát

Fallback giúp critical notification vẫn có đường đi khi provider chính lỗi. Nhưng fallback cũng có quota, latency, chi phí và failure mode riêng.

Trước khi bật fallback, xác định:

1. Lỗi nào kích hoạt fallback: provider outage, auth failure, throttling kéo dài hay queue age vượt deadline.
2. Notification nào đủ quan trọng để chuyển: critical page, high priority hay mọi notification.
3. Provider dự phòng có capacity, credential và destination đã được kiểm tra không.
4. Idempotency/deduplication hoạt động ra sao giữa hai provider.
5. Điều kiện dừng fallback khi provider chính phục hồi.
6. Cách ghi lại kênh đã gửi và trạng thái của từng attempt.

Không tự động gửi mọi retry qua tất cả provider. Điều đó có thể nhân đôi tin nhắn, vượt quota dự phòng và làm người trực nhận quá nhiều bản sao. Dùng state machine rõ ràng để chỉ chọn một đường chính tại một thời điểm, trừ khi policy cố ý yêu cầu multi-channel paging.

## 22. Runbook khi queue hoặc provider có vấn đề

Khi nhận alert delivery, người trực có thể làm theo thứ tự:

1. Xác định queue, priority, provider, channel, environment và thời điểm bắt đầu.
2. Kiểm tra queue depth, oldest age, enqueue rate, delivery throughput và retry backlog.
3. Xem failure ratio theo provider/error class; xác định network, 429, 5xx, auth, payload hay quota.
4. Kiểm tra worker health, in-flight count, consumer lag, partition assignment và queue storage.
5. Đọc Retry-After/quota reset và so sánh với limiter/concurrency hiện tại.
6. Xác định notification critical nào đang bị trì hoãn; kiểm tra fallback theo policy.
7. Giảm enqueue không cần thiết bằng grouping/digest hoặc tạm dừng bulk lane đã được phê duyệt.
8. Điều chỉnh worker/concurrency chỉ trong capacity provider và queue đã xác nhận.
9. Xử lý DLQ theo owner; chỉ replay sau khi xác minh message còn hiệu lực và không gửi trùng.
10. Theo dõi queue age giảm, delivery SLI phục hồi và provider error ổn định trước khi đóng incident.

Không xóa queue để làm dashboard về zero. Không bỏ qua DLQ hoặc expired count. Không tăng retry vô hạn hoặc chuyển toàn bộ traffic sang fallback khi chưa xác minh quota của đường dự phòng.

## 23. Kiểm thử delivery pipeline và provider limits

Trước khi bật paging production, hãy kiểm thử các tình huống trong sandbox hoặc bằng fault injection có kiểm soát:

| Tình huống | Kết quả mong đợi | Tín hiệu cần xác nhận |
| --- | --- | --- |
| Provider chấp nhận request | Message chuyển accepted và queue giảm | Delivery counter, latency và provider message ID |
| Provider trả HTTP 429 cùng Retry-After | Worker giảm tốc và retry sau thời điểm cho phép | Throttled counter, retry backlog, không retry storm |
| Provider trả HTTP 503 tạm thời | Retry có backoff và jitter | Attempt count, queue age và eventual success |
| Credential hết hạn, provider trả 401/403 | Không retry dày; alert owner cấu hình | Auth error class và notification route |
| Destination không hợp lệ | Permanent failure hoặc DLQ theo policy | DLQ count, reason và owner |
| Worker crash sau khi provider đã nhận | Message được giao lại nhưng không gửi trùng nếu idempotency được hỗ trợ | Attempt history và provider receipt |
| Provider latency tăng | In-flight/concurrency được giới hạn | Attempt duration, queue wait và circuit state |
| Queue consumer dừng | Queue age tăng và worker alert phát | Consumer health, oldest age, backlog |
| Quota ngày gần cạn | Warning trước khi hard limit bị chạm | Quota remaining, consumption rate và forecast |
| DLQ tăng | Alert phát, message được giữ để điều tra | DLQ depth, error class và retention |
| Provider chính outage | Fallback chỉ gửi notification đủ priority | Fallback attempt, dedupe và quota dự phòng |
| Provider phục hồi | Retry backlog được xả có kiểm soát | Net drain rate và delivery SLI |
| Queue storage lỗi | Enqueue failure được phát hiện qua tín hiệu độc lập | Publish errors, queue backend health |

Kiểm thử cả đường gửi và đường cảnh báo về delivery. Một test chỉ xác nhận worker trả HTTP 2xx chưa đủ; cần xác nhận message state, receipt nếu có, metric cập nhật, alert rule được đánh giá và notification tới đúng người nhận.

## 24. Ví dụ tổng hợp: provider throttling trong giờ cao điểm

Một nền tảng nhận nhiều alert cùng lúc sau sự cố regional. Notification queue tăng từ 500 lên 18.000 message. Provider paging trả 429 và Retry-After 60 giây. Worker trước đây retry sau 2 giây, khiến số request tăng và queue tiếp tục phình to.

Đội trực thực hiện:

1. Xác nhận queue depth, oldest age, enqueue rate và delivery throughput theo priority.
2. Phân tích 429 theo provider/account và phát hiện nhiều producer dùng chung quota.
3. Cập nhật limiter để tôn trọng Retry-After, giảm concurrency và áp dụng jitter.
4. Giữ capacity cho critical lane; tạm trì hoãn digest/bulk theo policy.
5. Kiểm tra fallback provider có quota dự phòng và không dùng chung giới hạn account.
6. Theo dõi retry backlog, DLQ và notification expiry; không replay message đã lỗi thời.
7. Khi provider reset quota, tăng throughput dần và theo dõi net drain rate.
8. Xác nhận oldest critical message age trở lại mục tiêu, delivery SLI phục hồi và không có duplicate page.

Nguyên nhân không chỉ là queue lớn mà là retry policy không tôn trọng provider limit. Scale thêm worker trước khi sửa limiter sẽ làm throttling nghiêm trọng hơn.

## 25. Nguyên tắc cần ghi nhớ

- Phân biệt alert firing, notification intent, queue accepted, provider accepted, destination delivered và human acknowledged.
- Theo dõi queue depth cùng oldest age, enqueue rate, delivery throughput, retry backlog và DLQ.
- Phân loại lỗi tạm thời, permanent, authentication, payload, quota và lỗi nội bộ.
- Retry phải có budget, exponential backoff, jitter, deadline và expiry policy.
- Tôn trọng HTTP 429, Retry-After, quota reset, rate limit và concurrency limit của provider.
- Dùng circuit breaker, limiter và DLQ để bảo vệ provider cũng như giữ lại message không thể gửi.
- Thiết kế idempotency để giảm duplicate khi worker crash hoặc message được giao lại.
- Định nghĩa delivery SLI riêng cho từng channel và priority; provider acceptance không đồng nghĩa human ACK.
- Dùng priority lane và fallback đã kiểm thử; không để bulk traffic chiếm capacity của critical paging.
- Giám sát delivery pipeline qua một đường độc lập để có thể phát hiện chính hệ thống gửi cảnh báo đang hỏng.
- Kiểm thử 429, 5xx, auth failure, worker crash, DLQ, quota exhaustion và provider recovery trước khi dựa vào pipeline trong incident thật.
