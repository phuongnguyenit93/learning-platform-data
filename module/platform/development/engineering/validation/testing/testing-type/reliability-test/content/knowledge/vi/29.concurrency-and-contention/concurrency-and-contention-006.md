# Hủy và retry đồng thời trên cùng một nghiệp vụ

*Chương: Đồng thời và tranh chấp*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, một failure mode quan trọng xuất hiện khi hệ thống nhận yêu cầu hủy một nghiệp vụ cùng lúc với yêu cầu retry cho chính nghiệp vụ đó. Hai yêu cầu có thể đến từ hai request HTTP, hai tab trình duyệt, một client và một worker nền, hoặc hai instance đang xử lý cùng một message. Nếu không có quy tắc phối hợp, hệ thống có thể vừa đánh dấu thao tác đã hủy vừa thực hiện tác dụng phụ của lần retry; có thể hoàn tất nghiệp vụ sau khi caller nghĩ rằng nó đã bị hủy; hoặc tạo hai tác dụng phụ vì lần chạy đầu đã commit nhưng response bị mất.

Ví dụ, người dùng gửi yêu cầu tạo đơn hàng. Client chờ quá lâu nên gửi retry. Cùng lúc, người dùng bấm Hủy. Request đầu có thể vẫn đang chạy ở server; retry có thể đến một instance khác; lệnh hủy có thể cập nhật trạng thái ở database trước hoặc sau lần commit. Nếu mỗi request được coi là một nghiệp vụ độc lập, hệ thống có thể tạo hai đơn hàng, tạo đơn rồi vẫn trả trạng thái đã hủy, hoặc bỏ sót việc hủy vì worker không quan sát thấy yêu cầu mới.

Điểm cốt lõi là **hủy một lần thực thi (attempt)** khác với **hủy ý định nghiệp vụ (logical operation)**. Retry là một attempt mới của cùng một ý định; cancel là một yêu cầu thay đổi trạng thái của ý định đó. Hệ thống phải xác định trạng thái cuối có thể giải thích, bảo đảm tác dụng phụ tuân theo contract và cho phép truy vấn kết quả khi caller mất kết nối.

Bài học này hướng dẫn mô hình hóa vòng đời operation, thiết lập thứ tự giữa cancel và retry, dùng idempotency key, transaction, compare-and-swap, lease và fencing token, xử lý kết quả không rõ sau timeout, phối hợp với queue và dependency bên ngoài, đồng thời thiết kế test tái hiện race condition và kiểm chứng invariant dữ liệu.

## 1. Phân biệt operation, attempt, retry và cancel

**Logical operation** là một ý định nghiệp vụ duy nhất, ví dụ tạo đơn hàng, thanh toán payment intent, đặt chỗ, chuyển tiền hoặc cấp phát tài nguyên. Operation có định danh ổn định xuyên suốt các lần gửi lại. Nếu client retry vì không nhận response, ý định nghiệp vụ vẫn là operation cũ.

**Attempt** là một lần thực thi cụ thể. Một operation có thể có nhiều attempt do retry, worker restart hoặc message redelivery. Mỗi attempt có attempt ID riêng để quan sát, nhưng tất cả attempt của cùng ý định phải liên kết về cùng operation ID và idempotency key. Không dùng attempt ID làm idempotency key cho tác dụng phụ; nếu mỗi retry có key mới, provider có thể thực hiện tác dụng phụ lần nữa.

**Retry** là việc thử lại cùng một logical operation khi lần trước gặp lỗi có thể phục hồi hoặc kết quả chưa rõ. Retry phải giữ operation ID/idempotency key ổn định, cùng business intent, payload có ý nghĩa, authorization context và deadline tổng hoặc retry budget. Nếu payload thay đổi như số tiền hoặc tài khoản nhận, đó có thể là ý định mới và cần key mới.

**Cancel** là yêu cầu ngăn operation tiếp tục hoặc dừng các bước còn có thể dừng. Cancel có thể đến trước khi operation bắt đầu, trong lúc đang chạy, sau khi side effect đã commit hoặc sau khi operation hoàn tất. Một API trả về “đã nhận yêu cầu hủy” không nhất thiết có nghĩa operation đã terminal cancelled. Cần phân biệt cancel requested, cancellation pending và cancelled.

| Khái niệm | Phạm vi | Định danh | Mục đích |
|---|---|---|---|
| Logical operation | Một ý định nghiệp vụ | Operation ID/idempotency key | Bảo vệ một kết quả duy nhất |
| Attempt | Một lần thực thi | Attempt ID | Theo dõi retry và lỗi |
| Retry | Attempt tiếp theo của cùng ý định | Giữ operation key | Phục hồi sau lỗi tạm thời |
| Cancel request | Yêu cầu đổi trạng thái | Cancellation ID hoặc operation ID | Ngăn bước tiếp theo |
| Compensation | Nghiệp vụ bù sau commit | Compensation ID | Khôi phục trạng thái được chấp nhận |

## 2. Xác định semantics của hủy

Không có một quy tắc hủy phù hợp cho mọi nghiệp vụ. Nhóm phải mô tả rõ điều gì có thể dừng và điều gì đã trở thành không thể đảo ngược.

### 2.1. Cancel best-effort

Với một số tác vụ, cancel chỉ là yêu cầu best-effort. Worker kiểm tra cờ hủy tại các checkpoint an toàn và dừng trước bước tiếp theo. Nếu đang ở trong đoạn không thể ngắt, operation có thể hoàn tất trước khi lệnh hủy được áp dụng.

