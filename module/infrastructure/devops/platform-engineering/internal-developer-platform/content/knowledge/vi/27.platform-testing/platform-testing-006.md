# Kiểm thử gửi lặp, chạy đồng thời và khôi phục công việc bị gián đoạn

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao request, message và provider operation có thể được gửi hoặc thực thi nhiều lần, kể cả khi client chỉ gửi một lần.
2. Phân biệt retry, redelivery, duplicate submission, replay và concurrent execution; xác định rủi ro side effect ở từng tình huống.
3. Thiết kế idempotency contract cho self-service API và provisioning workflow, gồm key scope, request fingerprint, response replay, retention và conflict behavior.
4. Kiểm thử optimistic concurrency, compare-and-swap, database constraints, atomic quota reservation, lease và fencing token để ngăn race condition.
5. Xác minh durable workflow có thể tiếp tục sau worker crash, pod restart, queue redelivery, network timeout hoặc provider response bị mất.
6. Thiết kế retry policy có phân loại lỗi, exponential backoff, jitter, deadline, retry budget và circuit breaker; tránh retry storm và duplicate resources.
7. Kiểm thử outbox/inbox, message acknowledgment, deduplication, ordering, poison message và dead-letter queue.
8. Xử lý partial failure bằng saga, compensating action và reconciliation; giữ lại operation/resource ownership và cleanup obligation sau restart.
9. Tạo deterministic concurrency tests, fault-injection scenarios và chaos experiments có giới hạn cho IDP.
10. Tích hợp reliability tests vào CI/CD và theo dõi duplicate side effects, retry amplification, conflict rate, recovery time và orphaned resources.

## 1. Bối cảnh: một request có thể tạo ra hai resource

Developer nhấn nút “Create workspace” một lần. Portal gửi request tới self-service API, nhưng response bị timeout trên đường về. Developer không biết request đã được xử lý hay chưa nên nhấn lại. API nhận hai request và hai worker tạo hai workspace. Một workspace được ghi vào catalog, workspace còn lại bị bỏ quên nhưng vẫn tính phí.

Một số tình huống tương tự:
- Gateway retry POST sau khi upstream đã commit nhưng response chưa về.
- Queue giao lại message vì worker xử lý xong nhưng chết trước khi acknowledge.
- Worker bị restart sau khi provider tạo database nhưng trước khi lưu provider resource ID.
- Hai worker cùng nhận một operation do visibility timeout ngắn hơn thời gian xử lý.
- Hai developer cùng yêu cầu tên service giống nhau trong cùng namespace.
- Hai request cùng đọc quota còn một slot rồi cùng provision resource.
- Một event cũ đến sau event mới và ghi đè state hiện tại.
- Provider SDK tự retry request trong khi adapter cũng có retry loop.
- Scheduler chạy lại job hết lease nhưng worker cũ vẫn còn sống và tiếp tục side effect.
- Delete và update chạy đồng thời, khiến resource bị tạo lại sau khi đã xóa.
- Retry một thao tác không idempotent như cấp IP, tạo secret version hoặc gửi notification.
- Compensation chạy hai lần và xóa nhầm resource đã được một operation mới nhận ownership.
- Một operation bị cancel nhưng event READY đến muộn khiến portal hiển thị trạng thái thành công.
- Database transaction đã commit, nhưng outbox event không được publish do process crash.
- Worker đã publish event, nhưng transaction lưu inbox/deduplication record chưa commit nên message bị xử lý lại.

Đây là những tình huống bình thường trong distributed systems. Network timeout không cho biết server đã thực hiện hay chưa. Message queue thường bảo đảm at-least-once delivery, không bảo đảm một handler chỉ chạy đúng một lần. Worker có thể chết ở bất kỳ ranh giới nào giữa hai side effects. Retry là cần thiết để tăng khả năng hoàn tất, nhưng retry không có idempotency và concurrency control có thể biến lỗi tạm thời thành tài nguyên trùng, quota leak hoặc data corruption.

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, self-service API và orchestrator xử lý các workflow dài: tạo repository, workspace, database, network binding, secret reference, deployment và catalog entry. Những workflow này có nhiều provider và nhiều bước bất đồng bộ. Vì vậy, kiểm thử reliability phải chứng minh rằng gửi lặp, chạy đồng thời và khôi phục sau gián đoạn không làm sai kết quả cuối cùng.

> **Nguyên tắc:** không thể giả định một request chỉ chạy một lần. Hãy thiết kế để cùng một logical operation có thể được thử lại an toàn, được điều phối cạnh tranh có kiểm soát và có thể khôi phục từ durable state.

## 2. Phân biệt retry, redelivery, duplicate và replay

Các hiện tượng này dễ bị gọi chung là “retry”, nhưng nguyên nhân và cách kiểm thử khác nhau.

| Hiện tượng | Nguồn phát sinh | Ví dụ | Điều cần kiểm chứng |
|---|---|---|---|
| Client retry | Client/gateway gửi lại | POST timeout, browser gửi lại | Idempotency key và response consistency |
| SDK retry | SDK tự gửi lại request | HTTP 503, connection reset | Tổng retry budget và side effect |
| Queue redelivery | Broker giao lại message | Worker không ACK kịp | Inbox/deduplication và handler idempotency |
| Duplicate submission | Người dùng gửi lại logical request | Double-click hoặc refresh | Request fingerprint và conflict |
| Event replay | Replay event lịch sử | Rebuild consumer state | Event version, ordering và side effects |
| Concurrent execution | Nhiều worker cùng xử lý | Lease hết hạn khi worker cũ vẫn chạy | Fencing token/atomic claim |
| Scheduled rerun | Scheduler chạy lại job | Job timeout bị retry | Job identity và checkpoint |
| Provider retry | Provider/SDK thực hiện lại operation | Retry create sau response loss | Provider idempotency hoặc reconciliation |

### 2.1. Timeout không chứng minh operation thất bại

Một request có thể chưa tới server; đã tới nhưng chưa bắt đầu; đang xử lý; đã commit database; đã gọi provider và tạo resource; đã hoàn tất nhưng response bị mất; hoặc đã trả response nhưng client không nhận được.

Client thường chỉ quan sát được timeout. Không thể suy ra trạng thái side effect từ timeout. Cần operation ID, idempotency key và status endpoint để client hỏi lại kết quả.

### 2.2. At-least-once là giả định thực tế

Queue và retry mechanism thường ưu tiên không mất message. Một message có thể được giao nhiều lần. Thiết kế handler theo at-least-once:
- Mỗi message có message/event ID.
- Consumer ghi nhận đã xử lý một cách bền vững.
- Side effect có idempotency key.
- Duplicate delivery trả kết quả tương đương.
- Event ordering được kiểm soát theo aggregate/version.
- Poison messages được cách ly, không retry vô hạn.

Không tuyên bố exactly-once end-to-end chỉ vì broker có một tính năng exactly-once trong một phạm vi hẹp. Database, queue, provider API và network thường không cùng nằm trong một transaction nguyên tử.

## 3. Logical operation và idempotency contract

### 3.1. Idempotency là gì?

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng logical intent mà trạng thái cuối cùng tương đương với thực hiện một lần.

