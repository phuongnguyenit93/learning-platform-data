# Bảo đảm thao tác tự động có tính lặp an toàn và chống tạo trùng

> **Chương:** Công cụ và tự động hóa  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một automation xử lý payment timeout. Job gửi yêu cầu charge tới provider; provider đã ghi nhận giao dịch nhưng response bị mất trên đường về. Worker timeout và chạy lại job. Lần chạy thứ hai tạo một charge khác. Trong một tình huống khác, hai worker nhận cùng một message gần như đồng thời; cả hai đều kiểm tra thấy chưa có operation rồi cùng tạo resource. Một runbook replay queue cũng bị operator bấm hai lần sau khi màn hình không phản hồi.

Các tình huống này có chung một vấn đề: hệ thống không phân biệt được **một logical operation được thử nhiều lần** với **nhiều logical operations khác nhau**. Trong môi trường phân tán, timeout, retry, redelivery, worker crash và response bị mất là những tình huống bình thường. Một thao tác tự động phải được thiết kế để có thể chạy lại mà không tạo thêm side effect ngoài ý muốn.

**Tính lặp an toàn (idempotency)** nghĩa là khi cùng một logical operation được yêu cầu thực hiện nhiều lần, trạng thái hoặc business effect cuối cùng tương đương với việc thực hiện một lần, theo contract đã định. Cơ chế chống tạo trùng cần giữ identity của operation, ghi nhận trạng thái bền vững, xử lý request đồng thời và xác minh kết quả khi response không rõ ràng.

Trong DEVOPS_INCIDENT_MANAGEMENT, tự động hóa thường xuất hiện ở retry, queue consumer, failover, replay, reconciliation, restart, scale, credential rotation và recovery workflow. Nếu các thao tác này không an toàn khi lặp, automation có thể khuếch đại incident thay vì giảm thời gian khôi phục.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Giải thích idempotency và phân biệt với deduplication, at-most-once, at-least-once.
2. Phân biệt logical operation với từng lần attempt.
3. Thiết kế operation ID và idempotency key ổn định qua retry.
4. Xác định key scope, payload fingerprint, conflict và retention.
5. Lưu trạng thái operation bền vững và xử lý concurrent duplicates.
6. Phân tích crash windows và ambiguous outcomes.
7. Thiết kế retry, timeout, status lookup và reconciliation an toàn.
8. Xử lý side effect ở external provider, database, queue và workflow.
9. Dùng transactional outbox/inbox khi phù hợp.
10. Áp dụng idempotency ở cấp workflow và từng step.
11. Dùng locking, lease và fencing token đúng mục đích.
12. Phân biệt command imperative với declarative convergence.
13. Thiết kế replay/runbook automation có dry-run, approval, audit và stop conditions.
14. Kiểm thử duplicate, concurrency, crash và retry để chứng minh tính lặp an toàn.
15. Theo dõi hiệu quả, ownership và rủi ro của cơ chế chống tạo trùng.

## 1. Logical operation và execution attempt

Trước khi nói về retry, cần phân biệt hai khái niệm.

- **Logical operation:** công việc nghiệp vụ mà hệ thống muốn hoàn thành, ví dụ charge một đơn hàng, tạo một incident record, provision một database hoặc rotate một credential.
- **Execution attempt:** một lần thử thực hiện logical operation đó. Một operation có thể có nhiều attempts do timeout, worker crash, redelivery hoặc retry policy.

### 1.1. Ví dụ

Một khách hàng bấm “Thanh toán” một lần. Client gửi request; gateway timeout; client retry; queue consumer redeliver message; worker chạy lại. Đây có thể vẫn là một logical payment operation với nhiều attempts.

Nếu mỗi attempt tự sinh một operation ID mới, hệ thống có thể tạo nhiều business effects cho cùng một yêu cầu của khách hàng.

### 1.2. Identity phải tồn tại trước attempt đầu tiên

Tạo operation ID/idempotency key khi logical operation được hình thành và lưu nó cùng business intent. Mọi retry, redelivery và recovery attempt của cùng operation phải dùng lại identity đó.

### 1.3. Operation mới phải có identity mới

Hai lần người dùng chủ động mua hai sản phẩm khác nhau là hai logical operations, dù payload giống nhau. Không deduplicate chỉ vì hai request có nội dung giống nhau hoặc đến gần nhau về thời gian.

## 2. Idempotency là gì?

Trong toán học, một phép biến đổi idempotent thỏa mãn:

\[
f(f(x)) = f(x)
\]

Trong hệ thống vận hành, ý nghĩa thực tế là lặp lại cùng một operation không làm phát sinh thêm business effect ngoài contract.

### 2.1. Ví dụ idempotent

- Đặt trạng thái service thành desired replicas bằng 5;
- Đánh dấu một incident đã được acknowledge;
- Ghi nhận một event đã xử lý với unique event ID;
- Đặt một feature flag về giá trị xác định;
- Đảm bảo một resource có tên và cấu hình xác định tồn tại.

### 2.2. Ví dụ không tự nhiên idempotent

- Tạo một charge;
- Gửi một email;
- Tăng counter thêm một đơn vị;
- Tạo resource mới với tên ngẫu nhiên;
- Cộng thêm 30 phút vào expiry;
- Chạy một migration không kiểm tra trạng thái;
- Replay toàn bộ queue mà không có deduplication.

Các thao tác không idempotent có thể được bao bọc bằng identity, unique constraint, state machine hoặc reconciliation để tạo ra contract lặp an toàn.

### 2.3. Idempotent không có nghĩa là không có tác động

