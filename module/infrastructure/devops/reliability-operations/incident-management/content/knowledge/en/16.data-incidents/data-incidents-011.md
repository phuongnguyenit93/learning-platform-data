# Kiểm soát replay, xử lý trùng và tác động nghiệp vụ khi chạy bù

Replay (phát lại) và reprocessing (xử lý lại) thường cần thiết sau outage, restore, consumer lỗi, thay đổi schema hoặc khi batch bị dừng giữa chừng. Nhưng chạy lại một message không đơn giản là “thử lần nữa”: lần đầu có thể đã commit nhưng response bị mất; event có thể đã tạo payment, gửi email hoặc phát lệnh giao hàng; consumer có thể xử lý xong nhưng chết trước khi lưu checkpoint. Replay thiếu kiểm soát có thể tạo **đơn hàng, khoản thu, shipment hoặc thông báo trùng**, đảo thứ tự trạng thái, ghi đè dữ liệu mới và gây tác động dây chuyền tới khách hàng hoặc đối tác.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Nội dung giúp đội ứng cứu xác định replay có cần thiết không, phân biệt retry với replay và rebuild, hiểu delivery semantics, thiết kế idempotency/deduplication, bảo toàn ordering và version, giới hạn phạm vi chạy bù, dự đoán side effects, điều phối phê duyệt, quan sát tiến độ, đối soát kết quả, truyền thông và cải tiến runbook.

> **Nguyên tắc:** Trước khi replay, hãy trả lời **lần xử lý trước đã làm gì, side effect nào đã xảy ra, nguồn chuẩn nào đang giữ trạng thái đúng và cùng một ý định nghiệp vụ sẽ được nhận diện ra sao**. Replay chỉ an toàn khi có phạm vi rõ, điều kiện idempotency/version phù hợp, giới hạn tải, điểm dừng, audit và cách chứng minh kết quả sau chạy.

Các event, ID, số liệu, SQL và trạng thái trong bài là ví dụ đào tạo. Không có lệnh replay, retry, publish, update hay repair nào được ủy quyền sẵn. Mọi thao tác trên dữ liệu hoặc hệ thống bên ngoài cần owner và approver theo policy, dry-run, kế hoạch dừng, audit và đối soát hậu kiểm.

## 1. Phân biệt retry, replay, reprocess và rebuild

| Hành động | Ý nghĩa | Ví dụ | Rủi ro chính |
|---|---|---|---|
| **Retry** | Thử lại cùng một thao tác vừa thất bại hoặc có kết quả chưa rõ | Client gửi lại request sau timeout | Lần đầu có thể đã commit; tạo duplicate |
| **Replay** | Phát lại một message/event/record đã từng nằm trong luồng xử lý | Đưa event từ archive/DLQ trở lại consumer | Side effect lặp, sai thứ tự |
| **Reprocess** | Chạy lại logic trên một tập dữ liệu với code/config mới hoặc đã sửa | Recompute projection sau bug transform | Logic mới có thể thay đổi semantics |
| **Backfill** | Xử lý dữ liệu lịch sử chưa được xử lý hoặc cần bổ sung | Điền field mới cho bản ghi cũ | Ghi đè cập nhật mới, tải DB |
| **Rebuild** | Dựng lại projection/index/cache từ source of truth | Tạo lại search index | Có thể thiếu cutoff hoặc tạo lại side effects nếu consumer thiết kế sai |
| **Compensation/reversal** | Tạo hành động nghiệp vụ bù cho side effect đã xảy ra | Hoàn tiền một charge trùng | Không giống rollback kỹ thuật; cần quyết định nghiệp vụ |

Retry thường nhắm một request; replay nhắm một sự kiện/tập sự kiện; reprocess có thể chạy lại logic; rebuild tái tạo read model; compensation xử lý hậu quả đã xảy ra. Không dùng các từ này thay thế nhau trong incident record vì mỗi loại cần cổng kiểm soát khác nhau.

## 2. Delivery semantics: vì sao message có thể được xử lý hơn một lần?

### 2.1. At-most-once, at-least-once và effectively-once

| Semantics | Đảm bảo | Đánh đổi |
|---|---|---|
| **At-most-once** | Message được giao/áp dụng tối đa một lần theo cơ chế | Có thể mất message khi lỗi xảy ra trước khi xử lý |
| **At-least-once** | Hệ thống tiếp tục giao lại cho tới khi đạt điều kiện ACK | Có thể nhận trùng; consumer cần idempotency |
| **Exactly-once trong phạm vi hẹp** | Một protocol/transaction boundary đảm bảo hiệu ứng một lần trong phạm vi được định nghĩa | Không tự mở rộng qua DB, broker, payment provider và email |
| **Effectively-once business outcome** | Thiết kế idempotency/deduplication làm nhiều lần giao nhận có cùng một kết quả nghiệp vụ | Phụ thuộc key, retention, atomicity, ordering và side effects |

Một broker có thể đảm bảo một lần xử lý trong phạm vi transaction của broker, nhưng điều đó **không tự bảo đảm** một payment provider chỉ capture một lần hoặc email chỉ gửi một lần. Phải xác định ranh giới của bảo đảm.

