# Ưu tiên chức năng thiết yếu khi dependency gặp sự cố

## Mục tiêu

Một service hiếm khi hoạt động độc lập. Hành trình người dùng có thể đi qua identity provider, database, cache, message broker, payment gateway, search service và nhiều API nội bộ. Khi một dependency chậm hoặc không khả dụng, nếu mọi chức năng tiếp tục chờ dependency đó, lỗi nhỏ có thể lan thành outage diện rộng. Nếu toàn bộ service bị tắt ngay, những chức năng vẫn có thể hoạt động an toàn cũng bị mất theo.

Suy giảm có kiểm soát (graceful degradation) là cách service tiếp tục cung cấp phần giá trị thiết yếu trong giới hạn an toàn khi một dependency gặp sự cố. Điều này đòi hỏi phải xác định trước chức năng nào quan trọng nhất, chức năng nào có thể trì hoãn hoặc tạm ngừng, dữ liệu nào được phép stale, thao tác nào phải từ chối để bảo vệ tính đúng đắn, và cách quay lại hoạt động bình thường khi dependency hồi phục.

Bài học này thuộc chương **Suy giảm có kiểm soát** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách lập bản đồ chức năng và dependency, phân loại mức thiết yếu, thiết kế degraded mode, chọn fail-open/fail-closed theo rủi ro, dùng timeout/circuit breaker/bulkhead/load shedding, kiểm soát cache và queue, bảo vệ invariant dữ liệu, rồi kiểm thử phục hồi. Mục tiêu là chứng minh hệ thống vẫn thực hiện được chức năng quan trọng trong điều kiện lỗi đã định, đồng thời không tạo dữ liệu sai hoặc làm dependency quá tải hơn.

## 1. Vì sao cần ưu tiên chức năng thiết yếu?

Khi một dependency lỗi, không phải mọi chức năng đều có giá trị như nhau và cũng không phải chức năng nào cũng cần dependency đó để hoàn tất.

Ví dụ một cửa hàng trực tuyến có thể:
- Hiển thị catalog từ cache khi search service tạm ngừng.
- Cho phép xem đơn hàng từ dữ liệu đã lưu gần nhất.
- Tạm dừng gợi ý sản phẩm cá nhân hóa.
- Giới hạn tạo đơn nếu inventory service không thể xác nhận tồn kho.
- Từ chối thanh toán nếu payment provider không thể xác định trạng thái giao dịch.
- Tiếp tục nhận yêu cầu hỗ trợ vào queue nếu queue còn capacity và hợp đồng cho phép xử lý sau.

Nếu không có thứ tự ưu tiên, các request ít quan trọng có thể chiếm connection, thread, CPU và quota cần cho thao tác cốt lõi. Nếu fallback quá rộng, service có thể trả success cho một thao tác chưa được thực hiện hoặc dựa trên dữ liệu stale để tạo side effect sai.

### Mục tiêu của degraded mode

- Giữ các chức năng cốt lõi hoạt động nếu còn đủ dữ liệu và điều kiện an toàn.
- Giới hạn phạm vi ảnh hưởng của dependency lỗi.
- Từ chối rõ ràng thao tác không thể bảo đảm correctness.
- Duy trì khả năng quan sát trạng thái suy giảm.
- Bảo vệ tài nguyên của service và dependency.
- Tránh retry storm và queue tăng không giới hạn.
- Khôi phục dần khi dependency hồi phục.
- Không làm mất hoặc nhân đôi business effect.

Degraded mode phải là hành vi được thiết kế và kiểm thử trước. Không nên để mỗi endpoint tự tạo fallback tùy ý khi lỗi xảy ra.

## 2. Lập bản đồ hành trình, chức năng và dependency

Bắt đầu từ hành trình nghiệp vụ thay vì danh sách service. Với mỗi hành trình, phân rã các bước và dependency bắt buộc.

Ví dụ hành trình đọc thông tin đơn hàng:

~~~text
Client
  |
  v
Order API
  |------> Identity provider
  |------> Order database
  |------> Cache
  |------> Search/index service (tùy chọn)
  |
  v
Response
~~~

