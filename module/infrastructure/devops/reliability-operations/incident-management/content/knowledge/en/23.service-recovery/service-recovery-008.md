# Xử lý replay, retry và tác vụ bị gián đoạn theo nguyên tắc an toàn

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **replay**, **retry**, **redrive**, **resume** và **compensation**; chọn đúng thao tác theo trạng thái công việc và side effect đã xảy ra.
- Giải thích delivery semantics at-most-once, at-least-once và giới hạn của exactly-once; thiết kế xử lý logical operation có thể nhận message nhiều lần nhưng không tạo tác động nghiệp vụ trùng.
- Lập **replay manifest** có phạm vi cố định, snapshot, danh sách loại trừ, dry-run, giới hạn tốc độ, phê duyệt và audit; tránh replay hàng loạt từ một truy vấn động.
- Khôi phục tác vụ bị gián đoạn bằng checkpoint, lease, fencing token và kiểm tra trạng thái durable; không tiếp tục từ checkpoint cũ khi worker cũ còn có thể ghi dữ liệu.
- Phân loại lỗi retryable/permanent/unknown, dùng retry budget, backoff, jitter, deadline và circuit breaker để ngăn retry storm.
- Xử lý timeout sau side effect bằng idempotency key, operation ledger và reconciliation; phân biệt “không có response” với “chưa thực hiện”.
- Bảo vệ ordering, schema compatibility, DLQ, poison message, Saga và compensation khi redrive.
- Điều phối replay/retry trong **Incident Command**, ghi nhận bằng chứng, xác nhận kết quả và cải tiến runbook/postmortem cho **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao replay và retry có thể làm incident nặng hơn?

Một hệ thống thanh toán gửi lệnh thu tiền tới provider. Worker gọi provider thành công nhưng bị timeout trước khi ghi ACK về broker. Message được giao lại. Nếu worker tạo idempotency key mới cho lần thử thứ hai, provider có thể thu tiền lần nữa.

Một tình huống khác: tác vụ xuất dữ liệu xử lý 10.000 bản ghi rồi worker bị dừng ở bản ghi 7.500. Khi khởi động lại, nếu chạy lại từ đầu mà không có checkpoint/idempotency, 7.500 bản ghi đầu có thể được gửi, ghi hoặc thông báo nhiều lần. Nếu tiếp tục từ 7.501 trong khi checkpoint 7.500 chưa được commit bền vững, có thể bỏ sót hoặc ghi sai dữ liệu.

Các thao tác phục hồi thường gặp:

- **Replay:** phát lại một tập event/message hoặc tái thực thi một logical operation đã có trước đó.
- **Retry:** thử lại một operation thất bại hoặc chưa rõ kết quả sau khi phân loại lỗi.
- **Redrive:** đưa message từ DLQ/quarantine trở lại luồng xử lý sau khi nguyên nhân được khắc phục và có phê duyệt.
- **Resume:** tiếp tục một tác vụ dài từ checkpoint đã commit và được xác minh.
- **Compensation:** thực hiện một hành động nghiệp vụ bù để xử lý side effect đã xảy ra; đây không phải replay ngược.

Những thao tác này có thể tạo lại tác động lên database, payment provider, inventory, email, webhook hoặc quyền truy cập. Vì vậy, **message có thể được giao lại nhiều lần; side effect nghiệp vụ phải được kiểm soát bằng operation identity, idempotency và đối soát**.

Trong chương **Phục hồi dịch vụ**, mục tiêu không phải làm queue trống hoặc làm job chuyển sang trạng thái xanh. Mục tiêu là đưa mỗi logical operation tới một kết quả nghiệp vụ xác minh được, không bỏ sót, không nhân đôi, không phá thứ tự và không tạo tải vượt khả năng hệ thống.

> **Nguyên tắc:** Trước khi retry/replay, trả lời ba câu hỏi: operation nào đang được xử lý, side effect nào có thể đã xảy ra, và bằng chứng nào cho phép thử lại an toàn?

### 1.1. Replay không đồng nghĩa với retry

| Thao tác | Điểm bắt đầu | Mục tiêu | Kiểm tra chính |
| --- | --- | --- | --- |
| **Retry** | Một operation thất bại/tạm lỗi/unknown | Thử lại có giới hạn | Loại lỗi, idempotency, deadline, retry budget |
| **Replay** | Một tập event hoặc operation lịch sử | Tái xử lý theo scope đã duyệt | Manifest, ordering, duplicate, schema và side effect |
| **Redrive** | Message đang ở DLQ/quarantine | Đưa message đã xử lý nguyên nhân về luồng chính | Poison root cause, owner, batch và audit |
| **Resume** | Tác vụ dài có checkpoint | Tiếp tục từ tiến độ durable | Checkpoint, lease, fencing, input snapshot |
| **Compensation** | Side effect đã xảy ra và cần bù | Đưa trạng thái nghiệp vụ về kết quả được chấp thuận | Business authorization, saga state, idempotency |

Ví dụ, webhook timeout có thể cần **reconciliation rồi retry**. Một projection bị sai do consumer bug có thể cần **replay event** vào projection mới. Một báo cáo lớn bị dừng có thể cần **resume từ checkpoint**. Một khoản thu đã hoàn tất nhưng đơn bị hủy có thể cần **refund/compensation**, không phải replay lệnh thu tiền.

### 1.2. Những kiểu “thành công giả”

- Broker ACK thành công nhưng database transaction chưa commit.
- Worker trả HTTP 200 cho handler nhưng downstream chưa xác nhận side effect.
- Job biến mất khỏi queue vì chuyển sang DLQ.
- Retry attempt trả success nhưng logical operation vẫn ở UNKNOWN.
- Checkpoint tăng trước khi output được ghi bền vững.
- Replay hoàn tất nhưng chạy sai tenant, sai version hoặc sai thứ tự.
- Dashboard đếm attempts thay vì logical operations.

Không dùng một trạng thái kỹ thuật đơn lẻ thay cho business outcome. Mỗi loại operation cần định nghĩa **điểm commit**, trạng thái cuối và nguồn đối soát có thẩm quyền.

## 2. Delivery semantics và giới hạn của exactly-once

### 2.1. At-most-once

Message được xử lý tối đa một lần theo semantics của hệ thống. Nếu consumer crash sau khi message bị ACK nhưng trước khi side effect commit, operation có thể bị mất. Cách này giảm duplicate delivery nhưng cần chấp nhận hoặc xử lý rủi ro mất việc.

Phù hợp với một số telemetry/best-effort signals có thể bỏ qua; không mặc định phù hợp với payment, inventory, entitlement hoặc công việc cần bảo đảm.

### 2.2. At-least-once

Message được giao lại cho tới khi được ACK hoặc đạt chính sách retry/DLQ. Điều này giảm khả năng mất message nhưng một logical operation có thể được giao nhiều lần.

Consumer phải:
- Dùng stable logical operation ID.
- Xác định idempotency key theo side effect.
- Lưu trạng thái xử lý bền vững.
- Xử lý timeout/duplicate delivery.
- Đối soát khi không biết downstream đã commit hay chưa.

Đây là semantics phổ biến trong queue/event processing. **At-least-once delivery không tự đảm bảo exactly-once business effect.**

### 2.3. Exactly-once: phải nói rõ phạm vi

“Exactly once” có thể chỉ:
- Một lần xử lý trong transaction của một broker.
- Một lần ghi vào một database có transaction/idempotency.
- Một lần cập nhật projection trong một consumer group.
- Một lần side effect xuyên database, payment provider, email và webhook.

Phạm vi cuối cùng khó đảm bảo chỉ bằng broker. Nếu database commit nhưng response bị mất, consumer có thể không biết commit đã xảy ra. Nếu provider không hỗ trợ idempotency hoặc query theo operation reference, ứng dụng cần reconciliation hoặc manual review.

Cách diễn đạt chính xác là **effectively-once trong phạm vi được xác định**: delivery có thể lặp, nhưng operation ledger, idempotency key, transaction boundary và reconciliation bảo đảm side effect không bị nhân đôi trong các điều kiện đã kiểm thử.

### 2.4. Phân biệt các identity

