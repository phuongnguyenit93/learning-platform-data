# Kiểm thử khi kênh thông báo chậm, lỗi hoặc gửi trùng

Một cảnh báo chỉ hữu ích khi tới đúng người đủ nhanh để họ hành động. Rule có thể được đánh giá đúng và chuyển sang trạng thái Firing, nhưng notification vẫn có thể bị giữ trong hàng đợi, gửi tới endpoint chậm, thất bại do xác thực hoặc tới nơi nhiều lần sau khi hệ thống retry. Nếu chỉ kiểm tra trạng thái alert trên dashboard, đội vận hành có thể tưởng đường truyền hoạt động trong khi người trực chưa nhận được thông báo.

Kiểm thử kênh thông báo cần bao phủ cả ba tình huống: giao nhận chậm, giao nhận thất bại và giao nhận trùng lặp. Mục tiêu là xác nhận hệ thống giữ được thông tin, xử lý retry có giới hạn, không làm mất chuyển trạng thái, hạn chế đánh thức người trực nhiều lần và cung cấp đủ bằng chứng để điều tra khi nhà cung cấp notification gặp sự cố.

Bài học thuộc chương **Kiểm thử và triển khai** của module **DEVOPS_ALERTING_STRATEGY**. Module tập trung thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng; đặt ngưỡng, giảm nhiễu bằng grouping và inhibition, định tuyến tới đội trực, xây runbook và kiểm thử đường truyền cảnh báo. Vì vậy, kiểm thử kênh notification phải đánh giá được toàn bộ hành trình từ alert rule tới contact point, người nhận và hành động xác nhận.

## 1. Phân biệt alert firing với notification delivery

Một hệ thống cảnh báo thường có nhiều bước:

1. Metric hoặc log được thu thập.
2. Alert rule được đánh giá và chuyển trạng thái.
3. Alert được grouping, áp dụng inhibition hoặc silence.
4. Notification policy chọn receiver.
5. Notification được tạo và đưa vào hàng đợi hoặc gửi trực tiếp.
6. Kênh bên ngoài nhận request.
7. Nhà cung cấp hoặc endpoint xác nhận tiếp nhận.
8. Người trực nhìn thấy thông báo và acknowledge hoặc thực hiện hành động.

Các bước này có thể do nhiều thành phần và nhà cung cấp khác nhau đảm nhiệm. Vì thế, cần phân biệt:

- **Evaluation success:** rule được đánh giá thành công.
- **Alert state:** trạng thái Normal, Pending, Firing hoặc Resolved theo mô hình của hệ thống.
- **Notification accepted:** endpoint hoặc nhà cung cấp xác nhận đã nhận request.
- **Notification delivered:** thông báo đã tới đích theo bằng chứng mà kênh cung cấp.
- **Human acknowledged:** người trực xác nhận đã nhìn thấy và nhận trách nhiệm xử lý.

HTTP 200 từ webhook thường chỉ chứng minh endpoint đã phản hồi thành công theo hợp đồng của nó; không tự chứng minh người trực đã đọc tin nhắn. Tương tự, API của nhà cung cấp trả về mã tiếp nhận không nhất thiết chứng minh thiết bị cuối đã hiển thị notification.

Hãy xác định rõ điểm nào được đo và gọi đúng tên. Nếu hệ thống không có receipt ở thiết bị cuối, dùng trạng thái accepted_by_provider hoặc delivered_to_channel theo khả năng thực tế, không gắn nhãn human_acknowledged.

## 2. Xác định yêu cầu kiểm thử trước khi tạo lỗi