Nếu search service chỉ phục vụ bộ lọc nâng cao, hệ thống có thể vẫn trả thông tin đơn từ database và ẩn bộ lọc đó. Nếu identity provider không thể xác minh danh tính, hệ thống không được tự động bỏ qua xác thực chỉ để giữ availability.

### Dependency map cần ghi

- Tên dependency và owner.
- Chức năng nào gọi dependency.
- Dependency nằm trên critical path hay chỉ hỗ trợ.
- Giao thức và timeout.
- Mức độ quan trọng của dữ liệu.
- Cách phát hiện lỗi và trạng thái health.
- Có cache, replica, queue hoặc fallback không.
- Quota, concurrency và giới hạn tài nguyên.
- Hành vi khi timeout, lỗi xác thực, lỗi dữ liệu hoặc response không rõ.
- Điều kiện phục hồi và cách kiểm tra lại.

Một dependency có thể thiết yếu với chức năng này nhưng tùy chọn với chức năng khác. Không gán một mức critical duy nhất cho toàn service nếu từng journey có yêu cầu khác nhau.

## 3. Phân loại chức năng theo mức thiết yếu

Một cách thực hành là chia chức năng thành các nhóm ưu tiên. Tên nhóm có thể thay đổi theo tổ chức, nhưng ý nghĩa và thứ tự cần rõ.

| Nhóm | Ý nghĩa | Hành vi khi dependency lỗi |
|---|---|---|
| P0 – An toàn và tính đúng đắn | Xác thực, quyền truy cập, tính toàn vẹn, ngăn giao dịch sai | Giữ nguyên kiểm soát; từ chối nếu không thể bảo đảm |
| P1 – Chức năng nghiệp vụ cốt lõi | Thao tác tạo giá trị chính cho người dùng | Ưu tiên tài nguyên và dependency còn hoạt động |
| P2 – Chức năng hỗ trợ | Tìm kiếm nâng cao, lịch sử mở rộng, báo cáo phụ | Có thể dùng dữ liệu stale, giới hạn hoặc tạm ngừng |
| P3 – Tiện ích không thiết yếu | Gợi ý, hoạt ảnh, enrichment, telemetry phụ | Có thể tắt hoặc trì hoãn trước |
| Background | Batch, đồng bộ, tái lập chỉ mục | Có thể giảm tốc hoặc tạm dừng có kiểm soát |

P0 không có nghĩa là luôn phải phục vụ bằng mọi giá. Một kiểm soát an toàn hoặc invariant có thể buộc hệ thống từ chối operation. Ví dụ không thể xác minh quyền truy cập thì fail-closed có thể là hành vi đúng.

### Tiêu chí phân loại

Đánh giá mỗi chức năng theo:
- Tác động nếu không hoạt động.
- Tác động nếu trả dữ liệu stale hoặc kết quả không chắc chắn.
- Mức độ bắt buộc của dependency.
- Khả năng trì hoãn hoặc chạy lại.
- Khả năng bù trừ nếu một bước đã thực hiện.
- Số người dùng và tenant bị ảnh hưởng.
- Nghĩa vụ pháp lý, tài chính hoặc bảo mật.
- RTO/RPO và SLO liên quan.

Không ưu tiên theo số lượt truy cập đơn thuần. Một thao tác ít dùng nhưng ghi ledger hoặc kiểm tra quyền có thể quan trọng hơn một chức năng được gọi rất thường xuyên.

## 4. Viết degraded-mode contract cho từng chức năng

Mỗi chức năng cần có contract mô tả hành vi bình thường và hành vi khi dependency suy giảm.

Contract nên nêu:
- Dependency nào có thể lỗi.
- Điều kiện nào kích hoạt degraded mode.
- Chức năng nào tiếp tục, giảm chất lượng, trì hoãn hoặc từ chối.
- Dữ liệu fallback lấy từ đâu và stale tối đa bao lâu.
- Response báo degraded ra sao.
- Có được phép ghi tạm hay không.
- Operation nào không được retry tự động.
- Cách theo dõi trạng thái pending/unresolved.
- Điều kiện thoát degraded mode.
- Owner và runbook.

### Ví dụ contract

