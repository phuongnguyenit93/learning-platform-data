# Gửi lại yêu cầu gây tạo trùng do thiếu kiểm soát lũy đẳng

> **Chương:** Sai lầm và sự cố  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API, policy guardrails và golden paths. Provisioning thường đi qua API, queue, worker và provider bất đồng bộ. Khi client timeout, người dùng refresh hoặc gửi lại request vì không biết lần trước đã được xử lý chưa. Nếu platform không kiểm soát lũy đẳng, một ý định tạo service/database/namespace có thể sinh nhiều resource, nhiều chi phí và nhiều side effects. Idempotency giúp cùng một ý định được xử lý an toàn qua retry và delivery lặp.

## 1. Dấu hiệu: một lần bấm tạo ra hai hoặc nhiều tài nguyên

Developer nhấn “Create database”. Portal quay vòng lâu rồi báo timeout. Developer không biết request đã tới server hay chưa nên bấm lại. Lần thứ hai trả 202 và portal hiển thị operation thành công. Vài phút sau, hai database cùng tên gần giống nhau xuất hiện trong cloud account; một database có backup policy, database còn lại thì không. Catalog chỉ tham chiếu một resource và chi phí phát sinh gấp đôi.

Những biểu hiện thường gặp:

- Một lần submit tạo nhiều operation cho cùng ý định.
- Refresh trang làm request create được gửi lại.
- Client retry sau timeout dù server đã persist operation.
- Queue redelivery khiến worker gọi provider create lần nữa.
- Hai worker đồng thời xử lý cùng request.
- Provider response bị mất nên adapter không biết resource đã tạo.
- Browser double-click tạo hai idempotency contexts khác nhau.
- API gateway retry POST mà không có contract idempotency.
- Developer tạo lại resource vì portal không hiển thị trạng thái cũ.
- Resource trùng tên nhưng khác ID, khác owner hoặc khác cấu hình.
- Cleanup xóa nhầm resource đang được workload khác sử dụng.
- Billing tăng dù catalog chỉ ghi nhận một resource.

Vấn đề không nằm ở việc người dùng bấm nhiều lần. Hệ thống phân tán có thể giao lại request, message hoặc callback; response có thể mất dù side effect đã xảy ra. API provisioning phải thiết kế để retry không làm lặp side effect ngoài ý muốn.

**Idempotency biến retry từ hành động rủi ro thành cơ chế phục hồi có kiểm soát.**

## 2. Idempotency, retry và deduplication giải quyết vấn đề khác nhau

Các thuật ngữ này liên quan nhưng không thay thế nhau.

| Khái niệm | Câu hỏi | Cơ chế |
|---|---|---|
| Retry | Có nên thử lại thao tác? | Policy phân loại lỗi, backoff, deadline |
| Deduplication | Event/request này đã thấy chưa? | Event ID, unique key, inbox/dedup store |
| Idempotency | Thực hiện cùng ý định nhiều lần có tạo cùng kết quả logic không? | Stable key, atomic record, deterministic behavior |
| Reconciliation | Side effect trước đó đã xảy ra chưa? | Lookup provider và so sánh desired/observed |
| Compensation | Làm gì khi workflow đã tạo side effect một phần? | Action bù trừ có authorization |

### Retry không tự an toàn

Retry chỉ lặp lời gọi. Nếu endpoint create không idempotent, retry có thể tạo thêm resource. Nếu provider outcome chưa rõ, cần reconcile trước khi retry.

### Deduplication không đủ cho mọi trường hợp

Dedup event ID ngăn xử lý lại cùng message, nhưng hai request khác event ID vẫn có thể biểu diễn cùng một ý định. Idempotency cần định danh ý định nghiệp vụ và xử lý đồng thời.

### Idempotency không có nghĩa bỏ qua mọi request sau

Cùng key và cùng payload nên trả lại kết quả của operation đã có. Cùng key nhưng payload khác phải được phát hiện là conflict; không âm thầm trả kết quả cũ cho một yêu cầu khác.

## 3. Vì sao response có thể mất trong khi side effect đã xảy ra?

Một request đi qua nhiều thành phần. Không có một transaction nguyên tử bao trùm browser, gateway, IDP database, queue, worker và provider.

### Kịch bản timeout kinh điển

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as IDP API
    participant DB as Operation Store
    participant W as Worker
    participant P as Provider
    C->>A: POST create
    A->>DB: Persist operation
    DB-->>A: Commit
    A-->>C: 202 Accepted
    C--xA: Response lost / client timeout
    W->>P: Create resource
    P-->>W: Resource created
    W->>DB: Store provider resource ID
    Note over C: Client cannot know whether first request succeeded
    C->>A: Retry POST
    A->>DB: Lookup idempotency key
    DB-->>A: Existing operation
    A-->>C: Same operation ID and current state
~~~

Client chỉ biết response không tới. Nó không biết server chưa nhận, đã persist, đã enqueue, provider đã tạo resource hay worker đã cập nhật operation.

### Ambiguous outcome

Sau timeout ở provider boundary, kết quả có thể là:
- Request chưa tới provider.
- Provider từ chối trước side effect.
- Provider đã nhận nhưng đang xử lý.
- Resource đã tạo, response bị mất.
- Resource tạo một phần rồi provider lỗi.
- Provider đã hoàn tất nhưng inventory chưa nhất quán.

Không thể phân loại mọi timeout thành failure. Cần giữ trạng thái Unknown/Reconciling cho tới khi có evidence.

