# API báo tiếp nhận thành công nhưng tài nguyên không được tạo hoặc chưa sẵn sàng

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nhiều thao tác của IDP chạy bất đồng bộ: API nhận yêu cầu, lưu operation, đưa công việc vào hàng đợi, worker gọi cloud hoặc runtime provider, sau đó kiểm tra trạng thái tài nguyên. Vì vậy, API có thể trả `202 Accepted` trong khi database, namespace, bucket hoặc repository vẫn chưa tồn tại.

Đây là hành vi hợp lệ nếu contract quy định rõ `202` chỉ xác nhận yêu cầu đã được tiếp nhận để xử lý. Sự cố xuất hiện khi client hiểu nhầm response đó là tài nguyên đã sẵn sàng, hoặc khi hệ thống trả `202` trước khi lưu request bền vững, không theo dõi được operation, làm mất message, retry sai hoặc không xác minh trạng thái cuối.

Điểm cốt lõi là phân biệt ba mốc: **request được tiếp nhận**, **operation đã thực thi**, và **tài nguyên đạt trạng thái có thể sử dụng**. API, workflow, portal và runbook phải thể hiện rõ từng mốc để developer biết cần chờ, kiểm tra hay xử lý lỗi ở đâu.

## 1. Hiểu đúng ý nghĩa của HTTP 202 Accepted

Theo semantics của HTTP, `202 Accepted` cho biết request đã được chấp nhận để xử lý nhưng quá trình xử lý chưa hoàn tất. Kết quả có thể chưa được xác định tại thời điểm response được gửi. Vì vậy, status code này không chứng minh side effect đã xảy ra hoặc resource đã usable.

Ví dụ:

```http
POST /v1/projects/commerce/databases
Content-Type: application/json
Idempotency-Key: 7f2d...

{
  "name": "orders-db",
  "tier": "standard",
  "region": "region-a"
}
```

Response hợp lệ có thể là:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-8a31
Retry-After: 3
Content-Type: application/json

