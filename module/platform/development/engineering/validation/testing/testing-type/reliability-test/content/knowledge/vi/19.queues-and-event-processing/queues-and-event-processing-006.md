# Retry queue, dead-letter và message không xử lý được

Trong hệ thống xử lý sự kiện, một message có thể thất bại vì dependency tạm thời không sẵn sàng, consumer bị restart, dữ liệu đầu vào không hợp lệ hoặc handler gặp lỗi nghiệp vụ. Nếu broker và consumer chỉ có hai lựa chọn là acknowledge hoặc gửi lại ngay lập tức, một message lỗi có thể bị lặp liên tục, chiếm worker, làm tăng tải dependency và chặn các message khác.

Retry queue và dead-letter queue (DLQ) giúp tách việc thử lại khỏi luồng xử lý chính. Retry queue giữ message để xử lý lại sau một khoảng chờ; dead-letter queue giữ message đã vượt policy retry hoặc không thể xử lý tự động để điều tra và quyết định bước tiếp theo. Hai cơ chế này chỉ có ích khi đi cùng phân loại lỗi, giới hạn attempt, idempotency, bảo toàn thứ tự khi cần và quy trình replay có kiểm soát.

Bài học này thuộc chương **Queue và xử lý sự kiện** của module **kiểm thử độ tin cậy**, tập trung vào **Retry queue, dead-letter và message không xử lý được**. Nội dung giải thích vòng đời message, retry có delay, poison message, DLQ, redrive/replay, ordering, deduplication, quan sát và vận hành. Các kịch bản kiểm thử xác minh message không bị mất hoặc xử lý trùng ngoài contract, backlog phục hồi đúng giới hạn và SLI/SLO cùng RTO/RPO được chứng minh bằng evidence.

## 1. Vòng đời message và quyết định xử lý

Một message thường đi qua các trạng thái:
1. Producer tạo logical event và publish.
2. Broker nhận message và lưu theo durability contract.
3. Consumer nhận message hoặc lease/lock delivery.
4. Handler kiểm tra schema, quyền và business precondition.
5. Handler thực hiện side effect hoặc chuyển message sang trạng thái xử lý tiếp.
6. Consumer acknowledge khi đã đạt điều kiện hoàn tất.
7. Nếu xử lý thất bại, message được retry, trì hoãn, từ chối hoặc đưa vào DLQ theo policy.

Cần định nghĩa rõ thời điểm message được xem là hoàn tất. Nếu consumer acknowledge trước khi side effect bền vững, process crash có thể làm mất công việc. Nếu side effect đã commit nhưng ack chưa gửi, broker có thể redeliver và handler cần idempotency để tránh thực hiện hai lần.

### 1.1. Delivery không đồng nghĩa với logical processing

Một logical message có thể được giao nhiều lần. Mỗi lần broker giao là một delivery attempt; handler có thể tạo thêm các downstream attempts khi gọi dependency.

Phân biệt:
- **Message ID:** định danh message ổn định.
- **Event ID:** định danh sự kiện nghiệp vụ.
- **Logical operation ID:** định danh thao tác cần hoàn tất.
- **Delivery count:** số lần broker giao message, theo semantics của broker.
- **Handler attempt:** số lần ứng dụng thực sự chạy handler.
- **Dependency attempt:** số lần handler gọi dependency.
- **Redrive count:** số lần message được đưa từ DLQ trở lại luồng xử lý.

Không cộng các loại attempt thành một con số duy nhất. Một message được giao 3 lần, handler chạy 2 lần và mỗi lần gọi dependency 4 lần có thể tạo 8 downstream calls nhưng vẫn chỉ là một logical operation.

### 1.2. Acknowledge, reject và retry

Tên thao tác khác nhau giữa các broker, nhưng cần hiểu semantics:
- **Ack/commit offset:** xác nhận message đã được xử lý theo contract.
- **Nack/reject with requeue:** từ chối delivery và yêu cầu broker giao lại; có thể tạo redelivery ngay.
- **Nack without requeue/dead-letter:** từ chối message và chuyển theo dead-letter policy nếu broker hỗ trợ.
- **Visibility timeout/lease expiry:** message trở nên có thể được giao lại nếu consumer không hoàn tất hoặc không gia hạn lease.
- **Delayed retry:** message được giữ ở một queue/topic hoặc scheduler đến thời điểm thử lại.

Không giả định mọi broker đều có cùng cơ chế DLQ hoặc retry. Cần kiểm tra cấu hình cụ thể về ack, visibility, delivery count, TTL, dead-letter exchange/policy, offset commit và ordering.

## 2. Phân loại lỗi trước khi đưa message vào retry

Không phải lỗi nào cũng nên retry. Một policy tốt phân biệt ít nhất bốn nhóm.

### 2.1. Lỗi transient

Lỗi có thể tự hết sau khi dependency hoặc hạ tầng hồi phục:
- HTTP 503 hoặc gRPC UNAVAILABLE từ dependency.
- Connection reset hoặc temporary DNS failure.
- Database failover đang diễn ra.
- Rate limit có thời điểm phục hồi.
- Temporary storage/network interruption.
- Consumer bị gián đoạn trong khi broker vẫn giữ message.

Có thể retry với backoff, jitter, deadline và retry budget nếu operation an toàn.

### 2.2. Lỗi permanent hoặc deterministic

Lỗi sẽ tiếp tục xảy ra nếu gửi lại cùng message trong cùng điều kiện:
- Payload sai schema hoặc thiếu field bắt buộc.
- Event version không được consumer hỗ trợ.
- Enum hoặc value không hợp lệ.
- Signature/checksum sai.
- Business rule từ chối vĩnh viễn.
- Resource ID sai hoặc không tồn tại theo contract.
- Message không đủ metadata để xác định tenant hoặc operation.

Không đưa các lỗi này vào retry loop vô hạn. Chuyển DLQ hoặc quarantine kèm reason code và evidence.