| Chức năng | Dependency lỗi | Hành vi được phép | Hành vi không được phép |
|---|---|---|---|
| Xem catalog | Search | Dùng catalog cache và bỏ bộ lọc nâng cao | Báo kết quả tìm kiếm mới nhất khi index không sẵn sàng |
| Xem đơn hàng | Recommendation | Bỏ phần gợi ý | Chặn toàn bộ trang đơn hàng |
| Đặt hàng | Inventory | Có thể lưu draft; chỉ xác nhận khi reservation được xác minh | Báo đơn đã xác nhận khi chưa giữ được hàng |
| Thanh toán | Payment provider | Tra cứu trạng thái hoặc đánh dấu pending | Retry mù khi kết quả lần trước chưa rõ |
| Đăng nhập | Identity provider | Dùng session hợp lệ theo policy đã định | Bỏ qua kiểm tra quyền cho request mới |
| Gửi thông báo | Notification provider | Ghi outbox/queue nếu còn capacity | Báo đã gửi thành công khi provider chưa nhận |

Contract cần phân biệt accepted, pending, committed và completed. Một request được nhận vào queue không đồng nghĩa công việc đã hoàn tất.

## 5. Xác định critical path và dependency tùy chọn

Một journey có thể có nhiều nhánh chạy song song. Chỉ các dependency cần thiết để tạo kết quả cuối mới nằm trên critical path.

Ví dụ tạo đơn:
- Identity: bắt buộc để xác định người dùng và quyền.
- Order database: bắt buộc để lưu đơn.
- Inventory: bắt buộc để xác nhận reservation theo contract.
- Payment: bắt buộc nếu đơn cần thanh toán ngay.
- Recommendation: tùy chọn.
- Email notification: có thể bất đồng bộ.
- Analytics: có thể xử lý sau.

Khi recommendation lỗi, không nên để nó chặn order creation. Khi inventory lỗi và không thể xác nhận tồn kho, có thể lưu draft nhưng không được chuyển sang trạng thái confirmed nếu invariant yêu cầu reservation.

### Dependency criticality matrix

| Dependency | Journey | Criticality | Degraded behavior |
|---|---|---|---|
| Identity | Login, update account | Bắt buộc | Giữ session đã xác thực trong giới hạn policy; chặn thao tác cần xác minh mới |
| Order DB | Create/read order | Bắt buộc | Read replica/cache nếu contract cho phép; không xác nhận write chưa commit |
| Search | Search/filter | Hỗ trợ | Dùng index/cache cũ hoặc bỏ chức năng nâng cao |
| Payment | Checkout | Bắt buộc cho commit thanh toán | Pending/unknown, tra cứu idempotent; không retry mù |
| Notification | Post-order notification | Hỗ trợ bất đồng bộ | Outbox và retry có giới hạn |
| Analytics | Dashboard/report | Không thiết yếu tức thời | Tạm dừng ingest hoặc giảm freshness |

## 6. Chọn fail-open hay fail-closed theo loại rủi ro

Fail-open cho phép một phần chức năng tiếp tục khi dependency hoặc kiểm soát phụ trợ lỗi. Fail-closed từ chối thao tác nếu không thể xác minh điều kiện cần thiết.

Không có lựa chọn chung cho mọi dependency. Quyết định phải dựa trên hậu quả của việc cho phép và hậu quả của việc từ chối.

### Khi fail-open có thể phù hợp

- Recommendation hoặc personalization không sẵn sàng.
- Một enrichment field không ảnh hưởng quyết định cốt lõi.
- Analytics pipeline chậm.
- Cache miss có thể chuyển sang nguồn dữ liệu có thẩm quyền.
- Một chức năng hiển thị có thể dùng dữ liệu stale trong giới hạn rõ.

### Khi fail-closed thường cần thiết

- Không thể xác minh quyền hoặc danh tính cho operation nhạy cảm.
- Không thể bảo đảm transaction hoặc ledger correctness.
- Không thể xác nhận reservation nhưng nghiệp vụ không cho phép oversell.
- Không thể xác định payment đã thực hiện hay chưa.
- Không thể kiểm tra invariant trước khi commit.
- Không thể bảo đảm dữ liệu ghi được lưu bền vững theo contract.

### Bảng quyết định

