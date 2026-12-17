# Triển khai tác vụ nền có thể tiếp tục và không tạo thao tác trùng

Dự án này xây một hàng đợi đồng bộ có thể tiếp tục khi màn hình đóng, mạng mất, hệ điều hành ngừng cấp thời gian chạy hoặc process bị kết thúc. Mỗi lần thực thi có thể chỉ làm được một phần công việc; cùng operation có thể bị gọi lại. Mục tiêu là dữ liệu bền vững tiến tới kết quả đúng và một ý định nghiệp vụ không tạo thêm tác động chỉ vì worker chạy nhiều lần.

Bài thuộc chương **Dự án thực hành** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành Android/iOS; sử dụng SDK gốc, làm việc với vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền; đánh giá giải pháp đa nền tảng khi phù hợp. Android dùng WorkManager làm adapter scheduling chính trong lab. iOS dùng BGTaskScheduler cho cơ hội xử lý và background URLSession khi chọn transfer phù hợp. Hai nền tảng chia sẻ **hợp đồng operation**, không có lịch chạy giống nhau.

> **Nguyên tắc dự án:** scheduler chỉ đưa cơ hội chạy; durable store giữ ý định và checkpoint; runner có quyền sở hữu có điều kiện; server bảo vệ hiệu ứng nghiệp vụ bằng idempotency; UI quan sát trạng thái đã xác nhận.

Các IDs, dữ liệu, timelines, API và số liệu là **synthetic**. Snippets là skeleton/thiết kế chưa build hoặc chạy trên SDK/thiết bị trong lần soạn. Không có kết quả PASS thật hay sự kiện publish trong bài. Khi triển khai, kiểm API, capabilities, constraints và background policies của toolchain/OS mục tiêu.

## 1. Mục tiêu và phạm vi của dự án

### 1.1. Sau khi hoàn thành

Người học có thể:

1. Phân biệt logical operation, scheduler request, execution attempt và network request.
2. Lưu ý định nghiệp vụ trước khi yêu cầu scheduler chạy.
3. Thiết kế operation state machine cùng checkpoint bền vững.
4. Claim công việc bằng transaction và ngăn runner cũ ghi state sau khi mất quyền sở hữu.
5. Giải thích vì sao unique work không thay server idempotency.
6. Xử lý server commit nhưng response mất mà không tạo operation mới.
7. Thiết kế transfer có resume/status reconciliation theo protocol server.
8. Ánh xạ runner lên WorkManager và iOS background APIs đúng phạm vi.
9. Giữ dữ liệu pending khi task expiration, cancellation, logout và process death.
10. Kiểm concurrency/crash windows bằng barriers và scripted server.
11. Thu bằng chứng tách scheduler completion, transfer completion và business ACK.
12. Ra quyết định phát hành bằng mandatory gates của cả Android/iOS scope.

### 1.2. Không triển khai lại các dự án khác

Bài giả định app đã có repository bền vững, dữ liệu account-scoped và asset storage hợp lệ. Chỉ nêu các fields/transactions runner cần; không xây migration v1–v4 hoặc quy trình UI state restoration.

Đăng nhập và refresh token là dependency của runner. Runner cần biết credentials thuộc đúng account và lỗi auth chuyển trạng thái gì, nhưng không cài lại OAuth/session coordinator trong lab này. Backend upload/idempotency được mô tả như contract phải có, không giả client có thể tự bù mọi thiếu sót server.

### 1.3. Thành công có hai phần

**Safety:** không mất dữ liệu đã nhận trách nhiệm, không tạo hiệu ứng nghiệp vụ trùng và không gửi dữ liệu A bằng account B. **Liveness:** khi điều kiện nền tảng, quyền và mạng cho phép, operation còn pending có đường được phát hiện và tiếp tục.

Không thể hứa thời điểm hoàn tất tuyệt đối nếu OS không cấp thời gian hoặc server không hoạt động. Một hệ thống an toàn có thể đang chờ; một hệ thống chạy nhanh nhưng xóa originals trước ACK vẫn thất bại.

## 2. Project brief: FieldLog Durable Sync

### 2.1. Yêu cầu nghiệp vụ

FieldLog lưu phiếu và ảnh hiện trường offline. Người dùng chọn **Gửi**, app persist một operation rồi đồng bộ metadata và ảnh. User có thể rời màn hình ngay. Mạng có thể mất sau khi server đã nhận dữ liệu; OS có thể dừng execution ở bất kỳ ranh giới nào.

Lab yêu cầu:

- Một ý định Gửi có operation ID ổn định.
- Cùng operation có thể được thử nhiều lần nhưng chỉ có một hiệu ứng nghiệp vụ server.
- Upload đã xác nhận một phần có thể được đối chiếu/tiếp tục theo protocol.
- Không báo đã đồng bộ trước khi canonical ACK được persist local.
- Original files không bị xóa khi còn cần recovery.
- Foreground trigger và background trigger dùng cùng runner/ownership rules.
- User hủy nghiệp vụ khác OS hết thời gian chạy.

### 2.2. Fixture xuyên suốt

| Dữ kiện | Giá trị synthetic | Ý nghĩa |
| --- | --- | --- |
| Account A | `TECH-A / SECTOR-WEST` | Chủ dữ liệu lab |
| Account B | `TECH-B / SECTOR-EAST` | Negative authorization |
| Phiếu | `FL-BG-420`, revision 9 | Phiếu cần gửi |
| Logical operation | `OP-BG-420-1` | Giữ qua mọi retry của cùng payload |
| Payload revision | 1 | Snapshot command bất biến |
| Asset | `ASSET-420-1`, revision 2 | Bytes nguồn immutable |
| Asset size | 20 MiB | Dùng trong bài tính transfer |
| Transfer part size | 4 MiB | Protocol minh họa, không phải giới hạn OS |
| Upload session | `UP-SESSION-61` | Server-created transfer identity |
| Local reports | 30 | Dữ liệu phải giữ trong ca độc lập |
| Pending originals | 8 | Chưa ACK, thuộc A |
| Runner attempt | `ATT-001` | Một lần thực thi, có thể đổi |
| Claim generation | 7 | Fencing token local minh họa |

Số lượng/IDs không phải dữ liệu hệ thống thật. Các phần bài tập độc lập sẽ nói rõ để tránh cộng dồn attempts, ảnh hoặc receipts giữa các ca.

### 2.3. Bốn danh tính không được đánh đồng

~~~text
operationId:
  Một ý định nghiệp vụ với payload snapshot cụ thể.
schedulerRequestId:
  Một yêu cầu để OS cấp cơ hội chạy; có thể được tạo lại.
attemptId:
  Một runner execution; đổi khi retry/relaunch.
transferTaskId:
  Một native/OS network task hoặc part request.
~~~

Operation ID là khóa phía nghiệp vụ/idempotency. WorkManager UUID hoặc URLSession taskIdentifier không thay nó: các IDs ấy có scope/lifetime riêng và có thể đổi khi execution được dựng lại.

### 2.4. Hợp đồng hoàn tất

~~~text
Operation completed locally only when:
  server canonical result belongs to the original operation and owner
  AND payload identity matches the submitted command
  AND required asset receipts/commit are valid under server contract
  AND local result/outbox state transaction commits

Scheduler finished:
  only means this execution opportunity has ended.
Bytes transferred:
  only means a transport milestone, unless server protocol says more.
~~~

Một background task có thể “hoàn tất thành công” vì đã drain hết phần eligible hiện tại, trong khi còn operations đang chờ user/auth hoặc thời điểm retry. UI cần đọc domain store thay vì dùng scheduler green state làm Synced.

## 3. Mô hình thực thi: lặp lại an toàn thay vì giữ process sống

### 3.1. Chuỗi trách nhiệm

~~~mermaid
flowchart TD
  U["User confirms Send"] --> TX["Persist immutable operation + local state"]
  TX --> K["Request scheduler opportunity"]
  K --> OS["OS grants execution when eligible"]
  OS --> R["Runner claims eligible work"]
  R --> S["Reconcile/checkpoint/perform bounded step"]
  S --> API["Server idempotency and transfer protocol"]
  API --> ACK["Validate canonical result"]
  ACK --> DB["Commit local result under current claim"]
  DB --> UI["UI observes durable domain state"]
  S -->|interrupted| WAIT["Persisted state remains recoverable"]
  WAIT --> K
~~~

Scheduler enqueue và domain transaction thường không có transaction chung. Vì vậy phải có cơ chế tìm operation đã persist nhưng chưa được scheduler đánh thức, thay vì coi một lần enqueue là nguồn ý định duy nhất.

### 3.2. Resume có ba mức

| Mức | Tiếp tục cái gì? | Điều kiện |
| --- | --- | --- |
| Logical resume | Tìm lại operation pending và chạy bước cần | Durable state và stable operation ID |
| Step resume | Bỏ qua step đã có receipt hợp lệ | Checkpoint/receipt đúng payload |
| Byte/part resume | Tiếp tục transfer từ phần server xác nhận | Server/native transfer protocol hỗ trợ |

Không phải mọi API hỗ trợ byte resume. Có thể phải gửi lại toàn file nhưng vẫn không tạo business operation trùng nhờ idempotency. Tài liệu sản phẩm phải nói đúng mức đã thực hiện, không dùng từ “resume” để hứa mọi bytes được giữ.

### 3.3. At-least-once execution và hiệu ứng một lần

Một runner có thể được gọi lại sau interruption hoặc vì nhiều triggers. Thiết kế nên chịu được execution lặp. Để hiệu ứng nghiệp vụ chỉ xảy ra một lần, cần server deduplicate/serialize theo operation ID và owner, cùng transaction của hiệu ứng.

Client lease chỉ giảm concurrent local work; nó không làm HTTP request đã gửi biến mất. Unique scheduler request chỉ giảm duplicate scheduling; nó không biết server đã commit khi response mất. 

### 3.4. Một payload không được thay dưới cùng operation ID

Khi user Gửi revision 9, tạo command snapshot. Nếu user sửa phiếu thành nội dung mới, tạo operation/revision theo quy tắc nghiệp vụ; đừng ghi đè payload của `OP-BG-420-1` đang retry.