### 2.3. Lỗi conflict cần thay đổi trạng thái

Một số lỗi có thể xử lý lại sau khi đọc state mới hoặc chờ điều kiện:
- Optimistic concurrency conflict.
- Database serialization failure hoặc deadlock victim sau rollback.
- Resource đang ở trạng thái chưa sẵn sàng.
- Event đến trước event phụ thuộc.
- Version precondition chưa thỏa.
- Một partition hoặc key đang được xử lý bởi owner khác.

Retry phải có bước giải quyết conflict, ví dụ đọc lại state, đợi dependency event hoặc dùng ordering key. Gửi lại nguyên trạng liên tục thường không tạo tiến triển.

### 2.4. Outcome unknown

Consumer có thể không biết side effect đã commit chưa:
- Database commit thành công nhưng consumer chết trước ack.
- External API đã tạo payment nhưng response bị mất.
- Message publish downstream thành công nhưng producer timeout trước khi nhận xác nhận.
- Consumer xử lý xong nhưng broker mất kết nối trước khi commit offset.

Đây không phải bằng chứng rằng thao tác thất bại. Cần idempotency, inbox/deduplication hoặc reconciliation trước khi tạo side effect lần nữa.

## 3. Retry queue là gì?

Retry queue là nơi giữ message để thử lại sau một khoảng thời gian hoặc khi một điều kiện được thỏa mãn. Thay vì nack rồi requeue ngay vào hàng đợi chính, consumer có thể chuyển message sang retry queue với metadata về attempt và thời điểm thử lại.

Một kiến trúc thường có:
- **Main queue/topic:** nhận message mới.
- **Consumer group:** xử lý message chính.
- **Retry queue/topic:** giữ message chờ retry.
- **Scheduler/delay mechanism:** quyết định thời điểm message được phép xử lý lại.
- **DLQ:** giữ message đã vượt policy hoặc không thể xử lý.
- **Replay/redrive worker:** đưa message đủ điều kiện trở lại luồng chính.

Retry queue có thể được triển khai bằng queue riêng có TTL, delayed message, scheduled delivery, topic theo retry tier hoặc một scheduler lưu thời điểm due. Lựa chọn phụ thuộc khả năng broker, yêu cầu ordering, throughput và độ chính xác thời gian.

### 3.1. Tại sao không retry ngay trong consumer?

Nếu consumer giữ thread và retry liên tục:
- Worker bị chiếm trong lúc chờ dependency.
- Message khác bị chậm.
- Nhiều consumer có thể đồng bộ retry.
- Retry traffic tăng đúng lúc dependency đang yếu.
- Visibility timeout có thể hết và broker giao trùng.
- Shutdown/restart làm attempt state khó kiểm soát.

Retry queue cho phép consumer giải phóng worker và để scheduler/broker quản lý thời điểm thử lại. Tuy vậy, chuyển sang retry queue cũng là một thao tác publish; cần bảo đảm message không bị mất giữa publish retry và ack message gốc.

### 3.2. Atomic handoff giữa queue chính và retry queue

Một rủi ro quan trọng là:
1. Consumer publish message sang retry queue.
2. Retry publish thành công.
3. Consumer chết trước khi ack message gốc.
4. Broker giao lại message gốc.
5. Consumer publish thêm một bản retry.

Có thể dùng idempotent publish, outbox/inbox, deduplication key hoặc thiết kế retry transfer có thể lặp an toàn. Chỉ ack message gốc sau khi retry handoff đã được xác nhận bền vững theo contract.

Nếu hệ thống không có transaction xuyên broker, cần chấp nhận at-least-once và làm thao tác chuyển queue idempotent.

## 4. Thiết kế retry schedule

Retry schedule xác định message được thử lại khi nào và tối đa bao nhiêu lần.

### 4.1. Fixed delay

Ví dụ retry sau 5 giây ở mọi attempt. Cách này đơn giản nhưng có thể tạo synchronized retry nếu nhiều message cùng thất bại.

Phù hợp với:
- Một số lỗi ngắn, có giới hạn tần suất.
- Consumer có cơ chế jitter bổ sung.
- Dependency cung cấp một thời điểm retry rõ.

Không dùng fixed delay ngắn cho outage kéo dài hoặc hàng triệu message cùng lúc.

### 4.2. Exponential backoff

Thời gian chờ tăng theo attempt:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Ví dụ base 1 giây, cap 5 phút:
- Attempt 1: tối đa khoảng 1 giây.
- Attempt 2: tối đa khoảng 2 giây.
- Attempt 3: tối đa khoảng 4 giây.
- Các attempt sau tăng đến cap.

Exponential backoff giảm tốc độ retry khi lỗi kéo dài. Cần xác định attempt index bắt đầu từ 0 hay 1 để tránh lệch lịch.

### 4.3. Jitter

Jitter thêm ngẫu nhiên để nhiều consumer không retry cùng thời điểm. Với full jitter:

\[
wait_n \sim U(0,d_n)
\]

Có thể dùng equal jitter hoặc decorrelated jitter tùy policy. Dù chọn cách nào, cần có cap và deadline. Jitter không thay thế retry limit.

### 4.4. Retry-After và server-directed delay

Nếu dependency trả Retry-After hoặc một retry timestamp có cấu trúc:
- Không thử sớm hơn thời điểm được chỉ định.
- Kiểm tra message deadline và business expiry.
- Áp dụng cap nếu server value vượt giới hạn vận hành.
- Tránh đồng bộ hàng loạt message tại cùng timestamp.
- Ghi lại requested delay và actual scheduled time.

Nếu thời điểm retry vượt expiry của message, chuyển sang terminal handling hoặc DLQ theo policy; không giữ message vô hạn.

### 4.5. Retry tiers