Lệnh “đặt replica count về 5” có thể thay đổi hệ thống lần đầu; lần chạy sau không tạo thêm thay đổi nếu trạng thái đã là 5. Idempotency nói về kết quả khi lặp lại cùng operation, không nói rằng operation luôn vô hại.

## 3. Idempotency, deduplication và delivery semantics

Các khái niệm này liên quan nhưng không thay thế nhau.

| Khái niệm | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Idempotency | Lặp lại cùng logical operation không tạo thêm effect | Cần identity và contract rõ |
| Deduplication | Nhận diện và bỏ qua event/request đã thấy | Cửa sổ lưu dấu có thể hết hạn; không tự xử lý side effect chưa rõ |
| At-most-once delivery | Một message được giao tối đa một lần | Có thể mất message |
| At-least-once delivery | Message có thể được giao nhiều lần cho tới khi xác nhận | Consumer phải chịu được duplicate |
| Exactly-once claim | Mỗi business effect xảy ra đúng một lần | Không thể suy ra chỉ từ delivery guarantee hoặc một key |
| Effectively-once outcome | Hệ thống tạo kết quả tương đương một lần nhờ dedup, atomicity và reconciliation | Phải xác định boundary và failure assumptions |

### 3.1. Vì sao at-least-once phổ biến?

Nếu consumer crash trước acknowledgement, broker có thể giao message lại. Cơ chế này tránh mất việc nhưng tạo duplicate delivery. Consumer cần xử lý cùng event ID nhiều lần an toàn.

### 3.2. Exactly-once không phải phép màu của message broker

Broker có thể cung cấp exactly-once semantics trong một phạm vi giao dịch nhất định, nhưng điều đó không tự bảo đảm side effect bên ngoài broker hoặc database xảy ra đúng một lần. Phải nêu rõ boundary mà guarantee bao phủ.

### 3.3. Chọn effectively-once ở business boundary

Đối với charge, order, incident action hoặc provisioning, hãy bảo vệ business effect bằng operation identity, durable state, atomic write/unique constraint và status reconciliation.

## 4. Xác định side effect và business boundary

Trước khi thiết kế key, liệt kê tất cả side effects của operation:

- Ghi database;
- Gọi external API;
- Gửi message/event;
- Gửi email/SMS;
- Tạo resource cloud;
- Thay đổi routing/traffic;
- Rotate/revoke credential;
- Tăng/giảm quota;
- Ghi ledger hoặc cập nhật trạng thái nghiệp vụ.

### 4.1. Một operation có thể có nhiều side effects

Ví dụ tạo order có thể gồm reserve inventory, authorize payment, ghi order, phát event và gửi confirmation. Nếu worker crash giữa các bước, retry toàn bộ workflow có thể lặp side effects đã hoàn tất.

### 4.2. Xác định business effect cần bảo vệ

Không chỉ hỏi “API có được gọi hai lần không?”. Hãy hỏi “khách hàng có thể bị charge hai lần không?”, “resource có bị tạo hai bản không?”, “một event có thể làm trạng thái lùi không?”.

### 4.3. Chia operation thành các bước có identity riêng

Một workflow lớn cần workflow ID và step ID ổn định. Mỗi step ghi trạng thái, output và side effect để có thể tiếp tục từ checkpoint thay vì chạy lại mù quáng.

## 5. Thiết kế operation ID và idempotency key

Key phải đại diện cho logical operation, không đại diện cho một HTTP request hoặc một attempt.

### 5.1. Nguồn tạo key

Có thể dùng:

- Client-generated UUID được lưu trước lần gửi đầu;
- Server-generated operation ID được trả và lưu bền vững;
- Business command ID ổn định do domain tạo;
- Event ID ổn định từ producer.

Chọn một owner rõ ràng chịu trách nhiệm tạo và truyền identity.

### 5.2. Key phải ổn định qua retry

Retry sau timeout phải dùng lại key cũ. Không tạo key mới chỉ vì:

- HTTP client timeout;
- Worker restart;
- Queue redelivery;
- Người vận hành bấm retry;
- Job scheduler chạy lại;
- Response không đến được caller.

### 5.3. Không dùng timestamp đơn lẻ làm key

Hai operation có thể xảy ra cùng millisecond; clock có thể lệch; timestamp không bảo đảm uniqueness hoặc phân biệt retry với operation mới. Có thể đưa timestamp vào metadata nhưng cần identity duy nhất ổn định.

### 5.4. Key không phải credential

Không dùng key làm bằng chứng authorization. Caller vẫn phải được xác thực và được phép truy cập tenant/resource tương ứng.

## 6. Key scope: tránh collision và cross-tenant reuse

Key cần được namespace theo business boundary.

### 6.1. Scope thường gồm

- Tenant/account;
- Operation type hoặc API endpoint;
- Resource/business object;
- Environment;
- Producer/client identity nếu contract yêu cầu.

Ví dụ logical namespace:

~~~text
tenant_id + operation_type + idempotency_key
~~~

### 6.2. Không chia sẻ key giữa operation khác nhau

Cùng một chuỗi key có thể hợp lệ ở hai tenant khác nhau hoặc hai operation type khác nhau nếu namespace tách biệt. Ngược lại, cùng key trong cùng scope phải được hiểu nhất quán.

### 6.3. Phân biệt environment

Không để test key có thể va chạm với production operation. Tách storage, namespace và credentials giữa sandbox/staging/production.

## 7. Payload fingerprint và key reuse conflict

Cùng key nhưng payload khác là một tình huống cần xử lý rõ.

### 7.1. Lưu fingerprint

Tạo canonical representation của các trường có ý nghĩa nghiệp vụ rồi tính hash/fingerprint. Không đưa các trường thay đổi theo attempt như trace ID hoặc request timestamp vào fingerprint nếu chúng không làm thay đổi business intent.