| Identity | Dùng để | Có nên thay đổi khi retry? |
| --- | --- | --- |
| Event ID | Nhận diện event gốc | Không |
| Logical operation ID | Nhận diện ý định nghiệp vụ | Không |
| Idempotency key | Khử trùng một side effect trong scope | Không, nếu vẫn cùng operation/effect |
| Attempt ID | Nhận diện một lần thực thi | Có, mỗi attempt khác nhau |
| Replay run ID | Nhận diện một đợt replay | Có, mỗi đợt khác nhau |
| Correlation/causation ID | Theo dõi quan hệ giữa event và action | Giữ liên kết tới operation gốc |
| Compensation operation ID | Nhận diện hành động bù | Tạo riêng, liên kết operation gốc |

Không dùng Attempt ID làm idempotency key; làm vậy mỗi lần retry sẽ trở thành một operation mới đối với downstream.

## 3. Mô hình trạng thái của operation và attempt

### 3.1. State machine tham khảo

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CLAIMED
    CLAIMED --> RUNNING
    RUNNING --> SUCCEEDED: durable outcome verified
    RUNNING --> RETRY_WAIT: retryable failure
    RUNNING --> UNKNOWN: side effect uncertain
    RUNNING --> CHECKPOINTED: durable checkpoint
    CHECKPOINTED --> CLAIMED: safe resume with new fence
    RETRY_WAIT --> CLAIMED: retry due and budget available
    UNKNOWN --> SUCCEEDED: reconciliation confirms effect
    UNKNOWN --> RETRY_WAIT: reconciliation confirms no effect
    UNKNOWN --> MANUAL_REVIEW: cannot determine safely
    RUNNING --> DLQ: permanent/poison after policy
    DLQ --> CLAIMED: approved redrive
    RUNNING --> CANCELLED: valid cancellation
    MANUAL_REVIEW --> SUCCEEDED: verified final outcome
    MANUAL_REVIEW --> COMPENSATION_PENDING: approved compensation
    COMPENSATION_PENDING --> COMPENSATED
