# Xử lý hàng đợi thông báo và thông báo tồn đọng sau phục hồi

Khi một sự cố lớn xảy ra, hệ thống cảnh báo có thể tạo ra hàng nghìn alert và notification trong thời gian ngắn. Notification gateway, worker gửi chat, email hoặc nền tảng on-call có thể bị chậm, bị giới hạn tốc độ hoặc mất kết nối với nhà cung cấp. Trong lúc dịch vụ được khôi phục, các alert mới có thể đã resolved nhưng notification cũ vẫn nằm trong hàng đợi. Nếu worker gửi tất cả theo thứ tự cũ mà không kiểm tra độ mới và trạng thái hiện tại, người trực sẽ tiếp tục nhận một loạt thông báo lỗi đã hết hiệu lực.

Với DEVOPS_ALERTING_STRATEGY, phục hồi dịch vụ và phục hồi đường truyền notification là hai việc cần quan sát riêng. Hệ thống phải bảo đảm cảnh báo quan trọng đang còn hiệu lực được gửi tới đúng người, đồng thời xử lý thông báo tồn đọng theo chính sách rõ ràng. Drain queue quá nhanh có thể gây notification storm thứ hai, làm quá tải provider hoặc đánh thức đội trực bằng dữ liệu cũ. Drain quá chậm lại kéo dài thời gian người trực không nhận được cảnh báo mới.

Bài học thuộc chương **Bão cảnh báo**, tập trung quản lý backlog trong và sau sự cố. Sau bài học này, bạn có thể:

- Mô tả vòng đời notification từ alert source tới provider và người nhận.
- Phân biệt queue depth, queue age, delivery latency và backlog của thông báo đã resolved.
- Ước tính thời gian drain và xác định tốc độ gửi an toàn.
- Phân loại thông báo còn hiệu lực, thông báo cũ, duplicate và thông báo không thể gửi.
- Dùng deduplication, idempotency, retry, backoff và dead-letter queue đúng cách.
- Ưu tiên notification theo severity, freshness và tác động.
- Ngăn backlog cũ tạo ra một đợt notification storm sau phục hồi.
- Theo dõi tình trạng queue và provider bằng alert có thể hành động.
- Thực hiện runbook drain, replay, expire và xác nhận phục hồi.

## 1. Vòng đời của notification và nơi backlog hình thành

Một alert firing không đồng nghĩa notification đã tới thiết bị của người trực. Trong một kiến trúc phổ biến, dữ liệu đi qua nhiều thành phần:

    Metric / log / event
            |
            v
      Alert rule engine
            |
            v
       Alertmanager
    (group / deduplicate /
       route / inhibit)
            |
            v
    Notification gateway
       or message queue
            |
            v
       Delivery workers
            |
            v
    Chat / email / pager API
            |
            v
       On-call recipient

Alertmanager có thể quản lý group và retry notification theo cơ chế của nó; một notification gateway hoặc queue bên ngoài có thể tiếp tục lưu và giao sự kiện. Không phải triển khai nào cũng có một queue riêng. Cần xác định chính xác backlog nằm ở Alertmanager, gateway, broker, worker hay provider trước khi thao tác.

Backlog thường xuất hiện khi tốc độ notification đến lớn hơn tốc độ xử lý, worker ngừng hoạt động, provider rate limit, network lỗi hoặc credential hết hạn. Backlog cũng có thể tăng khi retry liên tục giữ lại message lỗi.

Phân biệt các loại dữ liệu:

- **Alert state:** trạng thái hiện tại của điều kiện cảnh báo, ví dụ firing hoặc resolved.
- **Notification event:** sự kiện thông báo được tạo tại một thời điểm.
- **Queue message:** bản ghi chờ xử lý, có enqueue time và delivery metadata.
- **Delivery attempt:** một lần worker gọi provider.
- **Provider acknowledgement:** xác nhận từ provider; chưa chắc người nhận đã đọc.
- **Recipient acknowledgement:** xác nhận của người trực trên nền tảng on-call nếu có.

Một message đã được provider chấp nhận không đồng nghĩa incident đã được acknowledge. Tương tự, alert đã resolved không tự động xóa một notification đã nằm trong queue, trừ khi hệ thống có cơ chế coalesce hoặc revalidation phù hợp.

## 2. Phân biệt queue depth, queue age và delivery latency

Queue depth là số message đang chờ. Đây là tín hiệu dễ nhìn nhưng không đủ để đánh giá mức nguy hiểm. Một queue có 10.000 message mới tạo trong vài giây khác với queue có 200 message đã chờ 40 phút.

Các tín hiệu cần theo dõi:

| Tín hiệu | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Queue depth | Số message đang chờ | Backlog có đang tăng không? |
| Oldest message age | Tuổi của message cũ nhất chưa xử lý | Thông báo quan trọng đã chờ bao lâu? |
| Enqueue rate | Tốc độ message đi vào queue | Nguồn phát đang tạo bao nhiêu notification? |
| Dequeue/delivery rate | Tốc độ worker xử lý hoặc gửi | Năng lực xử lý hiện tại là bao nhiêu? |
| Delivery latency | Thời gian từ enqueue tới provider acknowledgement | Notification có đến đúng thời hạn không? |
| Retry rate | Tỷ lệ lần gửi lại | Provider hoặc network có đang lỗi không? |
| DLQ depth | Số message chuyển vào dead-letter queue | Có loại lỗi không thể tự phục hồi không? |
| Expired/stale count | Số message hết hạn hoặc đã cũ | Bao nhiêu notification không còn hữu ích? |