## 4. API create phải hỗ trợ idempotency key

Client tạo một key ổn định cho một ý định nghiệp vụ và gửi key đó trên mọi lần retry.

### Request tham khảo

~~~http
POST /v1/databases
Idempotency-Key: 7f3a9c2e-9d4f-4c21-a65e-3b2f6a1e9c10
Content-Type: application/json
~~~

~~~json
{
  "serviceId": "svc-invoice-api",
  "environment": "staging",
  "profile": "managed-postgres-private",
  "name": "orders"
}
~~~

### Contract cần quy định

- Header/field chứa idempotency key và format hợp lệ.
- Scope của key: tenant, principal, operation type hoặc endpoint.
- Request fingerprint dùng để phát hiện payload khác.
- Thời gian lưu key và kết quả.
- Hành vi khi key mới, key trùng cùng payload, key trùng payload khác.
- Hành vi khi operation đang chạy, đã hoàn tất hoặc thất bại.
- Hành vi khi key hết hạn.
- Authorization khi replay hoặc query operation.
- Response status/body có nhất quán không.
- Cách xử lý provider idempotency và unknown outcome.

### Trả cùng operation reference

Nếu key đã được dùng với cùng request fingerprint, API trả operation ID cũ và trạng thái hiện tại. Không tạo operation mới chỉ vì client gửi lại.

## 5. Chọn key theo ý định nghiệp vụ, không theo từng lần bấm

Key phải được tạo một lần cho logical action và được giữ qua các lần retry.

### Nguồn tạo key

- Client sinh UUID khi user bắt đầu một lần submit và lưu cho đến khi có kết quả rõ.
- Server tạo key khi tiếp nhận một workflow đã được định danh trước.
- SDK/CLI tạo key và giữ trong retry context.
- Platform phát operation token khi client đã có draft/request ID ổn định.

### Không tạo key mới mỗi lần retry

Nếu browser refresh làm frontend tạo UUID mới, server sẽ thấy request mới. Key cần được lưu trong client state/draft hoặc do server cấp trước; khi user chủ động bắt đầu một ý định khác, tạo key mới.

### Key không phải business ID

Idempotency key nhận diện một lần intent submission trong một scope/time window. Service ID hoặc resource name có lifecycle dài hơn và có thể được dùng để tìm resource, nhưng không nên mặc nhiên thay thế key. Hai lần update hợp lệ trên cùng service cần hai operation khác nhau.

## 6. Scope key: tránh collision và replay giữa tenant/principal

Một key chỉ có ý nghĩa trong phạm vi được định nghĩa. Cùng chuỗi key từ hai tenant khác nhau không nên trỏ tới cùng operation.

### Scope gợi ý

- Tenant/account/project.
- Authenticated principal hoặc authorized client.
- Operation type/capability.
- API version hoặc resource namespace khi semantics khác nhau.

### Unique constraint

Có thể định nghĩa unique key trên tuple `(tenant_id, principal_scope, operation_type, idempotency_key)`. Chọn principal scope cần cân nhắc delegation: nếu user submit thay team, retry từ workload/SDK hợp lệ có thể phải resolve cùng authorized client scope. Scope phải rõ trong contract và test.

### Không dùng key làm credential

Key không phải bearer token và không chứng minh quyền xem operation. Mọi replay/status lookup vẫn phải authenticate và authorize caller theo tenant, resource và operation scope.

## 7. Request fingerprint: cùng key phải đại diện cùng nội dung

Nếu cùng idempotency key được gửi với payload khác, API cần phát hiện thay đổi. Nếu không, server có thể trả operation cũ cho một yêu cầu mới hoặc áp dụng nhầm cấu hình.

### Fingerprint cần canonicalize

Tạo hash từ các field có ý nghĩa nghiệp vụ:
- Resource type và capability.
- Target service, tenant và environment.
- Resource name/profile/region.
- Configuration intent đã normalize.
- Requested dependencies và policy-relevant options.

Loại khỏi fingerprint các field thay đổi theo từng lần gửi nhưng không làm đổi ý định:
- Request timestamp.
- Trace/correlation ID.
- Retry counter.
- Client IP/user-agent nếu không phải policy input.
- Field presentation như locale.

### Canonicalization

Chuẩn hóa JSON field order, default values, enum casing, whitespace và representation của số/units trước khi hash. Phải xác định semantics của omitted field so với explicit default. Nếu không, hai payload logic giống nhau có thể bị coi là khác.

### Conflict response

Cùng key nhưng fingerprint khác nên trả conflict (ví dụ 409) với reason code `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST`. Không tiết lộ payload cũ nhạy cảm; có thể hướng dẫn tạo key mới nếu đây thực sự là ý định mới.

## 8. Persistence phải atomic với việc claim key

Kiểm tra key rồi mới insert operation bằng hai thao tác không có transaction/unique constraint tạo race condition.

### Race condition

Hai request đồng thời cùng key:
1. Request A lookup và không thấy key.
2. Request B lookup và cũng không thấy key.
3. Cả hai tạo operation.
4. Hai worker thực thi provider create.
5. Hai resource được tạo.

### Cách xử lý

- Unique constraint ở datastore cho scope + key.
- Insert idempotency record và operation trong một transaction.
- Lưu request fingerprint và operation ID cùng commit.
- Khi insert conflict, đọc record đã tồn tại và so sánh fingerprint.
- Chỉ một operation được quyền khởi chạy side effect.
- Dùng state/version guard khi claim step.