Một số hệ thống dùng nhiều retry tier:
- Retry nhanh cho lỗi mạng ngắn.
- Retry trung hạn cho dependency recovery.
- Retry chậm cho lỗi có thể cần thời gian xử lý.
- DLQ sau khi hết attempt hoặc hết tuổi message.

Ví dụ:
- Tier 1: 5–30 giây.
- Tier 2: 1–5 phút.
- Tier 3: 15–60 phút.
- Sau đó DLQ.

Đây chỉ là ví dụ. Schedule cần dựa trên dependency recovery characteristics, business deadline, queue throughput và SLO.

## 5. Giới hạn attempt và message age

Một message cần có giới hạn rõ:
- Maximum delivery/handler attempts.
- Maximum retry age.
- Business expiry/deadline.
- Maximum redrive count.
- Maximum in-flight duration.
- Retry budget theo queue hoặc dependency.

Delivery count của broker không phải lúc nào cũng bằng số lần handler thực thi. Ví dụ, consumer có thể nhận message nhưng crash trước khi bắt đầu handler; hoặc broker redeliver do visibility timeout. Hãy định nghĩa attempt counter theo mục tiêu và lưu application attempt riêng nếu cần.

### 5.1. Max attempts

Nếu max attempts là 5, cần nói rõ:
- Tổng số delivery có bao gồm lần đầu không?
- Chỉ tăng counter khi handler bắt đầu hay khi broker giao?
- Lỗi trước khi handler chạy có tính vào limit không?
- Redrive từ DLQ reset hay giữ retry history?
- Một attempt có thể tạo bao nhiêu downstream calls?

Không thống nhất cách đếm sẽ làm hệ thống retry nhiều hơn policy dự kiến.

### 5.2. Message age và expiry

Message có thể không còn giá trị nghiệp vụ sau một thời điểm:
- Giá quote hết hạn.
- Reservation đã bị hủy.
- Notification không còn liên quan.
- Job vượt deadline.
- Event version cũ đã được thay thế.
- Command không còn hợp lệ theo state hiện tại.

Khi message hết hạn, không tiếp tục retry chỉ vì dependency đã phục hồi. Cần terminal outcome rõ: expired, cancelled, superseded hoặc dead-lettered.

## 6. Dead-letter queue (DLQ)

DLQ là nơi lưu message không thể hoặc không nên tiếp tục xử lý tự động theo retry policy. DLQ giúp cô lập poison message, giữ evidence và cho phép điều tra hoặc replay có kiểm soát.

DLQ không tự sửa message và không chứng minh message đã được xử lý. Một message trong DLQ thường vẫn là công việc chưa hoàn tất theo business contract cho đến khi được sửa, bỏ theo policy hoặc reconcile.

### 6.1. Khi nào chuyển vào DLQ?

Các trường hợp thường gặp:
- Đã vượt max attempts.
- Message quá tuổi hoặc hết business deadline.
- Payload/schema không hợp lệ.
- Consumer không hỗ trợ event version.
- Invariant bị vi phạm.
- Thiếu reference bắt buộc.
- Lỗi deterministic không có cách tự phục hồi.
- Message cần can thiệp thủ công.
- Replay tự động không an toàn.

Không chuyển mọi lỗi vào DLQ ngay. Lỗi transient ngắn có thể được xử lý bằng retry. Ngược lại, không retry poison message nhiều giờ nếu lỗi deterministic.

### 6.2. DLQ phải giữ metadata gốc

Nên giữ:
- Original message ID và event ID.
- Logical operation ID.
- Original queue/topic/partition.
- Original key/ordering key.
- Original timestamp và expiry.
- Payload hoặc reference đến payload an toàn.
- Schema/event version.
- Delivery count và handler attempt history.
- First/last failure time.
- Error class/code và reason.
- Consumer group, handler version và build.
- Correlation/trace ID.
- Retry schedule đã thực hiện.
- Run ID hoặc incident ID nếu có.

Không chỉ lưu exception text. Cần đủ thông tin để xác định vì sao message thất bại và có thể replay an toàn hay không.

### 6.3. Poison message

Poison message là message luôn làm consumer thất bại hoặc gây hành vi không an toàn. Ví dụ:
- JSON không parse được.
- Schema version không được hỗ trợ.
- Payload có field gây exception trong handler.
- Event tham chiếu đến state không tồn tại vĩnh viễn.
- Message chứa dữ liệu vi phạm invariant.
- Một handler bug khiến cùng message crash worker mỗi lần.

Poison message có thể làm head-of-line blocking trong queue có ordering. Cần phát hiện nhanh, giới hạn attempt và chuyển vào quarantine/DLQ theo policy.

### 6.4. DLQ không phải thùng rác

Message trong DLQ cần:
- Owner hoặc nhóm chịu trách nhiệm.
- Reason code.
- Severity/impact.
- Age và retention.
- Business disposition.
- Replay eligibility.
- Audit trail.
- Alert khi backlog hoặc oldest age vượt ngưỡng.

Không xóa message chỉ để làm dashboard DLQ về 0. Nếu message được bỏ theo business policy, phải ghi rõ lý do và bằng chứng quyết định.

## 7. Retry queue và DLQ khác nhau thế nào?

| Thuộc tính | Retry queue | Dead-letter queue |
|---|---|---|
| Mục đích | Chờ thử lại theo policy | Cô lập message không thể xử lý tự động |
| Điều kiện vào | Lỗi có thể hồi phục hoặc cần chờ | Hết attempt, lỗi permanent hoặc cần điều tra |
| Xử lý tiếp | Tự động theo lịch | Thường cần triage hoặc redrive có kiểm soát |
| Metadata | Attempt, due time, error | Toàn bộ history và reason |
| TTL | Theo retry schedule/expiry | Theo retention và audit policy |
| Alert | Retry rate, delay, backlog | DLQ depth, oldest age, severity |
| Risk | Retry amplification và ordering | Message tồn đọng, replay sai hoặc mất xử lý |