Queue depth có thể giảm vì worker gửi thành công, nhưng cũng có thể giảm vì message bị drop hoặc chuyển vào DLQ. Vì vậy, luôn đối chiếu depth với success count, failure count, expired count và DLQ depth.

Oldest message age thường là chỉ số gần với trải nghiệm người nhận hơn queue depth. Một queue nhỏ nhưng message P1 đã chờ quá thời hạn vẫn cần cảnh báo.
## 3. Đo tốc độ đến, tốc độ xử lý và thời gian drain

Để biết queue có thể tự phục hồi hay không, so sánh tốc độ message đến với tốc độ xử lý thành công.

Gọi:

- λ (lambda): tốc độ message mới đến queue, tính bằng message/giây.
- μ (mu): tốc độ message được xử lý thành công, tính bằng message/giây.
- B: số message đang tồn đọng.
- T: thời gian drain ước tính.

Nếu μ lớn hơn λ và các tốc độ tương đối ổn định, queue có thể giảm với tốc độ ròng μ − λ. Thời gian drain gần đúng:

    T ≈ B / (μ - λ), khi μ > λ

Nếu nguồn đã dừng phát message mới, λ gần bằng 0 và:

    T ≈ B / μ

Ví dụ queue có 12.000 message, worker gửi thành công 80 message/giây và nguồn vẫn tạo 20 message/giây. Tốc độ giảm ròng là 60 message/giây, nên thời gian drain lý thuyết khoảng 200 giây. Nếu μ chỉ bằng hoặc nhỏ hơn λ, backlog không giảm; cần giảm nguồn tạo notification, tăng năng lực worker an toàn hoặc xử lý nguyên nhân provider đang giới hạn.

Đây là ước tính, không phải cam kết. Retry, rate limit, message có payload khác nhau, partition skew và worker restart làm tốc độ thực tế thay đổi. Tính riêng theo queue hoặc priority lane nếu chúng có năng lực xử lý khác nhau.

### Không nhầm dequeue rate với delivery success rate

Worker có thể lấy message ra khỏi queue rồi chuyển sang retry hoặc DLQ. Nếu dashboard chỉ đo dequeue, đội có thể tưởng backlog đã được xử lý dù notification chưa được giao. Hãy đo ít nhất:

- Messages accepted/enqueued.
- Delivery attempts.
- Provider accepted/success.
- Retry scheduled.
- Dead-lettered.
- Expired or suppressed by policy.

Khi tính μ để ước lượng drain hữu ích, dùng tốc độ xử lý cuối cùng theo chính sách, không dùng số message vừa được worker đọc khỏi broker.

## 4. Xác định message nào còn hữu ích sau phục hồi

Không phải mọi notification tồn đọng đều nên gửi lại. Cần đánh giá trạng thái hiện tại của alert, tuổi message và mục đích thông báo.

Có thể chia message thành các nhóm:

| Nhóm | Ví dụ | Hành động gợi ý |
|---|---|---|
| Còn hiệu lực và khẩn cấp | P1 vẫn firing, chưa acknowledge | Ưu tiên gửi ngay theo giới hạn an toàn |
| Còn hiệu lực nhưng đã có bản mới hơn | Alert firing lặp lại, cùng dedup key | Gộp hoặc chỉ gửi trạng thái mới nhất |
| Đã resolved trước khi gửi | Alert hết firing khi message còn nằm trong queue | Gửi một bản tóm tắt resolved nếu cần audit; bỏ bản firing cũ theo policy |
| Thông báo cập nhật cũ | Nhắc lại cùng incident, không có thông tin mới | Coalesce hoặc expire |
| Không còn hợp lệ | Receiver đã bị xóa, route thay đổi, incident đóng | Revalidate; chuyển xử lý hoặc expire có ghi nhận |
| Không thể gửi sau nhiều lần thử | Credential sai hoặc payload không hợp lệ | Chuyển DLQ và tạo cảnh báo vận hành |

Một message cần mang đủ metadata để quyết định: alert fingerprint hoặc dedup key, service, severity, event status, event timestamp, enqueue timestamp, incident/reference ID, receiver, attempt count và expiry time.

### Freshness và TTL

TTL (time to live) xác định thời gian tối đa message còn được phép giao theo chính sách. Không có một TTL chung cho mọi notification:

- Page P1 đang firing có thể vẫn cần gửi dù đã chờ lâu, nhưng phải kiểm tra alert còn firing và người trực chưa nhận.
- Thông báo thay đổi trạng thái có thể cần giữ để tạo audit trail.
- Một nhắc lại định kỳ đã cũ thường không còn giá trị.
- Một alert đã resolved trước khi gửi có thể không nên gửi như thể sự cố vẫn đang diễn ra.

TTL nên gắn với loại message, severity và mục đích. Khi hết TTL, ghi lại số lượng, lý do và loại message đã expire. Không âm thầm xóa message khiến đội không biết có khoảng thời gian mất khả năng thông báo.