{
  "operationId": "op-8a31",
  "status": "accepted",
  "statusUrl": "/v1/operations/op-8a31"
}
```

Response này nói rằng IDP đã tiếp nhận operation `op-8a31`. Client cần theo dõi operation qua status URL hoặc event subscription. Nó chưa thể dùng endpoint database vì provider có thể chưa bắt đầu tạo resource.

Không nên trả `201 Created` nếu resource chưa được tạo theo contract. Nếu API tạo một operation resource ngay lập tức, có thể dùng `201` cho operation representation tùy thiết kế API, nhưng phải làm rõ resource được tạo là operation record, không phải database đích. Dùng `202` thường diễn đạt rõ ý định xử lý bất đồng bộ.

## 2. Phân biệt request acceptance, execution và readiness

Một workflow provisioning có thể có nhiều trạng thái trung gian. Cần đặt tên trạng thái phản ánh đúng sự kiện đã xảy ra.

| Mốc | Ý nghĩa | Bằng chứng |
|---|---|---|
| Received | API đã nhận bytes/request | Request handler bắt đầu xử lý |
| Validated | Schema và input cơ bản hợp lệ | Validation result |
| Authorized | Principal được phép yêu cầu thao tác | Policy decision và scope |
| Accepted | Operation được lưu bền vững và có thể theo dõi | Durable operation record và queue/outbox intent |
| Queued | Công việc đã sẵn sàng cho worker | Queue message hoặc scheduler record |
| Running | Worker đã bắt đầu thực thi | Execution lease/worker event |
| Provisioned | Provider đã tạo resource hoặc trả resource ID | Provider response/observed resource |
| Configuring | Các cấu hình sau tạo đang được áp dụng | Controller/operation steps |
| Verifying | Hệ thống kiểm tra hậu điều kiện | Health/readiness checks |
| Ready | Resource đáp ứng contract sử dụng | Readiness evidence và connection/config metadata |
| Failed | Operation không thể hoàn tất theo policy | Terminal failure reason |

`Accepted`, `Running`, `Provisioned` và `Ready` không thể dùng thay thế cho nhau. Ví dụ cloud provider trả resource ID chưa chắc database đã nhận connection, hoàn tất initialization hoặc được gắn policy/network đúng.

## 3. Thiết kế contract bất đồng bộ cho API

Một API bất đồng bộ cần cho client biết request đã được ghi nhận, operation nào theo dõi và trạng thái cuối được xác định ra sao.

Contract nên mô tả:

- Response status khi operation được tiếp nhận.
- `operationId` ổn định và duy nhất trong phạm vi cần thiết.
- URL hoặc phương thức lấy trạng thái.
- Cách nhận cập nhật qua webhook, event hoặc subscription nếu hỗ trợ.
- Danh sách trạng thái và chuyển trạng thái hợp lệ.
- Cách biểu diễn progress và step hiện tại.
- Error code, reason code và khả năng retry.
- Timeout/deadline dự kiến và semantics của cancellation.
- Cách client xử lý duplicate request và idempotency key.
- Thời gian lưu operation history và quyền truy cập status.

Không nên bắt client suy luận trạng thái từ thời gian đã trôi qua hoặc kiểm tra xem resource có xuất hiện trong catalog hay chưa. Operation status phải là nguồn thông tin rõ ràng về tiến trình của request.

## 4. Bảo đảm chỉ trả Accepted sau khi ghi nhận bền vững

Một lỗi nghiêm trọng là API trả `202` trước khi request được lưu bền vững hoặc trước khi có cơ chế bảo đảm công việc sẽ được phát đi. Nếu process restart ngay sau response, client tin rằng request đang chạy nhưng hệ thống không còn dấu vết để xử lý.

Một acceptance flow an toàn thường gồm:

1. Xác thực principal và kiểm tra authorization.
2. Validate input và policy/quota cần thiết cho acceptance.
3. Tạo operation record với ID và idempotency key.
4. Ghi operation cùng intent phát message trong một transaction hoặc cơ chế tương đương.
5. Commit thành công.
6. Trả `202` kèm operation reference.
7. Dispatcher/outbox publisher đưa message đến broker và cập nhật trạng thái delivery.

Nếu không thể commit operation record, API nên trả lỗi phù hợp như `5xx` hoặc lỗi dependency; không được trả `202` giả. Nếu message broker tạm thời lỗi nhưng outbox đã commit bền vững, operation vẫn có thể được tiếp tục khi dispatcher phục hồi.

## 5. Tránh mất việc giữa database và queue bằng Transactional Outbox

Một race condition phổ biến xảy ra khi API ghi operation vào database rồi publish message đến queue bằng hai thao tác độc lập. Nếu database commit thành công nhưng publish thất bại, operation bị kẹt. Nếu publish thành công nhưng database rollback, worker nhận message không có state tương ứng.

Transactional Outbox giải quyết khoảng trống này bằng cách ghi operation và outbox event trong cùng transaction:

```mermaid
flowchart TD
    A[API receives request] --> B[Validate and authorize]
    B --> C[DB transaction]
    C --> D[Insert operation]
    C --> E[Insert outbox event]
    D --> F[Commit]
    E --> F
    F --> G[Return 202 with operation ID]
    F --> H[Outbox dispatcher]
    H --> I[Publish queue message]
    I --> J[Mark outbox delivered]
    I --> K[Worker executes operation]
```

Dispatcher có thể publish lặp nếu mất acknowledgement sau khi broker đã nhận message. Consumer cần idempotent và deduplicate theo event/operation ID. Outbox không tạo exactly-once end-to-end; nó giúp không mất ý định xử lý giữa transaction và message publication.

## 6. Dùng state machine thay vì một cờ boolean

Một trường `created=true/false` không mô tả đủ vòng đời của operation. Nên dùng state machine với các trạng thái và chuyển trạng thái có điều kiện.

Ví dụ:

```text
Accepted -> Queued -> Running -> Provisioning -> Configuring -> Verifying -> Ready
                           |           |             |             |
                           +-> Retry   +-> Retry     +-> Failed    +-> Failed
                           |
                           +-> CancelRequested -> Canceled
