# Ngăn xử lý lặp khi tiến trình không biết thao tác trước đã thành công

Một tiến trình có thể hoàn tất side effect nhưng chết trước khi ghi nhận kết quả hoặc gửi ACK cho bên gọi. Khi tiến trình khởi động lại, client hoặc broker chỉ nhìn thấy timeout, mất kết nối hay message chưa được acknowledge. Họ không thể biết thao tác trước đã commit hay chưa, nên có thể gửi lại. Nếu lần gửi lại được xem như một thao tác mới, hệ thống có thể tạo đơn hàng, thanh toán, reservation hoặc event trùng.

Đây là cửa sổ lỗi quan trọng trong hệ thống chịu crash: **side effect đã thành công, nhưng bằng chứng thành công chưa đến được caller**. Việc process restart không tự giải quyết sự mơ hồ đó. Hệ thống cần một định danh logical operation ổn định, một cơ chế ghi nhận trạng thái bền vững và một quy tắc xử lý duplicate có thể phục hồi sau khi process chết.

Bài học này thuộc chương **Tiến trình và khởi động lại** của module **kiểm thử độ tin cậy**, tập trung vào **Ngăn xử lý lặp khi tiến trình không biết thao tác trước đã thành công**. Mục tiêu là thiết kế và kiểm thử idempotency, durable operation journal, inbox/outbox, transaction boundary, recovery và reconciliation; xác minh rằng retry sau crash không tạo side effect trùng, không làm mất acknowledged work và vẫn đáp ứng SLI/SLO cùng RTO/RPO.

## 1. Vì sao process restart tạo ra nguy cơ xử lý lặp?

Xét một request tạo reservation:
1. Client gửi yêu cầu với operation ID O-731.
2. Service ghi reservation vào database.
3. Database commit thành công.
4. Process bị kill trước khi trả response.
5. Client timeout và không biết reservation đã tồn tại.
6. Client gửi lại request sau khi service khởi động.
7. Nếu service không nhận ra O-731 là operation cũ, nó có thể tạo reservation thứ hai.

Từ góc nhìn client, hai lần gọi đều có thể kết thúc bằng timeout hoặc một lần timeout rồi một lần success. Từ góc nhìn database, side effect đầu tiên đã commit. Hai góc nhìn khác nhau tạo ra trạng thái outcome unknown.

### 1.1. Những cửa sổ crash phổ biến

- **Crash trước khi nhận request:** không có side effect; request có thể được gửi lại.
- **Crash sau khi nhận nhưng trước khi bắt đầu xử lý:** cần xác định request có được lưu bền vững hay chưa.
- **Crash trong lúc xử lý, trước commit:** transaction có thể rollback khi connection/process kết thúc; cần xác minh.
- **Crash sau commit, trước khi ghi kết quả ở tầng ứng dụng:** side effect đã xảy ra nhưng operation record có thể chưa phản ánh.
- **Crash sau khi ghi kết quả, trước response:** retry cần trả lại kết quả đã lưu.
- **Crash sau khi publish event, trước khi ghi nhận publish:** event có thể đã đến broker và được phát lại.
- **Crash sau side effect, trước ACK message:** broker có thể redeliver message.
- **Crash khi cập nhật trạng thái nhiều hệ thống:** một số bước đã hoàn tất, một số bước chưa biết kết quả.

Mỗi cửa sổ có một recovery strategy khác nhau. Không thể xử lý tất cả bằng một câu lệnh retry chung.

### 1.2. Process restart không đồng nghĩa operation thất bại

Process có thể chết vì OOM, node reboot, deployment, SIGKILL, runtime crash hoặc mất kết nối. Những sự kiện này không nói lên transaction đã commit hay chưa.

Phân biệt:
- **Process state:** tiến trình còn chạy hay đã dừng.
- **Request state:** caller nhận response hay chưa.
- **Transaction state:** database đã commit, rollback hay chưa rõ.
- **Business operation state:** side effect đã hoàn tất hay chưa.
- **Delivery state:** message đã ACK/commit offset hay chưa.
- **External effect state:** provider hoặc hệ thống ngoài đã thực hiện thao tác hay chưa.

Chỉ khi các trạng thái liên quan được đối chiếu, hệ thống mới có thể quyết định tiếp tục, trả lại kết quả cũ, retry hay reconcile.

## 2. Định nghĩa logical operation và attempt

Một logical operation là một ý định nghiệp vụ duy nhất, ví dụ tạo một đơn hàng hoặc thu một khoản thanh toán. Một logical operation có thể có nhiều request attempts do retry, redelivery hoặc process restart.

Cần tách các định danh:

| Định danh | Ý nghĩa | Có thay đổi khi retry? |
|---|---|---|
| Logical operation ID | Một ý định nghiệp vụ duy nhất | Không |
| Idempotency key | Khóa deduplicate cho operation trong một scope | Không |
| Request/attempt ID | Một lần gửi cụ thể | Có |
| Message ID | Một message cụ thể trong broker | Thường giữ nguyên khi redelivery |
| Delivery ID | Một lần broker giao message | Có thể thay đổi |
| Transaction ID | Một transaction hoặc commit cụ thể | Tùy transaction |
| Trace/span ID | Một lần quan sát hoặc một chuỗi call | Có thể thay đổi theo retry |

Nếu mỗi retry tạo một logical operation ID mới, server không thể nhận ra đó là cùng một ý định nghiệp vụ. Nếu mọi request dùng chung một key toàn cục, các operation độc lập có thể va chạm. Scope của key phải được định nghĩa rõ.

### 2.1. Logical operation ID phải ổn định ở caller