Ví dụ: dừng tạo báo cáo trước khi publish file; dừng batch trước khi ghi batch tiếp theo; ngừng gửi request mới đến dependency; dừng xử lý file trước khi công bố artifact. API cần trả cancel requested hoặc cancellation pending, không khẳng định đã hủy xong.

### 2.2. Cancel có bảo đảm trước commit

Với operation có transaction boundary nội bộ, có thể bảo đảm rằng nếu cancel thắng quyền chuyển trạng thái trước commit thì business transaction sẽ không commit. Điều này đòi hỏi cancel và commit phối hợp trên cùng một trạng thái được serialize, chẳng hạn row lock, version check hoặc transaction.

Bảo đảm này chỉ áp dụng cho tác dụng phụ nằm trong transaction boundary đó. Nếu service đã gọi payment provider hoặc gửi email bên ngoài, rollback database không tự thu hồi tác dụng phụ bên ngoài.

### 2.3. Cancel sau commit

Sau khi tác dụng phụ đã commit, không thể giả vờ rằng nó chưa xảy ra. Hành vi có thể là trả already completed, tạo operation bù như refund/release reservation, chuyển manual review hoặc từ chối cancel theo contract. Compensation là một nghiệp vụ mới liên kết với operation gốc; nó có thể thất bại hoặc chỉ khôi phục một phần.

Với từng operation, xác định điểm bắt đầu xử lý, điểm bắt đầu side effect, điểm commit nội bộ, điểm provider xác nhận, điểm trả kết quả, thời điểm còn có thể compensation và thời điểm cancel phải trả already completed.

## 3. Mô hình trạng thái operation

Một state machine tham khảo:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING
    ACCEPTED --> CANCELLED
    RUNNING --> CANCEL_REQUESTED
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> OUTCOME_UNKNOWN
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    CANCEL_REQUESTED --> OUTCOME_UNKNOWN
    OUTCOME_UNKNOWN --> SUCCEEDED
    OUTCOME_UNKNOWN --> FAILED
    OUTCOME_UNKNOWN --> CANCELLED
    FAILED --> RETRY_WAIT
    RETRY_WAIT --> RUNNING
    RETRY_WAIT --> CANCELLED
    SUCCEEDED --> COMPENSATION_PENDING
    COMPENSATION_PENDING --> COMPENSATED
    COMPENSATION_PENDING --> COMPENSATION_FAILED
~~~

Ý nghĩa trạng thái terminal:
- **SUCCEEDED:** tác dụng phụ nghiệp vụ theo contract đã hoàn tất.
- **FAILED:** operation kết thúc thất bại và không còn retry tự động.
- **CANCELLED:** hệ thống xác nhận không còn tác dụng phụ đang được phép tiếp tục trong phạm vi cancel contract.
- **COMPENSATED:** nghiệp vụ bù hoàn tất theo contract.
- **MANUAL_REVIEW:** cần người có thẩm quyền xử lý kết quả không thể tự xác định.

Không coi CANCEL_REQUESTED là terminal. Đây là trạng thái trung gian cho biết yêu cầu hủy đã được ghi nhận nhưng worker/coordinator còn phải dừng và xác minh.

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái kế tiếp | Hành động |
|---|---|---|---|---|
| ACCEPTED | Start | Chưa bị hủy | RUNNING | Claim lease/attempt |
| ACCEPTED | Cancel | Chưa có worker | CANCELLED | Ngăn dispatch |
| RUNNING | Cancel | Chưa qua commit boundary | CANCEL_REQUESTED | Ghi cancel flag/version |
| RUNNING | Commit | Commit thắng thứ tự serialize | SUCCEEDED | Lưu kết quả |
| RUNNING | Timeout không rõ | Chưa biết dependency commit chưa | OUTCOME_UNKNOWN | Reconcile |
| RUNNING | Transient failure | Còn retry budget, chưa bị hủy | RETRY_WAIT | Schedule retry |
| RETRY_WAIT | Cancel | Retry chưa bắt đầu | CANCELLED | Tombstone |
| RETRY_WAIT | Retry due | Operation còn active | RUNNING | Tạo attempt |
| CANCEL_REQUESTED | Worker stopped | Không còn side effect unknown | CANCELLED | Xác nhận hủy |
| CANCEL_REQUESTED | Commit đã thắng | Side effect hoàn tất | SUCCEEDED | Báo hoàn tất |
| OUTCOME_UNKNOWN | Reconcile | Provider/database xác nhận commit | SUCCEEDED | Lưu kết quả |
| OUTCOME_UNKNOWN | Reconcile | Xác nhận không commit | CANCELLED hoặc FAILED | Theo policy |

Transition phải được kiểm tra nguyên tử. Không cho phép hai worker cùng đọc RUNNING rồi mỗi worker tự quyết định trạng thái cuối khác nhau. Một response đến muộn hoặc worker cũ cũng không được ghi đè state mới hơn.

## 4. Xác định thứ tự thắng giữa cancel và retry

Cancel và retry có thể cạnh tranh ở nhiều thời điểm:

| Thời điểm cancel đến | Retry đang ở đâu | Kết quả cần xác định |
|---|---|---|
| Trước khi retry được schedule | Attempt trước fail transient | Không tạo lịch mới |
| Sau khi schedule, trước khi worker claim | Retry nằm trong queue | Tombstone ngăn claim |
| Sau khi worker claim, trước side effect | Attempt mới bắt đầu | Worker kiểm tra cancel |
| Trong dependency call | Kết quả call chưa rõ | Propagate cancel, rồi reconcile |
| Sau dependency commit, trước response | Side effect có thể xong | Không báo cancelled nếu commit thắng |
| Sau operation success | Không còn việc retry | Already completed hoặc compensation |
| Worker cũ lease hết hạn | Worker mới có thể claim | Fencing ngăn worker cũ commit |

### 4.1. Linearization point

Linearization point là thời điểm logic mà hệ thống coi một sự kiện đã có hiệu lực theo thứ tự duy nhất. Có thể chọn transaction commit cập nhật operation state và business effect, compare-and-swap thành công sang CANCEL_REQUESTED, ghi command vào durable operation log hoặc ghi cancel tombstone với version tăng đơn điệu.

Nếu cancel và commit nằm ở hai database hoặc một bên ở provider ngoài, cần protocol phối hợp hoặc trạng thái OUTCOME_UNKNOWN. Không giả định hai hệ thống có transaction nguyên tử chung.

### 4.2. Serialize bằng row lock hoặc optimistic version

Pessimistic locking khóa operation row, kiểm tra trạng thái, thực hiện quyết định và commit. Cancel và worker commit phải đi qua cùng row/lock. Cách này tạo thứ tự rõ nhưng cần timeout và không nên giữ lock khi gọi network.

Optimistic concurrency cập nhật với điều kiện version/state hiện tại. Chỉ một bên có thể cập nhật thành công; bên còn lại đọc lại state mới.

~~~sql
UPDATE operations
SET state = 'CANCEL_REQUESTED',
    version = version + 1,
    cancel_requested_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state IN ('ACCEPTED', 'RUNNING', 'RETRY_WAIT')
  AND version = :expected_version;
~~~

Nếu affected row count bằng 1, cancel đã thắng transition đó. Nếu bằng 0, đọc lại state để phân biệt operation đã thành công, đã hủy, đang ở version khác hay không tồn tại.

### 4.3. Không giữ lock qua network call

Không khóa operation row, gọi payment provider qua network trong transaction dài rồi mới commit. Điều đó giữ lock, tăng contention, gây timeout và không bảo đảm provider/database commit nguyên tử.

Thay vào đó, ghi intent bền vững, dùng idempotency key ở provider, lưu trạng thái đang xử lý, thực hiện call ngoài transaction rồi cập nhật kết quả bằng transition có version/fencing. Nếu kết quả không rõ, chuyển OUTCOME_UNKNOWN và reconcile.

## 5. Idempotency bảo vệ cùng nghiệp vụ qua nhiều attempt

Idempotency key đại diện cho một ý định nghiệp vụ. Server lưu key cùng operation ID, request fingerprint, state, kết quả, version, thời điểm cập nhật, retention deadline và business reference. Nếu key tồn tại với payload khác, từ chối hoặc trả conflict theo API contract.

Mỗi attempt có attempt ID, start/end time, worker/instance, retry number, error class, deadline và dependency request reference. Operation key vẫn giữ nguyên. Khi operation đã hoàn tất, retry cùng key nhận lại kết quả đã lưu, không thực hiện side effect lần nữa.

Khi attempt muốn chạy, nó cần claim operation nguyên tử: state cho phép chạy, chưa có cancel request thắng, không có worker lease hợp lệ khác, retry budget chưa hết, payload fingerprint khớp và version được tăng hoặc lease epoch mới được cấp. Nếu claim thất bại, worker không được tiếp tục side effect; phải đọc state mới và kết thúc attempt phù hợp.

Idempotency record không được xóa quá sớm. Retention phải dài hơn retry window, queue delay/redelivery, outage window, provider reconciliation và thời gian caller có thể gửi lại request. Nghiệp vụ giá trị cao có thể cần business uniqueness lâu dài hoặc ledger thay vì TTL ngắn.

## 6. Hủy retry đang chờ trong queue hoặc scheduler

Cancel API gọi delete message có thể thành công trước khi worker claim, không tìm thấy message đã chuyển, thất bại do queue không hỗ trợ xóa, chỉ xóa một bản duplicate hoặc không ngăn được worker đã nhận message. Vì vậy, xóa message là tối ưu hóa, không phải hàng rào correctness duy nhất.

Lưu cancellation state trong operation record hoặc tombstone bền vững. Khi worker nhận retry message, trước side effect cần kiểm tra operation còn active không, version message có khớp không, cancel đã được ghi chưa, lease/epoch còn hợp lệ không và operation đã terminal chưa. Message cũ đến sau cancel phải bị bỏ qua và ghi nhận stale delivery.

Retry message nên mang operation ID, idempotency key/reference, retry generation hoặc operation version, attempt number, scheduled time, deadline và correlation ID. Khi cancel tăng operation version, message cũ trở thành stale.

Nếu scheduler và cancel API dùng hai kho khác nhau, scheduler có thể publish retry dựa trên state cũ sau khi cancel đã commit. Durable tombstone và check trước side effect vẫn phải ngăn message cũ. Có thể dùng outbox/transactional scheduling để state và scheduling intent có một điểm commit rõ ràng.

## 7. Hủy khi attempt đang chạy

Worker cần kiểm tra cancel flag tại các checkpoint an toàn: trước khi gọi dependency, sau khi nhận response, trước khi bắt đầu transaction, trước khi commit, trước khi publish event, trước khi schedule retry và giữa các batch item.