### 7.2. Cùng key, cùng payload

Trả lại kết quả đã lưu, trạng thái đang xử lý hoặc operation reference theo contract. Không thực hiện lại side effect.

### 7.3. Cùng key, payload khác

Trả conflict hoặc lỗi contract rõ ràng. Không âm thầm coi payload mới là retry và không trả kết quả cũ mà không báo mismatch.

### 7.4. Canonicalization phải ổn định

Quy định cách chuẩn hóa field order, number formats, currency, timezone, default values và Unicode nếu chúng ảnh hưởng fingerprint. Hai payload tương đương về nghiệp vụ cần tạo fingerprint tương đương.

### 7.5. Không hash dữ liệu tùy tiện rồi coi là bảo đảm

Fingerprint cần tính trên đúng các field tạo business intent. Hash không thay thế authorization, validation hoặc uniqueness constraint.

## 8. Lưu trạng thái idempotency bền vững

Một cache trong memory không đủ nếu worker restart hoặc request được xử lý ở node khác.

### 8.1. Record thường cần

- Scoped idempotency key;
- Operation ID;
- Payload fingerprint;
- Status;
- Created/updated timestamps;
- Owner/lease nếu đang xử lý;
- Result reference hoặc response summary;
- Attempt count;
- Last error/classification;
- Expiry/retention time;
- Correlation/trace reference.

### 8.2. State machine gợi ý

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_PROGRESS: atomic claim
    IN_PROGRESS --> SUCCEEDED: effect confirmed
    IN_PROGRESS --> FAILED_RETRYABLE: safe retry known
    IN_PROGRESS --> UNKNOWN: outcome ambiguous
    FAILED_RETRYABLE --> IN_PROGRESS: retry same operation
    UNKNOWN --> IN_PROGRESS: reconcile then safe retry
    UNKNOWN --> SUCCEEDED: effect confirmed
    UNKNOWN --> FAILED_FINAL: final failure confirmed
    IN_PROGRESS --> FAILED_FINAL: non-retryable failure
    SUCCEEDED --> SUCCEEDED: duplicate returns stored result
~~~

### 8.3. UNKNOWN là trạng thái thật

Nếu request có thể đã tạo side effect nhưng caller không nhận được response, không ghi FAILED chỉ vì timeout. Giữ UNKNOWN/PENDING, kiểm tra status bằng operation reference và reconcile trước khi quyết định retry.

### 8.4. Không xóa state khi vừa có success

Nếu xóa idempotency record ngay sau success, một retry đến muộn có thể tạo side effect lần nữa. Retention phải bao phủ retry, redelivery, callback delay và manual replay horizon.

## 9. Xử lý duplicate request đồng thời

Mẫu “đọc xem key có tồn tại không, nếu không thì tạo effect rồi lưu key” có race condition.

### 9.1. Race condition

1. Worker A kiểm tra key: chưa tồn tại.
2. Worker B kiểm tra key: chưa tồn tại.
3. A tạo side effect.
4. B cũng tạo side effect.
5. Cả hai cùng ghi kết quả.

### 9.2. Dùng atomic reservation

Tạo record với unique constraint trên scoped key hoặc dùng atomic insert/compare-and-set. Chỉ một worker giành được quyền tạo operation đầu tiên.

### 9.3. Worker thua cuộc phải làm gì?

- Đọc lại operation record;
- Nếu SUCCEEDED, trả kết quả đã lưu;
- Nếu IN_PROGRESS, chờ có giới hạn hoặc trả trạng thái đang xử lý;
- Nếu UNKNOWN, chuyển sang status lookup/reconciliation;
- Nếu payload fingerprint khác, trả conflict;
- Không tự thực hiện side effect lần nữa.

### 9.4. Không giữ transaction database mở trong lúc gọi network lâu

Dùng transaction ngắn để claim operation và ghi checkpoint. Gọi dependency bên ngoài theo workflow có trạng thái bền vững; sau đó cập nhật kết quả. Cần xử lý crash window giữa side effect ngoài và local commit.

## 10. Atomicity và crash windows

Idempotency record và business effect nên được commit nguyên tử khi chúng nằm trong cùng database boundary.

### 10.1. Cùng một database

Trong một transaction:

1. Insert/claim idempotency record với unique key;
2. Kiểm tra business invariant;
3. Ghi business effect;
4. Lưu result/status;
5. Commit.

Nếu transaction rollback, cả effect và record rollback cùng nhau.

### 10.2. External side effect không cùng transaction

Không thể atomically commit local database và provider API chỉ bằng transaction local. Các crash windows cần được tính đến:

- Crash trước khi gửi request;
- Provider nhận và xử lý, caller chưa nhận response;
- Provider trả response, worker crash trước khi lưu result;
- Local record lưu success nhưng event phát đi thất bại;
- Callback đến trước khi local workflow cập nhật;
- Retry đến trong lúc operation cũ vẫn IN_PROGRESS.

### 10.3. Cách giảm rủi ro

- Provider hỗ trợ idempotency key ổn định;
- Có status query theo merchant reference/operation ID;
- Ghi intent trước khi gọi external API;
- Dùng outbox/inbox cho event;
- Lưu state machine bền vững;
- Reconcile các trạng thái UNKNOWN;
- Chỉ retry khi biết operation an toàn để retry.

## 11. Retry an toàn

Retry là cơ chế phục hồi transport/temporary failure, không phải bằng chứng operation chưa xảy ra.

### 11.1. Phân loại kết quả