### 2.2. Commit xong nhưng ACK/checkpoint chưa kịp lưu

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Event E-101
    C->>D: Apply order update
    D-->>C: Commit success
    Note over C: Process crashes before ACK/checkpoint
    B->>C: Redeliver E-101
    C->>D: Apply again
```

Nếu lần áp dụng đầu đã commit nhưng consumer chết trước ACK, broker có thể giao lại. Không có dedupe/idempotency phù hợp, lần hai có thể tạo duplicate hoặc ghi đè trạng thái. Nếu ACK trước khi commit, ngược lại có thể mất event khi process chết. Thứ tự **business effect, durable record và acknowledgment** phải được thiết kế rõ.

### 2.3. Xác định điểm xác nhận

Trong mỗi pipeline, ghi rõ: khi nào message được coi là nhận; khi nào business transaction bắt đầu; khi nào DB commit; khi nào external side effect hoàn tất; khi nào outbox/offset/checkpoint được lưu; khi nào broker nhận ACK; điều gì xảy ra nếu process chết giữa hai bước.

Một dashboard “consumer lag = 0” không trả lời message đã được áp đúng hay có bị skip. Một DLQ rỗng cũng không chứng minh không có event bị drop.

## 3. Idempotency: cùng ý định, nhiều lần xử lý, một kết quả nghiệp vụ

### 3.1. Định nghĩa và ví dụ

Một thao tác idempotent có thể được thực hiện lặp lại mà trạng thái cuối cùng tương đương với việc thực hiện một lần, trong phạm vi được định nghĩa. Với nghiệp vụ, điều quan trọng là **cùng một ý định** phải được nhận diện nhất quán, dù request/event có thể được gửi nhiều lần.

Ví dụ: tạo payment intent với key pay-intent-7f2 được gửi lại 3 lần; hệ thống trả cùng kết quả intent thay vì tạo 3 khoản thu. Key này không được dùng lại cho một ý định khác.

### 3.2. Thiết kế idempotency key

Một key tốt cần xác định identity (ý định nghiệp vụ); scope (tenant, client, operation, resource hoặc merchant); stability (không đổi giữa các retry); uniqueness (không đụng ý định khác trong scope); retention (lâu hơn cửa sổ retry/replay/recovery); payload binding (phát hiện cùng key nhưng payload khác); result storage (lưu trạng thái và kết quả đủ để trả lại); concurrency (hai request đồng thời cùng key không tạo hai effect).

Không lấy timestamp ngẫu nhiên hoặc message delivery attempt làm business identity. Một event có thể có event ID khác với idempotency key của thao tác nghiệp vụ bên ngoài.

### 3.3. Key phải gắn với payload/semantics

Nếu cùng idempotency key nhưng payload khác, hệ thống nên phát hiện conflict theo contract thay vì im lặng trả kết quả cũ hoặc chạy payload mới. Có thể lưu payload digest/canonical form, operation type, scope và trạng thái kết quả. Việc canonicalize phải ổn định về decimal, timezone, null và field order.

### 3.4. Retention của dedupe record

Nếu dedupe record bị xóa sau 24 giờ nhưng archive có thể replay event sau 7 ngày, replay có thể tạo lại side effect. Retention cần tính tới client retry window; broker retention; DLQ retention; backup/PITR recovery window; disaster recovery/replay horizon; external provider idempotency window; thời gian giải quyết incident và audit.

Nếu không thể giữ dedupe vô hạn, cần một **business ledger/unique constraint** hoặc quy trình kiểm tra nguồn chuẩn trước replay cũ.

## 4. Dedupe ledger và transaction boundary

### 4.1. Lưu dấu vết xử lý bền vững

Một dedupe ledger có thể lưu:

| Trường | Mục đích |
|---|---|
| consumer_name | Phạm vi consumer |
| event_id | Identity của event |
| business_key | Entity/ý định nghiệp vụ |
| payload_digest | Phát hiện cùng ID nhưng payload khác |
| status | Received, applied, failed, quarantined |
| result_reference | Kết quả/transaction đã tạo |
| entity_version | Version sau khi áp dụng |
| first_seen_at | Lần đầu quan sát |
| last_attempt_at | Lần thử gần nhất |
| attempt_count | Số lần delivery/processing |
| source_partition_offset | Vị trí nguồn |
| trace_id | Liên kết telemetry |

Không nhất thiết phải có bảng đúng tên như vậy; có thể dùng unique constraint, inbox table, outbox, event store hoặc provider idempotency API.

### 4.2. Atomicity giữa dedupe và business update

Nếu lưu dedupe marker trước business update nhưng process chết, event có thể bị coi là đã xử lý dù nghiệp vụ chưa commit. Nếu cập nhật business trước marker và chết giữa chừng, event có thể được áp lại. Khi cùng database hỗ trợ, một transaction có thể ghi **inbox/dedupe marker và business effect** nguyên tử.

Khi side effect nằm ngoài DB (payment, email, shipping), không có một transaction ACID chung tự động. Dùng outbox/saga, provider idempotency, trạng thái pending/confirmed và reconciliation. Không tuyên bố “exactly once end-to-end” nếu chỉ một bước có transaction.

### 4.3. Unique constraint là một lớp bảo vệ

Unique constraint trên business key có thể ngăn duplicate record, nhưng cần xem identity có đúng không; có nhiều attempt hợp lệ cho cùng intent không; soft-delete/historical rows có cần partial uniqueness không; retry nên trả kết quả cũ hay lỗi conflict; duplicate side effect ngoài DB đã xảy ra chưa.

Constraint có thể từ chối duplicate row nhưng không tự hoàn tiền khoản charge trùng ở provider.

## 5. Ordering, version và stale event

### 5.1. Vì sao đúng event nhưng sai thứ tự vẫn gây sai?

Giả sử order có các trạng thái CREATED, PAID, SHIPPED, DELIVERED. Nếu replay PAID sau SHIPPED, một consumer ngây thơ có thể đưa order lùi trạng thái. Event ID không trùng nhưng business state sai.

### 5.2. Cơ chế bảo vệ ordering

- **Partition key:** các event của cùng aggregate đi vào cùng partition khi contract yêu cầu thứ tự.
- **Sequence/version:** mỗi aggregate có version tăng theo thứ tự.
- **Optimistic concurrency:** chỉ áp event nếu version hiện tại bằng version mong đợi.
- **Monotonic state transition:** từ chối chuyển trạng thái ngược nếu không có compensation hợp lệ.
- **Causal dependency:** event chỉ áp khi prerequisite đã có.
- **Quarantine:** event đến sai thứ tự được giữ lại để xử lý sau, không bỏ qua.

Ordering broker không bảo đảm ordering giữa nhiều topic, partition hoặc hệ thống ngoài. Cần kiểm tra semantics ở consumer.

### 5.3. Version guard minh họa

Giả sử entity hiện ở version 12, event yêu cầu version 13 và mang expected_previous_version=12. Nếu entity đã ở version 14, event cũ không được ghi đè; nó cần được đánh dấu stale/duplicate hoặc điều tra theo contract.

Không dùng timestamp đơn thuần làm version nếu clock có thể lệch. Không ép event version 13 vào version 14 chỉ vì muốn giảm DLQ.

## 6. Phân loại replay theo phạm vi và mục đích

| Loại replay | Mục tiêu | Cổng kiểm soát |
|---|---|---|
| **Single-message retry** | Thử lại một event lỗi tạm thời | Kiểm tra first attempt, idempotency, retry budget |
| **DLQ replay** | Khôi phục event đã quarantine/dead-letter | Phân loại error, schema, dependency và ordering |
| **Time-window replay** | Phát lại event trong một khoảng | Chốt cutoff, partition, duplicate guard và event scope |
| **Full topic replay** | Dựng lại consumer/sink từ đầu | Consumer side-effect-free hoặc idempotent; checkpoint mới |
| **Historical reprocessing** | Chạy logic mới trên dữ liệu cũ | Version hóa logic, dry-run, output comparison |
| **Backfill** | Điền dữ liệu lịch sử còn thiếu | Version guard, concurrency limit, checkpoint |
| **Compensation batch** | Sửa hậu quả nghiệp vụ của effect đã xảy ra | Business approval, allowlist và audit riêng |

Replay càng rộng thì blast radius càng lớn. Chỉ replay tập cần thiết, với **event IDs, partition/offset, time window, tenant, schema version và lý do** được ghi rõ.

## 7. Kiểm tra trước replay: điều gì đã xảy ra ở lần đầu?

### 7.1. Điều tra first attempt

Trước khi đưa message vào lại luồng, thu thập event ID, business key, idempotency key; payload/schema version và digest; partition/offset, sequence, timestamp; consumer version, code/config/feature flag; trace ID, attempt count và error class; DB transaction ID, commit status, row version; dedupe/inbox/outbox marker; provider/partner reference và side effect status; DLQ reason, retry history và manual intervention.

Cần phân biệt **thất bại trước commit**, **commit thành công nhưng ACK mất**, **commit một phần**, **side effect ngoài DB thành công nhưng local state chưa cập nhật**, và **event đã xử lý nhưng projection bị hỏng**.

### 7.2. Bảng quyết định first attempt

| Trạng thái | Replay có thể phù hợp? | Cần kiểm tra |
|---|---|---|
| Confirmed failed before any effect | Có, nếu nguyên nhân đã sửa | Dependency/code/schema và retry budget |
| DB committed, consumer ACK mất | Chỉ khi idempotency/dedupe đảm bảo | Transaction/row version và inbox marker |
| External provider accepted, DB state unknown | Không replay charge trực tiếp | Provider reference/status và reconciliation |
| Partial side effects | Cần saga/compensation hoặc tiếp tục từ checkpoint | Step state, ordering và owner |
| Payload invalid/schema incompatible | Chưa replay trước khi sửa decoder/contract | Schema version, mapping, consumer compatibility |
| Stale/out-of-order event | Có thể quarantine/resequence theo policy | Aggregate version và prerequisite |
| Unknown | Giữ nguyên trạng thái và điều tra | Thiếu audit/telemetry/ledger nào |

Nếu trạng thái chưa biết, **unknown không có nghĩa failed**. Không tự động đẩy lại toàn bộ DLQ chỉ vì consumer đã online.

## 8. Dry-run và canary trước khi chạy bù rộng

### 8.1. Dry-run phải cho thấy điều gì?

Một dry-run tốt nên báo số event/record đủ điều kiện; số duplicate đã xử lý trước đây; số event stale/out-of-order; số payload/schema không tương thích; số business key bị conflict; số external side effects có thể kích hoạt; các bảng/partition/tenant sẽ thay đổi; ước lượng writes, locks, I/O, queue và thời gian; danh sách quarantine và lý do; hash/manifest của input set để bảo đảm tập chạy thật không âm thầm thay đổi.

Dry-run phải dùng cùng logic eligibility/ordering/idempotency với execution, nhưng không phát side effect. Nếu chỉ chạy SELECT kiểm tra cú pháp, đó chưa phải dry-run replay.

### 8.2. Canary

Sau dry-run và phê duyệt:

1. Chọn một tập nhỏ có đại diện nhưng hậu quả giới hạn;
2. Chỉ định tenant/partition/key range rõ;
3. Chạy theo concurrency thấp;
4. Theo dõi dedupe hit, conflict, duplicate, latency, DB load và downstream;
5. Đối chiếu kết quả với expected outcome;
6. Dừng nếu vượt stop condition;
7. Chỉ mở rộng khi owner xác nhận.

Canary không nên chọn các giao dịch có rủi ro cao nhất chỉ để “thử cho biết”. Dùng dữ liệu/tenant đã được phép và có phương án khôi phục.

### 8.3. Giới hạn tốc độ và backpressure

Replay có thể cạnh tranh CPU, I/O, locks, connection pool, WAL, broker partitions và external API quota với traffic live. Cần concurrency limit theo consumer và downstream; batch size và pause interval; rate limit/token bucket; retry với exponential backoff và jitter; circuit breaker; admission control ưu tiên traffic live; quota và provider rate limits; theo dõi queue age, DB wait, storage latency và error budget.

Không tăng concurrency chỉ để lag giảm nhanh nếu làm checkout hoặc thanh toán suy giảm.

## 9. Tác động nghiệp vụ khi replay

### 9.1. Bảng side effects

| Event/operation | Side effect có thể lặp | Rủi ro | Biện pháp kiểm soát |
|---|---|---|---|
| OrderCreated | Tạo đơn, gửi email, giữ tồn kho | Duplicate order/reservation/notification | Unique business key, inbox, outbox và state check |
| PaymentRequested | Capture/authorize tiền | Charge trùng | Provider idempotency/reference reconciliation |
| ShipmentRequested | Tạo lệnh giao hàng | Hai shipment cho một order | Shipment key, provider status, compensation |
| PasswordResetRequested | Gửi email/SMS | Spam hoặc link cũ | Notification dedupe, expiry, suppress policy |
| AccessGranted | Cấp quyền | Quyền vượt hạn hoặc khôi phục quyền đã revoke | Policy version, revocation check, audit |
| InventoryReserved | Trừ available stock | Reservation trùng, tồn kho âm | Reservation ID, atomic constraint, ledger |
| InvoiceIssued | Phát hành hóa đơn | Số hóa đơn trùng, sai nghĩa vụ | Fiscal identity/sequence, approval và reconciliation |
| WebhookDelivered | Gọi đối tác | Partner thực hiện action lần nữa | Delivery ID, partner idempotency và receipt |

### 9.2. Tác động không chỉ nằm trong database

Replay có thể gửi email lần hai, gửi SMS sai nội dung, capture tiền trùng, tạo shipment trùng, cấp lại quyền đã thu hồi, phát webhook gây side effect, ghi đè search index hoặc làm báo cáo thay đổi. Một DB transaction rollback không thể tự undo các side effect này.

### 9.3. Compensation không phải replay ngược

- **Reversal:** đảo giao dịch theo nghiệp vụ, ví dụ void/refund theo trạng thái provider.
- **Compensation:** tạo hành động mới để bù cho một bước đã hoàn tất, ví dụ hủy reservation.
- **Rollback:** hoàn tác transaction/schema trong phạm vi hỗ trợ.
- **Replay:** thực hiện lại event/logic.

Không dùng compensation khi chưa biết side effect ban đầu có xảy ra; có thể tạo tác động ngược hai lần. Cần owner nghiệp vụ và đối tác xác nhận.

## 10. Saga và quy trình nhiều bước

### 10.1. Trạng thái của từng bước

Một quy trình tạo đơn có thể tạo order, reserve inventory, authorize payment, tạo shipment và gửi notification. Nếu process chết sau bước 3, replay toàn bộ event từ bước 1 có thể tạo order hoặc reservation trùng. Cần một saga/process state lưu saga/transaction ID; step ID và sequence; status pending/started/succeeded/failed/compensated; idempotency key của từng step; external reference; retry count và next action; compensation state; deadline/expiry; owner khi cần can thiệp thủ công.

### 10.2. Tiếp tục từ checkpoint đã xác minh

Replay nên tiếp tục từ bước chưa hoàn thành **sau khi xác minh** bước trước đã hoàn tất hoặc được bù. Không giả định checkpoint được lưu đồng thời với side effect bên ngoài. Một payment provider có thể đã authorize nhưng callback bị mất; cần query/reconcile provider trước khi gọi authorize lần nữa.

### 10.3. State machine không được đi lùi

Nếu order đã SHIPPED, replay event PAYMENT_AUTHORIZED không được đưa aggregate trở lại PAID theo một update đơn giản. Consumer cần validate transition, version và prerequisite. Event cũ có thể vẫn cần được ghi nhận là duplicate/late nhưng không được áp làm state mới.

## 11. PostgreSQL: quan sát trạng thái replay và dedupe bằng SQL đọc

Các ví dụ chỉ để đọc dữ liệu trong môi trường được cấp quyền. Tên bảng/cột giả định; query cần scope, index và giới hạn phù hợp. Không dùng các câu lệnh này để tự sửa hoặc xóa dữ liệu.

### 11.1. Thống kê inbox/dedupe theo trạng thái

```sql
SELECT
    consumer_name,
    status,
    COUNT(*) AS event_count,
    MIN(first_seen_at) AS oldest_seen,
    MAX(last_attempt_at) AS latest_attempt