Server cần phát hiện cùng idempotency key nhưng payload fingerprint khác và từ chối theo contract. Nếu không có kiểm này, retry có thể trả kết quả cũ cho nội dung mới hoặc áp dụng dữ liệu không rõ phiên bản.

### 3.5. Công việc phải nhỏ đủ để dừng

Runner xử lý một đơn vị bounded: reconcile một operation, gửi một part, hoặc commit một metadata command. Sau mỗi ranh giới an toàn, nó kiểm cancellation/budget/scope rồi quyết định tiếp.

Không dùng vòng lặp vô hạn “cho đến khi sync hết” trong một background opportunity. Backlog lớn, outage và ảnh lớn có thể vượt thời gian OS cấp. Cần fairness, batch limit, checkpoint và cơ chế schedule lại khi còn việc.

## 4. Durable operation store

### 4.1. State tối thiểu cần giữ

~~~yaml
operationId: OP-BG-420-1
accountScope: TECH-A/SECTOR-WEST
aggregateId: FL-BG-420
expectedServerRevision: 9
payloadRevision: 1
payloadFingerprint: "computed from canonical immutable command"
state: READY
attemptCount: 0
nextEligibleAt: null
claim:
  ownerAttemptId: null
  generation: 6
  leaseUntil: null
transfer:
  protocolRevision: 1
  serverSessionId: null
  confirmedParts: []
  sourceAssetId: ASSET-420-1
  sourceRevision: 2
result:
  canonicalReceipt: null
  acknowledgedAt: null
~~~

Schema minh họa chỉ mô tả runtime contract. Physical tables, types và migration thuộc persistence implementation của app. Không lưu access token trong operation row hoặc scheduler input.

### 4.2. State machine của operation

~~~mermaid
stateDiagram-v2
  [*] --> READY: durable user intent
  READY --> CLAIMED: atomic claim
  RETRY_WAIT --> CLAIMED: eligible and claim succeeds
  RECONCILE_REQUIRED --> CLAIMED: ownership acquired
  CLAIMED --> TRANSFERRING: step begins
  TRANSFERRING --> COMMITTING: server receipt/result available
  COMMITTING --> ACKNOWLEDGED: local canonical commit
  CLAIMED --> RETRY_WAIT: temporary failure
  TRANSFERRING --> RECONCILE_REQUIRED: outcome unknown
  CLAIMED --> WAITING_FOR_USER: auth/input intervention
  CLAIMED --> FAILED_PERMANENT: definitive rejection
  READY --> CANCEL_REQUESTED: explicit user cancellation
  TRANSFERRING --> CANCEL_REQUESTED: explicit cancellation intent
  CANCEL_REQUESTED --> CANCELLED: safe confirmed cancellation policy
~~~

Runtime stop không tự chuyển CANCELLED. Một attempt mất lease cũng không tự chuyển operation failed; operation có thể được runner khác reconcile. States có thể được gộp/tách theo sản phẩm nhưng meanings phải nhất quán.

### 4.3. Persist trước enqueue

Transaction khi user xác nhận:

~~~text
validate local draft and account context
freeze semantic payload and referenced asset revisions
insert operation with stable operationId, READY and immutable payload
update local UI-facing sync state in the same domain transaction
commit
request a scheduler wake-up using small routing identifiers
~~~

Nếu commit fail, không báo Đã xếp hàng. Nếu scheduler submit fail sau commit, operation vẫn ở store; foreground startup/reconciliation có thể tìm và submit lại. Không rollback user data bằng cách xóa operation chỉ vì một lần scheduler API từ chối.

### 4.4. Tránh tạo operation trùng từ double tap

UI disable nút giúp UX nhưng không là invariant. Repository cần idempotent enqueue theo một durable submission identity hoặc unique constraint được định nghĩa cho cùng draft payload revision/user intent.

Hai taps cùng ý định phải nhận lại cùng operation. Hai submissions thực sự khác nhau phải có ID khác theo nghiệp vụ. Không deduplicate chỉ theo title/body vì hai công việc hợp lệ có thể có cùng nội dung.

### 4.5. Query eligible work có scope

Điều kiện gồm state, nextEligibleAt, account availability, dependencies và transfer ownership. Query không được “lấy operation đầu tiên rồi dùng credential hiện tại” vì current user có thể là B.

Nếu credentials A không dùng được, chuyển/giữ waiting-for-auth của A theo policy. Không tự gán operation A sang B để backlog trống. Backend vẫn kiểm ownership trong mọi request.

## 5. Claim, lease và fencing để chống hai runners

### 5.1. Atomic claim

Một transaction phải chọn eligible operation và ghi claim nếu điều kiện còn đúng. Pseudocode:

~~~text
claimNext(scope, attemptId, now):
  transaction:
    candidate = find eligible operation in scope
    require no active external-transfer ownership that must be reconciled first
    update candidate only if state/version/lease condition still matches
      ownerAttemptId = attemptId
      claimGeneration = claimGeneration + 1
      leaseUntil = now + boundedLeaseDuration
      state = CLAIMED
    require exactly one row changed
    return operation snapshot + claimGeneration
~~~

Hai runners cùng đọc candidate ngoài transaction không được cả hai nhận success. Implementation có thể dùng conditional update/row version/locking phù hợp database; assert row count và test race thật ở repository layer.

### 5.2. Mọi write phải có claim token

~~~text
checkpoint(operationId, attemptId, claimGeneration, progress):
  conditional transaction:
    update only when operation is still owned by this attempt/generation
    reject stale writer otherwise
~~~

Tương tự cho mark retry, mark ACK và release claim. Runner cũ không được clear claim của runner mới hoặc ghi progress lùi chỉ vì callback của nó về muộn.

### 5.3. Lease expiry không làm request cũ ngừng

Nếu runner A bị pause lâu, lease hết, runner B claim generation mới. A có thể tiếp tục và network response A vẫn đến. Fencing ở local store ngăn A ghi state mới nhưng không tự ngăn request server đã chạy.

Vì thế cần hai lớp:

- Local claim generation bảo vệ operation-store ownership.
- Server idempotency/transfer rules bảo vệ remote side effects.

Nếu remote protocol hỗ trợ fencing token, scope/validation của nó phải thiết kế riêng; không gửi local generation rồi giả server tự hiểu.

### 5.4. Lease clock và restart

Monotonic clock hữu ích đo thời lượng trong một process/boot context nhưng không là timestamp bền vững chung qua reboot. Wall clock lưu bền có thể bị user/OS điều chỉnh. Lease policy cần mô tả clock source, skew bounds và recovery khi clock bất thường.

Trong single-process lab, có thể dùng process-instance marker kết hợp durable expiry và reconciliation. Với app extension/multiple processes, đừng dùng PID/“process hiện tại khác” để thu hồi claim đang được process khác hợp lệ giữ. Correctness cuối không được phụ thuộc một đồng hồ tuyệt đối hoàn hảo.

### 5.5. External transfer không thuộc lease CPU ngắn

iOS background URLSession task có thể đang chạy ngoài app process. Nếu operation có mapping tới OS transfer còn sống, expiry của lease runner local không có nghĩa được tạo task thứ hai.

Trước khi tái tạo transfer, enumerate/reconcile native tasks và server status theo mapping durable. Dùng transfer ownership record riêng hoặc state machine đủ biểu diễn HANDOFF/ACTIVE_EXTERNAL/RECONCILE. Không để local lease timeout trở thành máy nhân bản uploads.

### 5.6. Release claim là best effort, correctness không dựa finally

Graceful cancellation có thể release/mark checkpoint. Process kill có thể không chạy finally. Store phải có đường phục hồi claim stale và runner mới phải query/reconcile state.

Không viết “finally release nên không bao giờ kẹt” trong design. Test kill ngay sau claim rồi relaunch; nếu operation mãi CLAIMED với owner không tồn tại, liveness thất bại.

## 6. Server idempotency và reconciliation

### 6.1. Backend contract của lab

Server cung cấp ba nhóm API giả định:

~~~text
POST /v1/operations
  submit immutable command with operationId and payload fingerprint
GET /v1/operations/{operationId}
  query canonical state/result under authorized owner
POST /v1/upload-sessions
PUT  /v1/upload-sessions/{sessionId}/parts/{partIndex}
GET  /v1/upload-sessions/{sessionId}
POST /v1/upload-sessions/{sessionId}/commit
  transfer protocol with stable part identity and commit semantics
~~~

Đây là contract học tập, không là chuẩn bắt buộc mọi upload API. Nếu backend thực chỉ nhận multipart POST đơn, byte resume không tự xuất hiện; cần thiết kế mức resume phù hợp hoặc thay server protocol.

### 6.2. Deduplication phải gắn với hiệu ứng

Pseudocode server cho một mutation:

~~~text
authenticate and authorize owner/resource
transaction:
  locate idempotency record by owner scope + operationId
  if completed record exists:
    require payload fingerprint matches
    return stored canonical result
  if same key has incompatible payload:
    reject idempotency conflict
  reserve/serialize operation according to server concurrency design
  apply business mutation exactly within the protected transaction boundary
  store canonical result under the same idempotency record
commit
return result
~~~

Một cache kiểm key trước rồi mutation bên ngoài transaction có race: hai requests có thể cùng thấy key vắng và cùng áp dụng. Unique constraint/dedup record phải phối hợp transaction/locking; async side effects ngoài database cần outbox/consumer idempotency tương ứng.

### 6.3. TTL của idempotency record

Nếu client có thể retry sau nhiều ngày nhưng server xóa dedup key sau một giờ, cùng operation có thể tạo hiệu ứng mới sau TTL. Contract cần retention dài đủ cho recovery/retry window hoặc một business uniqueness rule bền hơn.

Khi operation cũ ngoài retention, client không được tự hứa retry an toàn. Có thể query authoritative resource/business receipt hoặc yêu cầu user reconciliation. Trạng thái UNKNOWN cần được giữ thật thay vì đổi key để “thử lần cuối”.

### 6.4. Server commit, response mất

~~~text
A sends OP-BG-420-1.
Server applies the operation and stores canonical result revision 10.
Response is lost before client local commit.
Client still has READY/RECONCILE_REQUIRED state.
New attempt queries or resubmits the same operationId and payload.
Server returns the original result; business effect count remains one.
~~~