Cancellation token hoặc signal chỉ yêu cầu component dừng. Nó không tự đảm bảo network request đã dừng ở remote server, database transaction đã rollback, provider chưa commit, message đã trả về queue hay side effect không xảy ra. Sau khi gửi cancel signal, cần biết component có hỗ trợ cancel thực sự không, kết quả có thể unknown không và cần reconciliation nào.

Định nghĩa operation deadline, attempt timeout, cancel acknowledgement timeout, cleanup deadline và reconciliation deadline. Attempt timeout thường nhỏ hơn operation deadline; retry không được đặt lại deadline tổng vô hạn. Cancel có thể được ghi nhận ngay nhưng việc dừng và cleanup cần thêm thời gian.

Không hủy thread tùy tiện giữa critical section. Đặt checkpoint trước transaction, sau đơn vị commit nguyên tử, sau checkpoint, sau khi release lock/lease và trước side effect không thể đảo ngược. Dùng rollback hoặc compensation theo contract, không chỉ dừng thread.

## 8. Xử lý kết quả không rõ sau timeout

Timeout không chứng minh operation chưa xảy ra. Request có thể chưa đến server, server vẫn đang xử lý, server đã commit nhưng response mất, provider đã hoàn tất nhưng callback chưa đến hoặc proxy reset kết nối. Vì vậy timeout không phải trạng thái FAILED; dùng OUTCOME_UNKNOWN/pending cho đến khi có bằng chứng.

Khi client không biết kết quả:
1. Gửi lại cùng idempotency key.
2. Server đọc operation record.
3. Nếu SUCCEEDED, trả kết quả đã lưu.
4. Nếu RUNNING, trả trạng thái đang xử lý.
5. Nếu CANCEL_REQUESTED, không tạo attempt mới.
6. Nếu CANCELLED, trả trạng thái đã hủy.
7. Nếu OUTCOME_UNKNOWN, reconcile trước side effect mới.
8. Nếu FAILED transient và còn retry budget, schedule attempt theo policy.

Cancel đến khi outcome chưa rõ là trường hợp nguy hiểm. Không đánh dấu CANCELLED chỉ vì client không nhận response; không retry với key mới; không xóa operation record; không gửi compensation khi chưa biết side effect gốc có tồn tại.

Ghi cancel intent, chặn attempt mới và tra provider/database bằng idempotency key hoặc transaction reference. Nếu đã commit, chuyển SUCCEEDED và áp dụng cancel-after-success policy. Nếu chắc chắn chưa commit, chuyển CANCELLED hoặc cho retry theo contract. Nếu vẫn không xác định, giữ OUTCOME_UNKNOWN và chuyển manual review khi vượt deadline.

Cung cấp API query theo operation ID, gồm state, version, created/updated time, attempt count, result reference, cancel requested time, retry scheduled time và outcome uncertainty. Status API phải đọc từ nguồn có consistency phù hợp; cache stale có thể báo sai state.

## 9. Transaction và side effect trong cùng database

Nếu operation state và business effect cùng một database, có thể đặt chúng trong một transaction:
1. Lock hoặc kiểm tra version operation.
2. Xác minh state còn cho phép commit.
3. Ghi business effect.
4. Cập nhật operation thành SUCCEEDED.
5. Commit.

Cancel cũng cập nhật operation state qua cùng cơ chế serialize. Khi commit và cancel tranh chấp, database quyết định thứ tự bằng lock/transaction commit.

~~~sql
BEGIN;

SELECT state, version, cancel_requested
FROM operations
WHERE operation_id = :operation_id
FOR UPDATE;

-- Verify state is RUNNING and cancellation has not won.

INSERT INTO orders (order_id, operation_id, customer_id, amount)
VALUES (:order_id, :operation_id, :customer_id, :amount)
ON CONFLICT (operation_id) DO NOTHING;

UPDATE operations
SET state = 'SUCCEEDED',
    version = version + 1,
    result_ref = :order_id,
    completed_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state = 'RUNNING'
  AND cancel_requested = FALSE;

-- Abort the transaction if the guarded update did not affect one row.

COMMIT;
~~~

Đây là pseudocode; cú pháp và locking cần điều chỉnh theo engine. Nếu guarded update không thành công, transaction phải rollback business insert. Unique constraint trên operation ID là lớp bảo vệ bổ sung.

Cancel có thể khóa operation row; nếu ACCEPTED/RETRY_WAIT thì chuyển CANCELLED; nếu RUNNING thì chuyển CANCEL_REQUESTED và tăng version; nếu SUCCEEDED thì trả already completed hoặc tạo compensation; nếu terminal thì trả state hiện tại idempotently.

Application-level check trước insert có thể race: hai worker cùng đọc “chưa tồn tại” rồi cùng insert. Dùng unique constraint hoặc invariant ở database để bảo vệ quyết định cuối.

## 10. Side effect ở hệ thống bên ngoài

Database transaction nội bộ không thể rollback side effect bên ngoài như payment provider, email service, inventory service hoặc object store. Cancel trong lúc call đang chạy có thể đến sau khi provider đã hoàn tất.

Cần provider idempotency key nếu hỗ trợ, provider request/reference ID, durable operation state, outbox cho command/event, status lookup/reconciliation, compensation và manual review cho outcome không thể xác định.