## 5. Kiểm tra trạng thái hiện tại trước khi replay

Sau khi queue bị nghẽn, trạng thái alert có thể đã thay đổi. Replay toàn bộ message theo thứ tự cũ dễ tạo thông báo sai thời điểm.

Một quy trình revalidation có thể là:

1. Đọc message và kiểm tra schema, dedup key, event time và expiry.
2. Tra trạng thái alert hoặc incident hiện tại từ nguồn sự thật phù hợp.
3. Kiểm tra message đã được provider chấp nhận trước đó chưa.
4. Kiểm tra người trực đã acknowledge hoặc incident đã đóng chưa.
5. Nếu alert vẫn firing và chưa được giao, đưa vào lane ưu tiên.
6. Nếu alert đã resolved, áp dụng policy cho resolved summary hoặc expire firing notification cũ.
7. Nếu có event mới hơn cùng dedup key, coalesce bản cũ theo quy tắc đã định.
8. Ghi lại quyết định replay, coalesce, suppress hoặc expire.

Không phải mọi queue đều có thể tra trạng thái alert trực tiếp. Nếu không có API hoặc nguồn dữ liệu đáng tin cậy, cần chính sách bảo thủ: giữ message P1/P2 để điều tra thủ công, không phát lại hàng loạt các notification cũ không phân biệt trạng thái.

### Xử lý thứ tự sự kiện

Một alert có thể phát firing lúc 10:00, cập nhật lúc 10:05 và resolved lúc 10:12. Nếu queue giao resolved trước rồi mới giao firing cũ, người trực nhận trạng thái đảo ngược.

Dùng event timestamp, sequence/version hoặc incident state để bảo đảm event mới không bị ghi đè bởi event cũ. Với một dedup key, có thể coalesce nhiều update thành trạng thái hiện tại, nhưng cần giữ audit record nếu chính sách yêu cầu.

## 6. Deduplication, coalescing và idempotency

Ba cơ chế này có liên quan nhưng không giống nhau:

- **Deduplication:** nhận diện nhiều message mô tả cùng một sự kiện hoặc alert instance để tránh gửi lặp.
- **Coalescing:** gộp nhiều update thành một thông báo tóm tắt hoặc giữ trạng thái mới nhất.
- **Idempotency:** bảo đảm xử lý lại cùng một message không tạo thêm tác động ngoài ý muốn.

Một dedup key có thể được tạo từ các trường ổn định như alert fingerprint, incident ID, receiver và notification type. Không đưa timestamp của từng lần retry vào key, nếu không mỗi lần thử sẽ thành một message khác nhau.

Ví dụ một notification key:

    service=checkout
    alertname=CheckoutHighErrorRatio
    environment=production
    region=ap-southeast-1
    receiver=checkout-oncall
    notification_type=firing

Không dùng các giá trị có cardinality cao hoặc dữ liệu cá nhân làm key nếu không cần thiết. Cần thống nhất key giữa producer và consumer để việc retry hoặc replay không tạo duplicate.

### Idempotency ở delivery worker

Một worker có thể gửi request tới provider, provider đã chấp nhận nhưng response bị mất trên đường về. Worker không biết lần gửi thành công hay thất bại và có thể retry. Nếu provider hỗ trợ idempotency key, gửi lại cùng key để tránh tạo notification thứ hai. Nếu provider không hỗ trợ, lưu delivery attempt và acknowledgement state, đồng thời chấp nhận rằng exactly-once delivery thường không thể bảo đảm qua mọi hệ thống.

Đừng tuyên bố queue gửi exactly once chỉ vì broker có chế độ exactly-once trong phạm vi nội bộ. Tác động tới provider và người nhận còn phụ thuộc API, network và cách worker ghi nhận kết quả.

### Coalesce sau phục hồi

Khi một incident tạo ra nhiều cập nhật lặp, có thể gửi một summary chứa:

- Alert hoặc incident liên quan.
- Thời điểm bắt đầu và thời điểm resolved.
- Thời lượng ảnh hưởng.
- Số notification đã gộp.
- Trạng thái hiện tại.
- Hành động hoặc runbook cần tiếp tục nếu incident chưa đóng.

Không gộp các incident khác nhau chỉ vì cùng service. Dedup key và grouping phải giữ đúng phạm vi vận hành.
## 7. Retry, exponential backoff và dead-letter queue

Retry hữu ích khi lỗi có tính tạm thời như timeout, HTTP 429 hoặc provider 5xx. Retry liên tục không có khoảng nghỉ có thể làm provider quá tải hơn và giữ worker bận với message chắc chắn không gửi được.

Một chiến lược retry thường có:

- Exponential backoff: tăng khoảng chờ sau mỗi lần thất bại.
- Jitter: thêm độ ngẫu nhiên để nhiều worker không retry cùng lúc.
- Maximum attempts hoặc maximum elapsed time.
- Phân loại lỗi transient và permanent.
- Retry budget hoặc giới hạn tổng lượng retry.
- Dead-letter queue (DLQ) cho message hết lượt thử hoặc không thể xử lý tự động.