```

Đây là state model khái niệm. Một hệ thống có thể có trạng thái khác, nhưng cần bảo đảm trạng thái không mâu thuẫn và chuyển đổi có audit.

### 3.2. Trạng thái operation khác trạng thái attempt

Một logical operation có thể có nhiều attempts:
- Operation `op-123` vẫn RUNNING/UNKNOWN.
- Attempt `a-1` kết thúc TIMEOUT.
- Attempt `a-2` đang chạy.
- Replay run `replay-2026-04` chọn operation đó.
- Side effect provider có thể đã thành công từ `a-1`.

Không đánh dấu operation FAILED chỉ vì một attempt timeout. Cũng không đánh dấu operation SUCCEEDED chỉ vì một attempt trả 200 nếu chưa xác minh durable outcome.

### 3.3. Các invariant cần giữ

1. Một logical operation có một stable ID xuyên suốt retry/replay.
2. Một side effect trong cùng scope có stable idempotency key.
3. Attempt mới không xóa lịch sử attempt cũ.
4. UNKNOWN không tự chuyển thành FAILED chỉ do hết timeout.
5. Checkpoint chỉ tiến sau khi bước tương ứng đã commit hoặc có cơ chế idempotent để phục hồi.
6. Worker mất lease không được phép commit kết quả sau worker mới.
7. Compensation là operation riêng, có authorization và liên kết causation.
8. Một operation chỉ có final outcome khi evidence đủ theo contract.

## 4. Lập replay manifest có phạm vi cố định

### 4.1. Không replay bằng một truy vấn động không có snapshot

Một truy vấn kiểu “lấy tất cả events lỗi trong 30 ngày rồi replay” có thể:
- Chọn lại events đã được sửa và đã chạy thành công.
- Bỏ sót events đến sau lúc query.
- Chọn nhiều tenant hoặc loại operation ngoài scope.
- Chạy event schema không tương thích.
- Lặp lại side effects đã commit.
- Làm thay đổi tập dữ liệu khi query chạy nhiều lần.

Trước replay, tạo **manifest bất biến** để định nghĩa chính xác tập operation.

### 4.2. Manifest cần có gì?

| Trường | Mục đích |
| --- | --- |
| Replay run ID | Nhận diện đợt replay |
| Service/environment | Scope dịch vụ và môi trường |
| Source/topic/table | Nguồn event/operation |
| Selection criteria | Thời gian, event type, schema, tenant tier, partition |
| Snapshot/watermark | Giới hạn tập dữ liệu tại thời điểm tạo |
| Operation/event IDs | Tập ID cụ thể được chọn |
| Input checksum/count | Phát hiện manifest bị thay đổi |
| Included/excluded counts | Giải thích vì sao operation được chọn hoặc loại |
| Eligibility status | SAFE_TO_REPLAY, ALREADY_DONE, UNKNOWN, BLOCKED |
| Idempotency scope | Xác định key và side effect |
| Ordering contract | Partition/aggregate sequence |
| Rate/concurrency limits | Giới hạn tải |
| Approver/owner | Người duyệt và người thực hiện |
| Dry-run evidence | Số liệu và cảnh báo trước khi chạy |
| Start/end and audit | Timeline và kết quả thực tế |

Manifest có thể lưu trong hệ thống audit/run ledger đã được phê duyệt. Không cần đưa payload nhạy cảm vào manifest nếu operation ID và secure reference là đủ.

### 4.3. Phân loại trước khi chạy

Mỗi operation nên được gán một trong các nhóm:

- **ALREADY_DONE:** final effect đã được xác minh; không replay.
- **SAFE_TO_REPLAY:** chưa có side effect hoặc side effect có idempotency đã xác minh.
- **UNKNOWN:** không rõ side effect; reconciliation trước.
- **BLOCKED:** schema, authorization, dependency hoặc business condition chưa đạt.
- **EXPIRED/CANCELLED:** chỉ loại khỏi replay khi policy và audit cho phép.
- **DUPLICATE_SOURCE:** nhiều event đại diện cùng logical operation; dedupe theo contract.
- **MANUAL_REVIEW:** rủi ro/giá trị cao, không thể tự quyết định.

Không gộp UNKNOWN vào SAFE_TO_REPLAY. Đó là một trong những nguyên nhân phổ biến gây double charge, duplicate shipment hoặc gửi thông báo nhiều lần.

### 4.4. Dry-run và phê duyệt

Dry-run không gọi side effect. Nó cần:
1. Đếm operation IDs và kiểm tra uniqueness.
2. So với operation ledger và downstream references.
3. Xác minh schema/version/consumer compatibility.
4. Xác định ordering/partition.
5. Ước lượng work/capacity và dependency calls.
6. Tách ALREADY_DONE, SAFE, UNKNOWN, BLOCKED, EXPIRED.
7. Kiểm tra sample payload và audit access.
8. Tạo manifest checksum và xin approval theo policy.

Một dry-run “0 errors” không chứng minh replay an toàn nếu operation ledger thiếu coverage hoặc provider không thể tra cứu side effect.

### 4.5. Giữ nguyên identity và thời gian gốc

Khi replay:
- Giữ event ID và logical operation ID gốc.
- Tạo attempt ID và replay run ID mới.
- Ghi cả event_created_at, original_attempt_at và replayed_at.
- Không ghi đè timestamp nghiệp vụ gốc bằng thời gian replay.
- Giữ tenant, aggregate key, causation và correlation.
- Không sửa payload lịch sử để “vừa” consumer mới; dùng migration/version adapter có audit.

Điều này giúp phân biệt **thời điểm sự kiện xảy ra** với **thời điểm đội khôi phục xử lý lại**.

## 5. Khôi phục tác vụ bị gián đoạn bằng checkpoint và resume

### 5.1. Tác vụ dài cần checkpoint bền vững

Ví dụ export 1 triệu bản ghi, batch reconciliation, migration, media processing hoặc replay projection. Nếu tác vụ bị dừng, cần biết:
- Input snapshot nào đang được xử lý?
- Đã commit tới cursor/sequence nào?
- Output của bước cuối đã durable chưa?
- Có side effect ngoài hệ thống không?
- Worker cũ có còn khả năng ghi không?
- Có thể resume cùng version/code/schema không?

Checkpoint có thể lưu:
- Job ID và run ID.
- Input snapshot/version/watermark.
- Cursor/offset/partition và last committed sequence.
- Output reference/checksum.
- Completed stage và pending stage.
- Worker lease/fencing token.
- Code/schema version.
- Checkpoint timestamp và audit.

### 5.2. Không ghi checkpoint trước khi output bền vững

Hai thứ tự sai thường gặp:

**Sai A – checkpoint trước side effect**

1. Ghi cursor = 500.
2. Worker crash trước khi ghi output cho record 500.
3. Resume từ 501.
4. Record 500 bị bỏ sót.

**Sai B – side effect trước checkpoint nhưng không idempotent**

1. Gửi webhook cho record 500.
2. Partner nhận webhook.
3. Worker crash trước khi checkpoint.
4. Resume từ 500.
5. Webhook được gửi lần nữa.

Giải pháp:
- Gộp output và checkpoint trong cùng transaction nếu cùng database/transaction boundary.
- Dùng transactional outbox cho side effect được phát sau commit.
- Dùng stable idempotency key khi gọi downstream.
- Lưu per-item operation ledger nếu job có nhiều side effects.
- Khi không thể bảo đảm atomicity, đánh dấu UNKNOWN và reconcile trước resume.

### 5.3. Checkpoint theo chunk và progress watermark

Với job theo lô:
- Chia thành chunk có kích thước và thời gian xử lý giới hạn.
- Ghi nhận chunk start/end, input version và checksum.
- Chỉ advance watermark sau khi mọi side effect trong chunk có durable outcome.
- Lưu lỗi/unknown riêng, không đánh dấu chunk hoàn tất nếu còn item chưa giải quyết.
- Có thể retry chunk nếu mọi item idempotent; nếu không, phải reconcile từng item.

Watermark phải đại diện **điểm commit**, không phải item cuối cùng worker đã đọc.

### 5.4. Lease và fencing token chống worker cũ

Worker có thể bị pause, mất network hoặc GC lâu rồi tiếp tục chạy sau khi lease hết hạn. Một worker mới nhận job và bắt đầu resume. Nếu worker cũ vẫn được phép ghi, hai worker có thể cùng commit.

Cơ chế tham khảo:
- Lease có thời hạn và heartbeat.
- Mỗi lần claim tạo **monotonically increasing fencing token**.
- Mọi write/checkpoint phải kiểm tra token hiện tại.
- Worker cũ có token thấp hơn bị từ chối.
- Worker mới chỉ resume sau khi kiểm tra durable checkpoint và operation ledger.

Lease timeout một mình không đủ: worker cũ có thể chưa biết mình đã mất lease. Fencing token phải được enforce tại nơi ghi state.

### 5.5. Resume khác với restart

| Tình huống | Hành động |
| --- | --- |
| Checkpoint durable, output xác minh | Resume từ checkpoint kế tiếp |
| Checkpoint cũ hơn output đã commit | Reconcile ledger/output rồi advance checkpoint |
| Checkpoint mới hơn output | Dừng, điều tra invariant; không bỏ qua đoạn |
| Worker cũ còn lease/fence hợp lệ | Chưa cho worker mới cùng ghi |
| Schema/input snapshot đã thay đổi | Re-plan hoặc tạo run mới có migration |
| Side effect UNKNOWN | Reconcile trước khi resume |
| Checkpoint hỏng/checksum mismatch | Quarantine, khôi phục từ bản bền vững/backup theo policy |

Không “chỉ restart container” nếu tác vụ có side effects hoặc checkpoint semantics không rõ.

## 6. Idempotency và deduplication cho replay an toàn

### 6.1. Idempotency key phải đại diện cùng một ý định

Ví dụ:
- `capture:order-123:payment-1`
- `send-webhook:partner-A:event-987`
- `reserve-stock:warehouse-2:order-123:line-4`

Một retry của cùng side effect phải sử dụng lại key đó. Không dùng:
- Timestamp của attempt.
- Random UUID mới cho mỗi retry.
- Worker ID.
- Replay run ID thay cho operation ID.

Nếu cùng một event có thể tạo nhiều side effects hợp lệ, key cần phân biệt effect và scope; không dùng một key chung cho mọi bước.

### 6.2. Operation ledger

Một ledger tối thiểu có thể lưu:

| Field | Ý nghĩa |
| --- | --- |
| logical_operation_id | ID nghiệp vụ ổn định |
| effect_name/scope | Side effect đang kiểm soát |
| idempotency_key | Key đã gửi tới downstream |
| status | PENDING/RUNNING/SUCCEEDED/UNKNOWN/FAILED_FINAL |
| attempt_count | Số lần thực thi |
| downstream_reference | Provider/DB reference |
| response_hash/status | Bằng chứng kết quả, không nhất thiết lưu payload nhạy cảm |
| last_attempt_at | Timeline |
| replay_run_id | Đợt replay liên quan |
| fencing_token | Quyền ghi hiện tại |

Ledger cần unique constraint trên key theo scope phù hợp và được ghi trong transaction thích hợp. Chỉ thêm trường idempotency vào code mà không có durable storage/uniqueness chưa đủ.

### 6.3. Idempotency retention phải dài hơn cửa sổ replay

Nếu provider chỉ giữ key 24 giờ nhưng DLQ có thể redrive sau 7 ngày, cùng key có thể bị coi là mới khi replay muộn. Cần hiểu:
- Provider retention và phạm vi uniqueness.
- Retry/replay window tối đa.
- DLQ retention và manual replay window.
- Local ledger retention.
- Event archive/backfill policy.

Khi key downstream đã hết hạn, **không mặc định retry an toàn**. Dùng provider reference/ledger reconciliation hoặc manual review.

### 6.4. Deduplication không thay thế kiểm tra business state

Một key có thể được ghi nhận SUCCEEDED trong ledger nhưng dữ liệu nghiệp vụ đã bị sửa/compensate sau đó. Trước replay, xem current business state và saga status. Dedup record ngăn lặp effect cũ; nó không tự xác định operation còn hợp lệ.

## 7. Xử lý timeout và side effect chưa rõ kết quả

### 7.1. Timeout không đồng nghĩa với thất bại

Một request có thể:
1. Không rời khỏi client.
2. Đến gateway nhưng chưa tới provider.
3. Provider nhận nhưng chưa commit.
4. Provider commit, response bị mất.
5. Provider trả response, client crash trước khi ghi ledger.

Chỉ từ timeout, worker không thể biết trạng thái nào đã xảy ra.

### 7.2. Quy trình UNKNOWN → reconcile

1. Ghi operation ID, idempotency key, attempt ID, timestamp và downstream reference.
2. Đặt operation ở UNKNOWN; không tạo key mới.
3. Query provider/ledger bằng reference/idempotency key theo API và quyền được duyệt.
4. Nếu side effect đã commit: ghi nhận final success, cập nhật local state bằng transaction.
5. Nếu downstream xác nhận chưa thực hiện: retry cùng key theo contract.
6. Nếu không thể xác định: giữ UNKNOWN, chuyển manual review/escalation.
7. Lưu bằng chứng và thời điểm đối soát.

Nếu provider không có API query, cần contract, settlement report, callback hoặc quy trình reconciliation chính thức. Không đoán theo HTTP timeout.

### 7.3. Late response sau khi retry đã bắt đầu

Một attempt cũ có thể trả kết quả sau khi attempt mới bắt đầu. Hệ thống phải:
- Gắn response với attempt và operation ID.
- Chỉ cho phép một final state hợp lệ theo state machine.
- Dùng compare-and-set/version để ngăn response cũ ghi đè kết quả mới.
- Reconcile side effects nếu cả hai downstream calls có thể đã commit.
- Không bỏ response muộn chỉ vì attempt hiện tại đã kết thúc.

## 8. Retry policy: phân loại, budget và backoff

### 8.1. Chỉ retry lỗi có khả năng hồi phục

| Loại lỗi | Ví dụ | Hành động |
| --- | --- | --- |
| Transient network | Connection reset, DNS timeout | Retry có giới hạn và backoff |
| Throttling | HTTP 429, quota exceeded | Tuân Retry-After, giảm rate |
| Transient dependency | 502/503, failover đang diễn ra | Circuit breaker và retry budget |
| Permanent validation | Payload/schema sai | Không retry; quarantine/DLQ |
| Business rejection | Order cancelled, limit exceeded | Final disposition theo contract |
| Authorization | Permission denied | Sửa quyền qua quy trình; không retry bằng quyền cao hơn |
| Unknown outcome | Timeout sau side effect | Reconcile trước |
| Resource saturation | DB pool exhausted, queue full | Backpressure, giảm concurrency; retry ngay sẽ nặng hơn |

Không retry lỗi vĩnh viễn và không retry liên tục một dependency đang quá tải.

### 8.2. Exponential backoff và jitter

Một policy minh họa:

```text
delay = random(0, min(cap, base * 2^attempt))
next_attempt_at = now + delay
```

Full jitter làm các workers không retry đồng loạt. Một số hệ thống dùng equal/decorrelated jitter; chọn cách đã kiểm thử. Nếu provider trả Retry-After, tuân thời gian tối thiểu theo contract và không cộng thêm tải trước thời điểm đó.

### 8.3. Retry budget và deadline

Retry policy nên giới hạn:
- Attempts tối đa cho một logical operation.
- Tổng elapsed time.
- Số retry tối đa trên dependency trong cửa sổ.
- Retry ratio so với original operations.
- Tổng scheduled retries/backlog.
- Deadline nghiệp vụ và expiry.
- Mức concurrency/rate trong thời gian retry.

Retry budget có thể được đặt theo service, dependency, tenant hoặc job class. Khi budget cạn, pause/circuit-break hoặc chuyển DLQ/manual review theo policy.

### 8.4. Tránh retry lồng nhau

Nếu HTTP client retry 3 lần, gateway retry 3 lần và worker retry 3 lần, một logical operation có thể tạo tới 27 downstream attempts trong trường hợp xấu. Cần một **retry owner/budget xuyên các lớp**, truyền deadline và attempt context, phân biệt lỗi đã được retry ở hop trước.

### 8.5. Không retry trong lúc dependency chưa phục hồi

Circuit breaker có thể ngăn call khi dependency đang lỗi. Half-open probe cần giới hạn và chọn operation an toàn. Không dùng replay batch lớn làm health check cho provider. Chỉ mở lại traffic/retry sau khi:
- Provider/DB health được xác minh.
- Quota và latency có headroom.
- Retry queue không tạo burst.
- Idempotency/operation ledger còn hiệu lực.

## 9. DLQ, poison messages và redrive

### 9.1. DLQ là khu cách ly có trách nhiệm

Một message vào DLQ cần có:
- Logical operation/event ID.
- Original topic/partition/offset.
- Payload/schema version hoặc secure reference.
- Lỗi cuối và attempt history.
- Side effect status: NOT_STARTED/SUCCEEDED/UNKNOWN.
- Tenant/business scope.
- Thời điểm và tuổi.
- Owner, reason, disposition deadline.

DLQ không phải trạng thái final của nghiệp vụ. Một message chỉ được coi là xử lý xong khi có disposition cuối được duyệt và audit.

### 9.2. Quy trình redrive

1. Nhóm message theo root cause/schema/dependency.
2. Xác minh lỗi gốc đã được sửa và regression test đạt.
3. Kiểm tra current business state, idempotency và duplicate.
4. Tạo manifest batch với IDs cố định.
5. Dry-run và xác nhận số lượng/loại trừ.
6. Redrive batch nhỏ, giới hạn rate/concurrency.
7. Theo dõi outcome, retry, DLQ recurrence, dependency và user impact.
8. Đối soát unknown/side effect.
9. Chỉ mở rộng khi gates đạt; lưu audit và owner.

Không redrive toàn bộ DLQ chỉ vì tỷ lệ lỗi hiện tại giảm. Message cũ có thể chứa payload sai, schema không tương thích hoặc business operation đã hết hiệu lực.

### 9.3. Poison message

Poison message luôn làm handler thất bại do payload, schema, invariant hoặc bug. Cách xử lý:
- Giới hạn attempts và quarantine.
- Giữ payload/evidence theo retention/security policy.
- Sửa parser/consumer hoặc migration adapter.
- Test với fixture đại diện.
- Xác định có cần backfill/transform hay không.
- Redrive sample nhỏ và xác minh.
- Nếu không thể xử lý, business owner duyệt skip/compensation/manual disposition.

Không bỏ message quan trọng khỏi partition chỉ để consumer chạy tiếp mà không ghi nhận khoảng trống nghiệp vụ.

## 10. Ordering, partition và concurrency khi replay

### 10.1. Replay có thể phá thứ tự lịch sử

Một event cũ có thể tới sau event mới nếu replay chạy trên queue khác hoặc consumer song song. Ví dụ:
- Order version 12 bị replay sau version 13.
- Payment captured bị xử lý sau refund.
- Inventory reserve chạy sau release.
- Entitlement revoke chạy sau grant mới.

Cần biết thứ tự có bắt buộc không và ở phạm vi nào: global, partition, aggregate, account, order hay không cần ordering.

### 10.2. Version guard và sequence

Consumer có thể kiểm tra:
- Aggregate version hiện tại.
- Event sequence/offset.
- Causation/parent event.
- Expected previous state.
- Timestamp chỉ dùng khi contract cho phép; không thay thế sequence đáng tin.

Nếu event cũ, có thể skip idempotently, rebuild projection từ snapshot/offset hoặc đưa vào manual review. Không ghi đè state mới bằng payload cũ.

### 10.3. Replay song song

Tăng concurrency làm replay nhanh hơn nhưng có thể:
- Vi phạm ordering trong cùng aggregate.
- Tăng DB lock/connection pressure.
- Tạo race condition trong dedup ledger.
- Vượt provider quota.
- Làm một tenant chiếm tài nguyên.
- Tăng retry amplification khi nhiều event cùng chạm dependency.

Dùng per-partition/per-aggregate serial execution khi cần, giới hạn concurrency toàn cục và per dependency, và tăng theo từng nấc.

## 11. Replay event, rebuild projection và compensation

### 11.1. Rebuild projection khác tái thực hiện side effect

Replay event vào read model/projection có thể an toàn nếu:
- Projection là derived state có thể rebuild.
- Consumer deterministic và versioned.
- Target projection tách biệt hoặc có cơ chế reset/checkpoint rõ.
- Không gửi email, thu tiền, tạo shipment hay gọi webhook trong quá trình rebuild.

Nếu cùng event handler vừa cập nhật projection vừa gọi provider, replay projection có thể vô tình thực hiện lại side effect. Tách event consumer thuần projection khỏi side-effect handler, hoặc có replay mode được kiểm soát và kiểm tra chặt.

### 11.2. Compensation không phải inverse tự động

Trong Saga, một chuỗi side effects có thể cần compensation:
- Payment captured → refund.
- Inventory reserved → release reservation.
- Shipment created → cancel shipment nếu carrier cho phép.
- Access granted → revoke entitlement.

Compensation không nhất thiết đưa hệ thống về đúng trạng thái cũ: refund có phí/thời gian; shipment có thể đã rời kho; email đã gửi không thể “thu hồi”. Cần business authorization, audit và idempotency riêng.

### 11.3. Không replay operation gốc sau khi đã compensate

Nếu payment đã captured rồi refund, replay capture có thể thu tiền lại. Trước replay phải đọc saga/operation state, compensation history và business intent hiện tại. Compensation operation có ID riêng và causation link tới operation gốc.

## 12. Điều phối replay/retry/resume trong Incident Command

### Bước 1. Chốt mục tiêu và loại thao tác

IC xác định đang cần retry một operation, replay một tập event, redrive DLQ, resume task hay compensation. Nêu rõ business outcome mong muốn và tác động nếu thao tác lặp.

### Bước 2. Xác định scope bất biến

Ghi service, environment, tenant, event/job type, time range, partition, schema version, operation IDs và watermark. Tạo manifest; không dùng query động không snapshot.

### Bước 3. Kiểm tra trạng thái và side effects

Đối chiếu operation ledger, downstream references, business state, idempotency retention, saga/compensation và checkpoint. Tách ALREADY_DONE, SAFE, UNKNOWN, BLOCKED, EXPIRED.

### Bước 4. Chọn owner và approver

IC điều phối. Service/DB/queue SME kiểm tra technical path. Business/data/payment/security owner duyệt tác động nghiệp vụ tương ứng. Executor và observer được chỉ định rõ; rủi ro cao cần observer độc lập.

### Bước 5. Dry-run và phê duyệt

Đọc manifest counts, sample, duplicate/unknown, schema compatibility, ordering, work estimate và dependency rate. Ghi approval, checksum và rollback/stop conditions.

### Bước 6. Chạy batch nhỏ

Dùng stable operation IDs/idempotency keys, attempt IDs mới, replay run ID riêng, rate/concurrency thấp và audit. Với task dài, kiểm tra checkpoint, lease/fencing trước resume.

### Bước 7. Theo dõi leading signals và business outcomes

Quan sát attempts/logical operation, terminal outcome, unknown, duplicate prevented, DLQ recurrence, queue age, checkpoint lag, stale worker/fence rejection, dependency saturation và user SLI.

### Bước 8. Quyết định ADVANCE/HOLD/STOP/ROLLBACK

- **ADVANCE:** sample outcomes và safety gates đạt; tăng một nấc.
- **HOLD:** thiếu bằng chứng, telemetry stale hoặc unknown chưa được giải quyết.
- **STOP:** hard safety breach, duplicate, wrong tenant, ordering corruption hoặc dependency saturation.
- **ROLLBACK:** dừng batch/consumer và quay về trạng thái vận hành an toàn nếu có thể; rollback không tự đảo side effect đã commit.
- **RE-PLAN:** sửa manifest, consumer, schema hoặc policy; phê duyệt lại nếu scope thay đổi.

### Bước 9. Reconcile và đóng operation

Đối chiếu local ledger với downstream/provider và business state. Mọi UNKNOWN, duplicate, compensation và DLQ cần final disposition, owner và audit. Không tính “attempt succeeded” làm operation success nếu chưa có durable evidence.

### Bước 10. Handoff và truyền thông

IC ghi số operation đã xác minh, đã skip, unknown, blocked, DLQ, residual owner, thời hạn và điều kiện tái mở. Phân biệt “replay batch completed” với “business outcomes reconciled”.

```mermaid
flowchart TD
    A[Incident cần xử lý operation/event cũ] --> B{Chọn thao tác}
    B --> C[Retry operation]
    B --> D[Replay manifest]
    B --> E[Redrive DLQ]
    B --> F[Resume checkpoint]
    B --> G[Compensation được duyệt]
    C --> H[Kiểm tra identity, attempts, error, idempotency]
    D --> I[Snapshot scope, IDs, checksum, dry-run]
    E --> J[Root cause, schema, side effect, owner]
    F --> K[Checkpoint durable, lease và fencing]
    G --> L[Business authorization, saga state, compensation key]
    H --> M[Phân loại SAFE / DONE / UNKNOWN / BLOCKED]
    I --> M
    J --> M
    K --> M
    L --> N[Thực hiện action bù riêng]
    M --> O{Có UNKNOWN hoặc hard gate?}
    O -- Có --> P[HOLD, reconcile hoặc manual review]
    O -- Không --> Q[Batch nhỏ với rate/concurrency giới hạn]
    P --> M
    Q --> R[Theo dõi business outcome và dependency]
    R --> S{Gates đạt?}
    S -- Chưa --> T[STOP/ROLLBACK và điều tra]
    T --> P
    S -- Đạt --> U{Còn operation đủ điều kiện?}
    U -- Có --> Q
    U -- Không --> V[Reconcile, audit, IC handoff]
    N --> V