Client nên tạo operation ID trước lần gửi đầu tiên và lưu đủ bền vững để dùng lại sau restart. Với ứng dụng mobile hoặc job worker, điều này có thể yêu cầu local durable queue hoặc operation journal phía client.

Nếu client restart và tạo key mới, server không thể deduplicate theo key cũ. Các hệ thống quan trọng có thể dùng business reference duy nhất, chẳng hạn order intent ID, payment attempt ID hoặc command ID, làm khóa idempotency.

### 2.2. Payload phải gắn với key

Cùng một idempotency key nhưng payload khác nhau là tình huống cần xử lý rõ ràng. Server có thể:
- Từ chối vì key đã được dùng với payload hash khác.
- Trả kết quả của operation ban đầu nếu contract định nghĩa key đại diện duy nhất cho ý định đó.
- Yêu cầu caller tạo operation ID mới cho ý định nghiệp vụ mới.

Không âm thầm coi payload mới là retry của payload cũ. Lưu payload hash hoặc canonical request fingerprint để phát hiện key reuse sai.

## 3. Idempotency là gì và bảo vệ điều gì?

Một operation idempotent có cùng hiệu ứng nghiệp vụ khi được thực hiện một hoặc nhiều lần với cùng identity và input. Idempotency không nhất thiết có nghĩa handler chỉ chạy một lần; handler có thể được gọi nhiều lần nhưng chỉ một side effect được ghi nhận.

Ví dụ:
- Đặt trạng thái đơn hàng thành CONFIRMED theo operation ID cố định.
- Tạo reservation với unique business key.
- Ghi payment authorization theo idempotency key được provider hỗ trợ.
- Consumer xử lý event có event ID duy nhất và inbox deduplication.

Idempotency cần bảo vệ đúng side effect. Nếu database update được deduplicate nhưng email hoặc event publish không được bảo vệ, operation tổng thể vẫn có thể bị lặp một phần.

### 3.1. Idempotency key và unique constraint

Một cách triển khai là tạo bảng operation record có unique key trong scope:

~~~sql
CREATE TABLE operation_journal (
    tenant_id       VARCHAR(80) NOT NULL,
    operation_key  VARCHAR(160) NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    state          VARCHAR(24) NOT NULL,
    result_ref     VARCHAR(200),
    created_at     TIMESTAMP NOT NULL,
    updated_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_key)
);
~~~

Unique constraint là lớp bảo vệ đồng thời quan trọng. Hai process cùng nhận một key phải không thể đồng thời tạo hai operation record độc lập.

Schema trên chỉ là ví dụ. Kiểu dữ liệu, index, partitioning, retention và transaction semantics cần phù hợp với database thực tế.

### 3.2. Không chỉ kiểm tra rồi mới insert

Mẫu không an toàn:
1. SELECT xem key đã tồn tại chưa.
2. Nếu chưa, tạo side effect.
3. INSERT key.

Hai process có thể cùng SELECT thấy chưa có, rồi cùng tạo side effect trước khi insert. Đây là race condition.

Cần atomic claim bằng unique constraint, insert-if-absent, compare-and-set hoặc transaction phù hợp. Side effect và operation record phải có quan hệ atomic đủ để recovery biết chuyện gì đã xảy ra.

## 4. Durable operation journal

Operation journal lưu trạng thái bền vững của logical operation để process mới có thể tiếp tục sau crash.

Một state machine đơn giản:

~~~text
NEW
 |
 v
CLAIMED
 |
 v
IN_PROGRESS
 | \
 |  \----> FAILED_FINAL
 |
 v
COMPLETED
~~~

Trong thực tế có thể cần thêm trạng thái:
- PENDING_EXTERNAL: đang chờ hệ thống ngoài.
- OUTCOME_UNKNOWN: chưa xác định side effect đã xảy ra chưa.
- RETRY_WAIT: đã lên lịch retry.
- COMPENSATING: đang thực hiện compensation.
- COMPENSATED: side effect đã được bù.
- EXPIRED: operation hết hiệu lực.
- MANUAL_REVIEW: cần người vận hành xử lý.

Không nhất thiết phải có mọi trạng thái trong mọi hệ thống. Quan trọng là mỗi transition có điều kiện, owner, timestamp và recovery rule rõ.

### 4.1. Operation record cần lưu gì?

- Tenant/account scope.
- Logical operation ID và idempotency key.
- Canonical payload hash.
- Operation type/version.
- Current state.
- Attempt count và last attempt ID.
- Owner/lease hoặc processing epoch nếu có.
- Result reference hoặc business entity ID.
- Error class và reason.
- Created, updated, completed timestamps.
- Retry due time và expiry.
- External provider reference.
- Correlation/trace reference.
- Version để optimistic concurrency.

Không lưu secret hoặc dữ liệu nhạy cảm không cần thiết. Có thể lưu hash/reference đến payload an toàn theo retention policy.

### 4.2. State transition phải có điều kiện

Ví dụ:
- NEW → CLAIMED chỉ khi unique key được insert thành công.
- CLAIMED → IN_PROGRESS chỉ bởi owner hợp lệ.
- IN_PROGRESS → COMPLETED chỉ sau khi side effect được commit hoặc xác nhận.
- IN_PROGRESS → OUTCOME_UNKNOWN khi mất liên lạc tại ranh giới không rõ commit.
- OUTCOME_UNKNOWN → COMPLETED sau reconciliation xác nhận đã commit.
- OUTCOME_UNKNOWN → RETRY_WAIT chỉ khi chứng minh chưa commit hoặc operation có idempotency end-to-end.
- IN_PROGRESS → FAILED_FINAL chỉ khi lỗi không retry được và side effect không còn pending.

Transition nên dùng compare-and-set/version để hai worker không ghi đè state của nhau.

