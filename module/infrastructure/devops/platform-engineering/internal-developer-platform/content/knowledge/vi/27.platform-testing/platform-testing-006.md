# Kiểm thử gửi lặp, chạy đồng thời và khôi phục công việc bị gián đoạn

Internal Developer Platform (IDP) thường thực hiện các workflow kéo dài qua nhiều hệ thống: tạo repository, cấp namespace, provision database, cấu hình secret, đăng ký service catalog và triển khai ứng dụng. Người dùng có thể bấm nút hai lần, trình duyệt retry khi timeout, webhook được gửi lại, worker nhận cùng một message nhiều lần hoặc tiến trình bị dừng giữa lúc provider đã tạo tài nguyên nhưng nền tảng chưa kịp ghi nhận kết quả. Nhiều request cũng có thể đồng thời thay đổi cùng một service, environment hoặc resource.

Nếu workflow chỉ hoạt động đúng khi mỗi request đến đúng một lần, không có timeout và worker không bao giờ crash, nền tảng sẽ dễ tạo tài nguyên trùng, ghi đè cấu hình mới bằng cấu hình cũ, cấp credential nhiều lần hoặc báo thất bại trong khi side effect đã xảy ra. Vì vậy, kiểm thử platform cần chứng minh hệ thống xử lý đúng việc gửi lặp, thực thi đồng thời, retry và khôi phục sau gián đoạn.

Bài viết trình bày cách thiết kế và kiểm thử idempotency, concurrency control, retry policy, durable workflow state, queue delivery, checkpoint, compensation và reconciliation. Ví dụ xuyên suốt là developer tạo service `ledger-api` qua golden path, trong đó IDP phải tạo repository, namespace, database, secret reference và deployment. Mục tiêu là bảo đảm mỗi thao tác có kết quả có thể truy vết, không tạo side effect ngoài ý muốn và có thể tiếp tục hoặc phục hồi an toàn sau lỗi.

## Phân biệt gửi lặp, chạy đồng thời và gián đoạn

Ba tình huống này có thể xảy ra cùng lúc nhưng cần kiểm thử riêng vì nguyên nhân và cách xử lý khác nhau.

| Tình huống | Điều xảy ra | Ví dụ trong IDP | Rủi ro |
| --- | --- | --- | --- |
| Duplicate request | Cùng một ý định được gửi nhiều lần | Developer nhấn “Create database” hai lần | Tạo hai database hoặc tính phí hai lần |
| Retry | Caller gửi lại vì không nhận được kết quả | API timeout nhưng operation có thể đã chạy | Lặp side effect khi outcome chưa rõ |
| Concurrent execution | Nhiều thao tác cùng chạy trên một resource hoặc state | Hai workflow cập nhật cùng service catalog entry | Lost update, race condition, state không nhất quán |
| Duplicate message delivery | Queue giao lại message | Worker xử lý xong nhưng crash trước khi ack | Step chạy lại và tạo side effect lần nữa |
| Interrupted work | Process/worker/host bị dừng giữa workflow | Provider đã tạo namespace nhưng worker chết trước khi lưu resource ID | Workflow bị kẹt hoặc không biết tài nguyên đã tồn tại |
| Out-of-order event | Sự kiện cũ đến sau sự kiện mới | Event cập nhật team cũ tới sau event chuyển team | Trạng thái mới bị ghi đè bằng dữ liệu cũ |
| Partial failure | Một số bước thành công, bước khác thất bại | Repo và namespace đã tạo nhưng database provisioning lỗi | Không biết tiếp tục, bù trừ hay cleanup |

### Timeout không chứng minh thao tác chưa xảy ra

Một timeout thường chỉ cho biết caller không nhận được response trong thời gian chờ. Provider có thể đã hoàn tất request nhưng response bị mất trên mạng; worker có thể đang tiếp tục chạy; hoặc API gateway đã ngắt kết nối trong khi operation vẫn tồn tại.

Vì vậy, khi timeout, client không nên tự tạo một request mới với ý định mới. Nó cần truy vấn operation bằng idempotency key hoặc operation ID. Nếu gửi lại cùng ý định, server phải nhận diện và trả về cùng operation hoặc kết quả đã ghi nhận.

### At-least-once là tình huống phổ biến

Queue, webhook và hệ thống retry thường cung cấp semantics at-least-once: message có thể được giao lại cho tới khi được xác nhận. Thiết kế consumer phải giả định một message có thể xuất hiện nhiều lần. “Exactly once” end-to-end rất khó bảo đảm khi workflow đi qua database, queue và provider độc lập; cách thực tế là kết hợp delivery at-least-once với idempotent handler, deduplication, transaction boundary và reconciliation.

## Xác định đơn vị thao tác và operation identity

Trước khi kiểm thử retry, cần biết đâu là một ý định nghiệp vụ và đâu là một lần thực thi kỹ thuật. Một request HTTP có thể khởi tạo một operation gồm nhiều step; mỗi step có thể có nhiều attempt.

### Các định danh cần phân biệt

| Định danh | Phạm vi | Mục đích |
| --- | --- | --- |
| `request_id` | Một lần gửi request | Truy vết một lần caller gọi API |
| `idempotency_key` | Một ý định nghiệp vụ trong scope được định nghĩa | Nhận diện request gửi lặp |
| `operation_id` | Một workflow được chấp nhận | Theo dõi trạng thái từ đầu tới cuối |
| `step_id` | Một bước trong workflow | Theo dõi retry và kết quả riêng từng bước |
| `attempt_id` | Một lần thực thi step | Phân biệt các lần retry |
| `correlation_id` | Chuỗi tương tác liên hệ nhiều hệ thống | Ghép log, trace, event và provider request |
| `resource_id` | Một tài nguyên đã tạo hoặc quản lý | Liên kết operation với tài nguyên thật |
| `fencing_token` | Một epoch/lease generation | Ngăn worker cũ ghi sau worker mới |

Không dùng `request_id` làm idempotency key nếu mỗi lần retry tạo request ID mới. Không dùng operation ID làm resource ID nếu resource có vòng đời độc lập với workflow tạo ra nó.