Ví dụ lịch backoff minh họa:

    attempt 1: retry after 2 seconds
    attempt 2: retry after 4 seconds
    attempt 3: retry after 8 seconds
    attempt 4: retry after 16 seconds
    attempt 5: move to DLQ or delayed manual review

Thời gian thực tế cần có jitter, trần tối đa và phù hợp giới hạn provider. Không retry nhanh một payload bị từ chối vĩnh viễn hoặc receiver không còn tồn tại.

### Phân loại lỗi trước khi retry

| Lỗi | Hướng xử lý |
|---|---|
| Timeout, connection reset | Retry có backoff và jitter |
| HTTP 429 / rate limit | Tôn trọng Retry-After nếu có, giảm tốc độ |
| HTTP 5xx từ provider | Retry có giới hạn |
| HTTP 400 do payload sai | DLQ hoặc sửa schema; không retry vô hạn |
| HTTP 401/403 | Dừng retry dồn dập, cảnh báo credential/permission |
| Receiver không tồn tại | Revalidate routing, DLQ hoặc chuyển owner |
| Message hết TTL | Expire theo policy, ghi metric |
| Provider đã nhận nhưng response mất | Retry idempotently nếu có hỗ trợ; nếu không, kiểm tra duplicate risk |

### DLQ cần có quy trình xử lý

DLQ không phải nơi cất message vô thời hạn. Mỗi message cần có reason code, original queue, attempt count, last error, timestamps và reference tới incident hoặc alert. Đội vận hành cần:

1. Theo dõi DLQ depth và tuổi message cũ nhất.
2. Phân loại nguyên nhân theo provider, schema, credential hoặc receiver.
3. Sửa nguyên nhân trước khi replay.
4. Replay theo batch nhỏ, có rate limit và idempotency.
5. Ghi số message được khôi phục, expire hoặc loại bỏ theo policy.
6. Cảnh báo owner nếu DLQ chứa P1/P2 hoặc vượt thời hạn xử lý.

Không replay toàn bộ DLQ ngay sau khi credential được sửa. Message có thể đã cũ hoặc incident đã đóng; cần revalidate trước khi giao lại.

## 8. Ưu tiên message trong lúc drain

Khi queue có nhiều loại notification, FIFO thuần túy có thể khiến một page P1 mới phải chờ sau hàng nghìn reminder cũ. Có thể phân lane theo severity hoặc mục đích:

- Critical/P1 đang firing và chưa acknowledge.
- High/P2 đang firing.
- Cập nhật incident có thông tin mới.
- Resolved summary hoặc thông báo phục hồi.
- Reminder và notification không khẩn cấp.

Ưu tiên không nên chỉ dựa trên severity label. Kiểm tra alert còn firing không, incident có đang mở không, message có hết hạn không và người trực đã acknowledge chưa.

Một chính sách ưu tiên cần tránh starvation: nếu lane P1 liên tục nhận message, các lane khác không nên bị bỏ đói vô thời hạn. Có thể dành một phần capacity cho từng lane hoặc dùng weighted fair scheduling, tùy hệ thống.

### Không để resolved message lấn át alert đang firing

Trong giai đoạn backlog, notification resolved có thể rất nhiều vì dịch vụ vừa hồi phục. Nếu mỗi resolved event được gửi riêng, người trực nhận hàng nghìn thông báo kết thúc trong khi một alert mới lại phải chờ.

Có thể:

- Gộp resolved events theo incident, service hoặc alert group.
- Gửi summary theo batch sau khi backlog critical đã được xử lý.
- Giữ audit event ở hệ thống lưu trữ, không nhất thiết gửi từng event tới pager.
- Đặt TTL cho reminder cũ và update không còn giá trị.
- Bảo đảm alert đang firing mới được ưu tiên theo policy.

Resolved notification vẫn có giá trị để đóng vòng đời incident và giúp người trực biết dịch vụ đã hồi phục. Cần giữ thông tin đó qua summary hoặc incident timeline nếu không gửi từng message.

## 9. Rate limit và tốc độ drain an toàn

Drain queue nhanh nhất có thể không phải mục tiêu đúng. Provider có quota, chat room có giới hạn, nền tảng on-call có rate limit và người nhận có khả năng xử lý hữu hạn.

Tốc độ drain cần cân bằng:

- Provider quota và Retry-After.
- Delivery worker concurrency.
- Kết nối và timeout tới provider.
- Queue arrival rate mới.
- Severity và freshness của message.
- Số notification một người hoặc một team có thể tiếp nhận.
- Thời gian xử lý và acknowledge.
- Các giới hạn theo tenant, team, channel hoặc integration.

Một cách làm an toàn là tăng concurrency từng nấc nhỏ, quan sát success rate, 429, latency, retry rate và backlog age. Khi provider bắt đầu trả 429 hoặc lỗi tăng, giảm tốc độ thay vì tiếp tục tăng worker.

### Ví dụ điều chỉnh drain rate

Giả sử provider cho phép 60 request/giây cho integration. Đường truyền hiện ổn định ở 25 request/giây, queue arrival rate là 5 message/giây. Đội có thể bắt đầu drain ở 30–35 request/giây, theo dõi phản hồi rồi tăng dần nếu không vượt quota. Không đặt worker concurrency để tạo 60 request/giây ngay lập tức vì retry và traffic mới cũng tiêu thụ cùng quota.