FROM consumer_inbox
WHERE first_seen_at >= :window_start
  AND first_seen_at < :window_end
GROUP BY consumer_name, status
ORDER BY consumer_name, status;
```

Bảng inbox là ví dụ; nếu hệ thống dùng broker-native offset hoặc event store, lấy số liệu từ nguồn tương ứng. Không kết luận dedupe đầy đủ nếu retention đã xóa marker cũ.

### 11.2. Phát hiện event ID trùng trong tập đã nạp

```sql
SELECT
    consumer_name,
    event_id,
    COUNT(*) AS copies
FROM replay_audit_snapshot
GROUP BY consumer_name, event_id
HAVING COUNT(*) > 1
ORDER BY copies DESC
LIMIT 100;
```

Nhiều delivery attempts có thể hợp lệ trong audit; cần phân biệt **delivery record** với **business effect**. Duplicate event ID không tự chứng minh duplicate payment/order.

### 11.3. Tìm cùng idempotency key nhưng payload khác

```sql
SELECT
    tenant_id,
    idempotency_key,
    COUNT(DISTINCT payload_digest) AS digest_versions
FROM idempotency_snapshot
GROUP BY tenant_id, idempotency_key
HAVING COUNT(DISTINCT payload_digest) > 1
ORDER BY digest_versions DESC
LIMIT 100;
```

Payload digest cần cùng canonicalization. Một key có nhiều digest có thể là conflict, schema migration hoặc cách hash đã thay đổi; không tự chọn digest mới nhất.

### 11.4. Tìm event stale so với aggregate version

```sql
SELECT
    e.event_id,
    e.aggregate_id,
    e.expected_version,
    a.current_version