Trước khi kiểm thử, định nghĩa yêu cầu giao nhận theo mức độ cảnh báo và loại kênh:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Latency mục tiêu | Từ lúc alert Firing tới khi kênh nhận thông báo tối đa bao lâu? |
| Delivery success | Trong điều kiện bình thường, tỷ lệ notification được tiếp nhận thành công cần đạt bao nhiêu? |
| Retry policy | Lỗi nào được retry, retry bao nhiêu lần và trong thời hạn nào? |
| Duplicate tolerance | Hệ thống hoặc người nhận xử lý một notification lặp lại ra sao? |
| Ordering | Có cần bảo đảm Firing tới trước Resolved không? |
| Durability | Notification có được giữ khi worker hoặc provider tạm ngừng không? |
| Escalation | Khi kênh chính lỗi, sau bao lâu và theo điều kiện nào chuyển sang kênh dự phòng? |
| Observability | Có thể xem queue age, số lần retry, lỗi và trạng thái giao nhận ở đâu? |

Chọn mục tiêu theo severity. Một cảnh báo critical có thể cần đường dự phòng và latency mục tiêu chặt hơn cảnh báo warning. Cần đo từ thời điểm hệ thống tạo notification event, không chỉ từ lúc worker bắt đầu gửi.

Một định nghĩa hữu ích là:

- **End-to-end notification latency:** thời gian từ lúc alert chuyển Firing đến lúc endpoint nhận notification.
- **Queue delay:** thời gian notification chờ trước khi worker xử lý.
- **Provider latency:** thời gian từ khi gửi request tới khi nhận phản hồi.
- **Acknowledgement latency:** thời gian từ lúc gửi tới lúc người trực acknowledge, nếu nền tảng có dữ liệu này.

Tách các thành phần giúp biết chậm do hàng đợi, worker, network, nhà cung cấp hay quy trình trực.

## 3. Kiểm thử kênh thông báo chậm

### 3.1. Mô phỏng độ trễ có kiểm soát

Tạo một endpoint thử nghiệm có thể trì hoãn phản hồi theo thời gian xác định. Ví dụ, endpoint nhận request nhưng chỉ trả response sau 8 giây. Chạy thử với nhiều mức delay để tìm điểm hệ thống bắt đầu timeout hoặc tạo backlog.

Kiểm tra:

- Thời gian chờ có bị giới hạn bởi request timeout không?
- Worker có bị giữ quá lâu bởi một endpoint chậm không?
- Notification khác có tiếp tục được xử lý không?
- Queue depth và tuổi notification cũ nhất có tăng không?
- Alert critical có bị kẹt sau các notification warning không?
- Khi endpoint hồi phục, queue có thoát backlog theo tốc độ an toàn không?

Không dùng endpoint production của đội trực để tạo độ trễ thử nghiệm. Dùng mock server, receiver sandbox hoặc kênh thử có người nhận đã được thông báo.

### 3.2. Phân biệt timeout từng lần gửi và thời hạn giao nhận tổng

Một lần gửi cần timeout kết nối và timeout phản hồi phù hợp. Ngoài ra, toàn bộ notification cần một delivery deadline hoặc retry horizon. Nếu chỉ có timeout từng lần gửi mà không có giới hạn tổng, một notification có thể tiếp tục retry quá lâu và đến khi không còn giá trị.

Ví dụ minh họa:

- Connect timeout: 2 giây.
- Request timeout: 5 giây.
- Retry với exponential backoff và jitter.
- Tổng thời hạn giao nhận: 10 phút cho kênh warning.
- Cảnh báo critical có thể chuyển sang receiver dự phòng sớm hơn theo chính sách.

Các giá trị phải được điều chỉnh theo nhà cung cấp, SLA, độ trễ mạng và yêu cầu vận hành. Không tăng timeout vô hạn để làm mất lỗi chậm; timeout quá dài có thể giữ worker và làm tắc hàng đợi.

### 3.3. Kiểm tra backpressure và ưu tiên

Khi kênh chậm, tốc độ tạo notification có thể cao hơn tốc độ xử lý. Hệ thống cần giới hạn concurrency, queue size và tốc độ gửi để tránh tự tạo thêm áp lực lên endpoint.

Kiểm tra các trường hợp:

- Queue tăng liên tục trong khi worker vẫn chạy.
- Một receiver chậm làm ảnh hưởng receiver khác.
- Notification critical bị chờ sau hàng nghìn notification mức thấp.
- Worker đạt giới hạn concurrency và không nhận thêm công việc.
- Queue đầy hoặc storage không ghi thêm được.
- Nhiều worker cùng retry khiến provider bị quá tải.