### Scope của idempotency key

Một idempotency key nên được ràng buộc với:

- principal hoặc tenant;
- operation type/endpoint;
- resource scope, ví dụ project và environment;
- request fingerprint hoặc canonical payload hash;
- thời điểm tạo và thời gian lưu dedup record.

Hai người dùng khác nhau không nên vô tình chia sẻ cùng key. Cùng key nhưng payload khác phải trả conflict, không âm thầm dùng lại operation cũ. Ví dụ key `create-ledger-db-01` được dùng lần đầu cho `staging`, lần sau cho `production`; server cần phát hiện request fingerprint khác nhau.

## Thiết kế idempotency cho API và workflow

Idempotency nghĩa là thực hiện cùng một ý định nhiều lần không tạo thêm side effect ngoài kết quả đã định nghĩa. Điều này không nhất thiết có nghĩa mọi lần gọi đều trả cùng HTTP response byte-for-byte; trạng thái operation có thể tiến triển, nhưng caller phải nhận ra đó là cùng một operation.

### Luồng xử lý idempotency

1. Client gửi request cùng `Idempotency-Key`.
2. API xác thực principal, kiểm tra schema và tạo request fingerprint.
3. Server tìm dedup record theo key và scope.
4. Nếu chưa có, server tạo operation và dedup record trong một transaction bền vững.
5. Nếu đã có và fingerprint khớp, server trả operation hiện tại hoặc kết quả đã lưu.
6. Nếu key đã tồn tại nhưng fingerprint khác, server trả conflict.
7. Worker thực hiện step bằng idempotency key riêng hoặc provider request token khi provider hỗ trợ.
8. Kết quả step và resource reference được lưu bền vững trước khi message được acknowledge.

### Pseudocode minh họa

```text
handle(request, principal):
    key = request.idempotency_key
    scope = (principal.tenant, request.operation_type)
    fingerprint = hash(canonicalize(request.payload))

    begin transaction
      record = find_idempotency_record(scope, key)

      if record exists:
        if record.fingerprint != fingerprint:
          rollback
          return CONFLICT
        operation = load_operation(record.operation_id)
        commit
        return operation

      operation = create_operation(status="ACCEPTED")
      insert_idempotency_record(scope, key, fingerprint, operation.id)
      insert_outbox_event(operation.id)
    commit

    return operation
```

Ví dụ chỉ thể hiện ranh giới transaction. Triển khai thực tế cần unique constraint cho `(scope, key)` để hai request đồng thời không cùng tạo hai operation. Nếu một request thắng insert và request còn lại gặp unique conflict, request sau đọc lại record đã commit và trả operation đó.

### Lưu dedup record bao lâu?

Thời gian lưu phụ thuộc khả năng caller retry và hậu quả của duplicate. Nếu dedup record bị xóa quá sớm, một retry muộn có thể tạo resource mới. Với thao tác tạo resource lâu dài, có thể cần lưu key-to-operation mapping trong toàn bộ thời gian operation và thêm một cửa sổ bảo vệ sau khi hoàn tất. Với thao tác ngắn, TTL có thể ngắn hơn nhưng phải phù hợp với client retry policy.

Không xóa dedup record khi operation đang chạy hoặc chưa xác định outcome. Nếu resource đã tạo nhưng response thất lạc, dedup record là cách để caller tìm lại kết quả.

### Idempotency ở từng side effect

API idempotent không đủ nếu worker gọi provider không idempotent. Mỗi side effect cần một trong các cơ chế:

- provider hỗ trợ idempotency token;
- resource có deterministic name/key và create-if-absent;
- kiểm tra actual state trước khi create;
- ghi intent và provider operation reference trước khi retry;
- dùng unique external reference để tìm lại resource;
- reconcile provider resource với operation record.

Nếu provider không hỗ trợ idempotency, cần thiết kế quy trình tìm resource đã tạo sau timeout. Không nên retry create mù quáng khi outcome lần trước chưa rõ.

## Kiểm soát request chạy đồng thời

Idempotency xử lý cùng một ý định gửi lặp; concurrency control xử lý nhiều ý định hoặc nhiều worker cùng tác động lên dữ liệu. Hai request có idempotency key khác nhau vẫn có thể cùng cập nhật một resource.

### Các kiểu race condition phổ biến

- Hai workflow cùng tạo service có cùng slug trong một project.
- Hai request cùng cập nhật quota hoặc budget và cả hai đều đọc cùng giá trị cũ.
- Một worker deploy revision mới trong khi worker khác rollback revision trước.
- Hai thao tác scale đồng thời ghi đè replica count.
- Mover workflow thu hồi group cũ trong khi một request khác cấp lại quyền cũ.
- Hai controller cùng reconcile một resource do lease/leader election lỗi.

### Unique constraint và atomic create

Nếu mỗi project chỉ được có một service với slug nhất định, hãy enforce invariant ở database bằng unique constraint, không chỉ kiểm tra ở UI/API trước khi ghi. Hai request có thể cùng vượt qua bước “slug chưa tồn tại” nếu chạy đồng thời.

Ví dụ invariant:

```sql
CREATE UNIQUE INDEX uq_service_project_slug
ON services(project_id, normalized_slug);
```

Tên bảng và câu lệnh chỉ minh họa. Constraint phải đặt trên canonicalized value để `Ledger-API` và `ledger-api` không tạo hai resource nếu quy tắc slug không phân biệt hoa thường.

### Optimistic concurrency control

Với resource được cập nhật thường xuyên, optimistic concurrency dùng version/revision để phát hiện dữ liệu đã đổi kể từ lúc caller đọc.

```http
PATCH /v1/services/ledger-api
If-Match: "resource-version-17"
```

Server chỉ ghi nếu version hiện tại vẫn là 17. Nếu một request khác đã cập nhật thành 18, server trả `409 Conflict` hoặc `412 Precondition Failed` theo contract. Client đọc state mới, tính lại thay đổi và gửi lại nếu phù hợp.