```

## 13. Case study giả định: replay 2.400 payment operations an toàn

> **Tên hệ thống, số liệu, thời gian, ngưỡng và quyết định trong case này là giả định đào tạo.** Không coi là cấu hình production hoặc policy mặc định.

### 13.1. Bối cảnh

Một consumer xử lý payment status bị dừng trong lúc provider có latency cao. Broker giao lại một tập event gồm **2.400 logical payment operations**. Một số lần gọi provider có thể đã commit nhưng response không về consumer. Đội cần khôi phục trạng thái thanh toán và order mà không thu tiền trùng.

Business invariant:
- Một logical payment capture chỉ được thực hiện một lần theo operation key.
- Một operation đã được provider xác nhận không được gửi lại như một capture mới.
- UNKNOWN phải được reconciliation trước khi retry.
- Payment và order state được cập nhật có audit/causation.
- Không replay event cũ ghi đè payment state mới hơn.

### 13.2. Dry-run và manifest

Manifest snapshot được tạo lúc 09:00 giả định:

| Phân loại | Số operations | Quyết định |
| --- | ---: | --- |
| ALREADY_DONE, provider + ledger xác nhận | 1.100 | Skip, không replay |
| UNKNOWN, provider outcome chưa rõ | 450 | HOLD, reconciliation |
| SAFE_TO_REPLAY, chưa có side effect | 850 | Đưa vào replay batch |
| **Tổng** | **2.400** | Manifest bất biến |

Trong 450 UNKNOWN, reconciliation theo provider reference/idempotency key cho thấy:
- 320 operations đã được provider chấp nhận và capture; cập nhật local ledger/order state, không gọi capture lại.
- 130 operations không tìm thấy side effect và provider xác nhận có thể thử lại theo cùng idempotency contract.

Vì vậy replay-eligible cuối cùng là:

```text
850 + 130 = 980 operations
```

1.100 ALREADY_DONE và 320 UNKNOWN đã được xác nhận thành công được giữ nguyên; 130 UNKNOWN đã đối soát thành NOT_FOUND mới được chuyển sang SAFE_TO_REPLAY.

### 13.3. Lập manifest và kiểm tra trước khi chạy

Manifest có:
- Replay run ID `payment-recovery-01`.
- 2.400 logical operation IDs và checksum.
- Provider reference/idempotency key gốc.
- Schema version, tenant scope và original event time.
- Trạng thái ALREADY_DONE/UNKNOWN/SAFE_TO_REPLAY.
- Exclusion list và lý do.
- Rate limit 20 operations/phút cho batch đầu.
- Max in-flight 10 và một partition/aggregate không chạy song song nếu cần ordering.
- IC approver, payment SME, executor, observer và scribe.
- Stop conditions: duplicate capture, wrong payment/order link, provider 429 vượt budget, ledger mismatch, unknown không đối soát được.

Dry-run kiểm tra uniqueness của 2.400 IDs, sample payload, key retention, payment ledger, provider reference và consumer version. Không phát side effect trong dry-run.

### 13.4. Replay sample nhỏ

Đội chọn 100 trong 980 SAFE_TO_REPLAY làm sample:
- 98 operations được provider chấp nhận, local ledger ghi SUCCEEDED.
- 2 operations timeout; state chuyển UNKNOWN, không tạo key mới.
- Reconciliation xác nhận cả 2 đã được provider chấp nhận; ledger cập nhật SUCCEEDED.
- Không có duplicate capture; idempotency key gốc được giữ nguyên.

Sau khi sample đạt, IC duyệt phần còn lại 880 operations. Với rate 20 operations/phút, thời gian lý thuyết cho batch còn lại là 44 phút nếu provider/ledger ổn định; thực tế có thể lâu hơn do retry, hold và reconciliation.

### 13.5. Batch còn lại và kết quả

Trong 880 operations còn lại:
- 876 operations được provider chấp nhận và ledger ghi thành công.
- 4 operations timeout, chuyển UNKNOWN.
- Reconciliation theo cùng key/reference xác nhận cả 4 đã được provider chấp nhận; không gửi capture mới.

Kết quả replay-eligible:

```text
98 + 2 + 876 + 4 = 980
```

Tổng 2.400 operations:

| Nhóm ban đầu | Kết quả cuối | Số lượng |
| --- | --- | ---: |
| ALREADY_DONE | Giữ trạng thái đã xác minh | 1.100 |
| UNKNOWN ban đầu | 320 confirmed + 130 replay-eligible | 450 |
| SAFE_TO_REPLAY ban đầu | 850 replay-eligible | 850 |
| **Tổng logical operations** | **Đều có final outcome đã đối soát** | **2.400** |

Trong 980 replay-eligible, 974 được provider xác nhận ngay trong attempt response và 6 có response timeout nhưng được reconciliation xác nhận đã commit. Không phát sinh capture mới cho 1.100 operations đã hoàn tất trước đó; không tạo key mới cho 6 UNKNOWN.

### 13.6. Timeline giả định

| Giờ | Hành động | Bằng chứng/điều kiện |
| --- | --- | --- |
| 09:00 | Chụp manifest 2.400 operations | Snapshot, checksum và scope cố định |
| 09:05 | Dry-run và phân loại | 1.100 done, 450 unknown, 850 safe |
| 09:15 | Reconcile 450 unknown | 320 accepted, 130 not found |
| 09:25 | IC duyệt batch sample 100 | Idempotency và key retention đạt |
| 09:30 | Sample kết thúc | 98 response success, 2 unknown |
| 09:35 | Reconcile 2 unknown | Cả 2 đã accepted |
| 09:40 | IC duyệt batch 880 | Sample và gates đạt |
| 10:24 | Batch 880 hoàn tất theo rate dự kiến | 876 success response, 4 unknown |
| 10:35 | Reconcile 4 unknown | Cả 4 đã accepted |
| 10:45 | Đối chiếu ledger, provider và order | 2.400/2.400 final outcomes |
| 10:50 | IC xác nhận replay scope hoàn tất | Không còn unknown trong manifest |

Timeline giả định không phải SLA. Nếu provider reconciliation chậm, không được tự rút ngắn cửa sổ hoặc chuyển UNKNOWN thành FAILED để kịp thời gian.

### 13.7. Tác vụ bị gián đoạn: resume export riêng

Trong cùng incident, một export job xử lý 10.000 records bị worker restart. Checkpoint ghi last committed sequence = 7.499; output manifest xác nhận records 1–7.499 đã durable. Record 7.500 có attempt timeout sau khi ghi vào object store nhưng chưa cập nhật checkpoint.

Đội không resume ngay từ 7.500:
1. Giữ job ở UNKNOWN tại chunk 7.500.
2. Query object metadata/checksum và output ledger theo stable chunk key.
3. Xác nhận chunk 7.500 đã được ghi đầy đủ.
4. Commit checkpoint 7.500 bằng transaction/compare-and-set với fencing token mới.
5. Worker mới resume từ 7.501.
6. Worker cũ có token cũ bị từ chối nếu quay lại và cố ghi.
7. Kiểm tra record count/checksum và output manifest cuối.

Nếu chunk 7.500 chưa có output, worker xử lý lại cùng chunk key. Nếu output tồn tại nhưng checksum khác, quarantine và điều tra; không overwrite mù.

### 13.8. Quyết định và bài học

- **Replay completed** chỉ sau khi 2.400 operations trong manifest có final outcomes đã đối soát.
- UNKNOWN không được retry trước khi provider query.
- Idempotency key phải ổn định xuyên attempt/replay.
- Replay scope cần snapshot và checksum; selection không chạy lại bằng query động.
- Resume cần checkpoint durable, output verification và fencing.
- Side effect payment và object storage có reconciliation path riêng.
- Mọi operation ngoài manifest hoặc residual chưa rõ phải có owner; không được tuyên bố đã hoàn tất toàn bộ hệ thống chỉ dựa trên manifest.

## 14. Truy vấn và chỉ số minh họa

Các metric/table dưới đây là ví dụ giả định. Trước khi dùng cần xác minh semantics, units, cardinality, retention, audit coverage và chi phí truy vấn. Không chạy truy vấn nặng trên database đang suy giảm.

### 14.1. Replay manifest theo trạng thái

```sql
-- PostgreSQL-like pseudocode; bind :run_id and approved scope.
SELECT
    eligibility_status,
    COUNT(*) AS operations