| Kết quả | Hành động thường phù hợp |
| --- | --- |
| Validation/auth failure rõ ràng | Không retry; sửa request/permission |
| Permanent business rejection | Ghi final failure theo contract |
| Transient failure trước khi side effect có thể xảy ra | Retry cùng operation/key theo policy |
| Timeout sau khi request có thể đã tới provider | UNKNOWN; status lookup/reconcile |
| 429 có Retry-After | Tôn trọng thời gian và retry budget |
| 5xx từ provider | Không mặc định side effect chưa xảy ra; theo contract và status |
| Worker crash sau commit | Đọc operation state và trả stored result |

### 11.2. Giữ nguyên key qua mọi attempt

Retry phải tiếp tục cùng logical operation. Attempt ID có thể thay đổi để tracing, nhưng operation ID/idempotency key không đổi.

### 11.3. Có giới hạn

Áp dụng overall deadline, maximum attempts, exponential backoff, jitter, retry budget và circuit breaker. Retry vô hạn có thể tạo incident thứ hai.

### 11.4. Không retry side effect không idempotent một cách mù quáng

Nếu dependency không hỗ trợ idempotency và status lookup, cần một policy riêng: manual reconciliation, compensating action hoặc escalation. Không tự tạo request mới với key khác.

## 12. External provider và ambiguous outcome

Khi gọi PSP, cloud API, email gateway hoặc vendor, caller có thể không biết provider đã commit side effect hay chưa.

### 12.1. Contract cần xác định

- Provider có nhận idempotency key không?
- Key scope và retention bao lâu?
- Cùng key/payload mismatch trả gì?
- Duplicate request đang xử lý trả gì?
- Có status lookup không?
- Lookup consistency delay bao lâu?
- Reference nào dùng để đối soát?
- Provider có gửi callback không?
- Callback có thể duplicate/out-of-order không?

### 12.2. Nếu provider hỗ trợ idempotency

Truyền cùng key cho cùng logical operation, lưu provider reference và xử lý response theo contract. Không giả định retention vô hạn; ghi rõ thời gian key provider còn hiệu lực.

### 12.3. Nếu provider không hỗ trợ idempotency

Tạo merchant-side reference ổn định, dùng status lookup/reconciliation, lưu request/response evidence đã redaction và có quy trình manual review khi UNKNOWN. Nếu không thể chứng minh side effect chưa xảy ra, không tạo một operation mới chỉ để “thử lại”.

### 12.4. Status lookup cũng có thể stale

Một lần query trả NOT_FOUND ngay sau timeout chưa chắc chứng minh request chưa được xử lý nếu provider có eventual consistency. Tuân thủ documented consistency window và escalation policy.

## 13. Transactional outbox

Outbox giải quyết vấn đề ghi business state và phát event trong hai hệ thống riêng.

### 13.1. Vấn đề dual write

Ứng dụng commit order trong database rồi crash trước khi publish event. Hoặc publish event thành công rồi transaction database rollback. Hai trạng thái này làm hệ thống mất đồng bộ.

### 13.2. Cách dùng outbox

Trong cùng database transaction:

- Ghi business state;
- Ghi outbox event có event ID ổn định;
- Commit.

Publisher đọc outbox và gửi event. Nếu publish thành công nhưng publisher crash trước khi đánh dấu sent, event có thể được gửi lại. Consumer vẫn cần idempotency/deduplication.

### 13.3. Outbox không tự bảo đảm consumer exactly-once

Outbox bảo đảm intent phát event được lưu cùng transaction business. Delivery thường vẫn có thể at-least-once. Consumer cần inbox/unique event ID hoặc business idempotency.

## 14. Inbox và idempotent consumer

Inbox lưu event đã được consumer nhận diện/xử lý trong boundary bền vững.

### 14.1. Mẫu xử lý

1. Nhận event có event ID ổn định;
2. Insert inbox record với unique constraint;
3. Nếu event đã tồn tại, trả acknowledgement theo contract mà không lặp effect;
4. Nếu mới, áp dụng business transition và lưu kết quả trong transaction;
5. Commit;
6. Acknowledge broker.

### 14.2. Crash sau commit trước ack

Broker có thể giao lại event. Inbox unique key khiến lần giao lại nhận diện duplicate; consumer trả acknowledgement mà không lặp business effect.

### 14.3. Không deduplicate chỉ bằng payload hash

Hai event giống payload có thể là hai sự kiện nghiệp vụ hợp lệ. Dùng event ID/operation ID do producer tạo theo contract; payload hash chỉ là một tín hiệu bổ trợ.

## 15. Workflow nhiều bước và saga

Một workflow dài không thể luôn nằm trong một transaction. Hãy dùng durable workflow state và step identity.

### 15.1. Mỗi step có trạng thái

- NOT_STARTED;
- IN_PROGRESS;
- SUCCEEDED;
- FAILED_RETRYABLE;
- UNKNOWN;
- COMPENSATING;
- COMPENSATED;
- FAILED_FINAL.

### 15.2. Step identity ổn định

Workflow ID + step name/version tạo identity cho một bước. Retry step phải dùng cùng operation identity và lưu result để workflow tiếp tục từ checkpoint.

### 15.3. Saga compensation không phải rollback nguyên tử

Nếu reserve inventory thành công nhưng payment thất bại, workflow có thể release inventory bằng một compensating action. Compensation là một business action mới có thể thất bại hoặc chạy lặp; nó cũng cần idempotency key và trạng thái riêng.

### 15.4. Không chạy lại toàn workflow khi chỉ một step lỗi

Đọc durable state, xác định step đã hoàn tất, step đang UNKNOWN và step an toàn để tiếp tục. Reconcile step UNKNOWN trước khi retry side effect.

## 16. Idempotency ở cấp từng bước automation