Một saga có thể gồm ghi intent, reserve inventory, authorize payment, create shipment và mark order confirmed. Nếu cancel đến sau reserve, có thể release reservation; sau authorization có thể void; sau capture cần refund; sau giao hàng có thể không thể cancel. Mỗi bước cần forward action, idempotency key, compensation action/key, retry policy, state, timeout và reconciliation rule.

Nếu cancel cần chuyển đến worker/service khác, ghi operation state và cancel event trong cùng transaction qua outbox. Publisher gửi event ít nhất một lần; consumer dedup theo event ID/version và kiểm tra current operation state trước side effect. Cancel event cũ không được ghi đè version mới.

Nếu provider đã commit nhưng response mất và cancel đến trước callback, service phải tra cứu provider bằng reference/key. Nếu charge tồn tại, không đánh dấu CANCELLED. Chuyển state theo bằng chứng và bắt đầu compensation nếu policy yêu cầu.

## 11. Lease, fencing token và worker cũ

Một worker có thể giữ lease, bị pause lâu, lease hết hạn và worker khác claim operation. Worker cũ sau đó tiếp tục chạy. Lease đơn thuần không ngăn stale worker commit.

Mỗi lần claim cấp epoch/token tăng đơn điệu. Mọi write phải mang token hiện tại; storage hoặc service nhận write từ token cũ phải từ chối. Ví dụ worker A nhận epoch 41 rồi pause; B nhận epoch 42 và thực hiện operation; A thức dậy gửi commit epoch 41 và bị từ chối.

Fencing chỉ có tác dụng nếu điểm ghi cuối cùng kiểm tra token. Khi cancel, tăng operation version hoặc fencing epoch, đánh dấu retry message cũ stale, yêu cầu worker dừng, không cấp lease mới cho operation terminal và reconcile side effect đã gửi trước cancel.

## 12. API contract và retry policy

Một API có thể cung cấp submit với idempotency key, retry cùng operation bằng cùng key, cancel theo operation ID, query status và compensation sau success nếu được phép. Không tạo retry key mới cho cùng business intent và không xóa operation record khi cancel.

| Response concept | Ý nghĩa |
|---|---|
| Accepted / 202 | Cancel được ghi nhận; chưa xác nhận terminal |
| Cancelled | Operation đã dừng theo cancel contract |
| Already succeeded | Commit thắng trước cancel |
| Already cancelled | Cancel lặp lại; state terminal đã tồn tại |
| Cancellation pending | Worker/dependency đang dừng hoặc outcome đang được xác minh |
| Conflict | Payload/version/state không cho phép thao tác |
| Outcome unknown | Cần reconciliation trước khi kết luận |

Gửi cancel nhiều lần cho cùng operation phải an toàn, không tạo nhiều cancellation workflow hoặc compensation. Kiểm tra caller có quyền hủy operation cụ thể; ghi actor, thời điểm, lý do và correlation ID vào audit.

Chỉ retry lỗi transient. Timeout/outcome unknown cần reconcile trước khi tạo side effect mới. Với 429, tôn trọng Retry-After; với 5xx transient dùng backoff/jitter; validation/authorization thường không retry nguyên trạng; cancel requested không schedule retry mới. Giới hạn attempt, deadline tổng, concurrency, queue capacity, retry amplification và thời gian reconciliation. Không reset retry budget khi process restart.

Khi operation đã CANCELLED, không schedule attempt mới; worker stale dừng trước side effect; redelivery được skip theo protocol sau khi xác minh tombstone; API retry trả state CANCELLED. Ý định mới phải có operation ID/key mới.

## 13. Kịch bản race cần kiểm thử

Đặt barrier tại các điểm: sau khi tạo operation trước claim; sau claim trước side effect; sau khi gửi dependency request trước response; sau provider commit trước khi lưu kết quả; sau schedule retry trước khi worker nhận; sau cancel commit trước khi publish event; sau lease expiry trước khi worker cũ tiếp tục; sau business commit trước response cho client.

Dùng barrier, latch, test hook hoặc fake dependency có thể điều khiển. Tránh sleep cố định để đoán thread đang ở đúng vị trí.

| ID | Trình tự | Điều cần xác minh |
|---|---|---|
| CR-01 | Cancel trước worker claim; retry message đã có | Không side effect |
| CR-02 | Worker claim; cancel trước side effect | Worker dừng, state CANCELLED |
| CR-03 | Cancel và commit cạnh tranh | Một transition thắng theo linearization rule |
| CR-04 | Commit xong; response mất; client retry | Trả cùng result, không duplicate |
| CR-05 | Timeout; retry và cancel cùng lúc | State nhất quán, không tạo attempt sau cancel |
| CR-06 | Cancel event đến trước retry message | Retry message cũ bị bỏ qua |
| CR-07 | Retry message đến trước cancel event | Worker đọc durable cancel state |
| CR-08 | Worker A lease hết hạn; B claim; A thức dậy | Fencing từ chối A |
| CR-09 | Provider commit; cancel trước callback | Reconcile thành success/compensation |
| CR-10 | Cancel lặp nhiều lần | Một cancellation intent |
| CR-11 | Crash sau cancel commit trước publish | Outbox phát lại, không hồi sinh operation |
| CR-12 | Crash sau business commit trước response | Retry không duplicate |
| CR-13 | Cancel khi retry backoff | Scheduler không chạy attempt sau |
| CR-14 | Cancel sau success | Already succeeded hoặc compensation |
| CR-15 | Payload khác dùng cùng key | Conflict, không đổi operation gốc |
| CR-16 | Retry muộn sau retention | Policy ngăn duplicate hoặc nêu giới hạn |
| CR-17 | Retry budget cạn và cancel đồng thời | Không schedule thêm attempt |
| CR-18 | Restart và replay queue | Tombstone được giữ |
| CR-19 | Cancel và authorization race | Chỉ actor có quyền thay đổi |
| CR-20 | High concurrency burst | Không duplicate, state hợp lệ |