Nếu mỗi notification có thể gửi tới nhiều kênh, quota phải tính theo số request thực tế tới từng provider, không chỉ số message lấy khỏi queue.

### Backpressure

Backpressure là cơ chế làm chậm producer hoặc consumer khi downstream không thể tiếp nhận an toàn. Ví dụ:

- Giới hạn tốc độ enqueue từ nguồn tạo reminder.
- Gộp notification lặp trước khi đưa vào queue.
- Tạm dừng loại message không khẩn cấp.
- Giảm worker concurrency khi provider rate limit.
- Dùng circuit breaker để ngừng gọi provider đang lỗi.
- Giữ P1/P2 trong lane riêng có capacity bảo vệ.

Không drop alert critical để làm queue xanh. Nếu phải loại bỏ message, chỉ áp dụng policy đã được phê duyệt cho loại message có thể coalesce hoặc hết hạn, đồng thời ghi metric và audit event.

## 10. Cảnh báo về sức khỏe của notification pipeline

Notification pipeline cũng cần alert cho chính nó. Nếu queue bị nghẽn mà chỉ biết thông qua người trực phàn nàn, hệ thống đã không quan sát được đường truyền cảnh báo.

Các metric ví dụ dưới đây là metric do gateway hoặc worker cung cấp, không phải metric mặc định của Prometheus:

    notification_queue_depth{queue="pager-critical"}
    notification_queue_oldest_age_seconds{queue="pager-critical"}
    notification_enqueue_total{priority="critical"}
    notification_delivery_success_total{provider="oncall"}
    notification_delivery_failure_total{provider="oncall",reason="rate_limited"}
    notification_delivery_latency_seconds{provider="oncall"}
    notification_retry_total{provider="oncall"}
    notification_dlq_depth{queue="pager-critical"}
    notification_expired_total{priority="low"}

Các metric counter nên được dùng qua rate hoặc increase khi xây alert. Gauge depth và oldest age cần được kiểm tra theo từng queue/priority.

Ví dụ alert backlog age:

    - alert: CriticalNotificationQueueTooOld
      expr: notification_queue_oldest_age_seconds{queue="pager-critical"} > 60
      for: 2m
      labels:
        severity: page
        team: alerting-platform
      annotations:
        summary: Critical notifications are waiting too long
        description: Check delivery workers, provider rate limits and queue health.
        runbook_url: https://runbooks.example.invalid/alerting/notification-backlog

Ngưỡng 60 giây chỉ là ví dụ. Mục tiêu giao notification cần được định nghĩa theo severity, on-call SLA và đặc tính provider. Với P1, thời gian cho phép có thể ngắn hơn nhiều.

### Cảnh báo queue depth và oldest age bổ sung nhau

- Queue depth tăng nhưng oldest age thấp: có thể là burst mới, worker vẫn xử lý nhanh.
- Queue depth ổn định nhưng oldest age tăng: có thể một partition hoặc message bị kẹt.
- Depth giảm nhưng DLQ tăng: message đang bị chuyển lỗi, chưa chắc delivery phục hồi.
- Delivery success tăng nhưng oldest age không giảm: có thể worker đang xử lý message mới hoặc queue có poison message cũ.
- Oldest age thấp nhưng delivery latency cao: provider đang phản hồi chậm dù queue chưa tích tụ lâu.

Alert cần có labels queue, priority, provider và owner phù hợp để định tuyến tới đội quản lý pipeline.
## 11. Xử lý thông báo tồn đọng sau khi dịch vụ phục hồi

Khi service SLI trở lại bình thường, notification queue có thể vẫn còn backlog. Trạng thái service và trạng thái delivery pipeline cần được đánh giá độc lập.

Trước khi drain, xác nhận:

1. Service đã phục hồi theo SLI/SLO và alert state đã được cập nhật.
2. Notification provider và network path đã ổn định.
3. Queue không còn tăng nhanh hơn khả năng xử lý.
4. Worker đang chạy đúng phiên bản và có credential hợp lệ.
5. Retry policy không tạo vòng lặp hoặc dồn request.
6. Các message trong queue có event time, enqueue time và dedup key hợp lệ.
7. Có thể phân biệt firing hiện tại với resolved event cũ.
8. Có owner chịu trách nhiệm quyết định replay, coalesce hoặc expire.

### Runbook drain sau phục hồi

Một quy trình thực tế:

1. **Đóng băng thay đổi không cần thiết:** tránh thay routing, template và retry policy đồng thời với việc drain.
2. **Chụp trạng thái ban đầu:** lưu depth, oldest age, arrival rate, delivery success, retry, DLQ và provider status.
3. **Phân loại backlog:** tách P1/P2 còn firing, incident đã resolved, duplicate, reminder cũ và message lỗi.
4. **Revalidate trạng thái:** tra alert/incident hiện tại cho nhóm message cần gửi.
5. **Bảo vệ critical lane:** xác nhận page còn hiệu lực được gửi trước và không bị backlog low priority chặn.
6. **Coalesce message trùng:** giữ trạng thái mới nhất theo dedup key, lưu số lượng đã gộp.
7. **Expire thông báo hết giá trị:** áp dụng TTL và ghi lý do; không xóa âm thầm.
8. **Bắt đầu drain chậm:** dùng rate limit thấp hơn hoặc bằng quota an toàn đã biết.
9. **Tăng tốc từng bước:** chỉ tăng concurrency khi success rate và provider latency ổn định.
10. **Theo dõi DLQ và retry:** dừng nếu lỗi permanent hoặc DLQ tăng bất thường.
11. **Gửi summary phục hồi:** thông báo trạng thái queue, số event được giao, gộp và expire.
12. **Xác nhận hoàn tất:** queue depth và oldest age về ngưỡng, delivery success ổn định, DLQ được xử lý và critical notification không bị bỏ sót.