FROM replay_manifest_items
WHERE replay_run_id = :run_id
GROUP BY eligibility_status
ORDER BY eligibility_status;
```

Manifest item phải là một row/logical operation trong run, có unique constraint thích hợp. Nếu một operation có nhiều effect, manifest cần phân biệt effect scope hoặc lưu child items riêng.

### 14.2. Tìm UNKNOWN chưa được đối soát

```sql
SELECT
    logical_operation_id,
    effect_name,
    idempotency_key,
    downstream_reference,
    last_attempt_at,
    replay_run_id
FROM operation_ledger
WHERE status = 'UNKNOWN'
  AND service_scope = :approved_scope
ORDER BY last_attempt_at
LIMIT :bounded_limit;
```

Query có scope/index và giới hạn. Không log/hiển thị key hoặc provider reference nhạy cảm cho người không có quyền.

### 14.3. Retry amplification

```promql
sum by (dependency, job_class) (
  rate(operation_attempts_total[5m])
)
/
clamp_min(
  sum by (dependency, job_class) (
    rate(logical_operations_started_total[5m])
  ),
  1e-6
)
```

Numerator và denominator phải cùng cohort, dependency và logical operation semantics. Attempts của một dependency không chia cho mọi jobs nếu chỉ một phần jobs gọi dependency đó.

### 14.4. UNKNOWN, duplicate và fencing

```promql
sum by (service, effect) (
  rate(operation_outcomes_total{outcome="unknown"}[5m])
)
```

```promql
sum by (service, effect) (
  rate(idempotency_duplicate_prevented_total[5m])
)
```

```promql
sum by (service, worker_pool) (
  rate(stale_fencing_token_rejected_total[5m])
)
```

Duplicate prevented tăng có thể cho thấy delivery lặp đang xảy ra; đó không phải lúc nào cũng là lỗi nếu idempotency hoạt động đúng, nhưng cần theo dõi nguồn phát sinh. Stale fencing rejection cho biết worker cũ cố ghi sau khi mất lease; kiểm tra mức độ và recovery path.

### 14.5. Checkpoint age và task progress

```promql
max by (job_type, worker_pool) (
  time() - task_checkpoint_timestamp_seconds
)
```

Metric timestamp cần được export đúng và không bị stale. Checkpoint cũ có thể do job không chạy, exporter mất hoặc task bị kẹt; đối chiếu worker heartbeat, lease và job state.

## 15. Mẫu runbook replay/retry/resume

Mẫu YAML chỉ phục vụ đào tạo, không phải cấu hình production:

```yaml
service: payment-processing
purpose: "TRAINING_ONLY"
operation_identity:
  logical_operation_id: "stable across retries and replay"
  idempotency_key: "stable per side effect and scope"
  attempt_id: "new for each execution"
  replay_run_id: "new for each approved replay"