## 5. Ranh giới transaction và thứ tự ghi

Câu hỏi quan trọng nhất là operation record và business side effect có thể được commit trong cùng một transaction hay không.

### 5.1. Cùng một database

Nếu operation journal và business data ở cùng database, có thể ghi cả hai trong một transaction:
1. Claim operation key.
2. Kiểm tra payload hash.
3. Thực hiện business update.
4. Ghi result reference và state COMPLETED.
5. Commit.

Nếu process chết trước commit, cả operation record và business update rollback. Nếu chết sau commit, cả hai cùng tồn tại. Process mới có thể đọc journal và trả kết quả cũ.

Đây là mô hình đơn giản và mạnh khi tất cả side effect cần bảo vệ nằm trong cùng transaction boundary.

### 5.2. Journal và side effect ở hai hệ thống

Nếu journal nằm ở database A nhưng side effect ở provider B, không có atomic transaction mặc định giữa hai hệ thống. Có thể xảy ra:
- A ghi IN_PROGRESS.
- B thực hiện side effect.
- Process chết trước khi A ghi COMPLETED.

Sau restart, A vẫn thấy IN_PROGRESS nhưng B đã hoàn tất. Không được tạo side effect mới một cách mù quáng.

Cần một trong các cơ chế:
- Provider hỗ trợ idempotency key ổn định.
- Provider có API tra cứu theo external reference.
- Durable workflow với bước reconcile.
- Transactional outbox/inbox ở ranh giới có thể kiểm soát.
- Saga/compensation nếu side effect không thể atomic.

Nếu không có idempotency hoặc query capability ở hệ thống ngoài, có thể không thể tự động phân biệt đã commit với chưa commit. Khi đó cần trạng thái unknown và quy trình xử lý thủ công hoặc reconciliation chuyên biệt.

## 6. Xử lý request duplicate khi operation đang chạy

Hai request cùng key có thể đến đồng thời, hoặc retry đến trong khi attempt đầu chưa kết thúc.

Server cần một policy rõ:
- Nếu operation đã COMPLETED: trả lại kết quả đã lưu.
- Nếu operation đang IN_PROGRESS và lease còn hợp lệ: trả PENDING/202, chờ có giới hạn hoặc cho caller truy vấn.
- Nếu operation đang IN_PROGRESS nhưng owner mất lease: chạy recovery trước khi claim lại.
- Nếu operation OUTCOME_UNKNOWN: reconcile, không tự tạo side effect mới.
- Nếu key trùng nhưng payload hash khác: trả conflict.
- Nếu operation FAILED_FINAL: trả lại lỗi terminal theo contract hoặc cho phép một workflow mới với key mới.

Không để request duplicate tạo worker thứ hai chỉ vì request đầu chậm. Cũng không block connection vô thời hạn chờ operation đầu.

### 6.1. Trả kết quả cũ hay trạng thái pending?

Nếu operation đã hoàn tất, trả kết quả đã lưu thường là tốt nhất. Nếu đang xử lý, có thể:
- Trả HTTP 202 với operation status URL.
- Trả gRPC status/response thể hiện pending theo contract.
- Đợi một khoảng ngắn nếu deadline còn đủ.
- Trả conflict/retry-later có hướng dẫn.

Caller cần biết đây là cùng logical operation, không phải một operation mới.

## 7. Lease, owner và fencing sau process crash

Một worker có thể claim operation rồi chết. Nếu operation bị giữ IN_PROGRESS vô thời hạn, không worker nào tiếp tục được. Lease cho phép quyền sở hữu hết hạn sau một khoảng thời gian.

Nhưng lease có một rủi ro: worker cũ có thể bị pause lâu, lease hết hạn, worker mới claim operation, rồi worker cũ chạy tiếp. Cả hai cùng nghĩ mình có quyền.

### 7.1. Fencing token

Mỗi lần claim tạo một epoch/token tăng đơn điệu. Storage hoặc downstream resource chỉ chấp nhận thao tác từ token mới nhất.

Ví dụ:
- Worker A claim operation với fencing token 41.
- A bị pause và lease hết hạn.
- Worker B claim với token 42.
- B tiếp tục recovery.
- A thức dậy và gửi write với token 41.
- Resource từ chối write cũ vì token 41 thấp hơn 42.

Lease expiry đơn thuần không ngăn stale owner. Fencing cần được kiểm tra tại nơi side effect được bảo vệ.

### 7.2. Heartbeat và lease duration

Lease duration cần đủ dài cho operation bình thường nhưng không quá dài khiến recovery chậm. Heartbeat giúp gia hạn khi worker còn hoạt động.

Theo dõi:
- Lease acquired/renewed/expired.
- Owner ID.
- Fencing token/epoch.
- Last heartbeat.
- Recovery claim.
- Stale-owner rejection.

Không dùng wall clock giữa nhiều host để so sánh lease nếu clock skew có thể làm sai expiry. Dùng storage authority hoặc cơ chế lease có semantics rõ.

## 8. Message consumer: crash sau side effect trước ACK

Một tình huống phổ biến:
1. Broker giao message M-55 cho consumer.
2. Consumer ghi order update vào database.
3. Database commit thành công.
4. Consumer process bị kill trước khi ACK hoặc commit offset.
5. Broker giao lại M-55 cho consumer khác.
6. Consumer thứ hai nhận thấy message chưa được acknowledge.

Nếu handler không idempotent, order update hoặc side effect khác có thể chạy lần nữa.

### 8.1. Inbox pattern

Inbox table lưu event/message ID đã xử lý. Trong cùng transaction với business update:
1. Insert inbox record với unique event ID.
2. Nếu key đã tồn tại, nhận diện duplicate và bỏ qua business side effect.
3. Nếu insert thành công, thực hiện business update.
4. Commit inbox record và business update cùng lúc.
5. Sau commit, ACK message.