Có thể dùng queue riêng hoặc mức ưu tiên cho critical, giới hạn theo receiver, circuit breaker và rate limiting. Cần bảo đảm cơ chế ưu tiên không làm bỏ đói notification mức thấp quan trọng hoặc tạo một luồng gửi vượt quota nhà cung cấp.

## 4. Kiểm thử kênh thông báo lỗi

### 4.1. Phân loại lỗi tạm thời và lỗi lâu dài

Không phải mọi lỗi đều nên retry giống nhau.

| Loại lỗi | Ví dụ | Hướng xử lý thường dùng |
|---|---|---|
| Lỗi mạng tạm thời | Connection reset, DNS timeout, network unavailable | Retry có backoff và giới hạn tổng |
| Endpoint quá tải | HTTP 429 hoặc 503 | Tôn trọng Retry-After nếu có, giảm tốc độ gửi |
| Lỗi server | HTTP 5xx | Retry có giới hạn, theo dõi xu hướng lỗi |
| Timeout | Không nhận phản hồi trong request timeout | Retry thận trọng vì request trước có thể đã được xử lý |
| Lỗi xác thực | Token hết hạn, HTTP 401/403 | Báo lỗi cấu hình, cảnh báo owner; chỉ retry sau khi credential được sửa |
| Payload không hợp lệ | HTTP 400 hoặc schema mismatch | Không retry vô hạn; đưa vào lỗi cần sửa và giữ bản ghi |
| Endpoint không tồn tại | HTTP 404 hoặc route sai | Kiểm tra cấu hình contact point và receiver |
| Quota hoặc policy bị chặn | Provider từ chối do giới hạn tài khoản | Giảm tốc độ, điều chỉnh quota hoặc dùng đường dự phòng đã kiểm thử |

Mã HTTP chỉ là một phần của hợp đồng. Một số provider có quy tắc riêng; phải đọc tài liệu và kiểm tra phản hồi thực tế. Ví dụ, 429 thường yêu cầu giảm tốc độ, trong khi 401/403 thường cần sửa credential thay vì retry liên tục.

### 4.2. Kiểm tra retry có giới hạn

Retry cần có:

- Danh sách lỗi được phép retry.
- Số lần thử tối đa hoặc thời hạn giao nhận tổng.
- Exponential backoff để tăng khoảng cách giữa các lần thử.
- Jitter để nhiều worker không retry cùng một thời điểm.
- Tôn trọng Retry-After khi provider gửi.
- Log attempt, response code, thời gian chờ và lý do retry.
- Điểm kết thúc rõ ràng: thành công, chuyển dự phòng hoặc dead-letter.

Ví dụ lịch retry minh họa có thể tăng từ 1 giây, 2 giây, 4 giây, 8 giây rồi giới hạn ở 30 giây, có thêm jitter. Không dùng lịch này như giá trị cố định cho mọi provider; phải xét quota, thời gian hết hạn notification và mức độ khẩn cấp.

Retry quá dày có thể biến sự cố provider thành một đợt request storm. Retry vô hạn có thể làm queue không bao giờ thoát lỗi và giữ thông báo đã hết giá trị.

### 4.3. Kiểm tra circuit breaker và fallback

Circuit breaker có thể tạm ngừng gửi tới endpoint đang lỗi liên tục, giúp tránh tiêu tốn worker và làm quá tải receiver. Khi breaker mở, hệ thống cần:

- Ghi rõ receiver nào đang bị ngắt.
- Giữ notification trong queue bền vững hoặc chuyển sang luồng dự phòng theo chính sách.
- Kiểm tra endpoint theo chu kỳ để xác định thời điểm phục hồi.
- Chỉ đóng breaker sau một số lần probe thành công hoặc điều kiện ổn định.
- Thông báo cho owner nếu lỗi kéo dài.