FROM replay_candidate_snapshot AS e
JOIN aggregate_snapshot AS a
  ON a.aggregate_id = e.aggregate_id
WHERE e.expected_version < a.current_version
ORDER BY e.aggregate_id
LIMIT 100;
```

Đây là bộ lọc stale candidate theo giả định version. Một số event lịch sử có thể cần apply để rebuild audit/projection nhưng không được phép thay state hiện tại. Consumer contract phải định nghĩa.

### 11.5. Kiểm tra side effect theo provider reference

```sql
SELECT
    provider_reference,
    COUNT(*) AS local_effect_records,
    COUNT(DISTINCT business_intent_id) AS distinct_intents
FROM payment_effect_snapshot
GROUP BY provider_reference
HAVING COUNT(*) > 1
ORDER BY local_effect_records DESC
LIMIT 100;
```

Cần đối chiếu trực tiếp provider status theo quy trình bảo mật/ủy quyền và business intent. Không thực hiện refund/void chỉ từ kết quả SQL.

## 12. Thiết kế replay runbook

### 12.1. Metadata bắt buộc của một replay job

| Trường | Mục đích |
|---|---|
| replay_job_id | ID duy nhất cho lần chạy |
| incident_id | Liên kết incident |
| source | Topic/archive/DLQ/table/snapshot |
| input_manifest | Danh sách/range event ID, partition, offset hoặc key |
| cutoff | Time/offset/version boundary |
| consumer_logic_version | Code/schema/config version |
| idempotency_policy | Key scope, retention và dedupe source |
| ordering_policy | Sequence/version/partition |
| side_effect_policy | Suppress, simulate, allow hoặc compensate |
| rate_limit | Concurrency/batch/backpressure |
| approval_reference | Người/phê duyệt |
| stop_conditions | Ngưỡng dừng |
| result_manifest | Applied, duplicate, skipped, failed, quarantined |

### 12.2. Quy trình 10 bước

1. Declare mục tiêu replay và incident/business impact.
2. Chốt source of truth, input manifest và cutoff.
3. Điều tra first attempt và side effects.
4. Xác minh idempotency, dedupe retention, ordering và version.
5. Phân loại event eligible, stale, invalid, unknown.
6. Dry-run, dự báo tải và danh sách side effects.
7. Phê duyệt scope, rate limit, stop conditions và owner.
8. Canary nhỏ, kiểm tra kết quả.
9. Mở rộng có kiểm soát, lưu checkpoint/audit và dừng khi trigger.
10. Đối soát business outcomes, downstream và phần không chạy; handoff/postmortem.

### 12.3. Stop conditions

Dừng hoặc pause theo runbook khi duplicate business effect vượt ngưỡng; idempotency key conflict hoặc dedupe store không khả dụng; version/ordering conflict tăng; payload/schema không tương thích; DB latency/lock/WAL/storage hoặc live SLO xấu đi; provider quota/throttle hoặc external side effect không rõ; input manifest thay đổi giữa dry-run và execution; audit/checkpoint không được ghi bền vững; consumer bắt đầu skip event ngoài policy.

Stop không có nghĩa xóa input hoặc reset offset. Giữ trạng thái và evidence để điều tra tiếp.

## 13. Reprocessing sau thay đổi code hoặc schema

### 13.1. Version hóa logic

Khi sửa bug transform, phải biết event nào được xử lý bằng logic cũ và mới. Lưu processor_version, schema_version, mapping_version hoặc equivalent. Nếu reprocess cùng event bằng logic mới, kết quả có thể khác và cần so expected diff.

### 13.2. Tách replay side-effect-free khỏi side-effecting

- **Projection rebuild:** có thể chỉ ghi search/read model, thường có thể rebuild nếu source chuẩn và idempotent.
- **Business command:** có thể tạo payment, shipment, entitlement hoặc email; cần side-effect guard và approval.
- **Audit reconstruction:** có thể ghi lại lịch sử nhưng không được tái thực hiện hành động bên ngoài.
- **Backfill field:** có thể chỉ update dữ liệu nội bộ nhưng vẫn cần version guard để tránh ghi đè.

Có thể dùng chế độ simulation/no-side-effect cho dry-run, nhưng cần chứng minh simulation đi qua cùng eligibility logic.

### 13.3. Schema compatibility và event evolution

Consumer cũ có thể không hiểu field/enum mới. Trước replay historical event, xác minh schema registry/compatibility; có default/mapping cho field vắng; giữ semantics của enum và units; không diễn giải null thành zero nếu khác nghĩa; xử lý unknown enum theo policy; kiểm tra ordering khi event được transform; ghi version logic đã dùng.

Không reprocess toàn bộ lịch sử chỉ vì code mới deploy; cần phạm vi và lợi ích cụ thể.

## 14. Xác minh tác động nghiệp vụ sau replay

### 14.1. Các chỉ số không thể chỉ là throughput

Theo dõi event eligible, attempted, applied, duplicate, skipped, failed, quarantined; unique business intents/effects; idempotency conflict; aggregate version/transition violation; payment capture/refund/authorization; order/shipment/reservation counts và state; external provider response/reference; DB latency, locks, WAL, storage, CPU, connection pool; queue age, partition lag, DLQ, consumer freshness; user-facing SLI và complaints/support signals.

Số event xử lý tăng không chứng minh nghiệp vụ đúng. Lag giảm nhưng duplicate tăng là một replay thất bại.

### 14.2. Đối soát trước/sau

Lập baseline trước replay theo consistency point: số unique business keys; số confirmed effects và trạng thái; version/sequence watermark; các bất biến nghiệp vụ; side effect references; DLQ/unknown set.

Sau replay, so lại cùng scope, phân loại thay đổi dự kiến và ngoài dự kiến, xác minh phần không nằm trong input manifest không bị tác động.

### 14.3. Xử lý duplicate đã xảy ra

1. Dừng nguồn replay tạo thêm duplicate.
2. Giữ event/transaction/provider references.
3. Phân biệt duplicate record, duplicate event và duplicate external effect.
4. Xác định canonical business intent và trạng thái thật ở hệ ngoài.
5. Owner nghiệp vụ chọn no-op, reversal, refund, cancel, merge hoặc manual review.
6. Chạy compensation có approval và audit.
7. Đối soát lại ledger, customer state và downstream.
8. Cập nhật dedupe/idempotency design và incident timeline.

Không tự xóa row trùng để “đưa COUNT về đúng”; có thể xóa mất dấu vết và không đảo được side effect.

## 15. Incident Command, vai trò và quyền quyết định

### 15.1. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Severity, ưu tiên, scope replay, nguồn lực, stop/escalation và nhịp truyền thông |
| **Replay/Consumer Lead** | Input manifest, code/schema version, offset, ordering, execution và checkpoint |
| **Database/Data Owner** | Source of truth, transaction state, dedupe ledger, data repair và invariants |
| **Application/Domain Owner** | Business identity, idempotency, state transitions và customer impact |
| **Integration/Partner Owner** | Payment, shipment, webhook, email/SMS và external reconciliation |
| **SRE/Platform** | Capacity, rate limits, queue/broker, observability và rollback/pause mechanism |
| **Security/Privacy** | PII, authorization, audit, data disclosure và abuse controls |
| **Comms/Scribe** | Decision log, known/unknown, stakeholder updates và handoff |

### 15.2. Những quyết định cần approval

- Replay scope và cutoff;
- Cho phép external side effects hay chỉ rebuild projection;
- Thay đổi idempotency/dedupe policy;
- Compensation/refund/cancel/merge;
- Replay trên production hay isolated target;
- Rate limit vượt ngân sách thông thường;
- Xóa DLQ/archive hoặc rút ngắn retention;
- Mở lại consumer sau stop;
- Đóng incident khi còn unknown.

Người có quyền chạy command không mặc nhiên có quyền chấp nhận tác động tài chính hoặc dữ liệu. Decision log ghi người đề xuất, approver, executor, verifier và evidence.

### 15.3. Nhịp bridge

IC cần cập nhật theo mỗi batch/canary hoặc cadence đã đặt: input manifest và số event đã xử lý; applied/duplicate/skipped/failed/quarantined; side effects và business impact; live SLI/capacity; stop condition còn cách bao xa; quyết định tiếp theo và người chịu trách nhiệm.

## 16. Truyền thông khi chạy bù

### 16.1. Cách nói có căn cứ

| Không nên nói | Nên nói |
|---|---|
| “Replay xong, queue sạch” | “Input manifest đã xử lý; đang xác minh business effects và các event bị quarantine” |
| “Exactly once nên không thể trùng” | “Consumer có idempotency trong phạm vi DB; external provider effects vẫn đang đối soát” |
| “Event bị lỗi nên retry tất cả” | “Đang phân loại first-attempt state và chọn tập đủ điều kiện replay” |
| “Duplicate đã xóa” | “Duplicate effects được phân loại; phương án bù trừ đang được business owner phê duyệt” |
| “Lag giảm là khôi phục xong” | “Lag giảm; cần xác nhận ordering, completeness, uniqueness và user outcomes” |
| “Không có duplicate vì unique constraint” | “DB constraint ngăn một dạng duplicate record; provider và các side effects khác đang được kiểm tra” |

### 16.2. Mẫu cập nhật nội bộ

> **11:40 ICT — INC-REPLAY-EXAMPLE — Đang chạy canary**
>
> **Phạm vi:** 4.200 event trong manifest theo partition và cutoff đã phê duyệt; consumer logic version v3.
>
> **Kết quả hiện tại:** 3.900 applied, 250 duplicate được dedupe, 30 stale được quarantine, 20 lỗi schema chưa xử lý. Đây là số event, chưa phải số business outcomes.
>
> **Side effects:** Payment owner chưa xác nhận 4 intent có provider status không rõ; notification đang ở chế độ suppress theo policy.
>
> **Tải:** DB latency trong ngưỡng, queue age giảm; chưa mở rộng concurrency.
>
> **Quyết định tiếp:** Giữ canary, đối soát 4 payment intent và sửa schema mapping cho 20 event trước khi xin mở batch tiếp theo.

### 16.3. Thông báo người dùng

Chỉ thông báo tác động đã xác nhận: giao dịch nào đang xử lý, người dùng có cần thao tác lại hay không, trạng thái hoàn tiền/hủy nếu đã được nghiệp vụ duyệt, và mốc cập nhật tiếp. Không nói “đã xử lý” khi mới chạy xong message.

## 17. Mẫu replay record và mã giả

### 17.1. YAML minh họa

Đây là mẫu học tập, không phải cấu hình chạy production:

```yaml
replay_job_id: REPLAY-INC-EXAMPLE-001
incident_id: INC-REPLAY-EXAMPLE
state: canary