preflight:
  manifest: "immutable snapshot with IDs and checksum"
  dry_run: "required"
  classify:
    - ALREADY_DONE
    - SAFE_TO_REPLAY
    - UNKNOWN
    - BLOCKED
    - EXPIRED
    - MANUAL_REVIEW
  reconcile_unknown: "required before retry"
execution:
  batch_size: "small approved sample"
  rate: "dependency-approved limit"
  max_in_flight: "service-specific"
  retry_budget: "bounded by attempts and elapsed time"
  backoff: "exponential with jitter; honor Retry-After"
  ordering: "preserve aggregate sequence where required"
resume:
  checkpoint: "durable and tied to input snapshot"
  lease: "time-bounded with heartbeat"
  fencing: "monotonic token enforced at write boundary"
  verify_output: "before advancing checkpoint"
safety:
  duplicate_effect: "hard stop and reconcile"
  wrong_tenant_or_scope: "hard stop"
  unknown_outcome: "hold, do not create new key"
  schema_mismatch: "quarantine"
  dependency_saturation: "pause or reduce rate"
approval:
  incident_commander: "local policy"
  business_owner: "required for high-impact side effects"
  executor: "named"
  observer: "independent for high-risk replay"
audit:
  manifest_checksum: "recorded"
  attempts_and_outcomes: "recorded"
  residual_owner: "required"