Fallback có thể là receiver khác, ví dụ từ webhook chính sang kênh paging dự phòng. Nhưng nếu request đầu tiên đã được provider nhận mà response bị mất, gửi lại qua kênh dự phòng có thể tạo thông báo trùng ở cấp người dùng. Fallback phải có cùng event identity và cơ chế deduplication ở nơi nhận nếu có thể.

## 5. Kiểm thử gửi trùng lặp

### 5.1. Vì sao duplicate xảy ra?

Một notification có thể được gửi nhiều lần trong các trường hợp:

- Provider đã nhận request nhưng response bị mất trên đường về.
- Client timeout và retry dù endpoint đã xử lý lần đầu.
- Worker crash sau khi gửi nhưng trước khi đánh dấu message hoàn thành.
- Queue giao lại message sau visibility timeout.
- Hai worker cùng xử lý một message do lease hoặc lock hết hạn.
- Alertmanager hoặc hệ thống upstream tạo nhiều notification group tương tự.
- Cùng một alert được route tới nhiều contact point theo chính sách.
- Người dùng chủ động retry hoặc gửi lại sự kiện.

Trong hệ thống phân tán, việc bảo đảm exactly-once từ đầu tới cuối thường không thực tế nếu các thành phần không cùng một giao dịch. Thiết kế phổ biến là delivery at-least-once, kết hợp idempotency và deduplication để xử lý an toàn khi một event được giao nhiều lần.

### 5.2. Dùng event ID và idempotency key

Mỗi notification event nên có một định danh ổn định qua các lần retry. Consumer hoặc receiver có thể lưu key đã xử lý và bỏ qua tác động lặp lại.

Một key có thể dựa trên:

- Alert fingerprint hoặc incident identifier.
- Loại chuyển trạng thái, ví dụ Firing hoặc Resolved.
- Phiên bản hoặc sequence number của event.
- Receiver hoặc tenant nếu cần phân biệt phạm vi giao nhận.

Không nên chỉ dùng alertname làm key vì nhiều service có thể phát cùng alert name. Cũng không nên dùng timestamp hiện tại của mỗi lần retry vì key sẽ thay đổi và dedupe không có tác dụng.

Cần phân biệt retry của cùng một event với một chuyển trạng thái mới. Firing và Resolved là hai sự kiện khác nhau; Resolved không được bị loại chỉ vì Firing cùng alert đã được xử lý trước đó.

### 5.3. Đặt thời hạn deduplication phù hợp

Receiver thường lưu event ID đã xử lý trong một khoảng thời gian. TTL phải dài hơn thời hạn retry và khoảng thời gian queue có thể giao lại message. Nếu TTL quá ngắn, duplicate tới muộn có thể được xử lý lại. Nếu TTL quá dài và key không được phân biệt đúng, một sự kiện mới hợp lệ có thể bị bỏ qua.

Kiểm tra:

- Retry cách nhau vài giây hoặc vài phút.
- Queue giao lại sau khi worker khởi động lại.
- Duplicate tới sau khi provider đã phục hồi.
- Cùng alert có một lần Firing mới sau khi đã Resolved.
- Hai incident độc lập có cùng alertname nhưng khác service hoặc fingerprint.

Dedupe cần lưu trạng thái một cách bền vững. Cache trong bộ nhớ của một worker không đủ nếu nhiều worker xử lý cùng receiver hoặc tiến trình bị restart.

### 5.4. Xử lý sự kiện đến sai thứ tự

Một notification Firing có thể bị trì hoãn, trong khi Resolved được gửi qua một đường khác và đến trước. Nếu receiver chỉ xử lý theo thứ tự nhận, nó có thể hiển thị một incident đã giải quyết như đang firing trở lại.

Đưa timestamp, sequence/version hoặc trạng thái có thứ tự vào event. Receiver cần bỏ qua event cũ hơn trạng thái đã áp dụng, nhưng vẫn lưu lại để điều tra. Nếu hệ thống không hỗ trợ sequence, có thể so sánh startsAt, endsAt hoặc thời điểm cập nhật theo hợp đồng của nguồn phát.