Nếu process chết trước commit, cả inbox và business update rollback; redelivery có thể xử lý lại. Nếu process chết sau commit trước ACK, redelivery gặp inbox record và không lặp side effect.

### 8.2. Pseudocode consumer

~~~python
def handle_message(message):
    with database.transaction() as tx:
        inserted = tx.inbox.insert_if_absent(
            event_id=message.event_id,
            payload_hash=hash_payload(message.payload),
        )

        if not inserted:
            existing = tx.inbox.get(message.event_id)
            verify_same_payload(existing, message)
            return "DUPLICATE_ALREADY_COMMITTED"

        apply_business_change(tx, message.payload)
        tx.inbox.mark_completed(message.event_id)

    broker.ack(message)
    return "PROCESSED"
~~~

Pseudocode giả định inbox và business change cùng database transaction. ACK chỉ được gửi sau commit. Nếu broker ACK và database commit không cùng transaction, crash sau commit trước ACK vẫn có thể xảy ra; inbox làm redelivery an toàn.

### 8.3. Inbox retention

Nếu inbox record bị xóa trước khi broker redeliver một message cũ, duplicate có thể tạo side effect lại. Retention cần dài hơn:
- Broker retention và redelivery window.
- Retry/DLQ redrive window.
- Disaster recovery replay window.
- Business duplicate-risk window.

Có thể compact hoặc archive record, nhưng phải giữ một deduplication tombstone đủ lâu theo contract.

## 9. Transactional outbox: không mất event sau commit

Một service có thể cập nhật business database rồi publish event. Nếu process chết giữa hai bước:
- Database commit thành công nhưng event chưa publish: downstream không biết thay đổi.
- Event publish thành công nhưng process chết trước khi đánh dấu đã publish: event có thể được publish lại.

Transactional outbox giải quyết phần ghi business state và ý định publish bằng một database transaction:
1. Ghi business update.
2. Ghi outbox event cùng transaction.
3. Commit.
4. Publisher đọc outbox và gửi event.
5. Publisher đánh dấu published sau khi broker xác nhận.
6. Nếu publisher crash sau publish trước mark, event có thể được gửi lại; consumer cần idempotency/inbox.

### 9.1. Outbox không tự tạo exactly-once end-to-end

Outbox bảo đảm event intent không bị mất khi business transaction commit. Nhưng publish có thể lặp nếu không biết broker đã nhận trước khi publisher crash. Consumer vẫn cần deduplication.

### 9.2. Pseudocode outbox

~~~sql
BEGIN;

UPDATE orders
SET state = 'CONFIRMED', version = version + 1
WHERE order_id = 'order-731';

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, state
) VALUES (
    'evt-731', 'order-731', 'OrderConfirmed', '{...}', 'PENDING'
);

COMMIT;
~~~

Publisher có thể claim batch outbox rows, publish với event ID ổn định và cập nhật trạng thái. Claim phải có lease/locking để nhiều publisher không xử lý cùng row một cách không kiểm soát. Nếu broker không hỗ trợ idempotent producer hoặc transaction chung, consumer phải chịu duplicate.

## 10. External side effect và provider idempotency

Payment, email, SMS, shipment hoặc cloud API có thể nằm ngoài transaction database của service. Một journal nội bộ không đủ để biết provider đã hoàn tất thao tác hay chưa.

Một protocol có thể:
1. Tạo operation record với key ổn định.
2. Gửi request đến provider kèm idempotency key nếu được hỗ trợ.
3. Lưu provider reference khi nhận được.
4. Nếu timeout, đánh dấu OUTCOME_UNKNOWN.
5. Tra cứu provider theo key/reference.
6. Nếu đã hoàn tất, cập nhật journal COMPLETED.
7. Nếu provider xác nhận chưa nhận hoặc chưa thực hiện, retry cùng key.
8. Nếu provider không thể xác định, chuyển manual reconciliation theo policy.

Không tạo key mới cho cùng payment intent sau timeout.

### 10.1. Provider không hỗ trợ idempotency

Nếu provider không hỗ trợ idempotency và cũng không có API tra cứu, hệ thống không thể bảo đảm tự động exactly-once side effect trong cửa sổ mất response. Các lựa chọn:
- Dùng business reference duy nhất nếu provider hỗ trợ.
- Đối soát statement/webhook trước retry.
- Chuyển operation sang MANUAL_REVIEW.
- Áp dụng risk control và giới hạn retry.
- Chọn provider/API có khả năng deduplicate cho operation quan trọng.

Cần nói rõ giới hạn này trong contract. Không tuyên bố exactly-once khi không có cơ chế phân biệt commit đã xảy ra với commit chưa xảy ra.

## 11. State machine recovery sau restart

Khi process mới khởi động, không nên quét mọi operation rồi chạy lại ngay. Recovery cần phân loại state và quyền sở hữu.

Một quy trình mẫu:
1. Khởi tạo kết nối storage và xác minh schema/version.
2. Đọc các operation IN_PROGRESS, OUTCOME_UNKNOWN và RETRY_WAIT đã đến hạn.
3. Kiểm tra lease/owner và fencing token.
4. Đối chiếu external reference hoặc transaction state.
5. Phân loại COMPLETED, safe-to-retry, pending hoặc manual review.
6. Claim operation bằng atomic transition.
7. Tiếp tục đúng bước chưa hoàn tất.
8. Ghi kết quả bền vững.
9. Phát response/retry notification nếu cần.
10. Ghi recovery evidence và stable state.

### 11.1. Không replay mọi IN_PROGRESS