### Tránh check-then-act

Một mutex trong memory không đủ khi API chạy nhiều replicas hoặc process restart. Distributed lock có thể bổ sung, nhưng unique constraint và transactional state mới là nguồn bảo đảm bền vững.


### Ví dụ transaction tạo operation

~~~sql
BEGIN;

INSERT INTO idempotency_records (
  tenant_id, principal_scope, operation_type,
  idempotency_key, request_fingerprint, operation_id,
  state, created_at, expires_at
)
VALUES (
  :tenant, :principal, 'database.create',
  :key, :fingerprint, :operation_id,
  'ACCEPTED', CURRENT_TIMESTAMP, :expires_at
);

INSERT INTO operations (
  operation_id, tenant_id, operation_type, state, state_version
)
VALUES (
  :operation_id, :tenant, 'database.create', 'QUEUED', 1
);

INSERT INTO outbox_events (
  event_id, aggregate_id, event_type, payload
)
VALUES (
  :event_id, :operation_id, 'ProvisionDatabaseRequested', :payload
);

COMMIT;
~~~

Unique constraint trên scope/key là điểm quyết định khi hai transaction chạy đồng thời. Transaction thua unique conflict sẽ đọc record đã commit, so fingerprint và trả operation canonical. Nếu insert operation hoặc outbox lỗi, toàn bộ transaction rollback nên API không trả Accepted.

Ví dụ trên minh họa boundary; schema, isolation level và cú pháp cần điều chỉnh theo datastore. Không dùng một distributed lock có TTL làm bằng chứng duy nhất rằng side effect chỉ chạy một lần.


## 9. Idempotency record cần lưu gì?

Record phải đủ để nhận diện request cũ, trả kết quả ổn định và xử lý operation chưa hoàn tất.

| Field | Mục đích |
|---|---|
| tenant/principal scope | Phân vùng key |
| operationType | Phân biệt semantics |
| idempotencyKey | Key do client/server cấp |
| requestFingerprint | Xác nhận payload tương đương |
| operationId | Operation canonical |
| initialResponse/status | Replay response contract |
| createdAt/expiresAt | Retention window |
| state/version | Xử lý concurrency |
| resourceRefs | Liên kết side effects |
| lastOutcome/responseRef | Trả trạng thái đã biết |
| source/client metadata | Điều tra và abuse detection |

Không cần lưu raw secret/token hoặc toàn bộ payload nhạy cảm trong idempotency store. Có thể lưu normalized safe fields, digest và reference tới request record được bảo vệ.

### Không xóa record khi operation còn chạy

TTL không được xóa key trong khi operation đang Pending/Running/Unknown. Nếu record bị purge sớm, retry có thể tạo operation mới trong lúc side effect đầu tiên chưa rõ.

## 10. Replay response phải nhất quán và có authorization

Khi cùng key được gửi lại, API nên trả cùng operation reference. Nhưng body có thể phản ánh trạng thái mới nhất nếu contract định nghĩa như vậy.

### Hai mẫu response hợp lệ

- **Replay original response:** trả status/body ban đầu, kèm operation URL để query state.
- **Replay current operation view:** trả operation ID cũ cùng current state.

Chọn một mẫu và document rõ. Không trả 202 trong lần đầu rồi 201 trong lần replay nếu điều đó khiến client hiểu là resource vừa được tạo lần hai.

### Authorization vẫn bắt buộc

Trước khi trả lại operation ID/resource reference:
- Authenticate caller.
- Kiểm tra tenant/principal scope.
- Authorize xem operation và resource.
- Redact fields theo quyền.
- Audit replay/status access khi cần.

Biết idempotency key không cấp quyền truy cập dữ liệu hoặc resource.

## 11. TTL và retention: giữ key đủ lâu cho toàn bộ retry window

Idempotency record phải tồn tại lâu hơn khoảng thời gian client, gateway, queue và provider có thể retry hoặc trả kết quả muộn. TTL quá ngắn làm mất khả năng nhận diện request cũ.

### Xác định retention window

Xem xét:
- Thời gian client retry và thời gian người dùng có thể quay lại trang.
- Gateway/proxy retry window.
- Queue retention, visibility timeout và DLQ replay.
- Provider operation duration và eventual consistency.
- Workflow deadline và manual recovery window.
- Business risk nếu resource bị tạo trùng.

### Hết hạn không có nghĩa quên side effect

Sau khi key hết hạn, resource có thể vẫn tồn tại. Cần lưu operation/resource mapping lâu hơn idempotency response cache khi cần audit và reconciliation. Có thể purge response body nhưng giữ compact tombstone gồm key digest, fingerprint, operation/resource references và expiry marker theo policy.

### Không tái sử dụng key

Client không nên tái sử dụng key cũ cho ý định mới. Server nên định nghĩa behavior khi key hết hạn và tránh trường hợp key cũ được dùng lại trong khi operation cũ vẫn còn side effect. Với destructive/high-cost operations, retention cần đủ dài hoặc có business-level uniqueness guard.

## 12. Xử lý request đồng thời và double-submit

Double-click hoặc nhiều tab có thể gửi cùng một intent gần như đồng thời. UI disable nút submit giúp giảm lỗi, nhưng không phải cơ chế correctness.

### Server-side concurrency control

- Unique constraint cho idempotency scope.
- Transactional insert cho key + operation.
- Compare-and-swap/state version khi claim operation.
- Per-resource lock khi provider yêu cầu serialize.
- Worker lease và fencing token.
- Atomic state transition trước khi gọi side effect.