Một số broker gọi dead-letter exchange hoặc dead-letter topic cho nhiều trường hợp từ chối. Điều đó không có nghĩa mọi message vào đó đều đã hết retry theo semantics nghiệp vụ. Hãy ghi rõ routing rule của hệ thống.

## 8. Message envelope và retry metadata

Message envelope nên tách payload nghiệp vụ khỏi metadata vận hành.

Ví dụ:

~~~json
{
  "message_id": "msg-019",
  "event_id": "evt-order-482",
  "logical_operation_id": "order-482",
  "correlation_id": "corr-7f2",
  "event_type": "inventory.reservation.requested",
  "schema_version": 3,
  "occurred_at_utc": "2026-12-10T04:00:00Z",
  "expires_at_utc": "2026-12-10T04:30:00Z",
  "ordering_key": "item-91",
  "delivery": {
    "handler_attempt": 2,
    "retry_tier": 1,
    "scheduled_at_utc": "2026-12-10T04:05:00Z",
    "first_failure_at_utc": "2026-12-10T04:01:00Z"
  },
  "payload": {
    "reservation_id": "res-482",
    "item_id": "item-91",
    "quantity": 1
  }
}
~~~

Đây là cấu trúc minh họa. Broker-managed delivery count có thể nằm trong header riêng. Không tin cậy metadata do producer tùy ý gửi để quyết định quyền hoặc attempt limit nếu consumer không xác thực.

### 8.1. Giữ message identity ổn định

Khi chuyển sang retry queue:
- Giữ message ID và logical operation ID.
- Tạo delivery/attempt ID mới nếu cần.
- Tăng attempt counter theo một nguồn có thẩm quyền.
- Giữ ordering key và event sequence.
- Ghi retry reason và due time.
- Không tạo event ID mới cho cùng một logical event.

Khi redrive từ DLQ, cần ghi redrive ID riêng và giữ original identity để deduplication vẫn hoạt động.

## 9. Idempotency và xử lý message at-least-once

Nhiều broker và consumer architecture cung cấp at-least-once delivery. Điều này có nghĩa message có thể được giao lại; consumer cần chịu được duplicate.

### 9.1. Inbox/deduplication pattern

Consumer có thể lưu event ID hoặc message ID trong inbox table với unique constraint. Trong cùng transaction:
1. Kiểm tra event đã được xử lý chưa.
2. Nếu đã xử lý, bỏ qua side effect và ack.
3. Nếu chưa, ghi inbox record.
4. Thực hiện business state update.
5. Commit transaction.
6. Ack message.

Inbox record và business update cần cùng atomic boundary nếu dùng database chung. Nếu không, cần một protocol có thể phục hồi và reconcile.

### 9.2. Side effect ngoài database

Nếu handler gọi payment provider, gửi email hoặc publish event khác, inbox transaction không tự bảo vệ side effect bên ngoài.

Các lựa chọn:
- Idempotency key tại provider.
- Transactional outbox.
- Consumer inbox ở downstream.
- Workflow state machine.
- Reconciliation theo operation ID.
- Compensation khi side effect không thể đảo ngược.

Không ack message chỉ vì đã gửi request đến dependency; cần biết side effect đã đạt trạng thái nào theo contract.

### 9.3. Exactly-once và giới hạn thực tế

Một broker có thể cung cấp transaction hoặc exactly-once processing trong một phạm vi cụ thể, nhưng điều đó không tự bảo đảm exactly-once end-to-end qua mọi database, HTTP API và external side effect.

Hãy mô tả guarantee theo boundary:
- Exactly-once consume/produce trong transaction của broker.
- At-least-once delivery với idempotent consumer.
- Deduplicated business operation trong database.
- External side effect được bảo vệ bằng provider idempotency.
- Reconciliation khi outcome unknown.

Không dùng nhãn exactly-once chung chung mà không nêu phạm vi.

## 10. Ordering và retry

Retry có thể làm thay đổi thứ tự message. Điều này quan trọng khi các event cùng một entity phải được áp dụng tuần tự.

Ví dụ:
- Event 1: account opened.
- Event 2: balance credited.
- Event 3: account closed.

Nếu Event 1 vào retry queue nhưng Event 2 tiếp tục xử lý, consumer có thể nhận credit trước khi account được mở.

### 10.1. Ordering key

Dùng partition key hoặc ordering key để gom các message cần thứ tự vào cùng một luồng. Tuy nhiên, retry queue riêng có thể làm message bị tách khỏi thứ tự gốc.

Cần quyết định:
- Có block các message sau cùng key khi một message đang retry không?
- Có cho phép skip/defer theo sequence không?
- Có cần per-key retry lane không?
- Có thể xử lý song song giữa các key khác nhau không?
- Khi message cũ vào DLQ, message mới cùng key có được tiếp tục không?

### 10.2. Head-of-line blocking

Giữ thứ tự nghiêm ngặt có thể làm một poison message chặn cả partition. Bỏ qua message lỗi có thể làm sai state. Một số lựa chọn:
- Pause partition hoặc key đến khi xử lý xong.
- Chuyển message lỗi vào DLQ và đánh dấu key blocked.
- Chỉ cho phép tiếp tục nếu event tiếp theo độc lập hoặc có thể áp dụng theo version.
- Dùng snapshot/rebuild để phục hồi state.
- Áp dụng sequence validation ở consumer.

Không giải quyết ordering bằng cách đơn giản đẩy mọi message lỗi sang DLQ rồi tiếp tục nếu event sau phụ thuộc event trước.

## 11. Retry queue và tải hệ thống

Retry traffic là tải bổ sung. Khi dependency suy giảm, message mới tiếp tục đến trong khi message cũ được thử lại. Nếu không giới hạn, tổng tải có thể vượt xa arrival rate ban đầu.