Ví dụ:
- “Đặt desired replicas = 3” có thể idempotent.
- “Tăng replicas thêm 1” không idempotent nếu gửi lại.
- “Đảm bảo workspace có tên X tồn tại” có thể idempotent nếu scope và ownership được xác định.
- “Tạo workspace mới” không idempotent nếu mỗi lần đều cấp một ID mới.

Idempotency không có nghĩa response phải giống byte-for-byte trong mọi lần. Nó có nghĩa logical operation không tạo thêm side effects ngoài contract; API nên trả cùng operation reference hoặc một representation nhất quán.

### 3.2. Idempotency key

Client tạo một key duy nhất cho một logical request và giữ nguyên key qua mọi retry. Server lưu mapping giữa key, principal/scope, request fingerprint và kết quả operation.

Ví dụ header:

~~~http
POST /api/workspaces
Idempotency-Key: 7f1d9c2a-6b4e-4f45-a9c4-9e2f0f1a1234
Content-Type: application/json
~~~

Key chỉ là ví dụ. Trong production, client cần tạo key đủ ngẫu nhiên và không tái sử dụng cho intent khác.

### 3.3. Scope của key

Idempotency key nên được scope theo tenant/organization, principal hoặc authorized client, operation/endpoint, resource type hoặc logical aggregate và thời gian retention.

Nếu key chỉ unique toàn hệ thống nhưng không gắn principal/scope, một caller khác có thể đoán hoặc dùng lại key để nhận kết quả operation của người khác. Nếu scope quá rộng, một key vô tình tái sử dụng ở endpoint khác có thể xung đột.

### 3.4. Request fingerprint

Lưu hash của normalized request payload và những thuộc tính ảnh hưởng tới semantics:
- Component/service reference.
- Owner/team đã resolve.
- Template/profile version.
- Environment/region.
- Resource options.
- Desired configuration.
- API contract version.

Không đưa secret value vào fingerprint/log. Có thể fingerprint secret reference/version ID hoặc một marker bất biến được phép.

Cùng key và cùng fingerprint: trả lại operation/result hiện có. Cùng key nhưng payload khác: trả conflict, không âm thầm coi là request mới và cũng không thay payload cũ.

### 3.5. Idempotency state machine

| Trạng thái key | Request đến | Hành vi mong đợi |
|---|---|---|
| Chưa tồn tại | Key mới | Atomically claim key và tạo operation |
| IN_PROGRESS | Cùng key/payload | Trả operation ID và current state |
| COMPLETED | Cùng key/payload | Trả kết quả đã lưu hoặc resource reference |
| FAILED_RETRYABLE | Cùng key/payload | Tiếp tục/reconcile theo contract |
| FAILED_FINAL | Cùng key/payload | Trả kết quả lỗi cuối cùng |
| Bất kỳ | Cùng key, payload khác | Conflict |
| Expired | Key hết retention | Xử lý theo retention contract, tránh reuse nguy hiểm |

Không xóa idempotency record quá sớm khi provider operation còn chạy hoặc resource vẫn tồn tại. Retention phải dài hơn khoảng retry/replay có thể xảy ra và phù hợp với business lifecycle.

### 3.6. Atomic claim

Hai request cùng key có thể đến đồng thời. Tạo record idempotency và operation phải có atomic uniqueness guarantee, ví dụ unique constraint trên scope, endpoint và key. Không làm theo kiểu “SELECT trước, nếu không có thì INSERT” mà không có transaction/constraint vì cả hai request có thể cùng thấy chưa tồn tại.

## 4. API behavior khi request được gửi lặp

### 4.1. Response contract

Một API bất đồng bộ có thể trả:
- Request đầu tiên: 202 Accepted, operation ID và status URL.
- Retry cùng key khi operation đang chạy: cùng operation ID và current state.
- Retry cùng key khi hoàn tất: cùng logical result/resource reference.
- Cùng key với payload khác: 409 Conflict.
- Không có key theo policy bắt buộc: 400 Bad Request.
- Key hết hạn: behavior được tài liệu hóa; không tự tạo resource mới nếu có thể còn side effect cũ.

### 4.2. Response replay

Lưu response envelope hoặc đủ dữ liệu để dựng lại response nhất quán:
- HTTP status/operation state.
- Operation ID.
- Resource reference.
- Created timestamp.
- Result version.
- Error category khi terminal failure.

Không cần replay nguyên header nhạy cảm hoặc transient tracing headers. Status URL phải kiểm tra authorization mỗi lần truy cập; idempotency key không phải bearer credential.

### 4.3. Double-click và browser refresh

Test UI:
1. Developer bấm Create hai lần nhanh.
2. Browser gửi cùng logical idempotency key.
3. UI hiển thị một operation.
4. Reload trang.
5. UI truy vấn operation hiện có.
6. Không có resource thứ hai trong provider inventory.

Nếu người dùng thay đổi input và bấm Create lại, đó là intent mới; UI cần sinh key mới. Không tái sử dụng key cũ với payload mới.

### 4.4. Idempotency ở nhiều lớp

Idempotency key ở API không tự động bảo vệ provider side effect. Orchestrator, adapter và provider call cần giữ logical step key ổn định:
- API operation key.
- Workflow step ID.
- Provider request idempotency token nếu hỗ trợ.
- Resource deterministic reference/metadata.
- Reconciliation lookup nếu provider không hỗ trợ key.

Mỗi layer cần contract rõ để tránh tạo key mới mỗi lần retry.

## 5. Thiết kế idempotency cho provisioning workflow

### 5.1. Operation ID và step ID

Một logical operation có thể chứa nhiều step:
- op-123: create workspace.
- step-network: create network binding.
- step-db: create database.
- step-compute: create compute.
- step-secret: create secret binding.
- step-ready: run readiness check.

Mỗi step có stable step ID, input fingerprint, attempt number, state, provider operation/resource IDs, last error category, retry deadline, output reference và compensation status.

Retry một step dùng cùng logical step identity. Attempt ID có thể đổi, nhưng step ID và idempotency semantics phải giữ nguyên.

### 5.2. Durable state trước side effect

Trước khi gọi provider:
1. Persist operation/step intent.
2. Persist idempotency key và input fingerprint.
3. Atomically claim step ownership/lease.
4. Gọi provider.
5. Lưu provider response/resource ID.
6. Cập nhật step state.

Có thể vẫn có crash giữa bước 4 và 5. Vì vậy durable intent chưa đủ; cần provider idempotency hoặc reconciliation để tìm side effect đã xảy ra.

### 5.3. Provider không hỗ trợ idempotency key

Một số provider create API không nhận client token. Có thể dùng:
- Deterministic resource name trong scope.
- Unique tags/labels chứa operation reference.
- Search/describe theo metadata.
- Provider request/operation ID nếu nhận được.
- Reconciliation trước khi retry.
- Lock/lease theo resource identity.
- Manual review nếu không thể xác định side effect.

Không coi resource name duy nhất là bảo đảm tuyệt đối nếu provider eventual consistency hoặc cho phép rename/reuse. Test behavior trong consistency window.

### 5.4. Exactly-once không phải lời hứa thực tế

Có thể đạt effectively-once side effect trong một scope bằng idempotency, atomic state, deduplication và reconciliation. Nhưng khi database, queue và cloud provider không cùng một transaction, không thể giả định exactly-once toàn hệ thống. Hãy định nghĩa guarantee thực tế theo từng boundary.