Runbook automation thường gồm nhiều lệnh: kiểm tra, scale, drain, restart, verify. Mỗi bước cần contract riêng.

### 16.1. Phân loại thao tác

| Thao tác | Rủi ro khi lặp | Thiết kế an toàn |
| --- | --- | --- |
| Read-only query | Thường thấp | Ghi timestamp/source; giới hạn tải |
| Set desired replicas = N | Lặp thường hội tụ | Kiểm tra target và giới hạn |
| Increment replicas by 1 | Tăng lặp ngoài ý muốn | Thay bằng set-to-target hoặc operation ID |
| Restart instance | Có thể gián đoạn lặp | Ghi restart generation/operation và kiểm tra trạng thái |
| Drain queue | Có thể bỏ sót hoặc lặp | Checkpoint, bounded batch, ack/dedup |
| Replay messages | Duplicate side effects | Replay ID, event ID, consumer idempotency |
| Rotate credential | Có thể tạo nhiều key/version | Rotation workflow ID, overlap, state reconciliation |
| Failover | Có thể gây split brain | Fencing, leader state, explicit approval |
| Create resource | Có thể tạo resource trùng | Stable resource key/name + unique ownership |

### 16.2. Chuyển command imperative thành desired state khi có thể

“Tăng thêm một replica” phụ thuộc trạng thái hiện tại và không an toàn khi lặp. “Đảm bảo có 5 replicas” mô tả target và có thể hội tụ về cùng trạng thái.

### 16.3. Một bước có side effect cần checkpoint

Trước và sau mỗi step, ghi operation ID, target, precondition, status, result, timestamp và next action. Khi restart workflow, đọc checkpoint thay vì chạy từ đầu.

## 17. Declarative convergence

Controller declarative liên tục so sánh desired state với observed state và thực hiện điều chỉnh để hai trạng thái hội tụ.

### 17.1. Vì sao hữu ích?

Nếu controller chạy lại, nó không cần nhớ từng lần command đã được gửi; nó đọc trạng thái hiện tại và tiếp tục đưa hệ thống về desired state.

### 17.2. Điều kiện để hội tụ an toàn

- Desired state có identity/version;
- Reconciliation loop có giới hạn tốc độ;
- Operations có preconditions;
- Side effects có deduplication;
- Controller xử lý stale observations;
- Có ownership và conflict resolution;
- Không đảo ngược thay đổi mới hơn bằng state cũ.

### 17.3. Declarative không có nghĩa là vô hại

Một controller có thể liên tục xóa resource ngoài ý muốn nếu desired state sai. Cần validate, diff/plan, approval cho thay đổi rủi ro cao và giới hạn blast radius.

## 18. Lock, lease và fencing token

Lock có thể giúp tránh concurrent execution, nhưng lock đơn lẻ không giải quyết mọi crash window.

### 18.1. Lock

Dùng lock để giới hạn một worker điều phối một resource hoặc workflow tại một thời điểm. Lock cần scope, owner, timeout và cách xử lý stale lock.

### 18.2. Lease

Lease có expiry cho phép hệ thống thu hồi ownership khi worker chết. Nhưng worker cũ có thể tiếp tục chạy sau khi lease hết hạn do pause hoặc network partition.

### 18.3. Fencing token

Mỗi lần cấp lease tạo token tăng đơn điệu. Resource nhận write chỉ chấp nhận token mới hơn token đã thấy. Nhờ đó worker cũ không thể ghi đè sau khi lease đã được cấp cho worker mới.

### 18.4. Lock không thay idempotency

Request có thể được gửi lại sau khi lock được giải phóng; side effect cũ có thể đã commit. Vẫn cần operation ID, durable state và reconciliation.

## 19. Retention, TTL và key expiration

Idempotency record cần tồn tại đủ lâu để bao phủ mọi con đường retry/replay hợp lệ.

### 19.1. Tính retention horizon

Xem xét:

- Client retry window;
- Queue retention/redelivery;
- Maximum workflow duration;
- Callback delay;
- Provider key retention;
- Manual replay/backfill window;
- Disaster recovery/restore window;
- Business dispute/reconciliation window.

### 19.2. TTL quá ngắn

Key hết hạn trước khi retry hoặc callback đến có thể làm request cũ trở thành operation mới, tạo duplicate effect.

### 19.3. TTL quá dài

Record có thể tăng storage và làm khó việc key reuse. Dùng archival/compaction theo policy nhưng giữ tombstone hoặc business uniqueness nếu cần.

### 19.4. Key reuse sau expiry

Quy định rõ key có được dùng lại không. Với business operation có side effect quan trọng, thường nên dùng operation ID không tái sử dụng trong business retention horizon.

## 20. Security và privacy của idempotency data

- Key không chứa PII hoặc payment data;
- Không log raw secrets hoặc full sensitive payload;
- Scope key theo tenant/account để ngăn cross-tenant collision;
- Caller phải được authorization cho operation/result;
- Fingerprint không lưu dữ liệu nhạy cảm không cần thiết;
- Record có access control và retention;
- Audit ai đọc/replay/override operation;
- Không cho người dùng đoán key để xem trạng thái operation của người khác.

## 21. Replay, backfill và thao tác thủ công

Replay là một nguồn duplicate phổ biến vì người vận hành có thể không biết operation trước đã tạo side effect hay chưa.

### 21.1. Trước khi replay

1. Xác định logical operation/event IDs;
2. Kiểm tra trạng thái hiện tại và idempotency record;
3. Xác định side effect đã xảy ra chưa;
4. Kiểm tra key còn trong retention window;
5. Xác minh replay có dùng cùng identity không;
6. Đánh giá blast radius và approval;
7. Chạy dry-run/preview nếu có;
8. Ghi decision và audit.