Các guardrail:
- Retry budget theo dependency hoặc queue.
- Max in-flight retry.
- Delayed queue thay vì immediate requeue.
- Backoff và jitter.
- Consumer concurrency limit.
- Per-key/per-tenant isolation.
- Circuit breaker.
- Bounded queue và admission control.
- Load shedding hoặc pause consumption theo policy.
- Retry expiry và dead-letter threshold.

### 11.1. Retry amplification

Nếu mỗi attempt tạo thêm nhiều downstream attempts, tải có thể nhân lên qua nhiều tầng.

Ví dụ:
- Producer retry publish 3 lần.
- Consumer retry handler 4 lần.
- Handler gọi dependency với 3 attempts mỗi lần.
- Một logical message có thể tạo tối đa 36 downstream calls trong kịch bản cực đại, chưa kể redelivery và replay.

Cần đặt retry policy ở các tầng có nhận thức về logical operation. Tránh nhiều lớp retry độc lập không chia sẻ deadline hoặc budget.

### 11.2. Consumer pause và backpressure

Khi dependency quá tải:
- Giảm consumer concurrency.
- Pause partition hoặc subscription nếu broker hỗ trợ.
- Giữ message trong broker thay vì đưa vào retry queue ngay lập tức.
- Dùng delayed retry cho lỗi cần chờ.
- Bảo vệ các queue không phụ thuộc.
- Theo dõi backlog age và retention.

Pause consumption không phải lúc nào cũng an toàn; cần xem retention, lease, partition rebalance và deadline nghiệp vụ.

## 12. Redrive và replay từ DLQ

Redrive là đưa message từ DLQ trở lại một queue/topic để thử xử lý lại. Replay có thể có nghĩa phát lại event lịch sử để rebuild projection hoặc chạy lại workflow. Hai thao tác cần được phân biệt vì tác động và semantics khác nhau.

### 12.1. Điều kiện trước redrive

Trước khi redrive:
- Đã xác định root cause hoặc lý do message có thể xử lý được.
- Consumer version hỗ trợ schema.
- Business state hiện tại cho phép operation.
- Message chưa hết hạn hoặc đã có policy xử lý expiry.
- Idempotency/deduplication state còn phù hợp.
- Dependency đã khỏe hoặc capacity đủ.
- Ordering/sequence được giữ.
- Có kế hoạch rollback hoặc stop batch.
- Có owner phê duyệt khi message ảnh hưởng dữ liệu quan trọng.

Không redrive toàn bộ DLQ chỉ vì dependency vừa xanh. Một phần message có thể là poison message hoặc payload không hợp lệ.

### 12.2. Redrive theo batch có giới hạn

Nên:
1. Chọn message theo reason, age, tenant hoặc schema.
2. Preview số lượng và sample.
3. Chạy một batch nhỏ.
4. Giới hạn rate/concurrency.
5. Theo dõi duplicate, error rate và queue age.
6. Dừng nếu lỗi tăng hoặc invariant bị vi phạm.
7. Mở rộng batch sau khi kết quả ổn định.

Không phát lại hàng triệu message cùng lúc vào một dependency vừa phục hồi.

### 12.3. Giữ lineage khi replay

Khi redrive, lưu:
- Original DLQ message ID.
- Original message/event ID.
- Redrive ID và batch ID.
- Operator/service identity.
- Reason và approval reference.
- Consumer version.
- Replay timestamp.
- Result và attempt count.
- Link tới evidence gốc.

Không ghi đè failure history bằng trạng thái mới. Cần biết message đã thất bại, được điều tra, redrive bao nhiêu lần và cuối cùng có kết quả gì.

### 12.4. Message đã hết hạn

Một message có thể hết business value. Không redrive nếu:
- Reservation đã hết hạn.
- Payment đã được reconcile.
- Notification đã lỗi thời.
- Command đã bị superseded.
- Consumer state không còn tương thích.

Có thể archive, mark expired hoặc tạo compensation theo business policy. Mọi quyết định bỏ message cần audit và không được giả làm success.

## 13. Schema evolution và message không tương thích

Một message có thể vào DLQ vì consumer không hỗ trợ schema version. Đây có thể là lỗi rollout hoặc compatibility contract.

Kiểm tra:
- Producer và consumer version.
- Schema registry compatibility mode.
- Event version và required fields.
- Unknown enum handling.
- Default values.
- Consumer deployment order.
- Retry sau khi consumer được nâng cấp.
- Message retention đủ lâu cho deployment recovery.

Không sửa payload trong DLQ bằng tay mà không ghi transform version, source payload digest và audit. Nếu cần transform, tạo một bản đã chuyển đổi có lineage đến message gốc.

### 13.1. Poison message do code bug

Nếu một build có bug khiến một loại payload crash handler:
- Giới hạn retry để tránh crash loop.
- Chuyển message vào quarantine/DLQ.
- Giữ stack trace, build ID và payload reference an toàn.
- Sửa consumer.
- Kiểm tra compatibility.
- Redrive batch nhỏ.
- Xác minh không có duplicate side effect từ lần xử lý trước.

Nếu handler đã tạo side effect trước khi crash, phải reconcile trước khi replay.

## 14. Queue retention, DLQ retention và capacity

Message tồn đọng tiêu thụ storage và có thể hết hạn trước khi xử lý. Cần phân biệt:
- Broker retention.
- Retry delay.
- Message TTL.
- Business expiry.
- DLQ retention.
- Audit/evidence retention.

DLQ retention nên đủ dài để triage theo operational response time và business recovery window. Nhưng lưu vô hạn có thể gây tăng chi phí và chứa dữ liệu nhạy cảm quá lâu.

Theo dõi:
- Queue depth và bytes.
- Oldest message age.
- Ingress/egress rate.
- Retry queue due count.
- DLQ depth và oldest age.
- Expired message count.
- Storage/quota utilization.
- Consumer lag.
- Redrive throughput.