Kiểm thử tối thiểu:

1. Gửi Firing.
2. Gửi Resolved.
3. Gửi lại Firing cũ sau Resolved.
4. Xác nhận trạng thái cuối vẫn là Resolved.
5. Tạo một Firing mới với incident/event identity mới và xác nhận nó không bị dedupe nhầm.

## 6. Kiểm thử độ bền của hàng đợi và worker

Kênh notification có thể chậm hoặc ngắt trong lúc hệ thống vẫn tiếp tục tạo alert. Hàng đợi cần giữ message qua restart và có khả năng phục hồi sau khi worker hoặc node lỗi.

Kiểm tra các tình huống:

- Worker bị dừng trước khi lấy message.
- Worker bị dừng sau khi lấy message nhưng trước khi gửi.
- Worker bị dừng sau khi provider nhận message nhưng trước khi ack queue.
- Queue broker restart trong lúc đang có backlog.
- Storage đầy hoặc không ghi được message.
- Message hết visibility timeout và được giao lại.
- Một message lỗi liên tục được chuyển vào dead-letter queue (DLQ).

Đối với message queue, xác định rõ thời điểm ack. Ack trước khi provider chấp nhận có thể làm mất notification nếu worker crash sau đó. Ack sau khi provider chấp nhận nhưng response bị mất có thể tạo duplicate khi message được giao lại. Idempotency giúp xử lý trường hợp thứ hai.

DLQ phải giữ payload hoặc tham chiếu đủ để điều tra, có lý do thất bại và thời điểm. Cần có quy trình replay sau khi sửa lỗi, nhưng replay phải giữ event identity để tránh gửi trùng thêm lần nữa.

## 7. Ma trận kiểm thử cho kênh notification

Dùng ma trận để bảo đảm các kiểu lỗi quan trọng đều được thử:

| Kịch bản | Cách tạo lỗi | Kết quả mong đợi |
|---|---|---|
| Endpoint phản hồi chậm | Delay response 2–10 giây | Timeout và latency được ghi nhận; worker không bị treo vô hạn |
| Endpoint không phản hồi | Drop request hoặc giữ kết nối | Retry theo policy và queue vẫn bền vững |
| HTTP 429 | Mock receiver trả 429 và Retry-After | Giảm tốc độ, retry đúng thời điểm |
| HTTP 500/503 | Mock receiver trả lỗi server | Retry có giới hạn và cảnh báo receiver degraded |
| HTTP 401/403 | Thu hồi token thử nghiệm | Phát hiện lỗi credential, không retry vô hạn |
| HTTP 400 | Gửi payload sai schema | Ghi lỗi lâu dài, đưa vào DLQ hoặc trạng thái cần xử lý |
| Response bị mất sau khi accept | Receiver ghi event rồi đóng kết nối trước response | Retry có thể xảy ra nhưng receiver chỉ tạo một tác động |
| Worker crash sau send | Dừng worker trước khi ack queue | Message được giao lại và dedupe thành công |
| Duplicate delivery | Gửi cùng event ID nhiều lần | Chỉ một tác động nghiệp vụ hoặc notification được hiển thị |
| Out-of-order | Gửi Resolved trước rồi Firing cũ | Trạng thái cuối không bị quay lại sai |
| Queue backlog | Tạo nhiều alert hơn tốc độ gửi | Queue age tăng có quan sát, critical được ưu tiên theo policy |
| Provider phục hồi | Khôi phục endpoint sau thời gian lỗi | Queue thoát backlog, không tạo burst quá mức |
| Fallback | Làm hỏng receiver chính | Kênh dự phòng hoạt động và có trace cùng event ID |
| Resolve message | Chuyển alert từ Firing sang Resolved | Người nhận nhận được trạng thái giải quyết đúng một lần theo policy |

Với mỗi kịch bản, ghi lại input, thời gian bắt đầu, event ID, số attempt, phản hồi receiver, queue state và kết quả cuối. Một test chỉ được coi là PASS khi có bằng chứng quan sát được, không chỉ vì lệnh test trả exit code 0.