### Một request thắng, request còn lại replay

Khi hai request cùng key tới đồng thời:
1. Một transaction tạo idempotency record và operation.
2. Transaction còn lại gặp unique conflict.
3. Server đọc record đã commit.
4. So sánh fingerprint và authorization scope.
5. Trả cùng operation reference nếu request tương đương.
6. Trả conflict nếu payload khác.

### UI vẫn cần chống thao tác nhầm

Disable submit trong lúc request đang gửi, hiển thị operation ngay khi có response và giữ key trong draft. Nhưng nếu response mất, UI phải cho phép retry cùng key hoặc query operation, không tạo key mới.

## 13. Exactly-once là mục tiêu end-to-end khó bảo đảm

Queue thường cung cấp at-least-once hoặc at-most-once trong phạm vi cụ thể. Nhiều hệ thống tuyên bố exactly-once nhưng semantics thường chỉ áp dụng trong một transaction boundary.

### Phân biệt guarantee

- At-most-once: message không được xử lý lặp, nhưng có thể mất.
- At-least-once: message được retry cho tới khi ack, có thể duplicate.
- Effectively-once: delivery có thể lặp nhưng idempotent processing khiến logical side effect chỉ xảy ra một lần.
- Exactly-once: cần định nghĩa boundary cụ thể; không mặc nhiên bao trùm database, queue và provider API.

### Thiết kế thực tế

Chấp nhận duplicate delivery, dùng stable event ID, idempotent consumer, transactional state, provider idempotency token và reconciliation. Đừng dựa vào một queue setting để khẳng định resource chỉ được tạo một lần.

### Side effect ngoài transaction

Nếu worker ghi database rồi gọi cloud API, không có distributed transaction chung. Nếu cloud create thành công nhưng DB update thất bại, worker retry phải tìm resource đã tạo trước khi gọi create lại. Đây là lý do cần idempotency ở từng boundary.

## 14. Transactional outbox và inbox pattern

Outbox bảo đảm ý định gửi message được lưu cùng transaction nghiệp vụ. Inbox/dedup store giúp consumer ghi nhận message đã xử lý.

### Outbox flow

1. API mở transaction.
2. Insert idempotency record.
3. Insert operation.
4. Insert outbox event chứa operation reference.
5. Commit.
6. Publisher đọc outbox và gửi broker.
7. Publisher đánh dấu delivered sau acknowledgement.

Nếu transaction commit thất bại, không có Accepted. Nếu broker tạm lỗi sau commit, publisher retry cùng event ID.

### Inbox/consumer flow

Consumer xử lý message trong transaction:
- Insert event ID vào inbox với unique constraint.
- Kiểm tra operation/step state.
- Claim step theo version/lease.
- Persist execution intent/checkpoint.
- Commit rồi thực hiện side effect theo worker protocol.

Inbox record không thay thế provider idempotency; nó chỉ ngăn cùng event được xử lý logic nhiều lần trong phạm vi consumer store.

## 15. Idempotency qua provider boundary

IDP API có thể idempotent nhưng adapter vẫn tạo duplicate nếu gọi provider create nhiều lần. Cần truyền idempotency context xuyên qua từng capability boundary.

### Ưu tiên theo thứ tự

1. Dùng provider idempotency token nếu API hỗ trợ.
2. Dùng deterministic client token/resource request ID nếu provider hỗ trợ.
3. Dùng stable resource name trong đúng namespace và kiểm tra ownership.
4. Lookup resource theo operation tags/reference trước khi create.
5. Reconcile unknown outcome trước khi retry.
6. Nếu không thể xác định outcome, dừng tự động và chuyển manual review.

### Giữ provider token ổn định

Provider idempotency token phải được tạo từ operation/step identity và giữ qua retries. Không tạo token mới mỗi attempt. Lưu provider request ID và token reference trong step record để điều tra.

### Adapter contract

Adapter cần khai báo idempotency support, token scope, retention, duplicate response semantics, lookup API, consistency window và error mapping. Orchestrator chọn retry behavior theo capability, không giả định mọi provider giống nhau.


### Ví dụ provider token ổn định theo step

~~~text
logicalOperation = op-271
stepIdentity = database.create
providerToken = HMAC(platformKey, tenantId || logicalOperation || stepIdentity)
~~~

Token được tạo một lần và persist trong step record. Mọi retry của cùng step dùng lại token. Nếu operation được replan thành một side effect mới, tạo step identity mới theo version/plan revision; không tái sử dụng token cũ cho một ý định khác.

HMAC giúp token không để lộ trực tiếp internal IDs nếu provider logs bị chia sẻ rộng. Key material phải được quản lý riêng và rotation cần giữ khả năng tra cứu token của operation còn active. Không đưa secret key vào client hoặc log.


## 16. Deterministic resource identity và ownership tags

Khi provider không có idempotency token, deterministic naming và resource tags giúp tìm side effect trước đó. Tuy nhiên, tên ổn định không tự bảo đảm không có collision.

### Resource identity

Có thể derive logical resource key từ tenant, service, environment, capability và logical name. Provider name có thể được tạo từ key đã normalize/hash để đáp ứng giới hạn naming.

### Ownership metadata

Gắn tags/labels:
- platform service ID.
- tenant/environment.
- operation ID.
- capability/profile.
- owner team ID.
- creation timestamp/template version.

### Kiểm tra trước khi reuse