Nếu trạng thái alert hiện tại không thể truy vấn, không replay hàng loạt page cũ. Giữ lại message quan trọng, chuyển sang kiểm tra có kiểm soát và ghi rõ giới hạn dữ liệu.

## 12. Firing cũ, resolved cũ và thông báo phục hồi

Một vấn đề thường gặp sau outage là người trực nhận notification firing muộn, ngay sau đó là resolved, hoặc ngược lại. Nội dung và thứ tự phải giúp người nhận hiểu trạng thái hiện tại.

Có thể áp dụng chính sách:

| Trạng thái khi drain | Hành động |
|---|---|
| Alert vẫn firing | Gửi notification hiện tại nếu chưa giao/acknowledge |
| Alert firing nhưng đã acknowledge | Cập nhật incident theo policy; tránh page lặp |
| Alert đã resolved và chưa từng được giao | Gửi summary nếu sự kiện cần audit hoặc có tác động; expire page cũ theo policy |
| Alert đã resolved, firing đã được giao trước đó | Gửi resolved update hoặc cập nhật incident |
| Nhiều firing/resolved cùng dedup key | Coalesce thành trạng thái mới nhất và timeline |
| Incident đã đóng | Không mở lại chỉ vì replay message cũ; lưu audit record |
| Message không xác định được trạng thái | Đưa vào review hoặc DLQ, không phát lại tự động hàng loạt |

Thông báo phục hồi nên nêu thời gian sự cố, service/region bị ảnh hưởng, thời điểm resolved, trạng thái hiện tại và những việc còn cần theo dõi. Không dùng một thông báo resolved để che việc notification critical chưa từng được giao.

### Giữ lại bằng chứng của thông báo đã expire

Expire có nghĩa là không còn gửi message đó tới người nhận theo chính sách. Nó không có nghĩa xóa lịch sử. Lưu audit record gồm dedup key, alert reference, event time, enqueue time, expiry reason, policy version và quyết định tự động hoặc người phê duyệt.

Điều này giúp trả lời câu hỏi: trong lúc provider lỗi, có alert nào quan trọng đã hết hạn trước khi được gửi hay không?

## 13. Tránh notification storm thứ hai

Sau khi provider hồi phục, tăng worker concurrency đột ngột có thể làm hàng nghìn message cùng được gửi. Điều đó tạo một đợt storm mới, dù service đã khỏe.

Các biện pháp:

- Giữ critical và low-priority trong lane riêng.
- Coalesce reminder và update trùng theo incident.
- Dùng rate limit theo provider, tenant, team và channel.
- Tôn trọng Retry-After và giới hạn của provider.
- Drain theo batch nhỏ và tăng dần.
- Giới hạn số page tới một team trong cửa sổ ngắn, nhưng có ngoại lệ cho alert critical độc lập theo policy.
- Gửi summary cho resolved backlog thay vì từng message cũ.
- Quan sát phản hồi từ on-call platform và người nhận.
- Tạm dừng drain nếu provider trả 429, timeout hoặc lỗi tăng.

Không gộp mọi alert của một service thành một notification duy nhất. Một incident có thể chứa nhiều symptom khác nhau cần owner khác nhau. Grouping phải giữ các chiều có ý nghĩa như alertname, service, cluster hoặc incident theo thiết kế.

## 14. Khi queue partition bị kẹt hoặc có poison message

Một message lỗi lặp đi lặp lại có thể giữ một partition hoặc worker trong trạng thái retry. Nếu broker bảo đảm ordering theo partition, một poison message có thể chặn các message phía sau cùng partition.

Dấu hiệu:

- Oldest message age tăng nhưng queue depth không lớn.
- Một partition có lag cao hơn các partition còn lại.
- Worker lặp cùng error và cùng message ID.
- Retry count tăng nhưng success không tăng.
- Các queue khác vẫn giao notification bình thường.

Cách xử lý:

1. Xác định partition, consumer group và message ID bị kẹt.
2. Kiểm tra payload, schema version và lỗi provider.
3. Xác định lỗi transient hay permanent.
4. Nếu permanent, chuyển message sang DLQ theo cơ chế broker an toàn.
5. Xác nhận offset/ack được cập nhật đúng để consumer tiếp tục.
6. Kiểm tra message tiếp theo có được xử lý không.
7. Replay poison message sau khi sửa schema hoặc receiver, nếu còn hữu ích.
8. Ghi lại số message bị ảnh hưởng và thời gian gián đoạn.