| Câu hỏi | Nếu có | Hướng xử lý |
|---|---|---|
| Fallback có giữ invariant không? | Có | Có thể tiếp tục trong phạm vi fallback |
| Dữ liệu stale có thể gây quyết định sai? | Có | Giới hạn stale hoặc từ chối |
| Side effect có thể tạo trùng? | Có | Idempotency/tra cứu trạng thái trước retry |
| Quyền truy cập không thể xác minh? | Có | Fail-closed |
| Chức năng có thể trì hoãn mà không mất dữ liệu? | Có | Queue/outbox có giới hạn |
| Fallback làm tăng tải lên dependency lỗi? | Có | Không chuyển traffic mù; giới hạn hoặc shed load |

Fail-open không đồng nghĩa bỏ qua mọi kiểm soát. Fail-closed cũng không đồng nghĩa tắt toàn bộ service. Có thể từ chối một operation cụ thể trong khi các chức năng khác tiếp tục.

## 7. Thiết kế fallback và dữ liệu stale

Fallback là phương án thay thế khi dependency chính không sẵn sàng. Fallback có thể là cache, replica, dữ liệu snapshot, chức năng rút gọn, queue hoặc phản hồi lỗi có thể xử lý.

### Cache fallback

Cần xác định:
- TTL và maximum staleness.
- Cache có được làm mới khi dependency đang lỗi không.
- Dữ liệu stale có hiển thị timestamp hoặc trạng thái không.
- Có field nào không được phép stale.
- Cache miss sẽ làm gì.
- Cache có thể gây stampede khi dependency hồi phục không.

Ví dụ catalog có thể chấp nhận stale vài phút, nhưng trạng thái tồn kho hoặc quyền truy cập thường cần dữ liệu mới hơn. Không dùng cache stale cho quyết định có side effect nếu contract không cho phép.

### Read replica fallback

Replica có thể tiếp tục phục vụ đọc nhưng có replication lag. Cần:
- Đo lag và watermark.
- Giới hạn stale theo từng query.
- Phân biệt read-after-write với eventual read.
- Tránh dùng dữ liệu cũ để ghi đè version mới.
- Trả trạng thái degraded nếu vượt freshness target.

### Static/default fallback

Giá trị mặc định chỉ phù hợp khi semantics an toàn. Không dùng default như một giá trị nghiệp vụ giả. Ví dụ nếu không lấy được giá vận chuyển, không nên âm thầm dùng 0; có thể ẩn báo giá hoặc trả trạng thái tạm thời không khả dụng.

## 8. Timeout, retry và circuit breaker

Timeout giới hạn thời gian một request chờ dependency. Retry có thể giúp vượt lỗi tạm thời, nhưng retry không giới hạn sẽ làm dependency đang lỗi quá tải hơn. Circuit breaker ngăn tiếp tục gọi dependency khi tỷ lệ lỗi hoặc timeout vượt ngưỡng.

### Timeout

- Đặt deadline theo journey và phân bổ ngân sách cho từng dependency.
- Timeout phải nhỏ hơn thời gian tối đa của request tổng thể.
- Tránh mỗi tầng retry/timeout độc lập làm tổng thời gian vượt SLA.
- Ghi rõ timeout không xác định kết quả nếu operation có thể đã commit.

### Retry

- Chỉ retry lỗi có khả năng tạm thời.
- Dùng exponential backoff và jitter.
- Có retry budget hoặc giới hạn attempts.
- Dùng idempotency key cho side effect.
- Không retry khi trạng thái giao dịch chưa rõ nếu chưa tra cứu.
- Tránh retry đồng thời ở nhiều tầng.

### Circuit breaker

Các trạng thái thường gồm:
- Closed: cho request đi qua và theo dõi kết quả.
- Open: từ chối nhanh hoặc chuyển fallback.
- Half-open: cho một lượng probe giới hạn để kiểm tra phục hồi.

Circuit breaker cần:
- Threshold theo lỗi/timeout.
- Rolling window.
- Open duration.
- Probe concurrency.
- Reset behavior.
- Metric và alert.
- Chính sách fallback khi open.

Không đặt threshold quá nhạy khiến breaker flapping; cũng không để breaker mở quá lâu sau khi dependency đã hồi phục. Phải kiểm thử cả lỗi thật và probe thành công.

## 9. Bulkhead và giới hạn tài nguyên

Bulkhead cô lập tài nguyên để một dependency hoặc nhóm request không chiếm hết capacity của service.