### 21.2. Replay theo batch có giới hạn

Dùng batch size, rate limit, checkpoint, pause/resume và stop conditions. Không replay toàn bộ queue khi chưa xác định loại message và downstream capacity.

### 21.3. Manual retry cần giữ operation identity

UI/tool nên hiển thị operation ID, status, last attempt và action an toàn tiếp theo. Nút “retry” không được tự tạo một logical operation mới khi trạng thái cũ UNKNOWN.

### 21.4. Không dùng delete-and-retry để chữa lỗi

Xóa idempotency record hoặc inbox row có thể xóa bằng chứng chống trùng. Chỉ thực hiện cleanup theo retention/repair procedure đã được review và audit.

## 22. Dry-run, approval và safety controls

Tính lặp an toàn không thay thế kiểm soát quyền và blast radius.

### 22.1. Dry-run

Preview target, current state, planned changes, affected resources và expected side effects. Dry-run phải nói rõ phần nào được mô phỏng và phần nào không thể xác minh.

### 22.2. Approval

Các thao tác như charge/refund, replay, failover, delete, rotate/revoke credential hoặc thay đổi traffic có thể cần approver theo policy. Approval gắn với operation ID, scope, payload fingerprint và expiry.

### 22.3. Guardrails

- Least privilege;
- Scope allowlist;
- Rate/batch limit;
- Concurrency limit;
- Deadlines;
- Kill switch;
- Stop conditions;
- Rollback/compensation plan;
- Audit trail;
- Human confirmation cho side effect rủi ro cao.

### 22.4. Approval không làm operation idempotent

Nếu người dùng bấm approve hai lần, hệ thống vẫn phải chống thực hiện side effect trùng. Approval record và execution record là hai state riêng có liên kết.

## 23. Thiết kế API và automation contract

Một API hỗ trợ idempotency cần quy định hành vi duplicate rõ ràng.

### 23.1. Request contract

- Header/field mang idempotency key;
- Scope của key;
- Operation ID;
- Payload fingerprint rule;
- Key retention;
- Duplicate response semantics;
- In-progress response semantics;
- Conflict semantics;
- Status lookup endpoint;
- Authorization requirements.

### 23.2. Response contract gợi ý

| Tình huống | Response behavior |
| --- | --- |
| Key mới | Claim operation và bắt đầu xử lý |
| Key đã SUCCEEDED, payload giống | Trả stored result hoặc operation reference |
| Key đang IN_PROGRESS | Trả status/in-progress reference hoặc wait bounded |
| Key có payload khác | Conflict; không chạy side effect |
| Key UNKNOWN | Trả UNKNOWN và hướng dẫn status lookup/reconciliation |
| Key đã hết retention | Theo policy; không giả định an toàn để tạo lại |

### 23.3. Status lookup

Cho phép caller tra cứu bằng operation ID/reference. Status endpoint cần authorization, freshness indication và semantics rõ về eventual consistency.

## 24. Pseudocode cho atomic claim và xử lý duplicate

~~~text
function execute(command):
    scope = derive_scope(command.tenant, command.type)
    key = command.idempotency_key
    fingerprint = canonical_fingerprint(command.business_fields)

    record = atomic_insert_if_absent(
        scope,
        key,
        fingerprint,
        status = IN_PROGRESS
    )

    if record.inserted:
        return run_and_persist_effect(record, command)

    existing = load_record(scope, key)

    if existing.fingerprint != fingerprint:
        return CONFLICT

    if existing.status == SUCCEEDED:
        return existing.stored_result

    if existing.status == IN_PROGRESS:
        return IN_PROGRESS_WITH_OPERATION_ID

    if existing.status == UNKNOWN:
        return reconcile_before_retry(existing)

    if existing.status == FAILED_RETRYABLE:
        return retry_same_logical_operation(existing, command)

    return existing.final_result
~~~

Đây là pseudocode khái niệm. atomic_insert_if_absent phải được bảo vệ bằng unique constraint/transaction hoặc primitive atomic tương đương; không triển khai thành check-then-insert không đồng bộ.

## 25. Mẫu metadata cho idempotent automation

~~~yaml
automation_operation:
  operation_id: "<stable-logical-operation-id>"
  idempotency:
    key: "<opaque-stable-key>"
    scope:
      tenant: "<tenant-id>"
      action: "<operation-type>"
      environment: "<environment>"
    payload_fingerprint: "<canonical-hash>"
    retention_until: "<timestamp>"
  state:
    status: IN_PROGRESS
    attempt_count: 1
    created_at: "<timestamp>"
    updated_at: "<timestamp>"
    owner: "<worker-or-controller>"
    lease_until: "<timestamp>"
  effect:
    target: "<resource-or-business-object>"
    provider_reference: null
    result_reference: null
  safety:
    dry_run: true
    approval_reference: "<approval-id-if-required>"
    max_attempts: 4
    deadline: "<timestamp>"
    stop_conditions:
      - operation-outcome-unknown
      - payload-fingerprint-conflict
      - target-outside-allowlist
  audit:
    incident_reference: "<incident-id-if-applicable>"
    actor: "<service-or-user>"
~~~

Đây là mẫu thiết kế, không phải schema bắt buộc. Không ghi secret hoặc payload nhạy cảm trực tiếp vào record.

## 26. Case study A — Payment timeout sau provider commit

### 26.1. Failure condition

Provider đã charge nhưng response bị mất. Worker timeout và tạo key mới khi retry.

### 26.2. Cách sửa

- Sinh operation ID trước attempt đầu;
- Giữ nguyên idempotency key qua retry;
- Truyền key tới provider nếu contract hỗ trợ;
- Lưu provider reference;
- Timeout sau khi request có thể đã tới provider chuyển operation sang UNKNOWN;
- Status lookup/reconciliation trước khi retry side effect.