Một operation IN_PROGRESS có thể:
- Chưa bắt đầu side effect.
- Đang chạy ở worker cũ.
- Đã commit nhưng chưa cập nhật journal.
- Đã gửi external request nhưng chưa biết kết quả.
- Đã hoàn tất nhưng response bị mất.

Recovery phải dùng checkpoint, transaction record, provider lookup hoặc idempotency để phân biệt. Nếu không có đủ evidence, giữ OUTCOME_UNKNOWN và reconcile.

### 11.2. Startup recovery và traffic admission

Trong lúc recovery:
- Có thể giữ một số route ở read-only/degraded mode.
- Giới hạn số operation được reconcile đồng thời.
- Không phát retry burst vào dependency vừa khởi động.
- Ưu tiên operation có deadline hoặc criticality cao theo policy.
- Đảm bảo request mới dùng cùng journal/idempotency path.
- Chỉ đánh dấu readiness khi các invariant startup bắt buộc đã đạt.

Liveness có thể thành công trong khi readiness chưa đạt. Cần phân biệt process đã sống với service đã sẵn sàng nhận traffic nghiệp vụ.

## 12. Transactional boundary và failure matrix

Bảng dưới đây mô tả hành vi cần kiểm tra ở các điểm crash:

| Điểm crash | Side effect | Journal/Inbox | Hành vi khi restart |
|---|---|---|---|
| Trước khi claim | Chưa có | Không có | Nhận request như mới |
| Sau claim, trước xử lý | Chưa có | CLAIMED | Lease hết hạn rồi claim lại |
| Trong transaction trước commit | Chưa commit | Cùng transaction rollback | Retry an toàn sau xác minh |
| Sau commit business + journal | Đã commit | COMPLETED | Trả kết quả đã lưu |
| Sau external commit, trước journal update | Có thể đã commit | IN_PROGRESS/UNKNOWN | Lookup/idempotency/reconcile |
| Sau outbox commit, trước publish | Business đã commit | Outbox PENDING | Publisher tiếp tục |
| Sau publish, trước mark published | Event có thể đã phát | Outbox chưa đánh dấu | Publish có thể lặp; consumer dedupe |
| Sau DB commit, trước broker ACK | Business đã commit | Inbox COMPLETED | Redelivery bị dedupe |
| Sau response, trước client lưu kết quả | Server đã hoàn tất | COMPLETED | Client retry cùng key nhận kết quả cũ |

Mỗi row cần được kiểm chứng bằng fault injection tại đúng ranh giới. Chỉ kill process ngẫu nhiên mà không biết đang ở phase nào có thể không tái tạo được cửa sổ lỗi mục tiêu.

## 13. Retry sau restart và xử lý duplicate request

Khi client gửi lại request:
1. Xác thực tenant và scope.
2. Tìm operation key bằng unique index.
3. So payload hash.
4. Đọc state và version.
5. Nếu COMPLETED, trả result reference đã lưu.
6. Nếu IN_PROGRESS, trả pending hoặc cho truy vấn.
7. Nếu OUTCOME_UNKNOWN, reconcile.
8. Nếu RETRY_WAIT, trả trạng thái chờ hoặc xử lý khi due.
9. Nếu FAILED_FINAL, trả terminal result theo contract.
10. Nếu chưa có record, atomic claim và bắt đầu operation.

Không tạo side effect trước bước deduplication. Không dựa vào cache local làm nguồn sự thật vì process restart hoặc load balancing có thể chuyển request sang instance khác.

### 13.1. Cache chỉ là tối ưu

Có thể cache kết quả idempotency để giảm database read, nhưng:
- Durable journal vẫn là authority.
- Cache miss phải quay về journal.
- Cache stale không được làm operation COMPLETED biến thành NEW.
- Cache eviction không được xóa deduplication state.
- Cache invalidation cần an toàn khi nhiều instance cùng xử lý.

## 14. Retention và expiry của idempotency record

Idempotency record phải tồn tại đủ lâu để bao phủ các cách retry hợp lệ:
- Client retry sau timeout.
- Broker redelivery.
- Delayed retry queue.
- DLQ redrive.
- Process restart.
- Disaster recovery replay.
- External provider webhook đến muộn.

Nếu record hết hạn quá sớm, operation cũ có thể được xử lý lại. Nếu giữ vô hạn, storage và dữ liệu cá nhân có thể tăng không kiểm soát.

Policy cần:
- Idempotency retention duration.
- Business operation expiry.
- Payload/reference retention.
- Tombstone retention.
- Archival/compaction schedule.
- Legal/audit retention.
- Cách xử lý key cũ được gửi lại sau expiry.

Không dùng TTL của cache làm retention cho idempotency journal nếu cache không bền vững.

## 15. Ordering, concurrency và nhiều process cùng nhận một key

Duplicate request có thể đến đồng thời từ nhiều instance. Một key có thể được gửi qua load balancer đến worker A và B. Nếu cả hai cùng thấy chưa có record, cả hai có thể chạy side effect.

Cần atomic claim:
- Unique constraint trên scope + key.
- Insert-if-absent.
- Compare-and-set theo version.
- Row lock/transaction ngắn.
- Lease và fencing khi operation dài.

Nếu dùng lease, cần xử lý stale worker. Nếu dùng lock, cần timeout và recovery. Nếu dùng queue partitioning, ordering key phải bảo đảm các operation liên quan được xử lý theo contract.

### 15.1. Một key, nhiều payload

Nếu hai request đồng thời cùng key nhưng payload khác:
- Một request claim thành công.
- Request còn lại phải so payload hash.
- Hash khác thì trả conflict và log security/business event.
- Không cho request thứ hai ghi đè operation đầu.

### 15.2. Concurrent duplicate test