Không tự ý skip offset hoặc xóa partition để làm lag biến mất. Có thể làm mất notification quan trọng mà không có audit. Thao tác với offset, purge hoặc replay hàng loạt cần tuân theo runbook và quyền vận hành.

## 15. Thiết kế dữ liệu message để hỗ trợ recovery

Một notification event có thể lưu các trường:

    {
      "message_id": "msg-01J...",
      "dedup_key": "checkout-prod-high-error-ratio-ap-southeast-1",
      "alert_name": "CheckoutHighErrorRatio",
      "service": "checkout",
      "environment": "production",
      "region": "ap-southeast-1",
      "severity": "page",
      "event_status": "firing",
      "event_time": "2026-12-01T10:12:00Z",
      "enqueued_at": "2026-12-01T10:12:02Z",
      "expires_at": "2026-12-01T10:22:00Z",
      "attempt": 2,
      "receiver": "checkout-oncall",
      "incident_id": "INC-2048"
    }

Đây là schema minh họa. Không đưa credential hoặc payload nhạy cảm vào message. Trường event_time giúp sắp xếp trạng thái theo thời điểm phát sinh; enqueued_at giúp đo queue wait; expires_at hỗ trợ policy freshness.

Message schema nên có version để worker xử lý thay đổi tương thích. Nếu consumer không hiểu schema version, chuyển sang DLQ hoặc compatibility handler thay vì bỏ qua trường quan trọng.

### Event time và processing time

- Event time: lúc alert state hoặc incident event xảy ra.
- Enqueue time: lúc message được đưa vào queue.
- Processing time: lúc worker bắt đầu xử lý.
- Delivery time: lúc provider chấp nhận notification.
- Acknowledgement time: lúc người trực acknowledge nếu nền tảng cung cấp.

Các timestamp này giúp đo riêng queue wait, provider latency và human acknowledgement. Không cộng tất cả thành một metric duy nhất nếu cần biết bottleneck nằm ở đâu.

## 16. Bảo vệ notification pipeline khỏi vòng lặp tự cảnh báo

Nếu notification delivery lỗi và alert cho queue cũng được gửi qua chính queue đó, hệ thống có thể tự tạo thêm backlog. Đây là vòng lặp nguy hiểm: pipeline lỗi, meta-alert được tạo, meta-alert chờ trong pipeline đang lỗi, retry làm backlog lớn hơn.

Thiết kế đường cảnh báo độc lập hoặc fallback:

- Dùng một provider hoặc kênh khác cho alert critical của notification pipeline.
- Có heartbeat hoặc synthetic delivery check tới một đích độc lập.
- Giữ metric queue và worker ở hệ thống monitoring không phụ thuộc cùng pipeline.
- Giới hạn số notification meta-alert và group theo nguyên nhân.
- Có phương án escalation thủ công khi provider chính không dùng được.
- Không gửi alert delivery failure qua đúng integration đang lỗi nếu không có fallback.

Meta-alert nên cảnh báo về queue depth, oldest age, DLQ và delivery success, nhưng cần được deduplicate để không tạo một page cho mỗi message lỗi.

## 17. Kiểm thử backlog và recovery behavior

Không chỉ test gửi một notification thành công. Cần mô phỏng burst, provider outage, rate limit, worker restart và trạng thái alert thay đổi trong lúc message chờ.

| Kịch bản | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Burst notification | Tạo lượng alert lớn trong test environment | Queue depth tăng có kiểm soát; oldest age được đo |
| Provider 429 | Mock rate limit và Retry-After | Worker giảm tốc, không retry dồn |
| Provider 5xx/timeout | Mô phỏng lỗi tạm thời | Backoff và jitter hoạt động |
| Payload 400 | Gửi message sai schema | Không retry vô hạn; chuyển DLQ |
| Alert resolved khi còn queued | Resolve trước khi worker giao | Revalidation/coalesce/expire đúng policy |
| Nhiều event cùng dedup key | Gửi firing/update/resolved liên tiếp | Không tạo duplicate; trạng thái mới nhất được giữ |
| Worker restart | Dừng và khởi động worker khi đang xử lý | Không mất message; idempotency giảm gửi trùng |
| Partition poison message | Đặt message lỗi ở đầu partition | Phát hiện lag; DLQ/skip theo runbook |
| Drain backlog lớn | Nạp backlog và mở provider trở lại | Tốc độ tăng từng bước, không vượt quota |
| DLQ replay | Sửa lỗi rồi replay batch nhỏ | Message hợp lệ được giao; duplicate được kiểm soát |
| Pipeline meta-alert | Làm hỏng provider chính | Cảnh báo queue đi qua fallback độc lập |
| Queue đã sạch | Drain hết message còn hiệu lực | Depth, oldest age và delivery latency trở về mục tiêu |

Kiểm tra cả trường hợp provider chấp nhận request nhưng response bị mất. Đây là tình huống dễ gây duplicate nếu worker retry mà không có idempotency key hoặc delivery state phù hợp.

## 18. Ví dụ runbook: provider phục hồi sau 20 phút gián đoạn

Giả sử provider on-call trả timeout trong 20 phút. Queue có 9.000 message, trong đó có page đang firing, update lặp và nhiều alert đã resolved. Provider báo hoạt động trở lại.

Một trình tự xử lý an toàn:

1. Xác minh provider status và synthetic test bằng một notification thử.
2. Giữ worker concurrency thấp; chưa replay toàn bộ queue.
3. Chụp số liệu queue depth, oldest age, retry và DLQ.
4. Phân loại message theo priority, dedup key và event status.
5. Tra trạng thái alert hiện tại cho các page P1/P2.
6. Gửi các page còn firing và chưa được acknowledge trước.
7. Coalesce các update trùng theo incident.
8. Tạo summary cho các incident đã resolved; expire reminder không còn giá trị theo TTL.
9. Tăng tốc độ drain theo từng nấc trong giới hạn provider.
10. Theo dõi 429, timeout, delivery success và oldest age sau mỗi nấc.
11. Kiểm tra DLQ, xử lý message lỗi và chỉ replay message còn hữu ích.
12. Gửi báo cáo recovery gồm số message delivered, coalesced, expired và dead-lettered.

Nếu một P1 đã resolved trong lúc provider outage và chưa từng được gửi, quyết định có gửi retrospective notification hay không phụ thuộc policy incident. Dù không page muộn, sự kiện phải còn trong incident timeline hoặc audit để không mất dấu sự cố.

## 19. Những sai lầm thường gặp

- **Chỉ nhìn queue depth.** Queue nhỏ vẫn có thể chứa page đã chờ quá lâu.
- **Dùng dequeue rate làm delivery rate.** Message có thể bị retry hoặc chuyển DLQ thay vì gửi thành công.
- **Drain hết backlog ngay khi provider online.** Có thể tạo storm thứ hai và vượt quota.
- **Replay message cũ mà không kiểm tra alert state.** Người trực nhận page đã resolved như sự cố đang diễn ra.
- **Xóa queue để làm dashboard xanh.** Có thể mất notification chưa được giao và không có audit.
- **Retry vô hạn với payload lỗi.** Poison message làm worker bận và partition bị kẹt.
- **Không có TTL.** Reminder và update cũ được giao sau khi không còn hữu ích.
- **Không có dedup key ổn định.** Retry hoặc replay tạo nhiều notification giống nhau.
- **Giả định exactly-once end-to-end.** Provider có thể đã nhận request dù worker không nhận response.
- **Không tách priority lane.** Page critical bị chặn sau reminder hoặc resolved backlog.
- **Đưa meta-alert qua chính provider đang lỗi.** Đội không biết pipeline đã mất khả năng thông báo.
- **Không ghi audit khi coalesce/expire.** Không thể giải thích message nào đã bị bỏ qua.
- **Không kiểm tra resolved notification.** Incident có thể đóng ở nguồn nhưng người trực không nhận được cập nhật.

## 20. Tự kiểm tra

1. Queue depth và oldest message age cho biết hai khía cạnh nào khác nhau?
2. Khi nào backlog có thể giảm nhưng delivery vẫn chưa phục hồi?
3. Công thức ước tính drain time cần dùng tốc độ nào?
4. Vì sao cần revalidate alert state trước khi replay?
5. Deduplication, coalescing và idempotency khác nhau thế nào?
6. Vì sao exactly-once delivery thường khó bảo đảm qua provider bên ngoài?
7. Những lỗi nào nên retry và lỗi nào nên chuyển DLQ?
8. Làm thế nào drain backlog mà không tạo notification storm thứ hai?
9. Vì sao resolved backlog có thể được gửi dưới dạng summary?
10. Cần những metric nào để giám sát notification pipeline?
11. Làm gì khi poison message làm kẹt partition?
12. Cần lưu bằng chứng nào khi expire hoặc suppress notification cũ?

**Gợi ý trả lời:** Queue depth là số lượng message; oldest age là thời gian message cũ nhất đã chờ. Depth có thể giảm do message bị chuyển DLQ hoặc drop, nên phải đối chiếu delivery success. Drain time dùng backlog chia cho tốc độ xử lý ròng, tức delivery success rate trừ enqueue rate khi tốc độ xử lý lớn hơn tốc độ đến. Revalidation ngăn gửi alert đã resolved hoặc đã acknowledge. Dedup nhận diện message cùng sự kiện, coalescing gộp update, idempotency ngăn xử lý lại gây tác động trùng. Provider có thể nhận request nhưng response bị mất nên exactly-once end-to-end khó bảo đảm. Timeout, 429 và 5xx có thể retry có backoff; payload sai hoặc permission lỗi cần xử lý riêng. Drain theo priority lane, rate limit, batch và tăng concurrency dần. Resolved summary giảm hàng loạt update cũ nhưng vẫn giữ timeline. Theo dõi depth, oldest age, enqueue/delivery rate, latency, retry, DLQ và expired count. Poison message cần xác định partition, lỗi, rồi chuyển DLQ theo runbook trước khi consumer tiếp tục. Audit cần dedup key, event time, expiry reason, policy version và quyết định.

Xử lý backlog là một phần của phục hồi incident. Khi đội trực phân biệt trạng thái alert hiện tại với notification event cũ, đo được tốc độ giao thành công, kiểm tra freshness và drain theo priority có giới hạn, hệ thống vừa khôi phục khả năng thông báo kịp thời vừa tránh biến hàng đợi tồn đọng thành một đợt bão cảnh báo mới.