## 6. Retry policy: chỉ retry lỗi có khả năng phục hồi

### 6.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Retry? |
|---|---|---|
| Validation | Input sai, profile không tồn tại | Không |
| Authorization | 401/403, policy deny | Không; yêu cầu sửa quyền |
| Conflict | Resource name đã dùng, version mismatch | Reconcile hoặc caller sửa |
| Quota | Quota exhausted | Không retry ngay; chờ quota/capacity |
| Rate limit | 429, throttled | Có bounded backoff |
| Transient provider | 502/503, temporary unavailable | Có |
| Network reset/timeout | Không rõ side effect | Reconcile/idempotent trước |
| Credential expired | Token hết hạn | Refresh theo policy rồi retry có giới hạn |
| Permanent provider error | Unsupported region/engine | Không |
| Unknown | Error chưa phân loại | Không retry vô hạn; triage |

### 6.2. Exponential backoff và jitter

Delay cơ bản tăng theo số attempt, sau đó thêm jitter để nhiều worker không retry cùng thời điểm.

~~~text
baseDelay = min(maxDelay, initialDelay * 2^attempt)
sleep = random(0, baseDelay)
~~~

Có nhiều biến thể full jitter/equal jitter/decorrelated jitter. Chọn một thuật toán nhất quán và test boundary. Tôn trọng Retry-After khi provider trả; không vượt total deadline.

### 6.3. Retry budget

Giới hạn max attempts mỗi step, max total elapsed time, max concurrent retries, retry budget theo provider/account, per-operation deadline, per-request deadline và overall workflow deadline.

Retry không nên kéo dài vô hạn và giữ quota/resource lease mãi. Khi hết budget, chuyển operation sang trạng thái có thể điều tra/reconcile thay vì tiếp tục retry nền.

### 6.4. Tránh retry lồng nhau

SDK có thể retry 3 lần, adapter retry 4 lần và orchestrator retry step 3 lần. Tổng số provider calls có thể tăng rất lớn. Đặt một retry budget tổng hoặc ghi nhận rõ attempts ở mỗi layer. Test SDK defaults và adapter retry cùng nhau.

### 6.5. Retry chỉ với thao tác idempotent hoặc đã reconcile

Đối với create:
- Dùng cùng idempotency key nếu provider hỗ trợ.
- Nếu không, tra operation/resource metadata trước khi gửi lại.
- Nếu trạng thái không xác định, đưa vào reconciliation.
- Không tạo request mới với key khác chỉ vì timeout.

Đối với delete:
- Delete lần hai nên trả trạng thái đã xóa/not found theo contract.
- Phân biệt not found do eventual consistency với resource thực sự đã bị xóa.
- Không retry delete theo wildcard.
## 7. Kiểm thử concurrent requests và race conditions

### 7.1. Các loại race thường gặp

- Two creates with same idempotency key.
- Two creates with different keys but same unique resource name.
- Two quota reservations compete for last slot.
- Update and delete run concurrently.
- Two workers claim same queued operation.
- Worker lease expires while old worker is still executing.
- Approval and cancellation happen concurrently.
- Two controllers reconcile same resource.
- Catalog sync and provisioning update same entity.
- Secret rotation and workload fetch overlap.

### 7.2. Test concurrency phải đồng bộ được thời điểm

Không chỉ chạy hai thread rồi hy vọng race xảy ra. Dùng barrier/latch/test hook để cả hai request tới điểm critical cùng lúc:
1. Cả hai đọc initial state.
2. Cả hai chờ barrier.
3. Đồng thời thực hiện claim/reservation/update.
4. Assert invariant sau khi hoàn tất.

Lặp nhiều lần với seed khác nhau để tăng khả năng phát hiện interleavings; giữ seed và event trace khi fail.

### 7.3. Atomic uniqueness

Nếu service name phải unique trong team/namespace, enforce bằng unique constraint hoặc atomic create-if-absent. UI pre-check chỉ giúp UX; nó không bảo vệ race.

Test hai request cùng tên:
- Một request tạo thành công.
- Request còn lại nhận conflict hoặc nhận cùng logical operation theo contract.
- Chỉ một provider resource tồn tại.
- Không có reservation leak.

### 7.4. Quota reservation race

Ví dụ quota còn một database slot, hai request cùng đến:
- Atomic reservation chỉ cho một request giữ slot.
- Request kia được queue/reject theo policy.
- Provision fail phải release reservation.
- Worker crash phải có reservation expiry/reconciliation.
- Retry cùng key không reserve thêm lần nữa.

Kiểm tra tổng resource usage không vượt quota trong mọi interleaving.

### 7.5. Update/delete race

Định nghĩa state transition và revision:
- Delete bắt đầu khi update đang chạy.
- Update đến sau delete.
- Delete được retry.
- Provider event READY đến sau DELETE.
- Reconcile nhìn thấy resource cũ.

Operation mới phải kiểm tra resource revision/state và không được hồi sinh resource đã terminal. Nếu update/delete cùng lúc, một operation thắng theo concurrency contract; operation kia nhận conflict hoặc được serialize.

## 8. Optimistic concurrency, compare-and-swap và versioning

### 8.1. Optimistic locking

Resource record có version/revision. Client cập nhật với version đã đọc:
- Nếu version vẫn khớp: commit và tăng version.
- Nếu version đã đổi: trả conflict/precondition failed.
- Không ghi đè thay đổi mới hơn.

HTTP có thể dùng ETag/If-Match. Database có thể dùng câu lệnh UPDATE có điều kiện WHERE version = expected_version.

### 8.2. Test stale update

1. Worker A và B cùng đọc version 7.
2. A cập nhật thành version 8.
3. B gửi update dựa trên version 7.
4. B phải nhận conflict.
5. State không được lùi về giá trị cũ.
6. B đọc lại và quyết định merge/retry theo business rules.

### 8.3. Compare-and-swap

CAS giúp claim state:
- Chỉ chuyển QUEUED → RUNNING nếu current state vẫn QUEUED và revision khớp.
- Chỉ complete operation nếu worker lease/fencing token vẫn hợp lệ.
- Chỉ release reservation nếu reservation owner/version đúng.

Test nhiều worker cùng CAS; chỉ một worker claim thành công. Các worker còn lại phải bỏ qua hoặc đọc lại state.

### 8.4. Monotonic version

Dùng revision/sequence tăng đơn điệu để loại event cũ. Nếu event revision 12 đến sau revision 13, consumer không được ghi đè state bằng revision 12. Test duplicate, out-of-order và missing sequence.

## 9. Distributed locks, leases và fencing tokens

### 9.1. Khi nào cần lock?

Lock có thể bảo vệ critical section hoặc một resource identity khỏi concurrent mutation. Nhưng lock không tự bảo đảm correctness nếu lease hết hạn trong khi worker cũ vẫn chạy, network partition làm worker không biết lock đã mất, lock service unavailable, lock bị giữ quá lâu, worker restart và mất context, hoặc hai hệ thống dùng hai lock key khác nhau cho cùng resource.

Ưu tiên database constraints/CAS/atomic operations nếu đủ. Dùng distributed lock khi cần serialize workflow trên nhiều process và có fencing.

### 9.2. Lease thay lock vĩnh viễn