Nếu resource name đã tồn tại:
- So sánh tenant, service owner và operation reference.
- Kiểm tra resource type/profile/configuration.
- Xác minh provider ID và lifecycle.
- Reuse chỉ khi resource đúng ownership và desired intent.
- Nếu khác owner/tenant hoặc config, trả conflict và yêu cầu review.

Không được coi “cùng tên” là “cùng resource”. Tránh takeover hoặc xóa resource của team khác chỉ vì tên trùng.

## 17. Retry policy ở client, SDK, gateway và worker

Nhiều tầng có thể tự retry. Nếu mỗi tầng retry độc lập mà không chia sẻ key/deadline, số lần gọi provider có thể tăng theo cấp số nhân.

### Một retry budget chung

- Client gửi cùng idempotency key.
- SDK retry theo retryable status/network errors.
- Gateway không retry POST tùy tiện nếu thiếu idempotency contract.
- Worker retry step theo classification và provider semantics.
- Reconciler xử lý unknown outcome, không phải một retry loop vô hạn.
- Tất cả tầng tôn trọng operation deadline và retry budget.

### Backoff và jitter

Dùng exponential backoff có jitter, maximum delay, maximum attempts và overall deadline. Tôn trọng Retry-After. Với quota hard limit, policy denial hoặc validation error, không retry tự động.

### Retry không được đổi intent

Không tự sửa region, profile, size, network exposure hoặc backup policy để làm request thành công. Nếu cần thay đổi request, tạo intent/operation mới hoặc replan có policy/approval mới.

## 18. HTTP semantics và error response cho idempotency

API nên dùng status code và reason code nhất quán để client biết nên replay, sửa payload hay chờ operation.

| Tình huống | HTTP gợi ý | Hành vi |
|---|---:|---|
| Request mới được nhận async | 202 | Trả operation ID |
| Request đồng bộ hoàn tất | 200/201 theo resource contract | Trả resource/result |
| Cùng key, cùng payload | 200/202 theo replay contract | Trả operation cũ |
| Cùng key, payload khác | 409 | Conflict, không tạo side effect |
| Payload invalid | 400/422 | Sửa request, không retry |
| Unauthorized/forbidden | 401/403 | Không retry cùng quyền |
| Rate limited | 429 | Retry theo Retry-After nếu safe |
| Provider unavailable trước acceptance | 503 | Retry cùng key khi contract cho phép |
| Outcome chưa rõ sau acceptance | 202/current operation state | Query/reconcile, không tạo key mới |

### Error body

Error response nên có code ổn định, message an toàn, operation ID nếu đã tạo, retryable flag, retryAfter, correlation ID và next action. Không gửi provider stack trace hoặc sensitive request data.

### Replay semantics cần document

Nếu response replay dùng 200 cho operation đang chạy, body phải nói rõ operation vẫn Running/Queued. HTTP status của replay không được bị hiểu là resource đã hoàn tất.

## 19. Idempotency trong workflow nhiều step

Một operation tạo service có thể tạo repository, namespace, identity, database, DNS và monitoring. Idempotency phải áp dụng ở cấp operation lẫn từng step.

### Hai cấp key

- Operation key nhận diện toàn bộ ý định tạo service.
- Step key nhận diện side effect cụ thể trong operation, ví dụ `op-271/database/create`.

Step key nên ổn định qua worker retries nhưng khác nhau giữa capability/resource actions khác nhau.

### Step completion protocol

1. Claim step với state version.
2. Resolve provider idempotency token.
3. Lookup existing side effect nếu outcome cũ chưa rõ.
4. Call provider nếu chắc chắn cần.
5. Persist provider request/resource reference.
6. Verify postconditions.
7. Mark step Succeeded với evidence.
8. Chỉ mở downstream dependency sau khi commit.

### Partial failure và replay toàn operation

Khi client replay operation key, trả cùng operation và tiếp tục trạng thái hiện tại. Không chạy lại tất cả step từ đầu. Orchestrator chỉ resume step chưa hoàn tất theo dependency/state guard.

## 20. Destructive actions và non-idempotent business operations

Không phải mọi hành động đều có thể lặp lại an toàn. Tạo resource, charge billing, rotate key, gửi notification, publish event và delete có semantics khác nhau.

### Phân loại action

- Naturally idempotent: set một field về giá trị cụ thể.
- Conditionally idempotent: create với provider token hoặc deterministic identity.
- Non-idempotent: increment counter, charge payment, append event, rotate key sinh secret mới.
- Destructive: delete, revoke, purge, destroy database.

### Dùng desired-state API khi phù hợp

`Set replicas = 3` thường idempotent hơn `Increase replicas by 1`. `Ensure policy binding exists` dễ retry hơn `Append a new binding`. API theo desired state giúp controller reconcile tới một trạng thái xác định.

### Destructive action cần guard riêng

Dù DELETE có thể idempotent về HTTP semantics, side effect vẫn cần xác minh ownership, dependency, retention và approval. Retry delete sau timeout phải lookup resource state, tránh xóa resource mới được tạo lại cùng tên.

### External side effects

Email, webhook, billing event và notification có thể được gửi nhiều lần. Dùng outbox, stable event ID và consumer deduplication; nếu downstream không hỗ trợ, phải công bố at-least-once semantics và thiết kế receiver idempotent.

## 21. Sự cố 1: double-click tạo hai database

### Triệu chứng