Không tự động retry mọi conflict bằng cách ghi payload cũ lên version mới. Cần merge hoặc yêu cầu người dùng xem lại nếu hai thay đổi không thể kết hợp an toàn.

### Lock, lease và fencing token

Với thao tác không thể chạy đồng thời trên cùng resource, có thể dùng lock hoặc lease. Distributed lock cần xử lý trường hợp worker bị pause lâu hơn lease rồi tiếp tục chạy sau khi worker khác đã nhận lease mới.

Fencing token giải quyết vấn đề này bằng số generation tăng dần. Resource provider hoặc storage layer chỉ chấp nhận write có token mới hơn token đã thấy. Worker cũ có token thấp hơn sẽ bị từ chối dù nó tưởng mình vẫn giữ lock.

Không nên dùng lock như giải pháp mặc định cho mọi workflow. Lock dài làm giảm throughput và có thể gây deadlock. Ưu tiên unique constraint, optimistic concurrency hoặc partitioning theo resource key khi phù hợp.

### Ordering theo resource key

Nếu các event của cùng service phải được xử lý tuần tự, queue có thể partition theo `service_id` hoặc resource key. Điều này giúp giữ thứ tự trong một partition, nhưng không bảo đảm ordering giữa nhiều partition hoặc nhiều hệ thống. Event consumer vẫn cần version check và reconciliation.

## Thiết kế retry policy có giới hạn

Retry giúp phục hồi lỗi tạm thời nhưng cũng có thể khuếch đại sự cố. Khi provider đang quá tải, hàng nghìn workflow retry đồng thời có thể làm tình trạng nghiêm trọng hơn.

### Phân loại lỗi

| Nhóm lỗi | Ví dụ | Hành động thường phù hợp |
| --- | --- | --- |
| Transient | Network timeout, connection reset, `429`, provider `503` | Retry có backoff và jitter |
| Throttling | Rate limit/quota tạm thời | Tôn trọng `Retry-After`, giới hạn concurrency |
| Permanent validation | Schema sai, thiếu field, slug không hợp lệ | Không retry; trả lỗi có thể sửa |
| Authorization | `401`, `403`, policy denial | Không retry tự động; cần sửa identity/approval |
| Conflict | Version mismatch, unique constraint conflict | Đọc state mới và xử lý theo business rule |
| Unknown outcome | Request timeout sau khi provider có thể đã tạo resource | Query operation/resource trước khi retry |
| Dependency unavailable | Database, queue hoặc secret manager mất kết nối | Retry theo deadline; chuyển degraded nếu vượt ngưỡng |
| Poison input | Message không thể parse hoặc vi phạm invariant | Cách ly/DLQ và alert owner |

Không phân loại lỗi chỉ dựa trên HTTP status. Một `500` có thể xảy ra sau khi side effect đã commit; một `409` có thể là kết quả bình thường của idempotency conflict; một `404` có thể là transient nếu resource đang được tạo ở control plane khác. Cần xem contract của provider và operation.

### Exponential backoff và jitter

Một công thức phổ biến:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

Jitter phân tán thời điểm retry để nhiều worker không cùng gọi lại provider ở một thời điểm. Có thể dùng full jitter hoặc equal jitter tùy thư viện; cần chọn một policy nhất quán và test giới hạn.

Ví dụ cấu hình minh họa:

```yaml
retryPolicy:
  maxAttempts: 6
  baseDelay: 500ms
  maxDelay: 30s
  jitter: full
  retryable:
    - NETWORK_TIMEOUT
    - HTTP_429
    - HTTP_503
  respectRetryAfter: true
```

Số lần và thời gian thực tế phải dựa trên SLO của operation và provider. Không retry lâu hơn deadline của caller hoặc business workflow nếu không có cơ chế chuyển sang trạng thái chờ.

### Retry budget và deadline

Mỗi operation nên có deadline tổng thể và ngân sách retry. Ví dụ một bước gọi cloud API có tối đa 6 attempts trong 3 phút; toàn bộ provisioning có thể chờ 20 phút trước khi chuyển `DEGRADED` và yêu cầu can thiệp. Retry budget giúp tránh một operation giữ worker hoặc tạo tải vô hạn.

Khi gần hết deadline:

- dừng retry nếu không còn đủ thời gian;
- lưu trạng thái và error context;
- giải phóng worker/lease;
- chuyển operation sang `WAITING`, `DEGRADED` hoặc `FAILED` theo contract;
- lên lịch retry sau hoặc yêu cầu người dùng thực hiện action.

Không dùng timeout quá ngắn khiến thao tác bình thường liên tục bị retry; cũng không dùng timeout quá dài khiến worker bị giữ trong trạng thái treo.

### Retry budget ở nhiều tầng

Nếu API gateway, SDK, workflow engine và provider client đều retry độc lập, một request có thể nhân số lần gọi theo cấp số nhân. Cần xác định tầng nào chịu trách nhiệm retry, truyền deadline/correlation và giới hạn tổng attempt. Tránh cấu hình retry chồng lấn không có budget chung.

## Durable workflow state và state machine

Workflow dài cần lưu trạng thái bền vững để worker có thể dừng rồi tiếp tục. Không nên giữ tiến độ duy nhất trong bộ nhớ process.

### Operation state model

Một state machine minh họa:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> WAITING_RETRY
    WAITING_RETRY --> RUNNING
    RUNNING --> CHECKPOINTED
    CHECKPOINTED --> RUNNING
    RUNNING --> VERIFYING
    VERIFYING --> SUCCEEDED
    VERIFYING --> DEGRADED
    RUNNING --> COMPENSATING
    COMPENSATING --> FAILED
    COMPENSATING --> DEGRADED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> COMPENSATING
    CANCEL_REQUESTED --> CANCELLED
    REJECTED --> [*]
    SUCCEEDED --> [*]
    FAILED --> [*]
    DEGRADED --> [*]
    CANCELLED --> [*]