Lease có owner, expiry và renewal. Nếu worker không renew, lease hết hạn và worker khác có thể tiếp tục. Worker cũ có thể vẫn đang chạy nên cần fencing token.

### 9.3. Fencing token

Mỗi lần cấp lease tạo token tăng đơn điệu. Downstream resource/store chỉ chấp nhận operation có token mới hơn token đã thấy.

Ví dụ:
- Worker A nhận token 41.
- A bị pause quá lâu, lease hết hạn.
- Worker B nhận token 42 và cập nhật state.
- A thức dậy, gửi update với token 41.
- Storage từ chối update cũ.

Test stale worker tiếp tục sau lease expiry; chỉ lock TTL mà không fencing có thể vẫn bị split-brain.

### 9.4. Lease renewal và clock

Không dựa hoàn toàn vào wall-clock của worker. Lease service là nguồn authority; dùng server-side expiry và safety margin. Test clock skew, renewal timeout, network partition và process pause.

## 10. Queue redelivery, message deduplication và ordering

### 10.1. Acknowledge đúng thời điểm

Nếu ACK trước khi side effect durable, message có thể mất khi worker crash. Nếu ACK sau side effect, message có thể được giao lại khi worker crash giữa side effect và ACK. Do đó handler phải idempotent và ghi nhận xử lý bền vững.

### 10.2. Inbox/deduplication pattern

Consumer có bảng inbox:
- consumer name.
- message/event ID.
- aggregate/resource ID.
- received timestamp.
- processing state.
- result/reference.

Unique constraint trên consumer và message ID giúp phát hiện duplicate. Việc ghi inbox và thay đổi local database state nên nằm trong cùng transaction khi có thể.

### 10.3. Event ordering

Dùng aggregate sequence/version:
- Event 10: PROVISIONING.
- Event 11: READY.
- Event 12: DELETING.

Nếu event 11 đến sau event 12, consumer bỏ qua hoặc reconcile vì revision đã cũ. Không dựa vào timestamp client để quyết định ordering nếu clock không đồng bộ.

### 10.4. Poison messages và DLQ

Message lỗi vĩnh viễn hoặc vượt retry budget cần được chuyển dead-letter queue:
- Lưu message ID, error category, attempts, first/last seen.
- Không lưu secret.
- Có alert và owner.
- Replay cần authorization và idempotency.
- Không replay vô hạn một message gây side effect nguy hiểm.

Test DLQ threshold, manual replay, schema compatibility và duplicate replay.

## 11. Transactional outbox và inbox

### 11.1. Dual-write problem

Một service có thể:
1. Commit operation state vào database.
2. Publish event lên queue.

Nếu commit database thành công nhưng publish thất bại, worker khác không biết operation tồn tại. Nếu publish thành công nhưng DB transaction rollback, consumer nhận event cho operation không tồn tại.

### 11.2. Outbox pattern

Ghi business state và outbox event trong cùng database transaction. Publisher đọc outbox, publish và đánh dấu sent. Publisher có thể publish lặp nếu crash sau publish trước mark-sent; consumer inbox/deduplication xử lý duplicate.

~~~mermaid
flowchart TD
    Request["Handle request"] --> Tx["Database transaction"]
    Tx --> State["Write operation/resource state"]
    Tx --> Outbox["Write outbox event"]
    State --> Commit["Commit atomically"]
    Outbox --> Commit
    Commit --> Publisher["Outbox publisher"]
    Publisher --> Broker["Message broker"]
    Broker --> Consumer["Consumer handler"]
    Consumer --> Inbox["Deduplicate with inbox"]
    Inbox --> Apply["Apply idempotent state transition"]
~~~

### 11.3. Outbox tests

- Crash trước DB commit: không có state/event.
- Crash sau commit trước publish: publisher gửi event sau restart.
- Crash sau publish trước mark-sent: event duplicate nhưng consumer chỉ apply một lần.
- Broker unavailable: outbox tồn tại và retry bounded.
- Event schema version mismatch: không làm mất record.
- Outbox backlog tăng: alert và backpressure.

### 11.4. Inbox tests

- Duplicate message ID: không lặp side effect.
- Same event ID but different payload: reject/quarantine.
- Consumer crash trước transaction commit: message có thể redeliver và xử lý lại.
- Consumer crash sau commit trước ACK: redelivery không lặp effect.
- Event revision cũ: không ghi đè state mới.

Outbox/inbox không tạo exactly-once giữa mọi provider. Side effects bên ngoài vẫn cần idempotency hoặc reconciliation.

## 12. Durable workflow và checkpoint

### 12.1. Durable state

Workflow dài không nên chỉ tồn tại trong process memory. Lưu:
- Operation ID.
- Workflow definition/version.
- Input fingerprint.
- Current state/revision.
- Completed steps.
- Pending steps.
- Retry/attempt metadata.
- Provider operation/resource IDs.
- Compensation state.
- Deadline/lease.
- Initiating principal/authorization reference.
- Correlation IDs.

### 12.2. Checkpoint

Sau mỗi step có side effect:
1. Lưu step intent.
2. Thực thi idempotent action.
3. Lưu output/reference.
4. Commit state transition.
5. Phát event qua outbox.

Khi restart, workflow đọc checkpoint và tiếp tục từ bước chưa hoàn tất. Nếu không rõ side effect đã xảy ra chưa, reconcile trước khi thực hiện lại.

### 12.3. Workflow versioning

Workflow definition có thể thay đổi trong khi operation cũ đang chạy. Ghi workflow version tại lúc tạo operation:
- Operation cũ tiếp tục theo version đã pin.
- Migration path rõ nếu cần nâng.
- Step state tương thích.
- Không diễn giải lại payload cũ theo semantics mới một cách âm thầm.

Test deploy workflow version mới khi operation cũ đang ở giữa provisioning.

### 12.4. Worker restart tests

Kill worker tại các điểm:
- Trước claim.
- Sau claim, trước provider call.
- Sau provider call, trước lưu response.
- Sau lưu response, trước event publish.
- Sau event publish, trước ACK.
- Trong compensation.
- Trong cleanup.

Sau restart, assert operation không duplicate resource, không mất state và có thể tiếp tục hoặc chuyển sang trạng thái cần operator.

## 13. Compensation và saga khi workflow thất bại một phần

### 13.1. Compensation không phải rollback nguyên tử

Provisioning nhiều provider không có một transaction chung. Nếu database đã tạo, compute đã tạo nhưng secret binding fail, orchestrator phải quyết định:
- Retry binding.
- Giữ resources ở trạng thái DEGRADED với owner/TTL.
- Cleanup compute/database.
- Chuyển manual remediation nếu data retention yêu cầu.

### 13.2. Compensation idempotent

Mỗi compensation có step ID riêng và trạng thái:
- NOT_STARTED.
- RUNNING.
- COMPLETED.
- FAILED_RETRYABLE.
- FAILED_FINAL.

Chạy compensation nhiều lần phải cho cùng kết quả. Delete resource đã xóa cần được xử lý theo contract; không xóa resource mới chỉ vì tên trùng.

### 13.3. Compensation order

Thông thường cleanup theo dependency reverse order:
- Revoke workload binding.
- Remove secret reference/credential.
- Remove network attachment.
- Delete compute/database theo retention rules.
- Release quota reservation.
- Update catalog/inventory.