Với mỗi scenario, chạy nhiều lần với seed ghi lại, thay đổi thứ tự barrier, concurrency và số instance, restart worker ở điểm đã chọn, mất response/ack có kiểm soát và lưu operation/attempt/fault ID. Một lần pass không chứng minh race không tồn tại; kết hợp deterministic schedule, stress test và invariant database.

## 14. Ví dụ thực tế

### 14.1. Tạo đơn hàng

Client gửi operation tạo đơn với idempotency key K. Server bắt đầu xử lý nhưng response chậm. Client retry cùng K; người dùng bấm Hủy; hai instance nhận retry và cancel gần như đồng thời.

Yêu cầu:
- Một operation record duy nhất cho K.
- Hai request submit không tạo hai order.
- Cancel được serialize với commit.
- Nếu cancel thắng trước commit, không tạo order.
- Nếu order commit thắng, cancel trả already succeeded hoặc bắt đầu compensation.
- Retry không tạo operation mới.
- Worker cũ không ghi state sau version mới.
- Caller query được trạng thái cuối.

Assertion: count operation theo K bằng 1; count order theo operation ID tối đa bằng 1; nếu state CANCELLED thì không có side effect ngoài contract; nếu order đã commit thì state không được là CANCELLED; retry trả cùng order reference nếu thành công; cancel response phân biệt pending với terminal.

### 14.2. Thanh toán bên ngoài

Service gửi charge đến provider. Provider đã charge nhưng response timeout. Client retry và cancel gần như đồng thời. Hành vi sai là retry với key mới tạo charge thứ hai, rồi service đánh dấu CANCELLED trước khi callback đến.

Hành vi mong đợi:
- Mọi attempt cùng payment dùng provider idempotency key ổn định nếu provider hỗ trợ.
- Cancel intent chặn attempt mới.
- Service query provider trước khi kết luận.
- Nếu charge đã commit, payment state phản ánh sự thật.
- Refund là operation riêng với key riêng.
- Reconciliation đối chiếu provider transaction và ledger.
- Outcome unknown được giữ đến khi xác minh.

Assertion: tối đa một charge theo contract; refund không trùng; ledger khớp provider; cancel không che giấu charge thành công; mọi operation có audit trail.

## 15. Restart, redelivery và replay

Không chỉ lưu cancel flag trong memory. Sau restart phải khôi phục operation state/version, idempotency key và payload fingerprint, cancel tombstone, retry schedule/generation, attempt inventory, lease/fencing epoch, provider references, outbox/inbox và reconciliation status.

Khi consumer nhận retry message:
1. Đọc operation record.
2. Kiểm tra terminal/cancel state.
3. Kiểm tra message version.
4. Claim lease/epoch nếu operation còn active.
5. Kiểm tra idempotency trước side effect.
6. Thực hiện hoặc bỏ qua.
7. Commit state và inbox record theo transaction boundary.

Khi replay event sau restore, giữ operation ID/key và cancellation tombstone; kiểm tra event version/sequence; reconcile provider side effect; không replay retry event cũ cho operation terminal; đối chiếu business effect trước replay. Retention của tombstone phải bao phủ queue retention, redelivery và disaster recovery window.

## 16. Observability và SLI/SLO

Log có cấu trúc nên ghi operation ID, attempt ID, idempotency key reference/hash, cancellation request ID, state trước/sau, version/fencing epoch, worker/instance, retry number/scheduled time, dependency request reference, commit/result reference, error class, outcome classification và trace ID. Không ghi secret hoặc payload nhạy cảm.

| Metric | Mục đích |
|---|---|
| operation_cancel_requests_total | Số yêu cầu cancel |
| operation_cancelled_total | Số operation terminal cancelled |
| operation_cancel_pending | Số operation đang chờ dừng |
| operation_cancel_latency_seconds | Thời gian từ cancel đến terminal outcome |
| operation_retry_attempts_total | Tổng attempt retry |
| operation_retry_after_cancel_total | Retry message đến sau cancel |
| operation_duplicate_suppressed_total | Duplicate bị dedup |
| operation_outcome_unknown | Operation cần reconciliation |
| operation_stale_worker_rejected_total | Commit bị từ chối do fencing/version |
| operation_compensation_total | Compensation workflow |
| operation_state_conflict_total | Transition conflict |
| operation_retry_queue_age_seconds | Tuổi retry message |
| operation_idempotency_conflict_total | Key dùng với payload khác |

Tránh label operation ID/attempt ID trên metrics vì cardinality cao; dùng log/trace cho định danh chi tiết.

Alert có thể dựa trên cancel pending vượt thời gian, retry sau cancel tăng bất thường, outcome unknown quá deadline, stale worker rejection tăng, idempotency conflict, duplicate effect, compensation backlog và cancel latency/SLO vi phạm.