```

State transition cần được kiểm soát bằng transaction hoặc compare-and-swap. Không cho phép worker cũ ghi `SUCCEEDED` sau khi operation đã bị cancel hoặc đã chuyển sang recovery path.

### Operation record

Một operation record có thể lưu:

- operation ID, tenant, requester và idempotency key reference;
- operation type và payload fingerprint;
- state hiện tại, state version và timestamps;
- step list, dependency và execution order;
- attempt count, retry deadline và next attempt time;
- checkpoint/result reference của từng step;
- resource IDs và provider operation IDs;
- error code, retryability và compensation status;
- worker/lease owner và fencing token;
- correlation ID và audit metadata.

Không lưu secret value hoặc dữ liệu nhạy cảm không cần thiết trong operation payload. Dùng secret reference, resource reference và access-controlled result store.

### Checkpoint sau side effect

Sau khi một step tạo resource thành công, workflow cần lưu resource ID và provider reference trước khi chuyển sang step tiếp theo. Nếu worker crash sau khi provider tạo resource nhưng trước khi checkpoint được ghi, lần chạy lại phải tìm resource bằng deterministic key hoặc provider operation reference thay vì tạo mới.

Checkpoint nên ghi kết quả đủ để tiếp tục, nhưng không nên lưu mọi dữ liệu tạm. Cần định nghĩa checkpoint boundary ở các bước có side effect hoặc tốn thời gian.

## Queue delivery, acknowledgement và worker recovery

Queue thường giao message theo at-least-once. Consumer cần lưu kết quả bền vững trước khi ack, đồng thời xử lý redelivery an toàn.

### Acknowledge đúng thời điểm

Một thứ tự an toàn phổ biến:

1. Nhận message và xác minh schema/signature.
2. Acquire lease hoặc kiểm tra operation state/version.
3. Thực hiện step idempotent.
4. Lưu step result/checkpoint và cập nhật operation state trong transaction.
5. Commit transaction.
6. Ack message.

Nếu ack trước khi lưu checkpoint, worker crash có thể làm mất việc cần thực hiện. Nếu lưu checkpoint nhưng crash trước ack, message có thể được giao lại; consumer phải nhận diện step đã hoàn tất và không lặp side effect.

### Visibility timeout và heartbeat

Với queue dùng visibility timeout, message sẽ hiển thị lại nếu worker không ack trước hạn. Step dài cần heartbeat/extend visibility. Nếu worker mất heartbeat, message được giao cho worker khác; lease/fencing token ngăn worker cũ tiếp tục ghi state sau khi mất quyền sở hữu.

Visibility timeout không thay thế workflow deadline. Một worker có thể heartbeat vô hạn dù operation không tiến triển; cần progress timeout và liveness check riêng.

### Inbox deduplication

Consumer có thể lưu `message_id` hoặc event ID trong inbox table với unique constraint. Khi message được giao lại, consumer kiểm tra inbox và trả lại kết quả đã xử lý. Việc ghi inbox marker và business state nên nằm trong cùng transaction nếu chúng cùng một database.

Nếu side effect ở provider ngoài transaction, inbox marker một mình không đủ. Cần provider idempotency token, deterministic resource key hoặc reconciliation.

### Transactional outbox

Khi API tạo operation trong database và cần publish message, có nguy cơ transaction database commit nhưng publish queue thất bại, hoặc message được publish nhưng transaction rollback. Transactional outbox giải quyết bằng cách ghi operation và event vào cùng transaction; publisher riêng đọc outbox và gửi message, sau đó đánh dấu published.

Outbox publisher cũng có thể gửi message trùng nếu crash sau publish nhưng trước khi cập nhật outbox. Vì vậy consumer vẫn cần dedup/idempotency. Outbox giúp không mất event giữa hai hệ thống, không tạo exactly-once toàn bộ workflow.

## Khôi phục công việc sau khi worker bị gián đoạn

Worker có thể bị restart do deploy, node eviction, process crash, out-of-memory, network partition hoặc lease expiry. Workflow engine cần có cách phát hiện operation bị bỏ dở và đưa nó trở lại trạng thái có thể tiếp tục.

### Recovery loop

1. Tìm operation đang `RUNNING` nhưng heartbeat/lease đã hết hạn.
2. Đọc state version, checkpoint và step đang thực hiện.
3. Kiểm tra worker cũ có còn lease hợp lệ không; cấp fencing token mới nếu takeover.
4. Đối chiếu provider operation/resource để xác định side effect đã xảy ra chưa.
5. Nếu step đã hoàn tất, ghi nhận checkpoint và tiếp tục step tiếp theo.
6. Nếu step chưa xảy ra và retry an toàn, chạy lại với cùng idempotency token.
7. Nếu outcome không rõ, query provider hoặc chuyển sang reconciliation; không tạo mới mù quáng.
8. Nếu không thể tiếp tục, chạy compensation hoặc đánh dấu `DEGRADED` để operator xử lý.
9. Ghi recovery event và giữ correlation với operation ban đầu.

### Các điểm crash cần kiểm thử

| Điểm crash | Trạng thái có thể xảy ra | Kỳ vọng khi recovery |
| --- | --- | --- |
| Trước khi ghi operation | Request chưa được chấp nhận | Client retry với cùng key tạo đúng một operation |
| Sau khi ghi operation, trước publish | Operation tồn tại, queue chưa có message | Outbox publisher gửi message sau |
| Sau khi nhận message, trước side effect | Message chưa ack | Redelivery chạy step một lần có hiệu lực |
| Sau provider create, trước checkpoint | Resource có thể đã tồn tại | Tìm lại bằng idempotency key/resource key, không tạo duplicate |
| Sau checkpoint, trước ack | Step result đã lưu, message còn pending | Redelivery đọc checkpoint rồi ack |
| Sau một số step thành công | Workflow partial | Resume từ step chưa hoàn tất hoặc compensation theo policy |
| Trong compensation | Một số cleanup đã xảy ra | Compensation idempotent và có thể tiếp tục |
| Sau state update, trước event publish | State đã đổi, consumer chưa nhận event | Outbox/reconciliation phát bù event |

Các test này nên được tự động hóa với fault injection ở boundary giữa transaction, provider call, checkpoint và ack.

### Resume hay restart từ đầu?

Restart toàn bộ workflow đơn giản hơn nhưng có thể lặp side effect và tăng thời gian. Resume từ checkpoint hiệu quả hơn nhưng yêu cầu state machine và step result được thiết kế tốt. Với operation có nhiều resource hoặc chi phí lớn, nên ưu tiên resume; với operation thuần tính toán không side effect, restart có thể hợp lý.

Không nên đánh dấu step thành công trước khi postcondition đạt. Nếu provider trả `202 Accepted`, step có thể chuyển `WAITING_PROVIDER` và tiếp tục poll/watch operation thay vì checkpoint thành `SUCCEEDED`.

## Compensation và Saga cho workflow nhiều hệ thống

Một workflow tạo service có thể không nằm trong một transaction database duy nhất. Repository, cloud provider, secret manager và catalog là các hệ thống độc lập. Khi một bước thất bại, không thể rollback tất cả bằng `ROLLBACK` SQL.

### Saga và compensating action

Saga chia workflow thành các step có side effect và hành động bù trừ tương ứng.

| Step | Side effect | Compensation có thể dùng |
| --- | --- | --- |
| Create repository | Tạo repository | Archive/delete nếu chưa có code quan trọng và policy cho phép |
| Create namespace | Tạo namespace | Xóa namespace nếu không có workload/data cần giữ |
| Provision database | Tạo database | Deprovision sau khi xác minh chưa có dữ liệu cần bảo toàn |
| Create secret reference | Tạo secret/role mapping | Revoke role hoặc disable secret version |
| Register catalog entry | Tạo metadata service | Đánh dấu `provisioning_failed` hoặc archive record |
| Deploy application | Thay đổi runtime | Rollback release hoặc scale về 0 theo policy |

Compensation không nhất thiết là đảo ngược hoàn toàn. Xóa database có thể phá hủy dữ liệu; xóa repository có thể làm mất thay đổi; rollback application không đảo ngược schema migration. Mỗi compensation cần điều kiện an toàn và approval phù hợp.

### Saga state

Mỗi step cần ghi trạng thái side effect và compensation riêng. Nếu compensation thất bại, operation có thể ở `DEGRADED` với resource còn tồn tại và action item rõ ràng. Không được báo `FAILED` như thể không có tài nguyên nào được tạo.

### Khi nào giữ partial resource?

Có trường hợp giữ resource an toàn hơn xóa. Ví dụ database đã chứa dữ liệu do người dùng tạo sau khi workflow tiếp tục một phần; repository đã được team bắt đầu commit; hoặc namespace có resource khác được liên kết. Khi đó, workflow nên chuyển ownership/cleanup sang người vận hành, ghi chi phí và trạng thái partial, không xóa tự động.

## Cancellation và timeout của operation

Người dùng có thể hủy operation đang chạy. Cancellation cần được định nghĩa như một command có semantics, không phải xóa record operation.

### Các trạng thái hủy

- `CANCEL_REQUESTED`: yêu cầu hủy đã được ghi nhận;
- `CANCELLING`: workflow đang dừng step hoặc chạy compensation;
- `CANCELLED`: đã đạt điều kiện dừng theo contract;
- `CANCEL_FAILED` hoặc `DEGRADED`: không thể dừng/cleanup hoàn toàn.

Nếu provider đang xử lý một request không thể hủy, workflow có thể chờ provider hoàn tất rồi chạy compensation. API cần nói rõ cancellation được chấp nhận hay đã hoàn tất.

### Kiểm thử race giữa cancel và completion

Hai lệnh `cancel` và `complete` có thể đến gần như đồng thời. State transition cần atomic compare-and-swap để chỉ một quyết định thắng theo policy. Nếu operation đã `SUCCEEDED`, cancel có thể trả conflict hoặc tạo một operation cleanup riêng. Không nên đổi operation thành `CANCELLED` sau khi resource đã được xác minh sẵn sàng mà không có compensation.

### Timeout theo từng lớp

- request timeout: caller ngừng chờ response;
- step timeout: một thao tác provider vượt thời gian cho phép;
- lease timeout: worker không còn sở hữu step;
- operation deadline: toàn bộ workflow vượt thời gian mục tiêu;
- business deadline: thời điểm sau đó yêu cầu không còn ý nghĩa.

Các timeout này không đồng nghĩa. Request timeout không nên tự động cancel operation; lease timeout cần recovery; operation deadline có thể chuyển degraded; business deadline có thể yêu cầu hủy hoặc escalation.

## API contract cho idempotent asynchronous operation

API self-service nên cung cấp idempotency và operation tracking rõ ràng.

### Tạo operation

```http
POST /v1/projects/payments/services
Idempotency-Key: create-ledger-api-2026-014
Content-Type: application/json
```

```json
{
  "serviceName": "ledger-api",
  "templateVersion": "3.6.0",
  "environment": "staging",
  "ownerTeam": "payments-platform"
}
```

Response:

```http
HTTP/1.1 202 Accepted
```

```json
{
  "operationId": "op-01JXYZ",
  "status": "ACCEPTED",
  "statusUrl": "/v1/operations/op-01JXYZ",
  "idempotencyKey": "create-ledger-api-2026-014"
}
```

Nếu caller gửi lại cùng key và cùng payload, API trả về cùng operation ID. Cùng key với payload khác trả `409 Conflict`. Client không nên tạo key mới chỉ vì request đầu timeout.

### Theo dõi operation

```http
GET /v1/operations/op-01JXYZ
```

```json
{
  "operationId": "op-01JXYZ",
  "status": "RUNNING",
  "stateVersion": 8,
  "currentStep": "provision-database",
  "attempt": 2,
  "nextRetryAt": "2026-12-01T10:45:00Z",
  "completedSteps": ["create-repository", "create-namespace"],
  "pendingSteps": ["provision-database", "create-secret-reference", "register-catalog"],
  "resources": [
    {"type": "repository", "id": "repo-784"},
    {"type": "namespace", "id": "ns-payments-staging"}
  ],
  "correlationId": "corr-01JXYZ"
}
```

Operation response cần phản ánh state đã lưu bền vững, không phải trạng thái local trong memory của worker. Nếu một step đang có outcome không rõ, status nên thể hiện `RECONCILING` hoặc `WAITING_PROVIDER`.

### Error và retry semantics

API cần phân biệt:

- request invalid: client sửa payload;
- conflict: client đọc state mới hoặc dùng key mới cho ý định mới;
- rate limited: client tôn trọng `Retry-After`;
- accepted/running: client poll hoặc subscribe;
- operation failed: xem step error và retryability;
- outcome unknown: query operation/resource trước khi gửi command khác.

Không đưa secret value vào error response. Error nên có code ổn định, message có thể hành động, retryable flag, operation ID và support correlation.

## Kiểm thử các tình huống gửi lặp

Kiểm thử idempotency cần xác minh cả response và side effect thực tế. Chỉ kiểm tra API trả cùng JSON không đủ nếu provider đã tạo hai resource.

### Ma trận test idempotency

| Test | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Cùng key, cùng payload, tuần tự | Gửi request hai lần | Cùng operation/resource; không tạo side effect mới |
| Cùng key, cùng payload, đồng thời | Gửi nhiều request song song | Chỉ một operation thắng unique constraint |
| Cùng key, payload khác | Thay environment hoặc service name | Conflict; không thay đổi operation gốc |
| Key khác, ý định giống nhau | Gửi hai request với hai key | Theo business uniqueness: một resource hoặc hai resource hợp lệ, không mơ hồ |
| Client timeout rồi retry | Drop response sau khi server commit | Retry trả cùng operation |
| Provider timeout sau create | Provider tạo resource nhưng response bị drop | Recovery tìm resource cũ, không tạo duplicate |
| Duplicate queue message | Deliver cùng message nhiều lần | Step result được deduplicate |
| Retry sau khi operation hoàn tất | Gửi lại key cũ trong TTL | Trả kết quả đã lưu, không chạy lại |
| Retry sau TTL | Gửi lại key đã hết hạn | Hành vi theo contract; business uniqueness vẫn bảo vệ resource |
| Principal khác dùng cùng key | Hai tenant/principal gửi key giống nhau | Scope tách biệt; không đọc operation của người khác |

### Kiểm tra side effect

Đếm resource tại provider, record database, secret version, catalog entry và charge event. Xác nhận số lượng và liên kết đúng với operation. Với external provider, dùng test account hoặc fake provider có khả năng ghi nhận từng create/update.

Không chỉ mock provider khi cần kiểm tra idempotency thật. Mock có thể mô phỏng response nhưng không tái hiện unique constraint, timeout sau commit hoặc eventual consistency.

## Kiểm thử concurrency và race condition

Concurrency test cần điều khiển được thời điểm các request cùng đọc/ghi. Nếu chỉ gửi nhiều request ngẫu nhiên, race condition có thể không xuất hiện hoặc khó tái hiện.

### Ma trận test concurrency

| Test | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Tạo cùng slug đồng thời | Hai request khác key, cùng project/slug | Một create thành công; request còn lại conflict/return existing theo contract |
| Cập nhật cùng version | Hai PATCH dùng cùng ETag | Một update thắng; update còn lại nhận conflict |
| Hai scale command | Scale lên 8 và scale xuống 4 đồng thời | Kết quả theo serialization/version rule, không lost update âm thầm |
| Deploy và rollback đồng thời | Hai operation cùng service/environment | Lock/sequence/desired revision rule xác định kết quả |
| Hai worker cùng nhận lease | Force lease expiry và takeover | Fencing token ngăn worker cũ ghi state |
| Event out-of-order | Gửi version 12 trước version 11 | Version cũ không ghi đè version mới |
| Quota race | Hai workflow cùng tiêu thụ phần quota cuối | Atomic reservation không vượt quota |
| Cancel và complete | Gửi command cùng lúc | State transition nhất quán, compensation nếu cần |

### Deterministic concurrency test

Dùng barrier/latch để giữ hai request sau bước đọc nhưng trước bước ghi. Sau khi cả hai đã đọc cùng version, thả barrier để chúng cùng cập nhật. Test có thể chứng minh optimistic concurrency chỉ cho một request commit.

Không dùng `sleep` cố định làm đồng bộ test nếu có thể dùng barrier, test hook hoặc controllable scheduler. Sleep khiến test chậm và flaky.

### Invariant cần kiểm tra

- mỗi `(tenant, idempotency_key, operation_type)` chỉ trỏ tới một operation;
- slug/service ID unique theo scope đã định nghĩa;
- quota reservation không vượt giới hạn;
- state version chỉ tăng, không lùi;
- operation terminal không bị worker cũ ghi đè;
- chỉ lease holder hiện tại với fencing token hợp lệ được commit;
- mỗi resource có owner và operation reference hợp lệ;
- không có duplicate credential hoặc secret version ngoài policy.

## Kiểm thử recovery và fault injection

Recovery test cần chủ động dừng worker hoặc làm dependency lỗi tại những điểm ranh giới. Mục tiêu là chứng minh operation không mất, không lặp side effect nguy hiểm và có thể đạt trạng thái cuối rõ ràng.

### Fault injection matrix

| Điểm lỗi | Cách tạo lỗi | Kết quả mong đợi |
| --- | --- | --- |
| API trước transaction commit | Kill process hoặc drop DB connection | Không có operation/side effect nửa vời; retry tạo đúng một operation |
| Sau commit, trước queue publish | Dừng publisher | Outbox gửi event sau recovery |
| Provider trước khi tạo resource | Return timeout/503 | Retry theo budget, không tạo record giả |
| Provider sau khi tạo resource, trước response | Drop response | Query provider bằng idempotency/reference, không create lần hai |
| Worker sau side effect, trước checkpoint | Kill worker | Recovery tìm lại side effect và ghi checkpoint |
| Sau checkpoint, trước queue ack | Kill worker | Redelivery bỏ qua step đã hoàn tất |
| Lease expiry trong lúc worker pause | Pause worker, cấp lease cho worker khác | Fencing token từ chối write của worker cũ |
| Database mất kết nối khi lưu state | Inject DB outage | Worker không ack khi chưa lưu kết quả bền vững |
| Queue unavailable | Block broker | Outbox backlog tăng có cảnh báo, operation vẫn được lưu |
| Secret manager unavailable | Inject timeout/403 | Không log secret; step chờ hoặc degraded theo policy |
| Compensation thất bại | Làm cleanup API trả lỗi | Operation `DEGRADED`, resource còn tồn tại được liệt kê |
| DLQ/replay | Đưa poison message vào DLQ rồi sửa/replay | Có owner, audit và dedup khi replay |

### Crash point test

Một kỹ thuật hiệu quả là thêm test hook có thể dừng process sau các boundary cụ thể: sau provider response, trước DB commit; sau DB commit, trước ack; sau lease renewal; hoặc giữa hai compensation. Hook chỉ dùng trong test environment và không được mở trong production path.

### Test eventual consistency

Provider có thể mất vài giây để resource xuất hiện trong list API sau khi create trả accepted. Test cần mô phỏng delay và xác minh controller poll theo deadline, không tạo thêm resource chỉ vì list chưa thấy ngay. Cần phân biệt “not found tạm thời” với “create thất bại” theo provider contract.

## Kiểm thử queue, retry và poison message

Queue test nên bao gồm delivery, ack, visibility timeout, ordering, backlog và dead-letter.

Các trường hợp cần thử:

- cùng message được giao nhiều lần;
- worker chết trước ack;
- worker heartbeat bị trễ;
- message vượt visibility timeout;
- message đến sai thứ tự;
- broker reconnect và redelivery;
- queue backlog tăng nhanh;
- poison message gây crash liên tục;
- DLQ đầy hoặc không ghi được;
- replay message sau khi sửa handler.

Poison message không nên retry vô hạn. Sau số lần phù hợp, chuyển sang DLQ với payload đã được bảo vệ, reason code và owner. Replay cần giữ message identity/correlation để dedup; nếu replay tạo một ý định nghiệp vụ mới, phải dùng operation mới có audit.

### Backpressure và retry storm

Khi provider chậm, queue backlog tăng và worker retry đồng loạt. Cần test:

- giới hạn concurrency theo provider/project;
- exponential backoff với jitter;
- retry budget và circuit breaker nếu phù hợp;
- queue age và oldest message alert;
- admission control cho request mới;
- ưu tiên operation theo criticality hoặc tenant fairness;
- recovery ramp-up để tránh dồn tải khi provider hồi phục.

Kiểm thử không chỉ xác nhận hệ thống cuối cùng thành công mà còn xác nhận nó không tự khuếch đại sự cố.

## Kiểm thử compensation và cleanup

Khi một workflow thất bại sau một số side effect, compensation cần được kiểm tra như một workflow riêng: có thể retry, có thể bị gián đoạn và có thể chỉ hoàn tất một phần.

### Ma trận compensation

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Compensation chạy một lần | Resource được cleanup theo policy |
| Compensation gửi lặp | Không xóa nhầm resource khác hoặc lặp side effect nguy hiểm |
| Worker crash trong cleanup | Recovery tiếp tục từ checkpoint |
| Cleanup provider timeout | Query actual state trước khi retry |
| Resource đã có dữ liệu | Không tự xóa; chuyển trạng thái cần owner quyết định |
| Owner đã bắt đầu dùng resource | Chặn destructive compensation hoặc yêu cầu approval |
| Compensation không thể hoàn tất | Operation degraded, resource inventory và action item rõ |

Cleanup cần idempotent và có scope chính xác. Không dùng tên resource có thể tái sử dụng để xóa; nên xác minh resource ID, owner, creation operation và generation trước khi destructive action.

## Kiểm thử cancellation, deadline và recovery policy

Kiểm thử cancellation cần bao gồm command đến trước, trong và sau side effect. Nếu workflow đã tạo database, cancellation không nhất thiết có nghĩa xóa database ngay; policy có thể giữ resource và yêu cầu owner quyết định.

Các trường hợp cần kiểm tra:

- cancel trước khi worker bắt đầu;
- cancel trong lúc chờ provider;
- cancel sau khi provider tạo resource nhưng trước checkpoint;
- cancel khi compensation đang chạy;
- cancel đồng thời với completion;
- operation deadline hết khi queue backlog cao;
- business deadline hết trong lúc external approval chờ;
- cancel request bị gửi lặp;
- caller mất kết nối nhưng operation tiếp tục.

Kết quả phải thể hiện rõ `CANCELLED`, `CANCELLING`, `DEGRADED` hoặc `SUCCEEDED`; không được gắn `CANCELLED` chỉ vì API đã nhận lệnh hủy.

## Observability cho duplicate, retry và recovery

Nếu không có trace và operation history, khó phân biệt request duplicate với retry hợp lệ. Cần ghi nhận các định danh và trạng thái đủ để điều tra.

### Log/metric/trace cần có

- operation ID, step ID, attempt ID và idempotency key fingerprint;
- message/event ID và delivery count;
- lease owner, lease generation và fencing token version;
- provider request ID và provider operation/resource ID;
- retry reason, delay, retry budget và next attempt time;
- checkpoint version và recovery count;
- compensation state và cleanup result;
- operation age, queue age và time-in-state;
- duplicate request/message count;
- conflict, stale write và fencing rejection count.

Không ghi raw idempotency key nếu nó chứa dữ liệu nhạy cảm hoặc có thể dùng để truy cập operation; có thể log hash/fingerprint. Không log secret value trong error context.

### Dashboard và alert

Theo dõi:

- operation accepted-to-completed latency;
- tỷ lệ operation degraded/failed;
- retry attempts theo provider và error class;
- duplicate delivery và dedup hit rate;
- queue backlog và oldest message age;
- expired lease và worker takeover;
- recovery success rate;
- compensation failure và orphan resource count;
- DLQ volume và age;
- concurrent conflict/optimistic lock retry rate.

Alert nên gắn với tác động, ví dụ queue age vượt deadline hoặc orphan resource tăng, thay vì chỉ alert khi retry count tăng nhẹ.

## Ví dụ end-to-end: khôi phục workflow tạo ledger-api

Developer gửi request tạo `ledger-api` trong project `payments`, environment `staging`.

1. **Request:** API nhận `Idempotency-Key=create-ledger-api-014`, xác thực owner và tạo operation `op-014` cùng outbox event trong một transaction.
2. **Duplicate call:** trình duyệt timeout và gửi lại cùng key/payload. API trả lại `op-014`, không tạo operation mới.
3. **Repository step:** worker tạo repository `repo-784`, lưu provider reference và checkpoint.
4. **Namespace step:** worker tạo namespace `ns-payments-staging`, lưu checkpoint.
5. **Database step:** provider tạo database nhưng response bị mất. Worker timeout và crash trước khi checkpoint.
6. **Recovery:** lease hết hạn; worker mới nhận operation với fencing token mới, đọc checkpoint và query provider bằng deterministic resource key.
7. **Dedup side effect:** provider trả về database đã tồn tại từ request trước. Worker ghi resource ID và checkpoint thay vì tạo database thứ hai.
8. **Secret reference step:** secret manager tạm unavailable. Workflow retry theo backoff và budget, không ghi credential vào operation log.
9. **Queue redelivery:** message được giao lại sau khi worker crash trước ack. Inbox/step state xác nhận repository và namespace đã hoàn tất; worker bỏ qua hai step đó.
10. **Catalog registration:** worker đăng ký service với optimistic version check. Nếu owner metadata đã thay đổi, operation xử lý conflict thay vì ghi đè.
11. **Verification:** smoke test và resource checks pass; operation chuyển `SUCCEEDED`, resource IDs và correlation links được trả về.
12. **Audit:** platform lưu attempt history, provider references, retry reasons, recovery event và dedup outcome.

Nếu secret manager tiếp tục unavailable tới khi operation deadline hết, workflow có thể chuyển `DEGRADED` với repository, namespace và database đã tồn tại; không xóa tự động database nếu chưa xác định có dữ liệu hay không. Người dùng thấy rõ tài nguyên nào đã tạo và bước nào cần tiếp tục.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Retry bằng key mới sau timeout | Tạo operation/resource trùng | Giữ idempotency key cho cùng ý định |
| Chỉ dedup ở API | Worker/provider vẫn có thể lặp side effect | Idempotency ở từng step/provider boundary |
| Kiểm tra unique ở application code | Race tạo duplicate | Unique constraint hoặc atomic create |
| Retry mọi lỗi | Khuếch đại outage và lãng phí quota | Phân loại lỗi, deadline và retry budget |
| Không có jitter | Retry storm đồng loạt | Exponential backoff và jitter |
| Ack trước khi checkpoint | Mất công việc khi worker crash | Lưu kết quả bền vững rồi mới ack |
| Checkpoint trước side effect | Báo step hoàn tất dù provider chưa làm | Checkpoint sau postcondition hoặc lưu intent rõ ràng |
| Dùng lock không fencing | Worker cũ vẫn ghi sau lease takeover | Fencing token và state version |
| Restart workflow từ đầu | Lặp side effect và tăng chi phí | Resume từ checkpoint/reconcile actual state |
| Xóa mọi resource khi workflow fail | Mất dữ liệu hoặc xóa resource đã được sử dụng | Compensation theo policy và owner approval |
| Coi timeout là thất bại chắc chắn | Tạo lại resource đã tồn tại | Query operation/provider trước khi retry |
| Không test duplicate message | Lỗi chỉ xuất hiện khi production redelivery | Fault injection và queue integration test |
| Không có DLQ owner | Poison message nằm im | Alert, ownership và replay procedure |
| Không phân biệt cancel accepted/completed | Người dùng tưởng operation đã dừng | Cancellation state machine và verification |
| Không theo dõi orphan resource | Resource tính phí nhưng mất owner | Reconciliation và orphan inventory |

## Checklist kiểm thử platform workflow

Trước khi phát hành một self-service workflow, platform team nên xác nhận:

- mỗi ý định có idempotency key với scope và payload fingerprint;
- cùng key/cùng payload trả cùng operation; cùng key/khác payload trả conflict;
- dedup record được lưu bền vững và có TTL phù hợp;
- từng side effect có provider token, deterministic key hoặc reconciliation;
- invariant quan trọng được enforce bằng unique constraint/atomic operation;
- optimistic concurrency hoặc lease/fencing bảo vệ shared resource;
- event có ID/version và consumer idempotent;
- retry phân loại transient/permanent/unknown outcome;
- backoff, jitter, retry budget và deadline được giới hạn;
- operation/step/attempt state được lưu bền vững;
- checkpoint được ghi sau postcondition phù hợp;
- queue ack sau khi state/checkpoint commit;
- worker heartbeat, lease expiry và takeover được kiểm thử;
- crash point sau provider side effect và trước checkpoint được fault-inject;
- outbox/inbox và dead-letter có owner, alert, replay policy;
- compensation có điều kiện an toàn và có thể retry;
- cancellation phân biệt request, execution và completion;
- API thể hiện rõ accepted, running, degraded, failed và verified;
- test concurrency dùng barrier/latch để tái hiện race;
- provider sandbox/fake hỗ trợ mô phỏng timeout sau commit và eventual consistency;
- dashboard theo dõi retry, duplicate, queue age, recovery, compensation và orphan resource.

Kiểm thử gửi lặp, chạy đồng thời và khôi phục công việc bị gián đoạn giúp chứng minh IDP có thể xử lý các tình huống bình thường của hệ thống phân tán. Khi operation có identity ổn định, side effect idempotent, state được lưu bền vững, concurrency có kiểm soát và recovery dựa trên checkpoint cùng trạng thái thực tế, developer có thể retry an toàn và platform team có thể phục hồi workflow mà không tạo thêm tài nguyên trùng hoặc che giấu các bước đã hoàn tất một phần.