Không cần giữ cùng attempt ID. Điều phải giữ là operation identity, semantic payload và owner. Attempt ID mới giúp trace retry, không thay idempotency key.

### 6.5. ACK local phải guarded và transactional

Khi canonical result về:

1. Validate operation ID, owner/resource và payload linkage theo contract.
2. Kiểm attempt/claim/session còn được phép áp dụng state.
3. Trong local transaction, ghi receipt/server revision và operation ACKNOWLEDGED.
4. Cập nhật domain sync state đúng aggregate/payload revision.
5. Commit trước khi báo đã đồng bộ.
6. Cleanup originals sau các điều kiện retention/reference được đáp ứng.

Nếu claim đã mất, response vẫn có thể chứa receipt hữu ích nhưng runner cũ không tự ghi ngoài fencing. Chuyển thông tin cho reconciliation path hoặc để owner mới query server theo thiết kế; không bỏ local invariants vì “server đã xong”.

### 6.6. Conflict không phải retryable duplicate

Cùng operation/payload đã hoàn tất → trả canonical result cũ là idempotent success. Một command mới với expected revision 9 nhưng server đang revision 11 → business conflict cần reconcile. Cùng operation ID nhưng payload khác → protocol/idempotency conflict.

Ba kết quả có thể đều xuất hiện dưới 409 ở một API nhưng stable error code/details phải phân biệt. Runner không tự sửa expectedRevision sang latest rồi ghi đè cho backlog hết.

### 6.7. Authorization ở mọi query/retry

B không được query operation A rồi đọc canonical result chỉ vì đoán được operation ID. Dedup key nên được scope theo owner/tenant thích hợp, nhưng server còn phải authenticate/authorize request thật.

Client account partition, session epoch và local claim là controls client; chúng không thay resource authorization. Test negative trên backend được phép là bắt buộc khi tuyên bố không lộ dữ liệu chéo account.

## 7. Checkpoint và transfer có thể tiếp tục

### 7.1. Checkpoint chứa sự thật nào?

Checkpoint nên ghi phần server/native protocol đã xác nhận bền vững, không chỉ số bytes UI callback báo đã gửi. Với part upload, ghi receipt/index/checksum được server chấp nhận theo contract.

~~~yaml
uploadCheckpoint:
  operationId: OP-BG-420-1
  sourceAssetId: ASSET-420-1
  sourceRevision: 2
  sourceByteCount: 20971520
  uploadSessionId: UP-SESSION-61
  protocolRevision: 1
  confirmedParts:
    - index: 0
      byteRange: "0..4194303"
      receipt: "server-receipt-reference"
    - index: 1
      byteRange: "4194304..8388607"
      receipt: "server-receipt-reference"
  nextStep: RECONCILE_SERVER_PARTS
~~~

Receipts trong ví dụ là nhãn. Server session URL/token có thể nhạy cảm; lưu trong protected app storage phù hợp và không log raw capability URLs.

### 7.2. Offset local không là server authority

Nếu progress callback nói đã gửi 10 MiB rồi connection rớt, server có thể chỉ commit 8 MiB hoặc đã có đủ phần tiếp theo mà ACK mất. Khi resume, query server status/parts theo protocol trước quyết định phần còn thiếu.

Không dùng local progress để bỏ qua bytes server chưa nhận. Cũng không tạo upload session mới mỗi lần app mở lại nếu session cũ còn hợp lệ và có thể tiếp tục.

### 7.3. Part identity phải ổn định

Một part request được nhận diện bằng upload session + part index/range + content identity theo protocol. Retry part 2 gửi cùng bytes của immutable source revision; server overwrite/deduplicate có điều kiện tương ứng.

Nếu asset bị edit, không tiếp tục session cũ với bytes mới. Tạo source revision/operation theo contract hoặc fail/reconcile. Hash toàn file hoặc checksum parts chỉ có ích khi server/client hiểu cùng algorithm/canonical byte range.

### 7.4. Commit transfer là operation có retry semantics

Sau khi các parts đã có, commit/finalize cũng có thể timeout sau server success. Commit cần idempotent key hoặc query status, không tạo final object mới mỗi lần gọi lại.

Một upload session complete chưa chắc phiếu đã liên kết asset và operation nghiệp vụ đã ACK. Lab giữ transfer receipt và report-command result riêng; user chỉ thấy hoàn tất khi các điều kiện business đã đạt.

### 7.5. Resume data của nền tảng không là hợp đồng chung

Một số native APIs có cơ chế resume cho loại transfer cụ thể. Không suy mọi upload hỗ trợ resumeData giống download hoặc mọi OS/provider có cùng behavior. Nếu chọn API native resume, kiểm availability, server compatibility và failure fallback theo docs thực.

Lab part protocol là một phương án rõ để học checkpoint ở application layer. Khi dùng background URLSession whole-file upload, có thể chỉ đảm bảo logical retry/idempotency thay vì part-level resume; phải công bố đúng scope.

### 7.6. File nguồn phải còn và đọc được

Task tiếp tục cần immutable app-owned file hoặc access contract còn hiệu lực. Tệp tạm từ picker, cache có thể bị dọn hoặc URL ngoài hết quyền không đáp ứng lời hứa tiếp tục dài hạn.

Database chỉ có path không bảo đảm bytes còn. Trước mỗi handoff/part, resolver kiểm asset/revision/size/access; missing file chuyển state phục hồi có nghĩa, không mark operation thành công hoặc xóa metadata để “dọn hàng đợi”.

### 7.7. Cleanup sau ACK và tham chiếu

Original có thể còn được draft khác, pending operation khác hoặc user view sử dụng. Cleanup cần kiểm canonical ACK, retention policy và reference/lease state. Không xóa file chỉ vì một scheduler request SUCCEEDED.

Filesystem và database không có transaction chung; dùng cleanup intent/reconciliation phù hợp. Phần này chỉ đặt invariant cho runner, không triển khai lại dự án migration/file storage.

## 8. Runner dùng chung theo semantics

### 8.1. Interface cho một execution slice

~~~kotlin
interface DurableOperationStore {
    suspend fun claimNext(scope: AccountScope, attemptId: String): Claim?
    suspend fun checkpoint(claim: Claim, value: Checkpoint): StoreWrite
    suspend fun acknowledge(claim: Claim, receipt: CanonicalReceipt): StoreWrite
    suspend fun defer(claim: Claim, reason: RetryReason): StoreWrite
    suspend fun requireUser(claim: Claim, reason: UserActionReason): StoreWrite
}

interface OperationTransport {
    suspend fun queryOperation(operation: OperationSnapshot): RemoteState
    suspend fun performNextStep(
        operation: OperationSnapshot,
        checkpoint: Checkpoint
    ): StepOutcome
}
~~~

Supporting types là contract app-owned cần triển khai. Store methods phải conditional theo claim; transport không lấy credential toàn cục của user bất kỳ. `AccountScope` xác định dữ liệu client nhưng credential/server authz vẫn được kiểm riêng.

### 8.2. Algorithm của slice

~~~text
runSlice(scope, budget, cancellation):
  while budget permits a bounded next step:
    check cancellation and current account authorization policy
    claim = store.claimNext(scope, new attempt identity)
    if no eligible operation:
      return DrainedCurrentEligibleWork

    try:
      reconcile local/native/server state required for this operation
      step = perform at most the approved unit of work
      validate and conditionally persist checkpoint or canonical result
    catch temporary failure:
      conditionally defer with nextEligibleAt and reason
    catch definitive rejection:
      conditionally mark failed/waiting-user by policy
    catch cancellation/expiration:
      preserve already committed checkpoints
      stop without inventing business completion
    finally:
      release local ownership only if this claim still owns it

  request a future opportunity if eligible/pending work needs it
  return YieldedWithDurableState
~~~

Không để một operation lớn chặn mọi operation nhỏ vô hạn. Fairness và dependencies cần được thể hiện trong query/admission/budget policy.

### 8.3. Một bước và ACK race

~~~text
capture claim generation 7
send idempotent request
OS asks execution to stop
server commits and response arrives late
local owner may already be invalidated
~~~

Outcome đúng không phải “luôn bỏ response” hoặc “luôn ghi ACK”. Guarded commit quyết liệu runner còn quyền; nếu mất quyền, reconciliation sau đó lấy canonical result. Server effect vẫn một nhờ idempotency, local state cuối phải hội tụ đúng.

### 8.4. Retry classification

| Outcome | State/next action của lab |
| --- | --- |
| Network temporary failure | RETRY_WAIT với bounded backoff |
| Outcome remote không rõ | RECONCILE_REQUIRED |
| Auth unavailable/reauth needed | WAITING_FOR_USER hoặc waiting-auth đúng owner |
| Validation/permanent rejection | FAILED_PERMANENT, giữ dữ liệu để sửa |
| Revision conflict | Conflict workflow, không retry overwrite |
| OS expiration | Yield; checkpoint giữ, schedule cơ hội sau |
| Explicit user cancellation | CANCEL_REQUESTED và protocol cancellation/reconcile |
| Missing source file | Recoverable data issue, không giả ACK |

Hết thời gian không cần tăng attempt theo cùng cách với server rejection. Metrics nên tách stop reason để không coi quota/power delay là backend lỗi.

### 8.5. Backoff và scheduler là hai tầng

Domain store giữ nextEligibleAt để mọi trigger cùng tôn trọng policy. Scheduler có backoff/constraints riêng. Tránh một retry loop trong worker cộng scheduler retry cộng foreground timer tạo requests dày gấp nhiều lần dự kiến.

Lab chọn backoff bounded có jitter cho lỗi tạm; server Retry-After/deadline theo API contract có ưu tiên phù hợp. Clock/random/scheduler abstractions cho phép test không cần sleep thật.

### 8.6. Handoff sang OS transfer là protocol riêng

Quy trình an toàn cần trạng thái PREPARING/HANDOFF_PENDING/ACTIVE_EXTERNAL và mapping durable. Không có transaction chung giữa app DB và `task.resume()`; hai crash windows chính:

1. Task đã tạo nhưng mapping chưa commit.
2. Mapping đã commit nhưng task chưa resume hoặc task creation chưa hoàn tất.

Reconciliation enumerate native tasks, đối chiếu operation marker và server status để nhận diện orphan/duplicate/missing task. Không tạo task mới chỉ dựa mapping vắng mà chưa kiểm OS tasks còn sống.