Thứ tự thực tế tùy dependency và safety policy. Không xóa network trước khi xác minh resource còn cần kết nối hoặc cleanup action phụ thuộc nó.

### 13.4. Compensation failure

Nếu cleanup fail:
- Giữ operation ở CLEANUP_REQUIRED.
- Lưu resource IDs và provider operation IDs.
- Giữ owner/run ID và cost tags.
- Tạo retry/reconciliation task.
- Alert owner sau deadline.
- Không đánh dấu workflow sạch hoàn toàn.
## 14. Reconciliation: sửa sai lệch giữa desired state và actual state

### 14.1. Vì sao cần reconciliation?

Sau crash hoặc network partition, platform có thể không biết provider đã thực hiện operation hay chưa. Reconciliation đối chiếu:
- Desired state trong platform database.
- Operation/step records.
- Provider resource inventory.
- Ownership tags/metadata.
- Queue/outbox/inbox state.
- Catalog state.
- Quota reservation.

### 14.2. Reconciliation algorithm

1. Lấy operation/resource có state không terminal hoặc quá lâu không cập nhật.
2. Đọc exact provider resource/operation references.
3. Nếu reference thiếu, tìm theo deterministic metadata/idempotency token trong scope.
4. So sánh desired state và actual state.
5. Nếu provider resource đã tồn tại và đúng owner, attach reference và tiếp tục.
6. Nếu resource không tồn tại, retry create nếu contract an toàn.
7. Nếu có duplicate, chọn canonical resource theo policy và cleanup duplicate có ownership proof.
8. Nếu không xác định được, chuyển manual review; không xóa theo phỏng đoán.
9. Cập nhật operation/catalog/quota.
10. Ghi reconciliation result và audit.

### 14.3. Reconciliation phải idempotent

Chạy lại nhiều lần không tạo thêm side effects. Test repeated reconciliation, partial inventory, eventual consistency, duplicate resources và stale catalog. Một reconcile run không được overwrite state mới hơn bằng snapshot cũ.

### 14.4. Drift không phải lúc nào cũng tự sửa

Provider resource có thể được operator thay đổi ngoài platform. Reconciler cần policy:
- Auto-correct drift an toàn.
- Report drift và yêu cầu approval.
- Preserve user-owned fields.
- Escalate destructive changes.
- Không overwrite state ngoài ownership boundary.

## 15. Cancellation, deadline và race giữa operation

### 15.1. Cancellation là một state transition

Cancel request cần ghi durable state và ngăn worker bắt đầu side effect mới sau cancellation boundary. Nhưng một provider operation đang chạy có thể không cancel được.

### 15.2. Race scenarios

- Cancel đến ngay trước provider create.
- Cancel đến sau create accepted.
- READY event đến sau CANCELLED.
- Delete và retry create chạy cùng lúc.
- Timeout xảy ra cùng lúc với provider success.
- User gửi cancel hai lần.
- Worker mất lease khi cancellation bắt đầu.

### 15.3. Assertions

- Cancel idempotent.
- Không tạo side effect mới sau khi cancellation được xác nhận.
- In-flight step được query/reconcile.
- Compensation chỉ xóa resource thuộc operation.
- Late events không hồi sinh operation.
- Reservation và lease được release.
- Cleanup obligation còn tồn tại tới khi xác minh xong.
- Portal hiển thị CANCELLED hoặc CLEANUP_REQUIRED chính xác.

### 15.4. Deadline propagation

Truyền deadline/cancellation context qua API, orchestrator, adapter và provider SDK. Không để child step chạy vô hạn sau khi parent operation hết deadline. Cleanup có deadline riêng để vẫn có thời gian thu hồi sau khi business operation timeout.

## 16. Kiểm thử concurrency cho resource inventory và catalog

### 16.1. Unique resource ownership

Resource record nên có unique identity theo provider/account/region/resource ID và logical owner. Test:
- Hai operation cùng nhận một provider resource ID.
- Resource tag bị sửa.
- Catalog sync và orchestrator cùng update owner.
- Resource chuyển team.
- Cleanup chạy khi ownership transfer đang diễn ra.

### 16.2. Catalog optimistic update

Catalog entity có revision. Worker cập nhật state READY chỉ khi revision/operation reference vẫn khớp. Event cũ không được ghi đè owner hoặc lifecycle mới.

### 16.3. Quota ledger

Quota reservation nên có unique operation reference và transaction semantics:
- Reserve một lần.
- Commit một lần.
- Release một lần.
- Reconcile after crash.
- Duplicate event không làm tăng/decrease usage hai lần.

Test reservation ledger không âm, không vượt limit và không leak sau terminal operations.

## 17. Deterministic testing và fault injection

### 17.1. Tránh test race theo timing may rủi

Dùng:
- Barriers/latches để đồng bộ worker.
- Fake clock cho lease/TTL/backoff.
- Controllable queue để pause/re-deliver.
- Provider stub có thể commit side effect rồi drop response.
- Test hook để kill worker ở checkpoint.
- Deterministic random seed cho jitter.
- Database transaction observer.
- Event trace recorder.

Không dựa vào sleep cố định để hy vọng race xảy ra. Test cần điều khiển được interleaving.

### 17.2. Fault scenarios

| Điểm gián đoạn | Mô phỏng | Kết quả cần đạt |
|---|---|---|
| Client → API | Drop response sau commit | Retry cùng key trả operation cũ |
| API → DB | Transaction rollback | Không có operation/outbox nửa vời |
| DB → broker | Broker down | Outbox được publish sau phục hồi |
| Broker → worker | Duplicate delivery | Inbox/dedup chặn side effect lặp |
| Worker → provider | Timeout sau provider commit | Reconcile, không create duplicate |
| Worker process | Kill sau provider response | Restart tiếp tục từ durable state |
| Lease service | Pause worker qua expiry | Fencing chặn stale worker |
| Provider → adapter | 429/503/slow response | Retry bounded và jitter |
| Catalog | Update conflict | CAS/re-read, không mất owner/state |
| Cleanup | Delete timeout | Cleanup task tồn tại và được reconcile |

### 17.3. Chaos tests có giới hạn

Có thể kill worker, delay queue, inject network reset hoặc restart orchestrator trong sandbox. Giới hạn:
- Environment và tenant được xác định.
- TestRunId và owner tag.
- Quota/budget/concurrency cap.
- TTL và janitor.
- Stop condition.
- Không dùng production credentials.
- Có runbook cleanup.

Chaos testing không phải tạo lỗi tùy tiện; mỗi experiment cần giả thuyết và invariant cần xác minh.

## 18. Invariants cần kiểm tra xuyên suốt

Một reliability test suite tốt không chỉ assert response; nó kiểm tra invariant ở mọi thời điểm và sau recovery.

| Invariant | Mô tả |
|---|---|
| One logical operation | Cùng key/scope/fingerprint chỉ có một operation |
| No duplicate resource | Một logical resource không sinh nhiều provider resources ngoài contract |
| No quota oversubscription | Usage + reservations không vượt limit |
| Single valid owner | Resource có owner/operation reference rõ |
| Monotonic state | Revision/state không lùi do event cũ |
| No stale worker write | Worker mất lease không thể commit |
| Idempotent compensation | Cleanup lặp không xóa nhầm resource |
| Durable progress | Step đã commit không bị quên sau restart |
| No lost outbox event | State commit kéo theo event được publish eventual |
| No repeated consumer effect | Duplicate message không lặp local side effect |
| Bounded retries | Attempts và elapsed time không vượt budget |
| Recoverable ambiguity | Unknown provider outcome được reconcile |
| Cleanup obligation retained | Resource chưa xóa luôn có owner/task theo dõi |