Developer bấm Create hai lần vì nút không phản hồi. Hai request có idempotency key khác nhau do frontend tạo key ở mỗi click. Hai operation được tạo và hai database xuất hiện.

### Nguyên nhân gốc

- Frontend tạo key theo HTTP attempt thay vì logical intent.
- Nút submit không có pending state.
- API không có business uniqueness check cho service/environment/logical name.
- Workflow không reconcile resource đã tồn tại.
- Catalog chỉ giữ reference của operation hoàn tất sau cùng.

### Khôi phục

1. Tìm cả hai operation theo tenant, service, environment và thời điểm.
2. Xác minh resource IDs, owner, config, data và consumer.
3. Chọn resource canonical theo owner/approval; không chỉ dựa vào tên.
4. Chuyển traffic/connection sang resource canonical nếu cần.
5. Backup/verify dữ liệu trước khi cleanup duplicate.
6. Xóa resource dư theo destructive approval và cost policy.
7. Sửa frontend key lifecycle và thêm server-side uniqueness guard phù hợp.

### Phòng ngừa

Key được tạo khi bắt đầu intent và giữ qua double-click/retry. Server vẫn phải bảo vệ bằng unique constraint, business key và provider reconciliation.

## 22. Sự cố 2: timeout sau create khiến client retry và provider tạo trùng

### Triệu chứng

IDP worker gọi provider create database. Provider tạo resource nhưng response timeout. Worker đánh dấu transient failure rồi retry với token mới. Resource thứ hai được tạo.

### Nguyên nhân gốc

- Timeout bị coi là failure chắc chắn.
- Provider idempotency token thay đổi theo attempt.
- Không lưu provider request reference trước khi chờ kết quả.
- Adapter không có lookup/reconciliation path.
- Retry policy không phân biệt unknown outcome.

### Khôi phục

- Dừng retries của step và giữ operation ở Reconciling.
- Query provider bằng request token, tags và deterministic resource name.
- Xác định resource thuộc operation và resource nào đang được dùng.
- Kiểm tra backup, data và consumer trước cleanup.
- Cập nhật canonical resource mapping và audit evidence.
- Chỉ resume workflow sau khi duplicate đã được xử lý.

### Phòng ngừa

Provider token phải ổn định theo operation/step. Timeout sau side effect chuyển Unknown; reconciler lookup trước khi retry. Không tạo token mới chỉ vì attempt number tăng.

## 23. Sự cố 3: queue redelivery chạy lại side effect sau worker crash

### Triệu chứng

Worker tạo namespace thành công rồi crash trước khi ack message. Queue redeliver; worker khác gọi create namespace lần nữa. Provider trả conflict hoặc tạo namespace với suffix khác tùy adapter.

### Nguyên nhân gốc

- Consumer không deduplicate event.
- Worker không claim step bằng lease/state version.
- Không persist provider resource ID ngay sau response.
- Provider create không có idempotency token.
- Reconciler không tìm side effect chưa được ghi nhận.

### Khôi phục

1. Tìm event ID, operation ID và các execution attempts.
2. Query provider theo stable resource name, tags và owner.
3. Xác định resource canonical.
4. Cập nhật operation step bằng conditional state transition.
5. Đưa duplicate vào cleanup review nếu có.
6. Reprocess message sau khi dedup/lease guard được sửa.
7. Xác minh downstream steps chỉ chạy một lần logic.

### Phòng ngừa

Dùng at-least-once consumer với idempotent processing, lease/fencing, stable provider token và provider reconciliation. Không dựa vào ack timing để bảo đảm side effect exactly-once.

## 24. Sự cố 4: idempotency key bị tái sử dụng với payload khác

### Triệu chứng

Developer tạo database staging với key K, sau đó sửa profile thành production nhưng frontend vẫn giữ key K. API trả lại operation staging cũ. Developer nghĩ request production đã được xử lý và tiếp tục deploy.

### Nguyên nhân gốc

- Key bị gắn với form/session quá lâu.
- API không lưu request fingerprint.
- Cùng key nhưng payload khác bị coi là duplicate hợp lệ.
- UI không giải thích conflict.
- API replay operation cũ mà không hiển thị target/configuration.

### Khôi phục

- Dừng downstream deployment dựa trên giả định production database đã tồn tại.
- Đọc operation cũ và request fingerprint.
- Xác nhận resource/environment thực tế.
- Nếu production là intent mới, tạo key mới và operation mới sau authorization.
- Cập nhật UI hiển thị request summary gắn với key.
- Audit việc sử dụng key sai và kiểm tra các request liên quan.

### Phòng ngừa

Cùng key, khác fingerprint phải trả 409 conflict. Thay đổi intent có ý nghĩa tạo key mới; replay phải hiển thị operation/resource target đã được liên kết.

## 25. Runbook xử lý nghi vấn tạo trùng

### Triage

1. Nhận resource/service/tenant reference và khoảng thời gian.
2. Tìm các operation cùng logical intent, idempotency scope và request fingerprint.
3. So sánh operation IDs, event IDs, attempts và provider request IDs.
4. Query provider inventory để tìm resource theo tags/name/owner.
5. Xác định resource canonical và consumer thực tế.
6. Đánh giá data, traffic, access, backup và cost impact.
7. Ngăn retry/worker concurrency tiếp tục tạo thêm side effect.
8. Chọn giữ/reuse, migrate hoặc cleanup theo owner và approval.
9. Cập nhật catalog và operation mappings.
10. Reconcile dependency, identity, network và monitoring references.
11. Thu hồi credential/resource dư theo policy.
12. Ghi incident, root cause, evidence và remediation owner.