source:
  type: dead_letter_queue
  topic: orders-events
  input_manifest: "manifest-sha256-reference"
  partition_scope: [2, 3]
  offset_start: 120000
  offset_end: 124200
  cutoff: "11:00 ICT"

processor:
  consumer_name: order-projection
  code_version: v3
  schema_version: v5
  mapping_version: v2

safety:
  idempotency_key_scope: tenant_operation_business_intent
  dedupe_retention: "Longer than replay and recovery horizon"
  ordering: aggregate_version
  version_guard: enabled
  external_side_effects: suppressed_for_canary
  dry_run_reference: "evidence-id"
  approved_allowlist: "approval-reference"

execution:
  batch_size: 100
  max_concurrency: 2
  rate_limit: "Approved per-service budget"
  stop_conditions: [duplicate_threshold, live_slo_breach, version_conflict]
  checkpoint_durable: true

results:
  attempted: 4200
  applied: 3900
  deduplicated: 250
  quarantined: 50
  business_outcomes_reconciled: pending

approval:
  incident_commander: ic-oncall
  domain_owner: orders-owner
  partner_owner: payments-owner
  approval_reference: "decision-id"
```

Số liệu là minh họa. Trong hồ sơ thật, manifest phải bất biến, timestamp có timezone, offsets có semantics chính xác và approval tham chiếu được.

### 17.2. Mã giả replay gate

```text
scope = freeze_input_manifest(source, cutoff, partitions, ids)
first_attempts = inspect_commit_dedupe_and_external_effects(scope)