Có thể tách:
- Connection pool theo dependency.
- Thread pool hoặc worker pool theo chức năng.
- Semaphore/concurrency limit.
- Queue riêng cho background task.
- CPU/memory quota.
- Tenant-level quota.
- Priority queue hoặc reserved capacity cho chức năng cốt lõi.

Ví dụ search service chậm không nên chiếm toàn bộ thread pool khiến order lookup cũng không thể chạy.

### Thiết kế giới hạn

- Xác định capacity tổng và capacity dành riêng cho P0/P1.
- Giới hạn concurrent call theo dependency.
- Đặt queue capacity và maximum wait.
- Từ chối sớm khi vượt ngưỡng.
- Theo dõi saturation, queue age và rejection.
- Kiểm tra giới hạn không làm starvation chức năng ưu tiên thấp kéo dài vô hạn nếu chúng vẫn có deadline.

Reserved capacity phải dựa trên workload và tài nguyên thực tế. Không đặt quota tổng vượt khả năng backend hoặc tạo nhiều pool mà tổng connection cộng lại làm database quá tải.

## 10. Load shedding và ưu tiên traffic

Khi service gần quá tải, load shedding chủ động từ chối hoặc trì hoãn công việc ít quan trọng để bảo vệ chức năng thiết yếu.

### Các chính sách có thể dùng

- Từ chối P3 trước P2.
- Giảm tần suất refresh hoặc recommendation.
- Giới hạn request theo tenant.
- Giảm concurrency tới dependency lỗi.
- Tạm ngừng batch và background processing.
- Trả 429/503 có retry guidance phù hợp.
- Giữ capacity dự phòng cho thao tác cốt lõi.
- Áp dụng admission control dựa trên queue age hoặc saturation.

### Không chỉ dựa vào HTTP status

Một request bị từ chối có thể là hành vi đúng của load shedding. Cần phân biệt:
- Rejected before acceptance.
- Accepted for asynchronous processing.
- Pending.
- Committed.
- Completed.
- Failed/compensated.
- Unresolved.

Không báo success cho công việc chỉ mới được nhận. Không retry ngay một response 429/503 nếu retry policy không có backoff/jitter và retry budget.

## 11. Queue và xử lý bất đồng bộ có giới hạn

Queue có thể tách producer khỏi dependency chậm, nhưng queue không tạo capacity vô hạn. Khi dependency lỗi lâu, backlog tăng có thể làm cạn disk, memory hoặc retention.

Cần đặt:
- Maximum queue depth/bytes.
- Maximum oldest age.
- Message TTL.
- Producer admission policy.
- Consumer concurrency cap.
- Retry/backoff.
- Dead-letter policy.
- Priority hoặc class of service.
- Backlog drain target.
- Cách đối soát message đã nhận và business effect.

### Khi queue gần đầy

- Từ chối nhận thêm công việc không thiết yếu.
- Giữ capacity cho operation ưu tiên cao nếu contract cho phép.
- Không ACK trước khi business effect bền vững.
- Chuyển poison message theo policy.
- Thông báo trạng thái pending rõ ràng.
- Không drop message im lặng.
- Theo dõi goodput và oldest age.

Nếu producer nhận 202 Accepted, contract phải nói rõ công việc còn pending và cách tra cứu trạng thái. Không diễn giải 202 như kết quả cuối.

## 12. Bảo vệ tính toàn vẹn dữ liệu trong degraded mode

Suy giảm không được biến thành dữ liệu sai. Khi dependency không thể cung cấp dữ liệu hoặc xác nhận cần thiết, hệ thống phải giữ invariant.

### Các nguyên tắc

- Không xác nhận transaction trước khi commit theo contract.
- Dùng idempotency key cho retry có side effect.
- Dùng outbox/inbox khi cần phối hợp database và message.
- Đánh dấu trạng thái pending/unknown thay vì đoán kết quả.
- Không dùng stale data để ghi đè dữ liệu mới hơn.
- Dùng version/conditional update cho concurrent write.
- Có reconciliation sau khi dependency hồi phục.
- Lưu audit trail cho compensation và correction.

### Ví dụ payment provider timeout

Caller gửi payment request. Provider có thể đã thu tiền nhưng response bị timeout. Nếu service retry với request mới, có thể thu tiền lần hai.