### Trước khi xóa resource trùng

- Xác minh đúng tenant và owner.
- Kiểm tra có workload/consumer đang kết nối không.
- So sánh data và thời điểm tạo.
- Kiểm tra backup/restore và retention.
- Kiểm tra resource có phải shared dependency không.
- Xác nhận destructive approval và rollback/restore plan.

Tên giống nhau không chứng minh resource có thể xóa an toàn.

## 26. Kiểm thử idempotency và retry behavior

Test cần chứng minh cùng intent không tạo side effect lặp qua client retry, concurrent requests, queue redelivery và provider timeout.

### Ma trận API/key

| Case | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| I01 | Request mới với key mới | Một operation được tạo |
| I02 | Cùng key/cùng payload | Trả cùng operation |
| I03 | Cùng key/khác payload | 409, không tạo operation mới |
| I04 | Cùng key từ tenant khác | Scope độc lập, không lộ operation |
| I05 | Hai request đồng thời cùng key | Một canonical operation |
| I06 | Client timeout rồi retry | Không duplicate side effect |
| I07 | Key hết hạn khi operation đang chạy | Record không bị purge |
| I08 | Replay bởi principal không có quyền | Deny, không lộ resource |
| I09 | Canonical JSON khác thứ tự field | Fingerprint tương đương |
| I10 | Omitted default và explicit default | Semantics được định nghĩa rõ |

### Ma trận worker/provider

| Case | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| W01 | Queue duplicate delivery | Một logical step effect |
| W02 | Worker crash sau provider create | Reconcile resource đã tồn tại |
| W03 | Provider timeout, response mất | Unknown rồi lookup trước retry |
| W04 | Provider idempotency token replay | Cùng provider operation/resource |
| W05 | Provider không hỗ trợ token | Deterministic lookup/ownership guard |
| W06 | Hai worker claim cùng step | Lease/fencing chỉ cho một owner hợp lệ |
| W07 | DB commit fail sau provider success | Recovery không tạo resource mới |
| W08 | DLQ replay | State guard ngăn duplicate |
| W09 | Same name, different owner | Conflict, không takeover |
| W10 | Destructive retry | Ownership/dependency/approval revalidated |

### End-to-end chaos test

Trong sandbox provider, tạo request, drop response ở nhiều boundary, kill worker sau provider success, redeliver message và retry client. Xác minh chỉ có một logical resource, operation timeline có đầy đủ attempts, provider references và reconciliation evidence.

## 27. Observability: phát hiện duplicate trước khi chi phí và blast radius tăng

Idempotency cần telemetry ở API, datastore, queue, worker và provider adapter.

### Metrics quan trọng

- Idempotency hit rate: số replay trên tổng request.
- Key fingerprint conflict count.
- Concurrent key conflict count.
- Duplicate operation prevented.
- Duplicate provider resource detected.
- Unknown provider outcome count/age.
- Retry attempts per operation/step.
- Provider idempotency token reuse/failure.
- Queue redelivery và DLQ replay rate.
- Idempotency record lookup latency.
- Expired key reuse attempts.
- Orphan/duplicate resource count.
- Duplicate cleanup cost/time.
- False positive conflict rate.

### Alert

Alert khi:
- Duplicate provider resource được xác nhận.
- Unknown outcome vượt deadline.
- Idempotency store hoặc unique constraint unavailable.
- Key fingerprint conflict tăng bất thường.
- Queue redelivery hoặc retry rate tăng đột biến.
- Idempotency record bị purge khi operation chưa terminal.
- Provider adapter tạo resource không có operation/tag reference.
- Cleanup backlog hoặc duplicate cost vượt ngưỡng.

### Audit và privacy

Ghi key digest/reference thay vì raw key nếu key có thể bị lộ qua log. Lưu operation/resource IDs, fingerprint digest, scope, outcome và reason. Không ghi secret hoặc toàn bộ payload nhạy cảm.

## 28. Lộ trình triển khai idempotency cho IDP

### Giai đoạn A — Đánh giá side-effect inventory

- Liệt kê create/update/delete actions ở API, worker và provider adapters.
- Phân loại naturally/conditionally/non-idempotent actions.
- Đo duplicate, retry, timeout và unknown outcome hiện tại.
- Xác định provider idempotency/lookup support.
- Chọn journey có volume/risk cao để pilot.

**Đầu ra:** Side-effect inventory và idempotency coverage baseline.

### Giai đoạn B — Chuẩn hóa API và persistence

- Định nghĩa key format/scope/fingerprint.
- Thêm unique constraint và transactional operation record.
- Chốt replay response và conflict semantics.
- Thiết lập TTL/retention và key lifecycle.
- Thêm outbox/inbox và contract tests.
- Cập nhật SDK/portal giữ key qua retries.

**Đầu ra:** API replay an toàn và operation identity ổn định.

### Giai đoạn C — Bảo vệ worker và provider boundary

- Thêm lease, fencing và state version guard.
- Truyền provider token ổn định.
- Dùng deterministic resource identity/tags.
- Thêm lookup-before-create và reconciliation.
- Phân loại unknown outcome, retry và compensation.
- Diễn tập duplicate delivery, timeout và worker crash.

**Đầu ra:** Logical side effect không lặp khi delivery/retry lặp.

### Giai đoạn D — Vận hành và mở rộng