```

State machine cần quy định:

- Trạng thái nào là non-terminal và terminal.
- Chuyển trạng thái nào được phép.
- Ai hoặc thành phần nào được quyền chuyển trạng thái.
- Có cần version/compare-and-swap để tránh ghi đè concurrent update không.
- Retry giữ nguyên operation hay tạo attempt record riêng.
- Cancellation có thể dừng ở bước nào.
- Partial completion được biểu diễn thế nào.
- Thời điểm nào operation được xem là thành công đối với user journey.

Không nên chuyển `Failed` về `Running` chỉ bằng cách ghi đè trạng thái. Retry thủ công nên tạo attempt hoặc action mới có audit, giữ lại lịch sử lỗi cũ và xác minh side effect trước khi chạy lại.

## 7. Phân biệt resource tồn tại với resource sẵn sàng

Một provider có thể báo đã tạo resource nhưng resource vẫn chưa thể sử dụng. Với database, có thể cần initialization, user/schema creation, network attachment và secret issuance. Với Kubernetes namespace, có thể cần quota, network policy, service account và admission policy. Với repository, có thể cần branch protection, webhook và permission.

Readiness contract cần định nghĩa các điều kiện tối thiểu:

| Resource | Điều kiện tồn tại | Điều kiện sẵn sàng gợi ý |
|---|---|---|
| Database | Provider trả resource ID | Endpoint reachable, database initialized, principal có quyền, TLS/config hợp lệ |
| Kubernetes namespace | Namespace object tồn tại | Quota/network policy/service account được áp dụng, workload có thể tạo theo policy |
| Object bucket | Bucket được tạo | Encryption, access policy, lifecycle và endpoint access đã xác minh |
| Repository | Repository ID/URL tồn tại | Default branch, permission, branch protection và webhook đúng |
| CI pipeline | Pipeline definition tồn tại | Runner/credential hợp lệ và test pipeline có thể khởi chạy |
| Queue/topic | Queue/topic được tạo | Permission, retention, encryption và producer/consumer access được kiểm tra |

`Ready` phải phản ánh contract mà consumer cần. Không cần đợi mọi tác vụ tùy chọn hoàn tất; nhưng không được báo ready khi điều kiện bắt buộc còn thiếu.

## 8. Thiết kế readiness check theo hậu điều kiện

Readiness check nên kiểm tra kết quả mà client sẽ sử dụng, không chỉ kiểm tra provider API trả success.

Ví dụ database:

1. Provider báo instance state là `available`.
2. IDP xác minh endpoint và network path.
3. Kiểm tra TLS và trust chain.
4. Thử xác thực bằng principal/workload identity dự kiến.
5. Kiểm tra database/schema hoặc user đã được tạo.
6. Xác minh secret reference được lưu đúng nơi và không bị lộ.
7. Ghi resource metadata và connection contract vào catalog.
8. Chuyển operation sang `Ready`.

Readiness check cần timeout, retry policy và phân loại lỗi. Nếu provider state available nhưng network path chưa thông, operation có thể ở `Verifying` với reason cụ thể thay vì báo success hoặc fail chung chung.

## 9. Không phụ thuộc vào một lần poll hoặc một response của provider

Provisioning API thường trả operation ID của provider hoặc trạng thái `creating`. Client IDP cần theo dõi đến khi trạng thái đạt mục tiêu, nhưng polling quá dày có thể gây rate limit.

Thiết kế polling:

- Dùng backoff tăng dần và jitter.
- Tôn trọng `Retry-After` hoặc polling interval do provider công bố.
- Có deadline tổng và timeout riêng cho từng bước.
- Lưu provider operation ID để tiếp tục sau restart.
- Giảm tần suất polling khi không có thay đổi.
- Ưu tiên webhook/event nếu provider hỗ trợ, nhưng vẫn có reconciliation fallback.
- Phân biệt provider operation complete với resource ready theo contract IDP.

Không nên giữ HTTP request ban đầu mở trong nhiều phút để chờ provider. Client cần nhận operation reference nhanh và theo dõi qua endpoint riêng.

## 10. Xử lý eventual consistency của catalog và provider

Sau khi resource được tạo, catalog hoặc inventory API có thể chưa hiển thị ngay do replication, indexing hoặc webhook delay. Điều này không nhất thiết có nghĩa resource chưa tồn tại.

Nên phân biệt:

- Provider observed state: trạng thái thực tế theo API của provider.
- IDP operation state: trạng thái điều phối và thực thi yêu cầu.
- Catalog projection: dữ liệu hiển thị/tra cứu được đồng bộ từ nguồn khác.
- Consumer readiness: khả năng sử dụng theo contract của workload.

Catalog có thể cập nhật trễ nhưng operation vẫn có thể kiểm tra trực tiếp resource và readiness. Ngược lại, catalog entry có thể tồn tại do request đã ghi metadata dù provisioning thất bại. Không dùng sự xuất hiện của catalog record làm bằng chứng duy nhất rằng resource đã sẵn sàng.

## 11. Dùng idempotency để chống tạo trùng tài nguyên

Client có thể timeout sau khi gửi request và không biết server đã tiếp nhận hay chưa. Nếu gửi lại mà không có idempotency, IDP có thể tạo hai operation và hai resource cùng tên hoặc cùng mục đích.

Một API provisioning nên hỗ trợ idempotency key:

- Client tạo key ổn định cho một ý định nghiệp vụ.
- Server lưu key cùng principal, scope và request fingerprint.
- Cùng key và cùng payload trả lại operation/result hiện có.
- Cùng key nhưng payload khác phải trả conflict.
- Key có retention đủ dài để bao phủ retry window.
- Key không được dùng chung giữa các principal hoặc tenant nếu scope không tương thích.

Idempotency key giúp request lặp không tạo operation mới, nhưng worker và provider call cũng cần idempotency hoặc external resource identity. Nếu cloud API không hỗ trợ idempotency key, IDP có thể dùng deterministic resource name, tags và lookup-before-create theo policy.

## 12. Retry đúng lỗi và đúng tầng

Không phải mọi lỗi đều nên retry. Retry không có phân loại có thể làm tăng tải, tạo resource trùng hoặc che giấu lỗi cấu hình.

| Loại lỗi | Hành vi gợi ý |
|---|---|
| Network timeout tạm thời | Retry với backoff/jitter sau khi kiểm tra external operation |
| Provider `429` | Tôn trọng `Retry-After`, giảm concurrency và áp dụng rate limit |
| Provider `5xx` | Retry giới hạn nếu thao tác idempotent |
| Invalid parameter | Không retry; trả reason code và hướng dẫn sửa input |
| Authorization denied | Không retry; yêu cầu xử lý quyền hoặc policy |
| Quota exceeded | Có thể retry sau khi quota thay đổi; không lặp liên tục |
| Resource name conflict | Tra cứu resource hiện có và xác minh ownership; không tạo tên khác âm thầm |
| Readiness timeout | Kiểm tra provider/consumer state; chuyển failed hoặc manual review theo policy |
| Worker crash | Lease hết hạn và operation được claim lại an toàn |

Retry nên có giới hạn số lần, tổng thời gian và retry budget theo dependency. Sau khi vượt ngưỡng, operation chuyển `Failed` hoặc `NeedsAttention` với thông tin đủ để operator điều tra.

## 13. Tránh đánh dấu thành công khi worker chỉ gửi lệnh tạo

Một lỗi thiết kế thường gặp là worker gọi provider create API thành công rồi lập tức đặt operation `Succeeded`. Response provider có thể chỉ là acknowledgement, không phải trạng thái cuối.

Worker cần kiểm tra:

- Provider operation đã hoàn tất chưa.
- Resource ID có tồn tại và thuộc đúng account/region không.
- Resource state có đạt trạng thái mong muốn không.
- Các policy và cấu hình bắt buộc đã được áp dụng chưa.
- Credential/reference có thể được cấp an toàn không.
- Consumer có thể sử dụng resource theo contract không.

Nếu workflow chỉ cam kết “yêu cầu tạo đã được gửi tới provider”, cần đặt tên capability và response phù hợp. Nếu cam kết “resource sẵn sàng cho developer”, `Succeeded/Ready` phải đợi các hậu điều kiện đó.

## 14. Quản lý partial failure và compensation

Provisioning IDP thường gồm nhiều side effect: tạo resource, cấu hình network, cấp secret, đăng ký catalog và tạo pipeline. Một bước thất bại không có nghĩa các bước trước tự động được rollback.

Ví dụ:

```mermaid
flowchart TD
    A[Create database] --> B[Configure network]
    B --> C[Create workload identity]
    C --> D[Store secret reference]
    D --> E[Register catalog]
    E --> F[Verify readiness]
    F --> G[Ready]
    C --> X[Step failed]
    D --> X
    E --> X
    X --> H[Reconcile or compensate]
    H --> I[Retry safely / retain partial state / cleanup]