```

### 15.1. Mẫu replay manifest

```text
Replay run ID:
Service / environment / tenant scope:
Source topic/table / partition / time range:
Snapshot watermark / selection query version:
Selected logical operation IDs / checksum:
Schema and consumer version:
ALREADY_DONE / SAFE_TO_REPLAY / UNKNOWN / BLOCKED / EXPIRED:
Excluded IDs and reasons:
Idempotency key scope / downstream reference:
Ordering and partition contract:
Dry-run counts / sample evidence / risk:
Rate / concurrency / batch size / stop conditions:
Approver / executor / observer / scribe:
T_apply / T_effective / end time:
Final outcomes / reconciliation / residual owner:
```

### 15.2. Mẫu resume checkpoint

```text
Task ID / run ID / input snapshot version:
Last durable checkpoint / cursor / partition offset:
Last committed chunk / output reference / checksum:
Pending chunk / operation IDs / UNKNOWN effects:
Worker lease ID / lease expiry / fencing token:
Code version / schema version:
Resume eligibility / compatibility evidence:
New worker claim / new fencing token:
Reconciliation completed / output verified:
Resume cursor / T_apply / T_effective:
Final count / checksum / residual:
```

## 16. Truyền thông và handoff

### 16.1. Khi replay đang được kiểm soát

> Đội đang xử lý lại một tập operations đã được xác định và kiểm tra trước. Các operation đã hoàn tất được loại khỏi batch; những trường hợp chưa rõ kết quả đang được đối soát trước khi thử lại. Việc xử lý được giới hạn theo năng lực của hệ thống và đối tác để tránh tạo giao dịch trùng.

### 16.2. Khi phải HOLD do UNKNOWN

> Một số yêu cầu trước đó không nhận được phản hồi xác nhận, nên hiện chưa thể kết luận tác động đã xảy ra hay chưa. Đội đang đối chiếu mã tham chiếu và trạng thái từ hệ thống liên quan; các trường hợp này được giữ riêng trong lúc xác minh để tránh thực hiện lặp.

### 16.3. Khi resume tác vụ dài

> Tác vụ xử lý dữ liệu đã được tiếp tục từ điểm hoàn tất bền vững đã xác minh. Đội đang kiểm tra số lượng bản ghi, checksum và kết quả đầu ra trước khi xác nhận hoàn tất.

### 16.4. Khi batch hoàn tất nhưng còn residual

> Batch replay trong phạm vi đã phê duyệt đã có kết quả được đối soát. Một số operation ngoài phạm vi hoặc cần xử lý thủ công vẫn có owner và thời hạn riêng; việc hoàn tất batch không đồng nghĩa mọi tác vụ liên quan của dịch vụ đã được đóng.

Không công bố operation IDs, payment references, idempotency keys, tenant identifiers hoặc payload nhạy cảm ra kênh không được phép.

## 17. Postmortem không đổ lỗi và game day

### 17.1. Câu hỏi hồi cứu

- Vì sao message được giao lại và worker không biết side effect đã commit?
- ACK, transaction và checkpoint có cùng boundary hay không?
- Idempotency key có ổn định xuyên retry/replay và còn hiệu lực ở downstream?
- Operation ledger có thể tra cứu UNKNOWN không?
- Replay selection có manifest snapshot/checksum và exclusion reasons không?
- Consumer mới có tương thích schema/event version lịch sử?
- Replay có phá ordering hoặc chạy side effect ngoài ý muốn?
- Worker cũ có thể ghi sau khi lease hết hạn không?
- Retry lồng nhau có khuếch đại attempts?
- DLQ có owner, retention và redrive policy?
- Compensation có bị nhầm với replay?
- Có residual UNKNOWN/EXPIRED/BLOCKED không owner?
- Alert có phân biệt attempts, logical outcomes, duplicate prevented, unknown và stale checkpoint?

Không kết luận đơn giản “worker crash gây duplicate”. Hãy xác định vì sao transaction boundary, operation identity, idempotency, fencing hoặc reconciliation chưa bảo vệ được hệ thống. Mục tiêu là cải thiện thiết kế và quy trình để lỗi tương tự không tạo cùng hậu quả.

### 17.2. Hành động cải tiến có thể kiểm định

| Phát hiện | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Timeout sau provider commit gây UNKNOWN | Operation ledger + reconciliation API/reference | Fault test timeout-after-commit, không duplicate |
| Retry tạo key mới | Stable idempotency key theo effect/scope | Retry cùng operation nhiều lần, một side effect |
| Replay query động | Manifest snapshot, checksum, exclusions | Chạy dry-run lặp lại, cùng tập IDs |
| Checkpoint advance quá sớm | Atomic checkpoint/output hoặc idempotent chunk ledger | Crash trước/sau commit và resume |
| Worker cũ tiếp tục ghi | Lease + fencing token ở write boundary | Pause worker cũ, claim mới, stale write bị từ chối |
| Poison message retry vô hạn | Bounded attempts và quarantine | Replay fixture lỗi, DLQ đúng |
| Schema lịch sử không tương thích | Contract tests/version adapters | Replay nhiều schema versions trong staging |
| Replay phá ordering | Aggregate sequence/version guard | Inject out-of-order events |
| Retry lồng nhau | Retry owner/budget và deadline propagation | Fault injection, đo attempts/logical operation |
| Compensation bị replay lại | Saga ledger và compensation ID riêng | Replay operation sau refund/revoke, không lặp effect |

### 17.3. Game day replay và resume an toàn

Trong sandbox/staging hoặc phạm vi được phê duyệt:

1. Tạo tập event có trạng thái ALREADY_DONE, SAFE, UNKNOWN, BLOCKED và poison.
2. Mô phỏng provider commit nhưng response timeout.
3. Yêu cầu đội tạo manifest snapshot, dry-run và checksum.
4. Replay sample nhỏ; kiểm tra idempotency key không đổi và attempt ID thay đổi.
5. Tạo một duplicate delivery; xác nhận duplicate được ngăn và audit tăng.
6. Dừng worker giữa side effect và checkpoint; buộc đội phân loại UNKNOWN.
7. Làm lease hết hạn, khởi động worker mới với fencing token tăng; worker cũ thử ghi phải bị từ chối.
8. Thay đổi schema version và redrive poison sau khi sửa consumer.
9. Tạo provider 429 và nested retries; đội phải giảm rate, tôn trọng Retry-After và budget.
10. Mô phỏng compensation đã hoàn tất rồi replay operation gốc; đội phải nhận diện nguy cơ lặp side effect.
11. Reconcile ledger/provider/output, ghi residual và postmortem.

Không replay payment thật, gửi webhook thật hoặc tạo tác động khách hàng production trong game day nếu chưa có authorization, scope, stop conditions và rollback được duyệt.

## 18. Checklist trực on-call

- [ ] Xác định rõ thao tác là retry, replay, redrive, resume hay compensation.
- [ ] Mục tiêu nghiệp vụ và phạm vi operation được IC ghi rõ.
- [ ] Stable logical operation ID, event ID và idempotency key được xác minh.
- [ ] Attempt ID và replay run ID được tạo riêng, không thay operation identity.
- [ ] Manifest có snapshot/watermark, IDs, checksum, included/excluded counts và owner.
- [ ] Dry-run không gọi side effect và có sample evidence.
- [ ] ALREADY_DONE được skip; UNKNOWN được giữ riêng; BLOCKED/EXPIRED có disposition.
- [ ] Provider/downstream idempotency retention còn hiệu lực hoặc có reconciliation.
- [ ] Operation ledger và business state nhất quán.
- [ ] Schema/consumer compatibility và ordering/partition contract đạt.
- [ ] Checkpoint gắn với input snapshot, output durable và code/schema version.
- [ ] Lease/fencing token ngăn worker cũ ghi sau resume.
- [ ] Retry policy phân loại lỗi, có max attempts, deadline, budget và jitter.
- [ ] Retry-After, circuit breaker và backpressure được tôn trọng.
- [ ] Không retry lồng nhau ngoài budget đã thống nhất.
- [ ] DLQ/poison có root cause, owner và batch redrive được duyệt.
- [ ] Compensation được coi là operation riêng, không tự replay cùng operation gốc.
- [ ] Batch đầu nhỏ, rate/concurrency có giới hạn và có stop conditions.
- [ ] Theo dõi logical outcomes, attempts, unknown, duplicate, dependency và user SLI.
- [ ] Mọi UNKNOWN được reconcile hoặc handoff owner; không biến thành success/failure giả.
- [ ] Final outcomes có audit và IC xác nhận đúng phạm vi.
- [ ] Residual, ETA, owner và re-escalation được truyền đạt rõ.

## 19. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Timeout sau capture.** Payment provider timeout nhưng có thể đã capture. Có nên retry bằng idempotency key mới?

**Gợi ý:** Không. Giữ UNKNOWN, tra provider/ledger bằng operation reference hoặc key gốc. Key mới có thể tạo capture thứ hai.

**Bài 2 – At-least-once.** Broker giao cùng message ba lần. Consumer phải bảo đảm điều gì?

**Gợi ý:** Cùng logical operation ID và side-effect key; duplicate delivery không tạo duplicate business effect. Attempt IDs khác nhau và audit đầy đủ.

**Bài 3 – Replay selection.** Một query chọn “mọi event lỗi trong 7 ngày” được chạy hai lần. Vì sao tập replay có thể khác?

**Gợi ý:** Dữ liệu thay đổi giữa hai lần query; event mới đến, status được sửa hoặc retry đã thành công. Cần snapshot/watermark và immutable manifest.

**Bài 4 – Checkpoint trước output.** Worker ghi cursor 500 rồi crash trước khi lưu output record 500. Resume từ 501 có an toàn?

**Gợi ý:** Không. Record 500 bị bỏ sót. Checkpoint chỉ tiến sau durable output hoặc có cách phục hồi idempotent.

**Bài 5 – Output trước checkpoint.** Worker gửi webhook thành công rồi crash trước khi ghi checkpoint. Cách resume?

**Gợi ý:** Dùng cùng idempotency key và query/reconcile downstream trước khi gửi lại. Không tạo operation key mới.

**Bài 6 – Lease hết hạn.** Worker cũ pause lâu, worker mới claim job và resume. Làm sao ngăn worker cũ ghi sau khi tỉnh lại?

**Gợi ý:** Monotonic fencing token được kiểm tra ở write boundary; lease timeout đơn thuần chưa đủ.

**Bài 7 – Retry lồng nhau.** Client, gateway và worker mỗi lớp retry tối đa 3 lần. Số downstream attempts có thể lên tới bao nhiêu?

**Gợi ý:** Trong mô hình xấu nhất 3 × 3 × 3 = **27 attempts** cho một logical operation. Cần retry owner/budget và deadline xuyên lớp.

**Bài 8 – HTTP 429.** Provider trả Retry-After 60 giây. Worker có nên retry sau 5 giây vì batch đang chậm?

**Gợi ý:** Không. Tuân Retry-After/contract, giảm concurrency và bảo vệ quota. Retry sớm sẽ làm throttling nặng hơn.

**Bài 9 – Permanent error.** Message luôn lỗi parse vì schema version không hỗ trợ. Có nên retry mỗi phút?

**Gợi ý:** Không. Quarantine/DLQ, sửa consumer hoặc version adapter, contract test rồi redrive batch nhỏ.

**Bài 10 – UNKNOWN không tra được.** Provider không có API query, callback chưa tới và local ledger không đủ bằng chứng. Hành động?

**Gợi ý:** Giữ UNKNOWN, tìm reconciliation path chính thức/settlement report hoặc manual review. Không đoán rồi retry.

**Bài 11 – Replay projection.** Event replay để rebuild read model nhưng handler còn gửi email. Nguy cơ?

**Gợi ý:** Replay sẽ gửi email lặp. Tách projection consumer khỏi side-effect handler hoặc dùng replay mode có guardrail và kiểm tra.

**Bài 12 – Event cũ.** Version 12 được replay sau version 13. Làm sao tránh ghi đè state?

**Gợi ý:** Aggregate version/sequence guard, ordering contract và stale-event disposition; không chỉ dựa timestamp.

**Bài 13 – DLQ redrive.** Một poison payload đã được sửa parser nhưng 10.000 message cùng schema đang nằm DLQ. Có nên redrive tất cả ngay?

**Gợi ý:** Không. Test fixture, manifest snapshot, sample batch, rate limit và kiểm tra duplicate/side effects trước khi mở rộng.

**Bài 14 – Idempotency retention.** Provider giữ key 24 giờ, DLQ có thể redrive sau 7 ngày. Có thể mặc định cùng key vẫn ngăn duplicate?

**Gợi ý:** Không. Cần local ledger/provider reference/reconciliation hoặc manual review; downstream key có thể đã hết retention.

**Bài 15 – Compensation.** Payment đã capture rồi refund. Replay event capture cũ có an toàn?

**Gợi ý:** Không. Đọc saga/compensation state; capture replay có thể thu tiền lại. Compensation là operation riêng, liên kết causation.

**Bài 16 – Manifest count.** Manifest có 2.400 operations: 1.100 ALREADY_DONE, 450 UNKNOWN, 850 SAFE. Sau reconcile, 320 UNKNOWN accepted và 130 NOT_FOUND. Số eligible để replay là bao nhiêu?

**Gợi ý:** 850 + 130 = **980 operations**. 1.100 và 320 được giữ là đã hoàn tất; không replay.

**Bài 17 – Batch sample.** Trong 100 operations replay, 98 success response và 2 timeout. Có thể kết luận 98 thành công, 2 thất bại?

**Gợi ý:** 98 đã có response success nếu durable ledger xác nhận; 2 là UNKNOWN cho đến reconciliation. Timeout không đồng nghĩa failure.

**Bài 18 – Resume checksum.** Checkpoint báo chunk 7.500 đã hoàn tất nhưng output checksum không khớp. Có nên resume từ 7.501?

**Gợi ý:** Không. Quarantine chunk/job, đối chiếu input/output và ledger; không bỏ qua sai lệch checksum.

**Bài 19 – Duplicate prevented tăng.** Metric duplicate-prevented tăng trong replay. Có phải replay đã tạo duplicate side effect?

**Gợi ý:** Không nhất thiết. Nó có thể cho thấy duplicate delivery được idempotency ngăn. Điều tra nguồn lặp, kiểm tra downstream effects và ledger.

**Bài 20 – Tác vụ hoàn tất.** Batch replay hoàn tất nhưng 12 operations UNKNOWN chưa có provider reconciliation. Có thể báo incident scope hoàn tất?

**Gợi ý:** Không. Ghi batch execution completed nhưng business outcome vẫn chưa reconciled; giữ owner, deadline và re-escalation.

**Bài 21 – Rate/concurrency.** Replay batch làm DB pool wait và provider 429 vượt gate. Quyết định?

**Gợi ý:** STOP/HOLD, giảm rate/concurrency hoặc pause dependency lane; không tiếp tục chỉ vì batch đang chạy.

**Bài 22 – Event ID và operation ID.** Một event tạo hai side effects hợp lệ: reserve inventory và send notification. Có nên dùng cùng một idempotency key cho cả hai?

**Gợi ý:** Key phải phân biệt operation/effect/scope, ví dụ reserve và notification có key riêng nhưng cùng logical operation/causation. Dùng một key có thể khiến một effect bị bỏ nhầm.

**Bài 23 – Fencing.** Worker cũ có token 41; worker mới nhận token 42. Worker cũ cố commit checkpoint với token 41. Kết quả đúng?

**Gợi ý:** Write bị từ chối tại storage/write boundary vì token cũ hơn token hiện hành. Ghi audit và reconcile phần side effect trước đó nếu có.

**Bài 24 – Viết thông báo.** Hãy viết một thông báo ngắn khi một số operation timeout và đội đang đối soát trước retry.

**Gợi ý:** “Một số yêu cầu trước đó chưa nhận được phản hồi xác nhận nên hiện chưa thể kết luận tác động đã xảy ra hay chưa. Đội đang đối chiếu mã tham chiếu với hệ thống liên quan; các trường hợp này được giữ riêng trong lúc xác minh để tránh thực hiện lặp.”

---

**Ghi nhớ:** **Xử lý replay, retry và tác vụ bị gián đoạn theo nguyên tắc an toàn** bắt đầu từ identity và trạng thái thật của logical operation. Replay cần manifest bất biến và dry-run; retry cần phân loại lỗi, budget, deadline và backoff; resume cần checkpoint durable, lease và fencing; UNKNOWN cần reconciliation; redrive cần root cause và owner; compensation cần business approval riêng. Giữ stable idempotency key xuyên các attempts, bảo vệ ordering và giới hạn rate/concurrency. Incident Commander chỉ xác nhận các outcome có bằng chứng, ghi rõ residual và bàn giao theo owner/deadline để tránh biến một lần phục hồi thành side effect trùng hoặc incident mới.