Tạo nhiều request đồng thời cùng logical operation ID. Xác minh:
- Chỉ một operation record được tạo.
- Chỉ một side effect được commit.
- Các request còn lại nhận result cũ hoặc pending.
- Không có duplicate event ngoài contract.
- Operation state cuối nhất quán trên mọi instance.

## 16. Recovery khi side effect không thể rollback

Một số side effect không thể rollback:
- Email đã gửi.
- SMS đã gửi.
- Payment đã được capture.
- File đã phát ra hệ thống ngoài.
- Webhook đã được consumer nhận.
- Hành động vật lý đã bắt đầu.

Trong trường hợp này, không giả định transaction rollback sẽ hoàn tác side effect. Có thể dùng:
- Idempotency ở provider.
- Compensation (refund/cancel/reversal) có audit.
- Saga state machine.
- Manual review.
- Reconciliation từ nguồn dữ liệu độc lập.

Compensation là một operation mới để khôi phục business invariant, không phải xóa lịch sử side effect. Nó cũng cần idempotency để không refund hai lần.

## 17. Observability cho idempotency và recovery

Cần theo dõi theo logical operation, không chỉ theo process request.

Metric hữu ích:
- Logical operations accepted/completed.
- Duplicate requests detected.
- Idempotency key hit/miss.
- Payload hash conflict count.
- Operations IN_PROGRESS theo tuổi.
- OUTCOME_UNKNOWN count và oldest age.
- Recovery claims và lease expiry.
- Stale fencing token rejection.
- External lookup/reconciliation result.
- Inbox duplicate suppression.
- Outbox pending age/publish attempts.
- Side effect duplicate/missing count.
- Recovery queue depth và drain rate.
- Time to stable completion sau restart.

### 17.1. Structured log fields

Mỗi event nên có:
- Run ID và scenario ID.
- Logical operation ID đã giả danh.
- Idempotency key reference/hash.
- Request attempt ID.
- Process instance ID và build.
- Operation state trước/sau.
- Journal version.
- Lease owner và fencing epoch.
- Transaction/commit reference.
- External provider reference.
- Recovery action/reason.
- Result và timestamp.

Không ghi raw key, token, payload nhạy cảm hoặc thông tin thanh toán. Hash cần có scope để không làm lộ dữ liệu qua correlation.

### 17.2. Timeline

Ghi các mốc:
- Request accepted.
- Operation claimed.
- Side effect started.
- External request dispatched.
- Database commit.
- Broker publish/ACK.
- Process crash.
- Process restart.
- Recovery claim.
- Reconciliation result.
- Operation completed.
- Client response.

Dùng UTC timestamp để đối chiếu hệ thống và monotonic duration trong từng process. Không so sánh trực tiếp monotonic clock giữa host khác nhau.

## 18. Kịch bản fault injection trọng tâm

### 18.1. Crash trước side effect

- Gửi request với operation ID ổn định.
- Cho process claim journal.
- Kill process trước business commit.
- Restart service.
- Gửi lại cùng key.
- Xác minh operation được tiếp tục và chỉ có một business record.

### 18.2. Crash sau commit trước response

- Cho service ghi business state và journal COMPLETED trong transaction.
- Ngắt process ngay sau commit nhưng trước response.
- Client timeout.
- Restart service.
- Gửi lại cùng key.
- Xác minh server trả lại kết quả đã lưu và không tạo side effect thứ hai.

Đây là test quan trọng nhất cho idempotency request/response.

### 18.3. Crash sau external side effect trước journal completion

- Gửi request đến provider test có idempotency key.
- Provider xác nhận side effect.
- Kill process trước khi journal cập nhật COMPLETED.
- Restart.
- Xác minh recovery tra cứu provider hoặc retry cùng key.
- Xác minh chỉ có một external side effect.
- Xác minh journal hội tụ về COMPLETED.

### 18.4. Crash sau database commit trước broker ACK

- Consumer nhận message.
- Commit business update và inbox record.
- Kill process trước ACK.
- Broker redeliver.
- Consumer nhận ra event đã xử lý.
- Xác minh không lặp business update và ACK được gửi.

### 18.5. Crash sau publish trước outbox mark

- Publisher đọc outbox PENDING.
- Publish event thành công.
- Kill publisher trước khi mark published.
- Restart publisher.
- Event có thể được publish lại.
- Consumer dedupe theo event ID.
- Xác minh business side effect chỉ một lần và outbox cuối cùng hoàn tất.

### 18.6. Hai instance cùng claim một key

- Gửi nhiều request đồng thời qua hai hoặc nhiều instance.
- Dùng cùng key và cùng payload.
- Xác minh unique claim chỉ cho một owner.
- Gửi thêm request cùng key nhưng payload khác.
- Xác minh conflict, không ghi đè.
- Kill owner và xác minh recovery lease/fencing.

### 18.7. Stale worker sau lease expiry

- Worker A claim với epoch thấp.
- Pause A đủ lâu để lease hết hạn.
- Worker B claim với epoch mới và hoàn tất.
- Resume A để nó cố ghi.
- Xác minh storage/downstream từ chối token cũ.
- Kiểm tra không có duplicate side effect.

## 19. Ma trận test case và expected evidence