Hành vi an toàn:
1. Gửi payment với idempotency key ổn định.
2. Khi timeout, đánh dấu kết quả chưa rõ.
3. Tra cứu provider theo key/reference.
4. Nếu đã thành công, lưu kết quả và tiếp tục workflow.
5. Nếu chưa thực hiện và provider xác nhận, retry theo policy.
6. Nếu vẫn chưa xác định, giữ pending/unresolved và reconciliation.
7. Chỉ thông báo trạng thái cuối khi có bằng chứng.

Không dùng fallback “payment thành công mặc định” để giữ conversion rate.

## 13. Khôi phục khi dependency hồi phục

Dependency vừa trả success trở lại chưa chắc đã sẵn sàng nhận toàn bộ traffic. Có thể còn replication lag, queue backlog, cache cold, rate limit hoặc trạng thái circuit breaker chưa ổn định.

### Recovery sequence

1. Xác nhận health bằng probe an toàn.
2. Kiểm tra dependency có capacity và dữ liệu nhất quán.
3. Chuyển circuit breaker sang half-open.
4. Gửi một lượng probe giới hạn.
5. Tăng traffic theo bước.
6. Theo dõi latency, error rate, saturation và retry.
7. Xả backlog theo concurrency cap.
8. Chạy reconciliation cho operation pending/unresolved.
9. Làm mới cache có kiểm soát, tránh stampede.
10. Chỉ đóng degraded mode khi SLI ổn định trong settling window.

### Không khôi phục quá nhanh

Nếu mọi client retry cùng lúc khi dependency vừa hồi phục, retry storm có thể làm nó sập lại. Dùng jitter, ramp-up và admission control. Nếu dependency có rate limit, tôn trọng quota và retry-after.

### Điều kiện thoát degraded mode

- Probe thành công theo policy.
- Dependency health ổn định.
- Latency và error rate dưới threshold.
- Replication lag/freshness trong giới hạn.
- Queue backlog giảm theo mục tiêu.
- Không còn unresolved operation vượt deadline.
- Invariant và reconciliation đạt.
- Circuit breaker không flapping.
- Owner hoặc automation xác nhận state transition.

## 14. Thiết kế ma trận dependency failure

Mỗi dependency cần được thử ở nhiều kiểu lỗi, không chỉ một lần ngắt hoàn toàn.

| Failure mode | Ví dụ | Hành vi cần xác minh |
|---|---|---|
| Timeout | Dependency không trả lời đúng deadline | Fallback hoặc từ chối rõ, không giữ tài nguyên vô hạn |
| 5xx | Dependency trả lỗi server | Retry có giới hạn, breaker hoạt động |
| 429/throttling | Quota bị vượt | Tôn trọng retry-after, giảm tốc |
| Network partition | Không thể kết nối | Không tạo retry storm hoặc side effect trùng |
| Latency cao | Tail latency tăng | Bulkhead bảo vệ chức năng khác |
| Partial response | Thiếu field hoặc dữ liệu không đầy đủ | Validation và fallback đúng |
| Stale data | Replica/cache chậm | Freshness guard ngăn quyết định sai |
| Auth failure | Credential hết hạn | Không fail-open cho chức năng nhạy cảm |
| Capacity exhaustion | Pool/queue đầy | Load shedding theo priority |
| Recovery flapping | Dependency lên/xuống liên tục | Probe và breaker ổn định |
| Data corruption | Response hợp lệ cú pháp nhưng sai | Invariant và reconciliation phát hiện |

Với mỗi scenario ghi:
- Dependency và fault scope.
- Journey/chức năng bị ảnh hưởng.
- Priority class.
- Expected degraded behavior.
- SLI và invariant.
- Stop condition.
- Recovery procedure.
- Evidence cần thu.

## 15. Test case mẫu: search dependency lỗi nhưng checkout vẫn hoạt động

**ID:** DEG-ESSENTIAL-SEARCH-01

**Mục tiêu:** xác minh search failure không làm gián đoạn chức năng checkout và không khiến service dùng dữ liệu stale cho quyết định tồn kho.