### 18.1. Invariant theo thời gian

Một số invariant phải đúng không chỉ ở cuối test:
- Không có thời điểm nào quota bị oversubscribe.
- Không có hai worker cùng sở hữu fencing token hợp lệ.
- Không có unauthorized side effect trước policy decision.
- State revision luôn tăng.
- Cleanup obligation không biến mất khi retry.
- Secret không được cấp trước khi identity binding hợp lệ.

Có thể dùng property-based/stateful testing để sinh chuỗi commands và kiểm tra invariant sau từng transition.

## 19. CI/CD test strategy

### 19.1. Test pyramid cho retry/concurrency/recovery

| Suite | Tần suất | Phạm vi |
|---|---|---|
| Pure unit | Mỗi commit | Retry classification, key generation, state transition |
| DB concurrency | Mỗi PR | Unique constraints, CAS, reservation atomicity |
| Queue/inbox/outbox | Mỗi PR | Duplicate, ACK/crash, event replay |
| Provider stub | Mỗi PR | Timeout after commit, 429, response loss |
| Worker restart | PR critical/nightly | Checkpoint và recovery |
| Sandbox integration | Nightly/release | Provider idempotency và reconciliation |
| Chaos/resilience | Scheduled có kiểm soát | Worker kill, lease expiry, network fault |
| Long-running soak | Release candidate/periodic | Backlog, memory, retry storm, leak |

### 19.2. CI pipeline tham khảo

~~~mermaid
flowchart TD
    PR["Reliability code change"] --> Unit["Unit and state-machine tests"]
    Unit --> DB["Database atomicity/concurrency tests"]
    DB --> MQ["Outbox/inbox and redelivery tests"]
    MQ --> Fault["Fault injection at checkpoints"]
    Fault --> Recovery["Restart and reconciliation tests"]
    Recovery --> Sandbox["Bounded provider sandbox suite"]
    Sandbox --> Invariants["Verify global invariants"]
    Invariants --> Evidence["Publish traces, attempts, resource inventory"]
    Evidence --> Gate["Reliability release gates"]
~~~

### 19.3. PR gate

Required:
- Same idempotency key không tạo operation thứ hai.
- Same key/different payload trả conflict.
- Duplicate message không lặp side effect.
- Quota reservation atomic.
- Stale worker bị fencing.
- Crash sau provider commit không tạo duplicate.
- Outbox event không mất.
- Compensation/reconciliation idempotent.
- Retry bounded.
- Cleanup obligation được giữ sau restart.

### 19.4. Test environment isolation

Dùng database/queue namespace riêng hoặc test container; provider sandbox quota giới hạn; deterministic clock; unique run ID; resource tags; lease; cleanup. Không chạy concurrency tests destructive trên shared staging nếu không có isolation contract.
## 20. Observability và evidence

### 20.1. Correlation chain

Mỗi logical operation cần liên kết client request ID, idempotency key hash/reference, operation ID, workflow step ID, attempt ID, message/event ID, worker ID và fencing token, provider request/operation/resource ID, reservation/lease ID và reconciliation/compensation ID. Không log raw idempotency secret; dùng hash/short fingerprint và scope reference.

### 20.2. Structured event

Ví dụ log minh họa:

~~~json
{
  "timestamp": "2026-12-01T10:15:00Z",
  "operationId": "op-123",
  "stepId": "step-db",
  "attempt": 2,
  "workerId": "worker-7",
  "fencingToken": 42,
  "messageId": "evt-987",
  "idempotencyKeyHash": "sha256:example",
  "providerOperationId": "provider-op-456",
  "result": "RECONCILED",
  "duplicateDetected": true
}
~~~

Record minh họa, không phải format bắt buộc. Không đưa token, secret value hoặc raw credential vào log.

### 20.3. Metrics

Theo dõi duplicate request rate, idempotency replay rate, same-key/different-payload conflicts, provider duplicate resource count, retry attempts per logical operation, retry amplification, queue redelivery rate, inbox duplicate suppression, outbox backlog/oldest event age, concurrent claim conflicts, lease expiry/stale worker rejection, reservation leak/oversubscription, recovery success rate, reconciliation backlog, compensation failure và orphaned resource count/age.

### 20.4. Evidence package

Mỗi failure test lưu scenario/fixture version, request/key fingerprint, operation/step IDs, event sequence, state revision timeline, worker/lease/fencing details, provider resource inventory, retry delays/attempts, crash injection point, final invariants và cleanup result. Evidence phải đủ để tái tạo mà không chứa secret.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Retry POST với key mới | Tạo resource duplicate | Giữ stable idempotency key |
| SELECT rồi INSERT không constraint | Race tạo hai operation | Atomic unique constraint |
| Chỉ test hai request tuần tự | Không phát hiện concurrency race | Barrier/latch tests |
| ACK trước durable commit | Mất message khi crash | ACK sau commit hoặc inbox/outbox |
| Retry mọi lỗi | Retry storm và quota exhaustion | Error taxonomy/retry budget |
| Dùng lock TTL nhưng không fencing | Stale worker vẫn ghi state | Monotonic fencing token |
| Chỉ lưu state trong memory | Restart mất progress | Durable workflow/checkpoint |
| Không reconcile sau timeout | Duplicate hoặc orphan resource | Provider lookup/reconciliation |
| Compensation không idempotent | Cleanup lặp gây xóa nhầm | Stable compensation step ID |
| Event timestamp quyết định ordering | Clock skew/out-of-order làm state lùi | Aggregate revision/sequence |
| Retention key quá ngắn | Late retry tạo resource mới | Retention theo retry/replay window |
| Giả định exactly-once | Bỏ sót duplicate ở boundary | At-least-once + idempotent effects |

## 22. KPI đo reliability của workflow

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Duplicate side-effect rate** | Logical operations tạo side effect trùng / logical operations | Idempotency quality |
| **Idempotency replay rate** | Retries trả operation/result cũ / repeated requests | Retry behavior |
| **Same-key conflict rate** | Same-key/different-payload conflicts / idempotency requests | Client/key misuse |
| **Retry amplification** | Provider calls / logical provider operations | Tải phát sinh do retry/poll |
| **Redelivery suppression rate** | Duplicate deliveries được dedupe / duplicate deliveries | Consumer correctness |
| **Concurrent claim conflict rate** | Claim attempts thua CAS/lease / total claim attempts | Contention |
| **Stale worker rejection count** | Writes bị chặn do fencing token cũ | Lease safety |
| **Recovery success rate** | Interrupted operations được resume/reconcile / eligible interrupted operations | Durability |
| **Mean time to recovery (MTTR)** | Từ interruption tới state ổn định | Recovery speed |
| **Outbox oldest age** | Tuổi event chưa publish lâu nhất | Delivery health |
| **Reconciliation backlog age** | Tuổi item chờ reconcile | State convergence |
| **Compensation success rate** | Compensation hoàn tất / compensation attempts | Failure handling |
| **Reservation leak rate** | Reservation quá hạn chưa release / reservations | Quota correctness |
| **Orphaned resource age** | Resource không còn owner/operation hợp lệ tồn tại bao lâu | Cost/risk |
| **Poison message rate** | Messages vào DLQ / consumed messages | Contract/handler defects |