| Scenario | Fault point | Expected result | Evidence |
|---|---|---|---|
| Crash before claim | Trước journal insert | Request có thể xử lý như mới | Journal và business audit |
| Crash after claim | Sau claim, trước side effect | Lease/recovery cho phép tiếp tục | Lease history, state transitions |
| Crash before DB commit | Trong transaction | Rollback, retry an toàn | Transaction log, invariant |
| Crash after DB commit | Trước response | Duplicate request trả result cũ | Journal COMPLETED, business row |
| External commit unknown | Sau provider commit | Lookup/idempotency, không charge lại | Provider audit, operation journal |
| Consumer crash before ACK | Sau DB commit | Redelivery bị inbox dedupe | Inbox row, broker delivery |
| Publisher crash after publish | Trước outbox mark | Duplicate event được consumer dedupe | Outbox, broker event ID, inbox |
| Concurrent same key | Nhiều instance | Một side effect | Unique constraint, transaction audit |
| Same key different payload | Request song song | Conflict rõ ràng | Payload hash mismatch log |
| Stale worker | Lease expiry | Fencing từ chối worker cũ | Epoch/token audit |
| Journal unavailable | Storage lỗi | Không tạo side effect không được bảo vệ | Error/rejection, no business write |
| Recovery burst | Nhiều operation pending | Recovery có giới hạn, không overload | Queue age, dependency RPS |

Test cần lưu fault ID, Run ID, operation ID, process instance, build và actual crash point. Một lệnh kill không có xác nhận phase có thể bỏ lỡ cửa sổ lỗi cần kiểm tra.

## 20. Đánh giá theo SLI/SLO, RTO và RPO

Idempotency không chỉ là số duplicate bị chặn. Cần đo kết quả nghiệp vụ và khả năng phục hồi.

SLI có thể gồm:
- Tỷ lệ logical operations hoàn tất đúng một lần về mặt business effect.
- Tỷ lệ duplicate request được trả lại result cũ.
- Tỷ lệ operation OUTCOME_UNKNOWN được reconcile trong budget.
- Thời gian từ restart đến khi recovery queue drain.
- Số operation IN_PROGRESS quá tuổi.
- Tỷ lệ recovery thành công mà không cần manual intervention.
- Tỷ lệ business invariant được giữ sau crash/retry.

### 20.1. RTO

Định nghĩa RTO theo mốc nghiệp vụ:
- Process restart hoàn tất chưa đủ.
- Readiness probe thành công chưa đủ.
- Request đầu tiên thành công chưa chắc đủ.

Có thể đo đến khi critical logical operations hoàn tất ổn định, operation unknown được reconcile và backlog nằm trong ngưỡng qua stable window.

### 20.2. RPO

RPO cần đối chiếu:
- Operation nào đã được xác nhận cho caller.
- Business transaction nào đã commit.
- Message nào broker đã confirm.
- Event nào đã publish.
- Inbox/outbox state nào được khôi phục.
- Side effect ngoài nào đã xảy ra.
- Có operation nào mất hoặc lặp sau restart/failover.

Không dùng số operation journal rows đơn thuần làm bằng chứng RPO. Cần đối soát journal với business records, broker position và provider audit.

## 21. Những sai lầm thường gặp

- **Tạo idempotency key mới mỗi lần retry:** server không nhận ra cùng logical operation.
- **SELECT rồi INSERT không atomic:** hai process cùng tạo side effect.
- **Ghi journal sau side effect ở hệ thống khác:** crash tạo cửa sổ outcome unknown.
- **Chỉ dùng cache local:** restart hoặc load balancing làm mất deduplication state.
- **Ack trước commit:** crash có thể làm mất message.
- **Commit rồi ACK mà không inbox:** redelivery tạo side effect trùng.
- **Publish rồi mark outbox mà không dedupe:** crash có thể phát event hai lần.
- **Coi lease expiry là fencing:** stale worker vẫn có thể ghi.
- **Retry OUTCOME_UNKNOWN như chưa thực thi:** payment/order có thể lặp.
- **Xóa idempotency record quá sớm:** replay cũ tạo side effect mới.
- **Dùng exactly-once không nêu boundary:** tạo cảm giác bảo đảm end-to-end không có thật.
- **Chỉ kiểm tra HTTP response:** bỏ sót business state và external side effect.
- **Recovery tất cả IN_PROGRESS cùng lúc:** tạo retry burst sau restart.
- **Không giữ payload hash:** cùng key nhưng request khác có thể bị nhập nhằng.
- **Không reconcile external provider:** journal và business reality có thể lệch nhau.
- **Compensation không idempotent:** refund/cancel có thể bị lặp.

## 22. Mẫu operation policy và recovery manifest

~~~yaml
operation_policy:
  operation_type: create-reservation
  scope:
    tenant_key: required
    logical_operation_id: required
    payload_hash: required

  idempotency:
    durable_store: operation-journal
    unique_constraint: [tenant_id, operation_key]
    same_key_different_payload: reject_conflict
    completed_duplicate: return_stored_result
    in_progress_duplicate: return_pending
    unknown_outcome: reconcile_before_retry
    retention_hours: 168

  processing:
    transaction_boundary: business-update-and-journal
    lease_seconds: 30
    heartbeat_seconds: 10
    fencing_token: monotonic_epoch
    max_recovery_concurrency: 20

  terminal_states:
    - COMPLETED
    - FAILED_FINAL
    - COMPENSATED
    - EXPIRED

  observability:
    record_operation_state: true
    record_attempt_id: true
    record_owner_epoch: true
    record_external_reference: true
    record_reconciliation: true
~~~

~~~yaml
experiment_id: REL-RESTART-IDEMPOTENCY-006
scenario: crash-after-commit-before-response
environment: isolated-reliability-test

workload:
  logical_operations: 200
  duplicate_requests_per_operation: 3
  concurrent_instances: 2
  restart_cycles: 5

faults:
  - fault_id: F-OP-01
    type: process_kill
    phase: after_database_commit_before_response
  - fault_id: F-OP-02
    type: process_kill
    phase: after_external_commit_before_journal_update
  - fault_id: F-OP-03
    type: process_kill
    phase: after_message_commit_before_ack