**Tiền điều kiện:**
- Search là dependency hỗ trợ, không nằm trên critical path checkout.
- Inventory và order service có contract riêng.
- Có synthetic catalog, account và order.
- Có thể inject timeout/5xx cho search.
- Có metric theo journey và dependency.
- Có stop condition và kill switch.

**Thực hiện:**
1. Chạy baseline cho search, product detail và checkout.
2. Gây timeout hoặc 5xx có kiểm soát cho search.
3. Tiếp tục gửi search request và checkout journey.
4. Xác minh search chuyển sang cache/fallback hoặc trả lỗi chức năng tìm kiếm.
5. Xác minh checkout không chờ search và vẫn thực hiện các kiểm tra inventory/order bắt buộc.
6. Theo dõi connection/thread pool để bảo đảm search không chiếm capacity checkout.
7. Khôi phục search dependency.
8. Chuyển breaker qua half-open và tăng traffic dần.
9. Xác minh cache refresh không tạo stampede.
10. Đối soát đơn hàng và trạng thái cuối.

**Tiêu chí đạt:**
- Checkout journey đạt SLO hoặc degraded target đã định.
- Search được đánh dấu degraded và không báo kết quả mới nhất giả.
- Không có order confirmed khi inventory chưa được xác nhận.
- Không có duplicate side effect.
- Search failure không làm cạn pool dùng chung.
- Dependency hồi phục không gây retry storm.
- SLI, breaker transition và evidence có thể truy nguyên.

## 16. Đo lường degraded mode

Cần biết chức năng nào đang suy giảm, dependency nào gây ra và người dùng đang nhận chất lượng nào.

### SLI và metrics

- Journey success theo priority class.
- Request rejection/shedding rate.
- Fallback activation rate.
- Cache hit và stale age.
- Dependency timeout/5xx/429.
- Circuit breaker state và transition.
- Bulkhead saturation và queue wait.
- Retry amplification.
- Queue depth và oldest age.
- Verified goodput.
- Pending/unresolved operation.
- Data invariant violation.
- Recovery probe success và settling time.

Không dùng resource ID hoặc transaction ID có cardinality cao làm metric label. Dùng log/trace cho correlation và metric theo dependency, journey, operation class, region và deployment cohort.

### Trạng thái response

Response có thể mang:
- Normal: xử lý theo đường bình thường.
- Degraded: đã dùng fallback hoặc bỏ chức năng phụ.
- Pending: đã nhận nhưng chưa hoàn tất.
- Rejected: từ chối trước khi nhận trách nhiệm.
- Unavailable: không có phương án an toàn để phục vụ.
- Unknown: chưa xác định kết quả của operation.

Trạng thái cần có semantics rõ trong API/event contract. Không chỉ dựa vào một header tùy ý nếu client không biết cách xử lý.

## 17. Tiêu chí đạt/rớt

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Priority | P0/P1 được bảo vệ theo contract | Chức năng phụ chiếm capacity cốt lõi |
| Fallback | Fallback đúng semantics và stale limit | Trả dữ liệu stale gây quyết định sai |
| Security | Kiểm soát quyền vẫn được giữ | Bỏ qua xác thực khi dependency lỗi |
| Data correctness | Invariant và transaction semantics đúng | Success giả, duplicate hoặc data loss |
| Isolation | Pool/worker/queue được cô lập | Một dependency làm cạn tài nguyên toàn service |
| Retry | Có budget, backoff và idempotency | Retry storm hoặc duplicate effect |
| Load shedding | Từ chối rõ theo priority | Drop im lặng hoặc nhận quá capacity |
| Recovery | Ramp-up và backlog drain có kiểm soát | Dependency bị quá tải lại khi vừa hồi phục |
| Observability | Degraded state và dependency cause truy nguyên được | Không biết chức năng nào đang suy giảm |
| SLO/RTO | Mục tiêu degraded/recovery được đáp ứng | Journey trọng yếu vượt ngưỡng mà không có trạng thái rõ |

Một chức năng bị từ chối có chủ đích có thể là hành vi đúng nếu dependency không cho phép xử lý an toàn. Một fallback trả dữ liệu stale có thể đạt nếu nằm trong freshness contract. Điều kiện quyết định là hành vi có đúng hợp đồng và không vi phạm invariant hay không.

## 18. Những sai lầm thường gặp