Khi storage gần cạn, cần policy rõ: pause producer, throttle, reject, archive hoặc scale capacity. Không xóa message chưa xử lý mà không có disposition.

## 15. Quan sát retry queue và DLQ

Các metric quan trọng:
- Messages received/processed/acked.
- Delivery attempts và handler attempts.
- Retry scheduled count.
- Retry delay histogram.
- Retry success rate.
- DLQ ingress/egress.
- DLQ depth và oldest age.
- Poison message count.
- Expired message count.
- Redrive count và redrive success.
- Duplicate suppressed count.
- Consumer lag và partition blocked time.
- Dependency error rate và saturation.
- Queue drain rate sau recovery.

### 15.1. Alert theo age và impact

DLQ depth bằng 1 có thể rất nghiêm trọng nếu message là payment hoặc data-loss event. DLQ depth lớn có thể ít nghiêm trọng hơn nếu chỉ là notification đã hết hạn. Alert nên kết hợp:
- Reason/severity.
- Oldest age.
- Business criticality.
- Số tenant/partition bị ảnh hưởng.
- Có side effect unknown không.
- RTO/RPO hoặc business deadline.
- Tỷ lệ ingress tăng bất thường.

Không chỉ alert khi DLQ count vượt một con số cố định.

### 15.2. Trace và correlation

Mỗi message nên mang correlation context xuyên producer, broker, consumer, retry và DLQ. Với mỗi attempt, ghi:
- Message/event ID.
- Logical operation ID.
- Delivery/attempt ID.
- Queue/topic/partition.
- Consumer group và build.
- Retry tier và due time.
- Error class/reason.
- Side effect/transaction reference.
- Ack/nack outcome.
- Redrive ID nếu có.

Không ghi payload nhạy cảm nguyên văn vào log hoặc DLQ dashboard. Dùng redaction và secure payload storage.

## 16. Quy trình vận hành DLQ

Một runbook cơ bản:
1. Nhận alert theo reason và oldest age.
2. Xác định queue, consumer group và phạm vi message.
3. Chọn sample và phân loại lỗi.
4. Kiểm tra build/config/dependency.
5. Xác định side effect đã xảy ra chưa.
6. Chọn disposition: retry, repair, transform, replay, compensate, expire hoặc discard theo policy.
7. Chọn batch, rate limit và stop condition.
8. Redrive có audit.
9. Theo dõi consumer, dependency, duplicate và invariant.
10. Đối soát message còn lại và đóng incident.

### 16.1. Disposition phải rõ

Mỗi message cuối cùng cần một trạng thái có thể giải thích:
- Processed.
- Retried and processed.
- Redriven.
- Repaired and replayed.
- Compensated.
- Expired.
- Discarded with approved reason.
- Pending investigation.

Không dùng “DLQ cleared” làm bằng chứng rằng business work đã hoàn tất.

## 17. Kịch bản fault injection và kiểm thử

### 17.1. Dependency unavailable

- Inject 503 hoặc network timeout vào dependency.
- Publish message hợp lệ.
- Xác minh consumer phân loại lỗi transient.
- Message được đưa vào retry queue theo delay.
- Consumer worker được giải phóng.
- Khi dependency hồi phục, message được xử lý.
- Không có duplicate side effect.
- Backlog drain trong giới hạn.

### 17.2. Poison message

- Publish payload sai schema hoặc version không hỗ trợ.
- Xác minh handler không retry vô hạn.
- Message vào DLQ với reason code và original metadata.
- Message hợp lệ phía sau vẫn được xử lý nếu ordering contract cho phép.
- Alert được tạo theo severity.
- Không mất payload/evidence.

### 17.3. Crash sau side effect trước ack

- Consumer thực hiện side effect bền vững.
- Dừng process trước khi ack/commit offset.
- Broker redeliver message.
- Consumer dùng inbox/idempotency để nhận diện duplicate.
- Side effect chỉ tồn tại một lần theo business contract.
- Message cuối cùng được ack.

### 17.4. Crash trong lúc chuyển retry

- Consumer publish bản retry.
- Dừng process trước ack message gốc.
- Broker redeliver message gốc.
- Xác minh retry handoff idempotent.
- Không tạo nhiều retry copies ngoài policy.
- Message không bị mất.

### 17.5. DLQ redrive

- Đưa message vào DLQ.
- Sửa nguyên nhân hoặc deploy consumer hỗ trợ schema.
- Preview batch và redrive một nhóm nhỏ.
- Xác minh original ID, redrive ID và attempt history.
- Đối soát side effect và ordering.
- Dừng nếu duplicate hoặc error rate vượt threshold.

### 17.6. Retry storm và backlog

- Tạo burst message trong lúc dependency unavailable.
- Khôi phục dependency.
- Xác minh backoff/jitter, retry budget và consumer concurrency.
- Đo dependency RPS và queue drain rate.
- Kiểm tra message mới vẫn được phục vụ theo fairness policy.
- Xác minh backlog không làm cạn storage hoặc vượt message expiry.

## 18. Ma trận test case

| Scenario | Fault/condition | Expected behavior | Evidence |
|---|---|---|---|
| Transient dependency error | 503 ngắn | Delayed retry, sau đó xử lý | Retry history, success event |
| Prolonged outage | Dependency down lâu | Backoff/circuit/pause, bounded backlog | Queue age, retry rate |
| Invalid schema | Payload không parse | DLQ/quarantine, không retry loop | Reason code, payload reference |
| Unsupported version | Consumer cũ nhận event mới | DLQ hoặc compatibility handling | Schema version, consumer build |
| Crash after commit | Crash trước ack | Redelivery nhưng side effect idempotent | DB audit, inbox record |
| Retry handoff crash | Retry publish trước ack original | Không mất/nhân bản ngoài policy | Publish/ack history |
| Visibility expiry | Consumer xử lý lâu hơn lease | Extend lease hoặc duplicate được dedup | Lease events, attempt IDs |
| Ordering conflict | Message N lỗi, N+1 đến | Theo ordering policy đã khai báo | Sequence audit |
| DLQ replay | Redrive batch | Replay có rate limit và lineage | Redrive manifest |
| Expired command | Message quá business deadline | Expire/compensate, không thực thi muộn | Expiry decision |
| Dependency recovery | Service trở lại | Backlog drain ổn định | Throughput, oldest age |
| Storage pressure | Queue gần quota | Backpressure/alert, không mất âm thầm | Storage metrics, producer result |