observations:
  - logical_operation_ids
  - idempotency_key_hashes
  - request_attempt_ids
  - journal_state_transitions
  - business_side_effect_count
  - inbox_duplicate_suppression
  - outbox_publish_attempts
  - external_provider_references
  - stale_fencing_rejections
  - unknown_outcome_age
  - recovery_queue_age
  - stable_recovery_window

acceptance:
  - One business side effect per logical operation
  - Same key with different payload is rejected
  - Completed duplicate returns stored result
  - Unknown outcomes are reconciled before retry
  - Stale owner cannot commit after fencing epoch changes
  - Acknowledged operations are not lost after restart
  - Recovery load stays within dependency guardrails

stop_conditions:
  - Duplicate payment/order/reservation detected
  - Acknowledged operation is missing
  - Stale worker commits after losing ownership
  - Journal and business state cannot be reconciled
  - Recovery traffic exceeds safety limit

recovery:
  - Stop fault injection
  - Restore process and dependencies
  - Reconcile IN_PROGRESS and OUTCOME_UNKNOWN operations
  - Drain recovery work with bounded concurrency
  - Verify business invariants and provider records
  - Confirm stable SLI window and RTO/RPO evidence

evidence:
  - Operation journal export
  - Database transaction audit
  - Broker publish/ack/offset records
  - Provider idempotency/transaction audit
  - Process crash and restart timeline
  - Invariant checker output
  - Run manifest and artifact digests
~~~

Các giá trị trong manifest là ví dụ. Retention, lease, heartbeat, concurrency, số restart và ngưỡng dừng phải dựa trên semantics của hệ thống và SLO đã phê duyệt.

## 23. Tiêu chí đạt và điều kiện dừng

### Tiêu chí đạt

- Logical operation ID và idempotency key ổn định qua retry/restart.
- Claim operation là atomic và có unique constraint phù hợp.
- Same key/same payload không tạo side effect thứ hai.
- Same key/different payload bị từ chối rõ.
- Journal và business side effect có transaction boundary hoặc recovery protocol xác định.
- OUTCOME_UNKNOWN được reconcile trước khi retry không an toàn.
- Consumer redelivery được inbox/deduplication bảo vệ.
- Outbox publish có thể lặp nhưng downstream effect được deduplicate.
- Lease/fencing ngăn stale worker ghi sau khi mất ownership.
- Operation COMPLETED trả lại kết quả đã lưu.
- Recovery không tạo retry burst vượt capacity.
- Business invariant, acknowledged work và side effect được đối soát.
- SLI/SLO, RTO/RPO và stable recovery window đáp ứng mục tiêu.

### Điều kiện dừng

- Duplicate payment/order/reservation hoặc side effect không thể đảo ngược.
- Acknowledged operation bị mất.
- Journal và business state lệch mà không thể reconcile.
- Stale owner vẫn ghi được sau fencing.
- Recovery tạo tải vượt guardrail.
- Idempotency store không sẵn sàng nhưng service vẫn thực hiện side effect.
- Unknown outcome vượt safety threshold.
- Evidence không đủ để xác định commit state.

Dừng test khi có nguy cơ tạo side effect thật hoặc làm mất dữ liệu. Chỉ chạy trên fixture/provider sandbox và tài nguyên được cô lập; không dùng dữ liệu hay giao dịch production để tạo crash window.

## 24. Checklist kiểm thử chống xử lý lặp sau restart

- [ ] Logical operation ID được tạo trước attempt đầu và giữ qua restart.
- [ ] Idempotency key có scope và retention rõ.
- [ ] Payload hash phát hiện key reuse với request khác.
- [ ] Claim operation là atomic trên nhiều instance.
- [ ] Operation journal có state machine và transition có điều kiện.
- [ ] Side effect và journal được commit cùng transaction nếu có thể.
- [ ] External side effect có provider idempotency hoặc reconciliation.
- [ ] Crash sau commit trước response trả lại kết quả cũ.
- [ ] Crash sau commit trước ACK được inbox/deduplication bảo vệ.
- [ ] Publish sau outbox commit chịu được crash trước mark published.
- [ ] Lease có fencing để chặn stale worker.
- [ ] Recovery không replay mù mọi IN_PROGRESS/OUTCOME_UNKNOWN.
- [ ] Duplicate cùng key trả result/pending theo contract.
- [ ] Duplicate khác payload bị từ chối.
- [ ] Retention bao phủ retry, redelivery, redrive và DR replay.
- [ ] Metric tách logical operations khỏi attempts.
- [ ] Có fault injection tại từng transaction/ACK/response boundary.
- [ ] Không có duplicate/missing side effect sau restart.
- [ ] Business state, journal, broker và provider được đối soát.
- [ ] RTO/RPO và stable recovery window có evidence.

## 25. Ghi nhớ

Sau process crash, caller không nhận được response không có nghĩa thao tác chưa thành công. Cửa sổ nguy hiểm nhất là side effect đã commit nhưng ACK hoặc response chưa được ghi nhận. Retry khi đó có thể tạo duplicate nếu hệ thống không giữ logical operation identity và trạng thái bền vững.

Hãy dùng idempotency key ổn định, atomic claim, durable operation journal, inbox/outbox và reconciliation theo đúng transaction boundary. Khi outcome unknown, tra cứu hoặc deduplicate trước khi thực hiện lại; khi dùng lease, bảo vệ side effect bằng fencing. Kiểm thử crash ở các điểm trước/sau commit, publish và ACK, rồi đối soát business state cùng evidence. Chỉ kết luận đạt khi mỗi logical operation có đúng hiệu ứng nghiệp vụ theo contract, acknowledged work không mất và service phục hồi trong SLI/SLO, RTO/RPO đã định.