## 9. Android: WorkManager adapter

### 9.1. Chọn scheduler theo yêu cầu

WorkManager dành cho persistent work phù hợp, có constraints, retry và scheduling qua app restart/reboot theo cơ chế nền tảng. Nó không là lịch chạy đúng phút cho mọi công việc. [Android task scheduling](https://developer.android.com/develop/background-work/background-tasks/persistent)

Lab sync deferrable dùng một wake-up/drain worker. Các use cases user-visible dài, expedited hoặc foreground service cần đánh giá API/permissions/quota tương ứng; không chuyển mọi background operation sang foreground service để né giới hạn.

### 9.2. Unique work để giảm enqueue trùng

~~~kotlin
val request = OneTimeWorkRequestBuilder<DrainOutboxWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .setInputData(workDataOf("account_scope_ref" to scopeReference))
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "fieldlog-drain-$scopeReference",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

`scopeReference` là identifier routing nội bộ không chứa credential/PII. KEEP giữ unfinished work cùng tên theo policy; unique name chỉ bảo vệ scheduling sequence đó. [Managing Work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)

Không dùng WorkRequest input làm bản sao payload/original bytes. Worker load operation store mới nhất; scheduler input chỉ đủ định tuyến scope/job.

### 9.3. KEEP có một wake-up race cần xử lý

Nếu worker đang sắp kết thúc và producer persist operation mới rồi enqueue KEEP, enqueue có thể bị bỏ vì unfinished work vẫn tồn tại. Worker có thể đã vừa query empty và không thấy operation mới.

Cần một giao thức wake-up/reconciliation đã kiểm: durable needs-drain generation, scheduler coordinator phát hiện worker completion và pending generation, periodic safety sweep phù hợp hoặc foreground/relaunch scan. Không cho rằng unique work tự đảm bảo mọi durable operation luôn có future wake-up.

### 9.4. CoroutineWorker skeleton

~~~kotlin
class DrainOutboxWorker(
    context: Context,
    params: WorkerParameters,
    private val runner: DurableRunner,
    private val scopes: ScopeResolver
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val reference = inputData.getString("account_scope_ref")
            ?: return Result.failure()
        val scope = scopes.resolveAuthorizedScope(reference)
            ?: return Result.success() // Domain store retains waiting-auth work.

        return try {
            when (runner.runBoundedSlice(scope)) {
                SliceResult.Drained -> Result.success()
                SliceResult.Yielded -> Result.success()
                SliceResult.TemporaryFailure -> Result.retry()
                SliceResult.NeedsUser -> Result.success()
                SliceResult.InvalidConfiguration -> Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
~~~

Skeleton giả định WorkerFactory/DI cung cấp dependencies và runner đã persist states/schedule follow-up theo contract. Không compile nguyên nếu thiếu supporting types/imports. `Result.success()` ở NeedsUser không mark domain operation ACK; UI vẫn đọc waiting state trong store.

### 9.5. Stopped worker và cancellation

CoroutineWorker có execution window hữu hạn và có thể bị stop; kết quả trả sau stop có thể bị WorkManager bỏ qua. Cleanup phải nhanh, không chờ network để cứu toàn bộ state ở callback cuối. [CoroutineWorker reference](https://developer.android.com/reference/kotlin/androidx/work/CoroutineWorker)

Persist checkpoints ở ranh giới từng bước, propagate coroutine cancellation và kiểm late responses bằng claim. Không catch cancellation rồi trả retry một cách mù quáng hoặc báo business success.

### 9.6. Constraints không là connectivity guarantee

CONNECTED cho biết constraint nền tảng đã đáp ứng, không bảo đảm DNS/API/server/token còn hoạt động. Runner vẫn phân loại actual network result. Constraint có thể không còn trong lúc chạy, nên every step cần chịu interruption.

Không ghi “đã test offline” nếu chỉ tắt Wi-Fi mà cellular còn. Test report phải nêu exact network fault và native scheduler behavior quan sát được.

### 9.7. Periodic sweep là safety net, không nguồn dữ liệu

Một periodic task có thể tìm durable pending rows bị thiếu wake-up. Nó có lịch inexact và không thay immediate user action trigger. Trước khi thêm, cân nhắc pin/battery/network budget và platform behavior.

Periodic WorkRequest ID không được dùng làm operation ID. Mỗi sweep có thể không tìm gì hoặc xử lý nhiều operations; state nghiệp vụ thuộc store.

### 9.8. Foreground drain dùng cùng claim rules

Khi user bấm Thử lại hoặc mở app, có thể chạy bounded slice trong foreground. Nó phải dùng cùng store claim/fencing như WorkManager để hai runners không cùng apply state.

Không dùng một singleton Boolean `isSyncing` làm khóa duy nhất: process restart/multiple processes/worker instances không chia sẻ Boolean đáng tin. Local transactional claim cộng remote idempotency mới bảo vệ các ranh giới cần thiết.

## 10. iOS: cơ hội xử lý và transfer ngoài process

### 10.1. Chọn đúng loại API

| Công việc | Hướng xem xét | Giới hạn cần ghi |
| --- | --- | --- |
| Drain metadata nhỏ khi app được cơ hội | BGAppRefreshTask theo use case | OS quyết thời điểm/thời lượng |
| Processing phù hợp nền tảng | BGProcessingTask | Có thể bị interrupt; cần expiration handling |
| HTTP(S) file transfer phù hợp | Background URLSession | Delegate/session mapping và file-backed upload |
| Công việc chỉ cần khi UI active | Structured concurrency foreground | Không tự bền qua process death |
| Hành vi không thuộc background purpose được phép | Đổi product/architecture | Không bật mode không liên quan để giữ app sống |

Bài không hứa BGTaskScheduler sẽ chạy operation vào deadline user chọn. Nếu cần thời điểm bảo đảm bên ngoài app, chuyển trách nhiệm phù hợp sang server hoặc thiết kế UX khác.

### 10.2. Register và submit là hai bước

Entrypoint background task được đăng ký trong launch setup theo identifiers/configuration phù hợp. Khi có durable pending intent, submit request cơ hội xử lý. Earliest begin là thời điểm sớm nhất mong muốn, không lịch hẹn chính xác.

~~~swift
import BackgroundTasks

func submitProcessingOpportunity() throws {
    let request = BGProcessingTaskRequest(
        identifier: "com.example.fieldlog.outbox-processing"
    )
    request.requiresNetworkConnectivity = true
    request.requiresExternalPower = false
    request.earliestBeginDate = Date(timeIntervalSinceNow: 60)
    try BGTaskScheduler.shared.submit(request)
}
~~~

Identifier giả cần khớp app config và registration thực. Không đặt credentials/payload vào task identifier; handler đọc durable store và xác định scope hợp lệ.

### 10.3. Completion gate một lần

Expiration và normal completion có thể cạnh tranh. Handler cần một completion gate thread-safe để gọi `setTaskCompleted` đúng một lần trong app logic, đồng thời cancel runner khi hết thời gian.

~~~text
handle BGProcessingTask:
  create execution owner and single-completion gate
  install expiration handler before starting work
  expiration handler:
    request cancellation promptly
    do short cleanup only
    complete unsuccessfully through the same gate when appropriate
  run bounded durable slice
  normal/error/cancel path:
    finish through the same gate
  schedule future opportunity under the chosen policy if work remains
~~~

Không mở một Task không có owner rồi lập tức gọi completed(true). Ngược lại, không quên completion khi runner trả error hoặc task expires. Expiration handler không có thời gian vô hạn để upload/checkpoint mọi thứ; checkpoints đã commit trước đó mới là nền tảng an toàn. [BGTask expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler)

### 10.4. BGProcessingTask không là worker không giới hạn

Processing tasks có thể được OS interrupt. Cần cấu hình/capability phù hợp và xử lý expiration, nhưng runtime được cấp còn tùy hệ thống. [BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask)

Runner phải nhường ở safe boundary và có đường foreground resume. Không yêu cầu app giữ một socket/task object trong memory qua suspension rồi coi đó là durable progress.

### 10.5. Background URLSession là owner transport khác

Background URLSession thực hiện upload/download qua hệ thống và có thể tiếp tục trong những trường hợp app suspended/system-terminated được hỗ trợ. Dùng session identifier ổn định để nối lại status/events khi app được tạo lại. User force-quit có behavior khác, không được hứa tự relaunch giống system termination. [background(withIdentifier:)](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:))

Vì transfer có thể sống ngoài app process, local runner lease không được tự xác nhận task đã chết. Durable mapping và task enumeration/reconciliation là phần correctness của integration.

### 10.6. Upload từ file và source retention

Background sessions có limitations riêng, gồm upload file-backed cho đường tiếp tục sau app exit được tài liệu mô tả. Không dùng in-memory Data/stream rồi hứa cùng khả năng khi app không còn chạy. [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background)

Asset source phải immutable/đọc được trong thời gian transfer cần. Không cleanup source ngay sau `task.resume()`. File upload đã chạy xong cũng chưa là canonical report ACK; giữ domain/transport boundaries.

### 10.7. Mapping durable cho native task

~~~yaml
externalTransfer:
  operationId: OP-BG-420-1
  accountScope: TECH-A/SECTOR-WEST
  sourceAssetId: ASSET-420-1
  sourceRevision: 2
  sessionIdentifier: "approved background session identifier"
  nativeTaskIdentifier: "actual task ID within this session"
  logicalTransferKey: "stable operation/asset/step marker"
  state: HANDOFF_PENDING
  serverUploadSession: UP-SESSION-61
  createdAttempt: ATT-001
~~~

Có thể dùng taskDescription hoặc metadata native phù hợp làm correlation marker, nhưng không đặt token/PII vào đó. Task ID chỉ có nghĩa trong session context; mapping phải lưu cả context và logical transfer identity.

### 10.8. Reconcile sau relaunch

1. Tạo lại background session với identifier đúng như thiết kế.
2. Nhận/enumerate native tasks và events qua delegate phù hợp.
3. Đối chiếu tasks với durable operations/logical transfer keys.
4. Nếu task còn active, adopt/observe thay vì tạo duplicate.
5. Nếu mapping có nhưng task vắng, query server transfer/operation status.
6. Nếu task lạ/orphan, xử lý theo policy an toàn và scope được xác minh.
7. Chỉ tạo transfer mới khi kết luận đó là bước cần và idempotency bảo vệ retry.

Không coi `getAllTasks` vắng task là bằng chứng server chưa nhận bytes. Remote status query vẫn cần khi network outcome chưa rõ.

### 10.9. Delegate completion phải persist trước UI effect

Delegate map response/task về operation và source revision, validate receipt, rồi dùng domain transaction/fencing phù hợp để cập nhật durable state. UI không cần tồn tại để ghi nhận kết quả.

OS event completion handler có lifecycle riêng; phối hợp bằng integration đúng nền tảng, không giữ handler vô hạn đợi một ViewModel xuất hiện. Late event của A không được ghi vào active account B hoặc tạo notification chứa nội dung A trong scope sai.

### 10.10. BGTask và URLSession không cùng completion

BGTask slice có thể hoàn tất sau khi đã handoff transfer hợp lệ, còn URLSession task tiếp tục. Background transfer completion cũng không tự hoàn tất mọi operation trong outbox. Mỗi owner báo completion của đơn vị nó quản lý.

Một design cần tránh là BGTask giữ lease local tới khi toàn file transfer xong bất kể OS đã chuyển owner; lease expiry sau đó làm task thứ hai được tạo. Chuyển trạng thái external ownership rõ và reconcile trước retry.

## 11. Cancellation, account switch và quyền truy cập

### 11.1. Bốn lý do dừng khác nhau

| Lý do | Operation cần làm gì? |
| --- | --- |
| Screen đóng | Chỉ ngừng observer/UI nếu intent vẫn còn |
| OS hết execution time | Yield/checkpoint; vẫn pending |
| User yêu cầu hủy nghiệp vụ | Persist CANCEL_REQUESTED, cancel/reconcile theo protocol |
| Logout/account không còn authorized | Fence scope, dừng/đợi auth theo policy; không chuyển owner |

Không dùng một `cancelAll()` xóa mọi outbox/files cho cả bốn. Một operation server đã commit cần compensating business action nếu muốn đảo, không thể “hủy” bằng cách cancel task local.

### 11.2. Hủy khi request có thể đã commit

Nếu user hủy sau khi request gửi, có thể remote success đã xảy ra. Persist cancellation intent và query/cancel server theo contract. UI có thể nói đang xác minh hủy; không hứa chắc chưa gửi nếu chưa biết.

Nếu server operation đã completed, chọn UX/business compensation được duyệt. Không tạo delete tự động chỉ vì user đóng màn hình; đó là hành động nghiệp vụ khác cần authorization.

### 11.3. Logout A rồi login B

Runner luôn mang originating account scope. Khi current credentials B, operation A không được gửi bằng B token. Nếu A background transfer đã handoff trước logout, policy phải quyết cancel/fence/reconcile theo khả năng nền tảng và server, cùng privacy expectations.

Cancellation transport là best effort; server có thể đã nhận dữ liệu. Backend revoke/authorization và completion data partition là lớp bổ sung. Không dùng client generation token như bằng chứng server phải hủy mọi request cũ.

### 11.4. Locked device và protected storage

Background execution có thể được cấp lúc credentials/file không đọc được do protection/accessibility policy. Chuyển state waiting/temporary-unavailable theo contract, không fallback plaintext hoặc tắt file protection để mọi job chạy.

Lab cần device test khi background file/credential access là requirement. Simulator/core fake không chứng minh behavior locked-device thật.

### 11.5. Permission revoke không xóa durable intent

Nếu tác vụ cần một quyền đã bị thu hồi, không tự request system prompt từ background rồi chờ vô hạn. Persist waiting-user state và để foreground UX giải thích đúng tính năng. Dữ liệu đã app-owned không nên bị xóa vì quyền camera mới bị deny.

Một source URI grant mất có thể cần user chọn lại/import recovery; không xin broad all-files access để che storage ownership sai.

### 11.6. UI trạng thái có nghĩa

~~~text
Đã lưu trên thiết bị
Đang chờ điều kiện đồng bộ
Đang gửi phần dữ liệu đã xác định
Đang xác minh kết quả với máy chủ
Cần đăng nhập lại bằng tài khoản gốc
Cần xử lý xung đột
Đã đồng bộ theo xác nhận máy chủ
~~~

Không hiển thị Synced vì scheduler RUNNING→SUCCEEDED. Progress bytes và business completion cần labels riêng để user hiểu khi transfer xong nhưng server finalize/reconcile còn chờ.

## 12. Crash windows và cách tự đối chiếu

### 12.1. Các cửa sổ phải thử

| Điểm gián đoạn | Dữ liệu còn | Lần chạy sau cần làm |
| --- | --- | --- |
| Sau domain commit, trước enqueue | READY operation | Scan/reconcile wake-up rồi schedule |
| Sau claim, trước network | Claim còn/stale | Reclaim theo policy, không operation mới |
| Sau part server nhận, trước checkpoint | Local thiếu receipt | Query server parts, không đoán từ offset |
| Sau checkpoint, trước next part | Confirmed receipt | Tiếp tục phần còn thiếu |
| Sau finalize server, trước local ACK | Outcome local chưa rõ | Query/resubmit cùng operation key |
| Sau ACK commit, trước cleanup | Completed operation + originals | Cleanup có reference/retention checks |
| Sau native task create, trước mapping | OS task có thể orphan | Enumerate/correlate/reconcile |
| Sau mapping commit, trước resume | Handoff pending | Kiểm task status và khôi phục có điều kiện |

Mỗi row là một test độc lập hoặc được kiểm trong timeline rõ. Không dùng một process-kill test ở điểm bất kỳ để nhận PASS cho mọi cửa sổ.

### 12.2. Tính atomicity đúng ranh giới

Một local transaction bảo vệ local rows. Nó không bao gồm server mutation, scheduler enqueue hay OS transfer creation. Mọi ranh giới không có transaction chung cần durable intent + reconciliation/idempotency tương ứng.

Đây là lý do dự án cần nhiều state hơn `PENDING/SENT`. `SENT` có thể nghĩa request ra socket, server đã nhận, transfer xong hoặc local ACK; tên mơ hồ sẽ dẫn cleanup/retry sai.

### 12.3. Attempt chết nhưng operation không chết

Attempt chỉ là execution instance. Khi process mất, job mới dựng dependencies từ composition root, đọc operation snapshot/checkpoint và tiếp tục. Không serialize coroutine, Task, socket hoặc FileHandle để “resume object”.

### 12.4. Dead letter và can thiệp người dùng

Một operation có lỗi vĩnh viễn hoặc retry vượt policy cần state có thể quan sát, không biến mất. Giữ reason code, original intent và cách sửa/retry/discard được sản phẩm định nghĩa.

Không chuyển mọi lỗi vào retry queue vô hạn. Server validation conflict không được chữa bằng 100 attempts; missing source file cần recovery, invalid configuration cần bản sửa app.

### 12.5. Reconciliation phải idempotent

Reconciliation có thể tự bị gián đoạn. Nó không được tạo operation/transfer mới mỗi lần quét. Mọi “adopt task”, “record receipt”, “mark ACK” cần conditional/unique guards và đúng source identity.

Nếu có hai native tasks cùng logical key do bug cũ, đừng chỉ lấy task đầu tiên rồi xóa mapping còn lại. Kiểm server state/scope và áp policy dedup/cancel an toàn; giữ evidence để sửa nguyên nhân tạo duplicate.

## 13. Kế hoạch kiểm thử có fault injection

### 13.1. Các lớp kiểm

| Lớp | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| State/decision unit | Transition/retry/eligibility đúng? | Expiration không thành CANCELLED |
| Repository concurrency | Claim/fencing thật có atomic? | Hai runners claim cùng row |
| Scripted server | Side effects/idempotency đúng? | Commit rồi drop response |
| Native scheduler adapter | Đăng ký/constraints/stop đúng? | WorkManager/BGTask handlers |
| Native transfer integration | OS task mapping/relaunch đúng? | Background session adoption |
| Device E2E | Dữ liệu qua interruption còn? | Upload, kill, reopen, ACK |

Fake deterministic giúp tạo ordering; native/device tests giúp xác minh APIs thật. Không thay remote idempotency test bằng mock client luôn trả cùng receipt nếu server chưa có implementation.

### 13.2. Server test counters

~~~yaml
scenario: commit_then_drop_response
operationId: OP-BG-420-1
payloadRevision: 1
server:
  commitBusinessEffect: true
  dropFirstResponseAfterCommit: true
expectedAfterRecovery:
  submittedAttempts: "at least two requests may occur"
  businessEffectCount: 1
  canonicalReceiptIdentity: "same result for the logical operation"
client:
  finalState: ACKNOWLEDGED
  operationIdUnchanged: true
  originalsDeletedBeforeAck: false
~~~

Counter request attempts khác effect count. Test không nên assert chỉ có một HTTP request trong scenario cố ý retry; yêu cầu là một business effect với nhiều deliveries có thể có.

### 13.3. Barriers cho local races

Controlled barriers đặt ở:

~~~text
after candidate read, before conditional claim
when old runner has sent request but before reply
after lease reclaim by new generation
before stale checkpoint/ACK commit
after producer commits new operation, before old drain exits
after OS task created, before mapping persisted
before account switch, while transfer completion waits
~~~

Không dùng sleep ngẫu nhiên để “hy vọng race xảy ra”. Scheduler test APIs/harness có thể kích hoạt handler, nhưng forced invocation không chứng minh OS sẽ chọn đúng thời điểm trong production.

### 13.4. Process death test có ngữ cảnh

Ghi app/process IDs trước/sau, state/checkpoint và exact kill/termination action. Android force-stop, user iOS force-quit và system process termination khác nhau; không gộp thành một restart PASS.

Phần UI restoration đã có dự án riêng. Ở bài này assertion chính là operation/receipts/files/ownership hội tụ đúng, dù navigation không trở lại cùng màn hình. Nếu OS condition không xảy ra, ghi NOT_REPRODUCED cho condition ấy.

### 13.5. Native scheduler test scope

Android WorkManager tests kiểm request constraints/enqueue policy và worker result mapping. iOS handler tests kiểm registration/config/expiration completion gate theo môi trường phù hợp. Device runs quan sát execution thật và các giới hạn power/network.

Nếu BGTask không được OS launch trong cửa sổ exploratory, đó không phải bằng chứng operation logic fail hoặc PASS. Tách handler logic test với OS scheduling observation.

### 13.6. Kiểm nguồn dữ liệu và retention

Trước mỗi case độc lập, seed 30 reports/8 originals cùng checksums/owner. Sau interruption trước ACK, so count **và** bytes còn đọc được; row reference còn không đủ.

Sau ACK, cleanup test xác minh chỉ files đủ điều kiện bị xóa, shared references còn được giữ. Không dùng user data thật để tạo low-storage/kill scenarios.

### 13.7. Đo hiệu năng theo budget

Đo thời gian từng step, bytes retransmitted, CPU/memory, energy/network behavior và queue age trên thiết bị đại diện. Một scheduler delay dài không giống runner CPU chậm; metrics phải tách eligible-wait, OS-wait, network và processing.

Không báo p95 từ một sample. Nếu chưa có đủ runs, ghi individual measurements/NOT_RUN và thiết kế budget phù hợp sản phẩm thay vì một SLA nền tảng không bảo đảm.

## 14. Ma trận 48 ca BG-01–BG-48

### 14.1. Trạng thái execution

Các ca dưới đây là **kế hoạch chưa thực thi**. Mỗi record có platform/build, scheduler/transfer API, operation/attempt/claim metadata, expected/observed và evidence. PASS cần lần chạy thật; BLOCKED/NOT_RUN không được tính PASS, N/A cần lý do kiến trúc.

### 14.2. Durable intent và local ownership

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| BG-01 | Double tap Gửi cùng payload intent | Một operation identity bền vững |
| BG-02 | Domain commit xong, enqueue fail | Operation còn READY và có recovery wake-up |
| BG-03 | Process chết trước enqueue | Startup/sweep tìm lại operation |
| BG-04 | Hai runners claim cùng row | Chỉ một conditional claim thành công |
| BG-05 | Lease cũ hết, runner mới claim | Generation mới; old writes bị fence |
| BG-06 | Old runner finally release sau reclaim | Không clear claim mới |
| BG-07 | Wall clock đổi/reboot | Policy recovery không tạo ownership giả |
| BG-08 | Foreground và background cùng drain | Chung claim/idempotency rules |

### 14.3. Remote idempotency và outcomes

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| BG-09 | Server commit rồi response mất | Retry/query cùng key, effect count một |
| BG-10 | Hai requests cùng operation key | Server serialize/dedup trong effect boundary |
| BG-11 | Cùng key nhưng payload khác | Reject conflict, không trả success sai |
| BG-12 | Local ACK commit fail | Reconcile canonical result, không new operation |
| BG-13 | Dedup retention ngắn hơn retry window | Contract gap BLOCKED/mitigation rõ |
| BG-14 | Business revision conflict | Không overwrite/retry mù |
| BG-15 | B query operation A | Backend DENY |
| BG-16 | Server side effect ngoài transaction | Dedup/outbox design kiểm riêng, không giả atomic |

### 14.4. Checkpoint và source assets

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| BG-17 | Part ACK mất trước local checkpoint | Query server parts và hội tụ đúng |
| BG-18 | Local progress vượt server confirmed | Không bỏ qua phần chưa được server xác nhận |
| BG-19 | Source revision thay đổi | Không tiếp tục session cũ với bytes mới |
| BG-20 | Retry cùng part identity | Không duplicate final object/effect |
| BG-21 | Finalize response mất | Idempotent finalize/status query |
| BG-22 | Source file bị cache cleanup | Recoverable data failure, không fake ACK |
| BG-23 | ACK chưa có, 30 reports/8 originals | Counts/bytes/owner còn |
| BG-24 | ACK có nhưng file còn reference khác | Cleanup giữ file cần thiết |

### 14.5. Android scheduler

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| BG-25 | Enqueue unique KEEP nhiều lần | Scheduling behavior đúng, operation không nhân bản |
| BG-26 | New operation tới lúc drain sắp kết thúc | Không lost wake-up vĩnh viễn |
| BG-27 | Constraints mất giữa step | Cancellation/checkpoint recovery đúng |
| BG-28 | Worker bị stop | Không dựa Result sau stop làm domain ACK |
| BG-29 | Process/reboot theo scope hỗ trợ | Work/operation được rediscover đúng |
| BG-30 | Force-stop negative control | Ghi behavior riêng, không giả normal kill |
| BG-31 | Periodic sweep không đúng phút | UI/domain không hứa deadline sai |
| BG-32 | Worker input chứa token/bytes | Configuration/privacy gate FAIL |

### 14.6. iOS processing và background transfer

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| BG-33 | BGTask handler bị expiration | Cancel ngắn, completion gate một lần |
| BG-34 | Normal finish race với expiration | Không double-complete app logic |
| BG-35 | BGTask chưa được OS launch | Logic test và scheduling observation tách |
| BG-36 | File-backed transfer sau system termination | Reassociate session/tasks theo API scope |
| BG-37 | User force-quit | Không hứa auto-relaunch như system terminate |
| BG-38 | Native task có nhưng local mapping thiếu | Enumerate/correlate, không tạo duplicate ngay |
| BG-39 | Local mapping có, native task vắng | Query server trước retry mới |
| BG-40 | Local lease hết, native transfer còn active | Adopt/reconcile external ownership |

### 14.7. Session, lỗi và release

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| BG-41 | Logout A/B login trong transfer | Không dùng B token/ghi A result vào B |
| BG-42 | Credential/file locked khi task chạy | Waiting/recovery, không plaintext fallback |
| BG-43 | User hủy sau server có thể commit | Persist cancel intent và reconcile trung thực |
| BG-44 | Auth/validation rejection | Waiting/permanent state có hành động, không loop vô hạn |
| BG-45 | Temporary network failure | Bounded retry/backoff, giữ intent |
| BG-46 | Duplicate completion/delegate event | Idempotent local apply dưới đúng ownership |
| BG-47 | Mandatory data case fail, tổng rate cao | NO-GO theo gate, không tính điểm bù |
| BG-48 | E2E enqueue → interrupt → resume → ACK | Evidence đủ đúng platform/channel scope |

### 14.8. Mẫu record

~~~yaml
caseId: BG-09
platform: "actual Android or iOS"
build: "exact signed test candidate"
operationId: OP-BG-420-1
payloadRevision: 1
attempts: "actual attempt references"
claimGenerations: "actual observed sequence"
fault: "server commits then drops first response"
expected:
  businessEffectCount: 1
  operationIdUnchanged: true
  finalState: ACKNOWLEDGED
  originalsDeletedBeforeAck: false
observed: NOT_RUN
status: NOT_RUN
evidence: []
owner: "assigned reviewer role"
~~~

## 15. Milestones và sản phẩm phải nộp

### 15.1. M0 — Định nghĩa semantics

Nộp operation identity/payload immutability, states, cancellation meanings, server idempotency/retention và mức resume được hứa. Chốt safety/liveness assertions và source ownership trước khi chọn background API.

Exit criterion: reviewer biết retry nào giữ operation ID, event nào cho phép cleanup và trường hợp nào cần reconciliation thay vì gửi lại mù.

### 15.2. M1 — Durable enqueue và claim

Triển khai enqueue transaction, duplicate-intent guard, eligible query, claim conditional và fencing writes. Dùng repository integration tests cho concurrency, stale release và process-reopen recovery.

Exit criterion: hai runners không cùng sở hữu local row; old runner không ghi đè claim mới; persist-before-enqueue gap có đường rediscovery.

### 15.3. M2 — Server contract và resumable steps

Triển khai scripted server hoặc sandbox có dedup effect boundary, status query và transfer protocol đã chọn. Nối immutable source, receipts/checkpoints và finalize/reconcile.

Exit criterion: commit-response-loss có nhiều requests nhưng một business effect; source changed/partial transfer không bị báo full success.

### 15.4. M3 — Native adapters

Android nối WorkManager constraints/unique policy/worker mapping. iOS nối BGTask handler completion/expiration và background session/task mapping nếu dùng. Foreground drain dùng cùng domain runner.

Exit criterion: scheduler states không bị dùng thay domain ACK; platform constraints/limitations được ghi và handlers có evidence trong scope.

### 15.5. M4 — Reliability và account boundary

Inject faults ở từng crash window, test logout/locked storage/cancel, native task adoption và cleanup references. Ghi 30 reports/8 originals trước ACK trong mỗi case độc lập.

Exit criterion: không mất dữ liệu/owner, không tạo operation mới do retry, external transfer không nhân bản vì lease timeout.

### 15.6. M5 — Release candidate và bàn giao

Kiểm exact signed candidate trên Android/iOS scope, collecting logs/counters/receipts đã redacted. Lập open findings, operational runbook và decision có owner.

Exit criterion: mandatory checks có evidence đạt; phần thiếu được BLOCKED/NOT_RUN trung thực; không gọi local prototype là production đã phát.

## 16. Bài tập độc lập A–J

### 16.1. Cách làm

Các phần A–J độc lập, trừ timeline trong cùng phần. Mọi IDs/counts là synthetic. Hãy nêu state, danh tính phải giữ, side effects được phép và evidence cần có trước khi xem mục 17.

Không trả lời chỉ bằng “dùng WorkManager” hoặc “bật Background Modes”: scheduler choice không tự giải quyết transaction, duplication hoặc source durability.

### 16.2. A — Phân loại danh tính

Một user intent Gửi tạo operation `OP-BG-420-1`. Android enqueue hai WorkRequests ở hai lần app mở; worker chạy ba attempts, phát bốn HTTP requests vì một response mất.

Nộp danh tính nào phải giữ qua toàn bộ quá trình, danh tính nào có thể đổi và số HTTP requests có đủ để kết luận đã tạo bốn business effects không. Server cần evidence gì?

### 16.3. B — Claim race

Runner A và B cùng thấy operation READY. A conditional update thành công, claim generation tăng 6→7. B update với expected version cũ trả row count 0.

Nộp ai được gửi bước tiếp, B cần làm gì và vì sao một in-memory Boolean ở từng runner không bảo vệ được ca này. Nếu B vẫn gửi request, local fencing có tự ngăn remote effect không?

### 16.4. C — Stale completion

Timeline:

~~~text
09:00 UTC: A claims generation 7 and sends request.
09:03 UTC: A loses execution; its lease is later considered expired.
09:05 UTC: B reclaims generation 8 and starts reconciliation.
09:06 UTC: A's success callback arrives.
~~~

Nộp điều kiện A phải kiểm trước checkpoint/ACK, canonical result được lấy lại thế nào và vì sao A không được clear ownerAttemptId của B trong finally.

### 16.5. D — Tính phần upload còn lại

Asset 20 MiB chia parts 4 MiB. Local progress từng báo 10 MiB gửi đi. Sau gián đoạn, server status xác nhận chỉ parts 0 và 1 đã commit; part 2 chưa có receipt.

Nộp tổng số parts, số bytes/MiB server đã xác nhận, phần còn cần theo protocol và vì sao không resume ở offset 10 MiB chỉ từ local progress.

### 16.6. E — Commit response mất

Server đã áp dụng `OP-BG-420-1` một lần và giữ canonical receipt. Client chưa ACK local. Retry path tạo ID mới `OP-BG-420-2` rồi gửi cùng payload.

Nộp lỗi design, ID cần dùng, hai cách recovery hợp lệ theo lab contract và assertion server phải kiểm để chứng minh không duplicate effect.

### 16.7. F — WorkManager KEEP race

Worker query thấy eligible queue rỗng. Ngay sau đó producer commit operation mới và enqueue KEEP cùng unique name khi worker cũ chưa FINISHED. Enqueue mới bị bỏ; worker cũ trả success mà không query lại.

Nộp vì sao durable intent vẫn có nhưng wake-up có thể mất, một cơ chế rediscovery/wake-generation phù hợp và test barrier cần đặt. Unique work có tự chữa race này không?

### 16.8. G — External transfer còn sống

App iOS bị system terminate. Background URLSession task T còn active. Local CPU lease của operation hết. App relaunched thấy lease expired và tạo task T2 mà không enumerate/reconcile.

Nộp bug, mapping/queries cần làm trước tạo task mới và vì sao operation lease không đại diện lifetime của OS task. Nếu server dedup được business effect, duplicate transfers có còn là vấn đề không?

### 16.9. H — Completion và cancellation

BGTask expiration handler và normal runner completion cùng đến. Handler gọi completed(false), normal path gọi completed(true). Một developer coi task expired là user đã hủy nghiệp vụ và xóa pending row.

Nộp hai lỗi riêng, gate cần có và state operation nên giữ khi chỉ OS hết thời gian. Khi nào explicit cancel cần protocol/reconciliation khác?

### 16.10. I — Test percentage

Có 48 planned checks: 42 PASS, 2 FAIL, 2 BLOCKED, 1 NOT_RUN và 1 N/A có lý do. Một FAIL là server tạo hai hiệu ứng cho cùng operation; đó là mandatory gate.

Nộp số checks có kết quả PASS/FAIL, số chưa đủ evidence, tỷ lệ PASS trong checks có kết quả và decision. Không cộng N/A vào PASS.

### 16.11. J — Originals và ownership

Trước interruption có 30 reports/8 originals pending của A. Sau restart có 30 reports nhưng chỉ 7 originals đọc được. B đăng nhập, runner dùng current token B để gửi operation A.

Nộp tỷ lệ originals còn dùng được, hai mandatory failures và expected state/scope của pending operation A. Metadata row có path còn không thay dữ liệu nào?

### 16.12. Hồ sơ cuối dự án

Người học nộp:

1. Operation/attempt/scheduler/transfer identity map.
2. Durable state machine và enqueue/claim/fencing contract.
3. Server idempotency/retention/reconciliation specification.
4. Checkpoint/source immutability/transfer ownership design.
5. Android/iOS scheduler adapters với limitations.
6. BG-01–BG-48 test statuses và evidence theo lớp.
7. Crash-window và account-boundary reports.
8. Bài A–J tự giải cùng phép tính/assumptions.
9. Release gates, runbook và maintainer ownership.

Không nộp tokens, signed upload URLs, database hoặc ảnh người dùng thật. Fixtures phải được kiểm soát để lỗi test không làm mất dữ liệu thật.

## 17. Đáp án tự đối chiếu

### 17.1. A — Một logical operation, nhiều executions

`OP-BG-420-1` cùng semantic payload/owner phải giữ. Scheduler request IDs, attempt IDs và HTTP request correlation có thể đổi theo scope của chúng. Bốn HTTP requests chưa chứng minh bốn business effects.

Server cần counters/receipts ở effect boundary: dedup key đúng owner/operation, fingerprint đúng và canonical result một lần. Client chỉ nhìn response count không đủ chứng minh server không duplicate.

### 17.2. B — Chỉ A có claim hợp lệ

A được thực hiện bước tiếp theo dưới generation 7. B phải coi row count 0 là claim thất bại, tìm eligible khác hoặc kết thúc/yield theo policy; không dùng snapshot đọc cũ để tiếp tục.

Boolean riêng của hai runner không chia sẻ transaction authority. Nếu B vẫn gửi, local fencing chỉ có thể chặn local writes; remote safety còn cần server idempotency/authorization. Đây vẫn là bug cần sửa dù server dedup che được hậu quả nghiệp vụ.

### 17.3. C — Generation 7 không ghi lên generation 8

A phải kiểm operation/attempt/generation còn sở hữu trước mỗi write. Khi B đã generation 8, A checkpoint/ACK/release phải bị từ chối. A không clear claim B ở finally.

B có thể query server operation/transfer status và lấy canonical result của cùng operation; hoặc idempotent resubmit theo contract. Effect có thể đã xảy ra từ request A nhưng local state vẫn cần hội tụ qua owner hợp lệ.

### 17.4. D — Còn 12 MiB theo status server

Có **5 parts**. Parts 0 và 1 xác nhận **8 MiB = 8.388.608 bytes**. Còn **3 parts = 12 MiB = 12.582.912 bytes** theo dữ kiện server chưa có các parts 2–4.

Local 10 MiB là progress transport, không xác nhận server commit offset ấy. Tiếp tục part 2 theo stable part identity/range sau reconciliation, không tự skip thêm 2 MiB chưa được server xác nhận.

### 17.5. E — Giữ operation key gốc

Tạo `OP-BG-420-2` do mất response làm server có thể coi là ý định mới. Giữ `OP-BG-420-1` và payload gốc. Query canonical status hoặc retry cùng key theo idempotency contract đều có thể lấy lại kết quả.

Assertion là business effect count **1**, canonical receipt nhất quán và client cuối ACK local đúng operation. Số network attempts có thể lớn hơn một và không tự là failure.

### 17.6. F — Unique work không là durable wake-up protocol

Operation mới đã bền vững nhưng không còn future execution được bảo đảm từ enqueue bị bỏ. Cần durable needs-drain generation/coordination với completion, startup/foreground scan hoặc periodic safety reconciliation phù hợp sản phẩm.

Đặt barrier sau worker empty-query và trước finish, rồi commit/enqueue ở producer. Test phải chứng minh operation cuối được rediscover; chỉ assert một WorkRequest cùng tên không bắt được liveness gap.

### 17.7. G — Lease local không thu hồi OS task

T còn active nên tạo T2 không reconciliation là duplicate-transfer bug. Recreate đúng session, enumerate/adopt tasks, đối chiếu logical transfer key/mapping và server status trước quyết định tạo mới.

Server dedup business effect không xóa chi phí duplicate bytes, pin, quota hoặc races callback/mapping. Remote idempotency là lớp bảo vệ cuối, không lý do để giữ client nhân bản transfers.

### 17.8. H — Completion gate và nghiệp vụ độc lập

Hai paths cần single-completion gate thread-safe để app không gọi hoàn tất hai lần. OS expiration chỉ kết thúc execution opportunity; operation giữ pending/checkpoint/retry/reconcile state theo điểm dừng, không bị xóa.

User explicit cancel là intent khác cần persist CANCEL_REQUESTED, cancel transport best effort và reconcile server outcome nếu request có thể đã commit. Hết thời gian không tự tạo intent ấy.

### 17.9. I — 95,45% vẫn NO-GO

Có **44 checks có PASS/FAIL**, **3 checks chưa đủ evidence** gồm 2 BLOCKED và 1 NOT_RUN. N/A loại khỏi phạm vi theo lý do, không là PASS. Tỷ lệ trong checks có kết quả là `42/44≈95,45%`.

Duplicate business effect cho cùng operation là mandatory FAIL nên **NO-GO**, bất kể overall rate. Cần sửa server/client contract và retest crash/concurrency windows liên quan.

### 17.10. J — Hai ranh giới đều thất bại

Originals còn đọc được `7/8=87,5%`; có **1 original không còn dùng được** trước ACK, là data integrity FAIL. Dùng B token gửi operation A là ownership/authorization integration FAIL.

Giữ operation scope A và chờ credential/reauth/recovery của A theo policy, không đổi owner để queue trống. Metadata path còn không thay original bytes; cần điều tra deletion/access loss và khôi phục nếu có nguồn hợp lệ.

## 18. Runbook xử lý lỗi và quan sát

### 18.1. Dữ kiện trước khi điều tra

~~~text
app/platform/build and OS/device
scheduler API/request reference and actual stop reason
operationId, immutable payload revision/fingerprint reference
originating account scope test label
attemptId, claim generation and lease context
native session/task mapping when applicable
last durable checkpoint and server canonical status
network attempt count versus business effect count
source asset revision/bytes availability
expected/observed and evidence references
~~~

### 18.2. Operation nằm READY nhưng không chạy

Kiểm operation có đủ điều kiện không, nextEligibleAt, auth/source availability, scheduler submit result, pending request và registration/config. Tách OS chưa cấp cơ hội với lost wake-up của app.

Nếu durable intent có nhưng scheduler request vắng, chạy reconciliation/wake protocol được thiết kế. Không tạo operation mới cho cùng user intent hoặc ép polling mỗi giây để che liveness bug. BGTask exploratory không launch trong cửa sổ quan sát cần ghi đúng, không tự kết luận store hỏng.

### 18.3. CLAIMED quá lâu

Kiểm owner attempt còn sống không, clock/lease policy, external transfer có active không và claim có thể reclaim theo điều kiện nào. Nếu external task còn, adopt/reconcile thay vì chỉ reset READY.

Nếu process cũ chết và không có external ownership, reclaim bằng transaction có generation mới. Old callbacks sau đó phải bị fence. Không bulk update mọi CLAIMED thành READY khi app launch nếu có process/extension khác còn hợp lệ.

### 18.4. Requests trùng hoặc hiệu ứng trùng

Đếm riêng scheduler executions, network deliveries và business effects. Kiểm stable operation ID/payload, local claim races, transfer duplicate creation và server dedup transaction/retention.

Nếu effect count lớn hơn một cho cùng logical operation, chặn release/rollout theo quy trình. Không coi unique WorkManager name là bằng chứng server đúng; cũng không xóa local receipt để “thử lại sạch” khi evidence cần giữ.

### 18.5. Upload liên tục bắt đầu từ đầu

Kiểm mức resume đã hứa, source immutability, server session expiry, part receipts và status query. Có thể API chỉ hỗ trợ whole-file retry; khi ấy không được gọi là part resume.

Nếu part protocol hỗ trợ, kiểm client có tạo session mới mỗi attempt hoặc dùng offset local thay server confirmed state không. Đo retransmitted bytes để phân biệt resume logic lỗi với server yêu cầu reset session có lý do.

### 18.6. UI báo xong nhưng dữ liệu chưa có

Truy nguồn trạng thái UI: scheduler SUCCEEDED, native bytes completion hay canonical operation receipt? Kiểm response validation/local transaction và correlation tới đúng operation/payload/account.

Fix mapping UI từ durable domain state. Nếu server success mà local commit fail, để reconciliation lấy lại canonical result; không báo success giả hoặc tạo mutation ID mới.

### 18.7. Originals mất sau interruption

Dừng cleanup liên quan và giữ evidence/remaining sources theo quy trình. Kiểm cache policy, file access lifetime, task handoff, source reference count và cleanup condition có dùng scheduler completion thay ACK không.

Metadata row còn không chứng minh file bền vững. Retest count và actual readable bytes qua crash windows. Không yêu cầu uninstall/clear app để xử lý case có pending dữ liệu chưa phục hồi.

### 18.8. Background transfer của A xuất hiện khi B active

Kiểm originating scope trong mapping/delegate, credential selection và local apply path. B không adopt operation A như dữ liệu của mình; completion vẫn cần partition đúng dù UI B đang mở.

Theo policy, cancel/fence/reconcile old transfers và bảo vệ notification/log payload. Client token generation không thay server authorization; kiểm backend và session revoke behavior khi cần.

### 18.9. Metrics có thể hành động

| Metric | Giúp phân biệt |
| --- | --- |
| Eligible queue age | Công việc đủ điều kiện nhưng chưa tiến triển |
| OS opportunity delay | Scheduler chưa launch khác runner chậm |
| Claim conflict/stale write rejected | Concurrency/fencing behavior |
| Attempts per operation | Retry/churn khác số business effects |
| Server dedup replay count | Deliveries lặp đã được bảo vệ |
| Bytes retransmitted | Chất lượng resume/transfer efficiency |
| Reconciliation outcomes | Remote committed/pending/unknown |
| Originals missing before ACK | Data loss gate cần xử lý ngay |
| Wrong-scope apply rejected | Account/session boundary |

Metric cần denominator/time window và privacy policy. Không dùng queue age một mình để blame scheduler nếu operation đang waiting-user hoặc source missing.

## 19. Nghiệm thu và bàn giao

### 19.1. Mười sáu release gates

| Gate | Điều kiện bắt buộc khi áp dụng | Evidence |
| --- | --- | --- |
| BG-G01 | Logical operation/payload identity ổn định | Enqueue/retry assertions |
| BG-G02 | Persist trước scheduler submit | Crash-window test |
| BG-G03 | Operation không mất wake-up vĩnh viễn | Reconciliation/liveness test |
| BG-G04 | Atomic claim và conditional writes | Repository concurrency tests |
| BG-G05 | Old attempt bị fence sau reclaim | Late callback/release tests |
| BG-G06 | Server dedup cùng effect boundary | Parallel/commit-loss tests |
| BG-G07 | Retention đủ retry/recovery window | Backend contract review |
| BG-G08 | Checkpoint/receipts đúng source revision | Part/status reconciliation |
| BG-G09 | Native task handoff/adoption không nhân bản | Mapping/crash tests |
| BG-G10 | Scheduler stop không thành business cancel/ACK | State mapping tests |
| BG-G11 | Android constraints/unique/wake policy đúng | WorkManager/native evidence |
| BG-G12 | iOS expiration/session lifecycle đúng | BGTask/URLSession scope evidence |
| BG-G13 | Account/auth/protected-data boundary đúng | A/B/locked-device tests |
| BG-G14 | Originals/domain data giữ tới điều kiện cleanup | 30/8 fixtures và bytes |
| BG-G15 | Telemetry/retry/performance có giới hạn | Metrics/budget/redaction |
| BG-G16 | Decision/limitations/owner rõ | Dossier và open findings |

Mandatory FAIL dẫn NO-GO; mandatory thiếu evidence dẫn BLOCKED. Không dùng tỷ lệ PASS chung hoặc rubric cao để chấp nhận duplicate effect, mất original hay gửi sai account.

### 19.2. Rubric học tập

| Nhóm | Trọng số |
| --- | ---: |
| Operation contract và durable state | 20% |
| Claim/fencing và server idempotency | 25% |
| Checkpoint/resume/reconciliation | 20% |
| Android/iOS native adapters | 15% |
| Fault tests, evidence và observability | 15% |
| Documentation/demo/handover | 5% |

Điểm số phản ánh chất lượng học tập sau hard gates. Prototype chỉ dùng fake server không được báo backend production idempotency đã được kiểm.

### 19.3. Checklist trước bàn giao

- [ ] Operation, attempt, scheduler và transfer IDs có semantics riêng.
- [ ] Payload/source revision bất biến trong cùng operation.
- [ ] Enqueue transaction và duplicate-intent guard được kiểm.
- [ ] Persist/enqueue gap có rediscovery path.
- [ ] Claim atomic, mọi progress/ACK/release có fencing.
- [ ] Lease recovery xét clock/process/external ownership.
- [ ] Server dedup gắn owner/payload và hiệu ứng transaction.
- [ ] Dedup retention/reconciliation hỗ trợ retry window được hứa.
- [ ] Checkpoint dựa receipts/status được xác nhận, không local bytes đơn thuần.
- [ ] OS transfer handoff có mapping và orphan/adoption recovery.
- [ ] WorkManager KEEP/stop/constraints không bị hiểu quá guarantee.
- [ ] BGTask completion gate và background session relaunch scope có evidence.
- [ ] User cancel, OS expiration, screen close và logout được tách.
- [ ] 30 reports/8 originals còn đọc được trước ACK trong fixture.
- [ ] A→B không đổi owner hoặc dùng B credentials gửi A operation.
- [ ] Unknown remote outcome không tạo operation ID mới.
- [ ] Logs/artifacts không chứa secrets/user data thật.
- [ ] Release candidate, platform limitations và maintainer được ghi.

### 19.4. Mẫu dossier

~~~yaml
project: FieldLog-Durable-Sync
candidate: "exact Android/iOS build references"
operationContract: "identity/payload/state revision"
localOwnership: "claim/fencing/lease recovery implementation"
serverContract: "dedup effect boundary, retention and status query"
transferStrategy: "whole-file logical retry OR verified part protocol"
sourcePolicy: "immutable asset revision and retention"
androidAdapter: "WorkManager configuration and wake protocol"
iosAdapter: "BGTask and/or background URLSession integration"
testPlan: "BG-01..BG-48 statuses with evidence"
crashWindows: "observed fault points and outcomes"
dataInvariant: "30 reports / 8 originals / original owner before ACK"
metricsAndPrivacy: "budget and redaction review"
openFindings: "owner and remediation"
decision: "GO / NO_GO / BLOCKED within stated scope"
approval: "actual authorized workflow reference or NOT_APPROVED"
~~~

## 20. Tài liệu đối chiếu và điểm kết thúc

### 20.1. Nguồn chính thức

- [Android — Task scheduling](https://developer.android.com/develop/background-work/background-tasks/persistent): persistent work và lựa chọn WorkManager.
- [Android — Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, observation và cancellation.
- [Android — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, retry và request configuration.
- [Android — CoroutineWorker](https://developer.android.com/reference/kotlin/androidx/work/CoroutineWorker): execution/stop/coroutine API behavior.
- [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks): framework và task kinds.
- [Apple — BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask): processing task và interruption.
- [Apple — BGTask expirationHandler](https://developer.apple.com/documentation/backgroundtasks/bgtask/expirationhandler): dừng/cleanup khi thời gian sắp hết.
- [Apple — Background URLSession configuration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)): transfers ngoài process và relaunch conditions.
- [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background): session/delegate integration và limitations liên quan transfers.

Kiểm đúng SDK/OS/framework version thực, đặc biệt permissions/capabilities, execution quotas, foreground service rules và background transfer behavior. API upload/idempotency của FieldLog là hợp đồng riêng của lab; tài liệu scheduler không cung cấp thay server guarantees.

### 20.2. Điều cần giữ khi hoàn thành

Tác vụ có thể tiếp tục vì **ý định và tiến độ đúng nghĩa đã được lưu**, chứ không vì giữ được một object worker trong memory. Tác vụ không tạo hiệu ứng trùng vì local ownership và remote idempotency bảo vệ đúng ranh giới, không vì scheduler chỉ được enqueue một lần.

Mỗi lần OS cấp cơ hội, runner đọc state, claim có điều kiện, reconcile điều chưa biết và làm một bước bounded. Khi bị ngừng, nó để lại state đủ cho lần sau; khi có canonical result, nó commit đúng operation/owner trước khi báo hoàn tất. Android và iOS có execution models khác nhau, nhưng cùng phải giữ dữ liệu pending, tôn trọng account scope và nói trung thực phần nào đã được kiểm chứng.