- Đặt SLO cho duplicate prevention và unknown outcome recovery.
- Theo dõi duplicate resource/cost.
- Mở rộng idempotency cho từng capability.
- Xây runbook và incident review.
- Version API/adapter contracts và migration.
- Review TTL, retention và provider limitations định kỳ.

**Đầu ra:** Idempotency trở thành thuộc tính mặc định của self-service API và workflow.

## 29. Anti-pattern và dấu hiệu trưởng thành

| Anti-pattern | Dấu hiệu | Cách cải thiện |
|---|---|---|
| New key per retry | Retry tạo operation mới | Giữ key theo logical intent |
| UI-only protection | Disable button nhưng API vẫn duplicate | Server-side atomic uniqueness |
| Check then insert | Concurrent request tạo hai operation | Unique constraint/transaction |
| Timeout means failure | Retry create ngay | Unknown outcome + reconcile |
| Token per attempt | Provider không deduplicate retries | Stable provider token |
| Event ID as intent key | Hai submit khác event ID tạo cùng resource | Business intent idempotency |
| Exactly-once assumption | Queue redelivery gây duplicate | Effectively-once processing |
| TTL too short | Key mất khi operation chưa xong | Retention theo lifecycle/retry window |
| Same key, new payload | Replay nhầm request cũ | Fingerprint + 409 |
| Name equals identity | Reuse nhầm resource của team khác | Stable ID + ownership verification |
| Blind cleanup | Xóa nhầm shared/active resource | Owner/data/dependency review |
| Unbounded retry | Retry storm và quota exhaustion | Retry budget, backoff, deadline |

### Maturity progression

1. **No protection:** mọi request được thực thi độc lập.
2. **Client mitigation:** UI/SDK hạn chế double-click và retry.
3. **API idempotency:** key, scope, fingerprint và replay contract.
4. **Atomic operation store:** unique constraint, transaction và concurrency guard.
5. **Provider-aware:** stable provider token, deterministic identity và lookup.
6. **Recoverable workflow:** outbox/inbox, lease, reconciliation và partial recovery.
7. **Measured reliability:** SLO, duplicate detection, chaos tests và incident learning.

Mức trưởng thành cần đánh giá theo từng side-effect boundary. Một API có key nhưng adapter provider không an toàn vẫn chưa bảo đảm resource không bị tạo trùng.

## 30. Checklist nghiệm thu: gửi lại request không tạo side effect ngoài ý muốn

- [ ] API định nghĩa rõ idempotency contract cho từng create/update action.
- [ ] Key được tạo theo logical intent và giữ qua mọi retry.
- [ ] Key scope theo tenant/principal/operation semantics.
- [ ] Key không được dùng làm credential hoặc authorization proof.
- [ ] Request fingerprint canonicalize đúng field có ý nghĩa.
- [ ] Cùng key/cùng payload trả cùng operation reference.
- [ ] Cùng key/khác payload trả conflict rõ ràng.
- [ ] Key + operation được persist atomically.
- [ ] Unique constraint ngăn concurrent duplicate requests.
- [ ] UI/SDK giữ key sau timeout/refresh.
- [ ] Replay response semantics được document.
- [ ] Status/replay lookup vẫn authenticate và authorize.
- [ ] TTL không xóa record khi operation còn active/unknown.
- [ ] Retention phù hợp client, queue, provider và recovery windows.
- [ ] Queue consumer deduplicate event và xử lý at-least-once.
- [ ] Worker có lease, fencing và state version guard.
- [ ] Provider token ổn định qua attempts.
- [ ] Adapter có lookup/reconciliation cho unknown outcome.
- [ ] Deterministic resource identity có tenant/owner verification.
- [ ] Không coi resource cùng tên là cùng resource.
- [ ] Retry classification phân biệt transient, permanent và unknown.
- [ ] Retry có backoff, jitter, maximum attempts và deadline.
- [ ] Gateway không retry POST thiếu contract.
- [ ] Outbox/inbox bảo vệ database-message boundary.
- [ ] Partial failure resume từ step chưa hoàn tất.
- [ ] Destructive/non-idempotent action có guard và approval riêng.
- [ ] Compensation có audit và không xóa shared resource.
- [ ] Metrics phát hiện duplicate, conflict, retry storm và unknown outcome.
- [ ] Tests bao gồm concurrent submit, lost response, worker crash và provider timeout.
- [ ] Runbook xác định canonical resource và cleanup an toàn.

### Kết luận

**Gửi lại yêu cầu gây tạo trùng do thiếu kiểm soát lũy đẳng** là hệ quả phổ biến của việc coi mỗi HTTP request hoặc queue delivery là một ý định mới. Trong hệ thống provisioning bất đồng bộ, response có thể mất sau khi operation đã persist hoặc provider đã tạo resource; client và worker phải retry để phục hồi. Nếu không có idempotency xuyên suốt, một thao tác tự phục vụ có thể tạo nhiều tài nguyên, quyền truy cập, chi phí và trạng thái catalog mâu thuẫn.

Một IDP đáng tin cậy cần **key theo logical intent, scope và request fingerprint, atomic persistence, replay contract, retention phù hợp, outbox/inbox, worker lease, provider idempotency token, deterministic resource identity, reconciliation và retry policy có giới hạn**. Khi cùng một ý định được nhận diện nhất quán qua client, API, queue, worker và provider, retry có thể diễn ra an toàn mà không nhân đôi side effect hoặc làm developer mất niềm tin vào self-service.