## 8. Đo lường sức khỏe đường truyền notification

Cần có metric ở từng tầng để phát hiện kênh đang chậm trước khi người dùng phản ánh.

| Metric | Ý nghĩa |
|---|---|
| notification_enqueue_total | Số event được đưa vào queue |
| notification_delivery_attempt_total | Tổng số lần gửi, phân loại theo receiver và kết quả |
| notification_delivery_success_total | Số lần provider chấp nhận hoặc giao thành công theo định nghĩa |
| notification_delivery_failure_total | Số lần gửi thất bại |
| notification_delivery_latency_seconds | Thời gian gửi/nhận phản hồi |
| notification_queue_depth | Số message đang chờ |
| notification_queue_oldest_age_seconds | Tuổi message lâu nhất trong queue |
| notification_retry_total | Số lần retry |
| notification_deduplicated_total | Số event duplicate bị loại |
| notification_dead_letter_total | Số message vào DLQ |
| notification_fallback_total | Số lần chuyển sang receiver dự phòng |
| notification_human_ack_latency_seconds | Thời gian tới khi người trực acknowledge, nếu có dữ liệu |

Tên metric trên là gợi ý quy ước, không phải metric mặc định của Grafana. Chọn label có cardinality giới hạn như receiver, channel, severity và environment. Không gắn event ID, alert fingerprint hoặc URL chứa thông tin người dùng làm label metric; các giá trị đó nên nằm trong log hoặc trace.

Tạo dashboard theo receiver để xem:

- Delivery success rate và latency p50/p95/p99.
- Số lỗi theo HTTP status hoặc loại exception.
- Retry rate và số attempt trung bình mỗi event.
- Queue depth và oldest age.
- DLQ count và thời gian message nằm trong DLQ.
- Duplicate rate và fallback rate.
- So sánh thời điểm alert firing với thời điểm accepted/delivered/acknowledged.

Đặt cảnh báo cho chính hệ thống notification. Ví dụ, queue oldest age vượt delivery objective, delivery failure tăng liên tục hoặc receiver critical không nhận được test notification. Đây là cảnh báo về khả năng quan sát và giao nhận, cần route tới đội sở hữu nền tảng notification.

## 9. Kiểm thử end-to-end từ alert rule tới người trực

Một test end-to-end cần đi qua các thành phần thật trong môi trường thử nghiệm:

    Test metric hoặc test event
             |
             v
        Alert rule
             |
             v
       Notification
          queue
             |
             v
       Delivery worker
             |
             v
       Contact point
             |
             v
       Receiver sandbox
             |
             v
      Delivery receipt
             |
             v
     Human acknowledgement

Quy trình gợi ý:

1. Tạo alert thử nghiệm với label riêng, chẳng hạn test_run_id và severity không gọi trực production.
2. Kích hoạt rule để chuyển sang Firing.
3. Xác nhận notification event được tạo với event ID ổn định.
4. Xác nhận event xuất hiện trong queue và được worker nhận.
5. Receiver sandbox ghi nhận request và phản hồi theo kịch bản.
6. Xác nhận trạng thái delivery, retry và dedupe.
7. Chuyển alert sang Resolved và xác nhận thông báo giải quyết.
8. Kiểm tra notification tới đúng contact point và nội dung có link runbook.
9. Thu thập log, metric và trace theo test ID.
10. Dọn test resource và xác nhận không còn silence hoặc rule thử nghiệm ngoài dự kiến.

Nếu cần xác nhận người trực nhận được, dùng kênh sandbox có tài khoản thử nghiệm và một thao tác acknowledge có thể quan sát. Không coi HTTP success là human acknowledgement.

## 10. Thiết kế test harness và receiver giả lập

Một receiver giả lập nên có thể cấu hình hành vi theo test case:

- Trả thành công ngay.
- Trả thành công sau một khoảng delay.
- Trả 429 kèm Retry-After.
- Trả 500/503 trong một số lần đầu rồi thành công.
- Đóng kết nối trước khi trả response.
- Ghi nhận event rồi giả lập mất response.
- Trả 401/403 hoặc 400.
- Nhận cùng event ID nhiều lần và đếm số tác động duy nhất.

Receiver cần ghi timestamp, event ID, attempt header nếu có, payload hash và response code. Không lưu credential hoặc nội dung nhạy cảm không cần thiết.

Có thể mô tả test case bằng cấu hình:

~~~yaml
scenario: accepted_then_response_lost
receiver:
  accept_event: true
  persist_event_id: true
  drop_response: true
expect:
  sender_retries: true
  receiver_unique_effects: 1
  duplicate_attempts_visible: true
~~~

Đây là cấu hình giả lập cho test harness, không phải schema chuẩn của Grafana. Mục đích là làm cho lỗi có thể tái tạo và kết quả có thể kiểm chứng.

## 11. Kiểm thử chaos và khả năng phục hồi

Sau khi test từng lỗi riêng, thử một số lỗi kết hợp trong môi trường được kiểm soát:

- Provider chậm trong khi alert volume tăng đột biến.
- DNS của receiver lỗi đồng thời queue đang có backlog.
- Worker restart trong lúc provider trả response chậm.
- Token hết hạn đúng lúc fallback được kích hoạt.
- Queue broker restart khi một số message đang được xử lý.
- Receiver chính phục hồi trong lúc receiver dự phòng vẫn nhận event.
- Firing và Resolved đến gần nhau, nhưng Resolved bị trễ hơn do retry.

Đo hệ thống có duy trì được notification quan trọng không, có tự phục hồi không, có tạo burst khi provider trở lại không và có gửi trùng quá mức không.

Không chạy chaos test trên contact point production hoặc kênh paging thật nếu chưa có phê duyệt, phạm vi và người theo dõi. Dùng receiver sandbox, giới hạn tốc độ và test label. Nếu cần xác minh hạ tầng production, thực hiện một canary notification đã thông báo trước và có cơ chế dừng.

## 12. Runbook xử lý kênh thông báo chậm hoặc lỗi

Khi phát hiện notification không tới đúng hạn, người trực có thể làm theo trình tự:

1. **Xác nhận alert nguồn:** kiểm tra rule đã Firing hay chưa, thời điểm bắt đầu và receiver được chọn.
2. **Kiểm tra policy:** xác nhận alert không bị silence, mute hoặc inhibition ngoài dự kiến.
3. **Kiểm tra queue:** xem queue depth, oldest age, worker concurrency và DLQ.
4. **Kiểm tra receiver:** xem endpoint health, DNS, TLS, credential, quota và response code.
5. **Kiểm tra retry:** xem attempt count, backoff, Retry-After và delivery deadline.
6. **Kiểm tra duplicate:** tìm event ID, số lần nhận và trạng thái dedupe.
7. **Kích hoạt fallback:** nếu chính sách cho phép, chuyển tới kênh dự phòng đã kiểm thử.
8. **Thông báo đội sở hữu:** route sự cố tới observability/notification platform và đội trực dịch vụ bị ảnh hưởng.
9. **Xác minh phục hồi:** gửi canary, kiểm tra delivery receipt và xác nhận queue backlog giảm.
10. **Đối soát:** tìm event đã hết hạn, message trong DLQ và các incident chưa được acknowledge; replay có kiểm soát nếu cần.

Checklist xử lý:

- [ ] Alert nguồn đã chuyển sang trạng thái đúng.
- [ ] Receiver và notification policy đúng.
- [ ] Queue và worker hoạt động, oldest age nằm trong mục tiêu.
- [ ] Timeout và retry có giới hạn, không tạo request storm.
- [ ] Lỗi xác thực hoặc payload được phân loại đúng.
- [ ] Event ID ổn định qua retry và duplicate không tạo tác động lặp.
- [ ] Firing/Resolved được áp dụng đúng thứ tự.
- [ ] Fallback tới đúng đội và không gây gửi trùng ngoài kiểm soát.
- [ ] DLQ được theo dõi và có quy trình replay.
- [ ] Canary notification đã xác nhận đường truyền phục hồi.