```

Không phải lúc nào cũng nên xóa mọi thứ đã tạo. Nếu database đã chứa dữ liệu hoặc được consumer khác sử dụng, compensation bằng delete có thể gây mất dữ liệu. Workflow cần phân loại side effect có thể đảo ngược, cần giữ lại hoặc cần operator review.

Mỗi step nên ghi external resource ID và kết quả. Khi lỗi, hệ thống biết phần nào đã hoàn thành, phần nào chưa, và hành động phục hồi phù hợp.

## 15. Dùng reconciliation để xử lý trạng thái không chắc chắn

Nếu worker mất kết nối sau khi gửi create request, IDP có thể không biết provider đã tạo resource hay chưa. Không nên mặc định thất bại rồi gửi create lần nữa.

Reconciliation nên:

1. Đọc operation state và external operation ID nếu có.
2. Query provider theo operation ID, deterministic name hoặc tag.
3. Xác minh account, region, owner và request fingerprint.
4. Nếu resource tồn tại và đạt readiness, cập nhật operation.
5. Nếu resource đang tạo, tiếp tục theo dõi.
6. Nếu resource chưa tồn tại, quyết định retry theo idempotency policy.
7. Nếu trạng thái mâu thuẫn hoặc resource không thuộc request, chuyển manual review.

Reconciliation cần có giới hạn tần suất và audit. Không tự nhận resource chỉ vì tên trùng; cần xác minh ownership và metadata để tránh chiếm nhầm tài nguyên của team khác.

## 16. Theo dõi operation bằng status endpoint

Status endpoint là hợp đồng giữa client và workflow. Nó nên trả representation ổn định, không để client đọc trực tiếp bảng nội bộ hoặc queue.

Ví dụ:

```http
GET /v1/operations/op-8a31
```

```json
{
  "operationId": "op-8a31",
  "kind": "database.provision",
  "status": "verifying",
  "progress": {
    "completedSteps": 4,
    "totalSteps": 6,
    "currentStep": "validate-connectivity"
  },
  "resource": {
    "type": "database",
    "id": "db-42",
    "readiness": "pending"
  },
  "createdAt": "2026-12-01T04:00:00Z",
  "updatedAt": "2026-12-01T04:01:20Z",
  "retryAfterSeconds": 5
}
```

Response thực tế không nên tiết lộ provider credential, secret, nội dung policy nhạy cảm hoặc internal hostname không cần thiết. `progress` là thông tin hỗ trợ; client không nên phụ thuộc vào số step nếu workflow version có thể thay đổi. `status` và terminal outcome mới là contract chính.

## 17. Thiết kế failure response có thể hành động

Khi operation thất bại, client cần biết điều gì xảy ra và bước tiếp theo. Một reason code tốt ổn định hơn việc bắt client phân tích chuỗi thông báo tự do.

Ví dụ failure representation:

```json
{
  "operationId": "op-8a31",
  "status": "failed",
  "error": {
    "code": "PROVIDER_QUOTA_EXCEEDED",
    "category": "dependency_limit",
    "retryable": false,
    "message": "Quota database trong region đã hết.",
    "action": "Yêu cầu owner xem xét quota hoặc chọn offering/region được hỗ trợ."
  },
  "supportReference": "op-8a31"
}
```

Không trả stack trace, raw provider response hoặc secret. Có thể cung cấp correlation ID và link đến support guidance. Nếu lỗi có thể retry sau khi điều kiện thay đổi, nêu rõ điều kiện đó; không khuyến khích người dùng bấm retry liên tục.

## 18. Thiết kế timeout và deadline đầu-cuối

Một operation có thể kẹt ở queue, chờ provider hoặc chờ readiness. Cần có timeout riêng cho từng bước và deadline tổng.

Timeout policy nên quy định:

- Maximum queue wait trước khi cảnh báo hoặc từ chối.
- Worker execution timeout theo loại job.
- Provider API connect/read timeout.
- Provider provisioning deadline.
- Readiness verification timeout.
- Overall operation deadline.
- Thời gian giữ operation history và trạng thái terminal.

Timeout không đồng nghĩa resource chắc chắn không tồn tại. Nếu provider operation vẫn chạy sau khi client timeout, IDP cần lưu trạng thái `Unknown`/`Reconciling` hoặc tương đương, kiểm tra provider trước khi retry. Không chuyển thẳng sang `Failed` rồi xóa metadata cần thiết để tìm side effect.

## 19. Phân biệt cancel request với hủy side effect

Client có thể hủy operation khi đã chờ lâu, nhưng cancellation semantics cần được định nghĩa. Hủy việc chờ không nhất thiết hủy được thao tác provider đang chạy.

API có thể nhận:

```http
POST /v1/operations/op-8a31/cancel
```

Response có thể xác nhận `cancel_requested`. Worker sau đó kiểm tra step hiện tại và khả năng cancel của provider. Operation chỉ chuyển `canceled` khi hệ thống xác minh được trạng thái cuối phù hợp.

Nếu resource đã được tạo, cancellation có thể cần deprovision hoặc giữ resource ở trạng thái partial theo policy. Không nên báo `Canceled` ngay khi nhận cancel request nếu side effect vẫn tiếp tục.

## 20. Kiểm tra quota và policy trước acceptance

Một request có thể được nhận rồi thất bại sau nhiều phút vì quota hoặc policy chỉ được kiểm tra quá muộn. Có thể kiểm tra những điều kiện nhanh và ổn định trước khi trả `202`:

- Principal có quyền yêu cầu operation không.
- Project/environment có được phép dùng offering không.
- Input có hợp lệ và resource type được hỗ trợ không.
- Quota/budget hiện tại có đủ theo ước lượng không.
- Required approval đã có hay cần tạo approval step.
- Dependency bắt buộc có trạng thái khả dụng cơ bản không.

Không thể loại bỏ mọi lỗi phát sinh sau acceptance: quota có thể thay đổi, provider có thể outage hoặc resource allocation có thể cạnh tranh. Nhưng preflight giảm các request chắc chắn thất bại và giúp trả lỗi sớm khi có thể.

## 21. Observability xuyên suốt request, operation và resource

Để điều tra trường hợp `202` nhưng không có resource, cần liên kết request ban đầu với operation, queue message, worker attempt, provider operation và resource ID.

Các định danh nên có:

- `requestId`: một lần gọi API.
- `idempotencyKey`: một ý định nghiệp vụ từ client.
- `operationId`: workflow được theo dõi.
- `attemptId`: một lần thực thi/retry.
- `traceId`/`spanId`: liên kết distributed trace.
- `providerOperationId`: operation do cloud/Git/CI provider cấp.
- `resourceId`: tài nguyên cuối cùng.
- `serviceId`, `projectId`, `tenantId` và `environment`.

Metrics hữu ích:

- Accepted rate so với operation started rate.
- Queue depth và oldest message age.
- Thời gian từ Accepted đến Running.
- Provisioning duration và readiness duration.
- Tỷ lệ operation không có terminal state sau deadline.
- Retry, duplicate, timeout và provider throttling rate.
- Số operation có resource tạo một phần nhưng chưa được catalog hóa.
- Tỷ lệ operation `Ready` nhưng consumer readiness check thất bại.

Không đưa request ID, resource ID hoặc tenant ID cardinality cao vào metric label nếu làm tăng chi phí. Giữ định danh chi tiết trong logs/traces có kiểm soát truy cập.

## 22. Xây dashboard theo vòng đời operation

Dashboard nên cho thấy số lượng operation ở từng trạng thái và thời gian chuyển trạng thái.

Một dashboard có thể gồm:

- Accepted, queued, running, verifying, ready và failed count.
- Queue age p50/p95/p99 theo operation type.
- Tỷ lệ operation đạt Ready trong deadline.
- Operation quá hạn không có terminal state.
- Provider API latency, 429/5xx và quota errors.
- Worker concurrency, saturation và restart.
- Partial resource count và reconciliation backlog.
- Cleanup/compensation failure.
- Top reason code và affected service/tenant cohort.

Đặc biệt cần cảnh báo khi số operation `Accepted` tăng nhưng số operation `Running` không tăng, hoặc khi `Provisioned` tăng nhưng `Ready` bị kẹt. Đây là các dấu hiệu rõ hơn so với chỉ theo dõi API 2xx rate.

## 23. Thiết kế alert và runbook cho operation bị kẹt

Alert nên phản ánh tác động và có hướng điều tra cụ thể. Ví dụ:

- Operation ở `Accepted` quá lâu mà chưa được enqueue.
- Queue message có tuổi vượt SLO.
- Worker lease hết hạn nhiều lần hoặc consumer lag tăng.
- Provider operation không có update sau deadline.
- Resource đã tồn tại nhưng readiness check liên tục thất bại.
- Operation terminal `Failed` nhưng resource vẫn còn tồn tại.
- Operation `Ready` nhưng catalog/resource lookup không thể tìm thấy.
- Outbox backlog hoặc dispatcher error tăng.

Runbook cần hướng dẫn kiểm tra operation record, outbox/queue, worker attempt, provider operation, resource inventory và catalog projection. Trước khi retry, phải xác minh side effect và idempotency. Trước khi cleanup, phải xác minh ownership và resource ID.

## 24. Cải thiện trải nghiệm developer khi workflow chưa hoàn tất

Portal/CLI nên hiển thị rõ request đã được nhận nhưng chưa sẵn sàng. Thông tin tối thiểu:

- Operation ID và trạng thái hiện tại.
- Thời điểm gửi và cập nhật gần nhất.
- Bước đang chạy hoặc đang chờ.
- Hành động người dùng cần làm nếu có.
- Cách refresh hoặc nhận notification.
- Link support/reference khi operation vượt thời gian dự kiến.
- Thông báo khi resource thực sự đạt Ready.

Không nên hiển thị “Database created successfully” ngay sau `202`. Có thể hiển thị “Yêu cầu tạo database đã được tiếp nhận; đang xử lý” và đổi sang “Database sẵn sàng” sau khi readiness contract đạt.

Nếu operation chậm hơn bình thường, portal có thể đưa ra trạng thái “đang chờ nhà cung cấp” hoặc “đang xác minh kết nối” mà không tiết lộ chi tiết nhạy cảm. Trạng thái cần cập nhật từ operation source of truth, không tự đoán dựa trên spinner.

## 25. Phân loại nguyên nhân thường gặp

| Nguyên nhân | Triệu chứng | Kiểm tra ưu tiên |
|---|---|---|
| Request không được lưu bền vững | `202` trả về nhưng không có operation record | API transaction, response timing, DB commit |
| Outbox/queue publish thất bại | Operation `Accepted` mãi không `Running` | Outbox backlog, dispatcher logs, broker health |
| Consumer không chạy | Queue backlog tăng, worker không nhận job | Consumer deployment, subscription, permissions |
| Worker crash hoặc lease hết hạn | Operation lặp attempt hoặc bị kẹt | Worker logs, lease/heartbeat, resource limits |
| Provider throttling/quota | Provisioning chậm hoặc fail sau retry | 429, Retry-After, account quota, concurrency |
| Provider eventual consistency | Resource lookup chưa thấy sau create | Provider operation state, polling interval, inventory lag |
| Readiness check quá nghiêm hoặc sai | Resource tồn tại nhưng operation không Ready | Readiness contract, network/auth check, timeout |
| Catalog projection trễ | Resource sẵn sàng nhưng catalog chưa cập nhật | Event consumer, indexing lag, reconciliation |
| Permission sai ở bước sau | Provider tạo resource nhưng cấu hình access thất bại | IAM/policy binding, identity mapping, audit |
| Duplicate request | Có nhiều resource hoặc operation trùng | Idempotency storage, client retry, deduplication |
| Cleanup/compensation thất bại | Operation failed nhưng resource còn tồn tại | Resource registry, compensation state, provider delete |

## 26. Ví dụ: API trả 202 nhưng database không được tạo

Developer gửi request tạo database. API validate input, ghi operation và trả `202` với `operationId=op-8a31`. Portal hiển thị “đang xử lý”. Sau vài phút, operation vẫn ở `Accepted`.

Nhóm vận hành kiểm tra thấy operation record tồn tại nhưng không có queue message. Outbox record ở trạng thái pending; dispatcher log cho thấy broker từ chối kết nối sau một lần deploy. Vì operation và outbox đã được commit cùng transaction, không mất yêu cầu. Sau khi broker phục hồi, dispatcher publish message, consumer nhận và worker bắt đầu xử lý.

Cloud provider tạo database và trả `providerOperationId`. Worker poll đến khi provider báo available, sau đó kiểm tra network, TLS, principal và schema. Catalog projection cập nhật trễ vài giây nhưng readiness đã được xác minh trực tiếp. Operation chuyển `Ready`, portal thông báo endpoint/secret reference có thể sử dụng. Không cần developer gửi lại request.

## 27. Ví dụ: provider đã tạo resource nhưng worker timeout

Worker gửi create database request. Cloud provider đã tạo resource `db-42`, nhưng kết nối bị timeout trước khi worker nhận response. Operation bị ghi `Unknown` hoặc attempt timeout.

Nếu worker retry create bằng key mới, có thể tạo database thứ hai. Thay vào đó, reconciliation truy vấn provider theo external operation ID hoặc deterministic name/tag gắn với `operationId`. Khi xác minh `db-42` thuộc đúng project và request, workflow tiếp tục readiness check và cập nhật operation. Nếu không tìm thấy resource sau thời hạn xác định, hệ thống mới quyết định retry an toàn.

## 28. Ví dụ: resource tồn tại nhưng chưa sẵn sàng

Cloud API trả trạng thái database `available`, nhưng workload không kết nối được. Readiness check phát hiện security group chưa áp dụng hoặc DNS chưa cập nhật. Operation vẫn ở `Verifying` với reason `NETWORK_NOT_READY`.

Worker kiểm tra cấu hình network và retry bước cấu hình theo idempotency. Nếu vượt deadline, operation chuyển `Failed` hoặc `NeedsAttention` theo policy, giữ lại resource ID và cung cấp hướng dẫn support. Hệ thống không xóa database tự động nếu resource có thể đã chứa dữ liệu hoặc cần operator review.

## 29. Kiểm thử semantics của API và workflow

Test cần chứng minh API không hứa quá mức và workflow xử lý được các tình huống lỗi.

Các trường hợp quan trọng:

- API chỉ trả `202` sau khi operation và intent xử lý được lưu bền vững.
- Restart API ngay sau response không làm mất operation.
- Broker unavailable không làm operation biến mất.
- Duplicate request với cùng idempotency key không tạo resource trùng.
- Cùng key nhưng payload khác trả conflict.
- Worker restart giữa các step có thể tiếp tục an toàn.
- Provider timeout sau side effect được xử lý bằng reconciliation.
- Provider 429 tôn trọng Retry-After và không tạo retry storm.
- Resource tồn tại nhưng readiness fail không được đánh dấu Ready.
- Catalog lag không làm nhầm lẫn provider state và operation state.
- Cancellation không báo thành công trước khi side effect được xử lý.
- Compensation không xóa resource ngoài scope hoặc resource đã được dùng.
- Operation cuối cùng luôn có terminal state hoặc được cảnh báo khi quá hạn.

Test nên dùng sandbox provider/resource, test identity và dữ liệu synthetic. Mỗi resource tạo ra cần owner, operation ID và TTL để cleanup an toàn.

## 30. Mẫu checklist điều tra sự cố 202 nhưng không có resource

| Bước | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| 1. Request | Client gửi request nào, khi nào và với idempotency key nào? | Request log, principal, payload fingerprint |
| 2. Acceptance | API có thực sự commit operation không? | Operation record, transaction outcome |
| 3. Outbox | Có intent phát message không? | Outbox row/state, dispatcher log |
| 4. Queue | Message đã được broker nhận và consumer ack chưa? | Queue offset, message ID, consumer lag |
| 5. Worker | Attempt nào chạy, lease có còn hợp lệ không? | Worker log, attempt ID, heartbeat |
| 6. Provider | External operation/resource có tồn tại không? | Provider operation ID, resource inventory |
| 7. Readiness | Các hậu điều kiện nào chưa đạt? | Health/network/auth/config checks |
| 8. Catalog | Projection có cập nhật và trỏ đúng resource không? | Catalog event, sync lag, resource reference |
| 9. Retry | Có thể retry an toàn hay cần reconcile? | Idempotency record, side-effect history |
| 10. Recovery | Cần resume, compensate, cleanup hay manual review? | Runbook, ownership, approval và audit |

Khi hoàn tất điều tra, ghi rõ request đã được nhận hay chưa, resource có được tạo hay không, readiness thiếu điều kiện nào, operation sẽ tiếp tục hay kết thúc và ai sở hữu bước tiếp theo.

## 31. Checklist thiết kế API bất đồng bộ cho IDP

- `202 Accepted` chỉ được trả sau khi operation được lưu bền vững.
- Response cung cấp operation ID và status URL rõ ràng.
- Operation state machine có trạng thái trung gian và terminal.
- Client không nhầm Accepted với Ready.
- Outbox hoặc cơ chế tương đương bảo đảm intent không bị mất.
- Consumer và worker xử lý duplicate idempotent.
- Provider operation ID và resource ID được lưu để reconciliation.
- Retry phân loại lỗi, có backoff, jitter và budget.
- Readiness contract định nghĩa hậu điều kiện sử dụng.
- Timeout không đồng nghĩa side effect không xảy ra.
- Cancellation semantics được công bố.
- Partial failure và compensation có policy rõ.
- Status endpoint không lộ secret hoặc thông tin nội bộ nhạy cảm.
- Logs, metrics và traces liên kết request, operation, attempt và resource.
- Portal/CLI hiển thị trạng thái và hành động tiếp theo dễ hiểu.
- Runbook có bước kiểm tra trước retry hoặc cleanup.
- Test bao gồm broker/provider failure, duplicate, timeout và recovery.

API báo tiếp nhận thành công nhưng tài nguyên không được tạo hoặc chưa sẵn sàng là vấn đề của contract và workflow nếu hệ thống không làm rõ trạng thái, bảo đảm lưu bền vững và xác minh kết quả. Khi `202` được hiểu đúng là acceptance, operation có ID để theo dõi, worker thực thi idempotent và readiness được kiểm tra theo hậu điều kiện, developer có thể tin tưởng vào self-service ngay cả khi provisioning cần thời gian. Nền tảng cũng có đủ bằng chứng để phân biệt request bị mất, job bị kẹt, provider chậm, resource chưa sẵn sàng và catalog cập nhật trễ.