## 19. Metric, SLI/SLO và recovery evidence

Retry/DLQ cần được đánh giá theo logical business outcome, không chỉ theo broker delivery.

SLI có thể gồm:
- Tỷ lệ logical messages được xử lý thành công trước business deadline.
- Tỷ lệ message bị dead-letter theo reason.
- Message age p95/p99.
- Thời gian từ first failure đến successful processing.
- Duplicate side effect rate.
- Retry attempts trên mỗi logical message.
- Tỷ lệ message hết hạn.
- Consumer lag và queue drain rate.
- Tỷ lệ DLQ được disposition trong thời gian mục tiêu.

SLO cần định nghĩa denominator:
- Tổng logical messages hợp lệ.
- Exclude rule nào và vì sao.
- Message bị duplicate được tính thế nào.
- Message expired theo business policy có được xem là failure không.
- Khoảng đo và partition/tenant scope.

### 19.1. RTO và RPO cho queue processing

RTO trong queue recovery có thể là thời gian từ khi dependency hoặc consumer failure được phát hiện đến khi processing trở lại ổn định và backlog được xử lý trong mục tiêu.

RPO liên quan đến message/event hoặc side effect đã được xác nhận:
- Message nào producer nhận được broker xác nhận?
- Message nào đã được consumer ack?
- Side effect nào đã commit?
- Có message nào bị mất sau broker failover?
- Có event nào bị publish trùng hoặc xử lý trùng?
- Offset/commit position được khôi phục đến đâu?

Không dùng queue depth bằng 0 làm bằng chứng duy nhất. Queue có thể rỗng vì message bị xóa hoặc hết hạn. Cần đối chiếu producer IDs, broker offsets, consumer commits, inbox/outbox và business records.

### 19.2. Stable recovery window

Dịch vụ chỉ được xem là phục hồi khi:
- Dependency khỏe và không còn retry storm.
- Consumer throughput duy trì trong ngưỡng.
- Oldest message age giảm và nằm trong budget.
- DLQ ingress trở về baseline hoặc có disposition rõ.
- Không có duplicate/missing side effect.
- Ordering và invariant được giữ.
- SLI duy trì qua stable window đã định.

## 20. Mẫu retry/DLQ policy

~~~yaml
queue_policy:
  queue: inventory-reservation
  consumer_group: reservation-worker
  delivery_semantics: at-least-once

message:
  max_age_minutes: 60
  schema_versions_supported:
    - 2
    - 3
  stable_message_id: true
  stable_logical_operation_id: true
  idempotency_required: true

retry:
  max_handler_attempts: 5
  schedule:
    strategy: exponential
    initial_delay_seconds: 5
    max_delay_seconds: 900
    jitter: full
  retryable_errors:
    - dependency_unavailable
    - temporary_network_error
    - rate_limited
    - transaction_aborted
  non_retryable_errors:
    - invalid_schema
    - unsupported_event_version
    - invalid_business_payload
  unknown_outcome:
    action: reconcile_before_retry
  exhausted_action: dead_letter

dead_letter:
  queue: inventory-reservation-dlq
  preserve_original_payload: true
  preserve_headers: true
  preserve_attempt_history: true
  require_reason_code: true
  retention_days: 14
  alert_on_oldest_age_minutes: 15

redrive:
  require_root_cause_review: true
  max_batch_size: 100
  max_messages_per_second: 10
  preserve_original_message_id: true
  create_redrive_id: true
  stop_on_duplicate_or_invariant_violation: true

observability:
  record_logical_message_count: true
  record_handler_attempts: true
  record_retry_delay: true
  record_dlq_reason: true
  record_oldest_message_age: true
  record_redrive_lineage: true
~~~

Các giá trị chỉ minh họa. Thời gian retry, max attempts, TTL, retention, batch size và rate limit phải dựa trên business deadline, broker capacity, dependency recovery và SLO.

## 21. Mẫu run manifest cho fault injection

~~~yaml
experiment_id: REL-QUEUE-DLQ-006
scenario: transient-outage-poison-message-and-redrive
environment: isolated-reliability-test

workload:
  valid_messages: 500
  poison_messages: 5
  arrival_rate_per_second: 20
  ordering_key_count: 25

faults:
  - fault_id: F-QUEUE-01
    type: dependency_unavailable
    target: inventory-api
    duration_seconds: 90
  - fault_id: F-QUEUE-02
    type: consumer_crash_after_commit_before_ack
    target: reservation-worker
    occurrences: 3

expected:
  - Transient messages enter delayed retry
  - Poison messages reach DLQ within max attempts
  - Duplicate delivery does not duplicate reservation
  - Ordering contract is preserved per key
  - Redrive is rate limited and auditable
  - Backlog drains within recovery budget

observations:
  - logical_message_ids
  - delivery_attempts
  - handler_attempts
  - retry_due_time
  - dlq_reason_codes
  - oldest_message_age
  - consumer_lag
  - duplicate_suppressed_count
  - reservation_invariant_violations
  - redrive_batch_id
  - queue_drain_rate
  - recovery_stable_window

stop_conditions:
  - Duplicate business side effect detected
  - Message loss or unexplained disappearance
  - Ordering invariant violated
  - DLQ storage/retention safety limit exceeded
  - Dependency load exceeds guardrail
  - Fault cleanup cannot be verified