## 13. Tiêu chí nghiệm thu trước khi triển khai

Một kênh notification chỉ nên được đưa vào sử dụng sau khi:

- Giao nhận bình thường đạt latency và success objective đã thống nhất.
- Endpoint chậm không làm worker hoặc queue bị treo vô hạn.
- Lỗi tạm thời được retry với backoff, jitter và giới hạn.
- Lỗi lâu dài được phát hiện, lưu dấu và chuyển tới người sở hữu.
- Duplicate không tạo nhiều tác động nghiệp vụ hoặc nhiều lần đánh thức ngoài chính sách.
- Event đến sai thứ tự không làm trạng thái incident bị quay lui.
- Queue giữ được message khi worker restart hoặc provider tạm ngừng.
- DLQ và replay đã được thử nghiệm.
- Fallback được kiểm tra trong điều kiện receiver chính lỗi.
- Dashboard, alert và runbook của notification platform sẵn sàng.
- Canary và end-to-end test chứng minh được đường đi tới receiver thử nghiệm.

Đặt mục tiêu theo từng kênh và severity. Không dùng một con số latency hoặc retry chung cho mọi receiver. Sau triển khai, tiếp tục theo dõi chất lượng giao nhận như một phần của độ tin cậy vận hành.

## 14. Những sai lầm thường gặp

**Chỉ kiểm tra alert đã Firing.** Firing không chứng minh notification đã được gửi. Kiểm tra queue, receiver response và receipt theo khả năng của kênh.

**Retry mọi lỗi.** Lỗi 401, 403 hoặc payload 400 thường cần sửa cấu hình. Retry liên tục làm tăng tải và che nguyên nhân.

**Timeout quá dài hoặc không có deadline tổng.** Worker có thể bị chiếm giữ và notification đến khi đã hết giá trị. Đặt timeout từng lần và retry horizon.

**Cho rằng retry không thể tạo duplicate.** Provider có thể đã xử lý request trước khi response bị mất. Giữ event ID ổn định và làm receiver idempotent.

**Dùng alert name làm dedupe key.** Nhiều service có thể có cùng alert name, và một alert có nhiều lần Firing/Resolved. Dùng identity đủ phân biệt incident và event transition.

**Ack queue trước khi giao nhận được xác nhận.** Worker crash có thể làm mất notification. Chọn thời điểm ack theo delivery contract và xử lý duplicate an toàn.

**Không kiểm tra thứ tự Firing/Resolved.** Một event cũ tới muộn có thể làm incident hiển thị sai. Dùng timestamp hoặc version để loại trạng thái cũ.

**Chỉ kiểm thử một lần gửi thành công.** Cần mô phỏng delay, timeout, 429, 5xx, auth failure, duplicate, worker crash, backlog và recovery.

**Không đo lường human acknowledgement.** Provider accepted không đồng nghĩa người trực đã thấy. Nếu quy trình yêu cầu xác nhận, đo riêng thời gian acknowledge và escalation.

## 15. Nguyên tắc cần nhớ

Kiểm thử kênh notification phải chứng minh được ba khả năng: xử lý chậm mà không làm nghẽn hệ thống, xử lý lỗi mà không âm thầm mất cảnh báo, và xử lý giao trùng mà không tạo tác động lặp. Dùng timeout và deadline rõ ràng, retry có backoff/jitter, queue bền vững, DLQ, event identity ổn định và consumer idempotent. Đo latency, success rate, queue age, retry, duplicate, fallback và human acknowledgement.

Kiểm thử từ rule tới receiver sandbox, bao gồm cả Firing và Resolved, lỗi response sau khi accept, worker restart và provider phục hồi. Khi kênh lỗi, hệ thống cần phát hiện chính sự cố giao nhận, route tới đội sở hữu notification platform và giữ được đường cảnh báo dự phòng đã xác minh.