**Tắt toàn bộ service khi một dependency lỗi.** Chức năng không phụ thuộc vẫn có thể hoạt động. Phân loại critical path.

**Fail-open cho mọi dependency.** Có thể bỏ qua xác thực hoặc xác nhận giao dịch. Chọn policy theo hậu quả.

**Dùng cache stale cho dữ liệu quyết định ghi.** Có thể oversell hoặc ghi đè state mới. Đặt freshness guard.

**Retry vô hạn.** Làm dependency lỗi quá tải hơn. Dùng backoff, jitter và retry budget.

**Dùng một connection pool cho mọi chức năng.** Search chậm có thể làm checkout bị block. Cô lập bằng bulkhead.

**Queue không có giới hạn.** Backlog có thể làm cạn disk/memory. Đặt capacity, TTL và admission policy.

**Báo accepted như completed.** Người dùng nghĩ giao dịch đã xong dù chỉ mới vào queue. Phân biệt pending và committed.

**Đóng circuit breaker ngay khi một probe thành công.** Dependency có thể chưa đủ capacity. Dùng half-open và ramp-up.

**Khôi phục toàn bộ traffic cùng lúc.** Có thể tạo retry storm hoặc cache stampede. Tăng dần theo capacity.

**Không reconciliation operation chưa rõ.** Timeout có thể đã tạo side effect. Tra cứu theo idempotency key.

**Chỉ đo health của dependency.** Dependency có thể trả 200 nhưng dữ liệu sai hoặc quá cũ. Kiểm tra correctness và freshness.

**Không xác định điều kiện thoát degraded mode.** Service có thể ở degraded quá lâu hoặc chuyển trạng thái liên tục. Định nghĩa recovery gate và settling window.

## 19. Checklist ưu tiên chức năng thiết yếu khi dependency gặp sự cố

### Thiết kế

- [ ] Journey và critical path được mô tả.
- [ ] Dependency map có owner, timeout, quota và failure mode.
- [ ] Chức năng được phân loại theo mức thiết yếu.
- [ ] Degraded-mode contract nêu hành vi cho từng dependency.
- [ ] Fail-open/fail-closed được chọn theo rủi ro.
- [ ] Cache/replica có freshness limit.
- [ ] Timeout, retry, circuit breaker và bulkhead có policy.
- [ ] Queue có capacity, TTL và admission control.
- [ ] Idempotency và reconciliation bảo vệ side effect.
- [ ] Security và data invariant không bị bỏ qua.

### Kiểm thử

- [ ] Timeout, 5xx, 429, partition và latency cao.
- [ ] Partial response, stale data và auth failure.
- [ ] Queue/pool exhaustion và load shedding.
- [ ] Dependency lỗi không làm cạn capacity chức năng cốt lõi.
- [ ] Fallback không tạo success giả hoặc dữ liệu sai.
- [ ] Retry không tạo duplicate hoặc retry storm.
- [ ] Circuit breaker open/half-open/closed được kiểm tra.
- [ ] Dependency flapping và recovery ramp-up được thử.
- [ ] Pending/unresolved operation được reconciliation.
- [ ] SLI và business journey được đo trong degraded mode.

### Phục hồi và bằng chứng

- [ ] Recovery probe có ngưỡng và concurrency giới hạn.
- [ ] Traffic tăng dần theo capacity.
- [ ] Cache refresh không gây stampede.
- [ ] Queue backlog drain theo goodput và deadline.
- [ ] Circuit breaker thoát degraded mode ổn định.
- [ ] Invariant và side effect được đối soát.
- [ ] Evidence có Experiment ID, Run ID, Fault ID và dependency version.
- [ ] Owner, stop condition và rollback/kill switch được ghi.
- [ ] Target, actual, gap và limitation được báo cáo.

Ưu tiên chức năng thiết yếu khi dependency gặp sự cố giúp hệ thống giữ lại phần giá trị quan trọng nhất mà vẫn bảo vệ tính đúng đắn. Khi critical path được xác định, degraded behavior được quy định theo từng chức năng, tài nguyên được cô lập, retry và load shedding có giới hạn, còn recovery được kiểm tra bằng probe, ramp-up và reconciliation, nhóm có thể chứng minh lỗi dependency không nhất thiết biến thành outage toàn hệ thống hoặc dữ liệu sai.