SLI có thể đo tỷ lệ operation có outcome xác định trong deadline, duplicate effect trên retry, cancel terminal trong budget, cancel pending quá hạn, unknown cần manual review, stale retry bị ngăn và queue recovery time. Định nghĩa mẫu số rõ ràng. Không đặt mục tiêu mọi cancel đều thành công nếu contract cho phép commit thắng trước cancel. SLO phải phản ánh semantics: cancel accepted trước commit boundary ngăn side effect trong phạm vi; mọi cancel có state cuối hoặc outcome rõ trong thời hạn; không duplicate effect; outcome unknown được reconcile trong deadline; retry amplification nằm trong budget.

## 17. Test harness và fault injection

Harness nên có client tạo submit/retry/cancel với operation ID ổn định, controllable worker/scheduler, fake dependency hỗ trợ delay và commit-then-drop-response, barrier/latch, database query fixture, queue test namespace, trace/metric collector, fault ID/seed và cleanup có kiểm tra.

Inject fault trước claim, sau claim trước side effect, sau side effect trước commit nội bộ, sau commit trước response, sau retry schedule trước publish, sau publish trước ack, sau cancel commit trước event delivery, sau lease expiry trước worker cũ tiếp tục, trong provider callback/reconciliation và trong restart/replay.

~~~text
given operation K is RUNNING at version 7
pause worker A immediately before the business commit
start a retry request using the same idempotency key K
start a cancel request for operation K
release the cancel transition
resume worker A
assert that worker A cannot commit using stale version 7
query the operation record
assert that the final state matches the defined winner
assert that business effects satisfy the uniqueness invariant
~~~

Thứ tự barrier phải xác định. Chạy permutation để kiểm tra cả trường hợp cancel thắng và commit thắng. Chạy ít nhất hai worker/instance để kiểm tra shared state, lease expiry, fencing, queue redelivery, cache stale, event ordering và concurrent API requests. Test một thread trong một process có thể bỏ sót race liên instance.

## 18. Mẫu đặc tả test cancel/retry

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  operation_type: "<business-operation>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"

operation:
  operation_id: "<stable-operation-id>"
  idempotency_key_ref: "<safe-key-reference>"
  request_fingerprint: "<canonical-payload-hash>"
  initial_state: "ACCEPTED"
  expected_terminal_states: ["CANCELLED", "SUCCEEDED"]
  state_version_before: "<version>"

attempts:
  - attempt_id: "<attempt-1>"
    retry_number: 0
    worker: "<instance-reference>"
    started_at_utc: "<timestamp>"
    outcome: "<success-failure-timeout-unknown>"
  - attempt_id: "<attempt-2>"
    retry_number: 1
    worker: "<instance-reference>"
    started_at_utc: "<timestamp>"
    outcome: "<observed-outcome>"

cancellation:
  cancellation_id: "<unique-cancel-id>"
  requested_at_utc: "<timestamp>"
  actor_reference: "<authorized-principal>"
  expected_semantics: "<best-effort-before-commit-or-compensation>"
  acknowledged_at_utc: "<timestamp>"
  terminal_at_utc: "<timestamp-or-unknown>"

concurrency:
  barrier_points: ["<before-claim>", "<before-commit>"]
  event_order: ["<cancel>", "<retry>", "<resume-worker>"]
  worker_count: "<count>"
  lease_epoch: "<version>"
  fencing_enabled: true

fault:
  type: "<delay-drop-response-crash-redelivery>"
  target: "<component-reference>"
  trigger: "<deterministic-trigger>"
  duration: "<bounded-duration>"
  fault_id: "<unique-fault-id>"

expected:
  max_business_effects_per_operation: 1
  retry_after_terminal_cancel: 0
  stale_worker_commits: 0
  unknown_outcome_deadline: "<duration>"
  duplicate_effects: 0
  state_transition_invariant: "<defined-rule>"

evidence:
  operation_history: "<artifact-reference>"
  attempt_traces: "<artifact-reference>"
  cancellation_audit: "<artifact-reference>"
  retry_queue_events: "<artifact-reference>"
  transaction_inventory: "<artifact-reference>"
  business_reconciliation: "<artifact-reference>"
  metrics: "<dashboard-or-query-reference>"

assessment:
  result: "pass | fail | inconclusive"
  final_state: "<observed-state>"
  business_effect_count: "<observed-count>"
  cancel_latency: "<duration-or-unavailable>"
  rto_observed: "<duration-or-not-applicable>"
  limitations: ["<evidence-gap>"]
~~~

Các trường chưa xác minh cần ghi unknown/unavailable cùng lý do. Không điền pass chỉ vì API cancel trả 202 hoặc retry trả 200.

## 19. Những sai lầm thường gặp