eligible = classify(
    confirmed_failed,
    already_applied,
    uncertain,
    stale_or_out_of_order,
    invalid_payload,
    unknown
)

verify_idempotency_scope_retention_and_version_guards(eligible)
dry_run = simulate_business_effects_without_side_effects(eligible)
obtain_domain_and_incident_approval(dry_run)

run_small_canary_with_rate_limit(eligible)
if duplicate_or_live_slo_or_integrity_stop_condition:
    pause_without_discarding_offsets_or_evidence()
else:
    expand_in_controlled_batches()

reconcile_business_outcomes_and_external_providers()
record_applied_duplicate_skipped_failed_quarantined_and_unknown()
```

Mã giả không tự phát message, không gọi provider và không thay thế replay tooling đã được phê duyệt.

## 18. Recovery gates và postmortem

### 18.1. Cổng xác nhận sau replay

| Cổng | Bằng chứng | Không đủ |
|---|---|---|
| **G1 — Scope** | Input manifest, cutoff, partition và consumer version cố định | “Replay all” không có manifest |
| **G2 — First attempt** | Commit/ACK/provider/dedupe state đã phân loại | Error log của client |
| **G3 — Idempotency** | Key scope, retention, payload binding, atomicity và concurrency đạt | Chỉ có unique constraint |
| **G4 — Ordering/version** | Aggregate version, sequence và state transition hợp lệ | Broker lag giảm |
| **G5 — Side effects** | Payment/order/shipment/email/provider effects được xác minh | Consumer báo success |
| **G6 — Execution safety** | Dry-run/canary/rate limit/checkpoint/stop gates hoạt động | Job exit code 0 |
| **G7 — Reconciliation** | Unique business outcomes và invariants đúng; duplicate được xử lý | Event count bằng input count |
| **G8 — User outcome** | Người dùng thấy trạng thái đúng, không bị charge/ship/notify trùng | Queue rỗng |
| **G9 — Audit/handoff** | Applied/deduped/skipped/quarantined/unknown có owner | DLQ đã xóa |

### 18.2. Câu hỏi postmortem

- Vì sao event được giao lại mà không có dedupe/idempotency?
- ACK/checkpoint có được lưu trước hoặc sau business commit đúng semantics?
- Dedupe retention có ngắn hơn replay/recovery horizon?
- Business identity và idempotency key scope có được định nghĩa?
- Side effect ngoài DB có provider idempotency/reconciliation không?
- Ordering/version guard có bảo vệ aggregate transition?
- Replay manifest, cutoff và input set có thể tái lập?
- Dry-run có mô phỏng đúng eligibility và side effect?
- Rate limit/backpressure có bảo vệ live traffic?
- DLQ/quarantine có lý do, owner và retry policy?
- Duplicate được xử lý bằng business compensation hay chỉ xóa row?
- Có dashboard phân biệt message throughput với business outcome?

Hành động cải tiến có owner/deadline/tiêu chí nghiệm thu: inbox/outbox pattern, idempotency registry, dedupe retention policy, event schema compatibility, replay simulator, side-effect suppression mode, provider reconciliation, version guard, replay rate limits, DLQ ownership và tabletop.

## 19. Checklist kiểm soát replay và tác động nghiệp vụ

- [ ] Phân biệt retry, replay, reprocess, backfill, rebuild và compensation.
- [ ] Xác định delivery semantics và ranh giới của bảo đảm “exactly once”.
- [ ] Thu thập first-attempt state, commit/ACK/checkpoint, transaction ID và provider reference.
- [ ] Chốt source of truth, business identity, input manifest, cutoff, partition và consumer version.
- [ ] Phân loại confirmed failed, already applied, uncertain, stale, invalid và unknown.
- [ ] Idempotency key có scope, payload binding, uniqueness, retention và concurrency control.
- [ ] Dedupe/inbox/business effect có atomicity hoặc reconciliation phù hợp.
- [ ] Ordering, aggregate version, state transition và prerequisite được kiểm tra.
- [ ] External side effects có policy suppress/allow/compensate rõ ràng.
- [ ] Dry-run cho biết applied/duplicate/stale/invalid/side effects/tải dự kiến.
- [ ] Canary nhỏ, rate limit, backpressure, checkpoint và stop conditions được phê duyệt.
- [ ] Không replay toàn DLQ hoặc toàn topic chỉ vì consumer đã online.
- [ ] Monitor live SLO, DB/storage/locks, queue age, provider quota và duplicate.
- [ ] Pause giữ nguyên evidence/offset/checkpoint; không xóa DLQ để làm sạch dashboard.
- [ ] Reconcile business outcomes, payment, shipment, inventory, notification và quyền.
- [ ] Duplicate đã phát sinh được xử lý theo owner nghiệp vụ, không chỉ xóa record.
- [ ] Re-run invariants và xác minh phần ngoài replay scope không bị thay đổi.
- [ ] Truyền thông phân biệt message count với business outcome.
- [ ] Applied/deduped/skipped/failed/quarantined/unknown có số liệu và owner.
- [ ] Postmortem tạo cải tiến idempotency, ordering, retention, replay tooling và diễn tập.

**Ghi nhớ:** Replay an toàn không bắt đầu bằng nút “run again”. Nó bắt đầu bằng việc biết **lần đầu đã xảy ra điều gì, ý định nghiệp vụ được nhận diện bằng khóa nào, side effect nào đã hoàn tất và event có còn đúng thứ tự/version không**. Giới hạn input, dry-run, canary, rate limit và stop gate; đối soát kết quả ở cấp nghiệp vụ; chỉ kết thúc khi **không còn duplicate ngoài contract, giao dịch đúng và người dùng không chịu tác động lặp**.