### 26.3. Invariants

- Một logical purchase chỉ có một charge;
- UNKNOWN không bị coi là final failure;
- Retry không tạo key mới;
- Ledger và provider state được reconcile.

## 27. Case study B — Queue redelivery và consumer crash

### 27.1. Failure condition

Consumer ghi business state xong nhưng crash trước ack. Broker redeliver event.

### 27.2. Cách sửa

- Producer phát event ID ổn định;
- Consumer insert inbox record có unique constraint;
- Business update và inbox state cùng transaction;
- Ack sau commit;
- Redelivery nhận diện duplicate và không lặp effect.

### 27.3. Invariants

- Một event ID chỉ tạo một business effect;
- Event không bị mất do ack sớm;
- DLQ/redrive có owner và replay policy.

## 28. Case study C — Automation tăng replica nhiều lần

### 28.1. Failure condition

Job retry sau timeout và mỗi lần chạy lệnh “tăng thêm 2 replicas”. Service tăng từ 4 lên 6 rồi 8 rồi 10.

### 28.2. Cách sửa

Đổi operation thành “đảm bảo desired replicas = 6”, đọc observed state, giới hạn min/max, lưu operation ID và xác minh kết quả trước khi kết thúc.

### 28.3. Invariants

- Desired state là 6;
- Repeated reconcile không làm tăng thêm replicas;
- Capacity/tenant limits không bị vượt;
- Controller có thể tiếp tục sau restart.

## 29. Case study D — Credential rotation chạy hai lần

### 29.1. Failure condition

Worker crash sau khi tạo credential mới nhưng trước khi cập nhật secret reference. Retry tạo thêm credential; workload nhận các version không đồng nhất.

### 29.2. Cách sửa

- Rotation workflow ID ổn định;
- Ghi credential version/reference ngay sau khi provider tạo;
- Có state machine: CREATED, DISTRIBUTING, VERIFIED, OLD_REVOKED;
- Retry tiếp tục step chưa hoàn tất;
- Reconcile provider và secret store trước khi tạo version mới;
- Revoke credential cũ sau khi rollout gates đạt.

### 29.3. Invariants

- Một rotation workflow không tạo credential vô hạn;
- Mọi workload có thể xác định version hiện hành;
- Credential cũ chỉ revoke khi điều kiện chuyển đổi đạt;
- Retry không bỏ qua verification.

## 30. Case study E — Failover bị gọi lặp

### 30.1. Failure condition

Hai automation cùng nhận alert và đồng thời promote hai replica khác nhau.

### 30.2. Cách sửa

- Một failover operation ID;
- Atomic claim theo database cluster;
- Leader epoch/fencing token tăng đơn điệu;
- Verify current leader và replication lag;
- Approval theo policy;
- Status reconciliation trước khi retry promote;
- Stop nếu topology hoặc epoch không rõ.

### 30.3. Invariants

- Chỉ một leader được quyền commit;
- Fencing token cũ bị từ chối;
- Failover retry không promote thêm node;
- Client endpoint được cập nhật có kiểm soát.

## 31. Case study F — Replay incident queue tạo duplicate notification

### 31.1. Failure condition

Operator replay toàn bộ message sau khi dashboard chậm cập nhật. Một phần message đã được xử lý thành công nhưng bị gửi lại.

### 31.2. Cách sửa

- Xác định event ID và operation status;
- Preview batch và số lượng side effects;
- Chỉ replay event chưa hoàn tất hoặc có semantics retry an toàn;
- Consumer inbox/dedup;
- Batch size/rate limit;
- Checkpoint, pause và audit.

### 31.3. Invariants

- Một notification business intent không gửi lặp ngoài policy;
- Replay cùng event ID không tạo side effect thứ hai;
- Operator nhìn thấy UNKNOWN và không được chọn blind replay.

## 32. Anti-patterns thường gặp

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Sinh key mới mỗi lần retry | Duplicate side effects | Giữ identity theo logical operation |
| Key chỉ lưu trong memory | Mất dấu sau restart | Durable record |
| Check-then-act không atomic | Race giữa workers | Unique constraint/atomic claim |
| Coi timeout là failure cuối | Charge/resource trùng | UNKNOWN + reconciliation |
| Dedup bằng payload hash | Gộp nhầm hai business events hợp lệ | Stable event/operation ID |
| TTL ngắn hơn retry horizon | Duplicate đến muộn | Retention theo delivery/replay window |
| Lock là cơ chế duy nhất | Worker cũ có thể tiếp tục sau lease expiry | Fencing + idempotency |
| Retry vô hạn | Retry storm | Budget, deadline, backoff, jitter |
| Retry toàn workflow | Lặp side effect đã hoàn tất | Durable step state |
| Xóa record rồi replay | Mất bằng chứng chống trùng | Repair/reconciliation có audit |
| Dùng “exactly once” không giới hạn boundary | False confidence | Mô tả guarantee cụ thể |
| Approval không gắn operation | Approve hai lần tạo hai execution | Approval/operation identity |
| Không lưu payload fingerprint | Key reuse với request khác | Canonical fingerprint và conflict |
| Không có status lookup | UNKNOWN bị retry mù | Reconciliation path |

## 33. Observability cho idempotency

Theo dõi operation, không chỉ request attempts.

### 33.1. Metrics hữu ích

- New logical operations;
- Attempts per operation;
- Duplicate request count;
- Idempotency conflict count;
- IN_PROGRESS age;
- UNKNOWN count/age;
- Reconciliation success/failure;
- Duplicate business effects detected;
- Retry budget exhaustion;
- Expired key/replay attempts;
- Outbox lag/inbox duplicate rate;
- Workflow step retry count.