- **Coi cancel là rollback:** side effect đã commit có thể không đảo ngược được. Định nghĩa compensation hoặc already completed.
- **Coi timeout là thất bại:** server/provider có thể đã commit. Tra cứu operation trước khi retry.
- **Tạo idempotency key mới mỗi lần retry:** cùng ý định có thể tạo nhiều tác dụng phụ. Giữ key ổn định.
- **Dùng attempt ID làm operation ID:** retry trở thành operation mới. Tách hai loại ID.
- **Chỉ xóa retry message khỏi queue:** worker có thể đã nhận message. Dùng durable cancel state.
- **Chỉ lưu cancel flag trong memory:** restart làm mất yêu cầu hủy. Persist operation state/tombstone.
- **Cho worker cũ ghi state sau cancel:** callback muộn làm state lùi. Dùng version và fencing.
- **Giữ database lock qua network call:** tăng contention và không tạo transaction phân tán. Dùng durable intent và reconciliation.
- **Đánh dấu CANCELLED trước khi biết provider outcome:** có thể che giấu payment đã hoàn tất. Dùng OUTCOME_UNKNOWN.
- **Retry sau terminal cancel:** message cũ có thể hồi sinh operation. Kiểm tra state/version trước side effect.
- **Hủy thread giữa critical section:** để lại transaction hoặc dữ liệu nửa chừng. Dùng cooperative checkpoint.
- **Không giữ idempotency record đủ lâu:** retry muộn có thể tạo operation mới. Retention bao phủ retry và recovery window.
- **Không dùng database constraint:** hai worker cùng qua application check. Đặt unique constraint.
- **Compensation không idempotent:** retry refund/release tạo tác dụng phụ trùng. Dùng compensation key riêng.
- **Chỉ test một instance:** bỏ sót lease và stale worker. Test nhiều worker/instance.
- **Dựa vào sleep để tạo race:** CI timing thay đổi gây flaky. Dùng barrier/latch.
- **Đánh giá chỉ bằng HTTP status:** status không chứng minh business state. Đối chiếu transaction và business effect.
- **Xóa tombstone quá sớm:** delayed retry hoặc replay có thể chạy lại operation. Retention theo queue/recovery window.
- **Không phân biệt cancel accepted với cancelled:** caller tưởng operation đã dừng trong khi worker vẫn chạy. Trả state rõ ràng.

## 20. Checklist xác nhận cancel và retry đồng thời an toàn

- [ ] Logical operation và attempt được định danh riêng.
- [ ] Retry giữ nguyên idempotency key và payload fingerprint.
- [ ] Cancel semantics được định nghĩa theo từng business operation.
- [ ] Linearization point giữa cancel và commit được xác định.
- [ ] State machine có transition hợp lệ và terminal state rõ.
- [ ] CANCEL_REQUESTED không bị coi là CANCELLED.
- [ ] State transition dùng transaction, lock hoặc compare-and-swap.
- [ ] Operation state và business effect có atomicity phù hợp.
- [ ] Database unique constraint bảo vệ duplicate effect.
- [ ] Retry message có operation version/generation.
- [ ] Durable cancellation tombstone được kiểm tra trước side effect.
- [ ] Worker lease có fencing token được kiểm tra tại điểm ghi.
- [ ] Timeout/outcome unknown được reconcile trước retry hoặc cancel terminal.
- [ ] External provider có idempotency/status lookup khi hỗ trợ.
- [ ] Compensation là operation riêng và idempotent.
- [ ] Cancel lặp lại không tạo nhiều workflow.
- [ ] Retry budget và deadline tổng được giữ xuyên restart.
- [ ] Operation status API đọc nguồn có consistency phù hợp.
- [ ] Authorization và audit cho cancel được kiểm tra.
- [ ] Test bao phủ các điểm race và nhiều instance.
- [ ] Test dùng barrier/latch thay timing ngẫu nhiên khi có thể.
- [ ] Business invariant được kiểm tra sau mỗi run.
- [ ] Metrics/alert phát hiện cancel pending, unknown outcome và stale retry.
- [ ] Tombstone/idempotency retention bao phủ retry, queue và recovery window.

## 21. Tiêu chí kết luận

Một bài kiểm thử đạt khi:
1. Cancel và retry của cùng ý định luôn tham chiếu một logical operation.
2. Hệ thống có quy tắc serialize rõ giữa cancel và commit.
3. Không có hơn một business effect ngoài contract cho một operation.
4. Nếu cancel thắng trước commit boundary, side effect thuộc phạm vi hủy không được thực hiện.
5. Nếu commit thắng trước cancel, hệ thống trả kết quả đã hoàn tất hoặc bắt đầu compensation theo policy.
6. Retry message đến trễ hoặc worker stale không thể hồi sinh operation terminal.
7. Timeout và mất response không bị hiểu nhầm thành rollback.
8. Outcome unknown được reconcile hoặc giữ trạng thái minh bạch.
9. Restart, redelivery và replay vẫn giữ cancel state, idempotency và fencing.
10. API phân biệt cancel accepted, cancellation pending, cancelled và already succeeded.
11. SLI về cancel latency, outcome resolution và retry correctness nằm trong mục tiêu.
12. Evidence đủ để tái lập thứ tự sự kiện và kiểm tra dữ liệu cuối.

Phân loại:
- **PASS:** state transition tuân thủ contract; cancel/retry race được serialize; không có duplicate hoặc missing business effect; outcome được xác định trong deadline.
- **FAIL:** retry thực hiện sau cancel terminal, cancel che giấu side effect đã commit, worker stale ghi dữ liệu, duplicate effect xuất hiện hoặc operation state mâu thuẫn với dữ liệu.
- **INCONCLUSIVE:** không xác định được commit boundary, thiếu transaction/provider evidence, fault không được inject đúng điểm hoặc telemetry không đủ để tái lập thứ tự sự kiện.

Hủy và retry đồng thời là bài toán phối hợp trạng thái của một ý định nghiệp vụ qua nhiều attempt, worker và dependency. Khi operation có định danh ổn định, state transition được serialize, cancel được lưu bền vững, retry dùng cùng idempotency key và kết quả không rõ được reconcile, hệ thống có thể xử lý cạnh tranh mà không tạo ra hai kết quả nghiệp vụ trái ngược.