### 22.1. Ví dụ duplicate side-effect rate

Trong một tuần có 1.000 logical provisioning operations; 7 operation tạo duplicate provider resource do retry; 3 duplicate được phát hiện và cleanup trước khi developer sử dụng.

~~~text
Duplicate side-effect rate = 7 / 1000 × 100% = 0.7%
Unresolved duplicate rate = 4 / 1000 × 100% = 0.4%
~~~

Đây là số liệu giả định. Cần báo cả duplicate được tự sửa và duplicate còn tồn tại; chỉ đo unresolved duplicates có thể che giấu lỗi idempotency.

### 22.2. MTTR và recovery success

Một operation bị worker crash nhưng tự resume sau 20 giây là khác với operation cần operator xử lý sau 2 giờ. Phân tích theo crash point, provider, workflow version, resource type và failure category. Không tính request bị policy deny là interrupted operation.

## 23. Runbook xử lý duplicate, stuck operation và recovery

### 23.1. Developer gửi lặp và có nhiều resource

1. Lấy principal, idempotency key hash, operation IDs và request fingerprints.
2. Xác định operation canonical theo scope/creation record.
3. Tra provider inventory theo exact tags/operation references.
4. Xác minh resource owner và consumer hiện tại.
5. Chọn resource giữ lại theo policy, không dựa vào tên đơn thuần.
6. Chuyển duplicate vào cleanup workflow có ownership proof.
7. Cập nhật catalog/quota và audit.
8. Sửa client/API idempotency behavior và thêm regression test.

Không xóa ngay resource trùng nếu chưa xác định workload có đang sử dụng nó hay không.

### 23.2. Operation mắc ở RUNNING sau worker crash

1. Lấy operation ID, step ID, worker lease và last heartbeat.
2. Xác minh worker cũ đã mất lease.
3. Kiểm tra fencing token và operation revision.
4. Tra provider operation/resource để xác định side effect.
5. Nếu side effect đã hoàn tất, attach provider reference và advance checkpoint.
6. Nếu chưa xảy ra, retry cùng step key.
7. Nếu outcome không xác định, enqueue reconciliation.
8. Ghi state và release stale lease theo policy.

### 23.3. Queue redelivery liên tục

1. Xác định message ID, consumer, attempt count và DLQ state.
2. Kiểm tra ACK/visibility timeout so với processing duration.
3. Xác minh inbox/deduplication record.
4. Kiểm tra handler có idempotent không.
5. Kiểm tra poison payload/schema mismatch.
6. Điều chỉnh visibility timeout/concurrency nếu cần.
7. Replay có kiểm soát sau khi sửa lỗi.
8. Theo dõi duplicate suppression và DLQ backlog.

### 23.4. Quota reservation bị leak

1. Tra reservation ID và operation ID.
2. Xác định operation terminal hay còn chạy.
3. Đối chiếu provider resource usage.
4. Kiểm tra commit/release events và transaction state.
5. Nếu resource tồn tại, reconcile reservation với actual usage.
6. Nếu không tồn tại, release reservation đúng owner/version.
7. Không sửa ledger trực tiếp ngoài audited remediation.
8. Thêm test crash ở ranh giới reserve/commit/release.

### 23.5. Stale worker ghi đè state mới

1. Xác định worker ID, lease owner, fencing token và resource revision.
2. Kiểm tra downstream có enforce token/version không.
3. Chặn stale worker và revoke lease.
4. Reconcile state với canonical provider/resource record.
5. Khôi phục revision mới nhất.
6. Xác minh event cũ không được replay để ghi lùi.
7. Thêm regression test cho worker pause qua lease expiry.

## 24. Lộ trình triển khai reliability testing cho IDP

1. **Inventory logical operations:** xác định API/workflow nào có side effect và có thể bị retry.
2. **Idempotency contract:** key scope, request fingerprint, response replay, retention và conflict semantics.
3. **Durable operation model:** operation/step IDs, revision, checkpoint, provider references và cleanup obligation.
4. **Atomicity:** unique constraints, CAS, quota reservation và transaction boundaries.
5. **Queue correctness:** outbox/inbox, ACK, deduplication, ordering và DLQ.
6. **Retry policy:** error taxonomy, backoff/jitter, deadlines, budgets và SDK retry coordination.
7. **Concurrency control:** barriers, leases, fencing tokens và ownership rules.
8. **Recovery:** worker crash, provider timeout-after-commit, restart và reconciliation.
9. **Compensation:** idempotent cleanup, partial failure và manual handoff.
10. **Deterministic harness:** fake clock, fault hooks, controllable queue, seed và event trace.
11. **CI gates:** fast PR suite, concurrency/queue tests, sandbox lifecycle và scheduled chaos.
12. **Observability:** duplicate/retry/recovery/cleanup metrics và evidence package.

### 24.1. MVP có ích

MVP có thể bắt đầu với một workflow tạo workspace:
- API yêu cầu Idempotency-Key.
- Same key/same payload trả cùng operation ID.
- Same key/different payload trả conflict.
- Unique database constraint cho key scope.
- Worker claim operation bằng CAS/lease.
- Provider create dùng stable key hoặc deterministic metadata.
- Crash injection sau provider commit nhưng trước lưu response.
- Reconciliation tìm resource theo operation reference.
- Queue duplicate được inbox dedupe.
- Quota reservation chỉ được commit/release một lần.
- Cleanup có stable step ID và TTL.
- CI report chứng minh không duplicate resource và operation phục hồi.

Sau khi MVP ổn định, thêm multi-resource saga, stale worker fencing, outbox relay, event ordering, DLQ replay, concurrent update/delete và long-running soak tests.

## 25. Bài tập tình huống: retry tạo workspace và database trùng

**Bối cảnh:** IDP có self-service API tạo workspace cho service checkout-api. Orchestrator tạo network binding, PostgreSQL database và compute workspace. API trả operation ID, worker xử lý qua queue. Provider database API hỗ trợ idempotency token nhưng compute provider không hỗ trợ. Sandbox quota chỉ cho phép hai database và ba workspace. CI chạy nhiều test đồng thời.

Hiện trạng:
- Client retry POST sau timeout và dùng key mới mỗi lần.
- API lưu operation record sau khi publish queue event.
- Hai worker đôi khi claim cùng operation.
- Worker có lease 30 giây nhưng provisioning có thể mất 2 phút.
- Database provider đã tạo resource nhưng response bị drop.
- Compute adapter retry create không kiểm tra inventory.
- Quota reservation tăng mỗi attempt.
- Worker restart làm mất step state trong memory.
- Delete compensation có thể chạy hai lần.
- Catalog nhận event cũ và chuyển resource từ DELETING về READY.

### Yêu cầu thực hành