### 33.2. Log và trace

Gắn operation ID, attempt ID, event ID, workflow ID và step ID. Không log raw key hoặc sensitive payload nếu không cần. Trace mỗi attempt nhưng liên kết chúng về cùng logical operation.

### 33.3. Alert theo invariant

Alert khi UNKNOWN age vượt ngưỡng, IN_PROGRESS bị treo, idempotency conflict tăng bất thường, duplicate business effect được phát hiện hoặc outbox/inbox lag vượt policy.

## 34. Kiểm thử tính lặp an toàn

Test suite cần mô phỏng duplicate và crash windows, không chỉ gọi hàm hai lần tuần tự.

### 34.1. Các test bắt buộc theo loại operation

- Gửi cùng key, cùng payload tuần tự;
- Gửi cùng key, cùng payload đồng thời;
- Gửi cùng key, payload khác;
- Crash trước side effect;
- Crash sau side effect trước khi lưu result;
- Timeout sau provider commit;
- Redelivery sau commit trước ack;
- Lease hết hạn khi worker cũ vẫn chạy;
- Retry sau khi record gần hết TTL;
- Manual replay trong khi operation còn IN_PROGRESS/UNKNOWN.

### 34.2. Expected assertions

- Chỉ một business effect;
- Duplicate trả stored result hoặc status;
- Payload conflict không thực thi;
- UNKNOWN không bị retry mù;
- Worker stale không thể ghi khi fencing token cũ;
- State có thể phục hồi sau restart;
- Audit record đầy đủ;
- Key retention bao phủ retry horizon.

### 34.3. Test phải kiểm tra failure trước và sau fix

Chứng minh test thất bại với implementation lỗi hoặc fault setup, rồi pass với implementation đã sửa. Nếu test luôn pass, nó chưa chứng minh khả năng phát hiện regression.

## 35. Tabletop: automation bị chạy lặp trong incident

### 35.1. Kịch bản 40 phút

| Mốc | Inject | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Provider timeout sau khi đã commit charge | Đánh dấu UNKNOWN |
| 00:05 | Worker retry tạo key mới | Phát hiện vi phạm identity |
| 00:10 | Hai worker claim cùng operation | Atomic reservation/unique key |
| 00:15 | Worker crash sau side effect | Reconcile trước retry |
| 00:20 | Queue redelivery sau commit trước ack | Inbox dedup |
| 00:25 | Operator đề nghị xóa record rồi replay | Dừng và yêu cầu repair procedure |
| 00:30 | Idempotency TTL sắp hết nhưng callback còn trễ | Giữ retention/tombstone phù hợp |
| 00:35 | Lease worker cũ hết hạn nhưng worker vẫn chạy | Fencing token |

### 35.2. Tiêu chí PASS

- Người học phân biệt operation với attempt;
- Giữ key ổn định qua retry;
- Không tạo side effect khi payload conflict;
- Dùng UNKNOWN và reconciliation;
- Chống concurrent duplicate;
- Có checkpoint cho workflow;
- Có guardrails/approval cho replay;
- Có owner, audit và next action.

## 36. Checklist nghiệm thu idempotent automation

- [ ] Logical operation và execution attempt được phân biệt.
- [ ] Operation ID được tạo trước attempt đầu và giữ ổn định.
- [ ] Key có scope tenant/action/environment rõ.
- [ ] Cùng key/cùng payload trả result hoặc status đã lưu.
- [ ] Cùng key/khác payload trả conflict, không thực thi side effect.
- [ ] Fingerprint được canonicalize theo business fields.
- [ ] Idempotency record được lưu bền vững.
- [ ] Atomic claim/unique constraint ngăn concurrent duplicates.
- [ ] IN_PROGRESS, SUCCEEDED, FAILED_RETRYABLE, UNKNOWN và final failure có semantics rõ.
- [ ] Timeout sau khả năng side effect được xử lý như UNKNOWN.
- [ ] Retry giữ nguyên operation identity và có budget/deadline/jitter.
- [ ] External provider contract, key retention và status lookup được xác minh.
- [ ] Outbox/inbox được dùng khi cần đồng bộ database với message delivery.
- [ ] Workflow có ID, step ID, checkpoint và compensation state.
- [ ] Lock/lease có fencing nếu stale worker có thể ghi.
- [ ] Declarative automation có desired state, diff và guardrails.
- [ ] Replay/manual retry có preview, approval, rate limit, checkpoint và audit.
- [ ] TTL bao phủ retry, callback, redelivery và manual replay horizon.
- [ ] Secrets/PII/payload nhạy cảm không bị lộ trong key/log/artifacts.
- [ ] Metrics theo dõi duplicate, UNKNOWN, conflict, stuck operation và reconciliation.
- [ ] Tests bao phủ sequential/concurrent duplicate, crash windows và ambiguous outcomes.
- [ ] Có owner, runbook, recovery path và review trigger.

**Ghi nhớ:** Muốn automation chạy lặp an toàn, phải giữ một identity cho cùng logical operation, ghi trạng thái bền vững, claim atomically và kiểm tra business effect. Retry, redelivery và worker restart không được tự tạo operation mới. Timeout sau khi side effect có thể đã xảy ra phải chuyển sang UNKNOWN và reconciliation. Với workflow nhiều bước, lưu checkpoint và idempotency ở từng step; với external provider, tuân contract và retention thực tế. “Exactly once” chỉ có ý nghĩa trong boundary được chứng minh; mục tiêu vận hành là tạo business outcome tương đương một lần, có evidence và có thể phục hồi sau crash.