recovery:
  - Remove injected dependency fault
  - Reconcile in-flight and unknown-outcome messages
  - Verify retry and DLQ routing
  - Redrive approved messages in bounded batches
  - Verify backlog, ordering and business invariants
  - Confirm stable SLI window and RTO/RPO evidence

evidence:
  - Producer publish confirmations
  - Broker delivery/ack/offset records
  - Consumer logs and traces
  - Inbox/outbox and business transaction audit
  - Retry/DLQ/redrive history
  - UTC event timeline and run manifest
~~~

## 22. Tiêu chí đạt và điều kiện dừng

### Tiêu chí đạt

- Lỗi transient được retry theo delay và attempt limit đã khai báo.
- Lỗi permanent/poison không lặp vô hạn.
- Message hết attempt được chuyển DLQ với reason và metadata đầy đủ.
- Retry handoff không làm mất hoặc nhân message ngoài contract.
- Consumer crash sau side effect không tạo duplicate business outcome.
- Ordering theo key/partition được giữ hoặc xử lý theo policy rõ.
- Message expiry và redrive được kiểm soát.
- DLQ có owner, alert, retention và disposition.
- Retry traffic không gây dependency overload.
- Backlog drain trong recovery budget sau khi dependency phục hồi.
- Producer-confirmed messages và acknowledged side effects được đối soát.
- SLI/SLO, RTO/RPO và stable recovery window đạt mục tiêu.

### Điều kiện dừng

- Message hoặc side effect bị mất không giải thích được.
- Duplicate payment/order/reservation hoặc invariant violation.
- Retry loop không có giới hạn.
- Poison message làm crash loop hoặc chặn partition vượt ngưỡng.
- Redrive tạo burst vượt capacity.
- Message bị replay sau business expiry mà không có policy.
- Ordering/sequence invariant bị vi phạm.
- DLQ hoặc broker storage vượt safety threshold.
- Không thể xác minh fault cleanup hoặc evidence completeness.

Dừng thử nghiệm khi có nguy cơ mất dữ liệu hoặc tạo side effect không thể reconcile. Không tiếp tục redrive chỉ để làm DLQ depth giảm.

## 23. Những sai lầm thường gặp

- **Retry ngay trong consumer vô hạn:** giữ worker và khuếch đại tải.
- **Đưa mọi lỗi vào retry queue:** poison message chỉ bị trì hoãn trước khi thất bại lại.
- **Đưa mọi lỗi vào DLQ:** lỗi transient có thể được phục hồi tự động nhưng bị bỏ xử lý.
- **Ack trước khi side effect bền vững:** crash có thể làm mất công việc.
- **Không idempotent consumer:** redelivery tạo side effect trùng.
- **Publish retry rồi ack original không có handoff safety:** crash có thể tạo duplicate retry hoặc mất message.
- **Không giữ original identity:** deduplication và lineage bị phá.
- **Đếm delivery count như handler attempts:** số liệu retry sai.
- **Không xét ordering:** message sau có thể vượt message trước và làm sai state.
- **Redrive toàn bộ DLQ:** dependency vừa phục hồi có thể quá tải trở lại.
- **Xóa DLQ để làm sạch dashboard:** business work có thể bị mất.
- **Không có message expiry:** command cũ được thực hiện sau khi không còn hợp lệ.
- **Chỉ đo queue depth:** queue có thể rỗng do mất hoặc expire message.
- **Không đối soát sau failover:** acknowledged message hoặc side effect có thể bị mất.
- **Không có owner cho DLQ:** message lỗi tồn đọng mà không ai xử lý.

## 24. Checklist kiểm thử retry queue, dead-letter và message lỗi

- [ ] Đã định nghĩa message ID, event ID và logical operation ID.
- [ ] Đã phân loại transient, permanent, conflict và outcome unknown.
- [ ] Retry schedule có max attempts, max age, backoff và jitter.
- [ ] Retry queue có delayed delivery semantics rõ.
- [ ] Handoff giữa main queue và retry queue an toàn khi crash.
- [ ] Ack chỉ xảy ra sau khi side effect/handoff bền vững theo contract.
- [ ] Consumer idempotency và deduplication hoạt động qua restart/failover.
- [ ] Poison message được phát hiện và đưa DLQ với reason code.
- [ ] DLQ giữ payload/reference, headers, schema và attempt history.
- [ ] Ordering và head-of-line behavior được kiểm tra.
- [ ] Redrive có preview, batch limit, rate limit, audit và stop condition.
- [ ] Message expiry, retention và storage capacity có policy.
- [ ] Retry budget không gây retry storm hoặc cascading failure.
- [ ] Metrics tách logical messages, deliveries, handler attempts và downstream calls.
- [ ] Fault injection bao phủ dependency outage, crash-after-commit, handoff crash và redrive.
- [ ] Không có message loss, duplicate side effect hoặc invariant violation.
- [ ] Backlog drain và DLQ disposition được xác minh.
- [ ] SLI/SLO, RTO/RPO và stable recovery window có evidence.

## 25. Ghi nhớ

Retry queue giữ message để thử lại sau một khoảng chờ có kiểm soát; DLQ cô lập message đã hết policy retry hoặc cần điều tra. Cả hai cần dựa trên phân loại lỗi, giới hạn attempt/age, message identity, idempotency, ordering và quy trình redrive có audit.

Không retry mọi lỗi và không coi timeout là bằng chứng side effect chưa xảy ra. Bảo đảm handoff giữa queue chính và retry queue an toàn, consumer chịu được redelivery, poison message không tạo crash loop và DLQ không trở thành nơi bỏ quên công việc. Khi dependency phục hồi, replay theo batch có giới hạn, đối soát message và business state, rồi chỉ kết luận đạt khi backlog, SLI/SLO, RTO/RPO và stable recovery window đều có bằng chứng.