1. **Idempotency:** thiết kế key scope và request fingerprint cho workspace request.
2. **API behavior:** xác định response khi same key đang IN_PROGRESS, COMPLETED và payload khác.
3. **Atomic claim:** ngăn hai worker cùng chạy một step.
4. **Lease/fencing:** xử lý worker cũ tiếp tục sau lease expiry.
5. **Provider create:** giữ stable database idempotency token; reconciliation cho compute provider không có token.
6. **Quota:** bảo đảm reservation không tăng theo retry và không vượt sandbox limit.
7. **Outbox/inbox:** sửa dual-write giữa operation record và queue event; dedupe redelivery.
8. **Checkpoint:** persist state sau mỗi side effect và resume sau restart.
9. **Compensation:** delete step chạy nhiều lần vẫn an toàn và chỉ xóa resource của operation.
10. **Event ordering:** catalog bỏ qua event revision cũ.
11. **Fault injection:** drop provider response sau commit, kill worker tại nhiều checkpoint.
12. **CI:** tạo deterministic concurrency suite và provider sandbox smoke có giới hạn.
13. **Evidence:** lưu operation/step/event/provider IDs, fencing token và resource inventory.
14. **KPI:** đo duplicate side-effect rate, retry amplification, recovery success và reservation leak.

### Gợi ý hướng giải

API nên tạo idempotency record và operation trong cùng transaction, sau đó ghi outbox event trong cùng transaction. Client giữ cùng key qua timeout/retry. Same key/different payload trả conflict. Worker claim step bằng atomic CAS; lease có fencing token tăng dần để worker cũ không thể commit sau khi mất lease.

Database create dùng provider idempotency token ổn định theo operation/step. Compute provider không hỗ trợ token nên adapter lưu intent trước side effect, gắn operation metadata/tag nếu có, và reconcile inventory trước retry. Quota reservation gắn unique operation ID; commit/release idempotent.

Worker persist checkpoint và provider references. Khi restart, đọc durable state; nếu provider outcome chưa rõ, reconcile. Compensation có step ID ổn định, exact resource IDs và ownership verification. Catalog event có aggregate revision; event cũ không được ghi lùi state. CI dùng barrier/latch, fake clock, controllable queue và provider stub có khả năng commit rồi drop response.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| **Idempotency** | Retry cùng intent không tạo operation/resource mới |
| **Conflict** | Same key/different payload bị từ chối |
| **Concurrency** | Một worker claim hợp lệ; stale worker bị fencing |
| **Quota** | Reservation không leak/oversubscribe |
| **Queue** | Outbox/inbox xử lý crash và redelivery |
| **Provider** | Timeout-after-commit được reconcile |
| **Recovery** | Worker restart tiếp tục từ checkpoint |
| **Compensation** | Cleanup lặp an toàn và đúng ownership |
| **Ordering** | Event cũ không ghi lùi catalog/resource state |
| **Evidence** | Có trace, IDs, inventory và invariant results |

## 26. Câu hỏi tự kiểm tra

1. Vì sao timeout không chứng minh server chưa thực hiện side effect?
2. Retry, redelivery, replay và concurrent execution khác nhau thế nào?
3. At-least-once delivery tạo ra yêu cầu gì cho consumer?
4. Idempotency key cần scope theo những thuộc tính nào?
5. Same key/different payload nên được xử lý ra sao?
6. Vì sao idempotency record phải được claim atomically?
7. API idempotency có tự bảo vệ provider side effect không?
8. Khi provider không hỗ trợ idempotency token, adapter cần làm gì?
9. Exactly-once end-to-end khó bảo đảm vì sao?
10. Retry taxonomy cần phân biệt những nhóm lỗi nào?
11. Exponential backoff và jitter giúp gì?
12. Retry lồng ở SDK, adapter và orchestrator gây rủi ro nào?
13. Làm thế nào tạo concurrency test có thể tái tạo?
14. Unique constraint khác UI pre-check ở đâu?
15. Quota reservation cần commit/release idempotent như thế nào?
16. Optimistic locking và compare-and-swap giải quyết race nào?
17. Vì sao lease cần fencing token?
18. Inbox/outbox pattern xử lý dual-write và duplicate thế nào?
19. ACK trước durable commit có rủi ro gì?
20. Workflow checkpoint cần lưu những dữ liệu nào?
21. Worker restart sau provider commit nhưng trước lưu response phải làm gì?
22. Compensation khác rollback nguyên tử thế nào?
23. Reconciliation xử lý provider outcome không rõ ra sao?
24. Event revision ngăn state regression như thế nào?
25. Những invariant nào cần kiểm tra sau retry, concurrency và recovery?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Idempotency** | Thực hiện lặp cùng logical intent mà không tạo side effect trùng |
| **Idempotency key** | Khóa nhận diện một logical request qua retries |
| **Request fingerprint** | Hash/representation của payload đã normalize |
| **At-least-once delivery** | Message có thể được giao nhiều lần để tránh mất |
| **Redelivery** | Broker giao lại message chưa được acknowledge |
| **Replay** | Phát lại request/event đã có |
| **Duplicate submission** | Client gửi lại cùng logical request |
| **Race condition** | Kết quả phụ thuộc vào thứ tự thực thi đồng thời |
| **Optimistic locking** | Cập nhật có kiểm tra revision/version |
| **Compare-and-swap (CAS)** | Cập nhật chỉ thành công nếu state hiện tại khớp expected value |
| **Distributed lease** | Quyền sở hữu tạm thời có expiry |
| **Fencing token** | Token tăng đơn điệu chặn worker cũ ghi sau worker mới |
| **Inbox pattern** | Ghi nhận message đã xử lý để deduplicate |
| **Outbox pattern** | Ghi business state và event trong cùng transaction |
| **Dead-letter queue (DLQ)** | Nơi cách ly message lỗi vượt retry policy |
| **Checkpoint** | Trạng thái bền vững giúp workflow tiếp tục sau restart |
| **Saga** | Workflow nhiều bước dùng compensating actions |
| **Compensation** | Hành động bù cho side effect đã xảy ra |
| **Reconciliation** | Đối chiếu desired state với actual provider state |
| **Retry amplification** | Số request tăng thêm do retry |
| **Poison message** | Message luôn thất bại do payload/contract/handler |
| **Orphaned resource** | Resource còn tồn tại nhưng không còn owner/operation hợp lệ |

## Kết luận

**Kiểm thử gửi lặp, chạy đồng thời và khôi phục công việc bị gián đoạn** xác minh rằng IDP giữ được tính đúng đắn khi network, queue, worker và provider không hoạt động theo một lần gọi lý tưởng. Retry và redelivery là điều bình thường; hệ thống phải dựa trên logical operation, idempotency key, atomic claim, durable checkpoint, concurrency control và reconciliation để tránh duplicate side effects.

Bộ kiểm thử cần tạo được timeout sau provider commit, duplicate message, hai worker cùng claim, stale worker sau lease expiry, crash tại từng checkpoint và compensation lặp. Outbox/inbox, fencing token, bounded retry, quota reservation và event revision giúp workflow hội tụ về trạng thái đúng sau gián đoạn. Trong **Internal Developer Platform**, theo dõi **duplicate side-effect rate, retry amplification, recovery success, reconciliation backlog, reservation leak và orphaned resource age** giúp platform team giữ self-service provisioning an toàn, có thể phục hồi và dự đoán được ngay cả khi request hoặc worker phải chạy lại nhiều lần.




